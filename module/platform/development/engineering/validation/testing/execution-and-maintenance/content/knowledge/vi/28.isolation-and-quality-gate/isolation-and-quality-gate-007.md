# Quản lý ngoại lệ theo thời hạn và phạm vi cụ thể

Trong một pipeline kiểm thử, đôi khi một quality gate không thể đáp ứng ngay vì có test flaky đã được xác nhận, dependency dùng chung đang gián đoạn, một defect đã biết chưa thể sửa trong release hiện tại hoặc dữ liệu kiểm thử chưa được chuyển đổi xong. Nhóm có thể cần cho phép pipeline tiếp tục trong một khoảng thời gian, nhưng quyết định đó phải có giới hạn rõ ràng và có thể kiểm tra lại.

**Ngoại lệ (exception/waiver)** là quyết định có chủ đích cho phép một điều kiện cụ thể vượt qua hoặc được xử lý khác với quality gate thông thường. Ngoại lệ không làm cho test pass, không xóa failure khỏi lịch sử và không chứng minh rủi ro đã biến mất. Nó chỉ ghi nhận rằng người có thẩm quyền chấp nhận một rủi ro xác định trong một phạm vi và thời hạn xác định, kèm biện pháp kiểm soát bù.

Quản lý ngoại lệ tốt cần trả lời được: điều gì được miễn, vì sao, ai chấp thuận, áp dụng ở đâu, bắt đầu và kết thúc khi nào, rủi ro còn lại là gì, biện pháp bù nào đang hoạt động và bằng chứng nào cho thấy ngoại lệ đã được gỡ bỏ.

## 1. Ngoại lệ trong quality gate là gì?

Quality gate là tập điều kiện quyết định một thay đổi có được tiếp tục qua một giai đoạn hay không. Điều kiện có thể bao gồm:
- Test bắt buộc phải pass.
- Không có defect vượt ngưỡng severity.
- Coverage hoặc mutation score đạt ngưỡng đã định.
- Không có test bị skip ngoài danh sách được phê duyệt.
- Security, performance hoặc compatibility check đạt yêu cầu.
- Artifact, evidence và test report đầy đủ.
- Các kiểm tra môi trường và dữ liệu đã hoàn tất.

Ngoại lệ là một quyết định có kiểm soát khi một điều kiện cụ thể chưa đạt nhưng nhóm có lý do để cho phép tiếp tục. Ví dụ, một test UI đã được xác nhận flaky do race trong fixture có thể được quarantine tạm thời trong khi nhóm sửa test. Pipeline vẫn phải báo trạng thái test đó là flaky/quarantined và tiếp tục chạy những kiểm tra thay thế cần thiết.

Ngoại lệ không phải là:
- Chuyển một failure thành pass giả.
- Xóa test hoặc report để pipeline xanh.
- Tắt toàn bộ quality gate vì một test không ổn định.
- Dùng retry không giới hạn để che first-attempt failure.
- Bỏ qua một defect mà không có người chấp nhận rủi ro.
- Tạo một danh sách miễn trừ không có ngày hết hạn.

### 1.1. Phân biệt các cơ chế thường gặp

| Cơ chế | Ý nghĩa | Cách hiển thị kết quả |
|---|---|---|
| Quarantine | Cô lập test chưa đáng tin cậy khỏi quyết định pass/fail chính trong thời gian xử lý | Test vẫn được chạy hoặc theo dõi riêng; trạng thái là quarantined |
| Waiver/exception | Cho phép một quality gate cụ thể không chặn trong phạm vi được duyệt | Gate ghi waived/exception cùng ID và lý do |
| Skip | Không thực thi test hoặc check | Ghi skipped và lý do; không tính là pass |
| Allow failure | Cho phép job/test fail mà không làm pipeline thất bại | Failure vẫn hiển thị riêng; cần giới hạn scope |
| Baseline suppression | Không báo lại finding đã được chấp nhận trong baseline | Finding vẫn được lưu và theo dõi |
| Retry | Thực hiện lại test/thao tác theo chính sách | Phải giữ first-attempt result và mọi attempt sau |

Các cơ chế trên không thay thế lẫn nhau. Quarantine phù hợp với test cần tách khỏi gate trong lúc điều tra; waiver là quyết định chấp nhận một điều kiện không đạt; skip là không chạy; retry là chạy lại. Chọn sai cơ chế sẽ làm sai lệch tín hiệu chất lượng.

## 2. Khi nào có thể xem xét một ngoại lệ?

Ngoại lệ chỉ nên được xem xét khi nhóm có bằng chứng về tình trạng cụ thể và đã cân nhắc phương án xử lý. Các trường hợp thường gặp:

- Test flaky đã được xác nhận, có failure history và issue sửa chữa.
- Dependency test bị gián đoạn ngoài phạm vi kiểm soát của thay đổi đang đánh giá.
- Một defect đã biết được chấp nhận tạm thời cho release có phạm vi sử dụng giới hạn.
- Một kiểm tra không thể chạy trong môi trường hiện tại nhưng có phương án kiểm chứng bù ở môi trường khác.
- Migration hoặc chuyển đổi test data đang diễn ra theo kế hoạch có thời hạn.
- Một ngưỡng đo lường cần điều chỉnh tạm thời sau khi có thay đổi baseline được giải thích.
- Một test không còn phù hợp với behavior mới, nhưng test thay thế chưa hoàn tất và có kế hoạch chuyển đổi rõ ràng.

Mỗi trường hợp phải chứng minh rằng ngoại lệ có phạm vi hẹp, có người chịu trách nhiệm và có cách theo dõi. Nếu nguyên nhân chưa rõ, nhóm nên giữ gate ở trạng thái fail hoặc inconclusive và tiếp tục điều tra, thay vì cấp waiver rộng dựa trên phỏng đoán.

### 2.1. Trường hợp không nên miễn trừ

Một số điều kiện cần được xem là non-waivable theo chính sách của tổ chức, ví dụ:
- Lỗi có nguy cơ làm lộ dữ liệu, credential hoặc secret.
- Lỗi authorization có thể cho phép truy cập trái phép.
- Mất hoặc hỏng dữ liệu có tính không thể khôi phục.
- Vi phạm yêu cầu pháp lý, hợp đồng hoặc kiểm soát bắt buộc.
- Test hoặc scan bắt buộc theo chính sách release không có cơ chế thay thế được phê duyệt.
- Không có người chịu trách nhiệm hoặc không xác định được phạm vi ảnh hưởng.

Danh sách non-waivable phải do tổ chức xác định theo yêu cầu sản phẩm và nghĩa vụ kiểm soát. Người thực hiện pipeline không tự ý biến một điều kiện bắt buộc thành ngoại lệ chỉ để hoàn thành build.

## 3. Xác định phạm vi ngoại lệ thật cụ thể

Phạm vi là phần quan trọng nhất để tránh một waiver nhỏ trở thành quyền bỏ qua gate cho nhiều thay đổi khác. Một ngoại lệ nên xác định ít nhất:

- **Đối tượng:** test ID, test class/method, rule, finding, job hoặc gate cụ thể.
- **Phạm vi source:** repository, module, path hoặc component.
- **Phạm vi pipeline:** workflow/job/stage và loại trigger được áp dụng.
- **Phạm vi nhánh/release:** branch, pull request hoặc release train cụ thể.
- **Môi trường:** local, CI, staging hoặc một test environment được chỉ định.
- **Điều kiện kích hoạt:** failure signature, rule ID, threshold hoặc dependency condition.
- **Điều kiện loại trừ:** trường hợp nào vẫn phải fail gate.
- **Thời hạn:** ngày giờ bắt đầu và hết hạn.
- **Giới hạn sử dụng:** số lần chạy, số build hoặc release được phép áp dụng nếu phù hợp.

Không nên viết scope chung chung như “bỏ qua test UI”, “miễn flaky tests” hoặc “allow failure cho module”. Hãy chỉ rõ test nào, failure signature nào, pipeline nào và loại branch nào.

### 3.1. Ví dụ scope hẹp và scope quá rộng

| Mô tả | Đánh giá | Lý do |
|---|---|---|
| Quarantine test ID UI-CHK-142 khi gặp timeout ở browser action cụ thể, chỉ trong CI staging | Có thể xem xét | Test và điều kiện được định danh |
| Waive toàn bộ test UI của repository trong một tháng | Quá rộng | Có thể che nhiều regression không liên quan |
| Cho phép finding RULE-321 trong module billing trên release branch R-42 đến ngày đã định | Có thể xem xét | Finding, module, branch và hạn rõ |
| Bỏ qua mọi lỗi coverage dưới 80% | Quá rộng | Không chỉ rõ module, thay đổi hoặc lý do |
| Cho phép một job integration không chặn merge khi sandbox payment trả HTTP 503, đồng thời chạy contract test thay thế | Có thể xem xét | Điều kiện, phạm vi và biện pháp bù được nêu |
| Bỏ qua mọi failure do hạ tầng | Quá rộng | Không có định nghĩa failure hạ tầng và có thể che lỗi sản phẩm |

Nếu công cụ quality gate chỉ hỗ trợ scope rộng hơn nhu cầu, không nên âm thầm dùng scope rộng. Cần thu hẹp bằng filter, rule cụ thể hoặc cơ chế xử lý thủ công có audit trail; nếu không thể bảo đảm giới hạn, ngoại lệ chưa đủ điều kiện.

## 4. Thiết lập thời hạn và điều kiện hết hạn

Mọi ngoại lệ phải có thời điểm bắt đầu và hết hạn. Thời hạn được chọn theo thời gian cần thiết để sửa, xác minh và triển khai biện pháp thay thế, không phải theo sự tiện lợi của người tạo waiver.

Một record cần có:
- Ngày giờ tạo và người tạo.
- Ngày giờ bắt đầu hiệu lực.
- Ngày giờ hết hạn theo múi giờ thống nhất, ưu tiên lưu UTC.
- Thời gian còn lại và trạng thái hiện tại.
- Điều kiện kết thúc sớm.
- Quy tắc khi hết hạn mà chưa có fix.
- Người hoặc nhóm chịu trách nhiệm theo dõi trước ngày hết hạn.

Ngoại lệ nên có thời hạn ngắn nhất hợp lý. Nếu chưa thể sửa trong thời hạn đó, người sở hữu phải đánh giá lại bằng chứng, rủi ro và biện pháp bù rồi xin phê duyệt mới. Không tự động gia hạn chỉ vì ticket vẫn mở.

### 4.1. Các trạng thái vòng đời

Một vòng đời phổ biến:

```mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Approved
    Requested --> Rejected
    Approved --> Active
    Active --> Remediated
    Active --> Expired
    Active --> Revoked
    Expired --> Requested: xin ngoại lệ mới
    Revoked --> Requested: đánh giá lại
    Remediated --> Verified
    Verified --> Closed
    Rejected --> Closed
    Closed --> [*]
```

Ý nghĩa:
- **Requested:** đã gửi yêu cầu, chưa có hiệu lực.
- **Approved:** đã được người có thẩm quyền chấp thuận.
- **Active:** ngoại lệ đang được áp dụng trong đúng scope và thời hạn.
- **Remediated:** đã triển khai thay đổi để xử lý nguyên nhân.
- **Verified:** đã chạy kiểm chứng và bằng chứng đạt tiêu chí.
- **Expired:** hết hạn; gate trở lại chính sách mặc định.
- **Revoked:** bị thu hồi sớm do rủi ro thay đổi hoặc scope không còn hợp lệ.
- **Rejected:** yêu cầu không được chấp thuận.
- **Closed:** hồ sơ đã kết thúc và được lưu audit.

Trạng thái Approved không có nghĩa waiver có hiệu lực vô thời hạn. Hệ thống cần kiểm tra thời hạn và scope khi đánh giá từng pipeline run.

### 4.2. Hành vi khi hết hạn

Khi hết hạn, mặc định gate phải quay về chính sách thông thường. Nếu test vẫn fail, pipeline phải thể hiện failure hoặc trạng thái block theo rule gốc. Không để waiver cũ tiếp tục áp dụng vì một job chưa refresh cấu hình.

Nếu pipeline đang chạy đúng thời điểm hết hạn, tổ chức cần định nghĩa rõ thời điểm đánh giá: lúc job bắt đầu, lúc gate được tính hay lúc release được duyệt. Quy tắc phải nhất quán và được ghi trong audit log.

## 5. Lý do, bằng chứng và chấp nhận rủi ro

Một yêu cầu waiver cần mô tả:
1. Điều kiện gate hiện tại và kết quả thực tế.
2. Failure signature hoặc finding ID.
3. Ảnh hưởng tới sản phẩm, người dùng và release.
4. Nguyên nhân đã xác nhận hoặc giả thuyết đang điều tra.
5. Lý do chưa thể sửa trước thời điểm hiện tại.
6. Các phương án đã cân nhắc.
7. Rủi ro còn lại khi cho phép tiếp tục.
8. Biện pháp bù và cách xác minh.
9. Kế hoạch khắc phục, owner và deadline.
10. Người có thẩm quyền chấp nhận rủi ro.

Không ghi lý do như “CI flaky”, “test không ổn định” hoặc “cần merge gấp” mà thiếu bằng chứng. Nếu nguyên nhân chưa xác nhận, ghi rõ đó là giả thuyết và nêu cách giảm bất định.

### 5.1. Phân biệt nguyên nhân đã xác nhận và giả thuyết

Ví dụ:
- **Đã xác nhận:** test UI dùng chung account giữa hai worker; log cho thấy hai execution ghi đè cùng session.
- **Giả thuyết:** browser driver có thể không ổn định trên runner mới; chưa có trace xác nhận.
- **Chưa biết:** test timeout nhưng không có screenshot, browser log hoặc network trace.

Chỉ trường hợp có bằng chứng phù hợp mới đủ cơ sở cho một waiver có scope rõ. Với tình trạng chưa biết, nên ưu tiên thu evidence hoặc chạy kiểm chứng thay thế trước khi miễn trừ.

### 5.2. Ghi nhận rủi ro còn lại

Rủi ro cần được mô tả theo hậu quả thực tế, không chỉ ghi “medium”. Ví dụ:
- Có thể bỏ sót regression ở bước xác nhận trạng thái thanh toán.
- Một nhóm browser interaction chưa được kiểm tra trong CI merge gate.
- Một integration path chỉ được kiểm chứng bằng contract test, chưa có test với dependency thật.
- Failure có thể tiếp tục xuất hiện trên runner nhất định và làm giảm độ tin cậy của kết quả.

Nếu rủi ro có thể ảnh hưởng dữ liệu, quyền truy cập hoặc giao dịch tài chính, cần áp dụng ngưỡng phê duyệt phù hợp hoặc từ chối waiver theo chính sách.

## 6. Biện pháp kiểm soát bù

Waiver chỉ có ý nghĩa khi rủi ro còn lại được giảm bằng biện pháp cụ thể. Ví dụ:
- Quarantine test flaky nhưng chạy test đó trong một job quan sát riêng.
- Thay integration test tạm thời bằng contract test và smoke test có phạm vi rõ.
- Chạy test thủ công có người chứng kiến trên môi trường được kiểm soát.
- Thêm assertion hoặc monitoring tại điểm rủi ro.
- Giảm phạm vi release hoặc tắt feature flag liên quan.
- Giữ deployment ở staging cho tới khi có kết quả kiểm chứng.
- Bổ sung review thủ công cho dữ liệu, migration hoặc permission.
- Theo dõi metric và alert trong thời gian ngoại lệ có hiệu lực.

Biện pháp bù cần có owner, thời điểm thực hiện và artifact chứng minh. “Theo dõi cẩn thận” không phải biện pháp kiểm soát đủ cụ thể nếu không nêu metric, ngưỡng và người phản ứng.

### 6.1. Biện pháp bù không tương đương hoàn toàn với test bị miễn

Một contract test có thể kiểm tra cấu trúc API nhưng không kiểm tra latency, transaction behavior hoặc integration với service thật. Một manual smoke test có thể xác nhận một luồng cụ thể nhưng không thay thế được concurrency test.

Trong waiver, ghi rõ:
- Kiểm tra nào được miễn.
- Kiểm tra nào được dùng thay.
- Hành vi nào được bao phủ bởi test thay thế.
- Hành vi nào vẫn chưa được xác minh.
- Vì sao phần rủi ro còn lại được chấp nhận trong thời gian giới hạn.

## 7. Quy trình yêu cầu và phê duyệt ngoại lệ

Một quy trình có thể gồm các bước:

1. **Phát hiện:** quality gate fail hoặc test được đánh dấu flaky/quarantined.
2. **Thu bằng chứng:** lưu report, failure signature, logs và run metadata.
3. **Phân loại:** xác định product failure, test defect, infrastructure failure hay trạng thái chưa rõ.
4. **Đề xuất scope:** chọn test/rule/module/pipeline/branch/environment cụ thể.
5. **Đánh giá rủi ro:** xem criticality, blast radius, release impact và khả năng khôi phục.
6. **Thiết kế biện pháp bù:** xác định test thay thế, manual check hoặc giới hạn release.
7. **Tạo yêu cầu:** điền owner, ticket, thời hạn, điều kiện kết thúc và artifact.
8. **Phê duyệt:** người có thẩm quyền chấp nhận rủi ro.
9. **Kích hoạt:** cấu hình gate chỉ áp dụng đúng scope và khoảng thời gian.
10. **Theo dõi:** kiểm tra expiry, failure count, risk signal và tiến độ sửa.
11. **Thu hồi hoặc hết hạn:** xóa rule miễn trừ hoặc để hệ thống tự ngừng áp dụng.
12. **Xác minh và đóng:** chạy lại gate bình thường, lưu kết quả và đóng record.

Người tạo yêu cầu không nên tự phê duyệt ngoại lệ có ảnh hưởng đáng kể tới release. Với scope nhỏ và rủi ro thấp, quy trình có thể đơn giản hơn nhưng vẫn phải có owner, lý do, hạn và audit.

## 8. Phân vai và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Test owner | Xác nhận test, failure history, scope và tiêu chí phục hồi |
| Component/service owner | Đánh giá tác động tới component và consumer |
| Pipeline/platform owner | Cấu hình gate, enforce scope, expiry và audit |
| QA/test lead | Đánh giá coverage bị mất và biện pháp kiểm chứng bù |
| Security/data owner | Đánh giá ngoại lệ liên quan quyền truy cập hoặc dữ liệu |
| Release owner | Chấp nhận hoặc từ chối rủi ro cho release cụ thể |
| Exception requester | Cung cấp bằng chứng, kế hoạch khắc phục và theo dõi |
| Approver | Xem xét độc lập, ghi quyết định và điều kiện |

Một người có thể giữ nhiều vai trò trong nhóm nhỏ, nhưng với ngoại lệ rủi ro cao nên có phê duyệt độc lập. Hệ thống cần ghi ai tạo, ai duyệt, ai thay đổi scope và ai đóng record.

## 9. Tổ chức quarantine cho flaky test

Quarantine là một trường hợp thường gặp của ngoại lệ trong test suite. Test bị quarantine cần:
- Test ID ổn định và owner.
- Issue sửa chữa liên kết.
- Failure history và bằng chứng.
- Lý do quarantine và failure signature dự kiến.
- Ngày bắt đầu và expiry.
- Job hoặc suite riêng để tiếp tục quan sát.
- Test thay thế hoặc biện pháp bù.
- Tiêu chí gỡ quarantine.

Không nên quarantine cả class hoặc package nếu chỉ một method flaky, trừ khi các test dùng chung fixture và đã có bằng chứng ảnh hưởng chéo. Quarantine theo test ID và signature giúp failure mới ở test khác vẫn chặn gate bình thường.

### 9.1. Vẫn chạy test quarantined nếu có thể

Nếu khả thi, tiếp tục chạy test quarantined trong một job không chặn hoặc một lane riêng. Điều này tạo dữ liệu về:
- Failure rate và pass streak.
- Runner/OS/browser liên quan.
- Seed, test order và concurrency.
- Failure signature có thay đổi không.
- Fix có làm test ổn định hơn không.

Nếu ngừng chạy hoàn toàn, nhóm mất dữ liệu để biết test đã phục hồi. Trạng thái quarantined phải khác với skipped và cần hiển thị rõ trong report.

### 9.2. Điều kiện gỡ quarantine

Một test chỉ nên được gỡ khi:
- Nguyên nhân đã được xử lý hoặc rủi ro đã được giải thích.
- Test chạy với cấu hình và concurrency mục tiêu.
- Có số lần chạy hoặc tập scenario phù hợp với mức rủi ro.
- Không còn first-attempt failure ngoài ngưỡng chính sách.
- Test report và evidence được lưu.
- Owner xác nhận và issue sửa chữa được cập nhật.
- Quality gate bình thường đã được bật lại.

Không đặt điều kiện “pass một lần” cho một test từng flaky nếu failure có xác suất thấp hoặc phụ thuộc concurrency. Chọn protocol xác minh dựa trên lịch sử failure và tác động của test.

## 10. Cấu hình ngoại lệ trong CI/CD

Công cụ CI có thể hỗ trợ allow-failure, continue-on-error, skip, quarantine tag hoặc rule suppression. Tên và ngữ nghĩa khác nhau theo nền tảng; cần kiểm tra chính xác hành vi trước khi cấu hình.

Một cấu hình khái niệm:
 
```yaml
exceptions:
  - id: EXC-2026-014
    type: quarantine
    target:
      test_id: UI-CHK-142
      suite: checkout-ui
      pipeline: pull-request
      environment: ci-staging
    condition:
      failure_signature: browser-action-timeout
    validity:
      starts_at: "2026-12-11T00:00:00Z"
      expires_at: "2026-12-18T00:00:00Z"
    owner: team-checkout
    approver: qa-lead
    ticket: QA-8421
    mitigation:
      - checkout-api-contract-test
      - checkout-smoke-test
    status: active
```

Đây là ví dụ schema minh họa, không phải cấu hình dùng trực tiếp cho mọi CI provider. Hệ thống thực tế cần xác thực schema, quyền phê duyệt, timezone, expiry và cách target được match.

### 10.1. Gate evaluation có kiểm tra scope và thời hạn

Một bộ đánh giá khái niệm:
 
```text
for each failed_check:
    exception = find_active_exception(
        target = failed_check.identity,
        pipeline = current_pipeline,
        branch = current_branch,
        environment = current_environment,
        now = current_time
    )

    if exception exists
       and exception.scope_matches
       and exception.not_expired
       and exception.approved:
        record_status("WAIVED", exception.id)
        run_required_mitigations(exception)
    else:
        record_status("FAILED")
        block_if_gate_requires()
```

Không nên chỉ kiểm tra exception ID có tồn tại hay không. Cần xác minh:
- Approver có quyền phù hợp.
- Exception đang Active.
- Current time nằm trong khoảng hiệu lực.
- Test/rule/pipeline/branch/environment khớp scope.
- Failure signature khớp điều kiện nếu scope có điều kiện.
- Không vi phạm rule non-waivable.
- Biện pháp bù bắt buộc đã chạy và có kết quả.
- Exception chưa bị revoke.

### 10.2. Fail-closed khi metadata không hợp lệ

Nếu không đọc được expiry, approver, scope hoặc trạng thái, gate không nên mặc định cho phép. Ghi lỗi cấu hình và quay về chính sách chặn hoặc trạng thái cần xử lý theo rule. Cấu hình lỗi không được biến thành waiver ngầm.

## 11. Ngăn ngoại lệ bị mở rộng ngoài ý muốn

Một waiver có thể bị áp dụng nhầm khi:
- Filter match theo tên test không ổn định.
- Pattern bao phủ nhiều test hơn dự kiến.
- Job được tái sử dụng cho branch hoặc environment khác.
- Rule suppression chỉ match severity mà không match finding ID.
- Cấu hình ở cấp repository ghi đè rule cấp module.
- Pipeline cache một exception đã hết hạn.
- Test rename hoặc split làm target cũ match nhầm.

Biện pháp:
- Dùng ID ổn định thay vì pattern mơ hồ.
- Kiểm tra danh sách target thực tế trước khi kích hoạt.
- Version hóa exception config.
- Log lý do match cho từng failure.
- Có test cho scope matching và expiry.
- Review diff khi scope hoặc thời hạn thay đổi.
- Theo dõi số test/finding được miễn trong mỗi run.
- Từ chối wildcard rộng trừ khi có phê duyệt riêng và lý do rõ.

## 12. Theo dõi ngoại lệ đang hoạt động

Một danh sách ngoại lệ cần được review định kỳ. Dashboard có thể hiển thị:
- Exception ID và loại.
- Target/scope.
- Owner và approver.
- Ticket sửa chữa.
- Ngày tạo, ngày bắt đầu và expiry.
- Số ngày còn lại.
- Số pipeline run đã áp dụng.
- Số lần test vẫn fail và failure signature.
- Biện pháp bù và trạng thái.
- Trạng thái fix và xác minh.
- Lần review gần nhất.

Chỉ số vận hành hữu ích:
- Số exception Active theo team/module.
- Exception quá hạn chưa được đóng.
- Tuổi trung bình và tuổi lớn nhất.
- Số lần gia hạn.
- Số lần pipeline áp dụng waiver.
- Số waiver bị revoke do rủi ro mới.
- Tỷ lệ exception được đóng đúng hạn.
- Số defect lọt qua trong vùng bị miễn.

Một ngoại lệ tồn tại lâu không tự động trở nên an toàn hơn. Nhiều lần gia hạn có thể cho thấy owner thiếu năng lực sửa, scope quá rộng hoặc biện pháp bù không đủ.

## 13. Gia hạn, thay đổi và thu hồi

Gia hạn phải là quyết định mới dựa trên review mới. Người yêu cầu cần:
- Nêu vì sao fix chưa hoàn tất.
- Cập nhật failure history và rủi ro.
- Xác nhận scope còn chính xác.
- Cập nhật biện pháp bù và kết quả.
- Đưa ra thời hạn mới ngắn, có cơ sở.
- Xin lại phê duyệt theo cùng hoặc mức thẩm quyền cao hơn.

Không sửa ngày hết hạn trong im lặng. Lưu lịch sử giá trị cũ/mới, người thay đổi, thời điểm và lý do.

Thu hồi sớm khi:
- Có defect mới làm rủi ro tăng.
- Failure signature thay đổi và không còn khớp waiver.
- Biện pháp bù không chạy hoặc fail.
- Scope đã được sửa nhưng waiver vẫn còn.
- Người chịu trách nhiệm rời nhóm và chưa có owner thay thế.
- Release hoặc môi trường đã thay đổi khiến giả định cũ không còn đúng.
- Có bằng chứng cho thấy điều kiện thuộc nhóm non-waivable.

Khi revoke, gate phải áp dụng lại rule bình thường cho các run tiếp theo và ghi rõ từ thời điểm nào waiver không còn hiệu lực.

## 14. Audit trail và truy vết quyết định

Audit trail cần lưu:
- Yêu cầu ban đầu và evidence liên quan.
- Scope trước và sau mỗi lần chỉnh.
- Lý do và rủi ro được chấp nhận.
- Người phê duyệt, vai trò và timestamp.
- Ngày bắt đầu, hết hạn, gia hạn và thu hồi.
- Mỗi pipeline run đã áp dụng exception.
- Gate result gốc và result sau khi áp dụng exception.
- Biện pháp bù đã chạy và artifact tương ứng.
- Kết quả remediation và xác minh đóng.

Không chỉ lưu trạng thái hiện tại. Cần lịch sử để biết một release đã được cho qua theo waiver nào và người nào chịu trách nhiệm chấp nhận rủi ro tại thời điểm đó.

### 14.1. Phân biệt gate result gốc và decision result

Một report rõ ràng có thể hiển thị:
 
```text
check: UI-CHK-142
raw_result: FAILED
failure_signature: browser-action-timeout
exception_id: EXC-2026-014
exception_status: ACTIVE
decision: WAIVED
mitigation_result: PASSED
pipeline_gate: PASSED_WITH_EXCEPTION
```

Cách biểu diễn này giữ lại failure gốc. Không đổi raw_result thành PASSED. Người review cần biết pipeline được phép tiếp tục vì ngoại lệ, chứ test đã pass.

## 15. Ví dụ thực tế: quarantine một test UI flaky

Một test checkout UI thỉnh thoảng timeout khi browser chờ animation. Failure xuất hiện trên runner CI có tải cao; test API và service integration vẫn ổn định.

Quy trình:
1. Lưu report và screenshot của các attempt fail.
2. Xác nhận test ID và failure signature.
3. Tạo issue cho test owner để thay sleep cố định bằng wait theo condition.
4. Quarantine đúng test ID trên pull-request gate trong CI staging.
5. Đặt expiry bảy ngày và gắn approver QA lead.
6. Tiếp tục chạy test trong lane quan sát riêng.
7. Chạy checkout API contract test và critical journey smoke làm biện pháp bù.
8. Theo dõi failure rate, browser version và runner load.
9. Sau khi sửa, chạy repeated execution với concurrency mục tiêu.
10. Gỡ quarantine, bật lại gate và lưu bằng chứng xác minh.

Nếu test UI đang kiểm tra một security-sensitive flow, biện pháp bù phải kiểm tra chính xác hành vi bảo mật liên quan; API contract test chung không đủ thay thế.

## 16. Ví dụ thực tế: waiver cho defect đã biết trong release

Một defect báo cáo hiển thị sai một trường phụ trong trang nội bộ. Release owner cân nhắc cho phép release giới hạn trong khi fix đang được triển khai.

Yêu cầu waiver cần xác định:
- Defect ID và build/release cụ thể.
- Page/component và nhóm người dùng bị ảnh hưởng.
- Những luồng không bị ảnh hưởng.
- Rủi ro nghiệp vụ và dữ liệu.
- Vì sao fix chưa thể đưa vào release hiện tại.
- Feature flag hoặc giới hạn quyền truy cập để giảm tác động.
- Test thay thế xác nhận luồng chính vẫn hoạt động.
- Owner và thời hạn fix.
- Ngày hết hạn của waiver.
- Người phê duyệt chấp nhận rủi ro.

Nếu defect ảnh hưởng dữ liệu pháp lý, số tiền thanh toán hoặc quyền truy cập, không nên suy luận rằng phạm vi UI nhỏ đồng nghĩa rủi ro thấp. Cần đánh giá theo tác động thật và chính sách non-waivable.

## 17. Xử lý ngoại lệ khi pipeline đang chạy

Cần định nghĩa rõ thời điểm gate đọc exception:
- Tại lúc pipeline khởi tạo.
- Tại lúc test/job bắt đầu.
- Tại thời điểm gate tổng hợp kết quả.
- Tại thời điểm release approval.

Nếu exception bị revoke trong lúc pipeline chạy, chính sách cần chỉ rõ run hiện tại có tiếp tục theo quyết định đã chụp hay phải đánh giá lại. Với gate quan trọng, có thể cần kiểm tra trạng thái lần nữa ngay trước release.

Để tránh trạng thái không nhất quán:
- Ghi version/snapshot của exception policy được dùng.
- Lưu timestamp đánh giá.
- Không thay đổi policy giữa các stage mà không ghi nhận.
- Kiểm tra expiry tại thời điểm quy định.
- Nếu policy service không khả dụng, áp dụng fail-closed cho gate bắt buộc.
- Cho phép người vận hành xem raw result và exception decision.

## 18. Mẫu record yêu cầu ngoại lệ

Một biểu mẫu record có thể gồm:
 
```yaml
exception:
  id: EXC-2026-014
  type: quarantine
  status: requested

target:
  test_id: UI-CHK-142
  module: checkout-ui
  pipeline: pull-request
  branch_scope:
    - feature/*
  environment: ci-staging
  failure_signature: browser-action-timeout

reason:
  summary: Shared browser fixture causes intermittent timeout
  evidence:
    - test-report-attempt-03.xml
    - screenshot-attempt-03.png
    - browser-trace-attempt-03.zip

risk:
  impact: Checkout UI state confirmation is not exercised by this test
  accepted_by: release-owner

mitigation:
  checks:
    - checkout-api-contract
    - checkout-smoke
  owner: team-checkout

validity:
  starts_at: "2026-12-11T00:00:00Z"
  expires_at: "2026-12-18T00:00:00Z"

ownership:
  requester: test-owner
  approver: qa-lead
  remediation_ticket: QA-8421
```

Các giá trị chỉ minh họa cấu trúc. Không dùng dữ liệu ví dụ làm record thực. Hệ thống cần validate target, quyền phê duyệt, expiry và liên kết ticket trước khi chuyển status sang Active.

## 19. Các lỗi quản lý ngoại lệ thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Không đặt expiry | Waiver tồn tại vô thời hạn | Bắt buộc ngày hết hạn |
| Scope theo package hoặc toàn suite quá rộng | Che failure không liên quan | Target theo test/rule/finding ID |
| Không có owner | Không ai chịu trách nhiệm sửa | Bắt buộc owner và ticket |
| Người yêu cầu tự duyệt rủi ro cao | Thiếu review độc lập | Phân quyền approver |
| Đổi failure thành pass | Mất sự thật của test result | Giữ raw result và ghi WAIVED riêng |
| Quarantine nhưng ngừng chạy test | Mất dữ liệu phục hồi | Dùng observation lane |
| Không có biện pháp bù | Rủi ro không được kiểm soát | Bắt buộc mitigation có evidence |
| Tự gia hạn | Exception kéo dài không review | Gia hạn như request mới |
| Không kiểm tra scope match | Waiver áp dụng nhầm branch/job | Kiểm tra target và policy version |
| Gate service lỗi nhưng cho qua | Fail-open ngoài ý muốn | Fail-closed cho gate bắt buộc |
| Không audit pipeline run | Không truy vết release | Lưu exception ID và decision |
| Không xác minh sau fix | Waiver bị bỏ quên | Chạy gate bình thường trước khi đóng |

## 20. Checklist trước khi kích hoạt ngoại lệ

**Phạm vi và lý do**
- [ ] Có failure/finding ID và evidence gốc.
- [ ] Có mô tả nguyên nhân đã xác nhận hoặc giả thuyết.
- [ ] Target chỉ rõ test/rule/module/pipeline/branch/environment.
- [ ] Điều kiện kích hoạt và điều kiện loại trừ được nêu.
- [ ] Không áp dụng cho rule non-waivable.

**Rủi ro và phê duyệt**
- [ ] Có mô tả tác động và rủi ro còn lại.
- [ ] Có biện pháp bù và evidence dự kiến.
- [ ] Có owner, remediation ticket và deadline.
- [ ] Approver có thẩm quyền và phê duyệt độc lập khi cần.
- [ ] Ngày bắt đầu và expiry rõ ràng theo timezone thống nhất.

**CI/CD và theo dõi**
- [ ] Policy chỉ match đúng scope.
- [ ] Raw failure vẫn hiển thị trong report.
- [ ] Exception ID và decision được audit.
- [ ] Mitigation được thực thi và có kết quả.
- [ ] Có cảnh báo trước expiry.
- [ ] Expiry/revoke làm gate trở về chính sách mặc định.
- [ ] Có quy trình gia hạn yêu cầu review mới.

**Đóng ngoại lệ**
- [ ] Root cause đã được xử lý hoặc có quyết định mới.
- [ ] Test/check bình thường đã được bật lại.
- [ ] Kết quả xác minh đạt tiêu chí.
- [ ] Artifact và lịch sử phê duyệt được lưu.
- [ ] Exception chuyển Verified/Closed và không còn match pipeline.

Quản lý ngoại lệ theo thời hạn và phạm vi cụ thể giúp nhóm xử lý tình huống chưa đạt gate mà vẫn giữ được tính minh bạch của kết quả. Một waiver hợp lệ phải gắn với failure cụ thể, scope hẹp, owner, approver, lý do, rủi ro, biện pháp bù và expiry. Pipeline phải giữ nguyên raw failure, ghi rõ quyết định waived, kiểm tra scope và thời hạn ở thời điểm đánh giá, rồi tự quay về gate bình thường khi ngoại lệ hết hạn hoặc bị thu hồi.