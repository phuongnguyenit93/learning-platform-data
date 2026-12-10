# Mô hình quyết định từ điều kiện và hành động

Khi một chức năng phải chọn kết quả dựa trên nhiều điều kiện nghiệp vụ, chỉ đọc mô tả bằng văn bản thường chưa đủ để thấy hết các trường hợp có thể xảy ra. Một điều kiện có thể đúng hoặc sai, nhiều điều kiện có thể kết hợp với nhau, và cùng một yêu cầu có thể kích hoạt một hoặc nhiều hành động. Nếu bỏ sót một tổ hợp, hệ thống có thể xử lý sai ở một nhánh ít gặp dù các trường hợp thông thường vẫn hoạt động.

**Mô hình quyết định** biểu diễn mối quan hệ giữa điều kiện và hành động bằng các quy tắc rõ ràng. Bảng quyết định là cách biểu diễn phổ biến: mỗi cột là một quy tắc, phần điều kiện mô tả tổ hợp đầu vào, phần hành động mô tả kết quả phải thực hiện. Từ bảng này, người thiết kế có thể phát hiện quy tắc thiếu hoặc mâu thuẫn, tạo test case có căn cứ và đo độ bao phủ theo từng quy tắc.

Trong thiết kế kiểm thử, mô hình quyết định giúp chuyển yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kết quả mong đợi và liên kết truy vết rõ ràng. Kỹ thuật này đặc biệt hữu ích cho các luồng phê duyệt, tính phí, áp dụng ưu đãi, phân quyền, xác định điều kiện đủ tiêu chuẩn và xử lý yêu cầu có nhiều nhánh.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt điều kiện, giá trị điều kiện, hành động và quy tắc quyết định.
- Chuyển yêu cầu dạng văn bản thành bảng quyết định có phạm vi và kết quả xác định.
- Liệt kê và kiểm tra các tổ hợp điều kiện, kể cả trường hợp không hợp lệ hoặc không thể xảy ra.
- Nhận diện quy tắc trùng lặp, mâu thuẫn, thiếu hành động và điều kiện không ảnh hưởng đến kết quả.
- Rút gọn bảng quyết định khi có thể chứng minh các quy tắc tương đương.
- Sinh test case từ quy tắc, lựa chọn dữ liệu đại diện và đánh giá độ bao phủ.
- Duy trì truy vết giữa yêu cầu, quy tắc, test case và bằng chứng thực thi.

## 1. Thành phần của một mô hình quyết định

Mô hình quyết định mô tả cách hệ thống chọn hành động khi nhận một tổ hợp điều kiện. Trước khi lập bảng, cần thống nhất bốn thành phần:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Phạm vi quyết định | Chức năng, sự kiện hoặc thời điểm cần đưa ra quyết định | Xét một yêu cầu hoàn tiền sau khi người học gửi yêu cầu |
| Điều kiện (condition) | Thuộc tính hoặc câu hỏi có ảnh hưởng đến kết quả | Yêu cầu có được gửi trong thời hạn hoàn tiền không? |
| Giá trị điều kiện | Các giá trị mà mỗi điều kiện có thể nhận | Có / Không; hoặc các mức như thấp, trung bình, cao |
| Hành động (action) | Kết quả hoặc tác dụng mà hệ thống phải thực hiện | Tạo giao dịch hoàn tiền; trả về lý do từ chối |
| Quy tắc (rule) | Một tổ hợp giá trị điều kiện cùng tập hành động tương ứng | Đúng hạn, mức hoàn thành đạt yêu cầu, chính sách cho phép → duyệt hoàn tiền |

Một quy tắc phải có đủ thông tin để xác định hành động. Nếu cùng một tổ hợp điều kiện có thể dẫn đến hai kết quả khác nhau mà tài liệu không giải thích vì sao, mô hình chưa đủ xác định để làm oracle kiểm thử.

### 1.1. Điều kiện phải diễn đạt được bằng cách kiểm tra

Điều kiện nên được viết thành mệnh đề có thể xác định giá trị tại thời điểm quyết định. Ví dụ:

- Yêu cầu nhận trong vòng 168 giờ kể từ lúc thanh toán thành công?
- Tỷ lệ hoàn thành khóa học không vượt quá 20%?
- Chính sách của khóa học cho phép hoàn tiền?

Tránh điều kiện quá rộng như “người học hợp lệ?” nếu chưa định nghĩa hợp lệ nghĩa là gì. Nếu một điều kiện chứa nhiều yếu tố độc lập, hãy tách chúng khi mỗi yếu tố có thể làm thay đổi hành động. Ví dụ “đúng hạn và có bằng chứng thanh toán” nên tách thành hai điều kiện nếu hệ thống xử lý hai yếu tố này riêng.

Điều kiện có thể là:

- **Nhị phân:** đúng/sai, có/không.
- **Đa trị:** một trong nhiều mức, loại hoặc trạng thái, chẳng hạn vai trò là Khách, Thành viên hoặc Quản trị viên.
- **Theo miền giá trị:** một số hoặc ngày giờ nằm trong một khoảng, chẳng hạn số tiền từ 0 đến giới hạn cho phép.

Với điều kiện đa trị, phải liệt kê rõ miền giá trị và xác định các giá trị có loại trừ lẫn nhau hay không. Không được tự gộp hai giá trị chỉ vì chúng thường dẫn đến cùng một kết quả nếu chưa kiểm tra mọi hành động liên quan.

### 1.2. Hành động phải quan sát được

Hành động là kết quả hệ thống phải tạo ra sau khi đánh giá điều kiện. Một hành động có thể là:

- Chấp nhận hoặc từ chối yêu cầu.
- Tạo, cập nhật hoặc không thay đổi dữ liệu.
- Chọn mức phí, tỷ lệ chiết khấu hoặc hạn mức.
- Chuyển trạng thái của đối tượng.
- Gửi thông báo, ghi nhận lý do hoặc chuyển hồ sơ sang xử lý thủ công.

Hãy mô tả hành động bằng kết quả có thể quan sát hoặc xác minh. “Xử lý bình thường” không phải hành động đủ rõ. “Tạo một giao dịch hoàn tiền với số tiền bằng số tiền đã thanh toán và trạng thái Chờ xử lý” là mô tả có thể kiểm tra nếu hợp đồng quy định các thuộc tính đó.

Một quy tắc có thể kích hoạt nhiều hành động cùng lúc. Khi đó, bảng cần thể hiện từng hành động riêng để người thiết kế có thể kiểm tra cả việc hành động phải xảy ra và hành động không được xảy ra.

## 2. Chuyển yêu cầu thành bảng quyết định

Thực hiện theo quy trình sau:

1. **Chọn một quyết định có ranh giới rõ.** Xác định sự kiện bắt đầu, đối tượng được xét và thời điểm hệ thống phải đưa ra kết quả.
2. **Thu thập quy tắc nguồn.** Dùng yêu cầu, tiêu chí chấp nhận, đặc tả, hợp đồng và mô hình đã được xác nhận; ghi mã và phiên bản của từng nguồn.
3. **Tách điều kiện.** Chuyển các câu mô tả thành mệnh đề có giá trị xác định; tách các yếu tố độc lập có thể ảnh hưởng đến hành động.
4. **Xác định miền giá trị.** Liệt kê giá trị nhị phân hoặc đa trị; làm rõ cách xử lý giá trị thiếu, không hợp lệ và biên.
5. **Liệt kê hành động.** Mô tả kết quả, tác dụng phụ, trạng thái và lý do cần trả về.
6. **Tạo các quy tắc.** Liệt kê các tổ hợp điều kiện trong phạm vi; gán hành động cho từng tổ hợp theo đúng nguồn.
7. **Rà soát tính hợp lệ.** Tìm tổ hợp không thể xảy ra, quy tắc trùng, mâu thuẫn, trường hợp chưa có hành động và điều kiện không ảnh hưởng kết quả.
8. **Rút gọn có kiểm soát.** Chỉ gộp quy tắc khi đã chứng minh chúng có cùng hành động và khác biệt điều kiện không ảnh hưởng đến quyết định.
9. **Sinh test case và truy vết.** Chọn dữ liệu tạo ra từng quy tắc cần bao phủ; ghi kết quả mong đợi, mã nguồn và bằng chứng.

Không nên bắt đầu bằng cách điền mọi tổ hợp một cách máy móc. Trước hết phải hiểu đúng ý nghĩa nghiệp vụ của điều kiện và hành động. Bảng đầy đủ nhưng dựa trên giả định sai vẫn tạo ra test case sai.

## 3. Ví dụ xuyên suốt: quyết định hoàn tiền khóa học

Giả sử một nền tảng học trực tuyến có quy tắc hoàn tiền tự động như sau. Đây là bộ quy tắc minh họa để thực hành mô hình hóa:

- **REFUND-01:** Yêu cầu được xem là đúng hạn nếu hệ thống nhận yêu cầu không quá 168 giờ kể từ thời điểm thanh toán thành công.
- **REFUND-02:** Người học đủ điều kiện về tiến độ nếu tỷ lệ hoàn thành khóa học không vượt quá 20% tại thời điểm gửi yêu cầu.
- **REFUND-03:** Chỉ khóa học có chính sách cho phép hoàn tiền mới đủ điều kiện hoàn tiền tự động.
- **REFUND-04:** Nếu cả ba điều kiện trên đều đạt, hệ thống tạo một yêu cầu hoàn tiền ở trạng thái Chờ xử lý. Nếu một hay nhiều điều kiện không đạt, hệ thống không tạo giao dịch hoàn tiền và trả về tất cả lý do tương ứng.

Phạm vi quyết định là một yêu cầu hoàn tiền đã được gửi và dữ liệu cần thiết đã có sẵn. Việc xác thực danh tính, kiểm tra gian lận hoặc lỗi cổng thanh toán nằm ngoài ví dụ này; nếu sản phẩm có các quy tắc đó, cần bổ sung vào mô hình tương ứng.

### 3.1. Xác định điều kiện và hành động

| Mã | Điều kiện | Giá trị |
|---|---|---|
| C1 | Yêu cầu được nhận trong vòng 168 giờ kể từ lúc thanh toán thành công? | Y / N |
| C2 | Tỷ lệ hoàn thành khóa học không vượt quá 20%? | Y / N |
| C3 | Chính sách khóa học cho phép hoàn tiền? | Y / N |

Các hành động:

| Mã | Hành động |
|---|---|
| A1 | Tạo một yêu cầu hoàn tiền ở trạng thái Chờ xử lý |
| A2 | Ghi lý do “Quá thời hạn yêu cầu” |
| A3 | Ghi lý do “Tỷ lệ hoàn thành vượt giới hạn” |
| A4 | Ghi lý do “Khóa học không áp dụng hoàn tiền” |
| A5 | Không tạo yêu cầu hoàn tiền hoặc giao dịch chi trả |

Quy tắc REFUND-04 xác định cách kết hợp hành động: A1 chỉ xảy ra khi C1, C2 và C3 đều là Y. Nếu có bất kỳ điều kiện nào là N, A5 phải xảy ra và từng hành động A2, A3, A4 tương ứng với điều kiện không đạt phải được ghi nhận. Vì vậy, một yêu cầu có thể có nhiều lý do từ chối.

### 3.2. Liệt kê các quy tắc

Ba điều kiện nhị phân có \(2^3 = 8\) tổ hợp. Bảng dưới đây thể hiện toàn bộ các tổ hợp trong phạm vi giả định:

| Điều kiện / hành động | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| C1: Đúng hạn | Y | Y | Y | Y | N | N | N | N |
| C2: Tiến độ đạt | Y | Y | N | N | Y | Y | N | N |
| C3: Chính sách cho phép | Y | N | Y | N | Y | N | Y | N |
| **A1: Tạo yêu cầu hoàn tiền** | Y | N | N | N | N | N | N | N |
| A2: Ghi lý do quá hạn | N | N | N | N | Y | Y | Y | Y |
| A3: Ghi lý do vượt tiến độ | N | N | Y | Y | N | N | Y | Y |
| A4: Ghi lý do không áp dụng | N | Y | N | Y | N | Y | N | Y |
| **A5: Không tạo yêu cầu hoặc giao dịch hoàn tiền** | N | Y | Y | Y | Y | Y | Y | Y |

Ký hiệu Y là có/đúng hoặc hành động phải xảy ra; N là không/sai hoặc hành động không xảy ra. Trong bảng này, cả tám tổ hợp đều có thể xảy ra theo giả định của ví dụ. Nếu dữ liệu thực tế tạo ra ràng buộc khiến một số tổ hợp không thể xuất hiện, cần ghi rõ lý do và không tạo test case giả lập chúng như tình huống hợp lệ.

Điểm quan trọng là hành động được xác định cho từng quy tắc, không chỉ ghi một kết quả tổng quát “đạt” hoặc “không đạt”. Nhờ đó, test case có thể kiểm tra chính xác hệ thống có trả đủ lý do hay không và có vô tình tạo giao dịch khi bị từ chối hay không.

## 4. Đọc và kiểm tra tính đúng đắn của bảng

Sau khi lập bảng, cần rà soát cả cấu trúc lẫn ý nghĩa nghiệp vụ. Những lỗi thường gặp không nằm ở cách trình bày mà ở việc điều kiện chưa được định nghĩa đủ hoặc hành động được gán không nhất quán.

### 4.1. Tính đầy đủ của tổ hợp

Với n điều kiện nhị phân độc lập, có tối đa \(2^n\) tổ hợp. Với các điều kiện có số giá trị khác nhau, số tổ hợp tối đa là tích số lượng giá trị của từng điều kiện. Ví dụ, hai điều kiện nhị phân và một điều kiện có ba giá trị tạo ra tối đa \(2 \times 2 \times 3 = 12\) tổ hợp.

Đây là số tổ hợp về mặt toán học, không khẳng định tất cả đều hợp lệ về nghiệp vụ. Cần phân biệt:

- **Tổ hợp hợp lệ:** có thể xảy ra trong phạm vi chức năng.
- **Tổ hợp không thể xảy ra:** vi phạm một ràng buộc đã được xác nhận, ví dụ một trạng thái không thể đồng thời là Đã hủy và Đang chờ.
- **Tổ hợp chưa rõ:** tài liệu chưa cho biết có thể xảy ra hay không; cần hỏi chủ sở hữu yêu cầu.

Không được đánh dấu một tổ hợp là không thể xảy ra chỉ vì khó tạo dữ liệu kiểm thử hoặc vì hệ thống hiện tại chưa hỗ trợ. Lý do loại trừ phải xuất phát từ quy tắc hoặc ràng buộc đã xác nhận.

### 4.2. Quy tắc trùng lặp

Hai cột có cùng giá trị điều kiện và cùng tập hành động là quy tắc trùng lặp. Điều này có thể cho thấy:

- Bảng bị nhập lặp.
- Hai nguồn mô tả cùng một trường hợp bằng cách khác nhau.
- Một điều kiện được đưa vào nhưng không thực sự phân biệt kết quả.

Hãy kiểm tra mã nguồn và ý nghĩa từng cột trước khi xóa hoặc gộp. Nếu hai quy tắc có cùng đầu vào nhưng khác hành động, đó là mâu thuẫn cần giải quyết, không phải hai trường hợp có thể giữ nguyên mà không giải thích.

### 4.3. Quy tắc mâu thuẫn hoặc thiếu hành động

Một tổ hợp điều kiện không được để trống kết quả khi hệ thống bắt buộc phải quyết định. Nếu có hai hành động loại trừ nhau cùng được đánh dấu, cần xác định liệu chúng có thực sự xung đột hay không. Ví dụ, “ghi lý do từ chối” có thể cùng xảy ra với “không tạo giao dịch”, nhưng “tạo giao dịch hoàn tiền” không thể đồng thời là kết quả của một quy tắc bị từ chối theo ví dụ này.

Một số câu hỏi hữu ích khi rà soát:

- Mỗi tổ hợp hợp lệ đã có hành động chưa?
- Có quy tắc nào vừa chấp nhận vừa từ chối cùng một yêu cầu không?
- Hành động nào phải luôn xảy ra hoặc tuyệt đối không được xảy ra?
- Nếu nhiều điều kiện không đạt, hệ thống trả một lý do hay tất cả lý do?
- Hành động có thứ tự hay có thể thực hiện đồng thời?
- Có tác dụng phụ nào phải được ngăn chặn khi quyết định thất bại?

### 4.4. Điều kiện không ảnh hưởng đến quyết định

Một điều kiện có thể không ảnh hưởng đến hành động trong một quy tắc cụ thể. Khi đó, bảng có thể dùng ký hiệu “-” (không quan tâm) thay cho việc liệt kê riêng cả giá trị Y và N. Tuy nhiên, chỉ dùng “-” khi cả hai giá trị đều dẫn đến cùng hành động trong phạm vi quy tắc đang xét.

Ví dụ, nếu chính sách quy định mọi yêu cầu quá hạn đều bị từ chối, bất kể tiến độ khóa học hay loại chính sách, có thể mô tả một quy tắc ưu tiên như sau:

| Điều kiện / hành động | R-QUA-HAN |
|---|---:|
| C1: Đúng hạn | N |
| C2: Tiến độ đạt | - |
| C3: Chính sách cho phép | - |
| A1: Tạo yêu cầu hoàn tiền | N |
| A2: Ghi lý do quá hạn | Y |
| A5: Không tạo yêu cầu hoặc giao dịch hoàn tiền | Y |

Quy tắc rút gọn này chỉ hợp lệ nếu yêu cầu thực sự quy định kết quả trên cho mọi giá trị của C2 và C3. Nếu hệ thống vẫn phải ghi thêm lý do về tiến độ hoặc chính sách, hai điều kiện đó không thể bị bỏ qua trong hành động đầu ra. Ký hiệu “-” không có nghĩa dữ liệu có thể thiếu hoặc không cần kiểm tra; nó chỉ nói rằng giá trị của điều kiện đó không làm thay đổi hành động của quy tắc đang xét.

## 5. Rút gọn bảng quyết định

Khi số lượng điều kiện tăng, bảng đầy đủ có thể lớn và khó đọc. Rút gọn giúp gom các quy tắc có cùng hành động mà không làm mất ý nghĩa kiểm thử.

Có thể gộp hai quy tắc nếu:

1. Chúng chỉ khác nhau ở một hoặc nhiều điều kiện được thay bằng “-”.
2. Tập hành động của hai quy tắc giống nhau.
3. Việc gộp không làm mất thông tin đầu ra, lý do, tác dụng phụ hoặc yêu cầu truy vết.
4. Các tổ hợp được gộp đều hợp lệ hoặc được xử lý theo cùng một quy tắc đã xác nhận.

Ví dụ, nếu cả R2 và R4 đều tạo cùng kết quả từ chối với lý do không áp dụng hoàn tiền, đồng thời C1 và C2 không làm thay đổi các hành động trong hai cột đó, có thể xem xét gộp chúng. Nhưng trong bảng hoàn tiền đầy đủ ở trên, R2 và R4 khác nhau ở hành động A3: R4 còn phải ghi lý do vượt tiến độ. Do đó, không thể gộp hai cột này nếu vẫn phải trả đầy đủ lý do.

Rút gọn bảng là một phép biến đổi cần kiểm chứng, không phải thao tác làm đẹp. Sau mỗi lần gộp, hãy khai triển lại quy tắc để xác nhận mọi tổ hợp ban đầu vẫn nhận đúng hành động.

## 6. Từ quy tắc quyết định đến test case

Mỗi test case cần tạo được một tổ hợp điều kiện cụ thể và kiểm tra toàn bộ hành động tương ứng. Test case nên ghi ít nhất:

- Mã test case và mã quy tắc.
- Tiền điều kiện, trạng thái dữ liệu và quyền cần thiết.
- Dữ liệu đầu vào tạo ra các giá trị điều kiện.
- Bước thực hiện để kích hoạt quyết định.
- Kết quả mong đợi, gồm hành động phải xảy ra và hành động không được xảy ra.
- Liên kết đến yêu cầu, đặc tả hoặc hợp đồng làm căn cứ.

### 6.1. Sinh test case theo từng quy tắc

Với bảng tám quy tắc của ví dụ hoàn tiền, có thể tạo bộ test case đại diện sau:

| Mã test case | Quy tắc | Dữ liệu và tiền điều kiện | Kết quả mong đợi |
|---|---|---|---|
| TC-REF-001 | R1 | Yêu cầu sau 24 giờ; hoàn thành 10%; chính sách cho phép | Tạo một yêu cầu hoàn tiền Chờ xử lý; không ghi lý do từ chối |
| TC-REF-002 | R2 | Yêu cầu sau 24 giờ; hoàn thành 10%; chính sách không cho phép | Không tạo yêu cầu hoặc giao dịch hoàn tiền; ghi lý do không áp dụng hoàn tiền |
| TC-REF-003 | R3 | Yêu cầu sau 24 giờ; hoàn thành 35%; chính sách cho phép | Không tạo yêu cầu hoặc giao dịch hoàn tiền; ghi lý do vượt giới hạn tiến độ |
| TC-REF-004 | R4 | Yêu cầu sau 24 giờ; hoàn thành 35%; chính sách không cho phép | Không tạo yêu cầu hoặc giao dịch hoàn tiền; ghi cả hai lý do về tiến độ và chính sách |
| TC-REF-005 | R5 | Yêu cầu sau 200 giờ; hoàn thành 10%; chính sách cho phép | Không tạo yêu cầu hoặc giao dịch hoàn tiền; ghi lý do quá hạn |
| TC-REF-006 | R6 | Yêu cầu sau 200 giờ; hoàn thành 10%; chính sách không cho phép | Không tạo yêu cầu hoặc giao dịch hoàn tiền; ghi lý do quá hạn và không áp dụng hoàn tiền |
| TC-REF-007 | R7 | Yêu cầu sau 200 giờ; hoàn thành 35%; chính sách cho phép | Không tạo yêu cầu hoặc giao dịch hoàn tiền; ghi lý do quá hạn và vượt giới hạn tiến độ |
| TC-REF-008 | R8 | Yêu cầu sau 200 giờ; hoàn thành 35%; chính sách không cho phép | Không tạo yêu cầu hoặc giao dịch hoàn tiền; ghi đủ ba lý do từ chối |

Đây là các test case đại diện cho tám tổ hợp. Trong thực tế, dữ liệu phải được thiết lập để mỗi điều kiện đạt đúng giá trị mong muốn. Ví dụ, thời điểm thanh toán và thời điểm nhận yêu cầu cần được kiểm soát theo cùng một múi giờ hoặc một chuẩn thời gian đã quy định; tỷ lệ hoàn thành cần được xác định tại đúng thời điểm gửi yêu cầu.

### 6.2. Kiểm tra giá trị biên bên trong điều kiện

Bảng quyết định cho biết tổ hợp điều kiện, nhưng chưa tự động bao phủ mọi giá trị trong từng điều kiện. Khi điều kiện dựa trên ngưỡng, hãy kết hợp phân tích giá trị biên.

Với quy tắc “không quá 168 giờ”:

- 167 giờ, 59 phút, 59 giây: đúng hạn.
- Đúng 168 giờ: đúng hạn theo cách diễn đạt “không quá”.
- 168 giờ, 1 giây: quá hạn.

Với quy tắc “tỷ lệ hoàn thành không vượt quá 20%”:

- 19,99%: đạt.
- 20%: đạt.
- 20,01%: không đạt.

Các giá trị này kiểm tra việc hệ thống đánh giá đúng C1 và C2. Sau đó, vẫn cần xác minh hành động của quy tắc tương ứng. Ví dụ, tại đúng 168 giờ, nếu C2 và C3 đều đạt thì hệ thống phải chọn R1 và tạo yêu cầu hoàn tiền.

Nếu tỷ lệ hoàn thành được lưu bằng số nguyên hoặc làm tròn, cần dựa vào đặc tả dữ liệu để chọn giá trị kiểm thử. Không tự giả định hệ thống so sánh số thập phân chính xác nếu dữ liệu đã được làm tròn trước đó.

### 6.3. Kiểm tra hành động và tác dụng phụ

Đối với mỗi quy tắc, kiểm tra cả điều hệ thống phải làm và điều hệ thống không được làm. Trong ví dụ:

- Khi R1 xảy ra, phải tạo đúng một yêu cầu hoàn tiền và không tạo lý do từ chối.
- Khi R2 đến R8 xảy ra, không được tạo yêu cầu hoặc giao dịch hoàn tiền.
- Nếu có nhiều điều kiện không đạt, phải trả đủ các lý do tương ứng.
- Không được bỏ sót hoặc ghi trùng lý do.
- Việc từ chối không được làm thay đổi số dư hoặc trạng thái thanh toán nếu hợp đồng không cho phép.

Oracle có thể gồm phản hồi API, bản ghi yêu cầu hoàn tiền, trạng thái giao dịch, danh sách mã lý do và dữ liệu trước/sau khi xử lý. Chỉ kiểm tra thông báo trên giao diện là chưa đủ nếu quy tắc còn yêu cầu bảo đảm dữ liệu phía máy chủ.

## 7. Độ bao phủ của mô hình quyết định

Độ bao phủ cần được mô tả theo tiêu chí cụ thể. Một bộ test có thể chạy qua mọi hành động nhưng vẫn bỏ sót tổ hợp điều kiện quan trọng.

| Tiêu chí | Ý nghĩa | Khi nào hữu ích |
|---|---|---|
| Bao phủ hành động (action coverage) | Mỗi hành động được kích hoạt ít nhất một lần | Kiểm tra các kết quả chính đã được thực thi |
| Bao phủ điều kiện (condition coverage) | Mỗi điều kiện nhận mọi giá trị có ý nghĩa ít nhất một lần | Phát hiện điều kiện luôn bị giữ ở một giá trị |
| Bao phủ quy tắc (rule coverage) | Mỗi quy tắc trong bảng được thực thi ít nhất một lần | Kiểm tra từng tổ hợp đã được mô hình hóa |
| Bao phủ tổ hợp điều kiện | Các tổ hợp giá trị điều kiện trong phạm vi được thực thi | Phù hợp khi mọi kết hợp có ý nghĩa nghiệp vụ |

Với bảng hoàn tiền có tám quy tắc hợp lệ, bao phủ quy tắc đầy đủ yêu cầu thực thi ít nhất một test case cho từng quy tắc. Bao phủ hành động đơn thuần yếu hơn: một test có thể kích hoạt A1, một test khác kích hoạt A2, nhưng các tổ hợp như đồng thời quá hạn và vượt tiến độ vẫn chưa được kiểm tra.

Khi số điều kiện tăng, số tổ hợp có thể tăng theo cấp số nhân. Nếu không thể kiểm tra tất cả, nhóm cần chọn tiêu chí giảm tổ hợp như pairwise hoặc ưu tiên theo rủi ro, đồng thời ghi rõ mức bao phủ đã đạt và những tổ hợp bị loại. Pairwise giúp bảo đảm từng cặp giá trị điều kiện xuất hiện trong các test đã chọn; nó không tương đương với bao phủ toàn bộ quy tắc và không chứng minh mọi tương tác ba điều kiện trở lên đều đúng.

Với logic có mức độ quan trọng cao, có thể cần tiêu chí nghiêm ngặt hơn như Modified Condition/Decision Coverage (MC/DC). Khi áp dụng, phải xác định tiêu chí trong kế hoạch kiểm thử và chứng minh từng điều kiện có thể làm thay đổi kết quả quyết định một cách độc lập theo yêu cầu của tiêu chí đó. Không mặc định MC/DC là cần thiết cho mọi bảng quyết định.

## 8. Bảng quyết định và các mô hình hành vi liên quan

Bảng quyết định tập trung vào mối quan hệ giữa tổ hợp điều kiện và hành động. Một số mô hình khác có thể bổ sung góc nhìn:

| Mô hình | Trọng tâm | Khi nên dùng |
|---|---|---|
| Bảng quyết định | Tổ hợp điều kiện và tập hành động | Nhiều điều kiện cùng ảnh hưởng đến một quyết định |
| Cây quyết định | Thứ tự kiểm tra và các nhánh dẫn đến kết quả | Luồng quyết định tuần tự, cần diễn đạt thứ tự hoặc đường đi |
| Mô hình chuyển trạng thái | Trạng thái hiện tại, sự kiện và trạng thái tiếp theo | Kết quả của một hành động làm thay đổi vòng đời đối tượng |
| Sơ đồ nguyên nhân - kết quả | Quan hệ logic giữa đầu vào và đầu ra | Nhiều điều kiện logic cần phân tích trước khi lập test case |

Cây quyết định có thể biểu diễn cùng logic với bảng quyết định nhưng nhấn mạnh đường đi. Nếu hệ thống dừng ngay khi gặp điều kiện sai đầu tiên, thứ tự nhánh có thể ảnh hưởng đến thông báo hoặc hiệu năng. Nếu hệ thống đánh giá tất cả điều kiện và trả nhiều lý do, bảng quyết định thường thể hiện đầy đủ hơn tập hành động cùng xảy ra.

Không nên dùng bảng quyết định để thay thế mô hình trạng thái khi hành động phụ thuộc vào trạng thái trước đó hoặc lịch sử sự kiện. Trong trường hợp đó, trạng thái hiện tại có thể trở thành một điều kiện của quyết định, hoặc cần mô hình chuyển trạng thái riêng để tránh bỏ sót thứ tự sự kiện.

## 9. Những vấn đề cần làm rõ trước khi chốt mô hình

Một bảng quyết định chỉ đáng tin cậy khi các điều kiện và hành động đã được định nghĩa đủ. Hãy ghi lại câu hỏi cần xác nhận khi gặp những tình huống sau:

- **Điều kiện mơ hồ:** “đúng hạn”, “hoàn thành ít”, “đủ điều kiện” không có ngưỡng hoặc thời điểm đánh giá.
- **Giá trị biên chưa rõ:** không biết giá trị đúng bằng ngưỡng thuộc nhóm nào.
- **Thiếu giá trị:** không rõ trường null, rỗng hoặc không gửi được xử lý như thế nào.
- **Nhiều điều kiện cùng sai:** không rõ hệ thống trả lý do đầu tiên hay tất cả lý do.
- **Thứ tự hành động:** không rõ hành động nào phải xảy ra trước hoặc hành động nào chỉ được thực hiện sau khi hành động khác thành công.
- **Quy tắc ưu tiên:** hai quy tắc cùng khớp nhưng đưa ra hành động khác nhau.
- **Tổ hợp không thể xảy ra:** chưa có nguồn xác nhận ràng buộc khiến tổ hợp đó bất khả thi.
- **Tác dụng phụ:** không rõ dữ liệu nào phải giữ nguyên khi quyết định bị từ chối.
- **Điều kiện thay đổi theo thời gian:** không rõ dùng dữ liệu tại thời điểm gửi yêu cầu, thời điểm xử lý hay thời điểm hoàn tất.

Ví dụ, nếu một yêu cầu hoàn tiền được gửi đúng hạn nhưng được xử lý sau khi người học đã tiếp tục học và tỷ lệ hoàn thành vượt 20%, nguồn phải xác định thời điểm lấy tỷ lệ hoàn thành. Nếu không có quy định, không thể kết luận test case nào là đúng chỉ từ bảng.

Khi hai quy tắc có thể cùng khớp, cần biết hệ thống áp dụng quy tắc ưu tiên, kết hợp hành động hay coi đây là lỗi đặc tả. Không tự suy ra thứ tự ưu tiên từ thứ tự cột trong bảng. Thứ tự chỉ có ý nghĩa khi tài liệu quy định rõ.

## 10. Duy trì truy vết và quản lý thay đổi

Mỗi điều kiện và hành động cần liên kết với nguồn tạo ra nó. Mỗi quy tắc cần chỉ ra test case nào xác minh. Cách truy vết này giúp đánh giá tác động khi chính sách thay đổi.

Ví dụ ma trận truy vết:

| Nguồn | Điều kiện / hành động | Quy tắc | Test case |
|---|---|---|---|
| REFUND-01 | C1: Yêu cầu trong vòng 168 giờ | R1–R4, R5–R8 | TC-REF-001 đến TC-REF-008 |
| REFUND-02 | C2: Hoàn thành không vượt 20% | R1, R2, R5, R6 và các quy tắc không đạt | TC-REF-001 đến TC-REF-008 |
| REFUND-03 | C3: Chính sách cho phép | R1, R3, R5, R7 và các quy tắc không đạt | TC-REF-001 đến TC-REF-008 |
| REFUND-04 | A1–A5: Tạo yêu cầu, ghi lý do và không tạo giao dịch khi từ chối | R1–R8 | TC-REF-001 đến TC-REF-008 |

Khi ngưỡng thời hạn đổi từ 168 giờ thành 120 giờ, cần cập nhật định nghĩa C1, dữ liệu biên, các test case chịu ảnh hưởng và mọi tài liệu mô tả kết quả. Khi chính sách đổi từ “trả tất cả lý do” thành “trả lý do ưu tiên đầu tiên”, phần hành động A2–A4 và các test case có nhiều điều kiện sai phải được xem xét lại.

Ma trận cần lưu mã và phiên bản nguồn, người phê duyệt thay đổi, trạng thái test case và liên kết đến bằng chứng chạy. Nếu một quy tắc bị loại bỏ, ghi nhận lý do và thời điểm ngừng áp dụng để tránh test case cũ tiếp tục được xem là bao phủ yêu cầu hiện tại.

## 11. Danh sách rà soát trước khi hoàn tất mô hình

- [ ] Phạm vi quyết định, sự kiện kích hoạt và thời điểm đánh giá đã rõ.
- [ ] Mỗi điều kiện là một mệnh đề có thể xác định giá trị.
- [ ] Miền giá trị của điều kiện nhị phân và đa trị đã được định nghĩa.
- [ ] Các ngưỡng, đơn vị, thời điểm và quy tắc biên đã được xác nhận.
- [ ] Mỗi hành động mô tả kết quả có thể quan sát hoặc xác minh.
- [ ] Các tổ hợp hợp lệ đã có quy tắc và hành động tương ứng.
- [ ] Tổ hợp không thể xảy ra có căn cứ từ nguồn được xác nhận.
- [ ] Không có quy tắc trùng lặp hoặc mâu thuẫn chưa giải quyết.
- [ ] Quy tắc nhiều điều kiện sai đã xác định cách trả lý do và tác dụng phụ.
- [ ] Ký hiệu “-” chỉ được dùng khi điều kiện thực sự không ảnh hưởng đến hành động.
- [ ] Test case được liên kết với quy tắc và nguồn; có dữ liệu tạo đúng tổ hợp.
- [ ] Độ bao phủ được đo theo tiêu chí đã chọn và các giới hạn được ghi rõ.

## Kết luận

Mô hình quyết định biến các quy tắc điều kiện - hành động thành một cấu trúc có thể kiểm tra. Bằng cách xác định rõ phạm vi, điều kiện, miền giá trị, hành động và từng tổ hợp, người thiết kế có thể nhìn thấy các nhánh còn thiếu, quy tắc mâu thuẫn và kết quả chưa được đặc tả. Bảng quyết định sau khi được xác nhận trở thành cơ sở để tạo test case, kiểm tra cả hành động phải xảy ra lẫn tác dụng phụ phải ngăn chặn, đo độ bao phủ và truy vết tác động khi quy tắc nghiệp vụ thay đổi.
