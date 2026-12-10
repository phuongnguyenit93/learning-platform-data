# Vì sao kiểm thử đầy đủ mọi tổ hợp thường không khả thi

Kiểm thử đầy đủ (exhaustive testing) là cách kiểm thử trong đó nhóm thực hiện tất cả trường hợp đầu vào, cấu hình, điều kiện nghiệp vụ và trạng thái có thể xảy ra trong phạm vi đã xác định. Cách làm này nghe có vẻ an toàn: nếu mọi tổ hợp đều được chạy thì sẽ không còn tổ hợp nào chưa được kiểm tra. Tuy nhiên, với phần lớn hệ thống thực tế, số tổ hợp tăng rất nhanh theo số yếu tố và số giá trị của mỗi yếu tố. Chi phí tạo dữ liệu, chuẩn bị môi trường, chạy test, phân tích lỗi và bảo trì bộ test thường vượt quá thời gian và nguồn lực của dự án.

Trong **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kết quả kỳ vọng và khả năng truy vết rõ ràng. Vì vậy, thiết kế test tốt không đồng nghĩa với việc tạo số lượng test lớn nhất. Người kiểm thử cần chọn tập trường hợp đủ sức phát hiện lỗi quan trọng, có căn cứ về độ bao phủ và phù hợp với rủi ro của hệ thống.

## 1. Số tổ hợp tăng theo phép nhân

Giả sử một chức năng có `k` yếu tố đầu vào. Yếu tố thứ `i` có `n_i` giá trị cần xem xét. Nếu mọi giá trị đều có thể kết hợp với nhau, số tổ hợp là:

`N = n_1 × n_2 × ... × n_k`

Đây là tăng trưởng theo cấp số nhân theo số chiều khi mỗi chiều có nhiều giá trị. Chỉ cần thêm một yếu tố hoặc tăng số giá trị của một yếu tố, số test có thể tăng mạnh.

Ví dụ, một luồng thanh toán có các yếu tố sau:

| Yếu tố | Các giá trị cần xét | Số giá trị |
|---|---|---:|
| Loại tài khoản | Khách, thành viên | 2 |
| Khu vực | Trong nước, quốc tế | 2 |
| Phương thức thanh toán | Thẻ, ví điện tử, chuyển khoản | 3 |
| Giá trị đơn hàng | Dưới mức tối thiểu, đúng mức tối thiểu, thông thường, đúng mức tối đa, trên mức tối đa | 5 |
| Mã giảm giá | Không có, hợp lệ, hết hạn | 3 |
| Tồn kho | Còn hàng, hết hàng | 2 |

Nếu lấy tích của tất cả các giá trị, ta có `2 × 2 × 3 × 5 × 3 × 2 = 360` tổ hợp. Với giả định mỗi test chỉ mất hai phút để chuẩn bị và chạy, việc chạy một lượt đã cần khoảng 720 phút, tương đương 12 giờ liên tục. Con số này chưa tính thời gian tạo dữ liệu, thiết lập môi trường, kiểm tra kết quả, điều tra lỗi và chạy lại sau khi sửa.

Ví dụ trên còn khá nhỏ. Một sản phẩm thực tế có thể bổ sung trình duyệt, hệ điều hành, ngôn ngữ, múi giờ, loại thiết bị, vai trò người dùng, phiên bản API, trạng thái tài khoản và các cấu hình triển khai. Mỗi yếu tố mới làm không gian kiểm thử rộng thêm.

## 2. Vì sao chi phí thực tế còn cao hơn số lượng test

**Các yếu tố có quan hệ phụ thuộc.** Không phải mọi giá trị đều kết hợp hợp lệ. Chẳng hạn, một phương thức thanh toán có thể chỉ được hỗ trợ ở một số khu vực hoặc loại tài khoản. Khi đó, phép nhân ban đầu có thể đếm cả tổ hợp không hợp lệ. Nhóm phải xác định và ghi lại các ràng buộc trước khi tạo test. Việc hiểu đúng các ràng buộc này cũng là một phần công việc phân tích yêu cầu, không thể bỏ qua.

**Một test case thường có nhiều chi phí ngoài thời gian thực thi.** Test có thể cần tài khoản với quyền cụ thể, dữ liệu đã ở một trạng thái nhất định, dịch vụ bên thứ ba, thiết bị thật hoặc cấu hình môi trường riêng. Một test chạy trong vài giây vẫn có thể cần nhiều phút để chuẩn bị và khôi phục dữ liệu. Chạy song song có thể rút ngắn thời gian chờ, nhưng đòi hỏi thêm hạ tầng và không loại bỏ chi phí tạo, duy trì và phân tích test.

**Trạng thái và thứ tự thao tác làm không gian kiểm thử mở rộng.** Với một luồng nhiều bước, kết quả phụ thuộc vào trạng thái trước đó và thứ tự sự kiện. Ví dụ, đơn hàng có thể được tạo, thanh toán thành công, thanh toán thất bại, thử lại, hủy hoặc nhận callback lặp. Chỉ kiểm tra từng màn hình hoặc từng đầu vào riêng lẻ sẽ không bao phủ được các lỗi phát sinh khi chuyển trạng thái hay khi sự kiện đến sai thứ tự.

**Môi trường và tích hợp thay đổi liên tục.** Một tổ hợp có thể hoạt động ở môi trường này nhưng gặp lỗi ở môi trường khác do phiên bản trình duyệt, cấu hình mạng, dịch vụ thanh toán hoặc dữ liệu tích hợp. Mỗi lần sản phẩm thay đổi, bộ test lớn cũng cần được rà soát để loại test lỗi thời, cập nhật dữ liệu và xác nhận lại kết quả kỳ vọng.

**Chạy quá nhiều test có thể làm giảm chất lượng tín hiệu.** Khi bộ test có nhiều trường hợp trùng lặp hoặc ít liên quan đến rủi ro, nhóm mất thời gian phân loại lỗi và xử lý test không ổn định. Những lỗi nghiêm trọng có thể bị che khuất trong lượng lớn kết quả ít giá trị. Số lượng test cao tự nó không chứng minh rằng các yêu cầu quan trọng đã được kiểm tra tốt.

## 3. Chọn độ bao phủ có chủ đích

Thay vì cố chạy mọi tổ hợp, người thiết kế test cần xác định loại lỗi muốn phát hiện và chọn kỹ thuật phù hợp. Các kỹ thuật dưới đây bổ trợ cho nhau; không có một kỹ thuật đơn lẻ nào thay thế được toàn bộ phân tích nghiệp vụ.

### Phân lớp tương đương

Phân lớp tương đương chia miền đầu vào thành các nhóm mà các giá trị trong cùng nhóm được kỳ vọng xử lý theo cách tương tự. Người kiểm thử chọn một hoặc một vài giá trị đại diện cho mỗi lớp thay vì thử mọi giá trị.

Ví dụ, nếu số tiền đơn hàng hợp lệ nằm trong khoảng từ mức tối thiểu đến mức tối đa, có thể xác định ba lớp ban đầu: thấp hơn mức tối thiểu, nằm trong khoảng hợp lệ và cao hơn mức tối đa. Chọn đại diện từ mỗi lớp giúp kiểm tra các nhánh xử lý chính với ít test hơn. Cần bổ sung trường hợp riêng khi có quy tắc áp dụng cho một nhóm con, chẳng hạn một loại tài khoản được miễn mức tối thiểu.

### Phân tích giá trị biên

Lỗi thường xuất hiện ở điểm chuyển giữa hợp lệ và không hợp lệ, nên các giá trị sát ranh giới có giá trị phát hiện lỗi cao. Với giới hạn tối thiểu `min` và tối đa `max`, các giá trị thường được xem xét gồm:

- `min - 1`, `min`, `min + 1`;
- `max - 1`, `max`, `max + 1`.

Nếu đầu vào là ngày, độ dài chuỗi, số lượng hoặc dung lượng, hãy xác định đúng đơn vị và cách so sánh trước khi chọn biên. Ví dụ, quy tắc “không vượt quá 20 ký tự” khác với quy tắc “nhỏ hơn 20 ký tự”; test tại đúng 20 sẽ phân biệt hai cách diễn giải này.

### Bảng quyết định

Bảng quyết định phù hợp khi kết quả phụ thuộc vào nhiều điều kiện nghiệp vụ kết hợp. Mỗi cột biểu diễn một tổ hợp điều kiện cần kiểm tra; các hàng thể hiện điều kiện và hành động hoặc kết quả tương ứng.

Ví dụ, việc áp dụng mã giảm giá có thể phụ thuộc vào mã còn hiệu lực, loại tài khoản đủ điều kiện, giá trị đơn đạt mức tối thiểu và khu vực được hỗ trợ. Bảng quyết định giúp nhìn ra những quy tắc có kết quả khác nhau, tránh bỏ sót trường hợp hai điều kiện cùng đúng hoặc một điều kiện phủ định điều kiện khác. Có thể gộp các cột cho kết quả giống nhau khi chứng minh được chúng tuân theo cùng một quy tắc.

### Kiểm thử chuyển trạng thái

Với chức năng có vòng đời, hãy mô hình hóa các trạng thái, sự kiện và chuyển đổi được phép. Test cần bao phủ những chuyển đổi quan trọng, đồng thời kiểm tra sự kiện không hợp lệ hoặc lặp lại.

Ví dụ, đơn hàng có thể đi từ `Mới tạo` sang `Chờ thanh toán`, rồi sang `Đã thanh toán` hoặc `Thanh toán thất bại`. Từ trạng thái thất bại, hệ thống có thể cho phép thử lại. Callback thanh toán đến hai lần không được khiến đơn hàng bị ghi nhận thanh toán hoặc trừ tiền hai lần. Kiểm thử chuỗi sự kiện này có thể phát hiện lỗi mà một bộ test chỉ kiểm tra từng giá trị đầu vào không tìm thấy.

### Kiểm thử tổ hợp theo cặp hoặc theo bậc cao hơn

Kiểm thử tổ hợp (combinatorial testing) dựa trên nhận định rằng nhiều lỗi tương tác được kích hoạt bởi một số ít yếu tố kết hợp. Với bao phủ theo cặp (pairwise), tập test được thiết kế sao cho mọi cặp giá trị hợp lệ của hai yếu tố đều xuất hiện ít nhất một lần. Bao phủ theo bậc ba (3-way) yêu cầu mọi bộ ba giá trị hợp lệ xuất hiện; các bậc cao hơn kiểm tra tương tác rộng hơn nhưng thường làm số test tăng.

Pairwise hữu ích khi có nhiều cấu hình như trình duyệt, hệ điều hành, ngôn ngữ và vai trò. Tuy nhiên, nó không bảo đảm phát hiện lỗi chỉ xuất hiện khi ba hoặc nhiều yếu tố cùng kết hợp. Nếu quy tắc nghiệp vụ cho thấy rủi ro tập trung ở một nhóm ba yếu tố, hãy thêm các trường hợp 3-way hoặc test chuyên biệt cho nhóm đó. Khi sinh tổ hợp, cần áp dụng các ràng buộc để loại trường hợp không thể xảy ra và xác minh rằng các cặp được yêu cầu vẫn được bao phủ.

### Kiểm thử dựa trên rủi ro

Không phải tổ hợp nào cũng có mức độ quan trọng như nhau. Hãy ưu tiên những luồng có tác động lớn nếu lỗi xảy ra, có khả năng xảy ra cao, có nhiều thay đổi gần đây hoặc có độ phức tạp và phụ thuộc cao. Các khu vực thường cần chú ý gồm tính tiền, phân quyền, dữ liệu cá nhân, giao dịch không thể đảo ngược và tích hợp bên ngoài.

Có thể đánh giá rủi ro bằng cách xem xét tác động, khả năng xảy ra, mức độ phơi nhiễm và độ khó phát hiện. Cách chấm điểm cụ thể tùy nhóm, nhưng tiêu chí và lý do ưu tiên cần được ghi lại. Kiểm thử dựa trên rủi ro giúp dành nhiều test hơn cho các tình huống quan trọng, đồng thời nêu rõ phần nào được kiểm tra ở mức thấp hơn và rủi ro còn lại là gì.

## 4. Ví dụ: thiết kế tập test cho thanh toán

Quay lại luồng thanh toán có 360 tổ hợp thô ở phần đầu. Giả sử yêu cầu quy định số tiền phải nằm trong khoảng cho phép, mã giảm giá chỉ được áp dụng khi còn hiệu lực và đơn hàng phải có hàng tại thời điểm xác nhận. Nhóm có thể thiết kế tập test bằng cách kết hợp nhiều kỹ thuật:

| Mã test | Trọng tâm | Dữ liệu hoặc tình huống | Kết quả kỳ vọng |
|---|---|---|---|
| PAY-01 | Biên dưới hợp lệ | Số tiền đúng bằng mức tối thiểu; các điều kiện khác hợp lệ | Được chấp nhận nếu quy tắc cho phép bằng mức tối thiểu; tổng tiền được tính đúng |
| PAY-02 | Biên dưới không hợp lệ | Số tiền thấp hơn mức tối thiểu một đơn vị | Không cho tiếp tục; thông báo chỉ rõ điều kiện số tiền |
| PAY-03 | Biên trên hợp lệ | Số tiền đúng bằng mức tối đa | Được chấp nhận nếu quy tắc cho phép bằng mức tối đa; tổng tiền được tính đúng |
| PAY-04 | Biên trên không hợp lệ | Số tiền cao hơn mức tối đa một đơn vị | Không cho tiếp tục; thông báo chỉ rõ điều kiện số tiền |
| PAY-05 | Quy tắc mã giảm giá | Thành viên dùng mã đã hết hạn với đơn đủ điều kiện về số tiền | Không áp dụng giảm giá; hệ thống trả kết quả phù hợp với quy tắc mã hết hạn |
| PAY-06 | Tương tác nhiều yếu tố | Khách ở khu vực quốc tế thanh toán bằng ví điện tử với đơn có mã hợp lệ | Tiền tệ, phí, điều kiện hỗ trợ và số tiền cuối cùng nhất quán với quy tắc khu vực và phương thức thanh toán |
| PAY-07 | Trạng thái và thử lại | Lần thanh toán đầu thất bại, lần sau thành công; callback thành công được gửi lặp | Đơn chỉ chuyển sang đã thanh toán một lần; không phát sinh giao dịch hoặc đơn hàng trùng |
| PAY-08 | Thay đổi tồn kho | Hàng hết sau khi người dùng mở trang nhưng trước khi xác nhận đơn | Hệ thống kiểm tra lại tồn kho và xử lý theo quy tắc; không xác nhận đơn vượt quá lượng hàng có thể bán |

Tập test này không đại diện cho mọi tổ hợp của 360 trường hợp. Nó bao phủ các biên quan trọng, quy tắc mã giảm giá, tương tác có rủi ro và chuỗi chuyển trạng thái. Nhóm có thể bổ sung một tập pairwise cho các cấu hình tài khoản, khu vực, phương thức thanh toán, mã giảm giá và tồn kho; sau đó rà soát để thêm các tổ hợp bậc cao có rủi ro đã biết. Mỗi test cần có kết quả kỳ vọng cụ thể theo yêu cầu đã xác nhận, không suy diễn chính sách nghiệp vụ từ ví dụ minh họa.

## 5. Quy trình thiết kế tập test thực tế

1. **Liệt kê yếu tố và miền giá trị.** Đọc yêu cầu, quy tắc nghiệp vụ, giao diện, API và các cấu hình liên quan. Ghi rõ yếu tố, giá trị, đơn vị, giá trị mặc định và trạng thái có thể ảnh hưởng đến kết quả.
2. **Xác định ràng buộc.** Ghi lại tổ hợp nào không hợp lệ hoặc không thể xảy ra, cùng lý do. Khi quy tắc chưa rõ, hỏi người phụ trách nghiệp vụ thay vì tự loại một trường hợp.
3. **Chọn kỹ thuật theo dạng lỗi.** Dùng phân lớp tương đương cho miền giá trị, giá trị biên cho ranh giới, bảng quyết định cho quy tắc kết hợp, chuyển trạng thái cho luồng nhiều bước và pairwise hoặc bậc cao hơn cho tương tác cấu hình.
4. **Xếp ưu tiên theo rủi ro.** Bổ sung test cho chức năng có tác động lớn, thay đổi gần đây, tích hợp phức tạp và thao tác khó khôi phục. Xác định rõ các trường hợp cần chạy hồi quy thường xuyên.
5. **Kiểm tra độ bao phủ và khả năng truy vết.** Liên kết mỗi test với yêu cầu, quy tắc hoặc rủi ro; ghi rõ lớp tương đương, biên, quy tắc quyết định, chuyển trạng thái hay tương tác mà test đại diện. Kiểm tra xem có điều kiện quan trọng nào chưa có test hay không.
6. **Ghi nhận giới hạn và cập nhật khi hệ thống đổi.** Nêu rõ phạm vi đã bao phủ, tổ hợp bị loại theo ràng buộc, phần chưa kiểm tra và rủi ro còn lại. Khi yêu cầu hoặc cấu hình thay đổi, đánh giá lại miền giá trị và tập test liên quan.

## 6. Đánh giá độ bao phủ đúng cách

Các chỉ số như số test đã chạy, tỷ lệ yêu cầu có test, tỷ lệ bao phủ biên, tỷ lệ bao phủ quy tắc quyết định, chuyển trạng thái hoặc pairwise trả lời những câu hỏi khác nhau. Cần nói rõ đang đo loại bao phủ nào. “Bao phủ pairwise 100%” chỉ có nghĩa mọi cặp giá trị hợp lệ trong mô hình đã xuất hiện; điều đó không có nghĩa mọi tổ hợp, mọi chuỗi thao tác hay mọi lỗi đều đã được kiểm tra.

Một tập test có giá trị thường có các đặc điểm sau:

- Mỗi test có mục đích rõ ràng và liên kết được với yêu cầu hoặc rủi ro.
- Đầu vào, tiền điều kiện, bước thực hiện và kết quả kỳ vọng đủ cụ thể để người khác chạy lại.
- Các biên, lớp không hợp lệ, quy tắc kết hợp và chuyển trạng thái quan trọng đều có trường hợp đại diện.
- Các tổ hợp bị loại có lý do; những vùng chưa kiểm tra được ghi nhận cùng rủi ro còn lại.
- Bộ test có thể bảo trì khi yêu cầu, dữ liệu hoặc môi trường thay đổi.

Kiểm thử đầy đủ vẫn phù hợp khi miền giá trị nhỏ, hữu hạn, chi phí chạy thấp và hậu quả bỏ sót rất lớn, chẳng hạn một số phép tính có ít trường hợp hoặc tập mã trạng thái hữu hạn. Với hệ thống có nhiều yếu tố và tương tác, cách tiếp cận hiệu quả hơn là xác định ràng buộc, chọn kỹ thuật bao phủ phù hợp và ưu tiên theo rủi ro. Chất lượng thiết kế test được thể hiện ở lý do chọn từng trường hợp, khả năng truy vết và mức độ giảm rủi ro, chứ không chỉ ở tổng số test case.
