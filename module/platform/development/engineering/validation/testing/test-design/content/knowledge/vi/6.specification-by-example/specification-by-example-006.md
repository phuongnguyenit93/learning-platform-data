# Ví dụ phản chứng để tìm giới hạn của quy tắc

Một quy tắc nghiệp vụ thường được diễn đạt bằng một câu ngắn, nhưng hành vi thực tế của hệ thống phụ thuộc vào nhiều điều kiện: dữ liệu đầu vào, trạng thái hiện tại, thời điểm, quyền của người dùng và các quy tắc liên quan. Nếu chỉ đưa ra một ví dụ thành công, nhóm có thể hiểu đúng trường hợp thông thường nhưng vẫn hiểu sai phạm vi áp dụng của quy tắc.

**Ví dụ phản chứng (counterexample)** là một trường hợp được cố ý chọn để thử thách cách diễn giải hiện tại của quy tắc. Nó giúp trả lời: điều gì xảy ra nếu chỉ một điều kiện thay đổi, nếu dữ liệu nằm đúng ranh giới, nếu một giả định không còn đúng hoặc nếu hai quy tắc cùng tác động? Ví dụ phản chứng có thể cho thấy quy tắc đang thiếu điều kiện, có ngoại lệ chưa được mô tả hoặc có nhiều cách hiểu cần được chủ sở hữu nghiệp vụ xác nhận.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, dùng ví dụ phản chứng là cách chuyển yêu cầu thành các tình huống có thể kiểm tra và tìm giới hạn của hành vi được mô tả. Nhóm không chỉ tìm dữ liệu sai định dạng. Một trường hợp có thể hoàn toàn hợp lệ về mặt kỹ thuật nhưng vẫn là phản chứng quan trọng vì nó thách thức một giả định nghiệp vụ, chẳng hạn đơn hàng có tổng tiền đạt ngưỡng khi cộng phí vận chuyển nhưng chưa đạt ngưỡng nếu chỉ tính tiền hàng.

## 1. Ví dụ phản chứng có vai trò gì?

Một ví dụ thông thường minh họa điều kiện được đáp ứng. Ví dụ phản chứng thay đổi dữ kiện hoặc ngữ cảnh để xem kết luận còn đúng không. Khi được chọn có chủ đích, nó giúp nhóm phát hiện những phần yêu cầu chưa được diễn đạt đủ rõ.

Ví dụ, quy tắc ban đầu là:

> Khách hàng hạng GOLD có thể dùng voucher khi tổng tiền đơn hàng từ 500.000 đồng trở lên.

Một ví dụ thành công có thể là khách hàng hạng GOLD có đơn hàng 700.000 đồng và voucher được áp dụng. Nhưng ví dụ đó chưa trả lời:

- Đơn hàng đúng 500.000 đồng có đủ điều kiện không?
- Đơn hàng 499.999 đồng có bị từ chối không?
- Phí vận chuyển có được tính vào ngưỡng không?
- Khách hàng hạng PLATINUM có được áp dụng không?
- Voucher đã hết hạn hoặc đã được sử dụng có còn hợp lệ không?
- Nếu khách hàng không đủ hạng và đơn hàng cũng dưới ngưỡng, hệ thống ưu tiên thông báo nào?

Mỗi câu hỏi tạo ra một hướng tìm phản chứng. Một số câu trả lời có thể suy ra từ câu chữ đã xác nhận; một số cần chủ sở hữu nghiệp vụ quyết định. Người kiểm thử không được tự chọn một đáp án rồi xem đó là đặc tả.

### 1.1. Phân biệt ví dụ thành công, ví dụ âm tính và ví dụ phản chứng

Các khái niệm này gần nhau nhưng có mục tiêu khác nhau:

| Loại ví dụ | Mục tiêu | Ví dụ |
|---|---|---|
| Ví dụ thành công (positive example) | Cho thấy điều kiện được đáp ứng và hành vi phải xảy ra | Khách hàng GOLD, đơn hàng 700.000 đồng, voucher đang hoạt động và chưa dùng |
| Ví dụ âm tính (negative example) | Cho thấy một điều kiện không hợp lệ và hành vi phải bị từ chối | Khách hàng SILVER dùng voucher chỉ dành cho GOLD |
| Ví dụ phản chứng (counterexample) | Thử thách một cách hiểu hoặc giả định, qua đó tìm giới hạn hay ngoại lệ của quy tắc | Đơn hàng có tiền hàng 480.000 đồng và phí vận chuyển 30.000 đồng: ngưỡng được tính trên phần nào? |
| Ví dụ biên (boundary example) | Kiểm tra ngay dưới, tại và ngay trên ranh giới | 499.999, 500.000 và 500.001 đồng |
| Trường hợp ngoại lệ (exception) | Xác minh hành vi được quy định khác với quy tắc thông thường | Voucher được gia hạn riêng cho một nhóm khách hàng theo chính sách đã phê duyệt |

Một ví dụ âm tính có thể đồng thời là phản chứng nếu nó làm lộ ra một giả định sai. Tuy nhiên, không phải mọi dữ liệu không hợp lệ đều là phản chứng hữu ích. Gửi một chuỗi vào trường chỉ nhận số nguyên là kiểm tra kiểu dữ liệu; gửi một giá trị số hợp lệ nhưng làm lộ ra cách hiểu khác nhau về ngưỡng nghiệp vụ thường có giá trị phản chứng cao hơn.

### 1.2. Phản chứng không phải là tự đặt ra quy tắc mới

Mục đích của phản chứng là làm rõ điều chưa biết. Khi ví dụ chỉ ra yêu cầu có nhiều cách hiểu, kết quả đúng của hoạt động phân tích có thể là một câu hỏi cần xác nhận, không phải một expected result được tự suy diễn.

Ví dụ, câu “đơn hàng tối thiểu 500.000 đồng” có thể được hiểu là:

- Tổng tiền hàng trước phí vận chuyển.
- Tổng tiền sau giảm giá.
- Tổng tiền khách phải trả sau thuế và phí.
- Giá trị hàng hóa đủ điều kiện, không tính một số nhóm sản phẩm.

Nếu tài liệu không nói rõ, người kiểm thử cần trình bày các ví dụ phân biệt những cách hiểu này để chủ sở hữu nghiệp vụ chọn quy tắc. Chỉ sau khi xác nhận mới chuyển từng ví dụ thành test case có kết quả mong đợi cố định.

## 2. Bắt đầu từ một quy tắc có thể kiểm chứng

Trước khi tạo phản chứng, hãy viết lại quy tắc dưới dạng điều kiện và kết quả. Một câu nghiệp vụ càng cụ thể thì càng dễ xác định trường hợp nào làm nó đúng hoặc sai.

Một quy tắc thường có thể phân tích thành:

- **Đối tượng:** ai hoặc dữ liệu nào chịu tác động.
- **Điều kiện:** những tiêu chí phải thỏa mãn.
- **Hành động:** hệ thống được phép hoặc phải thực hiện điều gì.
- **Kết quả:** đầu ra, trạng thái và tác dụng phụ được kỳ vọng.
- **Phạm vi:** thời điểm, vai trò, kênh, loại dữ liệu hoặc ngữ cảnh áp dụng.
- **Ngoại lệ:** trường hợp được xử lý khác nếu có quy định.

Ví dụ quy tắc voucher được làm rõ như sau:

1. Voucher phải ở trạng thái **ACTIVE** và chưa hết hạn.
2. Khách hàng phải thuộc hạng **GOLD** hoặc **PLATINUM**.
3. Tài khoản chưa sử dụng voucher.
4. Tổng tiền hàng đủ điều kiện, tính trước phí vận chuyển và sau các giảm giá được áp dụng trước đó, phải từ 500.000 đồng trở lên.
5. Khi đủ điều kiện, giảm 10% trên tổng tiền hàng đủ điều kiện, tối đa 100.000 đồng.
6. Mỗi tài khoản chỉ được sử dụng voucher một lần.

Khi quy tắc được viết rõ, có thể tạo ví dụ thành công và phản chứng bằng cách thay đổi từng điều kiện. Nếu còn thiếu thông tin như cách làm tròn tiền, thời điểm hết hạn hoặc thứ tự ưu tiên thông báo, ghi riêng thành câu hỏi.

### 2.1. Tách điều kiện độc lập và điều kiện phụ thuộc

Một quy tắc có nhiều điều kiện cần được phân rã. Với ví dụ voucher:

| Điều kiện | Dữ liệu hoặc nguồn | Câu hỏi kiểm tra |
|---|---|---|
| Trạng thái voucher | Cấu hình voucher | Voucher đang ACTIVE, DRAFT hay EXPIRED? |
| Hạng khách hàng | Hồ sơ khách hàng | Hạng nào được phép sử dụng? |
| Giá trị đơn hàng | Các dòng hàng và quy tắc tính tiền | Giá trị nào được dùng để so với ngưỡng? |
| Lịch sử sử dụng | Bản ghi đổi voucher | Tài khoản đã sử dụng voucher chưa? |
| Thời hạn | Thời điểm hiện tại và múi giờ | Tại đúng thời điểm hết hạn, voucher còn dùng được không? |
| Mức giảm | Tỷ lệ và giới hạn tối đa | Khi tiền giảm vượt mức trần, hệ thống áp dụng giá trị nào? |

Các điều kiện có thể độc lập, nhưng cũng có thể phụ thuộc nhau. Chẳng hạn, không nên tính mức giảm cuối cùng trước khi xác định các dòng hàng có đủ điều kiện. Việc nhận diện quan hệ này giúp chọn đúng thứ tự và tổ hợp phản chứng.

## 3. Tạo phản chứng bằng cách thay đổi từng điều kiện

Một cách hiệu quả là bắt đầu từ một ví dụ thành công đã xác nhận, sau đó thay đổi đúng một yếu tố trong mỗi ví dụ. Cách làm này giúp xác định điều kiện nào quyết định kết quả.

Giả sử ví dụ chuẩn là:

- Voucher **ACTIVE**, còn hạn và chưa được tài khoản sử dụng.
- Khách hàng hạng **GOLD**.
- Tổng tiền hàng đủ điều kiện là 700.000 đồng.
- Phí vận chuyển là 30.000 đồng.
- Mức giảm là 10%, tối đa 100.000 đồng.

Kết quả kỳ vọng: voucher được áp dụng và giảm 70.000 đồng trên tiền hàng đủ điều kiện.

Từ trường hợp chuẩn, tạo các biến thể:

| ID ví dụ | Thay đổi so với trường hợp chuẩn | Câu hỏi hoặc kết luận cần xác minh |
|---|---|---|
| EX-01 | Giữ nguyên mọi điều kiện | Trường hợp đủ điều kiện phải được chấp nhận |
| EX-02 | Hạng khách hàng đổi từ GOLD sang SILVER | Khách hàng không thuộc nhóm đủ điều kiện có bị từ chối không? |
| EX-03 | Trạng thái voucher đổi từ ACTIVE sang DRAFT | Voucher chưa phát hành có bị từ chối không? |
| EX-04 | Voucher chuyển sang EXPIRED | Hệ thống có ngăn sử dụng voucher hết hạn không? |
| EX-05 | Tài khoản đã sử dụng voucher | Quy tắc sử dụng một lần có được thực thi không? |
| EX-06 | Tiền hàng giảm còn 499.999 đồng | Giá trị dưới ngưỡng có bị từ chối không? |
| EX-07 | Tiền hàng đúng 500.000 đồng | Từ “từ ... trở lên” có bao gồm giá trị bằng ngưỡng không? |
| EX-08 | Tiền hàng tăng lên 500.001 đồng | Giá trị ngay trên ngưỡng có được chấp nhận không? |

Mỗi ví dụ từ EX-02 đến EX-08 thay đổi một yếu tố chính. Nếu hệ thống phản hồi khác với quy tắc đã xác nhận, có thể xác định rõ điều kiện gây ra sai lệch. Nếu kết quả chưa được quy định, ví dụ giúp nhóm đưa ra câu hỏi cụ thể.

### 3.1. Vì sao nên thay đổi một yếu tố trước?

Nếu một ví dụ đồng thời đổi hạng khách hàng, trạng thái voucher và tổng tiền, khi hệ thống từ chối thì không biết điều kiện nào dẫn đến kết quả đó. Một phản chứng tốt ban đầu nên cô lập nguyên nhân để làm rõ từng quy tắc.

Sau khi đã hiểu hành vi từng điều kiện riêng lẻ, nhóm có thể kết hợp nhiều yếu tố để kiểm tra tương tác, thứ tự ưu tiên và các trường hợp có nhiều điều kiện sai. Không nên dừng ở cách thử từng điều kiện riêng nếu nghiệp vụ có những tương tác quan trọng.

## 4. Dùng giá trị sát ranh giới để tìm giới hạn của quy tắc

Từ ngữ như “ít nhất”, “lớn hơn”, “không quá”, “trước thời điểm” hoặc “trong vòng” thường chứa ranh giới dễ bị hiểu sai. Ví dụ phản chứng giúp xác định quy tắc có bao gồm chính giá trị biên hay không.

Với điều kiện tổng tiền hàng từ 500.000 đồng trở lên:

| Giá trị | Vị trí so với biên | Kết quả theo quy tắc đã xác nhận |
|---:|---|---|
| 499.999 đồng | Dưới biên một đơn vị | Từ chối |
| 500.000 đồng | Đúng biên | Chấp nhận |
| 500.001 đồng | Trên biên một đơn vị | Chấp nhận |

Bộ ba này giúp phát hiện lỗi so sánh như dùng dấu lớn hơn thay vì lớn hơn hoặc bằng. Với số thực, ngày giờ hoặc tỷ lệ phần trăm, cần xác định độ chính xác và đơn vị trước khi chọn giá trị sát biên.

### 4.1. Ranh giới không chỉ là con số

Có nhiều loại ranh giới cần tìm:

- **Ranh giới số lượng:** số lượng tối thiểu/tối đa, giới hạn ký tự, kích thước tệp.
- **Ranh giới thời gian:** trước, đúng tại và sau thời điểm hết hạn; múi giờ; thời gian chờ.
- **Ranh giới trạng thái:** chuyển từ trạng thái được phép sang trạng thái bị cấm.
- **Ranh giới quyền:** vai trò vừa đủ quyền so với vai trò thiếu quyền.
- **Ranh giới phạm vi:** sản phẩm thuộc hoặc không thuộc nhóm được áp dụng.
- **Ranh giới tần suất:** lần sử dụng cuối cùng được phép so với lần tiếp theo bị từ chối.
- **Ranh giới tài nguyên:** vừa đủ tồn kho so với thiếu một đơn vị.

Ví dụ, voucher hết hạn lúc 23:59:59 theo múi giờ đã xác nhận. Cần kiểm tra thời điểm ngay trước mốc, đúng mốc và ngay sau mốc theo độ chính xác mà hệ thống hỗ trợ. Nếu hợp đồng chỉ ghi ngày hết hạn mà không nói thời điểm hoặc múi giờ, trước tiên phải làm rõ cách diễn giải.

### 4.2. Giá trị biên và độ chính xác

Không phải lúc nào cũng có thể dùng đơn vị cộng/trừ một như số nguyên. Với tiền tệ, cần biết đơn vị nhỏ nhất được lưu và làm tròn. Với ngày giờ, cần biết độ chính xác đến ngày, giây hay mili giây. Với tỷ lệ, cần biết số chữ số thập phân được chấp nhận.

Nếu số tiền được lưu theo đơn vị đồng nguyên, các giá trị 499.999, 500.000 và 500.001 đồng có ý nghĩa rõ. Nếu hệ thống hỗ trợ nhiều loại tiền có đơn vị nhỏ nhất khác nhau, phải chọn giá trị biên theo quy tắc tiền tệ của từng loại.

## 5. Dùng phản chứng để phát hiện giả định ẩn

Một câu yêu cầu có thể bỏ qua điều kiện mà người viết cho là hiển nhiên. Ví dụ phản chứng đưa những giả định đó ra ánh sáng.

Với voucher, các giả định có thể bị bỏ sót gồm:

- Phí vận chuyển có được cộng vào ngưỡng không?
- Sản phẩm đang giảm giá có được tính vào tổng tiền đủ điều kiện không?
- Hàng tặng hoặc phí dịch vụ có được tính không?
- Đơn hàng có nhiều loại tiền tệ được xử lý ra sao?
- Khách hàng đổi hạng ngay trong phiên có được áp dụng hạng mới tức thì không?
- Voucher được áp dụng ở thời điểm thêm vào giỏ hay ở thời điểm thanh toán?
- Hai yêu cầu sử dụng cùng voucher đến gần như đồng thời có thể cùng thành công không?

Ví dụ phân biệt cách tính ngưỡng:

| Ví dụ | Tiền hàng đủ điều kiện | Phí vận chuyển | Tổng phải trả | Câu hỏi |
|---|---:|---:|---:|---|
| CE-01 | 480.000 | 30.000 | 510.000 | Có đủ ngưỡng nếu tính cả vận chuyển không? |
| CE-02 | 500.000 | 30.000 | 530.000 | Có đủ ngưỡng nếu chỉ tính tiền hàng không? |
| CE-03 | 520.000 | 0 | 520.000 | Trường hợp không có phí vận chuyển có hành vi nhất quán không? |

Theo quy tắc minh họa đã xác nhận ở phần trước, chỉ tiền hàng đủ điều kiện được dùng để so ngưỡng, do đó CE-01 phải bị từ chối. Nhưng nếu yêu cầu ban đầu chỉ nói “tổng tiền đơn hàng”, CE-01 là ví dụ phản chứng để làm rõ phạm vi tính tiền; không được mặc định đáp án.

### 5.1. Phản chứng bằng cách thay đổi ngữ cảnh

Không chỉ dữ liệu trong request mới có thể làm thay đổi kết quả. Cùng một request có thể được xử lý khác khi ngữ cảnh thay đổi:

- Người gọi có vai trò khác.
- Tài khoản bị khóa sau khi đăng nhập.
- Cấu hình giới hạn được cập nhật.
- Voucher hết hạn giữa lúc thêm vào giỏ và thanh toán.
- Tồn kho bị một giao dịch khác tiêu thụ.
- Hệ thống nhận cùng một sự kiện nhiều lần.

Các ví dụ này kiểm tra giả định về thời điểm đọc dữ liệu, quyền và tính nhất quán. Cần ghi rõ thời điểm và trạng thái ban đầu để test có thể tái hiện.

## 6. Phản chứng cho tổ hợp điều kiện và quy tắc ưu tiên

Khi một kết quả phụ thuộc vào nhiều điều kiện, thử từng điều kiện riêng chưa đủ. Nhóm cần kiểm tra các tổ hợp quan trọng và xác định hệ thống xử lý khi nhiều điều kiện cùng không đạt.

Với voucher, bốn điều kiện chính là:

- Khách hàng thuộc hạng đủ điều kiện.
- Tiền hàng đạt ngưỡng.
- Voucher đang hoạt động và còn hạn.
- Tài khoản chưa sử dụng voucher.

Bảng sau dùng một trường hợp hợp lệ và một số trường hợp thay đổi một điều kiện:

| Quy tắc | R1 | R2 | R3 | R4 | R5 |
|---|---:|---:|---:|---:|---:|
| Hạng GOLD/PLATINUM | Có | Không | Có | Có | Có |
| Tiền hàng đạt ngưỡng | Có | Có | Không | Có | Có |
| Voucher hoạt động và còn hạn | Có | Có | Có | Không | Có |
| Chưa sử dụng | Có | Có | Có | Có | Không |
| **Kết quả** | Áp dụng | Từ chối | Từ chối | Từ chối | Từ chối |

Bảng này tạo độ bao phủ theo từng điều kiện. Nó chưa bao phủ tất cả tổ hợp có thể có. Với bốn điều kiện Boolean, có thể có đến 16 tổ hợp trước khi xét thêm các trạng thái và giá trị khác. Nhóm cần chọn tiêu chí bao phủ phù hợp: từng điều kiện, cặp điều kiện, toàn bộ tổ hợp hoặc các tổ hợp có rủi ro cao.

### 6.1. Khi nhiều điều kiện cùng sai

Xét khách hàng hạng SILVER, đơn hàng dưới 500.000 đồng và voucher đã hết hạn. Hệ thống phải từ chối, nhưng câu hỏi là phản hồi nào được ưu tiên:

- Lỗi hạng khách hàng?
- Lỗi giá trị đơn hàng?
- Lỗi voucher hết hạn?
- Trả tất cả lỗi có thể xác định?

Đây là vấn đề thứ tự kiểm tra hoặc cơ chế tổng hợp lỗi. Nếu nghiệp vụ không quy định, ghi nhận là câu hỏi mở. Đừng tự suy ra thứ tự từ cách giao diện hiện tại hiển thị thông báo, trừ khi giao diện đó là cơ sở kiểm thử được phê duyệt.

### 6.2. Bảng quyết định và tổ hợp phản chứng

Bảng quyết định giúp tổ chức các tổ hợp điều kiện thành quy tắc. Ví dụ phản chứng là cách chọn các cột trong bảng để thử thách từng nhánh. Có thể dùng các chiến lược:

- Bao phủ từng điều kiện: mỗi điều kiện ít nhất một lần đúng và một lần sai.
- Bao phủ cặp: các cặp giá trị của hai điều kiện cùng xuất hiện.
- Bao phủ toàn bộ: chạy mọi tổ hợp khi số lượng điều kiện nhỏ và rủi ro yêu cầu.
- Bao phủ theo rủi ro: chọn các tổ hợp có hậu quả lớn hoặc từng phát sinh lỗi.

Không nên tuyên bố đã bao phủ toàn bộ tổ hợp chỉ vì đã kiểm tra một trường hợp thành công và vài trường hợp âm tính. Hãy ghi rõ tiêu chí bao phủ đã chọn.

## 7. Phản chứng cho trạng thái, thời gian và thao tác lặp

Một quy tắc có thể đúng tại thời điểm này nhưng không còn đúng sau khi trạng thái thay đổi. Ví dụ phản chứng giúp kiểm tra hành vi theo vòng đời của đối tượng.

### 7.1. Trạng thái

Với voucher, thử các trạng thái:

- **DRAFT:** chưa phát hành.
- **ACTIVE:** đang có hiệu lực.
- **EXPIRED:** đã hết hạn.
- **DISABLED:** bị vô hiệu hóa theo thao tác quản trị.
- **REDEEMED:** đã được sử dụng nếu trạng thái này được mô hình hóa ở cấp voucher hoặc bản ghi sử dụng.

Cần xác định trạng thái nào là trạng thái của voucher và trạng thái nào là trạng thái sử dụng của tài khoản. Không trộn hai loại đối tượng. Nếu một voucher được nhiều tài khoản sử dụng, trạng thái voucher có thể vẫn là ACTIVE trong khi một tài khoản cụ thể đã dùng voucher.

### 7.2. Thời gian

Tạo các ví dụ ở ba thời điểm:

1. Ngay trước thời điểm bắt đầu có hiệu lực.
2. Đúng thời điểm bắt đầu hoặc hết hạn.
3. Ngay sau mốc thời gian.

Cần ghi múi giờ, độ chính xác đồng hồ và nguồn thời gian. Nếu thời điểm được tính từ máy chủ, không nên dùng đồng hồ thiết bị của người dùng làm căn cứ kỳ vọng. Với tác vụ bất đồng bộ, cần xác định khoảng chờ và thời điểm kết quả phải quan sát được.

### 7.3. Lặp và đồng thời

Các phản chứng quan trọng gồm:

- Gửi cùng request hai lần với cùng khóa idempotency.
- Gửi cùng khóa nhưng nội dung khác.
- Hai yêu cầu cùng sử dụng voucher ở gần như cùng thời điểm.
- Một yêu cầu sử dụng voucher trong khi quản trị viên vô hiệu hóa voucher.
- Một giao dịch cập nhật hạng khách hàng đồng thời với giao dịch áp dụng voucher.

Kết quả mong đợi phải xuất phát từ quy tắc đã xác nhận. Ví dụ, nếu mỗi tài khoản chỉ được dùng voucher một lần, hai yêu cầu đồng thời không được tạo hai lần sử dụng thành công. Cần xác minh cả phản hồi, bản ghi sử dụng và tác dụng phụ, không chỉ mã trả về của từng request.

## 8. Viết ví dụ phản chứng thành đặc tả có thể chạy

Ví dụ phản chứng chỉ hữu ích khi người khác có thể hiểu và tái hiện. Nên ghi điều kiện ban đầu, hành động, kết quả mong đợi và nguồn quy tắc.

### 8.1. Cấu trúc Given–When–Then

Một cách trình bày phổ biến:

- **Given (Cho trước):** trạng thái và dữ liệu ban đầu.
- **When (Khi):** hành động được thực hiện.
- **Then (Thì):** kết quả quan sát được.

Ví dụ thành công:

~~~gherkin
Scenario: Khách hàng đủ điều kiện áp dụng voucher
  Given voucher đang ACTIVE và chưa hết hạn
  And khách hàng có hạng GOLD
  And tài khoản chưa sử dụng voucher
  And tổng tiền hàng đủ điều kiện là 700000 VND
  When khách hàng áp dụng voucher
  Then hệ thống chấp nhận voucher
  And số tiền giảm là 70000 VND
~~~

Ví dụ phản chứng về ranh giới:

~~~gherkin
Scenario: Từ chối voucher khi tiền hàng thấp hơn ngưỡng một đơn vị
  Given voucher đang ACTIVE và chưa hết hạn
  And khách hàng có hạng GOLD
  And tài khoản chưa sử dụng voucher
  And tổng tiền hàng đủ điều kiện là 499999 VND
  When khách hàng áp dụng voucher
  Then hệ thống từ chối vì chưa đạt ngưỡng tối thiểu
  And không ghi nhận lần sử dụng voucher
~~~

Ví dụ phản chứng về phí vận chuyển:

~~~gherkin
Scenario: Phí vận chuyển không làm đơn hàng đạt ngưỡng
  Given voucher yêu cầu tiền hàng đủ điều kiện từ 500000 VND
  And tiền hàng đủ điều kiện là 480000 VND
  And phí vận chuyển là 30000 VND
  When khách hàng áp dụng voucher
  Then hệ thống từ chối vì tiền hàng đủ điều kiện dưới ngưỡng
~~~

Các ví dụ trên giả định quy tắc tính ngưỡng đã được xác nhận. Nếu chưa xác nhận, viết chúng dưới dạng câu hỏi nghiệp vụ và chưa khóa Then thành kết quả cuối cùng.

### 8.2. Giữ ví dụ ngắn và tập trung

Một ví dụ tốt thường có một mục tiêu chính. Tránh nhồi quá nhiều dữ liệu không liên quan vào một kịch bản vì khó biết yếu tố nào tạo ra kết quả. Có thể dùng bảng dữ liệu để chia sẻ các trường hợp có cùng cấu trúc:

| Trường hợp | Hạng | Tiền hàng | Trạng thái voucher | Đã dùng | Kỳ vọng |
|---|---|---:|---|---|---|
| V-01 | GOLD | 700.000 | ACTIVE | Không | Áp dụng |
| V-02 | SILVER | 700.000 | ACTIVE | Không | Từ chối |
| V-03 | GOLD | 499.999 | ACTIVE | Không | Từ chối |
| V-04 | GOLD | 500.000 | ACTIVE | Không | Áp dụng |
| V-05 | GOLD | 700.000 | EXPIRED | Không | Từ chối |
| V-06 | GOLD | 700.000 | ACTIVE | Có | Từ chối |

Bảng này có thể trở thành bộ dữ liệu cho test parameterized. Cần bảo đảm mỗi dòng là một trường hợp độc lập và có thể tái tạo tiền điều kiện.

## 9. Phân tích phản chứng khi kết quả không như dự kiến

Khi hệ thống trả kết quả khác với dự kiến, đừng vội kết luận đó là defect. Trước tiên xác định phản chứng đã thách thức phần nào:

1. **Quy tắc đã rõ và được xác nhận chưa?** Nếu không, có thể là khoảng trống đặc tả.
2. **Dữ liệu và tiền điều kiện có đúng không?** Nếu sai, test setup cần được sửa.
3. **Kết quả quan sát có đáng tin cậy không?** Kiểm tra đúng môi trường, phiên bản và dữ liệu sau xử lý.
4. **Hành vi có vi phạm quy tắc đã xác nhận không?** Nếu có, ghi defect với bằng chứng.
5. **Có ngoại lệ hoặc quy tắc liên quan chưa được xét không?** Nếu có, bổ sung câu hỏi và ví dụ.
6. **Bộ test có thiếu trường hợp phân biệt không?** Nếu có, bổ sung test case để xác định phạm vi.

Ví dụ, EX-07 với tiền hàng đúng 500.000 đồng bị từ chối. Nếu yêu cầu đã xác nhận “từ 500.000 đồng trở lên”, dữ liệu chuẩn và môi trường đúng, đây có thể là defect do so sánh sai. Nếu yêu cầu chỉ ghi “đơn hàng tối thiểu 500.000 đồng” nhưng chưa định nghĩa tiền hàng hay tổng thanh toán, cần làm rõ trước khi phân loại lỗi.

### 9.1. Phân biệt ba kết quả của hoạt động phản chứng

| Kết quả phân tích | Ý nghĩa | Việc tiếp theo |
|---|---|---|
| Quy tắc rõ, hệ thống làm đúng | Ví dụ xác nhận hành vi đã quy định | Giữ ví dụ làm test case hoặc regression test |
| Quy tắc rõ, hệ thống làm sai | Có bằng chứng về sai lệch sản phẩm | Ghi defect và liên kết với test case/yêu cầu |
| Quy tắc chưa rõ hoặc mâu thuẫn | Chưa có oracle đáng tin cậy | Gửi câu hỏi, ghi quyết định sau khi được xác nhận rồi cập nhật test |

Việc phân biệt này ngăn nhóm tạo defect từ một kỳ vọng chưa được phê duyệt và giúp tài liệu yêu cầu tiến bộ qua từng vòng trao đổi.

## 10. Mẫu ghi nhận ví dụ phản chứng

Có thể dùng mẫu sau trong tài liệu đặc tả hoặc công cụ quản lý test:

| Trường | Nội dung |
|---|---|
| Example ID | Mã ví dụ ổn định |
| Requirement ID | Yêu cầu hoặc quy tắc nguồn |
| Rule under test | Quy tắc đang được thử thách |
| Baseline example | Trường hợp chuẩn đã được xác nhận |
| Changed factor | Yếu tố được thay đổi |
| Preconditions | Trạng thái và dữ liệu ban đầu |
| Action | Hành động được thực hiện |
| Expected result | Kết quả theo quy tắc đã xác nhận hoặc câu hỏi cần làm rõ |
| Observed result | Kết quả thực tế khi chạy |
| Side effects | Dữ liệu, trạng thái và tác động liên quan |
| Risk | Hậu quả nếu quy tắc bị thực hiện sai |
| Decision / Owner | Kết luận và người xác nhận quy tắc |

Nếu một ví dụ đang dùng để làm rõ yêu cầu, hãy ghi trạng thái như **NEEDS_CLARIFICATION** trong tài liệu hoặc công cụ phù hợp. Chỉ chuyển nó thành test case có expected result chính thức sau khi chủ sở hữu xác nhận. Không dùng trạng thái ví dụ này thay cho trạng thái quản lý test của dự án nếu chưa có quy ước.

## 11. Những lỗi thường gặp khi tạo phản chứng

| Lỗi thường gặp | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ có ví dụ thành công | Không biết quy tắc dừng ở đâu | Tạo biến thể thay đổi từng điều kiện và ví dụ sát biên |
| Thay đổi nhiều yếu tố cùng lúc | Không xác định được nguyên nhân kết quả | Bắt đầu bằng ví dụ chỉ thay một yếu tố |
| Coi mọi đầu vào sai định dạng là phản chứng nghiệp vụ | Bỏ lỡ trường hợp hợp lệ nhưng thách thức cách hiểu quy tắc | Tạo phản chứng từ giả định, ngữ cảnh và ranh giới nghiệp vụ |
| Tự quyết định kết quả cho yêu cầu mơ hồ | Test oracle không có căn cứ | Ghi câu hỏi và xin xác nhận trước khi khóa expected result |
| Bỏ qua trạng thái và thời gian | Bỏ sót lỗi hết hạn, chuyển trạng thái và cạnh tranh | Tạo ví dụ trước, tại và sau mốc; kiểm tra trạng thái và sự kiện |
| Chỉ kiểm tra thông báo | Bỏ sót dữ liệu hoặc tác dụng phụ sai | Kiểm tra phản hồi, trạng thái, dữ liệu và side effect |
| Tuyên bố bao phủ toàn bộ từ vài ví dụ | Đánh giá quá mức độ bao phủ | Ghi tiêu chí bao phủ: điều kiện, cặp, toàn bộ tổ hợp hoặc theo rủi ro |
| Không giữ liên kết với yêu cầu | Khó cập nhật khi quy tắc đổi | Gắn Example ID với Requirement ID và Test Case ID |

## 12. Checklist rà soát trước khi chuyển ví dụ thành test case

**Quy tắc và phạm vi**
- Quy tắc đã được viết thành điều kiện và kết quả có thể kiểm chứng chưa?
- Đã xác định đối tượng, phạm vi, thời điểm và trạng thái áp dụng chưa?
- Đã phân biệt điều đã xác nhận với giả định và câu hỏi còn mở chưa?

**Chọn phản chứng**
- Có ví dụ thành công làm mốc so sánh chưa?
- Đã thay đổi từng điều kiện riêng lẻ để tìm giới hạn chưa?
- Đã kiểm tra dưới biên, đúng biên và trên biên chưa?
- Đã xem xét null, thiếu dữ liệu, trạng thái, quyền, thời gian và tác dụng phụ chưa?
- Đã thử các tổ hợp điều kiện có rủi ro cao chưa?

**Expected result và bằng chứng**
- Kết quả mong đợi có căn cứ từ yêu cầu đã xác nhận không?
- Khi nhiều cách hiểu tồn tại, ví dụ đã được đánh dấu cần làm rõ chưa?
- Có thể kiểm tra phản hồi, trạng thái, dữ liệu và tác dụng phụ không?
- Có cách tái tạo tiền điều kiện và dữ liệu của ví dụ không?

**Truy vết và bao phủ**
- Mỗi ví dụ có mã và liên kết đến yêu cầu nguồn không?
- Ví dụ đã được chuyển thành test case có mục tiêu rõ ràng chưa?
- Tiêu chí bao phủ đã được ghi đúng với phạm vi thực tế chưa?
- Các phản chứng có giá trị đã được giữ lại để chạy hồi quy khi quy tắc thay đổi không?

## 13. Kết luận

Ví dụ phản chứng giúp nhóm kiểm thử tìm giới hạn của một quy tắc bằng cách thử các trường hợp làm thay đổi điều kiện, ngữ cảnh, trạng thái hoặc thời điểm. Bắt đầu từ một ví dụ thành công đã xác nhận, thay đổi từng yếu tố, kiểm tra giá trị sát biên và sau đó thử các tổ hợp quan trọng. Cách làm này giúp phát hiện giả định ẩn, ngoại lệ chưa mô tả và những chỗ đặc tả có nhiều cách hiểu.

Khi mỗi ví dụ được gắn với yêu cầu nguồn, dữ liệu, hành động, kết quả mong đợi và bằng chứng, nó có thể trở thành một test case rõ ràng và tái sử dụng được. Nếu phản chứng cho thấy quy tắc chưa đủ rõ, kết quả cần là câu hỏi được xác nhận trước khi chốt expected result. Nhờ vậy, bộ kiểm thử phản ánh đúng hành vi đã thống nhất và tăng độ bao phủ có ý nghĩa.
