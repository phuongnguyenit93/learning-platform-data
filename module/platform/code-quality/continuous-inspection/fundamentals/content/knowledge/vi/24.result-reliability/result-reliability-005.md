# Ảnh hưởng của phiên bản analyzer, JDK và plugin

Một commit có thể cho ra kết quả continuous inspection khác nhau dù source code không thay đổi. Nguyên nhân có thể là analyzer được nâng phiên bản, rule engine thay đổi cách phát hiện, JDK hoặc compiler dùng để build khác đi, plugin Maven/Gradle cập nhật, hay CI action tải một scanner version mới. Khi đó, số lượng finding, severity, coverage, complexity hoặc trạng thái quality gate có thể thay đổi mà không phải do developer vừa sửa mã.

Để kết quả đáng tin cậy, nhóm cần kiểm soát toàn bộ phiên bản tham gia vào quá trình phân tích và ghi lại chúng cùng report. Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, hướng dẫn hiểu tác động của analyzer, JDK và plugin; xây dựng ma trận tương thích; pin phiên bản; nhận diện result drift; và nâng cấp công cụ theo cách có thể kiểm chứng, tái lập và rollback.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt analyzer engine, rule/plugin analyzer, JDK/compiler, build plugin và CI integration plugin.
- Giải thích vì sao cùng source và commit có thể tạo ra kết quả khác khi version thay đổi.
- Phân biệt JDK chạy công cụ với Java version mà project phân tích hoặc tạo bytecode.
- Xây dựng compatibility matrix giữa analyzer, JDK, build tool, plugin và language level.
- Pin phiên bản và kiểm soát dependency/plugin resolution trong CI.
- Ghi provenance đủ để tái lập một lần phân tích.
- Nhận diện result drift do thay đổi công cụ, profile, baseline hoặc source scope.
- Nâng cấp analyzer/plugin theo từng giai đoạn và so sánh trước-sau.
- Xử lý rollback, cache stale và khác biệt giữa IDE, local build và CI.

## 2. Những thành phần phiên bản có thể ảnh hưởng kết quả

“Phiên bản analyzer” không phải lúc nào cũng là một con số duy nhất. Một lần phân tích Java có thể phụ thuộc vào nhiều lớp công cụ.

| Thành phần | Ví dụ | Ảnh hưởng có thể có |
|---|---|---|
| **Analyzer engine** | Engine phân tích source/bytecode và điều phối rule. | Parser, data-flow analysis, bug detection, performance và cách tạo issue. |
| **Language analyzer/plugin** | Plugin phân tích Java hoặc ngôn ngữ khác. | Hỗ trợ cú pháp mới, semantic resolution, rule set và mapping source. |
| **Rule/profile version** | Quality profile, ruleset, rule parameters. | Rule nào được bật, threshold, severity và điều kiện kích hoạt. |
| **JDK chạy analyzer** | JDK được dùng để khởi động scanner hoặc plugin. | Khả năng chạy công cụ, API/runtime compatibility và parser/compiler APIs. |
| **JDK/compiler của project** | Java toolchain, javac, compiler plugin. | Cú pháp, type model, generated classes và bytecode được tạo. |
| **Source/release/target level** | `--release`, source compatibility, target bytecode. | Cú pháp được chấp nhận, API nhìn thấy và class-file version. |
| **Build plugin** | Maven/Gradle plugin cho analyzer, compiler hoặc coverage. | Task execution, input scope, classpath, report format và default options. |
| **Scanner CLI/CI action** | Scanner command-line hoặc CI action. | Phiên bản engine được gọi, tham số truyền vào, upload và trạng thái report. |
| **Server/API version** | Nền tảng quản lý project/profile/report. | API compatibility, quality profile, gate evaluation và issue lifecycle. |
| **Dependency/plugin phụ trợ** | Compiler extension, bytecode library, report converter. | Phân giải class, parsing, instrumentation và tính tương thích runtime. |

Một pipeline có thể dùng JDK 21 để chạy Gradle, compiler target Java 17, analyzer plugin phiên bản A, scanner CLI phiên bản B và server phiên bản C. Chỉ ghi “Java 17” hoặc “Sonar scanner” là chưa đủ để tái lập kết quả.

## 3. Vì sao nâng analyzer có thể làm thay đổi findings?

Analyzer là phần mềm; các phiên bản mới có thể thay đổi cách hiểu source và bytecode, cải thiện detector hoặc sửa lỗi trong chính rule engine.

Những thay đổi thường gặp:

- **Parser support:** nhận diện cú pháp Java mới hoặc cấu trúc source trước đây parser không xử lý đúng.
- **Semantic resolution:** phân giải overload, inheritance, generic types, annotation hoặc dependency chính xác hơn.
- **Data-flow analysis:** theo dõi giá trị, nullability, taint hoặc resource flow trên nhiều đường thực thi.
- **Rule logic:** sửa false positive, false negative hoặc mở rộng điều kiện kích hoạt.
- **New/deprecated rules:** thêm rule, đổi ID, đổi category hoặc loại bỏ rule cũ.
- **Severity/default parameters:** thay đổi mức mặc định hoặc threshold của rule.
- **Source mapping:** cải thiện hoặc thay đổi cách gắn finding vào file/dòng.
- **Performance and memory:** phân tích được nhiều file hơn, hoặc timeout/heap behavior thay đổi.
- **Report schema/API:** field, trạng thái issue hoặc định dạng report thay đổi.

Do đó, finding mới xuất hiện sau khi nâng analyzer không nhất thiết có nghĩa code vừa xấu đi. Có thể công cụ đã nhận diện được vấn đề tồn tại từ trước. Ngược lại, finding biến mất không tự chứng minh vấn đề đã được sửa; rule có thể bị đổi, tắt hoặc mất khả năng phân tích.

### Ví dụ

Một phiên bản analyzer cũ không phân giải được một API generic trong thư viện nội bộ nên không phát hiện đường truyền dữ liệu nguy hiểm. Sau khi nâng plugin Java, semantic model tốt hơn và finding xuất hiện trên cùng commit. Đây là thay đổi khả năng phát hiện, không phải regression do source vừa thay đổi.

## 4. JDK có nhiều vai trò khác nhau

Một trong những nguồn nhầm lẫn phổ biến là gọi tất cả là “Java version”. Cần tách ít nhất bốn yếu tố.

| Yếu tố | Câu hỏi | Ví dụ |
|---|---|---|
| **JDK chạy build/analyzer** | JVM nào khởi động Maven, Gradle, scanner hoặc plugin? | Gradle daemon chạy trên JDK 21. |
| **Compiler/toolchain** | Compiler nào biên dịch source? | Gradle Java toolchain chọn javac 17. |
| **Source/release level** | Source được phép dùng cú pháp/API nào? | `options.release = 17`. |
| **Target bytecode/runtime** | Class file tạo ra chạy trên JVM nào? | Bytecode tương thích Java 17. |

Các giá trị có thể giống hoặc khác nhau tùy thiết kế build. Ví dụ, Gradle chạy trên JDK 21 nhưng dùng toolchain JDK 17 để compile. Analyzer plugin có thể chạy trong JVM của build process, hoặc scanner riêng có thể được khởi động bằng JDK khác. Cần đọc tài liệu toolchain và plugin để xác định chính xác process nào dùng JDK nào.

### JDK ảnh hưởng đến kết quả như thế nào?

- Compiler mới có thể parse cú pháp mới hoặc thay đổi diagnostic.
- `--release` ảnh hưởng tập API mà source được phép sử dụng.
- Bytecode version thay đổi có thể vượt khả năng đọc của analyzer cũ.
- JDK APIs và class library khác nhau có thể ảnh hưởng semantic resolution.
- Annotation processors hoặc compiler extensions có thể tạo output khác.
- Analyzer phụ thuộc compiler APIs có thể yêu cầu một dải JDK cụ thể.
- Runtime test khác nhau có thể làm thay đổi coverage và test results.

Một analyzer chạy được trên JDK mới không tự động có nghĩa nó phân tích đúng project target cũ. Tương tự, compiler build thành công không đảm bảo bytecode analyzer đang dùng hỗ trợ class-file version đó.

## 5. Build plugin và CI plugin cũng ảnh hưởng kết quả

Plugin kết nối analyzer với build hoặc CI. Nó quyết định task nào chạy, thời điểm chạy, input được truyền vào và cách report được xuất.

### Maven/Gradle plugin

Build plugin có thể thay đổi:

- Source roots và test source roots được truyền cho analyzer.
- Main/test compiled outputs và classpath.
- Thứ tự task và dependency trong lifecycle.
- Rule configuration, exclusions và default parameters.
- Report format, report path và cách xử lý violation.
- Cách fail build khi có finding.
- Cách scanner nhận branch/PR metadata.

Một nâng cấp plugin có thể sửa lỗi cấu hình hoặc thay đổi default behavior dù analyzer engine không đổi. Vì vậy, chỉ pin analyzer engine mà bỏ quên build plugin vẫn chưa bảo đảm kết quả ổn định.

### CI action, scanner wrapper và container

Một CI action hoặc wrapper có thể tải phiên bản scanner theo mặc định, chọn JDK runtime, thêm tham số hoặc thay đổi cách truyền credential. Nếu workflow dùng tag thay đổi liên tục, cùng một commit có thể chạy action khác ở hai thời điểm.

Với container, tag như `latest` có thể trỏ đến image mới. Pin digest hoặc version bất biến khi nền tảng hỗ trợ sẽ giúp xác định chính xác image đã chạy. Với CI action, pin version hoặc immutable commit reference theo chính sách tổ chức.

### Server-side analysis

Một số hệ thống xử lý phần phân tích trên server. Khi đó, scanner client và server-side analyzer/plugin đều có thể ảnh hưởng kết quả. Cần ghi cả client version lẫn server/plugin version, đồng thời lưu quality profile và gate policy revision.

## 6. Compatibility matrix – ma trận tương thích

Trước khi nâng cấp, lập ma trận xác định những tổ hợp phiên bản đã được kiểm tra và hỗ trợ.

Ví dụ cấu trúc:

| Thành phần | Version được chọn | Tương thích với | Cách xác minh |
|---|---|---|---|
| JDK chạy build | 21.x | Gradle/Maven và plugin được hỗ trợ trên JDK này. | Build trong CI image chuẩn. |
| Java compiler toolchain | 17.x | Source/release target của project. | Kiểm tra toolchain và compile output. |
| Analyzer engine |  X.Y.Z | Server, language plugin và scanner client. | Tài liệu compatibility và thử nghiệm repository mẫu. |
| Java analyzer plugin | A.B.C | Analyzer engine và language level. | Plugin compatibility notes và test corpus. |
| Maven/Gradle plugin | M.N | Build tool version và JDK chạy build. | Build task graph và report. |
| Scanner CLI/CI action | P.Q | Server/API và JDK runtime. | Integration test trong pipeline. |
| Quality profile | revision R | Rule IDs, parameters và analyzer version. | Export/record profile revision. |

Các ký hiệu version ở đây là placeholder, không phải khuyến nghị phiên bản cụ thể. Ma trận thật cần lấy từ tài liệu tương thích của từng sản phẩm và cấu hình repository đang dùng.

### Ma trận không chỉ là bảng version

Với mỗi tổ hợp, cần ghi trạng thái:

- **Supported:** nhà cung cấp công bố hỗ trợ.
- **Validated:** tổ chức đã thử trên repository đại diện và có bằng chứng.
- **Blocked:** có xung đột hoặc lỗi đã biết.
- **Unknown:** chưa đủ bằng chứng.

Không nên coi “cài được” là “đã tương thích”. Một plugin có thể khởi động nhưng bỏ qua một số source set hoặc không xuất report đúng schema.

## 7. Pin phiên bản để có thể tái lập

Pin version nghĩa là khai báo phiên bản cụ thể thay vì để công cụ tự chọn phiên bản mới nhất hoặc một dải không kiểm soát.

Những thứ nên pin hoặc khóa:

- JDK build image và Java toolchain.
- Maven/Gradle wrapper và plugin versions.
- Analyzer engine và language analyzer plugin.
- Scanner CLI, CI action hoặc container image digest.
- Compiler plugin, annotation processor và coverage plugin.
- Quality profile, ruleset, parameters và exclusions.
- Dependency versions hoặc lockfile khi ảnh hưởng classpath.

### Ví dụ Maven

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <checkstyle.version>10.XX.Y</checkstyle.version>
    <pmd.version>7.XX.Y</pmd.version>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.XX.Y</version>
            <configuration>
                <release>${maven.compiler.release}</release>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Các giá trị `XX.Y` là placeholder minh họa, không phải version có thể copy vào build. Trong dự án thật, thay bằng phiên bản cụ thể đã được kiểm tra. Nên quản lý version ở một nơi thống nhất, ví dụ parent POM hoặc version catalog nội bộ.

### Ví dụ Gradle

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}

dependencies {
    // Pin analyzer and plugin versions in the approved version catalog.
}
```

Đoạn mã minh họa cách pin Java toolchain và release level. Plugin versions nên được khai báo cụ thể trong `plugins` hoặc version catalog, không để trôi theo dynamic version. Cấu hình thực tế còn phụ thuộc Gradle version và cách tổ chức build logic của repository.

### Tránh dynamic versions và floating tags

Các dạng như `latest`, `+`, version range rộng hoặc image tag thay đổi có thể khiến CI tự dùng công cụ mới mà không có PR nâng cấp. Nếu tổ chức cho phép dynamic resolution, cần có cơ chế lock, cache invalidation và ghi lại resolved version thực tế.

## 8. Lockfile, dependency resolution và cache

Pin plugin không đủ nếu dependency graph vẫn có thể thay đổi. Analyzer có thể phụ thuộc thư viện parser, bytecode reader, compiler extension hoặc report converter. Build tool có thể resolve phiên bản transitive khác nếu không khóa.

Hãy:

- Dùng dependency lock hoặc dependency constraints khi phù hợp.
- Kiểm soát repositories và plugin repositories được phép sử dụng.
- Ghi resolved dependency graph trong CI khi cần điều tra.
- Không dùng cache cũ sau khi analyzer/plugin/JDK thay đổi mà không xác minh cache key.
- Đưa tool version, lockfile hash và platform vào cache key nếu chúng ảnh hưởng output.
- Kiểm tra checksum/signature của artifact theo khả năng của ecosystem.
- Không lấy plugin hoặc analyzer binary từ nguồn không được phê duyệt.

Cache giúp tăng tốc nhưng không nên trở thành nguồn có thẩm quyền cho version. Khi nâng cấp, xóa hoặc tách cache phù hợp để loại trừ khả năng scanner tiếp tục dùng JAR hoặc class files cũ.

## 9. Result drift – kết quả thay đổi dù source không đổi

Result drift là thay đổi trong kết quả phân tích giữa các lần chạy mà không thể giải thích chỉ bằng thay đổi source. Nó có thể do toolchain, profile, baseline, scope, dependency hoặc môi trường.

### Các loại drift

| Loại drift | Dấu hiệu | Nguyên nhân có thể |
|---|---|---|
| **Finding drift** | Finding xuất hiện, biến mất hoặc đổi vị trí. | Rule engine, language plugin, parser, semantic analysis hoặc suppression thay đổi. |
| **Severity drift** | Cùng finding nhưng mức độ thay đổi. | Severity mapping, rule metadata hoặc profile revision. |
| **Metric drift** | Coverage, duplication hoặc complexity thay đổi. | Metric implementation, compiler output, source scope, exclusions hoặc test execution. |
| **Gate drift** | Cùng report nhưng pass/fail khác. | Gate policy, threshold, new-code baseline hoặc server configuration. |
| **Build drift** | Build/test output khác nhau trên cùng source. | JDK/compiler, dependency resolution, plugin, OS image hoặc environment. |
| **Report drift** | Schema, số lượng issue hoặc metadata khác. | Scanner/API version, report converter hoặc server-side processing. |

### Phân biệt drift với thay đổi thực tế

Khi kết quả khác, kiểm tra theo thứ tự:

1. Commit SHA và source tree có thực sự giống nhau không?
2. JDK, compiler, source/release/target level có giống nhau không?
3. Analyzer engine, language plugin và scanner client có giống nhau không?
4. Build plugin, dependency graph và classpath có giống nhau không?
5. Quality profile, rule parameters, exclusions và baseline có giống nhau không?
6. Server, gate policy và report schema có thay đổi không?
7. Cache, runner image, locale, timezone hoặc environment có khác không?

Chỉ sau khi kiểm tra các yếu tố này mới kết luận source gây ra thay đổi chất lượng.

## 10. Ghi provenance cho mỗi lần phân tích

Provenance là thông tin nguồn gốc giúp biết report được tạo ra từ code, công cụ và cấu hình nào.

Một analysis record nên lưu:

- Repository identity và commit SHA.
- Branch/PR ID, target branch và merge base nếu áp dụng.
- CI run ID, job ID, attempt và timestamp.
- JDK chạy build, JDK/compiler toolchain và Java release/target.
- OS/runner image version hoặc digest.
- Maven/Gradle wrapper version và build plugin versions.
- Analyzer engine, language plugin, scanner CLI/action versions.
- Quality profile/ruleset revision, rule parameters và exclusions.
- Dependency lockfile hash hoặc resolved dependency summary.
- Source scope, compiled output identity và baseline.
- Report schema/version, analysis ID và gate policy revision.

Không phải mọi report cần hiển thị toàn bộ metadata ở đầu trang. Có thể lưu trong artifact manifest hoặc metadata record và cung cấp link khi điều tra. Tuy nhiên, thông tin phải tồn tại và có thể truy xuất.

### Ví dụ manifest phân tích

```yaml
analysis:
  repository: orders-service
  commit: 7a91c2d
  branch: feature/new-pricing
  run_id: ci-4821
  jdk_runtime: 21.0.x
  java_toolchain: 17.0.x
  java_release: 17
  build_tool: gradle-wrapper-8.x
  analyzer_engine: analyzer-x.y.z
  java_plugin: java-plugin-a.b.c
  scanner_cli: scanner-p.q.r
  quality_profile_revision: qp-2026-04
  gate_policy_revision: gate-12
  dependency_lock_hash: sha256:...
```

Đây là schema minh họa. Không dùng các giá trị placeholder như bằng chứng thực tế; manifest thật cần được sinh tự động từ môi trường chạy, không nhập tay theo trí nhớ.

## 11. Nâng cấp analyzer và plugin có kiểm soát

Nâng cấp công cụ là cần thiết để nhận hỗ trợ ngôn ngữ mới, sửa lỗi, cải thiện detector và vá lỗ hổng. Nhưng nâng cấp cũng có thể làm thay đổi findings và gate. Nên coi đó là một thay đổi kỹ thuật có review và bằng chứng.

### Quy trình nâng cấp tham khảo

1. **Xác định lý do:** cần hỗ trợ JDK mới, fix bug, security patch hay cải thiện rule?
2. **Kiểm tra compatibility:** đọc release notes, supported JDK/build tool và breaking changes.
3. **Chọn repository đại diện:** có source đa dạng, test, generated code và module dependencies.
4. **Chạy baseline cũ:** lưu report, metric, duration và metadata trên một commit cố định.
5. **Nâng một lớp tại một thời điểm:** ví dụ scanner plugin trước, rồi analyzer engine hoặc JDK; tránh đổi tất cả cùng lúc.
6. **Chạy cùng source:** phân tích đúng commit với version cũ và mới để tách tool drift khỏi source change.
7. **So sánh kết quả:** findings mới/mất đi, severity, false positive, coverage, runtime và report schema.
8. **Triage chênh lệch:** xác minh finding mới, rule thay đổi và compatibility issue.
9. **Cập nhật policy:** điều chỉnh profile/gate có review và lý do rõ ràng.
10. **Rollout:** áp dụng cho một nhóm hoặc nhánh thử nghiệm trước khi mở rộng.
11. **Theo dõi và rollback:** giữ phiên bản cũ cùng cấu hình có thể phục hồi trong thời gian rollout.

### Nâng từng thành phần riêng

Nếu đồng thời nâng JDK, Maven/Gradle, analyzer, profile và scanner action, khi kết quả thay đổi sẽ khó xác định nguyên nhân. Hãy giới hạn số biến thay đổi trong mỗi đợt. Với thay đổi bắt buộc phải đi cùng nhau, ghi rõ dependency và kiểm tra chúng như một compatibility set.

## 12. Golden corpus và kiểm tra hồi quy cho analyzer

Golden corpus là tập source/project nhỏ có các trường hợp đã biết để kiểm tra hành vi analyzer qua các lần nâng cấp.

Tập này có thể gồm:

- Mẫu code chắc chắn vi phạm một rule.
- Mẫu code gần giống nhưng không nên bị báo (false-positive guard).
- Trường hợp dùng cú pháp Java mới.
- Generic, inheritance, annotation processing và framework API.
- Bytecode/module-path hoặc dependency pattern quan trọng.
- Generated source và các source exclusions.
- Mẫu có suppression/accepted finding.

Sau khi nâng version, chạy analyzer trên cùng corpus và so sánh:

- Finding nào phải xuất hiện và finding nào không được xuất hiện.
- Rule ID, severity, message và source location.
- Missing class/parser warnings.
- Thời gian chạy, memory và độ ổn định.
- Report format và metadata.

Golden corpus không thay thế scan repository thật. Nó giúp phát hiện regression hoặc thay đổi bất ngờ ở chính analyzer trước khi rollout rộng.

## 13. Đánh giá ảnh hưởng đến quality gate

Analyzer upgrade có thể làm gate fail dù source không đổi vì xuất hiện finding mới, severity thay đổi hoặc metric được tính khác. Không nên tự động hạ gate để pipeline xanh trở lại.

Trước khi đổi gate:

- Xác định finding mới là vấn đề thực hay thay đổi detector.
- Xác minh rule có được bật theo profile dự kiến không.
- Kiểm tra baseline new code và merge base.
- Đánh giá impact/security risk và false positive.
- Xác định gate policy có cần thay đổi hay chỉ cần remediation.
- Ghi approval và lý do nếu chấp nhận ngoại lệ.
- Giữ lịch sử gate result trước và sau nâng cấp.

### Tách finding mới do công cụ với finding mới do source

Có thể chạy hai analyzer version trên cùng commit và so sánh report. Nếu finding chỉ xuất hiện ở version mới, gắn nhãn “introduced by analyzer upgrade” trong đợt triage để xác minh. Không nên coi nó là issue do PR vừa tạo, nhưng cũng không nên bỏ qua: có thể là vấn đề tồn tại từ trước mà công cụ cũ không nhận diện.

Sau khi xác minh, nhóm quyết định sửa, tạo debt item, điều chỉnh rule hoặc ghi nhận false positive. Việc chuyển finding sang baseline cũ cần có chính sách rõ, tránh làm mất dấu rủi ro.

## 14. Giữ nhất quán giữa IDE, local và CI

Developer có thể dùng plugin IDE cập nhật chậm hơn CI hoặc ngược lại. Một số IDE chạy analyzer engine cục bộ; một số kết nối server để đồng bộ profile; CI có thể dùng scanner CLI và server-side plugin.

Để giảm khác biệt:

- Công bố phiên bản plugin IDE được hỗ trợ.
- Đồng bộ quality profile/rule parameters nếu sản phẩm hỗ trợ.
- Giữ JDK, language level, classpath và build model tương thích.
- Dùng cùng source scope và exclusions khi có thể.
- Hiển thị rõ rule nào chỉ được kiểm tra trong CI.
- Gắn CI result với đúng commit SHA và analysis ID.
- Khi IDE và CI khác nhau, so sánh version/provenance trước khi thay code hoặc suppress finding.

IDE có thể ưu tiên tập rule nhẹ để phản hồi nhanh. CI có thể chạy full scan và quality gate. Không cần hai môi trường chạy cùng số lượng rule, nhưng các rule được chia sẻ cần có mapping và semantics được công bố.

## 15. Điều tra lỗi tương thích

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| Analyzer không khởi động sau nâng JDK | Analyzer/plugin không hỗ trợ JDK runtime mới hoặc cần module mở/API cũ. | Kiểm tra supported JDK, stack trace và plugin compatibility. |
| `Unsupported class file major version` | Bytecode mới hơn khả năng parser/analyzer. | Kiểm tra compiler target và nâng analyzer/bytecode library phù hợp. |
| Finding tăng đột ngột | Rule mới, semantic analysis tốt hơn, profile hoặc source scope đổi. | So sánh rule/profile revision và chạy old/new version trên cùng SHA. |
| Finding biến mất hàng loạt | Plugin không load, source scope rỗng, rule bị tắt hoặc parser fail. | Kiểm tra file/class count, log, enabled rules và report completeness. |
| IDE và CI khác kết quả | Plugin/analyzer/JDK/profile/baseline khác nhau. | Thu thập provenance của cả hai và so sánh từng lớp. |
| Maven/Gradle task không chạy | Plugin execution hoặc task dependency bị thay đổi. | Xem effective POM/task graph và CI log. |
| Report không upload hoặc parse được | Scanner/server API hoặc report schema không tương thích. | Kiểm tra client/server version, schema và upload logs. |
| Coverage thay đổi dù test không đổi | JaCoCo/plugin/JDK/class mapping hoặc source scope thay đổi. | So sánh tool version, class files, test execution data và exclusions. |
| Pipeline chậm hoặc memory tăng | Analyzer mới dùng thêm semantic/data-flow analysis hoặc cấu hình heap thay đổi. | Đo theo từng bước, heap, file count và analyzer profile. |
| Gate khác dù findings giống nhau | Threshold, new-code baseline hoặc gate policy revision đổi. | So sánh policy, baseline, metric definitions và actual values. |

### Không chữa lỗi bằng cách thay đổi nhiều biến cùng lúc

Khi gặp incompatibility, hãy thu thập log và provenance, tái hiện trên một commit cố định rồi thay từng thành phần. Hạ JDK, đổi plugin và chỉnh profile cùng lúc có thể làm pipeline chạy lại nhưng không giải thích được nguyên nhân gốc.

## 16. Rollback và quản lý phiên bản cũ

Rollback cần được chuẩn bị trước khi rollout, không đợi đến lúc pipeline bị chặn hàng loạt mới tìm lại version cũ.

Kế hoạch rollback nên xác định:

- Phiên bản analyzer/plugin/JDK trước đó và nơi lưu cấu hình.
- Build image hoặc container digest cũ còn khả dụng.
- Quality profile/ruleset revision có thể khôi phục.
- Dependency lock và scanner action reference.
- Cách xóa cache hoặc tạo cache namespace mới.
- Cách chạy lại report trên commit hiện tại.
- Owner có quyền quyết định rollback và thời điểm kết thúc rollback.

Rollback không nên xóa findings đã xác minh hoặc làm mất report của version mới. Hãy giữ cả hai kết quả để tiếp tục điều tra. Nếu phiên bản cũ có lỗ hổng bảo mật hoặc không hỗ trợ JDK bắt buộc, rollback chỉ nên là biện pháp tạm thời được phê duyệt.

## 17. Báo cáo và dashboard cần thể hiện version

Report nên cho biết kết quả được tạo bằng công cụ và policy nào. Ít nhất, trang chi tiết analysis cần có:

- Commit SHA, branch/PR và analysis ID.
- Analyzer engine và language plugin version.
- JDK runtime và Java toolchain/release level.
- Maven/Gradle wrapper và plugin versions liên quan.
- Scanner client/CI action/container version.
- Quality profile/ruleset và gate policy revision.
- Baseline, source scope và exclusions.
- Thời gian phân tích, runner image và report schema.

Dashboard xu hướng nên đánh dấu ngày nâng analyzer, JDK hoặc profile. Khi metric nhảy đột ngột, người đọc có thể kiểm tra xem đó là cải thiện thực tế hay thay đổi cách đo.

### Ví dụ ghi chú release công cụ

```text
Analysis toolchain update — 2026-12-13
- Analyzer engine: old A.B -> new C.D
- Java plugin: old E.F -> new G.H
- Build JDK: 17 -> 21 (project release remains 17)
- Gradle plugin: unchanged
- Quality profile: revision qp-2026-04 unchanged
- Validation: same commit scanned with both toolchains
- Result: 4 new findings reviewed; 1 confirmed, 3 false positives
```

Các version và kết quả trong ví dụ chỉ minh họa cách ghi change note. Báo cáo thật cần lấy dữ liệu từ pipeline và quyết định triage đã được xác nhận.

## 18. Ví dụ xuyên suốt: nâng analyzer trong dự án Java

Một nhóm đang chạy Java 17, Gradle wrapper và analyzer version cũ. Nhóm muốn nâng analyzer để hỗ trợ một số cú pháp mới và cải thiện detector.

### Trước nâng cấp

- Pin commit `a1b2c3d` làm baseline.
- Lưu findings, coverage, complexity, gate status và pipeline duration.
- Ghi JDK build, Java toolchain, Gradle plugin và scanner version.
- Lưu quality profile revision và dependency lock hash.

### Trong thử nghiệm

- Tạo branch nâng cấp riêng.
- Chỉ đổi analyzer engine và Java language plugin; giữ JDK, build plugin và profile không đổi nếu compatibility cho phép.
- Chạy old/new analyzer trên cùng commit.
- So sánh finding ID, severity, source location, runtime và report completeness.
- Triage finding mới, finding biến mất và warning về missing classes.

### Sau thử nghiệm

- Nếu kết quả đáng tin cậy, cập nhật version pin và ghi change note.
- Nếu có finding mới được xác nhận, tạo remediation hoặc debt item phù hợp.
- Nếu có false positive hàng loạt, điều tra rule và cân nhắc cấu hình có thời hạn.
- Nếu report/API không tương thích, giữ rollout ở môi trường thử nghiệm và sửa integration trước.
- Sau khi merge, theo dõi pipeline duration, gate failure và phản hồi developer.

Nhờ giữ nguyên commit và chỉ thay một lớp công cụ, nhóm có thể giải thích rõ kết quả khác biệt đến từ analyzer upgrade.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ ghi Java version, không ghi JDK/toolchain/runtime riêng. | Không tái lập được môi trường build và phân tích. | Ghi JDK chạy build, compiler toolchain, release và target bytecode. |
| Dùng scanner/plugin version trôi theo `latest`. | Cùng commit cho kết quả khác theo thời điểm. | Pin version hoặc immutable digest. |
| Nâng analyzer, JDK và build plugin cùng lúc. | Khó xác định nguồn gây result drift. | Thay từng lớp hoặc ghi rõ dependency set bắt buộc. |
| Cho rằng finding mới sau upgrade là lỗi mới của PR. | Gán sai nguyên nhân và ưu tiên remediation. | So sánh old/new trên cùng SHA. |
| Cho rằng finding biến mất nghĩa là đã sửa. | Có thể do rule bị tắt hoặc analyzer thiếu input. | Kiểm tra rule/profile, source scope và report completeness. |
| Không ghi profile/baseline revision. | Gate drift khó giải thích. | Version hóa policy và ghi provenance. |
| Cache không đổi sau nâng tool. | Có thể dùng JAR/class files hoặc output cũ. | Điều chỉnh cache key và xác minh artifact identity. |
| Chỉ kiểm tra công cụ khởi động được. | Plugin có thể chạy nhưng bỏ qua module hoặc rule. | Kiểm tra file/class count, report schema và golden corpus. |
| Rollback bằng cách xóa report mới. | Mất bằng chứng để điều tra thay đổi. | Giữ cả report cũ và mới, ghi quyết định rollback. |
| Nâng cấp mà không thông báo developer. | PR có thể xuất hiện findings mới ngoài dự kiến. | Thông báo thay đổi, lý do, hiệu lực và hướng xử lý. |

## 20. Checklist bảo đảm độ tin cậy theo phiên bản

### Version và tương thích

- [ ] Analyzer engine và language plugin có version cụ thể.
- [ ] JDK chạy build/analyzer được phân biệt với compiler toolchain và target.
- [ ] Java source/release level và class-file version được ghi rõ.
- [ ] Maven/Gradle wrapper, build plugin và CI action được pin.
- [ ] Server/API, scanner client và report schema tương thích.
- [ ] Quality profile, ruleset, parameters và gate policy có revision.
- [ ] Dependency resolution và cache được kiểm soát.

### Reproducibility và provenance

- [ ] Mỗi report gắn với repository, commit SHA, branch/PR và run ID.
- [ ] Có analyzer/plugin/JDK/build tool versions trong metadata.
- [ ] Có baseline, source scope, exclusions và dependency identity.
- [ ] Có thể chạy lại trên cùng commit với toolchain đã ghi.
- [ ] Report cũ và mới có thể đối chiếu khi nâng cấp.

### Upgrade và drift management

- [ ] Có lý do nâng cấp và compatibility matrix.
- [ ] Có baseline trước upgrade trên commit cố định.
- [ ] Đã thử nghiệm trên repository/golden corpus đại diện.
- [ ] Đã so sánh findings, severity, metrics, gate và performance.
- [ ] Finding mới/mất đi được triage trước rollout.
- [ ] Có rollout, owner, change note và rollback plan.
- [ ] Dashboard đánh dấu thời điểm thay đổi công cụ/profile.

Độ tin cậy của continuous inspection phụ thuộc vào việc kiểm soát phiên bản của toàn bộ toolchain, không chỉ một scanner. Analyzer, JDK, compiler, build plugin, CI action, profile và dependency có thể làm thay đổi cách mã được phân tích hoặc cách gate được đánh giá. Khi các phiên bản được pin, compatibility được xác minh, provenance được lưu và upgrade được so sánh trên cùng commit, nhóm có thể phân biệt thay đổi chất lượng thật với result drift do công cụ, đồng thời tái lập và giải thích được quyết định chất lượng.
