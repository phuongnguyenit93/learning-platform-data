# Khai báo dependency và vai trò của bộ phân giải phiên bản

Một ứng dụng hiếm khi chỉ gồm mã nguồn do nhóm phát triển tự viết. Nó thường sử dụng thư viện để xử lý JSON, truy cập cơ sở dữ liệu, giao tiếp HTTP, ghi log, kiểm thử hoặc tích hợp với framework. Các thư viện đó lại có thể phụ thuộc vào những thư viện khác. Nếu phải tự tải từng tệp JAR, xác định thứ tự classpath và theo dõi mọi phiên bản bằng tay, việc build nhanh chóng trở nên khó quản lý.

Các công cụ như Maven và Gradle cho phép **khai báo dependency**: dự án nêu thư viện nào cần dùng, trong phạm vi nào và với những ràng buộc phiên bản nào. Bộ phân giải dependency (dependency resolver) đọc các khai báo và metadata từ repository, lần theo dependency bắc cầu, xử lý xung đột phiên bản rồi tạo tập artifact phù hợp cho từng cấu hình build.

Đây là một ví dụ của lập trình khai báo. Dự án mô tả những thành phần cần có và các ràng buộc; build tool quyết định cách tìm, chọn và kết nối chúng. Người phát triển vẫn có thể cấu hình quy tắc giải quyết, nhưng không phải tự viết toàn bộ chuỗi tải và nối thư viện.

## 1. Dependency là gì?

Dependency là một thành phần mà dự án cần để biên dịch, chạy, kiểm thử hoặc thực hiện một tác vụ build. Dependency có thể là:

- Thư viện Java được đóng gói thành JAR.
- Module nội bộ của cùng một hệ thống.
- Plugin mở rộng khả năng của build tool.
- Annotation processor hoặc công cụ sinh mã.
- Framework hoặc nền tảng cung cấp nhiều thư viện liên quan.
- Artifact được phát hành trong repository nội bộ hoặc repository công khai.

Ví dụ, một ứng dụng có thể cần thư viện Jackson để đọc JSON và JUnit để chạy kiểm thử. Hai dependency có mục đích khác nhau: Jackson cần trong lúc ứng dụng chạy, còn JUnit chỉ cần trong quá trình kiểm thử.

### 1.1. Khai báo dependency khác với tự tải file JAR

Nếu tự tải JAR và đặt vào thư mục lib, dự án phải tự quản lý:

- Tệp nào cần có.
- Phiên bản của từng tệp.
- Dependency bắc cầu của mỗi thư viện.
- Xung đột khi hai thư viện cần hai phiên bản khác nhau của cùng một module.
- Classpath cho compile, test và runtime.
- Cách cập nhật, kiểm tra tính toàn vẹn và lưu dấu vết nguồn tải.

Khi khai báo dependency bằng Maven hoặc Gradle, những thông tin này được biểu diễn trong build file và metadata của repository. Công cụ có thể tính toán đồ thị dependency thay cho người phát triển.

## 2. Tọa độ dependency và metadata

Để tìm một thư viện, resolver cần một định danh. Trong hệ sinh thái Maven, tọa độ phổ biến có dạng:

\[
\text{groupId}:\text{artifactId}:\text{version}
\]

Ví dụ:

~~~text
org.apache.commons:commons-lang3:3.17.0
~~~

- groupId xác định nhóm hoặc tổ chức phát hành.
- artifactId xác định artifact trong nhóm.
- version xác định phiên bản.

Trong cách viết tọa độ mở rộng của Maven, packaging và classifier là các phần tùy chọn đứng sau version:

~~~text
groupId:artifactId:version:packaging:classifier
~~~

Packaging cho biết loại artifact, chẳng hạn jar hoặc pom. Classifier phân biệt các biến thể được phát hành cùng tọa độ cơ bản, ví dụ artifact chứa source hoặc javadoc.

### 2.1. Repository và metadata

Repository là nơi lưu artifact cùng metadata mô tả chúng. Repository có thể là:

- Local repository trên máy phát triển.
- Repository công khai như Maven Central.
- Repository riêng của tổ chức.
- Repository proxy hoặc cache do doanh nghiệp quản lý.

Resolver không chỉ tải JAR. Nó còn đọc metadata để biết một module phụ thuộc vào những module nào, phiên bản nào được khai báo, artifact có classifier gì và có biến thể nào phù hợp.

Trong Maven, metadata của dependency thường được mô tả bằng POM. Trong Gradle, module metadata có thể cung cấp thông tin phong phú về variant, attribute và capability; Gradle cũng có thể đọc metadata Maven POM hoặc Ivy khi làm việc với repository tương ứng.

### 2.2. Artifact và module

Module là đơn vị dependency được nhận diện bằng tọa độ và metadata. Artifact là tệp cụ thể được tải về, chẳng hạn JAR hoặc POM. Một module có thể phát hành nhiều artifact khác nhau.

Không nên đồng nhất dependency với một file JAR duy nhất. Resolver làm việc với module và metadata trước, rồi mới chọn artifact phù hợp với cấu hình đang được giải quyết.

## 3. Khai báo dependency trong Maven

Maven mô tả cấu hình dự án trong file pom.xml. Dependency trực tiếp thường được đặt trong phần dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.17.0</version>
    </dependency>
</dependencies>
~~~

Khai báo này nói rằng dự án cần module commons-lang3 phiên bản 3.17.0 trong phạm vi mặc định compile. Maven sẽ tìm artifact trong các repository được cấu hình và đưa nó vào classpath phù hợp.

Một dependency có thể khai báo thêm scope:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.0</version>
    <scope>test</scope>
</dependency>
~~~

Scope test giới hạn dependency cho quá trình biên dịch và chạy test. Nó không được đưa vào classpath runtime thông thường của ứng dụng được đóng gói.

### 3.1. Dependency trực tiếp và bắc cầu

Dependency trực tiếp (direct dependency) là module được dự án khai báo rõ trong build file.

Dependency bắc cầu (transitive dependency) là module mà một dependency khác cần. Dự án có thể không khai báo nó trực tiếp nhưng resolver vẫn phải đưa nó vào đồ thị nếu metadata yêu cầu và quy tắc loại trừ không chặn nó.

Ví dụ:

~~~text
application
  |
  +--> library-a:1.0
  |       |
  |       +--> commons-util:2.1
  |
  +--> library-b:3.0
          |
          +--> json-core:2.0
~~~

Ứng dụng khai báo library-a và library-b. Resolver đọc metadata của chúng để biết cần thêm commons-util và json-core.

Dependency bắc cầu giúp người phát triển không phải khai báo lại toàn bộ thư viện nền tảng. Tuy nhiên, nó cũng có nghĩa một thay đổi trong thư viện cấp cao có thể làm thay đổi đồ thị dependency của ứng dụng.

### 3.2. Dependency tree

Có thể xem đồ thị dependency của Maven bằng:

~~~bash
mvn dependency:tree
~~~

Lệnh này giúp trả lời:

- Vì sao một thư viện xuất hiện trong ứng dụng?
- Nó được kéo vào bởi dependency nào?
- Có nhiều đường dẫn đến cùng một module không?
- Phiên bản nào đã được chọn?
- Scope của dependency là gì?

Khi ứng dụng có lỗi NoClassDefFoundError, xung đột API hoặc thư viện bị nâng phiên bản ngoài dự kiến, dependency tree là điểm bắt đầu hữu ích.

## 4. Khai báo dependency trong Gradle

Gradle khai báo dependency trong khối dependencies của build.gradle hoặc build.gradle.kts. Ví dụ Groovy DSL:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.0'
}
~~~

Ví dụ Kotlin DSL:

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}
~~~

Các cấu hình như implementation và testImplementation cho biết dependency thuộc classpath nào. Chúng cũng ảnh hưởng đến cách dependency được công bố khi module được dùng bởi dự án khác.

### 4.1. Các configuration thường gặp

| Configuration | Mục đích |
|---|---|
| implementation | Dependency cần cho implementation của module |
| api | Dependency thuộc API công khai của thư viện, thường dùng với plugin java-library |
| compileOnly | Cần khi biên dịch nhưng không được đưa vào runtime classpath |
| runtimeOnly | Chỉ cần khi chạy |
| testImplementation | Cần khi biên dịch mã kiểm thử |
| testRuntimeOnly | Chỉ cần khi chạy test |

Tên configuration phản ánh vai trò trong mô hình Gradle. Không nên đổi tất cả thành implementation chỉ vì đó là cấu hình quen thuộc; lựa chọn đúng giúp classpath và API công khai của module rõ ràng hơn.

### 4.2. implementation và api

Với một thư viện được dùng bởi các module khác, cần phân biệt dependency nội bộ và dependency thuộc API công khai.

Ví dụ:

~~~kotlin
plugins {
    id("java-library")
}

dependencies {
    implementation("com.example:internal-engine:2.4.0")
    api("com.example:public-model:1.8.0")
}
~~~

implementation giữ dependency ở phía triển khai của module. api biểu thị dependency mà consumer cần nhìn thấy để biên dịch khi kiểu của dependency xuất hiện trong API công khai của thư viện.

Dùng api quá rộng có thể làm lộ chi tiết triển khai và khiến thay đổi dependency ảnh hưởng nhiều consumer. Hãy dùng implementation trừ khi dependency thực sự là một phần của API công khai.

## 5. Dependency graph và dependency bắc cầu

Resolver biểu diễn dependency dưới dạng đồ thị. Các nút là module hoặc phiên bản module; các cạnh là quan hệ phụ thuộc.

Ví dụ:

~~~text
                    +--> parser:1.4
                    |
application --> web:3.0
                    |
                    +--> logging-api:2.2

application --> reporting:2.1
                    |
                    +--> parser:2.0
~~~

Trong ví dụ, parser được yêu cầu qua hai đường khác nhau: web cần 1.4 còn reporting cần 2.0. Resolver phải áp dụng chính sách xung đột để chọn phiên bản phù hợp cho cấu hình đang xét.

### 5.1. Đồ thị không phải lúc nào cũng là cây

Dependency tree thường được dùng để trình bày kết quả cho dễ đọc, nhưng cấu trúc thực tế có thể là đồ thị có nhiều đường dẫn đến cùng một module. Một module có thể được yêu cầu bởi nhiều dependency khác nhau.

Nếu mỗi đường dẫn được coi là một bản sao độc lập, classpath có thể chứa nhiều phiên bản cùng một thư viện và gây xung đột class. Vì vậy, resolver cần có chính sách chọn phiên bản và loại bỏ hoặc hợp nhất các yêu cầu trùng module theo quy tắc của công cụ.

### 5.2. Vì sao dependency bắc cầu cần được quan sát?

Một thư viện mới có thể:

- Nâng phiên bản một module nền tảng.
- Thêm một dependency có lỗ hổng bảo mật.
- Đưa vào một thư viện trùng chức năng với thư viện hiện có.
- Thay đổi classpath runtime.
- Tạo xung đột với framework hoặc container đang sử dụng.

Do đó, khi thêm hoặc nâng dependency trực tiếp, nên xem lại phần đồ thị bắc cầu thay đổi.

## 6. Vai trò của dependency resolver

Dependency resolver không đơn giản chỉ tải phiên bản được ghi trong build file. Nó thực hiện nhiều bước:

1. Đọc khai báo dependency và các configuration cần giải quyết.
2. Xác định repository và tìm metadata của module.
3. Lần theo các dependency bắc cầu.
4. Thu thập các yêu cầu và ràng buộc phiên bản.
5. Giải quyết xung đột hoặc chọn phiên bản phù hợp.
6. Xét scope, variant, classifier hoặc attribute tùy công cụ.
7. Chọn artifact cần thiết và tải về.
8. Tạo classpath hoặc tập đầu vào cho tác vụ build.

Đây là mô hình khái quát. Maven và Gradle có thuật toán, metadata model và cách biểu diễn configuration khác nhau; resolver cũng có thể cache kết quả và chỉ tải artifact khi tác vụ cần.

### 6.1. Resolver làm việc theo configuration

Một dự án không chỉ có một tập dependency duy nhất. Nó có thể có:

- Compile classpath.
- Runtime classpath.
- Test compile classpath.
- Test runtime classpath.
- Annotation processor path.
- Plugin hoặc buildscript classpath.

Một module có thể xuất hiện trong runtime nhưng không xuất hiện trong compile classpath, hoặc chỉ có mặt trong test. Vì vậy, câu hỏi “dự án đang dùng phiên bản nào?” cần đi kèm “trong configuration nào?”.

### 6.2. Dependency resolution khác với thực thi tác vụ

Khai báo dependency mô tả đầu vào cho build. Resolver tìm và chọn các thành phần cần thiết. Sau đó, task như compileJava, test hoặc package mới sử dụng các artifact đã được giải quyết.

Khai báo dependency không phải một kịch bản tuần tự chỉ dẫn tải file A rồi B rồi C. Build engine sử dụng đồ thị dependency và configuration để xác định tập đầu vào cho từng task.

## 7. Phiên bản và version selector

Một version selector xác định phiên bản hoặc tập phiên bản mà dự án chấp nhận.

### 7.1. Phiên bản cố định

Ví dụ:

~~~text
com.example:parser:2.4.1
~~~

Phiên bản cố định giúp kết quả dễ dự đoán hơn vì build file chỉ rõ phiên bản mong muốn. Tuy nhiên, nếu metadata của dependency bắc cầu hoặc plugin thay đổi, kết quả toàn bộ build vẫn có thể thay đổi nếu các thành phần khác chưa được khóa.

### 7.2. Phiên bản động và khoảng phiên bản

Một số công cụ cho phép chọn phiên bản theo khoảng hoặc mẫu động. Ví dụ Maven hỗ trợ version range; Gradle hỗ trợ dynamic version selector như 2.+ hoặc latest.release.

Ví dụ minh họa:

~~~text
Maven range: [2.1,3.0)
Gradle dynamic selector: 2.+
~~~

Các selector này linh hoạt nhưng có thể trả về phiên bản khác ở những lần build khác nhau khi repository xuất hiện bản phát hành mới. Điều đó làm giảm khả năng tái lập build.

Không nên dùng dynamic selector cho build production hoặc release cần tái lập, trừ khi có chính sách kiểm soát kết quả và cập nhật rõ ràng.

### 7.3. Semantic Versioning không phải cam kết tuyệt đối

Semantic Versioning thường biểu diễn phiên bản theo MAJOR.MINOR.PATCH:

- MAJOR: thay đổi có thể phá vỡ tương thích.
- MINOR: bổ sung chức năng tương thích ngược theo quy ước.
- PATCH: sửa lỗi tương thích ngược theo quy ước.

Nhưng không phải mọi thư viện đều tuân thủ SemVer nghiêm ngặt, và ngay cả khi tuân thủ, dependency bắc cầu có thể khiến thay đổi nhỏ tác động đến hành vi của ứng dụng. Resolver không thể thay thế việc đọc release notes, kiểm thử và đánh giá tương thích.

## 8. Xung đột phiên bản

Xung đột xảy ra khi nhiều đường dẫn trong dependency graph yêu cầu các phiên bản khác nhau của cùng một module.

Ví dụ:

~~~text
application
  +--> service-a
  |      +--> parser:1.4
  |
  +--> service-b
         +--> parser:2.0
~~~

Ứng dụng cần một phiên bản parser phù hợp với toàn bộ cấu hình đang giải quyết. Việc chọn phiên bản phụ thuộc vào resolver và các ràng buộc đã khai báo.

### 8.1. Maven: nearest definition

Maven sử dụng dependency mediation. Trong các yêu cầu phiên bản xung đột, quy tắc phổ biến là chọn dependency gần nhất trong đồ thị, tức đường dẫn có số cạnh ít hơn từ dự án gốc. Nếu hai phiên bản ở cùng độ sâu, khai báo xuất hiện trước trong POM có thể quyết định.

Ví dụ:

~~~text
application
  +--> library-a
  |      +--> parser:1.4
  |
  +--> library-b
         +--> adapter
                +--> parser:2.0
~~~

parser:1.4 gần application hơn parser:2.0, vì vậy Maven thường chọn 1.4 theo nearest definition.

Nếu khai báo parser:2.0 trực tiếp trong application, phiên bản trực tiếp đó gần hơn và có thể thắng dependency bắc cầu. Có thể dùng dependencyManagement để quản lý phiên bản một cách tập trung.

### 8.2. Gradle: conflict resolution

Gradle thường giải quyết xung đột giữa các yêu cầu phiên bản của cùng module bằng cách chọn phiên bản cao hơn trong phạm vi các yêu cầu và ràng buộc có thể thỏa mãn. Tuy nhiên, rich version constraints, strict constraints, platforms, metadata và các quy tắc tùy chỉnh có thể làm kết quả khác đi.

Không nên suy luận rằng Gradle luôn chọn phiên bản cao nhất trong mọi tình huống. Cần kiểm tra kết quả thực tế của configuration cụ thể.

### 8.3. So sánh khái quát

| Khía cạnh | Maven | Gradle |
|---|---|---|
| Mô hình khai báo | POM XML | Groovy DSL hoặc Kotlin DSL |
| Xử lý xung đột thường gặp | Nearest definition; cùng độ sâu xét thứ tự khai báo | Thường chọn phiên bản cao hơn theo các yêu cầu có thể thỏa mãn |
| Quản lý phiên bản tập trung | dependencyManagement và BOM | Constraints và platform/BOM |
| Quan sát dependency | dependency:tree | dependencies và dependencyInsight |
| Khóa phiên bản | Dùng phiên bản cố định, BOM và kiểm soát build/repository; không có lockfile tích hợp phổ quát tương đương Gradle | Có dependency locking để ghi lại kết quả đã chọn |

Đây là so sánh định hướng. Cả hai công cụ đều có thêm quy tắc về scope, metadata, exclusions và cấu hình nâng cao.

## 9. Quản lý phiên bản tập trung bằng Maven dependencyManagement

Khi nhiều module dùng chung một thư viện, khai báo version ở nhiều nơi có thể tạo ra sai lệch. Maven cho phép quản lý phiên bản tập trung:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Khối dependencyManagement quản lý thông tin mặc định cho dependency khi được khai báo ở nơi khác. Nó không tự thêm commons-lang3 vào classpath. Module vẫn phải khai báo dependency nếu thực sự sử dụng nó.

Ví dụ trong cùng POM:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
~~~

Khai báo dependency không cần ghi version vì Maven lấy version đã được quản lý.

## 10. BOM và platform

BOM (Bill of Materials) là một POM tập hợp các phiên bản được quản lý để nhiều dependency có thể dùng một bộ phiên bản tương thích.

Ví dụ import BOM trong Maven:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>3.4.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Sau khi import BOM, dependency thuộc bộ phiên bản được quản lý có thể không cần ghi version riêng:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
~~~

BOM giúp các thư viện liên quan được căn chỉnh theo một tập phiên bản đã được kiểm thử cùng nhau. Nó không tự thêm mọi dependency trong BOM vào ứng dụng.

Trong Gradle, có thể dùng platform:

~~~kotlin
dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:3.4.0"))
    implementation("org.springframework.boot:spring-boot-starter-web")
}
~~~

Platform cung cấp các constraints phiên bản cho những module mà nó quản lý. Gradle còn có enforcedPlatform, có ngữ nghĩa áp đặt phiên bản mạnh hơn trong một số trường hợp; cần hiểu ảnh hưởng của nó đến consumer trước khi dùng.

## 11. Constraints và chính sách phiên bản trong Gradle

Gradle cho phép khai báo dependency constraint mà không cần thêm module đó như một dependency trực tiếp:

~~~kotlin
dependencies {
    implementation("com.example:service-a:1.0")

    constraints {
        implementation("com.example:parser:2.4.1") {
            because("Các module trong ứng dụng cần cùng dòng parser đã kiểm thử")
        }
    }
}
~~~

Constraint tham gia quá trình giải quyết khi module tương ứng xuất hiện trong đồ thị. Nó không có nghĩa dự án luôn tải parser nếu không dependency nào cần module đó.

Có thể khai báo rich version constraint:

~~~kotlin
dependencies {
    constraints {
        implementation("com.example:parser") {
            version {
                strictly("2.4.1")
            }
        }
    }
}
~~~

strictly biểu thị một giới hạn nghiêm ngặt. Nếu các yêu cầu khác không tương thích với nó, resolver có thể báo lỗi thay vì âm thầm chọn phiên bản khác.

Các lựa chọn như prefer, require và strictly có ý nghĩa khác nhau. Hãy chọn mức ràng buộc phản ánh chính sách của dự án thay vì dùng strict cho mọi dependency.

## 12. Dependency scope và classpath

Không phải dependency nào cũng cần ở mọi giai đoạn. Scope hoặc configuration xác định dependency có mặt ở đâu.

### 12.1. Maven scopes

| Scope | Compile ứng dụng | Runtime ứng dụng | Test | Ghi chú |
|---|---|---|---|---|
| compile | Có | Có | Có | Mặc định; có tính truyền dẫn |
| runtime | Không cần cho compile chính | Có | Có | Dùng khi chỉ cần lúc chạy |
| test | Không | Không | Có | Chỉ phục vụ test |
| provided | Có | Không | Có | Môi trường chạy được kỳ vọng cung cấp |
| system | Có | Không theo cách quản lý repository thông thường | Có | Dùng đường dẫn file cục bộ; thường nên tránh |

Maven còn có scope import trong dependencyManagement để nhập BOM. Import không phải scope thông thường đặt trên một dependency JAR để đưa nó vào classpath ứng dụng.

Scope compile và runtime có thể truyền dẫn đến consumer theo quy tắc Maven. Các scope test, provided và system không truyền dẫn như dependency thông thường. provided thường dùng cho API mà môi trường triển khai cung cấp, chẳng hạn một số API servlet trong môi trường container. Nếu môi trường thực tế không cung cấp thư viện đó, ứng dụng có thể lỗi lúc chạy. system yêu cầu đường dẫn file cục bộ qua systemPath, làm build phụ thuộc vào cấu trúc máy và thường nên thay bằng repository hoặc cơ chế quản lý artifact phù hợp.

### 12.2. Gradle configurations

Gradle biểu diễn classpath qua configuration. Ví dụ:

~~~kotlin
dependencies {
    implementation("com.example:domain:1.2.0")
    runtimeOnly("org.postgresql:postgresql:42.7.4")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}
~~~

Ứng dụng biên dịch dựa trên implementation và các dependency API cần thiết; driver PostgreSQL chỉ cần lúc chạy; JUnit chỉ cần cho test. Cấu hình chính xác giúp tránh đưa công cụ kiểm thử hoặc thư viện nội bộ vào artifact runtime không cần thiết.

## 13. Exclusion và optional dependency

Đôi khi một dependency bắc cầu không phù hợp với ứng dụng. Maven cho phép loại trừ dependency đó tại cạnh khai báo:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-client</artifactId>
    <version>2.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>com.example</groupId>
            <artifactId>old-json-parser</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

Exclusion có phạm vi gắn với dependency được khai báo. Nếu old-json-parser còn được kéo vào qua một đường dẫn khác, nó vẫn có thể xuất hiện trong đồ thị.

Trong Gradle:

~~~kotlin
dependencies {
    implementation("com.example:legacy-client:2.0.0") {
        exclude(group = "com.example", module = "old-json-parser")
    }
}
~~~

Không nên loại trừ một dependency chỉ để làm build hết lỗi. Trước tiên phải xác định thư viện bị loại có được dùng lúc chạy hay không và có cần thay bằng implementation tương thích khác không.

Một số metadata cho phép khai báo dependency optional. Optional dependency không tự động có nghĩa mọi consumer đều nhận nó; consumer cần khai báo trực tiếp nếu sử dụng chức năng tương ứng. Cách diễn giải còn phụ thuộc hệ metadata và build tool.

## 14. Dependency version và dependency plugin

Trong dự án Gradle hoặc Maven, cần phân biệt:

- Dependency của ứng dụng: thư viện nằm trên compile/runtime/test classpath.
- Plugin của build tool: mở rộng hoặc cung cấp task cho quá trình build.
- Dependency của plugin: thư viện mà chính plugin cần để hoạt động.
- Annotation processor: công cụ chạy trong giai đoạn biên dịch để sinh mã hoặc kiểm tra.

Ví dụ Gradle:

~~~kotlin
plugins {
    id("java")
}

dependencies {
    implementation("com.fasterxml.jackson.core:jackson-databind:2.18.0")
    compileOnly("org.projectlombok:lombok:1.18.36")
    annotationProcessor("org.projectlombok:lombok:1.18.36")
}
~~~

Plugin java tạo các task và configuration cho dự án Java. Jackson là dependency ứng dụng. Lombok được đặt trong compileOnly để compiler nhận diện annotation trong mã nguồn và trong annotationProcessor để chạy bộ xử lý trong quá trình biên dịch; ứng dụng không cần Lombok lúc runtime.

Không nên khai báo plugin như một thư viện runtime hoặc đặt annotation processor vào implementation nếu mục đích của nó chỉ là xử lý lúc compile.

## 15. Dependency locking và build có thể tái lập

Build có thể tái lập (reproducible build) nghĩa là cùng đầu vào được kiểm soát sẽ tạo ra kết quả nhất quán theo mục tiêu của dự án. Dependency là một phần quan trọng của đầu vào.

Nếu build dùng selector động, repository thay đổi hoặc plugin không được khóa phiên bản, hai lần build từ cùng mã nguồn có thể nhận tập dependency khác nhau.

### 15.1. Gradle dependency locking

Gradle hỗ trợ dependency locking để ghi lại các phiên bản đã được chọn cho configuration được khóa:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Sau đó chạy một tác vụ build có resolve các configuration cần khóa:

~~~bash
./gradlew build --write-locks
~~~

Lock state được ghi vào file lock của dự án theo cơ chế Gradle. File này nên được review và lưu cùng mã nguồn nếu mục tiêu là tái lập kết quả giữa các máy hoặc CI.

Locking ghi lại kết quả đã chọn; nó không thay thế version constraints, kiểm tra bảo mật hoặc xác minh artifact. Khi nâng dependency, cần chủ động cập nhật lock state và review thay đổi.

### 15.2. Maven và tính tái lập

Maven không cung cấp cơ chế dependency locking tích hợp phổ quát tương đương Gradle dependency locking trong mọi dự án. Có thể cải thiện tính tái lập bằng cách:

- Khai báo phiên bản cố định cho dependency trực tiếp.
- Dùng BOM hoặc dependencyManagement để quản lý phiên bản nhất quán.
- Khai báo phiên bản plugin Maven rõ ràng.
- Dùng Maven Wrapper để thống nhất phiên bản Maven.
- Dùng repository có chính sách lưu trữ artifact ổn định.
- Theo dõi dependency tree và kiểm soát cập nhật.
- Dùng plugin hoặc công cụ bổ sung nếu dự án cần khóa kết quả giải quyết chặt hơn.

Việc cố định phiên bản trực tiếp không tự động khóa toàn bộ dependency bắc cầu nếu metadata hoặc chính sách resolver có thể thay đổi.

### 15.3. Wrapper và toolchain

Build phụ thuộc cả phiên bản công cụ và JDK. Maven Wrapper và Gradle Wrapper giúp dự án chỉ định phiên bản build tool; Java toolchain giúp mô tả JDK cần cho compile hoặc test.

Ví dụ Gradle:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}
~~~

Toolchain giúp build chọn JDK phù hợp theo cấu hình. Nó không thay thế việc kiểm soát dependency hay bảo đảm mọi máy có môi trường hệ điều hành giống hệt nhau.

## 16. Quan sát và chẩn đoán kết quả resolution

Khi build chọn một phiên bản không như mong muốn, không nên đoán theo build file. Hãy yêu cầu công cụ giải thích dependency graph.

Maven:

~~~bash
mvn dependency:tree -Dincludes=com.example:parser
~~~

Gradle:

~~~bash
./gradlew dependencyInsight --dependency parser --configuration runtimeClasspath
~~~

dependencyInsight giúp xem module được yêu cầu từ đâu, phiên bản nào được chọn và lý do lựa chọn theo thông tin resolver cung cấp.

Khi chẩn đoán, nên kiểm tra:

- Dependency trực tiếp nào đưa module vào?
- Những đường dẫn bắc cầu nào yêu cầu phiên bản khác?
- Constraint hoặc BOM nào tác động?
- Configuration nào đang được giải quyết?
- Có exclusion hoặc substitution nào không?
- Metadata được đọc từ repository nào?

## 17. Kiểm soát bảo mật và nguồn cung dependency

Dependency bên ngoài là một phần của chuỗi cung ứng phần mềm. Một thư viện có thể chứa lỗ hổng, mã độc, giấy phép không phù hợp hoặc artifact bị thay thế.

Các thực hành nên có:

- Chỉ dùng repository được tin cậy và quản lý thứ tự repository rõ ràng.
- Kiểm tra tọa độ để tránh nhầm tên module gần giống hoặc dependency bị chiếm quyền.
- Theo dõi cảnh báo lỗ hổng và cập nhật có kiểm thử.
- Xác minh checksum hoặc chữ ký artifact khi quy trình và repository hỗ trợ.
- Tạo Software Bill of Materials (SBOM) để ghi nhận thành phần được phát hành.
- Kiểm tra giấy phép theo chính sách của tổ chức.
- Hạn chế dùng phiên bản snapshot hoặc dynamic selector trong release.
- Review thay đổi dependency graph khi nâng cấp.

Không nên mặc định thư viện phổ biến luôn an toàn. Việc resolver tải được artifact chỉ chứng minh nó tìm thấy artifact theo metadata và repository; nó không chứng minh mã nguồn không có lỗ hổng.

### 17.1. Dependency confusion và typosquatting

Dependency confusion có thể xảy ra khi build lấy nhầm package cùng tên từ một repository không đáng tin thay vì repository nội bộ. Typosquatting là phát hành package có tên gần giống thư viện phổ biến để đánh lừa người dùng.

Để giảm rủi ro:

- Quy định repository nội bộ và public repository rõ ràng.
- Dùng namespace hoặc groupId có quyền sở hữu.
- Tránh khai báo repository tùy tiện trong từng module.
- Kiểm soát ai được publish artifact nội bộ.
- Review dependency mới và nguồn gốc phát hành.

## 18. Những lỗi thường gặp khi khai báo dependency

**Khai báo version động trong release.** Build có thể chọn phiên bản khác ở lần chạy sau.

**Chỉ xem dependency trực tiếp.** Lỗ hổng hoặc xung đột có thể nằm trong dependency bắc cầu.

**Nhầm scope.** Thư viện cần lúc runtime nhưng chỉ khai báo test hoặc compileOnly có thể gây lỗi khi chạy.

**Dùng api thay cho implementation ở mọi nơi.** Điều này làm lộ dependency nội bộ qua API module và tăng ảnh hưởng khi thay đổi.

**Dùng force hoặc strict constraint mà không hiểu tác động.** Có thể buộc một phiên bản không tương thích với consumer hoặc dependency khác.

**Exclusion không có phương án thay thế.** Build có thể thành công nhưng ứng dụng lỗi khi chạy do thiếu class hoặc provider.

**Không khóa phiên bản plugin.** Build tool có thể chạy plugin khác nhau giữa các môi trường.

**Cho rằng build thành công đồng nghĩa dependency an toàn.** Build chỉ xác minh được các bước đã chạy; nó không thay thế kiểm tra lỗ hổng, giấy phép và nguồn cung.

**Không kiểm thử runtime classpath.** Compile thành công không bảo đảm ứng dụng khởi động được trong môi trường triển khai.

## 19. Quy trình quản lý dependency

Một quy trình thực tế:

1. Xác định module nào thực sự cần thư viện và ở giai đoạn nào.
2. Chọn tọa độ và repository đáng tin cậy.
3. Khai báo dependency trực tiếp với configuration hoặc scope phù hợp.
4. Xem metadata và dependency bắc cầu.
5. Dùng BOM, platform hoặc dependencyManagement để quản lý nhóm phiên bản.
6. Kiểm tra xung đột bằng dependency tree hoặc dependencyInsight.
7. Chỉ thêm exclusion hoặc constraint khi có lý do rõ ràng.
8. Khóa hoặc cố định kết quả resolution theo yêu cầu tái lập.
9. Kiểm thử compile, test và runtime classpath.
10. Kiểm tra lỗ hổng, giấy phép và nguồn artifact trước khi phát hành.

## 20. Dependency resolution dưới góc nhìn khai báo

Build file mô tả:

- Module nào cần thiết.
- Phiên bản hoặc ràng buộc nào được chấp nhận.
- Dependency thuộc compile, runtime, test hay một configuration khác.
- Module nào cần được quản lý phiên bản chung.
- Những dependency bắc cầu nào cần loại trừ.
- Platform hoặc BOM nào cung cấp chính sách phiên bản.

Resolver diễn giải các mô tả đó cùng metadata repository để xây dựng đồ thị đã giải quyết. Nó có thể chọn phiên bản, kiểm tra constraint, chọn variant và tạo classpath cho từng task.

Người phát triển không nhất thiết phải ra lệnh tải từng JAR theo thứ tự. Thay vào đó, họ mô tả trạng thái dependency mong muốn và chính sách giải quyết. Tuy nhiên, kết quả cuối vẫn cần được quan sát, kiểm thử và kiểm soát nguồn cung.

## 21. Kết luận

Khai báo dependency giúp dự án mô tả các thư viện và công cụ cần thiết bằng tọa độ, phiên bản, scope và configuration. Dependency resolver đọc metadata, lần theo dependency bắc cầu, giải quyết xung đột và tạo tập artifact phù hợp cho compile, test hoặc runtime.

Maven và Gradle đều hỗ trợ khai báo dependency nhưng có cách quản lý scope và giải quyết phiên bản khác nhau. Maven thường dùng nearest definition và dependencyManagement/BOM; Gradle thường chọn phiên bản cao hơn trong phạm vi ràng buộc có thể thỏa mãn và hỗ trợ constraints, platforms cùng dependency locking. Để build đáng tin cậy, cần quan sát dependency graph, quản lý phiên bản có chủ đích, kiểm soát repository và kiểm thử cả classpath lẫn bảo mật của các artifact được đưa vào ứng dụng.
