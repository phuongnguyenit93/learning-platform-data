# Đánh giá rủi ro của hợp đồng ignored hoặc in-progress

Trong Spring Cloud Contract, một hợp đồng HTTP thường có hai tác dụng: sinh kiểm thử xác minh implementation phía provider và sinh stub cho consumer test. Khi cả hai luồng được duy trì đúng, consumer có thể phát triển dựa trên ví dụ request/response đã thống nhất, còn provider có bằng chứng thực tế rằng endpoint Java/Spring đáp ứng hợp đồng. Tuy nhiên, không phải contract nào cũng luôn ở trạng thái đủ điều kiện xác minh.

Hai dấu hiệu quan trọng trong Spring Cloud Contract DSL là **`ignored()`** và **`inProgress()`**. Chúng giúp nhóm điều khiển việc xử lý contract, nhưng cũng có thể tạo ra vùng mù kiểm thử:

- Hợp đồng bị **ignored** không đóng góp bằng chứng provider verification đang thực thi theo cách bình thường. Tùy cách cấu hình và phiên bản plugin, test có thể bị đánh dấu ignored/skipped. Việc contract còn sinh ra hoặc được đóng gói thành stub hay không phải được kiểm tra trên output thực tế và chính sách build, không suy đoán từ tên cờ.
- Hợp đồng **in-progress** cho phép tạo stub cho consumer nhưng **không sinh provider test tương ứng**. Consumer có thể xanh nhờ stub của một chức năng provider chưa triển khai; đó là nguy cơ **false positive về tính sẵn sàng tích hợp**, chứ không phải bằng chứng provider tương thích.
- Hợp đồng **active**, được generate và verify thành công, vẫn cần gắn đúng build artifact/version và đúng tập contract đang được sử dụng trước khi được coi là bằng chứng để phát hành.

Bài học này đặt `ignored` và `inProgress` vào bối cảnh chương **DSL hợp đồng HTTP**: request gồm method, URL, query, headers, body; response gồm status, headers, body. Chúng ta sẽ đánh giá rủi ro kỹ thuật và rủi ro quy trình, phân biệt “consumer đã test với stub” với “provider đã được xác minh”, và xây dựng các guardrail cho Maven/Gradle, Spring Boot, Stub Runner, Pact JVM/Pact Broker và CI/CD.

> **Điểm cốt lõi:** Một stub chạy được không đồng nghĩa với một endpoint đã được triển khai; một build xanh không đồng nghĩa với mọi contract được xác minh.

## 1. Các mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích mục đích của `ignored()` và `inProgress()` trong Spring Cloud Contract.
2. Phân biệt test skipped, test không được sinh, test fail và test pass.
3. Nhận diện nguy cơ false positive khi consumer dùng stub in-progress.
4. Đọc tác động của các trạng thái này lên request/response contract HTTP.
5. Dùng `failOnInProgress` như một điều kiện build phù hợp với giai đoạn phát triển hoặc phát hành.
6. Thiết kế chính sách có owner, lý do, thời hạn và bằng chứng cho mỗi ngoại lệ.
7. Kiểm tra số contract đủ điều kiện, số generated tests, skipped tests và stubs.
8. Phân biệt trạng thái SCC ignored/in-progress với Pact pending/WIP pacts.
9. Đề xuất lộ trình chuyển contract từ bản nháp tới verified và được phát hành.
10. Xử lý các tình huống CI xanh giả tạo mà không xóa hoặc nới lỏng hợp đồng tùy tiện.

## 2. Một contract bình thường tạo ra những bằng chứng gì?

Giả sử `catalog-service` cung cấp:

```http
GET /api/products/KB-42
Accept: application/json
```

Response mong đợi:

```json
{
  "id": "KB-42",
  "name": "Mechanical Keyboard",
  "available": true
}
```

Một Spring Cloud Contract Groovy DSL giản lược:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Lookup an available product"

    request {
        method GET()
        url("/api/products/KB-42")
        headers {
            header("Accept", "application/json")
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: "KB-42",
            name: "Mechanical Keyboard",
            available: true
        )
    }
}
```

Với pipeline phù hợp, plugin có thể sinh **provider test** gửi request đến ứng dụng catalog thật trong Spring test context, rồi so khớp response. Plugin cũng có thể sinh **stub** để order-service thử HTTP client mà không cần chạy catalog-service thật.

Hai bằng chứng khác nhau:

| Bằng chứng | Nó chứng minh điều gì? | Nó không tự chứng minh điều gì? |
|---|---|---|
| Consumer test dùng stub | Client consumer tạo request phù hợp với stub và xử lý response mẫu | Provider thật đã triển khai endpoint |
| Provider generated test PASS | Implementation provider trong test environment đáp ứng contract đã được chọn | Mọi consumer ngoài contract đều tương thích; production đã deploy |
| Stub artifact tồn tại | Mô phỏng có thể được tải/sử dụng | Provider đã có code; tất cả generated tests đã chạy |
| CI job exit code 0 | Các bước thực tế trong job kết thúc thành công theo cấu hình | Những bước bị skip/không generate vẫn đã được kiểm tra |
| Deployment/compatibility gate PASS | Đáp ứng điều kiện gate trong dữ liệu và chính sách của hệ thống đó | Không có rủi ro nghiệp vụ, vận hành hay bảo mật nào khác |

Tình huống rủi ro xuất hiện khi nhóm **đánh đồng một trong các bằng chứng yếu hơn với bằng chứng provider verification thành công**.

## 3. Vòng đời contract trong Spring Cloud Contract

Có thể hình dung contract trải qua các trạng thái nghiệp vụ:

```mermaid
flowchart TD
    D["Draft: nội dung đang thống nhất"]
    P["in-progress: stubs có thể được sinh"]
    A["Active: generated provider tests"]
    V["Provider verification PASS"]
    R["Release artifact/stub theo policy"]
    I["Ignored: tạm không xác minh theo cách thông thường"]
    F["Mismatch / FAIL"]
    X["Retired: không còn được hỗ trợ"]

    D --> P
    D --> A
    P --> A
    A --> V
    A --> F
    V --> R
    A --> I
    I --> A
    R --> X
```

Đây là **mô hình quản trị đề xuất**, không phải một state machine chính thức mà plugin tự lưu hoặc tự chuyển. Spring Cloud Contract nhận các thuộc tính DSL và cấu hình build; việc bổ nhiệm owner, kiểm soát release hay xóa ngoại lệ là trách nhiệm của nhóm.

Nên phân biệt **lý do nghiệp vụ** với **cách công cụ xử lý**:

- “Chưa làm xong endpoint” là lý do nghiệp vụ.
- `inProgress()` là biểu thức DSL liên quan đến việc generate tests/stubs.
- `ignored()` là biểu thức đánh dấu contract cần bỏ qua theo cơ chế công cụ.
- “Cho phép merge vào nhánh thử nghiệm nhưng cấm deploy production” là policy do nhóm thiết lập.
- “Đã có bằng chứng provider PASS” là kết quả cần lấy từ test report/build cụ thể.

## 4. Ignored contract là gì?

Trong Spring Cloud Contract, contract có thể được đánh dấu ignored trực tiếp ở mức top-level của DSL:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Legacy endpoint not verified in this test setup"

    ignored()

    request {
        method GET()
        url("/legacy/products/KB-42")
    }

    response {
        status OK()
        body(id: "KB-42")
    }
}
```

Với YAML DSL tương ứng, thuộc tính top-level là:

```yaml
description: Legacy endpoint not verified in this test setup
ignored: true

request:
  method: GET
  url: /legacy/products/KB-42

response:
  status: 200
  body:
    id: KB-42
```

`ignored()` cho biết contract này **không tham gia như một provider verification đang chạy bình thường**. Tài liệu Spring Cloud Contract cũng mô tả cách cấu hình các ignored files ở build plugin; một số đường generation tạo test được đánh dấu ignored/skipped. Đừng đánh đồng “ignored” với “file đã bị xóa”, “contract không còn tồn tại”, hay “mọi artifact liên quan tự động bị loại”. Cần xác minh output cụ thể của plugin version sử dụng, nhất là việc stub được tạo/đóng gói hay không.

### Ignored có thể hữu ích khi nào?

Một số trường hợp **tạm thời**, cần ngoại lệ được quản lý:

- Endpoint cũ vẫn phải giữ đặc tả nhưng test infrastructure đang hỏng do dependency ngoài phạm vi.
- Contract được lưu để phục vụ migration, trong khi nhóm đang sửa provider state setup.
- Một contract bị cô lập để điều tra lỗi không tái hiện được, nhưng chưa thể xóa vì consumer đang dùng.
- Có giới hạn tạm thời trong plugin/test adapter cần workaround được lên lịch.

Tuy nhiên, vì cơ chế bỏ qua làm giảm coverage, nó không nên là cách lâu dài để “làm build xanh”.

### Ignored không chứng minh điều gì?

Nếu contract ignored, không được tuyên bố:

- Endpoint đã được verifier xác minh thành công.
- Một breaking change trên endpoint chắc chắn sẽ bị CI phát hiện.
- Consumer dùng endpoint đã được bảo vệ bởi contract này.
- Xóa hoặc thay đổi endpoint là an toàn chỉ vì pipeline xanh.

Nếu một provider test bị skipped, báo cáo “0 failure” không có nghĩa “1 verified PASS”. **Skipped khác PASS.**

## 5. In-progress contract là gì?

Spring Cloud Contract có cờ top-level:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "New reservation API still under implementation"

    inProgress()

    request {
        method POST()
        url("/api/reservations")
        headers {
            contentType(applicationJson())
        }
        body(
            productId: "KB-42",
            quantity: 2
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            reservationId: "R-900",
            status: "RESERVED"
        )
    }
}
```

YAML DSL có thể biểu diễn trạng thái này bằng:

```yaml
description: New reservation API still under implementation
inProgress: true

request:
  method: POST
  url: /api/reservations
  headers:
    Content-Type: application/json
  body:
    productId: KB-42
    quantity: 2

response:
  status: 201
  headers:
    Content-Type: application/json
  body:
    reservationId: R-900
    status: RESERVED
```

**Semantics cốt lõi được tài liệu Spring Cloud Contract xác nhận:** contract in-progress **không sinh provider-side test tương ứng nhưng vẫn cho phép sinh stub**. Điều này hỗ trợ consumer phát triển trước khi provider hoàn thành implementation.

```mermaid
flowchart TD
    C["HTTP Contract in-progress"]
    S["Generated stub"]
    T["Generated provider test"]
    U["Consumer dùng Stub Runner"]
    P["Provider implementation chưa xong"]
    G["Consumer test PASS"]
    Q["Provider verification chưa có bằng chứng"]

    C --> S --> U --> G
    C -.->|"Không sinh theo trạng thái này"| T
    P --> Q
    G -.->|"Không suy ra"| Q
```

Đây là **một sự đánh đổi có chủ ý**, không phải một cơ chế bảo đảm production readiness. Hợp đồng đang tiến hành có thể mô tả response mà server thực chưa trả được.

### Lợi ích đúng của in-progress

Consumer có thể:
- Thiết kế client request trước.
- Viết deserialize logic và UI behavior.
- Chạy tests có stub tái lập.
- Phát hiện thay đổi format được đề xuất.
- Thảo luận cùng provider dựa trên một bản đặc tả cụ thể.

Nhưng consumer test xanh ở đây chứng minh client tương tác tốt với **stub của tương lai**, không chứng minh hệ thống hiện tại hoạt động end-to-end.

## 6. So sánh ignored và in-progress

| Tiêu chí | Active bình thường | Ignored | In-progress |
|---|---|---|---|
| Mục đích | Verify behavior hiện hữu | Loại/tạm bỏ qua verification theo cấu hình | Cho phép consumer phát triển trước implementation |
| DSL Groovy | Không cần cờ đặc biệt | `ignored()` | `inProgress()` |
| DSL YAML | Không đặt cờ | `ignored: true` | `inProgress: true` |
| Provider verification | Generated test được chạy nếu build cấu hình đúng | Bị bỏ qua/skipped hoặc không được thực thi như test bình thường | Không sinh provider test cho contract này |
| Stub | Có thể được sinh theo build | **Phải kiểm tra behavior của plugin/output** | Có thể được sinh |
| Bằng chứng provider PASS | Có nếu test chạy và PASS | Không có từ test bị bỏ qua | Không có từ generated test đã bị loại |
| Rủi ro chính | Fixture/generation/selection sai | Coverage bị che; quên khôi phục test | Consumer xanh nhờ behavior chưa triển khai |
| Rào chắn nên có | Test count và result | Governance ngoại lệ + kiểm tra skipped | `failOnInProgress` trong release gate |

Trong bảng này, “không có provider verification PASS” là kết luận về **bằng chứng của riêng contract từ cơ chế generate/run hiện tại**, không phải tuyên bố provider chắc chắn sai. Provider có thể hoạt động đúng nhưng chưa được chứng minh bởi contract test đó.

### Vì sao không gộp hai cờ?

- `ignored` thích hợp biểu đạt việc tạm không xác minh một contract.
- `inProgress` thích hợp biểu đạt một contract mới chưa có implementation, trong khi consumer cần stub.

Nếu sử dụng `ignored` cho chức năng mới, nhóm có thể bỏ lỡ lợi ích stub/feedback dự kiến hoặc làm trạng thái release khó hiểu. Nếu sử dụng `inProgress` để che một test provider fail kéo dài, nhóm có nguy cơ phát hành stub thể hiện behavior thực tế không có. Hãy dùng đúng nghĩa và ghi rõ nguyên nhân.

## 7. Rủi ro 1 — False positive từ stubs in-progress

Tình huống:

1. Order-service cần API `POST /api/reservations`.
2. Catalog/inventory team viết contract in-progress.
3. Plugin tạo stub trả `201 Created`.
4. Order-service dùng Stub Runner và test PASS.
5. Provider chưa có endpoint hoặc mới trả `404`.
6. Nhóm nhìn “consumer contract tests xanh” và cho phép release integration.

Hệ quả: khi deploy consumer với provider hiện hữu, request có thể fail ngay lập tức.

**Đây là rủi ro quan trọng nhất của in-progress:** stub mô phỏng một lời hứa, không phải xác nhận lời hứa đã được thực thi.

### Bằng chứng nào còn thiếu?

Cần ít nhất:
- Provider implementation tồn tại.
- Test provider được tạo sau khi bỏ `inProgress()`.
- Test thực sự chạy trên endpoint/serializer/binding thật.
- Provider state/fixture đúng và độc lập.
- Generated test PASS.
- Kết quả gắn với đúng provider build sẽ deploy.
- Consumer version cần hỗ trợ được chọn đúng trong release policy.

Stub artifact duy nhất không đáp ứng các điều kiện này.

## 8. Rủi ro 2 — Ignored che breaking change

Giả sử contract cho GET:

```http
GET /api/products/KB-42
```

Response cũ:

```json
{"id":"KB-42","available":true}
```

Provider đổi `available` từ JSON boolean thành string:

```json
{"id":"KB-42","available":"true"}
```

Nếu contract này bị ignored, một generated test đáng lẽ phát hiện mismatch có thể không được chạy. CI có thể xanh vì những test khác không bao phủ `available`.

Đặc biệt nguy hiểm khi consumer Java dùng record:

```java
public record ProductResponse(
    String id,
    boolean available
) {}
```

Một số serializer/deserializer có thể coercion, một số cấu hình có thể từ chối hoặc đổi semantics. Không nên dựa vào coercion như lời bảo đảm tương thích. Nếu contract active và kiểm tra wire type, thay đổi có khả năng bị phát hiện trước deploy.

### Lỗi quản trị thường gặp

- Đánh dấu ignored để tránh blocker CI rồi không đặt lịch khôi phục.
- Reviewer chỉ nhìn tổng số passed tests, không xem skipped.
- Test bị ignored nhiều tháng dù consumer production vẫn dùng API.
- Một file ignored chứa interaction quan trọng về bảo mật/tenant.
- Stub artifact từ contract đó vẫn có mặt theo cách build cụ thể, làm consumer test xanh nhưng provider không còn verifier coverage.

Vì vậy, **ignored phải có owner và thời hạn**, không phải một trạng thái “bình thường mới”.

## 9. Rủi ro 3 — Coverage denominator bị che

Một báo cáo test có thể là:

```text
HTTP contracts trong repository:          12
Contracts ignored:                        3
Contracts in-progress:                    2
Contracts active đủ điều kiện verify:     7
Generated provider tests được chạy:       7
Passed:                                   7
Failed:                                   0
```

Nhìn riêng “7/7 passed” dễ tạo cảm giác 100% coverage. Nhưng chỉ 7 trong 12 contract của repository có bằng chứng verification hiện tại.

Cần báo cáo cả **tử số** và **mẫu số**:

```text
eligible = số contract kỳ vọng phải verify ở giai đoạn này
executed = số provider test tương ứng thực sự chạy
passed = số test thực sự PASS
ignored = số contract/test đã bị bỏ qua
in_progress = số contract cho phép tạo stub nhưng chưa verify
```

Một số chỉ số hữu ích:
- `verifiedEligibleRate = passed / eligible`, chỉ có nghĩa khi `eligible > 0`.
- `unverifiedContractCount = ignored + in_progress + missingVerification` (sau khi tránh đếm trùng).
- `skippedTestCount` từ JUnit/test report.
- `stubOnlyContractCount`: contract có stub nhưng không có provider test đã chạy.
- `unverifiedAgeDays` và `overdueExceptionCount`.

Đây là mô hình đo lường đề xuất, không phải tập metric mặc định Spring Cloud Contract tự xuất. Số contract “discovered”, “eligible”, “generated”, “executed” có thể khác nhau; cần ghi tên metric chính xác.

### Không dùng tỷ lệ khi mẫu số bằng 0

Nếu toàn bộ contract bị ignored/in-progress, `eligible = 0`. Một dashboard hiển thị “100% pass” trong trường hợp này là sai về ngữ nghĩa. Nên hiển thị “NO VERIFICATION EVIDENCE” hoặc một trạng thái blocking theo release policy.

## 10. Rủi ro 4 — Test xanh nhưng phạm vi bị bỏ trống

Không chỉ các cờ DSL mới có thể tạo “coverage gap”. Một số cấu hình build cũng gây hiện tượng tương tự:

- Đường dẫn contracts không được plugin scan.
- Files bị excluded/included sai.
- Test generation task không chạy.
- Generated test source không được đưa vào source set.
- JUnit engine không phát hiện tests.
- Gradle/Maven job bật skip tests.
- Build reports bị bỏ qua hoặc continue-on-error.
- Contract test task không nằm trong release pipeline.
- Test bị disabled bằng annotation hoặc filter.
- Stub artifact còn tồn tại từ build trước.

**Một build xanh không thể được dùng làm bằng chứng** nếu không có số lượng test dự kiến và bằng chứng chúng đã được thực thi.

Cần phân biệt:
- `ignored()` trong contract source.
- `ignoredFiles` hoặc pattern của plugin (tùy build).
- `excludedFiles` khiến contract không được xử lý trong một bước.
- `@Disabled`/`@Ignore` ở JUnit test.
- Bỏ qua test task bằng CI/build flag.
- Test filtering khiến interaction không được chọn.
- Hợp đồng `inProgress()` không tạo provider test.

Mọi cơ chế đều có thể làm giảm coverage, nhưng cơ chế và cách phát hiện khác nhau. Đừng tìm `ignored()` duy nhất rồi tuyên bố không có hợp đồng nào bị bỏ qua.

## 11. `failOnInProgress`: chặn bản nháp lọt vào release

Tài liệu Spring Cloud Contract nêu thuộc tính plugin **`failOnInProgress`**, với giá trị mặc định **`true`** trong các phiên bản được mô tả bởi tài liệu hiện hành. Khi bật, build sẽ fail nếu phát hiện contract in-progress thuộc phạm vi xử lý.

Trong giai đoạn phát triển nhánh thử nghiệm, nhóm có thể tạm cấu hình `false` để tạo stubs phục vụ consumer chưa được provider triển khai. Nhưng với pipeline release/production, nên duy trì chặn in-progress.

### Minh họa Maven plugin

```xml
<plugin>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-contract-maven-plugin</artifactId>
    <version>YOUR_COMPATIBLE_SCC_VERSION</version>
    <extensions>true</extensions>
    <configuration>
        <failOnInProgress>true</failOnInProgress>
    </configuration>
</plugin>
```

Đây là mảnh cấu hình minh họa. Một build Maven hoàn chỉnh cần khai báo version và dependencies theo Spring Boot/Spring Cloud release train tương thích. Không dùng placeholder nguyên trạng.

### Minh họa Gradle contract extension

```groovy
contracts {
    // Dùng trong release verification policy.
    failOnInProgress = true
}
```

Tên extension/property và kiểu cấu hình cần đối chiếu phiên bản Gradle plugin đang dùng. Nếu build cấu hình bằng Kotlin DSL, cách truy cập property có thể khác.

### Điều cần phân biệt

`failOnInProgress=true` giúp chặn loại rủi ro **in-progress**. Nó **không tự bảo đảm**:
- Không còn ignored contracts.
- Mọi provider test đã thực thi.
- Mọi consumer version production đã được verify.
- Stub artifact không còn từ build trước.
- Provider states không chứa mock chính endpoint.
- Các test bổ sung về hiệu năng/security/idempotency đã chạy.

Do đó đây là một rào chắn cần thiết, không phải điều kiện đủ để release.

## 12. Phân biệt chính sách development và release

Một policy đề xuất:

| Ngữ cảnh | In-progress | Ignored | Hành động |
|---|---|---|---|
| Local/feature branch | Có thể cho phép có thời hạn | Chỉ ngoại lệ được review | Sinh stub cho consumer, ghi rõ chưa verify |
| PR branch | Có thể có nếu PR chỉ là draft và policy cho phép | Phải có owner/ticket | Báo cáo stub-only và skipped test count |
| Merge vào main | Tùy team; nên hạn chế rõ | Không cho ngoại lệ vô thời hạn | Bảo đảm biết chính xác contract chưa verify |
| Release candidate | **Chặn** nếu in-progress trong phạm vi phát hành | **Chặn** nếu ignored ảnh hưởng contract cần hỗ trợ | Provider tests đã thực thi và PASS |
| Production deployment | Không lấy stub-only làm bằng chứng | Không gọi skipped thành PASS | Verify build/version được deploy và compatibility gate |
| Emergency hotfix | Chỉ ngoại lệ theo quy trình rủi ro được duyệt | Phải ghi phạm vi/gỡ bỏ ngoại lệ | Có kế hoạch khôi phục kiểm thử, không che số liệu |

Bảng trên là **khuyến nghị quản trị**, không phải quy tắc tự động của plugin. Một số đội cho phép contract in-progress nằm trên main nhằm giữ feedback nhanh, nhưng release gate phải phân biệt rõ “chưa triển khai” với “đã verify”.

### Policy thay vì cảm tính

Nếu nhóm cho phép in-progress ở CI:
- Phạm vi chỉ trên nhánh thử nghiệm hoặc artifact chưa release.
- Có giới hạn thời gian.
- Có cảnh báo hiển thị trong test summary.
- Không dùng pass từ stub làm cơ sở xác nhận provider readiness.
- Có người chịu trách nhiệm chuyển contract thành active.

## 13. Một hợp đồng HTTP in-progress có thể “hứa” sai những gì?

Không chỉ thiếu endpoint; ngay cả khi endpoint đã có một phần, stub có thể trả behavior mà provider chưa hỗ trợ.

Ví dụ contract:

```groovy
Contract.make {
    description "Create reservation with idempotency key"
    inProgress()

    request {
        method POST()
        url("/api/reservations")
        headers {
            contentType(applicationJson())
            header("Idempotency-Key", "order-201")
        }
        body(
            sku: "KB-42",
            quantity: 2
        )
    }

    response {
        status CREATED()
        body(
            reservationId: "R-900",
            status: "RESERVED"
        )
    }
}
```

Consumer có thể test rằng:
- Gửi đúng `POST`.
- Dùng đúng path.
- Gửi `Idempotency-Key`.
- Serialize `quantity` là JSON number.
- Deserialize response 201.

Nhưng chưa có provider test nên vẫn chưa có bằng chứng:
- Spring controller nhận chính xác `Idempotency-Key`.
- API support JSON body format này.
- Field `sku` được deserialize đúng.
- Provider có tồn kho và thực hiện reservation.
- Lặp cùng idempotency key không sinh nhiều reservation.
- Các status 409/422 khi nghiệp vụ lỗi là chính xác.

Phải **phân loại từng claim**. Stub giúp kiểm thử client contract syntax/behavior, không bảo đảm provider persistence, concurrency, authorization hoặc business side effects.

## 14. Case study — Một lần release xanh giả tạo

Giả sử hệ thống gồm:

- `checkout-service`: consumer HTTP.
- `inventory-service`: provider.
- Spring Cloud Contract DSL: contract mới cho tạo reservation.
- Stub Runner: phục vụ consumer test.
- CI: build cả hai service, nhưng chưa có release guard.

Dòng thời gian:

```text
T0: Contract mới được viết và đánh dấu inProgress().
T1: Inventory build sinh stub reservation và publish vào test repository.
T2: Checkout test gọi stub, nhận 201 và PASS.
T3: Inventory code chưa triển khai POST /api/reservations.
T4: Release job chỉ nhìn consumer tests PASS và một số unit tests.
T5: Checkout deploy, gọi inventory production, nhận 404/405.
```

### Nguyên nhân gốc

Release gate đã đánh đồng **contract exists + stub exists + consumer tests PASS** với **provider implementation verified**.

### Phát hiện sớm

Một báo cáo release có thể ghi:

```text
contract: create-reservation
status: IN_PROGRESS
stubGenerated: YES
providerTestGenerated: NO
providerVerification: NOT_AVAILABLE
consumerStubTest: PASS
releaseDecision: BLOCK
```

Đây là định dạng báo cáo minh họa do pipeline tự xây dựng; Spring Cloud Contract không mặc định xuất đúng JSON/text này.

### Khắc phục

1. Chặn release khi còn contract in-progress trong phạm vi.
2. Implement endpoint và provider state.
3. Gỡ `inProgress()`.
4. Generate và chạy provider verification.
5. Nếu PASS, publish stub/artifact đã được xác minh theo policy.
6. Rerun consumer tests nếu contract đổi.
7. Gắn bằng chứng với commit/artifact sẽ deploy.

Không cần xóa contract để chữa lỗi. Vấn đề là **chưa có provider evidence**, không phải contract tồn tại.

## 15. Đánh giá rủi ro theo tác động, khả năng và khả năng phát hiện

Có thể dùng mô hình đơn giản:

- **Severity (S)**: nếu rủi ro xảy ra, tác động lớn đến đâu?
- **Likelihood (L)**: mức dễ xảy ra trong workflow hiện tại?
- **Detectability gap (D)**: khó phát hiện trước production đến đâu?

Ví dụ dùng thang 1–5, điểm rủi ro tham khảo là `R = S × L × D`. Đây là **công cụ ưu tiên nội bộ**, không phải chỉ số do Spring Cloud Contract hoặc Pact tính sẵn.

| Contract | S | L | D | Điểm | Ưu tiên minh họa |
|---|---:|---:|---:|---:|---|
| GET catalog ignored, consumer production dùng mỗi ngày | 4 | 3 | 4 | 48 | Cao |
| POST payment in-progress, consumer sắp deploy | 5 | 4 | 5 | 100 | Rất cao |
| GET demo-only in-progress trên branch thử nghiệm | 1 | 2 | 2 | 4 | Thấp |
| Header auth ignored trên endpoint đa tenant | 5 | 3 | 5 | 75 | Rất cao |
| Stub in-progress có owner và release gate chặn | 3 | 2 | 1 | 6 | Thấp hơn |

Các điểm là **số giả định để minh họa**, không phải đánh giá thực tế một dự án. Người quản lý phải xác định ngưỡng chặn và không dùng điểm số thay cho quy tắc bắt buộc về an toàn, bảo mật hoặc tính đúng đắn.

### Những yếu tố khiến mức rủi ro tăng

- Consumer version đã deployed sử dụng interaction.
- Endpoint tạo dữ liệu hoặc thanh toán, không chỉ đọc.
- Contract liên quan authorization/tenant data.
- Không có provider verification thay thế.
- Thời gian ignored/in-progress kéo dài.
- Không rõ owner hoặc deadline.
- Release pipeline không kiểm tra test count.
- Stub artifact bị publish như bản “đã verify”.
- Bản provider đang triển khai không khớp với contract/stub version.
- Có nhiều consumer không dễ rollback đồng thời.

## 16. Ignored tạm thời phải có lý do và hạn xử lý

Một ngoại lệ tốt cần ghi:

| Trường quản trị | Ví dụ |
|---|---|
| Contract identifier | `get-legacy-price` |
| Trạng thái | Ignored |
| Lý do | Provider state setup phụ thuộc DB schema đang di chuyển |
| Owner | Nhóm pricing |
| Ticket | `CT-142` |
| Ngày tạo ngoại lệ | Ngày tạo PR |
| Hạn khôi phục | Trước release candidate |
| Consumer bị ảnh hưởng | `checkout-service` bản đang deployed |
| Kiểm thử thay thế | Integration test cụ thể, nếu có |
| Release decision | Chặn nếu chưa khôi phục/không có waiver được phê duyệt |

Đây là **metadata quản trị ngoài DSL**, ví dụ ticket, pull request checklist hoặc dashboard CI. Đừng tự sáng tạo một field DSL tên `owner` rồi kỳ vọng Spring Cloud Contract hiểu nó như một trạng thái kiểm thử có hiệu lực.

### Đừng đặt deadline nhưng không có enforcement

Một comment:

```groovy
// TODO: remove ignored next week
ignored()
```

không đủ. Không có công cụ nào tự động chặn chỉ vì một comment đã quá hạn. Hãy đưa exception registry vào review và release gate của CI theo quyền/quy trình tổ chức, hoặc tạo task bắt buộc theo owner.

## 17. Đọc đúng test reports: PASS, FAIL, SKIPPED, NOT GENERATED

Bốn trạng thái khác nhau:

1. **PASS**: test thực sự được chọn, chạy và thỏa assertion.
2. **FAIL**: test chạy nhưng assertion/fixture/context/build bị lỗi.
3. **SKIPPED/IGNORED**: test được nhận diện nhưng không chạy như bình thường.
4. **NOT GENERATED**: không có provider test tương ứng để JUnit phát hiện.

Không được đổi nhãn `NOT GENERATED` thành `PASS`. Với in-progress, không sinh provider test là behavior được thiết kế; đó chính là điều khiến contract chưa có bằng chứng implementation.

### Một ví dụ report

```text
Expected supported HTTP contracts: 10
Discovered contract definitions:   10
Marked ignored:                    1
Marked in-progress:                2
Provider tests executed:           7
Provider tests passed:             7
Provider tests failed:             0
Unverified contracts:              3
Release verdict:                   BLOCK
```

Nếu chỉ trích hai dòng “7 passed, 0 failed” thì câu chuyện bị bóp méo.

### Cẩn thận với “skipped test count”

Tùy plugin/version, ignored có thể biểu hiện là generated test được đánh dấu ignored, hoặc bị loại khỏi tập test được thực thi. Vì vậy **không nên chỉ đọc JUnit skipped count để kết luận số ignored contracts**. Cần đối chiếu contract source/manifest, generation logs và test reports.

### Kiểm tra đầu vào và đầu ra

Đường kiểm tra an toàn gồm:
- Đếm contract definitions được tìm thấy.
- Xác định contract `ignored` và `inProgress`.
- Đếm expected active contracts.
- Xác nhận generated tests tương ứng.
- Xác nhận test engine thực thi đúng số cần thiết.
- Liên kết từng test result với contract identifier.
- Kiểm tra artifact stub được publish từ build nào.

## 18. Không nhầm với `excludedFiles` và `failOnNoContracts`

Có những cách khác khiến contract không được kiểm tra:

- `excludedFiles`: chọn các file không xử lý theo cấu hình plugin.
- `includedFiles`: giới hạn tập contract được xem xét.
- `ignoredFiles`: chọn file được xử lý theo hướng ignored (chi tiết theo plugin version).
- `failOnNoContracts`: kiểm soát trường hợp không tìm thấy contract trong một số plugin/release.
- `failOnInProgress`: kiểm soát trường hợp có contract in-progress.

**Chúng không phải tên khác của cùng một flag.** Một file bị exclude có thể không xuất hiện trong cơ chế generated test. Một contract in-progress vẫn cho phép sinh stub, nhưng không có generated provider test. Một contract ignored cần được đối chiếu behavior cụ thể.

Maven plugin documentation có mục `ignoredFiles` mô tả cơ chế tạo tests được đánh dấu ignored. Vì vậy, trước khi tuyên bố `ignored` “xóa hoàn toàn contract khỏi mọi output”, hãy kiểm tra plugin version, task generation và stub artifact của chính dự án.

### Không biến fail-on-none thành “tắt mọi cảnh báo”

Nếu một module đáng lẽ có 20 contract, nhưng plugin tìm thấy 0 do sai đường dẫn, cho phép build pass không đồng nghĩa 20 contract đã được verify. Hãy dùng guardrail số lượng tối thiểu hoặc manifest of expected contracts để ngăn “green due to no tests”.

## 19. Tách stub artifact theo mức độ tin cậy

Một cải tiến quy trình là phân loại artifact:

- **Provisional stubs**: mô phỏng contract in-progress để consumer phát triển sớm.
- **Verified stubs**: stubs từ hợp đồng mà provider verification tương ứng đã PASS theo policy.
- **Retired stubs**: chỉ dùng để chạy regression/migration nếu cần; không quảng cáo là API hiện hành.

Đây là nhãn quy trình đề xuất, không phải ba classifier bắt buộc của Spring Cloud Contract.

### Tại sao cần phân loại?

Nếu consumer phụ thuộc vào một stub “provisional” mà nhóm hiểu nhầm là đã verified, deployment có thể hỏng. Hãy truyền confidence level cùng version metadata và không cho release gate sử dụng provisional artifact làm bằng chứng provider readiness.

Ví dụ artifact coordinates giả định:

```text
com.example:inventory-service:2.4.0-dev:stubs
com.example:inventory-service:2.4.0:stubs
```

Tên version chỉ để minh họa. Cần tránh tình trạng cùng một tọa độ/version mutable bị thay từ provisional sang verified mà không thay đổi version hoặc provenance.

## 20. Consumer Stub Runner test: đúng nhưng chưa đủ

Ví dụ consumer-side:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:2.4.0-dev:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class InventoryClientContractTest {

    @Test
    void orderClientCreatesReservation() {
        // Gọi InventoryClient thật tới stub server.
        // Verify method, URL, query, headers, JSON body.
        // Assert consumer xử lý response 201.
    }
}
```

Đây là code minh họa; repository root, stub ID syntax, resolver config, import và dynamic port wiring phụ thuộc version/kiến trúc của project.

Nếu stub được sinh từ contract in-progress:
- Test consumer có thể và nên chạy để kiểm tra client.
- Báo cáo phải chỉ rõ “stub provisional”.
- Kết quả PASS không được gắn nhãn “provider verified”.
- Trước khi triển khai consumer phụ thuộc endpoint mới, cần provider implementation và verification thật.

Nếu stub bắt đầu sai request shape, consumer có thể học một hợp đồng sai. Owner hai bên phải thống nhất contract trước hoặc trong giai đoạn in-progress.

## 21. Khi nào chuyển in-progress thành active?

Một checklist thực tế:

- [ ] Method và path đã được provider implement.
- [ ] Query/header/body binding đúng theo contract.
- [ ] Request validation có error behavior phù hợp.
- [ ] Response status/content type/body đúng.
- [ ] Provider state fixture đủ và độc lập.
- [ ] Không còn hard-coded fake controller/stub thay provider implementation.
- [ ] Đã gỡ `inProgress()` hoặc `inProgress: true`.
- [ ] `failOnInProgress` không phát hiện bản nháp còn sót trong release scope.
- [ ] Generated provider test được tạo và chạy.
- [ ] Test PASS với implementation thật.
- [ ] Stub artifact được tạo/publish theo policy sau verification.
- [ ] Consumer được xác minh lại nếu contract request/response thay đổi.
- [ ] CI gate xét đúng provider build và consumer versions đang hoạt động.

### Tránh sai lầm “chỉ xóa cờ”

Bỏ `inProgress()` mà không thiết lập provider state có thể khiến generated test fail 404/500. Đó là tín hiệu hữu ích: contract đang yêu cầu behavior chưa được implementation đáp ứng. Đừng giải quyết bằng cách thay lại in-progress cho đến khi build xanh mà không ghi nhận vấn đề.

Đôi khi contract cần sửa vì đặc tả ban đầu chưa đúng. Khi đó hai bên phải review và cập nhật consumer test/stub cùng provider behavior; đừng chỉ nới matcher đến mức mọi response đều PASS.

## 22. Khi nào gỡ ignored?

Trước khi gỡ `ignored()`:
1. Xác nhận contract vẫn phản ánh consumer cần hỗ trợ.
2. Khắc phục nguyên nhân gốc khiến nó bị ignore.
3. Chuẩn bị provider state độc lập cho interaction.
4. Xác nhận base test và HTTP adapter đúng.
5. Chạy generated test trên controller/application thật.
6. Nếu mismatch, sửa implementation hoặc review thay đổi contract với consumer.
7. Xác nhận contract không còn trong ignored patterns của plugin.
8. Kiểm tra số test được chạy tăng đúng như kỳ vọng.
9. Đóng exception ticket và lưu bằng chứng.
10. Chỉ cân nhắc release khi những contract được support đều có verification phù hợp.

### Nếu endpoint thực sự đã bị retire

Đừng giữ ignored vĩnh viễn chỉ vì không ai dám đụng. Cần xác minh không còn consumer phiên bản được hỗ trợ đang dùng endpoint. Trong môi trường có Pact Broker, deployed/released versions và can-i-deploy giúp hỗ trợ quyết định tương thích; trong SCC workflow, theo dõi stub/consumer versions và contract ownership.

Một endpoint bị retire có thể được xóa khỏi contract source theo policy sau khi consumer migration hoàn tất. Xóa contract không phải cách chữa một test provider fail khi consumer vẫn cần behavior đó.

## 23. Những thay đổi HTTP nguy hiểm nếu contract bị bỏ qua

| Phần HTTP | Thay đổi provider | Điều contract bị ignored/in-progress có thể không phát hiện |
|---|---|---|
| Method | `GET` thành `POST` | Client cũ gọi sai method, nhận 405 |
| URL | `/api/products/{id}` đổi path | 404 hoặc route khác |
| Query | `page` từ zero-based thành one-based | Kết quả trang khác |
| Header | Bắt buộc `X-Tenant-Id` mới | Client cũ bị 4xx |
| Content-Type | JSON chuyển sang vendor media type | 415 hoặc deserialization fail |
| Body field | `sku` đổi thành `productCode` | Provider không bind request cũ |
| JSON type | `quantity: 2` thành `"2"` | Validation/coercion khác |
| Null semantics | Field absent và explicit null bị gộp | PATCH cập nhật sai |
| Response status | `201` thành `200` | Client logic lỗi theo status |
| Auth | Đổi scope/role yêu cầu | 401/403 ở production |
| Idempotency | Bỏ xử lý key trùng | Duplicate reservation/payment |

Những thay đổi này thường đáng được phát hiện bằng request/response contract. Nếu contract liên quan đang bị ignored hoặc in-progress, nhóm phải tự hỏi **bằng chứng thay thế nào đang bảo vệ behavior đó**.

## 24. Rủi ro bảo mật khi ignore authentication/authorization contracts

Một contract HTTP có thể mô tả:
- Thiếu Authorization trả 401.
- Không đủ quyền trả 403.
- Consumer gửi tenant header hoặc token claim phù hợp.
- Body không lộ trường nhạy cảm.
- Request validation từ chối field ngoài policy.

Nếu chỉ giữ interaction happy path mà ignore negative security contract:
- Consumer có thể không xử lý 401/403 đúng.
- Provider có thể nới lỏng security filter mà contract gate không biết.
- Tenant isolation có thể sai mà stub vẫn luôn trả 200.
- Developer có thể hiểu lầm “contract tests pass” bao phủ bảo mật.

**Contract testing không thay thế security testing.** Ngay cả contract active, matcher request/response không tự chứng minh token signature, permission matrix hoặc cross-tenant isolation. Nhưng ignored/in-progress làm thiếu thêm một lớp bảo vệ hành vi giao tiếp. Vì vậy, contracts liên quan auth và dữ liệu nhạy cảm nên có mức severity cao và yêu cầu phê duyệt ngoại lệ nghiêm ngặt.

## 25. Phân biệt với Pact pending và WIP pacts

Trong hệ sinh thái Pact, có các khái niệm **pending pacts** và **work-in-progress (WIP) pacts** khi chọn/verify contracts từ Pact Broker. Chúng **không tương đương** với `inProgress()` của Spring Cloud Contract.

| Khái niệm | Hệ thống | Ý nghĩa cốt lõi |
|---|---|---|
| `ignored()` | Spring Cloud Contract DSL | Bỏ qua verification theo cơ chế SCC |
| `inProgress()` | Spring Cloud Contract DSL | Cho phép stub nhưng không sinh provider test tương ứng |
| `failOnInProgress` | SCC build plugin | Cho phép build fail khi có contract in-progress |
| Pending pact | Pact Broker/provider verification | Xử lý việc Pact mới chưa được provider hỗ trợ theo pending policy, không đồng nghĩa test không được thực hiện |
| WIP pact | Pact Broker selectors | Chọn các Pact đang phát triển theo chính sách Broker, không phải stub-only SCC contract |
| `can-i-deploy` | Pact Broker CLI/workflow | Truy vấn compatibility evidence cho versions/environments, không tự sinh provider implementation |

Trong Pact provider verification có pending behavior, một mismatch vẫn có thể được thực thi và ghi nhận; chính sách quyết định có làm build fail hay không. Không được hiểu “pending” là “đã pass” hoặc “không cần verify”.

Trong SCC in-progress, chính generated provider test của contract đó không được tạo, trong khi stub có thể có. Hai mô hình tạo khoảng trống bằng chứng khác nhau và cần guardrail khác nhau.

### Không dùng Pact Broker để “chữa” in-progress SCC

Pact Broker không tự xác nhận một Spring Cloud Contract stub in-progress đã có implementation. Nếu tổ chức dùng cả Pact và SCC, phải theo dõi riêng bằng chứng:
- Pact verification results theo Pacticipant version.
- SCC generated provider tests và stub artifact theo build/version.
- Trạng thái in-progress/ignored của SCC contracts.

Đừng chuyển số lượng Pact verification PASS thành tuyên bố SCC contracts đều được verify.

## 26. Thiết kế một release gate nhiều lớp

Một release gate tốt nên có các lớp:

```mermaid
flowchart TD
    A["Release candidate"]
    B{"Còn contract in-progress?"}
    C{"Ignored ảnh hưởng contract được hỗ trợ?"}
    D{"Generated provider tests đủ và đã chạy?"}
    E{"Tests PASS?"}
    F{"Consumer versions tương thích?"}
    G["Được phép triển khai theo policy"]
    X["BLOCK / xử lý ngoại lệ"]

    A --> B
    B -->|"Có"| X
    B -->|"Không"| C
    C -->|"Có"| X
    C -->|"Không"| D
    D -->|"Không"| X
    D -->|"Có"| E
    E -->|"Không"| X
    E -->|"Có"| F
    F -->|"Không"| X
    F -->|"Có"| G
```

Đây là **policy đề xuất**, không phải lệnh/plugin tích hợp sẵn duy nhất.

### Lớp 1 — Contract inventory

Đếm toàn bộ contracts được sở hữu và expected trong release. Kiểm tra ignored/in-progress và excluded files.

### Lớp 2 — Plugin guard

Giữ `failOnInProgress=true` cho release scope. Không tự động override sang false chỉ vì build fail.

### Lớp 3 — Test execution evidence

Xác nhận generated tests tồn tại, được test runner nhận diện, executed và PASS. Có test report với nguồn build.

### Lớp 4 — Artifact provenance

Stub/test results phải gắn với đúng commit/version. Không lấy artifact từ local cache cũ thay cho output mới mà không biết.

### Lớp 5 — Consumer compatibility

Đối chiếu contract mà consumer versions đang dùng. Nếu dùng Pact Broker, chạy `can-i-deploy` theo đúng environment; nếu dùng SCC, có process xác nhận stub versions/consumer compatibility tương ứng.

### Lớp 6 — Deployment record

Sau deploy thành công, cập nhật deployment metadata theo hệ thống đang dùng. Một test PASS trước deploy không tự động chứng minh phiên bản mới đã chạy trên production.

## 27. Build xanh nhưng không có bằng chứng: các anti-pattern

| Anti-pattern | Tại sao nguy hiểm | Cách khắc phục |
|---|---|---|
| Đổi failed contract thành ignored | Che implementation mismatch | Sửa root cause; ngoại lệ ngắn hạn có owner |
| Gắn in-progress vào endpoint chưa kịp hoàn thành trước release | Consumer PASS với stub chưa được verify | Chặn release, hoàn thành provider implementation |
| Tắt `failOnInProgress` trên release pipeline | Bỏ guard mặc định | Tách development và release policies |
| Chỉ đọc số tests passed | Bỏ qua skipped/not-generated | Đối chiếu contract inventory và test report |
| Publish provisional stub dưới version production | Consumer tưởng đã verified | Tách artifact/version/provenance |
| Dùng matcher quá rộng | Test không bảo vệ schema/behavior | Chọn matcher theo dependency thực |
| Mock chính provider controller trong test base | Test chỉ verify fake | Chạy qua application boundary thực |
| Exclude contract bằng file pattern mà không báo cáo | Coverage biến mất âm thầm | Giám sát included/excluded inventory |
| Không có deadline cho ignored | Test mất coverage lâu dài | Ticket/owner/SLA/exception gate |
| Dùng test count từ cache build cũ | Evidence không gắn build hiện tại | Xác minh provenance và task execution |
| Cho rằng WIP Pact = SCC in-progress | Lẫn hai workflow | Phân biệt Broker policy và SCC DSL |
| Xóa contract cũ để pass gate | Phá consumer production | Migrate consumer versions trước |

## 28. Checklist phê duyệt contract ignored

Trước khi chấp nhận `ignored()`:

- [ ] Có lý do kỹ thuật cụ thể, không chỉ “test đỏ”.
- [ ] Có owner và ticket.
- [ ] Có deadline hoặc điều kiện gỡ.
- [ ] Biết consumer versions nào chịu ảnh hưởng.
- [ ] Đã đánh giá severity của behavior bị bỏ.
- [ ] Xác định test nào sẽ bị skipped hoặc không được thực thi.
- [ ] Đã kiểm tra behavior stub/output của plugin version thực tế.
- [ ] Không đánh dấu skipped thành PASS trong report.
- [ ] Có kiểm thử thay thế phù hợp nếu rủi ro cao.
- [ ] Release gate biết contract này đang ignored.
- [ ] Không được release nếu policy yêu cầu provider verification.
- [ ] Có kế hoạch khôi phục hoặc retire contract.

## 29. Checklist phê duyệt contract in-progress

Trước khi chấp nhận `inProgress()`:

- [ ] Đây thật sự là chức năng chưa triển khai đủ, không phải cách che test fail.
- [ ] Consumer và provider đã thống nhất request method/path/query/headers/body.
- [ ] Stub được gắn nhãn provisional và version/provenance rõ.
- [ ] Consumer tests được phép chạy nhưng kết quả không bị diễn giải thành provider PASS.
- [ ] Biết generated provider test tương ứng chưa có.
- [ ] Có owner của implementation và deadline.
- [ ] Có kế hoạch provider state/fixture cho test sau khi gỡ cờ.
- [ ] CI development nêu rõ trạng thái in-progress.
- [ ] CI release chặn in-progress theo policy.
- [ ] Không phát hành consumer phụ thuộc behavior chưa được provider verify.
- [ ] Sau khi implement sẽ gỡ cờ, generate tests và chạy PASS.
- [ ] Có bằng chứng compatibility với consumer versions thực tế.

## 30. Bài tập thực hành và tình huống

### Tình huống A — In-progress trả 201 nhưng provider chỉ trả 404

Consumer test gọi stub và PASS. Provider chưa implement endpoint.

**Câu hỏi:** Có thể deploy consumer không?

**Phân tích:** Không nên dựa vào consumer test PASS. Cần provider implementation và generated provider test thực thi thành công cho interaction đó, cùng rollout/compatibility policy.

### Tình huống B — Một hợp đồng auth bị ignored

Contract GET dữ liệu khách hàng có case trả 403 khi tenant sai. Developer đánh dấu ignored để tránh CI fail.

**Phân tích:** Đây là rủi ro cao vì behavior liên quan quyền truy cập và dữ liệu nhạy cảm. Điều tra nguyên nhân thật, ưu tiên sửa implementation/test setup, không dùng ignored lâu dài. Phải có security tests và approval nếu ngoại lệ được cân nhắc.

### Tình huống C — Build báo 0 failed, 4 skipped

Test report có 4 skipped; tất cả đều đến từ contracts bị ignored.

**Phân tích:** Không được báo “4 contracts passed”. Report phải hiển thị số skipped và xác định chúng thuộc endpoints nào, có consumer nào đang dùng và release policy có chấp nhận không.

### Tình huống D — Tắt `failOnInProgress` để tạo stub

Nhóm phát triển frontend muốn nhận stub ngay, nên tạm đặt `failOnInProgress=false` ở nhánh feature.

**Phân tích:** Có thể hữu ích nếu policy cho phép provisional stub và CI/report nêu rõ thiếu provider verification. Nhưng không đưa cấu hình này âm thầm vào release job. Phải có người chịu trách nhiệm bật lại guard và gỡ in-progress sau khi implement.

### Tình huống E — Xóa ignored rồi test mới fail

Sau khi gỡ ignored, provider test fail vì response JSON trả `quantity` dưới dạng string thay vì number.

**Phân tích:** Đây là bằng chứng cho thấy ignored đã che breaking mismatch. Không gắn ignored trở lại để làm build xanh; sửa wire format hoặc review contract với consumer nếu cần tiến hóa.

### Tình huống F — Stub artifact còn từ build trước

CI trước đó sinh stubs, sau đó contract bị thay đổi nhưng task generation không chạy. Consumer vẫn tải stub cũ.

**Phân tích:** Phải kiểm tra output provenance, task dependencies và artifact version. Đừng coi sự tồn tại của stub file là bằng chứng contract hiện tại đã được xử lý.

### Tình huống G — Pact pending bị nhầm với SCC in-progress

Một người nói rằng “pending Pact cũng không chạy provider tests, nên dùng nó tương đương in-progress SCC”.

**Phân tích:** Sai. Pending behavior của Pact liên quan policy xử lý kết quả verification, không đồng nghĩa không chạy test. SCC in-progress không sinh provider test tương ứng và có thể sinh stub. Cần đánh giá cơ chế thực thay vì dựa vào tên gọi gần giống.

### Tình huống H — Toàn bộ contract bị ignored

Một module có 20 contract, trong đó cả 20 bị ignored. JUnit trả 0 failure và build xanh.

**Phân tích:** Không có bằng chứng provider verification cho các contract đó. Release gate nên phát hiện expected active test count bằng 0 và blocking theo policy. Không tính 0/0 thành 100% coverage.

### Tình huống I — Contract đã hết hạn ngoại lệ

Một contract in-progress có owner và deadline nhưng đã vượt hạn; consumer release mới sắp ra mắt.

**Phân tích:** Ưu tiên hoàn thành provider implementation, gỡ cờ và verify. Nếu không thể, hoãn tính năng consumer hoặc bảo vệ bằng feature flag. Không phát hành bằng cách xóa deadline hay làm mờ trạng thái trong báo cáo.

### Tình huống J — Provider code hoạt động nhưng test setup chưa xong

Endpoint đã trả đúng khi thử tay, song generated test fail vì DB fixture chưa được chuẩn bị. Nhóm muốn chuyển contract thành ignored.

**Phân tích:** Việc thử tay là tín hiệu, không thay thế verification có thể tái lập. Hãy sửa provider state, transaction commit và cleanup fixture; chỉ dùng ignored nếu có ngoại lệ được quản lý, tránh xem nó như kết quả PASS.

## 31. Một quy trình review ngắn cho pull request

Với PR thêm/sửa contract, reviewer nên hỏi:

1. Đây là API consumer thực sự dùng hay một proposal?
2. Có cờ `ignored` hoặc `inProgress` không? Vì sao?
3. Nếu in-progress, stub được dùng trong phạm vi nào và có bị quảng cáo là verified không?
4. Nếu ignored, provider test nào bị mất và ảnh hưởng consumer nào?
5. Có owner, ticket, deadline và release policy không?
6. HTTP request/response đang có breaking change nào?
7. Generated test có chạy qua provider thật không?
8. Có provider state và fixture cô lập không?
9. Test report có đủ executed/skipped/not-generated không?
10. Tập contract được verify có đúng với các consumer versions được hỗ trợ không?
11. Build result có gắn với đúng artifact sẽ deploy không?
12. Có cách phát hiện và chặn trường hợp ngoại lệ kéo dài không?

Các câu hỏi này nên nằm trong template review hoặc release checklist, không chỉ trong trí nhớ của người kiểm thử.

## 32. Tài liệu tham khảo

Các nguồn chính thức để đối chiếu đúng DSL và plugin release:

- [Spring Cloud Contract — Common Top-Level Elements](https://docs.spring.io/spring-cloud-contract/reference/project-features-contract/common-top-elements.html): `ignored()`, `inProgress()` và dạng YAML.
- [Spring Cloud Contract — How Can I Mark that a Contract Is in Progress](https://docs.spring.io/spring-cloud-contract/reference/howto/how-to-mark-contract-in-progress.html): không sinh provider test, vẫn sinh stub, `failOnInProgress`.
- [Spring Cloud Contract — Generating Stubs at Runtime](https://docs.spring.io/spring-cloud-contract/reference/project-features-stubrunner/stub-runner-generate-stubs-at-runtime.html): mục đích tạo stub cho consumer trước khi provider hoàn thiện.
- [Spring Cloud Contract Maven plugin — generateTests](https://docs.spring.io/spring-cloud-contract/docs/current/spring-cloud-contract-maven-plugin/generateTests-mojo.html): cấu hình `failOnInProgress` và `ignoredFiles`.

Các ví dụ DSL/build trong bài mang tính minh họa; trước khi áp dụng thật cần đối chiếu Spring Cloud Contract/Spring Boot/JDK/Gradle hoặc Maven version của dự án. Chưa có build hay Content QA học thuật nào được thực hiện chỉ bằng việc soạn bài này.

## Kết luận

**Hợp đồng `ignored` và `in-progress` không nhất thiết là sai, nhưng đều làm thay đổi ý nghĩa của kết quả contract testing.** Ignored giảm hoặc loại bỏ sự thực thi verification đối với contract, còn in-progress cho phép consumer phát triển với stub trong khi chưa có generated provider test. Vì vậy, build xanh hoặc stub dùng được không thể được đồng nhất với provider compatibility đã được chứng minh.

Muốn dùng hai cơ chế này an toàn, hãy tách rõ provisional stubs với verified evidence, đo đủ contract inventory và test execution, giữ `failOnInProgress` trong release policy, kiểm soát ignored bằng owner/deadline và luôn xác minh đúng implementation, consumer versions, artifact provenance trước khi deploy. **Ngoại lệ phải có lý do và ngày kết thúc; bằng chứng chỉ tồn tại khi kiểm thử thực sự được thực thi trên phiên bản cần phát hành.**

