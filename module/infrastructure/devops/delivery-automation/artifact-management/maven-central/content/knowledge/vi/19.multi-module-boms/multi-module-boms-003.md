# Xuất bản POM cha và kiểm tra khả năng phân giải từ máy sạch

Trong dự án Maven nhiều module, POM cha thường giữ các quy tắc dùng chung như groupId/version, dependencyManagement, pluginManagement, thuộc tính build và metadata dự án. Khi module con được phát hành cho người dùng bên ngoài, Maven phải đọc được POM cha để dựng effective model trước khi giải quyết dependency. Vì vậy, nếu POM con tham chiếu một parent POM chưa được publish, người tiêu thụ có thể gặp lỗi Non-resolvable parent POM dù JAR của thư viện đã nằm trên Maven Central.

Một build thành công trên máy phát triển chưa chứng minh parent đã được xuất bản: Maven có thể lấy POM cha từ thư mục checkout hoặc local repository. Bài này trình bày cách phát hành POM cha như một artifact độc lập, tổ chức quan hệ parent/aggregator trong multi-module project và kiểm chứng từ một local Maven repository hoàn toàn mới.

## 1. Parent POM và aggregator POM có vai trò khác nhau

Hai vai trò thường cùng nằm trong một file pom.xml ở thư mục gốc, nhưng chúng giải quyết hai vấn đề khác nhau:

| Vai trò | Cách khai báo | Tác dụng |
| --- | --- | --- |
| Parent POM | Module con khai báo phần parent với groupId, artifactId và version | Cung cấp cấu hình và metadata được kế thừa |
| Aggregator POM | POM gốc khai báo phần modules | Gom nhiều module vào cùng một lần chạy Maven reactor |

Một POM có thể vừa là parent vừa là aggregator. Ví dụ platform-parent có thể khai báo các module platform-api và platform-core, đồng thời các module đó khai báo platform-parent trong phần parent.

Không phải aggregator nào cũng cần publish. Nếu các module không kế thừa aggregator POM và không có consumer nào tham chiếu nó, POM đó có thể chỉ phục vụ build nội bộ. Ngược lại, nếu POM là parent của artifact công khai, nó phải được phân phối ở repository mà consumer có thể truy cập.

## 2. Vì sao phải publish parent POM?

Maven cần giải quyết parent POM để tạo effective model của module con. Các phần thường được kế thừa gồm:

- groupId và version khi module con không khai báo lại.
- properties dùng chung cho version dependency và cấu hình build.
- dependencyManagement và dependencies.
- build/plugins, pluginManagement và plugin executions.
- licenses, developers, SCM và nhiều metadata dự án khác.

Ví dụ module platform-api khai báo parent là com.acme.platform:platform-parent:2.1.0. Khi một ứng dụng tải platform-api, Maven phải đọc POM của platform-api rồi giải quyết parent platform-parent trước khi có thể hoàn thiện model và dependency graph.

Nếu parent chỉ tồn tại trong máy của tác giả hoặc trong repository nội bộ không truy cập được từ môi trường consumer, người dùng Maven Central sẽ không thể dựng model đầy đủ. JAR có thể tải được nhưng dependency vẫn thất bại ở bước đọc POM.

### Kiểm tra cả chuỗi parent

Nếu platform-parent lại kế thừa từ company-parent, thì company-parent cũng phải có thể phân giải được. Việc publish một mắt xích ở giữa không đủ nếu ancestor của nó chỉ nằm trong repository riêng.

Trước khi release, vẽ chuỗi parent từ POM con lên đến POM gốc và xác định nơi lưu từng POM. Mọi parent cần thiết cho consumer công khai phải được publish hoặc được thay thế bằng một POM phát hành tự chứa theo chính sách của dự án.

## 3. Parent POM là một artifact có packaging pom

Một POM cha thường có packaging là pom:

~~~xml
<groupId>com.acme.platform</groupId>
<artifactId>platform-parent</artifactId>
<version>2.1.0</version>
<packaging>pom</packaging>
~~~

Tọa độ GAV xác định đường dẫn của POM trong Maven repository:

~~~text
com/acme/platform/platform-parent/2.1.0/platform-parent-2.1.0.pom
~~~

Với packaging pom, artifact chính là chính file POM. Không cần tạo một JAR giả chỉ để parent POM có thể publish. Các tệp checksum và chữ ký tương ứng vẫn cần được chuẩn bị theo yêu cầu của Central.

### Parent POM và BOM không giống nhau

- Parent POM dùng quan hệ kế thừa trong phần parent của POM con.
- BOM được import trong dependencyManagement để quản lý version của dependency.

Cả hai thường có packaging pom và đều được publish như artifact POM riêng. Tuy nhiên, consumer dùng cú pháp khác nhau và Maven áp dụng chúng theo mục đích khác nhau. Không đổi một parent POM thành BOM chỉ bằng cách đổi tên artifact.

## 4. Thiết kế POM cha có thể phát hành công khai

Ví dụ POM cha tối giản:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.platform</groupId>
    <artifactId>platform-parent</artifactId>
    <version>2.1.0</version>
    <packaging>pom</packaging>

    <name>Acme Platform Parent</name>
    <description>Shared build and dependency configuration for Acme Platform modules.</description>
    <url>https://example.com/acme-platform</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
        </license>
    </licenses>

    <developers>
        <developer>
            <id>acme-platform</id>
            <name>Acme Platform Team</name>
            <email>platform@example.com</email>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://example.com/acme/platform.git</connection>
        <developerConnection>scm:git:ssh://git@example.com/acme/platform.git</developerConnection>
        <url>https://example.com/acme/platform</url>
    </scm>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.version>5.11.4</junit.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit</groupId>
                <artifactId>junit-bom</artifactId>
                <version>5.11.4</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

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
            </plugins>
        </pluginManagement>
    </build>
</project>
~~~

Các domain, email, version và thông tin dự án trong ví dụ chỉ minh họa. Khi phát hành thật, thay bằng metadata hợp lệ của tổ chức và plugin version đã được kiểm chứng.

### Những điều cần kiểm tra trước publish

1. GAV thuộc namespace mà tổ chức có quyền publish.
2. Packaging được đặt rõ là pom.
3. name, description, project URL, license, developer và SCM phản ánh dự án thực tế.
4. Version parent ổn định, không kết thúc bằng -SNAPSHOT khi phát hành release.
5. Parent không tham chiếu một ancestor riêng tư mà consumer công khai không thể truy cập.
6. Các version property và cấu hình plugin không chứa placeholder hoặc version động.
7. POM đã resolve được trong môi trường kiểm thử độc lập.

Central yêu cầu POM metadata cho artifact được publish. Với packaging pom, artifact chính là POM nên không cần JAR, sources JAR hoặc Javadoc JAR chỉ để làm cho parent POM có hình dạng như thư viện Java. Hãy tạo checksum và chữ ký cho POM theo yêu cầu phát hành.

## 5. Khai báo parent trong module con

Giả sử project có cấu trúc:

~~~text
platform/
├── pom.xml
├── platform-api/
│   └── pom.xml
└── platform-core/
    └── pom.xml
~~~

POM gốc vừa là aggregator vừa là parent:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme.platform</groupId>
    <artifactId>platform-parent</artifactId>
    <version>2.1.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>platform-api</module>
        <module>platform-core</module>
    </modules>
</project>
~~~

Module con tham chiếu parent:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.acme.platform</groupId>
        <artifactId>platform-parent</artifactId>
        <version>2.1.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>platform-api</artifactId>
    <packaging>jar</packaging>
</project>
~~~

Trong checkout này, relativePath trỏ tới POM gốc. Maven có thể dùng file đó khi build reactor, nhờ vậy không cần parent đã được cài sẵn trong local repository để phát triển.

### Khi nào dùng relativePath rỗng?

Nếu module không có parent POM ở vị trí tương đối mong đợi và phải lấy parent từ repository, có thể dùng:

~~~xml
<parent>
    <groupId>com.acme.platform</groupId>
    <artifactId>platform-parent</artifactId>
    <version>2.1.0</version>
    <relativePath/>
</parent>
~~~

relativePath rỗng yêu cầu Maven bỏ qua việc tìm parent bằng đường dẫn file mặc định và phân giải qua repository. Đây là cách hữu ích cho một consumer fixture độc lập. Trong Maven 3, nếu module đang cần parent từ một file trong cùng reactor, không tùy tiện đặt relativePath rỗng rồi giả định reactor sẽ luôn tìm parent thay thế; hãy kiểm tra hành vi theo phiên bản Maven đang dùng. Maven 4 có thêm khả năng tìm parent trong các project của build khi relativePath rỗng.

## 6. Publish parent POM cùng multi-module reactor

Nếu parent POM là một module trong cùng reactor với các module con, chạy lifecycle deploy ở thư mục gốc:

~~~bash
./mvnw clean deploy
~~~

Maven reactor xây dựng các project theo quan hệ phụ thuộc và chạy lifecycle deploy cho từng project. Packaging pom có binding deploy để triển khai chính POM artifact. Do đó, POM gốc có thể được publish cùng các module con trong một lần chạy, miễn là cấu hình Central Publishing Maven Plugin và phạm vi bundle bao gồm module parent.

Ví dụ plugin publish trong POM gốc:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>YOUR_VERIFIED_PLUGIN_VERSION</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central</publishingServerId>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Thay YOUR_VERIFIED_PLUGIN_VERSION bằng version cụ thể đã được dự án kiểm chứng và ghim. Server ID central phải khớp với server trong Maven settings.xml, nơi cung cấp Central Portal user token.

### Xác nhận parent thật sự có trong deployment

Không chỉ dựa vào dòng BUILD SUCCESS. Kiểm tra bundle hoặc nội dung deployment trên Portal để xác nhận có tọa độ:

~~~text
com.acme.platform:platform-parent:2.1.0:pom
com.acme.platform:platform-api:2.1.0:jar
com.acme.platform:platform-core:2.1.0:jar
~~~

Nếu cấu hình plugin loại trừ artifact hoặc module, POM cha có thể không được đưa vào bundle như dự kiến. Kiểm tra PURL, file list và POM thực tế trước khi publish.

### Nếu publish parent và child ở hai deployment riêng

Khi parent và child không nằm trong cùng một bundle, publish parent trước. Chờ parent POM xuất hiện và tải được từ Maven Central rồi mới publish child. Điều này giúp consumer có thể phân giải parent khi POM của child được đọc.

## 7. Những gì cần có trong bundle của parent POM

Một component parent có packaging pom thường có các tệp:

~~~text
com/acme/platform/platform-parent/2.1.0/
├── platform-parent-2.1.0.pom
├── platform-parent-2.1.0.pom.asc
├── platform-parent-2.1.0.pom.md5
├── platform-parent-2.1.0.pom.sha1
├── platform-parent-2.1.0.pom.sha256
└── platform-parent-2.1.0.pom.sha512
~~~

Tên checksum cụ thể phụ thuộc cấu hình công cụ publish. Central Publishing Maven Plugin có thể tự tạo checksum theo cấu hình; chữ ký OpenPGP cần được tạo bởi quy trình ký của dự án. Không tạo JAR rỗng cho parent POM.

Nếu parent POM được phát hành cùng module con, mỗi component có thư mục version riêng theo GAV. Không đặt POM cha vào thư mục của module con và không đổi tên artifact để làm cho Maven tìm thấy.

## 8. Phân biệt thành công của reactor và khả năng resolve từ repository

Một lệnh build ở root có thể thành công vì Maven đang có sẵn parent file:

~~~text
Checkout project
    |
    v
platform/pom.xml
    |
    +----> platform-api/pom.xml
    |
    +----> platform-core/pom.xml
~~~

Điều đó chỉ chứng minh các module trong checkout có thể dùng parent theo cấu trúc file hiện tại. Nó chưa chứng minh POM cha đã được deploy.

Tương tự, nếu máy phát triển đã từng chạy install hoặc build một dự án khác dùng cùng parent, local repository có thể chứa POM cha. Khi đó, một consumer build vẫn chạy dù Central chưa có parent.

Để kiểm tra đúng khả năng phân giải từ repository, cần:

1. Dùng một thư mục consumer độc lập, không nằm bên dưới checkout có POM cha.
2. Dùng local Maven repository mới, chưa có parent hoặc child artifact.
3. Khai báo đúng GAV parent hoặc dependency child đã phát hành.
4. Chạy Maven ở chế độ online để nó lấy POM từ remote repository.
5. Xác nhận parent POM được tải và effective model/dependency graph được dựng thành công.

## 9. Tạo consumer fixture để kiểm tra parent từ Central

Tạo một thư mục riêng, ví dụ parent-resolution-check, với POM:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.acme.platform</groupId>
        <artifactId>platform-parent</artifactId>
        <version>2.1.0</version>
        <relativePath/>
    </parent>

    <groupId>com.acme.platform.verification</groupId>
    <artifactId>parent-resolution-check</artifactId>
    <version>1.0.0</version>
</project>
~~~

POM này chủ động để relativePath rỗng để buộc Maven tìm parent trong local/remote repository. Nó phải nằm ngoài thư mục project có file ../pom.xml trùng tọa độ parent.

Để phân biệt parent đã được lấy từ repository, đặt một property đặc trưng trong parent POM, ví dụ:

~~~xml
<properties>
    <platform.parent.release>platform-parent-2.1.0</platform.parent.release>
</properties>
~~~

Sau khi publish parent, chạy kiểm tra với local repository mới.

### Linux/macOS

~~~bash
rm -rf /tmp/m2-parent-resolution-check
./mvnw -f parent-resolution-check/pom.xml \
  -Dmaven.repo.local=/tmp/m2-parent-resolution-check \
  help:evaluate \
  -Dexpression=platform.parent.release \
  -q -DforceStdout
~~~

### Windows PowerShell

~~~powershell
$repo = Join-Path $env:TEMP "m2-parent-resolution-check"
Remove-Item -LiteralPath $repo -Recurse -Force -ErrorAction SilentlyContinue
.\mvnw.cmd -f .\parent-resolution-check\pom.xml "-Dmaven.repo.local=$repo" help:evaluate -Dexpression=platform.parent.release -q -DforceStdout
~~~

Kết quả mong đợi là giá trị:

~~~text
platform-parent-2.1.0
~~~

Maven phải tải parent POM từ repository vì local repository mới và relativePath rỗng. Nếu lệnh báo Non-resolvable parent POM, hãy kiểm tra GAV, trạng thái publish, URL repository, quyền truy cập và ancestor chain.

## 10. Kiểm tra POM của child artifact từ máy sạch

Phép thử trực tiếp parent ở trên hữu ích, nhưng consumer thực tế thường thêm dependency vào ứng dụng. Hãy tạo một POM độc lập khác không khai báo parent:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme.consumer</groupId>
    <artifactId>platform-consumer-check</artifactId>
    <version>1.0.0</version>

    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>platform-api</artifactId>
            <version>2.1.0</version>
        </dependency>
    </dependencies>
</project>
~~~

Chạy dependency tree trong local repository mới:

~~~bash
./mvnw -f consumer-check/pom.xml \
  -Dmaven.repo.local=/tmp/m2-parent-resolution-check \
  dependency:tree
~~~

Với Windows, dùng đường dẫn repository mới tương ứng trong PowerShell. Lệnh này buộc Maven tải POM của platform-api, phân giải parent của nó, rồi đọc dependency metadata. Nếu JAR và POM của child có trên Central nhưng parent POM thiếu hoặc sai version, model resolution sẽ thất bại.

Nếu muốn tách bạch hoàn toàn, dùng một thư mục local repository khác cho bài thử consumer dependency. Không chạy install trước đó trong cùng thư mục repository mới vì sẽ làm phép thử mất ý nghĩa.

## 11. Kiểm tra đường dẫn POM trực tiếp trên Maven Central

Với GAV:

~~~text
com.acme.platform:platform-parent:2.1.0
~~~

URL POM tương ứng:

~~~text
https://repo.maven.apache.org/maven2/com/acme/platform/platform-parent/2.1.0/platform-parent-2.1.0.pom
~~~

Có thể mở URL hoặc dùng curl:

~~~bash
curl --fail --show-error --location \
  https://repo.maven.apache.org/maven2/com/acme/platform/platform-parent/2.1.0/platform-parent-2.1.0.pom
~~~

Kiểm tra nội dung trả về:

- GAV trong POM đúng với đường dẫn.
- Packaging là pom.
- Metadata license/developer/SCM có mặt và đúng.
- Phần parent của chính parent (nếu có) cũng có thể resolve.
- DependencyManagement và properties cần thiết được giữ nguyên.

URL trả về HTTP 200 là bằng chứng file có thể tải tại đường dẫn đó, nhưng vẫn cần chạy consumer fixture để kiểm tra Maven model resolution thực tế.

## 12. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Non-resolvable parent POM | Parent chưa publish, sai version/GAV hoặc repository không truy cập được | Kiểm tra POM cha tại URL Maven Central và đối chiếu phần parent của child |
| Build reactor thành công nhưng consumer thất bại | Parent chỉ được lấy từ ../pom.xml hoặc local repository | Thử trong thư mục consumer riêng với local repository mới |
| Child POM trỏ sai parent | GroupId/artifactId/version không trùng parent artifact đã publish | Đồng bộ tọa độ và publish đúng version parent |
| relativePath chọn nhầm POM | Có một ../pom.xml nhưng GAV không đúng hoặc trỏ tới parent khác | Chỉ định đúng đường dẫn trong reactor hoặc dùng relativePath rỗng khi cần repository lookup |
| Parent POM không có trong bundle | Module parent bị exclude hoặc không nằm trong reactor deploy | Kiểm tra file list/PURL của deployment và cấu hình publish |
| Parent có parent riêng tư | Ancestor chỉ nằm trong repository nội bộ | Publish ancestor phù hợp hoặc loại bỏ phụ thuộc riêng tư khỏi POM công khai |
| Parent POM có packaging jar mặc định | Thiếu khai báo packaging pom | Đặt packaging pom và phát hành lại version phù hợp trước khi child phụ thuộc |
| Parent được publish sau child trong deployment tách rời | Consumer đọc child trước khi parent có mặt | Publish parent trước, xác minh tải được rồi mới publish child |
| Máy phát triển vẫn build được sau khi parent bị thiếu trên Central | ~/.m2 đã có parent từ lần build/install trước | Dùng -Dmaven.repo.local trỏ đến thư mục mới và kiểm tra lại |
| POM tải được nhưng consumer vẫn resolve lỗi | POM có parent chain hoặc dependency metadata bị thiếu | Đọc toàn bộ chuỗi parent và chạy dependency:tree trong local repository sạch |

## 13. Checklist trước khi phát hành parent POM

- [ ] Parent có GAV ổn định và namespace đã xác minh.
- [ ] Packaging được khai báo là pom.
- [ ] POM có name, description, URL, license, developers và SCM phù hợp.
- [ ] Các property/dependencyManagement/pluginManagement được review như API cấu hình công khai.
- [ ] Parent chain không phụ thuộc repository riêng tư mà consumer không thể truy cập.
- [ ] Module con tham chiếu đúng GAV parent.
- [ ] relativePath phản ánh đúng cách phát triển trong reactor.
- [ ] Parent POM được đưa vào bundle/deployment.
- [ ] POM có checksum và chữ ký theo yêu cầu Central.
- [ ] Deployment đã được validation và publish thành công.
- [ ] POM tải được từ URL Maven Central suy ra từ GAV.
- [ ] Consumer fixture chạy với local Maven repository mới.
- [ ] Dependency tree của child artifact resolve thành công từ repository công khai.

## 14. Bài tập thực hành

### Bài tập 1: Parent POM có cần JAR không?

Một dự án phát hành platform-parent với packaging pom. Nhóm build không tạo file platform-parent-2.1.0.jar.

**Câu hỏi:** Đây có phải lỗi phát hành không?

**Đáp án:** Không. Với packaging pom, artifact chính là POM. Không cần tạo JAR giả. Cần kiểm tra POM, checksum và chữ ký theo yêu cầu publication.

### Bài tập 2: Reactor xanh nhưng consumer đỏ

Maven build ở thư mục gốc thành công. Consumer tải platform-api từ Central nhưng báo Non-resolvable parent POM.

**Câu hỏi:** Nguyên nhân có khả năng nhất là gì?

**Đáp án:** Reactor đã dùng parent POM từ checkout hoặc local repository, nhưng parent artifact chưa được publish hoặc child POM tham chiếu sai GAV. Kiểm tra URL parent trên Central và thử bằng local repository mới.

### Bài tập 3: Chọn relativePath

platform-api nằm trong thư mục con của một reactor và parent POM nằm ở thư mục gốc. Nhóm muốn Maven dùng POM gốc khi phát triển.

**Câu hỏi:** relativePath nên khai báo thế nào?

**Đáp án:** Có thể dùng ../pom.xml hoặc để mặc định nếu cấu trúc đúng. Khi kiểm tra repository resolution, tạo consumer fixture riêng và đặt relativePath rỗng để buộc lấy parent từ repository.

### Bài tập 4: Parent của parent không có trên Central

platform-parent đã publish nhưng lại khai báo company-parent:5.0.0, chỉ có trong Nexus nội bộ.

**Câu hỏi:** Người dùng chỉ cấu hình Maven Central có resolve platform-api được không?

**Đáp án:** Không nếu Maven không truy cập được company-parent. Ancestor chain cũng phải được resolve. Cần publish parent phù hợp hoặc thiết kế POM công khai không phụ thuộc parent riêng tư.

### Bài tập 5: Tách deployment

Nhóm phát hành platform-api và platform-parent bằng hai deployment riêng. Deployment child đã PUBLISHED nhưng parent đang VALIDATED.

**Câu hỏi:** Có thể kết luận consumer đã resolve được platform-api không?

**Đáp án:** Chưa. Parent chưa được publish nên POM child có thể không resolve. Publish parent trước, đợi POM có thể tải từ Central rồi chạy lại consumer fixture.

### Bài tập 6: Local repository đã có parent

Lệnh dependency:tree chạy thành công trên máy developer, nhưng nhóm chưa biết parent POM có trên Central hay không.

**Câu hỏi:** Cần thay đổi gì trong phép thử?

**Đáp án:** Dùng -Dmaven.repo.local trỏ đến thư mục mới, không chạy install trước, và tạo consumer fixture ở ngoài checkout. Khi Maven cần parent, nó phải tải từ repository từ xa.

### Bài tập 7: Kiểm tra artifact sau publish

Portal báo deployment PUBLISHED và POM child tải được. Nhóm vẫn chưa xác nhận parent có thể resolve.

**Câu hỏi:** Bước kiểm chứng cuối cùng nên là gì?

**Đáp án:** Tải URL POM parent trực tiếp, sau đó chạy consumer fixture hoặc dependency:tree với local repository mới. Kiểm tra cả parent chain và GAV trong POM thực tế.

Một parent POM chỉ thực sự sẵn sàng cho người tiêu thụ khi **artifact POM đã được publish ở đúng GAV, mọi ancestor đều có thể phân giải và một consumer độc lập có thể dựng effective model từ repository sạch**. Build reactor thành công là bước kiểm tra cấu trúc dự án; phép thử local repository mới mới chứng minh người dùng bên ngoài không phụ thuộc vào file hoặc cache trên máy của nhóm phát hành.

## Tài liệu tham khảo chính thức

- [Apache Maven: POM Reference](https://maven.apache.org/pom.html) — quan hệ parent, relativePath và các thành phần POM được kế thừa.
- [Apache Maven: Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html) — cách Maven tìm parent POM từ đường dẫn tương đối và repository.
- [Apache Maven: Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html) — lifecycle binding của packaging pom, install và deploy.
- [Apache Maven Deploy Plugin](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html) — triển khai artifact tới remote repository.
- [Sonatype: Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — tạo bundle và publish qua Central Publisher Portal.
- [Sonatype: Publishing Requirements](https://central.sonatype.org/publish/requirements/) — GAV và POM metadata bắt buộc.

Tài liệu được đối chiếu với tài liệu Apache Maven và Sonatype ngày 30/11/2026. Kiểm tra lại tài liệu phiên bản Maven đang dùng, đặc biệt khi áp dụng Maven 4 và thay đổi quy tắc parent inference.
