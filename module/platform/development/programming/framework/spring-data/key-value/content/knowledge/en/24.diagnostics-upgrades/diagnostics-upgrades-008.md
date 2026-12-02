# Phân tích phụ thuộc để tìm xung đột phiên bản Spring Data

Khi một ứng dụng Spring Data KeyValue gặp lỗi khởi tạo repository hoặc lỗi liên kết class ở runtime, nguyên nhân có thể nằm ở **dependency graph**: nhiều module Spring Data được kéo vào với các phiên bản không tương thích. Các module như Spring Data Commons và Spring Data KeyValue được phát hành theo release train; việc trộn các phiên bản từ những release train khác nhau có thể làm một module gọi API mà module còn lại không cung cấp.

Cách xử lý đáng tin cậy là kiểm tra dependency graph và runtime classpath trước, xác định dependency nào đưa phiên bản xung đột vào, rồi căn chỉnh toàn bộ nhóm Spring Data bằng Spring Boot dependency management hoặc Spring Data BOM phù hợp. Chỉ thêm exclusion hoặc ép một phiên bản riêng lẻ sau khi đã hiểu đường phụ thuộc và kiểm tra tính tương thích.

## Mục tiêu

Sau bài học, bạn có thể:

- Đọc dependency tree để tìm các phiên bản Spring Data được resolve.
- Phân biệt dependency khai báo trực tiếp và dependency bắc cầu.
- Dùng Maven effective POM, dependency tree và Gradle dependencyInsight.
- Hiểu vai trò của Spring Boot BOM và Spring Data BOM.
- Nhận diện các lỗi thường liên quan đến xung đột binary như NoSuchMethodError, NoClassDefFoundError và AbstractMethodError.
- Phân biệt lỗi dependency với lỗi cấu hình repository hoặc component scanning.
- Sửa xung đột theo nguyên nhân và xác minh lại compile classpath lẫn runtime classpath.
- Nâng cấp Spring Data KeyValue theo nhóm phiên bản tương thích.

## 1. Vì sao các module Spring Data có thể xung đột?

Một ứng dụng Spring Data KeyValue có thể phụ thuộc vào nhiều module:

- Spring Data KeyValue cung cấp KeyValueTemplate, KeyValueOperations và abstraction cho adapter.
- Spring Data Commons cung cấp Repository, CrudRepository, Pageable, mapping infrastructure và query derivation.
- Các module Spring Data khác có thể được kéo vào bởi starter hoặc thư viện tích hợp.
- Spring Framework cung cấp container, bean lifecycle, conversion và các API nền tảng.
- Spring Boot dependency management có thể quản lý phiên bản Spring Framework và Spring Data tương ứng.

Các module trong cùng hệ sinh thái gọi API của nhau. Nếu compile với một phiên bản nhưng runtime lại nạp phiên bản khác, method hoặc class mà bytecode cần có thể không còn tồn tại.

Ví dụ khái niệm:

~~~mermaid
flowchart TD
    A["Ứng dụng"] --> B["spring-data-keyvalue"]
    A --> C["Một starter / module khác"]
    B --> D["spring-data-commons phiên bản A"]
    C --> E["spring-data-commons phiên bản B"]
    D --> F["API Repository / Mapping"]
    E --> F
    F --> G["Runtime classpath được resolve"]
~~~

Maven và Gradle có quy tắc resolution khác nhau. Maven thường chọn dependency gần project nhất; nếu độ sâu bằng nhau, thứ tự khai báo có thể quyết định. Gradle thường chọn version cao hơn trong các version cạnh tranh, trừ khi platform, constraint, strict version hoặc resolution rule quy định khác. Vì vậy, cần đọc lý do build tool chọn version thay vì chỉ nhìn version được ghi trong một dependency declaration.

### Dependency trực tiếp và bắc cầu

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Direct dependency | Được khai báo trực tiếp trong build file của ứng dụng | Ứng dụng khai báo spring-data-keyvalue |
| Transitive dependency | Được dependency khác kéo vào | Một module kéo spring-data-commons |
| Dependency management | Quy định phiên bản được dùng khi dependency không khai báo version hoặc khi version được quản lý | Spring Boot BOM |
| Constraint / resolution rule | Quy tắc ảnh hưởng lựa chọn phiên bản | Gradle constraint hoặc Maven dependencyManagement |

Đừng chỉ nhìn các dòng trong block dependencies. Một module không xuất hiện trực tiếp vẫn có thể nằm trong runtime classpath do dependency bắc cầu.

## 2. Xác định phiên bản nền tảng trước khi sửa

Bắt đầu bằng việc xác định:

1. Phiên bản Spring Boot (nếu ứng dụng dùng Boot).
2. Phiên bản Spring Framework đang được quản lý.
3. Phiên bản Spring Data release train mà dependency management chọn.
4. Phiên bản thực tế của spring-data-commons và spring-data-keyvalue.
5. Có module Spring Data nào khác đang kéo một phiên bản khác vào hay không.

Spring Data phát hành nhiều module theo release train. Các module cùng release train được kiểm thử và quản lý như một nhóm tương thích. Hãy ưu tiên để dependency management chọn các module Spring Data đồng bộ thay vì tự đặt version cho từng artifact.

### Spring Boot application

Khi dùng Spring Boot, Boot BOM thường là điểm quản lý phiên bản chính. Nó chọn một tập Spring Framework và Spring Data tương thích với phiên bản Boot đó.

Nếu dự án dùng Spring Boot parent hoặc plugin/dependency management của Boot, tránh thêm version riêng cho từng module Spring Data trừ khi có lý do tương thích đã được kiểm chứng.

### Ứng dụng không dùng Spring Boot

Nếu ứng dụng quản lý Spring Data trực tiếp, có thể import Spring Data BOM để căn chỉnh các module Spring Data theo cùng release train. Đồng thời cần quản lý Spring Framework và các thư viện nền tảng theo ma trận tương thích phù hợp.

Không lấy một version ngẫu nhiên từ trang artifact rồi gắn riêng cho spring-data-keyvalue trong khi giữ spring-data-commons ở release train khác.

## 3. Đọc dependency tree bằng Maven

Maven Dependency Plugin có thể hiển thị dependency graph mà Maven resolve cho project.

### Hiển thị các dependency Spring Data

~~~bash
mvn dependency:tree -Dverbose -Dincludes=org.springframework.data:*
~~~

Kết quả cho biết module nào kéo từng artifact vào và version nào được chọn. Tùy phiên bản plugin, output có thể có dòng omitted for conflict để chỉ dependency bị loại trong quá trình mediation.

Ví dụ minh họa:

~~~text
com.example:catalog:jar
+- org.springframework.data:spring-data-keyvalue:jar:4.x
|  \- org.springframework.data:spring-data-commons:jar:4.x
\- com.example:legacy-integration:jar
   \- org.springframework.data:spring-data-commons:jar:3.x
      (omitted for conflict with 4.x)
~~~

Các số version trong ví dụ chỉ minh họa hai nhánh khác nhau. Không dùng chúng làm khuyến nghị nâng cấp.

### Xem dependency tree chi tiết

~~~bash
mvn dependency:tree -Dverbose
~~~

Nếu output quá dài, lọc theo groupId hoặc artifactId cần kiểm tra:

~~~bash
mvn dependency:tree -Dverbose -Dincludes=org.springframework.data:spring-data-commons
mvn dependency:tree -Dverbose -Dincludes=org.springframework.data:spring-data-keyvalue
~~~

### Xem effective POM

Dependency tree cho biết graph đã resolve. Effective POM giúp xem các cấu hình được kế thừa và hợp nhất, bao gồm parent POM, dependencyManagement và profile đang hoạt động:

~~~bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
~~~

Tìm các mục:

- dependencyManagement cho org.springframework.data.
- Version của spring-data-commons.
- Version của spring-data-keyvalue.
- Parent hoặc imported BOM đang quản lý các phiên bản.
- Profile có ghi đè dependency management hay không.

### Xem runtime classpath

Có thể xuất classpath runtime để kiểm tra các artifact mà ứng dụng sẽ dùng khi chạy:

~~~bash
mvn dependency:build-classpath -DincludeScope=runtime -Dmdep.outputFile=target/runtime-classpath.txt
~~~

So sánh compile và runtime khi lỗi chỉ xuất hiện lúc chạy hoặc khi đóng gói. Build tool có thể có dependency khác nhau giữa các scope.

## 4. Đọc dependency graph bằng Gradle

Gradle có hai lệnh đặc biệt hữu ích:

### Xem toàn bộ runtimeClasspath

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Với Windows PowerShell, có thể gọi:

~~~powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
~~~

Tìm các dòng spring-data-commons, spring-data-keyvalue và các module Spring Data liên quan. Gradle hiển thị version được chọn và có thể ghi chú version được nâng cấp bởi conflict resolution hoặc constraint.

### Dùng dependencyInsight để tìm nguồn kéo dependency

~~~bash
./gradlew dependencyInsight --dependency spring-data-commons --configuration runtimeClasspath
~~~

Kiểm tra riêng KeyValue:

~~~bash
./gradlew dependencyInsight --dependency spring-data-keyvalue --configuration runtimeClasspath
~~~

DependencyInsight cho biết:

- Dependency nào yêu cầu artifact.
- Đường dẫn bắc cầu dẫn tới artifact.
- Các version được yêu cầu.
- Version cuối cùng được chọn.
- Constraint, platform hoặc rule nào ảnh hưởng resolution.

### Kiểm tra compileClasspath

Nếu compile thành công nhưng runtime thất bại, so sánh hai configuration:

~~~bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
~~~

Có thể có dependency được khai báo với scope hoặc configuration khác nhau. Đừng kết luận rằng compile thành công chứng minh runtime classpath tương thích.

## 5. Nhận diện lỗi do lệch phiên bản

Một số lỗi thường xuất hiện khi bytecode được biên dịch với API khác API runtime.

| Lỗi | Ý nghĩa thường gặp | Hướng điều tra |
|---|---|---|
| NoSuchMethodError | Class đã được nạp nhưng method mà caller cần không có trong class runtime | So sánh version của class khai báo method và module gọi nó |
| NoClassDefFoundError | JVM không thể nạp class cần thiết tại runtime; có thể do thiếu dependency hoặc lỗi khởi tạo trước đó | Kiểm tra runtimeClasspath và nguyên nhân gốc |
| ClassNotFoundException | Code dùng cơ chế nạp class theo tên nhưng không tìm thấy class | Kiểm tra classpath, optional dependency và classloader |
| AbstractMethodError | Runtime implementation không cung cấp method abstract mà caller yêu cầu | Kiểm tra interface và implementation có lệch binary version |
| IncompatibleClassChangeError | Cấu trúc class/interface thay đổi không tương thích với bytecode đã biên dịch | Kiểm tra module API và module implementation |
| BeanCreationException | Spring không tạo được bean; đây là wrapper, nguyên nhân có thể nằm sâu trong cause chain | Đọc toàn bộ nested cause trước khi kết luận |

### NoSuchMethodError

Ví dụ log:

~~~text
java.lang.NoSuchMethodError:
  'some.Type some.Library.someMethod(...)'
~~~

Điều này thường có nghĩa code gọi method được biên dịch với một API mà class runtime hiện tại không có. Cần xác định:

1. Class chứa method thuộc artifact nào?
2. Artifact nào được nạp tại runtime?
3. Artifact đó có đúng version mà caller được biên dịch cùng không?
4. Dependency nào kéo version runtime vào?

Sửa đúng dependency graph rồi clean/rebuild. Chỉ xóa cache IDE không sửa được version được build tool resolve.

### NoClassDefFoundError

Có thể do dependency thiếu trong runtime scope, dependency bị exclude nhầm, hoặc class không khởi tạo được ở lần đầu và JVM báo lỗi ở lần sau. Xem dòng `Caused by` đầu tiên và class name chính xác.

Nếu lỗi là `Could not initialize class`, cần tìm exception khởi tạo ban đầu. Thêm lại artifact một cách mù quáng có thể không giải quyết được nguyên nhân.

### BeanCreationException không phải lúc nào cũng là dependency conflict

Ví dụ:

- Không scan được repository package.
- Không có KeyValueTemplate bean.
- Có nhiều bean cùng type nhưng thiếu qualifier.
- Query method dùng property không tồn tại.
- Adapter không tương thích với QueryEngine.
- Dependency binary không tương thích.

Hãy đọc nested cause. Nếu nguyên nhân là `NoSuchMethodError`, điều tra classpath. Nếu là `NoSuchBeanDefinitionException`, kiểm tra bean configuration và component/repository scanning trước.

## 6. Căn chỉnh phiên bản bằng Spring Boot BOM

Trong ứng dụng Spring Boot, dùng dependency management do Boot cung cấp để quản lý phiên bản đồng bộ.

Ví dụ Maven import Boot BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${spring-boot.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>
</dependencies>
~~~

Nếu dự án đã dùng Spring Boot parent, thường không cần import lại cùng BOM. Hãy giữ một nguồn quản lý phiên bản nhất quán.

Trong Gradle:

~~~groovy
dependencies {
    implementation platform(
        "org.springframework.boot:spring-boot-dependencies:${springBootVersion}"
    )

    implementation "org.springframework.data:spring-data-keyvalue"
}
~~~

Nếu dùng Spring Boot Gradle plugin và dependency management plugin, cấu hình có thể được đơn giản hóa theo cách dự án hiện tại đang quản lý BOM. Không cần khai báo thêm một platform trùng lặp nếu plugin đã cung cấp dependency management tương ứng.

## 7. Căn chỉnh phiên bản bằng Spring Data BOM

Ứng dụng không dùng Spring Boot có thể dùng Spring Data BOM để quản lý các module Spring Data cùng release train.

Maven:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-bom</artifactId>
            <version>${spring-data.release}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>
</dependencies>
~~~

Gradle:

~~~groovy
dependencies {
    implementation platform(
        "org.springframework.data:spring-data-bom:${springDataRelease}"
    )

    implementation "org.springframework.data:spring-data-keyvalue"
}
~~~

Spring Data BOM căn chỉnh các module Spring Data mà BOM quản lý. Nó không thay thế việc quản lý Spring Framework, logging, JSON hoặc các dependency nền tảng khác nếu những thành phần đó nằm ngoài BOM.

Không import đồng thời nhiều BOM với version mâu thuẫn rồi trông chờ thứ tự khai báo giải quyết mọi vấn đề. Xác định BOM nào là nguồn quản lý chính và kiểm tra effective POM hoặc dependencyInsight sau khi thay đổi.

## 8. Vì sao không nên đặt version riêng cho từng module?

Một cấu hình như sau có thể tạo ra tổ hợp không tương thích:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
        <version>${keyvalue.version}</version>
    </dependency>

    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-commons</artifactId>
        <version>${commons.version}</version>
    </dependency>
</dependencies>
~~~

Nếu hai property trỏ tới các release train khác nhau, build có thể vẫn compile nhưng lỗi xuất hiện ở runtime hoặc khi khởi tạo repository.

Thực hành tốt:

- Ưu tiên BOM quản lý version.
- Tránh version riêng cho spring-data-commons và spring-data-keyvalue nếu không có lý do rõ ràng.
- Nếu buộc phải override, kiểm tra ma trận tương thích và release notes.
- Resolve dependency graph sau mỗi thay đổi.
- Xác minh runtime classpath, không chỉ compile.

## 9. Exclusion và force version: dùng khi có căn cứ

### Maven exclusion

Exclusion loại bỏ một dependency bắc cầu từ một nhánh cụ thể:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-integration</artifactId>
    <version>${legacy.version}</version>
    <exclusions>
        <exclusion>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-commons</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

Chỉ loại dependency nếu đã bảo đảm ứng dụng hoặc BOM khác cung cấp version thay thế tương thích. Exclusion không làm cho thư viện cũ tương thích với API mới; nó chỉ thay đổi graph.

### Gradle constraint

Có thể dùng constraint để diễn đạt version mà ứng dụng yêu cầu:

~~~groovy
dependencies {
    constraints {
        implementation("org.springframework.data:spring-data-commons") {
            version {
                require(springDataCommonsVersion)
            }
            because("Align Spring Data modules through the selected release train")
        }
    }
}
~~~

`springDataCommonsVersion` phải thuộc release train tương thích với các module Spring Data còn lại. Constraint này chỉ nên dùng khi ứng dụng có lý do cụ thể để yêu cầu version; trong đa số trường hợp, dùng platform/BOM phù hợp dễ kiểm soát hơn ép version từng artifact.

### Khi nào dùng force?

Gradle có thể ép version bằng resolution strategy, nhưng force có thể che giấu xung đột và tạo runtime mismatch. Chỉ dùng khi đã xác định thư viện nào cần version cụ thể và đã kiểm thử tương thích. Sau đó cần ghi lại lý do và có kế hoạch bỏ rule khi dependency gốc được nâng cấp.

## 10. Quy trình điều tra và sửa xung đột

Có thể áp dụng quy trình tuần tự sau:

~~~mermaid
flowchart TD
    A["Ghi lại lỗi và class/method"] --> B["Xác định artifact sở hữu class"]
    B --> C["Xem dependency tree / dependencyInsight"]
    C --> D["Tìm nhánh kéo version khác"]
    D --> E["Kiểm tra BOM và dependency management"]
    E --> F["Căn chỉnh release train"]
    F --> G["Resolve lại compile + runtime"]
    G --> H{"Còn lỗi?"}
    H -->|"Có"| I["Kiểm tra nested cause và classloader"]
    I --> C
    H -->|"Không"| J["Chạy test và đóng gói ứng dụng"]
~~~

Chi tiết từng bước:

1. **Lưu nguyên stack trace.** Ghi class, method, module và nested cause đầu tiên.
2. **Xác định artifact.** Tìm class thuộc spring-data-commons, spring-data-keyvalue hay Spring Framework.
3. **In dependency graph.** Dùng Maven dependency:tree hoặc Gradle dependencyInsight.
4. **Tìm dependency đưa version vào.** Phân biệt direct dependency và transitive path.
5. **Kiểm tra BOM.** Xem parent, imported BOM, platform, constraint và profile.
6. **Chọn một nguồn version management.** Căn chỉnh nhóm Spring Data theo release train tương thích.
7. **Sửa nguồn gốc.** Nâng cấp dependency cũ, loại dependency không cần thiết hoặc điều chỉnh BOM; chỉ dùng exclusion khi hiểu tác động.
8. **Resolve lại.** Kiểm tra compileClasspath và runtimeClasspath.
9. **Chạy kiểm thử.** Chạy unit test, integration test repository và đóng gói ứng dụng.
10. **Kiểm tra artifact chạy thực tế.** Nếu lỗi chỉ xuất hiện khi deploy, xác minh classpath trong executable JAR/container hoặc môi trường chạy.

## 11. Xác minh sau khi nâng cấp Spring Data KeyValue

Sau khi căn chỉnh version, kiểm tra cả build và hành vi:

| Kiểm tra | Điều cần xác minh |
|---|---|
| Compile | Source tương thích API mới |
| Dependency graph | Không còn module Spring Data lệch release train ngoài chủ ý |
| Runtime classpath | Artifact được nạp đúng phiên bản |
| Application context | Repository proxy và KeyValueTemplate khởi tạo thành công |
| Entity mapping | @Id và @KeySpace được nhận diện |
| CRUD | insert, find, update, delete hoạt động đúng |
| Derived queries | QueryCreator và QueryEngine tương thích |
| Adapter | Map hoặc custom adapter đáp ứng contract |
| Tests | Unit và integration tests chạy qua |
| Packaging | Executable JAR/container dùng đúng dependency đã resolve |

### Kiểm tra dependency convergence

Có thể dùng Maven Enforcer dependency convergence rule để phát hiện nhiều version của cùng một dependency trong graph. Tuy nhiên, convergence chỉ là một tín hiệu; có những dependency graph hợp lệ sử dụng version mediation có chủ ý. Đọc report và xác định module nào thực sự cần được căn chỉnh.

Với Gradle, dependencyInsight cho từng artifact và dependency locking giúp quan sát, tái lập kết quả resolution. Locking cố định kết quả đã chọn, nhưng không tự chứng minh các version đó tương thích về mặt API.

## 12. Phân biệt lỗi dependency với lỗi cấu hình ứng dụng

Không phải mọi lỗi Spring Data đều do version conflict.

| Triệu chứng | Khả năng cần kiểm tra đầu tiên |
|---|---|
| NoSuchMethodError trong package Spring Data | Version binary không tương thích |
| NoClassDefFoundError cho class Spring Data | Dependency thiếu, bị exclude hoặc runtime classpath sai |
| NoSuchBeanDefinitionException cho repository | Repository scan hoặc repository infrastructure |
| Không tìm thấy KeyValueTemplate | Bean configuration hoặc template reference |
| Repository query creation failed do property | Tên property, domain metadata hoặc query derivation |
| UnsupportedOperationException khi query | Khả năng của QueryCreator/QueryEngine/adapter |
| ClassCastException khi đọc entity | Mapping, serialization hoặc kiểu dữ liệu |
| BeanCreationException với nested LinkageError | Dependency mismatch có thể là nguyên nhân gốc |
| BeanCreationException với nested configuration error | Kiểm tra cấu hình bean và thứ tự khởi tạo |

Đọc nguyên nhân sâu nhất có ý nghĩa, nhưng cũng cần xem toàn bộ chuỗi cause để không bỏ qua exception ban đầu bị che bởi một lỗi khởi tạo khác.

## 13. Những lỗi thường gặp

**Chỉ kiểm tra dependency khai báo trực tiếp.** Dependency bắc cầu có thể kéo version xung đột. Hãy xem toàn bộ tree.

**Chỉ chạy compile.** CompileClasspath có thể khác runtimeClasspath. Kiểm tra cả hai khi lỗi xảy ra lúc chạy.

**Nâng riêng spring-data-keyvalue.** Module này có thể cần API từ Spring Data Commons cùng release train. Ưu tiên BOM.

**Import Boot BOM và Spring Data BOM với version tùy ý.** Hai nguồn quản lý có thể đưa các module vào tổ hợp không tương thích. Chọn một nguồn chính phù hợp với nền tảng.

**Thêm exclusion mà không kiểm tra nhánh khác.** Exclusion có thể làm mất class mà module khác cần. Xem lại graph sau thay đổi.

**Dùng force để che xung đột.** Force version có thể làm build qua nhưng runtime lỗi. Tìm dependency gốc và căn chỉnh đúng nhóm.

**Xóa cache trước khi kiểm tra graph.** Cache không phải nguyên nhân thường gặp khi build tool đang resolve đúng một version không tương thích. In dependency graph trước.

**Nhầm BeanCreationException với nguyên nhân gốc.** Đọc nested cause để phân biệt linkage error và cấu hình Spring.

**Cập nhật version nhưng không chạy integration test.** Compile không xác minh repository proxy, mapping, KeyValueTemplate hoặc adapter hoạt động đúng.

## 14. Tự kiểm tra

1. Vì sao Spring Data Commons và Spring Data KeyValue nên được căn chỉnh theo cùng release train?
2. Dependency bắc cầu khác dependency trực tiếp như thế nào?
3. Maven dependency:tree giúp tìm điều gì?
4. Gradle dependencyInsight cung cấp thông tin gì thêm?
5. Spring Boot BOM có vai trò gì trong quản lý version?
6. Khi nào ứng dụng không dùng Boot nên cân nhắc Spring Data BOM?
7. NoSuchMethodError thường chỉ ra vấn đề gì?
8. Vì sao compile thành công không bảo đảm runtime classpath tương thích?
9. Exclusion khác force version ở mục đích nào?
10. Sau khi sửa dependency graph, cần kiểm tra những gì ngoài compile?

**Gợi ý trả lời:** các module cùng release train được quản lý tương thích; transitive dependency được kéo bởi module khác; dependency:tree hiển thị graph và version mediation; dependencyInsight chỉ ra đường dẫn cùng lý do chọn version; Boot BOM căn chỉnh Spring Framework và Spring Data; Spring Data BOM căn chỉnh các module Spring Data khi tự quản lý; NoSuchMethodError là binary linkage mismatch; runtime classpath có thể khác compile; exclusion bỏ một nhánh còn force ép version được chọn; cần kiểm tra runtime, context, repository, mapping, query và adapter.

## Tài liệu tham khảo

- [Spring Data documentation](https://docs.spring.io/spring-data/): tài liệu các module và release train.
- [Spring Boot dependency management](https://docs.spring.io/spring-boot/reference/using/build-systems.html): quản lý dependency bằng Maven và Gradle.
- [Maven dependency mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): mediation, dependencyManagement và transitive dependencies.
- [Maven Dependency Plugin](https://maven.apache.org/plugins/maven-dependency-plugin/): dependency:tree và build-classpath.
- [Gradle dependency management](https://docs.gradle.org/current/userguide/dependency_management.html): resolution, constraints và platforms.
- [Gradle viewing dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): dependencies và dependencyInsight.

## Kết luận

Phân tích dependency graph là bước đầu tiên khi Spring Data KeyValue gặp lỗi liên kết class hoặc khởi tạo do version mismatch. Hãy xác định version thực tế của spring-data-commons và spring-data-keyvalue, tìm dependency bắc cầu kéo version khác vào, rồi căn chỉnh các module bằng Spring Boot BOM hoặc Spring Data BOM phù hợp. Sau khi sửa, kiểm tra cả compile và runtime classpath, đọc nested cause và chạy integration test để xác nhận repository proxy, KeyValueTemplate, mapping và adapter vẫn hoạt động đúng.

