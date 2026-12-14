# Truy vết các yêu cầu chưa có bằng chứng hoặc chưa được thực hiện

Một danh sách test case có thể rất dài nhưng vẫn không cho biết sản phẩm đã được kiểm tra đầy đủ hay chưa. Có test case được viết nhưng chưa chạy; có test đã chạy nhưng không lưu kết quả; có yêu cầu chỉ được liên kết với một test chung chung; có test Pass nhưng không kiểm tra đúng điều khoản; và có yêu cầu đã thay đổi trong khi test liên quan vẫn dựa trên phiên bản cũ. Nếu chỉ nhìn số lượng test hoặc tỷ lệ Pass, nhóm có thể bỏ sót những yêu cầu quan trọng chưa có bằng chứng.

**Truy vết yêu cầu (requirements traceability)** là khả năng liên kết một yêu cầu với các artifact liên quan trong vòng đời phát triển và kiểm thử, chẳng hạn tiêu chí chấp nhận, thiết kế, test case, lần thực thi, defect và bằng chứng. Truy vết hai chiều giúp đi từ yêu cầu tới bằng chứng để biết yêu cầu đã được kiểm tra đến đâu, đồng thời đi ngược từ test hoặc defect về yêu cầu để xác định phạm vi và tác động.

Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử. Người học thực hành thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào cách phát hiện yêu cầu chưa được thiết kế test, chưa được thực thi hoặc chưa có bằng chứng đủ tin cậy để hỗ trợ kết luận chất lượng.

Sau bài học, người học có thể:

- Giải thích mục đích và giá trị của truy vết yêu cầu hai chiều.
- Phân rã yêu cầu thành các điều khoản có thể kiểm chứng.
- Liên kết requirement, acceptance criteria, test case, test run, defect và evidence.
- Phân biệt yêu cầu chưa có test, test chưa chạy, test bị chặn, test không kết luận được và yêu cầu không áp dụng.
- Đánh giá bằng chứng có đúng yêu cầu, đúng phiên bản, đúng môi trường và đủ tin cậy không.
- Tính và diễn giải các chỉ số requirement coverage, execution coverage, evidence coverage và pass coverage.
- Ưu tiên khoảng trống theo rủi ro thay vì chỉ đếm số lượng.
- Đánh giá tác động khi yêu cầu thay đổi và cập nhật liên kết liên quan.
- Lập báo cáo truy vết giúp nhóm biết phần nào đã có bằng chứng và phần nào còn rủi ro.

## 1. Vì sao cần truy vết yêu cầu?

Yêu cầu mô tả điều hệ thống phải làm hoặc giới hạn mà hệ thống phải đáp ứng. Test case mô tả cách kiểm tra một phần yêu cầu trong điều kiện cụ thể. Test run ghi nhận lần thực thi. Evidence lưu kết quả quan sát. Các artifact này chỉ tạo thành bằng chứng chất lượng khi có liên kết rõ ràng.

Nếu thiếu truy vết, nhóm khó trả lời các câu hỏi:

- Yêu cầu nào chưa có test case?
- Test case nào đã thiết kế nhưng chưa thực thi?
- Test nào đã chạy nhưng thiếu log, response hoặc kết quả quan sát?
- Yêu cầu nào chỉ được kiểm tra một phần?
- Có yêu cầu rủi ro cao nào đang bị chặn bởi môi trường?
- Test nào không còn phù hợp sau khi yêu cầu thay đổi?
- Một defect ảnh hưởng đến những yêu cầu và test nào?
- Có test nào không liên kết với yêu cầu hoặc rủi ro đã xác định?

### 1.1. Truy vết hỗ trợ quyết định chất lượng

Truy vết không chỉ phục vụ audit hoặc báo cáo. Nó giúp nhóm đưa ra quyết định cụ thể:

- Bổ sung test cho yêu cầu chưa được bao phủ.
- Chạy lại test khi evidence cũ không còn hợp lệ.
- Ưu tiên điều tra yêu cầu rủi ro cao đang bị blocked.
- Xác định phạm vi regression sau một thay đổi.
- Không tuyên bố hoàn tất khi chỉ có test design mà chưa có execution evidence.
- Chấp nhận một khoảng trống có ghi nhận khi rủi ro được người có thẩm quyền đánh giá.

### 1.2. Test count không phải coverage

Một module có 500 test case không đồng nghĩa mọi yêu cầu quan trọng đã được kiểm tra. Nhiều test có thể tập trung vào một tính năng, trong khi một yêu cầu bảo mật hoặc phục hồi quan trọng chưa có test nào.

Tương tự, tỷ lệ Pass 98% không cho biết 2% còn lại có phải các yêu cầu trọng yếu hay không. Cần xem test Pass thuộc yêu cầu nào, test nào chưa chạy và yêu cầu nào chưa có bằng chứng.

### 1.3. Truy vết là mối liên kết có ý nghĩa

Không nên chỉ gắn mọi test với một requirement ID để làm đẹp ma trận. Liên kết phải giải thích test đang xác minh điều khoản nào, bằng điều kiện nào và evidence nào hỗ trợ kết luận.

Một test có thể liên quan nhiều yêu cầu, nhưng phải chỉ rõ assertion hoặc phần thực thi nào hỗ trợ từng yêu cầu. Một yêu cầu cũng có thể cần nhiều test để bao phủ nhánh thành công, lỗi, biên, quyền và điều kiện vận hành.

## 2. Các thành phần trong chuỗi truy vết

Một chuỗi truy vết thường gồm các loại artifact sau:

| Artifact | Vai trò | Ví dụ |
| --- | --- | --- |
| Requirement (REQ) | Nêu nhu cầu hoặc ràng buộc | REQ-PAY-014: không được thu tiền hai lần cho cùng yêu cầu logic |
| Acceptance criterion (AC) | Diễn đạt điều kiện chấp nhận | AC-PAY-014-1: cùng idempotency key chỉ tạo một giao dịch logic |
| Risk (RISK) | Ghi nhận hậu quả và khả năng xảy ra | RISK-PAY-03: thu tiền trùng gây thiệt hại tài chính |
| Test case (TC) | Mô tả điều kiện, bước và expected result | TC-PAY-022: gửi lại request với cùng key |
| Test run (RUN) | Ghi một lần thực thi cụ thể | RUN-CI-8841 trên build B-208 |
| Evidence (EV) | Artifact hỗ trợ kết luận | Response, transaction record, trace, test report |
| Defect (BUG) | Ghi nhận hành vi sai | BUG-391: retry tạo hai payment record |
| Change (CHG) | Ghi thay đổi yêu cầu hoặc implementation | CHG-118: thay đổi semantics của timeout |

### 2.1. Requirement cần có định danh ổn định

Mỗi yêu cầu nên có ID duy nhất, ví dụ:

- REQ-ORDER-001.
- REQ-SEC-012.
- REQ-PAY-014.

ID không nên phụ thuộc vào số dòng trong tài liệu hoặc vị trí hiển thị vì thứ tự có thể thay đổi. Khi yêu cầu được sửa, cần quản lý version hoặc lịch sử thay đổi để biết test đang xác minh nội dung nào.

### 2.2. Acceptance criteria giúp làm rõ phạm vi

Một yêu cầu lớn có thể chứa nhiều điều khoản. Ví dụ:

> Hệ thống phải cho phép khách thanh toán an toàn.

Câu này quá rộng để truy vết trực tiếp. Có thể phân rã thành:

- AC-PAY-01: tổng tiền được tính theo giá, thuế, phí và giảm giá đã xác nhận.
- AC-PAY-02: request gửi tới provider có amount và currency đúng.
- AC-PAY-03: request lặp với cùng idempotency key không tạo giao dịch trùng.
- AC-PAY-04: webhook phải được xác minh chữ ký trước khi cập nhật trạng thái.
- AC-PAY-05: trạng thái đơn chỉ chuyển sang PAID khi điều kiện xác nhận thanh toán đạt.

Mỗi criterion có thể được liên kết với một hoặc nhiều test case.

### 2.3. Test case và test run là hai thứ khác nhau

Test case là thiết kế phép kiểm thử. Test run là một lần thực thi test case trên một build, môi trường và dữ liệu cụ thể.

Một test case có thể:

- Chưa từng được chạy.
- Đã chạy trên build cũ.
- Chạy trên build mới nhưng bị blocked.
- Được chạy nhiều lần trên các cấu hình khác nhau.

Không được xem trạng thái của test case như trạng thái của mọi lần thực thi. Cần truy vết từng run để biết evidence nào đang hỗ trợ kết luận.

### 2.4. Evidence cần liên kết với run và claim

Evidence nên gắn với:

- Test case ID.
- Test run ID.
- Requirement hoặc acceptance criterion.
- Build và environment.
- Thời điểm.
- Kết quả expected và actual.
- Nguồn quan sát.
- Artifact hoặc đường dẫn lưu bằng chứng.

Một file log không có test run ID hoặc correlation ID có thể khó xác định nó hỗ trợ yêu cầu nào.

## 3. Truy vết hai chiều

Truy vết hai chiều gồm hai hướng bổ sung:

**Forward traceability:** đi từ yêu cầu tới test, run và evidence để xác minh mỗi yêu cầu đã được xử lý đến đâu.

**Backward traceability:** đi từ test, defect hoặc thay đổi ngược về yêu cầu để biết tại sao artifact đó tồn tại và phạm vi nào bị ảnh hưởng.

### 3.1. Hướng từ yêu cầu tới bằng chứng

Với mỗi requirement:

1. Liệt kê acceptance criteria.
2. Liên kết các test case liên quan.
3. Kiểm tra test case đã được review và sẵn sàng chưa.
4. Tìm các test run trên build cần đánh giá.
5. Xác minh kết quả và evidence.
6. Xác định phần chưa chạy, blocked hoặc chưa đủ bằng chứng.

Hướng này trả lời: “Yêu cầu này đã được kiểm tra và có bằng chứng đến mức nào?”

### 3.2. Hướng từ test về yêu cầu

Với mỗi test case:

- Test đang bảo vệ requirement hoặc risk nào?
- Assertion nào tương ứng với điều khoản nào?
- Nếu test bị xóa hoặc thay đổi, yêu cầu nào mất bằng chứng?
- Test có đang kiểm tra hành vi ngoài phạm vi yêu cầu không?

Hướng này giúp phát hiện test không có mục tiêu rõ hoặc test bị bỏ quên sau khi requirement đã thay đổi.

### 3.3. Hướng từ defect về phạm vi

Một defect cần liên kết với:

- Requirement bị vi phạm.
- Acceptance criteria liên quan.
- Test case đã phát hiện hoặc lẽ ra có thể phát hiện.
- Các test regression cần chạy.
- Build, môi trường và dữ liệu bị ảnh hưởng.

Nếu defect không liên kết được với yêu cầu, có thể yêu cầu chưa được ghi nhận, tiêu chí chưa rõ hoặc vấn đề nằm ở chất lượng nội bộ chưa có requirement cụ thể. Cần làm rõ thay vì tạo liên kết tùy tiện.

### 3.4. Sơ đồ chuỗi truy vết

~~~mermaid
flowchart LR
  REQ[Requirement] --> AC[Acceptance Criteria]
  AC --> TC[Test Case]
  TC --> RUN[Test Run]
  RUN --> EV[Evidence]
  RUN --> BUG[Defect]
  BUG --> REQ
  CHG[Change] --> REQ
  CHG --> TC
~~~

Sơ đồ minh họa các liên kết phổ biến. Trong dự án thực tế, một requirement có thể có nhiều criteria, nhiều test case, nhiều run và nhiều evidence.

## 4. Phân rã yêu cầu để tìm khoảng trống

Không thể truy vết tốt một yêu cầu mơ hồ hoặc chứa nhiều hành vi độc lập mà không phân rã.

### 4.1. Tách yêu cầu thành điều khoản kiểm chứng được

Ví dụ:

> Hệ thống quản lý đăng ký khóa học phải chính xác và an toàn.

Có thể phân rã:

- Chỉ học viên có tài khoản hoạt động mới đăng ký.
- Học viên phải đáp ứng điều kiện tiên quyết.
- Tổng đăng ký xác nhận không vượt sức chứa.
- Một học viên không có hai đăng ký hiệu lực cho cùng khóa.
- Người dùng chỉ xem được đăng ký thuộc phạm vi quyền.
- Khi hai request cạnh tranh chỗ cuối, bất biến sức chứa vẫn được giữ.
- Thay đổi trạng thái phải có lịch sử audit theo chính sách.

### 4.2. Dùng câu hỏi kiểm thử để kiểm tra tính đầy đủ

Với mỗi điều khoản, hỏi:

- Ai là tác nhân?
- Điều kiện đầu vào là gì?
- Hành vi thành công là gì?
- Hành vi từ chối hoặc lỗi là gì?
- Ranh giới dữ liệu nào quan trọng?
- Có phụ thuộc trạng thái, quyền hoặc thời gian không?
- Có side effect nào phải xảy ra hoặc bị cấm?
- Có ràng buộc hiệu năng, bảo mật hoặc phục hồi không?
- Bằng chứng nào chứng minh kết quả?

Nếu chưa trả lời được những câu hỏi cần thiết, yêu cầu có thể chưa đủ rõ để thiết kế test.

### 4.3. Tránh requirement quá rộng

Các câu như “hệ thống nhanh”, “dữ liệu chính xác”, “bảo mật tốt” hoặc “thông báo kịp thời” cần được làm rõ bằng ngưỡng, điều kiện và nguồn đo.

Ví dụ, “API phản hồi nhanh” cần chỉ rõ:

- Endpoint hoặc nhóm request.
- Phân vị latency cần đạt.
- Mức tải và kích thước dữ liệu.
- Môi trường đo.
- Điều kiện warm-up và thời gian đo.

Nếu không có tiêu chí, nhóm không thể xác định test Pass hay Fail một cách nhất quán.

### 4.4. Quản lý yêu cầu không kiểm thử trực tiếp

Một số yêu cầu được xác minh bằng review, phân tích, kiểm tra cấu hình, audit hoặc đánh giá chuyên môn thay vì test runtime. Vẫn cần ghi:

- Phương pháp verification.
- Người hoặc vai trò thực hiện.
- Tiêu chí chấp nhận.
- Evidence.
- Ngày và phiên bản được đánh giá.

Không được đánh dấu “không cần test” rồi bỏ khỏi truy vết mà không có lý do.

## 5. Phân biệt các trạng thái của yêu cầu và bằng chứng

Một trạng thái duy nhất như “Done” thường không đủ để mô tả tiến độ. Nên tách trạng thái thiết kế, thực thi và bằng chứng.

### 5.1. Trạng thái thiết kế test

| Trạng thái | Ý nghĩa |
| --- | --- |
| No test designed | Chưa có test case liên kết |
| Draft | Đã phác thảo nhưng chưa review |
| Designed | Test case đã được viết |
| Reviewed | Test case đã được review |
| Ready | Dữ liệu, môi trường và oracle đã sẵn sàng |
| Not applicable | Không áp dụng, có lý do và người xác nhận |

### 5.2. Trạng thái thực thi

| Trạng thái | Ý nghĩa |
| --- | --- |
| Not run | Chưa có lần thực thi phù hợp |
| Passed | Run hoàn tất và assertion đạt |
| Failed | Run hoàn tất và phát hiện sai lệch |
| Blocked | Không thể thực hiện do dependency, môi trường, quyền hoặc điều kiện khác |
| Error | Test harness hoặc môi trường lỗi khiến run không hoàn tất đúng |
| Skipped | Run được bỏ qua theo điều kiện hoặc chính sách |
| Inconclusive | Đã thực hiện nhưng không đủ bằng chứng để kết luận |
| Quarantined | Test tạm thời được cách ly có quản lý |

### 5.3. Trạng thái bằng chứng

Bằng chứng có thể:

- **Available:** đã thu thập và liên kết.
- **Missing:** run có kết quả nhưng không có artifact cần thiết.
- **Invalid:** evidence không thuộc đúng build, requirement hoặc môi trường.
- **Stale:** evidence thuộc phiên bản cũ và không còn đủ sức hỗ trợ kết luận hiện tại.
- **Insufficient:** có artifact nhưng chưa xác minh đủ điều khoản.
- **Verified:** đã review và xác nhận phù hợp với claim.

### 5.4. Không gộp các trạng thái

Ví dụ:

- Test case đã Designed nhưng Not run: có kế hoạch, chưa có bằng chứng thực thi.
- Test run Passed nhưng evidence Missing: có kết quả framework nhưng thiếu artifact cần lưu.
- Test run Passed trên build cũ: evidence có thể Stale đối với build hiện tại.
- Test run Blocked: chưa có kết luận về hành vi sản phẩm.
- Not applicable: chỉ hợp lệ khi có lý do và người có thẩm quyền xác nhận.

Một dashboard tốt cần hiển thị những chiều này riêng biệt.

## 6. Xây dựng ma trận truy vết

Ma trận truy vết yêu cầu (Requirements Traceability Matrix – RTM) là cách tổ chức liên kết giữa requirement và các artifact liên quan.

### 6.1. Cấu trúc tối thiểu

Một RTM có thể chứa:

| Trường | Mục đích |
| --- | --- |
| Requirement ID | Định danh yêu cầu |
| Requirement version | Phiên bản nội dung |
| Acceptance criterion | Điều khoản cần xác minh |
| Risk | Tác động và mức ưu tiên |
| Test case IDs | Các test case liên kết |
| Design status | Trạng thái thiết kế/review |
| Latest run | Lần thực thi phù hợp gần nhất |
| Execution status | Passed/Failed/Blocked/Not run… |
| Evidence reference | Artifact hỗ trợ kết luận |
| Evidence status | Verified/Missing/Stale/Insufficient |
| Defect IDs | Defect liên quan |
| Owner | Người/nhóm theo dõi |
| Notes | Khoảng trống, giả định và bước tiếp theo |

### 6.2. Ví dụ RTM cho thanh toán

Giả sử có các yêu cầu:

- REQ-PAY-01: tổng tiền phải được tính đúng.
- REQ-PAY-02: request thanh toán phải dùng đúng amount và currency.
- REQ-PAY-03: retry cùng idempotency key không tạo giao dịch trùng.
- REQ-PAY-04: webhook phải xác minh chữ ký.

| Requirement | Test case | Thiết kế | Lần chạy | Evidence | Kết luận truy vết |
| --- | --- | --- | --- | --- | --- |
| REQ-PAY-01 | TC-PAY-01, TC-PAY-02 | Reviewed | Passed | EV-101, EV-102 | Có bằng chứng cho các trường hợp đã nêu |
| REQ-PAY-02 | TC-PAY-03 | Ready | Not run | Chưa có | Chưa thực hiện |
| REQ-PAY-03 | TC-PAY-04 | Reviewed | Failed | EV-104, BUG-391 | Có bằng chứng về failure; cần regression sau sửa |
| REQ-PAY-04 | Chưa có | No test designed | Not run | Chưa có | Khoảng trống thiết kế |

Ma trận cho thấy REQ-PAY-04 chưa có test, REQ-PAY-02 có test nhưng chưa chạy, REQ-PAY-03 đã có failure được ghi nhận. Ba trạng thái này cần hành động khác nhau.

### 6.3. Một test case liên kết nhiều requirement

Một test E2E có thể kiểm tra nhiều điều khoản, ví dụ checkout tạo đơn, tính tổng và gửi xác nhận. Tuy nhiên, phải ghi rõ assertion nào hỗ trợ từng requirement.

Nếu test chỉ xác minh trang xác nhận xuất hiện, không thể tự động xem nó đã xác minh:

- Tổng tiền được tính đúng.
- Giao dịch đã được thu.
- Đơn được commit.
- Email đã được gửi.

Một test có thể liên kết nhiều requirement nhưng evidence cần đủ cụ thể cho từng claim.

### 6.4. Một requirement cần nhiều test

REQ-PAY-03 về idempotency có thể cần:

- Gửi lại cùng request tuần tự.
- Gửi hai request đồng thời.
- Timeout sau khi provider đã xử lý.
- Retry với cùng key nhưng payload khác.
- Retry qua nhiều instance.

Một test thành công không bao phủ tất cả các điều kiện này.

## 7. Phát hiện yêu cầu chưa có bằng chứng

Không chỉ kiểm tra xem cột Test Case ID có rỗng hay không. Một yêu cầu có thể có test nhưng vẫn chưa có bằng chứng đủ.

### 7.1. Khoảng trống thiết kế

Dấu hiệu:

- Requirement không có test case liên kết.
- Acceptance criterion chưa được phân rã.
- Test case chỉ kiểm tra happy path.
- Thiếu nhánh lỗi, biên, quyền hoặc side effect.
- Test chưa có oracle hoặc expected result.

Hành động:

- Làm rõ requirement.
- Tạo test case.
- Xác định test level.
- Xác định dữ liệu, môi trường và evidence cần thu.

### 7.2. Khoảng trống thực thi

Dấu hiệu:

- Test case đã Ready nhưng Not run.
- Test chỉ chạy trên build cũ.
- Test bị Skipped hoặc Blocked.
- Test chạy nhưng không qua được bước setup.
- Test suite chưa được kích hoạt trong pipeline phù hợp.

Hành động:

- Lên lịch run trên build cần đánh giá.
- Khôi phục dependency hoặc môi trường.
- Ghi lý do skip/block.
- Đánh giá rủi ro nếu không thể chạy trước release.

### 7.3. Khoảng trống bằng chứng

Dấu hiệu:

- Test report chỉ ghi Pass nhưng không có expected/actual.
- Không có request ID hoặc correlation ID.
- Artifact bị mất hoặc không liên kết với run.
- Evidence không cho biết build hoặc môi trường.
- Chỉ có screenshot trong khi claim yêu cầu persistence.
- Evidence thuộc phiên bản requirement cũ.

Hành động:

- Thu thập lại artifact.
- Chạy lại test nếu cần.
- Đọc đúng nguồn có thẩm quyền.
- Review tính liên quan và độ tin cậy.
- Gắn evidence với requirement và run cụ thể.

### 7.4. Khoảng trống phạm vi

Test đã chạy nhưng chỉ kiểm tra một phần requirement:

- Chỉ kiểm tra người dùng hợp lệ, chưa kiểm tra không đủ quyền.
- Chỉ kiểm tra một loại tiền tệ.
- Chỉ kiểm tra request tuần tự, chưa kiểm tra đồng thời.
- Chỉ kiểm tra response, chưa kiểm tra side effect.
- Chỉ kiểm tra một browser hoặc cấu hình.

Hành động là phân rã criterion và bổ sung test cho phần chưa được xác minh.

## 8. Đánh giá evidence có đủ và còn hiệu lực không

Evidence không tự động hợp lệ chỉ vì file tồn tại hoặc test report có chữ Pass.

### 8.1. Đúng requirement và criterion

Evidence phải chứng minh đúng điều khoản. Ví dụ, screenshot trang “Payment successful” không đủ chứng minh provider đã thu tiền nếu UI chỉ hiển thị trạng thái từ response giả lập.

### 8.2. Đúng build và phiên bản

Ghi:

- Build/commit.
- Requirement version.
- Test case version nếu có.
- Contract/schema version.
- Environment.

Nếu requirement đổi từ “một lần thử” thành “tối đa hai lần retry”, evidence cũ có thể không còn bao phủ nội dung mới.

### 8.3. Đúng môi trường

Evidence từ mock hoặc sandbox không tự chứng minh production. Ghi rõ dependency thật, fake, mock hay sandbox. Mức kết luận phải phù hợp với boundary đã kiểm tra.

### 8.4. Có oracle và assertion rõ

Một test có thể Pass nhưng assertion quá yếu. Khi review evidence, kiểm tra:

- Expected result đến từ đâu?
- Assertion nào đã chạy?
- Observation có đúng nguồn không?
- Có kiểm tra trạng thái hoặc side effect quan trọng không?
- Test có bị skip, retry hoặc quarantine không?

### 8.5. Evidence còn mới không?

Evidence có thể Stale khi:

- Requirement thay đổi.
- Code hoặc cấu hình liên quan thay đổi.
- Schema/API contract đổi.
- Dependency hoặc môi trường thay đổi.
- Test case bị sửa theo cách làm thay đổi phạm vi.
- Một defect mới làm mất hiệu lực giả định cũ.

Không cần chạy lại mọi test sau mọi thay đổi nhỏ. Dùng impact analysis để xác định liên kết bị ảnh hưởng.

### 8.6. Evidence cần truy vết được

Một evidence record tối thiểu nên có:

| Trường | Ví dụ |
| --- | --- |
| Evidence ID | EV-104 |
| Requirement/AC | REQ-PAY-03 / AC-PAY-03-2 |
| Test case/run | TC-PAY-04 / RUN-CI-8841 |
| Build | B-208, commit abc123 |
| Environment | staging, provider sandbox v2 |
| Timestamp | Thời điểm có timezone |
| Expected | Một giao dịch logic cho cùng idempotency key |
| Actual | Hai payment record được tạo |
| Artifact | Trace, response, database query |
| Reviewer/status | Người review, Verified hoặc Insufficient |

Che token, mật khẩu, dữ liệu cá nhân và thông tin thanh toán nhạy cảm trước khi lưu hoặc chia sẻ evidence.

## 9. Đo coverage: không dùng một tỷ lệ cho mọi câu hỏi

Coverage là chỉ số phụ thuộc vào đơn vị đo, phạm vi và quy tắc tính. Trước khi đưa ra phần trăm, phải xác định mẫu số, tử số và trạng thái được tính.

### 9.1. Requirement design coverage

Đo tỷ lệ requirement trong phạm vi đã có ít nhất một test case được thiết kế và liên kết hợp lệ.

\[
Design\ Coverage = \frac{\text{Requirements có test case hợp lệ}}{\text{Tổng requirements trong scope}} \times 100\%
\]

Chỉ số này trả lời: “Bao nhiêu yêu cầu đã có kế hoạch kiểm thử?” Nó không cho biết test đã chạy hay chưa.

### 9.2. Execution coverage

Đo tỷ lệ requirement có ít nhất một test run phù hợp đã được thực thi trong build hoặc chu kỳ đang đánh giá.

\[
Execution\ Coverage = \frac{\text{Requirements có test run phù hợp}}{\text{Tổng requirements trong scope}} \times 100\%
\]

Nếu test bị Blocked trước khi thực hiện assertion, không nên tính là đã thực thi thành công. Quy tắc tính phải được ghi rõ.

### 9.3. Evidence coverage

Đo tỷ lệ requirement có evidence hợp lệ, liên kết đúng phiên bản và đủ hỗ trợ claim.

\[
Evidence\ Coverage = \frac{\text{Requirements có evidence được xác minh}}{\text{Tổng requirements trong scope}} \times 100\%
\]

Đây là chỉ số gần nhất với câu hỏi “bao nhiêu yêu cầu hiện có bằng chứng?”. Tuy nhiên, vẫn cần xem độ sâu và mức rủi ro; một requirement có một evidence không đồng nghĩa mọi criterion đã được bao phủ.

### 9.4. Pass coverage

Đo tỷ lệ requirement có đủ các test bắt buộc liên quan Pass theo tiêu chí đã định.

\[
Pass\ Coverage = \frac{\text{Requirements đạt các test bắt buộc}}{\text{Tổng requirements trong scope}} \times 100\%
\]

Nếu một requirement có test Pass và test khác Fail hoặc Blocked, không nên đánh dấu requirement là Pass hoàn toàn. Cần quy định rõ điều kiện “đạt” theo criterion và rủi ro.

### 9.5. Ví dụ tính các chỉ số

Giả sử release có 20 requirements trong scope:

- 16 requirements có test case được review.
- 12 requirements có run phù hợp trên build hiện tại.
- 10 requirements có evidence đã được xác minh.
- 8 requirements đạt toàn bộ test bắt buộc.

Khi đó:

| Chỉ số | Tính toán | Kết quả |
| --- | --- | ---: |
| Design coverage | 16 / 20 | 80% |
| Execution coverage | 12 / 20 | 60% |
| Evidence coverage | 10 / 20 | 50% |
| Pass coverage | 8 / 20 | 40% |

Không thể kết luận “release đã kiểm thử 80%” chỉ từ design coverage. Chỉ số cho thấy có 80% yêu cầu đã có test được thiết kế, nhưng evidence hiện mới xác minh 50% yêu cầu và 40% đạt toàn bộ test bắt buộc.

### 9.6. Ghi rõ quy tắc tính

Khi báo cáo coverage, luôn nêu:

- Scope và requirement version.
- Thời điểm chụp số liệu.
- Build và environment.
- Định nghĩa tử số/mẫu số.
- Cách xử lý Not applicable.
- Cách xử lý Blocked, Skipped, Error và Inconclusive.
- Có tính requirement cha hay chỉ requirement lá.

Nếu không công bố quy tắc, hai dashboard có thể hiển thị cùng tên “coverage” nhưng đo hai thứ khác nhau.

## 10. Coverage theo rủi ro

Đếm mỗi requirement như nhau có thể che giấu khoảng trống nguy hiểm. Một yêu cầu ít tác động và một yêu cầu liên quan thu tiền có thể cùng trọng số trong phép tính đơn giản.

### 10.1. Gán trọng số rủi ro

Có thể gán trọng số dựa trên impact, likelihood, exposure và recoverability. Ví dụ dùng ba mức:

- Cao: trọng số 5.
- Trung bình: trọng số 3.
- Thấp: trọng số 1.

Quy ước phải được nhóm thống nhất. Trọng số không thay thế đánh giá chuyên môn.

### 10.2. Risk-weighted evidence coverage

\[
Risk\text{-}weighted\ Coverage =
\frac{\sum \text{trọng số của requirements có evidence hợp lệ}}
{\sum \text{trọng số của requirements trong scope}}
\times 100\%
\]

Ví dụ:

| Requirement | Rủi ro | Trọng số | Evidence hợp lệ? |
| --- | --- | ---: | --- |
| REQ-PAY-01: tính tổng | Cao | 5 | Có |
| REQ-PAY-02: currency | Cao | 5 | Không |
| REQ-UI-01: nhãn nút | Thấp | 1 | Có |
| REQ-REPORT-01: xuất báo cáo | Trung bình | 3 | Có |

Tổng trọng số là 14; trọng số có evidence là 9. Risk-weighted evidence coverage bằng 9/14, khoảng 64,3%.

Chỉ số này cho biết phần trọng số đã có evidence, nhưng không cho phép bỏ qua requirement rủi ro cao còn thiếu. Một yêu cầu có trọng số 5 chưa có bằng chứng vẫn cần được nêu riêng.

### 10.3. Không để tỷ lệ tổng che lấp critical gap

Báo cáo nên hiển thị đồng thời:

- Coverage tổng.
- Coverage theo mức rủi ro.
- Danh sách requirement Critical/High chưa có evidence.
- Danh sách blocked hoặc inconclusive.
- Các giả định và rủi ro tồn dư.

Nếu một yêu cầu pháp lý hoặc an toàn chưa được xác minh, tỷ lệ tổng cao không tự động làm khoảng trống đó chấp nhận được.

## 11. Xác định phạm vi mẫu số và xử lý Not applicable

Coverage chỉ có ý nghĩa khi mẫu số đúng. Không được loại một requirement khỏi scope chỉ vì chưa có test hoặc test khó chạy.

### 11.1. Xác định scope

Scope có thể là:

- Một release.
- Một epic hoặc feature.
- Một test level.
- Một nền tảng hoặc browser.
- Một nhóm requirement.
- Một môi trường.
- Một chu kỳ regression.

Ghi rõ scope trước khi tính coverage.

### 11.2. Requirement cha và requirement con

Nếu một requirement cha được phân rã thành nhiều criterion, tránh đếm cả cha lẫn con như các đơn vị độc lập nếu điều đó làm tăng mẫu số sai. Có thể:

- Báo coverage ở cấp requirement lá.
- Báo riêng trạng thái requirement cha dựa trên các criterion con.
- Ghi quy tắc tổng hợp.

### 11.3. Not applicable

Một requirement chỉ được đánh dấu Not applicable khi:

- Có lý do cụ thể.
- Có người hoặc vai trò có thẩm quyền xác nhận.
- Lý do được lưu trong trace.
- Phạm vi không áp dụng được xác định rõ.

Ví dụ, một tính năng chỉ hỗ trợ web desktop có thể không áp dụng cho ứng dụng mobile nếu product scope đã xác nhận. Không được đánh dấu Not applicable chỉ vì chưa có thiết bị hoặc môi trường để test.

### 11.4. Blocked không phải Not applicable

Nếu test không chạy được do sandbox hỏng, thiếu quyền hoặc môi trường chưa sẵn sàng, requirement vẫn thuộc scope. Trạng thái đúng có thể là Blocked hoặc Inconclusive, không phải Not applicable.

## 12. Truy vết thay đổi yêu cầu và đánh giá evidence cũ

Yêu cầu thay đổi là điều bình thường. Vấn đề là liên kết và evidence có được cập nhật theo hay không.

### 12.1. Quản lý phiên bản requirement

Mỗi thay đổi nên ghi:

- Requirement ID.
- Version hoặc revision.
- Nội dung trước và sau.
- Lý do thay đổi.
- Người phê duyệt.
- Ngày hiệu lực.
- Acceptance criteria bị ảnh hưởng.

ID có thể giữ nguyên nếu đó là cùng một requirement được sửa, nhưng cần lưu lịch sử. Nếu semantics thay đổi lớn, có thể cần requirement mới và liên kết thay thế.

### 12.2. Impact analysis

Khi một requirement thay đổi:

1. Tìm acceptance criteria liên quan.
2. Tìm test case liên kết.
3. Xác định assertion và test data bị ảnh hưởng.
4. Tìm test run và evidence cũ.
5. Đánh giá evidence nào còn hợp lệ.
6. Lập regression scope.
7. Cập nhật trace và owner.

### 12.3. Evidence stale

Ví dụ, yêu cầu ban đầu cho phép retry tối đa một lần. Sau thay đổi, chính sách cho phép hai lần với exponential backoff. Test cũ chỉ kiểm tra một retry không đủ để chứng minh yêu cầu mới.

Không nhất thiết xóa evidence cũ. Giữ lịch sử, đánh dấu stale đối với revision hiện tại và liên kết với requirement version mà nó đã xác minh.

### 12.4. Defect và test regression

Khi defect được sửa:

- Liên kết defect với requirement.
- Xác định test phát hiện.
- Tạo hoặc cập nhật regression test.
- Chạy trên build sửa lỗi.
- Lưu evidence mới.
- Giữ evidence failure cũ trong lịch sử.

Một ticket defect đóng không tự động có nghĩa requirement đã được xác minh lại.

## 13. Phát hiện test mồ côi và yêu cầu mồ côi

Truy vết hai chiều giúp phát hiện hai dạng thiếu liên kết.

### 13.1. Requirement mồ côi (orphan requirement)

Requirement không có test, verification activity hoặc evidence liên quan.

Nguyên nhân có thể:

- Yêu cầu mới chưa được phân tích.
- Requirement bị bỏ quên.
- Yêu cầu mơ hồ.
- Phương pháp verification chưa được xác định.
- Liên kết bị mất sau khi đổi ID hoặc công cụ.

Hành động:

- Xác minh requirement còn trong scope không.
- Phân rã thành criterion.
- Xác định risk và phương pháp verification.
- Tạo test hoặc review activity.

### 13.2. Test mồ côi (orphan test)

Test không liên kết với requirement, risk, defect hoặc mục tiêu kiểm thử đã xác định.

Không phải mọi test mồ côi đều vô ích. Một số test kiểm tra thuộc tính chất lượng nội bộ hoặc exploratory finding chưa được chuyển thành requirement. Tuy nhiên, cần ghi mục tiêu và lý do tồn tại.

Hành động:

- Tìm yêu cầu hoặc rủi ro mà test bảo vệ.
- Nếu có, bổ sung liên kết.
- Nếu không, xem xét chuyển thành technical quality check có owner.
- Loại bỏ test lỗi thời nếu không còn giá trị.

### 13.3. Evidence mồ côi

Artifact không liên kết được với test run hoặc requirement. Nó có thể là log, screenshot hoặc report còn sót trong thư mục.

Không nên dùng evidence mồ côi để nâng coverage cho tới khi xác định được nguồn gốc, build và claim.

## 14. Báo cáo khoảng trống truy vết

Một báo cáo gap cần giúp người đọc biết phải làm gì tiếp theo, không chỉ hiển thị phần trăm.

### 14.1. Các nhóm gap

| Nhóm gap | Dấu hiệu | Hành động thường gặp |
| --- | --- | --- |
| Design gap | Requirement không có test hoặc criterion | Làm rõ yêu cầu và thiết kế test |
| Execution gap | Test Ready nhưng chưa chạy | Lập lịch run trên build phù hợp |
| Environment gap | Test Blocked do dependency/môi trường | Khôi phục môi trường hoặc đánh giá workaround |
| Evidence gap | Run có nhưng thiếu artifact hoặc assertion không đủ | Thu thập lại hoặc thiết kế observation tốt hơn |
| Scope gap | Chỉ kiểm tra một phần điều kiện | Bổ sung test cho nhánh còn thiếu |
| Staleness gap | Evidence thuộc requirement/build cũ | Impact analysis và chạy lại |
| Trace gap | Thiếu liên kết giữa artifact | Khôi phục ID, owner và relationship |

### 14.2. Mẫu báo cáo

Một báo cáo có thể gồm:

- Release/build và thời điểm chụp.
- Scope và phiên bản requirement.
- Tổng requirement theo mức rủi ro.
- Design, execution, evidence và pass coverage.
- Danh sách requirement chưa có test.
- Danh sách test chưa chạy, blocked hoặc inconclusive.
- Danh sách evidence missing, invalid hoặc stale.
- Defect mở và regression chưa xác minh.
- Rủi ro tồn dư, owner và deadline.

### 14.3. Ví dụ báo cáo ngắn

> Trong 20 requirement thuộc release R-12, có 16 requirement đã có test được review (design coverage 80%). Có 12 requirement có run phù hợp trên build B-208 (execution coverage 60%). Có 10 requirement có evidence được xác minh (evidence coverage 50%); 8 requirement đạt toàn bộ test bắt buộc (pass coverage 40%). Hai requirement rủi ro cao chưa có evidence: REQ-PAY-02 đang Not run và REQ-SEC-07 đang Blocked do sandbox xác thực không sẵn sàng. REQ-PAY-03 có failure liên quan BUG-391 và cần regression sau sửa. Không đề xuất xem các requirement Blocked hoặc Not run là đã xác minh.

### 14.4. Báo cáo phải gắn owner

Mỗi gap quan trọng cần có:

- Người hoặc nhóm chịu trách nhiệm.
- Hành động tiếp theo.
- Thời hạn.
- Điều kiện để đóng gap.
- Người chấp nhận rủi ro nếu không thể đóng trước release.

Không nên để một dashboard chỉ hiển thị màu đỏ mà không chỉ ra ai xử lý và cần bằng chứng gì.

## 15. Ví dụ thực hành: truy vết luồng đặt phòng

Giả sử hệ thống đặt phòng có các yêu cầu:

- REQ-BKG-01: ngày trả phòng phải sau ngày nhận phòng.
- REQ-BKG-02: số khách không vượt sức chứa.
- REQ-BKG-03: không xác nhận hai booking trùng cùng phòng và khoảng ngày.
- REQ-BKG-04: chỉ người sở hữu booking hoặc nhân viên có quyền mới xem được chi tiết.
- REQ-BKG-05: booking được xác nhận phải có mã xác nhận.

### 15.1. Lập liên kết

| Requirement | Test case dự kiến | Evidence cần có |
| --- | --- | --- |
| REQ-BKG-01 | TC-BKG-01: ngày hợp lệ, bằng nhau, đảo thứ tự | API response và trạng thái không lưu khi bị từ chối |
| REQ-BKG-02 | TC-BKG-02: số khách tại sức chứa và vượt sức chứa | Response, booking record, số chỗ |
| REQ-BKG-03 | TC-BKG-03: hai request cạnh tranh cùng phòng | Hai response, trạng thái booking cuối, transaction evidence |
| REQ-BKG-04 | TC-BKG-04: owner, staff, user khác | Response theo role và bằng chứng không lộ dữ liệu |
| REQ-BKG-05 | TC-BKG-05: xác nhận thành công và thiếu mã | Booking record và response |

### 15.2. Trạng thái sau một lần review

Giả sử:

- TC-BKG-01 đã chạy Pass trên build hiện tại.
- TC-BKG-02 đã thiết kế nhưng chưa chạy.
- TC-BKG-03 bị Blocked do database test không hỗ trợ concurrency setup.
- TC-BKG-04 chạy Pass nhưng chỉ kiểm tra response status, chưa kiểm tra dữ liệu nhạy cảm trong body.
- TC-BKG-05 chưa có test.

Không thể kết luận toàn bộ năm requirement đã được xác minh. Cần:

- REQ-BKG-01: evidence có thể đủ nếu response và trạng thái lưu đã được kiểm tra.
- REQ-BKG-02: execution gap.
- REQ-BKG-03: blocked gap rủi ro cao; cần môi trường phù hợp.
- REQ-BKG-04: evidence insufficient vì chưa xác minh nội dung response.
- REQ-BKG-05: design gap.

### 15.3. Ưu tiên xử lý

Nếu REQ-BKG-03 và REQ-BKG-04 có rủi ro bảo mật/tài nguyên cao, ưu tiên đóng các gap này trước khi release. REQ-BKG-05 cũng cần test vì mã xác nhận là điều kiện của booking đã xác nhận. Thứ tự cuối cùng dựa trên impact và chính sách release của nhóm.

## 16. Bài tập áp dụng

Một release có các yêu cầu sau:

| ID | Yêu cầu | Rủi ro |
| --- | --- | --- |
| REQ-01 | Tổng tiền đơn hàng phải đúng theo giá, thuế và giảm giá | Cao |
| REQ-02 | Cùng idempotency key không tạo giao dịch thanh toán trùng | Rất cao |
| REQ-03 | Người dùng chỉ xem được đơn thuộc quyền của mình | Rất cao |
| REQ-04 | Email xác nhận có nội dung và liên kết đúng | Trung bình |
| REQ-05 | Trang lịch sử hiển thị nhãn trạng thái dễ hiểu | Thấp |

Tình trạng hiện tại:

- REQ-01 có hai test case đã review; một run Pass trên build hiện tại, evidence có response và bản ghi đơn.
- REQ-02 có test case nhưng chưa chạy vì payment sandbox bị Blocked.
- REQ-03 có unit test dùng fake authorization; chưa có API integration test.
- REQ-04 có test template Pass; chưa kiểm tra provider sandbox delivery.
- REQ-05 đã được kiểm tra thủ công trong phiên review, có screenshot và người review nhưng chưa liên kết vào RTM.

### 16.1. Yêu cầu thực hiện

1. Phân loại trạng thái thiết kế, thực thi và evidence cho từng requirement.
2. Chỉ ra requirement nào đã có evidence đủ, evidence một phần hoặc chưa có.
3. Xác định test bổ sung cần thiết.
4. Sắp xếp khoảng trống theo rủi ro.
5. Đề xuất các trường cần ghi vào RTM.
6. Viết một đoạn báo cáo release không phóng đại coverage.

### 16.2. Gợi ý lời giải

| Requirement | Trạng thái hiện tại | Gap | Hành động |
| --- | --- | --- | --- |
| REQ-01 | Designed, run Pass, evidence có | Review evidence có đúng build và đủ assertion cho thuế/giảm giá không | Xác nhận artifact; nếu đủ thì Verified |
| REQ-02 | Designed, Blocked/Not run | Chưa có bằng chứng thực thi idempotency | Khôi phục sandbox; kiểm tra retry tuần tự và đồng thời |
| REQ-03 | Unit test Pass với fake | Chưa xác minh auth, token và query filter qua API thật | API security integration test |
| REQ-04 | Template test Pass | Chưa có evidence delivery từ provider | Sandbox delivery test; ghi rõ giới hạn email thực |
| REQ-05 | Manual review hoàn tất | Evidence chưa được liên kết vào RTM | Gắn screenshot, phiên bản, người review và tiêu chí |

### 16.3. Ví dụ báo cáo

> REQ-01 có evidence từ run trên build hiện tại nhưng cần xác nhận assertion bao phủ đủ các thành phần giá, thuế và giảm giá. REQ-02 là khoảng trống thực thi rủi ro rất cao do payment sandbox đang Blocked; chưa có bằng chứng về idempotency. REQ-03 mới có unit evidence với fake authorization, chưa xác minh đường API và truy vấn dữ liệu thật. REQ-04 có evidence về render template nhưng chưa có evidence delivery qua provider. REQ-05 đã được review thủ công nhưng cần liên kết artifact vào RTM. Không nên công bố toàn bộ các yêu cầu đã được xác minh cho tới khi các gap này được xử lý hoặc được chấp nhận rủi ro có thẩm quyền.

## 17. Những sai lầm thường gặp

- **Đếm test case thay cho requirement coverage:** số lượng test không cho biết yêu cầu nào được bảo vệ.
- **Gộp design và execution:** test đã viết không có nghĩa test đã chạy.
- **Gộp Pass với evidence verified:** report xanh có thể thiếu artifact hoặc assertion yếu.
- **Xem Blocked như Not applicable:** làm giảm mẫu số và che khoảng trống.
- **Liên kết test chung chung:** không chỉ rõ criterion hoặc assertion hỗ trợ.
- **Không quản lý version:** evidence cũ được dùng cho yêu cầu mới.
- **Chỉ truy vết một chiều:** không phát hiện test mồ côi hoặc impact khi requirement đổi.
- **Bỏ qua yêu cầu phi chức năng:** hiệu năng, bảo mật và phục hồi không được đưa vào RTM.
- **Tính phần trăm không có scope:** các nhóm báo cáo coverage không thể so sánh.
- **Để tỷ lệ tổng che critical gap:** coverage cao nhưng yêu cầu rủi ro cao vẫn chưa có evidence.
- **Dùng Not applicable để né test:** không có người xác nhận và lý do.
- **Không gắn owner:** gap được phát hiện nhưng không có người xử lý.
- **Xóa evidence cũ khi requirement đổi:** mất lịch sử và khả năng audit.
- **Dùng một E2E test để tuyên bố bao phủ mọi criterion:** assertion không hỗ trợ tất cả claim.

## 18. Checklist truy vết yêu cầu và bằng chứng

### Requirement và phạm vi

- [ ] Mỗi requirement trong scope có ID ổn định và version.
- [ ] Requirement đủ rõ hoặc đã được phân rã thành acceptance criteria.
- [ ] Scope, mẫu số và quy tắc Not applicable được thống nhất.
- [ ] Yêu cầu chức năng và phi chức năng đều được xem xét.

### Liên kết hai chiều

- [ ] Mỗi criterion có test hoặc phương pháp verification phù hợp.
- [ ] Mỗi test có requirement, risk hoặc mục tiêu rõ.
- [ ] Test case liên kết với test run cụ thể.
- [ ] Test run liên kết với evidence và defect liên quan.
- [ ] Có thể truy ngược từ defect/change tới requirement và regression test.
- [ ] Orphan requirement, test và evidence được review.

### Trạng thái và evidence

- [ ] Design status tách khỏi execution status.
- [ ] Not run, Blocked, Skipped, Error và Inconclusive được phân biệt.
- [ ] Evidence có build, environment, timestamp và nguồn.
- [ ] Evidence hỗ trợ đúng criterion và có assertion đủ mạnh.
- [ ] Evidence stale hoặc invalid được đánh dấu.
- [ ] Evidence nhạy cảm được bảo vệ.

### Coverage và quyết định

- [ ] Design, execution, evidence và pass coverage được định nghĩa riêng.
- [ ] Tử số, mẫu số và thời điểm chụp được công bố.
- [ ] Coverage theo rủi ro được xem cùng danh sách critical gap.
- [ ] Gap có owner, hành động và deadline.
- [ ] Quyết định chấp nhận rủi ro được ghi nhận đúng thẩm quyền.

## Kết luận

Truy vết yêu cầu giúp nối điều sản phẩm phải làm với test case, lần thực thi và bằng chứng cụ thể. Muốn biết một yêu cầu đã được xác minh hay chưa, cần tách trạng thái thiết kế, thực thi và chất lượng evidence; một test được viết, một run Pass hoặc một artifact tồn tại riêng lẻ đều chưa đủ để khẳng định toàn bộ yêu cầu đã có bằng chứng. Truy vết hai chiều giúp phát hiện requirement chưa có test, test chưa chạy, evidence thiếu hoặc lỗi thời, test mồ côi và tác động của thay đổi. Các chỉ số design, execution, evidence và pass coverage phải có scope, tử số, mẫu số và quy tắc rõ ràng; coverage tổng cần đi kèm phân tích rủi ro và danh sách khoảng trống quan trọng. Khi mỗi gap có owner, hành động và điều kiện đóng cụ thể, ma trận truy vết trở thành công cụ điều hành chất lượng và hỗ trợ quyết định release dựa trên bằng chứng.
