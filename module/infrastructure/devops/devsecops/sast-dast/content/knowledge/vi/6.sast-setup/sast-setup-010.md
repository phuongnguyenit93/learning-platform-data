# Chẩn đoán lỗi biên dịch, thiếu classpath và ngôn ngữ chưa được hỗ trợ

## Mục tiêu bài học

Một pipeline **SAST (Static Application Security Testing)** có thể báo thành công về mặt chạy lệnh nhưng lại phân tích sai phiên bản, bỏ qua một module, thiếu thư viện hoặc không có bộ quy tắc phù hợp với ngôn ngữ của dự án. Ngược lại, một job thất bại không nhất thiết chứng tỏ mã có lỗ hổng: nguyên nhân có thể là JDK sai phiên bản, dependency chưa tải, bước sinh mã chưa chạy, classpath không đầy đủ hoặc bộ phân tích chưa hỗ trợ một loại tệp.

Trong module **DEVSECOPS_SAST_DAST**, mục tiêu là phân biệt SAST với **DAST (Dynamic Application Security Testing)**, lựa chọn kỹ thuật để phát hiện lỗ hổng trong mã và ứng dụng đang chạy, đọc và xác minh kết quả, xử lý cảnh báo sai rồi tích hợp **Semgrep**, **CodeQL** và **ZAP** vào **CI/CD**. Bài này tập trung vào phần **thiết lập SAST**: tìm nguyên nhân khiến quá trình quét không thực sự bao phủ mã cần kiểm tra.

Sau khi học xong, bạn có thể:

1. Phân biệt **lỗi biên dịch**, **lỗi tạo cơ sở dữ liệu/phân tích mã**, **thiếu classpath/module path** và **ngôn ngữ hoặc cú pháp chưa được hỗ trợ**.
2. Xác định khi nào Semgrep có thể phân tích mã **không cần build**, và khi nào CodeQL hoặc cấu hình phân tích khác cần quan sát quá trình build hay có metadata phù hợp.
3. Thu thập đủ bằng chứng để tái hiện: commit, công cụ, phiên bản, runner, lệnh, log, dependency, phạm vi được phân tích.
4. Xử lý có kiểm soát các tình huống Maven/Gradle, JDK, generated source, annotation processor, monorepo và module không được trích xuất.
5. Báo cáo rõ phần **chưa được kiểm tra**, thay vì gắn nhãn “không có lỗ hổng” khi scanner không chạy đúng.

## 1. “Scan thất bại” không phải một loại lỗi duy nhất

SAST có nhiều bước, và mỗi bước có thể thất bại khác nhau:

~~~mermaid
flowchart TD
    A["Chọn repository, commit, ngôn ngữ và rule"] --> B["Đọc tệp, xác định ngôn ngữ"]
    B --> C["Parse mã / tạo biểu diễn trung gian"]
    C --> D{"Chế độ phân tích có cần build/extraction?"}
    D -->|Có| E["Chuẩn bị JDK/toolchain, dependency, classpath, generated code"]
    E --> F["Build được quan sát / tạo database phân tích"]
    D -->|Không| G["Phân tích trực tiếp nguồn được hỗ trợ"]
    F --> H["Chạy rule/query và tạo findings"]
    G --> H
    H --> I["Kiểm tra coverage, lỗi bỏ qua và artifact"]
~~~

Một lỗi ở bước B hoặc C khác với một lỗi ở bước E hoặc F, và cả hai đều khác với một query chạy được nhưng không phát hiện dữ liệu. Đừng bắt đầu bằng cách thay đổi toàn bộ pipeline; trước tiên xác định **bước đầu tiên không đạt**.

| Triệu chứng | Nhóm nguyên nhân có thể | Điều cần kiểm tra trước |
| --- | --- | --- |
| `javac: cannot find symbol`, `package ... does not exist` | Mã không biên dịch vì thiếu dependency, source path, generated code, module hoặc phiên bản API | Lệnh build chuẩn có thành công ở cùng commit và môi trường không? |
| `UnsupportedClassVersionError` hoặc thông báo class file version | Không khớp JDK/JRE hoặc phiên bản bytecode | Phiên bản `java`, `javac`, JDK được chọn và mức target của build |
| Lỗi parser ở một tệp với cú pháp mới | Parser của scanner chưa hỗ trợ phiên bản cú pháp, chọn nhầm ngôn ngữ hoặc file trộn ngôn ngữ | Đuôi tệp, file thực tế, phiên bản scanner, khả năng parser tương ứng |
| Scanner báo “unsupported language” | Ngôn ngữ không nằm trong danh sách được hỗ trợ ở phiên bản/chế độ đang dùng | Danh sách ngôn ngữ, rule/query pack và cấu hình chạy |
| CodeQL database tạo được nhưng gần như không có mã ứng dụng | Build không chạy qua phần mã cần quét, bước trích xuất thiếu module hoặc chế độ build không phù hợp | Build log, nguồn đã trích xuất và phạm vi database |
| Semgrep chạy xong nhưng 0 finding trên một module | Có thể thực sự không khớp rule; cũng có thể sai cấu hình, đường dẫn bị exclude hoặc không có parser/rule phù hợp | Số tệp được quét, rule đã tải, lỗi parsing, include/exclude |
| Quét bị hết thời gian hoặc bộ nhớ | Runner thiếu CPU/RAM, query quá nặng, build lâu hoặc quá nhiều module | Phân biệt timeout của build, extraction và analysis; đo tài nguyên |
| Chỉ có cảnh báo trên mã generated hoặc dependency | Phạm vi quét không phù hợp, quy tắc quá rộng hoặc mô hình thư viện chưa đúng | Xác định quyền sở hữu mã, mức ưu tiên và cấu hình exclude có lý do |

Các chuỗi lỗi chỉ là **dấu hiệu khởi đầu**, không phải chẩn đoán cuối cùng. Cùng một thông điệp “cannot find symbol” có thể đến từ thiếu classpath, sai JDK, bỏ qua code generation hoặc đơn giản là lỗi mã nguồn.

### 1.1. Bốn trạng thái kết quả cần tách riêng

| Trạng thái | Nghĩa đúng | Hành động |
| --- | --- | --- |
| **SCAN_COMPLETED** | Công cụ kết thúc hợp lệ trên phạm vi được xác minh; có thể có hoặc không có finding | Lưu kết quả, phạm vi, rule/query và phiên bản |
| **SCAN_FAILED** | Parser, build, extractor, query hoặc công cụ gặp lỗi khiến nhiệm vụ không hoàn tất | Xác định pha lỗi, sửa nguyên nhân, chạy lại |
| **COVERAGE_INCOMPLETE** | Scanner hoàn thành phần nào đó nhưng còn module, tệp, ngôn ngữ hoặc rule chưa được áp dụng | Lập danh sách phần thiếu, owner, phương án bù và lịch chạy lại |
| **NOT_SUPPORTED / NOT_EXECUTED** | Ngôn ngữ/chế độ không được hỗ trợ, không có rule, hoặc bước quét bị bỏ qua | Ghi lý do và dùng kỹ thuật khác; không biến thành “0 lỗ hổng” |

**Không có finding** chỉ là quan sát từ những kiểm tra đã thực hiện. Một lỗi extraction không phải false positive, cũng không phải bằng chứng mã an toàn.

## 2. Semgrep và CodeQL có yêu cầu thiết lập khác nhau

Mặc dù đều là SAST, Semgrep và CodeQL không dùng cùng một quy trình xử lý mã.

| Tiêu chí | Semgrep | CodeQL |
| --- | --- | --- |
| **Cách vận hành phổ biến** | Quét mã nguồn với rule theo cú pháp/ngữ nghĩa được công cụ hỗ trợ | Tạo cơ sở dữ liệu biểu diễn mã, chạy query trên database đó |
| **Có cần biên dịch ứng dụng không?** | Quét pattern/taint theo mã nguồn thường **không đòi build ứng dụng**; một số tính năng phân tích và ngữ cảnh có yêu cầu riêng | **Tùy ngôn ngữ, chế độ build và phiên bản công cụ**. Một số phân tích dùng build được quan sát; một số ngôn ngữ/chế độ có thể phân tích không cần build đầy đủ |
| **Lỗi hay gặp** | Parser không hiểu cú pháp, file không được chọn, rule không đúng ngôn ngữ, thiếu metadata cho tính năng nâng cao | Sai toolchain/build command, dependency/classpath thiếu, extract không đủ module, database hoặc query không phù hợp |
| **Điều cần xác nhận** | Ngôn ngữ tệp, rule đã tải, include/exclude, tệp được quét, lỗi parsing | Ngôn ngữ/chế độ tạo database, build/extraction log, số mã nguồn trích xuất, query suite |
| **Một “pass” có ý nghĩa gì?** | Rule đã chạy trên các tệp được xử lý, không tự nói mọi chương trình đã được mô hình đầy đủ | Query chạy trên phần mã có trong database, không tự xác nhận toàn repository được trích xuất |

Không nên khẳng định “CodeQL luôn cần compile” hoặc “Semgrep không bao giờ cần dependency”. Khả năng hỗ trợ **thay đổi theo ngôn ngữ, rule, tính năng và phiên bản**. Trước khi dùng một chế độ tự động, cần đối chiếu tài liệu phiên bản đang cài và xem log thực tế của chính job.

### 2.1. Ba câu hỏi để chọn đường chẩn đoán

**Câu hỏi 1:** Công cụ có **đọc/nhận diện được tệp** không? Nếu không, kiểm tra đường dẫn, định dạng tệp, exclude và hỗ trợ ngôn ngữ.

**Câu hỏi 2:** Công cụ có **parse/trích xuất được mã** không? Nếu không, kiểm tra cú pháp, version, generated code, build mode và các lỗi compiler.

**Câu hỏi 3:** Có **rule/query phù hợp và thực sự chạy** trên mã đã nhận diện không? Nếu không, sửa cấu hình hoặc ghi phạm vi chưa được phân tích; đừng giải thích 0 finding như một kết quả kiểm tra bảo mật hoàn chỉnh.

## 3. Thu thập bằng chứng trước khi sửa lỗi

Một chẩn đoán tốt có thể tái hiện. Trước khi thay đổi JDK, rule hoặc classpath, ghi:

- **Nguồn mã:** repository, commit SHA, branch/tag, các module được yêu cầu; dùng cùng commit để so sánh local và CI.
- **Nền tảng:** runner image, hệ điều hành, kiến trúc CPU, thư mục làm việc, quyền truy cập, giới hạn bộ nhớ và thời gian.
- **Toolchain:** phiên bản Semgrep/CodeQL CLI, Java/JDK, Maven/Gradle hoặc công cụ build tương ứng; phiên bản dependency manager.
- **Lệnh thực thi:** build command, lệnh scan, language mode, source root, rule/query pack, đường dẫn output; che mọi secret.
- **Log theo pha:** dependency resolution, compile, extraction, database creation, query analysis và scan summary.
- **Phạm vi thực tế:** số tệp/module được xử lý, tệp bị bỏ qua, ngôn ngữ được nhận diện, cảnh báo parser và timeout.
- **Môi trường:** proxy, artifact registry, package repository, cache, biến môi trường quan trọng **không chứa giá trị bí mật**.

### 3.1. Mẫu phiếu chẩn đoán

~~~yaml
# Mẫu hồ sơ sự cố, không phải cấu hình Semgrep hoặc CodeQL.
incident:
  id: "SAST-SETUP-014"
  service: "order-api"
  commit: "abc1234"
  environment: "CI Linux runner"
  tool: "CodeQL CLI"
  tool_version: "<điền từ công cụ đã chạy>"
  language: "Java"
  build_system: "Maven wrapper"
  phase_failed: "build/extraction"
  symptom: "cannot find symbol: GeneratedMapper"
  expected_modules: ["api", "service", "common"]
  observed_modules: ["common"]
  suspected_causes:
    - "Annotation processor chưa chạy"
    - "Classpath giữa các module chưa đầy đủ"
  evidence_references:
    - "<run ID/build log được phân quyền>"
    - "<scan/extraction summary>"
  current_status: "COVERAGE_INCOMPLETE"
  owner: "Backend + AppSec"
  next_action: "Tái hiện build ở đúng commit, kiểm tra code generation"
~~~

Các tên và giá trị trên là **giả định để học**, không được dùng làm báo cáo đã xác minh. Nhật ký CI có thể chứa URL nội bộ, token hoặc đường dẫn nhạy cảm; phải khử bí mật và giới hạn người xem trước khi chia sẻ.

## 4. Runbook chẩn đoán theo từng pha

~~~mermaid
flowchart TD
    A["SAST lỗi, ít findings bất thường hoặc scan 0 tệp"] --> B["Xác nhận đúng commit, cwd, target và phiên bản"]
    B --> C{"Tệp/ngôn ngữ có được nhận diện?"}
    C -->|Không| D["Kiểm tra ignore, mapping ngôn ngữ, parser, file format"]
    C -->|Có| E{"Scanner có yêu cầu build/extraction?"}
    E -->|Có| F["Tái hiện build chuẩn và kiểm tra JDK/dependency/classpath"]
    F --> G{"Build và extraction đầy đủ?"}
    G -->|Không| H["Sửa nguyên nhân: wrapper, registry, module, generated sources"]
    G -->|Có| I["Xác minh database, rule/query, phạm vi thực tế"]
    E -->|Không| I
    D --> I
    H --> I
    I --> J{"Đã đạt planned scope?"}
    J -->|Không| K["Ghi COVERAGE_INCOMPLETE + test bù + owner"]
    J -->|Có| L["Chạy lại, lưu findings và evidence"]
~~~

### Bước 1 — Xác nhận đúng nguồn và môi trường

Một lỗi thường bị bỏ qua là **lệnh chạy ở sai thư mục làm việc**. Ví dụ repository chứa `backend/` và `frontend/` nhưng scanner chỉ nhận `backend/service-a/`. Trước khi chỉnh rule, kiểm tra source root, commit, paths, language filter và file ignore.

Các lệnh thăm dò ở dưới chỉ được chạy **trong môi trường và repository được phép**, nhằm đọc thông tin. Chúng không thay thế việc kiểm tra log và không được tự ý chạy trên hệ thống bên ngoài:

~~~sh
# Ví dụ trên shell POSIX; trên Windows dùng lệnh tương đương.
git rev-parse HEAD
java -version
javac -version
./mvnw -version
./gradlew --version
semgrep --version
codeql version
~~~

Chỉ dùng `./mvnw` khi dự án thực sự có Maven Wrapper; dùng `./gradlew` khi có Gradle Wrapper. Nếu dự án không sử dụng Java thì các lệnh Java/Maven/Gradle **không áp dụng**. Việc tự chạy bản cài đặt toàn cục khác với phiên bản wrapper có thể làm kết quả local khác CI.

### Bước 2 — Phân tách lỗi build ứng dụng với lỗi scanner

Tại **đúng commit và môi trường tương đương CI**, kiểm tra build chính thức của dự án có chạy được không. Với dự án Maven sử dụng wrapper, có thể dùng:

~~~sh
# Minh họa cho dự án Maven/Java đã được phép build;
# compile không thay thế toàn bộ kiểm thử của project.
./mvnw -B -DskipTests compile
~~~

Với Gradle:

~~~sh
# Chọn task mà dự án thật sự dùng để biên dịch nguồn cần quét.
./gradlew compileJava
~~~

Nếu bản build chuẩn **không thành công**, xác minh lỗi build trước. Nếu build chuẩn thành công nhưng CodeQL extraction lỗi, tập trung vào **khác biệt lệnh chạy, môi trường, visibility của process hoặc chế độ extraction**. Không mặc nhiên kết luận CodeQL “không hỗ trợ Java”.

**Lưu ý:** `-DskipTests` trong Maven chỉ thay đổi hành vi test theo plugin/phases được chạy; không phải phép sửa lỗi compile. Việc rút ngắn build phải dựa trên phạm vi cần phân tích: một số module, generated code hoặc annotation processors có thể đòi phase/task khác. Đừng bỏ plugin sinh mã hoặc loại bỏ module chỉ để scanner có exit code xanh.

### Bước 3 — Tìm lỗi đầu tiên, không chỉ lỗi cuối

Trong log Maven hoặc Gradle, một loạt `cannot find symbol` có thể là **hậu quả** của một lỗi nằm trước, như:

1. Không tải được dependency vì registry/proxy hoặc thiếu quyền truy cập.
2. Build profile không bật nên bước sinh class hoặc client chưa chạy.
3. JDK đang dùng không tương thích với `sourceCompatibility` hoặc `--release`.
4. Module phụ thuộc chưa build, artifact chưa publish hoặc task chạy sai thứ tự.
5. Annotation processor không được kích hoạt hoặc không chạy theo cấu hình được phép.
6. Path có phân biệt chữ hoa/chữ thường khác giữa Windows và Linux.

Sửa nguyên nhân gốc thay vì thêm ngẫu nhiên JAR vào classpath. Từng thay đổi cần có lý do, build lại và so sánh số module đã được phân tích.

### Bước 4 — Xác minh chính kết quả trích xuất/quét

Sau khi sửa build, cần kiểm tra scanner đã **thực sự thu được phần mã mong đợi**: module, package, language, source-root, rule/query set và warnings. Một database được tạo thành công nhưng chỉ chứa mã thư viện hoặc phần nhỏ repository vẫn chưa đủ để kết luận về ứng dụng.

## 5. Lỗi biên dịch: phân loại nguyên nhân

### 5.1. Sai JDK hoặc mức tương thích ngôn ngữ

Một dự án dùng cú pháp Java mới nhưng runner có JDK cũ có thể phát sinh lỗi ở parser/compiler. Dự án khác biên dịch bytecode mới rồi chạy extractor hoặc toolchain phụ thuộc vào JRE cũ, gây thông báo `UnsupportedClassVersionError`.

| Dấu hiệu | Giả thuyết cần thử | Hướng xử lý đúng |
| --- | --- | --- |
| `invalid source release` hoặc `release version ... not supported` | JDK thực thi compiler không hỗ trợ target | Cài/chọn JDK đúng theo project, xác nhận `java` và `javac` thực tế |
| `UnsupportedClassVersionError` | Runtime tải class được biên dịch cho JVM mới hơn | So khớp JDK/JRE và compiler target; không chỉnh ngẫu nhiên class file |
| Local chạy, CI lỗi ở `switch`, `record` hoặc cú pháp khác | Khác biệt JDK, compiler hoặc parser của scanner | Ghim phiên bản và so sánh môi trường, nâng scanner khi phù hợp |
| Chỉ fail ở module Kotlin/Java trộn | Toolchain Kotlin plugin, Gradle task hoặc dependency resolution khác | Kiểm tra task thực sự build cả module và khả năng phân tích ngôn ngữ |

Không sửa mã để “hạ cú pháp” nhằm né lỗi scanner nếu đó không phải yêu cầu của sản phẩm. Một giải pháp bền vững thường là **cập nhật scanner/runner hoặc cấu hình toolchain cho phù hợp**.

### 5.2. Thiếu dependency hoặc registry không truy cập được

Ví dụ:

~~~text
[ERROR] Could not resolve dependencies for project ...
[ERROR] Failed to read artifact descriptor ...
[ERROR] Could not transfer artifact ... / 401 Unauthorized
~~~

Đây là lỗi **dependency resolution**, chưa phải bằng chứng mã nguồn có lỗi bảo mật. Kiểm tra:

- Dự án có sử dụng repository nội bộ không; runner đã được cấp quyền đúng cách chưa?
- Mạng/proxy/chứng chỉ của CI có cho phép truy cập registry được duyệt không?
- Dependency lockfile và phiên bản artifact có khớp commit không?
- Cache có bị thiếu, hỏng hoặc khác với dependency đã khóa không?
- Nếu làm việc offline, toàn bộ dependency cần thiết đã sẵn có theo chính sách chưa?

Không đưa token registry vào dòng lệnh có thể hiện trong log; dùng cơ chế lưu secret của CI và quyền tối thiểu. Không tự thay dependency bằng bản “gần giống” hoặc vô hiệu hóa xác thực TLS để build tạm chạy được.

### 5.3. Generated code, annotation processing và thứ tự build

Trong hệ sinh thái JVM, mã có thể được sinh từ OpenAPI, protobuf, ORM mapping, annotation processor hoặc các bước build khác. Nếu scanner quan sát một lệnh chỉ compile phần mã người viết nhưng không kích hoạt bước generate, các lớp phụ thuộc sẽ không tồn tại.

Ví dụ minh họa:

~~~java
// Lớp GeneratedOrderMapper do bước generate của build tạo.
public final class OrderService {
    private final GeneratedOrderMapper mapper;

    public OrderService(GeneratedOrderMapper mapper) {
        this.mapper = mapper;
    }
}
~~~

Khi log báo `cannot find symbol: GeneratedOrderMapper`, phải truy ra **task/plugin có trách nhiệm sinh lớp** và thư mục output nó tạo, rồi đảm bảo build được scanner sử dụng đã thực hiện task đó. Trường hợp annotation processor, kiểm tra cấu hình processor path và khả năng tương thích JDK.

Không nên “chữa” bằng cách thêm một class giả chỉ để compiler pass: điều đó có thể tạo **database SAST không phản ánh mã phát hành**.

### 5.4. Monorepo và build nhiều module

Dự án gồm `common`, `api`, `worker` có thể biên dịch `common` thành công nhưng thất bại ở `api` nếu thiếu module dependency hoặc lệnh chạy từ sai thư mục. Cần xác định:

- Root của build đa module là đâu và module nào nằm trong scope?
- Chạy task/phase nào mới thực sự xây phần mã của các module đó?
- Một module có dùng artifact của module khác được tạo trước không?
- Có module được xây trong container hoặc process **ngoài phạm vi quan sát của extractor** không?
- Nếu CI dùng matrix build, các ngôn ngữ hoặc biến thể nào phải có database riêng?

Đặc biệt, với một số cách chạy extractor phụ thuộc quan sát quá trình build, **build trong container hoặc máy khác** có thể không cung cấp đầy đủ thông tin nếu công cụ không được cấu hình để quan sát build đó. Đừng giả định có exit code 0 nghĩa là extractor đã thấy tất cả trình biên dịch.

## 6. Thiếu classpath: hiểu đúng khái niệm và cách kiểm tra

Trong Java, **classpath** là tập đường dẫn tới lớp hoặc JAR mà compiler/runtime cần để tìm các kiểu được sử dụng. Hệ thống module Java (JPMS) có thể còn sử dụng **module path**. Classpath không tương đương đường dẫn mã nguồn; cả hai cũng không tự đồng nghĩa với tập mã CodeQL sẽ phân tích.

Các thành phần liên quan:

| Thành phần | Vai trò | Dấu hiệu thiếu |
| --- | --- | --- |
| **Source path/source set** | Chỉ nguồn `.java` và phần generated sources | Class nằm trong repo nhưng không được compile |
| **Compile classpath** | JAR/classes được compiler dùng để resolve type | `package ... does not exist`, `cannot find symbol` |
| **Runtime classpath** | Classes/JAR khi chạy ứng dụng | `ClassNotFoundException` hoặc `NoClassDefFoundError` ở runtime |
| **Annotation processor path** | Bộ xử lý annotation trong build | Source generated không được tạo hoặc processor không hoạt động |
| **Module path** | Các module theo `module-info.java` | `module not found`, lỗi readability/exports |
| **Build/extraction context** | Cách scanner nhận biết quá trình biên dịch và nguồn phân tích | Database thiếu mã ứng dụng hoặc type resolution không đủ |

**Không nên** sao chép tất cả JAR trong máy vào classpath. Việc đó dễ che nguyên nhân dependency thiếu, tạo xung đột version và làm kết quả quét lệch với build phát hành.

### 6.1. Ví dụ thiếu classpath và cách tư duy

Giả sử mã ứng dụng tham chiếu một class nằm trong thư viện được duyệt:

~~~java
package example;

import org.example.payments.PaymentRequest;

class OrderPayment {
    PaymentRequest request;
}
~~~

Nếu compiler chưa được cấu hình để nhìn thấy thư viện cung cấp `PaymentRequest`, nó có thể báo:

~~~text
error: package org.example.payments does not exist
error: cannot find symbol: class PaymentRequest
~~~

Trình tự kiểm tra:

1. `PaymentRequest` có thật trong dependency/phiên bản mà mã đang khai báo không?
2. Dependency đó có ở đúng **scope** (compile vs test/runtime-only) cho module đang build không?
3. Build tool tải đúng artifact chưa, có xung đột hoặc exclude dependency transitive không?
4. Source set/generator chứa class đã được chạy và đưa vào bước compile chưa?
5. Nếu dùng JPMS, module `requires`/`exports` phù hợp và module path được thiết lập chưa?
6. Lệnh build của scanner có giống lệnh build chính thức không?

Sau khi sửa, chạy lại build và xác minh trong log extractor rằng **đúng module nguồn** đã được thu thập. Chỉ sửa classpath nhưng vẫn scan nhầm module sẽ không cải thiện bảo mật.

### 6.2. Maven: nơi tìm nguyên nhân

Trong môi trường đã được phép và trên dự án thực sự sử dụng Maven Wrapper:

~~~sh
# Xác nhận Maven đang dùng JDK nào.
./mvnw -version

# Kiểm tra compile theo root/phase đã định nghĩa của dự án.
./mvnw -B -DskipTests compile

# Ví dụ xem dependency tree để lần theo xung đột/thiếu artifact;
# cần Maven Dependency Plugin có sẵn hoặc được phép tải.
./mvnw dependency:tree
~~~

Đừng thay đổi `pom.xml` hàng loạt chỉ để build thành công. Cần xác định dependency nào thật sự thuộc scope `compile`, generator nào cần chạy, profile nào dùng khi phát hành và module nào phải có trong database SAST.

### 6.3. Gradle: nơi tìm nguyên nhân

Trong dự án sử dụng Gradle Wrapper:

~~~sh
# Xác nhận toolchain và phiên bản Gradle thực tế.
./gradlew --version

# Ví dụ xem dependency graph của cấu hình compile tại project phù hợp.
./gradlew dependencies --configuration compileClasspath

# Ví dụ biên dịch nguồn Java thuộc cấu hình chính.
./gradlew compileJava
~~~

Với monorepo, các task/configuration này có thể thuộc subproject chứ không phải root. Sử dụng **task path đúng dự án** và cấu hình mà source set thực sự dùng. `compileClasspath` chỉ là tên cấu hình thông dụng của Java plugin; không giả định mọi Gradle project hoặc Kotlin/Android project đều có cùng task.

Nếu một lệnh diagnostics thất bại vì plugin/configuration không tồn tại, trước tiên xác minh **cấu trúc build thực tế** thay vì tạo cấu hình giả.

## 7. Khi ngôn ngữ “chưa được hỗ trợ”

“Unsupported” có ít nhất bốn cấp độ:

1. **Ngôn ngữ không được công cụ nhận diện/hỗ trợ** ở phiên bản hoặc chế độ đang dùng.
2. **Ngôn ngữ được hỗ trợ nhưng cú pháp phiên bản mới chưa parse được**, hoặc mã dùng cú pháp mở rộng/DSL.
3. **Parser hỗ trợ, nhưng rule/query pack chưa hỗ trợ loại lỗ hổng cụ thể**, dẫn tới scan có tệp nhưng không có phép kiểm phù hợp.
4. **Ngôn ngữ được hỗ trợ nhưng framework/library đặc thù chưa được mô hình hóa** trong phân tích data-flow, làm giảm khả năng phát hiện.

Đây là những tình huống khác nhau. Ví dụ, Semgrep có thể nhận diện các tệp của một ngôn ngữ trong phạm vi hỗ trợ nhưng một rule chỉ khai báo `languages: [python]` sẽ không áp dụng cho file Java. Tương tự, CodeQL có database cho một ngôn ngữ không có nghĩa mọi framework hoặc kiểu lỗ hổng đã có query thích hợp.

### 7.1. Kiểm tra đúng phạm vi hỗ trợ

Trước khi kết luận “không hỗ trợ”:

- Ghi **phiên bản scanner và engine/edition** đang dùng; tính năng có thể phụ thuộc phiên bản và chế độ.
- Kiểm tra **danh sách ngôn ngữ được hỗ trợ** theo tài liệu của đúng phiên bản, không dựa vào blog cũ.
- Kiểm tra **định dạng tệp, extension và nội dung thực tế**; đuôi tên sai có thể dẫn đến chọn nhầm parser.
- Kiểm tra **rule/query pack** được bật có khớp ngôn ngữ và nhóm lỗ hổng cần kiểm tra không.
- Xem **warning về parse errors/unsupported syntax** thay vì chỉ đọc số finding.
- Xác định phần mã nhúng: file template, embedded SQL/JS, DSL hoặc code generation có cần kỹ thuật kiểm tra riêng không.

Không có một danh sách ngôn ngữ “được hỗ trợ mãi mãi”: khả năng của Semgrep, CodeQL và query packs thay đổi. Mọi quyết định chọn công cụ phải gắn với **phiên bản và ngữ cảnh sử dụng hiện tại**.

### 7.2. Những phương án khi chưa thể quét bằng công cụ đã chọn

| Tình huống | Phương án phù hợp | Điều không được làm |
| --- | --- | --- |
| Ngôn ngữ không được công cụ hỗ trợ | Chọn SAST khác có hỗ trợ thật, code review chuyên môn, test bảo mật có kiểm soát | Đánh dấu “đã quét an toàn” vì job quét ngôn ngữ khác báo xanh |
| Cú pháp mới gây parser error | Đánh giá nâng scanner/rule tương thích; cô lập lỗi và ghi ảnh hưởng | Sửa mã nghiệp vụ không cần thiết chỉ để parser cũ đọc được |
| Không có rule phù hợp với loại lỗ hổng | Phát triển rule/query có test dương/âm nếu công cụ cho phép; bổ sung review/DAST | Suy luận không có lỗ hổng chỉ vì rule không tồn tại |
| Framework đặc thù thiếu data-flow model | Viết/bổ sung model có kiểm thử, review source/sink/sanitizer | Suppress hàng loạt mà không kiểm tra |
| Module generated code không thể phân tích | Kiểm tra generator/input, mã đầu ra được chạy, test tích hợp và threat model | Loại trừ phần mã đó mà không ghi coverage gap |
| Phần mã nằm trong binary/thư viện đóng | Đánh giá theo kỹ thuật và quyền phù hợp, SCA đối với dependency đã biết, test runtime | Tự nhận SAST mã nguồn đã bao phủ nội dung không có source |

**DAST không phải bản thay thế tương đương cho SAST.** ZAP có thể quan sát hành vi ứng dụng đang chạy và kiểm tra những endpoint được phép, nhưng không tự thay thế phân tích mã ở các nhánh chưa thực thi, cũng không tìm hết lỗ hổng logic nghiệp vụ. Dùng **DAST, kiểm thử thủ công và review** để bù khoảng trống phải ghi rõ phạm vi và giới hạn.

## 8. Hai ví dụ thao tác có kiểm soát

### 8.1. Semgrep: kiểm tra parser, rule và độ bao phủ

Giả sử nhóm có thư mục quy tắc nội bộ `rules/` đã được review và phù hợp với ngôn ngữ dự án. Trong repository được cấp quyền, lệnh dạng sau minh họa việc tạo report:

~~~sh
# Ví dụ CLI: cú pháp/flag cần được kiểm tra với phiên bản Semgrep thực tế.
semgrep scan --config ./rules --json --output semgrep-report.json .
~~~

Khi số finding là 0, không vội kết luận mã an toàn. Cần xem:

1. `./rules` có tồn tại và chứa rule hợp lệ, `languages` khớp mã không?
2. Dấu chấm cuối lệnh trỏ tới thư mục nào? CI có đổi working directory không?
3. Tệp đích có bị bỏ qua do ignore, include/exclude, kích thước hoặc chính sách scan không?
4. Có cảnh báo parser hoặc rule error không? Job có xử lý lỗi nghiêm túc không?
5. Mã dùng cú pháp/framework mới hoặc wrapper mà rule chưa hiểu không?
6. Có cần làm **positive control** với một mẫu test đã biết để xác nhận rule thật sự hoạt động trên cùng phiên bản không?

Phân biệt tình huống:

~~~text
Case A: 100 eligible files scanned, rules loaded, 0 findings
        -> Kết quả âm tính chỉ trong phạm vi rule và số tệp đó.

Case B: 0 eligible files scanned, rules loaded, 0 findings
        -> Chưa có bằng chứng quét mã; kiểm tra path/ignore/language.

Case C: Files scanned but parse errors in a critical module
        -> COVERAGE_INCOMPLETE; ghi rõ module và lỗi cú pháp.
~~~

Semgrep thường không cần build ứng dụng để tìm một pattern cú pháp. Do đó, nếu Maven compile lỗi, **không nhất thiết Semgrep pattern scan cũng phải ngừng**; nhưng kết quả Semgrep vẫn chỉ được mô tả theo những tệp/rule đã xử lý, không được thay thế kết quả CodeQL hay phát hiện mức data-flow yêu cầu ngữ cảnh build.

### 8.2. CodeQL: tách build, extraction và query

Ví dụ minh họa cho một repository **Java/Maven** đã có wrapper, với quyền chạy build và đủ dependency. Tùy phiên bản CLI, chế độ build và ngôn ngữ, cú pháp hoặc yêu cầu có thể khác; luôn đối chiếu với `codeql database create --help` của bản thực tế.

~~~sh
# Lựa chọn minh họa cho trường hợp manual build cần quan sát compiler.
codeql database create ./codeql-db \
  --language=java \
  --source-root=. \
  --command="./mvnw -B -DskipTests compile"
~~~

Đây **không phải công thức áp dụng cho mọi dự án**. Ví dụ với Windows, cần dùng Maven Wrapper tương ứng như `mvnw.cmd` và cách quoting hợp lệ của shell; với Gradle, Android, Kotlin hay monorepo, lệnh build và language mode phải phù hợp với project thực tế.

Nếu lệnh thất bại, chia lỗi thành:

- **Không gọi được build command:** sai quyền thực thi wrapper, thiếu file, sai working directory hoặc shell.
- **Dependency/build lỗi:** thử build chuẩn và xác định lỗi đầu tiên; kiểm tra JDK, registry, profile, generated code.
- **Build thành công nhưng extraction thiếu:** xem build có thực sự compile đúng module, process có được extractor quan sát và source root có khớp không.
- **Database đầy đủ nhưng query lỗi:** kiểm tra bộ query, phiên bản pack, tùy chọn analysis, tài nguyên và khả năng tương thích.

**Không** lấy việc tạo `codeql-db` thành công làm bằng chứng toàn bộ mã đã được quét. Phải kiểm tra summary về database, phạm vi trích xuất, log extraction và đầu ra query cho module cần phân tích.

### 8.3. Vấn đề về “no-build” và autobuild

Một số ngôn ngữ hoặc chế độ CodeQL có thể dùng **autobuild** hoặc phân tích **không cần build**. Điều này hữu ích khi không có môi trường biên dịch đầy đủ, nhưng **không đồng nghĩa kết quả giống hệt manual build**.

Khi chọn chế độ:

1. Xác nhận ngôn ngữ và phiên bản CodeQL **có hỗ trợ đúng chế độ đó**.
2. Ghi mode thực sự được sử dụng trong artifact CI.
3. So sánh số tệp/module được trích xuất và warnings với planned scope.
4. Nếu dùng autobuild, xác minh task nó chọn có bao phủ mã quan trọng.
5. Nếu dùng no-build, xác định giới hạn về type/classpath/framework modeling đối với dự án cụ thể và mức độ tin cậy cần thiết.

Không tự chuyển sang “no-build” chỉ để pipeline hiện màu xanh. Quyết định này phải dựa vào **độ bao phủ thực tế và rủi ro**, có phương án bổ sung nếu thiếu.

## 9. Đưa kiểm tra chất lượng setup vào CI/CD

Một pipeline tốt tách **chất lượng môi trường quét** khỏi **kết quả tìm lỗ hổng**. Nếu compiler/extractor lỗi, report phải hiển thị lỗi quét hoặc thiếu phạm vi, không ghi “không có lỗ hổng”.

~~~mermaid
flowchart LR
    A["Commit/PR"] --> B["Xác minh source, ngôn ngữ, toolchain"]
    B --> C["Chạy SAST theo mode đã duyệt"]
    C --> D["Thu log build/extraction/parser"]
    D --> E{"Target và rules/query có được xử lý đầy đủ?"}
    E -->|Không| F["COVERAGE_INCOMPLETE hoặc SCAN_FAILED"]
    F --> G["Tạo issue, owner, sửa setup/test bù"]
    E -->|Có| H["Triage findings; gộp trùng và xác minh"]
    H --> I["Lưu report + coverage + build metadata"]
    G --> I
    I --> J["Release gate theo chính sách và bằng chứng"]
~~~

### 9.1. Metadata tối thiểu của mỗi lần chạy

| Trường | Ví dụ ý nghĩa |
| --- | --- |
| `source_commit` | Định danh chính xác nguồn được quét |
| `tool_version` và `rule_or_query_version` | Kết quả phụ thuộc phiên bản parser, engine, quy tắc |
| `declared_languages` / `detected_languages` | So sánh kỳ vọng với mã được nhận diện |
| `planned_modules` / `analyzed_modules` | Chỉ ra các module mất bao phủ |
| `build_mode` và `build_command` | Giải thích điều kiện tạo database/biểu diễn mã |
| `jdk_and_build_tool_versions` | Tái hiện lỗi môi trường JVM |
| `parse_errors` / `extraction_errors` | Phân biệt lỗi setup và findings |
| `scan_status` và `coverage_status` | Hai chiều trạng thái riêng biệt |
| `artifact_references` | Log/report có phân quyền, không chứa bí mật |
| `gap_owner` và `next_action` | Người xử lý và phương án test bù |

### 9.2. Pseudocode cho quality gate

~~~text
expected = read_approved_scan_scope()
run = execute_scanner_with_logged_environment(expected)

if run.tool_crashed or run.build_or_extraction_failed:
    mark("SCAN_FAILED")
    request_fix_and_rerun()
else:
    actual = read_observed_files_modules_languages_and_rules()
    gaps = compare(expected, actual)

    if gaps.not_empty:
        mark("COVERAGE_INCOMPLETE")
        create_tickets_with_owner(gaps)
    else:
        mark("SCAN_COMPLETED")

publish_findings_and_scope_evidence()
apply_release_policy_without_treating_unscanned_code_as_safe()
~~~

Đây là **pseudocode**, không phải script CI có thể chạy ngay. Trong triển khai thực tế, cần phân biệt **scan failed** với **coverage incomplete** theo mức độ, tránh gây lỗi giả từ những tệp ngoài phạm vi đã duyệt, đồng thời bảo đảm mất một module quan trọng không bị che trong log dài.

### 9.3. Gating và các trường hợp ngoại lệ

Ví dụ, một PR sửa README có thể không cần chạy lại một bộ data-flow sâu ở mọi ngôn ngữ; nhưng nếu một service xử lý dữ liệu khách hàng không được CodeQL trích xuất trong release scan, thì việc pipeline xanh là **không đủ căn cứ**. Chính sách release có thể yêu cầu fix extraction, dùng kiểm thử bù hoặc có người có thẩm quyền phê duyệt rủi ro chưa được kiểm thử.

Nếu chọn bỏ qua một thư mục generated code hay một ngôn ngữ chưa được hỗ trợ, cần lưu:

- Lý do và chủ sở hữu phần loại trừ.
- Các đường mã có thể chạy từ phần bị loại.
- Kỹ thuật kiểm tra thay thế: code review, SAST khác, DAST với ZAP trên staging, test tích hợp hoặc kiểm thử phân quyền thủ công.
- Thời hạn xem lại và điều kiện mở rộng phạm vi khi công cụ cập nhật.

**Chấp nhận coverage gap** không giống đánh dấu một cảnh báo là false positive; cả hai cần hồ sơ riêng.

## 10. Phân biệt lỗi phân tích với cảnh báo sai

### 10.1. Một cảnh báo sai (false positive) cần bằng chứng

Giả sử SAST cảnh báo ghép chuỗi vào SQL. Người phát triển nói đường mã đó không thể nhận input từ người dùng. Cần kiểm tra nguồn dữ liệu, các đường gọi, trust boundary, sanitizer và điều kiện runtime. Nếu mọi đường thực tế đều không cho dữ liệu không tin cậy tới sink theo giả định xác minh được, có thể ghi FP với bằng chứng.

Ngược lại, nếu database CodeQL thiếu module cung cấp wrapper an toàn hoặc parser bỏ qua file chứa sanitizer, **không thể coi những cảnh báo liên quan là FP chỉ dựa trên sự thiếu thông tin**. Cần sửa/ghi rõ giới hạn phân tích trước khi đưa ra kết luận.

### 10.2. Lỗi setup có thể tạo cả FP và FN

| Lỗi setup | Nguy cơ đối với phát hiện |
| --- | --- |
| Thiếu mô hình của sanitizer/wrapper | Có thể tạo FP vì scanner không hiểu dữ liệu đã được xử lý đúng |
| Thiếu module có source hoặc sink | Có thể tạo FN vì scanner không thấy luồng dữ liệu nguy hiểm |
| Chọn nhầm language/rule | Không quét đúng lỗ hổng hoặc áp dụng quy tắc không liên quan |
| Generated code chưa được tạo | Có thể làm build fail hoặc thiếu phần mã sẽ chạy |
| Phân tích ở sai commit | Finding không tương ứng phiên bản triển khai |
| Scan chỉ phần đã đổi | Bỏ sót đường qua module không đổi nếu không có phân tích liên module |

Đừng khắc phục FP bằng cách tắt toàn bộ rule. Thay vào đó, xác minh nguyên nhân và nếu cần **suppression hẹp, có lý do, người phê duyệt và hạn xem lại**. Đồng thời ghi coverage gap và test hồi quy để tránh làm tăng FN.

## 11. Bài tập thực hành

### Tình huống A — CodeQL thất bại vì classpath

Pipeline CodeQL cho Java báo `cannot find symbol: PaymentClient`. Tại máy phát triển, `./mvnw compile` chạy được, còn CI ghi `Could not transfer artifact` từ repository nội bộ.

**Yêu cầu:** xác định lỗi gốc và 3 bước điều tra đầu tiên.

**Gợi ý:** `cannot find symbol` có thể là hậu quả; lỗi gốc nhiều khả năng nằm ở **dependency resolution**. So khớp commit/JDK/build command, kiểm tra quyền và khả năng kết nối artifact registry từ runner (không in token), xác nhận dependency/version chính thức, sửa môi trường trước khi chạy lại. Không thêm JAR không kiểm soát hoặc ghi “CodeQL không hỗ trợ thư viện”.

### Tình huống B — Semgrep trả 0 finding

Repository có 600 file Java, nhưng log Semgrep chỉ cho biết 12 file Python đã được quét; rule pack chỉ chứa rule Python. Job thoát với mã 0.

**Yêu cầu:** có thể kết luận Java backend không có lỗ hổng không?

**Gợi ý:** không. Cần sửa planned scope, cấu hình rule/language, kiểm tra include/exclude và xác minh scanner thật sự parse file Java. Đánh dấu phần Java chưa có phép kiểm phù hợp, thay vì dùng 0 finding làm kết luận bảo mật.

### Tình huống C — Module generate source

Một dự án Gradle gồm `:api`, `:shared`. Trên CI, `:shared:compileJava` thành công nhưng `:api:compileJava` lỗi vì lớp client sinh từ OpenAPI chưa được tạo.

**Yêu cầu:** cách khắc phục giữ nguyên độ tin cậy SAST?

**Gợi ý:** xác định task/codegen sinh client, cấu hình thứ tự phụ thuộc đúng ở build chính thức, bảo đảm build/extractor quan sát module `:api` sau khi generator chạy. Không tạo stub chỉ để SAST pass. Kiểm tra database/log để xác nhận mã `:api` đã được trích xuất.

### Tình huống D — Ngôn ngữ chưa hỗ trợ

Monorepo có service bằng ngôn ngữ X với cú pháp DSL, công cụ SAST hiện tại không parse được; các service Java khác quét thành công.

**Yêu cầu:** báo cáo và tổ chức test bù như thế nào?

**Gợi ý:** ghi rõ service X là `NOT_SUPPORTED` hoặc `COVERAGE_INCOMPLETE` tùy khả năng hiện có, cùng phiên bản công cụ, nguyên nhân và owner. Tìm công cụ phù hợp, review mã, unit/integration/security test, DAST trên endpoint được phép, ghi giới hạn. Không tuyên bố monorepo đã được SAST kiểm tra hoàn toàn.

### Tình huống E — Sửa bằng “no-build”

Một phiên CodeQL ở chế độ manual build thất bại do thiếu JDK trong runner. Một thành viên đổi sang chế độ no-build mà không kiểm tra hỗ trợ ngôn ngữ và phạm vi extraction; job sau đó xanh.

**Yêu cầu:** đánh giá việc sửa và điều kiện để chấp nhận.

**Gợi ý:** no-build chỉ hợp lệ nếu được phiên bản CodeQL hỗ trợ cho ngôn ngữ/mode đã chọn và đạt phạm vi cần thiết. Phải so sánh source/module coverage, warnings và các mô hình phân tích chịu ảnh hưởng. Nếu không đủ bằng chứng, giữ `COVERAGE_INCOMPLETE` hoặc sửa runner/JDK rồi chạy lại; không xem trạng thái xanh là thành công toàn diện.

### Tình huống F — Kết quả SAST và DAST khác nhau

Semgrep tìm được một chỗ ghép chuỗi SQL có vẻ nguy hiểm nhưng ZAP không tái hiện được trên staging; đồng thời CodeQL báo warning rằng module controller không được trích xuất.

**Yêu cầu:** có nên suppress finding vì ZAP không khai thác được không?

**Gợi ý:** không tự động. Kiểm tra cùng build/commit, đường từ route tới sink, user role, input test, dependency và điều kiện mã. Sửa coverage CodeQL trước khi so sánh; nếu có bằng chứng xác định đường mã không khả thi mới đánh giá FP. DAST không tái hiện có thể do dữ liệu, xác thực hoặc endpoint chưa được test.

## 12. Checklist chẩn đoán nhanh

### Trước khi thay đổi cấu hình

- [ ] Đã xác định đúng repository, commit, thư mục, target và môi trường CI.
- [ ] Đã tách lỗi parser, build, dependency resolution, extraction, query và timeout.
- [ ] Đã ghi phiên bản Semgrep/CodeQL, JDK, Maven/Gradle hoặc toolchain liên quan.
- [ ] Đã đọc lỗi **đầu tiên có ý nghĩa**, không chỉ thông báo cuối log.
- [ ] Đã xác nhận quyền registry, cấu hình proxy, dependency lock và secret an toàn.
- [ ] Đã kiểm tra các task generated code, annotation processor và build module.

### Sau khi sửa

- [ ] Build chính thức của đúng commit thành công hoặc có giới hạn được ghi nhận.
- [ ] Ngôn ngữ, parser và rule/query phù hợp với mã và kiểu lỗ hổng.
- [ ] Database/extractor/scan summary cho thấy các module quan trọng thật sự được xử lý.
- [ ] Đã kiểm tra file ignore, source root, generated source và các đường dẫn bị loại trừ.
- [ ] Các tệp chưa quét, parser errors, timeout hoặc language gap có owner và kế hoạch bù.
- [ ] Không lộ secret trong log, artifact hoặc lệnh diagnostics.
- [ ] Báo cáo phân biệt 0 finding, scan failed, not supported và coverage incomplete.
- [ ] Có regression test/positive control cho rule hoặc build bước từng bị lỗi.
- [ ] Khi cần, dùng DAST với ZAP và kiểm thử thủ công trong phạm vi được ủy quyền để bổ sung bằng chứng.

## Ghi nhớ

**Chẩn đoán SAST là xác minh chuỗi từ nguồn mã → parser/build → classpath/extraction → rule/query → phạm vi thực tế → kết quả.** Khi Java không biên dịch, đừng vội quy lỗi cho scanner; khi Semgrep không cần build, đừng nhầm điều đó với việc mọi rule đã bao phủ mã; khi CodeQL tạo database thành công, đừng mặc nhiên coi mọi module đã được trích xuất. Một ngôn ngữ chưa hỗ trợ hoặc một classpath thiếu phải được ghi là **lỗi thiết lập hay khoảng trống kiểm thử**, không phải “ứng dụng không có lỗ hổng”. Giữ cùng commit, ghi log có kiểm soát, sửa nguyên nhân gốc và kết hợp SAST/DAST theo giới hạn của mỗi kỹ thuật để kết quả DevSecOps thực sự đáng tin cậy.
