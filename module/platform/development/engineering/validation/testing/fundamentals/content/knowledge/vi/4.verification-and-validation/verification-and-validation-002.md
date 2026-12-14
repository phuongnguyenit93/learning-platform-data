# Xác nhận đáp ứng nhu cầu (validation): đối chiếu với mục đích sử dụng

Một tính năng có thể vượt qua toàn bộ test case theo đặc tả nhưng vẫn khiến người dùng không hoàn thành được việc quan trọng của họ. Chẳng hạn, một nền tảng học trực tuyến cho phép nộp bài PDF thành công trên máy tính với kết nối ổn định, đúng mọi tiêu chí chấp nhận hiện hành. Tuy nhiên, học viên chủ yếu dùng điện thoại và mạng không ổn định; khi mất kết nối giữa chừng, họ không biết bài đã được nhận hay chưa và dễ lỡ hạn nộp. Hệ thống **có thể được xây dựng đúng theo đặc tả đã chọn**, nhưng chính đặc tả hoặc giải pháp lại **chưa đáp ứng đầy đủ mục đích sử dụng thực tế**.

Đó là lý do cần **validation – xác nhận sản phẩm đáp ứng nhu cầu sử dụng**. Validation đặt người dùng, công việc họ muốn hoàn thành, bối cảnh vận hành và hậu quả khi thất bại vào trung tâm. Nó giúp nhóm tránh tình trạng chỉ chứng minh rằng phần mềm “làm đúng những gì đã viết” trong khi chưa kiểm chứng rằng “những gì đã viết và đã xây dựng thật sự giải quyết đúng vấn đề”.

Bài học thuộc chương **Xác minh và xác nhận** trong module **VALIDATION_TESTING_FUNDAMENTALS**. Nền tảng về error, defect, failure; verification và validation; cấp độ/loại kiểm thử; thiết kế test case, dữ liệu và môi trường; kiểm thử thủ công/tự động; báo lỗi và bao phủ theo rủi ro đều có liên hệ với validation. Trọng tâm ở đây là **đối chiếu sản phẩm với nhu cầu và mục đích sử dụng đã xác định**, rồi biến những phát hiện thành quyết định sản phẩm có bằng chứng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích validation là gì, phân biệt với verification và nêu lý do sản phẩm có thể được verification PASS nhưng validation chưa đạt.
2. Xác định **người dùng liên quan, mục đích sử dụng, nhiệm vụ cốt lõi, bối cảnh và ràng buộc thực tế** trước khi thiết kế phép xác nhận.
3. Viết **giả thuyết giá trị**, **tiêu chí thành công** và **test oracle** phù hợp với validation; phân biệt chỉ số thao tác với kết quả mà người dùng thật sự đạt được.
4. Lựa chọn bằng chứng từ prototype, khảo sát/phỏng vấn, quan sát nhiệm vụ, usability test, UAT, pilot hoặc dữ liệu vận hành phù hợp với rủi ro.
5. Chuẩn bị môi trường, dữ liệu và mẫu người tham gia đại diện; nhận diện những giới hạn về thiên lệch, sai lệch mẫu và mức chắc chắn của kết luận.
6. Đưa ra quyết định **đạt/chưa đạt/cần thêm bằng chứng**, nối các phát hiện với yêu cầu và test case, đồng thời đánh giá rủi ro còn lại.

## 1. Validation là gì và xác nhận “đúng” theo chuẩn nào?

**Validation** là hoạt động đánh giá một sản phẩm hoặc giải pháp để xem nó có đáp ứng **nhu cầu của các bên liên quan và mục đích sử dụng dự kiến** trong bối cảnh xác định hay không. Cách diễn đạt thực hành thường là:

> **“Chúng ta có đang xây dựng sản phẩm phù hợp với nhu cầu thực sự hay không?”**

“Phù hợp” không chỉ là một người bấm được nút hoặc API trả mã thành công. Tùy sản phẩm, nó còn bao hàm khả năng hoàn thành nhiệm vụ, hiểu kết quả, sử dụng được trong môi trường thực, đủ tin cậy, an toàn, bảo vệ dữ liệu, phù hợp khả năng tiếp cận và tạo ra giá trị mong muốn.

Để kết luận, cần trả lời ba nhóm câu hỏi:

- **Đúng cho ai?** Người dùng cuối, người mua, nhân viên vận hành, quản trị viên, nhóm dễ gặp rào cản, bên chịu trách nhiệm tuân thủ hoặc những người bị tác động gián tiếp.
- **Đúng để làm gì?** Nhiệm vụ, mục tiêu, vấn đề cần giải quyết và kết quả mong muốn của từng nhóm.
- **Đúng trong hoàn cảnh nào?** Thiết bị, kết nối, trình độ, tần suất, mức áp lực thời gian, dữ liệu, môi trường làm việc và điều kiện bất thường có thể xảy ra.

### 1.1. Phân biệt validation với verification

| Góc nhìn | **Verification – xác minh** | **Validation – xác nhận đáp ứng nhu cầu** |
| --- | --- | --- |
| Câu hỏi trọng tâm | Sản phẩm công việc có phù hợp với yêu cầu/đặc tả đã xác định không? | Giải pháp có phục vụ đúng nhu cầu và mục đích sử dụng dự kiến không? |
| Nguồn chuẩn đánh giá | Đặc tả, thiết kế, hợp đồng API, quy tắc đã duyệt, tiêu chí kỹ thuật | Nhu cầu thực tế, mục tiêu người dùng/nghiệp vụ, bối cảnh, rủi ro và tiêu chí thành công |
| Ví dụ về phát biểu đúng | API chấp nhận PDF không quá 20 MiB và trả liên kết theo hợp đồng | Học viên có thể nộp bài đúng hạn, biết chắc bài đã được nhận trên thiết bị họ thường dùng |
| Đối tượng đánh giá | Yêu cầu, thiết kế, code, cấu hình, chức năng theo chuẩn kỹ thuật | Sản phẩm/giải pháp trong tương quan với công việc và bối cảnh cần phục vụ |
| Bằng chứng thường dùng | Review tài liệu, static analysis, unit/API/integration tests, đối chiếu expected–actual | Nghiên cứu nhu cầu, thử prototype, quan sát tác vụ, acceptance trong bối cảnh thực, pilot, phản hồi và kết quả vận hành |
| Rủi ro nếu thiếu | Có thể triển khai sai những gì đã thống nhất | Có thể triển khai rất chính xác một giải pháp không phù hợp |

Hai hoạt động **bổ sung**, không loại trừ nhau. Một phép thử có thể đồng thời cung cấp bằng chứng cho cả hai nếu có **hai góc nhìn oracle rõ ràng**: đối chiếu với đặc tả để verification và đối chiếu với nhiệm vụ/mục tiêu sử dụng để validation.

Ví dụ: hệ thống trả “Upload successful” và tạo bản ghi đúng như hợp đồng API là bằng chứng verification. Việc học viên hiểu rằng **bài đã được nhận và có thể được chấm**, tự tìm lại bản đã nộp, đồng thời hoàn tất tác vụ dưới kết nối thường gặp là bằng chứng validation.

**Không đồng nhất validation với việc chạy test cuối dự án, cũng không đồng nhất với UAT.** Validation có thể bắt đầu khi chỉ có ý tưởng hoặc prototype, tiếp tục qua các phiên bản, thử nghiệm người dùng, nghiệm thu và vận hành thực tế. UAT là một hoạt động có thể hỗ trợ validation, nhưng một buổi nghiệm thu theo kịch bản đã viết không tự động chứng minh mọi nhu cầu thực tế đều đã được đáp ứng.

### 1.2. Sản phẩm “đúng đặc tả” vẫn có thể chưa “đúng nhu cầu”

Giả sử đặc tả hiện tại chỉ có ba điều:

1. Trên trình duyệt desktop được hỗ trợ, người dùng đã đăng nhập có thể gửi PDF dung lượng tối đa 20 MiB.
2. Server lưu tệp thành công và trả mã yêu cầu cùng liên kết truy cập.
3. Giao diện hiển thị xác nhận khi server đã lưu tệp.

Toàn bộ test case theo đặc tả đều PASS. Tuy nhiên, nghiên cứu sử dụng cho thấy phần lớn học viên trong nhóm mục tiêu nộp bài trên điện thoại khi di chuyển; việc chọn tệp khó thao tác, mạng gián đoạn khiến phải tải lại từ đầu và thông báo xác nhận khó tìm khi quay lại ứng dụng. Những vấn đề ấy có thể là **khoảng trống nhu cầu chưa được đặc tả**, chứ chưa mặc nhiên là defect so với hợp đồng desktop hiện có.

Validation giúp phát hiện khoảng trống này, thu thập chứng cứ và đề xuất thay đổi yêu cầu hoặc thiết kế. Sau khi yêu cầu mới được phê duyệt, nhóm tiếp tục dùng verification để kiểm tra việc triển khai đúng yêu cầu mới.

## 2. Điểm khởi đầu: người dùng, mục đích sử dụng và bối cảnh

Không thể xác nhận “sản phẩm hữu ích” nếu chưa xác định **hữu ích đối với ai và vì điều gì**. Nhu cầu của người đặt mua có thể khác người sử dụng hằng ngày; người quản trị khác người dùng cuối; người có mạng ổn định khác người dùng thường xuyên mất kết nối.

### 2.1. Xác định stakeholder và người dùng liên quan

| Nhóm | Mục đích có thể có ở nền tảng học tập | Nguy cơ nếu bị bỏ qua |
| --- | --- | --- |
| **Học viên** | Hiểu bài, làm bài, nộp đúng hạn, thấy kết quả đáng tin cậy | Thiết kế khó sử dụng, mất công sức hoặc lỡ hạn |
| **Giảng viên** | Nhận đúng bài, chấm điểm, phản hồi và theo dõi tiến độ | Dữ liệu thiếu, nhầm phiên bản bài nộp, tốn thao tác |
| **Quản trị/vận hành** | Phân quyền, hỗ trợ học viên, theo dõi sự cố, khôi phục dữ liệu | Không xử lý được lỗi, khó đối soát |
| **Đơn vị tổ chức đào tạo** | Đảm bảo kết quả học tập, chất lượng dịch vụ và tuân thủ | Chỉ số đẹp nhưng mục tiêu giáo dục không đạt |
| **Nhóm có nhu cầu tiếp cận đặc thù** | Sử dụng được bằng bàn phím, công nghệ hỗ trợ, phụ đề hoặc tùy chọn phù hợp | Bị loại khỏi luồng học tập dù chức năng chính chạy đúng |

Danh sách này là một **gợi ý phân tích**, không phải danh sách bắt buộc y hệt với mọi hệ thống. Cần kiểm tra thực tế sản phẩm đang phục vụ ai, bên nào quyết định tiêu chí, bên nào chịu tác động và có mâu thuẫn nhu cầu giữa các nhóm hay không.

### 2.2. Mô tả mục đích sử dụng bằng nhiệm vụ và kết quả

Phát biểu “học viên muốn nút nộp bài dễ bấm” mô tả một phần giải pháp. Phát biểu “học viên cần gửi đúng phiên bản bài trước hạn và nhận được bằng chứng đã nộp” mô tả **kết quả công việc**. Validation bắt đầu tốt hơn từ câu thứ hai.

Một mẫu mô tả hữu ích:

> **[Nhóm người dùng]** cần **[hoàn thành nhiệm vụ/kết quả]** trong **[bối cảnh]**, với **[ràng buộc hoặc rủi ro]**, để đạt **[giá trị/mục đích]**.

Ví dụ:

> **Học viên có điện thoại là thiết bị chính** cần **nộp đúng tệp bài làm và xác nhận nó đã được hệ thống nhận** trong **điều kiện kết nối có thể gián đoạn gần hạn nộp**, để **không mất kết quả học tập vì sự cố thao tác hoặc kết nối**.

Mẫu giúp phân biệt **nhu cầu** với một **cách giải quyết** cụ thể. Giải pháp có thể là báo tiến độ, tiếp tục tải lên, lưu bản nháp, xác nhận trạng thái phía server hoặc hướng dẫn khi mất mạng; phải kiểm chứng chứ không được tự suy ra rằng một nút “Tải lên lại” là đáp án tốt nhất.

### 2.3. Làm rõ bối cảnh sử dụng

| Khía cạnh | Câu hỏi khảo sát | Ví dụ |
| --- | --- | --- |
| **Thiết bị và công cụ** | Người dùng thực sự dùng điện thoại, laptop, bàn phím hay công nghệ hỗ trợ nào? | Điện thoại cấu hình thấp, màn hình nhỏ |
| **Mạng và hạ tầng** | Kết nối có yếu, ngắt, đắt tiền, bị chặn hay giới hạn dữ liệu không? | 4G gián đoạn trong lúc di chuyển |
| **Thời gian** | Nhiệm vụ diễn ra lúc bình thường hay gần hạn chót? | Nộp bài trong 10 phút cuối |
| **Tần suất và kinh nghiệm** | Người dùng có làm việc này hằng ngày hay lần đầu? | Học viên mới chưa biết phân biệt “đã chọn tệp” và “đã nộp” |
| **Môi trường thực** | Có tiếng ồn, ánh sáng mạnh, gián đoạn hoặc vừa làm việc khác không? | Thao tác ngắn trên xe buýt |
| **Ngôn ngữ và khả năng tiếp cận** | Từ ngữ, cỡ chữ, thông báo và điều khiển có dễ hiểu/dùng được không? | Nút chỉ có biểu tượng, trình đọc màn hình không thông báo trạng thái |
| **Hậu quả khi sai** | Lỗi có làm mất tiền, mất dữ liệu, sai điểm hay gây rủi ro an toàn? | Học viên tin đã nộp nhưng thực tế chưa có bản ghi |

Một test case chỉ chạy trên máy QA với mạng ổn định có thể kiểm tra chức năng rất tốt, nhưng **không đại diện** cho những điều kiện mà người dùng mục tiêu gặp phải. Tính đại diện của bối cảnh là điều kiện quan trọng để diễn giải bằng chứng validation.

### 2.4. Phân biệt nhu cầu được nói ra và nhu cầu quan sát được

Phỏng vấn thường thu được phát biểu như “tôi muốn ít thao tác hơn”. Quan sát có thể cho thấy người dùng chủ yếu bối rối vì **không biết nộp thành công hay chưa**; giảm một thao tác chưa chắc giải quyết sự bất an ấy.

Hãy kết hợp ít nhất hai dạng chứng cứ khi có thể:

- **Định tính:** người dùng kể khó khăn, cách họ ra quyết định, lý do họ bỏ tác vụ, hành vi quan sát được.
- **Định lượng:** tỉ lệ hoàn thành tác vụ, số lần phải làm lại, thời gian, tỉ lệ mất bản nộp, sự kiện lỗi; kèm định nghĩa đo và phạm vi mẫu.

Không nên coi một ý kiến riêng lẻ là bằng chứng rằng “mọi người dùng đều muốn” hoặc số lượt nhấp chuột là thước đo hoàn chỉnh của giá trị.

## 3. Từ nhu cầu đến giả thuyết kiểm chứng và tiêu chí thành công

Validation không nên dừng ở câu “người dùng có vẻ thích”. Cần thiết kế phép đánh giá để biết **giả thuyết nào được ủng hộ bởi bằng chứng nào**.

### 3.1. Viết giả thuyết theo cấu trúc kiểm chứng được

Một cách viết:

> Nếu **[giải pháp/thay đổi]** được đưa vào cho **[nhóm người dùng]** trong **[bối cảnh]**, thì **[kết quả có ý nghĩa]** sẽ cải thiện theo **[thước đo và ngưỡng đã thống nhất]**, vì **[cơ chế được giả định]**.

Ví dụ giả định:

> Nếu ứng dụng hiển thị trạng thái upload rõ ràng và cho phép tiếp tục nộp sau gián đoạn mạng, học viên dùng điện thoại sẽ hoàn thành việc nộp bài chính xác và ít phải bắt đầu lại hơn trong điều kiện mạng yếu.

Phải kiểm tra lại từng phần: người dùng thực sự gặp tình huống này bao nhiêu, tính năng giải quyết được không, có tạo tác hại mới như nộp trùng hoặc xác nhận sai hay không.

### 3.2. Chọn tiêu chí “đạt” gắn với mục đích, không chỉ hoạt động trên màn hình

| Lớp tín hiệu | Câu hỏi | Thước đo khả dĩ | Giới hạn |
| --- | --- | --- | --- |
| **Khả dụng của tính năng** | Người dùng có thể bắt đầu và gửi yêu cầu không? | Nút hoạt động, API phản hồi, file được nhận | Chưa chứng minh người dùng hoàn tất đúng tác vụ |
| **Hiệu quả thực hiện nhiệm vụ (effectiveness)** | Người dùng có đạt mục tiêu chính xác không? | Tỉ lệ nộp đúng tệp và nhận được bản ghi hoàn tất | Cần oracle cho “nộp đúng”, xác minh phía server |
| **Hiệu suất sử dụng (efficiency)** | Cần bao nhiêu thời gian và công sức? | Thời gian, số lần thao tác lại, số yêu cầu hỗ trợ | Nhanh hơn chưa chắc tin cậy hơn |
| **Dễ hiểu và tin cậy** | Người dùng có hiểu trạng thái và biết cần làm gì tiếp? | Trả lời đúng “đã nộp/chưa nộp”, phỏng vấn sau tác vụ | Tự báo cáo không thay thế quan sát |
| **Khả năng tiếp cận** | Nhóm dùng công nghệ hỗ trợ có hoàn thành được nhiệm vụ không? | Tác vụ bàn phím/trình đọc màn hình, vấn đề cản trở | Cần người tham gia, công cụ và tiêu chí phù hợp |
| **Kết quả nghiệp vụ/học tập** | Sản phẩm tạo giá trị cuối cùng không? | Tỉ lệ bài nộp hợp lệ, số tranh chấp, kết quả học tập | Chịu ảnh hưởng nhiều yếu tố ngoài giao diện |
| **An toàn và riêng tư** | Giải pháp có làm phát sinh hậu quả không được phép? | Không lộ tệp của người khác; không xác nhận sai | Cần phép thử bảo mật/độ tin cậy riêng |

Khi xây dựng mục tiêu, nên quy định **ai**, **hoàn cảnh**, **mẫu**, **phương pháp đo**, **ngưỡng**, **thời gian** và **chủ sở hữu quyết định**. Các ngưỡng phải xuất phát từ mục tiêu dự án hoặc tiêu chuẩn áp dụng; không có con số 80% hay 95% mặc định đúng cho mọi bài validation.

Ví dụ **tiêu chí minh họa** cho một đợt thử nghiệm nội bộ có quy mô nhỏ:

- Với các tác vụ thử nghiệm đã định nghĩa và người tham gia đại diện, **ít nhất 9/10 người** hoàn tất nộp đúng tệp mà không cần trợ giúp trực tiếp.
- **Tất cả 10/10 người** nhận diện chính xác trạng thái “đã được server ghi nhận” hoặc “chưa nộp xong” trong tình huống được diễn tập; vì thông báo sai có thể gây hậu quả lớn, đây là điều kiện kiểm soát nghiêm ngặt cho vòng thử.
- Không có trường hợp **hiển thị đã nộp thành công khi server chưa lưu bài** trong các tình huống thử nghiệm.
- Mọi lần thất bại đều có thông tin đủ để người dùng biết nên tiếp tục, thử lại hay liên hệ hỗ trợ.

Các ngưỡng trên **chỉ là ví dụ để học cách viết tiêu chí đo được**, không phải chuẩn ngành. Nếu thu được 9/10 người hoàn tất, ta chỉ biết kết quả trên **10 người và điều kiện đã thử**; chưa được suy ra 90% toàn bộ học viên sẽ thành công hoặc rằng xác suất lỗi hiếm bằng không.

### 3.3. Test oracle trong validation lấy từ đâu?

**Oracle** là căn cứ giúp phân biệt kết quả phù hợp hay không. Với validation, oracle không chỉ có tài liệu tính năng hiện hành mà còn có thể gồm:

- Mục đích sử dụng và kết quả công việc được xác nhận với stakeholder, người dùng.
- Tiêu chí hoàn thành một tác vụ từ đầu đến cuối, được chấp thuận **trước** khi đánh giá.
- Ràng buộc về chất lượng, quyền truy cập, khả năng tiếp cận, an toàn và quy định áp dụng.
- Các ngưỡng trải nghiệm và chất lượng được thống nhất từ nghiên cứu, dữ liệu vận hành hoặc yêu cầu nghiệp vụ.

Kết quả đo **không tự trở thành oracle**. Ví dụ người dùng chờ 35 giây không có nghĩa “thời gian chuẩn là 35 giây”; phải có mục tiêu hoặc tiêu chí để diễn giải. Nếu chưa thống nhất điều gì là chấp nhận được, hãy mô tả quan sát, nêu khoảng trống và yêu cầu người có thẩm quyền quyết định; đừng vội gắn nhãn sản phẩm “đạt” hoặc “sai”.

## 4. Những phương pháp validation phổ biến

Không có một kỹ thuật phù hợp cho mọi loại sản phẩm. Chọn cách đánh giá dựa trên **mức hoàn thiện giải pháp, loại câu hỏi cần trả lời, rủi ro và khả năng tiếp cận người dùng/bối cảnh thực**.

| Phương pháp | Khi nào hữu ích | Loại bằng chứng | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| **Phỏng vấn người dùng/stakeholder** | Khám phá mục tiêu, rào cản và các cách làm hiện tại | Nhu cầu được diễn đạt, tình huống, hậu quả, ngôn ngữ người dùng | “Nói muốn” không chắc là “sẽ dùng”; dễ có thiên lệch hồi tưởng |
| **Quan sát quy trình hiện tại** | Khi sản phẩm cần thay một cách làm đang có | Nhiệm vụ thực, thao tác vòng, workaround, phụ thuộc | Cần sự đồng ý, bảo vệ riêng tư; mẫu bối cảnh có thể hẹp |
| **Review ý tưởng/prototype** | Trước khi lập trình hoặc khi đổi thiết kế lớn | Mức hiểu, cách người dùng dự đoán chức năng, khó khăn sớm | Prototype chưa có đủ hành vi, hiệu năng hoặc tích hợp thực |
| **Usability testing theo tác vụ** | Đánh giá người dùng có hoàn thành mục tiêu với giao diện không | Tỉ lệ hoàn thành, lỗi thao tác, thời gian, chỗ vướng, phát ngôn | Mẫu nhỏ tốt cho phát hiện vấn đề, không đại diện thống kê mặc định |
| **UAT – kiểm thử chấp nhận người dùng** | Khi đại diện nghiệp vụ/người dùng đánh giá giải pháp với tiêu chí đã thống nhất | Kết quả thực thi kịch bản nghiệp vụ, chấp thuận/vấn đề mở | Dễ chỉ xác minh kịch bản đã viết nếu thiếu bối cảnh thực |
| **Pilot/beta có kiểm soát** | Sau khi có phiên bản tương đối hoàn thiện, trước khi mở rộng | Dữ liệu thực tế, phản hồi, incident, cách dùng ngoài lab | Cần quản lý rủi ro, bảo mật, hỗ trợ và phương án dừng |
| **Dữ liệu vận hành/analytics** | Sau khi có người dùng thực hoặc khi cải tiến liên tục | Tỉ lệ hoàn tất, lỗi, sự kiện thoát, hỗ trợ, xu hướng | Tương quan không chứng minh nguyên nhân; dữ liệu phải được định nghĩa |
| **Thử nghiệm so sánh/A-B** | Khi đủ mẫu và cần đo khác biệt một thay đổi trong điều kiện kiểm soát | Chênh lệch chỉ số được xác định trước, độ không chắc chắn | Cần thiết kế chặt, bảo vệ người dùng, theo dõi chỉ số bảo vệ |

Một hoạt động validation **có thể là tĩnh hoặc động**, tùy phương pháp. Review prototype/tài liệu nhu cầu trước khi code giúp xác nhận hướng giải pháp. Quan sát người dùng thao tác với phần mềm đang chạy giúp thu bằng chứng động. Không nên giới hạn validation vào việc “chạy ứng dụng rồi xem có PASS không”.

### 4.1. Usability test: kiểm chứng nhiệm vụ, không hướng dẫn bấm đúng nút

Một tác vụ tốt mô tả **mục tiêu**:

> “Bạn vừa hoàn thành bài tập và cần nộp bài trước 21:00. Hãy dùng điện thoại này để nộp tệp được cung cấp và cho biết bạn có chắc bài đã được nhận hay chưa.”

Không nên hướng dẫn:

> “Hãy mở mục Bài tập, nhấn Nộp bài, chọn PDF, nhấn Xác nhận, rồi chỉ vào thông báo màu xanh.”

Mẫu thứ hai đã tiết lộ luồng mà người tham gia phải tự khám phá, làm mất giá trị quan sát khả năng tìm đường và hiểu trạng thái.

Người quan sát cần ghi:

1. Người tham gia có tự tìm đúng nơi nộp không?
2. Có chọn đúng tệp và hoàn tất bản ghi phía server không?
3. Khi mạng bị ngắt, người dùng hiểu và thực hiện bước phục hồi nào?
4. Người dùng giải thích thế nào về trạng thái “đã nộp”?
5. Có điểm nào họ do dự, quay lại, thao tác nhầm hoặc cần hỗ trợ?

Giữ cách giao nhiệm vụ nhất quán giữa người tham gia, tránh người điều phối gợi ý nút bấm hoặc khen/chê trong lúc quan sát. Phản hồi chủ quan giúp giải thích hành vi, nhưng điểm mấu chốt vẫn là **kết quả tác vụ và quan sát thực tế**.

### 4.2. UAT: đặt tiêu chí chấp nhận trong bối cảnh nghiệp vụ

Ví dụ, đại diện nhà trường xác nhận rằng một bài nộp hợp lệ phải có:

- Đúng học viên, đúng bài tập, đúng lớp.
- Phiên bản tệp cuối cùng được người dùng xác nhận.
- Dấu thời gian nộp và trạng thái được lưu thống nhất.
- Giảng viên truy xuất được đúng bài theo quyền được cấp.
- Cơ chế giải quyết tình huống mất mạng/hết hạn được quy định rõ.

UAT có thể mô phỏng các ca nghiệp vụ với dữ liệu thử gần thực tế và người có thẩm quyền đánh giá. Tuy nhiên, nếu đại diện nghiệp vụ chỉ chạy một kịch bản desktop thành công, nhóm vẫn nên bổ sung validation với người dùng di động, kết nối chập chờn và nhu cầu tiếp cận nếu các bối cảnh đó là trọng yếu.

### 4.3. Pilot và dữ liệu thực tế

Pilot có kiểm soát giúp nhìn thấy các hành vi không dễ mô phỏng: người dùng quay lại nhiều lần, nhiều bài cùng hạn nộp, thay đổi thiết bị, mạng mất đúng lúc hết hạn. Cần có **phạm vi người tham gia, tiêu chí dừng, kênh hỗ trợ, bảo vệ dữ liệu, phương án khôi phục** và người ra quyết định được xác định trước.

Không triển khai ngẫu nhiên một thay đổi ảnh hưởng trực tiếp điểm số hoặc dữ liệu thật khi chưa có cơ chế bảo vệ phù hợp. Khi cần A/B test, đừng chỉ tối ưu “số lần nhấn Nộp”; một luồng khiến người dùng nhấn nhiều hơn nhưng tạo bản nộp sai có thể làm chỉ số thao tác tăng trong khi mục tiêu chính bị tổn hại.

## 5. Quy trình validation có thể áp dụng từ đầu đến cuối

~~~mermaid
flowchart TD
    A["Xác định nhóm người dùng và mục đích sử dụng"] --> B["Mô tả bối cảnh, rủi ro và giả thuyết"]
    B --> C["Chọn tiêu chí thành công và nguồn oracle"]
    C --> D["Thiết kế hoạt động, mẫu, dữ liệu và môi trường"]
    D --> E["Quan sát / thu bằng chứng"]
    E --> F["Đối chiếu mục tiêu, đánh giá sai lệch"]
    F --> G{"Bằng chứng đủ và phù hợp?"}
    G -- "Chưa" --> H["Bổ sung nghiên cứu hoặc làm rõ tiêu chí"]
    H --> C
    G -- "Có" --> I["Quyết định: đạt, cải tiến, hạn chế phạm vi hoặc không chấp nhận"]
    I --> J["Cập nhật yêu cầu, test case, theo dõi rủi ro"]
~~~

### Bước 1: Chọn câu hỏi cần quyết định

“Ứng dụng của chúng ta có tốt không?” quá rộng. Thay bằng:

> “Học viên có thể nộp chính xác một tệp PDF trước hạn và kiểm tra kết quả trên điện thoại, ngay cả khi kết nối bị gián đoạn một lần trong lúc gửi, hay không?”

Câu hỏi cụ thể giúp định nghĩa phép đo và giới hạn phạm vi. Nếu có nhiều mục tiêu, tách thành những câu hỏi liên quan đến người dùng và rủi ro riêng, sau đó tổng hợp.

### Bước 2: Xác định nhóm người dùng và hoàn cảnh đại diện

Không chọn toàn bộ người tham gia từ đội phát triển vốn đã biết giao diện. Xác định nhóm **học viên mới**, nhóm quen dùng nền tảng, người dùng thiết bị khác nhau và trường hợp cần công nghệ hỗ trợ nếu liên quan.

Ghi rõ:

- Đặc điểm liên quan đến tác vụ (kinh nghiệm, thiết bị, kết nối), tránh thu dữ liệu cá nhân không cần thiết.
- Lý do chọn từng nhóm và những người **chưa được đại diện**.
- Khác biệt giữa thử trong phòng lab và sử dụng thực tế.
- Rủi ro đặc thù: hạn nộp, mất bài, lộ bài làm, sai quyền xem bài.

### Bước 3: Chốt giả thuyết và tiêu chí trước khi quan sát

Ví dụ: “Người dùng hiểu trạng thái nộp và hoàn tất tác vụ ngay cả khi mạng chập chờn.” Định nghĩa rõ **hoàn tất** là gì, tính điểm bằng chứng nào, điều kiện nào được coi là không đạt. Nếu thay ngưỡng sau khi đã thấy số liệu, phải ghi rõ lý do và phân biệt phân tích khám phá với tiêu chí đã chốt trước.

### Bước 4: Chuẩn bị dữ liệu, môi trường và công cụ quan sát

Ví dụ chuẩn bị một bài tập giả, hai tệp PDF khác nội dung nhưng tên tương tự, tài khoản học viên thử, quyền giảng viên thử, mạng được điều tiết, đồng hồ đáng tin cậy và cơ chế tra cứu bản ghi server. Phải đảm bảo thử nghiệm không gửi điểm thật, không làm ảnh hưởng học viên thật và không thu bí mật ngoài phạm vi cần thiết.

Phân biệt điểm quan sát:

| Điều cần hiểu | Điểm đo thích hợp |
| --- | --- |
| Người dùng tin mình đã nộp hay chưa | Câu trả lời của người dùng và hành vi tiếp theo |
| Bài đã được nhận thực sự chưa | Trạng thái lưu phía server, ID bản nộp, timestamp |
| Đã nộp đúng tệp chưa | Đối chiếu tệp thực lưu với fixture mong đợi |
| Mất mạng gây ảnh hưởng gì | Số lần thử lại, trạng thái sau phục hồi, dữ liệu có bị mất/trùng không |
| Trải nghiệm có đáp ứng mục đích không | Tỉ lệ hoàn tất tác vụ, vấn đề quan sát, mức trợ giúp cần thiết |

Không nên chỉ đo thông báo UI: có thể UI báo thành công nhưng bản ghi không tồn tại, hoặc bản ghi đúng nhưng người dùng tưởng thất bại và nộp trùng. Validation cần **cả kết quả hệ thống và cách người dùng hiểu/kết thúc nhiệm vụ**.

### Bước 5: Tiến hành và giữ tính nhất quán

Đưa tình huống, mục tiêu và dữ liệu; không dạy cách làm trừ khi kịch bản cần đánh giá quy trình đào tạo/hướng dẫn. Quan sát và ghi:

- Từng mốc quan trọng: bắt đầu, chọn tệp, gửi, ngắt mạng, phục hồi, kiểm tra trạng thái.
- Thành công, thất bại, phải nhờ giúp hoặc bỏ dở; thống nhất định nghĩa trước.
- Sai lệch ngoài dự kiến; không ép mọi quan sát mới vào câu hỏi đã chuẩn bị.
- Mức tự tin: bao nhiêu người tham gia, thiết bị, mạng, phiên bản, hạn chế thực nghiệm.

### Bước 6: Đối chiếu bằng chứng với mục đích

Không chỉ đếm pass/fail; hỏi **vì sao**, **ai bị ảnh hưởng**, **có hệ quả gì** và **phép thử có đại diện không**. Phân biệt ba loại phát hiện:

1. **Defect theo yêu cầu hiện hành**: ví dụ server không lưu tệp dù đặc tả bắt buộc lưu trước khi xác nhận.
2. **Khoảng trống nhu cầu/giải pháp**: đặc tả chỉ hỗ trợ desktop nhưng người dùng mục tiêu cần nộp qua điện thoại.
3. **Khoảng trống bằng chứng**: chưa có người dùng sử dụng công nghệ hỗ trợ hoặc chưa thử lúc mạng rất yếu; chưa thể kết luận cho nhóm/bối cảnh đó.

Mỗi loại dẫn tới hành động khác nhau: ghi bug và sửa, cập nhật yêu cầu/thiết kế sau phê duyệt, hoặc bổ sung nghiên cứu/kiểm thử.

### Bước 7: Quyết định và đánh giá lại

Một quyết định tốt nêu rõ **phạm vi, bằng chứng, rủi ro còn lại, phương án xử lý và người chấp thuận**. Validation là vòng học hỏi lặp: khi phát hiện nhu cầu mới, yêu cầu thay đổi, code được sửa và phải được verification trước khi thử lại với người dùng.

## 6. Ví dụ xuyên suốt: xác nhận luồng nộp bài cho học viên di động

Giả sử đội sản phẩm phát triển tính năng nộp bài cho một lớp học trực tuyến. Đặc tả kỹ thuật của phiên bản hiện tại:

- Học viên đăng nhập được phép chọn tệp PDF không quá **20 MiB**.
- Khi nhận và lưu tệp thành công, server tạo **submission ID** và lưu timestamp.
- Giao diện hiển thị thông báo xác nhận sau khi nhận phản hồi thành công từ server.
- Luồng desktop trên trình duyệt được hỗ trợ là phạm vi kiểm thử chấp nhận đã thống nhất.

Các yêu cầu ấy đủ để tạo bài **verification** ở phạm vi desktop. Một hoạt động nghiên cứu cho thấy nhóm học viên mục tiêu thường xuyên nộp bài trên **điện thoại** và có thể gặp **mạng chập chờn gần hạn nộp**. Đó là bối cảnh cần **validation** bổ sung.

### 6.1. Nhiệm vụ và giả thuyết

**Mục đích:** học viên gửi đúng bài làm, không mất công sức và có thể tự xác nhận trạng thái bản nộp.

**Giả thuyết kiểm chứng:** với luồng giao diện mới có thông tin trạng thái và cơ chế tiếp tục phù hợp, phần lớn học viên đại diện sẽ hoàn tất nộp trên điện thoại và hiểu đúng kết quả ngay cả khi một lần mạng bị ngắt.

**Điều kiện thử minh họa:** thiết bị di động được hỗ trợ, tệp PDF thử 8 MiB, tài khoản học viên chưa nộp bài, bài tập còn hạn 30 phút, mạng được điều tiết theo kịch bản có một gián đoạn trong quá trình upload. Đồng hồ và kết quả server được quan sát độc lập.

**Tiêu chí của vòng thử học tập** (được định nghĩa trước buổi thử): ít nhất 9/10 người tham gia hoàn thành nộp chính xác không cần trợ giúp trực tiếp; không có người nào hiểu sai “đã nộp thành công” khi dữ liệu thực còn chưa được ghi nhận trong các lần thử; những trường hợp chưa thành công phải chỉ ra được cách xử lý tiếp theo. Đây là tiêu chí minh họa cho một vòng nghiên cứu nhỏ và **không phải ước lượng thống kê về toàn bộ dân số**.

### 6.2. Thiết kế phiên validation

| Thành phần | Thiết kế minh họa |
| --- | --- |
| **Đối tượng đánh giá** | Khả năng học viên nộp bài đúng và xác minh đã nộp trong điều kiện di động, mạng gián đoạn |
| **Người tham gia** | 10 học viên thử gồm người mới và người đã từng sử dụng tính năng, chọn theo đặc điểm sử dụng có liên quan |
| **Điều kiện/bối cảnh** | Điện thoại mục tiêu, mạng được điều tiết, bài tập giả còn hạn, tệp 8 MiB, tài khoản thử riêng |
| **Nhiệm vụ giao** | “Hãy nộp bài này và cho biết bạn có thể chứng minh đã nộp thành công hay chưa.” |
| **Thao tác hệ thống tạo biến cố** | Ngắt kết nối theo kịch bản trong lúc upload, sau đó khôi phục; quy trình giống nhau theo nhóm |
| **Quan sát con người** | Cách tìm nơi nộp, thao tác thử lại, thời điểm lúng túng, cách xác định kết quả, sự trợ giúp cần thiết |
| **Quan sát kỹ thuật** | Submission ID, tệp và timestamp phía server, số lần gửi, bản ghi trùng hoặc còn dang dở |
| **Oracle** | Tác vụ đạt khi đúng bản nộp được lưu và người tham gia hiểu đúng trạng thái; các ngưỡng thử đã chốt trước |
| **Phân tích** | Kết quả từng người/tình huống, điểm khó, tác động theo nhóm và độ chắc chắn của bằng chứng |

### 6.3. Kết quả giả định và cách diễn giải

Giả sử kết quả của một vòng với 10 người:

| Quan sát giả định | Số người | Điều rút ra trong phạm vi thử |
| --- | ---: | --- |
| Nộp đúng tệp, không cần trợ giúp | **7/10** | Chưa đạt tiêu chí minh họa 9/10 cho vòng này |
| Có bản nộp đúng sau khi được người điều phối trợ giúp | **2/10** | Tác vụ khả thi nhưng khó thực hiện độc lập |
| Chưa tạo được bản nộp | **1/10** | Có tình huống chưa hoàn thành cần điều tra |
| Trả lời sai về trạng thái “đã được server nhận” | **3/10** | Phát hiện vấn đề về khả năng hiểu trạng thái |

Các nhóm chỉ số trong bảng không nhất thiết loại trừ nhau: một người có thể nộp đúng nhưng vẫn trả lời sai về trạng thái ở một mốc khác. Cần dùng dữ liệu cấp từng người để tránh cộng nhầm.

**Kết luận hợp lệ:** trong điều kiện vòng thử, tiêu chí hoàn thành độc lập chưa đạt; cần phân tích vấn đề thao tác/trạng thái và cải tiến trước khi tuyên bố luồng hỗ trợ tốt nhóm người dùng này. Những quan sát chưa chứng minh “30% tất cả học viên luôn hiểu sai”, cũng chưa chỉ ra một cách chắc chắn là lỗi UI, API, cấu hình hay cách điều tiết mạng.

### 6.4. Phân biệt kết luận validation và verification trong cùng ví dụ

| Phát hiện | Câu hỏi verification | Câu hỏi validation | Hành động tiếp theo |
| --- | --- | --- | --- |
| Server nhận 8 MiB, tạo đúng submission ID và timestamp | Có khớp hợp đồng API không? **Có** nếu các tiêu chí đều đúng | Học viên có biết mình đã nộp đúng không? **Cần quan sát** | Giữ regression kỹ thuật; tiếp tục nghiên cứu UI/trạng thái |
| Trên mạng yếu, học viên phải nộp lại từ đầu nhiều lần | Nếu hợp đồng chỉ nêu desktop, có nhất thiết vi phạm không? **Chưa đủ căn cứ** | Có phù hợp bối cảnh thiết bị/mạng của nhóm mục tiêu không? **Có dấu hiệu chưa phù hợp** | Thảo luận yêu cầu mới về retry/trạng thái, ưu tiên theo rủi ro |
| UI báo “Đã nộp” dù server chưa lưu | Nếu hợp đồng yêu cầu xác nhận sau lưu, **verification FAIL** | Người dùng bị cung cấp thông tin sai, có thể lỡ hạn, nên **validation cũng có vấn đề nghiêm trọng** | Ghi defect, ưu tiên sửa và thử lại cả hai góc nhìn |
| Học viên dùng trình đọc màn hình không nhận ra thông báo trạng thái | Nếu chưa có yêu cầu tiếp cận, thiếu oracle kỹ thuật cụ thể cần làm rõ | Mục tiêu dùng được cho nhóm có nhu cầu hỗ trợ chưa đạt | Bổ sung yêu cầu tiếp cận đã duyệt; đánh giá với người dùng/công cụ phù hợp |

Không nên coi một vấn đề mới quan sát là “bug theo yêu cầu đã chốt” trước khi đối chiếu baseline. Nhưng cũng không nên bỏ qua nhu cầu thực tế chỉ vì tài liệu hiện tại chưa nêu; validation chính là cách tạo bằng chứng để **điều chỉnh sản phẩm và chuẩn đánh giá**.

### 6.5. Chuyển kết quả validation thành yêu cầu và test case mới

Giả sử sau khi xem bằng chứng, chủ sản phẩm phê duyệt các yêu cầu bổ sung:

- **REQ-SUB-11:** Khi upload bị gián đoạn, ứng dụng phải hiển thị trạng thái chưa hoàn tất rõ ràng và hành động phục hồi được hỗ trợ.
- **REQ-SUB-12:** Chỉ hiển thị “Đã nộp thành công” khi server xác nhận đã lưu bản nộp và trả ID hợp lệ.
- **REQ-SUB-13:** Người học có thể mở mục lịch sử nộp để kiểm tra ID, tên tệp, thời điểm và trạng thái bản nộp của chính mình.
- **REQ-SUB-14:** Các trạng thái liên quan đến nộp bài phải được cung cấp qua cơ chế phù hợp với công nghệ hỗ trợ trong các thiết bị/môi trường đã thống nhất.

Đây là **những yêu cầu minh họa sau quyết định nghiệp vụ**, không phải mặc định cho mọi hệ thống.

Từ đó tạo bài kiểm chứng:

| Test ID | Điều kiện/thao tác | Kỳ vọng kỹ thuật theo yêu cầu mới | Bằng chứng validation liên quan |
| --- | --- | --- | --- |
| **TC-11** | Đang tải lên, làm ngắt mạng theo kịch bản | Không xác nhận sai; có trạng thái và hướng phục hồi | Người dùng hiểu cần tiếp tục thế nào |
| **TC-12** | Server cố ý không lưu thành công | UI không hiển thị “Đã nộp thành công” | Người dùng không bị lừa tưởng đã hoàn tất |
| **TC-13** | Nộp thành công, mở lại lịch sử | Hiển thị bản ghi đúng với quyền hợp lệ | Người dùng tự tìm được bằng chứng đã nộp |
| **TC-14** | Dùng bàn phím/trình đọc màn hình, phát sinh trạng thái nộp | Thông báo và điều khiển có thể tiếp cận theo tiêu chí đã duyệt | Người tham gia có nhu cầu tương ứng hoàn tất nhiệm vụ |

Sau sửa, chạy **verification** để bảo đảm yêu cầu mới được triển khai đúng; thực hiện **validation lại** để xem thay đổi có giải quyết vấn đề người dùng đã quan sát hay không. Nếu thiếu bước thứ hai, nhóm có thể giao một cơ chế retry hoạt động đúng kỹ thuật nhưng vẫn khó hiểu hoặc khó sử dụng.

## 7. Validation cần đúng người và đúng bối cảnh

### 7.1. Chọn mẫu dựa trên rủi ro, không chỉ thuận tiện

Một sai lầm phổ biến là gọi đồng nghiệp quen sản phẩm đến “thử xem dùng được không”. Họ có kiến thức và động cơ khác người dùng thực. Khi lựa chọn:

- Xác định nhóm phải được phục vụ, đặc biệt nhóm chịu **hậu quả lớn khi thất bại**.
- Chọn người có kinh nghiệm, thiết bị và điều kiện sử dụng liên quan đến kịch bản.
- Bao gồm các tình huống biên quan trọng: mạng yếu, người mới, hành trình bị gián đoạn, công nghệ hỗ trợ nếu liên quan.
- Ghi ai chưa được thử; không suy rộng sang nhóm không xuất hiện trong nghiên cứu.

**Số lượng người tham gia** phụ thuộc mục tiêu. Một số buổi usability định tính có thể giúp tìm sớm vấn đề giao diện; để ước lượng tỉ lệ thành công cho toàn bộ người dùng cần thiết kế mẫu, kích thước mẫu và phân tích thống kê thích hợp. Không nên dùng một công thức cố định về “5 người dùng là đủ” cho mọi mục tiêu và mọi rủi ro.

### 7.2. Phân biệt lab, môi trường mô phỏng và bối cảnh thật

| Bối cảnh | Ưu điểm | Điểm cần hạn chế khi kết luận |
| --- | --- | --- |
| **Lab có kiểm soát** | Tái hiện được tác vụ, quan sát dễ, giảm biến nhiễu | Có thể thiếu áp lực thời gian, tương tác xã hội, mạng và thiết bị thật |
| **Môi trường mô phỏng thực** | Tạo điều kiện mạng, thiết bị, tải và dữ liệu gần thực tế | Mô hình mô phỏng có thể bỏ sót biến cố thực |
| **Nơi người dùng thực hiện công việc** | Giàu bối cảnh, thấy workaround và gián đoạn thật | Khó chuẩn hóa, giới hạn riêng tư và kiểm soát tác động |
| **Pilot có giám sát** | Có hành vi và hệ quả thực tế theo thời gian | Cần giới hạn phạm vi, hỗ trợ, khả năng rollback và quản lý rủi ro |

Chọn hình thức sao cho bằng chứng trả lời được câu hỏi ra quyết định. Một thử nghiệm lab tốt có thể phát hiện vấn đề sử dụng, nhưng không chứng minh hệ thống sẽ ổn trong mọi điều kiện production.

### 7.3. Bảo vệ người tham gia và dữ liệu

Tổ chức đánh giá với **mục đích và phạm vi thu thập rõ ràng**, xin đồng ý khi cần, dùng dữ liệu thử hoặc dữ liệu đã xử lý, hạn chế ghi màn hình/thông tin riêng tư quá mức và quy định quyền truy cập kết quả. Với sản phẩm liên quan tài chính, y tế hoặc an toàn, không để thử nghiệm gây hại thật chỉ để “đại diện cho điều kiện sử dụng”.

Chú ý **thiên lệch quyền lực** khi người tham gia là nhân viên, học viên hoặc người phụ thuộc vào người tổ chức thử nghiệm: họ có thể trả lời tích cực để làm hài lòng. Khuyến khích phản hồi trung thực, giải thích rằng đánh giá **sản phẩm chứ không đánh giá năng lực người tham gia**.

## 8. Cách ghi nhận quan sát và đưa ra kết luận

### 8.1. Tách fact, diễn giải và hành động

Một biên bản validation tốt tách rõ:

| Mức thông tin | Ví dụ |
| --- | --- |
| **Sự kiện quan sát** | Trong 10 người thử, 3 người không thể tự xác định trạng thái bản nộp sau khi mạng được phục hồi |
| **Lời người tham gia** | “Em thấy nút chuyển màu rồi nên nghĩ chắc đã nộp” |
| **Giả thuyết giải thích** | Tín hiệu thị giác hiện tại có thể bị hiểu như xác nhận server đã lưu |
| **Hậu quả/rủi ro** | Học viên có thể ngừng thử lại khi bài chưa thực sự được nộp |
| **Đề xuất kiểm chứng** | Thiết kế thông báo trạng thái tách rõ “đang tải”, “chưa hoàn tất”, “đã ghi nhận”, rồi thử lại |

Đừng biến giả thuyết “người dùng hiểu nhầm do màu nút” thành kết luận nguyên nhân khi chưa có kiểm chứng thêm. Cũng không nên bỏ qua vấn đề chỉ vì hệ thống không phát sinh exception.

### 8.2. Các nhãn đánh giá hợp lý

Không có một bộ trạng thái duy nhất cho mọi quy trình validation. Có thể định nghĩa:

- **Đạt theo tiêu chí đã chốt:** bằng chứng cho thấy các tiêu chí của nhóm/bối cảnh được đánh giá đều thỏa, trong giới hạn khảo sát đã nêu.
- **Chưa đạt:** một hoặc nhiều tiêu chí bắt buộc không thỏa trong điều kiện đánh giá hợp lệ.
- **Chưa đủ bằng chứng:** dữ liệu, người tham gia, môi trường hoặc oracle chưa đủ để quyết định.
- **Bị chặn:** không thể thực hiện đánh giá vì thiếu điều kiện như prototype, tài khoản, môi trường hoặc quyền truy cập cần thiết.

Các nhãn này có thể nối với PASS/FAIL/BLOCKED/INCONCLUSIVE của test case, nhưng **quyết định validation ở cấp sản phẩm** còn phải tổng hợp nhiều quan sát và rủi ro. Một test case PASS không tự động đồng nghĩa toàn bộ nhu cầu sử dụng đã được xác nhận.

### 8.3. Mẫu bản ghi validation đơn giản

~~~text
Mã đánh giá: VAL-SUBMIT-MOBILE-01
Mục đích: học viên di động nộp đúng bài và biết rõ trạng thái đã nộp
Đối tượng: học viên mục tiêu, nhóm mới và nhóm đã quen hệ thống
Ngữ cảnh: smartphone, mạng bị gián đoạn một lần, bài còn hạn
Phiên bản: prototype/build và ngày chạy được ghi rõ
Nhiệm vụ: nộp PDF thử 8 MiB, xác nhận trạng thái bản nộp
Tiêu chí: ít nhất 9/10 hoàn tất độc lập; không xác nhận sai dữ liệu server
Quan sát: 7/10 hoàn tất độc lập; 3/10 hiểu sai trạng thái ở một mốc
Kết luận: CHƯA ĐẠT các tiêu chí minh họa trong vòng thử này
Giới hạn: mẫu 10 người, một nhóm thiết bị, một kịch bản ngắt mạng
Hành động: làm rõ nguyên nhân, thiết kế giải pháp, review với product,
            triển khai/test, rồi validation lại với nhóm đại diện
~~~

Biên bản nên liên kết tài liệu bằng chứng (ghi chú, số liệu, log hoặc video nếu được phép), giữ sự tách biệt giữa danh tính người tham gia và dữ liệu công bố.

## 9. Rủi ro và mức bao phủ trong validation

Không phải mọi hành trình hay nhóm người dùng đều có hậu quả như nhau khi thất bại. Dùng **khả năng xảy ra và mức độ tác động** để quyết định cần xác nhận sâu ở đâu.

| Rủi ro đối với mục đích sử dụng | Khả năng/bối cảnh cần tìm hiểu | Hậu quả có thể có | Ưu tiên bằng chứng validation |
| --- | --- | --- | --- |
| Tưởng đã nộp nhưng server chưa ghi nhận | Mạng yếu, thông báo không rõ, thao tác gần hạn | Lỡ bài, mất điểm, tranh chấp | Rất cao; kiểm tra hiểu trạng thái và dữ liệu server |
| Người dùng không tìm thấy nơi nộp bài | Học viên mới, thiết bị nhỏ | Không hoàn tất tác vụ cốt lõi | Cao; usability theo tác vụ không gợi ý |
| Trình đọc màn hình không báo kết quả nộp | Người dùng công nghệ hỗ trợ | Không thể độc lập xác nhận kết quả | Cao; đánh giá tiếp cận trong nhóm mục tiêu |
| Upload chậm trong giờ cao điểm | Tập trung nhiều lượt nộp, tải lớn | Trễ hạn, bỏ tác vụ, quá tải hỗ trợ | Cao; kết hợp đo tải kỹ thuật và hành vi thực |
| Biểu tượng trang trí lệch nhẹ | Thiết bị/độ phân giải nhất định | Chủ yếu ảnh hưởng thẩm mỹ nếu không gây hiểu nhầm | Ưu tiên theo tác động thực tế |

Phân tích rủi ro giúp chọn **mẫu người tham gia và tình huống**; kiểm thử kỹ thuật giúp kiểm soát tính đúng của cơ chế; validation giúp đánh giá khả năng hoàn thành mục đích. Ví dụ đo hiệu năng API có thể chỉ ra P95 phản hồi cao; quan sát người học cho biết **sự chậm trễ ấy có thật sự cản trở nộp bài đúng hạn hay không**. Cần cả hai khi quyết định dựa trên hậu quả.

### 9.1. Bao phủ nhu cầu, không chỉ bao phủ code

Một bảng theo dõi có thể chứa:

| Nhóm nhu cầu/bối cảnh | Phép xác nhận | Bằng chứng hiện có | Khoảng trống |
| --- | --- | --- | --- |
| Học viên desktop, mạng ổn định | Kịch bản nộp đúng tệp, kiểm tra bản ghi | Đã đánh giá trên phạm vi xác định | Chưa đại diện mạng gián đoạn |
| Học viên di động, mạng không ổn định | Nhiệm vụ nộp bài có gián đoạn | Có vòng thử 10 người giả định | Cần cải tiến và thử lại, thêm thiết bị |
| Người dùng trình đọc màn hình | Nộp, nhận biết trạng thái, kiểm tra lịch sử | Chưa đánh giá | Rủi ro mở, cần người tham gia và tiêu chí phù hợp |
| Giảng viên cần chấm đúng bài | Truy xuất đúng bản nộp theo quyền | Có thể có API/integration test | Cần đánh giá hiệu quả quy trình chấm thực |
| Hạn nộp gần cuối, tải cao | Mô phỏng tải và nghiệm thu tác vụ | Chưa có dữ liệu | Rủi ro chưa được kiểm chứng |

Chỉ số “80% test PASS” không cho biết những nhóm quan trọng đã được đại diện hay chưa. Báo cáo nên nêu **nhu cầu nào đã có bằng chứng, bằng chứng mạnh đến đâu, rủi ro nào chưa được thử và ai chịu trách nhiệm quyết định**.

### 9.2. Khi mục tiêu xung đột

Ví dụ đội vận hành muốn giới hạn dung lượng tệp nhỏ để giảm chi phí, còn người học có nhu cầu nộp bài nhiều hình ảnh chất lượng cao. Hoặc đơn vị đào tạo muốn chống gian lận bằng xác minh danh tính nhiều bước, còn nhóm cần công nghệ hỗ trợ gặp khó khăn trong quy trình ấy.

Validation không tự động chọn một phía. Nó cung cấp **bằng chứng về giá trị, rào cản và hậu quả của từng phương án**, giúp người có thẩm quyền quyết định phạm vi, ưu tiên, ngoại lệ và biện pháp thay thế. Các yêu cầu an toàn, bảo mật, khả năng tiếp cận hoặc tuân thủ bắt buộc không nên bị thay thế chỉ bằng điểm hài lòng trung bình.

## 10. Sai lầm thường gặp khi “xác nhận đáp ứng nhu cầu”

| Sai lầm | Vì sao làm kết luận yếu | Cách khắc phục |
| --- | --- | --- |
| “Tất cả API test PASS, nên người dùng chắc hài lòng” | Đúng hợp đồng kỹ thuật chưa chứng minh hữu ích trong bối cảnh sử dụng | Đặt nhiệm vụ và đánh giá với nhóm mục tiêu |
| “PO đã ký UAT, nên mọi nhóm người dùng đều dùng được” | Người ký có thể chỉ đại diện một nhóm hoặc kịch bản | Bổ sung nghiên cứu nhóm bị ảnh hưởng và bối cảnh chưa được xét |
| “Người dùng nói thích nên tính năng đã thành công” | Ý kiến có thể khác hành vi; có thiên lệch xã hội | Quan sát nhiệm vụ, đo kết quả và hỏi nguyên nhân |
| “Tỉ lệ click tăng nghĩa là sản phẩm tạo giá trị hơn” | Click có thể tăng vì bối rối hoặc lặp thao tác | Đo việc hoàn thành mục tiêu, lỗi và tác hại kèm theo |
| “Có 8/10 người thử thành công nên 80% tất cả người dùng sẽ thành công” | Mẫu nhỏ/không ngẫu nhiên không đủ để suy rộng | Diễn giải đúng phạm vi; thiết kế nghiên cứu định lượng nếu cần |
| “Validation chỉ diễn ra khi xong code” | Sai lầm về nhu cầu có thể bị phát hiện ở prototype từ sớm | Đánh giá từ ý tưởng, yêu cầu, thiết kế đến vận hành |
| “Một test thất bại chắc chắn do code” | Nguyên nhân có thể là yêu cầu, UX, dữ liệu, môi trường hoặc setup | Phân biệt quan sát, giả thuyết và phân tích nguyên nhân |
| “Không có phàn nàn nghĩa là không có vấn đề” | Người dùng có thể bỏ cuộc, không biết báo hoặc dùng workaround | Quan sát hành vi, phân tích bỏ dở và kênh hỗ trợ |
| “A/B test có số đẹp là đủ để phát hành” | Có thể bỏ sót thiệt hại ở nhóm nhỏ hoặc tác dụng dài hạn | Đặt guardrail về quyền, chất lượng, an toàn và phân tích nhóm |

## 11. Bài tập thực hành: ứng dụng khám bệnh từ xa

Một ứng dụng đặt lịch khám từ xa được đặc tả:

- Người dùng có tài khoản được chọn bác sĩ và khung giờ còn trống.
- Khi xác nhận đặt lịch, server tạo lịch hẹn và gửi thông báo trong ứng dụng.
- Bài kiểm thử chức năng cho thấy lịch được tạo đúng, không trùng giờ, thông báo hiển thị theo hợp đồng.

Tuy nhiên, người dùng mục tiêu gồm người cao tuổi thường sử dụng điện thoại và đôi khi nhờ người thân hỗ trợ. Một số người không phân biệt được “lịch đã được đặt” và “bác sĩ đã xác nhận”, hoặc không tìm thấy hướng dẫn kết nối cuộc gọi khi đến giờ.

**Yêu cầu:**

1. Chỉ ra vì sao verification PASS chưa đủ kết luận validation đạt.
2. Viết **hai mục đích sử dụng** theo cấu trúc “ai – làm gì – trong bối cảnh nào – để đạt kết quả gì”.
3. Đề xuất **ba nhiệm vụ validation** và cách quan sát kết quả mà không hướng dẫn sẵn từng bước.
4. Phân biệt một **defect đã vi phạm yêu cầu hiện hành** với **khoảng trống nhu cầu chưa được đặc tả**.
5. Nêu hai giới hạn có thể làm kết luận yếu và cách bổ sung bằng chứng.

### Lời giải định hướng

**1. Vì sao chưa đủ:** các test chứng minh tính đúng của luồng tạo lịch và thông báo theo hợp đồng, nhưng chưa xác nhận người cao tuổi **hiểu trạng thái lịch, đến đúng phiên khám và kết nối cuộc gọi thành công** trong bối cảnh sử dụng thực. Nếu người dùng nghĩ lịch chỉ đang chờ xác nhận mà bỏ lỡ giờ khám, mục đích sử dụng có thể chưa đạt dù server không sai.

**2. Hai mục đích:**

- Người bệnh lớn tuổi cần **chọn được lịch khám phù hợp và biết rõ lịch đã được xác nhận đến đâu** trên điện thoại quen dùng, để không bỏ lỡ việc khám.
- Người bệnh hoặc người hỗ trợ hợp lệ cần **tìm và thực hiện bước kết nối phiên khám khi tới giờ** trong điều kiện có thể bị gián đoạn, để hoàn thành cuộc hẹn đúng và an toàn.

**3. Ba nhiệm vụ gợi ý:**

| Nhiệm vụ giao cho người tham gia | Quan sát và oracle |
| --- | --- |
| “Hãy đặt lịch với bác sĩ phù hợp vào ngày mai và cho biết trạng thái hiện tại của lịch.” | Kiểm tra lịch server, người tham gia diễn giải đúng “đã đặt/chờ xác nhận/đã xác nhận” theo trạng thái nghiệp vụ thực |
| “Bạn nhận được thay đổi giờ hẹn; hãy tìm giờ mới và giải thích cần làm gì.” | Quan sát người dùng tìm thông tin, nhận biết thay đổi và thực hiện đúng hành động được hỗ trợ |
| “Đã tới giờ khám; hãy bắt đầu kết nối với bác sĩ bằng thiết bị này.” | Quan sát hoàn thành kết nối trong môi trường giả lập an toàn, hỗ trợ cần thiết, lỗi và trạng thái cuối |

Các trạng thái và quyền hỗ trợ của người thân phải được **định nghĩa trong nghiệp vụ thật**, không tự suy rằng người thân có quyền xem hồ sơ hoặc đặt lịch. Dùng dữ liệu giả và môi trường thử, không tạo cuộc hẹn y tế thật.

**4. Hai loại phát hiện:**

- Nếu đặc tả yêu cầu hiển thị “Đã xác nhận” khi bác sĩ xác nhận nhưng UI hiện “Đang chờ”, đó có thể là **defect theo đặc tả** nếu tái hiện và có bằng chứng.
- Nếu mọi trạng thái hiển thị đúng hợp đồng nhưng người dùng mục tiêu không hiểu cách diễn đạt, đó có thể là **khoảng trống về nhu cầu giao tiếp/thiết kế** cần validation và cập nhật tiêu chí sau khi được duyệt. Không nên gắn nhãn “code sai” khi không có sai lệch kỹ thuật.

**5. Giới hạn và bổ sung bằng chứng:**

- Chỉ thử với nhân viên trẻ hiểu sản phẩm: chưa đại diện người cao tuổi; cần tuyển người tham gia phù hợp và lưu ý khả năng tiếp cận.
- Chỉ quan sát tạo lịch mà không kiểm tra tới lúc tham gia cuộc gọi: chưa bao phủ mục đích sử dụng đầu cuối; cần thực hiện tác vụ từ đặt đến kết nối trong thử nghiệm an toàn.

Nếu người tham gia lo lắng về quyền riêng tư, cần kiểm tra thông tin họ được phép thấy và bảo vệ dữ liệu trong quá trình nghiên cứu; không đưa hồ sơ bệnh án thật vào demo không cần thiết.

## 12. Checklist thực hành validation trước khi đưa ra quyết định

- [ ] **Nhu cầu/mục đích** đã được mô tả thành kết quả người dùng cần đạt, thay vì chỉ danh sách nút hoặc endpoint?
- [ ] **Người liên quan** đã được nhận diện: ai sử dụng, ai trả tiền/quản lý và ai chịu tác động?
- [ ] **Bối cảnh sử dụng** gồm thiết bị, mạng, trình độ, thời gian, khả năng tiếp cận và rủi ro liên quan?
- [ ] **Giả thuyết** và **tiêu chí thành công** được thống nhất trước khi thử; có ngưỡng, cách đo và phạm vi rõ?
- [ ] **Oracle** dựa trên nhu cầu/giá trị được xác nhận, không chỉ sao chép hành vi của sản phẩm hiện tại?
- [ ] **Người tham gia và môi trường** đại diện cho câu hỏi cần trả lời; đã ghi những nhóm/bối cảnh chưa được thử?
- [ ] **Nhiệm vụ** được giao theo mục tiêu, không gợi ý sẵn luồng thao tác cần quan sát?
- [ ] **Quan sát** tách hiệu quả hoàn thành, công sức, mức hiểu trạng thái, kết quả kỹ thuật và hậu quả?
- [ ] **Dữ liệu thử** an toàn, quyền phù hợp, không thu hoặc phát tán thông tin nhạy cảm không cần thiết?
- [ ] **Báo cáo** tách dữ liệu thực tế, lời người tham gia, giả thuyết và đề xuất; không suy rộng quá phạm vi mẫu?
- [ ] **Phát hiện** được phân loại rõ: defect theo yêu cầu, khoảng trống nhu cầu, hay chưa đủ bằng chứng?
- [ ] **Hành động** có chủ sở hữu: sửa lỗi, điều chỉnh yêu cầu/thiết kế, thêm kiểm thử hay chấp nhận rủi ro có điều kiện?
- [ ] **Sau cải tiến** đã có verification theo chuẩn mới và validation lại trong bối cảnh cần phục vụ?

**Ghi nhớ:** verification cung cấp bằng chứng rằng sản phẩm được xây dựng **đúng theo những tiêu chí đã xác định**; validation kiểm tra những tiêu chí và giải pháp ấy **có giúp đúng người hoàn thành đúng mục đích trong bối cảnh thực hay không**. Khi trình bày kết luận validation, hãy chỉ rõ **ai**, **làm việc gì**, **ở đâu/trong điều kiện nào**, **đã quan sát bằng chứng gì**, **mức chắc chắn ra sao** và **rủi ro nào vẫn còn**. Chính những điều đó biến cảm nhận “có vẻ dùng tốt” thành quyết định sản phẩm có thể kiểm chứng và cải tiến.
