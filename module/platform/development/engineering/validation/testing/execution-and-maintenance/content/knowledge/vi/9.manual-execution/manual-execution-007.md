# Giữ khả năng bàn giao khi nhiều người thực thi cùng bộ test

Khi nhiều tester cùng thực thi một bộ test, chất lượng kết quả phụ thuộc vào cách nhóm chia việc, ghi nhận trạng thái và chuyển giao phần việc đang dở. Một người có thể hoàn thành một nhóm test, phát hiện defect hoặc phải dừng giữa chừng khi hết ca. Người tiếp nhận cần biết chính xác test nào đã chạy, điều kiện nào đã được dùng, bước nào đã hoàn tất, bằng chứng nằm ở đâu và hành động tiếp theo có an toàn hay không.

Bàn giao tốt giữ cho công việc tiếp tục mà không làm mất lịch sử thực thi. Mỗi lần chạy phải có người chịu trách nhiệm, trạng thái rõ ràng và liên kết đến build, môi trường, dữ liệu, bằng chứng cùng defect liên quan. Khi có thay đổi người thực hiện, nhóm cập nhật quyền sở hữu và ghi lại điểm dừng; không xóa hoặc viết lại kết quả của lần chạy trước.

Trong dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, thực thi thủ công là một hoạt động có điều phối. Bộ test chỉ tạo ra bằng chứng đáng tin cậy khi nhiều người dùng cùng một phiên bản test case, hiểu cùng tiêu chí Pass/Fail, không ghi đè trạng thái của nhau và có thể tiếp tục một test đang dở mà không lặp lại thao tác gây tác động ngoài ý muốn.

## 1. Vì sao cần thiết kế khả năng bàn giao?

Một đợt kiểm thử có thể kéo dài qua nhiều ngày, nhiều múi giờ hoặc nhiều ca làm việc. Người thực thi có thể thay đổi do lịch trực, khối lượng công việc, chuyên môn hoặc tình trạng môi trường. Nếu kết quả chỉ nằm trong ghi chú cá nhân hoặc tin nhắn rời rạc, người tiếp nhận phải tự dựng lại bối cảnh.

Những rủi ro thường xuất hiện khi bàn giao không rõ:

- Hai tester cùng chạy một test, tạo kết quả trùng hoặc làm thay đổi cùng dữ liệu.
- Một test bị bỏ quên vì trạng thái chỉ được ghi trong file cá nhân.
- Người nhận lặp lại thao tác đã hoàn thành, gây tạo đơn hàng, gửi thông báo hoặc thay đổi dữ liệu lần nữa.
- Kết quả Pass không thể xác minh vì thiếu build, môi trường hoặc bằng chứng.
- Người nhận hiểu nhầm Blocked thành Fail, hoặc coi một test đang chạy là chưa bắt đầu.
- Defect được báo cáo nhiều lần vì không liên kết với test execution đã có.
- Một thay đổi cấu hình giữa hai ca khiến kết quả không còn so sánh được.
- Tài nguyên hoặc dữ liệu dùng chung bị bỏ lại sau khi người thực hiện rời ca.

Mục tiêu không chỉ là chuyển danh sách test cho người khác. Mục tiêu là chuyển cả trạng thái công việc, bối cảnh thực thi, bằng chứng, rủi ro và trách nhiệm tiếp tục.

## 2. Phân biệt test case, test execution và test run

Nhóm cần phân biệt ba đối tượng để giữ lịch sử chính xác:

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Test case | Định nghĩa kịch bản, tiền điều kiện, bước và kết quả mong đợi | Kiểm tra người mua không thể thanh toán đơn đã hủy |
| Test execution | Một lần một người thực hiện test case trên một điều kiện cụ thể | Tester A chạy TC-PAY-014 trên build 2.8.1 ở staging |
| Test run | Tập hợp các execution thuộc một đợt, build hoặc mục tiêu kiểm thử | Regression run trước khi phát hành 2.8.1 |

Một test case có thể được thực hiện nhiều lần trong cùng hoặc khác test run. Mỗi lần thực hiện cần một execution record riêng, có người thực hiện, thời điểm, môi trường, kết quả và bằng chứng.

Không sửa định nghĩa test case để ghi đè kết quả của lần chạy. Cũng không thay kết quả Fail cũ thành Pass sau khi defect được sửa. Hãy tạo execution mới cho lần retest và giữ liên kết tới lần Fail ban đầu. Nhờ vậy, nhóm biết được test đã thất bại ở build nào, được sửa khi nào và lần xác minh sau cho kết quả gì.

## 3. Dùng một nguồn dữ liệu thực thi chung

Tất cả tester cần cập nhật cùng một nguồn dữ liệu có thể truy cập và có lịch sử thay đổi. Nguồn đó có thể là test management system, công cụ quản lý công việc hoặc một bảng thực thi được kiểm soát.

Nguồn dữ liệu chuẩn nên lưu:

- Test run ID và mục tiêu của đợt kiểm thử.
- Phiên bản bộ test hoặc revision của test case.
- Build, commit hoặc phiên bản ứng dụng.
- Môi trường và cấu hình thực thi.
- Người được giao, người thực hiện và thời điểm cập nhật.
- Trạng thái hiện tại và kết quả từng lần thực thi.
- Liên kết bằng chứng và defect.
- Ghi chú bàn giao, người tiếp nhận và thời điểm xác nhận.

Không tạo nhiều bản sao offline rồi đồng bộ thủ công vào cuối ngày. Nếu phải dùng bảng tính, hãy đặt một bản dùng chung có quyền truy cập và lịch sử sửa đổi, quy định cột bắt buộc và một quy tắc cập nhật. Người thực thi cần đồng bộ trạng thái ngay sau khi hoàn tất hoặc dừng một test.

Một nguồn dữ liệu chung giúp nhóm nhìn thấy tiến độ thực tế, phát hiện test bị bỏ quên và xác định ai đang sở hữu một execution. Tin nhắn hoặc cuộc họp có thể thông báo thay đổi, nhưng trạng thái chính thức vẫn phải nằm trong nguồn dữ liệu này.

## 4. Phân vai trong đợt kiểm thử

Ngay cả nhóm nhỏ cũng cần xác định ai điều phối, ai thực thi và ai xử lý các phụ thuộc. Một người có thể đảm nhiệm nhiều vai trò, nhưng trách nhiệm phải rõ.

| Vai trò | Trách nhiệm chính |
|---|---|
| Test lead | Xác định phạm vi, tiêu chí hoàn tất, mức ưu tiên và quyết định điều chỉnh kế hoạch |
| Test coordinator | Chia test, quản lý quyền sở hữu, lịch môi trường và tiến độ |
| Tester/executor | Thực hiện test, ghi actual result, lưu bằng chứng và cập nhật trạng thái |
| Defect triage owner | Xác nhận, phân loại, gán owner và theo dõi defect |
| Environment/data owner | Duy trì môi trường, tài khoản, dữ liệu và xử lý sự cố phụ thuộc |
| Incoming tester | Xác nhận nhận việc, kiểm tra bối cảnh và tiếp tục từ điểm dừng |

Test lead chịu trách nhiệm về phạm vi và quyết định; coordinator duy trì bức tranh phân công; executor chịu trách nhiệm về tính trung thực của bản ghi thực thi. Người tiếp nhận không mặc nhiên chịu trách nhiệm cho các thao tác trước đó cho đến khi họ kiểm tra và chấp nhận bàn giao.

## 5. Chia bộ test thành các phần việc có thể bàn giao

Không nên chia test chỉ bằng cách cắt danh sách thành các đoạn có số lượng bằng nhau. Một phần việc có thể có nhiều phụ thuộc, dữ liệu dùng chung hoặc thao tác rủi ro. Chia việc cần xét:

- **Phạm vi chức năng:** nhóm test theo module, luồng nghiệp vụ hoặc loại kiểm thử.
- **Mức rủi ro:** ưu tiên luồng quan trọng, khu vực thay đổi nhiều hoặc có lịch sử lỗi.
- **Phụ thuộc:** xác định test nào cần dữ liệu hoặc trạng thái do test khác tạo.
- **Tính độc lập:** nhóm các test có thể chạy mà không tranh chấp tài khoản hoặc dữ liệu.
- **Năng lực:** cân nhắc quyền truy cập, kiến thức nghiệp vụ và kinh nghiệm cần thiết.
- **Thời lượng:** tránh giao một nhóm quá lớn không thể hoàn tất trong một ca.
- **Khả năng bàn giao:** ưu tiên phần việc có điểm dừng rõ, bằng chứng độc lập và ít trạng thái trung gian khó khôi phục.

Ví dụ, nhóm có thể giao luồng đăng nhập và quyền truy cập cho tester A, luồng tạo đơn cho tester B, và luồng thanh toán cho tester C. Nếu test thanh toán phụ thuộc đơn do tester B tạo, cần chỉ rõ fixture dữ liệu hoặc ID đơn được cấp. Không yêu cầu tester C tự đoán dữ liệu đầu vào từ ghi chú của B.

Mỗi phần việc cần có phạm vi bao gồm, phạm vi loại trừ, số lượng test, mức ưu tiên, phụ thuộc, người sở hữu và thời điểm dự kiến bàn giao.

## 6. Quyền sở hữu execution và cơ chế nhận việc

Mỗi execution đang chạy cần có một owner duy nhất tại một thời điểm. Người khác có thể xem, hỗ trợ hoặc rà soát, nhưng không nên cùng cập nhật trạng thái thực thi nếu chưa thống nhất quyền sở hữu.

Một quy trình nhận việc đơn giản:

1. Tester chọn execution ở trạng thái chưa được giao hoặc sẵn sàng.
2. Tester nhận quyền sở hữu trong nguồn dữ liệu chung.
3. Hệ thống hoặc coordinator ghi owner, thời điểm nhận và thời hạn dự kiến.
4. Tester kiểm tra test case revision, build, môi trường và dữ liệu được cấp.
5. Khi bắt đầu thao tác, chuyển trạng thái sang In Progress.
6. Khi hoàn tất hoặc dừng, cập nhật kết quả và ghi chú trước khi nhả quyền hoặc bàn giao.

Nếu công cụ hỗ trợ claim/lock, hãy dùng chức năng đó. Nếu không, dùng trường owner và timestamp trong bảng chung, đồng thời quy định coordinator giải quyết trường hợp hai người cùng nhận một test.

Quyền sở hữu không nên tồn tại vô thời hạn. Execution bị bỏ dở cần có trạng thái stale hoặc cờ cần xác nhận sau một khoảng thời gian do nhóm quy định. Coordinator liên hệ owner hoặc thu hồi assignment theo quy tắc đã thống nhất; không tự động xóa lịch sử hay đánh dấu Pass.

## 7. Chuẩn hóa trạng thái thực thi

Trạng thái cần có ý nghĩa thống nhất để mọi tester và người đọc báo cáo hiểu giống nhau.

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Not Run | Chưa có lần thực thi trong run hiện tại | Chờ phân công hoặc nhận việc |
| Assigned | Đã có owner nhưng chưa bắt đầu thao tác | Xác nhận điều kiện và bắt đầu |
| In Progress | Tester đang thực hiện hoặc đang điều tra kết quả của test | Tiếp tục hoặc bàn giao có ghi nhận |
| Pass | Tất cả bước và tiêu chí mong đợi đã đạt | Lưu bằng chứng và đóng execution |
| Fail | Hành vi thực tế không đáp ứng tiêu chí, có bằng chứng đủ để ghi nhận | Tạo hoặc liên kết defect |
| Blocked | Không thể tiếp tục do phụ thuộc, môi trường, quyền hoặc dữ liệu | Ghi nguyên nhân, owner xử lý và điều kiện mở khóa |
| Not Applicable | Test không áp dụng trong phạm vi hoặc cấu hình đã xác định | Ghi lý do và người chấp thuận |

Một số công cụ có trạng thái Ready for Retest hoặc Retest. Nếu dùng, cần phân biệt trạng thái workflow của test case với kết quả của một execution cụ thể. Kết quả Fail cũ vẫn phải được giữ lại.

Không dùng Pass để biểu thị “đã xem qua”, “đã chạy một phần” hoặc “không thấy lỗi ngay”. Không dùng Blocked khi test đã chạy đầy đủ và phát hiện hành vi sai. Nếu không thể phân biệt nguyên nhân môi trường với lỗi sản phẩm, ghi nhận dữ kiện và để triage xác minh thay vì tự chọn một trạng thái thuận tiện.

## 8. Thông tin tối thiểu trong execution record

Một bản ghi thực thi đủ để bàn giao phải cho người khác biết điều gì đã xảy ra mà không cần dựa vào trí nhớ của người chạy.

| Trường | Nội dung cần ghi |
|---|---|
| Run ID | Đợt kiểm thử chứa execution |
| Test case ID/revision | Kịch bản và phiên bản nội dung đã dùng |
| Execution/attempt ID | Định danh duy nhất cho lần chạy |
| Owner | Người chịu trách nhiệm hiện tại |
| Build/version | Phiên bản ứng dụng được kiểm tra |
| Environment | Local, integration, staging hoặc môi trường được duyệt |
| Configuration | Browser, thiết bị, locale, feature flag và cấu hình liên quan |
| Start/end time | Thời điểm bắt đầu, kết thúc hoặc tạm dừng |
| Status | Trạng thái hiện tại |
| Actual result | Điều đã quan sát ở từng bước quan trọng |
| Evidence | Link tới ảnh, log, video hoặc dữ liệu đã làm sạch |
| Defect reference | ID defect nếu có |
| Handover note | Điểm dừng, trạng thái dữ liệu và bước kế tiếp |

Không ghi mật khẩu, token, cookie hoặc dữ liệu cá nhân không cần thiết vào execution record. Dùng account alias, resource ID và secret reference theo chính sách để người tiếp nhận tìm được tài nguyên mà không phải chia sẻ credential.

## 9. Kiểm tra điều kiện trước khi bắt đầu

Trước khi thực thi, tester cần xác nhận rằng họ đang chạy đúng bộ test và đúng phiên bản hệ thống. Nếu hai tester dùng các build hoặc cấu hình khác nhau mà không ghi nhận, kết quả không thể gộp một cách đáng tin cậy.

Checklist readiness gồm:

- Test run và phạm vi đã được phê duyệt.
- Test case revision đúng với kế hoạch.
- Build hoặc release candidate đúng.
- Môi trường reachable và có trạng thái sẵn sàng.
- Browser, thiết bị và cấu hình cần thiết đã xác định.
- Tài khoản có vai trò đúng và còn hiệu lực.
- Dữ liệu test được cấp, còn hợp lệ và không xung đột.
- Phụ thuộc hoặc test prerequisite đã hoàn tất.
- Tiêu chí Pass/Fail và cách thu thập bằng chứng đã rõ.
- Tester có quyền truy cập nguồn dữ liệu và defect tracker.

Nếu một điều kiện không đạt, ghi Blocked hoặc báo coordinator theo quy tắc. Không tự đổi build, endpoint hoặc tài khoản giữa chừng mà không cập nhật run metadata.

## 10. Điều phối môi trường và dữ liệu dùng chung

Nhiều tester có thể cùng dùng một staging environment, thiết bị, tài khoản hoặc bộ dữ liệu. Chia sẻ môi trường không có nghĩa mọi trạng thái bên trong đều an toàn để dùng chung.

Các nguồn xung đột thường gặp:

- Hai người sửa cùng một hồ sơ khách hàng.
- Một tester xóa đơn mà tester khác đang dùng để kiểm tra hoàn tiền.
- Nhiều test dùng chung một tài khoản khiến phiên đăng nhập bị thay thế.
- Test tải lớn làm môi trường chậm, ảnh hưởng kết quả của test khác.
- Một lần deploy hoặc reset dữ liệu diễn ra khi test khác chưa hoàn tất.
- Một người thay đổi feature flag hoặc cấu hình trong lúc người khác đang chạy.

Biện pháp điều phối:

1. Đặt lịch sử dụng cho tài nguyên độc quyền như thiết bị, tài khoản đặc biệt hoặc môi trường cần reset.
2. Cấp account alias và dataset riêng theo tester hoặc execution khi test có thao tác ghi.
3. Dùng namespace hoặc prefix gắn với run ID và tester ID.
4. Ghi rõ test nào được phép thay đổi dữ liệu dùng chung.
5. Thông báo và ghi nhận trước khi deploy, reset hoặc thay đổi cấu hình môi trường.
6. Tránh chạy đồng thời các test có tác động xung đột lên cùng một tài nguyên.
7. Xác nhận trạng thái dữ liệu trước khi bàn giao một execution đang dở.

Nếu cần dùng chung một tài khoản, phải có lịch hoặc khóa sở hữu rõ ràng. Không chia sẻ password qua ghi chú bàn giao; dùng cơ chế cấp quyền của tổ chức và account alias.

## 11. Thực thi test theo cùng một quy trình

Mỗi tester nên theo cùng một quy trình để kết quả có thể so sánh và tiếp tục bởi người khác.

**Bước 1 - Mở execution:** xác nhận test ID, revision, run, build và owner.

**Bước 2 - Kiểm tra precondition:** xác minh môi trường, quyền, dữ liệu và trạng thái đầu vào.

**Bước 3 - Thực hiện từng bước:** theo đúng thứ tự trong test case; không bỏ qua bước vì cho rằng kết quả đã rõ.

**Bước 4 - Ghi actual result:** ghi điều quan sát được, gồm thông báo, trạng thái, giá trị hoặc hành vi. Không chỉ ghi “OK” nếu người khác cần kiểm chứng.

**Bước 5 - Thu thập bằng chứng:** lưu bằng chứng tại bước quan trọng hoặc khi có sai lệch. Gắn link vào execution record.

**Bước 6 - Đánh giá kết quả:** so sánh actual với expected result và tiêu chí Pass/Fail.

**Bước 7 - Ghi defect hoặc block:** nếu có lỗi, tạo/liên kết defect; nếu không thể tiếp tục, ghi rõ phụ thuộc đang chặn.

**Bước 8 - Dọn trạng thái:** xóa dữ liệu tạm hoặc ghi lại dữ liệu cần giữ cho bước tiếp theo.

**Bước 9 - Cập nhật trạng thái:** lưu kết quả, thời gian, owner và ghi chú trước khi chuyển sang test khác.

Nếu phải thay đổi bước test vì ứng dụng đã thay đổi hoặc test case không còn phù hợp, ghi nhận deviation và xin quyết định theo quy trình của test lead. Không âm thầm sửa expected result trong lúc thực thi.

## 12. Thu thập bằng chứng để người khác xác minh

Bằng chứng cần trả lời được ba câu hỏi: test đã chạy trên điều kiện nào, hành vi thực tế là gì, và vì sao kết luận Pass/Fail/Blocked là hợp lý.

Tùy loại test, bằng chứng có thể gồm:

- Screenshot thể hiện màn hình, trạng thái và thông báo.
- Video ngắn cho luồng nhiều bước hoặc lỗi khó tái hiện.
- Log ứng dụng hoặc browser console có timestamp.
- Request/response đã loại bỏ token và dữ liệu nhạy cảm.
- Record ID hoặc truy vấn kiểm tra trạng thái dữ liệu.
- Kết quả thiết bị, browser version hoặc thông tin môi trường.
- Liên kết tới defect và trao đổi triage có quyết định.

Bằng chứng nên được gắn với test case ID, execution ID, step và thời điểm. Một quy tắc đặt tên có thể là:

~~~text
RUN-241_TC-PAY-014_ATTEMPT-02_STEP-05_2026-12-11T0930Z.png
~~~

Tên ví dụ chỉ minh họa. Nhóm có thể dùng quy ước khác, miễn là liên kết được với run và execution. Không lưu ảnh chứa thông tin cá nhân, token hoặc dữ liệu khách hàng thật nếu chưa được phép. Trước khi chia sẻ, hãy che dữ liệu nhạy cảm và xác nhận người tiếp nhận có quyền truy cập.

Không chỉ lưu file vào máy cá nhân. Bằng chứng cần nằm trong kho chung hoặc hệ thống quản lý test, có quyền truy cập phù hợp và liên kết từ execution record.

## 13. Ghi nhận và bàn giao defect

Khi kết quả thực tế không đạt expected result, tester cần tạo defect hoặc liên kết với defect đã tồn tại. Defect nên chứa đủ thông tin để nhóm phát triển và tester khác có thể tái hiện.

Thông tin hữu ích gồm:

- Tiêu đề nêu hành vi sai và điều kiện xảy ra.
- Test case ID, execution ID và run ID.
- Build, môi trường, browser/thiết bị và cấu hình liên quan.
- Tiền điều kiện và dữ liệu test đã dùng.
- Các bước tái hiện chính xác.
- Expected result và actual result.
- Tần suất: luôn xảy ra, đôi lúc xảy ra hay chỉ xuất hiện một lần.
- Bằng chứng đã làm sạch.
- Mức độ ảnh hưởng và phạm vi chức năng.
- Liên kết tới defect tương tự hoặc defect đã mở.

Trước khi tạo defect mới, tìm kiếm defect hiện có theo triệu chứng, mã lỗi và khu vực chức năng. Nếu defect đã tồn tại, liên kết execution mới vào defect đó để tránh trùng lặp.

Không kết luận lỗi sản phẩm chỉ từ một lần timeout nếu chưa kiểm tra trạng thái môi trường và dịch vụ phụ thuộc. Ghi nhận dữ kiện, thời điểm, log và các bước đã thử; triage sẽ phân loại nguyên nhân. Nếu defect đang mở được chuyển giao giữa ca, ghi owner hiện tại, trạng thái xử lý và điều kiện retest.

## 14. Phân biệt Blocked, Fail và Not Applicable

Ba trạng thái này cần được sử dụng nhất quán:

- **Fail:** test đã thực hiện đủ điều kiện và quan sát được hành vi không đáp ứng expected result.
- **Blocked:** không thể hoàn thành test vì thiếu quyền, môi trường không sẵn sàng, dữ liệu không có hoặc phụ thuộc chưa hoàn tất.
- **Not Applicable:** test không thuộc phạm vi của build, cấu hình hoặc sản phẩm đang được kiểm tra; cần có lý do và người chấp thuận.

Một test bị Blocked cần có thông tin bổ sung:

| Trường | Nội dung |
|---|---|
| Block reason | Điều kiện cụ thể đang ngăn test tiếp tục |
| Dependency owner | Người/nhóm chịu trách nhiệm giải quyết |
| Impact | Test hoặc phạm vi nào bị ảnh hưởng |
| Next action | Việc cần làm để mở khóa |
| Expected update | Thời điểm dự kiến có thông tin tiếp theo |
| Safe state | Trạng thái dữ liệu/tài nguyên hiện tại |

Không để Blocked tồn tại mà không có owner hoặc hành động tiếp theo. Coordinator cần theo dõi các block ảnh hưởng tới phạm vi quan trọng và báo test lead khi có nguy cơ trễ mốc.

## 15. Nội dung của một gói bàn giao

Gói bàn giao là bản ghi ngắn gọn nhưng đủ để người khác tiếp tục mà không cần hỏi lại toàn bộ lịch sử. Gói này nên được cập nhật tại nguồn dữ liệu chung và có thể được gửi kèm trong thông báo chuyển ca.

Một gói bàn giao nên có:

1. **Nhận diện run:** run ID, mục tiêu, build, môi trường và revision test case.
2. **Phạm vi:** test đã hoàn tất, test đang chạy, test chưa bắt đầu và test bị block.
3. **Điểm dừng:** test ID, attempt, step cuối cùng đã hoàn thành và hành động tiếp theo.
4. **Kết quả quan sát:** actual result, expected result và điều còn chưa xác định.
5. **Bằng chứng:** link tới screenshot, log, video, record hoặc defect.
6. **Dữ liệu và tài nguyên:** account alias, data ID, namespace, trạng thái cleanup và tài nguyên đang được giữ.
7. **Rủi ro:** thao tác nào có side effect, có thể lặp lại hay phải kiểm tra trạng thái trước.
8. **Defect:** ID, mức độ, owner, trạng thái và điều kiện cần retest.
9. **Việc ưu tiên tiếp theo:** hành động, người nhận và thời điểm cần cập nhật.
10. **Xác nhận:** người bàn giao, người nhận và timestamp.

Gói bàn giao không cần sao chép toàn bộ test case hoặc log. Hãy liên kết tới nguồn dữ liệu chuẩn và chỉ tóm tắt những gì người tiếp nhận cần để hành động.

## 16. Quy trình bàn giao giữa hai tester

Một lần bàn giao có ba giai đoạn.

**Người bàn giao chuẩn bị**

- Dừng tại một điểm an toàn của test nếu có thể.
- Cập nhật trạng thái In Progress hoặc Blocked đúng với thực tế.
- Ghi step cuối đã hoàn thành và kết quả quan sát được.
- Lưu bằng chứng trước khi dữ liệu hoặc màn hình thay đổi.
- Ghi rõ trạng thái tài nguyên, dữ liệu và khả năng lặp lại thao tác.
- Liên kết defect và cập nhật việc đang chờ.
- Chỉ định người nhận hoặc nhóm tiếp nhận.

**Người tiếp nhận xác minh**

- Xác nhận quyền truy cập test case, execution, môi trường và bằng chứng.
- Kiểm tra build, cấu hình và account alias.
- Đọc actual result và step cuối đã hoàn thành.
- Kiểm tra trạng thái dữ liệu trước khi thực hiện lại thao tác có side effect.
- Xác nhận các defect và phụ thuộc đang mở.
- Chấp nhận quyền sở hữu hoặc báo thiếu thông tin cho coordinator.

**Hoàn tất bàn giao**

- Ghi người nhận và thời điểm tiếp nhận.
- Chuyển owner trong nguồn dữ liệu chung.
- Giữ nguyên lịch sử người thực hiện trước.
- Cập nhật trạng thái In Progress khi người mới tiếp tục.
- Ghi lại mọi khác biệt về môi trường hoặc dữ liệu trước khi chạy tiếp.

Một lời nhắn như “test còn dở, bạn làm tiếp nhé” không đủ để bàn giao. Người nhận phải biết chính xác điểm dừng và việc nào cần kiểm tra trước khi tiếp tục.

## 17. Xử lý test đang dở và thao tác không thể lặp an toàn

Không phải test nào cũng có thể tiếp tục bằng cách chạy lại từ bước đầu. Một số bước tạo giao dịch, gửi email, thay đổi quyền, xóa dữ liệu hoặc kích hoạt webhook. Lặp lại thao tác có thể gây side effect hoặc làm trạng thái không còn hợp lệ.

Khi dừng giữa chừng, hãy phân loại điểm dừng:

| Loại điểm dừng | Cách tiếp tục |
|---|---|
| Chưa tạo side effect | Có thể bắt đầu lại nếu precondition còn đúng |
| Đã tạo dữ liệu có thể nhận diện | Kiểm tra record ID và trạng thái trước khi tiếp tục |
| Đã gửi yêu cầu nhưng chưa rõ kết quả | Tra cứu trạng thái bằng correlation ID trước khi gửi lại |
| Đã thay đổi trạng thái nghiệp vụ | Ghi trạng thái hiện tại và xác định bước tiếp theo theo test case |
| Không thể khôi phục an toàn | Dừng, báo coordinator và xin môi trường/dữ liệu mới |

Người bàn giao phải ghi rõ thao tác cuối cùng đã gửi, phản hồi nhận được, correlation ID hoặc resource ID, và liệu thao tác có an toàn để lặp lại hay không. Nếu chưa biết request có thành công hay không, không gửi lại ngay chỉ để xem có lỗi nữa không. Tra cứu trạng thái trước để tránh tạo giao dịch trùng.

Nếu cần reset dữ liệu, hãy ghi rõ ai có quyền reset và reset có ảnh hưởng test khác hay không. Không tự xóa dữ liệu dùng chung khi chưa xác nhận quyền sở hữu.

## 18. Bàn giao theo ca và múi giờ

Khi nhóm làm việc theo nhiều ca hoặc nhiều múi giờ, thời gian bàn giao phải được ghi rõ. Tránh các ghi chú mơ hồ như “sáng mai”, “cuối ngày” hoặc “sau deploy” nếu người nhận ở múi giờ khác.

Quy ước nên gồm:

- Lưu timestamp theo ISO 8601 hoặc UTC trong hệ thống chung.
- Hiển thị múi giờ địa phương trong thông báo khi cần.
- Ghi rõ thời điểm bắt đầu/kết thúc ca và thời điểm cần phản hồi.
- Bàn giao trước khi người thực hiện rời ca, không đợi tới lúc mất kết nối.
- Chỉ định người trực nhận các block hoặc defect khẩn cấp.
- Xác nhận người nhận có mặt và có quyền tiếp tục trong ca kế tiếp.
- Nếu không có người nhận, đưa execution về trạng thái chờ điều phối và ghi rõ owner tạm thời.

Với test có rủi ro cao hoặc đang giữ tài nguyên độc quyền, cần bàn giao trực tiếp hoặc có xác nhận rõ ràng. Không để tài khoản, thiết bị hoặc môi trường bị giữ bởi một execution không có người chịu trách nhiệm.

## 19. Retest và giữ lịch sử kết quả

Sau khi defect được sửa, retest phải tạo một execution mới gắn với build đã sửa. Execution Fail trước đó là bằng chứng của trạng thái cũ và không được xóa.

Quy trình retest:

1. Kiểm tra defect đã được chuyển sang trạng thái sẵn sàng xác minh.
2. Xác nhận build chứa bản sửa và môi trường đã được cập nhật.
3. Xem lại bước tái hiện và bằng chứng ban đầu.
4. Tạo execution mới hoặc attempt mới theo quy ước của công cụ.
5. Chạy lại test case với dữ liệu phù hợp.
6. Ghi kết quả mới, bằng chứng và build.
7. Liên kết execution mới với defect.
8. Nếu Pass, cập nhật kết quả retest và chuyển defect theo workflow.
9. Nếu Fail, bổ sung bằng chứng mới và mở lại hoặc cập nhật defect theo quy trình.

Nếu defect được sửa nhưng test chưa thể chạy vì môi trường hoặc dữ liệu, trạng thái vẫn là Blocked; không đóng defect dựa trên giả định. Khi một test được bàn giao giữa hai tester trong cùng một attempt, giữ attempt đó và cập nhật owner. Khi test đã kết thúc và cần chạy lại, tạo attempt mới.

## 20. Trao đổi và lưu quyết định

Trao đổi miệng hoặc chat có thể giúp xử lý nhanh, nhưng quyết định ảnh hưởng đến phạm vi, expected result, build, dữ liệu hoặc trạng thái test phải được ghi lại ở nguồn dữ liệu chung.

Những thay đổi cần ghi nhận:

- Thêm hoặc bỏ test khỏi phạm vi.
- Thay đổi mức ưu tiên hoặc tiêu chí hoàn tất.
- Chấp thuận Not Applicable.
- Thay đổi môi trường hoặc cấu hình.
- Quyết định reset dữ liệu hoặc chạy lại test có side effect.
- Liên kết hoặc gộp defect.
- Chấp nhận rủi ro chưa được xác minh.
- Thay đổi owner hoặc lịch bàn giao.

Một ghi chú quyết định tốt nêu người quyết định, thời điểm, lý do, phạm vi ảnh hưởng và liên kết bằng chứng. Điều này giúp người vào ca sau hiểu tại sao nhóm đã chọn một hướng xử lý và tránh mở lại quyết định cũ mà không có thông tin mới.

## 21. Theo dõi tiến độ và chất lượng thực thi

Bảng điều khiển của đợt kiểm thử nên cho biết công việc đã hoàn thành đến đâu, phần nào đang bị chặn và rủi ro nào cần điều phối. Không nên chỉ nhìn vào số lượng Pass.

Các chỉ số hữu ích:

| Chỉ số | Cách tính hoặc ý nghĩa |
|---|---|
| Planned | Tổng số test execution dự kiến trong phạm vi |
| Completed | Số execution đã có kết quả cuối cùng theo quy ước |
| In Progress | Execution đang được thực hiện |
| Not Run | Execution chưa bắt đầu |
| Blocked | Execution không thể hoàn tất do phụ thuộc |
| Pass rate | Pass chia cho tổng Pass và Fail; báo riêng Blocked và Not Applicable |
| Execution coverage | Số test đã có execution chia cho số test dự kiến |
| Defect count by severity | Số defect theo mức độ ảnh hưởng |
| Handover pending | Số execution cần người nhận xác nhận |
| Stale assignment | Assignment không có cập nhật trong khoảng thời gian quy định |

Ví dụ, nếu 80 test được lên kế hoạch, 50 đã hoàn tất, 10 đang chạy, 12 chưa bắt đầu và 8 bị block, execution coverage theo số test đã có kết quả là 50/80. Nếu trong 50 test hoàn tất có 42 Pass và 8 Fail, pass rate là 42/(42+8). Tám test Blocked phải được báo riêng; không tính chúng như Pass hoặc Fail.

Cần ghi rõ mẫu số và quy tắc tính mỗi chỉ số. Một pass rate cao không đồng nghĩa phạm vi đã được kiểm thử đầy đủ nếu còn nhiều test chưa chạy hoặc bị block. Cũng cần phân biệt số test case duy nhất với số execution/attempt vì retest làm số execution tăng.

## 22. Ví dụ bàn giao một luồng thanh toán

Giả sử nhóm đang kiểm thử luồng checkout trên staging với ba tester. Tester A phụ trách đăng nhập và quyền, tester B phụ trách tạo đơn, tester C phụ trách thanh toán. Test thanh toán phụ thuộc vào một đơn hàng hợp lệ do B chuẩn bị.

B tạo đơn và ghi order ID vào execution record. C nhận test thanh toán, xác nhận build và môi trường, rồi thực hiện các bước chọn phương thức thanh toán và gửi yêu cầu. Sau khi gửi, màn hình bị timeout; C chưa biết giao dịch đã được tạo hay chưa.

Một ghi chú bàn giao tốt sẽ ghi:

- Run và test case ID, build, staging, browser version.
- Order ID và account alias được dùng.
- Các bước đã hoàn thành, bước gửi yêu cầu thanh toán và timestamp.
- Request/correlation ID và log đã làm sạch.
- Actual result: giao diện timeout, chưa xác nhận trạng thái giao dịch.
- Trạng thái execution: Blocked hoặc In Progress theo quy ước nhóm, không phải Pass.
- Cảnh báo không gửi lại yêu cầu trước khi tra cứu trạng thái bằng correlation ID.
- Người tiếp nhận cần kiểm tra transaction status, lưu bằng chứng và tiếp tục theo nhánh phù hợp.
- Link defect nếu đã xác định được lỗi sản phẩm; nếu chưa, ghi phụ thuộc đang điều tra.

Tester nhận việc kiểm tra trạng thái giao dịch trước. Nếu giao dịch chưa được tạo, họ tiếp tục bước gửi theo test case. Nếu giao dịch đã được tạo, họ kiểm tra trạng thái và tiếp tục bước xác nhận phù hợp mà không tạo giao dịch thứ hai. Execution giữ lịch sử của cả hai người và kết quả cuối cùng được ghi khi toàn bộ tiêu chí đã đạt.

Ví dụ này cho thấy một gói bàn giao phải mô tả trạng thái nghiệp vụ và tính an toàn của hành động kế tiếp, không chỉ ghi số bước đã chạy.

## 23. Mẫu bản ghi test run và handover

Mẫu YAML dưới đây minh họa metadata của run và một execution đang dở. Các ID và giá trị chỉ là dữ liệu giả lập; không đưa credential thật vào bản ghi.

~~~yaml
test_run:
  run_id: RUN-241
  suite_revision: regression-2026.12
  build: 2.8.1-rc3
  environment: staging
  started_at: 2026-12-11T02:00:00Z
  coordinator: qa-coordinator

execution:
  execution_id: EXE-241-TC-PAY-014-A02
  test_case_id: TC-PAY-014
  test_case_revision: 4
  attempt: 2
  owner: tester-c
  status: BLOCKED
  last_completed_step: 4
  next_step: verify_transaction_by_correlation_id
  account_alias: qa-buyer-03
  data_reference:
    order_id: ORD-TEST-8841
    correlation_id: CORR-TEST-7290
  actual_result: "Request sent; browser timed out before status was shown."
  expected_result: "Payment status is displayed and order state is updated."
  evidence:
    - evidence/RUN-241/EXE-241-TC-PAY-014-A02/request-log.txt
    - evidence/RUN-241/EXE-241-TC-PAY-014-A02/browser-timeout.png

handover:
  outgoing_owner: tester-c
  incoming_owner: tester-d
  handed_over_at: 2026-12-11T03:30:00Z
  accepted_at: null
  warning: "Check transaction status before sending another payment request."
  next_action_owner: tester-d
~~~

Trong hệ thống thực tế, có thể tách run metadata, execution record và handover event thành các bản ghi riêng. Điều quan trọng là giữ liên kết bằng ID và lưu lịch sử thay đổi.

Mẫu nội dung bàn giao có thể dùng trong ghi chú:

~~~text
RUN / BUILD / ENVIRONMENT:
TEST CASE / REVISION / EXECUTION:
CURRENT OWNER:
STATUS:
LAST COMPLETED STEP:
ACTUAL RESULT:
EXPECTED RESULT:
DATA AND RESOURCE REFERENCES:
EVIDENCE LINKS:
RELATED DEFECTS:
SAFE NEXT ACTION:
ACTIONS THAT MUST NOT BE REPEATED:
BLOCKERS / DEPENDENCY OWNER:
INCOMING OWNER:
HANDOVER TIME:
ACCEPTANCE TIME:
~~~

Không để các trường quan trọng chỉ tồn tại trong chat cá nhân. Hãy lưu mẫu này trong execution record hoặc hệ thống chung.

## 24. Những sai lầm thường gặp khi nhiều người cùng thực thi

**Chia test mà không ghi owner:** hai tester có thể cùng nhận một test hoặc không ai nhận. Ghi owner và thời điểm claim trong nguồn dữ liệu chung.

**Dùng nhiều bảng tính riêng:** trạng thái phân tán và khó xác định bản mới nhất. Dùng một nguồn chuẩn và lưu lịch sử.

**Chỉ ghi Pass/Fail:** người khác không biết điều kiện chạy, actual result hoặc bằng chứng. Ghi execution metadata và kết quả quan sát.

**Bàn giao bằng một câu ngắn:** người nhận phải tự dựng lại trạng thái. Ghi step cuối, dữ liệu, evidence, defect và hành động kế tiếp.

**Chạy lại thao tác có side effect:** có thể tạo giao dịch hoặc dữ liệu trùng. Kiểm tra trạng thái hiện tại và correlation ID trước khi lặp.

**Đổi môi trường giữa ca mà không ghi nhận:** kết quả không thể so sánh. Ghi build/config/environment và tạo execution mới khi điều kiện thay đổi đáng kể.

**Đánh dấu Blocked thành Fail:** làm sai số liệu defect và chất lượng. Phân biệt lỗi sản phẩm với điều kiện ngăn test chạy.

**Ghi đè Fail cũ sau khi retest Pass:** mất lịch sử và không đo được hiệu quả sửa lỗi. Tạo execution mới và giữ liên kết.

**Không xác nhận người nhận:** công việc có thể bị bỏ trống khi ca trước kết thúc. Yêu cầu acceptance có timestamp hoặc đưa về hàng chờ điều phối.

**Không theo dõi tài nguyên dùng chung:** tài khoản, thiết bị hoặc dữ liệu có thể bị giữ lại hoặc xung đột. Ghi resource owner và trạng thái cleanup.

## 25. Checklist trước, trong và sau bàn giao

**Trước khi bắt đầu thực thi**

- [ ] Xác nhận test run, build, suite revision và phạm vi.
- [ ] Kiểm tra assignment và owner của execution.
- [ ] Xác nhận môi trường, tài khoản, dữ liệu và phụ thuộc.
- [ ] Đọc expected result và tiêu chí Pass/Fail.
- [ ] Kiểm tra test có side effect hoặc yêu cầu tài nguyên độc quyền không.

**Trong khi thực thi**

- [ ] Chạy đúng thứ tự và ghi actual result ở bước quan trọng.
- [ ] Lưu evidence gắn với execution ID.
- [ ] Cập nhật trạng thái ngay khi hoàn tất hoặc bị chặn.
- [ ] Tạo hoặc liên kết defect khi có sai lệch.
- [ ] Ghi resource ID và trạng thái dữ liệu sau thao tác có side effect.
- [ ] Không thay đổi test case hoặc cấu hình mà không ghi quyết định.

**Khi bàn giao**

- [ ] Ghi test đã hoàn tất, đang chạy, chưa chạy và bị block.
- [ ] Ghi chính xác step cuối và next action.
- [ ] Liệt kê account alias, data ID, correlation ID và tài nguyên đang giữ.
- [ ] Đính kèm link evidence và defect.
- [ ] Đánh dấu thao tác có thể lặp và thao tác phải kiểm tra trạng thái trước.
- [ ] Chỉ định incoming owner và thời điểm cần tiếp tục.
- [ ] Người nhận xác nhận quyền truy cập, bối cảnh và acceptance.

**Sau khi bàn giao hoặc kết thúc run**

- [ ] Xác nhận owner và trạng thái trong nguồn dữ liệu chung.
- [ ] Kiểm tra không còn execution stale hoặc assignment mồ côi.
- [ ] Dọn tài khoản, dữ liệu và tài nguyên tạm theo quy trình.
- [ ] Giữ lịch sử attempt và liên kết retest.
- [ ] Tổng hợp Pass, Fail, Blocked, Not Run và rủi ro còn mở.
- [ ] Ghi quyết định cuối cùng và các phần chưa được xác minh.

## 26. Nguyên tắc cần duy trì

Khả năng bàn giao khi nhiều người thực thi cùng bộ test dựa trên các nguyên tắc sau:

1. **Một nguồn dữ liệu chuẩn:** mọi người cập nhật cùng test run và execution record.
2. **Một owner tại một thời điểm:** quyền sở hữu được ghi nhận và chuyển giao rõ.
3. **Tách định nghĩa khỏi kết quả:** test case giữ nguyên revision; mỗi lần chạy có execution record riêng.
4. **Trạng thái có nghĩa thống nhất:** Pass, Fail, Blocked và Not Applicable phản ánh đúng điều đã xảy ra.
5. **Bối cảnh có thể tái lập:** build, môi trường, cấu hình, dữ liệu và thời gian được ghi nhận.
6. **Bằng chứng có thể truy cập:** link evidence được gắn với test và attempt.
7. **Bàn giao có điểm dừng:** step cuối, actual result và next action được ghi cụ thể.
8. **Thao tác có side effect được kiểm soát:** kiểm tra trạng thái trước khi lặp lại.
9. **Lịch sử được bảo toàn:** retest tạo execution mới và giữ kết quả trước đó.
10. **Người nhận xác nhận:** ownership chỉ chuyển khi người nhận hiểu và chấp nhận phần việc.

Khi nhóm duy trì các nguyên tắc này, một test run có thể tiếp tục qua nhiều người và nhiều ca mà không mất bối cảnh. Kết quả được truy vết theo từng lần thực thi, defect có liên kết rõ, tài nguyên dùng chung được kiểm soát và người nhận biết chính xác việc cần làm tiếp theo. Điều đó giúp hoạt động kiểm thử thủ công nhất quán, có thể kiểm chứng và không phụ thuộc vào trí nhớ của một cá nhân.

