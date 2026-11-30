# Cấu hình plugin và ghim phiên bản đã được kiểm chứng

Khi phát hành thư viện JVM lên Maven Central bằng Maven, kết quả build phụ thuộc vào nhiều plugin: biên dịch mã nguồn, chạy kiểm thử, tạo JAR nguồn, sinh Javadoc, ký artifact và gửi publication lên Central. Nếu để Maven tự chọn phiên bản plugin hoặc để mỗi module khai báo một phiên bản khác nhau, cùng một source code có thể tạo kết quả khác nhau giữa máy lập trình viên và CI.

Vì vậy, dự án cần **khai báo rõ plugin nào được dùng, ghim phiên bản cụ thể và kiểm chứng bộ cấu hình trước khi release**. Việc ghim phiên bản giúp build có thể lặp lại, hỗ trợ điều tra lỗi và giảm rủi ro thay đổi ngoài ý muốn khi plugin được cập nhật.

## 1. Maven plugin tham gia vào những bước nào?

Maven điều phối quá trình build thông qua lifecycle và các plugin. Mỗi plugin cung cấp một hoặc nhiều goal; goal được gọi trực tiếp hoặc gắn với một phase trong lifecycle.

| Nhóm công việc | Plugin thường gặp | Mục đích |
| --- | --- | --- |
| Biên dịch | maven-compiler-plugin | Biên dịch Java theo release/JDK mục tiêu |
| Kiểm thử unit | maven-surefire-plugin | Chạy unit test trong phase test |
| Kiểm thử tích hợp | maven-failsafe-plugin | Chạy integration test trong các phase integration-test và verify |
| Đóng gói | maven-jar-plugin | Tạo JAR chính |
| Mã nguồn | maven-source-plugin | Tạo source JAR với classifier sources |
| Tài liệu API | maven-javadoc-plugin | Sinh Javadoc và tạo Javadoc JAR |
| Ký artifact | maven-gpg-plugin | Tạo chữ ký OpenPGP cho artifact |
| Xuất bản Central | central-publishing-maven-plugin | Đóng gói và gửi publication tới Central Portal |
| Kiểm soát build | maven-enforcer-plugin | Áp dụng các quy tắc về Maven/JDK/plugin/dependency |

Danh sách trên là những nhóm thường gặp, không có nghĩa dự án nào cũng cần khai báo tất cả. Chỉ thêm plugin phục vụ yêu cầu thực tế của thư viện; mỗi plugin thêm vào đều là một phần của chuỗi công cụ cần bảo trì.

### Plugin và dependency là hai loại khác nhau

- **Dependency** là thư viện mà mã ứng dụng hoặc thư viện đang build sử dụng.
- **Build plugin** là công cụ Maven dùng để thực hiện thao tác build, kiểm thử, đóng gói hoặc phát hành.

Plugin được khai báo trong phần build/plugins hoặc build/pluginManagement của POM. Dependency của ứng dụng được khai báo trong dependencies hoặc dependencyManagement. Không đưa Maven plugin vào dependencies chỉ để ghim phiên bản plugin.

## 2. Phân biệt pluginManagement và plugins

Đây là hai phần có mục đích khác nhau:

| Phần POM | Vai trò |
| --- | --- |
| build/pluginManagement/plugins | Lưu cấu hình và phiên bản mặc định để các module dùng khi plugin được khai báo/áp dụng |
| build/plugins | Khai báo plugin được sử dụng trong build hiện tại |

Ví dụ POM cha trong dự án multi-module:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

Module con có thể khai báo plugin để sử dụng cấu hình đã quản lý:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
        </plugin>
    </plugins>
</build>
~~~

Các phiên bản 3.13.0 và 3.5.2 ở đây là **giá trị minh họa đã được ghim trong ví dụ**, không phải tuyên bố rằng chúng là phiên bản mới nhất hoặc phù hợp với mọi JDK. Trước khi dùng cho dự án thật, phải kiểm tra compatibility, release notes và chính sách plugin của tổ chức.

Với một dự án đơn module, có thể khai báo trực tiếp phiên bản và cấu hình trong build/plugins. Với dự án nhiều module, quản lý tập trung ở POM cha giúp các module dùng cùng bộ phiên bản và giảm sai lệch.

**Lưu ý:** pluginManagement không phải nơi để giả định mọi plugin tùy chọn sẽ tự chạy. Một plugin như source hoặc Javadoc cần được khai báo/đưa vào lifecycle phù hợp để các goal của nó được thực thi.

## 3. Ghim phiên bản plugin bằng thuộc tính POM

Đặt phiên bản trong properties giúp quản lý tập trung và dễ rà soát khi nâng cấp:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <maven-compiler-plugin.version>3.13.0</maven-compiler-plugin.version>
    <maven-surefire-plugin.version>3.5.2</maven-surefire-plugin.version>
    <maven-source-plugin.version>3.3.1</maven-source-plugin.version>
    <maven-javadoc-plugin.version>3.11.2</maven-javadoc-plugin.version>
</properties>
~~~

Các plugin trong pluginManagement hoặc build/plugins có thể tham chiếu property tương ứng trong thẻ version. Ví dụ, compiler plugin dùng property maven-compiler-plugin.version thay vì lặp lại số phiên bản ở nhiều module. Khi nâng cấp, nhóm chỉ cần review thay đổi ở một nơi.

Không sử dụng giá trị động như LATEST, RELEASE hoặc version range cho build plugin trong quy trình release.

### Ghim phiên bản không có nghĩa giữ mãi một phiên bản cũ

Ghim phiên bản tạo ra một thay đổi có kiểm soát: build tiếp tục dùng phiên bản đã được duyệt cho đến khi nhóm chủ động nâng cấp. Nhóm vẫn phải theo dõi bản vá bảo mật, lỗi tương thích và hỗ trợ JDK; nếu plugin có vấn đề, hãy nâng lên phiên bản mới đã được kiểm chứng.

Một phiên bản cụ thể trong POM chỉ là **một phần của tính tái lập**. Maven runtime, JDK, cấu hình hệ điều hành, dependency của plugin và nguồn repository cũng có thể ảnh hưởng kết quả. Vì vậy cần quản lý cả Maven Wrapper, JDK/toolchain và dependency/plugin resolution theo chính sách dự án.

## 4. Chọn phiên bản plugin dựa trên bằng chứng

Không nên chọn phiên bản chỉ vì số lớn nhất hoặc vì một bài hướng dẫn cũ đang dùng nó. Với mỗi plugin, kiểm tra:

1. **Nguồn phát hành:** plugin có được phát hành bởi tổ chức/nhóm duy trì chính thức không?
2. **JDK tương thích:** plugin có chạy được với JDK dùng trên máy lập trình viên và CI không?
3. **Maven tương thích:** phiên bản plugin yêu cầu Maven tối thiểu nào?
4. **Release notes:** phiên bản mới có thay đổi cấu hình, hành vi mặc định hoặc yêu cầu migration không?
5. **Bảo mật và bảo trì:** có thông báo lỗ hổng, lỗi đã biết hoặc phiên bản được khuyến nghị thay thế không?
6. **Khả năng tích hợp:** plugin có phối hợp đúng với các plugin khác, Maven lifecycle và Central Portal flow của dự án không?
7. **Khả năng tái lập:** cùng cấu hình có build được trong môi trường CI sạch và máy phát triển theo baseline đã công bố không?

### Nguồn để kiểm chứng

- Trang tài liệu chính thức của plugin và release notes.
- Metadata/version của plugin trên Maven Central.
- Yêu cầu tương thích Maven/JDK ghi trong tài liệu phát hành.
- Build thử trên JDK/Maven Wrapper mà dự án thực sự sử dụng.
- Kiểm tra effective POM để xác nhận phiên bản Maven cuối cùng đã chọn.

Không coi kết quả tìm kiếm có trường latestVersion là khuyến nghị tự động. Phiên bản mới nhất có thể yêu cầu JDK mới hơn hoặc có thay đổi hành vi không phù hợp với baseline của thư viện.

### Lập hồ sơ phiên bản đã kiểm chứng

Một bảng quản lý ngắn có thể lưu:

| Plugin | Phiên bản được ghim | JDK/Maven đã thử | Kết quả | Người/nhóm duyệt |
| --- | --- | --- | --- | --- |
| maven-compiler-plugin | 3.13.0 (ví dụ) | JDK 17, Maven Wrapper đã ghim | Build/test thành công trong cấu hình thử | Nhóm build |
| maven-source-plugin | 3.3.1 (ví dụ) | Cùng môi trường build | Source JAR có đúng source set | Nhóm build |
| maven-javadoc-plugin | 3.11.2 (ví dụ) | Cùng môi trường build | Javadoc sinh thành công, không có lỗi bắt buộc | Nhóm API |
| central-publishing-maven-plugin | Phiên bản được dự án duyệt | Môi trường release thử nghiệm | Publication staging được tạo và kiểm tra | Nhóm release |

Các giá trị minh họa không phải kết quả kiểm thử của repository cụ thể. Khi áp dụng, thay bằng phiên bản mà nhóm đã xác minh và lưu lại môi trường cùng kết quả thử nghiệm.

## 5. Cấu hình plugin cho build thư viện

Ví dụ sau minh họa cách ghim plugin compiler, test, source và Javadoc. Phần metadata dự án được rút gọn để tập trung vào plugin:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.tools</groupId>
    <artifactId>date-kit</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-source-plugin</artifactId>
                <version>3.3.1</version>
                <executions>
                    <execution>
                        <id>attach-sources</id>
                        <phase>package</phase>
                        <goals>
                            <goal>jar-no-fork</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-javadoc-plugin</artifactId>
                <version>3.11.2</version>
                <configuration>
                    <doclint>all</doclint>
                    <failOnError>true</failOnError>
                </configuration>
                <executions>
                    <execution>
                        <id>attach-javadocs</id>
                        <phase>package</phase>
                        <goals>
                            <goal>jar</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Các phiên bản trong ví dụ là giá trị minh họa cho cách ghim. Trước khi dùng trong dự án thật, phải kiểm chứng chúng với JDK, Maven Wrapper và yêu cầu build hiện hành. Không sao chép một bộ số phiên bản vào production mà chưa chạy thử.

### Vì sao cấu hình release của compiler quan trọng?

Thuộc tính maven.compiler.release xác định API Java và bytecode mục tiêu mà thư viện cam kết hỗ trợ. Nó khác với JDK đang chạy Maven. Ví dụ build trên JDK 21 nhưng đặt release 17 có thể tạo artifact hướng tới Java 17, nếu compiler plugin và toolchain được cấu hình phù hợp.

Không nhầm maven.compiler.release với version của maven-compiler-plugin. Một giá trị điều khiển target của mã nguồn; giá trị còn lại chọn phiên bản công cụ build.

## 6. Cấu hình plugin xuất bản Maven Central

Central Publishing Maven Plugin được dùng để gửi publication lên Central Portal. Ví dụ cấu hình trong POM:

~~~xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>YOUR_VERIFIED_CENTRAL_PLUGIN_VERSION</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
    </configuration>
</plugin>
~~~

Thay YOUR_VERIFIED_CENTRAL_PLUGIN_VERSION bằng phiên bản plugin đã được kiểm tra và ghim trong dự án. Không để placeholder này trong POM phát hành. publishingServerId phải khớp server ID trong Maven settings.xml; thông tin user token được đặt trong settings, không đặt trong POM.

Ví dụ settings.xml rút gọn:

~~~xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>INJECT_TOKEN_USERNAME_AT_RUNTIME</username>
            <password>INJECT_TOKEN_PASSWORD_AT_RUNTIME</password>
        </server>
    </servers>
</settings>
~~~

Hai placeholder được thay bằng user token trong môi trường chạy. Không commit settings chứa token vào Git.

### Tách plugin phát hành khỏi plugin build

Compiler, Surefire, Source và Javadoc phục vụ tạo và kiểm tra nội dung. Central Publishing Plugin phục vụ gửi publication. GPG Plugin phục vụ ký. Tách vai trò giúp nhóm xác định lỗi thuộc giai đoạn nào và dễ kiểm tra cấu hình release.

Một cấu hình publish thành công không chứng minh artifact có source/Javadoc đúng hoặc chữ ký hợp lệ. Ngược lại, build và ký thành công cũng không chứng minh namespace, metadata hoặc credentials Central đã được thiết lập đúng.

### Kiểm soát thời điểm publish

Trước khi bật tự động publish, nhóm nên xác định rõ có cần bước review staging hay không. Trong giai đoạn đầu, có thể giữ quy trình upload/submission để người phụ trách xem lại bundle và trạng thái trước khi hoàn tất publish. Chỉ bật tự động hoàn tất khi đã kiểm thử luồng, phân quyền và cơ chế ứng phó phù hợp.

Tên goal, cấu hình và hành vi của plugin Central có thể thay đổi theo phiên bản. Luôn theo tài liệu chính thức của đúng phiên bản đã ghim; không lấy một đoạn cấu hình từ phiên bản khác rồi giả định các tham số vẫn giống nhau.

## 7. Gắn plugin vào đúng Maven lifecycle

Maven lifecycle chuẩn có các phase thường gặp:

~~~text
validate
   |
compile
   |
test
   |
package
   |
verify
   |
install
   |
deploy
~~~

Ý nghĩa:

| Phase | Mục đích |
| --- | --- |
| validate | Kiểm tra cấu trúc và thông tin đầu vào của project |
| compile | Biên dịch mã nguồn chính |
| test | Chạy unit test |
| package | Đóng gói JAR hoặc loại artifact chính |
| verify | Chạy các bước kiểm chứng bổ sung đã cấu hình |
| install | Đưa artifact vào local repository của máy build |
| deploy | Đưa artifact tới repository đích theo cấu hình |

Goal được gắn vào phase sẽ được thực thi khi Maven chạy lifecycle tới phase đó. Ví dụ source/Javadoc plugin gắn ở package để tạo artifact bổ sung trước verify; plugin ký có thể gắn vào verify theo cấu hình dự án; plugin Central tích hợp với deploy theo hướng dẫn phiên bản.

Không gắn mọi goal vào cùng một phase một cách tùy tiện. Cần đảm bảo thứ tự hợp lý: tạo artifact trước, kiểm tra nội dung, ký artifact cuối cùng rồi mới gửi publication. Nếu ký trước khi artifact được chỉnh sửa hoặc thay thế, chữ ký sẽ không còn khớp.

## 8. Kiểm chứng phiên bản và cấu hình plugin

Sau khi ghim phiên bản, cần kiểm tra POM hiệu lực và kết quả thực tế.

### 8.1. Xem effective POM

Chạy:

~~~bash
mvn help:effective-pom
~~~

Effective POM cho biết cấu hình cuối cùng sau khi Maven kết hợp POM hiện tại, parent POM, properties, profiles và plugin management. Kiểm tra:

- Mỗi plugin quan trọng có version cụ thể.
- Cấu hình compiler release đúng baseline.
- Plugin source/Javadoc có execution và phase mong muốn.
- Plugin ký và Central Publishing tham chiếu đúng cấu hình.
- Không có profile ghi đè phiên bản hoặc tắt bước kiểm tra ngoài ý muốn.

Có thể ghi kết quả ra file để review:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

Effective POM là đầu ra chẩn đoán của build, không phải file cần phát hành cùng thư viện.

### 8.2. Kiểm tra thông tin plugin

Maven Help Plugin có thể mô tả goal và tham số:

~~~bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin -Ddetail
~~~

Chỉ định phiên bản plugin cụ thể khi cần kiểm tra một bản đã ghim. Tham khảo tài liệu plugin tương ứng để xác nhận tham số và goal còn được hỗ trợ.

### 8.3. Kiểm tra build trong môi trường sạch

Chạy Maven Wrapper đã được dự án ghim:

~~~bash
./mvnw --version
./mvnw clean verify
~~~

Trên Windows có thể dùng mvnw.cmd. Kết quả cần xác nhận:

1. Maven Wrapper dùng đúng phiên bản Maven đã định.
2. JDK đúng baseline.
3. Compile và test hoàn tất.
4. JAR chính, source JAR và Javadoc JAR được tạo nếu publication yêu cầu.
5. Javadoc không có lỗi bắt buộc.
6. Chữ ký được tạo và xác minh theo chính sách.
7. Publication/staging chứa đúng POM và artifact.

Không dùng -X trên CI công khai khi chưa kiểm soát việc log credentials. Debug log có thể tiết lộ thông tin môi trường hoặc đường dẫn nhạy cảm.

## 9. Ghim Maven Wrapper và môi trường build

Plugin đã ghim vẫn có thể tạo kết quả khác nếu máy build dùng Maven hoặc JDK khác nhau. Dự án nên sử dụng Maven Wrapper để thống nhất Maven runtime:

~~~text
.mvn/
└── wrapper/
    ├── maven-wrapper.properties
    └── maven-wrapper.jar
mvnw
mvnw.cmd
~~~

Trong maven-wrapper.properties, ghim một distribution cụ thể, ví dụ:

~~~properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip
distributionSha256Sum=REPLACE_WITH_VERIFIED_SHA256
~~~

Maven 3.9.9 ở đây là ví dụ về version được chỉ định rõ, không phải khuyến nghị phiên bản hiện hành cho mọi dự án. Thay bằng phiên bản Maven đã được kiểm tra và ghim. Giá trị SHA-256 phải lấy từ nguồn phát hành đáng tin cậy và được đối chiếu độc lập; không để placeholder trong cấu hình release cuối cùng.

JDK cũng cần được quản lý bằng toolchain, image CI có tag bất biến hoặc cơ chế provisioning đã được tổ chức chuẩn hóa. Không dựa vào JDK mặc định ngẫu nhiên trên máy runner.

### Plugin dependency cũng có thể ảnh hưởng build

Một Maven plugin có thể kéo theo thư viện riêng của nó. Ghim version plugin không nhất thiết khóa mọi transitive dependency của plugin. Để kiểm soát tốt hơn:

- Dùng repository đáng tin cậy và mirror đã được quản trị.
- Theo dõi release notes và dependency của plugin.
- Dùng cơ chế kiểm soát dependency/plugin verification phù hợp với tổ chức.
- Tránh để build plugin tải từ nguồn tùy ý không được phê duyệt.
- Giữ lại thông tin build environment và phiên bản plugin trong log phát hành.

## 10. Tự động kiểm soát plugin chưa ghim phiên bản

Maven Enforcer Plugin có thể áp dụng quy tắc yêu cầu phiên bản plugin. Ví dụ cấu hình:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>YOUR_VERIFIED_ENFORCER_VERSION</version>
    <executions>
        <execution>
            <id>enforce-build-policy</id>
            <phase>validate</phase>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <requirePluginVersions/>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

Thay YOUR_VERIFIED_ENFORCER_VERSION bằng phiên bản cụ thể đã kiểm tra. Quy tắc requirePluginVersions giúp phát hiện plugin không có version được xác định theo chính sách Enforcer. Với dự án có plugin mặc định của lifecycle hoặc plugin được cung cấp từ parent, cần kiểm tra effective POM và xử lý các ngoại lệ hợp lệ thay vì bỏ qua cảnh báo hàng loạt.

Có thể bổ sung các quy tắc như yêu cầu Maven/JDK tối thiểu hoặc cấm dependency version động, tùy phiên bản Enforcer và chính sách tổ chức. Đưa rule vào validate để lỗi cấu hình được phát hiện sớm, trước khi build hoặc publish.

## 11. Quy trình nâng cấp plugin có kiểm soát

Khi cần nâng một plugin, thực hiện theo thứ tự:

1. Xác định lý do nâng: bản vá bảo mật, sửa lỗi, yêu cầu JDK mới hoặc tính năng cần thiết.
2. Đọc release notes của phiên bản mục tiêu và các phiên bản trung gian nếu có breaking change.
3. Kiểm tra yêu cầu Maven/JDK và tham số đã dùng trong POM.
4. Cập nhật đúng property hoặc pluginManagement entry; tránh thay nhiều plugin không liên quan cùng lúc.
5. Chạy build sạch, test, Javadoc và kiểm tra artifact.
6. Xem effective POM để xác nhận version mới được áp dụng đúng module.
7. Thử publication vào môi trường staging/repository kiểm tra nếu thay đổi ảnh hưởng đến ký hoặc publish.
8. Review diff và lưu lại lý do, kết quả, người duyệt.

Không nâng phiên bản plugin trực tiếp trên nhánh release mà không kiểm thử. Nếu nâng plugin làm thay đổi tên tệp, metadata, classifier hoặc chữ ký, phải xác minh lại toàn bộ bundle.

### Ví dụ thay đổi phiên bản

Trước:

~~~xml
<maven-javadoc-plugin.version>3.11.2</maven-javadoc-plugin.version>
~~~

Sau:

~~~xml
<maven-javadoc-plugin.version>NEW_VERIFIED_VERSION</maven-javadoc-plugin.version>
~~~

NEW_VERIFIED_VERSION chỉ là placeholder trong ví dụ. Trong commit thật phải thay bằng version cụ thể đã kiểm chứng; không để placeholder hoặc version range trong cấu hình release.

## 12. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Maven báo plugin version missing | Plugin chưa được ghim hoặc không nhận cấu hình từ parent | Thêm version cụ thể trong build/plugins hoặc pluginManagement và kiểm tra effective POM |
| Plugin mới chạy khác máy local và CI | Maven/JDK hoặc profile khác nhau | Dùng Maven Wrapper, chuẩn hóa JDK/toolchain và so effective POM |
| PluginManagement có cấu hình nhưng goal không chạy | Plugin chưa được khai báo/đưa vào lifecycle phù hợp | Thêm plugin vào build/plugins hoặc cấu hình execution đúng phase |
| Source/Javadoc JAR không xuất hiện | Plugin chưa được kích hoạt hoặc execution/phase sai | Kiểm tra build/plugins, goal và phase package |
| Javadoc plugin thất bại sau khi nâng JDK | Doclint hoặc API JDK thay đổi | Đọc lỗi, cập nhật comment/link và kiểm tra tương thích plugin |
| CI publish thất bại nhưng build thành công | Central plugin, server ID hoặc credentials sai | Kiểm tra publishingServerId, settings.xml và user token |
| Artifact được tạo nhưng thiếu chữ ký | GPG plugin chưa chạy hoặc khóa chưa được nạp | Kiểm tra execution/phase, GPG agent và bước verify chữ ký |
| Một module dùng version plugin khác | Parent không quản lý tập trung hoặc child ghi đè | Xem effective POM từng module, loại bỏ override không chủ đích |
| Enforcer báo plugin không có version | Plugin mặc định hoặc plugin tùy chọn chưa được quản lý | Kiểm tra plugin được kế thừa, khai báo version và cấu hình ngoại lệ có lý do |
| Nâng plugin làm thay đổi output | Plugin thay đổi mặc định hoặc cấu trúc archive | So sánh publication cũ/mới, kiểm tra POM, JAR, classifier và chữ ký |

Khi lỗi xảy ra, kiểm tra lần lượt **Maven/JDK → effective POM → phiên bản plugin → lifecycle execution → artifact output → ký → publish**. Không xử lý bằng cách bỏ toàn bộ bước kiểm tra chỉ để pipeline thành công.

## 13. Bài tập thực hành

### Bài tập 1: pluginManagement hay plugins?

POM cha khai báo maven-source-plugin trong pluginManagement. Module con chạy mvn package nhưng không tạo source JAR.

**Câu hỏi:** Cần kiểm tra điều gì?

**Đáp án:** pluginManagement lưu cấu hình/quy tắc quản lý; cần xác nhận plugin đã được khai báo/áp dụng và có execution gắn goal jar-no-fork vào phase package. Kiểm tra effective POM của module con để xem plugin và execution có hiệu lực hay không.

### Bài tập 2: Vì sao không dùng LATEST?

Một thành viên đề xuất đặt version plugin là LATEST để Maven tự dùng bản mới nhất.

**Câu hỏi:** Vì sao cách này không phù hợp cho release?

**Đáp án:** Kết quả build có thể thay đổi theo thời điểm hoặc metadata repository. Ghim một version cụ thể đã kiểm chứng giúp build ổn định và cho phép review chủ động khi nâng cấp.

### Bài tập 3: Compiler plugin và Java release

POM ghim maven-compiler-plugin ở version 3.13.0 và đặt maven.compiler.release là 17.

**Câu hỏi:** Hai con số/giá trị này mô tả cùng một thứ không?

**Đáp án:** Không. 3.13.0 là version của công cụ compiler plugin; 17 là release Java/API/bytecode mục tiêu mà project hướng tới.

### Bài tập 4: CI dùng Maven khác local

Máy lập trình viên dùng Maven 3.9.x, CI dùng Maven cài sẵn không rõ phiên bản. Build cho ra kết quả khác nhau dù POM đã ghim plugin.

**Câu hỏi:** Cần bổ sung kiểm soát gì?

**Đáp án:** Ghim Maven runtime bằng Maven Wrapper, xác minh JDK/toolchain và cấu hình CI dùng wrapper. Ghi nhận môi trường build để so sánh.

### Bài tập 5: Central plugin không xác thực

Plugin publish tham chiếu publishingServerId là central, nhưng settings.xml chỉ khai báo server ID là maven-central.

**Câu hỏi:** Sửa ở đâu?

**Đáp án:** Đồng bộ ID giữa publishingServerId và settings.xml, ví dụ đều dùng central. Giữ user token trong settings/secret store, không ghi vào POM.

### Bài tập 6: Nâng Javadoc plugin

Sau khi nâng Javadoc plugin, build bắt đầu thất bại vì comment thiếu @param và link API không hợp lệ.

**Câu hỏi:** Có nên tắt doclint ngay không?

**Đáp án:** Không nên tắt ngay. Kiểm tra thông báo lỗi, sửa tài liệu và link, xác nhận classpath/JDK tương thích. Chỉ điều chỉnh quy tắc kiểm tra khi có ngoại lệ có lý do và được review.

Một cấu hình Maven có thể bảo trì cần **ghim phiên bản plugin cụ thể, kiểm tra tính tương thích và xác nhận effective POM cùng output của từng release**. Khi Maven Wrapper, JDK, plugin build, plugin ký và plugin Central được quản lý thống nhất, quá trình phát hành thư viện JVM trở nên dễ tái lập, dễ điều tra và ít bị thay đổi bất ngờ.
