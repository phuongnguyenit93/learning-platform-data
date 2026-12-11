# Tag, category và metadata phục vụ lựa chọn test

Một hệ thống kiểm thử có thể chứa hàng trăm hoặc hàng nghìn test case. Mỗi lần chạy thường chỉ cần một tập con phù hợp với thay đổi, rủi ro, thời gian và môi trường hiện có. Nếu nhóm phải tìm test bằng cách đọc tên file hoặc nhớ thủ công từng test, việc lựa chọn sẽ chậm, dễ bỏ sót và khó tái lập. Tag, category và metadata giúp mô tả test theo một quy ước thống nhất để có thể tìm kiếm, lọc, lập bộ chạy và giải thích vì sao một test được chọn.

Trong vận hành kiểm thử, cách tổ chức này hỗ trợ chạy smoke test sau triển khai, chọn hồi quy theo thành phần bị ảnh hưởng, ưu tiên test rủi ro cao trước khi phát hành và tách các test cần môi trường đặc biệt. Metadata còn giúp theo dõi thời lượng, độ ổn định, quyền sở hữu và liên kết yêu cầu. Giá trị của hệ thống không nằm ở số lượng tag, mà ở việc mỗi thuộc tính có ý nghĩa rõ ràng và được duy trì đủ chính xác để dùng trong quyết định thực thi.

## 1. Phân biệt tag, category và metadata

Ba khái niệm thường được dùng cùng nhau nhưng phục vụ những mục đích khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ | Cách sử dụng |
|---|---|---|---|
| Tag | Nhãn ngắn gắn với test để nhận diện một đặc điểm hoặc mục đích. | `smoke`, `payments`, `api`, `critical` | Lọc nhanh các test có cùng đặc điểm; một test có thể có nhiều tag. |
| Category | Nhóm phân loại có cấu trúc và tập giá trị được quản lý. | Test level: `unit`, `integration`, `system`; test type: `functional`, `security` | Tổ chức danh mục ổn định, tạo báo cáo và quy định các lựa chọn hợp lệ. |
| Metadata | Tập thuộc tính mô tả test, có thể là chuỗi, số, boolean, danh sách hoặc liên kết. | `owner: payments-team`, `duration_seconds: 18`, `environment: qa` | Hỗ trợ lọc nhiều điều kiện, lập lịch, phân công, phân tích và truy vết. |

Ví dụ, `smoke` có thể là tag biểu thị test thuộc bộ kiểm tra nhanh sau triển khai. `integration` là một giá trị trong category `test_level`. `duration_seconds: 18` là metadata dạng số dùng để ước lượng thời gian chạy. Nếu đưa mọi thứ thành tag, hệ thống sẽ khó phân biệt một nhãn phân loại với một giá trị cần so sánh hoặc tính toán.

Category thường có từ điển giá trị được kiểm soát. Tag có thể linh hoạt hơn nhưng vẫn cần quy ước đặt tên và người quản lý. Metadata nên có schema xác định kiểu dữ liệu, ý nghĩa, giá trị bắt buộc và nguồn cập nhật.

## 2. Nguyên tắc thiết kế taxonomy

Taxonomy là hệ thống phân loại dùng chung cho test suite. Một taxonomy tốt cho phép thành viên mới hiểu nhãn, công cụ có thể lọc chính xác và nhóm có thể thay đổi cấu trúc mà không phải sửa hàng loạt truy vấn khó kiểm soát.

### 2.1. Bắt đầu từ câu hỏi lựa chọn test

Trước khi tạo tag hoặc category, xác định nhóm cần trả lời câu hỏi nào khi lập test run:

- Test nào phải chạy nhanh sau mỗi lần triển khai?
- Test nào xác minh một thành phần hoặc luồng nghiệp vụ cụ thể?
- Test nào cần chạy khi một API, schema hoặc thư viện thay đổi?
- Test nào có rủi ro cao hoặc bắt buộc trước khi phát hành?
- Test nào cần thiết bị, dữ liệu, quyền hoặc môi trường đặc biệt?
- Test nào đang bị cách ly do flaky test hoặc phụ thuộc chưa ổn định?
- Test nào có thể chạy song song và test nào cần chạy tuần tự?

Mỗi thuộc tính mới nên hỗ trợ ít nhất một quyết định hoặc báo cáo cụ thể. Nếu không thể chỉ ra ai sẽ dùng thuộc tính đó và dùng để làm gì, chưa nên thêm nó vào taxonomy.

### 2.2. Tách các chiều phân loại

Không nên gộp nhiều ý nghĩa vào một tag. Hãy xác định các chiều độc lập, chẳng hạn:

| Chiều | Các giá trị ví dụ | Câu hỏi được trả lời |
|---|---|---|
| Test level | `unit`, `component`, `integration`, `system`, `e2e` | Test xác minh ở cấp độ nào? |
| Test type | `functional`, `regression`, `performance`, `security`, `accessibility` | Đặc tính chất lượng nào được kiểm tra? |
| Scope/component | `payments`, `identity`, `catalog`, `checkout` | Thành phần hoặc miền nghiệp vụ nào bị tác động? |
| Execution intent | `smoke`, `sanity`, `release-gate`, `nightly` | Test phục vụ mục đích hoặc thời điểm chạy nào? |
| Risk/priority | `critical`, `high`, `medium`, `low` | Mức độ quan trọng khi lựa chọn và xử lý kết quả? |
| Environment/capability | `qa`, `staging`, `browser`, `mobile-device`, `external-sandbox` | Test cần điều kiện thực thi nào? |
| Stability/lifecycle | `stable`, `quarantined`, `deprecated`, `manual-review` | Test đang ở trạng thái vận hành nào? |

Một test có thể đồng thời là kiểm thử tích hợp, thuộc miền thanh toán, có rủi ro cao và nằm trong smoke suite. Những đặc điểm này nên được biểu diễn ở các trường riêng để có thể kết hợp độc lập.

### 2.3. Dùng từ điển giá trị có kiểm soát

Với category và metadata dạng enum, duy trì danh sách giá trị được chấp nhận. Ví dụ, chọn một cách viết thống nhất như `integration`; không để cùng một ý nghĩa xuất hiện dưới nhiều dạng `integration`, `integrate`, `int-test` và `IT`.

Quy ước nên xác định:

- Chữ thường, dấu phân cách và cách viết số ít/số nhiều.
- Tên miền nghiệp vụ và tên thành phần chính thức.
- Ý nghĩa của từng giá trị, ví dụ `smoke` khác `sanity` ở tiêu chí nào.
- Giá trị nào được dùng đồng thời và giá trị nào loại trừ nhau.
- Người sở hữu từ điển, quy trình đề xuất, phê duyệt và loại bỏ giá trị.
- Cách thay thế nhãn cũ và thời gian chuyển đổi.

Tránh tạo tag theo tên cá nhân, sprint, ngày chạy hoặc tên nhánh tạm thời. Các thông tin thay đổi thường xuyên nên được lưu trong metadata của lần thực thi hoặc hệ thống quản lý test run, không gắn cố định vào test case.

### 2.4. Đặt tên rõ nghĩa và nhất quán

Nếu dùng namespace, hãy áp dụng cùng một quy tắc, chẳng hạn `component:payments`, `level:integration`, `type:regression`. Một hệ thống khác có thể dùng field riêng thay vì namespace; điều quan trọng là người dùng không nhầm `payments` là test type hay execution intent.

Tên tag nên ngắn, mô tả một ý nghĩa và không chứa thông tin đã có ở trường khác. Không dùng các tag mơ hồ như `important`, `misc`, `new`, `old`, `test1` hoặc `fix-later` nếu không có định nghĩa và vòng đời rõ ràng.

## 3. Xây dựng category và cấu trúc nhóm test

Category giúp tổ chức test thành những nhóm ổn định. Có thể dùng một category chính và nhiều chiều phân loại phụ, nhưng không nên tạo cây phân cấp quá sâu khiến việc lựa chọn phụ thuộc vào vị trí lưu file.

### 3.1. Category theo cấp độ kiểm thử

Một bộ giá trị thường gặp:

- `unit`: xác minh đơn vị logic nhỏ với phụ thuộc được cô lập.
- `component`: xác minh một thành phần trong ranh giới đã xác định.
- `integration`: xác minh tương tác giữa hai hoặc nhiều thành phần/dịch vụ.
- `system`: xác minh hành vi của hệ thống hoàn chỉnh trong môi trường mục tiêu.
- `e2e`: xác minh luồng từ đầu đến cuối qua các thành phần mà người dùng hoặc hệ thống tích hợp trải nghiệm.

Tên gọi và ranh giới cần theo quy ước của dự án. Không nên kết luận test là `unit` chỉ vì test chạy nhanh hoặc dùng framework unit test; cần xem test có cô lập phụ thuộc và đang xác minh ranh giới nào.

### 3.2. Category theo loại kiểm thử

Loại kiểm thử mô tả mục tiêu xác minh, ví dụ functional, regression, performance, security, compatibility, accessibility hoặc reliability. Một test có thể thuộc nhiều mục tiêu nếu thiết kế thực sự xác minh nhiều đặc tính, nhưng nên tách test khi các mục tiêu cần điều kiện, ngưỡng hoặc cách báo cáo khác nhau.

`Regression` thường mô tả mục đích chạy để phát hiện tác động ngoài dự kiến sau thay đổi. Nó không nhất thiết là một cấp độ riêng: test unit, integration hoặc e2e đều có thể được chọn vào hồi quy.

### 3.3. Nhóm theo miền nghiệp vụ và thành phần

Miền nghiệp vụ trả lời test liên quan tới chức năng nào, chẳng hạn `payments`, `identity`, `inventory` hoặc `checkout`. Component trả lời test tác động tới service, module, API hay package nào. Hai chiều này có thể trùng trong dự án nhỏ, nhưng nên tách khi một miền nghiệp vụ đi qua nhiều service hoặc một service phục vụ nhiều miền.

Danh sách component cần đồng bộ với kiến trúc và danh mục service đang được quản lý. Khi đổi tên hoặc tách service, cần cập nhật taxonomy và liên kết tới test bị ảnh hưởng, không tạo tag mới mà bỏ quên nhãn cũ.

### 3.4. Suite là tập lựa chọn có chủ đích

Suite là tập test được chọn theo một mục tiêu và quy tắc rõ ràng. Ví dụ:

- Smoke suite: tập nhỏ xác minh các luồng thiết yếu sau build hoặc triển khai.
- Sanity suite: tập kiểm tra tập trung vào một thay đổi hoặc khu vực vừa được sửa.
- Regression suite: tập test được chọn để phát hiện tác động của thay đổi trong phạm vi xác định.
- Release suite: tập đáp ứng tiêu chí phát hành, thường gồm các luồng trọng yếu và kiểm tra phi chức năng được yêu cầu.
- Nightly suite: tập dài hơn chạy theo lịch để mở rộng độ bao phủ.

Không nên đồng nhất suite với một thư mục cố định. Suite có thể được định nghĩa bằng truy vấn tag/category/metadata để luôn phản ánh trạng thái hiện tại của test suite. Nếu cần một snapshot cố định cho release, hãy lưu truy vấn và danh sách test ID được chọn tại thời điểm tạo snapshot.

## 4. Thiết kế metadata cho test case

Metadata là hợp đồng dữ liệu giữa người viết test, hệ thống quản lý test và pipeline. Mỗi trường nên có tên, kiểu, ý nghĩa, nguồn sở hữu, quy tắc hợp lệ và cách dùng.

### 4.1. Nhóm trường nhận diện và truy vết

| Trường | Kiểu gợi ý | Mục đích |
|---|---|---|
| `test_id` | string | Định danh ổn định của test case. |
| `title` | string | Mô tả ngắn hành vi được xác minh. |
| `requirement_ids` | list[string] | Liên kết tới yêu cầu hoặc tiêu chí chấp nhận. |
| `component` | enum/string | Thành phần hoặc service liên quan. |
| `owner` | string | Nhóm chịu trách nhiệm bảo trì test. |
| `source_path` | string | Đường dẫn file hoặc định danh trong test management tool. |

Test ID không nên phụ thuộc vào số dòng hoặc thứ tự trong file. Khi đổi tên test hoặc di chuyển file, cần giữ định danh ổn định nếu hệ thống hỗ trợ để lịch sử kết quả và defect không bị đứt liên kết.

### 4.2. Nhóm trường phân loại và ưu tiên

| Trường | Kiểu gợi ý | Ví dụ |
|---|---|---|
| `test_level` | enum | `unit`, `integration`, `e2e` |
| `test_type` | list[enum] | `functional`, `regression` |
| `tags` | list[string] | `smoke`, `payments`, `critical` |
| `risk` | enum | `critical`, `high`, `medium`, `low` |
| `priority` | integer hoặc enum | `1` hoặc `P1` |
| `execution_intent` | list[enum] | `smoke`, `release-gate`, `nightly` |

Risk và priority có quan hệ nhưng không đồng nghĩa. Risk mô tả mức rủi ro liên quan tới chức năng hoặc lỗi có thể xảy ra; priority biểu thị thứ tự xử lý hoặc thực thi theo quyết định của nhóm. Cần định nghĩa thang đo để người gắn metadata không tự đánh giá theo cảm tính.

### 4.3. Nhóm trường thực thi

| Trường | Kiểu gợi ý | Mục đích |
|---|---|---|
| `estimated_duration_seconds` | number | Ước lượng thời gian để lập lịch suite. |
| `execution_mode` | enum | `automated`, `manual`, `hybrid`. |
| `required_environment` | list[enum/string] | Môi trường hoặc nền tảng cần có. |
| `required_capabilities` | list[string] | Browser, thiết bị, quyền hoặc dịch vụ đặc biệt. |
| `external_dependencies` | list[string] | Dịch vụ ngoài hoặc sandbox mà test cần. |
| `parallel_safe` | boolean | Test có thể chạy song song mà không tranh chấp tài nguyên/dữ liệu không. |
| `data_profile` | string | Bộ dữ liệu hoặc cách chuẩn bị dữ liệu cần dùng. |

Thời lượng nên được cập nhật từ dữ liệu thực thi gần đây, đồng thời có thể lưu cả ước lượng và thời lượng quan sát. Không nên dùng thời lượng cũ như một cam kết cố định nếu test phụ thuộc tải, môi trường hoặc dịch vụ ngoài.

### 4.4. Nhóm trường chất lượng và vòng đời

| Trường | Kiểu gợi ý | Mục đích |
|---|---|---|
| `stability` | enum | `stable`, `watch`, `quarantined`. |
| `last_reviewed_at` | date | Ngày metadata hoặc test được rà soát gần nhất. |
| `lifecycle` | enum | `active`, `deprecated`, `retired`. |
| `quarantine_reason` | string | Lý do và liên kết issue khi test bị cách ly. |
| `review_due_at` | date | Hạn rà soát tiếp theo nếu dự án áp dụng. |

Không gắn `flaky` vĩnh viễn chỉ vì một lần chạy thất bại không ổn định. Trạng thái flaky cần dựa trên lịch sử nhiều lần chạy và bằng chứng. Khi cách ly test, phải ghi lý do, owner, issue theo dõi và điều kiện để đưa test trở lại suite chính.

### 4.5. Chọn trường bắt buộc và trường tùy chọn

Không bắt buộc mọi test phải có mọi metadata. Hãy xác định trường tối thiểu theo mục đích:

- Test được pipeline tự động chọn cần có định danh, trạng thái lifecycle, category/selector cần thiết và điều kiện môi trường.
- Test thuộc release gate cần có requirement link, risk/priority, owner và tiêu chí kết quả.
- Test cần thiết bị hoặc dịch vụ ngoài phải khai báo capability/dependency.
- Test thủ công cần có hướng dẫn thực thi, dữ liệu và bằng chứng cần thu thập.

Metadata không có giá trị, sai kiểu hoặc lỗi thời có thể gây chọn nhầm test. Hãy dùng schema validation để từ chối giá trị không hợp lệ và có báo cáo về trường bắt buộc còn thiếu.

## 5. Quy tắc lựa chọn test bằng tag và metadata

Truy vấn lựa chọn cần mô tả rõ phép kết hợp. Một truy vấn thường có điều kiện bao gồm và loại trừ, kết hợp AND/OR và có thể thêm giới hạn theo môi trường, thời gian hoặc năng lực.

### 5.1. Bao gồm và loại trừ

Ví dụ, bộ smoke chỉ lấy test gắn `smoke` và không lấy test đã cách ly:

```text
include: tag = smoke
exclude: stability = quarantined
```

Điều kiện loại trừ nên được áp dụng rõ ràng và có báo cáo số test bị loại. Nếu pipeline bỏ qua test bị cách ly mà không hiển thị số lượng và lý do, nhóm có thể tưởng rằng suite đã bao phủ đầy đủ.

### 5.2. Kết hợp AND và OR

Giả sử cần chọn test tích hợp thuộc thanh toán hoặc checkout:

```text
test_level = integration
AND (component = payments OR component = checkout)
AND lifecycle = active
```

AND thu hẹp kết quả khi tất cả điều kiện phải đúng. OR mở rộng kết quả khi chỉ cần một nhánh đúng. Cần dùng ngoặc để thể hiện ưu tiên và tránh hiểu khác nhau giữa công cụ quản lý test với pipeline.

### 5.3. Truy vấn theo mục tiêu chạy

| Mục tiêu | Điều kiện lựa chọn minh họa | Cách dùng |
|---|---|---|
| Pull request | `execution_intent = smoke`, `stability = stable` | Phản hồi nhanh cho thay đổi mới. |
| Sau triển khai | `execution_intent = smoke`, môi trường phù hợp | Xác nhận các luồng thiết yếu hoạt động. |
| Hồi quy theo component | `component IN changed_components` và `lifecycle = active` | Chọn test gần khu vực bị tác động. |
| Nightly | `lifecycle = active`, gồm nhiều level/type | Mở rộng độ bao phủ theo lịch. |
| Release gate | `risk IN (critical, high)` cùng yêu cầu bắt buộc | Tập trung vào rủi ro có ảnh hưởng lớn. |
| Kiểm thử trên thiết bị | `required_capabilities` chứa thiết bị phù hợp | Đưa test tới runner có năng lực tương ứng. |

Đây là quy tắc minh họa. Dự án cần điều chỉnh theo chiến lược kiểm thử, năng lực runner và tiêu chí vào/ra đã được phê duyệt.

### 5.4. Tránh lựa chọn dựa trên một tag duy nhất

Chọn mọi test có tag `regression` có thể tạo ra một suite quá lớn hoặc không phù hợp với thời gian chạy. Nên kết hợp phạm vi thay đổi, risk, component, level, stability và điều kiện môi trường. Với thay đổi có dependency rộng, có thể mở rộng tập test dựa trên đồ thị phụ thuộc hoặc danh sách service bị ảnh hưởng.

Không nên loại toàn bộ test chậm khỏi release gate chỉ vì thời lượng. Một số kiểm thử hiệu năng hoặc bảo mật có thể là điều kiện bắt buộc trước phát hành. Quyết định loại/bổ sung phải dựa trên mục tiêu và tiêu chí rủi ro, không chỉ dựa trên tốc độ.

## 6. Áp dụng trong framework kiểm thử và CI/CD

Tên annotation và cú pháp lọc khác nhau theo framework. Cần chọn một cách biểu diễn phù hợp với công cụ đang dùng và ánh xạ về taxonomy chung của tổ chức.

### 6.1. Ví dụ với pytest

Khai báo marker trong `pytest.ini` để tránh marker tùy ý và giúp công cụ kiểm tra tên hợp lệ:

```ini
[pytest]
markers =
    smoke: essential checks after deployment
    payments: tests related to payment flows
    checkout: tests related to checkout flows
    integration: tests across component boundaries
    critical: tests for high-impact behavior
    stable: tests with stable execution history
    quarantine: temporarily excluded pending investigation
```

Gắn marker vào test:

```python
import pytest

@pytest.mark.smoke
@pytest.mark.payments
@pytest.mark.integration
@pytest.mark.critical
def test_successful_payment_creates_one_order():
    ...
```

Chọn test bằng biểu thức marker:

```bash
# Smoke ổn định, loại test đang cách ly
pytest -m "smoke and not quarantine"

# Test tích hợp của thanh toán hoặc checkout
pytest -m "integration and (payments or checkout)"
```

Nếu cần metadata có kiểu dữ liệu như thời lượng, owner hoặc required capability, nên quản lý trong fixture, marker có tham số hoặc test management system theo một schema đã thống nhất. Không nhồi các giá trị tự do vào marker nếu pipeline cần so sánh hoặc tính toán chúng.

### 6.2. Ví dụ với JUnit 5

JUnit 5 dùng `@Tag` để phân loại test. Suite có thể chọn tag qua JUnit Platform Suite Engine:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class PaymentTest {
    @Test
    @Tag("smoke")
    @Tag("payments")
    @Tag("integration")
    void successfulPaymentCreatesOneOrder() {
        // Test implementation
    }
}
```

Một suite chọn nhóm smoke:

```java
import org.junit.platform.suite.api.IncludeTags;
import org.junit.platform.suite.api.SelectPackages;
import org.junit.platform.suite.api.Suite;

@Suite
@SelectPackages("com.example.tests")
@IncludeTags("smoke")
class SmokeSuite {
}
```

Khi dùng Maven Surefire, Gradle hoặc JUnit Platform Launcher, cấu hình include/exclude tag theo plugin/launcher version của dự án. Cần xác nhận truy vấn suite thực tế trong CI tương đương với quy tắc taxonomy đã công bố.

### 6.3. Ví dụ với Cucumber

Cucumber cho phép gắn tag lên feature, rule hoặc scenario và chọn bằng tag expression:

```gherkin
@payments @integration
Feature: Payment callback

  @smoke @critical
  Scenario: Successful callback creates one order
    Given a pending payment exists
    When the provider sends a successful callback
    Then exactly one paid order is recorded
```

Ví dụ biểu thức lựa chọn:

```text
@smoke and not @quarantine
@integration and (@payments or @checkout)
```

Tag gắn ở cấp feature có thể được kế thừa bởi các scenario tùy framework và cách tổ chức. Hãy kiểm tra quy tắc kế thừa của công cụ để tránh vô tình gắn một tag phạm vi rộng cho test không phù hợp.

### 6.4. Chuẩn hóa giữa nhiều framework

Một tổ chức có thể dùng pytest cho API, JUnit cho service và Cucumber cho UI. Không cần ép mọi framework dùng cùng cú pháp, nhưng nên ánh xạ chúng về cùng khái niệm:

| Taxonomy chung | pytest | JUnit 5 | Cucumber |
|---|---|---|---|
| Execution intent `smoke` | marker `smoke` | `@Tag("smoke")` | `@smoke` |
| Component `payments` | marker `payments` | `@Tag("payments")` | `@payments` |
| Test level `integration` | marker `integration` | `@Tag("integration")` | `@integration` |
| Stability `quarantined` | marker `quarantine` | tag theo quy ước dự án | `@quarantine` |

Tên trong từng framework có thể khác, nhưng tài liệu mapping phải chỉ rõ ý nghĩa, cách chọn và quy tắc đồng bộ. Nếu mapping không rõ, dashboard tổng hợp có thể đếm sai hoặc so sánh những nhóm test khác bản chất.

## 7. Ví dụ xây dựng bộ test cho thay đổi thanh toán

Giả sử một pull request thay đổi cách xử lý callback từ cổng thanh toán. Test suite có các test về thanh toán, checkout và đơn hàng. Nhóm muốn chạy nhanh trên pull request, mở rộng hồi quy vào ban đêm và chạy một tập bắt buộc trước release.

Một số test và metadata mẫu:

| Test ID | Level | Component | Intent | Risk | Stability | Thời lượng |
|---|---|---|---|---|---|---:|
| `PAY-021` Callback thành công tạo đơn | integration | payments | smoke, regression | critical | stable | 12 giây |
| `PAY-022` Callback lặp không tạo đơn trùng | integration | payments | regression, release-gate | critical | stable | 18 giây |
| `PAY-023` Callback thất bại không thanh toán đơn | integration | payments | regression | high | stable | 15 giây |
| `ORD-044` Checkout hiển thị trạng thái thanh toán | e2e | checkout | smoke, regression | high | stable | 45 giây |
| `PAY-031` Xử lý callback khi sandbox timeout | system | payments | regression | high | quarantined | 60 giây |

Quy tắc vận hành có thể là:

1. Pull request chạy `smoke AND stable`, giới hạn theo component bị thay đổi và loại test cần môi trường khả dụng.
2. Nightly chạy toàn bộ test `active`, gồm regression và các test hệ thống; test bị cách ly vẫn có thể chạy trong job điều tra riêng để theo dõi.
3. Release gate chạy toàn bộ test bắt buộc có risk `critical` hoặc được đánh dấu `release-gate`, sau khi đáp ứng điều kiện môi trường.
4. Khi thay đổi callback, hệ thống phân tích dependency chọn thêm test checkout và đơn hàng có liên quan, kể cả khi chúng không mang tag `payments`.

Test `PAY-031` bị cách ly không nên biến mất khỏi báo cáo. Job điều tra cần tiếp tục thu thập lịch sử, owner và issue theo dõi. Khi nguyên nhân flaky được sửa, nhóm xác minh lại, bỏ trạng thái quarantine và đưa test về các suite phù hợp.

## 8. Quản trị chất lượng metadata và taxonomy

Taxonomy sẽ xuống cấp nếu ai cũng có thể tạo nhãn mới mà không kiểm tra ý nghĩa hoặc nếu metadata không được cập nhật sau khi test thay đổi.

### 8.1. Quy trình thêm hoặc thay đổi tag/category

Một quy trình gọn có thể gồm:

1. Người đề xuất nêu nhu cầu lựa chọn hoặc báo cáo mà giá trị mới giải quyết.
2. Kiểm tra từ điển hiện tại để tìm giá trị tương đương hoặc tên khác đang được dùng.
3. Định nghĩa ý nghĩa, kiểu, phạm vi, ví dụ và quy tắc kết hợp.
4. Chỉ định owner và nơi áp dụng trong framework/pipeline.
5. Cập nhật mapping, truy vấn suite, tài liệu và validator liên quan.
6. Chuyển đổi nhãn cũ, theo dõi kết quả và loại bỏ alias sau thời gian đã thống nhất.

Với thay đổi ảnh hưởng đến release gate hoặc CI, cần review bởi người phụ trách kiểm thử và pipeline trước khi áp dụng rộng.

### 8.2. Kiểm tra metadata tự động

Có thể kiểm tra trong CI hoặc bước lint test suite:

- Tag/category có nằm trong từ điển được phép hay không.
- Test có đủ trường bắt buộc theo level/type hay không.
- Giá trị có đúng kiểu và miền hợp lệ hay không.
- Test active có owner và requirement link cần thiết hay không.
- Test quarantined có lý do, issue và ngày rà soát hay không.
- Test deprecated/retired có còn được chọn vào suite phát hành không.
- Suite có truy vấn rỗng bất thường hoặc tăng/giảm số lượng test đột ngột không.

Validator nên đưa ra thông báo có thể hành động, gồm test ID, trường lỗi và giá trị được chấp nhận. Không nên chỉ báo “invalid metadata” khiến tác giả phải tự dò tìm.

### 8.3. Theo dõi độ phủ và sức khỏe taxonomy

Các chỉ số có ích gồm:

- Tỷ lệ test active có owner, requirement link và metadata bắt buộc.
- Số tag không được dùng, tag trùng nghĩa hoặc tag chỉ xuất hiện ở một test mà không có lý do.
- Số test không thuộc suite nào hoặc bị đưa vào quá nhiều suite xung đột.
- Số test quarantined, thời gian cách ly và issue quá hạn.
- Tỷ lệ suite có thay đổi số lượng test bất thường giữa các lần chạy.
- Thời lượng thực tế của suite và tỷ lệ test vượt ngưỡng thời gian dự kiến.

Không tối ưu chỉ số bằng cách gắn tag hàng loạt hoặc xóa test khỏi suite. Chỉ số là tín hiệu để rà soát chất lượng và độ phù hợp của lựa chọn.

### 8.4. Tránh các lỗi thiết kế phổ biến

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Quá nhiều tag đồng nghĩa | Truy vấn không nhất quán, khó tổng hợp. | Hợp nhất về từ điển chuẩn và chuyển đổi alias. |
| Tag chứa nhiều ý nghĩa | Không thể kết hợp các chiều độc lập. | Tách thành component, level, type, intent hoặc risk. |
| Dùng tag cho dữ liệu thay đổi theo lần chạy | Metadata test bị cũ và sai lịch sử. | Lưu vào execution record hoặc test run. |
| Không có owner | Tag và metadata không được duy trì. | Gán owner theo miền hoặc suite. |
| Quarantine vô thời hạn | Test quan trọng bị bỏ khỏi gate mà không ai xử lý. | Bắt buộc issue, lý do và lịch rà soát. |
| Suite chỉ dựa trên tên thư mục | Di chuyển file làm thay đổi lựa chọn ngoài ý muốn. | Dùng ID và truy vấn có kiểm soát. |
| Không lưu danh sách test đã chọn | Không thể tái lập vì taxonomy thay đổi. | Lưu selector, phiên bản taxonomy và snapshot test ID theo run. |

## 9. Mẫu metadata và định nghĩa suite

Ví dụ YAML sau minh họa một cách lưu metadata và selector. Đây là cấu trúc tham khảo; cần điều chỉnh theo schema của hệ thống quản lý test trong dự án.

```yaml
test:
  id: "PAY-021"
  title: "Callback thành công tạo đúng một đơn hàng"
  requirement_ids:
    - "REQ-PAY-014"
  owner: "payments-team"
  component: "payments"
  test_level: "integration"
  test_type:
    - "functional"
    - "regression"
  tags:
    - "smoke"
    - "critical"
  risk: "critical"
  priority: "P1"
  execution_intent:
    - "smoke"
    - "release-gate"
  execution:
    mode: "automated"
    estimated_duration_seconds: 12
    required_environment:
      - "qa"
    required_capabilities:
      - "payment-sandbox"
    external_dependencies:
      - "payment-provider-sandbox"
    parallel_safe: false
  quality:
    lifecycle: "active"
    stability: "stable"
    last_reviewed_at: "2026-11-20"
```

Ví dụ định nghĩa suite theo selector:

```yaml
suites:
  pull_request_smoke:
    include:
      execution_intent: ["smoke"]
      lifecycle: ["active"]
      stability: ["stable"]
    exclude:
      stability: ["quarantined"]
    environment: "qa"

  release_gate:
    include_any:
      risk: ["critical"]
      execution_intent: ["release-gate"]
    include_all:
      lifecycle: ["active"]
    environment: "staging"
```

Trong ví dụ này, `include_any` có nghĩa test thỏa ít nhất một điều kiện trong nhóm; `include_all` yêu cầu thỏa tất cả điều kiện. Hệ thống thực tế phải định nghĩa chính xác logic, thứ tự ưu tiên và cách xử lý giá trị thiếu. Không nên dựa vào cách diễn giải ngầm của một YAML parser hoặc pipeline script.

## 10. Checklist trước khi đưa taxonomy vào CI/CD

Trước khi dùng tag, category và metadata để tự động chọn test, hãy xác nhận:

- [ ] Mỗi chiều phân loại có mục đích và định nghĩa rõ ràng.
- [ ] Tag/category có quy tắc đặt tên và từ điển giá trị được quản lý.
- [ ] Metadata có schema, kiểu dữ liệu, trường bắt buộc và owner.
- [ ] Test ID ổn định và có liên kết requirement/component cần thiết.
- [ ] Quy tắc AND/OR, include/exclude và giá trị thiếu được định nghĩa rõ.
- [ ] Smoke, regression, nightly và release suite có mục tiêu, phạm vi và tiêu chí riêng.
- [ ] Test cần môi trường, thiết bị hoặc dependency đặc biệt đã khai báo capability.
- [ ] Test quarantined có lý do, issue, owner và lịch rà soát.
- [ ] CI có validator để phát hiện tag sai, metadata thiếu và selector bất thường.
- [ ] Pipeline lưu selector, phiên bản taxonomy và danh sách test ID thực tế được chọn.
- [ ] Thay đổi taxonomy có quy trình review, chuyển đổi và thông báo tới owner.
- [ ] Báo cáo hiển thị cả test được chọn, bị loại và lý do loại.

## 11. Duy trì khả năng tái lập khi taxonomy thay đổi

Tag và metadata có thể thay đổi theo thời gian. Một test hôm nay có tag `smoke` nhưng tuần sau được chuyển khỏi smoke suite do thời lượng hoặc rủi ro thay đổi. Vì vậy, để giải thích một lần chạy cũ, chỉ lưu tag hiện tại là chưa đủ.

Mỗi test run nên lưu:

- Phiên bản hoặc revision của taxonomy/schema.
- Selector đầy đủ đã dùng, bao gồm điều kiện include và exclude.
- Danh sách test ID thực tế được chọn và lý do loại các test liên quan.
- Revision test code, build và cấu hình môi trường.
- Thời điểm, kết quả, bằng chứng và defect gắn với từng test.

Khi thay đổi tag hoặc metadata, đánh giá tác động tới các suite đang tham chiếu. Chạy thử selector trên tập test hiện tại, so sánh số lượng và danh sách test trước/sau, sau đó review các khác biệt quan trọng. Với release gate, nên lưu snapshot danh sách test đã duyệt để thay đổi taxonomy sau đó không âm thầm làm thay đổi phạm vi của lần chạy.

Một hệ thống tag, category và metadata được quản lý tốt giúp nhóm lựa chọn đúng test cho từng thay đổi, kiểm soát thời gian chạy và giữ bằng chứng có thể truy vết. Nó cũng tạo nền tảng cho việc bảo trì test suite trong CI/CD: test mới được phân loại ngay khi thêm, test lỗi thời được rà soát có chủ đích và mỗi lần thực thi đều giải thích được vì sao một test được đưa vào hoặc loại khỏi bộ chạy.
