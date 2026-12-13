# Vai trò của lập trình viên, reviewer, người quản lý quy tắc và chủ sở hữu mã

Đánh giá chất lượng mã liên tục chỉ tạo ra giá trị khi kết quả kiểm tra dẫn đến hành động cụ thể. Một cảnh báo từ công cụ phân tích tĩnh, một bài kiểm thử thất bại hoặc một nhận xét trong pull request (PR) đều cần được xác minh, giao cho người phù hợp, xử lý và kiểm tra lại. Nếu không có trách nhiệm rõ ràng, cảnh báo có thể bị bỏ qua, lỗi lặp lại hoặc quy tắc chất lượng trở thành rào cản khó hiểu.

Trong quy trình tích hợp đánh giá chất lượng mã vào commit, PR và CI, bốn vai trò thường phối hợp với nhau:

- **Lập trình viên (developer/author)** chịu trách nhiệm trực tiếp với thay đổi mình tạo ra.
- **Reviewer (người đánh giá mã)** xem xét độc lập tính đúng đắn, khả năng bảo trì và rủi ro của thay đổi.
- **Người quản lý quy tắc (rule manager)** duy trì bộ quy tắc, quality profile và các điều kiện đánh giá chất lượng.
- **Chủ sở hữu mã (code owner)** chịu trách nhiệm về chất lượng và định hướng kỹ thuật của một khu vực mã hoặc thành phần cụ thể.

Các vai trò này có thể do những người khác nhau đảm nhiệm hoặc được kết hợp trong một nhóm nhỏ. Điều quan trọng là nhóm phải thống nhất ai thực hiện công việc, ai có quyền quyết định và ai cần được tham vấn khi phát hiện ảnh hưởng tới chất lượng.

## 1. Lập trình viên: chịu trách nhiệm với thay đổi

Lập trình viên là người hiểu rõ nhất mục đích ban đầu của thay đổi và các quyết định trong quá trình triển khai. Vì vậy, tác giả cần chủ động kiểm tra mã trước khi yêu cầu người khác review, cung cấp đủ ngữ cảnh và theo dõi các phát hiện liên quan đến phần mình sửa.

### Trách nhiệm trước khi mở PR

- Hiểu yêu cầu và tiêu chí chấp nhận; xác định các trường hợp chính, trường hợp biên và tình huống lỗi.
- Viết mã dễ đọc, tuân theo quy ước của dự án và hạn chế độ phức tạp không cần thiết.
- Chạy các kiểm tra phù hợp tại máy phát triển, chẳng hạn formatter, linter, kiểm tra kiểu và unit test.
- Bổ sung hoặc cập nhật kiểm thử để xác minh hành vi mới và bảo vệ hành vi cũ có liên quan.
- Xem lại diff để loại bỏ mã thử nghiệm, log không cần thiết, thay đổi ngoài phạm vi và thông tin nhạy cảm vô tình được thêm vào.

### Trách nhiệm khi CI và review có kết quả

Khi CI báo lỗi hoặc cảnh báo, tác giả cần đọc nội dung phát hiện, xác định nó có liên quan tới thay đổi hay không và chọn cách xử lý có bằng chứng. Với lỗi thật, cần sửa mã hoặc bổ sung kiểm thử. Với cảnh báo có vẻ không áp dụng, cần kiểm tra ngữ cảnh và ghi rõ lý do để reviewer hoặc người quản lý quy tắc có thể xác minh.

Tác giả cũng cần phản hồi nhận xét review một cách cụ thể: cập nhật mã, giải thích quyết định thiết kế hoặc trao đổi để thống nhất cách xử lý. Sau khi sửa, phải chạy lại các kiểm tra liên quan và thông báo phần nào đã thay đổi. Việc một PR được cập nhật không tự chứng minh rằng vấn đề đã được giải quyết; kết quả kiểm tra lại là bằng chứng cần thiết.

Lập trình viên không nên tự ý vô hiệu hóa quy tắc, xóa assertion hoặc hạ chất lượng kiểm thử chỉ để làm pipeline chuyển sang trạng thái đạt. Nếu quy tắc có vấn đề, hãy cung cấp ví dụ và bằng chứng cho người quản lý quy tắc.

## 2. Reviewer: đánh giá thay đổi trong ngữ cảnh

Reviewer là người đọc và phản biện thay đổi trước khi hợp nhất. Mục tiêu của review là phát hiện vấn đề có ảnh hưởng tới tính đúng đắn, an toàn, khả năng hiểu, khả năng bảo trì và sự phù hợp với thiết kế hệ thống.

Reviewer nên bắt đầu từ mục tiêu của PR và phạm vi diff, sau đó xem xét:

- Logic có đáp ứng yêu cầu và xử lý đúng các trường hợp biên không?
- Thay đổi có duy trì hợp đồng API, quy tắc dữ liệu và hành vi tương thích không?
- Mã có dễ đọc, có trách nhiệm rõ ràng và có độ phức tạp hợp lý không?
- Kiểm thử có xác minh kết quả quan trọng, trường hợp lỗi và các rủi ro hồi quy không?
- Các cảnh báo từ phân tích tĩnh, kiểm thử và quality gate đã được hiểu và xử lý chưa?
- Có ảnh hưởng tới hiệu năng, bảo mật, vận hành hoặc các thành phần phụ thuộc cần được thảo luận không?

Reviewer nên sử dụng kết quả CI để định hướng sự chú ý. Ví dụ, nếu công cụ đã phát hiện một quy tắc đặt tên đơn giản, reviewer không cần lặp lại nhận xét đó. Thời gian review nên tập trung vào logic nghiệp vụ, lựa chọn thiết kế, chất lượng kiểm thử và những điểm mà công cụ không thể đánh giá đầy đủ.

### Viết nhận xét có thể hành động

Một nhận xét tốt chỉ rõ vị trí hoặc tình huống, giải thích tác động và đề xuất hướng kiểm tra hoặc sửa chữa. Có thể phân biệt các loại nhận xét:

- **Yêu cầu sửa trước khi hợp nhất:** lỗi có thể làm sai hành vi, gây mất dữ liệu, tạo rủi ro bảo mật hoặc vi phạm hợp đồng quan trọng.
- **Đề nghị cải thiện:** cách viết hoặc thiết kế có thể tốt hơn nhưng không nhất thiết chặn việc hợp nhất.
- **Câu hỏi làm rõ:** reviewer cần thêm ngữ cảnh để hiểu quyết định hoặc xác nhận một giả định.

Nhóm nên thống nhất cách thể hiện mức độ ưu tiên để tác giả hiểu nhận xét nào là điều kiện bắt buộc. Reviewer cần đánh giá lại phần đã sửa, đóng nhận xét khi có bằng chứng phù hợp và tránh phê duyệt chỉ vì tác giả đã trả lời. Việc trao đổi cần tập trung vào mã và tác động kỹ thuật, không quy kết cá nhân.

Reviewer không thay thế trách nhiệm của tác giả hoặc chủ sở hữu mã. Reviewer cung cấp góc nhìn độc lập và khuyến nghị quyết định; phạm vi quyền phê duyệt cuối cùng cần tuân theo chính sách của dự án và quy tắc CODEOWNERS nếu có.

## 3. Người quản lý quy tắc: duy trì tiêu chuẩn kiểm tra

Người quản lý quy tắc là người hoặc nhóm chịu trách nhiệm quản trị các quy tắc kiểm tra chất lượng được áp dụng trong dự án. Vai trò này thường do kỹ sư chất lượng, nhóm nền tảng phát triển hoặc người quản trị công cụ phân tích đảm nhiệm.

Người quản lý quy tắc cần đảm bảo quy tắc phản ánh tiêu chuẩn kỹ thuật và rủi ro thực tế của dự án. Họ có thể:

- Xây dựng và duy trì **quality profile**, tức tập quy tắc được áp dụng cho ngôn ngữ hoặc phạm vi mã nhất định.
- Phân loại quy tắc theo mục đích và mức độ ảnh hưởng, chẳng hạn lỗi tiềm ẩn, lỗ hổng bảo mật, code smell, quy ước và độ phức tạp.
- Cấu hình hoặc phối hợp cấu hình **quality gate**, tức các điều kiện chất lượng mà thay đổi cần đáp ứng.
- Thử nghiệm thay đổi quy tắc trên phạm vi nhỏ trước khi áp dụng rộng; thông báo nội dung, lý do và thời điểm thay đổi cho nhóm phát triển.
- Theo dõi cảnh báo dương tính giả, cảnh báo bị bỏ qua, thời gian xử lý, ảnh hưởng tới thời gian CI và những quy tắc thường gây tranh luận.
- Xem xét đề xuất ngoại lệ, xác định phạm vi ngoại lệ và ghi lại lý do, người phê duyệt cùng thời hạn xem xét lại.
- Định kỳ rà soát quy tắc đã lỗi thời, trùng lặp hoặc không còn phù hợp với công nghệ và kiến trúc của dự án.

### Quản lý quality profile và quality gate

Quality profile trả lời câu hỏi **những quy tắc nào được dùng để phân tích mã**. Quality gate trả lời câu hỏi **những điều kiện chất lượng nào phải đạt để thay đổi được chấp nhận theo chính sách của nhóm**. Người quản lý quy tắc cần giữ hai cấu hình này nhất quán, giải thích được và có lịch sử thay đổi.

Ví dụ, profile có thể bật quy tắc phát hiện lỗi tiềm ẩn, vấn đề bảo mật và độ phức tạp cao. Gate có thể yêu cầu không có lỗi nghiêm trọng mới, coverage trên mã mới đạt ngưỡng của dự án và duplication không vượt giới hạn đã thống nhất. Các ngưỡng phải phù hợp với loại dự án, khả năng kiểm thử và mức rủi ro; không nên sao chép máy móc một con số từ dự án khác.

Khi một nhóm liên tục phản ánh rằng quy tắc tạo cảnh báo sai, người quản lý quy tắc cần tái hiện trường hợp, xem xét cấu hình và quyết định có cần điều chỉnh hay không. Nếu quy tắc đúng nhưng mã thường xuyên vi phạm, có thể cần hướng dẫn kỹ thuật hoặc cải thiện quy trình. Nếu quy tắc không còn phù hợp, cần thay đổi có kiểm soát và thông báo rõ tác động.

Người quản lý quy tắc không nên tự quyết định ý nghĩa nghiệp vụ của một thành phần mà không tham vấn chủ sở hữu mã. Ngược lại, một nhóm phát triển cũng không nên tự ý thay đổi profile dùng chung để bỏ qua phát hiện trên một PR. Quyết định về quy tắc chung cần có người chịu trách nhiệm và được truyền đạt tới các nhóm bị ảnh hưởng.

## 4. Chủ sở hữu mã: chịu trách nhiệm về khu vực mã

**Chủ sở hữu mã (code owner)** là người hoặc nhóm chịu trách nhiệm về một khu vực mã, thư mục, dịch vụ hoặc thành phần. Họ nắm bối cảnh thiết kế, hợp đồng giữa các thành phần, các rủi ro vận hành và kế hoạch phát triển dài hạn của khu vực đó.

Trong nhiều dự án, chủ sở hữu mã được khai báo bằng tệp `CODEOWNERS` hoặc một cơ chế tương đương. Khi PR thay đổi các đường dẫn được chỉ định, hệ thống có thể tự động yêu cầu chủ sở hữu tham gia review hoặc phê duyệt theo chính sách của kho mã.

Trách nhiệm của chủ sở hữu mã thường gồm:

- Duy trì hiểu biết về kiến trúc, ranh giới thành phần, API, dữ liệu và các phụ thuộc quan trọng.
- Đảm bảo thay đổi trong khu vực phụ trách phù hợp với tiêu chuẩn kỹ thuật và định hướng thiết kế.
- Tham gia quyết định khi thay đổi có ảnh hưởng lớn tới tương thích, bảo mật, hiệu năng hoặc khả năng vận hành.
- Xác định và ưu tiên nợ kỹ thuật trong khu vực, phối hợp lập trình viên lên kế hoạch cải thiện.
- Làm rõ quy tắc chất lượng có ý nghĩa đặc thù đối với thành phần, đồng thời trao đổi với người quản lý quy tắc khi cần điều chỉnh cấu hình chung.
- Bảo đảm các quyết định ngoại lệ có chủ sở hữu, lý do và kế hoạch xem xét lại.

Chủ sở hữu mã không nhất thiết phải tự viết hoặc tự review mọi dòng mã trong khu vực. Họ cần đảm bảo có người phù hợp tham gia và các quyết định quan trọng được đưa ra với đủ ngữ cảnh. Khi một PR ảnh hưởng tới nhiều thành phần, có thể cần nhiều code owner phối hợp để tránh một nhóm phê duyệt thay cho rủi ro thuộc phạm vi của nhóm khác.

## 5. Phân biệt reviewer và chủ sở hữu mã

Hai vai trò này thường cùng xuất hiện trong một PR nhưng có trách nhiệm khác nhau.

| Khía cạnh | Reviewer | Chủ sở hữu mã (code owner) |
|---|---|---|
| Phạm vi | Thay đổi cụ thể trong PR được giao review | Chất lượng và định hướng của một khu vực mã qua nhiều lần thay đổi |
| Góc nhìn | Tính đúng đắn, chất lượng triển khai và kiểm thử của diff | Kiến trúc, hợp đồng, rủi ro và lịch sử của thành phần |
| Thời điểm | Chủ yếu trong vòng đời review PR | Liên tục, kể cả khi không có PR đang mở |
| Trách nhiệm chính | Đưa ra nhận xét, xác minh sửa đổi và khuyến nghị phê duyệt | Đảm bảo thay đổi trong phạm vi phụ trách có người đánh giá phù hợp và phù hợp định hướng thành phần |
| Quyền phê duyệt | Theo phân công review và chính sách dự án | Theo quy định CODEOWNERS hoặc chính sách sở hữu thành phần |

Một code owner có thể đồng thời là reviewer của PR. Tuy nhiên, việc một người được chỉ định review không tự động có nghĩa người đó là code owner; tương tự, yêu cầu code owner phê duyệt không loại bỏ nhu cầu có reviewer phù hợp xem xét phần triển khai.

## 6. Phối hợp trách nhiệm trong vòng phản hồi

Vòng phản hồi chất lượng có thể mô tả qua chuỗi hành động:

**Phát hiện → Phân loại → Giao trách nhiệm → Xử lý → Xác minh → Cải tiến quy tắc và thực hành.**

Mỗi vai trò tham gia ở những điểm khác nhau:

1. **Phát hiện:** công cụ phân tích tĩnh, kiểm thử tự động và review tạo ra tín hiệu. Lập trình viên đọc kết quả CI; reviewer xem xét các phát hiện liên quan tới PR.
2. **Phân loại:** tác giả xác định phát hiện có liên quan tới thay đổi không; reviewer đánh giá tác động tới logic và thiết kế; chủ sở hữu mã cung cấp ngữ cảnh thành phần; người quản lý quy tắc hỗ trợ khi cần xác minh hành vi của quy tắc hoặc công cụ.
3. **Giao trách nhiệm:** lỗi trong phần mã mới thường được giao cho tác giả xử lý. Vấn đề thuộc quy tắc dùng chung được chuyển tới người quản lý quy tắc. Rủi ro kiến trúc hoặc nợ kỹ thuật của một thành phần cần chủ sở hữu mã ưu tiên và điều phối.
4. **Xử lý:** lập trình viên sửa mã hoặc kiểm thử; người quản lý quy tắc điều chỉnh cấu hình khi có bằng chứng quy tắc không phù hợp; chủ sở hữu mã thống nhất hướng sửa nếu thay đổi ảnh hưởng tới hợp đồng hoặc kiến trúc.
5. **Xác minh:** CI chạy lại các kiểm tra liên quan. Reviewer kiểm tra thay đổi và kết quả mới; code owner xác nhận các rủi ro thuộc thành phần đã được giải quyết theo chính sách.
6. **Cải tiến:** nhóm xem xu hướng lỗi, cảnh báo lặp lại, ngoại lệ và thời gian xử lý. Người quản lý quy tắc cải thiện profile/gate; chủ sở hữu mã cập nhật hướng dẫn hoặc kế hoạch nợ kỹ thuật; lập trình viên và reviewer áp dụng bài học vào PR tiếp theo.

### Ma trận trách nhiệm tham khảo

Bảng sau minh họa cách phân công phổ biến. Mỗi dự án cần điều chỉnh theo cơ cấu tổ chức và chính sách phê duyệt thực tế.

| Hoạt động | Lập trình viên | Reviewer | Người quản lý quy tắc | Chủ sở hữu mã |
|---|---|---|---|---|
| Viết mã và kiểm thử cho thay đổi | Thực hiện chính | Tham vấn | Được thông báo khi có vấn đề về quy tắc | Tham vấn khi ảnh hưởng thành phần |
| Phân tích và sửa cảnh báo trên mã mới | Thực hiện chính | Xác minh trong review | Hỗ trợ nếu cảnh báo do cấu hình/quy tắc | Điều phối nếu có rủi ro thành phần |
| Đánh giá chất lượng PR | Cung cấp ngữ cảnh | Thực hiện review | Tham vấn khi cần | Phê duyệt theo phạm vi sở hữu |
| Duy trì quality profile và rule | Cung cấp phản hồi | Cung cấp phản hồi | Chịu trách nhiệm chính | Tham vấn về nhu cầu thành phần |
| Xây dựng hoặc điều chỉnh quality gate | Tuân thủ và phản hồi | Đánh giá ảnh hưởng tới PR | Quản trị điều kiện kỹ thuật | Tham vấn về rủi ro và mức chấp nhận |
| Ưu tiên nợ kỹ thuật của thành phần | Thực hiện công việc được giao | Tư vấn từ góc nhìn review | Cung cấp dữ liệu xu hướng | Chịu trách nhiệm điều phối |
| Phê duyệt ngoại lệ quy tắc dùng chung | Đề xuất và cung cấp bằng chứng | Đánh giá tác động tới thay đổi | Xác minh và quản trị ngoại lệ | Xác nhận rủi ro thuộc thành phần |

Ma trận không thay thế chính sách chính thức. Chẳng hạn, quyền phê duyệt ngoại lệ có thể thuộc người quản lý kỹ thuật hoặc hội đồng kiến trúc ngoài bốn vai trò trên. Nhóm cần ghi rõ người có thẩm quyền cuối cùng để tránh việc một ngoại lệ được chấp nhận chỉ dựa trên thỏa thuận miệng.

## 7. Ví dụ thực tế: một PR làm tăng độ phức tạp

Giả sử lập trình viên mở PR bổ sung xử lý trạng thái đơn hàng. Sau khi cập nhật, CI báo hàm xử lý có độ phức tạp tăng và coverage trên mã mới thấp hơn ngưỡng quality gate. Reviewer nhận thấy PR có nhiều nhánh điều kiện nhưng chưa có kiểm thử cho trạng thái không hợp lệ.

Các vai trò phối hợp như sau:

1. **Lập trình viên** đọc báo cáo, xác định các nhánh mới và bổ sung kiểm thử cho trạng thái hợp lệ, trạng thái chuyển tiếp bị cấm và dữ liệu đầu vào không đầy đủ. Nếu cần, tác giả tách hàm theo trách nhiệm để giảm độ phức tạp mà vẫn giữ logic rõ ràng.
2. **Reviewer** kiểm tra yêu cầu nghiệp vụ, xem các trường hợp kiểm thử có xác minh kết quả mong đợi hay chỉ chạy qua mã, đồng thời xem xét cách tách hàm có làm thay đổi hành vi không.
3. **Chủ sở hữu mã** xác nhận quy tắc chuyển trạng thái phù hợp với hợp đồng của dịch vụ và không phá vỡ các thành phần đang gọi API. Nếu thay đổi ảnh hưởng tới dữ liệu hoặc luồng vận hành, code owner yêu cầu thêm đánh giá tương ứng.
4. **Người quản lý quy tắc** kiểm tra cấu hình complexity và coverage của gate. Nếu cảnh báo phản ánh đúng tiêu chuẩn, họ giữ nguyên điều kiện và giải thích cách đáp ứng. Nếu ngưỡng không phù hợp hoặc công cụ đo sai phạm vi, họ điều tra, ghi nhận bằng chứng và thay đổi cấu hình theo quy trình quản trị.
5. **CI chạy lại** sau khi cập nhật. Reviewer và code owner xem kết quả mới; PR chỉ được hợp nhất khi các điều kiện bắt buộc và chính sách phê duyệt của dự án đều được đáp ứng.

Ví dụ này cho thấy một cảnh báo có thể cần nhiều người tham gia nhưng mỗi người đóng góp một loại kiến thức khác nhau. Tác giả sửa phần triển khai, reviewer đánh giá chất lượng thay đổi, code owner bảo vệ tính nhất quán của thành phần và người quản lý quy tắc đảm bảo công cụ đang áp dụng tiêu chuẩn phù hợp.

## 8. Xử lý cảnh báo, bất đồng và ngoại lệ

Không phải mọi phát hiện đều được giải quyết theo cùng một cách. Nhóm nên dùng quy trình rõ ràng để tránh bỏ sót hoặc xử lý tùy tiện.

### Khi phát hiện là lỗi thật

- Giao cho tác giả hoặc người phụ trách thành phần sửa mã.
- Bổ sung kiểm thử tái hiện lỗi nếu có thể.
- Chạy lại kiểm tra liên quan và xác nhận kết quả.
- Nếu vấn đề có thể xuất hiện ở nhiều nơi, thông báo chủ sở hữu mã để đánh giá phạm vi ảnh hưởng.

### Khi phát hiện có thể là dương tính giả

- Tác giả cung cấp đoạn mã, đầu vào và ngữ cảnh chứng minh vì sao cảnh báo không áp dụng.
- Reviewer hoặc code owner xác minh ảnh hưởng tới thay đổi và thành phần.
- Người quản lý quy tắc kiểm tra quy tắc, cấu hình và khả năng tái hiện; quyết định cách ghi nhận hoặc điều chỉnh theo chính sách.
- Nếu cần ngoại lệ, giới hạn ngoại lệ ở phạm vi nhỏ nhất, ghi lý do, người phê duyệt và ngày xem xét lại.

### Khi có bất đồng về thiết kế hoặc mức rủi ro

Reviewer cần nêu rõ tác động và bằng chứng. Tác giả giải thích mục tiêu cùng các ràng buộc. Nếu bất đồng ảnh hưởng tới kiến trúc hoặc hợp đồng thành phần, chủ sở hữu mã điều phối quyết định hoặc mời người có thẩm quyền liên quan. Nếu bất đồng bắt nguồn từ cách công cụ đánh giá, người quản lý quy tắc cần xác minh bằng cấu hình hoặc thử nghiệm có thể tái hiện.

Một ngoại lệ phải có giới hạn và thời hạn xem xét. Ngoại lệ vô thời hạn dễ biến thành nợ kỹ thuật không có chủ sở hữu. Không nên bỏ qua một cảnh báo nghiêm trọng chỉ vì PR sắp tới hạn; nếu dự án cho phép chấp nhận rủi ro tạm thời, quyết định cần được ghi nhận và phê duyệt đúng thẩm quyền.

## 9. Dùng dữ liệu để cải thiện cách phối hợp

Nhóm có thể theo dõi một số tín hiệu để biết vòng phản hồi đang hoạt động tốt hay không:

- **Thời gian xử lý phát hiện:** từ lúc cảnh báo xuất hiện tới khi được xác minh và đóng. Thời gian kéo dài có thể cho thấy trách nhiệm chưa rõ hoặc cảnh báo thiếu ngữ cảnh.
- **Tỷ lệ phát hiện lặp lại:** cho biết một loại lỗi có tiếp tục xuất hiện qua nhiều PR hay không; đây có thể là dấu hiệu cần hướng dẫn, thay đổi quy tắc hoặc cải thiện thiết kế.
- **Tỷ lệ cảnh báo không áp dụng và ngoại lệ:** giúp người quản lý quy tắc xác định profile có cần hiệu chỉnh hay không. Tỷ lệ cao cần điều tra, không tự động đồng nghĩa phải tắt quy tắc.
- **Thời gian review và số vòng trao đổi:** có thể chỉ ra PR quá lớn, mô tả thiếu rõ ràng hoặc tiêu chuẩn chưa thống nhất.
- **Chất lượng mã mới:** theo dõi coverage, duplication, complexity và các phát hiện mới trong bối cảnh của từng thay đổi.
- **Lỗi lọt tới môi trường sau hợp nhất:** giúp nhóm đánh giá những khoảng trống mà phân tích tĩnh, kiểm thử và review chưa phát hiện.

Không nên dùng các chỉ số này để xếp hạng cá nhân hoặc khuyến khích đóng cảnh báo thật nhanh mà không xác minh. Mục đích là tìm điểm nghẽn của quy trình, cải thiện quy tắc và giảm khả năng lỗi lặp lại. Hãy kết hợp dữ liệu định lượng với trao đổi của lập trình viên, reviewer, người quản lý quy tắc và chủ sở hữu mã.

## 10. Checklist phối hợp cho một pull request

- [ ] Tác giả mô tả mục tiêu, phạm vi, rủi ro và cách kiểm chứng thay đổi.
- [ ] Tác giả đã chạy kiểm tra phù hợp và xem xét các phát hiện trước khi yêu cầu review.
- [ ] Reviewer đã đánh giá logic, trường hợp biên, khả năng bảo trì và chất lượng kiểm thử.
- [ ] Các phát hiện từ CI có người chịu trách nhiệm xác minh và xử lý.
- [ ] Chủ sở hữu mã đã tham gia khi thay đổi chạm tới khu vực hoặc hợp đồng thuộc phạm vi sở hữu.
- [ ] Vấn đề về rule, quality profile hoặc quality gate đã được chuyển tới người quản lý quy tắc.
- [ ] Ngoại lệ (nếu có) có bằng chứng, phạm vi, người phê duyệt và thời hạn xem xét.
- [ ] Các kiểm tra đã chạy lại sau khi sửa và kết quả đáp ứng chính sách trước khi hợp nhất.
- [ ] Bài học từ lỗi lặp lại hoặc cảnh báo không phù hợp được đưa vào cải tiến quy tắc, hướng dẫn hoặc kế hoạch kỹ thuật.

## Kết luận

Lập trình viên chịu trách nhiệm với chất lượng thay đổi mình tạo ra; reviewer đánh giá độc lập logic, thiết kế và kiểm thử; người quản lý quy tắc duy trì tiêu chuẩn phân tích và điều kiện chất lượng; chủ sở hữu mã bảo đảm định hướng và sức khỏe lâu dài của khu vực mã. Khi trách nhiệm, quyền quyết định và cách chuyển giao phát hiện được thống nhất, kết quả từ commit, PR và CI trở thành một vòng phản hồi có thể hành động. Nhóm nhờ đó xử lý cảnh báo dựa trên bằng chứng, cải thiện mã mới và điều chỉnh tiêu chuẩn chất lượng theo thực tế phát triển.
