# Kiểm soát phụ thuộc bắc cầu trong đồ thị build nhiều module

## 1. Vì sao phải kiểm soát phụ thuộc bắc cầu?

Trong dự án nhiều module, một module có thể không khai báo trực tiếp thư viện nhưng vẫn nhận nó qua dependency khác:

~~~text
:application
  -> :shared-kernel
      -> spring-data-jpa
          -> hibernate-core
              -> jakarta.persistence
~~~

Nếu application nhận Spring Data/Hibernate trên compile classpath, use case có thể import framework dù build file của application không có dòng khai báo đó. Đây là **transitive dependency leakage**: thư viện đi vào module qua một hoặc nhiều cạnh trung gian trong đồ thị build.

Hệ quả:
- Inner module compile được với API framework mà nó không nên biết.
- Version conflict giữa các nhánh dependency.
- Runtime classpath chứa thư viện không cần hoặc không tương thích.
- Build thay đổi ngoài ý muốn khi dependency graph được resolve lại.
- Lỗ hổng bảo mật đi vào qua thư viện gián tiếp mà team không nhận ra.

Bài thuộc chương **Kiểm thử kiến trúc** của Clean Architecture. Sau bài, người học có thể đọc đồ thị dependency, truy nguyên đường dẫn kéo thư viện vào module, giới hạn API được export, đồng bộ/khóa version và chặn dependency không được phép trong CI.

## 2. Phân biệt project dependency và external dependency

Đồ thị build có hai loại node chính:

- **Project/module dependency:** module trong repository, ví dụ `:application -> :domain`.
- **External dependency:** thư viện resolve từ repository, ví dụ `org.springframework:spring-context`.

Mỗi cạnh còn có configuration/scope:
- Compile API: dependency cần thiết với consumer khi public API của module làm lộ type đó.
- Implementation: dependency nội bộ của module.
- Runtime: cần khi chạy nhưng không cần compile source của consumer.
- Test: chỉ cần cho test source/test runtime.

~~~mermaid
flowchart TD
    APP[":application"] --> DOMAIN[":domain"]
    APP --> SHARED[":shared-kernel"]
    SHARED --> SPRING["spring-context"]
    SHARED --> JPA["spring-data-jpa"]
    JPA --> HIB["hibernate-core"]
    HIB --> API["jakarta.persistence"]
    BOOT[":bootstrap"] --> APP
    BOOT --> REST[":adapter-rest"]
    BOOT --> SQL[":adapter-sql"]
    SQL --> JPA
~~~

Nếu `:shared-kernel` chỉ chứa value object và domain types nhưng lại khai báo Spring Data, mọi module phụ thuộc nó có thể nhận thêm dependency không cần thiết. Hãy kiểm tra cả đường đi, không chỉ nhìn file build của module đang bị ảnh hưởng.

## 3. Đồ thị mong muốn theo Clean Architecture

Một cấu trúc module thường có hướng phụ thuộc:

~~~text
:domain
:application          -> :domain
:adapter-rest         -> :application, :domain
:adapter-persistence  -> :application, :domain
:adapter-payment      -> :application, :domain
:bootstrap            -> các module cần để lắp ghép
~~~

Các nguyên tắc:
- `domain` không kéo ORM, web framework, messaging client hoặc database driver.
- `application` chỉ phụ thuộc domain và abstraction/port mà nó sở hữu.
- Adapter được phép kéo driver/framework tương ứng.
- `bootstrap` là module ngoài cùng, có thể nhìn thấy implementation để wiring.
- Shared module phải nhỏ, có ownership rõ và không trở thành nơi gom dependency cho tiện.

Phân biệt **source dependency** với **resolved dependency**. Module có thể chỉ import một interface từ application, nhưng runtime graph vẫn kéo nhiều thư viện từ adapter qua một dependency bắc cầu không cần thiết.

## 4. Truy nguyên đường dẫn bằng Gradle

Gradle cung cấp hai lệnh quan trọng:

~~~bash
./gradlew :application:dependencies --configuration compileClasspath
./gradlew :application:dependencyInsight --dependency spring-data-jpa --configuration compileClasspath
~~~

- `dependencies` hiển thị cây dependency đã resolve cho configuration.
- `dependencyInsight` giải thích vì sao một module xuất hiện, đường nào kéo nó vào và version nào được chọn.

Kiểm tra cả compile và runtime:

~~~bash
./gradlew :application:dependencies --configuration compileClasspath
./gradlew :application:dependencies --configuration runtimeClasspath
./gradlew :application:dependencyInsight --dependency hibernate-core --configuration runtimeClasspath
~~~

Ví dụ output rút gọn:

~~~text
:application:compileClasspath
+--- project :shared-kernel
|    \--- org.springframework.data:spring-data-jpa:3.4.1
|         \--- org.hibernate.orm:hibernate-core:6.6.4.Final
\--- project :domain
~~~

Đường dẫn cho thấy Spring Data đến từ `:shared-kernel`. Sửa ở module nguồn gây leakage thường tốt hơn thêm exclusion tại mọi consumer.

## 5. Dùng đúng api và implementation trong Gradle

Với plugin `java-library`, hai configuration này có ý nghĩa khác nhau:

~~~kotlin
plugins {
    `java-library`
}

dependencies {
    api(project(":domain"))
    implementation("com.fasterxml.jackson.core:jackson-databind:<approved-version>")
}
~~~

- `api` đưa dependency vào compile classpath của consumer vì public API của module cần type đó.
- `implementation` giữ dependency ở nội bộ compile classpath của module; consumer không nhận nó như compile dependency.
- `implementation` vẫn có thể xuất hiện trên runtime classpath của ứng dụng.

Ví dụ: nếu public method của application trả về `CourseId` thuộc domain, application có thể cần `api(project(":domain"))` để consumer compile được. Nếu application chỉ dùng Jackson nội bộ, không nên export Jackson bằng `api`.

Không đổi mọi `implementation` thành `api` để “sửa lỗi compile”. Điều đó mở rộng API surface và làm dependency bắc cầu lan qua các module.

## 6. Tập trung version và xử lý version conflict

Hai nhánh có thể yêu cầu hai version khác nhau của cùng thư viện:

~~~text
:adapter-rest -> jackson-databind 2.17.x
:adapter-payment -> sdk-payment -> jackson-databind 2.15.x
~~~

Gradle thường chọn version theo conflict resolution, nhưng version được chọn không tự chứng minh tương thích với mọi consumer. Dùng platform/BOM hoặc dependency constraints để định nghĩa version được phép:

~~~kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:<approved-version>"))
    implementation("com.fasterxml.jackson.core:jackson-databind")
}
~~~

Có thể khai báo constraint trong module quản lý dependency:

~~~kotlin
dependencies {
    constraints {
        implementation("com.fasterxml.jackson.core:jackson-databind") {
            version {
                strictly("<approved-version>")
            }
            because("Các adapter cần cùng một dòng Jackson đã kiểm thử")
        }
    }
}
~~~

Dùng `strictly` khi thật sự muốn build fail nếu một nhánh yêu cầu version ngoài khoảng cho phép. Với thư viện có BOM chính thức, ưu tiên BOM của nhà cung cấp thay vì tự pin từng artifact không liên quan.

Không ép version chỉ để làm cây dependency trông đồng nhất. Hãy chạy test tương thích và kiểm tra release notes khi nâng/hạ version.

## 7. Exclusion chỉ loại dependency trên một cạnh

Gradle cho phép exclude một transitive dependency từ một declaration:

~~~kotlin
dependencies {
    implementation("com.acme:legacy-client:<version>") {
        exclude(
            group = "org.slf4j",
            module = "slf4j-simple"
        )
    }
}
~~~

Exclusion gỡ dependency khỏi nhánh đó; nếu dependency khác vẫn kéo cùng module vào, thư viện có thể tiếp tục xuất hiện trong graph.

Maven có cơ chế tương tự:

~~~xml
<dependency>
  <groupId>com.acme</groupId>
  <artifactId>legacy-client</artifactId>
  <version>${spring.version}</version>
  <exclusions>
    <exclusion>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-simple</artifactId>
    </exclusion>
  </exclusions>
</dependency>
~~~

Trước khi exclude, xác định thư viện bị loại có được dependency khác dùng lúc runtime không. Exclude nhầm có thể gây `NoClassDefFoundError` hoặc `NoSuchMethodError`. Sau thay đổi phải resolve lại graph và chạy integration tests trên runtime classpath thực.

## 8. Quản lý dependency trong Maven

Maven có thể kiểm tra đường đi bằng:

~~~bash
mvn -pl application -am dependency:tree
mvn -pl application dependency:tree -Dincludes=org.springframework.data:spring-data-jpa
~~~

`dependencyManagement` quản lý version/scope cho dependency khi module khai báo; nó không tự thêm dependency vào module.

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework</groupId>
      <artifactId>spring-framework-bom</artifactId>
      <version>${spring.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

Để chặn dependency bắc cầu không được phép, Maven Enforcer có rule `bannedDependencies`:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-enforcer-plugin</artifactId>
  <version>${maven.enforcer.version}</version>
  <executions>
    <execution>
      <id>ban-framework-from-domain</id>
      <goals><goal>enforce</goal></goals>
      <configuration>
        <rules>
          <bannedDependencies>
            <searchTransitive>true</searchTransitive>
            <excludes>
              <exclude>org.springframework.data:spring-data-jpa</exclude>
              <exclude>org.hibernate.orm:hibernate-core</exclude>
            </excludes>
          </bannedDependencies>
        </rules>
      </configuration>
    </execution>
  </executions>
</plugin>
~~~

Đặt rule phù hợp ở module `domain` và `application`; không áp dụng cùng allow/deny list cho adapter persistence vốn cần ORM. Enforcer kiểm tra dependency graph Maven đã resolve, không thay thế kiểm thử class/package dependency.

## 9. Tự động chặn dependency bắc cầu bằng Gradle

Có thể thêm verification task cho module inner layer. Ví dụ trong `application/build.gradle.kts`:

~~~kotlin
import org.gradle.api.artifacts.component.ModuleComponentIdentifier

val forbiddenModules = setOf(
    "org.springframework.data:spring-data-jpa",
    "org.hibernate.orm:hibernate-core"
)

tasks.register("verifyInnerLayerDependencies") {
    doLast {
        listOf("compileClasspath", "runtimeClasspath").forEach configurationLoop@ { name ->
            val configuration = configurations.findByName(name)
                ?: return@configurationLoop
            configuration.incoming.resolutionResult.allComponents.forEach componentLoop@ { component ->
                val module = component.id as? ModuleComponentIdentifier
                    ?: return@componentLoop
                val coordinate = module.group + ":" + module.module

                if (coordinate in forbiddenModules) {
                    throw GradleException(
                        "Forbidden transitive dependency in :application: " +
                            coordinate + " via " + name
                    )
                }
            }
        }
    }
}

tasks.named("check") {
    dependsOn("verifyInnerLayerDependencies")
}
~~~

Task duyệt các component đã resolve, nên phát hiện cả dependency gián tiếp trong compile/runtime classpath. Chỉ khai báo task này ở module cần bảo vệ và điều chỉnh danh sách theo policy thực tế. Nếu project dùng configuration custom, thêm chúng vào danh sách kiểm tra.

Trong dự án lớn, có thể đóng gói rule vào convention plugin dùng chung để mọi inner module áp dụng nhất quán. Không đặt danh sách cấm ở một file riêng rồi để module quên áp dụng plugin.

## 10. Lock graph để build có thể tái lập

Version range hoặc dynamic version như `1.+` khiến graph có thể đổi theo thời gian mà không sửa source. Dependency locking ghi lại version đã resolve để các lần build sau dùng cùng lựa chọn.

Gradle:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Tạo/cập nhật lock state khi chủ động nâng dependency:

~~~bash
./gradlew :application:test --write-locks
git diff
~~~

Review file lock cùng thay đổi build script. Lockfile giúp tái lập version, nhưng không tự chứng minh artifact đáng tin cậy hay không có lỗ hổng. Kết hợp dependency verification/checksum và vulnerability scanning theo pipeline của tổ chức.

Với Maven, dùng version cố định, BOM được quản lý tập trung và Enforcer convergence rules; chọn công cụ lock/flatten phù hợp nếu tổ chức yêu cầu graph bất biến. Tránh version động cho dependency production.

## 11. Kiểm thử build graph và source graph ở các lớp khác nhau

Một kiểm tra dependency tốt gồm nhiều lớp:

| Kiểm tra | Công cụ/vị trí | Điều chứng minh |
| --- | --- | --- |
| Đường dependency bắc cầu | Gradle dependencies / Maven dependency:tree | Ai kéo thư viện vào và version nào được chọn |
| Dependency bị cấm | Gradle verification task / Maven Enforcer | Build fail khi module nhận dependency không được phép |
| Dependency source code | ArchUnit | Class/package không import layer hoặc framework sai hướng |
| Module compile boundary | JPMS, Gradle/Maven module graph | Module không thể khai báo/compile phụ thuộc trái phép |
| Runtime integration | Integration test | Runtime classpath và wiring hoạt động đúng |

Ví dụ, Enforcer/Gradle có thể chứng minh `domain` không nhận Hibernate transitively; ArchUnit kiểm tra domain class không import `jakarta.persistence`; integration test kiểm tra persistence adapter vẫn khởi tạo được với Hibernate ở đúng module.

Không thay thế dependency graph test bằng ArchUnit: ArchUnit nhìn bytecode dependency của class đã compile, không phải công cụ quản lý toàn bộ resolved graph, version, classifier hay runtime variant.

## 12. Quy trình xử lý khi module nhận dependency không mong muốn

Khi một inner module bất ngờ có framework trên classpath:

1. Chạy `dependencyInsight` hoặc `dependency:tree` để tìm đường vào.
2. Xác định dependency trực tiếp đầu tiên thuộc module nào trong repository.
3. Kiểm tra declaration đang dùng `api`, `implementation`, `compileOnly` hay scope Maven nào.
4. Chuyển dependency về module adapter nếu framework chỉ phục vụ hạ tầng.
5. Nếu dependency thật sự cần thiết, xem lại ownership của abstraction và public API.
6. Dùng exclusion chỉ khi dependency không cần ở runtime và không bị nhánh khác yêu cầu.
7. Kiểm tra version convergence, lockfile và vulnerability report.
8. Chạy dependency verification, architecture tests, unit/integration tests.

Ví dụ: `application` cần interface `EnrollmentRepository`. Interface này nên được định nghĩa trong application. `adapter-persistence` phụ thuộc application để triển khai interface và mới khai báo Spring Data/Hibernate. Không chuyển Spring Data vào application chỉ vì repository implementation đang nằm sai module.

## 13. Anti-pattern và checklist

| Anti-pattern | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chỉ đọc direct dependencies | Bỏ sót framework đi vào qua module trung gian | Kiểm tra resolved graph |
| Export mọi dependency bằng `api` | Consumer nhận compile dependency không cần | Dùng `implementation` mặc định |
| Dùng shared module để gom mọi thư viện | Inner layers bị nhiễm framework | Shared kernel nhỏ, dependency tối thiểu |
| Exclude dependency mà không kiểm runtime | Thiếu class/method lúc chạy | Resolve graph và chạy integration test |
| Pin version ở nhiều module | Version drift | BOM/platform/central constraints |
| Dùng version động | Build thay đổi ngoài ý muốn | Version cố định và dependency locking |
| Chỉ chạy dependency tree thủ công | Regression lọt vào CI | Enforcer/verification task |
| Dùng ArchUnit thay dependency analysis | Không thấy version/variant/runtime graph | Kết hợp build graph và bytecode rules |

Checklist review:
- Inner module có nhận framework/driver qua dependency bắc cầu không?
- Đường dependency bắt đầu từ module nào?
- Dependency cần ở compile, runtime hay test?
- Public API có thực sự lộ type của dependency để cần `api` không?
- Version conflict được giải quyết bằng BOM/constraint có chủ đích?
- Exclusion có làm thiếu runtime dependency?
- Build có khóa version và kiểm tra artifact?
- Rule cấm dependency bắc cầu chạy trong CI?
- ArchUnit và module boundaries bảo vệ source dependency?
- Integration tests xác nhận runtime wiring sau khi thay graph?

## 14. Tổng kết

Đồ thị build là phần thực thi của kiến trúc module. Một dependency có thể đi vào inner layer qua nhiều cạnh trung gian dù module đó không khai báo trực tiếp. Vì vậy cần kiểm tra **resolved transitive graph**, không chỉ danh sách dependency trong build file.

Trong Clean Architecture, giữ domain/application nhẹ và độc lập; đặt framework/driver ở adapter; dùng `api` chỉ khi public contract cần export type; dùng BOM/constraints để đồng bộ version; dùng exclusions có kiểm chứng; khóa dependency và tự động chặn module bị cấm trong CI.

**Dependency Rule phải đúng ở cả source graph lẫn build graph.** Architecture tests kiểm tra class dependency; Gradle/Maven kiểm tra module, version và dependency bắc cầu; integration tests xác nhận ứng dụng vẫn chạy đúng sau khi graph được kiểm soát.
