# Vai trò của IDE, CI và môi trường chạy trong việc diễn giải kết quả

> **Chương: Công cụ và tích hợp** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Một test pass trên máy cá nhân nhưng fail trong CI không tự động có nghĩa CI sai hoặc sản phẩm có defect. Kết quả kiểm thử chịu ảnh hưởng bởi cách IDE khởi chạy test, lệnh build, JDK, dependency, biến môi trường, dữ liệu, clock, timezone, mức tài nguyên và mức song song. Container giúp đóng gói một phần môi trường nhưng không bảo đảm mọi yếu tố giống nhau; runtime thực tế còn có cấu hình, quyền, network và dịch vụ bên ngoài. Muốn diễn giải kết quả đúng, cần biết test đã chạy ở đâu, bằng công cụ nào, với phiên bản và điều kiện gì, đồng thời thu thập evidence đủ để so sánh các lần chạy. Bài học này hướng dẫn phân biệt local/IDE/CI/container/runtime, nhận diện nguyên nhân khác biệt và thiết lập cách ghi nhận có thể tái hiện.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của IDE, build tool, CI runner, container và runtime trong quá trình thực thi test.
2. Phân biệt test result với môi trường và cách test được khởi chạy.
3. So sánh local terminal, IDE, CI, container và runtime triển khai theo các yếu tố có thể làm thay đổi kết quả.
4. Kiểm tra JDK/JVM, build tool, dependency graph và cấu hình compiler/test runner.
5. Nhận diện ảnh hưởng của environment variables, secrets, profiles và feature flags.
6. Phân tích lỗi chỉ xuất hiện khi chạy song song hoặc khi giới hạn tài nguyên thay đổi.
7. Kiểm soát clock, timezone, locale, filesystem và network assumptions.
8. Thu thập test evidence và metadata để tái hiện, đối chiếu và phân loại failure.
9. Dùng quy trình điều tra có thứ tự khi kết quả local, IDE, CI và runtime khác nhau.
10. Tránh kết luận vội vàng từ một lần chạy hoặc từ nhãn “works on my machine”.

## 2. Công cụ và môi trường ảnh hưởng tới kết quả như thế nào?

Kết quả test không chỉ phụ thuộc vào source code. Có thể mô tả một lần chạy bằng tập hợp:

\[
\text{Result} = f(\text{code},\text{test},\text{toolchain},\text{config},
\text{data},\text{runtime},\text{resources},\text{timing})
\]

Đây là mô hình tư duy: cùng code và test nhưng khác JDK, dependency, config hoặc timing vẫn có thể cho kết quả khác.

### 2.1. Các thành phần cần phân biệt

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| IDE | Soạn code, cấu hình project và khởi chạy test | IntelliJ IDEA, Eclipse, VS Code |
| Build tool | Resolve dependency, compile, test và đóng gói | Gradle, Maven |
| Test runner | Phát hiện và thực thi test | JUnit, TestNG, pytest |
| Local environment | Máy và cấu hình của developer | JDK cài trên máy, biến môi trường, database local |
| CI system | Tự động chạy pipeline theo commit/build | Runner, agent, job, cache và artifact |
| Container | Đóng gói filesystem, process và dependency ở mức cấu hình | Docker image |
| Runtime | Môi trường thực thi ứng dụng/test sau khi build | JVM, OS, network, database, service |
| External dependency | Hệ thống ngoài được gọi trong test | Payment sandbox, identity provider, message broker |

IDE thường là giao diện điều khiển. Khi bấm Run, IDE có thể dùng JDK, classpath, working directory và environment khác với lệnh build chuẩn. CI có thể chạy cùng Gradle nhưng trên runner khác, với biến môi trường và mức song song khác. Container có thể cố định image nhưng vẫn dùng kernel, CPU, clock và network của host.

### 2.2. Một kết quả chỉ có ý nghĩa trong phạm vi lần chạy

Thay vì ghi “test pass”, nên ghi:

- Test nào và phiên bản test nào?
- Commit/build nào?
- Chạy bằng lệnh hoặc run configuration nào?
- JDK và build tool version nào?
- Environment/profile nào?
- Test chạy riêng hay song song?
- Dependency nào là thật, mock, fake hoặc sandbox?
- Kết quả được quan sát ở thời điểm và điểm quan sát nào?

Nếu thiếu các dữ kiện này, việc so sánh local và CI dễ dựa trên giả định.

## 3. So sánh local, IDE, CI, container và runtime

| Nơi chạy | Đặc điểm thường gặp | Khác biệt có thể ảnh hưởng test | Evidence cần lưu |
| --- | --- | --- | --- |
| Local terminal | Dùng shell và toolchain cài trên máy | JDK mặc định, PATH, working directory, file tồn dư | Lệnh, version, env đã lọc, log |
| IDE | Có run configuration và project model riêng | JDK của IDE/project, classpath, VM options, env, working directory | Run configuration, test output, IDE/build version |
| CI runner | Máy/agent dùng chung hoặc ephemeral | Image, cache, secrets, resource quota, parallel workers | Job ID, runner image, pipeline log, artifact |
| Container | Image và filesystem được đóng gói | Image tag, mount, user, network, timezone, CPU/memory limits | Image digest, container config, logs |
| Runtime triển khai | Cấu hình gần hoặc đúng production | Runtime version, secret, feature flag, service topology, data | Release/build ID, config version, trace/metric |

### 3.1. Local terminal

Máy developer thường có:

- Nhiều JDK hoặc build tool version.
- Cache dependency đã tồn tại.
- File cấu hình cá nhân.
- Database/cache/container đang chạy từ trước.
- Biến môi trường được đặt trong profile shell.
- Dữ liệu hoặc file còn sót từ lần chạy cũ.

Một test pass local có thể đang vô tình sử dụng dependency đã cache, biến môi trường không được ghi nhận hoặc dữ liệu không có trong CI.

### 3.2. IDE

IDE có thể chạy test theo hai cách:

- Dùng build tool của project để thực thi.
- Dùng runner tích hợp của IDE với cấu hình riêng.

Các thiết lập cần xem:

- Project SDK và module SDK.
- JRE dùng cho test run configuration.
- VM options và system properties.
- Environment variables.
- Working directory.
- Classpath/module path.
- Test filters và test discovery.
- Delegate build/run action sang Gradle/Maven hay dùng runner của IDE.

Nếu IDE chạy JUnit trực tiếp nhưng CI chạy Gradle task với forked JVM, hai lần chạy có thể khác classpath, lifecycle, JVM arguments và thứ tự test.

### 3.3. CI runner

CI thường tạo môi trường từ pipeline definition:

- Runner/agent và image.
- Checkout depth và source revision.
- Cache dependency.
- JDK/build tool.
- Environment variables và secrets.
- Test shards, workers và retry policy.
- Service containers như database hoặc broker.
- Timeout, CPU/memory quota và artifact retention.

CI fail có thể do product defect, test defect, cấu hình pipeline, resource starvation hoặc dependency không sẵn sàng. Cần phân loại bằng evidence thay vì gắn nhãn “CI issue”.

### 3.4. Container

Container giúp kiểm soát:

- Base image và package.
- JDK/runtime.
- Dependency cài trong image.
- User và filesystem permissions.
- Working directory và entrypoint.

Nhưng container không tự cố định mọi yếu tố:

- Kernel và một phần hành vi OS đến từ host.
- CPU/memory quota và scheduling phụ thuộc host/runtime.
- Network, DNS, port mapping và external service có thể khác.
- Volume mount có thể đưa file từ host vào.
- Clock/timezone có thể được cấu hình hoặc kế thừa.
- Image tag có thể trỏ tới nội dung thay đổi nếu không pin digest.

### 3.5. Runtime triển khai

Runtime có thể khác test environment về:

- JVM/OS hoặc runtime patch version.
- Memory, CPU, thread pool và connection pool.
- Secrets, feature flags và configuration profile.
- Network topology, DNS, TLS và identity.
- Database schema/data volume.
- Cache, queue, scheduler và background workers.
- Observability sampling và log level.

Một test pass trên CI không chứng minh hành vi production nếu các điều kiện quan trọng khác nhau. Cần ghi rõ mức đại diện của test environment.

## 4. JDK, JVM và build tool version

Version toolchain có thể thay đổi cách compile, load class, thực thi test và resolve dependency.

### 4.1. Phân biệt JDK và JVM

- **JDK:** bộ công cụ phát triển, bao gồm compiler và runtime cần thiết.
- **JVM:** máy ảo thực thi bytecode Java.
- **Java language level:** phiên bản cú pháp/ngôn ngữ được compiler chấp nhận.
- **Target bytecode:** phiên bản bytecode được tạo ra.
- **Runtime version:** JVM thực tế chạy ứng dụng/test.

Project có thể compile với toolchain mới nhưng target bytecode cũ; cũng có thể IDE compile theo JDK khác CI. Cần xác minh cả compiler toolchain lẫn JVM chạy test.

### 4.2. Những khác biệt JDK thường gặp

- API có mặt ở JDK mới nhưng không có ở runtime mục tiêu.
- Thay đổi garbage collection hoặc memory behavior.
- TLS, certificate store và security defaults.
- Charset/locale/timezone defaults.
- Reflection/module access và warning/error.
- Compiler diagnostics hoặc annotation processing.
- Native library compatibility.

Không giả định chỉ cần cùng major version là mọi hành vi giống nhau. Ghi cả vendor/build khi vấn đề phụ thuộc runtime cụ thể.

### 4.3. Kiểm tra version từ terminal

Ví dụ lệnh kiểm tra:

```bash
java -version
javac -version
./gradlew --version
./gradlew test
```

Trên Windows, wrapper thường có tên gradlew.bat; trên Unix-like systems có thể chạy ./gradlew. Dùng wrapper của repository giúp kiểm soát Gradle version, nhưng không tự bảo đảm JDK giống nhau.

### 4.4. Toolchain và project SDK

Một dự án nên khai báo JDK/toolchain có chủ đích thay vì phụ thuộc JDK mặc định của máy:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}
```

Đây là ví dụ Gradle Kotlin DSL. Phiên bản cần dùng phải theo yêu cầu thực tế của dự án. IDE, local terminal và CI phải được cấu hình để tôn trọng toolchain đó.

## 5. Dependency versions và dependency resolution

Hai máy có thể dùng cùng source nhưng classpath khác nhau.

### 5.1. Vì sao dependency khác nhau?

- Version khai báo dạng range hoặc dynamic version.
- Lockfile/lock state không được dùng hoặc không đồng bộ.
- Cache dependency cũ.
- Repository/mirror khác nhau.
- Transitive dependency được resolve khác.
- Plugin/build script version khác.
- Dependency snapshot hoặc artifact thay đổi nội dung.

### 5.2. Dependency trực tiếp và bắc cầu

Một module khai báo thư viện A, nhưng A kéo theo B và C. Nếu version của B thay đổi, hành vi test có thể đổi dù build file không sửa trực tiếp B.

Nên:

- Pin version theo chính sách dự án.
- Dùng dependency locking/version catalog khi phù hợp.
- Kiểm tra dependency insight/tree khi có conflict.
- Lưu build scan hoặc resolved dependency report nếu công cụ hỗ trợ.
- Không dùng cache như nguồn chân lý về dependency.

### 5.3. Ví dụ kiểm tra dependency tree

```bash
./gradlew dependencies
./gradlew dependencyInsight --dependency junit
```

Tên configuration và task phụ thuộc build. Mục tiêu là xem version thực tế được resolve, không chỉ version ghi trong một dòng khai báo.

### 5.4. Test runner và plugin version

JUnit, Gradle Test, Maven Surefire/Failsafe hoặc plugin tương ứng có thể ảnh hưởng:

- Test discovery.
- Parallel execution.
- Forked JVM.
- Lifecycle và setup/teardown.
- Retry/quarantine.
- Report format.

Nếu IDE dùng test runner tích hợp còn CI dùng build plugin, hãy xác định chúng có cùng engine, extension và lifecycle không.

## 6. Environment variables, profiles và secrets

Environment variables có thể điều khiển endpoint, profile, feature flag, credentials, locale hoặc hành vi của ứng dụng.

### 6.1. Những biến thường ảnh hưởng test

- APP_ENV, SPRING_PROFILES_ACTIVE hoặc profile tương đương.
- DATABASE_URL và connection options.
- API_BASE_URL hoặc service endpoint.
- FEATURE_* flags.
- TZ, LANG, LC_ALL.
- JVM_OPTS, JAVA_TOOL_OPTIONS.
- Proxy, truststore và certificate paths.
- Timeout, retry count và worker count.

Tên biến cụ thể phụ thuộc ứng dụng. Không giả định mọi dự án dùng cùng quy ước.

### 6.2. Khác profile có thể thay đổi logic

Ví dụ:

- Local dùng fake payment gateway.
- CI dùng payment sandbox.
- Production dùng provider thật.
- Một feature flag chỉ bật ở staging.
- Profile local bỏ qua email hoặc scheduler.

Test pass local có thể chưa chạy đường code mà CI/runtime sử dụng. Cần ghi profile và dependency mode trong report.

### 6.3. Secrets và credential

CI có thể cấp secret qua secret store trong khi local dùng file cấu hình cá nhân. Lỗi authentication hoặc authorization có thể do:

- Secret thiếu/hết hạn.
- Scope/role khác.
- Certificate không có.
- Endpoint trỏ sai môi trường.
- Clock lệch làm token chưa hợp lệ hoặc hết hạn.

Không in secret, token hoặc password vào log. Khi thu thập evidence, chỉ ghi tên secret reference/version hoặc trạng thái được phép, không ghi giá trị.

### 6.4. Ghi lại cấu hình an toàn

Có thể ghi:

- Tên profile.
- Danh sách tên biến có liên quan.
- Giá trị không nhạy cảm.
- Secret reference/version nếu được phép.
- Hash hoặc fingerprint của config artifact khi cần.

Không dump toàn bộ environment variables vào bug report hoặc CI artifact nếu có nguy cơ lộ credential.

## 7. Parallelism, thread và thứ tự thực thi

Test chạy tuần tự có thể pass nhưng chạy song song lại fail.

### 7.1. Các nguồn khác biệt

- Test cùng ghi một record/file/cache key.
- Fixture mutable dùng chung.
- Global state hoặc singleton.
- Port/network resource bị tranh chấp.
- Test dùng chung account hoặc mailbox.
- Database connection pool quá nhỏ.
- Background job và test cùng cập nhật state.
- Test runner chia shard làm thay đổi thứ tự.

### 7.2. Phân biệt parallelism của các lớp

- Parallel test methods trong một JVM/process.
- Fork nhiều JVM/process.
- Nhiều worker/container trên CI.
- Nhiều job/pipeline chạy cùng lúc.
- Nhiều request đồng thời trong một test concurrency.

Mỗi kiểu có phạm vi shared state khác nhau. Static variable có thể dùng chung trong cùng JVM nhưng không dùng chung giữa hai process; database hoặc cache bên ngoài vẫn có thể bị chia sẻ giữa mọi worker.

### 7.3. Cách điều tra

1. Chạy test fail riêng.
2. Chạy suite tuần tự.
3. Chạy suite với thứ tự ngẫu nhiên nếu runner hỗ trợ.
4. Chạy parallel với số worker thấp rồi tăng dần.
5. Ghi worker ID, test ID và resource namespace.
6. Kiểm tra shared fixture, database, file, cache, queue và cleanup.

Nếu chỉ fail khi parallel, không vội tắt parallel vĩnh viễn. Tìm state tranh chấp hoặc concurrency defect; chỉ serialize test khi resource độc quyền thực sự không thể cô lập và lý do được ghi rõ.

### 7.4. Parallelism làm thay đổi áp lực tài nguyên

Nhiều test đồng thời có thể làm:

- Cạn connection pool.
- Đạt rate limit của provider.
- Tăng latency hoặc timeout.
- Thiếu memory/CPU.
- Gây lock contention.
- Làm scheduler/background worker chậm.

Một test timeout trong CI có thể là lỗi hiệu năng/resource saturation, không nhất thiết là assertion sai. Cần đối chiếu metrics và giới hạn runner.

## 8. Clock, timezone, locale và lịch

Thời gian hệ thống có thể ảnh hưởng đến token, deadline, ngày nghiệp vụ, scheduler và assertion.

### 8.1. Timezone khác nhau

Local máy developer có thể dùng Asia/Ho_Chi_Minh, trong khi container/CI dùng UTC. Một timestamp cùng thời điểm có thể hiển thị thành ngày khác nếu chuyển qua midnight.

Ví dụ:

- Event lưu lúc 17:30 UTC.
- Tại UTC+7 là 00:30 ngày hôm sau.
- Assertion so sánh ngày theo timezone local có thể khác CI.

Quy tắc tốt là lưu/trao đổi thời điểm theo UTC khi contract yêu cầu instant; chỉ chuyển timezone khi hiển thị hoặc áp dụng lịch nghiệp vụ đã xác định.

### 8.2. Clock lệch và thời điểm thực thi

Các hệ thống phân tán có thể có clock skew. Token, chữ ký, certificate và event ordering có thể bị ảnh hưởng. Ghi timestamp và timezone; khi cần, dùng trace/sequence metadata thay vì suy luận thứ tự chỉ từ clock.

### 8.3. Locale và charset

Locale có thể ảnh hưởng:

- Dấu thập phân và dấu phân cách hàng nghìn.
- Định dạng ngày.
- Sắp xếp chuỗi.
- Case conversion.
- Thông báo lỗi.

Charset mặc định có thể ảnh hưởng đọc/ghi file. Test nên chỉ định encoding khi contract yêu cầu, không phụ thuộc default của máy.

### 8.4. Kiểm soát clock trong test

Tránh gọi system clock trực tiếp trong business rule. Truyền thời điểm hoặc inject clock để test có thể đặt thời điểm xác định:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
    Instant.parse("2026-12-14T10:00:00Z"),
    ZoneOffset.UTC
);
```

Đây là ví dụ Java. Test có thể kiểm tra trước, đúng tại và sau thời điểm biên mà không phải chờ thời gian thật.

## 9. Resources, filesystem và network

### 9.1. CPU và memory

CI runner/container có thể có CPU quota hoặc memory limit thấp hơn máy local. Điều này làm:

- Test chạy chậm.
- GC xảy ra thường xuyên hơn.
- Thread scheduling thay đổi.
- Test timeout.
- Process bị OOM-killed.

Ghi nhận CPU/memory limit và exit code khi điều tra. Không chỉ tăng timeout nếu nguyên nhân là resource leak hoặc contention.

### 9.2. Filesystem và working directory

IDE có thể chạy từ module directory; Gradle/CI chạy từ repository root hoặc working directory khác. Đường dẫn tương đối vì vậy có thể trỏ tới file khác hoặc không tồn tại.

Các khác biệt khác:

- Case sensitivity của filesystem.
- File permissions và user ID.
- Line endings.
- Temporary directory.
- Volume mount.
- Path separator.
- Encoding.

Ưu tiên resource path rõ ràng, temporary directory do test quản lý và encoding tường minh.

### 9.3. Network và external services

- Local truy cập service qua localhost; container có network namespace riêng.
- CI có proxy hoặc firewall.
- DNS/service discovery khác.
- TLS truststore khác.
- Provider sandbox rate limit hoặc không ổn định.
- Port có thể bị chiếm.

Không hard-code giả định network local trong test integration. Ghi endpoint identity (không ghi secret), network mode và dependency status.

### 9.4. Resource lifecycle

Test cần giải phóng:

- File tạm.
- Socket/server.
- Database connection.
- Thread/executor.
- Container.
- Subscription/queue consumer.
- External sandbox resource.

Cleanup thất bại có thể làm test sau fail hoặc làm CI agent cạn tài nguyên. Cleanup cần chạy trong finally/teardown và report khi không thành công.

## 10. Container reproducibility và giới hạn của container

Container giúp đóng gói một môi trường tương đối nhất quán, nhưng cần pin và ghi nhận đúng.

### 10.1. Pin image

Tag như latest hoặc tag mutable có thể trỏ tới nội dung mới theo thời gian. Với build cần tái hiện, ghi image digest hoặc version bất biến theo chính sách dự án.

### 10.2. Ghi cấu hình container

Ghi:

- Image name và digest.
- Entrypoint/command.
- User ID/group.
- Working directory.
- Mounted volumes.
- Environment profile (không lộ secret).
- CPU/memory limits.
- Network mode.
- Port mapping.
- Timezone và locale.

### 10.3. Container không đồng nghĩa production parity

Container test có thể khác runtime production về:

- Kernel/architecture.
- Resource limits.
- Orchestration và service topology.
- Secret injection.
- Storage/network policy.
- Autoscaling và load.
- Observability configuration.

Nếu rủi ro phụ thuộc các yếu tố này, cần staging/system tests hoặc production-safe observability/canary theo governance, không chỉ dựa trên container unit tests.

## 11. Cách diễn giải khi IDE, local và CI cho kết quả khác nhau

Trước khi kết luận, xác định khác biệt đầu tiên giữa hai lần chạy.

| Hiện tượng | Khả năng cần kiểm tra | Evidence ưu tiên |
| --- | --- | --- |
| IDE pass, terminal fail | IDE JDK, runner, working directory, VM options | Run config, command, version |
| Local pass, CI fail | JDK/dependency/config/resource/parallelism | CI image, dependency report, env profile, job logs |
| CI pass, runtime fail | Runtime config, topology, data, permission, traffic | Deployment version, config fingerprint, trace/metric |
| Container pass, host fail | Mount, user, OS, filesystem, network | Image digest, mount, UID, host details |
| Tuần tự pass, parallel fail | Shared state, resource contention, race | Worker IDs, test order, resource IDs |
| UTC pass, local timezone fail | Date boundary, locale, clock | TZ, timestamp, clock injection |
| JDK version A pass, B fail | API, compiler, JVM behavior, dependency compatibility | JDK vendor/version, stack trace |
| Chỉ CI timeout | CPU/memory quota, queueing, external rate limit | Resource metrics, test duration, dependency latency |

### 11.1. So sánh theo nguyên tắc một biến

Không đổi JDK, dependency, timezone và worker count cùng lúc rồi chạy lại. Nếu kết quả thay đổi, không biết yếu tố nào gây ra khác biệt.

Thay từng yếu tố có kiểm soát:

1. Giữ code/build, thay JDK.
2. Giữ JDK, thay dependency resolution.
3. Giữ toolchain, so sánh environment/profile.
4. Giữ config, thay parallelism.
5. Giữ các yếu tố trên, kiểm tra timezone/clock.

Khi có tương tác giữa nhiều yếu tố, lập ma trận nhỏ thay vì thay ngẫu nhiên.

### 11.2. Tái hiện trong container của CI

Nếu pipeline cung cấp image và lệnh chạy, thử dùng cùng image digest và command trên môi trường local được phép. So sánh:

- Source revision.
- JDK và Gradle/Maven version.
- Dependency lock/resolution.
- Environment variables đã lọc.
- Volume và working directory.
- CPU/memory limits.
- Parallel workers.

Việc tái hiện gần CI giúp thu hẹp khác biệt, nhưng không bảo đảm giống hoàn toàn runner hoặc external services.

## 12. Evidence và metadata cần thu thập

Kết quả test cần đi kèm metadata đủ để xác định chính xác điều kiện chạy.

### 12.1. Checklist metadata

| Nhóm | Trường nên ghi |
| --- | --- |
| Source | Commit SHA, branch, build number, artifact/image digest |
| IDE | Tên/version IDE, project SDK, run configuration |
| Build | Gradle/Maven wrapper version, task/command, plugin |
| Runtime | JDK vendor/version/build, JVM options, OS/architecture |
| Dependencies | Lockfile/version catalog, resolved dependency report |
| Config | Profile, tên biến môi trường liên quan, feature flags |
| Execution | Test IDs, runner, fork count, worker count, order/seed |
| Time | Timestamp UTC, timezone, locale |
| Resources | CPU/memory limit, disk, connection pool, container limits |
| Services | Dependency identity/version, health, endpoint class |
| Result | Pass/fail/blocked, first attempt, retries, duration |
| Evidence | Console log, test report, stack trace, trace ID, artifact |

### 12.2. Ví dụ run manifest

```yaml
run_id: CI-2026-12-14-0042
source:
  commit: 8f31a2c
  artifact: checkout-service:2.8.1
toolchain:
  jdk: "21.0.x"
  gradle_wrapper: "8.x"
execution:
  command: "./gradlew test"
  workers: 4
  retry_policy: "disabled"
environment:
  profile: "qa"
  timezone: "UTC"
  locale: "en_US"
resources:
  cpu_limit: "2"
  memory_limit: "4Gi"
result:
  passed: 90
  failed: 2
  blocked: 1
```

Đây là cấu trúc minh họa, không phải schema bắt buộc. Dùng version chính xác của dự án thay cho giá trị rút gọn như 21.0.x khi cần tái hiện. Không đưa secret hoặc credential vào manifest.

### 12.3. Evidence cần giữ

- Lệnh chạy và exit code.
- Full test report, không chỉ dòng summary.
- Stack trace và log đã lọc.
- CI job/run ID.
- Build artifact/image digest.
- Dependency resolution report khi nghi ngờ version.
- Environment/config fingerprint không chứa secret.
- Test data/seed/worker ID.
- Screenshot/trace/network capture nếu test UI/API.

### 12.4. Bảo vệ evidence

Không đính kèm:

- Password, access token, cookie, private key.
- Secret environment variable.
- Dữ liệu cá nhân không cần thiết.
- Payload production nhạy cảm không được phép chia sẻ.

Redact trước khi chia sẻ và giữ quyền truy cập evidence gốc theo chính sách. Có thể ghi tên secret reference hoặc trạng thái credential đã được cấp, không ghi giá trị.

## 13. Quy trình điều tra: local pass nhưng CI fail

1. **Xác nhận cùng source:** so sánh commit SHA, generated code và artifact.
2. **So sánh command:** IDE runner, terminal command và CI task có giống nhau không?
3. **So sánh toolchain:** JDK vendor/version, Gradle/Maven wrapper, compiler target.
4. **So sánh dependencies:** resolved graph, lock state, plugin và test engine.
5. **So sánh configuration:** profile, environment variables, feature flags và secret references.
6. **So sánh execution:** test order, worker/fork count, retry và test selection.
7. **So sánh runtime:** OS, architecture, timezone, locale, filesystem và network.
8. **So sánh resources:** CPU/memory, database pool, file descriptors và timeout.
9. **Tái hiện gần CI:** dùng cùng image/command/config không nhạy cảm nếu có thể.
10. **Thu hẹp nguyên nhân:** thay từng yếu tố và giữ evidence cho mỗi lần chạy.
11. **Sửa và xác minh:** chạy test nhỏ, suite liên quan và pipeline chuẩn.

Không nên bắt đầu bằng cách tăng timeout, tắt parallel hoặc đổi JDK nếu chưa có evidence. Những thay đổi này có thể che nguyên nhân gốc.

## 14. Ví dụ thực hành: test pass trong IDE nhưng fail trên CI

### 14.1. Hiện tượng

Developer chạy test thời hạn coupon trong IDE và pass. CI chạy cùng test nhưng fail ở ngày hết hạn.

### 14.2. Các giả thuyết

- IDE dùng timezone máy local; CI dùng UTC.
- Test lấy system clock thật.
- JDK khác nhau.
- CI chạy test song song và dùng shared fake clock.
- Test runner dùng working directory/config khác.

### 14.3. Thu thập evidence

| Metadata | IDE | CI |
| --- | --- | --- |
| Source commit | 8f31a2c | 8f31a2c |
| JDK | 21.0.x | 21.0.x |
| Timezone | Asia/Ho_Chi_Minh | UTC |
| Workers | 1 | 4 |
| Test command | IDE JUnit runner | Gradle test |
| Actual | Coupon còn hiệu lực | Coupon hết hạn |

### 14.4. Điều tra từng biến

1. Cùng commit và JDK làm giảm khả năng khác biệt toolchain.
2. Timezone khác nhau là một giả thuyết cần kiểm tra.
3. Kiểm tra test có dùng LocalDate/LocalDateTime hoặc system clock không.
4. Chạy CI test tuần tự để xem parallelism có liên quan.
5. Inject Clock cố định theo UTC vào business logic.
6. Chạy lại với cùng instant ở cả IDE và CI.

### 14.5. Kết luận minh họa

Nếu test dùng LocalDate theo timezone mặc định, cùng một instant có thể rơi vào hai ngày khác nhau. Sửa bền vững là xác định timezone nghiệp vụ trong requirement, dùng Clock/ZoneId tường minh và kiểm tra biên ngày. Chỉ đổi timezone CI để test pass có thể che phụ thuộc ẩn nếu runtime production dùng timezone khác.

## 15. Ví dụ thực hành: test tuần tự pass nhưng CI parallel fail

### 15.1. Hiện tượng

Test tạo user với email test@example.test. Khi chạy một mình pass; khi CI chạy nhiều worker, một số lần bị lỗi duplicate key hoặc test khác đăng nhập nhầm tài khoản.

### 15.2. Giả thuyết

- Nhiều worker dùng cùng email cố định.
- Fixture database được chia sẻ.
- Cleanup một test xóa dữ liệu test khác.
- Test dùng chung cache/session.

### 15.3. Evidence

- Worker ID và test ID.
- Email/user ID đã redacted hoặc test namespace.
- Database unique constraint error.
- Test order và timestamp.
- Cleanup log.

### 15.4. Cách sửa

- Tạo định danh riêng theo test/run.
- Dùng namespace theo worker.
- Cleanup theo ID do test tạo.
- Tránh dùng chung mutable fixture.
- Giữ một integration test riêng để xác minh unique constraint.

Không tắt parallel như giải pháp mặc định. Nếu test thật sự kiểm tra tranh chấp trên cùng một account, hãy thiết kế concurrency scenario có chủ đích và oracle riêng.

## 16. Cách viết test environment contract

Một dự án có thể định nghĩa môi trường chuẩn để giảm khác biệt:

- JDK vendor và version.
- Build tool wrapper.
- Dependency locking/version catalog.
- Test runner và plugin.
- OS/container base image và digest.
- Locale/timezone.
- Profile và feature flag.
- Database/broker version.
- CPU/memory tối thiểu.
- Parallelism/retry policy.
- Quy tắc seed/cleanup dữ liệu.
- Artifact/evidence retention.

### 16.1. Tài liệu môi trường nên có

| Mục | Nội dung |
| --- | --- |
| Purpose | Môi trường dùng cho loại test nào |
| Provisioning | Cách tạo/cấu hình |
| Versions | Toolchain và service versions |
| Configuration | Profile, env variables không nhạy cảm |
| Data | Seed, namespace và cleanup |
| Execution | Command, worker count và timeout |
| Observability | Log, trace, metric và nơi lưu artifact |
| Limitations | Khác biệt so với runtime/production |

Environment contract giúp developer, CI owner và QA có cùng giả định. Nó cần được version hóa và cập nhật khi toolchain hoặc dependency thay đổi.

## 17. Sai lầm thường gặp

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| “IDE pass nên CI sai” | Bỏ qua khác biệt run configuration | So sánh command, JDK, env và test runner |
| “CI fail chắc là product bug” | Có thể do toolchain/resource/config | Thu thập metadata và phân loại |
| Chỉ ghi Java version major | Không biết vendor/build/runtime thực tế | Ghi version đầy đủ và toolchain |
| Dùng dynamic dependency version | Build không tái lập | Pin/lock và lưu resolved graph |
| Dump toàn bộ environment | Có thể lộ secrets | Chỉ ghi biến liên quan đã lọc |
| Dùng timezone mặc định | Kết quả phụ thuộc máy | Chỉ định UTC/ZoneId theo contract |
| Tắt parallel để làm xanh | Che shared state hoặc race | Điều tra ownership và contention |
| Tăng timeout vô hạn | Che resource leak hoặc dependency chậm | Đo latency, xác định SLA và nguyên nhân |
| Container tag mutable | Cùng tag nhưng image khác | Pin digest và ghi image metadata |
| Chỉ lưu summary CI | Thiếu evidence để điều tra | Lưu report, log, trace và artifact |
| Dùng mock để kết luận runtime thật đúng | Vượt quá phạm vi bằng chứng | Bổ sung integration/system test |
| Không ghi test selection | So sánh build không công bằng | Ghi suite version và test IDs |

## 18. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — IDE pass, CI fail

Test pass khi bấm Run trong IDE nhưng fail bằng Gradle trên CI.

**Câu hỏi:** Liệt kê ít nhất sáu yếu tố cần so sánh trước khi sửa code.

**Đáp án gợi ý:** Source commit, IDE run configuration/test runner, JDK vendor/version, Gradle wrapper/plugin, resolved dependencies, working directory/classpath, environment/profile, test selection, parallel workers, timezone/locale và resource limits.

### Bài tập 2 — JDK khác nhau

Local dùng JDK 21, CI dùng JDK 17. Test compile local nhưng CI báo API không tồn tại.

**Câu hỏi:** Đây có phải lỗi test không?

**Đáp án gợi ý:** Có thể là toolchain mismatch. Xác định JDK mục tiêu và target bytecode của dự án; đồng bộ toolchain trong IDE/local/CI hoặc điều chỉnh code theo compatibility contract. Ghi version đầy đủ và chạy lại bằng toolchain chuẩn.

### Bài tập 3 — Dependency drift

Không sửa source nhưng build hôm nay fail sau khi thư viện transitive thay đổi.

**Câu hỏi:** Cần evidence nào?

**Đáp án gợi ý:** Dependency lock/resolved graph, repository metadata, plugin version, build cache và build scan. Pin/lock version theo chính sách; xác minh artifact thực tế thay vì chỉ nhìn khai báo trực tiếp.

### Bài tập 4 — Secret/profile khác

Local dùng fake payment provider; CI dùng sandbox và nhận 401.

**Câu hỏi:** Cần phân biệt những gì?

**Đáp án gợi ý:** Provider mode, endpoint, credential reference/version, role/scope, certificate, profile và network. Không in secret; kiểm tra trạng thái cấp credential và request metadata đã redacted. Không kết luận logic thanh toán sai khi request chưa được provider chấp nhận.

### Bài tập 5 — Parallel failure

Suite pass khi worker count bằng 1 nhưng fail khi worker count bằng 6.

**Câu hỏi:** Những nguyên nhân nào cần xem xét?

**Đáp án gợi ý:** Shared database rows, fixture mutable, global state, file/cache key, queue, account quota, connection pool và race condition. Ghi worker/resource IDs; chạy test riêng, shuffled và parallel có kiểm soát.

### Bài tập 6 — Timezone

Test báo ngày hết hạn khác nhau giữa máy UTC+7 và container UTC.

**Câu hỏi:** Cần sửa test hay cấu hình máy?

**Đáp án gợi ý:** Xác định timezone nghiệp vụ và instant theo contract. Inject Clock và ZoneId rõ ràng; test trước/đúng/sau biên. Không chỉ đổi timezone container nếu đó là che giấu phụ thuộc mặc định.

### Bài tập 7 — Container không tái hiện được

Test pass trong container local nhưng fail trên CI dùng cùng image tag.

**Câu hỏi:** Có thể kết luận môi trường giống nhau không?

**Đáp án gợi ý:** Chưa. So sánh image digest, host architecture/kernel, mounts, UID, network, CPU/memory limits, environment, secrets, service containers và parallelism. Tag giống nhau không bảo đảm image bytes giống nhau.

### Bài tập 8 — Evidence cho timeout

CI test timeout nhưng log chỉ có dòng “Test failed”.

**Câu hỏi:** Cần bổ sung evidence gì?

**Đáp án gợi ý:** Full test report/stack trace, test duration, command, worker ID, CPU/memory, thread dump nếu phù hợp, dependency latency/health, timeout config, build/image digest và correlation trace. Redact credential trước khi lưu/chia sẻ.

## 19. Checklist diễn giải kết quả giữa các môi trường

### Toolchain

- [ ] Ghi JDK vendor/version/build và JVM chạy test.
- [ ] Ghi Gradle/Maven wrapper và plugin version.
- [ ] Xác minh IDE dùng đúng project SDK/run configuration.
- [ ] Kiểm tra dependency resolution/lock state.

### Configuration

- [ ] Ghi profile và feature flags liên quan.
- [ ] So sánh endpoint/dependency mode.
- [ ] Kiểm tra secret reference/credential state mà không lộ giá trị.
- [ ] Ghi timezone, locale và encoding.

### Execution và resources

- [ ] Ghi command, test selection, runner và retry policy.
- [ ] Ghi worker/fork count và test order/seed khi có.
- [ ] Kiểm tra CPU/memory, connection pool và timeout.
- [ ] Kiểm tra filesystem, user/permission, mount và network.
- [ ] Xác nhận cleanup và lifecycle của tài nguyên.

### Evidence và kết luận

- [ ] Có commit/build ID và artifact/image digest.
- [ ] Có full test report, log/trace và exit code.
- [ ] Evidence liên kết với test ID/run ID.
- [ ] Không có secret hoặc dữ liệu nhạy cảm bị lộ.
- [ ] Phân biệt product defect, test defect, toolchain/config và environment issue.
- [ ] Nêu rõ giới hạn khi môi trường test khác runtime triển khai.

---

## Ghi nhớ

IDE, local terminal, CI, container và runtime là các bối cảnh thực thi khác nhau; cùng source không bảo đảm cùng kết quả nếu JDK, dependency, runner, profile, environment variables, parallelism, clock, timezone, resources hoặc network khác nhau. Khi test fail, hãy so sánh source và command trước, sau đó toolchain, dependency, configuration, execution mode, runtime và tài nguyên; thay từng yếu tố có kiểm soát. Container tăng khả năng tái lập nhưng không xóa mọi khác biệt của host và topology. Thu thập run ID, commit, version, image digest, test report, log/trace và cấu hình đã lọc; bảo vệ secrets. **Một kết quả test chỉ được diễn giải đúng khi biết nó được tạo ra trong điều kiện nào, đã quan sát điều gì và còn giới hạn bằng chứng nào.**
