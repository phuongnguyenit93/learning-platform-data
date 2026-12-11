# Gắn người phụ trách, lý do và thời hạn xử lý test bị cách ly

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, test không ổn định có thể làm pipeline phát tín hiệu nhiễu, khiến nhóm khó phân biệt defect sản phẩm với lỗi của chính bộ kiểm thử. Trong một số trường hợp, nhóm cần tạm thời cách ly (quarantine) một test để phần kiểm thử còn lại tiếp tục cung cấp phản hồi đáng tin cậy. Tuy nhiên, cách ly test tạo ra một khoảng trống trong khả năng phát hiện lỗi. Nếu không có người chịu trách nhiệm, lý do rõ ràng và thời hạn xử lý, test có thể bị bỏ quên và khoảng trống đó trở thành vĩnh viễn.

Quarantine phải là một quyết định có kiểm soát, có thể truy vết và có ngày xem xét lại. Mỗi test bị cách ly cần gắn với **owner**, **lý do**, **bằng chứng**, **phạm vi ảnh hưởng**, **biện pháp giảm rủi ro** và **thời hạn xử lý**. Quality gate cũng phải biết test nào đang bị cách ly và chính sách nào cho phép pipeline tiếp tục.

## 1. Quarantine là gì và khi nào cần dùng?

Quarantine là trạng thái quản lý tạm thời cho một test đã được xác định có vấn đề về độ tin cậy hoặc điều kiện thực thi. Tùy framework và nền tảng CI, test có thể được đánh dấu để không chặn một số pipeline, chạy riêng trong job theo dõi, hoặc không tham gia vào tập test bắt buộc trong một khoảng thời gian được phê duyệt.

Quarantine thường phù hợp khi:

- Test có kết quả không nhất quán trong các lần chạy tương đương và nhóm đã có bằng chứng về flaky behavior.
- Test phụ thuộc dịch vụ sandbox hoặc môi trường không ổn định, làm tín hiệu của pipeline chính bị nhiễu.
- Một test có lỗi thiết kế hoặc dữ liệu dùng chung cần thời gian sửa, nhưng nhóm vẫn phải giữ lại bằng chứng và theo dõi ảnh hưởng.
- Một thay đổi nền tảng khiến test chưa thể chạy trong thời gian ngắn, trong khi đã có kế hoạch khắc phục và kiểm tra thay thế.

Quarantine không phải là cách xử lý mặc định cho mọi test fail. Nếu test tái hiện ổn định một defect sản phẩm, phải quản lý defect và áp dụng quality gate tương ứng. Không nên cách ly test chỉ vì kết quả của nó làm pipeline đỏ hoặc vì thời gian sửa khó dự đoán.

| Tình huống | Quarantine có phù hợp? | Cách xử lý chính |
|---|---|---|
| Test fail ổn định do defect sản phẩm | Thường không | Tạo defect, sửa sản phẩm và giữ test làm gate |
| Test flaky đã có bằng chứng | Có thể, tạm thời | Gắn owner, ticket, deadline, theo dõi và test thay thế nếu cần |
| Dịch vụ kiểm thử bên ngoài gián đoạn | Có thể cho phạm vi bị ảnh hưởng | Quản lý dependency/hạ tầng, giữ integration signal và phương án kiểm tra khác |
| Test bị hỏng do đổi API nhưng chưa cập nhật | Không nên tự động | Cập nhật contract/test cùng thay đổi API; gate theo rủi ro |
| Test quá chậm nhưng vẫn ổn định | Không phải lý do đủ | Tối ưu, phân tầng hoặc chuyển lịch chạy theo chính sách |
| Test không còn phù hợp với yêu cầu sản phẩm | Không nên quarantine vô thời hạn | Review yêu cầu và xóa/thay thế test bằng quyết định có ghi nhận |

## 2. Phân biệt quarantine với skip, disable và expected failure

Các cơ chế này có thể trông giống nhau trong report nhưng mang ý nghĩa khác nhau:

- **Quarantine:** test vẫn được quản lý như một nghĩa vụ cần xử lý. Nó có owner, lý do, ticket, deadline, trạng thái theo dõi và điều kiện gỡ cách ly.
- **Skip:** test không được thực thi trong lần chạy vì điều kiện hoặc cấu hình đã xác định. Skip cần có lý do và phải được báo cáo; skip không tự tạo ra quy trình khắc phục.
- **Disable:** test bị tắt ở mức cấu hình hoặc mã nguồn. Nếu không có metadata và quy trình review, việc disable dễ làm test biến mất khỏi tầm nhìn.
- **Expected failure / xfail:** test được kỳ vọng thất bại trong một điều kiện cụ thể. Khi hành vi thay đổi và test pass, framework có thể báo XPASS để nhóm xem xét cập nhật trạng thái. Xfail không thay thế quản lý owner và deadline.

Quarantine có thể được triển khai bằng tag, danh sách manifest, annotation hoặc cấu hình riêng của CI. Dù dùng cơ chế nào, report tổng hợp vẫn phải thể hiện test đang bị cách ly, số lần chạy, kết quả, người chịu trách nhiệm và ngày hết hạn.

## 3. Nguyên tắc quản lý test bị cách ly

Một quy trình quarantine đáng tin cậy cần tuân theo các nguyên tắc sau:

1. **Có bằng chứng trước khi cách ly.** Lưu lần fail đầu tiên, các lần retry, môi trường, seed, log và tần suất lỗi.
2. **Có owner chịu trách nhiệm.** Mỗi mục quarantine có một cá nhân hoặc vai trò/nhóm chịu trách nhiệm chính; có thể thêm người phối hợp.
3. **Có lý do cụ thể.** Mô tả triệu chứng và nguyên nhân đang nghi ngờ, phân biệt điều đã xác minh với giả thuyết.
4. **Có ticket hoặc đầu việc theo dõi.** Liên kết tới defect, task hoặc incident để tiến độ được quản lý.
5. **Có thời hạn xem xét.** Ghi ngày hết hạn hoặc ngày review kế tiếp; không để mục cách ly không có mốc thời gian.
6. **Có biện pháp giảm rủi ro.** Xác định test, monitor hoặc kiểm tra thay thế nào vẫn bảo vệ hành vi quan trọng.
7. **Có chính sách quality gate rõ ràng.** Chỉ những test và pipeline được phê duyệt mới được áp dụng ngoại lệ.
8. **Có điều kiện gỡ quarantine.** Nêu rõ bằng chứng cần đạt trước khi đưa test trở lại gate bắt buộc.
9. **Có lịch sử thay đổi.** Ghi ai tạo, ai phê duyệt, ai gia hạn, ai đóng và vì sao.

Quarantine là trạng thái của test trong một phạm vi và khoảng thời gian xác định. Một test có thể được cách ly cho một môi trường hoặc một job cụ thể, trong khi vẫn chạy bắt buộc ở môi trường khác. Phạm vi này phải được ghi rõ để không vô tình tắt kiểm tra rộng hơn cần thiết.

## 4. Gắn owner rõ ràng

Owner là người chịu trách nhiệm đưa test ra khỏi trạng thái quarantine hoặc trình bày quyết định thay thế có căn cứ. Owner không nhất thiết là người viết test ban đầu; nên chọn người hoặc nhóm có khả năng sửa test, sản phẩm hay dependency gây ra vấn đề.

Thông tin owner nên bao gồm:

- **Primary owner:** cá nhân hoặc nhóm chịu trách nhiệm chính.
- **Owning team:** nhóm sở hữu module hoặc test suite.
- **Supporting owner:** nhóm phụ thuộc như Platform, SRE, Data hoặc nhà cung cấp dịch vụ nội bộ nếu cần phối hợp.
- **Escalation contact:** vai trò nhận thông báo khi quá hạn hoặc ảnh hưởng vượt phạm vi dự kiến.

Không nên chỉ ghi tên nhóm chung chung nếu không có cơ chế phân công cá nhân theo dõi. Ngược lại, không gắn trách nhiệm cho một cá nhân không có quyền sửa hoặc điều phối dependency. Nhóm sở hữu test và nhóm sở hữu thành phần gây lỗi có thể khác nhau; cần phân định ai điều phối và ai thực hiện từng phần.

| Vai trò | Trách nhiệm |
|---|---|
| Test owner | Thu thập bằng chứng, xác định cách tái hiện, cập nhật test và xác minh độ ổn định |
| Component owner | Sửa defect trong logic sản phẩm hoặc contract nếu nguyên nhân thuộc thành phần |
| Platform/Infrastructure owner | Điều tra runner, mạng, quota, image hoặc dịch vụ kiểm thử |
| QA/Test lead | Đánh giá phạm vi, rủi ro, biện pháp thay thế và trạng thái quarantine |
| Release owner | Quyết định ngoại lệ quality gate ở mốc phát hành theo thẩm quyền |

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ, nhưng trách nhiệm và người phê duyệt ngoại lệ vẫn cần được ghi rõ.

## 5. Viết lý do quarantine có thể kiểm chứng

Lý do như “test flaky”, “CI lỗi” hoặc “hay timeout” không đủ để người khác hiểu và đánh giá rủi ro. Lý do nên mô tả:

- Test ID, module và hành vi đang kiểm tra.
- Triệu chứng chính xác, ví dụ assertion, timeout hoặc lỗi hạ tầng.
- Tần suất quan sát và mẫu số, chẳng hạn 4 lần fail trong 60 lần chạy.
- Môi trường, shard, worker, runtime và điều kiện tải liên quan.
- Bằng chứng: run ID, report, log, trace, screenshot hoặc ticket.
- Nguyên nhân đã xác minh hoặc giả thuyết hiện tại; ghi rõ phần chưa biết.
- Vì sao test cần cách ly và điều gì có thể bị bỏ sót khi cách ly.

Ví dụ lý do tốt:

> `payments/refund_webhook_retries` thất bại 4/60 lần trên runner Linux với 4 worker. Các lần fail đều timeout khi gọi payment sandbox; trace và request ID đã được đính kèm ticket `QA-1842`. Chưa xác minh được sandbox hay giới hạn connection pool là nguyên nhân. Test được chuyển sang job theo dõi riêng trong 7 ngày; contract test và integration test dùng sandbox stub vẫn chạy bắt buộc. Test không được tính là pass của gate end-to-end.

Ví dụ này cho biết phạm vi, tần suất, bằng chứng, mức độ chắc chắn và biện pháp giảm rủi ro. Nếu chưa biết nguyên nhân, ghi “chưa xác định” thay vì chọn một nguyên nhân nghe hợp lý.

## 6. Đặt thời hạn xử lý và lịch review

Mỗi mục quarantine phải có ít nhất một ngày review kế tiếp và một hạn xử lý dự kiến. Hai mốc này có thể khác nhau:

- **Review date:** ngày nhóm kiểm tra lại bằng chứng, tiến độ, rủi ro và quyết định tiếp tục/gỡ cách ly.
- **Due date / expiry date:** hạn hoàn thành khắc phục hoặc hạn cuối của ngoại lệ hiện tại.

Không dùng một deadline xa để thay thế các lần review ngắn. Một test có thể cần nhiều tuần để sửa, nhưng nhóm vẫn phải xem lại rủi ro thường xuyên. Thời hạn phụ thuộc mức độ ảnh hưởng; ví dụ, test của luồng thanh toán hoặc dữ liệu quan trọng cần được xem xét sớm hơn test phụ trợ ít rủi ro.

Quy tắc tham khảo:

| Mức ảnh hưởng | Review ban đầu gợi ý | Hạn quarantine tham khảo |
|---|---:|---:|
| Nghiêm trọng hoặc liên quan bảo mật/dữ liệu | Trong ngày làm việc | Chỉ ngoại lệ rất ngắn và cần phê duyệt cấp phù hợp |
| Cao, ảnh hưởng luồng chính hoặc gate phát hành | Trong 1–2 ngày làm việc | Vài ngày, phải có phương án giảm rủi ro |
| Trung bình, phạm vi hẹp và có kiểm tra thay thế | Trong một tuần | Thường không quá một chu kỳ sprint nếu chính sách cho phép |
| Thấp, test phụ trợ ít rủi ro | Theo lịch review nhóm | Có hạn cụ thể và không tự gia hạn |

Đây là mốc tham khảo, không thay thế SLA hoặc chính sách release của tổ chức. Nếu quá hạn, quarantine phải chuyển sang trạng thái cần hành động: escalated, gate blocked hoặc được gia hạn có phê duyệt. Không tự động gia hạn chỉ vì test vẫn đang fail.

## 7. Manifest quản lý quarantine

Nên quản lý các mục quarantine ở một nguồn dữ liệu có phiên bản và có thể kiểm tra tự động. Có thể dùng YAML, JSON, hệ thống test management hoặc ticketing tool. Một manifest minh họa:

```yaml
quarantined_tests:
  - test_id: payments/refund_webhook_retries
    status: QUARANTINED
    primary_owner: qa-payments-owner
    owning_team: payments
    supporting_team: platform
    ticket: QA-1842
    reason: >-
      Timeout không ổn định khi gọi payment sandbox trên Linux runner
      với concurrency 4; nguyên nhân cụ thể đang được điều tra.
    evidence:
      - run_id: ci-2026-12-11-042
      - report: artifacts/payments/refund-webhook/report.xml
      - trace: trace-id-from-failed-attempt
    affected_scope:
      environments: [linux-node22]
      pipelines: [pull-request, main]
    mitigation:
      - contract test của webhook vẫn là gate bắt buộc
      - integration test với sandbox stub chạy trong pull request
    quarantined_at: 2026-12-11
    review_date: 2026-12-14
    due_date: 2026-12-18
    exit_criteria:
      - nguyên nhân được xác định và xử lý
      - test đạt 30 lần liên tiếp trong cấu hình mục tiêu
      - integration test thật được xác minh trên Linux runner
    approved_by: qa-test-lead
```

Đây là cấu trúc minh họa, không phải schema bắt buộc. Tên trường và giá trị phải được chuẩn hóa theo hệ thống của tổ chức. Nếu lưu manifest trong repository, cần có schema validation để bắt buộc `test_id`, owner, ticket, reason, review date, due date, scope, mitigation và exit criteria. Không để một mục có thể merge khi thiếu các trường bắt buộc.

Ngày và thời gian nên dùng định dạng ISO 8601. Nếu cần thời điểm chính xác, dùng timestamp có timezone, ví dụ `2026-12-14T09:00:00Z`. Hệ thống quản lý nên tính trạng thái quá hạn dựa trên thời điểm hiện tại và múi giờ đã thống nhất.

## 8. Quarantine ảnh hưởng quality gate như thế nào?

Không có một cách xử lý duy nhất cho mọi loại test. Chính sách gate phải phân biệt mức quan trọng và phạm vi cách ly.

| Loại test | Xử lý gate gợi ý |
|---|---|
| Test bảo mật, dữ liệu, giao dịch hoặc luồng phát hành trọng yếu | Không miễn gate chỉ bằng cách quarantine; cần phê duyệt ngoại lệ cấp phù hợp và biện pháp kiểm soát thay thế |
| Test hồi quy bắt buộc của chức năng chính | Gate có thể tiếp tục chỉ khi chính sách cho phép, có test thay thế đủ phạm vi và thời hạn ngắn |
| Test phụ trợ ít rủi ro | Có thể chuyển khỏi gate PR sang job theo dõi riêng, nhưng vẫn hiển thị trong report |
| Test phụ thuộc dịch vụ bên ngoài không ổn định | Duy trì contract/synthetic test thay thế và chạy integration thật theo lịch hoặc môi trường chuyên biệt |
| Test đã lỗi thời hoặc không còn yêu cầu tương ứng | Review yêu cầu và quyết định xóa/thay thế bằng change được review; không giữ quarantine vô thời hạn |

Quality gate nên hiển thị tối thiểu:

- Số test đang quarantine và số test hết hạn.
- Test ID, owner, ticket, lý do và phạm vi môi trường/pipeline.
- Gate nào bị ảnh hưởng và test thay thế đang chạy.
- Kết quả job theo dõi riêng và lịch sử fail/retry.
- Ngoại lệ nào đã được phê duyệt, bởi ai và đến thời điểm nào.

Một pipeline không được báo “tất cả test đều pass” nếu có test bị cách ly. Trạng thái có thể là `PASSED_WITH_QUARANTINE` hoặc trạng thái tương đương theo hệ thống, kèm danh sách ngoại lệ. Nếu test bắt buộc bị cách ly mà không có phê duyệt hoặc biện pháp thay thế, gate cần fail hoặc chuyển sang trạng thái cần quyết định, theo chính sách phát hành.

## 9. Biện pháp giảm rủi ro trong thời gian quarantine

Quarantine làm giảm một lớp bảo vệ. Trước khi áp dụng, đánh giá test đang kiểm soát rủi ro gì và chọn biện pháp thay thế phù hợp:

- Giữ unit/component test ổn định kiểm tra logic cốt lõi.
- Thêm contract test hoặc consumer test ít phụ thuộc dịch vụ bên ngoài.
- Dùng stub/mock cho tầng test phù hợp nhưng vẫn giữ integration test thật ở một job riêng.
- Chạy test trong môi trường chuyên biệt hoặc với concurrency thấp hơn để thu thập bằng chứng.
- Thêm health check, synthetic monitoring hoặc kiểm tra thủ công có ghi nhận ở mốc phát hành.
- Tăng quan sát log/metric/trace cho dependency đang gây nhiễu.
- Giới hạn ngoại lệ vào đúng môi trường hoặc pipeline bị ảnh hưởng.

Biện pháp thay thế phải kiểm soát cùng rủi ro hoặc nêu rõ phần rủi ro chưa được bao phủ. Ví dụ, contract test với stub xác minh cấu trúc và hành vi giao tiếp, nhưng không chứng minh dịch vụ bên ngoài đang hoạt động ổn định. Không mô tả stub test như bằng chứng thay thế hoàn toàn cho integration test thật.

## 10. Quy trình tạo, phê duyệt và theo dõi quarantine

Một luồng quản lý rõ ràng có thể gồm:

1. **Phát hiện:** test thất bại; lưu report, log, môi trường và lịch sử attempts.
2. **Phân loại:** xác định lỗi sản phẩm, lỗi test, dữ liệu, hạ tầng hay dependency; đánh giá mức ảnh hưởng.
3. **Đề xuất:** test owner tạo mục quarantine với lý do, phạm vi, ticket, owner, deadline, biện pháp giảm rủi ro và exit criteria.
4. **Review/phê duyệt:** QA/Test lead và owner liên quan xác nhận việc cách ly; release owner phê duyệt ngoại lệ nếu gate phát hành bị ảnh hưởng.
5. **Áp dụng:** pipeline đọc manifest, gắn nhãn test, chuyển test vào job theo dõi hoặc áp dụng chính sách gate đã duyệt.
6. **Theo dõi:** cập nhật kết quả từng lần chạy, tiến độ ticket, review date và rủi ro.
7. **Xử lý đến hạn:** gỡ quarantine, gia hạn có phê duyệt hoặc escalated/blocked theo chính sách.
8. **Đóng:** xác minh exit criteria, chạy lại trên môi trường mục tiêu, cập nhật manifest và lưu bằng chứng.

```mermaid
flowchart TD
    A[Test thất bại hoặc flaky] --> B[Lưu bằng chứng và phân loại]
    B --> C{Có đủ lý do để quarantine?}
    C -->|Không| D[Giữ gate và tiếp tục điều tra]
    C -->|Có| E[Tạo mục quarantine]
    E --> F[Gắn owner, ticket, reason, scope, deadline]
    F --> G[Đánh giá mitigation và exit criteria]
    G --> H{Được phê duyệt?}
    H -->|Không| D
    H -->|Có| I[Áp dụng policy gate và job theo dõi]
    I --> J[Review định kỳ và kiểm tra hạn]
    J --> K{Đã đạt exit criteria?}
    K -->|Có| L[Gỡ quarantine và chạy gate bắt buộc]
    K -->|Chưa, còn hạn| J
    K -->|Quá hạn| M[Escalate, block hoặc gia hạn có phê duyệt]
    M --> J
```

Quy trình cần có người chịu trách nhiệm ở từng bước. Việc tạo tag trong code không đồng nghĩa với việc quarantine đã được phê duyệt.

## 11. Theo dõi deadline và xử lý mục quá hạn

Một mục quarantine có deadline chỉ hữu ích khi có cơ chế phát hiện sắp đến hạn và quá hạn. Dashboard hoặc job kiểm tra manifest nên phân nhóm:

- **Mới tạo:** chưa qua lần review đầu tiên.
- **Đang xử lý:** owner có tiến độ và bằng chứng mới.
- **Sắp đến hạn:** cần review và quyết định trước expiry.
- **Quá hạn:** chưa đạt exit criteria và chưa có gia hạn hợp lệ.
- **Chờ xác minh:** bản sửa đã có nhưng chưa hoàn tất kiểm tra ở môi trường mục tiêu.
- **Đã gỡ:** test trở lại gate bắt buộc.
- **Đã thay thế/xóa:** có quyết định kỹ thuật và liên kết test thay thế hoặc thay đổi yêu cầu.

Khi quá hạn:

1. Thông báo owner và owning team.
2. Đánh giá lại rủi ro và phạm vi ảnh hưởng.
3. Nếu gate trọng yếu bị mất, block bước phát hành hoặc yêu cầu phê duyệt ngoại lệ mới.
4. Chỉ gia hạn khi có lý do, bằng chứng tiến độ, mitigation còn hiệu lực, người phê duyệt và deadline mới.
5. Ghi lịch sử gia hạn để phát hiện test bị giữ cách ly nhiều chu kỳ.

Không xóa mục quá hạn khỏi dashboard hoặc tự động chuyển thành trạng thái pass. Nếu tổ chức cho phép nhiều lần gia hạn, đặt ngưỡng escalation sau số lần hoặc khoảng thời gian nhất định.

## 12. Điều kiện gỡ quarantine

Gỡ quarantine khi test đã được sửa, thay thế hoặc có quyết định loại bỏ có căn cứ. Với test được khôi phục, cần xác minh:

- Nguyên nhân gây lỗi đã được xử lý hoặc điều kiện gây lỗi đã được kiểm soát.
- Test có thể tái hiện đúng defect trước sửa nếu đây là regression test.
- Test chạy ổn định theo số lần và cấu hình đã thống nhất.
- Test đạt trên môi trường từng phát hiện lỗi và các môi trường bắt buộc khác.
- Dữ liệu, fixture, dependency và cleanup không gây ảnh hưởng chéo.
- Report không có retry ẩn hoặc skip ngoài chính sách.
- Quality gate nhận lại test và tổng hợp kết quả đúng.
- Owner và reviewer đã cập nhật ticket, manifest và bằng chứng.

Nếu test không còn cần thiết, cần có review xác nhận yêu cầu đã thay đổi hoặc có test khác bao phủ cùng rủi ro. Xóa test phải đi qua review như một thay đổi test suite bình thường; không đóng quarantine bằng cách xóa tag mà không giải thích.

## 13. Chỉ số quản lý quarantine

Theo dõi quarantine như một danh mục nợ kỹ thuật có tác động đến chất lượng:

| Chỉ số | Cách hiểu | Tín hiệu cần chú ý |
|---|---|---|
| Quarantined test count | Số test đang cách ly | Tăng liên tục có thể cho thấy vấn đề chất lượng suite hoặc hạ tầng |
| Quarantine age | Thời gian từ lúc bắt đầu cách ly | Tuổi cao cho thấy ticket bị đình trệ |
| Overdue rate | Tỷ lệ mục đã quá hạn | Owner, quy trình review hoặc deadline chưa hiệu quả |
| Re-quarantine rate | Test được gỡ rồi lại phải cách ly | Bản sửa chưa xử lý nguyên nhân hoặc tiêu chí exit quá yếu |
| Time to restore | Thời gian từ quarantine đến khi test trở lại gate | Đo khả năng xử lý flaky test và dependency |
| Retry-pass rate | Tỷ lệ test fail lần đầu nhưng pass sau retry | Phát hiện flaky behavior bị che bởi retry |
| Coverage gap | Rủi ro/chức năng không còn test bắt buộc bao phủ | Đánh giá mức độ cần mitigation hoặc chặn release |
| Extension count | Số lần một mục được gia hạn | Phát hiện ngoại lệ kéo dài và cần escalation |

Nên xem số lượng cùng mức độ rủi ro. Mười test phụ trợ ít ảnh hưởng không tương đương một test kiểm soát giao dịch hoặc quyền truy cập bị cách ly. Dashboard cần cho phép lọc theo module, owner, severity, pipeline, môi trường và tuổi quarantine.

## 14. Ví dụ quản lý một test bị cách ly

Giả sử test `orders/duplicate_webhook_is_idempotent` thỉnh thoảng fail khi chạy song song trên Linux. Nhóm đã ghi nhận 5 lần fail trong 100 lần chạy, còn khi chạy tuần tự thì chưa thấy lỗi. Log cho thấy hai worker cùng xử lý một order ID; nguyên nhân đang được điều tra.

Mục quarantine có thể được quản lý như sau:

| Trường | Giá trị minh họa |
|---|---|
| Test ID | `orders/duplicate_webhook_is_idempotent` |
| Primary owner | `qa-orders-owner` |
| Owning team | `orders` |
| Supporting team | `platform` |
| Ticket | `QA-1842` |
| Reason | 5/100 lần fail trên Linux khi concurrency 4; nghi ngờ tranh chấp xử lý webhook |
| Scope | Job pull request trên Linux; test vẫn chạy trong job theo dõi riêng |
| Mitigation | Unit test idempotency và integration test tuần tự vẫn là gate; dashboard theo dõi kết quả song song |
| Review date | `2026-12-14` |
| Due date | `2026-12-18` |
| Exit criteria | Sửa race condition, test pass 30 lần trong cấu hình concurrency 4, xác minh trên Linux và Windows |

Trong thời gian quarantine, pipeline không được báo rằng idempotency đã được xác minh đầy đủ trên cấu hình song song. Gate phải hiển thị ngoại lệ và phần kiểm tra thay thế. Nếu đến hạn mà chưa sửa, owner báo tiến độ và xin gia hạn có phê duyệt hoặc chấp nhận việc gate bị block theo chính sách.

## 15. Tích hợp chính sách quarantine vào CI/CD

Pipeline có thể đọc manifest để xác định test nào được chạy trong job bắt buộc và test nào được chạy trong job theo dõi. Cấu hình dưới đây chỉ minh họa ý tưởng:

```yaml
stages:
  - validate_quarantine_manifest
  - required_tests
  - quarantined_tests_monitor
  - quality_gate

validate_quarantine_manifest:
  script:
    - validate-required-fields
    - reject-missing-owner-ticket-reason-or-deadline
    - detect-expired-quarantine

required_tests:
  script:
    - run-tests-excluding-approved-quarantine-list
  artifacts:
    when: always
    paths:
      - reports/required-tests/

quarantined_tests_monitor:
  allow_failure: true
  script:
    - run-quarantined-tests-with-diagnostics
  artifacts:
    when: always
    paths:
      - reports/quarantined-tests/

quality_gate:
  script:
    - verify-required-test-results
    - verify-quarantine-approvals-and-expiry
    - publish-gate-status-with-exceptions
```

Trong triển khai thực tế, `allow_failure` chỉ là hành vi kỹ thuật của nền tảng CI, không phải quyết định quản trị. Cần xác minh cách nó ảnh hưởng trạng thái pipeline, merge protection và release gate. Job theo dõi có thể được phép không chặn một pull request theo chính sách, nhưng lỗi của nó vẫn phải được lưu và hiển thị. Validator cần từ chối mục thiếu metadata hoặc quá hạn không được phê duyệt.

Không nên để mỗi developer tự thêm annotation quarantine trong test mà không có manifest hoặc review. Cơ chế thêm, sửa, gia hạn và xóa mục quarantine cần có owner, audit trail và quyền phù hợp.

## 16. Bảo đảm báo cáo không che khuất test bị cách ly

Báo cáo tổng hợp nên tách ít nhất các nhóm:

- Test pass ngay lần đầu.
- Test fail.
- Test pass sau retry.
- Test bị skip hoặc blocked.
- Test đang quarantine.
- Test quarantine có kết quả fail/pass trong job theo dõi.
- Test quarantine đã quá hạn hoặc thiếu owner/deadline.
- Test không có report hoặc không được chạy theo kế hoạch.

Không cộng test quarantine vào số pass. Nếu test được chạy trong job riêng và pass, có thể ghi “pass trong job theo dõi” nhưng chỉ chuyển thành pass của gate bắt buộc sau khi gỡ quarantine và chạy lại trong cấu hình gate chính thức.

Khi tính tỷ lệ, nêu rõ mẫu số. Ví dụ, tỷ lệ pass của nhóm test bắt buộc đang hoạt động không bao gồm test quarantine; do đó phải hiển thị riêng số test quarantine và coverage gap để người đọc không hiểu tỷ lệ cao là toàn bộ suite đã được xác minh.

## 17. Những sai lầm thường gặp

- Cách ly test mà không có owner hoặc chỉ gán cho một nhóm không có người theo dõi.
- Lý do chỉ ghi “flaky” mà không có tần suất, môi trường và bằng chứng.
- Không tạo ticket hoặc không liên kết tới defect/incident liên quan.
- Đặt deadline rất xa hoặc để trống ngày review.
- Tự động gia hạn khi test chưa được sửa.
- Quarantine test trọng yếu mà không có mitigation hoặc phê duyệt phù hợp.
- Chuyển test sang job không chặn rồi không bao giờ xem report của job đó.
- Coi retry-pass là pass sạch và bỏ qua lần fail đầu tiên.
- Xóa test khỏi báo cáo hoặc khỏi repository để làm pipeline xanh.
- Gỡ quarantine chỉ vì một lần chạy pass.
- Không theo dõi số lần quarantine lại, tuổi mục và khoảng trống coverage.

## 18. Checklist tạo và quản lý quarantine

- [ ] Có bằng chứng của lần fail đầu tiên và lịch sử các attempts.
- [ ] Đã phân loại vấn đề và đánh giá liệu quarantine có thực sự cần thiết.
- [ ] Có test ID ổn định, module và phạm vi pipeline/môi trường rõ ràng.
- [ ] Có primary owner và owning team; vai trò hỗ trợ được xác định nếu cần.
- [ ] Có ticket hoặc đầu việc liên kết.
- [ ] Lý do mô tả triệu chứng, tần suất, điều kiện và phần chưa xác minh.
- [ ] Có review date, due/expiry date và định dạng thời gian rõ ràng.
- [ ] Có biện pháp giảm rủi ro và test thay thế phù hợp.
- [ ] Có exit criteria đo được để gỡ quarantine.
- [ ] Việc cách ly được phê duyệt theo mức ảnh hưởng và chính sách gate.
- [ ] Manifest được validator kiểm tra; thiếu metadata hoặc quá hạn được phát hiện.
- [ ] Report vẫn hiển thị kết quả của test bị cách ly và các lần retry.
- [ ] Có thông báo sắp đến hạn, quá hạn và quy trình escalation.
- [ ] Gia hạn có lý do, tiến độ, mitigation, người phê duyệt và deadline mới.
- [ ] Gỡ quarantine sau khi xác minh trên môi trường mục tiêu và cập nhật ticket/manifest.

Quarantine chỉ giúp duy trì tín hiệu kiểm thử khi được quản lý như một ngoại lệ có thời hạn. Owner rõ ràng tạo trách nhiệm xử lý; lý do và bằng chứng giúp đánh giá đúng rủi ro; deadline và lịch review ngăn ngoại lệ bị quên; mitigation và quality gate bảo vệ phần chức năng còn lại. Khi test được khôi phục hoặc thay thế bằng quyết định có căn cứ, khoảng trống kiểm thử mới thực sự được đóng lại.
