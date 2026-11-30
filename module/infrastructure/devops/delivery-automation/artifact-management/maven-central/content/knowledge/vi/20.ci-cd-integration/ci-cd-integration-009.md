# Chỉ chốt trạng thái thành công sau các kiểm tra xuất bản và tiêu thụ cần thiết

## 1. Vì sao CI xanh chưa chắc release đã thành công?

Một pipeline có thể chạy lệnh Maven deploy và kết thúc với BUILD SUCCESS, nhưng điều đó chưa luôn có nghĩa thư viện đã xuất hiện trên Maven Central và người dùng có thể tải về. Với Central Publisher Portal, upload, validation và publish là các giai đoạn riêng. Maven plugin mặc định chờ tới khi bundle được upload và validation thành công; nếu deployment vẫn cần người dùng bấm Publish, build có thể thành công trong khi release chưa được công bố.

Ngay cả khi Portal đã báo PUBLISHED, nhóm vẫn cần kiểm tra artifact từ góc nhìn consumer: tọa độ GAV có resolve được từ Maven Central không, POM có kéo đúng dependency không, BOM/parent có tải được không và ứng dụng thử nghiệm có compile/test được không.

Vì vậy, cần định nghĩa rõ **release success contract** trước khi viết pipeline:

> Chỉ ghi nhận release thành công khi đúng commit và GAV đã được build, deployment đã được Portal xác nhận PUBLISHED, và một consumer độc lập đã resolve cũng như kiểm tra được artifact từ Maven Central.

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, hợp đồng này kết nối quy trình GAV, namespace, POM, chữ ký, Maven/Gradle và CI/CD. Nó giúp pipeline không báo thành công quá sớm chỉ vì build hoặc upload đã hoàn tất.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt build success, upload success, validation success, publish success và consumer verification.
2. Thiết kế các job CI/CD theo thứ tự và điều kiện phụ thuộc rõ ràng.
3. Chờ trạng thái PUBLISHED bằng Maven plugin hoặc Publisher API.
4. Kiểm tra artifact bằng một consumer project có cache Maven/Gradle cô lập.
5. Xử lý publish bất đồng bộ, manual approval, webhook, timeout và retry.
6. Chỉ tạo trạng thái RELEASE_SUCCEEDED khi tất cả kiểm tra bắt buộc đều đạt.

## 2. Định nghĩa các mức thành công

Không dùng một nhãn SUCCESS cho mọi giai đoạn. Mỗi giai đoạn chứng minh một điều khác nhau:

| Mức | Điều đã được xác nhận | Đã đủ để công bố release thành công? |
| --- | --- | --- |
| BUILD_SUCCEEDED | Compile, unit test và các bước build đã đạt | Chưa |
| BUNDLE_READY | POM, JAR, sources/Javadoc, chữ ký, checksum và archive đã được chuẩn bị | Chưa |
| UPLOAD_SUCCEEDED | Portal đã nhận bundle và trả deployment ID | Chưa |
| VALIDATED | Portal validation đạt | Chưa; có thể vẫn chờ Publish |
| PUBLISHED | Portal đã công bố deployment lên Maven Central | Chưa; cần kiểm tra consumer |
| CONSUMER_VERIFIED | Consumer sạch resolve và sử dụng artifact được | Chưa nếu còn gate khác chưa đạt |
| RELEASE_SUCCEEDED | Tất cả điều kiện bắt buộc đã đạt và bằng chứng được lưu | Có |

Ví dụ, một pipeline có thể có trạng thái nội bộ WAITING_FOR_APPROVAL sau VALIDATED. Đây là trạng thái đang chờ, không phải lỗi, nhưng cũng không được đánh dấu release hoàn tất.

Nếu release dùng AUTOMATIC, pipeline có thể đi thẳng từ validation sang publish. Nếu dùng USER_MANAGED, cần một bước phê duyệt trước Publish. Dù chọn cách nào, trạng thái cuối vẫn phải được kiểm tra độc lập.

## 3. Xác định release success contract trước khi triển khai

Trước khi viết YAML của CI, nhóm nên thống nhất các điều kiện bắt buộc. Một contract điển hình:

| Nhóm kiểm tra | Điều kiện đạt |
| --- | --- |
| Nguồn | Git tag được bảo vệ, commit SHA đúng và có thể truy vết |
| Định danh | Namespace/GAV/version đúng, không phải -SNAPSHOT |
| Build | Compile, unit test, integration test và static checks bắt buộc đều đạt |
| Metadata | POM, parent POM, BOM và dependency version hợp lệ |
| Artifact | JAR/classifier đúng nội dung, sources/Javadoc có theo yêu cầu |
| Integrity | Chữ ký và checksum được tạo, kiểm tra theo policy |
| Bundle | Maven repository layout đúng, archive có thể giải nén |
| Portal | Deployment có đúng GAV và state PUBLISHED |
| Consumer | Maven/Gradle resolve từ Maven Central bằng cache sạch và test đạt |
| Audit | Deployment ID, bundle checksum, CI run, commit và kết quả được lưu |

Không phải dự án nào cũng cần cùng một bộ integration test hoặc classifier. Hãy ghi rõ kiểm tra nào là bắt buộc, kiểm tra nào là tùy chọn và ai có quyền thay đổi contract. Tránh biến một bước best effort thành gate bắt buộc nếu nhóm chưa có cách đánh giá kết quả ổn định.

## 4. Tách CI cho Pull Request và pipeline phát hành

Không nên để mọi lần build đều có quyền publish.

**Pull Request / branch CI** tập trung vào chất lượng mã nguồn:

- Compile và unit test.
- Integration test phù hợp.
- Kiểm tra POM, dependency, license và metadata.
- Kiểm tra khả năng tạo artifact và bundle nếu cần.
- Không cần Portal publishing token.
- Không gọi endpoint Publish.

**Release CI** chỉ chạy trên tag/commit đã được bảo vệ:

- Xác minh tag và version.
- Build lại từ commit được chốt.
- Tạo và kiểm tra artifact/bundle.
- Dùng Portal token lấy từ secret store.
- Upload, theo dõi validation và publish.
- Chạy consumer verification.
- Ghi release record và trạng thái cuối.

Pull Request từ fork hoặc mã nguồn không tin cậy không được đọc secret phát hành. Điều này giảm nguy cơ một thay đổi trong pipeline hoặc script build lấy được Portal token.

## 5. Gate trước upload: xác nhận đúng thứ sẽ phát hành

Trước khi gọi Portal, pipeline phải kiểm tra:

1. Tag release trỏ đúng commit SHA.
2. GAV và namespace thuộc phạm vi publisher đã xác minh.
3. Version không có hậu tố -SNAPSHOT.
4. POM không chứa dependency, parent hoặc repository nội bộ mà consumer công khai không thể resolve.
5. Các module trong multi-module build có tọa độ và dependency đúng.
6. BOM quản lý đúng version; parent POM được publish nếu POM consumer cần nó.
7. JAR và classifier là đúng artifact library, không phải file build nhầm.
8. Chữ ký/checksum được tạo sau khi nội dung file đã hoàn tất.
9. Bundle có layout đúng và không chứa secret.
10. CI đã lưu commit, GAV, tên bundle và checksum.

Nếu gate này fail, dừng trước upload. Không dùng deployment thật để thử một POM hoặc GAV chưa được kiểm tra.

## 6. Gate build và test

Một build release thường gồm:

~~~bash
mvn -B clean verify
~~~

Với Gradle:

~~~bash
./gradlew --no-daemon clean check
~~~

Các lệnh verify và check chỉ chạy lifecycle/task được cấu hình trong dự án. Nếu dự án cần integration test, contract test, API compatibility hoặc kiểm tra license riêng, phải đưa chúng vào dependency graph của job release và bảo đảm chúng thực sự được thực thi.

### Không dùng kết quả của producer làm consumer test

Producer build có thể thành công vì:

- Module khác đã được build trong cùng Maven Reactor.
- Artifact đã được mvn install vào local repository.
- Gradle dùng output của project dependency trong cùng build.
- Parent POM/BOM hoặc dependency đã có trong cache runner.

Những điều này không chứng minh rằng một dự án bên ngoài có thể tải artifact từ Maven Central. Consumer verification phải chạy trong project riêng, không dựa vào reactor hoặc local install của producer.

## 7. Upload và theo dõi deployment trên Central Publisher Portal

Sau khi bundle đạt gate, pipeline upload bundle lên Portal. Với Publisher API, request upload trả deployment ID; lưu ID ngay khi nhận được, cùng GAV, deployment name, commit và checksum bundle.

Trạng thái deployment cần được diễn giải đúng:

| Portal state | Ý nghĩa | Pipeline nên làm gì |
| --- | --- | --- |
| PENDING | Bundle đã upload và đang chờ validation service | Chờ và truy vấn lại |
| VALIDATING | Portal đang kiểm tra bundle | Chờ, không upload trùng |
| VALIDATED | Validation đạt, chờ publish thủ công nếu USER_MANAGED | Chuyển sang consumer pre-test/approval |
| PUBLISHING | Đang đồng bộ lên Maven Central | Tiếp tục theo dõi |
| PUBLISHED | Portal đã công bố thành công lên Maven Central | Chuyển sang consumer verification |
| FAILED | Validation hoặc publish có lỗi | Lưu lỗi và dừng release |

Chỉ PUBLISHED mới chứng minh Portal đã hoàn tất bước công bố. UPLOADED hoặc VALIDATED không được dùng làm trạng thái cuối của release.

### Kiểm tra trạng thái qua Publisher API

Endpoint status:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
~~~

Response có trường deploymentState, deploymentId, deploymentName, purls và có thể có errors. Pipeline cần xác nhận:

- deploymentId đúng ID đã lưu từ lần upload.
- deploymentName khớp release dự kiến.
- PURL/GAV trong deployment khớp danh sách artifact cần phát hành.
- deploymentState cuối cùng là PUBLISHED.
- Không có errors cho deployment.

Không lấy trạng thái của một deployment khác chỉ vì deployment name giống nhau.

## 8. Cấu hình Maven plugin để đợi đến PUBLISHED

central-publishing-maven-plugin mặc định chờ tới khi bundle được upload và validation thành công (waitUntil=validated). Điều đó có nghĩa mvn deploy có thể kết thúc thành công trong khi deployment vẫn chờ người dùng Publish.

Nếu chính sách cho phép tự động publish, cấu hình:

~~~xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.12.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
        <autoPublish>true</autoPublish>
        <waitUntil>published</waitUntil>
    </configuration>
</plugin>
~~~

Hai cấu hình có quan hệ với nhau:

- autoPublish=true cho phép Portal tự publish sau khi validation đạt.
- waitUntil=published yêu cầu plugin đợi tới khi upload, validation và publish hoàn tất.

waitUntil=published yêu cầu bật automatic publishing. Nếu giữ autoPublish=false, cấu hình mặc định chờ validated phù hợp với quy trình có người duyệt. Khi dùng plugin, pin một version đã được nhóm kiểm thử và cập nhật có chủ đích.

### Không suy luận từ BUILD SUCCESS nếu chưa biết waitUntil

| Cấu hình | Maven build kết thúc sau khi | Trạng thái release |
| --- | --- | --- |
| Mặc định (waitUntil=validated, autoPublish=false) | Upload và validation đạt | Đang chờ Publish |
| autoPublish=true, waitUntil=validated | Validation đạt | Có thể đang publish; cần kiểm tra tiếp |
| autoPublish=true, waitUntil=published | Portal báo đã publish | Có thể chuyển sang consumer verification |

Ngay cả cấu hình cuối cũng chưa hoàn tất toàn bộ release contract nếu consumer test sau publish chưa chạy.

## 9. Quy trình USER_MANAGED có approval gate

Khi cần người có thẩm quyền duyệt trước khi công bố:

1. Upload deployment với kiểu USER_MANAGED.
2. Lưu deployment ID.
3. Chờ tới VALIDATED.
4. Chạy consumer pre-test từ validated deployment nếu quy trình hỗ trợ.
5. Tạo approval request gắn với deployment ID, GAV/PURL, commit và kết quả test.
6. Người có thẩm quyền kiểm tra bằng chứng và phê duyệt.
7. Publish đúng deployment ID.
8. Theo dõi tới PUBLISHED.
9. Chạy consumer test từ Maven Central.
10. Chỉ sau khi test đạt mới đánh dấu RELEASE_SUCCEEDED.

Nếu CI kết thúc sau bước 3 để chờ người duyệt, trạng thái nên là WAITING_FOR_APPROVAL hoặc VALIDATED, không phải RELEASE_SUCCEEDED.

### Consumer pre-test trước publish

Publisher API có download URL cho một deployment đã validation:

~~~text
https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>/download/
~~~

Có thể cấu hình URL này làm Maven/Gradle repository tạm để kiểm tra release candidate trước khi công bố. Đây là kiểm tra sớm hữu ích, nhưng sau khi publish vẫn cần kiểm tra lại từ Maven Central công khai.

## 10. Consumer verification bằng Maven với local repository sạch

Consumer test nên là một project riêng, tốt nhất nằm ở repository hoặc thư mục test độc lập. POM consumer khai báo chính xác GAV đã phát hành:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example.verify</groupId>
    <artifactId>telemetry-consumer-smoke-test</artifactId>
    <version>1.0.0</version>

    <repositories>
        <repository>
            <id>central-public</id>
            <url>https://repo.maven.apache.org/maven2</url>
        </repository>
    </repositories>

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>telemetry-core</artifactId>
            <version>1.5.0</version>
        </dependency>
    </dependencies>
</project>
~~~

Trong CI Linux/macOS, tạo local repository mới:

~~~bash
VERIFY_REPO="$(mktemp -d)"

mvn -B -U \
  -Dmaven.repo.local="$VERIFY_REPO" \
  clean verify
~~~

Với runner Windows PowerShell:

~~~powershell
$verifyRepo = Join-Path $env:TEMP ("m2-central-" + [guid]::NewGuid().ToString("N"))

mvn -B "-Dmaven.repo.local=$verifyRepo" -U clean verify
~~~

Cache mới buộc Maven resolve lại dependency và plugin từ repository được cấu hình. Nếu Maven settings của runner có mirror nội bộ thay thế Maven Central, kiểm tra effective settings hoặc dùng một runner/settings phù hợp để biết bài test đang xác minh public Central hay mirror của tổ chức. Một build chạy qua mirror vẫn có giá trị cho consumer nội bộ, nhưng không chứng minh trực tiếp endpoint công khai đang phục vụ artifact.

Không chạy mvn install artifact producer trước consumer test và không đặt consumer trong cùng Maven Reactor. Nếu không, Maven có thể lấy artifact local thay vì tải bản đã publish.

### Kiểm tra dependency graph

Trong consumer project, có thể lưu dependency tree:

~~~bash
mvn -B \
  -Dmaven.repo.local="$VERIFY_REPO" \
  dependency:tree \
  -DoutputFile=dependency-tree.txt
~~~

Kiểm tra:

- Artifact chính resolve đúng version.
- Dependency bắc cầu có version và scope như mong đợi.
- Parent POM/BOM được tải được nếu publication tham chiếu chúng.
- Không có repository nội bộ hoặc SNAPSHOT ngoài ý muốn.
- API public được compile và test trong consumer.

## 11. Consumer verification bằng Gradle với cache cô lập

Consumer Gradle nên khai báo Maven Central rõ ràng:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:telemetry-core:1.5.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}
~~~

Trên Linux/macOS:

~~~bash
GRADLE_USER_HOME="$(mktemp -d)" \
  ./gradlew --no-daemon --refresh-dependencies clean test
~~~

Trên Windows PowerShell:

~~~powershell
$env:GRADLE_USER_HOME = Join-Path $env:TEMP ("gradle-central-" + [guid]::NewGuid().ToString("N"))

.\gradlew --no-daemon --refresh-dependencies clean test
~~~

Gradle lưu dependency cache dưới GRADLE_USER_HOME; cache mới giúp consumer test không tái sử dụng artifact đã tải từ một build trước. --refresh-dependencies yêu cầu Gradle kiểm tra lại repository metadata/artifact; nó không nhất thiết tải lại mọi byte nếu checksum cho thấy file trong cache đã khớp. Vì vậy, cache cô lập là cách rõ ràng hơn để chứng minh consumer có thể resolve từ xa.

Đảm bảo build không khai báo mavenLocal() trước mavenCentral() và không có init script/repository rule chuyển dependency sang một repository khác ngoài mục tiêu kiểm tra.

## 12. Consumer test phải kiểm tra điều gì?

Chỉ chạy dependency:resolve hoặc compile trống chưa đủ cho mọi loại library. Tạo một test nhỏ sử dụng API công khai và kiểm tra các hành vi quan trọng.

| Hạng mục | Cách xác minh |
| --- | --- |
| GAV | Consumer khai báo đúng groupId, artifactId, version |
| POM | Maven/Gradle đọc được metadata và dependency |
| Parent POM | Parent được resolve từ repository công khai |
| BOM | Consumer import BOM và dùng dependency version được quản lý |
| Artifact chính | Compile/test với class public từ JAR đã publish |
| Dependency bắc cầu | Resolve và chạy được với dependency graph thực tế |
| Sources/Javadoc | Tải classifier nếu release cam kết cung cấp |
| Runtime behavior | Chạy smoke test cho API/hành vi quan trọng |
| Compatibility | Kiểm tra một consumer mẫu trên JDK/Gradle/Maven được hỗ trợ |

Với multi-module release, kiểm tra tất cả GAV cần thiết, không chỉ module đầu tiên trong bundle. Với BOM, consumer test nên import BOM và khai báo dependency không có version để xác nhận BOM thực sự quản lý đúng tọa độ.

## 13. Điều phối pipeline và trạng thái tổng hợp

Một release pipeline có thể tổ chức theo các job:

~~~mermaid
flowchart TD
    A["Protected release tag"] --> B["Preflight GAV, namespace, commit"]
    B --> C["Build, tests, package, sign"]
    C --> D["Bundle checks"]
    D --> E["Upload to Portal"]
    E --> F["Save deployment ID"]
    F --> G["Wait for VALIDATED"]
    G --> H{"Validation passed?"}
    H -->|No| X["FAILED: validation"]
    H -->|Yes| I["Consumer pre-test / approval"]
    I --> J{"Publish authorized?"}
    J -->|No| K["WAITING_FOR_APPROVAL"]
    J -->|Yes| L["Publish deployment"]
    L --> M["Wait for PUBLISHED"]
    M --> N{"Portal published?"}
    N -->|No| Y["FAILED or PUBLISHING"]
    N -->|Yes| O["Maven/Gradle clean consumer test"]
    O --> P{"Consumer tests passed?"}
    P -->|No| Z["PUBLISHED_BUT_UNVERIFIED"]
    P -->|Yes| Q["Write RELEASE_SUCCEEDED"]
~~~

Pipeline cần khai báo dependency giữa các job, không chỉ đặt chúng nối tiếp theo thứ tự hiển thị. Job tổng hợp cuối cùng chỉ được chạy khi mọi job bắt buộc đạt:

- Build và artifact checks.
- Portal state PUBLISHED.
- Consumer verification.
- Release record đã được lưu.

Nếu một job bị skip, canceled hoặc chưa chạy, job tổng hợp không được suy luận rằng gate đó đã pass.

## 14. Ví dụ pseudocode cho pipeline

Đây là mô hình trung lập với CI vendor, minh họa điều kiện phụ thuộc:

~~~yaml
stages:
  - preflight
  - build
  - package
  - upload
  - portal
  - consumer
  - finalize

preflight:
  script:
    - verify_protected_tag
    - verify_gav_and_namespace

build:
  needs: [preflight]
  script:
    - mvn -B clean verify

package:
  needs: [build]
  script:
    - create_signed_artifacts_and_bundle
    - verify_bundle_layout_and_checksums

upload:
  needs: [package]
  script:
    - upload_bundle_to_central
    - persist_deployment_id

portal:
  needs: [upload]
  script:
    - poll_until_published_or_failed
    - assert_deployment_state_published

consumer:
  needs: [portal]
  script:
    - create_clean_maven_or_gradle_cache
    - resolve_from_maven_central
    - run_consumer_smoke_tests

finalize:
  needs: [preflight, build, package, upload, portal, consumer]
  script:
    - verify_all_required_gates_passed
    - write_release_succeeded_record
~~~

Đây là pseudocode; cú pháp needs, script và cơ chế truyền artifact khác nhau giữa GitHub Actions, GitLab CI, Jenkins và các nền tảng khác. Khi triển khai, cần cấu hình rõ cách truyền deployment ID, release record và kết quả test giữa các job.

Không dùng một biến boolean do job upload tự đặt thành true làm bằng chứng publish. Job Portal phải truy vấn deployment ID và xác nhận state; job consumer phải chạy thật và trả exit code thành công.

## 15. Webhook là tín hiệu, không phải bằng chứng cuối cùng

Central Publisher Portal hỗ trợ webhook để thông báo deployment đã validation hoặc publish. Webhook có ích để đánh thức một job tiếp tục theo dõi thay vì poll quá thường xuyên.

Tuy nhiên, tài liệu Sonatype ghi nhận một số hạn chế:

- Thông báo VALIDATED không được gửi khi Maven plugin bật automatic publishing.
- Thông báo PUBLISHED có thể bị gửi lặp hoặc không được gửi tùy điều kiện publish.

Vì vậy:

1. Dùng webhook như tín hiệu để bắt đầu kiểm tra tiếp.
2. Xác thực payload và lấy deployment ID.
3. Truy vấn Publisher API status theo ID.
4. Chỉ cập nhật trạng thái từ kết quả API đã xác nhận.
5. Xử lý webhook lặp theo cách idempotent, ví dụ deduplicate theo deployment ID và trạng thái.
6. Có đường polling/reconciliation dự phòng nếu webhook bị thiếu.

Không đánh dấu RELEASE_SUCCEEDED chỉ vì endpoint webhook nhận được HTTP 200 hoặc payload ghi PUBLISHED.

## 16. Timeout, retry và xử lý kết quả không rõ ràng

Publish là tác vụ bất đồng bộ. CI có thể timeout trong khi Portal vẫn tiếp tục xử lý. Cần phân biệt:

- **Job timeout:** runner ngừng chờ.
- **Portal FAILED:** deployment thực sự gặp lỗi.
- **Portal PUBLISHING:** Portal đang đồng bộ.
- **Consumer unavailable:** artifact chưa resolve được từ repository hoặc có lỗi cấu hình consumer.

Nếu job timeout:

1. Giữ deployment ID đã nhận.
2. Tạo job tiếp tục truy vấn status thay vì upload lại.
3. Nếu chưa nhận được ID do timeout sau request upload, kiểm tra Portal theo deployment name, thời điểm và GAV trước khi gửi lại.
4. Không gửi POST upload lặp vô hạn; có thể tạo nhiều deployment trùng và kích hoạt giới hạn/chống lạm dụng.

### Retry consumer test có giới hạn

Sau PUBLISHED, nếu consumer chưa resolve được:

1. Xác nhận GAV, URL repository và tên file.
2. Kiểm tra consumer có đang dùng cache cũ hoặc mirror không mong muốn không.
3. Chờ một khoảng hợp lý rồi thử lại với cache sạch.
4. Dùng số lần thử và khoảng chờ có giới hạn; lưu từng kết quả.
5. Nếu vẫn fail, dừng ở PUBLISHED_BUT_UNVERIFIED và điều tra.

Không tạo lại cùng version chỉ để thử khắc phục lỗi tải. Artifact đã publish là bất biến; nếu nội dung sai, phải phát hành version mới.

## 17. Release record và trạng thái cuối

Lưu một record làm bằng chứng cho quyết định cuối:

~~~json
{
  "releaseStatus": "RELEASE_SUCCEEDED",
  "service": "DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL",
  "gav": [
    "com.example:telemetry-core:1.5.0"
  ],
  "gitTag": "v1.5.0",
  "gitCommit": "<commit-sha>",
  "ciRun": "<ci-run-url-or-id>",
  "deploymentName": "telemetry-core-1.5.0",
  "deploymentId": "<deployment-uuid>",
  "bundleSha256": "<bundle-sha256>",
  "portalState": "PUBLISHED",
  "consumerVerification": {
    "maven": "PASS",
    "gradle": "PASS",
    "isolatedCache": true,
    "verifiedAt": "<utc-timestamp>"
  },
  "completedAt": "<utc-timestamp>"
}
~~~

Đây là mẫu minh họa. Nếu chỉ một build tool được hỗ trợ, ghi trạng thái consumer tương ứng và giải thích phạm vi test. Nếu bundle có nhiều GAV, lưu tất cả GAV/PURL và kết quả consumer cho các module bắt buộc.

Không ghi Portal username/password, Bearer token, private key hoặc passphrase vào release record. Nên lưu record trong CI artifact/release register có versioning và thời hạn lưu phù hợp; Portal dọn deployment history cũ theo chính sách riêng.

### Bộ trạng thái nội bộ gợi ý

| Trạng thái nội bộ | Ý nghĩa |
| --- | --- |
| PREPARED | Đã build và kiểm tra bundle |
| UPLOADED | Đã có deployment ID |
| VALIDATED | Portal validation đạt |
| WAITING_FOR_APPROVAL | Chờ người có quyền Publish |
| PUBLISHING | Portal đang đồng bộ |
| PUBLISHED | Portal xác nhận đã publish |
| CONSUMER_VERIFIED | Consumer test đạt |
| RELEASE_SUCCEEDED | Tất cả gate bắt buộc đạt |
| FAILED | Một gate bắt buộc thất bại |
| PUBLISHED_BUT_UNVERIFIED | Đã công bố nhưng consumer verification chưa đạt/chưa hoàn tất |

Trạng thái PUBLISHED_BUT_UNVERIFIED rất hữu ích cho vận hành: nó phản ánh sự thật rằng artifact đã công khai nhưng pipeline chưa có đủ bằng chứng để đóng release thành công.

## 18. Xử lý các tình huống thường gặp

| Tình huống | Vì sao chưa được đánh dấu thành công? | Hành động |
| --- | --- | --- |
| Maven BUILD SUCCESS, Portal VALIDATED | Chưa publish | Chờ approval và Publish hoặc kiểm tra automatic publishing |
| Upload trả HTTP 201 | Mới tạo deployment | Lưu ID và theo dõi state |
| Portal PUBLISHING | Chưa hoàn tất đồng bộ | Tiếp tục theo dõi |
| Portal FAILED | Validation/publish lỗi | Lưu errors, dừng và sửa nguyên nhân |
| Portal PUBLISHED, Maven consumer resolve fail | Chưa xác minh khả năng tiêu thụ | Kiểm tra GAV, POM, repository/mirror và cache; retry có giới hạn |
| Maven consumer pass nhưng Gradle fail | Có thể có khác biệt metadata/resolution | Kiểm tra POM, variant/metadata và repository config |
| Consumer chỉ pass khi producer chạy mvn install | Đang dùng artifact local | Chạy consumer project riêng với local repository mới |
| Consumer pass qua Nexus nội bộ nhưng fail trên Central | Mirror có thể chứa artifact/cache riêng | Kiểm tra public Central trực tiếp trên runner phù hợp |
| Webhook báo PUBLISHED nhưng API chưa xác nhận | Webhook có thể trùng hoặc trạng thái đến lệch | Truy vấn status API theo deployment ID |
| Pipeline bị hủy sau upload | Portal vẫn có thể đang xử lý | Resume bằng deployment ID; không upload lại mù |
| Artifact sai sau khi publish | Release công khai không thể ghi đè | Phát hành version mới và thông báo người dùng |

## 19. Bài tập tự kiểm tra

**Câu 1.** mvn deploy kết thúc BUILD SUCCESS với cấu hình plugin mặc định. Có thể ghi RELEASE_SUCCEEDED không?

*Đáp án:* Không. Mặc định plugin chờ tới VALIDATED; deployment có thể vẫn chờ người dùng Publish.

**Câu 2.** Cấu hình Maven plugin nào yêu cầu đợi tới khi Portal báo publish hoàn tất?

*Đáp án:* Bật autoPublish=true và đặt waitUntil=published.

**Câu 3.** API status trả PUBLISHED. Vì sao vẫn cần consumer test?

*Đáp án:* PUBLISHED xác nhận Portal đã công bố; consumer test xác nhận GAV, POM, dependency graph và API có thể được tải và sử dụng từ Maven Central.

**Câu 4.** Vì sao consumer test cần local Maven repository hoặc Gradle cache sạch?

*Đáp án:* Để tránh lấy artifact đã cài hoặc tải từ một lần build trước, qua đó kiểm tra việc resolve thực sự từ repository mục tiêu.

**Câu 5.** Có thể dùng webhook PUBLISHED làm điều kiện duy nhất để đánh dấu release thành công không?

*Đáp án:* Không. Webhook có thể bị lặp hoặc thiếu; hãy dùng nó làm tín hiệu và xác nhận trạng thái bằng Publisher API.

**Câu 6.** Portal đang ở PUBLISHING nhưng CI hết thời gian chờ. Có nên upload lại bundle?

*Đáp án:* Không. Giữ deployment ID và tiếp tục truy vấn trạng thái; upload lại có thể tạo deployment trùng.

**Câu 7.** Portal PUBLISHED nhưng consumer smoke test thất bại. Trạng thái phù hợp là gì?

*Đáp án:* PUBLISHED_BUT_UNVERIFIED; giữ bằng chứng, điều tra và chưa đánh dấu release thành công.

**Câu 8.** Sau khi sửa bug trong artifact đã publish, có thể ghi đè cùng GAV không?

*Đáp án:* Không. Maven Central giữ tính bất biến của release; cần phát hành version mới.

## 20. Tài liệu tham khảo chính thức

- Sonatype Central — Publishing with the Maven Plugin (autoPublish, waitUntil): https://central.sonatype.org/publish/publish-portal-maven/
- Sonatype Central — Portal Publisher API (deployment states/status): https://central.sonatype.org/publish/publish-portal-api/
- Sonatype Central — Central Publisher Portal Guide (validation, publish, webhooks): https://central.sonatype.org/publish/publish-portal-guide/
- Sonatype Central — Immutability of Published Components: https://central.sonatype.org/publish/requirements/immutability/
- Sonatype Central — What Happened to My Deployments?: https://central.sonatype.org/faq/what-happened-to-my-deployments/
- Apache Maven — Dependency Plugin Usage (resolve, dependency tree): https://maven.apache.org/plugins/maven-dependency-plugin/usage.html
- Gradle — Dependency Caching and --refresh-dependencies: https://docs.gradle.org/current/userguide/dependency_caching.html
- Gradle — Managing Dependencies of JVM Projects: https://docs.gradle.org/current/userguide/dependency_management_for_java_projects.html
- Gradle — Declaring Repositories: https://docs.gradle.org/current/userguide/declaring_repositories.html

**Điều cần ghi nhớ:** Build success chỉ xác nhận build; upload success chỉ xác nhận Portal đã nhận bundle; VALIDATED chỉ xác nhận validation. Chỉ khi deployment là PUBLISHED, consumer project độc lập resolve và sử dụng được artifact từ Maven Central, cùng các bằng chứng release được lưu đầy đủ, pipeline mới được ghi RELEASE_SUCCEEDED.
