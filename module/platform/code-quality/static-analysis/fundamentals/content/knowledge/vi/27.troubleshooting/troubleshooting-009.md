# Thu thập log, danh sách nguồn và cấu hình hiệu lực

Khi một công cụ phân tích tĩnh Java cho kết quả bất thường, câu hỏi đầu tiên thường là “rule nào sai?” hoặc “đoạn code nào gây cảnh báo?”. Nhưng nếu chưa biết analyzer thực sự đã chạy trên những file nào, dùng classpath nào, nạp ruleset nào và kết thúc ra sao, mọi kết luận về finding đều có thể sai. Một report rỗng có thể là kết quả sạch, nhưng cũng có thể do source set không được đưa vào task, rule bị tắt, parser lỗi, classpath thiếu hoặc analyzer đã dừng giữa chừng.

Bước đầu tiên của troubleshooting là **đóng băng bằng chứng của lần chạy**, sau đó thu thập ba nhóm dữ liệu có thể đối chiếu:

1. **Log thực thi:** lệnh, task, thời điểm, exit code, cảnh báo, lỗi, timeout và trạng thái hoàn tất.
2. **Danh sách nguồn thực tế:** module, source set, file được chọn, file bị loại, generated source và artifact được phân tích.
3. **Cấu hình hiệu lực:** giá trị cuối cùng sau khi hợp nhất build script, plugin, profile, property, environment, ruleset, include/exclude và suppression.

Bài thuộc chương **Khắc phục sự cố** của module CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS. Runbook này áp dụng cho analyzer chạy trên Java source hoặc bytecode, trong IDE, Maven/Gradle và CI.

> **Nguyên tắc điều tra:** Ghi lại điều gì đã chạy, trên đầu vào nào, với cấu hình nào và kết thúc ở trạng thái gì. Không suy ra “không có bug” chỉ từ report không có finding.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Thu thập log đầy đủ mà không làm mất exit code hoặc output của analyzer.
2. Xác định module, source set, file và artifact thực sự nằm trong phạm vi phân tích.
3. Phân biệt cấu hình được khai báo với cấu hình cuối cùng mà plugin/task sử dụng.
4. Ghi nhận tool version, JDK, build wrapper, classpath, ruleset và các property có ảnh hưởng.
5. Chẩn đoán các trường hợp report rỗng, finding tăng/giảm bất thường, location sai và task bị skip.
6. Phân biệt lỗi code, lỗi analyzer, lỗi cấu hình, thiếu scope và execution incompleteness.
7. Tạo evidence bundle có thể tái hiện mà không làm lộ secret.
8. Chuẩn hóa quy trình điều tra trong IDE, local build và CI.

## 1. Ba nhóm bằng chứng phải thu thập cùng nhau

| Nhóm | Câu hỏi | Ví dụ |
|---|---|---|
| **Log thực thi** | Task nào chạy, thành công hay thất bại, dừng ở đâu? | Command, task path, stdout/stderr, exit code, duration |
| **Danh sách nguồn** | Analyzer thực sự xử lý file/artifact nào? | Module, source set, include/exclude, class files, generated source |
| **Cấu hình hiệu lực** | Analyzer nhận rule và tham số nào sau cùng? | Plugin version, ruleset, properties, classpath, suppression |

Ba nhóm này liên kết với nhau. Log cho biết task được gọi; danh sách nguồn cho biết task xử lý gì; cấu hình hiệu lực giải thích vì sao task xử lý đúng hoặc sai phạm vi đó.

### 1.1. Vì sao chỉ giữ report là chưa đủ?

Report thường tập trung vào findings. Nó có thể không chứa các file bị loại, rule bị disable, parser warning, classpath không đầy đủ, task bị skip, timeout/cancellation, giá trị property cuối cùng hoặc thông tin cache. Một report rỗng mà thiếu các dữ liệu trên không đủ để xác nhận scan sạch.

## 2. Đóng băng lần chạy trước khi điều tra

Trước khi thử sửa cấu hình hoặc chạy lại, lưu thông tin của lần chạy tạo ra vấn đề:

- Commit SHA và trạng thái working tree.
- Branch hoặc pull request ID.
- Thời điểm bắt đầu/kết thúc và timezone.
- Command đầy đủ cùng working directory.
- Tool, plugin, JDK và build-wrapper version.
- CI job/run ID nếu chạy trên pipeline.
- Report gốc, log gốc và checksum nếu cần.
- Exit code, task status và completion status.
- Cache mode hoặc thông tin incremental run.

Không cập nhật analyzer, refresh baseline hoặc thay ruleset trước khi lưu bằng chứng gốc. Nếu thay đổi nhiều thứ cùng lúc, sẽ khó xác định nguyên nhân của khác biệt.

### 2.1. Ghi rõ commit và artifact

Với source analysis, commit SHA xác định nội dung file. Với bytecode analysis, cần thêm artifact được phân tích và build provenance. Một file class cũ trong cache có thể không tương ứng với source hiện tại.

Nếu phân tích JAR, ghi đường dẫn artifact, SHA-256 hoặc checksum tương đương, build commit/ID, JDK/compiler version, target bytecode version và dependency/classpath dùng khi phân tích.

## 3. Thu thập log có thể kiểm chứng

Một log hữu ích cần cho biết **đầu vào, bước thực thi, cảnh báo, lỗi và kết quả kết thúc**. Tránh chỉ copy vài dòng cuối vì lỗi gốc thường nằm ở phần trước đó.

### 3.1. Những thông tin tối thiểu trong log

| Trường | Cần ghi |
|---|---|
| Run identity | CI job ID hoặc mã lần chạy |
| Command | Lệnh đầy đủ, wrapper và task |
| Working directory | Thư mục chạy |
| Tool identity | Analyzer/plugin/version |
| Runtime | JDK vendor/version, JVM args |
| Start/end | Timestamp và duration |
| Scope summary | Module/source set/file count nếu có |
| Diagnostics | Warning, error, unresolved symbol, parser issue |
| Termination | Exit code, success/failure/cancel/timeout |
| Report | Report path, timestamp, size và format |
| Completeness | Completed/skipped/timed out/failed units |

### 3.2. Ví dụ log đã rút gọn

```text
[2026-12-14T09:20:11Z] build=ci-1842 commit=abc1234
[INFO] Gradle wrapper: recorded-version
[INFO] JVM: JDK 17, vendor recorded
[INFO] Task: :billing:staticAnalysisMain
[INFO] Analyzer: ExampleAnalyzer 4.2
[INFO] Ruleset: config/static-analysis/rules.xml
[INFO] Source files discovered: 418
[WARN] Unresolved type: com.example.PluginHandler
[WARN] Source file skipped: generated/LegacyAdapter.java
[INFO] Findings written: 7
[INFO] Report: build/reports/static-analysis/main.sarif
[INFO] Task finished with exit code 0
[INFO] Analysis completeness: PARTIAL
```

Dòng exit code bằng 0 không đủ để kết luận scan thành công đầy đủ. Log trên cho thấy analyzer ghi report nhưng completeness là PARTIAL vì có unresolved type và file bị skip.

### 3.3. Giữ stdout, stderr và exit code riêng biệt khi cần

Một số CLI ghi finding vào stdout, diagnostics vào stderr và dùng exit code để biểu thị lỗi policy. Một số wrapper trộn hai luồng. Khi điều tra, hãy giữ output thô nếu có thể và ghi lại cách shell/CI thu thập chúng.

Không chỉ kiểm tra chuỗi “BUILD SUCCESSFUL”. Một build có thể thành công dù analyzer task không nằm trong lifecycle hoặc report không được tạo.

## 4. Maven: chạy lại với log phù hợp

Với Maven, wrapper của dự án giúp cố định Maven version. Ví dụ:

```bash
./mvnw -version
./mvnw -pl billing -am -DskipTests=false verify
```

Nếu cần debug plugin, có thể dùng chế độ verbose/debug phù hợp với phiên bản Maven và plugin:

```bash
./mvnw -pl billing -am -X verify
```

Debug log có thể rất lớn và có thể chứa đường dẫn nội bộ, property hoặc thông tin nhạy cảm. Trước khi chia sẻ ra ngoài, cần rà soát và redact dữ liệu bí mật. Chỉ dùng debug mode trong phạm vi cần thiết.

### 4.1. Xác định goal có thực sự chạy

Kiểm tra:

- Plugin có được khai báo ở module đang build không?
- Goal có lifecycle binding không?
- Profile chứa plugin có được kích hoạt không?
- Có dùng property skip không?
- Multi-module selector có bao gồm module cần kiểm tra không?
- Goal chạy trên source set production hay chỉ test?
- Report có timestamp mới của lần chạy hiện tại không?

Nếu verify thành công nhưng goal analyzer không xuất hiện trong log, có thể plugin chưa được gắn vào lifecycle hoặc profile chưa active.

## 5. Gradle: xác định task được thực thi

Với Gradle wrapper:

```bash
./gradlew --version
./gradlew :billing:tasks --all
./gradlew :billing:staticAnalysisMain --info
```

Tên task trên là ví dụ; phải dùng task thật của plugin và dự án. Khi cần debug:

```bash
./gradlew :billing:staticAnalysisMain --debug
```

Kiểm tra:

- Task có tồn tại ở đúng project path không?
- Task có bị disabled, skipped hoặc NO-SOURCE không?
- Task dependency có chạy compile/generated source trước không?
- Task input có đúng source set không?
- Configuration cache hoặc build cache có trả kết quả cũ không?
- Task có bị điều kiện hóa theo property/profile không?
- Report path có đúng module không?

### 5.1. Phân biệt task thành công và analyzer hoàn tất

Một task Gradle có thể kết thúc thành công trong khi analyzer chỉ xử lý một phần input. Cần đọc cả task outcome lẫn diagnostics/completion summary do plugin hoặc wrapper cung cấp.

Nếu plugin không công bố completeness rõ ràng, hãy tạo bước xác minh độc lập cho expected modules, source sets và report files.

## 6. IDE: thu thập cấu hình đang được IDE sử dụng

Kết quả IDE có thể khác local build hoặc CI do IDE dùng JDK khác, Project SDK khác module SDK, project model cũ, plugin IDE có ruleset riêng, inspection profile khác CI hoặc IDE chỉ phân tích file/module hiện tại.

Khi so sánh IDE và CI, ghi:

1. IDE và plugin version.
2. Project SDK và module SDK.
3. Build tool JVM.
4. Imported project model và thời điểm refresh.
5. Inspection profile/ruleset.
6. Module/file đang được phân tích.
7. Kết quả sau khi sync/reimport.

Không kết luận analyzer không ổn định chỉ vì IDE và CI khác nhau nếu chúng dùng scope hoặc cấu hình khác nhau.

## 7. Lập danh sách nguồn thực tế

Đây là phần quan trọng nhất khi report rỗng hoặc số finding thay đổi bất thường. Cần lập **inventory nguồn kỳ vọng** và **inventory nguồn thực tế** rồi đối chiếu.

Inventory kỳ vọng có thể được xây từ build model, module descriptor, source set, source roots và artifact production. Inventory thực tế lấy từ task input, analyzer diagnostics, file manifest hoặc report metadata nếu tool hỗ trợ.

### 7.1. Các loại nguồn cần phân biệt

| Loại | Ví dụ | Câu hỏi |
|---|---|---|
| Production source | src/main/java | Có được quét đầy đủ không? |
| Test source | src/test/java | Rule nào áp dụng? |
| Integration test | src/integrationTest/java | Có task riêng không? |
| Generated source | Annotation processor output | Có cần scan source hoặc bytecode không? |
| Kotlin/Scala source | JVM language khác | Analyzer Java có hỗ trợ không? |
| Compiled classes | build/classes/java/main | Có đúng commit/build không? |
| Dependency bytecode | JAR trong classpath | Có đúng version không? |
| Vendor/generated artifact | Code được đóng gói | Có nằm trong policy không? |

### 7.2. Ví dụ source manifest

```text
module,sourceSet,expected,observed,status
billing,main,src/main/java,418 files,COMPLETE
billing,test,src/test/java,126 files,OUT_OF_SCOPE
billing,integrationTest,src/integrationTest/java,0 files,NOT_CONFIGURED
billing,generated,build/generated/...,14 files,SKIPPED
```

Đây là manifest minh họa. Các trạng thái OUT_OF_SCOPE, NOT_CONFIGURED và SKIPPED phải có lý do và người xác nhận. Không coi chúng là COMPLETE.

### 7.3. Đối chiếu file count không đủ

Hai lần chạy cùng 418 file vẫn có thể phân tích hai tập file khác nhau. Cần so path hoặc manifest hash, không chỉ số lượng. Nếu source root thay đổi hoặc include pattern hẹp hơn, tổng số file có thể vẫn bằng nhau nhưng thành phần đã khác.

## 8. Phân biệt source analysis và bytecode analysis

Analyzer source thường cần source roots, parser level, symbol resolution và đôi khi compiler model. Analyzer bytecode cần class files/JAR, target version và dependency hierarchy.

Khi debug, hãy xác định rõ:

- Analyzer nhận .java, .class, .jar hay cả hai?
- Bytecode được tạo từ commit nào?
- Debug line table có tồn tại không?
- Dependency JAR có đúng version?
- Classpath có thiếu implementation hoặc API?
- Generated source có được compile vào artifact?
- Có multi-release JAR hoặc bytecode version không tương thích?

Một report trỏ sai line có thể do source mapping hoặc artifact mismatch, không nhất thiết do rule.

## 9. Thu thập cấu hình khai báo và cấu hình hiệu lực

**Cấu hình khai báo** là những gì ta nhìn thấy trong build script, XML, YAML hoặc properties. **Cấu hình hiệu lực** là tập giá trị thực sự được plugin/task sử dụng sau khi hợp nhất tất cả nguồn cấu hình.

Các nguồn có thể bao gồm default của analyzer, default của plugin, build script/POM, shared convention plugin hoặc parent POM, profile theo môi trường, command-line properties, environment variables, ruleset file, custom rule properties, IDE inspection profile và CI wrapper/task adapter.

Khi hai nguồn cùng đặt một property, precedence phụ thuộc plugin/tool. Không đoán thứ tự; cần xem tài liệu/version hoặc log cấu hình thực tế.

### 9.1. Effective configuration cần ghi những gì?

- Analyzer name/version và plugin name/version.
- JDK và language/parser level.
- Rule set hoặc query pack cùng checksum.
- Rule ID được bật/tắt.
- Severity/priority mapping.
- Include/exclude patterns.
- Source roots và entry points.
- Classpath/module path.
- Source/sink/sanitizer/taint model.
- Annotation/nullness/ownership model.
- Suppression và baseline.
- Timeout, memory, worker/concurrency options.
- Report format/path.
- Incremental/cache settings.

### 9.2. Ví dụ effective config manifest

```yaml
run:
  id: "ci-1842"
  commit: "abc1234"
  status: "PARTIAL"
runtime:
  jdk: "17"
  buildTool: "Gradle wrapper"
analyzer:
  name: "ExampleAnalyzer"
  version: "4.2"
  rulesetHash: "sha256:example"
  enabledRuleGroups:
    - "nullness"
    - "taint"
    - "resource"
scope:
  modules:
    - "billing"
  sourceSets:
    - "main"
  include:
    - "src/main/java/**"
  exclude:
    - "**/generated/**"
classpath:
  resolution: "PARTIAL"
  unresolvedTypes:
    - "com.example.PluginHandler"
execution:
  timeoutSeconds: 900
  workerCount: 2
report:
  format: "SARIF"
  path: "build/reports/static-analysis/main.sarif"
```

Đây là **schema minh họa nội bộ**, không phải schema chuẩn của một analyzer. Manifest không nên chứa token, password, private key hoặc giá trị bí mật từ CI.

## 10. Kiểm tra ruleset và rule thực sự được bật

Một file ruleset có thể tồn tại nhưng không được nạp; profile có thể ghi đè nó; một property có thể tắt rule; rule ID có thể đổi theo version.

Khi kiểm tra:

- Xác nhận đường dẫn ruleset trong log/task.
- Kiểm tra file hash để biết đúng revision.
- Ghi danh sách rule enabled/disabled nếu tool xuất được.
- Xác minh profile/command line có ghi đè config.
- Kiểm tra custom rules có được load không.
- Kiểm tra suppression/exclusion có ảnh hưởng finding.
- So sánh với sentinel fixture có một vi phạm đã biết.

### 10.1. Sentinel fixture

Một sentinel fixture là đoạn code nhỏ có vi phạm mà rule bắt buộc phải phát hiện. Nếu scan dự án không báo finding nhưng sentinel cũng không được phát hiện, có thể rule không chạy hoặc cấu hình bị thay đổi.

Sentinel cần gắn với rule ID và tool version, có expected result rõ, chạy trong cùng task/config với dự án, không bị exclude hoặc baseline và được review khi nâng analyzer/ruleset.

Không dùng duy nhất sentinel để chứng minh toàn bộ dự án đã được quét; nó chỉ xác nhận một phần của pipeline.

## 11. Kiểm tra include, exclude và suppression

Những pattern này thường là nguyên nhân khiến report giảm đột ngột.

Ví dụ:

```text
include: src/main/java/**
exclude: **/generated/**
exclude: **/legacy/**
```

Cần xác minh pattern được diễn giải tương đối với thư mục nào, dấu ** có nghĩa gì trong tool đó và thứ tự include/exclude ra sao. Một pattern tưởng chỉ loại generated code có thể match rộng hơn dự kiến.

### 11.1. Kiểm tra suppression

Thu thập annotation suppression trong source, comment suppression, XML/config exclusion, baseline entries, suppression theo rule/category và suppression do tool server/dashboard áp dụng.

Không đưa nguyên giá trị secret vào evidence bundle. Nếu cần chứng minh một property có mặt, ghi tên property và trạng thái redacted, không ghi credential.

### 11.2. So sánh số lượng trước và sau config change

Nếu finding giảm mạnh, kiểm tra theo thứ tự:

1. Module/source set có còn chạy không?
2. File manifest có thay đổi không?
3. Rule inventory có giảm không?
4. Include/exclude có đổi không?
5. Suppression/baseline có rộng ra không?
6. Classpath/parse status có thay đổi không?
7. Tool version hoặc rule semantics có thay đổi không?

Số finding giảm không phải bằng chứng duy nhất cho thấy code tốt hơn.

## 12. Kiểm tra classpath và symbol resolution

Thiếu classpath có thể làm analyzer không biết implementation của interface, annotation, framework callback hoặc method contract.

Dấu hiệu thường gặp:

- Unresolved type hoặc method.
- Call graph bị rút ngắn.
- Unknown summary xuất hiện nhiều.
- Taint path bị ngắt tại boundary.
- Nullness/ownership annotation không được đọc.
- Rule chạy được nhưng coverage semantics giảm.

Thu thập compile classpath và runtime classpath nếu khác biệt, module path, dependency resolution report, generated class directories, JDK platform classes, dependency lock/version, custom stubs/library models và các unresolved symbol cùng module chứa chúng.

Không tự thêm toàn bộ runtime dependencies vào classpath mà không kiểm tra; classpath sai hoặc xung đột version cũng có thể làm kết quả sai.

## 13. Chẩn đoán report rỗng

Khi report không có finding, đi theo thứ tự:

1. Report có được tạo mới ở lần chạy hiện tại không?
2. Analyzer task có thực sự được gọi không?
3. Task có bị skip/disabled/NO-SOURCE không?
4. Source manifest có file production mong đợi không?
5. Rule inventory có rule cần kiểm tra không?
6. Sentinel fixture có được phát hiện không?
7. Parser và symbol resolution có lỗi không?
8. Exclude/suppression/baseline có che finding không?
9. Analyzer có hoàn tất hay timeout/cancel không?
10. Report có được đọc từ đúng path và commit không?

### 13.1. Ma trận phân loại report rỗng

| Bằng chứng | Kết luận tạm thời |
|---|---|
| Task không chạy | Pipeline/configuration gap |
| Task NO-SOURCE nhưng source tồn tại | Source-set wiring hoặc task input sai |
| Rule disabled | Ruleset/configuration gap |
| Parser errors | Analysis incomplete |
| Timeout/OOM/cancel | Execution incomplete |
| Sentinel không được phát hiện | Rule/task/configuration cần điều tra |
| Scope đầy đủ, rule chạy, completion complete | Có thể là zero findings trong scope đã xác minh |

Chỉ trường hợp cuối mới hỗ trợ kết luận “không có finding trong phạm vi đã phân tích”. Nó vẫn không chứng minh chương trình không có bug.

## 14. Chẩn đoán số finding tăng hoặc giảm bất thường

Khi số finding thay đổi lớn giữa hai commit/run, so sánh source diff, tool/plugin version, JDK/compiler version, ruleset hash và rule inventory, module/source-set manifest, classpath/dependency resolution, include/exclude/suppression/baseline, cache/incremental mode, timeout/completion và report schema/normalizer version.

### 14.1. Ví dụ

Lần chạy A có 240 finding. Lần chạy B có 92 finding. Cùng commit nhưng B có thêm exclude pattern cho package legacy và chỉ chạy module gateway. Kết luận phù hợp là **scope/config đã thay đổi**, không phải code đã giảm 148 bug.

Ngược lại, nếu source thay đổi, ruleset giữ nguyên, scope đầy đủ và 12 finding biến mất tại vị trí code đã sửa, có thể đánh giá đó là cải thiện sau khi xác minh.

## 15. Chẩn đoán finding trỏ sai file hoặc dòng

Với source analyzer, kiểm tra path có tương đối với repository root không, source file thuộc commit đang phân tích không, encoding/newline có gây lệch offset không, generated source có được map ngược không và IDE có mở đúng workspace không.

Với bytecode analyzer, kiểm tra artifact được build từ source commit nào, class có debug line table không, có obfuscation/shading/bytecode transformation không, report dùng source root nào để resolve location và dependency class có bị nhầm với class trong module không.

Nếu location lệch nhưng rule/trace có vẻ đúng, giữ raw bytecode location và source mapping để điều tra. Không sửa line number bằng tay trong report.

## 16. Thu thập dữ liệu an toàn: redact secret nhưng giữ giá trị chẩn đoán

Log build có thể chứa access token hoặc credential trong URL, environment variable nhạy cảm, internal hostnames/path, usernames, source snippets có dữ liệu bí mật hoặc command line chứa password.

Trước khi gửi log ra ngoài:

1. Giữ nguyên timestamp, task, tool version, rule ID và error class.
2. Redact giá trị secret, token, password và private key.
3. Giữ tên property nếu cần để chẩn đoán.
4. Dùng placeholder ổn định như [REDACTED_TOKEN].
5. Không thay mọi chuỗi bằng [REDACTED] khiến mất khả năng đối chiếu.
6. Lưu bản gốc theo quyền truy cập nội bộ nếu policy cho phép.
7. Không đưa artifact/report nhạy cảm lên nơi chia sẻ công khai.

Redaction phải nhất quán để có thể biết hai log đang nói về cùng một property hoặc endpoint mà không lộ giá trị thật.

## 17. Tạo evidence bundle cho một lần troubleshooting

Một bundle gọn có thể gồm:

```text
evidence/
  run/
    run-summary.txt
    command.txt
    environment-redacted.txt
  logs/
    build.log
    analyzer.log
  scope/
    expected-sources.csv
    observed-sources.csv
    module-task-status.csv
  config/
    effective-config-redacted.yml
    ruleset.xml
    ruleset.sha256
  reports/
    raw-report.sarif
    report-metadata.txt
  provenance/
    commit.txt
    dependency-resolution.txt
    artifact-checksums.txt
```

Không phải mọi analyzer đều xuất được từng file này. Ghi UNAVAILABLE kèm lý do thay vì tạo dữ liệu giả. Chỉ lưu thông tin cần thiết và tuân theo policy retention/access của tổ chức.

### 17.1. Run summary mẫu

```text
Run ID: ci-1842
Commit: abc1234
Build: Gradle wrapper / recorded version
JDK: 17
Analyzer: ExampleAnalyzer 4.2
Ruleset hash: sha256:example
Expected modules: api, gateway, billing
Observed modules: api, gateway, billing
Expected source sets: main
Observed source sets: main
Expected files: 1,240
Analyzed files: 1,238
Skipped files: 2
Unresolved types: 1
Timed out units: 0
Report status: PARTIAL
Exit code: 0
Conclusion: INCOMPLETE; investigate two skipped files and unresolved type.
```

Run summary phải phân biệt số expected, discovered, analyzed và skipped. Không dùng một trường fileCount duy nhất.

## 18. Quy trình điều tra theo từng bước

### Bước 1 — Xác định triệu chứng

Mô tả điều gì bất thường: report rỗng, finding tăng, task fail, finding location sai, IDE khác CI hay scan không hoàn tất. Ghi run ID và commit.

### Bước 2 — Lưu bằng chứng gốc

Copy log, raw report, command, exit code, task status và timestamp trước khi thay đổi cấu hình.

### Bước 3 — Xác minh task

Kiểm tra task có chạy, đúng module, đúng lifecycle và đúng profile không. Phân biệt success, skipped, no-source, failed và cancelled.

### Bước 4 — Đối chiếu inventory nguồn

So expected module/source set/file list với observed list. Tìm file thiếu, package bị exclude và generated source chưa xử lý.

### Bước 5 — Xuất cấu hình hiệu lực

Ghi analyzer/plugin/JDK version, ruleset hash, enabled rules, include/exclude, classpath, suppression, baseline và execution options.

### Bước 6 — Kiểm tra completeness

Xem parser errors, unresolved symbols, timeouts, OOM, skipped units và report generation. Nếu incomplete, giải quyết completeness trước khi đánh giá detection.

### Bước 7 — Tạo giả thuyết và thử một thay đổi

Chọn một nguyên nhân có bằng chứng. Thay một biến mỗi lần, ghi lại config diff và rerun cùng commit nếu có thể.

### Bước 8 — So sánh kết quả

So report, source manifest, rule inventory và completion. Xác nhận finding thay đổi do code, config, tool version hay môi trường.

### Bước 9 — Ghi kết luận và hành động

Ghi root cause, bằng chứng, phạm vi ảnh hưởng, owner, fix và cách xác minh. Nếu chưa đủ bằng chứng, để trạng thái NEEDS_INVESTIGATION hoặc INCOMPLETE.

## 19. Những lỗi troubleshooting thường gặp

| Cách làm sai | Vì sao sai | Cách làm đúng |
|---|---|---|
| Chỉ gửi 20 dòng cuối log | Mất lỗi gốc và context | Lưu log đầy đủ, trích vùng liên quan |
| Report rỗng nghĩa là clean | Có thể task/rule/scope không chạy | Xác minh task, sources, rules và completion |
| Chỉ so file count | Hai tập file có thể khác nhau | So manifest/path list hoặc hash |
| Chỉ đọc build script | Không biết giá trị override | Thu effective config |
| Chạy debug rồi chia sẻ nguyên log | Có thể lộ secret | Redact trước khi chia sẻ |
| Refresh baseline ngay | Có thể hấp thụ finding mới hoặc che scope loss | Lưu report gốc và adjudicate |
| Thay nhiều config cùng lúc | Không biết thay đổi nào gây kết quả | Thay một biến, rerun có kiểm soát |
| Coi exit code 0 là complete | Tool có thể partial success | Kiểm tra diagnostics/completion |
| Dùng report cũ từ cache | Kết quả không thuộc commit hiện tại | Kiểm tra timestamp, hash và task inputs |
| Exclude package để giảm nhiễu | Có thể loại code production | Đánh giá risk và phê duyệt scope |

## 20. Checklist theo triệu chứng

### Report rỗng

- [ ] Task analyzer xuất hiện trong log.
- [ ] Task không bị disabled/skipped/NO-SOURCE bất thường.
- [ ] Module và source set đúng.
- [ ] Expected source files được tìm thấy.
- [ ] Ruleset được nạp và rule bắt buộc được bật.
- [ ] Sentinel fixture được phát hiện.
- [ ] Parser/classpath không có lỗi ảnh hưởng coverage.
- [ ] Exclude, suppression và baseline được kiểm tra.
- [ ] Run được đánh dấu complete.

### Finding tăng/giảm bất thường

- [ ] Cùng commit hoặc source diff được ghi rõ.
- [ ] Tool/plugin/JDK version được đối chiếu.
- [ ] Ruleset hash và enabled rules giống hoặc khác có giải thích.
- [ ] Source manifest và module scope được so sánh.
- [ ] Classpath và dependency resolution được so sánh.
- [ ] Suppression, baseline và include/exclude được so sánh.
- [ ] Cache/incremental mode và completion được đối chiếu.

### Finding location sai

- [ ] Source và artifact thuộc cùng commit.
- [ ] URI/path resolve đúng repository.
- [ ] Debug line table/source mapping được kiểm tra.
- [ ] Generated/obfuscated/transformed code được nhận diện.
- [ ] IDE workspace và report path đúng.

### CI khác local hoặc IDE

- [ ] JDK và JVM args giống hoặc khác có giải thích.
- [ ] Build wrapper/plugin version giống.
- [ ] Environment variables/profile được ghi.
- [ ] Classpath/dependency lock giống.
- [ ] Ruleset và inspection profile được đối chiếu.
- [ ] Task và source-set scope tương đương.
- [ ] Cache và working directory được kiểm tra.

## 21. Ví dụ Java: log kết thúc bình thường nhưng kết quả chưa đủ

Một wrapper có thể chạy analyzer process và nhận exit code 0, nhưng report cho biết một số file không được phân tích. Hệ thống gọi wrapper cần giữ riêng process result và analysis completeness.

```java
enum AnalysisState {
    COMPLETE,
    PARTIAL,
    FAILED,
    CANCELLED
}

record AnalysisResult(
        int exitCode,
        AnalysisState state,
        int expectedUnits,
        int analyzedUnits,
        int skippedUnits,
        String reportPath) {

    boolean canBeTreatedAsClean() {
        return exitCode == 0
                && state == AnalysisState.COMPLETE
                && expectedUnits == analyzedUnits
                && skippedUnits == 0;
    }
}
```

Đây là mô hình Java minh họa, không phải API của analyzer. Một số dự án cho phép skipped units có lý do hợp lệ; khi đó điều kiện clean phải dựa trên inventory policy thay vì yêu cầu số skipped luôn bằng 0.

### 21.1. Vì sao cần hai kết quả?

- **Process result:** tiến trình có chạy và kết thúc theo giao thức không?
- **Analysis result:** các đơn vị bắt buộc có được phân tích đầy đủ không?

Process thành công không tự suy ra analysis complete. Ngược lại, một policy gate có thể trả exit code khác 0 vì finding dù phân tích đã complete. Hai chiều này cần được báo riêng.

## 22. Mẫu báo cáo troubleshooting

Một báo cáo điều tra có thể dùng cấu trúc:

```text
Symptom:
  CI report has zero findings while IDE reports nullness warnings.

Run:
  ID, commit, timestamp, command, working directory

Runtime:
  JDK, OS/container, build wrapper, analyzer/plugin versions

Expected scope:
  modules, source sets, file inventory, required rule groups

Observed scope:
  discovered/analyzed/skipped files, task outcomes

Effective configuration:
  ruleset hash, enabled rules, include/exclude, classpath,
  suppressions, baseline, timeout and worker settings

Diagnostics:
  parser errors, unresolved symbols, warnings, exceptions

Reports:
  raw report path/hash, metadata, generation timestamp

Conclusion:
  ROOT_CAUSE / INCOMPLETE / NEEDS_INVESTIGATION

Evidence:
  exact log lines, manifest entries, config values

Next action:
  owner, change, rerun command, expected verification
```

Kết luận nên cụ thể: ví dụ “module billing không được task include do profile CI chưa active”, thay vì “Gradle có vấn đề”. Nếu chưa chứng minh được, ghi rõ giả thuyết và bước cần xác minh.

## 23. Bài tập tự kiểm tra

### Bài 1 — Report rỗng

CI tạo report rỗng, exit code 0. Log có dòng task NO-SOURCE, trong khi repository có Java production files. Những bằng chứng nào cần thu thập trước khi gọi scan là clean?

### Bài 2 — Log thiếu

Một developer chỉ gửi 15 dòng cuối của log, không có command hoặc exit code. Hãy nêu các dữ liệu còn thiếu và vì sao chúng cần thiết.

### Bài 3 — Source inventory

Hai lần chạy đều báo 500 file, nhưng một lần include module billing và lần kia include module gateway. Vì sao file count không đủ để so sánh?

### Bài 4 — Effective configuration

Ruleset trong repository bật rule taint, nhưng CI không báo SQL injection. Hãy liệt kê các nguồn có thể override hoặc làm rule không chạy.

### Bài 5 — Classpath

Analyzer báo unresolved interface implementation và trace dừng ở boundary. Những dữ liệu classpath nào cần kiểm tra?

### Bài 6 — Source/bytecode mismatch

Finding trỏ sai dòng sau khi nâng build plugin. Làm sao phân biệt lỗi source mapping với artifact được build từ commit khác?

### Bài 7 — Local khác CI

Local báo 8 finding, CI báo 0. Hãy lập bảng các cấu hình/runtime/scope cần so sánh.

### Bài 8 — Finding giảm đột ngột

Finding giảm từ 300 xuống 90 sau một PR chỉ sửa build config. Hãy nêu thứ tự điều tra để tìm ra liệu đây có phải scope loss.

### Bài 9 — Sentinel fixture

Một sentinel taint fixture không được phát hiện. Điều này chứng minh điều gì và không chứng minh điều gì?

### Bài 10 — Log nhạy cảm

Debug log có token trong command line và internal host. Cách redaction nào giữ được giá trị chẩn đoán mà không lộ secret?

### Bài 11 — Incomplete analysis

Analyzer process exit code 0 nhưng completion status là PARTIAL và một rule group timeout. Gate nên trả trạng thái nào? Vì sao?

### Bài 12 — Evidence bundle

Hãy đề xuất các file tối thiểu trong evidence bundle để một reviewer khác tái dựng lần chạy.

### Gợi ý đáp án

- **Bài 1:** Task path/outcome, profile, source roots, observed file manifest, rule inventory, effective config, parser diagnostics, report timestamp và completeness. NO-SOURCE khiến task chưa xử lý input dự kiến.
- **Bài 2:** Command, working directory, commit, build/tool/JDK version, full log, stdout/stderr, exit code, task status, report path và timestamp. Chúng xác định đúng lần chạy và lỗi gốc.
- **Bài 3:** Cùng số lượng không có nghĩa cùng tập file. Cần so module/path list hoặc manifest hash.
- **Bài 4:** Profile CI, command-line property, environment, parent POM/convention plugin, ruleset override, rule disable, plugin version, suppression, task wiring và source scope.
- **Bài 5:** Compile/runtime classpath, module path, dependency versions, generated classes, JDK platform classes, custom stubs/models và unresolved symbols.
- **Bài 6:** So commit source, build ID, artifact checksum, debug line table, compiler/build plugin version và source mapping.
- **Bài 7:** JDK/JVM args, wrapper/plugin/tool versions, commit, classpath, ruleset, profile/env, module/source set, include/exclude, cache và completion.
- **Bài 8:** Kiểm tra task/module, source manifest, enabled rules, include/exclude, suppression/baseline, classpath, parser status và completion; so raw report trước/sau.
- **Bài 9:** Cho thấy đường chạy/config fixture chưa hoạt động như kỳ vọng. Không chứng minh toàn bộ analyzer không hoạt động hoặc mọi rule đều sai.
- **Bài 10:** Thay giá trị secret bằng placeholder ổn định, giữ tên property, timestamp, task, error và tool version; lưu bản gốc theo quyền truy cập nội bộ nếu policy cho phép.
- **Bài 11:** INCOMPLETE, không phải PASS. Process exit 0 không thay thế completion của phân tích.
- **Bài 12:** Run summary, command, full logs, expected/observed source manifest, effective config đã redact, ruleset/hash, raw report, commit và dependency/artifact provenance.

## 24. Checklist cuối cùng trước khi kết luận nguyên nhân

- [ ] Đã lưu bằng chứng gốc trước khi thay đổi.
- [ ] Đã ghi commit, run ID, timestamp và command.
- [ ] Đã xác định analyzer/task thực sự chạy.
- [ ] Đã thu stdout, stderr, exit code và task outcome.
- [ ] Đã lập expected và observed source inventory.
- [ ] Đã xác định source analysis hay bytecode analysis.
- [ ] Đã ghi analyzer/plugin/JDK/build-wrapper versions.
- [ ] Đã thu effective ruleset, enabled rules và config hash.
- [ ] Đã kiểm tra include/exclude, suppression và baseline.
- [ ] Đã kiểm tra classpath, unresolved symbols và generated code.
- [ ] Đã kiểm tra timeout, OOM, cancellation, parser errors và skipped units.
- [ ] Đã xác minh report thuộc đúng commit/run.
- [ ] Đã redact secret trước khi chia sẻ.
- [ ] Đã phân loại root cause hoặc ghi rõ phần chưa xác định.
- [ ] Đã chỉ định owner, hành động tiếp theo và lệnh xác minh.
- [ ] Chỉ kết luận clean khi scope và execution completeness đã được xác minh.

## 25. Tổng kết

Troubleshooting phân tích tĩnh bắt đầu bằng bằng chứng có thể kiểm tra. **Log thực thi** cho biết task đã làm gì và kết thúc thế nào; **danh sách nguồn** xác định chính xác phần chương trình đã được xử lý; **cấu hình hiệu lực** cho biết analyzer đã dùng rule, classpath và scope nào. Thiếu một trong ba nhóm, report có thể gây hiểu nhầm.

Hãy lưu lần chạy gốc, so expected với observed inventory, kiểm tra cấu hình sau khi merge mọi override, rồi mới thử thay đổi từng biến. Phân biệt process success với analysis completeness; phân biệt zero findings với scan chưa chạy; phân biệt source mapping lỗi với artifact mismatch. Evidence bundle cần đủ để người khác tái dựng nhưng phải redact secret.

Khi nhóm dùng cùng một runbook, các lỗi report rỗng, finding thay đổi bất thường, unresolved symbols, source mapping sai và khác biệt IDE/local/CI sẽ được điều tra theo cùng một trình tự. Kết luận cuối cùng có thể là **bug trong code, lỗi analyzer, lỗi cấu hình, thiếu scope hoặc lần chạy chưa hoàn tất**; mỗi kết luận cần bằng chứng và một hành động tiếp theo cụ thể.
