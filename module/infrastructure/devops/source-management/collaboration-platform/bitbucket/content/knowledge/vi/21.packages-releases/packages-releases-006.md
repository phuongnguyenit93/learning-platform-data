# Xuất bản và sử dụng Maven package từ quy trình Java

## 1. Mục tiêu, tình huống thực tế và phạm vi

Một nhóm Java phát triển thư viện `checkout-contracts` chứa DTO, enum hoặc interface dùng chung giữa nhiều microservices. Trước đây, mỗi đội có thể copy source code của thư viện, tạo Git submodule hoặc đẩy file `.jar` lên một thư mục chia sẻ. Các cách đó dễ dẫn tới **khó truy vết phiên bản**, nhầm dependency, thiếu quản lý quyền và không biết artifact được xây từ commit/build nào.

**Bitbucket Cloud Packages** hỗ trợ **Apache Maven registry**: bạn có thể tạo một Maven package gắn với repository Git, xuất bản artifact bằng `mvn deploy` và dùng artifact đó trong dự án Java khác qua tọa độ `groupId:artifactId:version`. Quy trình này kết nối code review, Git tags, Bitbucket Pipelines, package registry, phân quyền, build status và phát hành theo nhóm.

Bài thuộc chương **Gói và bản phát hành** của module **COLLABORATION_BITBUCKET** — học tổ chức cộng tác trên Bitbucket thông qua workspace, repository, Git branch, pull request, code review, merge checks, Pipelines, webhook, runner và bảo mật.

Sau bài học, bạn có thể:

1. Phân biệt **Git repository**, **Maven artifact**, **Maven package registry** và **Pipelines build artifact**.
2. Kiểm tra điều kiện dùng Bitbucket Packages, **tạo package trước** với đúng `groupId`, `artifactId` và repository liên kết.
3. Chọn **Private** hoặc **Internal** và giải thích quyền Admin/Write/Read đối với package.
4. Cấu hình `pom.xml` có `distributionManagement`, tạo JAR Java và xuất bản bằng `mvn deploy`.
5. Xác thực qua **Atlassian API token** trên máy cá nhân và qua cặp biến **`BITBUCKET_PACKAGES_USERNAME` / `BITBUCKET_PACKAGES_TOKEN`** trong Pipelines.
6. Cấu hình project consumer với `repositories` và `dependencies` để tải package từ `https://maven.apkg.io/<workspace-slug>`.
7. Thiết kế CI **PR chỉ kiểm thử**, còn publish chỉ chạy từ phiên bản/commit được phê duyệt; bảo đảm trùng khớp Git tag và Maven version.
8. Phân biệt **release** và **SNAPSHOT**, hiểu vấn đề cache, version collision, quyền truy cập liên repository và truy vết artifact về pipeline.
9. Chẩn đoán HTTP 401/403/404, sai `settings.xml` server ID, package chưa tạo, credential không đúng scope, artifact không tải được.
10. Hoàn thành bài thực hành an toàn bằng một thư viện Java nhỏ và ứng dụng dùng lại thư viện.

> **Phạm vi:** Dành cho **Bitbucket Cloud**, không dùng lẫn endpoint của Bitbucket Data Center hoặc Nexus/Artifactory. Maven và npm được Atlassian công bố hỗ trợ trong Bitbucket Packages từ **tháng 4/2026**. Các workspace, repo, tọa độ Maven và version trong bài đều **giả định**, không phải package đã được tạo. Không chạy `mvn deploy` vào registry thật nếu chưa được chủ sở hữu cho phép.

## 2. Bốn thành phần cần phân biệt

| Thành phần | Được quản lý ở đâu? | Chức năng chính |
| --- | --- | --- |
| **Git repository** | Bitbucket Cloud repository. | Lưu source Java, `pom.xml`, scripts, `bitbucket-pipelines.yml` và lịch sử commit/PR. |
| **Maven coordinates** | `pom.xml`: `groupId`, `artifactId`, `version`, `packaging`. | Định danh một bản artifact trong hệ sinh thái Maven. |
| **Bitbucket Maven package** | Bitbucket **Packages** tại workspace/project/repository; được **liên kết với một repository**. | Chứa các base versions/versions và cho phép upload/download thông qua Maven registry. |
| **Pipelines artifacts** | Các file build được một Pipeline step lưu chuyển/tải về. | Hỗ trợ các step/build ngắn hạn; **không tự là Maven package version** có thể `dependency` từ dịch vụ khác. |

Ví dụ giả định:

~~~text
Workspace slug: team-learning
Source repository: checkout-contracts
Maven registry URL: https://maven.apkg.io/team-learning

groupId:    vn.example.checkout
artifactId: checkout-contracts
version:    1.2.0
packaging:  jar

Maven coordinate:
  vn.example.checkout:checkout-contracts:1.2.0

Local Maven build output:
  target/checkout-contracts-1.2.0.jar
~~~

**Không nhầm:** File `target/checkout-contracts-1.2.0.jar` là kết quả build trên máy; nó trở thành một version có thể dùng từ **Bitbucket Packages** chỉ sau khi **publish thành công** vào registry và được registry lưu/cho truy cập.

~~~mermaid
flowchart LR
    SRC["Bitbucket repository<br/>Source + pom.xml"] --> PR["Pull request<br/>Review + test"]
    PR --> MERGE["Commit/tag được duyệt"]
    MERGE --> CI["Bitbucket Pipelines<br/>mvn verify → mvn deploy"]
    CI --> REG["Bitbucket Packages<br/>Maven registry"]
    REG --> CON["Consumer service<br/>Maven dependency"]
    CI --> TRACE["Pipeline run / Commit SHA"]
    TRACE --> REG
~~~

Nguồn: [Atlassian — Bitbucket Packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/) và [Atlassian — Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/).

## 3. Điều kiện sử dụng và mô hình quyền

### 3.1. Kiểm tra tính khả dụng trước khi viết YAML

Bitbucket Packages theo tài liệu Atlassian hiện dành cho **workspace có gói Standard hoặc Premium** và có các giới hạn về dung lượng/băng thông theo gói. Bài công bố Maven/npm của Atlassian lưu ý **workspace trả phí theo tháng** và không hỗ trợ **personal workspaces** cho việc kết nối Packages tại thời điểm công bố. Tổ chức nên kiểm tra tình trạng kích hoạt, entitlement và giá thực tế trong quản trị workspace trước khi áp dụng.

Các bước:

1. Mở workspace Bitbucket Cloud của nhóm, xác nhận gói/Packages đã khả dụng.
2. Xác minh repository sẽ sở hữu source/package và người chịu trách nhiệm.
3. Kiểm tra trong workspace/project/repository có mục **Packages**.
4. Nếu thiếu Packages, kiểm tra điều kiện gói và quá trình kích hoạt; **không tự kết luận** Maven registry của Bitbucket phải có trên mọi Free/personal workspace.
5. Dự kiến giới hạn storage/network và chính sách lifecycle, nhất là nếu pipeline tạo nhiều SNAPSHOT versions.

### 3.2. Package được gắn với **một repository**

Bitbucket Packages dùng namespace ở **workspace**; package được **liên kết với một repository**, và quyền của package liên quan quyền trên repository đó. Theo tài liệu:

| Quyền đối với repository liên kết | Hành động package |
| --- | --- |
| **Admin** | Có thể **tạo package** gắn với repository và xóa cả package, cùng các quyền khác. |
| **Write** | Có thể **publish** và xóa một số versions theo quyền. |
| **Read** | Có thể **consume** package đã publish. |
| **Không có quyền** | Không tự được đọc private package. Cần quyền hoặc cơ chế Internal được quản trị cho phép. |

**Tạo package là bước riêng trước khi upload version.** Chỉ thêm `distributionManagement` rồi chạy `mvn deploy` không thay cho việc đăng ký tên package với repository đúng trong giao diện Bitbucket.

### 3.3. Private và Internal khác nhau

| Chế độ | Ai có thể sử dụng? | Ai vẫn có quyền publish/delete? |
| --- | --- | --- |
| **Private** (mặc định) | Người có quyền truy cập repository liên kết. | Theo quyền Write/Admin của repository. |
| **Internal** | Thành viên workspace có thể xem/tải package **mà không cần quyền xem repository source**. | Không được mở rộng quyền ghi: vẫn yêu cầu quyền repository phù hợp. |

**Internal không có nghĩa public trên Internet.** Một người ngoài workspace không tự tải được chỉ vì package được đánh dấu Internal. Chế độ này phù hợp với thư viện dùng chung giữa nhiều nhóm thuộc **cùng workspace** nhưng không nên cấp mọi consumer quyền đọc repository source nhạy cảm.

**Phân tách rõ quyền đọc và quyền ghi:** Consumer chỉ cần đọc package, không cần quyền publish. Tránh sử dụng credential Admin để chạy `mvn dependency:resolve`.

### 3.4. Giới hạn token Pipelines theo repository

Atlassian cung cấp các biến mặc định trong mỗi Bitbucket Pipeline step:

~~~text
BITBUCKET_PACKAGES_USERNAME
BITBUCKET_PACKAGES_TOKEN
~~~

Chúng dùng để xác thực **natively** với Bitbucket Packages, **được giới hạn với các packages liên kết chính repository đang chạy pipeline**. Nếu consumer nằm trong **repository khác**, không mặc định token native của consumer được đọc package trong repository publisher — kể cả package nằm cùng workspace. Hãy dùng danh tính/API token có **read scope và quyền truy cập thực tế**, theo chế độ Private/Internal đã chọn.

Nguồn: [Atlassian — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/) và [Atlassian — Pipelines variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/).

## 4. Tạo Maven package trong giao diện Bitbucket

Giả sử nhóm muốn công bố:

~~~text
Workspace: team-learning
Repository: checkout-contracts
Group ID: vn.example.checkout
Artifact ID: checkout-contracts
Access: Private
~~~

Các bước chính thức:

1. Trên thanh điều hướng Bitbucket Cloud, chọn **Create**.
2. Chọn **Package**.
3. Trong **Package type**, chọn **Maven**.
4. Điền **Group ID** chính xác: `vn.example.checkout`.
5. Điền **Artifact ID** chính xác: `checkout-contracts`.
6. Tại **Repository**, chọn repository `checkout-contracts` được phép sở hữu package.
7. Chọn **Private** để giới hạn truy cập theo repository; chỉ chọn **Internal** sau khi cân nhắc người nhận trong toàn workspace.
8. Nhấn **Create**, mở package mới và kiểm tra tên/loại/repository liên kết/visibility.

Sau khi tạo, Maven registry endpoint của workspace là:

~~~text
https://maven.apkg.io/team-learning
~~~

Đường dẫn của endpoint dùng **workspace slug**, không cần tự thêm `/repository-slug` hay cấu trúc Maven package path vào `distributionManagement`. Maven client tự tạo request theo tọa độ và Maven repository layout.

**Package name phải khớp `pom.xml`.** Nếu tạo package `vn.example.checkout:checkout-contracts` nhưng publish một Maven project có `groupId=vn.example.payment` hoặc `artifactId=checkout-sdk`, đừng mặc định chúng trỏ tới cùng package. Kiểm tra coordinates, package được tạo sẵn và quyền ghi.

### 4.1. Xem package và phiên bản

Theo Atlassian, có thể xem Packages ở cấp **workspace**, **project** hoặc **repository**. Mở tên Maven package để xem danh sách **base versions**, rồi mở một base version để xem các versions cụ thể (nhất là SNAPSHOT). Khi cần đối chiếu một lỗi build, ghi lại **version, thời điểm publish, repository liên kết và pipeline/build nếu có**, không chỉ chụp một màn hình “Package exists”.

## 5. Chuẩn bị một thư viện Java/Maven để publish

### 5.1. Cấu trúc thư mục tối giản

~~~text
checkout-contracts/
├── pom.xml
├── bitbucket-pipelines.yml
├── ci/
│   └── settings-packages.xml
└── src/
    └── main/
        └── java/
            └── vn/example/checkout/
                └── OrderState.java
~~~

Thư viện ví dụ chỉ chứa enum để tránh dependency bên ngoài:

~~~java
package vn.example.checkout;

public enum OrderState {
    CREATED,
    PAID,
    CANCELLED
}
~~~

File Java phải nằm đúng đường dẫn theo `package vn.example.checkout`; `artifactId` của Maven **không nhất thiết** là tên package Java. Dự án thực tế có thể gồm nhiều class và test; bài lab dùng ví dụ tối giản để tập trung vào đường đi artifact.

### 5.2. `pom.xml` của thư viện publisher

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example.checkout</groupId>
    <artifactId>checkout-contracts</artifactId>
    <version>1.2.0-SNAPSHOT</version>
    <packaging>jar</packaging>
    <name>Checkout Contracts</name>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>

    <distributionManagement>
        <repository>
            <id>bitbucket-packages</id>
            <name>Bitbucket Packages</name>
            <url>https://maven.apkg.io/team-learning</url>
        </repository>
    </distributionManagement>
</project>
~~~

Đây là project Java 17; máy local/CI phải có **JDK 17+** và Maven tương thích. `team-learning` chỉ là workspace giả định. Việc chọn `maven-compiler-plugin` với version cụ thể để ví dụ ổn định **không có nghĩa đó là bản mới nhất**. Trong repo production, pin các plugin/dependency versions theo chính sách security và compatibility.

**Vì sao dùng `distributionManagement`?** Nó xác định **đích publish** khi chạy `mvn deploy`. Thẻ `<repositories>` (xem phần consumer) mới xác định **nơi Maven tìm dependencies để tải về**. Hai phần có mục đích khác nhau.

### 5.3. Xác minh local build trước khi publish

~~~bash
java -version
mvn -version
mvn -B -ntp clean verify
ls -l target/checkout-contracts-1.2.0-SNAPSHOT.jar
~~~

`verify` đi qua các bước build/test/kiểm chứng của Maven lifecycle nhưng **không upload vào Bitbucket Packages**. Lệnh `mvn install` đưa artifact vào **local Maven repository** (thường `~/.m2/repository`); **không phải publish lên remote registry**. Lệnh `mvn deploy` mới gọi lifecycle deploy và **upload** theo cấu hình `distributionManagement`.

| Lệnh | Kết quả quan trọng |
| --- | --- |
| `mvn compile` | Biên dịch source Java. |
| `mvn test` | Chạy unit tests đã cấu hình. |
| `mvn package` | Tạo JAR/WAR theo `packaging`. |
| `mvn verify` | Chạy đến giai đoạn verify, không xuất bản package. |
| `mvn install` | Cài artifact vào `~/.m2/repository` local. |
| `mvn deploy` | Publish artifact và POM/metadata lên **remote repository** đã cấu hình. |

**Nguyên tắc CI:** PR/push chưa được phê duyệt thường chạy `verify`, không chạy `deploy`. Tên `deploy` ở đây là **Maven artifact publishing**, không đồng nghĩa đã triển khai ứng dụng lên server production.

Nguồn: [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html) và [Atlassian — Working with Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/).

## 6. Xác thực và bảo vệ credential

### 6.1. Máy cá nhân: Atlassian API token theo scope

Theo tài liệu Bitbucket Packages:

1. Truy cập trang quản lý Atlassian API tokens của tài khoản được phép.
2. Tạo **API token with scopes**, đặt tên và ngày hết hạn.
3. Chọn quyền `read:package:bitbucket` để **consume**.
4. Nếu người dùng được phép **publish**, bổ sung `write:package:bitbucket`.
5. Xác nhận tài khoản có quyền **Read/Write/Admin trên repository liên kết**, hoặc quyền đọc theo chế độ Internal.
6. Lưu token trong secret manager/biến môi trường an toàn, **không commit** vào `pom.xml` hay Git.

API token **không tự cấp quyền** vượt quyền của tài khoản/repository. Một token có write scope nhưng tài khoản không có Write permission không tự được publish. Ngược lại, tài khoản Admin vẫn nên dùng token **chỉ Read** cho consumer.

Atlassian API token khi dùng cho Maven repository sẽ được Maven gửi qua HTTP authentication từ `settings.xml` (username là **email Atlassian**, password là **API token**), không dùng `Bearer` tùy tiện. Nếu token hết hạn hoặc scope thiếu, Maven có thể báo lỗi 401/403.

### 6.2. `settings.xml` cục bộ: server ID phải khớp

Không nên ghi token thật vào file được commit. Trên máy cá nhân, cấu hình `~/.m2/settings.xml` (quyền file hạn chế) với **Maven environment variable interpolation**:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>bitbucket-packages</id>
            <username>${env.BB_PACKAGES_USER}</username>
            <password>${env.BB_PACKAGES_TOKEN}</password>
        </server>
    </servers>
</settings>
~~~

Trước khi chạy Maven, cung cấp hai biến thông qua shell/secret tool được tổ chức phê duyệt:

~~~bash
# Pseudocode môi trường shell; không copy token thật vào tài liệu.
# BB_PACKAGES_USER  = Atlassian email có quyền package
# BB_PACKAGES_TOKEN = API token with required scopes
test -n "$BB_PACKAGES_USER"
test -n "$BB_PACKAGES_TOKEN"
mvn -B -ntp -s "$HOME/.m2/settings.xml" clean verify
~~~

Ở đây lệnh `test -n` chỉ xác minh **biến tồn tại**, không in nội dung. Mẫu `settings.xml` chứa **placeholder tham chiếu env**, không chứa giá trị token. Maven thực sự nhận credential từ môi trường của process; nếu biến chưa có, lệnh publish/consume có thể bị từ chối.

**Khớp ID chính xác:**

~~~text
settings.xml:
    <server><id>bitbucket-packages</id>...</server>

publisher pom.xml:
    <distributionManagement><repository><id>bitbucket-packages</id>...

consumer pom.xml:
    <repositories><repository><id>bitbucket-packages</id>...
~~~

Nếu ID khác nhau, Maven không chọn đúng credentials cho registry, dù token và URL có vẻ hợp lệ.

### 6.3. Bitbucket Pipelines: ưu tiên xác thực native

Trong **Bitbucket Pipelines của repository liên kết với package**, Atlassian cung cấp:

~~~text
BITBUCKET_PACKAGES_USERNAME
BITBUCKET_PACKAGES_TOKEN
~~~

Chúng là **cặp xác thực cho Bitbucket Packages**, không phải `BITBUCKET_STEP_OIDC_TOKEN`, không phải Git clone token và cũng **không tự có quyền trên mọi repository khác**.

Tệp `ci/settings-packages.xml` có thể **commit an toàn nếu chỉ chứa tham chiếu env, không có secret thực**:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>bitbucket-packages</id>
            <username>${env.BITBUCKET_PACKAGES_USERNAME}</username>
            <password>${env.BITBUCKET_PACKAGES_TOKEN}</password>
        </server>
    </servers>
</settings>
~~~

Pipelines sẽ giải quyết biến ở **thời điểm Maven chạy**, không phải lưu token vào Git. Không in giá trị trong logs, không copy tệp settings chứa credential đã được thay vào artifact, và không thêm secret vào URL hoặc command arguments.

### 6.4. Những cách “debug” nguy hiểm

**Không** dùng:

~~~text
In toàn bộ môi trường qua printenv/env.
Bật shell tracing hoặc Maven -X khi xử lý token thật mà chưa kiểm soát log.
Đưa API token vào đường dẫn https://username:token@... rồi commit.
Đặt token trong pom.xml, bitbucket-pipelines.yml, Gradle build.gradle.
Lưu settings.xml chứa token thật vào Pipelines artifact/cache.
Dán token vào PR comment, Jira, Slack hoặc screenshot.
Lấy token của tài khoản Admin để consumer tải JAR đơn giản.
~~~

Nếu nghi token đã lộ, **thu hồi và tạo token mới ở Atlassian Account**; sửa biến/file CI thôi không vô hiệu hóa được token cũ. Đồng thời xem lại logs, artifacts, cache, quyền repository và các ứng dụng từng nhận token.

Nguồn: [Atlassian — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/), [Apache Maven — Settings Reference](https://maven.apache.org/settings.html).

## 7. Xuất bản package bằng Maven

### 7.1. Trình tự publish có kiểm soát

Khi **package đã được tạo** trong Bitbucket và actor có quyền Write:

1. Xác minh `groupId`/`artifactId` trong `pom.xml` trùng package đã tạo.
2. Kiểm tra `distributionManagement.repository.url` đúng `https://maven.apkg.io/<workspace-slug>`.
3. Kiểm tra `settings.xml` có `server.id` khớp `bitbucket-packages`, credential không lộ.
4. Chạy `mvn -B -ntp clean verify` và xem kết quả test, vulnerability/licensing checks của nhóm.
5. Chỉ khi được phép publish, chạy:

~~~bash
mvn -B -ntp -s "$HOME/.m2/settings.xml" clean deploy
~~~

6. Mở **Bitbucket → Packages → package → base version/version** và xác minh phiên bản đã xuất hiện.
7. Ghi lại source commit SHA, Maven version, Pipeline run/build ID nếu xuất bản qua CI.
8. Dùng một consumer độc lập để tải **đúng version** và kiểm tra class API; không chỉ tin bước upload trả exit code 0.

`clean deploy` sẽ đi qua build lifecycle rồi upload. Không chạy lại `deploy` vô điều kiện với cùng một release version chỉ để “kiểm tra” nếu chính sách yêu cầu **artifact version bất biến**.

### 7.2. Tệp nào thường được publish?

Với project `packaging=jar` thông thường, Maven deploy upload ít nhất artifact JAR cùng POM/metadata cần thiết theo Maven repository layout. Tùy plugin/configuration, có thể thêm **sources JAR, Javadoc JAR, checksums/signatures**. Các file local `target/*` không tự được upload toàn bộ; phải cấu hình classifier/artifact attachments nếu thật sự cần.

**Tọa độ Maven khác tên repo:** Maven dùng `groupId` + `artifactId` + `version` và classifier nếu có. Nếu bạn sửa `artifactId` trong `pom.xml`, consumer đang dùng tọa độ cũ **không tự nhận thư viện mới**.

### 7.3. Version release và SNAPSHOT

| Loại | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Snapshot** | `1.2.0-SNAPSHOT` | Phiên bản đang phát triển; có thể được publish nhiều build với timestamped snapshot versions. |
| **Release** | `1.2.0` | Phiên bản ổn định mà consumers có thể pin chính xác. |
| **Git tag** | `v1.2.0` | Đánh dấu Git commit được phê duyệt; **không tự xuất bản Maven artifact**. |
| **Bitbucket package version** | `1.2.0` hoặc snapshot version cụ thể. | Đối tượng được lưu trong package registry; có thể truy vết thao tác publish. |

Bitbucket Maven registry có phân cấp **base versions** và các versions thuộc base version, nhất là với `-SNAPSHOT`. Maven cũng dùng metadata/cache cho snapshots; consumer có thể cần `-U` hoặc cấu hình snapshot update policy phù hợp khi xem bản mới.

**Chính sách khuyến nghị:** Đừng sửa/nạp lại nội dung khác nhau lên cùng một **release version**. Dù giao diện có quyền xóa version, khả năng xóa **không phải bằng chứng** registry bảo đảm bất biến; nhóm nên coi release đã publish là bản cố định và muốn sửa phải tăng version.

Nguồn: [Atlassian — Working with the Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/) và [Apache Maven — POM Reference](https://maven.apache.org/pom.html).

## 8. Sử dụng Maven package từ một project Java khác

### 8.1. Bài toán consumer

Giả sử một service `checkout-api` muốn dùng enum `OrderState` của package đã publish:

~~~text
Publisher repo: checkout-contracts
Consumer repo:  checkout-api
Package:        vn.example.checkout:checkout-contracts:1.2.0
Registry:       https://maven.apkg.io/team-learning
~~~

**Điều kiện:** Version `1.2.0` đã **thực sự publish** và consumer có quyền tải. Nếu mới publish `1.2.0-SNAPSHOT` mà dependency đang chỉ `1.2.0`, Maven **không tự chuyển sang SNAPSHOT**.

### 8.2. `pom.xml` phía consumer

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example.service</groupId>
    <artifactId>checkout-api</artifactId>
    <version>0.1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <repositories>
        <repository>
            <id>bitbucket-packages</id>
            <name>Bitbucket Packages</name>
            <url>https://maven.apkg.io/team-learning</url>
            <releases>
                <enabled>true</enabled>
            </releases>
            <snapshots>
                <enabled>true</enabled>
            </snapshots>
        </repository>
    </repositories>

    <dependencies>
        <dependency>
            <groupId>vn.example.checkout</groupId>
            <artifactId>checkout-contracts</artifactId>
            <version>1.2.0</version>
        </dependency>
    </dependencies>
</project>
~~~

Vì có `<repositories>`, Maven biết **nơi tìm artifact**. Vì có `<dependency>`, Maven biết **tọa độ/version cụ thể** cần tải. Vì `settings.xml` có `server.id=bitbucket-packages`, Maven chọn đúng tài khoản để xác thực.

**Quan trọng:** Dự án consumer thường **không cần `distributionManagement`** để tải dependency. Nếu thêm nhầm `distributionManagement` vào consumer và chạy `mvn deploy`, bạn có thể vô tình cố publish chính service `checkout-api` lên package registry không được phép.

### 8.3. Xác thực khi tiêu thụ

Trên máy cá nhân, dùng `~/.m2/settings.xml` ở phần 6.2 và API token **read-only**:

~~~bash
test -n "$BB_PACKAGES_USER"
test -n "$BB_PACKAGES_TOKEN"
mvn -B -ntp -s "$HOME/.m2/settings.xml" -U dependency:tree
mvn -B -ntp -s "$HOME/.m2/settings.xml" test
~~~

`-U` yêu cầu Maven kiểm tra cập nhật snapshots/metadata thường xuyên hơn; không biến một release version cũ thành nội dung mới hợp lệ. Trong build production, **pin version release** và phụ thuộc vào cơ chế kiểm soát provenance/checksum/retention của nhóm thay vì buộc update một SNAPSHOT chưa ổn định.

### 8.4. Dùng class từ thư viện

Sau khi dependency được resolve, consumer có thể viết:

~~~java
package vn.example.service;

import vn.example.checkout.OrderState;

public final class CheckoutDemo {
    public static void main(String[] args) {
        OrderState state = OrderState.CREATED;
        System.out.println("Current order state: " + state);
    }
}
~~~

**Kiểm chứng đúng:** Source import được class, Maven build thành công và `dependency:tree` cho thấy đúng `vn.example.checkout:checkout-contracts:jar:1.2.0`. Không kết luận package đã được tải từ registry mới chỉ vì `mvn test` xanh: artifact có thể đã nằm sẵn trong **local Maven cache** từ một lần `mvn install`. Dùng máy/runner sạch hoặc local Maven repository độc lập khi cần chứng minh tải remote.

### 8.5. Làm sạch bẫy cache

Một tình huống gây hiểu nhầm:

~~~text
Developer đã chạy mvn install trên checkout-contracts version 1.2.0.
checkout-api khai dependency 1.2.0.
Maven tìm thấy artifact ngay trong ~/.m2/repository.
Build xanh dù Bitbucket Packages chưa từng nhận version 1.2.0.
~~~

Để xác minh publish/consume trong lab, **dùng runner sạch**, hoặc đặt local Maven repo riêng chỉ cho một lần thử (chỉ khi được phép và có đủ mạng):

~~~bash
mvn -B -ntp \
  -Dmaven.repo.local="./target/m2-consumer-lab" \
  -s "$HOME/.m2/settings.xml" \
  dependency:tree
~~~

Đường dẫn local repo dùng trong lệnh là thư mục lab, có thể chứa dependencies tải về. Không upload nó như artifact nếu đã vô tình chứa cấu hình/credential. Khi dùng mirror hay proxy nội bộ, ghi lại đường tải thực tế thay vì mặc định tất cả request đi trực tiếp tới `maven.apkg.io`.

### 8.6. Version cố định hay version động?

| Cách khai dependency | Đánh đổi |
| --- | --- |
| `<version>1.2.0</version>` | Rõ ràng, dễ tái hiện build; **khuyến nghị cho release**. |
| `<version>1.3.0-SNAPSHOT</version>` | Có thể nhận bản development mới, cần policy cập nhật và kiểm soát nguồn. |
| Version range hoặc version động | Dễ làm build phụ thuộc thời điểm metadata/cache; không phù hợp khi cần release repeatable. |
| `dependencyManagement`/BOM | Đồng bộ versions giữa nhiều Maven modules; vẫn cần source và provenance đáng tin. |

Không dùng `LATEST`/`RELEASE` như một cách thay thế quản lý version có chủ đích; cần xác định phiên bản cụ thể được phép triển khai.

Nguồn: [Atlassian — Maven registry: installing](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/) và [Apache Maven — Introduction to Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html).

## 9. Quy trình Gradle tương đương (dành cho nhóm Java dùng Gradle)

Bitbucket Maven registry **không yêu cầu mọi dự án phải dùng Maven CLI**: Atlassian cũng hỗ trợ client **Gradle**. Dù build bằng Gradle, package vẫn có tọa độ Maven `groupId:artifactId:version`.

### 9.1. Gradle Groovy DSL — publish

Ví dụ library Gradle đã có source Java và package được tạo sẵn:

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'vn.example.checkout'
version = '1.2.0'

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'checkout-contracts'
        }
    }
    repositories {
        maven {
            name = 'BitbucketPackages'
            url = uri('https://maven.apkg.io/team-learning')
            credentials {
                username = System.getenv('BB_PACKAGES_USER') ?:
                           System.getenv('BITBUCKET_PACKAGES_USERNAME')
                password = System.getenv('BB_PACKAGES_TOKEN') ?:
                           System.getenv('BITBUCKET_PACKAGES_TOKEN')
            }
        }
    }
}
~~~

Với Groovy DSL, Gradle có thể lấy credential read/write từ env do shell hoặc Pipelines cấp. Không commit API token vào `build.gradle` hay `gradle.properties` nằm trong source repo.

~~~bash
./gradlew test
./gradlew publish
~~~

**Chỉ chạy `publish` khi được quyền và đã hoàn thành kiểm tra release**; nó upload artifacts giống mục đích `mvn deploy`. Nếu project không có Gradle Wrapper, dùng Gradle được tổ chức phê duyệt và ghi lại version toolchain.

### 9.2. Gradle Groovy DSL — consume

~~~groovy
repositories {
    mavenCentral()
    maven {
        name = 'BitbucketPackages'
        url = uri('https://maven.apkg.io/team-learning')
        credentials {
            username = System.getenv('BB_PACKAGES_USER') ?:
                       System.getenv('BITBUCKET_PACKAGES_USERNAME')
            password = System.getenv('BB_PACKAGES_TOKEN') ?:
                       System.getenv('BITBUCKET_PACKAGES_TOKEN')
        }
    }
}

dependencies {
    implementation 'vn.example.checkout:checkout-contracts:1.2.0'
}
~~~

Với Kotlin DSL, dùng `maven("https://maven.apkg.io/team-learning")` và `credentials { username = ...; password = ... }` với cú pháp Kotlin tương ứng. Maven và Gradle consumers dùng **cùng registry URL** nhưng lưu cấu hình dependency/credential theo công cụ riêng.

**Cẩn trọng với repo khác:** Cặp native `BITBUCKET_PACKAGES_*` chỉ có quyền trong phạm vi package liên kết với **repo đang chạy pipeline**. Khi Gradle ở một repo consumer khác cần tải một private/internal package, cấu hình actor/API token read-only phù hợp; đừng giả định native token đủ.

Nguồn: [Atlassian — Maven registry: Gradle Groovy/Kotlin publishing and installing](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/).

## 10. Tự động hóa publish bằng Bitbucket Pipelines

### 10.1. Phân biệt CI xác minh với pipeline phát hành

Nhóm nên tách:

| Giai đoạn | Trigger ví dụ | Lệnh | Có ghi lên registry? |
| --- | --- | --- | --- |
| **Pull request** | `pull-requests: '**'`. | `mvn verify`. | **Không.** |
| **Đẩy code lên nhánh phát triển** | `branches: develop` (nếu cần). | `mvn test/verify`, có thể build SNAPSHOT theo policy. | Không mặc định. |
| **Release được duyệt** | Git tag `v1.2.0` hoặc custom/manual release process. | Kiểm tra tag/version/commit, `mvn deploy`. | **Có**, với quyền publish. |
| **Consumer CI** | PR/branch/tag của repository dùng thư viện. | `mvn verify` với read-only auth. | **Chỉ tải**, không publish. |

**Tại sao không publish trên mọi PR?** PR thường được sửa nhiều lần, có thể đến từ source không tin cậy hoặc chứa mã chưa review. Nếu PR pipeline có quyền write registry, một contributor có thể phát hành version sai hoặc gây tràn dung lượng/quota. Dùng review, merge checks, branch restrictions và release actor riêng.

### 10.2. Tệp CI Maven settings chỉ tham chiếu env

Trong **repository publisher**, tạo `ci/settings-packages.xml` như phần 6.3. Kiểm tra file chỉ chứa:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>bitbucket-packages</id>
      <username>${env.BITBUCKET_PACKAGES_USERNAME}</username>
      <password>${env.BITBUCKET_PACKAGES_TOKEN}</password>
    </server>
  </servers>
</settings>
~~~

Không cần tạo thêm repository secured variables trùng tên chỉ để dùng xác thực **native** trong chính repo publisher. Các biến mặc định do Bitbucket cung cấp theo tài liệu Packages, chỉ đủ quyền trong phạm vi repository hiện hành; **không dùng chúng như credential workspace-wide**.

### 10.3. Mẫu `bitbucket-pipelines.yml`: verify PR, publish khi push tag

~~~yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  pull-requests:
    '**':
      - step:
          name: Verify Java pull request
          caches:
            - maven
          script:
            - mvn -B -ntp clean verify

  tags:
    'v*':
      - step:
          name: Publish approved Maven release
          caches:
            - maven
          script:
            - test -n "$BITBUCKET_TAG"
            - test -n "$BITBUCKET_PACKAGES_USERNAME"
            - test -n "$BITBUCKET_PACKAGES_TOKEN"
            - VERSION=$(mvn -q -DforceStdout help:evaluate -Dexpression=project.version)
            - test "v$VERSION" = "$BITBUCKET_TAG"
            - mvn -B -ntp -s ci/settings-packages.xml clean deploy
~~~

**Các điều kiện trước khi dùng thật:**

1. Registry và package `vn.example.checkout:checkout-contracts` đã được tạo trong workspace tương ứng.
2. Repository chạy pipeline **chính là repository được liên kết với package**.
3. `pom.xml` có `distributionManagement.repository.url` đúng workspace.
4. `ci/settings-packages.xml` đã commit **chỉ với tham chiếu env**, không có API token thật.
5. Tag `v1.2.0` phải trỏ đến commit chứa POM `<version>1.2.0</version>`; ví dụ dùng `help:evaluate` để so khớp.
6. Các nhà phát triển có quyền tạo Git tag/push cần chịu **chính sách release**, không chỉ “bất kỳ ai push `v*` thì có thể publish”.
7. JDK/image, Maven plugins và dependency versions đã được kiểm tra. Không tự nhận `maven:3.9-eclipse-temurin-21` là image pin bất biến; production nên pin/approve image theo chính sách.
8. Nếu có CI từ nguồn khác hoặc workflow `default`/`branches`, kiểm tra trigger overlap và tránh chạy hai lần `deploy`.

**Mức độ bảo vệ ví dụ:** Điều kiện `test "v$VERSION" = "$BITBUCKET_TAG"` kiểm tra **tính nhất quán tên**, **không chứng minh tag đang trỏ commit đã review từ `main`** và không ngăn người có quyền push tag độc hại. Repo thật cần approval, kiểm soát actor/tag creation, commit provenance và job phát hành được phê duyệt; có thể dùng **manual custom pipeline** với tham số/tag được kiểm chứng thay vì auto tag publish.

### 10.4. Vì sao dùng `clean deploy` trong release step?

Maven lifecycle thực hiện compile/test/package theo project, sau đó deploy artifact. Nếu test thất bại, bước publish **không được thực hiện thành công**. Cần thêm các bước security/license/compatibility checks nếu đó là yêu cầu release của nhóm; **một `mvn deploy` exit code 0 không thay thế kiểm tra bảo mật**.

**Cẩn trọng với tag pipelines:** Các biến `BITBUCKET_TAG` chỉ có trong ngữ cảnh tag phù hợp; không dùng `BITBUCKET_BRANCH` để suy nhánh nguồn của tag hoặc tự coi mọi tag là release được chấp thuận.

### 10.5. Truy vết version về Pipelines

Atlassian ghi rõ: **Nếu version được publish bằng Bitbucket Pipelines native package authentication**, màn hình package version có thể hiển thị **pipeline đã publish version**. Điều này hỗ trợ điều tra:

~~~text
Maven coordinate: vn.example.checkout:checkout-contracts:1.2.0
Registry: https://maven.apkg.io/team-learning
Source repo: checkout-contracts
Tag: v1.2.0
Commit SHA: <approved full SHA>
Pipeline run/build number: <actual run ID>
Package version detail: <Bitbucket Packages UI link>
Checksums/SBOM/provenance: <nếu tổ chức có>
~~~

**Không đánh đồng pipeline link với chứng chỉ artifact integrity.** Người vận hành vẫn cần kiểm tra commit/tag, build logs, test outputs, quyền publish, nguồn dependencies và, với ứng dụng rủi ro cao, ký/xác minh artifact theo chính sách.

Nguồn: [Atlassian — Working with Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/), [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/), [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/).

## 11. Consumer trong **repository khác**: điều chỉnh xác thực

### 11.1. Tại sao token native thường chưa đủ?

Giả sử:

~~~text
Publisher: team-learning/checkout-contracts
Consumer:  team-learning/checkout-api

Package:  vn.example.checkout:checkout-contracts:1.2.0
Visibility: Private
~~~

Pipeline của `checkout-api` có `BITBUCKET_PACKAGES_TOKEN`, nhưng token native đó **được giới hạn với packages liên kết `checkout-api`**, không phải packages của `checkout-contracts`. Vì vậy `mvn test` trong consumer có thể nhận 401/403/404 khi cố tải JAR, dù chính publisher publish bằng native token thành công.

**Không giải quyết bằng cách cấp Write/Admin trên publisher repo chỉ để tải package.** Thay vào đó:

1. Nếu cần **Private**, cấp quyền **Read trên publisher repository** cho một danh tính consumer được phê duyệt.
2. Nếu thư viện dùng chung rộng trong **workspace**, repository admin có thể cân nhắc **Internal**, cho thành viên workspace tải package mà không cần đọc source repo.
3. Cấp cho danh tính consumer một **Atlassian API token với `read:package:bitbucket`** theo đúng quyền/visibility.
4. Lưu email và token trong **secured variables** của consumer repo, ví dụ `BB_PACKAGE_READ_USER` và `BB_PACKAGE_READ_TOKEN`.
5. Tạo tệp settings với **env interpolation**, không chứa credential thật.

### 11.2. `settings.xml` cho consumer cross-repository

Ví dụ file `ci/settings-consumer.xml` trong repository `checkout-api`:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>bitbucket-packages</id>
            <username>${env.BB_PACKAGE_READ_USER}</username>
            <password>${env.BB_PACKAGE_READ_TOKEN}</password>
        </server>
    </servers>
</settings>
~~~

Bitbucket Pipelines YAML consumer:

~~~yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  pull-requests:
    '**':
      - step:
          name: Verify service with shared Maven dependency
          caches:
            - maven
          script:
            - test -n "$BB_PACKAGE_READ_USER"
            - test -n "$BB_PACKAGE_READ_TOKEN"
            - mvn -B -ntp -s ci/settings-consumer.xml clean verify
~~~

**Quan trọng:** API token trong secured variable vẫn có thể được dùng bởi **mã chạy trong step**. Nếu PR đến từ contributor không tin cậy, không cấp token đọc package private cho script chưa được review. Cần cô lập nguồn code, kiểm soát trigger, scope và cách chạy CI, không dựa hoàn toàn vào che log.

### 11.3. Đổi sang Internal có làm token native có quyền cross-repo?

**Không nên suy luận như vậy.** Internal cho **workspace members** quyền đọc package theo mô hình của Bitbucket, trong khi native Pipelines credential có **repository scope riêng**. Hai khái niệm khác nhau. Khi consumer khác repo tải thư viện Internal, vẫn cần **xác thực hợp lệ và actor có quyền đọc theo workspace**, ví dụ API token read-only của một danh tính phù hợp.

### 11.4. Consumer nằm ngoài workspace?

Private/Internal trong Bitbucket Packages không được xem là package public phân phối cho Internet. Nếu cần cho khách hàng/đối tác bên ngoài tổ chức, đánh giá yêu cầu share, licensing, governance và khả năng của registry; dùng **registry/phương án phân phối được tổ chức phê duyệt** thay vì tự đánh dấu Internal rồi hy vọng người ngoài workspace dùng được.

## 12. SNAPSHOT, release và quản trị version

### 12.1. Chu kỳ gợi ý cho Java library

~~~mermaid
flowchart TD
    FEAT["Feature branch"] --> PR["PR: mvn verify"]
    PR --> REVIEW["Review + merge checks"]
    REVIEW --> MAIN["Main: source được duyệt"]
    MAIN --> SNAP{"Publish SNAPSHOT theo policy?"}
    SNAP -- "Có" --> DEV["1.3.0-SNAPSHOT: cho môi trường development"]
    SNAP -- "Không" --> TAG["Chuẩn bị release"]
    DEV --> TAG
    TAG --> V["Pin pom version = 1.3.0"]
    V --> GT["Tag v1.3.0 trên commit được duyệt"]
    GT --> DEP["CI mvn deploy"]
    DEP --> REG["Bitbucket Maven package 1.3.0"]
    REG --> USE["Consumer pin 1.3.0"]
~~~

**Các bước phát hành thực tế** phụ thuộc version strategy và policy. Sơ đồ không hàm ý cứ merge vào main là publish bắt buộc, cũng không cho phép mọi feature branch viết vào registry.

### 12.2. Khi nào dùng `-SNAPSHOT`?

Một SNAPSHOT hữu ích để các services thử phiên bản development trước release. Nhưng:

- Có thể phát sinh nhiều timestamped artifacts/metadata theo cùng base version.
- Consumer phụ thuộc `1.3.0-SNAPSHOT` có thể nhận artifact khác ở lần build tiếp theo.
- Maven local cache và update policy ảnh hưởng bản mà consumer thấy.
- Nhiều SNAPSHOT versions tiêu tốn storage/network; cần retention có chủ sở hữu.
- Không lấy SNAPSHOT chưa review làm artifact production nếu release policy yêu cầu version cố định.

Để xem bản SNAPSHOT mới trong lab, `mvn -U` có thể yêu cầu cập nhật metadata; **không** coi nó là cách hợp lệ để đổi nội dung một release version cố định.

### 12.3. Quy ước release/semantic version

Ví dụ nhóm áp dụng:

| Thay đổi library | Ví dụ phiên bản | Lưu ý |
| --- | --- | --- |
| Sửa lỗi tương thích | `1.2.1` | Consumer vẫn cần regression tests. |
| Thêm API backward-compatible | `1.3.0` | Tài liệu API và migration notes. |
| Đổi API không tương thích | `2.0.0` | Cần release notes và migration plan. |
| Build development | `1.4.0-SNAPSHOT` | Không dùng như stable release. |

**Semantic Versioning là quy ước nhóm chọn**, không phải luật Bitbucket tự kiểm tra. Một bản `1.2.1` vẫn có thể breaking nếu nhóm không kiểm thử tương thích; reviewer phải hiểu API/ABI và hợp đồng dữ liệu.

### 12.4. Có thể xóa version nhưng không nên lạm dụng

Theo tài liệu Atlassian:

- Người có **Write/Admin** trên repository liên kết có thể xóa **version** hoặc **base version** khi được cho phép.
- Người có **Admin** có thể xóa **toàn bộ Maven package**.
- Xóa là **hành động không hoàn nguyên trực tiếp bằng nút Undo**, version bị xóa không còn tải được; phụ thuộc của consumer có thể gãy.

Khi package đã được nhiều services dùng, chỉ xóa sau khi đánh giá dependencies, retention/legal hold, vulnerability response, rollback, storage và thông báo cho consumer owners. **Không xóa release cũ đơn giản chỉ để tái sử dụng cùng version cho mã khác**.

### 12.5. Nhiều Maven modules trong một repository

Một Java monorepo có thể gồm:

~~~text
checkout-parent/         pom packaging
├── checkout-contracts/  jar packaging
├── checkout-client/     jar packaging
└── checkout-bom/        pom packaging
~~~

Mỗi module có **`groupId` + `artifactId` riêng**, cần kiểm tra package tương ứng đã được tạo trong Bitbucket trước khi publish các module đó. Maven `mvn deploy` ở root có thể deploy nhiều module (gồm `pom` aggregator/BOM), không chỉ một JAR. Nếu repo chưa có quyền/tên package cho tất cả modules, deploy có thể thất bại giữa chừng và gây **partial publication**.

**Khuyến nghị:** Lập danh sách packages/versions trước khi chạy reactor deploy; có test, quyết định release order và quy trình xử lý trường hợp một phần modules đã được publish. Không coi quá trình nhiều artifact là một transaction atomic.

Nguồn: [Apache Maven — Versioning](https://maven.apache.org/pom.html) và [Atlassian — Maven package versions](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/).

## 13. Bảo mật chuỗi cung ứng và khả năng truy vết phát hành

### 13.1. “Version đã publish” không đồng nghĩa “artifact an toàn”

Một Maven artifact có thể vượt qua `mvn deploy` nhưng vẫn gặp rủi ro:

- Build từ commit chưa được review hoặc Git tag không đáng tin.
- Sử dụng dependency có CVE/license restriction không được chấp thuận.
- Pull dependency từ Maven mirror/repository không được kiểm soát.
- Script/plugin Maven không tin cậy chạy với token publish.
- Đưa secret hoặc dữ liệu khách hàng vào artifact JAR/POM/sources.
- Ghi đè hoặc xóa version mà consumers đang sử dụng.
- Publish artifact khác với artifact đã được kiểm thử bởi PR/release CI.
- Registry access Internal được chọn quá rộng so với chính sách chia sẻ mã.

Một release pipeline nên kiểm chứng **nguồn code, actor, package coordinates/version, toolchain, dependencies, test results, quyền registry và nội dung artifact** trước khi xuất bản. Với yêu cầu cao hơn, tổ chức có thể áp dụng SBOM, checksum/signature, build provenance và công cụ kiểm tra policy.

### 13.2. Bốn mối liên kết cần lưu

| Thông tin | Vì sao quan trọng? |
| --- | --- |
| **Git commit SHA/tag** | Biết đúng source nào tạo artifact, không chỉ tên branch biến động. |
| **Pipelines run/build ID** | Biết job/toolchain/log/test nào đã thực thi. |
| **Maven coordinates + registry version** | Biết JAR/POM nào được consumer tải. |
| **Checksum/signature/SBOM (nếu có)** | Hỗ trợ xác minh integrity, thành phần và nguồn gốc artifact. |

Atlassian hỗ trợ liên kết **package version với pipeline publish** khi sử dụng native Pipelines authentication. Tuy nhiên pipeline link không thay thế **hash hoặc signature verification**. Một người có quyền Write/Admin vẫn có khả năng làm thay đổi trạng thái package/version theo chức năng của registry; governance và audit phải được thực hiện bên cạnh UI.

### 13.3. Maven dependency confusion và repository precedence

Nếu cùng tọa độ tồn tại ở nhiều registries, cấu hình `repositories`/mirrors có thể khiến Maven lấy artifact từ **nơi không mong đợi**. Để giảm rủi ro:

1. Dùng namespace `groupId` do tổ chức sở hữu, nhất quán.
2. Kiểm tra Maven `settings.xml`, `mirrors`, repository URLs và proxy.
3. Tránh công bố cùng `groupId:artifactId:version` với **hai nội dung khác nhau** ở các registries.
4. Hạn chế quyền publish ở registry nội bộ; review thay đổi POM/Gradle repository configuration.
5. Dùng dependency/version pinning và kiểm tra checksum/signature theo policy.
6. Trong lab, dùng local Maven repo sạch và ghi response từ registry chính xác.

Không khẳng định **Maven luôn ưu tiên Bitbucket Packages chỉ vì URL xuất hiện trước**: Maven có cơ chế mirror, repository resolution, dependency management và cache; cần kiểm tra cấu hình hiệu lực tại môi trường đang chạy.

### 13.4. Secrets trong pipeline publish

| Đường rò rỉ | Biện pháp |
| --- | --- |
| `BITBUCKET_PACKAGES_TOKEN` bị in qua `env`/`set -x` | Không in environment; giữ logs tối thiểu. |
| API token cá nhân được commit trong POM/Gradle | Dùng Maven env interpolation/secured variables, thu hồi token bị lộ. |
| File `settings.xml` có token thật vào artifact/cache | Commit template **không có giá trị**; không upload file đã chứa secret. |
| PR chưa tin cậy được cấp quyền publish | Tách verify PR khỏi publish release/tag được duyệt. |
| Build plugin hoặc dependency độc hại | Review versions/source, hạn chế permissions và egress. |
| Self-hosted runner chứa secret production | Cô lập runner, hạn chế host/network, xóa state nhạy cảm. |
| Cross-repo consumer dùng writer token | Thay bằng API token **read-only** của đúng actor. |
| Release version cũ bị overwrite/xóa nhầm | Version governance, audit và quyền Write/Admin hạn chế. |

**Phân biệt OIDC:** `BITBUCKET_STEP_OIDC_TOKEN` là định danh để trao đổi lấy credential từ **resource servers** hỗ trợ OIDC; nó **không thay trực tiếp** cặp `BITBUCKET_PACKAGES_USERNAME` / `BITBUCKET_PACKAGES_TOKEN` dành cho registry Maven. Không tự gắn JWT vào `settings.xml` rồi mong Bitbucket Maven registry chấp nhận.

## 14. Vận hành package registry và quyền phát hành

### 14.1. Ai nên được publish?

Một mô hình nhóm có thể là:

| Vai trò | Trách nhiệm | Quyền khuyến nghị |
| --- | --- | --- |
| **Library developers** | Tạo branch/PR, cập nhật API/test/POM. | Git write theo workflow; không mặc định được publish release. |
| **Reviewers** | Đánh giá compatibility, tests, dependency risks và version bump. | PR review/approval theo branch policy. |
| **Release maintainer** | Quyết định tag/version và phê duyệt publish. | Quyền cần thiết để kích hoạt quy trình release. |
| **CI publisher** | Chạy `mvn deploy` từ commit được duyệt. | Quyền Write ở repository liên kết; token native nếu trong cùng repo. |
| **Consumer CI** | Tải dependency để build service khác. | Chỉ Read, không cần publish/delete. |
| **Repository admin** | Tạo package/điều chỉnh visibility/quản trị lifecycle. | Admin có kiểm soát; không dùng cho build thông thường. |

**Không coi việc có quyền Git push là sự cho phép tự động phát hành artifact production**. Cần review quy tắc tag, trigger, actor và audit; những chức năng như branch restrictions/merge checks có hiệu lực tùy gói và cấu hình thật.

### 14.2. Release checklist với Maven version và Git tag

Ví dụ chuẩn bị `1.2.0`:

~~~text
1. Feature PR tests + code review: PASS
2. pom.xml version: 1.2.0
3. Package pre-created: vn.example.checkout:checkout-contracts
4. Registry target: team-learning
5. Git commit: <approved full SHA>
6. Git tag: v1.2.0 -> exactly approved commit
7. CI release run: <actual pipeline ID>
8. mvn clean deploy: PASS
9. Packages UI version: 1.2.0
10. Consumer download/compile: PASS
11. Release notes & ownership: recorded
~~~

Nếu version trong POM là `1.2.0-SNAPSHOT` nhưng tag là `v1.2.0`, **dừng publish** thay vì sửa tag hoặc đổi version ngay trong CI mà không review. Nếu tag trỏ commit khác main release commit, cần xác minh nguồn trước khi cho registry nhận bản mới.

### 14.3. Dọn SNAPSHOT và xóa nhầm

Trong Packages UI, người được quyền có thể xóa **version**, **base version** hoặc **cả package** theo mức quyền tương ứng. Cần lưu:

- Bản nào đang được consumers dùng, có deployment nào phụ thuộc?
- Có retention policy hoặc rollback cần giữ release cũ không?
- Xóa version có làm hỏng khả năng tái hiện build cũ không?
- Có quá nhiều SNAPSHOT versions tiêu thụ storage quota không?
- Có tiêu chí khác nhau cho release, development và package bị đánh dấu vulnerable không?
- Có sự kiện xóa/đổi visibility cần audit và thông báo nội bộ không?

**Không xóa package ngoài phạm vi bài lab.** Trong bài thực hành, có thể chỉ **mô tả** nút và quyền xóa; không cần nhấn Delete để chứng minh nắm được chức năng.

### 14.4. Xóa repository/workspace ảnh hưởng package

Atlassian cảnh báo khi xóa repository, các packages **liên kết với repository trở nên không truy cập được**; việc lưu tạm thời và tính phí có thể tiếp tục theo chính sách nền tảng. Xóa workspace cũng khiến packages của workspace không còn truy cập được. Vì vậy trước khi di chuyển/xóa repository cần **kiểm kê consumers và version history**, chứ không chỉ backup Git repository.

**Package registry không phải Git commit history.** Backup source Git không mặc nhiên backup được artifacts/metadata/consumer dependency availability.

## 15. Bảng chẩn đoán lỗi publisher và consumer

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra/khắc phục |
| --- | --- | --- |
| Không thấy **Packages** trong UI | Workspace/plan chưa có hoặc chưa kích hoạt Packages; không đủ quyền xem. | Kiểm tra Standard/Premium, khả dụng theo workspace và tài liệu gói. |
| Không tạo được Maven package | Thiếu quyền Admin, package name/coordinates không hợp lệ, repository liên kết không đúng. | Xem quyền Admin và nhập chính xác group/artifact. |
| `mvn deploy` báo 401 | Token sai/hết hạn, loại credential sai, `server.id` không khớp, env thiếu. | So settings ID, auth và tài khoản; không in token. |
| `mvn deploy` báo 403 | Actor/token thiếu `write:package:bitbucket` hoặc repo Write permission. | Xác minh cả API token scope **và** repository quyền ghi. |
| 404 khi publish | Package chưa **tạo trước**, URL workspace sai, group/artifact mismatch, resource không tồn tại hoặc quyền che giấu. | Mở Packages UI kiểm tra package và repository liên kết. |
| POM chứa `distributionManagement` nhưng publish fail | Server credentials chưa cấu hình; URL/ID sai. | Phân biệt cấu hình publish với settings auth. |
| Chạy `mvn install` xong nhưng Packages trống | `install` chỉ ghi local repository. | Khi được phép, dùng `mvn deploy` và xác minh UI. |
| `mvn deploy` chạy khi PR Open | Cấu hình trigger quá rộng (`default` hoặc `pull-requests`) hoặc script sai. | Tách CI verification và release trigger, hạn chế publish actor. |
| Tag `v1.2.0` nhưng upload `1.2.0-SNAPSHOT` | POM version chưa chốt hoặc script không đối chiếu. | Bắt buộc kiểm tra Maven version khớp Git tag trước deploy. |
| Registry báo version đã tồn tại/không chấp nhận | Release version xung đột hoặc chính sách registry; có concurrent publishers. | Dừng rerun, điều tra version và job; không ghi đè bản release tùy tiện. |
| Consumer báo `Could not find artifact` | Package/version chưa publish, sai coordinates, registry URL, Maven metadata/cache. | Kiểm tra Packages UI, POM version, settings, cache và quyền. |
| Consumer 401 dù publisher thành công | Consumer thiếu token read-only hoặc ID trong consumer settings sai. | Tạo auth của consumer với `read:package:bitbucket`. |
| Consumer khác repo dùng native token không tải được | `BITBUCKET_PACKAGES_TOKEN` chỉ có scope trong repo consumer. | Dùng API token có quyền Read theo package visibility/owner. |
| Internal package vẫn 403 với người ngoài workspace | Internal chỉ cho **workspace members**. | Xác minh membership/credential, không coi Internal là Public. |
| Consumer local thành công nhưng CI fail | Máy local có `~/.m2/settings.xml`/cache, CI không có credential hoặc repo access. | So môi trường và dùng settings template trong CI. |
| CI xanh nhưng registry chưa có version | Pipeline chỉ chạy `verify`/`package` hoặc `install`, publish job chưa chạy. | Kiểm tra logs release job, tag/trigger và `mvn deploy` thật. |
| Consumer vẫn dùng code cũ sau publish SNAPSHOT | Maven local cache hoặc update policy. | Xem resolved artifact, thử `-U` trong lab; không ghi đè release. |
| Cache khiến kiểm tra publish sai | Artifact local từ `mvn install` hoặc job trước. | Kiểm tra bằng local repo/runner sạch và path registry thật. |
| `maven.apkg.io` không truy cập | DNS, TLS/proxy/firewall hoặc workspace slug sai. | Kiểm tra URL HTTPS đúng và network, không tắt TLS verification. |
| Maven project đa module chỉ publish vài module | Package chưa precreate đủ, quyền từng artifact/ID khác, một module fail. | Kiểm tra reactor log, tạo packages hợp lệ và xử lý partial publish. |
| Gradle `publish` fail nhưng Maven `deploy` chạy được | Gradle repository/auth/publication name/credentials khác POM Maven. | Kiểm tra Gradle DSL, `maven-publish` và env variables. |
| Có pipeline link nhưng không biết source SHA | Không lưu tag/commit/provenance trong biên bản. | Đối chiếu pipeline run metadata và Git SHA thực tế. |
| Không tải lại được release cũ | Version/package/repository/workspace bị xóa, hoặc quyền/visibility thay đổi. | Điều tra lifecycle và phục hồi theo chính sách artifact backup. |
| HTTP 429/quota hoặc storage bị giới hạn | Rate limits, package bandwidth/storage theo plan, nhiều snapshots. | Đo usage, backoff/retry theo response, cleanup có kiểm soát. |
| Token vô tình xuất hiện trong log | Verbose/debug, echo env, Maven settings bị lộ, script/pipe không tin cậy. | Chặn job, thu hồi token, đánh giá artifact/log copies và root cause. |

**Đọc HTTP codes trong ngữ cảnh:** 401 thường là xác thực; 403 thường là quyền; 404 có thể vì resource không có **hoặc access bị che**. Không suy “không có package” chỉ từ 404 khi chưa đối chiếu quyền/tọa độ/URL. Với lỗi bất thường, dùng log metadata, không dán access token vào ticket.

## 16. Bài thực hành: publish một thư viện và consume từ service

### 16.1. Chuẩn bị và ranh giới an toàn

Môi trường giả định:

~~~text
Workspace (Standard/Premium, Packages enabled): team-learning
Publisher repo: checkout-contracts
Consumer repo: checkout-api
Maven package type: Maven
Group ID: vn.example.checkout
Artifact ID: checkout-contracts
Version: 1.2.0-SNAPSHOT (lab) / 1.2.0 (release giả lập)
Registry: https://maven.apkg.io/team-learning
~~~

**Không** chạy trên repo/package production. Nếu không có Standard/Premium workspace, quyền tạo package hay token phù hợp, hoàn thành bài bằng cách dựng POM/YAML mẫu và phân tích expected outcome; ghi **`NOT RUN`** cho bước không có quyền thay vì bịa rằng đã publish.

Người hướng dẫn nên cung cấp một repository lab có packages được phép thử; không yêu cầu người học dùng quyền Admin trên workspace của công ty hoặc secret cá nhân.

### Phần A — Tạo package đúng tọa độ

1. Kiểm tra workspace có mục Packages và người tạo có **repository Admin**.
2. Chọn **Create → Package → Maven**.
3. Điền groupId `vn.example.checkout`, artifactId `checkout-contracts`.
4. Liên kết đúng publisher repo `checkout-contracts`.
5. Chọn **Private** và giải thích consumer cần quyền Read.
6. Mở package details, chụp/ghi **metadata không bí mật** (tọa độ, repo, access).
7. Nếu muốn dùng Internal để mô phỏng chia sẻ workspace, chỉ đổi visibility khi owner cho phép, và ghi tác động quyền đọc.

### Phần B — Tạo thư viện Java

1. Tạo cấu trúc thư mục như phần 5.1 và file `OrderState.java`.
2. Tạo `pom.xml` trong repo publisher từ phần 5.2, sửa đúng workspace slug.
3. Kiểm tra Java/Maven runtime.
4. Chạy `mvn -B -ntp clean verify`; xác nhận `target/checkout-contracts-1.2.0-SNAPSHOT.jar`.
5. Commit source và POM, mở PR vào `main` và yêu cầu review như workflow nhóm.
6. **Không cần publish từ PR**: đây là bước chuẩn bị package.

### Phần C — Cấu hình credential cho publish

Nếu publisher repo sử dụng Bitbucket Pipelines:

1. Commit `ci/settings-packages.xml` với **env references** như phần 6.3.
2. Tạo `bitbucket-pipelines.yml` có bước verify PR (hoặc dùng mẫu ở phần 10 và chỉ chạy giai đoạn được phép).
3. Xác nhận biến native `BITBUCKET_PACKAGES_USERNAME`/`BITBUCKET_PACKAGES_TOKEN` được sử dụng trong step, **không in giá trị**.
4. Với lab snapshot/manual publish, người có quyền dùng quy trình phát hành được nhóm phê duyệt để chạy `mvn -s ci/settings-packages.xml deploy` trên commit đã review.
5. Nếu không có quyền thực sự publish, ghi `NOT RUN — publisher permission unavailable`.

Nếu publish từ **máy local** được phép:

1. Tạo API token có `read:package:bitbucket` và `write:package:bitbucket` theo docs.
2. Đặt username/email và token trong env/secret manager.
3. Cấu hình `~/.m2/settings.xml` với references, không giá trị thật.
4. Chạy `mvn -B -ntp -s "$HOME/.m2/settings.xml" clean deploy` chỉ đối với **package lab** và đúng version.

### Phần D — Xác minh package đã lên registry

1. Mở Packages trong repo publisher.
2. Tìm package `vn.example.checkout:checkout-contracts`.
3. Mở base version `1.2.0-SNAPSHOT` hoặc release version đã được phép publish.
4. Ghi các version timestamps nếu là SNAPSHOT và link pipeline publish (nếu native).
5. Đối chiếu Git commit/build ID/source với metadata của version.
6. Không kết luận thành công chỉ từ local file trong `target/`.

### Phần E — Consume từ repository Java khác

1. Tạo consumer repo/project `checkout-api` với `pom.xml` theo phần 8.
2. Chọn **đúng version đã được publish**; nếu lab chỉ publish `1.2.0-SNAPSHOT` thì sửa dependency tương ứng.
3. Cấp actor consumer quyền **Read** hoặc quyền đọc thông qua Internal workspace theo policy.
4. Dùng **API token read-only** trong local settings hoặc secured variables của consumer CI.
5. Tạo `CheckoutDemo.java` import `vn.example.checkout.OrderState`.
6. Trong môi trường Maven local cache sạch, chạy `mvn -s ... dependency:tree` và `mvn test`.
7. Ghi artifact coordinate đã resolve, registry URL, build result và nguồn token (chỉ tên loại credential, **không ghi giá trị**).

### Phần F — Kiểm chứng một lỗi thường gặp (chỉ trên giấy nếu không có quyền)

| Thay đổi giả định | Kỳ vọng | Giải thích |
| --- | --- | --- |
| Consumer dùng `<version>1.2.0</version>` nhưng chỉ có SNAPSHOT | Không tìm thấy release. | Release và SNAPSHOT là coordinates khác nhau. |
| Consumer `<repository><id>wrong-id</id>` | Maven không dùng credential của `bitbucket-packages`. | Settings server ID phải khớp repository ID. |
| Publisher đổi `groupId` nhưng Bitbucket package không đổi | Upload có thể fail/không đúng package. | Cần tạo package mới tương ứng coordinates. |
| Repo B dùng native token để đọc private package linked repo A | Không tự được cấp quyền cross-repository. | Native Pipelines token chỉ thuộc repo B. |
| Chạy `mvn install` trên publisher | Có JAR local, registry chưa được cập nhật. | Chỉ `deploy` mới publish remote. |
| PR chạy `mvn deploy` với writer credential | Có rủi ro release mã chưa review. | Tách publish và verify, bảo vệ triggers. |
| Rerun tag `v1.2.0` cho code khác | Release collision/integrity risk. | Không tái sử dụng release version; tăng version. |

Không cần cố tình tạo credential sai hoặc gửi hàng loạt request vào registry thật để đạt tiêu chí lab. Nếu đã chạy một case âm tính hợp lệ, ghi observed HTTP/error; nếu chưa chạy, ghi **EXPECTED ONLY**.

### Phần G — Dọn môi trường và ghi biên bản

1. Không xóa version/package nếu các bài lab khác còn dùng.
2. Thu hồi API token lab nếu không còn nhu cầu, hoặc bảo đảm expiry/owner đúng.
3. Loại file tạm chứa secret khỏi thư mục source/build artifacts nếu có.
4. Kiểm tra không commit file `settings.xml` chứa password thật.
5. Lập báo cáo so source, package, registry và consumer.

### 16.2. Mẫu báo cáo

~~~text
Workspace / plan / Packages enabled: ...
Publisher repository: ...
Consumer repository: ...
Maven coordinates: groupId:artifactId:version
Publisher source commit SHA: ...
PR review/merge checks: PASS / FAIL / NOT RUN
POM distributionManagement URL and server ID: ...
Package created with correct coordinates: PASS / FAIL / NOT RUN
Package visibility: Private / Internal
Publish actor role: Write / Admin / NOT RUN
Credential mechanism: native Pipelines / API token
Publish pipeline run/build ID: ...
mvn verify: PASS / FAIL / NOT RUN
mvn deploy: PASS / FAIL / NOT RUN
Bitbucket Packages version shown: YES / NO / NOT RUN
Consumer registry/dependency coordinates: ...
Consumer authorization: Read / Internal membership / NOT RUN
Consumer dependency:tree: PASS / FAIL / NOT RUN
Consumer Java compile/test: PASS / FAIL / NOT RUN
Dependency cache fresh verification: YES / NO / NOT RUN
Version/tag/commit consistency: ...
Security/token visibility check: PASS / FAIL / NOT RUN
Incidents or blockers: ...
Owner and action next: ...
~~~

### 16.3. Tiêu chí hoàn thành

| Tiêu chí | Đạt khi |
| --- | --- |
| **Package identity** | Tạo đúng Maven package với group/artifact và repository liên kết. |
| **Build lifecycle** | Phân biệt `verify`, `install` và `deploy`, không publish từ PR. |
| **Auth** | Biết API token scopes và native Pipelines token scope; server IDs khớp. |
| **Publish** | Có evidence registry version, không chỉ local JAR. |
| **Consume** | Consumer khác repo tải đúng coordinate/version bằng quyền read-only. |
| **Versioning** | Hiểu release, SNAPSHOT, Git tag, cache và không đổi nội dung một release version. |
| **Governance** | Reviewer/merge checks và release policy kiểm soát người publish. |
| **Security** | Không in token, không commit credentials, không dùng writer cho consumer. |
| **Traceability** | Ghi source SHA, Pipeline ID và Packages version; trạng thái NOT RUN trung thực. |

## 17. Checklist xuất bản thực tế

- [ ] Workspace có hỗ trợ **Bitbucket Packages Maven** và quotas phù hợp.
- [ ] Maven package **đã được tạo trước** với đúng `groupId`, `artifactId` và repo liên kết.
- [ ] Visibility **Private/Internal** đã được người sở hữu duyệt.
- [ ] `pom.xml` định nghĩa version, packaging và `distributionManagement` đúng workspace registry URL.
- [ ] `settings.xml` dùng đúng `server.id=bitbucket-packages`; không chứa token thật trong Git.
- [ ] Người publish có **Write/Admin** phù hợp; consumer chỉ có Read/membership đúng policy.
- [ ] API token có scopes chính xác hoặc native Pipelines token trong đúng repository.
- [ ] PR đã qua code review, lint/tests và merge checks theo policy.
- [ ] Git tag và Maven version khớp; source SHA là commit được phê duyệt.
- [ ] Pipeline release chỉ chạy ở sự kiện/actor được phép, không tự publish mọi PR.
- [ ] Maven `verify` đã chạy; security/compatibility checks bắt buộc đã đạt.
- [ ] Không trùng `groupId:artifactId:version` với release đã publish có nội dung khác.
- [ ] Không đưa token, settings có secret, khách hàng/PII vào artifact hoặc log.
- [ ] Version đã hiện trong Bitbucket Packages, có build/pipeline link nếu dùng native auth.
- [ ] Consumer từ môi trường cache sạch tải đúng version và chạy Java tests.
- [ ] Có release notes, owner, artifact provenance/sha/checksum nếu policy yêu cầu.
- [ ] Không sử dụng snapshot thay stable release ngoài chủ đích.
- [ ] Có runbook khi publish fail, partial multi-module deploy hoặc cần rollback.
- [ ] Đã kiểm tra quota/storage/network/retention và không xóa version đang được dùng.

## 18. Ghi nhớ

- **Bitbucket Cloud Packages** cung cấp Maven registry `https://maven.apkg.io/<workspace-slug>` cho workspace đủ điều kiện; đây là **registry package**, khác Git repository hay artifact lưu tạm của Pipeline.
- Muốn publish Maven package, **tạo package trong Bitbucket trước** với đúng `groupId`/`artifactId` và liên kết repository.
- Package mặc định **Private**, còn **Internal** cho thành viên workspace quyền đọc nhưng không tự mở quyền publish hoặc cấp quyền đọc source repository.
- Maven **`distributionManagement` + `mvn deploy`** là hướng publish; **`repositories` + `dependencies`** là hướng consume. `mvn install` chỉ cài vào máy local.
- Maven `settings.xml` cần `server.id` khớp ID repository; Atlassian API token cần `read:package:bitbucket` và `write:package:bitbucket` nếu publish, cùng quyền repository thực tế.
- Trong **Pipelines publisher repo**, ưu tiên `BITBUCKET_PACKAGES_USERNAME`/`BITBUCKET_PACKAGES_TOKEN`; **native credentials chỉ có phạm vi repository hiện tại**.
- Consumer **khác repository** cần quyền đọc hợp lệ và thường dùng **API token read-only**, kể cả khi thư viện có visibility Internal.
- Pipeline **PR chỉ `verify`**, publish chỉ trên commit/tag đã được chấp thuận; phải khớp Git tag và Maven version.
- **Release** nên được coi là bất biến về nội dung. **SNAPSHOT** phục vụ phát triển và chịu ảnh hưởng của Maven metadata/cache.
- Kết quả cuối phải được kiểm chứng ở **Bitbucket Packages version và consumer Java build**, có source SHA/pipeline ID và không làm lộ credential.

## Tài liệu tham khảo chính thức

- [Atlassian — Working with the Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/)
- [Atlassian — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/)
- [Atlassian — Bitbucket Packages supports Maven and npm (April 2026)](https://www.atlassian.com/blog/bitbucket/bitbucket-packages-now-supports-maven-and-npm)
- [Atlassian — Variables and secrets in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Atlassian — Get started with Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Settings Reference and environment interpolation](https://maven.apache.org/settings.html)
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Deploy Plugin](https://maven.apache.org/plugins/maven-deploy-plugin/)
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)
