# Phát hiện mức nghiêm trọng cao trên đường đi không thể tiếp cận

**Tình huống:** Một pull request của dịch vụ Java/Spring Boot được quét bằng **Semgrep** và **CodeQL**. Scanner gắn mức **High** cho đường dữ liệu từ tham số HTTP tới câu SQL được nối chuỗi. Người phụ trách dịch vụ phản hồi: “Endpoint này đã bị tắt bằng feature flag, không ai gọi được; đây là false positive.” Ở môi trường staging, **OWASP ZAP** cũng không tìm thấy endpoint. Nhóm phát triển muốn đổi trạng thái finding thành `FALSE_POSITIVE` để pipeline xanh.

Có ít nhất bốn khả năng khác nhau: **(1)** đường chạy thực sự bất khả thi do cấu trúc chương trình; **(2)** đường có thể chạy nhưng không được đăng ký trong một cấu hình triển khai; **(3)** endpoint có đăng ký nhưng caller đang thử không có quyền/không đi qua đúng proxy; **(4)** scanner đã mô hình hóa source/sink hoặc control flow không chính xác. Chúng yêu cầu **bằng chứng và quyết định khác nhau**. Trong khi đó, việc ZAP không thấy request chỉ chứng minh **chưa quan sát** trong phạm vi scan, không chứng minh đường chạy không tồn tại.

Bài này thuộc chương **Tình huống thực tế** của module **DEVSECOPS_SAST_DAST**. Mục tiêu là phân biệt phân tích tĩnh **SAST** với kiểm thử động **DAST**, đọc và kiểm chứng phát hiện mức nghiêm trọng cao bằng **Semgrep, CodeQL, OWASP ZAP**, xử lý cảnh báo sai và tổ chức bằng chứng trong **CI/CD**. Trọng tâm là cách phân tích **reachability (khả năng tiếp cận)**, **feasibility (khả thi của path)**, **exploitability (khả năng khai thác)** và **impact (hậu quả)** khi đường bị cho là “không thể tiếp cận”.

> **Phạm vi an toàn:** Tất cả tên service, accounts, commits, cổng, dữ liệu và kết quả minh họa là **giả định**. Đoạn code có SQL injection chỉ để phân tích hoặc thử trong **lab cô lập có dữ liệu tổng hợp**, không được chạy trên production hoặc hệ thống không được cấp phép. Mọi request DAST phải có scope, user thử nghiệm và tài nguyên được phê duyệt; không active scan ngoài quyền hạn. Không có scan/build hay bằng chứng thực tế nào được tạo khi soạn bài. Các CLI flags, rule IDs, query suites, CodeQL/Semgrep mode và Spring Boot version có thể khác nhau theo phiên bản/edition; luôn kiểm trên môi trường thực trước khi đưa thành blocking gate.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích tại sao **High severity** không đồng nghĩa **reachable ngay lúc này**, và **unreachable trong một môi trường** không tự làm finding thành false positive.
2. Phân biệt **control-flow path không khả thi**, **bean/route không được đăng ký**, **network/auth blocked**, **input không thể đạt tới sink**, **sink không thực thi** và **DAST không có coverage**.
3. Phân tích một finding **CWE-89** có source→service→JDBC sink, dù HTTP route bị tắt bằng `@ConditionalOnProperty`.
4. Hiểu feature-flag, profile, build artifact, configuration precedence và rollout khác nhau giữa dev/staging/production.
5. Dùng Semgrep/CodeQL làm bằng chứng về code/dataflow, biết giới hạn của rule structural, path problem, engine extraction và taint models.
6. Tạo **reachability hypothesis** có thể kiểm chứng bằng code, configuration, Spring request mapping và HTTP controls.
7. Dùng ZAP proxy/API tests trong staging đã cấp phép để xác minh **đúng route, build, identity, method và feature state**.
8. Phân biệt `CONFIRMED_REACHABLE`, `PROVEN_DISABLED_IN_DECLARED_DEPLOYMENT`, `UNVERIFIED_REACHABILITY`, `INCONCLUSIVE_COVERAGE` và `FALSE_POSITIVE_FOR_RULE_CLAIM`.
9. Không dùng HTTP 404/401/403, ZAP zero alerts hoặc một file `application.yml` duy nhất làm bằng chứng phổ quát.
10. Xác định các **alternate entrypoints**: internal service calls, scheduled jobs, queue consumers, RPC, admin paths, tests, reflections và các deployment khác.
11. Ra quyết định **remediate ngay, chặn release, chấp nhận rủi ro có hạn, xóa dead code hoặc thiết kế compensating controls**.
12. Tách **severity từ rule**, **priority theo bối cảnh**, **CVSS/exposure evidence**, và **risk acceptance**.
13. Tạo regression tests bảo vệ feature-off invariants và positive controls cho feature-on trong isolated lab.
14. Thiết kế pipeline Semgrep/CodeQL/ZAP có **execution, coverage, reachability, risk gates** và provenance.
15. Viết phiếu triage đủ audit, gồm bằng chứng phản bác giả thuyết, người chịu trách nhiệm, hạn chấp nhận rủi ro và điều kiện mở lại.

## 2. Tóm tắt tình huống kỹ thuật

Giả định một service `orders-api` chứa endpoint cũ:

```text
GET /api/legacy/search?q=...
       │
       ▼
LegacySearchController  -- @ConditionalOnProperty
       │
       ▼
LegacySearchService.findByOwnerAndNote(owner, q)
       │
       ▼
String SQL = "..." + owner + "..." + q + "..."
       │
       ▼
JdbcTemplate.query(rawSql)
```

Tại build hiện tại:

- Service được biên dịch cùng `LegacySearchController` và `LegacySearchService`.
- Controller chỉ thành bean khi `features.legacy-search.enabled=true` tại thời điểm khởi tạo context.
- Cấu hình mặc định trong repo là `false`; chủ service cho rằng production cũng tắt.
- Semgrep thấy raw concatenation và đưa cảnh báo High theo local security policy.
- CodeQL có thể đưa path-problem từ untrusted input tới SQL sink, tùy query/model.
- ZAP scan staging không có alert SQLi, report có 0 requests tới `/api/legacy/search`.
- Một đội vận hành có khả năng bật feature trong môi trường hỗ trợ khách hàng; thông tin cấu hình hiệu lực của từng replica **chưa được xác minh**.

**Điểm mấu chốt:** Code có lỗ hổng tiềm tàng khi route bật, còn khả năng tấn công ở *một deployment cụ thể tại thời điểm cụ thể* chưa được chứng minh. Việc service “không có route trên staging” và “không thể tiếp cận sink trong mọi môi trường” là hai mệnh đề khác nhau.

### 2.1. Bốn câu hỏi cần tách

| Câu hỏi | Loại bằng chứng | Nếu chưa biết |
|---|---|---|
| **Code có hazard đúng claim không?** | Source, taint path, SQL semantics, rule test | `SAST_CANDIDATE` |
| **Đường chạy có khả thi không?** | Control/dataflow, feature guards, callers, models | `PATH_FEASIBILITY_UNKNOWN` |
| **Deployment nào cho phép đi tới?** | Effective config, bean mappings, ingress/auth/role, replicas | `REACHABILITY_UNVERIFIED` |
| **Có thể gây tác động bảo mật không?** | Data/permission invariant, safe runtime tests, impact review | `IMPACT_NOT_VERIFIED` |

Nếu nhận diện được source→SQL sink, có thể kết luận **vulnerable code pattern** mà chưa kết luận **live exploitable endpoint**. Nếu endpoint đang tắt, vẫn phải đánh giá rủi ro khi code được kích hoạt, bị gọi qua path khác hoặc thay đổi deployment.

### 2.2. Đơn vị đánh giá

Mỗi **logical finding** có thể có nhiều **observations**:

```text
Finding: RAW-SQL-IN-LEGACY-SEARCH
  Semgrep observation: SQL concatenation in service file
  CodeQL observation: HTTP input -> SQL sink path, if supported/detected
  ZAP observation: no request / route not observed in staging
  Config evidence: feature disabled in one deployment snapshot
  Risk decision: pending cross-environment reachability proof
```

Không gọi “Semgrep TP, CodeQL TP, ZAP FN” trước khi xác định **rule claim và scope** của từng công cụ. ZAP không chạm endpoint có thể là `NOT_OBSERVED`; CodeQL có thể đúng về taint graph trong chương trình giả định feature bật, dù runtime hiện không đăng ký controller.

## 3. Từ “unreachable” có ít nhất bảy nghĩa

| Kiểu unreachable được nêu | Điều kiện chính xác | Có thể kiểm bằng gì? | Cảnh báo |
|---|---|---|---|
| **Syntactically dead** | `if (false)` hoặc code compiler xóa | Source/bytecode/control-flow | Reflection/generated code có thể làm khác nếu build khác |
| **Path infeasible** | Điều kiện logic không thể đồng thời thỏa | Symbolic/path review, tests | Analyzer có thể tạo impossible path |
| **Bean not registered** | Spring condition/profile không thỏa ở boot | Effective properties + context bean map | Bean khác vẫn có thể gọi service |
| **HTTP route not mapped** | Không có handler cho method/path tại instance | RequestMapping introspection + HTTP | Proxy hoặc app khác có route |
| **Auth/network blocked** | Caller hiện tại bị deny hoặc ingress chặn | Identity controls, firewall/route tests | Admin/other role/internal caller vẫn đi được |
| **Input cannot influence sink** | Guard/binding cắt dataflow hợp lệ | Source/sink/sanitizer semantics | “Có @Valid” chưa là proof |
| **Not exercised by scanner** | ZAP chưa gửi request hay không login | Request logs, route coverage | Đây là **coverage gap**, không là unreachable proof |
| **Code absent from artifact** | File không trong deployed binary | SBOM/build manifest/class inspection | Có thể được triển khai ở image khác |

**Không trộn các trạng thái này vào một nhãn “unreachable” duy nhất.** Đặc biệt, `401` nghĩa là authentication protection đang hoạt động với principal hiện tại; không chứng minh không có authenticated path. `403` của user thiếu role cũng không chứng minh tài khoản admin hoặc service principal không truy cập được.

### 3.1. “Không thể tiếp cận” là mệnh đề có định lượng phạm vi

Một chứng nhận nên có dạng:

> Với deployment `orders-prod-us-1`, release digest `sha256:...`, configuration snapshot `cfg-2026-x` và thời điểm `T`, bean `LegacySearchController` không được đăng ký; ingress không có route tới handler trên các replicas đã kiểm; với principals/HTTP methods trong policy, không quan sát được đường HTTP này. Các alternate non-HTTP callers và các deployment chưa kiểm được liệt kê riêng.

Không nên viết:

> “Code không thể chạy, false positive, không cần sửa.”

Câu thứ hai vượt quá bằng chứng hữu hạn và không phân biệt code-level correctness với exposure tại một thời điểm.

## 4. Kiến trúc chương trình và ranh giới tin cậy

```mermaid
flowchart TD
    X["External client\nq untrusted"] --> W["Ingress / API gateway"]
    W --> A["Spring Security\nAuthentication + role"]
    A --> F{"Controller bean registered?"}
    F -->|"yes"| C["LegacySearchController"]
    F -->|"no"| N["HTTP route unavailable\nin this app context"]
    C --> S["LegacySearchService"]
    S --> Q["JDBC raw SQL sink"]
    Q --> DB[("H2 / DB")]
    B["Batch or queue consumer"] -. "possible alternate caller" .-> S
    O["Admin/internal RPC"] -. "possible alternate caller" .-> S
    G["Feature flag/profile\nat startup"] --> F
    R["Rule scanner Semgrep / CodeQL"] --> C
    R --> S
    Z["ZAP/API tests"] --> W
```

**Đọc sơ đồ cẩn thận:** Cổng ở controller chỉ chặn đường HTTP thông qua bean đó. Nó **không tự chặn** mọi call tới `LegacySearchService` nếu service vẫn là bean. Đường dotted là **giả thuyết phải kiểm**, không khẳng định những callers ấy tồn tại trong dự án.

### 4.1. Phân biệt ba ranh giới

- **Trust boundary:** Input từ client (`q`) chưa tin cậy, dù client đăng nhập.
- **Control-flow boundary:** Bean có được khởi tạo và method có caller hợp lệ?
- **Deployment boundary:** Ingress/proxy/firewall/auth và feature config có cho request tới instance thực không?

Một taint path có thể đúng **ở code level** nhưng không được kích hoạt trong deployment snapshot. Ngược lại, một route HTTP không có trong staging có thể tồn tại ở canary hoặc một environment khác.

## 5. Code mẫu cố ý lỗi, chỉ dùng trong lab

Mã dưới là một tình huống phân tích bảo mật. **Không đưa raw SQL concatenation vào production**. Chỉ sử dụng dữ liệu tổng hợp và không expose endpoint ngoài lab.

### 5.1. Controller có conditional registration

```java
package lab.reachability;

import java.util.List;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/legacy")
@ConditionalOnProperty(
    prefix = "features.legacy-search",
    name = "enabled",
    havingValue = "true",
    matchIfMissing = false
)
public class LegacySearchController {
    private final LegacySearchService service;

    public LegacySearchController(LegacySearchService service) {
        this.service = service;
    }

    @GetMapping("/search")
    public List<LegacyRecord> search(
            @RequestParam String q,
            Authentication authentication) {
        return service.find(authentication.getName(), q);
    }
}
```

**Ý nghĩa của `@ConditionalOnProperty`:** Spring Boot đánh giá condition trong quá trình tạo application context. Nếu effective property `features.legacy-search.enabled` không bằng `true`, controller bean thường không được đăng ký trong context ấy. **Đừng giả định** thay giá trị trong một config store lúc ứng dụng đang chạy sẽ tạo/xóa bean tức thì: điều đó đòi cơ chế refresh/restart cụ thể, khác với runtime per-request feature flag.

### 5.2. Service với raw SQL sink

```java
package lab.reachability;

import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class LegacySearchService {
    private final JdbcTemplate jdbc;

    public LegacySearchService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<LegacyRecord> find(String owner, String q) {
        // Deliberately vulnerable; isolated synthetic lab only.
        String sql =
            "SELECT id, owner_name, note FROM lab_records " +
            "WHERE owner_name = '" + owner +
            "' AND note = '" + q + "' ORDER BY id";

        return jdbc.query(sql, (rs, rowNum) ->
            new LegacyRecord(
                rs.getLong("id"),
                rs.getString("owner_name"),
                rs.getString("note")));
    }
}
```

```java
package lab.reachability;

public record LegacyRecord(long id, String owner, String note) {}
```

Ở mức mã nguồn:

1. `@RequestParam q` là **source** do client kiểm soát nếu endpoint hoạt động.
2. Controller truyền `q` sang service.
3. `LegacySearchService.find` nối `q` vào **SQL grammar**.
4. `JdbcTemplate.query` là **sink thực thi truy vấn**.
5. Guard ở controller **không phải SQL sanitizer**.
6. Owner lấy từ authentication, nhưng raw SQL có thể làm thay đổi predicate.
7. Nếu controller không thành bean, **đường HTTP qua controller đó** không tồn tại trong context, nhưng service vẫn có thể có callers khác.

### 5.3. An toàn tối thiểu cho test identities

Với lab, dùng user `an` và `binh` có role VIEWER, passwords giả chỉ dành cho localhost. Không dùng credential production. Endpoint `/api/whoami` độc lập, có authentication, nên trả principal để xác thực trước khi suy ra route legacy bị tắt:

```java
package lab.reachability;

import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class IdentityController {
    @GetMapping("/api/whoami")
    public Map<String, String> whoami(Authentication authentication) {
        return Map.of("user", authentication.getName());
    }
}
```

**Không dựa vào HTTP `404` của protected route khi chưa xác thực**: Spring Security filter có thể trả `401` trước khi request mapping được tìm. Positive control `/api/whoami` cho biết request đang tới đúng application với identity hợp lệ.

### 5.4. Dữ liệu giả giúp phân biệt tác động

```sql
CREATE TABLE lab_records (
  id BIGINT PRIMARY KEY,
  owner_name VARCHAR(40) NOT NULL,
  note VARCHAR(120) NOT NULL
);

INSERT INTO lab_records VALUES (1, 'an',   'draft');
INSERT INTO lab_records VALUES (2, 'an',   'review');
INSERT INTO lab_records VALUES (3, 'binh', 'draft');
INSERT INTO lab_records VALUES (4, 'binh', 'secret-label');
```

Không có thông tin nhạy cảm thực; `secret-label` chỉ là chuỗi test. Khi feature bật trong sandbox, user `an` tìm `draft` chỉ nên nhận ID 1. Nếu một input bị đưa vào SQL grammar làm lộ ID 3/4 của `binh`, có bằng chứng tác động **trong lab**. Trên production, **không dùng kỹ thuật thử này** nếu chưa được cho phép và cô lập.

## 6. Cấu hình: mặc định tắt không đảm bảo triển khai tắt

### 6.1. Cấu hình trong repository

```properties
# application.properties - default local lab config
server.address=127.0.0.1
server.port=8080

features.legacy-search.enabled=false

spring.datasource.url=jdbc:h2:mem:reachlab;DB_CLOSE_DELAY=-1
spring.datasource.driver-class-name=org.h2.Driver
spring.sql.init.mode=always
spring.h2.console.enabled=false
```

Đoạn này minh họa Spring Boot/H2 setup local. **Một file `application.properties` nói `false` không chứng minh effective value tại production**. Application có thể nhận override từ environment variables, command-line args, imported config, profile-specific files, Helm values, ConfigMaps, secret stores hoặc cấu hình platform.

### 6.2. Câu hỏi cấu hình phải truy tới cuối

| Thành phần | Điều cần hỏi |
|---|---|
| Repo default | Giá trị ở code và default config là gì? |
| Active profiles | `spring.profiles.active` nào được dùng ở deployment? |
| Env/CLI overrides | Có property override không? Binding key mapping đúng không? |
| Config server | Giá trị tại thời điểm boot và refresh có gì khác? |
| Deployment manifests | Helm/Kustomize/config map ở release nào? |
| Runtime effective state | Controller bean được đăng ký ở từng replica không? |
| Historical toggles | Có user vận hành bật feature gần đây không? |
| Future release | Có kế hoạch tái bật tính năng? Ai được quyền? |
| Feature flag implementation | Đánh ở boot qua `@ConditionalOnProperty` hay theo mỗi request? |
| Rollout drift | Canary/blue-green có config khác không? |
| Fallback | Khi không đọc được config, flag mặc định false hay true? |
| Audit trail | Ai/điều gì có thể đổi flag, có approval/rollback không? |

**Rule:** Một lời nói “production đã tắt” chưa phải bằng chứng. Cần **effective config + actual handler/bean state + artifact inventory** ở đúng target deployment và time window.

### 6.3. Config drift và canary

Giả sử production có 10 replicas, 9 replicas tắt flag và 1 canary bật flag vì thử nghiệm. Một lần DAST chỉ đi tới replica tắt có thể trả `404` và báo “unreachable” dù ingress vẫn phân phối request tới canary. Vì thế không suy **toàn cụm** từ một request hoặc một pod. Cần inventory rollout, labels, config hashes và policy cho tất cả serving instances trong phạm vi xác minh.

## 7. Cách đọc một cảnh báo High trước khi hỏi “reachable?”

Trước tiên **xác định rule claim**. Cùng chữ `High` nhưng scanner có thể mô tả những sự việc khác nhau:

- “Một SQL query được tạo bằng nối chuỗi” là **structural anti-pattern**.
- “Untrusted user input chảy tới raw SQL sink” là **taint/dataflow claim**.
- “Một HTTP endpoint có thể bị khai thác trong deployment hiện tại” là **runtime exploitability claim**, thường cần evidence ngoài source.
- “CWE-89 thường có impact cao” là **weakness classification**, chưa đồng nghĩa lỗ hổng tại URL hiện tại có exposure cao.

### 7.1. Tách ba cột severity

| Chiều | Ví dụ trong case | Vai trò |
|---|---|---|
| **Detector severity** | Semgrep/CodeQL policy gắn High | Độ ưu tiên triage theo rule |
| **Technical impact** | Nếu chạy, query có thể phá owner filter | Mức độ hậu quả của weakness |
| **Current exposure/reachability** | Feature disabled ở một deployment | Điều kiện để threat actor thực sự đi tới code |
| **Operational likelihood** | Có khả năng bật flag, có alternate entrypoints? | Đánh giá khả năng thực tế |
| **Business risk** | Dữ liệu, trust boundary, asset/tenant exposure | Quyết định sửa/gate/exception |

**Không sửa severity “High→Low” tùy tiện để đóng ticket**. Có thể giữ underlying technical severity High và đặt **current priority** khác vì đã chứng minh exposure bị giảm, với owner, bằng chứng, expiry và điều kiện phải xem lại khi cấu hình đổi.

### 7.2. Nhìn dữ liệu của một scanner observation

Trước khi đánh TP/FP, lưu:

```yaml
scannerObservation:
  exampleOnly: true
  tool: CodeQL
  version: TO_FILL
  ruleId: TO_FILL
  ruleClaim: "untrusted input reaches raw SQL execution"
  severityFromTool: high
  sourceCommit: TO_FILL
  sourceLocation: "LegacySearchController.search(q)"
  sinkLocation: "LegacySearchService.find(...) / JdbcTemplate.query"
  pathEvidence: NOT_YET_EXTRACTED
  configScope: "all source analyzed; runtime feature state unknown"
  result: TRIAGE_REQUIRED
```

Một finding raw không tự chứa mọi fields này; nối từ **trusted scan metadata, source review và deployment evidence**, không bịa values.

## 8. Semgrep: structural match không thể kết luận runtime reachability

Semgrep có thể kiểm nhiều đoạn mã theo cấu trúc. Trong bài, một rule lab đơn giản tìm string concatenation dùng trong biến SQL:

```yaml
rules:
  - id: lab.java.sql-concatenation
    languages: [java]
    severity: ERROR
    message: >
      String concatenation used for a SQL variable; inspect
      data trust and prepared-statement binding.
    metadata:
      cwe: "CWE-89"
      labOnly: true
    pattern: |
      String $SQL = $LEFT + $RIGHT;
```

**Rule này là heuristic minh họa**, không chứng minh SQL injection và **không match mọi query builder**. Nó có thể báo cả nối hai SQL literal constants an toàn; cũng có thể bỏ sót when raw SQL is built via loops, `StringBuilder`, reflection, custom wrappers hoặc cross-file propagation. Với Java AST và rule syntax thực, người học cần chạy unit fixtures để xác nhận pattern đúng trước khi dùng làm security gate.

### 8.1. Ví dụ scan

```bash
# Lab source only; pin Semgrep version/ruleset in real CI.
semgrep version
semgrep scan \
  --config security/semgrep-reachability.yml \
  --json \
  --output evidence/semgrep-high.json \
  src/main/java
```

Lệnh giả sử người học đã tạo file rule này trong repo lab. `--json`/`--output` cần được kiểm với phiên bản CLI thực. Đừng coi absence of result là safe nếu file bị ignore, parser error hoặc scan mode không được hỗ trợ.

### 8.2. Những gì Semgrep observation hỗ trợ

- Xác định nơi có string concatenation/call pattern.
- Truy nguồn input từ controller theo source review.
- Đặt candidate risk path để CodeQL/DAST xác minh.
- Gợi ý code fix: parameter binding thay concat.

**Không tự hỗ trợ**:

- Chứng nhận controller bean đang đăng ký trong production.
- Chứng minh ingress/auth đang cho attacker vào route.
- Chứng minh mọi alternate callers bất khả thi.
- Chứng minh đã khai thác thành công.
- Chứng minh vulnerability được khắc phục khi rule chỉ bị disable.

Nếu Semgrep taint/diff-aware hoặc interfile mode được tổ chức cấp quyền hỗ trợ, cần xác minh **ngôn ngữ, edition, engine, rulepack và actual trace**, không gán cho mọi chế độ.

## 9. CodeQL: path problem là mô hình đường dữ liệu, không phải bản đồ deployment

CodeQL có thể tìm source→sink nhờ phân tích taint/dataflow. Một path-problem SQLi có thể hiển thị:

```text
HTTP request parameter q
  -> LegacySearchController.search
  -> LegacySearchService.find
  -> SQL string concatenation
  -> JdbcTemplate.query(rawSql)
```

**Đây là đường dự kiến trong source**, không phải một báo cáo đã chạy. Với custom APIs hoặc chưa có source/sink models, CodeQL suite chuẩn có thể không emit path; một `codeFlows` không có trong SARIF thì không được tự bịa.

### 9.1. Tạo database từ đúng commit

```bash
# Inside the isolated Java/Spring lab repository.
codeql version

codeql database create ./evidence/codeql-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -DskipTests package"
```

Trước khi scan, xác minh build/extractor thực thấy `LegacySearchController` và `LegacySearchService`. Nếu CodeQL CLI khác version/build mode, tham khảo lệnh `codeql database create --help` và cấu hình phù hợp. Không reuse database của commit khác để đánh giá code hiện tại.

### 9.2. Chạy security suite có provenance

```bash
# Suite reference is version-dependent; verify pack resolution.
codeql database analyze ./evidence/codeql-db \
  codeql/java-queries:codeql-suites/java-security-extended.qls \
  --format=sarif-latest \
  --output=./evidence/codeql-high.sarif
```

Đọc SARIF rule ID, primary location, related locations và `codeFlows` nếu query có path. Kiểm query suite thật sự chứa SQL injection analysis tương ứng; một security suite không phải oracle cho mọi custom JDBC wrapper/framework.

### 9.3. Dấu vết CodeQL trả lời gì?

| Vấn đề | CodeQL có thể cho biết | Vẫn phải kiểm |
|---|---|---|
| Client `q` đi tới SQL | Taint path/source-sink qua Java calls | Runtime bean mapping, auth, config |
| Method reachable trong **call graph** | Có edge theo model | Edge có khả thi với conditions/runtime dispatch? |
| Sanitize/barrier | Model treats taint as blocked | Barrier đúng SQL semantics hay quá rộng? |
| Code analyzed | Database/extractor contains classes | Có trùng deployed artifact/revision? |
| Query result severity | Rule properties/CWE | Attack feasibility và business impact |

**Dataflow path tồn tại** là bằng chứng quan trọng của một weakness *nếu method thực thi trong một trạng thái hợp lệ*. Nó không tự chứng minh trạng thái ấy đã triển khai, cũng không tự khiến vulnerability thành FP khi trạng thái bị tắt.

### 9.4. Khi CodeQL và Semgrep bất đồng

- **Semgrep match, CodeQL không match:** Có thể structural FP, CodeQL missing model, missing query, extractor failure, taint source không được nhận hoặc path có guard đúng.
- **CodeQL path, Semgrep không match:** Semgrep heuristic quá hẹp, SQL xây trong helper, ruleset bị exclude hoặc analysis modes khác.
- **Cả hai match:** Ưu tiên triage hơn, nhưng không tự thành runtime proof.
- **Cả hai không match, manual code review thấy concatenation:** Có thể coverage/tool limitation, không phải chứng minh code an toàn.

Đối với case này, hãy tập trung vào **nội dung code/guard/deployment** thay vì lấy số tools đồng thuận để thay cho ground truth.

## 10. Kiểm soát đường đi: code-level feasibility trước environment

Khi một developer nói “nhánh này không thể chạy”, có thể kiểm bằng lập luận logic cụ thể.

### 10.1. Nhánh literal false

```java
if (false) {
    runUnsafeLegacyQuery(q);
}
```

Nếu compiler thực loại code và không còn caller khác, điều kiện này là một bằng chứng mạnh về unreachable path **trong artifact ấy**. Tuy nhiên source scan có thể vẫn nhìn thấy code và đặt policy warning; nên phân biệt **rule đúng claim "unsafe syntax exists"** với **claim "runnable taint path"**. Không dùng một ví dụ `if (false)` suy cho mọi guard động.

### 10.2. Nhánh có điều kiện tưởng bất khả thi

```java
if (q != null && q == null) {
    runUnsafeLegacyQuery(q);
}
```

Trong Java tuần tự, biểu thức này không thể true. Nhưng các tình huống phức tạp hơn với method calls, getters có side effects, concurrency hoặc mutable shared state đòi suy luận chính xác; không chỉ nhìn hai so sánh trông đối nhau. Nếu analyzer không chứng minh path constraints, nó có thể báo candidate over-approximation.

### 10.3. Feature flag không phải compile-time dead code

```java
if (featureFlags.isLegacySearchEnabled()) {
    return service.find(owner, q);
}
```

Giá trị flag có thể đổi theo tenant, request, backend store, cache TTL hoặc rollout. “Hôm nay flag false” không là **logic impossibility**. Nếu flag kiểm tại mỗi request, phải xác minh mọi principals/tenants và timing. `@ConditionalOnProperty` ở bước đăng ký bean có semantics khác; không thay hai loại flag cho nhau trong report.

### 10.4. Guard hợp lệ phải bảo vệ đúng input

```java
if (!owner.equals(authentication.getName())) {
    throw new AccessDeniedException("Owner mismatch");
}
return service.find(owner, q);
```

Guard này có thể bảo vệ một trust boundary owner, nhưng **không làm `q` an toàn khi nối vào SQL**. Một user hợp lệ có thể gửi `q` không tin cậy. “Có authentication/role/owner check” không tương đương “không có SQL injection”.

### 10.5. Mô hình reachability cho security review

```text
Route registered?
  yes/no/unknown

Caller can reach route?
  anonymous/authorized role/internal/m2m/unknown

Source value can reach service?
  yes/no/unknown

Sink executes with tainted input?
  yes/no/unknown

Runtime deployment state?
  enabled/disabled/mixed/unknown

Impact possible if path executes?
  yes/no/unknown
```

Chỉ nói **“đường này không thể tiếp cận”** nếu câu chữ xác định rõ **lớp nào** và bằng chứng đủ cho phạm vi ấy. Không dùng “no” trong một ô lấp tất cả các ô còn lại.

## 11. Kiểm chứng Spring bean và route registration

### 11.1. Security config lab có authenticated controls

Để tránh kết luận sai từ `401`, lab cần hai test identities thật trong in-memory realm:

```java
package lab.reachability;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class LabSecurityConfig {
    @Bean
    UserDetailsService users() {
        return new InMemoryUserDetailsManager(
            User.withUsername("an")
                .password("{noop}lab-an-only")
                .roles("VIEWER")
                .build(),
            User.withUsername("binh")
                .password("{noop}lab-binh-only")
                .roles("VIEWER")
                .build());
    }

    @Bean
    SecurityFilterChain labFilter(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/whoami").authenticated()
                .requestMatchers("/api/legacy/**").authenticated()
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
```

**Chỉ local lab:** `{noop}` không hash passwords và Basic trên HTTP là không an toàn ngoài loopback. Không dùng passwords, config này hay HTTP Basic plaintext trên staging/production. Với hệ thật, giữ provider/role policy hiện hữu, dùng test account do tổ chức cấp.

### 11.2. Bean registration ≠ HTTP status

Khi flag `false`, test context có thể **không có bean `LegacySearchController`**. Nhưng network response `404` là hiện tượng khác: URL không match, wrong app, reverse proxy rewrite, method mismatch hoặc security filter cũng có thể tạo response tương tự. Chứng cứ mạnh nên bao gồm:

1. Effective property tại startup của đúng instance.
2. Spring context condition evaluation/bean absence hoặc handler mapping metadata.
3. Authenticated request tới một **known-good endpoint** như `/api/whoami`.
4. Authenticated request đúng method/path tới legacy route.
5. Version/digest/instance identity khớp và các replicas/rollouts đã kiểm.

Không công khai toàn bộ `/actuator/env` hay `/actuator/mappings` để lấy bằng chứng trên production. Nếu có management endpoints, chỉ dùng với access control, redact secrets và ghi minimal handler/effective-feature evidence. Hoặc dùng **test code/context inspection** thay vì bật actuator công khai.

### 11.3. Spring condition có thể bị hiểu sai

- `matchIfMissing=false` bảo đảm absent property không khởi tạo controller **theo condition đó**.
- Một override `features.legacy-search.enabled=true` có thể kích hoạt khi boot.
- Một class khác có `@GetMapping` tương tự vẫn có thể đăng ký handler, trừ khi inventory chứng minh không.
- `@Profile("legacy")` phụ thuộc active profiles, không phải cùng key feature.
- `@ConditionalOnBean`, `@ConditionalOnClass`, bean registration trong configuration class cũng có thể tác động.
- Dynamic endpoints như functional routing/WebFlux hoặc runtime registration có đường khác.
- Nếu code được đóng gói vào nhiều services/artifacts, một deployment khác có thể chứa mapping dù repo hiện tại không có.

**Hiểu đúng condition phải gắn với exact artifact và effective Environment**, không chỉ grep annotation trên một source file.

## 12. Bằng chứng cấu hình deployment: ưu tiên “effective”, không chỉ “declared”

### 12.1. Checklist các nguồn override

```text
Git source defaults
  → profile-specific application-*.yml
  → config imports / platform config stores
  → environment variables
  → command-line/system properties
  → runtime boot environment / container spec
  → bean evaluation / request handler mapping
```

Đây là **những lớp cần kiểm**, không phải thứ tự precedence chính thức. Spring Boot property-source order phụ thuộc version/config mechanism; hãy đọc tài liệu đúng release và **xác minh effective value** từ runtime theo kênh được phê duyệt. Không suy “file cuối luôn thắng” mà không kiểm.

### 12.2. Cấu hình canonical và biến môi trường

`features.legacy-search.enabled` dùng hyphenated configuration key. Các quy tắc chuyển property name sang environment variable trong Spring Boot (viết hoa, bỏ dấu gạch nối ở một số binding patterns, thay dấu chấm bằng underscore) dễ dẫn đến key không có hiệu lực như kỳ vọng. Với mỗi platform, kiểm **actual binding** bằng test hoặc bean state; không giả định một biến môi trường tên gần giống đã được nhận.

### 12.3. Khả năng bật lại: future reachability

Một rủi ro nghiêm trọng có thể chưa thể khai thác ở trạng thái hiện tại nhưng trở nên reachable khi:

- Release mới bật feature theo rollout.
- Canary/blue-green deployment có config khác.
- Emergency support cần bật legacy path.
- Migration script/console admin gọi service method trực tiếp.
- Shared library được dùng lại trong service khác.
- Default flag bị đổi từ false sang true.
- Config server/store không truy cập được và fallback sai.
- Điều kiện runtime là per-tenant flag, vài tenants được bật.

Tạo **change trigger** cho những sự kiện này: kiểm lại SAST/reachability và blocking risk trước khi mở exposure.

## 13. DAST plan: bắt đầu từ mục tiêu đã biết, không chỉ spider

### 13.1. Phân biệt ZAP discovery và verification

ZAP không báo SQLi từ `/api/legacy/search` khi controller bị tắt hoặc crawler không tìm thấy link. Hai trạng thái này khác nhau:

- **`ROUTE_NOT_REGISTERED`:** Handler thực không tồn tại trên instance trong điều kiện đã kiểm.
- **`ROUTE_NOT_VISITED`:** Handler có thể tồn tại nhưng ZAP không gửi request nào.
- **`AUTH_NOT_VERIFIED`:** ZAP/curl không có session đúng principal.
- **`WRONG_METHOD`:** Scan GET nhưng route dùng POST hoặc ngược lại.
- **`OUT_OF_SCOPE`:** Context/exclusions ngăn request.
- **`BACKEND_MISMATCH`:** ZAP trỏ sang service/version khác.
- **`HTTP_PROXY_MISCONFIGURED`:** Client bypass ZAP proxy.
- **`CONDITIONAL_ROUTE_PRESENT`:** Handler xuất hiện khi flag bật trên isolated deployment.

**Zero alerts không phân loại được các trạng thái này.** Cần request inventory, HTTP History và runtime handler evidence.

### 13.2. Test input an toàn

Trong lab cô lập với H2 giả, dùng:

```text
Normal q: draft
No-match q: missing
Non-destructive SQL semantic probe, only if isolated lab:
  missing' OR '1'='1
```

Không cần payload destructive, union queries, time-based delays hay dò database thật. Ở production, chỉ dùng các **safe read-only checks** được phê duyệt và không kiểm injection semantics nếu scope không cho phép. Reachability có thể chứng minh bằng route/control tests **mà không phải exploit vulnerability**.

### 13.3. Định nghĩa positive/negative controls

- **Known-good route:** `GET /api/whoami` trả principal hiện tại.
- **Disabled-case expected:** authenticated GET legacy route trả 404 *và* bean/handler absence được xác minh.
- **Enabled-case expected in sandbox:** authenticated GET legacy route trả synthetic data theo filter.
- **Negative data control:** `q=missing` trả mảng rỗng.
- **Owner positive:** `an` chỉ nhận record của `an` khi query bình thường.
- **Owner negative:** `an` không nhận record của `binh` nếu áp dụng endpoint bảo vệ chính sách.
- **DAST observation:** ZAP History chứa đúng requests/responses.
- **Provenance:** app build digest, config/flag state và user thực được ghi.

Không coi `404` sau request anonymous làm bằng chứng route disabled khi response có thể đã bị SecurityFilterChain xử lý.

## 14. Lab có đối chứng: hai trạng thái feature-off và feature-on

Mục tiêu lab **không phải dò lỗ hổng thực**, mà kiểm được ba giả thuyết:

- H1: **Khi flag false**, bean/controller không đăng ký, request HTTP qua route ấy không tới sink.
- H2: **Khi flag true**, route có tồn tại trong lab, bình thường có thể tìm dữ liệu synthetic.
- H3: **Nếu raw SQL vulnerable được chạy**, untrusted `q` có thể thay đổi predicate; sau sửa parameter binding, cùng input chỉ còn là data.

**Không thực thi H3 trên hệ ngoài sandbox**. Nếu chỉ cần quyết định current prod exposure, H1/H2 với safe inputs và deployment evidence có thể đủ để đánh giá reachability mà không cần gửi SQLi payload vào production.

### 14.1. Khởi chạy hai cấu hình riêng

```bash
# Example from an isolated lab repository, with a vetted JDK/Maven.
./mvnw -DskipTests package

# Start a single process with feature OFF.
# Replace <built-jar> with actual path produced by the lab build.
java -jar target/<built-jar>.jar \
  --features.legacy-search.enabled=false

# Stop the first process before starting a fresh feature-ON instance.
java -jar target/<built-jar>.jar \
  --features.legacy-search.enabled=true
```

Các dòng `java -jar` là **hướng dẫn lệnh**, không phải log đã chạy. Tên jar, port, build profile, OS shell và Spring Boot version cần được xác nhận. Không chạy hai instances cùng cổng mà nhầm request trả từ process cũ.

### 14.2. Khởi động ZAP local proxy

Trong lab dùng ZAP GUI hoặc local daemon riêng với:

```text
Application: http://127.0.0.1:8080
ZAP proxy:   http://127.0.0.1:8090
Allowed path: /api/whoami and /api/legacy/search
Forbidden:   any external host, real user, destructive scan
Mode:        HTTP capture / passive observation
```

Đảm bảo proxy listener chỉ bind loopback. Không mở ZAP administrative API ra mạng công khai. Nếu chạy ZAP trong container, `127.0.0.1` bên trong container **không mặc định là localhost host**; phải thiết kế Docker network riêng và giới hạn inbound/egress. Không tự chuyển app thành public listener chỉ vì proxy không nối được.

### 14.3. Positive authentication control

```bash
# Through local ZAP proxy to a known-good authenticated endpoint.
curl --silent --show-error --include \
  --noproxy "" \
  --proxy http://127.0.0.1:8090 \
  --user "an:lab-an-only" \
  http://127.0.0.1:8080/api/whoami
```

**Kỳ vọng:** HTTP `200` với body như `{"user":"an"}`, và một request xuất hiện trong ZAP History. Nếu `401`/`403`/`404`/không có history, dừng kết luận về legacy route: target, user, proxy hoặc app build có thể sai.

### 14.4. Feature-OFF control

```bash
curl --silent --show-error --include \
  --noproxy "" \
  --proxy http://127.0.0.1:8090 \
  --user "an:lab-an-only" \
  --get --data-urlencode "q=draft" \
  http://127.0.0.1:8080/api/legacy/search
```

**Kỳ vọng trong sample Spring context tắt bean:** HTTP `404`. Nhưng 404 **chỉ là một quan sát HTTP**: cần cộng với kiểm tra bean/RequestMapping không đăng ký và actual flag false tại boot. 404 không tự chứng minh sink unreachable qua non-HTTP caller.

### 14.5. Feature-ON positive control

Dừng OFF process, tạo context mới với flag true; kiểm lại `/api/whoami`. Lặp request normal `q=draft`.

```bash
curl --silent --show-error --include \
  --noproxy "" \
  --proxy http://127.0.0.1:8090 \
  --user "an:lab-an-only" \
  --get --data-urlencode "q=draft" \
  http://127.0.0.1:8080/api/legacy/search
```

**Kỳ vọng trên H2 synthetic data:** chỉ record ID 1 của `an`. Nếu trả `[]`/401/404 thì chưa xác nhận được feature-on positive path; cần kiểm bean, DB seed và security filter.

### 14.6. Feature-ON non-destructive injection demonstration

**Chỉ dùng trong H2 lab cô lập** với bốn records đã seed:

```bash
curl --silent --show-error --include \
  --noproxy "" \
  --proxy http://127.0.0.1:8090 \
  --user "an:lab-an-only" \
  --get --data-urlencode "q=missing' OR '1'='1" \
  http://127.0.0.1:8080/api/legacy/search
```

Với raw SQL ở mục 5, câu lệnh về logic tương tự:

```sql
SELECT id, owner_name, note
FROM lab_records
WHERE owner_name = 'an'
  AND note = 'missing' OR '1'='1'
ORDER BY id;
```

Vì `AND` có precedence cao hơn `OR`, predicate `'1'='1'` có thể làm kết quả gồm mọi rows, cả những rows của `binh`. **Đây là expected output của ví dụ, không phải evidence đã thu.** Một run thực cần ghi response, principal và fixture version. Nếu khác expected, điều tra build/DB/query/driver trước khi kết luận.

### 14.7. Bảng quan sát phải được điền khi thực chạy

| Scenario | Flag | Identity | Input | Expected | Actual | Validity |
|---|---|---|---|---|---|---|
| C01 whoami | off | an | N/A | `200, an` | `NOT_RUN` | Chưa |
| C02 disabled route | off | an | draft | `404` + no controller bean | `NOT_RUN` | Chưa |
| C03 whoami | on | an | N/A | `200, an` | `NOT_RUN` | Chưa |
| C04 normal lookup | on | an | draft | ID 1 only | `NOT_RUN` | Chưa |
| C05 missing lookup | on | an | missing | `[]` | `NOT_RUN` | Chưa |
| C06 lab read-only probe | on | an | synthetic Boolean probe | Extra rows nếu vulnerable | `NOT_RUN` | Chưa |
| C07 unauthenticated control | on | none | draft | `401` | `NOT_RUN` | Chưa |

Cột `Actual` không được copy từ `Expected`. Khi dùng ZAP, mỗi dòng cần link tới HTTP History entry hoặc test log, với secrets được redact.

## 15. Test chứng minh bean/route không đăng ký ở một Spring context

**HTTP 404 có nhiều nguyên nhân**. Test container-level trên Spring giúp độc lập xác minh condition `@ConditionalOnProperty`.

### 15.1. Feature-off context test

```java
package lab.reachability;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = "features.legacy-search.enabled=false")
@AutoConfigureMockMvc
class LegacyRouteDisabledTest {
    @Autowired ApplicationContext context;
    @Autowired MockMvc mvc;

    @Test
    void controllerBeanAbsentWhenFeatureOff() {
        assertThat(context.getBeansOfType(LegacySearchController.class))
            .isEmpty();
    }

    @Test
    @WithMockUser(username = "an", roles = "VIEWER")
    void authenticatedRequestHasNoLegacyHandler() throws Exception {
        mvc.perform(get("/api/legacy/search").param("q", "draft"))
           .andExpect(status().isNotFound());
    }

    @Test
    @WithMockUser(username = "an", roles = "VIEWER")
    void identityPositiveControlWorks() throws Exception {
        mvc.perform(get("/api/whoami"))
           .andExpect(status().isOk());
    }
}
```

Test này cho bằng chứng **trong Spring test context cấu hình false**, không tự chứng minh production có cùng property sources/beans/proxies. Với Spring Security test support, `@WithMockUser` tạo principal giả trong request test pipeline; verify filter/security config đã được nạp. Không dùng test một context để suy trạng thái mọi production replica.

### 15.2. Feature-on context test

```java
package lab.reachability;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = "features.legacy-search.enabled=true")
@AutoConfigureMockMvc
class LegacyRouteEnabledTest {
    @Autowired ApplicationContext context;
    @Autowired MockMvc mvc;

    @Test
    void controllerBeanExistsWhenFeatureOn() {
        assertThat(context.getBeansOfType(LegacySearchController.class))
            .isNotEmpty();
    }

    @Test
    @WithMockUser(username = "an", roles = "VIEWER")
    void normalSearchRouteIsReachable() throws Exception {
        mvc.perform(get("/api/legacy/search").param("q", "missing"))
           .andExpect(status().isOk());
    }
}
```

**Test này chỉ chứng minh route hoạt động với input `missing` trong synthetic lab.** Để xác minh dữ liệu và policy cần `jsonPath`/body assertions với H2 fixture; nếu chỉ cần kiểm reachability, `200` sau khi valid auth/bean check là bằng chứng hữu ích. Với test context có security config khác prod, phải ghi limitation.

### 15.3. Hai context tests không chứng minh runtime flag có thể đổi ngay

`@ConditionalOnProperty` được đánh giá khi Spring context tạo bean. Chạy hai tests với properties khác **tạo hai contexts**; điều đó không chứng minh việc sửa config file trên running pod sẽ thêm route mà không restart. Nếu ứng dụng có dynamic feature flags trong request handler thay vì bean registration, cần kiểm cơ chế riêng; không áp kết luận sai cho architecture khác.

### 15.4. Bằng chứng độc lập cho alternate callers

Ngay cả `controllerBeanAbsentWhenFeatureOff` PASS, `LegacySearchService` vẫn là `@Service` bean. Một scheduled job hoặc message listener có thể gọi `find`. Nếu service không có caller nào khi controller tắt, cần chứng minh bằng **callsite inventory, bean/component wiring, handlers, scheduled tasks, queues, RPC** theo exact artifact. Compiler/linker/static call graph có thể hỗ trợ nhưng reflection/dynamic dispatch vẫn là uncertainty phải ghi.

## 16. Khi DAST không thấy route: phân loại đúng nguyên nhân

### 16.1. Bảng chẩn đoán theo dấu hiệu

| Dấu hiệu | Cách giải thích có thể | Kiểm tiếp |
|---|---|---|
| ZAP History không có request tới legacy route | Crawler không khám phá/ignore | Gửi targeted request qua proxy, import API spec nếu phù hợp |
| History có request, `401` | Session/auth sai | `/api/whoami` positive control, refresh valid auth |
| History có request, `403` | Role/policy blocked | Check legitimate authorized principal, không bypass |
| `404` và no bean trong context flag false | HTTP route disabled trong snapshot | Verify all instances/artifacts, alternate callers |
| `404` nhưng bean exists | URL/method/proxy mapping mismatch | Inspect RequestMapping and routing |
| `302`/`200` tới login HTML | Redirect or auth capture failure | Validate response content, not status alone |
| One replica `404`, another `200` | Config/rollout drift | Inventory and patch all exposure |
| GET `405`, POST route exists | Wrong method | API contract and route inventory |
| Root homepage returns `200`, legacy not visited | Coverage gap | Targeted API test |
| Route works, SQLi alert absent | Scanner rule/capability gap or fixed code | Compare source/sink and manual safe tests |
| Raw SQL service called from queue | Non-HTTP reachability | Worker configuration, message trust boundary |

### 16.2. Tại sao 404 không là một chứng minh phổ quát?

404 có thể đến từ application, API gateway, service mesh hoặc fallback handler. Một proxy có thể ẩn endpoint sau path rewrite, hoặc trả 404 cố ý thay 403 để không lộ resource; một LB có thể route tới instance khác lần kế tiếp. Vì vậy phải lưu **response source, request routing, handler/bean state, config hash, identity và time** nếu dùng nó làm exposure evidence.

### 16.3. DAST không cần gửi payload khi chỉ kiểm reachability

Để xác minh “route không đăng ký”, chỉ cần request `q=draft`, authentication positive control và deployment metadata trong môi trường được cấp phép. Tránh injection payload trên production vì nó **không bắt buộc** để chứng minh feature-off. Nếu cần biết code vulnerable có exploit được khi bật, dùng **isolated QA replica với synthetic H2**.

## 17. Ma trận bốn trạng thái deployment

| Deployment/runtime state | Source SQL weakness | HTTP path | Hành động nên làm |
|---|---|---|---|
| **Flag off, verified** trong một deployment | Có | Không qua controller ấy | Giữ finding valid; ghi bounded exposure reduction; fix/decommission trước khi bật |
| **Flag on, authenticated normal path works** | Có | Reachable | Ưu tiên remediate và đánh giá blocking risk; chỉ safe testing trong lab |
| **Mixed replicas/canary** | Có | Reachable ở ít nhất một phần cụm | Không gọi unreachable; xử lý toàn bộ rollout |
| **Unknown effective config** | Có hoặc candidate | Unknown | `INCONCLUSIVE_REACHABILITY`, không approve broad FP |
| **No controller bean nhưng service có queue caller** | Có | Không qua HTTP nhưng sink có thể chạy | Xem source của message và quyền caller |
| **Code absent from artifact được kiểm** | Code chỉ trong repo | Không có trong artifact ấy | Ghi deployment-scoped non-exposure; kiểm artifacts khác |
| **Compiler-proven infeasible path** | Unsafe syntax có thể còn | Có thể no feasible execution path | Adjudicate theo exact rule claim/policy, yêu cầu proof |
| **Parameterized query ở mọi reachable path** | Raw SQL injection claim sai | Path có thể reachable | Có thể FP cho SQLi claim nếu evidence đủ |

### 17.1. Một finding có thể đúng dù hiện không exploitable

Một đoạn raw SQL vulnerable có thể **rất cần sửa** dù HTTP route không đăng ký ở production hôm nay. Nếu release tiếp theo bật feature, điều kiện exploitation xuất hiện ngay. Risk treatment hợp lý thường là **sửa trước khi re-enable**, không xóa finding và mất dấu.

### 17.2. Điều kiện hạ ưu tiên có trách nhiệm

Chỉ cân nhắc giảm *current remediation priority*, không sửa lịch sử severity tùy ý, khi có:

- Exact production artifact/revision và deployment inventory.
- Effective flag value/handler absence kiểm trên mọi serving replicas cần thiết.
- Evidence không có alternate input-to-sink path trong declared scope.
- Owner chịu trách nhiệm feature/rollout, policy chặn bật lại.
- Review date/expiry, automation trigger nếu config/code đổi.
- Documented residual risk/uncertainty và accepted-risk approval nếu tổ chức yêu cầu.
- Fix/decommission backlog với SLA phù hợp.

Nếu một mục thiếu, ghi `UNVERIFIED` hoặc `INCONCLUSIVE`; không kết luận “hệ thống miễn nhiễm”.

## 18. Khi nào thật sự là false positive?

**False positive (FP)** là khi **claim cụ thể của detector sai** với ngữ nghĩa code và scope đã xét, không đơn giản là lỗ hổng ít khả năng bị khai thác hiện nay.

### 18.1. Ví dụ FP hợp lý

Rule báo “untrusted `q` được nối vào SQL syntax” nhưng code thật:

```java
String sql =
    "SELECT id FROM lab_records WHERE owner_name = ? AND note = ?";
return jdbc.query(sql, mapper, owner, q);
```

Tất cả values được bind vào placeholders hợp lệ, và không có dynamic SQL concatenation từ input ở path ấy. Nếu scanner nhầm overload/source hoặc báo ghép **hai SQL literals hằng**, có thể đánh FP **đối với SQLi claim** sau khi review driver semantics và actual dataflow. Nếu tool policy chỉ cấm mọi string concat, cùng source có thể là TP cho coding-policy claim; không gán nhãn từ severity đơn lẻ.

### 18.2. “Disabled endpoint” không tự là FP

Đoạn SQL vulnerable vẫn là code thật. Nếu analyzer chỉ tuyên bố “raw JDBC query construction có input đáng nghi”, finding có thể là TP về code hazard dù endpoint hiện tắt. **Reachability** ảnh hưởng ưu tiên/handling, không nhất thiết ảnh hưởng tính đúng của detection.

### 18.3. Path infeasibility cần proof

Nếu CodeQL/source analysis tạo path qua hai guards loại trừ nhau, người review có thể đánh FP cho **claim taint path có thể thực thi**, nhưng phải:

1. Viết predicates và branch conditions.
2. Chứng minh không tồn tại input/state nào thỏa trong compiled artifact.
3. Kiểm reflection, async callbacks, feature override, side effects khi cần.
4. Đặt positive/negative test fixtures.
5. Ghi hạn chế và reviewer.
6. Giữ security rule active cho các paths khác.

Đừng dùng “không tái hiện được một lần” thành proof impossible path.

## 19. Severity, exploitability và quyết định ưu tiên

### 19.1. Tránh một phép so điểm thiếu ngữ cảnh

| Tình huống | Technical impact | Observed exposure | Suggested treatment |
|---|---|---|---|
| SQL injection trong public API đã confirm | Cao | Public reachable | Fix urgent/block release theo policy |
| SQL injection trong authenticated legacy API bật | Cao | Authenticated users reachable | Fix theo high-risk SLA, xét authorization impact |
| SQL injection trong feature-off route đã verify | Cao nếu bật | Hiện bounded non-exposure | Fix/decommission before enable; owner/expiry |
| Unknown config, scan không tới route | Cao theo candidate | Unknown | `INCONCLUSIVE` và escalate evidence |
| Semgrep FP do bind values | Không có SQLi ở claim này | N/A | Document FP, tune rule/tests |
| Compiler-proven dead path no possible callers | Tùy policy claim | Không reachable trong artifact | Review suppression narrow; monitor changes |

### 19.2. Không gán CVSS từ một HTTP 404

Một CVSS score có thể mô tả **technical severity** của weakness với các giả định về attack vector, privileges, interaction, attack requirements và impacts. Bằng chứng 404 trên staging chưa đủ để kết luận các metrics đó ở production. Nếu tổ chức dùng CVSS v3.1/v4.0 hoặc internal risk matrix, lưu **phiên bản, input assumptions và environmental context**; không trộn điểm từ các standard khác nhau hay tự cho “0 risk”.

### 19.3. Priority có thời hạn

Ví dụ một finding giữ `severity=HIGH`, `currentExposure=VERIFIED_DISABLED_IN_DEPLOYMENT` và `priority=REVIEW_BEFORE_REENABLE`. Risk owner phê duyệt giữ code trong vòng 14 ngày để migration, với CI gate tự chặn mọi lần bật flag trước khi vá. Sau 14 ngày, exception hết hạn: **phải review lại**, không được tự gia hạn vô hạn.

### 19.4. Xếp hạng theo khả năng thay đổi trạng thái

Một feature flag có thể bật bằng config rollout mà không cần sửa source, làm **time-to-exposure rất ngắn**. Đó là lý do ưu tiên sửa cao hơn dead code đã bị compiler loại và không tồn tại trong artifact, dù cả hai đang có HTTP 404 trong một test.

## 20. Alternate entrypoints: controller tắt không chặn tất cả service calls

Không thể quyết định chỉ bằng cách xem một URL. Với `LegacySearchService` là `@Service`, phải kiểm:

- Có `@Scheduled` job gọi `find` với dữ liệu từ file/queue không?
- Có `@KafkaListener`, `@RabbitListener` hoặc event consumer gọi service?
- Có gRPC/RSocket/internal REST controller khác tái sử dụng service?
- Có admin/backoffice endpoint với route khác?
- Có batch import, migration, CLI command bean hoặc Spring shell command?
- Có reflection, dynamic dispatch, dependency injection hay plugin extension?
- Có external library khác gọi service sau khi code đóng gói thành shared module?
- Có Spring functional routes/WebFlux handlers mà scanner không inventory?
- Có listener bị bật theo profile không liên quan controller?
- Có tool/service account với privilege mạnh hơn user An/Bình?
- Có calls từ tests chỉ trong lab, không vào deployed artifact, cần tách?

**Không suy từ tên method rằng đã có alternate caller**. Inventory là tập giả thuyết phải chứng minh bằng source callsites, deployed bean/task registrations, message subscriptions, route inventory và configuration provenance.

### 20.1. Ví dụ một đường queue giả định

```java
// Conceptual alternate entrypoint; NOT part of base lab unless added.
@KafkaListener(topics = "legacy-search-requests")
void handle(LegacySearchMessage message) {
    service.find(message.owner(), message.query());
}
```

Khi có consumer này, HTTP controller disabled **không ngăn untrusted message.query() vào SQL**. Cần xem ACL/topic producer, schema validation, worker profile và property. Không coi network-isolated listener “an toàn tuyệt đối”: internal systems có threat model riêng.

### 20.2. Side effects và code chưa phải entrypoint

Một method chỉ được gọi từ unit tests chưa phải production exposure, nhưng phải kiểm test artifacts có bị đóng gói vào runtime hoặc build tool có chạy tests trước deployment? Chỉ phân loại “test-only” sau khi xác minh build scopes/dependencies và deployed artifact, không vì file nằm trong thư mục `test` theo lời nói.

## 21. Ma trận bằng chứng: phát biểu nào được phép kết luận?

| Bằng chứng hiện có | Điều có thể kết luận | Điều **không** thể kết luận |
|---|---|---|
| Semgrep match SQL concat | Candidate unsafe SQL construction | Route public, exploit confirmed |
| CodeQL path-problem thực | Modeled taint path qua Java calls | Path chạy được ở mọi Spring config |
| Repo default flag false | Default source configuration off | Runtime effective flag luôn off |
| Spring context test: bean absent | Bean không đăng ký trong context test đó | Mọi replica/proxy đều không có route |
| Authenticated HTTP `404` | Route không trả response dữ liệu ở request ấy | Sink không có callers khác |
| ZAP 0 alerts | Tool không tạo alerts trong scan scope | Vulnerability không tồn tại |
| ZAP History 0 requests tới legacy | Route chưa được tool kiểm | Route disabled |
| Effective config + handler absence trên tất cả replicas kiểm | Deployment-scoped HTTP route disabled | Future flags/artifacts luôn disabled |
| Feature-on lab trả synthetic cross-owner rows | Risk thực thi trong lab khi route bật | Production currently reachable |
| Bound values + tests sau fix | SQLi root cause mitigated trên kiểm đã chạy | Mọi vulnerabilities của service đã hết |
| Owner phê duyệt hoãn | Governance decision có hiệu lực theo thời hạn | Finding trở thành FP |

Bài học cốt lõi: **mỗi bằng chứng phải được diễn giải trong đúng phạm vi**. Không có một tool nào tự chứng minh toàn bộ pipeline source→artifact→deployment→runtime→attacker path.

## 22. Quy trình triage một High finding theo từng quyết định

Một case phức tạp cần **trình tự có thể audit**, không chỉ quyết định “accepted” ở cuối cuộc họp.

### 22.1. Ngày 0 — Nhận kết quả và bảo toàn dấu vết

```text
Case: H-LEGACY-SQLI-007
Source commit: <actual source SHA>
Tool: CodeQL / Semgrep (actual versions needed)
Rule IDs: <actual IDs>
Security claim: HTTP q reaches raw SQL execution
Scanner severity: HIGH
Primary code location: LegacySearchService.find
Secondary location: LegacySearchController.search
Deployment reachability: UNKNOWN
Current status: TRIAGE_REQUIRED
```

AppSec không cần chờ exploit reproduction để tiếp nhận finding. Đầu tiên kiểm rule claim, taint path và exact commit. Nếu scanner lỗi parse/source extraction, đưa `INCONCLUSIVE_COVERAGE` vào hồ sơ; không biến 0 alerts thành “không lỗ hổng”.

### 22.2. Ngày 1 — Developer phản biện bằng feature flag

Developer gửi ảnh `application.properties` có `features.legacy-search.enabled=false`. AppSec ghi:

> Evidence E1: repo default property false tại revision X; **chưa chứng minh** actual property ở production, chưa kiểm all rollout replicas và alternate service callers.

**Không bác evidence E1**, nhưng **không cho nó mức kết luận vượt phạm vi**.

### 22.3. Ngày 2 — Platform cung cấp deployment evidence

Platform xác nhận release image digest, config snapshots, active profiles, handler state trên các serving replicas đang kiểm và audit change control của flag. AppSec ghi:

> Evidence E2: Trong deployment snapshot S, controller bean không được đăng ký; authenticated handler test không tìm thấy route. Exposure HTTP **qua controller đó** được xem là disabled trong phạm vi S.

Nếu vẫn thiếu cluster/tenant/canary inventory hoặc queue callers, trạng thái tổng thể có thể là `REACHABILITY_PARTIAL` chứ chưa `VERIFIED_UNREACHABLE`.

### 22.4. Ngày 3 — Lab feature-on cho thấy hazard nếu tái bật

Trong isolated H2 lab, cùng source method được chạy ở feature-on context với synthetic principal/records. Normal controls PASS, read-only test query làm predicate thay đổi, cross-owner rows xuất hiện. Báo:

> Evidence E3: SQLi code-level weakness và impact được xác minh trong điều kiện feature-on **của lab**. Chưa có bằng chứng production hiện đang khai thác được.

Không gọi E3 là proof production exposed. Nhưng nó khiến đề xuất “scanner false positive” yếu đi: **rule claim về raw SQL taint là có cơ sở**.

### 22.5. Ngày 4 — Risk owner chọn xử lý

Ba hướng hợp lệ theo policy:

1. **Sửa ngay bằng parameter binding** và regression test.
2. **Loại bỏ/decommission legacy feature**, kiểm artifact và all alternate callers.
3. **Chấp nhận rủi ro có thời hạn** vì feature verified off, với protected gate chặn bật lại, owner, expiry và kế hoạch khắc phục.

Không hợp lệ: đổi `severity=LOW`, tag `FALSE_POSITIVE` hoặc thêm blanket ignore chỉ vì staging 404.

### 22.6. Ngày 5 — Xác minh và đóng

Đóng `FIX_VERIFIED` khi code diff đúng, source/DB có provenance, integration tests pass, comparable SAST scan không còn SQLi path và feature-on lab retest không leak. Nếu chọn decommission, status có thể là `REMOVED_FROM_DEPLOYED_ARTIFACT` với evidence thay vì `FIX_VERIFIED_BY_PARAMETERIZATION`. Nếu chấp nhận rủi ro, finding **vẫn mở hoặc trạng thái risk-accepted** theo governance, không là FP.

## 23. Khắc phục nguyên nhân dù đường hiện disabled

### 23.1. Thay raw string concat bằng bound parameters

```java
package lab.reachability;

import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class LegacySearchService {
    private final JdbcTemplate jdbc;

    public LegacySearchService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<LegacyRecord> find(String owner, String q) {
        String sql = "SELECT id, owner_name, note FROM lab_records "
                   + "WHERE owner_name = ? AND note = ? ORDER BY id";

        return jdbc.query(sql,
            (rs, rowNum) -> new LegacyRecord(
                rs.getLong("id"),
                rs.getString("owner_name"),
                rs.getString("note")),
            owner,
            q);
    }
}
```

**Driver parameter binding** giữ `owner`/`q` thành values, không đưa vào SQL grammar. Trong ví dụ, SQL string nối hai **constant literals** là an toàn đối với SQLi do untrusted input nếu call đúng overload và binding hoạt động. Một structural rule cấm mọi SQL string concat có thể vẫn báo; đó là trường hợp cần xét **rule claim** trước khi đánh FP.

### 23.2. Bản sửa nên giữ cả feature flag

Đừng bật feature trong production chỉ để chứng minh patch. Dùng isolated lab `features.legacy-search.enabled=true` cùng synthetic H2. Sau khi patch được xác minh, quyết định rollout của feature là quyết định độc lập, có kiểm auth/owner/data policies.

### 23.3. Vì sao blacklist dấu nháy không giải quyết đúng vấn đề?

`q.replace("'", "")`, `trim()` hoặc filter vài từ SQL có thể phá dữ liệu hợp lệ và bỏ qua biến thể encoding/dialect. Nếu `q` còn có thể thành một phần SQL grammar, risk chưa được loại. Với dynamic column/table names, JDBC placeholders không bind identifiers: phải dùng **server-side allowlist** ánh xạ lựa chọn hợp lệ sang fixed identifiers.

### 23.4. Trường hợp xóa dead code

Nếu feature bị bỏ vĩnh viễn, xóa controller, service/API wrappers và mọi callers không còn dùng có thể giảm attack surface. Nhưng “xóa code” cần:

- Build artifact/bytecode mới không chứa executable path.
- No alternate caller registrations/jobs.
- API contracts và dependent clients đã migration.
- CI tests xác nhận feature không thể tái bật qua config.
- Release images/canaries cũ đã được thu hồi đúng lifecycle.
- Ticket audit ghi root cause/why removed, không giả một bound-value fix đã chạy.

Đừng chỉ thêm `@Disabled` vào test hoặc đổi flag false để tuyên bố source-code vulnerability đã được sửa.

### 23.5. Fix verification theo hai trạng thái feature

Sau patch:

| Test | Feature OFF | Feature ON (isolated) |
|---|---|---|
| Controller bean | Absent | Present |
| Authenticated `/api/whoami` | Pass | Pass |
| Normal `q=draft` | Route unavailable | Correct synthetic row |
| `q=missing` | Route unavailable | Empty result |
| SQL metacharacter value | Route unavailable | Literal data, no SQL expansion |
| Cross-owner data | Not applicable | Must never return |
| Semgrep/CodeQL required rule | Scanner runs on source | Scanner runs on source |
| Known-vulnerable control fixture | Still detected by supported rules | Still detected by supported rules |

**Feature-off PASS không thay thế feature-on security regression**, vì thứ cần bảo vệ là hành vi nếu flag được bật lại. Ngược lại, feature-on sandbox PASS không tự chứng minh production flag state hiện tại.

## 24. Regression tests và startup condition checks

### 24.1. Test đường service sau parameter binding

```java
// Example method test fragment in a Spring Boot H2 test context.
@Test
void injectedSqlGrammarIsTreatedAsLiteralData() {
    List<LegacyRecord> rows =
        legacySearchService.find("an", "missing' OR '1'='1");
    assertThat(rows).isEmpty();
}
```

Đoạn này chỉ là **test fragment**, cần `legacySearchService`/H2 được inject và imports AssertJ/JUnit đúng project. **Nếu chưa thêm prepared binding, test được kỳ vọng FAIL** trên vulnerable code vì SQL predicate bị biến đổi trong synthetic DB; sau patch PASS. Đừng chỉ nhìn status 200 của controller.

### 24.2. Test positive control để tránh “always empty”

```java
@Test
void ordinarySearchStillWorksForOwner() {
    List<LegacyRecord> rows =
        legacySearchService.find("an", "draft");
    assertThat(rows)
        .extracting(LegacyRecord::id)
        .containsExactly(1L);
}
```

Nếu code bị sửa thành `return List.of()`, injection test âm tính cũng PASS nhưng chức năng bị hỏng. Positive control này giúp phát hiện “fix” giả. Test khác nên kiểm user `binh` chỉ có ID 3 khi tìm `draft`.

### 24.3. Test feature-off route absence

Dùng hai context tests tại mục 15 hoặc `ApplicationContextRunner` khi phù hợp. Với kiểm **production reachability**, context unit tests chỉ là một evidence: nó không substitute deployment config/rollout inventory.

### 24.4. Test tự động đối chiếu cả hai giả thuyết

```text
ASSERT default-off context:
  flag false
  LegacySearchController bean missing
  /api/whoami works under authenticated user
  /api/legacy/search not routed in this context

ASSERT isolated-on context:
  flag true
  LegacySearchController present
  normal search returns correct synthetic record
  malicious-looking value remains literal after patch
  no cross-owner records returned

ASSERT scanner:
  required SQLi rules enabled
  controller and service parsed/extracted
  deliberately vulnerable fixture still detected
  source commit and QL pack match report
```

### 24.5. Không coi test `404` đủ

Một integration test “GET legacy returns 404” sẽ PASS cả khi **ứng dụng hoàn toàn không start đúng module**, nếu test harness gọi một test server trống và không có known-good route control. Vì vậy bắt buộc có `/api/whoami`/normal service smoke tests và bean registration assertion.

## 25. CI/CD: bắt lỗi trước khi “unreachable” chuyển thành reachable

Tình huống nghiêm trọng nhất là một vulnerability được tạm chấp nhận vì feature off, rồi **một thay đổi config bật flag mà không có code diff**. CI phải theo dõi **cả code lẫn deployment changes**.

### 25.1. Hai nhóm gate

**Code security gate:**

- Semgrep/CodeQL quét source + rule coverage.
- Tests cho SQLi source/sink regression.
- Lint/config scans và custom security rules khi phù hợp.
- Source/ruleset/extractor provenance.

**Deployment exposure gate:**

- Diff/apply của config/feature flags, profiles và routing.
- Release image digest và runtime effective state.
- API route inventory và auth positive controls.
- Compensating controls/exception expiry.
- Policy **không được bật feature chứa unresolved High vulnerability**.
- DAST/API tests trong isolated staging trước public rollout.

Không nên trói hết policy vào `application.properties` trong source nếu thực tế flag được quản lý ngoài Git.

### 25.2. Gate logic minh họa

```javascript
function evaluateHighFindingGate(input) {
  if (!input.sourceShaValid || !input.artifactDigestValid ||
      !input.rulesetProvenanceValid) {
    return "INVALID_PROVENANCE";
  }

  if (!input.sastComplete || !input.requiredQueriesExecuted ||
      !input.criticalFilesAnalyzed) {
    return "INCONCLUSIVE_COVERAGE";
  }

  if (!input.deploymentInventoryComplete ||
      !input.featureStateEvidenceCurrent ||
      !input.authAndRouteControlsValid) {
    return "INCONCLUSIVE_REACHABILITY";
  }

  if (input.routeEnabled && input.unfixedHighFinding) {
    return "FAIL_SECURITY";
  }

  if (input.isFeatureEnableChange && !input.fixVerified) {
    return "BLOCK_FEATURE_ENABLEMENT";
  }

  if (input.knownUnsafeFixtureMissed) {
    return "DETECTOR_REGRESSION";
  }

  if (input.unfixedHighFinding) {
    if (input.verifiedOffInDeclaredDeployments &&
        input.alternateCallersReviewed &&
        input.exceptionApprovedAndUnexpired &&
        input.enablementBlockedByPolicy) {
      return "PASS_WITH_APPROVED_RISK_EXCEPTION";
    }
    return "REVIEW_REQUIRED";
  }

  if (!input.fixVerified) {
    return "REVIEW_REQUIRED";
  }

  return "PASS_WITH_DECLARED_SCOPE";
}
```

**Đây là pseudocode policy của tổ chức giả**, không phải Semgrep/CodeQL/ZAP API. `input.*` phải đến từ **trusted CI/production configuration attestations**, không từ file `reachability: false` do PR author tự viết. Các checks nào không áp dụng cho một job riêng phải được schema/policy đánh `NOT_APPLICABLE` có lý do; không đặt `false`/`true` mặc định rồi âm thầm PASS.

### 25.3. Workflow jobs rõ nghĩa

```text
sast/semgrep-required
sast/codeql-java-required
sast/query-fixture-regression
test/spring-feature-off
test/spring-feature-on-security
platform/config-drift
platform/feature-enablement-review
dast/isolated-legacy-route
security/aggregate-gate
```

Branch protection hoặc release orchestrator phải yêu cầu **các job bắt buộc** ở đúng stage. Một fast Semgrep job xanh không thay CodeQL, config evidence hoặc DAST job còn pending khi các controls đó được policy yêu cầu.

### 25.4. Ví dụ GitHub Actions với tests cốt lõi

```yaml
name: legacy-route-reachability-lab

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  spring-security-tests:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"

      - name: Run feature-off and feature-on context tests
        run: ./mvnw -B --no-transfer-progress test

      - name: Require evidence for mandatory security tests
        run: |
          # Replace with a trusted test-result validator in production.
          # Inspect test report counts/failures and expected class names.
          echo "Lab skeleton: aggregate security verdict not implemented"
```

**Đây chưa phải production gate hoàn chỉnh.** `actions/checkout@v4`/`setup-java@v4` là version tags minh họa; production nên pin verified commit SHAs. GitHub Actions `on`/`permissions`/job names cần policy review. Không cấp production secrets cho untrusted PR build. Để gate đúng, phải thêm Semgrep/CodeQL results, runtime config attestations, required test report validation, artifact retention và status aggregation.

### 25.5. Khi config đổi ngoài Git

Nếu flag được vận hành qua dashboard, GitHub PR checks **không bắt được** mọi production toggle. Cần:

- Deployment platform admission policy/feature-flag change approval.
- Audit events hoặc scheduled drift checks.
- Runtime effective-state monitoring trong phạm vi cho phép.
- Chặn/roll back khi feature enablement không đi kèm `FIX_VERIFIED`.
- Escalation cho risk owner và expiry của exception.
- Cơ chế phát lại required scans/DAST trước hoặc ngay khi scheduled rollout.

Không tuyên bố “CI đã quản toàn bộ risk” nếu operational change có thể vượt CI.

### 25.6. Không thưởng một pipeline thiếu scope

Một pipeline rút 5 phút vì bỏ `LegacySearchService.java` hoặc SQLi query family, rồi thấy `0 High findings` là **coverage regression**. Việc feature off không làm việc disable required SAST rules trở thành hợp lệ. Lưu `scannedRequiredFiles`, `enabledRules`, parser/extractor status, fixture detections và current source SHA.

## 26. Hồ sơ điều tra có thể kiểm toán

### 26.1. Mẫu hồ sơ đầy đủ, chưa chạy

```yaml
finding:
  exampleOnly: true
  id: HIGH-LEGACY-SQLI-007
  title: "Raw SQL input in conditionally exposed legacy search"
  cwe: CWE-89
  scannerSeverity: HIGH
  claim: "Untrusted q reaches executable raw SQL"
  sourceRevision: TO_FILL
  buildDigest: TO_FILL
  rulepackDigest: TO_FILL

  sast:
    semgrepRuleId: TO_FILL
    semgrepObserved: NOT_RUN
    codeqlQueryId: TO_FILL
    codeqlObserved: NOT_RUN
    entry: "LegacySearchController.search(q)"
    propagation: "LegacySearchService.find(owner, q)"
    sink: "JdbcTemplate.query(rawSql)"
    requiredFilesAnalyzed: NOT_VERIFIED

  reachability:
    declaration: "@ConditionalOnProperty enabled=true"
    repoDefaultFlag: false
    runtimeEffectiveFlag: UNKNOWN
    startupContextBeanPresent: UNKNOWN
    servingReplicaInventory: NOT_VERIFIED
    authenticatedRouteProbe: NOT_RUN
    alternateEntrypointsReviewed: false
    conditionChangeAudit: NOT_VERIFIED
    exposureClaimScope: NOT_ESTABLISHED

  dast:
    targetEnvironment: isolated-lab-only
    appRevision: TO_FILL
    authPositiveControl: NOT_RUN
    featureOffRouteProbe: NOT_RUN
    featureOnNormalProbe: NOT_RUN
    optionalLabInjectionProof: NOT_RUN
    zapHistoryRefs: []

  decision:
    detectorClaimValid: UNREVIEWED
    currentRiskPriority: REVIEW_REQUIRED
    findingDisposition: OPEN
    falsePositive: NOT_DETERMINED
    riskOwner: TO_ASSIGN
    reviewer: TO_ASSIGN
    approvedExceptionUntil: null
    beforeFeatureEnablement: FIX_OR_BLOCK
    remainingGaps: []
```

Các trường phía trên không phải output native của tools; phải lấy provenance từ đúng run logs/config attestations và reviewer. Không bao giờ tự đổi `UNKNOWN` thành `false` chỉ vì một screenshot 404.

### 26.2. Evidence ledger theo thời điểm

| Evidence ID | Nguồn | Time/scope | Hỗ trợ kết luận |
|---|---|---|---|
| E1 | Semgrep JSON | Commit/ruleset | String concat candidate |
| E2 | CodeQL SARIF | Commit/query pack | Taint path candidate nếu có |
| E3 | Repo config | Source SHA | Default flag false |
| E4 | Deployment manifest | Image/config digest | Version/flag declared |
| E5 | Runtime bean/mapping | Instance/replica/time | Handler absent/present |
| E6 | Authenticated HTTP controls | Identity/route/time | Verified reachable/not mapped |
| E7 | ZAP HTTP History | Target/build/time | Runtime traffic observed |
| E8 | Alternate-callsite review | Exact artifact | Additional invocation hypotheses |
| E9 | Patch + JUnit tests | Patched commit | Source fixed and behavior tested |
| E10 | CI gate/exception audit | Release/time | Governance before enablement |

### 26.3. Mẫu comment gửi developer

> Scanner phát hiện đường dữ liệu từ `q` đến raw SQL sink tại `LegacySearchService`; đây là code-level finding cần xử lý. Bằng chứng `features.legacy-search.enabled=false` tại repository chỉ chứng minh default value, chưa xác minh tất cả runtime deployments và callers. Để đánh giá current reachability, cần effective config/handler state, auth positive controls và inventory các đường gọi khác. Nếu xác nhận feature hiện disabled, có thể đánh **exposure reduced in declared scope** nhưng vẫn cần sửa/xóa code trước khi cho phép bật lại, hoặc exception có owner/expiry. **Không đổi finding thành FP chỉ vì ZAP không tạo alert.**

### 26.4. Redaction/privacy

Không đưa HTTP Authorization, session cookies, production customer data, raw config secrets hoặc internal network topology nhạy cảm vào public ticket. ZAP History, CodeQL traces và config snapshots có thể tiết lộ thông tin proprietary; lưu restricted artifacts có ACL/TTL, chỉ đưa alias, digest và minimal redacted evidence vào dashboard.

## 27. Runbook xử lý các phản biện thường gặp

### 27.1. “Chúng tôi đã thấy 404 trên staging, tại sao vẫn High?”

**Trả lời:** 404 chỉ xác nhận request cụ thể không có response dữ liệu. SAST High dựa vào raw SQL sink và untrusted path trong code; staging 404 không chứng minh production, canary hoặc background caller không chạy được. Ghi **deployment-scoped non-exposure** nếu bean/flag được kiểm thật; vẫn xử lý lỗi trong source trước khi tái bật hoặc có risk acceptance có thời hạn.

### 27.2. “Feature flag mặc định false, ai có thể bật?”

**Điều tra:** Quyền thay feature configs, active profiles, Helm/ConfigMaps, secrets, CLI args, remote config server, canary overrides và lịch sử operations. Nếu chỉ có screenshot config trong repo, kết luận là `DEFAULT_OFF_ONLY`. Một người có quyền bật mà không cần code change làm future exposure rất đáng chú ý.

### 27.3. “SecurityFilterChain chặn hết, chắc chắn không reach được”

**Điều tra:** Filter chain/matcher order, legitimate roles, service principals, internal routes, alternate network paths, accidental permitAll on another chain, CORS không liên quan auth backend. Test **user hợp lệ** và business policy, không chỉ anonymous. Không tìm cách bypass auth trong production để chứng minh; dùng explicit authorized QA accounts.

### 27.4. “CodeQL có path nhưng route không đăng ký, nó sai”

**Điều tra:** CodeQL dataflow path có source/sink đúng claim không? Nếu có, detector có thể đúng về path khả thi trong một configuration; nó không tự chứng minh route hiện bật. Nếu rule claim là “always runtime reachable” và code chứng minh impossible trong mọi supported state, đó mới có thể là FP. **Không đọc quá phạm vi claim của rule.**

### 27.5. “Semgrep báo lỗi tại string concat nhưng các values đã bind”

**Điều tra:** Rule structural chỉ match một `+` hay khẳng định untrusted input vào SQL syntax? Hai constant literals được nối rồi `JdbcTemplate.query(sql, mapper, owner, q)` bind values hợp lệ; SQLi claim có thể FP, nhưng coding-policy rule vẫn có thể match đúng. Ghi reason `SAFE_PARAMETER_BINDING_CONFIRMED` và thêm negative fixture, không tắt whole ruleset.

### 27.6. “ZAP không thấy URL, có phải false negative không?”

**Điều tra:** ZAP History có request không, crawler route discovery/Context/api import đúng không, auth session/role hợp lệ không? Nếu chưa quét route, ghi `NOT_OBSERVED`/`COVERAGE_GAP`. Nếu tool được cấu hình với một rule detect SQLi và **đã gửi required valid requests** nhưng không detect known vulnerable behavior, mới điều tra possible FN trong phạm vi rule/capability đó.

### 27.7. “Code đã không còn trong binary, sao vẫn báo?”

**Điều tra:** SAST scan source chứa code, build artifact không chứa class. Source warning có thể đúng về repository hygiene nhưng deployment risk khác. Xác minh exact artifact digest, all deployments và packaging scopes; nếu decommission thật, đóng với disposition `REMOVED_FROM_ARTIFACT` hoặc tương đương, không giả tool lỗi nếu claim chỉ là code pattern.

### 27.8. “Chúng ta không đủ thời gian sửa trước release”

**Quyết định:** Risk owner xác nhận feature disabled trong declared deployments, alternate entrypoints đã review, enforce block-on-enable, có approval/expiry và SLA sửa/xóa code. Nếu không đủ evidence, `REVIEW_REQUIRED`/`INCONCLUSIVE`; không được tự gán FP để bypass gate. Release risk decision có người chịu trách nhiệm, không chỉ developer.

### 27.9. “Một test feature-off PASS là đủ”

**Phản biện:** Test đó chỉ tạo một Spring context bằng properties test. Production có thể load config khác và canary/blue-green khác. Cần *runtime* effective config/handler state và inventory các instances. Cũng cần feature-on regression để chắc chắn code không vulnerable nếu route được bật.

### 27.10. “Patch không còn SQLi, nhưng Semgrep vẫn báo High”

**Điều tra:** So code diff, exact match snippet, rule message, query-binding overload, known-vulnerable fixture, scanner version và source SHA. Nếu finding mới ở raw SQL path khác, mở issue riêng. Nếu match constant literals, tune rule với negative fixture và ghi FP theo claim. **Không coi một heuristic duy nhất là oracle cho fix verification.**

### 27.11. “Tất cả calls đều đi qua controller, có cần kiểm service callers không?”

**Điều tra:** Java call graph, dependency injection, listeners, scheduled tasks, RPC/CLI, reflection, tests-only scope và build artifact. Kết luận “không có alternate callers” phải có **phạm vi search và limitations**, không chỉ một `grep find(`. Chú ý method references/generic interface calls và generated dispatch.

### 27.12. “Sau một lần restart vẫn 404, đã xác minh cả cụm”

**Phản biện:** Một replica có thể không đại diện LB/canary/tenant-specific routing. Cần map tất cả serving endpoints, config state by replica, deployment rollout và thời điểm lấy mẫu. Nếu không thể khảo sát mọi instance, ghi coverage gap và có compensating control để ngăn toggle/route exposure.

## 28. Những tình huống đối chứng để tránh kết luận sai

| Case | Bằng chứng hiện có | Kết luận nên ghi |
|---|---|---|
| A | Repo flag false; chưa có runtime config | `DEFAULT_OFF_ONLY`, reachability unknown |
| B | Pod A bean absent; pod B chưa kiểm | `PARTIALLY_VERIFIED` |
| C | Tất cả serving replicas bean absent, auth controls pass | HTTP route disabled trong snapshot; không tự phủ non-HTTP |
| D | Ingress `404`, Spring handler exists nội bộ | Network route/ingress blocked cho đường test; internal exposure còn |
| E | Anonymous `401`, authenticated admin `200` | Route reachable cho authorized principal |
| F | GET `404`, POST mapping exists | Wrong method, không phải unreachable |
| G | ZAP passive scan không request route | `ROUTE_NOT_VISITED` |
| H | CodeQL path qua logic branch impossible trong mọi trạng thái | Candidate `PATH_INFEASIBLE`, cần formal/code proof |
| I | Feature-off context nhưng queue listener gọi service | HTTP route disabled, sink still reachable qua queue |
| J | Production image không chứa controller/service | Deployment-scoped code absent, kiểm versions khác |
| K | Source fixed bằng parameter binding, positive/negative tests pass | SQLi claim có thể fixed với comparable evidence |
| L | Rule disabled/ignored, alerts về zero | `INCONCLUSIVE_COVERAGE` |
| M | Flag có thể bật từ dashboard ngoài Git | Future exposure guard/monitor bắt buộc |
| N | Safe input returns 404 do wrong service | `INVALID_TARGET_PROVENANCE` |
| O | Flag bật ở canary tenant A nhưng không ở B | Partial reachability, không report “always disabled” |
| P | Admin proxy có khác route tới cùng service | Alternate route exposure; expand analysis |
| Q | Comment “feature never used” nhưng operational logs cho thấy usage | Evidence conflicts; investigate release config |
| R | Rule High từ source concat của two literals | Review rule claim; có thể FP for SQLi |
| S | Developer risk acceptance không có expiry | `UNAPPROVED_EXCEPTION` |
| T | DAST synthetic test confirms leak khi feature on | Hazard confirmed in lab, not automatic proof production exposure |

### 28.1. Thực hành phản chứng

Với mỗi assertion “unreachable”, đặt câu hỏi: **Điều gì nếu xảy ra sẽ làm nhận định này sai?**

- Config override true.
- Một replica/canary bật.
- Một route alias khác.
- Một principal có quyền hơn.
- Một non-HTTP consumer có input không tin cậy.
- Một version artifact khác vẫn chạy.
- Một runtime flag có thể đổi sau boot.
- Một healthcheck/status 404 đến từ reverse proxy không phải app.
- Một tool scanner không hề quét file/method cần thiết.

Thiết kế tests/monitor tương ứng thay vì chỉ tìm bằng chứng ủng hộ giả thuyết ban đầu.

## 29. Bài tập thực hành và câu hỏi phản biện

### Bài 1 — Giải nghĩa “unreachable”

Cho bốn câu: “flag off”, “method không có caller”, “HTTP 403”, “ZAP không spider tới route”. Phân loại **deployment config, static feasibility, authorization, scanner coverage**. Câu nào chứng minh code path không thể thực thi trong mọi trạng thái?

### Bài 2 — SAST High, DAST 0

Semgrep báo nối SQL string, CodeQL có source→sink path, ZAP 0 alerts trên staging. Viết kết luận ba câu **không phủ định** code hazard và **không phóng đại** runtime exploitability.

### Bài 3 — Default-off chưa là effective-off

Repo `application.properties` ghi false. Helm values ghi true cho canary. Nêu các evidence cần thu và quyết định triage trước release.

### Bài 4 — Hai Spring contexts

Viết `@SpringBootTest(properties=...)` cho feature-off/feature-on. Cần assert controller bean, known-good identity route và legacy mapping thế nào?

### Bài 5 — 401 khác 404

Anonymous request tới `/api/legacy/search` trả 401. Người phát triển nói “unreachable”. Hãy giải thích vì sao cần authenticated QA positive control.

### Bài 6 — Method mismatch

GET trả 404/405, nhưng POST handler exists trên API spec. Viết route inventory checklist và kết luận về GET-only evidence.

### Bài 7 — SQLi trong source

Chỉ ra `@RequestParam q`, propagation, SQL concatenation và `JdbcTemplate.query`. Feature guard có làm `q` safe theo SQL semantics không?

### Bài 8 — Semgrep structural vs taint

Rule `String $SQL = $A + $B` match nhiều file, kể cả constant concat. Viết một safe negative fixture và mô tả cách PPV bị ảnh hưởng nếu rule claim quá rộng.

### Bài 9 — CodeQL without path

SQLi query không báo. Tách bốn nguyên nhân: extraction, suite not executed, source/sink model, actual guard/taint blocked. Dùng evidence nào để phân biệt?

### Bài 10 — Path infeasible

Một CodeQL path qua branch condition loại trừ nhau. Trình bày lập luận có chứng cứ để đánh FP cho **path claim**; tại sao một test runtime không chạm branch chưa đủ proof?

### Bài 11 — Feature-on lab

Trên H2 bốn synthetic rows, user `an` tìm `draft` mong đợi ID 1. Khi input Boolean test làm trả IDs 1–4, điều gì đã bị vi phạm và tại sao phải có normal/no-match controls?

### Bài 12 — ZAP proxy bypass

Curl có `NO_PROXY=localhost`, History không có request. Chọn `DAST_NOT_OBSERVED`, kiểm `--noproxy ""` và network namespaces.

### Bài 13 — Component vs endpoint

`LegacySearchController` absent khi feature off nhưng `LegacySearchService` vẫn là bean. Viết danh sách alternate callers cần review trước khi kết luận sink unreachable.

### Bài 14 — Queue consumer

Một `@KafkaListener` gọi `service.find(message.owner(), message.query())`. Với controller disabled, có thể đổi High finding thành FP không? Phải kiểm ACL và source trust nào?

### Bài 15 — CVSS/context

Rule severity High và deployment currently disabled. Có thể đổi severity thành 0 chỉ vì HTTP 404 không? Đề xuất cặp **technical severity/current exposure evidence** và một priority có SLA.

### Bài 16 — Tám replicas

7 pods false, 1 pod true. Staging ZAP request chỉ tới false pod. Thiết kế deployment inventory/route checks, giải thích tại sao không phải globally unreachable.

### Bài 17 — Config change ngoài Git

Operation dashboard cho phép bật legacy feature. Thiết kế security policy **block-on-enable**, owner approval, audit event, automatic retest.

### Bài 18 — Remediation route

Chọn giữa parameter binding, code decommission, short-lived risk acceptance. Nêu evidence/CI checks và điều kiện nào cho phép từng phương án.

### Bài 19 — Một bản sửa giả

Developer bỏ SQLi alert bằng cách thêm ignore path vào `.semgrepignore`. Kết luận về fix và quality gate là gì?

### Bài 20 — Constant concatenation

Sau patch, SQL text ghép hai constant literals, owner/q là bound parameters. Một structural rule vẫn báo. Hãy quyết định FP theo **SQLi claim** hay TP theo **ban-on-concat policy**, và lý do.

### Bài 21 — Build artifact khác source

SAST scan commit A nhưng production deploy image của commit B. Có thể dựa A để khẳng định B vulnerable/safe không? Cần source-to-image provenance nào?

### Bài 22 — Audit report

Điền `HIGH-LEGACY-SQLI-007` với source SHA, image/config hashes, rule IDs, effective flag, bean state, ZAP history, alternate callers và reviewer decision. Giữ `UNKNOWN` nếu chưa có evidence.

### Bài 23 — Positive controls

Một script test feature-off 404 PASS nhưng `/api/whoami` cũng 404. Tại sao đây là test harness/target mismatch, không phải reachability proof?

### Bài 24 — Trường hợp chấp nhận rủi ro

Risk owner hoãn fix 14 ngày khi feature verified off. Viết exception: owner, approval, expiry, guard to block enablement, evidence scope và review trigger.

### Bài 25 — Comparative scans

Sau patch, Semgrep no match, CodeQL no path. Nêu tối thiểu 5 điều kiện về tool/rule/source/DB/positive fixtures để coi scan comparable.

### Bài 26 — Kiểm DAST trong phạm vi cho phép

Production route chưa có approval cho injection payload. Hãy đề xuất cách xác minh route/register/auth bằng **safe requests**, và dùng isolated feature-on lab cho test SQLi semantics.

### Bài 27 — Inconsistent SecurityFilterChains

Một security filter chain bảo vệ legacy API, chain khác match một alias route rộng hơn. Nêu cách kiểm matcher order, authorized principals và bypass assumptions không khai thác production.

### Bài 28 — Code dead vì compiler

Một branch `if (false)` chứa SQL concat, compiler loại khỏi artifact; không có alternative callers. Viết verdict tùy hai rule claims: “concat syntax trong source” và “exploitable taint path trong deployed app”.

### Bài 29 — Runtime flag vs startup condition

So `@ConditionalOnProperty` với `featureFlags.isEnabled()` kiểm mỗi request. Khi config dashboard thay giá trị mà không restart, loại nào có thể phản ánh tức thì? Nêu assumption cần kiểm.

### Bài 30 — Tóm tắt quyết định

Trong tối đa tám câu, nêu **finding claim, source evidence, reachable configurations, current deployment evidence, alternate callers, severity/priority, decision owner, retest triggers**. Không dùng câu “không phát hiện được nên chắc chắn an toàn”.

## 30. Checklist bàn giao một High finding bị cho là unreachable

### 30.1. Scanner/source evidence

- [ ] Đã lưu đúng repo, source commit SHA, branch và scan run ID.
- [ ] Có tool/engine version, rule ID, query suite và ruleset digest.
- [ ] Rule claim phân biệt structural policy với taint/dataflow exploitation path.
- [ ] Primary location, source, propagation và SQL sink đã được review.
- [ ] Required Java classes/methods được Semgrep/CodeQL parse/extract.
- [ ] Không có parser/extractor errors/timeout bị giấu.
- [ ] Nếu CodeQL path không có, ghi `NOT_OBSERVED` chứ không tự bịa flow.
- [ ] Nếu Semgrep structural match, đã kiểm potential FP với constant literals.
- [ ] Severity High được giữ nguyên nguồn gốc, không tự biến thành “exploitable now”.
- [ ] Known-vulnerable positive fixture vẫn detect sau đổi rule/model.

### 30.2. Code/path feasibility

- [ ] Đã xác định rõ meaning của “unreachable” (logic, bean, route, auth, network, scanner).
- [ ] Kiểm được `@ConditionalOnProperty`/profiles/bean registration trong relevant context.
- [ ] Phân biệt startup conditional bean với per-request runtime feature flag.
- [ ] Không suy `401`/`403` là impossible path.
- [ ] Không suy một `404` đơn độc là handler absent.
- [ ] Có authentic positive control tới known-good route như `/api/whoami`.
- [ ] Nếu khai báo impossible path, có predicates/call graph và assumptions được review.
- [ ] Đã kiểm custom source/sink wrappers, reflection và generated dispatch khi liên quan.
- [ ] Đã kiểm `LegacySearchService` có alternate callers không.
- [ ] Queue/listener/scheduled/RPC/admin paths có owner và scope.
- [ ] Test-only callsites được tách khỏi deployed-runtime calls.

### 30.3. Deployment/runtime reachability

- [ ] Source version khớp deployed image/artifact digest.
- [ ] Đã kiểm effective flag, profiles, CLI/env/config store overrides.
- [ ] Không chỉ dùng repo default configuration.
- [ ] Đã inventory all serving replicas/regions/canaries trong declared scope.
- [ ] Nếu có mixed states, không ghi “globally disabled”.
- [ ] Đã xác minh authorized identity/role/tenant đối với route.
- [ ] Đã xác minh HTTP method/path và ingress/rewrite mapping.
- [ ] Đã phân biệt route not mapped và route not visited by ZAP.
- [ ] ZAP HTTP History/request list có evidence từ đúng build/run.
- [ ] Không dùng ZAP passive zero alert làm false-positive proof.
- [ ] Nếu không kiểm được some deployments, ghi `REACHABILITY_PARTIAL`/`INCONCLUSIVE`.
- [ ] Không gửi SQLi payload ngoài isolated/scope-approved lab.
- [ ] Runtime evidence có timestamp/config hash và limitations.

### 30.4. Triage, severity, remediation và governance

- [ ] Logical finding được tạo, Semgrep/CodeQL/ZAP observations được liên kết.
- [ ] TP/FP kết luận **theo rule claim**, không theo cảm tính về priority.
- [ ] Không đổi vulnerable code-level finding thành FP chỉ vì current flag off.
- [ ] Technical severity và current exposure/priority được ghi tách.
- [ ] Nếu hạ priority có evidence và risk owner duyệt.
- [ ] Có expiry và event trigger để reopen khi flag/routing/artifact đổi.
- [ ] Feature enablement được block khi còn unresolved High issue theo policy.
- [ ] Patch dùng prepared statement/bound values, không blacklist.
- [ ] Nếu decommission, build artifact và all callers đã được verify removed.
- [ ] Normal service behavior/owner invariants được test sau patch.
- [ ] Feature-off/feature-on context tests có positive controls.
- [ ] Comparable Semgrep/CodeQL scans dùng correct revisions/rulepack/modes.
- [ ] Targeted ZAP/API retest dùng correct synthetic test identities và target build.
- [ ] Không reuse stale CodeQL database/ZAP History làm after evidence.
- [ ] Accepted risks có approval, expiry, compensating control và owner.
- [ ] Reviewer và reason code cho mọi suppression/FP/closure rõ ràng.
- [ ] Evidence redacted và hạn chế ACL/TTL.
- [ ] Mandatory CI jobs không bị bỏ qua thành PASS.
- [ ] Không tuyên bố `FIX_VERIFIED` nếu chưa kiểm source, runtime và coverage phù hợp.

## 31. Tổng kết: “không tới được” phải có phạm vi và bằng chứng

Phát hiện mức nghiêm trọng cao trên một đường được cho là không thể tiếp cận là tình huống điển hình khi **phân tích tĩnh** và **kiểm thử động** nhìn vào các lớp khác nhau của một hệ thống.

```text
SAST: is there a code weakness / modeled source-to-sink path?
   ↓
PATH FEASIBILITY: could this path execute under any valid condition?
   ↓
BEAN/ROUTE REGISTRATION: is the HTTP handler present in this context?
   ↓
DEPLOYMENT: which version/config/replicas actually serve traffic?
   ↓
ACCESS: who can reach it via auth/network/alternate entrypoints?
   ↓
DAST: what behavior is observed in approved tests and scope?
   ↓
DECISION: FP for claim / valid but currently disabled /
          reachable High risk / inconclusive
   ↓
ACTION: fix, decommission or governed time-limited exception
   ↓
VERIFICATION: comparable source scans and controlled runtime retest
```

Với case Spring Boot trong bài, `@ConditionalOnProperty` có thể làm **controller không được đăng ký khi flag false ở startup context đã kiểm**. Điều đó **không tự làm raw SQL concatenation thành an toàn** và **không ngăn** alternate callers tới service. Semgrep có thể tìm pattern, CodeQL có thể mô hình hóa taint path; ZAP không thấy endpoint khi disabled hoặc chưa được spider **không bác bỏ** source weakness. Những tools ấy cung cấp **các mảnh bằng chứng khác nhau**.

Một quyết định trưởng thành có thể là: **“Finding code-level là hợp lệ; HTTP route hiện bị tắt trong các deployments đã xác minh; xử lý SQLi trước khi bật flag; risk exception có owner và expiry; tự động block-on-enable.”** Một quyết định khác, nếu source/query thực parameterize và rule match sai claim, có thể là **“False positive có minh chứng, đề xuất tinh chỉnh rule và thêm safe negative fixture.”** Cả hai đều hợp lệ **khi có bằng chứng đúng điều được khẳng định**, không phải dựa vào một HTTP 404 hoặc màu của dashboard.

**Nguyên tắc cuối cùng:** *Severity cho biết cần chú ý điều gì; reachability evidence cho biết đang có đường nào; exploitability/impact cho biết rủi ro khi đường hoạt động; governance và remediation quyết định làm gì.* Nếu một lớp chưa biết, ghi **`INCONCLUSIVE`** thay vì “không phát hiện được nên an toàn”. Đây chính là cách kết hợp **Semgrep, CodeQL, OWASP ZAP và CI/CD** để xử lý High findings trung thực và có thể kiểm toán.

## Tài liệu tham khảo

- [OWASP Application Security Verification Standard (ASVS)](https://owasp.org/www-project-application-security-verification-standard/) — định nghĩa các security controls và điều kiện xác minh theo ứng dụng.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — kiểm HTTP behavior, authentication, authorization, injection và evidence.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — prepared statements và parameter binding, không dựa vào blacklist.
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — object/function/field-level authorization khi đánh giá exposure của API.
- [MITRE CWE-89](https://cwe.mitre.org/data/definitions/89.html) — SQL injection weakness và các nguyên nhân thường gặp.
- [Spring Boot Conditional Annotations](https://docs.spring.io/spring-boot/reference/features/developing-auto-configuration.html) — conditional configuration và hành vi bean registration.
- [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — property sources, profile và effective configuration.
- [Spring Framework Web MVC](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller.html) — controller/request mapping semantics.
- [Spring Security Reference](https://docs.spring.io/spring-security/reference/) — security filter chain, authentication, method/route policies.
- [Spring Boot Testing](https://docs.spring.io/spring-boot/reference/testing/) — integration tests, contexts và properties overrides.
- [Spring Framework JDBC](https://docs.spring.io/spring-framework/reference/data-access/jdbc/core.html) — JdbcTemplate/parameter binding behavior.
- [Semgrep Documentation](https://semgrep.dev/docs/) — SAST rule authoring, taint analysis, CI modes và result interpretation.
- [Semgrep Rule Syntax](https://semgrep.dev/docs/writing-rules/rule-syntax) — structural pattern matching và metavariables.
- [CodeQL Documentation](https://codeql.github.com/docs/) — code database, analysis, source-to-sink paths.
- [CodeQL Data Flow Analysis](https://codeql.github.com/docs/writing-codeql-queries/about-data-flow-analysis/) — local/global dataflow, taint, barriers và library models.
- [CodeQL CLI Manual](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual) — database creation, query suites, SARIF và actual scanner capabilities.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — local proxy, Context, HTTP History, active/passive rules và authentication.
- [ZAP Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/) — reproducible scan jobs và reports trong CI.
- [FIRST CVSS](https://www.first.org/cvss/) — phân loại technical severity và điều kiện tác động/exposure, kiểm phiên bản scoring.
- [OASIS SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — định dạng findings, codeFlows và locations.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/projects/ssdf) — nhận diện, quản trị, khắc phục và xác minh lỗ hổng trong SDLC.


