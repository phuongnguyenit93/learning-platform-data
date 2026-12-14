# Lưu môi trường, cấu hình và commit để tái lập kết quả

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **tái lập kết quả phân tích tĩnh** (*reproducibility*) khác gì với **tái hiện lỗi runtime** và **chứng minh tính đúng đắn** của chương trình.
- Nhận diện những yếu tố phải giữ hoặc ghi nhận: **commit, trạng thái working tree, cấu hình rule, phiên bản công cụ, JDK, dependency, classpath, bytecode, phạm vi quét và môi trường CI**.
- Thiết kế một **analysis manifest** có thể kiểm tra được, kèm mã định danh artifact, hash, log và báo cáo mà không đưa secret vào kho lưu trữ.
- Dùng ví dụ Java và lệnh Git/Gradle minh họa để hiểu vì sao **cùng source** vẫn có thể cho cảnh báo khác nhau, và vì sao **cùng số cảnh báo** không có nghĩa hai lần chạy tương đương.
- Phân biệt **full scan**, **incremental scan**, **changed-code gate**, các trường hợp **incomplete/timeout** và ảnh hưởng đến call graph/luồng dữ liệu.
- So sánh hai bản báo cáo theo cách tránh nhiễu do đường dẫn, thứ tự xuất finding, dòng mã thay đổi và bản cập nhật rule/baseline.
- Đề xuất quy trình chạy lại một finding trong IDE, build hoặc CI; biết dữ kiện nào cần thu thập khi kết quả không khớp.

Bài thuộc chương **Phạm vi phân tích** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun giải thích phân tích tĩnh mã nguồn và bytecode Java thông qua luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, các quy tắc phát hiện lỗi và nguy cơ bảo mật; đồng thời hướng dẫn đọc cảnh báo, nhận diện false positive và tích hợp công cụ vào build, IDE, CI.

> **Ý chính:** Một commit là bằng chứng quan trọng nhưng **chưa đủ** để tái lập phép phân tích. Kết quả còn phụ thuộc **công cụ chạy gì, trên artifact nào, với cấu hình nào và trong môi trường nào**. Muốn điều tra cảnh báo, phải lưu được cả **đầu vào phân tích** và **trạng thái hoàn thành của lần chạy**.

## 1. “Tái lập kết quả” thực sự có nghĩa gì?

Giả sử lập trình viên chạy bộ phân tích Java ở máy cá nhân và thấy:

```text
Rule: POSSIBLE_NULL_DEREFERENCE
File: src/main/java/example/PriceService.java
Location: dòng gọi value.length()
Message: value may be null
```

CI quét lại và **không thấy cảnh báo**. Có ít nhất bốn khả năng:

1. **Mã hoặc bytecode khác:** có commit khác, bản sửa chưa commit, generated source hoặc build artifact cũ.
2. **Cấu hình khác:** một môi trường bật rule, môi trường kia tắt; profile, severity, exclusions hay suppressions khác.
3. **Ngữ cảnh phân tích khác:** classpath, method summary, entry point, module hoặc độ sâu phân tích thay đổi.
4. **Bộ máy phân tích hoặc giới hạn khác:** phiên bản analyzer, JDK, ngân sách solver, timeout hoặc chế độ incremental khác.

Không nên vội kết luận **“công cụ bị lỗi”** hay **“cảnh báo là false positive”**. Trước tiên phải xác định **hai lần phân tích có thật sự tương đương không**.

### Ba mục tiêu thường bị nhầm

| Mục tiêu | Câu hỏi | Bằng chứng |
|---|---|---|
| **Tái lập phân tích** | Chạy lại với cùng đầu vào/giả định có nhận kết quả tương đương không? | Commit, công cụ, cấu hình, classpath, scope, báo cáo |
| **Tái hiện lỗi thực thi** | Có dữ liệu và đường chạy JVM nào làm lỗi xảy ra không? | Test, exception, trạng thái heap, runtime, đầu vào |
| **Chứng minh an toàn** | Trong phạm vi/ngữ nghĩa xác định, có thể chứng minh không có đường vi phạm không? | Mô hình sound, điều kiện, chứng cứ hoặc kết quả verification |

**Tái lập được một cảnh báo không tự chứng minh nó là bug.** Một false positive có thể tái lập hoàn toàn nếu chạy lại cùng mô hình quá bảo thủ. Ngược lại, một lỗi thật có thể khó tái hiện trong chương trình đa luồng dù cảnh báo phân tích tĩnh ổn định.

## 2. Kết quả phụ thuộc những đầu vào nào?

Có thể hình dung phép phân tích tĩnh là một hàm nhiều tham số:

\[
Report =
Analyze(Source,\ Artifact,\ Dependencies,\ Rules,\ Config,\ Scope,\ Tool,\ Environment,\ Budget).
\]

Trong đó:

- `Source`: nội dung mã nguồn, generated source và dữ liệu metadata cần thiết.
- `Artifact`: bytecode, JAR, nguồn đã preprocess hoặc IR mà analyzer thực sự nhận.
- `Dependencies`: JAR trực tiếp và bắc cầu, thư viện JDK, classpath/module path, method summary.
- `Rules`: tập quy tắc được bật, phiên bản và ngữ nghĩa của mỗi rule.
- `Config`: baseline, suppression, profile, annotation interpretation, ngưỡng độ nghiêm trọng.
- `Scope`: module, thư mục, entry point, thay đổi cần quét và những thành phần bị loại trừ.
- `Tool`: analyzer, plugin, engine, phiên bản và thành phần phụ trợ.
- `Environment`: JDK, hệ điều hành, locale, timezone, biến môi trường, image CI, quyền, network.
- `Budget`: giới hạn thời gian, bộ nhớ, độ sâu gọi, số ngữ cảnh, số vòng lặp và mức sử dụng cache.

Mô hình trên là **khung suy luận**, không khẳng định mọi công cụ đều triển khai hàm toán học thuần hoặc determinism tuyệt đối. Dịch vụ SCA có thể còn phụ thuộc **cơ sở dữ liệu advisory cập nhật theo thời gian**; scanner dùng máy chủ có thể chịu ảnh hưởng phiên bản rule phía server.

### Chuỗi bằng chứng

```text
Git commit + trạng thái working tree
               |
               v
     Build inputs + dependency resolution
               |
               v
   Source / generated source / bytecode
               |
               v
Analyzer version + rules + scope + limits
               |
               v
    Report + logs + status hoàn thành
               |
               v
Phân loại finding / quyết định quality gate
```

Mỗi mắt xích cần được mô tả đủ rõ để **người khác xác định được điều kiện tái chạy**.

## 3. Commit SHA: cần thiết nhưng không đủ

Git commit là một điểm bắt đầu tốt vì nó xác định một đối tượng lịch sử nội dung trong repository.

Các lệnh Git minh họa để thu thập thông tin:

```bash
# Commit hiện tại:
git rev-parse HEAD

# Nhánh hiện tại, nếu có:
git branch --show-current

# Kiểm tra file đã sửa, staged và untracked:
git status --porcelain=v1 --untracked-files=all

# Các submodule đã được checkout:
git submodule status
```

Lệnh `git rev-parse HEAD` cho **commit hash**, nhưng nếu working tree có bản sửa chưa commit, nội dung analyzer đọc **không nhất thiết trùng** với snapshot của commit.

### Những trạng thái dễ bị bỏ sót

| Trạng thái | Vì sao ảnh hưởng kết quả? |
|---|---|
| **Unstaged modifications** | Analyzer đọc mã đã sửa nhưng `HEAD` vẫn là commit cũ |
| **Staged modifications** | Index khác `HEAD`, và working tree có thể còn khác index |
| **Untracked files** | Generated source hoặc một class Java mới có thể được build dù chưa tracked |
| **Submodule state** | Commit của repository cha có thể không phản ánh đầy đủ việc submodule đang checkout sai SHA |
| **Git LFS data** | File pointer trong Git khác nội dung binary thực mà build sử dụng |
| **Generated files** | Có thể được tạo từ tool, schema hoặc dữ liệu nằm ngoài repository |
| **Shallow checkout** | Có thể thiếu lịch sử cần dùng khi baseline dựa vào diff hoặc merge base |

**Branch name và tag không thay thế commit SHA.** Tên ref có thể được cập nhật hoặc trỏ tới một commit mới về sau. Với bản release, lưu commit và mã định danh artifact giúp giảm khả năng nhầm.

### Cách xử lý working tree “dirty”

Cách ưu tiên cho lần quét được dùng để so sánh nghiêm túc là **checkout sạch** một commit cụ thể và chạy build đã kiểm soát. Nếu bắt buộc phân tích mã chưa commit:

1. Ghi `HEAD`.
2. Ghi trạng thái có sửa, staged và untracked.
3. Lưu patch hoặc snapshot đầu vào được phép lưu **trong kho artifact bảo mật**.
4. Ghi hash nội dung các file ảnh hưởng nếu cần.
5. Bảo đảm dữ liệu nhạy cảm không bị ghi vào patch, log hay metadata công khai.

Chỉ lưu `dirty: true` chưa đủ để tái tạo **nội dung khác biệt**. Chỉ lưu hash của patch cũng chưa đủ nếu không lưu hoặc truy hồi được patch đúng với hash đó.

## 4. Source, bytecode và generated code: analyzer thực sự đọc gì?

Java analyzer có thể làm việc trên **AST của nguồn**, **bytecode `.class`**, **JAR**, hoặc kết hợp chúng.

| Chế độ | Đầu vào cần ghi | Vấn đề thường gặp |
|---|---|---|
| **Source scan** | Commit, source roots, encoding, compiler/source level, generated source, annotation processing | Source generated chưa xuất hiện ở một môi trường |
| **Bytecode scan** | Các thư mục `.class`/JAR, target bytecode level, hash artifact, classpath | Có thể quét binary cũ dù source đã thay đổi |
| **Hybrid** | Cả source và binary, mapping source→class, đúng phiên bản build | Mapping sai làm vị trí cảnh báo không khớp |
| **Library scan** | Public API, dependencies, mode open-world/closed-world, summaries | Thiếu implementation hoặc entry point runtime |

### Ví dụ: source mới nhưng `.class` cũ

```java
final class TextLength {
    static int length(String text) {
        if (text == null) {
            return 0;
        }
        return text.length();
    }
}
```

Giả sử binary cũ chưa có nhánh `if (text == null)`. Nếu analyzer phân tích bytecode **cũ** nhưng IDE hiển thị source **mới**, cảnh báo null dereference có thể trông như “false positive”. Thực ra **đầu vào của hai phép phân tích không tương ứng**.

Để xác minh:

- Build từ đúng commit, tốt nhất trong workspace sạch.
- Ghi nguồn nào được biên dịch và artifact `.class` nào thực sự được scanner đọc.
- Lưu hash artifact hoặc output compilation khi phù hợp.
- Kiểm tra công cụ đang hiển thị vị trí nguồn từ **đúng bytecode**.

### Annotation processor và mã sinh

Một số chương trình sinh mã từ annotation processor, schema, OpenAPI, protocol definition hoặc template. Nếu quá trình generate:

- dùng phiên bản generator khác;
- phụ thuộc dữ liệu từ network;
- ghi file ngoài source tree;
- chưa chạy trong IDE;

thì call graph và lỗi tiềm năng có thể khác nhau. **Chỉ sao chép commit mã viết tay không tái tạo đầy đủ source đã phân tích** nếu đầu vào generate không được giữ.

## 5. JDK và build tool: không chỉ ghi “dùng Java”

Thông tin toolchain nên đủ cụ thể:

```bash
java -version
javac -version

# Khi dự án dùng Gradle Wrapper:
./gradlew --version

# Khi dự án dùng Maven Wrapper:
./mvnw --version
```

Các lệnh là **minh họa**; chọn đúng build tool của dự án, không cần chạy cả Gradle và Maven. Trên Windows dùng `gradlew.bat` / `mvnw.cmd` nếu phù hợp với shell.

Những thuộc tính đáng ghi:

- **JDK vendor, major/minor/build** của JVM chạy analyzer.
- **JDK dùng để compile** (có thể khác JDK chạy scanner).
- **Source/target/release** Java và cách compile sử dụng `--release`.
- **Build tool version** và plugin liên quan.
- **Wrapper distribution** và cơ chế xác minh nguồn tải; khi có, lưu checksum.
- **Toolchain auto-detection** và JDK thực sự được chọn cho từng module.

**Một dự án có thể compile bằng JDK A nhưng chạy analyzer trên JDK B.** Điều này quan trọng nếu analyzer nạp API từ Java runtime, đọc bytecode có version khác hoặc dùng mô hình thư viện tương ứng.

### Khi dùng container

Tên image kiểu `static-analyzer:latest` **không phải định danh bất biến**. Nên lưu **image digest** hoặc artifact định danh nội dung đã chạy; đồng thời giữ các tham số ngoài image như mount, network, config và input files.

Không nên khẳng định cùng image digest sẽ tạo kết quả hoàn toàn giống nhau nếu build còn tải dependency động hoặc scanner gọi dịch vụ quy tắc cập nhật liên tục.

## 6. Dependency, classpath và tóm tắt thư viện

Một phương thức Java có thể được đánh giá khác nhau tùy thư viện mà analyzer nhìn thấy:

```java
final class Adapter {
    static String normalize(String input) {
        return ThirdPartyText.normalize(input);
    }
}
```

`ThirdPartyText` là **API giả định để minh họa**, không phải class có sẵn trong JDK. Nếu:

- Thư viện phiên bản A có thể trả `null`.
- Thư viện phiên bản B bảo đảm trả non-null.
- Scanner lại dùng summary của một phiên bản khác.

thì cảnh báo tại caller có thể thay đổi **dù source của `Adapter` không đổi**.

### Không chỉ lưu direct dependencies

| Thành phần | Cần ghi nhận |
|---|---|
| Direct dependencies | Module/artifact/version khai báo |
| Transitive dependencies | Phiên bản thực tế được giải quyết sau conflict resolution |
| Runtime-only dependencies | Driver, plugin, thư viện chỉ được nạp khi chạy |
| Test dependencies | Khi scope phân tích bao gồm test và test fixtures |
| Platform/BOM | Constraints ảnh hưởng lựa chọn phiên bản |
| Snapshot/dynamic version | Giá trị đã resolve tại lần chạy, không chỉ biểu thức kiểu `1.+` |
| Repository và mirror | Nguồn binary thực, checksum, mirror nội bộ nếu cần |
| Native và plugin | Đường nạp không nhất thiết thể hiện trong classpath compile |

Ví dụ một khai báo version động:

```gradle
dependencies {
    // Minh họa: cách này KHÔNG pin phiên bản cụ thể.
    implementation("org.example:utility:1.+")
}
```

Hai lần build với cùng commit có thể chọn hai phiên bản thư viện khác nhau khi repository có bản phát hành mới. `org.example:utility` trong ví dụ chỉ là **tọa độ minh họa**.

### Tăng tính tái lập

1. Dùng **dependency locking/verification** nếu build system hỗ trợ và dự án đã cấu hình.
2. Ghi **resolved dependency graph**, không chỉ file khai báo.
3. Ghi checksum/hash JAR hoặc danh sách artifact có thể truy hồi.
4. Kiểm tra nguồn binary của runtime classpath thực sự được phân tích.
5. Tách thông tin của **compile, runtime, test, analyzer classpath** nếu chúng khác nhau.

**SBOM** có thể hỗ trợ ghi nhận thành phần nhưng không tự đủ để tái tạo một phép phân tích: cần thêm **tool, scope, config và rule profile**.

## 7. Phiên bản analyzer và rule profile: “cùng công cụ” chưa đủ

Một bộ phân tích có thể có nhiều lớp phiên bản:

- CLI hoặc extension trong IDE.
- Engine phân tích.
- Build plugin.
- Rule pack hoặc security profile.
- Method summaries, type stubs, annotation models.
- Cấu hình rule, mức độ nghiêm trọng, các ngưỡng.
- Dịch vụ server-side phân tích hoặc dữ liệu advisory cập nhật.

Hai lần chạy cùng **tên sản phẩm** không đồng nghĩa có cùng logic phát hiện.

### Một quy tắc có thể thay đổi mà source không đổi

Giả sử rule `NULL_RETURN_FLOW`:

```java
static int unsafe(String name) {
    return name.length();
}
```

Phiên bản rule mới có thể:

- theo dõi thêm nguồn `null` từ một caller;
- phân tích override tốt hơn;
- hiểu annotation nullness khác;
- sửa một false positive cũ;
- thay đổi cách xác định vùng source.

Nếu không lưu **rule set version và các tùy chọn**, một finding mới có thể bị gán nhầm là do commit code mới.

### Những giá trị cần lưu cùng rule

```text
analyzer.name
analyzer.version
analyzer.binary_digest
rules.profile_id
rules.profile_revision hoặc profile_digest
rules.enabled_ids
rules.options
rules.severity_overrides
rules.custom_rules_version
rules.annotation_model_version
```

Đây là **các trường khuyến nghị trong bản ghi**, không phải tên cờ CLI chung cho mọi sản phẩm.

Nếu analyzer phụ thuộc vào server và profile có thể chỉnh sửa sau khi job bắt đầu, nên lưu **profile snapshot hoặc hash nội dung đã áp dụng**, không chỉ tên `default`.

## 8. Phạm vi quét phải được lưu như một đầu vào

Phạm vi (*scope*) bao gồm nhiều hơn tên thư mục:

| Chiều phạm vi | Ví dụ | Tác động |
|---|---|---|
| **Included modules** | `:api`, `:service`, `:library` | Có thể phát hiện dữ liệu đi xuyên module hay không |
| **Excluded paths** | `generated/**`, `test/**` | Cảnh báo bị loại dù code chứa lỗi |
| **Entry points** | Controller, main, listener, scheduled task | Quyết định đường gọi được xem là khả thi |
| **Source vs bytecode** | AST trước compile hoặc `.class` sau compile | Khác độ phân giải kiểu và thư viện |
| **Full vs incremental** | Quét tất cả hay chỉ vùng bị ảnh hưởng | Chi phí và độ bao phủ khác |
| **Security model** | Sources, sinks, sanitizers, trust boundaries | Thay đổi định nghĩa đường dữ liệu nguy hiểm |
| **Call depth/context** | Số cấp liên phương thức, độ nhạy ngữ cảnh | Có thể bỏ sót đường sâu hoặc cảnh báo dư |
| **Language support** | Java language level, generated bytecode | Một số cấu trúc có thể chưa được hiểu |

### Full scan, incremental scan và changed-code gate khác nhau

**Full scan:** bộ phân tích xử lý toàn bộ tập mã/artifact thuộc phạm vi đã định nghĩa.

**Incremental scan:** tận dụng kết quả trước đó và chỉ tính lại phần bị ảnh hưởng, nhưng nếu triển khai đúng cần **làm mất hiệu lực cache/summaries liên quan** khi callee hoặc dependency đổi.

**Changed-code gate:** chính sách báo cáo/chặn build chỉ xét những cảnh báo liên quan mã mới hoặc thay đổi. Nó **không đồng nghĩa** scanner chỉ phân tích các dòng thay đổi; có thể engine quét rộng nhưng gate lọc output.

Ví dụ:

```java
// Module library:
static String sanitize(String value) {
    return value; // Giả sử trước đây đã bảo đảm non-null.
}

// Module service:
static int render(String value) {
    return sanitize(value).length();
}
```

Nếu thư viện thay đổi hợp đồng và bắt đầu trả `null` trong một trường hợp, cảnh báo tại `render` có thể xuất hiện **dù dòng `render` không đổi**. Một incremental analyzer không cập nhật caller có thể bỏ sót hồi quy. Một changed-code gate có thể **không hiển thị finding** vì vị trí cảnh báo không thuộc vùng dòng mới, dù phân tích thực sự phát hiện nó.

Vì vậy, report nên lưu **cả detection scope và reporting/gating scope**.

## 9. Cấu hình, baseline và suppression phải có phiên bản

Một cấu hình scanner có thể quyết định:

```yaml
# Ví dụ minh họa về cấu hình tự định nghĩa.
analysis:
  include:
    - "src/main/java/**"
  exclude:
    - "**/generated/**"
  severity_gate: HIGH
  nullness_default: UNKNOWN
  interprocedural: true
  max_call_depth: 12
  timeout_seconds: 600
```

Đây **không phải** cú pháp cấu hình chuẩn của mọi analyzer. Mục tiêu là nhìn ra những thay đổi có thể làm kết quả khác đi.

Các chi tiết cần ghi:

- Nội dung config **đã resolve**, gồm các file kế thừa hoặc profile mặc định.
- Tùy chọn CLI và các override từ environment/CI.
- Cấu hình của plugin/build tool gọi analyzer.
- Baseline file, suppression list, hash của file và thời điểm áp dụng.
- Cách xử lý annotation, generated code và test scope.
- Quy tắc về level severity và threshold để fail build.

**Baseline** dùng để phân biệt finding đã biết với finding mới. Nó **không thay đổi sự tồn tại của lỗi thực trong source**; nó thay đổi cách **hiển thị/triage/gate**.

### Suppression có thể làm “biến mất” cảnh báo

```java
@SuppressWarnings("some-rule-id")
static void inspect(String value) {
    // Đoạn code minh họa.
}
```

`"some-rule-id"` chỉ là placeholder. Một analyzer có thể:

- hiểu annotation như lệnh suppress;
- bỏ qua hoàn toàn;
- yêu cầu một cơ chế annotation riêng;
- chỉ cho phép suppress trên phạm vi nhất định.

Khi hai lần scan khác nhau, cần biết **suppression có được hỗ trợ và thực sự áp dụng hay không**. Không được giả định mọi giá trị `@SuppressWarnings` đều ảnh hưởng mọi công cụ.

## 10. Môi trường: những khác biệt ít nhìn thấy

Ngay cả cùng commit, JDK và tool, hai job có thể khác:

| Yếu tố | Ví dụ tác động | Cách xử lý |
|---|---|---|
| **OS/filesystem** | Case sensitivity, separator, đường dẫn symbolic link | Ghi OS và path normalization |
| **Locale** | Quy tắc biến đổi chữ, thông báo lỗi | Ghi locale hoặc đặt locale cố định khi phù hợp |
| **Timezone** | Rule xử lý dữ liệu ngày/giờ, timestamp | Ghi timezone hoặc đặt giờ chuẩn cho báo cáo |
| **Encoding** | Source đọc sai ký tự, generated code khác | Ghi charset/compiler options |
| **Environment variables** | Chọn profile, API URL, flag, JDK path | Ghi tên biến và giá trị không nhạy cảm; secret phải bảo vệ |
| **CPU/memory** | Timeout hoặc analyzer giảm mức xử lý khi thiếu tài nguyên | Ghi giới hạn và trạng thái resource |
| **Network** | Tải dependencies, rules, summary, advisory | Dùng cache/lock/digest hoặc ghi snapshot dữ liệu |
| **Working directory** | Glob include/exclude khác | Dùng đường dẫn đã chuẩn hóa, ghi cwd |
| **Concurrency** | Thứ tự finding, nondeterminism ở scheduler/engine | So sánh finding có chuẩn hóa, lưu tùy chọn parallelism |
| **Cache** | Kết quả cũ, invalidation chưa đầy đủ | Ghi loại cache; thử clean scan khi điều tra |

### Environment variables không nên được dump nguyên vẹn

Một lệnh kiểu `env` hoặc `printenv` có thể vô tình đưa:

- API token,
- mật khẩu database,
- private key,
- cookie,
- secret của CI

vào log và artifact lâu dài.

Thay vào đó, lưu **allowlist thông số không nhạy cảm**: tên profile, phiên bản JDK, locale, timezone, tên image/digest, cờ phân tích và trạng thái có/không có một secret khi cần. **Không lưu secret plaintext, không tải toàn bộ environment lên issue tracker**.

Nếu cần chứng minh hai job dùng đúng cùng một secret mà không công khai nó, phải thiết kế cơ chế xác nhận danh tính/version của secret ở hệ quản lý secret; **hash thông thường của secret yếu hoặc giá trị có entropy thấp cũng có thể gây lộ thông tin**, nên không tự đặt ra quy trình hash và công bố mọi secret.

## 11. Analysis manifest: bản ghi tối thiểu cho một lần quét

Một **manifest tái lập** tập hợp metadata của việc phân tích. Ví dụ YAML:

```yaml
# Ví dụ cấu trúc, KHÔNG phải file được tạo trong bài học.
run:
  id: "ci-job-example-1234"
  timestamp_utc: "2026-12-14T02:00:00Z"
  completion: "SUCCESS"
  incomplete_reasons: []

repository:
  commit: "EXAMPLE_FULL_COMMIT_SHA"
  dirty: false
  submodules_pinned: true
  source_tree_digest: "EXAMPLE_TREE_DIGEST"

build:
  system: "Gradle Wrapper"
  version: "EXAMPLE_GRADLE_VERSION"
  compile_jdk: "EXAMPLE_JDK_VENDOR_AND_BUILD"
  source_release: 17
  dependency_lock_digest: "EXAMPLE_DIGEST"
  resolved_classpath_digest: "EXAMPLE_DIGEST"
  bytecode_artifact_digest: "EXAMPLE_SHA256"

analyzer:
  name: "EXAMPLE_ANALYZER"
  version: "EXAMPLE_ANALYZER_VERSION"
  engine_digest: "EXAMPLE_DIGEST"
  rule_profile_digest: "EXAMPLE_DIGEST"
  config_digest: "EXAMPLE_DIGEST"
  baseline_digest: "EXAMPLE_DIGEST"

scope:
  mode: "full"
  source_and_binary: "bytecode-with-source-mapping"
  modules: [":api", ":service"]
  exclusions: ["**/generated/**"]
  entrypoint_profile: "EXAMPLE_ENTRYPOINT_PROFILE"
  timeout_seconds: 600
  max_call_depth: 12

environment:
  os: "EXAMPLE_OS_VERSION"
  image_digest: "EXAMPLE_IMAGE_DIGEST"
  analyzer_jdk: "EXAMPLE_JDK_VENDOR_AND_BUILD"
  locale: "en_US"
  timezone: "UTC"
  network_mode: "EXAMPLE_NETWORK_POLICY"

outputs:
  report_format: "SARIF"
  report_digest: "EXAMPLE_SHA256"
  log_digest: "EXAMPLE_SHA256"
  findings_total: 12
  findings_visible_after_baseline: 3
  exit_code: 0
```

**Tất cả giá trị `EXAMPLE_*` là placeholder**, không phải kết quả quét thực tế. Những trường như `max_call_depth` chỉ có ý nghĩa nếu công cụ thực sự hỗ trợ giới hạn tương ứng; không được ghi một giá trị chỉ vì mẫu có trường đó.

### Điều gì là bắt buộc, điều gì tùy dự án?

**Tối thiểu nên có** commit/snapshot, định danh bộ phân tích, rule/config, phạm vi, artifact/dependencies, môi trường chính, báo cáo và trạng thái chạy.

**Bổ sung tùy rủi ro**: image digest, advisory database revision, source tree hash, classpath checksum, container/IaC snapshot, solver budget, cache state, server profile snapshot.

Một manifest tốt **không nhất thiết phải có hàng trăm trường**, nhưng **mỗi giá trị phải đúng, kiểm tra được và quan trọng cho lần quét ấy**.

### Hash không thay thế file gốc

Hash `SHA-256` giúp đối chiếu hai artifact có cùng nội dung hay không. Tuy nhiên hash **không cung cấp** byte của artifact để dựng lại. Muốn tái chạy phải có **đường truy hồi** tới commit, JAR, config, rule pack hoặc một kho artifact được quản lý.

Nên lưu **tên, định danh nội dung và vị trí truy hồi có quyền truy cập thích hợp**, không lưu chỉ một chuỗi hash rồi giả định mọi thứ có thể tái tạo.

## 12. Minh họa thu thập bằng chứng trong pipeline Gradle

Giả sử dự án Java dùng Gradle Wrapper và một nhiệm vụ analyzer đã được **dự án tự cấu hình**. Một quy trình minh họa:

```bash
# 1. Checkout đúng commit đã chọn trong CI.
git rev-parse HEAD
git status --porcelain=v1 --untracked-files=all

# 2. Ghi lại toolchain.
java -version
./gradlew --version

# 3. Build sạch với dependency và cấu hình đã pin.
./gradlew --no-daemon clean classes

# 4. Chạy nhiệm vụ static analysis DO DỰ ÁN CẤU HÌNH.
# Tên task dưới đây là VÍ DỤ; không phải task Gradle built-in.
./gradlew --no-daemon :app:staticAnalysis

# 5. Lưu báo cáo và log cùng manifest của job.
# CI thu exit status cho từng bước, không chỉ lệnh cuối.
```

**Không chạy các lệnh này trong bài học.** Đây là ví dụ thao tác mà một dự án có thể chuẩn hóa. Nếu module `:app` hoặc task `staticAnalysis` không tồn tại, phải dùng đúng module/task của dự án.

### Vì sao phải phân biệt build và scan?

Một analyzer có thể yêu cầu bytecode đã compile; lúc đó chạy scanner **trước** compile có thể cho:

- classpath chưa đủ;
- thông tin kiểu kém;
- cảnh báo trống hoặc khác;
- thông báo `incomplete`.

Ngược lại, một source scanner không cần build có thể thích hợp chạy sớm trong IDE. Manifest cần ghi **trình tự và đầu vào thực tế**, không áp đặt một pipeline duy nhất cho mọi công cụ.

### Kiểm tra hash trên các hệ điều hành

Ví dụ khi đã có JAR cần đối chiếu:

```bash
# Linux/macOS, nếu có công cụ phù hợp:
sha256sum build/libs/app.jar
```

```powershell
# Windows PowerShell:
Get-FileHash -Algorithm SHA256 -LiteralPath "build\libs\app.jar"
```

Hai lệnh chỉ minh họa cơ chế tính hash. Đường dẫn JAR và shell phải thay bằng artifact thực tế của dự án.

## 13. Lưu báo cáo: đừng chỉ ghi số lượng finding

Một số tổng kiểu `findings_total=12` là **không đủ** để so sánh hai lần chạy. Hai lần đều có 12 finding nhưng có thể **12 vị trí khác nhau**.

Nên lưu:

- **Report đầy đủ** ở định dạng công cụ hỗ trợ, ví dụ SARIF, JSON hoặc XML.
- **Tool/rule identity** cho mỗi finding.
- **Vị trí mã**, gồm file và dòng/khoảng dòng hoặc mã định danh ổn định khi có.
- **Thông tin đường đi/flow**, ví dụ source→sink hoặc caller chain.
- **Severity và trạng thái suppression/baseline**.
- **Số cảnh báo trước và sau lọc**, nếu tool có hai bước.
- **Log, exit code, timeout, số file đã xử lý, các module bị skip**.
- **Hash của báo cáo** và nơi có thể truy hồi.

### SARIF là gì?

**SARIF (Static Analysis Results Interchange Format)** là một định dạng trao đổi kết quả phân tích tĩnh, có thể chứa thông tin về tool, rule, vị trí và một số luồng thực thi liên quan. Tuy nhiên **không phải mọi analyzer đều xuất SARIF đầy đủ**, và không phải mọi trường thông tin mong muốn đều luôn có.

Một manifest có thể dùng `report_format: SARIF`, nhưng phải xác minh **file SARIF thật đã được tạo và lưu**, chứ không chỉ chọn tên định dạng trong một file YAML.

### Thành công của job chưa chứng minh scan hoàn chỉnh

Phân biệt:

```text
Job exit_code = 0
  ≠ đã đọc mọi module
  ≠ solver đã giải mọi đường
  ≠ không có rule bị bỏ qua
  ≠ không có false negative
```

Một số analyzer có thể hoàn thành thành công dù đã **bỏ qua file không hỗ trợ**, gặp **timeout ở rule con**, thiếu **dependency resolution** hoặc chạy chỉ changed-code mode. Cần lưu warning/incomplete status riêng, ngoài exit code.

## 14. So sánh hai lần chạy sao cho công bằng

Giả sử có hai run:

| Yếu tố | Run A | Run B |
|---|---|---|
| Commit | `C1` | `C1` |
| Analyzer | `2.x` | `2.x` |
| Rules | `R1` | `R2` |
| Scope | full | changed-files |
| Classpath | đủ `:lib` | thiếu `:lib` |
| Findings báo cáo | 8 | 3 |

**Không có căn cứ để kết luận “mã tốt hơn” từ 8 giảm còn 3**: commit không đổi, nhưng rule set, scope và classpath đều khác.

### Một thứ tự điều tra hữu ích

1. So **commit và dirty state**; dừng so sánh trực tiếp nếu nguồn khác mà chưa giải thích.
2. So **artifact và resolved dependencies**.
3. So **analyzer/rule pack/annotation model/config/baseline**.
4. So **detection scope**, không chỉ danh sách file trong báo cáo.
5. So **môi trường, limit, timeout, incomplete status**.
6. Sau khi điều kiện tương đương, đối chiếu **từng finding**, đường đi và cảnh báo.

### Chuẩn hóa finding để tránh nhiễu

Khi so sánh, một khóa ghép tham khảo có thể là:

```text
(rule_id, repository_relative_path, logical_location, dataflow_signature)
```

Trong đó:

- `repository_relative_path` tránh nhiễu từ `C:\agent\work` so với `/home/runner/work`.
- `logical_location` có thể là tên phương thức/vùng mã ổn định hơn số dòng.
- `dataflow_signature` giúp phân biệt nhiều đường cùng một sink.

Đây là **heuristic**, không phải ID duy nhất đúng trong mọi hệ thống. Di chuyển dòng, rename file, thay call graph hay thay engine có thể làm fingerprint khác. Khi dùng cơ chế fingerprint của tool, phải hiểu tính ổn định và cách nâng version.

### Đừng đòi hash báo cáo bằng nhau nếu thứ tự không ổn định

Hai lần chạy có thể đưa ra **cùng tập finding** nhưng:

- thứ tự phần tử JSON khác;
- timestamp/report ID khác;
- đường dẫn tuyệt đối khác;
- thời gian xử lý khác;
- log của các thread phân tích đan xen khác nhau.

Vì thế hãy phân biệt:

1. **Bitwise reproducibility**: byte-for-byte artifact/report giống nhau.
2. **Finding-set reproducibility**: cùng bộ rule và tập finding sau chuẩn hóa.
3. **Conclusion reproducibility**: cùng kết luận rule theo phạm vi được xác định.

Mức 2 và 3 có thể đạt dù report thô không giống từng byte. Mức nào được yêu cầu cần ghi rõ trong quy trình.

## 15. Cùng commit, khác kết quả: ba tình huống chẩn đoán

### Tình huống A — Cảnh báo NPE “biến mất” khi đổi dependency

Mã caller:

```java
static int length(String raw) {
    String cleaned = ExternalCleaner.clean(raw);
    return cleaned.length();
}
```

`ExternalCleaner` là thư viện giả định. Ở phiên bản cũ, `clean(null)` có thể trả `null`; phiên bản mới luôn trả `""`. Nếu local quét với JAR cũ còn CI quét JAR mới, hai kết quả khác nhau **có thể đều đúng với dependency riêng của mỗi bên**.

Điều cần lưu: **resolved JAR/hash**, contract/summary đã dùng và **runtime dependency thực tế**. **Không nên đánh nhãn false positive chỉ từ việc CI không báo**.

### Tình huống B — Cùng bytecode, profile rule khác

Một rule về resource leak bị tắt ở IDE nhưng bật trên CI. Chênh lệch cảnh báo đến từ **rule selection**, không phải tính khả thi của đường code.

Điều cần lưu: profile ID, revision/digest, enabled rules, severity overrides, suppression và baseline.

### Tình huống C — CI phân tích thay đổi, local quét đầy đủ

Local phát hiện dòng dereference ở module `:service`. PR chỉ sửa method summary trong `:library`. CI báo “không có finding mới” vì changed-code gate chỉ hiển thị vùng dòng đã đổi.

Đây không nhất thiết là kết luận “an toàn”. Muốn đánh giá cần biết:

- engine có phân tích lại caller bị ảnh hưởng không;
- finding đã được phát hiện nhưng bị ẩn bởi gate không;
- baseline và vị trí finding có đổi không;
- policy thực sự yêu cầu **zero new findings** hay **zero reachable critical bugs**.

## 16. Cache, tính không xác định và dữ liệu bên ngoài

Một lần phân tích có thể dùng **cache** để tiết kiệm thời gian. Cache không nhất thiết gây sai, nhưng nếu invalidation sai có thể làm kết quả cũ sống sót sau thay đổi.

### Khi nghi ngờ cache

1. Ghi thông tin cache mode: bật/tắt, key, version và trạng thái hit/miss nếu tool cho biết.
2. Chạy lại **clean scan** trên cùng commit/artifact, không chỉnh sửa code giữa hai lần.
3. So sánh report và incomplete status với incremental scan.
4. Nếu clean và incremental khác, kiểm tra **dependency graph, invalidation của summary/caller** và giới hạn tính toán.

Không tự kết luận “cache là nguyên nhân” trước khi kiểm tra khác biệt cấu hình và tool version.

### Dữ liệu cập nhật bên ngoài repository

Ví dụ scanner SCA tra advisory database:

```text
Ngày scan A: vulnerability-feed revision F1
Ngày scan B: vulnerability-feed revision F2
Commit: C1 ở cả hai lần
Dependency: cùng artifact D1
```

Feed có thể được bổ sung advisory mới hoặc chỉnh sửa phạm vi phiên bản bị ảnh hưởng. Kết quả thay đổi **không có nghĩa source hay dependency đã đổi**. Để tái lập, cần ghi **feed snapshot/revision** hoặc nhận diện rõ đó là dữ liệu không thể pin của dịch vụ.

Với engine dựa vào server, profile, heuristic hoặc rule pack được cập nhật phía server cũng là một **đầu vào cần nhận diện**.

## 17. Bảo mật và quản trị khi lưu bằng chứng

“Lưu mọi thứ” là hướng đi sai nếu nó đưa secret hoặc dữ liệu nhạy cảm vào artifact có thời hạn lưu lâu dài.

### Nên lưu

- Commit SHA, tree/snapshot fingerprint khi cần.
- Phiên bản và digest của analyzer, JDK, build image, JAR quan trọng.
- Cấu hình **không chứa secret** hoặc digest + đường truy hồi an toàn.
- Bản ghi những key cấu hình nhạy cảm **được cấp thông qua hệ secret**, không phải giá trị thực.
- Báo cáo đã xử lý thông tin nhạy cảm, số liệu scan, trạng thái hoàn thành.
- Trách nhiệm truy cập, thời gian retention và dữ kiện cần thiết để chạy lại.

### Không nên đưa vào log/issue công khai

- Mật khẩu, token API, private key, secret variable của CI.
- URL có query chứa credential hoặc session token.
- Dữ liệu khách hàng trong payload hoặc stack trace.
- Bản dump environment đầy đủ.
- Nội dung file cấu hình có secret chỉ vì muốn “reproduce”.
- Mã nguồn nội bộ hoặc dependency private vượt quyền truy cập được cấp.

Khi cần lưu artifact có quyền truy cập hạn chế, dùng kho artifact phù hợp với chính sách nội bộ, kiểm soát quyền, mã hóa khi cần và lịch retention. **Bằng chứng tái lập phải có thể truy hồi bởi người được phép**, không phải được công khai cho tất cả.

### Lưu tên công cụ và kết quả không thay thế provenance

Để biết một report từ đâu, cần liên kết:

```text
Report ID
  -> CI job ID
  -> commit + build artifact digest
  -> analyzer digest + config/rule digest
  -> environment/image + scope
  -> log và trạng thái run
```

Chuỗi liên kết này là một dạng **provenance** cho kết quả phân tích. Nó giúp giải thích finding khác nhau, kiểm toán policy và lặp lại phép phân tích nếu artifact còn được lưu.

## 18. Quy trình tái lập một finding trong nhóm phát triển

Giả sử PR CI chặn vì một rule `POSSIBLE_NULL_DEREFERENCE` nhưng IDE của người sửa không hiển thị.

### Bước 1 — Thu thập bằng chứng CI

Ghi:

- commit và trạng thái sạch/dirty của job;
- build ID và artifact hash;
- analyzer/plugin/rule profile;
- scope và loại scan;
- thông báo lỗi/timeout;
- finding đầy đủ và đường dữ liệu nếu có.

### Bước 2 — Xác nhận local đang ở cùng snapshot

Kiểm tra `git rev-parse HEAD` và `git status`. Nếu làm từ feature branch còn thay đổi chưa commit, local **không** là bản sao của CI.

### Bước 3 — Đồng bộ toolchain và dependencies

Sử dụng đúng JDK/build wrapper, lockfile và classpath; không để IDE tự dùng một thư viện khác vì cache local. Với source/bytecode scan, bảo đảm compile output đúng.

### Bước 4 — Đồng bộ rules và phạm vi

Kiểm tra:

- Rule enabled hay suppressed?
- Nullness default/annotation model có giống CI?
- File/module có trong scope không?
- Local có chạy interprocedural hay chỉ local inspection?
- Có dùng full scan hay incremental cache không?

### Bước 5 — Chạy lại và so finding có chuẩn hóa

Không chỉ so tổng số lỗi. Dùng rule ID, vùng mã, flow và kết quả hoàn thành. Nếu report khác, ghi **một biến khác biệt** rồi thay đổi có kiểm soát để tìm nguyên nhân.

### Bước 6 — Kiểm chứng finding

Một cảnh báo **đã tái lập trong analyzer** vẫn có thể cần:

- chứng minh đường runtime khả thi;
- đầu vào cụ thể để tái hiện NPE/overflow;
- xác minh annotation/library summary;
- kiểm tra false positive do abstraction.

### Bước 7 — Sửa và tạo hồi quy

Đặt test cho **hành vi mong muốn**, chạy phân tích dưới cùng profile, và so kết quả trước/sau. Nếu sửa chỉ đổi suppression mà không đổi hành vi, ghi rõ đây là quyết định **triage/policy**, không phải sửa lỗi runtime.

### Bước 8 — Đóng finding với provenance

Gắn commit sửa, CI job thành công, rule/profile, artifact hash và liên kết báo cáo. Không dùng câu “đã chạy lại trên máy cá nhân” làm bằng chứng duy nhất khi các yếu tố đầu vào chưa khớp.

## 19. Bài tập tự kiểm tra

Các câu hỏi dưới đây giả định đang đánh giá một công cụ phân tích Java theo tập rule đã xác định. Nếu thiếu thông tin, hãy nêu **điều cần xác minh**.

### Bài A — Commit giống, mã chưa chắc giống

CI và local đều trả `git rev-parse HEAD = C1`. Máy local có thay đổi trong `src/main/java` chưa commit. Có thể coi hai lần scan phân tích cùng source snapshot không?

### Bài B — Branch là đủ?

Hai job đều ghi `branch=main` nhưng chạy ở hai thời điểm khác nhau. Vì sao không đủ để so sánh?

### Bài C — Bytecode cũ

Source đã thêm kiểm tra `if (s == null) return 0;` nhưng scanner bytecode vẫn báo NPE ở `s.length()`. Trước khi gọi cảnh báo sai, nên kiểm tra điều gì?

### Bài D — Dependency động

Build khai báo version `2.+` cho một thư viện. Cùng commit có bảo đảm chọn cùng JAR sau hai tháng không? Cần lưu những bằng chứng nào?

### Bài E — Đổi rule profile

Không thay mã, rule set được cập nhật và nhiều finding mới xuất hiện. Có được khẳng định các bug này mới được đưa vào source ở commit hiện tại không?

### Bài F — Full vs incremental

Một phương thức thư viện đổi hậu điều kiện từ NON_NULL sang MAYBE_NULL. Caller không sửa. Vì sao phân tích chỉ các file thay đổi có thể bỏ sót lỗi tại caller?

### Bài G — Exit code 0

Analyzer kết thúc với exit code 0 nhưng log ghi hai module bị skip do thiếu classpath. Đã có thể kết luận full scan thành công về mặt coverage chưa?

### Bài H — Hai báo cáo cùng 12 finding

Run A và B đều ghi `findings_total=12`. Có đủ để nói hai lần scan cho kết quả tương đương không?

### Bài I — Báo cáo SARIF khác hash

Hai report chứa cùng tập rule/location/flow sau chuẩn hóa nhưng khác timestamp và thứ tự JSON. Có thể coi chúng tương đương ở mức finding-set không?

### Bài J — Biến môi trường chứa token

Nhóm định đưa đầu ra của lệnh `printenv` vào artifact CI để tái lập cấu hình. Nguy cơ gì? Cách ghi phù hợp hơn?

### Bài K — Hash và khả năng truy hồi

Manifest chỉ ghi `sha256=...` của một JAR đã bị xóa, không có artifact repository hay nguồn tái dựng. Có đủ để tái lập scan không?

### Bài L — Advisory được cập nhật

SCA đưa thêm cảnh báo trên cùng commit và cùng dependency version. Khi nào điều này là bình thường?

### Bài M — Trạng thái suppress

Local có annotation suppression mà CI dùng một engine không hiểu annotation đó. Điều này có thể giải thích khác biệt nào?

### Bài N — Thế nào là tái hiện được bug?

Một cảnh báo NPE xuất hiện ổn định mỗi lần quét, nhưng không có đầu vào JVM nào được tìm ra khiến dereference xảy ra. Đã chứng minh bug runtime chưa?

### Đáp án và giải thích

| Bài | Đáp án |
|---|---|
| **A** | **Không.** `HEAD` giống nhau nhưng working tree khác. Cần checkout sạch hoặc lưu đầy đủ snapshot/patch được phép lưu. |
| **B** | Tên nhánh có thể trỏ tới commit khác theo thời gian. Cần **commit SHA** và trạng thái nguồn thực tế. |
| **C** | Kiểm tra binary hash, clean build, source-to-bytecode mapping và artifact scanner đã đọc. Source mới không chứng minh binary mới. |
| **D** | **Không.** Version động có thể resolve khác. Lưu lock/resolved graph, JAR/hash và repository/source của artifact. |
| **E** | **Không.** Finding mới có thể do thay engine/rule. So profile và rule version trước khi gán nguyên nhân cho code. |
| **F** | Thay đổi callee ảnh hưởng caller qua summary/return value. Incremental scan cần cập nhật các phụ thuộc và caller chịu tác động. |
| **G** | **Chưa.** Exit code chỉ là một tín hiệu. Log cho biết scope không đầy đủ; cần trạng thái incomplete và phạm vi module thực tế. |
| **H** | **Không.** Hai tập finding có thể khác hoàn toàn. Phải so rule, vị trí, flow và suppression/baseline. |
| **I** | **Có thể**, nếu định nghĩa tương đương là **finding-set** và tất cả finding đã chuẩn hóa khớp; không nhất thiết bitwise reproducibility. |
| **J** | Có thể lộ password, token, private key. Dùng allowlist các key không nhạy cảm, identity của secret theo chính sách và kho artifact có quyền truy cập. |
| **K** | **Không.** Hash giúp xác thực byte, không tái tạo byte. Cần artifact/snapshot có thể truy hồi. |
| **L** | Advisory feed hoặc mapping affected versions được cập nhật. Lưu revision/snapshot của dữ liệu SCA nếu có để giải thích. |
| **M** | CI có thể hiển thị finding mà local đã suppress; cần biết rule và cơ chế suppression được hỗ trợ thật. |
| **N** | **Chưa.** Tái lập cảnh báo tĩnh khác với có phản ví dụ runtime. Cần thêm xác minh đường đi, ngữ nghĩa mô hình và đầu vào. |

## 20. Checklist cuối cùng: hồ sơ một lần phân tích đáng tin

Trước khi một báo cáo phân tích tĩnh được dùng để review hoặc chặn CI, kiểm tra:

1. **Commit và nguồn:** Có commit SHA, working tree state và snapshot các thay đổi ngoài commit không?
2. **Artifact:** Analyzer đọc source hay bytecode nào, hash của output build là gì?
3. **Dependencies:** Có resolved classpath, transitive dependencies, JDK và generated code đúng phiên bản không?
4. **Tool:** Tên, engine/plugin, version/digest và rule pack đã được chốt chưa?
5. **Rules/config:** Có profile snapshot, options, annotation models, exclusions, suppressions và baseline không?
6. **Phạm vi:** Module, source roots, test scope, entry points, detection mode và reporting gate có được tách rõ không?
7. **Môi trường:** OS, image digest, compiler/analyzer JDK, locale, timezone và network dependency có liên quan đã được ghi chưa?
8. **Ngân sách:** Timeout, memory, call depth, cache và trạng thái incomplete có được lưu không?
9. **Đầu ra:** Có report nguyên bản, log, số finding trước/sau lọc, hash và exit code không?
10. **Tương đương:** Cần byte-identical, same finding set hay same conclusion; có chuẩn hóa path/ordering không?
11. **Bảo mật:** Đã loại secret, dữ liệu cá nhân và config nhạy cảm khỏi log/manifest công khai chưa?
12. **Khả năng truy hồi:** Commit, JAR, config, rule profile và report có còn tồn tại trong kho được phép truy cập không?
13. **Kiểm chứng:** Cảnh báo đã được phân tích về đường đi thật, false positive và giả định mô hình chưa?
14. **Hồi quy:** Khi sửa lỗi, đã có test hành vi mong muốn và báo cáo mới theo profile tương đương chưa?

**Ghi nhớ:** Để tái lập một lần phân tích tĩnh Java, **commit là điểm neo, không phải toàn bộ câu trả lời**. Cần lưu **mã/bytecode đã phân tích, phiên bản công cụ và luật, resolved dependency/classpath, cấu hình/suppression, phạm vi, môi trường, giới hạn và đầu ra có thể truy hồi**. Chỉ khi những yếu tố đó được đối chiếu mới có cơ sở phân biệt **lỗi mới trong mã, thay đổi trong bộ phân tích, khác biệt hạ tầng hoặc kết quả chưa hoàn chỉnh**. Và dù báo cáo tái lập hoàn hảo, vẫn phải kiểm tra riêng liệu cảnh báo có phản ánh **một vi phạm Java khả thi trong phạm vi thuộc tính đã xác định** hay không.
