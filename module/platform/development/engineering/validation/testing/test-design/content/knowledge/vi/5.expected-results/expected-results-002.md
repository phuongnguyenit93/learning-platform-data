# Dùng đặc tả, quy tắc nghiệp vụ hoặc bất biến làm oracle

## Mục tiêu

Một test case chỉ có thể kết luận đạt hay không đạt khi người kiểm thử biết kết quả nào là đúng. Kết quả mong đợi đó cần có căn cứ: một điều khoản trong đặc tả, một quy tắc nghiệp vụ đã được phê duyệt, một hợp đồng tích hợp hoặc một bất biến mà hệ thống phải luôn duy trì. Căn cứ dùng để xác định kết quả đúng được gọi là *test oracle*.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, oracle giúp chuyển yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kỳ vọng và khả năng truy vết rõ ràng. Nó trả lời câu hỏi: với điều kiện ban đầu và hành động đã xác định, hệ thống phải trả gì, thay đổi trạng thái nào, tạo tác động nào và phải giữ nguyên điều gì? Nếu không có oracle đủ rõ, kết quả kiểm thử dễ phụ thuộc vào suy đoán của người viết test hoặc vào chính cách cài đặt đang được kiểm tra.

Bài học này trình bày cách chọn nguồn oracle, suy ra expected result, sử dụng bất biến để kiểm tra các trạng thái và quan hệ dữ liệu, xử lý kết quả không xác định hoàn toàn, và quản lý những điểm chưa được đặc tả.

## 1. Test oracle là gì?

Test oracle là nguồn thông tin hoặc cơ chế quyết định kết quả quan sát được có phù hợp với hành vi được yêu cầu hay không. Oracle có thể là một quy tắc đơn giản như “tổng số lượng không được âm”, một công thức tính phí, một bảng quyết định, một hợp đồng API hoặc một mô hình tham chiếu độc lập.

Ví dụ, một hệ thống đặt chỗ nhận yêu cầu giữ một chỗ còn trống. Test case cần xác định ít nhất:

- **Đầu vào:** mã chỗ, người yêu cầu, thời điểm và thông tin cần thiết.
- **Điều kiện trước:** chỗ đang ở trạng thái còn trống và người dùng có quyền đặt.
- **Hành động:** gửi yêu cầu giữ chỗ.
- **Kết quả mong đợi:** yêu cầu được chấp nhận, chỗ chuyển sang trạng thái đã giữ và trả về mã xác nhận theo đặc tả.
- **Điều phải giữ:** cùng một chỗ không được đồng thời cấp cho hai yêu cầu nếu quy tắc nghiệp vụ bảo đảm tính duy nhất.

Đặc tả có thể cung cấp phản hồi và trạng thái mong đợi; quy tắc nghiệp vụ xác định ai được đặt và khi nào; bất biến xác định quan hệ phải luôn đúng giữa trạng thái và dữ liệu. Ba loại căn cứ này có thể bổ sung cho nhau.

### 1.1. Vì sao không thể chỉ nhìn kết quả hiện tại để quyết định đúng sai?

Nếu hệ thống hiển thị “Đặt chỗ thành công”, điều đó chưa chứng minh chỗ đã được giữ đúng, dữ liệu đã được lưu hoặc một yêu cầu khác không chiếm cùng chỗ. Nếu một phép tính trả về cùng con số với lần chạy trước, điều đó cũng chưa chứng minh công thức đúng.

Kết quả thực tế là thứ cần kiểm tra. Oracle là căn cứ độc lập dùng để xác định kết quả nào phải xảy ra. Không nên lấy chính kết quả của hệ thống đang kiểm thử làm đáp án chuẩn rồi kết luận hệ thống đúng vì nó khớp với chính nó.

### 1.2. Oracle và expected result có quan hệ thế nào?

- **Oracle:** nguồn hoặc quy tắc dùng để xác định tính đúng đắn.
- **Expected result:** kết quả cụ thể được suy ra từ oracle cho một test case.
- **Actual result:** kết quả thực tế thu được khi thực thi.
- **Verdict:** kết luận khi so sánh actual result với expected result theo tiêu chí đã định.

Ví dụ: quy tắc nguồn nói rằng đơn hàng được miễn phí giao hàng khi địa chỉ thuộc phạm vi áp dụng và giá trị hàng đủ điều kiện đạt ngưỡng. Với dữ liệu của test case là địa chỉ nội địa và giá trị hàng đúng bằng ngưỡng, expected result là mã được chấp nhận và phí giao hàng bằng 0, với điều kiện các điều kiện còn lại cũng đạt.

## 2. Chọn nguồn oracle phù hợp

Không phải nguồn nào có thông tin cũng có thẩm quyền như nhau. Trước khi viết kỳ vọng, xác định nguồn nào được phê duyệt, áp dụng cho phiên bản nào và ai có quyền giải quyết mâu thuẫn.

### 2.1. Đặc tả và acceptance criteria

Đặc tả chức năng, user story, acceptance criteria và thiết kế đã được phê duyệt thường mô tả hành vi hệ thống phải cung cấp. Chúng phù hợp để xác định:

- Điều kiện trước và đầu vào hợp lệ.
- Hành động được hỗ trợ.
- Kết quả, thông báo và trạng thái sau thao tác.
- Nhánh thành công, từ chối và ngoại lệ.
- Giới hạn hiệu năng hoặc thời gian phản hồi nếu được quy định.

Khi dùng đặc tả, ghi mã yêu cầu, phiên bản, trạng thái phê duyệt và điều khoản liên quan. Nếu tài liệu có nhiều phiên bản, không chọn bản mới nhất chỉ dựa vào ngày sửa; cần xác nhận phiên bản đang áp dụng cho phạm vi kiểm thử.

### 2.2. Quy tắc nghiệp vụ

Quy tắc nghiệp vụ xác định điều kiện và cách ra quyết định trong hoạt động của sản phẩm. Ví dụ:

- Chỉ khách hàng thuộc nhóm nhất định được sử dụng ưu đãi.
- Một đơn hàng chỉ được xác nhận khi tồn kho khả dụng đủ số lượng.
- Yêu cầu hoàn tiền chỉ được chấp nhận trong thời hạn đã quy định.
- Người dùng chỉ xem được hồ sơ trong phạm vi quyền được cấp.

Quy tắc có thể nằm trong tài liệu chính sách, bảng quyết định, cấu hình được phê duyệt hoặc quy trình vận hành. Cần phân biệt quy tắc nghiệp vụ đã xác nhận với cách triển khai hiện tại. Một cấu hình đang chạy có thể sai hoặc đã lỗi thời; nó không tự động trở thành oracle.

### 2.3. Bất biến (invariant)

Bất biến là điều kiện phải luôn đúng trong phạm vi và trạng thái được xác định. Nó mô tả một thuộc tính mà hệ thống phải duy trì qua nhiều thao tác, thay vì chỉ kiểm tra một phản hồi đơn lẻ.

Ví dụ:

- Số dư không được âm nếu sản phẩm không cho phép thấu chi.
- Một mã đặt chỗ đang hoạt động chỉ thuộc về một chỗ tại một thời điểm.
- Tổng số lượng đã phân bổ không vượt quá số lượng khả dụng.
- Mỗi giao dịch thanh toán thành công phải có mã giao dịch duy nhất.
- Người dùng không thể đọc dữ liệu nằm ngoài phạm vi quyền của mình.
- Một yêu cầu có cùng khóa idempotency không tạo thêm tác động nghiệp vụ ngoài quy tắc đã công bố.

Bất biến đặc biệt hữu ích khi có nhiều đường đi dẫn đến cùng một trạng thái, khi hệ thống xử lý bất đồng bộ hoặc khi khó liệt kê toàn bộ kết quả chính xác. Tuy nhiên, bất biến phải có căn cứ trong yêu cầu, mô hình dữ liệu hoặc quy tắc đã được phê duyệt. Không tự đặt ra điều kiện “luôn đúng” chỉ vì nó có vẻ hợp lý về kỹ thuật.

### 2.4. Hợp đồng API và hợp đồng tích hợp

Hợp đồng giữa các thành phần mô tả cấu trúc yêu cầu, phản hồi, mã lỗi, kiểu dữ liệu, giới hạn và cách xử lý. Hợp đồng là oracle phù hợp để kiểm tra:

- Trường bắt buộc, tùy chọn và giá trị mặc định.
- Định dạng, kiểu, đơn vị và giới hạn dữ liệu.
- Mã trạng thái và cấu trúc phản hồi.
- Hành vi khi thiếu trường, có trường mở rộng hoặc nhận dữ liệu không hợp lệ.
- Timeout, giới hạn tần suất, thử lại và khóa idempotency nếu được quy định.

Hợp đồng kỹ thuật cần nhất quán với quy tắc nghiệp vụ. Nếu API trả `200` nhưng nội dung thể hiện giao dịch bị từ chối, không nên kết luận nghiệp vụ thành công chỉ từ mã HTTP. Cần kiểm tra cả lớp giao thức và ý nghĩa nghiệp vụ của phản hồi.

### 2.5. Chuẩn, chính sách và yêu cầu bên ngoài

Một số hành vi chịu ràng buộc bởi tiêu chuẩn, quy định, hợp đồng khách hàng hoặc chính sách bảo mật. Các nguồn này có thể đặt ra điều kiện bắt buộc về quyền, lưu giữ dữ liệu, kiểm toán, định dạng hoặc thời gian xử lý.

Chỉ dùng tài liệu đúng phạm vi áp dụng và phiên bản có hiệu lực. Nếu cần diễn giải yêu cầu pháp lý hoặc chính sách chuyên môn, chuyển câu hỏi cho người có thẩm quyền; không tự biến một cách hiểu chưa xác nhận thành expected result.

### 2.6. Dữ liệu chuẩn và mô hình tham chiếu

Với dữ liệu tra cứu, bảng giá, mã vùng, lịch làm việc hoặc kết quả tính toán, một tập dữ liệu chuẩn được phê duyệt có thể làm oracle. Mô hình tham chiếu độc lập cũng có thể tính kết quả từ cùng quy tắc để so sánh.

Khi dùng dữ liệu chuẩn, ghi phiên bản, thời điểm hiệu lực, nguồn và cách nạp dữ liệu. Khi dùng mô hình tham chiếu, bảo đảm mô hình không sao chép nguyên lỗi hoặc thuật toán của hệ thống đang kiểm thử. Một bảng kết quả được xuất từ chính hệ thống rồi dùng để kiểm tra lại hệ thống không tạo ra bằng chứng độc lập.

### 2.7. Thứ tự xử lý khi nguồn mâu thuẫn

Nguồn có thể không nhất quán: acceptance criteria nói một điều, bảng cấu hình nói điều khác; tài liệu API cũ khác với hợp đồng mới; quy tắc nghiệp vụ và giao diện mô tả khác nhau.

Khi gặp mâu thuẫn:

1. Ghi chính xác hai nguồn, phiên bản và điều khoản xung đột.
2. Xác định phạm vi áp dụng và trạng thái phê duyệt của từng nguồn.
3. Tìm chủ sở hữu yêu cầu hoặc người có quyền quyết định để xác nhận nguồn có thẩm quyền.
4. Ghi quyết định, ngày xác nhận và ảnh hưởng đến test case.
5. Chỉ chốt expected result sau khi có căn cứ đủ rõ.

Không mặc định giao diện đang chạy là đúng hơn tài liệu, hoặc tài liệu cũ luôn có hiệu lực vì được viết chính thức. Nếu chưa giải quyết được mâu thuẫn, đánh dấu test condition bị chặn hoặc kỳ vọng tạm thời theo quy trình dự án.

## 3. Chuyển oracle thành expected result

Một nguồn oracle thường mô tả quy tắc ở mức tổng quát. Người thiết kế kiểm thử phải áp dụng quy tắc đó vào dữ liệu cụ thể và xác định điều gì có thể quan sát được.

### Bước 1: Chốt phạm vi và trạng thái ban đầu

Xác định đối tượng được kiểm tra, vai trò người dùng, phiên bản chức năng và trạng thái ban đầu của dữ liệu. Với thao tác cập nhật, cần biết giá trị trước thao tác để có thể xác định thay đổi đúng hay sai.

### Bước 2: Xác định oracle và quy tắc áp dụng

Ghi mã tài liệu hoặc mã quy tắc, phiên bản, điều kiện hiệu lực và các điều kiện phụ thuộc. Nếu nhiều quy tắc cùng áp dụng, xác định thứ tự ưu tiên hoặc quy tắc xử lý xung đột đã được phê duyệt.

### Bước 3: Tính hoặc suy ra kết quả từ đầu vào

Áp dụng công thức, bảng quyết định, mô hình trạng thái hoặc bất biến cho dữ liệu cụ thể. Với phép tính, ghi rõ đơn vị, độ chính xác, cách làm tròn và thứ tự áp dụng. Với quyền truy cập, xác định chủ sở hữu, vai trò và phạm vi bản ghi. Với chuyển trạng thái, xác định trạng thái trước, sự kiện và điều kiện cho phép chuyển.

### Bước 4: Xác định điểm quan sát

Expected result cần chỉ ra nơi có thể kiểm chứng:

- Phản hồi giao diện hoặc API.
- Trạng thái đối tượng nghiệp vụ.
- Dữ liệu được tạo, cập nhật hoặc giữ nguyên.
- Lời gọi dependency hoặc thông điệp được phát ra.
- Log, mã tương quan hoặc sự kiện cần thiết để truy vết.
- Thời điểm hoàn tất hoặc điều kiện hội tụ nếu xử lý bất đồng bộ.

Không chỉ ghi “thành công” hoặc “thất bại”. Nêu trường dữ liệu, trạng thái, mã kết quả hoặc quan hệ cần xác minh.

### Bước 5: Ghi cả điều phải xảy ra và điều không được xảy ra

Một kỳ vọng đầy đủ thường có hai phía:

- **Khẳng định dương:** điều gì phải xuất hiện hoặc thay đổi.
- **Khẳng định âm:** điều gì phải không xảy ra hoặc phải giữ nguyên.

Ví dụ, khi người dùng không có quyền hủy đơn, hệ thống phải từ chối thao tác và trạng thái đơn phải giữ nguyên; không được tạo sự kiện hủy hoặc gửi thông báo hủy. Khẳng định âm giúp phát hiện tác động phụ ngoài ý muốn.

### Bước 6: Gắn liên kết truy vết

Liên kết expected result với tiêu chí, quy tắc hoặc bất biến nguồn. Khi nguồn thay đổi, nhóm có thể xác định test case nào cần cập nhật và lý do. Tránh chỉ ghi tên tài liệu chung chung; nên có ID, phiên bản hoặc điều khoản cụ thể.

## 4. Các dạng oracle và cách dùng

### 4.1. Oracle dựa trên đặc tả

Oracle dựa trên đặc tả dùng hành vi được mô tả rõ để xác định kết quả. Đây là lựa chọn trực tiếp khi yêu cầu nêu cụ thể đầu vào, điều kiện và kết quả.

Ví dụ: “Nếu số lượng yêu cầu lớn hơn số lượng khả dụng, hệ thống từ chối xác nhận và không thay đổi số lượng đã phân bổ.” Test case có thể chuẩn bị số lượng khả dụng là 5, yêu cầu 6, rồi xác minh phản hồi từ chối và dữ liệu phân bổ không đổi.

### 4.2. Oracle dựa trên quy tắc nghiệp vụ

Oracle dựa trên quy tắc dùng điều kiện hoặc công thức nghiệp vụ để suy ra kết quả. Ví dụ: phí dịch vụ bằng một tỷ lệ phần trăm của giá trị đủ điều kiện, có mức tối thiểu và tối đa. Expected result cần tính từ các quy tắc và dữ liệu đã xác nhận, không lấy con số hiển thị của hệ thống làm đáp án.

Khi có nhiều điều kiện, bảng quyết định giúp xác định nhánh tương ứng. Khi có ngưỡng, phân lớp tương đương và giá trị biên giúp chọn dữ liệu. Khi hành vi phụ thuộc trạng thái, mô hình chuyển trạng thái xác định các kết quả được phép.

### 4.3. Oracle dựa trên bất biến

Oracle dựa trên bất biến xác minh một thuộc tính phải đúng trước và sau thao tác hoặc trong toàn bộ trạng thái hợp lệ.

Ví dụ với kho hàng:

\[
 Q_{\text{available}} = Q_{\text{on hand}} - Q_{\text{reserved}}
\]

Giả sử quy tắc sản phẩm định nghĩa số lượng khả dụng bằng số lượng tồn thực tế trừ số lượng đang giữ. Khi giữ thêm 2 đơn vị, nếu số lượng tồn là 10 và số lượng đang giữ trước đó là 3, expected result là số lượng đang giữ thành 5 và số lượng khả dụng còn 5. Ngoài kiểm tra hai giá trị, cần xác minh tổng quan hệ vẫn đúng sau thao tác.

Một số bất biến thường gặp:

| Lĩnh vực | Bất biến minh họa | Điều cần kiểm tra |
|---|---|---|
| Kho hàng | Số lượng khả dụng không âm và không vượt số lượng tồn | Giữ, giải phóng và xác nhận đơn |
| Tài chính | Tổng ghi nợ và ghi có cân bằng trong sổ kép theo quy tắc | Tạo, hủy và đảo giao dịch |
| Đặt chỗ | Một tài nguyên không có hai đặt chỗ đang hoạt động chồng lấn nếu quy tắc cấm | Đặt đồng thời và thay đổi lịch |
| Định danh | Bản ghi chỉ được truy cập trong phạm vi quyền | Đọc, sửa, xuất và truy cập qua API |
| Dữ liệu quan hệ | Bản ghi tham chiếu phải trỏ đến đối tượng hợp lệ theo ràng buộc | Tạo, xóa và cập nhật liên kết |
| Giao dịch | Một mã giao dịch duy nhất ánh xạ đến một kết quả nghiệp vụ theo hợp đồng | Thử lại và xử lý thông điệp lặp |

Các bất biến phải được diễn đạt cùng phạm vi, thời điểm và ngoại lệ. Ví dụ, số lượng khả dụng có thể tạm thời âm trong một hệ thống cho phép backorder; khi đó “không âm” không phải bất biến đúng cho mọi trạng thái.

### 4.4. Oracle dựa trên mô hình tham chiếu

Một mô hình tham chiếu là cách tính hoặc mô phỏng độc lập, đơn giản hơn hệ thống thực tế nhưng dựa trên cùng đặc tả đã phê duyệt. Nó hữu ích khi kết quả có nhiều tổ hợp hoặc khó tính thủ công.

Ví dụ, nhóm có thể xây dựng bảng tính độc lập để tính phí theo bậc, sau đó so sánh kết quả của API với bảng tính. Cần kiểm tra công thức trong bảng tính bằng các ví dụ đã xác minh và lưu phiên bản của nó. Nếu bảng tính được tạo bằng cách sao chép logic từ mã nguồn đang kiểm thử, lỗi có thể bị lặp lại ở cả hai phía.

### 4.5. Oracle so sánh và differential testing

Differential testing so sánh kết quả của hai hoặc nhiều triển khai được kỳ vọng tương đương trên cùng đầu vào. Ví dụ, một bộ phân tích dữ liệu mới và phiên bản đã được phê duyệt cùng xử lý một tập đầu vào.

Khác biệt là tín hiệu cần điều tra, không tự động chứng minh triển khai mới sai. Cần xác nhận hai phiên bản có cùng phạm vi, cấu hình, dữ liệu và quy tắc hay không. Nếu phiên bản tham chiếu đã lỗi thời, kết quả so sánh không thể dùng làm oracle cuối cùng.

### 4.6. Oracle dựa trên quan hệ (metamorphic testing)

Khi khó biết chính xác kết quả của một đầu vào, có thể kiểm tra quan hệ giữa kết quả của nhiều đầu vào có liên hệ. Quan hệ đó được gọi là *metamorphic relation*.

Ví dụ:

- Nếu tăng số lượng đặt giữ trong khi tồn kho và các điều kiện khác không đổi, số lượng khả dụng không được tăng.
- Nếu sắp xếp lại thứ tự các phần tử đầu vào mà nghiệp vụ không phụ thuộc thứ tự, kết quả tập hợp phải tương đương.
- Nếu gửi lại cùng yêu cầu với cùng khóa idempotency trong phạm vi hiệu lực, số tác động nghiệp vụ không tăng theo quy tắc đã công bố.
- Nếu người dùng bị giảm quyền, tập dữ liệu họ có thể truy cập không được mở rộng.

Quan hệ cần được suy ra từ quy tắc sản phẩm. Ví dụ “tăng số lượng thì tổng giá luôn tăng” có thể sai nếu hệ thống có chiết khấu theo bậc. Hãy nêu điều kiện giữ nguyên và ngoại lệ trước khi dùng quan hệ để kết luận.

## 5. Viết bất biến thành điều kiện kiểm tra cụ thể

Một bất biến cần đủ chính xác để có thể kiểm tra bằng dữ liệu. Có thể dùng cấu trúc:

> Trong phạm vi [đối tượng và điều kiện], tại [thời điểm hoặc trạng thái], quan hệ [điều kiện] phải luôn đúng.

Ví dụ:

- Trong một kho không cho phép vượt tồn, tại mọi thời điểm sau khi thao tác hoàn tất, số lượng đã giữ không được lớn hơn số lượng tồn thực tế.
- Với một đơn hàng đã thanh toán, tổng số tiền được ghi nhận trong giao dịch phải khớp số tiền phải thu theo phiên bản đơn hàng đã xác nhận.
- Với một người dùng không có quyền xem hồ sơ, mọi kênh truy cập được hỗ trợ đều phải từ chối và không tiết lộ trường dữ liệu được bảo vệ.

### 5.1. Kiểm tra bất biến trước và sau thao tác

Ghi trạng thái ban đầu, thực hiện thao tác, đọc trạng thái sau và tính lại quan hệ. Với ví dụ kho hàng:

| Đại lượng | Trước thao tác | Thao tác | Sau thao tác kỳ vọng |
|---|---:|---|---:|
| Tồn thực tế | 10 | Không thay đổi | 10 |
| Đang giữ | 3 | Giữ thêm 2 | 5 |
| Khả dụng | 7 | Tính lại theo quy tắc | 5 |

Kiểm tra cả phép tính và các tác động liên quan. Nếu giữ chỗ thất bại, số lượng đang giữ và khả dụng phải giữ nguyên theo quy tắc đã xác nhận.

### 5.2. Kiểm tra bất biến qua chuỗi thao tác

Một trạng thái riêng lẻ có thể hợp lệ nhưng chuỗi thao tác lại làm phát sinh lỗi. Ví dụ:

1. Người dùng giữ 2 đơn vị.
2. Người dùng hủy giữ chỗ.
3. Một người dùng khác giữ 2 đơn vị.
4. Hệ thống nhận thông điệp hủy chỗ cũ bị gửi lặp.

Sau mỗi bước và sau khi hệ thống xử lý xong thông điệp, bất biến về số lượng giữ và khả dụng vẫn phải đúng. Kiểm tra chuỗi thao tác giúp phát hiện lỗi cập nhật lặp hoặc xử lý sai thứ tự mà một test case đơn lẻ có thể bỏ sót.

### 5.3. Bất biến trong xử lý đồng thời

Khi nhiều yêu cầu xảy ra gần như cùng lúc, kết quả của từng yêu cầu riêng lẻ có thể hợp lệ nhưng tổng hợp lại vi phạm quy tắc. Ví dụ, hai người cùng đặt một chỗ cuối cùng. Nếu quy tắc chỉ cho phép một người giữ chỗ, hệ thống phải bảo đảm tối đa một yêu cầu thành công.

Test case cần xác định dữ liệu ban đầu, số yêu cầu đồng thời, cách đồng bộ thời điểm gửi và kết quả tổng hợp. Oracle ở đây là bất biến duy nhất của tài nguyên, không nhất thiết là thứ tự cụ thể của phản hồi nếu đặc tả không quy định thứ tự thắng.

## 6. Độ chính xác và tính xác định của expected result

Không phải kết quả nào cũng có thể so sánh bằng phép bằng tuyệt đối. Cách so sánh phải phù hợp với kiểu dữ liệu và hợp đồng.

### 6.1. Kết quả chính xác tuyệt đối

Dùng so sánh chính xác khi giá trị có miền hữu hạn và hợp đồng yêu cầu trùng khớp, chẳng hạn mã trạng thái, mã định danh, giá trị enum, số lượng nguyên hoặc chuỗi chuẩn hóa.

Ví dụ: trạng thái đơn sau khi thanh toán được xác nhận phải là `PAID` nếu đặc tả quy định chính xác trạng thái đó. Không nên dùng kiểm tra chuỗi “có chứa PAID” vì nó có thể chấp nhận nội dung sai.

### 6.2. Số thực và sai số cho phép

Với kết quả số thực do tính toán gần đúng, có thể cần sai số tuyệt đối hoặc tương đối. Sai số phải được quy định từ đặc tả hoặc yêu cầu nghiệp vụ, không tự chọn chỉ để test pass.

Sai số tuyệt đối:

\[
|actual - expected| \leq \epsilon
\]

Sai số tương đối:

\[
\frac{|actual - expected|}{|expected|} \leq \epsilon
\]

Với giá trị expected bằng hoặc gần 0, cần quy định cách xử lý riêng để tránh phép chia không ổn định. Đối với tiền tệ, ưu tiên xác định quy tắc lưu trữ, đơn vị nhỏ nhất và làm tròn theo nghiệp vụ; không dùng tolerance số thực tùy tiện để che sai lệch một đơn vị tiền.

### 6.3. Khoảng giá trị và điều kiện

Một số kết quả được quy định dưới dạng khoảng hoặc điều kiện, ví dụ thời gian phản hồi không vượt quá ngưỡng trong môi trường đo đã xác định, hoặc điểm đánh giá phải nằm trong khoảng. Expected result cần ghi giới hạn bao gồm hay không bao gồm biên, cách đo và điều kiện môi trường.

Nếu yêu cầu chỉ nói “nhanh” hoặc “ổn định”, chưa đủ để xác định oracle định lượng. Cần có ngưỡng, tải, môi trường và cách đo được phê duyệt.

### 6.4. Tập hợp và thứ tự

Nếu thứ tự không quan trọng, so sánh tập hợp theo phần tử và quy tắc trùng lặp. Nếu thứ tự có ý nghĩa nghiệp vụ, kiểm tra cả vị trí. Không so sánh danh sách theo thứ tự ngẫu nhiên khi hợp đồng không cam kết thứ tự; ngược lại, không bỏ qua thứ tự nếu quy tắc yêu cầu ưu tiên hoặc sắp xếp.

### 6.5. Thời gian và múi giờ

Với ngày giờ, oracle cần xác định múi giờ, định dạng, độ chính xác và cách xử lý thời điểm biên. Cùng một thời điểm có thể được hiển thị khác nhau theo múi giờ. Với thời hạn, cần biết điều kiện là trước, đến hết hay bao gồm chính xác thời điểm hết hạn.

Để kiểm thử tái lập, nên cố định đồng hồ hoặc dùng thời gian giả khi hệ thống hỗ trợ. Ghi rõ thời điểm đầu vào và múi giờ thay vì dùng cụm “hôm nay” hoặc “cuối ngày” không có định nghĩa.

## 7. Oracle cho hệ thống bất đồng bộ và kết quả không xác định

### 7.1. Trạng thái trung gian và điều kiện hoàn tất

Trong hệ thống bất đồng bộ, phản hồi ban đầu có thể chỉ xác nhận đã nhận yêu cầu. Oracle cần phân biệt:

- Yêu cầu đã được tiếp nhận.
- Công việc đang xử lý.
- Nghiệp vụ đã hoàn tất thành công.
- Nghiệp vụ bị từ chối hoặc thất bại.
- Kết quả chưa xác định vì chưa có bằng chứng cuối cùng.

Expected result nên chỉ rõ trạng thái được mong đợi tại từng thời điểm hoặc điều kiện để xác định hoàn tất. Không đòi hỏi trạng thái cuối xuất hiện ngay sau phản hồi tiếp nhận nếu hợp đồng cho phép xử lý trễ.

### 7.2. Eventual consistency

Với hệ thống có tính nhất quán cuối cùng, dữ liệu ở nhiều thành phần có thể khác nhau trong một khoảng thời gian được chấp nhận. Oracle phải mô tả:

- Trạng thái trung gian nào là hợp lệ.
- Điều kiện nào cho biết quá trình đồng bộ đã hoàn tất.
- Giới hạn thời gian hội tụ nếu được cam kết.
- Những bất biến nào phải đúng ngay cả trong thời gian chưa hội tụ.

Ví dụ, sau khi đơn hàng được xác nhận, một bản sao đọc có thể cập nhật chậm. Test case cần kiểm tra dữ liệu hội tụ trong giới hạn đã quy định, đồng thời xác minh hệ thống không tạo hai đơn hàng hoặc làm mất liên kết giao dịch trong thời gian chờ.

### 7.3. Kết quả có tính ngẫu nhiên hoặc phụ thuộc môi trường

Một số chức năng không trả về cùng một kết quả cho mọi lần chạy, chẳng hạn đề xuất, phân bổ ngẫu nhiên, thuật toán tối ưu hoặc xử lý phụ thuộc dữ liệu thời gian thực. Khi đó, oracle có thể kiểm tra:

- Các ràng buộc bắt buộc phải thỏa mãn.
- Phạm vi hoặc phân phối kết quả được quy định.
- Tính hợp lệ của từng kết quả.
- Quan hệ giữa đầu vào và đầu ra.
- Chất lượng thống kê trên số lần chạy đủ lớn, nếu đặc tả có tiêu chí định lượng.

Không so sánh đầu ra ngẫu nhiên với một chuỗi cố định nếu hợp đồng không bảo đảm tính xác định. Có thể cố định seed hoặc dữ liệu môi trường trong kiểm thử khi hệ thống hỗ trợ và việc đó phù hợp với mục tiêu.

## 8. Ví dụ hoàn chỉnh: kiểm tra giữ chỗ kho hàng

Giả sử đặc tả nghiệp vụ đã được phê duyệt quy định:

- Một SKU trong một kho có số lượng tồn thực tế và số lượng đang giữ.
- Số lượng khả dụng được tính bằng tồn thực tế trừ số lượng đang giữ.
- Hệ thống chỉ chấp nhận giữ chỗ khi số lượng yêu cầu là số nguyên dương và không vượt số lượng khả dụng.
- Khi giữ chỗ thành công, số lượng đang giữ tăng đúng bằng số lượng yêu cầu.
- Khi từ chối, số lượng đang giữ không thay đổi.
- Mỗi yêu cầu giữ chỗ có mã định danh duy nhất; xử lý lặp cùng mã theo hợp đồng không tạo thêm số lượng giữ.

Đây là bộ quy tắc minh họa. Dự án thực tế phải xác nhận cách tính khả dụng, thời hạn giữ chỗ, xử lý hết hạn và phạm vi duy nhất của mã yêu cầu.

### 8.1. Xác định oracle

| Nguồn | Quy tắc | Dùng để xác minh |
|---|---|---|
| Đặc tả `INV-AC-01` | Chỉ nhận số lượng nguyên dương | Dữ liệu đầu vào hợp lệ |
| Quy tắc `INV-BR-02` | Số lượng yêu cầu không vượt khả dụng | Nhánh chấp nhận hoặc từ chối |
| Bất biến `INV-INV-01` | Khả dụng = tồn thực tế − đang giữ | Quan hệ dữ liệu trước và sau |
| Quy tắc `INV-BR-03` | Từ chối không làm thay đổi số lượng đang giữ | Tác động âm khi thất bại |
| Hợp đồng `INV-API-01` | Mã yêu cầu xác định thao tác giữ chỗ | Xử lý gửi lặp theo hợp đồng |

Các mã trong bảng chỉ dùng để minh họa cách truy vết.

### 8.2. Suy ra expected result

Trạng thái ban đầu:

- SKU: `SKU-01`.
- Kho: `WH-01`.
- Tồn thực tế: 10.
- Đang giữ: 3.
- Khả dụng: (10 - 3 = 7).
- Mã yêu cầu: `REQ-1001`.

| Test case | Số lượng yêu cầu | Expected result theo oracle |
|---|---:|---|
| TC-INV-01 | 1 | Chấp nhận; đang giữ = 4; khả dụng = 6 |
| TC-INV-02 | 7 | Chấp nhận; đang giữ = 10; khả dụng = 0 |
| TC-INV-03 | 8 | Từ chối; đang giữ vẫn = 3; khả dụng vẫn = 7 |
| TC-INV-04 | 0 | Từ chối do không phải số nguyên dương; dữ liệu giữ chỗ không đổi |
| TC-INV-05 | -1 | Từ chối; dữ liệu giữ chỗ không đổi |
| TC-INV-06 | 1, gửi lại cùng mã yêu cầu | Chỉ có một tác động giữ chỗ theo hợp đồng; kết quả truy vấn phản ánh cùng yêu cầu |

### 8.3. Test case chi tiết

**TC-INV-02 — Giữ đúng toàn bộ số lượng khả dụng**

- **Liên kết oracle:** `INV-AC-01`, `INV-BR-02`, `INV-INV-01`.
- **Mục tiêu:** Xác minh điều kiện cho phép giữ chỗ khi số lượng yêu cầu bằng số lượng khả dụng.
- **Tiền điều kiện:** Kho `WH-01` có SKU `SKU-01`, tồn thực tế là 10, đang giữ là 3.
- **Dữ liệu:** Yêu cầu giữ 7 đơn vị, mã yêu cầu `REQ-1001`.
- **Bước thực hiện:** Gửi yêu cầu giữ 7 đơn vị; đọc phản hồi; truy vấn trạng thái kho sau khi thao tác hoàn tất.
- **Kết quả kỳ vọng:** Yêu cầu được chấp nhận; số lượng đang giữ bằng 10; số lượng khả dụng bằng 0; bất biến (10 - 10 = 0) được thỏa mãn.
- **Kết quả không được xảy ra:** Không được giữ 8 đơn vị; không được tạo thêm một bản ghi giữ trùng cho cùng mã yêu cầu.
- **Bằng chứng:** Mã yêu cầu, phản hồi API và trạng thái kho trước/sau đã được khử dữ liệu nhạy cảm.

### 8.4. Kiểm tra chuỗi thao tác

Sau khi giữ chỗ thành công, thực hiện giải phóng giữ chỗ nếu sản phẩm hỗ trợ. Oracle phải xác định rõ số lượng đang giữ giảm bao nhiêu, số lượng khả dụng tăng bao nhiêu và bản ghi giữ chỗ chuyển trạng thái nào. Nếu yêu cầu giải phóng được gửi lặp, bất biến về số lượng phải tiếp tục đúng; không được cộng trả kho nhiều lần.

Ví dụ này cho thấy đặc tả xác định điều kiện chấp nhận, quy tắc nghiệp vụ xác định hành vi khi đủ hoặc thiếu tồn, còn bất biến xác minh quan hệ dữ liệu qua từng thao tác.

## 9. Khi oracle thiếu, mơ hồ hoặc không thể quan sát

Không phải mọi yêu cầu đều có expected result đủ chi tiết. Có thể gặp các tình huống như “hệ thống xử lý hợp lý”, “hiển thị nhanh”, “dữ liệu phải nhất quán” hoặc “người dùng phù hợp được phép truy cập”. Các cụm này chưa xác định đầy đủ điều kiện, ngưỡng hoặc cách quan sát.

### 9.1. Chuyển điểm mơ hồ thành câu hỏi xác nhận

| Câu chữ chưa rõ | Câu hỏi cần xác nhận | Ảnh hưởng đến oracle |
|---|---|---|
| “Phản hồi nhanh” | Ngưỡng thời gian là bao nhiêu, đo ở đâu, dưới tải nào? | Không thể xác định pass/fail hiệu năng |
| “Dữ liệu nhất quán” | Trường nào phải nhất quán, giữa hệ thống nào, trong thời hạn nào? | Không thể xác định trạng thái trung gian và điều kiện hoàn tất |
| “Người dùng phù hợp” | Vai trò, quyền hoặc quan hệ sở hữu nào được kiểm tra? | Không thể tạo dữ liệu phân quyền đại diện |
| “Tính tổng chính xác” | Thứ tự tính, đơn vị và quy tắc làm tròn là gì? | Không thể suy ra expected amount |
| “Hủy thành công” | Dữ liệu, sự kiện và tác động phụ nào phải thay đổi? | Không thể xác định đầy đủ kết quả sau thao tác |

Đặt câu hỏi có thể được trả lời bằng quy tắc hoặc giá trị cụ thể. Tránh câu hỏi chung như “yêu cầu này có rõ không?”.

### 9.2. Phân biệt giả định và yêu cầu đã xác nhận

Nếu cần tiếp tục phân tích trong khi chờ xác nhận, ghi giả định riêng cùng người cần xác nhận, thời hạn và test case bị ảnh hưởng. Không ghi giả định vào phần oracle chính thức như thể đó là quy tắc đã được phê duyệt.

Tùy quy trình dự án, test case có thể được đánh dấu `BLOCKED`, `PENDING CLARIFICATION` hoặc trạng thái tương đương. Khi có quyết định, cập nhật expected result và liên kết nguồn trước khi thực thi hoặc kết luận.

### 9.3. Khi kết quả không thể quan sát trực tiếp

Một số tác động diễn ra trong hàng đợi, dịch vụ bên ngoài hoặc dữ liệu được kiểm soát. Xác định điểm quan sát hợp lệ như mã tương quan, trạng thái giao dịch, sự kiện được phát, bản ghi kiểm toán hoặc truy vấn được cấp quyền. Nếu không có cách thu thập bằng chứng, ghi rõ giới hạn thay vì kết luận đã xác minh.

Trong kiểm thử hộp đen, không nhất thiết phải đọc trực tiếp cơ sở dữ liệu nếu hợp đồng chỉ cho phép xác minh qua API hoặc giao diện. Chọn bằng chứng phù hợp với phạm vi và quyền truy cập của bài kiểm thử.

## 10. Đảm bảo chất lượng của oracle

Một oracle đáng tin cậy nên đáp ứng các đặc điểm sau:

1. **Có thẩm quyền:** xuất phát từ đặc tả, quy tắc, hợp đồng hoặc bất biến đã được chấp thuận.
2. **Độc lập:** không lấy kết quả của chính SUT làm đáp án chuẩn mà không có kiểm chứng độc lập.
3. **Cụ thể:** xác định dữ liệu, điều kiện, kết quả và phạm vi áp dụng.
4. **Nhất quán:** không mâu thuẫn với nguồn có thẩm quyền khác; nếu có mâu thuẫn, đã có quyết định xử lý.
5. **Có phiên bản:** biết oracle áp dụng cho bản phát hành, cấu hình hoặc thời điểm nào.
6. **Có thể quan sát:** có cách thu thập bằng chứng để so sánh actual result.
7. **Có thể tái lập:** dữ liệu và điều kiện đủ rõ để người khác chạy lại và nhận cùng kết luận trong phạm vi tính xác định.
8. **Có khả năng truy vết:** liên kết được với yêu cầu hoặc quy tắc nguồn.

Không phải mọi oracle đều cho một giá trị duy nhất. Oracle có thể là một khoảng, một tập hợp kết quả hợp lệ, một quan hệ hoặc một điều kiện bất biến. Điều quan trọng là quy tắc đánh giá phải được xác định trước khi xem actual result.

## 11. Lỗi thường gặp khi xây dựng expected result

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Lấy kết quả hiện tại của SUT làm đáp án | Lỗi triển khai có thể được hợp thức hóa | Dùng nguồn yêu cầu hoặc mô hình độc lập đã xác minh |
| Chỉ ghi “thành công” hoặc “thất bại” | Không rõ dữ liệu và trạng thái nào cần kiểm tra | Nêu giá trị, trạng thái, tác động phụ và điều không được xảy ra |
| Dùng tài liệu sai phiên bản | Kỳ vọng không khớp yêu cầu đang có hiệu lực | Ghi ID, phiên bản và trạng thái phê duyệt |
| Tự suy diễn bất biến | Có thể đánh dấu hành vi hợp lệ thành lỗi | Xác nhận phạm vi, ngoại lệ và nguồn của bất biến |
| Bỏ qua đơn vị hoặc làm tròn | Kết quả tính toán sai lệch khó giải thích | Ghi đơn vị, độ chính xác và quy tắc làm tròn |
| So sánh tuyệt đối kết quả vốn không xác định | Test thất bại ngẫu nhiên hoặc không ổn định | Dùng khoảng, tập hợp, quan hệ hoặc tiêu chí thống kê đã quy định |
| Kiểm tra trạng thái cuối quá sớm | Hiểu nhầm xử lý bất đồng bộ là thất bại | Xác định trạng thái trung gian và điều kiện hoàn tất |
| Không kiểm tra tác động âm | Có thể bỏ sót thay đổi dữ liệu hoặc sự kiện ngoài ý muốn | Ghi rõ dữ liệu phải giữ nguyên và tác động không được tạo |
| Không lưu liên kết nguồn | Khó cập nhật test khi yêu cầu thay đổi | Gắn mã nguồn và phiên bản vào test case |
| Che giấu điểm chưa rõ bằng giả định | Kết luận kiểm thử thiếu căn cứ | Ghi câu hỏi, trạng thái chờ và người xác nhận |

## 12. Checklist trước khi chốt oracle và expected result

- [ ] Mỗi expected result có nguồn oracle xác định.
- [ ] Nguồn có phiên bản, trạng thái phê duyệt và phạm vi áp dụng rõ ràng.
- [ ] Quy tắc nghiệp vụ và điều kiện phụ thuộc đã được áp dụng đúng.
- [ ] Bất biến có phạm vi, thời điểm và ngoại lệ cụ thể.
- [ ] Đầu vào, tiền điều kiện và trạng thái ban đầu đủ để suy ra kết quả.
- [ ] Expected result chỉ rõ phản hồi, trạng thái, dữ liệu và tác động liên quan.
- [ ] Các điều kiện phải giữ nguyên hoặc không được xảy ra đã được ghi nhận.
- [ ] Đơn vị, độ chính xác, múi giờ, thứ tự và cách làm tròn được xác định khi cần.
- [ ] Kết quả bất đồng bộ có trạng thái trung gian và điều kiện hoàn tất.
- [ ] Kết quả không xác định được đánh giá bằng khoảng, tập hợp, quan hệ hoặc tiêu chí phù hợp.
- [ ] Mâu thuẫn và giả định được ghi nhận, có người chịu trách nhiệm xác nhận.
- [ ] Bằng chứng có thể thu thập và truy vết về test case cũng như nguồn oracle.

Khi oracle rõ ràng, người kiểm thử có thể giải thích vì sao một kết quả được xem là đúng, sai hoặc chưa đủ bằng chứng. Đặc tả cho biết hành vi được yêu cầu, quy tắc nghiệp vụ xác định quyết định cần thực hiện, còn bất biến giúp kiểm tra những quan hệ phải được duy trì xuyên suốt quá trình xử lý.
