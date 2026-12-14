# Khác biệt giữa IDE, máy cá nhân và CI

> **Bối cảnh:** Bài thuộc chương **Khắc phục sự cố** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun giúp hiểu phân tích tĩnh mã nguồn và bytecode Java, từ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến phát hiện lỗi và nguy cơ bảo mật; đồng thời rèn kỹ năng đọc cảnh báo, nhận diện false positive và tích hợp analyzer vào build, IDE, CI. Bài này hướng dẫn điều tra khi cùng một thay đổi mã nguồn tạo kết quả khác nhau trong IDE, trên máy cá nhân và trên CI.

**Nguyên tắc cốt lõi:** Ba môi trường chỉ có thể được so sánh khi ta biết chúng đã phân tích **cùng revision, cùng artifact hoặc source set, cùng dependency graph, cùng tool/rule/model/config và phạm vi tương đương**. Cùng nhìn một Git commit không bảo đảm các điều kiện đó. Một bên có thể dùng index cũ, JDK khác, generated source chưa cập nhật, dependency khác, rule profile khác, cache khác hoặc chỉ chạy incremental scan.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện các nguyên nhân thường gặp khiến IDE, local build và CI báo findings khác nhau.
2. Phân biệt khác biệt do source/revision, toolchain, dependency, project model, configuration, cache, scope và report processing.
3. Thu thập provenance đủ để tái hiện một lần phân tích.
4. Kiểm tra JDK chạy analyzer, Java compiler toolchain, source/target/release và classfile thực tế.
5. Xác minh classpath, module path, generated source, annotation processors và build profiles.
6. Phân biệt IDE incremental diagnostics với build scan và CI full/release scan.
7. Điều tra false positive, false negative, unknown, skipped modules và stale findings.
8. Dùng Maven/Gradle và Git commands để đối chiếu môi trường một cách có kiểm soát.
9. Xây quy trình triage từ hiện tượng đến nguyên nhân gốc, có bước xác nhận sau khi sửa.
10. Thiết kế CI và developer workflow để giảm sai lệch, giữ report có provenance và tránh kết luận “clean” khi scan chưa đầy đủ.

## 2. Những hiện tượng cần phân loại trước

Khi người dùng nói “IDE báo lỗi nhưng CI không báo” hoặc “máy tôi sạch, CI fail”, trước tiên hãy ghi lại chính xác hiện tượng.

| Hiện tượng | Ví dụ | Nhóm nguyên nhân cần kiểm tra |
| --- | --- | --- |
| IDE có finding, local/CI không có | IDE gạch chân NPE | IDE index, inspection profile, source set, stale workspace |
| Local có finding, CI không có | Máy cá nhân báo SQL injection | Config/rule khác, CI exclude module, report importer |
| CI có finding, IDE không có | PR fail vì resource leak | CI full scan, IDE incremental hoặc thiếu dependency/model |
| Local và CI khác số lượng | 12 so với 7 findings | Scope, baseline, deduplication, rule version |
| Cùng finding nhưng line khác | IDE dòng 42, CI dòng 47 | Generated source, source mapping, checkout khác |
| CI pass nhưng report thiếu | Dashboard xanh, module bị skip | Incomplete scan, task không chạy, report cũ |
| Kết quả thay đổi giữa hai lần chạy | Lúc có, lúc mất | Cache, snapshot dependency, nondeterminism, concurrency |
| Build thành công nhưng analyzer fail | Compile pass, static scan error | Scanner runtime, parser, classfile, plugin/config |

Không vội gắn nhãn FP hoặc FN. Trước hết xác định **hai kết quả có thật sự nói về cùng input và cùng phạm vi hay không**.

### 2.1. Phân biệt ba loại kết quả

- **Finding khác nhau:** scanner thực sự tạo tập cảnh báo khác nhau.
- **Analysis coverage khác nhau:** một môi trường không đọc hoặc không phân tích một phần đầu vào.
- **Presentation/policy khác nhau:** raw findings tương đương nhưng IDE, report server, baseline hoặc quality gate hiển thị khác.

Ba trường hợp này cần cách điều tra khác nhau. Ví dụ dashboard không hiển thị issue có thể do baseline suppress, dù raw scanner report vẫn có finding.

## 3. Mô hình so sánh: cùng input và cùng semantics

Có thể biểu diễn một lần phân tích như sau:

\[
Result = Analyze(Input, Tool, Rules, Models, Config, Environment, Scope)
\]

Trong đó:

- **Input:** source, bytecode, generated source và artifact;
- **Tool:** analyzer engine, plugin, parser và integration;
- **Rules:** rule pack, query pack, enabled rules và parameters;
- **Models:** source/sink/sanitizer, nullness, ownership và library summaries;
- **Config:** build profiles, exclusions, suppressions, baseline và budgets;
- **Environment:** JDK, OS, locale, environment variables và runner;
- **Scope:** modules, source sets, classpath, entry points và analysis mode.

Nếu một thành phần thay đổi, kết quả có thể thay đổi hợp lệ. Vì vậy câu hỏi đầu tiên không phải “tool nào sai?” mà là **“đầu vào và điều kiện của hai lần chạy khác nhau ở đâu?”**

### 3.1. Ma trận provenance tối thiểu

Với mỗi run, lưu:

| Trường | Ví dụ |
| --- | --- |
| Run ID | ci-4821 hoặc local-2026-12-14-a |
| Git revision | Commit SHA |
| Working tree | Clean/dirty và danh sách thay đổi |
| Artifact | JAR/WAR digest nếu scan bytecode |
| JDK runtime | JDK khởi chạy build/analyzer |
| Compiler toolchain | JDK/compiler thực sự compile source |
| Java target | --release, source/target hoặc classfile version |
| Build | Maven/Gradle version, wrapper và profiles |
| Dependencies | Resolved versions/digests, classpath/module path |
| Generated code | Processor version/options và output identity |
| Analyzer | Engine, plugin và integration version |
| Rules/models | Rule pack, enabled rules, custom models |
| Config | Config digest, exclusions, suppressions, baseline |
| Analysis mode | IDE/incremental/full/deep, cache state |
| Scope | Modules, source sets, files/classes |
| Completeness | Parsed, skipped, unresolved, timeout, unknown |
| Report | Format/schema, output path, importer version |

Không phải mọi công cụ đều cung cấp đủ trường. Ghi rõ trường nào không có, thay vì tự suy đoán.

## 4. Thu thập bằng chứng trước khi thay đổi môi trường

Một lỗi điều tra thường gặp là lập tức xóa cache, nâng JDK, reimport IDE và đổi config cùng lúc. Sau đó kết quả thay đổi nhưng không biết nguyên nhân.

Trước khi sửa, hãy lưu:
- Finding ID/rule ID, message, location và trace;
- Screenshot hoặc IDE inspection details nếu cần;
- Raw report của local và CI;
- CI log quanh task analyzer;
- Commit SHA và trạng thái working tree;
- Tool/rule/config versions;
- Danh sách module/source set được scan;
- Skipped/unresolved/timeout messages;
- Cache hit/miss và baseline/suppression state.

**Giữ lại report cũ trước khi chạy lại.** Nếu xóa cache hoặc ghi đè report ngay, bằng chứng so sánh có thể mất.

### 4.1. Không chỉ chụp dashboard

Dashboard có thể gộp duplicate, chỉ hiển thị new findings, ẩn suppressed/baseline findings, hiển thị kết quả scan trước, chưa import report mới hoặc chỉ hiển thị một project/module.

Raw report và execution log là bằng chứng cần thiết để biết scanner đã tạo kết quả gì.

## 5. Kiểm tra source revision và working tree

Hai máy cùng branch name không có nghĩa cùng source. Branch có thể trỏ tới commit khác; local có uncommitted changes; CI checkout merge commit hoặc commit của pull request.

Các lệnh Git tham khảo:

```text
git rev-parse HEAD
git status --short
git diff --stat
git diff
git branch --show-current
git log -1 --oneline
```

Diễn giải:
- `git rev-parse HEAD`: xác định commit hiện tại;
- `git status --short`: phát hiện file đã sửa/chưa được track;
- `git diff`: xem thay đổi chưa commit;
- `git log -1`: kiểm tra commit mới nhất.

Trong CI, xem checkout strategy: commit branch, merge commit hay synthetic revision. Với pull request, source có thể gồm thay đổi của target branch tại thời điểm job chạy.

### 5.1. Generated files có thể làm source thực tế khác

Nếu local có generated source chưa commit hoặc CI sinh lại từ processor khác phiên bản, hai lần phân tích có thể đọc code khác nhau dù Git SHA giống nhau.

Ghi rõ:
- Generated source có được commit không;
- Task nào tạo chúng;
- Processor version/options;
- Schema/config đầu vào;
- Output có được clean/regenerate không;
- Analyzer chạy trước hay sau generation task.

## 6. JDK chạy analyzer và JDK compile có thể khác nhau

Java project thường có nhiều khái niệm JDK:
1. JDK chạy IDE;
2. JDK chạy Maven/Gradle;
3. Java toolchain dùng để compile;
4. Java target/source compatibility;
5. JDK dùng để chạy ứng dụng;
6. JDK runtime được analyzer hỗ trợ.

Chúng có thể khác nhau. `java -version` trong terminal không nhất thiết là JDK mà IDE hoặc Gradle daemon đang dùng.

### 6.1. Các lệnh kiểm tra cơ bản

```text
java -version
javac -version
mvn -version
./mvnw -version
./gradlew --version
```

Trên Windows, wrapper thường được gọi bằng `mvnw.cmd` hoặc `gradlew.bat`. Dùng đúng wrapper của repository để giảm khác biệt phiên bản build tool.

### 6.2. Java target không đồng nghĩa JDK chạy build

Ví dụ:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

Build có thể chạy trên JDK 21 nhưng compile với release 17. Analyzer source mode, bytecode mode và IDE language level cần tương thích với target thực tế.

Với Gradle, Java toolchain có thể chọn compiler khác JDK chạy Gradle:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

Đây là cấu hình minh họa. Kiểm tra cấu hình thật và log toolchain resolution, không suy ra compiler từ `java -version` đơn lẻ.

### 6.3. Vì sao JDK khác có thể đổi findings?

- Parser hỗ trợ cú pháp khác;
- Compiler tạo bytecode khác;
- API platform classes khác;
- Preview features hoặc `--release` khác;
- Annotation processors chạy trên JDK khác;
- Analyzer dùng classpath của JDK khác;
- Rule dựa vào API contract thay đổi theo Java version.

Nếu IDE dùng language level 21 nhưng CI compile release 17, một inspection có thể hiểu source khác hoặc nhận diện API khác.

## 7. Maven và Gradle: kiểm tra build model thực tế

IDE có thể tự import Maven/Gradle project model. Nếu sync chưa hoàn tất hoặc import thất bại, IDE có thể dùng classpath cũ hoặc source roots không đúng.

### 7.1. Maven

Kiểm tra:

```text
./mvnw -version
./mvnw help:active-profiles
./mvnw help:effective-pom
./mvnw -q -DskipTests dependency:tree
./mvnw clean verify
```

Tùy repository, có thể dùng `mvnw.cmd` trên Windows.

Các điểm cần so:
- Maven wrapper version;
- Active profiles;
- Effective POM;
- Dependency tree;
- Plugin versions và executions;
- Compiler release/source/target;
- Multi-module reactor selection;
- Analyzer goal và lifecycle phase.

Một plugin chỉ chạy ở profile `quality` có thể không chạy khi local dùng profile mặc định. Ngược lại, IDE plugin có thể bật inspection riêng không có trong Maven build.

### 7.2. Gradle

Kiểm tra:

```text
./gradlew --version
./gradlew tasks --all
./gradlew dependencies
./gradlew buildEnvironment
./gradlew clean check --info
```

Trên Windows, dùng `gradlew.bat`.

Các điểm cần so:
- Wrapper/Gradle version;
- Plugin resolution;
- Applied plugins và task graph;
- Active properties/variants;
- Java toolchain;
- Source sets;
- Dependency configurations;
- Analyzer task inputs/outputs;
- `UP-TO-DATE`, `FROM-CACHE`, `SKIPPED` và task execution.

`tasks --all` cho biết task hiện diện, nhưng chưa chứng minh task được thực thi trong run. Xem task graph và log thực tế.

### 7.3. Build task và IDE inspection là hai đường chạy khác nhau

IDE có thể gọi analyzer engine trực tiếp, dùng project model đã import hoặc chỉ dùng inspection engine riêng. Build plugin có thể phân tích bytecode sau compile. Hai đường chạy có thể có:
- Rule sets khác nhau;
- Scope khác nhau;
- Classpath khác nhau;
- Cache khác nhau;
- Severity mapping khác nhau;
- Report formats khác nhau.

Hãy ghi rõ tên task/inspection và tool version cho mỗi đường chạy.

## 8. Classpath, module path và dependency resolution

Thiếu dependency hoặc resolve nhầm phiên bản có thể làm type resolution, call graph và method summaries khác nhau.

### 8.1. Những khác biệt cần kiểm tra

- Direct/transitive dependency versions;
- Dependency exclusions;
- Maven profiles hoặc Gradle variants;
- Dependency substitution/constraints;
- Snapshot/changing modules;
- Local repository khác remote repository;
- Duplicate classes trong nhiều JAR;
- Classpath order;
- Module path và module descriptors;
- Test/runtime/compile classpaths;
- Internal JAR được build từ source khác.

### 8.2. Cùng coordinate không luôn là cùng bytes

Artifact nội bộ có thể bị publish lại dưới cùng version hoặc snapshot thay đổi. Nếu local dùng JAR cũ và CI resolve JAR mới, findings có thể khác.

Khi cần điều tra sâu, ghi:
- Resolved coordinates;
- Artifact file path;
- SHA-256 digest;
- Repository source;
- Timestamp/version metadata;
- Ordered classpath/module path nếu resolver phụ thuộc thứ tự.

### 8.3. Thiếu dependency không phải bằng chứng code an toàn

Ví dụ caller:

```java
static int displayLength(NameProvider provider) {
    return provider.displayName().length();
}
```

Nếu `NameProvider` implementation hoặc method summary không resolve được, analyzer có thể không biết return có null hay không. Không được diễn giải “không có warning” thành “non-null đã được chứng minh”.

Kết quả cần thể hiện unresolved call, unknown state hoặc coverage gap tùy công cụ.

## 9. Generated source và annotation processors

IDE có thể tạo hoặc index generated source khác thời điểm build. Annotation processor có thể đọc annotation, schema, file config và options để sinh code.

### 9.1. Các nguyên nhân lệch

- IDE chưa chạy annotation processing;
- Generated source folder chưa được đánh dấu source root;
- Processor version khác local/CI;
- Processor options khác;
- Schema/config thay đổi;
- CI clean build sinh output mới, local dùng output cũ;
- Analyzer chạy trước generation task;
- Generated code bị exclude ở một môi trường.

### 9.2. Kiểm tra đúng thứ tự

1. Xác định task tạo source/class;
2. Kiểm tra processor version và options;
3. Xác minh generated output tồn tại;
4. So digest/nội dung output giữa môi trường;
5. Xác minh analyzer chạy sau generation;
6. Kiểm tra generated source có thuộc scan scope không.

Không so sánh finding line numbers trước khi xác nhận cùng generated output.

### 9.3. Ví dụ generated accessor

Giả sử processor sinh getter:

```java
final class CustomerRecord {
    // Processor generates:
    // String getDisplayName()
}
```

Nếu IDE có generated source index nhưng CI scanner chỉ đọc source trước generation, dataflow qua getter có thể được model khác. Một bên thấy method body; bên kia chỉ thấy symbol hoặc external summary.

## 10. Cấu hình analyzer và rule profile

Một nguyên nhân phổ biến là các môi trường bật rule khác nhau.

### 10.1. Các thành phần cần so

- Analyzer engine version;
- IDE plugin/build plugin version;
- Rule pack/query pack version;
- Enabled/disabled rule IDs;
- Rule parameters;
- Severity mapping;
- Source/sink/sanitizer models;
- Nullness/ownership annotations;
- Custom library summaries;
- Exclusions/include filters;
- Suppressions;
- Baseline;
- Timeout/path-depth/memory budgets.

### 10.2. Config file có thể được override

Một config repository có thể bị override bởi IDE user settings, environment variables, Maven profiles, Gradle properties, CI variables, command-line flags hoặc organization/server policy.

Hãy ghi **effective configuration** nếu công cụ cung cấp, không chỉ path của config file.

### 10.3. Rule ID có thể cùng tên nhưng semantics khác

Hai phiên bản rule pack có thể thay đổi source/sink definitions, sanitizer model, path sensitivity, severity, fingerprinting hoặc false-positive handling.

Vì vậy cần version hóa cả engine lẫn rules/models. “Cùng rule ID” không đảm bảo cùng predicate.

## 11. IDE: project model, index và incremental analysis

IDE ưu tiên feedback nhanh khi developer đang gõ. Để làm điều đó, nó thường giữ index, symbol cache và trạng thái phân tích tăng dần.

### 11.1. Các nguyên nhân IDE lệch

- Project chưa sync/import hoàn chỉnh;
- Module/source roots bị nhận diện sai;
- Dependency download chưa xong;
- Generated source chưa được refresh;
- IDE dùng JDK/language level khác;
- Inspection profile khác team profile;
- File đang ở trạng thái unsaved;
- Local changes chưa commit;
- Index/cache cũ;
- Analyzer chạy incremental với scope hẹp;
- Inspection bị disable hoặc severity bị đổi.

### 11.2. Kiểm tra trước khi invalidate IDE cache

- Xác nhận file đã save;
- Xác nhận project sync thành công;
- Xác nhận module/source root;
- Kiểm tra JDK và language level;
- Kiểm tra dependencies đã resolve;
- Kiểm tra generated source;
- Xem inspection/rule profile;
- Chạy build task tương ứng từ terminal để có baseline.

Chỉ invalidate/rebuild IDE indexes theo hướng dẫn của IDE sau khi đã lưu evidence và xác định đây là vấn đề index. Không dùng thao tác này như bước đầu tiên cho mọi mismatch.

### 11.3. IDE warning không tự chứng minh CI scan có cùng rule

IDE inspection có thể là một rule khác tên gần giống. Hãy lấy rule ID, description và plugin version. Nếu không có rule ID tương ứng trong CI, có thể đây là khác biệt về sản phẩm/inspection chứ không phải scanner “bỏ sót”.

## 12. Local và CI: môi trường build khác nhau

CI thường chạy trong container/runner sạch, có workspace mới, cache restore riêng và biến môi trường riêng. Máy cá nhân có thể có local repository, daemon, IDE state và credentials khác.

### 12.1. Environment variables và profiles

Các biến có thể ảnh hưởng:
- Build profiles;
- Feature flags;
- Source generation;
- Dependency repositories;
- Analyzer server endpoint;
- Rule/model path;
- Timeout/budget;
- Locale/timezone;
- Proxy/certificate configuration.

Không log secrets. Chỉ ghi tên biến, có/không, giá trị không nhạy cảm hoặc version/identifier an toàn.

### 12.2. OS và filesystem

Windows/macOS/Linux có thể khác:
- Path separator và case sensitivity;
- File permissions;
- Symlink behavior;
- Line endings;
- Locale;
- Native parser/dependency;
- Shell quoting;
- Path mapping trong report.

Ví dụ file `Config.java` và `config.java` có thể va chạm trên filesystem phân biệt chữ hoa/thường và filesystem không phân biệt. Một build có thể resolve khác nhau.

### 12.3. CI checkout và workspace

Kiểm tra:
- Checkout commit/merge ref;
- Submodules;
- Sparse checkout;
- LFS files;
- Generated artifacts được restore;
- Workspace dirty từ job trước;
- Concurrent jobs chia sẻ cache/workspace;
- Artifact được scan có đúng artifact được publish/deploy không.

## 13. Cache và incremental scan

Cache có thể nằm ở nhiều lớp:
- IDE index/cache;
- Compiler/incremental build state;
- Maven/Gradle build cache;
- Analyzer intermediate cache;
- Finding/report cache;
- Remote cache;
- Server-side issue database.

### 13.1. Stale cache tạo hai kiểu sai lệch

- **False negative:** callee đổi nhưng caller summary cũ được tái sử dụng;
- **False positive:** code đã sửa nhưng finding/report cũ vẫn được hiển thị.

### 13.2. Vì sao `clean` chưa xóa mọi cache?

`clean` có thể xóa project build outputs nhưng không nhất thiết xóa user-level build cache, Maven local repository, analyzer cache, IDE indexes, remote cache, server-side issue database hoặc CI cache restored theo key.

Xác định cache layer trước khi xóa. Lưu run ID, key, artifact digest và report cũ để có bằng chứng.

### 13.3. So sánh incremental với full scan

Để điều tra:
1. Giữ cùng source/artifact;
2. Giữ cùng tool/rule/model/config;
3. Ghi rõ cache state;
4. Chạy incremental;
5. Chạy full hoặc bypass cache theo cơ chế được hỗ trợ;
6. So raw findings, traces, completeness và skipped counts.

Nếu full và incremental khác nhau, kiểm tra dependency invalidation, generated outputs, global call graph và model changes.

## 14. Baseline, suppression và report importer

Raw scanner findings có thể giống nhau nhưng dashboard hoặc CI gate khác nhau.

### 14.1. Baseline và suppression

Một finding có thể bị suppress trong IDE, ghi trong baseline, đánh dấu existing, loại bởi path filter, ẩn bởi policy server hoặc gộp với issue khác.

Ghi riêng raw, suppressed, existing/baseline và new findings.

### 14.2. Report importer

Một report có thể không được import do:
- Schema/version không hỗ trợ;
- Path mapping sai;
- Artifact/job ID mismatch;
- File rỗng hoặc bị truncate;
- Import step không chạy;
- Dashboard đọc nhầm project/branch;
- Report được tạo sau khi gate đã đánh giá;
- Duplicate fingerprint mapping khác.

Kiểm tra raw report trước khi kết luận scanner không phát hiện.

### 14.3. Exit code và gate status

Build pass có thể chỉ nghĩa analyzer task không chạy, task được skip, gate chỉ chặn một số severity, existing findings được baseline, report import thất bại nhưng không fail build hoặc partial scan không được cấu hình fail closed.

Đọc task execution, analyzer status và gate policy cùng nhau.

## 15. Finding location khác nhau: line mapping và artifact identity

Một finding cùng semantics có thể hiện ở line khác do source revision khác, generated code khác, compiler/debug metadata khác, formatter/refactor, source-to-bytecode mapping, path normalization, file copy/symlink hoặc report importer map path sai.

Không kết luận hai finding là khác nhau chỉ vì line khác. So:
- Rule ID;
- Method/symbol;
- Operation/sink;
- Source/trace;
- Fingerprint;
- Artifact/source digest;
- Relevant code snippet.

Ngược lại, cùng line number không chứng minh cùng finding nếu file/revision khác.

## 16. Quy trình điều tra có thứ tự

Dùng quy trình sau để tránh thay đổi nhiều biến cùng lúc.

1. **Mô tả mismatch:** môi trường nào báo gì, rule ID, file/method/location, run ID và thời điểm.
2. **Giữ evidence:** raw reports, logs, commit, working tree, artifact digest và tool/config metadata.
3. **So revision:** cùng commit, local changes, merge ref và generated source.
4. **So toolchain:** JDK chạy analyzer, compiler toolchain, Java target, Maven/Gradle wrapper và OS.
5. **So project model:** active profiles, modules, source sets, dependencies, classpath/module path và annotation processors.
6. **So analyzer configuration:** engine, plugin, rule pack, enabled rules, models, exclusions, suppressions, budgets và mode.
7. **So coverage/completeness:** skipped, unresolved, unsupported, timeout, partial reports và modules đã scan.
8. **So cache và report pipeline:** hit/miss, baseline, issue database, importer và gate policy.
9. **Tái hiện tối thiểu:** chạy một module/fixture nhỏ với cùng inputs, sau đó thay đổi từng biến một.
10. **Xác nhận nguyên nhân và sửa:** chạy lại môi trường liên quan và xác nhận raw report, completeness và gate.

Không đổi JDK, rule profile, cache và source cùng lúc. Nếu làm vậy, ta không biết thay đổi nào đã giải quyết mismatch.

## 17. Ma trận chẩn đoán nhanh

| Triệu chứng | Kiểm tra đầu tiên | Bằng chứng cần tìm |
| --- | --- | --- |
| IDE báo, CI không báo | Rule ID và inspection profile | IDE inspection vs CI rule IDs |
| Local báo, CI không báo | Git dirty state và effective config | Commit, config digest, enabled rules |
| CI báo thêm | CI scope/full scan và dependency graph | Module list, unresolved calls, trace |
| CI báo ít bất thường | Task execution và completeness | Skipped task/module, timeout, report size |
| Line number lệch | Revision/generated source/path mapping | Source digest, generated output, artifact |
| Kết quả lúc có lúc không | Cache, snapshot dependencies, nondeterminism | Cache key, artifact digest, repeated runs |
| IDE mất warning sau sync | Project model/index và rule profile | Sync logs, source roots, JDK |
| Build pass nhưng dashboard trống | Report generation/import | File existence/size, importer log |
| Dashboard có finding cũ | Baseline/issue database | Raw latest report vs stored issue |
| Chỉ một module lệch | Module-specific profile/dependency | Effective POM/Gradle task inputs |
| Bytecode mode lệch source mode | Compiler target và post-processing | Classfile version/digest |
| PR khác main branch | Merge ref và target commit | Checkout SHA, merge-base |

## 18. Ví dụ điều tra: SQL injection chỉ xuất hiện trên CI

Tình huống:
- IDE không báo;
- Local Maven scan không báo;
- CI báo SQL injection tại repository;
- Trace bắt đầu từ request parameter và đi qua service/helper.

### 18.1. Các giả thuyết

1. CI dùng rule pack mới hơn;
2. Local không bật HTTP source model;
3. IDE chỉ chạy file-level inspection;
4. Local không build module service nên thiếu caller;
5. Local dùng cache summary cũ;
6. CI quét full multi-module, local chỉ quét một module.

### 18.2. Điều tra

- So commit và working tree;
- So engine/rule/model versions;
- Kiểm tra HTTP source và JDBC sink models;
- Xem Maven profiles và module selection;
- Kiểm tra dependency tree/classpath;
- Xem local unresolved calls và cache hits;
- Chạy local full scan cùng scope;
- So trace và raw reports.

Nếu local full scan với đúng rule/model và dependency graph cũng tạo finding, khác biệt ban đầu là **scope/config/cache**, không phải lỗi CI. Nếu chỉ CI tạo finding do model mới, cần xác minh model đúng API và cập nhật cấu hình thống nhất.

## 19. Ví dụ điều tra: IDE báo NPE nhưng CI không báo

Tình huống:
- IDE gạch chân `displayName.length()`;
- Local và CI build scan không báo.

```java
static int displayLength(Map<String, String> values) {
    String displayName = values.get("displayName");
    return displayName.length();
}
```

### 19.1. Các giả thuyết

- IDE bật inspection nullness tích hợp;
- CI không bật rule null dereference;
- CI dùng annotation/model coi map value non-null sai;
- CI exclude method/module;
- IDE dùng unsaved change;
- CI scanner chỉ phân tích bytecode khác với source đang mở;
- Report importer không nhận finding.

### 19.2. Điều tra

- Lưu IDE rule ID và inspection description;
- Kiểm tra source đã save và commit;
- Xác minh `Map.get` contract/model;
- Xem CI enabled rule IDs;
- Xác nhận method/module nằm trong scan scope;
- Xem raw report trước importer;
- Kiểm tra có suppression/baseline hay không.

Không mặc định IDE đúng hoặc CI đúng. Chứng minh trạng thái có thể null tại dereference bằng Java API contract và path/dataflow.

## 20. Ví dụ điều tra: CI không báo vì analyzer task bị skip

Log Gradle có thể cho thấy task `staticAnalysis` ở trạng thái `SKIPPED` hoặc `UP-TO-DATE`/`FROM-CACHE`.

Phải phân biệt:
- Task không có trong task graph;
- Task bị skip do condition;
- Task output được xem là up-to-date;
- Output được restore từ cache;
- Analyzer thực sự chạy nhưng không có finding.

Kiểm tra task graph, input/output declarations, log `--info`, output file identity và scan metadata. Nếu task không chạy và không có output hợp lệ cho revision hiện tại, gate không được xem report cũ là scan mới.

## 21. Cách tạo một run đối chứng có thể tái hiện

Một run đối chứng nên có manifest đơn giản:

```text
run_id:
git_commit:
working_tree_clean:
artifact_sha256:
jdk_runtime:
compiler_toolchain:
java_release:
build_tool_version:
active_profiles:
resolved_dependency_manifest:
analyzer_version:
rule_pack_version:
model_version:
config_digest:
enabled_rules:
exclusions:
analysis_scope:
analysis_mode:
cache_state:
scan_status:
modules_total:
modules_analyzed:
modules_skipped:
unresolved_calls:
timeouts:
report_path:
report_digest:
```

Manifest có thể là YAML/JSON trong CI artifact hoặc metadata của scan system. Không ghi secrets/token vào manifest.

### 21.1. Re-run phải giữ input ổn định

Khi so local và CI:
- Dùng cùng commit;
- Resolve dependencies có kiểm soát;
- Dùng cùng build profiles;
- Dùng cùng generated outputs hoặc cùng generation inputs;
- Dùng cùng engine/rules/models;
- Dùng cùng scope;
- Ghi rõ cache state;
- Chạy đủ lâu để hoàn tất và giữ report.

Nếu không thể giữ một biến giống nhau, ghi khác biệt và giải thích tác động.

## 22. Chuẩn hóa developer workflow

Để giảm mismatch lặp lại, tổ chức nên có một lệnh/entry point chuẩn mà developer và CI cùng dùng.

### 22.1. Dùng wrapper và config trong repository

- Commit Maven/Gradle wrapper;
- Khóa plugin/analyzer versions;
- Đặt config/rule profile được quản lý cùng code;
- Khai báo Java toolchain;
- Version hóa custom models;
- Xác định generated source tasks;
- Có task local dễ gọi;
- Xuất report cùng schema/provenance.

### 22.2. IDE dùng cùng rule policy

Nếu IDE hỗ trợ import/share inspection profile, dùng cấu hình team-managed. Nếu không, tài liệu hóa rule chỉ có trong IDE, rule chỉ chạy trong build/CI, severity mapping và khi nào local result chỉ là feedback tăng dần.

### 22.3. Một task chuẩn cho local và CI

Ví dụ minh họa:

```text
./mvnw verify
./gradlew check
```

Lệnh chuẩn phải được xác định theo build thực tế của repository. Không mặc định mọi analyzer chạy ở `verify` hoặc `check`; xác minh task/goal và log.

### 22.4. PR và release có thể có scope khác nhau

PR có thể chạy incremental/affected modules để feedback nhanh; release chạy full/deep trên final artifact. Cần ghi rõ khác biệt và tránh so trực tiếp số findings mà không xét scope.

## 23. Khi nào cần invalidate cache hoặc reimport IDE?

Chỉ làm sau khi đã xác định hoặc nghi ngờ cụ thể cache/project model là nguyên nhân.

### 23.1. Khi nên reimport/sync project

- Dependency tree thay đổi;
- Build profiles/toolchain thay đổi;
- Source roots/module structure đổi;
- Generated source roots thay đổi;
- IDE project model không khớp build.

### 23.2. Khi nên invalidate analysis cache

- Analyzer/rule/model version đổi;
- Dependency artifact/classpath đổi;
- Generated source đổi;
- Cache key thiếu semantic input;
- Incremental và full scan khác nhau;
- Có bằng chứng stale summary/finding.

### 23.3. Sau khi invalidate

- Chạy lại đúng scope;
- Ghi cache bypass/cold run;
- So raw report và completeness;
- Xác minh findings mới/cũ;
- Giữ evidence trước/sau.

Invalidate cache không sửa được rule profile sai, source model thiếu, scope exclude hoặc report importer lỗi.

## 24. Quy tắc an toàn khi xử lý mismatch

- Không coi “0 finding” là clean nếu scan incomplete.
- Không gộp unknown/skipped thành TN.
- Không xóa raw report trước khi lưu evidence.
- Không thay nhiều biến môi trường trong cùng một lần thử.
- Không dùng baseline khác nhau để so công cụ/môi trường.
- Không đưa secrets vào logs hoặc manifests.
- Không bỏ qua unresolved calls nếu flow security đi qua chúng.
- Không coi IDE inspection và CI rule là cùng một rule khi chưa đối chiếu ID/semantics.
- Không dùng local dependency cache làm bằng chứng dependency giống CI.
- Không gate release bằng report cũ hoặc artifact digest không khớp.

## 25. Bài tập thực hành

### Bài 1 — IDE báo, CI không báo

IDE phát hiện possible NPE tại `map.get(key).length()`, CI không có finding. Liệt kê sáu giả thuyết và thứ tự kiểm tra.

### Bài 2 — Local báo, CI không báo

Local có SQL injection finding, CI không có. Local working tree có một file config chưa commit. Vì sao đây là dữ kiện quan trọng? Cần so gì?

### Bài 3 — JDK khác nhau

IDE chạy JDK 21, Gradle daemon chạy JDK 17, compiler toolchain target 17. Những JDK nào cần ghi? Có thể kết luận analyzer chạy JDK 17 từ target không?

### Bài 4 — Java release

Maven local dùng `--release 17`, CI dùng source/target 21. Nêu các khác biệt có thể ảnh hưởng compile và analysis.

### Bài 5 — Missing dependency

Local scan không resolve được implementation của service; CI resolve được. Vì sao không có finding local không phải TN? Nên ghi trạng thái nào?

### Bài 6 — Generated source

IDE thấy generated mapper, CI scan chạy trước task generation. Vì sao kết quả có thể khác? Nêu thứ tự task đúng.

### Bài 7 — Rule profile

IDE có rule nullness bật, CI profile chỉ bật security rules. Làm sao xác minh mismatch mà không kết luận engine có bug?

### Bài 8 — Cache stale

Callee đổi return từ non-null sang nullable; incremental IDE không cập nhật finding nhưng full CI có. Nêu dependency/invalidation cần kiểm tra.

### Bài 9 — Baseline

Raw report CI có 4 findings, dashboard chỉ hiển thị 1 new finding. Điều gì có thể giải thích 3 finding còn lại? Cần giữ những số liệu nào?

### Bài 10 — Task skip

CI pass nhưng log cho biết analyzer task `SKIPPED`. Có thể xem đây là scan sạch không? Cần kiểm tra task graph và gate ra sao?

### Bài 11 — Report importer

Raw report có finding nhưng dashboard không hiển thị. Nêu các nguyên nhân ở importer/path mapping/schema/project identity.

### Bài 12 — Line number khác

IDE và CI báo cùng rule/method nhưng lệch 5 dòng. Nêu ít nhất bốn nguyên nhân và cách so finding identity.

### Bài 13 — CI không ổn định

Cùng commit chạy hai lần cho số findings khác nhau. Kiểm tra cache, snapshot dependencies, generated outputs, concurrency và budgets như thế nào?

### Bài 14 — Windows và Linux

Local Windows không báo path issue, CI Linux báo. Nêu các khác biệt filesystem/path semantics có thể liên quan.

### Bài 15 — Full và incremental

Incremental scan không báo SQL injection nhưng full scan báo. Hãy viết kế hoạch tái hiện với cùng artifact và cache bypass.

### Bài 16 — IDE index cũ

Sau khi dependency đổi, IDE vẫn báo method không tồn tại. Build terminal thành công. Những bước nào xác minh project model/index trước khi invalidate cache?

### Bài 17 — Analyzer runtime vs compiler

Build dùng JDK 21, compiler toolchain 17, analyzer chạy trong daemon 21. Cần ghi các version nào và vì sao?

### Bài 18 — Incomplete scan

CI report có 0 findings nhưng ghi 3 unresolved calls, 2 skipped modules và timeout. Có thể đưa kết quả vào release gate như clean không? Giải thích.

### Bài 19 — So sánh local/CI có công bằng?

Local dùng analyzer 5.2, CI dùng 5.4 và rule pack khác. Có thể so finding count không? Cần chạy lại thế nào?

### Bài 20 — Viết runbook mismatch

Thiết kế runbook cho tình huống “developer local sạch nhưng CI báo critical finding”. Nêu evidence phải thu, thứ tự kiểm tra, tiêu chí FP/FN/unknown và điều kiện kết thúc.

## 26. Gợi ý đáp án và lập luận

- **Bài 1:** Giả thuyết gồm rule/profile khác, source revision/unsaved changes, IDE project model, classpath, cache/index, CI scope/skip, report importer/baseline. Bắt đầu bằng rule ID, commit/working tree, enabled rules, scope và raw report.
- **Bài 2:** File config chưa commit có thể bật rule/model/exclusion hoặc thay build profile. Ghi diff, config digest, active profiles và chạy CI-equivalent command trên đúng revision.
- **Bài 3:** Ghi IDE runtime, Gradle daemon runtime, compiler toolchain và Java release/target. Target 17 không chứng minh analyzer process chạy JDK 17.
- **Bài 4:** API platform, language features, classfile output và symbol resolution có thể khác; source/target không hoàn toàn tương đương --release vì --release ràng buộc API platform phù hợp target.
- **Bài 5:** Call graph/dataflow thiếu implementation, nên coverage không đầy đủ. Ghi unresolved/unknown, không gắn TN.
- **Bài 6:** IDE có generated output nhưng CI scan trước generation hoặc thiếu source root. Generation phải hoàn tất trước task analyzer và output được đưa vào scan scope.
- **Bài 7:** Đối chiếu rule IDs/profile effective config. Kết quả khác do rule không được bật, không nhất thiết do engine bug.
- **Bài 8:** Invalidate callee summary, reverse dependents/caller findings; kiểm tra IDE incremental dependency graph và cache key có chứa summary digest.
- **Bài 9:** Baseline/existing, suppression, duplicate grouping hoặc project/branch view. Giữ raw=4, new=1, suppressed/existing=3 cùng rule IDs/fingerprints.
- **Bài 10:** Không. Xác nhận task có trong graph, lý do skip, output có phải từ run hiện tại và gate có yêu cầu complete scan không.
- **Bài 11:** Schema không hỗ trợ, path mapping, branch/project identity, importer không chạy, report truncated/empty, artifact/job mismatch hoặc dashboard chưa refresh. Đối chiếu raw report và importer logs.
- **Bài 12:** Revision khác, generated source, formatter, source/bytecode mapping, path mapping, line ending hoặc source map. So rule ID, method, operation, trace và source/artifact digest.
- **Bài 13:** So artifact/dependency digests, snapshot versions, cache key/hit, generated outputs, runner concurrency, analyzer budgets, nondeterminism và report importer. Chạy lặp với cache bypass và inputs khóa.
- **Bài 14:** Case sensitivity, path separator, symlink, canonicalization, drive/UNC path, permission và encoded separator. Xác định rule/property và normalize path theo semantics thực tế.
- **Bài 15:** Cùng source/artifact, dependencies, engine/rule/model/config/scope; lưu cache metadata; chạy full bypass theo cơ chế tool; so summaries, traces, completeness và skipped counts.
- **Bài 16:** Save file, sync/reimport build model, kiểm tra dependency resolution, source roots, JDK, profiles và generated roots. Chỉ invalidate index nếu evidence cho thấy index stale.
- **Bài 17:** Ghi JDK daemon/runtime 21, compiler toolchain 17, target 17, analyzer runtime 21 và analyzer support matrix. Mỗi thành phần có vai trò riêng.
- **Bài 18:** Không. Timeout, unresolved calls và skipped modules khiến scan incomplete; policy cần fail/unknown hoặc bổ sung scan, không đánh dấu clean.
- **Bài 19:** Không so trực tiếp. Chạy lại cùng engine/rule/model/config hoặc ghi rõ migration; so raw findings, normalized IDs, scope và completeness.
- **Bài 20:** Thu raw report/log/provenance; so revision, JDK/toolchain, dependencies, generated code, rules/models/config, scope/cache; tái hiện cùng input; triage TP/FP/unknown bằng witness; sửa root cause; chạy lại local/CI-equivalent và xác nhận complete report/gate.

## 27. Checklist kết thúc điều tra

### A. Input và môi trường

- [ ] Commit và working tree đã được xác minh?
- [ ] Artifact digest/source revision có khớp?
- [ ] JDK runtime, compiler toolchain và Java target đã được tách?
- [ ] Maven/Gradle wrapper, profiles và task graph đã được so?
- [ ] Dependencies/classpath/module path đã được xác minh?
- [ ] Generated source và annotation processors đã được kiểm tra?

### B. Analyzer và phạm vi

- [ ] Engine/plugin/rule pack/model versions khớp hoặc khác biệt đã được giải thích?
- [ ] Enabled rules, parameters và effective config đã được so?
- [ ] Exclusions, suppressions, baseline và budgets đã được kiểm tra?
- [ ] IDE inspection có đúng rule ID/semantics với CI?
- [ ] Modules/source sets/bytecode scope đã được đối chiếu?
- [ ] Skipped/unresolved/unsupported/timeout đã được ghi?

### C. Cache và report

- [ ] Cache layer/key/hit/miss đã được xác định?
- [ ] Incremental/full comparison dùng cùng inputs?
- [ ] Raw reports được lưu trước khi thay đổi?
- [ ] Importer/schema/path mapping đã được kiểm tra?
- [ ] Existing/suppressed/new findings được tách?
- [ ] Report gắn với đúng run, branch và artifact?

### D. Kết luận

- [ ] Root cause được chứng minh bằng evidence?
- [ ] FP/FN/unknown được phân loại đúng?
- [ ] Không coi incomplete/skip là clean?
- [ ] Chỉ thay đổi biến cần thiết để sửa?
- [ ] Run lại và xác nhận kết quả ở môi trường liên quan?
- [ ] Runbook/test regression được cập nhật nếu lỗi có thể tái diễn?

## 28. Tổng kết

- **IDE, local và CI có thể phân tích những input khác nhau**, dù cùng branch hoặc commit.
- **So sánh phải dựa trên provenance**: revision, artifact, JDK/compiler, dependencies, generated code, analyzer/rules/models/config, scope và cache.
- **IDE thường dùng project model và incremental index riêng**; inspection trong IDE có thể khác rule của build/CI.
- **Build pass hoặc dashboard xanh không chứng minh scan complete**. Task có thể bị skip, module có thể unresolved hoặc report importer có thể lỗi.
- **Thiếu dependency, timeout và skipped modules phải được thể hiện là unknown/incomplete**, không biến thành TN hay clean result.
- **Cache, baseline và report importer là các lớp riêng**; raw finding khác với finding được dashboard hiển thị.
- **Điều tra theo từng biến**: lưu evidence, so revision/toolchain/build model/config/scope/cache, tái hiện tối thiểu rồi mới sửa.
- **Runbook chuẩn hóa và wrapper/config dùng chung** giúp developer và CI có kết quả dễ tái hiện hơn.
- **Kết luận tốt dựa trên root cause và bằng chứng**, không dựa vào giả định IDE luôn đúng hoặc CI luôn đúng.

**Thuật ngữ:** IDE inspection, project model, incremental analysis, local build, CI runner, provenance, source revision, artifact digest, JDK runtime, compiler toolchain, Java release, classpath, module path, generated source, annotation processor, rule profile, effective configuration, cache invalidation, baseline, suppression, report importer, incomplete scan, unresolved call, skipped module, false positive, false negative, unknown.

**Định hướng tham khảo:** Đối chiếu tài liệu chính thức của IDE, Maven/Gradle wrapper và analyzer đúng phiên bản đang dùng để xác minh project import, toolchain, task execution, cache, rule configuration, report format và completeness. Dùng Java Language Specification, compiler/toolchain documentation và API contracts để xác minh khác biệt ngữ nghĩa. Các lệnh và ví dụ trong bài là mẫu điều tra; điều chỉnh theo phiên bản/build thực tế của dự án.
