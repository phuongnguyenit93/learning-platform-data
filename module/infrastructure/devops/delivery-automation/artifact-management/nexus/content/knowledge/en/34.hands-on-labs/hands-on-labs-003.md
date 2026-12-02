# Xuất bản thư viện bằng Maven rồi sử dụng từ dự án độc lập

Bài thực hành thuộc chương **Thực hành** của module `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`. Module hướng dẫn vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành, bao gồm hosted, proxy và group repository, các định dạng Maven, npm, Docker, chính sách lưu giữ, quyền truy cập, tích hợp CI/CD, sao lưu và xử lý sự cố.

Trong bài này, bạn tạo một thư viện Java nhỏ, xuất bản JAR và POM lên Maven hosted repository trên Nexus, sau đó tạo một dự án Maven độc lập để tải và sử dụng thư viện qua group repository. Bài thực hành giúp bạn hiểu đường đi của artifact từ máy build đến kho lưu trữ dùng chung và cách Maven chọn repository khi publish hoặc resolve dependency.

## Mục tiêu và sơ đồ luồng

Sau khi hoàn thành, bạn có thể:

- Phân biệt repository dùng để deploy artifact với repository dùng để tải dependency.
- Cấu hình Maven `distributionManagement` và thông tin xác thực trong `settings.xml`.
- Build, deploy và xác minh một phiên bản thư viện trên Nexus.
- Cấu hình một dự án độc lập để tải dependency từ group repository và biên dịch mã sử dụng thư viện.
- Nhận biết các lỗi thường gặp như sai repository ID, sai URL, thiếu quyền và không khớp release/snapshot policy.

```mermaid
flowchart LR
    A[Library project] -->|mvn deploy| B[Nexus hosted: maven-releases]
    B --> D[Nexus group: maven-public]
    C[Nexus proxy: maven-central] --> D
    D -->|dependency resolution| E[Independent consumer project]
```

Maven deploy phải ghi vào repository hosted được cấu hình cho mục đích phát hành. Dự án tiêu thụ thư viện nên đọc qua group repository, nơi Nexus hợp nhất các hosted repository nội bộ với proxy tới Maven Central. Không deploy vào group hoặc proxy repository.

## Chuẩn bị môi trường

Bạn cần có:

- Một instance Sonatype Nexus Repository có thể truy cập qua HTTP hoặc HTTPS.
- JDK 17 và Apache Maven 3.8 trở lên. Kiểm tra bằng `java -version` và `mvn -version`.
- Quyền quản trị Nexus để tạo repository trong bước chuẩn bị, hoặc nhờ quản trị viên tạo sẵn các repository theo cấu hình dưới đây.
- Một tài khoản riêng dành cho việc publish, có quyền deploy vào hosted repository mục tiêu. Tài khoản dùng để đọc dependency chỉ cần quyền đọc group repository.

Các URL và tên repository trong bài là ví dụ. Thay `nexus.example.com` bằng hostname và context path thực tế của môi trường. Không đưa mật khẩu, token hoặc thông tin xác thực thật vào file POM, mã nguồn hay Git.

## Phần A — Chuẩn bị repository trên Nexus

Trong giao diện Nexus Repository, mở khu vực quản trị repository và tạo các repository Maven sau. Tên menu có thể thay đổi nhẹ theo phiên bản Nexus.

| Repository | Recipe | Version policy | Mục đích |
|---|---|---|---|
| `maven-releases` | Maven2 (hosted) | Release | Nhận các phiên bản phát hành ổn định |
| `maven-snapshots` | Maven2 (hosted) | Snapshot | Nhận các phiên bản đang phát triển |
| `maven-central` | Maven2 (proxy) | Release | Proxy Maven Central |
| `maven-public` | Maven2 (group) | — | Cung cấp một URL đọc chung cho consumer |

Với `maven-central`, đặt Remote storage URL là `https://repo.maven.apache.org/maven2/`. Với `maven-public`, thêm `maven-releases`, `maven-snapshots` và `maven-central` vào danh sách member. Nếu tổ chức không cho consumer đọc snapshot, có thể bỏ `maven-snapshots` khỏi group công khai.

Đối với `maven-releases`, chọn deployment policy ngăn ghi đè phiên bản đã phát hành, thường có nhãn **Disable redeploy**. Điều này giữ cho một tọa độ release luôn đại diện cùng một nội dung. Với `maven-snapshots`, chọn chính sách phù hợp với quy trình phát triển của nhóm; snapshot được Maven deploy dưới dạng phiên bản có timestamp và metadata tương ứng.

Ghi lại các URL repository, ví dụ:

```text
Publish releases:
https://nexus.example.com/repository/maven-releases/

Publish snapshots:
https://nexus.example.com/repository/maven-snapshots/

Consume dependencies:
https://nexus.example.com/repository/maven-public/
```

### Phân quyền

Tạo hoặc chọn một tài khoản dịch vụ dành cho Maven deploy. Cấp quyền đọc và deploy cần thiết trên `maven-releases` và `maven-snapshots` theo phạm vi sử dụng. Với tài khoản consumer, chỉ cấp quyền đọc repository group. Tránh dùng tài khoản `admin` trong máy phát triển hoặc pipeline CI/CD.

Nếu repository yêu cầu xác thực khi tải artifact, tài khoản consumer cũng cần thông tin đăng nhập riêng. Quyền deploy và quyền đọc nên được quản lý tách biệt để giới hạn ảnh hưởng khi một credential bị lộ.

## Phần B — Tạo thư viện Maven

Tạo thư mục `shared-greetings` với cấu trúc:

```text
shared-greetings/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/
                └── acme/
                    └── platform/
                        └── Greeting.java
```

### 1. Viết mã thư viện

Tạo `src/main/java/com/acme/platform/Greeting.java`:

```java
package com.acme.platform;

public final class Greeting {
    private Greeting() {
    }

    public static String message(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return "Xin chào, " + name + "!";
    }
}
```

### 2. Khai báo tọa độ và đích deploy

Tạo `pom.xml` ở thư mục gốc:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.platform</groupId>
    <artifactId>shared-greetings</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Shared Greetings</name>
    <description>Example library published to Nexus Repository</description>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <distributionManagement>
        <repository>
            <id>nexus-releases</id>
            <name>Nexus Releases</name>
            <url>https://nexus.example.com/repository/maven-releases/</url>
        </repository>
        <snapshotRepository>
            <id>nexus-snapshots</id>
            <name>Nexus Snapshots</name>
            <url>https://nexus.example.com/repository/maven-snapshots/</url>
        </snapshotRepository>
    </distributionManagement>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-deploy-plugin</artifactId>
                <version>3.1.4</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Thay hostname trong cả hai URL bằng địa chỉ Nexus thực tế. `groupId`, `artifactId` và `version` tạo thành tọa độ Maven của thư viện:

```text
com.acme.platform:shared-greetings:1.0.0
```

Trong `distributionManagement`, `repository` là đích dành cho release; `snapshotRepository` là đích dành cho snapshot. Maven chọn đích dựa trên hậu tố `-SNAPSHOT` của version. Các giá trị `<id>` là khóa liên kết với credential trong Maven `settings.xml`.

## Phần C — Cấu hình credential cho Maven deploy

Maven đọc cấu hình người dùng từ `settings.xml`, thường nằm tại:

- Linux/macOS: `~/.m2/settings.xml`
- Windows: `%USERPROFILE%\.m2\settings.xml`

Tạo hoặc hợp nhất nội dung sau vào file đó. Nếu file đã có phần tử `settings`, hãy thêm các `<server>` vào đúng phần `<servers>` hiện hữu, không tạo một phần tử gốc thứ hai.

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
          https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <servers>
        <server>
            <id>nexus-releases</id>
            <username>${env.NEXUS_USER}</username>
            <password>${env.NEXUS_PASSWORD}</password>
        </server>
        <server>
            <id>nexus-snapshots</id>
            <username>${env.NEXUS_USER}</username>
            <password>${env.NEXUS_PASSWORD}</password>
        </server>
    </servers>
</settings>
```

Maven thay `${env.NEXUS_USER}` và `${env.NEXUS_PASSWORD}` bằng biến môi trường tại thời điểm chạy. Trong PowerShell, đặt biến cho phiên terminal hiện tại:

```powershell
$env:NEXUS_USER = "maven-publisher"
$env:NEXUS_PASSWORD = "<credential-from-your-secret-store>"
```

Trong Bash:

```bash
export NEXUS_USER='maven-publisher'
export NEXUS_PASSWORD='<credential-from-your-secret-store>'
```

Thay giá trị mẫu bằng credential được cấp qua secret manager hoặc cơ chế bảo mật của môi trường. Không commit `settings.xml` chứa credential vào repository mã nguồn. Trong CI/CD, lưu credential dưới dạng secret và cung cấp biến môi trường cho job deploy.

**Điểm cần khớp:** `<server><id>` trong `settings.xml` phải trùng chính xác với `<id>` của repository tương ứng trong `distributionManagement`. Nếu ID khác nhau, Maven có thể gửi request mà không dùng credential mong muốn.

## Phần D — Build và xuất bản thư viện

Mở terminal tại thư mục `shared-greetings`.

### 1. Kiểm tra trước khi deploy

```bash
mvn -version
mvn clean verify
```

Lệnh đầu xác nhận Maven đang dùng JDK phù hợp. `clean verify` biên dịch và kiểm tra project qua các phase trước deploy. Nếu build thất bại, xử lý lỗi biên dịch hoặc môi trường trước khi xuất bản.

### 2. Deploy lên Nexus

```bash
mvn -B clean deploy
```

Maven chạy các phase của lifecycle đến `deploy`, tạo JAR và POM rồi tải chúng lên repository được chọn trong `distributionManagement`. Với version `1.0.0`, đích phải là `maven-releases`.

Khi deploy thành công, đầu ra Maven thường có thông báo upload các file `.pom`, `.jar` và checksum. Lưu lại log của job cùng version đã phát hành để phục vụ kiểm toán và truy vết.

### 3. Xác minh trên Nexus

Mở giao diện Nexus, vào Browse và chọn `maven-releases`. Tìm đường dẫn tương ứng với tọa độ:

```text
com/acme/platform/shared-greetings/1.0.0/
```

Kiểm tra tối thiểu có POM và JAR của `shared-greetings-1.0.0`. Đối chiếu thời gian upload và version với log Maven. Nếu repository có hiển thị checksum, có thể dùng checksum để kiểm tra tính toàn vẹn của file đã tải xuống.

Nếu artifact không xuất hiện, xem log deploy trước khi chạy lại. Repository release thường chặn ghi đè cùng một version; khi cần phát hành nội dung mới, tăng version, ví dụ `1.0.1`, rồi build và deploy lại.

## Phần E — Tạo dự án độc lập để sử dụng thư viện

Tạo thư mục mới `greeting-consumer`, nằm ngoài `shared-greetings`:

```text
greeting-consumer/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/
                └── acme/
                    └── demo/
                        └── App.java
```

### 1. Khai báo group repository và dependency

Tạo `greeting-consumer/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.demo</groupId>
    <artifactId>greeting-consumer</artifactId>
    <version>1.0.0</version>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <repositories>
        <repository>
            <id>nexus-public</id>
            <url>https://nexus.example.com/repository/maven-public/</url>
            <releases><enabled>true</enabled></releases>
            <snapshots><enabled>false</enabled></snapshots>
        </repository>
    </repositories>

    <pluginRepositories>
        <pluginRepository>
            <id>nexus-public-plugins</id>
            <url>https://nexus.example.com/repository/maven-public/</url>
        </pluginRepository>
    </pluginRepositories>

    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>shared-greetings</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
```

Thay URL bằng group URL của Nexus. Consumer chỉ khai báo tọa độ dependency; Maven đọc POM và JAR từ repository group. Group repository có thể tìm artifact nội bộ trong hosted member và tải artifact bên ngoài thông qua proxy member.

Nếu Nexus yêu cầu xác thực khi đọc group repository, thêm server có ID `nexus-public` vào `<servers>` trong `settings.xml` và cung cấp credential đọc. ID trong settings phải khớp với ID repository trong POM. Nếu plugin repository được bảo vệ riêng, thêm server có ID `nexus-public-plugins` tương ứng. Với môi trường nội bộ, quản trị viên cũng có thể cấu hình mirror trong `settings.xml` để chuyển các request repository về group URL tập trung; khi đó cần bảo đảm cấu hình mirror và server ID nhất quán.

### 2. Viết mã sử dụng thư viện

Tạo `src/main/java/com/acme/demo/App.java`:

```java
package com.acme.demo;

import com.acme.platform.Greeting;

public class App {
    public static void main(String[] args) {
        System.out.println(Greeting.message("Nexus"));
    }
}
```

Đây là dự án Maven độc lập: nó không tham chiếu đường dẫn source của `shared-greetings`, mà chỉ biết tọa độ dependency đã được xuất bản.

### 3. Tải dependency và biên dịch consumer

Tại thư mục `greeting-consumer`, dùng local repository riêng đặt cạnh `pom.xml`. Thư mục `.m2-lab` nằm ngoài `target` nên không bị xóa khi Maven chạy phase `clean`.

```bash
mvn -U "-Dmaven.repo.local=$PWD/.m2-lab" clean package
```

Trên PowerShell, dùng lệnh tương đương:

```powershell
$labRepo = Join-Path (Get-Location) ".m2-lab"
mvn -U "-Dmaven.repo.local=$labRepo" clean package
```

Local repository riêng giúp quan sát lần tải artifact mà không bị kết quả cache cũ che khuất. `-U` yêu cầu Maven kiểm tra lại các metadata và snapshot cần cập nhật. Lần build đầu tiên có thể tải thêm plugin và dependency của plugin qua group repository.

Để chạy ứng dụng bằng Exec Maven Plugin, thực hiện:

```bash
mvn "-Dmaven.repo.local=$PWD/.m2-lab" org.codehaus.mojo:exec-maven-plugin:3.5.0:java -Dexec.mainClass=com.acme.demo.App
```

Trong PowerShell, dùng lại biến `$labRepo` đã tạo ở bước build:

```powershell
mvn "-Dmaven.repo.local=$labRepo" org.codehaus.mojo:exec-maven-plugin:3.5.0:java -Dexec.mainClass=com.acme.demo.App
```

Kết quả mong đợi:

```text
Xin chào, Nexus!
```

Nếu lệnh chạy cần tải plugin nhưng bị từ chối, kiểm tra cấu hình `pluginRepositories`, quyền đọc group và server ID trong `settings.xml`. Có thể kiểm tra dependency tree bằng:

```bash
mvn dependency:tree -Dincludes=com.acme.platform:shared-greetings
```

Kết quả cần có `com.acme.platform:shared-greetings:jar:1.0.0` dưới dependency tree. Trên giao diện Nexus, có thể kiểm tra request hoặc Browse của `maven-public` để xác nhận consumer đang sử dụng group repository.

## Phần F — Thử nghiệm với snapshot

Snapshot dùng cho phiên bản đang phát triển và có thể được cập nhật nhiều lần. Để thử luồng snapshot:

1. Đổi version trong POM thư viện thành `1.1.0-SNAPSHOT`.
2. Chạy `mvn -B clean deploy` từ thư mục thư viện.
3. Xác minh artifact xuất hiện trong `maven-snapshots` với metadata snapshot tương ứng.
4. Trong POM consumer, đổi dependency version thành `1.1.0-SNAPSHOT` và bật snapshots cho repository `nexus-public`.
5. Chạy lại build consumer với `-U` để Maven kiểm tra metadata snapshot mới.

Maven thường triển khai snapshot với tên file có timestamp và build number; metadata giúp Maven xác định bản snapshot mới nhất. Không dùng snapshot làm phiên bản phát hành ổn định cho môi trường production. Khi nội dung đã sẵn sàng phát hành, chuyển sang version release không có hậu tố `-SNAPSHOT`.

## Kiểm tra kết quả thực hành

| Hạng mục | Kết quả cần xác nhận |
|---|---|
| Repository cấu hình | Có hosted release, hosted snapshot, proxy Central và group repository |
| Credential deploy | Maven dùng server ID khớp với `distributionManagement` |
| Build thư viện | `mvn clean verify` thành công |
| Publish release | `mvn deploy` tải JAR và POM lên `maven-releases` |
| Kiểm tra Nexus | Tìm thấy tọa độ `com.acme.platform:shared-greetings:1.0.0` trong hosted repository |
| Consumer độc lập | POM khai báo group URL và dependency đúng tọa độ |
| Resolve và compile | `mvn -U ... clean package` thành công từ local repository thực hành mới |
| Sử dụng thư viện | Ứng dụng in ra `Xin chào, Nexus!` |

## Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách xử lý |
|---|---|---|
| `401 Unauthorized` khi deploy hoặc tải dependency | Thiếu credential, sai username/password hoặc Maven không dùng đúng server ID | Kiểm tra `<server><id>` trùng repository ID; xác nhận biến môi trường đã được cấp trong đúng terminal/job |
| `403 Forbidden` | Tài khoản đã xác thực nhưng thiếu quyền trên repository | Nhờ quản trị viên cấp đúng quyền deploy hoặc read cho repository tương ứng |
| `404 Not Found` khi deploy | URL sai, context path sai hoặc dùng nhầm group/proxy URL | Dùng URL của hosted repository đúng loại Maven2 trong `distributionManagement` |
| `400 Bad Request` hoặc thông báo version policy | Đẩy release vào snapshot repository hoặc ngược lại | Đối chiếu hậu tố `-SNAPSHOT` với version policy và đúng block `repository`/`snapshotRepository` |
| Không thể ghi đè release | Deployment policy chặn redeploy cùng version | Tăng version và phát hành phiên bản mới; không bật ghi đè chỉ để sửa một release đã công bố |
| Deploy thành công nhưng consumer không tìm thấy artifact | Hosted repository chưa là member của group, consumer dùng sai URL hoặc sai version | Kiểm tra member của `maven-public`, dependency coordinates và đường dẫn Browse |
| Consumer vẫn dùng artifact cũ | Maven local cache chứa artifact hoặc metadata cũ | Dùng local repository riêng cho bài lab; với snapshot, chạy `-U` để kiểm tra metadata mới |
| Lỗi TLS hoặc không kết nối được | Chứng thư không được tin cậy, DNS, proxy hoặc firewall | Kiểm tra URL, truststore của JDK và kết nối tới Nexus; không tắt xác minh TLS để né lỗi |

Khi chẩn đoán, giữ nguyên log Maven gồm URL repository, HTTP status và tọa độ artifact. Che username, password, token và header xác thực trước khi gửi log cho người hỗ trợ.

## Nguyên tắc vận hành khi đưa vào CI/CD

- Chỉ pipeline phát hành đáng tin cậy mới nhận credential deploy; job build thông thường chỉ cần quyền đọc dependency.
- Lưu credential trong secret store của CI/CD và truyền vào job dưới dạng biến môi trường. Không lưu mật khẩu trong POM hoặc repository mã nguồn.
- Dùng version release duy nhất và không ghi đè artifact đã phát hành. Gắn version với tag hoặc release của source code để có thể truy vết.
- Dùng snapshot cho nhánh phát triển hoặc môi trường thử nghiệm; quản lý chính sách dọn snapshot theo vòng đời phù hợp.
- Cho consumer truy cập group repository để có một điểm cấu hình ổn định, đồng thời quản trị viên có thể thay đổi các member phía sau mà không phải sửa từng dự án.
- Ghi lại kết quả deploy, tọa độ artifact, build number và nguồn commit trong log pipeline.

## Bài tập mở rộng

1. Tạo một release `1.0.1` với nội dung Greeting khác và xác minh consumer có thể chuyển dependency từ `1.0.0` sang `1.0.1`.
2. Tạo một snapshot `1.1.0-SNAPSHOT`, deploy hai lần sau khi thay đổi mã, rồi quan sát metadata và tên file timestamp trong Nexus.
3. Tạm thời dùng sai một server ID trong `settings.xml`, chạy deploy trong môi trường thử nghiệm và nhận diện lỗi xác thực. Khôi phục ID đúng sau khi hoàn thành.
4. Gỡ `maven-releases` khỏi member của group trong môi trường lab, quan sát consumer không còn resolve được artifact nội bộ, sau đó thêm lại member và xác minh build thành công.

Khi hoàn thành, bạn đã thực hiện được toàn bộ vòng đời cơ bản của một thư viện Maven: định danh bằng tọa độ, publish lên hosted repository, phân phối qua group repository và sử dụng từ một dự án độc lập. Đây là nền tảng để tích hợp Nexus vào pipeline build và phát hành của nhóm.
