# Tổng kết phần đã kiểm tra, phần chưa chạy và giới hạn bằng chứng

Một đợt kiểm thử thủ công không chỉ cần ghi lại test nào PASS hoặc FAIL. Báo cáo phải cho người đọc biết phạm vi nào đã được kiểm tra, phần nào chưa chạy, lý do chưa chạy, bằng chứng hiện có và giới hạn của những bằng chứng đó. Nếu chỉ báo tổng số PASS/FAIL mà không nêu phần chưa thực hiện, người ra quyết định có thể hiểu nhầm rằng toàn bộ phạm vi đã được xác minh.

Tổng kết kiểm thử là bước chuyển kết quả thực thi thành thông tin có thể dùng để đánh giá rủi ro, tạo defect, quyết định kiểm thử tiếp hoặc xem xét phát hành. Báo cáo cần trung thực về mức độ hoàn thành, có liên kết đến test case và bằng chứng, phân biệt quan sát trực tiếp với suy luận, đồng thời nêu rõ điều kiện khiến kết quả chưa thể kết luận.

Trong vận hành kiểm thử, việc tổng kết phải gắn với test plan, requirement, risk, build, môi trường, dữ liệu và Run ID. Một báo cáo tốt cho phép người khác trả lời: đã kiểm tra điều gì, trong điều kiện nào, kết quả ra sao, điều gì còn bỏ ngỏ và bằng chứng có thể chứng minh đến mức nào.

## 1. Mục tiêu của báo cáo tổng kết

Báo cáo tổng kết cần phục vụ bốn mục đích:

- **Xác nhận phạm vi thực tế:** đối chiếu phạm vi dự kiến với những gì đã thực sự được thực hiện.
- **Truyền đạt kết quả:** cho biết test nào đạt, không đạt, bị chặn hoặc chưa chạy.
- **Giải thích giới hạn:** nêu những điều kiện chưa được xác minh và độ tin cậy của bằng chứng.
- **Hỗ trợ quyết định:** cung cấp thông tin cho việc tiếp tục kiểm thử, xử lý defect, chấp nhận rủi ro hoặc quyết định phát hành.

Báo cáo không nên biến kết quả một phần thành kết luận cho toàn bộ sản phẩm. Nếu chỉ kiểm tra một số luồng chính, cần ghi rõ đó là phạm vi đã thực hiện. Nếu một test bị chặn vì môi trường không sẵn sàng, không được suy ra rằng chức năng tương ứng hoạt động đúng hoặc sai.

Một bản tổng kết có thể ngắn hoặc dài tùy quy mô đợt kiểm thử, nhưng tối thiểu phải có:

1. Mục tiêu và phạm vi.
2. Build, môi trường, dữ liệu và thời gian thực thi.
3. Tổng số test dự kiến và phân bố trạng thái.
4. Danh sách phần chưa chạy hoặc bị chặn cùng lý do.
5. Defect và rủi ro còn mở.
6. Bằng chứng, liên kết truy vết và giới hạn bằng chứng.
7. Kết luận có điều kiện và đề xuất bước tiếp theo.

## 2. Xác định phạm vi trước khi tổng kết

Muốn đánh giá mức độ hoàn thành, cần biết mẫu số của báo cáo. Phạm vi phải được xác định từ test plan hoặc quyết định đã được ghi nhận, không chỉ từ danh sách test mà tester tình cờ mở ra.

Thông tin phạm vi thường gồm:

- Requirement, user story hoặc change request cần xác minh.
- Feature, module, API hoặc luồng nghiệp vụ nằm trong phạm vi.
- Test case ID và phiên bản test case.
- Loại kiểm thử: chức năng, tích hợp, hồi quy, khả dụng, tương thích hoặc kiểm thử thăm dò.
- Môi trường, thiết bị, trình duyệt, hệ điều hành và cấu hình.
- Vai trò người dùng, quyền, tenant hoặc nhóm dữ liệu.
- Các ràng buộc như thời gian, tài khoản, dịch vụ ngoài hoặc dữ liệu được phép sử dụng.
- Những hạng mục được loại khỏi phạm vi và người phê duyệt.

Phân biệt ba khái niệm:

| Khái niệm | Ý nghĩa |
|---|---|
| Planned scope | Phạm vi đã được lên kế hoạch hoặc phê duyệt |
| Actual scope | Phần thực tế đã được thực hiện |
| Excluded scope | Phần được loại khỏi phạm vi theo quyết định có ghi nhận |

Actual scope không thể thay thế planned scope. Nếu báo cáo chỉ liệt kê test đã chạy, người đọc không biết còn bao nhiêu test chưa được thực hiện.

Khi phạm vi thay đổi trong lúc thực thi, ghi rõ thay đổi, thời điểm, lý do và người chấp thuận. Không xóa test case khỏi mẫu số một cách âm thầm để làm tỷ lệ hoàn thành cao hơn.

## 3. Phân biệt trạng thái PASS, FAIL, BLOCKED, NOT RUN và NOT APPLICABLE

Mỗi test case cần có trạng thái cuối dễ hiểu và quy tắc sử dụng thống nhất.

| Trạng thái | Khi sử dụng | Cách báo cáo |
|---|---|---|
| PASS | Đã thực hiện đủ các bước liên quan và kết quả quan sát phù hợp với expected result | Ghi bằng chứng xác nhận |
| FAIL | Đã thực hiện đủ hoặc đủ phần cần thiết để xác định kết quả không phù hợp mong đợi | Ghi actual result, bằng chứng và defect liên quan |
| BLOCKED | Không thể hoàn thành do điều kiện tiên quyết, môi trường, quyền truy cập hoặc phụ thuộc khác | Ghi nguyên nhân, bước cuối cùng và phần còn thiếu |
| NOT RUN | Không bắt đầu thực hiện test case | Ghi lý do chưa chạy và quyết định xử lý |
| NOT APPLICABLE | Test case không còn áp dụng cho cấu hình hoặc phạm vi đã xác định | Ghi căn cứ và người phê duyệt loại trừ |

Cần phân biệt BLOCKED và NOT RUN. BLOCKED thường phản ánh một test được dự định thực hiện nhưng không thể tiến hành hoặc không thể hoàn tất do một trở ngại cụ thể. NOT RUN cho biết không có thao tác thực thi nào được bắt đầu, ví dụ do hết thời gian, thay đổi ưu tiên hoặc phạm vi bị thu hẹp.

Một test đã chạy được một phần rồi bị chặn vẫn cần ghi lại bước cuối cùng đã hoàn thành, dữ liệu đã sử dụng và trạng thái thực thi. Không chuyển nó thành PASS chỉ vì những bước đã chạy đều đạt. Nếu đã quan sát được một kết quả sai rõ ràng trước khi bị chặn, có thể ghi FAIL và mô tả phần chưa kiểm tra; quy tắc phân loại cần nhất quán với test management process.

NOT APPLICABLE cần có lý do có thể kiểm tra. Việc không có dữ liệu hoặc không có môi trường không tự động khiến test trở thành NOT APPLICABLE; những trường hợp đó thường là BLOCKED hoặc NOT RUN.

## 4. Ghi nhận tiến độ ở cấp test case và test step

Trạng thái cấp test case cho biết kết quả tổng thể, nhưng báo cáo chi tiết cần chỉ ra bước nào đã chạy và bước nào chưa chạy.

Mỗi test case nên lưu:

- Test Case ID và tên.
- Requirement hoặc risk liên quan.
- Tester và thời điểm thực hiện.
- Tiền điều kiện và dữ liệu đầu vào.
- Danh sách bước đã thực hiện.
- Expected result và actual result.
- Trạng thái cuối.
- Bằng chứng được liên kết.
- Defect ID nếu có.
- Lý do và điểm dừng nếu chưa hoàn tất.

Ví dụ bảng ghi nhận step:

| Step | Hành động | Expected result | Actual result | Trạng thái |
|---|---|---|---|---|
| 1 | Đăng nhập bằng tài khoản hợp lệ | Người dùng vào được hệ thống | Đăng nhập thành công | PASS |
| 2 | Mở trang đơn hàng | Danh sách đơn hàng hiển thị | Danh sách hiển thị | PASS |
| 3 | Mở chi tiết một đơn hàng | Chi tiết và tổng tiền chính xác | Tổng tiền không khớp | FAIL |
| 4 | Kiểm tra lịch sử thanh toán | Lịch sử hiển thị đầy đủ | Chưa thực hiện do đã dừng để ghi nhận defect | NOT RUN |

Khi một bước FAIL làm các bước sau không còn ý nghĩa hoặc có nguy cơ tạo dữ liệu không an toàn, dừng test và ghi lý do. Nếu các bước sau độc lập và có thể tiếp tục, tester có thể thực hiện chúng theo test design; báo cáo cần cho biết quyết định đó.

Không chỉ ghi “đã kiểm tra một phần”. Hãy chỉ rõ bước cuối cùng đã thực hiện, bước tiếp theo chưa chạy và điều kiện cần để tiếp tục.

## 5. Phân loại lý do chưa chạy hoặc bị chặn

Lý do chưa chạy cần được phân loại để nhóm có thể xử lý đúng nguyên nhân. Một ghi chú chung như “không đủ thời gian” không đủ để đánh giá rủi ro hoặc lên kế hoạch tiếp.

Các nhóm lý do thường gặp:

| Nhóm | Ví dụ | Hướng xử lý |
|---|---|---|
| Thời gian hoặc ưu tiên | Hết cửa sổ kiểm thử, thay đổi lịch release | Lập lịch chạy tiếp hoặc phê duyệt phạm vi còn lại |
| Môi trường | Service không sẵn sàng, cấu hình sai, dữ liệu seed lỗi | Khôi phục môi trường rồi chạy lại |
| Truy cập | Thiếu tài khoản, role hoặc quyền vào sandbox | Cấp quyền theo quy trình và ghi nhận owner |
| Phụ thuộc | API ngoài, thiết bị hoặc hệ thống tích hợp không hoạt động | Chờ dependency hoặc dùng môi trường thay thế đã được phê duyệt |
| Dữ liệu | Thiếu fixture, dataset sai version hoặc dữ liệu không hợp lệ | Chuẩn bị dữ liệu và xác minh trước khi chạy |
| Thay đổi phạm vi | Feature bị loại khỏi release hoặc requirement thay đổi | Cập nhật test scope và ghi quyết định |
| Lỗi test setup | Script hướng dẫn sai, test case mơ hồ hoặc tài khoản bị khóa | Sửa test asset hoặc làm rõ test procedure |
| Rủi ro an toàn | Test có thể tác động dữ liệu thật hoặc dịch vụ ngoài phạm vi | Dừng và xác định môi trường an toàn |
| Trùng lặp hoặc không cần thiết | Test được thay thế bởi case khác có traceability | Ghi mapping và phê duyệt loại bỏ |

Lý do cần có bằng chứng nếu có thể, chẳng hạn ticket sự cố môi trường, yêu cầu cấp quyền, thông báo bảo trì hoặc quyết định thay đổi phạm vi. Nếu nguyên nhân chỉ là nhận định của tester, hãy ghi là nhận định và người cần xác minh.

## 6. Tổng hợp số liệu thực thi mà không gây hiểu nhầm

Tổng số test và tỷ lệ cần được định nghĩa rõ. Không dùng một con số “coverage” duy nhất để thay thế mọi khía cạnh.

Có thể theo dõi các chỉ số sau:

- **Planned cases:** tổng test case trong phạm vi đã phê duyệt, trước khi trừ các case được loại hợp lệ.
- **In-scope cases:** planned cases trừ các case NOT APPLICABLE đã được phê duyệt.
- **Started cases:** số case mà thao tác thực thi đã bắt đầu.
- **Completed cases:** số case kết thúc với PASS hoặc FAIL.
- **Blocked cases:** số case không thể hoàn tất do trở ngại.
- **Not-run cases:** số case chưa bắt đầu.
- **Pass rate:** số PASS chia cho số case đã hoàn tất PASS hoặc FAIL.

Công thức cần được ghi kèm định nghĩa:

\[
\text{Execution start rate} =
\frac{\text{Started cases}}{\text{In-scope cases}}\times 100\%
\]

\[
\text{Completion rate} =
\frac{\text{PASS}+\text{FAIL}}{\text{In-scope cases}}\times 100\%
\]

\[
\text{Pass rate} =
\frac{\text{PASS}}{\text{PASS}+\text{FAIL}}\times 100\%
\]

BLOCKED cần được thống kê riêng. Nếu một test đã bắt đầu rồi bị chặn, có thể tính vào Started cases nhưng không tính vào Completed cases. Báo cáo nên lưu thêm cờ started hoặc trạng thái step để cách tính không mơ hồ.

Ví dụ: kế hoạch có 100 test case, trong đó 4 case được phê duyệt NOT APPLICABLE. Còn 96 case trong phạm vi. Đợt chạy bắt đầu 88 case: 74 PASS, 8 FAIL và 6 BLOCKED; 14 case NOT RUN. Khi đó:

- Execution start rate = 88/96 = 91,7%.
- Completion rate = (74+8)/96 = 85,4%.
- Pass rate trong số case đã hoàn tất = 74/82 = 90,2%.
- 6 BLOCKED và 14 NOT RUN vẫn là phần chưa có kết luận hoàn chỉnh.

Các số liệu này không chứng minh 90,2% toàn bộ sản phẩm hoạt động đúng. Pass rate chỉ áp dụng cho những case đã hoàn tất trong phạm vi và điều kiện đã nêu.

Không trộn test case với test step trong cùng một mẫu số. Một case có 10 bước vẫn là một test case; nếu cần báo cáo step completion, phải trình bày thành chỉ số riêng.

## 7. Tổng kết theo requirement, feature và risk

Tổng số test ở cấp suite có thể che khuất một requirement quan trọng chưa được kiểm tra. Vì vậy, nên tổng kết theo các chiều nghiệp vụ và rủi ro.

Ví dụ:

| Requirement / Risk | Test case liên quan | Kết quả | Phần còn thiếu |
|---|---|---|---|
| REQ-LOGIN-01: Đăng nhập hợp lệ | AUTH-001, AUTH-002 | PASS | Chưa kiểm tra khóa tài khoản |
| REQ-ORDER-04: Tạo đơn | ORD-001, ORD-002, ORD-003 | 2 PASS, 1 FAIL | Luồng lỗi tồn kho đã có defect |
| RISK-PAY-02: Thanh toán trùng | PAY-010, PAY-011 | 1 PASS, 1 BLOCKED | Sandbox không phản hồi |
| REQ-REPORT-03: Xuất báo cáo | REP-001, REP-002 | NOT RUN | Chưa có dữ liệu mẫu |

Tỷ lệ test đã chạy cao không đồng nghĩa mọi requirement quan trọng đều có bằng chứng. Một requirement có thể chỉ được xác minh một phần, hoặc chỉ có test happy path mà thiếu trường hợp lỗi và biên.

Nên ưu tiên báo cáo theo risk:

- Rủi ro nghiêm trọng đã được kiểm tra và có kết quả.
- Rủi ro nghiêm trọng chưa chạy hoặc bị chặn.
- Requirement không có test case liên kết.
- Requirement chỉ được kiểm tra trên một môi trường hoặc một vai trò.
- Kịch bản lỗi, phục hồi hoặc bảo mật còn thiếu.

Nếu có requirement chưa được kiểm tra, ghi rõ mức độ ảnh hưởng và người chịu trách nhiệm quyết định bước tiếp theo.

## 8. Thu thập và liên kết bằng chứng

Bằng chứng là dữ liệu hỗ trợ xác minh kết quả thực tế. Tùy test, bằng chứng có thể là:

- Screenshot hoặc video màn hình.
- Log ứng dụng, audit log hoặc test runner.
- Request/response API đã loại bỏ dữ liệu nhạy cảm.
- Truy vấn hoặc bản ghi database được phép chia sẻ.
- File xuất, báo cáo hoặc artifact được tạo ra.
- Trace, correlation ID hoặc event timeline.
- Thông tin build, cấu hình, thiết bị và môi trường.
- Ghi chú quan sát của tester.

Mỗi bằng chứng cần có định danh và liên kết đến test case hoặc step. Không nên lưu screenshot và log vào thư mục không có cấu trúc rồi chỉ ghi “xem file đính kèm”.

Một quy ước ID có thể là:

~~~text
RUN-2026-042/AUTH-001/STEP-03/EV-01
RUN-2026-042/ORD-003/STEP-04/EV-02
~~~

Định dạng chỉ là ví dụ. Có thể dùng hệ thống test management hoặc kho artifact để tạo ID tự động. Báo cáo nên lưu đường dẫn, quyền truy cập, thời điểm tạo và checksum nếu cần bảo đảm tính toàn vẹn.

## 9. Đánh giá chất lượng bằng chứng

Bằng chứng không chỉ cần tồn tại; nó phải đủ liên quan và đủ mạnh để hỗ trợ kết luận.

Có thể đánh giá theo sáu tiêu chí:

1. **Liên quan:** bằng chứng trực tiếp hỗ trợ expected result hoặc actual result của test.
2. **Đầy đủ:** có đủ ngữ cảnh để hiểu điều kiện, thao tác và kết quả.
3. **Truy vết:** gắn được với Run ID, Test Case ID, step, build và môi trường.
4. **Toàn vẹn:** có thể xác định nguồn và phát hiện việc bị thay đổi ngoài kiểm soát.
5. **Tái lập:** có đủ thông tin để người khác lặp lại thao tác hoặc truy vấn.
6. **An toàn:** không lộ credential, dữ liệu cá nhân hoặc thông tin không cần thiết.

Ví dụ, screenshot hiển thị thông báo “Đơn hàng đã tạo” là bằng chứng về thông báo trên giao diện. Nó chưa đủ để chứng minh bản ghi đã được lưu bền vững, sự kiện đã được gửi đến hệ thống kế toán hoặc thanh toán đã được ghi nhận. Muốn chứng minh các kết quả đó, cần thêm bằng chứng từ API, database hoặc hệ thống phụ thuộc phù hợp.

Tương tự, log có dòng “request successful” không chứng minh mọi quy tắc nghiệp vụ đều đúng. Cần đối chiếu với expected result cụ thể.

## 10. Giới hạn của bằng chứng và phạm vi kết luận

Mọi bằng chứng đều có giới hạn. Báo cáo cần nêu điều gì có thể kết luận và điều gì không thể suy ra từ dữ liệu thu thập được.

| Loại bằng chứng | Có thể hỗ trợ kết luận | Không tự chứng minh |
|---|---|---|
| Screenshot UI | Thành phần hiển thị tại thời điểm chụp | Trạng thái backend hoặc dữ liệu đã commit |
| Video thao tác | Trình tự thao tác và phản hồi nhìn thấy | Toàn bộ nhánh xử lý bên trong hệ thống |
| API response | Phản hồi của endpoint với request cụ thể | Tính đúng đắn của mọi dịch vụ downstream |
| Application log | Sự kiện được ghi bởi ứng dụng | Những sự kiện không được log hoặc bị mất log |
| Database query | Trạng thái dữ liệu tại thời điểm truy vấn | Lịch sử đầy đủ nếu không có audit trail |
| Tester observation | Hành vi được quan sát trong điều kiện đã nêu | Hành vi trên mọi thiết bị, tài khoản và thời điểm |
| Report tổng hợp | Phân bố trạng thái của các case đã ghi nhận | Phần test chưa chạy hoặc ngoài phạm vi |

Các giới hạn thường gặp:

- **Giới hạn thời gian:** test chỉ chạy trong một cửa sổ ngắn, chưa kiểm tra tải dài hoặc hành vi theo thời gian.
- **Giới hạn môi trường:** chỉ chạy trên một browser, thiết bị, hệ điều hành hoặc cấu hình.
- **Giới hạn dữ liệu:** dataset nhỏ hoặc không đại diện đủ trường hợp biên.
- **Giới hạn quyền:** chỉ dùng một số role hoặc tenant, chưa kiểm tra đầy đủ ma trận phân quyền.
- **Giới hạn quan sát:** không có log, trace hoặc quyền truy vấn cần thiết để xác minh backend.
- **Giới hạn lấy mẫu:** chỉ kiểm tra một tập con của dữ liệu hoặc luồng.
- **Giới hạn thao tác thủ công:** có thể có khác biệt giữa tester, ghi chú thiếu hoặc bước thực hiện không hoàn toàn đồng nhất.
- **Giới hạn phụ thuộc ngoài:** sandbox, email gateway, payment provider hoặc hệ thống tích hợp có thể hoạt động khác production.

Không dùng ngôn ngữ tuyệt đối như “đã chứng minh hệ thống không có lỗi” hoặc “mọi chức năng hoạt động đúng” nếu phạm vi và bằng chứng không hỗ trợ kết luận đó. Nên viết: “Các test case trong phạm vi đã thực hiện đạt trên build và môi trường được ghi nhận; các mục chưa chạy được liệt kê riêng.”

## 11. Phân biệt kết quả quan sát, suy luận và giả định

Báo cáo tốt phân biệt ba lớp thông tin:

- **Quan sát:** điều tester trực tiếp thấy hoặc hệ thống ghi nhận, ví dụ API trả HTTP 500, màn hình hiển thị mã lỗi.
- **Suy luận:** giải thích có căn cứ từ một hoặc nhiều quan sát, ví dụ lỗi có khả năng liên quan đến service thanh toán vì trace dừng ở lời gọi đó.
- **Giả định:** điều chưa được xác minh, ví dụ sandbox có thể đã bảo trì hoặc dữ liệu đầu vào có thể không hợp lệ.

Ví dụ ghi nhận:

| Loại | Nội dung |
|---|---|
| Quan sát | Khi gửi yêu cầu tạo đơn với mã giảm giá hợp lệ, API trả 500 và không có mã đơn trong response. |
| Bằng chứng | Request/response ID EV-ORD-04, trace ID TRACE-9281, log cùng timestamp. |
| Suy luận | Lỗi có thể xảy ra trong bước áp dụng chiết khấu; cần xác minh service pricing. |
| Giả định cần kiểm tra | Dữ liệu campaign đã được seed đúng version. |

Không ghi suy luận như sự thật đã xác nhận. Nếu nguyên nhân gốc chưa rõ, defect nên được ghi theo hành vi quan sát và điều kiện tái hiện; root cause sẽ được cập nhật sau điều tra.

## 12. Ghi nhận defect và liên kết với phần chưa kiểm tra

Khi test FAIL, tạo hoặc liên kết defect với test case và bằng chứng. Khi test BLOCKED hoặc NOT RUN, có thể cần issue riêng cho nguyên nhân môi trường, dữ liệu hoặc quyền truy cập, dù chưa có defect sản phẩm.

Thông tin defect tối thiểu:

- Defect ID và tiêu đề.
- Build, môi trường và cấu hình.
- Test Case ID, step và dữ liệu đầu vào.
- Expected result và actual result.
- Các bước tái hiện.
- Tần suất tái hiện nếu đã kiểm tra.
- Evidence ID, log hoặc trace.
- Mức độ ảnh hưởng và priority theo quy trình.
- Trạng thái điều tra và owner.

Không tạo defect sản phẩm chỉ vì test bị chặn do môi trường không sẵn sàng. Hãy phân loại đúng loại issue. Một test có thể FAIL vì sản phẩm, BLOCKED vì dependency hoặc NOT RUN vì chưa có thời gian; ba trường hợp cần quy trình xử lý khác nhau.

Nếu một defect khiến nhiều test không thể tiếp tục, ghi quan hệ giữa defect và các test bị ảnh hưởng. Tránh tạo nhiều defect trùng nhau cho cùng một nguyên nhân đã biết, nhưng vẫn giữ kết quả từng test case để báo cáo phạm vi ảnh hưởng.

## 13. Tổng kết các giới hạn theo môi trường và cấu hình

Kết quả thủ công luôn gắn với điều kiện đã dùng. Báo cáo nên ghi:

- Environment ID và URL hoặc tên môi trường.
- Build number, commit hoặc release candidate.
- Browser và version, thiết bị, hệ điều hành.
- Locale, timezone và cấu hình ngôn ngữ.
- Tài khoản, role và tenant sử dụng.
- Dataset ID, version và seed revision.
- Feature flag hoặc cấu hình quan trọng.
- Dependency ngoài và trạng thái sandbox.
- Ngày giờ thực thi và timezone.
- Người thực hiện và người review nếu có.

Nếu chỉ chạy Chrome trên desktop, không kết luận giao diện hoạt động giống nhau trên Safari hoặc thiết bị di động. Nếu chỉ dùng role Admin, không suy ra role Viewer có quyền đúng. Nếu dùng dữ liệu tổng hợp nhỏ, không suy ra hệ thống chịu được khối lượng production.

Khi môi trường thay đổi trong đợt chạy, chia kết quả theo cấu hình hoặc build. Không gộp test từ hai build khác nhau thành một kết quả duy nhất mà không nêu rõ.

## 14. Đánh giá phần chưa chạy và rủi ro còn lại

Danh sách chưa chạy là đầu vào để quyết định bước tiếp theo. Với từng mục, cần ghi:

- Test Case ID hoặc requirement liên quan.
- Trạng thái BLOCKED hoặc NOT RUN.
- Lý do cụ thể.
- Mức độ rủi ro hoặc tác động nếu chưa kiểm tra.
- Điều kiện cần để chạy.
- Owner và thời hạn dự kiến.
- Quyết định tạm thời: chạy bổ sung, chấp nhận rủi ro, loại khỏi scope hoặc chờ dependency.

Có thể phân nhóm theo mức độ ưu tiên:

| Ưu tiên | Ví dụ | Cách xử lý |
|---|---|---|
| Cao | Luồng thanh toán hoặc phân quyền quan trọng chưa chạy | Cần giải quyết trước khi đưa ra quyết định phát hành |
| Trung bình | Một số biến thể dữ liệu hoặc browser chưa kiểm tra | Lên lịch chạy bổ sung và ghi rủi ro |
| Thấp | Case ít sử dụng, đã có test thay thế được phê duyệt | Ghi căn cứ và theo dõi trong chu kỳ sau |

Mức ưu tiên cần dựa trên risk assessment của dự án, không chỉ dựa vào số lượng test. Một test duy nhất cho luồng thanh toán quan trọng có thể có tác động lớn hơn nhiều test giao diện ít rủi ro.

Nếu người có thẩm quyền chấp nhận rủi ro chưa kiểm tra, lưu người phê duyệt, thời điểm, phạm vi, lý do và điều kiện xem xét lại. Chấp nhận rủi ro không biến test NOT RUN thành PASS.

## 15. Ví dụ báo cáo một đợt kiểm thử chưa hoàn tất

Giả sử một đợt manual regression có 100 test case trong kế hoạch. Bốn case được phê duyệt loại khỏi phạm vi vì feature chưa nằm trong release. Trong 96 case còn lại, 88 case đã bắt đầu; trong đó 82 case hoàn tất gồm 74 PASS và 8 FAIL, còn 6 case BLOCKED. Có 14 case NOT RUN.

Báo cáo tóm tắt:

| Chỉ số | Số lượng |
|---|---:|
| Planned cases | 100 |
| Approved NOT APPLICABLE | 4 |
| In-scope cases | 96 |
| PASS | 74 |
| FAIL | 8 |
| BLOCKED | 6 |
| NOT RUN | 14 |
| Started cases | 88 |
| Completed cases | 82 |

Trong ví dụ này, 6 case BLOCKED đã bắt đầu thao tác nhưng không thể hoàn tất; 14 case NOT RUN chưa bắt đầu. Do đó:

- Execution start rate = 88/96 = 91,7%.
- Completion rate = 82/96 = 85,4%.
- Pass rate trong các case hoàn tất = 74/82 = 90,2%.

Ví dụ kết luận phù hợp:

> Đợt manual regression đã hoàn tất 82/96 test case trong phạm vi. Có 74 PASS và 8 FAIL; 6 case bị BLOCKED do sandbox thanh toán không ổn định, 14 case chưa bắt đầu do giới hạn thời gian. Các lỗi tạo đơn và áp dụng chiết khấu đã được liên kết với defect tương ứng. Bằng chứng hiện có gồm screenshot giao diện, request/response đã che dữ liệu nhạy cảm và trace của các luồng lỗi. Đợt chạy chỉ sử dụng build RC-12 trên môi trường integration, browser Chrome và dataset orders-v4.2. Chưa có bằng chứng cho các luồng thanh toán bị chặn, browser khác và ma trận role đầy đủ. Cần xử lý các defect mức cao và hoàn tất test thanh toán trước khi kết luận về mức sẵn sàng phát hành.

Kết luận này nói rõ những gì đã biết và chưa biết. Nó không dùng pass rate để đại diện cho toàn bộ chất lượng sản phẩm.

## 16. Mẫu báo cáo tổng kết manual execution

Có thể dùng mẫu sau để chuẩn hóa báo cáo:

~~~markdown
# Manual test execution summary

## 1. Run information
- Run ID:
- Test cycle:
- Tester / reviewer:
- Start time:
- End time:
- Build / commit:
- Environment ID:
- Dataset ID / version:

## 2. Scope
- Requirements / features:
- Test suites:
- Planned test cases:
- Approved exclusions:
- In-scope test cases:
- Devices / browsers / roles:
- Scope changes and approvals:

## 3. Execution summary
| Status | Count | Notes |
|---|---:|---|
| PASS | | |
| FAIL | | |
| BLOCKED | | |
| NOT RUN | | |
| NOT APPLICABLE | | |

- Started cases:
- Completed cases:
- Execution start rate:
- Completion rate:
- Pass rate among completed cases:

## 4. Not run / blocked
| Test Case ID | Status | Reason | Last completed step | Owner / next action |
|---|---|---|---|---|

## 5. Defects
| Defect ID | Test Case ID | Severity / priority | Status | Evidence |
|---|---|---|---|---|

## 6. Evidence
| Evidence ID | Test Case / Step | Type | Location | Limitation |
|---|---|---|---|---|

## 7. Limitations and residual risks
- Environment / configuration limits:
- Data and role coverage limits:
- Dependencies unavailable:
- Observability or evidence gaps:
- Time and sampling limits:
- Risks requiring acceptance:

## 8. Conclusion
- What was verified:
- What was not verified:
- Release or follow-up recommendation:
- Decision owner:
- Approval / risk acceptance reference:
~~~

Mẫu cần được điều chỉnh theo hệ thống quản lý test của nhóm. Nếu hệ thống đã lưu kết quả và evidence, báo cáo có thể liên kết đến bản ghi thay vì sao chép dữ liệu. Điều quan trọng là liên kết phải tồn tại, có quyền truy cập và giữ được lịch sử.

## 17. Review báo cáo trước khi phát hành

Trước khi gửi báo cáo cho người ra quyết định, reviewer cần kiểm tra:

- Tổng số test có khớp với danh sách trong phạm vi không.
- Các trạng thái có loại trừ lẫn nhau và có định nghĩa nhất quán không.
- NOT APPLICABLE có lý do và phê duyệt không.
- BLOCKED và NOT RUN có nguyên nhân, owner và bước tiếp theo không.
- Defect có liên kết đúng test case và bằng chứng không.
- Evidence có thể mở, có ngữ cảnh và không chứa dữ liệu nhạy cảm không.
- Build, môi trường, dataset và thời điểm có được ghi chính xác không.
- Các tỷ lệ có mẫu số và định nghĩa rõ ràng không.
- Kết luận có vượt quá phạm vi bằng chứng không.
- Rủi ro còn lại có người quyết định và thời hạn xử lý không.

Nếu có khác biệt giữa test management tool và báo cáo tổng hợp, cần đối chiếu nguồn dữ liệu và ghi nhận cách xử lý. Không sửa số liệu thủ công để khớp với kỳ vọng; cập nhật nguồn gốc hoặc giải thích sai khác.

## 18. Truy vết và lưu trữ lịch sử

Một báo cáo cần có thể được tìm lại khi điều tra defect, so sánh build hoặc đánh giá xu hướng chất lượng. Nên lưu:

- Run ID và test cycle.
- Phiên bản test plan và test case.
- Build, commit và release candidate.
- Environment ID và cấu hình.
- Dataset ID, version và seed revision.
- Trạng thái từng test case và test step.
- Evidence ID, location và checksum khi cần.
- Defect ID và trạng thái xử lý.
- Người thực hiện, reviewer và quyết định chấp nhận rủi ro.
- Thời điểm và timezone.

Khi chạy lại một test sau khi sửa defect, tạo attempt hoặc Run ID mới và liên kết với lần chạy trước. Không ghi đè kết quả FAIL cũ thành PASS; lịch sử cần cho thấy lần chạy ban đầu thất bại và lần xác minh sau đạt hay chưa.

Nếu test case hoặc requirement thay đổi sau đợt chạy, giữ phiên bản đã dùng tại thời điểm thực thi. Điều này giúp người đọc hiểu kết quả lịch sử dựa trên expected result nào.

## 19. Nguyên tắc đưa ra kết luận

Kết luận nên trả lời ba câu hỏi:

1. Phần nào đã được kiểm tra và kết quả ra sao?
2. Phần nào chưa được kiểm tra hoặc chưa có kết luận?
3. Những giới hạn và rủi ro còn lại ảnh hưởng thế nào đến quyết định tiếp theo?

Có thể dùng các cách diễn đạt có giới hạn:

- “Các test case được liệt kê đã PASS trên build và môi trường ghi nhận.”
- “Các luồng thanh toán chưa có kết luận vì sandbox bị BLOCKED.”
- “Bằng chứng screenshot xác nhận trạng thái giao diện tại thời điểm thực hiện; chưa xác minh được tính bền vững của dữ liệu backend.”
- “Ma trận quyền mới được kiểm tra với role Admin và Operator; role Viewer chưa chạy.”
- “Kết quả hiện tại hỗ trợ tiếp tục kiểm thử, nhưng chưa đủ bằng chứng cho kết luận về toàn bộ phạm vi release.”

Tránh dùng từ “hoàn tất” nếu còn test trong phạm vi chưa chạy, trừ khi báo cáo ghi rõ phần nào được phê duyệt loại trừ và tiêu chí hoàn tất cho phép. Trạng thái hoàn tất của một đợt kiểm thử cần dựa trên exit criteria đã thống nhất, không dựa riêng vào số PASS.

## 20. Duy trì chất lượng báo cáo qua các đợt kiểm thử

Nhóm nên dùng cùng định nghĩa trạng thái, quy tắc tính tỷ lệ và cấu trúc evidence giữa các test cycle để có thể so sánh lịch sử.

Các chỉ số hữu ích:

- Tỷ lệ test bắt đầu và tỷ lệ test hoàn tất.
- Tỷ lệ PASS trong số test hoàn tất.
- Số và tỷ lệ BLOCKED theo nguyên nhân.
- Số NOT RUN theo lý do và mức rủi ro.
- Tỷ lệ test có evidence liên kết hợp lệ.
- Tỷ lệ defect có bước tái hiện và bằng chứng đầy đủ.
- Số lần báo cáo phải sửa do sai phạm vi hoặc sai số liệu.
- Thời gian từ lúc phát hiện blocker đến khi test được tiếp tục.
- Số rủi ro chưa kiểm tra được chấp nhận và thời gian còn hiệu lực.

Định kỳ xem xét các lý do BLOCKED và NOT RUN lặp lại. Nếu nhiều test bị chặn do cùng một môi trường hoặc thiếu dữ liệu, cần giải quyết nguyên nhân vận hành. Nếu báo cáo thường thiếu evidence backend, cần bổ sung quyền truy cập hoặc logging phù hợp ngay từ khâu chuẩn bị.

Một báo cáo chất lượng không phải báo cáo có tỷ lệ PASS cao nhất; đó là báo cáo phản ánh đúng những gì đã thực hiện và giúp nhóm ra quyết định có căn cứ. Cần duy trì chuỗi truy vết từ **phạm vi dự kiến → test case/step → trạng thái thực thi → bằng chứng → defect hoặc blocker → phần chưa kiểm tra → rủi ro còn lại → quyết định tiếp theo**. Khi chuỗi này rõ ràng, kết quả manual execution có thể được kiểm tra lại, so sánh và sử dụng một cách đáng tin cậy.

