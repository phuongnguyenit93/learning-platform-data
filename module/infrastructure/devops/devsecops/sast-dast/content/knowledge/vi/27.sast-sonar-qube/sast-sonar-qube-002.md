# Cấu hình phạm vi mã nguồn, nhánh và phần mã mới theo khả năng hỗ trợ

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt ba khái niệm dễ nhầm trong **SonarQube**: **phạm vi phân tích mã nguồn**, **nhánh hoặc pull request được gắn kết quả**, và **phần mã mới (new code)** dùng trong báo cáo/quality gate.
- Xác định phiên bản sản phẩm, edition/gói dịch vụ và khả năng **branch analysis / pull request analysis / new-code definition** thực tế trước khi cấu hình pipeline.
- Giải thích tác động của các thuộc tính như **sonar.sources**, **sonar.tests**, **sonar.inclusions**, **sonar.exclusions**, **sonar.test.inclusions**, **sonar.test.exclusions**, **sonar.coverage.exclusions** và **sonar.cpd.exclusions**.
- Thiết kế ranh giới phân tích cho dự án Java/Spring đơn hoặc đa module, tránh loại nhầm controller, security filter, service, cấu hình và mã có nguy cơ bảo mật.
- Phân biệt nhánh chính, nhánh tính năng, PR, reference branch, phiên bản trước, ngày tham chiếu và tiêu chí new code tùy khả năng hỗ trợ.
- Cấu hình mẫu chạy scanner bằng CLI hoặc Maven/CI, bảo vệ token và đọc kết quả theo đúng **commit, branch, build và scope**.
- Hiểu vì sao **quality gate on new code** hữu ích để tránh nợ mới nhưng **không xóa nợ cũ**, cũng không biến một scan thiếu coverage thành kết quả bảo mật hợp lệ.
- Triage kết quả **vulnerabilities / security hotspots / bugs / code smells**, kết hợp Semgrep, CodeQL và DAST/OWASP ZAP khi cần xác minh hành vi runtime.
- Thực hành nhận diện sai cấu hình, lựa chọn chiến lược khi edition không hỗ trợ branch/PR và phân tích các tình huống trong CI/CD.

## 1. SonarQube đứng ở đâu trong quy trình DevSecOps?

Trong module **DEVSECOPS_SAST_DAST**, người học cần phân biệt phân tích mã tĩnh (SAST) với kiểm thử động (DAST), lựa chọn kỹ thuật phù hợp, kiểm tra findings và đưa tín hiệu bảo mật vào CI/CD. **SonarQube** giúp phân tích mã và theo dõi nhiều khía cạnh của chất lượng/phát hiện vấn đề, trong đó có những quy tắc liên quan bảo mật. Nó không phải một công cụ chỉ dành cho lỗi bảo mật.

SonarQube có các dạng triển khai/sản phẩm khác nhau, chẳng hạn **SonarQube Server** tự vận hành và **SonarQube Cloud**. Tên edition/gói, điều kiện license, giao diện và khả năng của từng phiên bản có thể thay đổi. Trong bài, **“SonarQube”** được dùng cho các nguyên tắc chung; chỗ nào nói đến branch analysis, PR analysis hay tiêu chí new code phải hiểu **chỉ áp dụng khi hệ thống đang dùng hỗ trợ**.

### 1.1. Phân biệt SonarQube với những công cụ liên quan

| Nguồn kiểm tra | Thường thấy gì? | Giới hạn cần nhớ |
|---|---|---|
| SonarQube | Quality issues, bugs, vulnerabilities, security hotspots, coverage/duplication và quality gate theo cấu hình | Rule không hiểu mọi policy ứng dụng; coverage phụ thuộc file thực được phân tích |
| Semgrep | Rule cú pháp, mẫu bảo mật, dataflow khi loại rule/engine hỗ trợ | Pattern match chưa chứng minh khả năng khai thác |
| CodeQL | Phân tích code database bằng query, nhiều trường hợp có source-to-sink flow | Kết quả phụ thuộc khả năng extract/build và mô hình query |
| OWASP ZAP | Quan sát HTTP/API của bản ứng dụng đang chạy trong phạm vi được phép | Không đọc đủ code path; không tự hiểu mọi quy tắc phân quyền |
| Integration/security test | Hành vi theo fixture (actor, action, object, tenant, kết quả) | Chỉ kiểm tra những assertions và tình huống đã thiết kế |

**Không được suy** từ “SonarQube quality gate PASS” rằng ứng dụng không còn SQL injection hoặc broken access control. Quality gate chỉ đánh giá **các điều kiện được cấu hình trên dữ liệu công cụ có được**, không chứng minh tất cả lỗi bảo mật đã bị loại bỏ.

### 1.2. Mô hình phân tích SonarQube

~~~mermaid
flowchart TD
    A[Mã nguồn và cấu hình dự án] --> B[Build/test/coverage theo build tool]
    A --> C[SonarScanner / tích hợp build]
    B --> C
    D[Analysis parameters: scope, project, branch/PR] --> C
    C --> E[SonarQube Server/Cloud]
    E --> F[Phân tích và lưu kết quả theo project/context]
    F --> G[Issues, hotspots, measures]
    F --> H[New code và quality gate theo cấu hình]
    G --> I[Code review, triage và sửa]
    H --> J[CI merge/release decision nếu được tích hợp]
~~~

Một workflow SonarQube thường cần **scanner** chạy ở máy build/runner và gửi dữ liệu tới nơi cung cấp SonarQube. Với **Java**, cấu hình scan phải tương thích mã đã biên dịch/build model; dùng scanner độc lập mà không cung cấp thông tin bytecode/build cần thiết có thể làm phân tích thất bại hoặc thiếu độ chính xác.

### 1.3. Ba trục khác nhau, không thay thế nhau

| Trục | Câu hỏi | Cấu hình/dữ liệu điển hình |
|---|---|---|
| **Source scope** | File nào được phân tích? File nào là test/generated/excluded? | sonar.sources, sonar.tests, inclusions, exclusions, đường dẫn module |
| **Branch/PR context** | Kết quả thuộc nhánh hoặc PR nào, từ commit nào? | Tích hợp CI, branch/PR parameters khi hỗ trợ, checkout revision |
| **New-code baseline** | Trong kết quả, phần code/issue nào được coi là mới so với mốc tham chiếu? | New-code definition theo reference branch, version, thời gian/mốc khác theo bản |

Ví dụ **chỉ phân tích** thư mục src/main/java **không có nghĩa** “chỉ xem mã mới”; chạy trên nhánh feature **không tự định nghĩa** reference branch; và đặt baseline new code **không thay thế** danh sách file được scanner thực sự đọc.

### 1.4. Vòng đời kết quả từ một PR

~~~text
Commit của PR
  -> checkout + build/test + scanner
  -> file được phân tích theo analysis scope
  -> kết quả gắn với project và context branch/PR (nếu được hỗ trợ)
  -> new-code calculation theo baseline/định nghĩa phù hợp
  -> quality gate báo điều kiện đạt hoặc không
  -> developer review findings và sửa/test lại
  -> release kiểm tra artifact thực được triển khai
~~~

Một lỗi không có trong bảng **new code** vẫn có thể tồn tại ở **overall code**. Một scanner không phân tích một module thì số issue bằng 0 của module đó là **chưa được kiểm**, không phải **đã an toàn**.

## 2. Bắt đầu bằng việc xác nhận khả năng của hệ thống đang dùng

### 2.1. Không mặc định mọi SonarQube hỗ trợ nhánh và PR

Trước khi triển khai cấu hình, kiểm tra:

1. Đang dùng **SonarQube Server** hay **SonarQube Cloud**?
2. Phiên bản chính xác và loại edition/gói dịch vụ nào?
3. Khả năng **phân tích nhiều nhánh**, **pull request analysis** và **new-code definition** của edition/gói đó được nhà cung cấp hỗ trợ như thế nào?
4. CI/VCS integration đã được cấu hình với quyền cần thiết chưa?
5. Project mặc định có branch nào được xem là **main branch**, và tên có trùng nhánh trên Git không?
6. Scanner và build integration có tương thích với SonarQube server/cloud và runtime JDK?
7. Policy quality gate/new-code mặc định thuộc cấp organization/global/project/branch nào, và ai có quyền sửa?

Không kết luận rằng phải dùng một edition cố định trong mọi phiên bản. Quyền sử dụng tính năng **có thể thay đổi theo sản phẩm, phiên bản và licensing**. Điều quan trọng là **kiểm tra trạng thái thực tế** trước khi truyền tham số branch/PR hoặc hứa sẽ có decoration trên PR.

### 2.2. Bảng kiểm tra khả năng, không đoán theo tên menu

| Tính năng cần | Bằng chứng phải có | Nếu chưa hỗ trợ |
|---|---|---|
| Phân tích nhánh riêng | Hệ thống chấp nhận kết quả nhánh và lưu tách đúng project | Quét theo workflow được hỗ trợ, lưu report riêng; không ghi đè main |
| Phân tích PR | CI phân tích đúng PR head/merge context, UI nhận PR ID/base/head | Dùng scan pipeline + báo cáo qua cơ chế khác, không giả là PR-native |
| PR decoration/check | Quyền tích hợp VCS, project binding, token/permissions hợp lệ | Hiển thị check-run/report link bằng phương án phù hợp |
| Chọn new-code baseline | UI/API cho phép định nghĩa phù hợp ở cấp yêu cầu | Dùng định nghĩa được hỗ trợ; không tự tạo tham số không tồn tại |
| Quality gate cho new code | Rule gate và metric được hỗ trợ trên edition hiện hành | Theo dõi findings/baseline khác ngoài SonarQube khi có yêu cầu |
| Java analysis | Scanner tương thích, build/bytecode đủ | Sửa pipeline/build; không coi scan thiếu module là PASS |

**Đừng giả mạo branch support bằng cách scan mọi feature branch vào cùng main project key.** Khi ghi đè snapshot của main, dashboard, lịch sử issue, quality gate và số liệu trở nên sai lệch. Nếu không có chức năng cần thiết, chọn kiến trúc thay thế có giới hạn rõ hoặc nâng khả năng bằng cách được tổ chức phê duyệt.

### 2.3. Lập biên bản bối cảnh trước khi chạy

~~~yaml
# Manifest HỌC THUẬT, không phải schema cấu hình SonarQube.
service: reports-api
sonarqube_product: server
server_version: "<VERSION_ACTUALLY_INSTALLED>"
edition_or_plan: "<ACTUAL_ENTITLEMENT>"
branch_analysis_supported: "<VERIFIED_TRUE_OR_FALSE>"
pull_request_analysis_supported: "<VERIFIED_TRUE_OR_FALSE>"
repository: example/reports-api
main_branch: main
source_revision: "<GIT_SHA>"
analysis_scope:
  production_sources: [src/main/java]
  tests: [src/test/java]
  excluded_generated: []
new_code_definition: "<ACTUAL_SUPPORTED_DEFINITION>"
owner: team-reports
~~~

Tất cả tên, project và giá trị đặt trong dấu ngoặc ở trên là **fixture**, không phải thông tin thực của hệ thống người học. Manifest này giúp audit **điều gì đã được phân tích và bằng chức năng nào**, đặc biệt khi so trước/sau nâng cấp scanner hoặc thay edition.

## 3. Hiểu nguồn, test và phạm vi mặc định của scanner

### 3.1. Repository mẫu

Giả sử dự án **Java/Spring Boot** có cấu trúc:

~~~text
reports-api/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/example/api/ReportController.java
│   │   ├── java/example/security/AccessPolicy.java
│   │   ├── java/example/service/ReportService.java
│   │   ├── java/example/repository/ReportRepository.java
│   │   └── java/example/generated/GeneratedDto.java
│   │   └── resources/application.yml
│   └── test/
│       └── java/example/ReportAccessTest.java
├── target/
│   └── classes/...
└── sonar-project.properties       # chỉ dùng nếu chọn kiểu scanner phù hợp
~~~

File **application.yml** và **AccessPolicy.java** có thể tác động trực tiếp đến bảo mật. Khi giảm scope để tiết kiệm thời gian, **không được mặc định loại hết YAML, filter/security classes hoặc repository code**.

### 3.2. Source và test là hai loại đầu vào

| Loại | Ví dụ | Vai trò |
|---|---|---|
| Production source | src/main/java, src/main/resources tùy cấu hình | Đối tượng phân tích chính |
| Test source | src/test/java | Có thể được phân tích theo vai trò test, hỗ trợ kết quả test/coverage |
| Build output | target/classes, generated bytecode | Có thể cần cho phân tích Java; thường không nên đánh đồng với source root |
| External/generated code | Code sinh tự động theo build | Cần quyết định dựa trên rủi ro và owner, không exclude vô điều kiện |
| Third-party/vendor source | Code do bên thứ ba cung cấp | Theo policy phân tích/license và ownership; có thể cần kiểm tra chuỗi cung ứng riêng |

Các scanner tích hợp với Maven/Gradle thường có khả năng **suy ra cấu trúc source/tests từ build**, nên không phải lúc nào cũng cần đặt các đường dẫn bằng tay. Scanner CLI độc lập có thể cần cấu hình rõ hơn. **Không trộn cấu hình thủ công và suy luận của build tool mà không kiểm tra phạm vi kết quả.**

### 3.3. Đường dẫn và project base directory

Những đường dẫn như **src/main/java** được hiểu tương đối theo **project base directory/working context** mà scanner sử dụng; khi chạy từ một thư mục con khác, đường dẫn có thể không còn đúng.

~~~text
Repo root: /workspace/reports-api
Expected source: /workspace/reports-api/src/main/java

Nếu scanner chạy sai base dir:
  /workspace/reports-api/module-b/src/main/java
  -> src/main/java có thể trỏ sang module-b, không phải root
~~~

Khi test, ghi **project key, scanner base directory, working directory, repo revision và file count**. Không chỉ nhìn project name đã xuất hiện trên dashboard.

## 4. Cấu hình sonar.sources, sonar.tests và patterns

### 4.1. Ví dụ sonar-project.properties cho scanner độc lập

~~~properties
# MINH HỌA cho một project Java đơn module khi dùng SonarScanner CLI.
# Không phải cấu hình áp dụng nguyên trạng cho mọi Maven/Gradle build.
sonar.projectKey=training-reports-api
sonar.projectName=Training Reports API
sonar.sources=src/main/java,src/main/resources
sonar.tests=src/test/java
sonar.sourceEncoding=UTF-8
sonar.java.binaries=target/classes

# Chỉ exclude generated code sau khi review phạm vi:
sonar.exclusions=**/generated/**

# Tập test và đường dẫn thực phải tồn tại trên workspace quét.
~~~

Các mục quan trọng:

| Thuộc tính | Ý nghĩa chính |
|---|---|
| sonar.projectKey | Định danh project phía SonarQube; cần ổn định |
| sonar.sources | Tập thư mục/file được coi là production source |
| sonar.tests | Tập thư mục/file được coi là test source |
| sonar.sourceEncoding | Encoding nguồn khi cần xác định |
| sonar.java.binaries | Đường dẫn output .class dùng cho phân tích Java khi kiểu scanner yêu cầu |
| sonar.exclusions | Pattern loại mã khỏi phân tích trong phạm vi source đã thiết lập |

**Quan trọng:** Đây chỉ là mẫu **CLI standalone**. Với **SonarScanner for Maven/Gradle**, hãy ưu tiên cấu hình theo build tool và xác minh phạm vi analyzer thực tế; không chép thêm các đường dẫn bằng tay khiến module con, resources hoặc tests bị bỏ sót.

### 4.2. Include và exclude có vai trò khác nhau

| Thuộc tính điển hình | Tác dụng | Rủi ro |
|---|---|---|
| sonar.sources | Xác định source roots | Quên thư mục security/config, không phân tích |
| sonar.tests | Phân biệt test roots | Gộp test vào source hoặc ngược lại |
| sonar.inclusions | Giới hạn những file nguồn được đưa vào phân tích theo patterns | Include quá hẹp có thể bỏ qua toàn bộ controller |
| sonar.exclusions | Loại file nguồn khỏi phân tích theo patterns | Exclude quá rộng làm mất vùng có lỗ hổng |
| sonar.test.inclusions | Giới hạn tập test files | Bỏ sót test security quan trọng |
| sonar.test.exclusions | Loại file test files được chỉ định | Dễ khiến coverage/test mapping thiếu |

Một số tham số và cách xử lý pattern có thể thay đổi theo scanner/version; cần xem UI/tài liệu của phiên bản đang dùng. **Đặt includes không có nghĩa analyzer sẽ tự tìm file ngoài sonar.sources**; cấu hình đúng root vẫn là điều kiện trước.

### 4.3. Glob patterns cần kiểm chứng bằng dữ liệu thật

Một số glob thường gặp:

~~~properties
# MINH HỌA: loại các file ở mọi mức thư mục có path generated.
sonar.exclusions=**/generated/**

# MINH HỌA: chỉ include Java dưới src/main/java khi source root là repo root.
sonar.inclusions=src/main/java/**/*.java
~~~

Nếu **sonar.sources=src/main/java**, pattern include có tiền tố **src/main/java/** có thể vẫn được đối chiếu theo đường dẫn tương đối project theo analyzer; **không tự suy** pattern áp dụng theo thư mục hiện tại của editor. Hãy kiểm chứng file thực sự được index/phân tích trong log của scanner.

Không ghép nhiều thuộc tính exclude rồi cho rằng chúng luôn có ý nghĩa “hợp nhất theo mong muốn”: thuộc tính được đặt ở **UI, project config, scanner command line, build integration** có thứ tự ưu tiên/ghi đè theo sản phẩm. Phải xác định **effective settings** cuối cùng.

### 4.4. Phân loại lỗi cấu hình phạm vi

| Tình huống | Hậu quả | Cách khắc phục |
|---|---|---|
| sonar.sources chỉ trỏ src/test/java | Controller/service production không được phân tích | Đặt lại root và xác minh file count |
| sonar.exclusions=src/main/java/** | Loại hết mã backend | Gỡ exclude, xem effective scope |
| Exclude cả thư mục security | Bỏ qua filter/authorization | Review cùng security owner, đặt phạm vi đúng |
| Nhầm generated code với code được dùng khi runtime | Lỗ hổng trong mã sinh có thể bị bỏ sót | Xác minh nguồn sinh, nơi chịu trách nhiệm sửa |
| Test roots trùng source roots | Indexing hoặc loại file sai; có thể lỗi scanner | Tách rõ production/test, dùng build model |
| Java binaries không tồn tại/không khớp | Scan Java thất bại hoặc chất lượng phân tích thấp | Build trước, kiểm tra target/classes |
| Scanner chạy trong module con thay vì root | Chỉ một phần repo được phân tích | Xác minh projectBaseDir, module config và logs |
| Glob sai slash hoặc viết sai hoa/thường | Pattern không match như dự kiến | Test trên runner filesystem thực tế |

**Bài học trọng tâm:** Một scan không báo vulnerability nhưng bỏ qua **ReportController.java** hoặc **AccessPolicy.java** không phải scan bảo mật có coverage đầy đủ.

## 5. Không nhầm exclude phân tích với exclude coverage và duplication

### 5.1. Ba loại exclude mang ý nghĩa khác nhau

| Mục tiêu | Thuộc tính điển hình | Ý nghĩa |
|---|---|---|
| **Không phân tích file** | sonar.exclusions | Bỏ file được match khỏi source analysis; issue của rule thông thường trên file đó không được kỳ vọng xuất hiện |
| **Không tính coverage cho file** | sonar.coverage.exclusions | Loại file khỏi **phép tính coverage** theo cấu hình; không nhất thiết loại file khỏi các phép phân tích mã khác |
| **Không tính duplication cho file** | sonar.cpd.exclusions | Loại file khỏi việc xem xét **duplication**; không mặc định ngăn analyzer bảo mật xem file |

Đây là phân biệt cực kỳ quan trọng khi làm security gate. Nếu một file Java được đánh dấu không tính coverage, điều đó **không nên được hiểu** là “scanner không cần xét SQL injection hoặc hardcoded secret trong file này”.

Ví dụ:

~~~properties
# Một phần file cấu hình CHỈ để minh họa ý nghĩa riêng.
sonar.sources=src/main/java,src/main/resources
sonar.tests=src/test/java

# Code sinh tự động vẫn được phân tích bảo mật nếu không bị exclude source:
sonar.coverage.exclusions=**/generated/**
sonar.cpd.exclusions=**/generated/**
~~~

Tùy mã sinh, policy có thể quyết định không phân tích một số phần, nhưng phải có **lý do và kiểm soát thay thế**. Không chuyển sonar.coverage.exclusions thành sonar.exclusions chỉ để làm metrics đẹp hơn.

### 5.2. Ví dụ đánh giá thay đổi coverage

Giả định code base có ba vùng:

| Vùng | Dòng có thể kiểm thử (mô phỏng) | Dòng được bao phủ |
|---|---:|---:|
| Controller & Security | 100 | 80 |
| Service & Repository | 200 | 130 |
| Generated DTO | 100 | 0 |
| **Tổng** | **400** | **210** |

Nếu tất cả dòng đều được tính coverage theo giả định mô phỏng, tỷ lệ là **210/400 = 52,5%**. Nếu generated DTO được loại **chỉ khỏi phép tính coverage**, các dòng còn lại là 300 và tỷ lệ **210/300 = 70%**. Tuy nhiên:

- **Tỷ lệ thay đổi do denominator**, không phải code có thêm test.
- Generated DTO có thể vẫn được phân tích bởi các rule khác.
- Các số trên là **ví dụ tính toán lý thuyết**, không phải kết quả của metric engine SonarQube; các phép đo thật có thể có định nghĩa riêng về lines/conditions.
- Nếu một quality gate đòi new-code coverage, cần kiểm tra định nghĩa và loại trừ đang được dùng, không dựa trên phép tính thủ công này làm chuẩn hệ thống.

### 5.3. Không dùng test exclusions để che lỗi trong production

Ví dụ policy:

~~~text
Mục tiêu hợp lệ:
  Source: src/main/java
  Tests:  src/test/java
  Generated DTO: vẫn theo dõi source hoặc exclude theo policy đã review

Mục tiêu sai:
  sonar.tests = src/main/java
  -> gắn nhầm mã chạy production thành test để tránh source issues
~~~

Việc đánh dấu nhầm loại file có thể gây lỗi indexing hoặc thay đổi áp dụng rules. Hãy xác minh phân loại **main vs test** theo cấu hình thực tế. Không cố ý gắn một module production thành test để làm giảm alert.

### 5.4. Cần bao phủ cả cấu hình không phải Java

Ứng dụng Spring Boot có thể chứa:

~~~yaml
# Ví dụ để review, KHÔNG phải khuyến nghị cấu hình triển khai.
management:
  endpoints:
    web:
      exposure:
        include: "*"
~~~

Một cấu hình như vậy có thể làm tăng attack surface tùy security controls, môi trường và endpoint thực tế. Nếu source scope bỏ toàn bộ **src/main/resources**, khả năng phát hiện một số sai cấu hình có thể giảm (tùy ruleset/language). Đồng thời, dù analyzer đọc YAML, nó **không tự chứng minh endpoint Actuator có thể truy cập từ internet**; cần kiểm tra runtime config, gateway, security chain và khi được phép là DAST.

### 5.5. Thay đổi exclusion là thay đổi security coverage

Quy trình review khi một PR thay đổi exclusions:

1. Xem **đường dẫn và glob cuối cùng**, không chỉ diff text.
2. Liệt kê những file **trước được phân tích, sau bị loại**.
3. Kiểm tra nhóm file đó có chứa auth, SQL, deserialization, filesystem, secrets hoặc CI policy không.
4. Có bản ghi owner, lý do và thời hạn review cho exclusion nhạy cảm.
5. Chạy một fixture có expected finding để bảo đảm scanner còn hoạt động.
6. So metrics với **coverage trước/sau**; không gọi số issue giảm do exclusion là fix.
7. Nếu exclusion làm thiếu required scope, **scan health phải báo không đạt**, dù quality gate trên dữ liệu còn lại có thể màu xanh.

## 6. Build tool, multi-module và thực thi scanner

### 6.1. Với Maven, tránh cấu hình thủ công quá mức

Đối với Java/Maven, một workflow có thể dùng **SonarScanner for Maven** theo version đã được tổ chức chấp thuận. Cách gọi minh họa:

~~~bash
# Chạy trong repo mẫu có pom.xml và quyền tới SonarQube.
# Sonar token lấy từ secret store của CI, không viết vào source.
mvn -B -DskipTests package

# <PINNED_PLUGIN_VERSION> là placeholder phải thay bằng phiên bản được duyệt.
mvn -B org.sonarsource.scanner.maven:sonar-maven-plugin:<PINNED_PLUGIN_VERSION>:sonar \
  -Dsonar.projectKey=training-reports-api \
  -Dsonar.host.url=https://sonar.example.test
~~~

Lệnh trên là **minh họa**, chưa thể chạy nguyên trạng khi chưa thay placeholder/cấu hình token và project thật. Scanner Maven có thể lấy cấu trúc module, production/test roots và bytecode từ Maven. Hãy kiểm chứng build lifecycle, reports cần thiết, coverage plugin và scanner-version compatibility của hệ thống thật.

Nếu dự án cần unit tests và coverage, không dùng tùy chọn bỏ test rồi kỳ vọng coverage tự xuất hiện. Lệnh **-DskipTests** ở ví dụ chỉ cho thấy một cách tạo artifact biên dịch; **không phải cách đánh giá coverage hoặc security release gate đầy đủ**.

### 6.2. Với SonarScanner CLI độc lập

CLI phù hợp khi dự án hoặc ngữ cảnh cho phép bạn kiểm soát các thông số:

~~~bash
# Minhh họa; phải có sonar-project.properties đúng source/test roots,
# target/classes đã được build, token qua secret CI và server URL phù hợp.
sonar-scanner \
  -Dsonar.host.url=https://sonar.example.test \
  -Dsonar.projectKey=training-reports-api
~~~

Với Java, thiếu class files có thể làm phân tích báo lỗi; đừng đặt **sonar.java.binaries=** tới một thư mục trống để “vượt qua” validation. Cần build đúng module/variant và kiểm tra report scanner.

### 6.3. Quản lý secrets và scanner permissions

Trong CI, token nên được cấp từ **secret store** qua biến môi trường hoặc cơ chế tích hợp mà scanner hỗ trợ, với quyền cần thiết tối thiểu. Không:

- Ghi token trong sonar-project.properties được commit vào Git.
- Echo raw token trong logs hoặc report.
- Đưa token admin/deploy vào build job chạy code PR từ fork chưa tin cậy.
- Tạo scanner job đặc quyền chỉ để lấy thông tin branch.
- Upload full source code hoặc report có secret tới một dịch vụ ngoài chưa được tổ chức chấp thuận.

Hãy xác minh cách **SONAR_TOKEN** hoặc biến tương ứng được bản scanner hiện dùng hỗ trợ. Nếu job cần token có quyền publish analysis, cần bảo vệ **trust boundary** giữa code chưa tin cậy và job có quyền.

### 6.4. Maven multi-module: phạm vi phải nhất quán với reactor

Ví dụ:

~~~text
reports-platform/
├── pom.xml (parent)
├── report-api/
│   ├── pom.xml
│   └── src/main/java/.../ReportController.java
├── report-core/
│   ├── pom.xml
│   └── src/main/java/.../AccessPolicy.java
├── report-db/
│   ├── pom.xml
│   └── src/main/java/.../ReportRepository.java
└── report-it/
    ├── pom.xml
    └── src/test/java/.../ReportAuthorizationIT.java
~~~

Nếu scanner chạy sai thư mục hoặc lệnh Maven chỉ build/scan **report-api**, nó có thể không phân tích đầy đủ **report-core** và **report-db**, nơi chứa guard và SQL sinks. Một lỗi BOLA/SQLi có thể phụ thuộc luồng giữa các module.

Checklist:

- Build reactor tại root phù hợp, với modules expected được bao gồm.
- Kiểm tra version/JDK và output bytecode của từng module cần phân tích.
- Không exclude module security để làm pipeline nhanh.
- Coverage reports được tạo và import đúng nơi nếu có quality gate coverage.
- Module test/integration có trạng thái khác module production, không tự bỏ qua policy.
- Ghi rõ **expected modules vs scanned modules** để detect partial scan.

### 6.5. Phân biệt build thành công và analysis thành công

~~~text
Build PASS
  ≠ SonarQube analysis đã chạy

Scanner exit 0
  ≠ Background analysis quality gate đã hoàn tất và PASS

SonarQube quality gate PASS
  ≠ Toàn repo đều được phân tích đủ những control yêu cầu
~~~

Scanner có thể upload report và SonarQube phải xử lý tiếp; trong CI cần biết **nền tảng/gate integration đã nhận kết quả cuối cùng** hay chỉ là bước upload thành công. Nếu release policy yêu cầu chờ quality gate, cấu hình CI phải chờ hoặc truy xuất kết quả cuối theo cách hỗ trợ, có timeout rõ và xử lý tình huống không có kết quả.

## 7. Cấu hình phân tích nhánh theo khả năng hỗ trợ

### 7.1. Main branch là điểm gốc của lịch sử chất lượng

Trước tiên xác định nhánh chính của project SonarQube, chẳng hạn **main** hoặc **master**, theo chính cấu hình đang dùng. Tên nhánh Git và main branch phía SonarQube có thể khác nếu dự án chuyển tên hoặc import từ hệ thống khác.

Trên main, hãy:

1. Tạo/bind project đúng repository và quyền.
2. Chạy một baseline analysis **đủ phạm vi** trên commit xác định.
3. Kiểm tra số module/files/rules và issue categories.
4. Xác định quality profile, new-code definition và quality gate.
5. Lưu SHA/analysis ID và đối chiếu với artifact sẽ triển khai.

**Không dùng scan của feature branch để ghi đè lịch sử main** chỉ vì edition hiện tại chưa có branch support.

### 7.2. Branch analysis khi sản phẩm hỗ trợ

Trong môi trường có hỗ trợ **branch analysis**, cấu hình branch có thể được suy ra từ CI integration hoặc chỉ định bằng tham số:

~~~bash
# Chỉ dùng khi edition/plan/version hiện tại hỗ trợ branch analysis.
# Chạy trên checkout thật của branch feature/authz-review.
sonar-scanner \
  -Dsonar.projectKey=training-reports-api \
  -Dsonar.branch.name=feature/authz-review
~~~

**Không dùng** tham số branch một cách ép buộc nếu server/plan không hỗ trợ. Hãy kiểm tra log và UI để xác nhận kết quả được lưu dưới **branch context** phù hợp, chứ không ghi nhầm vào main.

Nếu tích hợp CI **tự nhận diện branch**, tránh cung cấp tham số thủ công mâu thuẫn. Đặc biệt, phải xác định checkout đang ở **branch head, commit SHA, merge ref hoặc detached HEAD** theo nền tảng; tên branch gắn vào báo cáo không thay đổi code thực scanner đang phân tích.

### 7.3. Branch scan không đồng nghĩa PR scan

Branch analysis là phân tích code trong một nhánh. **PR analysis**, khi được hỗ trợ, thường mang ngữ cảnh **PR key, source branch và target/base branch**, phục vụ việc đánh giá thay đổi và tích hợp code review.

| Điểm so sánh | Branch analysis | PR analysis |
|---|---|---|
| Định danh | Tên nhánh trong project | PR key/identifier và source/target |
| Mục tiêu | Theo dõi chất lượng nhánh qua thời gian | Phản hồi trên thay đổi dự kiến merge |
| New-code calculation | Theo new-code definition áp dụng cho branch | Theo quan hệ PR với nhánh đích/cơ chế của sản phẩm |
| Vị trí hiển thị | Dashboard của nhánh | PR dashboard/decoration khi hỗ trợ |
| Điều kiện | Quyền edition/plan, branch indexing | Quyền PR analysis, VCS integration, metadata và token |

Không coi các công cụ là tương đương chỉ vì cả hai đều phân tích cùng một commit. Mốc **new code** và cơ chế đánh dấu new issues có thể khác.

### 7.4. Khi branch/PR support không khả dụng

Phương án cần xem xét theo phạm vi và quyền:

- Quét SonarQube **trên main/release** theo khả năng được hỗ trợ; dùng Semgrep/CodeQL hoặc test khác làm phản hồi PR nếu phù hợp.
- Lưu kết quả phân tích tĩnh PR từ công cụ khác trong report/check-run có source revision rõ.
- Nếu bắt buộc có SonarQube PR-native features, đánh giá **nâng edition/plan** hoặc kiến trúc được nhà cung cấp hỗ trợ, không tự “hack” API để ghi một branch không tồn tại.
- Với môi trường lab, có thể dùng project thử riêng để nghiên cứu nếu được phép, nhưng không báo đó là branch analysis tương đương; phải bảo đảm project key riêng và không gây sai lệch main.

Không **tự tạo projectKey theo branch cho mọi PR** trong production rồi tuyên bố SonarQube có branch history tương đương; cách này làm phân mảnh issue history, quality gate, quyền, khả năng dọn project và baseline.

### 7.5. Ranh giới bảo mật của CI PR

Một workflow phân tích Java trong PR có thể **chạy build plugin, script hoặc dependency do tác giả PR kiểm soát**. Đặc biệt với PR từ fork:

- Không cấp admin/scanner/deploy token vượt quyền cần thiết trong job không tin cậy.
- Chạy build/scan dưới runner cô lập, cấu hình network/permissions được kiểm soát.
- Không chuyển sang event/runner có quyền cao rồi checkout và chạy mã của fork để lấy PR decoration.
- Nếu phải tách trusted uploader/publisher, chỉ nhận report được validate, xác minh provenance và **không thực thi mã/script từ artifact PR**.
- Không để PR tự sửa policy hoặc exclusions quan trọng rồi qua gate thiếu review.

Tính tiện dụng của branch decoration không được đánh đổi bằng việc cho code PR đọc secrets.

## 8. Cấu hình pull request analysis khi được hỗ trợ

### 8.1. Ba thông tin PR cần phân biệt

Nếu hệ thống có hỗ trợ pull request analysis, bộ tham số thủ công thường được dùng trong các tình huống không có autodetection tương thích:

~~~bash
# Minh họa: yêu cầu server/edition/plan hỗ trợ PR analysis.
# Chạy đúng source revision của PR, không dùng nguyên trạng trên máy thật.
sonar-scanner \
  -Dsonar.projectKey=training-reports-api \
  -Dsonar.pullrequest.key=42 \
  -Dsonar.pullrequest.branch=feature/authz-review \
  -Dsonar.pullrequest.base=main
~~~

| Thuộc tính | Ý nghĩa |
|---|---|
| sonar.pullrequest.key | Mã định danh PR trên hệ thống VCS tích hợp |
| sonar.pullrequest.branch | Nhánh nguồn của PR |
| sonar.pullrequest.base | Nhánh đích dự kiến merge vào |

**Không truyền đồng thời chế độ branch analysis và pull request analysis trong một lần quét** như thể chúng là hai nhãn độc lập. Khi CI đã tự nhận biết metadata, ưu tiên cách tích hợp được hỗ trợ, tránh thêm tham số thủ công mâu thuẫn.

### 8.2. PR ID không phải Git SHA

Một PR có thể mang ID **42**, trong khi head commit đổi qua nhiều lần push:

~~~text
PR #42
  head c100 -> head c101 -> head c102
  base main ở b210 rồi b220
~~~

Kết quả phải gắn đúng **lần quét c100/c101/c102**; một check PASS ở c100 không tự chứng minh c102 đạt. Khi phân tích PR:

- Ghi Git SHA thực đã checkout, không chỉ branch name.
- So base/target branch phù hợp theo semantics của SonarQube/VCS integration.
- Xác minh CI đã fetch đủ **Git history và SCM metadata** nếu tính new code/blame cần dữ liệu đó.
- Không gắn kết quả từ checkout cũ lên PR hiện tại như kết quả đã xác minh.
- Nếu PR rebase, file rename hoặc force-push, chạy lại khi policy yêu cầu.

### 8.3. PR decoration là bước xuất kết quả, không phải bản thân phép phân tích

~~~mermaid
flowchart TD
    A[CI checkout PR đúng SHA] --> B[Build + SonarScanner]
    B --> C[SonarQube phân tích và tính quality gate]
    C --> D{VCS integration, quyền và PR support hợp lệ?}
    D -->|Có| E[PR decoration / status check nếu tính năng hỗ trợ]
    D -->|Không| F[Dashboard/report, không giả inline annotation]
    E --> G[Reviewer triage issues]
    F --> G
~~~

Nếu SonarQube UI có issues nhưng PR không hiện comment/check, cần điều tra **integration permissions, target repo, PR key, analysis context và product entitlement**. Không khẳng định scanner không tìm được issue chỉ vì decoration không hiển thị.

### 8.4. File path của issue không chắc nằm trên diff

Ví dụ:

~~~text
PR thay đổi ReportController.java:24 (HTTP input)
Sink SQL nguy hiểm ở ReportRepository.java:61 (file không đổi)
~~~

Một issue có thể liên quan PR dù primary location nằm ngoài diff; đặc biệt khi rule theo luồng hoặc khi code mới làm một API cũ trở nên reachable. Nền tảng có thể hiển thị issue trong dashboard thay vì inline trên dòng mới; không sửa đường dẫn/line trong report để ép decoration.

### 8.5. Check tính mới theo PR không phải bản sao của branch new code

PR analysis thường dựa trên quan hệ giữa source và target branch theo cơ chế sản phẩm, trong khi branch analysis có thể dựa trên **new-code definition** được cấu hình riêng. Vì vậy:

- Một issue **new in PR** có thể không tương đương issue **new on main** sau merge nếu base thay đổi.
- Một issue tồn từ trước trong base có thể xuất hiện trên dòng được refactor nhưng không phải root cause mới do PR.
- Mã mới thêm controller có thể làm luồng nguy hiểm ở helper cũ trở nên reachable.
- Nếu target branch được cập nhật, kết quả PR cần được tính lại theo đúng revision.

Không dùng một phép trừ tổng số vulnerabilities giữa hai dashboard khác scope/branch để kết luận “PR này tạo đúng N lỗi”.

## 9. “New code” là gì, và không phải là gì?

### 9.1. Phần mã mới là một đường ranh giới phân tích

Một **new-code definition** xác định **thế nào là phần mã được xem là mới hoặc thay đổi** trong báo cáo và metric của project/branch. Khi được định nghĩa phù hợp, nhóm có thể áp dụng cách tiếp cận **clean as you code**: kiểm soát chất lượng và rủi ro phát sinh ở thay đổi mới, đồng thời xử lý technical debt cũ qua backlog riêng.

Khái niệm này **không có nghĩa**:

- Chỉ những file new code mới được scan; overall code vẫn có thể được phân tích.
- Một issue nằm trong new code chắc chắn do commit gần nhất tạo ra.
- Mọi issue cũ đều được sửa vì quality gate phần new code PASS.
- Thời điểm scan cũng chính là thời điểm lỗi được đưa vào code.
- New code luôn tương ứng chính xác với file diff của Git theo cùng một thuật toán ở mọi phiên bản.

### 9.2. Những cách định nghĩa có thể gặp

Tùy **SonarQube Server/Cloud, phiên bản, edition/plan và cấp cấu hình**, hệ thống có thể hỗ trợ các lựa chọn thuộc nhóm:

| Loại định nghĩa thường gặp | Ý tưởng | Rủi ro khi sử dụng |
|---|---|---|
| **Reference branch** | So thay đổi của branch hiện tại với một nhánh được chọn làm mốc | Nhánh tham chiếu sai hoặc chưa được phân tích đúng có thể làm baseline thiếu tin cậy |
| **Previous version** | Xem phần code từ mốc phiên bản trước, tùy cơ chế sản phẩm | Không cập nhật version đúng thời điểm khiến vùng new code phình hoặc co bất thường |
| **Number of days** | Xem mã thay đổi trong một khoảng thời gian trượt | Cửa sổ thời gian có thể làm code “hết mới” mà chưa được sửa |
| **Specific analysis / mốc phân tích** | Tham chiếu một thời điểm/kết quả phân tích khi sản phẩm hỗ trợ | Chọn mốc sai, thiếu lịch sử hoặc không có tính năng này |
| **PR-specific comparison** | So thay đổi PR với target/base theo cách sản phẩm hỗ trợ | Không nhất thiết đồng nhất với definition của branch |

**Không phải mọi cách đều có mặt trong mọi bản cài đặt.** Cần đọc phần mô tả new-code definition và lựa chọn thực sự tồn tại trong UI/tài liệu của phiên bản đang vận hành, thay vì cấu hình một tùy chọn chỉ có ở bản khác.

### 9.3. Ví dụ reference branch

~~~text
main:        A -- B -- C -- D
                    \
feature:             E -- F

Chọn reference branch = main
Analysis của feature = code ở F, so với mốc main phù hợp
~~~

Những điểm cần kiểm:

1. Reference branch **tồn tại và được SonarQube phân tích** theo quy tắc của sản phẩm.
2. Branch hiện tại và reference branch có cùng project và tương thích về scope/ruleset.
3. CI cung cấp đủ SCM history/revision để phân tích mối quan hệ.
4. Khi main tiến thêm commit, đánh giá xem PR/feature cần quét lại.
5. Khi chuyển reference branch từ main sang release/2.x, **baseline thay đổi**; số new code/new issues có thể đổi mà source vẫn giữ nguyên.

Không tự cho rằng công thức nội bộ SonarQube luôn bằng đúng lệnh Git **git diff main...feature**; việc nhận diện new code/SCM blame và tính metrics có thể có thêm điều kiện theo sản phẩm.

### 9.4. Ví dụ previous version

Giả sử app quản lý phiên bản:

~~~text
Version 1.4 được đưa lên production ở commit c140
Phát triển tiếp c141, c142, c143
Version 1.5 dự kiến sẽ phát hành sau đó
~~~

Với định nghĩa **previous version**, nhóm có thể muốn xem new code từ mốc phát hành gần trước. Nhưng nếu đặt/đổi **sonar.projectVersion** tùy tiện cho mọi build của PR, mốc previous version có thể bị dịch sai và chất lượng so sánh mất ý nghĩa.

Định hướng:

- Xác định phiên bản sản phẩm/mốc release của ứng dụng rõ ràng.
- Chỉ cập nhật version theo chiến lược release đã thống nhất.
- Lưu version và commit/release tương ứng.
- Không dùng việc tăng projectVersion liên tục để làm new-code issue count giảm.

Lưu ý: cách SonarQube nhận phiên bản và xác định mốc **previous version** còn phụ thuộc scanner/build integration và phiên bản sản phẩm. Không áp cách diễn giải này như một hợp đồng API bất biến.

### 9.5. Ví dụ number of days

Giả sử định nghĩa là **30 ngày**:

~~~text
01/11: một issue xuất hiện trên code vừa thay đổi
15/11: issue vẫn chưa sửa
10/12: code không được thay đổi nữa trong khoảng thời gian vừa qua
~~~

Nếu code không còn nằm trong **cửa sổ new code** khi thời gian trôi đi, một issue có thể rời báo cáo **new code** mà vẫn tồn tại trong **overall code**. Không kết luận việc issue biến khỏi bảng new code là đã khắc phục; đó có thể chỉ là thay đổi **mốc thời gian**.

Với dịch vụ rủi ro cao, cần **backlog confirmed/overdue riêng**, không chỉ trông đợi quality gate trên new code giữ mọi lỗi chưa sửa ở trạng thái chặn mãi mãi.

### 9.6. Vì sao mốc new code khác ngày phát hiện finding?

Ba mốc thời gian cần tách:

| Mốc | Ý nghĩa |
|---|---|
| Thay đổi code được đưa vào | Commit/revision chứa sự thay đổi |
| Scanner lần đầu báo issue | First observed với tool/ruleset/scope tại một analysis |
| New-code baseline bắt đầu | Mốc SonarQube dùng để tính code mới theo definition |

Ví dụ code cũ chứa một lời gọi nguy hiểm nhưng rule được thêm tuần này. SonarQube có thể báo một issue **lần đầu được nhìn thấy**; điều đó **không chứng minh code vừa được tạo tuần này**. Nếu quality profile thay đổi, báo cáo new/overall cũng có thể thay đổi không phải do PR.

### 9.7. Một branch có thể có nhiều mốc so sánh

~~~text
PR #42:
  target: main -> thay đổi có liên hệ với main

release/1.x:
  new-code definition: previous version hoặc reference branch (nếu hỗ trợ)

main:
  new-code definition: số ngày hoặc previous version (tùy policy)
~~~

Không dùng một dashboard branch để suy directly kết quả PR nếu cơ chế baseline không đồng nhất. Khi phát hiện số new issues “bất ngờ tăng”, kiểm tra **branch context, reference branch, code revision, new-code definition và quality profile** trước khi quy cho thay đổi mã.

## 10. Quality Gate: mã mới sạch hơn nhưng mã cũ vẫn cần quản trị

### 10.1. Hai lớp chất lượng

Một quality gate thường đánh giá các conditions do tổ chức lựa chọn, có thể tập trung vào **new code** hoặc những metrics khác khi được hỗ trợ.

| Vùng đánh giá | Lợi ích | Giới hạn |
|---|---|---|
| **On new code** | Tập trung bảo vệ thay đổi mới, tránh PR bị ngập bởi technical debt cũ | Issue cũ không tự được xử lý; new-code baseline phải tin cậy |
| **Overall code** | Nhìn toàn bộ nợ và xu hướng theo thời gian | Có thể làm mọi PR bị chặn bởi nợ đã tồn lâu năm nếu policy không thiết kế |
| **Riêng security hotspots** | Buộc review những điểm cần xem xét theo risk | Hotspot chưa review không tự bằng lỗ hổng confirmed |
| **Test/coverage và duplication** | Hỗ trợ đánh giá chất lượng và khả năng duy trì | Coverage cao không chứng minh authorization đúng hoặc không có injection |

Không nhất thiết một bộ gate phù hợp cả ứng dụng demo lẫn API xử lý PII. Cần chọn conditions theo **mức độ rủi ro, vòng đời sản phẩm và độ tin cậy của nguồn đo**.

### 10.2. Ví dụ clean-as-you-code

~~~text
Overall code:
  30 issues tồn đọng từ trước
  Có owner + priority + SLA trong backlog

New code của PR:
  2 findings cần review
  1 lỗi thực đã xác nhận

Gate hướng new code:
  tập trung ngăn lỗi mới đã xác nhận theo policy
  không xóa 30 issues cũ khỏi backlog
~~~

Điểm quan trọng là **nhận diện đúng nguyên nhân và mức độ chắc chắn**. Không gán một issue HIGH chỉ vì tên rule có chữ “security”; không loại lỗi cũ thực sự nguy hiểm khỏi release decision chỉ vì nó không thuộc new code.

### 10.3. Security hotspot khác vulnerability

Trong SonarQube, **security hotspot** là một điểm code cần được xem xét trong ngữ cảnh bảo mật; nó **không mặc nhiên có lỗ hổng**. Reviewer có thể phải đánh giá dữ liệu, guard, input, threat model và kết quả tương ứng.

| Kết quả | Câu hỏi phù hợp | Hành động |
|---|---|---|
| Vulnerability reported | Rule/model cho rằng có vấn đề bảo mật | Xác minh và sửa nếu đúng; xử lý theo priority |
| Security hotspot | Đoạn code cần security review | Đọc code, xác nhận rủi ro hoặc đánh dấu đã review đúng quy trình |
| Bug | Code có thể hoạt động không đúng | Đánh giá tác động; có thể ảnh hưởng bảo mật tùy ngữ cảnh |
| Code smell | Vấn đề maintainability/design | Không tự là lỗ hổng bảo mật |
| Coverage/duplication measure | Chỉ số chất lượng theo định nghĩa sản phẩm | Không thay thế evidence runtime |

Các nhãn, workflow issue và cách chất lượng được đo có thể thay đổi theo version/product. Cần hiểu **quy ước của bản đang dùng** trước khi chuyển mọi hotspot thành blocker bảo mật hoặc tự đóng khi không có scan result.

### 10.4. Tín hiệu an toàn của scan phải tách khỏi quality gate

~~~text
Scan HEALTH:
  Đúng project? Đúng branch/PR? Đúng commit?
  Đủ source/modules/rules? Java binaries hợp lệ?
  Report được xử lý xong? Có warning/error gì?

Quality GATE:
  Theo metric/condition được cấu hình,
  kết quả trong scope có đạt điều kiện không?
~~~

Nếu scanner **chỉ đọc 10% module** mà dashboard vẫn báo quality gate PASS, đó không phải bằng chứng toàn bộ mã mới đã được bảo vệ. Cần có **coverage health control độc lập** trong CI để so file/module/ruleset dự kiến với thực tế.

### 10.5. Pass không có nghĩa release tự động được phép

Một mô hình nhiều gate:

~~~mermaid
flowchart TD
    A[PR/build revision] --> B[Verify scope + scanner health]
    B --> C{Đủ và tin cậy?}
    C -->|Không| D[FAIL_SCAN/HOLD, sửa phạm vi hoặc build]
    C -->|Có| E[SonarQube issues + new code + quality gate]
    E --> F{Quality gate đạt?}
    F -->|Không| G[Triaging/sửa/ngoại lệ theo policy]
    F -->|Có| H[Kiểm tra Semgrep/CodeQL và test liên quan nếu required]
    H --> I[DAST/integration trên staging được phép]
    I --> J[Release decision theo risk và artifact]
~~~

Một **quality gate on new code** là một kiểm soát trong quy trình, không phải giấy chứng nhận toàn sản phẩm không còn vấn đề bảo mật. Khi cần xác nhận BOLA, session handling, SSRF hoặc policy runtime, phải bổ sung **test đúng mục tiêu**.

### 10.6. Scanner upload thành công chưa phải quality gate cuối

Trong một số cách tích hợp CI, scanner gửi kết quả lên server và phải chờ **background processing/quality gate decision**. Một tùy chọn thường gặp ở SonarScanner là:

~~~bash
# Dùng khi phiên bản scanner và tích hợp hiện tại hỗ trợ.
# Không thay thế việc kiểm tra dữ liệu scope/build.
sonar-scanner -Dsonar.qualitygate.wait=true
~~~

Tham số này là ví dụ về việc **đợi gate**, không phải phương pháp duy nhất ở mọi CI. Một số CI có integration nhận quyết định gate qua API/pipeline step. Kiểm tra quyền, timeout và hành vi khi server không trả status. **Không đánh đồng scanner process exit status với quality gate outcome** khi chưa kiểm tra chế độ chạy thực tế.

## 11. Quy trình cấu hình an toàn từ main tới PR và release

### 11.1. Bước 1 — Xác định product capabilities và scope bắt buộc

Trước khi viết pipeline, nhóm xác định:

~~~text
Product: SonarQube Server/Cloud + version và plan đã xác minh
Repository: reports-platform
Main branch: main
Expected production modules: report-api, report-core, report-db
Expected config: src/main/resources và security configs liên quan
Test roots: src/test/java và module integration tests
Required checks: build, scanner scope health, quality gate theo policy
Security owner: team-reports + DevSecOps reviewer
~~~

Nếu chưa xác minh branch/PR support, **đừng triển khai command dùng sonar.branch.name hoặc sonar.pullrequest.*** như một điều kiện bắt buộc. Có thể bắt đầu với **main analysis** chuẩn trong phạm vi được hỗ trợ.

### 11.2. Bước 2 — Tạo baseline trên main với scope tin cậy

1. Checkout đúng revision của main.
2. Build Java đủ modules và tests theo yêu cầu.
3. Chạy SonarQube analysis, ghi **project key, source path, modules, rule profile/version và commit**.
4. Kiểm tra dashboard issues, security hotspots và measures.
5. Xem effective scope; bảo đảm **ReportController, AccessPolicy, ReportRepository và application.yml** đã được phân tích theo những language/rules liên quan.
6. Chọn một new-code definition được bản sản phẩm hỗ trợ và phù hợp nhịp release.
7. Thiết lập/kiểm chứng quality gate theo chính sách; không lấy điều kiện mặc định làm policy của tổ chức nếu chưa review.

Đây là mốc **baseline đáng tin**, không có nghĩa mọi lỗi cũ đều đã được xác minh hoặc đã được sửa.

### 11.3. Bước 3 — Phân tích nhánh tính năng khi hỗ trợ

Giả sử nhánh **feature/report-filter** thay controller và repository:

~~~text
main @ c100:
  controller tìm kiếm cố định, repository có tham số SQL an toàn

feature @ c110:
  controller nhận filter mới, repository đổi cách xây SQL
~~~

Nếu có branch analysis, chạy trên đúng c110 và gắn branch metadata tương thích. Kiểm tra:

- Nhánh xuất hiện trong project ở đúng tên.
- Dữ liệu không ghi vào main snapshot.
- Expected modules vẫn được quét đủ.
- New-code baseline phù hợp policy.
- Các findings trên new code có thể được triage theo source/risk.

Nếu không có branch support, **không** giả tạo feature history trên main. Dùng tooling PR khác hoặc quyết định nâng plan theo nhu cầu và quản trị.

### 11.4. Bước 4 — Phân tích PR theo tính năng được cung cấp

Nếu môi trường cho phép PR analysis:

~~~text
PR key: 42
Source: feature/report-filter
Target: main
Head commit: c110
Base/reference context: theo cơ chế của sản phẩm/CI
~~~

Phân tích PR không cần biết tất cả các issue cũ phải được tạo lại thành comment. Chọn phản hồi có thể hành động:

| Issue liên quan | Cách hiển thị/triage |
|---|---|
| SQL concatenation mới ở dòng PR | Cảnh báo new code, xác minh input và sink |
| Vấn đề cũ ở repository không bị PR tác động | Theo dõi backlog, không quy sai tác giả PR |
| Security hotspot cần review ở code mới | Yêu cầu security review, chưa coi confirmed vulnerability |
| Rule mới phát hiện một mẫu ở code cũ | Ghi first observed after ruleset change, điều tra root cause |
| Issue source flow bắt đầu ở dòng mới nhưng sink ở mã cũ | Tạo liên kết đến source/sink và triage; không bịa diff line |

### 11.5. Bước 5 — Trước promote/deploy kiểm tra đúng artifact

~~~text
CI analysis:
  branch=main
  commit=c125
  quality gate=PASS

Staging deploy:
  build=b125 from c125
  authz regression tests=PASS

Production:
  currently b120 (không phải b125)
~~~

Không lấy analysis c125 để kết luận production b120 đã sửa lỗi. Nếu lỗi vẫn có trong bản production cũ, backlog theo **deployment/release** phải còn mở. Khi promote b125, cần kiểm tra artifact provenance, môi trường, cấu hình và tests riêng theo rủi ro.

### 11.6. Một file policy manifest tách bạch ba trục

~~~yaml
# MÔ HÌNH HỌC THUẬT, không phải sonar-project.properties.
project:
  key: training-reports-api
  repository: example/reports-api
  expected_modules: [report-api, report-core, report-db]
analysis:
  branch_or_pr_mode: "<SUPPORTED_MODE>"
  source_revision: "<COMMIT_SHA>"
  sources:
    - src/main/java
    - src/main/resources
  tests:
    - src/test/java
  source_exclusions: []
  coverage_exclusions: ["**/generated/**"]
new_code:
  definition_kind: "<SUPPORTED_DEFINITION>"
  reference: "<APPROVED_BASELINE>"
quality_gate:
  version: "<GATE_VERSION>"
  required_before_main_merge: true
scan_health:
  verify_effective_scope: true
  verify_expected_modules: true
  verify_background_processing: true
  missing_evidence_is_not_pass: true
security:
  no_secrets_in_untrusted_pr_job: true
  keep_original_alert_references: true
~~~

Không được paste manifest vào sonar-project.properties và mong scanner hiểu. Các tên field ở đây dùng để **ghi rõ một quyết định kiến trúc**; phần triển khai thật phải chuyển vào SonarQube UI, scanner properties và CI runner tương ứng.

## 12. Giải quyết các sự cố thường gặp

### 12.1. Quality gate xanh nhưng không thấy lỗ hổng đã biết

Khả năng:

- File/nhóm file chứa lỗi nằm ngoài **sonar.sources**.
- **sonar.exclusions** hoặc UI exclusion loại cả thư mục.
- Branch/PR context sai; scan đã chạy trên commit khác.
- Quality profile không có rule nhận diện mẫu đó.
- Language analyzer không xử lý loại file hoặc file bị skip.
- Java bytecode/build bị thiếu; scan partial/failure.
- Lỗi nằm trong **overall code** nhưng quality gate chỉ áp trên new code.
- Vấn đề là lỗi business logic cần integration/DAST, không phải rule SonarQube có thể nhận diện.

Hành động: so expected scope với indexed files, kiểm tra effective settings, build logs, revision, quality profile và new-code definition. **Không sửa lỗi bằng cách tăng bừa severity của các rule không liên quan.**

### 12.2. Phân tích branch báo lỗi hoặc không xuất hiện

Kiểm tra:

1. Edition/plan/version có **branch analysis** không.
2. Pipeline có truyền tham số nhánh hợp lệ hoặc CI autodetection đúng không.
3. Project key và token có đúng quyền không.
4. Checkout đang ở SHA của nhánh mong muốn không.
5. Có nhầm lẫn giữa **sonar.branch.name** và **sonar.pullrequest.*** không.
6. Nhánh đã được tạo/hiển thị ở product hay đang ở chế độ không được hỗ trợ.

Không “khắc phục” bằng cách bỏ branch parameter và ghi kết quả feature vào main, vì làm như vậy có thể khiến main history sai.

### 12.3. PR không hiện decoration dù scanner báo success

Điều cần kiểm:

- PR support và entitlement thực tế.
- VCS/CI integration và repository binding.
- PR key, target branch và source branch đúng.
- Token/quyền của publisher và event (đặc biệt PR từ fork).
- Report đã được server xử lý tới trạng thái cuối chưa.
- Source paths và commit có đúng PR hiện tại không.
- Issue có thuộc new-code/PR context theo cơ chế đang dùng không.

Nếu một điều kiện không đạt, có thể dùng report hoặc check summary có link thay thế, nhưng **không tự tuyên bố PR analysis native đã chạy thành công**.

### 12.4. New-code metrics thay đổi dù code không sửa

Kiểm tra:

- Reference branch có thay đổi hoặc tiến thêm commit không.
- Sonar projectVersion có thay đổi làm mốc previous version bị dịch không.
- Number-of-days window có dịch theo thời gian không.
- Quality profile hoặc analyzer version có bổ sung rule không.
- Code mới có bị reclassified do SCM metadata không đầy đủ không.
- Exclusions, coverage imports hoặc source scope có thay đổi không.
- Hệ thống có được migrate/upgrade giữa hai lần analysis không.

Một số biến động không chứng minh developer tạo thêm lỗ hổng. Muốn so xu hướng đáng tin, giữ metadata của **cùng scope, cùng cách tính new code và cùng revision/branch context**.

### 12.5. Scanner báo thành công nhưng thiếu Java source

Một lỗi điển hình:

~~~text
Build step:
  mvn package executed in module report-api only

Analysis expected:
  report-api + report-core + report-db

Observed:
  report-core and report-db not analyzed
~~~

Kết luận đúng: **PARTIAL_COVERAGE** hoặc **FAIL_SCAN** nếu policy yêu cầu cả ba module. Kết luận sai: “Scanner ran successfully, no issues in report-db.”

Sửa command/build reactor, bytecode/module configuration, kiểm tra effective properties, quét lại và ghi rõ module coverage. Nếu một module thật sự không liên quan, cần có **quyết định scope được review**, không tự exclude từ thông báo lỗi.

### 12.6. Coverage giảm hoặc tăng đột ngột

Một số nguyên nhân:

- Đổi test scope.
- Báo cáo coverage từ JaCoCo hoặc công cụ tương tự không được import.
- Build job bỏ test.
- sonar.coverage.exclusions thay đổi denominator.
- Added/generated files và source roots đổi.
- New-code baseline thay đổi.
- Tests fail nhưng scanner vẫn được chạy.

Với mỗi tình huống, phân biệt **thay đổi test thực**, **thay đổi phép đo** và **thay đổi phạm vi**. Tỷ lệ coverage tăng do loại file khỏi denominator không phải bằng chứng có thêm test.

### 12.7. Security hotspot đã được review nhưng vẫn còn concern

Một hotspot được người dùng đánh dấu đã review không chứng minh code được bảo vệ đúng cách. Nếu review tìm ra rủi ro, cần tạo/duy trì issue và hành động xử lý tương ứng theo quy trình sản phẩm và tổ chức.

Ví dụ: Một controller dùng ID từ request. Hotspot/review về quyền truy cập phải xem **AccessPolicy, principal, object owner, tenant mapping và ca test âm**. Không chỉ dựa vào lời mô tả “endpoint có auth” để coi quyền object chắc chắn đúng.

### 12.8. Không có issues khi rule mới được bật

Không nên chỉ nhìn số issue:

1. Đã áp đúng **quality profile** cho đúng language và branch/project chưa?
2. Rule có còn hoạt động và được analyzer bản hiện tại hỗ trợ không?
3. Source có chứa mẫu fixture dương để xác nhận rule đúng không?
4. Exclusion có bỏ file fixture hoặc source liên quan không?
5. Kết quả/analysis background task đã hoàn tất chưa?
6. Có suppression/review hoặc baseline khiến issue không nằm trong view hiện tại không?

Một **fixture expected finding** là cách đơn giản kiểm tra pipeline đang phát hiện đúng vấn đề, không cần quét hệ thống ngoài phạm vi.

## 13. Bảo vệ CI khi cấu hình phạm vi, nhánh và new code

### 13.1. Ai được sửa những cấu hình nào?

| Đối tượng | Rủi ro | Kiểm soát gợi ý |
|---|---|---|
| sonar.sources/sonar.exclusions | Bỏ mã nguy hiểm khỏi phân tích | Review bởi owner bảo mật khi phạm vi giảm |
| New-code definition | Đổi baseline, làm số new issues thay đổi | Change review, ghi policy/analysis history |
| Quality profile | Tắt rule quan trọng | Quản trị quyền và review rule changes |
| Quality gate | Đổi ngưỡng chặn | Owner/approval, audit và kiểm thử gate |
| Branch/PR parameters | Ghi nhầm kết quả sang project/branch | CI metadata từ nguồn tin cậy |
| Build configuration | Không extract đủ source hoặc chạy code PR nguy hiểm | Build integrity và runner isolation |
| Scanner tokens | Leak credentials hoặc publish giả kết quả | Secret store, quyền tối thiểu, không đưa vào untrusted job |
| Coverage reports | Dữ liệu coverage sai hoặc thiếu | Validate report đúng revision/module |

**Fail-closed gate không hiệu quả nếu PR có thể tự đổi exclusions và báo cáo số issue bằng không.** Cần kiểm soát tính toàn vẹn của config và nguồn dữ liệu.

### 13.2. Tách scan health khỏi quality gate

~~~text
SCAN HEALTH CHECK:
  scanner executed
  correct project + branch/PR + revision
  expected modules/files/config indexed
  required rules/profile available
  Java build/bytecode valid
  analysis processed to completion

SONARQUBE QUALITY GATE:
  measures/issues đạt conditions theo policy

RELEASE SECURITY CHECK:
  risk-based SAST/DAST/integration requirements
  vulnerability triage
  artifact/deployment provenance
  exception/approval if allowed
~~~

Khi scanner lỗi và không đủ evidence, **không ghi PASS_SECURITY**. Với môi trường dev và kiểm tra optional, policy có thể **ALLOW_WITH_WARNING** với hạn xác minh; trước release có required gate không đạt thì **HOLD** trừ ngoại lệ hợp lệ theo thẩm quyền. Không dùng việc sửa một checkbox trong UI để biến mọi ngoại lệ thành mặc định.

### 13.3. Một model CI trung lập nền tảng

~~~yaml
# MÔ HÌNH MINH HỌA, KHÔNG PHẢI workflow chạy trực tiếp.
event: pull_request
inputs:
  expected_repository: example/reports-api
  expected_commit: "<HEAD_SHA>"
  expected_branch_or_pr_context: "<VERIFIED_SUPPORTED_CONTEXT>"
steps:
  - checkout_source_at_expected_revision
  - build_expected_modules
  - collect_test_and_coverage_reports
  - run_sonar_scanner_with_trusted_config
  - verify_scanner_upload_and_background_processing
  - validate_project_branch_scope_and_profiles
  - read_quality_gate_result
  - correlate_sast_findings_with_other_evidence
  - publish_result_without_leaking_secrets
  - enforce_organization_merge_policy
on_invalid_scan: HOLD_IF_REQUIRED
on_confirmed_security_violation: FOLLOW_RISK_POLICY
~~~

Trong CI thật, tên bước, cú pháp cấu hình và quyền dùng token phải thay bằng tích hợp được hỗ trợ và kiểm chứng. Không có schema YAML chung nào được SonarQube/GitHub/GitLab tự hiểu từ ví dụ này.

### 13.4. Không biến scanner thành cổng giả

Một pipeline sai:

~~~text
Build module report-api PASS
Scanner chỉ quét report-api và bỏ report-core
Quality gate PASS vì không có issues mới trong phần đã đọc
CI chuyển production
~~~

Một pipeline đáng tin hơn:

~~~text
Expected modules: report-api, report-core, report-db
Actual indexed modules: report-api only
Scan health: FAIL_COVERAGE
Release decision: HOLD
Next action: sửa Maven reactor/scanner context, chạy lại
~~~

Nhóm cần **kiểm thử tình huống thiếu module**, không chỉ test khi scanner hoạt động bình thường. Không để một run thiếu dữ liệu tạo trạng thái “mọi thứ an toàn”.

## 14. Bài thực hành tổng hợp: scope, nhánh và mã mới

### 14.1. Phòng lab và điều kiện thực hiện

Bài tập dùng **dữ liệu giả lập** cho một hệ thống reports-api gồm ba module. Nếu SonarQube của bạn không có branch/PR analysis, hãy **làm phần thiết kế và đọc report mô phỏng**, không cố sử dụng tính năng không được hỗ trợ.

~~~text
Project: training-reports-api
Main branch: main
Expected modules:
  - report-api
  - report-core
  - report-db
Expected config:
  - report-api/src/main/resources/application.yml
Expected test roots:
  - từng module có src/test/java theo build model
Code revision:
  main = c100
  feature/report-filter = c110
Security-sensitive files:
  report-api/.../ReportController.java
  report-core/.../AccessPolicy.java
  report-db/.../ReportRepository.java
~~~

Yêu cầu an toàn: **không đưa token vào file Git**, không chạy scanner lên project không có quyền, không dùng active DAST lên API production. Chỉ coi report là PASS khi hiểu **scope và analyzer state**.

### 14.2. Nhiệm vụ A — Phân biệt ba lớp cấu hình

Với từng yêu cầu, chỉ ra nó thuộc **source scope**, **branch/PR context** hay **new-code definition**:

| Yêu cầu | Trục cấu hình cần xác định |
|---|---|
| SonarQube không nên đọc thư mục vendor | ? |
| Phân tích feature/report-filter nhưng không ghi đè main | ? |
| Quality gate chỉ đánh giá issues thuộc phần code mới theo chính sách | ? |
| Gắn report vào pull request số 42 | ? |
| Tính new code so với release/1.x thay vì main | ? |
| Đảm bảo AccessPolicy.java được phân tích | ? |
| Chỉ bỏ generated DTO khỏi phép tính coverage | ? |

Sau khi phân loại, giải thích vì sao một thay đổi chỉ ở **sonar.exclusions** không thể thay thế cấu hình PR base/target, và vì sao đổi reference branch không làm scanner tự đọc thêm file đã bị exclude.

### 14.3. Nhiệm vụ B — Kiểm tra một cấu hình sai

Cho cấu hình minh họa:

~~~properties
sonar.projectKey=training-reports-api
sonar.sources=report-api/src/main/java
sonar.tests=report-api/src/test/java
sonar.exclusions=**/security/**,**/repository/**
sonar.coverage.exclusions=**/generated/**
~~~

Dự án thực tế cần phân tích ba module và cả cấu hình resources. Hãy trả lời:

1. Những file/module nào có thể bị bỏ sót?
2. Exclusion nào nguy hiểm nhất đối với security findings?
3. Vì sao loại **generated** khỏi coverage khác với loại khỏi analysis?
4. Hãy đề xuất cách cấu hình/phương án build để đủ cả ba module.
5. Cần xem dữ liệu nào trong scanner logs hoặc server mới xác nhận đã sửa?

Không chỉ đổi một chuỗi path; phải nói rõ **build reactor, code index, Java binaries, rule profile và effective settings**.

### 14.4. Nhiệm vụ C — Chọn cách chạy theo product capabilities

Có hai hệ thống giả:

~~~text
System A:
  Branch analysis = verified supported
  PR analysis = verified supported
  VCS decoration = configured

System B:
  Branch analysis = not available
  PR analysis = not available
  Main analysis = available
~~~

Hãy thiết kế workflow cho **feature branch, PR và main** ở A và B. Với B, liệu có được truyền sonar.pullrequest.key=42 và mong xuất hiện PR dashboard không? Có nên upload scan feature vào main project key như thể đó là main không? Đề xuất một phương án tạo PR feedback thay thế mà không làm sai lịch sử SonarQube.

### 14.5. Nhiệm vụ D — Đọc hai lệnh scanner

Giả sử tính năng branch/PR được hỗ trợ. Hai lệnh:

~~~bash
# Lệnh 1: branch context.
sonar-scanner -Dsonar.projectKey=training-reports-api \
  -Dsonar.branch.name=feature/report-filter

# Lệnh 2: PR context.
sonar-scanner -Dsonar.projectKey=training-reports-api \
  -Dsonar.pullrequest.key=42 \
  -Dsonar.pullrequest.branch=feature/report-filter \
  -Dsonar.pullrequest.base=main
~~~

Hãy phân tích **khác biệt về identity, baseline và nơi xem kết quả**. Khi scanner chạy trong detached HEAD của main c100 nhưng bạn truyền branch name feature/report-filter, kết quả có đúng không? Cần xác minh gì trong checkout?

### 14.6. Nhiệm vụ E — Phân biệt các định nghĩa new code

Cho ba cách quan sát giả định:

~~~text
Definition A: Reference branch main.
Definition B: Previous version 1.4.
Definition C: Number of days = 30.

Một bug xuất hiện ở source từ c90, chưa từng được sửa.
PR hiện tại chỉ đổi một file tài liệu.
Rule/security quality profile được cập nhật hôm nay.
~~~

Hãy giải thích:

1. Bug có thể xuất hiện lần đầu trong report sau rule update, có phải do PR tạo ra?
2. Nếu cửa sổ 30 ngày dịch chuyển làm bug không còn được tính new code, nó có được sửa không?
3. Nếu đổi reference branch sang release/1.x, vì sao số new issues có thể thay đổi?
4. Nếu projectVersion bị tăng ở mỗi pipeline run, mô hình previous version bị ảnh hưởng thế nào?
5. Khi muốn so kết quả có ý nghĩa, cần pin những yếu tố nào ngoài commit?

### 14.7. Nhiệm vụ F — Security hotspot và vulnerability

SonarQube đánh dấu một security hotspot ở controller mới dùng ID từ request. Product owner cho biết endpoint phải:

- Cho **MEMBER_A** đọc báo cáo RPT-A do A sở hữu.
- Không cho **MEMBER_B** đọc RPT-A nếu chưa được chia sẻ.
- Không trả dữ liệu riêng của tenant T1 cho tenant T2.

Hãy viết các câu hỏi security review cần có, nêu **test dương/âm** và giải thích:

- Vì sao security hotspot chưa phải confirmed BOLA?
- Vì sao chỉ có HTTP 403 do gateway/WAF không chứng minh service có check owner?
- Khi nào cần Semgrep/CodeQL hoặc integration/DAST để có bằng chứng bổ sung?
- Khi nào kết quả phải ghi BLOCKED_AUTH/INCONCLUSIVE thay vì PASS?

### 14.8. Nhiệm vụ G — Tính coverage trong mô hình đơn giản

Xét số liệu **giả định**:

| Vùng | Dòng được tính trong ví dụ | Dòng có coverage |
|---|---:|---:|
| API + Security | 150 | 120 |
| Core + DB | 250 | 200 |
| Generated DTO | 100 | 0 |

Tính:

1. Tỷ lệ coverage mô phỏng nếu cả ba vùng đều nằm trong denominator.
2. Tỷ lệ mô phỏng nếu generated DTO được loại **chỉ khỏi coverage**.
3. Số lượng test mới đã được thêm vào giữa hai phép tính là bao nhiêu?
4. Có thể tuyên bố security coverage tốt hơn vì tỷ lệ tăng không?
5. Nếu generated DTO có SQL/query logic được chạy trong runtime, có hợp lý khi exclude **khỏi mọi phân tích** chỉ vì nó được sinh tự động không?

**Lưu ý:** Dữ liệu này chỉ minh họa thay đổi mẫu số, không tái tạo công thức SonarQube coverage/condition coverage thực tế.

### 14.9. Nhiệm vụ H — Phân tích hai lần scan

~~~text
Run R1:
  revision=c110
  target=feature/report-filter
  scope=3 modules + resources
  new-code reference=main
  vulnerabilities on new code=1
  quality gate=FAIL

Run R2:
  revision=c110 (không đổi)
  target=feature/report-filter
  scope=report-api only
  new-code reference=release/1.x
  vulnerabilities on new code=0
  quality gate=PASS
~~~

Hãy trả lời:

- R2 có chứng minh một vulnerability đã được fix không?
- Hai thay đổi metadata nào làm so sánh R1/R2 thiếu tương đồng?
- Điều gì cần được khôi phục để so kết quả công bằng?
- Gate scan health có nên PASS cho R2 theo policy “3 modules + resources” không?
- Nếu code/branch không đổi nhưng quality profile đổi, còn cần lưu trường nào để audit?

### 14.10. Nhiệm vụ I — Chính sách CI và quyền từ fork

PR từ fork muốn:

1. Sửa pom.xml và code Java.
2. Chạy build Maven để scanner đọc bytecode.
3. Publish SonarQube analysis bằng token có quyền.
4. Gắn kết quả lên PR.

Hãy thiết kế ranh giới:

- Job nào có thể **thực thi code PR**?
- Job nào được dùng **secrets** và cần quyền gì?
- Scanner tokens có thể bị đọc bởi script/plugin của PR hay không?
- Nếu integration PR không được plan hỗ trợ, hành động nào hợp lý?
- Cần làm gì để ngăn tác giả PR tự sửa sonar.exclusions làm giảm coverage rồi báo gate xanh?

### 14.11. Nhiệm vụ J — Chọn bước xử lý sự cố

Ghép từng triệu chứng với hành động ưu tiên:

| Triệu chứng | Hành động cần chọn |
|---|---|
| S1: Project report có quality gate PASS nhưng AccessPolicy.java không index | ? |
| S2: PR #42 không có decoration, analysis thành công | ? |
| S3: Issues trên new code giảm từ 10 xuống 0 dù code không đổi | ? |
| S4: Java scanner lỗi thiếu binaries | ? |
| S5: Branch feature làm dashboard main đổi toàn bộ | ? |
| S6: Coverage tăng từ 60 lên 90% sau khi exclude cả thư mục lớn | ? |
| S7: Hotspot đã được marked reviewed nhưng authz fixture fail | ? |
| S8: CI job upload report thành công nhưng server đang xử lý | ? |

Với mỗi dòng, ghi tình trạng **PASS / FAIL_SCAN / NEEDS_REVIEW / NEEDS_GATE_RESULT** tương ứng, không dựa vào màu UI đơn thuần.

## 15. Gợi ý đáp án bài thực hành

### A — Phân biệt source scope, branch/PR và new code

| Yêu cầu | Trục chính |
|---|---|
| Bỏ vendor code | **Source scope** (được phép exclude sau review) |
| Feature branch không ghi main | **Branch analysis context** |
| Quality gate trên code mới | **New-code definition + quality gate conditions** |
| Report của PR #42 | **PR analysis context** |
| So code mới với release/1.x | **New-code reference**, nếu được hỗ trợ |
| AccessPolicy.java nằm trong phân tích | **Source scope và file index** |
| Generated DTO chỉ không tính coverage | **Coverage exclusions**, không phải source exclusions |

Đổi **sonar.exclusions** không xác định nhánh/PR đích. Đổi reference branch chỉ đổi mốc so sánh, không làm scanner tự thêm file đã bị loại. Phải kiểm chứng ba trục độc lập.

### B — Sửa scope

Cấu hình chỉ trỏ report-api/src/main/java nên có thể bỏ **report-core, report-db và resources**, kể cả AccessPolicy/ReportRepository/application.yml. Exclude **security** và **repository** loại trực tiếp những file quan trọng đối với authorization/SQL findings.

Hướng hợp lý với Maven multi-module: chạy build và scanner từ parent reactor phù hợp, dựa vào build model nếu có thể; nếu dùng CLI độc lập phải cấu hình từng source/test root và Java binaries chính xác cho **cả ba module**, bao gồm resources. Không có một chuỗi sonar.sources chung được đảm bảo đúng cho mọi cấu trúc; hãy kiểm tra **actual indexed files**, scanner logs, profiles và effective settings trước khi gọi PASS.

**sonar.coverage.exclusions=** chỉ tác động đến cách tính coverage cho matched files, không đồng nghĩa bỏ chúng khỏi mọi rule khác.

### C — Hai hệ thống có khả năng khác nhau

**System A:** Có thể dùng branch analysis cho feature, PR analysis với đúng PR key/branch/base, và main analysis trên main; branch/PR context phải phù hợp checkout và VCS integration.

**System B:** Chỉ dùng chức năng SonarQube main analysis đã được chứng minh; dùng Semgrep/CodeQL, test và báo cáo PR trên công cụ được hỗ trợ để phản hồi sớm. **Không** truyền tham số PR unsupported rồi mong tạo dashboard; cũng không chạy feature checkout như main, vì gây sai lệch issue history/baseline.

### D — Đọc hai lệnh

Lệnh 1 gắn kết quả cho **feature branch**. Lệnh 2 gắn ngữ cảnh **PR #42 hướng tới main**. Chúng không tương đương về identity và new-code comparison. Truyền tên feature nhưng source checkout thật ở **main c100** là metadata sai; cần xác minh **Git SHA/checkout, branch/ref, project key, effective scanner parameters, CI autodetection và logs**.

### E — Mốc mã mới

1. Rule update có thể tạo **first-observed issue** trên code cũ; PR chỉ đổi tài liệu chưa chứng minh đã tạo bug.
2. Ra khỏi cửa sổ 30 ngày **không phải đã fix**; issue vẫn có thể nằm overall code.
3. Đổi reference branch làm quan hệ khác biệt code giữa branch hiện tại và baseline đổi.
4. Tăng projectVersion sau mỗi run có thể làm mất ý nghĩa mốc release/previous version.
5. Cần lưu **scope, tool/analyzer version, quality profile, new-code definition, baseline branch/version, SCM metadata và project/branch context**.

### F — Security hotspot

Hotspot chỉ yêu cầu review. Cần kiểm tra **principal, owner/tenant guard ở controller/service/filter, policy sharing, đường gọi, host/build và fixture**. Ca dương: MEMBER_A đọc RPT-A được phép. Ca âm: MEMBER_B hoặc user tenant T2 không đọc được dữ liệu RPT-A. Một response 403 từ WAF có thể chặn trước object-level authorization; cần biết **lớp bảo vệ nào được xác minh**.

SAST/Semgrep/CodeQL giúp đọc guard/flow; integration/API test trên fixture xác định hành vi. Nếu không có token test hoặc fixture bị mất, ghi **BLOCKED_AUTH/INCONCLUSIVE**, không tuyên bố API an toàn.

### G — Phép tính coverage minh họa

Tổng số dòng giả định = 150 + 250 + 100 = **500**. Được bao phủ = 120 + 200 + 0 = **320**. Tỷ lệ mô phỏng = **320/500 = 64%**.

Nếu chỉ loại generated DTO khỏi denominator: **320/(150+250) = 320/400 = 80%**. Giữa hai phép tính **không có test nào được thêm**. Không được nói security coverage tốt hơn chỉ vì tỷ lệ tăng 16 điểm phần trăm; cần xem coverage thật và phạm vi security logic. Code sinh chạy runtime có thể vẫn cần security analysis/kiểm soát ở nguồn sinh.

### H — Hai run với scope/baseline khác nhau

R2 **không chứng minh** vulnerability đã sửa vì commit giữ nguyên, còn **scope** bị giảm từ ba module xuống một và **reference branch** đổi từ main sang release/1.x. R2 phải **FAIL_COVERAGE** theo policy yêu cầu ba module. Muốn so công bằng, khôi phục scope/ruleset/quality profile và new-code definition tương đương, giữ đúng commit, branch và scanner version. Nếu profile cũng đổi, lưu profile ID/version, rule set và thời điểm thay đổi.

### I — Trust boundary trong CI

Mã PR có thể chạy khi Maven thực thi **plugin, script, dependency setup hoặc test**. Job ấy phải có **quyền thấp và không có deploy/analysis token nhạy cảm không cần thiết**. Khi cần publish SonarQube analysis, phải thiết kế cách xử lý trust boundary được phê duyệt, tránh kết hợp build PR không tin cậy với token có quyền rộng.

Nếu không hỗ trợ PR-native integration, không tự kích hoạt như thể được hỗ trợ. Policy/exclusions phải được bảo vệ từ nguồn tin cậy, có review và một kiểm tra **expected vs actual scope**. Trusted publisher chỉ xử lý report đã validate, không chạy script được nhúng trong artifact không tin cậy.

### J — Chẩn đoán sự cố

| Ca | Kết luận/hành động ưu tiên |
|---|---|
| S1 | **FAIL_SCAN/FAIL_COVERAGE:** xác minh và bổ sung AccessPolicy.java vào indexed scope; gate xanh chưa đủ |
| S2 | **NEEDS_REVIEW:** kiểm tra entitlement, VCS integration, PR metadata, permissions và mapping; issue có thể vẫn ở dashboard |
| S3 | **NEEDS_REVIEW:** xem new-code definition, baseline, rule profile, SCM và exclusions; chưa kết luận fix |
| S4 | **FAIL_SCAN:** build bytecode đúng module, chỉnh sonar.java.binaries và quét lại |
| S5 | **NEEDS_REVIEW + nguy cơ metadata corruption:** xác minh branch support/parameter; khôi phục main analysis hợp lệ |
| S6 | **NEEDS_REVIEW:** denominator tăng giả; xem coverage exclusions, không coi có thêm test |
| S7 | **FAIL_SECURITY/NEEDS_REVIEW tùy policy:** fixture fail cho thấy quyền cần xử lý, trạng thái hotspot review không phủ định |
| S8 | **NEEDS_GATE_RESULT:** phải đợi kết quả background processing/quality gate trước khi quyết định merge/release nếu required |

### Tiêu chí hoàn thành

Người học đạt yêu cầu khi:

- Xác định riêng **source scope**, **branch/PR context** và **new-code baseline** cho từng tình huống.
- Không tự nhận branch/PR support khi product edition/plan/version chưa được xác minh.
- Biết tìm **effective analysis scope** và phát hiện file/module quan trọng bị bỏ sót.
- Phân biệt sonar.exclusions với coverage/duplication exclusions.
- Hiểu một issue biến khỏi **new code** chưa chắc đã được sửa.
- Không coi security hotspot chưa review là confirmed vulnerability.
- Phân biệt scanner upload thành công với **quality gate đã xử lý xong**.
- Biết bảo vệ secrets, trusted policy và PR build có mã không tin cậy.
- Đưa ra kế hoạch test SAST/DAST/integration đúng phạm vi cho lỗi phân quyền.

## 16. Checklist cấu hình SonarQube theo môi trường

### Kiểm tra quyền và product capabilities

- [ ] Đã ghi SonarQube Server/Cloud, phiên bản, edition/plan và analyzer/scanner version.
- [ ] Đã xác nhận branch analysis và PR analysis **có thực sự được hỗ trợ**.
- [ ] Nếu không có PR support, không ép scanner truyền tham số unsupported.
- [ ] Không quét feature như main để “giả” branch analysis.
- [ ] VCS integration, repo binding và quyền PR decoration đã được kiểm tra khi cần.

### Kiểm tra phạm vi file và build

- [ ] Đã liệt kê source roots, test roots, module production và cấu hình bảo mật.
- [ ] Đã kiểm tra các file auth/filter/service/repository quan trọng được index.
- [ ] Các thuộc tính sonar.sources/sonar.tests đúng với project base và build tool.
- [ ] Exclusion glob được review trên **tập file thực** trước khi áp dụng.
- [ ] Không dùng source exclusions để che cảnh báo hoặc làm đẹp metrics.
- [ ] Coverage exclusions và duplication exclusions chỉ thay đổi phép đo tương ứng.
- [ ] Java bytecode/binaries được build và mapping đúng module.
- [ ] Scanner logs không có parse/build warning làm mất coverage bắt buộc.
- [ ] Có expected-vs-actual scope check cho các module quan trọng.

### Kiểm tra branch và new-code baseline

- [ ] Scanner checkout đúng revision, không chỉ mang branch name.
- [ ] Branch mode và PR mode không bị truyền lẫn trong cùng analysis.
- [ ] Main branch phía SonarQube được xác định chính xác.
- [ ] Reference branch tồn tại và được phân tích phù hợp khi sử dụng.
- [ ] Project/version/date baseline có ý nghĩa theo policy và product support.
- [ ] Những thay đổi new-code definition được review và lưu audit.
- [ ] SCM history/blame đủ cho việc tính new code; shallow checkout được xem xét.
- [ ] Không suy bug đã fix chỉ vì ra khỏi cửa sổ “new code”.

### Kiểm tra quality gate và security

- [ ] Đã tách scan-health gate khỏi SonarQube quality gate.
- [ ] Quality profile/ruleset được kiểm chứng, không bị PR tự vô hiệu hóa.
- [ ] Quality gate conditions được thống nhất theo risk policy.
- [ ] Security hotspot có security reviewer và quy trình đánh giá.
- [ ] Backlog overall code có owner/priority/SLA, không bị ẩn vì clean-as-you-code.
- [ ] CI chờ hoặc truy xuất **quality gate result cuối cùng** nếu gate là required.
- [ ] Không báo PASS khi scanner lỗi, thiếu module hoặc chưa xử lý background task.
- [ ] Không dùng scanner token/deploy secret trong job chạy code PR chưa tin cậy.
- [ ] Runtime DAST/integration chỉ được chạy trong phạm vi được cấp với dữ liệu giả.
- [ ] Có fixture dương/âm để phát hiện việc scanner/rule/branch bị cấu hình sai.

## 17. Bảng quyết định nhanh

| Vấn đề quan sát | Không nên làm | Nên làm |
|---|---|---|
| Muốn không quét generated code trong coverage | Exclude cả khỏi source analysis theo phản xạ | Xem sonar.coverage.exclusions và chính sách security scope |
| PR không hiện trong SonarQube | Ghi feature branch vào main | Xác minh product support/VCS integration |
| New-code issues giảm sau đổi baseline | Gọi đó là đã fix | So lại baseline, scope và revision |
| Branch analysis bị từ chối | Giả lập bằng tham số không được hỗ trợ | Dùng workflow được hỗ trợ hoặc phương án PR feedback khác |
| Security hotspot xuất hiện | Tự gọi confirmed vulnerability | Review code, dữ liệu, guard và test |
| Scanner upload báo thành công | Chuyển release ngay | Xác nhận kết quả xử lý và quality gate |
| Quality gate PASS nhưng thiếu modules | Công bố toàn hệ thống an toàn | FAIL_COVERAGE và khắc phục scanner/build scope |
| Coverage tăng sau khi exclude files | Báo có thêm test | Phân tích numerator/denominator và source exclusions |
| PR từ fork muốn scanner token | Đưa secret vào untrusted build job | Tách trust boundary, giảm quyền và bảo vệ publisher |

## Tổng kết

**“Cấu hình phạm vi mã nguồn, nhánh và phần mã mới theo khả năng hỗ trợ”** là bài toán giữ đúng **ba tọa độ của một lần phân tích SonarQube**: *file/module nào được đọc*, *kết quả thuộc branch/PR/revision nào*, và *phần nào được coi là new code so với baseline nào*. Nếu một trong ba sai, số issue giảm hoặc quality gate màu xanh có thể là tín hiệu giả.

Trong thực hành, các thuộc tính **sonar.sources / sonar.tests / inclusions / exclusions** điều khiển phạm vi phân tích; **sonar.coverage.exclusions** và **sonar.cpd.exclusions** điều chỉnh những phép đo khác, không tự loại toàn bộ security analysis. **Branch/PR analysis** và những kiểu **new-code definition** cần được xác minh theo **SonarQube Server/Cloud, phiên bản, edition/plan và khả năng tích hợp**. Một reference branch hoặc khoảng thời gian mới không thay thế việc scan đầy đủ module, cũng không chứng minh technical debt cũ đã được sửa.

Đối với **DEVSECOPS_SAST_DAST**, SonarQube giúp tạo chất lượng và tín hiệu mã nguồn cùng Semgrep/CodeQL, còn **OWASP ZAP** và các integration tests được cấp phép bổ sung bằng chứng runtime. Hãy lưu đúng **code revision, phạm vi source, build/analyzer version, branch/PR context, baseline, quality profile và trạng thái xử lý gate**; triage security hotspots và vulnerabilities theo ngữ cảnh; bảo vệ CI tokens, và theo dõi backlog ngoài new code. Cấu hình tốt không phải cách làm dashboard ít cảnh báo nhất, mà là cách bảo đảm **kết quả đúng phạm vi, đúng nhánh, đúng mốc so sánh và có thể kiểm toán**.
