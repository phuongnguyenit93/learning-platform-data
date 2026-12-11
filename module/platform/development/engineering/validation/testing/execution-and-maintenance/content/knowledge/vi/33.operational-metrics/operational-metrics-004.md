# Tỷ lệ skipped, blocked và test bị cách ly lâu ngày

Một dashboard kiểm thử có thể hiển thị tỷ lệ pass rất cao trong khi một phần đáng kể test không thực sự chạy. Test bị bỏ qua do điều kiện, bị chặn bởi dependency, không được lập lịch hoặc nằm trong quarantine quá lâu đều làm giảm phạm vi bảo vệ. Nếu các trạng thái này bị gộp vào một con số chung hoặc bị ẩn khỏi báo cáo, nhóm dễ hiểu nhầm rằng suite đã kiểm tra đầy đủ.

Trong vận hành test suite, cần đo riêng **skipped**, **blocked**, **not run** và tình trạng **quarantine kéo dài**. Ba trạng thái đầu mô tả điều xảy ra với một lần thực thi dự kiến; quarantine là trạng thái quản trị của test, có thể tồn tại qua nhiều lần chạy. Bài học này hướng dẫn cách định nghĩa, tính tỷ lệ với mẫu số rõ ràng, theo dõi tuổi quarantine, phân tích nguyên nhân và chuyển chỉ số thành hành động.

## 1. Phân biệt trạng thái thực thi

Trước khi tính tỷ lệ, nhóm cần thống nhất trạng thái của một execution. Mỗi execution dự kiến nên có đúng một kết quả cuối trong báo cáo, kể cả khi test không bắt đầu chạy.

| Trạng thái | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Passed | Test đã thực thi và đạt điều kiện mong đợi | Assertion thành công |
| Failed | Test đã thực thi nhưng assertion hoặc hành vi không đạt | API trả 500 thay vì 200 |
| Skipped | Runner chủ động bỏ qua test theo điều kiện hoặc chính sách được khai báo | Test chỉ áp dụng cho browser khác hoặc feature chưa bật |
| Blocked | Test thuộc phạm vi cần chạy nhưng không thể bắt đầu/tiếp tục do tiền điều kiện hoặc dependency chưa sẵn sàng | Service phụ thuộc không health-check được hoặc dữ liệu prerequisite chưa tồn tại |
| Not run | Execution dự kiến nhưng không có lượt chạy vì job, shard hoặc pipeline không tới được bước thực thi | Workflow bị hủy trước khi test được dispatch |
| Infra error | Runner hoặc hạ tầng lỗi khiến không thể đánh giá kết quả test | Agent mất kết nối, container bị terminate |
| Cancelled | Execution đã được khởi tạo nhưng bị hủy theo yêu cầu hoặc chính sách | Người vận hành hủy run để giải phóng tài nguyên |

Các nhóm có thể dùng tên trạng thái khác nhau theo framework, nhưng cần ánh xạ về một mô hình báo cáo thống nhất. Đặc biệt:

- **Skipped** có nghĩa là runner đã quyết định bỏ test và phải có lý do.
- **Blocked** có nghĩa là test cần chạy nhưng một điều kiện tiên quyết ngăn cản việc thực thi.
- **Not run** có nghĩa là execution dự kiến không được dispatch hoặc không tới bước chạy.
- **Infra error** mô tả lỗi của runner/hạ tầng, không tự động chứng minh test hoặc sản phẩm có lỗi.

Nếu một test bị bỏ khỏi test selection vì filter, ghi nhận là excluded khỏi phạm vi hoặc not selected, không âm thầm coi nó là skipped. Nếu test được chọn nhưng decorator/condition khiến runner bỏ qua, đó là skipped. Sự phân biệt này giúp biết phạm vi kiểm thử đã được chọn đúng hay chưa.

## 2. Quarantine là trạng thái quản trị, không phải kết quả test

Một test được quarantine có thể tiếp tục chạy trong lane theo dõi riêng. Trong từng execution, nó vẫn có thể passed, failed, skipped, blocked hoặc gặp infra error. Quarantine chỉ quy định cách failure ảnh hưởng tới quality gate và cách nhóm theo dõi test đó.

Ví dụ:

| Test | Trạng thái quản trị | Kết quả execution gần nhất | Ý nghĩa |
| --- | --- | --- | --- |
| AUTH-014 | Active quarantine | Failed | Test vẫn chạy; failure được lưu và theo dõi, không chặn gate chính theo chính sách |
| ORDER-022 | Active quarantine | Passed | Có một lần pass; chưa đủ để tự động khôi phục |
| SEARCH-009 | Required | Blocked | Test bắt buộc không thể chạy do dependency |
| PROFILE-031 | Required | Skipped | Điều kiện skip được kích hoạt; cần xác minh có đúng phạm vi không |

Không cộng số test quarantine vào số skipped. Nếu một test quarantine vẫn được thực thi trong monitoring lane, execution đó phải được tính theo kết quả thực tế. Đồng thời, dashboard cần hiển thị số test đang quarantine như một chỉ số quản trị riêng.

## 3. Xác định mẫu số trước khi tính tỷ lệ

Mẫu số phải phản ánh số execution thực sự được kỳ vọng trong phạm vi báo cáo. Một mô hình đơn giản:

- **Planned executions:** số execution dự kiến sau khi test selection và parameter expansion đã được xác định.
- **Started executions:** số execution đã được runner dispatch/bắt đầu.
- **Completed executions:** số execution có kết quả pass hoặc fail.
- **Skipped executions:** số execution được runner chủ động bỏ qua.
- **Blocked executions:** số execution không thể bắt đầu hoặc tiếp tục do prerequisite/dependency.
- **Not-run executions:** số execution dự kiến nhưng không được dispatch.
- **Infra-error executions:** số execution bị lỗi hạ tầng, không đánh giá được kết quả test.

Trong báo cáo chất lượng, mỗi planned execution nên được gán đúng một trạng thái cuối. Không tính một execution vừa blocked vừa not run; nếu một job bị chặn trước khi test được dispatch, phân loại not run hoặc workflow blocked theo quy ước đã công bố. Ghi rõ cấp độ đo là test instance, execution, job hay pipeline.

Các công thức cơ bản:

~~~text
Skipped rate = skipped executions / planned executions x 100%

Blocked rate = blocked executions / planned executions x 100%

Not-run rate = not-run executions / planned executions x 100%

Infrastructure-error rate = infra-error executions / planned executions x 100%

Execution coverage = started executions / planned executions x 100%

Completion rate = completed executions / planned executions x 100%
~~~

Nếu mục tiêu là đo tỷ lệ skip trong số test đã được runner phát hiện, có thể dùng một mẫu số khác, chẳng hạn collected test instances. Khi đó phải đặt tên rõ là *skip rate among collected tests* và không so sánh trực tiếp với tỷ lệ trên planned executions.

Không dùng tổng số test case definition làm mẫu số cho số execution nếu test được parameterize hoặc chạy trên nhiều môi trường. Một definition có thể mở rộng thành nhiều test instances và tạo nhiều executions. Hãy thống nhất đơn vị đếm trước khi tổng hợp.

### Quy tắc xử lý mẫu số bằng 0

Nếu không có planned execution trong phạm vi lọc, tỷ lệ không phải là 0%; nó là **không xác định/không có dữ liệu**. Hiển thị N/A và giải thích vì sao không có mẫu. Ghi 0% trong trường hợp mẫu số bằng 0 có thể khiến người đọc tưởng rằng test đã chạy và không có skip/block.

## 4. Tính tỷ lệ skipped và xem xét lý do

Skipped rate cho biết phần execution dự kiến đã bị runner bỏ qua theo điều kiện hoặc chính sách. Chỉ số này cần được phân tích cùng lý do skip, test ID, môi trường và phiên bản code.

Các lý do thường gặp:

- Điều kiện test không phù hợp với browser, OS hoặc runtime hiện tại.
- Feature flag hoặc capability không được bật trong môi trường.
- Test chỉ áp dụng cho một loại tài khoản hoặc dữ liệu cụ thể.
- Test được đánh dấu skip tạm thời trong lúc sửa defect.
- Test bị skip do điều kiện dependency hoặc fixture.
- Test bị skip thủ công hoặc qua cấu hình suite.

Không phải mọi skip đều xấu. Một test có thể được skip đúng khi capability không được hỗ trợ trong môi trường. Điều cần kiểm soát là skip phải có lý do, phạm vi và owner phù hợp; các test bị skip lâu cần review để xác định điều kiện còn hợp lệ hay đã trở thành cách loại test khỏi gate.

### Phân nhóm skip

| Nhóm | Ví dụ | Hành động |
| --- | --- | --- |
| Expected/conditional | Test chỉ chạy trên browser hỗ trợ WebAuthn | Ghi điều kiện và bảo đảm browser được kiểm tra ở lane khác |
| Temporary | Skip trong khi defect đang được sửa | Liên kết ticket, owner và ngày hết hạn |
| Configuration-driven | Marker hoặc filter loại test khỏi run | Review test selection và báo cáo phạm vi bị loại |
| Data-dependent | Fixture thiếu dữ liệu để chạy test | Sửa chuẩn bị dữ liệu hoặc ghi rõ điều kiện hợp lệ |
| Unknown/manual | Người vận hành bỏ test nhưng không có lý do | Điều tra, yêu cầu owner và loại bỏ skip không được giải thích |

Theo dõi số lượng skip theo reason code thay vì chỉ đọc message tự do. Message có thể thay đổi hoặc viết không nhất quán; reason code giúp tổng hợp dashboard.

## 5. Tính tỷ lệ blocked và phân tích dependency

Blocked rate đo số execution không thể tiến hành do điều kiện tiên quyết hoặc dependency chưa đáp ứng. Chỉ số này giúp phát hiện môi trường, dữ liệu, service phụ thuộc hoặc quy trình chuẩn bị đang làm giảm phạm vi kiểm thử.

Nguyên nhân blocked thường gặp:

- Service hoặc database chưa sẵn sàng.
- Test data, tài khoản, tenant hoặc fixture không được tạo.
- Credential, quyền hoặc secret cần thiết không khả dụng.
- Dependency bên ngoài bị giới hạn tốc độ hoặc không phản hồi.
- Migration hoặc seed data chưa hoàn tất.
- Test phụ thuộc vào một execution khác nhưng kết quả chưa có.
- Môi trường bị khóa bởi một run khác hoặc thiếu tài nguyên.

Phân biệt blocked do điều kiện sản phẩm với blocked do hạ tầng. Ví dụ, nếu sản phẩm từ chối một thao tác vì quyền không hợp lệ, đó có thể là kết quả failed của test kiểm tra quyền. Nếu runner không thể lấy token để bắt đầu test, đó thường là blocked hoặc infra error tùy thời điểm và quy tắc phân loại.

### Phân loại theo điểm chặn

| Điểm chặn | Bằng chứng cần lưu | Owner thường liên quan |
| --- | --- | --- |
| Environment readiness | Health check, service status, deployment ID | Environment/platform |
| Test data/fixture | Dataset revision, fixture log, lỗi tạo dữ liệu | Test automation/data |
| Authentication/authorization setup | Credential reference, role setup result, permission error đã làm sạch | Identity/platform hoặc service owner |
| Dependency/service | Request ID, dependency status, trace và thời lượng | Service/component owner |
| Resource/runner | Queue, CPU/RAM, disk, agent status | CI/platform |
| Upstream job/gate | Pipeline graph, job result, trigger condition | CI/CD owner |

Không gán mọi blocked cho test automation. Cần giao đúng owner cho điểm chặn và giữ liên kết từ execution tới evidence.

## 6. Theo dõi test bị quarantine lâu ngày

Quarantine giúp tạm thời giảm ảnh hưởng của test không đáng tin cậy tới gate chính, nhưng tạo ra một khoản rủi ro cần quản lý. Test càng ở ngoài gate lâu, khả năng một regression liên quan bị bỏ sót càng lớn.

Với mỗi mục quarantine, cần lưu:

- Test ID hoặc danh sách test ID.
- Lý do và failure signature đã biết.
- Ticket/defect liên quan và bằng chứng gốc.
- Owner chịu trách nhiệm khắc phục.
- Thời điểm bắt đầu quarantine.
- Ngày hết hạn hoặc ngày review bắt buộc.
- Phạm vi branch, environment, runner hoặc pipeline.
- Lane và lịch chạy tiếp tục theo dõi.
- Điều kiện để khôi phục về required gate.
- Rủi ro còn lại và biện pháp kiểm soát thay thế.

Quarantine không nên vô thời hạn. Nếu chưa thể sửa trước ngày review, owner phải đánh giá lại nguyên nhân, rủi ro, tiến độ và lịch chạy; gia hạn cần có lý do và mốc review mới.

### Các chỉ số về tuổi quarantine

Với mỗi quarantine đang active:

~~~text
Quarantine age = current date/time - quarantine created_at
~~~

Với quarantine đã đóng:

~~~text
Quarantine duration = restored_at or retired_at - created_at
~~~

Dashboard nên hiển thị:

- Active quarantine count: số test đang bị cách ly.
- Median/P90 quarantine age: tuổi trung vị và phân vị 90 của các mục đang active.
- Age buckets: số mục trong các khoảng tuổi, ví dụ 0-7, 8-14, 15-30 và trên 30 ngày.
- Expired quarantine count: số mục đã quá hạn review.
- Ownerless quarantine count: số mục không có owner.
- Time to restore: thời gian từ lúc quarantine tới lúc test trở lại gate.
- Quarantine recurrence: số test phải quarantine lại sau khi đã được khôi phục.

Không chỉ hiển thị tuổi trung bình. Một vài mục rất lâu ngày có thể bị che bởi nhiều mục mới; P90 và age buckets giúp phát hiện đuôi tồn đọng.

Các ngưỡng tuổi phải phù hợp với chu kỳ release và rủi ro của test. Mốc 7/14/30 ngày có thể dùng làm nhóm báo cáo khởi đầu, nhưng không phải quy tắc bắt buộc cho mọi tổ chức.

## 7. Đo mức độ test quarantine vẫn được thực thi

Một test được đánh dấu quarantine nhưng không còn chạy là test đã mất khả năng cung cấp tín hiệu mới. Vì vậy, cần đo execution coverage của lane theo dõi.

~~~text
Quarantine execution coverage =
  actual quarantine executions / planned quarantine executions x 100%
~~~

Ví dụ, 12 test đang active quarantine được lên lịch chạy hằng ngày trong 5 ngày làm việc, tạo 60 planned executions. Nếu chỉ có 51 execution records hợp lệ, coverage là 85%. Cần tìm 9 lượt thiếu do lịch không trigger, filter sai, runner không sẵn sàng hay report bị mất.

Định nghĩa “execution hợp lệ” phải yêu cầu record có test ID, execution ID, thời gian, commit/artifact và trạng thái. Một job được tạo nhưng không dispatch test không được tính là test đã chạy. Nếu test chạy nhưng evidence upload thất bại, execution vẫn có kết quả nhưng evidence completeness phải phản ánh thiếu sót.

Với quarantine lane, tiếp tục theo dõi:

- First-attempt failure rate.
- Retry rate và số execution pass sau retry.
- Final failure rate.
- Evidence completeness.
- Số ngày từ lần chạy gần nhất.
- Số lần lane không chạy hoặc report không được tạo.

Một test pass một lần không tự động đủ điều kiện khôi phục. Cần nhiều lần chạy trong điều kiện đại diện và xác nhận nguyên nhân đã được xử lý.

## 8. Ví dụ tính tỷ lệ trong một test run

Giả sử một chiến dịch dự kiến có 1.000 test executions sau khi mở rộng tham số và chọn môi trường. Báo cáo cuối có:

| Trạng thái | Số executions |
| --- | ---: |
| Passed | 840 |
| Failed | 40 |
| Skipped | 60 |
| Blocked | 30 |
| Not run | 20 |
| Infra error | 10 |
| **Tổng planned executions** | **1.000** |

Từ đó:

- Skipped rate = 60 / 1.000 = **6%**.
- Blocked rate = 30 / 1.000 = **3%**.
- Not-run rate = 20 / 1.000 = **2%**.
- Infra-error rate = 10 / 1.000 = **1%**.
- Execution coverage nếu tính theo execution đã bắt đầu = số đã bắt đầu / 1.000; cần xác định rõ blocked có được xem là started hay không theo thời điểm chặn.
- Completion rate theo định nghĩa pass hoặc fail = (840 + 40) / 1.000 = **88%**.

Nếu cần tính failure rate trong số execution đã có kết quả pass/fail, tỷ lệ là 40 / (840 + 40), xấp xỉ **4,55%**. Không lấy 40 / 1.000 rồi gọi đó là failure rate trên completed executions; đó là tỷ lệ failed trên planned executions.

Ví dụ cho thấy 88% completion không đồng nghĩa 88% pass của toàn bộ suite. Có 12% planned executions không hoàn tất theo trạng thái pass/fail, gồm skipped, blocked, not run và infra error. Báo cáo cần hiển thị các thành phần này riêng để nhóm biết phần nào cần xử lý.

## 9. Ví dụ theo dõi tuổi quarantine

Giả sử dashboard có 24 test đang active quarantine:

| Tuổi quarantine | Số test | Diễn giải |
| --- | ---: | --- |
| 0-7 ngày | 8 | Mới cách ly, cần xác nhận đã có owner và lịch theo dõi |
| 8-14 ngày | 6 | Cần review tiến độ sửa và xu hướng execution |
| 15-30 ngày | 5 | Cần đánh giá lại rủi ro và ngày khôi phục |
| Trên 30 ngày | 5 | Tồn đọng lâu; cần escalation hoặc quyết định chấp nhận rủi ro có thời hạn |

Giả sử trong 24 mục có 2 mục không có owner, 3 mục đã quá hạn và 18/24 mục có execution hợp lệ trong khoảng theo dõi. Dashboard nên hiển thị:

- Active quarantine: 24.
- Over 30 days: 5.
- Ownerless: 2.
- Expired: 3.
- Execution coverage: 75%.

Các số liệu này cần được xem cùng mức độ quan trọng của test. Một test bảo vệ thanh toán bị cách ly 10 ngày có thể rủi ro hơn test nội bộ ít quan trọng bị cách ly 40 ngày. Tuổi là tín hiệu quản trị, không thay thế đánh giá rủi ro.

## 10. Phân đoạn số liệu để tìm nguyên nhân

Tỷ lệ skipped hoặc blocked tổng hợp có thể che khuất một vấn đề chỉ xảy ra ở một nhóm. Nên phân đoạn theo:

- Test ID, test suite, test layer và component.
- Branch, commit, release hoặc pipeline trigger.
- Environment, region, browser và runtime.
- Runner image, shard và mức concurrency.
- Reason code của skip/block.
- Owner, ticket và trạng thái quarantine.
- Tuổi quarantine và thời gian từ lần chạy gần nhất.

Ví dụ, blocked rate toàn suite là 2% nhưng trên staging là 12%, trong khi local và integration environment gần 0%. Điều đó gợi ý vấn đề readiness hoặc dependency ở staging. Nếu skipped rate tăng sau khi thêm filter theo path, cần kiểm tra selection rule có bỏ sót test quan trọng hay không.

Không kết luận nguyên nhân chỉ từ tương quan. Một nhóm test có blocked rate cao có thể được chạy trên môi trường có nhiều dependency hơn; cần đối chiếu cấu hình, run history và evidence để xác nhận.

## 11. Dữ liệu cần thu thập để tính chính xác

Một record execution nên có các trường cơ bản:

~~~json
{
  "test_id": "CHECKOUT-042",
  "test_run_id": "run-8421",
  "execution_id": "exec-8421-017",
  "attempt_id": "attempt-1",
  "commit_sha": "a1b2c3d4e5f6",
  "environment": "staging",
  "runner_id": "linux-medium-03",
  "status": "blocked",
  "reason_code": "dependency-not-ready",
  "started_at": null,
  "finished_at": "2026-12-11T02:15:00Z",
  "quarantine_record_id": null,
  "evidence_ref": "artifact://run-8421/exec-017"
}
~~~

Record trên chỉ minh họa cấu trúc. Với trạng thái blocked trước khi test bắt đầu, có thể không có started_at; cần lưu thời điểm quyết định blocked và thời điểm kết thúc xử lý. Không lưu secret hoặc payload nhạy cảm trong metadata.

Record quarantine cần bổ sung:

~~~yaml
test_id: CHECKOUT-042
status: ACTIVE
reason_code: flaky-timeout
issue_id: QA-1842
owner: checkout-test-team
created_at: 2026-11-28T09:00:00Z
expires_at: 2026-12-12T09:00:00Z
scope:
  environment: staging
execution_policy:
  lane: quarantine-monitor
  schedule: nightly
exit_criteria:
  - root_cause_fixed
  - stable_executions_verified
  - owner_approval
~~~

Đây là ví dụ metadata, không phải schema bắt buộc. Dùng UTC hoặc timezone rõ ràng cho timestamp để tính tuổi không sai do múi giờ hoặc daylight saving. Giữ lịch sử trạng thái, gia hạn và khôi phục; không ghi đè ngày bắt đầu khi quarantine được gia hạn.

## 12. Dashboard vận hành và cách trình bày

Dashboard nên trả lời ba câu hỏi: bao nhiêu test không được thực thi như dự kiến, vì sao chúng không chạy, và nợ quarantine đang già đi tới đâu?

Một bố cục hữu ích:

**Tổng quan run**

- Planned executions.
- Passed, failed, skipped, blocked, not run và infra error.
- Skipped rate, blocked rate, completion rate và execution coverage.
- Thay đổi so với baseline hoặc kỳ trước.

**Phân tích nguyên nhân**

- Skip/block theo reason code.
- Theo environment, runner, component và pipeline stage.
- Top test hoặc dependency có số lượt blocked cao.
- Lịch sử job không chạy và report bị thiếu.

**Quarantine health**

- Active count, age buckets, median/P90 age.
- Expired, ownerless và recurrence count.
- Execution coverage và last executed time.
- Failure/retry trend theo test.
- Owner, ticket, expiry và next action.

Hiển thị cả số đếm và tỷ lệ, cùng khoảng thời gian, bộ lọc và mẫu số. Nếu tỷ lệ thay đổi do phạm vi selection thay đổi, cần ghi chú để tránh so sánh sai với kỳ trước.

## 13. Đặt ngưỡng cảnh báo và hành động

Không có một ngưỡng chung cho mọi suite. Nhóm nên thiết lập baseline theo lịch sử và mức rủi ro, sau đó định nghĩa điều kiện cảnh báo có hành động đi kèm.

Ví dụ tín hiệu:

- Skipped rate tăng đột ngột hoặc có test quan trọng bị skip mà không có reason code.
- Blocked rate vượt baseline trong một môi trường hoặc dependency cụ thể.
- Not-run rate tăng do pipeline không dispatch đủ shard.
- Execution coverage của quarantine lane thấp hơn mục tiêu.
- Có quarantine không owner, quá hạn hoặc không được chạy trong nhiều ngày.
- P90 quarantine age tăng qua các kỳ review.
- Một test quan trọng bị quarantine quá mốc cho phép.

Hành động cần tương ứng:

| Tín hiệu | Hành động đầu tiên |
| --- | --- |
| Skip tăng do filter | Review test selection và so sánh inventory dự kiến với collected tests |
| Skip tăng do feature condition | Xác nhận capability/feature flag và bảo đảm có test ở môi trường phù hợp |
| Blocked tăng do service readiness | Kiểm tra health check, deployment, dependency và retry policy của setup |
| Blocked tăng do dữ liệu | Kiểm tra fixture, seed, quyền và cleanup |
| Not run tăng | Kiểm tra workflow trigger, job dependency, cancellation và shard dispatch |
| Quarantine quá hạn | Giao owner, review rủi ro, gia hạn có lý do hoặc lập kế hoạch khôi phục |
| Quarantine lane không có execution | Khôi phục lịch chạy, sửa filter/runner và cảnh báo evidence missing |

Nếu test bảo vệ hành vi quan trọng, quarantine kéo dài có thể cần kiểm soát thay thế hoặc giới hạn release. Không dùng tuổi quarantine đơn độc để tự động khôi phục hoặc xóa test.

## 14. Quy trình review định kỳ

Một buổi review vận hành có thể đi theo thứ tự:

1. Xác nhận phạm vi và mẫu số của kỳ báo cáo.
2. So sánh skipped, blocked, not run và infra error với baseline.
3. Xem reason code và các nhóm có thay đổi lớn.
4. Kiểm tra test quan trọng bị skip hoặc blocked.
5. Review danh sách quarantine theo tuổi, owner, expiry và lần chạy gần nhất.
6. Xác minh quarantine lane có execution và evidence đầy đủ.
7. Giao hành động cho đúng owner, có thời hạn và tiêu chí hoàn thành.
8. Theo dõi action từ kỳ trước và cập nhật quyết định rủi ro.

Có thể review chỉ số tổng hợp hằng tuần và xem từng mục quarantine quá hạn trong buổi triage. Với suite có release thường xuyên hoặc rủi ro cao, tần suất review cần dày hơn.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gộp skipped, blocked và not run | Không biết test bị bỏ qua hay không thể chạy | Dùng trạng thái và reason code riêng |
| Dùng tổng số test definition làm mẫu số execution | Sai lệch khi parameterize hoặc chạy nhiều môi trường | Tính theo planned test instances/executions |
| Coi quarantine là skipped | Mất kết quả thực của test vẫn chạy trong monitoring lane | Tách quarantine governance khỏi execution outcome |
| Không lưu reason code | Dashboard có tỷ lệ nhưng không chỉ ra hành động | Chuẩn hóa mã lý do và owner |
| Chỉ nhìn tuổi trung bình quarantine | Một số mục tồn đọng lâu bị che khuất | Xem median, P90 và age buckets |
| Gia hạn quarantine không giới hạn | Nợ kiểm thử tồn tại vô thời hạn | Bắt buộc owner, expiry và review rủi ro |
| Job không chạy nhưng tính là pass | Báo cáo đánh giá quá cao phạm vi kiểm thử | Ghi not run hoặc evidence missing |
| Tự động khôi phục sau một lần pass | Test chưa ổn định quay lại gate | Dùng exit criteria dựa trên nguyên nhân và nhiều điều kiện đại diện |

## 16. Tiêu chí hoàn thành

Việc đo skipped, blocked và quarantine aging có thể xem là đáng tin cậy khi:

- Các trạng thái passed, failed, skipped, blocked, not run, infra error và cancelled có định nghĩa rõ.
- Quarantine được mô hình hóa như trạng thái quản trị riêng, không trộn với kết quả execution.
- Planned executions và mẫu số của từng tỷ lệ được xác định, công bố và không đếm trùng.
- Skip/block có reason code, evidence, phạm vi và owner.
- Dashboard hiển thị số lượng, tỷ lệ, xu hướng và phân đoạn theo test/environment/pipeline.
- Mỗi quarantine có created_at, owner, issue, expiry, execution policy và exit criteria.
- Quarantine age, age buckets, expired/ownerless count và execution coverage được theo dõi.
- Job không chạy hoặc thiếu report được thể hiện là thiếu quan sát, không phải pass.
- Hành động xử lý có người phụ trách, thời hạn và tiêu chí xác minh; rủi ro của quarantine kéo dài được xem xét.

Hãy lấy một test run gần đây và đối chiếu số planned executions với toàn bộ trạng thái cuối; sau đó chọn một test đang quarantine để kiểm tra owner, tuổi, expiry, lần chạy gần nhất và evidence. Nếu các tỷ lệ có mẫu số rõ, trạng thái không chồng lấn và mọi mục quarantine đều có lịch theo dõi cùng đường ra cụ thể, nhóm có thể đánh giá đúng phần kiểm thử đang bị bỏ qua và chủ động khôi phục năng lực bảo vệ của test suite.
