# Lưu cấu hình kiểm tra trong Git khi công cụ hỗ trợ

Cấu hình kiểm tra chất lượng mã quyết định công cụ nào chạy, rule nào được áp dụng, cách phân tích source, cách tạo báo cáo và điều kiện nào làm quality gate đạt hoặc thất bại. Nếu cấu hình chỉ tồn tại trên máy cá nhân hoặc được chỉnh trực tiếp trên giao diện máy chủ mà không lưu dấu, kết quả giữa local, CI và các nhóm có thể khác nhau. Lưu cấu hình vào Git khi công cụ hỗ trợ giúp nhóm review thay đổi, truy vết lịch sử, tái tạo kết quả và khôi phục phiên bản đã biết là tốt.

Không phải mọi cấu hình đều có thể hoặc nên được lưu nguyên trạng trong repository. Một số công cụ đọc trực tiếp file cấu hình từ source control; một số khác quản lý quality profile, quality gate hoặc policy tập trung trên server. Có sản phẩm cho phép export/import hoặc đồng bộ cấu hình qua API; có sản phẩm chỉ lưu được một phần. Cần xác định rõ cấu hình nào là source-controlled, cấu hình nào là server-managed và cách đồng bộ giữa chúng.

Bài học này tập trung vào việc quản trị cấu hình kiểm tra bằng Git trong quy trình đánh giá chất lượng mã liên tục: phân loại cấu hình, tổ chức file, kiểm soát phiên bản công cụ và rule, review thay đổi, xử lý secret, xác minh cấu hình trong CI và phát hiện drift giữa repository với dịch vụ phân tích.

## 1. Vì sao lưu cấu hình kiểm tra trong Git?

Khi cấu hình được quản lý cùng source code, mỗi thay đổi về tiêu chí chất lượng có thể được xem xét như một thay đổi kỹ thuật có chủ đích. Reviewer biết rule nào được thêm hoặc bỏ, ngưỡng nào thay đổi và tác động dự kiến lên finding hoặc quality gate.

Các lợi ích chính:

- **Truy vết:** biết ai thay đổi cấu hình, khi nào và vì sao.
- **Review:** kiểm tra rule, ngưỡng và phạm vi trước khi áp dụng.
- **Tái hiện:** chạy cùng cấu hình trên máy phát triển và CI khi công cụ hỗ trợ.
- **Khôi phục:** revert cấu hình nếu thay đổi tạo quá nhiều cảnh báo hoặc làm pipeline không ổn định.
- **Đồng bộ:** chia sẻ tiêu chuẩn giữa nhiều thành viên và module.
- **Kiểm toán:** có lịch sử thay đổi để giải thích kết quả phân tích ở từng commit.
- **Tự động hóa:** pipeline có thể lấy cấu hình từ đúng commit thay vì phụ thuộc thao tác thủ công.

Ví dụ, một PR vừa sửa logic xử lý đơn hàng vừa thay rule kiểm tra null handling. Khi cả mã và file rule set nằm trong cùng commit, reviewer có thể xem hai thay đổi cùng nhau, xác định lý do rule mới cần thiết và đánh giá liệu cảnh báo tăng lên có hợp lý hay không.

Nếu cấu hình chỉ được sửa trực tiếp trên server, code review có thể không thấy thay đổi đó. Hai lần phân tích cùng một commit có thể cho kết quả khác nhau vì quality profile đã thay đổi ở giữa. Điều này làm khó việc điều tra finding, so sánh metric và giải thích quality gate.

## 2. Phân biệt cấu hình có thể lưu trong Git và cấu hình cần quản lý riêng

Trước khi tạo file, hãy phân loại cấu hình theo cách công cụ sử dụng.

| Nhóm cấu hình | Ví dụ | Cách quản lý phù hợp |
|---|---|---|
| Quy ước trình bày | .editorconfig, formatter settings | Lưu trực tiếp trong repository |
| Rule set dạng file | Checkstyle XML, PMD ruleset, ESLint config | Lưu trong repository và review cùng mã |
| Build plugin và phiên bản analyzer | Gradle plugin, Maven plugin, scanner version | Lưu trong build file hoặc version catalog |
| Phạm vi phân tích | Source/test paths, exclusions, report paths | Lưu trong file project hoặc build script nếu công cụ hỗ trợ |
| Cấu hình scanner không nhạy cảm | Project key, encoding, đường dẫn report | Lưu trong file cấu hình dự án khi phù hợp |
| Quality profile trên server | Bộ rule được bật cho một ngôn ngữ | Quản lý tập trung hoặc export/sync vào Git nếu sản phẩm hỗ trợ |
| Quality gate trên server | Điều kiện coverage, duplication, finding mới | Quản lý bằng tính năng/API/export được sản phẩm hỗ trợ |
| Credential | Token, password, private key | Không lưu trong Git; dùng secret store |
| Cấu hình môi trường | URL nội bộ, proxy, đường dẫn workspace | Lưu template hoặc biến không nhạy cảm; inject giá trị theo môi trường |
| Cache và báo cáo sinh ra | Scanner cache, build output, report của lần chạy | Thường không commit; lưu bằng cache/artifact của CI |

Không nên giả định rằng mọi sản phẩm có thể biểu diễn quality profile hoặc quality gate bằng một file portable. Nếu nền tảng quản lý chúng trên server, hãy kiểm tra khả năng export/import, API, backup hoặc cơ chế cấu hình-as-code chính thức. Nếu không có cách đồng bộ được hỗ trợ, ghi rõ phiên bản và quy trình thay đổi server-side; không tạo một file giả làm source of truth.

### Ba câu hỏi trước khi commit cấu hình

1. Công cụ có đọc trực tiếp file này từ repository không?
2. Nếu cấu hình nằm trên server, có cơ chế chính thức để export/import hoặc đồng bộ không?
3. File có chứa secret, dữ liệu môi trường hoặc đường dẫn cá nhân không?

Chỉ đưa file vào Git khi hiểu được cách nó được sử dụng và ai chịu trách nhiệm cập nhật.

## 3. Tổ chức cấu hình trong repository

Đặt file cấu hình ở vị trí ổn định, dễ tìm và phù hợp với cấu trúc dự án. Tránh rải cùng một rule set ở nhiều thư mục mà không có quy ước.

Ví dụ một dự án Java dùng Gradle:

~~~
order-service/
├── build.gradle.kts
├── settings.gradle.kts
├── gradle/
│   └── libs.versions.toml
├── config/
│   ├── checkstyle/
│   │   └── checkstyle.xml
│   ├── pmd/
│   │   └── ruleset.xml
│   └── spotbugs/
│       └── exclude-filter.xml
├── quality/
│   ├── analysis.properties
│   └── README.md
├── .editorconfig
└── src/
    ├── main/
    └── test/
~~~

Cấu trúc này chỉ là gợi ý. Dự án có thể dùng tên thư mục khác, hoặc đặt cấu hình cạnh module nếu monorepo có nhiều ứng dụng độc lập.

Một số nguyên tắc tổ chức:

- Nhóm file theo công cụ hoặc loại cấu hình.
- Dùng tên mô tả mục đích và phạm vi áp dụng.
- Giữ một nguồn chính cho mỗi bộ rule set.
- Tái sử dụng cấu hình chung qua convention plugin hoặc file include nếu build tool hỗ trợ.
- Ghi rõ module nào dùng cấu hình riêng và lý do.
- Tránh tạo nhiều bản sao gần giống nhau khiến các nhóm cập nhật không đồng bộ.
- Không commit output sinh ra từ scanner hoặc thư mục cache.

Nếu monorepo có nhiều ngôn ngữ, có thể tổ chức theo module hoặc theo analyzer. Cần bảo đảm pipeline của mỗi module trỏ đến đúng file cấu hình và không vô tình dùng rule set của module khác.

## 4. Lưu cấu hình formatter và quy ước mã

Một số cấu hình đơn giản, có thể dùng chung giữa IDE và CI, phù hợp để đặt ở root repository.

Ví dụ .editorconfig:

~~~ini
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true
indent_style = space
indent_size = 4
trim_trailing_whitespace = true

[*.md]
trim_trailing_whitespace = false

[*.yml]
indent_size = 2
~~~

File này mô tả quy ước trình bày ở mức editor. Formatter cụ thể có thể có cấu hình riêng và cách diễn giải khác nhau. Hãy kiểm tra IDE, formatter plugin và CI có cùng đọc file này hay không.

Nếu dự án dùng formatter có file cấu hình riêng, hãy commit file đó và pin phiên bản plugin. Ví dụ, khi formatter thay đổi cách xuống dòng giữa hai phiên bản, việc nâng version cũng là thay đổi có ảnh hưởng đến diff và cần review.

Không nên chỉ dựa vào .editorconfig để kết luận mã đã được format đúng. CI cần chạy chế độ kiểm tra (check) hoặc xác minh diff sau khi format theo quy ước dự án.

## 5. Lưu rule set cho công cụ phân tích

Nhiều analyzer cho phép khai báo rule trong file XML, YAML, JSON hoặc định dạng riêng. Khi công cụ hỗ trợ đọc file từ repository, nên lưu file đó cùng source code và tham chiếu bằng đường dẫn tương đối.

### Ví dụ Checkstyle

Một cấu hình Checkstyle rút gọn có thể đặt tại config/checkstyle/checkstyle.xml:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">

<module name="Checker">
    <module name="TreeWalker">
        <module name="AvoidInlineConditionals"/>
        <module name="NeedBraces"/>
        <module name="UnusedImports"/>
    </module>
</module>
~~~

Ví dụ chỉ minh họa cách tổ chức file và một số rule. Rule ID, cấu trúc XML và khả năng hỗ trợ cần phù hợp với phiên bản Checkstyle đang dùng. Không sao chép cấu hình mà chưa xác minh schema hoặc tài liệu của phiên bản đó.

Trong Gradle, plugin có thể trỏ tới file cấu hình:

~~~kotlin
checkstyle {
    toolVersion = "<pinned-checkstyle-version>"
    configFile = rootProject.file("config/checkstyle/checkstyle.xml")
}
~~~

### Ví dụ PMD

PMD có thể dùng ruleset XML trong repository:

~~~xml
<?xml version="1.0"?>
<ruleset name="Project Quality Rules"
         xmlns="http://pmd.sourceforge.net/ruleset/2.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://pmd.sourceforge.net/ruleset/2.0.0
         https://pmd.sourceforge.io/ruleset_2_0_0.xsd">
    <description>Rules selected for this project.</description>
    <rule ref="category/java/errorprone.xml"/>
    <rule ref="category/java/bestpractices.xml">
        <exclude name="GuardLogStatement"/>
    </rule>
</ruleset>
~~~

Tên category, rule và schema có thể thay đổi theo phiên bản PMD. Hãy chạy công cụ trên đúng phiên bản đã pin để xác minh cấu hình hợp lệ. Khi loại trừ rule, ghi lý do trong review hoặc tài liệu đi kèm; không thêm exclusion chỉ để làm pipeline xanh.

### Ví dụ SpotBugs

SpotBugs có thể sử dụng exclude filter để loại trừ finding đã được xác nhận không áp dụng trong phạm vi cụ thể. File filter nên được lưu trong Git nếu plugin hỗ trợ đường dẫn đó. Mỗi exclusion cần có lý do, phạm vi hẹp và người review; không dùng filter để che giấu lỗi chưa được điều tra.

## 6. Quản lý phiên bản plugin và analyzer cùng cấu hình

Rule set có thể được diễn giải khác nhau giữa các phiên bản công cụ. Vì vậy, chỉ commit file rule mà không cố định phiên bản analyzer có thể chưa đủ để tái hiện kết quả.

Hãy quản lý:

- Phiên bản build tool hoặc wrapper.
- Phiên bản plugin tích hợp analyzer.
- Phiên bản engine thực hiện phân tích.
- Phiên bản extension hoặc custom rule.
- Phiên bản runtime/JDK và compiler khi ảnh hưởng đến phân tích.
- Phiên bản schema hoặc format của file cấu hình nếu có.
- Revision của quality profile hoặc quality gate nếu được server quản lý.

Ví dụ Gradle Plugin DSL:

~~~kotlin
plugins {
    java
    checkstyle
    id("com.github.spotbugs") version "<pinned-spotbugs-plugin-version>"
}
~~~

Ví dụ Maven plugin:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-checkstyle-plugin</artifactId>
    <version>@checkstyle-plugin-version@</version>
</plugin>
~~~

Property version cần được định nghĩa trong POM hoặc parent POM. Không dùng phiên bản động cho công cụ có ảnh hưởng đến kết quả CI nếu mục tiêu là tái hiện phân tích. Khi nâng cấp, tạo thay đổi riêng hoặc mô tả rõ trong PR, chạy thử trên cùng commit và so sánh finding trước/sau.

## 7. Cấu hình scanner và phạm vi phân tích

File cấu hình scanner thường chứa thông tin không nhạy cảm như project key, source directory, test directory, encoding hoặc đường dẫn coverage report. Các giá trị này có thể được lưu trong Git nếu phù hợp với môi trường và sản phẩm.

Ví dụ file thuộc tính khái niệm:

~~~properties
sonar.projectKey=order-service
sonar.sources=src/main/java
sonar.tests=src/test/java
sonar.sourceEncoding=UTF-8
sonar.java.binaries=build/classes
sonar.coverage.jacoco.xmlReportPaths=build/reports/jacoco/test/jacocoTestReport.xml
~~~

Các thuộc tính trên minh họa cấu hình thường gặp trong một số phiên bản SonarScanner/SonarQube; hãy xác minh tên thuộc tính và khả năng hỗ trợ theo phiên bản đang triển khai. Không đặt token xác thực trong file này. Token nên được truyền qua secret store của CI hoặc cơ chế xác thực được scanner hỗ trợ.

### Đường dẫn tương đối và tuyệt đối

Ưu tiên đường dẫn tương đối từ root project hoặc biến do build tool cung cấp. Đường dẫn tuyệt đối như thư mục user trên máy phát triển sẽ không tồn tại trên runner khác. Nếu cần chỉ định đường dẫn theo môi trường, dùng biến cấu hình hoặc profile riêng không chứa dữ liệu nhạy cảm.

### Include và exclude

Phạm vi include/exclude ảnh hưởng trực tiếp đến finding và metric. Khi thay đổi, cần review:

- Có vô tình loại bỏ source quan trọng không?
- Test source có bị tính nhầm là production code không?
- Generated code có được loại trừ nhất quán không?
- File mới trong module có nằm trong phạm vi phân tích không?
- Coverage report có đo cùng tập file với scanner không?

Một thay đổi exclude có thể làm finding hoặc complexity giảm mà không có mã nào được cải thiện. Cần xem danh sách file được phân tích trước và sau để tránh diễn giải sai.

## 8. Quality profile và quality gate: quản lý server-side hay cấu hình-as-code?

Quality profile xác định rule nào được bật cho một ngôn ngữ hoặc loại project. Quality gate xác định các điều kiện để đánh giá kết quả phân tích. Hai cấu hình này thường có ảnh hưởng lớn đến trạng thái CI/PR, nhưng cách lưu và đồng bộ khác nhau giữa sản phẩm.

Một số nền tảng cho phép:

- Export profile hoặc gate thành file.
- Import cấu hình từ file đã version hóa.
- Quản lý qua API hoặc CLI.
- Áp dụng cấu hình bằng pipeline quản trị riêng.
- Sao lưu cấu hình server và lưu snapshot vào repository.

Một số nền tảng chỉ cho phép chỉnh sửa qua giao diện hoặc API có quyền quản trị. Khi đó, không được giả định rằng file YAML tự tạo trong Git sẽ tự động điều khiển server.

### Cách quản lý phù hợp

Nếu công cụ hỗ trợ cấu hình-as-code:

1. Export hoặc định nghĩa profile/gate bằng định dạng chính thức.
2. Commit file cấu hình và ghi phiên bản schema/tool cần thiết.
3. Review thay đổi như code.
4. Chạy validate hoặc import thử trên môi trường staging.
5. Áp dụng lên server theo pipeline có quyền quản trị giới hạn.
6. Lưu revision hoặc checksum của cấu hình đã áp dụng.

Nếu công cụ không hỗ trợ:

1. Ghi nhận profile/gate được quản lý ở đâu.
2. Quy định người có quyền thay đổi và quy trình phê duyệt.
3. Lưu bản export/backup nếu sản phẩm cho phép.
4. Ghi lại revision, ngày áp dụng và người thực hiện.
5. Kiểm tra định kỳ cấu hình server so với chuẩn đã thống nhất.

Không sửa trực tiếp database nội bộ của sản phẩm hoặc thao tác API không được nhà cung cấp hỗ trợ chỉ để ép cấu hình vào Git.

## 9. Tách cấu hình chung, cấu hình theo module và cấu hình theo môi trường

Một repository lớn có thể có nhiều module với nhu cầu khác nhau. Hãy xác định phần nào cần chuẩn hóa và phần nào cần tùy biến.

### Cấu hình chung

Có thể gồm formatter, quy ước encoding, phiên bản analyzer, rule nền tảng và nguyên tắc quality gate cho mã mới. Cấu hình chung nên được quản lý ở root hoặc convention plugin để module không tự sao chép.

### Cấu hình theo module

Module có thể cần rule riêng vì ngôn ngữ, framework hoặc mức rủi ro khác nhau. Ví dụ module xử lý dữ liệu tài chính có thể cần kiểm tra nghiêm hơn module sinh báo cáo nội bộ. Khác biệt cần có lý do và được review, tránh tạo ngoại lệ chỉ vì module không muốn sửa finding.

### Cấu hình theo môi trường

URL server, proxy, credential, đường dẫn workspace và một số tham số kết nối có thể khác giữa local, staging và CI. Không nên đưa secret hoặc giá trị chỉ có ở một máy vào file cấu hình dùng chung. Có thể commit template không chứa secret và inject giá trị thật qua biến môi trường hoặc secret store.

| Phạm vi | Ví dụ | Nơi quản lý gợi ý |
|---|---|---|
| Repository-wide | Formatter, rule nền tảng, version catalog | Root repository |
| Module | Exclusion có lý do, source/test path | Thư mục module hoặc build convention |
| Environment | Server URL, proxy, workspace path | CI variables hoặc config theo môi trường |
| Secret | Token, password, private key | Secret manager/CI secret store |
| Server-managed | Profile, gate, project permission | Server hoặc API chính thức, có snapshot/audit nếu hỗ trợ |

## 10. Review thay đổi cấu hình như thay đổi mã nguồn

Một thay đổi cấu hình có thể ảnh hưởng đến toàn bộ repository dù chỉ sửa vài dòng. PR thay đổi rule set hoặc quality gate cần giải thích rõ tác động.

Mô tả PR nên trả lời:

- Vì sao cần thay đổi cấu hình?
- Rule hoặc điều kiện nào được thêm, sửa hoặc bỏ?
- Phạm vi module/ngôn ngữ nào bị ảnh hưởng?
- Có finding hiện hữu nào tăng hoặc giảm không?
- Có thay đổi include/exclude hoặc baseline không?
- Phiên bản plugin/analyzer có thay đổi không?
- Đã chạy kiểm tra trên commit đại diện chưa?
- Ai phê duyệt ngoại lệ hoặc thay đổi ngưỡng?

### Ví dụ review rule mới

Giả sử nhóm bật rule phát hiện việc nuốt exception. PR nên nêu module chịu ảnh hưởng, số finding hiện hữu dự kiến, lý do rule quan trọng và kế hoạch xử lý mã cũ. Nếu bật rule trên toàn repository tạo ra quá nhiều finding, có thể áp dụng theo giai đoạn hoặc chỉ gate trên mã mới, nhưng cần giữ backlog và chủ sở hữu xử lý nợ cũ.

### Phân quyền review

Nên yêu cầu người hiểu công cụ hoặc người phụ trách chất lượng review các thay đổi có ảnh hưởng rộng như:

- Thêm/bỏ rule.
- Thay đổi severity.
- Tăng/giảm ngưỡng coverage, duplication hoặc complexity.
- Thay đổi phạm vi source/test/exclusion.
- Thay scanner version hoặc profile.
- Thay quality gate hoặc cơ chế suppression.

Có thể dùng CODEOWNERS hoặc cơ chế phê duyệt của nền tảng Git để yêu cầu review từ nhóm sở hữu cấu hình. Cấu hình có quyền tác động đến tiêu chuẩn merge nên không nên chỉ được thay đổi bởi người viết feature code mà không có review phù hợp.

## 11. Xác minh cấu hình trong CI

CI cần sử dụng cấu hình đã commit trong đúng commit đang được kiểm tra. Không nên lấy một file cấu hình từ nhánh mặc định hoặc từ một URL không cố định nếu điều đó làm kết quả khác với PR.

Một pipeline có thể thực hiện:

1. Checkout đúng source commit và base commit khi cần.
2. Khôi phục dependency theo lockfile.
3. Dùng phiên bản build tool và analyzer đã pin.
4. Kiểm tra file cấu hình tồn tại và đúng schema.
5. Chạy formatter/linter/analyzer với file cấu hình trong repository.
6. Chạy test và tạo coverage report mới.
7. Upload báo cáo hoặc gửi scanner lên server.
8. Đánh giá quality gate và lưu metadata cấu hình.
9. Công bố trạng thái gắn với đúng commit.

### Kiểm tra file cấu hình trước khi phân tích

Một số công cụ cung cấp lệnh validate hoặc có thể chạy analyzer trực tiếp để phát hiện lỗi schema. Nếu không có validate command riêng, hãy tạo bước smoke test trên một tập source nhỏ hoặc chạy task kiểm tra cấu hình trong CI.

Khi cấu hình không hợp lệ, pipeline nên thất bại rõ ràng và chỉ ra file/rule gây lỗi. Không nên âm thầm quay về cấu hình mặc định vì kết quả có thể khác với chuẩn mà nhóm mong muốn.

### Không dùng cache làm nguồn cấu hình

Cache có thể chứa dữ liệu analyzer hoặc dependency, nhưng cấu hình cần được lấy từ commit hiện tại hoặc nguồn server đã được xác định revision. Không lấy file rule từ cache cũ chỉ vì file đó tồn tại. Nếu scanner cache phụ thuộc profile revision, hãy xác minh cơ chế invalidation của công cụ.

## 12. Phát hiện configuration drift

Configuration drift xảy ra khi cấu hình đang được áp dụng khác với cấu hình mà nhóm cho rằng đang có hiệu lực. Drift có thể xuất hiện khi:

- Người quản trị chỉnh profile/gate trực tiếp trên server.
- Một project được tạo thủ công với cấu hình mặc định khác.
- CI dùng phiên bản scanner khác local.
- Một module bỏ qua file cấu hình chung.
- Một nhánh dài hạn chưa nhận cập nhật rule mới.
- Pipeline tải cấu hình từ URL hoặc branch không cố định.
- Export snapshot trong Git đã cũ so với server.

### So sánh trạng thái mong muốn và trạng thái thực tế

Nếu sản phẩm hỗ trợ export/API, có thể lấy cấu hình thực tế, chuẩn hóa định dạng rồi so sánh với snapshot đã commit. Nếu sản phẩm không hỗ trợ, dùng quy trình kiểm tra thủ công có checklist và audit log.

Có thể lưu metadata cấu hình đã áp dụng:

~~~yaml
project: order-service
analysis_tool: spotbugs
tool_version: 4.x
config_path: config/spotbugs/exclude-filter.xml
config_revision: 8f31c2a
quality_profile_revision: profile-v12
quality_gate_revision: gate-v5
applied_at: 2026-12-01
~~~

Đây là manifest minh họa, không phải schema chung của mọi công cụ. Giá trị revision cần phản ánh trạng thái thật. Không tự ghi một revision cố định nếu server không cung cấp hoặc chưa xác minh.

### Khi phát hiện drift

1. Xác định cấu hình thực tế đang chạy.
2. So sánh với file/revision được phê duyệt.
3. Tìm thời điểm và người thay đổi nếu audit log có sẵn.
4. Đánh giá finding và quality gate có bị ảnh hưởng không.
5. Khôi phục cấu hình chuẩn hoặc tạo PR cập nhật nếu thay đổi là có chủ đích.
6. Chạy lại phân tích trên cùng commit để xác nhận kết quả.

Không tự động ghi đè cấu hình server nếu chưa hiểu thay đổi đang có và ai sở hữu nó. Có thể có thay đổi khẩn cấp được phê duyệt nhưng chưa kịp cập nhật Git; cần xử lý như một thay đổi cần được đồng bộ lại.

## 13. Bảo vệ secret và dữ liệu nhạy cảm trong file cấu hình

Lưu cấu hình trong Git không đồng nghĩa đưa mọi giá trị vào repository. Những dữ liệu sau không được commit:

- Analysis token hoặc API token.
- Username/password proxy.
- Private key, keystore password hoặc client certificate bundle chứa private key.
- Credential registry hoặc database.
- Secret webhook và signing key.
- Dữ liệu cá nhân hoặc thông tin môi trường nhạy cảm.

Có thể commit tên biến hoặc placeholder:

~~~properties
analysis.serverUrl=https://quality.example.internal
analysis.projectKey=order-service
~~~

Token được truyền qua secret store của CI:

~~~yaml
- name: Run quality analysis
  env:
    ANALYSIS_TOKEN: <injected-by-ci-secret-store>
  run: ./gradlew qualityScan
~~~

Ví dụ cú pháp secret phụ thuộc CI provider. Scanner cần được cấu hình đọc token từ environment hoặc credential provider được hỗ trợ. Không ghi token trong file thuộc tính, tham số command line bị log hoặc artifact.

Nếu một secret đã bị commit, cần thu hồi/rotate trước; chỉ xóa khỏi commit mới không loại bỏ giá trị khỏi Git history hoặc các bản clone.

## 14. Quản lý thay đổi rule và quality gate theo giai đoạn

Thay đổi profile/gate có thể làm số finding tăng mạnh hoặc khiến pipeline thất bại trên nhiều PR. Hãy triển khai có kiểm soát.

Một cách làm:

1. Chọn project hoặc module thử nghiệm.
2. Export hoặc tạo bản sao cấu hình hiện tại nếu công cụ hỗ trợ.
3. Thêm rule/điều kiện mới trên môi trường thử nghiệm.
4. Chạy phân tích trên một commit cố định và so sánh kết quả.
5. Phân loại finding mới, false positive và nợ cũ.
6. Quyết định áp dụng ngay, áp dụng cho mã mới hoặc triển khai theo module.
7. Review và lưu cấu hình theo cơ chế source control được hỗ trợ.
8. Áp dụng vào production và theo dõi các lần CI đầu tiên.
9. Có phương án rollback về revision trước nếu cấu hình gây tác động ngoài dự kiến.

### Quality gate trên mã mới

Với codebase cũ có nhiều nợ kỹ thuật, nhóm có thể bắt đầu bằng gate trên mã mới để ngăn vấn đề tăng thêm. Điều kiện cụ thể cần dựa trên metric và khả năng của sản phẩm. Khi thay đổi gate, hãy ghi rõ baseline, phạm vi áp dụng và thời điểm có hiệu lực để tránh so sánh kết quả giữa hai cấu hình khác nhau như thể chúng tương đương.

Không giảm ngưỡng hoặc tắt rule chỉ để PR đạt. Nếu cần ngoại lệ, phải ghi lý do, người chấp thuận, phạm vi và thời hạn xem xét.

## 15. Rollback và khôi phục cấu hình

Git giúp revert file cấu hình đã commit, nhưng rollback cấu hình server cần cơ chế riêng. Trước khi áp dụng thay đổi lớn, hãy giữ snapshot hoặc export theo khả năng sản phẩm.

Khi cần rollback:

- Xác định revision cấu hình cuối cùng được biết là tốt.
- Revert commit cấu hình hoặc áp dụng lại snapshot qua cơ chế chính thức.
- Kiểm tra server đã nhận đúng revision.
- Chạy lại phân tích trên một commit cố định.
- So sánh finding, metric và gate với kết quả trước thay đổi.
- Ghi lại lý do rollback và việc cần làm trước lần thử tiếp theo.

Nếu cấu hình được quản lý đồng thời trong Git và server, phải xác định thứ tự đồng bộ để tránh pipeline tự áp lại revision mới sau khi rollback. Không sửa database nội bộ hoặc xóa lịch sử phân tích để che giấu một lần cấu hình sai.

## 16. Ví dụ: quản lý cấu hình kiểm tra trong PR

Một PR thay đổi file PMD ruleset và phiên bản plugin Gradle. Người viết PR mô tả rule mới, lý do và module áp dụng. CI checkout đúng commit, chạy PMD bằng file trong repository, lưu report và so sánh finding với baseline.

Một quy trình review có thể gồm:

- Xác nhận plugin version đã pin và tương thích với JDK.
- Validate ruleset bằng đúng engine version.
- Chạy analyzer trên module đại diện.
- So sánh số finding theo rule và mức độ.
- Kiểm tra exclusion mới có phạm vi hẹp và có lý do không.
- Xác nhận quality profile/gate trên server có được đồng bộ hay không.
- Nếu server-managed, lưu revision hoặc audit evidence của cấu hình đã áp dụng.
- Merge chỉ sau khi các check bắt buộc đạt.

Nếu PR chỉ thay file cấu hình nhưng CI không chạy analyzer, thay đổi đó chưa được xác minh. Nên có pipeline hoặc job validate cấu hình để phát hiện schema sai và đảm bảo cấu hình mới thực sự được sử dụng.

## 17. Checklist lưu cấu hình kiểm tra trong Git

- [ ] Đã xác định công cụ có hỗ trợ đọc cấu hình trực tiếp từ repository không.
- [ ] Đã phân biệt file source-controlled với cấu hình server-managed.
- [ ] Có cơ chế export/import hoặc API chính thức nếu cần đồng bộ profile/gate.
- [ ] File cấu hình được đặt ở vị trí ổn định và có chủ sở hữu.
- [ ] Rule set, formatter và phạm vi phân tích được version hóa.
- [ ] Phiên bản plugin, engine, scanner và schema được quản lý rõ.
- [ ] Đường dẫn tương đối được ưu tiên; không commit path cá nhân.
- [ ] Include/exclude được review để tránh bỏ sót source hoặc test.
- [ ] Token, password, private key và credential không nằm trong Git.
- [ ] CI sử dụng cấu hình từ đúng commit và không âm thầm fallback.
- [ ] Có bước validate hoặc smoke test cấu hình.
- [ ] PR thay đổi rule/profile/gate nêu lý do và tác động dự kiến.
- [ ] Người sở hữu chất lượng review thay đổi có ảnh hưởng rộng.
- [ ] Có revision hoặc metadata để đối chiếu cấu hình đã áp dụng.
- [ ] Có quy trình phát hiện drift giữa Git và server.
- [ ] Có kế hoạch rollout, theo dõi và rollback.
- [ ] Báo cáo finding, coverage, duplication, complexity và quality gate gắn với commit cùng revision cấu hình.

Lưu cấu hình kiểm tra trong Git khi công cụ hỗ trợ giúp nhóm biến tiêu chuẩn chất lượng thành một phần có thể review, truy vết và tái hiện của quy trình phát triển. Cần phân biệt rõ file cấu hình được công cụ đọc trực tiếp với profile/gate quản lý trên server, giữ secret ngoài repository và pin phiên bản analyzer. Khi CI xác minh đúng cấu hình theo commit, nhóm có thể giải thích sự thay đổi của finding và metric, phát hiện drift và khôi phục cấu hình đã biết là tốt bằng quy trình có kiểm soát.
