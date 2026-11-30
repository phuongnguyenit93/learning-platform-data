# Kiểm chứng bằng cache cục bộ nên bỏ sót lỗi của người sử dụng thật

Một thư viện JVM có thể build và chạy thành công trên máy maintainer nhưng vẫn lỗi khi người dùng thật thêm dependency từ Maven Central. Nguyên nhân thường gặp là quá trình kiểm chứng đã vô tình dùng artifact cũ trong Maven local repository, Gradle dependency cache, **mavenLocal()**, build cache hoặc một module cùng workspace. Những nguồn này có thể che lỗi thiếu file, sai POM, thiếu dependency bắc cầu, sai classifier, metadata không đầy đủ hoặc artifact chưa thực sự được phân phối tới repository công khai.

Build thành công trong workspace chỉ chứng minh source hiện tại có thể được build trong môi trường đó. Nó chưa chứng minh consumer độc lập có thể resolve đúng GAV, tải đầy đủ file, chọn đúng variant, compile và chạy ứng dụng bằng metadata đã publish.

Bài học thuộc chương **Sai lầm thường gặp** của module quản lý artifact Maven Central. Module hướng dẫn quy trình sử dụng và xuất bản thư viện JVM lên Maven Central: định danh GAV, xác minh namespace, chuẩn bị POM, ký artifact và kiểm chứng bản phát hành; đồng thời thực hành tích hợp Maven, Gradle và CI/CD để phân phối thư viện có nguồn gốc rõ ràng.

Sau bài học, bạn có thể:

- Nhận diện các loại cache và nguồn artifact cục bộ có thể làm sai lệch kết quả kiểm thử.
- Phân biệt Maven local repository, **mavenLocal()**, Gradle dependency cache và Gradle build cache.
- Tạo môi trường consumer sạch với Maven và Gradle.
- Kiểm tra POM, Gradle Module Metadata, dependency graph, classifier và variant.
- Xác minh artifact trực tiếp từ Maven Central sau khi deployment được publish.
- Thiết kế smoke test trên CI để tái hiện điều kiện sử dụng của consumer.

## 1. Vì sao kiểm thử trên máy maintainer có thể đánh lừa?

Giả sử nhóm vừa phát hành **com.acme.platform:date-utils-core:1.2.0**. Trên máy maintainer, một project khác đã từng build với tọa độ này. File JAR cũ và POM cũ vẫn nằm trong cache. Khi chạy build, Maven hoặc Gradle có thể dùng những file đã có sẵn và không cần tải bản vừa publish.

Kết quả có thể là:

- Build local PASS dù bundle mới thiếu sources JAR hoặc POM sai.
- Consumer compile được nhờ dependency đã tồn tại trong cache, dù POM mới không khai báo dependency bắc cầu.
- Gradle chọn metadata/variant đã cache từ một lần publish trước.
- **mavenLocal()** cung cấp một JAR được cài bằng **mvn install**, trong khi Central chưa có artifact hoặc có nội dung khác.
- Chế độ offline làm build thành công bằng các file đã tải trước đó dù repository công khai không truy cập được.
- Build cache tái sử dụng output của task cũ, khiến nhóm không thực sự chạy lại bước tạo artifact.

Một phép thử có giá trị cần bắt đầu từ một consumer độc lập, dùng đúng GAV và tải artifact từ repository mà người dùng thật sẽ dùng. Môi trường đó phải loại bỏ các nguồn cục bộ có thể thay thế artifact công khai.

## 2. Phân biệt các loại cache và nguồn artifact

Không phải mọi cache đều lưu cùng loại dữ liệu. Xóa nhầm cache hoặc chỉ xóa một cache có thể không giải quyết được vấn đề.

| Thành phần | Nơi thường lưu | Dữ liệu | Có thể che lỗi nào? |
|---|---|---|---|
Maven local repository | **$HOME/.m2/repository** | JAR, POM, metadata và plugin/dependency đã tải hoặc cài | Dùng artifact cũ; bỏ qua lỗi thiếu file hoặc POM trên Central |
Maven **mavenLocal()** trong Gradle | Thường trỏ tới Maven local repository | Artifact được **mvn install** hoặc publish local | Gradle resolve từ máy maintainer thay vì repository công khai |
Gradle dependency cache | **GRADLE_USER_HOME/caches** | Artifact, module metadata và kết quả resolve | Dùng metadata/artifact đã cache; không kiểm tra lại trạng thái remote trong một số lần resolve |
Gradle build cache | Local hoặc remote build cache | Output của task được cache | Task đóng gói/kiểm tra có thể không chạy lại nếu output được tái sử dụng |
Gradle project cache | Thư mục **.gradle** của project | Trạng thái và dữ liệu build theo project | Có thể giữ trạng thái cấu hình/task cũ; không phải nơi thay thế repository metadata |
Maven reactor | Workspace multi-module | Output của module trong cùng build | Module consumer resolve module sibling mà chưa cần artifact được publish |
Parent POM qua **relativePath** | File trong workspace | Parent POM local | Build không kiểm tra parent POM đã được publish và resolve từ repository |
Repository manager/proxy | Nexus, Artifactory hoặc proxy nội bộ | Cache artifact/metadata từ upstream | Consumer công ty nhận dữ liệu cache khác thời điểm hoặc policy so với Central trực tiếp |

### Maven local repository

Maven mặc định dùng local repository tại **$HOME/.m2/repository** (trừ khi **settings.xml** thay đổi vị trí). Khi chạy:

```sh
mvn install
```

Maven cài artifact vừa build vào local repository. Một project khác có thể resolve GAV đó mà không cần artifact tồn tại trên Maven Central.

Lệnh **mvn deploy** mới gửi artifact tới remote deployment repository theo cấu hình distribution management/plugin. Vì vậy, **mvn install** thành công không chứng minh remote deploy hoặc Central publishing thành công.

### mavenLocal() trong Gradle

**mavenLocal()** là repository Gradle dùng để đọc artifact trong Maven local repository. Nếu khai báo trước Maven Central:

```kotlin
repositories {
    mavenLocal()
    mavenCentral()
}
```

Gradle có thể resolve module từ local Maven repository. Trong khi kiểm chứng release công khai, không đưa **mavenLocal()** vào repository list của consumer test.

### Gradle dependency cache và build cache

Gradle dependency cache lưu artifact/module metadata đã resolve. Gradle build cache lưu output của task có thể tái sử dụng. Hai cache có mục đích khác nhau:

- **--refresh-dependencies** yêu cầu Gradle kiểm tra lại dependency đã khai báo với repository; nó không có nghĩa là xóa mọi cache hoặc tải lại mọi byte bất kể checksum.
- **--offline** chỉ cho phép dùng dữ liệu đã cache; nó không kiểm chứng repository có thể phục vụ artifact mới.
- **--no-build-cache** tắt sử dụng build cache cho lần chạy đó.
- **--rerun-tasks** yêu cầu chạy lại task thay vì dùng trạng thái up-to-date.

Một bài test consumer sạch nên dùng **GRADLE_USER_HOME** mới và project directory độc lập. Khi cần kiểm tra task đóng gói, kết hợp **--no-build-cache** và **--rerun-tasks**.

## 3. Các lỗi bị cache che khuất

| Lỗi thực tế | Vì sao local test vẫn PASS | Cách phát hiện |
|---|---|---|
POM thiếu dependency | Dependency đã có trong **$HOME/.m2** hoặc Gradle cache | Resolve trong local repository/cache mới và kiểm tra dependency tree |
JAR publish thiếu class/resource | Consumer local đang dùng JAR cũ đã cài trước đó | Tải artifact trực tiếp, so SHA-256 và kiểm tra nội dung JAR |
Sources/Javadoc JAR chưa được upload | IDE vẫn còn sources/Javadoc từ version trước hoặc cache | Dùng cache sạch và kiểm tra URL classifier trực tiếp |
Sai groupId/artifactId/version | Workspace reactor hoặc **mavenLocal()** cung cấp tọa độ khác | Tạo consumer project riêng, chỉ khai báo GAV đã publish |
POM có dependency scope sai | Local dependency graph cũ còn lưu | Kiểm tra POM tải từ Central và dependency tree |
Gradle Module Metadata sai | Gradle cache đang giữ metadata cũ | Dùng **GRADLE_USER_HOME** mới, xem file **.module** và outgoing variants |
Artifact chưa được Central đồng bộ | Máy maintainer còn artifact local | Poll repository công khai có giới hạn và thử từ môi trường độc lập |
Repository chỉ hoạt động qua mirror nội bộ | Maintainer có mirror/cache nhưng consumer ngoài không có | Test theo cấu hình Central công khai và theo repository manager của khách hàng |
Build output không được tái tạo | Gradle build cache hoặc task up-to-date | Tắt build cache, rerun tasks và kiểm tra bundle mới |
SNAPSHOT metadata cũ | Maven/Gradle cache giữ mapping timestamped snapshot | Refresh metadata hoặc dùng môi trường mới; kiểm tra snapshot metadata remote |

## 4. Thiết kế một consumer test sạch

Consumer test nên nằm ngoài repository/module của thư viện. Nó chỉ biết dependency qua tọa độ Maven, không tham chiếu **target/**, **build/**, project dependency, **mavenLocal()** hoặc file JAR được copy thủ công.

Một consumer test tốt có các đặc điểm:

1. Thư mục project độc lập, không nằm trong multi-module reactor của thư viện.
2. Chỉ khai báo GAV của release đã publish.
3. Repository được cấu hình giống người dùng thật.
4. Maven local repository hoặc Gradle user home được tạo mới.
5. Không chạy offline.
6. Có một đoạn code thực sự gọi public API của thư viện.
7. Kiểm tra cả compile-time lẫn runtime.
8. Có ít nhất một dependency bắc cầu cần được resolve.
9. Có thể lặp lại trên CI hoặc container sạch.

Ví dụ tọa độ:

```text
com.acme.platform:date-utils-core:1.2.0
```

Đây là tọa độ minh họa. Thay bằng GAV đã được publish của dự án.

## 5. Kiểm chứng bằng Maven với local repository mới

### Tạo project consumer riêng

Ví dụ cấu trúc:

```text
consumer-maven-check/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── Consumer.java
```

POM chỉ khai báo dependency được publish:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo.consumer</groupId>
    <artifactId>consumer-maven-check</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>date-utils-core</artifactId>
            <version>1.2.0</version>
        </dependency>
    </dependencies>
</project>
```

Code consumer gọi một API công khai thật:

```java
package demo;

import com.acme.date.DateRange;

public class Consumer {
    public static void main(String[] args) {
        DateRange range = DateRange.lastDays(7);
        System.out.println(range.start());
    }
}
```

**DateRange** và các method trên là ví dụ; phải thay bằng API thực tế của thư viện. Một test chỉ khai báo dependency mà không import/call class có thể bỏ sót lỗi thiếu class hoặc API không tương thích.

### Chỉ định Maven local repository riêng

Trên Bash:

```sh
mkdir -p .verification
mvn --batch-mode \
  -U \
  -Dmaven.repo.local="$PWD/.verification/m2" \
  clean verify
```

Trên PowerShell:

```powershell
New-Item -ItemType Directory -Force .verification | Out-Null
$m2 = Join-Path $PWD ".verification/m2"
mvn --batch-mode -U "-Dmaven.repo.local=$m2" clean verify
```

Thư mục **.verification/m2** là local repository mới dành cho bài test. Maven sẽ tải plugin và dependency cần thiết từ các repository đã cấu hình; lần chạy đầu có thể chậm vì cache chưa có dữ liệu.

**-U** yêu cầu Maven kiểm tra lại các release thiếu và snapshot cập nhật theo semantics của Maven. Điểm quan trọng là **maven.repo.local** mới làm cho lần resolve không dùng artifact cũ trong **$HOME/.m2/repository**.

### Kiểm tra dependency tree và POM đã resolve

```sh
mvn --batch-mode \
  -Dmaven.repo.local="$PWD/.verification/m2" \
  dependency:tree
```

Kiểm tra:

- Dependency chính có đúng GAV/version.
- Dependency bắc cầu có xuất hiện.
- Không có dependency ngoài dự kiến.
- Scope compile/runtime đúng với API của thư viện.
- Không có version conflict hoặc exclusion làm mất dependency cần thiết.

Có thể kiểm tra POM thực tế đã tải trong local repository mới. Đó là POM được consumer nhận từ repository, không phải POM source trong workspace của publisher.

### Kiểm tra settings và mirror

Maven có thể dùng **settings.xml** để cấu hình mirrors, proxies, servers và local repository. Consumer doanh nghiệp có thể bắt buộc đi qua Nexus/Artifactory; không nên tùy tiện bỏ mirror khỏi môi trường sản xuất.

Để phân biệt lỗi artifact với lỗi mirror:

1. Kiểm tra effective settings trong môi trường được bảo vệ, không chia sẻ credential.
2. Ghi nhận mirror URL và repository policy.
3. Thử một môi trường sạch với cấu hình public Central mặc định nếu chính sách mạng cho phép.
4. Thử lại qua repository manager mà consumer thật sử dụng.
5. So sánh POM/JAR và checksum từ hai đường đi.

Nếu direct Central thành công nhưng mirror nội bộ thất bại, vấn đề có thể nằm ở cache, routing hoặc policy của repository manager. Nếu cả hai đều nhận cùng artifact nhưng consumer compile thất bại, kiểm tra API và metadata.

## 6. Kiểm chứng bằng Gradle với GRADLE_USER_HOME mới

### Tạo consumer độc lập

Ví dụ **build.gradle.kts**:

```kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.acme.platform:date-utils-core:1.2.0")
}

application {
    mainClass.set("demo.Consumer")
}
```

Ví dụ **settings.gradle.kts**:

```kotlin
rootProject.name = "consumer-gradle-check"
```

Đặt code consumer trong **src/main/java/demo/Consumer.java** và gọi public API thật của thư viện. Không thêm **mavenLocal()** hoặc project dependency vào test này.

### Dùng Gradle user home mới

Trên Bash:

```sh
mkdir -p .verification/gradle-home
GRADLE_USER_HOME="$PWD/.verification/gradle-home" \
  ./gradlew --no-daemon \
  --refresh-dependencies \
  --no-build-cache \
  --rerun-tasks \
  clean run
```

Trên PowerShell:

```powershell
$env:GRADLE_USER_HOME = Join-Path $PWD ".verification/gradle-home"
.\gradlew --no-daemon --refresh-dependencies --no-build-cache --rerun-tasks clean run
```

Gradle Wrapper có thể cần tải distribution ở lần đầu. **GRADLE_USER_HOME** mới tách dependency cache và Gradle user state khỏi môi trường maintainer. **--no-build-cache** và **--rerun-tasks** giúp lần chạy này thực sự thực thi các task cần kiểm tra.

### Kiểm tra dependency và variant

```sh
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight \
  --dependency date-utils-core \
  --configuration runtimeClasspath
```

Đối với project library publisher, có thể dùng:

```sh
./gradlew outgoingVariants
```

Kiểm tra:

- Gradle resolve đúng version và repository.
- Runtime dependency có đầy đủ.
- API dependency được export đúng.
- Attributes/variant phù hợp với consumer (ví dụ JVM version, usage, category).
- Không có dependency substitution hoặc resolution rule trong môi trường test thay tọa độ công khai bằng project/module khác.

## 7. POM và Gradle Module Metadata có thể cho kết quả khác nhau

Maven consumer chủ yếu đọc POM. Gradle có thể đọc Gradle Module Metadata (**.module**) nếu repository cung cấp và POM liên kết tới metadata đó. Hai file có thể mô tả dependency, variant và capability theo mức độ chi tiết khác nhau.

Vì vậy:

- Maven consumer PASS không đảm bảo Gradle chọn đúng variant.
- Gradle consumer PASS không đảm bảo POM Maven có đủ dependency/scope.
- Gradle cache cũ có thể giữ module metadata đã resolve trước đó.
- Một file **.module** sai hoặc thiếu có thể gây lỗi chỉ xuất hiện với Gradle.
- POM có thể đúng nhưng metadata Gradle được sinh từ publication/component lại sai.

### Kiểm tra file đã publish

Với GAV **com.acme.platform:date-utils-core:1.2.0**, repository path tương ứng:

```text
https://repo.maven.apache.org/maven2/com/acme/platform/date-utils-core/1.2.0/
    date-utils-core-1.2.0.pom
    date-utils-core-1.2.0.jar
    date-utils-core-1.2.0.module
    date-utils-core-1.2.0-sources.jar
    date-utils-core-1.2.0-javadoc.jar
```

File **.module** chỉ có nếu publisher phát hành Gradle Module Metadata. Các file thực tế tùy cấu hình publishing; đừng kết luận thiếu **.module** là lỗi nếu dự án chỉ cam kết POM Maven và publication không phát hành metadata Gradle.

Tải POM và **.module** từ Central để kiểm tra nội dung thực tế. So sánh với file sinh ra trong build output trước khi publish. Nếu khác nhau, kiểm tra publishing plugin, metadata rewrite, repository manager và thời điểm artifact được cache.

## 8. SNAPSHOT, changing modules và metadata cũ

Release cố định như **1.2.0** được kỳ vọng bất biến. SNAPSHOT có thể trỏ tới timestamped artifact mới theo metadata repository. Đây là trường hợp cache có chủ đích nhưng dễ khiến hai môi trường resolve ra nội dung khác nhau.

### Maven SNAPSHOT

Maven có update policy cho repository metadata và snapshot. **-U** yêu cầu kiểm tra update; **-o** chạy offline và có thể dùng dữ liệu cũ. Với release consumer verification, ưu tiên một version release cố định đã publish thay vì dựa vào SNAPSHOT.

### Gradle changing modules

Gradle cache metadata và artifact của changing modules theo thời hạn cache. Dependency khai báo là changing hoặc SNAPSHOT có thể không được kiểm tra remote trong mỗi lần build. **--refresh-dependencies** yêu cầu kiểm tra lại; một **GRADLE_USER_HOME** mới giúp loại bỏ lịch sử cache cũ.

Không dùng SNAPSHOT làm bằng chứng cuối cùng cho chất lượng release. Hãy phát hành version cố định, sau đó kiểm tra đúng GAV/version mà consumer sẽ khai báo.

## 9. Kiểm tra artifact trực tiếp từ Maven Central

Sau khi Central Portal báo deployment **PUBLISHED**, consumer vẫn cần resolve artifact từ repository công khai. Trạng thái Portal và khả năng tải file qua CDN/repository là hai bước cần kiểm tra riêng.

Đường dẫn Maven Central cho GAV:

```text
https://repo.maven.apache.org/maven2/com/acme/platform/date-utils-core/1.2.0/
```

Thay groupId/artifactId/version bằng tọa độ thật. Kiểm tra:

- POM và JAR chính.
- Sources/Javadoc nếu publication cam kết cung cấp.
- Gradle Module Metadata nếu đã phát hành.
- Checksum và chữ ký theo bundle.

Ví dụ tải và kiểm tra SHA-256:

```sh
curl --fail --location --output date-utils-core-1.2.0.jar \
  https://repo.maven.apache.org/maven2/com/acme/platform/date-utils-core/1.2.0/date-utils-core-1.2.0.jar

sha256sum date-utils-core-1.2.0.jar
```

So hash với manifest/bundle đã lưu trong release evidence. Không lấy hash từ chính cùng một response để tự chứng minh tính toàn vẹn; cần so với digest được chốt và lưu từ build/publish đáng tin cậy.

### Xử lý độ trễ phân phối

Sau khi Portal chuyển sang **PUBLISHED**, có thể có độ trễ ngắn trước khi mọi đường phân phối hoặc cache upstream nhìn thấy artifact. Nếu một request nhận **404** ngay sau publish:

1. Xác nhận deployment thực sự ở trạng thái **PUBLISHED**.
2. Kiểm tra URL theo đúng groupId path và version.
3. Thử lại có giới hạn với backoff, ghi lại thời điểm và response.
4. Thử từ một mạng hoặc runner độc lập nếu có thể.
5. Nếu vẫn không xuất hiện sau khoảng thời gian hợp lý, lưu deployment ID và request details để hỏi Central Support.

Không chạy vòng retry vô hạn và không publish lại cùng GAV để khắc phục lỗi phân phối.

## 10. Các cấu hình có thể làm test khác người dùng thật

Một consumer test sạch vẫn có thể sai nếu repository/configuration khác với môi trường người dùng.

### Repository order và mirror

- Gradle repository list có thể chứa **mavenLocal()**, repository nội bộ hoặc plugin repository trước Central.
- Maven **settings.xml** có thể dùng mirror **mirrorOf=*** chuyển mọi request sang repository manager.
- Repository manager có thể cache negative lookup hoặc metadata cũ.
- Proxy/firewall có thể chặn request tới Central hoặc thay đổi TLS/certificate chain.

Ghi lại repository URL cuối cùng mà công cụ thực sự gọi. Đừng chỉ nhìn **repositories { mavenCentral() }** trong build script nếu init script hoặc enterprise settings thêm repository khác.

### Dependency substitution và resolution rules

Gradle init script hoặc build logic có thể thay dependency module bằng project/local module. Maven có thể dùng reactor, profile hoặc dependency management khác với consumer. Kiểm tra effective configuration và dependency graph của môi trường test.

### Lockfile và dependency verification

Gradle dependency lock và verification metadata là một phần của hợp đồng build consumer. Nếu release thay đổi đúng nội dung nhưng version cố định đã được cache/lock với checksum cũ, consumer có thể từ chối. Điều này không phải lý do để xóa verification; hãy kiểm tra release mới có đúng version và checksum đã được phê duyệt không.

Maven cũng có thể bị ảnh hưởng bởi dependency management ở parent POM hoặc BOM của consumer. Test bằng consumer tối giản trước, sau đó mới thử trong cấu hình doanh nghiệp thực tế.

### JDK và môi trường runtime

Consumer có thể dùng JDK khác maintainer. Kiểm tra:

- Bytecode target (**--release**/toolchain).
- API của JDK mà thư viện gọi.
- Runtime dependencies và native resources.
- Hệ điều hành/architecture nếu artifact chứa native component.
- Encoding, timezone hoặc file path assumptions.

Cache sạch không thay thế ma trận tương thích JDK/OS. Một artifact resolve được vẫn có thể không chạy được trên môi trường consumer.

## 11. Xây dựng ma trận kiểm chứng cho release

Không cần chạy mọi tổ hợp trên mọi lần commit. Với release, tối thiểu nên có các chiều sau:

| Chiều kiểm tra | Trường hợp tối thiểu | Mục đích |
|---|---|---|
Build producer | Maven hoặc Gradle build sạch | Tạo đúng artifact và metadata |
Consumer Maven | Local repo mới, resolve từ Central | Kiểm tra POM và dependency graph Maven |
Consumer Gradle | Gradle user home mới, không **mavenLocal()** | Kiểm tra metadata/variant Gradle |
JDK | JDK thấp nhất được hỗ trợ và JDK hiện tại | Kiểm tra bytecode/runtime compatibility |
Repository path | Central trực tiếp và repository manager nếu khách hàng dùng | Phân biệt artifact issue với proxy/mirror issue |
Artifact integrity | SHA-256, signature, file inventory | Đảm bảo file nhận được đúng bundle đã phát hành |
Runtime smoke test | Gọi API thật từ project riêng | Phát hiện thiếu class/resource hoặc dependency |

### Ví dụ CI release gate

```yaml
jobs:
  producer:
    steps:
      - run: ./mvnw --batch-mode clean verify
      - run: ./ci/create-release-bundle.sh

  consumer-maven:
    steps:
      - run: ./mvnw --batch-mode -Dmaven.repo.local=.verification/m2 clean verify

  consumer-gradle:
    steps:
      - run: ./gradlew --no-daemon --refresh-dependencies --no-build-cache --rerun-tasks clean test
```

Đây là cấu trúc minh họa. Job consumer phải chạy trong project độc lập, khai báo GAV đã publish và nhận repository/credential theo đúng môi trường thử. Nếu consumer test được chạy trước khi artifact public, hãy publish vào staging repository tương thích hoặc dùng một bước release candidate riêng; không thay thế kiểm tra public Central sau khi release.

### Giữ bằng chứng phát hành

Lưu cùng release:

- Commit/tag và toolchain version.
- GAV, POM và Gradle Module Metadata đã publish.
- File inventory và SHA-256 của từng file.
- Deployment ID và trạng thái Portal.
- Kết quả Maven consumer test và Gradle consumer test.
- JDK/OS được dùng trong test.
- Kết quả xác minh chữ ký.

Những bằng chứng này giúp phân biệt lỗi artifact, lỗi repository manager và lỗi môi trường consumer khi có báo cáo sau phát hành.

## 12. Những sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
Chỉ chạy **mvn install** rồi kết luận đã publish đúng | Consumer resolve từ **$HOME/.m2** | Dùng local repo mới và GAV từ Central |
Giữ **mavenLocal()** trong consumer test | Gradle lấy artifact local thay vì Central | Bỏ **mavenLocal()** khỏi release verification |
Chạy Gradle **--offline** để xác nhận release | Build chỉ chứng minh cache có dữ liệu | Chạy online với **GRADLE_USER_HOME** mới |
Chỉ dùng **--refresh-dependencies** nhưng vẫn giữ cache cũ | Một số dữ liệu cache vẫn còn và kết quả không hoàn toàn độc lập | Dùng user home mới cho phép thử độc lập |
Không tắt build cache khi kiểm tra đóng gói | Task output cũ được tái sử dụng | **--no-build-cache --rerun-tasks** |
Test trong multi-module reactor | Module sibling được resolve từ workspace | Tạo consumer project ngoài reactor |
Chỉ test Maven | Gradle metadata/variant có thể sai | Thêm consumer Gradle |
Chỉ test Gradle | POM Maven có thể thiếu dependency/scope | Thêm consumer Maven |
Dùng SNAPSHOT để kiểm chứng release | Metadata mutable và cache làm kết quả khác nhau | Test version release cố định |
Không tải file từ Central sau **PUBLISHED** | Bỏ sót lỗi URL, propagation hoặc file thiếu | Download trực tiếp và so hash |
Chỉ test qua mirror nội bộ | Consumer ngoài tổ chức có thể không resolve được | Test Central trực tiếp khi chính sách mạng cho phép |
Xóa toàn bộ cache trên máy developer | Mất dữ liệu và gây chậm, nhưng không tạo consumer độc lập | Dùng thư mục cache mới, cô lập theo test |

## 13. Checklist trước khi công bố release

### Producer

- [ ] Build từ commit/tag được chốt.
- [ ] Không dùng output stale từ build cache khi kiểm tra package.
- [ ] GAV, POM và dependency metadata đúng.
- [ ] Sources/Javadoc và chữ ký có trong bundle theo yêu cầu.
- [ ] File inventory và digest đã được lưu.

### Consumer Maven

- [ ] Project consumer nằm ngoài reactor của publisher.
- [ ] Không resolve từ artifact đã **mvn install** trước đó.
- [ ] Local repository mới được chỉ định bằng **maven.repo.local**.
- [ ] Không chạy offline.
- [ ] Compile và runtime smoke test gọi API thật.
- [ ] Dependency tree thể hiện dependency bắc cầu đúng.

### Consumer Gradle

- [ ] Không khai báo **mavenLocal()**.
- [ ] Dùng **GRADLE_USER_HOME** mới.
- [ ] Chạy online với **--refresh-dependencies**.
- [ ] Kiểm tra runtimeClasspath, dependencyInsight và variant nếu cần.
- [ ] Có compile/runtime smoke test từ project độc lập.

### Central và hậu kiểm

- [ ] Portal deployment ở trạng thái **PUBLISHED**.
- [ ] Tải POM/JAR từ Maven Central.
- [ ] Xác minh classifier, **.module** nếu có, checksum và chữ ký.
- [ ] Hash tải về khớp release evidence.
- [ ] Consumer Maven/Gradle resolve được từ repository công khai.
- [ ] Lưu log, deployment ID và kết quả smoke test.

## 14. Bài tập tự kiểm tra

**Bài 1.** **mvn install** thành công trên máy maintainer có chứng minh artifact đã có trên Maven Central không?

**Đáp án:** Không. **mvn install** cài artifact vào local repository. Cần publish qua quy trình remote và kiểm tra GAV từ repository công khai bằng local repository mới.

**Bài 2.** Một Gradle consumer khai báo **mavenLocal()** trước **mavenCentral()**. Vì sao kết quả không chứng minh release public hoạt động?

**Đáp án:** Gradle có thể resolve artifact từ Maven local repository, nơi chứa bản được cài thủ công hoặc từ lần build cũ. Bỏ **mavenLocal()** và dùng Gradle user home mới.

**Bài 3.** **--refresh-dependencies** có tương đương xóa toàn bộ Gradle cache không?

**Đáp án:** Không. Nó yêu cầu Gradle kiểm tra lại dependency theo cơ chế cache và checksum; không phải thao tác xóa toàn bộ cache. Dùng **GRADLE_USER_HOME** mới khi cần môi trường độc lập.

**Bài 4.** Maven consumer PASS nhưng Gradle consumer FAIL. Cần kiểm tra gì?

**Đáp án:** Kiểm tra Gradle Module Metadata, variant attributes, dependency configuration và Gradle cache. POM Maven đúng không bảo đảm **.module** hoặc variant Gradle đúng.

**Bài 5.** Portal đã báo **PUBLISHED** nhưng consumer mới nhận **404**. Nên upload lại cùng version không?

**Đáp án:** Không. Kiểm tra URL/GAV, xác nhận trạng thái Portal, thử lại có giới hạn để xử lý độ trễ phân phối và liên hệ Support nếu vấn đề kéo dài. Release version cố định không được upload đè.

**Bài 6.** Tại sao nên dùng một project consumer ngoài multi-module reactor?

**Đáp án:** Reactor có thể cung cấp module sibling từ workspace mà không cần resolve artifact public. Consumer độc lập chứng minh GAV và metadata thực sự đủ để người dùng tải và sử dụng.

## 15. Quy trình vận hành đề xuất

1. **Chốt release.** Ghi nhận commit/tag, GAV, toolchain và bundle digest.
2. **Publish.** Upload, validate và publish qua Central Portal.
3. **Xác nhận trạng thái.** Chờ deployment **PUBLISHED**; ghi deployment ID.
4. **Kiểm tra repository công khai.** Tải POM, JAR, classifier và metadata từ Maven Central.
5. **Tạo consumer Maven sạch.** Dùng local repository riêng, không dùng artifact cài sẵn.
6. **Tạo consumer Gradle sạch.** Dùng **GRADLE_USER_HOME** mới, không **mavenLocal()** hoặc offline.
7. **Kiểm tra dependency graph.** Xác nhận transitive dependencies, scope, variant và API.
8. **Chạy smoke test.** Compile và chạy code gọi API thật trên JDK được hỗ trợ.
9. **So tính toàn vẹn.** Xác minh SHA-256/chữ ký với release evidence.
10. **Lưu hồ sơ.** Ghi kết quả kiểm chứng để hỗ trợ consumer và điều tra lỗi sau release.

## Tài liệu tham khảo

- [Apache Maven — Local Repository](https://maven.apache.org/guides/mini/guide-configuring-maven.html)
- [Apache Maven — Maven CLI Options (-U, -o)](https://maven.apache.org/ref/current/maven-embedder/cli.html)
- [Apache Maven — Dependency Plugin](https://maven.apache.org/plugins/maven-dependency-plugin/)
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html)
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html)
- [Gradle — Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories.html)
- [Gradle — Publishing Maven Publications](https://docs.gradle.org/current/userguide/publishing_maven.html)
- [Sonatype — Maven Central Publishing Requirements](https://central.sonatype.org/publish/requirements/)
- [Sonatype — Verify a Published Component](https://central.sonatype.org/faq/verify-a-published-component/)

Một bản release chỉ được kiểm chứng đầy đủ khi consumer độc lập có thể tải đúng GAV từ repository dự kiến, resolve metadata và dependency, compile được API, chạy được ứng dụng và xác minh đúng nội dung artifact. Dùng cache mới cho phép thử này giúp phát hiện lỗi mà máy maintainer có thể đã vô tình che đi.
