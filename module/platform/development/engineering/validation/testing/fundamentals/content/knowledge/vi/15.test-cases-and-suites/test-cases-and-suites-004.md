# Dữ liệu đầu vào và các thao tác thực hiện

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt dữ liệu đầu vào, tiền điều kiện, thao tác thực hiện và kết quả mong đợi trong một ca kiểm thử.
2. Chọn dữ liệu đại diện bằng phân hoạch tương đương, giá trị biên, bảng quyết định và chuyển trạng thái.
3. Xác định dữ liệu hợp lệ, không hợp lệ, dữ liệu thiếu, dữ liệu trùng và dữ liệu ở trạng thái đặc biệt.
4. Viết các bước thực hiện rõ ràng, có thể lặp lại và đủ chi tiết để người khác tái hiện.
5. Kiểm soát tính độc lập, khả năng tái lập, quyền riêng tư và việc dọn dẹp dữ liệu sau khi chạy.
6. Tổ chức dữ liệu và bước thực hiện để hỗ trợ kiểm thử thủ công, tự động và bộ kiểm thử có thể bảo trì.

## 1. Một test case cần nói rõ điều gì được đưa vào và điều gì sẽ xảy ra?

Một ca kiểm thử (test case) mô tả một mục tiêu kiểm tra cùng các điều kiện cần thiết để thực hiện và đánh giá mục tiêu đó. Hai phần thường quyết định khả năng tái hiện là **dữ liệu đầu vào (test input/data)** và **các thao tác thực hiện (test steps)**.

Ví dụ, một cửa hàng trực tuyến cho phép khách thêm sản phẩm vào giỏ và đặt hàng. Câu “Kiểm tra khách mua được sản phẩm” chưa đủ để chạy:

- Sản phẩm nào được chọn? Giá bao nhiêu? Còn tồn kho hay không?
- Khách đã đăng nhập chưa? Tài khoản có bị khóa không?
- Số lượng mua là 1, 0 hay vượt tồn kho?
- Mã giảm giá có hợp lệ không?
- Người kiểm thử cần thao tác theo trình tự nào?
- Sau thao tác, cần quan sát tổng tiền, đơn hàng, tồn kho hay thông báo nào?

Nếu dữ liệu không được nêu rõ, mỗi người có thể tự chọn một sản phẩm và một tài khoản khác nhau. Nếu các bước mơ hồ, mỗi người có thể thực hiện theo trình tự khác nhau. Khi kết quả khác nhau, nhóm khó biết nguyên nhân nằm ở sản phẩm, dữ liệu hay cách thực thi.

Một test case có thể được diễn đạt theo cấu trúc:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Mục tiêu | Muốn xác minh hành vi nào? | Khách đặt được sản phẩm khi tồn kho đủ. |
| Cơ sở kiểm thử | Kỳ vọng dựa trên yêu cầu hoặc quy tắc nào? | Quy tắc số lượng đặt không vượt tồn kho. |
| Tiền điều kiện | Trạng thái nào cần có trước khi bắt đầu? | Khách đã đăng nhập; sản phẩm đang bán và còn 5 đơn vị. |
| Dữ liệu đầu vào | Giá trị cụ thể nào được sử dụng? | SKU-100, quantity=2, customer=C-101. |
| Các bước | Người kiểm thử hoặc script phải làm gì? | Mở sản phẩm, nhập số lượng, thêm giỏ, xác nhận đặt hàng. |
| Kết quả mong đợi | Điều gì phải quan sát được? | Đơn được tạo với 2 sản phẩm; tồn kho giảm đúng 2. |
| Bằng chứng | Lấy căn cứ ở đâu? | Mã đơn, phản hồi API và trạng thái tồn kho. |

Không phải mọi ca đều cần nhiều bước hoặc nhiều trường dữ liệu. Một unit test có thể chỉ cần một giá trị đầu vào và một assertion. Một ca end-to-end có thể cần tài khoản, dữ liệu, thiết bị, thao tác qua nhiều màn hình và kiểm tra trạng thái ở nhiều hệ thống. Mức chi tiết phải phù hợp với mục tiêu và cấp độ kiểm thử.

## 2. Phân biệt dữ liệu đầu vào, tiền điều kiện và kết quả mong đợi

Ba khái niệm thường xuất hiện cùng nhau nhưng có vai trò khác nhau.

### 2.1. Dữ liệu đầu vào (test input)

Dữ liệu đầu vào là các giá trị được cung cấp cho hệ thống hoặc thành phần trong quá trình kiểm thử. Chúng có thể gồm:

- Dữ liệu người dùng nhập: tên, email, số lượng, ngày tháng, mã giảm giá.
- Dữ liệu trong request: path, query parameter, header, body hoặc message.
- Dữ liệu được chọn từ hệ thống: sản phẩm, tài khoản, đơn hàng, bản ghi.
- Dữ liệu môi trường: múi giờ, cấu hình, feature flag, ngưỡng hoặc thời gian giả lập.
- Dữ liệu trạng thái được chuẩn bị trước: tồn kho, số dư, quyền, trạng thái đơn.

Một giá trị đầu vào nên được ghi đủ định dạng và đơn vị. Ví dụ **price=100000** chưa nói rõ đơn vị tiền, loại dữ liệu hay quy tắc làm tròn. Viết “100.000 đồng, lưu theo đơn vị đồng nguyên, kiểu số nguyên” rõ hơn nếu đó là hợp đồng của hệ thống.

### 2.2. Tiền điều kiện (precondition)

Tiền điều kiện mô tả trạng thái cần có trước khi thực hiện ca. Ví dụ:

- Khách C-101 đã đăng nhập.
- SKU-100 đang được phép bán.
- Tồn kho ban đầu là 5 đơn vị.
- Giỏ hàng chưa có SKU-100.
- Không có tiến trình khác thay đổi tồn kho trong lúc chuẩn bị ca.

Tiền điều kiện có thể được tạo bởi dữ liệu đầu vào hoặc bởi một bước setup. Tuy nhiên, không phải mọi điều kiện đều là giá trị được nhập trực tiếp trong thao tác. Tồn kho 5 đơn vị có thể là trạng thái đã được thiết lập trong cơ sở dữ liệu test, còn **quantity=2** là giá trị người dùng gửi.

### 2.3. Kết quả mong đợi (expected result)

Kết quả mong đợi là hành vi hoặc trạng thái cần đạt sau khi thực hiện. Nó phải được suy ra từ yêu cầu, quy tắc hoặc nguồn đối chiếu đã được thống nhất, không lấy tùy tiện từ kết quả hiện tại của phần mềm.

Ví dụ:

- Request được chấp nhận.
- Đơn hàng có đúng hai đơn vị SKU-100.
- Tồn kho giảm từ 5 xuống 3.
- Hệ thống trả mã đơn duy nhất.
- Không tạo đơn thứ hai khi cùng yêu cầu được gửi lại.

Một test case tốt phân biệt rõ **đầu vào** và **kỳ vọng**. Không nên ghi “nhập số lượng 2 và hệ thống phải hiển thị 2” nếu chưa xác định con số 2 đại diện cho số lượng trong giỏ, số lượng còn lại hay số lượng đã đặt.

## 3. Tình huống xuyên suốt: đặt hàng sản phẩm trực tuyến

Ta dùng một cửa hàng giả định để thực hành. Các quy tắc dưới đây là giả định đã được xác nhận cho ví dụ, không phải chính sách chung của mọi cửa hàng.

| Mã | Quy tắc nghiệp vụ |
| --- | --- |
| BR-01 | Số lượng mỗi dòng hàng là số nguyên từ 1 đến 5. |
| BR-02 | Khách chỉ đặt được sản phẩm đang ở trạng thái ACTIVE và có đủ tồn kho tại thời điểm xác nhận đơn. |
| BR-03 | Tổng tiền hàng bằng đơn giá nhân số lượng của từng dòng hàng, cộng các dòng hàng; phí giao và giảm giá được tính theo quy tắc riêng đã công bố. |
| BR-04 | Nếu mã giảm giá hợp lệ và đủ điều kiện, hệ thống áp dụng đúng mức giảm; mã không hợp lệ hoặc hết hạn không được áp dụng. |
| BR-05 | Khi đặt hàng thành công, hệ thống tạo đúng một đơn với các dòng hàng, tổng tiền và mã đơn nhất quán. |
| BR-06 | Gửi lại cùng một yêu cầu đặt hàng với cùng request_id không tạo đơn trùng. |

Một test case có thể tập trung vào một quy tắc, hoặc kết hợp một số quy tắc khi mục tiêu cần xác minh sự tương tác. Không nên đưa quá nhiều mục tiêu không liên quan vào cùng một ca vì khi FAIL sẽ khó xác định phần nào sai.

### 3.1. Bộ dữ liệu mẫu

| Định danh | Thuộc tính | Giá trị trước khi chạy |
| --- | --- | --- |
| C-101 | Tài khoản khách | ACTIVE, đã đăng nhập |
| SKU-100 | Đơn giá | 100.000 đồng |
| SKU-100 | Tồn kho | 5 đơn vị |
| SKU-100 | Trạng thái | ACTIVE |
| SKU-200 | Đơn giá | 250.000 đồng |
| SKU-200 | Tồn kho | 0 đơn vị |
| SKU-200 | Trạng thái | ACTIVE |
| SKU-300 | Đơn giá | 80.000 đồng |
| SKU-300 | Tồn kho | 10 đơn vị |
| SKU-300 | Trạng thái | INACTIVE |
| SAVE10 | Quy tắc mã giảm | Giảm 10% khi giỏ đạt tối thiểu 200.000 đồng |

Trong ví dụ, đơn giá và tồn kho được lấy từ nguồn dữ liệu test có thẩm quyền. Trước mỗi lần chạy, người kiểm thử phải xác minh các giá trị này; không mặc định dữ liệu vẫn giữ nguyên sau một lần thực thi trước.

## 4. Chọn dữ liệu bằng phân hoạch tương đương

Phân hoạch tương đương (equivalence partitioning) chia miền đầu vào thành các nhóm mà các giá trị trong cùng nhóm được kỳ vọng xử lý theo cách tương tự. Người kiểm thử chọn một hoặc một số giá trị đại diện từ mỗi nhóm thay vì thử mọi giá trị.

### 4.1. Phân hoạch số lượng sản phẩm

Theo BR-01, số lượng hợp lệ là số nguyên từ 1 đến 5.

| Nhóm | Ví dụ dữ liệu | Kỳ vọng |
| --- | --- | --- |
| Hợp lệ | 1, 2, 4 | Chấp nhận nếu các điều kiện khác đạt. |
| Hợp lệ tại giới hạn trên | 5 | Chấp nhận nếu tồn kho đủ. |
| Không hợp lệ: bằng 0 | 0 | Từ chối. |
| Không hợp lệ: âm | -1 | Từ chối. |
| Không hợp lệ: vượt giới hạn | 6 | Từ chối. |
| Không hợp lệ: sai kiểu | "two", 2.5, null | Từ chối hoặc báo lỗi xác thực theo hợp đồng. |

Không cần thử tất cả số nguyên từ 1 đến 5 nếu mục tiêu chỉ là xác minh phân hoạch cơ bản. Tuy nhiên, cần bổ sung giá trị biên vì lỗi thường tập trung quanh giới hạn.

### 4.2. Phân hoạch trạng thái sản phẩm

| Nhóm | Dữ liệu | Kỳ vọng |
| --- | --- | --- |
| Đang bán, đủ hàng | SKU-100 | Có thể đặt nếu các điều kiện khác hợp lệ. |
| Đang bán, hết hàng | SKU-200 | Từ chối do không đủ tồn kho. |
| Ngừng bán, còn hàng vật lý | SKU-300 | Từ chối do trạng thái INACTIVE. |
| Không tồn tại | SKU không có trong danh mục | Trả lỗi không tìm thấy theo hợp đồng. |

Số lượng tồn kho và trạng thái sản phẩm là hai điều kiện khác nhau. Sản phẩm có thể còn hàng nhưng không được phép bán; sản phẩm đang bán vẫn có thể hết hàng. Không gộp hai phân hoạch này thành một nhóm “không đặt được” nếu cần xác định chính xác nhánh xử lý.

### 4.3. Khi nào phân hoạch tương đương không đủ?

Phân hoạch tương đương hữu ích khi nhiều giá trị có cùng cách xử lý, nhưng có thể bỏ sót:

- Lỗi ở đúng ngưỡng.
- Lỗi do tương tác giữa hai trường.
- Lỗi khi trạng thái thay đổi giữa lúc đọc và lúc ghi.
- Lỗi do gửi lặp hoặc xử lý đồng thời.
- Lỗi định dạng phụ thuộc locale, múi giờ hoặc đơn vị.

Kết hợp phân hoạch với giá trị biên, bảng quyết định và kiểm thử chuyển trạng thái sẽ tạo tập dữ liệu có sức phân biệt tốt hơn.

## 5. Chọn dữ liệu bằng phân tích giá trị biên

Phân tích giá trị biên (boundary value analysis) tập trung vào các giá trị tại, ngay dưới và ngay trên giới hạn. Với BR-01, các giá trị cần chú ý:

| Vị trí | Số lượng | Kỳ vọng |
| --- | ---: | --- |
| Ngay dưới giới hạn dưới | 0 | Từ chối |
| Giới hạn dưới | 1 | Chấp nhận nếu đủ hàng |
| Giá trị bên trong | 3 | Chấp nhận nếu đủ hàng |
| Giới hạn trên | 5 | Chấp nhận nếu đủ hàng |
| Ngay trên giới hạn trên | 6 | Từ chối |

Với tồn kho, nếu còn 5 đơn vị:

- Đặt 4: có thể thành công, còn 1.
- Đặt 5: có thể thành công, còn 0.
- Đặt 6: phải từ chối.

Ở đây có hai giới hạn khác nhau: giới hạn số lượng tối đa theo BR-01 là 5 và số lượng tồn kho hiện tại. Ca đặt 6 đơn vị vi phạm cả hai; nếu muốn cô lập lỗi tồn kho, hãy dùng một số lượng hợp lệ theo BR-01 nhưng lớn hơn tồn kho, chẳng hạn tồn kho 2 và đặt 3.

### 5.1. Ranh giới về tiền

Nếu mã SAVE10 yêu cầu giỏ tối thiểu 200.000 đồng:

| Giá trị giỏ | Kỳ vọng |
| ---: | --- |
| 199.999 đồng | Không đủ điều kiện áp dụng mã |
| 200.000 đồng | Đủ điều kiện |
| 200.001 đồng | Đủ điều kiện |

Đơn vị tiền, cách làm tròn và thứ tự tính giảm giá cần được xác định. Ví dụ giảm 10% trên tổng dòng hàng trước phí giao có thể khác với giảm 10% sau khi cộng phí giao. Nếu yêu cầu không nói rõ, cần hỏi người sở hữu quy tắc thay vì tự chọn phép tính.

## 6. Kết hợp điều kiện bằng bảng quyết định

Khi kết quả phụ thuộc vào nhiều điều kiện cùng lúc, bảng quyết định giúp xác định các tổ hợp quan trọng.

Ví dụ áp dụng SAVE10:

| Điều kiện | Trường hợp A | Trường hợp B | Trường hợp C | Trường hợp D |
| --- | --- | --- | --- | --- |
| Mã giảm tồn tại | Có | Có | Không | Có |
| Mã còn hiệu lực | Có | Có | Không xét | Không |
| Giá trị giỏ đạt 200.000 đồng | Có | Không | Không xét | Có |
| Kết quả | Áp dụng giảm 10% | Không áp dụng do chưa đạt ngưỡng | Báo mã không hợp lệ | Không áp dụng do mã hết hạn |

Mỗi cột có thể trở thành một test case hoặc một nhóm dữ liệu cho test case tham số hóa. Bảng quyết định giúp tránh viết nhiều ca trùng lặp và phát hiện trường hợp điều kiện chồng lấn.

Không cần liệt kê mọi tổ hợp nếu số điều kiện lớn. Hãy ưu tiên các tổ hợp có ý nghĩa nghiệp vụ và rủi ro cao; có thể dùng pairwise hoặc kỹ thuật tổ hợp khác khi cần giảm số lượng mà vẫn bao phủ tương tác giữa các tham số.

## 7. Dữ liệu trạng thái và chuyển trạng thái

Không phải mọi dữ liệu đều là một giá trị đơn. Nhiều ca phụ thuộc trạng thái của một đối tượng trước và sau thao tác.

Ví dụ vòng đời đơn hàng:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: xác nhận đặt hàng
    PENDING_PAYMENT --> PAID: thanh toán thành công
    PENDING_PAYMENT --> CANCELLED: hủy hoặc hết hạn
    PAID --> FULFILLED: giao hàng hoàn tất
    PAID --> REFUNDED: hoàn tiền
~~~

Khi kiểm thử chuyển trạng thái, cần ghi:

- Trạng thái ban đầu.
- Hành động gây chuyển trạng thái.
- Điều kiện cho phép hoặc từ chối.
- Trạng thái cuối mong đợi.
- Các tác động dữ liệu liên quan.

Ví dụ, không thể kiểm tra “hủy đơn đã thanh toán” bằng cách chỉ nhập mã đơn bất kỳ. Cần chuẩn bị một đơn ở trạng thái PAID, có thông tin thanh toán và điều kiện hủy hợp lệ theo quy tắc.

### 7.1. Bảng trạng thái cho dữ liệu đơn hàng

| Trạng thái ban đầu | Hành động | Trạng thái mong đợi | Ghi chú |
| --- | --- | --- | --- |
| DRAFT | Xác nhận đặt hàng | PENDING_PAYMENT | Tạo mã đơn và thông tin thanh toán. |
| PENDING_PAYMENT | Thanh toán thành công | PAID | Cập nhật trạng thái một lần. |
| PENDING_PAYMENT | Hết hạn thanh toán | CANCELLED | Giải phóng giữ hàng theo quy tắc. |
| PAID | Gửi lại request thanh toán cùng ID | PAID | Không tạo giao dịch/đơn trùng. |
| CANCELLED | Thanh toán muộn | Theo chính sách đối soát đã xác nhận | Cần xác định rõ, không tự suy đoán. |

Một ca cần kiểm tra hành động hợp lệ và hành động không hợp lệ. Ví dụ, nếu đơn đã CANCELLED, việc chuyển ngược sang PAID có được phép không? Câu trả lời phải đến từ quy tắc nghiệp vụ, không phải từ suy đoán của người viết test.

## 8. Dữ liệu kết hợp và thứ tự ưu tiên

Trong thực tế, lỗi có thể xuất hiện khi nhiều trường cùng tương tác:

- Số lượng hợp lệ nhưng tồn kho không đủ.
- Mã giảm hợp lệ nhưng giỏ chưa đạt ngưỡng.
- Tài khoản hợp lệ nhưng sản phẩm ngừng bán.
- Sản phẩm đủ hàng khi mở trang nhưng hết hàng trước lúc xác nhận.
- Request được gửi hai lần do người dùng nhấn nút hoặc mạng timeout.

Khi số tham số tăng, toàn bộ tổ hợp có thể bùng nổ. Nếu có 4 tham số, mỗi tham số có 5 giá trị, số tổ hợp đầy đủ là \(5^4 = 625\). Với 7 tham số, mỗi tham số có 4 giá trị, số tổ hợp là \(4^7 = 16.384\).

Không nhất thiết chạy mọi tổ hợp. Có thể:

1. Loại các tổ hợp không thể xảy ra theo quy tắc.
2. Chọn tổ hợp có rủi ro cao hoặc tác động lớn.
3. Dùng pairwise để bao phủ từng cặp giá trị khi tương tác nhiều tham số là quan trọng.
4. Dùng bảng quyết định cho quy tắc có nhánh rõ.
5. Dùng kiểm thử khám phá để tìm tổ hợp bất thường chưa có trong danh sách.

Pairwise không bảo đảm phát hiện lỗi chỉ xuất hiện khi ba hoặc nhiều điều kiện kết hợp. Nếu có quy tắc rủi ro cao phụ thuộc đồng thời nhiều tham số, cần tạo ca riêng cho tổ hợp đó.

## 9. Viết các bước thực hiện rõ ràng

Các bước (test steps) mô tả hành động theo thứ tự để người khác có thể thực hiện lại. Một bước nên:

- Bắt đầu bằng một hành động cụ thể.
- Chỉ rõ đối tượng hoặc màn hình/API được thao tác.
- Nêu dữ liệu sẽ dùng nếu chưa được chỉ định ở phần input.
- Tránh nhiều hành động không liên quan trong cùng một bước.
- Có điểm kiểm tra trung gian khi trạng thái giữa các bước quan trọng.

### 9.1. Bước quá mơ hồ và cách viết lại

| Cách viết chưa tốt | Vì sao khó tái hiện | Cách viết rõ hơn |
| --- | --- | --- |
| Mở trang và đặt hàng. | Không biết trang nào, tài khoản nào, dữ liệu nào và thao tác nào. | Đăng nhập bằng C-101; mở trang SKU-100; nhập số lượng 2; chọn Thêm vào giỏ. |
| Kiểm tra giỏ. | Không nêu điều kiện cần quan sát. | Xác minh giỏ có một dòng SKU-100, số lượng 2 và tạm tính 200.000 đồng. |
| Thanh toán như bình thường. | “Bình thường” phụ thuộc người thực hiện. | Chọn phương thức sandbox TEST_CARD_APPROVED và xác nhận thanh toán theo hướng dẫn môi trường. |
| Kiểm tra dữ liệu. | Không chỉ rõ nguồn dữ liệu hoặc trường nào. | Tra cứu đơn theo mã trả về; đối chiếu customerId, sku, quantity, total và status. |

### 9.2. Giữ số bước vừa đủ

Không cần mô tả từng thao tác nhấp chuột nếu công cụ tự động hoặc người dùng có thể thực hiện theo một hành động rõ. Ngược lại, không gộp cả quy trình dài thành một bước “hoàn tất mua hàng”.

Mức chi tiết phụ thuộc:

- Người thực hiện có quen thuộc hệ thống không.
- Ca có cần tái hiện chính xác thời điểm hoặc thứ tự không.
- Mỗi bước có điểm quan sát riêng không.
- Ca dùng cho kiểm thử thủ công, tự động hay tài liệu đào tạo.
- Rủi ro nếu bước bị hiểu khác nhau.

### 9.3. Phân biệt thao tác và xác minh

Trong một test case, nên phân biệt hành động với kiểm tra:

1. **Thao tác:** nhập SKU-100 và số lượng 2.
2. **Xác minh:** giỏ hiển thị đúng SKU và quantity=2.
3. **Thao tác:** xác nhận đặt hàng.
4. **Xác minh:** phản hồi trả mã đơn; dữ liệu lưu có đúng một đơn.

Nếu một ca không có điểm xác minh, nó có thể chỉ là một kịch bản thao tác chứ chưa phải một phép kiểm thử hoàn chỉnh.

## 10. Ví dụ test case đầy đủ

**TC-ORD-01 — Đặt hàng thành công khi tồn kho đủ**

| Trường | Nội dung |
| --- | --- |
| Mục tiêu | Xác minh khách có thể đặt 2 sản phẩm đang bán khi tồn kho đủ. |
| Quy tắc liên quan | BR-01, BR-02, BR-03, BR-05. |
| Tiền điều kiện | C-101 ACTIVE và đã đăng nhập; SKU-100 ACTIVE; tồn kho ban đầu 5; giỏ của C-101 chưa có SKU-100; không áp dụng mã giảm giá; phí giao của tình huống này bằng 0. |
| Dữ liệu đầu vào | customer=C-101; sku=SKU-100; quantity=2; đơn giá=100.000 đồng; discount=none; shippingFee=0; request_id=REQ-ORD-001. |
| Bước 1 | Đăng nhập bằng C-101 và mở trang SKU-100. |
| Kết quả bước 1 | Trang hiển thị SKU-100 đang bán và có thể đặt. |
| Bước 2 | Nhập quantity=2 và thêm vào giỏ. |
| Kết quả bước 2 | Giỏ có đúng một dòng SKU-100, quantity=2, tạm tính 200.000 đồng. |
| Bước 3 | Xác nhận đặt hàng bằng request_id=REQ-ORD-001. |
| Kết quả bước 3 | Hệ thống trả mã đơn duy nhất và trạng thái phù hợp theo luồng đặt hàng. |
| Bước 4 | Tra cứu đơn và trạng thái tồn kho từ nguồn dữ liệu được cấp quyền. |
| Kết quả bước 4 | Đơn có đúng một dòng SKU-100, quantity=2; tổng tiền đúng; tồn kho còn 3. |
| Bằng chứng | Run ID, request ID, mã đơn, ảnh giỏ, phản hồi API đã che dữ liệu nhạy cảm và trạng thái tồn kho trước/sau. |
| Tiêu chuẩn PASS | Mọi kết quả mong đợi đều đúng và tiền điều kiện đã được xác minh. |

### 10.1. Ca đối lập: số lượng vượt tồn kho

**TC-ORD-02 — Từ chối khi tồn kho không đủ**

| Trường | Nội dung |
| --- | --- |
| Mục tiêu | Xác minh hệ thống không xác nhận đơn khi số lượng yêu cầu vượt tồn kho. |
| Tiền điều kiện | C-101 ACTIVE; SKU-100 ACTIVE; tồn kho được đặt về 2; giỏ chưa có SKU-100. |
| Dữ liệu | sku=SKU-100; quantity=3; request_id=REQ-ORD-002. |
| Bước 1 | Đăng nhập C-101 và mở SKU-100. |
| Bước 2 | Nhập quantity=3 và gửi yêu cầu đặt hàng. |
| Kết quả mong đợi | Yêu cầu bị từ chối do không đủ tồn kho; không có đơn được xác nhận; tồn kho vẫn là 2. |
| Điểm quan sát | Phản hồi API/UI, danh sách đơn và số lượng tồn kho sau thao tác. |

TC-ORD-02 dùng số lượng 3, hợp lệ theo BR-01 nhưng vượt tồn kho 2. Cách chọn này cô lập quy tắc tồn kho tốt hơn việc nhập số lượng 6, vốn đồng thời vi phạm giới hạn số lượng tối đa.

## 11. Dữ liệu cho kiểm thử thủ công và tự động

### 11.1. Kiểm thử thủ công

Với kiểm thử thủ công, dữ liệu và bước thực hiện cần dễ đọc, dễ chuẩn bị và có thể quan sát. Người kiểm thử nên:

- Ghi rõ tài khoản, sản phẩm và trạng thái trước khi chạy.
- Dùng dữ liệu có tên hoặc mã dễ nhận diện.
- Tránh phụ thuộc vào một bản ghi do người khác tạo mà không kiểm tra.
- Ghi lại thời điểm, thiết bị và cấu hình khi chúng ảnh hưởng kết quả.
- Có hướng dẫn reset hoặc cách chọn dữ liệu mới cho lần chạy sau.

### 11.2. Kiểm thử tự động

Với kiểm thử tự động, dữ liệu nên:

- Có thể tạo bằng factory, fixture hoặc API setup.
- Có định danh duy nhất theo run hoặc được cô lập theo test.
- Không phụ thuộc thứ tự chạy.
- Có cleanup hoặc rollback phù hợp.
- Tránh giá trị ngẫu nhiên không được ghi lại.
- Có assertion dựa trên expected result độc lập.

Ví dụ pseudo-code:

~~~python
def test_order_two_items_when_stock_is_available():
    customer = create_customer(status="ACTIVE")
    product = create_product(
        sku="SKU-100",
        price=100000,
        stock=5,
        status="ACTIVE",
    )

    response = place_order(
        customer_id=customer.id,
        items=[{"sku": product.sku, "quantity": 2}],
        request_id="REQ-ORD-001",
    )

    assert response.status_code == 201
    order = get_order(response.json()["orderId"])
    assert order.items == [{"sku": "SKU-100", "quantity": 2}]
    assert order.total == 200000
    assert get_stock("SKU-100") == 3
~~~

Đây là mã giả minh họa; tên hàm, framework và cách truy cập dữ liệu cần thay đổi theo dự án. Trong test chạy song song, request ID và SKU cố định có thể gây xung đột nếu nhiều run dùng chung dữ liệu. Khi đó cần sinh định danh theo run hoặc dùng fixture riêng, đồng thời lưu giá trị đã sinh để điều tra.

### 11.3. Tránh test phụ thuộc lẫn nhau

Một anti-pattern là:

- TC-01 tạo khách C-101.
- TC-02 giả định TC-01 đã tạo khách.
- TC-03 giả định TC-02 đã thêm sản phẩm vào giỏ.

Nếu TC-01 không chạy hoặc thất bại, các ca sau cũng thất bại dù chức năng của chúng có thể đúng. Mỗi ca nên tự chuẩn bị tiền điều kiện hoặc dùng fixture/setup được quản lý rõ ràng. Nếu một chuỗi kiểm thử cần chia sẻ trạng thái, hãy mô tả đó là một scenario có thứ tự và có cơ chế phục hồi.

## 12. Quản lý dữ liệu, bảo mật và khả năng tái lập

### 12.1. Dữ liệu thử không phải dữ liệu tùy tiện

Dữ liệu thử cần phù hợp mục tiêu, có quyền sử dụng và không tạo rủi ro cho người thật hoặc hệ thống thật.

- Ưu tiên dữ liệu tổng hợp hoặc dữ liệu giả lập.
- Không dùng mật khẩu, token, cookie hoặc khóa bí mật thật trong test case.
- Không đưa dữ liệu cá nhân không cần thiết vào ảnh, log hoặc báo cáo.
- Nếu phải dùng dữ liệu đã ẩn danh, kiểm tra rằng việc ẩn danh vẫn giữ được thuộc tính cần kiểm thử.
- Không gửi email, SMS, giao dịch thanh toán hoặc thông báo thật từ môi trường test nếu chưa có cơ chế kiểm soát.

### 12.2. Dọn dẹp và hoàn nguyên

Sau khi chạy, xác định dữ liệu nào cần:

- Xóa bằng API hoặc fixture được phê duyệt.
- Hủy đơn, hoàn tồn kho hoặc chuyển trạng thái về ban đầu.
- Giữ lại làm bằng chứng cho defect.
- Giữ trong thời gian quy định để phục vụ điều tra.

Không xóa dữ liệu liên quan defect trước khi lưu bằng chứng cần thiết. Với dữ liệu có quan hệ, dọn dẹp theo thứ tự và quy trình an toàn; không xóa một bản ghi đang được ca khác sử dụng.

### 12.3. Khả năng tái lập

Một ca có thể tái lập khi người khác có thể tái tạo:

- Cùng phiên bản và cấu hình cần thiết.
- Cùng trạng thái dữ liệu ban đầu.
- Cùng đầu vào và trình tự thao tác.
- Cùng điều kiện thời gian hoặc tải khi có liên quan.
- Cùng nguồn expected result.

Không phải mọi hệ thống đều có thể tái tạo hoàn toàn một sự kiện ngẫu nhiên hoặc phân tán. Trong trường hợp đó, cần ghi lại seed, request ID, trace ID, thời điểm, cấu hình và các yếu tố quan sát được để tăng khả năng điều tra.

## 13. Tổ chức dữ liệu cho bộ kiểm thử

### 13.1. Test data fixture

Fixture là tập dữ liệu hoặc trạng thái chuẩn bị cho một hoặc nhiều ca kiểm thử. Ví dụ:

- Fixture available_product: sản phẩm ACTIVE, giá 100.000 đồng, tồn kho 5.
- Fixture out_of_stock_product: sản phẩm ACTIVE, tồn kho 0.
- Fixture inactive_product: sản phẩm INACTIVE, còn tồn kho vật lý.
- Fixture eligible_customer: khách ACTIVE, đã xác thực.

Fixture cần có tên mô tả, phạm vi sử dụng và cách reset. Không nên để fixture ẩn chứa quá nhiều trạng thái khiến người dùng test khó hiểu.

### 13.2. Parameterized test

Khi cùng một thao tác cần kiểm tra nhiều giá trị, có thể dùng test tham số hóa:

~~~python
import pytest

@pytest.mark.parametrize(
    "quantity, expected_status",
    [
        (0, 400),
        (1, 201),
        (5, 201),
        (6, 400),
    ],
)
def test_order_quantity_boundaries(quantity, expected_status):
    response = submit_order(quantity=quantity)
    assert response.status_code == expected_status
~~~

Đây là ví dụ minh họa. Để kiểm tra tồn kho, fixture phải bảo đảm có đủ hàng cho các giá trị hợp lệ; nếu không, ca quantity=5 có thể thất bại vì hết hàng thay vì vì quy tắc số lượng. Cần tách điều kiện để kết quả chỉ phản ánh mục tiêu đang kiểm tra.

### 13.3. Định danh và vòng đời dữ liệu

Một bộ kiểm thử có thể có dữ liệu dùng lâu dài và dữ liệu tạo theo từng run:

| Loại dữ liệu | Ví dụ | Cách quản lý |
| --- | --- | --- |
| Dữ liệu tham chiếu | Danh mục sản phẩm, loại giao hàng | Có chủ sở hữu, phiên bản và quy trình cập nhật. |
| Fixture dùng chung | Tài khoản thử có quyền cơ bản | Không để test thay đổi trạng thái không kiểm soát. |
| Dữ liệu theo test | Đơn hàng, giỏ, request ID | Tạo trước hoặc trong setup, gắn test/run ID. |
| Dữ liệu phát sinh | Mã đơn, mã giao dịch | Thu nhận từ kết quả, lưu trong log và bằng chứng. |
| Dữ liệu lỗi | Bản ghi phục vụ tái hiện defect | Cô lập, bảo vệ và dọn theo quyết định. |

Nếu nhiều test chạy song song, dữ liệu dùng chung có thể tạo race condition. Hãy dùng namespace theo worker/run, khóa tài nguyên khi thật sự cần hoặc tạo dữ liệu riêng cho từng test.

## 14. Những lỗi thường gặp khi thiết kế input và steps

| Lỗi | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Không ghi dữ liệu cụ thể | Người chạy tự chọn dữ liệu, kết quả khác nhau. | Nêu giá trị, định dạng, đơn vị và định danh. |
| Nhầm dữ liệu đầu vào với tiền điều kiện | Không rõ trạng thái nào phải chuẩn bị và giá trị nào được nhập. | Tách state ban đầu khỏi input của hành động. |
| Chỉ có dữ liệu hợp lệ | Bỏ sót nhánh từ chối và xác thực. | Thêm dữ liệu sai, thiếu, biên và trạng thái đặc biệt. |
| Một ca kiểm tra quá nhiều quy tắc | Khó tìm nguyên nhân khi FAIL. | Tách mục tiêu hoặc ghi rõ assertion độc lập. |
| Steps ghi “làm như bình thường” | Không thể tái hiện nhất quán. | Viết hành động cụ thể và điểm xác minh. |
| Không kiểm tra trạng thái ban đầu | Kết quả bị ảnh hưởng bởi dữ liệu cũ. | Xác minh tiền điều kiện trước khi chạy. |
| Dữ liệu test phụ thuộc ca trước | Chạy riêng thì FAIL hoặc phụ thuộc thứ tự. | Dùng setup/fixture độc lập và reset. |
| Dùng dữ liệu thật hoặc bí mật | Có nguy cơ lộ thông tin hoặc gây giao dịch thật. | Dùng dữ liệu tổng hợp, credential test và che dữ liệu. |
| Chỉ kiểm tra thông báo UI | Không chứng minh trạng thái nghiệp vụ đã lưu đúng. | Chọn điểm quan sát phù hợp ở API/dữ liệu/log. |
| Dọn dữ liệu trước khi lưu bằng chứng | Mất khả năng điều tra defect. | Lưu evidence trước, cleanup sau theo quy trình. |

## 15. Bài tập thực hành

### Bài tập 1 — Tách input và precondition

Ca kiểm thử yêu cầu khách C-101 đặt 2 đơn vị SKU-100 khi tồn kho có 5. Hãy liệt kê ít nhất ba tiền điều kiện và ba dữ liệu đầu vào.

**Gợi ý tự đối chiếu:** Tiền điều kiện: C-101 ACTIVE và đã đăng nhập; SKU-100 ACTIVE; tồn kho ban đầu 5; giỏ chưa có SKU-100. Dữ liệu đầu vào: customerId=C-101; sku=SKU-100; quantity=2; request ID riêng cho lần chạy.

### Bài tập 2 — Chọn giá trị biên

BR-01 cho phép số lượng từ 1 đến 5. Hãy chọn các giá trị để kiểm tra biên và nêu kỳ vọng.

**Gợi ý tự đối chiếu:** 0 bị từ chối; 1 được chấp nhận nếu đủ hàng; 2 hoặc 3 là giá trị bên trong; 5 được chấp nhận nếu đủ hàng; 6 bị từ chối. Có thể thêm -1, 2.5, chuỗi và null để kiểm tra xác thực kiểu.

### Bài tập 3 — Cô lập nguyên nhân

SKU-100 có tồn kho 2. Bạn muốn kiểm tra hệ thống từ chối do hết hàng. Nên gửi quantity=6 hay quantity=3? Vì sao?

**Gợi ý tự đối chiếu:** Chọn quantity=3. Giá trị này hợp lệ theo BR-01 nhưng vượt tồn kho 2, do đó kiểm tra được BR-02. Quantity=6 đồng thời vi phạm giới hạn số lượng, khiến nguyên nhân từ chối không được cô lập.

### Bài tập 4 — Viết lại steps

Viết lại bước “Đăng nhập và mua sản phẩm như bình thường” thành các bước có thể tái hiện cho TC-ORD-01.

**Gợi ý tự đối chiếu:** Đăng nhập C-101; mở SKU-100; xác minh sản phẩm ACTIVE; nhập quantity=2; thêm vào giỏ; xác minh một dòng hàng và tạm tính; gửi yêu cầu đặt với request ID xác định; lưu mã đơn; tra cứu đơn và tồn kho để đối chiếu.

### Bài tập 5 — Tính độc lập của dữ liệu

TC-02 chỉ PASS nếu TC-01 đã chạy trước và tạo tài khoản. Bạn sẽ cải thiện bộ test thế nào?

**Gợi ý tự đối chiếu:** Tạo tài khoản trong setup/fixture riêng cho TC-02 hoặc dùng dữ liệu được quản lý độc lập; xác minh trạng thái trước khi chạy; mỗi test có thể chạy riêng và theo thứ tự bất kỳ. Nếu có scenario phụ thuộc trạng thái, gom thành một luồng có setup/teardown và ghi rõ sự phụ thuộc.

## Ghi nhớ để áp dụng

Một test case có thể tái hiện cần mô tả rõ **trạng thái ban đầu, dữ liệu đầu vào, thao tác theo thứ tự và kết quả mong đợi**. Hãy chọn dữ liệu có lý do bằng phân hoạch, giá trị biên, bảng quyết định và chuyển trạng thái; dùng giá trị đủ để cô lập quy tắc cần kiểm tra.

Giữ dữ liệu độc lập, an toàn và có thể khôi phục; viết bước đủ cụ thể nhưng không thừa thao tác; ghi rõ điểm quan sát và bằng chứng. Khi input và steps được thiết kế tốt, người khác có thể chạy lại ca, hiểu kết quả và đưa nó vào bộ kiểm thử có thể bảo trì.
