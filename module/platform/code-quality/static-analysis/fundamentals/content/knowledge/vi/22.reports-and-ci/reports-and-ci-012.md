# Giữ lệnh chạy lại và bằng chứng dễ đọc cho người phát triển

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao một cảnh báo phân tích tĩnh Java **không đủ hữu ích** nếu người phát triển không biết cách tái chạy và kiểm tra đường dẫn đến lỗi.
- Thiết kế một finding có các thành phần **rule, vị trí, tác động, đường chứng cứ, điều kiện khả thi, cách xác minh, hướng khắc phục và trạng thái**.
- Ghi lại **lệnh thực sự được CI chạy** cùng commit, JDK, build tool, dependency/classpath, cấu hình analyzer, rule profile, phạm vi quét và artifact để người khác có thể chạy lại.
- Phân biệt **tái lập cảnh báo của analyzer**, **tái hiện lỗi Java runtime** và **đánh giá tác động trên môi trường triển khai**.
- Nhận biết vì sao bản log “0 finding” có thể không đáng tin khi module bị skip, classpath thiếu, scanner timeout hoặc kết quả bị ẩn bởi baseline/suppression.
- Tổ chức báo cáo và artifact CI dễ tra cứu: tóm tắt PR, liên kết tới log/report, định dạng SARIF khi phù hợp, trạng thái quality gate và lý do ngoại lệ.
- Giữ bằng chứng đủ để truy vết nhưng **không làm lộ secret, token, dữ liệu cá nhân hoặc thông tin nội bộ vượt quyền truy cập**.
- Viết một phiếu báo cáo, quy trình điều tra và kiểm thử hồi quy cho một cảnh báo NPE hoặc luồng dữ liệu không tin cậy tới SQL.

Bài thuộc chương **Báo cáo và CI** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Phạm vi mô-đun là nguyên lý phân tích tĩnh mã nguồn và bytecode Java: luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, quy tắc phát hiện lỗi và nguy cơ bảo mật; đọc cảnh báo, nhận diện false positive và sử dụng công cụ trong IDE, build, CI. Mục tiêu của bài này là biến kết quả kỹ thuật thành **thông tin người phát triển có thể dùng để xác minh và sửa lỗi**, không chỉ tạo thêm một con số trên dashboard.

> **Nguyên tắc:** Một finding tốt trả lời được ba câu hỏi: **“Điều gì có thể sai?”, “Tại sao công cụ nghĩ như vậy?” và “Tôi chạy lại/kiểm chứng bằng cách nào?”**. Một báo cáo CI đáng tin còn phải chỉ ra **“chính xác cái gì đã được phân tích, bằng phiên bản và cấu hình nào, và việc quét có hoàn tất hay không?”**.

## 1. Vì sao “file + dòng + severity” chưa đủ?

Giả sử CI hiển thị:

```text
HIGH   Possible null dereference
src/main/java/demo/CustomerFormatter.java:27
```

Đây là một chỉ dẫn ban đầu, nhưng chưa đủ để sửa:

- **Receiver nào** có thể null?
- Giá trị null xuất phát từ **caller hay phương thức khác**?
- Có **điều kiện nhánh** nào loại được đường null không?
- Đây là **đường runtime khả thi** hay một đường do mô hình trừu tượng tạo ra?
- Cảnh báo xuất phát từ **source analyzer hay bytecode analyzer**?
- Có thể chạy lại trên đúng **commit, Java version và rule profile** không?
- Cảnh báo này có phải **finding mới** hay đã được baseline/suppress?
- Nếu sửa, **test hành vi nào** chứng minh vấn đề đã được xử lý?

**Severity** cho biết một cách phân loại mức độ ưu tiên theo công cụ hoặc policy; nó **không tự chứng minh** mức độ tác động thực tế, tính khả đạt của đường lỗi hay khả năng khai thác.

### So sánh hai dạng thông tin

| Báo cáo ít tác dụng | Báo cáo dễ hành động |
|---|---|
| “NPE at line 27” | “`name` có thể null khi `lookupName(id)` không tìm thấy dữ liệu; `name.length()` dereference không có guard” |
| “Run static analysis” | Lưu **lệnh CLI chính xác từ CI**, working directory và các dependency cần thiết |
| “High severity” | Rule ID, phạm vi, lý do và ảnh hưởng dự kiến |
| Không thấy log | Link tới report, log build, trạng thái incomplete và artifact hash |
| “Fix required” | Gợi ý guard/hợp đồng phù hợp và một ca JUnit hồi quy |
| “No findings” | “Scan COMPLETE; đã quét 3 module, có 0 finding theo profile R” |

**Tính dễ đọc** không đồng nghĩa làm ngắn đến mức bỏ mất bằng chứng. Cách tốt là có **một đoạn tóm tắt cho PR** và **bằng chứng kỹ thuật chi tiết có thể mở ra khi cần**.

## 2. Cấu trúc một finding mà người phát triển có thể xử lý

Một hồ sơ finding có thể chia thành ba lớp.

### Lớp A — Tóm tắt có thể đọc trong một phút

1. **Rule và tiêu đề ngắn:** ví dụ `POSSIBLE_NULL_DEREFERENCE`.
2. **Địa chỉ:** repository-relative path, symbol/method, vùng source.
3. **Vấn đề:** receiver có thể null; tài nguyên có thể không được đóng; nguồn không tin cậy tới sink.
4. **Mức bằng chứng:** possible / confirmed / spurious / needs investigation.
5. **Hành động đề xuất:** kiểm tra hợp đồng, sửa null handling hoặc dùng parameter binding.

### Lớp B — Đường dẫn kỹ thuật

- Entry point/caller hoặc source.
- Điều kiện rẽ nhánh và những trạng thái trừu tượng liên quan.
- Các lời gọi xuyên phương thức và phương thức thư viện.
- Đối tượng heap, alias hoặc thông tin receiver.
- Vị trí sink/vi phạm cùng giải thích vì sao đây là sink.
- Giả định hoặc giới hạn mô hình: thiếu callee, reflection, dependency, concurrency, configuration.

### Lớp C — Khả năng tái lập và kiểm toán

- Lệnh analyzer thực tế và working directory.
- Commit/snapshot và trạng thái working tree.
- Source hoặc bytecode/JAR được phân tích.
- JDK, build tool, dependency versions, classpath.
- Analyzer engine, rule profile, query pack, baseline, suppression.
- Scope/mode quét, timeout, exit code và trạng thái COMPLETED/INCOMPLETE.
- Đường truy hồi report/log và checksum khi cần.

**Không nhất thiết nhồi tất cả ba lớp vào một comment PR**. Có thể hiển thị lớp A, liên kết lớp B tới report/SARIF và lớp C tới manifest CI.

## 3. Ví dụ Java: một cảnh báo null dereference qua hai phương thức

Xét chương trình tự chứa:

```java
package demo;

public final class CustomerFormatter {
    private CustomerFormatter() {}

    static String lookupName(boolean found) {
        return found ? "Mai" : null;
    }

    public static int unsafeLength(boolean found) {
        String name = lookupName(found);
        return name.length(); // Có NPE khi found == false.
    }

    public static int safeLength(boolean found) {
        String name = lookupName(found);
        return name == null ? 0 : name.length();
    }
}
```

Ở `unsafeLength(false)`:

```text
CustomerFormatter.unsafeLength(false)
            |
            v
      lookupName(false)
            |
            v
         return null
            |
            v
     name.length()
            |
            v
 NullPointerException
```

Đây là một **phản ví dụ Java cụ thể**: tham số `found=false` làm `lookupName` trả null, rồi `unsafeLength` dereference. Một bộ phân tích liên phương thức có thể phát hiện đường này nếu hiểu giá trị trả về của callee.

Trong `safeLength`, phép kiểm `name == null` loại đường receiver null trước `length()`. Một cảnh báo NPE ở `safeLength` chỉ vì callee có thể trả null là **ứng viên false positive** cần kiểm tra tính khả thi.

### Phiếu finding giàu thông tin

```text
Finding ID: EXAMPLE-NPE-001
Rule: POSSIBLE_NULL_DEREFERENCE (tên rule minh họa)
Primary location:
  src/main/java/demo/CustomerFormatter.java
  CustomerFormatter.unsafeLength(boolean)
  expression: name.length()
Potential defect:
  name can be null when lookupName(found) returns null.
Witness:
  found = false
Interprocedural flow:
  unsafeLength(false) -> lookupName(false)
  -> return null -> name.length()
Java outcome:
  NullPointerException
Confidence:
  Confirmed for the teaching example by direct reasoning.
Remediation:
  Establish the intended null contract, guard or use a
  domain-appropriate fallback; add runtime regression test.
Reproduction:
  See the recorded CI command and test instructions below.
```

**Đây là phiếu mẫu tự soạn**, không phải output của một scanner đã chạy. Rule ID thật và bố cục trace phải lấy từ công cụ được sử dụng.

## 4. Phân biệt ba việc thường cùng bị gọi là “reproduce”

| Mục tiêu | Cần tái tạo cái gì? | Bằng chứng |
|---|---|---|
| **Tái lập phân tích** | Cùng scanner, rule, source/bytecode, phạm vi và cấu hình | Finding xuất hiện/không xuất hiện tương ứng trong report |
| **Tái hiện lỗi runtime** | Một đầu vào và lần chạy Java gây đúng sự cố | Test/exception/output có thể quan sát |
| **Xác minh impact triển khai** | Endpoint, feature flag, quyền, DB, mạng hoặc dịch vụ trong môi trường phù hợp | Integration test, audit/log và cấu hình đã kiểm tra |

Một cảnh báo phân tích tĩnh có thể **tái lập ổn định** nhưng là **false positive** do mô hình quá rộng. Một lỗi race có thể là lỗi thật dù chạy kiểm thử hàng trăm lần chưa gặp đúng lịch. Và một luồng dữ liệu không tin cậy tới sink trong source có thể có **mức độ ảnh hưởng khác nhau** tùy quyền runtime.

### Cụm từ nên dùng khi báo cáo

**Nên:** “Có đường nguồn–đích theo mô hình hiện tại; cần kiểm chứng configuration và feasibility.”

**Không nên:** “Đã exploit thành công” nếu chỉ mới có static path.

**Nên:** “Tái hiện NPE với tham số `found=false` trên bản build đã nêu.”

**Không nên:** “Mọi lần gọi đều crash” nếu chỉ có một đầu vào gây lỗi.

**Nên:** “Analyzer hoàn thành trên ba module và không có finding của rule R.”

**Không nên:** “Ứng dụng không còn bug” chỉ vì report trống.

## 5. Lưu chính xác lệnh đã chạy: đừng chỉ ghi “Gradle scan”

Lệnh chạy lại là **một phần của bằng chứng**. Một mô tả kiểu “chạy static analysis với Gradle” thiếu:

- Root directory/working directory.
- Bản Java/compiler và build wrapper.
- Module/task cụ thể.
- CLI flags và cách chọn profile.
- Các tham số timeout, chế độ full/incremental.
- Dependency hoặc artifact đã được build trước scanner.
- Các biến cấu hình **không nhạy cảm**.
- Bản rule set/profile được nạp.

Ví dụ một dự án **đã cấu hình** plugin SpotBugs và task `:app:spotbugsMain`:

```bash
# Tại repository root, chạy trên môi trường có Gradle Wrapper.
./gradlew --no-daemon clean :app:classes :app:spotbugsMain
```

Lệnh trên là **minh họa**, không phải yêu cầu chạy trong bài học. `spotbugsMain` **chỉ tồn tại nếu plugin/task tương ứng được cấu hình**; nếu dự án dùng công cụ khác, cần dùng đúng invocation của dự án. `clean` giúp giảm nguy cơ quét bytecode cũ, nhưng không tự pin dependency hoặc tool version.

### “Lệnh gợi ý” khác “lệnh đã chạy thật”

Trong báo cáo CI cần phân biệt:

```text
Command executed by CI:
  ./gradlew --no-daemon clean :app:classes :app:spotbugsMain

Command suggested to developer:
  ./gradlew --no-daemon :app:spotbugsMain

Difference:
  The developer's shorter command may reuse build output.
  If results differ, rerun the exact CI command.
```

**Lệnh ngắn tiện dùng chưa chắc tái lập đầy đủ**. Khi phát sinh chênh lệch, ưu tiên invocation **đã được ghi nhận nguyên vẹn** của CI, có kiểm soát working tree và artifact.

## 6. Bản công thức chạy lại phải ghi cả điều kiện trước lệnh

Ví dụ một thẻ hướng dẫn dành cho người phát triển:

```text
REPLAY RECIPE — ví dụ dự án Gradle giả định

Repository: example-java-service
Commit: EXAMPLE_FULL_COMMIT_SHA
Working tree: clean
Working directory: repository root
OS/shell: Linux + bash
Build wrapper: repository gradlew
JDK: EXAMPLE_VENDOR / EXAMPLE_JDK_BUILD
Tool: SpotBugs via configured Gradle plugin
Rule/profile: EXAMPLE_PROFILE_REVISION
Scope: :app main classes
Dependencies: pinned via lock/checksums (if configured)
Command:
  ./gradlew --no-daemon clean :app:classes :app:spotbugsMain
Expected artifacts:
  reports under configured build report directory
Success criteria:
  analyzer completed; report preserved; target finding checked
```

**Toàn bộ giá trị `EXAMPLE_*` là placeholder.** Một công thức đã dùng cho incident thật phải thay chúng bằng dữ liệu đã quan sát tại CI, không để placeholder nhưng ghi “reproducible”.

### Không dùng tên branch để thay commit

`main`, `feature/cleanup` và tag có thể chuyển tới commit khác. Ghi **Git SHA** được chạy:

```bash
git rev-parse HEAD
git status --porcelain=v1 --untracked-files=all
git submodule status
```

Nếu working tree có **bản sửa chưa commit**, cùng `HEAD` không có nghĩa cùng source. Khi bắt buộc phân tích bản sửa local, phải lưu **patch/snapshot có quyền truy hồi phù hợp**, không chỉ `dirty: true`.

Nếu có generated source, file LFS, submodule hoặc artifact từ bên ngoài, một commit đơn lẻ **cũng có thể chưa đủ** để tái tạo đầu vào build.

## 7. Đường dẫn lệnh và tính di động giữa môi trường

Một pipeline có thể chạy trên Linux, trong khi người phát triển dùng Windows. Cần ghi **cả môi trường gốc lẫn cách điều chỉnh hợp lệ**.

Ví dụ trên PowerShell:

```powershell
# Chạy từ repository root trên Windows.
.\gradlew.bat --no-daemon clean :app:classes :app:spotbugsMain

# Ghi thông tin JDK đang dùng.
java -version

# Ghi commit và trạng thái working tree.
git rev-parse HEAD
git status --porcelain=v1 --untracked-files=all
```

Những khác biệt có thể làm kết quả khác:

| Yếu tố | Ảnh hưởng |
|---|---|
| `./gradlew` vs `.\gradlew.bat` | Cú pháp wrapper/shell khác |
| Đường dẫn có khoảng trắng | Cần quote đúng khi truyền CLI |
| Path separator và chữ hoa/thường | Glob/exclude và fingerprint file có thể khác |
| JDK vendor và build | Bytecode/libraries/mô hình Java có thể khác |
| Locale/encoding | Source/metadata và thông báo có thể khác |
| Environment variables | Profile, network, config có thể bị override |
| Network/repository mirror | Phiên bản dependency được tải có thể khác nếu chưa khóa |

**Đừng thay dấu đường dẫn bằng thao tác replace mù** khi viết runbook. Cần bảo đảm câu lệnh trên shell đích có cùng ý nghĩa và các tệp tương ứng tồn tại.

## 8. JDK, dependency và bytecode: snapshot cần có gì?

Một lệnh scanner chỉ tái lập tốt khi **đầu vào phân tích** được giữ tương đương.

### Ba lớp có thể khác nhau

```text
Java source at commit C
        |
        v
Build with JDK A, compiler flags, dependencies D
        |
        v
Class files/JAR artifact H
        |
        v
Analyze with Tool T, Rule Pack R, Config K
        |
        v
Report F
```

Nếu cùng commit C nhưng JDK/compiler hoặc dependency D khác, artifact H có thể khác. Nếu scanner quét **source** thay vì **bytecode**, những input quan trọng vẫn có thể gồm Java language level, generated code, annotation processors và classpath.

### Những thông tin nên lưu

- `java -version` và `javac -version` nếu phù hợp.
- `./gradlew --version` hoặc `./mvnw --version` theo build tool thật.
- Source/target/release Java, toolchain do Gradle/Maven chọn.
- Commit, clean/dirty, source tree và generated source.
- **Resolved dependency graph** sau conflict resolution, không chỉ khai báo direct dependency.
- Runtime/compile/test/analyzer classpath nếu chúng khác nhau.
- Hash JAR hoặc thư mục build output liên quan, bản artifact có thể truy hồi.
- Phiên bản analyzer CLI, build plugin, rule pack, custom models.

### Hash dùng để xác thực, không dùng để tái tạo file từ hư không

Ví dụ trên hệ có `sha256sum`:

```bash
# Chỉ là lệnh minh họa trên artifact thật.
sha256sum build/libs/app.jar
```

PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "build\libs\app.jar"
```

Hash đối chiếu nội dung hai artifact. Nhưng **nếu artifact đã bị xóa và không thể dựng lại**, chỉ một chuỗi hash không cho phép người khác chạy scanner trên binary đó. Muốn tái lập, cần giữ **địa chỉ kho artifact hoặc quy trình build có đủ dữ liệu**.

## 9. Cấu hình analyzer có hiệu lực phải được ghi lại

Một cấu hình có thể đến từ:

```text
Config file in Git
        |
        v
Build plugin defaults
        |
        v
CLI flags / CI variables
        |
        v
Server-side rule profile
        |
        v
Effective scanner configuration
```

Thứ tự ưu tiên cụ thể phụ thuộc sản phẩm. Vì vậy lưu **file cấu hình đã commit** chưa chắc đủ nếu CI còn override hoặc profile phía server đổi.

### Cấu hình nào có thể làm finding biến mất?

| Thay đổi | Hiệu ứng có thể xảy ra |
|---|---|
| Tắt rule `NULL_DEREFERENCE` | Không còn báo ngay cả khi bug vẫn tồn tại |
| Exclude module `:repository` | Không còn thấy source→sink SQL trong repository |
| Đổi nullness default | Bỏ sót hoặc báo thêm đường NPE |
| Giảm interprocedural depth | Không nối được caller đến callee |
| Chọn incremental mode | Phụ thuộc cache/summaries và vùng bị ảnh hưởng |
| Thêm suppression | Raw finding có thể vẫn có nhưng report lọc |
| Thay baseline | Finding mới thành “existing” với gate |
| Timeout ngắn hơn | Một phần phân tích có thể bị bỏ qua |
| Nâng engine/model | Tập cảnh báo đổi dù source không đổi |

**Một finding không xuất hiện** có thể là kết quả đúng hoặc là tác dụng của một thay đổi policy. Khi so sánh hai bản, cần kiểm **effective config + raw report + trạng thái hoàn thành**.

## 10. Phân biệt phạm vi phát hiện và phạm vi báo cáo

Có thể có hai lớp:

1. **Detection scope:** scanner thực sự phân tích module, file, entry point và phương thức nào?
2. **Reporting/gating scope:** cảnh báo nào được hiển thị/chặn trong PR, ví dụ chỉ finding ở mã mới?

Ví dụ:

```text
Full analysis:
  scans :api, :service, :repository

PR changed-code gate:
  shows only findings attributable to changed lines

Raw report:
  one NPE finding in :service

PR summary:
  "No new blocking findings" because its line is unchanged
```

Kết luận **“PR không có finding mới theo gate”** khác hoàn toàn **“scanner không phát hiện lỗi”**.

### Vì sao interprocedural analysis khiến khác biệt rõ hơn?

Một thư viện `:common` sửa hợp đồng trả về từ **non-null** sang **nullable**. Caller trong `:service` không đổi nhưng dereference có thể trở thành nguy hiểm.

Nếu gate chỉ chú ý những dòng trong `:common`, finding tại caller ở `:service` có thể bị ẩn. Muốn xác minh cần biết:

- Analyzer có tính lại summary/call graph liên quan hay không.
- Raw finding có được phát sinh không.
- Baseline và fingerprint có map đúng qua thay đổi không.
- Policy gate được thiết kế để bảo vệ **new code** hay **newly introduced defects across the dependency graph**.

**Trong báo cáo, nên ghi cả “scan coverage” và “display filter”.**

## 11. Log chạy, exit code và trạng thái hoàn thành

Một lệnh kết thúc với exit code 0 **không nhất thiết chứng minh tất cả module đã được quét**. Một số tool vẫn hoàn tất phần có thể phân tích trong khi cảnh báo:

- Module bị skip do thiếu classpath.
- Bytecode không có vì build incremental không compile.
- Parser không hỗ trợ một cấu trúc Java.
- Solver timeout ở một nhóm đường đi.
- Rule engine tắt một rule do lỗi.
- Report bị lọc trước khi được lưu.

Phân biệt các trạng thái:

| Trạng thái | Ý nghĩa | Hành động CI đề xuất |
|---|---|---|
| **COMPLETE** | Phần phân tích được cam kết đã chạy và có report | Đánh giá finding và quality gate |
| **INCOMPLETE** | Có file/rule/đường quan trọng chưa được xử lý | Chặn hoặc yêu cầu xem xét riêng, không coi là an toàn |
| **FAILED** | Build/scanner không chạy hợp lệ | Sửa hạ tầng hoặc config, không ghi “0 finding” |
| **UNKNOWN** | Không thể xác nhận scope/completion | Thu thêm log, không coi là PASS về mặt phát hiện |
| **SKIPPED_BY_POLICY** | Không chạy vì policy chủ đích | Ghi rõ rule/module bị loại và quyết định phê duyệt |

**Tên trạng thái là quy ước runbook**, không phải enum chuẩn của tất cả sản phẩm.

### Với bash, đừng để pipe che exit status

Nếu dùng `tee` để vừa xem log vừa lưu:

```bash
# Ví dụ môi trường dùng Bash, với Gradle task đã cấu hình.
set -o pipefail
./gradlew --no-daemon :app:spotbugsMain 2>&1 | tee scan.log
status=$?
printf 'scan_exit_code=%s\n' "$status"
exit "$status"
```

`set -o pipefail` giúp pipeline trả thất bại khi lệnh phân tích thất bại, thay vì chỉ dựa vào exit code của `tee`. Tuy nhiên đoạn này **không thay thế** việc đọc warning “skipped/incomplete” trong log, và không bảo đảm plugin thật đã sinh report nếu task không phù hợp.

**Không chép đoạn pipeline vào shell Windows PowerShell rồi mặc định có cùng `pipefail`:** cách bắt exit status ở mỗi shell khác nhau, cần thực hiện đúng ngữ nghĩa shell được dùng.

## 12. Ghi lại lệnh chính xác mà không làm lộ secrets

Lệnh thực tế có thể chứa:

```text
--token=<sensitive>
--password=<sensitive>
--repository-url=https://user:secret@host/...
```

**Không lưu nguyên văn credentials trong issue, log PR hoặc artifact công khai** chỉ vì muốn người khác chạy lại.

### Hai lớp lưu lệnh

**Bản truy vết an toàn cho developer:**

```text
Command:
  ./gradlew --no-daemon :app:spotbugsMain
Scanner profile:
  quality-profile-2026-12
Secret sources:
  CI secret manager key reference (name only, no value)
CI environment:
  JDK/build image digest, non-sensitive variables
```

**Bản chạy lại được:** Có thể tái tạo invocation qua runner/script đã được version hóa, và cấp credential **qua secret manager theo đúng quyền** khi cần. Nếu giá trị secret có thể làm thay đổi logic phân tích, cần mô tả cách xác minh **phiên bản/danh tính secret** theo chính sách; không công bố secret.

### Rủi ro của in toàn bộ environment

Lệnh `env`, `printenv`, dump process arguments hoặc in mọi biến CI có thể đưa token/password vào artifact. Chỉ ghi **allowlist metadata không nhạy cảm**:

- JDK version.
- Analyzer version.
- Profile ID/revision.
- OS/image digest.
- Locale/timezone khi có ảnh hưởng.
- Tên biến cấu hình được phép ghi, không ghi secret value.

**Không tự công bố hash của secret yếu hoặc ít entropy** với suy nghĩ “hash không phải secret”; có trường hợp hash có thể hỗ trợ suy đoán giá trị.

## 13. Bằng chứng đường đi: CFG, data flow và điều kiện khả thi

Một trace của analyzer có thể là:

```text
1. Controller.handle(request)
2. id = request.getParameter("id")        [source]
3. Service.lookup(id)
4. normalized = normalize(id)
5. Repository.buildQuery(normalized)
6. Statement.executeQuery(sql)           [sink]
```

Một đường gọi như trên **giúp giải thích** mối quan hệ dữ liệu, nhưng cần xác minh:

1. Dữ liệu request có thật sự được **kẻ gọi bên ngoài điều khiển** không?
2. `normalize` có chỉ biến đổi chuỗi, hay xử lý phù hợp cho sink?
3. `buildQuery` có thực sự nối dữ liệu vào **cú pháp SQL** không?
4. Mọi nhánh và caller trong trace có thể xảy ra **cùng một lần chạy** không?
5. Thư viện JDBC, wrapper, dependency và profile có được mô hình đúng không?

**Data flow** có thể theo dõi giá trị; **taint tracking** theo dõi sự phụ thuộc từ dữ liệu không tin cậy, kể cả qua các phép biến đổi như nối chuỗi.

### Không vội biến abstract path thành lỗi đã tái hiện

Đặt:

\[
PC = \text{các điều kiện nhánh phải đúng},
\]

\[
Error = \text{điều kiện vi phạm thuộc tính}.
\]

Muốn chứng minh đường lỗi khả thi trong phạm vi mô hình:

\[
PC \land Error
\]

phải có **nghiệm nhất quán** với ngữ nghĩa Java và trạng thái môi trường được xét.

Một kết quả `SAT` trong **mô hình xấp xỉ** chỉ chứng minh các ràng buộc được mã hóa có nghiệm, **chưa chắc có đầu vào Java thật**. Kết quả `UNSAT` chỉ loại hệ điều kiện đang xét; `UNKNOWN` không có nghĩa an toàn.

### Ví dụ đường giả do hai biến có tương quan

```java
static int safeDivide(boolean flag) {
    int x = flag ? 0 : 1;
    int y = flag ? 1 : 0;
    return 10 / (x + y);
}
```

Với cả `flag=true` và `flag=false`, `x+y=1`. Một domain khoảng không quan hệ có thể ghi `x,y∈[0,1]` rồi nghĩ `x=y=0` khả dĩ. Báo cáo “possible division by zero” từ đó là **đường giả cần xác minh**, không phải lỗi thực.

Khi ghi finding, hãy nêu **điều kiện nào bị mất ở phép join** nếu đó là nguyên nhân của false positive.

## 14. Bằng chứng liên phương thức: phương thức nào chuyển dữ liệu?

Đối với Java, cảnh báo ở một phương thức có thể có nguồn ở phương thức khác:

```java
final class NameRepository {
    static String find(boolean found) {
        return found ? "Mai" : null;
    }
}

final class NameService {
    static int displayLength(boolean found) {
        String name = NameRepository.find(found);
        return name.length();
    }
}
```

Một đường evidence có ích:

```text
NameService.displayLength(false)
  -> NameRepository.find(false)
  -> return null
  -> name.length()
  -> NullPointerException
```

**Không chỉ liệt kê các tên phương thức.** Nên giải thích **giá trị nào** được truyền qua argument/return/field và **điều kiện nào** dẫn đến giá trị nguy hiểm.

### Những giới hạn phải ghi khi đường dài

- Có dynamic dispatch qua interface/override không?
- Caller có thể truyền một implementation khác không?
- Có callee library chưa được phân tích hoặc chỉ có summary không?
- Alias heap có thể làm cùng trường bị ghi qua tên khác không?
- Có đường exceptional/finally thay đổi trạng thái trước sink không?
- Có entry point từ framework/reflection không được capture?

Một report trung thực nêu những giả định chưa được xác nhận thay vì khẳng định một con đường duy nhất chắc chắn chạy.

## 15. Bằng chứng runtime bằng JUnit: tái hiện lỗi NPE

Với `demo.CustomerFormatter` ở phần 3, có thể viết kiểm thử JUnit 5:

```java
package demo;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class CustomerFormatterTest {
    @Test
    void nullResultCausesTheExistingBug() {
        assertThrows(
            NullPointerException.class,
            () -> CustomerFormatter.unsafeLength(false)
        );
    }

    @Test
    void guardedImplementationIsSafe() {
        assertEquals(0, CustomerFormatter.safeLength(false));
        assertEquals(3, CustomerFormatter.safeLength(true));
    }
}
```

**Đây là một test chứng minh bug đang tồn tại**, không phải test mong muốn của sản phẩm sau khi sửa.

Nếu hợp đồng nghiệp vụ yêu cầu “không tìm thấy khách hàng thì trả 0”, sửa `unsafeLength` theo guard và viết test mới khẳng định:

```java
@Test
void noCustomerReturnsZeroAfterFix() {
    assertEquals(0, CustomerFormatter.safeLength(false));
}
```

Trong dự án thật, có thể chọn exception miền nghiệp vụ thay vì 0; phải xác định **hợp đồng trước khi sửa**. Không chọn fallback chỉ để tắt warning.

### Cách ghi lệnh test

Nếu dự án **đã cấu hình Gradle và JUnit Jupiter**:

```bash
# Lệnh minh họa từ repository root, cần module :app tồn tại.
./gradlew --no-daemon :app:test \
  --tests "demo.CustomerFormatterTest"
```

Trong runbook thật, lưu **bản lệnh đã thực thi**, test report và JDK. **Không khẳng định các lệnh minh họa đã được chạy ở đây**.

## 16. Ví dụ an ninh: từ request tới SQL sink

Xét:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;

final class CustomerRepository {
    static void unsafeLookup(String customerId, Connection conn)
            throws SQLException {
        String query =
            "SELECT name FROM customers WHERE id = '" + customerId + "'";
        try (Statement statement = conn.createStatement()) {
            statement.executeQuery(query).close();
        }
    }

    static void parameterizedLookup(String customerId, Connection conn)
            throws SQLException {
        String query = "SELECT name FROM customers WHERE id = ?";
        try (PreparedStatement statement = conn.prepareStatement(query)) {
            statement.setString(1, customerId);
            statement.executeQuery().close();
        }
    }
}
```

Giả sử `customerId` đến từ HTTP request chưa được tin cậy. Với `unsafeLookup`, dữ liệu có thể tham gia **cú pháp SQL động** vì nối chuỗi. Trong `parameterizedLookup`, bind tham số đúng ở placeholder `?` tách **giá trị** khỏi **cú pháp SQL** cho vị trí đó.

### Một finding SQL dễ hành động

```text
Rule: SQL_TAINT_FLOW (ID ví dụ)
Source:
  HTTP request parameter "customerId"
Interprocedural path:
  Controller -> Service -> CustomerRepository.unsafeLookup
Sink:
  Statement.executeQuery(query)
Evidence:
  customerId is concatenated into the SQL statement.
Recommended code-level fix:
  Use PreparedStatement and bind the value.
Verification:
  Run analyzer fixture on both unsafe and parameterized variants.
  Add DB integration test for intended query behavior.
Deployment impact:
  Not yet assessed; DB privileges and endpoint access required.
```

**Không được viết “đã khai thác dữ liệu”** chỉ vì static analyzer tìm thấy đường taint. Cũng không được coi `PreparedStatement` là giải pháp cho **authorization**: người dùng vẫn có thể truy cập bản ghi ngoài quyền nếu logic thiếu kiểm tra.

### Xác minh hồi quy hai chiều

| Fixture | Điều kiện | Kỳ vọng theo rule SQL syntax |
|---|---|---|
| `unsafeLookup` | Input không tin cậy nối trực tiếp vào câu SQL | **Có finding** |
| `parameterizedLookup` | Bind giá trị vào placeholder tương ứng | **Không finding** của rule này |

Hãy bảo đảm analyzer **biết nguồn không tin cậy**: nếu chỉ quét một phương thức nhận `String` mà không mô hình tham số là source hoặc không có caller HTTP, việc không tìm thấy taint path **chưa chứng minh checker đúng**.

## 17. Dùng SARIF hoặc báo cáo cấu trúc để giữ trace

**SARIF (Static Analysis Results Interchange Format)** là định dạng trao đổi kết quả phân tích tĩnh. Một bản ghi có thể liên kết rule, location, thông điệp và một số thông tin luồng/đường đi.

Ví dụ **SARIF rút gọn hợp lệ về mặt cấu trúc minh họa**, không phải output tool thật:

```json
{
  "version": "2.1.0",
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "EXAMPLE_ANALYZER",
          "rules": [
            {
              "id": "POSSIBLE_NULL_DEREFERENCE",
              "shortDescription": {
                "text": "Possible null dereference"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "POSSIBLE_NULL_DEREFERENCE",
          "message": {
            "text": "name may be null before name.length()"
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/demo/CustomerFormatter.java"
                },
                "region": {
                  "startLine": 12
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
```

`startLine` ở đây là **giá trị minh họa**, không phải dòng đã được đo từ file ngoài workspace. Đoạn JSON chỉ cho thấy **rule, message và vị trí**; để biểu diễn dataflow trace đầy đủ phải dùng các trường SARIF hỗ trợ như `codeFlows`/`threadFlows` khi công cụ có phát ra chúng.

**Không phải mọi analyzer đều xuất SARIF hoặc cung cấp cùng mức thông tin**. Nếu công cụ xuất JSON/XML riêng, có thể giữ output gốc rồi chuyển thành định dạng đội ngũ hỗ trợ, miễn không đánh mất bằng chứng và trạng thái scanner.

### Không để viewer trở thành nguồn dữ liệu duy nhất

Một UI trên nền tảng CI có thể chỉ hiển thị finding đã qua baseline/suppression. Để đối chiếu nguyên nhân, nên giữ **raw report** (theo quyền truy cập cho phép) và ghi rõ các bước filter sau đó.

## 18. Thiết kế tóm tắt PR không gây quá tải

Một báo cáo dài 500 dòng chèn vào comment PR sẽ khó đọc. Có thể chia:

**Phần tóm tắt:**

```text
Java static analysis — PR #EXAMPLE
Scan: COMPLETE (3 modules)
New blocking findings: 1
Existing findings: 8
Suppressed by approved policy: 2
Changed-code gate: FAIL
Rule affected: POSSIBLE_NULL_DEREFERENCE
Finding: demo.CustomerFormatter.unsafeLength
Evidence: lookupName(false) returns null; name.length() dereferences
Action: establish null contract and add regression test
Replay: link to runbook + exact recorded CI command
Report: link to SARIF/JSON artifact
```

**Phần drill-down:** link tới report, call chain/flow, source context, test, manifest và log.

Một summary tốt:

- Nêu **trạng thái scanner** trước khi nêu số findings.
- Hiển thị **những finding cần xử lý** ở đầu, không dàn toàn bộ lịch sử.
- Có liên kết tới **dòng mã và flow**, không chỉ tên rule.
- Không đưa dữ liệu bí mật vào thông điệp PR.
- Không kết luận “đã sửa” khi chỉ vừa **suppressed**.

### Kịch bản không có finding mới

**Nên ghi:**

```text
Scan COMPLETE; policy revision R; 0 new blocking findings;
raw report available; baseline and scope recorded.
```

**Không nên ghi:**

```text
Everything is secure. No bugs exist.
```

## 19. Mẫu báo cáo một trang cho lập trình viên

Một finding có thể được trình bày theo mẫu sau.

```markdown
## [POSSIBLE_NULL_DEREFERENCE] Null return can reach length()

**File:** src/main/java/demo/CustomerFormatter.java
**Symbol:** demo.CustomerFormatter.unsafeLength(boolean)
**Status:** Confirmed in teaching example; needs application triage
**Scan:** COMPLETE, policy EXAMPLE_PROFILE_REVISION

### Vì sao bị báo?
lookupName(false) returns null; name.length() dereferences it.

### Đường chứng cứ
unsafeLength(false) -> lookupName(false) -> null -> length()

### Chạy lại scanner
From repository root on commit EXAMPLE_FULL_COMMIT_SHA:
./gradlew --no-daemon clean :app:classes :app:spotbugsMain
(Only if task/plugin configured; otherwise use exact CI invocation.)

### Xác minh trên JVM
Run demo.CustomerFormatterTest; witness: found=false.

### Cách xử lý
Define null contract; guard before dereference;
add regression for expected business behavior.

### Bằng chứng kèm theo
CI job ID, report artifact, log, tool/JDK versions,
rule profile digest and analysis manifest.
```

Đây là **mẫu Markdown được đặt trong code block**, các tên task/commit đều giả định. Khi đưa vào PR thật, cần thay bằng dữ kiện đã có và liên kết đến log/report được cấp quyền.

### Vì sao nên dùng repository-relative path?

Đường tuyệt đối ở runner, ví dụ `/home/runner/work/build123/...`, có thể khác máy lập trình viên. Đường tương đối với repository giúp đối chiếu ổn định hơn, nhưng **vị trí chỉ có ý nghĩa khi gắn với commit/source snapshot chính xác**.

## 20. Manifest tái lập đi kèm report

Một manifest có cấu trúc giúp giải thích **vì sao hai lần scan khác nhau**:

```yaml
# MẪU MINH HỌA; không phải dữ liệu một job đã chạy.
run:
  id: "EXAMPLE_CI_RUN_1042"
  status: "COMPLETE"
  timestamp_utc: "2026-12-14T04:00:00Z"
  exit_code: 0

source:
  repository: "example-java-service"
  commit: "EXAMPLE_FULL_COMMIT_SHA"
  working_tree_clean: true
  source_tree_digest: "EXAMPLE_TREE_SHA256"

build:
  os: "EXAMPLE_OS_VERSION"
  shell: "bash"
  jdk: "EXAMPLE_VENDOR_JDK_BUILD"
  wrapper: "gradlew"
  wrapper_version: "EXAMPLE_GRADLE_VERSION"
  resolved_dependencies_digest: "EXAMPLE_DEPS_SHA256"
  bytecode_artifact_digest: "EXAMPLE_JAR_SHA256"

analysis:
  tool: "EXAMPLE_ANALYZER"
  tool_version: "EXAMPLE_TOOL_VERSION"
  rule_profile_digest: "EXAMPLE_PROFILE_SHA256"
  effective_config_digest: "EXAMPLE_CONFIG_SHA256"
  baseline_digest: "EXAMPLE_BASELINE_SHA256"
  mode: "full"
  modules: [":app", ":common"]
  excluded_globs: ["**/generated/**"]
  timeout_seconds: 600
  completed_modules: [":app", ":common"]
  incomplete_reasons: []

replay:
  working_directory: "repository-root"
  command: "./gradlew --no-daemon clean :app:classes :app:spotbugsMain"
  command_source: "CI pipeline revision EXAMPLE_PIPELINE_COMMIT"

outputs:
  report_format: "SARIF"
  report_digest: "EXAMPLE_REPORT_SHA256"
  log_digest: "EXAMPLE_LOG_SHA256"
  total_raw_findings: 9
  new_blocking_findings: 1
```

Các giá trị trong mẫu là **giả lập**, không được xem là kết quả scan đã thực hiện. Một số trường như `timeout_seconds` hoặc `completed_modules` phải được điền từ công cụ/CI thực nếu có; **không được sáng tạo thông số analyzer không hỗ trợ**.

### Bằng chứng nào là bắt buộc?

| Nhóm | Bản ghi cần thiết | Mục đích |
|---|---|---|
| Snapshot mã | Commit + dirty state + nguồn sinh mã | Biết cái gì đã được phân tích |
| Build | JDK, wrapper, dependency lock, binary hash | Tái tạo artifact/classpath |
| Analyzer | Tool/rule version, config đã resolve | Tái lập semantics và lựa chọn rule |
| Scope | Include/exclude, module, full/incremental | Phân biệt quét hẹp với quét đầy đủ |
| Command | Working directory, shell, invocation, exit status | Chạy lại đúng phép phân tích |
| Output | Report, logs, completion state, hashes | Đối chiếu và kiểm toán |
| Governance | Baseline, suppression, waiver, gate policy | Hiểu vì sao finding hiện/ẩn/chặn |

Hash kiểm tra **tính toàn vẹn**, nhưng muốn tái chạy phải có **artifact thật có thể truy hồi**. Đừng giữ SHA rồi xóa JAR/query pack mà vẫn tuyên bố có thể tái lập.

## 21. So sánh hai báo cáo: không chỉ đếm warning

Giả sử hai lần chạy:

| Thuộc tính | Run A | Run B |
|---|---|---|
| Commit | `C1` | `C1` |
| Raw findings | 12 | 12 |
| Rule pack | `R1` | `R2` |
| Classpath | `D1` | `D2` |
| Baseline | `B1` | `B1` |
| Scan completion | COMPLETE | COMPLETE |

Cùng số lượng 12 **không chứng minh cùng tập cảnh báo**. Có thể 4 finding cũ biến mất và 4 finding khác xuất hiện.

### Cách so sánh phù hợp

1. So **source/artifact**: commit, dirty state, bytecode hash.
2. So **engine/rules/query pack**.
3. So **classpath/dependency và JDK**.
4. So **scope, entry points, mode, cache và completion**.
5. So **raw findings theo rule + symbol + đường chứng cứ**, không chỉ số lượng.
6. So **baseline/suppression/gate decision** riêng với raw findings.

### Fingerprint tránh nhiễu từ dòng thay đổi

Một khóa nhận diện khái niệm:

```text
(rule_id, repository_relative_path, method_symbol,
 semantic_location, dataflow_signature)
```

Không có fingerprint nào hoàn hảo cho mọi refactor. Tăng số dòng, rename file hoặc thay cấu trúc AST có thể làm ánh xạ thay đổi. Nếu scanner hỗ trợ stable fingerprint, lưu **phiên bản logic fingerprint** và kiểm tra va chạm/nhầm map khi cần.

### Bitwise report và finding-set equivalence

Hai report thô có thể khác hash vì:

- Timestamp và run ID khác.
- Thứ tự phần tử JSON thay đổi.
- Absolute paths khác.
- Phiên bản định dạng exporter thay đổi.

Nhưng tập finding sau chuẩn hóa có thể tương đương. Cần xác định trước muốn kiểm:

- **Bitwise identical**: byte của report giống nhau.
- **Finding set identical**: cùng rule/vị trí/flow sau chuẩn hóa.
- **Same gate decision**: cùng PASS/FAIL theo chính sách.

**Cùng gate decision không chứng minh hai tập finding giống nhau.**

## 22. Bảo vệ thông tin khi lưu log và report

Static analysis có thể đưa source context, parameter names và luồng dữ liệu nhạy cảm vào report. Log CI cũng có thể chứa:

- URL có token trong query.
- Environment variables.
- Mã nguồn private hoặc đường dẫn nội bộ.
- Tên service, API endpoint nội bộ và tên tài khoản.
- Sample data hoặc exception chứa PII.

Vì thế cần chính sách lưu trữ theo **quyền truy cập và thời gian retention**.

### Quy tắc thực hành

1. Không ghi **secret trực tiếp** vào command string, PR comment hoặc issue.
2. Khi cần cấu hình bí mật, tham chiếu **secret-manager key name/identity** theo quy định.
3. Redact dữ liệu nhạy cảm trong report chia sẻ rộng, nhưng giữ bản gốc trong kho được cấp quyền nếu chính sách cho phép.
4. Gắn artifact với **CI job và commit** thay vì chỉ tên file `report.sarif`.
5. Định nghĩa thời gian lưu phù hợp cho debug, audit và yêu cầu pháp lý/nội bộ.
6. Kiểm tra reporter có in toàn bộ environment hoặc command arguments hay không.
7. Không đưa Java test chứa dữ liệu khách hàng thật vào fixture public.
8. Khi xử lý security finding, dùng endpoint/DB test **được phép**; không tái hiện trên dịch vụ bên thứ ba khi chưa có quyền.

### Dễ đọc không đồng nghĩa công khai mọi bằng chứng

Một comment PR chỉ cần mô tả **rule, code path và hành động**. Thông tin hạ tầng/secret có thể được giữ trong artifact có kiểm soát với liên kết và mô tả quyền truy cập phù hợp.

## 23. Triage một finding có đường giả: ghi rõ tại sao loại

Lấy ví dụ `safeDivide` ở phần 13. Một checker báo chia cho 0 vì interval sau join chứa 0.

Thay vì comment “tool lỗi, bỏ qua”, hãy ghi:

```text
Finding: EXAMPLE-DIVZERO-07
Rule: POSSIBLE_DIVIDE_BY_ZERO
Code: safeDivide(boolean flag)
Candidate abstract state: x in [0,1], y in [0,1]
Suggested error: x=0, y=0

Concrete branch relations:
  flag=true  => x=0, y=1
  flag=false => x=1, y=0
Therefore x+y=1 for all valid inputs.

Feasibility:
  No Java boolean input realizes x=0,y=0.

Classification:
  Verified false positive for reachable /0 in this method.

Follow-up:
  Add negative fixture to analyzer regression suite.
  Track abstraction refinement or suppression with scope/reason.
```

Đây là lý do có thể **kiểm tra độc lập**. Khi bản analyzer mới xuất hiện, ta có thể chạy lại fixture để xác định FP đã được sửa hay chưa.

### Đừng sử dụng nhãn FP cho những trường hợp khác

- **Chưa tái hiện được trong vài lần test**: không đủ để xác minh false positive.
- **Bug thật nhưng được chấp nhận rủi ro**: accepted risk, không phải FP.
- **Scanner không hỗ trợ Java feature**: unsupported/incomplete, không phải true negative.
- **Module bị exclude**: không có kết quả cho module đó.
- **Một control bên ngoài giảm impact**: mitigation, chưa chắc biến đường lỗi trong code thành giả.

## 24. CI gate: một report dễ đọc phải nêu quyết định và lý do

Một pipeline có thể có:

```text
Checkout commit
      |
      v
Build + dependency resolution
      |
      v
Analyzer full/incremental scan
      |
      v
Validate completion + preserve raw report
      |
      v
Apply baseline/suppressions/exceptions
      |
      v
Quality gate PASS / FAIL / INCOMPLETE
      |
      v
Post concise PR summary + artifact links
```

**Nếu quality gate là “zero new high-severity findings”**, báo cáo nên nêu:

- Số high-severity **raw**.
- Số high-severity **existing** trong baseline.
- Số high-severity **new**.
- Những finding có waiver hợp lệ.
- Có module nào incomplete/skip không.
- Logic gate dùng profile nào.

Đừng chỉ ghi `PASS`/`FAIL` không có nguyên nhân, và đừng làm việc phân loại bằng cách tự động baseline mọi warning mới.

### Phân biệt ba nguồn thay đổi kết quả

| Nguyên nhân | Ví dụ | Cách trình bày |
|---|---|---|
| **Mã thay đổi** | Thêm guard đúng, một NPE biến mất | “Finding được sửa; có regression test” |
| **Rule/mô hình thay đổi** | Thêm source model, xuất hiện taint flow cũ chưa bị phát hiện | “Khả năng phát hiện được mở rộng” |
| **Policy/report thay đổi** | Suppression hoặc baseline che finding | “Finding vẫn tồn tại nhưng được quản lý theo ngoại lệ/baseline” |

Một hệ thống báo cáo đáng tin giúp người phát triển **thấy lý do** thay vì chỉ thấy đường biểu đồ đi lên/xuống.

## 25. Runbook: từ comment PR đến tái lập trên máy phát triển

Đặt tình huống: CI chặn PR vì cảnh báo null dereference ở `CustomerFormatter.unsafeLength`, nhưng IDE người sửa không báo.

### Bước 1 — Đọc rule và đường chứng cứ

Xác định receiver `name`, nguồn null từ `lookupName` và điều kiện `found=false`. Đừng sửa theo severity đơn lẻ.

### Bước 2 — Lấy đúng commit và trạng thái nguồn

So `git rev-parse HEAD`, dirty state và generated source. Một IDE có bản sửa local chưa commit không cùng snapshot với CI.

### Bước 3 — Đối chiếu JDK, build và artifact

Kiểm tra wrapper, dependency lock, Java version và bytecode/scanner input. Có thể CI quét `.class` cũ hoặc local chưa compile.

### Bước 4 — Lấy lệnh scanner chính xác

Không tự thay `:app:spotbugsMain` thành một lệnh khác nếu muốn so kết quả ban đầu. Dùng **lệnh đã ghi trong manifest**, shell và working directory phù hợp.

### Bước 5 — Chạy lại và kiểm report

Đảm bảo file được phân tích, rule enabled, full/incremental mode đúng, log không incomplete. Xem raw finding và suppression state.

### Bước 6 — Tái hiện Java runtime nếu khả thi

Với fixture đã nêu, `CustomerFormatter.unsafeLength(false)` ném NPE. Dùng test để xác định **đầu vào cụ thể**.

### Bước 7 — Sửa theo hợp đồng

Nếu thiếu customer là trường hợp hợp lệ, xử lý null. Nếu không, có thể throw exception miền nghiệp vụ sớm hoặc yêu cầu caller bảo đảm invariant. Quyết định dựa trên yêu cầu sản phẩm.

### Bước 8 — Xác minh sửa

Chạy runtime regression và analyzer theo profile tương đương; kiểm tra finding cụ thể không còn vì **mã đã thay đổi đúng**, không phải do suppression.

### Bước 9 — Lưu bằng chứng trước và sau

Gắn commit sửa, test report, scanner report, rule version, link build và lý do đóng finding.

### Bước 10 — Nếu không thể tái lập

Ghi rõ khác biệt còn lại (tool, classpath, profile, scope, cache, source/bytecode) và trạng thái **needs investigation**. Không tự gắn false positive vì local không báo.

## 26. Bài tập tự kiểm tra

Mỗi bài yêu cầu một câu trả lời có thể dùng trong review thực tế. Nếu thiếu dữ kiện, hãy nêu **bằng chứng cần có**, không tự suy đoán.

### Bài A — Cảnh báo chỉ có dòng

CI báo “NullPointerException at file X, line 42”, không có rule ID hay đường gọi. Hãy nêu ít nhất bốn loại thông tin cần bổ sung để người phát triển hành động.

### Bài B — Cùng commit nhưng khác source

Local và CI có cùng `git rev-parse HEAD`, nhưng local có sửa file Java chưa commit. Có thể nói hai lần phân tích dùng cùng source không?

### Bài C — Lệnh quét không đủ chính xác

Runbook ghi “run Gradle analysis” mà không nêu module, task, tool profile hay working directory. Vì sao không đủ để tái lập?

### Bài D — Output rỗng vì scanner bị skip

Một module thiếu bytecode nên scanner bỏ qua, report có 0 finding và exit code 0. CI nên báo thế nào?

### Bài E — JUnit và analyzer

JUnit `assertThrows(NullPointerException.class, () -> unsafeLength(false))` thành công. Điều này có chứng minh scanner đã phát hiện NPE không?

### Bài F — Viết đoạn bằng chứng ngắn

Với `CustomerFormatter.unsafeLength(false)`, hãy viết source của null, vị trí sink và đầu vào chứng minh.

### Bài G — Zero new không có nghĩa zero raw

Scanner có 20 raw findings, 18 ở baseline và 2 có waiver đã phê duyệt. Gate không có finding chặn mới. Nên trình bày kết quả thế nào?

### Bài H — Taint path đến SQL

Giả sử request parameter đi qua hai phương thức rồi được nối vào `Statement.executeQuery(String)`. Một report chỉ ghi “SQL injection risk” thiếu gì?

### Bài I — PreparedStatement

`PreparedStatement` được dùng với `?` và `setString` cho giá trị input. Có nên gọi đó là SQL injection chỉ vì dữ liệu không tin cậy đi tới DB không?

### Bài J — Ảnh hưởng của JDK

CI compile trên JDK A và người phát triển compile trên JDK B, cùng Git commit. Có thể coi artifact giống hệt không? Cần lưu gì?

### Bài K — Fingerprint finding

Thêm ba dòng comment làm vị trí warning đổi từ 42 sang 45. Tại sao chỉ so số dòng có thể gây báo cáo sai về finding mới/mất?

### Bài L — Lệnh có token

Một CI job gọi scanner với `--token=SECRET_VALUE`. Làm sao giữ khả năng tái chạy mà không đưa secret vào PR report?

### Bài M — Kết quả SAT

Một abstract path có ràng buộc SAT trong miền khoảng nhưng không có đầu vào Java thật tạo đường đó. Có được ghi “confirmed runtime bug” không?

### Bài N — Missing source model

Taint analyzer không biết một wrapper HTTP trả dữ liệu không tin cậy. Báo cáo không tìm thấy source-to-sink path. Đó có phải bằng chứng ứng dụng không có injection không?

### Bài O — Khác biệt raw và gate

Code không đổi; policy đổi severity của một rule từ HIGH sang LOW. Gate chuyển FAIL thành PASS, raw finding vẫn tồn tại. Câu mô tả kết quả đúng là gì?

### Bài P — Bash pipe và exit code

Lệnh `analyzer | tee scan.log` không có `pipefail`. Vì sao pipeline có thể trả exit code 0 dù analyzer lỗi?

### Bài Q — Report JSON khác hash

Hai report có cùng finding sau chuẩn hóa nhưng khác timestamp và thứ tự phần tử. Có nhất thiết kết luận hai lần chạy khác kết quả ngữ nghĩa không?

### Bài R — Test sau sửa

Sau khi sửa NPE bằng cách trả 0 khi không có customer, test hồi quy sản phẩm nên assert điều gì? Test `assertThrows` cũ có nên là mục tiêu cuối?

### Bài S — Working tree “dirty”

Một developer chạy analysis trên bản sửa local chưa commit rồi chỉ lưu `HEAD`. Có đủ để người khác dựng lại không?

### Bài T — Truy hồi artifact

Manifest ghi hash một JAR nhưng kho artifact đã xóa JAR và không còn dependency lock. Có đủ để tái lập scanner trên cùng bytecode không?

### Bài U — Bộ kiểm thử đối chứng

Analyzer regression suite chỉ có ca an toàn expected-absent. Nếu rule bị tắt hoàn toàn, điều gì xảy ra?

### Bài V — Kế hoạch kiểm tra PR

Một reviewer có 60 giây xem kết quả CI và 5 phút điều tra. Hãy thiết kế thông tin nên hiển thị ở hai mức.

### Đáp án và giải thích

| Bài | Đáp án |
|---|---|
| **A** | Cần rule ID, method/receiver, nguồn null, điều kiện nhánh và call chain, version/cấu hình phân tích, hướng tái chạy và mức bằng chứng. |
| **B** | **Không.** `HEAD` giống nhau nhưng working tree khác. Cần checkout sạch hoặc lưu patch/snapshot có thể truy hồi đúng quyền. |
| **C** | Module/task, CLI flags, scope, profile, JDK, working directory và artifact làm thay đổi kết quả. Cần lệnh CI chính xác kèm điều kiện chạy. |
| **D** | **INCOMPLETE/FAIL/ESCALATE** theo policy, không ghi “an toàn”. Lưu module bị skip và lý do thiếu bytecode. |
| **E** | **Không.** JUnit xác nhận lỗi Java runtime; muốn kiểm scanner phải chạy analyzer và kiểm finding của rule đúng vị trí. |
| **F** | Source null: `lookupName(false)`; sink/dereference: `name.length()`; witness: `found=false`; Java outcome: `NullPointerException`. |
| **G** | “Scan COMPLETE; 20 raw findings, 18 baseline, 2 waiver theo chính sách; 0 new blocking findings; gate PASS theo policy”, kèm revision và kiểm waiver còn hiệu lực. |
| **H** | Thiếu source, propagation qua các phương thức, sink, phép nối SQL, điều kiện thực thi và ngữ cảnh/phiên bản. |
| **I** | **Không tự động.** Bind tham số đúng tách giá trị khỏi cú pháp SQL; vẫn cần xem các truy vấn khác và authorization độc lập. |
| **J** | **Không.** Ghi JDK vendor/build, compiler flags, bytecode/JAR hash, dependencies và toolchain chọn cho từng module. |
| **K** | Vị trí dòng có thể dịch mà biểu thức/rule vẫn như cũ; dùng rule, symbol, logical location và flow/fingerprint phù hợp. |
| **L** | Dùng secret manager/runner theo quyền; báo cáo lệnh đã redacted, ghi tên cấu hình/identity được phép và giữ recipe có thể cấp lại secret an toàn. |
| **M** | **Không.** SAT của mô hình xấp xỉ không chứng minh có concrete Java witness; cần kiểm feasibility và ngữ nghĩa. |
| **N** | **Không.** Source model thiếu có thể tạo false negative; cần bổ sung mô hình wrapper hoặc dùng caller thực để xác minh. |
| **O** | “Raw finding vẫn tồn tại, policy severity/gate đã đổi; mã không được sửa chỉ vì gate PASS.” |
| **P** | Không có `pipefail`, exit status pipeline thường lấy từ lệnh cuối `tee`; `tee` thành công có thể che lỗi analyzer. |
| **Q** | **Không.** Có thể chỉ khác metadata/ordering; so tập finding sau chuẩn hóa và xác định mức tương đương cần kiểm. |
| **R** | Assert `safeLength(false)==0` theo hợp đồng mới. `assertThrows` chỉ dùng chứng minh bug cũ/fixture analyzer, không phải hành vi mong muốn sau sửa. |
| **S** | **Không.** Cần patch/snapshot và trạng thái staged/unstaged/untracked; commit SHA chưa xác định bản local. |
| **T** | **Không.** Hash không sinh lại byte; cần artifact thật có thể truy hồi hoặc build tái tạo đúng binary. |
| **U** | Có thể **PASS giả** vì rule bị tắt. Cần positive control expected-present và kiểm analyzer thực sự hoàn tất. |
| **V** | 60 giây: trạng thái scan/gate, finding mới quan trọng, file/method, một câu lý do, hành động và link. 5 phút: flow, điều kiện, repro command, test, config/JDK/artifact, report/log và hạn chế mô hình. |

## 27. Checklist kết thúc

Trước khi xuất một finding hoặc một báo cáo phân tích tĩnh Java cho nhóm phát triển:

1. **Rule và thuộc tính:** Tiêu đề có đúng nghĩa kỹ thuật của rule, không thổi phồng từ “possible” thành “confirmed”?
2. **Vị trí:** Có repository-relative path, symbol và biểu thức gây vấn đề?
3. **Đường chứng cứ:** Có source/caller, transformation, condition và sink/receiver?
4. **Khả thi:** Đã phân biệt CFG/abstract trace với đầu vào Java thực?
5. **Ngữ nghĩa Java:** Có xét null, overflow, alias, dynamic dispatch, exceptional path và concurrency khi liên quan?
6. **Lệnh chạy lại:** Có **exact CI invocation**, cwd, shell và các điều kiện trước khi chạy?
7. **Snapshot:** Có commit, dirty state, generated source và binary/artifact version?
8. **Toolchain:** Có JDK, build wrapper, analyzer version, rule pack và dependencies?
9. **Scope:** Có module, include/exclude, full/incremental, detection và reporting gate?
10. **Completion:** Có log, status và nguyên nhân skip/timeout thay vì im lặng trả 0?
11. **Báo cáo cấu trúc:** Có SARIF/JSON/XML hoặc report tương đương có thể mở lại?
12. **Bản tóm tắt PR:** Có tình trạng gate, một câu nguyên nhân và hành động cho mỗi finding trọng yếu?
13. **Baseline/suppression:** Có phân biệt raw finding với finding đang hiển thị/chặn?
14. **Bảo mật:** Đã loại token/secret/PII khỏi lệnh, log và report chia sẻ rộng?
15. **Kiểm chứng:** Có ca JUnit hoặc witness cho bug thật nếu có thể, và có oracle cho analyzer nếu muốn kiểm rule?
16. **Sau sửa:** Có test hành vi mong muốn, đối chiếu finding trước/sau và link commit sửa?
17. **Truy hồi:** Có nơi lưu artifact/report và quyền truy cập phù hợp, không chỉ checksum?
18. **Audit:** Người khác có thể biết **cái gì đã chạy, vì sao CI PASS/FAIL và ai đã chấp nhận ngoại lệ**?

**Ghi nhớ:** Một kết quả phân tích tĩnh hữu ích phải **dễ đọc cho người phát triển và có thể chạy lại theo đúng điều kiện**. Hãy lưu lệnh CI thật, source/artifact, JDK, classpath, rule/config, scope và trạng thái hoàn thành; trình bày rõ **đường chứng cứ và điều kiện vi phạm**, kèm bước xác minh và phương án sửa. Báo cáo tốt không chỉ nói “có lỗi ở dòng này”: nó giúp người phát triển **tự kiểm chứng, sửa đúng nguyên nhân và giữ hồi quy**, đồng thời giúp nhóm phân biệt **lỗi thật, đường giả, rủi ro đã chấp nhận và kết quả quét chưa hoàn chỉnh**.
