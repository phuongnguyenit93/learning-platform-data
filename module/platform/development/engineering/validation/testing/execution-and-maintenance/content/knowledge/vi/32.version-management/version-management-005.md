# Review thay đổi test như thay đổi mã sản phẩm

Test code là một phần của hệ thống kiểm soát chất lượng. Một test sai có thể làm pipeline đỏ dù sản phẩm đúng, hoặc xanh dù sản phẩm đang vi phạm yêu cầu. Vì vậy, thay đổi test cần được review với mức nghiêm túc tương đương production code: phải hiểu mục đích, kiểm tra logic, đánh giá rủi ro, xem khả năng bảo trì và xác minh bằng kết quả thực thi.

Một pull request chỉ thêm vài dòng assertion vẫn có thể thay đổi quyết định phát hành. Sửa test tag có thể đưa một test ra khỏi release gate; thay fixture có thể làm hàng trăm test đổi trạng thái; sửa mock có thể che một contract regression; nới timeout có thể làm lỗi performance biến mất khỏi pipeline. Reviewer cần nhìn cả tác động kỹ thuật lẫn tác động tới tín hiệu chất lượng.

Bài viết hướng dẫn review thay đổi test như review mã sản phẩm. Trọng tâm gồm traceability với requirement, chất lượng test oracle và assertion, tính tái lập, isolation, test data, mock/fixture, maintainability, security, performance, evidence CI và quyết định approve.

## 1. Vì sao thay đổi test cần review nghiêm túc?

Test không chỉ là mã phụ trợ. Nó quyết định behavior nào được kiểm tra, điều kiện nào được chấp nhận và failure nào có thể chặn phát hành.

Một thay đổi test có thể:

- Bổ sung khả năng phát hiện defect mới.
- Làm mất assertion bảo vệ behavior cũ.
- Thay đổi expected result hoặc oracle.
- Đưa test vào hoặc ra khỏi quality gate.
- Thay đổi dữ liệu dùng chung và ảnh hưởng test khác.
- Làm thay đổi thứ tự, concurrency hoặc thời gian thực thi.
- Làm report mất thông tin cần cho triage.
- Thay đổi coverage được công bố cho một requirement.

Nếu chỉ review production code mà bỏ qua test diff, nhóm có thể merge một thay đổi làm giảm khả năng phát hiện regression mà không nhận ra.

### 1.1. Test cũng có defect

Một test có thể có bug trong setup, assertion, synchronization, cleanup hoặc dữ liệu. Ví dụ assertion luôn Pass vì so sánh hai giá trị được tính từ cùng một hàm sai; test vẫn chạy xanh nhưng không bảo vệ behavior.

### 1.2. Test change có thể thay đổi release policy

Các thay đổi annotation, tag, filter, suite membership, retry hoặc quarantine có thể ảnh hưởng trực tiếp đến gate. Reviewer phải xem test nào thực sự được discovery và chạy sau thay đổi.

### 1.3. Mục tiêu review

Review cần trả lời bốn câu hỏi:

1. Test có kiểm tra đúng behavior được cam kết không?
2. Test có phát hiện được behavior sai không?
3. Test có chạy ổn định, cô lập và tái lập được không?
4. Thay đổi có giữ đúng phạm vi và tín hiệu của test suite không?

## 2. Xác định phạm vi của pull request test

Trước khi xem từng assertion, reviewer cần hiểu toàn bộ loại file và behavior bị tác động.

### 2.1. Những thay đổi cần review

Một test PR có thể chứa:

- Test source và helper.
- Fixture, seed, dataset và test resource.
- Mock, stub, fake server và recorded interaction.
- Contract, schema và snapshot.
- Test annotation, tag, filter và suite definition.
- Build script, dependency và runner configuration.
- Timeout, retry, parallelism và sharding.
- CI workflow, report aggregation và artifact upload.
- Quarantine, disable hoặc exclusion policy.

Không chỉ đọc file có tên kết thúc bằng Test. Thay đổi build hoặc configuration có thể làm test không còn được chạy dù source test không đổi.

### 2.2. Xem diff cùng ngữ cảnh

Đọc phần code được sửa và caller/helper liên quan. Xác minh test dùng đúng API, fixture và lifecycle. Nếu helper được thay đổi, tìm các test khác dùng helper đó để hiểu phạm vi ảnh hưởng.

### 2.3. Kiểm tra thay đổi bị xóa

Dòng test bị xóa có thể đang bảo vệ một regression cũ. Reviewer cần biết lý do xóa: requirement đã bỏ, test trùng lặp, test được thay thế hay test đang bị làm yếu để qua CI.

### 2.4. Xác định test membership trước và sau

Nếu PR thay tag, filter hoặc suite, so sánh inventory test được discovery trước và sau. Một PR xanh nhưng vô tình loại một nhóm test khỏi pipeline không phải là bằng chứng chất lượng.

## 3. Liên kết test với requirement và mục đích kiểm tra

Mỗi test quan trọng cần có mục đích rõ ràng để reviewer biết expected result đến từ đâu.

### 3.1. Traceability

Một liên kết cơ bản gồm:

- Requirement ID và revision.
- Acceptance criterion hoặc business rule.
- Test ID.
- Test layer và component.
- Test data/fixture revision nếu có.
- Execution run và evidence.

Test title nên mô tả behavior; description hoặc metadata có thể chứa requirement reference. Tránh chỉ dựa vào comment không được cập nhật.

### 3.2. Một test phải có mục đích có thể giải thích

Reviewer nên có thể nói test này bảo vệ invariant nào. Nếu test có nhiều assertion cho nhiều behavior không liên quan, cân nhắc tách test để failure chỉ ra đúng vấn đề.

### 3.3. Expected phải có nguồn

Expected có thể đến từ requirement, contract, business rule, state machine, security policy hoặc invariant dữ liệu. Không lấy output của implementation hiện tại làm expected chỉ vì nó làm test Pass.

### 3.4. Requirement thay đổi

Khi requirement revision thay đổi, PR cần chỉ ra test nào update, add, keep hoặc retire và lý do. Test cũ vẫn còn hiệu lực phải được giữ; test hết hiệu lực cần được retire có lịch sử.

### 3.5. Test exploratory và test release gate

Test exploratory có thể dùng để tìm hiểu behavior chưa được chốt. Test release gate cần expected đã được phê duyệt. Reviewer cần biết loại test để đánh giá đúng mức độ cam kết.

## 4. Review thiết kế test và phạm vi kiểm tra

Test tốt tập trung vào behavior có ý nghĩa và có thể chỉ ra điều kiện thất bại.

### 4.1. Arrange, Act, Assert

Một cấu trúc dễ đọc thường có ba phần:

- Arrange: tạo trạng thái và dữ liệu cần thiết.
- Act: thực hiện một hành động chính.
- Assert: kiểm tra kết quả và side effect quan trọng.

Không nhất thiết phải dùng đúng tên này trong code, nhưng luồng kiểm tra phải rõ. Nếu setup chiếm phần lớn test và che khuất action, nên đưa setup phức tạp vào fixture có tên rõ ràng.

### 4.2. Một test, một hành vi chính

Một test có thể kiểm tra nhiều assertion cùng thuộc một invariant, nhưng tránh gom nhiều scenario độc lập vào một test. Nếu một assertion fail làm các assertion sau không chạy, report có thể che các lỗi khác.

### 4.3. Positive, negative và boundary cases

Reviewer cần xem thay đổi có bao phủ trường hợp thành công, từ chối, dữ liệu biên và state transition phù hợp không. Không phải PR nào cũng cần tất cả, nhưng thiếu case phải có lý do.

### 4.4. Kiểm tra precondition

Test phải thiết lập đúng trạng thái ban đầu. Nếu scenario yêu cầu user active nhưng fixture tạo user disabled, kết quả fail không chứng minh behavior sản phẩm.

### 4.5. Kiểm tra side effect

Với thao tác ghi, kiểm tra state cuối, số record, event, audit hoặc permission nếu đó là một phần của contract. HTTP 200 hoặc UI toast thành công không đủ chứng minh mọi side effect đúng.

## 5. Review test oracle và assertion

Assertion là nơi test chuyển behavior thành kết luận. Đây là phần reviewer cần xem kỹ nhất.

### 5.1. Assertion phải phân biệt đúng và sai

Một assertion tốt sẽ fail nếu behavior quan trọng bị thay đổi sai. Tránh assertion chỉ kiểm tra object khác null, collection không rỗng hoặc status 200 khi requirement yêu cầu nhiều điều hơn.

### 5.2. Tránh kiểm tra quá ít

Ví dụ, requirement yêu cầu order có đúng tổng tiền và một event được phát. Chỉ assert response status 201 sẽ bỏ qua sai amount hoặc thiếu event.

### 5.3. Tránh kiểm tra implementation detail

Không assert thứ tự gọi private method hoặc tên biến nội bộ nếu đó không phải contract. Refactor implementation hợp lệ không nên làm test fail.

### 5.4. So sánh đúng kiểu dữ liệu

Chú ý:

- Decimal và floating-point precision.
- Instant và timezone.
- Null, absent và default.
- Collection ordering có được contract cam kết không.
- Case sensitivity và Unicode normalization.
- Numeric unit, currency và rounding mode.

### 5.5. Assertion message hữu ích

Khi fail, message nên chỉ ra expected, actual và ngữ cảnh cần thiết. Tránh message chung như “wrong result”. Với dữ liệu nhạy cảm, message không được in secret hoặc PII.

### 5.6. Expected được tính độc lập

Nếu test đang xác minh công thức tính phí, expected cần được tính từ rule đã duyệt hoặc fixture chuẩn, không gọi lại cùng hàm production để lấy kết quả.

### 5.7. Ví dụ assertion yếu và mạnh

~~~java
@Test
void createsOrder() {
    var response = client.createOrder(validRequest());

    assertEquals(201, response.statusCode());
}
~~~

Assertion trên chỉ chứng minh server trả status 201. Nó không xác minh order được lưu đúng hoặc event được phát.

~~~java
@Test
void createsOrderWithExpectedAmountAndPublishesConfirmation() {
    var request = orderRequest("customer-42", "SKU-100", 2, 150000);

    var response = client.createOrder(request);

    assertEquals(201, response.statusCode());
    assertEquals(300000, response.body().totalAmount());
    assertEquals("CONFIRMED", response.body().status());

    var stored = orderRepository.findById(response.body().id());
    assertTrue(stored.isPresent());
    assertEquals(300000, stored.get().totalAmount());

    assertThat(eventProbe.awaitOrderConfirmed(response.body().id()))
        .isPresent();
}
~~~

Ví dụ minh họa cần điều chỉnh theo contract thực tế. Nếu event không thuộc requirement của scenario, không thêm assertion đó chỉ để làm test dài hơn.

## 6. Review test data, fixture và seed

Dữ liệu test phải thể hiện đúng điều kiện cần kiểm tra và không tạo phụ thuộc ngoài ý muốn.

### 6.1. Dữ liệu phải có nguồn gốc

Ghi fixture ID/version, seed, generator version, schema revision và namespace. Reviewer cần biết dữ liệu được tạo từ đâu và có thể tái lập bằng cách nào.

### 6.2. Tránh dữ liệu ngầm định

Helper như createDefaultUser() có thể che role, tenant, status hoặc permission. Với precondition quan trọng, truyền rõ tham số hoặc dùng builder có tên thể hiện intent.

### 6.3. Không dùng chung mutable fixture

Test không nên thay đổi một object hoặc record mà test khác cũng sử dụng. Tạo dữ liệu riêng theo test/run/attempt hoặc dùng immutable fixture.

### 6.4. Cleanup an toàn

Cleanup phải xóa đúng resource do test tạo. Không dùng query xóa rộng theo trạng thái hoặc tenant dùng chung. Xác minh cleanup chạy cả khi assertion ném exception.

### 6.5. Boundary và dữ liệu bất thường

Review null, empty, duplicate, max length, timezone, encoding, precision và dữ liệu có quan hệ phức tạp khi phù hợp với requirement.

### 6.6. Synthetic data và privacy

Không đưa credential, token, cookie hoặc dữ liệu cá nhân thật vào fixture hoặc report. Dùng synthetic hoặc dữ liệu đã được phê duyệt và redaction.

## 7. Review mock, stub và test double

Test double giúp cô lập dependency nhưng cũng có thể làm test xa rời behavior thật.

### 7.1. Mock phản ánh contract

Kiểm tra mock response, schema và error semantics có đúng contract hiện hành không. Mock lỗi thời có thể khiến unit test Pass trong khi integration test Fail.

### 7.2. Không mock chính logic cần kiểm tra

Nếu test nhằm xác minh retry policy của client, mock dependency bên ngoài là hợp lý; mock chính retry handler sẽ làm mất giá trị test.

### 7.3. Tránh over-mocking

Mock mọi collaborator có thể khiến test chỉ xác minh các lời gọi giả định thay vì behavior. Giữ integration boundary cần thiết cho mục tiêu test.

### 7.4. Kiểm tra verify interaction

Chỉ verify interaction khi số lần gọi, thứ tự hoặc side effect đó là một phần của contract. Không khóa test vào thứ tự gọi nội bộ không có ý nghĩa.

### 7.5. Contract test bổ sung

Khi mock được thay đổi, cân nhắc contract/provider verification để bảo đảm mock không tự định nghĩa một giao diện khác với provider.

## 8. Review tính deterministic và khả năng tái lập

Cùng một code, input và điều kiện tương đương nên tạo kết quả nhất quán. Nếu không, test sẽ làm giảm độ tin cậy của CI.

### 8.1. Randomness

Nếu test dùng random data, lưu seed và generator version. Không phụ thuộc vào global random state có thể thay đổi theo thứ tự chạy. Khi fail, lưu input tối thiểu để tái hiện.

### 8.2. Thời gian

Dùng clock có thể kiểm soát cho logic phụ thuộc thời gian. Tránh gọi trực tiếp system clock nhiều nơi khiến test nhạy với thời điểm chạy, timezone hoặc daylight-saving.

### 8.3. Network và dependency

Test tích hợp cần readiness, deadline và failure handling rõ. Không dùng retry vô hạn hoặc tắt TLS verification để làm test xanh.

### 8.4. Fixed sleep

Fixed sleep thường che race và làm suite chậm. Ưu tiên chờ condition quan sát được với deadline. Reviewer cần hỏi điều kiện nào được chờ và điều gì xảy ra khi deadline hết.

### 8.5. Nondeterministic ordering

Nếu API không cam kết thứ tự, test nên so sánh theo key hoặc tập hợp. Nếu ordering là requirement, assertion phải kiểm tra đúng ordering contract.

### 8.6. Tái lập failure

Một failure cần lưu commit, environment, seed, fixture, attempt và correlation ID. Reviewer nên xem PR có giữ đủ thông tin để triage khi CI fail không.

## 9. Review isolation và chạy song song

Test có thể Pass riêng lẻ nhưng fail khi chạy trong suite do shared state hoặc resource contention.

### 9.1. Shared state

Kiểm tra static field, singleton, ThreadLocal, system property, environment variable, timezone, working directory và shared database namespace.

### 9.2. Test order dependency

Test phải tự thiết lập precondition. Nếu test B chỉ Pass sau test A, setup hoặc cleanup đang thiếu. Chạy đảo thứ tự hoặc chạy riêng có thể giúp phát hiện.

### 9.3. Parallel safety

Xác minh test dùng unique identifier, namespace và resource ownership. Không dùng cùng account, file path, queue hoặc record nếu test có thể ghi đồng thời.

### 9.4. Lock và exclusive resource

Nếu test cần exclusive access, lock phải có scope và timeout rõ. Không dùng global lock để che một thiết kế test chia sẻ state không an toàn.

### 9.5. Worker/thread lifecycle

Với JUnit hoặc runner tái sử dụng thread, kiểm tra ThreadLocal và context được clear trong finally/teardown. Không giả định mỗi test luôn nhận một thread mới.

### 9.6. Kiểm tra thực tế

Với thay đổi isolation, chạy test riêng, trong suite, theo thứ tự khác và song song trên concurrency đại diện. Một lần Pass tuần tự chưa chứng minh parallel safety.

## 10. Review timeout, retry và asynchronous assertions

Thay đổi timeout/retry có thể tác động lớn tới cả độ ổn định lẫn tín hiệu failure.

### 10.1. Timeout theo contract

Timeout cần dựa trên SLA hoặc giới hạn workflow đã định nghĩa. Nếu tăng timeout, PR cần nêu evidence cho thấy behavior hợp lệ cần thêm thời gian. Không dùng timeout lớn để che performance regression.

### 10.2. Retry có giới hạn

Retry cần giới hạn attempt, backoff và tổng thời gian. Chỉ retry lỗi được xác định là retryable. Không retry assertion sai hoặc lỗi validation cố định.

### 10.3. Giữ attempt đầu

Nếu retry làm test Pass, report phải giữ first-attempt failure và thể hiện PASSED_AFTER_RETRY hoặc trạng thái tương đương. Không ghi đè failure đầu tiên thành Pass thuần túy.

### 10.4. Asynchronous condition

Observer/listener nên được đăng ký trước action có thể phát event. Chờ theo correlation ID hoặc business key và deadline, tránh nhận nhầm event của test khác.

### 10.5. Idempotency và side effect

Retry request có thể tạo side effect trùng nếu operation không idempotent. Test cần kiểm tra duplicate behavior khi đó thuộc contract.

## 11. Review cấu trúc và khả năng bảo trì

Test code cũng cần dễ đọc, dễ sửa và ít tạo chi phí thay đổi.

### 11.1. Tên test diễn đạt behavior

Tên nên cho biết điều kiện và kết quả, ví dụ appliesDiscountForEligibleCustomer hoặc rejectsExpiredToken. Tránh test1, shouldWork hoặc test theo tên method nội bộ.

### 11.2. Helper có tên thể hiện intent

Helper nên giảm lặp mà không che precondition. Một helper quá tổng quát với nhiều boolean flag khó đọc hơn các builder cụ thể.

### 11.3. Tránh abstraction quá sớm

Không tạo framework test mới chỉ để dùng một lần. Abstraction nên giải quyết duplication hoặc complexity đã quan sát được và có owner.

### 11.4. Tách test data khỏi assertion

Fixture builder có thể tạo dữ liệu, nhưng expected quan trọng cần hiện rõ trong test hoặc trong named constant có nguồn. Không để helper vừa tạo actual vừa tính expected bằng cùng logic.

### 11.5. Comment giải thích lý do

Comment nên giải thích vì sao cần một điều kiện đặc biệt, giới hạn của dependency hoặc bug đã từng xảy ra. Không lặp lại điều code đã nói rõ.

### 11.6. Giữ test độc lập với implementation detail

Ưu tiên public behavior, contract và observable state. Test không nên thất bại chỉ vì đổi tên private method hoặc sắp xếp lại helper nội bộ.

## 12. Review test architecture và đúng tầng kiểm thử

Không phải mọi behavior đều nên kiểm tra bằng end-to-end test. Reviewer cần xem test đặt ở tầng phù hợp.

| Tầng | Phạm vi | Phù hợp để kiểm tra |
|---|---|---|
| Unit | Một function/class với dependency cô lập | Business rule, boundary, branching. |
| Component | Một component cùng dependency gần | Wiring, persistence adapter, service behavior. |
| Contract | Ranh giới provider/consumer | Request/response, schema và semantics. |
| Integration | Nhiều thành phần thật | Database, broker, network và workflow giữa service. |
| End-to-end | Luồng user hoặc business hoàn chỉnh | Critical journey và cross-system behavior. |

### 12.1. Đặt test ở tầng nhanh nhất đủ tin cậy

Business rule thuần thường phù hợp với unit test. Không cần mở browser và database cho một phép tính độc lập. Nhưng không thể dùng unit test thay cho contract verification khi behavior phụ thuộc wire format.

### 12.2. Tránh chỉ có E2E coverage

E2E test có giá trị nhưng thường chậm và khó chẩn đoán. Một lỗi trong business rule nên có unit/component test giúp chỉ ra chính xác nguyên nhân.

### 12.3. Tránh chỉ có unit coverage

Unit tests không chứng minh service wiring, serialization, database transaction hoặc event delivery hoạt động đúng. Thêm test ở boundary cần thiết.

### 12.4. Test pyramid là hướng dẫn, không phải quota

Không ép tỷ lệ unit/integration/E2E cố định cho mọi module. Chọn tầng theo rủi ro, kiến trúc và khả năng quan sát behavior.

## 13. Review coverage và khả năng phát hiện regression

Coverage giúp nhận diện vùng code được thực thi nhưng không chứng minh test có assertion đủ mạnh.

### 13.1. Coverage change

Nếu PR thêm behavior mới, xem test có thực thi nhánh mới và kiểm tra kết quả tương ứng không. Nếu coverage giảm, cần giải thích phần bị loại có còn được bảo vệ ở tầng khác không.

### 13.2. Assertion coverage

Một dòng code được thực thi không đồng nghĩa output được kiểm tra. Xem assertion có bao phủ invariant và failure mode quan trọng không.

### 13.3. Mutation testing

Mutation testing thay đổi nhỏ trong code để xem test có phát hiện được không. Nếu mutation làm sai business rule mà test vẫn Pass, assertion có thể yếu hoặc test data không đi qua nhánh đó.

Mutation score là tín hiệu hỗ trợ, không phải mục tiêu duy nhất. Một mutation có thể không ảnh hưởng behavior hoặc không thể quan sát trong test phù hợp.

### 13.4. Regression linkage

Khi test được thêm để sửa defect, liên kết defect ID, reproduction và invariant được bảo vệ. Reviewer xác minh test mới fail trước khi fix nếu có thể và Pass sau khi fix.

### 13.5. Không chạy theo số lượng test

Thêm nhiều test trùng nhau không nhất thiết tăng khả năng phát hiện defect. Ưu tiên test có assertion độc lập, boundary rõ và failure message hữu ích.

## 14. Review diagnostics và evidence khi test fail

Test cần giúp người điều tra biết điều gì xảy ra khi failure xuất hiện trong CI.

### 14.1. Failure message

Message nên chỉ ra expected/actual và dữ liệu nhận diện cần thiết. Tránh log cả object lớn hoặc toàn bộ response nếu chỉ cần một field.

### 14.2. Logs và correlation

Với test phân tán, giữ run ID, test ID, attempt ID, worker, trace/correlation ID và operation ID. Đây là cơ sở nối test report với service logs.

### 14.3. Screenshot, video và trace

Chỉ thu artifact phù hợp với failure type. UI failure có thể cần screenshot/DOM/network; API failure cần request/response đã redaction; event test cần message ID và consumer trace.

### 14.4. Artifact phải được lưu bền vững

Không chỉ lưu file trong temporary workspace của runner. Upload và xác minh artifact, gắn manifest và retention phù hợp.

### 14.5. Không để diagnostics gây rò rỉ

Log và screenshot có thể chứa token, cookie, PII hoặc dữ liệu nội bộ. Review redaction và quyền truy cập trước khi lưu artifact.

## 15. Review security và quyền của test

Test code có thể truy cập dữ liệu, secret và môi trường nhạy cảm. Một thay đổi test cũng cần được kiểm tra về quyền và dữ liệu.

### 15.1. Secret handling

Không hardcode password, API key, token hoặc private key. Dùng secret injection được quản lý và không in giá trị ra report.

### 15.2. Least privilege

Test account chỉ nên có quyền cần thiết cho scenario. Không dùng admin account cho mọi test nếu requirement không yêu cầu.

### 15.3. Data privacy

Dùng synthetic/masked data và kiểm tra artifact trước khi upload. Không lưu raw production payload nếu không có policy cho phép.

### 15.4. Test environment boundary

Đảm bảo test không gọi nhầm production endpoint, gửi email thật, tạo giao dịch thật hoặc xóa dữ liệu ngoài namespace. External dependency nên được sandbox hoặc stub có kiểm soát.

### 15.5. Security tests không được âm thầm loại khỏi gate

Thay đổi tag, skip hoặc quarantine của security test cần review và approval phù hợp. Nếu coverage gap xuất hiện, phải được ghi nhận.

## 16. Review hiệu năng và chi phí của test suite

Test cần đủ nhanh để tạo feedback hữu ích nhưng không được tối ưu thời gian bằng cách bỏ assertion quan trọng.

### 16.1. Thời gian thực thi

Xem duration trước/sau, số lần gọi dependency và resource được tạo. Một test mới có thể làm toàn suite tăng thời gian đáng kể.

### 16.2. Timeout và retry budget

Tổng thời gian có thể tăng theo số attempt. Kiểm tra worst-case duration, không chỉ thời gian trung bình.

### 16.3. Resource cleanup

Đảm bảo browser, container, thread, connection, file và queue subscription được giải phóng. Leak tích lũy có thể làm test cuối suite fail.

### 16.4. Parallelism

Không tăng concurrency chỉ để rút ngắn thời gian nếu dependency không đủ capacity. Theo dõi contention và data isolation.

### 16.5. Cache và test result reuse

Cache cần key theo source, dependency, test data, config và target. Không reuse kết quả cũ khi điều kiện ảnh hưởng test đã thay đổi.

### 16.6. Chi phí diagnostics

Video và trace toàn bộ test có thể tốn storage. Có thể thu có chọn lọc theo failure hoặc risk policy, nhưng phải giữ evidence tối thiểu cần thiết.

## 17. Quy trình review pull request test

Một quy trình nhất quán giúp reviewer không bỏ sót các lớp quan trọng.

### 17.1. Người tạo PR cung cấp

- Mục tiêu thay đổi và requirement/defect link.
- Test IDs được thêm, sửa, xóa hoặc chuyển trạng thái.
- Expected result và nguồn của expected.
- Test data/fixture/mock thay đổi.
- Suite và execution target đã chạy.
- Kết quả trước/sau nếu thay đổi có tác động rộng.
- Risk, limitation và evidence.

### 17.2. Reviewer kiểm tra theo thứ tự

1. Hiểu behavior và phạm vi thay đổi.
2. Kiểm tra traceability và expected source.
3. Đọc test logic, setup và assertion.
4. Kiểm tra data, fixture, mock và cleanup.
5. Đánh giá determinism, isolation và concurrency.
6. Kiểm tra suite membership, tags và CI configuration.
7. Xem execution evidence và failure diagnostics.
8. Đánh giá security, performance và maintainability.
9. Xác nhận regression impact và approval cần thiết.

### 17.3. Phân biệt comment bắt buộc và đề xuất

Blocking comment chỉ ra rủi ro ảnh hưởng tính đúng, coverage, bảo mật hoặc độ tin cậy. Suggestion có thể cải thiện naming, style hoặc readability nhưng không nhất thiết chặn merge.

Reviewer nên nói rõ điều kiện cần sửa và evidence mong đợi để resolve comment.

### 17.4. Re-review sau khi cập nhật

Sau khi author sửa, reviewer xem lại diff mới và chạy lại checks bị ảnh hưởng. Không chỉ dựa vào phản hồi “đã sửa” nếu thay đổi có thể ảnh hưởng gate.

### 17.5. Approval theo ownership

Test owner hoặc domain owner xác nhận expected; test platform owner xem runner/framework/CI; security owner tham gia khi thay đổi security coverage. Không phải mọi PR đều cần mọi vai trò, nhưng approval phải theo rủi ro.

## 18. Quality gates cho thay đổi test trong CI/CD

CI cung cấp bằng chứng tự động cho review, nhưng không thay thế việc đọc diff và xác minh mục đích.

### 18.1. Static checks

- Compile và lint test source.
- Kiểm tra format và dependency.
- Phát hiện test bị disable hoặc tag không hợp lệ.
- Kiểm tra duplicate test ID hoặc missing requirement link khi policy yêu cầu.
- Kiểm tra secret và dữ liệu nhạy cảm trong fixture.

### 18.2. Test discovery

So sánh expected inventory với discovered inventory. Test mới phải được phát hiện; test biến mất phải có lý do. Discovery failure cần làm run BLOCKED/INCOMPLETE.

### 18.3. Targeted execution

Chạy test được thêm/sửa cùng các test dùng chung fixture/helper. Nếu thay đổi framework hoặc lifecycle, mở rộng suite phù hợp.

### 18.4. Regression execution

Chạy component, contract, integration hoặc full regression theo impact/risk. Không dùng một unit test Pass để thay bằng chứng cho mọi tầng.

### 18.5. Stability checks

Với thay đổi liên quan timing, parallelism hoặc shared state, chạy lặp lại trên worker/concurrency đại diện. Giữ first-attempt outcome và attempt history.

### 18.6. Quality gate decision

Gate cần xét test result, mandatory suite completion, missing result, environment health, artifact completeness và policy. Skipped hoặc NOT_RUN không được tính như Pass.

## 19. Ví dụ review một thay đổi test

Giả sử PR thêm test cho việc tạo order và thay đổi fixture customer.

### 19.1. Diff ban đầu

~~~java
@Test
void createOrder() {
    var customer = fixture.customer();
    var order = service.create(customer, 2);

    assertNotNull(order);
}
~~~

Reviewer nhận thấy test không nói rõ customer có quyền gì, quantity có ý nghĩa gì, expected amount là bao nhiêu và side effect nào cần tồn tại. Nếu service trả một object rỗng, test vẫn Pass.

### 19.2. Câu hỏi review

- Requirement nào yêu cầu tạo order?
- Customer fixture có trạng thái và quyền gì?
- Quantity 2 có tạo đúng hai line/unit không?
- Expected amount lấy từ business rule nào?
- Order có được persist không?
- Có event hoặc audit entry bắt buộc không?
- Test có độc lập với các fixture khác không?
- Failure có log order ID và run ID không?

### 19.3. Phiên bản test rõ hơn

~~~java
@Test
void createsOrderForActiveCustomerAndPersistsExpectedQuantity() {
    var customer = fixture.activeCustomer("customer-test-42");
    var request = new CreateOrderRequest("SKU-100", 2);

    var order = service.create(customer.id(), request);

    assertEquals(customer.id(), order.customerId());
    assertEquals("SKU-100", order.lines().get(0).sku());
    assertEquals(2, order.lines().get(0).quantity());

    var stored = orderRepository.findById(order.id());
    assertTrue(stored.isPresent());
    assertEquals(2, stored.get().lines().get(0).quantity());
}
~~~

Đây vẫn là ví dụ minh họa. Reviewer cần kiểm tra business rule thực tế, ví dụ tổng tiền, trạng thái ban đầu và event, nếu chúng thuộc requirement.

### 19.4. Kiểm tra failure trước khi fix

Nếu có thể, chạy test với implementation cố ý làm sai quantity hoặc bỏ persistence để xác nhận assertion sẽ fail. Mutation/fault injection có thể chứng minh test có khả năng phát hiện defect mà nó tuyên bố bảo vệ.

### 19.5. Xác nhận sau review

Chạy test mục tiêu, suite liên quan và kiểm tra discovery. Ghi run ID, commit, environment và artifact. Chỉ approve khi mục đích, assertion, isolation và bằng chứng phù hợp.

## 20. Checklist reviewer và quyết định approve

### 20.1. Nội dung và traceability

- [ ] PR nêu mục tiêu và phạm vi thay đổi.
- [ ] Test liên kết requirement, defect hoặc contract.
- [ ] Expected result có nguồn đáng tin cậy.
- [ ] Test title và description thể hiện behavior.
- [ ] Test bị xóa/retire có lý do và lịch sử.

### 20.2. Logic và assertion

- [ ] Preconditions được thiết lập rõ.
- [ ] Assertion kiểm tra behavior có ý nghĩa.
- [ ] Assertion có thể fail khi behavior sai.
- [ ] Expected được tính độc lập với implementation.
- [ ] Negative/boundary/side-effect cases được xem xét.
- [ ] Failure message hữu ích.

### 20.3. Data, isolation và determinism

- [ ] Fixture/seed/version được quản lý.
- [ ] Không có shared mutable state ngoài ý muốn.
- [ ] Cleanup an toàn kể cả khi test fail.
- [ ] Random/time/network có thể kiểm soát.
- [ ] Parallel execution không gây collision.
- [ ] Timeout/retry có giới hạn và lý do.

### 20.4. Maintainability và security

- [ ] Tên test/helper dễ hiểu.
- [ ] Không có abstraction không cần thiết.
- [ ] Mock bám contract.
- [ ] Secret/PII được bảo vệ.
- [ ] Test không tác động nhầm production.
- [ ] Resource được giải phóng.

### 20.5. CI và release impact

- [ ] Test discovery và inventory được xác minh.
- [ ] Suite membership/tag/filter không bị đổi ngoài ý muốn.
- [ ] Targeted và regression suites phù hợp đã chạy.
- [ ] Attempt đầu và retry history được giữ.
- [ ] Artifact/evidence có thể truy cập.
- [ ] Mandatory tests không bị disable/skip ngoài policy.
- [ ] Approval đúng owner và risk level.

### 20.6. Decision matrix

| Tình huống | Quyết định |
|---|---|
| Expected không có nguồn hoặc mâu thuẫn requirement | Request changes; cần xác nhận oracle. |
| Assertion không thể phát hiện behavior sai | Request changes; bổ sung assertion hoặc counterexample. |
| Test phụ thuộc thứ tự/shared state và gây flakiness | Request changes hoặc yêu cầu quarantine có owner và thời hạn theo policy. |
| Test bị xóa khỏi gate mà không có replacement/approval | Block merge. |
| Fixture chứa secret hoặc dữ liệu cá nhân không được phép | Block merge và xử lý dữ liệu. |
| Test rõ mục đích, assertion có giá trị, ổn định và CI evidence đầy đủ | Có thể approve. |
| Chỉ có suggestion về style, không ảnh hưởng correctness/maintainability đáng kể | Có thể approve kèm suggestion. |

## Kết luận

Review thay đổi test như thay đổi mã sản phẩm nghĩa là kiểm tra cả mục đích, tính đúng, khả năng phát hiện lỗi, độ ổn định, bảo mật và chi phí bảo trì. Reviewer cần xác minh requirement traceability, expected source, assertion strength, fixture, mock, isolation, timeout/retry, test discovery và tác động tới release gate.

CI cung cấp bằng chứng thực thi và kiểm tra tự động, còn review con người xác nhận test đang bảo vệ đúng behavior. Khi test PR có mô tả rõ, assertion độc lập, dữ liệu deterministic, evidence truy vết được và mọi thay đổi membership được kiểm soát, test suite sẽ duy trì được độ tin cậy như một phần thiết yếu của sản phẩm.
