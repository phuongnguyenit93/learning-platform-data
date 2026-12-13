# Chọn quy tắc theo ngôn ngữ, phiên bản và loại ứng dụng

Một rule phân tích mã chỉ hữu ích khi nó áp dụng đúng công nghệ và ngữ cảnh của phần mã đang kiểm tra. Rule dành cho Java có thể không hiểu cú pháp Kotlin; rule phát hiện vấn đề trong ứng dụng web có thể không phù hợp với chương trình nhúng; rule dựa trên API của một phiên bản framework có thể báo sai hoặc bỏ sót khi dự án đã nâng cấp. Bật thật nhiều rule không tự động tạo ra một quality profile tốt. Nhóm cần chọn đúng rule, đúng phiên bản ngôn ngữ và đúng loại ứng dụng.

Trong phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, bài học này hướng dẫn cách xây dựng quality profile dựa trên ngôn ngữ, phiên bản, runtime/framework và đặc điểm ứng dụng. Mục tiêu là tạo phản hồi có ích trong IDE, commit, pull request (PR) và CI; kiểm soát bug, vulnerability, code smell, coverage, duplication và complexity bằng các tiêu chí phù hợp với từng phần của hệ thống.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao cần chọn rule theo ngôn ngữ, phiên bản và loại ứng dụng.
- Phân biệt phiên bản cú pháp, phiên bản compiler, runtime, framework và API đích.
- Phân nhóm rule theo mục đích và mức độ áp dụng.
- Thiết kế quality profile cơ sở và các profile chuyên biệt cho từng loại ứng dụng.
- Xác minh rule bằng ví dụ mã đúng, mã sai và trường hợp biên.
- Quản lý rule theo vòng đời nâng cấp ngôn ngữ, framework và analyzer.
- Đồng bộ profile giữa IDE, CI và các repository mà không biến quality gate thành một tập rule hỗn tạp.

## 2. Vì sao không nên dùng một bộ rule cho mọi dự án?

Các ứng dụng có thể cùng viết bằng một ngôn ngữ nhưng có rủi ro rất khác nhau. Một dịch vụ backend xử lý thanh toán quan tâm đến xác thực, phân quyền, giao dịch và xử lý đồng thời. Ứng dụng frontend cần chú ý đến XSS, thao tác DOM, trạng thái giao diện và accessibility. Chương trình nhúng có thể cần kiểm soát bộ nhớ, tràn số, thời gian thực và giới hạn tài nguyên.

Ngay cả trong cùng một loại ứng dụng, phiên bản ngôn ngữ và framework cũng thay đổi cách viết mã hợp lệ. Một rule có thể dựa trên API đã bị loại bỏ, không hiểu cú pháp mới hoặc đánh dấu một cách dùng hiện đại là sai. Ngược lại, profile quá cũ có thể không nhận diện được mẫu lỗi mới.

Một quality profile phù hợp cần xét ít nhất bốn chiều:

1. **Ngôn ngữ và dialect:** Java, Kotlin, JavaScript, TypeScript, Python, C/C++ hoặc ngôn ngữ khác; có dùng phần mở rộng hay không.
2. **Phiên bản và nền tảng đích:** phiên bản cú pháp, compiler, runtime, thư viện chuẩn, API level hoặc môi trường triển khai.
3. **Framework và thư viện:** Spring, React, Angular, Node.js, Django, .NET, Android SDK hoặc framework cụ thể của dự án.
4. **Loại ứng dụng và rủi ro:** web frontend, API/backend, mobile, batch, data pipeline, library, desktop, embedded, hệ thống phân tán hoặc phần mềm điều khiển.

```mermaid
flowchart TD
    A[Repository / thành phần] --> B[Xác định ngôn ngữ và dialect]
    B --> C[Xác định phiên bản, compiler và runtime]
    C --> D[Xác định framework và API đích]
    D --> E[Xác định loại ứng dụng và rủi ro]
    E --> F[Chọn rule phù hợp]
    F --> G[Kiểm chứng trên mã đại diện]
    G --> H[Phê duyệt quality profile]
    H --> I[Đồng bộ IDE và CI]
```

Nếu bỏ qua một chiều, nhóm có thể nhận cảnh báo không liên quan hoặc không kiểm tra được rủi ro quan trọng.

## 3. Phân biệt các phiên bản cần quan tâm

“Dự án dùng Java 21” hoặc “dự án dùng Python 3.12” thường chưa đủ để chọn cấu hình phân tích. Cần biết chính xác môi trường mà mã được viết, biên dịch và chạy.

| Khái niệm | Ý nghĩa | Tác động đến rule |
|---|---|---|
| **Language version / syntax level** | Cú pháp và tính năng ngôn ngữ mà mã nguồn được phép sử dụng. | Parser và rule phải hiểu cú pháp; tránh báo lỗi giả với cú pháp hợp lệ. |
| **Compiler version** | Phiên bản compiler hoặc toolchain dùng để biên dịch. | Có thể ảnh hưởng cách phân giải kiểu, annotation, macro và cảnh báo compiler. |
| **Target/runtime version** | Môi trường thực thi mà artifact phải hỗ trợ. | Rule cần kiểm tra API hoặc tính năng không có trong runtime đích. |
| **Framework version** | Phiên bản framework và thư viện chính. | Rule cần hiểu annotation, lifecycle, API và convention của phiên bản đó. |
| **Platform/API level** | Mức API của nền tảng như Android hoặc hệ điều hành đích. | Rule cần nhận diện API không tương thích hoặc hành vi phụ thuộc nền tảng. |
| **Analyzer/plugin version** | Phiên bản công cụ và bộ rule đang chạy. | Quyết định rule nào có sẵn, cách phân tích và định nghĩa metric. |

Ví dụ, một thư viện có thể biên dịch bằng compiler mới nhưng phải tương thích với runtime cũ hơn. Nếu profile chỉ dựa trên phiên bản compiler, analyzer có thể bỏ qua việc mã gọi API không tồn tại ở runtime đích. Tương tự, một ứng dụng có thể dùng cú pháp TypeScript mới nhưng vẫn phải hỗ trợ trình duyệt có giới hạn tính năng; kiểm tra cú pháp và kiểm tra khả năng tương thích runtime là hai việc khác nhau.

### Xác định phiên bản thực tế từ cấu hình dự án

Không nên suy ra phiên bản từ máy của lập trình viên hoặc tên branch. Hãy kiểm tra nguồn cấu hình có thẩm quyền của repository, ví dụ:

- Java: cấu hình source/target hoặc release trong Maven/Gradle, toolchain và runtime mục tiêu.
- JavaScript/TypeScript: `package.json`, `tsconfig.json`, cấu hình transpiler/bundler và danh sách môi trường runtime được hỗ trợ.
- Python: khai báo `requires-python`, cấu hình môi trường và phiên bản runtime trong CI/container.
- .NET: target framework trong project file, SDK và runtime triển khai.
- Android: compile SDK, min SDK, target SDK và phiên bản plugin/toolchain tương thích.
- C/C++: compiler/toolchain, standard flag, target architecture và các macro build quan trọng.

Các tệp cụ thể thay đổi theo hệ sinh thái. Khi cấu hình không thống nhất, cần làm rõ phiên bản nào là chuẩn trước khi điều chỉnh profile.

## 4. Phân nhóm rule trước khi bật

Rule nên được chọn theo mục tiêu kiểm soát. Các nhóm dưới đây là khung tham khảo; tên nhóm và mức severity có thể khác nhau giữa các analyzer.

| Nhóm rule | Mục tiêu | Ví dụ nội dung |
|---|---|---|
| **Correctness / Bug** | Phát hiện hành vi có khả năng sai. | Null dereference, điều kiện luôn đúng/sai, xử lý lỗi thiếu, sử dụng API sai. |
| **Security** | Phát hiện điểm yếu có thể bị khai thác. | Injection, XSS, path traversal, hard-coded secret, unsafe deserialization. |
| **Reliability** | Giảm lỗi trong xử lý tài nguyên và trạng thái. | Đóng tài nguyên, timeout, retry, xử lý exception, race condition. |
| **Performance** | Phát hiện cách dùng tài nguyên kém hiệu quả. | Truy vấn lặp, cấp phát không cần thiết, blocking call trong luồng nhạy cảm. |
| **Maintainability / Code smell** | Giúp mã dễ hiểu và dễ thay đổi. | Hàm quá phức tạp, coupling cao, cấu trúc lặp gây khó bảo trì. |
| **Style / Consistency** | Giữ quy ước mã nhất quán. | Naming, format, import order, cách viết biểu thức. |
| **Architecture** | Bảo vệ ranh giới và hướng phụ thuộc. | Layer violation, circular dependency, truy cập package nội bộ. |
| **Compatibility** | Bảo đảm mã phù hợp nền tảng và phiên bản đích. | API không hỗ trợ, tính năng ngôn ngữ vượt target, deprecated API cần thay thế. |

Không phải mọi nhóm đều cần cùng mức độ nghiêm ngặt. Rule correctness và security có thể cần ưu tiên cao. Rule style thường nên được tự động hóa bằng formatter hoặc lint và không nên làm nhiễu quality gate nếu không tạo rủi ro đáng kể.

## 5. Chọn rule theo ngôn ngữ và phiên bản

### Kiểm tra khả năng hỗ trợ trước khi bật

Với mỗi rule, cần xác minh:

- Analyzer có hỗ trợ ngôn ngữ và phiên bản cú pháp của repository không?
- Rule có hiểu compiler/toolchain và framework đang dùng không?
- Rule áp dụng cho source, test, generated code hay cả cấu hình?
- Rule có cần classpath, type information, build metadata hoặc framework model không?
- Rule có bị thay đổi, deprecated hoặc thay thế trong phiên bản analyzer hiện tại không?
- Có ví dụ và tài liệu giải thích điều kiện kích hoạt không?

Một rule có thể xuất hiện trong catalog nhưng không áp dụng cho phiên bản hoặc cấu hình của dự án. Hãy xem metadata và tài liệu của analyzer thay vì chỉ dựa vào tên rule.

### Ví dụ lựa chọn theo hệ sinh thái

| Ngôn ngữ / phiên bản | Điều cần xác định | Nhóm rule nên xem xét |
|---|---|---|
| **Java** | Source/release level, JDK toolchain, runtime đích và framework. | Null handling, exception, resource lifecycle, concurrency, injection, API compatibility và complexity. |
| **JavaScript** | Môi trường browser hay Node.js, module format, target runtime và transpilation. | XSS/DOM misuse, unsafe eval, promise handling, secret exposure, path handling và dependency risk. |
| **TypeScript** | Phiên bản TypeScript, compiler options, strictness, browser/Node target và framework. | Unsafe type assertion, `any` propagation, nullability, async handling, DOM security và API contract. |
| **Python** | Phiên bản Python, package/runtime environment, framework và kiểu triển khai. | Unsafe deserialization, injection, secret handling, exception, resource management, typing và concurrency. |
| **C/C++** | Chuẩn C/C++, compiler, target architecture, ABI và build flags. | Memory safety, bounds, integer overflow, undefined behavior, resource ownership, concurrency và portability. |
| **C# / .NET** | SDK, target framework, runtime, nullable context và deployment model. | Nullability, async/await, disposal, exception, serialization, authorization và API compatibility. |

Bảng này định hướng câu hỏi và nhóm rule cần xem xét; không khẳng định một rule cụ thể có sẵn trong mọi analyzer. Tên, khả năng hỗ trợ và cấu hình phải được xác minh theo sản phẩm cùng phiên bản đang sử dụng.

## 6. Chọn rule theo loại ứng dụng

Ngôn ngữ xác định phần nào của cú pháp và API có thể phân tích. Loại ứng dụng xác định những rủi ro nào quan trọng trong thực tế.

| Loại ứng dụng | Rủi ro nổi bật | Rule và kiểm tra nên ưu tiên |
|---|---|---|
| **Web frontend** | XSS, xử lý DOM, rò rỉ dữ liệu phía client, trạng thái bất nhất, accessibility. | Safe DOM/API usage, escaping, unsafe HTML, secret trong bundle, promise/error handling, accessibility lint. |
| **Backend/API service** | Authentication/authorization, injection, SSRF, xử lý dữ liệu, concurrency và timeout. | Input validation, query parameterization, access control patterns, secret/logging, resource lifecycle, error handling. |
| **Mobile app** | Quyền thiết bị, lưu trữ cục bộ, lifecycle, API compatibility, xử lý trên UI thread. | Permission misuse, insecure storage, cleartext traffic, lifecycle/resource, deprecated API và main-thread blocking. |
| **Data pipeline / ETL** | Dữ liệu sai schema, mất dữ liệu, xử lý trùng, tài nguyên và thông tin nhạy cảm. | Schema validation, unsafe deserialization, SQL/query safety, secret handling, resource cleanup và idempotency-related checks. |
| **Library / SDK** | Tương thích ngược, API công khai, dependency và hành vi trên nhiều runtime. | Public API compatibility, deprecated API, nullability contract, dependency hygiene và portability. |
| **Batch / CLI** | Tham số đầu vào, file system, xử lý lỗi, cleanup và khả năng chạy lại. | Argument validation, path traversal, exit code, resource cleanup, logging và retry behavior. |
| **Embedded / IoT** | Bộ nhớ, thời gian thực, phần cứng, concurrency và giới hạn tài nguyên. | Bounds, integer overflow, memory ownership, undefined behavior, blocking operation và coding standard phù hợp. |
| **Distributed service** | Timeout, retry storm, message duplication, consistency và observability. | Timeout/retry configuration, idempotency patterns, unsafe shared state, serialization contract và secret/logging. |

Một ứng dụng có thể thuộc nhiều nhóm. Ví dụ, backend xử lý dữ liệu tài chính vừa là API service, vừa là hệ thống có yêu cầu bảo mật và audit cao. Profile cần phản ánh các rủi ro chồng lấp này, đồng thời tránh bật nhiều rule trùng lặp cùng kiểm tra một mẫu vấn đề.

### Ví dụ: cùng TypeScript nhưng hai loại ứng dụng

**Frontend React:** cần quan tâm đến việc render nội dung không tin cậy, thao tác DOM nguy hiểm, xử lý promise trong event handler, accessibility và secret bị đóng gói vào client bundle. Rule liên quan đến Node filesystem hoặc server-side request có thể không áp dụng cho phần mã chạy trong browser.

**Backend Node.js:** cần quan tâm đến path traversal, command injection, SSRF, xử lý request, authorization, secret, logging và lỗi promise không được xử lý. Rule về accessibility của component giao diện không có ý nghĩa với module backend.

Hai ứng dụng có thể chia sẻ profile TypeScript cơ sở, sau đó áp dụng rule chuyên biệt theo môi trường browser hoặc Node.js.

## 7. Thiết kế quality profile theo lớp

Một cách tổ chức dễ quản lý là tạo profile cơ sở theo ngôn ngữ, rồi bổ sung các nhóm rule theo phiên bản và loại ứng dụng.

### Profile cơ sở theo ngôn ngữ

Chứa các rule có ý nghĩa rộng cho ngôn ngữ đó, chẳng hạn lỗi phổ biến, xử lý null, quản lý tài nguyên và một số quy tắc bảo mật không phụ thuộc framework.

### Phần cấu hình theo phiên bản

Điều chỉnh rule dựa trên cú pháp, API, compiler và runtime đích. Có thể bật kiểm tra API compatibility, rule cho tính năng ngôn ngữ mới hoặc tắt rule đã lỗi thời. Nếu một analyzer không hỗ trợ profile kế thừa, nhóm có thể quản lý các profile tách biệt từ một cấu hình nguồn chung.

### Phần cấu hình theo framework và loại ứng dụng

Bổ sung rule hiểu framework, lifecycle và rủi ro của môi trường. Ví dụ, profile browser có rule DOM/XSS; profile backend có rule request, filesystem và server-side security; profile mobile có rule permissions và lifecycle.

### Phần cấu hình theo chính sách tổ chức

Đặt các rule bắt buộc áp dụng cho mọi repository, chẳng hạn phát hiện secret hoặc các vi phạm bảo mật nghiêm trọng đã được tổ chức thống nhất. Cần tránh biến phần này thành nơi tập hợp mọi sở thích cá nhân.

```mermaid
flowchart TD
    A[Profile cơ sở theo ngôn ngữ] --> B[Điều chỉnh theo version / runtime]
    B --> C[Rule theo framework / loại ứng dụng]
    C --> D[Chính sách bắt buộc của tổ chức]
    D --> E[Profile áp dụng cho repository]
```

Đây là cách tổ chức logic. Khả năng kế thừa, ghép profile hoặc gán profile theo project phụ thuộc analyzer. Nếu công cụ không hỗ trợ lớp profile, hãy tạo cấu hình hiệu lực tương đương bằng file cấu hình có version control hoặc script quản lý.

## 8. Metadata cần lưu cho mỗi rule

Để nhóm hiểu vì sao rule được bật, nên quản lý tối thiểu các thông tin sau:

| Trường thông tin | Nội dung cần ghi |
|---|---|
| **Rule ID / name** | Mã định danh và tên ổn định của rule trong analyzer. |
| **Purpose** | Mẫu lỗi hoặc rủi ro mà rule muốn phát hiện. |
| **Language / version** | Ngôn ngữ, dialect và phiên bản được hỗ trợ. |
| **Framework / runtime** | Framework, thư viện hoặc môi trường có liên quan. |
| **Application scope** | Browser, backend, mobile, library, embedded hoặc phạm vi khác. |
| **Severity / category** | Loại issue và mức độ mặc định theo công cụ/chính sách. |
| **Confidence / precision evidence** | Giới hạn, ví dụ báo sai đã biết hoặc dữ liệu đánh giá nếu có. |
| **Parameters** | Ngưỡng, pattern, package hoặc giá trị cấu hình. |
| **Scope / exclusions** | Source set, test, generated code và vùng được loại trừ. |
| **Owner / rationale** | Người hoặc nhóm sở hữu và lý do áp dụng. |
| **Validation samples** | Mã đúng, mã sai, trường hợp biên và kết quả mong đợi. |
| **Lifecycle** | Trạng thái, phiên bản thay đổi, deprecated hoặc kế hoạch thay thế. |

Thông tin này giúp review thay đổi profile dễ hơn và tránh việc bật/tắt rule mà không hiểu tác động.

## 9. Chọn mức áp dụng: bắt buộc, khuyến nghị và tư vấn

Không phải rule nào cũng nên chặn merge ngay. Có thể phân loại theo mức áp dụng:

- **Bắt buộc (blocking):** rule có tác động cao, điều kiện rõ và kết quả đủ tin cậy, ví dụ một số phát hiện bảo mật nghiêm trọng hoặc vi phạm API compatibility đã được xác minh.
- **Khuyến nghị (required review):** rule quan trọng nhưng cần người đọc ngữ cảnh trước khi quyết định, chẳng hạn complexity cao ở một hàm nghiệp vụ hoặc một abstraction đáng ngờ.
- **Tư vấn (advisory):** rule style, maintainability hoặc tối ưu có lợi ích tùy ngữ cảnh; kết quả được dùng để cải tiến dần.

Đây là phân loại vận hành của nhóm, không nhất thiết là tên trạng thái có sẵn trong công cụ. Quality profile quyết định rule nào chạy; quality gate quyết định điều kiện nào làm kết quả không đạt. Hai cấu hình có liên quan nhưng có vai trò khác nhau.

## 10. Ví dụ cấu hình profile minh họa

Giả sử một tổ chức có hai thành phần TypeScript: ứng dụng browser và API chạy trên Node.js. Có thể quản lý cấu hình theo ý tưởng sau:

```yaml
profile:
  language: typescript
  language_version: "<phiên bản được repository khai báo>"
  analyzer_version: "<phiên bản đã được kiểm chứng>"
  common_rules:
    - type_safety
    - nullability
    - unsafe_eval
    - secret_detection
  application_overlays:
    browser:
      - unsafe_dom_rendering
      - client_bundle_secret
      - accessibility
    node_api:
      - path_traversal
      - command_injection
      - ssrf
      - unhandled_promise
```

Đây là cấu hình giả định để minh họa cách phân lớp; các tên rule không phải ID tiêu chuẩn và cần được ánh xạ sang rule thật của analyzer đang sử dụng. Không sao chép trực tiếp ví dụ này vào pipeline nếu chưa xác minh catalog và cú pháp cấu hình của công cụ.

## 11. Kiểm chứng profile trước khi áp dụng rộng

Một profile trông hợp lý trên giấy vẫn có thể tạo nhiều false positive hoặc bỏ sót vấn đề. Hãy thử nghiệm trên mã đại diện trước khi bật làm điều kiện bắt buộc.

1. **Chọn repository đại diện.** Bao gồm ngôn ngữ, phiên bản, framework và loại ứng dụng thực tế.
2. **Chọn tập mẫu đã biết.** Có ví dụ mã sai, mã đúng, trường hợp biên, generated code và các abstraction nội bộ quan trọng.
3. **Chạy profile ở chế độ quan sát.** Thu thập finding, thời gian phân tích, lỗi cấu hình và vùng không được quét.
4. **Xác minh cảnh báo.** Phân loại true positive, false positive và các vấn đề bị bỏ sót đã biết.
5. **Điều chỉnh có mục tiêu.** Thay đổi parameter, phạm vi hoặc rule cụ thể; tránh tắt hàng loạt.
6. **So sánh trước và sau.** Đo số finding hữu ích, false positive, thời gian triage và ảnh hưởng pipeline.
7. **Phê duyệt profile.** Ghi owner, lý do, phiên bản analyzer và ngày áp dụng.
8. **Theo dõi sau rollout.** Kiểm tra các PR đầu tiên và thu nhận phản hồi từ nhóm phát triển.

### Bộ mẫu tối thiểu

Với mỗi rule quan trọng, nên có ít nhất:

- Một ví dụ chắc chắn vi phạm để xác nhận rule có thể phát hiện.
- Một ví dụ an toàn có cú pháp tương tự để kiểm tra false positive.
- Một trường hợp biên có framework wrapper, nullability, async flow hoặc version-specific API nếu có liên quan.
- Kết quả mong đợi và phiên bản analyzer dùng để xác minh.

Nếu rule được dùng để chặn merge, việc kiểm chứng trên mã đại diện càng quan trọng. Một rule chưa rõ precision có thể bắt đầu ở chế độ advisory để nhóm thu thập bằng chứng trước khi nâng mức áp dụng.

## 12. Quản lý source, test và generated code

Phạm vi file ảnh hưởng trực tiếp đến ý nghĩa của profile. Cần phân biệt:

- **Production source:** mã sản phẩm cần kiểm tra correctness, security, maintainability và architecture.
- **Test source:** cần kiểm tra chất lượng test, assertion, setup/teardown, tài nguyên và các rủi ro riêng của test code.
- **Generated code:** thường được xử lý riêng nếu nhóm không trực tiếp sửa, nhưng cần bảo đảm mã nguồn tạo ra nó vẫn được kiểm tra.
- **Third-party/vendor code:** thường không thuộc quyền sở hữu của nhóm; cần quy định rõ cách quét và theo dõi dependency.
- **Configuration / infrastructure code:** có thể cần rule riêng cho YAML, Dockerfile, Terraform, workflow và manifest.

Không nên loại trừ cả một thư mục chỉ vì một rule báo sai ở một file. Hãy xác định pattern hẹp nhất và kiểm tra xem có mã do nhóm duy trì bị loại khỏi báo cáo hay không. Với generated code, hãy kiểm tra generator, template hoặc schema nguồn để tìm lỗi tại nơi có thể sửa bền vững.

## 13. Quản lý profile khi nâng cấp ngôn ngữ hoặc framework

Nâng cấp ngôn ngữ, runtime, framework và analyzer có thể làm thay đổi kết quả phân tích. Nên quản lý các thay đổi này có kiểm soát:

1. Ghi lại phiên bản hiện tại và phiên bản đích của language, compiler, runtime và framework.
2. Kiểm tra ma trận tương thích của analyzer và plugin với phiên bản mới.
3. Đọc release notes của analyzer để nhận diện rule mới, rule đổi hành vi, deprecated hoặc thay ID.
4. Chạy profile mới trên tập mẫu và một nhánh thử nghiệm.
5. Phân loại finding mới: vấn đề thật do cú pháp/API mới, thay đổi phương pháp phân tích hay false positive.
6. Cập nhật tham số và ngoại lệ có căn cứ; không bỏ qua cảnh báo chỉ vì nó mới xuất hiện sau nâng cấp.
7. Đồng bộ phiên bản scanner/profile giữa IDE và CI.
8. Ghi lại mốc thay đổi để so sánh xu hướng trước và sau nâng cấp.

Nếu có thể, tách nâng cấp runtime/framework khỏi thay đổi rule lớn để dễ xác định nguyên nhân khi báo cáo thay đổi mạnh. Khi phải thực hiện đồng thời, hãy lưu baseline và kết quả mẫu để truy vết.

## 14. Đồng bộ profile qua IDE, commit, PR và CI

Một profile tốt chỉ có tác dụng khi các điểm kiểm tra sử dụng cấu hình nhất quán.

| Điểm kiểm tra | Cách sử dụng profile | Mục tiêu |
|---|---|---|
| **IDE** | Plugin hoặc local analyzer dùng cấu hình tương thích với repository. | Phản hồi nhanh khi lập trình viên đang viết mã. |
| **Trước commit** | Lint, formatter và rule cục bộ phù hợp với phần thay đổi. | Ngăn lỗi đơn giản trước khi ghi commit. |
| **PR / CI** | Chạy scanner với phiên bản và profile được phê duyệt; xác định đúng baseline. | Đánh giá mã mới và áp dụng quality gate. |
| **Nhánh chính** | Chạy full scan theo pipeline hoặc lịch đã thống nhất. | Theo dõi nợ kỹ thuật và sức khỏe tổng thể. |

Một luồng triển khai tham chiếu:

```mermaid
flowchart TD
    A[Repository khai báo language / runtime / framework] --> B[Profile được quản lý có version]
    B --> C[IDE và local checks]
    B --> D[CI scanner]
    D --> E[Findings theo rule]
    E --> F[Quality gate theo chính sách]
    F --> G[PR status và báo cáo]
    G --> H[Review, sửa và chạy lại]
    H --> I[Merge và full scan nhánh chính]
```

Không nên để máy cá nhân tự chọn phiên bản analyzer hoặc profile khác CI mà không thông báo. Nếu IDE không thể chạy cùng engine với CI, cần nêu rõ giới hạn và xem CI là kết quả kiểm tra có thẩm quyền cho PR.

## 15. Phân biệt quality profile và quality gate

Hai khái niệm thường bị nhầm:

| Thành phần | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **Quality profile** | Rule nào được chạy và cách từng rule được cấu hình? | Bật rule SQL injection, đặt ngưỡng complexity và áp dụng rule theo framework. |
| **Quality gate** | Kết quả nào được xem là đạt yêu cầu? | Không có vulnerability nghiêm trọng mới; coverage mã mới đạt ngưỡng đã thống nhất. |

Profile quyết định tập phát hiện. Gate đánh giá kết quả phát hiện cùng các metric. Một profile có thể tạo ra nhiều finding nhưng gate vẫn đạt nếu các finding không vi phạm điều kiện chặn; ngược lại, gate có thể không đạt khi một điều kiện bắt buộc thất bại dù số rule được bật không nhiều.

Ngưỡng gate cần phù hợp với loại ứng dụng và rủi ro. Ví dụ, coverage mã mới có thể là điều kiện quan trọng cho module xử lý nghiệp vụ, nhưng một rule style không nên chặn merge nếu formatter đã chuẩn hóa và không có tác động thực tế.

## 16. Ví dụ triển khai cho một dịch vụ API

Giả sử nhóm phát triển dịch vụ API bằng Java, chạy trên một runtime được tổ chức quy định và dùng framework web cùng thư viện truy cập dữ liệu. Trước khi chọn profile, nhóm xác minh:

- Phiên bản source/release level và runtime đích từ cấu hình build.
- Phiên bản framework, thư viện bảo mật và persistence layer.
- Các module xử lý authentication, authorization, dữ liệu nhạy cảm và giao dịch.
- Phạm vi source/test/generated code.

Nhóm xây dựng profile cơ sở Java để kiểm tra lỗi phổ biến, null handling, resource lifecycle và complexity. Phần bổ sung cho API service tập trung vào input validation, injection, xử lý exception, timeout, logging an toàn và quản lý secret. Module security có các rule bắt buộc và test mẫu riêng. Module adapter hoặc generated code được cấu hình phạm vi phù hợp nhưng không loại trừ rộng.

Profile được chạy trên một tập mẫu gồm endpoint có truy vấn an toàn, truy vấn nguy hiểm, kiểm tra quyền, xử lý lỗi và code tương thích runtime đích. Sau khi xác minh cảnh báo, nhóm đưa các rule có độ tin cậy cao vào gate PR; các cảnh báo cần review được hiển thị cho reviewer. Full scan trên nhánh chính theo dõi nợ kỹ thuật còn lại.

Khi nâng cấp framework, nhóm kiểm tra rule liên quan đến API và annotation mới, chạy lại tập mẫu và so sánh kết quả trước/sau. Nhờ đó, thay đổi trong báo cáo có thể được giải thích và xử lý có chủ đích.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng một profile giống nhau cho mọi ngôn ngữ. | Rule không áp dụng hoặc thiếu rule đặc thù. | Tách profile theo ngôn ngữ và quản lý cấu hình chung có kiểm soát. |
| Chỉ xét phiên bản compiler. | Bỏ qua runtime hoặc API đích cần tương thích. | Ghi rõ source level, runtime, framework và platform API. |
| Bật mọi rule ở mức blocking. | Pipeline chậm, nhiều false positive và nhóm thường xuyên override. | Phân loại rule theo rủi ro, confidence và mục đích. |
| Chỉ chọn rule theo loại ứng dụng mà quên ngôn ngữ. | Analyzer có thể không hiểu cú pháp hoặc framework. | Kiểm tra khả năng hỗ trợ language/version trước. |
| Loại trừ toàn bộ test hoặc generated code mà không xem xét. | Bỏ qua lỗi trong test hoặc mã nguồn có thể kiểm soát. | Định nghĩa source set và phạm vi riêng theo mục đích. |
| Nâng analyzer mà không kiểm tra thay đổi rule. | Báo cáo thay đổi khó giải thích, có thể phát sinh FP/FN. | Chạy tập mẫu và ghi nhận phiên bản profile. |
| Để IDE và CI dùng profile khác nhau. | Kết quả không nhất quán và giảm niềm tin. | Quản lý cấu hình tập trung và đồng bộ phiên bản. |
| Nhầm profile với gate. | Bật rule nhưng không hiểu điều kiện chặn merge. | Quản lý riêng tập rule và chính sách pass/fail. |

## 18. Checklist chọn và duy trì quality profile

### Ngôn ngữ và phiên bản

- [ ] Đã xác định ngôn ngữ, dialect và source/syntax level.
- [ ] Đã xác định compiler/toolchain và runtime hoặc platform đích.
- [ ] Đã xác định framework, thư viện và API level quan trọng.
- [ ] Analyzer và plugin hỗ trợ các phiên bản đang sử dụng.

### Loại ứng dụng và rule

- [ ] Đã phân loại ứng dụng và các luồng nghiệp vụ có rủi ro cao.
- [ ] Có rule phù hợp cho correctness, security, reliability, maintainability và architecture.
- [ ] Rule theo framework và loại ứng dụng được áp dụng đúng phạm vi.
- [ ] Không bật các rule không áp dụng hoặc trùng lặp mà chưa có lý do.
- [ ] Đã phân loại blocking, review và advisory.

### Kiểm chứng và vận hành

- [ ] Profile đã chạy trên repository và tập mẫu đại diện.
- [ ] Có ví dụ mã sai, mã đúng và trường hợp biên cho rule quan trọng.
- [ ] False positive và nguy cơ bỏ sót đã được xem xét.
- [ ] Source, test, generated code và vendor được phân loại rõ.
- [ ] Profile có owner, rationale, phiên bản và lịch sử thay đổi.
- [ ] IDE, pre-commit, PR/CI và nhánh chính dùng cấu hình nhất quán.
- [ ] Có quy trình rà soát profile khi nâng cấp ngôn ngữ, framework hoặc analyzer.

Một quality profile tốt không phải là profile có nhiều rule nhất. Nó là tập quy tắc phù hợp với ngôn ngữ, phiên bản và loại ứng dụng; có bằng chứng cho thấy cảnh báo hữu ích; có phạm vi rõ ràng; và được duy trì nhất quán trong toàn bộ quy trình phát triển. Khi lựa chọn và kiểm chứng theo các chiều này, nhóm có thể phát hiện vấn đề sớm mà vẫn giữ phản hồi đủ chính xác để lập trình viên tin tưởng và hành động.
