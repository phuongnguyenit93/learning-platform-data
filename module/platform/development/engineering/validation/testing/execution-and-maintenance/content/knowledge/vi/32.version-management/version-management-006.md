# Quản lý dependency, lockfile và image tag để tái lập

Một đợt kiểm thử chỉ có thể tái lập khi nhóm có thể dựng lại đúng tập dependency, công cụ build và môi trường đã tạo ra kết quả ban đầu. Cùng một commit nhưng resolve được phiên bản thư viện khác, dùng plugin build khác hoặc kéo một container image mới dưới cùng tag có thể tạo hành vi khác. Khi đó, test fail hoặc pass lại trên máy khác không còn là phép so sánh trong cùng điều kiện.

Quản lý dependency, lockfile và image tag giúp biến các thành phần bên ngoài thành đầu vào có thể nhận diện, kiểm tra và phục hồi. Dependency manifest mô tả những gì dự án yêu cầu; lockfile ghi lại phiên bản đã resolve; image digest xác định chính xác nội dung container. Những thông tin này cần đi cùng build metadata và test evidence để người khác có thể tái tạo môi trường, điều tra khác biệt và chạy regression một cách đáng tin cậy.

Trong dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, quản lý phiên bản dependency là một phần của vận hành test suite và CI/CD. Bài học này trình bày cách kiểm soát dependency trực tiếp và bắc cầu, tạo và review lockfile, pin container image, chuẩn hóa toolchain, cập nhật dependency an toàn và lưu bằng chứng đủ để tái lập test run.

## 1. Vì sao dependency version ảnh hưởng đến kết quả kiểm thử?

Test không chỉ kiểm tra source code của ứng dụng. Kết quả còn phụ thuộc vào thư viện runtime, test framework, plugin build, driver, database, broker, browser, container image và công cụ hệ thống.

Một dependency update có thể thay đổi:

- Cách parse hoặc serialize dữ liệu.
- Quy tắc retry, timeout hoặc connection pooling.
- Cách framework discovery và thực thi test.
- Thứ tự hoặc thời điểm xử lý bất đồng bộ.
- Cách thư viện xử lý timezone, locale và encoding.
- TLS defaults, certificate validation hoặc thuật toán mã hóa.
- Query planner, transaction isolation hoặc driver behavior.
- Cách build plugin biên dịch và đóng gói artifact.

Ví dụ, test integration pass ở máy developer nhưng fail trong CI vì hai môi trường resolve phiên bản JDBC driver khác nhau. Nếu chỉ ghi commit SHA mà không lưu resolved dependency graph, việc điều tra sẽ thiếu một phần quan trọng của bối cảnh.

## 2. Phân biệt manifest, version constraint và lockfile

Ba loại dữ liệu thường bị nhầm lẫn:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Dependency manifest | Khai báo dependency mà dự án trực tiếp sử dụng | pom.xml, build.gradle, package.json |
| Version constraint | Giới hạn phiên bản được phép resolve | exact version, range, version catalog constraint |
| Lockfile | Ghi lại phiên bản cụ thể đã resolve, thường gồm dependency bắc cầu | package-lock.json, yarn.lock, pnpm-lock.yaml, Gradle lock state, uv.lock |

Manifest trả lời dự án cần thư viện nào. Constraint trả lời phiên bản nào được chấp nhận. Lockfile ghi lại kết quả resolve cụ thể để các lần cài đặt sau có thể tái tạo cùng dependency graph trong phạm vi công cụ và nguồn package tương ứng.

Không phải hệ sinh thái nào cũng có lockfile theo cùng một định dạng hoặc semantics. Maven thường dựa vào version khai báo, dependencyManagement/BOM và kiểm soát plugin; Gradle có dependency locking và verification; npm, Yarn và pnpm có lockfile riêng. Cần dùng cơ chế chính thức của package manager thay vì tự tạo một file khóa chung.

## 3. Dependency trực tiếp và dependency bắc cầu

Dependency trực tiếp (direct dependency) được khai báo bởi dự án. Dependency bắc cầu (transitive dependency) được kéo vào bởi một dependency khác.

Ví dụ:

~~~text
application
  └── http-client 5.2
       ├── codec-core 2.4
       └── logging-api 1.8
            └── logging-spi 1.3
~~~

Ứng dụng có thể không khai báo logging-spi trực tiếp nhưng thư viện logging-api cần nó. Nếu phiên bản bắc cầu thay đổi, hành vi runtime hoặc khả năng tương thích vẫn có thể thay đổi.

Vì vậy, chỉ pin phiên bản direct dependency là chưa đủ để tái lập hoàn toàn. Cần lưu resolved graph hoặc lockfile có đủ transitive dependencies, đồng thời biết package manager đã áp dụng quy tắc conflict resolution nào.

Khi một thư viện được nâng cấp, review cả dependency graph thay đổi. Một bản nâng direct dependency có thể kéo theo nhiều phiên bản transitive mới hoặc loại bỏ một dependency cũ.

## 4. Chọn chiến lược version constraint

Cách khai báo version ảnh hưởng tới khả năng tái lập và tốc độ cập nhật bảo mật.

| Chiến lược | Ý nghĩa | Nhận xét |
|---|---|---|
| Exact pin | Chọn một phiên bản cụ thể | Dễ dự đoán, cần quy trình update chủ động |
| Bounded range | Cho phép trong một khoảng xác định | Linh hoạt hơn nhưng kết quả resolve có thể đổi nếu không có lock |
| Floating/latest | Luôn lấy phiên bản mới nhất phù hợp | Khó tái lập, không nên dùng cho build kiểm soát |
| Snapshot/dynamic | Cho phép artifact thay đổi dưới cùng version hoặc selector | Có nguy cơ cùng khai báo nhưng nội dung khác |
| Version catalog/BOM | Quản lý version tập trung | Giúp đồng bộ, nhưng cần vẫn khóa kết quả resolve khi công cụ hỗ trợ |

Exact pin không tự bảo đảm artifact bất biến nếu repository cho phép ghi đè cùng tọa độ/version. Cần kết hợp repository policy, checksum hoặc signature verification phù hợp.

Với build và test dùng trong release gate, tránh dùng latest, dynamic version hoặc snapshot có thể thay đổi mà không đổi source. Nếu dự án chủ động dùng version range, lockfile và resolved graph cần được cập nhật, review và lưu cùng run.

## 5. Xác định phạm vi cần khóa

Không phải chỉ thư viện ứng dụng mới ảnh hưởng tới kết quả. Xem xét các nhóm sau:

- Runtime dependencies của ứng dụng.
- Test framework và assertion library.
- Mocking, fixture, test data và property-based testing libraries.
- Build plugins và compiler plugins.
- Code generator và annotation processor.
- Database driver, broker client và SDK của service ngoài.
- Browser driver, browser image và mobile emulator image.
- Docker base image và service container.
- CLI tool, migration tool và schema generator.
- Toolchain như JDK, Node.js, Python và package manager.

Một test suite có thể dùng đúng dependency ứng dụng nhưng chạy khác vì JUnit plugin, pytest plugin hoặc browser image đã đổi. Locking cần bao phủ những công cụ thực sự tham gia vào quá trình build và execution.

## 6. Lockfile bảo vệ điều gì?

Lockfile ghi lại kết quả dependency resolution để các lần cài đặt tiếp theo không tự chọn phiên bản khác trong phạm vi cho phép.

Lockfile hữu ích để:

- Cố định dependency bắc cầu.
- Giữ cùng dependency graph giữa máy developer và CI.
- Làm rõ thay đổi do dependency update.
- Hỗ trợ rollback về graph đã biết.
- Tái tạo môi trường khi điều tra regression.
- Làm đầu vào cho kiểm tra license, vulnerability và SBOM.

Lockfile không tự cố định tất cả yếu tố môi trường. Nó có thể không khóa JDK, OS package, environment variable, container image, external service state hoặc dữ liệu test. Cần quản lý các đầu vào đó riêng.

Lockfile cũng gắn với package manager và version của công cụ. Dùng sai phiên bản manager có thể làm lockfile được viết lại, resolve khác hoặc bỏ qua một số semantics.

## 7. Quy tắc quản lý lockfile

Một quy trình ổn định thường có các quy tắc:

1. Commit lockfile vào source control nếu hệ sinh thái và loại dự án khuyến nghị.
2. Tạo hoặc cập nhật lockfile bằng package manager được dự án chuẩn hóa.
3. Không chỉnh sửa thủ công các entry nếu công cụ có thể tái sinh chúng.
4. Review lockfile cùng manifest trong cùng change.
5. Xác minh lockfile khớp manifest và không có thay đổi ngoài ý muốn.
6. Ghi version package manager dùng để tạo lockfile.
7. Chạy install ở chế độ frozen/immutable/locked trong CI.
8. Lưu resolved dependency graph cho các run cần audit.

Không xóa lockfile chỉ để giải quyết lỗi cài package. Trước tiên xác định lockfile stale, conflict hay không tương thích với package manager. Xóa và resolve lại toàn bộ có thể làm thay đổi nhiều transitive dependencies cùng lúc.

## 8. Tạo và review lockfile trong pull request

Một dependency update nên tạo diff có thể giải thích. Khi review:

- Dependency trực tiếp nào được nâng, hạ hoặc thêm?
- Dependency bắc cầu nào thay đổi theo?
- Có package bị loại bỏ hoặc thay bằng package khác không?
- Có thay đổi major version hoặc API compatibility không?
- Có package mới có license hoặc security advisory cần xem xét không?
- Lockfile có được tạo bởi đúng package manager version không?
- Có thay đổi integrity/checksum không?
- Test nào xác minh các luồng phụ thuộc vào package đó?

Nếu một PR chỉ đổi một version trong manifest nhưng lockfile thay đổi hàng trăm entry, cần đọc dependency graph để hiểu nguyên nhân. Ngược lại, nếu manifest đổi nhưng lockfile không đổi trong khi đáng lẽ phải resolve khác, kiểm tra package manager và chế độ install.

Không chấp nhận lockfile conflict bằng cách chọn toàn bộ một phía mà không resolve lại bằng công cụ. Sau khi merge manifest, chạy lệnh lock/update chuẩn của dự án và review kết quả.

## 9. Ví dụ npm: dùng package-lock và npm ci

Với dự án npm, package.json khai báo dependency trực tiếp và package-lock.json lưu cây dependency cụ thể. Trong CI, npm ci cài theo lockfile và yêu cầu lockfile phù hợp với manifest.

Ví dụ:

~~~json
{
  "name": "validation-service",
  "private": true,
  "scripts": {
    "test": "jest --ci"
  },
  "devDependencies": {
    "jest": "29.7.0",
    "supertest": "6.3.4"
  }
}
~~~

Trong pipeline:

~~~bash
npm ci
npm test
~~~

Không dùng npm install thay cho npm ci trong job xác minh tái lập nếu mục tiêu là cài đúng dependency đã khóa. npm ci có thể fail nếu package.json và package-lock.json không đồng bộ; đó là tín hiệu cần cập nhật lockfile trong change đã review.

Một số tùy chọn cài đặt ảnh hưởng cấu trúc cây dependency, chẳng hạn legacy-peer-deps. Nếu lockfile được tạo với các tùy chọn đó, cần chuẩn hóa và lưu chúng trong cấu hình dự án để CI và máy developer dùng cùng semantics.

Không tự xóa package-lock khi gặp lỗi cài đặt. Kiểm tra Node/npm version, registry, optional dependency và platform trước khi quyết định regenerate lockfile.

## 10. Ví dụ Gradle: dependency locking và version catalog

Gradle có thể quản lý phiên bản tập trung bằng version catalog và khóa kết quả resolve bằng dependency locking.

Ví dụ version catalog:

~~~toml
[versions]
junit = "5.10.2"
mockito = "5.11.0"

[libraries]
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
mockito-core = { module = "org.mockito:mockito-core", version.ref = "mockito" }
~~~

Ví dụ build script:

~~~kotlin
dependencies {
    testImplementation(libs.junit.jupiter)
    testImplementation(libs.mockito.core)
}

dependencyLocking {
    lockAllConfigurations()
}
~~~

Sau khi bật locking, resolve các configuration cần khóa và ghi lock state theo cách Gradle hỗ trợ, ví dụ chạy task phù hợp với tùy chọn ghi lock của dự án. Trong CI, dùng chế độ strict/locked phù hợp với Gradle version và cấu hình để phát hiện dependency graph chưa được khóa hoặc không khớp.

Version catalog giúp quản lý constraint và alias tập trung; nó không thay thế lock state. Cần kiểm tra cả file catalog lẫn lockfile trong pull request.

## 11. Ví dụ Maven: dependencyManagement, BOM và plugin version

Maven thường quản lý version tập trung bằng dependencyManagement hoặc BOM. Ví dụ:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.junit</groupId>
      <artifactId>junit-bom</artifactId>
      <version>5.10.2</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

BOM giúp các module dùng các phiên bản thư viện được thiết kế tương thích. Tuy nhiên, BOM không thay thế việc ghi nhận toàn bộ resolved graph, Maven version, JDK và plugin version.

Khai báo version rõ cho các build plugin quan trọng, tránh để plugin resolution phụ thuộc vào default thay đổi giữa Maven version hoặc parent configuration. Có thể dùng Maven Enforcer để kiểm tra JDK/Maven requirement và quy tắc dependency theo policy.

Khi điều tra, dependency:tree giúp nhìn dependency graph và nguồn kéo dependency bắc cầu. Lưu output này cùng run khi cần so sánh môi trường.

## 12. Kiểm soát package manager và build tool version

Cùng lockfile nhưng package manager khác version có thể diễn giải hoặc cập nhật metadata khác nhau. Chuẩn hóa:

- Maven Wrapper hoặc Gradle Wrapper cho Java build.
- Node version và package manager version cho JavaScript.
- Python version và công cụ lock/install tương ứng.
- Plugin version và build extension.
- Containerized build image hoặc toolchain manifest.
- Checksum của distribution nếu wrapper hỗ trợ verification.

Không dựa vào phiên bản tool cài sẵn trên runner vì image runner có thể được cập nhật độc lập. Pin toolchain trong CI và ghi version thực tế trong build log hoặc metadata.

Wrapper cũng cần được bảo vệ: distribution URL phải đáng tin cậy và checksum verification được bật khi công cụ hỗ trợ. Một wrapper script cố định nhưng tải distribution không xác minh vẫn có thể nhận nội dung khác từ nguồn bị thay đổi.

## 13. Dependency verification bằng checksum và signature

Version cố định xác định tọa độ artifact, nhưng repository có thể bị cấu hình sai hoặc artifact có thể bị thay thế. Integrity verification giúp phát hiện nội dung không khớp.

Các cơ chế thường dùng:

- Checksum/hash được package manager lưu trong lockfile.
- Gradle dependency verification metadata.
- Checksum verification cho build tool distribution.
- Repository signature hoặc artifact signing theo chính sách.
- Registry có immutability và audit log.
- Provenance/attestation cho artifact được phát hành nội bộ.

Hash chỉ có ý nghĩa nếu giá trị tham chiếu được lấy từ nguồn đáng tin cậy. Không tự cập nhật checksum chỉ để làm build pass khi checksum mismatch; trước hết xác minh artifact, repository và nguồn phát hành.

Với package nội bộ, áp dụng quy tắc không ghi đè cùng version. Mỗi build artifact nên có version duy nhất hoặc immutable coordinate.

## 14. Quản lý repository và registry

Nguồn tải package cũng là một phần của môi trường. Hai CI runner có thể resolve cùng version string từ hai registry khác nhau và nhận metadata hoặc artifact khác nhau nếu nguồn không được kiểm soát.

Nên xác định:

- Registry/repository được phép sử dụng.
- Mirror/proxy nội bộ và fallback behavior.
- TLS và certificate trust.
- Authentication qua secret manager.
- Chính sách cache và retention.
- Quy tắc không ghi đè release artifact.
- Audit log và khả năng truy xuất package.
- Cách xử lý khi upstream registry không khả dụng.

Không ghi token registry vào manifest hoặc lockfile. CI nên lấy credential từ secret store và không in ra log. Khi package được mirror nội bộ, ghi rõ repository identity và cách đồng bộ để điều tra trường hợp artifact khác nhau.

## 15. Tránh dynamic version và mutable artifact trong test gate

Các khai báo như latest, version range không lock, SNAPSHOT hoặc dynamic selector có thể làm cùng commit resolve dependency khác ở hai thời điểm.

Hậu quả:

- Test pass hôm nay nhưng fail ngày mai mà source không đổi.
- Không tái tạo được failure từ artifact đã lưu.
- Cache CI giữ package cũ trong khi runner mới tải package khác.
- Security scan cho kết quả khác nhau giữa các lần build.
- Khó xác định dependency update nào tạo regression.

Nếu cần dùng snapshot trong phát triển nội bộ, cần repository policy và metadata rõ ràng. Với release candidate và regression gate, ưu tiên artifact bất biến và lockfile/graph đã review. Không dùng tag động hoặc version selector trôi nổi trong job có vai trò chứng minh chất lượng phát hành.

## 16. Container image tag không đồng nghĩa nội dung bất biến

Container image thường được tham chiếu bằng tag, ví dụ:

~~~text
postgres:16
node:22
company/test-runner:stable
~~~

Tag là nhãn có thể được registry di chuyển sang image khác. Cùng lệnh kéo image có thể nhận digest khác vào thời điểm khác.

Digest nhận diện nội dung image theo content hash. Ví dụ minh họa:

~~~text
postgres:16.4@sha256:<manifest-digest>
~~~

Trong môi trường cần tái lập, ghi image reference kèm digest. Tag vẫn hữu ích cho người đọc và quy trình cập nhật, còn digest xác định chính xác nội dung đã chạy.

Không dùng latest hoặc stable làm định danh duy nhất cho môi trường kiểm thử có yêu cầu truy vết. Nếu vẫn dùng tag để thuận tiện, pipeline cần resolve và lưu digest thực tế.

## 17. Pin image digest trong Dockerfile và Compose

Ví dụ Dockerfile:

~~~dockerfile
FROM eclipse-temurin:21-jre@sha256:<approved-digest>

WORKDIR /app
COPY build/libs/service.jar /app/service.jar
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
~~~

Ví dụ Docker Compose:

~~~yaml
services:
  database:
    image: postgres:16.4@sha256:<approved-digest>
    environment:
      POSTGRES_DB: testdb
      POSTGRES_USER: test
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    external: true
~~~

Digest trong ví dụ là placeholder; phải thay bằng digest đã xác minh từ registry được phê duyệt. Secret db_password phải được provision trong môi trường chạy trước khi Compose khởi động. Mật khẩu thực tế không được commit vào Compose file hoặc log.

Nếu image là multi-platform manifest, digest có thể nhận diện manifest index; runtime sau đó chọn image con theo architecture. Muốn tái lập ở mức platform, ghi cả digest/index và platform thực tế như linux/amd64 hoặc linux/arm64. Khi cần tái lập byte-for-byte trên một kiến trúc, xác định rõ platform-specific manifest.

## 18. Ghi nhận base image và image của service dependency

Một test integration có thể chạy application image cùng database, broker, cache, mock server và browser container. Mỗi image đều ảnh hưởng kết quả.

Run metadata nên ghi:

- Image repository và tag dễ đọc.
- Digest đã resolve.
- Platform/architecture.
- Registry nguồn.
- Build args không nhạy cảm.
- Image build revision hoặc source commit nếu là image nội bộ.
- Runtime/container engine version khi cần.
- Service health/readiness state.

Không chỉ pin application image mà để database:latest hoặc browser:stable. Một thay đổi ở database image có thể làm thay đổi query plan, collation, default config hoặc transaction behavior và khiến test khác đi.

## 19. Kiểm soát Docker build context và base image update

Pin digest giúp xác định base image, nhưng image build vẫn có thể thay đổi nếu build context hoặc lệnh build không xác định.

Cần kiểm soát:

- Dockerfile revision.
- Build context và file được copy.
- .dockerignore.
- Build arguments.
- Target platform.
- Package install command và package repository.
- Timestamp hoặc metadata được nhúng vào image.
- Multi-stage build dependencies.
- BuildKit/build engine version nếu ảnh hưởng.
- Digest của base image và output image.

Tránh lệnh cài package không pin version trong Dockerfile nếu cần tái lập. Với OS package manager, dùng snapshot repository hoặc cơ chế version pin phù hợp; repository rolling có thể trả package mới dù Dockerfile không đổi.

## 20. Chuẩn hóa runtime và hệ điều hành

Lockfile không khóa runtime. Một project có thể resolve cùng package nhưng chạy khác dưới JDK, Node, Python, libc hoặc OS image khác.

Ghi nhận và kiểm soát:

- JDK vendor/version/distribution.
- Node/Python runtime và package manager.
- OS/container base image digest.
- Architecture và platform.
- Locale, timezone và encoding.
- CA certificate bundle.
- System libraries và native dependencies.
- Browser và driver version.
- Environment variable ảnh hưởng behavior.
- Kernel/cgroup/resource limits nếu test phụ thuộc.

Không đưa secret vào metadata. Có thể lưu config profile, tên secret reference hoặc version identifier thay vì giá trị bí mật.

## 21. Cấu hình test environment như một artifact

Test environment thường được dựng từ nhiều file: Compose, Helm values, Kubernetes manifest, Terraform module hoặc pipeline config. Những file này cần được version hóa và gắn revision với test run.

Một environment manifest có thể ghi:

~~~yaml
environment:
  manifest_revision: qa-env-2026.12.3
  platform: linux/amd64
  runtime:
    jdk: "21.0.5"
    node: "22.11.0"
  images:
    app:
      reference: registry.example.internal/app:test-18420
      digest: sha256:<approved-digest>
    database:
      reference: postgres:16.4
      digest: sha256:<approved-digest>
  configuration:
    profile: integration
    timezone: UTC
    locale: en_US.UTF-8
~~~

Các digest là placeholder minh họa. Manifest không nên chứa password, token hoặc private key. Thay vào đó, ghi secret reference/version theo policy để biết credential set nào đã được dùng mà không lộ giá trị.

## 22. Tái lập dependency graph và image trong CI

Pipeline nên dùng cùng cách cài dependency và resolve image giữa các lần chạy:

1. Checkout đúng commit.
2. Dùng toolchain version đã pin.
3. Kiểm tra manifest và lockfile đồng bộ.
4. Cài dependency ở chế độ frozen/locked.
5. Xác minh checksum/signature theo policy.
6. Resolve container image và ghi digest.
7. Dựng service dependency theo manifest.
8. Chờ readiness trước khi chạy test.
9. Thu resolved dependency graph và environment manifest.
10. Gắn các metadata đó với run ID và test report.

Nếu lockfile mismatch, gate nên fail để yêu cầu cập nhật có review. Không để CI tự sửa lockfile trong workspace rồi chạy test trên một dependency graph không có trong commit.

## 23. Cache tăng tốc nhưng không thay thế lockfile

Dependency cache giúp giảm thời gian tải và cài package. Cache không phải nguồn chân lý của dependency version.

Cần lưu ý:

- Cache key nên bao gồm lockfile hash và toolchain version.
- Không dùng cache key quá rộng giữa các nhánh hoặc runtime khác nhau.
- Cache corruption phải được phát hiện và có thể xóa an toàn.
- Không để cache chứa artifact thay đổi dưới cùng tọa độ mà không xác minh integrity.
- Khi cache miss, build vẫn phải resolve đúng theo lockfile và registry policy.
- Cache hit không thay thế bước kiểm tra lockfile consistency.

Một cache được tạo từ dependency graph cũ không nên khiến CI bỏ qua cập nhật trong lockfile. Cache cần là tối ưu hiệu năng; kết quả cài đặt phải vẫn được xác định bởi manifest, lockfile và package manager.

## 24. Cập nhật dependency có kiểm soát

Không nên giữ dependency cũ vô thời hạn chỉ để build ổn định. Dependency update cần diễn ra thường xuyên, có đánh giá tác động và bằng chứng.

Một quy trình:

1. Chọn dependency hoặc nhóm liên quan.
2. Kiểm tra release notes, deprecation và breaking changes.
3. Kiểm tra vulnerability, license và compatibility.
4. Tạo branch/PR cập nhật manifest và lockfile.
5. Review dependency graph diff.
6. Chạy unit, integration, contract và regression tests phù hợp.
7. Kiểm tra runtime/resource/performance nếu thay đổi có thể ảnh hưởng.
8. Cập nhật container digest nếu image thay đổi.
9. Lưu evidence và phê duyệt.
10. Merge và theo dõi sau triển khai.

Tách update lớn thành nhóm có thể điều tra. Nếu nâng framework, plugin và runtime cùng lúc, khi test fail sẽ khó xác định yếu tố gây lỗi.

## 25. Tự động hóa update nhưng giữ quyền review

Dependabot, Renovate hoặc bot nội bộ có thể tạo pull request khi dependency có bản mới. Automation hữu ích để giảm công việc theo dõi, nhưng không nên tự động merge mọi update chỉ vì test hiện tại pass.

Đặt policy theo loại dependency:

- Patch update của thư viện ít rủi ro có thể dùng auto-merge sau gate nghiêm ngặt.
- Minor update cần review compatibility và changelog theo mức ảnh hưởng.
- Major update cần kế hoạch migration và test scope rộng hơn.
- Build plugin, test framework, database driver và runtime cần kiểm tra riêng.
- Security update khẩn cấp có thể dùng luồng ưu tiên, nhưng vẫn cần verification và rollback plan.

Bot phải cập nhật lockfile bằng package manager đúng version. Review cần thấy cả manifest diff, lockfile diff, changelog và kết quả pipeline.

## 26. Quản lý dependency vulnerability và license

Tái lập không có nghĩa là giữ nguyên dependency dễ bị khai thác. Một dependency đã khóa vẫn có thể chứa lỗ hổng hoặc license không phù hợp.

Quy trình nên gồm:

- Scan dependency trực tiếp và bắc cầu.
- Tạo SBOM cho artifact hoặc build khi policy yêu cầu.
- Theo dõi advisory và severity.
- Xác định package nào thực sự được resolve vào runtime/test image.
- Đánh giá exploitability và exposure.
- Lập kế hoạch nâng cấp hoặc mitigation.
- Lưu scan result gắn với commit, lockfile và image digest.

Không dùng một kết quả scan cũ để kết luận dependency hiện tại an toàn nếu graph đã đổi. Không bỏ qua dependency chỉ vì nó là test-only; test tool cũng chạy trong CI và có thể ảnh hưởng môi trường build.

## 27. Lưu bằng chứng version để tái tạo một test run

Mỗi run cần đủ metadata để tìm lại chính xác các đầu vào:

- Commit SHA và build artifact digest.
- Dependency manifest revision.
- Lockfile hash và package manager version.
- Resolved dependency graph hoặc dependency report.
- Build tool và runtime version.
- Dockerfile/environment manifest revision.
- Image reference, digest và platform.
- Test suite revision và selection manifest.
- Registry/repository identity.
- Config profile và secret reference/version.
- Run ID, timestamp và CI runner identity.

Không cần sao chép toàn bộ dependency metadata vào phần tổng kết ngắn. Có thể lưu artifact manifest và liên kết từ test report. Điều quan trọng là dữ liệu tồn tại, có retention phù hợp và được gắn đúng run.

## 28. Điều tra khi cùng commit cho kết quả khác nhau

Khi cùng commit có kết quả khác giữa hai run, so sánh theo thứ tự:

1. Lockfile hash và resolved dependency graph.
2. Package manager, build plugin và runtime version.
3. Image digest và platform.
4. Environment manifest và configuration profile.
5. Registry/mirror và artifact integrity.
6. Test data, seed, fixture và namespace.
7. Runner resource, concurrency và scheduling.
8. External dependency state và service health.
9. Test report, attempt history và failure signature.

Nếu các đầu vào khác nhau, trước tiên xác định khác biệt nào có thể giải thích kết quả. Nếu tất cả đầu vào được kiểm soát nhưng kết quả vẫn khác, điều tra nondeterminism trong test hoặc sản phẩm.

Không kết luận test flaky chỉ vì cùng commit có kết quả khác. Một dependency drift hoặc image tag bị di chuyển có thể là nguyên nhân cụ thể.

## 29. Rollback dependency và image an toàn

Khi update tạo regression, rollback cần đưa môi trường về tập đầu vào đã biết, không chỉ hạ một package đơn lẻ.

Kiểm tra:

- Manifest và lockfile revision trước update.
- Image digest cũ đã được lưu và còn tồn tại trong registry.
- Runtime/toolchain version cũ.
- Compatibility của dữ liệu đã được migration.
- Dependency graph có bị package khác ép nâng lại không.
- Có security advisory khiến rollback không được phép không.
- Regression test xác nhận hành vi được phục hồi.
- Rollback có tạo thêm drift ở môi trường khác không.

Không rollback database schema hoặc dữ liệu chỉ bằng cách đổi image tag. Nếu update có migration, cần quy trình migration/restore riêng và bằng chứng tương thích.

## 30. Versioning test environment và service fixtures

Service dependency trong test environment cần được quản lý như một phần của test suite:

- Database image và initialization scripts.
- Broker image, protocol và configuration.
- Mock server image và contract fixture.
- Browser/driver image.
- Test data generator và seed.
- Schema migration tool.
- Sidecar proxy hoặc fault injection service.

Khi một fixture hoặc service image thay đổi, đánh giá suite nào bị ảnh hưởng và cập nhật manifest. Không dùng cùng tag cho hai image có nội dung khác nhau theo thời gian. Với image nội bộ, tạo tag có ý nghĩa như build number/commit nhưng vẫn lưu digest để định danh chính xác.

## 31. Những lỗi thường gặp

**Chỉ pin direct dependency:** transitive graph vẫn thay đổi. Khóa hoặc lưu resolved graph.

**Không commit lockfile:** mỗi máy có thể resolve khác nhau. Dùng lockfile theo policy của hệ sinh thái.

**Sửa lockfile bằng tay:** dễ tạo trạng thái không hợp lệ. Dùng package manager chuẩn và review diff.

**Dùng npm install trong CI thay cho npm ci:** lockfile có thể bị cập nhật hoặc resolve khác theo mục tiêu job. Dùng chế độ frozen phù hợp.

**Dùng latest hoặc SNAPSHOT trong release gate:** cùng commit có thể nhận artifact mới. Dùng version/artifact bất biến.

**Chỉ pin image tag:** tag có thể được di chuyển. Lưu digest và platform.

**Pin image nhưng bỏ quên service dependency:** database hoặc broker thay đổi làm test khác. Quản lý mọi image trong environment manifest.

**Không pin build plugin/toolchain:** cùng source nhưng build khác. Dùng wrapper và ghi version.

**Cache là nguồn sự thật:** cache cũ che lockfile drift. Dùng cache key theo lockfile/toolchain và vẫn xác minh integrity.

**Tự động merge mọi dependency bot PR:** bỏ qua breaking change và rủi ro. Phân loại update và áp dụng gate theo mức ảnh hưởng.

**Lưu secret trong metadata:** làm lộ credential. Chỉ lưu secret reference/version đã được phê duyệt.

**Không lưu resolved graph:** không thể giải thích môi trường đã chạy. Lưu dependency report và image digest theo run.

## 32. Checklist quản lý dependency và image version

**Khai báo và khóa dependency**

- [ ] Dependency trực tiếp có version constraint được review.
- [ ] Dependency bắc cầu được khóa hoặc lưu resolved graph.
- [ ] Lockfile được commit và đồng bộ với manifest.
- [ ] Package manager version được chuẩn hóa.
- [ ] CI dùng chế độ frozen/locked.
- [ ] Checksum/signature verification được áp dụng theo policy.
- [ ] Repository và registry được kiểm soát.

**Container và toolchain**

- [ ] Base image và service image có digest.
- [ ] Platform/architecture được ghi nhận.
- [ ] Không dùng mutable tag làm định danh duy nhất.
- [ ] Build tool, plugin và runtime có version rõ.
- [ ] OS package và build context có thể truy vết.
- [ ] Environment manifest không chứa secret.

**Update và bảo mật**

- [ ] Dependency update có PR và lockfile diff.
- [ ] Breaking change và release notes được review.
- [ ] Unit/integration/regression tests chạy phù hợp.
- [ ] Vulnerability/license scan được cập nhật.
- [ ] SBOM hoặc provenance được lưu khi policy yêu cầu.
- [ ] Rollback revision và image digest có thể truy xuất.

**Bằng chứng run**

- [ ] Ghi commit SHA, lockfile hash và resolved graph.
- [ ] Ghi build toolchain và runtime version.
- [ ] Ghi image digest và platform.
- [ ] Ghi environment manifest, test suite và selection revision.
- [ ] Liên kết metadata với run ID và artifact manifest.

## 33. Nguyên tắc vận hành

Quản lý dependency, lockfile và image tag để tái lập cần tuân thủ các nguyên tắc sau:

1. **Khóa toàn bộ graph cần thiết:** xem xét dependency trực tiếp, bắc cầu, plugin và test tool.
2. **Dùng lockfile đúng hệ sinh thái:** tạo bằng package manager chuẩn và review cùng manifest.
3. **Chuẩn hóa toolchain:** kiểm soát package manager, build tool, runtime và plugin.
4. **Xác minh artifact:** dùng checksum, signature hoặc registry policy đáng tin cậy.
5. **Pin image bằng digest:** tag chỉ là nhãn dễ đọc, digest xác định nội dung.
6. **Ghi platform:** xác định architecture và image manifest thực tế.
7. **Quản lý update có kiểm soát:** đọc changelog, scan security và chạy regression.
8. **Dùng cache như tối ưu:** lockfile và integrity verification vẫn là nguồn quyết định.
9. **Lưu bằng chứng theo run:** ghi lockfile hash, resolved graph, image digest và environment manifest.
10. **Rollback có căn cứ:** phục hồi cả tập đầu vào tương thích và xác minh lại bằng test.

Một test run có thể tái lập khi nhóm biết chính xác source revision, dependency graph, toolchain, container image và cấu hình đã được sử dụng. Khi những đầu vào này được khóa, review và lưu cùng artifact, nhóm có thể so sánh các lần chạy trong cùng điều kiện, điều tra regression do dependency drift và phục hồi một môi trường kiểm thử đã biết.
