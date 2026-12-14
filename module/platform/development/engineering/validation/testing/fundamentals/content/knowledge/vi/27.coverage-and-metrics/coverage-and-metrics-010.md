# Báo cáo điều đã kiểm chứng cùng điều còn chưa biết

> **Độ bao phủ và số liệu** — Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Một báo cáo kiểm thử hữu ích phải trả lời được hai câu hỏi song song: nhóm đã thu được bằng chứng gì về chất lượng sản phẩm, và những phần nào vẫn chưa được kiểm tra hoặc chưa đủ cơ sở kết luận? Báo cáo tốt phân biệt dữ kiện quan sát được với diễn giải, thể hiện phạm vi và độ bao phủ bằng mẫu số rõ ràng, nêu giới hạn của bằng chứng, đồng thời liên kết rủi ro còn lại với quyết định tiếp theo. Mục tiêu không phải tạo một bảng số liệu đẹp, mà giúp người đọc hiểu chính xác điều đã biết, điều chưa biết và mức độ tin cậy của từng kết luận.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích mục đích của báo cáo kiểm thử dựa trên bằng chứng và nhu cầu khác nhau của từng nhóm người đọc.
2. Phân biệt dữ kiện đã quan sát, kết luận được hỗ trợ, giả định, suy luận và điều chưa biết.
3. Xác định phạm vi báo cáo theo build, môi trường, cấu hình, dữ liệu, phiên bản và khoảng thời gian.
4. Liên kết requirement, rủi ro, test condition, test case, execution, evidence và defect.
5. Phân biệt execution coverage, requirement coverage, risk coverage, code coverage và các chiều bao phủ khác.
6. Tính pass rate, completion rate và coverage với tử số, mẫu số và quy tắc loại trừ rõ ràng.
7. Trình bày test chưa chạy, bị chặn, bị bỏ qua hoặc chưa đủ bằng chứng mà không làm sai lệch kết luận.
8. Đánh giá chất lượng bằng chứng theo tính liên quan, đầy đủ, nguồn gốc, tính toàn vẹn, tính mới và khả năng tái lập.
9. Viết báo cáo tóm tắt cho người ra quyết định và báo cáo chi tiết cho người xử lý kỹ thuật.
10. Mô tả giới hạn, rủi ro còn lại, giả định và điều kiện cần kiểm chứng tiếp.
11. Tránh diễn giải một chỉ số đơn lẻ thành tuyên bố tổng quát về chất lượng.
12. Đưa ra khuyến nghị có điều kiện dựa trên bằng chứng và mức rủi ro đã xác định.

## 1. Tình huống mở đầu: 96% Pass có đủ để kết luận sẵn sàng phát hành?

Một nhóm kiểm thử báo cáo phiên bản mới có 96% test Pass. Người quản lý hỏi liệu tính năng thanh toán đã sẵn sàng phát hành chưa.

Khi xem kỹ báo cáo, nhóm phát hiện:
- Các test Pass chủ yếu kiểm tra luồng thanh toán thành công với một loại thẻ sandbox.
- Kịch bản từ chối thanh toán chưa chạy vì sandbox không cấp được dữ liệu phù hợp.
- Kiểm thử retry sau timeout chỉ chạy một phần.
- Chưa kiểm tra quyền truy cập giữa hai tenant.
- Một test hiệu năng vượt ngưỡng độ trễ ở tải cao.
- Một lỗi mức nghiêm trọng cao đã được tái hiện nhưng chưa sửa.

Con số 96% là phép tính có thể đúng theo tập test đã có verdict, nhưng nó không cho biết phần nào quan trọng chưa được xác minh. Nếu chỉ trình bày tỷ lệ Pass, người đọc có thể hiểu nhầm rằng mọi rủi ro chính đã được kiểm tra.

Một báo cáo có trách nhiệm cần cho thấy:

- **Đã kiểm chứng:** luồng thành công của loại thẻ sandbox cụ thể hoạt động trong build và môi trường đã ghi nhận.
- **Chưa kiểm chứng:** luồng từ chối, một số trường hợp retry và phân quyền tenant.
- **Đã phát hiện:** độ trễ vượt ngưỡng ở điều kiện tải cụ thể và một defect nghiêm trọng.
- **Chưa biết:** hệ thống có xử lý an toàn khi gateway đã thu tiền nhưng response bị mất hay không, vì phép thử đối soát chưa hoàn tất.
- **Giới hạn:** kết quả sandbox không chứng minh toàn bộ hành vi của nhà cung cấp production.
- **Quyết định cần cân nhắc:** không thể dựa riêng vào 96% Pass để kết luận sẵn sàng phát hành.

Báo cáo kiểm thử tốt không che giấu điều chưa biết. Nó làm rõ điều chưa biết đến từ đâu, ảnh hưởng thế nào và cần bằng chứng gì để giảm bất định.

## 2. Mục đích và người đọc của báo cáo kiểm thử

### 2.1. Báo cáo để hỗ trợ quyết định

Báo cáo kiểm thử ghi nhận phạm vi đã kiểm tra, cách kiểm tra, kết quả quan sát, bằng chứng và những giới hạn còn lại. Nó giúp nhóm:

- Đánh giá mức độ đáp ứng yêu cầu.
- Hiểu rủi ro đã được kiểm tra và rủi ro chưa được kiểm tra.
- Quyết định ưu tiên sửa lỗi hoặc chạy thêm test.
- Theo dõi xu hướng chất lượng giữa các build.
- Truy vết từ defect về test, dữ liệu và requirement.
- Giải thích vì sao một kết luận được đưa ra.
- Tránh đưa ra tuyên bố vượt quá bằng chứng.

Báo cáo không phải danh sách log thô. Nó là cách tổ chức bằng chứng thành thông tin có thể hiểu và sử dụng.

### 2.2. Người đọc cần mức chi tiết khác nhau

| Người đọc | Câu hỏi chính | Thông tin cần ưu tiên |
| --- | --- | --- |
| Product owner | Yêu cầu quan trọng đã được xác minh chưa? | Requirement coverage, hành vi chưa kiểm tra, tác động người dùng |
| Release manager | Có đủ bằng chứng để ra quyết định không? | Rủi ro cao, defect mở, giới hạn, điều kiện phát hành |
| Engineering lead | Vấn đề nằm ở thành phần nào? | Build, môi trường, log, trace, defect, xu hướng |
| Tester | Test nào chạy, dữ liệu nào dùng, kết quả nào quan sát? | Case ID, execution, expected/actual, evidence |
| QA lead | Phạm vi và chất lượng kiểm thử ra sao? | Coverage, trạng thái test, độ tin cậy, gap |
| Security reviewer | Rủi ro bảo mật nào đã được kiểm tra? | Threat/risk mapping, bằng chứng quyền, dữ liệu và kiểm soát |
| Vận hành | Hệ thống có thể gặp vấn đề gì sau triển khai? | Failure mode, cảnh báo, rollback, quan sát production |

Một báo cáo có thể có phần tóm tắt ngắn và phần chi tiết. Không nên ép tất cả người đọc xem cùng một khối log hoặc cùng một dashboard.

### 2.3. Tách báo cáo kết quả khỏi tuyên bố chất lượng tuyệt đối

Một báo cáo có thể nói:
> Trong build RC-18 trên staging, 42/45 test có verdict hoàn tất đạt expected result.

Nó không tự động chứng minh:
> Sản phẩm không còn lỗi.

Tuyên bố thứ nhất có phạm vi, số liệu và điều kiện. Tuyên bố thứ hai vượt quá khả năng chứng minh của một tập test hữu hạn.

## 3. Phân biệt dữ kiện, kết luận và điều chưa biết

Đây là nguyên tắc trung tâm của báo cáo có thể tin cậy.

### 3.1. Dữ kiện quan sát được (observed fact)

Dữ kiện mô tả điều đã được ghi nhận trực tiếp:
- API trả HTTP 201.
- Test run sử dụng build ID RC-18.
- Response chứa order ID ORD-204.
- Test PAY-07 có assertion về amount và currency đạt.
- Gateway sandbox trả DECLINED.
- Job report vẫn ở trạng thái PROCESSING tại thời điểm hết deadline.

Dữ kiện nên gắn với nguồn và thời điểm. Tránh diễn đạt suy đoán như một quan sát.

### 3.2. Kết luận được hỗ trợ (supported conclusion)

Kết luận là diễn giải dựa trên dữ kiện và tiêu chí đã xác định.

Ví dụ:
- Dữ kiện: API trả 201 và order resource có trạng thái CREATED.
- Expected result: yêu cầu tạo đơn hợp lệ phải tạo một đơn ở trạng thái CREATED.
- Kết luận: test tạo đơn đạt trong phạm vi dữ liệu và môi trường đã chạy.

Kết luận phải nêu phạm vi. Một test với một loại sản phẩm không chứng minh mọi loại sản phẩm đều hoạt động đúng.

### 3.3. Suy luận (inference)

Suy luận là cách giải thích hợp lý từ bằng chứng nhưng chưa được xác minh trực tiếp.

Ví dụ:
- Quan sát: response API chậm hơn bình thường và trace cho thấy phần lớn thời gian nằm ở inventory service.
- Suy luận: inventory service có thể là nguồn gây tăng độ trễ.
- Điều cần làm: kiểm tra metric và log của dependency, so sánh với baseline.

Hãy dùng từ ngữ như “có khả năng”, “dấu hiệu cho thấy”, “cần xác minh thêm” khi chưa đủ bằng chứng.

### 3.4. Giả định (assumption)

Assumption là điều tạm được chấp nhận để thực hiện hoặc diễn giải test nhưng chưa được xác nhận đầy đủ.

Ví dụ:
- Sandbox dùng cùng phiên bản contract với production.
- Dữ liệu seed phản ánh đúng trạng thái nghiệp vụ.
- Feature flag không thay đổi trong suốt test run.

Assumption trọng yếu cần được liệt kê, xác minh hoặc nêu thành giới hạn. Không biến giả định thành fact bằng cách lặp lại nó trong nhiều báo cáo.

### 3.5. Điều chưa biết (unknown)

Unknown là câu hỏi mà bằng chứng hiện tại chưa trả lời được.

Ví dụ:
- Chưa biết hệ thống có xử lý đúng khi callback đến lặp hay không.
- Chưa biết độ trễ ở tải gấp đôi mức đã kiểm tra.
- Chưa biết một tenant có thể suy đoán ID tài nguyên của tenant khác hay không vì test phân quyền bị Blocked.
- Chưa biết giao dịch đã được gateway xử lý sau timeout hay chưa.

Một unknown tốt cần có mô tả cụ thể, lý do chưa biết, mức ảnh hưởng và cách giảm bất định.

### 3.6. Bảng phân biệt cách diễn đạt

| Loại thông tin | Cách viết phù hợp | Cách viết dễ gây hiểu nhầm |
| --- | --- | --- |
| Dữ kiện | “API trả 202 tại 10:15 UTC” | “Hệ thống đã hoàn tất xử lý” |
| Kết luận | “Test đạt với expected status 202” | “Tính năng hoàn toàn ổn định” |
| Suy luận | “Trace gợi ý thời gian chờ chủ yếu nằm ở provider” | “Provider chắc chắn gây lỗi” |
| Assumption | “Giả định sandbox đang dùng contract v3; chưa xác minh” | “Sandbox tương đương production” |
| Unknown | “Chưa xác định giao dịch có được xử lý sau timeout” | “Giao dịch thất bại” |
| Giới hạn | “Chưa chạy trên trình duyệt Safari” | “Đã kiểm tra đa trình duyệt” |

## 4. Xác định phạm vi của báo cáo

Không có kết quả kiểm thử nào đứng ngoài bối cảnh. Người đọc cần biết kết quả áp dụng cho phiên bản, môi trường và điều kiện nào.

### 4.1. Phạm vi sản phẩm và phiên bản

Ghi:
- Module hoặc tính năng.
- Build/version.
- Commit hoặc artifact ID khi phù hợp.
- API/schema version.
- Feature flag.
- Các thay đổi nằm trong release.
- Những thành phần được tích hợp.

Nếu frontend và backend dùng build khác nhau, báo cáo cần thể hiện ma trận phiên bản thực tế.

### 4.2. Phạm vi môi trường

Ghi:
- Environment name và profile.
- Cấu hình quan trọng.
- Database/schema version.
- Dependency và sandbox.
- Region hoặc zone nếu liên quan.
- Thiết bị, hệ điều hành, trình duyệt.
- Giới hạn tài nguyên và quota đã biết.

Không cần công khai secret hoặc cấu hình nhạy cảm. Dùng reference an toàn để người có quyền tra cứu.

### 4.3. Phạm vi dữ liệu

Ghi:
- Dataset/fixture version.
- Các nhóm dữ liệu đã sử dụng.
- Phân vùng biên hoặc trạng thái được kiểm tra.
- Tenant/role profile.
- Dữ liệu giả lập hay dữ liệu đã ẩn danh.
- Những dữ liệu chưa được đại diện.

Không đưa password, token, dữ liệu thẻ hoặc thông tin cá nhân thật vào báo cáo. Dùng ID test hoặc reference đã được làm sạch.

### 4.4. Phạm vi thời gian và lần chạy

Ghi:
- Run ID.
- Attempt ID nếu có retry.
- Thời gian bắt đầu/kết thúc và timezone.
- Pipeline/job ID.
- Người hoặc runner thực hiện.
- Thời điểm thu thập bằng chứng.
- Những thay đổi môi trường trong thời gian chạy.

Nếu báo cáo tổng hợp nhiều run, cần nói rõ run nào thuộc build nào và liệu có thay đổi cấu hình giữa chúng hay không.

### 4.5. Phạm vi ngoài kiểm thử

Liệt kê các mục ngoài phạm vi:
- Nền tảng chưa hỗ trợ.
- Khu vực chưa triển khai.
- Tích hợp chưa có sandbox.
- Loại dữ liệu không có trong dataset.
- Kiểm thử hiệu năng chưa thực hiện.
- Kiểm thử bảo mật chuyên sâu chưa thực hiện.
- Kịch bản phục hồi chưa được diễn tập.

“Không nằm trong phạm vi” không có nghĩa “đã đạt”. Đó là một giới hạn cần được người ra quyết định hiểu.

## 5. Bằng chứng kiểm thử và chất lượng bằng chứng

### 5.1. Bằng chứng là gì?

Bằng chứng kiểm thử (test evidence) là dữ liệu hoặc artifact hỗ trợ việc xác định test đã thực hiện điều gì và actual result ra sao.

Ví dụ:
- Request/response đã làm sạch.
- Screenshot hoặc video.
- Log có correlation ID.
- Trace span.
- Database observation được phép.
- Event hoặc message reference.
- Test report và assertion output.
- File xuất và metadata.
- Metric hoặc biểu đồ theo khoảng thời gian.
- Build/deployment metadata.

Một câu “tester đã thấy đúng” có thể là ghi chú, nhưng thường chưa đủ để tái kiểm tra nếu thiếu dữ liệu, thời điểm hoặc cách quan sát.

### 5.2. Sáu tiêu chí đánh giá bằng chứng

| Tiêu chí | Câu hỏi review | Ví dụ |
| --- | --- | --- |
| Liên quan | Bằng chứng có trực tiếp hỗ trợ claim không? | Response của đúng request |
| Đầy đủ | Có đủ dữ liệu để đánh giá expected result không? | Status, body và resource state |
| Nguồn gốc | Biết artifact đến từ run/build nào không? | Run ID và build ID |
| Toàn vẹn | Có bị sửa hoặc mất ngữ cảnh không? | Artifact được lưu theo pipeline |
| Tính mới | Bằng chứng có thuộc phiên bản đang đánh giá không? | Timestamp và commit |
| Tái lập | Có thể tái chạy hoặc truy vấn lại điều kiện không? | Fixture ID, steps và config |

Không phải mọi loại bằng chứng đều cần chữ ký số hoặc lưu trữ bất biến. Mức kiểm soát phải phù hợp rủi ro và chính sách dự án.

### 5.3. Một artifact không chứng minh mọi điều

Ví dụ:
- Screenshot trang “Thanh toán thành công” không chứng minh gateway đã ghi nhận giao dịch.
- HTTP 200 không chứng minh side effect đã commit.
- Log “message published” không chứng minh consumer đã xử lý.
- Code coverage 90% không chứng minh 90% yêu cầu đã được kiểm thử.
- Test Pass trong sandbox không chứng minh provider production không có lỗi.

Hãy nói rõ artifact chứng minh điều gì và không chứng minh điều gì.

### 5.4. Gắn bằng chứng với claim

Mỗi kết luận quan trọng nên có liên kết:
- Requirement/risk.
- Test case.
- Test execution.
- Expected result.
- Actual result.
- Evidence reference.
- Defect nếu có.

Có thể dùng bảng traceability hoặc test management tool. Không nên để bằng chứng chỉ nằm trong thư mục tên chung mà không biết thuộc test nào.

### 5.5. Bảo vệ bằng chứng

- Mask secret và dữ liệu cá nhân.
- Phân quyền truy cập artifact.
- Dùng retention theo chính sách.
- Tránh lưu payload nhạy cảm không cần thiết.
- Giữ reference thay vì sao chép dữ liệu nhạy cảm.
- Ghi nhận ai truy cập hoặc thay đổi artifact khi yêu cầu audit.

## 6. Mô hình truy vết từ yêu cầu đến kết luận

Một báo cáo có thể kiểm tra lại cần đường truy vết rõ ràng.

~~~mermaid
flowchart LR
    A["Requirement"] --> B["Risk / Test condition"]
    B --> C["Test case"]
    C --> D["Execution / Attempt"]
    D --> E["Evidence"]
    E --> F["Verdict / Finding"]
    F --> G["Defect or residual risk"]
    G --> H["Decision / Next action"]
~~~

### 6.1. Requirement và risk

Requirement mô tả điều hệ thống cần làm. Risk mô tả hậu quả có thể xảy ra nếu hành vi không đúng.

Ví dụ:
- Requirement: chỉ chủ sở hữu được xem hồ sơ.
- Risk: người dùng tenant khác có thể đọc dữ liệu nhạy cảm.
- Test condition: user A truy cập resource của user B.
- Test case: gọi API bằng token của A với resource ID của B.

### 6.2. Test case và execution

Một test case là thiết kế phép thử. Execution là một lần thực hiện cụ thể với:
- Build.
- Environment.
- Data.
- Configuration.
- Attempt.
- Actual result.

Một test case có thể có nhiều execution. Không được lấy kết quả Pass từ build cũ để khẳng định build mới đã Pass nếu chưa có căn cứ tương đương.

### 6.3. Evidence và verdict

Evidence là artifact; verdict là kết luận theo oracle. Hai thứ liên quan nhưng không đồng nhất.

Ví dụ:
- Evidence: response 403.
- Expected: người không có quyền nhận 403 và không lộ dữ liệu.
- Verdict: Pass nếu body không chứa dữ liệu và các kiểm tra bắt buộc đều đạt.
- Nếu chỉ kiểm tra status mà không kiểm tra data leakage trong body, verdict có thể chỉ hỗ trợ một phần claim.

### 6.4. Finding, defect và residual risk

- **Finding:** phát hiện hoặc quan sát cần được đánh giá.
- **Defect:** sai lệch của sản phẩm so với yêu cầu/hợp đồng được xác nhận.
- **Residual risk:** rủi ro còn lại sau các biện pháp kiểm soát và kiểm thử.

Không phải finding nào cũng là defect. Một test bị Blocked là finding về khả năng thực thi; một test phát hiện dữ liệu sai có thể là defect; một kịch bản chưa chạy có thể là residual risk.

## 7. Các chiều độ bao phủ cần phân biệt

Từ “coverage” được dùng cho nhiều mục tiêu. Báo cáo phải nêu rõ đang đo chiều nào.

### 7.1. Test execution coverage

Đo tỷ lệ test trong kế hoạch đã được thực thi hoặc có verdict theo quy ước.

Ví dụ:
- Planned: 100 test.
- Đã có verdict hoàn tất: 80 test.
- Execution completion: 80%.

Chỉ số này phản ánh mức thực hiện kế hoạch, không trực tiếp nói sản phẩm đúng bao nhiêu.

### 7.2. Requirement coverage

Đo mức requirement có ít nhất một test phù hợp và có bằng chứng thực thi theo tiêu chí đã định.

Cần phân biệt:
- Requirement đã được map tới test.
- Test đã được chạy.
- Test có verdict.
- Requirement có đủ bằng chứng theo mọi điều kiện bắt buộc.

Một requirement có test case nhưng test chưa chạy không nên được báo là đã được xác minh.

### 7.3. Risk coverage

Đo mức rủi ro đã được kiểm tra theo kế hoạch hoặc theo trọng số.

Rủi ro cao nên có:
- Test condition cụ thể.
- Expected result rõ.
- Bằng chứng đầy đủ.
- Trạng thái execution.
- Defect hoặc residual risk được ghi nhận.

Risk coverage giúp tránh tình trạng nhiều test nhỏ Pass nhưng rủi ro lớn chưa được kiểm tra.

### 7.4. Code coverage

Code coverage đo phần mã được thực thi bởi test:
- Statement/line coverage.
- Branch coverage.
- Condition coverage.
- Function coverage.
- Path coverage ở phạm vi phù hợp.

Code coverage hỗ trợ phát hiện code chưa được chạy, nhưng không chứng minh assertion có giá trị hoặc requirement đã đạt. Một test có thể thực thi dòng code mà không kiểm tra kết quả có ý nghĩa.

### 7.5. Data coverage

Đo mức đa dạng dữ liệu hoặc phân vùng đã được kiểm tra:
- Giá trị biên.
- Phân vùng tương đương.
- Kiểu dữ liệu.
- Null/empty.
- Kích thước.
- Locale/timezone.
- Trạng thái dữ liệu.
- Tổ hợp dữ liệu.

Cần nêu cách xác định tập dữ liệu mục tiêu. Không thể nói “đã kiểm tra mọi dữ liệu” nếu miền đầu vào không hữu hạn hoặc không được định nghĩa.

### 7.6. Platform/configuration coverage

Đo mức tổ hợp môi trường được kiểm tra:
- Browser và version.
- Operating system.
- Device class.
- API version.
- Region.
- Feature flag.
- Role/permission.
- Deployment profile.

Nếu chỉ kiểm tra Chrome desktop, không nên viết “đã kiểm tra đa trình duyệt”.

### 7.7. Workflow/state coverage

Đo mức luồng nghiệp vụ hoặc chuyển trạng thái đã được kiểm tra:
- Thành công.
- Từ chối.
- Timeout.
- Retry.
- Hủy.
- Hoàn tiền.
- Khôi phục.
- Chuyển trạng thái không hợp lệ.

Một test tạo đơn thành công không bao phủ toàn bộ workflow của đơn hàng.

### 7.8. Bảng so sánh

| Chiều coverage | Đơn vị đo | Câu hỏi trả lời | Không chứng minh |
| --- | --- | --- | --- |
| Execution | Test/run | Bao nhiêu test đã có kết quả? | Requirement đã đúng |
| Requirement | Requirement | Bao nhiêu yêu cầu có bằng chứng? | Mọi lỗi đã được tìm thấy |
| Risk | Risk/weight | Rủi ro quan trọng nào đã được kiểm tra? | Rủi ro bằng 0 |
| Code | Statement/branch | Mã nào đã được thực thi? | Assertion đúng |
| Data | Partition/value | Dữ liệu nào đã được thử? | Toàn bộ miền dữ liệu |
| Platform | Environment/config | Tổ hợp nào đã được kiểm tra? | Mọi thiết bị đều tương thích |
| Workflow | Flow/state transition | Nhánh nghiệp vụ nào đã được xác minh? | Mọi trạng thái có thể xảy ra |

Không gộp tất cả thành một con số “coverage tổng” nếu không giải thích phương pháp và trọng số.

## 8. Tính các chỉ số và nêu rõ mẫu số

### 8.1. Pass rate

Một công thức phổ biến:

\[
\text{Pass rate} =
\frac{\text{PASS}}{\text{PASS}+\text{FAIL}}
\times 100\%
\]

Chỉ số này đo tỷ lệ Pass trong các test đã có verdict Pass hoặc Fail. Nó không tính các test chưa có kết luận đầy đủ. Vì vậy, phải báo cùng số test Blocked, Skipped, Aborted và Not run theo quy ước.

### 8.2. Completion rate

Một công thức thường dùng:

\[
\text{Completion rate} =
\frac{\text{Test có verdict hoàn tất}}{\text{Planned test}}
\times 100\%
\]

Dự án cần định nghĩa rõ “verdict hoàn tất” bao gồm những trạng thái nào. Thường là Pass và Fail; các trạng thái còn lại không nên tự động tính là hoàn tất.

### 8.3. Execution start rate

Nếu cần đo mức test đã bắt đầu:

\[
\text{Start rate} =
\frac{\text{Test đã bắt đầu}}{\text{Planned test}}
\times 100\%
\]

Cần thống nhất cách xử lý test bắt đầu rồi bị abort hoặc blocked giữa chừng.

### 8.4. Requirement verification coverage

Một công thức đơn giản:

\[
\text{Requirement verification coverage} =
\frac{\text{Requirement có bằng chứng xác minh đạt}}{\text{Requirement trong phạm vi}}
\times 100\%
\]

Một requirement có thể cần nhiều điều kiện hoặc nhiều test. Cần định nghĩa khi nào requirement được coi là có đủ bằng chứng, thay vì chỉ cần một test Pass.

### 8.5. Risk-weighted coverage

Có thể gán trọng số cho từng risk theo mức ưu tiên đã thống nhất:

\[
\text{Risk-weighted coverage} =
\frac{\sum \text{weight của risk đã được kiểm tra đủ}}
{\sum \text{weight của risk trong phạm vi}}
\times 100\%
\]

Ví dụ minh họa:
- Risk thanh toán trùng: weight 5, đã kiểm tra đủ.
- Risk lộ dữ liệu chéo tenant: weight 5, chưa chạy.
- Risk lỗi nhãn hiển thị: weight 1, đã kiểm tra đủ.
- Risk sai định dạng báo cáo: weight 2, đã kiểm tra một phần.

Không nên tự gán trọng số sau khi biết kết quả để làm chỉ số đẹp hơn. Cách chấm risk và tiêu chí “đã kiểm tra đủ” phải được thống nhất trước.

### 8.6. Ví dụ tính toán

Một release có 50 test:
- 36 PASS.
- 4 FAIL.
- 3 BLOCKED.
- 2 SKIPPED.
- 3 NOT RUN.
- 2 ABORTED.

Nếu định nghĩa verdict hoàn tất là PASS + FAIL:

\[
\text{Pass rate} = \frac{36}{36+4}\times100\%=90\%
\]

\[
\text{Completion rate} = \frac{36+4}{50}\times100\%=80\%
\]

Có 10 test chưa có verdict hoàn tất. Báo cáo cần ghi rõ lý do và requirement/risk liên quan. Không nên chỉ công bố 90% Pass mà bỏ qua 20% test chưa hoàn tất.

## 9. Báo cáo trạng thái chưa có kết luận

### 9.1. Pass, Fail và trạng thái chưa hoàn tất

Báo cáo cần theo quy ước dự án, nhưng thường phân biệt:

- **PASS:** các bước và oracle bắt buộc đã được thực hiện, actual result phù hợp expected result.
- **FAIL:** có bằng chứng actual result sai so với oracle.
- **BLOCKED:** điều kiện cản trở khiến test chưa thể thực hiện hoặc tiếp tục đáng tin cậy.
- **SKIPPED:** test được chủ động bỏ qua theo quyết định/điều kiện.
- **ABORTED:** test đã bắt đầu nhưng bị ngắt trước khi hoàn tất.
- **NOT RUN:** test chưa được khởi chạy.
- **INCONCLUSIVE:** đã có quan sát nhưng bằng chứng không đủ để kết luận.

Tên status có thể khác giữa công cụ. Điều quan trọng là giữ được ý nghĩa và không tính trạng thái chưa kết luận thành Pass.

### 9.2. Trạng thái chưa kết luận phải có lý do

Không nên chỉ ghi BLOCKED. Cần nêu:
- Điều kiện nào không đạt.
- Bước cuối cùng đã hoàn tất.
- Bằng chứng đã thu.
- Requirement/risk bị ảnh hưởng.
- Owner xử lý.
- Điều kiện gỡ blocker.
- Khi nào chạy lại.

### 9.3. Phân biệt “chưa kiểm tra” và “không áp dụng”

- **Chưa kiểm tra:** test nằm trong phạm vi nhưng chưa có bằng chứng thực thi.
- **Không áp dụng:** điều kiện đã được xác minh không thuộc cấu hình hoặc phạm vi đang xét.
- **Ngoài phạm vi:** đã có quyết định giới hạn phạm vi; không có nghĩa hành vi đã đạt.
- **Không thể kiểm tra:** thiếu quyền, dữ liệu, môi trường hoặc công cụ.
- **Không đủ bằng chứng:** đã thực hiện một phần nhưng chưa thể kết luận.

Những nhóm này có tác động khác nhau tới quyết định. Ví dụ, một tính năng không áp dụng trên nền tảng iOS có thể hợp lý nếu sản phẩm không hỗ trợ iOS; nhưng nếu iOS nằm trong support matrix mà chưa có thiết bị, đó là gap cần được báo cáo.

### 9.4. Unknown register

Có thể duy trì một bảng riêng cho các câu hỏi chưa được trả lời:

| ID | Điều chưa biết | Vì sao chưa biết | Rủi ro | Cách giảm bất định | Owner |
| --- | --- | --- | --- | --- | --- |
| U-01 | Retry sau timeout có tạo giao dịch trùng không? | Sandbox không trả được trạng thái sau timeout | Cao | Đối soát theo idempotency key | Payment team |
| U-02 | Safari có hiển thị đúng biểu mẫu không? | Chưa có thiết bị/browser runner | Trung bình | Bổ sung browser run | UI QA |
| U-03 | Replica hội tụ trong SLA không? | Chưa thu đủ latency sample | Trung bình | Đo theo test run có timestamp | Platform team |

Unknown register không phải danh sách lỗi. Nó là danh sách bất định cần quản lý.

## 10. Đánh giá rủi ro còn lại

### 10.1. Residual risk là gì?

Residual risk là rủi ro còn tồn tại sau khi đã áp dụng kiểm soát và thực hiện các hoạt động xác minh. Test có thể giảm bất định nhưng không thể chứng minh mọi lỗi đều không tồn tại.

Rủi ro còn lại có thể đến từ:
- Test chưa chạy.
- Phạm vi dữ liệu hạn chế.
- Môi trường không tương đương production.
- Dependency ngoài không thể mô phỏng đầy đủ.
- Bằng chứng thiếu hoặc cũ.
- Defect chưa sửa.
- Tổ hợp hiếm chưa được kiểm tra.
- Giới hạn của phương pháp đo.

### 10.2. Mô tả risk bằng tác động và điều kiện

Thay vì ghi “còn rủi ro thanh toán”, hãy ghi:
- Tình huống: response gateway bị mất sau khi giao dịch đã được chấp nhận.
- Tác động: có thể tạo giao dịch hoặc ghi nhận trạng thái sai khi retry.
- Bằng chứng hiện có: test retry thông thường Pass.
- Unknown: chưa xác minh trường hợp gateway commit nhưng response bị mất.
- Mức độ: cao theo risk model của dự án.
- Hành động: test idempotency và đối soát trên sandbox.
- Owner: nhóm thanh toán.
- Điều kiện chấp nhận: có bằng chứng không tạo side effect trùng hoặc có biện pháp vận hành phù hợp.

### 10.3. Không che giấu rủi ro bằng điểm trung bình

Một điểm tổng cao có thể che giấu một rủi ro nghiêm trọng. Với rủi ro cao, báo cáo cần nêu riêng:
- Mức ảnh hưởng.
- Khả năng xảy ra nếu có căn cứ.
- Mức bao phủ hiện tại.
- Defect liên quan.
- Biện pháp giảm thiểu.
- Người chấp nhận rủi ro.

### 10.4. Risk acceptance cần có chủ thể

Tester có thể mô tả rủi ro và đề xuất hành động. Việc chấp nhận rủi ro phát hành thuộc người hoặc quy trình có thẩm quyền. Báo cáo cần lưu:
- Ai chấp nhận.
- Phạm vi chấp nhận.
- Căn cứ.
- Thời hạn hoặc điều kiện xem lại.
- Biện pháp giám sát/rollback nếu có.

Không tự chuyển một unknown thành “đã chấp nhận” chỉ vì không còn thời gian kiểm thử.

## 11. Cách viết claim và giới hạn kết luận

### 11.1. Claim có phạm vi

Một claim tốt trả lời:
- Điều gì được kiểm tra?
- Trên phiên bản nào?
- Trong môi trường nào?
- Với dữ liệu/điều kiện nào?
- Bằng chứng nào hỗ trợ?
- Giới hạn nào còn tồn tại?

Ví dụ tốt:
> Trong build RC-18 trên staging, test PAY-01 đến PAY-06 xác minh luồng tạo giao dịch bằng thẻ sandbox với các giá trị biên đã liệt kê. Tất cả sáu test có verdict Pass. Luồng callback trùng và timeout sau khi gateway commit chưa được xác minh.

Ví dụ không tốt:
> Thanh toán đã được kiểm tra đầy đủ và hoạt động ổn định.

### 11.2. Dùng động từ đúng mức bằng chứng

| Mức bằng chứng | Cách diễn đạt |
| --- | --- |
| Trực tiếp quan sát | “Đã ghi nhận”, “response trả về”, “test thực thi” |
| Assertion đạt | “Test xác minh ... đạt theo expected result” |
| Có dấu hiệu nhưng chưa xác nhận | “Dữ liệu gợi ý”, “có khả năng”, “cần xác minh” |
| Chưa chạy | “Chưa được kiểm tra trong run này” |
| Không đủ bằng chứng | “Chưa thể kết luận” |
| Ngoài phạm vi | “Không thuộc phạm vi đã thống nhất” |

Tránh các từ tuyệt đối như “hoàn toàn”, “không có lỗi”, “đảm bảo 100%” nếu phương pháp không thể hỗ trợ.

### 11.3. Không suy rộng từ một sample

Nếu test một account, không thể kết luận mọi role đều đúng. Nếu test một browser, không thể kết luận mọi browser. Nếu test một mức tải, không thể kết luận mọi mức tải.

Hãy ghi tập mẫu và cách chọn mẫu. Nếu dùng phân vùng tương đương, nêu phân vùng nào đã được đại diện và lý do.

### 11.4. Nêu giới hạn của công cụ

Ví dụ:
- Coverage tool chỉ đo statement coverage.
- Test management tool không ghi nhận partial execution.
- Sandbox không mô phỏng mọi lỗi production.
- Log sampling có thể bỏ qua một số request.
- Test data không bao gồm dữ liệu Unicode đặc biệt.
- Browser automation không xác minh accessibility bằng thiết bị hỗ trợ thực.

Giới hạn công cụ là giới hạn của bằng chứng, không nhất thiết là defect sản phẩm.

## 12. Cấu trúc một báo cáo kiểm thử có thể sử dụng

### 12.1. Phần tóm tắt

Nên trả lời ngắn:
- Phiên bản nào được kiểm tra?
- Phạm vi nào được kiểm tra?
- Kết quả chính là gì?
- Rủi ro/defect quan trọng nào tồn tại?
- Điều gì chưa biết?
- Quyết định hoặc hành động nào đang cần?

### 12.2. Phạm vi và phương pháp

Ghi:
- Requirement và risk trong phạm vi.
- Test level/type.
- Build, environment, config.
- Dataset.
- Công cụ và phiên bản.
- Tiêu chí Pass/Fail.
- Giới hạn và giả định.

### 12.3. Kết quả định lượng

Báo cáo:
- Planned test.
- Pass, Fail, Blocked, Skipped, Aborted, Not run, Inconclusive.
- Pass rate và mẫu số.
- Completion rate.
- Requirement/risk coverage.
- Defect theo severity/priority.
- Các chỉ số bổ sung phù hợp.

### 12.4. Kết quả định tính

Mô tả:
- Hành vi quan trọng đã xác minh.
- Sai khác đáng chú ý.
- Unknown.
- Residual risk.
- Môi trường hoặc dependency có ảnh hưởng.
- Giới hạn và assumption.

### 12.5. Hành động tiếp theo

Mỗi hành động nên có:
- Nội dung cụ thể.
- Mức ưu tiên.
- Owner.
- Điều kiện hoàn thành.
- Thời hạn nếu có.
- Liên kết tới risk/defect/test.

### 12.6. Artifact và phụ lục

Đưa reference tới:
- Test run.
- Execution report.
- Log/trace.
- Screenshot/video.
- Dataset.
- Coverage export.
- Defect.
- Requirement.
- Approval hoặc risk acceptance.

Không chép toàn bộ log vào phần tóm tắt. Dùng liên kết/reference có quyền truy cập phù hợp.

## 13. Ví dụ báo cáo: chức năng thanh toán

### 13.1. Bối cảnh giả định

- Build: RC-18.
- Environment: staging.
- Payment provider: sandbox contract v3.
- Phạm vi: tạo giao dịch, xác nhận thành công, từ chối và retry cơ bản.
- Planned tests: 30.
- Kết quả: 20 PASS, 3 FAIL, 2 BLOCKED, 2 SKIPPED, 1 ABORTED, 2 NOT RUN.

### 13.2. Tóm tắt số liệu

| Trạng thái | Số lượng | Ý nghĩa |
| --- | ---: | --- |
| PASS | 20 | Có verdict đạt |
| FAIL | 3 | Có sai lệch cần xử lý |
| BLOCKED | 2 | Dependency hoặc tiền điều kiện ngăn thực thi |
| SKIPPED | 2 | Bỏ qua theo quyết định/điều kiện |
| ABORTED | 1 | Đã bắt đầu nhưng chưa hoàn tất |
| NOT RUN | 2 | Chưa khởi chạy |
| Planned | 30 | Tổng số test trong kế hoạch |

\[
\text{Pass rate} = \frac{20}{20+3}\times100\% \approx 87.0\%
\]

\[
\text{Completion rate} = \frac{20+3}{30}\times100\% \approx 76.7\%
\]

Cần nêu hai chỉ số cùng nhau. Pass rate 87% chỉ tính 23 test có verdict hoàn tất; 7 test còn lại chưa có kết luận hoàn tất.

### 13.3. Các claim có thể đưa ra

**Đã kiểm chứng**
- Tạo giao dịch thành công trên sandbox đạt với các bộ dữ liệu được liệt kê.
- Response chứa transaction reference.
- Luồng từ chối với một mã decline cụ thể trả error code đúng.

**Đã phát hiện**
- Ba test Fail; hai test liên quan đến cách xử lý trạng thái khi callback đến lặp.
- Một test ghi nhận trạng thái đơn không khớp expected sau một lần retry.

**Chưa kiểm chứng**
- Hai test Blocked do sandbox không cung cấp merchant profile cần thiết.
- Hai test Skipped vì môi trường browser không có trong runner.
- Một test Aborted trước khi xác minh trạng thái cuối.
- Hai test Not run do pipeline dừng.

**Chưa biết**
- Hệ thống có ngăn giao dịch trùng khi gateway đã commit nhưng response bị mất hay không.
- Hành vi trên provider production có giống sandbox ở các lỗi mạng hiếm hay không.

### 13.4. Hành động tiếp theo

| Ưu tiên | Hành động | Điều kiện hoàn thành |
| --- | --- | --- |
| Cao | Điều tra và sửa sai lệch callback lặp | Test tái hiện và regression đạt |
| Cao | Bổ sung test timeout sau commit | Có bằng chứng idempotency/đối soát |
| Trung bình | Cấp merchant profile sandbox | Hai test Blocked có thể chạy |
| Trung bình | Bổ sung browser runner | Hai test Skipped được thực thi |
| Trung bình | Chạy lại test Aborted và Not run | Có verdict mới gắn với attempt mới |

Đây là ví dụ báo cáo, không phải kết quả của một hệ thống thật. Các số liệu và mã test phải được thay bằng dữ liệu thực của dự án.

## 14. Báo cáo cho nhiều cấp độ kiểm thử

### 14.1. Unit test

Có thể báo:
- Số test và trạng thái.
- Module/logic trong phạm vi.
- Branch/statement coverage nếu có.
- Các input partition và boundary.
- Những dependency được fake/mock.
- Logic chưa được kiểm tra.

Không dùng unit test coverage để khẳng định tích hợp hoặc hành trình người dùng đã đạt.

### 14.2. API và contract test

Có thể báo:
- Endpoint và API version.
- Request/response schema.
- Authentication/authorization profile.
- Status/error code.
- Contract compatibility.
- Rate limit, timeout và idempotency nếu thuộc phạm vi.
- Những provider/consumer chưa được kiểm tra.

### 14.3. Integration test

Ghi:
- Service thực tế tham gia.
- Phiên bản dependency.
- Network/configuration.
- Data setup.
- Transaction/event/queue evidence.
- Những dependency được thay bằng fake.
- Giới hạn của sandbox.

### 14.4. UI và end-to-end test

Ghi:
- Browser/device/OS.
- Viewport/locale.
- User role.
- Journey và trạng thái ban đầu.
- Screenshot/video và network evidence khi phù hợp.
- Accessibility/performance checks có thực hiện hay không.
- Những browser/device chưa có runner.

### 14.5. Performance và resilience test

Ghi:
- Load profile.
- Concurrency.
- Duration.
- Dataset size.
- Environment capacity.
- Latency percentiles, throughput và error rate.
- Fault injection.
- Warm-up và cooldown.
- Giới hạn ngoại suy sang production.

Không báo “hệ thống chịu được 10.000 người dùng” nếu phép thử chỉ mô phỏng 10.000 virtual users trong một workload khác biệt mà không giải thích mô hình tải.

## 15. Trình bày xu hướng và so sánh giữa các lần chạy

### 15.1. So sánh phải cùng điều kiện

Khi so sánh build A và build B, cần kiểm tra:
- Cùng test scope.
- Cùng dataset hoặc ghi rõ thay đổi.
- Cùng môi trường hoặc nêu khác biệt.
- Cùng cấu hình và dependency.
- Cùng quy tắc tính metric.
- Cùng cách xử lý retry/skip.

Nếu khác điều kiện, xu hướng có thể phản ánh môi trường thay đổi thay vì chất lượng sản phẩm.

### 15.2. Xu hướng có ý nghĩa hơn một điểm đơn lẻ

Có thể theo dõi:
- Pass rate theo build.
- Defect mở theo severity.
- Requirement coverage theo risk.
- Thời gian chạy suite.
- Flaky rate.
- Số test Blocked.
- Tỷ lệ test chưa có verdict.
- Độ trễ của các luồng bất đồng bộ.

Một chỉ số tăng hoặc giảm cần được diễn giải cùng thay đổi về scope, dữ liệu và cách đo.

### 15.3. Tránh biểu đồ gây hiểu nhầm

- Luôn hiển thị mẫu số hoặc số lượng tuyệt đối bên cạnh phần trăm.
- Không cắt trục làm biến động nhỏ trông như biến động lớn.
- Không gộp trạng thái chưa chạy vào Pass.
- Không đổi định nghĩa metric giữa các build mà không ghi chú.
- Không so sánh các tập test khác nhau như thể tương đương.
- Đánh dấu dữ liệu thiếu và khoảng thời gian không thu thập được.

## 16. Chọn metric phù hợp và tránh chỉ số vô nghĩa

### 16.1. Metric cần gắn với câu hỏi

| Câu hỏi | Metric hoặc bằng chứng phù hợp |
| --- | --- |
| Kế hoạch test đã thực hiện đến đâu? | Completion rate và trạng thái từng test |
| Yêu cầu quan trọng có bằng chứng không? | Requirement/risk coverage |
| Có nhiều lỗi nghiêm trọng chưa xử lý không? | Open defect theo severity và risk |
| Test suite có ổn định không? | Flaky rate, retry count, failure history |
| Thời gian feedback có hợp lý không? | Suite duration và thời gian chờ dependency |
| Có kiểm tra đủ nhánh logic không? | Branch/condition coverage kèm review assertion |
| Các nền tảng hỗ trợ đã được kiểm tra chưa? | Platform/configuration matrix |
| Kết quả có thể điều tra lại không? | Evidence completeness và traceability |

### 16.2. Những metric dễ bị lạm dụng

- Tổng số test case không chứng minh chất lượng.
- Pass rate không cho biết test chưa chạy.
- Code coverage cao không chứng minh assertion tốt.
- Số defect thấp có thể do test ít hoặc báo cáo kém.
- Số defect tăng có thể do phát hiện tốt hơn, không nhất thiết chất lượng giảm.
- Test duration ngắn không có nghĩa suite hiệu quả nếu đã bỏ bớt test quan trọng.
- Risk coverage cao không đáng tin nếu trọng số được tùy ý thay đổi.

### 16.3. Không tối ưu metric thay cho mục tiêu chất lượng

Nếu nhóm bị đánh giá chỉ bằng Pass rate, có thể xuất hiện hành vi:
- Bỏ test khó.
- Giảm phạm vi.
- Đổi expected result để test Pass.
- Retry đến khi xanh.
- Không ghi defect khó tái hiện.
- Loại rủi ro cao khỏi mẫu số.

Metric cần được dùng như tín hiệu để hỏi và điều tra, không phải mục tiêu duy nhất để tối ưu.

## 17. Mẫu báo cáo ngắn có thể sử dụng

~~~text
TEST REPORT

1. Summary
- Product / feature:
- Build / commit:
- Environment:
- Test run ID:
- Execution window:
- Overall observation:

2. Scope
- Requirements and risks included:
- Test levels and types:
- Platforms/configurations:
- Data profile:
- Out of scope:

3. Method and assumptions
- Test strategy:
- Tools and versions:
- Assumptions:
- Limitations:

4. Results
- Planned:
- PASS:
- FAIL:
- BLOCKED:
- SKIPPED:
- ABORTED:
- NOT RUN:
- INCONCLUSIVE:
- Pass rate (formula and denominator):
- Completion rate (formula and denominator):

5. Verified claims
- Claim:
- Supporting tests:
- Evidence references:
- Scope of claim:

6. Findings and defects
- Finding / defect ID:
- Actual vs expected:
- Severity / priority:
- Owner / status:

7. Unknowns and residual risks
- Unknown:
- Why unknown:
- Impact:
- Next verification:
- Owner:

8. Coverage
- Requirement coverage:
- Risk coverage:
- Data/platform/workflow gaps:
- Code coverage (if relevant):

9. Decision support
- Conditions met:
- Open blockers:
- Risk acceptance needed:
- Recommended next action:

10. Evidence index
- Test run:
- Logs/traces:
- Screenshots/files:
- Dataset/config:
~~~

Đây là khung tham khảo. Có thể bỏ trường không áp dụng nhưng không được bỏ thông tin thiết yếu để hiểu phạm vi và giới hạn kết luận.

## 18. Checklist review trước khi phát hành báo cáo

### Phạm vi và nguồn gốc
- [ ] Build, commit và environment được ghi rõ.
- [ ] Run ID và thời gian có thể truy vết.
- [ ] Dataset/configuration được xác định.
- [ ] Scope và out-of-scope được phân biệt.
- [ ] Assumption trọng yếu được liệt kê.

### Kết quả và bằng chứng
- [ ] Mỗi claim quan trọng có test/evidence reference.
- [ ] Expected và actual result được phân biệt.
- [ ] Artifact thuộc đúng build/run.
- [ ] Bằng chứng đủ để hỗ trợ claim.
- [ ] Dữ liệu nhạy cảm đã được xử lý.

### Coverage và metric
- [ ] Mỗi coverage nêu rõ chiều đo.
- [ ] Tử số và mẫu số được ghi.
- [ ] Pass rate không tính test chưa có verdict.
- [ ] Test chưa chạy, blocked, skipped và aborted được hiển thị.
- [ ] Requirement/risk quan trọng chưa có bằng chứng được nêu.

### Unknown và risk
- [ ] Điều chưa biết có mô tả cụ thể.
- [ ] Lý do chưa biết được ghi.
- [ ] Tác động và mức ưu tiên được nêu.
- [ ] Owner và bước xác minh tiếp theo được xác định.
- [ ] Risk acceptance có đúng người có thẩm quyền.

### Trình bày và quyết định
- [ ] Tóm tắt trả lời câu hỏi của người đọc.
- [ ] Không suy rộng quá phạm vi test.
- [ ] Không dùng một metric đơn lẻ làm kết luận chất lượng.
- [ ] Hành động tiếp theo có thể thực hiện và truy vết.
- [ ] Giới hạn công cụ/môi trường được nêu khi ảnh hưởng kết luận.

## 19. Bài thực hành: báo cáo điều đã biết và điều còn chưa biết

### Bối cảnh

Một nhóm kiểm thử tính năng hoàn tiền trong build RC-31 trên staging. Có 40 test trong kế hoạch:

- 24 PASS.
- 4 FAIL.
- 3 BLOCKED vì refund sandbox không có merchant profile phù hợp.
- 2 SKIPPED vì thiết bị iOS không sẵn sàng.
- 2 ABORTED do runner mất kết nối.
- 5 NOT RUN vì pipeline dừng trước suite cuối.

Các thông tin bổ sung:
- Bốn test Fail gồm hai lỗi hiển thị trạng thái hoàn tiền và hai lỗi số tiền hoàn không khớp.
- Test luồng hoàn toàn phần đã Pass cho một loại đơn.
- Chưa kiểm tra callback lặp.
- Chưa kiểm tra timeout sau khi provider đã xử lý refund nhưng response bị mất.
- Test phân quyền người dùng giữa hai tenant đã Pass.
- Sandbox dùng API contract v2; production dự kiến chuyển sang v3.
- Một báo cáo log không có correlation ID nên chưa liên kết được với refund reference.

### Nhiệm vụ

1. Tính pass rate trong số test có verdict hoàn tất.
2. Tính completion rate.
3. Nêu số test chưa có verdict hoàn tất.
4. Viết ba claim đã được bằng chứng hỗ trợ.
5. Liệt kê ít nhất bốn unknown hoặc limitation.
6. Xác định các risk cần được ưu tiên.
7. Đề xuất hành động tiếp theo và owner phù hợp.
8. Viết một đoạn tóm tắt cho release manager, không vượt quá phạm vi bằng chứng.

### Gợi ý phân tích

**1. Pass rate**

\[
\frac{24}{24+4}\times100\% \approx 85.7\%
\]

**2. Completion rate**

\[
\frac{24+4}{40}\times100\%=70\%
\]

**3. Test chưa có verdict hoàn tất**

Có 12 test: 3 Blocked + 2 Skipped + 2 Aborted + 5 Not run.

**4. Claim đã được hỗ trợ**

- 24 test có verdict Pass trong build RC-31 trên staging.
- Luồng hoàn tiền một phần và kiểm tra quyền truy cập chéo tenant đạt trong các điều kiện đã kiểm tra.
- Test phân quyền giữa hai tenant đạt trong điều kiện và dữ liệu của run.

**5. Unknown/limitation**

- Callback lặp chưa được kiểm tra.
- Timeout sau khi provider commit chưa được kiểm tra.
- Ba test Blocked do merchant profile sandbox.
- Hai test iOS chưa chạy.
- Năm test chưa được schedule.
- Contract sandbox v2 khác phiên bản production dự kiến v3.
- Một artifact thiếu correlation ID nên không đủ liên kết với refund reference.

**6. Risk ưu tiên**

Số tiền hoàn không khớp và xử lý callback/timeout có thể ảnh hưởng trực tiếp tài chính. Cần ưu tiên xác minh tính idempotent, đối soát và trạng thái cuối trước khi kết luận.

**7. Hành động tiếp theo**

- Nhóm thanh toán: điều tra hai lỗi số tiền và test callback/timeout.
- Chủ sandbox: cấp merchant profile phù hợp.
- Nhóm UI: chạy bù iOS.
- Nhóm CI: khôi phục runner và chạy các test còn thiếu.
- Nhóm tích hợp: xác minh khác biệt contract v2/v3.
- Nhóm observability: bổ sung correlation ID và kiểm tra liên kết artifact.

**8. Ví dụ tóm tắt**

> Trong build RC-31 trên staging, 28/40 test có verdict hoàn tất; 24 Pass và 4 Fail, tương ứng pass rate 85,7% và completion rate 70%. Luồng hoàn tiền một phần và kiểm tra quyền truy cập chéo tenant đạt trong các điều kiện đã kiểm tra. Bốn defect đang mở, trong đó hai lỗi liên quan số tiền hoàn cần được ưu tiên. Mười hai test chưa có verdict hoàn tất. Callback lặp, timeout sau khi provider commit và khả năng tương thích với contract v3 chưa được xác minh. Báo cáo hiện chưa đủ bằng chứng để khẳng định toàn bộ luồng hoàn tiền sẵn sàng; cần xử lý các sai lệch tài chính và hoàn tất các kiểm tra rủi ro cao trước khi ra quyết định.

Đoạn tóm tắt nêu số liệu, phạm vi, điều đã xác minh và giới hạn. Nó không tự quyết định thay người có thẩm quyền.

## 20. Tự kiểm tra kiến thức

**Câu 1.** Vì sao báo cáo cần phân biệt dữ kiện và kết luận?

**Đáp án:** Dữ kiện là điều quan sát được; kết luận là diễn giải dựa trên expected result và bằng chứng. Phân biệt hai loại giúp tránh biến suy đoán thành sự thật.

**Câu 2.** Pass rate 95% có chứng minh 95% requirement đã được xác minh không?

**Đáp án:** Không. Pass rate đo test có verdict Pass trong một mẫu số xác định; requirement coverage là chiều khác và cần mapping cùng tiêu chí bằng chứng.

**Câu 3.** Code coverage 90% chứng minh điều gì?

**Đáp án:** Nó cho biết mức thực thi code theo loại coverage tool đo. Nó không chứng minh assertion đúng, requirement đạt hoặc không còn defect.

**Câu 4.** Một test case đã được viết nhưng chưa chạy có đóng góp bằng chứng Pass không?

**Đáp án:** Không. Test design cho thấy có kế hoạch kiểm tra; chỉ execution với kết quả và evidence phù hợp mới tạo bằng chứng cho lần chạy.

**Câu 5.** Unknown khác defect thế nào?

**Đáp án:** Unknown là câu hỏi chưa có đủ bằng chứng để kết luận. Defect là sai lệch được xác định so với yêu cầu/hợp đồng. Unknown có thể dẫn tới phát hiện defect nhưng không tự động là defect.

**Câu 6.** Vì sao cần nêu build và environment?

**Đáp án:** Vì kết quả chỉ áp dụng cho phiên bản, cấu hình và điều kiện đã kiểm tra. Không có bối cảnh, người đọc khó tái hiện và dễ suy rộng sai.

**Câu 7.** Risk-weighted coverage có thể thay thế việc xem rủi ro cao chưa kiểm tra không?

**Đáp án:** Không. Điểm tổng có thể che giấu một risk trọng yếu. Cần nêu riêng các risk cao chưa có bằng chứng và điều kiện chấp nhận.

**Câu 8.** Nếu log thiếu correlation ID, báo cáo nên làm gì?

**Đáp án:** Nêu giới hạn liên kết bằng chứng, không khẳng định artifact thuộc một request cụ thể nếu chưa xác minh; bổ sung quan sát hoặc cải thiện correlation trong lần chạy sau.

**Câu 9.** Ai có quyền chấp nhận residual risk phát hành?

**Đáp án:** Người hoặc quy trình có thẩm quyền theo governance của dự án. Tester cung cấp bằng chứng, đánh giá và đề xuất, không tự nhận quyền phê duyệt.

**Câu 10.** Một claim tốt cần những gì?

**Đáp án:** Hành vi được kiểm tra, phạm vi/build/environment, dữ liệu và điều kiện, bằng chứng hỗ trợ, cùng giới hạn hoặc unknown có liên quan.

## 21. Tổng kết

Báo cáo kiểm thử phải giúp người đọc hiểu điều đã được kiểm chứng và điều vẫn chưa biết:

- Dữ kiện quan sát, kết luận, suy luận, assumption và unknown là các loại thông tin khác nhau; cần dùng từ ngữ đúng mức bằng chứng.
- Mọi claim cần gắn với phạm vi build, môi trường, cấu hình, dữ liệu, thời gian và test run cụ thể.
- Bằng chứng cần liên quan, đầy đủ, có nguồn gốc, toàn vẹn, mới và có khả năng truy vết.
- Requirement, risk, test condition, test case, execution, evidence, finding và decision cần được liên kết.
- Execution, requirement, risk, code, data, platform và workflow coverage đo những chiều khác nhau; không gộp thành một con số mơ hồ.
- Pass rate phải có mẫu số rõ và được đọc cùng completion rate, trạng thái chưa kết luận và các gap quan trọng.
- Unknown register giúp biến sự chưa chắc chắn thành câu hỏi, owner và hành động có thể quản lý.
- Residual risk cần được mô tả bằng tác động, bằng chứng hiện có, điều chưa biết và biện pháp giảm thiểu.
- Metric là tín hiệu hỗ trợ điều tra và quyết định, không phải mục tiêu để tối ưu bằng cách thu hẹp phạm vi hoặc che giấu test chưa chạy.
- Tóm tắt cho người ra quyết định cần nêu điều đã đạt, điều chưa đạt, rủi ro cao và điều kiện tiếp theo.
- Việc chấp nhận rủi ro thuộc người có thẩm quyền; báo cáo phải giữ nguyên giới hạn và lịch sử bằng chứng.

**Nguyên tắc thực hành:** hãy viết mỗi kết luận như một claim có phạm vi và bằng chứng, ghi rõ những câu hỏi chưa được trả lời, rồi gắn từng unknown với tác động và bước xác minh tiếp theo. Báo cáo đáng tin không phải báo cáo không có điểm chưa biết; đó là báo cáo không che giấu điểm chưa biết và giúp nhóm biết cần làm gì tiếp theo.
