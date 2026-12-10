# Oracle kiểm thử là gì và nguồn xác định kết quả đúng

## Mục tiêu và phạm vi

Một test case chỉ có giá trị khi nhóm có thể xác định kết quả thực tế có đáp ứng yêu cầu hay không. Để làm được điều đó, người kiểm thử cần một căn cứ đáng tin cậy để phân biệt đúng và sai. Căn cứ này được gọi là **oracle kiểm thử (test oracle)**.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, oracle kiểm thử giúp chuyển yêu cầu và quy tắc nghiệp vụ thành kết quả mong đợi có thể kiểm chứng. Oracle có thể là một tài liệu đặc tả, quy tắc tính toán, mô hình trạng thái, nguồn dữ liệu chuẩn, chương trình tham chiếu độc lập, chuyên gia nghiệp vụ hoặc một quan hệ cần được bảo toàn giữa nhiều lần chạy. Chọn sai oracle có thể khiến một test case báo lỗi dù hệ thống đúng, hoặc báo đạt dù hệ thống đang vi phạm yêu cầu.

Sau bài học, người học có thể:

- Giải thích oracle kiểm thử và phân biệt oracle với test case, dữ liệu kiểm thử và kết quả thực tế.
- Nhận diện các nguồn có thể dùng để xác định kết quả đúng.
- Đánh giá độ tin cậy, tính độc lập, phạm vi và giới hạn của từng nguồn.
- Xử lý trường hợp yêu cầu mơ hồ, nguồn mâu thuẫn hoặc kết quả không xác định hoàn toàn.
- Thiết kế oracle cho kết quả chức năng, trạng thái, dữ liệu, lỗi và hành vi phi chức năng.
- Dùng oracle phù hợp cho hệ thống bất đồng bộ, không xác định hoặc có đầu ra mang tính xác suất.
- Gắn oracle với yêu cầu, test case và bằng chứng để duy trì khả năng truy vết.

## 1. Oracle kiểm thử là gì?

Oracle kiểm thử là cơ sở dùng để xác định một kết quả hoặc hành vi quan sát được có đúng với kỳ vọng hay không. Oracle trả lời câu hỏi: **Với đầu vào, trạng thái ban đầu và điều kiện đã cho, điều gì được xem là kết quả đúng?**

Ví dụ, yêu cầu quy định mã giảm giá hợp lệ được giảm 10% trên tiền hàng, tối đa 150.000 đồng. Với tiền hàng 800.000 đồng, oracle tính số tiền giảm là 80.000 đồng và tổng tiền trước các khoản phí khác là 720.000 đồng. Khi thực thi test case, người kiểm thử so sánh kết quả hệ thống với giá trị được xác định từ quy tắc đó.

Oracle không nhất thiết là một chương trình tự động. Nó có thể là:

- Một yêu cầu hoặc tiêu chí chấp nhận đã được phê duyệt.
- Một bảng quyết định hoặc mô hình trạng thái.
- Một công thức nghiệp vụ được xác nhận.
- Một tiêu chuẩn hoặc quy định áp dụng cho sản phẩm.
- Một bộ dữ liệu chuẩn đã được kiểm chứng.
- Một chương trình tham chiếu độc lập.
- Một chuyên gia có thẩm quyền xác nhận kết quả.
- Một thuộc tính hoặc quan hệ cần luôn đúng, dù không biết trước chính xác mọi giá trị đầu ra.

Oracle có thể được áp dụng thủ công, bán tự động hoặc tự động. Ví dụ, chuyên gia nghiệp vụ có thể xác nhận cách xử lý ngoại lệ; một assertion trong chương trình kiểm thử có thể so sánh giá trị trả về với kết quả tính độc lập; một bộ kiểm thử có thể kiểm tra rằng sắp xếp danh sách không làm mất hoặc nhân đôi phần tử.

### 1.1. Phân biệt oracle với các thành phần khác

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Yêu cầu | Nêu điều hệ thống cần đáp ứng. | Đơn hàng đạt ngưỡng 500.000 đồng mới được áp dụng mã. |
| Test condition | Nêu khía cạnh hoặc hành vi cần kiểm tra. | Kiểm tra điều kiện áp dụng mã tại ngưỡng tối thiểu. |
| Test case | Nêu tiền điều kiện, đầu vào, bước thực hiện và kết quả mong đợi. | Tạo đơn 500.000 đồng, áp dụng mã hợp lệ và xác minh mức giảm. |
| Test data | Giá trị dùng để thực hiện test case. | Tổng tiền 500.000 đồng, mã DISCOUNT10. |
| Test oracle | Căn cứ xác định kết quả nào là đúng. | Quy tắc đã phê duyệt: giảm 10% khi tổng tiền từ 500.000 đồng trở lên. |
| Expected result | Kết quả cụ thể được suy ra từ oracle cho test case. | Mức giảm 50.000 đồng. |
| Actual result | Kết quả quan sát được khi thực thi. | API trả về mức giảm 45.000 đồng. |
| Test evidence | Bằng chứng hỗ trợ kết luận. | Request, response, bản ghi đơn hàng và log giao dịch. |

Oracle là nguồn hoặc phương pháp xác định tính đúng đắn; expected result là kết quả cụ thể được suy ra từ oracle. Không nên nhầm hai khái niệm này. Một quy tắc có thể tạo ra expected result cho nhiều test case khác nhau.

### 1.2. Vì sao cần oracle?

Nếu chỉ chạy chương trình và quan sát rằng nó không bị dừng, người kiểm thử chưa thể kết luận chức năng đúng. Một API có thể trả mã thành công nhưng tính sai tiền; một màn hình có thể hiển thị dữ liệu nhưng bỏ sót bản ghi; một quy trình có thể hoàn tất nhưng chuyển trạng thái trái quy tắc.

Oracle giúp:

- Xác định tiêu chí pass/fail có căn cứ.
- Phát hiện lỗi về giá trị, trạng thái, dữ liệu và tác động phụ.
- Tránh kỳ vọng tùy ý do người viết test tự suy diễn.
- Kiểm tra hành vi khi không có một giá trị đầu ra duy nhất.
- Giải thích vì sao một kết quả được xem là đúng hoặc sai.
- Duy trì tính nhất quán khi nhiều người cùng thiết kế và thực thi test.

## 2. Thách thức khi xác định kết quả đúng

Trong nhiều trường hợp, kết quả đúng không hiển nhiên. Yêu cầu có thể thiếu chi tiết, hệ thống có thể xử lý bất đồng bộ hoặc đầu ra có yếu tố ngẫu nhiên. Đây là một phần của vấn đề thường được gọi là **oracle problem**: có thể thực thi chương trình nhưng khó hoặc tốn kém để xác định chính xác kết quả nào phải xuất hiện.

### 2.1. Yêu cầu chưa đủ cụ thể

Các từ như “nhanh”, “hợp lý”, “dễ sử dụng”, “tối ưu” hoặc “xử lý phù hợp” không tạo ra một expected result có thể kiểm chứng nếu không có tiêu chí định lượng hoặc quy tắc rõ ràng.

Ví dụ, yêu cầu “trang tìm kiếm phản hồi nhanh” chưa cho biết:

- Thời gian phản hồi tối đa là bao nhiêu?
- Đo từ phía máy khách hay máy chủ?
- Đo ở tải nào và môi trường nào?
- Có tính thời gian mạng và thời gian hiển thị không?
- Phân vị nào được dùng để đánh giá?

Cần làm rõ tiêu chí với chủ sở hữu yêu cầu trước khi đặt ngưỡng pass/fail. Người kiểm thử không nên tự chọn một con số rồi coi đó là tiêu chuẩn chính thức.

### 2.2. Có nhiều kết quả hợp lệ

Một yêu cầu có thể cho phép nhiều kết quả, ví dụ danh sách sản phẩm được sắp xếp theo mức độ liên quan nhưng không quy định thứ tự giữa các sản phẩm có cùng điểm. Khi đó, oracle phải kiểm tra các điều kiện đã được quy định, chẳng hạn mọi sản phẩm phù hợp đều xuất hiện và điểm liên quan không tăng theo thứ tự, thay vì yêu cầu một thứ tự duy nhất không có căn cứ.

### 2.3. Kết quả không xác định hoàn toàn

Các chức năng như gợi ý, nhận diện, tìm kiếm gần đúng hoặc mô hình học máy có thể tạo đầu ra thay đổi theo dữ liệu, cấu hình, phiên bản hoặc yếu tố ngẫu nhiên. Oracle có thể cần đánh giá một tập thuộc tính, ngưỡng chất lượng hoặc quan hệ thay vì so sánh chuỗi đầu ra chính xác.

### 2.4. Hành vi phụ thuộc thời gian và hệ thống bên ngoài

Một thao tác có thể trả về trạng thái đang xử lý trước khi có kết quả cuối cùng. Cổng thanh toán, hàng đợi sự kiện và dịch vụ bên ngoài cũng có thể phản hồi chậm hoặc gửi lại thông điệp. Oracle cần xác định trạng thái tức thời, kết quả cuối cùng, thời hạn và cách xử lý sự kiện lặp.

### 2.5. Kết quả có thể đúng ở bề mặt nhưng sai ở dữ liệu

Một thông báo “thành công” không chứng minh giao dịch đã được ghi nhận chính xác. Oracle có thể cần kiểm tra nhiều lớp: phản hồi API, trạng thái lưu trữ, số tiền, quan hệ giữa các bản ghi và sự kiện phát ra.

## 3. Các nguồn xác định kết quả đúng

Không có một nguồn oracle phù hợp cho mọi loại kiểm thử. Nên chọn nguồn dựa trên loại hành vi, tính có thẩm quyền, mức độc lập và khả năng quan sát.

### 3.1. Yêu cầu và tiêu chí chấp nhận đã được phê duyệt

Đây thường là nguồn đầu tiên khi kiểm thử chức năng. Nguồn có thể gồm:

- Yêu cầu chức năng và phi chức năng.
- User story cùng tiêu chí chấp nhận.
- Quy tắc nghiệp vụ.
- Đặc tả use case.
- Quyết định đã được chủ sở hữu sản phẩm hoặc nghiệp vụ phê duyệt.

Ví dụ, yêu cầu quy định người dùng chỉ được hủy đơn khi đơn đang chờ thanh toán. Oracle là quy tắc trạng thái này; expected result cho đơn đang chờ là chấp nhận hủy, còn đơn đã giao phải bị từ chối theo chính sách.

Cần kiểm tra phiên bản và trạng thái phê duyệt của tài liệu. Bản nháp, ghi chú cá nhân hoặc nội dung trao đổi chưa được xác nhận không nên được coi là nguồn chuẩn duy nhất.

### 3.2. Quy tắc nghiệp vụ và công thức được xác nhận

Các quy tắc tính toán thường tạo oracle có thể tái lập:

- Công thức tính tổng tiền, thuế, phí và chiết khấu.
- Quy tắc làm tròn.
- Hạn mức và ngưỡng.
- Điều kiện đủ hoặc không đủ quyền lợi.
- Quy tắc phân bổ, tính điểm hoặc tính thời hạn.

Ví dụ, nếu quy tắc đã được phê duyệt là:

\[
discount = \min(subtotal \times 10\%, 150000)
\]

thì với tiền hàng 2.000.000 đồng, mức giảm mong đợi là 150.000 đồng. Cần làm rõ thêm đơn vị tiền tệ, thứ tự áp dụng khuyến mãi, cách xử lý số lẻ và việc làm tròn trước hay sau khi áp dụng mức trần.

Công thức phải đến từ nguồn có thẩm quyền. Người viết test có thể tự tính kết quả, nhưng không được tự sáng tạo chính sách nghiệp vụ.

### 3.3. Đặc tả giao diện và hợp đồng kỹ thuật

Đặc tả API, schema, giao thức, hợp đồng sự kiện và tài liệu giao tiếp có thể xác định:

- Kiểu dữ liệu, trường bắt buộc và trường tùy chọn.
- Mã phản hồi và cấu trúc lỗi.
- Điều kiện xác thực và phân quyền.
- Quy tắc tương thích và phiên bản.
- Trạng thái xử lý, cơ chế retry và idempotency.
- Định dạng thông điệp, chữ ký và quy tắc xác thực.

Ví dụ, hợp đồng API quy định khi thiếu trường orderId, máy chủ trả lỗi xác thực với mã lỗi cụ thể và không tạo giao dịch. Oracle cần kiểm tra cả mã phản hồi, cấu trúc lỗi và tác động dữ liệu.

Hợp đồng kỹ thuật chỉ là oracle cho những điều nó thực sự quy định. Một schema xác nhận kiểu số không tự xác định quy tắc tính thuế hoặc quyền được áp dụng khuyến mãi.

### 3.4. Mô hình hành vi và trạng thái

Mô hình trạng thái, sơ đồ hoạt động, bảng quyết định hoặc mô hình quy trình có thể xác định kết quả theo trạng thái ban đầu, sự kiện và điều kiện.

Ví dụ, với mô hình đơn hàng:

| Trạng thái hiện tại | Sự kiện | Kết quả được phép |
|---|---|---|
| PENDING_PAYMENT | Thanh toán thành công hợp lệ | Chuyển sang PAID. |
| PENDING_PAYMENT | Hủy đơn hợp lệ | Chuyển sang CANCELLED. |
| PAID | Hủy đơn thông thường | Từ chối hoặc chuyển sang quy trình hoàn tiền theo chính sách. |
| CANCELLED | Thông báo thanh toán cũ đến muộn | Xử lý theo quy tắc sự kiện trễ đã được xác nhận. |

Mô hình chỉ có giá trị oracle khi các trạng thái, sự kiện và chuyển tiếp đã được xác nhận. Nếu một chuyển tiếp chưa được mô tả, không được tự chọn kết quả thay cho chủ sở hữu nghiệp vụ.

### 3.5. Chuyên gia nghiệp vụ hoặc người dùng đại diện

Chuyên gia miền nghiệp vụ có thể xác định kết quả đúng trong những tình huống yêu cầu chưa mô tả hết, đặc biệt với quy trình chuyên ngành hoặc ngoại lệ hiếm.

Để ý kiến chuyên gia có thể dùng làm oracle, cần:

- Xác định đúng người có thẩm quyền quyết định.
- Mô tả tình huống và dữ liệu cụ thể.
- Ghi lại câu trả lời, ngày xác nhận và phạm vi áp dụng.
- Chuyển câu trả lời thành quy tắc hoặc tiêu chí có thể truy vết.
- Làm rõ nếu các chuyên gia đưa ra ý kiến khác nhau.

Ý kiến của một người dùng bất kỳ có thể hữu ích cho kiểm thử khả dụng, nhưng không nhất thiết có thẩm quyền xác định quy tắc tài chính hoặc pháp lý.

### 3.6. Bộ dữ liệu chuẩn (golden dataset) và kết quả chuẩn

Một bộ dữ liệu chuẩn chứa các đầu vào cùng kết quả đã được kiểm chứng. Nó có thể dùng để xác minh:

- Phép biến đổi dữ liệu.
- Phân tích hoặc chuyển đổi định dạng.
- Nhận diện mẫu.
- Tính toán chuyên ngành.
- Tạo báo cáo.
- Hành vi tương thích giữa các phiên bản.

Ví dụ, một bộ dữ liệu hóa đơn đã được kế toán xác nhận có thể dùng để kiểm tra công cụ tính tổng và xuất báo cáo.

Cần quản lý nguồn gốc, phiên bản, cách tạo, phạm vi đại diện và người xác nhận của bộ dữ liệu. Golden dataset có thể chứa lỗi hoặc không còn phản ánh quy tắc hiện hành nếu không được cập nhật.

### 3.7. Chương trình tham chiếu hoặc phép tính độc lập

Một chương trình tham chiếu (reference implementation) hoặc phép tính độc lập có thể tạo expected result để đối chiếu với hệ thống đang kiểm thử.

Ví dụ, hệ thống chính tính tổng tiền qua nhiều dịch vụ; nhóm có thể viết một phép tính độc lập dựa trên công thức đã được phê duyệt để tính lại tổng từ các thành phần đầu vào.

Để tránh lỗi chung:

- Không sao chép nguyên logic triển khai từ hệ thống đang kiểm thử.
- Dùng nguồn yêu cầu độc lập làm căn cứ.
- Rà soát và xác minh chương trình tham chiếu.
- Kiểm tra các trường hợp biên bằng ví dụ tính tay hoặc nguồn khác.
- Quản lý phiên bản của mã tham chiếu và dữ liệu.

Nếu chương trình tham chiếu và hệ thống chính dùng chung cùng một lỗi logic, việc so sánh có thể không phát hiện sai lệch. Tính độc lập của oracle là yếu tố quan trọng.

### 3.8. Tiêu chuẩn, quy định và tài liệu bên ngoài

Với sản phẩm chịu ràng buộc bởi tiêu chuẩn hoặc quy định, tài liệu chính thức có thể là nguồn oracle. Ví dụ: định dạng dữ liệu, giao thức, quy tắc an toàn, khả năng tiếp cận hoặc yêu cầu lưu trữ.

Cần xác định:

- Phiên bản tiêu chuẩn áp dụng.
- Phạm vi sản phẩm và trường hợp áp dụng.
- Điều khoản cụ thể được dùng làm tiêu chí.
- Tổ chức hoặc vai trò chịu trách nhiệm diễn giải.
- Thời điểm quy định có hiệu lực.

Không nên dựa trên bài viết không chính thức hoặc một phiên bản tiêu chuẩn cũ nếu có nguồn chính thức mới hơn.

### 3.9. Thuộc tính, bất biến và quan hệ cần bảo toàn

Trong một số trường hợp không thể biết trước chính xác đầu ra, nhưng vẫn có thể xác định các thuộc tính phải luôn đúng.

Ví dụ:

- Sau khi sắp xếp, danh sách vẫn chứa đúng các phần tử đầu vào, không mất hoặc nhân đôi phần tử.
- Sau khi mã hóa rồi giải mã theo cùng khóa và thuật toán, dữ liệu thu được khớp dữ liệu ban đầu theo hợp đồng.
- Tổng số tiền được phân bổ cho các phần không vượt tổng số tiền nguồn.
- Một yêu cầu gửi lặp với cùng khóa idempotency không tạo thêm tác động nghiệp vụ.
- Một thao tác đọc không làm thay đổi dữ liệu.
- Trạng thái đơn hàng luôn thuộc tập trạng thái hợp lệ.

Các thuộc tính này tạo thành oracle dựa trên tính chất (property-based oracle) hoặc bất biến. Chúng có thể phát hiện lỗi mà không cần liệt kê trước mọi đầu ra chính xác.

### 3.10. Quan hệ biến đổi giữa nhiều lần chạy (metamorphic relation)

Kiểm thử metamorphic dùng quan hệ giữa đầu vào và đầu ra của nhiều lần thực thi để đánh giá tính đúng đắn khi expected result chính xác khó xác định.

Ví dụ:

- Nếu thêm một sản phẩm không liên quan vào danh sách tìm kiếm, kết quả của truy vấn lọc theo mã sản phẩm cũ không được thay đổi.
- Nếu tăng số lượng một mặt hàng và mọi điều kiện khác giữ nguyên, tiền hàng trước giảm giá không được giảm.
- Nếu sắp xếp một danh sách đã sắp xếp theo cùng tiêu chí lần nữa, thứ tự không thay đổi.
- Nếu chạy cùng một yêu cầu đọc nhiều lần trên dữ liệu không đổi, kết quả phải nhất quán theo hợp đồng.
- Nếu chuyển đổi dữ liệu qua hai bước nghịch đảo, kết quả phải khôi phục dữ liệu ban đầu trong phạm vi định dạng được hỗ trợ.

Quan hệ metamorphic cần dựa trên quy tắc có căn cứ. Ví dụ “tăng đầu vào thì đầu ra luôn tăng” không đúng với mọi hàm; mức giảm có thể chạm trần, điểm có thể bị giới hạn hoặc kết quả có thể chịu điều kiện khác. Phải xác định rõ điều kiện áp dụng trước khi dùng quan hệ làm oracle.

### 3.11. Oracle thống kê hoặc ngưỡng chất lượng

Với chức năng có đầu ra xác suất, như phân loại, gợi ý hoặc nhận diện, một kết quả duy nhất có thể không phù hợp làm chuẩn. Oracle có thể dựa trên:

- Tập dữ liệu gán nhãn đã được kiểm chứng.
- Ngưỡng chính xác, độ bao phủ hoặc các chỉ số phù hợp.
- Ma trận nhầm lẫn và chi phí của từng loại lỗi.
- Phân bố kết quả trong một tập mẫu đủ lớn.
- Giới hạn về độ ổn định giữa các lần chạy.
- Quy tắc xử lý trường hợp không chắc chắn.

Ví dụ, mô hình phân loại không nhất thiết phải trả cùng một điểm xác suất tuyệt đối qua mọi phiên bản, nhưng có thể phải đạt ngưỡng chất lượng đã được phê duyệt trên bộ dữ liệu kiểm định. Cần xác định cách lấy mẫu, kích thước mẫu, cách tính chỉ số và ngưỡng chấp nhận trước khi thực thi.

## 4. Chọn oracle phù hợp

Nên chọn oracle dựa trên câu hỏi cần kiểm tra và nguồn có thẩm quyền. Không phải nguồn nào có thể tạo ra kết quả cũng đủ tin cậy để làm chuẩn.

### 4.1. Tiêu chí đánh giá oracle

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| Tính có thẩm quyền | Nguồn có được người hoặc tổ chức chịu trách nhiệm phê duyệt không? |
| Tính liên quan | Nguồn có áp dụng đúng chức năng, phiên bản, vai trò và môi trường đang kiểm thử không? |
| Tính độc lập | Oracle có nguy cơ dùng lại cùng logic hoặc cùng lỗi với hệ thống đang kiểm thử không? |
| Tính chính xác | Nguồn đã được kiểm chứng bằng tài liệu, dữ liệu hoặc phép tính độc lập chưa? |
| Tính cập nhật | Nguồn có đúng phiên bản và còn hiệu lực không? |
| Tính tái lập | Người khác có thể áp dụng lại và thu được cùng kết luận không? |
| Tính quan sát | Có thể thu thập dữ liệu cần thiết để so sánh không? |
| Chi phí | Chi phí tạo, duy trì và sử dụng oracle có phù hợp với rủi ro không? |
| Phạm vi | Oracle xác định toàn bộ kết quả hay chỉ một phần thuộc tính? |

Một oracle có thể rất chính xác nhưng chỉ áp dụng cho một phiên bản hoặc một miền dữ liệu. Cần ghi rõ phạm vi để tránh dùng ngoài điều kiện.

### 4.2. Kết hợp nhiều nguồn

Một test case quan trọng có thể cần nhiều oracle cùng lúc. Ví dụ, test thanh toán đơn hàng có thể dùng:

- Yêu cầu nghiệp vụ để xác định khi nào được phép thanh toán.
- Hợp đồng API để xác định mã phản hồi và cấu trúc dữ liệu.
- Công thức độc lập để kiểm tra số tiền.
- Mô hình trạng thái để kiểm tra trạng thái đơn hàng.
- Bất biến để kiểm tra không ghi nhận giao dịch trùng.

Các nguồn này bổ sung cho nhau. Một API trả mã phản hồi đúng vẫn có thể cập nhật trạng thái sai; một số tiền đúng vẫn có thể gắn với nhầm đơn hàng.

### 4.3. Khi các nguồn mâu thuẫn

Nếu tài liệu, mô hình và ý kiến chuyên gia không thống nhất, không nên chọn nguồn thuận tiện nhất rồi tiếp tục như thể đã rõ.

Thực hiện:

1. Ghi lại các nguồn và nội dung mâu thuẫn.
2. Kiểm tra phiên bản, ngày hiệu lực và phạm vi áp dụng.
3. Xác định chủ sở hữu có thẩm quyền ra quyết định.
4. Nêu tác động của từng cách hiểu đến hành vi và test case.
5. Yêu cầu quyết định hoặc xác nhận bằng văn bản.
6. Cập nhật nguồn chuẩn, mô hình và test case sau khi có kết luận.

Trong lúc chờ, test case có thể ở trạng thái blocked hoặc pending clarification. Không đánh dấu pass/fail dựa trên một expected result chưa được xác nhận.

## 5. Xây dựng expected result từ oracle

Một quy trình có hệ thống giúp expected result rõ ràng, có thể lặp lại và truy vết được.

### Bước 1: Xác định hành vi cần kiểm tra

Nêu rõ đối tượng, thao tác, điều kiện trước và mục tiêu kiểm thử. Ví dụ: kiểm tra hệ thống tính mức giảm khi áp dụng mã cho đơn hàng đủ điều kiện.

### Bước 2: Chọn nguồn oracle

Xác định yêu cầu, quy tắc, mô hình hoặc nguồn chuẩn nào có thẩm quyền. Ghi mã tài liệu, phiên bản, điều khoản hoặc người xác nhận.

### Bước 3: Xác định đầu vào và điều kiện áp dụng

Ghi dữ liệu cụ thể, trạng thái ban đầu, cấu hình, thời gian và các điều kiện phụ thuộc. Một oracle chỉ đúng khi các điều kiện áp dụng của nó được đáp ứng.

### Bước 4: Suy ra kết quả mong đợi

Tính hoặc tra cứu kết quả từ nguồn oracle. Nếu có nhiều kết quả hợp lệ, nêu rõ tập kết quả hoặc thuộc tính phải thỏa mãn. Nếu kết quả phụ thuộc thời gian, quy định mốc bắt đầu đo và thời hạn.

### Bước 5: Xác định cách quan sát

Làm rõ sẽ kiểm tra kết quả ở đâu:

- Phản hồi API hoặc giao diện.
- Dữ liệu lưu trữ.
- Trạng thái của đối tượng.
- Sự kiện phát ra hoặc nhận được.
- Log, metric hoặc audit trail.
- Kết quả từ hệ thống phụ thuộc.
- Trạng thái cuối sau xử lý bất đồng bộ.

Không dùng log thay thế nguồn sự thật nếu log chỉ phản ánh một bước trung gian. Chọn điểm quan sát có thẩm quyền đối với thuộc tính đang kiểm tra.

### Bước 6: Xác định cách so sánh

Quy định phép so sánh phù hợp:

- So sánh bằng tuyệt đối cho giá trị cần chính xác tuyệt đối.
- So sánh theo cấu trúc cho JSON, XML hoặc dữ liệu có trường.
- So sánh tập hợp khi thứ tự không quan trọng.
- So sánh theo thứ tự khi hợp đồng quy định thứ tự.
- Dùng sai số cho phép khi yêu cầu hoặc đặc tính số học cho phép.
- Dùng ngưỡng hoặc chỉ số thống kê cho đầu ra xác suất.
- Kiểm tra bất biến hoặc quan hệ cho đầu ra không có giá trị chuẩn duy nhất.

Không tự đặt tolerance để làm test pass. Sai số cho phép cần có căn cứ từ yêu cầu, tiêu chuẩn hoặc phân tích độ chính xác.

### Bước 7: Xác định hành vi khi lỗi

Ghi kết quả mong đợi khi:

- Đầu vào không hợp lệ.
- Điều kiện trước không đạt.
- Dịch vụ phụ thuộc không phản hồi.
- Hết thời gian chờ.
- Sự kiện trùng hoặc đến sai thứ tự.
- Giao dịch thất bại giữa chừng.
- Kết quả không thể xác định.

Kết quả lỗi cũng cần oracle. Ví dụ, không chỉ ghi “API trả lỗi” mà cần xác định loại lỗi, mã lỗi, dữ liệu có được thay đổi hay không và khả năng thử lại.

### Bước 8: Gắn truy vết và bằng chứng

Mỗi expected result cần liên kết với requirement ID, rule ID, model element hoặc nguồn chuẩn. Khi thực thi, lưu actual result và bằng chứng đủ để người khác tái hiện kết luận.

## 6. Ví dụ thực hành: oracle cho mã giảm giá

Giả sử chính sách đã được chủ sở hữu nghiệp vụ phê duyệt:

- Mã phải đang hoạt động và còn hạn.
- Tài khoản chưa sử dụng mã.
- Tiền hàng trước phí vận chuyển đạt tối thiểu 500.000 đồng.
- Không có mã khác đang được áp dụng.
- Mức giảm là 10% tiền hàng, tối đa 150.000 đồng.
- Mọi phép tính tiền sử dụng đơn vị đồng và quy tắc làm tròn được quy định riêng trong tài liệu tài chính.

Các quy tắc trên chỉ là dữ liệu giả định cho ví dụ. Trong dự án thật, cần dùng mã yêu cầu và chính sách hiện hành.

### 6.1. Nguồn oracle

| Nội dung cần kiểm tra | Nguồn oracle |
|---|---|
| Mã có được phép áp dụng không? | Quy tắc nghiệp vụ và bảng quyết định đã phê duyệt. |
| Số tiền giảm là bao nhiêu? | Công thức tính giảm giá đã xác nhận. |
| Tổng tiền sau giảm là bao nhiêu? | Quy tắc tính tổng và phí liên quan. |
| Trạng thái mã sau khi sử dụng? | Mô hình trạng thái hoặc quy tắc sử dụng một lần. |
| Phản hồi API khi mã không hợp lệ? | Hợp đồng API và đặc tả lỗi. |
| Mã có bị ghi nhận dùng hai lần không? | Bất biến sử dụng một lần và dữ liệu giao dịch. |

### 6.2. Tính expected result

Với tiền hàng 800.000 đồng:

\[
discount = \min(800000 \times 0.10,\;150000) = 80000
\]

Nếu chưa có phí vận chuyển và thuế trong ví dụ, tổng sau giảm là:

\[
total = 800000 - 80000 = 720000
\]

Với tiền hàng 2.000.000 đồng:

\[
discount = \min(2000000 \times 0.10,\;150000) = 150000
\]

Tổng sau giảm là 1.850.000 đồng trước các khoản khác. Hai phép tính này kiểm tra cả trường hợp chưa chạm trần và đã chạm trần.

### 6.3. Test case và oracle

| Test case ID | Đầu vào / tình huống | Expected result từ oracle |
|---|---|---|
| TC-CPN-001 | Mã hợp lệ, tài khoản chưa dùng, tiền hàng 800.000 đồng, không có mã khác. | Mã được áp dụng; giảm 80.000 đồng; tổng trước phí và thuế là 720.000 đồng. |
| TC-CPN-002 | Điều kiện hợp lệ, tiền hàng 2.000.000 đồng. | Mức giảm bị giới hạn ở 150.000 đồng; tổng trước phí và thuế là 1.850.000 đồng. |
| TC-CPN-003 | Tiền hàng 499.999 đồng. | Từ chối vì chưa đạt ngưỡng tối thiểu; dữ liệu đơn không ghi nhận mã đã sử dụng. |
| TC-CPN-004 | Tiền hàng đúng 500.000 đồng. | Đủ điều kiện ngưỡng; mức giảm theo công thức là 50.000 đồng nếu các điều kiện còn lại đều đạt. |
| TC-CPN-005 | Mã đã hết hạn. | Từ chối theo mã lỗi hoặc thông báo được quy định; không ghi nhận sử dụng mã. |
| TC-CPN-006 | Tài khoản đã sử dụng mã một lần. | Từ chối theo quy tắc một lần; không tạo lần sử dụng thứ hai. |
| TC-CPN-007 | Gửi lại yêu cầu áp dụng mã với cùng khóa idempotency. | Không tạo tác động sử dụng mã hoặc giảm tiền trùng theo hợp đồng chống lặp. |

### 6.4. Những điểm phải làm rõ trước khi tự động hóa

Ví dụ trên vẫn cần các thông tin cụ thể để thành oracle hoàn chỉnh:

- Ngưỡng 500.000 đồng được tính trước hay sau khi trừ ưu đãi khác?
- Tiền hàng có bao gồm sản phẩm không được khuyến mãi không?
- Mức giảm được làm tròn theo đơn vị nào?
- Nếu nhiều điều kiện cùng không đạt, thông báo lỗi nào được ưu tiên?
- Mã được đánh dấu đã sử dụng tại thời điểm tạo đơn hay sau khi thanh toán?
- Nếu thanh toán thất bại hoặc đơn bị hủy, mã có được hoàn lại không?

Các câu hỏi này ảnh hưởng trực tiếp đến expected result. Cần có quyết định nghiệp vụ trước khi dùng chúng làm tiêu chí pass/fail.

## 7. Oracle cho các loại kết quả khác nhau

### 7.1. Giá trị và phép tính số học

Dùng công thức được phê duyệt, phép tính độc lập hoặc bộ dữ liệu chuẩn. Cần xác định:

- Đơn vị đo và độ chính xác.
- Kiểu số và nguy cơ tràn.
- Quy tắc làm tròn.
- Thứ tự phép tính.
- Giá trị biên và giá trị đặc biệt.
- Sai số cho phép nếu có.

Đối với tiền tệ, nên xác định rõ cách xử lý số lẻ theo chính sách. So sánh số thực bằng dấu bằng tuyệt đối có thể không phù hợp với phép tính dấu phẩy động; tuy nhiên, không được tự chuyển sang so sánh gần đúng nếu nghiệp vụ yêu cầu số tiền chính xác theo đơn vị nhỏ nhất.

### 7.2. Cấu trúc và nội dung dữ liệu

Dùng schema, hợp đồng hoặc bộ dữ liệu chuẩn để kiểm tra:

- Trường bắt buộc và tùy chọn.
- Kiểu dữ liệu.
- Ràng buộc quan hệ.
- Giá trị enum.
- Dữ liệu không được xuất hiện.
- Tính toàn vẹn và duy nhất.

Khi so sánh JSON hoặc cấu trúc tương tự, cần xác định trường nào quan trọng, trường nào được phép thay đổi như timestamp hoặc mã định danh sinh tự động. Không loại bỏ các trường quan trọng chỉ để phép so sánh dễ đạt.

### 7.3. Trạng thái và quy trình

Dùng mô hình trạng thái hoặc bảng quyết định. Kiểm tra trạng thái ban đầu, sự kiện, điều kiện bảo vệ, trạng thái tiếp theo và các chuyển tiếp bị từ chối.

Ví dụ, đơn đã hủy không được chuyển thẳng sang đã giao nếu không có một quy tắc chuyển tiếp được phê duyệt. Oracle cần kiểm tra cả trạng thái mới và tác động dữ liệu đi kèm.

### 7.4. Hành vi phi chức năng

Oracle cho hiệu năng, bảo mật, khả dụng hoặc khả năng tiếp cận thường là tiêu chuẩn, ngưỡng hoặc tập tiêu chí.

Ví dụ:

- Hiệu năng: thời gian phản hồi ở phân vị đã quy định dưới tải xác định.
- Bảo mật: người dùng không có quyền không thể đọc hoặc thay đổi dữ liệu của người khác.
- Khả năng tiếp cận: giao diện đáp ứng tiêu chí tương ứng của tiêu chuẩn được chọn.
- Độ tin cậy: hệ thống phục hồi trong giới hạn thời gian và không mất dữ liệu đã xác nhận.

Cần ghi rõ môi trường, dữ liệu, tải, công cụ đo và phương pháp tính. Một ngưỡng không có điều kiện đo rõ ràng sẽ tạo ra kết quả khó tái lập.

### 7.5. Đầu ra bất đồng bộ

Với xử lý bất đồng bộ, oracle cần xác định nhiều mốc:

1. Phản hồi tiếp nhận yêu cầu.
2. Trạng thái trung gian được phép.
3. Sự kiện hoặc điều kiện hoàn tất.
4. Thời hạn hoàn tất.
5. Hành vi khi timeout hoặc không có sự kiện.
6. Kết quả khi thông điệp bị gửi lặp.

Không kiểm tra trạng thái cuối ngay sau phản hồi tiếp nhận nếu hợp đồng cho phép xử lý nền. Cũng không chờ vô hạn; cần có timeout kiểm thử dựa trên thời hạn đã được xác nhận.

### 7.6. Đầu ra ngẫu nhiên hoặc xác suất

Với đầu ra không cố định, oracle có thể dùng:

- Bộ dữ liệu gán nhãn và chỉ số đánh giá.
- Phân phối hoặc khoảng giá trị được chấp nhận.
- Tính nhất quán qua nhiều lần chạy.
- Quan hệ metamorphic.
- Giới hạn về tỷ lệ lỗi hoặc tỷ lệ kết quả không chắc chắn.

Cần xác định seed, cấu hình, phiên bản mô hình và điều kiện chạy khi có thể. Nếu đầu ra thay đổi hợp lệ theo seed, không nên so sánh chuỗi đầu ra chính xác giữa hai lần chạy khác seed.

## 8. Xử lý oracle chưa đầy đủ hoặc không đáng tin cậy

Không phải lúc nào cũng có thể xác định expected result đầy đủ. Khi đó, cần thể hiện mức độ chắc chắn thay vì che giấu khoảng trống.

### 8.1. Phân loại trạng thái oracle

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Đã xác nhận | Nguồn có thẩm quyền, đủ chi tiết và đúng phiên bản. | Dùng làm oracle cho pass/fail. |
| Có căn cứ nhưng còn giới hạn | Oracle xác định được một phần kết quả hoặc chỉ áp dụng trong phạm vi cụ thể. | Ghi rõ thuộc tính được kiểm tra và phần chưa xác định. |
| Chờ xác nhận | Nguồn mơ hồ hoặc các bên chưa thống nhất. | Tạo câu hỏi làm rõ; chưa kết luận pass/fail theo điểm còn tranh chấp. |
| Không có oracle trực tiếp | Chưa biết chính xác đầu ra nhưng có thể kiểm tra thuộc tính hoặc quan hệ. | Dùng bất biến, metamorphic hoặc oracle thống kê nếu có căn cứ. |
| Không đáng tin cậy / hết hiệu lực | Nguồn lỗi, cũ, không rõ nguồn gốc hoặc không áp dụng đúng phiên bản. | Tạm ngừng sử dụng, xác minh hoặc thay nguồn. |

### 8.2. Không tự tạo expected result cho yêu cầu mơ hồ

Nếu yêu cầu nói “hệ thống nên chọn phương án tốt nhất” nhưng không định nghĩa “tốt nhất”, nhóm không thể tự chọn một phương án làm chuẩn. Cần hỏi người có thẩm quyền về mục tiêu, tiêu chí và cách xử lý trường hợp hòa.

Trong thời gian chờ, có thể kiểm tra các thuộc tính đã rõ như dữ liệu không bị mất, quyền truy cập được bảo vệ hoặc thời gian xử lý không vượt ngưỡng đã xác nhận. Phải tách những kiểm tra có oracle rõ khỏi những điểm đang chờ quyết định.

### 8.3. Không dùng chính kết quả hệ thống làm nguồn chuẩn duy nhất

Một cách làm không an toàn là chạy phiên bản đang kiểm thử, lưu kết quả làm expected result rồi chạy lại và so sánh. Nếu kết quả ban đầu đã sai, lỗi sẽ được đóng dấu thành chuẩn.

Cách tiếp cận này chỉ phù hợp khi có cơ chế phê duyệt và xác minh kết quả chuẩn độc lập, ví dụ golden master được chuyên gia xác nhận. Cần phân biệt việc lưu đầu ra để so sánh hồi quy với việc chứng minh đầu ra đó đúng.

### 8.4. Dùng oracle từng phần

Nếu chưa biết toàn bộ kết quả, vẫn có thể kiểm tra một số thuộc tính đã được xác nhận. Ví dụ, hệ thống gợi ý chưa có danh sách kết quả chính xác, nhưng có thể kiểm tra:

- Không trả về sản phẩm đã bị gỡ khỏi danh mục.
- Không hiển thị sản phẩm mà người dùng không có quyền xem.
- Kết quả có cấu trúc hợp lệ.
- Không có phần tử trùng nếu hợp đồng yêu cầu duy nhất.

Ghi rõ oracle chỉ xác minh các thuộc tính đó, không kết luận toàn bộ chất lượng gợi ý đã đạt.

## 9. Quản lý oracle và khả năng truy vết

Oracle cần được quản lý như một phần của tài sản kiểm thử. Khi quy tắc thay đổi, expected result và test case liên quan cũng cần được rà soát.

### 9.1. Thông tin cần ghi nhận

| Trường | Nội dung |
|---|---|
| Oracle ID | Mã duy nhất, ví dụ ORA-CPN-01. |
| Mô tả | Thuộc tính hoặc kết quả mà oracle xác định. |
| Nguồn | Requirement ID, rule ID, tài liệu, tiêu chuẩn, dữ liệu hoặc chuyên gia. |
| Phiên bản | Phiên bản và ngày hiệu lực của nguồn. |
| Phạm vi | Chức năng, dữ liệu, trạng thái và môi trường áp dụng. |
| Phương pháp | Tra cứu, tính toán, so sánh, kiểm tra thuộc tính hoặc thống kê. |
| Điều kiện áp dụng | Tiền điều kiện, cấu hình, đơn vị, thời gian hoặc seed. |
| Cách so sánh | Bằng tuyệt đối, cấu trúc, tập hợp, ngưỡng, tolerance hoặc quan hệ. |
| Chủ sở hữu | Vai trò chịu trách nhiệm xác nhận và duy trì oracle. |
| Trạng thái | Đã xác nhận, chờ xác nhận, hết hiệu lực hoặc thay thế. |
| Test case liên quan | Danh sách test case sử dụng oracle. |

### 9.2. Ma trận truy vết

Ví dụ:

| Yêu cầu / quy tắc | Oracle | Expected result / thuộc tính | Test case |
|---|---|---|---|
| REQ-CPN-01: Đơn đạt ngưỡng mới được áp dụng mã | ORA-CPN-01: quy tắc ngưỡng | Dưới ngưỡng từ chối; đúng ngưỡng đủ điều kiện nếu các điều kiện khác đạt | TC-CPN-003, TC-CPN-004 |
| REQ-CPN-02: Giảm 10%, tối đa 150.000 đồng | ORA-CPN-02: công thức đã phê duyệt | Giá trị giảm theo công thức và mức trần | TC-CPN-001, TC-CPN-002 |
| REQ-CPN-03: Mã chỉ dùng một lần | ORA-CPN-03: quy tắc sử dụng một lần và bất biến | Không ghi nhận lần sử dụng thứ hai | TC-CPN-006, TC-CPN-007 |
| API-CPN-01: Đầu vào không hợp lệ | ORA-API-01: hợp đồng lỗi API | Mã phản hồi, cấu trúc lỗi và dữ liệu không bị thay đổi trái hợp đồng | TC-CPN-005 |

Ma trận này giúp xác định:

- Yêu cầu nào chưa có oracle.
- Oracle nào không còn được test case sử dụng.
- Test case nào dựa trên nguồn đã hết hiệu lực.
- Thay đổi một quy tắc sẽ ảnh hưởng đến expected result nào.
- Những thuộc tính nào mới chỉ được kiểm tra một phần.

### 9.3. Quản lý thay đổi

Khi yêu cầu, công thức hoặc tiêu chuẩn thay đổi:

1. Ghi nhận nguồn và phiên bản mới.
2. So sánh nội dung thay đổi với oracle hiện tại.
3. Xác định test case và expected result chịu ảnh hưởng.
4. Cập nhật dữ liệu và phép tính chuẩn.
5. Rà soát tính độc lập của chương trình tham chiếu.
6. Chạy lại các test liên quan và lưu bằng chứng.
7. Đánh dấu oracle cũ hết hiệu lực hoặc được thay thế.

Không ghi đè lịch sử nguồn chuẩn nếu cần truy vết kết quả của các phiên bản sản phẩm trước đó.

## 10. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Tự suy diễn expected result từ mô tả mơ hồ. | Test có thể áp đặt hành vi chưa được phê duyệt. | Làm rõ yêu cầu hoặc ghi nhận oracle đang chờ xác nhận. |
| Dùng kết quả của hệ thống làm chuẩn duy nhất. | Lỗi hiện tại có thể trở thành expected result. | Xác minh kết quả chuẩn bằng nguồn độc lập và có phê duyệt. |
| Dùng tài liệu sai phiên bản. | Test đánh giá theo quy tắc đã hết hiệu lực. | Ghi phiên bản, ngày hiệu lực và phạm vi áp dụng. |
| Chỉ kiểm tra mã phản hồi. | Bỏ sót dữ liệu hoặc tác động phụ sai. | Kiểm tra cả trạng thái, bản ghi, sự kiện và bất biến cần thiết. |
| So sánh chính xác đầu ra ngẫu nhiên. | Test chập chờn dù hệ thống có thể hoạt động đúng. | Dùng oracle thống kê, thuộc tính hoặc quan hệ phù hợp. |
| Tự đặt tolerance. | Có thể che giấu sai lệch thực tế. | Lấy sai số cho phép từ yêu cầu hoặc tiêu chuẩn có thẩm quyền. |
| Dùng golden dataset không được duy trì. | Kết quả chuẩn có thể cũ, thiên lệch hoặc sai. | Quản lý nguồn gốc, phiên bản và người xác nhận dữ liệu. |
| Bỏ qua trạng thái bất đồng bộ. | Kết luận sai do kiểm tra quá sớm hoặc chờ vô hạn. | Xác định trạng thái trung gian, thời hạn và kết quả cuối. |
| Không ghi nguồn oracle. | Không giải thích được vì sao expected result đúng. | Gắn Oracle ID, nguồn, phiên bản và chủ sở hữu. |
| Coi oracle từng phần là kiểm tra toàn bộ. | Đánh giá quá mức độ bao phủ. | Nêu rõ thuộc tính đã xác minh và phần chưa được kiểm tra. |

## 11. Danh sách rà soát trước khi thực thi test

Trước khi dùng expected result để kết luận pass/fail, hãy xác nhận:

- [ ] Oracle có nguồn và chủ sở hữu rõ ràng.
- [ ] Nguồn đang ở phiên bản có hiệu lực và đúng phạm vi.
- [ ] Expected result được suy ra từ oracle, không phải từ phỏng đoán.
- [ ] Đầu vào, trạng thái ban đầu và điều kiện áp dụng được ghi cụ thể.
- [ ] Đã xác định nơi quan sát kết quả và nguồn dữ liệu có thẩm quyền.
- [ ] Cách so sánh phù hợp với kiểu kết quả và quy tắc chính xác.
- [ ] Tolerance hoặc ngưỡng có căn cứ và được xác nhận.
- [ ] Đã kiểm tra tác động phụ, trạng thái và dữ liệu khi cần.
- [ ] Với xử lý bất đồng bộ, đã xác định mốc và thời hạn hoàn tất.
- [ ] Với đầu ra không xác định, đã chọn thuộc tính hoặc oracle thống kê phù hợp.
- [ ] Mọi mâu thuẫn hoặc điểm chưa rõ được ghi nhận, không tự suy diễn.
- [ ] Oracle và test case có liên kết truy vết.
- [ ] Bằng chứng đủ để người khác tái hiện và kiểm tra kết luận.

## Kết luận

Oracle kiểm thử là căn cứ xác định kết quả hoặc hành vi có đúng hay không. Nguồn oracle có thể là yêu cầu đã phê duyệt, quy tắc nghiệp vụ, hợp đồng kỹ thuật, mô hình hành vi, chuyên gia, dữ liệu chuẩn, chương trình tham chiếu, tiêu chuẩn, bất biến hoặc quan hệ metamorphic. Mỗi nguồn có phạm vi và giới hạn riêng; cần đánh giá tính có thẩm quyền, độc lập, chính xác, cập nhật và tái lập trước khi sử dụng.

Khi expected result được suy ra từ oracle có nguồn gốc rõ ràng, điều kiện áp dụng cụ thể và cách so sánh phù hợp, kết luận kiểm thử trở nên đáng tin cậy và có thể truy vết. Nếu oracle chưa đầy đủ hoặc các nguồn mâu thuẫn, cần làm rõ và ghi nhận trạng thái thay vì biến một giả định thành tiêu chí pass/fail.

