# Oracle độc lập, đối chiếu nhiều cách thực hiện và giới hạn tin cậy

Một test case chỉ có thể kết luận đáng tin cậy khi nhóm biết kết quả nào là đúng và có căn cứ để xác định điều đó. Căn cứ này được gọi là **test oracle**. Oracle có thể là một quy tắc đã được xác nhận, một phép tính độc lập, một mô hình tham chiếu, một tiêu chuẩn, một tập kết quả đã được phê duyệt hoặc một quan hệ mà kết quả phải luôn thỏa mãn.

Khó khăn xuất hiện khi kết quả mong đợi không dễ tính trước, hoặc khi chính cách triển khai có thể ảnh hưởng đến cách nhóm tạo ra kết quả chuẩn. Nếu test dùng lại cùng hàm tính, cùng thuật toán hoặc cùng giả định với chương trình đang kiểm tra, cả hai có thể cùng mắc một lỗi và vẫn cho kết quả giống nhau. Việc đối chiếu nhiều cách thực hiện giúp phát hiện bất đồng, nhưng không tự động chứng minh bên nào đúng. Mức tin cậy phụ thuộc vào tính độc lập của nguồn, thuật toán, dữ liệu và cách đánh giá.

Bài học này trình bày cách xây dựng oracle có căn cứ, đối chiếu nhiều kết quả, sử dụng quan hệ biến đổi khi không có đáp án cụ thể và nhận diện những giới hạn khiến một kết luận kiểm thử chưa đủ tin cậy.

Sau bài học, người học có thể:

- Giải thích vai trò của oracle trong việc xác định kết quả mong đợi.
- Phân biệt oracle độc lập với việc gọi lại chính logic triển khai để tự kiểm tra.
- Dùng phép tính tham chiếu, mô hình độc lập, tiêu chuẩn và nhiều cách thực hiện để đối chiếu kết quả.
- Áp dụng kiểm thử vi sai và kiểm thử dựa trên quan hệ biến đổi khi không có đáp án trực tiếp.
- Đánh giá lỗi tương quan, độ chính xác số, tính không xác định và giới hạn tin cậy của oracle.
- Ghi lại nguồn oracle, giả định, dung sai, bằng chứng và mức độ tin cậy của kết luận.

## 1. Test oracle và kết quả mong đợi

Test oracle là cơ chế hoặc nguồn căn cứ dùng để xác định một kết quả thực tế có đúng hay không. Oracle có thể trả lời trực tiếp một giá trị, hoặc xác định một tập điều kiện mà kết quả phải thỏa mãn.

Ví dụ, với chức năng tính tổng đơn hàng, oracle có thể là công thức nghiệp vụ đã được xác nhận. Với một trình phân tích cú pháp, oracle có thể là tiêu chuẩn định dạng. Với chức năng gợi ý nội dung, oracle có thể là tập tiêu chí chất lượng do chuyên gia đánh giá thay vì một chuỗi đầu ra duy nhất.

Kết quả mong đợi là điều test case yêu cầu quan sát. Oracle là căn cứ giúp nhóm xác định kết quả đó. Hai khái niệm có liên hệ chặt chẽ nhưng không đồng nhất: test case có thể ghi kết quả mong đợi, còn oracle giải thích vì sao kết quả ấy được xem là đúng.

### 1.1. Oracle trả lời câu hỏi nào?

Một oracle tốt cần làm rõ:

- Đầu vào và trạng thái ban đầu nào đang được xét?
- Quy tắc hoặc nguồn nào quyết định hành vi?
- Đầu ra nào cần được so sánh?
- Trạng thái dữ liệu và tác động phụ nào phải được xác minh?
- Có chấp nhận nhiều kết quả khác nhau không?
- Nếu có sai số hoặc tính ngẫu nhiên, giới hạn chấp nhận là gì?

Ví dụ, “hóa đơn được tính đúng” là kết quả mong đợi quá mơ hồ. Một oracle hữu ích phải chỉ ra cách tính tổng tiền hàng, điều kiện áp dụng chiết khấu, thứ tự tính phí, quy tắc làm tròn và đơn vị tiền tệ. Khi các quy tắc đó chưa được xác nhận, nhóm cần làm rõ trước khi kết luận lỗi.

### 1.2. Những nguồn oracle thường gặp

| Nguồn oracle | Ví dụ | Điểm cần lưu ý |
|---|---|---|
| Yêu cầu và tiêu chí chấp nhận | Quy tắc tính phí, điều kiện khóa tài khoản | Cần xác định phiên bản và người có thẩm quyền xác nhận |
| Tiêu chuẩn hoặc hợp đồng | Định dạng ngày giờ, giao thức, hợp đồng API | Phải dùng đúng phiên bản và cấu hình áp dụng |
| Phép tính hoặc mô hình tham chiếu | Tính lại tổng hóa đơn bằng công thức độc lập | Phải kiểm tra giả định và thứ tự phép tính |
| Triển khai tham chiếu | Một bộ phân tích hoặc thư viện độc lập | Có thể có lỗi riêng; cần biết nguồn gốc và mức tin cậy |
| Kết quả đã được phê duyệt | Tệp đầu ra chuẩn, snapshot đã xem xét | Có thể lưu lại lỗi cũ hoặc trở nên lỗi thời |
| Bất biến và quan hệ biến đổi | Tổng số lượng không đổi khi sắp xếp lại dòng hàng | Thường chỉ kiểm tra một phần tính đúng đắn |
| Đánh giá chuyên gia hoặc con người | Chất lượng nội dung, tính dễ hiểu | Cần tiêu chí, người đánh giá và cách xử lý bất đồng |
| Phân bố hoặc ngưỡng thống kê | Tỷ lệ lỗi, sai số dự báo, độ ổn định | Cần cỡ mẫu, giả định và ngưỡng có căn cứ |

Không có nguồn nào luôn phù hợp cho mọi bài toán. Chọn oracle theo bản chất của kết quả và mức rủi ro nếu đánh giá sai.

## 2. Vì sao oracle cần độc lập?

Oracle độc lập là nguồn đánh giá không dựa hoàn toàn vào cùng logic hoặc giả định với thành phần đang kiểm thử. Tính độc lập giúp giảm nguy cơ một lỗi bị lặp lại ở cả hệ thống và cách xác định kết quả mong đợi.

Giả sử chức năng tính chiết khấu sử dụng hàm `calculateDiscount()` để tạo số tiền phải trả. Nếu test gọi lại chính hàm này để tính expected result, rồi so sánh với kết quả từ chức năng, test chỉ chứng minh cùng một hàm cho cùng một kết quả. Nếu điều kiện ngưỡng trong hàm sai, cả actual và expected có thể sai giống nhau.

Một oracle độc lập có thể tính lại từ quy tắc đã xác nhận bằng một bảng tính đơn giản, một công thức được viết riêng hoặc một bộ dữ liệu chuẩn được nghiệp vụ phê duyệt. Mục tiêu là tạo ra một con đường đánh giá khác đủ độc lập để có cơ hội phát hiện sai lệch.

### 2.1. Các chiều độc lập

Độc lập không phải thuộc tính có hoặc không. Cần xem xét nhiều chiều:

| Chiều độc lập | Cách tăng tính độc lập | Rủi ro nếu dùng chung |
|---|---|---|
| Nguồn quy tắc | Dùng yêu cầu hoặc tiêu chuẩn đã xác nhận, được xem xét độc lập | Cả mã và oracle cùng hiểu sai yêu cầu |
| Thuật toán | Dùng cách tính hoặc mô hình khác | Cùng lỗi logic hoặc cùng sai dấu so sánh |
| Mã thực hiện | Dùng triển khai riêng, có người viết hoặc nhóm khác xem xét | Sao chép nguyên lỗi từ mã chính |
| Thư viện và nền tảng | Hạn chế phụ thuộc chung ở phần có rủi ro | Cùng lỗi thư viện hoặc cùng quy tắc làm tròn |
| Dữ liệu | Dùng dữ liệu tham chiếu được tạo hoặc kiểm tra độc lập | Cùng bộ dữ liệu sai làm kết quả có vẻ khớp |
| Môi trường chạy | Đối chiếu trong môi trường phù hợp và có kiểm soát | Cùng cấu hình sai che khuất vấn đề |
| Đánh giá | Có người hoặc quy trình đánh giá độc lập | Người viết mã tự xác nhận kết quả của mình bằng cùng giả định |

Không phải lúc nào cũng cần hai nhóm phát triển hoặc hai hệ thống hoàn toàn tách biệt. Với phép tính nhỏ, một công thức độc lập và vài trường hợp tính tay có thể đủ. Với hệ thống tài chính, y tế hoặc an toàn, cần mức độc lập cao hơn và bằng chứng về nguồn gốc của oracle.

### 2.2. Ví dụ: tính hóa đơn bằng phép tính tham chiếu

Giả sử quy tắc minh họa được xác nhận như sau:

1. Tổng tiền hàng là tổng của số lượng nhân đơn giá ở từng dòng.
2. Nếu tổng tiền hàng đạt từ 1.000.000 đồng, giảm 10% trên tiền hàng.
3. Phí giao hàng là 30.000 đồng và không thuộc cơ sở tính chiết khấu.
4. Số tiền phải trả bằng tiền hàng sau chiết khấu cộng phí giao hàng.
5. Không có thuế hoặc khoản phí nào khác trong ví dụ.

Dữ liệu thử gồm hai dòng:

| Sản phẩm | Số lượng | Đơn giá | Thành tiền |
|---|---:|---:|---:|
| A | 2 | 300.000 đồng | 600.000 đồng |
| B | 1 | 450.000 đồng | 450.000 đồng |
| **Tổng tiền hàng** | | | **1.050.000 đồng** |

Tính độc lập theo quy tắc:

- Chiết khấu = 1.050.000 × 10% = 105.000 đồng.
- Tiền hàng sau chiết khấu = 1.050.000 − 105.000 = 945.000 đồng.
- Số tiền phải trả = 945.000 + 30.000 = **975.000 đồng**.

Test có thể so sánh kết quả hệ thống với 975.000 đồng và đồng thời kiểm tra các thành phần trung gian. Nếu hệ thống trả 972.000 đồng, việc đối chiếu từng bước giúp xác định sai lệch xuất hiện ở tổng tiền, chiết khấu hay phí giao hàng.

Điểm quan trọng là phép tính tham chiếu phải được xây dựng từ quy tắc đã xác nhận. Nếu người viết oracle tự hiểu phí giao hàng thuộc cơ sở tính chiết khấu, oracle độc lập về mã nhưng vẫn sai về nghiệp vụ.

### 2.3. Tính độc lập của người đánh giá

Người đánh giá độc lập có thể phát hiện giả định bị bỏ sót, đặc biệt khi kết quả liên quan đến nghiệp vụ hoặc nội dung định tính. Người đánh giá cần được cung cấp tiêu chí và bằng chứng phù hợp, không chỉ một kết quả mà người triển khai tự cho là đúng.

Với những kết quả chủ quan, có thể dùng nhiều người đánh giá, ghi lại mức đồng thuận và quy tắc giải quyết bất đồng. Nếu đánh giá viên không thống nhất, đó là tín hiệu cần xem lại tiêu chí hoặc bổ sung hướng dẫn; không nên ép mọi đánh giá thành một con số duy nhất khi căn cứ chưa rõ.

## 3. Đối chiếu nhiều cách thực hiện

Đối chiếu nhiều cách thực hiện là chạy cùng đầu vào qua hai hay nhiều triển khai, mô hình hoặc công cụ rồi so sánh kết quả. Cách này thường được gọi là kiểm thử vi sai (differential testing). Nó hữu ích khi khó tạo expected result cho từng đầu vào, nhưng có nhiều triển khai độc lập hoặc nguồn tham chiếu có thể so sánh.

Ví dụ, cùng một tài liệu JSON được đưa qua hai bộ phân tích khác nhau; cùng một biểu thức được tính bằng hai thư viện số học; cùng một truy vấn được thực thi trên hai phiên bản hệ quản trị cơ sở dữ liệu. Nếu kết quả khác nhau, nhóm có một trường hợp cần điều tra.

### 3.1. Quy trình đối chiếu

1. Chọn đầu vào và xác định miền mà các triển khai được kỳ vọng hỗ trợ giống nhau.
2. Xác định phiên bản, cấu hình và phụ thuộc của từng triển khai.
3. Chạy cùng dữ liệu, cùng điều kiện ban đầu và cùng quy tắc môi trường.
4. Chuẩn hóa những khác biệt không có ý nghĩa theo hợp đồng, nếu có.
5. So sánh đầu ra, trạng thái, lỗi và tác động phụ.
6. Điều tra mọi bất đồng bằng cách đối chiếu với tiêu chuẩn hoặc nguồn quy tắc có thẩm quyền.
7. Lưu đầu vào gây bất đồng và kết luận đã xác minh thành test hồi quy.

Không nên tự động coi một kết quả là đúng chỉ vì có nhiều triển khai cho kết quả đó. Đối chiếu phát hiện bất đồng; oracle có thẩm quyền hoặc phân tích độc lập mới giúp xác định kết quả đúng.

### 3.2. Chuẩn hóa trước khi so sánh

Hai đầu ra có thể khác về cách biểu diễn nhưng tương đương về ý nghĩa. Ví dụ, thứ tự thuộc tính trong một đối tượng JSON có thể không quan trọng nếu hợp đồng không quy định thứ tự. Ngược lại, thứ tự phần tử trong một mảng có thể mang ý nghĩa và không được phép chuẩn hóa tùy tiện.

Trước khi so sánh, hãy xác định:

- Những trường nào bắt buộc phải giống nhau.
- Những trường nào có thể khác nhưng vẫn tương đương theo hợp đồng.
- Có cần chuẩn hóa múi giờ, định dạng số, thứ tự thuộc tính hoặc khoảng trắng không.
- Những khác biệt nào phải được giữ lại vì ảnh hưởng đến hành vi.

Chuẩn hóa quá rộng có thể che mất lỗi. Ví dụ, bỏ hết trường thời gian khỏi phép so sánh sẽ che được lỗi thời hạn sai; sắp xếp lại mọi mảng trước khi so sánh có thể che lỗi thứ tự nếu thứ tự có ý nghĩa.

### 3.3. Ví dụ: đối chiếu hai bộ xử lý dữ liệu

Giả sử một hệ thống nhập dữ liệu CSV có hai bộ xử lý độc lập. Cùng một tệp được gửi qua cả hai bộ xử lý. Nhóm so sánh:

- Số dòng dữ liệu được chấp nhận và từ chối.
- Giá trị của từng trường sau khi phân tích.
- Cách xử lý dấu phân cách, dấu ngoặc kép và dòng trống.
- Vị trí và nội dung lỗi đối với dữ liệu sai định dạng.
- Thứ tự bản ghi nếu hợp đồng yêu cầu giữ thứ tự ban đầu.

Nếu một bộ xử lý chấp nhận dòng có dấu ngoặc kép chưa đóng còn bộ kia từ chối, đó là bất đồng cần kiểm tra theo tiêu chuẩn CSV và hợp đồng sản phẩm. Không thể kết luận bộ nào đúng chỉ từ số lượng triển khai đồng ý.

## 4. Giới hạn của đối chiếu nhiều triển khai

### 4.1. Lỗi tương quan (correlated failures)

Hai triển khai có thể cùng mắc một lỗi vì dùng chung yêu cầu sai, thuật toán, thư viện, dữ liệu hoặc cách diễn giải. Khi đó, kết quả trùng nhau tạo cảm giác tin cậy giả.

Ví dụ, hai dịch vụ tính thuế đều dùng cùng một thư viện tính tiền và cùng áp dụng quy tắc làm tròn sai. Chúng trả về cùng kết quả, nhưng cả hai vẫn sai theo quy định áp dụng. Việc có hai kết quả giống nhau không đủ để kết luận đúng.

Để giảm lỗi tương quan:

- Xác nhận quy tắc từ nguồn có thẩm quyền độc lập với mã.
- Dùng thuật toán hoặc cách tính khác ở oracle tham chiếu.
- Kiểm tra phiên bản và thư viện dùng chung.
- Tạo dữ liệu kiểm thử độc lập, nhất là các trường hợp biên và trường hợp đã từng gây lỗi.
- Xem xét cách triển khai và kết luận bởi người hoặc nhóm khác khi rủi ro cao.

### 4.2. Bỏ phiếu đa số không phải bằng chứng tuyệt đối

Nếu ba triển khai cho hai kết quả giống nhau và một kết quả khác, có thể dùng đa số để chọn trường hợp cần điều tra trước. Nhưng kết quả đa số chỉ có giá trị khi giả định lỗi giữa các triển khai đủ độc lập và các triển khai đều được kỳ vọng tuân thủ cùng một đặc tả.

Nếu cả ba cùng sao chép một đặc tả sai, đa số vẫn sai. Nếu hai triển khai dùng chung thư viện có lỗi, chúng không phải hai phiếu độc lập. Nếu một triển khai được chứng nhận theo tiêu chuẩn còn hai triển khai khác chưa rõ nguồn gốc, số lượng phiếu không phản ánh mức tin cậy.

Vì vậy, dùng bỏ phiếu như một tín hiệu để sàng lọc bất đồng, không thay thế việc kiểm tra tiêu chuẩn, yêu cầu hoặc oracle có thẩm quyền.

### 4.3. Các triển khai không có cùng hợp đồng

Hai phiên bản có thể khác nhau có chủ đích: một phiên bản hỗ trợ định dạng mới, một phiên bản dùng cấu hình khác hoặc một triển khai có chế độ tương thích. Trước khi so sánh, cần xác định cùng phiên bản đặc tả, miền đầu vào và tùy chọn. Nếu hợp đồng khác nhau, bất đồng không nhất thiết là lỗi.

### 4.4. Cùng kết quả không chứng minh mọi trường hợp đều đúng

Đối chiếu chỉ kiểm tra các đầu vào đã chạy. Hai triển khai có thể cùng đúng trên bộ dữ liệu hiện tại nhưng cùng sai ở một lớp chưa được chọn. Kết quả kiểm thử vi sai cần được bổ sung bằng phân lớp tương đương, giá trị biên, kiểm thử dựa trên thuộc tính và các trường hợp rủi ro.

## 5. Khi không có đáp án trực tiếp: kiểm thử dựa trên quan hệ biến đổi

Với một số chức năng, khó biết trước đầu ra chính xác cho mọi đầu vào. Ví dụ, thuật toán tối ưu, mô hình học máy, tìm kiếm, gợi ý hoặc xử lý ảnh có thể tạo ra nhiều kết quả hợp lệ. Khi đó, có thể kiểm tra quan hệ giữa kết quả trước và sau khi biến đổi đầu vào. Cách này được gọi là kiểm thử dựa trên quan hệ biến đổi (metamorphic testing).

Một quan hệ biến đổi mô tả điều gì phải giữ nguyên hoặc thay đổi theo cách dự đoán được khi đầu vào được biến đổi. Quan hệ này không nhất thiết cung cấp đầu ra chính xác cho một lần chạy; nó cung cấp điều kiện để kiểm tra tính nhất quán giữa nhiều lần chạy.

### 5.1. Ví dụ về quan hệ biến đổi

| Chức năng | Biến đổi đầu vào | Quan hệ mong đợi |
|---|---|---|
| Sắp xếp danh sách | Hoán vị thứ tự đầu vào | Kết quả đã sắp xếp vẫn có cùng phần tử và cùng thứ tự theo khóa; nếu thuật toán ổn định, thứ tự các phần tử có khóa bằng nhau được bảo toàn theo quy tắc |
| Tính tổng giỏ hàng | Hoán vị thứ tự các dòng hàng | Tổng tiền không đổi nếu không có quy tắc phụ thuộc thứ tự |
| Tìm kiếm không phân biệt chữ hoa/thường | Thay đổi kiểu chữ của truy vấn theo quy tắc chuẩn hóa | Tập kết quả không đổi |
| Phân trang | Tăng kích thước trang nhưng giữ bộ lọc và thứ tự | Hợp nhất các trang phải khớp tập kết quả đầy đủ, không trùng hoặc thiếu bản ghi |
| Mã hóa rồi giải mã | Đưa dữ liệu hợp lệ qua hai phép biến đổi ngược | Kết quả khôi phục bằng dữ liệu ban đầu, trong giới hạn định dạng được hỗ trợ |
| Thêm một dòng hàng có số lượng bằng 0 | Bổ sung dòng không làm thay đổi tiền hàng nếu quy tắc cho phép số lượng 0 và không có phí theo dòng | Tổng tiền không đổi; cấu trúc dòng có thể vẫn được lưu theo quy tắc |

Mỗi quan hệ cần được xác nhận từ đặc tả. Ví dụ, tổng tiền có thể phụ thuộc thứ tự nếu chính sách áp dụng chiết khấu lần lượt hoặc chọn một mã ưu tiên. Không nên áp dụng một quan hệ biến đổi chỉ vì nó có vẻ hợp lý.

### 5.2. Ví dụ: kiểm thử chức năng sắp xếp

Giả sử hệ thống sắp xếp danh sách giao dịch theo thời gian tăng dần. Với đầu vào ban đầu, hệ thống trả về một danh sách. Tạo đầu vào thứ hai bằng cách đảo thứ tự các giao dịch ban đầu. Nếu cả hai đầu vào chứa cùng tập phần tử và khóa sắp xếp không đổi, kết quả phải có cùng thứ tự theo thời gian.

Các điều kiện có thể kiểm tra:

- Số phần tử đầu ra bằng số phần tử đầu vào.
- Mọi phần tử đầu vào xuất hiện đúng một lần ở đầu ra.
- Khóa thời gian không giảm từ phần tử trước sang phần tử sau.
- Hai đầu vào chỉ khác thứ tự ban đầu vẫn tạo thứ tự theo khóa giống nhau.
- Nếu hợp đồng yêu cầu sắp xếp ổn định, các phần tử có cùng thời gian giữ thứ tự tương đối ban đầu.

Những quan hệ này có thể phát hiện lỗi mất phần tử, trùng phần tử, sắp xếp sai chiều hoặc phụ thuộc không mong muốn vào thứ tự đầu vào. Tuy vậy, chúng không chứng minh hệ thống dùng đúng múi giờ hoặc đúng trường thời gian; cần thêm oracle cụ thể cho các quy tắc đó.

### 5.3. Quan hệ biến đổi không thay thế oracle

Một quan hệ có thể đúng trong nhiều trường hợp nhưng vẫn không phát hiện một lỗi cố định. Ví dụ, một hàm tính tổng luôn trả về giá trị thấp hơn thực tế 1.000 đồng. Hoán vị các dòng hàng vẫn cho cùng một kết quả sai, nên quan hệ “tổng không đổi khi hoán vị” vẫn đạt.

Do đó, hãy kết hợp quan hệ biến đổi với một số kết quả chuẩn đã tính độc lập, các bất biến, giá trị biên và kiểm thử vi sai. Quan hệ biến đổi giúp mở rộng số đầu vào có thể kiểm tra; nó không thay thế hoàn toàn đáp án hoặc quy tắc có thẩm quyền.

## 6. Oracle cho kết quả không xác định hoặc có sai số

Không phải mọi hệ thống đều trả cùng một đầu ra cho cùng đầu vào. Hệ thống có thể chứa yếu tố ngẫu nhiên, dữ liệu thay đổi theo thời gian, xử lý song song hoặc mô hình xác suất. Trong trường hợp đó, oracle phải mô tả tiêu chí chấp nhận phù hợp thay vì so sánh chuỗi chính xác một cách máy móc.

### 6.1. Sai số số học và dung sai

Phép tính dấu phẩy động có thể tạo sai số biểu diễn. Nếu kết quả mong đợi là một số gần đúng, cần xác định dung sai tuyệt đối, dung sai tương đối hoặc cả hai theo yêu cầu miền.

- Dung sai tuyệt đối kiểm tra độ lệch không vượt quá một lượng cố định.
- Dung sai tương đối kiểm tra độ lệch theo tỷ lệ so với giá trị tham chiếu.
- Với giá trị gần 0, dung sai tuyệt đối thường quan trọng vì tỷ lệ tương đối có thể không ổn định.

Không tự chọn dung sai chỉ để test chuyển sang đạt. Dung sai phải có căn cứ từ độ chính xác được cam kết, tiêu chuẩn, yêu cầu nghiệp vụ hoặc phân tích sai số. Với tiền tệ, thường cần dùng quy tắc biểu diễn và làm tròn rõ ràng theo đơn vị tiền tệ thay vì dung sai tùy ý.

### 6.2. Đầu ra ngẫu nhiên hoặc không xác định

Nếu đầu ra có thể khác giữa các lần chạy, hãy xác định phần nào được phép thay đổi và phần nào phải luôn đúng. Có thể kiểm tra:

- Các ràng buộc bắt buộc, chẳng hạn định dạng, miền giá trị và không vi phạm chính sách.
- Phân bố kết quả trên nhiều lần chạy, nếu đặc tả đưa ra phân bố hoặc ngưỡng thống kê.
- Tính ổn định của các thuộc tính quan trọng, dù nội dung chi tiết có thể khác.
- Khả năng tái lập khi cố định seed hoặc dữ liệu, nếu hệ thống hỗ trợ.
- Tính nhất quán giữa các phiên bản hoặc cấu hình trong cùng điều kiện.

Với kết quả ngẫu nhiên, một lần chạy không đủ để kết luận về tỷ lệ hoặc phân bố. Cần xác định số lần chạy, cỡ mẫu, mức tin cậy và ngưỡng trước khi thực hiện. Nếu không có tiêu chí thống kê được xác nhận, chỉ nên báo cáo quan sát và giới hạn, không khẳng định đạt xác suất mong muốn.

### 6.3. Kết quả phụ thuộc thời gian và dữ liệu bên ngoài

Kết quả có thể thay đổi theo thời gian, tỷ giá, dữ liệu thị trường, cấu hình, múi giờ hoặc dịch vụ bên ngoài. Để so sánh công bằng:

- Cố định thời điểm hoặc dùng đồng hồ giả khi có thể.
- Ghi lại phiên bản dữ liệu và cấu hình.
- Dùng dữ liệu giả lập hoặc snapshot đã được phê duyệt trong kiểm thử lặp lại.
- Xác định rõ trường nào được phép thay đổi và trường nào phải ổn định.
- Không dùng dữ liệu bên ngoài đang thay đổi làm oracle cố định nếu không lưu được nguồn và thời điểm.

## 7. Oracle cho đầu ra định tính và hệ thống học máy

Với nội dung văn bản, hình ảnh, gợi ý hoặc phân loại xác suất, có thể không tồn tại một đáp án duy nhất. Oracle có thể là rubric đánh giá, nhãn tham chiếu, tập ràng buộc hoặc đánh giá của nhiều chuyên gia.

Ví dụ, một hệ thống phân loại yêu cầu hỗ trợ có thể được đánh giá bằng:

- Nhãn tham chiếu do người có chuyên môn gán theo hướng dẫn đã thống nhất.
- Ma trận nhầm lẫn, precision, recall và các chỉ số phù hợp với chi phí của từng loại sai.
- Ngưỡng tối thiểu theo nhóm quan trọng, thay vì chỉ dùng độ chính xác trung bình.
- Kiểm tra các ràng buộc bắt buộc như không tiết lộ dữ liệu cá nhân trong phần giải thích.
- Đánh giá độ ổn định khi thay đổi cách diễn đạt mà ý nghĩa không đổi.

Với đầu ra sinh văn bản, rubric có thể đánh giá tính đúng sự thật, mức liên quan, tính đầy đủ, tuân thủ định dạng và an toàn. Nên có ví dụ chuẩn, tiêu chí chấm điểm và quy trình xử lý khi người đánh giá bất đồng. Một điểm tổng hợp không nên che khuất lỗi nghiêm trọng ở một tiêu chí bắt buộc.

Đánh giá con người cũng có giới hạn: người đánh giá có thể thiên lệch, không nhất quán hoặc thiếu thông tin. Có thể giảm rủi ro bằng hướng dẫn rõ, nhiều người đánh giá độc lập, làm mù nguồn đầu ra khi phù hợp và kiểm tra mức đồng thuận. Không nên xem một đánh giá cá nhân là chân lý tuyệt đối.

## 8. Giới hạn tin cậy và các lỗi thường gặp của oracle

### 8.1. Oracle cùng lỗi với hệ thống

Nếu expected result được tính bằng cùng hàm hoặc cùng thư viện với actual result, test có thể không phát hiện lỗi chung. Hãy tạo cách tính độc lập hoặc dùng nguồn đã được xác nhận.

### 8.2. Đặc tả chưa rõ hoặc đã lỗi thời

Oracle có thể được triển khai chính xác nhưng dựa trên yêu cầu sai phiên bản. Luôn ghi nguồn, phiên bản, ngày xác nhận và giả định. Khi chính sách thay đổi, cần cập nhật oracle và các test liên quan.

### 8.3. Golden master ghi lại hành vi sai

Golden master là tập đầu ra được lưu để so sánh trong các lần chạy sau. Nó hữu ích để phát hiện thay đổi ngoài dự kiến, nhưng nếu đầu ra ban đầu có lỗi thì golden master sẽ giữ lại lỗi đó. Trước khi chấp nhận làm chuẩn, cần xác minh bằng yêu cầu hoặc đánh giá độc lập.

### 8.4. So sánh quá nghiêm hoặc quá lỏng

So sánh từng ký tự có thể báo lỗi giả khi khác biệt chỉ là định dạng không có ý nghĩa. Chuẩn hóa quá nhiều có thể che mất sai lệch quan trọng. Xác định rõ quy tắc tương đương trước khi viết bộ so sánh.

### 8.5. Dung sai tùy tiện

Dung sai quá rộng làm test bỏ lọt lỗi; dung sai quá hẹp tạo lỗi giả do sai số bình thường. Dựa trên cam kết độ chính xác và phân tích sai số, ghi rõ cách áp dụng và đơn vị.

### 8.6. Mẫu dữ liệu không đại diện

Hai triển khai có thể khớp trên dữ liệu thông thường nhưng sai ở giá trị biên, dữ liệu thiếu hoặc dữ liệu cực đoan. Kết hợp đối chiếu với phân lớp tương đương, giá trị biên, dữ liệu bất thường và trường hợp rủi ro cao.

### 8.7. Bất đồng nhưng không có cách phân xử

Khi hai kết quả khác nhau, không nên chọn tùy tiện một kết quả. Ghi lại đầu vào, phiên bản, cấu hình và đầu ra; sau đó đối chiếu với tiêu chuẩn, quy tắc hoặc người có thẩm quyền. Nếu chưa thể phân xử, báo cáo trạng thái chưa xác định và giới hạn của kết luận.

## 9. Quy trình xây dựng và sử dụng oracle

Có thể áp dụng quy trình sau cho một nhóm test:

1. **Xác định điều cần kết luận:** đầu ra, trạng thái, bất biến, phân bố hay chất lượng định tính.
2. **Chọn nguồn có thẩm quyền:** yêu cầu, tiêu chuẩn, hợp đồng, mô hình hoặc chuyên gia phù hợp.
3. **Đánh giá tính độc lập:** kiểm tra xem oracle có dùng chung thuật toán, mã, dữ liệu, thư viện hoặc giả định với hệ thống không.
4. **Xác định quy tắc so sánh:** bằng chính xác, tương đương ngữ nghĩa, theo dung sai hay theo phân bố.
5. **Chọn dữ liệu:** gồm lớp đại diện, giá trị biên, dữ liệu bất thường và trường hợp có rủi ro.
6. **Chạy và thu thập bằng chứng:** lưu đầu vào, đầu ra, trạng thái, phiên bản, cấu hình và thời điểm.
7. **Phân tích bất đồng:** kiểm tra oracle, môi trường và từng triển khai; không mặc định đa số là đúng.
8. **Đánh giá giới hạn:** ghi các trường hợp chưa kiểm tra, giả định chưa xác nhận và mức tin cậy.
9. **Lưu hồi quy:** biến trường hợp đã phân xử thành test có thể lặp lại và quản lý phiên bản oracle.

### 9.1. Ghi nhận nguồn gốc oracle

Với mỗi oracle quan trọng, nên ghi:

- ID và mô tả mục đích.
- Nguồn quy tắc, phiên bản và người hoặc nhóm xác nhận.
- Công thức, mô hình, triển khai tham chiếu hoặc rubric sử dụng.
- Những thành phần dùng chung với hệ thống đang kiểm thử.
- Quy tắc chuẩn hóa, dung sai và điều kiện so sánh.
- Dữ liệu tham chiếu, thời điểm tạo và cách cập nhật.
- Giới hạn đã biết và các giả định chưa được xác nhận.

Thông tin này giúp người khác hiểu vì sao kết quả được xem là đúng và đánh giá lại khi bối cảnh thay đổi.

## 10. Ví dụ kết hợp oracle độc lập và kiểm thử vi sai

Xét một chức năng tính phí vận chuyển. Quy tắc đã xác nhận: phí cơ bản 20.000 đồng; mỗi kilogram vượt 2 kg cộng 5.000 đồng; tổng khối lượng được làm tròn lên kilogram nguyên trước khi tính phần vượt; ví dụ không có quy tắc miễn phí hoặc khoản phí nào khác.

Với khối lượng 3,2 kg:

1. Làm tròn lên thành 4 kg.
2. Phần vượt 2 kg là 2 kg.
3. Phí vận chuyển = 20.000 + 2 × 5.000 = **30.000 đồng**.

Nhóm có thể so sánh ba nguồn:

| Nguồn | Cách tạo kết quả | Mục đích |
|---|---|---|
| Hệ thống đang kiểm thử | Gọi API tính phí | Kết quả thực tế |
| Oracle tham chiếu | Tính thủ công hoặc công thức độc lập từ quy tắc đã xác nhận | Đánh giá đúng/sai |
| Triển khai thứ hai | Một bộ tính phí độc lập dùng trong công cụ kiểm thử | Phát hiện bất đồng trên nhiều đầu vào |

Chọn thêm các khối lượng 1,99 kg, 2 kg, 2,01 kg, 2,99 kg, 3 kg và 3,01 kg để kiểm tra ngưỡng 2 kg và các ranh giới làm tròn. Nếu hệ thống chính và triển khai thứ hai cùng trả 25.000 đồng cho 3,2 kg do làm tròn xuống, trong khi oracle tham chiếu trả 30.000 đồng, nhóm cần điều tra xem hai triển khai có dùng chung cách làm tròn sai hay không. Nếu cả ba không thống nhất, ghi nhận bất đồng và đối chiếu lại quy tắc nguồn trước khi kết luận.

Ví dụ này cho thấy ba nguồn giúp tăng khả năng phát hiện sai lệch, nhưng nguồn tham chiếu vẫn cần được xác nhận. Nếu quy tắc “làm tròn lên” chưa được nghiệp vụ phê duyệt, chưa thể dùng nó làm căn cứ kết luận.

## 11. Những nhầm lẫn thường gặp

**“Hai triển khai cho cùng kết quả thì kết quả đúng.”** Chúng có thể cùng mắc lỗi tương quan. Cần kiểm tra nguồn quy tắc, thuật toán, thư viện và dữ liệu dùng chung.

**“Có ba triển khai thì đa số luôn đúng.”** Bỏ phiếu chỉ hữu ích khi giả định độc lập và cùng đặc tả được đáp ứng. Đa số không thay thế oracle có thẩm quyền.

**“Golden master là chuẩn đúng.”** Golden master ghi lại đầu ra đã có. Cần xác minh đầu ra trước khi chấp nhận làm chuẩn.

**“Metamorphic testing cho biết đáp án chính xác.”** Nó kiểm tra quan hệ giữa nhiều lần chạy. Một kết quả sai cố định vẫn có thể thỏa mãn quan hệ.

**“Mọi đầu ra phải giống hệt nhau.”** Một số khác biệt về định dạng hoặc ngẫu nhiên được hợp đồng cho phép. Cần xác định tương đương ngữ nghĩa và dung sai phù hợp.

**“Dung sai càng nhỏ càng tốt.”** Dung sai phải phản ánh độ chính xác được cam kết. Quá nhỏ tạo lỗi giả; quá rộng bỏ lọt lỗi.

**“Oracle độc lập nghĩa là phải có một hệ thống thứ hai.”** Với nhiều trường hợp, công thức, tiêu chuẩn hoặc phép tính được xác nhận độc lập có thể đủ. Mức độc lập cần tương xứng với rủi ro.

## 12. Tự kiểm tra kiến thức

1. Vì sao test gọi lại cùng hàm tính của hệ thống để tạo expected result có thể không phát hiện lỗi?
2. Hai bộ xử lý CSV cho kết quả khác nhau. Có thể kết luận bộ nào đúng chỉ từ việc một kết quả xuất hiện nhiều hơn không?
3. Một hàm sắp xếp cho cùng kết quả khi đảo thứ tự đầu vào. Quan hệ này kiểm tra được điều gì và bỏ sót điều gì?
4. Khi so sánh hai đầu ra JSON, vì sao cần xác định trường nào được phép chuẩn hóa?
5. Vì sao golden master cần được xác minh trước khi dùng làm oracle?
6. Với đầu ra xác suất, cần xác định những thông tin nào trước khi dùng ngưỡng thống kê để kết luận?

**Gợi ý trả lời:**

1. Actual và expected có thể cùng dùng logic sai nên cùng trả về một kết quả sai; cần một phép tính hoặc nguồn quy tắc độc lập.
2. Không. Cần đối chiếu tiêu chuẩn hoặc hợp đồng có thẩm quyền; đa số có thể cùng mắc lỗi tương quan.
3. Nó kiểm tra tính không phụ thuộc vào thứ tự đầu vào theo khóa sắp xếp, nhưng không chứng minh khóa hoặc chiều sắp xếp là đúng.
4. Chuẩn hóa quá rộng có thể che lỗi có ý nghĩa; so sánh quá nghiêm có thể báo lỗi giả do khác biệt không quan trọng.
5. Vì golden master có thể ghi lại hành vi sai hoặc lỗi cũ; phải xác minh với yêu cầu hoặc đánh giá độc lập.
6. Cần ngưỡng, cỡ mẫu, số lần chạy, điều kiện dữ liệu, mức tin cậy và giả định thống kê có căn cứ.

## 13. Ghi nhớ khi xây dựng oracle

- Oracle là căn cứ xác định kết quả đúng; expected result là điều test case cần quan sát.
- Ưu tiên nguồn quy tắc có thẩm quyền và cách tính độc lập với logic đang kiểm thử.
- Đối chiếu nhiều triển khai để phát hiện bất đồng, sau đó phân xử bằng tiêu chuẩn hoặc nguồn có căn cứ.
- Xem xét lỗi tương quan trước khi tin vào kết quả trùng nhau hoặc bỏ phiếu đa số.
- Dùng quan hệ biến đổi khi không có đáp án trực tiếp, đồng thời hiểu rằng quan hệ không chứng minh kết quả tuyệt đối đúng.
- Xác định dung sai, tính ngẫu nhiên, thời gian và quy tắc tương đương trước khi so sánh.
- Ghi lại nguồn, phiên bản, giả định, bằng chứng và giới hạn tin cậy của oracle.
