# Tách phạm vi mã sản phẩm, kiểm thử và mã sinh

Trong dự án Java, một lần build có thể biên dịch nhiều loại mã: mã sản phẩm do nhóm phát triển, mã kiểm thử, mã được tạo tự động từ schema hoặc annotation processor, fixture dùng trong test và đôi khi cả mã được sinh trong quá trình đóng gói. Nếu continuous inspection không phân biệt các nhóm này, scanner có thể phân tích nhầm test như mã sản phẩm, đưa boilerplate được sinh vào mẫu số coverage hoặc bỏ sót mã thực sự chạy trong ứng dụng.

Phân định đúng phạm vi giúp các kết quả static analysis, coverage, duplication và quality gate phản ánh đúng phần mã mà nhóm muốn đánh giá. Mục tiêu không phải loại mọi mã sinh khỏi mọi phép đo. Nhóm cần xác định ai chịu trách nhiệm bảo trì từng phần, phần nào được biên dịch vào artifact chạy thật, phần nào chỉ phục vụ kiểm thử và bằng chứng nào cần thu thập cho mỗi loại.

## 1. Bốn nhóm mã cần phân biệt

Trong tích hợp Java, nên bắt đầu bằng cách phân loại source và artifact theo vai trò.

| Nhóm | Vai trò | Ví dụ | Cách xem xét trong continuous inspection |
| --- | --- | --- | --- |
| Mã sản phẩm (production source) | Tạo nên hành vi của ứng dụng hoặc thư viện được phát hành. | Service, controller, domain model, repository, adapter. | Phân tích rule sản phẩm, đo coverage và duplication theo chính sách dự án. |
| Mã kiểm thử (test source) | Xác minh hành vi của mã sản phẩm. | Unit test, integration test, test utility, test fixture. | Phân tích bằng rule phù hợp cho test; dùng để tạo coverage cho mã sản phẩm; không đưa test vào mẫu số coverage sản phẩm. |
| Mã sinh (generated source) | Được tạo từ schema, model, annotation hoặc generator. | DTO từ OpenAPI, Protobuf stub, mapper implementation, metamodel ORM. | Xác định generator và quyền sở hữu; quyết định phân tích, đo coverage hoặc loại trừ theo từng metric. |
| Artifact bytecode và output build | Kết quả compile, test, instrumentation hoặc đóng gói. | Class files, generated class, test classes, JaCoCo execution data. | Cung cấp đầu vào cho scanner/coverage tool; không nhầm output build với source root. |

Một số thư mục có thể chứa nhiều loại mã. Ví dụ, test source có thể chứa fixture được sinh tự động; production source có thể bao gồm source do annotation processor tạo. Vì vậy, phân loại nên dựa trên vai trò và cách mã được sử dụng, không chỉ dựa vào tên thư mục.

### 1.1. Mã sản phẩm

Mã sản phẩm là phần tạo nên hành vi được phân phối hoặc chạy trong môi trường ứng dụng. Nhóm chịu trách nhiệm trực tiếp về thiết kế, sửa lỗi, bảo mật và bảo trì. Các rule về correctness, security, maintainability và kiến trúc thường cần áp dụng đầy đủ.

Coverage của mã sản phẩm được đo bằng cách chạy test có thực thi các class sản phẩm. Mẫu số nên phản ánh các dòng hoặc nhánh executable thuộc phạm vi sản phẩm theo định nghĩa của coverage tool.

### 1.2. Mã kiểm thử

Test source có mục tiêu khác với production source. Nó cần được kiểm tra về chất lượng test, assertion, độ ổn định, khả năng cô lập và cách quản lý dữ liệu thử nghiệm. Không nên bỏ qua test source hoàn toàn: test có thể chứa hard-coded secret, resource leak, assertion yếu hoặc logic phức tạp.

Tuy nhiên, test source không nên bị cộng vào mẫu số coverage của mã sản phẩm. Test chạy để thực thi production classes; bản thân test classes không phải đối tượng mà coverage sản phẩm cần chứng minh đã được test.

### 1.3. Mã sinh tự động

Generated source được tạo bởi công cụ hoặc quy trình build thay vì được viết trực tiếp như mã thông thường. Ví dụ:

- Java classes được sinh từ OpenAPI, Protobuf hoặc GraphQL schema.
- Mapper implementation được tạo bởi annotation processor.
- JPA metamodel, query model hoặc binding classes.
- Parser, serializer và client stub được sinh từ định nghĩa giao thức.
- Source được sinh từ template hoặc model nội bộ.

Mã sinh có thể chứa logic quan trọng. Một client stub có thể định dạng request; mapper có thể chuyển đổi dữ liệu; parser có thể kiểm tra cấu trúc đầu vào. Vì vậy, không được mặc định generated source là vô hại hoặc luôn phải loại trừ.

### 1.4. Artifact build

Sau compile, Java source được chuyển thành class files. Build cũng tạo test classes, generated classes, report và dữ liệu instrumentation. Scanner Java có thể cần bytecode để phân tích kiểu, kế thừa, call graph hoặc source mapping. Coverage tool cũng cần class files tương ứng với execution data.

Thư mục class output không phải source root. Ví dụ, class files trong target/classes hoặc build/classes/java/main là đầu vào bytecode của phân tích, còn src/main/java là source root. Việc chỉ định nhầm class output thành source path có thể khiến scanner không tìm thấy source hoặc phân loại sai phạm vi.

## 2. Cấu trúc thư mục Java phổ biến

Maven và Gradle có quy ước source set mặc định. Dự án nên giữ cấu trúc rõ ràng để IDE, build tool, test runner, coverage tool và scanner cùng hiểu một cách nhất quán.

### 2.1. Maven

Một cấu trúc Maven thường gặp:

~~~text
project/
  pom.xml
  src/
    main/
      java/                 # Production source
      resources/            # Runtime resources
    test/
      java/                 # Test source
      resources/            # Test resources
  target/
    classes/                # Compiled production classes
    test-classes/           # Compiled test classes
    generated-sources/
      annotations/          # Source từ annotation processors
    generated-test-sources/ # Generated test source nếu build cấu hình như vậy
    site/
      jacoco/
        jacoco.xml          # Coverage report, nếu JaCoCo được cấu hình
~~~

Maven mặc định coi src/main/java là production source và src/test/java là test source. Annotation processor thường tạo source dưới target/generated-sources/annotations; output chính xác phụ thuộc compiler plugin và cấu hình. Plugin generator khác có thể tạo thư mục riêng và cần được đăng ký với Maven compiler hoặc source roots.

### 2.2. Gradle

Một cấu trúc Gradle Java phổ biến:

~~~text
project/
  build.gradle
  settings.gradle
  src/
    main/
      java/                 # Production source
      resources/
    test/
      java/                 # Test source
      resources/
  build/
    classes/
      java/
        main/               # Compiled production classes
        test/               # Compiled test classes
    generated/
      sources/
        annotationProcessor/
          java/
            main/           # Generated source cho main
            test/           # Generated source cho test
    reports/
      jacoco/
        test/
          jacocoTestReport.xml
~~~

Gradle quản lý source set main và test. Với annotation processor, plugin Java thường tạo output riêng cho từng source set. Các plugin hoặc task generator tùy chỉnh có thể dùng thư mục khác; cần xác minh source output được gắn vào đúng source set và compile task.

### 2.3. Dự án nhiều module

Với Maven multi-module hoặc Gradle multi-project, mỗi module có thể có source set và output riêng. Ví dụ:

~~~text
root/
  settings.gradle
  service-api/
    src/main/java/
    src/test/java/
  service-core/
    src/main/java/
    src/test/java/
  service-adapter/
    src/main/java/
    src/test/java/
~~~

Không nên gom tất cả class files của mọi module vào một thư mục dùng chung nếu tool cần ánh xạ class về source module. Giữ output và report có thể truy vết theo module, sau đó hợp nhất ở bước tổng hợp nếu scanner hỗ trợ.

## 3. Xác định source roots và output directories

Source root là thư mục chứa mã nguồn thuộc một source set. Output directory chứa artifact được tạo từ source set đó. Hai khái niệm này cần được giữ riêng.

| Loại | Maven thường dùng | Gradle thường dùng |
| --- | --- | --- |
| Production source | src/main/java | src/main/java thuộc source set main |
| Test source | src/test/java | src/test/java thuộc source set test |
| Production classes | target/classes | build/classes/java/main |
| Test classes | target/test-classes | build/classes/java/test |
| Generated production source | target/generated-sources/... | build/generated/sources/.../main |
| Generated test source | target/generated-test-sources/... | build/generated/sources/.../test |
| Production resources | src/main/resources | src/main/resources |
| Test resources | src/test/resources | src/test/resources |

Đường dẫn trên là quy ước phổ biến, không phải bắt buộc. Dự án có thể cấu hình sourceDirectory, testSourceDirectory, sourceSets hoặc task output khác. Khi đó, cấu hình scanner và coverage phải lấy từ build thực tế thay vì suy đoán theo convention.

### 3.1. Đăng ký generated source đúng source set

Nếu generator tạo mã phục vụ production, output cần được compile như production source và nằm trong phạm vi phân tích production theo chính sách. Nếu generator tạo test helper hoặc test fixture, output phải thuộc test source set.

Không đăng ký thư mục generated-test vào production source chỉ để compiler tìm thấy class. Tương tự, không đưa generated production source vào test source vì sẽ làm sai phân loại.

### 3.2. Kiểm tra source set thực tế

Hãy xác minh bằng build tool:

- Danh sách source directories của main và test.
- Task compile nào nhận từng thư mục.
- Output class directory của từng source set.
- Annotation processor path và generated source output.
- Test task nào chạy test class nào.
- Report coverage sử dụng class directories nào.

IDE có thể hiển thị generated source trong project view nhưng điều đó không chứng minh scanner đã phân loại đúng. Build log và task input/output là bằng chứng tốt hơn.

## 4. Phân loại mã kiểm thử trong Java

Mã kiểm thử không chỉ có unit test. Dự án có thể chia test theo tầng hoặc source set riêng.

| Loại test | Mục đích | Cách tích hợp |
| --- | --- | --- |
| Unit test | Kiểm tra class hoặc logic nhỏ trong cô lập. | Thường chạy nhanh trong pull request; tạo coverage cho production code. |
| Integration test | Kiểm tra tương tác giữa nhiều thành phần hoặc với hệ thống phụ trợ. | Có thể chạy trong job riêng với database/container và timeout phù hợp. |
| Component test | Kiểm tra một thành phần lớn qua interface của nó. | Phân loại như test source và gắn với artifact của module. |
| Contract test | Kiểm tra hợp đồng API hoặc giao tiếp giữa service. | Dùng schema/fixture; có thể tạo thêm generated test code. |
| End-to-end test | Kiểm tra luồng ứng dụng qua nhiều thành phần. | Thường chạy ở pipeline hoặc môi trường riêng; kết quả coverage cần hợp nhất nếu được hỗ trợ. |
| Test fixture/helper | Tạo dữ liệu, mock hoặc tiện ích phục vụ test. | Giữ trong test source set; tránh đóng gói vào artifact sản phẩm nếu không cần. |

Trong Maven, Surefire thường chạy unit test theo quy ước và Failsafe thường được dùng cho integration test. Cả hai có thể chạy test từ cùng src/test/java hoặc từ source set được cấu hình riêng. Tên plugin không tự quyết định một thư mục là test source; build configuration mới là nơi xác định.

Trong Gradle, source set test mặc định hỗ trợ unit test. Có thể tạo source set hoặc test suite riêng cho integration test. Khi tạo source set mới, cần cấu hình classpath, compile task, test task và output rõ ràng để coverage/scanner nhận diện đúng.

### 4.1. Test code vẫn cần được phân tích

Không đưa test source vào production scope không có nghĩa bỏ qua kiểm tra chất lượng test. Có thể áp dụng rule phù hợp để tìm:

- Assertion thiếu hoặc kiểm tra quá ít kết quả.
- Test phụ thuộc thứ tự chạy hoặc trạng thái dùng chung.
- Resource không được đóng sau test.
- Dữ liệu nhạy cảm hoặc secret hard-coded.
- Test quá phức tạp, khó hiểu hoặc có duplication không cần thiết.
- Test không ổn định do phụ thuộc thời gian, mạng hoặc môi trường.

Một số rule sản phẩm không phù hợp với test source; ví dụ rule về API công khai hoặc kiến trúc production có thể tạo noise trong test. Nên có profile hoặc tham số riêng nếu nền tảng hỗ trợ.

## 5. Xử lý annotation processor và generated source

Annotation processor chạy trong quá trình compile để đọc annotation và tạo thêm source hoặc resource. Ví dụ có thể gồm mapper implementation, metamodel hoặc mã hỗ trợ dependency injection.

### 5.1. Đường đi của generated source

~~~text
Production source + annotations
              |
              v
       Java compiler
              |
              +---- Annotation processor
              |           |
              |           v
              |    Generated source
              |           |
              +-----------+
                          |
                          v
                    Compile classes
                          |
                          v
                Production bytecode
~~~

Generated source được tạo trong một build directory và thường được biên dịch cùng source set sở hữu nó. Cần xác định generator nào tạo ra file, đầu vào nào quyết định nội dung và khi nào output được tái tạo.

### 5.2. Không chỉnh tay output được sinh

Nếu output được tạo lại mỗi lần build, chỉnh tay file generated có thể bị ghi đè. Hãy sửa schema, template, annotation hoặc generator. Nếu cần hotfix, xác định cách lưu thay đổi bền vững và kiểm tra build sạch có tái tạo đúng kết quả không.

### 5.3. Đánh giá generator và output

Có hai lớp chất lượng:

- **Generator/input:** schema, template hoặc processor có tạo ra output đúng, an toàn và tương thích không?
- **Generated output:** code sinh có hành vi quan trọng cần test hoặc có vấn đề cần scanner phát hiện không?

Nếu generator là một phần sản phẩm, cần kiểm thử generator bằng input/output mẫu và kiểm tra tương thích. Nếu generated code chứa logic runtime quan trọng, test hành vi qua API công khai hoặc test trực tiếp phần sinh ra khi phù hợp.

Không phải mọi output đều cần được review từng dòng như mã viết tay. Nhưng cần có bằng chứng rằng phiên bản generator, schema và quy trình build được kiểm soát.

## 6. Quyết định phạm vi cho từng loại phân tích

Một thư mục có thể được tính trong static analysis nhưng bị loại khỏi coverage, hoặc được đưa vào test analysis với rule khác. Vì vậy, không nên dùng một exclusion chung cho mọi công cụ.

| Phép đo/kiểm tra | Production source | Test source | Generated production source | Generated test source |
| --- | --- | --- | --- | --- |
| Static analysis | Phân tích đầy đủ theo profile sản phẩm. | Phân tích bằng rule phù hợp với test. | Phân tích nếu có logic hoặc policy yêu cầu; có thể lọc một số rule/noise. | Phân tích bằng rule phù hợp hoặc loại một số generated boilerplate có lý do. |
| Coverage denominator | Thường thuộc phạm vi đo chính. | Không cộng test classes vào coverage sản phẩm. | Quyết định theo trách nhiệm bảo trì và logic runtime. | Không cộng generated test code vào coverage sản phẩm. |
| Duplication | Theo dõi để phát hiện logic trùng lặp. | Có thể theo dõi riêng nếu hữu ích. | Boilerplate có thể tạo noise; loại trừ có kiểm soát nếu phù hợp. | Thường không nên làm sai lệch duplication của production. |
| Complexity | Dùng để review maintainability. | Dùng để nhận diện test khó hiểu. | Đánh giá theo logic thực tế và cách bảo trì. | Đánh giá nếu code sinh có logic đáng kể. |
| Security rules | Áp dụng theo bề mặt tấn công và dữ liệu sản phẩm. | Kiểm tra secret, test server và dữ liệu thử nghiệm. | Xem xét API/runtime behavior và nguồn sinh. | Kiểm tra fixture, token giả và dữ liệu test. |

Phạm vi cụ thể phụ thuộc chính sách dự án và khả năng scanner. Một generated DTO chỉ chứa trường dữ liệu có thể không cần cùng mức review với generated client có logic tạo request và xử lý lỗi.

## 7. Cấu hình phạm vi trong scanner

Scanner cần biết đâu là production source, đâu là test source và bytecode nào tương ứng. Với SonarScanner for Java, các thuộc tính thường dùng gồm:

- sonar.sources: thư mục mã sản phẩm cần phân tích.
- sonar.tests: thư mục mã kiểm thử.
- sonar.java.binaries: thư mục class files của production.
- sonar.java.test.binaries: thư mục class files của test.
- sonar.java.libraries: thư viện cần để phân giải kiểu khi phân tích, nếu cần khai báo.
- sonar.coverage.jacoco.xmlReportPaths: vị trí report JaCoCo XML.
- sonar.exclusions: loại file khỏi source analysis theo pattern.
- sonar.test.exclusions: loại file khỏi test analysis theo pattern.
- sonar.coverage.exclusions: loại file khỏi coverage metric nhưng không nhất thiết loại khỏi static analysis.

Tên thuộc tính và khả năng hỗ trợ có thể thay đổi theo scanner/plugin version. Hãy kiểm tra tài liệu của phiên bản đang dùng và xác minh log analysis.

Ví dụ cấu hình khái niệm:

~~~properties
sonar.sources=src/main/java
sonar.tests=src/test/java
sonar.java.binaries=target/classes
sonar.java.test.binaries=target/test-classes
sonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml

# Chỉ loại generated boilerplate đã được xác định khỏi coverage
sonar.coverage.exclusions=**/generated/**,**/*MapperImpl.java
~~~

Đây là ví dụ cho dự án Maven đơn giản, không phải cấu hình áp dụng cho mọi repository. Với generated source ở target/generated-sources/annotations, source path thực tế có thể được scanner lấy từ Maven project model hoặc cần cấu hình tùy cách plugin đăng ký source root. Không nên mặc định chỉ liệt kê src/main/java là đủ nếu build có thêm production source.

### 7.1. Phân biệt các kiểu exclusion

| Cấu hình | Tác động |
| --- | --- |
| Source exclusion | Loại file khỏi phân tích source; finding từ file đó có thể không xuất hiện. |
| Test exclusion | Loại file khỏi phạm vi test analysis. |
| Coverage exclusion | Loại file khỏi phép tính coverage; static analysis có thể vẫn phân tích file. |
| Duplication exclusion | Loại file khỏi phép tính duplication nếu tool hỗ trợ riêng. |
| Build/source-set exclusion | Không compile hoặc không đưa thư mục vào source set; ảnh hưởng cả build và các tool phụ thuộc build model. |

Không dùng coverage exclusion để giải quyết static-analysis noise, vì hai phép đo có phạm vi khác nhau. Không dùng source exclusion rộng để làm sạch dashboard nếu vấn đề chỉ nằm ở coverage của generated boilerplate.

### 7.2. Pattern cần hẹp và có thể kiểm chứng

Pattern như **generated/** có thể phù hợp nếu toàn bộ thư mục chỉ chứa mã sinh. Pattern như **\*\*/\*Impl.java** có thể loại nhầm implementation viết tay. Trước khi áp dụng, xem danh sách file thực tế khớp pattern và xác minh không có production logic cần phân tích.

Nên ghi lại:

- Lý do loại trừ.
- Công cụ và metric chịu ảnh hưởng.
- Thư mục/pattern cụ thể.
- Người sở hữu quyết định.
- Thời điểm xem xét lại, đặc biệt khi generator hoặc cấu trúc thư mục thay đổi.

## 8. Cấu hình Maven ở mức dự án

Maven lấy source roots và build lifecycle từ POM cùng các plugin. Một cấu hình minh họa có thể dùng compiler plugin cho annotation processor, JaCoCo để thu thập coverage và scanner Maven plugin để phân tích project model.

Ví dụ cấu hình rút gọn:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <configuration>
        <release>17</release>
        <annotationProcessorPaths>
          <!-- Khai báo processor theo dependency và phiên bản dự án -->
        </annotationProcessorPaths>
      </configuration>
    </plugin>

    <plugin>
      <groupId>org.jacoco</groupId>
      <artifactId>jacoco-maven-plugin</artifactId>
      <executions>
        <execution>
          <goals>
            <goal>prepare-agent</goal>
          </goals>
        </execution>
        <execution>
          <id>report</id>
          <phase>verify</phase>
          <goals>
            <goal>report</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

Ví dụ chỉ nêu cấu trúc và lifecycle cơ bản. Phiên bản plugin, processor dependency, cấu hình test integration và report aggregation cần được khai báo theo dự án. Nếu dùng Maven multi-module, JaCoCo có thể cần report aggregation hoặc mỗi module tạo report riêng rồi scanner tổng hợp theo cấu hình hỗ trợ.

### 8.1. Đăng ký generator output

Một plugin generator có thể tự đăng ký generated source với Maven compiler. Nếu plugin chỉ tạo file mà không đăng ký source root, compiler hoặc IDE có thể không nhận diện chúng. Có thể cần build-helper-maven-plugin hoặc cơ chế tích hợp của plugin generator để thêm source directory.

Chỉ thêm thư mục vào production source khi output thực sự thuộc production. Nếu generator tạo test source, hãy đăng ký vào test source root. Kiểm tra log compile để biết source nào được compile trong từng phase.

### 8.2. Surefire và Failsafe

Surefire thường chạy unit test trong test phase; Failsafe thường chạy integration test qua integration-test và verify. Nếu integration test dùng source set hoặc output riêng, phải bảo đảm:

- Test classes được compile đúng source set.
- Test task có classpath production phù hợp.
- JaCoCo agent được gắn vào đúng test execution.
- Execution data của các test suite được hợp nhất có kiểm soát.
- Report cuối cùng chỉ tính production classes trong phạm vi mong muốn.

Không nên giả định mọi execution data tự động được gộp. Hãy kiểm tra cấu hình JaCoCo và report XML sau khi build.

## 9. Cấu hình Gradle ở mức dự án

Gradle quản lý source set và task graph. Với Java plugin, main và test được tạo sẵn. Annotation processor có thể được khai báo trong configuration riêng để compiler dùng đúng processor và tạo generated source cho source set tương ứng.

Ví dụ minh họa:

~~~groovy
plugins {
    id 'java'
    id 'jacoco'
}

sourceSets {
    main {
        java {
            srcDirs = ['src/main/java']
        }
    }
    test {
        java {
            srcDirs = ['src/test/java']
        }
    }
}

dependencies {
    annotationProcessor 'com.example:example-processor:1.0'
    testAnnotationProcessor 'com.example:example-test-processor:1.0'
}

tasks.test {
    useJUnitPlatform()
    finalizedBy tasks.jacocoTestReport
}

tasks.jacocoTestReport {
    dependsOn tasks.test
    reports {
        xml.required = true
    }
}
~~~

Tên dependency trong ví dụ là placeholder. Thay bằng processor và phiên bản đã được dự án phê duyệt. Nếu dùng generated source từ plugin khác, kiểm tra plugin đó có tự gắn output vào source set hay cần cấu hình bổ sung.

### 9.1. Source set cho integration test

Có thể tạo source set riêng khi cần classpath và task tách biệt:

~~~groovy
sourceSets {
    integrationTest {
        java.srcDir 'src/integrationTest/java'
        resources.srcDir 'src/integrationTest/resources'
        compileClasspath += sourceSets.main.output + configurations.testRuntimeClasspath
        runtimeClasspath += output + compileClasspath
    }
}

configurations {
    integrationTestImplementation.extendsFrom testImplementation
    integrationTestRuntimeOnly.extendsFrom testRuntimeOnly
}
~~~

Đây là phần cấu hình nền; dự án còn cần task Test riêng, dependency, thứ tự chạy và tích hợp JaCoCo. Không copy nguyên đoạn vào mọi build mà chưa kiểm tra version Gradle và convention plugin đang dùng.

### 9.2. JaCoCo trong Gradle

JaCoCo thường tạo execution data và report từ class files đã được instrument. Với nhiều test task, cần xác định task nào tạo execution data, cách hợp nhất và production class directories nào được tính. Không cộng test classes vào classDirectories của report coverage sản phẩm.

Khi cấu hình excludes, hãy thao tác trên class/file tương ứng theo đúng API của JaCoCo version đang dùng. Pattern cho class file có thể khác pattern source path trong scanner; cần kiểm tra report cuối cùng để xác nhận.

## 10. Tích hợp coverage đúng phạm vi

Coverage thường có hai phần: execution data được thu thập khi test chạy và report được tạo từ dữ liệu đó cùng class files. Scanner sau đó nhập report và ánh xạ về source.

Luồng khái quát:

~~~text
Compile production source
        |
        v
Production class files
        |
        +----------------------------+
                                     |
Compile test source                 |
        |                            |
        v                            |
Run unit/integration tests           |
        |                            |
        v                            |
JaCoCo execution data ---------------+
        |
        v
Report trên production class files
        |
        v
Coverage XML
        |
        v
Scanner import + source mapping
        |
        v
Coverage metric / Quality Gate
~~~

Điểm cần kiểm tra:

- Test thực thi đúng production classes của cùng revision.
- Coverage agent được gắn vào tất cả test task cần đo.
- Report sử dụng production class directories.
- Test classes không bị đưa vào mẫu số coverage sản phẩm.
- Generated production classes được tính hoặc loại theo chính sách đã chọn.
- Report XML được tạo trước bước scanner import.
- Scanner nhận source root và bytecode tương ứng.
- Multi-module report không trộn class files của revision hoặc module khác.

### 10.1. Phân biệt coverage exclusion và analysis exclusion

Giả sử generated mapper implementation tạo nhiều dòng boilerplate. Nhóm có thể quyết định không tính các dòng đó vào coverage sản phẩm để tỷ lệ phản ánh logic do nhóm trực tiếp bảo trì. Tuy nhiên, nếu mapper chứa logic chuyển đổi có rủi ro, nhóm vẫn có thể muốn static analysis chạy trên file đó và kiểm thử hành vi qua test mapper.

Khi đó, dùng coverage exclusion hẹp cho mapper generated. Không loại file khỏi toàn bộ source analysis trừ khi có lý do riêng.

### 10.2. Coverage của integration test

Unit test và integration test có thể chạy trong các JVM hoặc task khác nhau. Nếu muốn report bao gồm cả hai, cần thu thập execution data từ từng lần chạy và hợp nhất trước khi tạo report. Hãy bảo đảm tất cả dữ liệu thuộc cùng class files và cùng revision.

Nếu integration test chạy trên service đã deploy ở một môi trường khác, coverage agent có thể cần được cấu hình trong runtime của service. Không thể giả định test client chạy từ xa sẽ tự tạo coverage cho JVM server nếu agent không được gắn vào server.

## 11. Tách rule và profile cho production/test

Mã sản phẩm và mã test có mục tiêu khác nhau nên một số rule cần được cấu hình riêng.

Ví dụ:

| Chủ đề | Production | Test |
| --- | --- | --- |
| Exception handling | Không nuốt lỗi nghiệp vụ hoặc lỗi hệ thống. | Có thể kiểm tra exception dự kiến; tránh assertion quá rộng. |
| Resource management | Đóng resource trong mọi đường thoát. | Cleanup fixture, temporary file, container và mock server. |
| Security | Kiểm soát input, authorization, secrets và dữ liệu. | Không dùng credential thật; fixture không chứa dữ liệu nhạy cảm. |
| Complexity | Giữ logic nghiệp vụ dễ bảo trì. | Giữ test dễ đọc, một test tập trung vào hành vi. |
| Duplication | Tránh lặp logic sản phẩm. | Chấp nhận một số setup lặp nhỏ nếu làm rõ intent; tránh helper tổng quát quá mức. |
| Assertions | Đảm bảo contract và invariant được giữ. | Assertion cần kiểm tra kết quả có ý nghĩa, không chỉ xác nhận test không lỗi. |

Nếu scanner chỉ hỗ trợ một profile cho cả project, có thể dùng rule parameters, test scope hoặc file-level exclusions theo khả năng công cụ. Mọi ngoại lệ cần được giới hạn và ghi lý do; không tắt toàn bộ rule chỉ để giảm cảnh báo trong test.

## 12. Tích hợp vào CI theo đúng thứ tự

Một pipeline Java có thể tổ chức như sau:

~~~text
Checkout đúng commit
        |
        v
Resolve dependencies theo lock/constraints
        |
        v
Generate source và resources
        |
        v
Compile production source + generated production source
        |
        v
Compile test source + generated test source
        |
        v
Run unit tests
        |
        v
Run integration tests (nếu thuộc pipeline)
        |
        v
Merge coverage execution data và tạo XML report
        |
        v
Static analysis với source/test scope và bytecode tương ứng
        |
        v
Import coverage report
        |
        v
Evaluate quality gate
        |
        v
Publish kết quả cho đúng commit
~~~

Scanner có thể chạy một số bước song song nếu không phụ thuộc artifact của test hoặc compile. Tuy nhiên, Java semantic analysis thường cần bytecode để phân giải kiểu; coverage import cần report đã tạo. Pipeline phải dựa trên dependency thực tế giữa các task.

### 12.1. Kiểm tra trước khi scan

Trước khi chạy scanner, xác nhận:

1. Build hoàn tất và không dùng output cũ còn sót từ revision trước.
2. Production classes tồn tại ở đúng output directory.
3. Test classes tồn tại nếu scanner cần phân tích test.
4. Generated source đã được compile và nằm trong source set dự kiến.
5. Coverage XML tồn tại, không rỗng và thuộc đúng commit.
6. Source/test scope không chồng lấn ngoài chủ đích.
7. Exclusion patterns chỉ khớp những file đã được duyệt.

### 12.2. Dùng clean build để phát hiện sai lệch

Incremental build có thể giữ generated file hoặc class file cũ sau khi schema, processor hoặc source bị xóa. Điều này làm scanner phân tích artifact không còn được tạo từ source hiện tại.

Định kỳ và trong pipeline cần thiết, chạy clean build hoặc dùng workspace sạch. So sánh danh sách generated source và class files sau build để phát hiện output mồ côi. Nếu build cache được dùng, xác minh cache key bao gồm generator version, schema và compiler inputs cần thiết.

## 13. Ví dụ cấu hình source/test scope cho scanner

Một file cấu hình scanner đơn giản có thể mô tả phạm vi:

~~~properties
# Source roots thuộc ứng dụng
sonar.sources=src/main/java,src/generated/main/java

# Test roots
sonar.tests=src/test/java,src/generated/test/java

# Bytecode
sonar.java.binaries=target/classes
sonar.java.test.binaries=target/test-classes

# Coverage report
sonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml

# Chỉ loại generated boilerplate khỏi coverage
sonar.coverage.exclusions=**/generated/dto/**,**/*MapperImpl.java
~~~

Các đường dẫn generated trong ví dụ là thư mục do dự án giả định cấu hình. Nếu generator thực tế tạo file dưới target/generated-sources/annotations hoặc build/generated/sources, hãy dùng source roots được build tool đăng ký và được scanner nhận diện. Không sao chép path ví dụ mà không kiểm tra.

Một số scanner tự lấy source/test roots từ Maven hoặc Gradle model. Trong trường hợp đó, cấu hình thủ công có thể ghi đè hoặc xung đột với build model. Ưu tiên cơ chế tích hợp chính thức của scanner, chỉ khai báo thủ công khi cần và xác minh log scope.

## 14. Kiểm chứng phạm vi bằng một bộ mẫu nhỏ

Trước khi bật quality gate bắt buộc, tạo một project/module mẫu hoặc chọn module đại diện có:

- Một class production có method được test.
- Một unit test gọi method đó.
- Một file generated production source.
- Một file generated test source nếu dự án có loại này.
- Một test fixture hoặc resource chỉ dùng trong test.

Sau khi build và scan, xác minh:

| Thành phần | Kết quả mong đợi |
| --- | --- |
| Production class | Được compile, phân tích và có thể nhận coverage từ test. |
| Test class | Được phân loại là test; không nằm trong coverage denominator của production. |
| Generated production source | Được nhận diện theo policy; không bị bỏ sót hoặc tính nhầm. |
| Generated test source | Thuộc test scope và không làm tăng coverage sản phẩm. |
| Test fixture/resource | Không bị nhận diện nhầm thành production source. |
| Coverage report | Gắn với production class files và source cùng revision. |

Kiểm tra log scanner để biết số file source/test, số class được phân tích, file bị loại và lý do. Nếu công cụ có giao diện source view, mở một file ở mỗi nhóm để xác nhận classification.

## 15. Những lỗi thường gặp

**Đưa src/test/java vào production scope:** test có thể xuất hiện như mã sản phẩm, làm sai metrics và quality gate. Khai báo test scope riêng.

**Bỏ qua generated production source:** scanner không thấy logic thực sự được compile vào ứng dụng. Kiểm tra source roots do generator tạo.

**Đưa generated test source vào production:** test helper có thể bị đóng gói hoặc phân tích sai. Đăng ký vào test source set.

**Loại toàn bộ thư mục generated khỏi mọi phép đo:** có thể che logic runtime quan trọng. Quyết định riêng cho static analysis, coverage và duplication.

**Dùng coverage exclusion để loại finding:** coverage exclusion chỉ tác động metric coverage; nó không nhất thiết loại file khỏi static analysis.

**Dùng pattern quá rộng:** pattern theo hậu tố Impl hoặc tên package có thể loại nhầm mã viết tay. Kiểm tra danh sách file khớp pattern.

**Chỉnh tay generated source:** lần build tiếp theo có thể ghi đè. Sửa schema, template hoặc processor.

**Dùng class files cũ:** incremental build giữ output từ source đã xóa. Dùng clean build và kiểm tra artifact.

**Không hợp nhất execution data từ nhiều test task:** coverage report thiếu đường chạy integration test. Cấu hình JaCoCo cho từng task và hợp nhất đúng revision.

**Nhầm test task với test source root:** tên task không quyết định source classification. Kiểm tra source set, compile task và classpath.

**Ghép report với bytecode khác revision:** source mapping và coverage có thể sai. Gắn artifact, report và source với cùng commit.

**Chỉ xem tổng phần trăm coverage:** tỷ lệ có thể thay đổi vì generated source hoặc exclusion. Kiểm tra scope, denominator và danh sách class.

## 16. Checklist tách phạm vi Java

- [ ] Production source roots và test source roots được xác định rõ.
- [ ] Generated production source và generated test source có owner/generator rõ.
- [ ] Annotation processor và generator outputs được đăng ký vào đúng source set.
- [ ] Production classes và test classes nằm ở output directories riêng.
- [ ] Scanner nhận đúng source roots, test roots và bytecode directories.
- [ ] Test source được phân tích bằng rule phù hợp thay vì bị bỏ qua toàn bộ.
- [ ] Test classes không nằm trong coverage denominator của production.
- [ ] Generated production code được xem xét riêng cho static analysis, coverage và duplication.
- [ ] Generated test code không bị phân loại nhầm thành production.
- [ ] Coverage report được tạo sau test và dùng đúng production class files.
- [ ] Execution data từ các test task được hợp nhất theo cấu hình rõ ràng.
- [ ] Exclusion có phạm vi hẹp, lý do, owner và ngày review nếu cần.
- [ ] Clean build không để lại generated source hoặc class files mồ côi.
- [ ] Multi-module report giữ được liên hệ với module và revision.
- [ ] CI log xác nhận file counts, source/test scope và coverage report.
- [ ] Quality gate chỉ được bật bắt buộc sau khi classification đã được kiểm chứng.

Tách đúng mã sản phẩm, mã kiểm thử và mã sinh giúp continuous inspection đo đúng đối tượng và cung cấp finding có ý nghĩa. Trong Java, source set, annotation processor, class output và coverage report phải được quản lý đồng bộ giữa build tool và scanner. Khi từng loại mã có phạm vi, rule và cách đo rõ ràng, nhóm có thể kiểm soát chất lượng production, cải thiện test và đánh giá mã sinh bằng bằng chứng phù hợp.
