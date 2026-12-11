# Xử lý lỗi mở lại khi bản sửa chỉ giải quyết một phần

Một defect có thể được đánh dấu đã sửa sau khi developer thay đổi code, nhưng lần xác nhận tiếp theo cho thấy hành vi chỉ đúng trong một số điều kiện. Ví dụ lỗi tìm kiếm đã hết với tài khoản quản trị nhưng vẫn xuất hiện với tài khoản thường; màn hình không còn báo lỗi nhưng API vẫn trả dữ liệu sai; thao tác chính hoạt động nhưng retry hoặc request đồng thời vẫn tạo kết quả trùng. Nếu chỉ kiểm tra một happy path rồi đóng defect, phần lỗi còn lại sẽ đi vào release và có thể bị phát hiện muộn hơn.

**Xử lý lỗi mở lại khi bản sửa chỉ giải quyết một phần** là quy trình đánh giá bằng chứng sau khi fix, xác định phần hành vi nào đã được khôi phục, phần nào vẫn vi phạm yêu cầu và chọn trạng thái defect phù hợp. Khi lỗi ban đầu vẫn còn trong phạm vi đã báo cáo, defect cần được mở lại với bằng chứng mới và mô tả phần chưa được sửa. Nếu bản sửa đã giải quyết đúng defect ban đầu nhưng tạo ra một lỗi khác, cần ghi nhận defect mới và liên kết quan hệ với bản sửa.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, quyết định reopen nối hoạt động xác nhận fix với regression testing và quản lý defect. Nó giúp nhóm không nhầm một lần test pass với việc đã đáp ứng toàn bộ acceptance criteria, đồng thời giữ được lịch sử từ symptom ban đầu, nguyên nhân, commit sửa, lần retest và bằng chứng cuối cùng.

## 1. Khi nào cần mở lại defect?

Defect thường được chuyển sang trạng thái resolved/fixed khi nhóm phát triển cho rằng đã có thay đổi giải quyết vấn đề. Tester hoặc người xác nhận sau đó chạy lại các bước tái hiện và kiểm tra tiêu chí liên quan. Nếu kết quả vẫn không đạt expected đã thống nhất, defect có thể cần được reopen.

Các tình huống thường gặp:

- Fix chỉ xử lý một nhánh điều kiện, còn nhánh khác vẫn lỗi.
- Fix hoạt động với một role hoặc tenant nhưng thất bại với role/tenant khác thuộc phạm vi defect.
- UI đã hiển thị đúng nhưng API hoặc dữ liệu lưu trữ vẫn sai.
- Lỗi xuất hiện ở dữ liệu thông thường nhưng vẫn còn tại boundary hoặc dữ liệu rỗng.
- Fix giải quyết thao tác đầu tiên nhưng không xử lý retry, double submit hoặc request đồng thời.
- Một phần client/platform đã được sửa, nhưng nền tảng khác trong phạm vi hỗ trợ vẫn lỗi.
- Thông báo lỗi đã thay đổi nhưng side effect sai vẫn xảy ra.
- Fix chỉ che symptom mà không khôi phục invariant hoặc business rule.
- Defect tái xuất hiện trên đúng build được cho là đã chứa bản sửa.

Reopen không phải là đánh giá cá nhân về chất lượng công việc. Đây là kết quả kiểm chứng cho biết trạng thái defect chưa thể chuyển sang closed theo tiêu chí đã thống nhất.

## 2. Phân biệt resolved, verified và closed

Tên trạng thái phụ thuộc defect tracker và quy trình của tổ chức. Cần thống nhất ý nghĩa thay vì chỉ dựa vào nhãn:

| Trạng thái | Ý nghĩa thường gặp | Bằng chứng cần có |
|---|---|---|
| Open/New | Defect đã được ghi nhận, chưa xử lý | Mô tả, expected/actual, bước tái hiện |
| In progress | Đang điều tra hoặc sửa | Owner, phân tích và trạng thái công việc |
| Fixed/Resolved | Developer đã đưa ra bản sửa hoặc cho rằng đã giải quyết | Commit/build hoặc release chứa thay đổi |
| Ready for retest | Bản sửa đã có trong môi trường kiểm tra | Build, environment và phạm vi fix |
| Reopened | Kiểm tra cho thấy defect ban đầu vẫn còn hoặc chưa đáp ứng tiêu chí | Retest result và evidence mới |
| Verified | Người xác nhận đã kiểm tra và thấy tiêu chí được đáp ứng | Test result, build và bằng chứng |
| Closed | Quy trình defect đã hoàn tất theo policy | Resolution hợp lệ và verification record |
| Blocked/On hold | Chưa thể kết luận vì thiếu build, dependency hoặc môi trường | Lý do block và điều kiện tiếp tục |

Một số tracker dùng Resolved rồi chờ QA xác nhận; số khác dùng Fixed, Ready for QA hoặc Done. Hãy ánh xạ các tên trạng thái về ý nghĩa vận hành của dự án.

Không coi trạng thái Fixed của developer là bằng chứng test đã pass. Tương tự, một test case pass không tự động có nghĩa defect đã closed nếu vẫn còn acceptance criteria, nền tảng hoặc regression cần xác nhận.

## 3. Reopen cùng defect hay tạo defect mới?

Đây là quyết định quan trọng để giữ lịch sử và tránh duplicate:

| Tình huống | Cách xử lý thường phù hợp | Lý do |
|---|---|---|
| Cùng symptom và cùng requirement vẫn fail sau fix | Reopen defect ban đầu | Vấn đề gốc chưa được giải quyết |
| Fix chỉ xử lý một phần phạm vi đã mô tả ban đầu | Reopen defect ban đầu, cập nhật phần còn lại | Acceptance criteria ban đầu chưa đạt đầy đủ |
| Một đường đi đã sửa nhưng đường đi khác trong cùng scope vẫn lỗi | Reopen nếu cùng defect/rule và cùng nguyên nhân; nếu khác độc lập thì cân nhắc defect liên kết | Cần giữ rõ phạm vi và root cause |
| Defect ban đầu đã hết, nhưng fix gây lỗi mới ở chức năng khác | Tạo defect mới và liên kết là regression/caused by | Lỗi mới có symptom, test và tác động riêng |
| Yêu cầu đã thay đổi sau khi defect được đóng | Tạo change request hoặc defect mới theo policy | Expected mới khác với contract cũ |
| Không có bản build chứa fix trong môi trường retest | Giữ resolved/ready hoặc blocked theo workflow | Chưa có điều kiện kiểm chứng fix |
| Test fail do môi trường hoặc test harness | Không reopen ngay; xác minh nguyên nhân test/infrastructure | Chưa có bằng chứng defect sản phẩm còn tồn tại |
| Cùng lỗi tái xuất hiện ở release khác sau khi từng verified | Reopen hoặc tạo regression defect mới tùy quy trình và lịch sử | Cần liên kết với lần fix trước và release hiện tại |

Quy tắc cốt lõi: nếu hành vi ban đầu vẫn vi phạm cùng yêu cầu trong phạm vi đã báo cáo, tiếp tục cùng defect để bảo toàn lịch sử. Nếu expected hoặc phạm vi là một vấn đề độc lập, tạo defect mới và liên kết với defect/fix trước đó.

Không tạo một defect mới chỉ để tránh reopen hoặc làm đẹp số liệu. Cũng không nhồi nhiều lỗi không liên quan vào một defect chỉ vì chúng xuất hiện sau cùng một release.

## 4. Xác minh bản sửa thực sự có trong môi trường retest

Trước khi kết luận fix chỉ giải quyết một phần, phải xác nhận đúng code và cấu hình đã được triển khai. Một lần retest trên build cũ không chứng minh bản sửa thất bại.

Kiểm tra:

- Build number/version và commit SHA.
- Release hoặc deployment ID.
- Branch/tag và pipeline run tạo artifact.
- Service/container image digest nếu hệ thống dùng image.
- Feature flag hoặc configuration có bật nhánh code đã sửa không.
- Database migration hoặc schema version đã được áp dụng chưa.
- Client, backend và worker có cùng phiên bản tương thích không.
- Cache, CDN hoặc replica có đang phục vụ phiên bản cũ không.
- Test environment có đúng tenant, account và dataset không.

Ghi các thông tin này vào retest record. Nếu không xác minh được build, đánh dấu blocked hoặc inconclusive theo policy; không kết luận bản sửa sai dựa trên môi trường chưa được cập nhật.

Ví dụ: API service đã triển khai bản mới nhưng worker consumer vẫn chạy image cũ. Test end-to-end có thể tiếp tục thấy hành vi cũ dù commit sửa đúng. Cần xác minh toàn bộ thành phần tham gia vào luồng trước khi reopen.

## 5. Đọc lại defect gốc trước khi retest

Defect ban đầu là hợp đồng kiểm chứng cho lần retest. Trước khi chạy, đọc lại:

1. Title và symptom.
2. Requirement, acceptance criteria hoặc business rule liên quan.
3. Preconditions, actor/role và test data.
4. Steps to reproduce.
5. Expected result và actual result ban đầu.
6. Phạm vi platform, API, browser, tenant hoặc dữ liệu.
7. Severity, impact và các giới hạn đã ghi.
8. Root cause/implementation note của developer nếu có.
9. Fix version, commit và deployment.
10. Các comment hoặc quyết định thay đổi phạm vi đã được phê duyệt.

Không dùng một mô tả retest ngắn như “check again” thay cho defect gốc. Nếu ticket đã được cập nhật qua nhiều vòng, phân biệt nội dung ban đầu với các bổ sung sau đó để không vô tình thu hẹp phạm vi kiểm tra.

## 6. Lập bản đồ phạm vi fix

Một bản sửa có thể tác động tới nhiều điều kiện. Hãy chuyển mô tả fix thành các trường hợp có thể kiểm tra:

| Chiều kiểm tra | Câu hỏi |
|---|---|
| Luồng chính | Hành động ban đầu đã hoạt động chưa? |
| Điều kiện đầu vào | Dữ liệu hợp lệ, thiếu, rỗng và boundary đã được xử lý chưa? |
| Actor/permission | Các role và tenant thuộc phạm vi có cùng hành vi đúng không? |
| Platform/client | Browser, OS, device hoặc API version nào bị ảnh hưởng? |
| State | Trạng thái trước/sau có đúng không? |
| Side effect | Event, email, audit hoặc record có được tạo đúng không? |
| Timing | Async, retry, timeout và concurrency có được xử lý không? |
| Error path | Lỗi dependency hoặc input không hợp lệ có được xử lý đúng không? |
| Compatibility | Hành vi cũ hoặc client tương thích có bị ảnh hưởng không? |

Không cần kiểm tra mọi tổ hợp nếu không liên quan. Chọn các chiều dựa trên defect gốc, root cause, vùng code thay đổi và rủi ro regression; ghi rõ phần nào đã được xác nhận và phần nào chưa nằm trong phạm vi.

## 7. Retest theo đúng bước tái hiện ban đầu

Bắt đầu bằng cách tái hiện defect với cùng điều kiện trước khi mở rộng sang các biến thể:

1. Chuẩn bị build đã xác minh.
2. Khôi phục precondition và test data.
3. Dùng đúng actor, role, tenant và feature flag.
4. Thực hiện đúng các bước trong defect gốc.
5. Quan sát actual tại đúng boundary.
6. So sánh với expected đã thống nhất.
7. Lưu evidence mới gắn với run/test/attempt.

Nếu lỗi ban đầu không còn tái hiện, chưa nên đóng ngay. Kiểm tra các acceptance criteria còn lại và các điều kiện đã được xác định trong scope. Nếu defect chỉ có một bước tái hiện đơn giản và phạm vi hẹp, xác minh lại bằng một lần chạy độc lập phù hợp với rủi ro.

Không thay đổi đồng thời nhiều biến như build, data, browser và role trong khi retest. Nếu phải thay đổi một điều kiện để tái hiện, ghi lại sự khác biệt.

## 8. Kiểm tra từng phần khi fix chỉ giải quyết một phần

Ví dụ defect ban đầu mô tả rằng người dùng không thể tìm thấy đơn hàng theo mã. Developer sửa bộ lọc để xử lý mã có chữ hoa. Retest cho thấy:

- Mã chữ hoa đã tìm được.
- Mã chữ thường vẫn không tìm được dù contract yêu cầu không phân biệt hoa thường.
- Kết quả tìm kiếm vẫn trả đơn của tenant khác trong một trường hợp.

Không nên ghi đơn giản “fixed partially”. Hãy liệt kê tiêu chí và kết quả:

| Tiêu chí ban đầu | Kết quả retest | Trạng thái |
|---|---|---|
| Tìm đúng đơn theo order reference | Pass với mã chữ hoa | Pass |
| Không phân biệt hoa thường | Fail với mã chữ thường | Fail |
| Chỉ trả dữ liệu của tenant hiện tại | Chưa xác minh | Not tested |

Nếu cả ba tiêu chí nằm trong defect gốc, defect vẫn chưa đủ điều kiện đóng. Reopen và ghi phần còn fail cùng phần chưa test. Điều này giúp developer sửa đúng phạm vi thay vì phải đoán.

## 9. Phân biệt lỗi còn tồn tại với regression do bản sửa

Sau một bản sửa, có thể xuất hiện hai loại vấn đề:

- **Original defect remains:** hành vi ban đầu vẫn sai trong điều kiện thuộc scope.
- **Regression introduced by fix:** hành vi khác vốn đúng trước đó nay bị lỗi do thay đổi mới.

Ví dụ: fix quyền truy cập đơn hàng làm tenant isolation đúng, nhưng khiến người dùng cùng tenant không xem được đơn của chính mình. Defect về rò rỉ dữ liệu ban đầu có thể đã được sửa; lỗi quyền truy cập mới là regression có tác động riêng.

Hãy:

1. Retest defect gốc và ghi rõ kết quả.
2. Chạy regression test ở các luồng liên quan.
3. Nếu tìm thấy symptom mới, xác minh nó có tồn tại trước fix hay không khi có baseline.
4. Tạo defect riêng cho regression nếu phạm vi/expected khác.
5. Liên kết defect mới với defect đã sửa bằng quan hệ caused by, introduced by hoặc relates to theo tracker.
6. Giữ cả hai trạng thái độc lập.

Không giữ defect gốc mở chỉ để theo dõi mọi regression mới nếu tiêu chí gốc đã đạt. Điều đó làm mất khả năng đo chính xác defect ban đầu và gây khó khăn cho ownership.

## 10. Phân biệt fix một phần với requirement mới

Đôi khi người dùng hoặc product owner bổ sung mong muốn sau khi xem bản sửa. Cần xác định đó là phần còn thiếu của requirement gốc hay một thay đổi mới.

| Câu hỏi | Nếu câu trả lời là có | Hướng xử lý |
|---|---|---|
| Hành vi này đã nằm trong expected ban đầu? | Có | Reopen nếu retest chứng minh chưa đạt |
| Hành vi này là điều kiện biên được bao hàm bởi rule đã duyệt? | Có | Reopen hoặc bổ sung retest evidence |
| Hành vi mới xuất hiện từ change request sau khi fix? | Có | Tạo change request/defect mới |
| Requirement gốc chưa nói rõ hành vi này? | Có | Làm rõ với owner trước khi kết luận defect |
| Hành vi mới là regression do fix? | Có | Tạo regression defect và liên kết |

Ví dụ: requirement ban đầu chỉ quy định tìm theo exact order reference. Sau khi fix, stakeholder muốn hỗ trợ tìm kiếm theo tên người mua. Đây là tính năng mới, không phải bằng chứng fix cũ chưa hoàn thành.

Không mở lại defect chỉ vì kỳ vọng mới xuất hiện sau khi đã chốt acceptance criteria. Ghi change riêng để có thể đánh giá scope, priority và kế hoạch phát hành.

## 11. Khi lỗi không tái hiện ổn định

Một lỗi có thể xuất hiện một lần rồi không tái hiện ở lần tiếp theo. Điều đó không tự động chứng minh fix thành công. Cần phân loại:

- **Reproducible:** lặp lại được với cùng điều kiện.
- **Intermittent:** chỉ xuất hiện trong một số lần chạy hoặc điều kiện.
- **Not reproduced:** chưa thấy lại trong số lần kiểm tra đã thực hiện.
- **Environment blocked:** không thể kiểm tra do môi trường/dependency.
- **Test issue:** test hoặc oracle không đáng tin.

Khi lỗi intermittent:

1. Giữ lại run/attempt thất bại ban đầu.
2. Ghi số lần chạy, số lần fail/pass và cấu hình từng lần.
3. Ghi seed, timestamp, request/message ID và concurrency level nếu có.
4. Xác định test data hoặc resource có bị dùng chung không.
5. Thu log/trace gần thời điểm fail.
6. Không xóa lịch sử chỉ vì lần chạy sau pass.
7. Đánh giá theo policy của dự án xem cần reopen, giữ trạng thái pending hay tạo investigation.

Ví dụ: 1 lần fail trong 20 lần chạy không chứng minh defect đã hết. Nó có thể cho thấy lỗi race condition hoặc xác suất thấp. Report cần ghi tỷ lệ quan sát, điều kiện và giới hạn mẫu; không tự đặt một ngưỡng pass/fail thống kê nếu chưa được thống nhất.

## 12. Không dùng retry để che lỗi mở lại

Retry có thể giúp phân biệt failure tạm thời với failure lặp lại, nhưng không được dùng kết quả pass cuối cùng để xóa failure trước đó.

Khi retest có retry:

- Giữ từng attempt và evidence riêng.
- Ghi attempt đầu fail và các attempt sau pass/fail.
- Ghi worker, environment, seed và data namespace.
- Ghi cleanup/reset giữa attempt.
- Xác định final outcome theo policy đã thống nhất.
- Nếu một attempt fail do đúng symptom gốc, không coi defect đã verified chỉ vì attempt khác pass.

Một defect intermittent vẫn có thể là defect thật. Cần phân tích tính không ổn định và xác định điều kiện kích hoạt thay vì chỉ tăng số retry.

## 13. Xác minh expected result vẫn còn hiệu lực

Trước khi reopen, kiểm tra expected result có còn là hành vi đã được phê duyệt:

- Requirement/acceptance criteria ID và revision.
- Business rule hoặc API contract version.
- Ngày hiệu lực của thay đổi.
- Quyết định của product/business owner.
- Release/feature flag áp dụng.

Nếu expected đã thay đổi hợp lệ, không dùng test cũ để kết luận bản sửa chưa đạt. Cập nhật test theo change control và ghi rõ defect ban đầu được đánh giá theo revision nào.

Không sửa expected result để khớp actual chỉ vì bản sửa chưa làm được. Thay đổi expected cần có nguồn chuẩn, owner và lịch sử quyết định.

## 14. Thu thập bằng chứng khi mở lại

Một reopen record cần bằng chứng đủ để developer hiểu phần fix chưa đạt:

- Defect ID và trạng thái trước đó.
- Build, commit, deployment ID và environment retest.
- Requirement/AC liên quan.
- Steps to reproduce và preconditions.
- Expected và actual.
- Tiêu chí nào pass, fail hoặc chưa test.
- Exception/stack trace nếu có.
- Screenshot, video, browser trace, API response hoặc database/event evidence.
- Run ID, test ID, attempt ID và timestamp.
- Correlation/request/message ID nếu lỗi qua nhiều service.
- Cleanup state và test data state.

Không chỉ thêm một comment “still failing”. Hãy mô tả đúng bước và actual mới. Nếu artifact có dữ liệu nhạy cảm, redact bản chia sẻ và giữ raw evidence trong kho có quyền truy cập phù hợp.

## 15. Cấu trúc comment reopen hữu ích

Ví dụ:

~~~text
RETEST RESULT: FAIL — reopening BUG-214

Fix candidate:
- Build: 4.8.2-rc.3
- Commit: a1b2c3d4
- Environment: staging

Original acceptance criteria:
- AC-ORD-017-01: case-sensitive behavior follows the approved search rule
- AC-ORD-017-02: results remain scoped to the current tenant

Retest:
- AC-ORD-017-01: PASS for uppercase reference
- AC-ORD-017-01: FAIL for lowercase reference
- AC-ORD-017-02: NOT TESTED

Reproduction:
1. Sign in as a standard user in tenant A.
2. Search using the lowercase reference for an existing order.
3. Observe an empty result although the matching order exists.

Expected:
- The approved rule requires case-insensitive matching.

Actual:
- No result is returned for the lowercase reference.

Evidence:
- Run: run-8421
- Attempt: 1
- API response: artifact-search-02
- Trace: trace-search-441

Remaining work:
- Complete case-insensitive matching.
- Verify tenant isolation before resolving the defect.
~~~

Nội dung ví dụ cần thay bằng ID, version và link thực của dự án. Một comment reopen tốt phân biệt phần đã pass, phần fail và phần chưa kiểm tra; nó không khẳng định những tiêu chí chưa chạy là lỗi.

## 16. Retest ở nhiều lớp

Fix có thể chỉ giải quyết một lớp của luồng:

| Lớp | Điều cần xác nhận |
|---|---|
| UI | Thao tác, thông báo, focus và trạng thái hiển thị |
| Client logic | Validation, state management và request construction |
| API/gateway | Contract, status, authorization và mapping |
| Domain service | Business rule, invariant và state transition |
| Database | Persistence, constraint, transaction và migration |
| Event/queue | Schema, delivery, ordering, idempotency và consumer |
| External dependency | Request, response, timeout và fallback |
| Observability | Log, metric, trace và audit event |

Ví dụ fix hiển thị lỗi validation trên UI không chứng minh backend đã từ chối dữ liệu không hợp lệ. Nếu requirement yêu cầu cả hai, cần kiểm tra từng boundary. Tương tự, API trả đúng response không chứng minh event downstream đã được xử lý đúng.

Không mở rộng retest vô hạn. Chọn lớp cần kiểm tra dựa trên defect, root cause, changed components và risk assessment; ghi rõ phạm vi xác nhận.

## 17. Kiểm tra các biến thể có nguy cơ bị bỏ sót

Fix một phần thường xảy ra vì test ban đầu chỉ kiểm tra một biến thể. Sau khi tái hiện case gốc, hãy xem các chiều liên quan:

- Input: valid, invalid, empty, null, boundary và Unicode/encoding.
- Identity: admin, standard user, service account, tenant khác.
- State: new, existing, expired, deleted, concurrent update.
- Operation: create, update, retry, cancel, duplicate submit.
- Timing: immediate, delayed, timeout, out-of-order event.
- Platform: browser, OS, mobile/desktop, API version.
- Configuration: feature flag, locale, timezone, permission.
- Dependency: healthy, unavailable, slow, malformed response.

Chỉ đưa vào các biến thể thuộc requirement hoặc có liên hệ kỹ thuật hợp lý với root cause. Nếu phát hiện một trường hợp mới nằm ngoài scope ban đầu, ghi rõ lý do và quyết định mở rộng hay tạo defect riêng.

## 18. Regression testing sau bản sửa

Retest xác nhận defect gốc đã được giải quyết; regression test kiểm tra thay đổi không làm hỏng hành vi liên quan. Hai hoạt động có mục tiêu khác nhau.

Một regression scope hợp lý thường gồm:

1. Test case tái hiện defect ban đầu.
2. Test cho các acceptance criteria cùng requirement.
3. Test cho module hoặc component đã thay đổi.
4. Test cho consumer/caller của API hoặc contract bị ảnh hưởng.
5. Test cho boundary và negative path liên quan.
6. Test cho các side effect hoặc state transition.
7. Smoke test luồng end-to-end quan trọng.

Không đánh dấu defect verified chỉ vì regression suite tổng thể pass nếu test tái hiện ban đầu chưa được chạy hoặc chưa có evidence. Ngược lại, không giữ defect mở chỉ vì một regression không liên quan fail; tạo hoặc liên kết defect riêng theo phạm vi.

## 19. Kiểm tra fix có làm thay đổi hành vi cũ không

Một bản sửa có thể khắc phục một điều kiện nhưng thay đổi hành vi ở nơi khác:

- Thêm validation làm từ chối dữ liệu hợp lệ trước đây.
- Thay đổi query làm mất kết quả khi filter tùy chọn.
- Thay đổi transaction làm phát sinh deadlock hoặc rollback khác.
- Thay đổi retry làm gửi request trùng.
- Thay đổi cache key làm người dùng thấy dữ liệu stale.
- Thay đổi authorization làm chặn nhầm role hợp lệ.
- Thay đổi UI focus làm keyboard user không tiếp tục được.

Đọc diff hoặc mô tả implementation để xác định vùng ảnh hưởng, sau đó chọn regression test phù hợp. Tester không cần đánh giá code thay cho code review, nhưng cần biết component và contract nào có nguy cơ bị ảnh hưởng.

## 20. Kiểm tra dữ liệu và trạng thái sau retest

Một phần fix có thể trông như đã thành công ở UI nhưng dữ liệu phía sau không đúng. Với test có side effect, xác minh:

- Record được tạo/cập nhật đúng.
- Không có record trùng.
- Transaction commit/rollback theo yêu cầu.
- Event/audit log đúng số lượng và nội dung.
- Không có dữ liệu rò giữa tenant.
- Cache hoặc read model cập nhật theo consistency guarantee.
- Cleanup không xóa dữ liệu cần dùng làm evidence.

Không dùng database nội bộ làm oracle nếu requirement chỉ xác định behavior qua public contract và cách đọc đó có thể quan sát trạng thái trung gian. Chọn observation point phù hợp với contract và consistency model.

## 21. Xử lý fix phụ thuộc feature flag hoặc rollout

Fix có thể được merge nhưng chưa bật ở môi trường retest. Cũng có thể feature flag chỉ bật cho một nhóm user:

- Ghi flag name, value và targeting rule.
- Xác minh user/tenant thuộc cohort nào.
- Ghi version của configuration service nếu có.
- Kiểm tra cache/config propagation.
- Retest cả trạng thái flag on/off nếu requirement yêu cầu compatibility.
- Phân biệt code fix chưa deploy với code đã deploy nhưng flag chưa bật.

Nếu test chạy trong cohort không nhận fix, kết quả không chứng minh bản sửa thất bại. Đánh dấu blocked do configuration và phối hợp triển khai đúng điều kiện. Nếu flag đã bật nhưng một số request vẫn đi qua phiên bản cũ, thu trace để xác định routing/cache.

## 22. Khi bản sửa phụ thuộc migration hoặc nhiều service

Một fix có thể cần migration, schema registry update, worker rollout hoặc thay đổi API contract. Retest cần xác minh tất cả dependency:

- Migration đã chạy đúng version.
- Schema tương thích giữa producer và consumer.
- Tất cả replica/worker cần thiết đã cập nhật.
- Message backlog cũ được xử lý theo policy.
- Cache/index được rebuild nếu cần.
- API gateway và downstream service cùng contract.
- Rollout không còn instance cũ trong pool nếu yêu cầu đồng nhất.

Nếu chỉ một thành phần được cập nhật, lỗi còn thấy có thể là deployment incomplete. Ghi rõ deployment state và không gán ngay cho code fix. Nếu rollout hoàn tất mà symptom vẫn còn, cung cấp bằng chứng để reopen.

## 23. Reopen trong môi trường khác nhau

Một defect có thể đã verified trên staging nhưng xuất hiện trên production-like hoặc platform khác:

- Xác định environment nào thuộc scope hỗ trợ.
- So sánh build, config, data, dependency và traffic profile.
- Kiểm tra feature flag, secret reference và policy khác nhau.
- Ghi platform/browser/OS nếu lỗi phụ thuộc client.
- Tách environment defect khỏi product defect khi bằng chứng cho thấy cấu hình sai.

Nếu requirement yêu cầu hành vi nhất quán ở tất cả environment, lỗi trên một môi trường được hỗ trợ vẫn có thể là defect. Nếu environment đó không nằm trong support matrix, ghi rõ giới hạn và chuyển tới owner quyết định.

Không đóng defect chỉ vì một môi trường pass nếu defect gốc được báo ở môi trường khác và môi trường đó vẫn chưa được xác minh.

## 24. Severity và priority khi reopen

Severity phản ánh mức độ ảnh hưởng của defect; priority phản ánh thứ tự xử lý. Khi reopen, đánh giá lại dựa trên actual và phạm vi còn lại:

- Phần lỗi còn lại có chặn luồng chính không?
- Có rủi ro mất dữ liệu, bảo mật hoặc vi phạm policy không?
- Có workaround an toàn không?
- Tác động tới bao nhiêu role, tenant, platform hoặc user?
- Fix một phần có làm symptom khó nhận biết hơn không?
- Lỗi có xuất hiện trên release sắp phát hành không?
- Có regression hoặc side effect mới không?

Không tự động giữ severity/priority cũ nếu phạm vi thực tế đã thay đổi. Nhưng cũng không hạ mức chỉ vì một phần case đã pass. Ghi lý do thay đổi và người phê duyệt theo quy trình.

## 25. Ownership sau khi reopen

Sau khi reopen, xác định rõ ai chịu trách nhiệm cho bước tiếp theo:

| Vai trò | Trách nhiệm |
|---|---|
| Tester/QA | Cung cấp retest evidence, tiêu chí còn fail và phạm vi chưa test |
| Developer | Phân tích nguyên nhân còn lại, cập nhật fix scope và build |
| Tech lead | Đánh giá root cause, rủi ro và ảnh hưởng tới component |
| Product/business owner | Xác nhận expected hoặc quyết định thay đổi requirement |
| Release/deployment owner | Xác minh build, migration, rollout và environment |
| Defect triage owner | Xác định trạng thái, priority, duplicate và ownership |

Không reopen mà không có thông tin đủ để chuyển giao. Nếu thiếu quyền truy cập hoặc môi trường, ghi blocked owner và điều kiện cần để tiếp tục.

## 26. Trạng thái defect và resolution field

Một số tracker có trường Resolution tách biệt với Status. Khi reopen, cần tuân thủ semantics của công cụ:

- Chuyển status sang Reopened/Open theo workflow.
- Xóa hoặc đổi resolution đã đánh dấu Fixed nếu policy yêu cầu.
- Giữ lịch sử resolution cũ trong activity log.
- Ghi lần retest và build chứa fix.
- Không xóa comment hoặc evidence cũ.
- Không thay original report bằng nội dung retest.

Nếu tracker tự động quản lý resolution, dùng transition hợp lệ thay vì chỉnh field trực tiếp. Tên trạng thái và resolution khác nhau giữa công cụ; hãy theo workflow của tổ chức.

## 27. Ví dụ: fix chỉ giải quyết lỗi ở UI

Defect ban đầu: người dùng nhập số lượng vượt tồn kho, giao diện vẫn cho gửi đơn.

Requirement đã duyệt:

- Số lượng đặt không được vượt lượng tồn khả dụng tại thời điểm xác nhận.
- API phải từ chối thao tác không hợp lệ.
- Inventory không được thay đổi khi request bị từ chối.

Developer bổ sung kiểm tra ở UI. Retest cho thấy:

- Nhập số lượng vượt tồn kho trên giao diện: nút submit bị chặn.
- Gọi API trực tiếp với cùng số lượng: API vẫn tạo reservation.
- Inventory giảm sau request trực tiếp.

Đây là fix một phần vì requirement bao gồm server-side enforcement và invariant dữ liệu. Reopen defect gốc, đính kèm request/response và state snapshot. Không đóng defect dựa trên việc nút UI đã bị disable.

## 28. Ví dụ: fix ban đầu đã đúng nhưng tạo regression

Defect ban đầu: người dùng tenant A có thể xem đơn của tenant B. Fix bổ sung tenant filter ở query.

Retest:

- Tenant A không còn xem được đơn tenant B.
- Tenant A cũng không xem được đơn của chính mình do query dùng nhầm tenant key.

Phân tích:

- Nếu dữ liệu tenant B đã được bảo vệ và tiêu chí gốc đạt, defect bảo mật ban đầu có thể được verified.
- Việc không xem được đơn của tenant A là symptom mới trong cùng luồng truy cập, cần được xác minh với baseline.
- Nếu là lỗi do fix, tạo regression defect riêng, liên kết với commit/fix và ticket ban đầu.
- Nếu test ban đầu cũng bao gồm việc xem đơn của chính tenant A và tiêu chí đó chưa đạt, cân nhắc giữ defect gốc mở theo scope đã thống nhất.

Quyết định phụ thuộc acceptance criteria và cách defect ban đầu được định nghĩa. Ghi rõ căn cứ thay vì chỉ dựa vào tên ticket.

## 29. Ví dụ: fix chỉ giải quyết dữ liệu phổ biến

Defect ban đầu: báo cáo tổng doanh thu sai khi có giao dịch hoàn tiền.

Developer sửa phép tính và test với giao dịch bán hàng thông thường. Retest:

| Dataset | Expected theo rule | Actual | Kết quả |
|---|---|---|---|
| Chỉ có giao dịch bán | 1.000.000 | 1.000.000 | Pass |
| Có hoàn tiền 200.000 | 800.000 | 1.000.000 | Fail |
| Có hoàn tiền một phần | Theo rule hoàn tiền | Chưa chạy | Not tested |
| Giao dịch bị hủy | Không tính vào doanh thu | Chưa chạy | Not tested |

Nếu hoàn tiền và giao dịch hủy nằm trong rule gốc, reopen defect và nêu rõ các trường hợp còn thiếu. Không coi test dữ liệu phổ biến pass là bằng chứng đã xử lý hết business rule.

## 30. Khi tester và developer không đồng ý về việc reopen

Bất đồng thường đến từ cách hiểu phạm vi hoặc expected:

- Developer cho rằng ticket chỉ nói một symptom hẹp.
- Tester cho rằng acceptance criteria bao gồm nhiều biến thể.
- Product owner thay đổi hành vi sau khi fix.
- Environment không chứa đúng bản sửa.
- Test không tái hiện ổn định.

Quy trình giải quyết:

1. Đưa requirement/AC và defect gốc ra đối chiếu.
2. So sánh expected với actual bằng evidence.
3. Xác minh build/configuration.
4. Xác định phần nào thuộc scope ban đầu và phần nào là change mới.
5. Nhờ owner có thẩm quyền quyết định nếu requirement mơ hồ.
6. Ghi kết luận và rationale trong ticket.

Không giải quyết bằng cách xóa test hoặc thay expected để đóng ticket. Nếu test sai, sửa test có review và ghi lý do; nếu requirement thay đổi, tạo decision/change record; nếu fix chưa đủ, reopen.

## 31. Khi nào cần thêm defect con hoặc defect liên kết?

Một defect gốc có thể phát hiện nhiều symptom liên quan. Dùng defect con hoặc defect liên kết khi:

- Các symptom có owner hoặc component khác nhau.
- Một phần có thể được sửa/release độc lập.
- Có severity/priority khác nhau.
- Cần theo dõi riêng regression mới.
- Nhiều defect có cùng root cause nhưng cần xử lý độc lập.

Giữ defect cha hoặc ticket gốc làm điểm truy vết tới requirement ban đầu. Đặt quan hệ rõ như blocks, caused by, duplicates, relates to hoặc regression of theo khả năng của tracker.

Không tạo quá nhiều ticket con cho từng assertion nhỏ nếu chúng thuộc cùng một root cause và không có giá trị quản lý độc lập. Mục tiêu là ownership và tiến độ rõ, không phải tăng số lượng ticket.

## 32. Cập nhật test suite sau reopen

Khi phát hiện fix thiếu một nhánh, xem test suite có cần bổ sung regression case:

- Bổ sung test cho điều kiện bị bỏ sót.
- Đặt tên test theo behavior hoặc AC.
- Ghi requirement/AC ID.
- Tạo fixture riêng và reset được.
- Đảm bảo oracle độc lập.
- Thu evidence khi fail.
- Đưa test vào suite phù hợp theo thời gian và chi phí.
- Chạy test mới trên build chứa fix và trong regression liên quan.

Nếu test cũ quá rộng, tách thành các test nhỏ để failure chỉ ra tiêu chí nào chưa đạt. Nếu helper hoặc fixture chung gây ra vấn đề, cập nhật và kiểm tra caller có liên quan.

Không thêm test chỉ để tái tạo một chi tiết implementation. Test cần bảo vệ behavior đã thống nhất và chịu được refactor hợp lệ.

## 33. Bảo toàn lịch sử defect

Lịch sử defect giúp biết:

- Symptom ban đầu và phạm vi.
- Các lần chuyển trạng thái.
- Người xử lý và người xác nhận.
- Commit/build/release của từng fix.
- Kết quả từng lần retest.
- Lý do reopen hoặc close.
- Regression và defect liên quan.
- Quyết định thay đổi requirement.

Không xóa comment retest cũ hoặc thay thế expected ban đầu bằng expected mới mà không giữ lịch sử. Nếu ticket được sửa để rõ hơn, phân biệt nội dung ban đầu và phần clarification.

Khi reopen nhiều lần, thêm một mục retest riêng cho từng vòng với timestamp, build, outcome và evidence. Không ghi đè kết quả vòng trước.

## 34. Theo dõi reopen rate có ngữ cảnh

Tỷ lệ reopen có thể giúp nhận biết vấn đề trong quy trình fix hoặc verification, nhưng không nên dùng như chỉ số đánh giá cá nhân đơn lẻ.

Có thể theo dõi:

- Số defect được reopen theo release/component.
- Nguyên nhân reopen: partial fix, wrong build, regression, requirement ambiguity, environment hoặc test issue.
- Số vòng reopen trung bình.
- Thời gian từ fixed đến verified.
- Tỷ lệ fix được xác nhận ngay lần retest đầu.
- Tỷ lệ defect có requirement/AC và evidence đầy đủ.
- Số regression phát sinh từ các bản sửa.

Phân tích theo nhóm nguyên nhân giúp tìm cải tiến phù hợp. Reopen do môi trường chưa cập nhật khác với reopen do developer chỉ sửa symptom. Không tạo động lực đóng ticket sớm để giảm reopen rate.

## 35. Tự động hóa kiểm tra trạng thái fix

Pipeline hoặc defect workflow có thể hỗ trợ:

- Yêu cầu build/deployment reference trước khi chuyển sang Ready for retest.
- Liên kết test run và artifact với defect ID.
- Tạo comment hoặc evidence manifest sau retest.
- Chặn transition sang Verified nếu test bắt buộc chưa chạy.
- Giữ attempt history và không ghi đè artifact.
- Cảnh báo khi retest dùng build không chứa commit fix.
- Liên kết regression test với requirement/AC.

Automation chỉ hỗ trợ kiểm tra điều kiện. Nó không thể tự quyết định root cause hoặc requirement ambiguity nếu cần đánh giá của người có thẩm quyền. Không tự động đóng defect chỉ vì một test job màu xanh khi test đó không bao phủ toàn bộ acceptance criteria.

## 36. Những anti-pattern cần tránh

- **Đóng defect sau một happy path:** bỏ sót nhánh và điều kiện biên.
- **Reopen trên build cũ:** kết luận sai vì bản sửa chưa được triển khai.
- **Chỉ ghi “vẫn lỗi”:** không có bước tái hiện hoặc evidence mới.
- **Gộp lỗi mới vào defect gốc:** làm mờ scope và ownership.
- **Tạo defect mới để né reopen:** phá vỡ lịch sử và số liệu.
- **Coi retry pass là fix đã verified:** bỏ qua failure intermittent.
- **Thay expected để khớp actual:** hợp thức hóa behavior chưa được phê duyệt.
- **Bỏ qua role/tenant/platform:** chỉ xác nhận một cấu hình.
- **Không kiểm tra side effect:** UI/API đúng nhưng dữ liệu hoặc event vẫn sai.
- **Không lưu build/commit:** không biết code nào đã được retest.
- **Xóa evidence cũ:** mất lịch sử nguyên nhân và fix.
- **Giữ severity cũ mà không đánh giá:** priority có thể không còn phù hợp.
- **Mở rộng scope không có quyết định:** biến defect thành yêu cầu mới ngoài kế hoạch.
- **Đóng defect khi phần chưa test còn quan trọng:** nhầm not tested với pass.

## 37. Checklist xử lý defect mở lại

**Trước khi retest**

- [ ] Đọc defect gốc và acceptance criteria.
- [ ] Xác minh requirement/contract còn hiệu lực.
- [ ] Xác minh build, commit, deployment và feature flag.
- [ ] Xác nhận môi trường, migration, service và worker liên quan đã cập nhật.
- [ ] Chuẩn bị đúng precondition, role, tenant và test data.
- [ ] Lập danh sách tiêu chí cần kiểm tra.

**Trong khi retest**

- [ ] Chạy lại đúng bước tái hiện ban đầu.
- [ ] Kiểm tra từng tiêu chí, không chỉ happy path.
- [ ] Ghi rõ pass, fail và not tested.
- [ ] Kiểm tra boundary, negative path và side effect thuộc scope.
- [ ] Thu run/test/attempt ID, timestamp và evidence.
- [ ] Giữ riêng lịch sử từng retry.

**Khi quyết định trạng thái**

- [ ] Reopen nếu defect gốc vẫn vi phạm expected trong scope.
- [ ] Tạo defect mới nếu bản fix gây symptom độc lập.
- [ ] Tạo change request nếu expected mới ngoài requirement cũ.
- [ ] Block nếu build hoặc environment không đủ điều kiện xác minh.
- [ ] Cập nhật severity/priority với rationale.
- [ ] Giữ comment, evidence và resolution history.

**Trước khi đóng lại**

- [ ] Mọi acceptance criteria thuộc scope đã được xác minh.
- [ ] Regression liên quan đã chạy và kết quả được đánh giá.
- [ ] Evidence gắn với đúng build/release.
- [ ] Test mới đã được thêm hoặc cập nhật nếu cần.
- [ ] Owner/approver xác nhận theo workflow.
- [ ] Defect và test suite có liên kết traceability.

Xử lý reopen đúng cách giúp nhóm nhìn rõ phần bản sửa đã giải quyết và phần hành vi vẫn chưa đạt. Hãy xác minh đúng build, đọc lại expected đã thống nhất, retest từng tiêu chí và lưu bằng chứng theo từng attempt. Reopen defect gốc khi vấn đề ban đầu còn tồn tại; tạo defect liên kết khi bản sửa gây ra lỗi độc lập; dùng change request khi kỳ vọng thay đổi. Khi lịch sử, ownership và regression coverage được giữ đầy đủ, defect chỉ được đóng khi có đủ căn cứ cho thấy hành vi trong phạm vi đã cam kết thực sự được khôi phục.
