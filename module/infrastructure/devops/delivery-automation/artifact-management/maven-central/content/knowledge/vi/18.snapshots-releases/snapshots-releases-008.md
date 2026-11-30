# Ngăn phụ thuộc SNAPSHOT ngoài ý muốn trong phiên bản phát hành ổn định

Một bản phát hành ổn định cần được xây dựng từ những dependency có version đã phát hành và nội dung có thể tái lập. Nếu một thư viện phụ thuộc trực tiếp hoặc bắc cầu vào module `-SNAPSHOT`, build có thể lấy nội dung khác nhau ở hai thời điểm dù tọa độ dependency không đổi. Khi đó, cùng một source revision có thể tạo ra artifact khác nhau, làm khó việc tái lập build, điều tra lỗi và hỗ trợ người dùng.

Cách kiểm soát đáng tin cậy là kiểm tra **toàn bộ dependency graph đã resolve** trước khi phát hành. Maven có rule `requireReleaseDeps` trong Maven Enforcer; Gradle có thể dùng một task kiểm tra các component trong `ResolutionResult`. Cần bổ sung chính sách đối với version động như `1.+` và version range, vì chúng có thể chọn một SNAPSHOT dù dòng khai báo không ghi hậu tố đó.

Bài học thuộc chương **SNAPSHOT và release** trong quy trình phân phối thư viện JVM lên Maven Central. Mục tiêu là thiết lập hàng rào cho release ổn định, vẫn cho phép nhóm dùng SNAPSHOT trong quá trình tích hợp khi có chủ đích, và phát hiện dependency không ổn định trước khi đóng gói hoặc publish.

Sau bài học, bạn có thể:

- Giải thích vì sao dependency SNAPSHOT không phù hợp với release ổn định.
- Phân biệt version SNAPSHOT, version động và dependency bắc cầu.
- Cấu hình Maven Enforcer để chặn SNAPSHOT trực tiếp, bắc cầu và parent POM SNAPSHOT.
- Kiểm tra dependency graph của Gradle bằng `ResolutionResult` và `ModuleComponentIdentifier`.
- Hiểu giới hạn của dependency locking và dependency verification khi xử lý SNAPSHOT.
- Đặt release gate trong CI/CD và xử lý dependency SNAPSHOT được phát hiện.

## 1. Vì sao release ổn định cần dependency ổn định?

Maven định nghĩa SNAPSHOT là phiên bản phát triển đại diện cho trạng thái mới nhất của một nhánh làm việc. Cùng một tọa độ như `com.acme:codec-core:2.1.0-SNAPSHOT` có thể được publish lại với nội dung mới. Release version như `2.1.0` được kỳ vọng giữ nguyên nội dung sau khi phát hành.

Ví dụ, ứng dụng `billing-service` đang dùng:

~~~text
com.acme:billing-api:4.2.0
└── com.acme:codec-core:2.1.0-SNAPSHOT
~~~

Build hôm nay có thể resolve một bản `codec-core` chứa commit A. Ngày mai, nhóm `codec-core` publish lại cùng version SNAPSHOT với commit B. Build sau đó có thể lấy nội dung khác dù `billing-service` không thay đổi POM hoặc build script.

Điều này tạo ra các rủi ro:

- **Không tái lập được:** cùng source revision nhưng dependency byte khác nhau theo thời điểm resolve.
- **Khó điều tra lỗi:** không thể chỉ dựa vào GAV để xác định chính xác nội dung SNAPSHOT đã được dùng.
- **Tính tương thích không chắc chắn:** API hoặc hành vi runtime của dependency có thể đổi giữa hai build.
- **Khó xác minh provenance:** artifact phát hành không còn gắn với một tập dependency release bất biến.
- **Khó rollback:** build lại cùng version ứng dụng có thể không tái tạo đúng dependency cũ.

Vì vậy, release ổn định cần khóa được dependency graph vào các version release đã biết. Hàng rào này phải kiểm tra cả dependency bắc cầu, vì POM của một dependency trực tiếp có thể kéo thêm SNAPSHOT mà dự án không khai báo trực tiếp.

## 2. Phân biệt SNAPSHOT, release và version động

| Loại version | Ví dụ | Tính chất | Chính sách release ổn định |
| --- | --- | --- | --- |
| Release cố định | `2.1.0` | Nội dung version được kỳ vọng không đổi | Cho phép sau khi review |
| SNAPSHOT | `2.2.0-SNAPSHOT` | Có thể được publish lại với nội dung mới | Chặn |
| Version động theo prefix | `2.+`, `2.1.+` | Kết quả có thể thay đổi khi repository có version mới | Chặn hoặc thay bằng version cụ thể |
| Version range | `[2.0,3.0)` | Có thể chọn nhiều version phù hợp trong mỗi lần resolve | Chặn hoặc giới hạn rõ bằng chính sách release |
| Placeholder Maven | `LATEST`, `RELEASE` | Yêu cầu repository chọn version tại thời điểm build | Chặn |
| Dependency được đánh dấu changing | `2.1.0` nhưng `changing=true` | Cùng version có thể thay đổi nội dung theo chính sách repository | Xem xét và chặn theo policy |

SNAPSHOT là một loại version changing phổ biến. Gradle mặc định nhận diện version Maven kết thúc bằng `-SNAPSHOT` là changing. Gradle cũng cho phép đánh dấu một dependency version thông thường là changing bằng cấu hình riêng.

Version động là vấn đề khác. Một khai báo `1.+` có thể resolve thành version release hôm nay, nhưng ngày mai có thể chọn một version khác. Nó không nhất thiết là SNAPSHOT, nhưng vẫn làm build khó tái lập. Ngược lại, một version range có thể chọn `1.2-SNAPSHOT` nếu version đó là lựa chọn cao nhất phù hợp.

Do đó, nên đặt hai quy tắc:

1. Không cho phép component SNAPSHOT trong dependency graph của release.
2. Không dùng selector động trong dependency khai báo của release; ưu tiên version cụ thể và cập nhật có kiểm soát.

Gradle mô tả version ranges và dynamic selectors trong [Declaring Versions and Ranges](https://docs.gradle.org/current/userguide/dependency_versions.html). Apache Maven Enforcer có rule riêng để chặn dependency version động, bao gồm SNAPSHOT, range, `LATEST` và `RELEASE`.

## 3. SNAPSHOT trên Central Portal và release ổn định

Central Publisher Portal hiện hỗ trợ publish `-SNAPSHOT` riêng. Nhà phát hành phải bật quyền SNAPSHOT cho namespace tương ứng. Các bản SNAPSHOT được lưu trong snapshot repository riêng, không có cùng cam kết bất biến và quy trình validation như release công khai; dữ liệu SNAPSHOT được dọn sau một khoảng thời gian hiện hành là 90 ngày.

Điều này có nghĩa là dự án có thể sử dụng Portal cho cả SNAPSHOT và release, nhưng cần tách rõ hai luồng:

| Luồng | Mục đích | Quy tắc |
| --- | --- | --- |
| Development/SNAPSHOT | Cho nhóm hoặc consumer thử nghiệm phiên bản đang phát triển | Có thể publish lại cùng tọa độ; không xem là release ổn định |
| Stable release | Phát hành version chính thức cho consumer | Chặn dependency SNAPSHOT, dùng version cụ thể và chạy release gate |

Không đưa một component `-SNAPSHOT` vào quy trình publish release thông thường. Sonatype mô tả cách publish SNAPSHOT qua Central Portal trong tài liệu riêng; quy trình snapshot có hành vi khác và không thay thế kiểm tra dependency của release ổn định.

Nguồn: [Sonatype Central — Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/) và [Does the Portal support SNAPSHOT releases?](https://central.sonatype.org/faq/snapshot-releases/).

## 4. Chặn SNAPSHOT dependency trong Maven bằng Enforcer

Apache Maven Enforcer Plugin cung cấp rule `requireReleaseDeps`. Rule này kiểm tra dependency và làm build thất bại nếu tìm thấy SNAPSHOT. Mặc định, rule kiểm tra cả dependency bắc cầu (`searchTransitive=true`) và parent POM SNAPSHOT (`failWhenParentIsSnapshot=true`).

Ví dụ cấu hình trong `pom.xml`:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-enforcer-plugin</artifactId>
            <version>3.7.0</version>
            <executions>
                <execution>
                    <id>enforce-release-dependencies</id>
                    <phase>validate</phase>
                    <goals>
                        <goal>enforce</goal>
                    </goals>
                    <configuration>
                        <rules>
                            <requireReleaseDeps>
                                <message>
                                    Stable release must not depend on SNAPSHOT artifacts.
                                </message>
                                <searchTransitive>true</searchTransitive>
                                <onlyWhenRelease>true</onlyWhenRelease>
                                <failWhenParentIsSnapshot>true</failWhenParentIsSnapshot>
                            </requireReleaseDeps>
                        </rules>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

Các cấu hình quan trọng:

- `searchTransitive=true`: kiểm tra dependency bắc cầu; đây là mặc định nhưng nên khai báo tường minh để reviewer thấy rõ chính sách.
- `onlyWhenRelease=true`: chỉ áp dụng rule khi version của project không phải SNAPSHOT. Nhờ đó, nhánh phát triển vẫn có thể dùng SNAPSHOT có chủ đích.
- `failWhenParentIsSnapshot=true`: từ chối parent POM SNAPSHOT; đây cũng là mặc định.
- `message`: thông báo rõ lý do build bị chặn.

Đặt execution ở phase `validate` để kiểm tra sớm trong lifecycle. Lệnh `mvn verify` và `mvn deploy` đều đi qua phase này.

### Rule kiểm tra hoạt động thế nào?

Giả sử POM của project chỉ khai báo dependency release:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.acme</groupId>
        <artifactId>billing-api</artifactId>
        <version>4.2.0</version>
    </dependency>
</dependencies>
~~~

Nhưng POM của `billing-api:4.2.0` lại khai báo:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.acme</groupId>
        <artifactId>codec-core</artifactId>
        <version>2.2.0-SNAPSHOT</version>
    </dependency>
</dependencies>
~~~

`requireReleaseDeps` phát hiện SNAPSHOT trong dependency graph và làm build thất bại. Việc dependency trực tiếp có version release không đủ để bảo đảm dependency graph ổn định.

### Khi nào dùng includes và excludes?

Rule hỗ trợ `includes` và `excludes` để giới hạn component được kiểm tra. Pattern có dạng:

~~~text
groupId:artifactId:version:type:scope
~~~

Có thể dùng wildcard. Tuy nhiên, không nên loại trừ SNAPSHOT chỉ để pipeline xanh. Nếu có ngoại lệ thực sự cần thiết, ghi rõ lý do, owner, thời hạn và cách thay thế. Release công khai nên tránh phụ thuộc vào ngoại lệ không được kiểm soát.

Tài liệu: [Apache Maven Enforcer — Require Release Dependencies](https://maven.apache.org/components/enforcer/enforcer-rules/requireReleaseDeps.html).

## 5. Chặn version selector động trong Maven

`requireReleaseDeps` kiểm tra SNAPSHOT đã xuất hiện trong dependency graph. Để ngăn selector động như range hoặc `LATEST`, Enforcer cung cấp thêm rule `banDynamicVersions`.

Rule này từ chối các dependency version cần truy vấn repository metadata để chọn version, gồm:

- Version range bắt đầu bằng `[` hoặc `(`.
- Placeholder `LATEST` và `RELEASE`.
- Version kết thúc bằng `-SNAPSHOT`.

Có thể thêm rule vào release profile hoặc execution dành riêng cho release:

~~~xml
<rules>
    <banDynamicVersions>
        <allowSnapshots>false</allowSnapshots>
        <allowRanges>false</allowRanges>
        <allowLatest>false</allowLatest>
        <allowRelease>false</allowRelease>
    </banDynamicVersions>
</rules>
~~~

Nếu muốn development build vẫn dùng version động hoặc SNAPSHOT, chỉ kích hoạt rule này trong profile release. Không nhầm `banDynamicVersions` với `requireReleaseDeps`: rule thứ nhất kiểm soát selector động, rule thứ hai kiểm tra dependency graph đã resolve, gồm dependency bắc cầu.

Danh sách `includes` và `excludes` phải được review cẩn thận. Tránh một ngoại lệ rộng làm vô hiệu hóa toàn bộ hàng rào.

Tài liệu: [Apache Maven Enforcer — Ban Dynamic Versions](https://maven.apache.org/enforcer/enforcer-rules/banDynamicVersions.html).

## 6. Kiểm tra SNAPSHOT dependency trong Gradle

Gradle cung cấp dependency resolution graph qua `ResolutionResult`. Thuộc tính `allComponents` trả về các component đã resolve trong graph, gồm module đến từ repository và project component. Có thể lọc `ModuleComponentIdentifier` rồi kiểm tra version của từng module.

Ví dụ dưới đây đặt trong root `build.gradle.kts`. Task kiểm tra cả các module con trong multi-project build:

~~~kotlin
import org.gradle.api.GradleException
import org.gradle.api.artifacts.component.ModuleComponentIdentifier

val releaseConfigurationNames = listOf(
    "compileClasspath",
    "runtimeClasspath",
    "testCompileClasspath",
    "testRuntimeClasspath",
    "annotationProcessor",
    "testAnnotationProcessor"
)

val snapshotGuardTasks = allprojects.map { target ->
    val guard = target.tasks.register("verifyNoSnapshotDependencies") {
        group = "verification"
        description = "Fails when release configurations resolve SNAPSHOT modules."

        doLast {
            val snapshots = sortedSetOf<String>()

            releaseConfigurationNames.forEach { configurationName ->
                val configuration = target.configurations.findByName(configurationName)

                if (configuration != null && configuration.isCanBeResolved) {
                    configuration.incoming.resolutionResult.allComponents.forEach { component ->
                        val moduleId = component.id as? ModuleComponentIdentifier

                        if (moduleId != null &&
                            moduleId.version.endsWith("-SNAPSHOT", ignoreCase = true)
                        ) {
                            snapshots.add(
                                moduleId.displayName + " [configuration: " +
                                    configurationName + "]"
                            )
                        }
                    }
                }
            }

            if (snapshots.isNotEmpty()) {
                throw GradleException(
                    "Stable release must not resolve SNAPSHOT dependencies: " +
                        snapshots.joinToString(separator = System.lineSeparator())
                )
            }
        }
    }

    target.tasks.matching {
        it.name == "check" || it.name.startsWith("publish")
    }.configureEach {
        dependsOn(guard)
    }

    guard
}

tasks.register("verifyNoSnapshotDependenciesAll") {
    group = "verification"
    description = "Checks SNAPSHOT dependencies in every project."
    dependsOn(snapshotGuardTasks)
}
~~~

Chạy hàng rào ở release pipeline:

~~~bash
./gradlew verifyNoSnapshotDependenciesAll check
~~~

Task hoạt động theo các bước:

1. Duyệt từng project trong build.
2. Tìm các configuration có thể resolve theo danh sách đã chọn.
3. Đọc toàn bộ component trong `resolutionResult.allComponents`.
4. Giữ lại các component có `ModuleComponentIdentifier`.
5. Kiểm tra version có kết thúc bằng `-SNAPSHOT` hay không.
6. Nếu tìm thấy, báo tọa độ module và configuration để người phát triển xử lý.

### Chọn configuration cần kiểm tra

Ví dụ mặc định kiểm tra compile/runtime classpath của main và test, cùng annotation processor. Nếu dự án có integration test, custom source set, code generation hoặc configuration riêng, hãy bổ sung tên configuration tương ứng.

`ResolutionResult` kiểm tra component đã resolve, do đó task phát hiện cả dependency bắc cầu. Project dependency nội bộ cũng được duyệt qua graph; khi project đó kéo external SNAPSHOT, module SNAPSHOT sẽ xuất hiện trong các node của graph.

Task minh họa tập trung vào project dependency configurations. Nó không tự kiểm tra plugin classpath, `buildscript` dependencies hoặc mọi configuration tùy chỉnh chưa được thêm vào danh sách. Với release policy nghiêm ngặt, cần pin plugin version và bổ sung kiểm tra cho các configuration đặc thù của build.

Task cũng nhận diện SNAPSHOT bằng hậu tố `-SNAPSHOT`. Nếu dự án đánh dấu một version thông thường là changing bằng `changing = true`, hậu tố sẽ không xuất hiện để task này nhận biết. Hãy cấm khai báo changing ngoài chính sách hoặc bổ sung một kiểm tra riêng cho metadata/component mà dự án đánh dấu changing.

Tài liệu API: [Gradle — ResolutionResult](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/result/ResolutionResult.html) và [Gradle — ModuleComponentIdentifier](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/component/ModuleComponentIdentifier.html).

## 7. Version động trong Gradle có thể chọn SNAPSHOT

Một dependency khai báo bằng selector động không bảo đảm chỉ resolve release. Ví dụ, repository có các version `1.0`, `1.1` và `1.2-SNAPSHOT`; selector `1.+` hoặc range `[1,2)` có thể chọn `1.2-SNAPSHOT` nếu đó là version cao nhất phù hợp.

Ưu tiên khai báo version cụ thể:

~~~kotlin
dependencies {
    implementation("com.acme:codec-core:2.1.4")
}
~~~

Thay vì:

~~~kotlin
dependencies {
    implementation("com.acme:codec-core:2.+")
    implementation("com.acme:codec-adapter:[2.0,3.0)")
}
~~~

Nếu dự án chủ động dùng version range, Gradle có hỗ trợ yêu cầu status `release` qua attribute `org.gradle.status` cho dependency. Tuy nhiên, đó là cách điều khiển lựa chọn variant/status trong phạm vi metadata mà repository cung cấp; không thay thế task kiểm tra graph và policy version cụ thể của release.

Ví dụ:

~~~kotlin
import org.gradle.api.attributes.Attribute

dependencies {
    implementation("com.acme:codec-core:[2.0,3.0)") {
        attributes {
            attribute(
                Attribute.of("org.gradle.status", String::class.java),
                "release"
            )
        }
    }
}
~~~

Với release ổn định, lựa chọn dễ review và tái lập hơn vẫn là version cụ thể đã được kiểm thử. Không dựa vào việc cache hiện tại đang resolve ra release để chấp nhận một selector động trong bản phát hành.

## 8. Dependency locking không phải hàng rào cấm SNAPSHOT

Gradle dependency locking ghi lại version đã resolve để build sau dùng cùng graph. Nó hữu ích khi có version động, nhưng tài liệu Gradle cảnh báo **không nên dùng locking với changing dependency**, ví dụ SNAPSHOT, vì tọa độ có thể giữ nguyên trong khi nội dung artifact thay đổi.

Vì vậy:

- Lock file không chứng minh graph không có SNAPSHOT.
- Không đưa SNAPSHOT vào lock state rồi xem đó là release ổn định.
- Dùng exact version và lock file để tăng tính tái lập.
- Dùng task graph guard để phát hiện SNAPSHOT.
- Cập nhật lock file sau khi review dependency release mới.

Ví dụ bật locking cho configuration:

~~~kotlin
configurations {
    compileClasspath {
        resolutionStrategy.activateDependencyLocking()
    }
    runtimeClasspath {
        resolutionStrategy.activateDependencyLocking()
    }
}
~~~

Sau khi thay đổi dependency có chủ đích, tạo/cập nhật lock state và commit lock file theo chính sách dự án. Có thể dùng lệnh:

~~~bash
./gradlew dependencies --write-locks
~~~

Không chạy cập nhật lock file như một cách làm sạch lỗi SNAPSHOT. Trước tiên phải thay dependency SNAPSHOT bằng version release đã được kiểm tra.

Tài liệu: [Gradle — Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html).

## 9. Dependency verification cũng không thay thế SNAPSHOT guard

Gradle dependency verification kiểm tra checksum hoặc chữ ký của artifact đã tải. Nó giúp phát hiện nội dung khác với metadata xác minh đã lưu, nhưng không tự định nghĩa rằng SNAPSHOT bị cấm.

Với SNAPSHOT, nội dung có thể thay đổi giữa các lần publish. Nếu checksum thay đổi, verification có thể thất bại cho đến khi metadata xác minh được cập nhật. Việc cập nhật checksum mới không biến dependency SNAPSHOT thành dependency release ổn định.

Phân biệt ba lớp kiểm soát:

| Cơ chế | Câu hỏi nó trả lời | Có chặn SNAPSHOT không? |
| --- | --- | --- |
| Dependency graph guard | Graph đã resolve có module version SNAPSHOT không? | Có, nếu kiểm tra đúng configuration |
| Dependency locking | Graph có giữ nguyên version đã khóa không? | Không; Gradle không khuyến nghị lock changing SNAPSHOT |
| Dependency verification | Artifact có khớp checksum/chữ ký đã tin cậy không? | Không; nó kiểm tra tính toàn vẹn, không phải chính sách version |

Với release, có thể dùng đồng thời graph guard, dependency locking và verification. Mỗi cơ chế giải quyết một rủi ro riêng.

## 10. Đặt hàng rào trong CI/CD

Release gate cần chạy trước khi tạo bundle, ký artifact hoặc upload lên Central Publisher Portal. Nếu phát hiện SNAPSHOT, pipeline nên dừng và báo rõ tọa độ dependency, module sở hữu và configuration bị ảnh hưởng.

Một pipeline có thể tổ chức như sau:

~~~mermaid
flowchart TD
    A["Checkout source revision"] --> B["Resolve dependency graph"]
    B --> C["Verify no SNAPSHOT dependencies"]
    C --> D{"Graph sạch?"}
    D -->|Không| E["Fail release job và báo tọa độ"]
    D -->|Có| F["Run tests và quality checks"]
    F --> G["Build JAR, sources, Javadoc và POM"]
    G --> H["Sign artifacts và tạo checksums"]
    H --> I["Assemble deployment bundle"]
    I --> J["Review GAV và bundle"]
    J --> K["Upload Central Publisher Portal"]
~~~

### Maven pipeline

Vì `requireReleaseDeps` được gắn vào phase `validate`, có thể dùng lệnh thông thường:

~~~bash
mvn -B clean verify
~~~

Khi phát hành:

~~~bash
mvn -B clean deploy
~~~

Nếu project version là release, rule kiểm tra dependency graph và dừng build khi phát hiện SNAPSHOT. Nếu project version là SNAPSHOT, `onlyWhenRelease=true` cho phép nhánh phát triển tiếp tục theo chính sách đã chọn.

### Gradle pipeline

Đặt task guard thành bước bắt buộc:

~~~bash
./gradlew verifyNoSnapshotDependenciesAll check
~~~

Chỉ sau khi bước guard và test thành công, pipeline mới thực hiện task đóng gói hoặc publish đã được phê duyệt. Nếu pipeline dùng custom source set hoặc project con có configuration riêng, cập nhật danh sách configuration trước khi coi guard là hàng rào đầy đủ.

### Bằng chứng release

Nên lưu các thông tin sau vào release record:

- Commit/tag tạo artifact.
- Danh sách GAV dependency đã resolve.
- Kết quả SNAPSHOT guard.
- Maven Enforcer report hoặc Gradle task output.
- Dependency lock state và verification metadata nếu sử dụng.
- Build number, toolchain và thời điểm build.

Không lưu secret, token hoặc private key vào report. Bằng chứng này giúp điều tra nếu một release được build từ dependency graph không đúng kỳ vọng.

## 11. Xử lý khi release gate phát hiện SNAPSHOT

Khi Maven Enforcer hoặc Gradle guard báo SNAPSHOT, không xóa rule hoặc thêm exclusion ngay để vượt qua pipeline. Hãy xác định dependency nào đưa SNAPSHOT vào graph.

Quy trình:

1. Ghi lại GAV SNAPSHOT và module/configuration gây lỗi.
2. Xác định dependency trực tiếp hay bắc cầu.
3. Nếu trực tiếp, đổi sang version release đã được kiểm tra.
4. Nếu bắc cầu, kiểm tra POM/metadata của dependency cha và chọn bản release không kéo SNAPSHOT.
5. Nếu upstream chưa có release phù hợp, yêu cầu upstream publish version ổn định hoặc đánh giá lại kế hoạch release.
6. Nếu version động chọn SNAPSHOT, thay bằng version cụ thể hoặc điều chỉnh policy selector.
7. Resolve lại graph và chạy guard lần nữa.
8. Chạy test, build lại và tạo bundle mới từ cùng source revision sau khi dependency graph đã sạch.

Ví dụ dependency tree Maven:

~~~bash
mvn dependency:tree -Dverbose
~~~

Tìm module SNAPSHOT trong output rồi lần ngược nhánh dependency dẫn tới nó. Có thể dùng dependency plugin để lọc theo group/artifact khi graph lớn.

Với Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency codec-core --configuration runtimeClasspath
~~~

`dependencies` cho thấy graph của configuration; `dependencyInsight` giải thích vì sao một module version được chọn và đường dẫn dependency dẫn tới nó.

Nếu module SNAPSHOT đến từ dependency management hoặc constraint, kiểm tra cả version catalog, platform/BOM, dependency constraints và resolution rules. Đổi riêng khai báo direct dependency có thể không đủ nếu constraint khác vẫn chọn SNAPSHOT.

## 12. Multi-module và BOM: kiểm tra đúng phạm vi

Trong Maven reactor, mỗi module có thể có dependency graph riêng. Đặt Enforcer rule ở parent POM được kế thừa để các module cùng áp dụng; nếu một module không kế thừa parent đó, cần cấu hình tại module hoặc parent thực tế.

Trong Gradle multi-project build, task mẫu duyệt `allprojects` và tạo guard cho từng project. Điều này giúp kiểm tra từng module thay vì chỉ kiểm tra root aggregator. Cần xác nhận các module publishable và custom source set đều có configuration được đưa vào danh sách.

BOM/platform cần được xem xét như một phần của graph:

- Maven BOM có thể import dependency management và gián tiếp đưa SNAPSHOT vào version được chọn.
- Gradle platform có thể cung cấp constraint chọn version SNAPSHOT nếu constraint được khai báo như vậy.
- Kiểm tra dependency graph đã resolve của module consumer; không chỉ đọc file BOM.
- Không coi việc BOM có version release là bằng chứng mọi dependency được BOM quản lý đều là release.

Với multi-module release, nên lưu kết quả guard cho từng component/module và dừng toàn bộ release train nếu một module phát hiện dependency SNAPSHOT ngoài chính sách.

## 13. Những lỗi hiểu nhầm thường gặp

| Hiểu nhầm | Thực tế | Cách xử lý |
| --- | --- | --- |
| Không khai báo SNAPSHOT trực tiếp nghĩa là graph sạch | Dependency bắc cầu có thể kéo SNAPSHOT | Bật kiểm tra transitive và resolve toàn graph |
| Dependency version range luôn chọn release | Range có thể chọn SNAPSHOT nếu version đó phù hợp và cao nhất | Dùng version cụ thể hoặc chặn selector động |
| Gradle lock file bảo đảm không có SNAPSHOT | Locking không phải rule cấm; Gradle cảnh báo không lock changing versions | Kết hợp exact versions và graph guard |
| Checksum verification làm SNAPSHOT bất biến | SNAPSHOT có thể được publish lại với nội dung khác | Dùng verification cho integrity và guard cho version policy |
| SNAPSHOT chỉ xuất hiện trong runtime | Nó có thể nằm trong compile, annotation processor, test hoặc custom configuration | Kiểm tra các configuration liên quan release |
| Release version của project bảo đảm dependency cũng release | Version của project và dependency là hai vấn đề riêng | Enforce project version và dependency graph riêng |
| Có thể exclude module SNAPSHOT để build qua | Exclusion có thể làm thay đổi hành vi runtime/API và che lỗi upstream | Chỉ dùng ngoại lệ có lý do, owner và thời hạn |
| Central Portal không hỗ trợ SNAPSHOT | Portal có snapshot repository riêng với điều kiện và vòng đời riêng | Tách luồng snapshot khỏi stable release |

## 14. Bài thực hành: phát hiện SNAPSHOT bắc cầu

Tạo dependency graph giả định:

~~~text
com.acme:billing-service:4.2.0
├── com.acme:billing-api:4.2.0
│   └── com.acme:codec-core:2.2.0-SNAPSHOT
└── org.slf4j:slf4j-api:2.0.16
~~~

Thực hành:

1. Khai báo `billing-api:4.2.0` trong Maven hoặc Gradle project.
2. Tạo dependency metadata thử nghiệm để `billing-api` kéo `codec-core:2.2.0-SNAPSHOT`.
3. Chạy Maven Enforcer `requireReleaseDeps` hoặc Gradle `verifyNoSnapshotDependenciesAll`.
4. Xác nhận release gate thất bại dù POM/build script không khai báo SNAPSHOT trực tiếp.
5. Dùng `mvn dependency:tree -Dverbose` hoặc `gradle dependencyInsight` để tìm đường dẫn dependency.
6. Thay dependency upstream bằng version release phù hợp.
7. Resolve graph lại và chạy guard.
8. Chạy test và ghi lại kết quả dependency graph sạch.

### Câu hỏi tự kiểm tra

1. Vì sao dependency SNAPSHOT có thể làm cùng source revision tạo ra artifact khác nhau?
2. `searchTransitive=true` của Maven Enforcer kiểm tra điều gì?
3. `onlyWhenRelease=true` giúp duy trì workflow development như thế nào?
4. Vì sao version range có thể chọn SNAPSHOT?
5. Gradle `ResolutionResult.allComponents` cho phép kiểm tra điều gì?
6. Vì sao dependency locking không phải giải pháp để cấm SNAPSHOT?
7. Dependency verification và SNAPSHOT guard giải quyết hai rủi ro khác nhau nào?
8. Khi một dependency bắc cầu kéo SNAPSHOT, nên sửa ở đâu?
9. Central Portal snapshot repository khác luồng release ổn định ở điểm nào?
10. Vì sao release gate phải chạy trước khi đóng bundle và upload?

## 15. Checklist trước stable release

- [ ] Project version là release version theo chính sách versioning.
- [ ] Maven Enforcer `requireReleaseDeps` được bật cho release project.
- [ ] Maven Enforcer kiểm tra dependency bắc cầu và parent POM SNAPSHOT.
- [ ] Dynamic version selector như `1.+`, range, `LATEST` và `RELEASE` được xử lý theo policy.
- [ ] Gradle graph guard kiểm tra compile/runtime và các configuration cần thiết.
- [ ] Custom source set, integration test và annotation processor configuration đã được xem xét.
- [ ] Dependency graph không còn SNAPSHOT ngoài ngoại lệ đã được phê duyệt.
- [ ] BOM, platform và dependency constraints không chọn version SNAPSHOT.
- [ ] Lock file chỉ chứa version phù hợp với release policy.
- [ ] Dependency verification được dùng cho kiểm tra integrity khi cần.
- [ ] CI/CD chạy release gate trước build/publish.
- [ ] Kết quả dependency guard được lưu trong release record.
- [ ] Bundle được tạo lại sau khi thay dependency.
- [ ] Luồng SNAPSHOT publishing được tách khỏi stable release publishing.

## Tài liệu tham khảo chính thức

- [Apache Maven — What is a SNAPSHOT version?](https://maven.apache.org/guides/getting-started/): ý nghĩa version SNAPSHOT và khác biệt với release.
- [Apache Maven Enforcer — Require Release Dependencies](https://maven.apache.org/components/enforcer/enforcer-rules/requireReleaseDeps.html): kiểm tra dependency SNAPSHOT, dependency bắc cầu, parent và includes/excludes.
- [Apache Maven Enforcer — Ban Dynamic Versions](https://maven.apache.org/enforcer/enforcer-rules/banDynamicVersions.html): chặn version range, LATEST, RELEASE và SNAPSHOT selector.
- [Gradle — Declaring Versions and Ranges](https://docs.gradle.org/current/userguide/dependency_versions.html): version cố định, dynamic selectors, ranges và changing modules.
- [Gradle — Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html): dependency locking và cảnh báo không lock changing dependencies.
- [Gradle API — ResolutionResult](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/result/ResolutionResult.html): truy cập toàn bộ component trong dependency graph.
- [Gradle API — ModuleComponentIdentifier](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/component/ModuleComponentIdentifier.html): đọc group, module và version của module đã resolve.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): xác minh checksum và chữ ký artifact.
- [Sonatype Central — Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/): bật namespace SNAPSHOT, publish/consume snapshot và vòng đời lưu trữ.
- [Sonatype Central — SNAPSHOT Releases FAQ](https://central.sonatype.org/faq/snapshot-releases/): phân biệt snapshot publishing và validation của release.

