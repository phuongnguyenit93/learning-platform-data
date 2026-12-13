# Chạy test trong CI với cấu hình dependency và agent có thể tái tạo

## 1. Vấn đề: test xanh trên máy cá nhân nhưng đỏ trong CI

Một unit test Java dùng **JUnit Jupiter và Mockito** có thể chạy thành công trên laptop nhưng thất bại trong CI dù mã nguồn không đổi:

~~~text
MÁY LẬP TRÌNH                         CI
-------------------------------      --------------------------------
JDK 17 + Maven từ PATH               JDK 21 + Maven phiên bản khác
Dependency tải từ cache cũ           Dependency được resolve mới
Mockito tự gắn agent thành công      JVM hạn chế dynamic agent attach
Test chạy riêng trong IDE            Surefire chạy cả suite / fork JVM
Clock, locale, time zone tùy máy     Thiết lập container/runner khác
Kết quả: PASS                         Kết quả: FAIL hoặc cảnh báo
~~~

Lỗi không nhất thiết nằm trong stubbing hay `verify(...)`. **Môi trường thực thi cũng là đầu vào của test**: phiên bản Java, công cụ build, JUnit Platform, Mockito, Byte Buddy, agent JVM, hệ điều hành, test runner và cách tạo fixture đều tác động đến kết quả.

Một test có tính **tái tạo** (*reproducible*) khi nhóm phát triển có thể kiểm soát đầy đủ các yếu tố quan trọng để cùng một revision của mã nguồn được build và kiểm tra bằng một cấu hình đã xác định. Mục tiêu không phải bảo đảm tuyệt đối “mọi máy đều luôn pass”; mục tiêu là **giảm biến số không được kiểm soát và ghi lại đủ thông tin để tái hiện một thất bại**.

Trong chương **Tái cấu trúc và bảo trì** của module thực hành **test double, Mockito, argument matcher, verify và ArgumentCaptor**, bài này tập trung vào các bước để chạy unit test Java trong CI:

- Cố định **JDK, Maven Wrapper, dependency và plugin**.
- Chủ động cấu hình **Java agent** cho Mockito inline mocking trong môi trường cần instrumentation.
- Bảo đảm **JUnit Jupiter được phát hiện và chạy bởi Maven Surefire**.
- Phân biệt **dependency cache** với việc khóa phiên bản.
- Kiểm soát **fork JVM, parallel, timezone, async và tài nguyên mock**.
- Thiết kế một pipeline CI có thể tái hiện bằng lệnh tương tự ở máy cá nhân.
- Chẩn đoán lỗi “chỉ xảy ra trên CI” theo từng lớp, không chữa triệu chứng bằng `Thread.sleep(...)` hoặc tắt strictness.

## 2. “Tái tạo được” có những cấp độ nào?

Không nên đánh đồng việc khai báo một dependency version với khả năng tái tạo toàn bộ test.

| Cấp độ | Cần cố định hoặc ghi nhận | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| **Mã nguồn** | Commit, nhánh, cấu hình build được review. | Chạy hai revision khác nhau rồi so sánh kết quả. |
| **JDK** | Vendor/distribution, major và patch version khi yêu cầu chặt. | Khác cơ chế JVM, module, attach agent, charset. |
| **Build tool** | Phiên bản Maven từ Wrapper; file cấu hình Wrapper có nguồn rõ. | Laptop dùng Maven 3.9.x, CI dùng bản khác. |
| **Thư viện** | Phiên bản trực tiếp và sự phân giải phụ thuộc bắc cầu. | Mockito, Byte Buddy, JUnit Platform không tương thích. |
| **Build plugins** | Phiên bản compiler, Surefire, dependency plugin, JaCoCo nếu có. | Test không được chạy hoặc JVM argLine bị ghi đè. |
| **Agent/instrumentation** | JAR agent chính xác, đường dẫn và cấu hình khi fork JVM. | Static/final/constructor mocking thất bại trên JDK/runner khác. |
| **Cách chạy** | Lệnh, module, profile, số fork, parallelism. | IDE chạy một test, CI chạy cả suite với state dùng chung. |
| **Dữ liệu, thời gian và hạ tầng** | Fixture, Clock, locale, timezone, DB/file/port hoặc container image. | Kết quả phụ thuộc giờ thực, thứ tự, tài nguyên đã có sẵn. |

**Định nghĩa thực dụng:** với một commit, người khác có thể chạy cùng lệnh bằng cùng toolchain và dependency set, đồng thời kết quả failure đủ chi tiết để tái hiện tại chỗ.

Một pipeline xanh chưa chắc được kiểm soát tốt: ví dụ CI có thể tải `LATEST` dependency qua mạng hoặc bỏ qua test vì runner không phát hiện JUnit. Vì vậy, ngoài “pass/fail”, cần kiểm tra **test count, dependency resolution và thông tin JVM**.

## 3. Chọn một stack tham chiếu nhất quán

Trong bài này, ví dụ sử dụng một stack **minh họa**:

| Thành phần | Phiên bản trong ví dụ | Vai trò |
| --- | --- | --- |
| Java | **JDK 21** (Temurin trong CI) | Biên dịch và chạy các test. |
| Maven | **Maven 3.9.x**, dùng Maven Wrapper được cấu hình trong repository | Chạy build thống nhất. |
| JUnit Jupiter | **5.11.4** | Assertion, `@Test`, `@BeforeEach`, `@ExtendWith`. |
| Mockito | **5.15.2** | Mock, spy, stubbing, verification, static/final mocking. |
| Maven Compiler Plugin | **3.13.0** | Biên dịch với `release=21`. |
| Maven Surefire Plugin | **3.5.2** | Phát hiện và chạy unit test qua JUnit Platform. |
| Maven Dependency Plugin | **3.6.1** | Copy đúng JAR Mockito làm Java agent vào thư mục build. |

Đây là một **bộ phiên bản minh họa có chủ đích**, không phải khẳng định chúng đang là phiên bản mới nhất hoặc một tổ hợp bắt buộc cho mọi dự án. Trong dự án thật, chọn bộ đã được nhóm xác minh, cập nhật có kiểm soát và xem tài liệu tương thích của từng phiên bản.

### Vì sao chọn JDK 21 cho phần agent?

Trong JDK 21, **JEP 451** bổ sung cảnh báo về **dynamic loading of Java agents** trong một số tình huống. Mockito inline mock maker dựa vào instrumentation; tùy cách khởi tạo và môi trường, cơ chế gắn agent tự động có thể phát cảnh báo hoặc không thực hiện được. Cấu hình **agent từ lúc khởi động test JVM** bằng `-javaagent` giúp giảm phụ thuộc vào dynamic attach.

**Phân biệt ba nhận định:**

1. “JDK 21 có cảnh báo khi dynamic attach” **không có nghĩa mọi test Mockito 5 trên JDK 21 đều fail**.
2. “Mockito 5 hỗ trợ inline mocking theo mặc định” **không có nghĩa JVM nào cũng cho phép tự động gắn agent**.
3. “Cấu hình `-javaagent`” **không chứng minh test đúng nghiệp vụ**; nó chỉ bảo đảm cơ chế instrumentation được cung cấp đúng lúc.

Nếu chỉ dùng interface mock, một số dự án có thể chọn mock maker khác; nhưng khi cần mock **final class, static method hoặc constructor**, hãy hiểu yêu cầu inline instrumentation của công cụ đang dùng và cấu hình đúng môi trường.

## 4. Cố định dependency và plugin trong Maven

### 4.1. Những cách khai báo dễ gây sai khác

Không nên dùng version động hoặc dependency không có nguồn rõ:

~~~xml
<!-- Chỉ minh họa ANTI-PATTERN, không dùng trong POM chuẩn: -->
<version>LATEST</version>
<version>RELEASE</version>
<version>[5.0,)</version>
<version>5.0-SNAPSHOT</version>
~~~

Phiên bản động, range hoặc snapshot có thể cho **hai lần build cùng commit** nhận artifact khác nhau. Snapshot có trường hợp hợp lệ trong quy trình phát triển thư viện, nhưng cần repository và chính sách cập nhật được kiểm soát.

Cũng không nên chỉ ghim Mockito mà quên version của Surefire: việc phát hiện test JUnit 5 phụ thuộc test provider và test runner. Maven có thể sử dụng plugin default khác nhau tùy lifecycle, parent POM và phiên bản Maven.

### 4.2. Quản lý dependency bắc cầu

Mockito có những dependency runtime đi kèm, ví dụ **Byte Buddy** và các thành phần liên quan đến mock maker/instrumentation. Không tự áp đặt một phiên bản Byte Buddy cũ khi chưa kiểm tra compatibility với phiên bản Mockito được ghim.

Để xác định phiên bản thực sự được Maven chọn:

~~~powershell
.\mvnw.cmd -B -ntp dependency:tree

.\mvnw.cmd -B -ntp dependency:tree "-Dincludes=org.mockito,net.bytebuddy,org.junit.jupiter,org.junit.platform"
~~~

Trên Linux/macOS, dùng `./mvnw` thay cho `.\mvnw.cmd`. Đây là **lệnh chẩn đoán**, không phải tệp đã được tạo hoặc kết quả chạy trong bài viết.

Nếu project có parent POM/BOM, cần xem **effective dependency graph**, không chỉ nhìn từng `<dependency>` trực tiếp. Version được ghim trong một module có thể bị quản lý bởi parent hoặc bị override ở cấp module khác.

### Cache không phải lockfile

Maven cache, ví dụ thư mục `~/.m2/repository`, giúp giảm thời gian tải artifact. Nhưng **cache không cố định dependency versions**. Nếu build dùng version range hoặc snapshot, cache và metadata từ repository có thể khiến laptop/CI nhận kết quả khác nhau.

Hãy coi hai việc riêng biệt:

- **Khóa lựa chọn phiên bản:** POM, BOM, parent POM, wrapper và chính sách repository.
- **Tăng tốc tải lại:** cache theo thông tin dependency (ví dụ `pom.xml`), không coi cache là nguồn chân lý.

Với yêu cầu supply-chain chặt, còn cần kiểm soát nguồn repository/mirror, checksum và provenance của artifact. Maven Wrapper có thể kiểm tra checksum của bản phân phối nếu dự án cấu hình thuộc tính checksum phù hợp; không tự giả định mọi wrapper sẵn có đã bật kiểm chứng này.

## 5. Maven Wrapper: chạy cùng phiên bản Maven

Maven Wrapper đặt lệnh chạy trong repository:

~~~text
project/
├── pom.xml
├── mvnw
├── mvnw.cmd
└── .mvn/
    └── wrapper/
        └── maven-wrapper.properties
~~~

Một ví dụ cấu hình file `.mvn/wrapper/maven-wrapper.properties` có thể chỉ định:

~~~properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip
~~~

Phiên bản Maven 3.9.9 chỉ là **ví dụ cụ thể để minh họa pin**, không phải yêu cầu duy nhất. Trong dự án thực tế, dùng Wrapper được nhóm thống nhất và kiểm tra checksum/tính toàn vẹn của bản phân phối. Không sửa wrapper theo cảm tính ngay trong một pull request chỉ nhằm chữa test fail.

Lệnh trên hai hệ điều hành:

~~~powershell
# Windows
.\mvnw.cmd -version
.\mvnw.cmd -B -ntp clean verify
~~~

~~~bash
# Linux / macOS / phần lớn GitHub-hosted Ubuntu runner
./mvnw -version
./mvnw -B -ntp clean verify
~~~

`-B` bật batch mode; `-ntp` tắt tiến trình tải artifact hiển thị liên tục để log CI dễ đọc. `clean verify` là pipeline Maven thông thường chạy qua test phase, nhưng không đủ để kết luận test đã chạy nếu project có profile, skip flag hoặc plugin configuration đặc biệt. Cần kiểm tra báo cáo Surefire.

### Maven Wrapper không cố định JDK

Wrapper kiểm soát Maven distribution, **không cố định bản JDK**. Do đó vẫn cần quản lý `JAVA_HOME`/toolchain của developer và CI. Nếu dùng Maven Toolchains Plugin, cần cấu hình toolchain trên máy chạy; file toolchains phụ thuộc môi trường không tự xuất hiện chỉ vì POM có plugin.

Khi lỗi liên quan compiler hoặc agent, hãy ghi nhận:

~~~powershell
java -version
.\mvnw.cmd -version
~~~

`mvnw -version` cho biết Maven đang chạy bằng JVM nào. Đây là bằng chứng quan trọng vì `java -version` từ PATH có thể khác JVM mà Maven thật sự dùng nếu `JAVA_HOME` không trùng.

## 6. Mockito inline và vì sao agent cần được cấu hình rõ ràng

### 6.1. Mock interface và final/static mocking không có cùng ràng buộc

Mockito có thể tạo mock cho một interface bình thường:

~~~java
PaymentGateway gateway = mock(PaymentGateway.class);
~~~

Với Mockito hiện đại, bạn cũng có thể mock một số kiểu **final** và mock static method có scope:

~~~java
FinalClient client = mock(FinalClient.class);

try (MockedStatic<LegacyClock> clock =
         mockStatic(LegacyClock.class)) {
    clock.when(LegacyClock::todayUtc)
        .thenReturn("2031-03-04");
    assertEquals(
        "2031-03-04",
        LegacyClock.todayUtc());
}
~~~

Các kiểu `FinalClient` và `LegacyClock` xuất hiện trong ví dụ tự chứa ở phần 10. Mocking final/static trong Mockito dựa vào khả năng **instrument class** của inline mock maker. Cơ chế instrumentation sử dụng Java agent/Byte Buddy theo thiết kế và phiên bản công cụ.

### 6.2. Hai cách agent được đưa vào JVM

| Cách | Thời điểm | Đặc điểm |
| --- | --- | --- |
| **Dynamic attach** | Khi JVM đang chạy, Mockito/Byte Buddy có thể cố gắn instrumentation. | Có thể phát cảnh báo JDK 21+ hoặc bị môi trường hạn chế attach. |
| **Startup agent** | JVM nhận tham số `-javaagent:<path-to-jar>` khi khởi động. | Chủ động cung cấp instrumentation trước khi test bắt đầu; dễ mô tả trong cấu hình CI. |

Trong môi trường hỗ trợ, Mockito 5 có thể dùng JAR `mockito-core` như Java agent startup. Hãy dùng đúng JAR tương ứng với **phiên bản Mockito của project**, thay vì một đường dẫn tuyệt đối tới artifact đang có trên laptop.

**Không nên giải quyết bằng cách:**

- Đặt `-XX:+EnableDynamicAgentLoading` chỉ để ẩn cảnh báo mà không hiểu chính sách JVM. Cờ đó không tương đương cấu hình agent ngay từ lúc startup.
- Sao chép đường dẫn `C:\Users\...\mockito-core-...jar` vào POM hoặc workflow CI.
- Tắt test static/final mocking bằng `-DskipTests`.
- Hạ JDK tùy tiện trong CI trong khi project vẫn biên dịch bằng JDK khác.
- Dùng các Java agent không rõ nguồn hoặc khai báo nhiều agent trùng lặp để “thử vận may”.

### 6.3. Các lỗi agent thường không phải lỗi stubbing

Nếu JVM không cho phép agent attach, failure có thể xảy ra ngay lúc tạo Mockito mock, trước khi test chạy `when(...)` hoặc `verify(...)`. Thông báo lỗi thường liên quan:

- Không thể initialize inline Byte Buddy mock maker.
- JVM không hỗ trợ cơ chế attach trong môi trường hiện tại.
- Agent JAR không tìm thấy hoặc đường dẫn có khoảng trắng không được quote đúng.
- Byte Buddy/Mockito phiên bản cũ không hỗ trợ JDK đang chạy.
- Security policy, container runtime hoặc runner chặn instrumentation.

Không nên sửa một lỗi khởi tạo instrumentation bằng `lenient()`, `any()` hay bỏ assertion: các thao tác đó hoàn toàn ở lớp khác.

## 7. POM minh họa: dependency có version và Java agent có đường dẫn ổn định

Ví dụ `pom.xml` sau chủ động:

1. Ghim phiên bản Java, JUnit, Mockito và Maven plugins.
2. Dùng `maven-dependency-plugin` copy **JAR Mockito đúng phiên bản** vào `target/agents/mockito-core.jar` ở pha `process-test-resources`.
3. Truyền JAR ấy vào **JVM do Surefire fork** bằng `-javaagent`.
4. Chạy JUnit Platform/Jupiter qua Surefire, không bỏ qua test.
5. Dùng `-Duser.timezone=UTC` và `-Dfile.encoding=UTF-8` để giảm sai khác môi trường cho bài minh họa.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
           http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>reproducible-mockito-tests</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>21</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.11.4</junit.version>
        <mockito.version>5.15.2</mockito.version>
        <compiler.version>3.13.0</compiler.version>
        <surefire.version>3.5.2</surefire.version>
        <dependency.plugin.version>3.6.1</dependency.plugin.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.mockito</groupId>
            <artifactId>mockito-junit-jupiter</artifactId>
            <version>${mockito.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>${compiler.version}</version>
                <configuration>
                    <release>${maven.compiler.release}</release>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>${dependency.plugin.version}</version>
                <executions>
                    <execution>
                        <id>copy-mockito-agent</id>
                        <phase>process-test-resources</phase>
                        <goals>
                            <goal>copy</goal>
                        </goals>
                        <configuration>
                            <artifactItems>
                                <artifactItem>
                                    <groupId>org.mockito</groupId>
                                    <artifactId>mockito-core</artifactId>
                                    <version>${mockito.version}</version>
                                    <type>jar</type>
                                    <outputDirectory>${project.build.directory}/agents</outputDirectory>
                                    <destFileName>mockito-core.jar</destFileName>
                                </artifactItem>
                            </artifactItems>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>${surefire.version}</version>
                <configuration>
                    <!-- Fork JVM để JVM options/agent thực sự có hiệu lực. -->
                    <forkCount>1</forkCount>
                    <reuseForks>true</reuseForks>
                    <!-- Quote đường dẫn vì thư mục làm việc có thể có dấu cách. -->
                    <argLine>
                        -javaagent:"${project.build.directory}/agents/mockito-core.jar"
                        -Dfile.encoding=UTF-8
                        -Duser.timezone=UTC
                    </argLine>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Các chú ý khi áp dụng POM:**

- `process-test-resources` chạy trước `test` trong lifecycle Maven thông thường; vì vậy JAR được copy trước khi Surefire khởi chạy.
- POM sử dụng `mockito-junit-jupiter` cho MockitoExtension và chọn đúng cùng `mockito.version` cho agent `mockito-core`.
- Cách copy artifact tạo đường dẫn tương đối với build, không phụ thuộc tên user hoặc cache `.m2`.
- `<forkCount>1</forkCount>` yêu cầu Surefire sử dụng một fork JVM theo cấu hình. Nếu project đặt `forkCount=0` hoặc thay runner, cần xem lại cách truyền JVM arguments.
- `<reuseForks>true</reuseForks>` cho phép tái sử dụng fork giữa test class để giảm chi phí; **không phải bảo đảm test độc lập**. Static state rò vẫn phải được sửa.
- Nếu Windows/project có đường dẫn chứa khoảng trắng, giữ phần path agent trong dấu ngoặc kép như ví dụ.
- Tùy môi trường JVM và plugin, cần xác minh thực tế khả năng hỗ trợ startup Mockito agent. Không nên khẳng định một POM có thể chạy nguyên xi trên mọi vendor/JDK.

### Dấu hiệu đã đạt cấu hình agent mong muốn

Sau khi build, kiểm tra những điều **có thể quan sát**:

~~~text
target/
├── agents/
│   └── mockito-core.jar
└── surefire-reports/
    ├── TEST-demo.ReproducibleMockingCiTest.xml
    └── demo.ReproducibleMockingCiTest.txt
~~~

Đây là **minh họa vị trí artifact dự kiến**, không phải cam kết file đã xuất hiện trên workspace khi soạn bài. Nếu không có `target/agents/mockito-core.jar`, xem pha Maven đã chạy tới `process-test-resources` chưa và cấu hình copy artifact có thực sự kích hoạt không.

### Một failure đáng phân biệt

Nếu lệnh chạy trực tiếp một file test trong IDE **pass** nhưng CI **fail** khi static mock, nguyên nhân có thể nằm ở **JVM arguments của IDE khác Surefire**. Ngược lại, CI pass nhờ `-javaagent` trong Surefire không chứng minh test trong IDE cũng tự động nhận cấu hình ấy. Hãy thiết lập run configuration tương đương hoặc chạy bằng Maven Wrapper khi tái hiện lỗi CI.

## 8. Kết hợp Java agent Mockito với JaCoCo hoặc agent khác

Một pipeline CI có thể dùng **JaCoCo** để đo coverage. JaCoCo cũng cấu hình Java agent cho test JVM, nên cần **giữ lại cả hai cấu hình**, tránh plugin này ghi đè `argLine` của plugin khác.

Một cấu hình Maven thường gặp:

~~~xml
<properties>
    <!-- Placeholder để late argLine có giá trị nếu JaCoCo không chạy. -->
    <argLine></argLine>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.jacoco</groupId>
            <artifactId>jacoco-maven-plugin</artifactId>
            <version>0.8.12</version>
            <executions>
                <execution>
                    <goals>
                        <goal>prepare-agent</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>${surefire.version}</version>
            <configuration>
                <forkCount>1</forkCount>
                <argLine>
                    @{argLine}
                    -javaagent:"${project.build.directory}/agents/mockito-core.jar"
                </argLine>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Đây là **đoạn cấu hình bổ sung**, không phải POM hoàn chỉnh thay thế phần 7. Ví dụ giả định `maven-dependency-plugin` ở phần 7 vẫn copy JAR Mockito, và JaCoCo `prepare-agent` ghi JVM argument vào Maven property `argLine`. Cú pháp Surefire `@{argLine}` là **late property evaluation**: nó lấy giá trị property sau khi plugin trước đã cập nhật, thay vì đánh giá quá sớm.

**Không sao chép nguyên plugin Surefire thứ hai vào một POM đã có plugin Surefire:** hãy **gộp cấu hình** `<argLine>` với plugin Surefire hiện có.

### Cẩn trọng với thứ tự, đường dẫn và các agent

- Các agent đều được JVM nạp trước khi test; vẫn phải xác minh độ tương thích giữa JaCoCo, Mockito và JDK.
- JaCoCo quá cũ có thể không hỗ trợ bytecode class được biên dịch bằng JDK mới. Cập nhật có kiểm soát thay vì tắt coverage.
- Nếu Surefire bị cấu hình không fork JVM, agent JVM arguments có thể không được truyền theo cách mong đợi.
- Nếu log hiển thị literal `@{argLine}`, kiểm tra phiên bản Surefire và property placeholder có được xác định không.
- Nếu CI áp dụng thêm agent observability/security, hãy ghi nhận toàn bộ `-javaagent` chứ không chỉ Mockito.

**Không dùng `-DskipTests` để “chữa” xung đột agent:** đó chỉ khiến đường test không được kiểm tra.

## 9. Cấu hình CI: một nguồn lệnh chạy duy nhất

Ví dụ GitHub Actions workflow `.github/workflows/ci.yml` cho project ở phần 7:

~~~yaml
name: Java unit tests

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Set up JDK 21
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven

      - name: Show toolchain
        run: |
          java -version
          ./mvnw -version

      - name: Run unit tests
        run: ./mvnw -B -ntp clean verify

      - name: Upload Surefire reports on failure
        if: failure()
        uses: actions/upload-artifact@v4
        with:
          name: surefire-reports
          path: "**/target/surefire-reports/**"
          if-no-files-found: warn
~~~

Workflow này là **mẫu tham khảo**, không phải tệp đã được thêm vào repository. Dự án cần commit Maven Wrapper và `pom.xml` tương ứng, đồng thời bảo đảm `mvnw` có quyền thực thi trên runner Linux.

**Giới hạn tái tạo của ví dụ:** `ubuntu-latest` và các tag action như `@v4` có thể trỏ tới bản runner/action được cập nhật theo thời gian. `java-version: "21"` chọn nhánh JDK 21 chứ không cố định patch build. Với pipeline có yêu cầu reproducibility/supply-chain cao, cần:

- Chọn runner image/version phù hợp thay vì mặc định cập nhật liên tục.
- Pin GitHub Actions theo **commit SHA** đã được duyệt, thay vì chỉ major tag.
- Kiểm soát JDK patch version hoặc image digest nếu cần tái tạo ở cấp bit.
- Ghim Maven Wrapper distribution và checksum.
- Quản lý repository nguồn artifact, tránh snapshot/range không kiểm soát.

**Cache Maven không phải nguồn phụ thuộc xác định.** `cache: maven` giúp hiệu năng; việc build có tái tạo được vẫn phụ thuộc cách resolve artifact.

### Windows và Linux cần dùng lệnh khác, nhưng cùng cấu hình

| Môi trường | Lệnh |
| --- | --- |
| Windows PowerShell | `.\mvnw.cmd -B -ntp clean verify` |
| Linux/macOS/Ubuntu runner | `./mvnw -B -ntp clean verify` |
| Chạy một class Windows | `.\mvnw.cmd -B -ntp "-Dtest=ReproducibleMockingCiTest" test` |
| Chạy một class Linux | `./mvnw -B -ntp "-Dtest=ReproducibleMockingCiTest" test` |

**Không bảo đảm tính tương đương tuyệt đối** khi OS khác nhau nếu test phụ thuộc filesystem case sensitivity, path separator, file locking, locale hoặc environment. Cấu hình JDK/build giống nhau là bước đầu; dữ liệu và side effect cũng phải độc lập môi trường.

## 10. Ví dụ JUnit Jupiter/Mockito để kiểm tra pipeline thực sự chạy test

Ta xây dựng một service thanh toán **thật**, cô lập gateway bằng Mockito, và thêm các test đặc trưng để nhận biết agent hoạt động: mock **final class** và scoped **static method**.

Các kịch bản:

- Input hợp lệ → gọi gateway và trả receipt.
- Input thiếu/giá trị không hợp lệ → ném lỗi, không liên hệ gateway.
- Gateway từ chối → service giữ trạng thái từ chối theo hợp đồng minh họa.
- Gateway ném exception → service truyền lỗi ra.
- Mock final class → xác nhận inline mocking hoạt động.
- Scoped static mocking → xác nhận scope tự đóng sau test.
- Async test dùng executor → chờ completion trước khi verify; không dùng `Thread.sleep`.

### 10.1. File Java tự chứa

Tạo `src/test/java/demo/ReproducibleMockingCiTest.java`:

~~~java
package demo;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.MockedStatic;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class ReproducibleMockingCiTest {

    record PaymentReceipt(
        String orderId, boolean accepted) {}

    interface PaymentGateway {
        PaymentReceipt charge(
            String orderId, long amountCents);
    }

    static final class PaymentService {
        private final PaymentGateway gateway;

        PaymentService(PaymentGateway gateway) {
            this.gateway = gateway;
        }

        PaymentReceipt pay(
                String orderId, long amountCents) {
            if (orderId == null || orderId.isBlank()
                    || amountCents <= 0L) {
                throw new IllegalArgumentException(
                    "Thanh toán không hợp lệ");
            }
            return gateway.charge(orderId, amountCents);
        }
    }

    // Final class: phù hợp làm "smoke test" inline mocking.
    static final class FinalClient {
        String fetchStatus() {
            return "REAL";
        }
    }

    static final class LegacyClock {
        static String todayUtc() {
            return "REAL-DATE";
        }
    }

    @Mock
    PaymentGateway gateway;

    PaymentService service;

    @BeforeEach
    void setUp() {
        // Test nào cũng có mock mới qua MockitoExtension.
        // Chỉ tạo service thật; không stub dùng chung.
        service = new PaymentService(gateway);
    }

    @Test
    void pay_whenInputIsValid_returnsGatewayReceipt() {
        PaymentReceipt expected =
            new PaymentReceipt("ORD-1", true);
        when(gateway.charge("ORD-1", 150_000L))
            .thenReturn(expected);

        PaymentReceipt actual =
            service.pay("ORD-1", 150_000L);

        assertEquals(expected, actual);
        verify(gateway).charge("ORD-1", 150_000L);
    }

    @Test
    void pay_whenOrderIdIsBlank_throwsWithoutCallingGateway() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.pay(" ", 150_000L));
        verifyNoInteractions(gateway);
    }

    @Test
    void pay_whenGatewayDeclines_returnsDeclinedReceipt() {
        when(gateway.charge("ORD-2", 50_000L))
            .thenReturn(new PaymentReceipt("ORD-2", false));

        assertEquals(
            new PaymentReceipt("ORD-2", false),
            service.pay("ORD-2", 50_000L));
        verify(gateway).charge("ORD-2", 50_000L);
    }

    @Test
    void pay_whenGatewayThrows_propagatesFailure() {
        IllegalStateException failure =
            new IllegalStateException("offline");
        when(gateway.charge("ORD-3", 80_000L))
            .thenThrow(failure);

        IllegalStateException actual = assertThrows(
            IllegalStateException.class,
            () -> service.pay("ORD-3", 80_000L));

        assertSame(failure, actual);
        verify(gateway).charge("ORD-3", 80_000L);
    }

    @Test
    void finalClient_whenMocked_returnsStubbedValue() {
        FinalClient client = mock(FinalClient.class);
        when(client.fetchStatus()).thenReturn("STUB");

        assertEquals("STUB", client.fetchStatus());
        verify(client).fetchStatus();
    }

    @Test
    void staticMock_whenScopeCloses_restoresRealMethod() {
        try (MockedStatic<LegacyClock> clock =
                 mockStatic(LegacyClock.class)) {
            clock.when(LegacyClock::todayUtc)
                .thenReturn("2031-03-04");

            assertEquals(
                "2031-03-04",
                LegacyClock.todayUtc());
            clock.verify(LegacyClock::todayUtc);
        }

        // Không tiếp tục áp dụng static mock sau scope.
        assertEquals("REAL-DATE", LegacyClock.todayUtc());
    }

    @Test
    void payAsync_whenGatewayCompletes_returnsBeforeVerification()
            throws Exception {
        ExecutorService executor =
            Executors.newSingleThreadExecutor();
        CountDownLatch enteredGateway = new CountDownLatch(1);
        CompletableFuture<PaymentReceipt> pending =
            new CompletableFuture<>();

        try {
            when(gateway.charge("ORD-4", 100_000L))
                .thenAnswer(invocation -> {
                    enteredGateway.countDown();
                    return pending.join();
                });

            CompletableFuture<PaymentReceipt> result =
                CompletableFuture.supplyAsync(
                    () -> service.pay("ORD-4", 100_000L),
                    executor);

            assertTrue(enteredGateway.await(
                5, TimeUnit.SECONDS));
            assertFalse(result.isDone());

            PaymentReceipt expected =
                new PaymentReceipt("ORD-4", true);
            assertTrue(pending.complete(expected));

            assertEquals(
                expected,
                result.get(5, TimeUnit.SECONDS));
            verify(gateway).charge("ORD-4", 100_000L);
        } finally {
            // Nếu assertion fail sớm, vẫn mở đường thoát worker.
            pending.completeExceptionally(
                new IllegalStateException("Test cleanup"));
            executor.shutdownNow();
            assertTrue(
                executor.awaitTermination(
                    5, TimeUnit.SECONDS));
        }
    }
}
~~~

File có **bảy test**. Với JDK 21 và POM ở phần 7, chúng nhằm kiểm tra cả:

1. Logic thật của `PaymentService` với dependency `@Mock`.
2. Khởi tạo MockitoExtension cho từng test.
3. Inline mocking qua final class và static method.
4. Scoped mocking được đóng đúng.
5. Đồng bộ async rõ ràng trước verification và cleanup executor.

Khi dùng JUnit Platform/Surefire tương thích:

~~~bash
./mvnw -B -ntp -Dtest=ReproducibleMockingCiTest test
~~~

**Kết quả dự kiến:** `7 tests, 0 failures, 0 errors`. Đây là dự kiến dựa trên code và cấu hình minh họa, **không phải kết quả Maven đã được chạy trong workspace**.

**Lưu ý về ví dụ async:** test chủ động cho worker vào `gateway.charge`, xác nhận pipeline còn pending, hoàn thành `pending` rồi mới chờ kết quả và `verify`. Latch không dùng làm bằng chứng task đã xong; `result.get(timeout)` mới là điểm xác nhận xử lý đã kết thúc. `finally` chủ động hoàn tất future nếu cần và đóng executor ngay cả khi assertion thất bại.

## 11. Phát hiện test bị bỏ qua trong CI

Một lệnh `mvn test` trả exit code 0 không đủ nếu Surefire được cấu hình không nhận diện test class hoặc project đang bật flag skip.

### Tên class và JUnit Platform

Maven Surefire có quy tắc phát hiện tên test mặc định, thường nhận các class dạng `*Test.java`, `Test*.java` hoặc `*Tests.java`. Ví dụ `ReproducibleMockingCiTest` có hậu tố `Test` phù hợp.

JUnit Jupiter cần `org.junit.jupiter.api.Test` và JUnit Platform engine trên classpath. Dependency `junit-jupiter` trong cấu hình mẫu giúp kéo các thành phần liên quan theo phiên bản được chọn.

Một đoạn code sau có thể compile nhưng không chắc được test runner nhận như người viết dự định nếu runner/configuration không phù hợp:

~~~java
import org.junit.jupiter.api.Test;

class HiddenScenario {
    @Test
    void shouldRun() {}
}
~~~

Nếu class không theo pattern mặc định và không có include riêng, Surefire có thể không chạy nó. Không chỉ nhìn exit code; hãy xem:

~~~text
Tests run: 7, Failures: 0, Errors: 0, Skipped: 0
~~~

Đây là **minh họa báo cáo kỳ vọng** cho class ở phần 10. Một project thực có thể có nhiều test class, nên test count khác nhau.

### Các cấu hình có thể khiến test không chạy

| Cấu hình | Ý nghĩa cần kiểm tra |
| --- | --- |
| `-DskipTests` | Bỏ chạy test trong khi vẫn có thể biên dịch test theo cấu hình thông thường. |
| `-Dmaven.test.skip=true` | Có thể bỏ cả biên dịch lẫn chạy test. |
| `<skipTests>true</skipTests>` | Surefire/Failsafe bỏ test tùy vị trí config. |
| `<excludes>...` | Một số test class bị loại khỏi phát hiện. |
| `-Dtest=...` | Chỉ chạy một tập test được lọc; không đại diện toàn suite. |
| `<failIfNoTests>...` | Quyết định có fail khi không tìm thấy test hay không; xem cấu hình và version cụ thể. |

Nếu dự án có **Failsafe** cho integration test, cần phân biệt `test`/`verify`, tên `*IT` hoặc `IT*` và phase mà plugin chạy. Một pipeline chỉ chạy `test` chưa chắc đã chạy hết integration tests ở pha sau.

**Kiểm tra exit code và số test chạy**, không chỉ dựa vào dòng chữ “BUILD SUCCESS”.

## 12. Các nguyên nhân test đỏ trong CI không liên quan trực tiếp tới agent

### 12.1. Mock, spy và fake có state dùng chung

~~~java
// Không nên chia sẻ mutable mock giữa các test độc lập:
static final PaymentGateway SHARED_GATEWAY =
    mock(PaymentGateway.class);
~~~

Test A có thể stub/reset mock chung; test B verify nhầm lịch sử từ A. Với JUnit Jupiter parallel execution, hai test có thể đồng thời thay đổi stubbing hoặc history.

**Cách ổn định hơn:** dùng `@ExtendWith(MockitoExtension.class)` và tạo mock mới cho mỗi test; chỉ xây dựng service thật trong `@BeforeEach`. Với fake dùng `Map`, tạo fake mới mỗi test thay vì singleton `static`.

### 12.2. Static/constructor mocking chưa đóng scope

~~~java
try (MockedStatic<LegacyClock> clock =
         mockStatic(LegacyClock.class)) {
    // Stubbing, Act, Assert, verify.
}
~~~

Scope static/constructor mocking phải được đóng đúng vòng đời và có giới hạn thread trong các cơ chế phổ biến. Test chạy riêng có thể pass vì thread sạch; chạy cả suite có thể fail nếu một scope trước chưa được đóng trên cùng thread.

Đừng dùng `reset` để chữa scope leak; hãy đóng resource bằng `try-with-resources`.

### 12.3. Tác vụ async chưa kết thúc

~~~java
// Anti-pattern: có thể verify trước worker:
service.payAsync(orderId);
verify(gateway).charge(orderId, amountCents);
~~~

Nếu service có API async, phải chờ future **bao trọn các side effect cần kiểm tra** hoặc tín hiệu thích hợp. `Thread.sleep(100)` không bảo đảm worker đã tới bước mong muốn và tạo flaky tests khi CI có tải lớn.

### 12.4. Time zone, locale và Clock

CI có thể mặc định UTC nhưng laptop chạy múi giờ khác. Kể cả khi POM đặt `-Duser.timezone=UTC`, code không nên lệ thuộc vào giờ thực nếu test cần kết quả xác định.

~~~java
Clock fixed = Clock.fixed(
    Instant.parse("2031-03-04T08:15:00Z"),
    ZoneOffset.UTC);

LocalDate date = LocalDate.now(fixed);
assertEquals(
    LocalDate.of(2031, 3, 4), date);
~~~

Đây là ví dụ rút gọn cần import `java.time`. Với domain liên quan định dạng tiền tệ/ngày, inject `Locale` và `ZoneId` thay vì đọc mặc định tiến trình nếu yêu cầu là kiểm thử hành vi độc lập máy.

### 12.5. Tài nguyên ngoài và fork

Hai fork JVM có thể dùng cùng database, message broker hoặc file system. Dù mock riêng ở từng test, một integration test khác có thể để lại row hoặc file và làm suite fail. Dùng `@TempDir`, dữ liệu/key riêng, transaction/cleanup phù hợp, container/resource lifecycle rõ ràng.

**Không thể chứng minh transaction rollback thật bằng Mockito repository mock.** Unit test kiểm tra điều phối qua mock, còn transaction, persistence và hạ tầng thực cần integration test theo hợp đồng tương ứng.

## 13. Ma trận chẩn đoán: từ thông báo lỗi tới lớp cấu hình

| Dấu hiệu trên CI | Kiểm tra đầu tiên | Điều không nên làm ngay |
| --- | --- | --- |
| “Could not initialize inline Byte Buddy mock maker” | JDK, Mockito/Byte Buddy versions, agent startup, khả năng instrumentation. | Thêm `lenient()`, bỏ test static. |
| Cảnh báo dynamic agent loading trên JDK 21+ | Test JVM có `-javaagent` chưa; Mockito có tự attach không? | Bỏ qua mãi hoặc che cảnh báo bằng cờ không liên quan. |
| “Error opening zip file” ở `-javaagent` | JAR có tồn tại, path được quote và artifact có đúng file không? | Copy path từ `.m2` máy cá nhân vào POM. |
| “Unrecognized option: -javaagent...” | Cú pháp `argLine`, dấu ngoặc kép, ký tự escape và JVM thực tế. | Tắt agent và cho suite pass giả. |
| “No tests were executed” | Surefire version, tên class, JUnit Platform, skip/includes. | Kết luận build xanh là đủ. |
| JUnit test chạy IDE nhưng Maven không chạy | Import `@Test` và test provider, pattern class, project profile. | Chỉ chạy IDE trong workflow. |
| `UnnecessaryStubbingException` trên suite | Stub chung trong `@BeforeEach`, test không đi qua nhánh, strictness. | Bật lenient toàn lớp. |
| `WantedButNotInvoked` không ổn định | Verify quá sớm, mock instance khác, task chưa hoàn thành. | Tăng `timeout(...)` tùy tiện. |
| `NotAMockException` / `NullInsteadOfMockException` | Verify sai object, `@Mock` chưa được extension/openMocks khởi tạo. | Đổi matcher. |
| JaCoCo report biến mất khi thêm Mockito agent | `argLine` của JaCoCo bị ghi đè, plugin order và late evaluation. | Tắt coverage. |
| Test fail chỉ khi parallel bật | State `static`/singleton/fake shared, resource ngoài, race. | Tắt parallel mãi mà không kiểm tra nguyên nhân. |
| Test fail theo ngày/múi giờ | `Clock` thực, default zone/locale, environment. | Nới assertion thành “hôm nay gần đúng”. |
| Artifact trên CI khác laptop | Wrapper/JDK patch, Maven mirrors, transitive dependency graph, cache. | Xóa ngẫu nhiên cache mà không so sánh dependency tree. |

**Lưu ý:** câu chữ exception thay đổi theo phiên bản và đôi khi lồng trong stack trace. Hãy xác định **thành phần ném lỗi đầu tiên**: JVM, Maven, Surefire, Mockito initialization hay assertion nghiệp vụ.

## 14. Quy trình tái hiện và sửa lỗi CI có bằng chứng

### Bước 1: Chụp cấu hình chính xác

Ghi lại commit, workflow revision, runtime JDK/Maven, runner, lệnh chạy, các dependency và plugin có liên quan.

~~~bash
java -version
./mvnw -version
./mvnw -B -ntp dependency:tree
~~~

Không cần đưa token hay credentials vào log. Nếu cần debug Maven repositories, che địa chỉ nội bộ và bí mật theo chính sách dự án.

### Bước 2: So sánh lệnh local và CI

Nếu CI chạy `./mvnw -B -ntp clean verify`, hãy chạy cùng lệnh ở máy cá nhân hoặc container/VM có JDK tương ứng. Đừng so sánh lệnh CI với việc IDE chạy một method rồi cho rằng hai môi trường tương đương.

### Bước 3: Phân tách build configuration khỏi test logic

Thử một class JUnit cơ bản rồi một class dùng interface mock, sau đó test final/static và test async. Nếu final/static fail ngay trong `mock(...)` hoặc `mockStatic(...)`, ưu tiên agent/instrumentation. Nếu mock được tạo bình thường nhưng assertion sai, chuyển sang xem fixture và nghiệp vụ.

Đây là **cách thu hẹp nguyên nhân**, không phải lời khuyên xóa/sửa test production ngoài nhiệm vụ.

### Bước 4: Xác minh agent JAR và Surefire fork

Kiểm tra:

1. `target/agents/mockito-core.jar` có được tạo từ đúng version không?
2. Pha copy artifact có chạy trước Surefire không?
3. Surefire có tạo JVM fork và nhận `argLine` không?
4. `argLine` có bị JaCoCo/plugin khác ghi đè không?
5. JDK trong fork có đúng JDK mà Maven báo không?

Nếu agent JAR sai version hoặc path không tồn tại, sửa cấu hình build; không sửa stubbing.

### Bước 5: Tái hiện thất bại theo phạm vi

~~~bash
# Chạy một class test.
./mvnw -B -ntp -Dtest=ReproducibleMockingCiTest test

# Chạy toàn bộ test trong build lifecycle.
./mvnw -B -ntp clean verify
~~~

Nếu test pass riêng nhưng fail khi chạy suite, nghi ngờ state dùng chung, resource scope và async. Nếu chỉ fail trong CI, kiểm tra thêm fork/runner/JDK, locale, cache, filesystem và dependency resolution.

### Bước 6: Chỉnh một nhóm nguyên nhân rồi hồi quy

Ưu tiên sửa đúng lớp:

- **Agent:** thống nhất agent path/version và Surefire argLine.
- **Dependency:** ghim và đồng bộ version, loại bỏ override sai.
- **Fixture:** tạo mock/spy/fake theo từng test.
- **Async:** chờ completion, dọn thread pool và resource.
- **Môi trường:** inject Clock/Locale/config và cô lập dữ liệu.

Sau khi sửa, so sánh **test count, loại lỗi, thời gian chạy và dependency graph** giữa local và CI. Đừng chỉ chạy một lần rồi kết luận một race đã biến mất vĩnh viễn.

## 15. Chiến lược nâng cấp JDK, Mockito và CI an toàn

Một dự án cũ có thể sử dụng Mockito phiên bản trước khi inline mock maker trở thành mặc định, plugin `mockito-inline` riêng hoặc cơ chế Powermock/JUnit 4. Khi nâng lên bộ phiên bản mới, không nên thay toàn bộ cùng lúc mà không có khả năng phân biệt lỗi.

Một trình tự hợp lý:

1. **Ghi baseline:** cùng một commit, chụp thông tin JDK/Maven, số test, suite failures, thời gian chạy và test reports.
2. **Cố định JDK và Maven Wrapper** trước để giảm biến động môi trường.
3. **Đồng bộ dependency versions** của JUnit Jupiter/Platform, Mockito và các plugin, kiểm tra cây dependency.
4. **Bổ sung cấu hình startup agent** nếu project sử dụng inline instrumentation và môi trường yêu cầu.
5. **Kiểm tra JaCoCo/coverage instrumentation** nếu đang dùng agent khác.
6. **Tái hiện các test static/final/constructor mocking** và đóng scopes.
7. **Chạy test riêng + toàn suite**, đặc biệt những test async hoặc Spring context.
8. **Review thay đổi có bằng chứng**: lưu failure logs, compare test count và dependency graph.

### Không thêm `mockito-inline` theo quán tính

Với Mockito 5 ở cấu hình inline mặc định, **không cần mặc định thêm dependency `mockito-inline` riêng** chỉ để mock final/static. Việc lắp thêm artifact cũ với version không đồng bộ có thể làm dependency graph khó hiểu.

Nếu project cố ý dùng một mock maker khác hoặc có giới hạn platform, đó là **quyết định tương thích cần ghi rõ**; khi ấy các test static/final mocking phải được đánh giá theo mock maker thực tế.

### Không coi startup agent là lời hứa mọi JDK đều hỗ trợ mã cũ

JVM instrumentation có giới hạn theo runtime, môi trường và Byte Buddy/Mockito version. Một plugin hoặc agent cấu hình đúng cú pháp vẫn có thể không tương thích với một class cụ thể, module policy hoặc công cụ khác. Khi upgrade JDK, nên **chạy sớm smoke tests static/final** để phát hiện vấn đề trước khi cả suite bị ảnh hưởng.

## 16. Những sai lầm cần tránh

| Sai lầm | Tác hại | Cách tốt hơn |
| --- | --- | --- |
| Chạy `mvn test` bằng Maven bất kỳ trong PATH | Local và CI có thể dùng plugin/tool khác nhau. | Dùng Maven Wrapper đã pin. |
| Chỉ ghi JDK “21” mà không biết vendor/patch | Bất đồng JVM patch và chính sách runtime có thể khó tái hiện. | Ghi nhận distribution và patch; pin khi cần chặt. |
| Coi dependency cache là lockfile | Version range/snapshot có thể thay đổi. | Ghim direct và quản lý transitive graph. |
| Không pin phiên bản Surefire | JUnit Jupiter có thể không được nhận diện đúng. | Quản lý plugin version rõ ràng. |
| Dùng `-DskipTests` để build xanh | Không kiểm tra hành vi. | Chạy và kiểm tra số test thật. |
| Copy đường dẫn JAR agent từ laptop | CI không có đường dẫn đó. | Copy artifact vào `target/agents` bằng plugin. |
| Dùng bản agent khác version Mockito | Có thể thiếu tương thích. | Cùng một `mockito.version`. |
| Để Mockito tự attach trong mọi môi trường mà không đánh giá | Cảnh báo/lỗi JVM trong CI mới. | Startup `-javaagent` nếu môi trường yêu cầu. |
| Ghi đè `argLine` khi thêm JaCoCo | Mất một trong hai Java agents. | Gộp JVM args với late evaluation. |
| Mock static nhưng quên đóng scope | Test khác trên cùng thread có thể bị ảnh hưởng. | `try-with-resources`. |
| Chia sẻ Mockito mock `static` giữa các test | Lịch sử/stubbing rò, đặc biệt khi chạy parallel. | `MockitoExtension` và fixture per-test. |
| Thêm `Thread.sleep` cho test async CI flaky | Race vẫn tồn tại và suite chậm hơn. | Đồng bộ bằng future/latch đúng mốc. |
| Cố định tất cả test theo thứ tự | Che shared state và bug nghiệp vụ. | Test độc lập, resource cleanup. |
| Coi `BUILD SUCCESS` là đã chạy đủ test | Có thể có 0 tests hoặc skip. | Kiểm tra Surefire reports và test count. |
| Nâng JDK, Mockito, JaCoCo, Surefire cùng lúc không ghi baseline | Khó quy nguyên nhân failure. | Nâng theo nhóm và kiểm tra smoke/suite mỗi bước. |

## 17. Bài luyện tập và checklist

### Bài luyện tập

1. **Chụp toolchain:** dùng Maven Wrapper in `java -version`, `mvnw -version` và ghi lại JDK vendor, phiên bản Maven. Xác định `JAVA_HOME` có trùng JDK trong Maven không.
2. **Khóa dependency:** từ một POM thử nghiệm dùng version range, thay bằng version cụ thể. Giải thích cache Maven có còn quyết định phiên bản dependency không.
3. **Đọc dependency graph:** chạy `dependency:tree`, tìm Mockito, Byte Buddy và JUnit Platform. Kiểm tra có override hoặc phiên bản không tương thích theo policy dự án không.
4. **Tạo agent JAR:** cấu hình `maven-dependency-plugin` copy `mockito-core` theo `mockito.version` vào `target/agents/mockito-core.jar`. Kiểm tra file được tạo sau pha `process-test-resources`.
5. **Cấu hình Surefire:** thêm `-javaagent` vào `argLine`, giữ quote đường dẫn có khoảng trắng; kiểm tra test JVM có fork theo thiết lập không.
6. **Mockito smoke test:** chạy `finalClient_whenMocked_returnsStubbedValue` và `staticMock_whenScopeCloses_restoresRealMethod` để phát hiện vấn đề inline instrumentation.
7. **JaCoCo:** giả sử `prepare-agent` tạo property `argLine`, cấu hình `@{argLine}` kết hợp với Mockito Java agent thay vì ghi đè.
8. **JUnit discovery:** đổi tên class test thành tên không theo pattern mặc định rồi quan sát Surefire report; cấu hình include có chủ đích hoặc đổi về `*Test`.
9. **Skip flags:** so sánh tác động của `-DskipTests` và chạy test bình thường. Vì sao exit code 0 không đủ để chứng minh test đã chạy?
10. **Fixture độc lập:** viết lại một test dùng mock `static` chung thành `@Mock` per-test với `MockitoExtension`. Kiểm tra strict stubbing thừa trong `@BeforeEach`.
11. **Async:** cho gateway Answer chờ một `CompletableFuture`, chủ động complete rồi chờ `result.get(timeout)` trước khi `verify`, không dùng sleep.
12. **Environment:** viết một test phụ thuộc `LocalDate.now()` rồi sửa để inject `Clock.fixed(...)`. So sánh khả năng tái tạo ở máy có múi giờ khác.
13. **CI workflow:** từ YAML mẫu ở phần 9, xác định những phần **đã pin** và những phần vẫn “moving” như `ubuntu-latest`, tag action và JDK patch.
14. **Chẩn đoán theo lớp:** phân biệt failure ở Maven dependency resolution, Surefire test discovery, Mockito agent initialization và assertion nghiệp vụ. Với mỗi loại, ghi bằng chứng nên lấy từ đâu.
15. **Regression:** sau khi sửa cấu hình agent, chạy một test interface mock, một test final/static mock và toàn suite; đối chiếu test count và Surefire reports trước/sau.

### Checklist trước khi merge thay đổi CI

- **Mã nguồn/commit** và lệnh chạy test có được ghi rõ không?
- **JDK vendor/version** local và CI có tương ứng với chính sách dự án không?
- Có dùng **Maven Wrapper** với distribution được pin và kiểm tra tính toàn vẹn phù hợp không?
- Các dependency quan trọng như JUnit/Mockito/Byte Buddy có được giải quyết theo **version set nhất quán** không?
- Phiên bản compiler, Surefire, dependency plugin và JaCoCo có được quản lý không?
- Test có dùng inline mock maker cần **startup Java agent** theo môi trường không?
- `mockito-core.jar` làm agent có **đúng version** và tồn tại trước khi Surefire chạy không?
- `argLine` có giữ đủ các agent khác, chẳng hạn JaCoCo, không?
- Surefire có chạy **đúng số test** và xuất báo cáo không?
- Các mock, spy, fake và scoped static/constructor mock có vòng đời độc lập không?
- Async test có chờ completion và cleanup executor đúng không?
- Có phụ thuộc thời gian, locale, static state, file, port, DB hoặc message broker ngoài ý muốn không?
- Pipeline có thể được tái hiện bằng **cùng Maven Wrapper command** ở local/container tương ứng không?
- Có tài liệu giải thích nguyên nhân root cause thay vì chỉ tắt strictness, bỏ test hoặc tăng sleep không?

**Tiêu chí hoàn thành:** người học cấu hình được một bộ kiểm thử JUnit 5/Mockito có version JDK/Maven/dependency/plugin rõ ràng; biết vì sao inline mocking cần instrumentation; tạo đúng JAR Mockito agent và truyền qua Surefire `-javaagent`; chạy và đọc test reports trong CI; đồng thời xác định được các lỗi độc lập môi trường như shared state, time zone và async timing.

**Ghi nhớ:** test tái tạo được không chỉ cần Mockito stubbing đúng, mà còn cần **cùng code, cùng toolchain, cùng dependency graph, cùng cách khởi chạy test JVM và fixture độc lập**. Hãy cố định những yếu tố có thể thay đổi, dùng Maven Wrapper và Java agent có cấu hình rõ ràng khi cần, kiểm tra số test thật sự được chạy, rồi chẩn đoán sự cố theo đúng lớp thay vì che lỗi bằng `lenient()`, `Thread.sleep(...)` hay `-DskipTests`.
