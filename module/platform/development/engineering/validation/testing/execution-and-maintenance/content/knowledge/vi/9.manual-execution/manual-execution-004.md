# Phân biệt pass, fail, blocked và not run

Khi thực thi kiểm thử thủ công, mỗi test case cần có trạng thái thể hiện chính xác điều gì đã xảy ra trong lần chạy. Bốn trạng thái thường gặp là **Pass**, **Fail**, **Blocked** và **Not Run**. Chúng trả lời những câu hỏi khác nhau: kiểm tra có đạt kỳ vọng không, có quan sát thấy sai lệch không, có điều kiện nào ngăn việc kiểm tra không, hay test chưa được thực hiện?

Gán trạng thái đúng giúp nhóm đánh giá phạm vi đã kiểm tra, xác định defect, nhận diện phụ thuộc đang cản trở và quyết định bước tiếp theo. Nếu một test chưa chạy bị ghi thành Pass, báo cáo sẽ phóng đại mức độ xác minh. Nếu một test bị chặn bởi môi trường bị ghi thành Fail, nhóm có thể điều tra nhầm sản phẩm. Nếu một sai lệch đã được quan sát bị ghi thành Blocked, defect có thể bị che khuất.

Trạng thái phải dựa trên những gì người kiểm thử thực sự đã làm và bằng chứng thu thập được. Nó không phải đánh giá cảm tính về chất lượng sản phẩm và cũng không tự quyết định có phát hành được hay không.

## Kết quả học tập

Sau bài học, người học có thể:

- Giải thích ý nghĩa và điều kiện gán Pass, Fail, Blocked và Not Run.
- Phân biệt một test đã thực thi nhưng không đạt với test không thể thực thi.
- Ghi nhận trạng thái dựa trên bước kiểm tra, kết quả mong đợi và kết quả thực tế.
- Xử lý các tình huống phụ thuộc môi trường, dữ liệu, quyền truy cập hoặc thiết bị.
- Ghi lý do, bằng chứng và hành động tiếp theo cho từng trạng thái.
- Tổng hợp kết quả mà không làm sai lệch tỷ lệ đạt hoặc phạm vi kiểm thử.

## 1. Trạng thái test case trong một đợt kiểm thử

Một test case mô tả điều kiện ban đầu, các bước thực hiện và kết quả mong đợi để xác minh một hành vi cụ thể. Trong một đợt kiểm thử, test case được chọn vào phạm vi dự kiến và sau đó có thể được thực thi, bị ngăn cản hoặc chưa được thực hiện.

Bốn trạng thái cơ bản:

| Trạng thái | Ý nghĩa | Điều đã xảy ra |
|---|---|---|
| **Pass** | Kết quả thực tế đáp ứng toàn bộ tiêu chí cần kiểm tra | Test đã được thực hiện và có đủ bằng chứng cho thấy hành vi đạt kỳ vọng |
| **Fail** | Kết quả thực tế không đáp ứng một hoặc nhiều tiêu chí bắt buộc | Test đã được thực hiện đủ để quan sát sai lệch |
| **Blocked** | Không thể tiếp tục hoặc hoàn tất kiểm tra do một điều kiện phụ thuộc chưa sẵn sàng | Người kiểm thử đã xác định trở ngại khiến kết quả chưa thể được kết luận |
| **Not Run** | Test chưa được thực hiện trong lần chạy này | Chưa có kết quả thực thi để đánh giá |

Có thể dùng câu hỏi nhanh sau:

- Đã thực hiện các bước và kết quả khớp kỳ vọng chưa? Nếu có, **Pass**.
- Đã thực hiện và quan sát thấy kết quả khác kỳ vọng chưa? Nếu có, **Fail**.
- Muốn thực hiện nhưng bị một điều kiện bên ngoài hoặc tiên quyết ngăn cản? **Blocked**.
- Chưa bắt đầu test trong lần chạy này? **Not Run**.

Không nên gán trạng thái chỉ dựa vào việc test có được mở trong công cụ quản lý hay không. Người kiểm thử cần xem test đã thực sự đi đến bước xác minh nào, điều kiện có hợp lệ không và bằng chứng cho phép kết luận điều gì.

## 2. Pass: kiểm tra đạt kỳ vọng

Pass nghĩa là test đã được thực hiện trong điều kiện phù hợp và tất cả tiêu chí bắt buộc của test case đều đạt. Kết quả thực tế phải khớp với kết quả mong đợi ở những điểm mà test được thiết kế để xác minh.

Ví dụ, test kiểm tra người dùng hợp lệ có thể đăng nhập:

1. Mở trang đăng nhập trên môi trường đã chỉ định.
2. Nhập tài khoản kiểm thử đang hoạt động và mật khẩu hợp lệ.
3. Gửi yêu cầu đăng nhập.
4. Xác minh người dùng được chuyển đến trang phù hợp và thông tin phiên được thiết lập đúng.

Nếu tất cả bước và tiêu chí đều đạt, test có thể được ghi Pass.

### 2.1. Điều kiện để gán Pass

Trước khi chọn Pass, cần xác nhận:

- Đúng test case, phiên bản và phạm vi đang được thực thi.
- Môi trường, build, cấu hình và dữ liệu ban đầu phù hợp.
- Các bước bắt buộc đã được thực hiện đầy đủ.
- Kết quả thực tế khớp kết quả mong đợi.
- Không có bước bắt buộc nào bị bỏ qua mà chưa được xử lý theo quy tắc.
- Có bằng chứng đủ để người khác hiểu và kiểm tra lại kết luận.

Nếu test có nhiều assertion hoặc nhiều bước bắt buộc, tất cả đều phải đạt. Một phần đạt không đủ để đánh dấu toàn bộ test case là Pass.

### 2.2. Pass không có nghĩa sản phẩm không còn lỗi

Pass chỉ chứng minh hành vi đã kiểm tra đạt trong điều kiện cụ thể. Nó không chứng minh:

- Những luồng chưa nằm trong test case cũng hoạt động đúng.
- Mọi loại dữ liệu, người dùng, thiết bị hoặc trình duyệt đều đã được kiểm tra.
- Hiệu năng, bảo mật và khả năng phục hồi đều đáp ứng yêu cầu nếu các thuộc tính đó chưa được kiểm tra.
- Không còn defect ở khu vực khác của sản phẩm.

Vì vậy, báo cáo cần đặt số lượng Pass bên cạnh phạm vi, build, môi trường và những test chưa thực hiện. Không nên dùng câu “sản phẩm không có lỗi” chỉ vì một nhóm test đã đạt.

### 2.3. Bằng chứng cho Pass

Bằng chứng có thể là ảnh chụp màn hình, log, dữ liệu phản hồi, bản ghi trạng thái, kết quả truy vấn đã được cho phép hoặc chữ ký xác nhận theo quy trình. Không phải test nào cũng cần ảnh chụp; hãy lưu bằng chứng phù hợp với hành vi đang kiểm tra.

Ví dụ, test phân quyền có thể cần ghi lại vai trò tài khoản, tài nguyên được truy cập và mã phản hồi. Test giao diện có thể cần ảnh chụp trạng thái sau thao tác. Bằng chứng phải gắn với lần chạy và tránh chứa mật khẩu, token hoặc thông tin cá nhân không cần thiết.

## 3. Fail: đã thực hiện và quan sát sai lệch

Fail nghĩa là test đã được thực hiện đủ để đánh giá một hoặc nhiều tiêu chí, nhưng kết quả thực tế không khớp với kết quả mong đợi. Sai lệch có thể là nội dung, trạng thái, mã phản hồi, phép tính, quyền truy cập, thông báo hoặc hành vi thời gian.

Ví dụ, test yêu cầu người dùng không có quyền quản trị không thể xóa tài khoản. Người kiểm thử đăng nhập bằng tài khoản thường, gọi thao tác xóa và nhận phản hồi thành công; tài khoản bị xóa. Kết quả này trái với kỳ vọng, nên test là Fail và cần được ghi nhận để phân tích.

### 3.1. Điều kiện để gán Fail

Gán Fail khi:

- Test đã đi đến bước có thể quan sát hành vi cần kiểm tra.
- Kết quả thực tế khác một tiêu chí bắt buộc.
- Sai lệch có thể mô tả cụ thể và gắn với bước thực hiện.
- Có đủ thông tin để phân biệt điều đã quan sát với giả thuyết về nguyên nhân.

Không cần phải biết ngay nguyên nhân gốc mới được ghi Fail. Trạng thái test mô tả kết quả thực thi; việc xác định lỗi nằm ở sản phẩm, dữ liệu, cấu hình hay môi trường là bước phân tích tiếp theo.

### 3.2. Fail không tự động đồng nghĩa với defect sản phẩm

Một test thất bại có thể xuất phát từ nhiều nguyên nhân:

- Defect trong mã hoặc cấu hình sản phẩm.
- Dữ liệu đầu vào sai hoặc trạng thái ban đầu không đúng.
- Test case hoặc kết quả mong đợi đã lỗi thời.
- Môi trường có vấn đề nhưng vẫn trả về một kết quả có thể quan sát.
- Thao tác kiểm thử không đúng hướng dẫn.

Nếu người kiểm thử đã gửi yêu cầu và nhận kết quả trái với kỳ vọng, hãy ghi nhận Fail trước, sau đó phân tích nguyên nhân. Nếu phát hiện test không thể được thực hiện trong điều kiện hợp lệ, chẳng hạn ứng dụng chưa khởi động nên không thể truy cập chức năng, trạng thái phù hợp có thể là Blocked thay vì Fail. Cần mô tả chính xác điểm mà việc thực thi dừng lại.

### 3.3. Ghi nhận Fail có thể hành động được

Một ghi nhận Fail nên bao gồm:

- Test ID, tên test và phiên bản test case.
- Build, revision, môi trường và cấu hình.
- Tài khoản hoặc loại dữ liệu kiểm thử cần thiết để tái hiện.
- Bước cụ thể xảy ra sai lệch.
- Kết quả mong đợi và kết quả thực tế.
- Bằng chứng như ảnh, log, request/response hoặc trace đã làm sạch.
- Tần suất tái hiện, nếu đã kiểm tra.
- Mã defect liên kết hoặc trạng thái chờ phân tích.

Mô tả “không hoạt động” không đủ để nhóm phát triển bắt đầu điều tra. Mô tả “tài khoản có role viewer nhận HTTP 200 khi gọi API xóa báo cáo; báo cáo bị xóa thay vì trả về 403” cung cấp hành vi, điều kiện và sai lệch rõ ràng hơn.

## 4. Blocked: có ý định kiểm tra nhưng bị ngăn cản

Blocked nghĩa là người kiểm thử không thể thực hiện hoặc hoàn tất test do một điều kiện tiên quyết hay phụ thuộc không sẵn sàng. Test chưa tạo ra đủ kết quả để kết luận Pass hoặc Fail cho phần hành vi cần kiểm tra.

Các nguyên nhân phổ biến:

- Môi trường kiểm thử không truy cập được hoặc chưa triển khai đúng build.
- Dịch vụ phụ thuộc, API đối tác hoặc hệ thống giả lập không sẵn sàng.
- Tài khoản cần thiết chưa được cấp hoặc thiếu quyền.
- Dữ liệu đầu vào bắt buộc chưa được tạo hoặc không thể khôi phục.
- Thiết bị, trình duyệt hoặc phần cứng cần thiết không khả dụng.
- Lỗi cấu hình hoặc hạ tầng khiến không thể đến bước thực hiện hành vi.
- Một test tiên quyết thất bại và ngăn luồng phụ thuộc tiếp tục.

Ví dụ, test kiểm tra thanh toán bằng cổng giả lập cần một endpoint sandbox. Endpoint đang bảo trì nên người kiểm thử không thể gửi giao dịch. Test là Blocked vì chưa quan sát được hành vi xử lý thanh toán.

### 4.1. Thông tin cần ghi cho Blocked

Blocked cần có lý do cụ thể và hành động tiếp theo:

- Điều kiện nào đang thiếu hoặc không hoạt động?
- Test dừng ở bước nào?
- Những bước nào chưa thể thực hiện?
- Trở ngại thuộc môi trường, dữ liệu, quyền, thiết bị hay phụ thuộc?
- Ai hoặc nhóm nào có thể giải quyết?
- Có cách thay thế được phê duyệt không?
- Khi nào cần thử lại hoặc đánh giá lại?

Ví dụ ghi nhận:

> **Blocked:** Không thể thực hiện bước 3 vì dịch vụ giả lập thanh toán trả lỗi kết nối. Chưa gửi được yêu cầu tạo giao dịch nên chưa đánh giá được kết quả nghiệp vụ. Nhóm phụ trách môi trường đang khôi phục endpoint; cần chạy lại test sau khi health check đạt.

Ghi nhận này giúp người nhận hiểu test chưa có kết luận và biết điều kiện để tiếp tục.

### 4.2. Blocked khác Fail

Điểm phân biệt là có hay không có kết quả quan sát được cho tiêu chí đang kiểm tra.

- Nếu ứng dụng nhận yêu cầu hợp lệ và trả về hành vi trái kỳ vọng, đó là Fail.
- Nếu người kiểm thử không thể gửi yêu cầu vì endpoint không sẵn sàng, đó là Blocked.
- Nếu ứng dụng trả lỗi vì chính hành vi xử lý lỗi đang được kiểm tra và kết quả khác kỳ vọng, đó có thể là Fail.
- Nếu lỗi xảy ra trước khi test có thể đi đến hành vi cần kiểm tra, đó thường là Blocked.

Ví dụ, test cần xác minh ứng dụng hiển thị thông báo thân thiện khi dịch vụ thanh toán từ chối giao dịch. Nếu dịch vụ trả về mã từ chối theo kịch bản và ứng dụng hiển thị sai thông báo, test là Fail. Nếu dịch vụ giả lập không khởi động nên không thể tạo phản hồi từ chối, test là Blocked.

### 4.3. Quản lý test bị Blocked

Blocked không nên trở thành trạng thái cuối vô thời hạn. Mỗi test bị chặn cần được xem xét:

1. Xác định owner của trở ngại.
2. Ghi điều kiện cần để tiếp tục.
3. Đặt thời điểm hoặc sự kiện đánh giá lại.
4. Khôi phục môi trường, dữ liệu hoặc quyền cần thiết.
5. Chạy lại test và cập nhật trạng thái theo kết quả mới.

Nếu trở ngại không thể được giải quyết trong đợt kiểm thử, người phụ trách cần đánh giá tác động đến phạm vi và rủi ro còn lại. Không được đổi Blocked thành Pass chỉ vì đã hết thời gian hoặc vì nhóm cần đóng đợt kiểm thử.

## 5. Not Run: chưa thực hiện trong lần chạy này

Not Run nghĩa là test case chưa được thực thi. Không có kết quả hành vi nào được quan sát trong lần chạy hiện tại. Trạng thái này thường xuất hiện khi:

- Test nằm trong kế hoạch nhưng chưa đến lượt.
- Thời gian hoặc nguồn lực của đợt kiểm thử không đủ.
- Nhóm ưu tiên test khác theo đánh giá rủi ro.
- Phạm vi bị điều chỉnh trước khi test bắt đầu.
- Build hoặc đợt kiểm thử kết thúc trước khi test được thực hiện.
- Test được lên lịch cho giai đoạn hoặc môi trường khác.

Ví dụ, test kiểm tra tương thích trên một thiết bị cụ thể nằm trong kế hoạch nhưng thiết bị chưa được đưa vào phiên kiểm thử. Nếu người kiểm thử chưa bắt đầu test và chưa có một trở ngại phát sinh trong lúc thực hiện, trạng thái là Not Run.

### 5.1. Ghi lý do Not Run

Not Run không nên là một ô trống không lời giải thích. Hãy ghi lý do và tác động:

- Vì sao test chưa được thực hiện?
- Test có còn nằm trong phạm vi không?
- Có thể chuyển sang đợt tiếp theo không?
- Việc chưa chạy có ảnh hưởng đến quyết định phát hành không?
- Ai quyết định hoãn hoặc loại test khỏi lần chạy?

Ví dụ:

> **Not Run:** Kiểm thử tương thích trên trình duyệt phiên bản cũ chưa được thực hiện vì thiết bị kiểm tra không nằm trong lịch cấp phát của đợt này. Test vẫn thuộc phạm vi hỗ trợ và được chuyển sang đợt regression trước phát hành.

Nếu test đã được loại khỏi phạm vi theo quyết định chính thức, hãy ghi quyết định hoặc liên kết tương ứng. Nếu công cụ quản lý có trạng thái riêng như Out of Scope hoặc Deferred, dùng đúng quy ước của dự án thay vì gộp mọi trường hợp vào Not Run.

### 5.2. Not Run khác Blocked

- **Not Run:** test chưa được bắt đầu.
- **Blocked:** test được lên kế hoạch thực hiện nhưng một điều kiện ngăn cản việc tiếp tục hoặc hoàn tất.

Ví dụ, nếu nhóm chưa lên lịch chạy test trên thiết bị iOS thì test là Not Run. Nếu thiết bị đã được cấp nhưng không thể khởi động hoặc kết nối trong lúc thực hiện, test là Blocked.

Việc phân biệt giúp nhóm biết cần bổ sung lịch và nguồn lực hay cần khắc phục một trở ngại cụ thể.

## 6. So sánh nhanh bốn trạng thái

| Câu hỏi | Pass | Fail | Blocked | Not Run |
|---|---|---|---|---|
| Test đã bắt đầu chưa? | Có | Có | Có ý định thực hiện; có thể đã bắt đầu setup | Chưa |
| Hành vi mục tiêu đã được kiểm tra chưa? | Có | Đã đủ để quan sát sai lệch | Chưa thể kiểm tra hoặc hoàn tất | Chưa |
| Có kết quả thực tế để so sánh không? | Có, khớp kỳ vọng | Có, khác kỳ vọng | Không đủ để kết luận hành vi mục tiêu | Không |
| Có defect được xác nhận không? | Không từ kết quả test này | Có thể có; cần triage | Chưa thể kết luận từ test này | Chưa có kết quả |
| Hành động tiếp theo | Lưu bằng chứng, tiếp tục phạm vi | Phân tích, tạo/liên kết defect, xác nhận bản sửa | Gỡ trở ngại và chạy lại | Lên lịch, loại khỏi phạm vi có phê duyệt hoặc ghi nhận rủi ro |

Một cách nhớ ngắn gọn:

- Pass: đã kiểm tra và đạt.
- Fail: đã kiểm tra và sai.
- Blocked: muốn kiểm tra nhưng bị cản trở.
- Not Run: chưa kiểm tra.

## 7. Xử lý test có nhiều bước hoặc kết quả một phần

Một test case có thể gồm nhiều bước. Có trường hợp một số bước đầu đạt nhưng một bước sau bị chặn; cũng có trường hợp một sai lệch đã được quan sát trước khi một bước tiếp theo không thể thực hiện.

Nên ghi trạng thái ở cấp bước nếu công cụ hỗ trợ, rồi xác định trạng thái tổng thể theo quy tắc của dự án.

### 7.1. Có sai lệch bắt buộc đã được quan sát

Nếu một tiêu chí bắt buộc đã thất bại và đủ bằng chứng, test tổng thể thường là Fail, ngay cả khi các bước sau không thể tiếp tục. Ghi rõ bước nào Fail và bước nào chưa thực hiện hoặc bị chặn. Không được xóa sai lệch đã quan sát bằng cách đổi toàn bộ test thành Blocked.

### 7.2. Không có sai lệch nhưng bị chặn trước khi hoàn tất

Nếu các bước đã chạy đều đạt nhưng một điều kiện phụ thuộc ngăn việc kiểm tra tiêu chí cuối cùng, test tổng thể chưa thể là Pass. Thường nên ghi Blocked và mô tả phần đã hoàn tất cùng phần chưa thể xác minh.

### 7.3. Chỉ một phần phạm vi được thực hiện

Nếu test case gom nhiều hành vi độc lập, cân nhắc tách thành các test case nhỏ hơn. Ví dụ, “quản lý tài khoản” có thể gồm cập nhật hồ sơ, đổi mật khẩu và khóa tài khoản. Một test tổng hợp quá rộng khiến trạng thái khó diễn giải khi chỉ một hành vi gặp trở ngại.

Nếu không thể tách ngay, ghi trạng thái từng bước, kết quả từng tiêu chí và quy tắc xác định trạng thái tổng. Người đọc phải biết phần nào đã được xác minh và phần nào còn thiếu bằng chứng.

## 8. Trạng thái test và trạng thái defect là hai việc khác nhau

Trạng thái test case mô tả kết quả thực thi. Trạng thái defect mô tả vòng đời của một vấn đề được ghi nhận. Hai trạng thái có liên quan nhưng không nên dùng thay thế cho nhau.

Ví dụ:

- Test Fail có thể tạo defect mới ở trạng thái Open.
- Defect được chuyển sang In Progress khi lập trình viên điều tra hoặc sửa.
- Defect được chuyển sang Fixed khi bản sửa đã sẵn sàng để xác nhận.
- Người kiểm thử chạy lại test trên build mới; nếu đạt, test lần chạy mới là Pass và defect có thể được chuyển sang Closed theo quy trình.
- Nếu test vẫn sai, test lần chạy mới là Fail và defect có thể được mở lại.

Không nên đổi trạng thái của lần chạy cũ từ Fail thành Pass sau khi bản sửa được đưa vào. Hãy giữ lịch sử: lần chạy trước Fail trên build cũ, lần xác nhận sau Pass trên build mới. Lịch sử này giúp truy vết phiên bản, thời điểm và bằng chứng.

Một test Fail cũng chưa chắc tạo defect sản phẩm. Nếu triage xác định nguyên nhân là test case lỗi thời, dữ liệu sai hoặc môi trường không hợp lệ, hãy ghi kết luận và liên kết công việc sửa test hoặc môi trường tương ứng. Không nên tạo defect sản phẩm chỉ để có nơi lưu mọi thất bại.

## 9. Quy trình gán trạng thái khi thực thi thủ công

Người kiểm thử có thể áp dụng quy trình sau cho từng test case:

1. **Xác nhận phạm vi:** kiểm tra test ID, phiên bản, build, môi trường và điều kiện tiên quyết.
2. **Kiểm tra khả năng thực thi:** nếu chưa thể bắt đầu vì phụ thuộc không sẵn sàng, ghi Blocked và mô tả trở ngại.
3. **Thực hiện từng bước:** làm theo test case, không tự ý bỏ bước bắt buộc.
4. **So sánh kết quả:** ghi kết quả thực tế so với kỳ vọng ở từng điểm kiểm tra.
5. **Gán trạng thái:** Pass nếu tất cả tiêu chí đạt; Fail nếu có sai lệch bắt buộc; Blocked nếu chưa thể hoàn tất do trở ngại; Not Run nếu chưa thực hiện.
6. **Lưu bằng chứng:** liên kết ảnh, log, dữ liệu hoặc ghi chú cần thiết.
7. **Ghi hành động tiếp theo:** tiếp tục, tạo defect, gỡ blocker, lên lịch lại hoặc chuyển cấp rủi ro.
8. **Rà soát trước khi đóng đợt:** kiểm tra test còn Not Run hoặc Blocked và tác động của chúng.

~~~mermaid
flowchart TD
    A["Chọn test case trong phạm vi"] --> B{"Đã bắt đầu thực hiện?"}
    B -->|Chưa| C["Not Run và ghi lý do"]
    B -->|Rồi| D{"Điều kiện tiên quyết sẵn sàng?"}
    D -->|Không| E["Blocked và ghi trở ngại"]
    D -->|Có| F["Thực hiện các bước kiểm tra"]
    F --> G{"Có sai lệch bắt buộc?"}
    G -->|Có| H["Fail và lưu bằng chứng"]
    G -->|Không| I{"Đã hoàn tất mọi tiêu chí?"}
    I -->|Có| J["Pass và lưu bằng chứng"]
    I -->|Không, bị ngăn cản| E
    C --> K["Cập nhật báo cáo và hành động tiếp theo"]
    E --> K
    H --> K
    J --> K
~~~

Sơ đồ là hướng dẫn ra quyết định tổng quát. Nếu một test đã quan sát thấy sai lệch trước khi bị chặn ở bước sau, cần giữ trạng thái Fail ở cấp test hoặc ghi rõ kết quả từng bước theo quy ước của dự án.

## 10. Ví dụ thực tế trong một đợt kiểm thử

Giả sử nhóm kiểm thử thủ công một bản phát hành của hệ thống bán hàng. Phạm vi gồm đăng nhập, tìm kiếm sản phẩm, thanh toán, hoàn tiền và kiểm tra tương thích trình duyệt.

| Test case | Tình huống | Kết quả quan sát | Trạng thái | Hành động tiếp theo |
|---|---|---|---|---|
| TC-LOGIN-01 | Đăng nhập bằng tài khoản hợp lệ | Đăng nhập thành công và hiển thị trang chủ đúng | Pass | Lưu bằng chứng phiên đăng nhập |
| TC-ORDER-07 | Khách hàng không có quyền hủy đơn của người khác | API vẫn hủy đơn thành công | Fail | Tạo defect bảo mật, lưu request/response đã làm sạch |
| TC-PAY-04 | Thanh toán qua sandbox | Endpoint sandbox không truy cập được trước khi gửi giao dịch | Blocked | Báo nhóm môi trường, chạy lại khi dịch vụ sẵn sàng |
| TC-BROWSER-09 | Kiểm tra trên trình duyệt cũ | Chưa được lên lịch trong phiên kiểm thử hiện tại | Not Run | Ghi vào phạm vi chưa thực hiện và lên lịch bổ sung |

Bốn trạng thái cung cấp bốn loại thông tin khác nhau. TC-LOGIN-01 có bằng chứng hành vi đạt. TC-ORDER-07 có sai lệch đã quan sát và cần triage. TC-PAY-04 chưa thể kết luận về xử lý thanh toán vì phụ thuộc chưa sẵn sàng. TC-BROWSER-09 chưa có lần thực thi nào.

Khi tổng hợp báo cáo, nhóm không nên gộp Blocked và Not Run thành Pass hoặc bỏ chúng khỏi phần phạm vi. Chúng thể hiện những khoảng trống bằng chứng cần được xem xét trước khi quyết định phát hành.

## 11. Báo cáo kết quả và cách tính chỉ số

Báo cáo nên thể hiện số lượng của từng trạng thái riêng biệt. Ví dụ:

| Chỉ số | Số lượng |
|---|---:|
| Tổng test được chọn vào phạm vi | 40 |
| Pass | 28 |
| Fail | 4 |
| Blocked | 5 |
| Not Run | 3 |

Trong ví dụ này, 40 test đã được phân loại đầy đủ: 28 + 4 + 5 + 3 = 40.

Có thể tính một số chỉ số, nhưng phải nêu rõ mẫu số:

- **Tỷ lệ đạt trong các test đã có kết quả:** Pass / (Pass + Fail). Với ví dụ trên, tỷ lệ là 28 / 32 = 87,5%.
- **Tỷ lệ thực thi có kết quả:** (Pass + Fail) / Tổng test trong phạm vi. Với ví dụ trên, tỷ lệ là 32 / 40 = 80%.
- **Tỷ lệ Blocked:** Blocked / Tổng test trong phạm vi. Với ví dụ trên, tỷ lệ là 5 / 40 = 12,5%.
- **Tỷ lệ Not Run:** Not Run / Tổng test trong phạm vi. Với ví dụ trên, tỷ lệ là 3 / 40 = 7,5%.

Các công cụ hoặc tổ chức có thể định nghĩa execution rate khác nhau, chẳng hạn tính test đã bắt đầu nhưng bị Blocked vào nhóm đã thử thực thi. Nếu dùng cách tính đó, cần công bố quy tắc và giữ số lượng từng trạng thái để người đọc tự đối chiếu. Không được thay đổi mẫu số giữa các báo cáo mà không giải thích.

Tỷ lệ Pass cao không tự chứng minh phạm vi kiểm thử đầy đủ. Một đợt có 100% Pass nhưng còn nhiều test Not Run hoặc Blocked vẫn có khoảng trống đáng kể. Hãy đọc tỷ lệ cùng số lượng, mức độ quan trọng của test, defect mở và lý do chưa thực hiện.

## 12. Khi nào cần chạy lại test?

Test cần được chạy lại khi điều kiện ban đầu đã được khôi phục hoặc có thay đổi liên quan:

- **Sau khi sửa defect:** chạy lại test đã phát hiện lỗi trên build chứa bản sửa.
- **Sau khi khắc phục blocker:** chạy test bị Blocked khi môi trường, quyền, dữ liệu hoặc dịch vụ đã sẵn sàng.
- **Sau khi bổ sung nguồn lực:** lên lịch chạy test Not Run nếu chúng vẫn nằm trong phạm vi.
- **Sau thay đổi cấu hình hoặc dữ liệu:** đánh giá test chịu ảnh hưởng và chạy lại phù hợp.
- **Khi kết quả không tái lập:** giữ kết quả lần đầu, điều tra điều kiện và chạy lại có kiểm soát.

Mỗi lần chạy lại phải tạo một bản ghi thực thi mới hoặc một lịch sử mới theo công cụ đang dùng. Ghi build, thời gian, môi trường và bằng chứng của lần chạy mới. Không ghi đè lịch sử để biến một lần Fail cũ thành Pass.

Với flaky test, cần lưu cả lần chạy đầu và lần chạy lại. Nếu lần đầu Fail nhưng lần sau Pass trong cùng điều kiện, test không tự động trở thành Pass ổn định; nhóm cần điều tra tính không nhất quán và ghi nhận rủi ro.

## 13. Các tình huống dễ gán nhầm trạng thái

### 13.1. Trang không tải được

Nếu test nhằm xác minh trang hiển thị thông báo khi API nghiệp vụ trả lỗi và API đã trả đúng lỗi nhưng trang hiển thị sai, đó là Fail. Nếu máy kiểm thử không kết nối được môi trường nên trang chưa tải, test chức năng có thể là Blocked.

### 13.2. Thiếu dữ liệu đầu vào

Nếu test chưa bắt đầu vì fixture hoặc dữ liệu tiên quyết chưa được cấp, có thể ghi Blocked khi nhóm đã cố gắng thực hiện nhưng bị ngăn cản. Nếu test đơn giản chưa được lên lịch hoặc chưa đến lượt, ghi Not Run. Nếu dữ liệu được tạo nhưng sản phẩm xử lý sai dữ liệu hợp lệ, ghi Fail.

### 13.3. Người kiểm thử thao tác sai

Nếu người kiểm thử nhập sai dữ liệu hoặc bỏ qua bước bắt buộc, kết quả không phải bằng chứng hợp lệ về sản phẩm. Hãy ghi nhận lần chạy không hợp lệ theo quy ước công cụ, thực hiện lại đúng quy trình và không gán Pass. Nếu công cụ chỉ có bốn trạng thái, cần ghi rõ lý do trong phần ghi chú và thống nhất cách phân loại với người quản lý kiểm thử.

### 13.4. Test case lỗi thời

Nếu yêu cầu đã thay đổi nhưng test case chưa cập nhật, không nên lập tức coi sản phẩm Fail theo kỳ vọng cũ. Ghi nhận rằng test case cần được xem xét; trạng thái thực thi phải phản ánh việc test có được thực hiện hợp lệ hay không. Nếu không thể đánh giá do đặc tả mâu thuẫn, có thể Blocked để chờ làm rõ, đồng thời tạo công việc cập nhật test case.

### 13.5. Một bước không liên quan bị bỏ qua

Nếu bước đó không còn bắt buộc theo phiên bản test case hiện hành, cập nhật test case theo quy trình và ghi phiên bản. Nếu bước vẫn bắt buộc nhưng người kiểm thử chủ động bỏ qua, test không đủ điều kiện Pass. Tùy tình huống, kết quả có thể là Blocked hoặc Not Run cho phần chưa thực hiện; phải ghi rõ lý do và phạm vi còn thiếu.

## 14. Những sai lầm thường gặp

- **Đánh dấu Pass khi chỉ kiểm tra được một phần:** tạo cảm giác phạm vi đã được xác minh đầy đủ.
- **Đánh dấu Fail khi môi trường không sẵn sàng:** trộn lỗi hạ tầng với sai lệch sản phẩm.
- **Dùng Blocked cho mọi test chưa chạy:** làm mất phân biệt giữa trở ngại đã gặp và test chưa được bắt đầu.
- **Để Not Run không có lý do:** người nhận không biết test bị quên, hoãn hay loại khỏi phạm vi.
- **Đổi trạng thái cũ sau khi sửa lỗi:** làm mất lịch sử và không thể truy vết build.
- **Không lưu bằng chứng:** nhóm khác không thể xác nhận hoặc tái hiện kết quả.
- **Gộp Blocked và Not Run vào mẫu số Pass:** làm sai lệch chỉ số.
- **Retry đến khi đạt rồi xóa lần Fail đầu:** che giấu flaky test hoặc điều kiện môi trường không ổn định.
- **Tạo defect cho mọi test Fail mà không triage:** có thể sinh defect sai đối tượng hoặc trùng lặp.
- **Không có owner cho blocker:** test bị chặn kéo dài mà không ai chịu trách nhiệm giải quyết.

Một báo cáo tốt luôn thể hiện điều đã quan sát, điều chưa thể xác minh và hành động cần tiếp theo. Nếu chưa đủ thông tin, hãy nói rõ điều chưa biết thay vì tự suy đoán nguyên nhân.

## Checklist gán trạng thái và bàn giao

- [ ] Đúng test case, phiên bản, build và môi trường đã được xác nhận.
- [ ] Điều kiện tiên quyết và dữ liệu ban đầu đã được kiểm tra.
- [ ] Pass chỉ được gán khi mọi tiêu chí bắt buộc đạt.
- [ ] Fail có bước sai lệch, kết quả mong đợi và thực tế rõ ràng.
- [ ] Blocked có trở ngại cụ thể, owner và điều kiện chạy lại.
- [ ] Not Run có lý do và quyết định hoặc kế hoạch tiếp theo.
- [ ] Test nhiều bước có trạng thái từng bước khi cần.
- [ ] Bằng chứng được liên kết với test ID và lần chạy.
- [ ] Defect được quản lý riêng với trạng thái test.
- [ ] Lịch sử lần chạy cũ được giữ nguyên khi chạy lại.
- [ ] Báo cáo tách riêng Pass, Fail, Blocked và Not Run.
- [ ] Mẫu số của các tỷ lệ được công bố rõ.
- [ ] Test quan trọng bị Blocked hoặc Not Run được đưa vào đánh giá rủi ro.
- [ ] Có người chịu trách nhiệm cho hành động tiếp theo.

## Kết luận

Pass xác nhận các tiêu chí của test đã đạt; Fail ghi nhận sai lệch đã quan sát; Blocked cho biết một trở ngại ngăn việc kiểm tra hoặc hoàn tất; Not Run cho biết test chưa được thực hiện trong lần chạy. Ghi đúng trạng thái giúp báo cáo phản ánh trung thực bằng chứng và khoảng trống kiểm thử. Khi mỗi trạng thái có lý do, bằng chứng và hành động tiếp theo, nhóm có thể phân tích defect, khôi phục điều kiện, lập lịch chạy lại và đưa ra quyết định dựa trên phạm vi đã thực sự được xác minh.
