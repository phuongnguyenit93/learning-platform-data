# Tạo cấu hình phát hành riêng và kiểm tra các pha thực thi

Một dự án Maven thường có hai cách chạy: build hằng ngày để compile/test, và build phát hành để tạo đủ artifact, sources, Javadoc, chữ ký rồi gửi sản phẩm tới repository đích. Nếu cấu hình phát hành luôn chạy trong mọi build, developer có thể phải có khóa ký hoặc credential publish chỉ để chạy unit test. Nếu cấu hình publish không được kích hoạt đúng lúc, pipeline có thể tạo JAR nhưng thiếu chữ ký hoặc không upload.

Maven giải quyết việc chọn cấu hình bằng **profile**, còn việc thực thi các bước build được điều khiển bởi **lifecycle và phase**. Profile chọn plugin, property và cấu hình; lifecycle xác định thời điểm goal của plugin được chạy.

Bài thuộc chương **Xuất bản với Maven**, tập trung vào việc tạo cấu hình phát hành riêng, kích hoạt profile có chủ đích, hiểu các phase từ package đến deploy, và kiểm tra Maven thực sự đã thực hiện những bước nào trước khi công bố thư viện lên Maven Central hoặc kho Maven từ xa.

## 1. Phân biệt profile, lifecycle, phase và goal

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Profile** | Một tập cấu hình có thể được kích hoạt theo ID hoặc điều kiện | `release`, `integration-test` |
| **Lifecycle** | Chuỗi công việc có thứ tự mà Maven thực hiện | `clean`, `default`, `site` |
| **Phase** | Một điểm trong lifecycle; Maven chạy các phase trước nó theo thứ tự | `package`, `verify`, `install`, `deploy` |
| **Plugin** | Thành phần cung cấp tác vụ cho Maven | Maven Compiler Plugin, Source Plugin |
| **Goal** | Một tác vụ cụ thể của plugin | `compiler:compile`, `source:jar-no-fork`, `gpg:sign` |
| **Plugin execution** | Cách gắn goal vào phase và cấu hình tham số | Goal `gpg:sign` chạy ở phase `verify` |

Profile không tự thực thi mọi công việc. Nó bổ sung cấu hình plugin và execution. Khi profile được kích hoạt, các execution được gắn với phase tương ứng tham gia lifecycle.

Ví dụ, profile `release` bổ sung execution tạo Sources JAR:

~~~xml
<profile>
    <id>release</id>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-source-plugin</artifactId>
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
        </plugins>
    </build>
</profile>
~~~

Khi gọi `mvn package -Prelease`, Maven chạy lifecycle đến phase `package` và thực thi goal đã gắn với phase đó.

### 1.1. Profile không phải Maven Release Plugin

Các tên gọi dễ gây nhầm:

- **Maven profile** là cơ chế chọn cấu hình theo ID hoặc điều kiện kích hoạt.
- **Maven Release Plugin** hỗ trợ quy trình release theo SCM, thường có goal `release:prepare` và `release:perform`.
- **Central Publishing Maven Plugin** tích hợp quy trình gửi deployment bundle lên Central Publishing Portal.
- **Maven Deploy Plugin** triển khai artifact đến Maven repository từ xa theo cấu hình `distributionManagement`.

Một dự án có thể dùng các thành phần này trong cùng quy trình, nhưng mỗi thành phần có nhiệm vụ riêng. Chạy `mvn -Prelease` không tự tạo tag Git, không tự tăng version và cũng không tự upload nếu không có publisher được cấu hình.

## 2. Thiết kế profile phát hành có chủ đích

Một profile phát hành thường gom các tác vụ chỉ cần khi tạo release:

- Tạo Sources JAR.
- Tạo Javadoc JAR.
- Ký artifact.
- Bật cấu hình publisher.
- Kiểm tra metadata hoặc property dành cho release.

Compile, unit test và kiểm tra chất lượng cơ bản vẫn nên chạy được trong build thông thường để developer không cần token Central hoặc private key chỉ để kiểm tra thay đổi.

Ví dụ cấu trúc:

~~~xml
<profiles>
    <profile>
        <id>release</id>
        <properties>
            <maven.compiler.release>17</maven.compiler.release>
        </properties>
        <build>
            <plugins>
                <!-- Source, Javadoc, signing và publisher plugins -->
            </plugins>
        </build>
    </profile>
</profiles>
~~~

Đây là cấu trúc minh họa. Giá trị Java release cần thống nhất với baseline đã công bố của thư viện. Không đặt secret hoặc credential vào `properties` của profile.

### 2.1. Kích hoạt profile bằng ID

~~~bash
# Build thông thường, không bật release profile
mvn clean verify

# Build tới verify với cấu hình release
mvn clean verify -Prelease

# Chạy lifecycle tới deploy với cấu hình release
mvn clean deploy -Prelease
~~~

`-Prelease` kích hoạt profile có ID `release`. Có thể kích hoạt nhiều profile bằng danh sách phân tách dấu phẩy nếu dự án cần, ví dụ `-Prelease,ci`.

Với release pipeline, kích hoạt profile rõ ràng trong lệnh hoặc workflow giúp reviewer biết build đang chạy theo cấu hình nào. Không nên để profile phát hành tự kích hoạt trên mọi máy chỉ vì một điều kiện chung như hệ điều hành hoặc JDK, trừ khi đó là chủ đích đã được kiểm soát.

### 2.2. Profile có thể được kích hoạt bằng điều kiện

Maven hỗ trợ activation theo property, JDK, OS, file và một số điều kiện khác. Ví dụ:

~~~xml
<profile>
    <id>release</id>
    <activation>
        <property>
            <name>performRelease</name>
            <value>true</value>
        </property>
    </activation>
    <build>
        <!-- Cấu hình release -->
    </build>
</profile>
~~~

Khi chạy `mvn clean deploy -DperformRelease=true`, profile được kích hoạt nhờ property. Cách này hữu ích khi pipeline đã có chuẩn property thống nhất, nhưng phải bảo đảm property không vô tình được đặt trong môi trường build thông thường.

Với release quan trọng, kích hoạt bằng `-Prelease` thường dễ đọc và dễ rà soát hơn. Nếu dùng property activation, hãy ghi rõ điều kiện trong tài liệu build và kiểm tra profile đang hoạt động.

### 2.3. Cẩn trọng với `activeByDefault`

Một profile có `<activeByDefault>true</activeByDefault>` có thể được kích hoạt khi không có profile khác cùng POM được kích hoạt. Cơ chế này tiện cho cấu hình mặc định, nhưng không nên dùng để làm release profile tự bật trên máy developer.

Hãy giữ profile phát hành ở trạng thái tắt cho tới khi lệnh hoặc điều kiện release được yêu cầu. Việc này giảm khả năng một lệnh `mvn install` thông thường bất ngờ cần khóa ký hoặc credential upload.

## 3. Hiểu các lifecycle và phase cần cho release

Maven có ba lifecycle chính:

- `clean`: xóa output từ lần build trước.
- `default`: compile, test, package, install và deploy project.
- `site`: tạo site/documentation theo plugin được cấu hình.

Mỗi lifecycle có các phase theo thứ tự. Khi gọi một phase, Maven thực hiện những phase trước nó trong cùng lifecycle.

Với một dự án JAR thông thường, một số phase quan trọng của default lifecycle:

| Phase | Mục đích khái quát |
|---|---|
| `validate` | Kiểm tra project và thông tin cần thiết |
| `compile` | Biên dịch mã nguồn chính |
| `test` | Chạy unit test |
| `package` | Đóng gói artifact chính, thường là JAR |
| `verify` | Thực hiện các kiểm tra bổ sung sau package |
| `install` | Cài artifact vào local repository |
| `deploy` | Triển khai artifact đến remote repository hoặc kích hoạt publisher đã cấu hình |

~~~mermaid
flowchart TD
    A["validate"] --> B["compile"]
    B --> C["test"]
    C --> D["package"]
    D --> E["verify"]
    E --> F["install"]
    F --> G["deploy"]
~~~

Maven có nhiều phase trung gian khác, và plugin có thể gắn goal vào phase phù hợp. Sơ đồ nhấn mạnh các mốc mà release pipeline thường cần kiểm tra.

### 3.1. `clean` thuộc lifecycle riêng

Lệnh:

~~~bash
mvn clean deploy -Prelease
~~~

thực hiện lifecycle `clean` đến phase `clean`, sau đó thực hiện default lifecycle đến `deploy`. `clean` không phải phase đứng trước `validate` trong cùng default lifecycle.

Đây là lý do `clean` thường được đặt trước `verify` hoặc `deploy`: nó xóa output cũ để lần build mới không vô tình lấy file từ lần trước. Trong multi-module build, plugin clean cũng xử lý output của các module theo cấu hình dự án.

### 3.2. `verify`, `install` và `deploy` không tương đương

| Lệnh | Điểm dừng | Cài vào local repository? | Gửi remote? |
|---|---|---:|---:|
| `mvn package` | `package` | Không | Không |
| `mvn verify` | `verify` | Không | Không |
| `mvn install` | `install` | Có | Không |
| `mvn deploy` | `deploy` | Có, qua các phase trước | Có, nếu publisher/repository được cấu hình |

`verify` phù hợp để kiểm tra build, test, sources/Javadoc và chữ ký mà chưa gửi artifact đi. `install` hữu ích cho thử nghiệm local. `deploy` mới là mốc phân phối tới remote theo cơ chế đã cấu hình.

Với Central Publishing Plugin, plugin tích hợp vào deploy lifecycle để gửi deployment bundle đến Central Portal. Điều đó không có nghĩa mọi lệnh `mvn deploy` trên mọi dự án đều tự publish Central; cần cấu hình plugin và kích hoạt đúng profile.

## 4. Gắn plugin vào phase phù hợp

Plugin goal có thể được gọi trực tiếp trên command line hoặc gắn vào lifecycle bằng `<executions>`. Với release, gắn vào phase giúp pipeline chạy các bước theo một thứ tự nhất quán.

| Công việc | Goal ví dụ | Phase thường gắn |
|---|---|---|
| Tạo Sources JAR | `source:jar-no-fork` | `package` |
| Tạo Javadoc JAR | `javadoc:jar` | `package` |
| Ký artifact | `gpg:sign` | `verify` |
| Cài local | Maven Install Plugin lifecycle binding | `install` |
| Publish remote | Deploy/Publisher plugin | `deploy` |

Cần kiểm tra documentation của plugin đã pin vì default phase, tham số và hành vi có thể khác theo phiên bản. Nếu cấu hình phase tường minh, bảo đảm các artifact được tạo trước khi bước ký cần xử lý chúng.

### 4.1. Tạo Sources JAR

~~~xml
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
~~~

Goal tạo Sources JAR và attach vào project artifact set. Khi build đến `package`, file sources được tạo để các phase sau có thể cài hoặc publish cùng artifact chính.

### 4.2. Tạo Javadoc JAR

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-javadoc-plugin</artifactId>
    <version>3.11.2</version>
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
~~~

Javadoc JAR cần được tạo từ cùng source revision với JAR chính. Nếu Javadoc Plugin báo lỗi do tài liệu hoặc JDK, xử lý lỗi theo chính sách chất lượng của dự án trước khi phát hành.

### 4.3. Ký ở phase `verify`

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-gpg-plugin</artifactId>
    <version>3.2.7</version>
    <executions>
        <execution>
            <id>sign-artifacts</id>
            <phase>verify</phase>
            <goals>
                <goal>sign</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

Khi lifecycle tới `verify`, plugin ký các artifact theo cấu hình và phiên bản plugin. Cách cấp private key, passphrase, GPG executable và pinentry phụ thuộc môi trường. Không ghi khóa hoặc passphrase trong POM, script hay log.

Nếu ký ở `verify`, lệnh `mvn clean verify -Prelease` đã tạo và ký artifact nhưng chưa upload. Lệnh `mvn clean deploy -Prelease` sẽ chạy qua `verify` trước khi tới `deploy`, nên chữ ký được tạo trước bước gửi bundle.

## 5. Ví dụ một release profile cho artifact

Đoạn POM sau kết hợp các plugin tạo sources, Javadoc và chữ ký trong một profile. Các phiên bản plugin là ví dụ đã pin; dự án cần kiểm tra chúng với JDK/Maven thực tế và cập nhật theo chính sách dependency/plugin của mình.

~~~xml
<profiles>
    <profile>
        <id>release</id>
        <build>
            <plugins>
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

                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-gpg-plugin</artifactId>
                    <version>3.2.7</version>
                    <executions>
                        <execution>
                            <id>sign-artifacts</id>
                            <phase>verify</phase>
                            <goals>
                                <goal>sign</goal>
                            </goals>
                        </execution>
                    </executions>
                </plugin>
            </plugins>
        </build>
    </profile>
</profiles>
~~~

Với cấu hình này:

- `mvn clean verify` không kích hoạt profile `release`, do đó chỉ chạy build thông thường.
- `mvn clean verify -Prelease` tạo artifact chính, sources/Javadoc, chạy test/verify và ký theo cấu hình, nhưng chưa upload.
- `mvn clean deploy -Prelease` thực hiện các phase trước đó và tiếp tục tới bước deploy đã cấu hình.

Đoạn trên chưa khai báo Central Publishing Plugin hay remote repository. Cần thêm đúng publisher theo đích phát hành.

## 6. Phân biệt publish lên Maven repository và Central Portal

Maven có thể gửi artifact tới một Maven repository từ xa theo Deploy Plugin truyền thống. Maven Central sử dụng Central Publishing Portal và công cụ publishing tương thích để tiếp nhận deployment bundle.

### 6.1. Kho Maven từ xa thông thường

Với Nexus, Artifactory hoặc một Maven repository tương thích, publisher thường cấu hình `distributionManagement`:

~~~xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://artifacts.example.org/repository/releases/</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://artifacts.example.org/repository/snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

URL chỉ là ví dụ. Maven Deploy Plugin sử dụng đích tương ứng theo version và chính sách release/snapshot. Credentials được lấy từ `settings.xml` theo server ID phù hợp.

Khi gọi `mvn deploy`, Maven chạy các phase trước `deploy`, rồi triển khai artifact đến repository đích. Repository có thể áp dụng chính sách riêng về release bất biến, snapshot, quyền ghi và metadata.

### 6.2. Maven Central Publishing Portal

Đối với Central, có thể sử dụng `central-publishing-maven-plugin` của Sonatype. Plugin tích hợp với Maven deploy lifecycle để tạo/gửi deployment bundle tới Central Publishing Portal theo cấu hình của nó.

Ví dụ phần cấu hình plugin trong release profile:

~~~xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.9.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
        <tokenAuth>true</tokenAuth>
        <autoPublish>false</autoPublish>
    </configuration>
</plugin>
~~~

Đây là cấu hình minh họa; hãy kiểm tra phiên bản plugin đang được Central hỗ trợ và tài liệu của phiên bản đó trước khi áp dụng. `publishingServerId` liên kết với server ID trong Maven settings. `autoPublish` quyết định plugin có tự công bố deployment sau khi validation thành công hay để trạng thái chờ thao tác/kiểm soát theo quy trình được chọn.

`extensions=true` cho phép plugin tích hợp với lifecycle Maven. Trong dự án thực tế, xác minh plugin đã được nạp khi profile được kích hoạt và `deploy` đang được xử lý theo cơ chế Central Publishing, không đồng thời gửi cùng artifact đến một endpoint khác ngoài ý muốn.

Không cấu hình URL Central Portal như một `<distributionManagement><repository>` Maven thông thường nếu quy trình được chọn là Central Publishing Plugin. Plugin có cơ chế riêng để gửi bundle tới Portal.

### 6.3. Credentials trong `settings.xml`

~~~xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>${env.CENTRAL_USERNAME}</username>
            <password>${env.CENTRAL_PASSWORD}</password>
        </server>
        <server>
            <id>company-releases</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_PASSWORD}</password>
        </server>
    </servers>
</settings>
~~~

Tên biến là ví dụ; giá trị thực cần được cấp từ CI secret store hoặc cơ chế quản lý bí mật của môi trường. ID `central` phải khớp `publishingServerId`; ID `company-releases` phải khớp `distributionManagement` nếu dùng repository nội bộ.

Không commit `settings.xml` có secret, không truyền token bằng tham số dòng lệnh có thể bị ghi log và không cấp Central token cho job chỉ chạy compile/test.

## 7. Kiểm tra profile và effective POM trước khi chạy release

Khi Maven không thực hiện goal như mong đợi, cần xác định profile có được kích hoạt và cấu hình plugin cuối cùng có đúng không.

~~~bash
# Hiển thị profile đang hoạt động
mvn help:active-profiles -Prelease

# Xuất POM hiệu lực với release profile
mvn help:effective-pom -Prelease -Doutput=target/release-effective-pom.xml

# Xem Maven và JDK thực tế
mvn -version

# Build đến verify, chưa upload remote
mvn clean verify -Prelease
~~~

Effective POM cho thấy cấu hình sau kế thừa parent và kích hoạt profile. Kiểm tra file này để xác nhận:

- Profile `release` có thực sự hoạt động.
- Plugin version được pin.
- Sources/Javadoc goal được gắn với phase phù hợp.
- GPG goal chạy ở phase dự kiến.
- Central Publishing Plugin có cấu hình đúng server ID và extension.
- Không có property hoặc profile khác ghi đè giá trị release.

Effective POM không nhất thiết là POM consumer-facing cuối cùng nếu dự án dùng flatten plugin. Nó cũng không phải nơi để ghi secret. Chỉ đọc metadata/cấu hình cần thiết và không in nội dung credentials ra log.

### 7.1. Xác minh goal có được thực thi

Sau `mvn clean verify -Prelease`, xem log và thư mục `target/`:

~~~text
target/
  order-client-2.1.0.jar
  order-client-2.1.0-sources.jar
  order-client-2.1.0-javadoc.jar
  ... các chữ ký nếu bước ký thành công
~~~

Kiểm tra thêm:

- Log cho thấy source/javadoc plugin chạy ở phase dự kiến.
- Test thực sự được thực thi và kết quả thành công.
- Chữ ký có mặt cho các artifact cần ký.
- Không có lỗi hoặc warning nghiêm trọng bị bỏ qua.
- POM cuối cùng có đúng GAV và dependency.

Tên file là ví dụ. Tùy plugin và cấu hình, output có thể nằm trong `target/` hoặc staging directory khác.

### 7.2. Dùng `help:describe` khi cần xem goal

~~~bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-source-plugin -Dgoal=jar-no-fork -Ddetail
~~~

Lệnh giúp xem tham số và thông tin goal từ plugin đã resolve. Với Central Publishing Plugin hoặc plugin ký, dùng tọa độ plugin/goal tương ứng trong phiên bản đã pin. Đừng đoán tham số từ một ví dụ cũ khi plugin đã đổi phiên bản.

## 8. Đọc log theo thứ tự phase và phân biệt lỗi

Maven log thường thể hiện các plugin goal theo thứ tự thực thi. Khi kiểm tra release, hãy đối chiếu log với lifecycle thay vì chỉ tìm dòng `BUILD SUCCESS`.

Ví dụ kỳ vọng ở mức khái quát khi chạy `mvn clean verify -Prelease`:

~~~text
maven-clean-plugin:clean
maven-resources-plugin:resources
maven-compiler-plugin:compile
maven-surefire-plugin:test
maven-jar-plugin:jar
maven-source-plugin:jar-no-fork
maven-javadoc-plugin:jar
maven-gpg-plugin:sign
BUILD SUCCESS
~~~

Tên goal và thứ tự chi tiết có thể thay đổi theo plugin, packaging và cấu hình. Điều cần xác nhận là các bước compile/test/package đã hoàn thành, sources/Javadoc đã được attach và chữ ký đã được tạo trước khi pipeline chuyển sang publish.

Nếu chạy `mvn clean deploy -Prelease`, log còn có các phase sau `verify`, bao gồm install và deploy hoặc bước Central Publishing được tích hợp.

### 8.1. Lỗi ở phase khác nhau chỉ ra vấn đề khác nhau

| Vị trí lỗi | Ví dụ | Hướng điều tra |
|---|---|---|
| `validate` | POM thiếu version hoặc model không hợp lệ | GAV, parent, property và profile |
| `compile` | Không tương thích Java/API | Compiler release, JDK, dependency |
| `test` | Unit test thất bại | Regression hoặc môi trường test |
| `package` | JAR/Sources/Javadoc không tạo được | Plugin, source root, Javadoc |
| `verify` | Ký thất bại hoặc quality gate fail | Key, passphrase, GPG, test/integration checks |
| `install` | Không cài được artifact vào local repository | Quyền filesystem, tọa độ và plugin |
| `deploy` | 401/403, validation hoặc upload lỗi | Credentials, server ID, namespace, publisher, trạng thái Portal |

Không nên coi mọi lỗi `deploy` là lỗi credential. Central có thể từ chối bundle do POM, chữ ký, namespace hoặc metadata; repository nội bộ có thể từ chối do version release đã tồn tại hoặc quyền ghi.

## 9. Quy trình phát hành an toàn theo từng bước

### Bước 1: Xác nhận source revision và version

- Checkout đúng commit/tag đã được review.
- Kiểm tra GAV và release version.
- Không để version còn `SNAPSHOT` hoặc placeholder.
- Xác nhận baseline Java và dependency graph.
- Kiểm tra POM consumer-facing.

### Bước 2: Build và test thông thường

~~~bash
mvn clean verify
~~~

Bước này kiểm tra build cơ bản trước khi cần token publish. CI có thể chạy trên ma trận Java runtime đã công bố.

### Bước 3: Chạy release profile tới `verify`

~~~bash
mvn clean verify -Prelease
~~~

Xác nhận artifact chính, sources, Javadoc, chữ ký và metadata. Kiểm tra nội dung archive và effective POM. Đây là thời điểm tốt để phát hiện lỗi mà chưa gửi artifact đến repository.

### Bước 4: Publish qua đích đã chọn

Với repository Maven tương thích:

~~~bash
mvn deploy -Prelease
~~~

Với Maven Central, lệnh cũng thường đi đến phase `deploy`, nhưng Central Publishing Plugin đã được cấu hình sẽ xử lý việc gửi deployment bundle tới Portal. Kiểm tra plugin đang hoạt động, server ID và chính sách auto-publish trước khi chạy trên release thật.

### Bước 5: Theo dõi trạng thái phát hành

Upload thành công chưa chắc release đã được công bố. Theo dõi trạng thái deployment trong Central Publishing Portal, xử lý validation error và chỉ coi release sẵn sàng sau khi Portal xác nhận trạng thái tương ứng.

### Bước 6: Kiểm thử consumer độc lập

- Dùng local repository sạch.
- Tạo Maven consumer bên ngoài reactor publisher.
- Khai báo đúng GAV.
- Chạy `mvn dependency:tree` và `mvn clean verify`.
- Kiểm tra dependency bắc cầu và tải sources/Javadoc nếu cần.
- Ghi nhận commit/tag, GAV, bundle ID và kết quả.

## 10. Những lỗi phổ biến khi tạo profile và kiểm tra phase

### Lỗi 1: Profile `release` không được kích hoạt

**Hiện tượng:** JAR chính được tạo nhưng Sources/Javadoc hoặc chữ ký không xuất hiện.

**Nguyên nhân:** Lệnh Maven thiếu `-Prelease`, sai profile ID hoặc điều kiện activation không đúng.

**Cách kiểm tra:** `mvn help:active-profiles -Prelease` và `mvn help:effective-pom -Prelease`.

### Lỗi 2: Plugin có trong POM nhưng goal không chạy

**Hiện tượng:** Có cấu hình plugin nhưng log không thấy goal tương ứng.

**Nguyên nhân:** Chỉ khai báo plugin mà không có execution/goal phù hợp, execution chưa gắn phase, hoặc profile chứa plugin không active.

**Cách xử lý:** Kiểm tra `<executions>`, `<phase>`, `<goals>` và active profile. Nếu gọi goal trực tiếp, hiểu rằng nó không nhất thiết chạy toàn bộ lifecycle trước đó như khi gọi một phase.

### Lỗi 3: Ký artifact trước khi sources/Javadoc được tạo

**Hiện tượng:** JAR chính có chữ ký nhưng artifact đính kèm thiếu chữ ký.

**Nguyên nhân:** Goal ký được gắn quá sớm hoặc plugin không xử lý attached artifacts theo cấu hình.

**Cách xử lý:** Tạo/attach Sources và Javadoc ở `package`, sau đó ký ở `verify`; xác minh thực tế từng file và chữ ký.

### Lỗi 4: `mvn verify` thành công nhưng không có release trên remote

**Nguyên nhân:** `verify` dừng ở phase verify, không chạy install/deploy và không gửi bundle.

**Cách xử lý:** Dùng `mvn deploy -Prelease` sau khi đã kiểm tra profile, plugin và quyền publish.

### Lỗi 5: `mvn deploy` gửi tới sai repository

**Nguyên nhân:** `distributionManagement`, mirror/server ID hoặc plugin Central đang được cấu hình không nhất quán.

**Cách xử lý:** Phân biệt Maven Deploy Plugin với Central Publishing Plugin, kiểm tra server ID và endpoint. Không cấu hình hai publisher cùng xử lý một release nếu chưa có chủ đích.

### Lỗi 6: Build release vô tình bỏ qua test

**Nguyên nhân:** Pipeline dùng `-DskipTests` hoặc `-Dmaven.test.skip=true` để rút ngắn build.

**Cách xử lý:** Release gate nên chạy test theo chính sách. `skipTests` bỏ qua thực thi test, còn `maven.test.skip` có thể bỏ cả biên dịch test; không dùng các cờ này để che lỗi hoặc tạo release chưa được xác minh.

### Lỗi 7: Profile release chạy trên mọi build

**Nguyên nhân:** Dùng `activeByDefault` hoặc điều kiện activation quá rộng.

**Cách xử lý:** Chỉ kích hoạt profile phát hành bằng lệnh/điều kiện rõ ràng; không để developer cần credential publish cho build thông thường.

## 11. Bài tập thực hành: đọc lệnh và dự đoán phase

Một dự án có profile `release` chứa:

- Source Plugin tạo Sources JAR ở `package`.
- Javadoc Plugin tạo Javadoc JAR ở `package`.
- GPG Plugin ký artifact ở `verify`.
- Central Publishing Plugin được cấu hình để tích hợp với deploy lifecycle.

Hãy giải thích kết quả của các lệnh:

1. `mvn clean package`
2. `mvn clean verify -Prelease`
3. `mvn clean install -Prelease`
4. `mvn clean deploy -Prelease`
5. `mvn help:active-profiles -Prelease`
6. `mvn help:effective-pom -Prelease`

**Gợi ý:**

- Lệnh 1 không bật release profile; tạo artifact chính và không mặc nhiên có sources/Javadoc/chữ ký.
- Lệnh 2 bật profile và chạy tới verify; tạo/attach sources/Javadoc, ký artifact theo cấu hình, nhưng không install/deploy.
- Lệnh 3 chạy qua verify rồi install vào local repository; không gửi remote.
- Lệnh 4 chạy qua install rồi tới deploy; Central Publishing Plugin xử lý bundle nếu đã được cấu hình và active đúng.
- Lệnh 5 cho biết profile nào đang hoạt động.
- Lệnh 6 cho biết cấu hình hiệu lực sau khi kích hoạt profile, giúp xác minh plugin và execution.

Một bài thực hành tốt là chạy từng lệnh trên một dự án thử nghiệm không có credential production, quan sát log, liệt kê nội dung `target/` và so sánh effective POM. Chỉ sau khi hiểu rõ thứ tự và đầu ra mới đưa lệnh deploy vào release pipeline.

Một quy trình Maven phát hành đáng tin cậy cần **profile phát hành được kích hoạt có chủ đích và plugin được gắn đúng phase**. `package` tạo artifact, `verify` kiểm tra và có thể ký, `install` đặt bản build vào local repository, còn `deploy` gửi artifact tới đích từ xa theo publisher đã cấu hình. Kiểm tra active profiles, effective POM, log phase và consumer độc lập giúp nhóm biết chính xác pipeline đã làm gì trước khi công bố thư viện.
