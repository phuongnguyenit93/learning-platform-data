# Áp dụng bộ lọc nội dung để chọn nguồn phụ thuộc phù hợp trong Gradle và Nexus

## 1. Bài toán: dependency đúng tên nhưng được lấy từ sai nơi

Một tổ chức dùng **Sonatype Nexus Repository** để phân phối thư viện nội bộ và cache dependency bên ngoài. Ứng dụng Java xây dựng bằng Gradle cần hai module:

~~~text
com.example.platform:payment-client:2.4.0
org.apache.commons:commons-lang3:3.14.0
~~~

Thư viện `payment-client` do nhóm Platform phát hành lên Maven hosted của tổ chức; `commons-lang3` là dependency công khai được cache từ Maven Central. Nếu Gradle được khai báo cả Nexus nội bộ lẫn một repository công khai nhưng không có quy tắc phân chia, một tọa độ có thể được tìm ở nguồn không mong muốn. Cấu hình này có thể gây ra lỗi 404 khó hiểu, tăng số lần truy vấn, làm build thiếu tính tái lập hoặc mở rộng bề mặt rủi ro **dependency confusion** khi tên package nội bộ bị xuất bản ở nguồn ngoài.

**Repository content filtering** là khả năng của Gradle để giới hạn **những nhóm/module nào được phép tìm ở repository nào**. Khi dùng cùng cấu trúc hosted/proxy/group trong Nexus, bộ lọc giúp thể hiện quy tắc phân giải: package nội bộ đi theo đường được kiểm soát, dependency bên ngoài đi qua proxy đã được duyệt.

Bài thuộc chương **Gradle** trong module vận hành Nexus Repository, tập trung trực tiếp vào **áp dụng bộ lọc nội dung để chọn nguồn phụ thuộc phù hợp**. Kiến thức về Maven hosted/proxy/group, quyền, CI/CD và xử lý sự cố được dùng để kiểm chứng tính đúng đắn của quy tắc phân giải.

Sau khi học, bạn có thể:

1. Hiểu vì sao Gradle cần quy tắc chọn nguồn khi cấu hình nhiều Maven repositories.
2. Phân biệt `content { include.../exclude... }` với `exclusiveContent { ... }`.
3. Viết ví dụ tương đương bằng **Groovy DSL** và **Kotlin DSL**.
4. Đặt bộ lọc trong `dependencyResolutionManagement.repositories` để thống nhất toàn dự án.
5. Sử dụng `mavenContent { releasesOnly()/snapshotsOnly() }` khi tách Maven hosted release/snapshot.
6. Kiểm tra nguồn thực sự được hỏi, kết quả resolve, lỗi xác thực, cache và tác động của cấu hình.
7. Biết giới hạn bảo mật của bộ lọc phía client và trách nhiệm của Nexus RBAC, group, proxy và quy trình publish.

> Các hostname, repository name, groupId và module trong bài là dữ liệu minh họa. Tính năng Gradle thay đổi theo phiên bản; hãy chạy bằng Gradle Wrapper của dự án và kiểm tra cú pháp theo phiên bản đó. Việc dùng bộ lọc không tự xác nhận artifact an toàn hay bảo đảm một endpoint Nexus có đúng quyền.

## 2. Maven repository trong Nexus và danh tính dependency

### 2.1. Repository hosted, proxy và group

Một mô hình Nexus có thể chia như sau:

| Nexus repository | Format / type | Vai trò | Đối tượng sử dụng |
| --- | --- | --- | --- |
| `maven-releases` | maven2 / hosted | Bản Maven release nội bộ | CI publisher ghi; consumer được phép đọc |
| `maven-snapshots` | maven2 / hosted | Bản Maven SNAPSHOT nội bộ | CI phát triển và consumer thử nghiệm |
| `maven-central-proxy` | maven2 / proxy | Cache các module từ Maven Central | Consumer tải phụ thuộc ngoài |
| `maven-internal` | maven2 / group | Tập hợp hosted nội bộ được duyệt | Gradle tìm package của tổ chức |
| `maven-external` | maven2 / group | Tập hợp proxy upstream được duyệt | Gradle tìm dependency bên ngoài |

Đây là một thiết kế **tách nguồn nội bộ và bên ngoài** để minh họa content filters. Tổ chức khác có thể chỉ công bố một `maven-public` group chứa cả hosted và proxy. Khi chỉ có một group, Gradle vẫn khai báo được một URL; nếu yêu cầu **chỉ dẫn nhóm package tới nguồn riêng**, phải có các endpoint thực sự phân biệt nội dung hoặc có ràng buộc phù hợp phía Nexus.

URL Maven của Nexus Repository 3 thường có dạng:

~~~text
https://nexus.example.internal/repository/<repository-name>/
~~~

Với thiết kế minh họa:

~~~text
Internal: https://nexus.example.internal/repository/maven-internal/
External: https://nexus.example.internal/repository/maven-external/
~~~

**Gradle dùng group hoặc hosted để đọc**, còn pipeline publish thường ghi vào đúng hosted như `maven-releases`. Không nhầm `repositories` dành cho resolution với `publishing.repositories` của plugin `maven-publish`.

### 2.2. Bộ lọc dựa trên tọa độ module

Gradle xác định một Maven module chủ yếu bằng:

~~~text
group:name:version
com.example.platform:payment-client:2.4.0
org.apache.commons:commons-lang3:3.14.0
~~~

Các quy tắc repository content phổ biến làm việc trên **group** và **module (group + name)**. Bộ lọc không diễn đạt quyền dựa trên username hay secret; nó xác định repository nào Gradle nên hỏi khi giải quyết tọa độ dependency.

Ví dụ:

~~~text
com.example.platform:*             → Nexus internal
org.apache.commons:*               → Nexus external
com.example.platform:payment-client → Chỉ nguồn nội bộ
~~~

`com.example.platform:*` ở trên là ký hiệu minh họa, **không phải cú pháp Gradle DSL**. Cú pháp thực được trình bày ở các phần sau.

### 2.3. Luồng resolution khi có filter

~~~mermaid
flowchart TD
  G["Gradle cần resolve group:name:version"] --> F{"Nhóm/module thuộc miền nội bộ?"}
  F -->|"Có"| I["Nexus maven-internal"]
  F -->|"Không"| E["Nexus maven-external"]
  I --> H["Maven hosted releases/snapshots"]
  E --> P["Maven proxy upstream"]
  P --> U["Maven Central hoặc upstream được duyệt"]
  H --> A["POM / Gradle metadata / JAR"]
  U --> A
  A --> B["Gradle build và kiểm thử"]
~~~

Sơ đồ thể hiện **chính sách mong muốn**. Việc Gradle thật sự chỉ truy vấn một nguồn cần được kiểm chứng từ cấu hình, thứ tự repository, các bộ lọc khác và log request. Phía Nexus, group member và upstream cần khớp chính sách; filter ở client không thể sửa một Nexus proxy/group đã đưa dữ liệu sai nguồn.

## 3. Khác biệt giữa bộ lọc thông thường và bộ lọc độc quyền

Gradle cung cấp hai cách tiếp cận quan trọng.

| Cơ chế | Cách khai báo | Ý nghĩa | Điều cần ghi nhớ |
| --- | --- | --- | --- |
| **Repository content filter** | `maven { content { includeGroup(...); excludeGroup(...) } }` | Giới hạn module có thể được tìm **trong repository đó** | Không nhất thiết cấm module đó ở các repository khác |
| **Exclusive content filter** | `exclusiveContent { forRepository { ... }; filter { ... } }` | Gắn tập module với repository được chỉ định và loại chúng khỏi các repository khác trong phạm vi được cấu hình | Dùng khi quy tắc phân nguồn cần được thực thi rõ ràng ở tầng Gradle |
| **Maven content filter** | `mavenContent { releasesOnly(); snapshotsOnly() }` | Phân biệt loại Maven version mà repository được dùng để tìm | Bổ trợ cho group/module filter, không phải cơ chế phân quyền |

Giả sử bạn cấu hình chỉ `includeGroup("com.example.platform")` trên `maven-internal` nhưng vẫn có `mavenCentral()` không bị hạn chế. Khi đó internal repository không tìm group khác, **nhưng không có điều gì trong chính include filter đó khẳng định Gradle không được hỏi repository công khai về group nội bộ**.

Nếu yêu cầu là “package nội bộ **chỉ** được tìm trong Nexus internal”, hãy dùng `exclusiveContent` hoặc thiết kế các filter tương ứng trên **mọi** repository được phép và kiểm tra cấu hình cuối cùng.

## 4. Bộ lọc `content` cơ bản với Groovy DSL

Trong một dự án dùng `build.gradle` (Groovy DSL):

~~~groovy
plugins {
    id 'java'
}

repositories {
    maven {
        name = 'nexusInternal'
        url = uri('https://nexus.example.internal/repository/maven-internal/')
        content {
            includeGroup 'com.example.platform'
        }
    }

    maven {
        name = 'nexusExternal'
        url = uri('https://nexus.example.internal/repository/maven-external/')
        content {
            excludeGroup 'com.example.platform'
        }
    }
}

dependencies {
    implementation 'com.example.platform:payment-client:2.4.0'
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
~~~

Ý nghĩa:

- `nexusInternal` chỉ là **tên repository trong Gradle** để dễ chẩn đoán, không cần trùng tên repository Nexus.
- `includeGroup 'com.example.platform'` chỉ cho Gradle hỏi `nexusInternal` về **đúng group** này.
- `excludeGroup 'com.example.platform'` ngăn Gradle hỏi `nexusExternal` về group đó.
- `commons-lang3` thuộc group `org.apache.commons`, nên không được hỏi ở internal; external vẫn là nguồn hợp lệ.
- Cấu hình chỉ phát huy đầy đủ dự kiến khi **không có repository thứ ba** cho phép group nội bộ mà bạn chưa kiểm soát.

Nếu tổ chức có các sub-group như `com.example.platform.auth` hoặc `com.example.platform.api`, `includeGroup 'com.example.platform'` **không tự bao trùm toàn bộ các sub-group**. Mỗi group Maven là một chuỗi định danh độc lập; hãy dùng regex đã được thiết kế cẩn thận hoặc khai báo từng group rõ ràng.

### 4.1. Kotlin DSL tương đương

Trong `build.gradle.kts`:

~~~kotlin
plugins {
    java
}

repositories {
    maven {
        name = "nexusInternal"
        url = uri("https://nexus.example.internal/repository/maven-internal/")
        content {
            includeGroup("com.example.platform")
        }
    }

    maven {
        name = "nexusExternal"
        url = uri("https://nexus.example.internal/repository/maven-external/")
        content {
            excludeGroup("com.example.platform")
        }
    }
}

dependencies {
    implementation("com.example.platform:payment-client:2.4.0")
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
~~~

Groovy DSL cho phép cách viết như `includeGroup '...'`, còn Kotlin DSL cần `includeGroup("...")`. Một cấu hình đúng cú pháp Kotlin vẫn cần endpoint Nexus tồn tại, group members chính xác và quyền đọc phù hợp.

### 4.2. Khi nào dùng `includeModule` và `excludeModule`?

Nếu chỉ một thư viện có nguồn riêng, dùng module-level filter thay vì mở cả group:

~~~groovy
repositories {
    maven {
        url = uri('https://nexus.example.internal/repository/maven-special/')
        content {
            includeModule 'org.example.tools', 'legacy-client'
        }
    }
    maven {
        url = uri('https://nexus.example.internal/repository/maven-external/')
        content {
            excludeModule 'org.example.tools', 'legacy-client'
        }
    }
}
~~~

Đoạn này phù hợp nếu `org.example.tools:legacy-client` thật sự nằm ở `maven-special`; những module khác trong group `org.example.tools` có thể tiếp tục lấy từ external. Với nhiều module cần cùng quy tắc, filter theo group thường dễ bảo trì hơn một danh sách `includeModule` rất dài.

## 5. Group pattern và biểu thức chính quy

Các API Gradle thường dùng:

| Hàm | Chọn theo | Ví dụ |
| --- | --- | --- |
| `includeGroup(...)` | Group chính xác | `com.example.platform` |
| `excludeGroup(...)` | Group chính xác | `org.legacy` |
| `includeGroupByRegex(...)` | Group khớp biểu thức chính quy | Group `com.example.platform` và các sub-group |
| `excludeGroupByRegex(...)` | Loại group theo regex | Loại toàn bộ miền package nội bộ khỏi external |
| `includeModule(group, name)` | Module chính xác | `com.example.platform:payment-client` |
| `excludeModule(group, name)` | Module chính xác | Không tìm một module ở nguồn này |

Ngoài ra Gradle có các bộ lọc nâng cao theo module regex; nhưng với phần lớn tổ chức, group và module chính xác đã đủ. Chỉ dùng regex khi namespace có quy ước rõ ràng, vì regex quá rộng có thể chặn package hợp lệ hoặc vô tình coi package bên thứ ba là nội bộ.

### 5.1. Regex cho group nội bộ và các sub-group

Ta muốn bao gồm:

~~~text
com.example.platform
com.example.platform.auth
com.example.platform.api
~~~

và không bao gồm:

~~~text
com.example.platformish
com.example.partner
org.example.platform
~~~

Với **Kotlin raw string** (ba dấu nháy), cấu hình là:

~~~kotlin
repositories {
    maven {
        url = uri("https://nexus.example.internal/repository/maven-internal/")
        content {
            includeGroupByRegex("""com\.example\.platform(\..*)?""")
        }
    }
}
~~~

Trong **Groovy single-quoted string**, phải escape dấu `\` của regex:

~~~groovy
repositories {
    maven {
        url = uri('https://nexus.example.internal/repository/maven-internal/')
        content {
            includeGroupByRegex 'com\\.example\\.platform(\\..*)?'
        }
    }
}
~~~

Biểu thức `com\.example\.platform(\..*)?` có nghĩa: ba phần tên cố định, rồi có thể là dấu chấm và hậu tố. Khi viết chuỗi regex, cần phân biệt **escaping của ngôn ngữ DSL** và **escaping của regex**. Một dấu chấm không escape trong regex có thể khớp ký tự bất kỳ.

### 5.2. Kiểm tra filter theo bảng quyết định

| Group | Khớp regex nội bộ? | Nguồn dự kiến |
| --- | --- | --- |
| `com.example.platform` | Có | Internal |
| `com.example.platform.api` | Có | Internal |
| `com.example.platform.auth` | Có | Internal |
| `com.example.platformish` | Không | External, nếu được duyệt |
| `org.apache.commons` | Không | External |
| `com.example.partner` | Không | External hoặc nguồn đối tác riêng theo chính sách |

Không định nghĩa `com.example.*` là “tất cả đều nội bộ” chỉ vì có cùng prefix. Ranh giới trách nhiệm có thể khác nhau giữa package thuộc công ty và package/namespace của đối tác.

### 5.3. Kết hợp include và exclude

Đôi khi một repo chứa phần lớn group nhưng phải loại một module legacy. Khi đó cần hiểu semantics: các hàm include/exclude xác định nội dung được phép truy cập tại repo; nếu logic trở nên dài và nhiều ngoại lệ, hãy đơn giản hóa thiết kế nguồn hoặc chia repo/group có chủ đích. Tránh viết hàng chục quy tắc chồng chéo rồi coi kết quả là trực giác; lập **bảng kiểm thử group/module** để xác nhận từng đường resolve.

## 6. `exclusiveContent`: buộc module nội bộ chỉ đến một nguồn

Khi chính sách yêu cầu “mọi module trong namespace `com.example.platform` chỉ được hỏi ở nguồn nội bộ”, `exclusiveContent` biểu diễn quy tắc này rõ hơn so với chỉ viết `includeGroup` ở một repo.

### 6.1. Groovy DSL

~~~groovy
repositories {
    exclusiveContent {
        forRepository {
            maven {
                name = 'nexusInternal'
                url = uri('https://nexus.example.internal/repository/maven-internal/')
            }
        }
        filter {
            includeGroup 'com.example.platform'
        }
    }

    maven {
        name = 'nexusExternal'
        url = uri('https://nexus.example.internal/repository/maven-external/')
    }
}
~~~

Theo mô hình này:

- `com.example.platform:payment-client` được phân giải bằng **Nexus internal**.
- Module bên ngoài như `org.apache.commons:commons-lang3` được tìm ở **Nexus external**.
- Exclusive rule có tác dụng **loại module khớp filter khỏi các repository khác** trong tập cấu hình liên quan, nên một bản giả mạo xuất hiện ở external không được dùng làm fallback cho tọa độ nội bộ.

### 6.2. Kotlin DSL

~~~kotlin
repositories {
    exclusiveContent {
        forRepository {
            maven {
                name = "nexusInternal"
                url = uri("https://nexus.example.internal/repository/maven-internal/")
            }
        }
        filter {
            includeGroup("com.example.platform")
        }
    }

    maven {
        name = "nexusExternal"
        url = uri("https://nexus.example.internal/repository/maven-external/")
    }
}
~~~

Có thể thay `includeGroup` bằng `includeGroupByRegex` nếu nhóm internal có sub-group thực tế. Khi muốn một tập **nhiều repository** (ví dụ hosted release và snapshot) đều thuộc vùng exclusive, Gradle cũng hỗ trợ mô hình khai báo tập repo phù hợp trong `exclusiveContent`; phải áp dụng theo API của phiên bản Gradle và giữ quy tắc không chồng lấn mơ hồ.

### 6.3. Vì sao “fail closed” đôi khi là đúng?

Giả sử `payment-client:2.4.0` chưa được publish lên `maven-internal`, nhưng một artifact trùng tọa độ vô tình tồn tại trên proxy/upstream.

- Với một cấu hình thiếu giới hạn, Gradle có thể có cơ hội tìm artifact ở nguồn công khai, tùy những repository đã khai báo và hành vi resolution.
- Với `exclusiveContent`, Gradle **chỉ tìm trong nguồn được chọn**; nếu nguồn internal thiếu, build báo lỗi.

Build thất bại trong trường hợp này là hành vi **có chủ đích** vì giúp không âm thầm đổi nguồn. Khi gặp lỗi, cần điều tra CI publish, quyền, URL hosted/group và metadata; không bỏ exclusive filter chỉ để “cho build chạy”.

### 6.4. Exclusive filter không tự bảo đảm an toàn tuyệt đối

Bộ lọc phía client không ngăn:

- Một pipeline khác dùng Gradle settings riêng không tuân theo quy tắc.
- Một Nexus group nội bộ bị cấu hình sai và chứa upstream không đáng tin cậy.
- Tài khoản publisher bị lộ có thể đưa artifact sai vào hosted nội bộ.
- Artifact bị thay byte do policy redeploy hoặc thao tác quản trị.
- Dependency độc hại ở chính repository được phép.

Vì vậy cần kết hợp Gradle filtering với **Nexus RBAC, upstream allowlist, group member review, release bất biến, checksum/dependency verification, vulnerability scanning và nguồn gốc build**. Chính sách ở hai tầng giúp rút ngắn con đường đến nguồn package đúng, nhưng mỗi tầng phải được kiểm chứng riêng.

## 7. `mavenContent`: phân chia Release và Snapshot

Gradle có bộ lọc đặc thù cho Maven repository, gồm:

~~~groovy
maven {
    url = uri('https://nexus.example.internal/repository/maven-releases/')
    mavenContent {
        releasesOnly()
    }
}
~~~

Đây là cơ chế chỉ tìm **release versions** ở repository này. Với snapshot:

~~~groovy
maven {
    url = uri('https://nexus.example.internal/repository/maven-snapshots/')
    mavenContent {
        snapshotsOnly()
    }
}
~~~

Nó bổ trợ cho **Maven Version policy** phía Nexus. Nếu Nexus hosted `maven-releases` đã đặt `Release` và `Disable redeploy`, Gradle vẫn nên biết endpoint này được chọn cho loại version nào trong cấu hình nhiều repo, để tránh request không cần thiết.

### 7.1. Ví dụ kết hợp với group filter

~~~groovy
repositories {
    maven {
        name = 'nexusInternalReleases'
        url = uri('https://nexus.example.internal/repository/maven-releases/')
        content {
            includeGroup 'com.example.platform'
        }
        mavenContent {
            releasesOnly()
        }
    }

    maven {
        name = 'nexusInternalSnapshots'
        url = uri('https://nexus.example.internal/repository/maven-snapshots/')
        content {
            includeGroup 'com.example.platform'
        }
        mavenContent {
            snapshotsOnly()
        }
    }

    maven {
        name = 'nexusExternal'
        url = uri('https://nexus.example.internal/repository/maven-external/')
        content {
            excludeGroup 'com.example.platform'
        }
    }
}
~~~

Cấu hình này áp dụng khi **nhóm nội bộ dùng chính xác groupId `com.example.platform`**. Nếu có sub-group thì mở rộng filter một cách có kiểm soát; nếu có thêm các repository khác ngoài đoạn trên thì cần rà soát chúng.

**Giới hạn:** `releasesOnly()` và `snapshotsOnly()` nói về loại version của **Maven metadata**, không phải quy tắc release branch trong Git. Ví dụ `2.4.0-rc1` không có hậu tố `-SNAPSHOT`, nên được coi là release theo phân loại Maven thông thường dù tổ chức gọi đó là prerelease. Một tổ chức cần cấm prerelease phải bổ sung quy tắc version ở CI/publishing.

### 7.2. Tại sao không mặc định tách repo theo mọi môi trường?

Nếu build được kiểm thử trên staging rồi triển khai production, thường nên triển khai **cùng một release artifact bất biến**. Tách riêng release hosted theo `dev/staging/prod` chỉ để khác tên môi trường có thể tạo bước copy/rebuild dễ gây lệch byte. Chỉ tách repo khi chính sách trust, quyền, vòng đời, upstream hoặc ranh giới quản trị thật sự yêu cầu.

## 8. Đưa quy tắc vào `settings.gradle` để kiểm soát toàn dự án

Dự án nhiều module nên khai báo repository **tập trung** trong Gradle settings thay vì từng module tự chọn nguồn. Ví dụ với Gradle phiên bản hỗ trợ `dependencyResolutionManagement` và `RepositoriesMode`.

### 8.1. Groovy DSL: `settings.gradle`

~~~groovy
import org.gradle.api.initialization.resolve.RepositoriesMode

rootProject.name = 'payments-service'

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = 'nexusInternal'
                    url = uri('https://nexus.example.internal/repository/maven-internal/')
                }
            }
            filter {
                includeGroup 'com.example.platform'
            }
        }

        maven {
            name = 'nexusExternal'
            url = uri('https://nexus.example.internal/repository/maven-external/')
        }
    }
}
~~~

Khi `FAIL_ON_PROJECT_REPOS` có hiệu lực, Gradle không cho các project tùy tiện thêm repository trong `build.gradle`. Đây là một cách giúp policy của nhóm hạ tầng được áp dụng nhất quán trong multi-project build. Với project đang có plugin tạo repository động hoặc init scripts tùy biến, cần kiểm tra tác động trước khi bật chế độ này.

### 8.2. Kotlin DSL: `settings.gradle.kts`

~~~kotlin
import org.gradle.api.initialization.resolve.RepositoriesMode

rootProject.name = "payments-service"

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = "nexusInternal"
                    url = uri("https://nexus.example.internal/repository/maven-internal/")
                }
            }
            filter {
                includeGroup("com.example.platform")
            }
        }

        maven {
            name = "nexusExternal"
            url = uri("https://nexus.example.internal/repository/maven-external/")
        }
    }
}
~~~

Tệp `build.gradle.kts` của module chỉ cần:

~~~kotlin
plugins {
    java
}

dependencies {
    implementation("com.example.platform:payment-client:2.4.0")
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
~~~

Để áp dụng cho `com.example.platform.api` và các group con, thay filter `includeGroup("com.example.platform")` bằng filter regex hoặc nhiều `includeGroup` đã kiểm thử.

### 8.3. Khi không thể bật FAIL_ON_PROJECT_REPOS ngay

Trong dự án cũ, nhiều module có thể có `repositories { mavenCentral() }`, `mavenLocal()` hoặc plugin tự thêm repository. Nếu bật `FAIL_ON_PROJECT_REPOS` dẫn đến lỗi cấu hình, hãy rà soát từng nơi khai báo, chuẩn hóa lại rồi triển khai theo đợt. Có thể dùng `PREFER_SETTINGS` tùy mục tiêu chuyển đổi, nhưng cần hiểu mức độ thực thi mong muốn và kiểm tra log: ưu tiên repository trong settings không thay thế hoàn toàn việc review build logic hoặc plugin sources.

**Mục tiêu cuối:** cấu hình nguồn phụ thuộc là một hợp đồng được quản lý tập trung, có thể kiểm tra trong review và CI, tránh trường hợp developer âm thầm lấy một package ở nguồn khác vì máy cá nhân có cấu hình riêng.

## 9. Plugin resolution, buildscript và publishing là những phạm vi khác

Một trong những lỗi phổ biến là tạo filter cho project dependencies rồi cho rằng **mọi** hoạt động tải của Gradle đã bị hạn chế.

| Phạm vi | Vị trí cấu hình | Nội dung |
| --- | --- | --- |
| **Project dependencies** | `dependencyResolutionManagement.repositories` hoặc project `repositories` | JAR, POM và module dependencies của ứng dụng |
| **Plugin DSL** | `pluginManagement.repositories` trong settings | Plugin marker và implementation artifacts cho `plugins { ... }` |
| **Legacy buildscript classpath** | `buildscript.repositories` | Dependencies của buildscript/plugin theo cách cũ |
| **Publishing** | `publishing.repositories` khi dùng `maven-publish` | Đích **upload** artifact, thường là Nexus hosted |
| **Included builds/init scripts** | Cấu hình của từng included build hoặc init script | Có thể mở thêm đường resolve theo mô hình build |

Một filter trong `dependencyResolutionManagement` không tự động kiểm soát plugin portal hoặc repository của `buildscript`. Nếu tổ chức yêu cầu **mọi đường tải phải đi qua Nexus**, cần audit các nguồn này riêng, thiết lập ranh giới phù hợp và kiểm tra request thực tế.

### 9.1. Ví dụ `pluginManagement` có chủ đích

Trong `settings.gradle.kts`:

~~~kotlin
pluginManagement {
    repositories {
        maven {
            name = "nexusPluginMirror"
            url = uri("https://nexus.example.internal/repository/maven-gradle-plugins/")
        }
    }
}
~~~

Endpoint `maven-gradle-plugins` là **ví dụ Maven group/proxy do tổ chức tạo** để phục vụ plugin marker và implementation dependencies; nó không có sẵn trong mọi Nexus. Phải kiểm tra một plugin cụ thể có thể resolve được qua đây trước khi loại bỏ Gradle Plugin Portal khỏi cấu hình.

Nếu áp dụng `content` filter tại plugin repository, cần hiểu **group của plugin marker có thể khác group của implementation artifact**. Filter quá hẹp có thể làm plugin báo không tìm thấy mặc dù JAR plugin đã có trên Nexus.

### 9.2. Bộ lọc không thay thế publish policy

Nếu một thư viện nội bộ phải được phát hành lên `maven-releases`, CI dùng một khối publishing riêng:

~~~kotlin
plugins {
    `maven-publish`
}

publishing {
    repositories {
        maven {
            name = "nexusReleasePublish"
            url = uri("https://nexus.example.internal/repository/maven-releases/")
        }
    }
}
~~~

Đoạn trên **chỉ minh họa URL đích**, còn muốn publish thành công phải khai báo `publications`, credentials an toàn và quyền ghi phù hợp. Bộ lọc `content` trên repository resolve không tự chuyển hướng `publish`. Nexus hosted release nên có chính sách ngăn ghi đè version, trong khi snapshot thường được quản lý theo vòng đời khác.

## 10. Credentials, RBAC và điều kiện bảo mật

Filter chọn nguồn trên phía Gradle, còn **Nexus RBAC** quyết định người dùng được đọc/ghi những gì ở server.

Khi Nexus internal và external yêu cầu xác thực, ví dụ Kotlin DSL:

~~~kotlin
dependencyResolutionManagement {
    repositories {
        maven {
            name = "nexusInternal"
            url = uri("https://nexus.example.internal/repository/maven-internal/")
            content {
                includeGroup("com.example.platform")
            }
            credentials {
                username = providers.environmentVariable("NEXUS_READ_USER").orNull
                password = providers.environmentVariable("NEXUS_READ_PASSWORD").orNull
            }
        }
    }
}
~~~

Chú ý:

- Biến `NEXUS_READ_USER` và `NEXUS_READ_PASSWORD` được cấp từ CI secret manager hoặc cấu hình máy developer có bảo vệ.
- Không lưu token/password thật trong Git, sample code, pipeline log hoặc output debug.
- Nếu cần nội bộ và external dùng quyền khác nhau, nên dùng **hai danh tính/quyền riêng**, và ghi rõ endpoint nào dùng secret nào.
- Consumer chỉ cần quyền đọc; pipeline publish phải có quyền ghi đúng hosted, không dùng chung tài khoản admin.
- Gặp HTTP `401`/`403` phải kiểm tra authentication/authorization, **không bỏ filter** để chuyển sang nguồn khác.

Một filter chỉ hoạt động với một URL Nexus nếu repository đó cho phép request hợp lệ. Nếu Nexus group chứa member không nên công bố hoặc upstream bị cấu hình sai, phải sửa **group/proxy/RBAC tại Nexus**, không chỉ thêm filter trên một dự án Gradle.

### 10.1. Tình huống dependency confusion

Giả sử có package nội bộ:

~~~text
com.example.platform:payment-client:2.4.0
~~~

và một upstream không đáng tin cậy cũng trả lời cùng tọa độ. Exclusive filter ở Gradle giúp chỉ hỏi **Nexus internal endpoint**. Tuy nhiên, nếu `maven-internal` vô tình chứa chính proxy upstream đó, quy tắc client vẫn có thể trả về package từ nguồn không mong muốn. Cần xác minh **group members không bao gồm nguồn ngoài** khi đó là yêu cầu của trust boundary.

Các biện pháp bổ sung: kiểm soát namespace/publisher, version bất biến, khóa dependency phù hợp, kiểm tra hash/chữ ký/SBOM nếu cần, phân quyền tối thiểu và giám sát thay đổi cấu hình repo. Không khẳng định một regex bảo vệ được toàn bộ chuỗi cung ứng phần mềm.

## 11. Thử nghiệm có thể chứng minh bộ lọc hoạt động

### 11.1. Trước khi chạy Gradle

Chuẩn bị một Nexus lab có thể đọc từ runner:

~~~text
maven-internal (group):
  - maven-releases (hosted)
  - maven-snapshots (hosted, nếu cần)

maven-external (group):
  - maven-central-proxy (proxy)
~~~

Cần một package nội bộ **đã tồn tại**, ví dụ `com.example.platform:payment-client:2.4.0`, và một dependency bên ngoài như `org.apache.commons:commons-lang3:3.14.0`. Nếu module nội bộ là dữ liệu minh họa chưa từng publish, phải thay bằng module thật trong lab; nếu không, bài thử sẽ thất bại vì package không có, không phải vì filter sai.

Đảm bảo runner có kết nối HTTPS, chứng chỉ được tin cậy, quyền đọc theo chính sách và Gradle Wrapper thích hợp.

### 11.2. Chạy dependency report

Với Java plugin:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency payment-client --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
~~~

Trên Windows, dùng `gradlew.bat`. Kết quả `dependencyInsight` cho biết **module/version và lý do lựa chọn** trong dependency graph; nó **không nhất thiết chứng minh URL HTTP đã được dùng**, nhất là khi Gradle đã có cache local.

### 11.3. Quan sát request thực tế

Trong môi trường thử nghiệm có cache client phù hợp, chạy:

~~~bash
./gradlew --info dependencies --configuration runtimeClasspath
~~~

`--info` có thể giúp phân tích nhưng không bảo đảm hiển thị toàn bộ URL ở mọi bản Gradle. Để chắc chắn, đối chiếu **Nexus access log hoặc reverse proxy log** ở cùng thời điểm. Thông tin cần có:

| Module | Repository phải được hỏi | Repository không được hỏi |
| --- | --- | --- |
| `com.example.platform:payment-client` | `maven-internal` | `maven-external` |
| `org.apache.commons:commons-lang3` | `maven-external` | `maven-internal` nếu include filter chỉ dành cho nội bộ |

Nếu Gradle cache đã có nội dung hợp lệ, có thể không có HTTP request mới. Tránh kết luận filter chưa chạy chỉ vì log Nexus yên lặng; cần xác định **cache client** có tham gia hay không.

### 11.4. Phép thử âm tính kiểm chứng “đúng nguồn”

Một thử nghiệm có kiểm soát trên môi trường lab:

1. Tạo hoặc chọn module nội bộ không tồn tại trong `maven-internal`.
2. Xác minh Gradle đã áp dụng exclusive rule cho group của module.
3. Chạy resolution và ghi rõ lỗi **không tìm thấy** từ nguồn nội bộ.
4. Kiểm tra log để xác nhận **không có truy vấn module đó** tới `maven-external`.
5. Không tự bổ sung repo công khai như `mavenCentral()` để sửa lỗi giả lập.

Đây là bằng chứng có giá trị hơn việc chỉ thấy một build thành công: quy tắc lựa chọn nguồn phải **chặn được fallback sai**.

### 11.5. Cách thử regex và sub-group

Tạo bảng các tọa độ mang tính dự kiến:

| Input group | Kết quả mong muốn |
| --- | --- |
| `com.example.platform` | Internal |
| `com.example.platform.auth` | Internal khi dùng regex bao gồm sub-group |
| `com.example.platformish` | Không bị xem là internal |
| `org.apache.commons` | External |
| `com.example.partner` | Chọn theo quy tắc đối tác, không mặc định internal |

Các nhóm có dấu chấm cần được escape đúng trong regex. Khi một nhóm mới được bổ sung, nên cập nhật **bảng chính sách và phép thử** trước khi thêm `includeGroupByRegex` hoặc sửa danh sách group.

## 12. Cache và metadata: nguyên nhân thường làm phép thử gây hiểu nhầm

Gradle có **dependency cache trên máy client**; Nexus proxy có **cache upstream trên server**. Chúng hoạt động độc lập.

~~~text
Gradle cache hit:
  Gradle sử dụng artifact sẵn có, có thể không gọi Nexus

Gradle cache miss + Nexus proxy hit:
  Gradle → Nexus maven-external → cache proxy → Gradle

Gradle cache miss + Nexus proxy miss:
  Gradle → Nexus maven-external → upstream → cache → Gradle
~~~

Điều này có ba hệ quả:

- Nếu một cấu hình filter vừa thay đổi nhưng Gradle vẫn dùng module đã cache, không thể dựa vào một lần build thành công để chứng minh routing.
- `--refresh-dependencies` yêu cầu Gradle kiểm tra lại trạng thái metadata/artifact theo cơ chế cache, **không bảo đảm tải lại mọi JAR**.
- Nếu Nexus proxy đã lưu metadata lỗi hoặc upstream không phản hồi, refresh phía client không tự sửa được vấn đề phía server.

Có thể dùng:

~~~bash
./gradlew --refresh-dependencies dependencies --configuration runtimeClasspath
~~~

trên môi trường test khi cần. Không xóa hàng loạt Gradle cache hoặc Nexus blob store trong production để “làm sạch” thử nghiệm; nên dùng runner sạch hoặc artifact/version thử nghiệm đã kiểm soát.

### 12.1. Snapshot và phiên bản động

Dependency `1.5.0-SNAPSHOT` có thể thay đổi theo metadata và chính sách cache; dependency như `1.+` cũng có thể trỏ tới version mới theo thời gian. **Content filters chọn repository**, chúng **không khóa version** và không bảo đảm byte không đổi.

Nếu cần build tái lập, pin version cụ thể, dùng dependency locking/verification theo khả năng Gradle và ban hành chính sách release bất biến tại Nexus. Với snapshot, cân nhắc retention và cách ghi CI run/timestamped snapshot để biết bản nào đã được kiểm thử.

## 13. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Giả thuyết ưu tiên | Bước điều tra |
| --- | --- | --- |
| Module nội bộ báo không tìm thấy | Include filter chưa bao gồm group/sub-group, hoặc internal repo thiếu artifact | Kiểm tra tọa độ, regex, Browse Nexus và log truy vấn |
| Module ngoài bị hỏi ở internal | Filter rộng hoặc thêm repository khác không lọc | Kiểm tra repository list và content rules |
| Module nội bộ lại được lấy từ external | Chỉ dùng include filter một chiều, hoặc cấu hình repo/logic khác | Dùng exclusiveContent, rà soát settings/plugin/buildscript |
| Chỉ sub-group `com.example.platform.api` lỗi | `includeGroup` chỉ khớp group chính xác | Sửa `includeGroupByRegex` theo phạm vi đã duyệt |
| Gradle báo 401 | Thiếu/sai credential hoặc auth config | Kiểm tra secret, URL, Nexus auth realm |
| Gradle báo 403 | Thiếu read privilege | Kiểm tra role và quyền repo group/member |
| Gradle báo 404 | Artifact không tồn tại trong nguồn được phép hoặc sai URL | Kiểm tra tọa độ/version, hosted/proxy/group, filter |
| Plugin không tìm thấy dù project dependency được | Plugin resolution dùng repository khác | Xem `pluginManagement.repositories` và plugin marker |
| Bật `FAIL_ON_PROJECT_REPOS` làm build lỗi | Module/plugin vẫn thêm repository vào project | Chuẩn hóa repo của từng module hoặc build logic |
| Build trên máy A được, CI runner thất bại | Cache local, init script, credentials hoặc settings khác nhau | So cấu hình thực, chạy trên runner đại diện |
| Lỗi chỉ xuất hiện với SNAPSHOT | Repository/version filter, cache metadata hoặc policy hosted | Kiểm tra `snapshotsOnly()`, metadata và version |
| Build chậm hơn sau khi thêm nhiều repo | Quá nhiều request, thứ tự repo, proxy miss hoặc latency | Đếm request, đo TTFB và kiểm tra nguồn đúng |
| Cùng tọa độ nhưng checksum khác | Trùng nguồn package, redeploy hoặc nguồn/cache khác nhau | Dừng phát hành, đối chiếu nội dung và provenance |

Không suy đoán nguyên nhân chỉ từ một HTTP status. Một response `404` sau khi bật exclusive filter có thể có nghĩa **Gradle đã tuân thủ đúng policy nhưng package chưa được publish lên internal**. Trong trường hợp đó, cách khắc phục là đưa artifact vào nguồn được phép theo quy trình, không phải nới filter tùy tiện.

### 13.1. Mẫu điều tra cụ thể

**Triệu chứng:** `com.example.platform.auth:token-client:1.2.0` có trên `maven-internal`, nhưng Gradle không resolve được.

Đi theo thứ tự:

1. Xác nhận groupId chính xác là `com.example.platform.auth`, không phải `com.example.platform`.
2. Xem content filter đang dùng `includeGroup("com.example.platform")` hay regex bao gồm sub-group.
3. Kiểm tra Gradle settings và project build files, không để một bộ lọc khác loại group này.
4. Kiểm tra Nexus internal group có chứa hosted thực sự lưu `token-client:1.2.0`.
5. Thử bằng tài khoản read-only từ runner, đối chiếu 401/403/404 cùng log.
6. Sửa filter có chủ đích, chạy lại một lượt resolution và xác minh không phát sinh request tới external.

Một thay đổi nhỏ từ `includeGroup` sang regex chưa đủ nếu đường group Nexus không chứa module, hoặc CI không có quyền đọc.

## 14. Tích hợp content filtering vào vận hành Nexus và CI/CD

Bộ lọc phía Gradle phải được coi là một phần của **quy ước hợp đồng dùng repository**, cùng với tên kho, URL, owner và quyền.

### 14.1. Repository catalog nên ghi gì?

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| Source role | Internal / External / Partner | Làm rõ ranh giới tin cậy |
| Nexus endpoint | `/repository/maven-internal/` | URL Gradle phải dùng |
| Format/type | `maven2/group` | Tránh khai báo nhầm npm/Docker |
| Allowed group/module | `com.example.platform` và sub-group đã duyệt | Chính sách content filter |
| Group members | Hosted releases/snapshots | Hiểu source thực phía Nexus |
| Upstream | Maven Central hoặc partner registry | Kiểm soát proxy |
| Producer owner | Platform Libraries | Chịu trách nhiệm nội dung package |
| Repository/operator owner | Platform Infrastructure | Cấu hình, quyền, giám sát |
| Consumer permissions | CI/developer read role | Không cấp quyền upload không cần thiết |
| Retention | Release dài hạn, snapshot theo vòng đời | Tránh 404 do dọn nội dung đang dùng |
| Review/expiry | Ngày kiểm tra và owner | Phát hiện nguồn cũ hoặc filter lỗi thời |

### 14.2. Quy trình thay đổi rule

1. **Xác định nhu cầu:** group hoặc module mới thuộc internal, external hay nguồn đối tác?
2. **Duyệt ownership:** ai phát hành, ai tiêu thụ, ai quản lý policy, nhóm nào được đọc?
3. **Kiểm tra Nexus:** hosted/proxy/group đúng format, member, upstream và quyền.
4. **Sửa Gradle settings có review:** bổ sung group/module filter hoặc exclusive rule phù hợp.
5. **Kiểm tra dương tính:** module đúng nguồn được tải thành công.
6. **Kiểm tra âm tính:** module thuộc nguồn nội bộ không bị truy vấn sang external.
7. **Quan sát hiệu năng:** số request, cache hit/miss, lỗi, p95 thời gian resolve.
8. **Rollout qua CI template:** áp dụng đồng nhất cho các team và ghi thay đổi trong catalog.

Không nên dùng **một regex toàn công ty cực rộng** nếu một số namespace thuộc nhà cung cấp hoặc nhóm đối tác. Khi scope rõ, filter đúng sẽ giúp việc support và điều tra sự cố nhanh hơn.

### 14.3. Những lớp bảo vệ bổ sung

- **Nexus hosted release**: quy định bất biến version và quyền CI publisher tối thiểu.
- **Nexus group**: chỉ chứa các member thuộc phạm vi tin cậy mong muốn.
- **Proxy**: cấu hình upstream đúng registry được duyệt, giám sát lỗi và cache.
- **Gradle client**: dùng Gradle Wrapper và settings chuẩn; hạn chế repository ngoài dự kiến.
- **Provenance/integrity**: dependency locking/verification, checksum/chữ ký nếu có, kết quả kiểm thử và nguồn build.
- **Backup/restore**: có thể khôi phục metadata, blob store và đường đọc ổn định; tránh đánh mất artifact đang phục vụ build.
- **Logging**: quan sát chính xác URL/source mà client truy vấn, tránh ghi credentials vào log.

Dùng Gradle content filtering tạo **một lớp điều phối nguồn**; nó không thay thế chính sách bảo mật, retention hoặc sao lưu của dịch vụ Nexus.

## 15. Bài thực hành: tách nguồn package nội bộ và công khai

### 15.1. Bối cảnh

Nexus lab có các kho:

~~~text
maven-releases (hosted)
maven-snapshots (hosted)
maven-central-proxy (proxy)
maven-internal (group: releases + snapshots)
maven-external (group: central-proxy)
~~~

Nhóm Platform đã publish `com.example.platform:payment-client:2.4.0`. Dự án Gradle còn dùng `org.apache.commons:commons-lang3:3.14.0`. Nhóm muốn mỗi dependency **chỉ tới đúng nguồn**, và muốn mọi module Java trong cùng project dùng một quy tắc nhất quán.

### 15.2. Yêu cầu

1. Khai báo `dependencyResolutionManagement` trong `settings.gradle` hoặc `settings.gradle.kts`.
2. Dùng `exclusiveContent` để `com.example.platform` chỉ được tìm ở `maven-internal`.
3. Đặt `maven-external` làm nguồn cho các dependency khác, không thêm `mavenCentral()` trực tiếp.
4. Đổi policy để nhận thêm `com.example.platform.auth` mà không vô tình nhận `com.example.platformish`.
5. Nếu dùng hosted release/snapshot riêng, chứng minh `mavenContent { releasesOnly()/snapshotsOnly() }` đưa từng version tới endpoint phù hợp.
6. Chạy dependency report và xem Nexus/reverse proxy access log để xác nhận đường đọc thật.
7. Thử tình huống module nội bộ chưa publish: build phải dừng tại nguồn internal thay vì tự fallback ra external.
8. Ghi giải thích vì sao một build với cache Gradle có thể không tạo request đến Nexus.
9. Trình bày điểm khác biệt giữa project dependencies, plugin resolution và publishing endpoint.
10. Lập bản ghi policy ngắn gồm URL, group pattern, owner, quyền và quy trình sửa rule.

### 15.3. Một lời giải tham khảo bằng Kotlin DSL

Trong `settings.gradle.kts`:

~~~kotlin
import org.gradle.api.initialization.resolve.RepositoriesMode

rootProject.name = "nexus-filter-lab"

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = "nexusInternal"
                    url = uri("https://nexus.example.internal/repository/maven-internal/")
                }
            }
            filter {
                includeGroupByRegex("""com\.example\.platform(\..*)?""")
            }
        }

        maven {
            name = "nexusExternal"
            url = uri("https://nexus.example.internal/repository/maven-external/")
        }
    }
}
~~~

Trong `build.gradle.kts`:

~~~kotlin
plugins {
    java
}

dependencies {
    implementation("com.example.platform:payment-client:2.4.0")
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
~~~

Đây là **bản cấu hình minh họa**; để chạy được cần artifact nội bộ đã tồn tại, version Gradle tương thích, quyền đọc nếu cần, chứng chỉ TLS hợp lệ và dự án Java có cấu trúc phù hợp.

### 15.4. Ma trận bằng chứng nghiệm thu

| Kiểm tra | Kỳ vọng | Bằng chứng |
| --- | --- | --- |
| Gradle settings load | Không lỗi cấu hình DSL | Gradle Wrapper chạy task |
| Internal group | Module `payment-client` đi qua `maven-internal` | Nexus/access log và dependency report |
| External group | `commons-lang3` đi qua `maven-external` | Nexus/access log |
| Sub-group nội bộ | `com.example.platform.auth` được chọn đúng nguồn | Test module hợp lệ hoặc log request |
| Negative group pattern | `com.example.platformish` không bị coi là internal | Kết quả filter trên module thử nghiệm |
| Exclusive fallback | Module nội bộ thiếu không bị tìm ở external | Negative test và log |
| Centralized repositories | Không có repo tự phát sinh từ `build.gradle` | `FAIL_ON_PROJECT_REPOS`, review cấu hình |
| Read credentials | Consumer không cần quyền publish | Role/privilege và thử nghiệm |
| Plugin source | Plugin resolution được kiểm tra riêng | `pluginManagement` và log |
| Gradle/Nexus cache | Biết vì sao request có/không xuất hiện | Môi trường thử và timestamp |
| Khả năng tái lập | Version được pin/lock theo yêu cầu | Dependency graph, lock/verification data |

### 15.5. Câu hỏi tự đánh giá

1. `includeGroup("com.example.platform")` có tự khớp `com.example.platform.auth` không?
2. Khác biệt cốt lõi giữa `content` và `exclusiveContent` là gì?
3. Nếu thêm `mavenCentral()` không có filter, một `includeGroup` riêng trên internal có bảo đảm package nội bộ không bị hỏi bên ngoài không?
4. Tại sao nên thiết kế Nexus `maven-internal` chỉ gồm nguồn tin cậy khi đang dùng exclusive rule?
5. `includeModule` hữu ích hơn `includeGroup` trong trường hợp nào?
6. `mavenContent.releasesOnly()` khác `content.includeGroup()` như thế nào?
7. Vì sao `dependencyResolutionManagement` không thay thế `pluginManagement`?
8. Khi một module nội bộ bị 404 ở nguồn exclusive, có nên bỏ filter để thử ở public không?
9. Vì sao một lần build thành công trên máy đã có Gradle cache chưa chứng minh routing đúng?
10. Ngoài filter phía Gradle, những cấu hình nào của Nexus còn quyết định tính an toàn và độ tin cậy của dependency?

**Tiêu chí hoàn thành:** người học tạo được cấu hình Gradle chọn đúng nguồn Maven cho module nội bộ và bên ngoài qua Nexus, phân biệt filter thường với exclusive rule, kiểm chứng có và không có fallback, đồng thời áp dụng được mô hình vào CI/CD và quy trình vận hành repository chung.
