# Tổ chức kiểm tra nhiều mô-đun và tổng hợp báo cáo

## 1. Vì sao dự án Java nhiều mô-đun cần cách kiểm tra riêng?

Một ứng dụng Java có thể được chia thành nhiều mô-đun để tách trách nhiệm, quản lý phụ thuộc và hỗ trợ nhiều nhóm phát triển. Ví dụ, một hệ thống thương mại điện tử có thể gồm các mô-đun API, nghiệp vụ đơn hàng, thanh toán, danh mục, xác thực và thư viện dùng chung.

Mỗi mô-đun có thể có source, test, dependency và cấu hình build riêng. Nếu CI chỉ chạy kiểm tra ở thư mục gốc mà không hiểu cấu trúc build, một số module có thể không được build/test, báo cáo coverage có thể bị thiếu hoặc scanner có thể phân tích trùng phạm vi.

Tổ chức kiểm tra đa mô-đun cần giải quyết bốn câu hỏi:

1. **Mô-đun nào thuộc cùng một đơn vị build và phân tích?**
2. **Test và scanner chạy ở đâu để bao phủ đúng các mô-đun?**
3. **Báo cáo riêng của từng mô-đun được tổng hợp như thế nào?**
4. **Làm sao bảo đảm kết quả tổng hợp gắn với đúng commit và không đếm thiếu hoặc đếm trùng?**

Mục tiêu là có một quy trình nhất quán: build đúng dependency graph, chạy test cho các module cần kiểm tra, thu thập báo cáo có thể ánh xạ về source, thực hiện phân tích trong phạm vi được chọn và đánh giá quality gate trên kết quả đầy đủ.

## 2. Hiểu cấu trúc dự án Java nhiều mô-đun

### 2.1. Multi-module trong Maven

Maven thường dùng một project cha có packaging là POM để khai báo các module trong reactor build. Mỗi module có thể có POM riêng, source, test và dependency.

Cấu trúc minh họa:

~~~text
commerce-platform/
  pom.xml
  common/
    pom.xml
    src/main/java/
    src/test/java/
  catalog/
    pom.xml
    src/main/java/
    src/test/java/
  order/
    pom.xml
    src/main/java/
    src/test/java/
  payment/
    pom.xml
    src/main/java/
    src/test/java/
  integration-tests/
    pom.xml
    src/test/java/
~~~

POM gốc có thể khai báo các module trong phần modules. Maven reactor xác định thứ tự build dựa trên quan hệ phụ thuộc giữa các project, không chỉ dựa vào thứ tự thư mục.

Cần phân biệt:

- **Parent POM:** cung cấp cấu hình, dependency management, plugin management hoặc kế thừa thuộc tính.
- **Aggregator POM:** liệt kê các module để Maven reactor xây dựng cùng lượt.
- **Module POM:** mô tả artifact, dependency và plugin áp dụng cho module cụ thể.

Một POM có thể vừa là parent vừa là aggregator, nhưng hai vai trò này không đồng nghĩa. Module có thể kế thừa parent mà không nhất thiết được build cùng một reactor nếu không được aggregator đưa vào.

### 2.2. Multi-project trong Gradle

Gradle dùng settings file để khai báo các project/subproject trong một build. Root project và subproject có thể có plugin, source set, task và dependency riêng.

Cấu trúc minh họa:

~~~text
commerce-platform/
  settings.gradle
  build.gradle
  common/
    build.gradle
    src/main/java/
    src/test/java/
  catalog/
    build.gradle
    src/main/java/
    src/test/java/
  order/
    build.gradle
    src/main/java/
    src/test/java/
  payment/
    build.gradle
    src/main/java/
    src/test/java/
~~~

Gradle xây dựng task graph dựa trên task dependencies. Một lệnh chạy ở root có thể điều phối task tương ứng của nhiều subproject, nhưng kết quả phụ thuộc task được cấu hình và project được chọn.

Cần xác nhận root build có thực sự bao gồm tất cả subproject cần kiểm tra. Một subproject không được include trong settings hoặc bị loại khỏi task graph sẽ không tự động xuất hiện trong báo cáo.

### 2.3. Module trong build không nhất thiết là module triển khai

Một project multi-module có thể tạo một ứng dụng triển khai duy nhất, nhiều service riêng hoặc các thư viện được phát hành độc lập. Ranh giới build, ranh giới phân tích và ranh giới triển khai có thể khác nhau.

Ví dụ:

- common và domain có thể là thư viện được đóng gói cùng ứng dụng.
- order và payment có thể được triển khai thành hai service riêng.
- integration-tests chỉ chứa test và không tạo artifact runtime.
- Một repository có thể chứa nhiều ứng dụng nhưng dùng chung một build convention.

Khi thiết kế continuous inspection, cần chọn phạm vi dựa trên mục tiêu phân tích và ownership. Không nên mặc định mỗi thư mục là một project độc lập, cũng không nên mặc định cả repository luôn là một ứng dụng duy nhất.

## 3. Chọn một project phân tích hay nhiều project phân tích?

Có hai cách tổ chức thường gặp.

### 3.1. Một analysis project cho toàn repository

Scanner phân tích toàn bộ các module như một project duy nhất. Cách này phù hợp khi các module cùng tạo thành một sản phẩm, được build và phát hành cùng nhau, có chung chính sách chất lượng và cần một quality gate tổng thể.

Ưu điểm:

- Một dashboard thể hiện trạng thái chung.
- Có thể áp dụng cùng profile và gate cho các module.
- Dễ liên kết PR với một kết quả phân tích tổng thể.
- Các measures được tổng hợp theo project nếu scanner hỗ trợ đúng cấu trúc.

Điểm cần chú ý:

- Source root và test root phải nhận diện đúng cho từng module.
- Báo cáo coverage cần ánh xạ về đúng source.
- Module bị loại trừ hoặc không build có thể làm kết quả thiếu.
- Team ownership và báo cáo theo module cần có cách phân nhóm rõ.

### 3.2. Nhiều analysis project độc lập

Mỗi service hoặc module có thể được phân tích thành project riêng nếu có vòng đời, owner, release và quality policy độc lập.

Ưu điểm:

- Gate và dashboard gắn với đúng service/team.
- Có thể phát hành độc lập.
- Phạm vi phân tích và quyền truy cập rõ hơn.
- Dễ đặt ngưỡng theo mức rủi ro của từng service.

Chi phí:

- Cần quản lý nhiều project key, cấu hình scanner và quality gate.
- CI phải tổng hợp trạng thái của nhiều analysis khi PR thay đổi nhiều project.
- Dependency dùng chung có thể được phân tích lặp.
- Cần quy ước đồng bộ profile, baseline và version scanner.

### 3.3. So sánh cách chọn phạm vi

| Tiêu chí | Một analysis project | Nhiều analysis project |
|---|---|---|
| Đơn vị chất lượng | Toàn sản phẩm/repository | Từng service hoặc module |
| Ownership | Có thể dùng chung hoặc phân nhóm | Thường gắn với từng team |
| Quality gate | Một gate tổng thể hoặc điều kiện theo module | Gate riêng từng project |
| Báo cáo | Tổng hợp một nơi | Tổng hợp từ nhiều kết quả |
| Phát hành độc lập | Ít phù hợp nếu module có vòng đời khác nhau | Phù hợp hơn |
| Quản trị cấu hình | Ít project cần quản lý | Nhiều cấu hình cần đồng bộ |
| Rủi ro bỏ sót | Module không được scanner nhận diện | Project/module không được pipeline gọi |

Không có lựa chọn đúng cho mọi repository. Hãy xem module có được phát triển, sở hữu, kiểm thử và phát hành độc lập hay không. Cấu trúc build là bằng chứng quan trọng nhưng không phải yếu tố duy nhất quyết định ranh giới phân tích.

## 4. Xác định phạm vi source và test cho từng module

Để phân tích đúng, cần phân biệt source production, test source và mã sinh tự động.

| Loại mã | Ví dụ | Cách xử lý thường gặp |
|---|---|---|
| Production source | src/main/java | Đưa vào phạm vi phân tích mã chính |
| Unit test source | src/test/java | Nhận diện là test code; dùng test execution/report theo cấu hình |
| Integration test | src/it hoặc module test riêng | Chạy theo task/profile riêng và quyết định cách đưa vào coverage |
| Generated source | Mã sinh từ OpenAPI, protobuf hoặc annotation processor | Xác định có cần phân tích hay loại trừ theo chính sách |
| Vendored code | Mã thư viện được chép vào repository | Đánh giá ownership và phạm vi kiểm soát |
| Build output | target/classes, build/classes | Dùng cho bytecode/report khi cần; không nhầm với source root |

Các đường dẫn là ví dụ phổ biến. Maven và Gradle cho phép tùy chỉnh source set, source directory và generated source location.

### 4.1. Không để test code bị nhận diện như production code

Nếu scanner coi test code là source chính, số issue, coverage và duplication có thể bị sai lệch. Ngược lại, nếu loại trừ quá rộng, một số mã production có thể không được phân tích.

Cần xác nhận:

- Source root của từng module.
- Test root và integration test source set.
- Generated source có được nhận diện đúng không.
- Exclusions có áp dụng nhất quán giữa các module không.
- Test report có được gắn với module đã tạo ra nó không.

### 4.2. Không bỏ sót module chỉ vì module không có source trực tiếp

Một aggregator hoặc module POM có thể không chứa source Java nhưng điều phối module khác. Module kiểm thử tích hợp có thể chứa test nhưng không có production code. Những module này vẫn có vai trò trong build và coverage aggregation, dù không phải tất cả đều cần được phân tích như một source module độc lập.

## 5. Tổ chức build và test theo dependency graph

### 5.1. Build theo quan hệ phụ thuộc

Giả sử payment phụ thuộc common và order phụ thuộc common cùng catalog. Build phải bảo đảm các dependency nội bộ được tạo hoặc giải quyết đúng phiên bản trước khi test module sử dụng chúng.

~~~text
common
  | \
  |  +------> catalog
  |
  +---------> order
                 |
                 +------> payment
~~~

Sơ đồ chỉ minh họa quan hệ; dependency thực tế cần lấy từ build graph. Build tool chịu trách nhiệm xác định thứ tự task/project phù hợp.

### 5.2. Chạy test cho đúng module

Có thể chạy toàn bộ test từ root hoặc chọn một số module. Chạy toàn bộ phù hợp với kiểm tra nhánh chính và release; chạy chọn lọc có thể giảm thời gian PR nhưng cần bảo đảm các module phụ thuộc và vùng bị ảnh hưởng vẫn được kiểm tra.

Một chiến lược thường dùng:

- **PR:** chạy test cho module thay đổi và các module phụ thuộc bị ảnh hưởng, theo cơ chế change detection đáng tin cậy.
- **Main branch:** chạy bộ test đầy đủ của repository hoặc nhóm project liên quan.
- **Nightly/scheduled:** chạy integration, contract hoặc end-to-end test tốn thời gian.
- **Release:** build và test đúng artifact sẽ phát hành, sau đó quét artifact nếu có.

Không nên chỉ chạy test của module bị sửa nếu thay đổi API hoặc contract có thể ảnh hưởng caller ở module khác.

### 5.3. Test report cần có định danh module

Mỗi module hoặc test task nên tạo report ở đường dẫn ổn định và không ghi đè report của module khác. Ví dụ:

~~~text
reports/
  common/
    junit/
    coverage/
  catalog/
    junit/
    coverage/
  order/
    junit/
    coverage/
  payment/
    junit/
    coverage/
~~~

Đường dẫn có thể do Maven/Gradle plugin quyết định. Điều quan trọng là CI biết report thuộc module nào, commit nào và test task nào.

## 6. Tổng hợp test report từ nhiều module

Test report thường chứa kết quả test case, trạng thái pass/fail, thời gian chạy và thông tin suite. Khi dự án có nhiều module, nhóm có thể tổng hợp báo cáo để có cái nhìn toàn build.

### 6.1. Test report và coverage report là hai loại khác nhau

- **JUnit XML hoặc test result:** mô tả test nào chạy, pass, fail, skip và thông tin lỗi.
- **Coverage report:** mô tả source nào được thực thi trong các test session và tỷ lệ line/branch tương ứng.
- **Static analysis report:** mô tả findings và measures từ phân tích mã nguồn.
- **Build report:** mô tả task/project nào thành công hoặc thất bại.

Không nên dùng số test pass để suy ra coverage, hoặc dùng coverage XML thay cho JUnit test result.

### 6.2. Tổng hợp JUnit XML

Có thể có một trang tổng hợp test result ở cấp build, đồng thời giữ report riêng cho từng module. Việc tổng hợp giúp nhận biết:

- Tổng số test pass/fail/skip.
- Module nào có test thất bại.
- Test nào flaky hoặc chạy lâu.
- Regression xuất hiện sau thay đổi nào.
- Test task nào không chạy hoặc không tạo report.

Cần tránh đếm trùng khi cùng một test report được publish ở cả module và root aggregator. Một test run có thể được tổng hợp ở cấp root, nhưng bản gốc theo module vẫn hữu ích để truy nguyên.

## 7. Tổng hợp coverage từ nhiều module

Coverage aggregation cần đặc biệt cẩn thận vì mỗi module có source, class file và execution data riêng.

### 7.1. Quy trình tổng hợp

Một quy trình khái quát:

1. Build tất cả production module cần đo.
2. Chạy unit/integration test với coverage instrumentation được bật.
3. Thu thập execution data của từng module hoặc test task.
4. Đảm bảo execution data tương thích với class/binary được tạo từ cùng commit.
5. Tổng hợp execution data theo khả năng của coverage tool.
6. Tạo report XML và HTML ở cấp module hoặc cấp toàn build.
7. Scanner nhập report đúng định dạng và ánh xạ tới source tương ứng.
8. Kiểm tra dashboard và quality gate.

### 7.2. Tổng hợp không có nghĩa là cộng các tỷ lệ

Giả sử:

| Module | Lines covered | Lines to cover | Coverage |
|---|---:|---:|---:|
| common | 90 | 100 | 90% |
| catalog | 180 | 200 | 90% |
| order | 40 | 100 | 40% |

Coverage toàn bộ không phải trung bình cộng đơn giản của ba tỷ lệ. Tỷ lệ tổng được tính từ tổng số dòng covered chia tổng số dòng cần cover:

~~~text
Overall coverage
= (90 + 180 + 40) / (100 + 200 + 100)
= 310 / 400
= 77.5%
~~~

Nếu lấy trung bình cộng 90%, 90% và 40%, kết quả là 73.3%, khác với tỷ lệ tổng. Nền tảng có thể có cách tổng hợp theo measure cụ thể, nhưng cần hiểu mẫu số và trọng số trước khi diễn giải.

### 7.3. Không gộp execution data không tương thích

Không nên merge dữ liệu runtime của các build khác nhau hoặc các commit khác nhau. Dữ liệu có thể liên kết với class ID, checksum hoặc probe của binary. Nếu source/class thay đổi, report có thể không ánh xạ đúng.

Mỗi báo cáo cần được tạo từ execution data và class file tương ứng. Khi module được build riêng, phải bảo đảm aggregator nhận đúng output của module đó, không dùng output cũ còn sót trong workspace.

### 7.4. Giữ cả báo cáo module và báo cáo tổng

Báo cáo tổng giúp đánh giá toàn sản phẩm. Báo cáo theo module giúp xác định vùng có coverage thấp và owner chịu trách nhiệm.

Một cấu trúc tốt thường giữ:

- Coverage XML cấp module để debug và kiểm tra mapping.
- Coverage HTML cấp module để developer xem chi tiết.
- Báo cáo tổng hợp để dashboard và quality gate sử dụng.
- Metadata về commit, test task và phiên bản công cụ.

Nếu nền tảng chỉ nhập một report aggregate, vẫn nên lưu các report con như artifact CI để hỗ trợ điều tra.

## 8. Maven: tổ chức test và coverage cho multi-module

### 8.1. Chạy reactor từ root

Trong Maven multi-module, chạy goal ở POM aggregator có thể điều phối các module trong reactor. Các option chọn module và dependency closure có thể dùng để kiểm tra một phần build, nhưng phải hiểu quan hệ phụ thuộc và thứ tự.

Khi chạy CI từ root:

- Xác nhận POM root liệt kê đủ module cần kiểm tra.
- Kiểm tra reactor summary có đủ module mong đợi.
- Xem test report của từng module.
- Kiểm tra module nào bị skip do profile, điều kiện hoặc cấu hình.
- Xác nhận test failure không bị che bởi cấu hình tiếp tục build khi có lỗi.

### 8.2. Quản lý plugin ở parent

Các plugin như compiler, surefire, failsafe và JaCoCo thường được quản lý tập trung ở parent POM để phiên bản và cấu hình nhất quán. Tuy nhiên, cấu hình plugin được kế thừa và cấu hình execution có thể có hành vi khác nhau; cần kiểm tra effective POM khi module không chạy goal như mong đợi.

Không nên giả định khai báo plugin trong pluginManagement tự động thực thi plugin ở mọi module. pluginManagement quản lý cấu hình/phiên bản; plugin cần được kích hoạt theo cách build phù hợp.

### 8.3. Tổng hợp JaCoCo

JaCoCo có thể tạo execution data và các loại report. Với Maven multi-module, goal report-aggregate có thể tổng hợp dữ liệu từ các project/module phụ thuộc phù hợp với cấu hình reactor.

Một số điểm cần kiểm tra:

- Module aggregate có quan hệ dependency phù hợp tới các module cần đưa vào báo cáo.
- Các module đã chạy test và tạo execution data.
- Execution data và class file thuộc cùng build.
- Module chỉ chứa test không bị tính nhầm thành production source.
- Report aggregate được tạo sau các test task.
- XML report có đường dẫn ổn định cho scanner.

Không phải mọi module trong reactor đều tự động được đưa vào aggregate report chỉ vì chúng được liệt kê trong root POM. Cần đọc cấu hình và kiểm tra nội dung report.

## 9. Gradle: tổ chức test và coverage cho multi-project

### 9.1. Chạy task từ root

Trong Gradle multi-project, task ở root có thể phụ thuộc vào task tương ứng của subproject. Ví dụ, một lệnh kiểm tra ở root thường điều phối task test của các subproject nếu build được cấu hình như vậy.

Cần kiểm tra task graph để xác nhận:

- Subproject nào có task test.
- Task nào được chạy hoặc bị skip.
- Có task phụ thuộc nào bị bỏ qua do configuration không.
- Test report được tạo ở project nào.
- Task failure có làm build thất bại theo chính sách không.

### 9.2. JaCoCo theo project và aggregation

Plugin JaCoCo có thể áp dụng cho từng project để tạo execution data và report. Gradle cũng có plugin/report aggregation phù hợp với các build cần tổng hợp coverage từ nhiều test suite hoặc subproject.

Cấu hình chính xác phụ thuộc phiên bản Gradle, plugin và cách tổ chức test suite. Hãy kiểm tra tài liệu của phiên bản đang dùng, đặc biệt với custom source set và integration test.

### 9.3. Không dựa vào tên task để giả định dữ liệu đã được tổng hợp

Một task có chữ aggregate hoặc report trong tên chưa đủ chứng minh nó đã nhận dữ liệu từ mọi subproject. Kiểm tra task dependencies, execution data inputs và report output thực tế.

Nếu một module không có execution data, cần xác định đó là module không có test, test không chạy hay report aggregation không nhận dữ liệu.

## 10. Tích hợp static analysis cho Java nhiều mô-đun

Scanner cần hiểu cấu trúc project và nhận đúng source, test, class/binary cùng report liên quan.

Một lần phân tích cần xác định:

- Root project hoặc project key.
- Module/subproject và source root của từng module.
- Test source và exclusions.
- Bytecode/class directories nếu scanner yêu cầu.
- Java version, build tool và compiler configuration.
- Coverage XML report paths.
- Dependency metadata nếu có SCA.
- Branch/PR và commit SHA.

### 10.1. Một scanner ở root hay scanner theo từng module?

Nếu nền tảng hỗ trợ phân tích toàn build, một scanner invocation ở root thường giúp giữ một analysis context thống nhất. Các module được nhận diện như thành phần của cùng project.

Nếu mỗi module là project độc lập, pipeline có thể gọi scanner riêng cho từng module hoặc dùng cơ chế multi-project được nền tảng hỗ trợ. Cần tránh để scanner root và scanner module cùng gửi findings vào những project key không nhất quán.

### 10.2. Không phân tích trùng source

Một source file có thể bị đưa vào phạm vi nhiều module do source root chồng lấn hoặc cấu hình root quá rộng. Điều này có thể tạo finding trùng, measures sai hoặc khiến một file được gắn với sai module.

Kiểm tra:

- Source root có chồng lấn không?
- Generated source có bị quét hai lần không?
- Test source có bị đưa vào production scope không?
- Scanner có nhận diện đúng module base directory không?
- Exclusions có quá rộng hoặc không nhất quán không?

## 11. Liên kết report với source path trong CI

Coverage XML thường lưu đường dẫn source hoặc tên file theo môi trường tạo report. Nếu report được tạo trong một workspace rồi scanner chạy ở workspace khác, đường dẫn có thể không ánh xạ được.

Ví dụ:

~~~text
Build agent A:
  D:/agent/work/commerce/order/src/main/java/...

Analysis agent B:
  /workspace/commerce/order/src/main/java/...
~~~

Nếu report dùng đường dẫn tuyệt đối của agent A, scanner ở agent B có thể không tìm thấy source. Cần dùng đường dẫn tương đối phù hợp, cấu hình source root hoặc thực hiện build và scan trong cùng workspace khi nền tảng yêu cầu.

Các điều kiện cần xác nhận:

- Cùng commit SHA và checkout.
- Report được tạo trước bước scanner.
- XML trỏ tới source file hiện có.
- Case sensitivity phù hợp với hệ điều hành.
- Không di chuyển hoặc đổi tên file giữa test và scan.
- Report không lấy từ cache của build cũ.
- Scanner có quyền đọc tất cả report và source cần thiết.

## 12. Chọn quality gate cho multi-module

Quality gate có thể áp dụng ở cấp toàn project hoặc từng project/module tùy kiến trúc phân tích.

### 12.1. Gate tổng thể

Gate tổng thể phù hợp khi các module cùng tạo thành một sản phẩm và cần một quyết định chung. Ví dụ, gate có thể kiểm tra coverage mã mới, blocker mới và vulnerability mới trên toàn build.

Nhược điểm là một module có rủi ro cao có thể bị che bởi số liệu tổng tốt của các module lớn hơn. Coverage tổng 85% không cho biết module thanh toán chỉ đạt 40%.

### 12.2. Gate theo module

Gate riêng cho module hữu ích khi module có owner, mức rủi ro và release cycle riêng. Có thể đặt điều kiện nghiêm hơn cho module xác thực hoặc thanh toán.

Tuy nhiên, nếu PR thay đổi nhiều module, CI phải tổng hợp trạng thái của tất cả module liên quan. Chỉ khi các gate bắt buộc đều đạt hoặc có ngoại lệ được phê duyệt, pipeline mới được tiếp tục theo chính sách.

### 12.3. Kết hợp gate tổng và chỉ số theo module

Một cách cân bằng:

- Gate tổng thể kiểm soát tiêu chuẩn chung của sản phẩm.
- Dashboard theo module hiển thị coverage, duplication, complexity và findings.
- Module quan trọng có điều kiện bổ sung theo rủi ro.
- Full scan định kỳ theo dõi nợ kỹ thuật toàn hệ thống.
- PR chỉ chạy các kiểm tra chọn lọc khi có cơ chế xác định module bị ảnh hưởng đáng tin cậy.

Không nên lấy trung bình các gate trạng thái thành một điểm. Nếu một gate bắt buộc fail, kết quả tổng thường phải phản ánh fail hoặc yêu cầu xử lý ngoại lệ theo chính sách.

## 13. Thiết kế pipeline đa mô-đun

Một pipeline tham khảo:

~~~mermaid
flowchart TD
    A[Checkout đúng commit] --> B[Đọc build graph và module list]
    B --> C[Build các module liên quan]
    C --> D[Chạy unit tests]
    D --> E[Chạy integration tests theo chính sách]
    E --> F[Tạo test reports từng module]
    F --> G[Tạo coverage execution data]
    G --> H[Tổng hợp coverage XML/HTML]
    H --> I[Static analysis cho đúng phạm vi]
    I --> J[Import reports và lưu analysis]
    J --> K[Chờ server analysis hoàn tất]
    K --> L[Đọc quality gate]
    L --> M{Gate và các module bắt buộc đạt?}
    M -->|Có| N[Tiếp tục pipeline]
    M -->|Không| O[Hiển thị module và điều kiện lỗi]
~~~

Có thể chia thành các stage:

1. **Discover:** xác định module, dependency graph và phạm vi PR.
2. **Build:** compile các module liên quan theo build tool.
3. **Test:** chạy unit/integration test.
4. **Collect:** thu thập JUnit XML, execution data và coverage reports.
5. **Aggregate:** tổng hợp report theo module và toàn build.
6. **Analyze:** chạy scanner với source, bytecode và report phù hợp.
7. **Wait:** chờ task bất đồng bộ hoàn tất.
8. **Gate:** đọc gate result của đúng analysis/commit.
9. **Publish:** lưu artifact và hiển thị kết quả cho PR.

Tên stage là gợi ý. CI thực tế có thể chạy song song build/test giữa các module, nhưng bước aggregate phải đợi mọi input bắt buộc hoàn tất.

## 14. Tối ưu thời gian mà không bỏ sót module

Build đa mô-đun có thể tốn thời gian. Có thể tối ưu bằng cache, parallel execution và test selection, nhưng phải bảo đảm tính đúng đắn.

### 14.1. Parallel execution

Các module không phụ thuộc nhau có thể được build/test song song. Build tool thường có cơ chế lập task graph và giới hạn worker. Cần chú ý:

- Không để nhiều task ghi cùng một report path.
- Không chia sẻ thư mục output không an toàn.
- Test không phụ thuộc thứ tự hoặc trạng thái dùng chung ngoài ý muốn.
- Aggregation chỉ chạy sau khi mọi report cần thiết đã hoàn tất.
- Tài nguyên CI đủ cho mức song song đã chọn.

### 14.2. Build cache và test cache

Cache có thể giảm thời gian build, nhưng cache key phải bao gồm các đầu vào có ảnh hưởng đến kết quả: source, dependency, build configuration, toolchain và plugin. Nếu cache cũ được dùng sai, báo cáo có thể không thuộc commit hiện tại.

Không dùng report coverage cũ như thể đó là kết quả test của commit mới. Cache build artifact và cache test/coverage result có rủi ro khác nhau; cần có chính sách riêng.

### 14.3. Chọn module bị ảnh hưởng

Nếu CI chỉ chạy module thay đổi, cần xét cả module phụ thuộc vào API hoặc contract đã đổi. Một thay đổi trong common có thể ảnh hưởng catalog, order và payment dù các module đó không có file diff.

Cơ chế affected-module phải dựa trên dependency graph và quy tắc tác động, không chỉ dựa trên tên thư mục thay đổi.

## 15. Lỗi thường gặp khi kiểm tra đa mô-đun

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| Một module không có finding | Module chưa được scanner phân tích hoặc không có source trong scope | Kiểm tra reactor/task graph và scanner log |
| Coverage tổng thấp bất thường | Thiếu execution data của module hoặc report không được import | Kiểm tra report từng module và aggregate inputs |
| Coverage tổng cao nhưng module quan trọng thấp | Số dòng của module lớn che khuất module nhỏ | Xem measures theo module và đặt gate phù hợp |
| Test report bị thiếu | Test task bị skip hoặc report path sai | Kiểm tra task result và file report |
| Test bị đếm hai lần | Cùng report được tổng hợp ở nhiều tầng | Kiểm tra report inputs và aggregation task |
| Scanner báo source không tồn tại | Đường dẫn report/source khác workspace | Kiểm tra source mapping và checkout path |
| Findings trùng giữa các module | Source root chồng lấn hoặc scanner chạy nhiều lần | Kiểm tra module base directory và project key |
| Root build thành công nhưng module chưa test | Task graph không bao gồm task test mong đợi | Kiểm tra task dependencies và log |
| Aggregate report không có module mới | Module chưa được thêm vào aggregation configuration | Kiểm tra module inclusion và dependency |
| PR gate dùng kết quả cũ | Task/report được liên kết sai commit hoặc cache cũ | Kiểm tra task ID, SHA và build metadata |
| CI chạy lâu sau khi tăng parallelism | Tranh chấp tài nguyên hoặc report path dùng chung | Kiểm tra worker, CPU, memory và output collision |

## 16. Ví dụ tổng hợp: một PR thay đổi common và payment

Giả sử repository có các module common, catalog, order và payment. PR thay đổi một kiểu dữ liệu trong common và cách payment xử lý giao dịch.

Một quy trình hợp lý:

1. Build graph xác định common là module thay đổi và payment phụ thuộc vào common.
2. CI build common trước theo dependency graph, sau đó build payment.
3. Test common và payment chạy; các contract hoặc integration test liên quan được đưa vào phạm vi.
4. Mỗi module tạo JUnit XML và coverage execution data riêng.
5. Coverage report được tạo theo module và một report aggregate cho toàn build.
6. Scanner phân tích source và bytecode của đúng các module.
7. Coverage XML được import, source path được ánh xạ.
8. Máy chủ hoàn tất analysis và trả kết quả gate.
9. CI kiểm tra gate tổng thể và các điều kiện bổ sung cho payment nếu có.
10. Artifact của PR được lưu cùng report để reviewer kiểm tra.

Nếu payment coverage giảm xuống dưới ngưỡng riêng dù coverage tổng thể vẫn đạt, CI cần hiển thị rõ điều kiện của payment. Điều này tránh việc module có nhiều dòng code khác làm che khuất rủi ro của module xử lý giao dịch.

## 17. Checklist thiết kế kiểm tra nhiều mô-đun

### Cấu trúc và phạm vi

- [ ] Đã hiểu module graph và quan hệ dependency.
- [ ] Đã xác định một analysis project hay nhiều project.
- [ ] Mọi module production cần kiểm tra đều nằm trong phạm vi scanner.
- [ ] Source, test, generated code và vendor code được phân loại đúng.
- [ ] Không có source root chồng lấn ngoài chủ đích.

### Build và test

- [ ] Root build hoặc pipeline chọn đúng module/task.
- [ ] Module phụ thuộc được build theo đúng thứ tự.
- [ ] Test report được tạo cho từng module.
- [ ] Test failure không bị che bởi cấu hình tiếp tục build.
- [ ] Integration/contract test được chạy theo chính sách.
- [ ] Task graph xác nhận các test bắt buộc thực sự đã chạy.

### Tổng hợp báo cáo

- [ ] JUnit XML và coverage report được phân biệt.
- [ ] Execution data thuộc đúng commit và binary.
- [ ] Aggregate report nhận đủ module cần thiết.
- [ ] Không đếm trùng report.
- [ ] XML có đường dẫn source ánh xạ được.
- [ ] HTML artifact đầy đủ để điều tra.
- [ ] Báo cáo tổng và báo cáo theo module có thể đối chiếu.

### Phân tích và quality gate

- [ ] Scanner dùng đúng project/module mapping.
- [ ] Không có module bị bỏ sót hoặc phân tích hai lần.
- [ ] Gate tổng thể và điều kiện theo module có mục tiêu rõ.
- [ ] Kết quả gate gắn với đúng commit và analysis task.
- [ ] CI hiển thị module và measure gây fail.
- [ ] Ngoại lệ có owner, lý do và thời hạn.

## 18. Nguyên tắc vận hành lâu dài

Cấu trúc module có thể thay đổi khi hệ thống phát triển: module mới được thêm, module cũ được tách, dependency được chuyển hoặc service được phát hành độc lập. Mỗi thay đổi cấu trúc cần được phản ánh trong build configuration, test orchestration, report aggregation và scanner mapping.

Nên rà soát định kỳ:

- Danh sách module trong build graph so với danh sách module trong báo cáo phân tích.
- Module không có test hoặc không có coverage data.
- Module có source nhưng không có owner.
- Module bị loại khỏi scanner do exclusions.
- Aggregate report có nhận đúng dữ liệu từ tất cả module không.
- Profile, quality gate và baseline có còn phù hợp với ranh giới triển khai không.
- Thời gian build/test/analysis và mức sử dụng tài nguyên khi chạy song song.

Khi thêm module, hãy xác minh toàn bộ luồng từ build đến gate thay vì chỉ thêm thư mục vào cấu hình scanner. Khi xóa hoặc tách module, loại bỏ mapping và dependency cũ có kiểm soát để tránh report lỗi thời.

## 19. Kết luận

Tổ chức kiểm tra Java nhiều mô-đun đòi hỏi hiểu đúng build graph, ranh giới source/test, cách chạy test và cách tổng hợp báo cáo. Maven reactor và Gradle multi-project cung cấp cơ chế điều phối build, nhưng CI vẫn cần xác minh module nào thực sự được build, test và đưa vào phân tích.

JUnit XML, coverage execution data, coverage XML/HTML và static analysis report phục vụ những mục đích khác nhau. Báo cáo tổng giúp nhìn toàn sản phẩm; báo cáo theo module giúp xác định trách nhiệm và vùng rủi ro. Khi dữ liệu được tạo từ cùng commit, tổng hợp không đếm trùng, source path ánh xạ đúng và quality gate đánh giá đúng phạm vi, continuous inspection có thể cung cấp bằng chứng đáng tin cậy cho từng PR cũng như sức khỏe dài hạn của toàn hệ thống.
