# Rà soát ngoại lệ để tránh tích lũy kiểm tra bị vô hiệu hóa

Quality gate là tập hợp điều kiện kiểm soát chất lượng trước khi hợp nhất mã, tạo bản phát hành hoặc triển khai. Trong thực tế, đôi khi nhóm cần tạm bỏ qua một kiểm tra: một test đang flaky, scanner tạo cảnh báo sai, môi trường phụ trợ không sẵn sàng hoặc một thành phần cũ chưa thể đáp ứng ngưỡng mới. Ngoại lệ có thể giúp công việc tiếp tục, nhưng nếu không có giới hạn và rà soát, các lần bỏ qua tạm thời sẽ tích lũy thành trạng thái mặc định. Khi đó, quality gate vẫn hiển thị màu xanh nhưng không còn kiểm soát được rủi ro mà nó được thiết kế để ngăn chặn.

Quản trị ngoại lệ cần làm rõ kiểm tra nào bị ảnh hưởng, vì sao cần ngoại lệ, ai chấp thuận, rủi ro nào được chấp nhận, ngoại lệ hết hiệu lực khi nào và điều kiện nào cho phép khôi phục kiểm tra. Rà soát định kỳ giúp phát hiện ngoại lệ quá hạn, chủ sở hữu đã thay đổi, lý do không còn đúng hoặc các kiểm tra bị vô hiệu hóa mà không có kế hoạch khôi phục.

## 1. Hiểu đúng ngoại lệ của quality gate

Ngoại lệ là một quyết định có phạm vi cho phép một điều kiện kiểm soát không áp dụng hoặc không chặn một luồng công việc trong một khoảng thời gian hay một bối cảnh được xác định. Ngoại lệ không làm thay đổi mục tiêu chất lượng của gate; nó ghi nhận rủi ro mà nhóm tạm thời chấp nhận và cách quản lý rủi ro đó.

Các dạng ngoại lệ thường gặp:

| Dạng | Ví dụ | Rủi ro cần ghi nhận |
|---|---|---|
| Bỏ qua một test cụ thể | Tạm quarantine một test flaky | Chức năng được test đó bao phủ có thể không được kiểm tra trong pipeline chặn merge |
| Bỏ qua một nhóm test | Tạm bỏ integration suite khi dịch vụ phụ trợ đang bảo trì | Phạm vi kiểm thử tích hợp bị giảm |
| Cho phép một finding cụ thể | Suppress một cảnh báo static analysis đã xác nhận là false positive | Cảnh báo tương tự hoặc finding mới có thể bị che nếu phạm vi suppression quá rộng |
| Nới ngưỡng quality gate | Tạm chấp nhận coverage thấp hơn trong một nhánh bảo trì | Mức độ bao phủ hồi quy thấp hơn tiêu chuẩn |
| Bỏ qua một bước kiểm tra | Tạm bỏ performance check do runner chuyên dụng không sẵn sàng | Hồi quy hiệu năng có thể lọt qua gate |
| Cho phép job không đạt nhưng pipeline tiếp tục | Job được cấu hình không chặn kết quả tổng thể | Trạng thái tổng hợp có thể không phản ánh đúng mức độ kiểm tra đã hoàn tất |

Phải phân biệt **bỏ qua có kiểm soát** với **mất kiểm tra ngoài ý muốn**. Ví dụ, một test bị đánh dấu skip trong mã nguồn, một job bị workflow condition bỏ qua và một quality gate được miễn trừ là ba sự kiện khác nhau. Mỗi loại cần bằng chứng và cơ chế kiểm soát phù hợp.

## 2. Phân biệt ngoại lệ, quarantine và false positive

Các khái niệm này thường bị dùng lẫn nhau nhưng có mục đích khác nhau.

| Khái niệm | Ý nghĩa | Yêu cầu quản lý |
|---|---|---|
| Exception/waiver | Cho phép không áp dụng một quy tắc hoặc không chặn pipeline trong phạm vi được duyệt | Có lý do, phạm vi, owner, người duyệt, thời hạn và rủi ro |
| Quarantine | Tách test không ổn định khỏi gate chính trong lúc điều tra | Giữ test trong danh sách theo dõi, tiếp tục thu thập kết quả và có kế hoạch đưa trở lại |
| Skip | Test không được thực thi do điều kiện hoặc chỉ thị trong test runner | Báo cáo phải cho biết test bị skip, lý do và điều kiện kích hoạt |
| Suppression | Ẩn hoặc loại một finding cụ thể khỏi báo cáo/chặn gate | Phạm vi suppression phải gắn với finding và có ngày xem xét lại |
| False positive | Công cụ báo finding nhưng kiểm tra cho thấy không có vấn đề thực tế theo quy tắc áp dụng | Lưu phân tích và bằng chứng; tránh suppress cả quy tắc nếu chỉ một finding sai |
| Failure accepted | Nhóm chấp nhận một kết quả không đạt trong bối cảnh được xác định | Ghi rõ ai chấp thuận rủi ro và luồng nào được phép tiếp tục |

Quarantine không phải cách xóa test khỏi hệ thống. Test vẫn cần chạy trong một luồng riêng hoặc được theo dõi để biết lỗi còn tồn tại hay không. Suppression cũng không tự chứng minh finding là false positive; quyết định cần dựa trên phân tích và có thể được xem xét lại khi scanner hoặc mã nguồn thay đổi.

## 3. Khi nào nên tạo ngoại lệ?

Ngoại lệ chỉ nên được xem xét khi có lý do cụ thể, có thể giải thích và không có phương án xử lý an toàn hơn trong thời điểm đó. Các tình huống có thể cân nhắc:

- Test đã xác nhận flaky và đang làm chặn pipeline, trong khi nhóm đã mở issue điều tra và có kế hoạch sửa.
- Một dịch vụ phụ trợ hoặc môi trường kiểm thử gặp sự cố đã được xác nhận, làm cho một nhóm test không thể đánh giá chất lượng mã trong lần chạy hiện tại.
- Finding được phân tích là false positive trong một phiên bản scanner cụ thể, có bằng chứng kỹ thuật và phạm vi suppression chính xác.
- Một ngưỡng cũ chưa thể áp dụng ngay cho nhánh bảo trì hoặc thành phần legacy, nhưng đã có lộ trình giảm nợ chất lượng.
- Một kiểm tra chuyên biệt không phù hợp với loại thay đổi hiện tại và có quy tắc thay thế đã được phê duyệt.

Trước khi tạo ngoại lệ, hãy cân nhắc các phương án khác: sửa test, sửa dữ liệu, khôi phục môi trường, cập nhật rule, tách finding sai khỏi finding thật, chạy lại kiểm tra trong môi trường đúng hoặc điều chỉnh pipeline để chỉ áp dụng gate phù hợp. Ngoại lệ không nên trở thành cách xử lý mặc định cho một lỗi lặp đi lặp lại.

Không miễn trừ tùy tiện các kiểm tra bảo mật, quyền truy cập, tính toàn vẹn dữ liệu, tuân thủ hoặc kiểm soát bắt buộc. Nếu tổ chức có quy trình phê duyệt chuyên biệt cho các lĩnh vực này, phải dùng đúng quy trình và người có thẩm quyền.

## 4. Đánh giá rủi ro trước khi chấp thuận

Người duyệt cần hiểu phần bảo vệ nào bị giảm và khả năng rủi ro đi tới người dùng hoặc môi trường phát hành. Có thể đánh giá theo các câu hỏi:

1. Kiểm tra bị bỏ qua bảo vệ chức năng, dữ liệu hoặc thuộc tính chất lượng nào?
2. Phạm vi thay đổi nào chịu ảnh hưởng: một test, một module, một nhánh hay toàn repository?
3. Ngoại lệ chỉ áp dụng cho một lần chạy, một pull request, một phiên bản hay trong một khoảng thời gian?
4. Có kiểm tra thay thế nào vẫn chạy để giảm rủi ro không?
5. Nếu vấn đề bị bỏ sót, hậu quả và khả năng phát hiện sau đó là gì?
6. Ai chịu trách nhiệm theo dõi và ai có quyền gia hạn hoặc thu hồi ngoại lệ?
7. Có thể tự động hết hạn hoặc chặn pipeline khi ngoại lệ hết hạn không?

Ví dụ, tạm quarantine một test giao diện ít quan trọng có thể có rủi ro thấp hơn việc bỏ qua toàn bộ test thanh toán. Tuy nhiên, không thể đánh giá chỉ dựa trên tên test; cần xem chức năng được bao phủ, mức độ ảnh hưởng và các kiểm tra thay thế.

Nếu ngoại lệ làm giảm kiểm tra bảo mật hoặc kiểm soát bắt buộc, cần đánh giá rủi ro và phê duyệt theo chính sách chuyên biệt. Người yêu cầu ngoại lệ không nên tự là người duyệt duy nhất khi rủi ro vượt quá phạm vi trách nhiệm của họ.

## 5. Hồ sơ ngoại lệ tối thiểu

Mỗi ngoại lệ cần có hồ sơ dễ tìm kiếm, liên kết được với CI run, defect và thay đổi mã. Các trường khuyến nghị:

| Trường | Nội dung |
|---|---|
| Exception ID | Mã định danh duy nhất |
| Check/rule/test | Tên kiểm tra, rule ID hoặc test ID bị ảnh hưởng |
| Scope | Repository, module, nhánh, môi trường, pull request hoặc phiên bản áp dụng |
| Reason | Lý do cụ thể và bằng chứng hiện có |
| Risk | Rủi ro phát sinh do kiểm tra không chặn hoặc không chạy |
| Compensating control | Kiểm tra thay thế hoặc biện pháp giảm thiểu |
| Linked issue | Defect, flaky-test issue, incident hoặc task xử lý |
| Requested by | Người yêu cầu và thời điểm |
| Approved by | Người duyệt và căn cứ thẩm quyền |
| Owner | Người chịu trách nhiệm xử lý nguyên nhân và cập nhật hồ sơ |
| Created/expiry date | Ngày bắt đầu và ngày hết hiệu lực |
| Review date | Ngày rà soát tiếp theo |
| Restoration criteria | Điều kiện để khôi phục kiểm tra |
| Status | Requested, Approved, Active, Expired, Revoked hoặc Restored |

Không chấp nhận mô tả lý do chung chung như “để CI xanh”, “test hay fail” hoặc “tạm thời bỏ qua”. Lý do phải nói rõ điều gì đang xảy ra, bằng chứng nào xác nhận và tại sao ngoại lệ là lựa chọn có thể chấp nhận trong phạm vi giới hạn.

## 6. Phạm vi và thời hạn phải cụ thể

Ngoại lệ càng rộng và càng dài thì rủi ro tích lũy càng lớn. Ưu tiên giới hạn theo thứ tự:

- Một finding hoặc test ID cụ thể thay vì tắt toàn bộ rule hoặc suite.
- Một pull request hoặc một nhánh bảo trì thay vì toàn repository.
- Một lần chạy hoặc một release cụ thể thay vì áp dụng vô thời hạn.
- Một môi trường được xác định thay vì mọi môi trường.
- Một khoảng thời gian ngắn có ngày hết hạn thay vì “cho đến khi có thông báo mới”.

Ví dụ, suppression cho một finding static analysis nên gắn với finding ID hoặc đường dẫn/dòng mã cụ thể, không tắt toàn bộ quy tắc nếu chỉ một kết quả là false positive. Nếu công cụ hỗ trợ suppression có expiration, hãy sử dụng và xác minh hành vi khi hết hạn.

Đối với quarantine test, ghi rõ test ID và gate bị ảnh hưởng. Test có thể vẫn chạy trong job không chặn để tiếp tục thu thập bằng chứng. Nếu phải bỏ chạy hoàn toàn do tài nguyên, ghi rõ phạm vi test không được thực thi và thời gian dự kiến khôi phục.

Ngày hết hạn là một điều kiện kiểm soát, không chỉ là trường mô tả. Khi đến hạn, hệ thống nên cảnh báo owner và người duyệt; nếu ngoại lệ không được gia hạn đúng quy trình, gate phải xử lý theo chính sách đã công bố, ví dụ từ chối ngoại lệ đã hết hạn hoặc chuyển trạng thái để review thủ công. Không để ngoại lệ tự kéo dài chỉ vì không ai cập nhật.

## 7. Quy trình yêu cầu, duyệt và kích hoạt ngoại lệ

Một quy trình tham khảo:

```text
Detected need
    -> Request submitted
    -> Risk and scope reviewed
    -> Approved / Rejected / Need information
    -> Exception activated
    -> Periodic review
       -> Renewed (with new approval)
       -> Revoked
       -> Expired
       -> Restored
```

Các bước cần thực hiện:

1. **Yêu cầu:** người yêu cầu nêu kiểm tra, phạm vi, lý do, rủi ro, biện pháp thay thế, owner và thời hạn.
2. **Xác minh:** test/quality owner kiểm tra bằng chứng và xác nhận ngoại lệ thực sự cần thiết.
3. **Đánh giá rủi ro:** component owner, QA, security hoặc release owner tham gia theo mức ảnh hưởng.
4. **Phê duyệt:** người có thẩm quyền ghi quyết định, thời hạn và điều kiện.
5. **Kích hoạt:** cấu hình pipeline hoặc suppression theo phạm vi đã duyệt; lưu liên kết tới Exception ID.
6. **Theo dõi:** tiếp tục thu thập kết quả nếu có thể, cảnh báo khi gần hết hạn và cập nhật tiến độ xử lý.
7. **Rà soát/thu hồi:** gia hạn có lý do mới, thu hồi khi không còn cần hoặc khôi phục kiểm tra khi đạt tiêu chí.

Không nên chỉnh trực tiếp pipeline bằng một thay đổi không có hồ sơ. Nếu cần sửa cấu hình để kích hoạt ngoại lệ, commit đó cần tham chiếu Exception ID để reviewer và người vận hành biết vì sao gate thay đổi.

## 8. Rà soát định kỳ ngoại lệ đang hoạt động

Rà soát định kỳ giúp phát hiện ngoại lệ đã hết lý do, quá hạn hoặc không còn owner. Tần suất phụ thuộc mức rủi ro. Có thể rà soát hàng tuần với ngoại lệ ảnh hưởng gate phát hành và hàng tháng với ngoại lệ rủi ro thấp; đây là ví dụ, tổ chức cần xác định lịch phù hợp.

Trong mỗi lần rà soát, kiểm tra:

- Ngoại lệ còn hoạt động và có đúng phạm vi được duyệt không?
- Lý do ban đầu còn đúng hay đã được giải quyết?
- Owner hiện tại còn chịu trách nhiệm không?
- Defect/PR/task liên quan có tiến triển không?
- Có bằng chứng mới cho thấy rủi ro cao hơn hoặc thấp hơn không?
- Biện pháp thay thế có còn chạy và có kết quả không?
- Ngoại lệ còn trong thời hạn không? Review date có bị bỏ lỡ không?
- Có thể thu hẹp phạm vi, rút ngắn thời hạn hoặc khôi phục một phần kiểm tra không?
- Điều kiện khôi phục đã đạt chưa?

Kết quả rà soát phải là một quyết định: giữ đến ngày đã duyệt, gia hạn theo phê duyệt mới, thu hẹp, thu hồi, hết hạn hoặc khôi phục. Tránh ghi “đã review” mà không nêu quyết định và người chịu trách nhiệm.

## 9. Phát hiện ngoại lệ bị bỏ quên hoặc tích lũy

Một ngoại lệ có thể bị quên khi người tạo rời nhóm, issue liên quan đã đóng, nhánh cũ tiếp tục tồn tại hoặc pipeline được sao chép sang repository khác. Dashboard và cảnh báo nên làm lộ các trường hợp này.

Các dấu hiệu cần theo dõi:

| Dấu hiệu | Rủi ro | Hành động rà soát |
|---|---|---|
| Đã quá expiry date | Gate đang áp dụng quyền miễn trừ không còn hiệu lực | Thu hồi hoặc yêu cầu duyệt lại trước khi tiếp tục |
| Không có owner | Không ai chịu trách nhiệm khôi phục | Chỉ định owner hoặc thu hồi ngoại lệ |
| Issue liên quan đã đóng nhưng exception vẫn active | Lý do ngoại lệ có thể không còn | Kiểm tra kết quả sửa và khôi phục gate |
| Ngoại lệ không có review date | Không có thời điểm xem xét lại | Yêu cầu bổ sung ngày review hoặc tạm ngừng hiệu lực |
| Một rule bị suppress diện rộng | Có thể che cả finding mới | Thu hẹp suppression theo finding và kiểm tra lịch sử |
| Số lượng exception tăng liên tục | Chất lượng gate hoặc test suite đang suy giảm | Phân tích xu hướng theo component và nguyên nhân |
| Test bị quarantine lâu | Biện pháp tạm thời trở thành trạng thái cố định | Escalate owner, lập kế hoạch sửa và xác minh |
| Ngoại lệ lặp lại qua nhiều release | Root cause chưa được xử lý | Tạo remediation workstream hoặc xem lại thiết kế gate |

Nên có báo cáo danh sách ngoại lệ active, sắp hết hạn, quá hạn, thiếu owner, thiếu review date và không có cập nhật trong một khoảng thời gian. Sắp xếp theo mức rủi ro và tuổi ngoại lệ để ưu tiên rà soát.

## 10. Quản lý gia hạn và thu hồi

Gia hạn không nên là thao tác tự động hoặc mặc định. Người yêu cầu cần cung cấp thông tin mới:

- Vì sao nguyên nhân chưa được xử lý?
- Điều gì đã thay đổi kể từ lần duyệt trước?
- Rủi ro hiện tại có tăng lên không?
- Biện pháp bù trừ còn hiệu lực không?
- Có thể giảm phạm vi hoặc thời gian gia hạn không?
- Kế hoạch và mốc hoàn tất mới là gì?

Người duyệt phải xem lại rủi ro và phê duyệt thời hạn mới. Giữ lịch sử các lần gia hạn để phát hiện ngoại lệ liên tục được kéo dài mà không có tiến triển.

Thu hồi ngoại lệ khi nguyên nhân đã được sửa, finding được xác định là vấn đề thật, phạm vi không còn phù hợp, owner không còn chịu trách nhiệm hoặc rủi ro đã vượt mức chấp nhận. Nếu ngoại lệ bị thu hồi, pipeline cần quay lại hành vi gate thông thường và có một lần chạy xác minh để chứng minh kiểm tra đã hoạt động.

## 11. Khôi phục kiểm tra và xác minh quality gate

Khôi phục không chỉ là xóa một dòng suppression hoặc bỏ nhãn skip. Cần chứng minh kiểm tra đã chạy và gate lại đánh giá kết quả theo đúng chính sách.

Quy trình khôi phục:

1. Xác nhận nguyên nhân tạo ngoại lệ đã được xử lý hoặc không còn áp dụng.
2. Kiểm tra test/rule được bật lại trong cấu hình đúng nhánh và môi trường.
3. Chạy kiểm tra trong pipeline mục tiêu và xác nhận nó thực sự được thực thi.
4. Kiểm tra báo cáo không còn trạng thái skipped, quarantined hoặc suppressed ngoài chủ đích.
5. Xác minh kết quả được tính vào status check/quality gate tổng hợp.
6. Chạy regression liên quan và lưu log, report, run ID cùng commit.
7. Đóng exception record với người xác nhận và bằng chứng khôi phục.

Nếu bật lại kiểm tra làm pipeline thất bại, không tự tạo ngoại lệ mới để che kết quả. Phân tích thất bại, xác định đó là defect thật, test không ổn định hay cấu hình gate sai. Nếu cần ngoại lệ mới, phải có hồ sơ và phê duyệt riêng.

## 12. Ví dụ quản lý quarantine một flaky test

Giả sử test `test_payment_confirmation` thất bại không ổn định trên hai worker và đang chặn merge. Nhóm đã tạo issue `FLK-104`, lưu log và xác định cần điều tra transaction isolation.

Một ngoại lệ có kiểm soát có thể được ghi như sau:

~~~yaml
exception_id: QG-2026-041
check: tests/test_payment.py::test_payment_confirmation
scope:
  repository: checkout-service
  branch: pull-request
  gate: required-regression
reason: "Test flaky khi chạy song song; issue FLK-104 đang được điều tra"
risk: "Luồng xác nhận thanh toán không được gate này kiểm tra ở PR trong thời gian quarantine"
compensating_controls:
  - "Chạy test trong job non-blocking để tiếp tục thu thập failure evidence"
  - "Giữ integration tests thanh toán khác ở trạng thái bắt buộc"
owner: qa-automation-owner
approved_by: quality-gate-owner
created_at: 2026-12-11
expires_at: 2026-12-18
review_at: 2026-12-15
linked_issue: FLK-104
restoration_criteria:
  - "Nguyên nhân transaction isolation được xử lý"
  - "Test đạt cửa sổ xác minh đã thống nhất trên cấu hình CI song song"
status: active
~~~

Đây là ví dụ cấu trúc, không phải cấu hình có thể áp dụng nguyên trạng. Tên repository, owner, ngày và gate phải lấy từ hệ thống thực tế. Nếu nền tảng không hỗ trợ tự hết hạn, cần job hoặc quy trình rà soát có trách nhiệm kiểm tra ngày hết hạn và cảnh báo.

Trong thời gian quarantine, test vẫn chạy ở job không chặn để tạo dữ liệu điều tra. Đến ngày review, owner báo tiến độ FLK-104, kiểm tra failure rate và xác nhận liệu có thể bật lại hay cần xin gia hạn. Khi bản sửa được xác minh, nhóm bỏ quarantine, chạy gate đầy đủ và đóng exception record.

## 13. Tự động hóa kiểm soát ngoại lệ trong CI/CD

Pipeline có thể kiểm tra metadata của ngoại lệ trước khi áp dụng. Một kiểm tra tự động nên xác nhận:

- Exception ID tồn tại và được phê duyệt.
- Check/rule/test ID khớp chính xác với phạm vi được duyệt.
- Branch, environment và loại trigger nằm trong scope.
- Owner, approver, reason, review date và expiry date không bị thiếu.
- Ngoại lệ chưa hết hạn hoặc bị thu hồi.
- Có linked issue và restoration criteria.
- Có giới hạn thời gian và số lần gia hạn theo chính sách.

Khi ngoại lệ hết hạn, pipeline có thể từ chối áp dụng suppression, đánh dấu gate là cần review hoặc yêu cầu phê duyệt lại theo chính sách. Cách xử lý phải được thông báo rõ để tránh việc một ngoại lệ hết hạn âm thầm làm thay đổi trạng thái pipeline.

Không nên cho phép một biến môi trường tùy ý như `SKIP_ALL_TESTS=true` trở thành cơ chế miễn trừ rộng mà không có audit. Nếu cần tham số điều khiển test trong CI, dùng lựa chọn hẹp, có validation và gắn với exception record. Thay đổi workflow để áp dụng ngoại lệ cũng cần được review như thay đổi mã nguồn khác.

## 14. Chỉ số quản lý chất lượng ngoại lệ

Dashboard nên thể hiện cả số lượng và tuổi của ngoại lệ:

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Active exception count | Số ngoại lệ đang có hiệu lực | Theo dõi tổng mức giảm kiểm soát |
| Expired exception count | Số ngoại lệ quá hạn nhưng chưa được xử lý | Phát hiện gate đang dùng waiver cũ |
| Missing owner/review date | Ngoại lệ thiếu trách nhiệm hoặc lịch rà soát | Tìm hồ sơ không thể quản lý |
| Exception age | Thời gian từ ngày tạo đến hiện tại | Ưu tiên rà soát ngoại lệ tồn tại lâu |
| Renewal count | Số lần một ngoại lệ được gia hạn | Phát hiện nguyên nhân chưa được xử lý |
| Quarantine duration | Thời gian test bị tách khỏi gate | Theo dõi test chưa được đưa trở lại |
| Restoration rate | Tỷ lệ ngoại lệ đã được thu hồi/khôi phục | Đánh giá khả năng đóng vòng đời ngoại lệ |
| Gate coverage | Tỷ lệ kiểm tra bắt buộc thực sự được thực thi | Phát hiện gate xanh nhưng thiếu kiểm tra |

Không dùng mục tiêu “giảm số ngoại lệ” một cách đơn lẻ. Một ngoại lệ có thể được tạo đúng lúc để bảo vệ độ tin cậy của pipeline. Cần kết hợp số lượng với thời gian tồn tại, mức rủi ro, lý do, tỷ lệ gia hạn và kết quả khôi phục.

## 15. Checklist rà soát ngoại lệ

- [ ] Mỗi ngoại lệ có ID, check/rule/test cụ thể và scope rõ ràng.
- [ ] Lý do dựa trên bằng chứng và có linked issue hoặc remediation task.
- [ ] Rủi ro cùng biện pháp kiểm soát bù trừ đã được ghi nhận.
- [ ] Có người yêu cầu, người duyệt và accountable owner.
- [ ] Có ngày tạo, ngày review và ngày hết hạn.
- [ ] Phạm vi được giới hạn theo test, finding, nhánh, môi trường hoặc release.
- [ ] Ngoại lệ không vô hiệu hóa rộng hơn điều đã được phê duyệt.
- [ ] Các ngoại lệ sắp hết hạn, quá hạn hoặc thiếu owner được cảnh báo.
- [ ] Gia hạn có bằng chứng mới, lý do và phê duyệt lại.
- [ ] Quarantine vẫn thu thập kết quả và có kế hoạch khôi phục.
- [ ] Kiểm tra được bật lại và xác minh thực sự chạy trong quality gate.
- [ ] Exception record được đóng với bằng chứng và người xác nhận.

## Kết luận

Ngoại lệ quality gate là cơ chế quản lý rủi ro có thời hạn, không phải cách bỏ qua kiểm soát vô điều kiện. Mỗi ngoại lệ cần phạm vi hẹp, lý do có bằng chứng, owner, người duyệt, biện pháp bù trừ, ngày rà soát và tiêu chí khôi phục. Rà soát định kỳ, cảnh báo quá hạn, quản lý gia hạn và xác minh sau khi bật lại giúp ngăn các kiểm tra bị vô hiệu hóa tích lũy qua nhiều lần phát hành. Một quality gate đáng tin cậy phải cho thấy cả kết quả kiểm tra lẫn những ngoại lệ đang làm giảm phạm vi bảo vệ của nó.
