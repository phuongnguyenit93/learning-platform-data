# Gắn nguồn commit và đường dẫn build vào bằng chứng xác minh

Một kết quả Pact provider verification chỉ hữu ích khi nhóm biết **mã nguồn nào đã được kiểm tra, artifact nào được tạo từ mã nguồn đó và build nào đã công bố kết quả**. Dòng “verification passed” trong log không đủ để trả lời những câu hỏi này nếu nó không liên hệ được với commit, provider version, Pact cụ thể và artifact chuẩn bị triển khai.

Trong CI/CD, bằng chứng contract testing cần tạo được một chuỗi truy nguyên rõ ràng:

**commit nguồn → build run → artifact bất biến → provider verification → verification result trên Pact Broker → quyết định triển khai.**

Nếu chuỗi này bị đứt, nhóm có thể kiểm tra một commit nhưng triển khai artifact khác, xem một kết quả PASS cũ như bằng chứng cho build mới, hoặc mất dấu vết khi cần điều tra lỗi production.

Bài thuộc chương **CI/CD**, trong module thực hành contract testing Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là gắn source revision và build URL vào bằng chứng xác minh, quản lý provider/consumer versions, định danh artifact bằng digest, lưu provenance và sử dụng thông tin đó trong review, rollback và cổng triển khai.

## 1. Bằng chứng xác minh phải trả lời được điều gì?

Giả sử provider `inventory-service` vừa xác minh thành công Pact của consumer `order-service`. Một người review cần trả lời được:

- Mã nguồn provider nào đã tạo ra implementation được kiểm tra?
- Commit đó thuộc repository và branch nào?
- Build run nào đã biên dịch và đóng gói mã nguồn?
- Artifact đầu ra là JAR hay container image nào?
- Artifact có digest/checksum nào để xác định nội dung chính xác?
- Pact nào, consumer version nào và interaction nào đã được xác minh?
- Kết quả verification được publish lên Broker dưới provider version nào?
- Đường dẫn build có mở đúng run tạo artifact và report không?
- Artifact đang chuẩn bị deploy có đúng artifact đã được verify không?

Một bản ghi bằng chứng tốt không chỉ có một URL. Nó phải nối được **danh tính nguồn**, **danh tính build**, **danh tính artifact** và **danh tính verification**.

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Source repository | https://git.example.com/platform/inventory-service | Xác định repository |
| Source commit | `8f3a1c...` | Xác định snapshot mã nguồn |
| Source branch | `main` hoặc `feature/stock-v2` | Cho biết dòng phát triển |
| Build run | URL pipeline/job cụ thể | Truy nguyên compiler, dependency và log |
| Artifact coordinate | `registry.example.com/inventory-service:build-842` | Tìm artifact đã tạo |
| Artifact digest | `sha256:4c91...` | Định danh nội dung bất biến |
| Pact provider version | `8f3a1c...` hoặc version quy ước | Liên kết verification với provider code |
| Verification result | PASS/FAIL cho Pact và provider version | Bằng chứng contract |
| Deployment record | Environment và version đã triển khai | Liên kết bằng chứng với môi trường |

Tên branch hoặc tag giúp người đọc định hướng, nhưng **không thay thế commit SHA**. Tên `main` luôn di chuyển; tag có thể bị di chuyển nếu repository cho phép sửa tag. Commit SHA và artifact digest phù hợp hơn để định danh nội dung.

## 2. Phân biệt source commit, build run và artifact version

Ba khái niệm thường bị gộp làm một:

**Source commit** là snapshot của repository tại một revision. Nó cho biết mã nguồn và cấu hình version control đã được checkout.

**Build run** là một lần thực thi CI. Hai build run có thể cùng dùng một commit nhưng khác runner, environment, dependency cache, build parameters hoặc lần thử lại.

**Artifact** là đầu ra cụ thể của build: JAR, WAR, container image, thư viện hoặc package. Artifact có thể được lưu trong registry/repository với coordinate và digest riêng.

Ví dụ:

| Thuộc tính | Build A | Build B |
|---|---|---|
| Commit | `8f3a1c` | `8f3a1c` |
| Build run | `run-842` | `run-857` |
| Build attempt | `1` | `2` |
| JAR URL | `.../inventory-842.jar` | `.../inventory-857.jar` |
| SHA-256 | `4c91...` | `a71e...` |
| Kết quả verification | PASS | Chưa chạy |

Cùng một commit không bảo đảm hai artifact giống hệt nhau. Dependency không khóa phiên bản, generated timestamp, build parameter hoặc toolchain khác nhau có thể tạo output khác. Nếu artifact khác digest, không được tự động coi kết quả verification của build A là bằng chứng cho build B.

### Quy ước định danh nên thống nhất

- Dùng commit SHA đầy đủ hoặc một provider version duy nhất có chứa SHA.
- Lưu build run ID và attempt để truy nguyên lần thực thi.
- Lưu artifact URI và digest.
- Dùng cùng provider version giữa provider verification và `can-i-deploy`.
- Nếu artifact được build lại với nội dung khác, tạo danh tính build/artifact mới và xác minh lại theo chính sách.

Một quy ước ví dụ:

```text
provider participant : inventory-service
provider version     : 8f3a1c9d4b...
source commit        : 8f3a1c9d4b...
build run            : run-842 / attempt-1
artifact             : registry.example.com/inventory-service:run-842
artifact digest      : sha256:4c91...
target environment   : staging
```

Nếu tổ chức dùng provider version có cả commit và build number, cần bảo đảm chuỗi đó ổn định, duy nhất và được dùng nhất quán ở mọi bước.

## 3. Vì sao không nên dùng latest, branch hoặc build number đơn lẻ?

Một vài định danh tiện cho người dùng nhưng không đủ để làm bằng chứng:

| Định danh | Vấn đề |
|---|---|
| `latest` | Trỏ tới artifact khác theo thời gian |
| `main` | Tên branch di chuyển sau mỗi commit |
| `release` | Có thể là tag hoặc channel được cập nhật |
| `build-842` | Không cho biết source commit nếu thiếu metadata |
| `1.4.0-SNAPSHOT` | Có thể được ghi đè bởi nhiều build |
| URL thư mục output local | Runner bị xóa thì đường dẫn không còn dùng được |
| Tên JAR chung `app.jar` | Không xác định được build nào tạo file |
| Tag container mutable | Tag có thể trỏ tới digest khác sau lần push tiếp theo |

Ví dụ deployment pipeline dùng image `inventory-service:latest`. Provider verification đã PASS cho image digest A, nhưng tag `latest` hiện đã được cập nhật thành digest B. Nếu deploy bằng tag, nhóm không thể chứng minh artifact thực tế là artifact đã verify.

Nên triển khai bằng digest hoặc một tag bất biến được registry bảo vệ, ví dụ:

```text
registry.example.com/inventory-service@sha256:4c91...
```

Tag có thể dùng để đọc dễ hơn, nhưng digest mới là định danh nội dung image.

## 4. Chuỗi truy nguyên từ commit tới deployment

Luồng CI/CD có thể được tổ chức như sau:

```mermaid
flowchart TD
    A[Git commit] --> B[CI checkout exact revision]
    B --> C[Build and package]
    C --> D[Publish immutable artifact]
    D --> E[Record artifact digest and build URL]
    E --> F[Run Pact provider verification]
    F --> G[Publish verification result]
    G --> H[Pact Broker compatibility evidence]
    H --> I[can-i-deploy]
    I --> J[Deploy same artifact digest]
    J --> K[Record deployment]
```

Mỗi mũi tên cần một liên kết hoặc metadata có thể kiểm tra:

1. CI ghi commit SHA thực tế đã checkout.
2. Build run lưu URL, job ID, attempt và toolchain.
3. Artifact được publish tới registry/repository với coordinate bất biến.
4. Digest được tính hoặc lấy từ registry sau publish.
5. Provider verification chạy trên đúng artifact/build được định danh.
6. Verification result được gắn với provider version và Pact tương ứng.
7. Pact Broker giữ bằng chứng để Matrix và `can-i-deploy` sử dụng.
8. Deployment kéo đúng digest đã verify.
9. Sau khi deploy thành công, Broker ghi nhận participant version trong environment.

Nếu provider verification chỉ chạy trên classpath từ thư mục build nhưng deployment lấy container image được đóng gói qua một pipeline khác, cần có thêm bằng chứng rằng image đó được tạo từ cùng source/build inputs. Cách chắc chắn hơn là verify chính artifact đã publish hoặc build một lần rồi tái sử dụng artifact đó cho verification và deployment.

## 5. Gắn source commit với provider version trong Pact

Pact Broker lưu các participant versions và verification results. Provider version là khóa quan trọng để xác định implementation provider đã được kiểm tra.

Với Java/Spring dùng Pact JVM, provider verification thường cần cấu hình:

- Tên provider khớp participant đã công bố.
- Provider version bất biến.
- Branch metadata nếu muốn Broker hỗ trợ branch-aware workflow.
- Broker URL và credential.
- Bật publish verification results khi pipeline được phép ghi kết quả.

Ví dụ cấu hình hệ thống trong CI:

```properties
pact.verifier.publishResults=true
pact.provider.version=8f3a1c9d4b2e7a6f...
pact.provider.branch=main
```

Các property cụ thể và cách truyền vào Gradle/Maven phụ thuộc phiên bản Pact JVM. Provider version trong ví dụ là commit SHA minh họa; không dùng giá trị cố định trong repository cho mọi build.

Một ví dụ JUnit 5:

```java
@Provider("inventory-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Lớp test cho biết provider participant và target HTTP. Source commit/provider version phải được đưa vào test process từ CI environment hoặc system properties; không hard-code một commit vào annotation.

### Provider version nên đại diện cho điều gì?

Trong workflow đơn giản, commit SHA là provider version. Điều này phù hợp khi một commit đại diện cho một trạng thái source rõ ràng và build artifact có thể truy nguyên về commit đó.

Nếu cùng commit có thể tạo nhiều artifact khác nhau do build không tái lập, cần dùng một quy ước version/build ID riêng hoặc chặn việc tái sử dụng provider version cho artifact khác digest. Dù chọn cách nào, không được để cùng một provider version đại diện cho hai implementation không tương đương.

## 6. Gắn branch metadata nhưng không nhầm branch với source

Branch metadata giúp Pact Broker và selector hiểu version thuộc dòng phát triển nào. Ví dụ:

```text
participant       = inventory-service
provider version  = 8f3a1c9d4b...
provider branch   = feature/stock-v2
source commit     = 8f3a1c9d4b...
```

Branch có thể được dùng để chọn Pact theo matching branch hoặc theo main. Nhưng nếu branch được rename, xóa hoặc tiến lên commit mới, các version cũ vẫn phải giữ liên hệ với source commit ban đầu.

Vì vậy:

- Truyền branch name từ metadata của CI checkout, không tự suy ra bằng cách đọc branch mặc định.
- Gắn version với commit thực tế, không chỉ branch.
- Không gắn một provider version cũ vào branch hiện tại nếu nó được build từ commit khác.
- Với pull request, ghi rõ source branch và commit được build; một số CI build merge ref tổng hợp thay vì head commit, nên cần lưu cả hai khi khác nhau.
- Với monorepo, lưu repository commit cùng component path để biết phần source nào tạo artifact.

Một commit của monorepo có thể thay đổi nhiều service. Provider version cho từng participant vẫn cần định danh riêng theo chính sách tổ chức, đồng thời provenance phải lưu commit chung và đường dẫn component.

## 7. Đường dẫn build cần trỏ tới đâu?

Build URL có thể chỉ nhiều loại địa chỉ. Nên phân biệt:

| Đường dẫn | Nội dung | Có đủ làm bằng chứng không? |
|---|---|---|
| Repository commit URL | Diff hoặc source tree tại commit | Chưa; thiếu log build và artifact |
| CI workflow run URL | Kết quả toàn pipeline | Tốt để truy nguyên build |
| CI job URL | Log của job build/verify cụ thể | Tốt để điều tra từng bước |
| Artifact URL | Tải JAR/package/container metadata | Cần thêm digest và quyền truy cập |
| Test report URL | Chi tiết test/interaction mismatch | Bằng chứng kết quả test |
| Pact Broker verification URL | Verification result và Pact liên quan | Bằng chứng contract |
| Local path trên runner | File tạm trên máy build | Không bền vững sau khi runner kết thúc |

Một build URL nên dẫn đến một run cụ thể, không phải trang pipeline tổng quát hoặc trang branch luôn hiển thị build mới nhất.

Nếu CI cung cấp URL riêng cho workflow run và job, nên lưu cả hai: workflow run để xem toàn bộ chuỗi, job URL để đi thẳng tới build hoặc provider verification log.

### URL cần đáp ứng

- Gắn với run ID và attempt cụ thể.
- Không đổi sang run khác khi branch tiến lên.
- Có thể truy cập bởi người review có quyền.
- Được giữ trong thời gian phù hợp với artifact/verification retention.
- Không chứa token hoặc secret trong query string.
- Dẫn tới report hoặc artifact đúng provider version.

Nếu hệ thống CI yêu cầu đăng nhập, URL vẫn có giá trị truy nguyên; nhưng pipeline cần bảo đảm reviewer và nhóm vận hành có quyền truy cập khi cần.

## 8. Liên kết build URL với verification result trên Pact Broker

Pact Broker có thể hiển thị metadata liên quan tới provider version và verification result. Một số client/CLI cho phép đính kèm build URL khi publish verification result; khả năng và cách cấu hình tùy phiên bản công cụ.

Với Pact JVM, nhóm thường cấu hình publish result và provider version trong verifier. Nếu phiên bản integration không cung cấp trường build URL theo cách cần thiết, có thể dùng lệnh publish verification results của Pact Broker CLI hoặc lưu một provenance manifest liên kết trực tiếp tới verification record.

Nguyên tắc:

1. Build URL phải là URL của build tạo provider artifact đang được verify.
2. Verification result phải được publish dưới đúng provider version.
3. Build URL phải trỏ tới đúng run/attempt, không phải lần build gần nhất của branch.
4. Nếu verification chạy trong job riêng, ghi URL của job verification và URL của build artifact nguồn.
5. Không tự tạo URL bằng cách ghép tên branch nếu CI có run ID chính thức.

Ví dụ metadata minh họa:

```json
{
  "provider": "inventory-service",
  "providerVersion": "8f3a1c9d4b2e7a6f",
  "providerBranch": "main",
  "source": {
    "repository": "https://git.example.com/platform/inventory-service",
    "commit": "8f3a1c9d4b2e7a6f"
  },
  "build": {
    "runId": "run-842",
    "attempt": 1,
    "url": "https://ci.example.com/runs/842"
  },
  "artifact": {
    "uri": "registry.example.com/inventory-service:run-842",
    "digest": "sha256:4c91..."
  }
}
```

Đây là provenance record minh họa do pipeline tổ chức; không phải JSON schema mặc định của Pact Broker. Chỉ những trường mà Broker/client hỗ trợ mới được publish vào verification metadata. Những trường còn lại có thể lưu trong artifact manifest hoặc hệ thống provenance riêng.

## 9. Ghi metadata build trong artifact Java/Spring

Một ứng dụng Spring Boot có thể đóng gói thông tin build để khi chạy có thể xác định source revision và build time. Spring Boot Maven/Gradle plugin hỗ trợ tạo build information; plugin Git properties có thể đưa commit metadata vào resource.

Ví dụ nội dung build metadata minh họa:

```properties
build.artifact=inventory-service
build.name=inventory-service
build.version=2.8.0
build.time=2026-12-12T10:00:00Z
git.commit.id=8f3a1c9d4b2e7a6f...
git.branch=main
ci.run.id=run-842
```

Trong Spring Boot, build info có thể được expose qua Actuator `info` nếu ứng dụng cấu hình endpoint và quyền truy cập phù hợp. Không nên public thông tin nội bộ hoặc đường dẫn nhạy cảm ra endpoint internet không được bảo vệ.

### Metadata đóng gói có ích ở đâu?

- Điều tra một instance đang chạy.
- Xác nhận container đang chạy được build từ commit nào.
- Đối chiếu artifact với CI run.
- Xác định build cũ sau rollback.
- So sánh instance trong staging và production.

Nhưng metadata đóng gói **không tự chứng minh artifact chưa bị thay đổi sau build**. Kết hợp với digest của artifact/image và registry immutability.

## 10. Lưu provenance manifest cùng artifact

Một manifest có thể lưu cạnh JAR hoặc image để nối các định danh:

```json
{
  "schemaVersion": 1,
  "service": "inventory-service",
  "source": {
    "repository": "https://git.example.com/platform/inventory-service",
    "commit": "8f3a1c9d4b2e7a6f",
    "branch": "main",
    "dirty": false
  },
  "build": {
    "id": "run-842",
    "attempt": 1,
    "url": "https://ci.example.com/runs/842",
    "startedAt": "2026-12-12T09:50:00Z",
    "completedAt": "2026-12-12T10:02:00Z"
  },
  "artifact": {
    "name": "inventory-service.jar",
    "uri": "https://packages.example.com/inventory-service/2.8.0/inventory-service.jar",
    "sha256": "4c91..."
  },
  "verification": {
    "providerVersion": "8f3a1c9d4b2e7a6f",
    "reportUrl": "https://ci.example.com/jobs/provider-verification/842"
  }
}
```

Manifest cần được tạo từ dữ liệu CI thực tế, không viết thủ công từ branch name. Trước khi publish, pipeline có thể xác minh:

- Commit trong manifest trùng commit đã checkout.
- Build run ID trùng CI context.
- Artifact URI trỏ tới file vừa publish.
- SHA-256 được tính trên artifact thực tế.
- Provider version trong manifest trùng version được verifier publish.
- Report URL trỏ tới job thực sự đã chạy.

Nếu dùng JSON manifest, cần quy định schema/version để các công cụ downstream đọc ổn định. Không đưa secret, token, private key hoặc environment variable nhạy cảm vào manifest.

## 11. Digest và checksum: vì sao cần ngoài artifact URL?

Artifact URL xác định nơi tải file, nhưng nội dung tại URL có thể bị thay thế nếu repository cho phép overwrite. Digest xác định nội dung cụ thể.

Với JAR:

```bash
sha256sum inventory-service.jar
```

Với container image, lấy digest từ registry sau khi push, ví dụ:

```text
registry.example.com/inventory-service@sha256:4c91...
```

Không chỉ hash tên tag. Cần lấy digest của manifest/image đã lưu trong registry. Với multi-architecture image, phân biệt index digest và platform-specific manifest digest theo cách runtime triển khai.

### Quy tắc so sánh trước deployment

- Digest của artifact được provider verification sử dụng phải trùng digest của artifact chuẩn bị deploy.
- Nếu verification chạy trên JAR nhưng image được tạo từ JAR khác, phải chứng minh image chứa đúng JAR đã verify.
- Nếu image được rebuild sau verification, cần kiểm tra digest và chạy verification lại nếu nội dung runtime khác.
- Nếu artifact registry trả digest khác với manifest local, dừng pipeline và điều tra.

Digest không thay thế chữ ký hoặc provenance attestation. Nó chỉ giúp phát hiện nội dung khác nhau; cần cơ chế tin cậy để biết ai tạo và publish artifact đó.

## 12. Xác minh đúng artifact thay vì chỉ xác minh source checkout

Có hai cách tổ chức:

### Cách A — Test source/build output trước khi đóng gói

Provider verification chạy trong cùng build job, trên classpath được biên dịch từ commit hiện tại. Sau đó build đóng gói artifact.

Cách này nhanh và thường đủ cho CI nội bộ, nhưng vẫn cần bảo đảm artifact deploy được tạo từ chính output đã test, không rebuild khác cấu hình.

### Cách B — Build một lần, publish artifact rồi verify artifact đó

1. Build JAR/container.
2. Publish artifact với coordinate/digest bất biến.
3. Khởi động provider từ artifact đã publish.
4. Chạy Pact provider verification.
5. Publish verification result.
6. Deploy đúng artifact/digest đó.

Cách này tạo chuỗi bằng chứng rõ hơn vì test và deployment dùng cùng binary. Với container, có thể khởi động image theo digest trong test environment.

### Khi nào cần chọn cách B?

- Quy trình release yêu cầu artifact promotion giữa environments.
- Build có nhiều bước đóng gói hoặc image layering.
- Có nguy cơ artifact bị rebuild khác nội dung.
- Cần audit chính xác binary đã được xác minh.
- Cùng một artifact được promote qua staging và production.

Nếu không thể chạy verification trực tiếp trên artifact cuối, cần ghi rõ quan hệ giữa source/build output đã verify và artifact đóng gói, đồng thời xác minh digest hoặc nội dung tương ứng.

## 13. Ví dụ pipeline CI: build, verify và lưu liên kết

Một pipeline tổng quát có thể biểu diễn:

```yaml
jobs:
  build:
    steps:
      - checkout:
          revision: exact-commit
      - build:
          command: ./gradlew clean bootJar
      - publish_artifact:
          artifact: build/libs/inventory-service.jar
          immutable: true
      - record_provenance:
          fields:
            - repository
            - commit_sha
            - branch
            - build_run_url
            - artifact_uri
            - artifact_sha256

  provider_verification:
    needs: [build]
    steps:
      - download_exact_artifact:
          from: build.artifact_uri
      - start_provider_from_artifact: true
      - run_pact_provider_verification:
          provider_version: build.commit_sha
          publish_results: true
      - record_verification_report_url: true

  deploy_staging:
    needs: [provider_verification]
    steps:
      - can_i_deploy:
          provider_version: build.commit_sha
          environment: staging
      - deploy:
          artifact_digest: build.artifact_sha256
      - record_deployment:
          environment: staging
```

Đây là pseudocode mô tả quan hệ phụ thuộc, không phải YAML chạy trực tiếp trên một CI vendor. Mỗi nền tảng có syntax, context variables và artifact API khác nhau.

Điều cần giữ:

- Provider verification phụ thuộc build artifact đã publish.
- Không lấy lại artifact bằng tag mutable.
- Build URL, artifact URI và digest được chuyển qua output/manifest.
- Provider version lấy từ source revision đã checkout.
- Deploy job dùng digest đã được build và verify.
- Nếu bất kỳ bước nào thiếu output định danh, pipeline fail trước deploy.

## 14. Gắn commit và build URL với consumer Pact

Nguồn commit của consumer cũng cần được lưu. Một Pact được tạo bởi consumer code cụ thể; khi có mismatch, provider team cần biết consumer expectation đến từ build nào.

Consumer CI nên:

1. Checkout commit cụ thể.
2. Chạy consumer contract tests.
3. Tạo Pact.
4. Publish Pact với consumer version bất biến.
5. Gắn branch metadata.
6. Lưu repository URL, commit SHA và consumer build URL.
7. Giữ Pact URL/identity trong test report.

Ví dụ:

```text
consumer            = order-service
consumer version    = c71d2e...
consumer branch     = feature/stock-v2
consumer commit     = c71d2e...
consumer build URL  = https://ci.example.com/runs/901
pact content        = pact identity for order-service and inventory-service
```

Nếu consumer version là commit SHA, khi provider verification FAIL, nhóm có thể mở đúng commit consumer đã tạo expectation. Không phải đoán từ branch hiện tại vì branch có thể đã có commit mới.

### Không nhầm consumer build URL với provider verification URL

- Consumer build URL: run tạo Pact.
- Provider build URL: run tạo provider artifact.
- Provider verification URL: run thực hiện việc so khớp Pact với provider.
- Pact Broker URL: nơi lưu Pact và verification result.

Có thể một workflow thực hiện nhiều vai trò, nhưng nếu tách job, cần ghi link đúng cho từng job.

## 15. Tạo trang bằng chứng cho một lần verification

Một report tổng hợp có thể trình bày:

```text
Contract verification evidence
--------------------------------
Provider:             inventory-service
Provider version:     8f3a1c9d4b2e7a6f
Provider branch:      main
Source repository:    git.example.com/platform/inventory-service
Source commit:        8f3a1c9d4b2e7a6f
Provider build:       CI run 842
Provider build URL:   https://ci.example.com/runs/842
Artifact:             inventory-service:run-842
Artifact digest:      sha256:4c91...
Verification job:     CI job 842-provider-pact
Verification report:  https://ci.example.com/jobs/842-provider-pact
Pact Broker:          https://broker.example.com
Consumer:             order-service
Consumer version:     c71d2e...
Result:               PASS
Target environment:   staging
--------------------------------
```

Report này có thể được tạo thành CI summary, artifact manifest hoặc release evidence page. Cần tránh copy thủ công vì dữ liệu dễ lệch giữa commit, artifact và verification record.

Một report hữu ích nên cho phép click từ verification tới provider build, từ provider build tới source commit và artifact, từ Pact tới consumer build. Nếu một liên kết không tồn tại, report nên ghi “not available” thay vì tạo URL suy đoán.

## 16. Bảo đảm đường dẫn build còn sống sau khi pipeline kết thúc

CI logs và artifacts thường có retention policy. Một URL đúng hôm nay có thể hết hiệu lực sau vài tuần nếu hệ thống xóa run hoặc artifact.

Cần thống nhất thời gian lưu:

- CI run logs và test reports.
- JAR/container artifacts.
- Provenance manifests.
- Pact Broker versions và verification results.
- Release/deployment records.
- Attestations hoặc chữ ký.

Đối với artifact production, registry thường nên giữ lâu hơn thời gian log ngắn hạn. Build URL có thể vẫn tồn tại nhưng artifact đã bị xóa; hoặc artifact còn tồn tại nhưng log run đã hết hạn.

### Khi artifact phải được giữ lâu dài

- Pin artifact trong registry theo release policy.
- Lưu digest và provenance manifest ở nơi bền vững.
- Lưu report URL hoặc export report theo retention policy.
- Không overwrite cùng artifact coordinate.
- Có quy trình archive cho release đã triển khai.

Không lưu token hoặc credential trong URL để tránh việc link bị chia sẻ ngoài ý muốn. Nếu URL yêu cầu quyền truy cập, cấp quyền cho reviewer theo hệ thống IAM hiện có.

## 17. Xử lý pull request và merge commit

Một pipeline pull request có thể build:

- Head commit của feature branch.
- Merge commit tổng hợp feature branch với base branch.
- Synthetic merge ref do CI tạo.

Ba lựa chọn này không giống nhau. Nếu CI kiểm tra synthetic merge commit nhưng provider version chỉ ghi head SHA, metadata có thể gây hiểu nhầm.

Nên lưu riêng:

```text
source_head_sha       = commit của nhánh đề xuất
base_sha              = commit của nhánh đích
tested_revision_sha   = revision CI thực sự checkout/build
merge_ref             = ref tổng hợp nếu có
provider_version      = version dùng để publish verification
```

Nếu artifact được build từ merge commit, provenance phải ghi merge commit đó. Có thể bổ sung head/base SHA để reviewer biết pull request chứa thay đổi gì.

Khi merge vào main, CI nên tạo một build/version mới cho revision main thực tế. Không tái sử dụng verification result của synthetic merge artifact như thể nó tự động chứng minh artifact release sau merge, trừ khi quy trình bảo đảm chính xác cùng binary được promote.

## 18. Monorepo: commit chung, component riêng

Trong monorepo, một commit có thể thay đổi `inventory-service`, `order-service` và thư viện dùng chung. Nếu tất cả provider participants dùng cùng commit SHA, việc truy nguyên vẫn được, nhưng cần lưu component path và artifact identity để tránh nhầm.

Ví dụ provenance:

```json
{
  "repository": "https://git.example.com/platform/services",
  "commit": "8f3a1c9d4b2e7a6f",
  "component": "services/inventory-service",
  "participant": "inventory-service",
  "buildRun": "run-842",
  "artifactDigest": "sha256:4c91..."
}
```

Nếu chỉ build một component khi path thay đổi, CI cần ghi lý do component được build hoặc bị bỏ qua. Thay đổi shared library có thể ảnh hưởng provider dù file service không đổi; dependency graph phải quyết định build scope.

Không dùng riêng tên thư mục làm provider version. Component path là thuộc tính provenance, còn commit/version và artifact digest mới xác định nội dung.

## 19. Tạo build metadata trong Gradle hoặc Maven

Với Spring Boot, có thể tạo build information trong artifact.

### Gradle

Một cấu hình Spring Boot Gradle plugin thường có thể bật build info:

```kotlin
springBoot {
    buildInfo()
}
```

Nếu cần commit SHA, pipeline có thể cung cấp một property vào build hoặc dùng plugin tạo Git properties. Tránh đọc branch hiện tại bằng một lệnh Git tùy tiện sau khi checkout synthetic ref mà không xác nhận revision thực tế.

### Maven

Spring Boot Maven plugin hỗ trợ goal `build-info`:

```xml
<plugin>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-maven-plugin</artifactId>
    <executions>
        <execution>
            <goals>
                <goal>build-info</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Build info mặc định thường chứa version và thời điểm build; commit SHA/branch/run ID cần được bổ sung bằng cấu hình hoặc resource generation phù hợp.

Các ví dụ là phần cấu hình minh họa; hãy dùng phiên bản plugin và DSL tương ứng dự án. Không đưa secret hoặc URL nội bộ nhạy cảm vào resource đóng gói.

## 20. Nguồn dữ liệu metadata phải đáng tin

CI thường cung cấp environment variables cho repository, commit, branch, run ID, run attempt và build URL. Cần biết giá trị nào là authoritative.

Một thứ tự ưu tiên thực dụng:

1. **Revision thực sự checkout:** xác định từ checkout step hoặc CI context đã xác nhận.
2. **Repository identity:** URL chuẩn của repository, không dùng tên folder local.
3. **Branch/ref:** lấy từ event/checkout context, giữ nguyên cả source branch và tested ref nếu khác.
4. **Run ID và attempt:** do CI cấp.
5. **Run URL/job URL:** do CI cung cấp hoặc API chính thức trả về.
6. **Artifact digest:** lấy từ file thực tế hoặc registry sau publish.
7. **Provider/consumer version:** tính theo quy ước versioning đã thống nhất.

Không nên lấy commit SHA từ một file được người dùng sửa tay, hoặc lấy build URL từ biến tùy ý mà không kiểm tra nó thuộc run hiện tại.

### Kiểm tra trước khi publish

Một job có thể fail fast nếu:

- Commit SHA rỗng.
- Repository URL không khớp repository được phép.
- Build run ID không tồn tại.
- Artifact chưa được publish.
- Digest không tính được.
- Provider version khác version được đưa vào verifier.
- Build URL trỏ sang run khác.
- Artifact được tải về không khớp digest trong manifest.

Các kiểm tra này giúp ngăn một verification result hợp lệ về mặt matcher nhưng sai về mặt provenance.

## 21. Chữ ký và attestation cho chuỗi cung ứng phần mềm

Digest chứng minh artifact có nội dung cụ thể, nhưng không tự chứng minh ai tạo artifact hoặc build dùng source nào. Với yêu cầu bảo đảm cao hơn, có thể tạo provenance attestation theo chuẩn như in-toto/SLSA hoặc cơ chế attestation của CI/registry.

Một attestation có thể liên kết:

- Source repository và commit.
- Build workflow identity.
- Builder/runner identity.
- Build parameters và dependencies.
- Artifact digest.
- Thời điểm build.
- Chữ ký hoặc identity chứng thực.

Khi deployment, hệ thống có thể kiểm tra chữ ký/attestation trước khi chấp nhận image. Contract verification evidence sau đó liên kết provider version với digest đã được chứng thực.

Không cần đưa toàn bộ attestation vào Pact file. Pact mô tả giao tiếp consumer-provider; provenance mô tả nguồn gốc artifact. Hai loại bằng chứng bổ sung cho nhau.

## 22. Khi provider verification PASS nhưng artifact không khớp

Đây là tình huống cần chặn:

- Pact verification PASS cho provider version `8f3a1c`.
- Verification report nói build `run-842`.
- Deployment manifest trỏ tới image digest `sha256:a71e...`.
- Build provenance của image lại cho biết commit khác hoặc build run `run-857`.

Kết quả PASS không chứng minh image mới tương thích. Hãy:

1. Giữ deployment blocked.
2. Xác định artifact nào thực sự được verify.
3. So sánh source commit, build run và digest của hai artifact.
4. Nếu artifact deploy khác, chạy provider verification lại trên artifact đó hoặc chứng minh binary identity bằng digest.
5. Publish result với provider version đúng.
6. Chạy lại `can-i-deploy` cho provider version và environment đích.
7. Deploy đúng digest vừa được xác minh.

Không sửa manifest để ép digest khớp. Manifest phải phản ánh artifact thực tế; nếu dữ liệu không khớp, đó là lỗi provenance cần điều tra.

## 23. Dùng can-i-deploy với provider version đã truy nguyên

Sau khi verification result được publish, Pact Broker có thể đánh giá compatibility theo participant versions và environment.

Ví dụ:

```bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version 8f3a1c9d4b2e7a6f \
  --to-environment staging
```

Lệnh hỏi Broker liệu provider version cụ thể có thể được triển khai vào `staging` theo các verification/deployment records liên quan hay không. Nó không xác minh digest trực tiếp trừ khi hệ thống có lớp policy/provenance bổ sung; do đó pipeline cần tự bảo đảm version đó ánh xạ tới artifact digest đã ghi nhận.

Sau khi deploy thành công:

```bash
pact-broker record-deployment \
  --pacticipant inventory-service \
  --version 8f3a1c9d4b2e7a6f \
  --environment staging
```

`record-deployment` ghi nhận version trong Broker; nó không triển khai artifact. Hãy ghi đúng provider version tương ứng artifact đã chạy và chỉ record sau khi deployment thực sự thành công.

### Vì sao source commit và digest đều cần?

- Commit SHA liên hệ verification với mã nguồn.
- Artifact digest liên hệ deployment với binary cụ thể.
- Build URL liên hệ người review với quá trình tạo binary.
- Pact Broker result liên hệ provider version với consumer contract.
- Environment record liên hệ version với trạng thái triển khai.

Không một trường riêng lẻ nào thay thế toàn bộ chuỗi.

## 24. Điều tra regression production bằng source và build URL

Khi một deployment gây lỗi, nhóm cần đi ngược từ instance tới artifact rồi tới commit.

Ví dụ:

1. Instance báo build version `8f3a1c9d`.
2. Registry cho biết image digest `sha256:4c91...`.
3. Provenance manifest trỏ tới CI run `842`.
4. CI run cho biết source commit, dependency lock và build parameters.
5. Provider verification job của run 842 cho biết Pact nào PASS/FAIL.
6. Pact Broker hiển thị consumer version và verification result liên quan.
7. Nhóm mở commit/diff để xác định thay đổi API.
8. Nếu rollback, chọn artifact digest trước đó đã được verify và giữ provenance tương ứng.

Nếu thiếu build URL, người điều tra phải tìm run bằng cách lọc commit và timestamp. Nếu thiếu digest, không chắc image hiện tại giống artifact cũ. Nếu thiếu provider version, Broker result không thể được nối đáng tin với instance.

### Log runtime nên hiển thị gì?

Có thể expose hoặc ghi log các trường không nhạy cảm:

```text
service=inventory-service
buildVersion=8f3a1c9d4b2e7a6f
buildRun=run-842
artifactDigest=sha256:4c91...
```

Không cần ghi toàn bộ CI URL trong mọi request log; có thể log run ID rồi tra trong provenance store. Tránh lộ đường dẫn nội bộ hoặc thông tin có thể giúp kẻ tấn công khám phá hạ tầng.

## 25. Bảo vệ thông tin nhạy cảm trong bằng chứng

Build log, environment và manifest có thể vô tình chứa:

- Access token.
- Registry password.
- Private repository credential.
- Database URL có password.
- Signing key.
- Internal endpoint hoặc account identifier.

Một build URL có thể được chia sẻ rộng hơn log đầy đủ. Vì vậy:

- Không nhúng token vào URL.
- Không publish secret trong Pact metadata hoặc provider state description.
- Không lưu toàn bộ environment variables vào manifest.
- Mask credential trong CI logs.
- Không để lộ artifact/report cho người không có quyền.
- Ký attestation bằng identity/secret được quản lý, không commit private key vào repository.
- Kiểm tra dữ liệu nhạy cảm trước khi export evidence cho audit.

Provenance cần đủ thông tin để truy nguyên, nhưng không cần tiết lộ cấu hình vận hành bí mật.

## 26. Những lỗi thường gặp khi gắn source và build vào verification

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Broker có PASS nhưng không tìm thấy commit | Provider version là `latest` hoặc build number | Dùng version bất biến và lưu source SHA |
| Build URL mở ra run mới nhất thay vì run tạo artifact | URL trỏ vào branch/pipeline chung | Dùng run ID/job ID cụ thể |
| Artifact cùng tên nhưng nội dung khác | Registry cho overwrite tag/coordinate | Dùng immutable tag và digest |
| Verification chạy trên JAR, deploy image khác | Rebuild hoặc đóng gói lại sau test | Verify artifact cuối hoặc chứng minh binary identity |
| Consumer Pact không truy được source | Consumer version thiếu commit mapping | Publish version và build provenance từ consumer CI |
| PR result gắn nhầm branch | CI build merge ref nhưng metadata chỉ ghi head branch | Lưu head, base và tested revision riêng |
| Monorepo khó xác định service | Chỉ lưu commit chung | Thêm component path và participant identity |
| Build info trong JAR không khớp CI | Resource được tạo từ biến stale | Tạo metadata từ CI context của run hiện tại |
| Pact Broker result thiếu build link | Verifier integration không publish build URL | Dùng CLI/API tương thích hoặc provenance manifest |
| Build URL hết hạn | Retention ngắn hơn thời gian cần audit | Archive report và manifest |
| Digest trong manifest khác registry | Hash sai file hoặc publish nhầm artifact | Dừng pipeline, đối chiếu artifact thực tế |
| Cùng provider version có nhiều artifact | Version không đủ duy nhất hoặc build không tái lập | Định nghĩa lại version policy và xác minh lại |

## 27. Checklist trước khi publish verification result

| Câu hỏi | Điều kiện chấp nhận |
|---|---|
| Repository identity có rõ không? | Có URL repository chuẩn |
| Source commit có phải revision đã checkout? | SHA được xác nhận từ CI checkout |
| Branch/ref có chính xác không? | Ghi branch nguồn và tested revision nếu khác |
| Build run có định danh không? | Run ID và attempt cụ thể |
| Build URL có đúng run không? | Mở tới pipeline/job đã tạo artifact |
| Artifact có URI bền vững không? | Registry/repository giữ artifact theo policy |
| Digest có được tính từ artifact thật không? | SHA-256/image digest khớp registry |
| Provider version có nhất quán không? | Cùng version trong verifier, Broker và deployment gate |
| Pact/consumer versions có được ghi không? | Xác định được contract đã kiểm tra |
| Verification report có URL không? | Link tới job/report thực tế |
| Build metadata có secret không? | Không chứa token hoặc credential |
| Artifact deploy có phải artifact đã verify không? | Digest khớp |
| `can-i-deploy` có hỏi đúng môi trường không? | Participant/version/environment chính xác |
| Deployment record được ghi đúng lúc không? | Chỉ sau khi triển khai thành công |

## 28. Ghi nhớ

Bằng chứng contract testing cần liên kết được **mã nguồn, build và artifact** với **provider verification result**. Commit SHA cho biết source revision; build URL cho biết lần thực thi tạo artifact; digest xác định nội dung artifact; provider version liên kết kết quả với Pact Broker; deployment record cho biết version nào đang chạy trong environment.

Trong Java/Spring dùng Pact, hãy truyền provider version và branch metadata từ CI context, publish verification result dưới version đó, lưu build/report URL ở nơi công cụ hỗ trợ và duy trì provenance manifest khi cần thêm thông tin. Sau cùng, deployment phải dùng đúng artifact digest đã được xác minh và gọi `can-i-deploy` cho đúng provider version/environment.

Nếu không nối được một verification PASS với commit và artifact cụ thể, nhóm chưa có đủ bằng chứng để khẳng định binary sắp phát hành chính là binary đã được kiểm tra.
