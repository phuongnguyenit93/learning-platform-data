# Lọc nội dung kho để giới hạn tọa độ được tìm tại từng nguồn trong Gradle

Trong dự án JVM dùng Gradle, việc khai báo nhiều repository là tình huống quen thuộc: ứng dụng lấy thư viện công khai từ **Maven Central**, thư viện riêng từ kho Maven của công ty và đôi khi dùng thêm kho dành cho bản thử nghiệm. Nếu để mọi repository nhận mọi yêu cầu tải dependency, Gradle có thể tra cứu cùng một tọa độ ở nhiều nguồn. Điều đó gây thêm truy vấn không cần thiết, làm quá trình xử lý lỗi phức tạp và tăng nguy cơ dùng nhầm artifact có tên giống nhau ở những kho khác nhau.

**Repository content filtering** cho phép khai báo nhóm tọa độ nào một repository được phép phục vụ; **exclusive content filtering** còn cho phép ràng buộc một nhóm tọa độ chỉ được tìm tại nguồn đã chỉ định. Đây là công cụ hữu ích khi tiêu thụ thư viện từ Maven Central và khi tích hợp kho artifact riêng vào Gradle hoặc CI/CD để duy trì nguồn gốc phụ thuộc rõ ràng.

## 1. Phân biệt tọa độ dependency với nơi tìm artifact

Một dependency Maven có dạng tọa độ **GAV**:

~~~text
groupId:artifactId:version

Ví dụ minh họa:
com.example.internal:billing-sdk:1.4.0
org.slf4j:slf4j-api:2.0.16
~~~

Trong Gradle, các trường tương ứng thường được gọi là **group**, **name** (tên module) và **version**:

~~~kotlin
dependencies {
    implementation("com.example.internal:billing-sdk:1.4.0")
    implementation("org.slf4j:slf4j-api:2.0.16")
}
~~~

\`group\` tương ứng với Maven \`groupId\`; \`name\` của module tương ứng với \`artifactId\`. Những phiên bản và namespace \`com.example.*\` dưới đây chỉ dùng làm ví dụ; không ngụ ý thư viện nội bộ giả định đã được xuất bản.

Khi Gradle cần giải dependency, nó xét các repository được cấu hình, tìm metadata của module và những artifact cần thiết. Bộ lọc nội dung giúp loại bỏ trước những repository không được phép phục vụ tọa độ đó.

| Tọa độ giả định | Nguồn mong muốn | Vì sao cần quy tắc |
| --- | --- | --- |
| \`com.example.internal:billing-sdk:1.4.0\` | Kho Maven nội bộ | Module chỉ do nhóm nội bộ phát hành. |
| \`com.example.internal:auth-api:2.1.0\` | Kho Maven nội bộ | Tránh tìm tên module nội bộ trên kho công khai. |
| \`org.slf4j:slf4j-api:2.0.16\` | Maven Central | Đây là dependency công khai dùng làm ví dụ. |
| \`com.example.public:open-utils:1.0.0\` | Kho công khai nếu thực sự đã phát hành | Không tự suy ra nơi lưu chỉ từ tiền tố \`com.example\`. |

**Nguyên tắc:** Bộ lọc dựa trên danh tính module mà bạn chủ động cấu hình. Việc một artifact tồn tại ở Maven Central hay không vẫn phải được kiểm chứng bằng repository và metadata thực tế.

## 2. Cấu hình cơ bản với nhiều repository

Ví dụ Kotlin DSL trong \`build.gradle.kts\`:

~~~kotlin
repositories {
    maven {
        name = "companyReleases"
        url = uri("https://repo.example.org/maven/releases")
    }
    mavenCentral()
}

dependencies {
    implementation("com.example.internal:billing-sdk:1.4.0")
    implementation("org.slf4j:slf4j-api:2.0.16")
}
~~~

Đây là cấu hình hợp lệ về mặt bố cục nhưng **chưa quy định nội dung riêng cho mỗi kho**. Gradle có thể phải xem xét các repository được phép trong quá trình resolution. Thứ tự repository có tác động đến lựa chọn nguồn; khi tìm thấy metadata của một module trong một nguồn, Gradle thường gắn việc lấy artifact của module đó với nguồn đã chọn, nên một nguồn không hoàn chỉnh có thể gây lỗi dù kho khác chứa bản đầy đủ.

Với một build có nhiều nguồn, nên định nghĩa rõ:

1. Tọa độ nào là **nội bộ** và phải lấy từ kho nội bộ.
2. Tọa độ nào là **công khai** và có thể lấy từ Maven Central.
3. Những kho nào được phép chứa bản thử nghiệm, bản snapshot hoặc các module có chính sách truy cập khác.

Để thể hiện các quyết định đó, Gradle cung cấp khối \`content { ... }\` ở cấp repository.

## 3. Bộ lọc \`content\`: giới hạn từng repository

### 3.1. \`includeGroup\` và \`excludeGroup\`

Ví dụ chỉ cho phép kho nội bộ phục vụ một group chính xác, đồng thời ngăn Maven Central được xét cho group đó:

~~~kotlin
repositories {
    maven {
        name = "companyReleases"
        url = uri("https://repo.example.org/maven/releases")
        content {
            includeGroup("com.example.internal")
        }
    }

    mavenCentral {
        content {
            excludeGroup("com.example.internal")
        }
    }
}
~~~

Ý nghĩa của hai quy tắc:

- \`includeGroup("com.example.internal")\`: repository nội bộ chỉ được xét với những module thuộc **đúng group** \`com.example.internal\`.
- \`excludeGroup("com.example.internal")\`: repository Maven Central không được xét với module thuộc group đó.

Nếu module có \`group=com.example.internal.utils\`, hai quy tắc trên **không tự bao phủ** group con này. Với hệ sinh thái Maven, dấu chấm là ký tự trong tên group; Gradle không mặc định hiểu group theo cây thư mục phân cấp.

Một repository **không có** \`include...\` thường vẫn được xét cho mọi tọa độ không bị loại trừ; một repository có \`include...\` chỉ được xét cho những tọa độ thỏa các quy tắc bao gồm. Một \`exclude...\` phù hợp có thể loại bỏ module dù nó cũng thỏa quy tắc \`include...\`.

### 3.2. Lọc theo nhóm module cụ thể

Đôi khi kho nội bộ chỉ chứa một số module đã được phê duyệt, không phải toàn bộ group:

~~~kotlin
repositories {
    maven {
        name = "teamArtifacts"
        url = uri("https://repo.example.org/maven/team")
        content {
            includeModule("com.example.internal", "billing-sdk")
            includeModule("com.example.internal", "auth-api")
        }
    }

    mavenCentral()
}
~~~

\`includeModule(group, name)\` dùng **cặp group và artifactId** để chọn module. Ở đây, kho \`teamArtifacts\` chỉ được xét cho hai module đã liệt kê. Ví dụ vẫn để Maven Central không có bộ lọc, vì thế **Maven Central vẫn có thể được xét cho hai tọa độ này** nếu quá trình resolution cần đến nguồn đó. Muốn bảo đảm chỉ một nguồn được phép phục vụ chúng, cần bổ sung quy tắc exclude đối xứng hoặc dùng \`exclusiveContent\` ở phần 4.

Các phương thức liên quan:

| Phương thức | Phạm vi áp dụng | Trường hợp dùng |
| --- | --- | --- |
| \`includeGroup("g")\` | Một group chính xác | Kho chỉ có thư viện của một namespace. |
| \`excludeGroup("g")\` | Loại một group chính xác | Ngăn kho công khai được xét cho namespace nội bộ. |
| \`includeModule("g", "a")\` | Một module GA chính xác | Chỉ một số thư viện cần đi qua kho chuyên dụng. |
| \`excludeModule("g", "a")\` | Loại một module GA chính xác | Một module phải được lấy từ nguồn khác. |
| \`includeGroupByRegex("...")\` | Các group khớp biểu thức chính quy | Áp dụng cho nhiều group có tiền tố chung. |
| \`excludeGroupByRegex("...")\` | Loại các group khớp biểu thức chính quy | Loại nhóm namespace khỏi một repository. |

### 3.3. Lọc theo họ group bằng regex

Nếu nhóm phát hành dưới cả \`com.example.internal\`, \`com.example.internal.billing\` và \`com.example.internal.security\`, có thể dùng biểu thức chính quy:

~~~kotlin
repositories {
    maven {
        name = "companyReleases"
        url = uri("https://repo.example.org/maven/releases")
        content {
            includeGroupByRegex("com[.]example[.]internal([.].*)?")
        }
    }
    mavenCentral {
        content {
            excludeGroupByRegex("com[.]example[.]internal([.].*)?")
        }
    }
}
~~~

Biểu thức \`com[.]example[.]internal([.].*)?\` khớp group gốc và các group có thêm dấu chấm rồi đến hậu tố, chẳng hạn \`com.example.internal.billing\`. Cách viết \`[.]\` tránh nhầm dấu chấm trong regex với ký tự đại diện cho mọi ký tự, đồng thời tránh phải xử lý nhiều lớp escape của Kotlin string.

Không nên viết biểu thức quá rộng như \`com[.]example.*\` nếu tổ chức còn có những group \`com.example.public\` cần được lấy từ Maven Central.

### 3.4. Lọc ở cấp phiên bản

Trong các phiên bản Gradle hỗ trợ API lọc version, có thể thấy các phương thức như \`includeVersion\`, \`excludeVersion\` và biến thể \`ByRegex\` để giới hạn một GAV cụ thể. Tuy nhiên, việc khóa version của ứng dụng nên ưu tiên cấu hình dependency, version catalog, constraints hoặc dependency locking. Bộ lọc repository chỉ quyết định **nơi một tọa độ được phép được tìm**, nên dễ gây lỗi khó hiểu nếu dùng nó làm chính sách nâng cấp phiên bản.

Chẳng hạn, muốn buộc ứng dụng sử dụng \`billing-sdk:1.4.0\`, hãy khai báo đúng version hoặc thiết lập constraint theo chính sách dự án; không nên kỳ vọng một filter của repository tự nâng hay hạ version dependency đã được yêu cầu.

## 4. \`exclusiveContent\`: buộc một namespace về nguồn đã chọn

Khi một namespace **chỉ được phép lấy từ một repository**, cấu hình bằng \`exclusiveContent\` là cách thể hiện ý định trực tiếp nhất:

~~~kotlin
repositories {
    mavenCentral()

    exclusiveContent {
        forRepository {
            maven {
                name = "companyReleases"
                url = uri("https://repo.example.org/maven/releases")
            }
        }
        filter {
            includeGroup("com.example.internal")
            includeGroupByRegex("com[.]example[.]internal[.].*")
        }
    }
}
~~~

Trong ví dụ:

- \`forRepository { ... }\` xác định repository được cấp quyền phục vụ nội dung độc quyền.
- \`filter { ... }\` xác định phạm vi tọa độ độc quyền: group chính xác và những group con theo quy ước tên.
- Gradle tự áp dụng các quy tắc loại trừ tương ứng tại những repository khác trong cùng tập repository, nên tọa độ thuộc phạm vi độc quyền không bị gửi sang Maven Central.
- Những module công khai như \`org.slf4j:slf4j-api\` vẫn có thể được tìm ở Maven Central.

Lưu ý: \`exclusiveContent\` áp dụng cho **tập repository nơi nó được khai báo**. Nó không tự thiết lập quy tắc cho một tập repository khác, chẳng hạn \`pluginManagement.repositories\` hoặc \`buildscript.repositories\`.

### So sánh \`content\` và \`exclusiveContent\`

| Khía cạnh | \`content\` của một repository | \`exclusiveContent\` |
| --- | --- | --- |
| Mục tiêu | Giới hạn module được phép tìm tại repository đó. | Gán một tập module cho repository hoặc nhóm repository chuyên trách. |
| Tác động đến các repository khác | Không tự loại tọa độ khỏi repository khác. | Áp dụng loại trừ tương ứng ở các nguồn còn lại trong cùng tập repository. |
| Trường hợp dùng | Kho chuyên dụng có ít module; tối ưu truy vấn. | Namespace nội bộ bắt buộc chỉ được lấy từ kho công ty. |
| Rủi ro cấu hình | Quên exclude ở nguồn còn lại, vẫn có thể tìm nhầm nơi. | Nếu kho độc quyền thiếu artifact hoặc lỗi mạng, Gradle không tự tìm thay thế ở kho khác. |

**Điểm quan trọng về nguồn gốc:** Nếu một namespace nội bộ phải được tải qua kho tin cậy, \`exclusiveContent\` giúp tránh tìm cùng tọa độ từ repository công khai. Tuy nhiên, cơ chế này không tự xác thực chữ ký, đảm bảo nội dung JAR an toàn hoặc kiểm chứng quyền sở hữu namespace. Những kiểm soát đó cần được thực hiện riêng trong quy trình cung ứng phần mềm.

## 5. Đặt bộ lọc ở \`settings.gradle.kts\` để dùng thống nhất

Với dự án nhiều module, khai báo repository ở từng \`build.gradle.kts\` dễ dẫn đến cấu hình lệch nhau. Gradle hỗ trợ quản lý repository tập trung trong \`settings.gradle.kts\`:

~~~kotlin
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        mavenCentral()

        exclusiveContent {
            forRepository {
                maven {
                    name = "companyReleases"
                    url = uri("https://repo.example.org/maven/releases")
                }
            }
            filter {
                includeGroupByRegex("com[.]example[.]internal([.].*)?")
            }
        }
    }
}
~~~

Ở đây:

1. \`dependencyResolutionManagement.repositories\` quản lý kho cho **dependencies của dự án**.
2. \`RepositoriesMode.FAIL_ON_PROJECT_REPOS\` làm build báo lỗi nếu một project hoặc plugin của project cố khai báo repository tại cấp project trái với chính sách này. Điều đó giúp mọi module chịu cùng một tập nguồn đã kiểm soát.
3. \`exclusiveContent\` bảo đảm các tọa độ khớp namespace nội bộ chỉ được tìm tại \`companyReleases\`.

Với cấu trúc này, file \`build.gradle.kts\` của module chỉ cần:

~~~kotlin
plugins {
    \`java-library\`
}

dependencies {
    implementation("com.example.internal:billing-sdk:1.4.0")
    implementation("org.slf4j:slf4j-api:2.0.16")
}
~~~

**Không sao chép thêm \`repositories { mavenCentral() }\` vào từng module** khi đã bật \`FAIL_ON_PROJECT_REPOS\`, bởi khai báo đó có thể khiến build thất bại do vi phạm chính sách repository tập trung.

Ngoài \`FAIL_ON_PROJECT_REPOS\`, Gradle còn có chế độ cho phép repository cấp project hoặc ưu tiên repository được định nghĩa trong settings. Tùy dự án, có thể chọn chế độ thích hợp; ví dụ ở đây dùng chế độ nghiêm ngặt để diễn giải hành vi có thể kiểm chứng.

## 6. Phân biệt nguồn dependency với nguồn plugin

Trong Gradle, \`repositories\` dành cho dependency thông thường và \`pluginManagement.repositories\` không phải cùng một nơi cấu hình.

| Nơi cấu hình | Dùng để giải những gì? | Ví dụ |
| --- | --- | --- |
| \`dependencyResolutionManagement.repositories\` trong settings | Dependency của các module dự án, như \`implementation\`, \`api\`, \`testImplementation\`. | JAR/POM từ Maven Central và kho thư viện nội bộ. |
| \`repositories\` trong \`build.gradle.kts\` | Dependency của project khi dự án dùng mô hình cấu hình tại project. | Tương tự nhưng bị giới hạn nếu settings áp chính sách nghiêm ngặt. |
| \`pluginManagement.repositories\` trong settings | Các plugin được yêu cầu bằng plugin DSL \`plugins { ... }\`. | Gradle Plugin Portal, kho plugin riêng. |
| \`buildscript.repositories\` | Dependency cho classpath của build script kiểu \`buildscript\`. | Trường hợp dùng plugin/công cụ theo cách cũ hoặc đặc thù. |

Nếu plugin nội bộ chỉ được xuất bản tại một kho plugin riêng, cấu hình ví dụ:

~~~kotlin
// Một khối ở cấp cao nhất trong settings.gradle.kts
pluginManagement {
    repositories {
        gradlePluginPortal()
        maven {
            name = "companyPlugins"
            url = uri("https://repo.example.org/gradle-plugins")
            content {
                includeGroup("com.example.gradle")
            }
        }
    }
}
~~~

Ví dụ trên **chỉ giới hạn kho \`companyPlugins\`** ở một group. Nếu cần độc quyền nguồn plugin hoặc hệ thống có plugin marker với group khác group của implementation artifact, phải thiết kế các quy tắc phù hợp cho cả marker và artifact thực tế. Chỉ thêm filter cho thư viện dự án không đảm bảo plugin được tải từ đúng nguồn.

Trong settings script thực tế, đặt \`pluginManagement\` theo vị trí mà phiên bản Gradle yêu cầu (thường là khối đầu tiên), và giữ cấu hình plugin tách biệt khỏi \`dependencyResolutionManagement\`.

## 7. Lọc nội dung không thay thế chính sách phiên bản hoặc metadata

Repository content filtering trả lời câu hỏi **“được phép tìm tọa độ này ở đâu?”**, khác với các câu hỏi sau:

- **“Phiên bản nào được chọn?”**: do dependency declaration, constraints, platforms/BOM, version catalog, resolution strategy và dependency locking tác động.
- **“Module có thực sự tồn tại không?”**: phụ thuộc metadata và artifact có tại repository hợp lệ.
- **“Nội dung artifact có đáng tin không?”**: cần phối hợp xác minh checksum, chữ ký, dependency verification, kiểm kê nguồn gốc và chính sách bảo mật.
- **“Maven Central có phải nguồn cuối cùng không?”**: một mirror hoặc repository proxy có thể thay mặt Maven Central phục vụ artifact, tùy cấu hình tổ chức.

Ví dụ với version catalog:

~~~toml
# gradle/libs.versions.toml
[versions]
slf4j = "2.0.16"

[libraries]
slf4j-api = { module = "org.slf4j:slf4j-api", version.ref = "slf4j" }
~~~

~~~kotlin
dependencies {
    implementation(libs.slf4j.api)
}
~~~

Version catalog quản lý cách tham chiếu GAV và version; quy tắc \`repositories\` vẫn quyết định những nguồn được phép phục vụ module đó. Tương tự, khi import BOM Maven bằng Gradle \`platform("group:artifact:version")\`, BOM giúp quản lý version nhưng **không tự cấu hình repository**.

### Vì sao không dùng bộ lọc để “nâng cấp” phiên bản?

Giả sử dependency yêu cầu \`billing-sdk:1.4.0\` nhưng kho nội bộ chỉ còn \`1.5.0\`. Bộ lọc cho phép \`com.example.internal\` tại kho nội bộ **không chuyển yêu cầu \`1.4.0\` thành \`1.5.0\`**. Resolution có thể thất bại vì bản được yêu cầu không tồn tại. Muốn nâng phiên bản, hãy cập nhật GAV hoặc quy tắc quản lý version, rồi kiểm tra tương thích.

### Khi repo có metadata Gradle và Maven

Một repository có thể phục vụ cả POM và Gradle Module Metadata (\`.module\`). Metadata của module có thể mô tả biến thể và dependency theo ngữ cảnh. Content filter loại hoặc cho phép truy vấn **module tại repository**; nó không trực tiếp thay thế cách Gradle lựa chọn biến thể, capability hoặc giải xung đột dependency.

Nếu cần thay đổi nguồn metadata (\`metadataSources\`), hãy thực hiện như một quyết định riêng và kiểm tra khả năng tương thích, không dùng nó như phương án thay cho việc xác định nguồn artifact.

## 8. Tình huống thực tế: Maven Central kết hợp repository nội bộ và CI/CD

Một tổ chức có quy tắc:

- Toàn bộ group \`com.example.internal\` và các group con được phát hành qua \`https://repo.example.org/maven/releases\`.
- Các thư viện công khai còn lại được tải từ Maven Central.
- Dự án gồm nhiều module Gradle, cần hành vi resolution giống nhau giữa máy lập trình viên và CI.

Thiết lập gợi ý trong \`settings.gradle.kts\`:

~~~kotlin
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = "companyReleases"
                    url = uri("https://repo.example.org/maven/releases")
                    credentials {
                        username = providers.gradleProperty("repoUser").orNull
                        password = providers.gradleProperty("repoPassword").orNull
                    }
                }
            }
            filter {
                includeGroupByRegex("com[.]example[.]internal([.].*)?")
            }
        }

        mavenCentral()
    }
}
~~~

Ví dụ này chỉ mô tả cơ chế repository; URL, namespace và credentials đều mang tính minh họa. Đối với repository **không yêu cầu xác thực**, bỏ khối \`credentials\`. Nếu repository yêu cầu xác thực, truyền \`repoUser\` và \`repoPassword\` qua Gradle properties hoặc kênh cấp bí mật của CI; không ghi tài khoản và mật khẩu thật vào Git.

Điểm cần lưu ý: khai báo \`credentials\` với giá trị null/thiếu có thể gây lỗi trong môi trường chỉ dùng kho công khai hoặc khi repo yêu cầu xác thực. Trong CI, phải cấp đúng giá trị và kiểm tra quyền truy cập kho nội bộ trước khi chạy build. Tùy cách xác thực, cũng có thể dùng \`PasswordCredentials\`, token hoặc cơ chế authentication phù hợp thay cho cặp username/password.

Quy trình triển khai:

1. Thống nhất những group/module **thực sự do tổ chức quản lý**; tránh lọc chung mọi group có tên giống tên miền công ty nếu một phần đã phát hành công khai và cần dùng từ Central.
2. Bật \`exclusiveContent\` cho namespace nội bộ, để các dependency này không được tra cứu ở repository ngoài chính sách.
3. Cấu hình kho công khai và, nếu cần, repository proxy/mirror do tổ chức quản lý.
4. Cấp credentials qua secrets của CI và giới hạn quyền đọc kho theo nhu cầu.
5. Chạy build tiêu thụ cả một dependency nội bộ và một dependency công khai, kiểm tra kết quả và ghi nhận phiên bản thực tế.
6. Khi nhóm xuất bản thư viện mới lên Maven Central, tách rõ namespace artifact công khai khỏi các group vẫn phải nằm trong repository nội bộ; cập nhật filter theo quyết định phát hành.

Nếu dùng **repository proxy có khả năng mirror nhiều nguồn**, cần xét rõ proxy đại diện cho loại module nào. Filter nên phản ánh chính sách tổ chức về nguồn được tin cậy, không mặc định rằng mọi URL nội bộ đều chỉ chứa thư viện do công ty viết.

## 9. Kiểm tra thực tế Gradle đã giải dependency từ đâu

Content filter thay đổi những repository được phép tìm module, nhưng kiểm tra hiệu quả cần quan sát resolution thực tế trên dự án.

### 9.1. Xem cây dependency và phiên bản đã chọn

Trong thư mục dự án có Gradle Wrapper:

~~~bash
# Linux/macOS hoặc shell tương thích
./gradlew :app:dependencies --configuration runtimeClasspath

# Giải thích cách chọn một module cụ thể
./gradlew :app:dependencyInsight --dependency billing-sdk --configuration runtimeClasspath
~~~

Trên Windows, có thể dùng \`gradlew.bat\`. Thay \`:app\` bằng đường dẫn module thật; nếu chạy trên root project không có module \`app\`, dùng task của project tương ứng. Tên configuration cũng phải tồn tại trong dự án.

\`dependencies\` cho biết dependency graph và version đã chọn. \`dependencyInsight\` giúp giải thích lựa chọn version và quan hệ phụ thuộc. **Hai lệnh không nhất thiết hiển thị URL repository đã phục vụ từng artifact**.

### 9.2. Quan sát truy vấn repository

Khi cần điều tra đường đi resolution, chạy build với mức log chi tiết hơn:

~~~bash
./gradlew :app:compileJava --info

# Khi cần chủ động kiểm tra lại metadata và artifact đã cache:
./gradlew :app:compileJava --refresh-dependencies --info
~~~

\`--info\` có thể cung cấp dấu vết truy vấn/tải dependency, nhưng lượng thông tin phụ thuộc phiên bản Gradle, loại repository, tình trạng cache và các cấu hình khác. \`--refresh-dependencies\` yêu cầu Gradle kiểm tra lại metadata và artifact đã lưu; nó **không đảm bảo tải lại mọi tệp** khi dữ liệu được chứng minh vẫn hợp lệ.

Nếu không thấy truy vấn tới kho nội bộ, kiểm tra trước rằng module được yêu cầu có group khớp filter. Nếu thấy dependency nội bộ được tìm ở Maven Central, kiểm tra xem \`exclusiveContent\` đã được khai báo trong đúng repository scope và Gradle có đang sử dụng settings của build bạn kiểm tra không.

### 9.3. Dùng thử nghiệm âm tính để xác nhận quy tắc

Một cách kiểm chứng có chủ đích trong môi trường thử nghiệm:

1. Dùng một dependency nội bộ **chỉ có ở kho nội bộ** và xác nhận build giải thành công.
2. Thử một tọa độ nội bộ cố tình không tồn tại. Gradle phải báo không tìm thấy trong tập repository cho phép; không nên tự sử dụng một bản có tên trùng ở repository công khai.
3. Thử một dependency công khai bình thường và xác nhận Gradle vẫn có thể lấy từ Maven Central.
4. Kiểm tra lại cả dependency bắc cầu để chắc rằng group do module trung gian sử dụng cũng được định tuyến đúng.

Nếu tổ chức có các yêu cầu tuân thủ nguồn tải, có thể kiểm tra thêm access log của repository/proxy nội bộ. Không sử dụng thông tin đăng nhập cá nhân hoặc tắt cơ chế xác minh bảo mật chỉ để thử nghiệm.

## 10. Các lỗi thường gặp và hướng khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và sửa |
| --- | --- | --- |
| Dependency \`com.example.internal.billing:billing-sdk\` không tìm thấy. | Chỉ dùng \`includeGroup("com.example.internal")\`, trong khi module ở group con. | Dùng regex đúng phạm vi hoặc khai báo thêm các group cần thiết. |
| Gradle vẫn tìm module nội bộ trên Maven Central. | Chỉ \`include...\` ở kho nội bộ, chưa exclude ở Central. | Dùng \`exclusiveContent\` hoặc exclude đối xứng trong các repository có liên quan. |
| Một module công khai không tìm thấy sau khi thêm filter. | Regex quá rộng, vô tình loại module khỏi Central hoặc ép về kho nội bộ. | Thu hẹp regex; đối chiếu GA với chính sách phát hành. |
| Artifact có ở Maven Central nhưng Gradle báo thiếu tệp. | Metadata của module được chọn từ kho trước đó nhưng kho đó thiếu artifact tương ứng. | Kiểm tra repository order, metadata và filter; tránh kho không hoàn chỉnh phục vụ cùng module. |
| Build báo lỗi khi thêm \`repositories\` trong module. | Settings đang dùng \`FAIL_ON_PROJECT_REPOS\`. | Chuyển cấu hình nguồn lên \`dependencyResolutionManagement.repositories\`. |
| Plugin không tìm được dù dependency bình thường tải được. | Plugin dùng tập repository khác; marker hoặc implementation không được định tuyến đúng. | Kiểm tra \`pluginManagement.repositories\`, plugin marker và kho chứa artifact plugin. |
| Máy lập trình viên build được, CI không build được. | Credentials, mirror, biến môi trường, mạng hoặc repository policy khác nhau. | Thống nhất settings, cấp secrets an toàn và kiểm tra log CI. |
| Thêm filter nhưng version vẫn khác mong đợi. | Resolution còn bị BOM/platform, constraints, lockfile hoặc dependency bắc cầu ảnh hưởng. | Dùng \`dependencyInsight\`, xem dependency graph và cập nhật chính sách version. |
| Build vẫn thành công dù kho vừa được chuyển sang chế độ độc quyền. | Artifact có thể đã nằm trong cache hoặc được build cung cấp từ nguồn khác; chưa kiểm chứng đường đi. | Xem log resolution, kiểm tra cache và thử nghiệm trong môi trường kiểm soát với nguồn cần thiết. |
| Bộ lọc gây lỗi khi phát hành một thư viện JVM lên Maven Central. | Group đã chuyển sang phát hành công khai nhưng vẫn bị ép về kho nội bộ. | Rà soát danh sách namespace và cập nhật filter đồng bộ với chính sách xuất bản. |

Khi xảy ra lỗi, kiểm tra theo trình tự: **GAV cần giải → bộ lọc group/module → repository scope → repository có POM/artifact thực tế → credentials/mirror → dependency graph và version**. Cách này phân biệt lỗi định tuyến nguồn với lỗi phiên bản hoặc lỗi tải artifact.

## 11. Bài tập thực hành

### Bài tập 1: \`includeGroup\` có tự chặn kho khác không?

Cho cấu hình:

~~~kotlin
repositories {
    maven {
        url = uri("https://repo.example.org/maven/releases")
        content {
            includeGroup("com.example.internal")
        }
    }
    mavenCentral()
}
~~~

**Câu hỏi:** Dependency \`com.example.internal:billing-sdk:1.4.0\` có chắc chắn chỉ được tìm ở repository nội bộ không?

**Đáp án:** Không. \`includeGroup\` giới hạn nội dung của repository nội bộ nhưng không tự loại module khỏi Maven Central. Nếu cần tính độc quyền, dùng \`exclusiveContent\` hoặc thêm \`excludeGroup("com.example.internal")\` ở Maven Central và mọi repository không được phép khác.

### Bài tập 2: Group con có được khớp không?

Kho nội bộ có \`includeGroup("com.example.internal")\` và ứng dụng yêu cầu \`com.example.internal.billing:billing-sdk:1.4.0\`.

**Câu hỏi:** Tại sao bộ lọc không đáp ứng yêu cầu này và sửa thế nào?

**Đáp án:** \`includeGroup\` so khớp group chính xác; \`com.example.internal.billing\` là một group khác. Có thể bổ sung \`includeGroup("com.example.internal.billing")\` hoặc dùng \`includeGroupByRegex("com[.]example[.]internal([.].*)?")\` để bao phủ group gốc và các group con.

### Bài tập 3: Viết cấu hình độc quyền

Giả sử đội có nhóm module \`com.example.internal\` chỉ được truy xuất qua \`https://repo.example.org/maven/releases\`, còn các module khác dùng Maven Central.

**Yêu cầu:** Viết một cấu hình \`repositories\` ở \`settings.gradle.kts\` ngăn các module nội bộ bị tra cứu trên Central.

**Đáp án tham khảo:**

~~~kotlin
dependencyResolutionManagement {
    repositories {
        mavenCentral()
        exclusiveContent {
            forRepository {
                maven {
                    url = uri("https://repo.example.org/maven/releases")
                }
            }
            filter {
                includeGroupByRegex("com[.]example[.]internal([.].*)?")
            }
        }
    }
}
~~~

Cấu hình này cần bổ sung credentials nếu kho yêu cầu xác thực. Với bài toán sử dụng thực tế, có thể thêm \`repositoriesMode\` để ngăn module tự khai báo nguồn không nằm trong chính sách.

### Bài tập 4: Định tuyến nguồn và chọn phiên bản

Ứng dụng khai báo \`com.example.internal:billing-sdk:1.4.0\` và dùng \`exclusiveContent\` để ép namespace này về kho nội bộ. Kho nội bộ hiện chỉ có bản \`1.5.0\`.

**Câu hỏi:** Gradle có tự tải \`1.5.0\` không? Có nên cho phép tìm tiếp ở Maven Central để “sửa” lỗi?

**Đáp án:** Không tự đổi version. Yêu cầu \`1.4.0\` vẫn là yêu cầu \`1.4.0\`; nếu không có bản đó thì việc giải dependency có thể thất bại. Cần xác định phiên bản dự án muốn dùng, xuất bản bản còn thiếu hoặc cập nhật dependency sau khi đánh giá tương thích. Mở Maven Central làm nguồn dự phòng cho namespace nội bộ có thể phá vỡ chính sách nguồn artifact.

### Bài tập 5: Tại sao plugin vẫn lỗi?

Nhóm đã thiết lập \`dependencyResolutionManagement.repositories\` với kho nội bộ, nhưng plugin \`com.example.gradle.quality\` vẫn không tải được trong \`plugins { ... }\`.

**Câu hỏi:** Nên kiểm tra ở đâu trước?

**Đáp án:** Kiểm tra \`pluginManagement.repositories\` trong settings, kho chứa plugin marker và artifact thực thi plugin, cùng quy tắc content tương ứng. Bộ lọc dành cho dependency ứng dụng không tự áp dụng cho plugin resolution.

Việc lọc repository đạt mục tiêu khi mỗi **group/module được định tuyến rõ ràng đến nguồn được phép**, Gradle giải dependency đúng phiên bản và kết quả có thể tái hiện trên máy lập trình viên lẫn CI/CD. Với thư viện phát hành lên Maven Central, duy trì ranh giới giữa module nội bộ và module công khai sẽ giúp quá trình tiêu thụ, nâng cấp và kiểm chứng nguồn gốc artifact nhất quán.
