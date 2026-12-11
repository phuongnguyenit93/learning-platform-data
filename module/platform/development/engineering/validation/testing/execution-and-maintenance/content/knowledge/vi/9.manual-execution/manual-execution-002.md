# Ghi nhận bước đã chạy cùng kết quả thực tế

Khi thực thi kiểm thử thủ công, người kiểm thử cần ghi lại điều đã làm và điều thực sự quan sát được ở từng bước. Một kết luận chung như “test thanh toán không đạt” chưa đủ để người khác tái hiện lỗi, xác định bước phát sinh sai lệch hoặc kiểm tra lại sau khi sửa. Bản ghi tốt cho biết test case nào đã chạy, trên build và môi trường nào, dữ liệu nào được sử dụng, từng bước đã thực hiện ra sao, kết quả mong đợi khác kết quả thực tế ở đâu và bằng chứng nào hỗ trợ kết luận.

Ghi nhận theo từng bước tạo ra lịch sử thực thi có thể kiểm tra và truy vết. Người kiểm thử có thể dừng giữa chừng, chuyển giao cho đồng đội hoặc chạy lại sau khi môi trường được khôi phục mà không phải dựa vào trí nhớ. Nhóm phân tích cũng có thể phân biệt lỗi sản phẩm với dữ liệu sai, điều kiện môi trường chưa sẵn sàng hoặc thao tác thực thi không đúng hướng dẫn.

## 1. Mục tiêu của bản ghi thực thi thủ công

Bản ghi thực thi là hồ sơ của một lần chạy test case trong một test run. Nó kết nối kế hoạch kiểm thử với quan sát thực tế. Hồ sơ cần trả lời được các câu hỏi:

- **Ai đã chạy?** Người thực thi, người chứng kiến hoặc người xác nhận nếu có.
- **Đã chạy test nào?** Test Case ID, phiên bản test case và Test Run ID.
- **Chạy trên đối tượng nào?** Build, artifact, môi trường, cấu hình và nền tảng thực tế.
- **Đã làm những gì?** Các bước đã thực hiện, dữ liệu và thao tác quan trọng.
- **Đã quan sát điều gì?** Kết quả thực tế tại từng bước, kể cả thông báo lỗi hoặc trạng thái trung gian.
- **Kết luận ra sao?** Pass, fail, blocked, skipped, not run hoặc trạng thái khác theo quy ước.
- **Có bằng chứng nào?** Ảnh chụp, log, mã phản hồi, file xuất, video hoặc liên kết defect.

Mục tiêu không phải ghi càng nhiều chữ càng tốt. Hãy ghi đủ chi tiết để một người có chuyên môn khác hiểu chính xác điều đã xảy ra và có thể lặp lại trong điều kiện tương đương.

## 2. Phân biệt test case, test run và step result

Ba khái niệm này cần được giữ riêng để tránh nhầm lẫn khi một test được chạy nhiều lần hoặc một lần chạy có nhiều bước.

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Test Case | Kịch bản kiểm thử được thiết kế trước, gồm mục tiêu, tiền điều kiện, dữ liệu, bước và kết quả mong đợi | `TC-PROMO-014` – áp dụng mã giảm giá hợp lệ |
| Test Run | Một chiến dịch hoặc lần điều phối thực thi trên build/môi trường xác định | `TR-QA-2026-041` |
| Test Execution | Một lần thực thi cụ thể của một test case trong test run | `EX-00037` |
| Step Result | Kết quả quan sát của một bước trong execution | Bước 3: tổng tiền sau giảm giá hiển thị đúng |
| Attempt | Một lần thử thực thi, có thể tăng khi retry | Attempt 1 bị blocked, Attempt 2 pass |
| Evidence | Bằng chứng gắn với bước, execution hoặc toàn test run | Screenshot, log, HAR hoặc file kết quả |

Test case mô tả điều cần kiểm tra. Execution ghi điều đã xảy ra trong một lần chạy. Step result ghi nhận từng bước cụ thể. Nếu test case được chạy lại sau khi sửa defect, cần tạo execution hoặc attempt mới theo quy ước công cụ, giữ liên kết với lần chạy trước và không ghi đè lịch sử cũ.

## 3. Chuẩn bị trước khi bắt đầu ghi nhận

Trước khi thực hiện bước đầu tiên, xác minh test case và điều kiện đầu vào. Nếu bắt đầu trên sai build, sai dữ liệu hoặc môi trường chưa sẵn sàng, kết quả có thể không có giá trị dù các bước được thao tác chính xác.

### 3.1. Xác nhận test case và phiên bản

Kiểm tra Test Case ID, tiêu đề, mục tiêu, phiên bản hoặc revision, tiền điều kiện, dữ liệu đầu vào và kết quả mong đợi. Đảm bảo test case là bản được phê duyệt cho đợt kiểm thử. Nếu hướng dẫn mơ hồ, thiếu dữ liệu hoặc có mâu thuẫn, hỏi người sở hữu test case và ghi nhận việc làm rõ trước khi tiếp tục.

Không tự ý sửa nội dung test case đã được phê duyệt trong lúc thực thi để phù hợp với hành vi đang quan sát. Nếu phát hiện bước không còn đúng, lưu lại sai lệch, tạo đề nghị cập nhật hoặc liên kết change request theo quy trình.

### 3.2. Ghi nhận build và môi trường

Tại thời điểm bắt đầu, ghi tối thiểu:

- Test Run ID và Test Execution ID.
- Test Case ID cùng revision.
- Phiên bản phát hành, Build ID, source revision hoặc artifact digest khi có.
- Môi trường: local, test, integration, staging hoặc tên môi trường theo dự án.
- Trình duyệt, hệ điều hành, thiết bị, runtime hoặc JDK nếu có liên quan.
- Database/schema revision và phiên bản dịch vụ phụ trợ quan trọng khi test phụ thuộc.
- Profile, feature flag, locale, timezone hoặc cấu hình ảnh hưởng đến hành vi.
- Thời điểm bắt đầu, người thực thi và múi giờ ghi nhận.

Không chỉ ghi nhãn `staging` hoặc `Chrome`. Ghi phiên bản thực tế đã resolve nếu phiên bản đó có thể thay đổi. Không đưa mật khẩu, token, cookie, private key hoặc secret vào hồ sơ thực thi.

### 3.3. Xác minh dữ liệu và tiền điều kiện

Kiểm tra tài khoản, vai trò, dữ liệu nghiệp vụ, trạng thái bản ghi, quyền truy cập và dịch vụ phụ thuộc. Nếu test cần đơn hàng `PENDING`, xác minh đơn hàng đang ở đúng trạng thái trước khi bắt đầu. Nếu test cần người dùng thuộc một role cụ thể, kiểm tra tài khoản được cấp đúng role.

Ghi mã tham chiếu dữ liệu hoặc fixture version thay vì sao chép dữ liệu nhạy cảm vào báo cáo. Nếu tiền điều kiện không đáp ứng và không thể khôi phục an toàn, đánh dấu test bị chặn theo quy ước; không tiếp tục bằng cách tự thay đổi dữ liệu mà không ghi lại.

### 3.4. Chuẩn bị cách thu thập bằng chứng

Xác định công cụ và nơi lưu ảnh chụp, log, video, file xuất hoặc kết quả truy vấn. Kiểm tra quyền truy cập và cách đặt tên để bằng chứng được liên kết với Test Run ID, Execution ID, Test Case ID và step number. Nếu hệ thống tự thu thập log, xác nhận log có thể truy vấn theo lần chạy.

## 4. Ghi nhận kết quả ở từng bước

Mỗi bước trong test case có một hành động và một kết quả mong đợi. Khi thực hiện, người kiểm thử cần ghi kết quả thực tế ngay sau bước đó, trước khi chuyển sang bước tiếp theo. Việc ghi ngay giúp giảm sai sót do nhớ nhầm hoặc bị ảnh hưởng bởi trạng thái về sau.

### 4.1. Giữ nguyên hành động và kết quả mong đợi

Đọc đúng nội dung bước đã được phê duyệt. Không rút gọn theo cách làm mất điều kiện quan trọng. Nếu bước yêu cầu đăng nhập bằng tài khoản có role `CUSTOMER`, ghi nhận đúng loại tài khoản đã dùng. Nếu bước yêu cầu nhập giá trị cụ thể, ghi giá trị hoặc mã dữ liệu tham chiếu đã dùng.

Kết quả mong đợi là tiêu chí so sánh. Không sửa kết quả mong đợi sau khi thấy kết quả thực tế khác. Nếu yêu cầu đã thay đổi, cần cập nhật test case theo quy trình quản lý thay đổi và xác định phiên bản nào áp dụng cho lần chạy.

### 4.2. Mô tả kết quả thực tế có thể kiểm chứng

Kết quả thực tế cần mô tả điều đã quan sát, không chỉ ghi nhận xét chung như “OK”, “lỗi” hoặc “không đúng”. Hãy nêu:

- Trạng thái hoặc nội dung hệ thống trả về.
- Giá trị thực tế và đơn vị nếu có.
- Thông báo hiển thị, mã HTTP, mã lỗi hoặc trạng thái giao dịch.
- Thời điểm hoặc thời lượng quan sát khi có ý nghĩa.
- Dữ liệu đầu vào hoặc ID tài nguyên liên quan.
- Khác biệt cụ thể so với kết quả mong đợi.

Ví dụ, thay vì ghi “Tổng tiền sai”, ghi “Sau khi áp dụng mã `PROMO10`, trang checkout hiển thị tổng tiền 900.000 VND; kết quả mong đợi là 850.000 VND theo dữ liệu đơn hàng `ORD-QA-041`”. Cách ghi này cho biết giá trị thực tế, giá trị cần đối chiếu và dữ liệu dùng để tái hiện.

### 4.3. Ghi nhận cả bước pass trước bước fail

Nếu bước 1 và 2 pass nhưng bước 3 fail, giữ kết quả của cả ba bước. Không đổi toàn bộ các bước thành fail chỉ vì execution cuối cùng thất bại. Bước sau chưa được thực hiện phải ghi `Not Run`, `Blocked` hoặc trạng thái tương ứng với nguyên nhân.

Điều này đặc biệt quan trọng khi một test có nhiều thao tác tạo dữ liệu hoặc thay đổi trạng thái. Bản ghi từng bước cho biết hệ thống đã đi đến đâu và giúp người điều tra không phải thực hiện lại những thao tác đã thành công.

### 4.4. Ghi nhận bước có điều kiện hoặc không áp dụng

Nếu test case có nhánh điều kiện, ghi điều kiện đã quan sát và nhánh được chọn. Với bước không áp dụng, ghi rõ lý do và căn cứ của quyết định. Không để trống bước vì người đọc không biết nó bị quên, bị bỏ qua hay không cần chạy.

## 5. Quy ước trạng thái cho bước và toàn test

Tên trạng thái có thể khác nhau giữa các công cụ, nhưng ý nghĩa cần nhất quán. Bước và toàn test cũng có thể có trạng thái khác nhau: một test có thể chứa nhiều step pass, một step fail và các step còn lại not run.

| Trạng thái | Ý nghĩa ở cấp bước | Ý nghĩa ở cấp test execution |
|---|---|---|
| Passed | Hành động đã thực hiện và kết quả thực tế đáp ứng kỳ vọng | Tất cả bước bắt buộc đã hoàn tất và đáp ứng tiêu chí |
| Failed | Kết quả quan sát vi phạm kỳ vọng hoặc assertion | Có ít nhất một bước bắt buộc fail theo quy tắc tổng hợp |
| Blocked | Không thể thực hiện hoặc tiếp tục do thiếu điều kiện tiên quyết | Không thể kết luận vì môi trường, dữ liệu, quyền hoặc phụ thuộc chưa sẵn sàng |
| Not Run | Bước chưa được thực hiện | Test chưa được bắt đầu hoặc chưa được đưa vào thực thi |
| Skipped | Bước được bỏ qua có chủ đích theo nhánh hoặc quyết định được ghi nhận | Test được loại khỏi lần chạy theo quy tắc đã phê duyệt |
| Inconclusive | Đã quan sát nhưng bằng chứng không đủ để kết luận | Execution chưa đủ cơ sở để kết luận pass hoặc fail |
| Aborted | Bước bị dừng do hủy execution hoặc sự cố điều phối | Toàn execution bị dừng giữa chừng |

Không dùng `Blocked` thay cho `Failed` khi đã quan sát hành vi sai rõ ràng. Không dùng `Skipped` để che giấu bước quên chạy. Nếu test bị gián đoạn sau một bước fail, giữ kết quả fail của bước đó và ghi các bước sau là not run hoặc aborted theo quy ước.

### 5.1. Quy tắc tổng hợp trạng thái test

Nhóm cần thống nhất quy tắc tổng hợp trước khi chiến dịch bắt đầu. Một quy tắc thường dùng là:

- Nếu một bước bắt buộc fail, test execution được kết luận `Failed`.
- Nếu không có bước fail nhưng một điều kiện bắt buộc bị chặn và không thể tiếp tục, execution được kết luận `Blocked`.
- Nếu mọi bước bắt buộc pass và các nhánh điều kiện được xử lý đúng, execution là `Passed`.
- Nếu test được bỏ qua theo quyết định đã được phê duyệt, ghi `Skipped` cùng lý do.
- Nếu bằng chứng không đủ để xác định kết quả, ghi `Inconclusive` và mô tả phần còn thiếu.

Một công cụ có thể có quy tắc khác, ví dụ ưu tiên trạng thái aborted hoặc có trạng thái riêng cho setup failure. Hãy dùng quy ước của dự án và không thay đổi cách tổng hợp giữa các báo cáo.

## 6. Mẫu bảng ghi nhận từng bước

Một bảng thực thi tối thiểu có thể dùng các cột sau:

| Step | Hành động thực hiện | Kết quả mong đợi | Kết quả thực tế | Trạng thái | Bằng chứng/Ghi chú |
|---:|---|---|---|---|---|
| 1 | Đăng nhập bằng tài khoản khách hàng hợp lệ | Người dùng vào trang tài khoản | Trang tài khoản hiển thị tên khách hàng `QA Customer 041` | Passed | `step-01-login.png` |
| 2 | Thêm sản phẩm `SKU-001` vào giỏ | Giỏ có một sản phẩm, số lượng 1 | Giỏ hiển thị `SKU-001`, số lượng 1 | Passed | `step-02-cart.png` |
| 3 | Nhập mã `PROMO10` và áp dụng | Giảm 50.000 VND, tổng tiền còn 850.000 VND | Tổng tiền hiển thị 900.000 VND; thông báo áp dụng mã thành công | Failed | `step-03-promo.png`, defect `BUG-241` |
| 4 | Tiếp tục đến bước thanh toán | Trang thanh toán hiển thị tổng tiền đã giảm | Chưa thực hiện vì bước 3 fail và quy trình yêu cầu dừng | Not Run | Không có |

Bảng ví dụ chỉ minh họa cách ghi nhận. Các giá trị, mã test và bằng chứng cần được thay bằng dữ liệu thực tế của dự án. Nếu công cụ test management có trường riêng cho từng step, ghi trực tiếp vào trường đó thay vì chỉ viết trong phần comment tổng.

### 6.1. Khi nào cần thêm cột?

Với test có rủi ro cao hoặc nhiều thao tác, có thể thêm:

- Timestamp bắt đầu và kết thúc của từng bước.
- Dữ liệu đầu vào hoặc ID tài nguyên được tạo.
- Người thực hiện nếu có bàn giao giữa các bước.
- Mã phản hồi, thời gian phản hồi hoặc giá trị đo.
- Defect ID, incident ID hoặc blocker ID.
- Attempt number và liên kết đến execution trước.

Không cần lặp lại toàn bộ metadata ở mọi dòng nếu công cụ đã gắn metadata ở cấp execution. Nhưng từng bước phải có khóa liên kết để khi xuất dữ liệu riêng, vẫn biết nó thuộc test run và test case nào.

## 7. Quy trình thực thi và ghi nhận

Một quy trình thủ công có kiểm soát có thể triển khai theo các bước sau:

1. **Mở execution.** Chọn đúng Test Run ID và Test Case ID, tạo execution record hoặc attempt theo quy ước.
2. **Xác minh baseline.** Kiểm tra build, môi trường, browser/OS/runtime, cấu hình và dữ liệu.
3. **Xác nhận tiền điều kiện.** Ghi trạng thái ban đầu và mã tham chiếu dữ liệu cần thiết.
4. **Thực hiện từng bước.** Làm đúng hành động đã mô tả; không bỏ qua bước hoặc tự ý thay dữ liệu mà không ghi nhận.
5. **Ghi kết quả thực tế ngay.** So sánh với expected result và chọn trạng thái cho từng bước.
6. **Thu thập bằng chứng.** Chụp ảnh, lưu log hoặc ghi mã phản hồi ngay khi quan sát được sai lệch.
7. **Xử lý sai lệch.** Dừng, tiếp tục hoặc đánh dấu blocked theo quy tắc test và mức độ an toàn của bước tiếp theo.
8. **Tổng hợp trạng thái.** Áp dụng quy tắc pass/fail/blocked và ghi lý do cho các bước chưa chạy.
9. **Liên kết defect hoặc blocker.** Tạo hoặc liên kết ticket khi có vấn đề; giữ thông tin tái hiện và bằng chứng.
10. **Hoàn tất execution.** Ghi thời điểm kết thúc, kết luận, người thực thi và mọi sai lệch so với kế hoạch.

Nếu test bị gián đoạn, ghi trạng thái tại thời điểm dừng, bước cuối cùng hoàn tất và điều kiện cần để tiếp tục. Không tự động tiếp tục từ bước giữa nếu các bước trước có side effect hoặc trạng thái hệ thống đã thay đổi; xác minh lại tiền điều kiện trước khi resume.

## 8. Thu thập và liên kết bằng chứng

Bằng chứng giúp người khác kiểm tra kết quả mà không cần tin vào lời mô tả của người thực thi. Bằng chứng cần phù hợp với điều đang xác minh và có liên kết rõ ràng với step hoặc execution.

### 8.1. Các loại bằng chứng

| Loại | Dùng để chứng minh | Lưu ý |
|---|---|---|
| Screenshot | Nội dung hoặc trạng thái giao diện tại thời điểm quan sát | Chụp đủ ngữ cảnh, không để lộ thông tin nhạy cảm |
| Video | Chuỗi thao tác và chuyển trạng thái | Ghi thời điểm, phiên bản app và giới hạn quyền truy cập |
| Application log | Hành vi xử lý phía ứng dụng | Lọc theo thời gian, request ID hoặc Test Run ID |
| Browser console/network log | Lỗi JavaScript, request/response và mã HTTP | Che token, cookie và dữ liệu cá nhân |
| API response | Nội dung phản hồi, status code và header liên quan | Lưu payload đã làm sạch và correlation ID |
| Database query/result | Trạng thái dữ liệu cần xác minh | Ghi truy vấn, thời điểm và môi trường; tránh xuất dữ liệu nhạy cảm |
| File export/report | Kết quả tải xuống hoặc báo cáo được tạo | Giữ tên file, checksum và thời điểm khi cần |
| Manual observation | Hành vi khó tự động hóa hoặc cần đánh giá con người | Mô tả cụ thể tiêu chí quan sát và người xác nhận |

### 8.2. Đặt tên và liên kết artifact

Tên file hoặc metadata nên có các định danh cần thiết, ví dụ:

```text
TR-QA-2026-041/
  EX-00037/
    TC-PROMO-014/
      step-01-login.png
      step-02-cart.png
      step-03-promo.png
      execution-notes.md
```

Đây là cấu trúc tham khảo. Nếu công cụ lưu artifact trong object store, dùng URI hoặc Artifact ID và ghi liên kết vào bản ghi step. Không chỉ ghi “ảnh đính kèm” mà không chỉ ra file nào hỗ trợ bước nào.

### 8.3. Bảo toàn tính toàn vẹn và ngữ cảnh

Không chỉnh sửa ảnh hoặc log theo cách làm thay đổi ý nghĩa bằng chứng. Nếu cần che dữ liệu nhạy cảm, giữ bản gốc ở vùng được kiểm soát theo chính sách và lưu bản đã che cho báo cáo. Ghi thời điểm, nguồn, người thu thập và checksum khi yêu cầu truy vết cao.

Ảnh chụp đơn lẻ có thể không chứng minh được chuỗi hành vi. Với lỗi phụ thuộc thời gian hoặc chuyển trạng thái, kết hợp screenshot với video, log hoặc request trace. Bằng chứng cần trả lời được câu hỏi cụ thể; không thu thập dữ liệu rộng hơn mức cần thiết.

## 9. Ghi nhận sai lệch và mở defect

Khi kết quả thực tế khác expected result, trước hết xác nhận test đã chạy đúng phiên bản và dữ liệu. Sau đó ghi rõ sai lệch và bằng chứng trước khi mở defect.

Một báo cáo defect có thể gồm:

- Tiêu đề nêu hành vi sai và điều kiện tái hiện.
- Test Case ID, Test Run ID, Execution ID và Step ID.
- Build, môi trường, cấu hình, browser/OS/runtime có liên quan.
- Tiền điều kiện và dữ liệu tham chiếu.
- Các bước tái hiện theo thứ tự.
- Kết quả mong đợi và kết quả thực tế.
- Tần suất tái hiện hoặc số lần đã thử, nếu đã kiểm tra.
- Screenshot, log, request/response hoặc artifact liên quan.
- Mức độ ảnh hưởng và luồng nghiệp vụ bị tác động.

Không mở nhiều defect trùng nhau chỉ vì cùng một lỗi xuất hiện ở nhiều test case. Có thể liên kết nhiều execution với một defect nếu chúng cùng một nguyên nhân đã xác minh. Nếu nguyên nhân chưa rõ, ghi nhận hiện tượng và để quy trình triage phân loại.

### 9.1. Phân biệt defect với blocker

Nếu test đã thực hiện bước và quan sát hành vi sản phẩm sai trong điều kiện hợp lệ, ghi `Failed` và liên kết defect. Nếu không thể thực hiện bước do môi trường, quyền hoặc dữ liệu chưa sẵn sàng, ghi `Blocked` và liên kết blocker. Nếu test harness hoặc thao tác người dùng bị lỗi, ghi nhận lỗi thực thi hoặc sai lệch quy trình theo quy ước; không quy kết ngay cho sản phẩm.

### 9.2. Ghi nhận sai lệch so với test case

Đôi khi người kiểm thử phải thay đổi thao tác vì giao diện hoặc dữ liệu khác với hướng dẫn. Ghi rõ bước gốc, thao tác thực tế đã dùng, lý do thay đổi và người cho phép nếu cần. Kết quả của một lần chạy có sai lệch như vậy có thể cần được xem xét là inconclusive hoặc cần chạy lại bằng test case đã cập nhật.

## 10. Xử lý bước bị bỏ qua, blocked hoặc gián đoạn

Không phải mọi test đều chạy đến bước cuối. Bản ghi cần thể hiện chính xác phần đã thực hiện và lý do phần còn lại chưa có kết quả.

- **Blocked trước khi bắt đầu:** ghi điều kiện thiếu, bằng chứng readiness và các test phụ thuộc bị ảnh hưởng.
- **Blocked giữa chừng:** ghi bước cuối cùng hoàn tất, bước gặp blocker, trạng thái dữ liệu sau bước đó và các bước chưa chạy.
- **Skipped có chủ đích:** ghi lý do, căn cứ phê duyệt và phạm vi bị loại trừ.
- **Aborted:** ghi ai hoặc cơ chế nào dừng, thời điểm và trạng thái cuối cùng đã quan sát.
- **Inconclusive:** mô tả bằng chứng còn thiếu hoặc mâu thuẫn khiến chưa thể kết luận.

Nếu test bị dừng sau khi đã tạo dữ liệu hoặc gửi yêu cầu có side effect, ghi ID tài nguyên và trạng thái có thể còn tồn tại. Điều này giúp người tiếp quản tránh gửi lại thao tác không an toàn hoặc dùng nhầm dữ liệu đã bị thay đổi.

## 11. Chạy lại và giữ lịch sử thực thi

Chạy lại có thể nhằm xác minh lỗi có tái hiện, kiểm tra sau khi sửa defect hoặc tiếp tục test bị chặn. Mỗi lần chạy cần có bản ghi riêng và liên kết với lần trước.

Trước khi chạy lại:

1. Xác định lý do chạy lại: xác nhận lỗi, retest sau fix, tiếp tục sau blocker hay kiểm tra lại do sai lệch thao tác.
2. Xác nhận build mới hay cũ, artifact digest và cấu hình thực tế.
3. Xác định dữ liệu cần tạo mới, reset hoặc giữ lại; không tái sử dụng dữ liệu đã thay đổi nếu test yêu cầu trạng thái ban đầu.
4. Tạo Execution ID hoặc Attempt ID mới theo quy ước.
5. Liên kết execution mới với defect, blocker và execution trước.
6. Ghi kết quả mới mà không sửa kết quả cũ.

Nếu một defect được sửa trong build mới, retest cần chỉ ra build chứa bản sửa. Regression test liên quan cũng cần được chọn theo phân tích tác động. Kết quả pass trên build cũ không chứng minh bản sửa đã được xác minh; kết quả fail trên build cũ cũng không được thay thế bằng kết quả mới.

## 12. Ví dụ bản ghi execution dạng YAML

Một hồ sơ có cấu trúc giúp công cụ tổng hợp kết quả và truy vấn theo Test Run ID. Ví dụ dưới đây minh họa một test có một bước fail và bước sau chưa chạy:

```yaml
test_execution:
  test_run_id: "TR-QA-2026-041"
  execution_id: "EX-00037"
  attempt: 1
  test_case:
    id: "TC-PROMO-014"
    revision: 3
    title: "Áp dụng mã giảm giá hợp lệ"
  tester: "qa.operator-02"
  started_at: "2026-12-11T09:15:00+07:00"
  finished_at: "2026-12-11T09:18:42+07:00"
  target:
    build_id: "build-1842"
    environment: "staging"
    browser: "Chromium <resolved-version>"
  data:
    order_ref: "ORD-QA-041"
    promo_ref: "PROMO10"
  steps:
    - step: 1
      action: "Đăng nhập bằng tài khoản khách hàng"
      expected: "Trang tài khoản hiển thị"
      actual: "Trang tài khoản hiển thị QA Customer 041"
      status: "PASSED"
      evidence: ["step-01-login.png"]
    - step: 2
      action: "Áp dụng mã PROMO10"
      expected: "Tổng tiền còn 850000 VND"
      actual: "Tổng tiền hiển thị 900000 VND"
      status: "FAILED"
      evidence: ["step-02-promo.png"]
      defect_id: "BUG-241"
    - step: 3
      action: "Tiếp tục đến thanh toán"
      expected: "Trang thanh toán hiển thị tổng tiền đã giảm"
      actual: "Chưa thực hiện do bước 2 thất bại"
      status: "NOT_RUN"
  final_status: "FAILED"
```

Các giá trị chỉ là ví dụ. Trong hệ thống thực tế, trường `actual` cần chứa quan sát cụ thể, trường `evidence` cần trỏ đến artifact thật và thông tin nhạy cảm phải được loại bỏ hoặc che theo chính sách. Nếu công cụ đã lưu Test Case ID, Test Run ID và build ở metadata cấp trên, không cần lặp lại thủ công nhưng phải bảo đảm các quan hệ được giữ khi xuất báo cáo.

## 13. Tổng hợp kết quả và báo cáo thực thi

Báo cáo thực thi thủ công cần phản ánh cả trạng thái từng test và mức độ hoàn tất của phạm vi. Không chỉ đưa số lượng pass/fail mà bỏ qua blocked, skipped hoặc not run.

Ví dụ một chiến dịch có 40 test case:

| Trạng thái cuối | Số lượng | Ý nghĩa |
|---|---:|---|
| Passed | 29 | Hoàn tất và đáp ứng kỳ vọng |
| Failed | 4 | Có sai lệch đã quan sát |
| Blocked | 3 | Thiếu điều kiện để thực thi hoặc tiếp tục |
| Skipped | 2 | Được bỏ qua theo quyết định đã ghi nhận |
| Not Run | 2 | Chưa được thực hiện |
| **Tổng** | **40** | Toàn bộ phạm vi trong kế hoạch |

Pass rate cần ghi rõ mẫu số. Nếu tính trên test có kết luận pass hoặc fail, công thức là:

```text
Pass rate = Passed / (Passed + Failed) × 100%
           = 29 / (29 + 4) × 100%
           ≈ 87,9%
```

Tỷ lệ này mô tả nhóm test đã có kết luận pass/fail. Nó không có nghĩa toàn bộ 40 test đã được xác minh. Báo cáo nên đồng thời hiển thị tỷ lệ hoàn tất, số test blocked/skipped/not run, các test rủi ro cao chưa có kết quả và defect đang mở.

Một báo cáo tốt nên có:

- Phạm vi và mục tiêu đợt kiểm thử.
- Test Run ID, build, môi trường, cấu hình và thời gian thực thi.
- Số lượng test theo từng trạng thái và mẫu số của các tỷ lệ.
- Các step fail cùng defect liên quan.
- Test blocked, skipped, not run và lý do.
- Bằng chứng và liên kết đến artifact.
- Sai lệch test case hoặc điều kiện môi trường trong quá trình chạy.
- Rủi ro còn lại và đề xuất bước tiếp theo theo quy trình dự án.

## 14. Sai sót thường gặp và cách phòng tránh

| Sai sót | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ ghi pass/fail ở cấp test | Không biết bước nào tạo ra sai lệch | Ghi kết quả thực tế ở từng bước |
| Ghi “OK”, “lỗi” hoặc “không đúng” | Không đủ thông tin để tái hiện hoặc triage | Nêu giá trị, trạng thái, thông báo và khác biệt cụ thể |
| Chỉ ghi kết quả sau khi chạy xong | Dễ quên chi tiết hoặc gán nhầm bước | Ghi ngay sau mỗi bước |
| Sửa expected result khi thấy kết quả khác | Che giấu sai lệch hoặc thay đổi tiêu chí giữa lần chạy | Giữ nguyên test case revision và đề nghị cập nhật riêng |
| Đánh dấu các bước chưa chạy là fail | Làm sai số liệu và khó xác định phạm vi thực thi | Dùng Not Run, Blocked hoặc Aborted theo nguyên nhân |
| Không ghi build và môi trường | Không thể xác định đối tượng đã kiểm tra | Lưu metadata baseline ở cấp execution |
| Chỉ đính kèm ảnh mà không liên kết step | Người xem không biết ảnh chứng minh điều gì | Gắn Artifact ID/URI với step hoặc execution |
| Retry rồi ghi đè lần chạy trước | Mất lịch sử và không so sánh được kết quả | Tạo execution/attempt mới và liên kết lần cũ |
| Mở defect mà thiếu actual result | Người phát triển phải hỏi lại hoặc tái hiện từ đầu | Ghi expected, actual, dữ liệu, môi trường và bằng chứng |
| Không ghi sai lệch thao tác | Kết quả có thể bị hiểu là test chạy đúng kịch bản | Ghi hành động thực tế và lý do thay đổi |
| Đưa secret vào screenshot hoặc log | Rò rỉ thông tin qua artifact | Che dữ liệu nhạy cảm và kiểm soát quyền truy cập |

## 15. Checklist ghi nhận bước và kết quả thực tế

**Trước khi chạy**

- [ ] Đã chọn đúng Test Case ID và revision được phê duyệt.
- [ ] Đã tạo hoặc mở đúng Test Run ID và Execution ID.
- [ ] Đã xác minh build, môi trường, cấu hình và nền tảng.
- [ ] Đã kiểm tra tiền điều kiện, dữ liệu và quyền truy cập.
- [ ] Đã chuẩn bị nơi lưu evidence và quy tắc đặt tên.

**Trong khi chạy**

- [ ] Đã thực hiện đúng hành động của từng bước.
- [ ] Đã ghi actual result ngay sau khi quan sát.
- [ ] Đã so sánh actual với expected và gán trạng thái đúng.
- [ ] Đã lưu evidence và liên kết với step tương ứng.
- [ ] Đã ghi rõ các bước blocked, skipped, aborted hoặc not run cùng lý do.
- [ ] Đã ghi lại mọi sai lệch so với test case và dữ liệu đã dùng.

**Khi hoàn tất**

- [ ] Đã tổng hợp trạng thái execution theo quy tắc của dự án.
- [ ] Đã liên kết defect hoặc blocker với step và bằng chứng liên quan.
- [ ] Đã ghi thời điểm kết thúc và người thực thi.
- [ ] Đã giữ lịch sử khi chạy lại bằng execution/attempt mới.
- [ ] Đã kiểm tra artifact có thể truy cập và không chứa secret.
- [ ] Báo cáo thể hiện đầy đủ pass, fail, blocked, skipped và not run.

Ghi nhận bước đã chạy cùng kết quả thực tế biến hoạt động kiểm thử thủ công thành bằng chứng có thể xem xét và tái lập. Khi mỗi bước giữ nguyên hành động, kết quả mong đợi, quan sát thực tế, trạng thái và liên kết bằng chứng, nhóm có thể xác định chính xác nơi phát sinh sai lệch, quản lý defect tốt hơn và đưa ra báo cáo phản ánh đúng phạm vi đã thực thi.
