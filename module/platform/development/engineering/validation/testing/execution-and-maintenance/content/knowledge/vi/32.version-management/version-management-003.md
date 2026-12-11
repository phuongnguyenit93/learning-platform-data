# Định danh test ổn định khi đổi tên hoặc di chuyển mã

Khi một test được đổi tên, chuyển sang package khác hoặc tách khỏi một class lớn, framework thường tạo ra một định danh kỹ thuật mới. Ví dụ, `tests/checkout/test_payment.py::test_declined_card` có thể trở thành `tests/payments/test_authorization.py::test_card_is_declined`. Với người đọc, đây vẫn có thể là cùng một kịch bản nghiệp vụ; với hệ thống báo cáo, hai tên đường dẫn có thể bị xem là hai test khác nhau. Lịch sử pass/fail, flaky rate, quarantine, owner và liên kết defect vì thế bị đứt đoạn.

Để giữ lịch sử xuyên qua refactor, cần một **định danh logic ổn định** cho test case, tách biệt với tên test, file path, class/method và ID do framework sinh ra. Khi chỉ đổi tên hoặc di chuyển code mà ý định và contract của test không đổi, giữ nguyên định danh logic. Khi một test được tách thành các hành vi độc lập hoặc nhiều test được gộp thành một contract mới, cần tạo định danh mới và ghi quan hệ thay thế để lịch sử vẫn truy vết được.

## 1. Phân biệt định danh logic với định danh kỹ thuật

Một test thường có nhiều loại tên và ID. Chúng phục vụ các mục tiêu khác nhau và không nên bị gộp vào một field.

| Trường | Ví dụ | Vai trò |
|---|---|---|
| `test_case_id` | `checkout.payment.declined-card` | Định danh ổn định của test case logic. |
| `test_name` | `declines a card with insufficient funds` | Tên dễ đọc trong source và report. |
| `code_location` | `tests/payments/test_authorization.py:42` | Vị trí hiện tại để mở source. |
| `framework_test_id` | `pytest nodeid` hoặc JUnit unique ID | Định danh kỹ thuật do runner/framework tạo. |
| `suite_id` | `checkout-api-regression` | Định danh suite hoặc nhóm test. |
| `data_case_id` | `declined-card-insufficient-funds` | Định danh một trường hợp dữ liệu trong test parameterized. |
| `run_id` | `ci-run-1842` | Một lần chạy suite/pipeline. |
| `invocation_id` | `run-1842:checkout.payment.declined-card` | Một lần gọi test case trong run. |
| `attempt_id` | `attempt-02` | Một lần thực thi hoặc retry của invocation. |

`test_case_id` đại diện cho ý định kiểm thử và contract mà test bảo vệ. `framework_test_id` giúp runner tìm và thực thi test trong một phiên bản code cụ thể. `code_location` chỉ là địa chỉ hiện tại. Khi code di chuyển, location và framework ID có thể thay đổi trong khi test case ID vẫn giữ nguyên.

### 1.1. Framework ID thường gắn với cấu trúc source

Một số ví dụ:

- pytest node ID thường chứa file path, class và tên function.
- JUnit Platform unique ID có thể chứa engine, class, method và selector.
- Test runner UI có thể hiển thị tên suite/class/method hoặc title chain.
- Một số hệ thống CI dùng file path và test name làm khóa lịch sử mặc định.

Các ID này hữu ích để chạy hoặc định vị test trong code hiện tại. Chúng không phải lúc nào cũng giữ nguyên qua rename, package move, đổi framework hoặc chia file. Hãy lưu chúng như metadata kỹ thuật, không dùng chúng làm định danh logic lâu dài nếu cần giữ lịch sử xuyên refactor.

### 1.2. Tên test không phải ID

Tên test cần tối ưu cho khả năng đọc và có thể được cải thiện khi refactor. Nếu hệ thống dùng tên làm khóa, một thay đổi ngôn từ nhỏ có thể tạo test mới trong dashboard. Ngược lại, hai test khác nhau có thể vô tình có cùng tên ở các file khác nhau.

Giữ tên mô tả behavior, còn `test_case_id` chịu trách nhiệm nhận diện ổn định. Không cần giữ tên cũ khó hiểu chỉ để bảo toàn lịch sử.

## 2. Xác định ranh giới của một test case logic

Trước khi cấp ID, cần hiểu test case đại diện cho điều gì. Định danh không nên được gán chỉ vì có một method hoặc một file.

Một test case logic thường có:

- Một mục tiêu hoặc hành vi cần xác nhận.
- Một contract/requirement hoặc rủi ro được bảo vệ.
- Một nhóm precondition, action và expected result có ý nghĩa thống nhất.
- Một owner hoặc domain chịu trách nhiệm khi test cần thay đổi.

Ví dụ `checkout.payment.declined-card` đại diện cho contract: khi issuer từ chối giao dịch vì không đủ số dư, hệ thống trả về kết quả decline theo quy định và không tạo capture. Test có thể được chuyển từ `PaymentTest` sang `CardAuthorizationTest`, đổi tên method hoặc đổi assertion library mà vẫn giữ cùng contract.

### 2.1. Giữ ID khi behavior không đổi

Thông thường giữ nguyên `test_case_id` khi:

- Đổi tên file, class, package hoặc method.
- Chuyển test sang module/thư mục khác.
- Chuyển từ một framework/runner sang framework khác nhưng giữ cùng scenario và contract.
- Tách helper/fixture hoặc thay assertion library mà ý định test không đổi.
- Cải thiện test name hoặc sắp xếp lại suite.

### 2.2. Tạo ID mới khi ý nghĩa kiểm thử thay đổi

Tạo ID mới khi:

- Một test nhiều hành vi được tách thành các test case độc lập có mục tiêu khác nhau.
- Nhiều test cũ được hợp nhất thành một contract hoặc scenario mới.
- Expected behavior/contract thay đổi đáng kể và test mới đại diện cho một mục tiêu khác.
- Test cũ bị thay thế bởi một cách xác nhận khác không còn tương đương về ý nghĩa.
- Một test mới kiểm tra một rủi ro hoặc precondition độc lập.

Không tạo ID mới chỉ vì code được viết lại. Cũng không giữ ID cũ cho một test mới không còn cùng ý nghĩa chỉ để làm dashboard trông liền mạch.

## 3. Thiết kế quy tắc ID ổn định

Một định danh tốt cần duy nhất, bất biến, không phụ thuộc vị trí source và có thể được sử dụng xuyên nhiều công cụ.

Các nguyên tắc nên áp dụng:

1. **Duy nhất:** mỗi test case logic đang hoạt động có một ID canonical.
2. **Bất biến:** không đổi ID khi rename/move/refactor không đổi contract.
3. **Không tái sử dụng:** ID đã retired không được cấp cho test khác.
4. **Không phụ thuộc path:** không tạo ID từ file path, class name, method name hoặc line number.
5. **Có namespace:** dùng prefix/domain để giảm xung đột giữa module/team.
6. **Có thể kiểm tra:** CI có thể phát hiện ID thiếu hoặc trùng.
7. **Độc lập framework:** cùng ID có thể được phát ra từ JUnit, pytest hoặc runner khác.

### 3.1. Dùng ID có ngữ nghĩa hoặc opaque ID

Hai cách phổ biến:

| Cách | Ví dụ | Ưu điểm | Lưu ý |
|---|---|---|---|
| Semantic ID | `checkout.payment.declined-card` | Dễ đọc, hiểu domain. | Không đổi theo tên file; tên ID cần được quản lý như khóa. |
| Opaque ID | `TC-004821` hoặc UUID | Rất ổn định, dễ tham chiếu từ test management. | Cần registry để hiểu ý nghĩa và owner. |

Chọn một convention thống nhất trong module. Với semantic ID, các segment nên mô tả domain/behavior ở mức ổn định, không chứa tên class hoặc folder hiện tại. Với opaque ID, registry phải có description, owner và liên kết requirement để người bảo trì không phải tra cứu mù.

### 3.2. Tránh tạo ID từ hash của path hoặc tên

Các cách sau không ổn định:

```text
sha256("tests/checkout/test_payment.py::test_declined_card")
sha256("PaymentTest.testDeclinedCard")
```

Chỉ cần đổi path hoặc method name, hash sẽ đổi. Hash có thể dùng để phát hiện duplicate nội dung hoặc fingerprint, nhưng không nên là khóa logic nếu input của hash chứa thông tin cấu trúc source có thể thay đổi.

### 3.3. Không đưa thông tin dễ thay đổi vào ID

Tránh nhúng version release, branch, build number, owner cá nhân hoặc line number vào `test_case_id`. Các giá trị này nên là metadata riêng. Nếu version contract cần phân biệt, lưu `contract_version` hoặc `requirement_ref` cùng ID.

## 4. Quản lý ID trong source code

Có thể khai báo ID ngay cạnh test hoặc quản lý trong registry riêng. Cách chọn phụ thuộc framework và khả năng thu thập metadata của reporter.

### 4.1. Java/JUnit: annotation riêng cho test case ID

Ví dụ định nghĩa annotation:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface TestCaseId {
    String value();
}
```

Gắn ID vào test:

```java
class CardAuthorizationTest {
    @Test
    @TestCaseId("checkout.payment.declined-card")
    void declinesCardWhenIssuerReportsInsufficientFunds() {
        AuthorizationResult result = paymentService.authorize(
            cardWithInsufficientFunds(), validOrder()
        );

        assertEquals(AuthorizationStatus.DECLINED, result.status());
        assertEquals("INSUFFICIENT_FUNDS", result.reasonCode());
    }
}
```

Annotation trên chỉ lưu metadata trong source. JUnit không tự động biến annotation tùy chỉnh thành khóa lịch sử hoặc thêm field vào mọi report. Cần extension/listener hoặc reporter integration đọc annotation và ghi `test_case_id` vào result record. Nếu test được chuyển class/package, annotation vẫn giữ nguyên.

Với parameterized test, có thể gắn một `test_case_id` cho contract chung và một `data_case_id` cho từng input nếu mỗi parameter cần được theo dõi riêng.

### 4.2. Python/pytest: marker có giá trị ID

Đăng ký marker trong `pytest.ini`:

```ini
[pytest]
markers =
    test_case_id(value): stable logical test case identifier
```

Gắn marker:

```python
import pytest

@pytest.mark.test_case_id("checkout.payment.declined-card")
def test_declines_card_when_funds_are_insufficient(payment_service):
    result = payment_service.authorize(
        card=card_with_insufficient_funds(),
        order=valid_order(),
    )

    assert result.status == "DECLINED"
    assert result.reason_code == "INSUFFICIENT_FUNDS"
```

Marker là metadata để plugin/hook lấy ra. pytest node ID vẫn có thể thay đổi khi file hoặc function đổi tên. Reporter cần đọc marker, kiểm tra ID và đưa nó vào report field riêng.

### 4.3. Registry ngoài source

Một registry có thể ánh xạ canonical ID tới test location hiện tại:

```yaml
test_cases:
  - test_case_id: checkout.payment.declined-card
    description: Từ chối thanh toán khi issuer báo không đủ số dư
    owner: team-checkout
    contract_ref: payment-authorization-v3
    status: ACTIVE
    locations:
      - framework: junit
        selector: com.example.payments.CardAuthorizationTest#declinesCardWhenIssuerReportsInsufficientFunds
```

Registry này là ví dụ cấu trúc, không phải file cần tạo bắt buộc cho mọi dự án. Nếu dùng registry ngoài source, cập nhật location cùng PR khi move/rename và validate không có selector mồ côi. Nếu ID nằm ngay trong annotation/marker, registry có thể chỉ lưu owner, contract và lifecycle metadata.

## 5. Phân biệt test case ID với run, invocation và attempt

Một ID ổn định nhận diện logic test qua nhiều lần chạy. Nó không nhận diện một lần thực thi cụ thể.

```text
test_case_id: checkout.payment.declined-card
       |
       +-- run_id: ci-1842
       |      +-- invocation_id: inv-1842-01
       |             +-- attempt_id: attempt-1 (FAILED)
       |             +-- attempt_id: attempt-2 (PASSED)
       |
       +-- run_id: ci-1849
              +-- invocation_id: inv-1849-03
                     +-- attempt_id: attempt-1 (PASSED)
```

`test_case_id` giữ nguyên; run, invocation và attempt thay đổi. Cách tách này giúp report phân biệt lịch sử của test với lịch sử từng lần chạy.

### 5.1. Parameterized test và data case

Nếu một test case chạy nhiều input, có hai mức identity:

- `test_case_id`: contract hoặc hành vi chung.
- `data_case_id`: trường hợp dữ liệu cụ thể.

Ví dụ `checkout.payment.declined-card` có các data case `insufficient-funds`, `expired-card` và `issuer-unavailable`. Nếu các trường hợp có expected behavior khác nhau đáng kể và cần quản lý độc lập, cân nhắc cấp `test_case_id` riêng cho từng contract thay vì chỉ dùng một ID chung.

Không dùng giá trị dữ liệu nhạy cảm làm `data_case_id`. Dùng key an toàn, ổn định và không chứa thông tin cá nhân.

### 5.2. Dynamic test cần key xác định

Với test sinh động từ dữ liệu, không dùng vị trí trong list như `case-0`, `case-1` nếu thứ tự có thể thay đổi. Dùng business scenario key hoặc fixture ID ổn định. Nếu dữ liệu thay đổi thứ tự, identity của case không được đổi theo index.

## 6. Duy trì lịch sử khi rename hoặc move test

Khi chỉ thay đổi vị trí hoặc tên code, giữ `test_case_id` và cập nhật framework selector/location. Report trước và sau refactor tiếp tục gom dưới cùng logical test.

Ví dụ:

| Trước refactor | Sau refactor | `test_case_id` |
|---|---|---|
| `tests/checkout/test_payment.py::test_declined_card` | `tests/payments/test_authorization.py::test_card_is_declined` | `checkout.payment.declined-card` |
| `PaymentTest#declinedCard` | `CardAuthorizationTest#declinesCardWhenIssuerReportsInsufficientFunds` | `checkout.payment.declined-card` |

Tên và location thay đổi, contract không đổi, nên ID logic được giữ nguyên.

### 6.1. Tránh hai ID cho cùng một test sau move

Khi di chuyển test, xóa annotation/marker cũ cùng lúc với việc giữ ID tại location mới. Nếu test cũ và test mới cùng chạy trong một khoảng chuyển tiếp, cần quyết định rõ đó là duplicate tạm thời hay hai test độc lập. Không để hai implementation cùng phát một ID trong cùng run mà reporter không biết xử lý.

### 6.2. Kiểm tra continuity của history

Sau refactor, dashboard nên hiển thị cùng một lịch sử logical test, trong đó có thể lưu thêm các framework selector theo thời gian. Nếu công cụ chỉ hỗ trợ history theo node ID, cần alias/mapping để truy vấn lịch sử cũ; không âm thầm gộp hai test khác behavior.

## 7. Khi test bị split, merge hoặc thay đổi ý nghĩa

Rename/move không làm thay đổi identity, nhưng split/merge thường thay đổi ranh giới contract.

### 7.1. Split một test thành nhiều test

Giả sử `checkout.customer-can-place-order` trước đây kiểm tra đăng ký user, cấp quyền, tạo đơn và capture payment trong cùng một test. Khi tách thành bốn behavior độc lập, không gán ID cũ cho cả bốn test. Một ID chỉ nên đại diện một logical case.

Có thể retire ID cũ và tạo ID mới:

```yaml
test_cases:
  - test_case_id: checkout.customer-can-place-order
    status: RETIRED
    retired_reason: split-into-independent-contracts
    replaced_by:
      - identity.customer.registration-activates-account
      - identity.permission.purchase-allows-checkout
      - checkout.order.valid-cart-creates-order
      - checkout.payment.capture-updates-payment-state
```

Các ID mới không tự động kế thừa toàn bộ flaky rate hoặc pass rate của test cũ. Report có thể hiển thị quan hệ `replaced_by` để người dùng tìm được lịch sử trước refactor.

### 7.2. Merge nhiều test thành một

Nếu nhiều test cũ được hợp nhất thành một scenario mới, tạo ID mới cho scenario và ghi `supersedes` tới các ID cũ. Không chọn ngẫu nhiên một ID cũ để đại diện cho tất cả nếu ý nghĩa mới khác.

### 7.3. Thay đổi contract đáng kể

Nếu test vẫn cùng tên nhưng requirement thay đổi căn bản, đánh giá xem đó là cùng logical case được version hóa hay một test case mới. Nếu lịch sử trước/sau vẫn có thể so sánh theo cùng outcome, có thể giữ ID và cập nhật `contract_version`. Nếu meaning/expected outcome không còn tương đương, tạo ID mới và liên kết ID cũ.

## 8. Alias và migration từ framework ID cũ

Nhiều dự án đã có lịch sử báo cáo trước khi đưa stable ID vào. Cần một bước chuyển đổi để không mất khả năng truy vấn.

Một mapping có thể lưu framework ID cũ và canonical ID mới:

```yaml
aliases:
  - framework: pytest
    old_framework_test_id: tests/checkout/test_payment.py::test_declined_card
    test_case_id: checkout.payment.declined-card
    valid_from_revision: 8f1a2d7
    valid_until_revision: null
```

Alias chỉ giúp truy vấn hoặc nhập lịch sử cũ. Nó không có nghĩa framework ID cũ là canonical ID. Khi test tiếp tục di chuyển, giữ canonical ID và cập nhật selector hiện tại; alias cũ vẫn có thể được lưu để tra lịch sử.

### 8.1. Không tự động ghép lịch sử chỉ vì tên gần giống

Hai test có tên tương tự có thể bảo vệ contract khác nhau. Mapping lịch sử cần được review bởi owner, dựa trên behavior, fixture, expected result và requirement. Không dùng fuzzy matching theo tên để tự động nhập history vào production dashboard mà không có xác nhận.

### 8.2. Split/merge cần quan hệ, không phải alias một-một

Alias phù hợp cho rename/move một-một. Với split hoặc merge, dùng quan hệ `replaced_by`, `supersedes` hoặc `derived_from`. Lịch sử trước/sau không nên cộng thành một rate duy nhất nếu denominator và ý nghĩa test đã thay đổi.

### 8.3. Giữ nguyên raw history

Không sửa record lịch sử cũ để thay framework ID hoặc test name thành giá trị mới. Giữ raw event và áp dụng alias khi query/hiển thị. Cách này bảo toàn audit trail và cho phép thay đổi mapping sau khi phát hiện sai.

## 9. Thiết kế test result schema để giữ stable identity

Reporter nên phát cả định danh logic và định danh kỹ thuật:

```json
{
  "schema_version": 1,
  "run_id": "ci-1842",
  "suite_id": "checkout-api-regression",
  "test_case_id": "checkout.payment.declined-card",
  "test_name": "declinesCardWhenIssuerReportsInsufficientFunds",
  "framework": "junit-platform",
  "framework_test_id": "[engine:junit-jupiter]/[class:CardAuthorizationTest]/[method:declinesCardWhenIssuerReportsInsufficientFunds()]",
  "code_location": "src/test/java/com/example/payments/CardAuthorizationTest.java:38",
  "contract_version": "payment-authorization-v3",
  "invocation_id": "inv-1842-01",
  "attempt_id": "attempt-1",
  "execution_status": "FAILED",
  "source_revision": "8f1a2d7c4e",
  "owner": "team-payments"
}
```

Đây là ví dụ minh họa; `framework_test_id` cụ thể phụ thuộc framework và version. Reporter phải giữ field riêng để có thể tra test trong source hiện tại mà không làm mất canonical ID.

### 9.1. Quy tắc validation ở reporter

Trước khi nhận result, có thể kiểm tra:

- `test_case_id` không rỗng và đúng format.
- ID đang hoạt động là duy nhất trong phạm vi registry.
- Một invocation không phát nhiều logical test ID ngoài dự kiến.
- `framework_test_id` và `code_location` được ghi nếu runner cung cấp.
- ID retired không được dùng cho test mới.
- Parameterized/dynamic case có data key nếu cần theo dõi riêng.

Nếu thiếu ID, report nên đánh dấu `IDENTITY_MISSING` hoặc làm gate cảnh báo/fail theo policy. Không tự tạo ID từ path để lấp chỗ trống rồi coi đó là stable identity.

### 9.2. Đặt stable ID trong log, trace và artifact

Với test thất bại, gắn `test_case_id`, `run_id`, `invocation_id` và `attempt_id` vào log context hoặc artifact metadata khi phù hợp. Nhờ đó có thể tìm cùng test qua nhiều run và liên kết evidence với lần thực thi cụ thể.

Không dùng `test_case_id` làm metric label nếu số lượng test rất lớn và backend có giới hạn cardinality. Dùng field trong log/report hoặc dimension phù hợp; dashboard có thể truy vấn theo ID từ kho kết quả.

## 10. Dùng stable ID cho quarantine, rerun và ownership

Nếu quarantine registry tham chiếu `ClassName.methodName`, rename/move có thể khiến entry không còn match và test bất ngờ quay lại blocking gate hoặc biến mất khỏi quarantine lane. Tham chiếu canonical ID giúp policy sống qua refactor.

Ví dụ:

```yaml
quarantine:
  - test_case_id: checkout.payment.declined-card
    issue: QA-1842
    owner: team-payments
    reason: FLAKY_EXTERNAL_SANDBOX
    expires_at: "2026-12-18T09:00:00Z"
```

Khi code được chuyển file, quarantine entry vẫn nhận diện đúng test. Runner adapter ánh xạ canonical ID tới selector hiện tại để thực thi.

### 10.1. Rerun theo ID logic

Người vận hành có thể yêu cầu rerun `checkout.payment.declined-card`; orchestration layer tìm selector hiện tại từ metadata/registry rồi gọi framework. Điều này giúp lệnh rerun không cần biết test đang ở package hay file nào.

Nếu ID không còn tồn tại hoặc đã retired, trả kết quả rõ như `TEST_CASE_ID_NOT_FOUND` hoặc đề xuất `replaced_by`; không âm thầm chạy một test có tên gần giống.

### 10.2. Ownership gắn với test case

Owner của test có thể là team/domain, không nhất thiết là người sở hữu file hiện tại. Khi move test sang thư mục dùng chung, owner vẫn có thể giữ nguyên nếu contract thuộc domain cũ. Thay đổi owner nên là metadata change có review.

## 11. Quy trình migration an toàn

Khi một repository chưa có stable ID, không cần đổi toàn bộ test cùng lúc. Có thể triển khai theo từng suite hoặc domain.

1. **Inventory:** xuất danh sách test hiện có gồm framework ID, tên, location, owner và requirement/defect liên quan.
2. **Define identity boundary:** xác định test nào là cùng logical behavior và test nào cần ID riêng.
3. **Assign canonical IDs:** cấp ID duy nhất theo convention đã chọn.
4. **Add metadata:** gắn annotation/marker hoặc registry mapping.
5. **Integrate reporter:** phát `test_case_id` cùng framework ID và run/attempt metadata.
6. **Validate uniqueness:** CI kiểm tra thiếu ID, duplicate ID và ID retired bị tái sử dụng.
7. **Create aliases:** ánh xạ framework ID cũ để truy vấn lịch sử.
8. **Refactor code:** rename/move và giữ nguyên canonical ID khi behavior không đổi.
9. **Compare history:** kiểm tra dashboard trước/sau và xác nhận test không bị nhân đôi hoặc mất history.
10. **Enforce policy:** sau giai đoạn chuyển tiếp, yêu cầu stable ID cho test mới hoặc test được sửa.

### 11.1. Triển khai song song trước khi chuyển nguồn sự thật

Trong giai đoạn đầu, có thể phát cả framework ID và stable ID để so sánh. Đối chiếu số lượng invocation, pass/fail, skip và retry. Khi mapping đã được xác nhận, dùng stable ID làm khóa history chính; framework ID tiếp tục được lưu làm locator.

### 11.2. Không đổi ID hàng loạt cùng lúc với refactor lớn

Nếu cùng lúc đổi tên, chia test, thay framework và cấp ID mới, rất khó xác định nguyên nhân làm history bị đứt. Chia migration thành bước nhỏ: trước hết cấp stable ID cho test hiện tại, sau đó refactor code và kiểm tra continuity.

## 12. Kiểm tra CI khi rename hoặc move test

CI có thể thêm các kiểm tra tự động:

- Mọi test case cần quản lý đều có canonical ID.
- Không có hai test logic đang hoạt động dùng cùng ID.
- ID không phụ thuộc path/name.
- ID retired không bị gán lại.
- Rename/move giữ nguyên ID nếu contract không đổi.
- Split/merge có mapping quan hệ và ID mới.
- Registry location trỏ tới test đang tồn tại.
- Reporter xuất stable ID trong JUnit XML/JSON hoặc format nội bộ được dùng.
- Quarantine/rerun selectors resolve theo ID.

Ví dụ policy review:

| Thay đổi source | Kiểm tra bắt buộc |
|---|---|
| File/class/method rename | `test_case_id` không đổi; framework selector được cập nhật. |
| Package/module move | `test_case_id` không đổi; location mới hợp lệ. |
| Test behavior split | Tạo ID mới cho từng contract; retire ID cũ và ghi `replaced_by`. |
| Test behavior merge | Tạo ID mới nếu contract tổng hợp khác; ghi `supersedes`. |
| Requirement change | Review giữ ID + contract version hay cấp ID mới. |
| Framework migration | Giữ canonical ID; framework ID mới được lưu riêng. |

## 13. Chẩn đoán khi history bị đứt sau refactor

| Triệu chứng | Nguyên nhân có thể có | Cách kiểm tra |
|---|---|---|
| Dashboard hiển thị test mới sau rename | History key dựa trên node ID/path/name. | So sánh framework ID cũ/mới và `test_case_id`. |
| Hai test cùng ghi vào một history | Duplicate canonical ID. | Chạy uniqueness validation và review behavior. |
| Quarantine không còn áp dụng sau move | Registry lưu class/method path cũ. | Chuyển policy sang stable ID và cập nhật selector mapping. |
| Rerun ID không tìm thấy test | Registry/location mapping đã cũ. | Kiểm tra selector và build revision. |
| History của test split bị gộp sai | Giữ ID cũ cho nhiều behavior khác nhau. | Retire ID cũ và tạo quan hệ `replaced_by`. |
| History biến mất sau framework migration | Reporter chỉ lưu framework-generated ID. | Kiểm tra schema và adapter mới có phát canonical ID không. |
| Parameterized cases đổi identity theo thứ tự | Dùng index làm data key. | Dùng scenario key ổn định. |
| Alias ghép nhầm hai test | Mapping tự động theo tên gần giống. | Review contract, fixture, expected và owner. |

Khi điều tra, giữ raw report trước/sau, source revision, registry version và migration mapping. Không sửa raw history để che việc identity mapping sai.

## 14. Anti-pattern cần tránh

| Anti-pattern | Hệ quả | Cách thay thế |
|---|---|---|
| Dùng file path làm test ID | Move file làm mất continuity. | Canonical ID độc lập với location. |
| Dùng method name làm test ID | Rename làm test xuất hiện như test mới. | Stable ID metadata riêng. |
| Dùng line number hoặc stack trace | Dễ thay đổi khi sửa source. | Lưu location riêng làm locator. |
| Hash path/title làm ID | Hash đổi theo rename. | ID được cấp và quản lý rõ ràng. |
| Dùng run ID làm test ID | Mỗi lần chạy thành một test khác. | Tách test case ID và run/invocation/attempt ID. |
| Giữ ID cũ cho mọi test sau split | Gộp lịch sử của nhiều behavior. | Tạo ID mới và quan hệ thay thế. |
| Cấp lại ID đã retired | Lịch sử cũ bị trộn với test mới. | Không tái sử dụng ID; lưu tombstone. |
| Alias tự động theo tên gần giống | Ghép nhầm history. | Mapping được review theo contract. |
| Chỉ lưu stable ID, bỏ framework ID | Không thể tìm test trong source hiện tại. | Lưu cả canonical ID và technical locator. |
| Quarantine theo class/method path | Policy hỏng khi move/rename. | Tham chiếu canonical test case ID. |

## 15. Checklist review định danh test

### Thiết kế identity

- [ ] Mỗi test case logic có một `test_case_id` duy nhất.
- [ ] ID không phụ thuộc file path, class, method hoặc line number.
- [ ] ID không chứa run/build/branch/version thay đổi thường xuyên.
- [ ] ID retired không được tái sử dụng.
- [ ] Tên test và code location được lưu riêng.
- [ ] Framework ID được giữ làm locator kỹ thuật.

### Refactor và lifecycle

- [ ] Rename/move giữ ID khi behavior và contract không đổi.
- [ ] Split/merge tạo ID phù hợp với ranh giới contract mới.
- [ ] Quan hệ `replaced_by`, `supersedes` hoặc `derived_from` được lưu khi cần.
- [ ] Contract version/requirement reference được cập nhật.
- [ ] Registry/selector location được cập nhật cùng PR.

### Báo cáo và CI

- [ ] Result schema có test case ID, framework ID, run/invocation/attempt ID.
- [ ] Reporter validate ID thiếu/trùng/retired.
- [ ] Alias lịch sử được review và không sửa raw history.
- [ ] Dashboard giữ continuity sau rename/move.
- [ ] Quarantine, ownership và rerun tham chiếu stable ID.
- [ ] Parameterized/dynamic tests có data key ổn định khi cần.

## 16. Duy trì stable identity trong CI/CD

Đưa quy tắc ID vào test framework adapter hoặc thư viện test dùng chung. Mỗi test mới được cấp canonical ID khi tạo; mỗi refactor cần giữ ID nếu contract không đổi. Reporter phát stable ID cùng framework ID, source revision, location và run/attempt metadata. Kho kết quả dùng stable ID làm khóa logical history và giữ raw framework ID để tìm source.

Quarantine registry, rerun service, flaky dashboard và test management nên tham chiếu cùng canonical ID. Khi test bị retire, lưu trạng thái, lý do, ngày retire và quan hệ thay thế. Định kỳ kiểm tra ID mồ côi, duplicate, alias không còn được dùng và location mapping lỗi thời.

Stable identity không có nghĩa mọi lịch sử phải được gộp bằng mọi giá. Rename/move giữ cùng ID vì contract không đổi; split/merge hoặc thay đổi mục tiêu cần identity mới và quan hệ rõ. Khi phân biệt được hai trường hợp này, nhóm vừa giữ được xu hướng test qua refactor, vừa tránh làm sai số liệu chất lượng bằng cách gộp những hành vi không còn tương đương.
