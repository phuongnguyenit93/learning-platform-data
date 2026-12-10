# Phân lớp theo đầu vào, đầu ra hoặc trạng thái

Phân lớp tương đương (equivalence partitioning) là kỹ thuật thiết kế kiểm thử chia miền dữ liệu hoặc các tình huống của hệ thống thành những nhóm mà các phần tử trong cùng một nhóm được kỳ vọng có cách xử lý tương tự. Người kiểm thử chọn một hoặc một số đại diện từ mỗi nhóm để kiểm tra, thay vì thử mọi giá trị có thể có.

Kỹ thuật này giúp giảm số lượng test case nhưng vẫn duy trì độ bao phủ có ý nghĩa. Để áp dụng đúng, cần xác định rõ cơ sở phân lớp: đang phân nhóm **đầu vào**, **đầu ra** hay **trạng thái**. Ba góc nhìn này liên quan với nhau nhưng trả lời những câu hỏi khác nhau:

- Phân lớp đầu vào: những giá trị đầu vào nào được xử lý theo cùng một quy tắc?
- Phân lớp đầu ra: những kết quả quan sát được nào thể hiện cùng một loại hành vi hoặc quyết định?
- Phân lớp trạng thái: những trạng thái nào có cùng quy tắc cho phép, từ chối hoặc xử lý thao tác tiếp theo?

Một lớp tương đương chỉ có giá trị khi các phần tử trong lớp thực sự được kỳ vọng có hành vi tương đương đối với mục tiêu kiểm thử đang xét. Không nên gom các giá trị chỉ vì chúng có cùng kiểu dữ liệu hoặc trông giống nhau.

## 1. Nguyên lý của phân lớp tương đương

Một miền đầu vào có thể chứa rất nhiều giá trị. Ví dụ, số tiền thanh toán có thể nhận hàng triệu giá trị khác nhau. Tuy nhiên, nếu quy tắc nghiệp vụ chỉ phân biệt đơn hàng dưới 500.000 VND và đơn hàng từ 500.000 VND trở lên, các giá trị trong từng miền có thể được gom thành lớp để chọn đại diện.

Giả sử quy tắc áp dụng mã giảm giá như sau:

- Giỏ hàng có giá trị hàng hóa từ 500.000 VND trở lên mới đủ điều kiện.
- Tài khoản phải đang hoạt động.
- Mã giảm giá phải còn hiệu lực và chưa được sử dụng.

Với riêng điều kiện giá trị giỏ hàng, ta có thể xác định hai lớp:

| Lớp | Miền giá trị | Ví dụ đại diện | Kết quả theo điều kiện này |
|---|---|---:|---|
| EP-PRICE-01 | Nhỏ hơn 500.000 VND | 300.000 | Không đủ điều kiện |
| EP-PRICE-02 | Từ 500.000 VND trở lên | 700.000 | Đủ điều kiện |

Thay vì thử 300.000, 320.000, 450.000, 499.000, 500.000, 600.000 và nhiều giá trị khác, người kiểm thử có thể bắt đầu với một đại diện từ mỗi lớp. Sau đó, phân tích giá trị biên sẽ bổ sung các giá trị sát ranh giới như 499.999, 500.000 và 500.001 VND.

Phân lớp tương đương dựa trên một giả định có kiểm soát: nếu các giá trị trong cùng lớp không làm thay đổi quy tắc xử lý, kiểm tra một đại diện có thể cung cấp bằng chứng cho lớp đó. Đây là giả định để thiết kế tập test, không phải bảo đảm rằng mọi giá trị trong lớp đều không có lỗi. Nếu có dấu hiệu một phần của lớp được xử lý khác, cần tách lớp hoặc bổ sung trường hợp.

### 1.1. Lớp hợp lệ và lớp không hợp lệ

Với miền dữ liệu đầu vào, thường cần xác định cả:

- **Lớp hợp lệ (valid equivalence partition):** giá trị thỏa mãn quy tắc và được hệ thống chấp nhận trong điều kiện tương ứng.
- **Lớp không hợp lệ (invalid equivalence partition):** giá trị không thỏa mãn quy tắc và cần bị từ chối hoặc xử lý theo quy tắc lỗi.

Ví dụ, trường số lượng đăng ký cho phép số nguyên từ 1 đến 5:

| Lớp | Giá trị | Hợp lệ? | Hành vi mong đợi |
|---|---|---|---|
| EP-QTY-01 | Nhỏ hơn 1 | Không | Báo lỗi, không tạo đăng ký |
| EP-QTY-02 | Từ 1 đến 5 | Có | Chấp nhận nếu các điều kiện khác đạt |
| EP-QTY-03 | Lớn hơn 5 | Không | Báo lỗi, không tạo đăng ký |
| EP-QTY-04 | Không phải số nguyên | Không | Từ chối hoặc yêu cầu nhập lại |
| EP-QTY-05 | Bỏ trống | Không | Báo trường bắt buộc |

Một giá trị có thể thuộc lớp không hợp lệ theo nhiều lý do. Ví dụ, chuỗi **abc** vừa không phải số vừa không nằm trong miền số lượng. Khi thiết kế test, hãy xác định mục tiêu: kiểm tra riêng lỗi kiểu dữ liệu hay kiểm tra thông báo khi có nhiều lỗi đồng thời. Không nên giả định hệ thống sẽ ưu tiên một thông báo cụ thể nếu yêu cầu chưa quy định.

### 1.2. Một lớp phải có quy tắc xử lý nhất quán

Không phải mọi giá trị có cùng kiểu đều thuộc một lớp. Ví dụ, hai chuỗi **student@example.com** và **abc** đều là kiểu chuỗi, nhưng một chuỗi có thể là email hợp lệ còn chuỗi kia không đạt định dạng. Tương tự, hai số nguyên có thể nằm ở hai phía của ngưỡng nghiệp vụ.

Khi xác định lớp, hãy dựa trên quy tắc xác thực, quyết định nghiệp vụ, phép biến đổi dữ liệu hoặc hành vi quan sát được. Nếu trong cùng một nhóm có những giá trị tạo ra kết quả khác nhau, nhóm đó chưa phải một lớp tương đương tốt.

## 2. Phân lớp theo đầu vào

Phân lớp đầu vào (input partitioning) chia các giá trị mà hệ thống nhận vào thành các nhóm theo quy tắc xử lý. Đây là cách áp dụng phổ biến nhất của kỹ thuật phân lớp tương đương.

Đầu vào có thể là:

- Giá trị trường biểu mẫu: tên, email, số lượng, ngày tháng, mã giảm giá.
- Tham số API: query parameter, path parameter, request body, header.
- Tệp tải lên: loại tệp, kích thước, định dạng, nội dung.
- Sự kiện hoặc thông điệp: loại sự kiện, mã định danh, thời điểm phát sinh.
- Tổ hợp nhiều trường: vai trò, trạng thái tài khoản và loại giao dịch.

### 2.1. Ví dụ phân lớp trường điểm số

Giả sử hệ thống nhận điểm bài kiểm tra từ 0 đến 10, cho phép tối đa một chữ số thập phân. Có thể chia lớp như sau:

| ID lớp | Đầu vào | Ví dụ | Kết quả mong đợi |
|---|---|---|---|
| EP-SCORE-01 | Số nhỏ hơn 0 | -0,1 | Từ chối |
| EP-SCORE-02 | Số từ 0 đến 10, có tối đa một chữ số thập phân | 7,5 | Chấp nhận |
| EP-SCORE-03 | Số lớn hơn 10 | 10,1 | Từ chối |
| EP-SCORE-04 | Trong khoảng 0 đến 10 nhưng có nhiều hơn một chữ số thập phân | 7,55 | Từ chối hoặc làm tròn theo quy tắc đã xác nhận |
| EP-SCORE-05 | Không phải giá trị số | mười | Từ chối |
| EP-SCORE-06 | Giá trị bị bỏ trống | rỗng | Từ chối nếu trường bắt buộc |

Điểm cần chú ý là lớp EP-SCORE-04 chỉ có kết quả mong đợi rõ ràng khi đặc tả quy định cách xử lý độ chính xác. Nếu hệ thống được phép làm tròn, phải biết làm tròn theo quy tắc nào và tại thời điểm nào. Nếu yêu cầu chưa rõ, đây là một câu hỏi cần làm rõ trước khi chốt test oracle.

### 2.2. Phân lớp theo nhiều thuộc tính của đầu vào

Một đối tượng thường có nhiều thuộc tính. Với đăng ký khóa học, đầu vào có thể gồm trạng thái tài khoản, trạng thái lớp và số chỗ còn lại. Mỗi thuộc tính cần được phân lớp theo quy tắc riêng:

| Thuộc tính | Lớp ví dụ | Hành vi cần xem xét |
|---|---|---|
| Trạng thái tài khoản | Đang hoạt động / Bị khóa / Chưa xác minh | Có được phép đăng ký không? |
| Trạng thái lớp | Mở đăng ký / Đã đóng / Đã kết thúc | Có nhận yêu cầu không? |
| Số chỗ còn lại | Lớn hơn 0 / Bằng 0 / Nhỏ hơn 0 nếu dữ liệu lỗi | Có xác nhận chỗ không? |
| Học phí | Hợp lệ / Âm / Vượt giới hạn | Có chấp nhận dữ liệu thanh toán không? |

Không nên tự động nhân tất cả các lớp của mọi thuộc tính thành toàn bộ tổ hợp. Nếu ba thuộc tính có lần lượt 3, 3 và 3 lớp, tổ hợp đầy đủ đã có 27 trường hợp. Hãy dùng quy tắc nghiệp vụ và rủi ro để chọn tổ hợp cần kiểm tra. Bảng quyết định hoặc kỹ thuật kết hợp dữ liệu có thể hỗ trợ khi hành vi phụ thuộc vào nhiều điều kiện.

### 2.3. Lưu ý với dữ liệu rỗng, thiếu và không đúng định dạng

Trong giao diện và API, các trường hợp sau có thể khác nhau:

- Trường không xuất hiện trong request.
- Trường xuất hiện nhưng có giá trị null.
- Trường có chuỗi rỗng.
- Trường chỉ chứa khoảng trắng.
- Trường có giá trị nhưng sai kiểu hoặc sai định dạng.

Nếu hệ thống có thể xử lý các trường hợp này khác nhau, hãy tạo lớp riêng. Ví dụ, API có thể hiểu trường không được gửi là “giữ nguyên giá trị hiện tại”, còn null là “xóa giá trị”. Gộp hai trường hợp vào một lớp sẽ bỏ sót khác biệt quan trọng.

## 3. Phân lớp theo đầu ra

Phân lớp đầu ra (output partitioning) xem xét các kết quả mà hệ thống tạo ra và chia chúng thành những nhóm có ý nghĩa đối với việc xác minh. Góc nhìn này hữu ích khi hệ thống có nhiều loại phản hồi, mức kết quả, trạng thái xử lý hoặc kết quả tính toán.

Đầu ra có thể là:

- Mã trạng thái và nội dung phản hồi API.
- Trạng thái giao dịch hoặc đăng ký.
- Khoảng điểm, mức xếp loại hoặc nhóm kết quả.
- Giá trị tính toán như phí, thuế, chiết khấu.
- Thông báo, tệp xuất hoặc bản ghi được tạo.
- Kết quả của một quy trình gồm nhiều bước.

Khi phân lớp đầu ra, cần dựa vào những kết quả mà đặc tả yêu cầu hệ thống tạo ra. Không tự định nghĩa lớp đầu ra theo sở thích của người kiểm thử.

### 3.1. Ví dụ phân lớp kết quả xếp loại

Giả sử hệ thống chuyển điểm tổng kết thành xếp loại theo quy tắc:

- Dưới 5,0: Không đạt.
- Từ 5,0 đến dưới 8,0: Đạt.
- Từ 8,0 trở lên: Tốt.

Miền đầu ra được chia thành ba lớp:

| ID lớp đầu ra | Kết quả | Ví dụ điểm đầu vào | Kết quả mong đợi |
|---|---|---:|---|
| EP-OUT-01 | Không đạt | 4,0 | Nhãn “Không đạt” |
| EP-OUT-02 | Đạt | 6,5 | Nhãn “Đạt” |
| EP-OUT-03 | Tốt | 9,0 | Nhãn “Tốt” |

Mục tiêu ở đây là xác minh hệ thống ánh xạ giá trị đầu vào sang đúng lớp kết quả. Test case cần kiểm tra cả điểm được tính và nhãn được trả về nếu cả hai đều thuộc phạm vi yêu cầu. Chỉ kiểm tra điểm số mà không kiểm tra nhãn có thể bỏ sót lỗi phân loại.

### 3.2. Ví dụ phân lớp phản hồi API

Giả sử API tạo đăng ký khóa học có các nhóm kết quả đã được đặc tả:

| Lớp đầu ra | Phản hồi | Ý nghĩa nghiệp vụ | Điều cần xác minh |
|---|---|---|---|
| EP-API-OUT-01 | Thành công | Đăng ký được tạo | Mã phản hồi, ID đăng ký, dữ liệu đã lưu |
| EP-API-OUT-02 | Lỗi dữ liệu | Đầu vào không hợp lệ | Mã lỗi, trường lỗi và không tạo đăng ký |
| EP-API-OUT-03 | Không đủ điều kiện | Tài khoản hoặc lớp không đáp ứng quy tắc | Lý do từ chối và dữ liệu không bị thay đổi |
| EP-API-OUT-04 | Xung đột trạng thái | Chỗ vừa được người khác đăng ký hoặc trạng thái đã đổi | Phản hồi phù hợp và không xác nhận trùng |
| EP-API-OUT-05 | Lỗi hệ thống | Thành phần phụ thuộc gặp sự cố | Cách phản hồi, ghi nhận lỗi và khả năng thử lại theo đặc tả |

Các nhóm này không nhất thiết tương ứng với một mã HTTP cố định; mã cụ thể phải theo hợp đồng API. Ví dụ, 400, 409 hay 500 chỉ nên dùng trong test case khi đã được quy định. Ngoài mã phản hồi, cần kiểm tra nội dung, cấu trúc dữ liệu, trạng thái lưu trữ và tác động phụ.

### 3.3. Khi nào nên phân lớp đầu ra?

Phân lớp đầu ra hữu ích khi:

- Một phép tính tạo ra các khoảng kết quả khác nhau.
- Một quy trình có nhiều kết quả cuối: thành công, từ chối, chờ xử lý, hủy hoặc lỗi.
- Một API có các nhóm phản hồi với cấu trúc và tác động khác nhau.
- Một báo cáo hoặc bộ phân loại ánh xạ dữ liệu sang các nhãn.
- Nhóm cần kiểm tra rằng mọi loại kết quả quan trọng đều được xử lý và hiển thị đúng.

Cần lưu ý rằng một lớp đầu ra không thay thế việc kiểm tra nguyên nhân tạo ra nó. Nếu hai đầu vào khác nhau đều dẫn đến cùng thông báo lỗi, chúng có thể thuộc cùng lớp đầu ra cho một mục tiêu hiển thị, nhưng vẫn cần các test case riêng nếu quy tắc đầu vào hoặc tác động dữ liệu khác nhau.

## 4. Phân lớp theo trạng thái

Phân lớp trạng thái (state partitioning) chia các trạng thái mà một đối tượng hoặc quy trình có thể có thành các nhóm theo cách hệ thống phản ứng với thao tác tiếp theo. Kỹ thuật này phù hợp với tài khoản, đơn hàng, đăng ký, yêu cầu hỗ trợ, giao dịch và quy trình phê duyệt.

Ví dụ, một đăng ký khóa học có các trạng thái:

- Chờ xác nhận.
- Đã xác nhận.
- Đang học.
- Hoàn tất.
- Đã hủy.

Với thao tác “hủy đăng ký”, hệ thống có thể cho phép hủy ở trạng thái Chờ xác nhận hoặc Đã xác nhận, nhưng từ chối hủy khi đã Hoàn tất. Các trạng thái có cùng hành vi đối với thao tác hủy có thể được gom thành lớp:

| ID lớp trạng thái | Trạng thái | Hành vi với thao tác hủy |
|---|---|---|
| EP-STATE-01 | Chờ xác nhận, Đã xác nhận | Cho phép hủy nếu các điều kiện khác đạt |
| EP-STATE-02 | Đang học | Chỉ cho phép nếu quy tắc rút khóa học cho phép |
| EP-STATE-03 | Hoàn tất | Từ chối hủy |
| EP-STATE-04 | Đã hủy | Từ chối hủy lặp hoặc trả kết quả idempotent theo đặc tả |

Việc gom trạng thái Đang học thành lớp riêng là cần thiết nếu quy tắc rút khóa học khác với quy tắc hủy trước khi bắt đầu. Nếu nghiệp vụ quy định các trạng thái có hành vi giống nhau, có thể gom chúng vào cùng lớp đối với mục tiêu kiểm thử đang xét.

### 4.1. Phân biệt lớp trạng thái với chuyển trạng thái

Phân lớp trạng thái trả lời: “Ở trạng thái hiện tại này, hệ thống xử lý thao tác như thế nào?”

Kiểm thử chuyển trạng thái trả lời: “Từ trạng thái hiện tại, sự kiện nào có thể đưa đối tượng sang trạng thái tiếp theo?”

Hai kỹ thuật bổ sung cho nhau. Ví dụ:

| Trạng thái hiện tại | Sự kiện | Trạng thái sau xử lý | Kết quả |
|---|---|---|---|
| Chờ xác nhận | Xác nhận thanh toán | Đã xác nhận | Cho phép |
| Chờ xác nhận | Hủy đăng ký | Đã hủy | Cho phép |
| Đã xác nhận | Bắt đầu khóa học | Đang học | Cho phép |
| Đang học | Hoàn thành khóa học | Hoàn tất | Cho phép khi đủ điều kiện |
| Hoàn tất | Hủy đăng ký | Hoàn tất | Từ chối, trạng thái giữ nguyên |

Phân lớp trạng thái giúp chọn đại diện cho các nhóm hành vi. Kiểm thử chuyển trạng thái kiểm tra đường đi giữa các trạng thái và sự kiện kích hoạt. Với hệ thống có nhiều trạng thái hoặc tác động quan trọng, nên kết hợp cả hai.

### 4.2. Trạng thái ban đầu và trạng thái không hợp lệ

Một số hệ thống có thể gặp dữ liệu trạng thái không hợp lệ do lỗi tích hợp, dữ liệu cũ hoặc cập nhật không nhất quán. Nếu đặc tả quy định cách xử lý, hãy phân lớp riêng cho:

- Trạng thái hợp lệ nhưng không cho phép thao tác.
- Trạng thái hợp lệ và cho phép thao tác.
- Trạng thái không xác định hoặc không được hỗ trợ.
- Trạng thái thiếu hoặc chưa khởi tạo.

Không tự tạo ra yêu cầu rằng hệ thống phải hỗ trợ một trạng thái lỗi cụ thể. Nếu trạng thái không hợp lệ nằm ngoài hợp đồng dữ liệu, cần xác định liệu hệ thống phải từ chối an toàn, ghi log hay chuyển sang quy trình khôi phục.

## 5. Cách chọn đại diện từ mỗi lớp

Sau khi lập danh sách lớp, người kiểm thử cần chọn giá trị đại diện phù hợp. Một đại diện tốt là giá trị đủ điển hình để kiểm tra quy tắc của lớp và dễ tái hiện.

Các nguyên tắc chọn đại diện:

1. Chọn giá trị nằm rõ bên trong lớp, tránh vô tình chọn ngay ranh giới nếu mục tiêu là kiểm tra hành vi điển hình.
2. Chọn dữ liệu có thể tái tạo và kiểm soát được.
3. Với lớp không hợp lệ, chọn giá trị thể hiện đúng nguyên nhân không hợp lệ.
4. Nếu lớp có nhiều dạng dữ liệu có thể dẫn đến hành vi khác nhau, tách lớp hoặc chọn thêm đại diện.
5. Với kết quả đầu ra, chọn đầu vào có thể tạo ra kết quả thuộc đúng lớp cần xác minh.
6. Với trạng thái, tạo trạng thái ban đầu bằng tiền điều kiện rõ ràng hoặc một chuỗi chuyển trạng thái có thể lặp lại.

Ví dụ, khi kiểm tra lớp “số lượng lớn hơn 5”, giá trị 8 là đại diện điển hình. Giá trị 6 cũng hợp lệ nhưng không nhất thiết mang lại thông tin khác. Nếu có rủi ro về giới hạn tối đa của kiểu dữ liệu hoặc tràn số, đó là một mục tiêu riêng và cần bổ sung lớp hoặc test case phù hợp.

### 5.1. Một hay nhiều đại diện?

Một đại diện thường đủ khi lớp có quy tắc đơn giản và không có lý do nghi ngờ các vùng con xử lý khác nhau. Nên chọn nhiều đại diện khi:

- Có nhiều định dạng hoặc cách biểu diễn dữ liệu trong cùng miền.
- Dữ liệu được xử lý bởi nhiều thành phần khác nhau.
- Có lịch sử lỗi ở một vùng con của lớp.
- Lớp rộng và có các yếu tố rủi ro khác nhau.
- Cần kiểm tra tương thích giữa các nền tảng hoặc nguồn dữ liệu.

Phân lớp tương đương giúp giảm số trường hợp, nhưng không đặt ra giới hạn cứng một test case cho mỗi lớp. Số đại diện cần dựa trên rủi ro, độ phức tạp và bằng chứng thực tế.

## 6. Kết hợp phân lớp đầu vào, đầu ra và trạng thái

Trong một chức năng, ba góc nhìn thường xuất hiện cùng lúc. Một yêu cầu đăng ký khóa học có thể nhận đầu vào là tài khoản và mã lớp, kiểm tra trạng thái lớp, rồi trả đầu ra là đăng ký thành công hoặc từ chối.

Ví dụ rút gọn:

| Góc nhìn | Thuộc tính | Các lớp minh họa |
|---|---|---|
| Đầu vào | Tài khoản | Đang hoạt động / Bị khóa / Chưa xác minh |
| Đầu vào | Mã lớp | Tồn tại / Không tồn tại / Định dạng sai |
| Đầu vào | Số chỗ | Còn chỗ / Hết chỗ |
| Trạng thái | Lớp học | Mở / Đã đóng / Đã kết thúc |
| Đầu ra | Kết quả đăng ký | Thành công / Không đủ điều kiện / Lỗi dữ liệu / Xung đột |

Một test case có thể kiểm tra một tổ hợp gồm nhiều lớp và quan sát lớp đầu ra. Ví dụ: tài khoản đang hoạt động, mã lớp tồn tại, lớp mở và còn chỗ thì kết quả mong đợi là tạo đăng ký thành công. Nếu tài khoản bị khóa, hệ thống từ chối theo quy tắc quyền.

Không cần kiểm tra mọi tổ hợp giữa tất cả các lớp. Hãy xác định điều kiện nào độc lập, điều kiện nào phụ thuộc, và tổ hợp nào làm thay đổi hành vi. Nếu một điều kiện có thể che khuất điều kiện khác, cần kiểm tra riêng. Chẳng hạn, khi mã lớp sai định dạng, hệ thống có thể từ chối trước khi kiểm tra trạng thái tài khoản; test case cần tách các nguyên nhân nếu muốn xác minh từng quy tắc.

### 6.1. Ví dụ tập test đại diện

Giả sử quy tắc đơn giản là:

- Tài khoản phải đang hoạt động.
- Lớp phải đang mở và còn chỗ.
- Mã lớp phải tồn tại và đúng định dạng.

Một tập test đại diện có thể gồm:

| Test case | Tài khoản | Mã lớp | Trạng thái lớp | Kết quả mong đợi |
|---|---|---|---|---|
| TC-EP-01 | Hoạt động | Hợp lệ, tồn tại | Mở, còn chỗ | Tạo đăng ký |
| TC-EP-02 | Bị khóa | Hợp lệ, tồn tại | Mở, còn chỗ | Từ chối do tài khoản |
| TC-EP-03 | Hoạt động | Sai định dạng | Mở, còn chỗ | Từ chối dữ liệu |
| TC-EP-04 | Hoạt động | Không tồn tại | Mở, còn chỗ | Từ chối mã lớp |
| TC-EP-05 | Hoạt động | Hợp lệ, tồn tại | Đã đóng | Từ chối đăng ký |
| TC-EP-06 | Hoạt động | Hợp lệ, tồn tại | Mở, hết chỗ | Từ chối hoặc đưa vào danh sách chờ theo yêu cầu |

TC-EP-06 có hai khả năng kết quả. Khi viết test case chính thức, cần dùng quy tắc đã được xác nhận để chọn một kết quả mong đợi cụ thể. Bảng minh họa cho thấy vì sao yêu cầu phải quy định hành vi khi hết chỗ.

## 7. Quan hệ giữa phân lớp tương đương và giá trị biên

Phân lớp tương đương và phân tích giá trị biên thường được dùng cùng nhau:

- Phân lớp tương đương xác định các miền có hành vi được kỳ vọng giống nhau.
- Phân tích giá trị biên chọn các giá trị ở sát ranh giới giữa các miền.

Với số lượng đăng ký từ 1 đến 5, các lớp có thể là nhỏ hơn 1, từ 1 đến 5 và lớn hơn 5. Đại diện điển hình có thể là 0, 3 và 7. Sau đó, kiểm tra các điểm sát biên như 0, 1, 5 và 6 để phát hiện lỗi so sánh hoặc giới hạn.

| Mục tiêu | Giá trị | Lý do |
|---|---:|---|
| Đại diện lớp dưới miền hợp lệ | 0 | Kiểm tra lớp không hợp lệ |
| Ngay tại biên dưới | 1 | Kiểm tra giá trị nhỏ nhất hợp lệ |
| Bên trong lớp hợp lệ | 3 | Kiểm tra hành vi điển hình |
| Ngay tại biên trên | 5 | Kiểm tra giá trị lớn nhất hợp lệ |
| Ngay ngoài biên trên | 6 | Kiểm tra lớp không hợp lệ |

Không nên coi phân lớp tương đương đã bao gồm đầy đủ kiểm thử biên. Một đại diện nằm sâu trong lớp không phát hiện được lỗi dùng nhầm toán tử ở ranh giới.

## 8. Quy trình thực hiện phân lớp tương đương

Có thể áp dụng quy trình sau cho từng yêu cầu hoặc chức năng:

1. **Xác định mục tiêu kiểm thử:** nêu rõ quy tắc hoặc hành vi cần xác minh.
2. **Thu thập miền dữ liệu và trạng thái:** liệt kê đầu vào, đầu ra, trạng thái và điều kiện có liên quan từ yêu cầu đã được xác nhận.
3. **Tìm quy tắc tạo ra sự khác biệt:** xác định ngưỡng, kiểu dữ liệu, định dạng, quyền, trạng thái hoặc nhánh xử lý.
4. **Chia thành các lớp:** tách lớp hợp lệ và không hợp lệ; tách tiếp khi các phần tử có hành vi khác nhau.
5. **Kiểm tra tính bao phủ:** bảo đảm miền liên quan đã được phân loại, không có khoảng trống hoặc phần tử thuộc nhiều lớp theo cách gây nhầm lẫn.
6. **Chọn đại diện:** chọn giá trị hoặc trạng thái có thể tái hiện từ mỗi lớp, bổ sung đại diện khi rủi ro yêu cầu.
7. **Kết hợp với kỹ thuật khác:** thêm giá trị biên, bảng quyết định hoặc chuyển trạng thái khi phù hợp.
8. **Viết test case và truy vết:** ghi ID lớp, dữ liệu, tiền điều kiện, bước thực hiện, kết quả mong đợi và yêu cầu nguồn.
9. **Rà soát khi quy tắc thay đổi:** cập nhật lớp, đại diện và test case chịu ảnh hưởng.

### 8.1. Mẫu bảng phân lớp

Có thể dùng bảng sau để ghi lại kết quả phân tích:

| Trường | Nội dung |
|---|---|
| Requirement ID | ID yêu cầu nguồn |
| Test condition | Điều kiện cần xác minh |
| Thuộc tính / góc nhìn | Đầu vào, đầu ra hoặc trạng thái |
| ID lớp | Mã duy nhất của lớp |
| Miền hoặc điều kiện | Giá trị, trạng thái hoặc kết quả thuộc lớp |
| Loại lớp | Hợp lệ / Không hợp lệ / Kết quả / Trạng thái |
| Hành vi mong đợi | Hệ thống cần xử lý thế nào |
| Giá trị đại diện | Dữ liệu hoặc trạng thái được chọn |
| Test case liên quan | ID test case |
| Ghi chú / giả định | Điểm cần xác nhận hoặc rủi ro |

Ví dụ một dòng:

| Trường | Giá trị |
|---|---|
| Requirement ID | REQ-COURSE-08 |
| Test condition | Kiểm tra số chỗ còn lại |
| Thuộc tính / góc nhìn | Đầu vào |
| ID lớp | EP-SEAT-02 |
| Miền hoặc điều kiện | Số chỗ còn lại lớn hơn 0 |
| Loại lớp | Hợp lệ |
| Hành vi mong đợi | Cho phép tiếp tục kiểm tra điều kiện đăng ký khác |
| Giá trị đại diện | 3 chỗ |
| Test case liên quan | TC-COURSE-11 |
| Ghi chú / giả định | Cần kiểm tra giữ chỗ khi có đăng ký đồng thời |

## 9. Đánh giá chất lượng các lớp tương đương

Sau khi chia lớp, hãy kiểm tra các điểm sau:

- **Có cơ sở từ yêu cầu:** ranh giới và hành vi của lớp xuất phát từ quy tắc đã được xác nhận.
- **Bao phủ miền cần kiểm thử:** các giá trị hoặc trạng thái thuộc phạm vi đều được xem xét.
- **Hành vi nhất quán trong lớp:** các phần tử trong cùng lớp được kỳ vọng xử lý tương tự đối với mục tiêu kiểm thử.
- **Ranh giới rõ ràng:** biết giá trị nào thuộc lớp nào, kể cả trường hợp đúng tại ngưỡng.
- **Không gộp các nguyên nhân khác nhau một cách tùy tiện:** kiểu sai, thiếu dữ liệu và vượt ngưỡng có thể cần lớp riêng.
- **Có đại diện tái hiện được:** dữ liệu và trạng thái ban đầu có thể tạo lại khi thực thi.
- **Có truy vết:** lớp liên kết được với điều kiện kiểm thử, yêu cầu và test case.
- **Được xem xét theo rủi ro:** lớp có ảnh hưởng lớn hoặc lịch sử lỗi cao có thể cần nhiều hơn một đại diện.

Một lỗi thường gặp là chia lớp theo cách nhìn của người kiểm thử thay vì theo cách hệ thống xử lý. Ví dụ, chia số tiền thành “số nhỏ”, “số vừa” và “số lớn” mà không có ngưỡng nghiệp vụ sẽ không tạo ra các lớp có thể kiểm chứng. Một lỗi khác là tạo lớp quá rộng, trong đó có các giá trị dẫn đến kết quả khác nhau.

## 10. Những sai sót thường gặp

**Chỉ phân lớp đầu vào:** Người kiểm thử kiểm tra dữ liệu được gửi nhưng không xác minh các nhóm kết quả mà hệ thống trả về hoặc các trạng thái có thể thực hiện thao tác tiếp theo. Hãy xác định góc nhìn phù hợp với mục tiêu của yêu cầu.

**Gộp lớp theo kiểu dữ liệu:** Hai giá trị cùng là chuỗi hoặc số có thể thuộc các lớp khác nhau do quy tắc định dạng, giới hạn hoặc quyền. Hãy phân lớp theo hành vi mong đợi.

**Bỏ qua lớp không hợp lệ:** Chỉ kiểm tra dữ liệu hợp lệ khiến các lỗi nhập liệu, quyền và trạng thái bất thường không được bao phủ. Hãy xác định các lớp bị từ chối và hành vi từ chối cần thiết.

**Chọn đại diện sát biên mà không có chủ đích:** Nếu mục tiêu là kiểm tra hành vi điển hình của lớp, hãy chọn giá trị nằm bên trong lớp. Dành các giá trị sát ngưỡng cho phân tích giá trị biên.

**Giả định mọi tổ hợp đều cần kiểm tra:** Nhân toàn bộ lớp của mọi thuộc tính có thể tạo ra số lượng test case rất lớn. Hãy chọn tổ hợp theo phụ thuộc nghiệp vụ, nhánh quyết định và rủi ro.

**Không tách lớp khi phát hiện hành vi khác nhau:** Nếu một phần của lớp được xử lý khác, lớp hiện tại không còn phù hợp. Hãy cập nhật phân lớp và các test case liên quan.

**Không cập nhật khi yêu cầu thay đổi:** Thay đổi ngưỡng, trạng thái hoặc quy tắc đầu ra có thể làm thay đổi toàn bộ lớp. Hãy rà soát lại bảng phân lớp và truy vết khi có thay đổi.

## Kết luận

Phân lớp tương đương giúp giảm số lượng trường hợp cần kiểm tra bằng cách nhóm các đầu vào, đầu ra hoặc trạng thái có hành vi được kỳ vọng tương tự. Người kiểm thử cần dựa vào quy tắc nghiệp vụ để xác định lớp hợp lệ và không hợp lệ, chọn đại diện có thể tái hiện, kiểm tra ranh giới bằng kỹ thuật bổ sung và liên kết từng lớp với test case cùng yêu cầu nguồn. Khi phân lớp đúng, bộ test tập trung vào những khác biệt thực sự trong hành vi hệ thống và tạo ra độ bao phủ có ý nghĩa.
