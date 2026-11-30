# Loại bỏ đường dẫn nội bộ, tọa độ cục bộ và thông tin không thể truy cập công khai

Một thư viện JVM có thể build và chạy thành công trong repository của nhóm phát triển nhưng vẫn thất bại khi người dùng tải từ Maven Central. Một nguyên nhân phổ biến là **POM được phát hành chứa thông tin chỉ đúng trong môi trường nội bộ**: đường dẫn `file:/...`, dependency được cài thủ công vào `~/.m2`, parent POM chưa được publish, repository chỉ truy cập qua VPN hoặc URL SCM yêu cầu tài khoản nội bộ.

Ví dụ, ứng dụng của nhóm phát triển build được vì máy developer có thư viện `com.acme.internal:company-codec:1.0.0` trong local Maven repository. POM của thư viện public khai báo dependency đó nhưng artifact chỉ tồn tại trong kho cục bộ hoặc kho công ty không thể truy cập từ bên ngoài. Người dùng tải JAR public vẫn không thể hoàn tất dependency resolution. **Một POM phát hành phải mô tả những dependency và tài nguyên mà consumer thực sự có thể truy cập theo cách được hỗ trợ.**

Bài thuộc chương **POM xuất bản**, tập trung vào việc rà soát POM consumer-facing, loại bỏ tham chiếu nội bộ/cục bộ, bảo đảm parent và dependency có thể phân giải, cung cấp metadata công khai chính xác và kiểm tra bộ POM/JAR sau publish.

## 1. POM phát hành là hợp đồng với consumer

POM (Project Object Model) là metadata Maven sử dụng để nhận diện module, mô tả quan hệ phụ thuộc và cung cấp thông tin dự án. Với một thư viện public, POM được phân phối cùng artifact trở thành một phần của hợp đồng giữa publisher và consumer.

Một POM có thể chứa nhiều loại thông tin:

| Nhóm | Ví dụ | Consumer cần để làm gì? |
|---|---|---|
| Định danh | `groupId`, `artifactId`, `version`, `packaging` | Xác định đúng module và phiên bản |
| Dependency | `dependencies`, `scope`, `optional`, `exclusions` | Dựng dependency graph và classpath |
| Quản lý phiên bản | `dependencyManagement`, BOM, `properties` | Chọn phiên bản dependency phù hợp |
| Parent | `parent` với GAV | Kế thừa metadata và cấu hình Maven model sử dụng |
| Repository | `repositories`, `pluginRepositories` | Tìm dependency hoặc plugin khi cần |
| Mô tả dự án | `name`, `description`, `url` | Hiểu thư viện và tìm tài liệu |
| Nguồn mã | `scm`, `issueManagement` | Truy cập mã nguồn và kênh theo dõi vấn đề |
| License và chủ thể | `licenses`, `developers`, `organization` | Đánh giá điều kiện sử dụng và nguồn phát hành |
| Cấu hình build/phát hành | `build`, `profiles`, `distributionManagement` | Phục vụ publisher hoặc build; một số thông tin không cần cho consumer |

Không phải mọi cấu hình có trong POM của dự án đều phù hợp để đưa nguyên trạng vào POM public. POM phát hành cần giữ đủ metadata có ý nghĩa cho consumer, đồng thời không phụ thuộc vào file, máy chủ, credentials hoặc hệ thống riêng của publisher.

### 1.1. Phân biệt POM trong source với POM đã phát hành

Trong source repository, POM có thể chứa parent POM nội bộ, module aggregator, cấu hình Maven plugin, profile dành riêng cho CI, URL repository nội bộ, thuộc tính build được cung cấp bởi pipeline và đường dẫn local phục vụ thử nghiệm.

Những nội dung đó có thể hữu ích khi **build source trong tổ chức**. Nhưng POM mà Maven consumer tải về cần có metadata có thể phân giải trong môi trường consumer.

~~~mermaid
flowchart TD
    A["Source pom.xml<br/>parent, profile, plugin, cấu hình CI"] --> B["Build và chuẩn hóa POM"]
    B --> C["Kiểm tra POM consumer-facing"]
    C --> D["POM + JAR + sources/Javadoc"]
    D --> E["Ký và gửi quy trình phát hành"]
    E --> F["Maven Central"]
    F --> G["Consumer sạch tải GAV và dependency graph"]
~~~

Không nên chỉ đọc file `pom.xml` trong source rồi kết luận POM công bố đã sạch. Plugin flatten, profile, kế thừa parent và các thuộc tính CI có thể làm nội dung POM được đóng gói khác với file nguồn. Hãy kiểm tra **chính POM nằm trong bundle phát hành hoặc POM tải lại từ repository**.

## 2. Đường dẫn nội bộ và tọa độ local không thể đi theo artifact public

### 2.1. Không tham chiếu đường dẫn tuyệt đối trên máy phát triển

Ví dụ cấu hình không portable:

~~~xml
<dependency>
    <groupId>com.acme.local</groupId>
    <artifactId>legacy-parser</artifactId>
    <version>1.0</version>
    <scope>system</scope>
    <systemPath>C:\Users\developer\libs\legacy-parser.jar</systemPath>
</dependency>
~~~

`systemPath` trỏ tới một file trên máy đang build. Đường dẫn `C:\Users\developer\...` không tồn tại trên máy consumer Linux, runner CI khác hoặc máy của khách hàng. Dùng `/opt/company/lib/...`, `/home/build/...`, UNC path hoặc đường dẫn tương tự cũng tạo cùng vấn đề.

`system` scope là cơ chế đặc biệt và không phù hợp để phân phối dependency thông thường. Dependency kiểu này không được quản lý như artifact Maven có thể tải theo GAV từ remote repository, cũng không tạo được dependency contract portable cho consumer.

**Cách xử lý:** đưa thư viện đó vào một artifact repository mà consumer được phép truy cập, gán tọa độ ổn định, cung cấp POM phù hợp rồi khai báo dependency theo GAV. Nếu không có quyền phân phối thư viện, cần xử lý quyền sử dụng trước khi phát hành thư viện phụ thuộc vào nó.

### 2.2. Không dựa vào artifact chỉ được cài vào `~/.m2`

Ví dụ:

~~~xml
<dependency>
    <groupId>com.acme.internal</groupId>
    <artifactId>company-codec</artifactId>
    <version>1.0.0</version>
</dependency>
~~~

Đoạn khai báo nhìn có vẻ bình thường. Nhưng nếu `company-codec:1.0.0` chỉ được cài bằng `mvn install` trên máy tác giả và không tồn tại ở remote repository consumer có thể truy cập, Maven sẽ không tìm thấy dependency.

`mvn install` ghi artifact vào local repository của môi trường chạy lệnh. Nó không upload artifact cho Maven Central và không đồng bộ `~/.m2` giữa các máy.

Trước khi phát hành, hãy kiểm tra từng dependency trong POM:

1. Artifact có tồn tại trên repository dự kiến không?
2. GAV có đúng và version có phải release được publish không?
3. Consumer có quyền đọc repository đó không?
4. POM của dependency có tiếp tục tham chiếu đến parent, repository hoặc dependency nội bộ khác không?
5. Dependency có phù hợp với license và quyền phân phối của thư viện public không?

Một dependency trực tiếp public nhưng lại kéo theo một dependency bắc cầu nội bộ cũng làm consumer bên ngoài thất bại.

### 2.3. Không dùng `file:` repository trong POM phát hành

Ví dụ không phù hợp cho POM public:

~~~xml
<repositories>
    <repository>
        <id>developer-libs</id>
        <url>file:///C:/Users/developer/.m2/repository</url>
    </repository>
</repositories>
~~~

Repository `file:` có thể hữu ích cho thử nghiệm cục bộ hoặc một quy trình build có kiểm soát, nhưng đường dẫn trên chỉ tồn tại ở máy tác giả. Consumer khác không thể sử dụng nó. Đường dẫn `file:///home/build/repository` cũng không portable.

Với artifact public, dependency nên được phân phối qua repository có thể truy cập theo chính sách của consumer, thường là Maven Central hoặc repository công khai được tài liệu hóa rõ ràng. Không đưa local repository của developer vào POM được công bố.

## 3. Repository nội bộ và URL chỉ truy cập trong tổ chức

### 3.1. Rà soát `<repositories>`

POM có thể khai báo nơi Maven tìm dependency:

~~~xml
<repositories>
    <repository>
        <id>corp-release</id>
        <url>https://nexus.corp.example/repository/releases/</url>
    </repository>
</repositories>
~~~

URL ví dụ trên là endpoint nội bộ. Nếu POM này được publish công khai, consumer bên ngoài có thể không phân giải được hostname, không có VPN hoặc route mạng tới repository, không có tài khoản/quyền đọc, hoặc gặp lỗi khi Maven cố truy vấn endpoint đó trong quá trình resolve dependency.

Với thư viện được phát hành công khai lên Maven Central, không nên để POM consumer-facing phụ thuộc vào repository private. Nếu dependency thật sự chỉ có trong kho công ty, hãy xác định thư viện có thực sự đủ điều kiện để phát hành công khai hay không. Có thể cần thay dependency, phát hành dependency đó qua một repository phù hợp với quyền sử dụng, hoặc cung cấp một biến thể dành riêng cho consumer nội bộ.

**Không phải mọi URL repository đều sai.** Một repository public khác có thể được dùng nếu đó là nguồn phân phối được hỗ trợ và được tài liệu hóa. Vấn đề là consumer có truy cập được hay không và việc phụ thuộc vào endpoint đó có được chủ đích hay không.

### 3.2. Phân biệt repository đọc và điểm đến publish

| Cấu hình | Mục đích | Có nên để endpoint nội bộ trong POM public? |
|---|---|---|
| `<repositories>` | Nơi consumer tìm dependency | Không, nếu consumer public không thể truy cập |
| `<pluginRepositories>` | Nơi build tải Maven plugin | Thường không cần cho consumer của một thư viện; tránh lộ endpoint riêng |
| `<distributionManagement>` | Điểm đến publish theo Maven Deploy Plugin truyền thống | Kiểm tra kỹ; không để lộ endpoint nội bộ nếu không có lý do công khai |

Thông tin xác thực server được cấu hình trong `settings.xml`, không nên ghi mật khẩu/token vào POM. Tuy nhiên, việc không có credentials trong POM không làm cho URL private trở nên public.

Với Maven Central Publishing Portal, công cụ publish có thể sử dụng một cơ chế upload/bundle riêng. Không giả định rằng `distributionManagement` chứa URL kho công ty là thứ consumer cần để tải thư viện từ Central.

### 3.3. Không nhúng mirror nội bộ vào metadata consumer

Cấu hình mirror thường nằm trong `settings.xml` của môi trường build:

~~~xml
<mirrors>
    <mirror>
        <id>corp-mirror</id>
        <mirrorOf>*</mirrorOf>
        <url>https://nexus.corp.example/repository/maven-public/</url>
    </mirror>
</mirrors>
~~~

Mirror nội bộ có thể là cách tổ chức quản lý nguồn dependency và cache cho nhân viên. Đây là cấu hình môi trường, không phải thông tin cần đóng gói vào POM public. Consumer bên ngoài phải có thể cấu hình repository theo chính sách của họ.

## 4. Parent POM phải có thể phân giải từ bên ngoài

Một POM con có thể kế thừa từ parent:

~~~xml
<parent>
    <groupId>com.acme.build</groupId>
    <artifactId>company-parent</artifactId>
    <version>5.2.0</version>
</parent>
~~~

Trong source repository, Maven có thể tìm parent bằng `relativePath`, thường mặc định trỏ tới `../pom.xml`, hoặc bằng GAV từ local/remote repository. Nhưng khi consumer tải POM của thư viện public, đường dẫn tương đối của workspace publisher không tồn tại trên máy consumer.

Nếu parent chỉ tồn tại trong repository nội bộ hoặc chỉ được cài vào `~/.m2` của publisher, consumer có thể không dựng được effective model cho thư viện.

### 4.1. Hai cách giải quyết phổ biến

**Cách 1: Publish parent POM đến nơi consumer truy cập được.**

- Parent có GAV ổn định.
- POM parent được publish và có thể phân giải.
- Các parent kế tiếp của nó cũng phải truy cập được.
- Không còn phụ thuộc vào file trong workspace hoặc local repository riêng.

**Cách 2: Tạo POM consumer-facing đã được flatten/chuẩn hóa.**

Nếu parent chỉ phục vụ quản trị build nội bộ, có thể dùng một quy trình chuẩn hóa POM để đưa các giá trị cần thiết vào POM phát hành và loại bỏ phần kế thừa không cần thiết. Cần kiểm tra POM đầu ra, đặc biệt dependency, version, license, SCM và các trường metadata bắt buộc.

Không thể chỉ xóa `<parent>` một cách thủ công mà không bảo đảm những dependency/version được kế thừa đã được giải quyết. Nếu xóa parent khiến POM mất `dependencyManagement` hoặc properties cần thiết, consumer có thể không còn phân giải được dependency.

### 4.2. `relativePath` không phải cơ chế phân phối parent

Ví dụ:

~~~xml
<parent>
    <groupId>com.acme.build</groupId>
    <artifactId>company-parent</artifactId>
    <version>5.2.0</version>
    <relativePath>../build/parent/pom.xml</relativePath>
</parent>
~~~

`relativePath` giúp Maven tìm POM parent trong filesystem khi build source ở một cấu trúc thư mục phù hợp. Nó không upload parent lên Maven Central và không giúp consumer ở một máy khác truy cập thư mục `../build/parent`.

Với POM public, hãy bảo đảm parent GAV được publish ở nơi consumer có thể truy cập, hoặc phát hành một POM đã chuẩn hóa không còn phụ thuộc parent nội bộ.

## 5. Dependency phải có version và metadata phân giải được

### 5.1. Không để version phụ thuộc vào property chỉ tồn tại ở CI

Một POM có thể khai báo dependency version bằng property:

~~~xml
<properties>
    <codec.version>3.4.1</codec.version>
</properties>

<dependencies>
    <dependency>
        <groupId>com.example.common</groupId>
        <artifactId>codec</artifactId>
        <version>${codec.version}</version>
    </dependency>
</dependencies>
~~~

Đây là cách hợp lệ nếu property nằm trong POM mà consumer thực sự nhận được và được resolve đúng. Rủi ro xuất hiện khi version dùng property được inject chỉ trong CI, được kế thừa từ parent nội bộ chưa publish, hoặc bị để ở dạng placeholder không được giải quyết trong POM phát hành.

POM phát hành phải cho phép Maven consumer xác định được version thực tế. Không nên dựa vào một biến shell, file cấu hình private hoặc profile chỉ tồn tại trên máy publisher.

### 5.2. Maven CI-friendly versions cần được chuẩn hóa

Maven hỗ trợ một số placeholder cho version dự án, chẳng hạn `revision`, `sha1` và `changelist`. Ví dụ:

~~~xml
<version>${revision}${changelist}</version>

<properties>
    <revision>2.1.0</revision>
    <changelist></changelist>
</properties>
~~~

Trong quá trình build, publisher có thể truyền giá trị từ CI. Tuy nhiên, nếu POM publish vẫn chứa placeholder mà consumer không có cơ chế giải quyết, POM có thể không phân giải như mong đợi.

Hãy kiểm tra POM cuối cùng để bảo đảm version đã được chuẩn hóa thành giá trị release cụ thể, ví dụ `2.1.0`. Nếu dùng `flatten-maven-plugin` hoặc công cụ tương tự để xử lý CI-friendly versions, cần xác nhận cấu hình plugin và nội dung POM thực tế được install/deploy.

Không giả định mọi property Maven đều được tự động thay thế trong mọi ngữ cảnh. Điều quan trọng là POM consumer nhận được phải đủ thông tin để resolve.

### 5.3. Tránh dependency release trỏ tới SNAPSHOT hoặc version không kiểm soát

Một thư viện public release không nên vô tình phụ thuộc vào `-SNAPSHOT` chỉ tồn tại trong kho phát triển:

~~~xml
<dependency>
    <groupId>com.example.common</groupId>
    <artifactId>codec</artifactId>
    <version>3.5.0-SNAPSHOT</version>
</dependency>
~~~

Consumer có thể không có quyền hoặc không có repository snapshot tương ứng. Snapshot còn có thể thay đổi theo thời gian, làm build khó tái lập.

Với release public, ưu tiên version release cụ thể đã được publish và kiểm thử. Version range hoặc dynamic selection cũng có thể khiến cùng một POM phân giải sang các dependency khác nhau theo thời điểm; nếu sử dụng, cần có chính sách rõ ràng và kiểm thử phù hợp.

## 6. URL, SCM, issue tracker và metadata phải truy cập được

POM public thường có những trường mô tả dự án. Chúng nên giúp người dùng tìm được thông tin thật, không dẫn tới tài nguyên chỉ có trong mạng công ty.

### 6.1. `<url>` phải trỏ tới trang dự án phù hợp

~~~xml
<url>https://github.com/example-team/order-client</url>
~~~

Đây là URL minh họa. Có thể trỏ đến trang dự án, tài liệu hoặc website chính thức. Không nên để `http://jira.corp.local/browse/SDK`, `http://intranet/project/123` hay địa chỉ staging không thể truy cập công khai trong POM public.

### 6.2. SCM connection nên dùng địa chỉ có thể đọc

Ví dụ metadata SCM:

~~~xml
<scm>
    <connection>scm:git:https://github.com/example-team/order-client.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/example-team/order-client.git</developerConnection>
    <url>https://github.com/example-team/order-client</url>
    <tag>order-client-2.1.0</tag>
</scm>
~~~

Consumer thường cần đường dẫn có thể xem source, tag hoặc lịch sử phát hành. Nếu repository là private, người dùng public có thể không truy cập được. Một SSH URL yêu cầu quyền riêng không phải bằng chứng rằng mã nguồn có thể đọc công khai.

Khi dự án public, ưu tiên SCM connection và URL read-only có thể truy cập mà không cần credential cá nhân. Nếu không thể công khai source repository, cần mô tả chính xác chính sách và không tạo liên kết giả hoặc thông tin sai.

### 6.3. License, developer và issue tracker phải chính xác

~~~xml
<licenses>
    <license>
        <name>Apache License, Version 2.0</name>
        <url>https://www.apache.org/licenses/LICENSE-2.0</url>
        <distribution>repo</distribution>
    </license>
</licenses>

<developers>
    <developer>
        <id>example-team</id>
        <name>Example Team</name>
    </developer>
</developers>

<issueManagement>
    <system>GitHub Issues</system>
    <url>https://github.com/example-team/order-client/issues</url>
</issueManagement>
~~~

Tên license và URL trong ví dụ chỉ minh họa. Publisher phải khai báo license thực tế áp dụng cho source và artifact. Không chọn Apache-2.0 hoặc bất kỳ license nào chỉ vì nó phổ biến.

Không đưa email cá nhân, username nội bộ, đường dẫn ticket riêng hoặc thông tin tổ chức không được phép công khai vào metadata. Dùng thông tin nhóm/đầu mối công khai nếu phù hợp với chính sách dự án.

## 7. Không đưa credentials hoặc bí mật vào POM

POM có thể được lưu trên Maven Central, mirror, cache và máy của consumer. Vì vậy, mọi nội dung trong POM phát hành cần được xem là **công khai**.

Không ghi trực tiếp:

- username/password của repository;
- access token, API key, private key hoặc passphrase ký;
- URL có credential nhúng như `https://user:password@repo.example`;
- đường dẫn home của nhân viên hoặc runner;
- hostname, IP, tên dự án nội bộ hoặc thông tin vận hành nhạy cảm;
- thuộc tính chứa secret được inject từ CI.

Credentials dùng khi publish nên được lưu trong `settings.xml` của môi trường phát hành hoặc secret store của CI/CD, gắn với server ID phù hợp. Khóa ký và passphrase cũng phải được quản lý bằng cơ chế bảo vệ riêng. Không đưa bí mật vào `pom.xml`, `distributionManagement`, profile hoặc file properties được đóng gói.

### 7.1. Đừng chỉ tìm tên thẻ `<password>`

Bí mật có thể bị đưa vào POM qua property hoặc URL:

~~~xml
<properties>
    <internal.repo.token>example-token-value</internal.repo.token>
</properties>

<repositories>
    <repository>
        <id>private-repo</id>
        <url>https://user:secret@example.org/repository/maven/</url>
    </repository>
</repositories>
~~~

Đây là ví dụ dữ liệu giả, nhưng cho thấy tìm kiếm đơn giản theo tên `password` có thể bỏ sót token hoặc credential trong URL/property. Cần rà soát cả nội dung, URL, tên miền, đường dẫn và các giá trị được CI đưa vào.

Nếu phát hiện secret đã nằm trong POM public, cần xử lý như sự cố lộ bí mật: thu hồi/rotate credential theo quy trình tổ chức và đánh giá những nơi đã tải artifact. Không thể coi việc xóa secret khỏi source repository là đủ vì POM cũ có thể đã được phân phối và cache.

## 8. Chuẩn hóa POM phát hành bằng Flatten Maven Plugin

Một số dự án có parent nội bộ, CI-friendly version, profile hoặc cấu hình build không cần xuất hiện trong POM consumer. Có thể dùng `flatten-maven-plugin` để tạo POM đã chuẩn hóa cho install/deploy.

Plugin này có thể giúp xử lý POM consumer-facing, nhưng **không nên bật một mode rồi mặc định mọi nội dung nhạy cảm đều đã được loại bỏ**. Cần chọn chế độ phù hợp với mô hình dự án, cấu hình plugin rõ ràng và kiểm tra POM đầu ra.

Ví dụ cấu hình minh họa cho một dự án cần tạo flattened POM:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.codehaus.mojo</groupId>
            <artifactId>flatten-maven-plugin</artifactId>
            <version>1.6.0</version>
            <configuration>
                <flattenMode>oss</flattenMode>
                <updatePomFile>true</updatePomFile>
            </configuration>
            <executions>
                <execution>
                    <id>flatten</id>
                    <phase>process-resources</phase>
                    <goals>
                        <goal>flatten</goal>
                    </goals>
                </execution>
                <execution>
                    <id>flatten-clean</id>
                    <phase>clean</phase>
                    <goals>
                        <goal>clean</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

Đây là cấu hình minh họa, không phải một thiết lập bắt buộc cho mọi thư viện. Phiên bản plugin, `flattenMode`, execution phase và hành vi cập nhật POM cần được kiểm tra với phiên bản Maven/plugin thực tế của dự án. Một số dự án có thể cần giữ hoặc loại metadata khác nhau.

Sau khi chạy lifecycle phù hợp, hãy kiểm tra POM đã được chọn để install/deploy. Cụ thể:

- Parent POM nội bộ đã được loại bỏ hoặc thay bằng parent public có thể resolve chưa?
- Dependency versions có phải giá trị cụ thể và có thể tải không?
- Các trường `repositories`, `pluginRepositories`, `distributionManagement` có chứa endpoint private không?
- Các property/URL có chứa đường dẫn máy, token hoặc tên miền nội bộ không?
- `licenses`, `scm`, `developers`, `url` còn đúng và đầy đủ không?
- Consumer Maven độc lập có thể đọc POM và resolve dependency graph không?

Flattening là công cụ biến đổi mô hình POM. Nó không tự publish parent, không tạo dependency còn thiếu, không cấp quyền repository và không xác nhận license. Kiểm tra nội dung thực tế vẫn là trách nhiệm của publisher.

## 9. Kiểm tra POM trước khi phát hành

Một quy trình pre-publish tốt nên có các lớp kiểm tra.

### 9.1. Xem POM hiệu lực của dự án

~~~bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
~~~

Effective POM cho biết kết quả kế thừa parent, profile và cấu hình Maven đang áp dụng. File này hữu ích để tìm property, repository, plugin và version được kế thừa.

Tuy nhiên, **effective POM không nhất thiết giống POM cuối cùng được đóng gói sau bước flatten**. Nó là một góc nhìn của mô hình Maven tại thời điểm build. Hãy kiểm tra thêm POM thực tế trong thư mục staging/bundle publish hoặc tải lại từ repository sau phát hành.

### 9.2. Tìm dấu vết nội bộ và local

Một lượt rà soát thủ công có thể tìm các dấu hiệu:

~~~text
C:\
D:\
/Users/
/home/
/opt/company/
/root/
/.m2/repository
file:
localhost
.corp
.local
intranet
SNAPSHOT
systemPath
<scope>system</scope>
~~~

Đây là danh sách gợi ý, không phải bộ lọc đầy đủ. Một URL nội bộ có thể không chứa các chuỗi trên; ngược lại, một chuỗi `localhost` có thể xuất hiện trong tài liệu ví dụ không được publish. Hãy đánh giá ngữ cảnh và kết quả POM cuối cùng.

Có thể kết hợp kiểm tra XML bằng script hoặc policy trong CI, nhưng tránh tự động xóa mọi URL hoặc mọi `repositories` mà không hiểu vai trò của chúng. Mục tiêu là POM public có thể phân giải và metadata chính xác.

### 9.3. Kiểm tra dependency graph trong consumer

Dùng một dự án consumer tách biệt:

~~~xml
<dependency>
    <groupId>com.example.sdk</groupId>
    <artifactId>order-client</artifactId>
    <version>2.1.0</version>
</dependency>
~~~

Sau khi release đã sẵn sàng trên repository:

~~~bash
mvn -Dmaven.repo.local=./.m2-public-check dependency:tree
mvn -Dmaven.repo.local=./.m2-public-check clean verify
~~~

Lần đầu, Maven cần truy cập repository public để tải plugin và dependency. Đảm bảo runner không có artifact đã `install` thủ công và không có mirror trỏ tới kho private mà consumer public không sử dụng được.

Nếu build chỉ thành công khi dùng `settings.xml` nội bộ, cần xác định chính xác vì sao: có thể consumer đang dựa vào mirror công ty, parent private hoặc dependency private. Điều đó cần được xử lý trước khi tuyên bố thư viện có thể sử dụng công khai.

### 9.4. Kiểm tra POM tải từ Maven Central

Sau khi publish, tải POM theo GAV từ repository mà consumer sẽ dùng và xem trực tiếp:

~~~text
com/example/sdk/order-client/2.1.0/
  order-client-2.1.0.pom
  order-client-2.1.0.jar
~~~

Đối chiếu POM đó với POM đã duyệt trong bundle phát hành. Kiểm tra dependency, parent, version, URL và metadata. Có thể kiểm tra cả chữ ký/checksum của bộ artifact theo chính sách phát hành.

Đừng chỉ xác nhận Central đã nhận bundle. Một bundle có thể chứa POM hợp lệ về cú pháp nhưng vẫn có dependency không thể truy cập từ môi trường consumer.

## 10. Pipeline CI/CD: chặn POM không portable trước publish

Có thể đưa một bước `pom-audit` vào pipeline:

~~~mermaid
flowchart TD
    A["Checkout source + tag"] --> B["Build effective/flattened POM"]
    B --> C["Audit đường dẫn, URL, GAV và secrets"]
    C --> D{"POM consumer-facing đạt?"}
    D -->|"Không"| E["Fail job, sửa cấu hình"]
    D -->|"Có"| F["Build JAR và chạy test"]
    F --> G["Kiểm tra POM + artifact + chữ ký"]
    G --> H["Publish qua Central Publishing"]
    H --> I["Tạo consumer sạch, resolve dependency"]
    I --> J["Lưu kết quả và provenance"]
~~~

Các kiểm tra nên có:

| Gate | Nội dung | Khi thất bại |
|---|---|---|
| Metadata | GAV, version, packaging, license, SCM, URL | Sửa metadata dự án |
| Portability | Không có local path, `systemPath`, file repository hoặc parent không thể resolve | Thay bằng artifact/repository portable hoặc flatten có kiểm soát |
| Dependency | Mọi dependency bắc cầu có GAV/version và nguồn tải phù hợp | Publish dependency còn thiếu hoặc thay thế dependency |
| Public access | URL SCM/docs/repository dùng được theo cam kết public | Sửa URL hoặc ghi rõ giới hạn |
| Secret scan | Không có token, password, key hoặc credential trong POM/bundle | Dừng phát hành, xử lý lộ bí mật |
| Consumer test | Maven consumer sạch tải và build được | Sửa POM/bundle, tạo release mới nếu đã publish |

Một bước audit có thể kiểm tra XML và tìm các mẫu URL/path nguy cơ, nhưng cần có ngoại lệ được review cho trường hợp hợp lệ. Đặc biệt, không nên tự động xóa `distributionManagement` khỏi source POM trước khi publish nếu chính cấu hình đó đang được dùng để phát hành vào repository nội bộ; thay vào đó cần xác định rõ POM consumer-facing cuối cùng và phương thức publish.

## 11. Các tình huống thường gặp

### Tình huống A: Developer build được, consumer public báo thiếu artifact

POM public phụ thuộc `com.acme.internal:company-codec:1.0.0`. Máy developer có artifact trong `~/.m2`; người dùng bên ngoài không có quyền kho công ty.

**Nguyên nhân:** Local install che giấu dependency chưa được phân phối công khai.

**Xử lý:** Xác định quyền phân phối, publish dependency đến nguồn consumer có thể truy cập hoặc thay bằng dependency public phù hợp. Build consumer trong local repository mới để xác nhận.

### Tình huống B: POM con có parent nội bộ

Source POM kế thừa `com.acme.build:company-parent:5.2.0`. Build trong monorepo thành công nhưng consumer không resolve được parent.

**Nguyên nhân:** Parent chỉ có trong workspace hoặc kho private.

**Xử lý:** Publish parent và chuỗi parent cần thiết đến repository truy cập được, hoặc chuẩn hóa POM phát hành để các giá trị cần thiết được thể hiện đầy đủ. Kiểm tra POM thực tế sau flatten.

### Tình huống C: POM chứa URL repository công ty

Consumer bên ngoài tải JAR nhưng Maven cố truy cập `https://nexus.corp.example/...` để lấy dependency bắc cầu và thất bại.

**Nguyên nhân:** POM công bố chứa repository chỉ nội bộ.

**Xử lý:** Loại endpoint private khỏi POM consumer-facing nếu không phải nguồn được hỗ trợ cho consumer; đảm bảo dependency được publish ở nơi phù hợp và kiểm thử lại từ môi trường sạch.

### Tình huống D: POM không có secret rõ ràng nhưng lộ token trong URL

Một URL repository có dạng `https://user:token@repo.example/...`. Secret có thể được lưu trong POM public và cache.

**Xử lý:** Dừng phát hành, thu hồi/rotate token, đánh giá phạm vi lộ và sửa pipeline để credentials chỉ tồn tại trong secret store/`settings.xml` của publisher. Nếu artifact đã publish, không giả định xóa source POM sẽ xóa được mọi bản sao đã tải.

### Tình huống E: Dùng CI-friendly version nhưng POM public còn placeholder

Source build dùng `revision` được truyền từ CI. POM publish vẫn để `${revision}` mà consumer không có property tương ứng.

**Xử lý:** Chuẩn hóa version trong POM phát hành, kiểm tra POM trong bundle và xác nhận consumer resolve đúng GAV. Đừng chỉ kiểm tra log build của publisher.

## 12. Bài tập rà soát POM

Giả sử nhóm chuẩn bị publish `com.example.sdk:order-client:2.1.0`. POM source có những chi tiết:

~~~xml
<parent>
    <groupId>com.acme.build</groupId>
    <artifactId>company-parent</artifactId>
    <version>5.2.0</version>
    <relativePath>../build/parent/pom.xml</relativePath>
</parent>

<repositories>
    <repository>
        <id>corp</id>
        <url>https://nexus.corp.example/repository/public/</url>
    </repository>
</repositories>

<dependencies>
    <dependency>
        <groupId>com.acme.internal</groupId>
        <artifactId>company-codec</artifactId>
        <version>1.0.0</version>
    </dependency>
</dependencies>
~~~

Hãy xác định:

1. Parent POM có thể được consumer public phân giải không? Vì sao `relativePath` không đủ?
2. Endpoint `nexus.corp.example` có thể gây tác động gì khi Maven consumer resolve dependency?
3. `company-codec:1.0.0` đã có trong local repository của publisher có chứng minh consumer tải được không?
4. Nếu parent chỉ phục vụ quản trị build, nhóm có thể dùng phương pháp nào để tạo POM consumer-facing?
5. Ngoài ba mục trên, cần rà soát các trường nào để phát hiện thông tin nội bộ hoặc bí mật?
6. Làm thế nào chứng minh POM cuối cùng trong Central có thể được dùng độc lập?

**Gợi ý:** Kiểm tra parent GAV ở repository public; publish parent hoặc flatten/chuẩn hóa POM. `relativePath` chỉ giúp Maven tìm parent trong filesystem của source build. Repository nội bộ có thể không truy cập được từ consumer public. Local install không phải publish. Rà soát `systemPath`, `file:` repository, `distributionManagement`, SCM, URL, properties, credentials và version placeholder. Cuối cùng tải POM từ Central và build một consumer độc lập với local repository sạch.

Với thư viện JVM public, hãy xem POM phát hành như **hợp đồng phân phối có thể được tải về và sử dụng độc lập**. POM cần định danh đúng artifact, mô tả dependency có thể phân giải, trỏ tới tài liệu và nguồn mã phù hợp, đồng thời không dựa vào đường dẫn local, parent private hoặc thông tin xác thực của publisher. Kiểm tra POM thực tế sau chuẩn hóa và thử consumer sạch trước khi phát hành giúp tránh trường hợp JAR đã có trên Maven Central nhưng người dùng không thể sử dụng nó.
