# Ghi lại giới hạn kiểm tra và điều kiện đóng lỗi

Một báo cáo test chỉ ghi “đã kiểm thử” hoặc “không còn lỗi mở” chưa đủ để kết luận sản phẩm đã được xác nhận. Test có thể chỉ chạy trên một browser, một loại dữ liệu hoặc một cấu hình môi trường; một dependency có thể chưa sẵn sàng; một luồng hiếm có thể chưa được kiểm tra. Tương tự, developer sửa code xong không có nghĩa defect đã được xác minh và có thể đóng.

**Ghi lại giới hạn kiểm tra và điều kiện đóng lỗi** là việc mô tả rõ phạm vi đã kiểm tra, phần chưa kiểm tra, ràng buộc ảnh hưởng đến độ tin cậy của kết quả, rủi ro còn lại và bằng chứng cần có trước khi chuyển defect sang trạng thái đóng. Hai nội dung này giúp người đọc hiểu kết luận test trong đúng bối cảnh và giúp nhóm quyết định đóng, hoãn, chấp nhận rủi ro hoặc mở lại defect một cách nhất quán.

Bài học này hướng dẫn cách lập sổ ghi giới hạn kiểm tra, phân biệt “không kiểm tra” với “đã kiểm tra và pass”, mô tả tác động của giới hạn, thiết lập tiêu chí đóng lỗi theo từng cách xử lý, tổ chức retest và regression, lưu evidence, quản lý ngoại lệ và báo cáo rủi ro tồn dư.

Sau bài học, người học có thể:

- Phân biệt test scope, test limitation, exclusion, assumption và residual risk.
- Ghi lại những gì đã kiểm tra, chưa kiểm tra và lý do.
- Mô tả tác động của giới hạn tới kết luận test và quyết định release.
- Xác định owner, biện pháp giảm thiểu và thời hạn xử lý rủi ro.
- Phân biệt trạng thái sửa lỗi với trạng thái xác minh và đóng defect.
- Xây dựng điều kiện đóng lỗi có thể kiểm chứng.
- Chuẩn bị retest theo build, environment, data và reproduction steps.
- Chọn regression scope theo vùng ảnh hưởng và mức rủi ro.
- Xử lý defect không tái hiện, duplicate, deferred, won't fix và known issue.
- Lưu bằng chứng đóng lỗi và điều kiện mở lại.
- Theo dõi defect aging, reopen rate, deferred risk và test limitation theo release.

## 1. Vì sao phải ghi giới hạn kiểm tra?

Mọi đợt kiểm thử đều có ranh giới. Nhóm có thể chỉ kiểm tra một số browser, chưa có dữ liệu đủ lớn, chưa kết nối được hệ thống bên thứ ba hoặc chưa chạy performance test trong điều kiện production-like. Những giới hạn này không nhất thiết làm kết quả vô giá trị, nhưng phải được nêu rõ để người ra quyết định không hiểu rộng hơn bằng chứng thực tế.

Ví dụ, nhóm kiểm tra luồng thanh toán trên Chrome và Firefox nhưng chưa kiểm tra Safari. Kết luận chính xác là luồng đã được xác minh trên hai browser trong phiên bản và cấu hình đã ghi nhận. Không thể suy rộng rằng mọi browser đều hoạt động.

Tương tự, nếu một defect được sửa nhưng chưa chạy lại test do môi trường staging đang lỗi, defect chưa có bằng chứng retest. Trạng thái “code đã sửa” và “đã xác minh sửa đúng” phải được thể hiện riêng.

### 1.1. Giới hạn không phải lúc nào cũng là lỗi

Một số giới hạn là quyết định có chủ đích:

- Test scope của pull request chỉ gồm unit và component test.
- Một browser cũ đã hết hỗ trợ theo policy.
- Performance test được lên lịch ở môi trường chuyên dụng.
- Một test phá hủy dữ liệu chỉ chạy trong sandbox.
- Một dependency ngoài chưa cấp sandbox account.

Một số giới hạn phát sinh ngoài kế hoạch:

- Runner hết tài nguyên.
- Service test không khởi động.
- Test data không được chuẩn bị.
- License của công cụ hết hạn.
- Report bị mất khi job bị kill.

Cả hai loại đều cần ghi lại. Khác biệt nằm ở owner, lý do và hành động tiếp theo.

### 1.2. Giới hạn không được biến thành kết quả pass

Nếu test chưa chạy, trạng thái phải thể hiện chưa chạy hoặc không áp dụng theo policy. Không chuyển test chưa chạy thành pass chỉ vì không có failure report.

Một báo cáo đáng tin cậy phân biệt:

- Đã chạy và pass.
- Đã chạy và fail.
- Bị skip có lý do.
- Chưa chạy do giới hạn.
- Không áp dụng theo scope đã duyệt.
- Kết quả không đủ bằng chứng để kết luận.

### 1.3. Đóng defect cần bằng chứng

Defect chỉ nên đóng khi có một disposition hợp lệ và điều kiện tương ứng được đáp ứng. Với defect đã sửa, thường cần retest pass và regression phù hợp. Với defect được chấp nhận hoặc hoãn, cần quyết định có thẩm quyền, lý do, phạm vi ảnh hưởng và ngày xem xét lại.

## 2. Thuật ngữ và ranh giới cần thống nhất

Các thuật ngữ dưới đây thường bị dùng thay thế cho nhau nhưng có ý nghĩa khác nhau.

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| Test scope | Phần sản phẩm và behavior được cam kết kiểm tra | API checkout và luồng tạo đơn |
| Test coverage | Phần requirement, code, risk hoặc scenario được test bao phủ | 18/20 acceptance criteria |
| Limitation | Ràng buộc làm giảm khả năng hoặc độ sâu kiểm tra | Không có thiết bị iOS thật |
| Exclusion | Phần được loại khỏi scope theo quyết định | Không kiểm tra browser đã hết hỗ trợ |
| Assumption | Điều kiện được tạm coi là đúng để tiến hành test | Sandbox gateway phản ánh contract hiện hành |
| Constraint | Giới hạn nguồn lực, thời gian, công cụ hoặc quyền truy cập | Chỉ có một runner mobile |
| Residual risk | Rủi ro còn lại sau test và biện pháp giảm thiểu | Có thể còn lỗi trên Safari |
| Waiver | Ngoại lệ được người có thẩm quyền chấp thuận | Cho phép phát hành với known issue |
| Closure criteria | Điều kiện cần đạt để đóng defect | Retest pass, regression pass và evidence đầy đủ |

### 2.1. Limitation và exclusion

Limitation mô tả điều gì cản trở hoặc giới hạn việc kiểm tra. Exclusion là quyết định loại một phần khỏi phạm vi.

Ví dụ:

- “Không có thiết bị iOS 17 thật” là limitation.
- “iOS 17 không thuộc support matrix của release này” là exclusion nếu đã được phê duyệt.

Một limitation có thể dẫn đến exclusion tạm thời, nhưng không tự động biến thành exclusion được duyệt.

### 2.2. Limitation và defect

Limitation thuộc khả năng xác minh của đợt test. Defect là sai lệch của sản phẩm so với requirement, contract hoặc expected behavior.

Ví dụ, không truy cập được payment sandbox là limitation của test environment; API thanh toán trả sai status khi sandbox hoạt động là defect của sản phẩm hoặc tích hợp.

Không tạo defect sản phẩm chỉ từ một limitation môi trường nếu chưa có bằng chứng sản phẩm sai. Có thể tạo issue riêng cho test infrastructure.

### 2.3. Resolved và closed

Resolved thường có nghĩa nhóm phát triển đã áp dụng cách xử lý hoặc cho rằng vấn đề đã được giải quyết. Closed có nghĩa quy trình xác minh và disposition đã hoàn tất theo policy.

Với workflow có trạng thái riêng, chỉ chuyển sang closed khi closure criteria tương ứng được đáp ứng.

## 3. Ghi giới hạn từ lúc lập kế hoạch test

Không nên chờ tới cuối đợt test mới nhớ lại điều gì chưa được kiểm tra. Giới hạn nên được nhận diện trong planning và cập nhật khi execution phát sinh thay đổi.

### 3.1. Kiểm tra theo các chiều

Khi lập kế hoạch, xem xét:

- Requirement và business flow.
- Platform, browser, OS và device.
- API version và integration dependency.
- Database engine, schema và migration.
- Test data, account và quyền truy cập.
- Load, concurrency và duration.
- Security role và trust boundary.
- Locale, timezone và encoding.
- Accessibility và usability.
- Môi trường, network và feature flag.
- Thời gian, runner capacity và tool license.

Không phải dự án nào cũng cần mọi chiều. Chọn theo risk profile và ghi rõ chiều nào nằm ngoài scope.

### 3.2. Xác định lý do giới hạn

Lý do nên cụ thể:

- Thiếu thiết bị hoặc browser version.
- Không có sandbox/test account.
- Dữ liệu giả lập chưa bao phủ volume cần thiết.
- Dependency không hỗ trợ fault injection.
- Môi trường không production-like.
- Thời gian release không đủ cho full regression.
- Test automation chưa hỗ trợ scenario.
- Không có quyền truy cập log hoặc metric cần thiết.

Tránh ghi “do hạn chế kỹ thuật” nếu có thể chỉ ra điều kiện cụ thể.

### 3.3. Phân loại thời điểm phát sinh

Ghi rõ giới hạn là:

- Planned: đã biết và được đưa vào kế hoạch.
- Emergent: phát sinh trong khi chạy.
- Accepted: đã được người có thẩm quyền chấp thuận.
- Resolved: đã có biện pháp loại bỏ giới hạn.
- Carried forward: tiếp tục tồn tại sang đợt/release sau.

Thời điểm phát sinh giúp đánh giá liệu nhóm có cơ hội giảm thiểu trước khi test hay không.

## 4. Các nhóm giới hạn kiểm tra thường gặp

### 4.1. Giới hạn về phạm vi sản phẩm

Ví dụ:

- Chỉ kiểm tra một module hoặc một service.
- Chưa kiểm tra luồng end-to-end xuyên nhiều hệ thống.
- Chỉ kiểm tra happy path, chưa kiểm tra edge case.
- Chưa xác minh migration từ phiên bản cũ.
- Chưa kiểm tra tương thích ngược.

Ghi requirement, module, endpoint hoặc workflow bị ảnh hưởng và những behavior vẫn chưa được xác minh.

### 4.2. Giới hạn về nền tảng và thiết bị

Ví dụ:

- Chỉ có Chromium, chưa có Firefox/WebKit.
- Chỉ test desktop, chưa test mobile.
- Không có thiết bị thật cho camera, GPS hoặc push notification.
- Chỉ chạy trên một OS image.

Ghi chính xác version và cấu hình đã chạy. Không viết chung “đã test cross-browser” nếu chỉ chạy một browser.

### 4.3. Giới hạn về dữ liệu

Ví dụ:

- Chỉ có dữ liệu nhỏ, chưa có dataset quy mô lớn.
- Chưa có dữ liệu tiếng Việt có dấu hoặc Unicode edge cases.
- Không có dữ liệu lịch sử đủ lâu.
- Test account không đại diện cho role thực tế.
- Dataset đã được mask làm mất một số đặc tính.

Ghi dataset version, số lượng, nguồn, đặc tính được bao phủ và đặc tính còn thiếu.

### 4.4. Giới hạn về môi trường và dependency

Ví dụ:

- Sandbox bên thứ ba không ổn định.
- Không có môi trường multi-region.
- Service test dùng mock thay vì dependency thật.
- Không thể mô phỏng network latency hoặc packet loss.
- Cấu hình TLS, DNS hoặc proxy khác production.

Nêu rõ dependency nào được mock, stub hoặc dùng thật; kết luận chỉ áp dụng trong ranh giới đó.

### 4.5. Giới hạn về hiệu năng và tải

Ví dụ:

- Chỉ chạy 100 virtual users trong khi mục tiêu là 1.000.
- Measurement window quá ngắn.
- Không kiểm tra soak test.
- Load generator bị bão hòa.
- Không có metric từ database hoặc queue.

Ghi workload thực tế, target workload, thời gian đo và lý do chênh lệch. Không gọi một lần smoke load là performance validation đầy đủ.

### 4.6. Giới hạn về security và quyền truy cập

Ví dụ:

- Không có account với quyền admin hoặc cross-tenant.
- Không chạy penetration test trong môi trường production.
- Scanner không truy cập được một số image registry.
- Không thể xác minh một số control do thiếu audit log.

Ghi control nào chưa được kiểm tra, scanner/profile nào đã chạy và giới hạn có ảnh hưởng đến security gate hay không.

### 4.7. Giới hạn về automation và bằng chứng

Ví dụ:

- Scenario chỉ chạy manual.
- Test framework không capture browser trace.
- Một số job không upload report khi runner bị kill.
- Không có correlation ID giữa test và service log.
- Test không deterministic do clock hoặc external dependency.

Phân biệt giới hạn của test harness với giới hạn của sản phẩm.

## 5. Đánh giá tác động của giới hạn

Một giới hạn chỉ có ý nghĩa quản lý khi biết nó ảnh hưởng tới kết luận hoặc quyết định nào.

### 5.1. Đánh giá theo risk

Xem xét:

- Khả năng lỗi tồn tại trong vùng chưa test.
- Mức độ ảnh hưởng tới người dùng hoặc dữ liệu.
- Khả năng phát hiện lỗi sau release.
- Khả năng rollback hoặc khắc phục.
- Mức độ tin cậy của biện pháp thay thế.
- Thời gian giới hạn còn tồn tại.

Không đánh đồng “chưa test” với “chắc chắn có lỗi”. Ghi nhận đây là vùng chưa được xác minh và đánh giá rủi ro dựa trên tác động có thể xảy ra.

### 5.2. Thang tác động tham khảo

| Mức | Ý nghĩa | Ví dụ |
|---|---|---|
| Critical | Có thể ảnh hưởng dữ liệu, bảo mật hoặc giao dịch cốt lõi | Chưa xác minh authorization giữa tenant |
| High | Có thể làm hỏng luồng quan trọng hoặc nhiều người dùng | Chưa kiểm tra migration của dữ liệu lớn |
| Medium | Ảnh hưởng một nhóm platform hoặc scenario | Chưa test Firefox ESR |
| Low | Ảnh hưởng nhỏ, có workaround rõ | Chưa xác minh một định dạng hiển thị ít dùng |

Thang này là tham khảo; dùng severity/risk taxonomy của tổ chức nếu đã có.

### 5.3. Tách impact khỏi likelihood

Một vùng chưa test có impact cao nhưng likelihood thấp vẫn có thể cần theo dõi. Ghi riêng hai yếu tố và rationale. Tránh tạo một nhãn “medium risk” mà không giải thích cách chấm.

### 5.4. Đánh giá khả năng phát hiện sau release

Nếu monitoring, alert hoặc support có thể phát hiện lỗi nhanh, residual risk có thể được giảm một phần. Tuy nhiên, monitoring không thay thế test cho các lỗi gây mất dữ liệu hoặc vi phạm bảo mật khó khôi phục.

### 5.5. Nêu giới hạn của kết luận

Ví dụ cách viết tốt:

> Luồng tạo đơn đã được kiểm tra trên Chrome 131 và Firefox 132 với dataset checkout-v4 trong staging. Chưa kiểm tra Safari và mobile viewport do không có runner tương ứng. Kết quả pass chỉ xác nhận hai browser đã nêu; khả năng tương thích trên Safari/mobile vẫn là rủi ro chưa được xác minh.

Cách viết này cho biết bằng chứng hiện có và phần không thể kết luận.

## 6. Sổ ghi giới hạn kiểm tra

Nên quản lý limitation như một record có owner và trạng thái, thay vì chỉ để trong đoạn văn cuối báo cáo.

### 6.1. Trường thông tin nên có

| Trường | Nội dung |
|---|---|
| Limitation ID | Định danh duy nhất |
| Release/run | Đợt test hoặc release liên quan |
| Area/requirement | Module, feature hoặc requirement bị ảnh hưởng |
| Description | Điều kiện bị giới hạn |
| Category | Scope, environment, data, platform, tool, time... |
| Planned/emergent | Có kế hoạch hay phát sinh |
| Evidence available | Những gì đã kiểm tra được |
| Not verified | Những gì chưa thể kết luận |
| Impact/risk | Ảnh hưởng và khả năng xảy ra |
| Mitigation | Biện pháp giảm thiểu |
| Owner | Người chịu trách nhiệm |
| Due/review date | Ngày xử lý hoặc xem xét lại |
| Approval | Người phê duyệt ngoại lệ nếu có |
| Status | Open, mitigated, accepted, resolved, carried forward |

### 6.2. Ví dụ limitation record

~~~yaml
limitation_id: LIM-042
release: checkout-4.8
area: browser-compatibility
category: platform
type: emergent
description: "Không có runner Safari trong cửa sổ kiểm thử release"
verified:
  - "Checkout flow trên Chromium 131"
  - "Checkout flow trên Firefox 132"
not_verified:
  - "Checkout flow trên Safari"
impact: "Có thể còn lỗi layout hoặc browser-specific behavior trên Safari"
risk: high
mitigation:
  - "Chạy smoke test Safari trước đợt rollout tiếp theo"
  - "Theo dõi lỗi checkout theo browser telemetry"
owner: qa-platform
review_date: "2026-12-18"
approval: pending
status: open
~~~

Đây là dữ liệu giả lập. Không đưa thông tin cá nhân hoặc secret vào limitation record. Nếu release có policy bắt buộc Safari, trạng thái pending không đủ để chấp thuận phát hành.

### 6.3. Liên kết với test result

Mỗi limitation nên liên kết tới:

- Test plan và test run.
- Expected scope/selection.
- Report hoặc evidence đã có.
- Test case chưa chạy.
- Defect/issue liên quan nếu có.
- Quyết định release hoặc waiver.

### 6.4. Cập nhật trạng thái limitation

Một limitation có thể chuyển:

- Open: chưa có biện pháp xử lý.
- Mitigated: đã giảm tác động nhưng chưa loại bỏ.
- Accepted: residual risk được chấp thuận theo thẩm quyền.
- Resolved: điều kiện cản trở đã được loại bỏ và test bổ sung hoàn tất.
- Carried forward: tiếp tục tồn tại ở release sau.

Accepted không có nghĩa limitation biến mất. Vẫn phải theo dõi tới khi resolved hoặc hết hiệu lực theo policy.

## 7. Viết limitation rõ ràng và có thể hành động

Một ghi chú tốt không chỉ nêu “không test được”. Nó cần chỉ ra điều kiện, tác động, phạm vi và hành động tiếp theo.

### 7.1. Cấu trúc câu

Có thể dùng mẫu:

> Không thể kiểm tra [scenario/platform/dependency] trong [run/environment] do [nguyên nhân]. Đã xác minh [phạm vi thực tế]. Chưa xác minh [phần còn thiếu]. Điều này ảnh hưởng tới [risk/requirement]. [Owner] sẽ [mitigation/action] trước [date/release]. Quyết định chấp nhận residual risk thuộc [approver].

### 7.2. Tránh cách ghi mơ hồ

| Cách ghi yếu | Cách ghi tốt hơn |
|---|---|
| Không test mobile | Đã test Android Chrome; chưa có iOS Safari runner |
| Data không đủ | Dataset có 500 record, chưa đạt mục tiêu 100.000 record |
| API test không đầy đủ | Chưa test rate limit và retry behavior của endpoint |
| Performance chưa tốt | Chưa chạy soak test; chỉ có load test 15 phút |
| Một số test skip | 7 test được chọn bị skip do sandbox payment không khả dụng |
| Môi trường khác production | Staging dùng DB PostgreSQL 15; production đang ở PostgreSQL 16 |

### 7.3. Tách fact, assumption và assessment

- Fact: runner không có Safari.
- Assumption: behavior trên WebKit có thể tương tự Chromium ở một số CSS feature.
- Assessment: vẫn có rủi ro browser-specific behavior chưa được xác minh.

Không viết assumption như thể đó là bằng chứng.

### 7.4. Ghi cả biện pháp giảm thiểu

Mitigation có thể gồm:

- Thêm smoke test ở đợt kế tiếp.
- Theo dõi metric hoặc error rate.
- Giới hạn rollout.
- Bật feature flag để tắt luồng.
- Giữ rollback plan.
- Bổ sung test data hoặc runner.
- Yêu cầu manual verification.

Mitigation cần owner và thời hạn. Một câu “sẽ theo dõi” không có người chịu trách nhiệm hoặc tiêu chí cảnh báo là chưa đủ.

## 8. Từ limitation đến quyết định release

Test report cung cấp bằng chứng; release decision cần cân nhắc risk và policy.

### 8.1. Các câu hỏi trước khi chấp nhận giới hạn

1. Phần nào chưa được xác minh?
2. Requirement hoặc user segment nào bị ảnh hưởng?
3. Có bằng chứng thay thế đáng tin cậy không?
4. Có workaround hoặc containment không?
5. Ai có thẩm quyền chấp nhận residual risk?
6. Risk được chấp nhận tới thời điểm nào?
7. Có điều kiện nào buộc phải dừng release?

### 8.2. Không tự chấp nhận risk thay người có thẩm quyền

Tester có thể mô tả và đánh giá kỹ thuật. Việc chấp nhận risk release phải theo governance của tổ chức, thường thuộc product owner, service owner, security owner hoặc release authority tùy loại rủi ro.

### 8.3. Điều kiện không được waiver tùy tiện

Ví dụ:

- Vi phạm pháp lý hoặc chính sách dữ liệu.
- Critical security control chưa được xác minh.
- Rủi ro mất dữ liệu không có biện pháp phục hồi.
- Release gate bắt buộc theo hợp đồng.
- Không có cách rollback hoặc containment cho thay đổi nguy hiểm.

Waiver phải tuân theo policy; không dùng chữ ký ngoại lệ để bỏ qua control bắt buộc không thể miễn trừ.

### 8.4. Ghi quyết định

Quyết định release nên liên kết tới limitation ID, risk rationale, approver, expiry date, mitigation và điều kiện dừng rollout.

## 9. Vòng đời defect và ý nghĩa trạng thái

Defect workflow có thể khác nhau giữa Jira, Azure DevOps hoặc công cụ nội bộ. Dù tên trạng thái khác nhau, cần phân biệt rõ xử lý code và xác minh kết quả.

### 9.1. Trạng thái tham khảo

| Trạng thái | Ý nghĩa |
|---|---|
| New/Open | Defect được ghi nhận, chưa xử lý |
| Triaged | Đã xác nhận, phân loại severity/priority và owner |
| In Progress | Đang điều tra hoặc sửa |
| Resolved/Fixed | Đã áp dụng thay đổi hoặc có disposition |
| Ready for Retest | Bản sửa đã có trong build/environment để QA xác minh |
| Verified | Retest và regression yêu cầu đã đạt |
| Closed | Điều kiện đóng theo disposition đã hoàn tất |
| Reopened | Bằng chứng mới cho thấy lỗi còn tồn tại hoặc tái xuất hiện |
| Deferred | Hoãn xử lý tới thời điểm/release khác |
| Rejected/Invalid | Không phải defect theo requirement hoặc evidence |
| Duplicate | Trùng với defect khác |
| Cannot Reproduce | Chưa tái hiện được sau quy trình điều tra đã ghi |

Không phải tổ chức nào cũng có tất cả trạng thái. Nếu workflow chỉ có Resolved và Closed, định nghĩa rõ các bước xác minh trước khi dùng chúng.

### 9.2. Resolved không đồng nghĩa verified

Resolved có thể chỉ phản ánh developer đã sửa code. QA vẫn cần xác minh trên đúng build và environment. Nếu test không thể chạy, giữ trạng thái chờ xác minh hoặc ghi ngoại lệ theo policy.

### 9.3. Closed là kết quả của một disposition

Defect có thể được đóng theo nhiều disposition:

- Fixed and verified.
- Duplicate linked to canonical defect.
- Invalid/not a defect with rationale.
- Cannot reproduce after documented investigation, if policy permits.
- Won't fix with approved risk acceptance.
- Deferred into a tracked future item, if workflow permits closure of the current ticket.

Không dùng một tiêu chí duy nhất cho mọi disposition.

## 10. Điều kiện đóng lỗi cho defect đã sửa

Đây là trường hợp phổ biến nhất. Một defect chỉ nên đóng sau khi bản sửa được xác minh trong điều kiện phù hợp.

### 10.1. Điều kiện bắt buộc

- Defect có expected và actual rõ ràng.
- Root cause hoặc phạm vi sửa được ghi nhận đủ để xác định test.
- Bản sửa có trong build/version được kiểm tra.
- Environment đáp ứng precondition.
- Reproduction steps hoặc test case liên quan được chạy lại.
- Retest đạt expected result.
- Regression liên quan không phát hiện side effect.
- Evidence được lưu và liên kết với defect.
- Không còn blocker hoặc failure liên quan chưa được giải quyết.
- Người có trách nhiệm xác nhận kết quả theo workflow.

### 10.2. Kiểm tra đúng build

Ghi commit, build ID, package/image digest hoặc version đã deploy. Nếu QA kiểm tra một build cũ hơn build chứa fix, kết quả pass không xác minh được bản sửa.

### 10.3. Kiểm tra đúng môi trường

Ghi environment, config, feature flag, browser/runtime và dependency version. Nếu defect chỉ xảy ra trên một cấu hình, retest phải dùng cấu hình tương ứng hoặc giải thích rõ vì sao không thể.

### 10.4. Reproduction steps phải được xác nhận

Nếu defect ban đầu có thể tái hiện, chạy lại đúng steps và xác nhận lỗi không còn. Nếu không thể tái hiện trên build mới, ghi dữ liệu đầu vào, điều kiện và evidence để chứng minh.

### 10.5. Regression có phạm vi phù hợp

Không phải defect nào cũng yêu cầu full regression. Tuy nhiên, phải chạy các test liên quan tới vùng code, dependency, data contract và workflow bị ảnh hưởng. Lý do chọn regression scope cần truy vết được.

### 10.6. Không đóng chỉ vì developer báo fixed

Developer có thể cung cấp commit và unit test evidence. QA vẫn cần xác minh behavior theo acceptance criteria hoặc test case độc lập. Với quy trình cho phép developer self-verify, phải ghi rõ policy và mức kiểm soát bổ sung.

## 11. Chuẩn bị retest

Retest có chất lượng bắt đầu từ việc chuẩn bị đúng điều kiện.

### 11.1. Xác nhận bản sửa đã sẵn sàng

Kiểm tra:

- Fix commit đã merge hoặc được build.
- Build pipeline thành công.
- Artifact đúng version được deploy vào environment.
- Feature flag/config đúng.
- Migration hoặc cache invalidation đã hoàn tất.
- Dependency liên quan đang hoạt động.

Nếu một điều kiện chưa đạt, không ghi retest pass; đánh dấu blocked hoặc unable to execute với reason.

### 11.2. Tái tạo điều kiện ban đầu

Dùng cùng:

- Test data hoặc data reference.
- User role/permission.
- Browser/device/runtime.
- Locale/timezone.
- Feature flag.
- API version.
- Network/dependency condition nếu có liên quan.

Nếu điều kiện thay đổi, ghi rõ khác biệt và ảnh hưởng tới độ tin cậy của retest.

### 11.3. Làm sạch state có kiểm soát

Một số defect phụ thuộc dữ liệu tồn tại trước đó hoặc cache. Reset test data theo namespace/owner, không xóa dữ liệu dùng chung. Ghi fixture version và cleanup result.

### 11.4. Xác định expected result trước khi chạy

Không thay expected sau khi nhìn thấy actual để làm test pass. Nếu requirement thay đổi, cập nhật requirement/test case theo quy trình change control rồi mới đánh giá defect.

## 12. Thực hiện retest và lưu bằng chứng

### 12.1. Retest trực tiếp

Chạy đúng reproduction steps hoặc test case ban đầu. Ghi:

- Defect ID.
- Test ID.
- Build/commit.
- Environment/config.
- Data reference.
- Start/end time.
- Expected và actual.
- Result.
- Evidence links.

### 12.2. Retest pass

Khi expected behavior đạt:

- Lưu report hoặc execution result.
- Lưu screenshot/log/API evidence nếu phù hợp.
- Ghi build và environment.
- Đính kèm test run ID.
- Chuyển trạng thái sang Verified hoặc bước tương ứng trong workflow.

### 12.3. Retest fail

Nếu lỗi còn tồn tại:

- Không đóng defect.
- Giữ trạng thái fail và evidence mới.
- Ghi khác biệt so với lần trước.
- Liên kết log, request, screenshot hoặc trace.
- Chuyển lại owner xử lý hoặc Reopened theo workflow.

### 12.4. Retest blocked

Nếu không chạy được do environment/data/dependency:

- Không ghi pass hoặc fail sản phẩm.
- Ghi status blocked.
- Tạo/cập nhật limitation record.
- Nêu điều kiện cần khôi phục.
- Giữ defect ở trạng thái chờ retest.

### 12.5. Retest không tái hiện

Không tự động đóng. Kiểm tra build, data, environment, feature flag, timing và reproduction frequency. Nếu policy cho phép disposition Cannot Reproduce, cần lưu số lần thử, điều kiện, thời gian quan sát và người duyệt.

## 13. Chọn regression scope sau khi sửa lỗi

Regression nhằm phát hiện side effect do thay đổi. Phạm vi cần dựa trên impact, không chỉ chạy lại đúng test case gây defect.

### 13.1. Xác định vùng ảnh hưởng

Xem xét:

- File/module được sửa.
- Public API hoặc contract thay đổi.
- Shared library hoặc common component.
- Database schema/query/index.
- Cache, queue và async flow.
- Authorization/permission.
- Feature flag và configuration.
- Consumer/provider liên quan.
- Build/package/deployment behavior.

### 13.2. Các tầng regression

| Tầng | Khi phù hợp | Ví dụ |
|---|---|---|
| Local/targeted | Thay đổi nhỏ, vùng ảnh hưởng hẹp | Test method và class liên quan |
| Component | Logic trong một module/service | Service tests và repository tests |
| Integration | Contract hoặc dependency bị ảnh hưởng | API/database/message integration |
| Workflow/E2E | User journey hoặc nhiều service liên quan | Checkout end-to-end |
| Full regression | Thay đổi rộng hoặc release gate yêu cầu | Toàn bộ suite bắt buộc |

### 13.3. Risk-based selection

Chọn test dựa trên:

- Mức nghiêm trọng của defect gốc.
- Khả năng tái xuất hiện.
- Độ phức tạp của thay đổi.
- Số consumer/dependency.
- Lịch sử defect trong vùng code.
- Mức độ quan trọng của workflow.
- Khả năng phát hiện lỗi sau release.

Ghi lý do nếu không chạy full regression.

### 13.4. Regression pass không thay thế retest

Retest chứng minh defect cụ thể đã được xử lý. Regression kiểm tra vùng lân cận không bị ảnh hưởng. Một bên pass không tự động thay thế bên còn lại.

### 13.5. Regression fail khác defect gốc

Nếu regression phát hiện lỗi mới, tạo defect riêng hoặc liên kết với defect gốc theo root cause. Không gộp mọi failure vào ticket sửa ban đầu nếu chúng có behavior, owner hoặc release impact khác nhau.

## 14. Ma trận điều kiện đóng theo disposition

Điều kiện đóng phụ thuộc lý do kết thúc defect.

| Disposition | Điều kiện đóng tối thiểu | Evidence/approval |
|---|---|---|
| Fixed and verified | Retest pass trên build chứa fix; regression yêu cầu pass | Test run, build ID, evidence |
| Duplicate | Xác định canonical defect còn theo dõi; phạm vi trùng được giải thích | Link ticket gốc, mapping affected versions |
| Invalid/not a defect | Requirement/contract và actual được đối chiếu; có rationale | Evidence và triage decision |
| Cannot reproduce | Đã thử theo quy trình có ghi nhận; điều kiện và giới hạn rõ; policy cho phép | Attempt history, environment/data, approver nếu cần |
| Won't fix | Có quyết định sản phẩm được duyệt và residual risk được chấp nhận | Approver, rationale, impact, workaround |
| Deferred | Có owner, target release/date và issue theo dõi; risk được chấp nhận | Linked backlog item, review date, approver |
| Not applicable | Requirement hoặc scenario không áp dụng theo scope đã duyệt | Scope reference và approval |

### 14.1. Fixed and verified

Đây là disposition yêu cầu bằng chứng kỹ thuật rõ nhất. Không đóng nếu retest blocked, report thiếu hoặc test chạy trên build chưa chứa fix.

### 14.2. Duplicate

Ticket duplicate có thể được đóng khi liên kết tới ticket canonical còn hoạt động và ticket canonical bao phủ cùng root cause, affected version và behavior. Nếu ticket gốc đã closed nhưng defect tái xuất hiện ở version khác, cân nhắc mở defect mới hoặc reopen theo policy.

### 14.3. Invalid/not a defect

Cần chỉ ra requirement hoặc expected behavior nào được dùng làm chuẩn. “Không tái hiện được” không đồng nghĩa “không phải defect”. Phải có rationale và bằng chứng phù hợp.

### 14.4. Cannot reproduce

Chỉ dùng khi đã thực hiện đủ nỗ lực tái hiện theo policy. Ghi số attempt, khoảng thời gian, environment, data, build và log. Nếu lỗi có impact cao hoặc intermittent, có thể cần giữ trạng thái monitoring thay vì đóng ngay.

### 14.5. Won't fix và deferred

Hai trạng thái này không có nghĩa lỗi đã được sửa. Ticket chỉ đóng hoặc chuyển trạng thái kết thúc nếu quy trình cho phép và có risk acceptance đúng thẩm quyền. Phải có owner, workaround, expiry/review date và linked follow-up item.

## 15. Xác định điều kiện mở lại defect

Đóng lỗi không phải hành động vĩnh viễn nếu bằng chứng mới cho thấy kết luận trước đó không còn đúng.

### 15.1. Trường hợp cần reopen

- Retest trên build chứa fix vẫn tái hiện lỗi.
- Regression phát hiện cùng behavior sai ở luồng liên quan.
- Lỗi tái xuất hiện ở release/version mới.
- Fix chỉ xử lý một nhánh nhưng acceptance criteria yêu cầu nhiều nhánh.
- Evidence cho thấy defect bị đóng nhầm hoặc ticket canonical không bao phủ.
- Waiver hết hạn nhưng risk chưa được xử lý.
- Workaround không còn hoạt động sau thay đổi môi trường.

### 15.2. Trường hợp nên tạo defect mới

Tạo ticket mới khi behavior hoặc root cause khác, affected component khác hoặc issue không thuộc phạm vi ticket cũ. Liên kết ticket mới với defect cũ để giữ lịch sử.

### 15.3. Reopen cần evidence

Ghi build, environment, steps, expected/actual và evidence mới. Không chỉ đổi status sang Reopened mà không giải thích trigger.

### 15.4. Theo dõi reopen rate

Reopen rate cao có thể cho thấy:

- Closure criteria mơ hồ.
- Retest chưa đúng environment.
- Regression scope quá hẹp.
- Fix chưa giải quyết root cause.
- Test data không tái lập.
- Defect được đóng do áp lực tiến độ.

Dùng metric để cải thiện quy trình, không chỉ đánh giá cá nhân.

## 16. Ngoại lệ, waiver và known issue

Một số defect không thể sửa trước release. Khi đó, phải ghi nhận quyết định và điều kiện chấp nhận rủi ro.

### 16.1. Waiver cần có nội dung

- Defect/limitation ID.
- Mô tả behavior và affected user/flow.
- Severity và residual risk.
- Lý do chưa xử lý.
- Workaround/containment.
- Monitoring/alert.
- Owner chịu trách nhiệm.
- Người phê duyệt.
- Phạm vi release/version.
- Expiry hoặc review date.
- Điều kiện buộc rollback hoặc dừng rollout.

### 16.2. Waiver không phải evidence fix

Nếu defect được waiver, ghi rõ trạng thái là accepted risk hoặc deferred theo workflow. Không gắn disposition fixed/verified.

### 16.3. Known issue trong release note

Known issue nên mô tả:

- Behavior bị ảnh hưởng.
- Điều kiện xảy ra.
- User impact.
- Workaround.
- Version/area áp dụng.
- Trạng thái xử lý hoặc link theo dõi.

Không công bố thông tin nhạy cảm hoặc chi tiết bảo mật có thể gây rủi ro.

### 16.4. Expiry và review

Waiver không nên tồn tại vô thời hạn. Khi tới review date, owner phải đánh giá lại risk, mitigation và kế hoạch fix. Waiver hết hạn mà chưa gia hạn hợp lệ cần được đưa lại vào release gate.

## 17. Phân loại severity, priority và closure policy

Severity và priority giúp triage; chúng không thay thế closure criteria.

### 17.1. Severity

Severity mô tả mức độ tác động của defect:

- Critical: mất dữ liệu, vi phạm bảo mật nghiêm trọng, giao dịch cốt lõi không hoạt động.
- High: chức năng chính bị hỏng, không có workaround phù hợp.
- Medium: một phần behavior bị ảnh hưởng, có workaround.
- Low: ảnh hưởng nhỏ hoặc lỗi hiển thị ít tác động.

Dùng taxonomy chính thức của tổ chức nếu có.

### 17.2. Priority

Priority mô tả thứ tự xử lý theo business urgency, release timing, dependency và resource. Defect severity thấp vẫn có thể priority cao nếu chặn release hoặc ảnh hưởng khách hàng quan trọng.

### 17.3. Closure criteria theo severity

Severity cao có thể yêu cầu:

- Retest độc lập bởi người khác.
- Regression rộng hơn.
- Evidence bổ sung.
- Approval từ service/security owner.
- Monitoring sau release.
- Rollback plan.

Không tự động đóng Critical chỉ vì một test case pass.

### 17.4. Severity không thay đổi theo trạng thái

Defect không trở thành Low chỉ vì đã được sửa. Giữ severity phản ánh impact của issue gốc; có thể cập nhật nếu triage xác định impact ban đầu sai và ghi rationale.

## 18. Vai trò và trách nhiệm khi đóng lỗi

Một workflow rõ ràng giúp tránh việc cùng một người vừa sửa vừa tự kết luận không còn lỗi khi policy yêu cầu independent verification.

| Vai trò | Trách nhiệm |
|---|---|
| Reporter/tester | Ghi defect, steps, expected/actual và evidence |
| Triage owner | Xác nhận, phân loại, scope và priority |
| Developer/fix owner | Điều tra root cause, sửa và ghi build/commit |
| QA verifier | Retest, regression và cập nhật evidence |
| Product/service owner | Quyết định disposition hoặc chấp nhận residual risk theo thẩm quyền |
| Release manager | Xác nhận release gate và waiver hợp lệ |
| Security owner | Đánh giá risk/security exception khi liên quan |

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ, nhưng cần giữ rõ ai thực hiện fix, ai xác minh và ai phê duyệt risk.

## 19. Mẫu ghi nhận limitation và closure

### 19.1. Template limitation

~~~markdown
## Limitation: LIM-___

- Release/run:
- Area/requirement:
- Category:
- Planned or emergent:
- Description:
- Verified scope:
- Not verified:
- Reason:
- Impact and residual risk:
- Mitigation:
- Owner:
- Review/due date:
- Approval:
- Status:
- Evidence links:
~~~

### 19.2. Template defect closure

~~~markdown
## Defect closure: DEF-___

- Disposition:
- Original expected behavior:
- Original actual behavior:
- Fix commit/build:
- Environment/configuration:
- Reproduction steps:
- Retest result:
- Regression scope and result:
- Evidence links:
- Remaining limitations:
- Residual risk:
- Approver (if required):
- Verified by:
- Closed at:
~~~

### 19.3. Ví dụ closure cho defect đã sửa

~~~yaml
defect_id: DEF-284
disposition: fixed_and_verified
fix:
  commit: 7f3a2c1
  build: checkout-4.8.12
verification:
  environment: staging
  test_id: checkout.apply-coupon.invalid-expiry
  retest: passed
  regression:
    - checkout.apply-coupon.valid
    - checkout.total.recalculate
  result: passed
evidence:
  - "CI run CI-1842"
  - "test report: reports/checkout-regression.xml"
  - "trace: artifacts/DEF-284/trace.zip"
remaining_risk: none_identified_within_tested_scope
verified_by: qa-owner
status: closed
~~~

Đây là ví dụ giả lập. Giá trị build, commit, test run và evidence trong record thật phải trỏ tới dữ liệu thực tế. Cụm “none identified within tested scope” chỉ có nghĩa chưa phát hiện risk trong phạm vi đã kiểm tra, không khẳng định không còn rủi ro tuyệt đối.

## 20. Ví dụ xử lý một defect từ phát hiện tới đóng

Giả sử checkout cho phép áp dụng coupon đã hết hạn trong một timezone nhất định.

### 20.1. Ghi defect ban đầu

- Expected: coupon hết hạn theo timezone của campaign phải bị từ chối.
- Actual: coupon được chấp nhận ở một số thời điểm.
- Environment: staging, build 4.8.10.
- Data: campaign fixture với expiry timestamp và timezone đã ghi.
- Evidence: request/response, order summary, application log và test run ID.

### 20.2. Triage

Triage xác nhận behavior sai, severity High do có thể áp dụng ưu đãi ngoài thời hạn. Owner là checkout team. Test được bổ sung để bao phủ UTC, timezone campaign và thời điểm ngay trước/sau expiry.

### 20.3. Sửa lỗi và chuẩn bị retest

Developer sửa logic so sánh timestamp, thêm unit test và ghi commit. Build mới được deploy lên staging. QA xác nhận config timezone và fixture version khớp với reproduction.

### 20.4. Retest và regression

Retest scenario ban đầu pass. Regression chạy:

- Coupon còn hạn.
- Coupon vừa hết hạn.
- Coupon hết hạn theo timezone khác.
- Coupon không có expiry.
- Tổng tiền và discount calculation.
- Checkout API contract.

Nếu regression phát hiện lỗi khác, ghi defect riêng và liên kết root cause.

### 20.5. Đóng defect

Chỉ chuyển Closed sau khi:

- Build chứa fix được xác nhận.
- Reproduction test pass.
- Regression scope đã duyệt pass.
- Evidence được lưu và liên kết.
- Không còn limitation chưa được công bố ảnh hưởng tới kết luận.
- QA verifier hoàn tất và approver được yêu cầu đã chấp thuận.

Nếu không có timezone test runner, limitation phải được ghi rõ; nhóm không thể tuyên bố đã xác minh mọi timezone.

## 21. Chỉ số theo dõi chất lượng limitation và defect closure

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Limitation count by risk | Số giới hạn theo mức risk | Nhìn vùng chưa được xác minh |
| Open limitation aging | Thời gian limitation còn mở | Phát hiện rủi ro kéo dài |
| Accepted risk expiry overdue | Waiver quá hạn review | Đưa lại vào release gate |
| Test scope completion | Phần expected scope đã có kết quả | Đánh giá độ đầy đủ đợt test |
| Retest pass rate | Tỷ lệ retest pass trên số retest có kết quả | Theo dõi chất lượng fix |
| First retest failure rate | Tỷ lệ defect fail ở lần retest đầu | Phát hiện fix chưa đúng hoặc environment mismatch |
| Defect reopen rate | Tỷ lệ defect bị mở lại | Đánh giá closure criteria |
| Time to verify | Thời gian từ ready-for-retest tới verified | Theo dõi năng lực xác minh |
| Time to close | Thời gian từ open tới closed | Đánh giá luồng xử lý |
| Deferred defect aging | Tuổi của defect deferred | Phát hiện nợ defect |
| Closure evidence completeness | Tỷ lệ defect đóng có đủ evidence bắt buộc | Kiểm soát auditability |
| Regression escape rate | Defect liên quan xuất hiện lại sau release | Đánh giá regression scope |

Định nghĩa mẫu số và khoảng thời gian đo thống nhất. Không so sánh team chỉ dựa vào số defect đóng nếu chưa xét severity, độ phức tạp và chất lượng evidence.

## 22. Checklist ghi giới hạn và đóng lỗi

### Giới hạn kiểm tra

- [ ] Test scope, requirement và environment được xác định.
- [ ] Phần đã kiểm tra và chưa kiểm tra được tách rõ.
- [ ] Limitation có nguyên nhân và thời điểm phát sinh.
- [ ] Impact/residual risk được đánh giá.
- [ ] Có mitigation, owner và review date.
- [ ] Exclusion hoặc waiver có approval đúng thẩm quyền.
- [ ] Kết luận test không vượt quá phạm vi evidence.

### Defect đã sửa

- [ ] Fix có commit/build/version xác định.
- [ ] Environment và config retest phù hợp.
- [ ] Reproduction steps ban đầu đã được chạy lại.
- [ ] Expected và actual được ghi nhận.
- [ ] Retest pass có evidence.
- [ ] Regression scope có rationale và kết quả.
- [ ] Không có blocker liên quan chưa được xử lý.
- [ ] QA verifier và approver hoàn tất theo workflow.

### Defect đóng theo disposition khác

- [ ] Duplicate có canonical ticket còn được theo dõi.
- [ ] Invalid có requirement/evidence và rationale.
- [ ] Cannot Reproduce có attempt history và điều kiện thử.
- [ ] Won't fix có risk acceptance.
- [ ] Deferred có owner, target date/release và follow-up.
- [ ] Waiver có expiry/review date và mitigation.
- [ ] Known issue được ghi trong release communication khi cần.

### Truy vết và theo dõi

- [ ] Defect liên kết test ID, run ID, build và evidence.
- [ ] Limitation liên kết test plan/report.
- [ ] Closure record ghi disposition và người xác minh.
- [ ] Điều kiện reopen được xác định.
- [ ] Evidence được giữ theo retention policy.
- [ ] Metrics phản ánh cả risk tồn dư và chất lượng closure.

## 23. Nguyên tắc vận hành cần ghi nhớ

- Ghi giới hạn ngay khi phát hiện, không đợi tới cuối đợt test.
- Phân biệt scope, limitation, exclusion, assumption và residual risk.
- Nói rõ đã kiểm tra gì, chưa kiểm tra gì và vì sao.
- Không coi test chưa chạy hoặc report thiếu là pass.
- Mọi limitation quan trọng cần impact, mitigation, owner và review date.
- Người có thẩm quyền phải chấp nhận risk theo governance.
- Resolved không đồng nghĩa verified hoặc closed.
- Defect đã sửa cần retest trên đúng build và environment.
- Regression scope dựa trên vùng ảnh hưởng và risk.
- Mỗi disposition có closure criteria và evidence riêng.
- Cannot Reproduce không tự động có nghĩa Invalid.
- Waiver/deferred phải có expiry, owner và follow-up.
- Giữ lịch sử attempt, evidence và quyết định để có thể audit.
- Reopen khi evidence mới cho thấy điều kiện đóng trước đó không còn đúng.

Một kết luận test đáng tin cậy phải nói rõ giới hạn của bằng chứng. Một defect được đóng đáng tin cậy phải có disposition hợp lệ và evidence chứng minh điều kiện tương ứng đã đạt. Khi hai việc này được ghi nhận nhất quán, nhóm có thể đưa ra quyết định release minh bạch, quản lý residual risk và cải thiện chất lượng kiểm thử qua từng vòng phát hành.
