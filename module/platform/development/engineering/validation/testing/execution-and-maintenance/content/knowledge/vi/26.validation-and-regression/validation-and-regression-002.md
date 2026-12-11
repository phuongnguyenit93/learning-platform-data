# Xác nhận bản sửa đúng phiên bản và đúng tình huống đã lỗi

Một defect được đánh dấu “fixed” khi code đã được sửa, nhưng điều đó chưa chứng minh bản sửa đã giải quyết lỗi trên artifact sẽ phát hành. Test có thể chạy trên commit mới nhất trong workspace trong khi môi trường staging vẫn đang dùng image cũ; regression test có thể pass vì dữ liệu đầu vào khác với tình huống gây lỗi; hoặc pipeline kiểm tra đúng branch nhưng deploy nhầm package được build từ commit trước. Vì vậy, xác nhận bản sửa cần chứng minh đồng thời ba điều: **đúng thay đổi**, **đúng artifact/phiên bản**, và **đúng tình huống đã lỗi**.

Quy trình đáng tin cậy bắt đầu bằng cách lưu bằng chứng của lỗi trên phiên bản cũ, tạo test tái hiện với điều kiện cụ thể, xác nhận test thất bại trước khi sửa, rồi chạy lại test trên artifact chứa bản sửa. Sau đó cần kiểm tra artifact thực sự được triển khai, kiểm thử các hành vi liền kề có nguy cơ bị ảnh hưởng và lưu kết quả có thể truy vết tới commit, build, image digest, cấu hình và môi trường.

## 1. Phân biệt xác nhận bản sửa và kiểm thử hồi quy

Hai hoạt động liên quan nhưng trả lời các câu hỏi khác nhau:

- **Fix verification (xác nhận bản sửa):** tình huống cụ thể đã báo lỗi có còn tái hiện trên phiên bản chứa bản sửa không?
- **Regression testing (kiểm thử hồi quy):** thay đổi có làm hỏng hành vi đã hoạt động trước đó ở cùng chức năng hoặc khu vực phụ thuộc không?

Ví dụ, một endpoint tính phí giao hàng trả sai mức phí khi địa chỉ thuộc vùng ngoại thành và đơn có voucher. Fix verification phải dùng đúng địa chỉ, loại đơn, voucher, cấu hình vùng và phiên bản dữ liệu đã tạo ra lỗi. Regression testing mở rộng sang địa chỉ nội thành, đơn không voucher, các ngưỡng miễn phí vận chuyển, đơn nhiều kiện và các endpoint khác dùng chung bộ tính phí.

| Hoạt động | Mục tiêu | Bằng chứng chính |
|---|---|---|
| Reproduce defect | Chứng minh lỗi tồn tại trên bản cũ với điều kiện xác định. | Test fail, request/data fixture, log và expected/actual. |
| Fix verification | Chứng minh bản sửa giải quyết đúng tình huống lỗi. | Cùng regression scenario pass trên artifact mới. |
| Regression testing | Phát hiện tác động phụ ở hành vi liên quan. | Kết quả test vùng ảnh hưởng và suite phù hợp. |
| Deployment verification | Chứng minh môi trường đang chạy đúng artifact đã kiểm thử. | Commit/build ID/image digest/runtime version. |
| Release validation | Đánh giá toàn bộ tiêu chí phát hành. | Gate, report, defect disposition và evidence. |

Không nên coi một lần chạy unit test pass là đủ cho cả năm mục tiêu. Phạm vi bằng chứng phải tương ứng với rủi ro và kiến trúc thay đổi.

## 2. Bắt đầu bằng defect record có thể tái hiện

Trước khi sửa, ghi lại defect dưới dạng một tình huống có thể chạy lại. Mô tả như “đôi khi tính sai phí” chưa đủ để tạo regression test.

Defect record nên có:

- **Điều kiện trước (preconditions):** trạng thái tài khoản, dữ liệu, quyền, feature flag, cấu hình và dependency.
- **Phiên bản lỗi:** source revision, build number, artifact/image digest và môi trường.
- **Các bước tái hiện:** hành động theo thứ tự, API/UI/command đã dùng.
- **Input:** payload, fixture, seed data, locale, timezone và giá trị biên.
- **Expected result:** hành vi đúng theo requirement/contract.
- **Actual result:** hành vi quan sát được, gồm response, state hoặc side effect.
- **Tần suất:** luôn xảy ra, chỉ xảy ra theo điều kiện, hoặc flaky với số lần thử.
- **Evidence:** test report, screenshot, log/trace ID, database observation và timestamp.
- **Ảnh hưởng:** chức năng, người dùng, dữ liệu hoặc hệ thống phụ thuộc bị tác động.

### 2.1. Expected và actual phải đo được

Tránh mô tả expected bằng từ chung chung như “hoạt động đúng”. Hãy chỉ ra giá trị hoặc invariant cần giữ.

Ví dụ:

```text
Preconditions:
  customer_region = SUBURB
  order_subtotal = 420000 VND
  voucher = SHIP50
  shipping_policy_version = 17

Action:
  POST /api/checkout/shipping-quote

Expected:
  shipping_fee = 25000 VND
  quote_status = AVAILABLE

Actual on build 2026.12.08-184:
  shipping_fee = 0 VND
  quote_status = AVAILABLE
```

Các giá trị trên chỉ minh họa. Khi ghi defect thật, dùng fixture đã được kiểm soát và nêu rõ nguồn của expected result, chẳng hạn business rule, acceptance criteria hoặc contract version.

### 2.2. Giữ lại phiên bản lỗi

Ghi source commit và artifact chính xác đã tái hiện lỗi. Nếu chỉ lưu branch name như `main`, không thể biết code nào thực sự chạy vì branch có thể di chuyển. Dùng commit SHA, build ID và artifact digest.

Nếu lỗi chỉ xuất hiện trong staging, ghi cả deployment revision, image digest, configuration revision, feature flags và schema/migration version. Môi trường có thể chạy image đúng nhưng config khác khiến kết quả không tái hiện được.

## 3. Tạo regression test từ tình huống lỗi

Regression test cần thể hiện được điều kiện gây lỗi và kiểm tra kết quả có ý nghĩa. Chọn tầng test dựa trên nơi lỗi phát sinh và mức phụ thuộc cần có.

| Nơi phát sinh lỗi | Tầng test thường phù hợp | Điều cần khóa chặt |
|---|---|---|
| Hàm tính toán/validation | Unit test | Input, boundary, expected output và dependency mock. |
| Nhiều class hoặc module phối hợp | Component/integration test | Wiring, persistence, transaction và fixture. |
| API contract hoặc middleware | API/integration test | Header, payload, status, schema và auth context. |
| Browser/UI flow | UI end-to-end test | Browser version, viewport, user state và backend fixture. |
| Message consumer/job async | Integration test với broker hoặc test harness tương đương | Message identity, delivery, retry và terminal state. |
| Deployment/configuration | Smoke/deployment test | Artifact digest, runtime config và health behavior. |

Không mặc định mọi defect cần end-to-end test. Nếu lỗi nằm trong một hàm thuần, unit test thường nhanh và ổn định hơn. Nếu lỗi phụ thuộc transaction, queue hoặc framework wiring, test phải bao phủ ranh giới thực sự gây lỗi.

### 3.1. Chuyển các bước tái hiện thành arrange-act-assert

Một regression test rõ ràng thường có ba phần:

1. **Arrange:** tạo trạng thái và dữ liệu tương ứng với defect.
2. **Act:** thực hiện đúng thao tác đã gây lỗi.
3. **Assert:** kiểm tra kết quả và invariant liên quan.

Ví dụ JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ShippingQuoteTest {
    @Test
    void appliesSuburbanShippingFeeWhenVoucherIsPresent() {
        CheckoutInput input = new CheckoutInput(
            Region.SUBURB,
            420_000,
            "SHIP50"
        );

        ShippingQuote quote = shippingService.quote(input);

        assertEquals(QuoteStatus.AVAILABLE, quote.status());
        assertEquals(25_000, quote.shippingFee());
    }
}
```

Đây là ví dụ minh họa; fixture/service phải được khởi tạo theo test setup của dự án. Assertion nên kiểm tra cả kết quả chính và invariant có liên quan, nhưng không thêm nhiều assertion không liên quan khiến test khó chẩn đoán.

### 3.2. Test phải fail trên phiên bản lỗi

Một test mới pass trên cả bản cũ và bản mới chưa chứng minh nó tái hiện defect. Có thể test đang dùng sai fixture, không đi qua code lỗi hoặc assertion quá yếu.

Quy trình xác nhận:

1. Chạy regression test trên artifact/source revision lỗi đã lưu.
2. Xác nhận test fail vì expected/actual mismatch đúng với defect.
3. Kiểm tra failure không phải do setup, môi trường hoặc test harness.
4. Chạy cùng test trên artifact chứa bản sửa.
5. Xác nhận test pass và evidence ghi rõ phiên bản đã chạy.

Đây là một dạng kiểm tra đỏ-xanh có kiểm soát. Nếu không thể chạy lại bản cũ vì môi trường đã thay đổi, ghi rõ giới hạn và tìm bằng chứng thay thế; không tuyên bố đã chứng minh test fail-before-fix.

### 3.3. Giữ test deterministic

Regression test cần kiểm soát các yếu tố có thể làm thay đổi kết quả:

- Clock/timezone và ngày giờ biên.
- Random seed và thứ tự dữ liệu.
- Locale, currency, encoding và collation.
- Test data, ID và trạng thái ban đầu.
- Network dependency và service response.
- Thread scheduling, race và eventual consistency.
- Feature flags và cấu hình runtime.

Với lỗi thời gian, inject `Clock` hoặc time provider thay vì gọi trực tiếp system clock trong test. Với dữ liệu, dùng fixture/seed rõ ràng thay vì phụ thuộc dữ liệu còn sót từ run trước.

## 4. Xác định đúng phiên bản cần kiểm thử

Một bản sửa có thể tồn tại ở nhiều commit, branch, build và artifact khác nhau. Báo cáo cần liên kết chúng thành provenance có thể kiểm chứng.

### 4.1. Các lớp định danh phiên bản

| Lớp | Ví dụ | Dùng để xác nhận |
|---|---|---|
| Source revision | Git commit SHA | Code nguồn nào được build. |
| Change reference | PR/commit/issue ID | Bản sửa nào giải quyết defect. |
| Build ID | CI run number/build UUID | Pipeline nào tạo artifact. |
| Package version | `2.18.0-rc.3` | Phiên bản package được publish. |
| Artifact digest | SHA-256/container image digest | Nội dung artifact chính xác. |
| Deployment revision | Release/deployment ID | Artifact nào đã được đưa vào môi trường. |
| Runtime configuration | Config/feature flag revision | Cấu hình nào tác động tới hành vi. |
| Data/schema version | Migration/schema/fixture revision | Cấu trúc và dữ liệu nào được dùng. |

Tag hoặc version string có thể bị ghi đè tùy quy trình. Digest là cách nhận diện nội dung artifact cụ thể hơn. Với container, lưu image digest thay vì chỉ lưu tag như `latest` hoặc `staging`.

### 4.2. Build một lần, promote cùng artifact

Nếu pipeline build riêng một artifact cho staging rồi build lại cho production, hai artifact có thể khác nhau dù cùng source commit vì dependency, timestamp, build argument hoặc môi trường build khác nhau.

Quy trình an toàn hơn là:

1. Build artifact từ source revision đã xác định.
2. Lưu digest và build provenance.
3. Kiểm thử artifact đó ở môi trường xác nhận.
4. Promote cùng digest qua các môi trường theo policy.
5. Xác minh deployment đang chạy đúng digest đã kiểm thử.

Nếu buộc phải rebuild, coi artifact mới là đối tượng mới và chạy lại các kiểm tra cần thiết. Không dùng kết quả test của artifact A để chứng minh artifact B đã được xác nhận.

### 4.3. Kiểm tra dependency và build provenance

Lưu dependency lockfile/SBOM hoặc danh sách dependency, compiler/runtime version, build flags và nguồn artifact. Khi fix phụ thuộc vào một thư viện hoặc plugin, cần xác nhận đúng dependency version đã đi vào package.

Build provenance nên liên kết source revision, builder identity, build parameters và artifact digest. Điều này giúp phát hiện trường hợp build nhầm branch, dùng cache cũ hoặc lấy dependency khác dự kiến.

## 5. Đảm bảo môi trường tái hiện đúng điều kiện lỗi

Ngay cả khi code và artifact đúng, môi trường khác biệt có thể làm test cho kết quả sai lệch.

Các yếu tố cần ghi và so sánh:

- Runtime/JDK/Node/Python hoặc application server version.
- OS, architecture, container base image và resource limits.
- Database engine/version, schema migration và isolation level.
- Browser/driver/device/viewport nếu có UI test.
- Service dependency version và endpoint.
- Feature flags, environment variables và configuration revision.
- Locale, timezone, currency và encoding.
- Seed data, fixture version và trạng thái cache.
- Network policy, proxy, TLS và credential scope.

Không cần mọi môi trường giống hệt nhau nếu mục tiêu là compatibility matrix. Nhưng cần biết khác biệt nào có chủ ý và test đang xác nhận cell nào của ma trận.

### 5.1. Không dùng dữ liệu staging còn sót làm fixture ngầm

Test nên tự tạo hoặc nạp fixture có ID xác định, có thể dọn dẹp và không phụ thuộc thứ tự chạy. Nếu defect chỉ xuất hiện khi dữ liệu có lịch sử cụ thể, tạo dataset snapshot đã được làm sạch hoặc seed script tái tạo được trạng thái đó.

### 5.2. Feature flag là một phần của phiên bản hành vi

Hai deployment cùng image digest nhưng feature flag khác nhau có thể chạy hai code path khác nhau. Lưu flag key/value hoặc revision (không lưu secret) trong test evidence. Xác nhận flag đã bật/tắt đúng với tình huống defect.

### 5.3. Migration và backward compatibility

Nếu fix có database migration, kiểm tra cả schema version trước/sau và thứ tự deploy. Với rolling deployment, code cũ và mới có thể cùng chạy trong một thời gian; migration cần tương thích với cả hai phiên bản theo chiến lược rollout.

## 6. Quy trình xác nhận bản sửa từ đầu tới cuối

```text
Defect được ghi nhận
       |
       v
Khóa phiên bản lỗi + điều kiện tái hiện
       |
       v
Tạo regression test và evidence
       |
       v
Test fail trên artifact lỗi?
       | Có
       v
Build artifact chứa fix
       |
       v
Test pass trên đúng artifact mới?
       | Có
       v
Kiểm tra artifact/deployment identity
       |
       v
Chạy regression theo blast radius
       |
       v
Đánh giá defect + quality gate
       |
       v
Lưu evidence và quyết định release
```

Nếu test không fail trên bản cũ, quay lại xác minh test có tái hiện đúng điều kiện không. Nếu test fail trên bản mới, giữ defect mở và phân tích nguyên nhân. Nếu deployment không khớp artifact đã test, chưa thể kết luận môi trường đã xác nhận bản sửa.

### 6.1. Trước khi sửa: baseline

- Xác định defect ID và acceptance criteria.
- Chọn source revision/artifact lỗi.
- Khôi phục dữ liệu và cấu hình liên quan.
- Chạy scenario nhiều lần nếu lỗi không ổn định.
- Lưu expected/actual, logs, traces và environment metadata.
- Tạo regression test với assertion cụ thể.

### 6.2. Sau khi sửa: fix verification

- Xác định commit chứa bản sửa và build từ commit đó.
- Kiểm tra regression test có nằm trong artifact/test suite đúng không.
- Chạy cùng scenario và cùng fixture đã dùng trước sửa.
- Xác nhận expected result và side effect đều đúng.
- Kiểm tra test thực sự chạy, không bị skipped/filtered/quarantined ngoài ý muốn.
- Lưu attempt, test report và artifact digest.

### 6.3. Sau fix verification: regression scope

Chọn test dựa trên blast radius:

- Cùng function/class/module vừa sửa.
- Caller/callee và API contract liên quan.
- Shared library, common utility hoặc data model.
- Database query/index/transaction/migration.
- Async event, consumer, retry và idempotency.
- UI flow hoặc client tương tác với API đã đổi.
- Permission, feature flag và backward compatibility.

Phạm vi có thể mở rộng theo mức rủi ro, độ lớn thay đổi và lịch sử lỗi. Không chạy toàn bộ suite nặng cho mọi thay đổi nhỏ nếu policy cho phép chọn lọc; nhưng phải lưu lý do và suite nào chưa chạy.

## 7. Chọn phạm vi regression theo blast radius

Blast radius là phạm vi thành phần/hành vi có thể bị ảnh hưởng bởi thay đổi. Có thể xác định từ dependency graph, code ownership, API contract, schema, call graph và lịch sử incident.

| Thay đổi | Regression tối thiểu nên xem xét |
|---|---|
| Sửa validation trong một service | Unit boundary tests, API validation tests và caller contract. |
| Sửa query/index | Repository tests, transaction/concurrency tests và performance query checks. |
| Sửa message schema | Producer/consumer compatibility, old message replay và DLQ behavior. |
| Sửa shared library | Consumer module tests và compatibility với version được hỗ trợ. |
| Sửa auth middleware | Anonymous/authenticated/role/tenant scenarios và security regression. |
| Sửa UI component | Component tests, keyboard/accessibility và flow dùng component đó. |
| Sửa deployment config | Smoke tests, health/readiness, rollout/rollback và config validation. |

### 7.1. Test selection có thể dựa trên dependency graph

Nếu công cụ biết file/module thay đổi ảnh hưởng test nào, có thể chạy targeted regression trước. Nhưng selection cần bảo thủ: shared code, reflection, dynamic loading hoặc dependency injection có thể làm graph không đầy đủ. Với thay đổi rủi ro cao, bổ sung suite rộng hơn.

### 7.2. Phân tầng theo thời gian và rủi ro

- Pull request: unit/component tests và regression test trực tiếp.
- Pre-merge/pre-release: integration, contract và regression vùng ảnh hưởng.
- Nightly: full regression, cross-browser/device, long-running và stability tests.
- Release candidate: deployment verification, smoke, migration và critical end-to-end flows.

Đây là mô hình tham khảo; dự án cần đặt gate theo thời gian phản hồi và mức rủi ro thực tế.

## 8. Xác nhận đúng artifact đang chạy

Test report chỉ chứng minh artifact đã được test nếu report ghi đúng artifact identity. Deployment verification phải đối chiếu identity này với runtime.

Ví dụ metadata:

```yaml
source_revision: 8f1a2d7c4e...
change_reference: PR-1842
build_id: ci-2026-12011
package_version: 2.18.0-rc.3
artifact:
  type: container-image
  reference: registry.example.test/checkout@sha256:abc123...
environment:
  name: staging
  deployment_id: deploy-781
  config_revision: cfg-92
  feature_flag_revision: flags-31
database:
  schema_version: 117
test:
  suite_revision: regression-v42
  regression_test_id: checkout.shipping.suburban-voucher
```

Các giá trị chỉ minh họa. Digest trong report thực tế phải đầy đủ và được lấy từ registry/deployment metadata, không dùng placeholder.

### 8.1. Đọc identity từ runtime

Có thể expose build info ở health/info endpoint hoặc deployment metadata có kiểm soát. Test sau deploy cần đọc build ID/image digest từ chính instance đang nhận traffic. Nếu load balancer phân phối qua nhiều replica, kiểm tra tất cả replica hoặc kiểm tra theo rollout strategy.

### 8.2. Tránh cache làm test nhầm phiên bản

CDN, browser cache, service worker, package cache và container tag mutable có thể khiến client dùng code cũ. Khi xác nhận fix:

- Dùng artifact digest bất biến.
- Kiểm tra response/build header hoặc deployment metadata.
- Làm mới cache theo quy trình có kiểm soát khi cache là một phần của tình huống.
- Xác nhận browser/service worker đang chạy asset revision mong muốn.
- Không thêm cache-busting tùy tiện nếu nó làm thay đổi hành vi cần kiểm tra.

## 9. Kiểm thử các tình huống biên và side effect

Một bản sửa có thể giải quyết input đã báo lỗi nhưng phá vỡ tình huống sát biên. Regression suite nên kiểm tra boundary và invariant liên quan.

Với ví dụ phí giao hàng, các trường hợp có thể gồm:

| Trường hợp | Mục đích |
|---|---|
| Địa chỉ nội thành, không voucher | Bảo đảm logic mặc định không đổi. |
| Địa chỉ ngoại thành, không voucher | Kiểm tra nhánh vùng giao hàng. |
| Địa chỉ ngoại thành, voucher hợp lệ | Tái hiện chính xác defect. |
| Voucher hết hạn hoặc không hợp lệ | Không áp dụng ưu đãi sai. |
| Đơn ngay dưới/ngay trên ngưỡng miễn phí | Kiểm tra boundary condition. |
| Đơn có nhiều kiện hoặc nhiều loại hàng | Kiểm tra tổng hợp phí. |
| Retry cùng request/idempotency key | Không tạo quote/charge trùng. |
| Locale/currency khác | Không làm sai rounding hoặc đơn vị tiền. |

### 9.1. Kiểm tra cả kết quả và side effect

Response đúng chưa chắc state đúng. Với thao tác ghi dữ liệu, kiểm tra record, event, audit entry hoặc transaction outcome theo contract. Với API bất đồng bộ, xác nhận terminal state và message processing thay vì chỉ kiểm tra `202 Accepted`.

Không truy vấn trực tiếp database để assert mọi chi tiết nội bộ nếu contract công khai là đủ. Nhưng với defect về persistence/transaction, cần kiểm tra persistence ở đúng ranh giới để tránh false positive.

### 9.2. Kiểm tra idempotency và retry

Nếu test gửi lại request sau timeout, xác nhận cùng idempotency key không tạo side effect trùng. Bản sửa timeout/retry có thể vô tình làm thay đổi số lần xử lý hoặc thứ tự event.

### 9.3. Kiểm tra backward compatibility

Nếu API/schema được dùng bởi client cũ, chạy contract test với payload/version cũ. Một fix có thể đúng với client mới nhưng phá vỡ client chưa được nâng cấp.

## 10. Phân biệt test failure với môi trường không hợp lệ

Khi regression test fail, cần xác định test đã chạy đúng đối tượng và điều kiện hay chưa.

| Kết quả | Diễn giải | Hành động |
|---|---|---|
| Assertion fail trên đúng artifact/môi trường | Bản sửa chưa giải quyết hoặc phát sinh regression. | Giữ defect mở, phân tích evidence. |
| Test không được chọn/chạy | Chưa có bằng chứng xác nhận. | Sửa selection/manifest rồi chạy lại. |
| Worker/infra lỗi trước assertion | Không thể kết luận chức năng. | Khôi phục infra và chạy lại; giữ infra failure riêng. |
| Artifact digest không khớp | Đã test nhầm phiên bản. | Deploy/promote đúng artifact và xác nhận lại. |
| Fixture/schema/config sai | Tình huống test không tương đương. | Khôi phục điều kiện rồi chạy lại. |
| Test flaky, kết quả khác nhau | Bằng chứng chưa đủ ổn định. | Thu attempt history, xác định nondeterminism. |
| Test pass trên artifact đúng, regression scope pass | Có bằng chứng xác nhận theo phạm vi đã chạy. | Đánh giá gate và lưu evidence. |

Không chuyển `INFRA_ERROR`, `NOT_RUN` hoặc `INCONCLUSIVE` thành `PASSED`. Kết quả không xác định cần được ghi đúng để tránh kết luận release sai.

## 11. Xử lý test flaky trong quá trình xác nhận fix

Nếu lỗi ban đầu không ổn định, một lần pass sau sửa chưa đủ. Cần xác định tần suất, điều kiện và sự khác biệt giữa các attempt.

### 11.1. Chạy lặp có kiểm soát

Chạy cùng artifact, cùng fixture và cùng cấu hình nhiều lần. Ghi seed, worker, attempt, environment và trace ID. Không thay đổi nhiều biến cùng lúc vì sẽ khó biết yếu tố nào làm kết quả thay đổi.

### 11.2. Không dùng retry để che failure

Report phải giữ first-attempt result và final result. Nếu test fail rồi pass, ghi `PASSED_AFTER_RETRY` hoặc trạng thái tương đương và đánh dấu flaky signal. Quality gate có thể có policy retry, nhưng không được xóa failure ban đầu.

### 11.3. Phân loại nguồn biến thiên

- Race condition và shared mutable state.
- Dữ liệu dùng chung hoặc cleanup không đầy đủ.
- Timeout quá chặt hoặc dependency chậm.
- Randomness/clock/timezone không được kiểm soát.
- Test order dependency.
- Service readiness hoặc eventual consistency.
- Worker/infra failure.

Chỉ đóng defect khi evidence đủ chứng minh nguyên nhân đã được xử lý và test ổn định theo tiêu chí đã đặt.

## 12. Tích hợp vào CI/CD

CI nên tạo một chuỗi provenance từ source tới report:

```text
Commit / Pull Request
        |
        v
Build artifact + digest
        |
        v
Publish immutable artifact
        |
        v
Run regression tests on that artifact
        |
        v
Deploy same digest to validation environment
        |
        v
Verify runtime digest + config revision
        |
        v
Run smoke / deployment regression
        |
        v
Aggregate evidence + evaluate gates
```

### 12.1. Pipeline cần lưu metadata nào?

- Commit SHA và PR/change reference.
- Build ID, builder và build parameters cần thiết.
- Package version và artifact/image digest.
- Dependency/SBOM revision nếu có.
- Test suite revision và test selection/manifest.
- Environment/deployment ID, config/flag revision.
- Schema/migration version và fixture revision.
- Test results theo invocation/attempt.
- Evidence URI/checksum và timestamp.

### 12.2. Chặn report không khớp artifact

Trước khi tổng hợp kết quả thành gate pass, aggregator hoặc pipeline cần kiểm tra test report gắn với artifact digest dự kiến. Nếu report thiếu digest hoặc digest khác, đánh dấu `INCOMPLETE`/`ARTIFACT_MISMATCH` theo schema; không dùng kết quả đó để chứng minh bản sửa.

### 12.3. Rerun phải ghi rõ source revision

Rerun cùng commit để điều tra flaky test có thể liên kết cùng change nhưng vẫn có run/attempt ID riêng. Rerun sau khi code thay đổi là một run mới trên source revision mới. Không gộp kết quả hai revision thành một test pass duy nhất.

## 13. Ví dụ Git và Maven cho việc xác nhận đúng commit

Lấy source revision:

```bash
git rev-parse HEAD
git show --stat --oneline HEAD
```

Chạy regression test có chọn lọc bằng Maven Surefire (ví dụ):

```bash
./mvnw -Dtest=ShippingQuoteTest test
```

Chạy suite verify theo cấu hình dự án:

```bash
./mvnw -B verify
```

Các lệnh chỉ là ví dụ. Tên test, module, profile và lifecycle phải khớp build thực tế. Đảm bảo command chạy trong checkout đúng commit và không dùng artifact cũ từ cache ngoài dự kiến.

### 13.1. So sánh commit chứa fix với base

Trong review, kiểm tra diff và commit ancestry để biết bản sửa có nằm trong candidate build không. Không dựa vào PR title hoặc branch name. Build pipeline nên ghi commit SHA thực tế vào artifact metadata.

### 13.2. Kiểm tra image digest

Nếu dùng container registry, lấy digest sau khi publish và xác minh deployment đang tham chiếu digest đó. Tag có thể trỏ sang image khác sau lần push tiếp theo; digest mới là identity của nội dung image.

## 14. Lưu bằng chứng xác nhận

Evidence cần cho người review trả lời được: test nào chạy, trên code/artifact nào, trong môi trường nào, với input nào, kết quả ra sao và có những giới hạn gì.

Một validation record có thể gồm:

```yaml
defect_id: QA-1842
fix_commit: 8f1a2d7c4e...
source_revision: 8f1a2d7c4e...
build_id: ci-2026-12011
artifact_digest: sha256:<full-digest>
environment: staging
deployment_id: deploy-781
config_revision: cfg-92
schema_version: 117
regression_test:
  test_case_id: checkout.shipping.suburban-voucher
  result_on_old_version: FAILED_AS_EXPECTED
  result_on_fixed_version: PASSED
  attempts: 1
regression_scope:
  suite_revision: regression-v42
  planned: 42
  passed: 42
  failed: 0
  not_run: 0
evidence:
  test_report: artifacts/run-1842/junit.xml
  logs: artifacts/run-1842/log-query.json
  trace: artifacts/run-1842/trace-ref.json
decision: VERIFIED
```

Đây là cấu trúc minh họa; `FAILED_AS_EXPECTED` là nhãn mô tả kết quả baseline, không nhất thiết là enum chuẩn của test framework. Digest phải được thay bằng giá trị đầy đủ từ artifact registry.

### 14.1. Evidence cần bất biến

Lưu report và artifact theo run/build ID; ghi checksum để phát hiện nội dung bị thay thế. Không dùng một đường dẫn cố định như `latest/test-report.xml` làm bằng chứng duy nhất vì run sau có thể ghi đè.

### 14.2. Gắn log/trace với test attempt

Với lỗi phân tán, lưu request ID, correlation ID, trace ID, job/message ID và attempt ID trong report. Các ID phải thuộc đúng attempt đã tạo evidence. Không dùng trace ID của lần chạy trước cho rerun sau.

### 14.3. Ghi rõ giới hạn xác nhận

Nếu chỉ chạy unit test mà chưa chạy integration hoặc deployment verification, ghi rõ scope. Nếu test không tái hiện được trên phiên bản cũ, ghi `baseline_not_reproduced`. Nếu staging khác production, nêu khác biệt có liên quan. Một báo cáo trung thực cần phân biệt điều đã chứng minh với điều chưa kiểm tra.

## 15. Đóng defect dựa trên tiêu chí có thể kiểm chứng

Trước khi chuyển defect sang verified/closed, kiểm tra:

- Regression test tái hiện đúng tình huống và fail trên bản lỗi, nếu baseline còn tái tạo được.
- Test pass trên artifact chứa fix với digest đã ghi.
- Runtime/deployment được xác nhận chạy đúng artifact.
- Expected result và các invariant liên quan đều đạt.
- Regression scope theo blast radius đã pass hoặc có ngoại lệ được phê duyệt.
- Không có test bị skipped/quarantined ngoài ý muốn trong phạm vi bắt buộc.
- Không còn failure/infrastructure gap chưa được phân loại.
- Evidence, source revision, environment và policy được lưu.
- Defect owner/reviewer xác nhận kết quả theo workflow của nhóm.

Nếu một tiêu chí chưa đạt, trạng thái phù hợp có thể là `FIXED_PENDING_VERIFICATION`, `VERIFICATION_BLOCKED` hoặc trạng thái nội bộ tương đương; không đóng defect chỉ vì commit đã merge.

## 16. Chẩn đoán khi xác nhận bản sửa thất bại

| Triệu chứng | Nguyên nhân có thể có | Cách kiểm tra |
|---|---|---|
| Test pass trên local nhưng fail trên CI | Runtime/config/data hoặc concurrency khác nhau. | So sánh environment manifest, seed, runtime và resource limits. |
| Test pass nhưng lỗi vẫn xuất hiện ở staging | Staging chạy artifact cũ hoặc config/flag khác. | Đối chiếu image digest, deployment ID và config revision. |
| Regression test pass cả bản cũ và bản mới | Test không tái hiện defect hoặc assertion yếu. | Chạy baseline và kiểm tra fixture/expected condition. |
| Test fail trên bản mới nhưng không phải defect gốc | Regression phụ hoặc môi trường sai. | So sánh stack trace, trace ID, data và blast radius. |
| Test không xuất hiện trong report | Filter/tag/quarantine hoặc manifest sai. | Đối chiếu expected test list với executed invocation. |
| Kết quả thay đổi giữa các lần chạy | Flaky test hoặc shared state. | So sánh attempt, seed, worker, timing và resource contention. |
| Report không khớp package deploy | Build lại, mutable tag hoặc cache cũ. | Kiểm tra build provenance và artifact digest. |
| Migration làm test cũ fail | Schema không tương thích hoặc thứ tự deploy sai. | Kiểm tra migration version và rolling deployment sequence. |
| API trả đúng nhưng dữ liệu sai | Side effect/transaction không được assert. | Kiểm tra state qua contract hoặc persistence boundary phù hợp. |

Không giải quyết các vấn đề trên bằng cách tăng timeout hoặc rerun liên tục nếu chưa xác định nguyên nhân. Giữ nguyên failure evidence và phân loại test failure, infra failure, artifact mismatch hoặc environment mismatch.

## 17. Anti-pattern cần tránh

| Anti-pattern | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Chỉ test trên branch mới nhất | Không chứng minh artifact deploy là bản chứa fix. | Gắn report với commit/build/digest. |
| Dùng tag mutable như `latest` | Không biết chính xác image nào đã chạy. | Lưu và promote image digest. |
| Viết regression test không chạy trên bản lỗi | Test không chứng minh được nó tái hiện defect. | Xác nhận fail-before-fix khi có thể. |
| Chỉ assert status code | Có thể bỏ sót state/side effect sai. | Assert contract và invariant liên quan. |
| Dùng dữ liệu môi trường không kiểm soát | Kết quả không tái lập. | Fixture/seed/version rõ ràng. |
| Retry tới khi pass | Che flaky behavior hoặc regression. | Giới hạn retry, giữ attempt history. |
| Gộp infra error thành pass | Release gate xanh giả. | Giữ `INFRA_ERROR`/`INCONCLUSIVE`. |
| Chạy regression không có scope | Tốn tài nguyên hoặc bỏ sót dependency. | Chọn theo blast radius và risk. |
| Đóng defect khi mới merge code | Chưa xác nhận runtime/artifact và tình huống lỗi. | Đóng sau khi evidence đạt tiêu chí. |
| Ghi đè report cũ bằng rerun | Mất bằng chứng của lần fail đầu. | Lưu mỗi run/attempt riêng và liên kết chúng. |

## 18. Checklist xác nhận bản sửa và hồi quy

### Defect và baseline

- [ ] Có defect ID, owner và acceptance criteria.
- [ ] Ghi source revision/build/artifact lỗi.
- [ ] Ghi preconditions, input, expected và actual.
- [ ] Lưu log/trace/test evidence và environment metadata.
- [ ] Có regression scenario tái hiện đúng điều kiện lỗi.
- [ ] Đã kiểm tra test fail trên baseline nếu có thể tái tạo.

### Bản sửa và artifact

- [ ] Fix commit được xác định bằng SHA.
- [ ] Build ID/package version/artifact digest được lưu.
- [ ] Test chạy trên artifact chứa fix, không chỉ workspace.
- [ ] Dependency/runtime/build provenance phù hợp.
- [ ] Deployment đang chạy đúng digest đã kiểm thử.
- [ ] Config, feature flag, schema và fixture version được ghi.

### Regression và kết quả

- [ ] Regression test pass trên đúng tình huống lỗi.
- [ ] Boundary/negative/side-effect cases được xem xét.
- [ ] Blast radius và regression scope được xác định.
- [ ] Kết quả fail/skip/not-run/infra được phân biệt.
- [ ] Retry và flaky signal được báo cáo minh bạch.
- [ ] Regression suite bắt buộc đạt hoặc có ngoại lệ được duyệt.

### Evidence và quyết định

- [ ] Report có run/test/attempt ID và artifact identity.
- [ ] Evidence có URI/checksum và không bị ghi đè.
- [ ] Có log/trace reference cho lỗi phân tán.
- [ ] Giới hạn test scope và phần chưa xác nhận được nêu rõ.
- [ ] Defect chỉ được đóng khi tiêu chí verification đạt.

## 19. Duy trì validation và regression trong CI/CD

Đưa regression test vào đúng suite và chạy tự động khi thay đổi ảnh hưởng tới vùng code liên quan. Lưu test selection manifest để biết test nào được dự kiến chạy và test nào thực sự chạy. Giữ report gắn với commit, build ID và artifact digest; khi deploy, xác minh runtime đang chạy đúng digest đó.

Theo dõi các chỉ số như defect reopen rate, regression failure rate, first-attempt pass rate, flaky rate, số test không chạy, thời gian từ fix tới verified và tỷ lệ deployment mismatch. Các chỉ số cần có denominator và scope để tránh diễn giải sai.

Khi test hoặc ứng dụng thay đổi, review lại regression scenario để bảo đảm vẫn kiểm tra đúng contract. Khi dependency, runtime, database schema hoặc feature flag thay đổi, cập nhật validation manifest và baseline có kiểm soát. Nếu một test không còn phù hợp, sửa hoặc loại bỏ theo quy trình có audit; không âm thầm xóa test từng phát hiện defect.

Một bản sửa chỉ được xác nhận khi có thể nối từ defect tới regression scenario, từ scenario tới đúng artifact, và từ artifact tới deployment đã kiểm tra. Khi test fail trên bản cũ và pass trên bản mới với cùng điều kiện, regression scope phù hợp cũng đạt, nhóm có bằng chứng rõ ràng để đánh giá bản sửa và quyết định phát hành.
