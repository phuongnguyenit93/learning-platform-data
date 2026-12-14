# Đường dẫn loại trừ và nguy cơ bỏ sót mã quan trọng

Trong một dự án Java, công cụ phân tích tĩnh có thể báo **0 cảnh báo** ngay cả khi mã chứa lỗi nghiêm trọng. Một nguyên nhân ít được chú ý là **tệp hoặc module chứa lỗi chưa từng được đưa vào quá trình phân tích**. Chẳng hạn, cấu hình loại trừ `**/security/**` có thể vô tình bỏ qua bộ lọc xác thực HTTP; `**/*Generated*` có thể bỏ qua cả một lớp do nhóm tự viết; hoặc task chỉ quét `src/main/java` của module `app` mà không quét module `gateway` nơi chứa logic kiểm soát truy cập.

Bài thuộc chương **Phạm vi phân tích** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Nội dung tập trung vào cách xác định, áp dụng và kiểm toán **đường dẫn loại trừ** (*exclusion paths*) cho công cụ phân tích tĩnh mã nguồn và bytecode Java; từ đó tránh **false negative do mã không được quét**, đọc cảnh báo đúng ngữ cảnh, và thiết kế quality gate đáng tin cho IDE, build và CI.

**Nguyên tắc xuyên suốt:** không tìm thấy lỗi trong phần đã quét **không chứng minh** rằng phần bị loại trừ an toàn. Cần xác minh độc lập **phạm vi bắt buộc**, **phạm vi thực tế đã xử lý**, **những ngoại lệ được phê duyệt** và **trạng thái hoàn tất của các rule**.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **include**, **exclude**, **ignore**, **suppression**, **baseline** và **skip** theo từng giai đoạn xử lý.
2. Nhận diện những mẫu glob/regex/path quá rộng có thể bỏ sót mã nghiệp vụ hoặc mã bảo mật quan trọng.
3. Đối chiếu phạm vi **mã nguồn**, **bytecode**, **build task**, **classpath**, **module** và **rule** khi sử dụng công cụ phân tích Java.
4. Lập danh sách các đơn vị cần kiểm tra, đo **coverage thực thi** và phát hiện những tệp chưa có kết quả.
5. Giải thích tại sao một file không xuất hiện trong report không có nghĩa nó đã được phân tích sạch.
6. Thiết kế quy trình **review exclusion**, test sentinel, kiểm tra report provenance và quality gate `PASS/FAIL/INCOMPLETE` trong CI.
7. Thực hành điều tra các tình huống không báo lỗi do scope sai, task bị skip hoặc cấu hình loại trừ sai.

## 1. “Phạm vi phân tích” là gì?

**Phạm vi phân tích** (*analysis scope*) là tập những đơn vị mà công cụ được yêu cầu và có khả năng kiểm tra. Một “đơn vị” có thể là:

- Tệp `.java`, `.kt` hoặc file cấu hình ở công cụ quét mã nguồn.
- Class/method trong `.class` hoặc archive `.jar` ở công cụ quét bytecode.
- Module, source set hoặc một tập class được chọn trong build.
- Một cặp **(đơn vị mã, rule)** đối với bộ phân tích áp dụng rule khác nhau cho từng đơn vị.

Ví dụ, nếu một analyzer chỉ nhận các tệp trong `service-a/src/main/java/**`, kết quả của nó **không tự mở rộng** cho `service-b`, `service-a/src/test/java` hoặc `service-a/build/generated/sources/**`.

### 1.1. Chỉ số “0 finding” không cho biết mẫu số

Giả sử repository có 250 tệp Java production, nhưng 150 tệp bị exclude. Bộ phân tích trả:

```text
Findings: 0
Successfully analyzed: 100 Java files
Excluded: 150 Java files
```

Phát biểu đúng là “không có finding được báo cáo trên 100 tệp đã quét với các rule được bật”. **Không thể nói** “250 tệp đã được xác nhận sạch”.

Độ nghiêm trọng của vấn đề tăng lên nếu 150 tệp bị loại chứa code **authentication, authorization, payment, cryptography, logging bảo mật, database access hoặc xử lý dữ liệu cá nhân**.

### 1.2. Loại trừ hợp lệ không đồng nghĩa bỏ sót ngoài ý muốn

Một dự án có thể cố ý không quét một số tệp:

- File generated từ schema và được quản lý bằng quy trình riêng.
- Bản sao vendor code hoặc thư viện bên thứ ba được đánh giá bằng SCA/SBOM và quy trình khác.
- Tài liệu, ví dụ hoặc fixture không nằm trong phạm vi phát hành.
- Test artifact mà một rule **chỉ có ý nghĩa đối với production**.

Nhưng một exemption hợp lệ cần **được mô tả rõ, giới hạn cụ thể và có chính sách chấp nhận rủi ro**. Nó không được suy ra chỉ từ tên thư mục “generated”, “legacy”, “test” hay “vendor”: những thư mục này vẫn có thể chứa mã được biên dịch và thực thi.

## 2. Một tệp có thể biến mất ở nhiều giai đoạn

Quy trình phân tích Java thường gồm:

```text
        [Repository / source inventory]
                      |
                      v
       [Build module + source-set selection]
                      |
                      v
       [File discovery / include-exclude]
                      |
                      v
       [Parse source hoặc compile bytecode]
                      |
                      v
       [Class selection / call-graph scope]
                      |
                      v
        [Áp dụng từng rule phân tích]
                      |
                      v
     [Suppression / baseline / severity filter]
                      |
                      v
         [Xuất report, upload, CI gate]
```

Một “lỗ hổng phạm vi” có thể xảy ra ở **bất kỳ điểm nào** trước khi báo cáo được hiển thị. Quan trọng hơn, một công cụ có thể kết thúc thành công **trong phạm vi nó tự được cấu hình**, mặc dù phạm vi đó thiếu một module bắt buộc theo chính sách dự án.

| Giai đoạn | Cách đơn vị bị mất | Kết quả quan sát |
|---|---|---|
| **Build task** | Job không gọi task analyzer của `gateway` | Không có report cho module |
| **Source set** | Chỉ chọn `main`, bỏ một source set production tùy biến | Analyzer không thấy source/class của source set đó |
| **File discovery** | Glob `**/security/**` exclude toàn bộ security package | Tệp không được parse |
| **Parser/compiler** | Syntax hoặc bytecode version không được hỗ trợ | File/class không được xử lý thành công |
| **Call graph/analysis** | Missing classpath, reflection, timeout | Một số callee hoặc rule chưa được kiểm tra đầy đủ |
| **Suppression/baseline** | Finding được lọc sau khi phát hiện | Mã có thể đã quét nhưng cảnh báo không hiển thị |
| **Report/CI** | Report cũ, report rỗng, upload thất bại | Dashboard không phản ánh lần chạy hiện tại |

**Cần phân biệt ba tình huống:** tệp chưa được phát hiện, tệp đã được phát hiện nhưng chưa phân tích thành công, và tệp đã phân tích nhưng finding bị ẩn. Chúng cần **hướng khắc phục khác nhau**.

## 3. Include, exclude, ignore và suppression khác nhau ra sao?

Các thuật ngữ này có thể khác giữa công cụ, nhưng có thể phân biệt theo **ý nghĩa vận hành**:

| Cơ chế | Thời điểm có thể tác động | Điều gì không còn được bảo đảm? |
|---|---|---|
| **Include** | Khi chọn đầu vào | Những file nằm ngoài tập include không được kiểm tra |
| **Exclude path** | Khi chọn file/class/module hoặc khi áp dụng một rule | Đơn vị bị loại có thể chưa được phân tích bởi rule ấy |
| **Ignore** | Tùy công cụ: có thể ở discovery hoặc ở báo cáo | Phải xem chính xác semantics của công cụ |
| **Rule disable** | Trước khi chạy rule | Không thể kết luận thuộc tính của rule đó đã được kiểm tra |
| **Suppression** | Trong rule engine hoặc khi báo cáo | Finding có thể bị bỏ qua hoặc ẩn dù code vẫn được quét |
| **Baseline** | Thường ở bước phân biệt finding cũ và mới | “0 new” không có nghĩa “0 total” |
| **Build skip** | Trước khi analyzer chạy | Không có bằng chứng analyzer đã quét ở lần build này |
| **Analyzer timeout/error** | Trong quá trình phân tích | Phần chưa hoàn tất không có kết quả đáng tin |

**Không có một nghĩa phổ quát cho từ `exclude`.** Ví dụ, ở một tool, cấu hình có thể ngăn **đọc file**; ở tool khác, một filter có thể chỉ **ẩn bug instance khỏi báo cáo**. Cách khắc phục và độ bao phủ thực tế hoàn toàn khác. Khi viết policy phải nêu rõ **tool/version, rule, phase và đơn vị bị tác động**.

### 3.1. Suppression không phải chứng cứ tệp đã sạch

Giả sử một file được quét và rule tìm ra 5 vấn đề, nhưng 5 vấn đề đều thuộc baseline:

```text
Raw findings:         5
Accepted baseline:    5
New findings:         0
```

Con số 0 chỉ phản ánh **chính sách hiển thị vấn đề mới**. Trái lại, nếu file bị exclude từ bước discovery, có thể tool **không biết** file tồn tại. Vì vậy, không nên gộp `EXCLUDED` và `ANALYZED_WITH_SUPPRESSED_FINDINGS` thành cùng một trạng thái “clean”.

## 4. Glob, regex và đường dẫn tuyệt đối: mẫu trông giống nhau nhưng hành vi khác nhau

Một nguyên nhân gây bỏ sót mã là hiểu sai bộ so khớp đường dẫn (*path matcher*).

### 4.1. Glob không phải regex

Trong nhiều glob engine, ký hiệu thường gặp:

- `*`: khớp nhiều ký tự trong một thành phần đường dẫn; một số engine có biến thể khác.
- `?`: khớp một ký tự.
- `**`: trong nhiều công cụ, khớp qua nhiều cấp thư mục.
- `/`: dấu phân cách đường dẫn theo cú pháp của công cụ.

Nhưng những ý nghĩa này **không thống nhất tuyệt đối**. Có công cụ dùng regex Java, có công cụ dùng glob kiểu Ant, có công cụ dùng danh sách đường dẫn nguyên văn, và có công cụ khớp trên **tên class/package** chứ không phải path. Mỗi ví dụ dưới đây là **mô hình minh họa**, không phải cú pháp có thể sao chép nguyên sang mọi analyzer.

| Mẫu minh họa | Ý định thường được hiểu | Rủi ro cần kiểm tra |
|---|---|---|
| `**/generated/**` | Bỏ mọi thư mục tên `generated` | Bỏ mã generated thực sự nằm trong artifact chạy production |
| `**/security/**` | Bỏ mọi thư mục `security` | Mất hoàn toàn phần kiểm tra xác thực, phân quyền |
| `**/*Test*.java` | Bỏ file có `Test` trong tên | Có thể khớp cả `PaymentTestSupport.java` ở production |
| `**/legacy/**` | Bỏ code cũ | Legacy vẫn có thể xử lý traffic/transaction thực tế |
| `src/test/**` | Bỏ test source | Có thể hợp lệ cho rule production; không hợp lệ khi kiểm tra quy tắc test |
| `**/build/**` | Bỏ output build | Có thể đúng cho source analyzer; sai nếu dùng để loại tất cả bytecode analyzer cần quét |
| `**/*.java` | Chọn source Java | Không tự chọn Kotlin, XML config, classfile hoặc generated artifact khác |

Không nên suy ra chính xác tệp nào được khớp chỉ bằng việc nhìn mẫu: **phải kiểm tra danh sách kết quả matcher trên repository thực tế**.

### 4.2. Những chi tiết kỹ thuật dễ gây bất ngờ

1. **Đường dẫn tương đối với đâu?** Repository root, module root, working directory hay đường dẫn mà scanner nhận?
2. **Chuẩn hóa slash:** Công cụ nhận `/`, `\\`, hay tự chuyển cả hai?
3. **Phân biệt hoa/thường:** `Security` và `security` có được coi giống nhau không? Điều này có thể phụ thuộc OS hoặc matcher.
4. **Khớp file hay thư mục:** Mẫu `src/**` có bao gồm file nằm trực tiếp trong `src` không?
5. **Neo đầu/cuối:** Regex dùng `^...$` có khác glob tương đương không?
6. **Dấu chấm và file ẩn:** Directory tên `.generated` có được matcher xử lý như bình thường không?
7. **Symbolic link và path canonicalization:** Scanner có đi theo link, và kiểm tra path gốc hay đích thực?
8. **Monorepo/multi-module:** `src/main/java/**` tương đối root có thể khác `module-a/src/main/java/**`.
9. **Thứ tự include/exclude:** Include trước rồi exclude, exclude rồi re-include hay “last rule wins”? Phụ thuộc công cụ.

Đường dẫn được chọn là **một phần của hợp đồng kiểm tra**, nên cần kiểm nghiệm thay vì suy luận từ tên cấu hình.

## 5. Tình huống thực tế: một exclude làm biến mất mã phân quyền

Giả sử repository Java có cấu trúc:

```text
shop/
  app/
    src/main/java/com/acme/shop/controller/OrderController.java
  gateway/
    src/main/java/com/acme/shop/security/AccessGate.java
    src/main/java/com/acme/shop/security/TokenFilter.java
    src/main/java/com/acme/shop/http/RequestRouter.java
  billing/
    src/main/java/com/acme/shop/payment/PaymentService.java
  generated/
    schemas/
```

Chính sách của nhóm yêu cầu **tất cả class Java production trong ba module app, gateway và billing** được kiểm tra nullness, một số rule bảo mật và rule tài nguyên. Nhưng một cấu hình quét mã nguồn dùng mẫu:

```yaml
# MINH HỌA: không phải cú pháp cấu hình của một tool cụ thể.
analysis:
  include:
    - "**/src/main/java/**/*.java"
  exclude:
    - "**/security/**"  # Quá rộng và không được phê duyệt.
```

Hai tệp `AccessGate.java` và `TokenFilter.java` bị loại khỏi đầu vào nếu matcher hiểu glob theo cách mô tả. Report có thể hiển thị `0 security findings` dù hai tệp đó chứa các kiểm tra quyền quan trọng.

### 5.1. Mã có thể bị bỏ qua

Ví dụ một class đơn giản (đặt ở package `com.acme.shop.security`):

```java
package com.acme.shop.security;

public final class AccessGate {
    private AccessGate() {}

    private static boolean hasAdminRole(String role) {
        return "ADMIN".equals(role);
    }

    public static void handleAdminAction(String role) {
        hasAdminRole(role);       // Bỏ kết quả kiểm tra!
        performPrivilegedAction();
    }

    private static void performPrivilegedAction() {
        // Thao tác nhạy cảm minh họa.
    }
}
```

Ở đây lời gọi `hasAdminRole(role)` **không ảnh hưởng** đến việc gọi `performPrivilegedAction()`. Với caller có thể truyền role không được phép, đây là **lỗi logic phân quyền** trong ví dụ.

Một rule chuyên kiểm tra **bỏ kết quả xác thực** hoặc một quy tắc phân quyền theo data flow có thể giúp phát hiện lỗi **nếu** class được quét và hợp đồng API được mô hình. Nhưng nếu file bị exclude từ discovery, rule đó **không có cơ hội** xem code.

### 5.2. Sửa vấn đề code và vấn đề scope là hai việc độc lập

Bản sửa logic có thể là:

```java
public static void handleAdminAction(String role) {
    if (!hasAdminRole(role)) {
        throw new SecurityException("Forbidden");
    }
    performPrivilegedAction();
}
```

Đồng thời phải xem lại **mẫu exclude**. Nếu chỉ sửa code mà vẫn giữ `**/security/**` trong scope exclusion, những lỗi mới sau này có thể tiếp tục bị bỏ sót.

Ngược lại, chỉ bỏ exclude nhưng không sửa logic vẫn để nguyên lỗi. **Coverage và correctness phải được xử lý song song.**

## 6. Exclusion ở source analyzer khác exclusion ở bytecode analyzer

Một bài phân tích Java thường liên quan ít nhất hai dạng input:

- **Source-level:** file `.java`, AST, symbol/annotation, import.
- **Bytecode-level:** class `.class` và archive `.jar`, instruction, CFG, call graph, metadata và dependency.

Một rule có thể cần cả source lẫn classpath; một tool khác chỉ quan sát bytecode. Vì vậy “bỏ thư mục `build/**`” không có cùng tác động ở hai nhóm.

### 6.1. Ví dụ phân biệt

| Công cụ/nhóm thường gặp | Đầu vào thường dùng | Exclusion cần hiểu theo |
|---|---|---|
| Checkstyle | Mã nguồn Java và cấu hình kiểm tra | Tập file, suppression/filter và phạm vi task cụ thể |
| PMD Java rules | Mã nguồn Java và rule set | Source directories, file exclusion và rule suppression |
| SpotBugs | Bytecode Java và các detector | Class/JAR được phân tích; filter có thể điều khiển bug instance/reporting |
| Một phân tích taint theo source/bytecode | AST/IR, classpath, call graph, summary | Entry points, class/module scope và rule coverage |
| ArchUnit | Class import từ compiled classes | Tập class/package được import, kiến trúc rule |
| SCA/dependency scanner | Artifact/manifest, dependency resolution | Scope dependency, lockfile, build configuration và component inventory |

Bảng mô tả **loại thông tin cần đối chiếu**, không phải cam kết tất cả phiên bản công cụ có cùng cơ chế exclusion. Phải đọc tài liệu của **tool/version đang dùng** để biết cấu hình nào làm mất đầu vào thực sự và cấu hình nào chỉ ẩn kết quả.

### 6.2. Trường hợp quét source đủ nhưng bytecode thiếu

Ví dụ `app/src/main/java` đã được Checkstyle/PMD xét, nhưng một task SpotBugs chỉ nhận `app/build/classes/java/main`, còn `gateway/build/classes/java/main` chưa được tạo hoặc chưa được đưa vào task.

Khi đó:

- Báo cáo source analyzer của `app` có thể đầy đủ cho `app`.
- Báo cáo bytecode analyzer **không chứng minh điều gì** về `gateway`.
- Không thể cộng hai con số `0 finding` thành kết luận “cả hệ thống sạch”.

Cần lập một **ma trận phạm vi theo tool × module × source set × rule** để phát hiện lỗ hổng này.

### 6.3. Classpath/entry point cũng là một loại giới hạn scope

Analyzer có thể đọc được class của `gateway` nhưng không có dependency để phân giải một callback, interface implementation hoặc reflective class. Với rule liên phương thức, việc thiếu call edge có thể làm đường source-to-sink biến mất hoặc được diễn giải là unknown.

**File đã được đọc không đồng nghĩa mọi hành vi liên quan đã được mô hình.** Vì thế, “đã parse 100% Java files” là một tín hiệu coverage hữu ích, nhưng chưa tự chứng minh 100% của mọi rule data-flow đã chạy đầy đủ.

## 7. Những thư mục dễ bị loại nhầm nhưng có thể rất quan trọng

Tên thư mục có thể gây cảm giác “đây là code phụ”. Dưới đây là các nhóm cần xem xét kỹ:

| Thư mục/loại mã | Vì sao có thể quan trọng? | Câu hỏi trước khi exclude |
|---|---|---|
| `security/`, `auth/`, `filters/` | Kiểm tra danh tính, quyền truy cập, token, request admission | Đây có phải ranh giới bảo mật chạy production không? |
| `gateway/`, `interceptors/` | Middleware, routing, bảo vệ endpoint, logging | Có thể bỏ qua một điểm vào quan trọng không? |
| `payment/`, `billing/` | Tiền, giao dịch, thanh toán, idempotency | Có rule tài chính/bảo mật bắt buộc không? |
| `legacy/` | Vẫn có thể nhận traffic và dữ liệu quan trọng | Mã có được chạy hoặc được đóng gói trong release không? |
| `generated/` | Có thể sinh controller, serializer hoặc code thực thi | Code sinh có được review/scan ở tầng khác không? |
| `integration/` hoặc source set tùy biến | Có thể chứa adapter production hoặc test integration | Source set nào tạo artifact phát hành? |
| `shared/`, `common/` | Utility tái sử dụng rộng, lỗi lan nhiều nơi | Có code nằm trên đường xử lý nhạy cảm không? |
| `migrations/`, `db/` | SQL/schema migration thay đổi dữ liệu | Có quy tắc riêng cho SQL/config không? |
| `scripts/`, `deployment/` | Script hoặc cấu hình có thể xử lý secret/quyền | Có scanner thích hợp cho format và chính sách này không? |

Nếu rule dành riêng cho Java AST, nó không thể kiểm tra mọi SQL/config script chỉ bằng cách đổi include pattern. Nhưng **giới hạn công cụ** phải được thể hiện rõ và có kiểm tra bổ sung thích hợp, thay vì xem file không hỗ trợ là sạch.

### 7.1. “Generated” không bảo đảm không cần kiểm tra

Một serializer hoặc client sinh tự động vẫn có thể được đóng vào artifact production. Nhóm có thể lựa chọn:

1. Kiểm tra **generator/template** và kiểm tra mẫu đầu ra.
2. Quét generated bytecode bằng rule phù hợp.
3. Chấp nhận exemption đối với một số rule phong cách trên source generated.
4. Chặn phát hành khi bộ generator không được kiểm soát hoặc sinh mã mới ngoài phạm vi đã phê duyệt.

Điều quan trọng là **được kiểm tra ở đâu và trách nhiệm thuộc ai**. Không nên tắt mọi rule bảo mật cho generated code chỉ vì người phát triển không muốn sửa tay các file do máy sinh.

## 8. Chính sách loại trừ nên có bằng chứng và người chịu trách nhiệm

Một exclusion tốt là một **quyết định có thể kiểm toán**, không phải mẹo để làm số warning giảm.

Ví dụ hồ sơ ngoại lệ:

```yaml
# MINH HỌA về chính sách, không phải file config của analyzer.
id: EXC-021
tool: source-analyzer
pathPattern: "**/build/generated/sources/annotationProcessor/**"
affectedRules: ["formatting", "naming"]
reason: "Mã do annotation processor tạo; rule phong cách kiểm tra ở template."
owner: "platform-build"
approvedBy: "code-quality-owner"
reviewAfter: "2027-03-01"
compensatingControl: "Production bytecode vẫn được quét bằng rule an toàn."
```

Chỉ đưa những field thực sự cần thiết vào hệ thống quản lý policy. Điều cốt lõi là:

- **Pattern hẹp** tới đúng thư mục, rule và source set.
- **Lý do cụ thể** và bằng chứng mã có được kiểm tra ở nơi khác.
- **Người sở hữu** và người duyệt ngoại lệ.
- **Thời điểm xem lại** khi cấu trúc repository hoặc tool version thay đổi.
- **Compensating control** khi phần bị exclude vẫn chạy production.

Không nên dùng mẫu như `**/legacy/**` như một ngoại lệ vô thời hạn nếu code trong thư mục đó vẫn có thể được gọi từ các entry point quan trọng.

## 9. Đo coverage bằng tập hợp, không chỉ đếm finding

Để kiểm toán chính xác, hãy xác định một **inventory** độc lập với lựa chọn đầu vào của analyzer.

Ký hiệu:

- `P`: tập đơn vị tiềm năng trong phạm vi dự án đang xét, xác định từ repository/build inventory.
- `X`: tập đơn vị **được loại trừ hợp lệ theo chính sách**, có lý do được duyệt.
- `E = P \setminus X`: tập đơn vị **bắt buộc** phải được kiểm tra.
- `A`: tập đơn vị analyzer đã **phân tích thành công theo những rule bắt buộc**.
- `U = E \setminus A`: tập đơn vị chưa có bằng chứng đã kiểm tra đầy đủ.

Một điều kiện hoàn tất phạm vi là:

\[
U=\varnothing.
\]

Chỉ số coverage thực thi:

\[
C_{\text{execution}} = \frac{|E\cap A|}{|E|}\times100\%\quad\text{khi }|E|>0.
\]

Nếu `E` rỗng **bất thường** trong module production bắt buộc, phải coi đó là dấu hiệu cần kiểm tra discovery/config; không được tự gán 100%.

### 9.1. Ví dụ tính tay

Một repository có:

```text
P: 150 Java source files in declared release scope
X:  20 generated files, đã được phê duyệt exclude khỏi source style checks
E: 130 files required for those style checks

A: 122 files successfully analyzed
U:   8 files unexpectedly skipped or failed
```

Khi đó:

\[
C_{\text{execution}} = 122/130 \times 100\% \approx 93{,}85\%.
\]

Dù analyzer báo `0 findings`, **8 tệp bắt buộc chưa có kết quả thành công**. Quality gate của kiểm tra này phải đánh dấu **INCOMPLETE**.

**Quan trọng:** ví dụ `X=20` chỉ áp dụng cho **những style checks được nêu**. Nếu cùng 20 file phải qua rule bảo mật bytecode, chúng **không thuộc `X`** của ma trận kiểm tra bảo mật tương ứng. Không có một danh sách exclude chung hợp lệ cho mọi rule.

### 9.2. Đếm file vẫn có thể che thiếu rule

Giả sử `AuthFilter.java` được parse thành công và chạy 4 trong 5 rule; rule taint timeout. Tính coverage chỉ theo file có thể báo “đã quét”, nhưng một kiểm tra bắt buộc vẫn chưa hoàn tất.

Một cách biểu diễn chính xác hơn là đơn vị:

```text
(module, artifact/source set, class-or-file, rule-id)
```

Và trạng thái tương ứng:

```text
ANALYZED
EXCLUDED_BY_APPROVED_POLICY
NOT_DISCOVERED
SKIPPED_UNEXPECTEDLY
TIMED_OUT
PARSE_FAILED
RULE_FAILED
UNKNOWN
```

Khi tính coverage theo `(đơn vị, rule)`, có thể xác định đúng lỗ hổng của một rule nặng mà không báo nhầm cả file chưa từng được parse.

## 10. Manifest: phải biết tệp nào được kỳ vọng và tệp nào thực sự được quét

**Manifest** là danh sách có thể kiểm chứng về đơn vị đầu vào và trạng thái của chúng. Một report tốt không chỉ lưu danh sách finding, mà còn ghi **những gì đã được xét**.

Ví dụ JSON minh họa:

```json
{
  "commit": "abc123",
  "tool": "example-static-analyzer",
  "ruleset": "java-security-v2",
  "policyScope": {
    "requiredUnits": 130,
    "approvedExclusions": 20
  },
  "execution": {
    "successfullyAnalyzed": 122,
    "unexpectedlySkipped": 6,
    "timedOut": 2,
    "unresolved": 0
  },
  "findings": [],
  "status": "INCOMPLETE"
}
```

Dù `"findings": []`, trạng thái vẫn là `INCOMPLETE` vì 8 đơn vị bắt buộc chưa hoàn tất. Đây là báo cáo trung thực hơn “scan succeeded / 0 issues”.

### 10.1. Không lấy manifest từ cùng bộ lọc sai làm nguồn sự thật duy nhất

Giả sử scanner dùng `include: app/**` và chỉ liệt kê những file khớp. Nó có thể báo:

```text
Discovered: 82
Analyzed:   82
Completion: 100%
```

Nhưng chính sách dự án lại yêu cầu cả `app` và `gateway` với tổng 115 tệp. Con số 100% **chỉ đúng với inventory do scanner tự nhìn thấy**. Nếu dùng cùng một nguồn sai để xác định mẫu số và tử số, ta không thể phát hiện module gateway bị mất.

Giải pháp là có một **expected inventory độc lập**, chẳng hạn dựa vào module/source-set được công bố trong build và một danh sách production artifact cần phát hành. Sau đó so sánh danh sách đó với manifest của scanner.

### 10.2. Theo dõi file bằng định danh ổn định

Để đối chiếu, nên chuẩn hóa:

- Đường dẫn tương đối với **repository root hoặc module root được khai báo**.
- Dấu `/` trên các nền tảng theo một quy ước.
- Tên module và source set.
- Định danh class hoặc artifact đối với bytecode analyzer.
- Rule ID và tool version.
- Commit SHA hoặc checksum liên quan.

Nếu analyzer dùng absolute path chứa workspace tạm như `/home/runner/work/...` mà expected inventory dùng `D:/...`, cần chuẩn hóa theo quy tắc đã kiểm nghiệm; **không được coi tên tệp giống nhau ở hai module là cùng một đơn vị**.

## 11. Multi-module Java: tệp có trong repository nhưng task không chạy

Trong Gradle hoặc Maven multi-module, một module mới không tự được mọi công cụ phân tích đưa vào lifecycle.

Ví dụ:

```text
root/
  app/
  gateway/
  billing/
  build.gradle.kts
  settings.gradle.kts
```

Giả sử pipeline chỉ gọi task phân tích của `app` và `billing`. Module `gateway` vẫn được compile hoặc đóng gói theo workflow khác nhưng **không có task analyzer chạy**.

### 11.1. Cách kiểm tra với Gradle

Các lệnh dưới đây là **gợi ý điều tra**, không phải bảo đảm mọi dự án đều có những task này:

```bash
./gradlew projects
./gradlew :gateway:tasks --all
./gradlew :gateway:check --info
```

Hãy kiểm tra:

1. `gateway` có được include trong cấu hình multi-project hiện tại không?
2. Plugin analyzer có áp dụng cho `gateway` không?
3. Task analyzer có được nối vào `check` hoặc lifecycle CI thực sự chạy không?
4. Task có báo `SKIPPED`, `NO-SOURCE`, `UP-TO-DATE`, `FROM-CACHE`, hay đã chạy đầy đủ?
5. Nếu dùng cache, key và artifact có khớp mã, rule set, tool version hiện tại không?
6. Nếu dùng bytecode analyzer, đầu vào `.class` của `gateway` có thực sự tồn tại và đúng phiên bản không?

`UP-TO-DATE` và `FROM-CACHE` không mặc nhiên là lỗi: chúng **có thể hợp lệ** nếu cache/incremental input tracking đáng tin. Nhưng `NO-SOURCE` trên module lẽ ra có mã production là tín hiệu cần điều tra.

### 11.2. Cách kiểm tra với Maven

Trong Maven, kiểm tra module nào nằm trong reactor, goal nào được gắn vào phase và profile nào đang kích hoạt. Một lệnh như:

```bash
mvn verify
```

chỉ chạy những plugin/execution đã được cấu hình cho các module được chọn. Nó **không tự bảo đảm** mọi analyzer hiện có đều chạy trên mọi module.

Nếu một profile CI tắt plugin hoặc cấu hình skip, cần ghi **tên profile, module, plugin goal và scope thực tế** trong báo cáo.

## 12. Source set, generated code và artifact phát hành

Trong Java, “tất cả `src/main/java`” chỉ là một giả định thường gặp. Một dự án có thể có source set tùy biến, annotation processing hoặc build pipeline tạo thêm code.

```text
module/
  src/main/java/
  src/test/java/
  src/integrationTest/java/
  build/generated/sources/annotationProcessor/java/main/
  build/classes/java/main/
  build/libs/module.jar
```

### 12.1. Phân biệt ba câu hỏi

1. **Mã nào được commit trong repository?**
2. **Mã nào được compile hoặc sinh thành bytecode?**
3. **Mã nào được đóng gói và có thể thực thi trong artifact production?**

Ba tập này có thể **không giống nhau**. Một analyzer source-level có thể không quét generated Java nhưng một bytecode analyzer vẫn có thể quét class tương ứng. Ngược lại, một source scan trên repository không bảo đảm mọi class được đóng gói trong JAR đều xuất phát từ những source đã quét.

Với các kiểm tra bảo mật, cần suy nghĩ **theo artifact phát hành** và các entry point có thể chạy. Với kiểm tra phong cách mã nguồn, có thể chọn phạm vi khác nhưng phải công bố rõ.

### 12.2. Mã không thuộc Java source cần scanner thích hợp

Một bộ rule Java không tự phát hiện lỗi ở file:

- SQL migration.
- YAML/XML cấu hình security hoặc dependency.
- Dockerfile, deployment manifest.
- JavaScript front-end.
- File policy dùng bởi gateway/proxy.

Nếu những file đó quan trọng, cần **một rule/tool phù hợp với format**, không chỉ thêm đường dẫn vào include list của một Java-only analyzer rồi xem như đã kiểm tra.

## 13. PR-only scan, incremental analysis và nguy cơ lỗ hổng kéo dài

Nhiều hệ thống chạy phân tích chỉ trên tệp **thay đổi trong pull request** để giảm thời gian. Cách này hữu ích nhưng khác kiểm tra toàn bộ hệ thống.

### 13.1. “Không thay đổi” không đồng nghĩa “không liên quan”

Giả sử PR sửa method `sanitize` trong module A, còn một sink nguy hiểm ở module B không đổi:

```text
PR changed:
    module-a/Sanitizer.java

Unchanged:
    module-b/SqlGateway.java
```

Nếu chỉ quét tệp thay đổi và bỏ qua module B, một đường taint liên phương thức mới phát sinh có thể **không được phát hiện**. Một rule liên phương thức cần phạm vi đủ để nhìn **source, propagation và sink**; giới hạn ở một file đơn có thể không đủ.

### 13.2. Incremental cache cần invalidation đúng

Một công cụ có thể dùng kết quả đã lưu cho code không đổi. Nhưng dependency của phương thức, classpath, annotation hoặc rule set có thể đổi khiến kết quả cũ không còn hợp lệ.

Phân tích incremental đáng tin cần biết những input nào làm **một summary hoặc finding trở nên lỗi thời**. Nếu thiếu cơ chế invalidation, kết quả `0 new findings` chỉ là một tín hiệu từ **phạm vi tăng dần**, không thể tự nâng thành xác nhận toàn bộ release sạch.

### 13.3. Chính sách phối hợp

Một lựa chọn thực tế:

- **IDE/PR nhanh:** quét phần thay đổi với rule phù hợp, phản hồi sớm.
- **CI bắt buộc:** xác minh những module và luật trọng yếu ở phạm vi policy.
- **Release/định kỳ:** thực hiện full scan hoặc đối chiếu cached result đã được xác minh.
- **Sau thay đổi cấu hình exclude/include:** chạy lại kiểm tra trên phạm vi bị ảnh hưởng; không giữ nguyên dấu PASS của các lần quét cũ nếu tiền đề đã thay đổi.

Không có một lịch chạy nào đúng cho mọi tổ chức; điểm cốt lõi là **không gán nhãn full scan cho kết quả chỉ từ PR diff**.

## 14. Kiểm chứng exclusion bằng phép thử sentinel

Một cấu hình exclude có thể **trông hợp lý** nhưng khớp nhầm file. Ngoài việc đọc cấu hình, nhóm có thể tạo một **sentinel test** để xác minh rule và scope.

**Sentinel** là một mẫu mã/đơn vị thử nghiệm được thiết kế để tạo ra **một finding dự kiến, có thể kiểm tra tự động** dưới một rule đã bật.

### 14.1. Kịch bản thử trong môi trường riêng

1. Chọn một rule **được xác nhận đang hoạt động** và có ví dụ vi phạm đơn giản, ổn định.
2. Tạo một fixture trong thư mục **phải được quét**, dùng trong nhánh/test workspace dành riêng (không đưa lỗi vào production).
3. Chạy analyzer cùng cấu hình CI thật.
4. Xác nhận report có **finding đúng rule ID, đúng đường dẫn fixture**.
5. Tạo một fixture tương đương trong thư mục **được exclude hợp lệ** và xác nhận không được đưa vào những **đơn vị bắt buộc**.
6. Cố tình thử một đường dẫn gần giống nhưng **không nên bị exclude**, ví dụ `security-review` so với `security`, để bắt lỗi pattern quá rộng.
7. Xóa các fixture khỏi artifact production sau kiểm thử.

Ví dụ cây fixture:

```text
fixtures/expected-included/Sentinel.java
fixtures/expected-excluded/generated/Sentinel.java
fixtures/expected-included/security/SecuritySentinel.java
```

Tùy tool, fixture có thể cần được đặt **trong source set hợp lệ, biên dịch thành classfile hoặc import vào architecture test**, không chỉ tạo file nằm ngoài build.

### 14.2. Không chỉ kiểm tra “có warning” hay “không warning”

Nếu rule đang tắt, fixture trong thư mục included cũng không sinh finding. Khi đó việc không có warning ở thư mục excluded **không chứng minh exclude đúng**.

Cần đồng thời kiểm tra:

```text
Included fixture:
    discovered = true
    analyzed = true
    expected rule finding = present

Approved excluded fixture:
    recognized by policy = true
    excluded status = recorded

Accidentally excluded critical fixture:
    expected to be analyzed
    if absent -> FAIL scope verification
```

Đối với các rule phân tích phức tạp, sentinel nên thể hiện một đường lỗi mà checker thật sự hỗ trợ; không nên suy ra mọi rule đều bắt được cùng một mẫu. Kết quả sentinel chứng minh **đường chạy scanner và rule hoạt động đối với fixture ấy**, không chứng minh mọi bug có thể được tìm thấy.

## 15. Đọc chính sách include/exclude bằng kiểm thử so khớp

Trước khi chấp nhận một pattern, hãy tạo một **bảng test kỳ vọng**. Ví dụ với cấu hình giả định loại trừ đúng `build/generated/sources/**` trong module:

| Đường dẫn tương đối với module | Kỳ vọng | Lý do |
|---|---|---|
| `src/main/java/com/acme/security/AuthFilter.java` | INCLUDE | Mã phân quyền production |
| `src/main/java/com/acme/payment/ChargeService.java` | INCLUDE | Mã tài chính production |
| `src/main/java/com/acme/legacy/OldHandler.java` | INCLUDE | Legacy vẫn nằm trong artifact chạy |
| `build/generated/sources/annotationProcessor/java/main/Meta.java` | EXCLUDE khỏi một số source style checks | Chính sách generated source cụ thể |
| `src/main/java/com/acme/generated/ManualAdapter.java` | INCLUDE | Tên folder giống generated nhưng code do nhóm sở hữu |
| `src/test/java/com/acme/AuthFilterTest.java` | TÙY RULE | Test có thể là ngoài scope của production rule nhưng thuộc test rule |
| `build/classes/java/main/com/acme/security/AuthFilter.class` | TÙY TOOL | Bytecode analyzer có thể phải INCLUDE |

Sau đó dùng **cơ chế kiểm tra matcher của đúng công cụ hoặc một script fixture được kiểm nghiệm** để xác nhận kết quả thực. Bảng kỳ vọng là chính sách, còn kết quả matcher là bằng chứng.

### 15.1. Đừng dùng pattern substring quá rộng

Nếu một rule đang kiểm tra đường dẫn bằng kiểu “chứa chuỗi `test`”, nó có thể nhầm:

```text
src/main/java/com/acme/TestPaymentGateway.java
src/main/java/com/acme/ContestService.java
src/test/java/com/acme/PaymentGatewayTest.java
```

Tên `TestPaymentGateway` không đủ để kết luận đây là test source. Tương tự, từ `legacy` trong tên package không chứng minh code không được chạy.

**Ưu tiên ranh giới theo module/source set đã xác thực**, rồi mới đến path pattern đủ hẹp. Đừng dùng một regex mơ hồ để thay thế metadata build vốn đã biết.

## 16. Risk-based exclusions và phần mã có độ quan trọng cao

Đôi khi ngân sách phân tích có giới hạn và không thể chạy rule nặng trên mọi phương thức. Khi đó cần phân loại **mức độ ưu tiên và mức rủi ro của phần bị giảm độ bao phủ**, không âm thầm bỏ mã.

### 16.1. Những vùng nên ưu tiên bảo vệ

- Entry points nhận request hoặc message từ bên ngoài.
- Authentication, authorization, RBAC/ABAC, token validation.
- Xử lý SQL/query, file path, command invocation, serialization và secret.
- Payment, billing, inventory, chính sách giao dịch.
- Lời gọi JNI/native và code dùng reflection/plugin ở ranh giới tin cậy.
- Những module có dữ liệu nhạy cảm và tác động cao khi sai.
- Các đoạn code được nhiều module gọi hoặc là điểm tích hợp trung tâm.

Một rule nullness đơn giản có thể chạy toàn dự án, trong khi rule taint liên phương thức nặng hơn ưu tiên kiểm tra sâu các entry/sink quan trọng. Nhưng nếu chính sách bảo mật quy định phần đó **bắt buộc**, timeout/skip phải làm gate **INCOMPLETE**; không nên ghi “không có rủi ro” khi thiếu bằng chứng.

### 16.2. Exclusion phải có cơ chế bù

Nếu một phần code không thể quét bằng analyzer hiện tại, lựa chọn bù có thể gồm:

- Static analyzer khác có hỗ trợ syntax/bytecode/API tương ứng.
- Review bảo mật chuyên sâu cho phần code bắt buộc.
- Kiểm thử tích hợp, fuzzing hoặc test hợp đồng cho những đường quan trọng.
- Dependency/SCA scan với mã bên thứ ba.
- Kiểm soát generator/template và kiểm tra output.
- Nâng phiên bản tool hoặc cải thiện classpath để loại bỏ lý do kỹ thuật của exclusion.

**Biện pháp bù không tự làm phần excluded trở thành “đã quét”**. Report cần ghi rõ: phần nào thiếu coverage, do ai chấp nhận, bằng chứng bổ sung nào được dùng.

## 17. Quality gate phải tách kết quả phân tích khỏi độ hoàn tất

Một policy CI nên có ba kết quả chính:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| `PASS` | Đúng scope, rule bắt buộc hoàn tất; không finding vượt chính sách | Có thể cho bước kế tiếp theo policy |
| `FAIL` | Có finding vi phạm policy ở phần đã được phân tích | Sửa hoặc xử lý exception được duyệt |
| `INCOMPLETE` | Không chứng minh được phạm vi/rule hoàn tất | Không công nhận là clean; điều tra scope/lỗi |

Nếu có **cả finding và incomplete**, hệ thống nên báo **hai chiều trạng thái** (ví dụ `INCOMPLETE + FINDINGS_PRESENT`) thay vì xóa findings hoặc biến job xanh.

### 17.1. Logic gate minh họa

```text
function evaluate(run, policy):
    if not run.started:
        return INCOMPLETE("Analyzer not run")

    if not run.reportIsCurrent or not run.reportIsValid:
        return INCOMPLETE("Missing/stale/invalid report")

    expected = inventoryFromApprovedPolicy(policy)
    successful = unitsSuccessfullyAnalyzed(run)

    if expected is unexpectedly empty:
        return INCOMPLETE("Suspicious empty scope")

    if any unit in expected not in successful:
        return INCOMPLETE("Missing required units or rules")

    if run.hasUnresolvedRequiredRuleErrorOrTimeout:
        return INCOMPLETE("Analysis error or timeout")

    if run.findingsExceedPolicyThreshold:
        return FAIL("Policy findings present")

    return PASS("Complete for declared scope and rules")
```

Đây là **giả mã**, không phải API của Gradle/PMD/SpotBugs. Khi triển khai, cần kiểm tra các trạng thái thực tế do mỗi tool xuất ra.

### 17.2. Exit code bằng 0 chưa đủ

Một tiến trình trả exit code 0 có thể chỉ có nghĩa là “không xảy ra lỗi theo quy ước của chương trình” hoặc “không finding vượt ngưỡng”. Nó không luôn bảo đảm:

- Task của mọi module đã chạy.
- Tập include/exclude đúng chính sách.
- Mọi rule liên phương thức đã hoàn tất không timeout.
- Report của đúng commit đã được tạo.
- Không có finding bị suppression hoặc baseline che.

Vì thế **manifest, report provenance, logs và completion status** là những tín hiệu bổ sung thiết yếu.

## 18. Tình huống tổng hợp: dấu xanh trên một lần quét thiếu phạm vi

Một dự án có ba module production:

```text
app:      80 Java files
gateway:  35 Java files
billing:  45 Java files
----------------------
Total:   160 Java files
```

Chính sách yêu cầu **toàn bộ 160 tệp** tham gia kiểm tra một nhóm rule bảo mật. Lần CI thực tế:

- `app`: 80 tệp quét thành công, không finding.
- `billing`: 40 tệp quét thành công, 5 tệp bị timeout ở rule taint.
- `gateway`: 35 tệp bị loại vì mẫu `**/gateway/**` ngoài ý muốn.
- Dashboard báo `0 critical findings` và task wrapper trả trạng thái thành công.

Kết quả theo policy:

```text
Expected required:              160
Successfully analyzed:          120
Timed out:                        5
Unexpectedly excluded:           35
Missing required result:         40

Findings reported:                0
Execution coverage:           75.0%
Final quality gate:     INCOMPLETE
```

Một người đọc chỉ nhìn `0 critical findings` có thể tưởng mã xử lý request trong gateway đã an toàn. Nhưng thực tế **toàn bộ gateway chưa có kết quả phân tích**.

### 18.1. Thứ tự xử lý nên làm

1. Xác nhận 160 tệp là inventory đúng của scope bắt buộc.
2. Xác minh mẫu `**/gateway/**` thực sự là nguyên nhân bỏ 35 file, không phải parser hoặc missing task.
3. Thu hẹp/gỡ exclusion theo chính sách, kiểm thử matcher với `TokenFilter.java` và `AccessGate.java`.
4. Điều tra 5 timeout ở `billing`; giữ trạng thái chưa hoàn tất cho đến khi xử lý được hoặc có ngoại lệ policy rõ ràng.
5. Chạy lại analyzer trên **toàn bộ scope bắt buộc** với cùng ruleset và đúng artifact/commit.
6. Xác minh manifest, report, log và quality gate; nếu có finding mới, xử lý theo severity.
7. Thêm regression test để một PR sau này không tái đưa `gateway` ra khỏi scope.

**Không được “sửa” vấn đề bằng cách đổi mẫu số xuống 120 tệp** nếu chính sách vẫn yêu cầu 160 tệp. Mẫu số phải xuất phát từ **yêu cầu kiểm tra được phê duyệt**, không phải chỉ từ những gì analyzer tình cờ nhìn thấy.

## 19. Những tình huống false positive, false negative và unknown

### 19.1. False negative do loại trừ

Một lỗi NPE thật nằm trong `AuthFilter.java`, nhưng file bị exclude. Analyzer báo 0 NPE. Đây là **lỗ hổng phát hiện do coverage**, không phải bằng chứng thuật toán nullness kém chính xác trên phần mã mà nó đã xử lý.

### 19.2. False positive do scope/model không đầy đủ

Một rule taint có thể thiếu summary cho thư viện hoặc một implementation, rồi giữ khả năng dữ liệu chưa được sanitize và báo đường nguy hiểm thực tế không khả thi. Có thể đây là **false positive do mô hình bảo thủ**. Cách khắc phục khác hoàn toàn so với việc file security bị exclude.

### 19.3. Unknown do quá trình phân tích chưa hoàn tất

Nếu scanner timeout hoặc parser thất bại trên một file bắt buộc, không có đủ bằng chứng để gọi file đó **clean** hay **dirty**. Trạng thái đúng là `UNKNOWN/INCOMPLETE`, đồng thời giữ mọi finding đã phát hiện ở những phần khác.

### 19.4. Triaging một finding cần xem cả hai chiều

Khi có một warning ở code A, đừng vội dismiss vì “đường tới code B không xuất hiện trong call graph”. Nếu class B bị exclude, thiếu classpath hoặc chưa được compile, một **call edge bị thiếu** có thể khiến đường hiện tại bị mô hình sai.

Kết luận “không có đường tới sink” chỉ đáng tin trong **entry points, classpath, tập class, rule và mô hình runtime** đã được xác minh.

## 20. Quy trình audit một thay đổi exclusion trong code review

Khi PR thay đổi `include/exclude`, hãy review như một thay đổi ảnh hưởng **phạm vi kiểm soát an toàn**, không phải chỉnh format vô hại.

1. **Xác định lý do:** timeout, false positive, code sinh, tăng tốc hay thay cấu trúc module?
2. **Liệt kê diff của tập file trước/sau:** file/class/rule nào mới bị exclude?
3. **Đánh dấu vùng nhạy cảm:** có authentication, authorization, payment, database hay resource management trong tập mới bị mất không?
4. **Kiểm tra chính sách:** exclusion là rule-specific hay toàn bộ scanner? Có được owner duyệt không?
5. **Kiểm tra matcher:** pattern có khớp directory ngoài ý muốn, phân biệt case, slash và module root đúng không?
6. **Kiểm tra artifact:** file được loại có xuất hiện trong JAR/production deployment không?
7. **Đối chiếu coverage:** expected inventory, analyzed units và timeout/skip sau thay đổi.
8. **Kiểm tra sentinel:** positive fixture vẫn được phân tích; negative fixture chỉ bị bỏ theo policy.
9. **Ghi ngoại lệ và thời điểm xem lại:** không để pattern mơ hồ sống vô thời hạn.
10. **Chạy lại kiểm tra đủ phạm vi:** không dùng report cũ của cấu hình trước thay đổi.

Một mẫu reviewer question hiệu quả:

> “Có thể liệt kê chính xác những file/rule mới bị mất coverage sau PR này, nêu lý do chấp nhận và bằng chứng phần code quan trọng vẫn được kiểm tra không?”

Câu hỏi này cụ thể hơn việc chỉ hỏi “bản build có xanh không?”.

## 21. Bài tập tự kiểm tra

### Bài 1 — Phạm vi và kết luận

Một analyzer quét 70/90 tệp Java production, không có finding. 20 tệp còn lại nằm ngoài include pattern. Có thể kết luận 90 tệp sạch không? Bạn cần thông tin gì về 20 tệp đó?

### Bài 2 — Glob quá rộng

Giả sử công cụ dùng glob kiểu nhiều cấp thư mục như các ví dụ trong bài. Một policy exclude `**/security/**` trong dự án có `src/main/java/.../security/AuthFilter.java`. Rủi ro gì phát sinh? Đề xuất cách thay pattern hoặc chính sách.

### Bài 3 — Source và bytecode

Một task PMD quét đủ `src/main/java` của `app`, nhưng task SpotBugs chỉ nhận `app/build/classes/java/main` và không có `gateway`. Có thể gộp hai kết quả “0 warning” thành “cả app và gateway sạch” không? Vì sao?

### Bài 4 — Generated code

Đội dự án exclude `**/generated/**` khỏi tất cả rule. Một generated controller được đóng vào production JAR. Hãy nêu hai câu hỏi cần trả lời trước khi chấp nhận exclusion này.

### Bài 5 — Tính coverage

Cho `P` có 200 đơn vị, `X` là 20 đơn vị được phê duyệt loại trừ cho một rule, `A` chứa 171 đơn vị bắt buộc đã phân tích thành công. Tính `|E|`, `|U|` và `C_execution`. Trạng thái gate nên là gì nếu không có finding?

### Bài 6 — Exclusion và suppression

Một tệp có 3 finding được baseline chấp nhận; một tệp khác bị exclude từ bước discovery. Hai tệp có được cùng gắn nhãn `ANALYZED_CLEAN` không? Vì sao?

### Bài 7 — PR-only scan

Một PR chỉ đổi `Sanitizer.java` nhưng có đường dữ liệu tới `SqlGateway.java` không đổi. Vì sao quét một file thay đổi có thể bỏ sót lỗi mới? Phân tích nào cần phạm vi rộng hơn?

### Bài 8 — Sentinel

Một fixture có lỗi dự kiến được tạo trong thư mục `included` nhưng scanner không báo finding; fixture `excluded` cũng không báo. Có thể kết luận exclude hoạt động đúng không? Nêu ít nhất ba giả thuyết khác.

### Bài 9 — Report rỗng, task skipped

Gradle trả `NO-SOURCE` cho analyzer trên module `gateway`, trong khi module này chứa class production. Quality gate nên xử lý thế nào? Cần kiểm tra những gì?

### Bài 10 — Thay đổi tên thư mục

Một thư mục `security` được đổi thành `Security`. Tại môi trường A, exclude pattern vẫn khớp; tại môi trường B, không khớp. Vì sao có sự khác biệt? Làm sao tạo test độc lập với giả định sai?

### Bài 11 — Ma trận theo rule

Một file được kiểm tra 4 rule: 3 rule hoàn tất, 1 rule taint timeout. Có thể ghi file `ANALYZED` chung cho tất cả kiểm tra không? Một cách tổ chức manifest tốt hơn là gì?

### Bài 12 — Kiểm tra chính sách

Một PR thêm exclude `**/legacy/**` với lý do “có quá nhiều false positive”. Code trong `legacy` vẫn nhận request production. Hãy nêu cách xử lý tốt hơn so với tắt toàn bộ scanner ở thư mục đó.

### Gợi ý đáp án

- **Bài 1:** Không. Phải biết 20 tệp thuộc scope bắt buộc hay exclusion được duyệt, có chạy production không, có được scanner khác kiểm tra không; trạng thái chưa xác minh là `INCOMPLETE`.
- **Bài 2:** Rule có thể bỏ qua toàn bộ logic security; cần loại trừ hẹp theo đúng generated/test fixture và rule, còn production security phải thuộc phạm vi bắt buộc.
- **Bài 3:** Không. PMD và SpotBugs kiểm tra input/rule khác nhau; `gateway` chưa được quét bởi bytecode analyzer, nên kết luận chỉ đúng theo từng tool/scope.
- **Bài 4:** Generated controller có được quét bytecode hoặc kiểm tra generator/template không? Rule bảo mật nào vẫn áp dụng cho artifact production, ai chịu trách nhiệm review exemption?
- **Bài 5:** `|E|=200-20=180`; `|U|=180-171=9`; `C=171/180×100%=95\%`. Gate `INCOMPLETE` khi còn 9 đơn vị bắt buộc chưa hoàn tất.
- **Bài 6:** Không. Tệp baseline đã được quét và có finding được chấp nhận/ẩn; tệp excluded chưa chắc được quét. Cả hai đều không tương đương `ANALYZED_CLEAN`.
- **Bài 7:** Summary/propagation có thể thay đổi ở file A và tạo đường taint mới tới sink B; cần interprocedural analysis và đủ callee/entry/sink trong phạm vi, hoặc incremental cache được invalidation chính xác.
- **Bài 8:** Không. Rule có thể tắt, source set fixture chưa được chọn, parser lỗi, fixture không thực sự vi phạm hợp đồng, hoặc report bị lọc.
- **Bài 9:** `INCOMPLETE`. Xem source set, module tasks, plugin applied, file discovery, compiler output, configuration và manifest; không coi `NO-SOURCE` là sạch nếu inventory kỳ vọng có code.
- **Bài 10:** Matcher có thể phân biệt hoa/thường tùy OS/tool/cấu hình. Kiểm nghiệm bằng bảng path và test trên môi trường CI mục tiêu, không suy đoán.
- **Bài 11:** Không. Dùng đơn vị `(file/class, rule)` với trạng thái riêng; rule taint là `TIMED_OUT` và toàn phạm vi cần thiết chưa hoàn chỉnh.
- **Bài 12:** Phân loại false positive theo rule, cải thiện summary/annotation, tạo suppression có lý do hoặc policy exception hẹp, ưu tiên quét mã legacy đang chạy production và đặt hạn review.

## 22. Checklist dành cho người vận hành static analysis

- [ ] Có inventory độc lập của **module, source set, tệp/class và rule bắt buộc**.
- [ ] Include/exclude được kiểm tra trên **đúng path root và matcher semantics**.
- [ ] Không có pattern quá rộng vô tình loại **security, gateway, payment, data access hoặc legacy production**.
- [ ] Những exclusion được phê duyệt có **lý do, owner, phạm vi rule và thời hạn xem lại**.
- [ ] Source analyzer và bytecode analyzer đều có phạm vi được định nghĩa riêng.
- [ ] Generated code được phân loại theo **artifact runtime và compensating control**, không chỉ theo tên folder.
- [ ] Build/CI thực sự gọi task trên mọi module bắt buộc, không có `NO-SOURCE` ngoài dự kiến.
- [ ] Report manifest ghi **analyzed, excluded, skipped, timed out, failed**, không chỉ số finding.
- [ ] `0 findings` không tự đổi thành PASS khi còn đơn vị/rule bắt buộc chưa xử lý.
- [ ] Report/cached result khớp **commit, tool version, ruleset và classpath**.
- [ ] Thay đổi exclusion có **diff phạm vi**, test matcher/sentinel và review như một thay đổi kiểm soát rủi ro.
- [ ] Những source set, ngôn ngữ hoặc artifact không được Java analyzer hỗ trợ có quy trình kiểm tra bổ sung phù hợp.

## 23. Tổng kết

**Đường dẫn loại trừ là một quyết định về phạm vi kiểm tra**, không phải một sửa lỗi trong chương trình. Một pattern glob hay regex quá rộng có thể khiến những file chứa logic xác thực, phân quyền, thanh toán và xử lý dữ liệu quan trọng **không được phân tích** mà dashboard vẫn hiện **0 finding**.

Muốn tin vào kết quả phân tích tĩnh Java, phải tách **include/exclude ở bước discovery**, **thất bại trong quá trình rule**, **suppression/baseline ở báo cáo** và **task bị skip trong build**. Sau đó dùng inventory và manifest độc lập để chứng minh phần mã/rule bắt buộc đã được xử lý đầy đủ; nơi không đủ bằng chứng phải ghi **INCOMPLETE**, không phải “clean”.

Khi thiết kế IDE/build/CI, hãy áp dụng exclusion hẹp có người chịu trách nhiệm, kiểm tra pattern bằng test thực, ưu tiên phần code có rủi ro cao, và luôn đối chiếu **scope được yêu cầu** với **scope thực sự đã quét**. Đây là điều kiện nền tảng để cảnh báo, mức độ false positive và cả những dấu xanh của static analysis thực sự có ý nghĩa.
