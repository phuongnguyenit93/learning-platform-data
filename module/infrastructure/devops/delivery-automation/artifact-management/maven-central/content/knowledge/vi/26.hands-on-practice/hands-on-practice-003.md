# Bài tập Gradle: phân giải cùng thư viện và kiểm tra metadata được dùng

Trong một Maven repository, cùng một thư viện có thể có JAR, POM và Gradle Module Metadata (`.module`). JAR là file binary; POM và `.module` mô tả cách consumer sử dụng binary đó. Khi publish bằng Gradle Maven Publish Plugin, Gradle tự tạo cả POM lẫn Gradle Module Metadata. Khi consumer Gradle đọc POM có marker của Gradle, nó sẽ tìm và sử dụng `.module` để có thông tin đầy đủ hơn về variants, capabilities và dependency constraints.

Bài lab này tạo một thư viện JVM có hai phần: API chính và feature JSON tùy chọn. Sau khi publish vào Maven repository cục bộ, người học cấu hình consumer Gradle để resolve cùng GAV theo hai chế độ: chỉ đọc Gradle Module Metadata và chỉ đọc Maven POM. Từ đó, người học quan sát dependency graph, variant được chọn, capability của feature và khác biệt khi metadata bị giới hạn.

Bài học thuộc chương **Thực hành** của dịch vụ quản lý và xuất bản thư viện JVM lên Maven Central. Bài tập tập trung vào việc dùng Gradle để kiểm chứng metadata của artifact đã publish, một kỹ năng cần thiết trước khi phát hành thư viện JVM ra repository dùng chung.

## 1. Mục tiêu và kết quả cần đạt

Sau bài lab, người học có thể:

1. Publish một Java library vào Maven-compatible repository bằng `maven-publish`.
2. Xác định các file POM, `.module`, JAR và feature JAR được tạo ra.
3. Giải thích marker trong POM và cách Gradle chọn Gradle Module Metadata.
4. Cấu hình `metadataSources` để ép consumer chỉ đọc `.module` hoặc chỉ đọc POM.
5. Đọc dependency graph ở `compileClasspath` và `runtimeClasspath`.
6. Dùng `dependencyInsight` và `outgoingVariants` để xem variant, attributes và capability.
7. Chứng minh feature variant được chọn qua capability khi dùng Gradle Module Metadata.
8. Quan sát thông tin bị mất hoặc được biểu diễn khác khi consumer chỉ đọc Maven POM.
9. Phân biệt lỗi metadata với lỗi thiếu JAR hoặc dependency.
10. Lập checklist kiểm tra metadata trước khi phát hành thư viện.

**Kết quả mong đợi:** người học có thể giải thích bằng chứng từ file metadata và output Gradle cho biết consumer đang dùng metadata nào, variant nào được chọn và dependency nào nằm trên classpath.

## 2. Kiến trúc bài lab

Bài lab gồm hai project Gradle độc lập:

- `producer`: tạo và publish thư viện `com.acme.lab:telemetry-kit:1.0.0`.
- `consumer`: resolve thư viện từ repository do producer tạo ra.

Thư viện producer có:

- API chính sử dụng Apache Commons Lang qua cấu hình `api`.
- Phần triển khai nội bộ sử dụng Guava qua cấu hình `implementation`.
- Feature `jsonSupport` có capability riêng và dùng Jackson làm dependency của feature.

```text
gradle-metadata-lab/
├── producer/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/
│       ├── main/java/com/acme/telemetry/TelemetryEvent.java
│       └── jsonSupport/java/com/acme/telemetry/json/TelemetryJson.java
└── consumer/
    ├── settings.gradle.kts
    ├── build.gradle.kts
    └── src/main/java/com/acme/consumer/App.java
```

Luồng thực hiện:

```mermaid
flowchart TD
    A["Producer: java-library + maven-publish"] --> B["Build main API and jsonSupport feature"]
    B --> C["Publish to local Maven repository"]
    C --> D["POM + .module + JAR + feature JAR"]
    D --> E["Consumer: metadataSources = gradleMetadata"]
    D --> F["Consumer: metadataSources = mavenPom only"]
    E --> G["Resolve variants and capabilities"]
    F --> H["Resolve POM-derived variants"]
    G --> I["Compare dependency graphs and selected artifacts"]
    H --> I
```

Dùng Gradle Wrapper của phiên bản thống nhất trong nhóm; bài lab được minh họa với Gradle 9.9.3 và JDK 17 trở lên. Không dùng `mavenLocal()` trong bài này, để consumer chỉ truy cập repository do producer tạo ra và tránh vô tình resolve một bản cũ từ local cache.

## 3. Phần A — Tạo producer và publish thư viện

### 3.1. Tạo settings.gradle.kts

Trong thư mục `producer`, tạo file:

```kotlin
rootProject.name = "telemetry-kit"
```

### 3.2. Khai báo producer build.gradle.kts

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.lab"
version = "1.0.0"

java {
    withSourcesJar()

    registerFeature("jsonSupport") {
        usingSourceSet(sourceSets.create("jsonSupport"))
    }
}

dependencies {
    // Dependency thuộc API công khai.
    api("org.apache.commons:commons-lang3:3.17.0")

    // Dependency chỉ dùng bên trong implementation của thư viện chính.
    implementation("com.google.guava:guava:33.4.0-jre")

    // Dependency riêng của feature JSON.
    "jsonSupportImplementation"(
        "com.fasterxml.jackson.core:jackson-databind:2.18.3"
    )
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }

    repositories {
        maven {
            name = "lab"
            url = uri(layout.buildDirectory.dir("repo"))
        }
    }
}
```

Điểm cần chú ý:

- `java-library` tạo các variant Java như `apiElements` và `runtimeElements`.
- `api(...)` đưa dependency cần thiết cho compile API của consumer vào metadata API.
- `implementation(...)` giữ dependency nội bộ ở runtime metadata, không đưa nó vào compile API của consumer.
- `registerFeature("jsonSupport")` tạo feature variant riêng, có các configuration như `jsonSupportApi`, `jsonSupportImplementation`, `jsonSupportApiElements` và `jsonSupportRuntimeElements`.
- Feature `jsonSupport` có capability mặc định `com.acme.lab:telemetry-kit-json-support:1.0.0`.
- `from(components["java"])` publish component Java, bao gồm các variant được Java Library Plugin đăng ký.
- Gradle Maven Publish Plugin tạo POM và Gradle Module Metadata cùng các artifact.

### 3.3. Tạo mã nguồn API chính

Tạo `producer/src/main/java/com/acme/telemetry/TelemetryEvent.java`:

```java
package com.acme.telemetry;

import com.google.common.collect.ImmutableList;
import java.util.List;
import org.apache.commons.lang3.tuple.Pair;

public record TelemetryEvent(
    String name,
    Pair<String, String> attribute
) {
    public static List<String> normalizeNames(List<String> names) {
        return ImmutableList.copyOf(names);
    }
}
```

`Pair` xuất hiện trong public API, nên Commons Lang được khai báo bằng `api`. Guava chỉ được dùng bên trong method và kiểu trả về là `java.util.List`, nên Guava được khai báo bằng `implementation`.

### 3.4. Tạo mã nguồn feature JSON

Tạo `producer/src/jsonSupport/java/com/acme/telemetry/json/TelemetryJson.java`:

```java
package com.acme.telemetry.json;

import com.acme.telemetry.TelemetryEvent;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class TelemetryJson {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    private TelemetryJson() {
    }

    public static String toJson(TelemetryEvent event) throws Exception {
        return MAPPER.writeValueAsString(event);
    }
}
```

Class này thuộc source set `jsonSupport`, không nằm trong JAR chính. Jackson là dependency riêng của feature, không cần kéo vào consumer nếu consumer chỉ dùng API chính.

### 3.5. Publish vào repository cục bộ của bài lab

Chạy trong thư mục `producer`:

```bash
./gradlew clean publishMavenJavaPublicationToLabRepository
```

Trên Windows PowerShell, dùng:

```powershell
.\gradlew.bat clean publishMavenJavaPublicationToLabRepository
```

Repository được tạo trong:

```text
producer/build/repo/
```

Mở thư mục theo GAV:

```text
producer/build/repo/com/acme/lab/telemetry-kit/1.0.0/
```

Kiểm tra các file chính:

| File | Ý nghĩa |
| --- | --- |
| `telemetry-kit-1.0.0.pom` | Metadata Maven cho component |
| `telemetry-kit-1.0.0.module` | Gradle Module Metadata |
| `telemetry-kit-1.0.0.jar` | JAR chính |
| `telemetry-kit-1.0.0-jsonSupport.jar` | Artifact của feature JSON, classifier theo tên feature |
| `telemetry-kit-1.0.0-sources.jar` | Source archive của main component |

Tên artifact feature được Gradle tạo theo feature classifier; hãy kiểm tra danh sách file thực tế trong repository thay vì đoán tên từ source set.

## 4. Phần B — Kiểm tra metadata producer đã publish

### 4.1. Đọc POM

Mở `telemetry-kit-1.0.0.pom` và xác định:

1. GAV và packaging.
2. Dependency Commons Lang trong compile scope.
3. Dependency Guava trong runtime scope.
4. Dependency Jackson của feature JSON được biểu diễn như optional dependency trong POM.
5. Marker comment do Gradle publish để báo có Gradle Module Metadata.

Gradle Module Metadata không thay thế POM. Gradle publish cả hai để Gradle consumer có metadata đầy đủ, còn Maven và các công cụ khác vẫn đọc được POM.

### 4.2. Đọc Gradle Module Metadata

Mở `telemetry-kit-1.0.0.module`. Tìm trường `variants`, rồi xác định các variant tương ứng:

| Variant | Nội dung cần quan sát |
| --- | --- |
| `apiElements` | API dependency và artifact dùng cho compile |
| `runtimeElements` | API dependency cộng implementation dependency |
| `jsonSupportApiElements` | API variant của feature JSON |
| `jsonSupportRuntimeElements` | Runtime variant của feature JSON và dependency Jackson |

Tên variant trong file có thể có hậu tố do Gradle tạo ra. Đối chiếu `name`, `attributes`, `capabilities`, `dependencies` và `files`, không dựa vào tên variant một mình.

Tìm capability:

```json
{
  "group": "com.acme.lab",
  "name": "telemetry-kit-json-support",
  "version": "1.0.0"
}
```

Tìm dependency Jackson trong variant runtime của feature. Dependency này chỉ nên xuất hiện khi consumer yêu cầu feature JSON.

### 4.3. So sánh POM và .module

| Khả năng | Gradle Module Metadata | Maven POM |
| --- | --- | --- |
| GAV và dependency cơ bản | Có | Có |
| API/runtime variants | Biểu diễn trực tiếp bằng variants và attributes | Gradle suy ra từ Maven scopes |
| Feature variant | Có variant và capability riêng | Được ánh xạ gần đúng bằng optional dependency và artifact classifier |
| Rich version constraints | Giữ đầy đủ semantics Gradle | Chỉ ánh xạ được một phần |
| Dependency constraints | Hỗ trợ transitive constraint | Ánh xạ sang dependencyManagement, có semantics khác |
| Component capabilities | Có | Không có biểu diễn tương đương |
| Attributes và variant selection | Có | Không có metadata variant gốc của Gradle |

Điểm quan trọng: POM có thể giúp Gradle dựng một số variant tương đương, nhưng không thể biểu diễn mọi khái niệm trong mô hình dependency của Gradle. Với feature variant, POM chỉ cung cấp cách biểu diễn tương thích gần đúng; GMM mới giữ capability và variant đầy đủ.

## 5. Phần C — Tạo consumer dùng Gradle Module Metadata

### 5.1. Tạo consumer settings.gradle.kts

Trong thư mục `consumer`, tạo:

```kotlin
rootProject.name = "metadata-consumer"

dependencyResolutionManagement {
    repositories {
        maven {
            name = "labRepo"
            url = uri("../producer/build/repo")

            metadataSources {
                gradleMetadata()
            }
        }
    }
}
```

`gradleMetadata()` ép repository chỉ dùng Gradle Module Metadata. Nếu file `.module` không tồn tại hoặc không hợp lệ, resolve sẽ thất bại thay vì âm thầm dùng POM.

### 5.2. Tạo consumer build.gradle.kts

```kotlin
plugins {
    application
}

dependencies {
    // Component chính.
    implementation("com.acme.lab:telemetry-kit:1.0.0")

    // Cùng GAV, nhưng yêu cầu capability của feature JSON.
    implementation("com.acme.lab:telemetry-kit:1.0.0") {
        capabilities {
            requireCapability(
                "com.acme.lab:telemetry-kit-json-support:1.0.0"
            )
        }
    }
}

application {
    mainClass = "com.acme.consumer.App"
}
```

Hai dependency có cùng GAV nhưng yêu cầu capability khác nhau. Gradle có thể đưa main component và feature variant vào graph vì chúng cung cấp các capability khác nhau.

### 5.3. Tạo consumer source

Tạo `consumer/src/main/java/com/acme/consumer/App.java`:

```java
package com.acme.consumer;

import com.acme.telemetry.TelemetryEvent;
import com.acme.telemetry.json.TelemetryJson;
import java.util.List;
import org.apache.commons.lang3.tuple.Pair;

public class App {
    public static void main(String[] args) throws Exception {
        TelemetryEvent event = new TelemetryEvent(
            "deployment-created",
            Pair.of("environment", "lab")
        );

        System.out.println(TelemetryJson.toJson(event));
        System.out.println(
            TelemetryEvent.normalizeNames(List.of("api", "runtime"))
        );
    }
}
```

### 5.4. Phân giải và chạy consumer

Chạy trong `consumer`:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency telemetry-kit --configuration runtimeClasspath --all-variants
./gradlew run
```

Trên Windows:

```powershell
.\gradlew.bat dependencies --configuration compileClasspath
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency telemetry-kit --configuration runtimeClasspath --all-variants
.\gradlew.bat run
```

Quan sát:

- `compileClasspath` có Commons Lang vì public API dùng `Pair`.
- `compileClasspath` không cần Guava nếu Guava chỉ nằm trong implementation của main library.
- `runtimeClasspath` có Guava.
- Feature JSON được resolve qua capability `telemetry-kit-json-support`.
- Jackson được đưa vào runtime graph của feature JSON.
- JAR feature được chọn cùng với JAR chính.

Dùng `dependencyInsight` để đọc variant và attributes được chọn. Nếu output không thể hiện variant theo kỳ vọng, quay lại file `.module` và so sánh attributes của producer với configuration consumer đang resolve.

## 6. Phần D — Chuyển consumer sang chỉ dùng Maven POM

Giữ nguyên repository URL nhưng thay metadata source trong `consumer/settings.gradle.kts`:

```kotlin
dependencyResolutionManagement {
    repositories {
        maven {
            name = "labRepo"
            url = uri("../producer/build/repo")

            metadataSources {
                mavenPom()
                ignoreGradleMetadataRedirection()
            }
        }
    }
}
```

`mavenPom()` yêu cầu Gradle đọc POM. `ignoreGradleMetadataRedirection()` ngăn marker trong POM chuyển Gradle sang file `.module`; nhờ vậy thí nghiệm thực sự kiểm tra POM-only resolution.

### 6.1. Thử giữ nguyên capability dependency

Chạy lại:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew --refresh-dependencies dependencies --configuration runtimeClasspath
```

Lệnh thứ hai làm mới cache metadata/artifact trước khi so sánh. Nó giúp tránh dùng kết quả resolve đã cache từ lần chạy GMM trước; nó không thay đổi metadata trên repository.

Dự kiến Gradle không thể chọn capability `com.acme.lab:telemetry-kit-json-support:1.0.0` từ POM-derived metadata, vì POM không biểu diễn capability của feature variant như GMM. Kiểm tra lỗi `No matching variant` hoặc thông báo capability tương ứng với phiên bản Gradle đang dùng.

Đây là kết quả mong đợi của thí nghiệm, không phải lỗi publish JAR chính. GAV chính vẫn có thể resolve; phần feature selection bị mất khi consumer chỉ đọc POM.

### 6.2. Bỏ feature request để kiểm tra main component

Tạm bỏ dependency có `requireCapability(...)` trong consumer:

```kotlin
dependencies {
    implementation("com.acme.lab:telemetry-kit:1.0.0")
}
```

Chạy:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
```

Quan sát:

- Main component vẫn resolve được qua POM.
- Commons Lang xuất hiện theo compile semantics.
- Guava xuất hiện theo runtime semantics.
- Jackson của feature JSON không tự động trở thành dependency runtime của main component vì feature được publish như phần tùy chọn.
- Capability riêng của feature không còn để consumer yêu cầu như trong GMM.

Consumer POM-only không thể dùng feature theo đúng cách khai báo capability ở GMM. Muốn dùng feature khi chỉ có POM, consumer phải tự quản lý artifact classifier và dependency cần thiết theo quy ước của producer. Đây là lý do publisher nên giữ `.module` khi thư viện cung cấp feature variants cho Gradle consumer.

Sau thí nghiệm, khôi phục `gradleMetadata()` và dependency capability để kiểm tra lại GMM mode.

## 7. Phần E — Quan sát metadata source mặc định

Trong Maven repository, Gradle thường kiểm tra Gradle Module Metadata và POM. POM được dùng để nhận diện marker; nếu marker cho biết `.module` tồn tại, Gradle sử dụng Gradle Module Metadata.

Cấu hình mặc định có thể dùng cả hai metadata source. Để chứng minh metadata source nào được dùng, không chỉ dựa vào việc POM và JAR cùng tồn tại. Hãy:

1. Mở POM và xác định marker Gradle metadata.
2. Xác nhận file `.module` có cùng GAV trong repository.
3. Chạy consumer với metadata source mặc định (bỏ block `metadataSources`).
4. So sánh dependency graph và capability selection với GMM-only mode.
5. Chạy POM-only mode có `ignoreGradleMetadataRedirection()` và đối chiếu kết quả.
6. Lưu output của các lệnh và trích đoạn metadata làm bằng chứng.

Cấu hình `metadataSources` có thể thay đổi cách Gradle hiểu repository. Không dùng `artifact()` để “chữa” lỗi metadata của thư viện public: chế độ artifact-only suy ra artifact từ tên file mà không có POM/`.module` mô tả dependencies, variants hoặc integrity. Chỉ cân nhắc cho repository nội bộ rất hẹp khi chấp nhận rõ rủi ro đó.

## 8. Phần F — Thí nghiệm lỗi và chẩn đoán

Thực hiện từng tình huống riêng, ghi lại output và khôi phục cấu hình sau mỗi lần thử.

| Tình huống | Thao tác | Kết quả cần quan sát |
| --- | --- | --- |
| Thiếu `.module` | Tạm đổi tên file `.module` trong repo lab khi consumer dùng `gradleMetadata()` | Resolve thất bại vì metadata source bắt buộc không có |
| POM-only | Dùng `mavenPom()` và bỏ capability dependency | Main graph resolve; feature capability không được biểu diễn |
| Sai capability | Đổi `requireCapability` thành tên capability không tồn tại | Variant selection thất bại |
| Sai repository URL | Thay `../producer/build/repo` bằng đường dẫn không tồn tại | Không tìm thấy metadata/artifact |
| Thiếu feature artifact | Tạm đổi tên feature JAR nhưng giữ `.module` | Graph có thể resolve metadata nhưng artifact download thất bại |
| Dependency API sai scope | Chuyển Commons Lang từ `api` sang `implementation` trong producer rồi publish lại version lab mới | Consumer compile không còn nhận dependency qua API variant |
| Metadata cũ trong cache | Publish một version lab mới và so sánh với version đang cache | Phân biệt cache cũ với metadata mới |

Không sửa file trong repository khi Gradle đang resolve. Với tình huống đổi tên file, dừng build, sao lưu tên ban đầu, thực hiện thí nghiệm rồi khôi phục chính xác trước khi chạy lại.

### 8.1. Lệnh hỗ trợ chẩn đoán

```bash
# Xem dependency graph của consumer
./gradlew dependencies --configuration runtimeClasspath

# Xem lý do module/version được chọn và các variant liên quan
./gradlew dependencyInsight --dependency telemetry-kit --configuration runtimeClasspath --all-variants

# Xem variants được producer publish ra
./gradlew outgoingVariants

# Xem log resolve chi tiết hơn
./gradlew --info dependencies --configuration runtimeClasspath

# Làm mới metadata/artifact cache trước khi so sánh lại
./gradlew --refresh-dependencies dependencies --configuration runtimeClasspath
```

`dependencies` cho biết graph đã resolve. `dependencyInsight` giải thích version/selection reason và có thể hiển thị variants. `outgoingVariants` chạy trong producer để xem variants phía publish. `--info` giúp quan sát quá trình resolve; khi chia sẻ log, kiểm tra để không lộ credential hoặc URL nội bộ.

`--refresh-dependencies` làm mới cache nhưng không sửa file `.module` hoặc POM sai trong repository. Nếu metadata sai, sửa producer và publish một version mới thay vì trông đợi refresh cache khắc phục được nội dung server.

## 9. Bảng ghi kết quả thực hành

Điền bảng sau bằng kết quả thực tế của nhóm:

| Kiểm tra | GMM-only | POM-only | Default metadata |
| --- | --- | --- | --- |
| Metadata file được đọc |  |  |  |
| Main component resolve |  |  |  |
| API dependency trên compileClasspath |  |  |  |
| Implementation dependency trên runtimeClasspath |  |  |  |
| Feature capability được chọn |  |  |  |
| Jackson feature dependency được resolve |  |  |  |
| Feature artifact được tải |  |  |  |
| `run` thành công |  |  |  |
| Output/error quan sát được |  |  |  |

**Bằng chứng cần nộp:**

1. Nội dung POM đã publish.
2. Trích đoạn `.module` có variants, attributes, capabilities và dependencies.
3. Output `dependencies` của compileClasspath và runtimeClasspath ở GMM mode.
4. Output `dependencyInsight` của feature capability.
5. Output POM-only mode và lỗi capability selection.
6. Bảng so sánh metadata source và kết luận.

## 10. Câu hỏi đánh giá

1. Vì sao Gradle publish cả POM và `.module` vào Maven repository?
2. Marker trong POM có tác dụng gì với Gradle?
3. Nếu repository chỉ có JAR mà không có POM hoặc `.module`, Gradle có thể dựng đầy đủ transitive dependency graph không?
4. `api` và `implementation` tạo khác biệt gì giữa compileClasspath và runtimeClasspath của consumer?
5. Vì sao feature JSON có capability riêng?
6. Tại sao consumer có thể yêu cầu main component và feature variant của cùng một GAV?
7. GMM biểu diễn capability và variant như thế nào?
8. POM ánh xạ feature variant sang dạng nào và mất thông tin gì?
9. `mavenPom()` kết hợp `ignoreGradleMetadataRedirection()` giúp kiểm tra điều gì?
10. Vì sao POM-only mode có thể resolve main JAR nhưng không chọn được feature capability?
11. `dependencyInsight` và `outgoingVariants` trả lời hai câu hỏi khác nhau nào?
12. `--refresh-dependencies` có giải quyết được `.module` bị publish sai không?

**Đáp án gợi ý:**

| Câu | Đáp án |
| --- | --- |
| 1 | POM giữ khả năng tương thích với Maven và tool khác; `.module` giữ mô hình dependency/variant đầy đủ của Gradle. |
| 2 | Báo Gradle rằng có Gradle Module Metadata và nên đọc `.module` thay vì chỉ dùng POM. |
| 3 | Không có metadata thì Gradle không biết dependencies/variants; artifact-only resolution không thay thế dependency metadata đầy đủ. |
| 4 | `api` được truyền tới compile API của consumer; `implementation` không nằm trên compile API nhưng có ở runtime graph. |
| 5 | Capability định danh feature để consumer yêu cầu đúng phần chức năng. |
| 6 | Hai dependency yêu cầu capability khác nhau nên có thể chọn main variant và feature variant cùng component. |
| 7 | GMM ghi variants, attributes, capabilities, artifacts và dependencies trực tiếp. |
| 8 | POM ánh xạ feature gần đúng thành optional dependencies và artifact classifier; không giữ capability/variant selection đầy đủ. |
| 9 | Buộc Gradle đọc POM, bỏ qua marker chuyển hướng sang `.module`. |
| 10 | POM mô tả main component nhưng không biểu diễn capability riêng của feature theo mô hình GMM. |
| 11 | `dependencyInsight` xem vì sao consumer chọn module/version/variant; `outgoingVariants` xem producer đang xuất bản những variant nào. |
| 12 | Không. Refresh cache chỉ tải lại metadata; producer phải sửa và publish metadata đúng, thường dưới version mới. |

## 11. Checklist hoàn thành bài lab

**Producer**

- [ ] Đã dùng `java-library` và `maven-publish`.
- [ ] Đã khai báo GAV cố định cho thư viện.
- [ ] `api`, `implementation` và feature dependency được đặt đúng configuration.
- [ ] Đã publish vào Maven repository cục bộ.
- [ ] Repository có POM, `.module`, main JAR và feature artifact.
- [ ] Đã đọc marker trong POM và variants trong `.module`.

**Consumer**

- [ ] GMM-only mode resolve được main component.
- [ ] GMM-only mode chọn được feature capability.
- [ ] Compile/runtime dependency graph phù hợp với `api` và `implementation`.
- [ ] POM-only mode đã bỏ chuyển hướng `.module`.
- [ ] Đã ghi nhận giới hạn khi yêu cầu feature capability từ POM.
- [ ] Default metadata mode đã được so sánh.

**Bằng chứng**

- [ ] Có output `dependencies` cho compileClasspath và runtimeClasspath.
- [ ] Có output `dependencyInsight`.
- [ ] Có output `outgoingVariants`.
- [ ] Có POM và `.module` đã publish.
- [ ] Có kết luận về metadata được dùng và thông tin bị mất trong POM-only mode.

## 12. Tài liệu tham khảo chính thức

- [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html): nội dung GMM, marker trong POM, giới hạn mapping và feature variants.
- [Gradle — Supported Metadata Formats](https://docs.gradle.org/current/userguide/supported_metadata_formats.html): POM, `.module`, metadata source và vai trò của metadata trong dependency resolution.
- [Gradle — How to Create Feature Variants for a Library](https://docs.gradle.org/current/userguide/how_to_create_feature_variants_of_a_library.html): đăng ký feature, capability, publish và consume feature variant.
- [Gradle — Variant Selection and Attribute Matching](https://docs.gradle.org/current/userguide/variant_aware_resolution.html): cách consumer attributes được đối chiếu với producer variants.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`, `dependencyInsight` và cách đọc dependency graph.
- [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): tạo MavenPublication, POM và publish vào Maven repository.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): `metadataSources` và ranh giới tin cậy của repository.

Các version, GAV và repository trong bài là ví dụ phục vụ lab. Khi kiểm tra thư viện thật, luôn đối chiếu POM và `.module` đã publish cùng version, metadata source mà consumer sử dụng, variant/attributes được chọn và artifact thực tế đã tải.
