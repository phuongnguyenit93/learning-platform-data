# Giới hạn của phân lớp khi bên trong lớp có hành vi khác nhau

Trong **VALIDATION_TESTING_TEST_DESIGN**, phân lớp tương đương giúp giảm số lượng test bằng cách chia miền đầu vào thành các nhóm mà các giá trị trong cùng nhóm được kỳ vọng xử lý theo cùng một quy tắc. Nhóm có thể chọn một hoặc một số giá trị đại diện thay vì kiểm tra mọi giá trị. Cách làm này hiệu quả khi lớp được xác định đúng theo hành vi cần kiểm tra.

Giới hạn xuất hiện khi một lớp được tạo chỉ dựa trên hình thức hoặc giá trị của một đầu vào, trong khi kết quả thực tế còn phụ thuộc vào trạng thái, quyền, dữ liệu liên quan, thời điểm, cấu hình hoặc một điều kiện khác. Khi đó, các giá trị nằm trong cùng lớp tưởng như tương đương nhưng lại dẫn đến những hành vi khác nhau. Một test đại diện có thể PASS trong khi các trường hợp khác trong lớp vẫn có lỗi.

Điểm cốt lõi là **tương đương phải được xét theo hành vi và trong một ngữ cảnh xác định**. Nếu ngữ cảnh thay đổi làm kết quả mong đợi thay đổi, nhóm cần tinh chỉnh lớp hoặc mô hình hóa thêm chiều điều kiện liên quan.

## 1. Phân lớp tương đương dựa trên giả định nào?

Phân lớp tương đương (equivalence partitioning) chia miền đầu vào thành các lớp sao cho các giá trị trong một lớp được kỳ vọng có cách xử lý tương đương đối với mục tiêu kiểm thử. Các lớp thường gồm:

- **Lớp hợp lệ:** giá trị thỏa điều kiện đầu vào và có thể được xử lý theo luồng nghiệp vụ tương ứng.
- **Lớp không hợp lệ:** giá trị vi phạm một hoặc nhiều quy tắc xác thực hoặc điều kiện đầu vào.

Ví dụ, nếu một trường số lượng chỉ chấp nhận số nguyên dương từ 1 đến 10, có thể tạo ba lớp cơ bản:

| Lớp | Miền giá trị | Hành vi mong đợi |
|---|---|---|
| Không hợp lệ thấp | Nhỏ hơn 1 | Từ chối theo quy tắc xác thực |
| Hợp lệ | Từ 1 đến 10 | Chấp nhận dữ liệu số lượng |
| Không hợp lệ cao | Lớn hơn 10 | Từ chối theo quy tắc xác thực |

Trong mỗi lớp, nhóm chọn giá trị đại diện để kiểm tra quy tắc. Tuy nhiên, giả định này chỉ đúng nếu các giá trị trong lớp thực sự tương đương đối với mục tiêu đang xét. Nếu giá trị 1 và 10 kích hoạt các quy tắc nghiệp vụ khác nhau, hoặc kết quả còn phụ thuộc vào tồn kho, lớp hợp lệ ban đầu cần được xem xét lại.

### Tương đương về hành vi không có nghĩa là đầu ra giống hệt

Hai giá trị có thể tạo ra dữ liệu đầu ra khác nhau nhưng vẫn tương đương về quy tắc xử lý. Ví dụ, hai mã sản phẩm khác nhau đều được chấp nhận, mỗi mã tạo một dòng hàng tương ứng. Giá trị mã và nội dung phản hồi khác nhau, nhưng cả hai cùng đi qua quy tắc chấp nhận sản phẩm hợp lệ.

Ngược lại, hai giá trị có cùng định dạng hoặc cùng nằm trong một khoảng số có thể không tương đương nếu một giá trị được chấp nhận còn giá trị kia bị từ chối do trạng thái hoặc điều kiện nghiệp vụ. Hãy so sánh hành vi có ý nghĩa đối với test: quyết định chấp nhận/từ chối, mã lỗi, trạng thái, dữ liệu được ghi nhận và tác dụng phụ.

## 2. Vì sao một lớp có thể chứa nhiều hành vi?

Một lớp thường được tạo bằng cách nhìn vào một trường đầu vào riêng lẻ. Nhưng hệ thống thường quyết định dựa trên nhiều yếu tố. Một giá trị có thể hợp lệ về cú pháp nhưng không hợp lệ trong ngữ cảnh nghiệp vụ.

Các chiều ngữ cảnh thường bị bỏ sót:

- **Trạng thái đối tượng:** tài khoản đang hoạt động, bị khóa hay đã đóng; đơn đang chờ hay đã hoàn tất.
- **Quyền và vai trò:** cùng một yêu cầu nhưng người dùng khác quyền có thể nhận kết quả khác.
- **Dữ liệu liên quan:** email đã tồn tại hay chưa, sản phẩm còn hàng hay không, số dư có đủ hay không.
- **Thời gian:** mã còn hạn hay đã hết hạn; giao dịch đến trước hay sau thời điểm đóng sổ.
- **Cấu hình:** tính năng đang bật hay tắt, chính sách áp dụng theo môi trường hoặc nhóm khách hàng.
- **Tương tác giữa đầu vào:** một giá trị riêng lẻ hợp lệ nhưng tổ hợp với giá trị khác lại vi phạm quy tắc.
- **Lịch sử và số lần sử dụng:** hạn mức trong ngày, số lần thử, số lần dùng mã khuyến mại.
- **Nguồn và thứ tự sự kiện:** cùng payload nhưng đến ở trạng thái khác nhau hoặc được gửi lặp.

Do đó, không thể kết luận một lớp đồng nhất chỉ vì các giá trị có cùng kiểu dữ liệu, định dạng, khoảng số hoặc kết quả xác thực cú pháp.

## 3. Ví dụ: email hợp lệ nhưng kết quả đăng ký khác nhau

Giả sử yêu cầu đăng ký quy định:

- Email phải đúng định dạng.
- Email chưa được sử dụng thì hệ thống tạo tài khoản ở trạng thái chờ xác minh.
- Email đã được sử dụng thì hệ thống từ chối tạo tài khoản trùng theo chính sách đã công bố.

Nếu chỉ phân lớp theo định dạng, nhóm có thể tạo:

| Lớp đầu vào | Ví dụ |
|---|---|
| Email sai định dạng | user@ |
| Email đúng định dạng | user@example.test |

Lớp email đúng định dạng lại chứa hai hành vi:

| Email đúng định dạng | Trạng thái dữ liệu ban đầu | Hành vi mong đợi |
|---|---|---|
| Chưa tồn tại | Chưa có tài khoản dùng email này | Tạo tài khoản chờ xác minh |
| Đã tồn tại | Đã có tài khoản dùng email này | Từ chối tạo tài khoản trùng theo hợp đồng |

Một test chỉ dùng email mới không đại diện cho trường hợp email đã tồn tại. Phân lớp cần xét cả đầu vào lẫn ngữ cảnh dữ liệu:

| Lớp hành vi tinh chỉnh | Điều kiện email | Trạng thái ban đầu | Hành vi |
|---|---|---|---|
| EP-EMAIL-01 | Sai định dạng | Bất kỳ | Từ chối xác thực |
| EP-EMAIL-02 | Đúng định dạng | Chưa được sử dụng | Tạo tài khoản chờ xác minh |
| EP-EMAIL-03 | Đúng định dạng | Đã được sử dụng | Từ chối theo chính sách tài khoản trùng |

Lớp ban đầu không nhất thiết “sai” khi nó được dùng để kiểm tra cú pháp email. Nó chỉ không đủ để đại diện cho toàn bộ hành vi đăng ký. Hãy xác định rõ mục tiêu: kiểm tra validator định dạng hay kiểm tra kết quả nghiệp vụ của quy trình đăng ký.

## 4. Ví dụ: số tiền hợp lệ nhưng phụ thuộc vào ngữ cảnh tài khoản

Giả sử một chức năng rút tiền chấp nhận số tiền là số dương. Nhóm phân lớp mọi số tiền từ 1 đến hạn mức giao dịch thành một lớp hợp lệ. Tuy nhiên, giao dịch còn phụ thuộc vào:

- Tài khoản có đang hoạt động không.
- Số dư khả dụng có đủ không.
- Hạn mức còn lại trong ngày có đủ không.
- Giao dịch có bị quy tắc kiểm soát rủi ro chặn không.

Cùng một số tiền 500.000 đồng có thể được chấp nhận ở tài khoản A nhưng bị từ chối ở tài khoản B vì số dư hoặc hạn mức còn lại khác nhau. Đầu vào tiền là như nhau, nhưng trạng thái ban đầu không giống nhau.

| Số tiền | Tài khoản | Số dư khả dụng | Hạn mức còn lại | Kết quả |
|---:|---|---:|---:|---|
| 500.000 | Hoạt động | 1.000.000 | 700.000 | Chấp nhận nếu các điều kiện khác đạt |
| 500.000 | Hoạt động | 300.000 | 700.000 | Từ chối do không đủ số dư |
| 500.000 | Hoạt động | 1.000.000 | 200.000 | Từ chối do vượt hạn mức còn lại |
| 500.000 | Bị khóa | 1.000.000 | 700.000 | Từ chối do trạng thái tài khoản |

Nếu test chỉ ghi “số tiền thuộc lớp hợp lệ”, người đọc không biết cần chuẩn bị số dư, hạn mức và trạng thái tài khoản nào. Test case phải ghi các điều kiện này trong preconditions và initial state, hoặc phân lớp chúng thành các chiều độc lập.

## 5. Nhận biết lớp không đồng nhất

Một lớp có thể đang chứa nhiều hành vi nếu xuất hiện một trong các dấu hiệu:

1. Cùng lớp nhưng một số giá trị được chấp nhận, một số bị từ chối trong cùng ngữ cảnh.
2. Cùng lớp và cùng quyết định chấp nhận nhưng mã lỗi, trạng thái hoặc tác dụng phụ khác nhau có ý nghĩa theo hợp đồng.
3. Kết quả thay đổi khi trạng thái, quyền, dữ liệu nền hoặc thời điểm thay đổi.
4. Một test đại diện PASS nhưng lịch sử lỗi cho thấy các trường hợp khác trong lớp từng thất bại.
5. Quy tắc nghiệp vụ có điều kiện phụ nhưng bảng phân lớp chỉ xét một trường.
6. Test chỉ bao phủ giá trị thông thường mà không thử các ngữ cảnh có thể làm đổi quyết định.
7. Người viết test không thể giải thích vì sao mọi giá trị trong lớp được kỳ vọng có cùng cách xử lý.

### Câu hỏi kiểm tra tính đồng nhất

Với mỗi lớp, hãy thử hỏi:

- Nếu thay một giá trị đại diện bằng giá trị khác trong cùng lớp, kết quả nghiệp vụ có còn tương đương không?
- Câu trả lời có thay đổi nếu giữ nguyên đầu vào nhưng đổi trạng thái hoặc dữ liệu liên quan không?
- Có điều kiện nào trong yêu cầu làm một phần lớp đi theo nhánh khác không?
- Có tác dụng phụ nào chỉ xảy ra với một nhóm con không?
- Test hiện tại có thể PASS dù một nhóm con bị xử lý sai không?

Nếu câu trả lời cho thấy có khác biệt đáng kể, hãy tách lớp hoặc ghi rõ điều kiện ngữ cảnh cần giữ cố định khi chọn đại diện.

## 6. Tinh chỉnh lớp theo quy tắc và ngữ cảnh

Khi phát hiện lớp không đồng nhất, không nên chia tùy ý theo từng giá trị. Hãy tìm điều kiện trong yêu cầu tạo ra khác biệt về hành vi.

Quy trình tinh chỉnh:

1. **Xác định mục tiêu test.** Làm rõ đang kiểm tra cú pháp, quy tắc nghiệp vụ, trạng thái hay toàn bộ luồng.
2. **Ghi lớp ban đầu.** Nêu miền giá trị và lý do các giá trị được xem là tương đương.
3. **Liệt kê ngữ cảnh liên quan.** Tìm trạng thái, quyền, dữ liệu nền, thời gian và cấu hình có thể thay đổi kết quả.
4. **Đối chiếu với quy tắc.** Tìm điều kiện hoặc nhánh quyết định khiến các trường hợp khác nhau.
5. **Tách theo hành vi.** Tạo lớp con sao cho mỗi lớp có một expected behavior rõ trong ngữ cảnh đã xác định.
6. **Chọn đại diện.** Chọn giá trị đại diện cho từng lớp con và thêm giá trị biên khi cần.
7. **Kiểm tra tương tác.** Xem các chiều điều kiện có tương tác với nhau hay có thể kiểm thử độc lập.
8. **Đánh giá rủi ro.** Bổ sung trường hợp có tác động lớn, lịch sử lỗi hoặc xác suất cao.
9. **Truy vết.** Liên kết lớp con và test case với yêu cầu hoặc quy tắc tạo ra sự khác biệt.

Sơ đồ:

~~~mermaid
flowchart TD
    A[Chọn đầu vào và mục tiêu kiểm thử] --> B[Tạo lớp tương đương ban đầu]
    B --> C[Kiểm tra hành vi trong lớp]
    C --> D{Mọi trường hợp cùng hành vi?}
    D -- Có --> E[Chọn giá trị đại diện]
    D -- Không --> F[Tìm điều kiện làm đổi hành vi]
    F --> G[Tách lớp theo quy tắc hoặc ngữ cảnh]
    G --> C
    E --> H[Bổ sung biên và trường hợp rủi ro]
    H --> I[Viết test và truy vết yêu cầu]
~~~

## 7. Dùng bảng quyết định khi nhiều điều kiện cùng ảnh hưởng

Khi hành vi phụ thuộc nhiều điều kiện, bảng quyết định giúp thể hiện tổ hợp và kết quả thay vì tạo một lớp đơn cho từng trường riêng lẻ.

Ví dụ rút tiền:

| Tài khoản hoạt động | Số dư đủ | Hạn mức ngày đủ | Kết quả |
|---|---|---|---|
| Có | Có | Có | Chấp nhận |
| Có | Không | Có | Từ chối do số dư |
| Có | Có | Không | Từ chối do hạn mức |
| Không | Không áp dụng | Không áp dụng | Từ chối do tài khoản không hoạt động |

Bảng đầy đủ có thể có nhiều tổ hợp hơn. Hãy dùng quy tắc nghiệp vụ để loại bỏ tổ hợp không thể xảy ra hoặc không có ý nghĩa. Không gộp các hàng nếu chúng tạo ra kết quả, mã lỗi, trạng thái hay tác dụng phụ khác nhau theo hợp đồng.

Nếu một điều kiện có thể ảnh hưởng độc lập đến quyết định, test cần chứng minh điều đó. Ví dụ, khi kiểm tra hạn mức, giữ tài khoản hoạt động và số dư đủ để cô lập điều kiện hạn mức. Khi kiểm tra số dư, giữ các điều kiện khác ở trạng thái đạt.

## 8. Kết hợp phân lớp với giá trị biên

Phân lớp tương đương giúp chọn nhóm đại diện; phân tích giá trị biên tập trung vào vùng gần nơi hành vi thay đổi. Hai kỹ thuật bổ sung cho nhau.

Giả sử số lượng mỗi dòng được phép từ 1 đến 10, nhưng còn phải nhỏ hơn hoặc bằng lượng hàng khả dụng. Các lớp theo miền đầu vào có thể là:

- Nhỏ hơn 1.
- Từ 1 đến 10.
- Lớn hơn 10.

Nhưng trong lớp hợp lệ từ 1 đến 10, kết quả còn phụ thuộc tồn kho. Nếu tồn kho là 4, số lượng 3 và 4 có thể được chấp nhận, còn 5 bị từ chối. Vì vậy, cần xem xét thêm biên theo tồn kho:

| Điều kiện | Giá trị đại diện |
|---|---|
| Số lượng nhỏ hơn cận dưới | 0 |
| Cận dưới hợp lệ | 1 |
| Giá trị giữa miền | 5 |
| Cận trên hợp lệ | 10 |
| Lớn hơn cận trên | 11 |
| Theo tồn kho khả dụng 4 | 3, 4, 5 |

Không phải lúc nào cũng cần chạy mọi tổ hợp giữa mọi biên. Hãy xác định biên nào gắn với quy tắc riêng và chọn test dựa trên rủi ro. Nếu tồn kho có thể thay đổi đồng thời, cần thêm kịch bản cạnh tranh thay vì chỉ kiểm tra một snapshot tĩnh.

## 9. Khi nào nên tách lớp, khi nào nên giữ lớp?

Tách lớp khi có căn cứ cho thấy nhóm con đi theo quy tắc hoặc hành vi khác nhau. Giữ lớp khi khác biệt không ảnh hưởng đến mục tiêu, kết quả được yêu cầu hoặc rủi ro đang kiểm thử.

| Tình huống | Quyết định gợi ý | Lý do |
|---|---|---|
| Hai email hợp lệ khác tên miền nhưng cùng được xử lý theo một quy tắc | Có thể giữ cùng lớp | Tên miền không làm đổi hành vi theo yêu cầu |
| Email hợp lệ đã tồn tại và email hợp lệ chưa tồn tại | Tách lớp | Một trường hợp tạo tài khoản, trường hợp kia bị từ chối |
| Hai mã sản phẩm khác nhau nhưng cùng trạng thái được bán và cùng quy tắc giá | Có thể giữ cùng lớp | Giá trị định danh khác nhưng hành vi tương đương |
| Sản phẩm đang bán và sản phẩm ngừng bán | Tách lớp | Quy tắc chấp nhận khác nhau |
| Hai số tiền khác nhau nhưng đều nằm trong miền hợp lệ, cùng điều kiện tài khoản và không có quy tắc phụ | Có thể giữ cùng lớp | Cùng quyết định nghiệp vụ trong ngữ cảnh cố định |
| Cùng số tiền nhưng hạn mức hoặc số dư khác nhau | Tách theo ngữ cảnh | Kết quả phụ thuộc trạng thái tài khoản |
| Hai kiểu lỗi đều bị từ chối nhưng hợp đồng quy định mã lỗi khác nhau | Tách nếu mã lỗi thuộc mục tiêu test | Expected result quan sát được khác nhau |

Không tách lớp chỉ vì giá trị khác nhau. Cũng không gộp lớp chỉ vì mọi trường hợp đều có kết quả chung là “không thành công”; mã lỗi, trạng thái, dữ liệu bị thay đổi và tác dụng phụ có thể khác nhau đáng kể.

## 10. Tránh bùng nổ số lượng tổ hợp

Khi bổ sung nhiều chiều ngữ cảnh, số tổ hợp có thể tăng nhanh. Nếu có 4 điều kiện, mỗi điều kiện có 2 giá trị, số tổ hợp toàn phần có thể lên đến 16. Với nhiều trường hơn, kiểm tra tất cả tổ hợp có thể không khả thi.

Để kiểm soát số test:

- **Tách mục tiêu:** kiểm tra một quy tắc hoặc một điều kiện tại một thời điểm khi cần cô lập nguyên nhân.
- **Dùng bảng quyết định rút gọn:** loại bỏ tổ hợp không thể xảy ra hoặc tạo cùng hành vi theo quy tắc đã xác nhận.
- **Giữ các điều kiện khác cố định:** khi xác minh một chiều, đặt các chiều còn lại ở trạng thái kiểm soát.
- **Dùng pairwise hoặc combinatorial testing:** khi rủi ro chủ yếu nằm ở tương tác giữa các cặp yếu tố và không có yêu cầu phải kiểm tra toàn bộ tổ hợp.
- **Kiểm tra toàn bộ tổ hợp quan trọng:** với quyền truy cập, giao dịch tài chính, an toàn dữ liệu hoặc điều kiện có tác động nghiêm trọng.
- **Ưu tiên theo rủi ro:** chọn các tổ hợp có xác suất, tác động hoặc lịch sử lỗi cao.

Pairwise không bảo đảm phát hiện lỗi chỉ xuất hiện khi ba hoặc nhiều điều kiện kết hợp. Nếu yêu cầu có một điều kiện AND gồm nhiều thành phần hoặc rủi ro cao, hãy bổ sung tổ hợp cần thiết thay vì dựa hoàn toàn vào pairwise.

## 11. Từ lớp tinh chỉnh đến test case

Mỗi lớp cần có mã, mô tả miền, điều kiện ngữ cảnh, expected behavior và test case đại diện. Một cấu trúc truy vết có thể dùng:

| Trường | Nội dung |
|---|---|
| Class ID | Mã lớp tương đương |
| Miền đầu vào | Giá trị hoặc điều kiện thuộc lớp |
| Ngữ cảnh cố định | Trạng thái, quyền, cấu hình và dữ liệu liên quan |
| Quy tắc nguồn | Yêu cầu hoặc quy tắc nghiệp vụ |
| Expected behavior | Quyết định, phản hồi, trạng thái và tác dụng phụ |
| Giá trị đại diện | Dữ liệu cụ thể được chọn |
| Test ID | Mã test case kiểm tra lớp |
| Lý do chọn | Đại diện, biên, rủi ro hoặc lịch sử lỗi |

Ví dụ đăng ký tài khoản:

~~~text
Class ID: EP-EMAIL-02
Miền đầu vào:
  Email đúng định dạng.
Ngữ cảnh:
  Email chưa được sử dụng; hệ thống đăng ký đang bật.
Quy tắc:
  REQ-REG-01
Expected behavior:
  Tạo tài khoản ở trạng thái PENDING_VERIFICATION.
Giá trị đại diện:
  user.new@example.test
Test ID:
  TC-REG-004
~~~

Lớp đối ứng:

~~~text
Class ID: EP-EMAIL-03
Miền đầu vào:
  Email đúng định dạng.
Ngữ cảnh:
  Email đã thuộc một tài khoản hiện có.
Quy tắc:
  REQ-REG-02
Expected behavior:
  Từ chối tạo tài khoản trùng theo hợp đồng.
  Tài khoản hiện có không bị thay đổi.
Test ID:
  TC-REG-005
~~~

Các mã yêu cầu và test ID trong ví dụ chỉ minh họa. Trong dự án thật, sử dụng mã và nguồn đã được thống nhất.

## 12. Những lỗi thường gặp

1. **Chia lớp chỉ theo kiểu dữ liệu.** Hai chuỗi cùng định dạng có thể có trạng thái hoặc quyền sở hữu khác nhau.
2. **Coi lớp hợp lệ về cú pháp là hợp lệ về nghiệp vụ.** Email đúng định dạng vẫn có thể đã tồn tại; số tiền dương vẫn có thể vượt số dư.
3. **Bỏ qua ngữ cảnh.** Không ghi trạng thái đối tượng, quyền, thời gian hoặc dữ liệu nền làm test không thể tái hiện.
4. **Chọn một đại diện rồi suy rộng.** Một giá trị PASS không chứng minh mọi giá trị trong lớp được xử lý đúng.
5. **Gộp các lỗi khác nhau thành một lớp từ chối.** Mã lỗi, trạng thái và tác dụng phụ có thể cần được kiểm tra riêng.
6. **Tách lớp tùy tiện.** Chia theo từng giá trị mà không có khác biệt về hành vi làm tăng test mà không tăng độ bao phủ có ý nghĩa.
7. **Bỏ qua tương tác giữa điều kiện.** Các chiều riêng lẻ có thể hợp lệ nhưng kết hợp lại tạo một nhánh khác.
8. **Chỉ kiểm tra giá trị giữa miền.** Lỗi có thể nằm ở biên hoặc ở điều kiện phụ như hạn mức, thời gian và tồn kho.
9. **Dùng pairwise cho mọi rủi ro.** Một số quy tắc cần kiểm tra tổ hợp nhiều chiều hoặc toàn bộ nhánh quyết định.
10. **Không cập nhật lớp khi yêu cầu đổi.** Lớp cũ có thể không còn đồng nhất theo quy tắc mới.

## 13. Checklist đánh giá một lớp tương đương

- [ ] Mục tiêu kiểm thử và hành vi cần so sánh đã được xác định.
- [ ] Miền giá trị của lớp có căn cứ từ yêu cầu hoặc quy tắc.
- [ ] Các điều kiện ngữ cảnh có thể làm đổi hành vi đã được nhận diện.
- [ ] Những giá trị trong lớp có expected behavior tương đương khi ngữ cảnh được giữ cố định.
- [ ] Các khác biệt về mã lỗi, trạng thái và tác dụng phụ đã được xem xét.
- [ ] Có giá trị đại diện và giá trị biên phù hợp.
- [ ] Các tương tác có rủi ro cao được kiểm tra bằng tổ hợp phù hợp.
- [ ] Số lượng lớp không bị tăng chỉ vì các giá trị khác nhau về hình thức.
- [ ] Mỗi lớp có liên kết đến yêu cầu và test case.
- [ ] Lý do gộp hoặc tách lớp có thể giải thích và xem xét lại.

## 14. Bài tập áp dụng

Một hệ thống cho phép tải tệp lên với giới hạn kích thước từ 1 KB đến 10 MB. Tệp còn phải thuộc loại được hỗ trợ, người dùng có quyền tải lên và thư mục đích chưa bị khóa.

Hãy thực hiện:

1. Tạo các lớp ban đầu chỉ dựa trên kích thước tệp.
2. Xác định vì sao lớp kích thước hợp lệ có thể chứa nhiều hành vi khi loại tệp hoặc quyền người dùng thay đổi.
3. Tạo các lớp hoặc chiều ngữ cảnh bổ sung cho loại tệp, quyền và trạng thái thư mục.
4. Dùng bảng quyết định để chọn các tổ hợp chấp nhận và từ chối quan trọng.
5. Chọn giá trị biên 0 KB, 1 KB, 10 MB và lớn hơn 10 MB theo cách biểu diễn dung lượng được quy định.
6. Viết test case cho một tệp có kích thước hợp lệ nhưng loại không được hỗ trợ, và một tệp hợp lệ trong thư mục bị khóa.
7. Chọn các tổ hợp rủi ro cao cần kiểm tra toàn bộ; giải thích trường hợp nào có thể dùng pairwise.

**Tiêu chí tự đánh giá:** Mỗi lớp có expected behavior rõ trong một ngữ cảnh xác định; không gộp trường hợp chỉ vì cùng kích thước; không tạo quá nhiều lớp vô căn cứ; giá trị đại diện, biên và tổ hợp rủi ro được liên kết với yêu cầu.

Phân lớp tương đương là kỹ thuật chọn test dựa trên giả định các giá trị trong một nhóm có cách xử lý tương tự. Khi nhóm kiểm tra cả ngữ cảnh và các điều kiện làm thay đổi hành vi, lớp sẽ phản ánh đúng quy tắc hơn. Việc tinh chỉnh có căn cứ, kết hợp bảng quyết định, giá trị biên và ưu tiên rủi ro giúp tăng khả năng phát hiện lỗi mà không tạo ra số lượng test không cần thiết.
