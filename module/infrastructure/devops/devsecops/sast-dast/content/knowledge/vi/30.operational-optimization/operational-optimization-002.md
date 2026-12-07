# Tối ưu thời gian SAST bằng phạm vi, cache và phân tích tăng dần phù hợp

Một repository Java/Spring Boot kết hợp TypeScript có pipeline SAST mất 23 phút cho mỗi pull request (PR). Nhóm DevSecOps muốn giảm xuống còn 7 phút để không làm chậm vòng review. Phương án đầu tiên là quét chỉ những dòng thay đổi, bỏ hết generated files, bật cache và coi `0 findings` là PASS. Sau vài tuần, một wrapper HTTP mới gọi tới hàm SQL cũ ở file không đổi; scanner không theo đường liên tệp, pipeline lại xanh. Đội đã tối ưu thời gian **bằng cách vô tình thu hẹp khả năng quan sát**, không phải bằng cách giảm chi phí tính toán hợp lý.

**Mục tiêu đúng:** giảm latency, tài nguyên và chi phí của SAST trong CI/CD **trong khi vẫn giữ những kiểm soát bắt buộc theo loại thay đổi, ngôn ngữ, đường dữ liệu và thời điểm release**. Có thể chạy scan nhanh khi review PR, nhưng phải có chính sách kích hoạt full scan, giữ các positive controls chứng minh rule hoạt động, theo dõi coverage gap và không để cache/branch baseline làm kết quả cũ giả dạng kết quả mới.

Bài thuộc chương **Tối ưu vận hành** trong module **DEVSECOPS_SAST_DAST**. Nội dung kết nối SAST (phân tích tĩnh bằng **Semgrep, CodeQL**, có thể bổ trợ **SonarQube**) với DAST (**OWASP ZAP** trên ứng dụng chạy), hướng dẫn đọc/xác minh cảnh báo, false positives, và lựa chọn thiết kế CI/CD để tối ưu **thời gian SAST bằng phạm vi, cache và phân tích tăng dần phù hợp**.

> **Giới hạn áp dụng:** Các ví dụ số liệu, tên service, commit, metrics, workflow và benchmark là **giả lập** để luyện quyết định, không phải phép đo đã chạy. CLI/version, edition/license, language support, flags, cache semantics và chế độ incremental/diff-aware thay đổi theo công cụ. Đừng suy mọi scanner đều hỗ trợ incremental engine chỉ từ việc có PR mode hoặc cache. Phải đối chiếu tài liệu và kiểm bằng fixture của **phiên bản thực tế** trước khi dùng gate trên mã quan trọng. Không gửi mã nguồn, trace, access token hoặc artifact nhạy cảm vào cache/dịch vụ chưa được phê duyệt.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **scan latency**, **runner-time cost**, **throughput**, **coverage completeness** và **detection quality**.
2. Đo time breakdown của SAST: checkout → dependencies/build/extract → parse → query/rules → report/upload → server processing.
3. Phân biệt **input-scope optimization**, **ruleset selection**, **changed-file scan**, **diff-aware finding policy**, **engine incremental analysis** và **result baseline**.
4. Tạo chính sách **fast PR**, **full main/release**, **scheduled deep scan** mà không tự biến PR scan thành lời chứng nhận toàn repository an toàn.
5. Ưu tiên files/risk paths theo **assets, entrypoints, sinks, frameworks, language và change impact**, không chỉ phần trăm dòng.
6. Hiểu cache nào tương đối an toàn (dependencies/tools/QL packs), cache nào cần quản lý chặt (scanner artifacts/databases), và cache nào **không được tái sử dụng làm bằng chứng bảo mật**.
7. Thiết kế cache keys có code/tool/rules/build/environment provenance, quy tắc invalidation và trust boundaries giữa PR/untrusted branch.
8. Biết giới hạn tối ưu của **Semgrep**, **CodeQL** và **SonarQube**, tránh tuyên bố khả năng incremental chưa được xác minh.
9. Phát hiện tình huống **rule/file bị bỏ qua, query thiếu model, baseline sai, cache stale, server job chưa xong**.
10. Chạy benchmark trước/sau với cùng corpus, labels và rủi ro; phân biệt speedup thật với giảm độ bao phủ.
11. Thiết kế CI policy với các trạng thái `PASS_WITH_DECLARED_SCOPE`, `FAIL_SECURITY`, `INCONCLUSIVE_COVERAGE` và `SCAN_FAILED`.
12. Kết hợp SAST nhanh với **CodeQL deep analysis, Semgrep rules**, SonarQube findings và **ZAP/API tests** khi thay đổi ranh giới runtime.
13. Lập SLO, metrics, drift alerts, runbook và quy trình xử lý regressions trong vận hành.

## 2. Tam giác tối ưu: thời gian, độ bao phủ và độ tin cậy

Ba đại lượng phải được đánh giá riêng:

| Đại lượng | Định nghĩa | Chỉ số minh họa | Rủi ro nếu tối ưu sai |
|---|---|---|---|
| **Latency** | Thời gian từ commit tới feedback dùng được | PR SAST p95 9 phút | Quét quá lâu, người dùng bỏ qua gate |
| **Compute cost** | CPU/RAM/storage/runner-minute cho mỗi lần | 80 runner-min/day | Chi phí/quota tăng |
| **Security coverage** | Source, rule, language, risk path và mode thực được kiểm | 100% critical files; 12/12 required path tests | Bỏ thiếu path nguy hiểm |
| **Detection quality** | TP/FP/FN trên fixtures và findings thực | Unsafe control detected; safe control not alerted | Fast scan xanh giả |
| **Result freshness** | Khoảng cách code/ruleset của report với commit cần đánh giá | Same SHA + pinned rules | Đọc report cũ |
| **Operational reliability** | Tỉ lệ job thành công và report parse được | 99% runs complete | Scanner lỗi nhưng CI PASS |

**Không tối ưu latency bằng cách giấu coverage/failure metrics.** Một pipeline từ 20 phút xuống 3 phút chỉ vì quét 5% source chưa phải thành công; đó có thể là đổi hợp đồng kiểm thử.

### 2.1. Năm câu hỏi ở mỗi kết quả PR

- **What was scanned?** Source roots, files, languages, generated/test code policy.
- **Which checks ran?** Rule IDs, packs, query suites, engine/features, parser errors.
- **What changed?** Base commit, head commit, changed files, dependencies và affected paths.
- **What was reused?** Tool/dependency caches hay database/report từ commit trước?
- **What remains unverified?** Cross-file flows, old findings, runtime authorization/DAST tests, model gaps.

Một kết luận đúng có dạng:

> “PR SAST fast profile PASS trên commit `abc1234`; áp dụng security ruleset `sast-v4` cho Java/TS source theo scope đã công bố. Không có new blocking findings trong phạm vi được kiểm; required source/fixtures PASS. Full-repository CodeQL + Semgrep scan của branch chính là một gate/scheduled job khác, không được giả định đã chạy trong PR.”

## 3. Phân biệt các kiểu “incremental” trước khi cấu hình

Từ **incremental scan** được dùng theo nhiều nghĩa; nếu không tách sẽ gây hiểu lầm.

| Kiểu | Thao tác thực chất | Điều không được suy |
|---|---|---|
| **Changed-files-only input** | Chỉ đưa tệp đổi vào scanner | Không chứng minh path liên tệp an toàn |
| **Changed-lines/new-code filtering** | Analyzer có thể quét rộng nhưng UI/gate chỉ hiển thị findings trên code mới | Không có nghĩa engine chỉ đọc diff |
| **Diff-aware CI behavior** | Tool/platform so base và head, phân biệt new/existing findings | Không đồng nghĩa engine incremental computation |
| **Incremental engine** | Analyzer tái sử dụng trạng thái tính toán hợp lệ giữa revisions nếu công cụ hỗ trợ | Không mặc định có ở mọi edition/language |
| **Result baseline** | Dùng findings của lần trước để xác định mới/cũ | Không thay scan source mới |
| **Content cache** | Tái dùng kết quả intermediate cho nội dung không đổi theo hợp đồng | Không mặc định reusable cross-branch/cross-rules |
| **Dependency/tool cache** | Tái dùng binary/libraries/plugins | Không phải result cache/security verdict |

### 3.1. “Quét file thay đổi” là lựa chọn *giảm input*, không tự là phân tích tăng dần

Ví dụ `OrderController.java` vừa thêm:

```java
// OrderController.java - changed in PR
@GetMapping("/search")
List<Order> search(@RequestParam String q) {
    return orderService.find(q);
}
```

Trong khi `OrderService.java` (không thay) đang có:

```java
// OrderService.java - unchanged, deliberately unsafe lab fixture
List<Order> find(String q) {
    String sql = "SELECT * FROM orders WHERE name = '" + q + "'";
    return jdbc.query(sql, rowMapper);
}
```

Nếu chỉ scan `OrderController.java`, tool không nhìn thấy JDBC sink ở file khác. **PR đã tạo một đường HTTP→SQL mới** dù một nửa đường không đổi. Một số phân tích liên file có thể cần cả source tree/database để tính path. Vì vậy **changed files** phù hợp cho một số rule local độc lập, nhưng không thể mặc định làm input cho mọi taint/security rule.

### 3.2. “Chỉ báo findings mới” khác “chỉ quét file mới”

Một workflow PR có thể quét nhiều file để tìm source→sink, rồi chọn **những findings được đưa vào bởi thay đổi** để gate. Điều này vừa giữ ngữ cảnh vừa giảm noise trên legacy findings. Nhưng:

- New-code definition/baseline phải hợp lệ.
- Lỗ hổng lịch sử vẫn tồn tại và cần owner/SLA.
- Finding bị suppress/excluded không phải fixed.
- Thay rule/engine có thể tạo “newly detected” mà không có code change.
- Cross-file models có thể thay đổi khi dependency hoặc environment đổi.

Đừng lấy danh sách 2 new alerts để nói overall có đúng 2 vulnerabilities.

## 4. Đo đường đi của thời gian, không tối ưu theo cảm giác

Giả sử một CodeQL Java CI job mất 21 phút:

```text
Checkout/source restore      0.7 min
Dependency resolution        2.1 min
Build and CodeQL extraction  9.5 min
Query pack resolution        1.0 min
Query evaluation             5.6 min
SARIF generation/upload      1.3 min
Server processing             0.8 min
TOTAL                        21.0 min
```

Các số trên là **ví dụ**; thời gian tổng hợp thực có thể có overlap. Nếu build/extraction chiếm gần nửa job, chỉ tối ưu query selection không thể làm tổng latency giảm tương ứng.

### 4.1. Phân rã có công thức

```text
T_total =
  T_queue + T_checkout + T_setup
  + T_build_or_extract + T_parse
  + T_rule_or_query + T_report
  + T_server_wait + T_gate + T_cleanup

CPU_cost ≈ Σ(CPU_seconds of actual jobs)
Runner_cost ≈ Σ(billed runner minutes by runner class)
```

**Thời gian thực** có thể có song song, chồng lấp, cache warm-up và network waits. Không cộng mọi job duration trong matrix thành PR critical-path latency khi jobs chạy song song.

### 4.2. Những metrics tối thiểu

- `scan_wall_seconds` theo tool, branch mode, language, repository.
- `queue_seconds`, `setup_seconds`, `build_extract_seconds`, `query_seconds`, `report_seconds`.
- `worker_cpu_seconds`, peak RAM, disk I/O, download bytes.
- `cache_hit_rate` theo cache type/key, miss reasons.
- `scanned_required_files`, `critical_skipped_files`, `parse_errors`, `enabled_required_rules`.
- `required_positive_controls_detected`, `false_positive_rate_on_fixtures`.
- `result_revision_matches_target`, `report_complete`.
- `PR SAST p50/p95` và `main/full scan p95`, trong từng nhóm repo tương đương.
- `inconclusive_runs_rate`, `false_green_regressions` và số exceptions hết hạn.

Một biểu đồ **thời gian giảm** mà không có biểu đồ **coverage và detection regression** không đủ đánh giá.

### 4.3. Baseline có so sánh được không?

Trước/sau cần tương đương về:

| Biến | Vì sao kiểm |
|---|---|
| Commit/corpus | Một PR 5 dòng khác refactor 20.000 dòng |
| Files/line count và languages | Scanner performance khác Java, TS, Python |
| Rules/query packs | Taint sâu đắt hơn pattern local |
| Engine/edition/version | Features và performance đổi |
| Build configuration | Maven incremental/build cache khác clean build |
| Runner CPU/RAM/disk | Thay máy mạnh hơn không phải tối ưu thuật toán |
| Network/cache state | Cold vs warm có chênh lệch lớn |
| Scanner scope và exclusions | Nếu bỏ security files, time giảm giả |
| Target/identity (DAST nếu có) | Không dùng ZAP coverage làm metric của SAST |

Chạy nhiều samples và báo p50/p95, không quảng bá một run nhanh nhất.

## 5. Chi phí SAST gồm những phần không thể bỏ bằng một cờ cache

### 5.1. Semgrep: discovery, parsing, pattern/taint, output

Đối với workflow Semgrep thông thường, chi phí chịu tác động từ:

- Số file thực được include, ngôn ngữ/parser, file size và minified/generated content.
- Số rules được kích hoạt và độ phức tạp `pattern-either`/`pattern-inside`/taint.
- Mode/engine và khả năng dataflow/interfile theo edition/language.
- File ignore paths, binary/dependency exclusions, timeouts.
- Report format và duplicate finding processing.
- CI/container startup, registry/download, rule fetching.

**Không suy mỗi rule tốn chi phí tương đương**. Một rule local structural đơn giản có thể khác đáng kể một rule phân tích toàn chương trình, nhưng benchmark phải dựa trên chính version thực.

### 5.2. CodeQL: extraction + database + queries

Với CodeQL, các bước tốn chi phí thường là:

- Build Java/C#/C++ và **extraction** theo source/dependencies.
- Tạo CodeQL database, disk I/O và database statistics.
- QL pack resolution/compilation, query evaluation, path generation.
- Dataflow/global taint graph và custom models.
- SARIF output, upload và code-scanning processing.

**Cache compilation/build** có thể giảm setup, nhưng **không tự cho phép tái dùng database từ commit khác** làm báo cáo cho code mới.

### 5.3. SonarQube: analyzer + server lifecycle

SonarQube scan có thể gồm:

- SCM/branch analysis context, source discovery, language plugins.
- Java bytecode/classpath/build artifacts cần cho semantic rules.
- Scanner-side processing, rule evaluation, uploads.
- Server Compute Engine xử lý report và Quality Gate.
- New Code Definition/baseline cho issue classification.

**PR mode hoặc New Code Quality Gate không nhất thiết đồng nghĩa scanner chỉ phân tích changed lines**. Phải kiểm công cụ/phiên bản và analysis scope thực.

### 5.4. Tối ưu hệ thống ngoài scanner

- Docker image pull/cold-start.
- Maven/Gradle/npm install và private artifact registry.
- Test/build pipeline tạo artifacts scanner phụ thuộc.
- Network egress, vulnerability rule pack fetch và TLS proxy.
- Hosted runner queue/CPU contention.
- SARIF payload lớn và server backlog.

Nếu tool chỉ chạy 4 phút mà runner chờ 10 phút tải dependencies, tối ưu `--threads` chưa phải ưu tiên đầu.

## 6. Thiết kế scope theo tài sản và đường rủi ro

Bắt đầu từ **inventory** thay vì chọn `src/**` hoặc `changed/**` tùy tiện.

### 6.1. Những nhóm source cần biết

| Nhóm | Giá trị kiểm SAST | Chính sách tham khảo |
|---|---|---|
| HTTP/API controllers, GraphQL resolvers | Untrusted entrypoints/auth checks | **Bắt buộc** ở relevant scan |
| Services/repositories/DB query builders | Sources/sinks, business logic | **Bắt buộc** với dataflow risks |
| Security filters/authorization policies | Authentication, tenant/owner checks | **Bắt buộc** |
| Browser/SPA JS/TS | DOM sinks, client-side input | **Bắt buộc** cho frontend risks |
| CI/IaC/app config | Security settings/secret handling | Quét đúng artifact và rules |
| Shared libraries | Custom sanitizers, wrappers, API contracts | Deep scan theo dependency graph |
| Generated code | Runtime behavior có thể nằm ở đây | Quyết định theo provenance/criticality |
| Third-party vendored code | Dependency risks/SCA vs SAST noise | SCA/SBOM và exception có lý do |
| Tests/fixtures | Có thể chứa unsafe examples/credentials giả | Phân loại test scope và expected alerts |
| Docs/assets/minified bundles | Ít semantic source hoặc rất tốn chi phí | Loại nếu có review, không bỏ nhầm runtime critical JS |
| Build scripts | Có thể chạy với CI privileges | SAST/policy/source review khi phù hợp |

### 6.2. Risk-path inventory thay file count

Ví dụ một API có đường:

```mermaid
flowchart LR
    A["HTTP controller"] --> B["Input validation"]
    B --> C["Service helper"]
    C --> D["Repository JDBC"]
    D --> E["Database"]
    A --> F["AuthZ/tenant policy"]
    G["YAML/config"] --> A
```

Nếu PR sửa `A` hoặc `B`, việc chỉ scan file sửa mà bỏ `C/D/F` có thể làm thiếu bối cảnh. Một chiến lược tối ưu tốt có thể:

1. Chạy local structural rules trên changed files để trả feedback nhanh.
2. Chạy taint/security analysis trên đủ dependency/call-path context (hoặc full source khi engine cần).
3. Gate new findings theo baseline đúng.
4. Đặt full scan định kỳ và lúc release hoặc sau thay đổi security-critical.
5. Báo rõ những risk paths chưa được chứng minh.

### 6.3. Bốn loại phạm vi

- **Input scope:** Tệp/module đưa vào engine.
- **Rule scope:** Ngôn ngữ, CWE/rule IDs, enabled packs.
- **Result scope:** Findings được hiển thị/gated (new vs existing).
- **Evidence scope:** Coverage/assertions, fixture/risk paths và scan provenance.

Một pipeline có input scope rộng nhưng result scope chỉ new code; điều đó **khác** một pipeline chỉ đưa vào 3 changed files. Không ghi chung chúng dưới một flag `incremental: true`.

## 7. Lập policy theo mức rủi ro thay đổi

Một PR sửa một typo trong docs có thể không cần cùng mức SAST deep analysis tức thì với PR sửa authentication filter. Tuy nhiên policy phải tránh để developer tự gắn nhãn “docs only” khi thay đổi thực tế chạm code.

| Nhóm thay đổi được kiểm từ Git diff | Fast PR checks | Deep/required checks |
|---|---|---|
| Documentation-only, non-executable | Policy/secret scans nếu cần | Có thể defer deep SAST nếu baseline full scan hiện hành |
| Unit tests only | Rules/credential policy cho tests | Tùy có executable test harness hoặc build scripts |
| Pure frontend UI markup | JS/TS structural + DOM sink rules | Deep/DAST khi raw HTML/route/auth thay |
| Java business logic | Semgrep fast + repo-required checks | CodeQL/global taint nếu risk path relevant |
| Controllers, auth/authz, tenant logic | Security rules và positive controls | Full/deep SAST + API authZ tests |
| SQL/ORM/command/filesystem/HTTP client wrappers | Sink pattern review | Deep dataflow + integration tests |
| Dependency/lockfile/build toolchain | Manifest policies/SCA và cache invalidate | Full/deep where library semantic changes |
| Rule pack, analyzer version hoặc ignore policies | Rule tests & policy diff | Full comparable scan, no silent exclusions |
| Shared library/API contract | Fast structural relevant modules | Reverse-dependency impact scan |
| CI/security workflow files | Protected pipeline policy review | Revalidate all required gates |
| Release candidate / public exposure change | Same fast checks | Full source+DAST under approved scope |

**Đừng dùng suffix `.md` để miễn mọi kiểm**: một Markdown file có thể nhúng executable examples, template code hoặc policy config; inspect actual diff và repo conventions.

### 7.1. Unknown classification không được mặc định “low risk”

Nếu script xác định affected modules lỗi hoặc Git base không tồn tại, trả **FULL_REQUIRED** hoặc `INCONCLUSIVE_CHANGE_SCOPE` theo policy, không tự chạy docs-only fast path.

### 7.2. Khi diff chạm nguồn bảo mật gián tiếp

Thay đổi `pom.xml`/`package-lock.json` có thể đổi framework parsing, sanitizer behavior, dependency versions hoặc runtime execution. Thay `application.yml` có thể bật path previously unreachable. Những thay đổi này phải kích hoạt kiểm phù hợp dù không có file `.java`/`.ts` nào đổi.

## 8. Semgrep: giảm chi phí nhờ rule và phạm vi phù hợp

Semgrep có thể quét bằng **structural search** và **taint rules**; chi phí, parser và interfile capability phụ thuộc ngôn ngữ/engine/edition/phiên bản. Không có một cờ chung biến tất cả rules thành incremental đúng nghĩa.

### 8.1. Dùng ruleset được pin, có positive controls

```text
security/
  semgrep-rules/
    java/sql-sinks.yml
    java/spring-security.yml
    ts/dom-sinks.yml
  rule-tests/
    java-direct/
    java-cross-file/
    ts-dom-safe-unsafe/
```

Đây là cấu trúc minh họa, không phải file đã tạo. Giữ manifest của rule IDs, language applicability, severity và **expected unsafe/safe fixtures**. Nâng rule pack phải chạy regression tests trước khi cho gate PASS.

### 8.2. Ví dụ chạy Semgrep với source roots

```bash
# Approved pinned Semgrep CLI, checkout correct commit.
semgrep scan \
  --config security/semgrep-rules \
  --json \
  --output artifacts/semgrep-pr.json \
  src/main/java web/src
```

Lệnh chỉ định **input scope**; không tự cam kết mọi luồng dataflow được theo. Kiểm Semgrep version, effective rules, engine/mode, skipped paths, parse errors và JSON report trước khi triage.

### 8.3. Rule lựa chọn theo rủi ro

| Loại kiểm | Fast PR | Deep/full |
|---|---|---|
| Structural unsafe API/secret patterns | Có thể chạy nhanh, cùng source roots phù hợp | Tiếp tục |
| Local taint theo source/sink cụ thể | Khi rule đã test và latency cho phép | Tiếp tục |
| Cross-file flow/complex framework models | Chỉ nếu engine/mode hỗ trợ và đã verify | Chạy khi required risk paths phụ thuộc |
| Experimental/noisy rules | Có thể async, không chặn cho đến khi hiệu chuẩn | Scheduled review với owner |
| Security-critical rule families | **Không được tự bỏ** chỉ để đạt SLO | Bắt buộc theo policy |

Giảm *false positive triage time* bằng source/sink models, declaring types và positive/negative fixtures. Đừng giảm bằng cách disable SQLi/XSS checks bừa bãi.

### 8.4. Changed-files-only không phù hợp mọi taint rule

Nếu chỉ quét `OrderController.java` vừa sửa, có thể không thấy SQL sink ở `OrderRepository.java` không đổi. Với local structural rules, changed-only có thể là feedback bổ sung, nhưng full-context taint cần đúng source scope/engine. Nếu sử dụng Semgrep platform diff-aware, xác minh **files scanned, findings filtered, baseline SHA và rule coverage**; không mặc định `semgrep ci` luôn chỉ đọc diff hay tự có interfile flow.

### 8.5. Tệp lớn và generated code

Minified JS bundle, generated clients, vendored libraries có thể tốn parse time/noise. Trước khi ignore, xác định:

- Source generator/source of truth có được quét?
- Generated code có security-critical logic thực thi không?
- Vendored dependency có SCA/SBOM/risk owner không?
- Ngoại lệ có approval, expiry và scan khác bù đắp không?
- Ignore pattern có loại nhầm `src/security/**`, các entrypoints hoặc wrappers không?

Không coi việc excluded files làm alerts giảm là remediation.

## 9. CodeQL: tối ưu extraction, query suites và tài nguyên

CodeQL phân tích **database** sinh từ source/extractor/build. Với Java/Kotlin, chi phí có thể nằm ở Maven/Gradle build/extraction, tạo DB hoặc global taint queries.

### 9.1. CodeQL DB phải khớp revision

```text
DB_A extracted from commit A, query pack P1.

Correct:
  run compatible query suites on DB_A to assess commit A;
  reuse same DB_A within a trusted single-revision analysis.

Wrong:
  use DB_A as SAST result for commit B without
  supported re-extraction/incremental update for B.
```

**Không tự cache CodeQL database cũ rồi dán nhãn mới.** Nếu phiên bản/language thực có supported incremental analysis, test được provenance và detection trên fixture thay đổi mới rồi mới triển khai.

### 9.2. Giảm thời gian extraction

- Cache **dependency downloads** Maven/Gradle theo dependency lock/toolchain.
- Sử dụng approved prebuilt image/tool binaries và local registry cache.
- Chọn build mode `manual`, `autobuild` hoặc `none` nếu CodeQL language/version hỗ trợ và phù hợp yêu cầu.
- Không loại modules chứa controller/repository chỉ để build nhanh.
- Review generated source, annotation processor, Lombok/MapStruct, Kotlin source sets.
- Khi tách tests khỏi build, xác minh DB vẫn có code cần phân tích.
- Dùng smoke QL queries kiểm API types/methods/source roots hiện diện.
- Pin QL packs, mô hình thư viện và đúng toolchain.

### 9.3. Lệnh CodeQL minh họa

```bash
# Lab; check CLI syntax and license before production use.
codeql version
codeql database create ./artifacts/codeql-db-java \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -DskipTests package"

codeql database analyze ./artifacts/codeql-db-java \
  ./security/queries/java \
  --format=sarif-latest \
  --output=./artifacts/codeql-java.sarif
```

`./security/queries/java` phải trỏ đúng query/suite/pack hợp lệ theo CLI. `-DskipTests` không được dùng nếu test/generated source là một phần coverage yêu cầu. Không có CodeQL DB hay SARIF thật được sinh bởi bài học này.

### 9.4. Các chi phí thuộc query evaluation

- Dataflow/global taint qua nhiều files/methods tốn hơn một số local queries.
- Query pack/rule sets mới làm kết quả khác, phải benchmark apples-to-apples.
- Library models/sanitizers sai có thể làm engine bỏ paths dù scan nhanh.
- Tài nguyên `--threads`/`--ram` cần chỉnh theo RAM/IO/CPU và CLI help.
- Dừng query vì timeout/OOM ⇒ `INCONCLUSIVE`, không phải “0 alerts”.
- BQRS/SARIF phải gắn đúng commit/query pack để tránh cache stale.

```bash
# Optional tuning example; verify with pinned CLI help.
codeql database analyze ./artifacts/codeql-db-java \
  ./security/queries/java \
  --threads=2 \
  --ram=4096 \
  --format=sarif-latest \
  --output=./artifacts/codeql-java.sarif
```

Tăng `threads` không đảm bảo nhanh tuyến tính; RAM pressure/GC/disk contention có thể khiến job chậm. Đo p50/p95 và peak RAM.

### 9.5. Query suite phân tầng có owner

Một fast suite có thể chứa high-confidence checks; một deep suite chứa các custom taint/complex codepath queries. Nếu một query family bắt buộc cho security policy nhưng bị rút khỏi fast job, **deep job phải là gate thực** trước merge/release theo policy, không chỉ lên lịch tùy chọn rồi coi đã kiểm.

Khi đổi `qlpack.yml`, source/sink/barrier models hoặc threat kinds, phải chạy `codeql test run`, verify positive/negative fixtures và full/affected reanalysis. Một barrier model mới có thể làm findings biến mất vì false negative, không phải vì code an toàn.

## 10. SonarQube: Quality Gate và New Code không tự là incremental engine

SonarQube dùng **Quality Profile** cho active rules, **Quality Gate** cho điều kiện PASS/FAIL, **New Code Definition** để phân biệt code mới/cũ và **Analysis Scope** để chọn files scanner đọc. Phải ghi tách bốn lớp.

### 10.1. PR xanh không đồng nghĩa whole repo sạch

```text
PR Quality Gate = PASSED on New Code

Does not imply:
  no overall legacy vulnerabilities
  every source file analyzed
  every security rule enabled
  scanner only analyzed changed lines
```

### 10.2. SonarScanner cache đúng mục đích

Scanner có thể cache analyzers/plugins để giảm tải download. Nhưng:

- Cache plugin không phải kết quả phân tích issue.
- Không reuse `report-task.txt` hoặc Quality Gate verdict cũ làm kết quả run mới.
- Server Compute Engine phải xử lý report đúng project/commit/PR.
- Quality Profile/analysis exclusions có thể đổi trên server ngoài Git.
- Scan cache cần version/server/trust boundary phù hợp.

### 10.3. Quality Gate wait có điều kiện

```properties
sonar.qualitygate.wait=true
sonar.qualitygate.timeout=300
```

Một số scanner workflows hỗ trợ chờ server tính Quality Gate. Bỏ wait có thể chỉ **chuyển latency ra sau và cho merge trước verdict**, không phải cải thiện security throughput. Nếu processing timeout, trả `INCONCLUSIVE`/`SCAN_FAILED` theo evidence. Check actual version/CI plugin options.

### 10.4. Rules/ignore changes luôn là security policy change

Nếu `sonar.exclusions` hoặc Quality Profile deactivate rule, alert count giảm có thể do **coverage mất**. Trigger audit và comparable/full scan sau thay đổi policy; không dùng disable rule như cách fix.

## 11. Thiết kế ba tầng quét: phản hồi nhanh nhưng không bỏ sâu

Một pipeline có thể giảm **PR latency** bằng cách song song hóa và phân tầng trách nhiệm, không cần loại vĩnh viễn những security controls đắt.

| Tầng | Mục tiêu | Trigger | Bằng chứng bắt buộc |
|---|---|---|---|
| **Fast PR** | Feedback nhanh về high-confidence regressions | Mọi PR liên quan code; docs-only theo policy | Correct commit, required rules/parse/files, positive controls |
| **Full main** | Kiểm source/rules mới nhất và legacy risks | Merge main, scheduled, tool/rule upgrade | Full coverage and logical findings inventory |
| **Release/deep** | Chốt risk paths và artifact sắp deploy | Release, high-risk code changes | Full source or risk-equivalent deep analysis + DAST/API tests |
| **Emergency exception** | Phát hành cấp bách có quản trị | Risk owner phê duyệt | SLA, controls, expiry, deferred gate requirement |

**Một full scan sau merge không thay một blocking pre-merge scan nếu tổ chức yêu cầu ngăn lỗi trước merge.** Nơi đặt gate phải được quyết định rõ bởi risk policy.

### 11.1. Song song hóa critical path

```mermaid
flowchart TD
    A["PR commit"] --> B["Trusted change classifier"]
    B --> C["Semgrep fast"]
    B --> D["Dependency/secret checks"]
    B --> E["CodeQL required checks"]
    B --> F["JS/TS security rules"]
    C --> G["Coverage/evidence aggregator"]
    D --> G
    E --> G
    F --> G
    G --> H{"All mandatory checks complete?"}
    H -->|"Yes"| I["Merge/release verdict"]
    H -->|"No"| J["FAIL / INCONCLUSIVE"]
```

Khi 4 jobs chạy song song, **PR wall time** xấp xỉ critical path chậm nhất + orchestration, còn **runner-minutes** là tổng các jobs và có thể tăng. Đo cả hai để tránh giảm latency bằng cách tăng gấp ba compute cost.

### 11.2. Fast feedback không phải final gate

Đặt job names minh bạch:

```text
sast/fast-feedback
sast/codeql-required
sast/ruleset-regression
sast/full-main
dast/staging-risk-paths
security/aggregate-gate
```

Branch protection phải đòi đúng mandatory job (hoặc aggregator đáng tin), không để fast-green status đại diện deep checks còn pending.

### 11.3. Docs-only PR

Cho phép skip deep analysis khi **verified diff hoàn toàn không đụng executable sources, security policies, CI scripts, templates hoặc dependencies**, và policy chính thức cho phép. Nhưng “docs only” phải được **trusted classifier** xác định từ Git diff, không do developer gắn tag tùy ý.

### 11.4. Full scans định kỳ có cảnh báo

Nếu chọn chạy deep scan sau merge hoặc scheduled, nên có:

- SLA hoàn thành/report.
- Owner cho findings mới và legacy risk.
- Điều kiện kích hoạt **rollback/hotfix/block release**.
- Monitor stale full-scan age.
- Protected workflow không thể bị skip lặng.
- Cách đối chiếu full results với PR fast misses.

Không dùng scheduled full scan quá thưa để bù cho một fast policy không bao phủ path cực kỳ nhạy cảm.

## 12. Git diff và base commit: đầu vào phải đúng

Một changed-files optimization tốt chỉ khi **tập thay đổi** có thể tin cậy.

### 12.1. Xác định merge-base

```bash
# Illustration; replace main with actual PR target.
git fetch origin main
BASE="$(git merge-base HEAD origin/main)"
git diff --name-status "$BASE" HEAD
```

Các kiểm soát:

1. Base là **PR target branch thật**, không mặc định mọi PR vào main.
2. Shallow clone phải có đủ lịch sử cho merge-base.
3. Rebase/force-push phải cập nhật baseline, không reuse SHA cũ.
4. Rename/copy/delete paths cần được biểu diễn trong affected scope.
5. Submodules, symlinks, monorepo path prefixes và case sensitivity cần xử lý.
6. Nếu diff command fail/trống bất thường, **fallback FULL_REQUIRED** hoặc `INCONCLUSIVE_CHANGE_SCOPE`, không cho “0 changed files” thành PASS.

### 12.2. Các file ẩn ý nghĩa bảo mật

```text
Changed:
  auth/TokenIssuer.java
Not changed:
  services/DocumentService.java
  repositories/DocumentRepository.java

New risk:
  TokenIssuer no longer puts tenantId into token.
  Existing services trust tenantId from claims.
```

Chỉ quét `TokenIssuer.java` có thể không chứng minh authorization vẫn đúng. Phải xét **ngữ nghĩa thay đổi của hợp đồng** và các reverse dependencies.

### 12.3. Generated code không luôn nằm trong Git diff

Nếu PR sửa OpenAPI schema/template/annotation processor, generated runtime code có thể thay mà không có file generated commit. Bắt triggers trên **nguồn sinh code** và re-extract/re-scan output liên quan. Ngược lại, bỏ generated code chỉ an toàn khi source generator/owner và controls thay thế đã được review.

### 12.4. Diff new findings và result baseline

Khi so findings PR với baseline, phải biết:

- Base SHA có tương thích target branch?
- Baseline report có được tạo với ruleset/engine/scopes tương đương?
- Rule upgrade có làm “newly detected” dù code không đổi?
- Finding identity có sống qua file rename/move không?
- Khi baseline missing/corrupt, tool có fail closed không?
- Legacy issues vẫn có risk owner/ticket không?

**Baseline là công cụ phân biệt mới/cũ, không thay phân tích source tại revision hiện tại.**

## 13. Trigger yêu cầu deep/full, bất kể diff nhỏ

| Trigger | Vì sao fast-only chưa đủ? | Kiểm bắt buộc |
|---|---|---|
| API controller/route mới | Entry point mới nối tới sink cũ | Deep taint + route/API test |
| Authn/authz/tenant logic thay | Trust/owner boundary đổi | Security code review + A/B tests |
| Sanitizer/source/sink model đổi | Taint graph thay toàn repo | Rule fixtures + full relevant scans |
| Shared library/middleware thay | Nhiều callers bị ảnh hưởng | Reverse dependencies / full |
| ORM/SQL/HTTP/file/command wrapper thay | Sink semantics đổi | Deep analysis + integration tests |
| Dependency/lockfile major update | Build/runtime/parsers khác | Dependency invalidation + deep |
| CI workflow/security policies thay | Required gates có thể bị bypass | Protected review + validate whole pipeline |
| Ignore/include/exclusion update | Critical source có thể bị skip | Coverage audit + full |
| Code generator/annotation processors đổi | Runtime source khác | Regenerate/extract and scan |
| New language/module added | Rule/parser coverage chưa rõ | Language onboarding + positive controls |
| Git base missing/untrusted | Changed files list không đáng tin | Full required fallback |
| Release candidate/new public exposure | Blast radius lớn hơn PR thường | Full SAST + scoped DAST |
| Scanner warning/error/timeout | Không có trustworthy result | `SCAN_FAILED` hoặc `INCONCLUSIVE` |
| Cache corruption/stale provenance | Intermediate không còn phù hợp | Invalidate + clean run |

### 13.1. Khi nào changed-file scan phù hợp?

- Local structural pattern không cần dependency/call graph.
- Rules đã thử rằng match trong một file độc lập với contexts khác.
- Docs-only diff theo policy có kiểm.
- Supported incremental engine đã chứng minh behavior đúng với positive controls.

Nó **không phải default** cho global SQLi/SSRF/XSS taint nếu engine cần source và sink nằm ở files khác nhau.

### 13.2. Lỗi phân loại scope phải fail closed

Nếu classifier không hiểu thay đổi binary, renamed path, submodule hoặc tool new syntax, trả **ESCALATE_TO_FULL** hoặc `REVIEW_REQUIRED`. Không bao giờ default `SKIP_SAST` khi input change unknown.

### 13.3. Đổi rule chính là đổi risk assumptions

Một PR chỉ sửa file `semgrep-rules.yml` không phải “no application code changes”. Nó có thể tắt SQLi sinks, đổi severity hoặc làm dataflow không detect. Chạy fixture regression và full relevant scan, có protected reviewer.

## 14. Cache taxonomy: cache cái gì, không cache cái gì

**Cache là tái sử dụng dữ liệu trung gian theo hợp đồng hợp lệ**, không phải cho phép tái sử dụng kết luận security cũ.

| Loại cache | Ví dụ | Độ an toàn tương đối | Cách key/invalidate |
|---|---|---|---|
| Tool binaries/images | Semgrep CLI image, CodeQL CLI, SonarScanner | Cao nếu verified immutable/versioned | Image digest/tool version |
| Dependency downloads | Maven/Gradle/npm | Cao khi provenance/lockfile đúng | OS/toolchain/lock hash |
| QL packs/rules | CodeQL query pack download; Semgrep rules | Có điều kiện | Pack version/digest/rule config |
| Build outputs | Maven `target`, Gradle cache | Có điều kiện, đặc biệt CodeQL extraction | Source/deps/toolchain/build flags |
| Scanner analyzer plugins | SonarScanner user home | Có điều kiện theo server/plugin version | Scanner/server version, checksums |
| Parser/query compilation intermediates | Tool-specific | Chỉ khi cơ chế được chính thức hỗ trợ | Tool/library + source scope |
| CodeQL extracted database | DB cho commit SHA | **Rất chặt** | SHA, build, language, extraction config |
| Raw scan output/SARIF | Findings/locations/path | Không reuse làm verdict cho commit mới | Exact scan run/commit/ruleset |
| New-code baseline | Findings của base ref | Chỉ dùng làm comparison | Base SHA, ruleset, scope, engine |
| SonarQube Quality Gate status | Server verdict một analysis | **Không cache làm CI verdict mới** | Luôn lấy đúng analysis task/status |
| Security exception approvals | Risk owner decisions | Có expiry/scope, không là cache kỹ thuật | Finding root cause, owner, TTL |

### 14.1. Dependency cache không đồng nghĩa SAST result cache

```text
Good:
  Reuse Maven jar downloads matched by dependency manifest.

Unsafe:
  Reuse security scanner SARIF from commit A
  while reporting SAST PASS for commit B.
```

Ngay cả khi cached dependencies giữ nguyên, source đã đổi vẫn phải được phân tích ở revision cần kiểm.

### 14.2. Build cache phải đặc biệt cẩn thận với extraction

CodeQL extraction có thể gắn với compiler invocation/build outputs. Nếu một build cache làm build **không thực sự chạy compiler/extractor** ở nơi cần, DB có thể thiếu classes mới. Việc dùng build cache có thể được hỗ trợ theo một số workflows, nhưng phải kiểm:

- Extractor có quan sát source cần phân tích không?
- Tệp critical có thể tìm thấy trong database?
- Tool có report missed compilation/extraction không?
- Positive fixture mới thêm có tạo finding không?
- Cache disabled clean run có cùng coverage không?

Nếu khác, đừng coi “cache hit” là thành công mà phải sửa cách integrate build/extraction.

### 14.3. Stale server-side configuration

SonarQube Quality Profile, plugins/rules và New Code Definition có thể đổi trên server **mà Git SHA không đổi**. Key cache chỉ theo commit là chưa đủ cho mọi analysis. Phải có server/profile provenance hoặc bắt engine thực nhận config mới.

## 15. Thiết kế cache key, restore và invalidation

Một key phù hợp nên đại diện cho **ý nghĩa dữ liệu đang tái sử dụng**:

```text
dependency-cache:
  OS + architecture
  build tool version + JDK/Node version
  dependency lockfiles / pom/Gradle state
  trusted registry provenance

scanner-tool-cache:
  tool binary/image digest
  OS + architecture
  required plugin versions

query-pack-cache:
  CodeQL CLI/library version
  query pack digest + models
  platform/trust context

scan-result-identity:
  repository and target commit SHA
  language/source roots
  rule/query pack digest
  engine/version/edition
  build/extraction config
  baseline SHA (for new-vs-existing only)
```

**Cuối cùng là result identity, không nhất thiết là cache key cho output reuse.** Nó giúp chứng minh result đúng nguồn; không tự dùng output cũ cho commit mới.

### 15.1. Restore keys có thể tạo cache poisoning

Nhiều CI caches có fallback prefix. Ví dụ dependency cache cho lockfile mới có thể được khôi phục từ khóa cũ rồi package manager cập nhật. Nếu dùng cache cho scanner results hoặc compiled modules mà không verify integrity, fallback có thể làm dữ liệu stale.

Policy khuyến nghị:

1. Only restore caches từ trust domain được phép.
2. Revalidate package lock/manifest và checksums sau restore.
3. Không cho untrusted PR ghi/poison cache protected branch.
4. Không đưa secrets hoặc raw scanner DB/report vào globally shared caches.
5. Cache misses phải làm build/scan **chậm hơn**, không làm security gate skip.
6. Đổi version/rule/dataflow/config ⇒ invalidate hoặc verify supported reuse.

### 15.2. Cache key không được chứa token

```yaml
cacheKeyDesign:
  tool: codeql
  os: linux
  arch: amd64
  cliVersion: pinned
  queryPackDigest: reviewed
  sourceSha: recorded-if-db-cache
  buildConfigDigest: reviewed
  secret: NEVER_STORE_IN_KEY
```

Một token trong cache key, logs hoặc artifact metadata cũng có thể bị lộ. Dùng secret manager riêng và short-lived credentials.

### 15.3. Cache hit rate không là thước đo duy nhất

Một pipeline cache hit 99% nhưng parse chỉ 70% critical Java sources là không đạt. Song song theo dõi **cache hit, extracted/scanned critical files, parse errors và positive fixtures**.

## 16. Cache security: PR không tin cậy, secrets và provenance

Tăng hiệu suất có thể gây **supply-chain risk** nếu sử dụng cache qua các trust domains khác nhau.

### 16.1. Vùng tin cậy trong CI

```text
Trusted protected branch:
  approved security rules, workflows, pinned binaries

Untrusted PR from fork:
  may edit source/build scripts, attempt to poison cache,
  must not receive production secrets or write protected cache

Scanner artifacts:
  source snippets, analysis DB, SARIF paths and issue traces
  may reveal proprietary code or credentials
```

### 16.2. Những điều không được làm

- Restore compiled/extracted DB từ một untrusted PR rồi đánh giá trusted main mà không verify integrity.
- Đưa GitHub token, private registry credentials hoặc DAST test user secrets vào cached directories.
- Dùng cache public/shared cho raw CodeQL DB, SARIF có private source, Sonar issue evidence.
- Dùng `pull_request_target` với checkout untrusted PR code rồi chạy build có secrets mà không thiết kế trust controls.
- Pin scanner bằng tag động mà không ghi digest; khi tools đổi, cache không còn so sánh được.
- Thêm `continue-on-error` cho mandatory checks chỉ vì cache miss dẫn đến timeout.

### 16.3. An toàn hơn: tối ưu cache download

Phần lớn lợi ích có thể đến từ việc giảm cold start một cách tương đối an toàn:

1. Cache dependencies theo lockfiles + toolchain + OS.
2. Chỉ restore từ protected/trusted scope nếu cần dùng artifact đặc quyền.
3. Chạy package manager verify checksums/integrity.
4. Pin scanner image digest hoặc SHA/version đã review.
5. Re-create actual scan output trên source commit đang xét.
6. Từ chối cache nếu metadata không khớp.
7. Đo cache miss là **performance event**, không phải security PASS/FAIL.

### 16.4. Threat model cho cache

| Attacker capability | Kịch bản | Kiểm soát |
|---|---|---|
| Sửa PR branch | Poison build output/cache key | Không chia trusted cache write permission |
| Thay build scripts | Gây exfiltration khi scan | Sandboxed runner, least privileges, egress policy |
| Đổi ruleset trong PR | Disable blocking checks | Protected policy và security reviewer |
| Replay stale artifact | Cung cấp SARIF cũ giả PASS | Revision/version/manifest attestation |
| Dùng malicious dependency | Build cache tải gói giả | Lockfile integrity + trusted registry |
| Đọc cache artifact | Trích source/secret traces | Restricted retention/ACL, redact |

**Một cache hit chỉ có ích khi tính hợp lệ của data được chứng minh.**

## 17. Mẫu GitHub Actions: cache dependencies, không cache kết luận SAST

Mẫu dưới minh họa **phân tách stage** với tool version/ruleset giả. Nó **chưa phải YAML production hoàn chỉnh**: cần pin actions bằng commit SHA, chọn scanner image digest, xác thực CLI version và thêm structured result validator theo policy. Mục tiêu là diễn đạt **cache dùng cho dependencies, còn scan luôn chạy trên checkout mới**.

### 17.1. Workflow skeleton

```yaml
name: sast-optimized-lab

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  semgrep-fast:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4

      - name: Restore Python tool dependencies
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: pip

      - name: Install approved Semgrep version
        shell: bash
        run: |
          python -m pip install "semgrep==<PINNED_VERSION>"

      - name: Run required rules on target checkout
        shell: bash
        run: |
          set -euo pipefail
          mkdir -p artifacts
          semgrep version
          semgrep scan \
            --config security/semgrep-rules \
            --json --output artifacts/semgrep.json \
            src/main/java web/src

      - name: Evaluate mandatory scan coverage
        shell: bash
        run: |
          set -euo pipefail
          test -s artifacts/semgrep.json
          # Replace with trusted implementation validating:
          # commit SHA, rules/engine, critical files, skipped/parse errors,
          # fixture capabilities, blocking findings and accepted exceptions.
          echo "Lab syntax only: production coverage gate not implemented."
```

Trong ví dụ, `semgrep==<PINNED_VERSION>` là **placeholder** cần thay bằng version thực; không chạy command literal. `actions/setup-python` cache pip cần file requirements/lock phù hợp với config để có cache key tái lập; nếu tool chỉ được cài qua command dòng lệnh mà không có lockfile, cấu hình cache ở đây không tự bảo đảm hiệu quả. Không gọi workflow trên là security gate hoàn chỉnh cho đến khi implement validator.

### 17.2. Cách thiết kế đúng với CodeQL

Có thể dùng workflow/codeql action supported của GitHub hoặc CodeQL CLI. Điều quan trọng:

- Checkout đúng SHA.
- Cài CodeQL CLI/actions pinned version.
- Dùng dependency cache an toàn cho Maven/Gradle.
- Tạo/extract CodeQL DB cho đúng revision và build.
- Chạy mandatory query suites, security models.
- Đảm bảo QL tests pass khi rule/model thay đổi.
- Lưu SARIF theo run/version, không dùng cached SARIF.
- Branch protection chờ final CodeQL status/aggregate gate.

Nếu CodeQL action có **automatic dependency caching/incremental capabilities chính thức** trong version đang dùng, kiểm documentation và thực nghiệm trên fixtures thay vì tự ghi đè cơ chế của action.

### 17.3. Không để “lần sau tool download nhanh” thành drift

Ghi version tool thật từ `semgrep version`/`codeql version` hoặc trusted installer metadata; so với expected digest. Nếu environment load một tool khác từ cache vì PATH collision, pipeline phải fail policy chứ không lặng im chạy rule phiên bản cũ.

## 18. Monorepo: tách workstreams, nhưng giữ ngữ cảnh liên module

Monorepo có thể chứa Java service A, TypeScript UI B, shared Java library C, Go service D và config E. Scan tất cả bằng một job đơn khối có thể tăng latency; chia jobs giúp song song.

### 18.1. Ma trận ngôn ngữ/dịch vụ

```text
Job java-sast:
  source: services/orders + libraries/common-security
  rules: Java security + CodeQL Java where required

Job frontend-sast:
  source: apps/web + shared TS packages
  rules: TS/JS DOM & Node APIs

Job go-sast:
  source: services/gateway + shared Go packages
  rules: Go security models

Job config-sast:
  source: IaC, deployment and CI files
  rules: config/policy scans

Aggregate:
  verify every required module is covered by >=1 job,
  reconcile cross-module risk paths.
```

### 18.2. Đừng mất cross-module flow khi split

Ví dụ:

```text
gateway → shared auth library → orders service
Controller in service A → shared repository B
Frontend raw HTML component in shared UI package
```

Nếu pipeline chỉ chạy module thay mà không include shared dependency hoặc engine không hỗ trợ cross-module graph, cần kiểm coverage tương đương qua **full/deep scan** hoặc targeted integration security tests.

### 18.3. Module dependency graph

Một policy tốt có thể tính:

- Changed module set.
- Reverse dependency closure (những modules gọi shared module đổi).
- Security-sensitive change triggers.
- Global policy/rule/model changes.
- Cross-language/service boundary flags.
- Scanner capability theo ngôn ngữ/module.

Với shared auth library dùng bởi 20 services, “chỉ scan library” có thể không đủ. Nếu reverse-dependency graph không giải được, fallback full/scheduled deep scan và ghi gap rõ.

### 18.4. Cross-service dataflow không tự được giải bằng một scanner

Semgrep/CodeQL trên từng repo không tự kết nối HTTP/message broker giữa services thành một taint path. Đối với thay đổi schema/trust contract, cần contract tests, integration DAST/API tests và security architecture review. Monorepo matrix không tự biến phân tích thành interservice analysis.

### 18.5. Matrix và chi phí

Giả sử tuần tự Java 14 phút + TS 5 phút + IaC 1 phút = 20 phút, chạy song song có thể cho wall ~14 phút + overhead. Nhưng tổng runner-minutes vẫn ~20 phút hoặc hơn, chưa tính cold starts. Đặt concurrency phù hợp với giới hạn CPU/RAM/cache của runners.

## 19. CPU, RAM, I/O, timeout: tối ưu hệ thống thay vì bỏ checks

### 19.1. Bottleneck classification

| Dấu hiệu | Khả năng bottleneck | Hành động phù hợp |
|---|---|---|
| CPU 100%, RAM dư | Parsing/query compute | Profile rules/query, parallelism |
| RAM chạm giới hạn/OOM | Global analysis pressure | Tăng RAM, giảm concurrency, tune engine |
| CPU thấp, disk chậm | CodeQL DB I/O/build | SSD, workspace locality |
| Nhiều network wait | Download dependencies/plugins | Cache downloads/registry mirror |
| CI queue lâu | Runner capacity | Autoscaling/scheduling |
| Server Sonar CE backlog | Server processing | Server sizing/queue monitor, đừng bỏ gate wait |
| Report upload rất chậm | SARIF/JSON size | Review duplicate results, compress/redact allowed |
| Một file quá lớn | Generated/minified parsing | Inventory và controlled exclude/scan source of truth |
| Nhiều false positives | Triage, không phải CPU | Refine model/rules with fixtures |
| Interfile scan chậm | Dataflow graph scope | Risk-aware query selection, engine support |

### 19.2. Concurrency không miễn phí

Hai CodeQL heavy jobs cùng máy 8 GiB RAM có thể cạnh tranh, làm page faults/OOM. Đặt giới hạn concurrent security jobs và phân bổ runners riêng cho heavy queries. Khi benchmark, ghi peak RAM, CPU seconds, disk bytes, scanner timeouts.

### 19.3. Timeout phải phân loại đúng

```text
Scan took longer than 15m and was killed
  != no findings
  = SCAN_TIMEOUT / INCONCLUSIVE
```

Nếu job timeout, retry có điều kiện hoặc cấp runner đủ tài nguyên; không cho `0 findings` khi report chưa complete. Với CI quota, cân nhắc tách fast feedback và deep required job với timeout riêng.

### 19.4. Early feedback và speculative work

Có thể bắt đầu Semgrep fast sau checkout trong khi CodeQL build/extract chạy song song, rồi hiển thị progress riêng. Nhưng **early green** không phải aggregate final verdict; runner UI phải phân biệt status `FAST_PASS` với `SECURITY_PASS`.

## 20. Rủi ro của việc tối ưu chỉ theo số lượng alerts

Một pipeline có 50 findings giảm xuống 5 sau khi:

- Đổi Quality Profile.
- Thêm `.semgrepignore`.
- Bỏ thư mục `auth/`.
- Không build Java annotation-processed sources.
- Đổi CodeQL threat model hoặc barrier.
- Chỉ so New Code, không nhìn overall.
- Bỏ parse errors/timeout.
- Reuse SARIF từ commit cũ.

**Đó có thể là coverage regression, không phải remediation.**

### 20.1. Hai kịch bản giả lập

```text
Before:
  scan wall time: 16m
  required rules: 120
  critical files: 100/100
  unsafe positive fixtures: 12/12
  findings: 8

After optimization A:
  scan wall time: 6m
  required rules: 40
  critical files: 55/100
  unsafe positive fixtures: 4/12
  findings: 1
  Verdict: COVERAGE_REGRESSION

After optimization B:
  scan wall time: 9m
  required rules: 120
  critical files: 100/100
  unsafe positive fixtures: 12/12
  findings: 8
  Verdict: PERFORMANCE_IMPROVED_WITH_SCOPE_PRESERVED
```

Các con số là **minh họa**, không phải đo thật. Lợi ích B có giá trị vận hành hơn A, dù A chạy nhanh hơn.

### 20.2. Chọn metrics có khả năng chống thao túng

Không đặt bonus/OKR chỉ trên `scan_duration_seconds` vì team có thể giảm scope. SLO cần cặp:

- PR SAST p95 latency ≤ threshold.
- Required critical source/rules/positive controls coverage = threshold.
- Scanner errors/parse errors ≤ policy.
- Deep/full scan freshness ≤ SLA.
- Unreviewed blocking findings và accepted exception expiry có owner.

Nếu một ngưỡng coverage fail, latency target đạt cũng không làm gate PASS.

## 21. Policy-as-code: tách cách tối ưu khỏi điều kiện an toàn

Thay vì hardcode một flag trong pipeline, xác định **coverage contract** do security owner quản lý.

### 21.1. Ví dụ policy minh họa (không phải schema của Semgrep/CodeQL)

```yaml
sastOptimizationPolicy:
  service: lab-orders-api
  protectedPolicyVersion: sast-policy-v4

  requiredLanguages: [java, typescript, yaml]
  criticalPaths:
    - src/main/java/com/lab/security
    - src/main/java/com/lab/controller
    - src/main/java/com/lab/repository
    - web/src/security
  requiredRuleFamilies:
    - sql-injection
    - command-injection
    - dom-xss
    - auth-config
  requiredCapabilityFixtures:
    - java-direct-sqli
    - java-cross-file-sqli
    - ts-dom-unsafe
    - ts-text-content-safe

  fastPr:
    allowedForDocsOnly: true
    requireTrustedDiff: true
    requirePositiveControls: true
    onUnknownChange: FULL_REQUIRED

  fullScanTriggers:
    - auth-change
    - source-or-sink-model-change
    - dependency-major-update
    - ignore-or-ruleset-change
    - release-candidate

  cache:
    shareRawScannerReportsAcrossBranches: false
    allowDependencyCacheRestore: "trusted-with-integrity"
    reuseDatabaseAcrossCommits: false

  verdict:
    failOnCriticalSkippedFile: true
    failOnMissingRequiredRule: true
    failOnInvalidBaseline: true
    failOnScannerError: true
```

**Đây là policy của tổ chức giả lập**, không đưa file này trực tiếp cho Semgrep/CodeQL rồi kỳ vọng chạy. Implement validator riêng có trusted inputs, schema version và tests. Không cho PR author tự chỉnh `requiredRuleFamilies` hoặc `reuseDatabaseAcrossCommits` để bypass gate.

### 21.2. Điều kiện PASS theo ba lớp

```text
Execution:
  scanner completed, output valid, revision correct

Coverage:
  required file/rule/language/mode/positive fixtures preserved

Risk:
  blocking findings resolved or governed exceptions valid

PASS:
  only when all required dimensions satisfy protected policy
```

Một fast PR job có thể `PASS_WITH_DECLARED_SCOPE` nhưng release aggregator phải đợi deep/full/DAST controls theo chính sách.

## 22. Quality gate phải phân biệt execution, coverage và security findings

Một scanner trả exit code 0 không tự chứng minh đã phân tích mọi critical path. Tổ chức cần **một verdict tổng hợp** ngoài process status.

### 22.1. Decision matrix

| Scan execution | Coverage | Blocking findings | Verdict |
|---|---|---|---|
| PASS | COMPLETE | Không có | `PASS_WITH_DECLARED_SCOPE` |
| PASS | COMPLETE | Có confirmed blocking | `FAIL_SECURITY` |
| PASS | COMPLETE | Unreviewed high impact | `REVIEW_REQUIRED` theo policy |
| PASS | INCOMPLETE | 0 hoặc nhiều | `INCONCLUSIVE_COVERAGE` |
| FAIL/TIMEOUT | UNKNOWN | Không rõ | `SCAN_FAILED` |
| PASS | COMPLETE | Accepted risk có approval/expiry | `PASS_WITH_APPROVED_EXCEPTIONS` |
| PASS | NOT_APPLICABLE | Không có target cho check đó | `NOT_APPLICABLE` chỉ cho check cụ thể |
| PASS | STALE_RESULT | Không đáng tin | `INVALID_RESULT_PROVENANCE` |

### 22.2. Policy evaluator minh họa

```javascript
function evaluateSastOptimizationGate(run) {
  if (!run.sourceRevisionMatchesExpected) {
    return "INVALID_RESULT_PROVENANCE";
  }

  if (!run.scannersCompleted || !run.resultsParsed ||
      run.fatalScannerErrors > 0) {
    return "SCAN_FAILED";
  }

  if (!run.changeClassificationTrusted ||
      !run.requiredFilesCovered ||
      !run.requiredRulesEnabled ||
      !run.requiredCapabilityFixturesPassed ||
      run.criticalParseErrors > 0 ||
      run.criticalSkips > 0 ||
      !run.incrementalBaselineValid) {
    return "INCONCLUSIVE_COVERAGE";
  }

  if (run.confirmedBlockingFindings > 0) {
    return "FAIL_SECURITY";
  }

  if (run.unreviewedBlockingFindings > 0) {
    return "REVIEW_REQUIRED";
  }

  if (run.acceptedRisks > 0) {
    return run.allExceptionsApprovedAndUnexpired
      ? "PASS_WITH_APPROVED_EXCEPTIONS"
      : "FAIL_POLICY";
  }

  return "PASS_WITH_DECLARED_SCOPE";
}
```

**Pseudocode này không phải API Semgrep, CodeQL hay SonarQube**. Với docs-only PR thật sự N/A cho một analyzer, `incrementalBaselineValid` có thể được xử lý qua path policy riêng; không đặt mặc định false cho mọi scan full. Biến đầu vào phải được xác minh từ trusted logs/manifests/tool outputs, không tự nhận booleans của file trong PR.

### 22.3. “Fast skip” là trạng thái có lý do

Nếu policy cho phép skip deep job khi docs-only:

```json
{
  "exampleOnly": true,
  "check": "codeql-deep-on-pr",
  "status": "NOT_APPLICABLE",
  "reason": "Trusted diff classified documentation-only",
  "policy": "sast-policy-v4",
  "requiredFollowup": "Full main scan remains scheduled"
}
```

Đây không phải output tool. Nếu classifier fail, trạng thái phải `INCONCLUSIVE_CHANGE_SCOPE` hoặc full fallback, không giả `NOT_APPLICABLE`.

## 23. Thiết kế một benchmark trước/sau có ý nghĩa

### 23.1. Đặt mục tiêu gồm hiệu năng và bảo mật

```text
Performance target (illustrative):
  PR SAST p95 wall time: <= 10 minutes
  Daily runner-minutes: reduction >= 20%

Security guardrails:
  Critical source file coverage: 100%
  Critical parser errors: 0
  Required rule IDs enabled: 100%
  Required unsafe fixtures detected: 100%
  Required safe fixtures falsely alerted: <= policy threshold
  Stale scanner results reused as new: 0
  Security gate invalid/inconclusive: never silently PASS
```

Các ngưỡng đều là ví dụ, phải có phê duyệt và tính đến repo size/risk. Một score giảm 20% compute nhưng làm mất cross-file source→sink detection là **thất bại**.

### 23.2. Chọn corpus đại diện

Đừng benchmark bằng một PR thay README rồi áp kết quả cho repo đa ngôn ngữ. Chọn ít nhất:

- **S1:** Java controller thay, SQL sink ở file khác không đổi.
- **S2:** TypeScript raw DOM sink trong shared component.
- **S3:** Dependency/lockfile đổi làm sanitizer/SDK behavior khác.
- **S4:** Security rule/ignore file đổi.
- **S5:** Java generated code/annotation processor thay.
- **S6:** Monorepo shared auth library impact nhiều services.
- **S7:** Docs-only diff N/A.
- **S8:** Invalid/stale baseline/failing parse or scanner timeout.

Mỗi scenario có source SHA, expected files, required rule IDs và positive/negative fixtures. S8 rất quan trọng: pipeline phải **không** thành green khi điều kiện kỹ thuật không đủ.

### 23.3. Cold vs warm caches

Chạy nhiều runs theo hai nhóm:

| Experiment | Cache | Câu hỏi |
|---|---|---|
| E1 Baseline cold | Disabled/empty | Worst case setup cost? |
| E2 Baseline warm | Same trusted cache | Current normal PR latency? |
| E3 Optimized cold | New workflow, no hits | Cache miss vẫn hợp lệ? |
| E4 Optimized warm | Trusted cache populated | Lợi ích thực? |
| E5 Ruleset upgrade | Cache invalidated appropriately | Có bắt regression? |
| E6 Untrusted branch | Protected cache policy | Có cache poisoning risk? |

Không so `E1 cold` với `E4 warm` rồi gọi toàn bộ chênh lệch là tối ưu algorithm.

### 23.4. Đo speedup

Giả sử cùng corpus, p95 trước = 21 phút, p95 sau = 12 phút:

\[
\text{Speedup} = \frac{21}{12} = 1.75\times
\]

\[
\text{Time reduction} = \frac{21 - 12}{21} \times 100\% \approx 42.9\%
\]

**Nhưng** kết luận chỉ có ý nghĩa khi coverage/TP/FP guardrails còn đạt. Nếu một critical code path bị loại, đừng ghi `42.9% optimization successful`.

### 23.5. Tail latency và human feedback

p50 tốt nhưng p95 xấu có thể do cache misses, long-running Java builds hoặc waiting for SonarQube server. Tối ưu p95 giúp developer không mất vòng review. Đồng thời đo:

- Thời gian đến **first actionable finding**.
- Thời gian đến **final mergeable security verdict**.
- Thời gian triage false positives.
- Full/deep scan age và SLA.
- Tỉ lệ retry vì infrastructure failures.

Không chỉ giảm time-to-first-feedback rồi giấu final verdict lâu hơn.

## 24. Runbook khi SAST đột nhiên chậm hoặc mất findings

### 24.1. Tình huống A — Semgrep từ 4 lên 13 phút

**Có thể do:** rule pack mới bật expensive taint, parser/language version mới, generated bundle vô tình include, network fetch chậm hoặc runner CPU ít hơn.

**Runbook:** so version/rule IDs/source roots/time breakdown, kiểm file size/skipped/errors, chạy corpus benchmark, giữ positive fixtures. Nếu thực sự một rule tốn chi phí, profile rule cụ thể và thay pattern có tests; không disable toàn bộ security family.

### 24.2. Tình huống B — CodeQL DB create từ 6 lên 18 phút

**Có thể do:** dependency cache miss, Maven profile change, build modules tăng, compiler toolchain khác, CI runner disk/IO kém hoặc DB extraction lỗi/retry.

**Runbook:** tách setup/download/build/extract, kiểm cache key, javac invocations, extracted source coverage, RAM/IO. Không chuyển sang reuse DB của commit cũ để đạt latency target.

### 24.3. Tình huống C — SonarQube scanner upload xong nhưng gate 10 phút chưa có

**Có thể do:** server Compute Engine queue/backlog, timeout, task failure hoặc wrong project/branch.

**Runbook:** kiểm task status/CE queue, đúng analysis ID, capacity; điều chỉnh server/queue và timeout theo policy. Không bỏ gate wait để báo PASS sớm.

### 24.4. Tình huống D — Alerts từ 30 xuống 2 sau tối ưu

**Có thể do:** ignored files, lost query pack, changed baseline, disabled rule, scanner parser failure, cached stale report hoặc code đã sửa thật.

**Runbook:** compare source SHA, ruleset, scopes, errors, positive controls và code diff. Nếu no code fix nhưng critical detection mất, trả `COVERAGE_REGRESSION`.

### 24.5. Tình huống E — Cache hit 100% nhưng job fail

**Có thể do:** corrupt cache, wrong architecture/toolchain, poisoned artifact, stale binary hoặc permissions.

**Runbook:** invalidate cache, clean reinstall from trusted registry, verify checksums/versions; đừng cho scanner skip do setup failure.

### 24.6. Tình huống F — PR changed files xác định rỗng bất thường

**Có thể do:** shallow checkout, base branch sai, force push, path parsing hoặc Git command exit nonzero bị shell nuốt.

**Runbook:** kiểm merge-base SHA, fetch history, git diff output/error, protected classifier. Nếu chưa khắc phục, chạy full required scope.

### 24.7. Tình huống G — Deep scan quá 30 phút nên bị auto-cancel

Nếu mandatory deep job bị cancel do concurrency/quota, cả PR không được đánh security PASS. Cần runner scheduling/concurrency, resource budget, job timeout thích hợp và policy exception có thẩm quyền khi thực sự bắt buộc.

### 24.8. Tình huống H — New Code results “0 new” nhưng có SQLi cũ

Một baseline đúng có thể cho thấy lỗ hổng tồn tại trước PR. Nhưng **risk chưa được loại bỏ**. Track legacy issue có owner/SLA, và kiểm liệu PR có làm path này dễ truy cập hơn không. Không dùng “đã có trước” để dismiss risk.

## 25. Case study: tối ưu SAST cho Java/Spring + React monorepo

### 25.1. Bối cảnh giả lập

```text
lab-commerce/
  services/orders/src/main/java/
  services/accounts/src/main/java/
  libraries/auth-common/src/main/java/
  apps/web/src/
  infra/
  security/semgrep-rules/
  security/codeql-queries/
```

Sau một tháng quan sát (**số giả định**):

| Stage | p95 trước | Vấn đề |
|---|---:|---|
| Runner setup | 2 phút | Image/tool downloads mỗi run |
| Maven build/CodeQL extraction | 11 phút | Cold Maven cache, repeated builds |
| Semgrep | 6 phút | Một số minified/generated files |
| CodeQL queries | 8 phút | Heavy dataflow suite |
| Reporting/CE | 2 phút | Upload/server queue |
| PR critical path | 21 phút | Các stages chồng lấp một phần |

### 25.2. Thay đổi tối ưu được chấp nhận

1. **Pin tool images/CLI** và cache downloads với integrity/lockfiles.
2. Đưa Semgrep fast pattern checks chạy sớm và song song với CodeQL extraction.
3. Chỉ loại generated artifacts đã xác định nonsecurity, nhưng vẫn scan source generator và critical output paths.
4. Dùng language-specific matrix giúp TypeScript không chờ Java build.
5. Tách CodeQL query tests và custom model validation thành protected checks.
6. Build CodeQL DB **mới cho mỗi required commit**, không copy DB cũ.
7. Với docs-only PR đã được classifier xác minh, mark deep SAST N/A theo policy, full main vẫn theo SLA.
8. Với auth/shared libraries/CI/rule changes, kích hoạt full/deep và authorization tests.
9. Kiểm file/rule/mode/positive fixture coverage ở aggregator.
10. Báo rõ fast PR vs deep/release statuses trong branch protection.

### 25.3. Kết quả benchmark minh họa

| Metric | Trước | Sau | Kết luận |
|---|---:|---:|---|
| PR SAST p95 wall | 21 phút | 11 phút | Giảm ~47.6% |
| Dependency download cold | 2.0 phút | 0.6 phút (warm) | Nên báo cold và warm riêng |
| Critical source files parsed | 100/100 | 100/100 | Không giảm scope |
| Required rules enabled | 140/140 | 140/140 | Không bỏ mandatory rules |
| Unsafe fixtures detected | 14/14 | 14/14 | Detection regression controls giữ |
| Required cross-file path | PASS | PASS | Deep mode vẫn kiểm |
| Full main scan freshness | ≤1 ngày | ≤1 ngày | Giữ SLA |
| New security findings | 3 | 3 | Không đột ngột biến mất |
| OOM/timeout runs | 2% | 0.5% | Reliability tốt hơn |

Các con số **không phải kết quả thực nghiệm**. Nếu giảm p95 từ 21 xuống 11 nhưng scan bỏ 50 critical files, bài toán sẽ thất bại. Cần thu thập metrics thật và ghi provenance trước khi tuyên bố tối ưu thành công.

### 25.4. Một PR cụ thể

PR đổi `libraries/auth-common/TokenClaims.java` (trước đây lưu `tenantId`, bản mới có thể bỏ). Dù chỉ một file, classifier đánh **AUTH_POLICY_CHANGE**. Pipeline:

- Semgrep pattern checks chạy sớm.
- Java CodeQL required global taint/auth-related queries vẫn chạy với full relevant context.
- Repo policy kiểm shared-library reverse dependencies.
- API A/B tenant-isolation tests chạy trên ephemeral staging.
- Có thể ZAP passive scan headers/cookies khi config thay, nhưng BOLA business assertions là test riêng.
- Aggregate gate không xanh chỉ vì changed-file patterns không báo.

### 25.5. Tối ưu không được phá release gates

Sau merge, full main scan/scheduled run theo SLA vẫn phải hoàn thành. Trước release/public exposure, deep full/targeted SAST và DAST API tests được quyết định theo threat model; không dùng PR fast-only để thay.

## 26. Tương quan Semgrep, CodeQL, SonarQube và ZAP sau tối ưu

SAST tối ưu phải giữ khả năng **đọc và xác minh findings**:

- Semgrep structural finding có thể ở chỗ SQL string concatenation.
- CodeQL dataflow path có thể nối HTTP controller→service→JDBC sink.
- SonarQube issue có thể gắn primary tại sink và secondary locations.
- ZAP DAST có thể quan sát runtime behavior nếu đúng staging/auth/route, nhưng không tự xác minh mọi BOLA policy.

### 26.1. Không gộp nhiều observations thành nhiều vulnerabilities

Cùng một unsafe SQL query có ba SAST alerts. Hãy tạo **một logical finding** với source→sink root cause và giữ refs/version của từng tool. Khi fix, chạy comparable scans và regression tests; không đóng tự động chỉ vì một tool không còn báo sau khi tối ưu scope.

### 26.2. DAST không phải cách chữa SAST thiếu coverage

Nếu CodeQL cross-file analysis bị bỏ do latency, việc chạy ZAP baseline trên homepage **không tự bù được lỗ hổng**. DAST phải có route/auth/fixtures/behavior coverage tương ứng, và các source-only paths cần SAST hoặc manual review. Chọn control bù đắp theo **risk path**, không theo tên tool.

### 26.3. Xác minh bản sửa sau optimization

```text
Before:
  Java HTTP input reaches raw SQL through Service/Repository.

Patch:
  Parameterized query; input bound as a value.

Evidence:
  Same source revision/build verified.
  Semgrep/CodeQL modes and security rules still applicable.
  Positive unsafe fixture still detected.
  Safe integration test demonstrates binding semantics.
  Critical source files still included.
  Targeted DAST/API test reaches required route with valid session.
  Accepted risks/suppressions reviewed.

Decision:
  FIX_VERIFIED within declared risk path.
```

**“Finding biến mất sau khi bật cache” không bao giờ là đủ bằng chứng sửa lỗi.**

## 27. Bài tập thực hành và câu hỏi tự kiểm

### Bài 1 — Phân biệt ba kiểu “incremental”

Một workflow Semgrep chỉ scan changed files; một workflow khác scan toàn scope nhưng chỉ gate findings new; workflow thứ ba dùng engine có hỗ trợ tái sử dụng tính toán giữa revisions.

**Yêu cầu:** Gọi đúng tên từng cách, liệt kê bằng chứng nào cần để kết luận coverage và vì sao không được gọi cả ba là cùng một mode.

### Bài 2 — Cross-file false negative

PR chỉ sửa `OrderController.java`; SQL sink nằm ở `OrderRepository.java` không đổi.

**Yêu cầu:** Vẽ source→sink path, nêu nguy cơ khi chỉ scan changed files và thiết kế deep/fallback scan.

### Bài 3 — Benchmark không công bằng

Team báo thời gian giảm 70% khi so full scan Java+TS cold cache trước tối ưu với docs-only PR warm cache sau tối ưu.

**Yêu cầu:** Chọn corpus, tool versions, runner class và cold/warm comparison để có phép đo hợp lệ.

### Bài 4 — Rule pack giảm và cảnh báo biến mất

Before 8 minutes, 140 rules, 10 findings. After 3 minutes, 30 rules, 1 finding.

**Câu hỏi:** Có thể gọi tối ưu thành công không? Cần bổ sung file/rule/fixture metrics nào?

**Định hướng:** Chưa đủ; cần xác minh required rule coverage và detection equivalence.

### Bài 5 — Cache CodeQL DB qua commit

DB trích xuất tại commit A được restore để chạy CodeQL trên commit B dù source đổi.

**Yêu cầu:** Phân loại `INVALID_RESULT_PROVENANCE` và nêu cách cache dependency/build tốt hơn mà vẫn tái trích xuất đúng B.

### Bài 6 — Maven build cache và annotation processor

Sau bật cache, CodeQL database không thấy class security config được annotation processor sinh ra.

**Yêu cầu:** Phân biệt build speedup với extraction gap, tạo smoke query/positive control để bắt regressions.

### Bài 7 — SonarQube New Code

PR Quality Gate xanh nhưng trên Overall Code còn vulnerability cũ; Quality Profile không đổi.

**Câu hỏi:** Kết luận chính xác về PR là gì? Tổ chức phải theo dõi legacy risk và full scan thế nào?

### Bài 8 — New Code Definition bị thay

Sau nâng server/đổi baseline, số new findings thay từ 12 thành 2 dù source không đổi.

**Yêu cầu:** So baseline SHA, profile, server version và issue status trước khi kết luận remediation.

### Bài 9 — Cache poisoning trong PR fork

Untrusted fork có thể ghi cache mà protected main sẽ restore.

**Yêu cầu:** Thiết kế trust boundaries, quyền cache read/write, checksum validation và chính sách riêng cho raw scanner artifacts.

### Bài 10 — Thay dependency nhưng không source

Chỉ `pom.xml` đổi Spring framework version; security code Java không đổi.

**Yêu cầu:** Vì sao không nên skip mọi SAST? Nêu parser/model compatibility, dependency risk và integration tests.

### Bài 11 — Thay shared authorization library

`auth-common` được 12 services dùng. Một file đổi; job chỉ scan một file này.

**Yêu cầu:** Đề xuất reverse-dependency scan, CodeQL deep/required, API A/B tenant tests và policy nếu dependency graph không đủ.

### Bài 12 — Cache hit cao nhưng p95 xấu

Dependency cache hit 95%, song CodeQL global taint đôi khi OOM và retry làm p95 24 phút.

**Yêu cầu:** Chẩn đoán RAM/threads/IO, queue, query suites và fixture coverage; không sửa bằng cách tắt SQLi rules.

### Bài 13 — Tăng parallel jobs

Từ 1 job 20 phút chuyển 4 jobs 9 phút wall nhưng tổng runner-minutes từ 20 lên 38.

**Yêu cầu:** Phân biệt cải thiện developer latency với compute cost; có đạt SLO ngân sách không?

### Bài 14 — Baseline diff sai

PR target `release/2.0` nhưng script hardcode `origin/main`; merge-base không đại diện thay đổi thực.

**Yêu cầu:** Chọn base từ trusted PR metadata, xử lý shallow clone và thiết kế full fallback nếu không xác minh được.

### Bài 15 — Rename và generated code

PR đổi OpenAPI schema làm generated server controller khác nhưng repo không commit output generated.

**Yêu cầu:** Phân loại trigger, chọn stage regeneration/extraction và review paths trước khi quét.

### Bài 16 — Semgrep fast mode vs deep mode

Fast scan structural API matches 0; CodeQL global taint finds path qua helper khác file.

**Yêu cầu:** Giải thích giới hạn hai observations, tránh dismiss CodeQL và thiết kế rule/path coverage riêng.

### Bài 17 — Timeout report rỗng

SAST job bị kill sau 8 phút; parser tạo `results: []` trước khi chạy mandatory queries.

**Yêu cầu:** Phân loại `SCAN_FAILED`/`INCONCLUSIVE`, không `PASS`; thêm result-complete/provenance checks.

### Bài 18 — Đổi sanitizer model

Data extension mới coi `trim()` là SQL sanitizer, khiến alerts biến mất.

**Yêu cầu:** Viết positive unsafe fixture không được mất detection và process review/rollback model.

### Bài 19 — Docs-only optimization

PR chỉ sửa `docs/howto.md`; trusted diff classifier PASS, security policy cho phép skip deep PR scan.

**Yêu cầu:** Ghi `NOT_APPLICABLE` cho check đó và bảo đảm scheduled/full main scan vẫn có SLA; trường hợp nào phải force full?

### Bài 20 — Xác minh fix với ZAP

Patch đổi SQL concat sang parameter binding. Semgrep/CodeQL full relevant passes; ZAP baseline 0 alerts nhưng chưa login được.

**Yêu cầu:** Kết luận source fix có evidence nào, runtime chưa có evidence nào; không gọi toàn bộ end-to-end risk `FIX_VERIFIED` nếu API test là bắt buộc.

### Bài 21 — Tạo quality gate

Viết pseudocode phân biệt `SCAN_FAILED`, `INCONCLUSIVE_COVERAGE`, `FAIL_SECURITY`, `REVIEW_REQUIRED`, `PASS_WITH_APPROVED_EXCEPTIONS`, `PASS_WITH_DECLARED_SCOPE` và `NOT_APPLICABLE`.

### Bài 22 — Metrics dashboard

Thiết kế bảng p50/p95 duration, CPU/runner cost, cache hits, required file/rule coverage, parser errors, fixture TP/FP, full scan age và exceptions. Chọn cảnh báo nếu latency giảm nhưng critical file coverage giảm.

### Bài 23 — CI runner không tin cậy

Dockerfile PR có build script có thể chạy code tùy ý, pipeline mount Docker socket và dùng production registry token để cache.

**Yêu cầu:** Phân tích threat model, least privileges, ephemeral runners và tách trusted cache population.

### Bài 24 — Refactor rule performance

Một Semgrep rule regex rất rộng chậm trên minified JS. Đội đề xuất exclude toàn `web/src`.

**Yêu cầu:** Tìm phương án tối ưu rule/target chính xác, kiểm DOM sinks vẫn covered, benchmark positive/negative fixtures.

### Bài 25 — Full main scan chậm không có owner

Fast PR scan xanh, scheduled deep scan fail liên tiếp hai tuần do OOM; branch vẫn phát hành.

**Yêu cầu:** Thiết kế SLO freshness, monitoring, owner escalation, release block/risk exception theo policy.

### Bài 26 — Báo cáo tối ưu hoàn chỉnh

Viết một `sastOptimizationAssessment` gồm: `sourceSha`, `baseSha`, `toolVersions`, `rulesetHash`, `cacheProvenance`, `scanScope`, `positiveFixtures`, `p95Latency`, `runnerMinutes`, `coverageStatus`, `findings`, `exceptions`, `decision` và `unverifiedPaths`. Không điền dữ liệu giả là actual result.

## 28. Checklist vận hành SAST hiệu quả và an toàn

- [ ] Đã xác định đúng mục tiêu tối ưu là latency, compute cost hay reliability.
- [ ] Có baseline p50/p95 theo cùng corpus, không so hai PR không tương đương.
- [ ] Đo setup, downloads, build/extract, query/rule, upload/server wait riêng.
- [ ] Ghi CPU, RAM, I/O, cache hit/miss và runner-minute cost.
- [ ] Đã phân biệt input scope, rule scope, result scope, evidence scope.
- [ ] Không gọi changed-files-only là full-context taint coverage.
- [ ] Không suy New Code Quality Gate đồng nghĩa chỉ quét changed lines.
- [ ] Đã xác minh Git diff base SHA/PR target, không giả định luôn main.
- [ ] Shallow clone, rename/delete/submodule errors có xử lý.
- [ ] Unknown change classification dẫn tới full/fail-closed fallback.
- [ ] Có inventory security-critical entrypoints, services, sinks và policies.
- [ ] Shared library/contract changes kích hoạt reverse-dependent analysis.
- [ ] Build/dependency/toolchain changes làm invalidation phù hợp.
- [ ] Các generated source có chính sách và ownership minh bạch.
- [ ] Bất kỳ thay rule/model/ignore đều là security policy change có review.
- [ ] Semgrep mode/rules/languages thực đã được kiểm trên fixtures.
- [ ] Semgrep scans không tự bỏ cross-file flows cần thiết.
- [ ] CodeQL database mới được extract cho target SHA hoặc supported incremental behavior được chứng minh.
- [ ] CodeQL extraction smoke tests xác nhận critical source có trong DB.
- [ ] CodeQL query/model packs có version/digest và unit tests.
- [ ] Không reuse SARIF/BQRS/issue verdict cũ làm kết quả của commit mới.
- [ ] SonarQube Quality Profile/analysis scope được ghi chính xác.
- [ ] SonarQube server task/Quality Gate thuộc đúng analysis hoàn chỉnh.
- [ ] Dependency cache tách khỏi scanner-result cache.
- [ ] Cache keys chứa toolchain/OS/lock/rule digest phù hợp.
- [ ] Cache restore không vượt trust boundaries của PR/protected branch.
- [ ] Không cache credentials, raw source traces hoặc scanner sessions ở shared store.
- [ ] Cache poisoning và integrity checking được threat model.
- [ ] Cache miss không làm mandatory scanner skip.
- [ ] Fast PR checks có tên riêng, không giả là release gate đầy đủ.
- [ ] Full main/scheduled deep scan có SLA, owner và monitor freshness.
- [ ] Security-critical PR triggers được mapping tới full/deep/risk-based tests.
- [ ] Có budget CPU/RAM/timeout phù hợp với heavy global analysis.
- [ ] Scanner timeout, parse failure hoặc missing output không thành security PASS.
- [ ] Critical files scanned/parsed và required rules active đạt policy.
- [ ] Unsafe positive fixtures vẫn detect sau tối ưu.
- [ ] Safe negative fixtures không bị báo sai claim của rule.
- [ ] Interfile dataflow capabilities có evidence theo engine/edition/language.
- [ ] Findings new vs existing được phân biệt bằng compatible baseline.
- [ ] Finding disappearance sau exclusion/cache/model change được điều tra.
- [ ] False positives được triage theo rule claim/evidence, không disable rule toàn cục.
- [ ] Accepted risks có approver, owner, expiry và compensating controls.
- [ ] Dashboard lưu tool/version, ruleset, commit, cache, scope và limitations.
- [ ] Phát hiện drift khi tool/rules đổi mà code không đổi.
- [ ] Semgrep/CodeQL/SonarQube duplicate alerts được ghép theo logical root cause.
- [ ] ZAP/API DAST chỉ được dùng để bù runtime risk khi có auth/route/scope evidence.
- [ ] Bản sửa được xác minh bằng source change, comparable scan và regression tests.
- [ ] Chạy benchmark cold/warm, p50/p95 và resource cost trước khi rollout.
- [ ] Mọi speedup đều đi kèm xác nhận **coverage không giảm âm thầm**.
- [ ] Chỉ công bố PASS trong phạm vi kiểm thực và chưa kiểm gì phải nêu rõ.

## 29. Tổng kết: tối ưu không đồng nghĩa thu hẹp bảo mật

**Một pipeline SAST nhanh và đáng tin đạt ba điều cùng lúc:**

1. **Giảm thời gian hợp lệ:** Tận dụng cache dependencies/tools, giảm duplicate builds, tune CPU/RAM/IO, chia module hợp lý và song song hóa phần công việc độc lập.
2. **Giữ chứng cứ phát hiện:** Required source, rules, queries, taint paths và positive controls vẫn được phân tích tại **đúng commit/ruleset/engine**; changed-only và diff-aware đều được ghi đúng bản chất.
3. **Ra quyết định trung thực:** `PASS_WITH_DECLARED_SCOPE` chỉ khi execution, coverage và risk gate đạt; cache stale, parser errors hoặc thiếu deep analysis phải được đánh `INCONCLUSIVE`/`FAIL` phù hợp.

Với **Semgrep**, tối ưu ruleset và phân biệt structural với taint/cross-file. Với **CodeQL**, đo riêng build/extraction và global query cost, cache dependencies thay vì dùng DB cũ cho commit mới. Với **SonarQube**, phân biệt New Code Quality Gate với analysis scope và chờ server xử lý. Với **OWASP ZAP**, kiểm runtime ở staging theo đúng route/identity, không dùng Baseline 0 alerts để che đường source→sink chưa được SAST quan sát.

**Nguyên tắc cuối cùng:** Thời gian giảm là một kết quả vận hành; **phạm vi phát hiện được giữ và chứng minh** mới biến nó thành tối ưu DevSecOps thành công.

## Tài liệu tham khảo

- [Semgrep Documentation](https://semgrep.dev/docs/) — CLI, rules, taint, CI workflows, configuration và các mode/edition.
- [Semgrep CLI Reference](https://semgrep.dev/docs/cli-reference) — kiểm tham số, report/exit behavior theo phiên bản thực.
- [Semgrep Rule Syntax](https://semgrep.dev/docs/writing-rules/rule-syntax) — thiết kế structural rules và thu hẹp pattern an toàn.
- [CodeQL Documentation](https://codeql.github.com/docs/) — CodeQL databases, query evaluation, dataflow và query packs.
- [CodeQL CLI Manual](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual) — database create/analyze, query test và performance flags.
- [CodeQL Data Flow Analysis](https://codeql.github.com/docs/writing-codeql-queries/about-data-flow-analysis/) — local/global flow, sources, sinks và taint tracking.
- [CodeQL Query Testing](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/scan-from-the-command-line/test-custom-queries) — positive/negative fixture-based regression.
- [GitHub Code Scanning](https://docs.github.com/en/code-security/code-scanning) — branch/PR workflows và finding lifecycle.
- [SonarQube Server Documentation](https://docs.sonarsource.com/sonarqube-server/) — analysis scope, Quality Profiles, Quality Gates và New Code.
- [SonarQube Server Analysis Parameters](https://docs.sonarsource.com/sonarqube-server/analyzing-source-code/analysis-parameters/) — scanner settings và exclusions theo version.
- [GitHub Actions Cache Reference](https://docs.github.com/en/actions/reference/dependency-caching-reference) — cache keys, restore keys và phạm vi cache.
- [GitHub Actions Security Hardening](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions) — trust boundary, permissions và untrusted PR code.
- [Docker Build Cache](https://docs.docker.com/build/cache/) — cache reuse, build layers và cache invalidation.
- [Gradle Build Cache](https://docs.gradle.org/current/userguide/build_cache.html) — task output cache và up-to-date behavior.
- [OWASP DevSecOps Guideline](https://owasp.org/www-project-devsecops-guideline/) — tổ chức static/dynamic tests trong delivery pipeline.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — DAST, authentication, API scanning và runtime evidence.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — xác minh behavior và phân loại kiểm thử.
- [NIST Secure Software Development Framework](https://csrc.nist.gov/projects/ssdf) — kiểm soát phát hiện, remediation và verification trong SDLC.


