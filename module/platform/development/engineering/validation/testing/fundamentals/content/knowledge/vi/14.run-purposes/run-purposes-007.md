# Chạy lại một ca kiểm thử và ý nghĩa của điều kiện tái hiện

Khi một ca kiểm thử thất bại, phản ứng đầu tiên thường là chạy lại để xem lỗi có xuất hiện lần nữa hay không. Đây là bước hữu ích, nhưng kết quả chạy lại chỉ có ý nghĩa khi nhóm hiểu **mục đích của lần chạy**, giữ được bằng chứng ban đầu và kiểm soát những điều kiện có thể ảnh hưởng đến kết quả. Nếu chỉ bấm chạy liên tục cho đến khi thấy Pass, nhóm có thể che khuất một lỗi không ổn định và đưa ra kết luận sai về chất lượng.

Một failure có thể tái hiện mỗi lần, chỉ xuất hiện trong một số điều kiện, hoặc biến mất khi môi trường thay đổi. Vì vậy, người kiểm thử cần biết điều gì đã xảy ra trước lần chạy, phần mềm và môi trường ở trạng thái nào, dữ liệu nào được sử dụng, thao tác diễn ra theo thứ tự nào và yếu tố nào đã thay đổi giữa các lần thử. Tập hợp các yếu tố cần thiết để làm cho hành vi sai xuất hiện được gọi là **điều kiện tái hiện**.

Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử. Người học thực hành thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào mục đích chạy lại một ca kiểm thử, cách tái hiện failure có kiểm soát và cách diễn giải kết quả khi lỗi xuất hiện không ổn định.

Sau bài học, người học có thể:

- Phân biệt chạy lại một ca kiểm thử, kiểm thử xác nhận sau sửa lỗi và kiểm thử hồi quy.
- Giải thích vì sao kết quả của một lần chạy lại không đủ để kết luận lỗi đã hết.
- Xác định các điều kiện tái hiện liên quan đến phiên bản, môi trường, cấu hình, dữ liệu, tài khoản, thời gian và thứ tự thao tác.
- Phân biệt lỗi tái hiện ổn định với lỗi không ổn định (intermittent/flaky) và đưa ra cách điều tra phù hợp.
- Xây dựng kịch bản tái hiện tối thiểu, giữ nguyên bằng chứng và thay đổi từng yếu tố có kiểm soát.
- Ghi nhận từng lần chạy, đánh giá kết quả và cập nhật defect dựa trên bằng chứng.
- Sử dụng chạy lại trong kiểm thử thủ công, tự động và pipeline mà không che khuất failure.
- Đánh giá rủi ro của lỗi khó tái hiện và xác định khi nào cần thêm bằng chứng hoặc chuyển cấp điều tra.

## 1. Chạy lại một ca kiểm thử là gì?

Chạy lại (rerun hoặc re-execution) là thực hiện lại một ca kiểm thử đã được chạy trước đó. Người kiểm thử có thể chạy lại để xác nhận một kết quả bất thường, kiểm tra khả năng tái hiện của failure, thu thập thêm dữ liệu chẩn đoán hoặc đánh giá ảnh hưởng sau một thay đổi.

Một ca kiểm thử thường xác định mục tiêu, tiền điều kiện, dữ liệu, các bước thực hiện và kết quả mong đợi. Khi chạy lại, nhóm cần biết những phần nào được giữ nguyên và những phần nào đã thay đổi. Nếu phiên bản phần mềm, dữ liệu hoặc môi trường thay đổi mà không được ghi nhận, kết quả mới có thể không còn so sánh trực tiếp với kết quả cũ.

Ví dụ, test case `TC-ENR-014` kiểm tra học viên đăng ký khóa học khi còn chỗ. Lần chạy đầu tiên trên build `B102` trả về thành công nhưng cơ sở dữ liệu không tạo bản ghi. Người kiểm thử chạy lại trên cùng build, cùng dữ liệu và cùng môi trường. Nếu lỗi xuất hiện lần nữa, nhóm có thêm bằng chứng về khả năng tái hiện. Nếu lần sau Pass, lần Fail đầu tiên vẫn là bằng chứng cần điều tra; kết quả Pass không tự xóa bỏ failure đã quan sát.

### 1.1. Những mục đích thường gặp

Chạy lại có thể phục vụ các mục tiêu khác nhau:

| Mục đích | Câu hỏi cần trả lời | Điều kiện cần kiểm soát |
| --- | --- | --- |
| Xác nhận kết quả bất thường | Failure vừa quan sát có xảy ra lần nữa không? | Giữ nguyên build, cấu hình, dữ liệu và bước chạy nếu có thể. |
| Đánh giá khả năng tái hiện | Có thể làm failure xuất hiện ổn định hoặc theo một xác suất nhất định không? | Lặp lại có ghi nhận, kiểm soát điều kiện và số lần chạy. |
| Chẩn đoán nguyên nhân | Yếu tố nào làm failure xuất hiện hoặc biến mất? | Thay đổi từng yếu tố, có giả thuyết và ghi lại từng lần thử. |
| Kiểm thử xác nhận sau sửa | Defect cụ thể đã được khắc phục chưa? | Dùng build có bản sửa, dữ liệu và bước tái hiện defect. |
| Kiểm thử hồi quy | Thay đổi có gây lỗi ở khu vực khác không? | Chọn bộ test theo phạm vi tác động và rủi ro. |
| Kiểm tra môi trường | Failure có liên quan đến cấu hình hoặc nền tảng cụ thể không? | So sánh môi trường và chỉ thay đổi biến cần điều tra. |

Không nên chạy lại mà không xác định mục tiêu. Nếu muốn xác nhận bản sửa, cần biết đang kiểm tra defect nào. Nếu muốn tìm nguyên nhân, cần thiết kế các lần chạy như một thí nghiệm có kiểm soát. Nếu muốn kiểm tra hồi quy, cần chọn phạm vi rộng hơn ca kiểm thử ban đầu.

## 2. Phân biệt rerun, retest và regression testing

Trong giao tiếp hằng ngày, nhóm có thể dùng từ “chạy lại” cho nhiều hoạt động. Để báo cáo chính xác, hãy phân biệt ba khái niệm sau:

| Hoạt động | Mục tiêu | Phiên bản thường dùng | Phạm vi |
| --- | --- | --- | --- |
| **Rerun / re-execution** | Thực hiện lại cùng ca kiểm thử để xác minh kết quả, đánh giá tái hiện hoặc điều tra. | Có thể là cùng build hoặc build khác; phải ghi rõ. | Thường là một ca hoặc một tập nhỏ. |
| **Confirmation testing / retesting** | Xác nhận defect cụ thể đã được sửa. | Build chứa bản sửa. | Ca kiểm thử đã phát hiện defect và các biến thể cần thiết để xác nhận. |
| **Regression testing** | Tìm tác động phụ do thay đổi lên phần đã hoạt động. | Build có thay đổi. | Các chức năng, thành phần và luồng có nguy cơ bị ảnh hưởng. |

Ví dụ: một test case thất bại vì người dùng có thể xem hồ sơ của tài khoản khác.

1. **Rerun trên build cũ:** chạy lại cùng test với điều kiện đã ghi để xem failure có tái hiện và thu thập thêm trace.
2. **Retest sau sửa:** chạy test trên build có bản sửa quyền truy cập để xác nhận truy cập trái phép bị từ chối.
3. **Regression:** kiểm tra thêm các vai trò hợp lệ, luồng xem hồ sơ của chính mình, API liên quan và các chức năng dùng chung cơ chế phân quyền.

Retest trả lời “lỗi cụ thể đã được sửa chưa?”. Regression trả lời “thay đổi có làm hỏng hành vi khác không?”. Một lần rerun có thể là bước kỹ thuật trong cả hai hoạt động, nhưng mục tiêu và phạm vi phải được ghi rõ.

### 2.1. Chạy lại trên cùng build và trên build mới

**Cùng build:** hữu ích khi muốn xác định failure có phụ thuộc vào thời điểm, dữ liệu, tải hoặc trạng thái môi trường hay không. Nếu mã nguồn và cấu hình ứng dụng không thay đổi mà kết quả lúc Fail lúc Pass, nhóm cần điều tra tính không ổn định.

**Build mới:** hữu ích khi kiểm tra tác động của bản sửa hoặc thay đổi. Tuy nhiên, nếu kết quả khác, không thể kết luận nguyên nhân chỉ là bản sửa; build mới có thể chứa nhiều thay đổi khác, cấu hình hoặc dữ liệu cũng có thể khác. Cần ghi rõ các khác biệt và dùng test xác nhận phù hợp.

Một báo cáo không nên chỉ ghi “đã chạy lại và Pass”. Nên ghi “đã chạy lại `TC-ENR-014` trên build `B103`, có bản sửa `commit ...`, môi trường staging phiên bản cấu hình X, dữ liệu được khởi tạo lại theo fixture Y; kết quả Pass trong lần chạy này”. Thông tin đó giúp người đọc hiểu điều gì đã được xác minh.

## 3. Điều kiện tái hiện có ý nghĩa gì?

Điều kiện tái hiện (reproduction conditions) là tập hợp trạng thái, dữ liệu, cấu hình, trình tự và yếu tố môi trường cần thiết để làm một hành vi sai xuất hiện. Điều kiện càng được mô tả rõ, nhóm càng dễ tái hiện failure, so sánh kết quả và xác định nguyên nhân.

Một mô tả như “đôi khi đăng ký bị lỗi” không đủ để tái hiện. Một mô tả hữu ích hơn có thể là:

> Trên build `B102` ở môi trường staging, với tài khoản học viên đang hoạt động đã hoàn thành tiên quyết, khóa học K còn đúng một chỗ và hai phiên đăng nhập độc lập, gửi hai yêu cầu đăng ký trong cùng khoảng thời gian. Trong một số lần chạy, cả hai yêu cầu đều trả về thành công và dữ liệu cuối có hai bản ghi xác nhận dù sức chứa chỉ còn một chỗ.

Mô tả thứ hai cho biết phiên bản, môi trường, trạng thái dữ liệu, số tác nhân, thao tác và kết quả sai. Nhóm có thể thiết lập lại điều kiện và tập trung điều tra cơ chế đồng thời.

### 3.1. Các nhóm điều kiện cần xem xét

Không phải lỗi nào cũng cần mọi yếu tố dưới đây. Hãy chọn những điều kiện có liên quan đến failure và ghi lại đủ để người khác tái hiện.

| Nhóm điều kiện | Thông tin nên ghi | Ví dụ |
| --- | --- | --- |
| Phiên bản phần mềm | Build, commit, package, phiên bản service và migration. | API chạy build `B102`, database schema `v18`. |
| Môi trường | Dev, test, staging; hệ điều hành, container, trình duyệt, thiết bị. | Staging trên trình duyệt Chromium phiên bản đã ghi. |
| Cấu hình | Feature flag, biến cấu hình, timeout, retry, cache, giới hạn tài nguyên. | Feature `new-enrollment-flow` bật; timeout 2 giây. |
| Dữ liệu ban đầu | Bản ghi liên quan, trạng thái, số lượng, quan hệ và dữ liệu biên. | Khóa học còn đúng một chỗ; học viên chưa đăng ký. |
| Danh tính và quyền | Tài khoản, vai trò, nhóm quyền, trạng thái phiên và phạm vi dữ liệu. | Hai học viên khác nhau đều có quyền đăng ký. |
| Trình tự thao tác | Bước trước, bước sau, thao tác lặp, refresh, back, retry. | Gửi yêu cầu, timeout phía client, gửi lại cùng request ID. |
| Thời gian | Thời điểm, múi giờ, đồng hồ hệ thống, thời hạn và độ trễ. | Yêu cầu được xử lý đúng tại ranh giới đóng đăng ký. |
| Đồng thời | Số luồng, số phiên, điểm đồng bộ, tải và thứ tự hoàn tất. | Hai request cùng tranh chỗ cuối. |
| Mạng và phụ thuộc | Độ trễ, mất gói, DNS, dịch vụ ngoài, trạng thái queue. | Dịch vụ thanh toán phản hồi chậm và client gửi lại. |
| Ngẫu nhiên và dữ liệu sinh | Random seed, thứ tự dữ liệu, dữ liệu tạo tự động. | Bộ sinh dữ liệu dùng seed đã lưu. |
| Tài nguyên | CPU, bộ nhớ, kết nối, dung lượng đĩa, thread, queue depth. | Lỗi chỉ xuất hiện khi pool kết nối gần đầy. |

### 3.2. Tiền điều kiện và trạng thái sau chạy

Một test case thường có tiền điều kiện, nhưng để tái hiện lỗi cần ghi cả trạng thái sau lần chạy. Nếu thao tác đầu tiên đã thay đổi dữ liệu, lần chạy thứ hai có thể không còn cùng điều kiện ban đầu.

Ví dụ, lần đầu đăng ký thành công làm số chỗ giảm từ 1 xuống 0. Nếu chạy lại mà không khôi phục dữ liệu, test thứ hai sẽ thất bại vì hết chỗ; đó là kết quả đúng theo trạng thái mới, không chứng minh lỗi ban đầu đã biến mất.

Vì vậy, cần ghi:

- Trạng thái trước khi chạy.
- Những thao tác làm thay đổi trạng thái.
- Trạng thái cuối sau khi chạy.
- Cách khôi phục trạng thái ban đầu.
- Tác động của các test run trước đó lên lần chạy sau.

### 3.3. Điều kiện quan sát và oracle

Tái hiện failure không chỉ là nhìn thấy một thông báo trên giao diện. Nhóm cần xác định bằng chứng nào chứng minh hành vi sai: response, bản ghi, trạng thái giao dịch, sự kiện, log, metric, trace hoặc kết quả người dùng quan sát được.

Test oracle là nguồn xác định kết quả mong đợi. Oracle có thể là yêu cầu đã duyệt, quy tắc nghiệp vụ, hợp đồng API, bất biến dữ liệu hoặc ngưỡng chất lượng. Nếu oracle không rõ, hai người có thể nhìn cùng một kết quả nhưng kết luận khác nhau. Trước khi chạy lại, hãy xác nhận tiêu chí Pass/Fail vẫn đúng và chưa bị thay đổi bởi yêu cầu mới.

## 4. Tái hiện ổn định, tái hiện không ổn định và flaky test

Không phải failure nào cũng xuất hiện ở mọi lần chạy. Phân loại tính lặp lại giúp chọn cách điều tra và tránh kết luận vội vàng.

### 4.1. Failure tái hiện ổn định

Failure được xem là tái hiện ổn định khi cùng một tập điều kiện và quy trình tạo ra hành vi sai một cách nhất quán trong các lần chạy thử. Ví dụ, gửi giá trị âm vào API luôn trả HTTP 500 dù hợp đồng yêu cầu HTTP 400.

Khi đã có kịch bản tái hiện ổn định, nhóm nên giữ một kịch bản tối thiểu và bằng chứng đại diện để hỗ trợ điều tra, sửa lỗi và kiểm thử xác nhận. Không cần chạy hàng trăm lần nếu một số lần lặp có kiểm soát đã đủ xác nhận tính ổn định và hậu quả đã rõ.

### 4.2. Failure không ổn định (intermittent failure)

Failure không ổn định chỉ xuất hiện trong một số lần chạy hoặc khi có một tổ hợp điều kiện nhất định. Ví dụ:

- Request đôi khi timeout khi tải tăng.
- Hai thao tác đồng thời đôi lúc tạo bản ghi trùng.
- Test UI thất bại khi animation hoặc dữ liệu chưa tải xong.
- Một tác vụ nền xử lý sự kiện trễ hơn thời gian chờ của test.
- Lỗi chỉ xuất hiện khi cache chứa dữ liệu cũ.

Không ổn định không có nghĩa là ít quan trọng. Lỗi mất dữ liệu hoặc vượt sức chứa dù chỉ xảy ra trong một tỷ lệ nhỏ vẫn có thể có tác động nghiêm trọng.

### 4.3. Flaky test và flaky product behavior

**Flaky test** là test có kết quả không ổn định trong điều kiện được xem là tương đương, thường do test hoặc môi trường thiếu kiểm soát. **Flaky product behavior** là hành vi sản phẩm thực sự không ổn định, ví dụ race condition hoặc lỗi phụ thuộc thời gian. Hai hiện tượng có thể giống nhau ở bề mặt nhưng cần xử lý khác nhau.

Ví dụ, một test kiểm tra thông báo ngay sau khi gửi event có thể Fail vì handler chưa kịp xử lý. Nếu test dùng thời gian chờ cố định quá ngắn, đây có thể là lỗi đồng bộ của test. Nhưng nếu sản phẩm không bảo đảm thông báo được tạo trong thời hạn yêu cầu, đó có thể là defect sản phẩm. Cần xác định hợp đồng thời gian và quan sát queue/handler trước khi kết luận.

Một số nguyên nhân flaky test:

- Dữ liệu dùng chung giữa các test.
- Test phụ thuộc thứ tự chạy.
- Dùng `sleep` cố định thay vì chờ điều kiện.
- Đồng hồ, múi giờ hoặc random seed không được kiểm soát.
- Phụ thuộc mạng hoặc dịch vụ ngoài không ổn định.
- Test UI phụ thuộc animation, selector mong manh hoặc trạng thái bất đồng bộ.
- Cleanup không hoàn tất hoặc để lại tài nguyên.

Một số nguyên nhân flaky product behavior:

- Race condition, deadlock hoặc lost update.
- Timeout và retry không nhất quán.
- Cache hoặc dữ liệu phân tán không đồng bộ.
- Giới hạn pool kết nối, thread hoặc tài nguyên.
- Lỗi thứ tự sự kiện hoặc xử lý thông điệp lặp.
- Cạnh tranh tài nguyên hoặc phụ thuộc dịch vụ ngoài.

### 4.4. Repeatability và reproducibility

Hai từ này đôi khi được dùng thay thế nhau tùy tổ chức. Để tránh hiểu lầm, nhóm nên định nghĩa cách dùng trong quy trình của mình. Một cách phân biệt thực dụng là:

- **Repeatability:** cùng người thực hiện, cùng hệ thống kiểm thử và điều kiện được giữ tương đương có thể lặp lại kết quả.
- **Reproducibility:** người khác hoặc một môi trường tương đương có thể thiết lập điều kiện đã mô tả và quan sát cùng failure.

Điều quan trọng không phải tranh luận thuật ngữ mà là ghi rõ ai đã chạy, trên môi trường nào, với điều kiện gì và kết quả có thể được tái tạo độc lập hay không.

## 5. Quy trình chạy lại một ca kiểm thử có kiểm soát

Chạy lại hiệu quả cần có mục tiêu và kỷ luật thu thập bằng chứng. Quy trình sau phù hợp cho cả kiểm thử thủ công và tự động.

### Bước 1: Bảo toàn kết quả ban đầu

Trước khi refresh trang, khởi động lại dịch vụ, xóa dữ liệu hoặc chạy lại, hãy lưu bằng chứng của lần Fail đầu tiên:

- Test run ID, thời gian, người chạy và trạng thái.
- Build, commit, cấu hình và môi trường.
- Dữ liệu đầu vào và trạng thái ban đầu nếu còn truy xuất được.
- Các bước đã thực hiện và kết quả mong đợi/thực tế.
- Ảnh, video, request/response, log, trace và thông báo lỗi.
- Trạng thái dữ liệu sau failure.

Không xóa trạng thái lỗi trước khi ghi nhận, vì thao tác cleanup có thể làm mất dấu vết cần cho điều tra.

### Bước 2: Xác định câu hỏi của lần chạy lại

Viết rõ điều muốn biết. Ví dụ:

- Failure có tái hiện khi giữ nguyên điều kiện không?
- Lỗi có chỉ xuất hiện trên trình duyệt cụ thể không?
- Request retry có tạo giao dịch trùng không?
- Bản sửa đã loại bỏ defect chưa?
- Test có flaky do cách chờ bất đồng bộ không?

Một câu hỏi rõ giúp nhóm quyết định biến nào phải giữ nguyên và biến nào có thể thay đổi.

### Bước 3: Khôi phục điều kiện ban đầu

Thiết lập lại dữ liệu và trạng thái cần thiết. Xác minh rằng:

- Đúng build và cấu hình được chọn.
- Dữ liệu, tài khoản và quyền ở đúng trạng thái.
- Các dịch vụ phụ thuộc đã sẵn sàng.
- Queue, cache, session hoặc tài nguyên được reset khi điều đó thuộc kịch bản.
- Test run trước không để lại side effect làm thay đổi kết quả.

Không nên xóa toàn bộ môi trường một cách máy móc. Chỉ reset những thành phần cần thiết và ghi lại thao tác reset, vì việc reset quá rộng có thể loại bỏ chính điều kiện gây lỗi.

### Bước 4: Chạy lại theo cùng quy trình

Thực hiện đúng các bước, dữ liệu và thứ tự đã ghi. Với lỗi đồng thời, cần dùng cùng cơ chế đồng bộ và số lượng luồng. Với lỗi thời gian, cần dùng cùng múi giờ và cách điều khiển đồng hồ. Với lỗi bất đồng bộ, cần chờ điều kiện theo hợp đồng thay vì chờ một khoảng tùy ý.

### Bước 5: Ghi nhận riêng từng lần chạy

Mỗi lần chạy cần một bản ghi độc lập. Không ghi đè trạng thái Fail bằng Pass mới nhất. Hãy lưu kết quả, điều kiện, bằng chứng và khác biệt so với lần trước.

### Bước 6: So sánh và hình thành giả thuyết

Nếu kết quả khác nhau, so sánh điều kiện và bằng chứng để tìm biến có khả năng ảnh hưởng. Đưa ra giả thuyết có thể kiểm chứng, ví dụ “failure chỉ xảy ra khi hai request đến trong cùng khoảng thời gian” hoặc “lỗi phụ thuộc vào cache chưa được invalidation”.

### Bước 7: Thay đổi từng yếu tố có kiểm soát

Khi điều tra, thay đổi một yếu tố tại một thời điểm nếu có thể. Ví dụ, giữ nguyên build và dữ liệu nhưng đổi trình duyệt; sau đó giữ trình duyệt và đổi cấu hình cache. Nếu thay đồng thời build, dữ liệu, trình duyệt và môi trường, nhóm khó biết yếu tố nào tạo ra khác biệt.

### Bước 8: Kết luận trong giới hạn bằng chứng

Ghi rõ failure tái hiện ổn định, chỉ tái hiện trong điều kiện cụ thể, chưa tái hiện được sau số lần thử đã ghi, hoặc chưa đủ bằng chứng để kết luận. “Không tái hiện được trong 10 lần chạy” không đồng nghĩa “lỗi không tồn tại”.

## 6. Xây dựng kịch bản tái hiện tối thiểu

Kịch bản tái hiện tối thiểu (minimal reproduction) là tập điều kiện và thao tác nhỏ nhất vẫn làm failure xuất hiện. Kịch bản càng gọn, càng dễ khoanh vùng nguyên nhân và dùng làm test hồi quy sau khi sửa.

### 6.1. Bắt đầu từ failure đầy đủ

Đầu tiên ghi lại toàn bộ bước đã dẫn đến failure, kể cả những thao tác tưởng như không liên quan. Không rút gọn quá sớm vì có thể bỏ mất điều kiện kích hoạt.

### 6.2. Loại bỏ từng bước không cần thiết

Thử bỏ một bước hoặc một dữ liệu phụ, sau đó chạy lại. Nếu failure vẫn xuất hiện, bước đó có thể không cần thiết. Nếu failure biến mất, khôi phục bước và xem xét vai trò của nó. Lặp lại cho đến khi còn tập bước nhỏ nhất có thể tái hiện.

### 6.3. Giảm số lượng biến

Giảm số bản ghi, số tài khoản, số request hoặc kích thước dữ liệu nếu vẫn tái hiện được. Với lỗi đồng thời, không thể luôn giảm xuống một request; nhưng có thể xác định số luồng tối thiểu, điểm đồng bộ và khoảng thời gian cần thiết.

### 6.4. Giữ lại các điều kiện có ý nghĩa

Kịch bản tối thiểu không phải lúc nào cũng là kịch bản đơn giản nhất về số bước. Một lỗi chỉ xuất hiện sau nhiều giờ hoặc khi bộ nhớ gần đầy có thể cần giữ tải, thời lượng và mức tài nguyên. Không loại bỏ điều kiện chỉ vì khó mô phỏng.

### 6.5. Viết lại thành hướng dẫn tái hiện

Một hướng dẫn tái hiện tốt có thể được một đồng nghiệp khác thực hiện mà không cần hỏi lại người phát hiện. Hãy ghi:

1. Phiên bản và môi trường.
2. Cách tạo dữ liệu và tiền điều kiện.
3. Cấu hình hoặc feature flag cần thiết.
4. Các bước theo thứ tự.
5. Thời điểm hoặc cách tạo đồng thời nếu có.
6. Kết quả mong đợi.
7. Kết quả thực tế và bằng chứng cần quan sát.
8. Tần suất hoặc số lần failure xuất hiện.

## 7. Thiết kế lần chạy lại theo từng loại lỗi

Mỗi loại failure cần cách kiểm soát điều kiện riêng. Không có một phương pháp chạy lại phù hợp cho tất cả.

### 7.1. Lỗi dữ liệu và quy tắc nghiệp vụ

Ví dụ: hệ thống tính sai số chỗ còn lại khi có đăng ký đã hủy.

Điều kiện cần ghi:

- Số chỗ tối đa.
- Số đăng ký ở từng trạng thái.
- Quy tắc trạng thái nào được tính vào sức chứa.
- Dữ liệu trước và sau thao tác.
- Build và schema dữ liệu.

Khi chạy lại, khôi phục đúng trạng thái bản ghi. Nếu chỉ chạy lại trên dữ liệu đã bị thay đổi bởi lần trước, kết quả có thể không còn đại diện.

### 7.2. Lỗi giao diện và thao tác người dùng

Ví dụ: nút “Đăng ký” đôi khi không phản hồi sau khi người dùng bấm.

Ghi lại trình duyệt, phiên bản, thiết bị, kích thước màn hình, trạng thái đăng nhập, dữ liệu hiển thị, tốc độ mạng, console error, request phát sinh và trạng thái nút. Kiểm tra xem lỗi phụ thuộc double-click, focus, animation, tải dữ liệu hay thao tác back/refresh không.

Không chỉ chụp ảnh màn hình cuối cùng. Video hoặc trace thao tác có thể giúp xác định thứ tự sự kiện và thời điểm UI chuyển trạng thái.

### 7.3. Lỗi API và tích hợp

Ví dụ: API trả 502 khi dịch vụ học vụ chậm.

Ghi endpoint, method, payload đã ẩn bí mật, header liên quan, request ID, timeout, retry policy, response và trace xuyên các service. Khi chạy lại, giữ cùng request hoặc idempotency key nếu mục tiêu là kiểm tra gửi lại; tạo key mới nếu mục tiêu là kiểm tra một giao dịch độc lập.

### 7.4. Lỗi thời gian và ranh giới

Ví dụ: đăng ký bị từ chối tại thời điểm mở dù yêu cầu cho phép đăng ký từ đúng thời điểm đó.

Ghi nguồn đồng hồ, múi giờ, độ chính xác timestamp, thời điểm server nhận request và thời điểm nghiệp vụ quyết định. Khi có thể, dùng clock abstraction hoặc đồng hồ giả trong test để điều khiển thời gian thay vì chờ đến thời điểm thực.

Kiểm tra trước ranh giới, đúng ranh giới và sau ranh giới. Ví dụ, nếu khoảng thời gian được định nghĩa là bao gồm thời điểm bắt đầu và không bao gồm thời điểm kết thúc, test phải xác minh cả hai đầu mút.

### 7.5. Lỗi đồng thời và race condition

Ví dụ: hai học viên cùng đăng ký chỗ cuối và đôi khi cả hai đều được xác nhận.

Điều kiện cần kiểm soát:

- Số chỗ ban đầu.
- Số tài khoản và trạng thái của từng tài khoản.
- Số luồng/request đồng thời.
- Cách đồng bộ thời điểm gửi.
- Thời gian chờ, retry và cơ chế khóa/giao dịch.
- Trạng thái dữ liệu sau khi tất cả request hoàn tất.

Chạy tuần tự không thể thay thế kiểm thử đồng thời. Để tái hiện race condition, có thể cần barrier hoặc công cụ tạo tải để các luồng đi vào vùng tranh chấp gần như cùng lúc. Lưu trace và trạng thái cuối, không chỉ response từng request.

### 7.6. Lỗi hiệu năng hoặc tài nguyên

Ví dụ: một API chỉ timeout sau nhiều giờ hoạt động.

Ghi mô hình tải, số phiên đồng thời, thời lượng, kích thước dữ liệu, cấu hình máy, CPU, bộ nhớ, kết nối, queue depth và độ trễ phụ thuộc. Chạy lại trong thời gian quá ngắn có thể không tái hiện rò rỉ tài nguyên hoặc suy giảm theo thời gian.

Nếu cần điều tra memory leak hoặc connection leak, theo dõi xu hướng qua nhiều chu kỳ và xác định ngưỡng quan sát. Không kết luận đã sửa chỉ vì một lần chạy ngắn không gặp lỗi.

### 7.7. Lỗi bất đồng bộ và xử lý thông điệp

Ví dụ: sự kiện xác nhận đăng ký được xử lý hai lần.

Ghi event ID, correlation ID, queue, số lần giao nhận, consumer version, retry, thời điểm nhận và trạng thái xử lý. Chạy lại cần xác định đang kiểm tra producer phát trùng, broker giao lại hay consumer không idempotent. Không xóa queue hoặc bỏ thông điệp lỗi trước khi lưu bằng chứng.

## 8. Cách diễn giải kết quả của các lần chạy lại

Kết quả chạy lại cần được đọc cùng điều kiện và lịch sử. Bảng dưới đây gợi ý cách xử lý:

| Kết quả | Cách diễn giải thận trọng | Hành động tiếp theo |
| --- | --- | --- |
| Fail nhiều lần với cùng điều kiện | Failure có khả năng tái hiện ổn định. | Giữ kịch bản tối thiểu, tạo/duy trì defect và điều tra nguyên nhân. |
| Fail và Pass xen kẽ trên cùng build | Có dấu hiệu không ổn định hoặc điều kiện ẩn chưa được kiểm soát. | Ghi mọi lần chạy, so sánh trace và điều tra race, timing, dữ liệu hoặc môi trường. |
| Fail chỉ trên một môi trường | Có thể phụ thuộc cấu hình, nền tảng hoặc dữ liệu môi trường. | So sánh khác biệt và tái hiện trên môi trường tương đương. |
| Fail trước sửa, Pass trên build có bản sửa | Có bằng chứng hỗ trợ bản sửa nhưng cần kiểm tra điều kiện và phạm vi. | Thực hiện confirmation test và regression phù hợp. |
| Pass khi chạy riêng, Fail khi chạy cùng suite | Có thể có phụ thuộc thứ tự, dữ liệu dùng chung hoặc tài nguyên cạnh tranh. | Chạy theo nhóm, đảo thứ tự, cô lập dữ liệu và kiểm tra cleanup. |
| Không tái hiện trong một số lần thử | Chưa có failure mới trong mẫu thử đã thực hiện. | Ghi số lần và điều kiện; đánh giá xác suất, mức tác động và nhu cầu điều tra thêm. |
| Kết quả không thể kết luận | Oracle, môi trường hoặc bằng chứng chưa đủ. | Làm rõ yêu cầu, bổ sung quan sát hoặc chuẩn bị lại môi trường. |

### 8.1. Không dùng một lần Pass để xóa một lần Fail

Giả sử một test thất bại một lần và Pass ở lần chạy lại. Có ít nhất ba khả năng:

1. Failure do điều kiện môi trường tạm thời.
2. Failure do sản phẩm không ổn định.
3. Failure do test hoặc dữ liệu không được kiểm soát.

Chỉ khi có bằng chứng xác định nguyên nhân và xử lý phù hợp, nhóm mới có thể cập nhật kết luận. Nếu chưa rõ, giữ lại lịch sử và trạng thái điều tra. Không đổi lần Fail thành Pass chỉ để làm đẹp dashboard.

### 8.2. Diễn giải “không tái hiện được”

“Không tái hiện được” là một kết quả điều tra có giới hạn, không phải bằng chứng tuyệt đối rằng defect không tồn tại. Báo cáo cần ghi:

- Số lần thử và cách phân bổ lần chạy.
- Build, môi trường và dữ liệu đã dùng.
- Điều kiện nào được giữ nguyên, điều kiện nào đã thay đổi.
- Khác biệt so với môi trường hoặc lần chạy ban đầu.
- Bằng chứng đã thu thập.
- Mức rủi ro nếu lỗi vẫn tồn tại.
- Quyết định tiếp theo và người chịu trách nhiệm.

Với lỗi có tác động cao, dù khó tái hiện, nhóm có thể cần tiếp tục điều tra hoặc bổ sung giám sát thay vì đóng defect.

## 9. Chạy lại trong kiểm thử tự động và CI

Chạy lại tự động có thể tiết kiệm thời gian nhưng cũng có thể che giấu failure nếu hệ thống chỉ báo kết quả cuối cùng.

### 9.1. Retry trong test runner

Một số test runner cho phép tự động chạy lại test khi thất bại. Cơ chế này hữu ích để thu thập thêm bằng chứng hoặc giảm ảnh hưởng của lỗi hạ tầng tạm thời, nhưng cần được cấu hình minh bạch.

Nguyên tắc:

- Lưu trạng thái của lần chạy đầu và tất cả lần retry.
- Báo rõ test chỉ Pass sau retry.
- Không coi “Pass on retry” giống với Pass ngay lần đầu.
- Theo dõi tỷ lệ flaky và nguyên nhân.
- Không dùng retry vô hạn hoặc retry để bỏ qua lỗi sản phẩm.
- Có ngưỡng và thời hạn xử lý flaky test.

Ví dụ báo cáo:

~~~text
Test: TC-ENR-014
Build: B102
Attempt 1: FAIL - enrollment record missing
Attempt 2: PASS
Attempt 3: PASS
Final classification: FLAKY / INVESTIGATION REQUIRED
Evidence: run-101, run-102, run-103
~~~

Nếu dashboard chỉ hiển thị trạng thái cuối cùng là Pass, nhóm có thể bỏ lỡ một failure có ý nghĩa. Cần bảo đảm báo cáo giữ lịch sử từng attempt.

### 9.2. Retry ở tầng ứng dụng khác với retry của test

Phân biệt:

- **Test retry:** test runner chạy lại toàn bộ hoặc một phần test case.
- **Application retry:** ứng dụng tự gửi lại request hoặc thông điệp khi gặp lỗi tạm thời.

Hai cơ chế có thể tương tác và tạo ra nhiều lần thực thi. Ví dụ, test runner retry một test mà ứng dụng đã tự retry request. Nếu thao tác không idempotent, có thể tạo giao dịch trùng. Khi điều tra, cần ghi cả số lần test attempt và số lần request thực tế.

### 9.3. Điều kiện cô lập trong pipeline

Để chạy lại tự động đáng tin:

- Tạo dữ liệu riêng cho mỗi test run hoặc mỗi worker.
- Reset trạng thái bằng fixture có kiểm soát.
- Dùng môi trường và dependency version có thể truy vết.
- Tránh test phụ thuộc thứ tự.
- Dùng chờ theo điều kiện và timeout hữu hạn cho thao tác bất đồng bộ.
- Lưu log, trace và artifact của cả lần Fail đầu tiên.
- Phân loại lỗi sản phẩm, lỗi test, lỗi môi trường và lỗi hạ tầng.

### 9.4. Khi nào nên chạy lại tự động?

Có thể chạy lại khi lỗi hạ tầng đã được xác định rõ và retry giúp thu thập kết quả sau khi môi trường phục hồi. Với failure sản phẩm có thể tái hiện, ưu tiên giữ failure để điều tra. Với test flaky chưa rõ nguyên nhân, chạy lại có kiểm soát để thu thập dữ liệu nhưng phải báo rõ tính không ổn định.

Không nên áp dụng cùng một chính sách retry cho mọi loại test. Test thanh toán, tạo đơn hoặc thay đổi dữ liệu cần đặc biệt cẩn thận với side effect và idempotency.

## 10. Hồ sơ chạy lại và bằng chứng cần lưu

Một hồ sơ chạy lại nên cho phép người khác hiểu vì sao test được chạy lại, điều kiện nào được sử dụng và kết quả từng lần là gì.

### 10.1. Mẫu ghi nhận lần chạy

~~~text
TEST CASE ID:
TEST RUN ID:
MỤC ĐÍCH CHẠY LẠI:
DEFECT / REQUIREMENT LIÊN QUAN:

PHẦN MỀM
- Build / commit:
- Phiên bản thành phần phụ thuộc:

MÔI TRƯỜNG
- Môi trường / hệ điều hành / trình duyệt / thiết bị:
- Cấu hình / feature flag / timeout / retry:
- Dịch vụ phụ thuộc:

ĐIỀU KIỆN TÁI HIỆN
- Tài khoản / vai trò / quyền:
- Dữ liệu ban đầu:
- Tiền điều kiện:
- Trình tự thao tác:
- Thời gian / múi giờ / đồng thời:
- Random seed / tải / mạng (nếu liên quan):

KẾT QUẢ
- Kết quả mong đợi:
- Kết quả thực tế:
- Trạng thái: PASS / FAIL / BLOCKED / INCONCLUSIVE
- Bằng chứng: log / trace / ảnh / video / response:
- Khác biệt so với lần chạy trước:
- Ghi chú và giả thuyết:

LỊCH SỬ CÁC LẦN CHẠY
- Attempt 1:
- Attempt 2:
- Attempt 3:

KẾT LUẬN VÀ BƯỚC TIẾP THEO
- Mức độ tái hiện:
- Rủi ro còn lại:
- Người phụ trách:
- Hành động tiếp theo:
~~~

### 10.2. Bảo vệ dữ liệu trong bằng chứng

Request, response, ảnh chụp và log có thể chứa mật khẩu, token, dữ liệu cá nhân hoặc thông tin kinh doanh. Trước khi lưu hoặc chia sẻ:

- Dùng dữ liệu tổng hợp hoặc đã ẩn danh khi có thể.
- Che token, mật khẩu, khóa API và thông tin cá nhân không cần thiết.
- Giới hạn quyền truy cập theo vai trò.
- Lưu bằng chứng ở kho được tổ chức quản lý.
- Ghi thời hạn lưu và xử lý xóa theo chính sách.

Không đưa bí mật vào báo cáo defect hoặc nội dung test case. Bằng chứng cần đủ để điều tra nhưng phải tuân thủ nguyên tắc bảo vệ dữ liệu.

## 11. Ví dụ thực hành: lỗi đăng ký trùng khi gửi lại yêu cầu

Giả sử một học viên nhấn “Đăng ký”. Giao diện chờ phản hồi nhưng request timeout. Học viên nhấn lại và đôi khi hệ thống tạo hai bản ghi đăng ký.

### 11.1. Ghi nhận failure ban đầu

Người kiểm thử ghi nhận:

- Build và môi trường.
- Mã học viên và khóa học dùng dữ liệu thử nghiệm.
- Request ID hoặc idempotency key.
- Thời điểm gửi request đầu và request gửi lại.
- Response của từng request.
- Số bản ghi và trạng thái đăng ký sau khi hoàn tất.
- Trace xuyên API, service và repository.

Kết quả mong đợi: cùng một thao tác logic được gửi lại không tạo đăng ký thứ hai; hệ thống trả về kết quả nhất quán theo hợp đồng.

Kết quả thực tế: trong một số lần chạy, hai bản ghi `CONFIRMED` được tạo cho cùng học viên và khóa học.

### 11.2. Thiết lập điều kiện tái hiện

1. Tạo học viên thử nghiệm chưa đăng ký khóa học.
2. Tạo khóa học còn đủ chỗ để loại trừ lỗi hết chỗ.
3. Cấu hình proxy thử nghiệm tạo timeout sau khi server đã nhận request đầu.
4. Gửi request với idempotency key K.
5. Gửi lại cùng request và cùng key K trước khi có phản hồi thành công.
6. Truy vấn dữ liệu sau khi cả hai request kết thúc.

Giữ nguyên build, cấu hình, dữ liệu và key giữa các lần chạy. Nếu muốn kiểm tra một giao dịch mới, hãy khởi tạo dữ liệu mới và dùng key mới.

### 11.3. Chạy lại và diễn giải

| Attempt | Điều kiện | Kết quả | Diễn giải |
| --- | --- | --- | --- |
| 1 | Timeout sau khi server nhận request; gửi lại cùng key | Hai bản ghi | Failure tái hiện. |
| 2 | Cùng build, cùng dữ liệu, cùng key và cùng trình tự | Một bản ghi | Kết quả không ổn định; cần giữ cả hai trace. |
| 3 | Cùng build, nhưng request gửi lại sau khi request đầu commit | Hai bản ghi | Gợi ý đường xử lý retry sau commit có vấn đề. |
| 4 | Cùng build, gửi lại cùng key trước commit | Một bản ghi | Chưa đủ xác định nguyên nhân; cần so sánh trạng thái transaction và idempotency store. |

Không thể kết luận chỉ từ bảng này rằng idempotency key là nguyên nhân duy nhất. Cần xem code, transaction boundary, khóa dữ liệu, trace và thời điểm commit. Nhưng các lần chạy đã giúp thu hẹp điều kiện và hình thành giả thuyết có thể kiểm chứng.

### 11.4. Xác nhận bản sửa và hồi quy

Sau khi nhóm sửa cơ chế idempotency:

- Retest: lặp lại kịch bản timeout và gửi lại cùng key; xác nhận chỉ có một giao dịch logic.
- Regression: gửi request mới với key mới; xác nhận giao dịch độc lập vẫn được tạo.
- Regression: kiểm tra hai học viên khác nhau đăng ký cùng khóa học.
- Regression: kiểm tra request không hợp lệ và xử lý hết chỗ.
- Kiểm tra trạng thái dữ liệu và sự kiện phát ra để bảo đảm không có side effect trùng.

Kết quả Pass sau sửa chỉ áp dụng cho build, điều kiện và phạm vi đã kiểm tra. Nếu lỗi có tính không ổn định, cần cân nhắc số lần chạy, mức rủi ro và bằng chứng bổ sung trước khi đóng defect.

## 12. Ví dụ thực hành: failure không ổn định trong kiểm thử giao diện

Một test tự động mở trang danh sách khóa học, chọn khóa học và nhấn đăng ký. Test đôi khi báo không tìm thấy nút dù người dùng có thể nhìn thấy nút sau một khoảng chờ.

Các giả thuyết có thể gồm:

- API tải danh sách phản hồi không ổn định.
- Giao diện render bất đồng bộ và test tìm nút quá sớm.
- Selector phụ thuộc cấu trúc DOM thay đổi.
- Trạng thái đăng nhập hoặc quyền không nhất quán.
- Animation hoặc overlay chặn thao tác.
- Dữ liệu khóa học không có trong một số lần chạy.

Quy trình điều tra:

1. Giữ lại video, DOM snapshot, console log và network log của lần Fail đầu tiên.
2. Chạy lại trên cùng build, trình duyệt, viewport và dữ liệu.
3. Thay thao tác chờ cố định bằng chờ điều kiện giao diện có thể quan sát.
4. Xác minh selector dựa trên thuộc tính ổn định và trạng thái enabled/visible.
5. Chạy test độc lập rồi chạy trong toàn suite để kiểm tra phụ thuộc thứ tự.
6. So sánh response API và trạng thái đăng nhập giữa lần Pass và Fail.

Nếu test ổn định sau khi sửa điều kiện chờ và không còn failure ở sản phẩm, có thể đây là defect của test. Nếu API hoặc UI thực sự không phản hồi theo tiêu chí đã thống nhất, cần tạo defect sản phẩm. Không nên tắt test hoặc retry cho đến khi Pass mà không xác định nguyên nhân.

## 13. Khi nào cần dừng chạy lại và chuyển cấp điều tra?

Chạy lại có giới hạn. Nếu tiếp tục chạy mà không thu thập được thông tin mới, cần chuyển sang phương pháp điều tra khác.

Nên xem xét chuyển cấp khi:

- Failure có tác động cao nhưng chưa tái hiện được trong môi trường kiểm thử.
- Lỗi liên quan dữ liệu mất, giao dịch trùng, phân quyền hoặc an toàn.
- Cần truy cập log, cấu hình hoặc telemetry mà người kiểm thử không có quyền.
- Failure phụ thuộc tải, hạ tầng hoặc hệ thống ngoài cần nhóm chuyên môn hỗ trợ.
- Có dấu hiệu race condition, deadlock, rò rỉ tài nguyên hoặc lỗi phân tán.
- Bằng chứng cho thấy test và sản phẩm có thể cùng không ổn định.
- Việc chạy lại có thể tạo side effect hoặc ảnh hưởng dữ liệu thật.

Khi chuyển cấp, cung cấp kịch bản tối thiểu, các lần chạy đã thử, điều kiện, bằng chứng, giả thuyết và câu hỏi cần nhóm tiếp nhận trả lời. Không gửi một báo cáo chỉ có câu “lỗi thỉnh thoảng xảy ra”.

## 14. Những sai lầm thường gặp khi chạy lại test

- **Chạy lại đến khi Pass:** che khuất failure ban đầu và làm sai lệch báo cáo chất lượng.
- **Không lưu bằng chứng trước khi reset:** mất trạng thái và dấu vết cần cho điều tra.
- **Không khôi phục dữ liệu:** lần chạy sau dùng trạng thái khác và không thể so sánh.
- **Thay nhiều yếu tố cùng lúc:** không xác định được yếu tố làm thay đổi kết quả.
- **Nhầm retest với regression:** chỉ xác nhận lỗi cụ thể mà bỏ qua vùng bị ảnh hưởng.
- **Coi một lần không tái hiện là lỗi không tồn tại:** bỏ qua failure hiếm nhưng có tác động lớn.
- **Dùng retry tự động để che flaky test:** pipeline báo xanh dù lịch sử có failure.
- **Không phân biệt lỗi test với lỗi sản phẩm:** sửa nhầm nơi hoặc đóng defect không có căn cứ.
- **Không ghi build và cấu hình:** không biết kết quả thuộc phiên bản nào.
- **Chỉ nhìn response mà không kiểm tra side effect:** bỏ sót bản ghi trùng, giao dịch dở dang hoặc sự kiện sai.
- **Tạo quá nhiều lần chạy không có giả thuyết:** tốn tài nguyên nhưng không tăng hiểu biết.
- **Chia sẻ log chứa bí mật:** tạo rủi ro bảo mật trong quá trình điều tra.

## 15. Checklist trước và sau một lần chạy lại

### Trước khi chạy lại

- [ ] Đã xác định mục đích: xác minh kết quả, đánh giá tái hiện, chẩn đoán, retest hay regression.
- [ ] Đã lưu bằng chứng của lần chạy trước.
- [ ] Đã ghi build, commit, cấu hình và môi trường.
- [ ] Đã ghi tiền điều kiện, dữ liệu và trạng thái ban đầu.
- [ ] Đã xác định tài khoản, quyền, thời gian, thứ tự và yếu tố đồng thời liên quan.
- [ ] Đã biết cách khôi phục dữ liệu và xử lý side effect.
- [ ] Kết quả mong đợi và oracle vẫn còn hiệu lực.

### Sau khi chạy lại

- [ ] Mỗi attempt có bản ghi riêng, không ghi đè lịch sử.
- [ ] Đã ghi kết quả thực tế và bằng chứng tương ứng.
- [ ] Đã so sánh điều kiện với lần chạy trước.
- [ ] Đã phân biệt lỗi sản phẩm, lỗi test và lỗi môi trường nếu có đủ bằng chứng.
- [ ] Đã cập nhật mức độ tái hiện và rủi ro còn lại.
- [ ] Nếu có bản sửa, đã thực hiện retest và xác định phạm vi regression.
- [ ] Nếu chưa tái hiện được, đã ghi số lần, điều kiện và giới hạn của kết luận.
- [ ] Dữ liệu nhạy cảm trong bằng chứng đã được bảo vệ.
- [ ] Có người phụ trách và bước tiếp theo rõ ràng.

## Kết luận

Chạy lại một ca kiểm thử là cách thu thập thêm bằng chứng, nhưng chỉ hữu ích khi mục đích và điều kiện được kiểm soát. Điều kiện tái hiện bao gồm phiên bản, môi trường, cấu hình, dữ liệu, danh tính, trình tự, thời gian, đồng thời và trạng thái phụ thuộc có liên quan. Hãy giữ bằng chứng của lần Fail đầu tiên, khôi phục đúng trạng thái, ghi từng attempt riêng và thay đổi từng yếu tố có chủ đích khi điều tra. Phân biệt rerun với retest và regression giúp chọn đúng phạm vi; phân biệt lỗi sản phẩm không ổn định với flaky test giúp tránh che giấu vấn đề. Khi không tái hiện được, báo cáo phải nêu số lần thử và giới hạn bằng chứng thay vì kết luận lỗi đã biến mất.
