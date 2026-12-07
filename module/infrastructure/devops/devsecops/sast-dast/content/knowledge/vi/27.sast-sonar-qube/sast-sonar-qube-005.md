# Rà soát security hotspot bằng ngữ cảnh và bằng chứng

Một ứng dụng Java có đoạn mã dùng `java.util.Random`. SonarQube có thể chỉ ra vị trí liên quan đến cơ chế sinh số ngẫu nhiên để **rà soát bảo mật**. Nhưng cùng một API đó có hai ngữ cảnh hoàn toàn khác nhau: dùng để xáo trộn màu hiển thị trong giao diện demo không nhất thiết gây nguy cơ bảo mật; dùng để tạo mã đặt lại mật khẩu hoặc session token lại có thể khiến token bị dự đoán. **Dòng code giống nhau, quyết định bảo mật khác nhau vì mục đích, nguồn và đích sử dụng khác nhau.**

Đó là lý do **Security Hotspot** không nên được xử lý bằng hai phản ứng máy móc: “có hotspot là có lỗ hổng” hoặc “cứ đánh dấu Safe cho hết cảnh báo”. Hotspot là **điểm thực thi nhạy cảm cần con người rà soát**, và kết luận phải dựa trên **ngữ cảnh, chứng cứ và điều kiện kiểm chứng**. Việc review tốt biến gợi ý từ công cụ thành một quyết định có thể giải thích, tái hiện, chịu trách nhiệm và tiếp tục được theo dõi khi code hoặc cấu hình thay đổi.

Bài **“Rà soát security hotspot bằng ngữ cảnh và bằng chứng”** thuộc chương **SAST với SonarQube** của module **DEVSECOPS_SAST_DAST**. Nội dung tập trung vào cách đọc, xác minh và quản lý Security Hotspots trong **SonarQube Server/những triển khai SonarQube tương thích**, đồng thời phối hợp với **Semgrep, CodeQL, OWASP ZAP (DAST)** và các cổng chất lượng CI/CD. Tên màn hình, trạng thái, phân quyền, bộ rule và metric có thể khác theo **phiên bản, edition, môi trường Server/Cloud và cấu hình**; mọi hướng dẫn thao tác phải đối chiếu với hệ thống đang dùng.

**Sau bài học, bạn có thể:**

1. Phân biệt **Security Hotspot, Vulnerability, Bug, Code Smell** và mức độ rủi ro đã được xác minh.
2. Giải thích vì sao hotspot có thể **an toàn trong một ngữ cảnh** nhưng nguy hiểm trong ngữ cảnh khác.
3. Xây dựng quy trình review gồm **mục tiêu code, input/source, sink, actor, reachability, dữ liệu và controls**.
4. Thu thập bằng chứng đủ để kết luận **Safe, cần sửa, cần thêm bằng chứng hoặc tạm chấp nhận rủi ro** mà không lộ secret.
5. Phân tích ví dụ Java/Spring về **randomness, hashing, CORS, TLS, redirect/URL, logging và output handling**.
6. Đọc rule description, **Why is this an issue? / How to assess? / How to fix?** khi UI/rule version cung cấp.
7. Xử lý false positive, duplicate, suppression, quyền review và thay đổi rule/quality profile.
8. Phân biệt **tỷ lệ hotspot đã review** với **mức độ an toàn thực tế** và security rating.
9. Tích hợp review vào PR, release và lịch đánh giá lại với owner, SLA và quality gates.
10. Tận dụng Semgrep/CodeQL để kiểm tra source-to-sink và ZAP/API/browser tests để xác minh runtime khi được cấp phép.

> **Giới hạn an toàn:** Chỉ phân tích mã nguồn, application và môi trường được ủy quyền. Các ví dụ code không an toàn chỉ là **minh họa/fixture trong lab**, không triển khai vào production. Mọi kiểm chứng DAST phải dùng staging có dữ liệu giả, tài khoản kiểm thử và phạm vi cho phép; không gửi payload gây tác động, không trích xuất cookie hay token, không sao chép chứng cứ nhạy cảm lên issue công khai.

## 1. Security Hotspot khác Vulnerability ra sao?

SonarQube dùng những khái niệm phục vụ **mục đích triage khác nhau**. Việc công cụ đặt tên một finding không thay quyết định cuối cùng của nhóm bảo mật.

| Khái niệm | Bản chất | Cần làm gì? |
|---|---|---|
| **Security Hotspot** | Điểm mã có tính **nhạy cảm về bảo mật**, cần xem có cách dùng không an toàn không | Review **ngữ cảnh và chứng cứ**, kết luận và ghi lý do |
| **Vulnerability** | Công cụ nhận diện một vấn đề thuộc nhóm lỗ hổng bảo mật | Xác minh source/sink/điều kiện và khắc phục theo risk policy |
| **Bug** | Vấn đề chất lượng có thể gây hành vi không đúng | Triage lỗi và ảnh hưởng |
| **Code Smell** | Dấu hiệu giảm khả năng bảo trì/thiết kế | Cân đối refactor và quality standards |
| **Confirmed vulnerability** | Nhóm đã chứng minh vi phạm một security invariant | Sửa hoặc xử lý theo quy trình rủi ro, có test hồi quy |
| **False positive** | Cảnh báo không mô tả lỗ hổng trong phạm vi đã xác minh | Ghi bằng chứng và review lại khi điều kiện thay đổi |

**Điểm cần ghi nhớ:** “Security Hotspot” nói rằng **cần xem xét**, không tự nói rằng code đang có lỗ hổng. Ngược lại, đánh dấu **Safe** mà không có căn cứ có thể che giấu rủi ro thật, nhất là khi finding nằm ở API sinh token, xử lý TLS hoặc auth policy.

### Ví dụ về cùng một API, hai quyết định

```java
import java.util.Random;

// Trường hợp A: xáo trộn vị trí trang trí giao diện.
// Không sử dụng kết quả để cấp quyền hoặc bảo vệ dữ liệu.
int bannerIndex = new Random().nextInt(5);
```

```java
import java.util.Random;

// LAB ONLY - ví dụ sai: không dùng PRNG phổ thông làm reset code.
int resetCode = new Random().nextInt(1_000_000);
```

Cùng là `Random` nhưng ở trường hợp B, đầu ra liên quan **xác thực/khôi phục tài khoản**. Bằng chứng cần biết output đi đâu, có được người khác quan sát/dự đoán không, có rate limit, TTL, one-time-use và phương pháp tạo token phù hợp không. Không kết luận chỉ bằng tên lớp.

### Vì sao không nên coi hotspot là “false positive mặc định”?

Một hotspot không nhất thiết là **cảnh báo sai** chỉ vì cách sử dụng hiện tại an toàn. Mục đích của nó là **yêu cầu review**. Kết luận “Safe sau review” có thể là kết quả đúng của một hotspot được thiết kế để đặt câu hỏi. Điều đó khác với việc rule hoạt động sai hoặc áp dụng nhầm file/syntax.

## 2. Vòng đời một hotspot trong SonarQube

Ở mức khái niệm, SonarQube đọc source, áp các rule từ **Quality Profile**, đưa ra hotspot, hiển thị mô tả và hỗ trợ reviewer đưa ra quyết định theo workflow của phiên bản đang dùng.

```mermaid
flowchart TD
    A["Commit/branch được phân tích"] --> B["Scanner + SonarQube rules"]
    B --> C["Security Hotspot mới/được phát hiện lại"]
    C --> D["Reviewer đọc rule và vị trí code"]
    D --> E["Xác minh actor, data, reachability, controls"]
    E --> F{"Bằng chứng đủ kết luận?"}
    F -->|Chưa| G["Needs evidence / assigned review"]
    G --> E
    F -->|An toàn theo contract| H["Mark Safe + rationale"]
    F -->|Risk thực/thiếu kiểm soát| I["Remediate / track / risk review"]
    I --> J["Fix + test + rescan"]
    J --> K["Verified & documented"]
    H --> L["Re-review khi context thay đổi"]
    K --> L
```

Trên các phiên bản SonarQube nhất định, bạn có thể gặp trạng thái review như **To review, Acknowledged, Fixed, Safe**, hoặc cách hiển thị/tên tương đương. **Không áp các nhãn này như một state machine bất biến cho mọi edition**. Hãy nhìn workflow của giao diện và quyền tài khoản thực, nhất là khi người học dùng SonarQube Server khác phiên bản hoặc SonarQube Cloud.

### Bốn đối tượng khác nhau

- **Rule:** quy tắc giải thích mẫu mã/security-sensitive API cần review.
- **Occurrence:** một vị trí code cụ thể bị rule nhận diện trong một branch/analysis.
- **Review decision:** kết luận của con người cho occurrence trong một ngữ cảnh.
- **Security risk record:** hồ sơ lỗ hổng/rủi ro của tổ chức, có thể nằm trong issue tracker khác SonarQube.

Một rule có thể sinh nhiều occurrences. Hai occurrences có thể cùng root cause; hoặc một occurrence có nhiều dataflows/actors khác nhau. **Không đồng nhất mỗi hotspot với một vulnerability hoặc một remediation ticket.**

## 3. Phần nào SonarQube biết, phần nào con người phải bổ sung?

SAST phân tích mã nguồn mà không nhất thiết chạy ứng dụng. Một số bối cảnh quan trọng được phân tích qua call/dataflow, một số chỉ có thể chứng minh khi hiểu **nghiệp vụ và môi trường triển khai**.

| Câu hỏi | SonarQube có thể giúp | Người review cần xác minh |
|---|---|---|
| Code ở đâu? | File, line, rule message | Đúng commit/branch/module/artifact? |
| API có đặc tính nhạy cảm? | Rule mô tả API/setting | Kết quả dùng để bảo vệ gì? |
| Input từ đâu? | Một số rule/model có dataflow | User input, trusted config hay secret? |
| Có đường tới sink? | Có thể có call/dataflow evidence tùy rule | Reachability, wrapper, library behavior |
| Có kiểm soát? | Có thể nhận diện API/annotation pattern | AuthZ thực, allowlist, CSPRNG, CSP, TLS settings |
| Có lộ dữ liệu thật? | Source code có thể gợi ý log/HTTP response | Runtime context và đường phân quyền |
| Có an toàn khi deploy? | Một số cấu hình được scan | Feature flags, profiles, gateway, infra, secrets |
| Có cần sửa? | Hướng dẫn rule và remediation advice | Kết luận theo security invariant |
| Fix đã đạt? | Scanner có thể không báo lại | Regression tests và artifact sau sửa |

**Không đọc “tool thấy một dòng” thành “tool hiểu toàn bộ threat model”.** SonarQube là một phần của hoạt động AppSec, không là người phê duyệt risk acceptance.

## 4. Bắt đầu review bằng security invariant

Thay vì bắt đầu với câu “làm cách nào để đóng hotspot?”, hãy bắt đầu với **quy tắc bảo mật phải đúng**.

| Loại hotspot | Security invariant cần giữ | Ví dụ kiểm chứng |
|---|---|---|
| Ngẫu nhiên/token | Không tạo token bảo mật từ nguồn dễ dự đoán | Xác nhận sinh token bằng CSPRNG, đủ entropy và lifecycle |
| Hash/crypto | Thuật toán/phương thức phù hợp mục đích | Phân biệt checksum phi bảo mật với lưu mật khẩu |
| TLS trust | Client xác minh đúng certificate và hostname | Không có trust-all/hostname bypass trong artifact |
| CORS | Chỉ origin dự kiến được browser đọc response khi credentialed | Allowed origins rõ, credential policy và auth riêng |
| Redirect/URL | URL đích không bị client chọn ngoài phạm vi cho phép | Validate scheme/origin hoặc dùng route server-controlled |
| Logging | Không ghi bí mật/PII ngoài chính sách | Kiểm tra source/structured logger/sanitization |
| SQL/data access | Giá trị người dùng không trở thành cú pháp truy vấn | Parameter binding, identifier allowlist |
| HTML/DOM output | Untrusted text không trở thành markup/script | Context encoding/safe DOM APIs |
| Auth/session | Tài nguyên và quyền gắn đúng actor/object | ALLOW/DENY controls với fixture |
| Deserialization/XML | Input không mở quyền truy cập/hành vi ngoài policy | Parser options, type allowlist, isolation |

Một rule SonarQube cụ thể có thể phân loại thành **Vulnerability** thay vì **Security Hotspot**, hoặc không có rule cho một nhóm trong bảng. Bảng trên mô tả **cách tư duy review code nhạy cảm**, không cam kết mỗi dòng là một hotspot rule nhất định của mọi SonarQube version.

### Mẫu câu invariant hữu ích

> “Khi API nhận dữ liệu từ user A, response không thể để user B xem object của A khi B không có quyền, dù ID tồn tại.”

> “Token dùng để đặt lại mật khẩu phải đủ khó đoán, bị giới hạn thời gian, chỉ dùng một lần và không xuất hiện trong log.”

> “Client TLS phải xác minh certificate chain và hostname đúng môi trường production; cấu hình lab không được vô tình vào artifact production.”

Invariant cụ thể giúp reviewer chọn **đúng test** thay vì mở scanner và tìm cách tạo ra vài cảnh báo xanh.

## 5. Quy trình review 12 bước có thể tái hiện

Dù hotspot là về crypto, CORS hay logging, một hồ sơ tốt nên đi qua các bước sau.

1. **Đúng snapshot:** ghi project, branch, commit SHA, build/deploy profile, SonarQube analysis ID và rule ID nếu có.
2. **Đọc rule description:** hiểu vì sao API bị xem là nhạy cảm, các câu hỏi tự kiểm, cách sử dụng an toàn và hạn chế detector.
3. **Đọc code xung quanh:** function/class, caller/callee, overload, annotation, template, config và dependencies.
4. **Xác định tài sản:** secret, user record, token, session, database, đường dẫn, URL hay dữ liệu công khai?
5. **Đánh dấu trust boundary:** input do user/partner điều khiển hay hằng cấu hình do server giữ?
6. **Xác định actor và reachability:** route public/authenticated, role, tenant, feature flag, build profile.
7. **Xác định sink/output:** nơi dữ liệu được dùng như **lệnh, credential, URL, HTML, SQL, log hoặc policy**.
8. **Tìm controls:** strong random, bind parameter, sanitizer đúng context, origin allowlist, authZ, TTL, TLS chain validation.
9. **Đặt ca ALLOW/DENY hoặc safe/unsafe đối chứng:** test chứng minh code hoạt động với input hợp lệ và chặn điều sai.
10. **Tạo bằng chứng an toàn:** snippet tối thiểu không có secret, test IDs, expected/observed, artifact/version.
11. **Ra quyết định có lý do:** Safe nếu đã chứng minh; cần sửa nếu có risk; cần thêm bằng chứng nếu chưa đủ; risk acceptance theo quyền riêng.
12. **Theo dõi và đánh giá lại:** PR sửa, regression, cập nhật review khi thư viện/route/role/profile đổi.

### Không dùng một bước thay cho bước khác

- Rule description **không** là runtime proof.
- Một response `403` **không** chứng minh authZ nếu request sai token hoặc object không tồn tại.
- Một TLS test PASS trên development profile **không** chứng minh production SSL context.
- Việc kết quả không còn trong lần quét tiếp theo **không** là bằng chứng fixed nếu rule/profile/scope đổi.
- Reviewer bấm **Safe** **không** thay quyết định chấp nhận rủi ro còn tồn tại theo policy của tổ chức.

## 6. Thu thập bằng chứng: đủ hiểu, không lộ dữ liệu

Một kết luận chỉ có “đã xem, OK” không đủ sức phục vụ QA, incident response hoặc review sau sáu tháng. Ngược lại, đính kèm raw HAR chứa token hoặc ảnh chụp tài khoản thật lại gây rủi ro mới.

### Mẫu hồ sơ review cho một hotspot

```yaml
hotspot_review_id: SONAR-HS-ORDERS-017
project: orders-api
branch: main
source_commit: "approved-source-commit"
sonarqube_analysis_ref: "approved-analysis-reference"
rule_ref: "rule-id-from-active-quality-profile"
code_location_ref: "restricted-source-location"
category: CRYPTO_RANDOMNESS
security_invariant: "Reset tokens must be unpredictable"
context:
  purpose: "Password reset token creation"
  actor: "Unauthenticated account owner"
  data_class: "AUTHENTICATION_TOKEN"
  source: "Server-side token generator"
  sink: "Password reset verification"
  reachability: "Password reset workflow"
controls:
  entropy: "REVIEW_REQUIRED"
  expiry: "REVIEW_REQUIRED"
  one_time_use: "REVIEW_REQUIRED"
evidence:
  unit_test_ref: "SEC-TEST-017"
  code_review_ref: "RESTRICTED-REVIEW-017"
  runtime_test_ref: null
review:
  conclusion: NEEDS_VERIFICATION
  rationale: "Token-generation implementation must be inspected"
  owner: appsec-reviewer
  reviewed_at: "YYYY-MM-DD"
  recheck_trigger: "Authentication implementation changed"
```

**Đây là dữ liệu giả**, không phải một finding thực của hệ thống. Những trường như `REVIEW_REQUIRED`, `NEEDS_VERIFICATION`, `YYYY-MM-DD` yêu cầu người review điền chứng cứ thật. Không viết mã token, URL reset đầy đủ, user email, cookies hay source snippets chứa secrets vào YAML phổ biến.

### Evidence tối thiểu theo từng kết luận

| Kết luận | Bằng chứng cần có |
|---|---|
| **Safe sau review** | Mục đích + chứng minh không vi phạm invariant + controls + đúng artifact |
| **Cần sửa** | Đường input/sink/điều kiện và tác động đã xác minh, owner + task |
| **Needs verification** | Điều chưa biết, test/owner/hạn bổ sung, không tự đổi Safe |
| **Mitigated** | Kiểm soát bù, còn root cause không, phạm vi và thời hạn |
| **Risk accepted** | Phê duyệt riêng, risk summary, scope, compensating controls, expiry |
| **Fixed verified** | Change, regression test, scan/coverage và artifact sau sửa |

### Giữ chứng cứ đúng chỗ

- **PR comment:** một tóm tắt ngắn, category, reason, link restricted nếu cần.
- **Issue tracker:** owner, risk, action, target date, test result đã giảm dữ liệu.
- **Restricted evidence store:** source detail, line/trace, logs đã xét duyệt.
- **CI artifact:** chỉ phần đáp ứng retention và quyền truy cập.
- **SonarQube hotspot review:** rationale và tình trạng xử lý theo capability/permission thực của instance.

**Không sử dụng “đã upload chứng cứ” làm bằng chứng chất lượng review.** Bằng chứng cần liên quan trực tiếp invariant và quyết định.

## 7. Kết luận Safe: phải chứng minh điều gì?

**Safe** không phải lựa chọn mặc định khi reviewer chưa nhìn ra lỗi. Nó đòi hỏi chứng cứ rằng **cách dùng API nhạy cảm không gây ra vấn đề thuộc loại rule cảnh báo trong ngữ cảnh đã xét**.

### Quy tắc ra quyết định

- **Mục đích không phải bảo mật:** random chỉ dùng xáo trộn màu giao diện và không tác động token/quyền → có thể Safe nếu đã kiểm tra call sites và output usage.
- **Có biện pháp bảo vệ đúng lớp:** query values được bind qua prepared statement, không tạo SQL syntax → có thể không có SQLi tại đường đã xét.
- **Không reachable:** code test-only không đóng gói vào production → có thể ít rủi ro hiện tại, nhưng cần xác nhận artifact/build profile và trigger re-review; không tự coi mọi code test là Safe.
- **Có bug nhưng chưa đủ evidence:** không đánh dấu Safe; tạo task để xác minh hoặc sửa.
- **Còn lỗ hổng nhưng có WAF/CSP/ACL:** thường là **mitigated**, không là root cause fixed. Quyết định giữ lại cần risk owner.

### Những kết luận Safe yếu

> “Đội này trước giờ làm vậy.”

> “Chưa ai khai thác nên chắc an toàn.”

> “Code nằm trong private network.”

> “Sonar không có thêm vulnerability nào.”

> “Security hotspot này severity thấp.”

Các câu này thiếu ranh giới tin cậy, nguồn/đích và kiểm chứng. Có thể là một phần bối cảnh nhưng không đủ kết luận độc lập.

### Ví dụ kết luận Safe đủ cơ sở

> “`java.util.Random` chỉ được dùng để tạo thứ tự hiển thị năm biểu tượng demo. Đã xem tất cả call sites trong module `ui-demo` trên commit X và xác nhận giá trị không được ghi vào token, session ID, challenge, key hoặc quyết định phân quyền. Test `UI-RANDOM-03` xác nhận chỉ thay thứ tự hiển thị. Kết luận Safe đối với rule về randomness trong đường code này; đánh giá lại nếu thay mục đích.”

Đây là ví dụ **cấu trúc lập luận**, chưa phải kết quả review thực.

## 8. Kết luận cần sửa: tìm nguyên nhân, không chỉ “dọn hotspot”

Nếu hotspot có ý nghĩa bảo mật và code chưa đạt invariant, **remediation** phải sửa cơ chế sai. Một số ví dụ:

| Lỗi trong ngữ cảnh | Cách sửa nguyên nhân | Không nên coi là đủ |
|---|---|---|
| Reset token từ PRNG dễ đoán | CSPRNG + đủ entropy, TTL, one-time-use, rate limit | Thêm comment “secure” |
| Password lưu bằng hash tổng quát | Password KDF chuẩn có salt/cost phù hợp | Đổi MD5 sang SHA-256 một vòng |
| TLS trust-all ở production | Trust store và hostname verification đúng | Chỉ tắt log warning |
| CORS tùy tiện kèm credentials | Origin allowlist đúng + auth/CSRF riêng | Tin CORS thay server-side auth |
| Open redirect từ query | Relative route hoặc allowlist scheme/origin | Chỉ URL-encode input |
| Ghi secret ra log | Loại data nhạy cảm, giảm quyền/retention, rotate nếu lộ | Che vài ký tự trong UI |
| SQL nối input | Parameter binding/allowlist identifier | Blacklist dấu quote |
| Raw HTML/DOM từ input | Context encoding/safe DOM, sanitizer cho rich HTML | CSP một mình |
| BOLA cross-tenant | Server-side object authorization trước side effect | Ẩn nút frontend |

**Không suy rằng từng ví dụ trên chắc chắn được SonarQube phát hành dưới loại Security Hotspot**. Việc phân loại Hotspot/Vulnerability, rule name và coverage thay đổi theo Quality Profile/phiên bản. Mục đích bảng là cho reviewer thấy **nguyên nhân và fix**.

## 9. Case A — Sinh số ngẫu nhiên: UI shuffle hay reset token?

### Tình huống A1: randomness không bảo vệ tài sản

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Random;

class BannerOrder {
    List<String> shuffleForDisplay(List<String> banners) {
        List<String> copy = new ArrayList<>(banners);
        Collections.shuffle(copy, new Random());
        return copy;
    }
}
```

Nếu thứ tự banner **chỉ có tác dụng thẩm mỹ**, không tham gia challenge, allocation hay policy bảo mật, dùng PRNG thường có thể phù hợp. Reviewer vẫn phải xác minh **không có consumer bảo mật ở bước sau**. Nếu kết quả quyết định người dùng nhận quyền/tiền thưởng, ngữ cảnh đã khác.

### Tình huống A2: randomness bảo vệ tài khoản

```java
import java.util.Random;

// LAB ONLY: anti-pattern, không đưa vào hệ thống xác thực thật.
class PredictableResetCode {
    String nextCode() {
        int code = new Random().nextInt(1_000_000);
        return String.format("%06d", code);
    }
}
```

Mã trên dùng PRNG phổ thông để tạo một mã có không gian đầu ra giới hạn cho reset account. Nếu dùng làm secret xác thực, có nguy cơ bị dự đoán hoặc brute-force tùy workflow. Đánh giá thêm rate limits, attempt limits, expiry và thiết kế token.

### Cách sinh token ngẫu nhiên mạnh hơn

```java
import java.security.SecureRandom;
import java.util.Base64;

final class ResetTokenGenerator {
    private static final SecureRandom SECURE_RANDOM = new SecureRandom();

    static String create() {
        byte[] randomBytes = new byte[32];
        SECURE_RANDOM.nextBytes(randomBytes);
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(randomBytes);
    }
}
```

Đây là **một thành phần** của giải pháp, không phải password reset system hoàn chỉnh. Sản phẩm thực còn cần lưu token an toàn (ví dụ hash token đủ entropy), TTL, one-time-use, rate limiting, ràng buộc với tài khoản và audit/anti-enumeration. Không log hoặc đưa token vào report kiểm thử.

### Mẫu chứng cứ review

| Câu hỏi | Trường hợp UI | Trường hợp reset token |
|---|---|---|
| Dùng cho security control? | Không, nếu chỉ đổi thứ tự banner | Có |
| Attacker cần dự đoán output? | Không có tài sản bảo vệ | Có thể dùng để chiếm quyền |
| Cần CSPRNG? | Thường không | Có |
| Thứ cần xem ngoài API | Call sites và consumer | Token lifecycle, expiry, attempts, storage |
| Kết luận | Có thể **Safe** sau xác minh | **Cần sửa/triage** nếu dùng PRNG yếu |

### Tránh “fix” tạo vấn đề mới

Không chỉ đổi `Random` thành `SecureRandom` rồi đánh dấu fixed nếu token vẫn có **6 chữ số**, không có rate limit hoặc không hết hạn. CSPRNG cải thiện unpredictability của random source, nhưng **độ dài và lifecycle của secret** vẫn quyết định rủi ro.

## 10. Case B — Hash: checksum không bảo mật khác mật khẩu

Một hash algorithm có thể được dùng với mục đích **không phải xác thực** hoặc với mục đích **bảo vệ credential**. Review phải phân biệt.

### Trường hợp chỉ tạo khóa dedupe phi bảo mật

```java
// Ví dụ dùng hash làm nhãn nhóm nội bộ cho dữ liệu công khai.
// Không được dùng làm chữ ký, bằng chứng integrity, password hay auth token.
String previewKey = Integer.toHexString(publicText.hashCode());
```

Nếu nhãn `previewKey` chỉ giúp gộp những đoạn văn bản hiển thị, không bảo vệ quyền truy cập hay integrity, yêu cầu crypto security có thể không áp dụng cho đúng đường code ấy. Tuy nhiên `hashCode()` có collisions và không ổn định theo mọi kiểu dữ liệu; dùng nó ở mục đích sai có thể gây **bug nghiệp vụ** dù không là lỗ hổng crypto.

### Trường hợp password storage

```java
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;

// LAB ONLY: sai cho lưu mật khẩu; tránh sử dụng mã này trong sản phẩm.
byte[] passwordDigest = MessageDigest.getInstance("MD5")
    .digest(password.getBytes(StandardCharsets.UTF_8));
```

MD5 là hash tổng quát có đặc tính không phù hợp với mục đích lưu mật khẩu. Nhưng **đổi sang một lần SHA-256 cũng chưa đủ**: mật khẩu có entropy thấp cần password hashing/KDF có salt và cost như Argon2id, scrypt, bcrypt hoặc PBKDF2 được cấu hình đúng theo chính sách và thư viện được duyệt.

### Những câu hỏi để review

- Input là password, token, dữ liệu công khai, cache key hay chứng cứ integrity?
- Output hash dùng để **chứng minh điều gì** và ai có thể đưa ra collisions?
- Có salt, KDF/cost, rotation/upgrade path nếu là password?
- Có yêu cầu FIPS/compliance hay tiêu chuẩn ngành trong phạm vi sản phẩm?
- Có collision/security assumptions trong đường code khác?
- Legacy compatibility có tạo giai đoạn chuyển đổi cần biện pháp bù/hạn?

Không đánh dấu Safe chỉ vì “MD5 chạy rất nhanh” hoặc “không còn finding sau khi đổi tên helper”. Cần chứng minh đúng mục đích.

## 11. Case C — Spring CORS: origin, credentials và auth

CORS là chính sách để **trình duyệt** kiểm soát khả năng đọc response cross-origin. Nó **không phải hệ thống authorization của server** và không ngăn mọi client ngoài browser gửi request.

### Cấu hình cần review

```java
import org.springframework.web.cors.CorsConfiguration;
import java.util.List;

// LAB ONLY: policy quá rộng đối với nhiều sản phẩm.
// Đánh giá theo API exposure và cách xác thực thực tế.
CorsConfiguration config = new CorsConfiguration();
config.setAllowedOrigins(List.of("*"));
config.setAllowedMethods(List.of("GET", "POST"));
```

Một wildcard origin **không mặc nhiên là lỗ hổng nghiêm trọng** nếu API cung cấp thông tin công khai, không dùng credentials và ý đồ là cho phép đọc từ mọi trang. Nhưng với dữ liệu người dùng hoặc cookie/session, phải xem **CORS origin matching, credentialed requests và CSRF/authorization** rất kỹ. Các framework có thể từ chối những tổ hợp cấu hình không hợp lệ như wildcard origin đi cùng credentials; lỗi cấu hình không tự tạo ra phản hồi có credential.

### Ví dụ policy cho web client thuộc quyền

```java
import org.springframework.web.cors.CorsConfiguration;
import java.util.List;

CorsConfiguration config = new CorsConfiguration();
config.setAllowedOrigins(List.of("https://app.example.test"));
config.setAllowedMethods(List.of("GET", "POST"));
config.setAllowedHeaders(List.of("Content-Type", "Authorization"));
config.setAllowCredentials(true);
```

Domain `app.example.test` là **địa chỉ minh họa**, không phải host có thật để quét. Đoạn code chỉ tạo một `CorsConfiguration`; ứng dụng phải gắn nó với filter/router và vẫn thực hiện **authentication, authorization và CSRF controls** phù hợp.

### Test đối chứng an toàn trên staging được phép

| Ca | Request origin | Actor | Dự kiến theo contract |
|---|---|---|---|
| `CORS-01` | Allowed web origin | Đăng nhập đúng | Response có headers CORS cần thiết |
| `CORS-02` | Origin ngoài danh sách | Session có hiệu lực | Browser không được cấp quyền đọc cross-origin |
| `CORS-03` | Allowed origin | Không có quyền object | Server vẫn trả DENY theo authZ |
| `CORS-04` | Preflight hợp lệ | Có headers được phép | Policy và method/headers nhất quán |
| `CORS-05` | Origin giả/không mong đợi | Không auth | Không tự dựa CORS thay auth |

**Quan trọng:** Một `curl` trả response không chứng minh browser thực thi chính sách CORS giống trình duyệt. Dùng browser integration test hoặc kiểm tra headers với oracle đã xác định; không dùng “request server nhận được” làm bằng chứng cross-origin data exposure.

### Khi kết luận Safe?

Ví dụ API public metadata cố ý hỗ trợ mọi origin, không mang thông tin xác thực và không dùng CORS thay server-side controls. Kết luận cần nêu rõ **tài sản, dữ liệu công khai, auth model và mục đích mở origin**. Nếu API có dữ liệu cá nhân, vẫn phải kiểm chứng trên đúng artifact trước khi phê duyệt.

## 12. Case D — TLS trust và hostname verification

Các API bỏ qua kiểm tra certificate hoặc hostname có thể làm tăng nguy cơ **man-in-the-middle**, đặc biệt khi client kết nối tới service nhạy cảm. Dù SonarQube hiển thị dưới loại nào, đây là nhóm code cần review cẩn thận.

### Anti-pattern nhận diện trong source

```java
import javax.net.ssl.HostnameVerifier;
import javax.net.ssl.SSLSession;

// LAB ONLY: không dùng trong ứng dụng production.
HostnameVerifier insecureVerifier = new HostnameVerifier() {
    @Override
    public boolean verify(String host, SSLSession session) {
        return true; // Bỏ xác minh hostname của máy chủ TLS.
    }
};
```

**Không coi việc “chỉ dùng trong môi trường thử nghiệm” là an toàn ngay lập tức.** Phải xác nhận:

- Code này có được build/deploy trong production artifact không?
- Có môi trường hoặc flag nào vô tình bật được?
- Test profile có quyền gọi service nhạy cảm hoặc dùng credential thật không?
- Có log/endpoint khiến người ngoài gọi được đường client dùng verifier này không?
- Có cơ chế test trust store/certificate hợp lệ thay thế không?

### Hướng sửa chính

- Dùng **certificate chain verification và hostname verification** theo TLS stack/framework được duyệt.
- Với CA nội bộ, thiết lập trust store/certificate phù hợp, không trust-all.
- Có cơ chế test certificates và mock servers cho lab.
- Xác nhận cấu hình production không thể bật unsafe verifier.
- Thêm integration test kết nối tới server có certificate/hostname sai **trong lab** và bảo đảm client từ chối.

### Bằng chứng đủ để đóng hotspot

Có source snapshot, nơi khởi tạo TLS client, cách cấu hình trust store, artifact/feature flags và test chứng minh verifier không bị bỏ qua trong production. Không dựa vào phát biểu “service chỉ nội bộ” để bỏ qua toàn bộ TLS verification.

## 13. Case E — Redirect và URL nhận từ người dùng

Redirect có thể là chức năng hợp lệ sau login, nhưng nếu URL đích do user điều khiển không có kiểm soát, có thể dẫn đến **open redirect/phishing**. Nếu URL được server dùng để gửi HTTP request, threat model chuyển sang **SSRF** và yêu cầu thêm kiểm soát mạng.

### Code cần review

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

// LAB ONLY: ví dụ redirect đích không được xác thực.
@GetMapping("/continue")
String continueTo(@RequestParam String next) {
    return "redirect:" + next;
}
```

Reviewer phải xác định:

- `next` do client gửi, server config hay trusted state?
- Có scheme/origin allowlist hoặc chỉ cho phép relative route?
- Redirect xảy ra sau login, logout, OAuth callback hay tương tác trả tiền?
- URL có thể chứa fragment, userinfo, backslashes, protocol-relative form hoặc encoding mơ hồ?
- Có nhiều lớp decode/normalize dẫn đến bypass?
- Có một redirect an toàn cố định thay cho dynamic URL không?

### Hướng thiết kế an toàn hơn

```java
// Ví dụ nguyên tắc: chỉ map một giá trị enum được duyệt
// thành route do server kiểm soát, không dùng URL raw từ client.
String redirectFor(String destination) {
    return switch (destination) {
        case "orders" -> "redirect:/orders";
        case "profile" -> "redirect:/profile";
        default -> "redirect:/home";
    };
}
```

Đoạn trên là ví dụ dùng **server-controlled fixed routes**, không phải toàn bộ xử lý OAuth redirect hoặc SSRF. Nếu cần external redirect hợp lệ, validate scheme, origin, đường dẫn và cấu hình bằng cơ chế URL parsing chuẩn được test, không chỉ so prefix string.

### Redirect khác SSRF

| Người thực hiện request | Nguy cơ | Kiểm soát chính |
|---|---|---|
| Browser đi theo `Location` | Open redirect/phishing, đôi khi token leak | Server-controlled route/redirect allowlist |
| Server tự fetch URL | SSRF tới internal services/metadata endpoints | Network egress, DNS/IP validation, allowlist và redirects |
| JavaScript điều hướng browser | Phishing/unsafe scheme/DOM URL context | URL policy và safe assignment |

**HTML escaping hoặc URL encoding không thay kiểm soát scheme/origin**. Đánh dấu Safe phải có phép kiểm chứng đúng loại URL sink.

## 14. Case F — Logging dữ liệu nhạy cảm

Logger có thể ghi request metadata phục vụ vận hành, nhưng nếu ghi access token, password, cookie hoặc dữ liệu cá nhân không được phép, nó tạo **đường rò rỉ** sang log pipeline/observability.

### Ví dụ anti-pattern

```java
// LAB ONLY: không ghi Authorization header thật ra log.
String authorization = request.getHeader("Authorization");
logger.info("Auth header: {}", authorization);
```

**Nguy cơ:** Token có thể bị ghi vào hệ thống tập trung, bản sao lưu, chat thông báo lỗi hoặc dashboard có quyền đọc rộng hơn service. Cần kiểm tra log levels, middleware, redaction, retention và user roles.

### Hướng sửa

```java
// Log metadata an toàn hơn thay vì raw credential.
// requestId nên được tạo/kiểm soát theo logging policy.
logger.info("Request accepted. requestId={}", requestId);
```

Không cho rằng mọi `requestId` vô hại nếu nó được copy từ input user và chứa data bất thường; logging vẫn cần sanitize/format theo policy.

### Bằng chứng review

- Đã rà soát chính xác data class của biến được log.
- Có test bảo đảm canary token **không xuất hiện** ở log được phép kiểm.
- Có chính sách retention, access controls và log scrubbing phù hợp.
- Nếu secret thật từng bị lộ, cần đánh giá **rotation/revocation và incident handling**; xóa dòng log trong code không thu hồi secret đã bị phát tán.
- Không đính kèm raw log/token vào SonarQube comment.

### Một hotspot có thể Safe khi nào?

Một logger chỉ ghi thông tin thống kê đã xử lý và không có secret/PII hoặc định danh nhạy cảm, với code path và schema logging được xác minh, có thể an toàn cho policy đó. Kết luận phải gắn **class dữ liệu thật**, không chỉ nhãn “debug”.

## 15. Case G — HTML/DOM, template và input context

Người dùng có thể gửi văn bản chứa `<em>` hoặc dấu quote để tìm kiếm/bình luận. Nó không tự là XSS; rủi ro xuất hiện khi dữ liệu được đưa vào **parser thực thi cú pháp** thay vì hiển thị như text.

### Spring Thymeleaf: text escaping và raw output

```html
<!-- Ví dụ: text thông thường của người dùng -->
<p th:text="${comment}">Comment preview</p>

<!-- Cần review nếu comment từ dữ liệu không tin cậy -->
<div th:utext="${commentHtml}"></div>
```

Trong Thymeleaf, `th:text` được dùng cho text output với escaping phù hợp HTML context; `th:utext` có thể đưa HTML **không được escape** vào output. Với rich HTML, cần sanitizer/allowlist thích hợp trước khi dùng raw output, cộng test regression cho các element/attributes được phép.

### JavaScript DOM text và HTML parsing sinks

```javascript
// Text-only field: hiển thị như dữ liệu, không phân tích HTML.
document.querySelector("#notice").textContent = apiResult.message;

// REVIEW: parse dữ liệu thành HTML nếu message không đáng tin.
document.querySelector("#notice").innerHTML = apiResult.message;
```

Công cụ SAST có thể gắn finding tại `innerHTML`, nhưng reviewer phải xác minh **source có attacker-controlled hay không**, context và sanitization. Một hằng template đáng tin khác với response message do user điều khiển.

### Test marker vô hại trên staging được cấp phép

```text
<em data-security-probe="hs-review-001">TEST_ONLY_MARKER</em>
```

Với text-only field, expected:

- Marker xuất hiện nguyên dạng như text.
- Không có element `em[data-security-probe="hs-review-001"]` mới trong DOM.
- Request đã tới đúng route/actor; không chỉ là login error hoặc 404.
- Không phát sinh side effect hoặc lộ dữ liệu của người khác.

**Kết luận đúng:** Element xuất hiện trái contract là **HTML injection**. Chỉ test marker vô hại chưa chứng minh JavaScript execution/XSS đầy đủ; muốn đánh giá sâu phải theo chương trình kiểm thử được phê duyệt.

## 16. Case H — SQL và truy vấn động: phân biệt dữ liệu với cú pháp

Một truy vấn SQL có thể được tạo động để thêm filter/sort hợp lệ. Vấn đề bảo mật không nằm ở việc **truy vấn có thay đổi**, mà ở việc input không tin cậy có trở thành **cú pháp SQL** hoặc identifier không được allowlist.

### Ví dụ không an toàn — chỉ để rà source trong lab

```java
// LAB ONLY: không triển khai query raw với HTTP input như sau.
String sql = "SELECT id FROM orders WHERE name = '" + userName + "'";
return jdbcTemplate.queryForList(sql);
```

### Ví dụ an toàn hơn cho giá trị dữ liệu

```java
return jdbcTemplate.queryForList(
    "SELECT id FROM orders WHERE name = ?",
    userName
);
```

Dấu `?` đại diện cho **giá trị** được bind. Nếu cần chọn cột sort, không ghép raw `sortField` từ request trực tiếp vào query; map giá trị client sang danh sách **server-approved identifiers**.

### Những câu hỏi reviewer phải trả lời

- `userName` được lấy từ `@RequestParam`, body, event hay server constant?
- Helper cuối dùng prepared statements hay đưa string vào `Statement.execute`?
- Có một bước “escape SQL” tùy biến với nhiều overload khó kiểm soát?
- ORM framework có hỗ trợ bind parameters trong query này?
- Query identifier/sort direction có do user chọn và có allowlist không?
- Có code path/feature flag nào thay prepared query bằng raw query không?
- Test có phân biệt ALLOW hợp lệ và input dạng văn bản chứa quote được lưu đúng không?

**Không đồng nhất mọi SQLi với Security Hotspot**: SonarQube có thể phân loại các rule cụ thể thành **Vulnerability** hoặc có taint analysis tùy khả năng triển khai. Khi review, dùng **nguyên tắc phân tích nguyên nhân và bằng chứng** cho bất kỳ finding loại nào.

## 17. Quy trình thao tác SonarQube: từ dashboard tới quyết định

Người review cần đọc cả **điểm code bị chỉ ra** và **trạng thái ứng dụng**. Một quy trình chung, không phụ thuộc vào tên nút của phiên bản, gồm:

1. Mở project và **branch/PR** tương ứng với commit cần đánh giá.
2. Chọn khu vực chứa **Security Hotspots** trong kết quả phân tích.
3. Lọc theo trạng thái **chưa review**, mức ưu tiên review, rule, module hoặc new code nếu có.
4. Mở một hotspot cụ thể để xem **rule description, location, code context** và hướng dẫn đánh giá.
5. Xem **đường gọi liên quan** từ IDE/repo tại cùng commit, không chỉ 5 dòng SonarQube hiển thị.
6. Ghi **security invariant** theo loại sink.
7. Xác nhận actor, data class, trust boundary, env/config và controls.
8. Nếu cần, chạy test unit/API/browser an toàn trên artifact được phép.
9. Đặt reviewer/owner, ghi nhận kết luận và **link bằng chứng restricted**.
10. Sử dụng **trạng thái review được UI phiên bản đó cung cấp** để lưu quyết định đúng nghĩa.
11. Tạo remediation ticket hoặc risk acceptance workflow bên ngoài nếu phát hiện rủi ro.
12. Kiểm tra report/quality gate sau khi analysis mới hoàn tất; không cập nhật trạng thái chỉ dựa vào cache UI.

### Tại sao phải kiểm tra branch/PR?

Một hotspot trên `main` có thể đã được sửa ở nhánh feature nhưng chưa merge. Ngược lại, một PR có thể tạo đường reachable mới tới API cũ ở file không đổi. Nếu reviewer mở sai branch và chọn Safe, **bằng chứng không còn gắn với snapshot cần đánh giá**.

### Review permissions

Không mặc định mọi developer có quyền đổi review status, gán issue hoặc thay quality gate. SonarQube có quyền project/global/security role theo phiên bản/edition; tổ chức cần phân công người được phê duyệt, nhất là khi kết luận **Safe** cho code liên quan authentication hoặc cryptography.

### Không thay thế audit record bằng một bình luận trống

Bấm một trạng thái mà không ghi lý do có thể đáp ứng **một phần trạng thái UI**, nhưng không đáp ứng quy trình kiểm chứng. Nên ghi rule, snapshot, context, expected/actual, reviewer, ngày, test refs và điều kiện mở lại.

## 18. Hiểu trạng thái review và sự khác nhau giữa “Safe”, “Fixed”, “Acknowledged”

Một số phiên bản SonarQube hiển thị các trạng thái như `To review`, `Acknowledged`, `Fixed`, `Safe`. Tên cụ thể, quy tắc chuyển trạng thái và tính năng audit có thể khác; hãy đối chiếu **UI/documentation của phiên bản đang chạy** trước khi tự động hóa.

| Ý nghĩa nghiệp vụ | Nhãn có thể gặp | Khi nào phù hợp | Điều không được hiểu lầm |
|---|---|---|---|
| Chưa đánh giá đủ | To review / pending | Mới phát hiện hoặc chưa có người review | Không phải “lỗ hổng đã xác nhận” |
| Đã thấy rủi ro, chưa sửa xong | Acknowledged / needs action | Có lý do, owner và hướng xử lý | Không đồng nghĩa Safe |
| Đã sửa code | Fixed / resolved | Có patch, chạy lại và test xác minh | Alert mất do exclude không là fix |
| An toàn trong ngữ cảnh đã xét | Safe | Có evidence giải thích vì sao invariant giữ | Không phải miễn trừ mọi thay đổi tương lai |
| Chưa đủ điều kiện kết luận | Needs verification (workflow nội bộ) | Cần test thêm, thời hạn và owner | Không ép chọn Safe để tăng metric |
| Được chấp nhận rủi ro tạm | Accepted risk (hệ thống risk management) | Có approver, scope, expiry, compensating control | Không tự gán cùng ý nghĩa với Safe |

### Một điểm về “Acknowledged”

Nếu code dùng weak TLS config ở production và chưa khắc phục, reviewer có thể ghi nhận đã hiểu **vấn đề tồn tại**. Việc đã mở hotspot hay đã acknowledged **không có nghĩa rủi ro đã được chấp nhận bởi người có thẩm quyền**. Đội phải theo remediation SLA hoặc quy trình ngoại lệ riêng.

### Khi hotspot đã xử lý không còn xuất hiện

Có ít nhất bốn khả năng:

- Code thực sự được sửa, query/rule vẫn chạy và regression PASS.
- File đổi đường dẫn hoặc khỏi scope.
- Quality Profile/rule bị tắt.
- Build/scanner không gửi source/covariates đủ cho analysis.

Chỉ trường hợp đầu mới là căn cứ tốt để tuyên bố **Fixed Verified**. Không dùng sự biến mất của alert như bằng chứng độc lập.

## 19. Phân biệt False Positive, Safe Hotspot và Accepted Risk

Ba nhãn thường bị dùng thay nhau nhưng có bản chất khác nhau.

### Hotspot “Safe”

Rule đã chỉ đúng một API nhạy cảm. Sau review xác định **mục đích và controls khiến cách dùng đó phù hợp**. Ví dụ random dùng chỉ để shuffle thông tin không liên quan security.

### False Positive

Cảnh báo mô tả một đường lỗ hổng không đúng hoặc không áp dụng. Ví dụ một detector suy dữ liệu đến sink nhưng trong thực tế path đã parameterized qua overload được kiểm chứng. Đối với Security Hotspots, kết quả “Safe” nhiều khi là **mục đích hợp lệ của review**, không phải “rule bị lỗi”; chỉ dùng nhãn FP nếu đúng ngữ nghĩa và quy trình.

### Accepted Risk

Lỗ hổng/rủi ro **còn thật**, nhưng organization quyết định duy trì tạm với kiểm soát bù, owner, approval và expiry. Không nên đánh dấu Safe để **ẩn một rủi ro được chấp nhận**.

### Tình huống phân loại

| Tình huống | Cách xử lý đúng |
|---|---|
| `Random` cho UI shuffle, không ảnh hưởng bảo mật | Safe có rationale và scope |
| `Random` sinh reset token trên public endpoint | Remediate; không Safe |
| TLS trust-all chỉ còn trong test helper nhưng được đóng gói production | Cần rà deployment/reachability, không kết luận Safe từ tên file |
| Crypto legacy chưa sửa vì compatibility | Remediation + risk acceptance hợp lệ, không gắn FP |
| Rule báo raw HTML nhưng input là hằng trusted constant | Có thể Safe/FP sau verification tùy rule semantics |
| SonarQube thấy 0 hotspot vì rule disabled | SCAN/RULE COVERAGE GAP, không là “có bằng chứng an toàn” |
| Scanner báo `Safe` trước đó, giờ input có thể user-controlled | Re-review, có thể reopen và sửa |

**Nguyên tắc:** Mọi quyết định phải đúng security invariant và review record, không chọn nhãn vì nó làm dashboard đẹp hơn.

## 20. Quality Profile quyết định hotspot nào được tìm

**Quality Profile** là tập rules và cấu hình áp dụng cho ngôn ngữ/project. Việc một rule loại Security Hotspot có được kích hoạt hay không ảnh hưởng trực tiếp đến những gì xuất hiện trong SonarQube.

### Phân biệt các khái niệm

| Khái niệm | Chức năng | Tác động |
|---|---|---|
| Quality Profile | Chọn rules hoạt động theo language | Rule disabled → không có finding mới từ rule ấy |
| Analysis scope | File và module scanner cung cấp/phân tích | Source thiếu → hotspot không xuất hiện |
| Security Hotspot review workflow | Đánh giá từng occurrence | Chuyển kết quả từ “chưa review” sang quyết định |
| Quality Gate | Điều kiện để đạt trạng thái chất lượng | Có thể yêu cầu hotspot review metric theo new code |
| New Code Definition | Xác định phần mã được xem là “mới” theo policy | Ảnh hưởng scope của new-code metrics/PR checks |
| Project/branch analysis | Snapshot và nhánh được server ghi nhận | Cần gắn finding với đúng commit/artifact |

**Quality Profile và Quality Gate không phải một.** Profile quyết định **cái gì sẽ được kiểm**; gate quyết định **điều kiện nào phải thỏa**. Một Quality Gate yêu cầu 100% hotspot được review nhưng rule/profile không bao phủ code quan trọng có thể tạo “xanh” giả.

### Checklist cho một profile

- Profile có rule đúng ngôn ngữ/framework đang chạy?
- Những hotspot rules quan trọng có bị disable vì “nhiều noise” không?
- Có profile riêng Java/Kotlin, JS/TS, configuration languages không?
- Khi nâng SonarQube/rule engine, danh sách rules/semantics có thay đổi?
- Có custom review policy khi bật/tắt một nhóm rule?
- Có ai phê duyệt việc suppress/exclude paths trong analysis properties?
- Có scan project/branch mới/PR với đúng profile không?
- Có positive/negative fixture bảo đảm rule behavior qua phiên bản không?

### Đừng tự giảm số hotspot bằng cách tắt rule

Nếu review backlog quá lớn, hãy phân nhóm theo risk, thực hiện triage batch có kiểm soát, đào tạo review và tối ưu detector khi thật sự có false positives. **Tắt rule hoặc loại folder để giảm KPI** làm giảm khả năng phát hiện, không làm sản phẩm an toàn hơn.

## 21. Quality Gate: “Security Hotspots Reviewed” khác “Security Rating”

Một số phiên bản SonarQube cung cấp các metric/điều kiện như **Security Hotspots Reviewed (%)** và **Security Rating** hoặc tiêu chí liên quan. Tên, điều kiện mặc định, áp dụng trên overall/new code và khả năng cấu hình **phụ thuộc phiên bản/edition/instance**; không assume toàn bộ SonarQube đều hiển thị giống nhau.

### Vì sao cần tách?

- **Security Hotspots Reviewed:** tập trung **mức độ đã có quyết định review** cho các hotspot thuộc mẫu số metric.
- **Security Rating / Vulnerabilities:** đo đánh giá theo các vấn đề bảo mật mà SonarQube phân loại là vulnerabilities theo cấu hình/metrology của phiên bản.
- **Code coverage:** tỷ lệ tests/lines/conditions theo cách hệ thống đo.
- **Quality Gate PASS:** các điều kiện đã cấu hình hiện được thỏa; không là chứng nhận “không có lỗ hổng”.

Một dự án có thể đạt **100% hotspot reviewed** vì reviewer đã đưa ra kết luận cho mọi hotspot, nhưng vẫn có **vulnerabilities** hoặc các hotspot được acknowledged là cần sửa. Ngược lại, một dự án có **0 hotspots** có thể do rule không chạy hoặc code chưa được scan.

### Chính sách review trên new code

Một Quality Gate có thể yêu cầu **review hết các hotspot trên new code**, nhằm tránh để rủi ro mới đi vào nhánh chính không ai xem. Tuy nhiên:

1. Metric phải dựa trên **new-code definition phù hợp**.
2. Project phải có rules/analysis scope/branch đúng.
3. Có **owner và bằng chứng** cho quyết định review.
4. Reviewer không được đánh dấu Safe vô căn cứ để cho PR xanh.
5. Với vulnerability confirmed, vẫn phải có gate/security policy riêng.
6. Với backlog cũ, phải có triage/SLA, không chỉ bỏ qua vì ngoài new code.
7. Một hotspot “reviewed” không tương đương “fixed”.

### Công thức giải thích khái niệm

\[
\text{Review Coverage} =
\frac{\text{Hotspots đã được review trong phạm vi metric}}
{\text{Tổng hotspots thuộc phạm vi metric}}
\times 100\%
\]

Đây là **công thức khái niệm**, không mô tả tất cả cách SonarQube tính metric trong mọi phiên bản. Cần xem quy định của instance khi mẫu số bằng 0, thay đổi rule/branch hoặc cách trạng thái `Acknowledged` được tính.

### Đừng đo chương trình AppSec bằng một tỷ lệ duy nhất

Nên báo cùng:

- Số hotspot mới/chưa review, tuổi và owner.
- Phân bố **Safe / cần xử lý / chưa đủ evidence** theo policy.
- Số vulnerabilities confirmed, mức độ phơi nhiễm và SLA.
- Số false positives có bằng chứng và suppression.
- Coverage theo language/module/rules và scan health.
- Kết quả DAST/API test đối với các security invariants quan trọng.
- Số findings fixed verified/reopened sau thay đổi.

## 22. New code, PR và xử lý hotspot tồn đọng

Một tổ chức mới bật SonarQube có thể thấy rất nhiều hotspot trên code cũ. **Nếu yêu cầu chặn mọi PR vì mọi hotspot lịch sử**, nhóm có thể không thể merge. **Nếu bỏ qua toàn bộ để “đảm bảo tốc độ”**, backlog sẽ tồn tại mãi.

### Hai vòng quản trị

| Vòng | Mục tiêu | Điều kiện |
|---|---|---|
| PR/new-code | Không đưa code nhạy cảm mới chưa review vào main | Review chất lượng + scanner khỏe + branch gate |
| Full analysis định kỳ | Tìm/đánh giá code cũ và rule mới | Có inventory, owner, triage backlog |
| Trước release | Đánh giá rủi ro sản phẩm đang deploy | Confirmed critical, expiry waivers, scan freshness |
| Sau sửa | Chứng minh fix/regression đúng artifact | Test và scan scope tương đương |

### Khi nào một hotspot “cũ” phải được review lại?

- PR thay caller/source nhưng sink nằm ở dòng không đổi.
- Route/public exposure hoặc feature flag đổi.
- Framework/security policy hoặc trusted proxy đổi.
- Token/logging/storage usage đổi mục đích.
- Rule engine/Quality Profile được nâng và semantics thay đổi.
- Một incident hoặc DAST test tìm ra tác động mới.
- Generated code/templates đổi và xuất hiện đường source/sink mới.

**Dòng không thay đổi không đồng nghĩa ngữ cảnh không thay đổi.** Một hotspot được đánh dấu Safe trên commit X có thể không còn Safe trên commit Y nếu dataflow hoặc quyền truy cập đã đổi.

### Backlog review có owner và hạn

Mỗi hotspot chưa review cần có reviewer chịu trách nhiệm, mức độ ưu tiên theo data class/exposure, hạn và câu hỏi còn thiếu. Nếu kết luận có rủi ro thật, mở remediation ticket và không giữ kết quả mãi ở trạng thái “đã review nhưng chưa làm gì”.

## 23. Tích hợp SonarScanner vào pipeline không chỉ là chạy một lệnh

Một pipeline có thể gửi analysis tới SonarQube Server thông qua **SonarScanner CLI**, scanner cho Maven/Gradle/.NET hoặc tích hợp khác. Cách setup phù hợp **ngôn ngữ, build tool và phiên bản**. SonarQube phân tích source, nhưng một số ngôn ngữ cần bytecode/build information hoặc cấu hình source paths rõ ràng.

### Hai mặt của scan cần kiểm

**Build/source health:**

- Đúng commit/project key, branch, source roots, languages/modules.
- Với Java, compiled classes và source/binaries mapping đúng theo scanner/plugin.
- Với JS/TS, paths/TypeScript config và excluded generated/dist/vendor có lý do.
- Scanner và server versions/plugin/rules tương thích.
- Analysis không bị lỗi nhưng pipeline đã che lỗi bằng wrapper.
- Có phân biệt test files với production source và coverage reports.

**Quality/security review health:**

- Quality Profile thực sự chứa hotspot rules phù hợp.
- Quality Gate đang áp vào branch/new-code scope đúng.
- SonarQube server đã **xử lý xong analysis** trước khi CI đọc gate.
- Người review có quyền và có hồ sơ review.
- Có các findings còn mở, suppression/exclusions có lý do.
- Bằng chứng rủi ro không bị phát tán qua logs/reports.

### Sơ đồ điều phối

```mermaid
flowchart LR
    A["Checkout đúng commit"] --> B["Build/test/scan setup"]
    B --> C["SonarScanner gửi phân tích"]
    C --> D["SonarQube Server xử lý"]
    D --> E["Quality Profiles + findings"]
    E --> F["Hotspot human review"]
    E --> G["Quality Gate metrics"]
    F --> H["Evidence + remediation issue"]
    G --> I{"CI policy/branch gate"}
    H --> I
    I -->|PASS| J["Merge/promote theo policy"]
    I -->|FAIL/REVIEW| K["Sửa, xác minh hoặc approval có quyền"]
```

**Một job SonarScanner exit 0 không có nghĩa SonarQube Quality Gate đã PASS.** Analysis có thể được xử lý bất đồng bộ. CI cần chờ/kết nối đúng trạng thái gate theo tích hợp được tổ chức sử dụng, không suy từ “upload thành công”.

## 24. Ví dụ pipeline SonarQube cho Java/Spring: chỉ là khung tham khảo

Giả định repository lab dùng Maven và đã được cấp SonarScanner for Maven phù hợp với SonarQube Server. Ví dụ:

```bash
# Chỉ dùng trong repository đã được cho phép.
# SONAR_HOST_URL, SONAR_TOKEN đến từ secret/CI configuration an toàn.
# Plugin SonarScanner for Maven phải có sẵn và tương thích.
./mvnw -B verify sonar:sonar \
  -Dsonar.projectKey=orders-lab \
  -Dsonar.qualitygate.wait=true
```

**Quan trọng trước khi copy-paste:**

- `SONAR_TOKEN` và `SONAR_HOST_URL` là các tên biến môi trường thường dùng trong một số scanner/tích hợp; xác minh scanner version thực **đọc được** chúng.
- `sonar.qualitygate.wait=true` là cách chờ gate trong những tích hợp scanner hỗ trợ; có thể yêu cầu timeout, quyền và server readiness. Đừng mặc định mọi scanner/runtime áp dụng giống nhau.
- `mvnw` là Maven wrapper **do project cung cấp**; trên Windows dùng invocation khác. Nếu project là Gradle, dùng integration tương ứng, không copy lệnh Maven.
- `orders-lab` chỉ là project key giả, không phải project thật.
- Maven/plugin versions, security profiles và edition-specific features (như PR/branch analysis) phải được đối chiếu với SonarQube đang dùng.
- Đừng đặt token trực tiếp trong command arguments, config file committed hoặc logs.
- `verify` có thể chạy integration tests có side effects tùy project; đảm bảo build pipeline/test setup đã được duyệt và fixture an toàn.
- Không chạy scan trên branch không tin cậy với privileged credentials không cần thiết.

### Cấu trúc CI minh họa

```yaml
name: sonarqube-hotspot-review-example

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  analyze:
    runs-on: ubuntu-latest
    timeout-minutes: 50
    env:
      SONAR_HOST_URL: ${{ vars.SONAR_HOST_URL }}
      SONAR_TOKEN: ${{ secrets.SONAR_TOKEN }}
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Setup Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"

      - name: Maven build and Sonar analysis
        run: |
          chmod +x ./mvnw
          ./mvnw -B verify sonar:sonar \
            -Dsonar.projectKey=orders-lab \
            -Dsonar.qualitygate.wait=true
```

**Đây là skeleton minh họa, không phải workflow production-ready.** Cần pin actions theo commit hash/digests đã duyệt, cài/khóa Sonar Maven plugin version, quản lý secrets/permissions, kiểm tra scanner/server compatibility, và xử lý feature availability. Điều kiện Quality Gate **không tự kiểm tra nội dung rationale của từng hotspot**, trừ khi tổ chức có workflow/review gates riêng.

### Vì sao không viết auto “mark Safe all hotspots”?

Việc đặt Safe tự động hàng loạt để thỏa review metric **không có bằng chứng ngữ cảnh**. Nó biến điều kiện chất lượng thành thủ tục hình thức. Nếu muốn tự động hóa, hãy tự động **tạo ticket, gán owner, kiểm tra trạng thái/số lượng**, không tự phán xét an toàn chỉ từ rule ID.

## 25. Phối hợp SonarQube, Semgrep, CodeQL và ZAP mà không đếm trùng

Mỗi công cụ quan sát một phần thực tế. Khi SonarQube chỉ ra một Security Hotspot, những nguồn khác có thể **bổ sung chứng cứ**, nhưng không phải mọi hotspot đều yêu cầu chạy cả ba.

| Bài toán | SonarQube | Semgrep | CodeQL | ZAP / API tests |
|---|---|---|---|---|
| API sinh reset token bằng PRNG | Nhắc review API nhạy cảm | Rule tùy biến cho token flows | Có thể bổ sung dataflow nếu query/model phù hợp | API behavior, token lifecycle tests |
| Hash ở password storage | Xác định code cần rà soát | Pattern/taint rule phù hợp | Query/model cho crypto misuse khi có | Không thể suy hash algorithm từ HTTP response |
| TLS trust-all | Source/config hotspot/vulnerability tùy rule | Pattern cho unsafe verifier | Dataflow/API misuse query tùy suite | TLS test lab, staging configuration |
| CORS wildcard | Config review | Framework config patterns | Có thể có query phù hợp | Browser/preflight/response header checks |
| Open redirect | Source rule/review | Rule cho unsafe URL return | Source-to-sink flow khi model hỗ trợ | Staging test theo allowlist |
| SQLi | Có thể là vulnerability theo rule | Source/sink review | Source-to-sink codeflow | Safe synthetic DB/endpoint assertions |
| Raw DOM HTML | Unsafe sink patterns | Rule cho `innerHTML` | JS/TS dataflow query | Browser DOM marker assertion |
| BOLA/tenant bypass | Chỉ một phần từ code pattern | Custom policy rules | Custom models/queries nếu khả thi | API ALLOW/DENY test với actor/object fixture |

**Một rule cụ thể có thể không có trong sản phẩm/edition/query pack hiện tại.** Bảng nêu cách **thiết kế phép kiểm bổ sung**, không phải cam kết mỗi công cụ luôn phát hiện từng trường hợp.

### Dedupe đúng root cause

Một raw SQL path được SonarQube và CodeQL báo tại cùng helper có thể là **một canonical finding** với hai bằng chứng. Ngược lại, cùng helper được gọi từ public route và admin route có hai **đường khai thác với tác động khác nhau**; không gộp đến mức mất actor/reachability.

### Không dùng số tool như chỉ số an toàn

Có bốn công cụ nhưng không có tài khoản test đúng hoặc test source/sink thật vẫn có thể tạo nhiều alerts vô ích và false negatives. Chất lượng nằm ở **coverage, context và hành động sửa**.

## 26. DAST có thể xác minh hotspot tới đâu?

DAST quan sát ứng dụng **đang chạy**, thường không thấy trực tiếp mọi chi tiết source code. Vì vậy, cần chọn đúng câu hỏi và giới hạn:

### Case CORS

ZAP passive hoặc browser/API test có thể kiểm tra response headers và CORS behavior với origin trong/ngoài allowlist. Nhưng phải xác nhận request tới **endpoint thật, đúng deployment, đúng role/session**.

### Case TLS

Một test client có thể chứng minh kết nối tới test server sai certificate/hostname bị từ chối. ZAP chỉ quan sát được traffic nằm trong proxy/scope; không mặc nhiên phát hiện mọi TLS client nội bộ gọi out-bound service.

### Case DOM output

Browser test kiểm tra marker được render thành **text** hay element/attribute ngoài contract; không cần payload thực thi để chứng minh lỗi HTML parsing ở plain-text sink.

### Case reset token

ZAP có thể không tự đánh giá entropy/CSPRNG của token. Kết luận cần source review và unit/integration tests về lifecycle, không dựa vào một alert HTTP.

### Case authorization

ZAP generic không tự biết business invariant của mỗi object. Dùng API tests với **buyer A tạo object fixture → buyer A ALLOW → buyer B DENY**, đo status/body/side effects. Một response 401 do không đăng nhập là **test setup incomplete**, không chứng minh BOLA đã an toàn.

### Nguyên tắc safe staging

- Có phê duyệt host/paths/roles và test window.
- Không dùng production accounts, payment/email/webhook thật.
- Active scan chỉ khi có owner approval, rate budget, kill switch và reset.
- Không follow redirect ra host ngoài scope.
- Không thu hoặc publish raw tokens/HAR/cookies.
- Khi session mất hiệu lực hoặc app trả 429/503, đánh dấu **SCAN_INCOMPLETE** thay vì tăng tải.

**Kết luận:** DAST giúp kiểm chứng behavior cho một số hotspot, nhưng không thay **source/context review**.

## 27. Governance: ai review, ai chấp nhận rủi ro, ai chứng minh fixed?

Một chương trình hotspot review hiệu quả cần **trách nhiệm và audit trail**. Một reviewer có thể phân tích code giỏi, nhưng không nhất thiết được quyền chấp nhận rủi ro cho tài sản nhiều tenant.

### Phân công trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Developer | Giải thích mục đích code/callflow, viết fix và unit tests |
| Code owner | Review thay đổi source/quality profile/scan configuration |
| AppSec reviewer | Xác nhận invariant, kết luận hotspot và false positives |
| QA / Test engineer | Thiết kế regression và API/browser controls |
| Platform/DevOps | CI, source/scope, secrets, scan health, staging |
| Service owner | Định ưu tiên, nhận ticket và thời hạn xử lý |
| Risk approver được ủy quyền | Chấp thuận ngoại lệ có thời hạn theo policy |
| Auditor/compliance khi cần | Kiểm tra evidence lineage và tiến độ |

**Một cá nhân có thể đảm nhận nhiều vai trò trong nhóm nhỏ**, nhưng quyền review hotspot và quyền **risk acceptance** vẫn là hai quyết định khác nhau; phải theo policy của tổ chức.

### Điểm kiểm soát khi đóng review

- Review gắn đúng commit/rule/line.
- Có context đủ: purpose, source/sink, actor, trust boundary.
- Có expected/observed hoặc bằng chứng code đủ để kết luận.
- Có người chịu trách nhiệm và ngày review.
- Có trạng thái đúng ý nghĩa phiên bản SonarQube.
- Nếu rủi ro tồn tại, có remediation ticket hoặc waiver đúng thẩm quyền.
- Có trigger review lại khi contract/role/route/profile thay đổi.
- Không lưu bí mật vào comment/report.

### Số lượng backlog không tự phản ánh rủi ro

100 hotspot “To review” ở UI demo không đương nhiên nguy hiểm hơn 1 hotspot sinh reset token trên Internet. Ưu tiên theo **asset value, exposure, attacker control, data class, exploitability và age/SLA**, không chỉ count.

## 28. Kết quả scan bị thiếu: phân biệt “không có hotspot” với “không quét được”

Các dấu hiệu scan integrity yếu:

| Triệu chứng | Nguyên nhân có thể | Bước cần kiểm |
|---|---|---|
| 0 hotspot sau khi đổi Quality Profile | Hotspot rules bị disable | Diff rule/profile versions |
| PR không có analysis dù build chạy | PR/branch setup hoặc edition limitation | Project/branch analysis config |
| Java source không được phân tích | Thiếu binaries/classpath hoặc module exclude | Build/scanner diagnostics |
| TSX component không có results | Source root/exclusions/language issues | File inventory và rule activation |
| Đổi `sonar.sources` chỉ còn frontend | Backend bị bỏ scope | Expected-module coverage check |
| Quality Gate PASS dù có lỗ hổng | Gate không xét loại/metric tương ứng | Review gate conditions và backlog |
| Scanner upload thành công nhưng UI cũ | Analysis xử lý bất đồng bộ/chưa kết thúc | Server processing status |
| Hotspot “biến mất” sau refactor | Rule mapping hoặc file rename | So codeflow/artifact, không tự Fixed |
| Rule ID thay đổi sau upgrade | Rule/model migration | Dedupe và audit mapping |
| CI job bị timeout nhưng vẫn xanh | Lỗi wrapper/continue-on-error | Integrity gate fail closed |
| DAST không tới protected route | Test token hết hạn/fixture sai | Auth health, ALLOW baseline |
| Comment review bị lộ token | Evidence không sanitize | Gỡ/chặn, đánh giá rotation |

### Ba kết luận cần phân biệt

- **PASS_WITHIN_SCOPE:** scan và review đủ theo chính sách trong phạm vi đã khai báo.
- **SCAN_FAILED / SCAN_INCOMPLETE:** không đủ bằng chứng vì tool/build/target/query/rule chưa chạy đúng.
- **NEEDS_VERIFICATION:** scan có finding, con người chưa đủ context để kết luận.

Tình trạng **SCAN_INCOMPLETE** không phải false positive và không được tự đổi thành Safe.

## 29. Case study tổng hợp: review 6 hotspot trên dịch vụ đặt hàng

**Bối cảnh giả định:** Một dịch vụ `orders-api` sử dụng Spring Boot, Spring Security, React frontend, REST API và nhiều vai trò buyer/support/admin. SonarQube phân tích một release candidate. Kết quả có sáu điểm mã cần reviewer xem xét.

### Sáu case giả lập

| Case | Code pattern | Ngữ cảnh phát hiện | Kết luận sơ bộ |
|---|---|---|---|
| `HS-01` | `Random` cho banner order | Chỉ UI demo, không auth/secret | Có thể Safe sau review call sites |
| `HS-02` | `Random` cho reset code | Quá trình khôi phục tài khoản | Cần sửa/đánh giá toàn lifecycle |
| `HS-03` | `setAllowedOrigins("*")` | API `/public/catalog` không dùng credential | Có thể Safe nếu public contract được xác minh |
| `HS-04` | Trust-all hostname verifier | HTTP client gọi payment staging & prod dùng chung | Nguy cơ cao, cần sửa và test profile |
| `HS-05` | Log `Authorization` header | Debug interceptor được deploy | Cần sửa, đánh giá lộ secret |
| `HS-06` | `innerHTML = response.message` | Error toast của SPA sau login | Cần kiểm tra nguồn/DOM context |

### Lần review thứ nhất

**HS-01:** Reviewer đọc toàn bộ call sites của `BannerOrder` trên commit X, xác nhận chỉ ảnh hưởng UI shuffle, có test `UI-SHUFFLE-01` và ghi Safe có scope.

**HS-02:** Reviewer không đánh dấu Safe dù kết quả scanner chỉ là hotspot. Tạo task chuyển sang `SecureRandom` với entropy đủ, one-time-use, TTL, rate limits, token storage và test. Chỉ chuyển fixed verified khi deploy artifact được chứng minh.

**HS-03:** Đọc data contract: `/public/catalog` chỉ trả dữ liệu public, auth không dùng cookie, CORS thiết kế mở. Thử preflight/response với allowed/external origins và check server-side policy. Có thể Safe nếu hoàn toàn đúng contract; phải review lại nếu endpoint sau này chứa user-specific data.

**HS-04:** Code trust-all TLS được dùng trong component chung giữa staging/production. Tên class `DevHttpClient` không đủ chứng minh prod không gọi. Kiểm tra dependency injection, artifact flags, cấu hình trust stores và test chặn certificate/hostname sai. Ưu tiên remediation hơn việc gắn Safe.

**HS-05:** Vì raw header có thể chứa bearer token, cần loại khỏi log. Nếu token thật đã từng bị ghi, đánh giá sự cố, quyền truy cập, retention và rotation; không đưa raw log làm evidence phổ biến.

**HS-06:** Dùng marker HTML vô hại trên staging đúng account/journey để xem DOM có tạo element trái contract không. Nếu error message do external API/user điều khiển, chuyển sang `textContent`/safe UI output. Không coi CSP đã bật là chứng minh root cause fixed.

### Kết quả giả định và cách ghi

```yaml
case_study: SONAR-HOTSPOT-REVIEW-LAB
source_commit: "approved-lab-commit"
sonar_instance: "approved-version"
findings:
  - id: HS-01
    review: SAFE_CANDIDATE
    evidence: "UI-only call sites + synthetic test"
  - id: HS-02
    review: REMEDIATION_REQUIRED
    evidence: "Reset-code generator + lifecycle review"
  - id: HS-03
    review: SAFE_PENDING_CONTRACT_CHECK
    evidence: "Public catalog API contract"
  - id: HS-04
    review: REMEDIATION_REQUIRED
    evidence: "Shared TLS client production reachability"
  - id: HS-05
    review: REMEDIATION_AND_INCIDENT_ASSESSMENT
    evidence: "Sensitive logging path"
  - id: HS-06
    review: NEEDS_DOM_VERIFICATION
    evidence: "SPA error-toast output sink"
published_report: SANITIZED_SUMMARY_ONLY
status: EXERCISE_NOT_EXECUTED
```

Các nhãn YAML là **trạng thái nội bộ của bài tập**, không phải SonarQube UI statuses. **Không** gọi case này là finding thực hay kết quả quét thành công.

## 30. Bài thực hành: viết phiếu review hotspot có bằng chứng

### Nhiệm vụ 1 — Chọn case và mô tả security invariant

Chọn `HS-02` (reset token) hoặc `HS-06` (DOM error toast). Viết chính xác điều phải đúng:

- `HS-02`: token không dự đoán được, đủ entropy và chỉ dùng một lần trong thời hạn.
- `HS-06`: message từ API phải hiển thị như **text**, không trở thành HTML/DOM structure khi contract là plain text.

### Nhiệm vụ 2 — Truy input/source và sink

| Thông tin | Câu hỏi |
|---|---|
| Source | HTTP query, API response, random generator hay trusted constant? |
| Sink | Reset verification, DOM parser, logger hoặc SQL execution? |
| Actor | Anonymous, logged-in buyer, support/admin? |
| Data class | Authentication secret, public text, PII? |
| Trust boundary | Dữ liệu có chuyển từ client/untrusted sang server/parser? |
| Reachability | Route/feature/profile có chạy trong artifact test? |
| Control | CSPRNG, TTL, textContent, sanitizer, authZ? |

### Nhiệm vụ 3 — Đưa ra hai phép kiểm đối chứng

**HS-02:** Unit test xác nhận token generator dùng CSPRNG và format/entropy theo thiết kế; integration test TTL/one-time-use/rate limit trên dữ liệu giả, không in token thật.

**HS-06:** Browser test ALLOW message hợp lệ xuất hiện, marker vô hại hiện dạng text, không tạo element `em` mới. Failure control: session không đăng nhập hoặc route không tới phải báo **SCAN_INCOMPLETE**, không coi là secure.

### Nhiệm vụ 4 — Ghi review decision

Dùng biểu mẫu:

```yaml
review_id: SONAR-LAB-HS-001
rule_id: "from-real-SonarQube-analysis"
project: "orders-api-lab"
source_commit: "approved-test-commit"
purpose: "describe what code is intended to do"
security_invariant: "define expected protection"
actor_and_data: "test actor and data class"
source: "where untrusted or sensitive data originates"
sink: "where data is interpreted or consumed"
controls_verified: []
test_cases:
  - "ALLOW-01"
  - "NEGATIVE-01"
observed: "NOT_RUN"
decision: "NEEDS_VERIFICATION"
reason: "No evidence collected yet"
owner: "reviewer-to-be-assigned"
evidence_ref: "restricted-location"
recheck_trigger: "relevant feature/config/role change"
```

Mẫu này **không có giá trị là review hoàn chỉnh** khi còn `NOT_RUN` hoặc `NEEDS_VERIFICATION`. Điền bằng quan sát được, không suy kết quả từ mô tả rule.

### Nhiệm vụ 5 — Đề xuất CI gate và audit

Thiết kế hai mục tiêu:

1. **PR:** hotspots mới được review bởi người có quyền, analysis/scope hợp lệ, không có confirmed high risk chưa xử lý trái policy.
2. **Backlog:** hotspots cũ có owner, thời hạn, phân loại và kế hoạch giảm nợ; risk acceptance không bị gộp vào Safe.

Ghi cách phát hiện **scan failure/rule disable** và cách tránh bấm Safe hàng loạt chỉ để làm report 100%.

### Nhiệm vụ 6 — Viết test báo cáo

Phân biệt ít nhất bốn kịch bản:

- Có hotspot mới chưa review → REVIEW_REQUIRED.
- Hotspot đã Safe với bằng chứng trong scope → REVIEWED, theo dõi điều kiện re-review.
- Finding đã confirmed risk, chưa fix → REMEDIATION_REQUIRED / release policy.
- Không có hotspot vì scanner không xử lý module → SCAN_INCOMPLETE, không PASS.

## 31. Câu hỏi tự kiểm tra

1. **Security Hotspot có luôn là một vulnerability?** Không; đó là điểm cần review theo ngữ cảnh.
2. **Một hotspot được đánh dấu Safe có nghĩa rule chạy sai?** Không; cách dùng có thể an toàn và đó chính là kết quả mong muốn của review.
3. **Vì sao `Random` cho banner và reset token khác nhau?** Một cái không bảo vệ tài sản, một cái bảo vệ quyền tài khoản.
4. **Đổi `Random` sang `SecureRandom` có tự giải quyết toàn bộ reset-token security?** Không; còn entropy/TTL/one-time-use/rate limits.
5. **Hash nhanh như MD5 có phù hợp cho password storage?** Không; cần password KDF có salt/cost thích hợp.
6. **Wildcard CORS luôn là critical vulnerability?** Không mặc định; cần data class, credentials và contract.
7. **CORS có thay server-side authorization không?** Không.
8. **Có thể coi hostname verifier luôn trả true là an toàn chỉ vì class có chữ Test?** Không; phải kiểm tra deployment/profile.
9. **Một raw URL redirect đã được HTML-encode có an toàn?** Không đủ; phải validate route/scheme/origin.
10. **Có thể đặt bearer token vào SonarQube review comment để chứng minh logging risk?** Không; dùng bằng chứng giảm dữ liệu và reference restricted.
11. **Response chứa marker `<em>` tự là XSS?** Không; phải xem DOM parser/element và context, test vô hại chỉ chứng minh boundary cụ thể.
12. **“Đã review 100%” có nghĩa “đã sửa 100%”?** Không; review coverage và remediation khác nhau.
13. **Quality Profile khác Quality Gate ở đâu?** Profile chọn rule; gate đánh giá điều kiện kết quả.
14. **Rule disabled và 0 hotspot có chứng minh an toàn?** Không; đó có thể là coverage gap.
15. **Một hotspot đã Safe ở commit X có luôn Safe ở commit Y?** Không nếu caller/role/feature/config thay đổi.
16. **Acknowledged có đồng nghĩa risk accepted?** Không; risk acceptance cần approver, scope và hạn riêng.
17. **Một finding mất sau khi exclude file có được gọi fixed?** Không.
18. **ZAP có thể đánh giá mọi secret-generation logic từ HTTP response?** Không; source/tests quan trọng.
19. **Một case BOLA trả 401 do chưa login chứng minh permission đúng?** Không; auth setup thiếu.
20. **Reviewer cần ghi gì ngoài “OK”?** Purpose, invariant, trust boundary, controls, expected/actual, version và bằng chứng.
21. **Semgrep/CodeQL cùng báo một SQLi cần hai ticket độc lập?** Không nhất thiết; dedupe theo root cause nhưng giữ entry paths.
22. **Thay SonarQube edition/rulepack có thể làm kết quả thay đổi?** Có; so provenance và giới hạn feature.
23. **Nếu PR có hotspot chưa review nhưng developer đang gấp, có tự chọn Safe để merge?** Không; dùng quy trình review/approval theo policy.
24. **Một scan không có kết quả vì SonarScanner fail được coi Safe?** Không; SCAN_FAILED.
25. **Đã có risk waiver còn hạn nghĩa root cause được sửa?** Không; chỉ là quyết định tạm chấp nhận rủi ro.
26. **Khi nào đóng fixed?** Khi sửa nguyên nhân và xác minh trên artifact mới với scan/test đúng scope.
27. **CSP ngăn script thực thi có thay việc sửa raw HTML sink?** Không; thường chỉ là defense in depth.
28. **Tỷ lệ hotspot reviewed có thể bị thao túng bằng cách nào?** Mark Safe vô căn cứ, tắt rule, bỏ scope hoặc sửa new-code definition.
29. **Vì sao cần test ALLOW trước DENY?** Để biết endpoint/actor/object hợp lệ và phép kiểm chạm đúng chức năng.
30. **Mục tiêu cuối của hotspot review là gì?** Quyết định có bằng chứng và trách nhiệm, không chỉ số lượng cảnh báo giảm.

## 32. Checklist hoàn tất review và tích hợp CI/CD

- [ ] Xác nhận đúng SonarQube instance, version/edition, project, branch và commit.
- [ ] Đã đọc rule và loại finding là Security Hotspot hay Vulnerability.
- [ ] Có security invariant được viết rõ cho mỗi hotspot cần review.
- [ ] Đã xem code context, caller, wrapper, config và runtime artifact khi cần.
- [ ] Xác định mục đích thật của API, không chỉ tên method/class.
- [ ] Xác định source/sink, data class, actor, tenant, trust boundary và reachability.
- [ ] Đã kiểm chứng controls đúng loại lỗi: CSPRNG, KDF, TLS, CORS, SQL bind, URL policy hoặc text encoding.
- [ ] Có ca ALLOW và DENY/unsafe-safe đối chứng khi thực hành kiểm thử.
- [ ] Không dùng thông tin production/secret thật trong testcase hoặc report.
- [ ] Nếu dùng ZAP/DAST, chỉ quét staging được phép, xác thực đúng và kiểm soát side effects.
- [ ] Đã phân biệt hotspot Safe với false positive và risk acceptance.
- [ ] Safe có lý do, bằng chứng, owner, scope và trigger review lại.
- [ ] Finding có rủi ro thật có remediation task, risk rating và deadline.
- [ ] Waiver/accepted risk có approver, biện pháp bù, phạm vi và ngày hết hạn.
- [ ] Không dùng Acknowledged hoặc Safe để che rủi ro chưa được phê duyệt.
- [ ] Fixed có code change, test hồi quy, rescan và artifact phù hợp.
- [ ] Không đóng issue vì alert biến mất sau rule/profile/scope change.
- [ ] Quality Profile kích hoạt đúng rules theo ngôn ngữ/framework.
- [ ] Quality Gate kiểm soát new-code reviews và security policy theo phiên bản/instance.
- [ ] Hiểu “100% hotspots reviewed” không nghĩa “không còn lỗ hổng”.
- [ ] Có owner và SLA cho hotspot backlog cũ, không chỉ PR new code.
- [ ] Có giám sát tool failure, source/bytecode coverage, analysis processing và scan freshness.
- [ ] SonarScanner không chạy với quyền/secret vượt nhu cầu; PR code không tin cậy không nhận token mạnh.
- [ ] Report comments/issue tracker/SARIF/HAR đã giảm dữ liệu nhạy cảm và dùng quyền phù hợp.
- [ ] Semgrep/CodeQL được dùng để bổ sung source-to-sink/rules, không thay review ngữ cảnh.
- [ ] ZAP/API/browser tests được dùng để xác minh hành vi runtime theo phép, không tự chứng minh mọi loại lỗ hổng.
- [ ] Có báo cáo phân loại **Safe / needs verification / remediation / fixed verified / risk accepted**.
- [ ] Mỗi kết luận có người đánh giá, thời điểm, phiên bản và evidence reference.
- [ ] Có cơ chế re-review khi role/feature flag/framework/rulepack/deploy context thay đổi.
- [ ] Nội dung này chưa trải qua Content QA học thuật STEP 6 và chưa thay chính sách nội bộ được phê duyệt.

**Kết luận:** **Security Hotspot của SonarQube là một lời mời rà soát có trách nhiệm**, không phải bản án “có lỗ hổng” hay tấm vé tự động đánh dấu “Safe”. Một review đáng tin cần đi từ **mục đích code và security invariant → nguồn/đích dữ liệu, actor và reachability → kiểm soát thực sự có hiệu lực → bằng chứng an toàn → quyết định có owner và thời hạn**. Tỷ lệ hotspot reviewed, Quality Profile và Quality Gate chỉ có ý nghĩa khi scanner thực sự bao phủ code và các trạng thái được ghi nhận trung thực. Khi phối hợp với **Semgrep, CodeQL, ZAP và kiểm thử API/browser**, nhóm DevSecOps có thể phân biệt rủi ro thật với cảnh báo cần xem xét, sửa đúng nguyên nhân, quản lý cảnh báo sai và giữ được audit trail trong CI/CD.
