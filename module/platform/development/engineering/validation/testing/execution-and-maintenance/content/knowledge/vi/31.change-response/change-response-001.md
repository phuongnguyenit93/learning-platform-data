# Cập nhật test khi yêu cầu thay đổi và xác minh lại kỳ vọng

Khi yêu cầu sản phẩm thay đổi, test cũ có thể trở nên lỗi thời dù code test vẫn chạy bình thường. Một assertion tiếp tục kiểm tra behavior đã bị thay thế có thể tạo false failure; ngược lại, chỉ sửa expected result để test xanh có thể vô tình che một regression hoặc làm mất quy tắc cũ vẫn cần được hỗ trợ. Vì vậy, cập nhật test phải bắt đầu từ việc hiểu thay đổi yêu cầu, xác định phạm vi ảnh hưởng và xác minh lại nguồn của expected result.

Mỗi test có một mục đích: bảo vệ một requirement, contract, business rule hoặc invariant. Khi mục đích đó thay đổi, nhóm cần quyết định test nào phải sửa, test nào cần bổ sung, test nào cần giữ để bảo vệ behavior cũ và test nào có thể retire. Quyết định phải có traceability tới requirement revision đã được phê duyệt, có review và có bằng chứng chạy lại.

Bài viết trình bày quy trình ứng phó thay đổi yêu cầu trong test suite: phân loại thay đổi, lập baseline, phân tích tác động, kiểm tra oracle, cập nhật test và test data, xử lý contract/mock/snapshot, quản lý lịch sử, xác minh regression và đưa thay đổi vào CI/CD.

## 1. Vì sao phải cập nhật test cùng với yêu cầu?

Test là một cách diễn đạt có thể thực thi của kỳ vọng đối với sản phẩm. Nếu requirement thay đổi mà test không đổi, suite có thể đánh giá sản phẩm theo một hợp đồng đã hết hiệu lực.

Có hai rủi ro đối nghịch:

- **Test lỗi thời:** sản phẩm đáp ứng yêu cầu mới nhưng test vẫn đòi behavior cũ, dẫn đến false failure.
- **Test bị nới lỏng quá mức:** người sửa thay expected để khớp implementation hiện tại mà không xác minh requirement, dẫn đến false pass.

Cập nhật test đúng cách phải bảo toàn mục đích kiểm tra và thay đổi assertion theo yêu cầu đã được xác nhận.

### 1.1. Test không phải là nguồn duy nhất của expected result

Expected result phải có căn cứ từ requirement, acceptance criteria, API/event contract, business rule, security policy hoặc invariant dữ liệu. Nếu test là nguồn duy nhất mô tả expected, nhóm khó biết test đã lỗi thời hay chưa.

### 1.2. Thay đổi requirement không đồng nghĩa mọi test liên quan đều phải sửa

Một requirement có thể được làm rõ mà behavior không đổi. Trong trường hợp đó, test hiện tại có thể vẫn đúng; chỉ cần bổ sung traceability hoặc cải thiện tên/mô tả. Ngược lại, một thay đổi nhỏ trong business rule có thể ảnh hưởng nhiều test ở các tầng khác nhau.

### 1.3. Test cần bảo vệ cả behavior mới và behavior vẫn còn hiệu lực

Khi thêm một capability, cần kiểm tra behavior mới mà không làm mất regression coverage của các behavior cũ. Khi loại bỏ behavior, cần xác định test nào retire và test nào vẫn kiểm tra compatibility hoặc migration.

## 2. Phân loại thay đổi yêu cầu

Trước khi sửa test, xác định loại thay đổi. Cùng một yêu cầu “cập nhật logic thanh toán” có thể bao gồm nhiều loại tác động khác nhau.

| Loại thay đổi | Ví dụ | Ảnh hưởng thường gặp |
|---|---|---|
| Clarification | Làm rõ cách làm tròn số tiền | Expected có thể giữ nguyên hoặc cần thêm boundary case. |
| Behavior change | Thay quy tắc tính phí | Assertion, test data và regression cần cập nhật. |
| New capability | Thêm phương thức thanh toán | Thêm test positive, negative và integration. |
| Constraint change | Thay giới hạn kích thước hoặc số lượng | Boundary, validation và error tests. |
| Contract change | Thêm field bắt buộc hoặc đổi response | Provider/consumer contract và compatibility. |
| Workflow change | Thêm bước xác nhận hoặc approval | UI, API, state transition và E2E. |
| Security/policy change | Thay quyền truy cập | Authorization matrix và negative tests. |
| Deprecation/removal | Bỏ endpoint hoặc trạng thái cũ | Sunset, migration và compatibility tests. |
| Non-functional change | Thay SLA hoặc throughput target | Performance, reliability và capacity tests. |
| Data model change | Thêm trạng thái hoặc migration | Fixture, schema, persistence và data migration tests. |

### 2.1. Clarification khác với behavior change

Clarification giải thích rõ hơn điều đã được cam kết mà không nhất thiết thay đổi behavior. Nếu requirement mới chỉ làm rõ một trường hợp biên vốn đã được ngầm quy định, test có thể cần thêm case nhưng không nhất thiết thay expected của case cũ.

Behavior change thay đổi kết quả được chấp nhận. Nó cần revision, approval và thông tin về thời điểm hiệu lực để biết build nào phải tuân theo behavior mới.

### 2.2. Tách thay đổi nghiệp vụ khỏi thay đổi kỹ thuật

Thay một implementation từ synchronous sang asynchronous không nhất thiết thay đổi kết quả nghiệp vụ, nhưng có thể thay timing, consistency window và failure behavior mà test cần xác minh. Ngược lại, thay business rule có thể không đổi API nhưng phải cập nhật expected values.

### 2.3. Xác định ngày và phạm vi hiệu lực

Ghi rõ requirement mới áp dụng từ release, tenant, region, API version hoặc feature flag nào. Nếu rollout theo giai đoạn, test phải xác minh cả trạng thái cũ và mới trong thời gian chuyển tiếp.

## 3. Quản lý baseline và revision của requirement

Một test chỉ có thể được đánh giá đúng khi biết nó đang kiểm tra revision nào.

### 3.1. Requirement baseline

Baseline là tập requirement đã được phê duyệt cho một release hoặc phạm vi sản phẩm. Nó cần có:

- Requirement ID ổn định.
- Revision/version.
- Trạng thái phê duyệt.
- Ngày hiệu lực.
- Owner hoặc người phê duyệt.
- Acceptance criteria.
- Related API/schema/policy nếu có.

Không sửa nội dung requirement cũ mà không giữ lịch sử revision. Nếu behavior thay đổi, cần xác định revision cũ và revision mới.

### 3.2. Phân biệt requirement ID và revision

Requirement ID nhận diện cùng một nhu cầu trong suốt vòng đời. Revision xác định nội dung đã được thay đổi. Test có thể tiếp tục liên kết cùng ID nhưng cần cập nhật revision mà nó xác minh.

Ví dụ: REQ-PAY-014 revision 3 thay đổi quy tắc làm tròn; revision 2 vẫn là căn cứ cho các release cũ.

### 3.3. Snapshot theo release

Mỗi release nên tham chiếu baseline requirement, contract, test suite và configuration revision được dùng để xác minh. Khi cần tái hiện một release cũ, nhóm phải biết expected lúc đó là gì.

### 3.4. Không dùng nội dung draft làm oracle phát hành

Requirement đang Draft hoặc chưa được phê duyệt có thể dùng để xây dựng test exploratory, nhưng không nên âm thầm thay expected của release gate. Cần phân biệt test đang chờ quyết định với test đã xác minh theo baseline chính thức.

## 4. Phân tích tác động từ requirement tới test suite

Thay đổi phải được truy vết theo nhiều lớp, từ requirement tới behavior, code, data và test.

### 4.1. Traceability chain

Một chuỗi truy vết hữu ích:

~~~text
Requirement ID + Revision
          |
          v
Acceptance Criteria / Business Rule
          |
          v
API / Event / UI / Data Contract
          |
          v
Component / Workflow / State Transition
          |
          v
Test Case / Test ID / Test Data
          |
          v
Execution / Evidence / Release Decision
~~~

Mỗi liên kết cần có identity và revision phù hợp. Nếu chỉ liên kết requirement với một test tổng quát, nhóm khó biết case biên nào đang thiếu.

### 4.2. Tìm test trực tiếp và gián tiếp

Tìm các test:

- Trực tiếp kiểm tra acceptance criteria đã đổi.
- Dùng cùng business rule hoặc shared utility.
- Gọi API, event hoặc workflow bị ảnh hưởng.
- Tạo hoặc đọc dữ liệu theo schema thay đổi.
- Kiểm tra negative/permission behavior liên quan.
- Dùng mock, fixture hoặc snapshot chứa expected cũ.
- Chạy trong regression suite hoặc release gate của component.

Không chỉ tìm theo tên requirement hoặc test title. Nội dung expected, fixture và contract có thể chứa quy tắc cũ dù tên test không nhắc đến.

### 4.3. Phân tích dependency closure

Nếu một rule dùng chung cho nhiều component, mở rộng sang caller, consumer và workflow phụ thuộc. Ví dụ thay timezone handling có thể ảnh hưởng billing, report, scheduling và notification dù chỉ một utility được sửa.

### 4.4. Đánh giá coverage mapping

Coverage cho biết test đã thực thi vùng code nào, nhưng không chứng minh assertion còn đúng. Kết hợp source coverage với requirement traceability, contract mapping, ownership và defect history.

### 4.5. Ghi lý do cho từng quyết định

Với mỗi test được cập nhật, thêm mới, giữ nguyên hoặc retire, ghi reason. Test không thay đổi vẫn cần có kết luận “reviewed, no update required” nếu nó nằm trong phạm vi impact analysis.

## 5. Xác minh lại expected result và test oracle

Đây là bước quan trọng nhất trước khi sửa assertion. Test oracle xác định cách biết kết quả thực tế có đúng hay không.

### 5.1. Kiểm tra nguồn expected

Với từng assertion, xác định nguồn:

- Acceptance criterion.
- Business rule hoặc công thức đã duyệt.
- API/event schema.
- Security/access policy.
- State transition model.
- Data integrity invariant.
- SLA/performance target.
- Compatibility/support policy.

Nếu không xác định được nguồn, đánh dấu cần product owner hoặc domain owner xác nhận.

### 5.2. Tách expected từ implementation

Không lấy output hiện tại của implementation làm expected chỉ để làm test xanh. Nếu implementation đã thay đổi trước khi requirement được duyệt, có nguy cơ test chỉ hợp thức hóa một regression.

Dùng ví dụ tính độc lập, bảng quyết định hoặc dữ liệu chuẩn được phê duyệt để xây expected.

### 5.3. Kiểm tra đơn vị và quy tắc tính toán

Khi requirement thay đổi về tiền, thời gian, tỷ lệ hoặc giới hạn, xác minh:

- Đơn vị và currency.
- Precision và rounding mode.
- Inclusive/exclusive boundary.
- Timezone và daylight-saving.
- Null/default semantics.
- Overflow và maximum value.
- Thứ tự áp dụng discount, tax hoặc fee.

Expected số học phải được tính rõ, không chỉ chép giá trị từ UI.

### 5.4. Xác minh negative behavior

Requirement mới có thể thay đổi điều kiện từ chối. Kiểm tra invalid input, thiếu quyền, state conflict, duplicate request, expired token và unsupported version. Không chỉ cập nhật happy path.

### 5.5. Kiểm tra behavior ngoài phạm vi thay đổi

Xác định invariant vẫn phải đúng sau thay đổi. Ví dụ thêm phương thức thanh toán không được làm hỏng idempotency, audit trail, refund hoặc authorization của phương thức cũ.

### 5.6. Xử lý bất đồng về expected

Nếu requirement, design và implementation mâu thuẫn, không tự chọn một nguồn theo cảm tính. Ghi câu hỏi, impact và test đang bị block; yêu cầu owner có thẩm quyền xác nhận expected trước khi merge test update.

## 6. Quyết định sửa, thêm, giữ hay retire test

Không phải thay đổi nào cũng dẫn đến sửa một assertion hiện có. Cần phân loại hành động trên từng test.

| Quyết định | Khi dùng | Hành động |
|---|---|---|
| Update | Test vẫn kiểm tra cùng behavior nhưng expected hoặc precondition đổi. | Sửa assertion/data/step và liên kết revision mới. |
| Add | Requirement mới tạo behavior hoặc boundary chưa được kiểm tra. | Thêm test mới với identity và traceability. |
| Keep | Test vẫn phù hợp với requirement hiện hành. | Giữ nguyên và ghi kết quả review. |
| Split | Một test đang kiểm tra nhiều behavior khác nhau. | Tách thành các test độc lập, rõ mục đích. |
| Merge | Nhiều test trùng lặp mà không tăng coverage có ý nghĩa. | Gộp có kiểm soát, giữ traceability. |
| Retire | Behavior không còn được hỗ trợ và không cần kiểm tra migration/compatibility. | Ngừng lên lịch, giữ lịch sử và lý do. |
| Replace | Cách kiểm tra cũ không còn phù hợp. | Tạo test mới, xác minh tương đương hoặc coverage tốt hơn. |

### 6.1. Không xóa lịch sử test cũ

Nếu test bị retire, giữ test ID hoặc tombstone record, requirement revision cũ và lý do. Điều này giúp hiểu kết quả release cũ và tránh vô tình tạo lại test đã bị thay thế.

### 6.2. Không đổi tên để che một thay đổi mục đích

Nếu test chuyển từ kiểm tra behavior A sang behavior B, nên tạo test identity mới hoặc tách test. Đổi title nhưng giữ ID có thể làm lịch sử trend bị hiểu sai.

### 6.3. Tránh sửa hàng loạt expected bằng search-and-replace

Một rule mới có thể áp dụng cho một subset theo tenant, version hoặc feature flag. Thay toàn bộ expected cùng một giá trị có thể làm hỏng các scenario không thuộc phạm vi.

### 6.4. Bổ sung test khi requirement thiếu case

Nếu thay đổi làm lộ ra một vùng chưa được test, tạo test mới thay vì chỉ sửa case cũ. Bao phủ positive, negative, boundary, transition và compatibility tùy behavior.

## 7. Cập nhật test case và acceptance criteria

Test case cần phản ánh requirement mới bằng các bước và kết quả quan sát được.

### 7.1. Preconditions

Cập nhật account role, tenant, feature flag, data state, API version và environment condition nếu requirement thay đổi các điều kiện đó.

### 7.2. Steps

Thêm hoặc bỏ thao tác theo workflow mới. Nếu có approval step, retry, confirmation hoặc asynchronous wait, mô tả đúng thứ tự và trigger.

### 7.3. Expected result

Cập nhật expected cho từng checkpoint, không chỉ kết quả cuối. Với workflow nhiều bước, kiểm tra state transition và side effect tại các boundary quan trọng.

### 7.4. Boundary và equivalence classes

Từ requirement mới, xác định lại:

- Giá trị tối thiểu/tối đa.
- Ngay dưới, tại và ngay trên boundary.
- Giá trị rỗng/null/omitted.
- Format và encoding.
- Role/permission combinations.
- State trước/sau transition.
- Duplicate và concurrent operation.

### 7.5. Test độc lập và rõ mục đích

Một test nên kiểm tra một behavior hoặc một invariant chính. Nếu một test chứa nhiều assertion cho nhiều requirement, khi requirement thay đổi sẽ khó xác định phần nào còn hiệu lực.

### 7.6. Test title và documentation

Tên test nên mô tả behavior đang được xác minh, không chỉ implementation detail. Cập nhật comment, test description và test data builder để không còn thuật ngữ hoặc giả định cũ.

## 8. Cập nhật fixture, seed và test data

Expected mới thường yêu cầu dữ liệu đầu vào mới. Nếu fixture không thay đổi, test có thể không thực sự đi qua behavior mới.

### 8.1. Fixture phải biểu diễn đúng precondition

Cập nhật trạng thái record, quan hệ, field bắt buộc, enum và dữ liệu biên. Xác minh fixture setup sau khi tạo để test không tiếp tục chạy với dữ liệu cũ ngoài ý muốn.

### 8.2. Version hóa test data

Ghi fixture version, generator version, schema revision và seed. Không tái sử dụng dataset đã được tạo theo schema cũ mà không có migration hoặc compatibility check.

### 8.3. Không thay đổi shared fixture tùy tiện

Một fixture dùng chung có thể được nhiều test phụ thuộc. Nếu thay field/default, kiểm tra mọi consumer và cân nhắc tạo fixture version mới thay vì sửa in-place.

### 8.4. Synthetic và masked data

Dùng dữ liệu tổng hợp hoặc đã được phê duyệt. Khi thay business rule, không lấy dữ liệu production chứa PII để tính expected hoặc làm test fixture nếu không có policy cho phép.

### 8.5. Kiểm tra migration và dữ liệu cũ

Nếu requirement mới thay data model, test migration từ trạng thái cũ và behavior của app cũ/mới trong rollout window. Kiểm tra backfill, default, nullability và rollback/forward-fix theo policy.

## 9. Cập nhật mock, stub và service virtualization

Mock có thể khiến test tiếp tục phản ánh contract cũ sau khi provider đã đổi.

### 9.1. Tìm mock theo contract

Tìm mock response, stub mapping, WireMock fixture, fake service và recorded interaction có chứa field hoặc status cũ. Cập nhật chúng cùng contract revision.

### 9.2. Mock không được tự định nghĩa behavior

Mock phải bám theo contract hoặc test scenario được phê duyệt. Nếu mock và provider implementation khác nhau, test unit có thể Pass trong khi integration fail.

### 9.3. Dùng contract test để kiểm tra đồng bộ

Khi API hoặc event contract đổi, chạy consumer contract test và provider verification. Cập nhật mock từ contract artifact hoặc generator khi công cụ hỗ trợ.

### 9.4. Không xóa failure behavior khỏi mock

Nếu requirement mới thêm error state, timeout hoặc conflict response, bổ sung test cho behavior đó. Một mock chỉ trả success sẽ không bảo vệ xử lý lỗi.

## 10. Cập nhật API, event và schema contract

Thay đổi requirement có thể làm thay đổi giao diện giữa producer và consumer.

### 10.1. API request/response

Kiểm tra required/optional field, nullability, type, enum, status code, error format, pagination và header. Xác định provider-first và consumer-first compatibility nếu rollout có thể lệch phiên bản.

### 10.2. Event schema

Kiểm tra event name, schema version, default, ordering, duplicate delivery và replay. Consumer mới có thể cần đọc event cũ; consumer cũ có thể gặp event mới trong thời gian triển khai song song.

### 10.3. Contract revision

Mỗi contract artifact cần version/checksum và liên kết tới source commit. Provider verification phải xác nhận đúng contract revision mà consumer đang sử dụng.

### 10.4. Consumer inventory

Trước khi bỏ field hoặc endpoint, xác định consumer còn được hỗ trợ. Không retire contract test chỉ vì một consumer không xuất hiện trong một lần chạy.

### 10.5. Error semantics

Requirement có thể thay đổi cách xử lý invalid request hoặc conflict. Test cần xác minh cả status, error code, message contract và side effect. Không chỉ assert response body.

## 11. Cập nhật UI, snapshot và visual assertions

UI test thường chứa nhiều expected presentation có thể lỗi thời khi design hoặc workflow thay đổi.

### 11.1. Locator và accessibility

Khi đổi label, role hoặc navigation, cập nhật locator theo accessible name và semantics mới. Tránh chuyển sang selector nội bộ khó bảo trì chỉ để làm test xanh.

### 11.2. Snapshot tests

Snapshot mới chỉ nên được chấp nhận sau khi review diff và xác minh thay đổi đúng theo requirement/design. Không auto-update toàn bộ snapshot mà không xem nội dung khác biệt.

### 11.3. Visual regression

Xác định viewport, browser, font, locale và rendering baseline. Nếu thay đổi design có chủ đích, tạo baseline revision mới; giữ artifact cũ để so sánh lịch sử.

### 11.4. Accessibility behavior

Nếu requirement thay đổi label, focus order, keyboard interaction hoặc validation message, cập nhật cả functional và accessibility assertions. Không coi ảnh chụp màn hình là bằng chứng đủ cho keyboard/screen-reader behavior.

## 12. Cập nhật test cho asynchronous và time-dependent behavior

Thay đổi workflow hoặc SLA có thể làm test bất đồng bộ cần kỳ vọng mới.

### 12.1. Eventual consistency window

Nếu requirement thay đổi thời gian phản ánh dữ liệu, cập nhật deadline theo SLA được duyệt. Dùng polling theo condition và deadline; tránh fixed sleep chỉ để test pass.

### 12.2. Event ordering và duplicate

Nếu thứ tự event thay đổi hoặc delivery semantics được điều chỉnh, test cần xác minh invariant theo aggregate/partition và idempotency. Không giả định global ordering nếu contract không cam kết.

### 12.3. Retry và timeout policy

Cập nhật timeout, retryable error, backoff và maximum attempt theo policy mới. Kiểm tra side effect khi response bị mất sau commit hoặc khi request được gửi lại.

### 12.4. Clock và timezone

Dùng fake clock hoặc fixed clock cho logic thời gian. Cập nhật timezone, daylight-saving, date boundary và expiration behavior khi requirement thay đổi.

### 12.5. Không biến timeout lớn thành cách sửa mặc định

Nếu test timeout vì behavior mới cần thời gian dài hơn, xác minh SLA trước khi tăng timeout. Nếu product đang chậm ngoài SLA, đó có thể là defect performance thay vì test cần nới lỏng.

## 13. Cập nhật test security, authorization và non-functional

Thay đổi yêu cầu không chỉ liên quan functional output.

### 13.1. Authorization matrix

Nếu role hoặc permission thay đổi, cập nhật ma trận role-resource-action, cả allow và deny cases. Kiểm tra tenant boundary và object ownership.

### 13.2. Authentication và session

Cập nhật token lifetime, refresh, MFA, session expiry hoặc authentication flow theo policy. Giữ test negative và replay protection nếu còn thuộc yêu cầu.

### 13.3. Privacy và audit

Nếu requirement mới về dữ liệu cá nhân hoặc audit, kiểm tra data minimization, redaction, retention, access log và export. Expected phải dựa trên policy được phê duyệt.

### 13.4. Performance và reliability

Khi SLA hoặc throughput target thay đổi, cập nhật workload model, percentile, error budget và environment. Không chỉ sửa threshold; cần xác minh measurement method và baseline.

### 13.5. Compatibility và support window

Khi version support thay đổi, cập nhật matrix provider/consumer/runtime và test migration. Test cho version hết hỗ trợ có thể retire khỏi release gate nhưng vẫn cần giữ cho migration hoặc audit nếu policy yêu cầu.

## 14. Version hóa test suite và giữ lịch sử

Test suite cũng cần có revision để kết quả cũ có thể được giải thích.

### 14.1. Test revision

Ghi test suite revision, source commit và test data version. Khi assertion thay đổi, có thể so sánh kết quả trước/sau và biết test nào đã thay đổi.

### 14.2. Lưu lịch sử expected

Không ghi đè kết quả cũ bằng expected mới. Report của release cũ phải tiếp tục gắn với requirement revision cũ. Release mới dùng baseline mới.

### 14.3. Test ID ổn định

Giữ test ID khi mục đích và invariant vẫn giống nhau. Tạo ID mới khi test chuyển sang behavior khác, được split hoặc thay bằng một test có ý nghĩa khác.

### 14.4. Retired test

Lưu trạng thái retired, lý do, ngày hiệu lực và test thay thế nếu có. Không xóa test lịch sử nếu nó cần để tái hiện release cũ hoặc phục vụ audit.

### 14.5. Manifest cho mỗi run

Manifest nên chứa requirement baseline, test suite revision, test data revision, contract revision, build digest và environment. Đây là cơ sở để tái lập kết quả sau này.

## 15. Review và phê duyệt thay đổi test

Test update cần được review như một thay đổi kỹ thuật có thể làm thay đổi quality gate.

### 15.1. Review checklist

Reviewer cần xác minh:

- Requirement mới có trạng thái approved không?
- Expected có nguồn rõ ràng không?
- Test có đang kiểm tra đúng behavior không?
- Có test negative và boundary phù hợp không?
- Test data/fixture có phản ánh precondition không?
- Mock/contract/snapshot đã đồng bộ chưa?
- Test cũ nào cần giữ hoặc retire?
- Regression impact đã được đánh giá chưa?
- Traceability và ownership đã cập nhật chưa?

### 15.2. Tách người sửa và người xác nhận expected

Với business rule quan trọng, người sửa test không nên tự quyết định expected nếu requirement chưa rõ. Domain owner hoặc product owner cần xác nhận.

### 15.3. Review thay đổi baseline

Nếu update làm thay đổi release gate hoặc bỏ coverage, cần reviewer có quyền phê duyệt policy. Thay đổi test tag có thể ảnh hưởng quyết định release nên cần được review tương tự code.

### 15.4. Ghi quyết định

Lưu requirement revision, test IDs affected, decision update/add/keep/retire và approver. Khi audit hoặc defect xuất hiện, nhóm có thể giải thích vì sao test thay đổi.

## 16. Xác minh test sau khi cập nhật

Một test đã compile và chạy Pass chưa đủ chứng minh update đúng.

### 16.1. Kiểm tra test logic

Xác minh assertion mới thực sự phân biệt behavior đúng và sai. Thử một counterexample hoặc mutation có thể làm test fail để kiểm tra assertion có đủ nhạy hay không.

### 16.2. Chạy test mục tiêu

Chạy các test vừa sửa/thêm trên build và fixture đúng. Kiểm tra setup, teardown, output và evidence.

### 16.3. Chạy regression liên quan

Chạy dependency closure, contract, integration và workflow tests. Mở rộng theo change risk và support matrix.

### 16.4. Chạy negative và boundary cases

Kiểm tra các trường hợp mà requirement mới có thể làm thay đổi validation, default, authorization hoặc state transition. Không chỉ chạy happy path.

### 16.5. So sánh trước và sau

Xác định test nào đổi outcome do requirement mới, test nào đổi vì regression và test nào không còn được phát hiện. Unexpected outcome change cần điều tra.

### 16.6. Kiểm tra discovery và inventory

Nếu framework hoặc annotation thay đổi, đối chiếu expected test inventory với discovered/executed test. Test mới phải được phát hiện; test cũ không được biến mất ngoài ý muốn.

### 16.7. Kiểm tra stability và parallelism

Nếu fixture, lifecycle hoặc shared state thay đổi, chạy cả tuần tự và song song. Giữ first-attempt outcome và artifact để phát hiện flakiness mới.

## 17. Đưa test update vào CI/CD và release workflow

CI cần biết requirement revision nào được kiểm tra và test nào còn chờ cập nhật.

### 17.1. Change manifest

Một manifest minh họa:

~~~yaml
changeId: REQ-CHANGE-2026-042
requirement:
  id: REQ-PAY-014
  fromRevision: 2
  toRevision: 3
  approval: approved
testImpact:
  update:
    - payment.fee.rounding
  add:
    - payment.fee.half-cent-boundary
  keep:
    - payment.refund.original-amount
  retire: []
validation:
  contractSuite: payment-api-contract
  regressionSuite: payment-component-regression
  requiredEnvironment: integration
~~~

Manifest thực tế cần có source commit, test suite revision, data revision và owner. Ví dụ trên chỉ minh họa cấu trúc.

### 17.2. PR gate

PR cần chứng minh test thay đổi có traceability, expected đã được review, suite liên quan chạy đạt và không có test discovery gap. Với requirement chưa approved, có thể giữ test ở trạng thái draft/non-blocking theo policy.

### 17.3. Merge và nightly

Sau merge, chạy component/integration regression và scheduled broad suite nếu thay đổi có dependency rộng. Nightly giúp phát hiện tương tác không được bao phủ bởi selective impact map.

### 17.4. Release gate

Release gate phải xác nhận các requirement trong release baseline có test evidence phù hợp hoặc risk acceptance được phê duyệt. Không chỉ dựa vào số test Pass tổng cộng.

### 17.5. Rollout theo giai đoạn

Nếu requirement mới được bật qua feature flag, test cả trạng thái flag off/on và rollout cohort cần thiết. Theo dõi version cũ/mới trong thời gian triển khai song song.

## 18. Ví dụ xuyên suốt: thay đổi quy tắc làm tròn phí

Giả sử requirement cũ tính phí bằng cách làm tròn xuống đến đơn vị đồng. Requirement mới yêu cầu làm tròn HALF_UP ở hai chữ số thập phân cho từng dòng phí trước khi cộng tổng.

### 18.1. Xác định thay đổi

- Requirement: REQ-PAY-014 revision 2 sang revision 3.
- Behavior: rounding mode và vị trí áp dụng rounding thay đổi.
- Affected component: fee calculation, invoice, refund và report.
- Data: amount có phần thập phân và nhiều dòng phí.
- Contract: response amount precision có thể thay đổi.

### 18.2. Phân tích test hiện có

- Test fee calculation dùng expected cũ.
- Test invoice kiểm tra tổng amount.
- Test refund kiểm tra số tiền hoàn.
- Test report export định dạng amount.
- API contract kiểm tra scale và type.
- Fixture chỉ có số tiền nguyên nên chưa kiểm tra boundary.

### 18.3. Quyết định cập nhật

- Update test tính phí để dùng expected theo revision 3.
- Add test cho giá trị đúng nửa đơn vị ở boundary.
- Add test nhiều dòng để xác minh làm tròn từng dòng trước khi cộng.
- Keep refund test nếu rule refund vẫn dùng captured amount.
- Update API contract nếu precision/format cam kết thay đổi.
- Update fixture generator để tạo decimal inputs.
- Review report export vì format có thể bị ảnh hưởng.

### 18.4. Tính expected độc lập

Ví dụ hai dòng phí lần lượt là 10,125 và 10,125. Theo quy tắc mới, mỗi dòng được làm tròn HALF_UP đến hai chữ số thành 10,13; tổng là 20,26. Không lấy kết quả của implementation để làm expected.

### 18.5. Xác minh

- Chạy unit/component tests của fee calculator.
- Chạy invoice/refund/report integration tests.
- Verify API contract và serialized precision.
- Chạy boundary, negative và multi-line cases.
- Kiểm tra dữ liệu cũ và release compatibility nếu cần.
- Ghi requirement revision, test revision và evidence vào run manifest.

Nếu implementation cho tổng 20,25, test phải Fail theo rule mới. Chỉ sửa expected thành 20,25 khi domain owner xác nhận requirement thực tế là làm tròn sau khi cộng, và revision được cập nhật tương ứng.

## 19. Checklist ứng phó thay đổi yêu cầu

### 19.1. Trước khi sửa test

- [ ] Requirement ID và revision mới được xác định.
- [ ] Thay đổi đã được phê duyệt hoặc có trạng thái rõ.
- [ ] Ngày hiệu lực và phạm vi rollout được ghi.
- [ ] Acceptance criteria và expected source đã được xác nhận.
- [ ] Test liên quan trực tiếp/gián tiếp đã được tìm.
- [ ] Contract, schema, config và fixture được xem xét.
- [ ] Các invariant cũ vẫn còn hiệu lực đã được liệt kê.

### 19.2. Khi cập nhật test

- [ ] Quyết định update/add/keep/split/merge/retire được ghi.
- [ ] Preconditions, steps và expected được cập nhật.
- [ ] Negative và boundary cases được xem xét.
- [ ] Fixture, seed và generator phù hợp.
- [ ] Mock, stub, contract và snapshot được đồng bộ.
- [ ] Test ID và requirement traceability được giữ đúng.
- [ ] Không sửa expected chỉ để khớp implementation.
- [ ] Không xóa lịch sử test cũ.

### 19.3. Sau khi cập nhật

- [ ] Test mục tiêu được discovery và thực thi.
- [ ] Assertion có khả năng bắt counterexample.
- [ ] Regression suite theo impact/risk đã chạy.
- [ ] Contract/compatibility và integration được xác minh.
- [ ] Parallelism và test isolation được kiểm tra khi liên quan.
- [ ] Manifest ghi requirement/test/data/environment revision.
- [ ] Review và approval hoàn tất.
- [ ] Release gate phản ánh đúng baseline mới.

## Kết luận

Ứng phó thay đổi yêu cầu trong test suite cần bắt đầu từ requirement revision và phạm vi hiệu lực, sau đó truy vết tới acceptance criteria, contract, component, fixture và test. Expected result phải được xác minh từ nguồn có thẩm quyền và tính độc lập với implementation. Từng test cần được quyết định rõ là update, add, keep, split, replace hay retire; lịch sử và traceability phải được bảo toàn.

Sau khi cập nhật, nhóm cần xác minh assertion, test data, mock, contract, boundary cases và regression liên quan. Run manifest phải ghi đúng requirement baseline, test revision, data revision và environment để kết quả có thể tái lập. Khi quy trình này được tích hợp vào review và CI/CD, test suite tiếp tục phản ánh behavior được cam kết, phát hiện regression do thay đổi và giữ bằng chứng rõ ràng cho từng release.
