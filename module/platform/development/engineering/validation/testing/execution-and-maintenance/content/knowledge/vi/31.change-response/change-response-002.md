# Phân biệt sửa test lỗi với nới assertion để làm pipeline xanh

Một pipeline đỏ không tự động có nghĩa sản phẩm bị lỗi. Test có thể dùng fixture đã lỗi thời, so sánh định dạng không thuộc contract, phụ thuộc thứ tự JSON hoặc kiểm tra một chi tiết implementation đã được refactor. Nhưng pipeline xanh sau khi bỏ assertion, tăng tolerance hoặc đổi expected value cũng không chứng minh sản phẩm đúng. Cả hai tình huống đều cần điều tra dựa trên requirement, contract và bằng chứng thực thi.

Điểm phân biệt nằm ở câu hỏi: **test đang kiểm tra sai điều gì, hay sản phẩm đang làm sai điều đã cam kết?** Sửa test lỗi là làm cho test phản ánh chính xác contract hiện hành và phát hiện đúng hành vi sai. Nới assertion chỉ để làm pipeline xanh là giảm khả năng phát hiện lỗi mà không có bằng chứng cho thấy contract đã thay đổi hoặc assertion cũ vốn không hợp lệ.

## 1. Hai kiểu thay đổi có thể làm pipeline xanh

Khi test fail, có hai hướng thay đổi thường gặp:

- **Sửa test defect:** test setup, fixture, selector, parser hoặc assertion đang biểu diễn sai contract; sửa lại để test kiểm tra đúng điều cần kiểm tra.
- **Làm yếu test:** xóa assertion, đổi expected value cho khớp actual, tăng tolerance tùy tiện, bỏ test khỏi selection hoặc chuyển failure thành warning mà không có cơ sở.

Một assertion được sửa vẫn có thể đúng nếu contract đã thay đổi có phê duyệt. Ngược lại, một assertion giữ nguyên cú pháp vẫn có thể yếu đi nếu đổi dữ liệu đầu vào để né nhánh lỗi hoặc bỏ điều kiện quan trọng khỏi setup.

| Thay đổi | Có thể hợp lệ khi | Dấu hiệu đáng lo |
|---|---|---|
| Cập nhật expected value | Requirement/API contract thay đổi và có nguồn xác nhận. | Chỉ đổi expected để khớp actual của build đang fail. |
| Thay assertion | Assertion cũ kiểm tra chi tiết không thuộc contract hoặc có false positive. | Chuyển kiểm tra chính xác thành `not null`/`true` chung chung. |
| Tăng tolerance | Đơn vị, sai số đo và SLO cho phép mức mới có căn cứ. | Tăng cho tới khi test pass mà không phân tích distribution. |
| Bỏ assertion | Điều kiện đó không còn thuộc trách nhiệm của test hoặc đã được kiểm tra ở gate phù hợp khác. | Bỏ vì assertion đang phát hiện regression. |
| Thay fixture | Fixture cũ không còn hợp lệ hoặc không tái hiện đúng precondition. | Thay input để không còn kích hoạt lỗi. |
| Skip/quarantine test | Có defect, owner, phạm vi và thời hạn theo policy. | Loại test khỏi pipeline để giảm failure count. |

Không đánh giá một diff chỉ bằng việc số test pass tăng lên. Cần đánh giá test còn phát hiện được hành vi sai quan trọng hay không.

## 2. Phân loại failure trước khi sửa

Trước khi chỉnh assertion, xác định failure thuộc nhóm nào. Một failure có thể đến từ nhiều lớp cùng lúc.

| Nhóm | Dấu hiệu | Bằng chứng cần kiểm tra |
|---|---|---|
| Product regression | Actual vi phạm requirement/contract hiện hành. | Expected từ spec, actual response/state, log/trace và source revision. |
| Test defect | Setup sai, assertion sai, selector sai hoặc test không kiểm tra contract dự định. | Test design, fixture, test history và contract. |
| Contract change | Expected behavior đã thay đổi có chủ đích. | Requirement/change request, API schema version, decision/approval. |
| Environment/infra failure | Test không chạy tới assertion hoặc dependency không sẵn sàng. | Runner log, environment health, timeout phase, deployment metadata. |
| Flaky behavior | Cùng điều kiện nhưng attempt cho kết quả khác nhau. | Attempt history, seed, worker, concurrency và trace. |
| Artifact/config mismatch | Test chạy nhầm build hoặc config khác dự kiến. | Commit, build ID, image digest, config/feature flag revision. |

Không sửa assertion khi chưa biết test đã chạy trên artifact nào và điều kiện nào. Nếu môi trường chạy code cũ hoặc fixture không đúng, thay assertion sẽ không giải quyết vấn đề thực sự.

### 2.1. Reproduce failure với cùng phiên bản và dữ liệu

Ghi lại test ID, run ID, attempt ID, source revision, artifact digest, environment, fixture/seed và command chạy. Tái hiện test riêng rồi trong suite để xác định failure phụ thuộc thứ tự hoặc concurrency không.

Nếu không thể tái hiện, giữ nguyên evidence và phân loại là chưa kết luận; đừng tự đổi assertion dựa trên một lần pass khi rerun.

### 2.2. Xác định assertion nào thực sự fail

Đọc stack trace và report để xác định dòng assertion, expected/actual, parameter và phase. Nếu failure xảy ra ở setup hoặc teardown, thay expected value của assertion nghiệp vụ sẽ không đúng hướng.

### 2.3. Kiểm tra contract trước khi kết luận expected sai

Expected value phải đến từ nguồn có thẩm quyền: requirement, acceptance criteria, API schema, domain rule, compatibility promise hoặc quyết định thay đổi đã được duyệt. Actual value của sản phẩm không phải nguồn để tự suy ra expected mới.

## 3. Quy trình ra quyết định dựa trên contract

Một quy trình thực tế có thể thực hiện theo thứ tự sau:

1. Khóa phiên bản code, artifact và môi trường đã tạo ra failure.
2. Reproduce test với cùng input/fixture và lưu expected/actual.
3. Tìm contract mà test đang bảo vệ, gồm version và nguồn xác nhận.
4. Kiểm tra test setup/assertion có thực sự biểu diễn contract đó không.
5. Nếu actual vi phạm contract, tạo/giữ defect sản phẩm và sửa code.
6. Nếu test biểu diễn sai contract, sửa test với lý do và bằng chứng cụ thể.
7. Nếu contract đã thay đổi, cập nhật requirement/schema/test cùng một change có traceability.
8. Chạy test trên bản lỗi và bản sửa nếu có thể, rồi chạy regression scope liên quan.
9. Review diff để xác nhận test không mất khả năng phát hiện lỗi quan trọng.

```text
Test failure
     |
     v
Xác nhận đúng artifact, fixture và môi trường
     |
     v
Đọc contract/requirement hiện hành
     |
     v
Test có biểu diễn đúng contract không?
     |                         |
    Có                        Không
     |                         |
     v                         v
Actual có vi phạm?       Sửa test defect có căn cứ
  |          |                  |
 Có         Không               v
  |          |             Kiểm tra test mới
  v          v                  |
Sửa sản phẩm  Kiểm tra infra,   |
và giữ test   artifact, flaky   |
  |          hoặc contract      |
  +------------+----------------+
               |
               v
       Regression + review
               |
               v
       Evidence và gate result
```

Sơ đồ này là cách định hướng điều tra, không thay thế review chuyên môn. Nếu contract mơ hồ, cần làm rõ với owner sản phẩm/kiến trúc trước khi thay expected.

## 4. Xác định assertion đang kiểm tra contract hay implementation detail

Một test có thể quá chặt nếu nó kiểm tra cách code thực hiện thay vì kết quả được cam kết. Khi refactor nội bộ, test như vậy fail dù behavior không đổi.

Ví dụ kiểm tra JSON:

```java
assertEquals(
    "{\"id\":\"ord-1\",\"status\":\"CONFIRMED\"}",
    responseBody
);
```

Nếu thứ tự property không thuộc API contract, so sánh chuỗi nguyên văn khiến test phụ thuộc serializer. Có thể parse JSON rồi assert field:

```java
JsonNode body = objectMapper.readTree(responseBody);

assertEquals("ord-1", body.path("id").asText());
assertEquals("CONFIRMED", body.path("status").asText());
```

Đây là sửa test hợp lệ khi contract yêu cầu hai field đó và không cam kết thứ tự serialization. Nếu contract yêu cầu canonical JSON/signature byte-for-byte, so sánh nguyên văn có thể là cần thiết; phải hiểu contract trước khi nới.

### 4.1. Những chi tiết thường không thuộc contract

- Thứ tự property JSON nếu schema không cam kết thứ tự.
- Tên biến private hoặc cách chia method nội bộ.
- Thứ tự gọi collaborator nếu không phải behavior quan sát được.
- Timestamp chính xác tới millisecond khi contract chỉ quy định khoảng thời gian.
- ID ngẫu nhiên nếu chỉ cần xác nhận ID được tạo và duy nhất.
- Thứ tự phần tử collection nếu API không bảo đảm thứ tự.

### 4.2. Những điều thường là contract cần giữ

- HTTP status, error code và schema field đã công bố.
- Permission/authentication outcome.
- Số tiền, currency, rounding rule và invariant tài chính.
- State transition và side effect được cam kết.
- Idempotency, retry semantics và event ordering khi có quy định.
- SLO/latency threshold đã được chấp thuận.
- Backward compatibility với client/version được hỗ trợ.

Không dùng cụm “implementation detail” để bỏ qua một cam kết thực tế của hệ thống.

## 5. Sửa test defect mà vẫn giữ độ nhạy

Một test defect thực sự cần được sửa, nhưng sau sửa test vẫn phải thất bại khi behavior được bảo vệ bị phá vỡ.

### 5.1. Sửa fixture sai, không thay expected tùy tiện

Ví dụ test kiểm tra voucher hết hạn nhưng fixture vô tình tạo voucher còn hiệu lực vì clock của test khác timezone. Cách đúng là cố định clock hoặc tạo expiry rõ ràng; không đổi expected từ `REJECTED` sang `ACCEPTED` chỉ để khớp kết quả.

### 5.2. Sửa assertion yếu hoặc sai kiểu dữ liệu

Nếu test so sánh string với enum đã serialize khác casing theo contract, parse đúng kiểu/representation rồi assert contract. Không chuyển sang `assertNotNull(result)` vì như vậy test không còn xác nhận trạng thái.

### 5.3. Sửa selector/locator

UI test có thể chọn nhầm button khi trang có hai nút “Save”. Dùng role/name và scope theo dialog/form cụ thể. Đừng đổi assertion từ “đã lưu thành công” sang “nút vẫn hiển thị” chỉ để tránh failure.

### 5.4. Sửa test data và setup

Nếu test phụ thuộc record cũ hoặc ID dùng chung, tạo fixture riêng theo invocation. Giữ nguyên điều kiện nghiệp vụ đang kiểm tra; chỉ loại bỏ phụ thuộc không xác định.

### 5.5. Sửa đồng bộ hóa

Nếu test đọc state trước khi async job hoàn tất, chờ trạng thái terminal bằng condition wait có deadline. Không tăng `sleep` hoặc bỏ assertion về terminal state.

## 6. Nới assertion: khi nào là hợp lệ, khi nào là làm yếu test?

Không phải mọi tolerance rộng hơn đều sai. Một assertion có thể đang dùng độ chính xác không phù hợp với contract hoặc một giá trị cố định không được cam kết. Nhưng mọi thay đổi làm giảm độ nhạy cần có lý do đo lường và review rõ ràng.

| Loại assertion | Thay đổi hợp lệ | Thay đổi đáng lo |
|---|---|---|
| Numeric tolerance | Chọn tolerance từ độ chính xác của thuật toán/đơn vị và yêu cầu nghiệp vụ. | Tăng tolerance cho tới khi actual hiện tại lọt qua. |
| Date/time | So sánh trong window đã định nghĩa hoặc dùng fake clock. | Cho phép sai lệch rộng không có trong requirement. |
| Collection | Không kiểm tra thứ tự nếu contract không bảo đảm. | Chỉ kiểm tra collection không rỗng dù cần đủ item cụ thể. |
| JSON/API | Assert field/schema được cam kết, bỏ phụ thuộc formatting. | Chỉ assert HTTP 200 hoặc body không null. |
| Performance | Dùng threshold theo SLO và baseline có kiểm soát. | Nâng threshold để che regression latency. |
| Exception | Assert error code/type theo contract ổn định. | Bắt `Exception` chung hoặc bỏ kiểm tra error category. |

### 6.1. Tolerance phải có nguồn gốc

Với số thực, tolerance cần dựa trên:

- Đơn vị và scale của giá trị.
- Sai số số học/đo lường đã biết.
- Độ chính xác được contract cam kết.
- Cách tính và rounding ở production.
- SLO/threshold được phê duyệt nếu là metric hiệu năng.

Ví dụ `assertEquals(expected, actual, 0.01)` chỉ có ý nghĩa nếu `0.01` là sai số chấp nhận được theo domain. Không lấy độ lệch quan sát được trong một lần CI fail làm căn cứ duy nhất.

### 6.2. Không thay exact assertion bằng range rộng tùy tiện

Nếu phí phải là 25.00, đổi sang “lớn hơn 0” không phải sửa test. Nếu thời gian phản hồi phải dưới 300 ms, đổi thành dưới 2 giây sẽ che regression dù pipeline xanh.

### 6.3. Không biến assertion nghiệp vụ thành assertion tồn tại

Các thay đổi sau thường làm yếu test nghiêm trọng:

```java
// Trước: kiểm tra đúng trạng thái
assertEquals(OrderStatus.CONFIRMED, order.status());

// Sau: chỉ xác nhận object tồn tại
assertNotNull(order);
```

```java
// Trước: kiểm tra đúng error code
assertEquals("INSUFFICIENT_FUNDS", response.errorCode());

// Sau: chấp nhận mọi response có nội dung
assertFalse(response.body().isBlank());
```

Nếu assertion cũ sai, thay bằng assertion khác có độ bao phủ contract tương đương hoặc tốt hơn, và giải thích tại sao.

## 7. Cập nhật expected khi requirement thực sự thay đổi

Có trường hợp sản phẩm thay đổi behavior theo yêu cầu mới. Khi đó test cũ cần được cập nhật; đây không phải làm yếu test nếu thay đổi được phê duyệt và test mới xác nhận đúng contract mới.

Ví dụ chính sách miễn phí giao hàng trước đây áp dụng cho đơn từ 500.000 VND; requirement mới giảm ngưỡng còn 400.000 VND. Test ở mức 450.000 VND cần đổi expected từ `PAID` sang `FREE`, nhưng thay đổi phải liên kết với requirement/change request và kiểm tra boundary mới.

Các bước cần có:

1. Xác định requirement/change request và owner phê duyệt.
2. Xác định version/effective date của contract mới.
3. Cập nhật expected và test data theo contract mới.
4. Bổ sung boundary trước/sau ngưỡng mới.
5. Kiểm tra compatibility với dữ liệu/client cũ nếu còn được hỗ trợ.
6. Cập nhật tài liệu/API schema nếu cần.
7. Lưu liên kết giữa test, requirement và change.

Không dùng “business changed” như một lời giải thích không có ID, owner hoặc bằng chứng.

## 8. Kiểm tra test có còn phát hiện lỗi hay không

Sau khi sửa test, cần xác nhận test vẫn nhạy với lỗi mà nó được tạo ra để bắt. Chỉ thấy test pass trên code hiện tại chưa đủ.

### 8.1. Reproduce trước và sau

Khi có thể, chạy test trên phiên bản có defect và phiên bản đã sửa:

| Phiên bản | Kết quả mong đợi của regression test | Ý nghĩa |
|---|---|---|
| Bản lỗi | FAIL đúng assertion/contract | Test có khả năng phát hiện defect. |
| Bản sửa | PASS | Fix giải quyết tình huống đã tái hiện. |
| Bản sửa nhưng fixture/assertion đã bị nới | Có thể PASS giả | Cần kiểm tra độ nhạy và test mutation. |

Nếu không thể build/run bản lỗi, ghi rõ lý do và dùng evidence khác như recorded response, fixture snapshot hoặc test contract review. Không tuyên bố đã chứng minh fail-before-fix khi chưa chạy.

### 8.2. Mutation testing hoặc fault injection có mục tiêu

Mutation testing thay đổi có chủ đích một phần logic để xem test có phát hiện không. Ví dụ đổi điều kiện `amount >= minimum` thành `amount > minimum`, hoặc bỏ nhánh từ chối voucher hết hạn. Nếu test vẫn pass, assertion/fixture có thể không bao phủ behavior đó.

Không cần chạy mutation testing toàn repository cho mỗi chỉnh sửa nhỏ. Có thể dùng một mutation đại diện ở logic quan trọng hoặc kiểm tra bằng cách tạo một implementation giả có lỗi trong test fixture. Mục tiêu là chứng minh test thất bại khi contract bị vi phạm.

### 8.3. Negative control

Một negative control là input hoặc implementation được biết phải bị từ chối. Ví dụ voucher hết hạn phải tạo `VOUCHER_EXPIRED`; nếu test chấp nhận cả voucher còn hạn và hết hạn thì test không đủ độ nhạy.

### 8.4. Đừng chỉ dựa vào coverage line

Line coverage cho biết code đã được thực thi, không chứng minh assertion kiểm tra đúng kết quả. Test có thể chạy qua nhánh lỗi nhưng không assert state/error code. Dùng branch/condition coverage và review assertion theo contract; mutation score có thể bổ sung bằng chứng về khả năng phát hiện lỗi.

## 9. Ví dụ: assertion JSON quá chặt và assertion bị làm yếu

API contract cam kết trả về `id`, `status` và `total`. Contract không quy định thứ tự property JSON.

Test ban đầu so sánh toàn bộ chuỗi:

```java
assertEquals(
    "{\"id\":\"ord-1\",\"status\":\"CONFIRMED\",\"total\":125.00}",
    responseBody
);
```

Serializer đổi thứ tự thành `total`, `id`, `status`. Test fail dù contract vẫn đúng. Sửa hợp lệ là parse JSON và kiểm tra từng field:

```java
JsonNode body = objectMapper.readTree(responseBody);

assertAll(
    () -> assertEquals("ord-1", body.path("id").asText()),
    () -> assertEquals("CONFIRMED", body.path("status").asText()),
    () -> assertEquals(new BigDecimal("125.00"),
        body.path("total").decimalValue())
);
```

Sửa không hợp lệ là:

```java
assertNotNull(responseBody);
assertTrue(responseBody.contains("ord-1"));
```

Hai assertion sau không xác nhận `status` hoặc `total`; response sai vẫn có thể pass.

## 10. Ví dụ: performance assertion và tolerance

Giả sử SLO của endpoint là p95 không vượt quá 300 ms ở workload đã quy định. Test đang assert 300 ms nhưng đôi khi fail ở 305 ms.

Không nên lập tức đổi ngưỡng thành 500 ms. Trước hết kiểm tra:

- Test có chạy đúng workload/concurrency và warm-up không?
- Đang đo p95 từ đủ sample hay lấy trung bình percentile worker?
- Environment có noisy neighbor hoặc resource throttling không?
- Metric là client end-to-end hay server processing duration?
- Baseline có cùng artifact, data shape và environment class không?
- SLO có thay đổi được phê duyệt không?

Nếu contract vẫn là p95 dưới hoặc bằng 300 ms, actual 305 ms là tín hiệu cần điều tra. Nếu measurement test sai (ví dụ lấy p95 của từng shard rồi trung bình), sửa phép đo để phản ánh đúng p95 tổng hợp. Nếu SLO được thay đổi có chủ đích, cập nhật threshold kèm policy version và approval.

## 11. Ví dụ: sửa assertion exception mà không che lỗi

Một test cũ kiểm tra:

```java
assertThrows(Exception.class,
    () -> paymentService.capture(paymentId));
```

Test này có thể pass vì `NullPointerException`, lỗi database hoặc lỗi nghiệp vụ bất kỳ. Nếu contract quy định payment đã capture không được capture lần nữa và phải trả `PaymentAlreadyCapturedException`, assertion nên cụ thể:

```java
PaymentAlreadyCapturedException error = assertThrows(
    PaymentAlreadyCapturedException.class,
    () -> paymentService.capture(paymentId)
);

assertEquals("PAYMENT_ALREADY_CAPTURED", error.code());
```

Đây là tăng độ chính xác, không phải làm test yếu hơn. Nếu exception class thay đổi theo API version nhưng error code là contract ổn định, có thể assert error code/type ở boundary phù hợp; phải bảo đảm vẫn phân biệt lỗi dự kiến với lỗi ngoài ý muốn.

## 12. Review diff: nhìn vào độ nhạy, không chỉ số dòng

Khi review pull request sửa test, chú ý các thay đổi làm giảm khả năng phát hiện:

- Assertion bị xóa hoặc chuyển thành comment.
- `assertEquals` chuyển thành `assertTrue`, `assertNotNull` hoặc kiểm tra chuỗi chung.
- Expected value thay đổi nhưng không có requirement/change reference.
- Numeric tolerance hoặc timeout tăng đáng kể.
- Test bị thêm `@Disabled`, tag skip hoặc exclude khỏi suite.
- Fixture đổi sang dữ liệu dễ pass hơn hoặc không còn kích hoạt nhánh lỗi.
- Mock/stub được thêm khiến code lỗi không còn được gọi.
- Exception cụ thể đổi thành `Exception`/`Throwable` tổng quát.
- Retry/quarantine làm failure biến mất khỏi gate mà không có owner/expiry.
- Test selection hoặc CI command thay đổi làm test không còn chạy.

Không phải mọi diff trong danh sách đều sai. Chúng là tín hiệu cần người sửa giải thích contract, evidence và cách kiểm tra độ nhạy sau thay đổi.

### 12.1. Yêu cầu lý do cho thay đổi assertion

Pull request nên nêu:

- Assertion cũ kiểm tra điều gì.
- Vì sao assertion cũ sai hoặc không còn phù hợp.
- Contract mới/hiện hành là gì và nguồn ở đâu.
- Assertion mới kiểm tra điều gì.
- Có test âm/negative control nào chứng minh behavior sai vẫn bị phát hiện.
- Những suite/gate nào đã chạy.

### 12.2. Tách code fix và test expectation change khi cần

Nếu code và expected result cùng thay đổi, reviewer có thể khó phân biệt bug fix với việc điều chỉnh tiêu chí. Khi rủi ro cao, tách commit hoặc PR: một phần làm rõ contract/test, phần khác sửa implementation. Với thay đổi nhỏ, ít rủi ro, một PR vẫn được nếu diff và rationale rõ.

## 13. Quản lý test bị skip, quarantine hoặc retry

Khi test gây pipeline failure lặp lại, skip/quarantine có thể là biện pháp vận hành tạm thời, nhưng không được xem là sửa assertion.

Một entry quarantine cần:

- Test ID/phạm vi chính xác.
- Defect/issue liên kết và lý do.
- Owner chịu trách nhiệm.
- Thời điểm bắt đầu và expiry/review date.
- Lane/gate bị ảnh hưởng.
- Cách test vẫn được chạy/quan sát nếu có thể.
- Exit criteria để trở lại blocking suite.

Report phải phân biệt `FAILED`, `SKIPPED`, `NOT_RUN`, `QUARANTINED` và `PASSED_AFTER_RETRY`. Không tính test bị loại khỏi selection là pass. Không xóa attempt fail đầu tiên khi retry pass.

### 13.1. Retry không sửa test defect

Retry có thể cung cấp evidence về flakiness hoặc lỗi hạ tầng, nhưng không làm cho assertion sai trở thành đúng. Giữ first-attempt result và final resolution; theo dõi flaky rate với denominator rõ.

### 13.2. Quarantine không phải nơi chứa assertion yếu

Nếu assertion đã lỗi thời do contract change, cập nhật test theo change đã duyệt. Nếu test flaky do setup, sửa nguyên nhân hoặc quarantine tạm thời có owner. Không dùng quarantine để né một regression sản phẩm đang được assertion phát hiện.

## 14. Bằng chứng cần lưu khi sửa test

Một thay đổi assertion nên có evidence đủ để reviewer tái dựng quyết định:

- Test ID, run ID, attempt ID và command/test selection.
- Source revision, build ID, artifact digest.
- Environment, runtime, configuration/feature flag revision.
- Requirement/API contract version và change reference.
- Expected/actual trước khi sửa.
- Diff assertion/fixture và rationale.
- Kết quả trên baseline lỗi nếu có.
- Kết quả trên bản sửa và regression scope.
- Mutation/negative-control result nếu áp dụng.
- Failure/skip/retry history và evidence link.

Không lưu secret, token hoặc dữ liệu cá nhân trong test report. Dùng fixture giả và ID có thể truy vết theo chính sách của môi trường.

### 14.1. Ví dụ validation record

```yaml
change_id: TEST-1842
test_case_id: checkout.voucher.expired
source_revision: 8f1a2d7c4e...
artifact_digest: sha256:<full-digest>
contract:
  reference: checkout-voucher-rules-v4
  change_request: CR-921
assertion_change:
  before: compares serialized JSON string
  after: asserts status, error_code and amount fields
  reason: property ordering is not part of the API contract
verification:
  baseline_result: FAILS_ON_PROPERTY_ORDER_ONLY
  fixed_test_result: PASS
  negative_control: FAILS_WHEN_ERROR_CODE_IS_CHANGED
  regression_suite: PASS
review:
  owner: team-checkout
  approved_by: qa-reviewer
```

Các giá trị là minh họa. `baseline_result` cần phản ánh đúng điều đã chạy; nếu không chạy baseline, ghi `NOT_RUN` hoặc `UNAVAILABLE` thay vì giả định.

## 15. Chẩn đoán khi pipeline vẫn đỏ sau khi sửa test

| Triệu chứng | Nguyên nhân có thể có | Cách kiểm tra |
|---|---|---|
| Test vẫn fail ở cùng assertion | Contract vẫn bị vi phạm hoặc expected chưa đúng. | So sánh spec, actual, fixture và artifact. |
| Test pass local, fail CI | Environment/config/concurrency khác nhau. | So sánh runtime, seed, dependency và resource metrics. |
| Test pass nhưng không còn bắt defect | Assertion bị nới hoặc mock bypass code thật. | Negative control, mutation hoặc chạy trên bản lỗi. |
| Nhiều test fail sau thay đổi serializer | Test phụ thuộc format không thuộc contract. | Kiểm tra schema và assertion field-level. |
| Test biến mất khỏi report | Filter/tag/selection hoặc manifest sai. | Đối chiếu planned và executed test list. |
| Failure biến mất sau retry | Flaky test hoặc infra instability. | Xem first attempt, retry reason và worker logs. |
| Expected đổi nhiều lần trong PR | Chưa thống nhất contract hoặc thiếu owner. | Yêu cầu nguồn requirement và decision rõ. |
| Performance threshold tăng nhưng latency vẫn xấu | Ngưỡng bị nới để che regression. | So sánh SLO, baseline và workload conditions. |
| Assertion exception tổng quát vẫn pass | Test bắt nhầm lỗi không liên quan. | Assert exception/error code cụ thể. |

## 16. Anti-pattern cần tránh

| Anti-pattern | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Đổi expected thành actual chỉ để pass | Hợp thức hóa regression. | Xác minh expected từ contract. |
| Bỏ assertion gây đỏ | Mất khả năng phát hiện lỗi. | Sửa setup/assertion để kiểm tra đúng behavior. |
| Đổi exact value thành range rất rộng | Cho phép kết quả sai lọt qua. | Dùng tolerance theo domain/SLO. |
| Chỉ assert response không null | Không xác nhận nội dung/contract. | Assert field, state và invariant cụ thể. |
| Bắt mọi exception | Che lỗi ngoài dự kiến. | Assert exception type/error code. |
| Mock bỏ qua logic đang cần kiểm tra | Test pass mà code thật không chạy. | Mock ranh giới ngoài scope, giữ logic mục tiêu thật. |
| Skip/quarantine không có owner/expiry | Test bị bỏ quên và failure biến mất khỏi gate. | Registry có issue, owner, expiry và health gate. |
| Tăng timeout để né race | Test chậm và vẫn có thể flaky. | Đồng bộ theo condition/event. |
| Retry đến khi pass rồi xóa lịch sử | Che first failure. | Giữ attempt history và flaky signal. |
| Cập nhật test theo requirement miệng | Không có traceability. | Liên kết change request và approval. |

## 17. Checklist quyết định sửa test hay sửa sản phẩm

### Trước khi thay assertion

- [ ] Đã xác nhận source revision, artifact digest và environment.
- [ ] Đã tái hiện failure hoặc ghi rõ vì sao chưa thể tái hiện.
- [ ] Đã xác định assertion/phase thực sự fail.
- [ ] Đã tìm contract/requirement có thẩm quyền.
- [ ] Đã phân loại product regression, test defect, contract change, infra hoặc flaky.

### Khi sửa test

- [ ] Fixture/setup kích hoạt đúng tình huống cần kiểm tra.
- [ ] Assertion mới vẫn kiểm tra behavior/error/state quan trọng.
- [ ] Tolerance/threshold có căn cứ đo lường hoặc SLO.
- [ ] Không bỏ test khỏi selection hoặc làm mất attempt history.
- [ ] Có negative control/mutation/baseline evidence phù hợp.
- [ ] Thay đổi expected liên kết với change request/contract version.

### Sau khi sửa

- [ ] Test chạy trên artifact đúng.
- [ ] Regression scope phù hợp đã chạy.
- [ ] Failure report cho biết expected/actual và test identity.
- [ ] Skip/quarantine/retry được báo cáo riêng.
- [ ] Reviewer hiểu vì sao thay đổi không làm yếu test.
- [ ] Evidence và quyết định được lưu, có thể truy vết.

## 18. Duy trì chất lượng assertion trong CI/CD

Đưa contract và test expectation vào version control; thay đổi requirement cần có change reference và reviewer chịu trách nhiệm. Trong pull request, yêu cầu rationale khi xóa assertion, đổi expected, tăng tolerance/timeout, thêm skip/quarantine hoặc thay đổi test selection. Với test bảo vệ rủi ro cao, cân nhắc negative control hoặc mutation test ở logic đại diện.

CI nên hiển thị first-attempt và final result, test bị skip/not-run, retry count, artifact identity và contract/test revision. Theo dõi các chỉ số như test reopen rate, flaky rate, số assertion bị xóa/thay đổi, số test bị quarantine quá hạn và defect lọt qua regression. Các chỉ số cần được dùng để tìm khu vực cần review, không biến thành mục tiêu khiến nhóm né failure.

Khi một test fail, nhóm cần có thể lần từ assertion tới contract, từ contract tới input/fixture và từ test report tới đúng artifact. Nếu assertion sai, sửa nó để đo đúng behavior; nếu sản phẩm sai, sửa sản phẩm và giữ assertion làm hàng rào. Pipeline xanh chỉ có ý nghĩa khi độ tin cậy của bằng chứng được giữ nguyên hoặc được cải thiện.
