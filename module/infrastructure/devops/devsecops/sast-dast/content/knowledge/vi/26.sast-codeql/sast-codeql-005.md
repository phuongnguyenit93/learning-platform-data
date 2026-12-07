# Lựa chọn bộ truy vấn và quản lý query pack

## 1. Vì sao chọn đúng truy vấn quan trọng không kém chạy CodeQL thành công?

**CodeQL** là công cụ **SAST** phân tích mã nguồn thông qua cơ sở dữ liệu được trích xuất từ dự án và một tập truy vấn (*queries*) mô tả mẫu/luồng cần tìm. Nếu cùng một database được phân tích bằng hai tập truy vấn khác nhau, báo cáo có thể khác đáng kể: một lần tập trung vào lỗ hổng bảo mật có độ chính xác cao, lần kia thêm kiểm tra mở rộng và chất lượng mã. **Không thể diễn giải “CodeQL không phát hiện” mà không biết đã chạy truy vấn nào, trên mã nào và bằng phiên bản gì.**

Ví dụ: một dịch vụ Java Spring sử dụng JDBC, OAuth/OIDC, lớp xác thực tự viết và một helper ghép SQL. Nếu bộ truy vấn được chọn không gồm phân tích liên quan **SQL injection** hoặc mô hình chưa nhận ra helper nội bộ, CodeQL có thể không phát hiện luồng quan trọng dù lệnh chạy thành công. Ngược lại, thêm quá nhiều truy vấn thử nghiệm thiếu kiểm chứng có thể gây **false positives**, làm chậm PR và tạo thói quen bỏ qua cảnh báo.

Bài thuộc chương **SAST với CodeQL** của module **DEVSECOPS_SAST_DAST**. Mục tiêu chung là phân biệt SAST/DAST, đọc và xác minh findings, xử lý cảnh báo sai, kết hợp **Semgrep, CodeQL và OWASP ZAP** vào CI/CD. Bài này đi sâu vào **quyết định dùng query suite nào, cách đóng gói/truy vết query pack, kiểm soát dependency/version và giữ kết quả đáng tin khi công cụ hoặc dự án thay đổi**.

### 1.1. Kết quả học tập

Sau bài, người đọc có thể:

1. Phân biệt **CodeQL query**, **query suite**, **query pack** và **library pack**.
2. Giải thích vai trò các nhóm truy vấn **default, security-extended, security-and-quality** trong cấu hình CodeQL code scanning hỗ trợ.
3. Chọn bộ truy vấn theo **ngôn ngữ, kiến trúc, threat model, tài sản và độ chính xác mong muốn**.
4. Hiểu **metadata** của query: ID, kind, tags, severity, precision và alert message.
5. Tổ chức một **query pack nội bộ** với metadata, thư viện phụ thuộc, bộ kiểm thử và owners.
6. Ghim **phiên bản CodeQL CLI, pack dependencies, lockfile và CI configuration** để kết quả tái lập.
7. Thử queries trên mẫu **cố ý có lỗi và bản an toàn**, xác minh TP/FP/coverage trước khi bật merge gate.
8. Quản trị **đổi rule, thêm/bỏ query, phát hành pack, rollback và ngoại lệ** mà không làm thất lạc findings.
9. Xử lý các trường hợp **scan thất bại, database thiếu module, pack không resolve hoặc SARIF lỗi**, không biến thành báo cáo sạch giả.

**Phạm vi an toàn:** Mẫu code và các tình huống kiểm thử chỉ dành cho repository/lab được quyền sử dụng; không thử khai thác hoặc quét ứng dụng bên ngoài phạm vi. Các cấu hình minh họa có thể cần điều chỉnh theo **CodeQL CLI, ngôn ngữ, phiên bản query packs và nền tảng CI** của tổ chức; không xem chúng là cấu hình production đã được kiểm chứng.

## 2. Bốn tầng cấu thành một kết quả CodeQL

~~~mermaid
flowchart LR
    A["Source + build config"] --> B["CodeQL extraction / database"]
    C["CodeQL CLI + packs + versions"] --> D["Query/suite selection"]
    B --> E["Analysis"]
    D --> E
    E --> F["SARIF / findings / diagnostics"]
    F --> G["Triage + CI/CD policy"]
~~~

Một kết quả chỉ đáng tin khi **cả bốn tầng** được xác nhận:

- **Đối tượng:** source commit, module, ngôn ngữ và build profile được trích xuất.
- **Bộ phân tích:** CLI/extractor và database hợp lệ.
- **Quy tắc:** đúng query IDs, suite selection, package versions và dependency models.
- **Quyết định:** report parse hợp lệ, findings được triage, gate đánh giá theo policy.

Nếu thiếu database của module admin, việc thêm query bảo mật không làm module ấy xuất hiện. Nếu code đã trích xuất đủ nhưng một query quan trọng không được include, mở rộng build không thay thế **query selection**. Hai loại coverage này phải theo dõi độc lập.

### 2.1. Vị trí của CodeQL so với Semgrep và ZAP

| Công cụ | Câu hỏi chính | Điều nó không tự bảo đảm |
| --- | --- | --- |
| **Semgrep** | Mẫu source/rule/taint nào có dấu hiệu nguy hiểm? | Hành vi runtime theo user và tenant thực |
| **CodeQL** | Truy vấn ngữ nghĩa/đường source→sink nào khớp mô hình? | Mọi custom framework/route đều đã được model và reachable |
| **OWASP ZAP** | Ứng dụng chạy trả gì cho request trong scope? | Nhìn được tất cả source paths và business policies |
| **API/authorization tests** | Người dùng A/B có được phép thao tác object/tenant theo contract? | Tự phát hiện mọi bug chưa được thiết kế test |

Một query pack đúng có thể tăng chất lượng SAST, nhưng **không thay thế DAST có xác thực**. Cũng không nên tự nâng một CodeQL result thành **confirmed exploit** chỉ vì có source→sink trace; cần kiểm model, guard và runtime context.

## 3. Thuật ngữ bắt buộc: query, suite, pack và library

| Khái niệm | Nội dung | Vai trò |
| --- | --- | --- |
| **Query** | Một file QL chứa logic tìm điểm đáng chú ý; thường kèm metadata | Đơn vị phát hiện/đánh giá |
| **Query suite** | Cấu hình chọn một tập query theo đường dẫn, pack hoặc đặc tính | Quyết định query nào được chạy |
| **Query pack** | Gói CodeQL phân phối queries, metadata và dependencies | Đơn vị cài đặt/phát hành/tái sử dụng |
| **Library pack** | Gói thư viện QL hỗ trợ các queries khác, không nhất thiết chứa queries runnable | Tái sử dụng mô hình dữ liệu/hàm |
| **Pack dependency** | Gói/thư viện mà query pack cần để phân tích | Ảnh hưởng compatibility và reproducibility |
| **Query metadata** | ID, name, description, kind, precision, severity, tags... | Hiển thị findings và phân loại |
| **CodeQL database** | Mô hình mã được trích xuất cho ngôn ngữ/build cụ thể | Đầu vào mà queries thực thi |
| **SARIF** | Định dạng báo cáo findings tĩnh | Tích hợp code scanning/CI, không tự chứng minh TP |

Một **query suite không đồng nhất với một pack**: suite chọn những queries nào chạy; pack đóng gói/phiên bản hóa queries và thư viện. Một pack có thể được đưa vào nhiều suites; một suite có thể chọn queries từ nhiều packs tùy cách cấu hình và phiên bản công cụ.

### 3.1. Sơ đồ trách nhiệm

~~~text
Company query pack (versioned)
    |-- qlpack metadata and dependencies
    |-- Custom SQL/authorization queries
    |-- Shared QL helper libraries
    |-- Tests and fixture expectations
    '-- Query suite(s) or documented selection policy

CI configuration
    |-- CodeQL CLI/extractor version
    |-- Database build/extraction command
    |-- Selected suite/pack versions
    '-- SARIF + diagnostics + triage gate
~~~

Đừng dùng “query pack đã cài” làm bằng chứng **mọi query trong pack đã chạy**. Cần kiểm **resolution/selection**: query nào được include, query nào bị exclude và những lỗi nào xảy ra khi thực thi.

## 4. Các bộ truy vấn sẵn có: chọn theo mục tiêu và mức nhiễu

Trong những chế độ **GitHub CodeQL code scanning** hỗ trợ, ba nhãn nhóm truy vấn thường gặp:

- **default**: tập truy vấn mặc định được chọn cho phân tích tiêu chuẩn; thiên về các truy vấn được tuyển chọn cho tín hiệu phù hợp.
- **security-extended**: mở rộng phạm vi kiểm tra bảo mật, có thể tăng độ bao phủ và cả số alert cần triage.
- **security-and-quality**: thêm các truy vấn liên quan chất lượng/độ đúng của code bên cạnh nhóm bảo mật theo cấu hình được hỗ trợ.

Tên và nội dung chi tiết của bộ truy vấn có thể khác theo **ngôn ngữ, phiên bản CodeQL và chế độ chạy**. Khi dùng **CLI trực tiếp**, đường dẫn suite/query pack và cú pháp chọn có thể không giống nhãn ngắn trong **GitHub Actions/code scanning**. **Không suy các bộ là những tập query bất biến**, và không tự giả định độ nghiêm trọng của mọi alert tăng theo tên suite.

### 4.1. Ma trận chọn ban đầu

| Nhu cầu | Điểm khởi đầu | Việc cần kiểm |
| --- | --- | --- |
| PR cần tín hiệu nhanh, ít nhiễu | Tập mặc định phù hợp | Query IDs, latency, precision |
| AppSec muốn đào sâu một module nhạy cảm | Bổ sung nhóm security-extended được hỗ trợ | New alerts, FP và query runtime |
| Review cả chất lượng mã và bảo mật | Nhóm security-and-quality khi phù hợp | Tách security gate khỏi quality warning |
| Framework/wrapper nội bộ ít được model | Custom queries và/hoặc model extensions | Tests, source/sink semantics, maintenance |
| Hệ thống cần báo cáo nghiêm ngặt theo policy | Suite/pack đã duyệt và ghim version | Audit, review, waiver, coverage |

Không bật cả ba nhóm theo cách **chồng lặp tùy tiện** rồi dùng số result như số lỗ hổng. Đầu tiên phải xem **sự bao hàm giữa các lựa chọn theo đúng bản CodeQL**, sau đó báo danh sách **query IDs cuối cùng thực thi**.

## 5. Bắt đầu từ rủi ro của dự án, không bắt đầu từ danh sách query dài nhất

Một bộ truy vấn hữu ích phải phù hợp **ngôn ngữ, framework, dependency, kiến trúc và ranh giới tin cậy** của dự án. Ví dụ đội phát triển **Java Spring REST API** có các bề mặt:

~~~text
Entry points:
  Request path/query/body, HTTP headers, message consumers
Trust boundaries:
  Unauthenticated / authenticated, role, tenant, partner API
Sensitive operations:
  SQL/NoSQL queries, file access, process invocation, redirects,
  template rendering, outbound HTTP, JWT/session verification
High-value assets:
  Identity records, reports, orders, administration functions
~~~

Nếu đội chỉ chọn một query về string comparison vì nó chạy nhanh nhưng bỏ hoàn toàn nhóm truy vấn input→SQL, kết quả “0 alerts” sẽ không trả lời được mục tiêu SQL injection. Ngược lại, chạy mọi query generic mà không quan tâm custom **AuthorizationService** cũng không chứng minh **BOLA** đã được kiểm. Cần một **query coverage plan** và **bài kiểm tra runtime bổ trợ**.

### 5.1. Sáu câu hỏi quyết định

1. **Ta muốn phát hiện lớp lỗi nào?** CWE/OWASP category, tài sản, threat model và dữ liệu nhạy cảm nào bị ảnh hưởng?
2. **Ngôn ngữ và framework nào?** Java/Kotlin, JavaScript/TypeScript, Python, C/C++... và version/plugin hỗ trợ tương ứng?
3. **Nguồn và sink có được mô hình hóa?** Custom controller wrappers, data transfer objects, ORM helpers, sanitizers, validators?
4. **Cần loại evidence nào?** Một điểm mã đáng review hay đường source→sink đầy đủ? Runtime evidence có bắt buộc không?
5. **Chi phí phát hiện?** Query runtime, số false positives, mức ổn định trên monorepo, chi phí triage?
6. **Quyết định ở đâu?** Feedback trong PR, build gate, nightly deep analysis hay review chuyên gia?

### 5.2. Từ yêu cầu sang kiểm thử query

| Mục tiêu bảo mật | Dạng truy vấn cần đánh giá | Điều kiện để kết quả hữu ích |
| --- | --- | --- |
| User input không được ghép thành SQL | Dataflow/taint từ input đến SQL execution | Model được controller/service/repository và parameterization |
| Không tắt kiểm tra TLS/hostname | Pattern/semantic check cho client configuration | Đúng HTTP library, test-only vs production code |
| Không dùng deserialization không tin cậy | Query theo API/sink và type-flow | Biết nguồn dữ liệu, class restrictions và reachability |
| Không mở redirect tùy ý | Source→redirect sink với allowlist model | Phân biệt route map với raw target |
| Không dùng crypto yếu | Query về thuật toán/mode/constant | Phân biệt legacy/test-only/production |
| Không lộ dữ liệu xuyên tenant | Query/code review về authorization guard | Bắt buộc thêm negative API test A/B vì semantics nghiệp vụ |

**Không phải mọi yêu cầu đều có sẵn query phù hợp.** Một thiếu sót cần được ghi thành **coverage gap**, không ép query khác gắn nhãn để “đủ danh mục”. Với lỗi authorization phức tạp, CodeQL có thể cung cấp manh mối, còn **API integration/DAST** mới kiểm hành vi thực trên fixture A/B.

### 5.3. Phân loại rule theo độ trưởng thành

| Nhóm | Tín hiệu | Gợi ý vị trí |
| --- | --- | --- |
| **High-signal core** | Đã kiểm trên code thật/lab, ít nhiễu, impact đáng kể | PR gate theo policy |
| **Extended security** | Phạm vi rộng hơn, có thể cần thêm triage | PR review hoặc build/nightly |
| **Experimental/custom** | Rule mới, chưa đủ data để đánh giá FP/FN | Observe-only, report riêng |
| **Quality/maintainability** | Không nhất thiết biểu thị security vulnerability | Quality workflow riêng |
| **Deprecated/disabled** | Có lý do thay thế/hết support | Loại theo quy trình và audit |

Một query có precision thấp không phải vô ích: nó có thể rất hữu ích ở **security review theo yêu cầu**, nhưng có thể chưa phù hợp để tự động chặn mọi PR.

## 6. Hiểu metadata của một CodeQL query

CodeQL queries dùng metadata để người đọc và nền tảng hiểu **query làm gì, cách hiển thị kết quả và độ chính xác dự kiến**. Các trường quan trọng:

| Metadata | Công dụng | Cảnh báo thường gặp |
| --- | --- | --- |
| **@name** | Tên mô tả alert/query | Không nên thay đổi tùy tiện làm mất liên tục hiển thị |
| **@description** | Giải thích thuộc tính cần kiểm | Tránh khẳng định đã khai thác nếu chỉ là dấu hiệu |
| **@id** | Định danh ổn định để theo dõi result | Trùng ID gây khó triage/correlation |
| **@kind** | Kiểu query, ví dụ problem hoặc path-problem | Định dạng output/select phải phù hợp |
| **@problem.severity** | Mức độ diagnostic cho problem | Không đồng nghĩa CVSS hay impact doanh nghiệp |
| **@precision** | Mức chính xác kỳ vọng của logic query | Không là xác suất TP cho alert cụ thể |
| **@tags** | Nhóm security/CWE/quality hoặc taxonomy | Tags không thay evidence |
| **@security-severity** | Metadata phục vụ đánh giá security severity khi áp dụng | Không được xem là mức impact runtime đã xác minh |

Không phải mọi trường đều bắt buộc đối với mọi kiểu query. Metadata được hỗ trợ có thể khác theo phiên bản và loại query; khi phát hành pack cần **validate metadata bằng CLI** tương ứng.

### 6.1. Ví dụ query kiểm kê callsite để học metadata

~~~ql
/**
 * @name Review calls to SQL execution methods
 * @description Inventory calls named executeQuery for authorized code review.
 * @kind problem
 * @problem.severity recommendation
 * @precision low
 * @id training/java/review-execute-query
 * @tags security
 */
import java

from MethodAccess call
where call.getMethod().getName() = "executeQuery"
select call, "Review SQL construction and parameter binding here."
~~~

Đây là **truy vấn thực hành mang tính kiểm kê**, không phải query phát hiện SQL injection có độ chính xác cao. Một ứng dụng dùng **PreparedStatement** an toàn vẫn có thể gọi executeQuery; việc khớp tên phương thức chỉ cho biết điểm nên review. API QL và metadata phải được đối chiếu với **CodeQL Java library version** đang dùng khi chạy thực tế.

### 6.2. Khi nào dùng path-problem?

Với bài phân tích taint, người triage thường cần:

~~~text
Source: SearchController.category
  -> Service.search(category)
  -> QueryHelper.appendSql(category)
  -> Statement.executeQuery(sql)
Sink: SQL execution
~~~

Truy vấn kiểu **path-problem** có thể báo đường đi với source, sink và các bước propagation theo mô hình. Nó **không tự chứng minh đường runtime reachable** hoặc mọi wrapper có semantics đúng. Tạo một query path-problem đòi hỏi cấu hình flow/path graph tương ứng, **không chỉ đổi @kind** trên query problem và giữ nguyên select.

### 6.3. ID và mức nghiêm trọng cần có chính sách

Ví dụ ID **training/java/review-execute-query** là **khóa quản trị**. Khi đổi logic nhỏ nhưng vẫn tìm cùng giả thuyết, có thể giữ ID và tăng version pack. Khi đổi hẳn từ “inventory calls” thành “confirmed SQLi” là **thay đổi semantics lớn**: phải review ID, metadata, migration của findings và cơ chế dedup để tránh gộp nhầm báo cáo cũ.

## 7. Query suite: quy tắc chọn, lọc và loại trừ

Một **query suite** thường mô tả **tập queries được chọn** bằng đường dẫn, pack/query selectors và bộ lọc theo metadata trong khả năng của phiên bản CodeQL. Mục tiêu là tạo **selection reproducible**, không phải tạo một thư mục rồi mặc định CLI sẽ chọn hết.

### 7.1. Ba mô hình sử dụng

- **Suite mặc định/built-in:** dùng nhóm truy vấn được cung cấp với CodeQL code scanning.
- **Suite dự án:** thêm/bỏ những query có lý do theo ngôn ngữ và rủi ro đã đánh giá.
- **Suite chuyên đề:** bộ truy vấn SQL/dataflow, TLS, crypto hoặc auth review để chạy khi PR thay đổi vùng nhạy cảm.

Ví dụ mô hình:

~~~yaml
# Mô hình lựa chọn, không phải cú pháp .qls đã xác minh cho mọi bản CLI.
selection_policy:
  name: java-security-pr
  baseline: reviewed-built-in-security-queries
  include_custom_pack:
    pack: team/java-security
    version: pinned-release
  require_query_ids:
    - training/java/review-execute-query
  exclude_with_review:
    - id: experimental-high-noise-query
      reason: pending calibration
      expires: defined-by-policy
~~~

Đây là **dữ liệu chính sách minh họa**, không phải file .qls thực thi. Khi tạo .qls thật phải dùng đúng **selector grammar** của CodeQL CLI đang triển khai và xác minh danh sách queries đã resolve.

### 7.2. Rủi ro khi lọc theo severity hoặc tags quá đơn giản

Một số query mang thẻ **security**, một số truy vấn thuộc nhiều phân loại và metadata có thể thay đổi giữa versions. Nếu CI chỉ lọc theo chuỗi "High" không đúng schema, nó có thể bỏ hẳn những query quan trọng. Đừng biến **metadata của query** thành điều kiện xem code có lỗ hổng mà không có review:

- Query selection dựa trên **rủi ro và capability**, không chỉ “chọn tất cả tags security”.
- Severity/precision giúp **tổ chức triage và gate**, không tự chứng minh TP.
- Khi thêm query pack mới, chạy **dry-run resolution/list selected queries** theo CLI được hỗ trợ.
- Nếu query bị exclude để giảm nhiễu, ghi **ID, nguyên nhân, người duyệt, ngày xem lại và ảnh hưởng coverage**.

## 8. Query pack: cấu trúc tối thiểu và trách nhiệm của mỗi file

Một query pack nội bộ giúp team phân phối bộ queries qua nhiều repository mà không sao chép từng file QL vào mọi dự án. Trong các workflow CodeQL hiện đại, tệp **qlpack.yml** khai báo tên gói, version và dependencies của pack; CodeQL CLI cung cấp các lệnh liên quan **cài đặt, kiểm tra, phân tích và phát hành**. Cần phân biệt **một directory chứa query files** với **pack đã có metadata/dependencies và phát hành có kiểm soát**.

### 8.1. Cấu trúc thư mục gợi ý

~~~text
java-security-pack/
  qlpack.yml
  codeql-pack.lock.yml          # khi được CLI của phiên bản dùng tạo ra
  queries/
    ReviewSqlExecution.ql
    ReviewRedirectTarget.ql
  lib/
    CompanySources.qll
    CompanySinks.qll
    CompanySanitizers.qll
  suites/
    pr-reviewed.qls
    extended-review.qls
  tests/
    review-sql-execution/
      Test.java
      ReviewSqlExecution.expected
  docs/
    CHANGELOG.md
    RULES.md
    REVIEW_POLICY.md
~~~

Đây là **bố cục tham khảo**, không phải một pack được tạo trên đĩa trong nhiệm vụ này. Tên/định dạng **test expectation, thư mục QL test và các file cấu hình** phải đối chiếu với conventions của CodeQL CLI và test framework được cài. Không yêu cầu mọi pack đều có chính xác mọi thư mục.

### 8.2. Ví dụ qlpack.yml đơn giản

~~~yaml
# qlpack.yml trong một pack học tập Java.
name: training/java-security
version: 0.1.0
dependencies:
  codeql/java-all: "*"
~~~

**Lưu ý phiên bản:** ký tự * ở đây chỉ tiện cho **khởi tạo mẫu học tập**, không phải lựa chọn tốt cho build tái lập. Trong dự án thật phải chọn **version range tương thích đã được review**, cài dependencies, ghi **lockfile được CLI hỗ trợ**, pin compiler/CodeQL CLI và kiểm thử lại khi nâng dependency. Không tự thay bằng một số phiên bản tùy đoán mà chưa kiểm compatibility.

Tên **training/java-security** là tên giả trong lab. Gói phát hành thực cần **namespace/scope được tổ chức sở hữu**, vì tên và nguồn registry liên quan trực tiếp tới an toàn supply chain.

### 8.3. Library pack khác query pack thế nào?

Ví dụ file **CompanySources.qll** định nghĩa cách nhận diện nguồn input từ một wrapper HTTP nội bộ. Nó **không tạo một alert chỉ vì được import**. Query sử dụng library đó và quyết định:

- Nguồn nào không đáng tin.
- Dữ liệu có thể được truyền qua các bước nào.
- Sink nào là hành vi nhạy cảm.
- Sanitizer/barrier nào làm loại một path.
- Kết quả cuối cùng được trình bày thế nào.

Khi cập nhật library model, **nhiều query phụ thuộc có thể thay đổi kết quả đồng thời**, dù bản thân file query không đổi. Do đó quản trị query pack cần theo dõi cả **QL library dependencies và model extensions**, không chỉ các file .ql.

### 8.4. Ai sở hữu pack?

| Vai trò | Trách nhiệm |
| --- | --- |
| **AppSec/query maintainer** | Logic QL, metadata, query tests, phân loại security |
| **Language/framework owner** | Xác minh Java/Spring/custom wrappers được model đúng |
| **CI/platform owner** | Runner, version pin, registry, artifact/SARIF và scan health |
| **Application owner** | Đánh giá relevance, affected assets, FP/TP và remediation |
| **Risk/release approver** | Quy tắc chặn, risk acceptance và ngoại lệ có thời hạn |

Không giao quyền **tắt query bắt buộc rồi tự approve** cho cùng một PR từ nguồn chưa tin cậy. Những thay đổi ảnh hưởng gate cần **review phân quyền**, lưu audit và liên kết với policy version.

## 9. Vòng đời tạo, thử, cài đặt và phát hành pack

~~~mermaid
flowchart LR
    A["Đề xuất rule / threat model"] --> B["Tạo query và metadata"]
    B --> C["QL compile + tests"]
    C --> D["Chạy bộ vulnerable/fixed samples"]
    D --> E["Review FP/FN và coverage"]
    E --> F["Approve version + dependency lock"]
    F --> G["Publish trusted registry"]
    G --> H["Consume pinned version trong CI"]
    H --> I["Monitor alerts, drift, rollback"]
    I --> A
~~~

### 9.1. Quy trình thao tác theo chiều tăng dần

1. Tạo **pack manifest** trong thư mục lab có quyền.
2. Thêm query đầu tiên có **ID, metadata và mục tiêu kiểm tra được**.
3. Cài **dependencies tương thích** bằng CodeQL CLI.
4. Kiểm tra **query compilation và test fixtures** theo framework của CLI.
5. Dùng **database đúng ngôn ngữ và đủ source** để chạy phân tích.
6. So kết quả với **vulnerable, fixed và benign cases** đã chuẩn bị.
7. Review **thay đổi tập query được chọn**, metadata và message.
8. Khóa/version dependencies và ghi changelog.
9. Phát hành qua **registry được phép**, dùng quyền ghi tối thiểu.
10. Cho các project tiêu thụ **phiên bản đã duyệt**, có cơ chế rollback.

### 9.2. Các lệnh CLI thường được dùng

~~~bash
# Chạy trong directory chứa qlpack.yml của lab.
codeql version
codeql pack install

# Kiểm tra/help theo phiên bản trước khi dùng quy trình chính thức.
codeql pack --help
codeql database analyze --help
codeql test run --help
~~~

Các lệnh là **ví dụ dành cho môi trường CodeQL CLI đã cài**, không được chạy tại repository hiện tại trong STEP 4. codeql pack install xử lý dependencies theo pack metadata/lockfile và cấu hình CLI đang có. Cần xác minh **quyền truy cập registry, policy network, phiên bản CLI và trạng thái lock** chứ không chỉ lấy exit code 0 rồi coi mọi query đã thực thi.

### 9.3. Không phát hành pack mới từ một PR chưa được duyệt

Quy trình phát hành nên chỉ cho **job tin cậy trên nhánh/tag được bảo vệ** có token publish, và kiểm:

- Build/test và result comparison đã PASS.
- Changelog, thay đổi ID/metadata và migration notes rõ.
- Namespace, source commit và package version không bị thay thế âm thầm.
- Registry quyền truy cập được giới hạn, không cho dependency substitution.
- Reviewer phê duyệt thay đổi **logic, sanitizer và scope**.
- Consumer có cách **pin version và rollback**.

Không sử dụng token có quyền publish ở job chạy trực tiếp code PR từ fork.

## 10. Chọn query theo ngôn ngữ và database được trích xuất

**CodeQL queries phải phù hợp với database language và model tương ứng.** Một pack Java không thể tự dùng như pack Python trên một Python database chỉ vì cả hai cùng xét SQL injection. Với repository nhiều ngôn ngữ, cần **chiến lược chọn queries riêng theo từng database/language**.

### 10.1. Ví dụ monorepo

~~~text
monorepo/
  gateway-ts/          TypeScript HTTP gateway
  orders-java/         Java Spring service
  reports-python/      Python worker
  shared-policy/       Configuration và security policy
~~~

Phân bổ:

| Thành phần | Database/query scope | Kiểm tra ngoài CodeQL |
| --- | --- | --- |
| Gateway TypeScript | JavaScript/TypeScript query packs phù hợp | Route mapping, auth middleware tests |
| Orders Java | Java/Kotlin pack và Java dataflow queries | Object-level authorization A/B |
| Reports Python | Python query pack và supported models | File/input validation tests |
| Shared policy | Config/policy checks theo định dạng phù hợp | Deployment policy validation |

Không đưa ra kết luận **“CodeQL đã quét full monorepo”** nếu mới tạo được database cho **orders-java**. Mỗi language cần record **source inventory, extraction status, selected queries và report**.

### 10.2. Đặc thù Java và framework nội bộ

Trong một service Java Spring, nguồn dữ liệu có thể đến từ:

- @RequestParam, @PathVariable, @RequestBody hoặc HTTP headers.
- GraphQL resolvers, message consumers hoặc RPC handlers.
- Custom wrappers như RequestContext.getUntrustedValue().

Sink có thể đi qua:

- JDBC/ORM/SQL builders, subprocess, file handling.
- HTTP redirects, template renderers, unsafe HTML contexts.
- Custom internal utility functions.

Nếu query mặc định không model custom wrapper, team có thể cần **custom dataflow models, library additions, model packs** hoặc những test tích hợp phù hợp. Không gọi mọi custom validator là sanitizer chỉ vì tên **validate**; phải hiểu **phép chuyển đổi nào thực sự làm đầu vào an toàn tại sink cụ thể**.

### 10.3. Extraction và query selection có hai mẫu số khác nhau

~~~text
Expected Java modules: 4
Extracted Java modules: 3
Expected high-priority query IDs: 18
Resolved/executed queries: 18

Conclusion:
  Query selection coverage may be 18/18.
  Source/module coverage is only 3/4.
  Overall required SAST completeness is NOT PASS.
~~~

Ngược lại, module coverage đủ 4/4 nhưng chỉ thực thi 10/18 queries bắt buộc cũng **không đạt**. Cần báo hai chiều tách biệt để không đánh đổi sự thiếu sót này bằng số cảnh báo bằng 0.

## 11. Quản lý dependency và phiên bản của query pack

Một query pack phụ thuộc thư viện CodeQL, mô hình ngôn ngữ và những helper packs nội bộ. Việc thay version có thể làm:

- Query không còn biên dịch do API của QL library đổi.
- Model source/sink/sanitizer đổi và số đường taint thay đổi.
- Một query được cập nhật metadata, precision, severity hoặc message.
- Truy vấn mới được thêm hoặc truy vấn cũ ngừng được chọn.
- Phân tích chậm hơn/nhanh hơn dù mã ứng dụng không đổi.

Vì thế “CodeQL CLI version đã pin” **chưa đủ** nếu dependency pack có thể cập nhật âm thầm, hoặc CI sử dụng tên alias trỏ về package khác giữa hai lần chạy.

### 11.1. Bốn phiên bản phải lưu

| Đối tượng | Ví dụ minh họa | Dùng để làm gì? |
| --- | --- | --- |
| CodeQL CLI/extractor | Phiên bản CLI được CI pin | Hành vi trích xuất và engine |
| Built-in query pack | Tên + version đã resolve | Tập query chính thức thực thi |
| Custom query pack | training/java-security phiên bản 0.1.0 | Rules nội bộ |
| Library/model dependencies | Resolved package versions/lockfile | Semantics source/sink/dataflow |

Ngoài ra ghi **source commit, database build config và query selection policy version**. Nếu một alert biến mất sau nâng query pack, chưa được đánh dấu **FIXED** khi mã hoặc deployment chưa được sửa.

### 11.2. Pin bằng lockfile và nguồn tin cậy

Một workflow tái lập nên:

1. Khai báo dependencies có **giới hạn phiên bản tương thích**, không tự chọn latest vô điều kiện.
2. Resolve và ghi lockfile do CodeQL CLI đang sử dụng tạo ra, nếu workflow hỗ trợ.
3. Lưu lockfile vào nguồn version control theo quy ước của tổ chức.
4. Pin CodeQL CLI/extractor và runtime cho từng job.
5. Dùng registry/namespace được phê duyệt; hạn chế quyền publish và dependency substitution.
6. Kiểm tra pack version thật sự được resolve trong log/artifact.
7. Chỉ cập nhật dependencies qua PR có query tests và review.

**Lockfile không bảo đảm mọi thứ bất biến** nếu runner, compiler, source, build flags hoặc code scanning policy thay đổi. Nó là một phần của **chuỗi provenance**, không thay toàn bộ kiểm soát CI.

### 11.3. Changelog không được chỉ ghi “nâng CodeQL”

~~~text
Pack: team/java-security
Old version: 1.3.1
New version: 1.4.0
Changed query IDs:
  + team/java/sql-custom-wrapper
  ~ team/java/unsafe-redirect-target
Model change:
  CompanyRequestContext.getInput now considered untrusted
Observed benchmark delta:
  New paths in Orders and Reports services
Compatibility:
  Validated with pinned CodeQL CLI and Java library
Gate policy:
  New query observe-only for one reviewed evaluation cycle
Rollback:
  Reinstall approved pack version 1.3.1
~~~

Đây là **mẫu changelog nội bộ**. Các số và ID không khẳng định một pack như vậy tồn tại. Nếu model nguồn được mở rộng, báo **nhiều findings mới do nâng detection capability**, không vội gọi tất cả chúng là code regression.

## 12. Thực hành CLI: phân tích đúng database với đúng query selection

Một cách học CodeQL là tách bốn bước: **tạo database → resolve queries/packs → analyze → xác minh report và coverage**. Không được gộp thành một lệnh rồi bỏ qua logs khi báo cáo rỗng.

### 12.1. Ví dụ Java Maven lab

~~~bash
# Ví dụ cho repository Java lab có thể build bằng Maven.
codeql version
codeql database create codeql-db --language=java --command="mvn -B -DskipTests package"

# Phân tích bằng một query/suite đã được phê duyệt.
# Thay <approved-query-spec> bằng đường dẫn suite hoặc pack spec tương thích.
codeql database analyze codeql-db <approved-query-spec> \
  --format=sarif-latest --output=codeql-results.sarif
~~~

Đây là **lệnh minh họa**, chưa chạy độc lập do thiếu repository lab và lựa chọn query thực tế. Các cờ, build modes và pack spec có thể khác theo CodeQL CLI/version; cần dùng **help/documentation của bản đang dùng** trước khi đưa vào CI. Một số ngôn ngữ có cách extraction khác Java, không mặc định mọi dự án phải chạy Maven.

### 12.2. Chọn query trong CLI và trong code scanning khác nhau ra sao?

- Với **CLI trực tiếp**, người vận hành có thể chỉ định query file, suite, directory hoặc pack spec theo khả năng CLI; cần xác minh **query resolution thực tế**.
- Với **GitHub CodeQL code scanning**, có thể chọn bộ mặc định, mở rộng hoặc custom query packs qua cơ chế configuration của workflow/code scanning.
- Không tự suy rằng một nhãn ngắn như **security-extended** là path .qls hợp lệ cho mọi CLI command.
- Dùng một **manifest query IDs của run** làm nguồn bằng chứng cuối, thay vì dựa trên tên pack/suite trong ticket.

Các lệnh kiểm tra cần biết cách sử dụng trước khi tự động hóa:

~~~bash
codeql resolve queries --help
codeql pack --help
codeql database analyze --help
codeql test run --help
~~~

**Không copy output một lệnh help thành query coverage.** Sau khi chọn suite/pack, thực hiện resolution theo đúng cú pháp hiện hành và lưu danh sách **IDs/paths đã được chọn**, xử lý lỗi no queries, missing dependencies hoặc query compilation.

### 12.3. Phân tích khi cần nhiều bộ queries

~~~text
PR fast scan:
  reviewed core security selection
  selected custom rules marked production-ready

Build/full scan:
  core + approved extended queries
  custom dataflow rules for internal framework

Nightly/security investigation:
  deeper/experimental rules where justified
  findings delivered to review instead of automatic blocking
~~~

Đây là **chiến lược phân bổ**, không phải bắt buộc mọi đội phải có ba bộ query. Nếu cùng query chạy lặp trong nhiều bước, kết quả cần **dedup theo source commit, query ID, path và asset** để không tạo ticket trùng.

### 12.4. Report SARIF phải gắn với provenance

~~~text
run_id: codeql-java-lab-008
source_commit: abc123-lab
database_language: java
extraction_status: complete-for-required-modules
codeql_cli_version: pinned-version
query_selection: approved-pr-suite-v2
resolved_query_ids: recorded-list
pack_versions: recorded
queries_failed_to_compile: 0
sarif_parse_status: PASS
scanner_exit_status: 0
~~~

Lưu report và diagnostics với **ACL phù hợp**: SARIF có thể chứa code snippets, dataflow path, file locations và thông tin hệ thống nội bộ. Không công khai artifacts chưa redact từ repository riêng.

## 13. Ví dụ cấu hình CodeQL code scanning

Trong GitHub CodeQL code scanning, cấu hình tùy biến có thể chọn một tập query mở rộng hoặc custom pack theo cơ chế được nền tảng hỗ trợ. Ví dụ sau chỉ nhằm **minh họa ý định**, không phải workflow GitHub Actions hoàn chỉnh:

~~~yaml
# CodeQL config example; kiểm tra schema và pack availability trước khi áp dụng.
name: "Reviewed CodeQL configuration"
queries:
  - uses: security-extended
packs:
  java:
    - training/java-security@0.1.0
~~~

Khi sử dụng thực tế cần kiểm:

- Pack **training/java-security@0.1.0** thật sự tồn tại trên registry và runner có quyền đọc.
- Tên ngôn ngữ **java** tương ứng với CodeQL analysis job được hỗ trợ.
- Bộ truy vấn mở rộng và custom queries có **đúng quan hệ kế thừa/selection** theo phiên bản.
- CodeQL Action/workflow được pin theo policy và có **permissions tối thiểu**.
- **Custom config không tự thiết lập build, database extraction hoặc quyền truy cập private registry**.
- Có cơ chế nhận diện **query selection failure** và không cho báo PASS khi cấu hình lỗi.

### 13.1. Khi nào chọn config theo repository, khi nào dùng pack tập trung?

| Cách tổ chức | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Config trong từng repository | Dễ điều chỉnh theo ứng dụng/ngôn ngữ | Drift, copy-paste và tắt query không được review |
| Pack trung tâm + config nhẹ ở repo | Rule logic tái sử dụng, version rõ | Cần quy trình publish/compatibility và quản lý registry |
| Bộ query dùng chung không có version pin | Triển khai nhanh ban đầu | Kết quả đổi âm thầm, khó rollback |
| Pack theo domain (auth/SQL/crypto) | Tối ưu selection theo asset/risk | Tăng số phụ thuộc, cần quản trị overlap |

Một mô hình cân bằng: **bộ core có owner ở cấp tổ chức**, repository khai báo **language và các gói bổ sung có phê duyệt**, còn CI ghi lại **resolved queries** sau khi chạy. Không để một file config nằm trong PR tự tắt policy bắt buộc mà không có trusted evaluator.

### 13.2. Không dùng config file làm bằng chứng scan đã chạy

Một repository có thể chứa file config có dòng **security-extended** nhưng workflow thực tế dùng config khác, run bị skip hoặc package không tải được. Cần xác minh **effective configuration**, engine logs và kết quả cuối. Một query pack version được khai báo nhưng không thể resolve phải là **DEPENDENCY_FAILURE**, không được diễn giải là “không có findings”.

## 14. Kiểm tra pack đã cài nhưng query chưa chắc đã chạy

Ví dụ một repository khai báo pack **team/java-security**, nhưng suite cuối cùng chỉ chọn các query mặc định và bỏ toàn bộ query nội bộ. Lệnh cài pack có thể hoàn tất, SARIF vẫn có 0 findings, song **yêu cầu kiểm tra custom SQL wrapper chưa được thực hiện**.

### 14.1. Cần ba danh sách

~~~text
Required queries (policy):       24 IDs
Resolved selected queries:       24 IDs
Successfully executed queries:   23 IDs
Failed/unsupported query:         1 ID

Result:
  Selection coverage = 24/24
  Execution coverage = 23/24
  Required query gate = PARTIAL, not PASS
~~~

Một query có thể resolve được nhưng **biên dịch/thực thi thất bại**. Phân biệt ít nhất:

- **NOT_SELECTED:** policy yêu cầu nhưng suite không đưa vào.
- **DEPENDENCY_FAIL:** thiếu pack hoặc version không tương thích.
- **COMPILE_FAIL:** lỗi QL/code library.
- **EXECUTION_FAIL:** lỗi runtime/resource/timeout.
- **EXECUTED_NO_RESULT:** chạy hợp lệ, không báo findings.
- **EXECUTED_WITH_RESULTS:** chạy hợp lệ, có observations cần triage.

Không gộp các trạng thái lỗi hoặc không chạy thành “zero vulnerabilities”. Chỉ **EXECUTED_NO_RESULT** mới là “không phát hiện trong phạm vi query đã chạy”; ngay cả vậy vẫn cần source/module coverage đầy đủ.

### 14.2. Không dựa vào số dòng SARIF để đếm queries

Một query có thể chạy và cho **0 results**, vì thế không nhất thiết hiện trong danh sách alerts theo cách một số parser diễn giải. Hãy giữ **query execution manifest, tool diagnostics và selection report**, không suy từ SARIF result count rằng bao nhiêu queries đã được thực thi.

### 14.3. Khi một query chạy nhiều lần

| Trường hợp | Điều cần ghi |
| --- | --- |
| Cùng query chạy ở PR và build | Commit/database/query version để dedup observations |
| Cùng ID xuất hiện từ hai packs | Kiểm xung đột namespace và source of truth |
| Query cũ bị thay thế, ID đổi | Migration mapping và trạng thái ticket |
| Query chỉ chạy trên Java DB, không chạy Python DB | Language applicability, không gọi là thiếu coverage nếu không áp dụng |
| Query disabled tạm thời | Owner, rationale, expiry và alternative checks |

Nếu policy bắt buộc một query cụ thể, việc đổi sang query tương đương cần **evidence tương đương và phê duyệt**, không chỉ cùng tên mô tả.

## 15. Kiểm thử query tùy chỉnh trước khi đưa vào quality gate

Một query pack nội bộ chưa có **unit tests/query tests** sẽ khó phát hiện hồi quy khi nâng CodeQL libraries. Quy trình kiểm nên có **tập mã lỗi có chủ đích và tập mã an toàn**, mỗi case xác định vì sao phải báo hoặc không báo.

### 15.1. Đối chứng có chủ đích

| Case | Mã mẫu | Kỳ vọng |
| --- | --- | --- |
| SQL-01 | HTTP input nối trực tiếp vào SQL syntax và thực thi | Query taint có thể báo path |
| SQL-02 | Dùng PreparedStatement bind giá trị | Không báo cùng SQL injection giả thuyết |
| SQL-03 | SQL literal hằng, không có input user | Không báo injection chỉ vì Statement.executeQuery |
| SQL-04 | Input đi qua wrapper nội bộ tới SQL | Phát hiện nếu wrapper đã được model |
| REDIR-01 | Untrusted URL vào redirect sink | Báo nếu policy yêu cầu route local-only |
| REDIR-02 | Input chỉ là key vào route map tĩnh | Không báo open redirect cùng giả thuyết |
| TLS-01 | Production client tắt certificate validation | Review/report theo rule |
| TLS-02 | CA/trust store hợp lệ với test certificate | Không báo tắt verification |
| AUTH-01 | BOLA do thiếu ownership guard | Có thể cần API negative test, không ép query tĩnh tự chứng minh |

**SQL-03** phân biệt một **callsite inventory query** với **taint-based security query**. Với query mục tiêu kiểm kê, việc báo SQL-03 có thể đúng theo contract của query; với query tự tuyên bố phát hiện SQL injection, đó có thể là **false positive**. Đánh giá phải căn cứ vào **query specification**, không áp một bộ ground truth bất biến cho mọi loại query.

### 15.2. Tại sao cần positive lẫn negative tests?

Một query chỉ có test mẫu unsafe sẽ dễ được điều chỉnh để phát hiện tất cả calls, nhưng cũng báo nhầm các calls hợp lệ. Một query chỉ có test “sạch” có thể được làm im lặng mà không phát hiện gì. Một bộ test tốt có:

- **Positive case** đơn giản để chứng minh rule còn hoạt động.
- **Cross-function positive case** để kiểm dataflow qua service/helper.
- **Negative safe coding case** để kiểm sanitizer/parameterization.
- **Benign look-alike case** có bề ngoài tương tự nhưng không vi phạm.
- **Framework-specific case** cho thư viện thực tế đang dùng.
- **Regression case** từ một false positive/false negative từng được triage.

### 15.3. Quản lý test expected output

CodeQL query testing thường so **kết quả thực với expected output** của test fixture theo cơ chế CLI. Các tệp như **.expected** nên được cập nhật có chủ đích sau khi reviewer xác nhận logic đúng, **không tự tạo lại rồi commit toàn bộ** chỉ để test xanh.

~~~bash
# Chạy trong workspace query pack/test fixtures đã được chuẩn bị.
codeql test run
~~~

Đây là mẫu lệnh khái quát; chọn đúng thư mục/test paths và các tùy chọn theo phiên bản CLI. Cần ghi **tổng test cases, passed/failed/skipped, query compilation errors và thời gian chạy**, không chỉ một exit code tổng hợp.

### 15.4. Kết luận test thất bại

| Triệu chứng | Có thể là | Hướng xử lý |
| --- | --- | --- |
| Query không compile | Thư viện API/QL syntax đổi | Sửa query/library tương thích |
| Positive không báo | Model source/sink thiếu hoặc filter quá hẹp | Kiểm flow, query selection và test DB |
| Negative bị báo | Sanitizer/barrier chưa model hoặc query quá rộng | Điều chỉnh model, review false positive |
| Query pass nhưng test fixture không build | Test harness thiếu dependency/nguồn | Sửa setup, không coi TP/TN |
| Test expected thay đổi sau nâng pack | Semantics dữ liệu/query đổi | Review từng delta trước khi accept |

## 16. Mô hình source, sink, barrier và custom framework

Điểm mạnh của phân tích dataflow là cho thấy **dữ liệu không tin cậy đi qua những bước nào để tới hành vi nhạy cảm**. Tuy nhiên, độ chính xác phụ thuộc **mô hình dữ liệu và ý nghĩa của các hàm**.

### 16.1. Ví dụ Java Spring có helper trung gian

~~~java
// VULNERABLE LAB EXAMPLE: chỉ dùng database synthetic, không triển khai thật.
@GetMapping("/lab/search")
List<Doc> search(@RequestParam String category) {
    return searchService.find(category);
}

List<Doc> find(String category) {
    return queryHelper.searchByCategory(category);
}

List<Doc> searchByCategory(String category) {
    String sql = "SELECT id FROM lab_docs WHERE category = '" + category + "'";
    return labJdbcClient.queryRaw(sql);
}
~~~

Source là dữ liệu **category từ request**; sink là **labJdbcClient.queryRaw** nếu phương thức ấy thực thi raw SQL đúng như hợp đồng giả định. Nếu model CodeQL chỉ nhận JDBC Statement.executeQuery mà **không có mô hình cho queryRaw**, path có thể bị bỏ. Đó là lý do cần xem **implementation helper, model QL và test fixture**.

### 16.2. Bản đã sửa

~~~java
// Ý tưởng sửa ở tầng repository; signatures là minh họa.
List<Doc> searchByCategory(String category) {
    return labJdbcClient.queryBound(
        "SELECT id FROM lab_docs WHERE category = ?",
        List.of(category)
    );
}
~~~

Điểm khác biệt là **bind category thành giá trị dữ liệu**, không ghép vào SQL syntax. Một helper có tên queryBound chỉ được coi an toàn khi **implementation thực sự dùng prepared binding**; không đánh dấu nó là sanitizer vì tên gọi. Với table/column identifier, parameterization kiểu value không phải luôn áp dụng; cần allowlist/mapping structural identifiers.

### 16.3. Sai lầm khi model sanitizer quá rộng

~~~text
Custom sanitizer model:
  Treat every call to sanitizeInput(x) as fully safe

Reality:
  sanitizeInput removes HTML tags
  but does not protect SQL syntax or shell commands

Result:
  SQL/command taint paths may disappear incorrectly.
~~~

**Sanitizer phụ thuộc ngữ cảnh sink.** HTML encoding không tự làm input an toàn cho SQL, path traversal hoặc shell. Một library model thay đổi có thể làm biến mất hàng chục alerts mà **không sửa một dòng code ứng dụng nào**. Đây là **query/model regression** cần kiểm, không phải thành tựu remediation.

### 16.4. Đối chứng negative cho từng barrier

| Bản code | Thực tế bảo vệ | Kỳ vọng của SQL taint query |
| --- | --- | --- |
| Chỉ xóa dấu nháy đơn bằng replace | Không phải biện pháp SQL tổng quát đáng tin | Không tự coi fully sanitized |
| PreparedStatement bind đúng value | Bảo vệ SQL value context | Loại cùng luồng SQL injection nếu mô hình chính xác |
| Kiểm chiều dài input | Chỉ giới hạn kích thước, không chặn cú pháp SQL | Không coi barrier SQLi đầy đủ |
| Input chọn route ID từ map server-side | Bảo vệ open redirect theo policy | Có thể loại unsafe redirect path |
| Đặt tên hàm safeSql | Không có bảo đảm nếu thực thi raw | Không tin tên hàm |

## 17. Model pack và query pack: liên hệ nhưng không phải một

**Model packs/data extensions** là cách một số workflow CodeQL bổ sung thông tin về **framework/library bên ngoài hoặc custom API** mà không cần viết lại toàn bộ query. Cơ chế, schema và khả năng hỗ trợ tùy CodeQL/language/version. Hãy phân biệt:

- **Query pack:** chứa logic truy vấn và metadata dẫn tới kết quả.
- **Library pack:** cung cấp QL predicates/classes để queries sử dụng.
- **Model pack/extension:** bổ sung hoặc thay đổi mô hình như source/sink/summary theo khả năng framework, có thể ảnh hưởng các query đang dùng.

Ví dụ một model bổ sung **CompanyRequestContext.getUntrustedValue** làm source, hoặc **CompanyJdbcClient.queryRaw** làm sink, có thể làm query SQL hiện có thấy thêm đường taint. **Độ bao phủ tăng không đồng nghĩa chính mã đã thay đổi.**

### 17.1. Checklist quản lý model

1. Định nghĩa **API signature, version và semantics** rõ; không model mọi method có tên “get” là untrusted.
2. Tạo **vulnerable/fixed tests** cho model có hiệu lực và không gây FP.
3. Đảm bảo model chỉ áp dụng cho **ngôn ngữ/library/framework** tương thích.
4. Ghi **model pack version và dependency versions** trong scan report.
5. Review các **alerts mới và alerts biến mất** khi model thay đổi.
6. Cho phép rollback về model đã duyệt nếu có lỗi.
7. Không cấp quyền edit model/policy từ PR không tin cậy tới trusted build.

Một model pack không tự xác nhận **runtime object authorization, tenant isolation hoặc session behavior**; các thuộc tính đó vẫn cần integration/DAST test với đúng actor-object fixture.

## 18. Đọc CodeQL result đúng cách: query match chưa chắc là lỗ hổng đã xác minh

Một result thường mang **query ID, file/line, message, level/precision metadata**; với query dataflow có thể có thêm **code flows**. Quy trình triage nên đặt câu hỏi:

1. Query đã chạy trên **đúng source commit và module** chưa?
2. Query thực chất **kiểm kê callsite hay phát hiện một luồng nguy hiểm**?
3. Nếu là taint, **source có thật là untrusted** và sink có thật là dangerous?
4. Có **guard, validation, barrier, parameterization** nào được mô hình hóa sai hoặc không?
5. Đường này **reachable trong build/deployment** nào?
6. Tài sản, role, tenant và exposure có làm thay đổi mức ưu tiên không?
7. Có DAST/integration test **được phép** để kiểm chứng hành vi không?
8. Đây là **finding mới** hay cùng một root cause/path đã báo ở lần scan trước?

### 18.1. Ví dụ triage SQL taint result

~~~text
Tool: CodeQL
Query ID: example/java/sql-dataflow
Kind: path-problem
Source: SearchController.category
Sink: CompanyJdbcClient.queryRaw
Intermediate: SearchService.find → QueryHelper.build
Code location: QueryHelper.java
Commit: abc123-lab
Scanner status: PASS
Query/model versions: recorded
Verification: NEEDS_VERIFICATION
~~~

Người review phải đọc **CompanyJdbcClient.queryRaw**: phương thức có trực tiếp thực thi SQL literal hay thực sự parameterize? Một wrapper mang tên queryRaw có thể hoạt động khác giữa versions; tên hàm/đường flow tự nó **chưa đủ**.

Nếu code thật sự ghép input vào syntax và SQL execution, có cơ sở phân loại vulnerability theo **source evidence**. Nhưng để xác định exploitability, affected assets hoặc regression, có thể cần thử trên **DB synthetic và ứng dụng lab/staging được cấp quyền**, không dùng dữ liệu người dùng thật.

### 18.2. Bốn trạng thái thường bị nhầm

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| **TP / confirmed** | Bằng chứng chứng minh giả thuyết vi phạm | Sửa/giảm thiểu, regression và owner |
| **FP / disproved** | Bằng chứng bác bỏ giả thuyết trong ngữ cảnh | Lưu rationale, tune query/model nếu cần |
| **Needs verification** | Có tín hiệu nhưng chưa đủ bằng chứng | Giao reviewer và thời hạn |
| **Scan/setup failure** | Chưa thể đánh giá vì CLI/build/query hỏng | Khắc phục công cụ, không biến thành FP |

“Không tái hiện” có thể do **staging đang chạy bản khác**, route chưa vào được, account không đúng quyền hoặc lỗi đã sửa. Nó không tự là FP. Một finding có thể là **duplicate** nhưng vẫn phải giữ **affected paths/assets** để nghiệm thu bản sửa.

### 18.3. False positive do source/sink hoặc barrier models

| Nguyên nhân | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| Source model quá rộng | Input hằng nội bộ bị đánh dấu untrusted | Review source signature và fixtures |
| Sink model quá rộng | Helper chỉ log/query parameter nhưng bị coi exec | Review implementation và sink semantics |
| Sanitizer model quá hẹp | Parameter binding vẫn bị taint tới SQL syntax | Thêm đúng barrier ở value context |
| Sanitizer model quá rộng | HTML escape làm mất SQL finding | Thu hẹp barrier theo sink context |
| Test-only code trong pack artifact? | Result ở fixture không deploy | Xác minh build source set, không chỉ tên file |
| Framework wrapper chưa model | Source→sink bị đứt | Cập nhật model và regression tests |

Không sửa tất cả FP bằng một **global exclude** trên query ID. Tùy nguyên nhân, có thể chỉnh predicate/model, metadata, per-location suppression hoặc ruleset selection. Phải có **diff coverage** trước/sau sửa.

## 19. Độ nghiêm trọng, precision và chính sách chặn CI

CodeQL có thể hiển thị **severity** hoặc **precision** theo metadata query. Chúng hữu ích để ưu tiên review nhưng **không thay thế xác minh lỗ hổng và tác động trên tài sản**.

### 19.1. Ba chiều không nên gộp

~~~text
Finding A:
  query_severity: warning
  query_precision: high
  verification: NEEDS_VERIFICATION
  asset: internal admin endpoint

Finding B:
  query_severity: recommendation
  query_precision: low
  verification: CONFIRMED in lab
  asset: sensitive data export
~~~

Không mặc định **A nghiêm trọng hơn B** chỉ vì metadata. Ứng dụng còn cần đánh giá **privileges required, exposure, blast radius, tenant boundary, confidentiality/integrity/availability** và chính sách doanh nghiệp.

### 19.2. Chính sách merge/release minh họa

| Tín hiệu | Hành động gợi ý |
| --- | --- |
| New confirmed issue vượt ngưỡng policy | **Block** theo asset/risk |
| New high-impact alert chưa xác minh | **Needs triage**, hold nếu policy yêu cầu |
| Query chưa đủ precision cho auto-gate | Report/observe-only và đo FP |
| Query pack không resolve | **SCAN_FAILURE**, không cho PASS |
| Database thiếu module critical | **PARTIAL_COVERAGE**, không cho full SAST PASS |
| Finding FP đã có evidence/reviewer | Suppress hẹp, ghi lý do và ngày xem lại |
| Accepted risk có owner phê duyệt còn hạn | Giữ là risk accepted, không đổi thành fixed/FP |
| Fix merged nhưng build/deployment chưa được kiểm | **FIX_PENDING_VERIFY** |

Một gate tốt gồm **scan-health gate riêng** và **findings gate**. Lệnh CodeQL exit 0 cùng kết quả 0 findings vẫn không đủ nếu pack chưa được chọn hoặc source extraction không đầy đủ.

### 19.3. Có nên chặn mọi alert từ security-extended?

Không nên áp một quy tắc tự động cho mọi tổ chức. Nếu bộ mở rộng tạo thêm findings **có độ chính xác khác nhau**, cần:

1. Chạy trên **lab cases và lịch sử code** để đo tín hiệu.
2. Triaged alerts theo từng query ID.
3. Xác định nhóm rule **high-signal** để chặn.
4. Giữ phần còn lại ở **observe/review** với owner và SLA.
5. Theo dõi **FP rate, time to triage và coverage** sau mỗi pack upgrade.

Đây không phải cách “giấu alerts”; report phải giữ đầy đủ findings và trạng thái, còn **merge gate threshold** được cấu hình khác nhau theo risk policy.

## 20. Quản lý thay đổi query pack như thay đổi code bảo mật

Một bản cập nhật query pack có thể **giảm hoặc tăng năng lực phát hiện của toàn bộ CI**, tương tự thay đổi chính sách firewall hoặc authorization test. Nó cần quy trình change management thay vì xem là chỉnh cấu hình nhỏ.

### 20.1. Các loại thay đổi và mức tác động

| Thay đổi | Ví dụ | Kiểm tra bắt buộc |
| --- | --- | --- |
| **Add query** | Thêm SQL helper dataflow | TP/FP và performance trên fixture |
| **Remove query** | Bỏ redirect rule | Coverage gap và approval |
| **Change query logic** | Thu hẹp source predicate | Diff findings và regression tests |
| **Change sanitizer model** | Thêm CompanySanitizers.qll | Negative + positive model tests |
| **Change metadata/ID** | Đổi @id | Ticket migration, dedup, audit |
| **Upgrade library** | Đổi codeql/java-all version | Compile/test, query result deltas |
| **Change suite** | Bỏ một nhóm security-extended | Required query set validation |
| **Change runner/CLI** | Nâng CodeQL version | Extraction, runtime, schema và compatibility |

### 20.2. Quy trình phê duyệt

~~~mermaid
flowchart TD
    A["Change request for pack"] --> B["Review policy and affected query IDs"]
    B --> C["Compile and run query tests"]
    C --> D["Analyze vulnerable/fixed benchmark"]
    D --> E["Diff old vs new findings on sample projects"]
    E --> F{"Signals and coverage acceptable?"}
    F -->|Không| G["Revise model or keep experimental"]
    F -->|Có| H["AppSec + language owner approval"]
    H --> I["Release immutable pack version"]
    I --> J["Canary consumers / observe delta"]
    J --> K["Rollout + monitor + rollback readiness"]
~~~

**Canary** giúp phát hiện regressions mà query tests nhỏ không thấy trên code thật. Không dùng code chưa tin từ PR có quyền **publish pack**, và không auto-approve thay đổi pack chỉ vì toàn bộ alerts biến mất.

### 20.3. Changelog cần có dữ liệu gì?

~~~text
Query pack: team/java-security
Release: 1.5.0
Owners: AppSec + Java platform team
Added: team/java/query-unsafe-sql-wrapper
Changed: team/java/redirect-review (new allowlist recognition)
Removed: none
Dependency changes: codeql/java-all within reviewed compatibility range
Test summary: positives, negatives, fixture matrix
Analysis delta: new and disappearing findings by query ID
Supported CodeQL versions: documented by test evidence
Decision: approved, two-week canary before mandatory gate
Rollback package: previous approved version retained
~~~

Changelog này là **ví dụ**, không phải thông tin về package đang tồn tại.

### 20.4. Khi nào tăng version?

Một quy ước quản trị có thể dùng **SemVer** nội bộ:

- **Patch** cho sửa lỗi/metadata nhỏ nếu contract tương thích.
- **Minor** cho thêm query hoặc mở rộng models có thay đổi coverage dự kiến.
- **Major** khi đổi ID/semantics hoặc hợp đồng kết quả phá vỡ tương thích.

Đây là **quy ước của tổ chức**, không khẳng định mọi bản phát hành CodeQL pack đều có ngữ nghĩa SemVer giống nhau. Dù tăng patch hay minor, **bất cứ thay đổi nào làm biến mất một finding quan trọng** đều cần review.

## 21. Tích hợp query pack vào CI/CD mà không làm mất kiểm soát

Việc chọn CodeQL suite/pack phải gắn với **điểm thực thi trong CI/CD**, không chỉ thuộc tính mã. Một quy trình tham khảo:

| Giai đoạn | Query selection | Tại sao? |
| --- | --- | --- |
| Pre-commit | Thường dùng Semgrep/linters nhanh; CodeQL local tùy chọn | Tránh ép full extraction trên máy developer |
| Pull request | Core queries và high-signal custom pack | Phản hồi sớm, chặn regression theo policy |
| Build/release candidate | Full CodeQL analysis + mở rộng được duyệt | Có điều kiện extraction/build và artifact provenance |
| Nightly/scheduled | Deep/experimental queries, canary versions | Đo FP/FN/coverage với quota thích hợp |
| Sau deploy staging | ZAP và API security tests trên build đã xác định | Kiểm runtime/authorization; không thay CodeQL |

CodeQL có thể chạy trong **PR** nếu CI đã có khả năng database extraction phù hợp; không có quy tắc buộc mọi CodeQL job đợi đến sau merge. Một số pipeline chạy CodeQL nhanh hơn nhờ cache/runners; nhưng cần **đúng source và query versions**, không tái sử dụng report của commit cũ.

### 21.1. Một pipeline có hai gate

~~~mermaid
flowchart TD
    A["PR commit"] --> B["Build/extract required languages"]
    A --> C["Load approved query policy"]
    B --> D["CodeQL database"]
    C --> E["Resolve packs and selected queries"]
    D --> F["Analyze + SARIF + diagnostics"]
    E --> F
    F --> G{"Scan health and required coverage?"}
    G -->|Không| X["SCAN_FAILURE / PARTIAL_COVERAGE"]
    G -->|Có| H["Triage findings and apply risk policy"]
    H --> I{"Unaccepted blocker?"}
    I -->|Có| Y["SECURITY_FAIL / NEEDS_TRIAGE"]
    I -->|Không| J["PASS within documented scope"]
~~~

**Scan-health gate** phải độc lập với **finding gate**. Nếu CodeQL query pack bị lỗi dependency hoặc số query thực thi thấp hơn yêu cầu, không được tính “0 High alerts” thành PASS.

### 21.2. YAML mô tả gate trung lập

~~~yaml
# PSEUDOCODE quản trị: không phải GitHub Actions/GitLab CI thực thi.
codeql_policy:
  input:
    source_commit: exact_ci_revision
    required_languages: [java]
    required_modules: [orders-api, shared-auth, admin-api]
  queries:
    built_in_selection: approved-security-baseline
    custom_pack: team/java-security
    custom_pack_version: approved-pinned-release
    required_query_manifest: reviewed-list
    disallow_unreviewed_exclusions: true
  evidence:
    require_successful_extraction: true
    require_query_resolution: true
    require_successful_execution: true
    require_parseable_sarif: true
    record_cli_and_dependency_versions: true
  decision:
    reject_missing_required_queries: true
    reject_missing_required_modules: true
    evaluate_confirmed_findings: true
    hold_high_impact_alerts_per_policy: true
    require_owned_risk_exceptions: true
~~~

Các giá trị **approved-security-baseline** và **reviewed-list** cần được tổ chức cung cấp. Không dùng config mẫu này như file CodeQL hợp lệ mà không chuyển sang CLI/CI schema tương ứng.

### 21.3. Một số trường hợp phải fail closed

| Hiện tượng | Phản ứng |
| --- | --- |
| CodeQL CLI lỗi lúc tạo database | SCAN_FAILURE |
| Build thành công nhưng source extraction thiếu module nhạy cảm | PARTIAL_COVERAGE |
| Pack version không tải được | DEPENDENCY_FAIL |
| Query compilation hỏng | QUERY_COMPILE_FAIL |
| Suite resolve thành tập rỗng ngoài dự kiến | QUERY_SELECTION_FAIL |
| SARIF hỏng/không parse được | INVALID_REPORT |
| Report dùng commit khác PR | PROVENANCE_MISMATCH |
| Query kết thúc thành công nhưng có confirmed High | SECURITY_FAIL theo policy |

**Không dùng continue-on-error để hợp thức hóa kết quả:** một job có thể tiếp tục để upload diagnostics, nhưng **aggregate gate phải nhận biết failure** và không ghi clean status. Nếu bản CodeQL upgrade gây query errors, nên giữ bản đã duyệt cho gate bắt buộc và xử lý upgrade qua canary, không tắt gate âm thầm.

### 21.4. Gắn query versions với remediation workflow

Một ticket nên lưu:

~~~text
Issue ID: SEC-LAB-204
Affected source commit: abc123-lab
CodeQL query ID: team/java/sql-wrapper
Query pack: team/java-security@1.4.0
QL library dependency: resolved version
Finding status: CONFIRMED
Affected paths: Orders and Reports
Fix commit: def456-lab
Build image: digest recorded
Verification: CodeQL regression + integration API tests
~~~

Nếu query pack được thay lên 1.5.0 và finding không còn hiện, không tự đóng issue trước khi kiểm **code fix đã deploy và những paths quan trọng còn được query mới đánh giá**.

## 22. An toàn chuỗi cung ứng của query pack

Query pack là **đầu vào thực thi trong build security**: tuy không giống mã ứng dụng production, nó ảnh hưởng trực tiếp tới **cảnh báo nào được phát hiện, thông tin nào được đọc và cổng chất lượng có PASS hay không**. Nguồn pack không đáng tin có thể làm vô hiệu hóa phép kiểm hoặc tạo dữ liệu báo cáo sai.

### 22.1. Các rủi ro cần nhận diện

- **Dependency confusion:** CI lấy package cùng tên từ registry ngoài thay vì nguồn được quản lý.
- **Version drift:** tag/alias không cố định khiến hôm nay và hôm sau chạy query khác nhau.
- **Unreviewed rule removal:** PR bỏ query bắt buộc để tránh cảnh báo.
- **Overbroad sanitizer model:** pack mới coi dữ liệu nguy hiểm đã được “làm sạch” và che source→sink.
- **Publish token exposure:** runner không tin cậy có quyền ghi package mới.
- **Report leak:** SARIF chứa snippets, đường dẫn nội bộ hoặc bí mật vô tình được lưu.
- **Workflow injection:** một config nằm trong PR tự thay đổi trusted policies.

### 22.2. Kiểm soát được khuyến nghị

1. Dùng **namespace/registry đáng tin**, kiểm quyền sở hữu package và provenance.
2. **Pin version và dependencies**, không tự lấy latest cho required gate.
3. Chỉ **trusted release job** được publish pack mới, có owner approvals.
4. Tách **job scan read-only** khỏi job có quyền publish/merge/deploy.
5. Review thay đổi model/ruleset/suite như **security policy change**.
6. Lưu **scan/run/build manifest** để phát hiện pack được thay đổi âm thầm.
7. Dùng **least-privilege CI tokens**, không cấp production secrets cho PR từ fork.
8. Giới hạn **SARIF/artifact ACL, redaction và retention** theo chính sách.
9. Duy trì **rollback package version** và test lại khi phục hồi.
10. Ghi nhận **external query pack vulnerabilities/maintenance status** nếu phụ thuộc bên ngoài.

Một package có nhiều downloads hoặc tên tương tự pack chính thức không tự đáng tin. Tổ chức cần **source, owner, version và review trail** rõ ràng.

## 23. Case study: pack Java bỏ lỡ SQL helper vì thiếu model

### 23.1. Bối cảnh

Giả sử một hệ thống Java Spring trong lab có:

~~~text
orders-api/
  OrdersController
  SearchService
  CompanyRequestContext
  CompanyJdbcClient

reports-api/
  ReportsController
  SearchService
  CompanyJdbcClient

CodeQL:
  Required Java modules: orders-api, reports-api, shared-lib
  Built-in security selection: approved
  Custom pack: team/java-security@1.4.0
~~~

Trong source lab, input đi từ **CompanyRequestContext.getUntrustedValue** qua **SearchService** tới **CompanyJdbcClient.queryRaw**. Đây là **mô hình giả định** cho việc học, không phải repository thật hoặc một hệ thống được phép quét ngoài lab.

### 23.2. Thử lần đầu

~~~text
CodeQL CLI: PASS
Java database extraction: 3/3 required modules
Required query IDs resolved: 18/18
Required query executions: 18/18
Alerts for custom SQL path: 0

Ground-truth fixture:
  HTTP request category flows into SQL syntax through queryRaw
  Query in pack has no source/sink model for custom wrappers
~~~

**Không có alert** ở đây là một dấu hiệu cần điều tra **query/model blind spot**. Nếu ground truth đã được reviewer xác minh và query có mục tiêu phát hiện path này, có thể ghi **candidate false negative** của khả năng phát hiện, không phải thiếu module/extraction. Tuy vậy cần đảm bảo query đã thực thi trên đúng build với đúng nguồn.

### 23.3. Cải tiến model và test

1. Đọc implementation của **getUntrustedValue** và **queryRaw**, không chỉ tên hàm.
2. Xác định source, sink và propagation đúng ngữ cảnh.
3. Viết thêm **positive fixture** cho Orders và Reports, và **negative fixture** dùng parameter binding.
4. Thêm model/library extension hoặc custom QL logic phù hợp phiên bản.
5. Chạy **query tests** để chắc chắn không tạo false positives trên safe variants.
6. Trên CI lab, dùng same commit/database, thay **pack version** theo kế hoạch.
7. So sánh **new paths và disappeared paths**, chạy review và quyết định deploy pack.
8. Phát hành version mới, canary ở hai service, đo false positive và query runtime.

### 23.4. Ví dụ kết quả sau cải tiến

~~~text
Pack version: team/java-security@1.5.0
OrdersController -> SearchService -> queryRaw: REPORTED
ReportsController -> SearchService -> queryRaw: REPORTED
SafeSearchRepository -> queryBound: NOT_REPORTED
Module extraction: still 3/3
Query execution: 18/18
Verification: reviewer confirms SQL syntax concatenation in lab
~~~

Đây là **kết quả giả định để minh họa**, không phải benchmark thật của CodeQL. Hai paths có thể quy về **một root cause ở shared helper**, nhưng cần giữ **hai affected services và regression tests riêng**. Nếu sửa Orders mà Reports tiếp tục dùng helper cũ, không được đánh dấu toàn bộ issue đã được sửa.

### 23.5. Nếu nhiều alerts mới xuất hiện sau nâng pack

Không kết luận “code vừa phát sinh hàng chục lỗ hổng” nếu chỉ query model thay đổi. Cần:

- Ghi **delta query/pack version**.
- So source/build commits.
- Tách **newly detected existing risks** với **newly introduced code risks**.
- Triage theo **asset, exposure, severity, confidence và verification**.
- Không tự suppress toàn bộ để báo dashboard ổn định.

## 24. Đo chất lượng query pack theo thời gian

Một pack tốt không nhất thiết có nhiều query nhất. Nó cần phát hiện có ích, có thể giải thích, ổn định và phù hợp với ngân sách triage.

### 24.1. Các chỉ số định lượng

| Chỉ số | Mẫu số hoặc điều kiện | Lưu ý |
| --- | --- | --- |
| **Query selection coverage** | Required query IDs so với resolved IDs | Phải tính theo policy phiên bản hiện tại |
| **Execution coverage** | Required selected IDs thực thi thành công | Query lỗi không tính “no findings” |
| **Source coverage** | Modules/files extracted so với expected | Khác query coverage |
| **True positives / false positives** | Findings/cases đã triage | Chỉ tính trên tập có ground truth |
| **Recall trên benchmark** | Seeded vulnerable cases eligible | Không suy recall của cả sản phẩm |
| **Time to triage** | Từ alert đến disposition | Có thể giảm nhờ message/codeflow tốt |
| **Query runtime** | Scan wall-clock và per-query logs khi có | Ghi cold/warm cache và runner |
| **Regression stability** | Pack updates gây mismatch/invalid results | Cần cả positive và negative tests |
| **New issue coverage** | Rủi ro mới có query/test tương ứng | Không có một con số duy nhất đủ |

### 24.2. Precision/recall minh họa

Với một benchmark **20 cases đã được review**, trong đó 12 có lỗi, 8 bản an toàn, một custom pack báo:

~~~text
TP = 9    FN = 3
FP = 2    TN = 6
Precision = 9/(9+2) = 81.8%
Recall = 9/(9+3) = 75%
~~~

Đây chỉ là **số liệu ví dụ**. Nếu 4 cases không nằm trong database hoặc các query không chạy, chúng thuộc **NOT_TESTED/PARTIAL_COVERAGE**, không được mặc định là TN hoặc FN. Trước khi tính, cần xác định **đơn vị root cause hay source→sink path** và xử lý duplicate.

### 24.3. Tránh KPI gây tác dụng ngược

- Giảm số alerts bằng cách **tắt queries** không nghĩa chất lượng tốt hơn.
- Tăng số queries mà không có **coverage evidence** không nghĩa bảo mật mạnh hơn.
- Giảm runtime bằng cách **skip source modules** có thể tạo scan sạch giả.
- Số **TP trên alerts đã triage** không tự là recall nếu không có ground truth về lỗi bị bỏ sót.
- Giữ một query có FP cao có thể hợp lý ở **manual review**, nhưng chưa hợp lý để chặn mọi PR.

Theo dõi cùng lúc **coverage, precision, triage cost, time và issues chưa được xác minh**, sau đó điều chỉnh suite/pack dựa trên mục tiêu cụ thể của đội.

## 25. Runbook xử lý lỗi query pack và scan

### 25.1. Các lỗi thường gặp

| Triệu chứng | Hướng chẩn đoán | Không được kết luận |
| --- | --- | --- |
| Pack không tải về được | Registry, scope, token, package name/version, network policy | “CodeQL không có findings” |
| Dependency version conflict | qlpack.yml, lockfile, CLI/package compatibility | Tự đổi wildcard rồi pass |
| Query compilation lỗi | QL syntax, library API, language/model version | Bỏ query khỏi suite âm thầm |
| Suite resolve 0 queries | Suite selector, pack path, ngôn ngữ, config được áp | 0 alerts nghĩa an toàn |
| CodeQL database thiếu source | Build/extraction command, monorepo module set | Mọi query đều đã kiểm mã |
| Query execution timeout | Runtime, resource budget, query complexity | Phần còn lại sạch |
| SARIF schema hoặc upload lỗi | Report validity, artifact permissions, upload process | “CI green” là phân tích đầy đủ |
| Số alerts tăng sau upgrade | Query/model delta, code commit, selection changes | Tất cả là code regression |
| Số alerts giảm sau upgrade | Query drop, barrier model, scope, suppressions | Tất cả đã fixed |
| Findings duplicated | Same query/path across jobs/packs | Một issue đã thành nhiều lỗ hổng |

### 25.2. Runbook 10 bước

1. **Đóng băng dữ liệu:** lưu scan ID, source commit, CLI version, pack version, dependency lock, selected query manifest.
2. **Kiểm build/extraction:** database có đúng language và modules bắt buộc không?
3. **Kiểm pack resolution:** các tên gói/suites/query IDs có resolve được không?
4. **Kiểm query execution:** query nào compile/execute lỗi, query nào hoàn tất không result?
5. **Kiểm report:** SARIF/JSON có parse hợp lệ và gắn đúng revision không?
6. **Phân loại sự cố:** missing query, library incompatibility, source gap hay finding regression?
7. **Dùng benchmark đối chứng:** vulnerable/fixed fixtures có còn cho kết quả kỳ vọng không?
8. **Tái hiện có kiểm soát:** trên cùng source và tool versions, thay một biến mỗi lần.
9. **Sửa hoặc rollback:** có reviewer và changelog; không tắt security gate âm thầm.
10. **Cập nhật report:** lỗi công cụ, coverage và findings được lưu riêng, có owner/due date.

### 25.3. Khi query quá tốn tài nguyên

Một query custom chạy rất lâu có thể do **predicate quá rộng, joins/cross-products, recursion hoặc dataflow modeling kém hiệu quả**. Có thể:

- Thu hẹp target theo **ngôn ngữ/module/entry point** nếu policy cho phép.
- Tối ưu predicate/QL library bằng cách review query evaluation diagnostics.
- Dùng **test database nhỏ và các case đối chứng** để kiểm logic trước.
- Xem query có thể chia thành **high-signal PR** và **deep nightly** không.
- Đặt timeout, nhưng **timeout phải tạo EXECUTION_FAIL/PARTIAL**, không pass.

Không khắc phục query chậm bằng cách lặng lẽ bỏ một module critical khỏi extraction. Mọi thay đổi scope phải có **impact/coverage review**.

### 25.4. Khi phát hiện false negative đã được xác minh

Giả sử API lab có source→sink unsafe được reviewer xác định, nhưng query không báo:

~~~text
Confirm ground truth on synthetic lab fixture.
Check query is selected and actually executed.
Check extracted source includes every relevant module.
Inspect source/sink/progression and barrier models.
Create regression test for the missing path.
Update query/model with reviewer approval.
Re-run vulnerable and fixed fixtures.
Compare deltas and publish versioned pack.
~~~

Nếu query không hề có nhiệm vụ phát hiện loại lỗi ấy, không gọi đó là FN của query. Có thể đó là **coverage requirement chưa có query phù hợp**; khi đó cân nhắc **custom query khác, Semgrep, security integration tests hoặc DAST**.

## 26. Multi-repository rollout: đồng bộ pack mà vẫn giữ trách nhiệm ứng dụng

Trong tổ chức có nhiều repository, một pack trung tâm giúp giảm **rule drift**, nhưng không thể bỏ việc kiểm compatibility theo từng ngôn ngữ/framework.

### 26.1. Mẫu ma trận tương thích

| Service | Ngôn ngữ | Framework | Pack | Kiểm chứng cần có |
| --- | --- | --- | --- | --- |
| Orders | Java | Spring REST, JDBC | java-security version đã pin | SQL helper flow, role tests |
| Reports | Java | Spring + custom SQL wrapper | Cùng pack với custom model | Query model nhận wrapper |
| Gateway | TypeScript | Node gateway | JS/TS pack riêng | Redirect/input validation |
| Data worker | Python | Async job, không HTTP | Python pack riêng | File/deserialization/TLS rules |
| Admin UI | React | Browser | JS/TS suite phù hợp | DOM rendering và runtime browser tests |

**Cùng một query ID** không tự đại diện cùng dataflow across languages. Mỗi ngôn ngữ có pack và model library tương ứng, cần quản trị scope riêng. Team có thể dùng **policy cấp tổ chức** để xác định minimum query coverage, còn mỗi service báo **những query chưa áp dụng hoặc thiếu model**.

### 26.2. Canary rollout theo nhóm ứng dụng

~~~text
Phase 1 — Query pack lab tests:
  compatible CodeQL CLI + approved ground-truth fixtures

Phase 2 — Canary:
  Orders and Reports on isolated CI with findings in observe-only mode

Phase 3 — Review:
  new findings, disappeared findings, FP rate, runtime, module coverage

Phase 4 — Expand:
  rollout version pin to services matching compatibility matrix

Phase 5 — Gate:
  promote selected queries only after precision/coverage policy passes
~~~

Nếu một service gặp query compilation failure do framework/version khác, **không sửa bằng cách làm mọi service dùng một pack không kiểm thử**. Có thể giữ phiên bản cũ đã duyệt cho service đó và lập công việc compatibility, đồng thời báo **exception/hạn triển khai** rõ.

### 26.3. Quy tắc về reports giữa nhiều service

Một shared SQL helper có thể xuất hiện trong cả Orders và Reports. Sau khi patch, Orders deploy build mới còn Reports vẫn chạy bản cũ. Triage nên giữ:

- **Root cause** ở shared helper.
- **Occurrences/paths** trong từng service.
- **Source commit và pack version** của từng observation.
- **Deployed image versions** nếu cần kiểm chứng runtime.
- **Regression tests** riêng cho từng asset.

Không đóng tất cả issues chỉ vì pack mới không còn báo tại một repository. **Remediation status** và **query detection status** là hai chiều khác nhau.

### 26.4. Nhận diện rủi ro thay đổi API/model của framework

Nếu service nâng Spring, ORM hoặc runtime Java, QL dataflow semantics có thể khác. Sau nâng framework:

1. Chạy lại **query compilation và tests**.
2. Tạo/đánh giá **database extraction** trên build mới.
3. Thử lại **source/sink wrappers** nhạy cảm.
4. So cùng bộ ground-truth fixtures ở trước/sau nâng.
5. Ghi findings delta và phân loại **coverage change vs code regression**.
6. Đánh giá có cần **custom model pack** cập nhật hay không.

## 27. Bài thực hành: thiết kế, thử nghiệm và lựa chọn CodeQL query pack

### 27.1. Bối cảnh bài lab

Nhóm quản lý một **Java Spring REST API** giả định trong môi trường huấn luyện cô lập. Có ba module:

~~~text
orders-api/
  OrdersController.java
  OrdersService.java

shared-jdbc/
  CompanyJdbcClient.java
  SqlQueryHelper.java

shared-auth/
  AuthorizationService.java
  RequestContext.java

fixtures/
  synthetic_orders
  user-a-lab / user-b-lab test tokens
~~~

Mọi file được học viên tạo phải nằm trong **repository lab do owner cấp quyền**, không phải repository module học này. **Không xây/khai thác API lỗi trong production**. Các ca chạy DB chỉ dùng synthetic data và test credentials, không có external side effects.

### 27.2. Yêu cầu A — Lập danh sách truy vấn bắt buộc

Giả định threat model:

- Search endpoint có input từ HTTP query.
- Custom JDBC helper có API nhận raw SQL.
- Một số endpoint có quyền theo **user/tenant**.
- Ứng dụng có outbound HTTP client cần kiểm TLS.
- Đội muốn phản hồi PR nhanh và full scan trước release.

Hãy điền:

| Rủi ro | Cần query nào | Nguồn/sink/guard | Chỗ cần API/DAST tests |
| --- | --- | --- | --- |
| SQL injection | ... | ... | ... |
| Open redirect | ... | ... | ... |
| Disabled TLS validation | ... | ... | ... |
| Object authorization | ... | ... | ... |
| Unsafe file access | ... | ... | ... |

Với mỗi yêu cầu, xác định **built-in query có sẵn, extended query hay custom query/model**; nếu chưa có rule, ghi **NOT_COVERED** thay vì tùy tiện gắn một query không liên quan.

### 27.3. Yêu cầu B — Chọn ba lớp suite/pack

Thiết kế:

~~~text
PR suite:
  Built-in security selection được review
  Custom query có độ chính xác đủ cho gate
  Giới hạn runtime và FP có owner

Build suite:
  Full security selection được duyệt
  Java custom dataflow model và security tests
  Required module/query execution coverage

Nightly suite:
  Extended/experimental queries
  Quan sát và triage, không tự block khi chưa đủ evidence
~~~

Trình bày vì sao một query có độ chính xác thấp nhưng hữu ích cho security review nên nằm ở **nightly/observe-only** thay vì tự động chặn mọi PR. Nếu CI đủ tài nguyên chạy full query sớm ở PR, có thể bố trí lại nhưng phải giữ **scan health và minimum coverage**.

### 27.4. Yêu cầu C — Tạo pack mẫu

Trong repo lab riêng, học viên có thể thiết kế:

~~~text
team-java-security/
  qlpack.yml
  queries/
    ReviewSqlExecution.ql
    SqlCustomWrapperFlow.ql
  lib/
    LabSourceSinkModels.qll
  tests/
    sql-vulnerable/
    sql-parameterized/
    sql-constant-query/
  docs/
    RULES.md
    CHANGELOG.md
~~~

Nộp manifest có **pack name, version, compatible library dependency, owners**. Quy tắc đầu có thể là query **kiểm kê executeQuery calls** trong phần 6; không được gắn nhãn nó là “SQLi confirmed”. Query dataflow thứ hai phải được kiểm chứng source/sink model trước khi bật gate.

### 27.5. Yêu cầu D — Kiểm thử cặp mã lỗi và an toàn

~~~java
// VULNERABLE fixture: app lab và synthetic DB.
String sql = "SELECT id FROM lab_orders WHERE owner = '" + ownerInput + "'";
labJdbcClient.queryRaw(sql);

// FIXED fixture: API minh họa bind values.
labJdbcClient.queryBound(
    "SELECT id FROM lab_orders WHERE owner = ?",
    List.of(ownerInput)
);
~~~

Yêu cầu:

1. Kiểm **QL/query pack đã resolve**.
2. Kiểm **Java modules đã extraction đủ**.
3. Chạy query trên hai phiên bản cùng tool/dependency versions.
4. Ghi **query ID, codeflow, message và location** cho bản lỗi.
5. Đánh giá **bản fixed** không còn bị báo cùng giả thuyết injection.
6. Thêm **negative case** SQL literal hằng; không gọi nó SQLi nếu không có user-controlled source.
7. Nếu query không thấy bản lỗi, xem **source/sink wrapper modeling** trước khi kết luận.

### 27.6. Yêu cầu E — Kiểm tác động của một nâng pack

Giả định:

~~~text
Pack version 1.4.0:
  Required queries: 18
  Selected queries: 18
  Executed queries: 18
  Custom SQL wrapper path detected: NO

Pack version 1.5.0:
  Required queries: 18
  Selected queries: 18
  Executed queries: 18
  Custom SQL wrapper path detected: YES
  Safe parameterization false alerts: 0
~~~

Hãy xác định:

- Thay đổi là **model improvement** hay code regression?
- Các findings xuất hiện sau upgrade nên được triage thế nào?
- Có thể tính 18/18 execution coverage thành **100% vulnerability coverage** không?
- Phải ghi changelog, owner/reviewer và rollout plan ra sao?
- Nếu model mới tạo false positive ở một service khác, rollback hay tune thế nào?

**Đáp án mong đợi:** kết quả giả định cho thấy phát hiện thêm path do thay đổi khả năng phân tích; không tự là lỗ hổng code mới. Execution 18/18 chỉ chứng minh queries được chạy, **không chứng minh đã phát hiện mọi loại lỗi**.

### 27.7. Yêu cầu F — Thiết kế gate và báo cáo kiểm toán

Một report đáp ứng:

~~~yaml
# Dữ liệu giả định cho bài nộp; không phải schema tự động.
lab_gate:
  source_commit: recorded
  codeql_cli_version: recorded
  java_modules_expected: 3
  java_modules_extracted: 3
  required_query_ids: reviewed-manifest
  selected_query_ids: recorded
  execution_results: recorded-per-query
  custom_pack: pinned-version
  dependencies: lockfile-or-resolved-versions
  sarif: validated-and-restricted
  query_test_status: PASS
  findings:
    confirmed: separate-count
    needs_verification: separate-count
    false_positive: with-review-evidence
  gate:
    scan_health: PASS
    findings_policy: applied-with-owner
~~~

Nếu một trong ba module bị thiếu hoặc một required query compile thất bại, học viên phải đổi **scan_health thành PARTIAL/FAIL**, dù mọi findings count là 0.

### 27.8. Rubric đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| Query/suite/pack khác biệt | Định nghĩa rõ và dùng đúng vai trò |
| Chọn theo threat model | Có lý do theo Java Spring/asset |
| Pack structure | Có qlpack.yml, dependencies và owner |
| Metadata | Query ID/description/kind/precision phù hợp |
| Test fixtures | Vulnerable/fixed/benign và custom wrapper |
| Dataflow | Nêu source, propagation, sink và barrier |
| Source extraction | Đủ module và build hợp lệ |
| Query execution | Required IDs được select + execute |
| Version control | CLI/pack/library/lock được ghi và review |
| FP/FN | Có evidence, không đánh đồng model gap với scan failure |
| CI gate | Không PASS khi pack/report/extraction lỗi |
| Tính an toàn | Chỉ dùng lab được phép; không secret/side effect thật |
| Kết luận | Chọn bộ queries/rollout có căn cứ, không dựa alert count |

## 28. Câu hỏi tự đánh giá

**Câu 1.** Vì sao một CodeQL run có 0 findings chưa đủ để nói ứng dụng an toàn?

**Câu 2.** Query, query suite, query pack và library pack khác nhau như thế nào?

**Câu 3.** Ba nhóm truy vấn default, security-extended và security-and-quality thường được dùng cho mục đích gì?

**Câu 4.** Tên security-extended có phải một đường dẫn .qls dùng trực tiếp được cho mọi bản CLI không?

**Câu 5.** Một Java repository sử dụng JDBC và custom query builder nên cân nhắc kiểm nhóm truy vấn nào?

**Câu 6.** Vì sao không thể chọn query chỉ dựa vào số cảnh báo hoặc nhãn severity?

**Câu 7.** Trường @id có vai trò gì? Khi nào cần thận trọng khi đổi nó?

**Câu 8.** @precision và @security-severity khác gì trạng thái confirmed exploit?

**Câu 9.** Query @kind problem và path-problem khác nhau ở loại kết quả và triển khai ra sao?

**Câu 10.** Vì sao một query kiểm kê executeQuery calls không được gọi là query SQL injection có precision cao?

**Câu 11.** qlpack.yml và codeql-pack.lock.yml có vai trò gì?

**Câu 12.** Vì sao không nên dùng dependency wildcard vô hạn trong build bảo mật cần tái lập?

**Câu 13.** CLI đã cài được pack. Có thể kết luận tất cả queries trong pack đã chạy không?

**Câu 14.** Tại sao phải đo riêng source/module extraction và required query execution?

**Câu 15.** Một query đã selected nhưng compile error có được tính là EXECUTED_NO_RESULT không?

**Câu 16.** Có thể dùng SARIF result count để suy số queries đã chạy không? Vì sao?

**Câu 17.** Khi sửa model để CompanyRequestContext thành source, tại sao số findings có thể tăng dù application code không đổi?

**Câu 18.** HTML escape có thể được coi là sanitizer SQL injection tổng quát không?

**Câu 19.** Vì sao phải có vulnerable, fixed và benign code fixtures cho custom queries?

**Câu 20.** Khi một negative test bắt đầu bị báo sau nâng library, hành động đúng là gì?

**Câu 21.** Một query phát hiện cùng sink từ hai controllers. Nên quản lý alert/root cause thế nào?

**Câu 22.** Khi nào một false positive cần suppression hẹp, và những trường nào phải có?

**Câu 23.** Một SQL injection đã confirmed ở runtime nhưng CodeQL không báo do custom wrapper thiếu model. Kết luận gì?

**Câu 24.** Tại sao query pack nội bộ cần owner, reviewer, changelog và rollback version?

**Câu 25.** Vì sao không nên cấp quyền publish CodeQL pack cho PR từ fork?

**Câu 26.** Chọn CodeQL core queries cho PR và extended/experimental queries nightly có lợi và giới hạn gì?

**Câu 27.** CodeQL báo 0 findings trên 3/4 Java modules, còn các required queries chạy đủ. Quality gate phải xử lý thế nào?

**Câu 28.** Vì sao một finding biến mất sau query pack upgrade không tự được đánh dấu FIXED?

**Câu 29.** Nếu query pack phát hành cho Java, có thể dùng pack ấy trực tiếp để quét Python database không?

**Câu 30.** CodeQL query pack có thay thế được ZAP và API test về BOLA, role hoặc tenant không?

### Gợi ý đáp án

1. Vì database có thể thiếu module, query suite thiếu rule bắt buộc, query lỗi hoặc report bị hỏng; 0 findings chỉ áp dụng cho phần đã phân tích.
2. **Query** chứa logic QL; **suite** chọn queries; **query pack** đóng gói/phát hành queries; **library pack** cung cấp QL definitions cho queries khác.
3. Default cho selection tiêu chuẩn; security-extended mở rộng bảo mật; security-and-quality thêm đánh giá chất lượng theo chế độ hỗ trợ.
4. Không. Nhãn configuration và path/suite spec của CLI có thể khác; cần xem version và resolved query list.
5. Dataflow/taint SQLi, source HTTP input, sink JDBC/raw SQL, wrappers và parameterization models.
6. Alerts có thể là FP, duplicate hoặc chỉ phát hiện những loại query đang bật; severity metadata chưa là impact runtime.
7. ID định danh ổn định giúp correlate findings. Đổi ID có thể phá liên kết tickets/baselines; cần migration và review semantics.
8. Precision nói về chất lượng kỳ vọng của query; security severity giúp đánh giá, nhưng **confirmed** đòi evidence/reviewer theo từng case.
9. Problem thường báo một vị trí/vấn đề; path-problem cung cấp source→sink flow với khai báo/path graph và select phù hợp, không chỉ sửa @kind.
10. Vì executeQuery cũng dùng trong code an toàn/SQL hằng; chỉ khớp API call không chứng minh input không tin cậy tới SQL syntax.
11. qlpack.yml khai báo pack metadata/dependencies; lockfile (khi tool hỗ trợ) ghi resolved dependencies để tái lập.
12. Dependency có thể tự đổi làm query biên dịch khác hoặc detection thay đổi, khó audit/rollback.
13. Không. Cài pack, chọn query và chạy query là ba bước khác; phải kiểm resolved IDs/diagnostics.
14. Chạy đủ queries trên database thiếu code vẫn bỏ sót; database đủ nhưng không chọn rule cần thiết cũng bỏ sót.
15. Không. Đó là COMPILE_FAIL; không có kết quả phân tích hợp lệ cho query ấy.
16. Không. Query chạy và không báo result có thể không xuất hiện như một finding; cần execution manifest/logs.
17. Model source mở rộng có thể nối thêm paths cho queries hiện có, không nhất thiết là code regression.
18. Không. Sanitizer phụ thuộc sink/context; HTML escaping không bảo đảm an toàn SQL syntax hay shell.
19. Để phát hiện đúng cases có lỗi, tránh FP ở code an toàn, và bắt regression do model/library upgrades.
20. Review query logic và semantics, so expected fixtures, sửa model nếu đúng; không auto-accept expected output mới.
21. Có thể một root cause với nhiều source→sink paths/affected services; giữ từng occurrence và regression test.
22. Khi có bằng chứng bác bỏ giả thuyết tại vị trí cụ thể; suppression cần rule ID/scope/reason/evidence/reviewer/expiry/reopen conditions.
23. Nếu extraction và query run hợp lệ, đó là **model/query coverage gap hoặc candidate FN** của use case, cần regression test/model fix; giữ runtime confirmed evidence.
24. Vì thay đổi pack ảnh hưởng rộng tới findings/gates; cần review, provenance, compatibility, migration và fallback.
25. Code PR chưa tin cậy có thể thay đổi package/gate hoặc lộ token; chỉ trusted release job với permission tối thiểu được publish.
26. Cho feedback sớm và cân bằng chi phí; query sâu có thể cần thời gian/triage, phải giữ scheduled/full coverage và SLA.
27. **PARTIAL_SAST_COVERAGE**, không full PASS; required module thiếu phải được trích xuất/chạy lại hoặc có approved exception.
28. Có thể do query bị bỏ, sanitizer model đổi, extraction sai hoặc version khác; cần code/deploy regression verification.
29. Không. Query/language/database model phải tương thích; chọn package Python riêng và test phù hợp.
30. Không. CodeQL phân tích mã, còn runtime principal, permission, object ownership và tenant cần API/DAST với fixture và identity hợp lệ.

## 29. Những ngộ nhận thường gặp khi dùng CodeQL query pack

| Ngộ nhận | Thực tế cần nhớ |
| --- | --- |
| “CodeQL cài xong là tự quét mọi lỗ hổng.” | Chỉ các queries/model được chọn và chạy trên source đã extraction hợp lệ mới tạo kết quả. |
| “Query pack có 100 queries nghĩa cả 100 đã chạy.” | Pack có thể chỉ được cài; suite/config có thể chọn một phần hoặc query compile fail. |
| “Query suite và pack là hai tên của một thứ.” | Suite chọn; pack đóng gói, định danh và phiên bản hóa. |
| “Bật security-extended luôn tốt hơn default.” | Phải xét FP, runtime, mục tiêu và query coverage trong bản đang dùng. |
| “Security-and-quality alerts đều là lỗ hổng bảo mật.” | Một phần có thể là quality/correctness; phân biệt taxonomy và gate policy. |
| “Có CodeQL database là đã có đủ mã.” | Kiểm module inventory, extraction diagnostics, build targets và profile. |
| “0 SARIF results nghĩa 0 queries.” | Một query có thể chạy hợp lệ nhưng không tìm thấy result. |
| “Query error nhưng scanner job vẫn xanh thì an toàn.” | Cần scan-health gate; query bắt buộc lỗi không được pass. |
| “@precision high nghĩa từng alert chắc chắn TP.” | Precision là metadata về khả năng của query, không thay review từng finding. |
| “@security-severity tự là CVSS của production asset.” | Severity metadata không biết hết exposure, business impact, role/tenant. |
| “Đổi @kind thành path-problem sẽ tự xuất hiện codeflow.” | Phải xây query dataflow/path result đúng semantics và API. |
| “Tên hàm safeSql chứng minh SQL đã parameterize.” | Phải đọc implementation và test sink context. |
| “HTML sanitize đủ để xem input an toàn cho SQL.” | Sanitizer phụ thuộc ngữ cảnh: HTML khác SQL, shell, path, redirect. |
| “Thêm nhiều model sources luôn tăng chất lượng.” | Model quá rộng có thể tạo false positives và tăng chi phí triage. |
| “Thêm sanitizer model làm alerts giảm là sửa được lỗi.” | Query/model change không sửa source/runtime; có thể che lỗi thật. |
| “Một unit test có positive case là đủ.” | Cần fixed/benign/edge cases để nhận diện FP và regression. |
| “Test expected thay đổi thì auto-accept để build xanh.” | Cần reviewer xác nhận thay đổi logic và ground truth. |
| “Pack đã pin version thì mọi dependency bất biến.” | Còn CLI, library lock, build, configuration, registry và source. |
| “Mỗi repository muốn dùng pack version nào cũng được.” | Có thể gây policy drift; cần compatibility/approval và tracking. |
| “Giảm alert count sau upgrade chứng minh cải thiện bảo mật.” | Có thể là model/ruleset bỏ coverage, cần so query IDs và code. |
| “Một finding ở hai services có thể đóng khi một service đã sửa.” | Giữ affected paths/assets, build và regression riêng. |
| “CodeQL thay thế được ZAP.” | SAST và DAST có bằng chứng khác nhau, còn cần runtime authorization tests. |

## 30. Checklist lựa chọn và quản trị query pack

Trước khi phê duyệt một **CodeQL suite/query pack** cho CI/CD, hãy kiểm:

| Câu hỏi | Chỉ chấp nhận khi |
| --- | --- |
| **Đúng bài toán?** | Query maps rõ tới threats, assets, ngôn ngữ và framework |
| **Đúng database?** | CodeQL extraction đầy đủ module/source bắt buộc |
| **Đúng suite?** | Tập query được chọn có manifest/owner, không phải tên gọi mơ hồ |
| **Đúng query IDs?** | Required IDs resolve và execution thành công |
| **Đúng metadata?** | Name/description/kind/id/severity/precision phù hợp logic |
| **Đúng phiên bản?** | CodeQL CLI, pack, QL library và dependency lock được ghi |
| **Đúng nguồn gói?** | Registry/namespace/permissions đáng tin, publish được bảo vệ |
| **Đúng test?** | Có vulnerable/fixed/benign và regression fixtures |
| **Đúng false positive process?** | Reviewer/evidence và suppression hẹp, có expiry |
| **Đúng baseline?** | New vs existing vs pack-upgrade findings được phân biệt |
| **Đúng hiệu năng?** | Query runtime và CI latency đáp ứng mục tiêu |
| **Đúng gate?** | Scan-health độc lập với findings; missing report/query không PASS |
| **Đúng multi-repo scope?** | Language/model compatibility và rollout được kiểm |
| **Đúng ownership?** | AppSec, language owner, CI owner và risk approver rõ |
| **Đúng lifecycle?** | Changelog, canary, version pin và rollback plan |
| **Đúng bổ trợ?** | Semgrep và DAST/API tests bù các điểm mù theo tài sản |

### 30.1. Quy trình ngắn gọn để nhớ

~~~text
1. Xác định tài sản/threat model và security properties.
2. Chọn baseline CodeQL queries theo ngôn ngữ/framework.
3. Bổ sung extended/custom queries chỉ khi có mục tiêu rõ.
4. Đóng gói query pack với metadata/dependencies/version.
5. Kiểm compile và positive/negative query fixtures.
6. Resolve danh sách queries thực sự được chọn và thực thi.
7. Chạy trên database extraction đầy đủ, lưu SARIF/diagnostics.
8. Triage TP/FP/needs verification và đo precision/coverage.
9. Phát hành pack có owner, khóa version, canary và rollback.
10. Tích hợp PR/build/nightly gates; bổ sung DAST/API tests theo risk.
~~~

### 30.2. Kết luận

**Lựa chọn bộ truy vấn** là quyết định về **năng lực phát hiện, độ nhiễu và phạm vi phân tích**. **Quản lý query pack** là trách nhiệm về **phiên bản, dependency, model, quyền phát hành, kiểm thử và truy vết thay đổi**. Một bộ query đúng không đơn giản là nhiều rules nhất: nó là tập truy vấn **đã được chọn có lý do, kiểm thử trên mẫu lỗi và mẫu an toàn, chạy trên database đầy đủ và mang lại findings có thể xác minh**.

Trong module **DEVSECOPS_SAST_DAST**, CodeQL bổ sung **phân tích ngữ nghĩa và đường dữ liệu trong mã** cho Semgrep, còn OWASP ZAP và các bài kiểm thử API có xác thực cung cấp **quan sát hành vi của ứng dụng đang chạy**. Khi đưa CodeQL vào CI/CD, luôn yêu cầu **query selection/execution coverage và source extraction health** trước khi đánh giá “không có findings”; không dùng việc đổi pack, lọc rule hoặc mô hình sanitizer để tạo báo cáo sạch giả. Chỉ khi **query pack có owner, kiểm thử hồi quy, provenance và cơ chế triage/rollback**, kết quả mới là cơ sở đáng tin cho quyết định bảo mật theo phạm vi đã đánh giá.
