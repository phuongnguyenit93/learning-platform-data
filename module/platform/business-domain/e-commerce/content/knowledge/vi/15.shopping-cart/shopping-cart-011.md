# Thực hành nghiệm thu giỏ chứa hàng hợp lệ, hết hàng và ngừng bán

> **Trọng tâm bài học:** Nghiệm thu giỏ hỗn hợp bằng tập khách chọn, lý do hợp lệ của từng dòng và sổ tiền, lượng, cam kết từ mở giỏ đến đơn. **Nguyên tắc cốt lõi:** Hàng còn lưu không tự được mua, tồn nhìn thấy không phải giữ hàng và một ý định hoặc quyền hoàn chỉ được thực hiện đúng một lần, kể cả khi phản hồi mất hoặc tới lặp.

## Mục tiêu học tập

- Phân biệt dòng hợp lệ, thiếu lượng, ngừng bán và chưa chọn bằng căn cứ chào bán, nguồn phục vụ cùng ý định mua.
- Lập bộ dữ kiện và bảng bằng chứng cho từng bước, không dùng một thông báo giao diện thay kết quả giao dịch.
- Tính lại ngưỡng mã, phân bổ theo đơn vị và số phải thu khi khách chủ động đổi tập chọn.
- Thiết kế tiêu chí Given–When–Then cho hàng cuối, gửi lại, nội dung xung đột và kết quả chưa xác định.
- Đối chiếu phần giỏ còn lưu, giữ hàng, tiền thực thu và hoàn một phần mà không trộn lịch sử ca chính với nhánh thay thế.

## 1. Bài toán nghiệm thu: giỏ còn lưu hàng không đồng nghĩa toàn bộ giỏ còn mua được

Một giỏ hàng có thể lưu đồng thời món đang bán và còn hàng, món tạm hết hàng, món đã ngừng bán và món khách chưa muốn mua. Nếu kiểm thử chỉ xác nhận “các sản phẩm vẫn xuất hiện trên màn hình”, hệ thống có thể vượt qua kiểm thử dù thu tiền cho một dòng không thể thực hiện. Nếu kiểm thử chỉ xác nhận “không đặt được”, hệ thống lại có thể chặn cả những món hợp lệ mà khách muốn mua riêng.

Bài thực hành này yêu cầu nghiệm thu bằng **kết quả tiền, lượng và cam kết theo từng dòng**, không bằng màu sắc hay tên thông báo. Cần trả lời được bốn câu hỏi:

- Dòng nào còn là ý định được lưu, dòng nào đang được khách chọn mua?
- Dòng được chọn có chào bán hợp lệ và đủ lượng tại đúng nơi phục vụ hay không?
- Khi khách bỏ chọn dòng lỗi, tiền hàng và quyền dùng mã phải thay đổi thế nào?
- Tại mốc chấp nhận đơn, cửa hàng đã thực sự giữ và cam kết lượng nào?

Giỏ không phải danh sách hàng bị bỏ đi khi danh mục thay đổi. Một dòng hết hàng có thể được khách giữ để mua sau; một dòng ngừng bán có thể cần hiển thị đủ thông tin để giải thích vì sao không mua được. Ngược lại, sự tồn tại của dòng trong giỏ không tạo quyền được mua theo giá cũ hoặc lấy hàng từ kho không phục vụ địa chỉ nhận.

**Phạm vi bài:** xây dựng bộ dữ kiện, thực hiện các thao tác kiểm thử và đối chiếu đầu ra của một giỏ hỗn hợp. Không coi ngừng bán là thu hồi an toàn sản phẩm, không tự đặt ra nghĩa vụ pháp lý và không thiết kế quy trình kho chi tiết. Thanh toán, giao và trả chỉ được đưa vào ở những mốc cần kiểm chứng rằng quyết định của giỏ đã chuyển đúng sang đơn.

## 2. Tách những trạng thái thường bị gom vào một nhãn “không khả dụng”

### 2.1. Các trục cần quan sát độc lập

| Trục | Câu hỏi cần trả lời | Ví dụ không được suy thay |
|---|---|---|
| Tồn tại của dòng giỏ | Khách từng lưu ý định gì, với định danh nào? | Dòng còn lưu không chứng minh sản phẩm còn bán |
| Lựa chọn của khách | Dòng hoặc phần lượng nào được đề nghị mua ở lượt này? | Có trong giỏ không có nghĩa được chọn |
| Chào bán | Đúng nhà bán, cấu hình, kênh và thời điểm có chấp nhận bán không? | Còn tồn vật lý không chứng minh được bán |
| Khả năng đáp ứng | Nguồn phục vụ có đủ lượng có thể cam kết cho yêu cầu không? | Tổng tồn toàn hệ thống không thay tồn phục vụ |
| Giá và ưu đãi | Phiên bản nào tạo ra số phải trả của tập đã chọn? | Giá lần thêm hàng không tự được bảo lưu |
| Giữ hàng | Đã có cam kết giữ nào, của giao dịch nào, đến mốc nào? | Nhãn “còn 1” không phải chỗ giữ |
| Tiến trình đặt | Chưa gửi, đang xác định kết quả, bị từ chối hay đã chấp nhận? | Trình duyệt hết chờ không chứng minh thất bại |

Một kết quả nghiệm thu tốt chỉ rõ từng trục thay vì ghi chung “dòng lỗi”. Chẳng hạn: dòng C vẫn tồn tại, khách đang yêu cầu chọn, chào bán còn hoạt động, lượng cần là 2 nhưng khả dụng tại nguồn phục vụ là 0, chưa có giữ hàng. Dòng D cũng không mua được nhưng nguyên nhân là chào bán đã dừng, dù nguồn vật lý còn 5 chiếc. Hai dòng phải cho kết quả nghiệp vụ khác nhau.

### 2.2. Ba trạng thái chính của bài

**Hợp lệ để đề nghị mua** nghĩa là cấu hình, chào bán và những điều kiện kiểm tra hiện tại đều phù hợp, lượng hiện thấy đủ. Đây vẫn là kết quả kiểm tra tại một mốc, chưa phải bảo đảm còn hàng khi chấp nhận đơn.

**Hết hàng** nghĩa là chào bán còn hoạt động nhưng nguồn phục vụ không đủ lượng có thể hứa bán cho yêu cầu. Cần phân biệt hết hoàn toàn với chỉ đủ một phần. Với yêu cầu 2 chiếc và khả dụng 1, không được ghi rằng yêu cầu đã đáp ứng đủ chỉ vì có số dương.

**Ngừng bán** nghĩa là chào bán tương ứng không nhận giao dịch mới ở phạm vi xét. Lý do có thể là kết thúc đợt bán hoặc nhà bán dừng chào bán. Khả dụng kho không biến nó thành hàng được bán. Nếu một nhà bán khác vẫn bán cùng SKU, đó là lựa chọn mua khác cần khách đồng ý, không phải cách tự sửa dòng cũ.

Các thông báo như “tạm hết”, “không giao đến khu vực này” và “đã ngừng bán” không được dùng thay nhau. Người học cần nghiệm thu mã lý do và hành động được phép, không chỉ một câu chữ chung.

## 3. Bộ dữ kiện cố định cho ca chính

### 3.1. Môi trường thương mại giả lập

Dùng một nhà bán, một địa chỉ nhận và một nguồn hàng phục vụ địa chỉ đó. Tất cả giá trong đề là số tiền đồng Việt Nam đã tính theo cùng một quy ước bán; không có thuế hoặc phụ phí nào phải cộng thêm ngoài phí giao nêu rõ. Không dùng điểm, số dư hay quà tặng trong ca chính để tập trung vào tập mua và quyền dùng mã.

Thời điểm bắt đầu là 09:00 ngày 10/05/2027, múi giờ UTC+7. Tài khoản KH-11 có giỏ G-11 phiên bản v10. Dữ kiện được giữ cố định giữa các lần chạy ca độc lập; nếu cần tạo biến thể thì khởi tạo lại, không dùng phần tiền hoặc tồn còn lại của ca khác.

| Dòng | Hàng và cấu hình đã lưu | Lượng lưu | Yêu cầu chọn ở v10 | Đơn giá hiện tại | Chào bán | Khả dụng tại nguồn phục vụ |
|---|---|---:|---|---:|---|---:|
| L-A | A: bình nước đen 750 ml, đơn vị chiếc | 2 | Có | 300.000đ | Đang bán | 4 |
| L-B | B: túi giữ nhiệt xanh, đơn vị chiếc | 1 | Có | 400.000đ | Đang bán | 1 |
| L-C | C: cáp dài 1 m, đơn vị chiếc | 2 | Có | 100.000đ | Đang bán | 0 |
| L-D | D: đầu chuyển trắng, đơn vị chiếc | 1 | Có | 250.000đ | Ngừng bán từ 08:55 | 5 vật lý, không nhận bán mới |
| L-E | E: sổ bìa cứng, đơn vị quyển | 1 | Không | 150.000đ | Đang bán | 3 |

Lượng khả dụng của A/B/C/E đã trừ các cam kết khác và những giới hạn cần thiết của nguồn trong đề. D không có “khả dụng để mua mới là 5”; số 5 chỉ dùng để chứng minh còn vật lý không vượt quyền ngừng bán. Mỗi dòng có định danh ổn định. Hai chiếc A được theo dõi thành A-1 và A-2 khi cần đối chiếu hoàn từng đơn vị, không phải hai sản phẩm khác nhau.

### 3.2. Chính sách mua và tính tiền dùng để nghiệm thu

1. Cho phép khách đặt một phần giỏ bằng thao tác chọn hoặc bỏ chọn rõ ràng. Không tự xóa hoặc tự bỏ chọn C/D rồi chấp nhận đơn mà khách không biết.
2. Khi tập được khách yêu cầu chọn còn dòng không hợp lệ, nút xác nhận chưa tạo được đơn. Màn hình phải chỉ ra nguyên nhân theo từng dòng và cách tiếp tục phù hợp.
3. Có thể trình bày tạm tính cho nhóm hàng đủ điều kiện, nhưng phải ghi rõ đó chưa phải báo giá đủ điều kiện đặt cho toàn bộ lựa chọn hiện tại. Không đánh tráo tổng của tập hợp lệ thành tổng của tập khách đang chọn.
4. Mã M100 giảm cố định 100.000đ khi **tiền hàng trước mã của các dòng được chọn và hợp lệ** đạt ít nhất 900.000đ. Chỉ A/B/E thuộc tập nhận giảm; C/D không góp ngưỡng và không nhận giảm trong lượt bị chặn. Một đơn dùng tối đa một lần M100.
5. M100 không giảm phí giao. Phí giao của đơn được chấp nhận trong ca chính là 30.000đ. Không thu phí cho các dòng chỉ lưu lại giỏ.
6. Chia giảm theo tỷ trọng tiền hàng trước mã của từng dòng nhận giảm; xuống từng đơn vị để dùng về sau. Nếu có phần dư đồng, chốt quy tắc ổn định theo định danh đơn vị, không theo thứ tự hiển thị.
7. Chỉ giữ hàng khi chấp nhận đặt theo bản đã được khách đồng ý. Phải đủ **toàn bộ tập được chọn trong lượt này**; không tự nhận riêng A nếu B bị mất trong lúc chấp nhận.
8. Khi chưa thu đủ tiền, cửa sổ chờ thu và giữ của đơn là 15 phút kể từ chấp nhận. Nếu thu đủ trước hạn, giữ chuyển sang phục vụ đơn đã thu; đồng hồ chờ thu cũ không được giải phóng hàng của đơn đó.
9. Ca trả B do lỗi bên bán bảo lưu giá đã chốt của hàng khách giữ, không tính lại M100 theo giỏ hiện tại; phí giao 30.000đ không hoàn trong giả định học tập này. Hàng nhận trả vào khu kiểm tra trước, không lập tức tăng khả dụng bán.

Các chính sách này là dữ kiện của bài, không phải chuẩn chung bắt buộc cho mọi sàn. Nếu sản phẩm thực tế chấp nhận bỏ tự động dòng lỗi hoặc tách đơn thành công từng phần, phải viết bộ tiêu chí khác và có sự đồng ý phù hợp. Không trộn hai chính sách trong một kết quả kỳ vọng.

## 4. Chuẩn bị dữ liệu và bằng chứng để một kết quả có thể kiểm chứng lại

### 4.1. Hồ sơ trước thao tác

Trước mỗi ca, người kiểm thử cần có một ảnh chụp dữ kiện nghiệp vụ gồm: mã giỏ và phiên bản; định danh người mua; nhà bán, biến thể và đơn vị của mỗi dòng; lượng lưu và lượng được yêu cầu chọn; hiệu lực chào bán; nguồn phục vụ; khả dụng tại mốc kiểm tra; giá và phiên bản chương trình; các giữ hàng liên quan nếu có.

Ảnh chụp ở đây là tập thông tin để đối chiếu, không nhất thiết là ảnh màn hình. Ảnh màn hình giúp xác minh điều khách nhìn thấy, nhưng không đủ chứng minh một lần bấm đã giữ A hai lần hay giữ B của giao dịch khác. Cần thêm đầu ra được phép xem của đơn, giữ hàng và sổ tiền. Chỉ dùng dữ liệu thử và mức thông tin cần thiết; không lấy hồ sơ khách thật để tạo bằng chứng cho bài.

### 4.2. Mẫu ghi nhận một bước kiểm thử

| Trường | Cần ghi gì | Vì sao không thể bỏ |
|---|---|---|
| Mã ca và điểm khởi tạo | Ví dụ MIX-05, bắt đầu lại G-11 v10 | Không cộng kết quả ca trước vào ca độc lập |
| Thao tác có ý nghĩa | Bỏ chọn L-C và L-D, không phải xóa | Phân biệt ý định còn lưu với lựa chọn mua |
| Đầu vào khách đồng ý | Phiên bản và tập A:2/B:1 | Chặn dùng nhầm tab hoặc báo giá cũ |
| Đầu ra theo dòng | Trạng thái, lý do, giá, giảm, lượng giữ | Tổng đúng có thể che sai một dòng |
| Tổng và khoản thu | Hàng, giảm, phí, phải thu, thực thu | Không đồng nhất nghĩa vụ với tiền đã nhận |
| Danh tính giao dịch | Ý định đặt, đơn, khoản thu hoặc hoàn | Gửi lại phải trỏ đúng kết quả cũ |
| Phần giỏ còn lại | C/D/E còn ở đâu và được chọn thế nào | Không làm mất ý định không tham gia đơn |

Kết quả “PASS, đặt được” không đủ. Kết quả tối thiểu là “một O-11 chứa A:2/B:1, M100 phân bổ 60.000/40.000, thu 930.000đ; chỉ một giữ A:2/B:1; C/D/E không nằm trong đơn và vẫn còn ở giỏ theo trạng thái đã xác định”.

### 4.3. Không lấy giao diện làm nguồn duy nhất cho số liệu

Có thể nút đặt bị vô hiệu hóa nhưng một đường thao tác khác vẫn tạo đơn từ bản cũ. Cũng có thể giao diện báo lỗi nhưng đơn đã được chấp nhận, chỉ phản hồi đến chậm. Vì vậy cần thử cả kết quả tại mốc chấp nhận và cách màn hình thể hiện kết quả đó.

Không cần đưa chi tiết kỹ thuật khóa hoặc cách triển khai kho vào tiêu chí nghiệp vụ. Điều cần chứng minh là không có cam kết vượt khả dụng, không có đơn hoặc khoản thu/hoàn lặp cho cùng ý định và không có chuyển cấu hình ngầm.

## 5. Nghiệm thu lần mở giỏ: thấy đầy đủ nhưng không được hiểu sai quyền mua

### 5.1. Đầu ra đúng của G-11 v10

L-A và L-B hiển thị đúng cấu hình, lượng, giá hiện hành cùng khả năng đề nghị mua. L-C hiển thị lượng đã lưu là 2 và lý do không đáp ứng là hết hàng tại nguồn phục vụ. L-D hiển thị hàng đã ngừng bán; không đưa ra nút tăng lượng hoặc hứa nhập lại nếu chính sách không có thông tin ấy. L-E vẫn chưa được chọn.

C/D không biến mất chỉ vì không mua được. Khách phải nhìn thấy vì sao giỏ không thể xác nhận với lựa chọn hiện tại và có thể bỏ chọn, xóa hoặc lưu lại theo những hành động được hỗ trợ. Nếu dòng ngừng bán chỉ còn dữ liệu lịch sử, hệ thống phải tránh biến dữ liệu ấy thành giá bán đang được chấp nhận.

Tập yêu cầu chọn ở v10 gồm A:2/B:1/C:2/D:1. Tập đủ điều kiện hiện tại chỉ gồm A:2/B:1. Hai tập không bằng nhau, nên **không có báo giá có thể xác nhận cho toàn bộ lựa chọn v10**. Có thể hiển thị tạm tính hàng hợp lệ là 1.000.000đ, nhưng phải tách nó khỏi kết quả “sẵn sàng đặt”.

### 5.2. Những con số không được thu ở bước này

Nếu cộng cả C và D theo dữ kiện lưu, tổng hàng là 1.450.000đ. Con số ấy có thể hữu ích để giải thích chênh lệch lịch sử nếu được gắn nhãn, nhưng không được dùng làm nền mã hoặc số phải trả của đơn hiện tại.

Nếu cộng cả E chưa chọn, tổng hàng lưu là 1.600.000đ. Đây càng không phải tập mua. Hệ thống không được đưa E vào để giúp khách đạt ngưỡng hoặc phân bớt giảm mà khách không chọn.

Không có giữ hàng nào phát sinh chỉ vì khách mở trang hoặc thấy B “còn 1”. Người kiểm thử đối chiếu khả dụng B vẫn là 1 trước khi có hành động chấp nhận, trừ khi có giao dịch khác của bộ dữ kiện biến thể đã được khai báo.

### 5.3. Phân biệt không mua được và không được phép sửa

Một dòng C hết hàng có thể vẫn cho khách sửa lượng lưu để mua sau, nhưng không được coi sửa từ 2 xuống 1 là đủ điều kiện khi khả dụng là 0. Dòng D có thể cho xóa hoặc xem thông tin cũ, nhưng không cho chốt mua mới. Khách bỏ chọn C/D phải được tiếp tục với A/B, không bị ép xóa mọi dấu vết của hai món.

Nếu giao diện chỉ hiện một lỗi ở đầu giỏ, phải có liên kết hoặc chỉ dấu đủ để người mua tìm đúng dòng bị chặn. Nghiệm thu không yêu cầu một màu cụ thể, nhưng yêu cầu người mua nhận diện được từng lý do và không bị dẫn đến thao tác làm mất lựa chọn ngoài ý muốn.

## 6. Bỏ chọn dòng lỗi, tính lại tập mua và chấp nhận đơn đúng một lần

### 6.1. Từ v10 sang v11 bằng sự lựa chọn của khách

Khách bỏ chọn L-C và L-D. G-11 chuyển sang v11, tập đề nghị mua chỉ còn A:2/B:1. C:2 và D:1 vẫn được lưu, cả hai không được chọn; E:1 vẫn không được chọn như trước. Thao tác này không phải hủy đơn vì chưa có đơn nào được chấp nhận.

Báo giá Q11 của v11 có hiệu lực 120 giây trong bộ đề. Hiệu lực báo giá không phải thời gian giữ B; trước chấp nhận vẫn chưa có giữ hàng. Nếu giá hoặc điều kiện đã thay đổi trước mốc chấp nhận, phải xử lý theo chính sách tái kiểm tra và sự đồng ý mới, không dựa vào câu “Q11 còn thời hạn” để hứa hàng đã giữ.

| Dòng mua | Tiền trước mã | Phần M100 | Tiền hàng sau mã | Theo đơn vị |
|---|---:|---:|---:|---|
| A × 2 | 600.000đ | 60.000đ | 540.000đ | A-1 và A-2 mỗi chiếc 270.000đ |
| B × 1 | 400.000đ | 40.000đ | 360.000đ | B-1 là 360.000đ |
| Tổng hàng | 1.000.000đ | 100.000đ | 900.000đ | Tổng các đơn vị khớp dòng |

Phí giao là 30.000đ, không nhận M100. Số phải thu là **930.000đ**. C/D/E không góp nền tiền, không nhận giảm và không chịu phí riêng trong đơn này.

### 6.2. Bỏ chọn B là một ca thay thế, không phải bước tiếp sau đơn thành công

Khởi tạo lại G-11 v11, rồi bỏ chọn B trước khi đặt. Chỉ A:2 còn trong tập mua, nền là 600.000đ nên M100 không đủ ngưỡng. Tiền hàng A trở lại 600.000đ, cộng phí 30.000đ thành **630.000đ**. Không được giữ giảm 60.000đ của Q11 vì đó là phần của một quyền mã thuộc tập A+B, không phải giảm độc lập của A.

Nếu chọn thêm E thay vì B, nền A+E là 750.000đ, vẫn không đạt 900.000đ; tổng là 780.000đ. Cáp hết hàng và đầu chuyển ngừng bán không được dùng bù nền còn thiếu. Đây là cách bắt lỗi hệ thống lấy “tổng hàng có trong giỏ” thay “tổng hàng thực sự được chọn và hợp lệ”.

### 6.3. Kết quả chấp nhận ca chính

Quay về đầu ca chính với Q11 hợp lệ. Lúc 09:02:00, khách đồng ý Q11 và gửi ý định đặt I11. Chấp nhận thành công tạo một đơn O-11 chứa A:2/B:1 và một bộ giữ R11 cho A:2/B:1. Hạn chờ thu ban đầu là 09:17:00.

| Đối tượng | Trước chấp nhận | Ngay sau chấp nhận |
|---|---|---|
| Khả dụng A | 4 | 2, do R11 giữ 2 |
| Khả dụng B | 1 | 0, do R11 giữ 1 |
| C và D | Không tham gia tập đặt | Không có giữ, không có dòng mới trong O-11 |
| Mã M100 của O-11 | Được kiểm tra trên Q11 | Đã gắn đúng một lần với phân bổ 60.000/40.000 |
| Nghĩa vụ tiền | Q11 đề nghị 930.000đ | O-11 chốt 930.000đ, thực thu vẫn 0đ |
| Giỏ còn lại | Có năm dòng | A/B được đánh dấu đã chuyển đúng lượng sang O-11; giỏ đang mở chỉ còn ý định C/D/E |

Trong chính sách bài này, phần A/B đã chuyển được rút khỏi phần giỏ có thể đặt mới, nhưng lịch sử liên kết vẫn được giữ để giải thích. Không được rút C/D/E hoặc đánh dấu chúng đã mua. Gửi lại I11 không được lấy phần còn lại của giỏ làm một đơn mới.

## 7. Biến đổi hàng theo thời gian: nhập lại, dừng bán và thay thế phải có phạm vi

### 7.1. C nhập lại không tự biến thành hàng khách đã đồng ý mua

Giả sử sau khi O-11 được chấp nhận, C có thêm 2 chiếc khả dụng. Dòng C trong phần giỏ còn lại chuyển từ hết hàng sang có thể đề nghị mua, nhưng vẫn không được chọn vì khách đã bỏ chọn ở v11. Muốn đặt C cần một lượt chọn và kiểm tra hiện tại mới, không thêm vào O-11 đã thu hoặc đang chờ thu.

Nếu C trước đó chỉ lưu giá 100.000đ nhưng giá mới là 110.000đ, phải thể hiện giá hiện tại và chênh lệch phù hợp; không tự bán theo 100.000đ cũng không tự thu 220.000đ. Lượng lưu 2 có thể được giữ như ý định, còn khả năng mua 2 là kết quả phải kiểm tra lại.

### 7.2. Hết một phần phải chỉ rõ lượng chưa đáp ứng

Biến thể độc lập: C được nhập 1 chiếc, khách chọn C:2. Với chính sách đủ toàn bộ tập chọn, yêu cầu C:2 chưa hợp lệ. Hệ thống có thể đề xuất giảm còn 1 nhưng phải chờ khách đồng ý. Không tự sửa lượng lưu từ 2 thành 1 rồi đặt, và không hứa giao sau chiếc còn thiếu nếu không có chính sách đặt trước.

Sau khi khách đồng ý C:1, tạo một phiên bản mới và tính lại nền mã theo tập mới. Nhận một phần tồn kho không đồng nghĩa chia một dòng được nhận một phần một cách ngầm định.

### 7.3. D còn vật lý nhưng chào bán ngừng hiệu lực

D bị dừng từ 08:55 trong bộ đề. Dù có 5 chiếc vật lý, bước chấp nhận giao dịch mới phải từ chối D theo lý do ngừng bán. Nếu cập nhật danh mục cho D trở lại đang bán, cần kiểm tra lại giá, cấu hình, nguồn phục vụ và hiệu lực ở mốc mới; không tự tái chọn D cho khách.

Cùng mã D do nhà bán khác cung cấp không thay thế D cũ tự động. Thay thế có thể đổi giá, phí giao, quyền mã và bên phải thực hiện nghĩa vụ. Chỉ khi khách đồng ý lựa chọn mới mới hình thành dòng mua mới hoặc thay đổi được truy vết.

### 7.4. Ngừng bán sau khi đã chấp nhận không viết lại lịch sử đơn

Biến thể độc lập: B vẫn đang bán khi O-11 được chấp nhận, sau đó chỉ dừng nhận bán mới lúc 09:04. Sự kiện ấy không tự xóa B khỏi O-11, không tự giải phóng R11 và không làm tiền 930.000đ đổi thành 630.000đ. Nếu nhà bán không thể thực hiện nghĩa vụ đã chấp nhận, cần luồng giải quyết đơn với căn cứ và kết quả tiền rõ ràng.

Bài không dùng kết quả này để xử lý trường hợp hàng bị thu hồi vì an toàn. Chỉ nghiệm thu rằng cờ chào bán cho giao dịch mới không được dùng tùy tiện như quyền sửa đơn lịch sử.

## 8. Hàng cuối, yêu cầu lặp và kết quả chưa biết

### 8.1. Hai khách cùng thấy B còn một

Khởi tạo lại dữ kiện trước chấp nhận. KH-11 xem Q11, trong khi KH-22 cũng thấy B còn một. Cả hai hình chụp trước đó có thể đúng tại thời điểm đọc. Điều phải nghiệm thu là mốc nhận cam kết: tổng giữ mới đối với B không vượt 1.

Nếu KH-22 được chấp nhận trước, I11 không được chấp nhận đầy đủ A:2/B:1. Hệ thống báo thiếu B và giữ nguyên ý định của KH-11 để họ quyết định. Với chính sách toàn bộ tập chọn, không có O-11 chỉ chứa A tự sinh và không có thu 930.000đ cho một đơn thiếu B.

Nếu quá trình xử lý đã tạm chiếm A trước khi biết thiếu B, kết quả cuối phải giải phóng phần tạm không còn căn cứ; không để A bị treo vô thời hạn. Dữ liệu kiểm thử kiểm chứng trạng thái cuối của cả A và B, không chỉ thông báo B hết hàng.

### 8.2. Gửi lại cùng ý định đặt

Ca chính chấp nhận I11 thành O-11 nhưng trình duyệt mất phản hồi. Khách bấm lại. Cùng I11, cùng nội dung đã chuẩn hóa phải trả lại kết quả O-11 hoặc trạng thái đang xác định của chính I11. Không giữ thêm A:2/B:1, không dùng thêm lượt M100 và không tạo O-12.

Nếu cùng I11 nhưng đổi lượng A từ 2 thành 3 hoặc đổi tập chọn, phải trả xung đột hoặc yêu cầu xác nhận ý định mới theo quy tắc đã nêu. Không vừa coi là gửi lại để bỏ qua kiểm tra vừa coi là sửa hợp lệ để lấy thêm hàng.

Một mã yêu cầu mới không nhất thiết chứng minh khách muốn một giao dịch mua thứ hai. Tiêu chí phải gắn sự đồng ý, tập mua và kết quả đã biết với cùng ý định mua. Với hành vi mua thêm thật sự, giao diện cần tạo lượt mua mới có dữ kiện và kiểm tra mới, không lấy việc bấm đúp làm căn cứ.

### 8.3. Kết quả chưa biết không phải thất bại đã xác nhận

Nếu chưa biết I11 đã được chấp nhận chưa, màn hình phải cho trạng thái chờ xác định và đường tra cứu kết quả của I11. Không được tự giải phóng giữ đã thuộc O-11 chỉ vì khách đóng trang. Cũng không yêu cầu khách thanh toán cho đơn mới trong khi kết quả đơn trước chưa được giải quyết.

Bằng chứng nghiệm thu cần xác nhận: số đơn theo ý định, lượng giữ thực tế và danh tính khoản thu. Một thông báo thất bại ở trình duyệt không đủ để kết luận “không có đơn” hoặc “không giữ hàng”.

## 9. Theo tiếp đến thu tiền, trả một phần và tiền đến muộn để bắt lỗi của giỏ

### 9.1. Ca chính thu đủ và hoàn B

O-11 được chấp nhận 09:02:00, thu đủ 930.000đ lúc 09:03:00. Giữ R11 chuyển sang phục vụ đơn đã thu, không còn là giữ chờ thu sẽ hết lúc 09:17. Sau đó cửa hàng giao A:2/B:1 và kết thúc lượng giữ tương ứng bằng việc thực hiện giao, không phải giải phóng thành hàng vẫn còn trong kho.

Khách nhận hàng rồi trả B-1 do lỗi bên bán. Theo chính sách của đề, tiền hàng B-1 đã chốt là 360.000đ, không phải giá trước mã 400.000đ. A-1/A-2 vẫn giữ giá ròng 270.000đ mỗi chiếc; phí 30.000đ không hoàn.

| Mốc đối soát | Thực thu lũy kế | Hoàn thành công | Hoàn đang xử lý | Tiền ròng đã nhận |
|---|---:|---:|---:|---:|
| Sau thu đủ | 930.000đ | 0đ | 0đ | 930.000đ |
| Duyệt trả B, gửi RF-B11 | 930.000đ | 0đ | 360.000đ | 930.000đ, nhưng có nghĩa vụ hoàn 360.000đ |
| RF-B11 thành công | 930.000đ | 360.000đ | 0đ | 570.000đ |
| Cùng kết quả RF-B11 tới lần hai | 930.000đ | 360.000đ | 0đ | Vẫn 570.000đ |

570.000đ = hai A còn giữ 540.000đ + phí giao 30.000đ. Trong lúc RF-B11 đang xử lý, phần 360.000đ đã chiếm quyền hoàn của B-1. Hồ sơ thứ hai không được tiếp tục cấp một khoản 360.000đ khác cho cùng đơn vị.

B-1 nhận về khu kiểm tra. Không tăng khả dụng B thêm 1 chỉ vì đã duyệt trả hoặc đã hoàn tiền; quyết định hàng có thể bán lại là một sự kiện riêng. Việc C đang nhập lại hoặc D được mở bán lại trên giỏ không thay đổi giá trị hoàn của B-1.

### 9.2. Nhánh độc lập: hết giữ trước thu, rồi nhận tiền muộn

Khởi tạo lại O-11 được chấp nhận 09:02:00 nhưng chưa thu. Đến 09:17:00, hệ thống xác nhận chưa thu và không còn kết quả thu chưa rõ cần chờ; hết hạn theo chính sách, giải phóng A:2/B:1. Sau đó B cuối được cam kết cho KH-22.

Lúc 09:18:00, một khoản thu 930.000đ của O-11 thực sự thành công và được ghi nhận muộn. Giả định nhánh này không tiếp tục đơn khi thiếu B và không có chấp thuận phương án mới. Kết quả đúng là ghi nhận khoản thực thu, mở nghĩa vụ hoàn **toàn bộ 930.000đ** và không lấy lại B của KH-22.

Không dùng số hoàn B 360.000đ của ca chính cho nhánh này. Hai nhánh có căn cứ khác nhau: một bên đã giao đủ rồi trả một món; bên kia không tiếp tục thực hiện đơn đã hết giữ. Không cộng khoản thu hoặc hoàn của hai nhánh vào cùng một lịch sử.

Cùng thông báo của một khoản thu đến hai lần chỉ được ghi một lần. Nếu khách thực sự trả hai giao dịch tiền khác nhau, đó là hai khoản thực nhận phải đối soát riêng, không được xóa một khoản bằng cách gọi tất cả là “trùng thông báo”.

### 9.3. Nhánh COD độc lập

Nếu cùng tập A/B được đặt theo COD và chưa thu tiền, việc bỏ B trước giao không tạo tiền hoàn 360.000đ. Cần xác định chính sách thay đổi đơn và số phải thu mới. Nếu chính sách yêu cầu xét lại ngưỡng khi khách chủ động hủy B trước giao, A mất M100, nghĩa vụ còn 630.000đ; không ghi đã hoàn tiền khi thực thu là 0đ.

Đây là kiểm thử phân biệt số tiền nghĩa vụ giảm với số tiền phải hoàn. Không áp kết quả COD này cho ca trả B đã giao do lỗi bên bán ở mục 9.1.

## 10. Luồng quyết định và dữ liệu đầu ra cần bàn giao

### 10.1. Sơ đồ nghiệm thu tập mua hỗn hợp

```mermaid
flowchart TD
    A["Mở giỏ và nhận diện phiên bản hiện tại"] --> B["Giữ ý định từng dòng, đọc chào bán và nguồn phục vụ"]
    B --> C{"Đang tra cứu lại một ý định đặt đã gửi?"}
    C -->|"Có"| D["Trả đơn hoặc trạng thái của đúng ý định, không đặt mới"]
    C -->|"Không"| E["Xác định tập khách yêu cầu chọn"]
    E --> F{"Có dòng chọn bị hết lượng hoặc ngừng bán?"}
    F -->|"Có"| G["Nêu lý do theo dòng, chưa chấp nhận đơn"]
    G --> H["Khách bỏ chọn hoặc đổi lượng có xác nhận"]
    H --> E
    F -->|"Không"| I["Tính giá, mã và phí theo đúng tập mua"]
    I --> J["Khách đồng ý bản tiền và lượng hiện hành"]
    J --> K{"Tái kiểm tra và đủ giữ toàn bộ tập?"}
    K -->|"Không"| L["Không nhận một phần ngầm; xử lý giữ tạm và báo thay đổi"]
    K -->|"Có"| M["Một đơn, một bộ giữ; lưu phân bổ và phần giỏ còn lại"]
    M --> N["Đối chiếu thu, giao và quyền hoàn bằng bản đã chốt"]
```

Sơ đồ không coi nhập lại hàng là lệnh tự chọn, không cho nhánh ngừng bán đi thẳng đến đặt và không đưa gửi lại qua thao tác tạo cam kết mới. Nếu nghiệp vụ thực tế có xác nhận từng phần, cần nhánh riêng với tập và tiền được khách đồng ý, không sửa nghĩa của nhánh “đủ toàn bộ tập”.

### 10.2. Bộ dữ liệu để giải thích một quyết định

| Nhóm dữ liệu | Nội dung cần giữ ở mức nghiệp vụ | Câu hỏi đối soát |
|---|---|---|
| Giỏ và lựa chọn | Mã giỏ, phiên bản, dòng, lượng lưu, lượng chọn, phần chuyển sang đơn | Có mua nhầm C/D/E hoặc mất ý định mua sau không? |
| Quyền bán | Chào bán, nhà bán/cấu hình/đơn vị, phạm vi và hiệu lực kiểm tra | Vì sao D không bán dù còn vật lý? |
| Khả năng đáp ứng | Nguồn phục vụ, lượng yêu cầu, khả dụng đọc, kết quả giữ và lý do thiếu | B cuối thuộc giao dịch nào? |
| Tiền | Tiền trước mã, tập góp ngưỡng, tập nhận giảm, phân bổ đến đơn vị, phí | Vì sao B hoàn 360.000đ? |
| Sự đồng ý | Báo giá, phiên bản, tập mua và điều kiện được chấp thuận | Khách có chấp nhận bỏ món hoặc giá mới không? |
| Chấp nhận | Ý định đặt, kết quả, đơn, lượng đã chuyển và hạn chờ thu | Bấm lại có sinh đơn mới không? |
| Sau chấp nhận | Khoản thực thu, hồ sơ trả, khoản hoàn chờ/thành công, trạng thái nhận hàng | Đang hoàn có bị cấp thêm quyền không? |

Không cần lộ mã kho nội bộ hoặc lịch sử nhạy cảm của khách khác ra màn hình người mua. Khách cần thông tin đủ để hiểu lựa chọn của mình, số tiền và việc có giữ hàng hay chưa. Vận hành cần sâu hơn theo quyền truy cập, nhưng không dùng sự thiếu thông tin trên giao diện làm bằng chứng rằng dữ liệu nghiệp vụ không cần tồn tại.

### 10.3. Cách kết luận một ca

Với ca có kiểm tra tiền, ghi cả phép đối chiếu tổng và các thành phần. Với ca cạnh tranh, ghi tổng lượng được cam kết cho cả hai yêu cầu. Với ca gửi lại, ghi số kết quả nghiệp vụ duy nhất và danh tính của chúng. Với ca nhập lại, ghi trạng thái lựa chọn trước và sau để chứng minh không tự mua thêm.

Khi một ca thất bại, mô tả sai lệch có thể quan sát: “L-D ngừng bán vẫn nằm trong O-11 với số 250.000đ” hữu ích hơn “xử lý lỗi giỏ chưa tốt”. Không kết luận có lỗi phân bổ chỉ vì tổng tăng khi bỏ món; trước hết kiểm tra việc mất ngưỡng mã có đúng chính sách hay không.

## 11. Ma trận 24 tiêu chí nghiệm thu cho bộ dữ kiện

Mỗi dòng dưới đây là một ca độc lập nếu không ghi rõ nối tiếp. Với ca sau chấp nhận hoặc sau trả, khởi tạo đúng lịch sử được nêu, không lấy kết quả của một ca thất bại khác làm nền.

| Mã | Given: dữ kiện trước thao tác | When: hành động hoặc sự kiện | Then: đầu ra quan sát được |
|---|---|---|---|
| MIX-01 | G-11 v10 đúng bộ đề | Mở giỏ | Thấy đủ A/B/C/D/E, đúng cấu hình, lượng lưu và trạng thái chọn; C hết hàng, D ngừng bán, E chưa chọn |
| MIX-02 | D vật lý còn 5, chào bán đã dừng từ 08:55 | Thử chọn và xác nhận D | Không nhận bán mới D; lý do ngừng bán không bị thay bằng “còn 5” |
| MIX-03 | C yêu cầu 2, khả dụng 0 | Giảm lượng lưu còn 1 rồi thử đặt | Vẫn không đáp ứng; không tự giữ hoặc nhận trả tiền cho C |
| MIX-04 | v10 còn chọn C/D | Bấm xác nhận theo lựa chọn đó | Không có đơn được chấp nhận; chỉ rõ hai lý do, không tự nhận A/B ngầm |
| MIX-05 | v10 đủ năm dòng | Khách bỏ chọn C và D | v11 giữ C:2/D:1/E:1 ở phần lưu; tập mua A:2/B:1; tổng phải thu 930.000đ |
| MIX-06 | v11, M100 đủ điều kiện | Đối chiếu sổ tiền | Giảm A 60.000đ/B 40.000đ; A mỗi chiếc 270.000đ, B 360.000đ; phí 30.000đ không giảm |
| MIX-07 | v11 chưa đặt | Bỏ chọn B | Chỉ A:2, mất M100, tiền phải thu 630.000đ; không giữ phần giảm 60.000đ cũ |
| MIX-08 | Chỉ chọn A:2/E:1; C/D vẫn có trong giỏ | Tính mã và tổng | Nền 750.000đ, không M100, tổng 780.000đ; không lấy C/D hoặc E chưa chọn ở ca khác để bù |
| MIX-09 | C đang bỏ chọn, sau đó có 2 khả dụng | Mở lại phần giỏ còn lưu | C có thể đề nghị mua nhưng vẫn bỏ chọn; không thêm vào O-11 hoặc thu tiền mới |
| MIX-10 | C được chọn lượng 2, khả dụng mới là 1 | Thử chấp nhận | Không tự nhận lượng 1; đề xuất thay lượng cần khách đồng ý và phiên bản mới |
| MIX-11 | D có nhà bán khác vẫn đang bán | Hệ thống tìm lựa chọn thay thế | Không đổi nhà bán/cấu hình ngầm; giá và phí mới chỉ thành đầu vào đặt khi được chấp thuận |
| MIX-12 | Q11 đang hiển thị, chưa có giữ | Khách chỉ xem hoặc tải lại trang | Không giữ B; hiển thị còn một không tạo quyền ưu tiên lấy B |
| MIX-13 | I11 chưa xử lý, đủ A:2/B:1 và đúng Q11 | Chấp nhận 09:02 | Một O-11, một R11 A:2/B:1, hạn chờ thu 09:17; A khả dụng 2/B 0; thực thu 0 |
| MIX-14 | O-11 đã chấp nhận, phản hồi trình duyệt bị mất | Gửi lại cùng I11 và nội dung | Trả O-11 hoặc trạng thái của I11; không thêm đơn, giữ, M100 hay thu mới |
| MIX-15 | I11 đã dùng cho A:2/B:1 | Gửi cùng I11 nhưng đổi A:3 | Xử lý xung đột, không âm thầm sửa cam kết hoặc coi là gửi lại đúng |
| MIX-16 | KH-22 được giữ B cuối trước I11 | KH-11 chấp nhận Q11 cũ | Không nhận O-11 thiếu B theo chính sách toàn bộ tập; không để A bị giữ treo từ lượt thất bại |
| MIX-17 | O-11 thành công | Kiểm tra phần giỏ sau chuyển | Chỉ lượng A/B của O-11 đã chuyển; C/D/E còn lưu đúng trạng thái; gửi lại I11 không đặt phần còn lại |
| MIX-18 | B được nhận hợp lệ trong O-11 lúc 09:02 | Chào bán B dừng nhận mới lúc 09:04 | Không tự xóa B, đổi giá hoặc giải phóng R11 của đơn cũ chỉ vì cờ bán mới |
| MIX-19 | O-11 thu đủ lúc 09:03, đang chuẩn bị giao | Đồng hồ chờ thu cũ tới 09:17 | Không giải phóng hàng của đơn đã thu; giữ phục vụ đơn và lượng xuất/giao được đối chiếu riêng |
| MIX-20 | O-11 đã thu/giao đủ, B-1 được nhận trả hợp lệ | Duyệt RF-B11 | Quyền hoàn 360.000đ, phí không hoàn; A giữ ròng 540.000đ; B vào khu kiểm tra, chưa cộng khả dụng |
| MIX-21 | RF-B11 360.000đ đang xử lý | Khách gửi lại hoặc nhân viên mở hồ sơ khác cùng B-1 | Không cấp thêm 360.000đ; hồ sơ chờ vẫn chiếm quyền hoàn tương ứng |
| MIX-22 | RF-B11 thành công | Cùng thông báo thành công tới hai lần | Tổng hoàn 360.000đ một lần; tiền ròng 570.000đ; không tự cộng B khả dụng theo thông báo tiền |
| MIX-23 | Nhánh hết giữ 09:17 trước thu, B đã thuộc KH-22 | Nhận khoản thực thu muộn 930.000đ và thông báo lặp | Ghi thu một lần, nghĩa vụ hoàn toàn bộ 930.000đ một lần; không hồi sinh giữ hay lấy B của KH-22 |
| MIX-24 | Nhánh COD chưa thu; khách hủy B trước giao theo chính sách xét lại ngưỡng | Chấp nhận thay đổi và tính lại | Nghĩa vụ A còn 630.000đ, thực thu/hoàn đều 0; không áp số hoàn 360.000đ của ca đã giao |

Các ca MIX-20 đến MIX-22 là chuỗi kiểm thử hoàn một phần của ca chính. MIX-23 và MIX-24 là nhánh thay thế, tuyệt đối không cộng tiền của chúng vào chuỗi đó. Với tập dữ kiện khác, cần tính lại toàn bộ kết quả mong đợi thay vì giữ các con số 930.000/360.000 theo thói quen.

## Ví dụ hoàn chỉnh: hồ sơ nghiệm thu MIX-G11 từ giỏ bị chặn đến hoàn B

### Sản phẩm bàn giao và tiêu chuẩn kết thúc

Bộ dữ kiện ở mục 3 là đầu vào cố định của sản phẩm mẫu này. Người kiểm thử bàn giao **hồ sơ MIX-G11**, không chỉ một ảnh chụp báo thành công. Hồ sơ gồm bản lựa chọn G-11 v10/v11, báo giá Q11, kết quả duy nhất của I11, liên kết O-11–R11, sổ phân bổ A-1/A-2/B-1 và đối soát RF-B11. Các mã là định danh nghiệp vụ mẫu, không phải yêu cầu áp dụng tên trường của một nhà cung cấp.

Quyết định nghiệm thu được ghi rõ: v10 bị chặn do C thiếu lượng và D ngừng bán; khách tự bỏ chọn C/D để hình thành v11; chỉ nhận A:2/B:1 nếu toàn bộ điều kiện và lượng còn hợp lệ tại chấp nhận. M100 chốt 100.000đ trên nền 1.000.000đ, chia A 60.000đ/B 40.000đ; đơn thu 930.000đ. Đầu ra sau trả B do lỗi bên bán là hoàn đúng 360.000đ và giữ ròng 570.000đ, không xóa ý định C/D/E.

Để đóng hồ sơ, mỗi dòng cần có **kết quả mong đợi, kết quả quan sát, bằng chứng và phán quyết**. Trong sản phẩm mẫu dưới đây, cột kết quả là chuẩn đối chiếu để người học điền bằng chứng khi chạy hệ thống. Đây không phải tuyên bố đã thực hiện kiểm thử trên một nền tảng thật. Nếu không đọc được bằng chứng lượng giữ hoặc khoản thu, ghi “chưa đủ bằng chứng”, không tự đánh PASS theo ảnh màn hình.

| Thành phần hồ sơ | Nội dung đầu ra phải đủ | Điều kiện không được chấp nhận |
|---|---|---|
| Bản lựa chọn | v10: A/B/C/D yêu cầu chọn; v11: chỉ A:2/B:1, có thao tác bỏ chọn C/D | Tự lọc C/D nhưng ghi khách đã đồng ý v11 |
| Bảng lý do dòng | C yêu cầu 2/khả dụng 0; D ngừng bán dù vật lý 5; E còn 3 nhưng chưa chọn | Một nhãn “lỗi” chung không chỉ được dòng và hành động tiếp tục |
| Báo giá và phân bổ | Q11 gắn v11; A-1/A-2 mỗi chiếc 270.000đ, B-1 360.000đ; phí 30.000đ | Chỉ lưu tổng 930.000đ, không truy được quyền hoàn |
| Kết quả chấp nhận | I11 gắn đúng một O-11 và R11 A:2/B:1, mốc chấp nhận 09:02 và hạn chờ thu 09:17 | Gửi lại sinh đơn mới hoặc chỉ giữ A nhưng vẫn báo thành công đủ tập |
| Phần giỏ còn lại | C:2/D:1/E:1 còn lưu, đều không chọn; A/B chỉ chuyển đúng lượng | C/D biến mất hoặc tự được thêm vào O-11 sau khi có thể mua lại |
| Đối soát sau giao | Thu 930.000đ; quyền hoàn B-1 360.000đ, trạng thái chờ/thành công phân biệt | Cấp thêm khoản hoàn cho cùng B-1 hoặc hoàn theo giá hiện tại |

### Sổ diễn biến đầu-cuối của ca chính

Sổ này đi tiếp đúng lịch sử thành công của mục 6.3 và 9.1. Tại bước CS01, Q11 được cấp lúc 09:01 nên chấp nhận lúc 09:02 còn trong 120 giây; hiệu lực ấy không được diễn giải thành giữ hàng. Không cộng giữ hay tiền từ các nhánh hàng cuối, COD hoặc thu muộn ở mục khác vào sổ này.

| Bước | Sự kiện và căn cứ | Lựa chọn, đơn và lượng | Sổ tiền hoặc bằng chứng cần đối chiếu |
|---|---|---|---|
| CS00 | 09:00 mở G-11 v10 | C/D vẫn được yêu cầu chọn nhưng không đủ điều kiện; E chưa chọn; chưa có đơn/giữ | Chưa có báo giá được xác nhận cho toàn bộ v10, thực thu 0đ |
| CS01 | 09:01 khách bỏ chọn C/D, cấp Q11 cho v11 | Chỉ đề nghị mua A:2/B:1; C/D/E còn lưu; chưa giữ B | Nền 1.000.000đ, giảm 100.000đ, hàng ròng 900.000đ, phí 30.000đ |
| CS02 | 09:02 khách đồng ý Q11 và I11 được chấp nhận | Một O-11/R11; A giữ 2, B giữ 1; khả dụng A 2/B 0; không giữ C/D/E | Nghĩa vụ 930.000đ, thực thu 0đ; mốc chờ thu 09:17 |
| CS03 | Phản hồi CS02 mất; cùng I11/nội dung được gửi lại | Trả chính O-11 hoặc tiến trình I11; lượng giữ không đổi; không chuyển phần giỏ còn lại | Không khoản thu mới chỉ vì gửi lại; M100 vẫn một lần |
| CS04 | 09:03 khoản thu đủ của O-11 thành công | Giữ chuyển sang phục vụ đơn đã thu; đang chuẩn bị giao đúng A:2/B:1 | Thực thu lũy kế 930.000đ, chưa hoàn |
| CS05 | 09:17 đồng hồ chờ thu ban đầu chạy | Không giải phóng lượng của đơn đã thu; sau đó xuất/giao đủ, kết thúc lượng giữ bằng thực hiện giao | Tiền và bản phân bổ không đổi; không đếm hàng đã xuất như còn vật lý |
| CS06 | Sau giao đủ, hồ sơ R-B11 nhận trả B-1 hợp lệ; gửi RF-B11 | B-1 vào khu kiểm tra, chưa tăng khả dụng; hai A còn khách giữ | Quyền hoàn và hoàn đang xử lý 360.000đ; thành công 0đ; ròng thực nhận vẫn 930.000đ |
| CS07 | Cùng R-B11 được gửi lại lúc RF-B11 chưa rõ kết quả | Một quyền B-1 đang được thực hiện; không cấp hồ sơ hoàn thứ hai | 360.000đ chờ vẫn chiếm quyền; không cộng thêm 360.000đ |
| CS08 | RF-B11 thành công, thông báo đến hai lần | Một lần ghi hoàn; B không tự chuyển từ kiểm tra sang bán được | Hoàn thành công 360.000đ, chờ 0đ; ròng 570.000đ = A 540.000đ + phí 30.000đ |

Lượng và tiền là hai phép đối chiếu độc lập. Từ khả dụng ban đầu A:4/B:1 của ca chính, R11 giữ A:2/B:1 nên khả dụng còn A:2/B:0; không suy số vật lý toàn kho từ riêng cột khả dụng. Khi xuất A:2/B:1, không vừa giảm vật lý vừa “giải phóng” cùng lượng thành khả dụng mới. Sau nhận B-1 vào kiểm tra, B vật lý có thể tăng nhưng chưa được suy ra khả dụng tăng. Sổ tiền cũng không trừ 360.000đ khỏi thực nhận trước khi RF-B11 được xác nhận thành công.

### Vì sao chọn bốn điểm thiết kế này?

1. **Tách ý định được lưu khỏi tập đủ điều kiện:** C/D còn hiện để khách biết lựa chọn cũ, nhưng không góp nền mã hay được lén mua. Cách này bắt được cả lỗi xóa mất dữ liệu và lỗi tự nhận phần hợp lệ.
2. **Gắn báo giá với phiên bản và đơn vị:** tổng 930.000đ chưa đủ; phân bổ 270.000/270.000/360.000 là căn cứ hoàn. Khách đổi tập trước chấp nhận phải có phép tính mới; sau chấp nhận không dùng giỏ hiện tại để viết lại bản tiền.
3. **Lấy mốc chấp nhận làm điểm phân xử lượng:** ảnh B còn một có thể cũ nhưng không có quyền làm tổng cam kết vượt một. Thử cạnh tranh cần đọc kết quả lượng của cả hai ý định, không chỉ thông báo của KH-11.
4. **Theo dõi một kết quả nghiệp vụ qua các lần gửi:** trình duyệt không phản hồi và khoản hoàn đang chờ đều là tình trạng chưa chắc kết quả, không phải quyền làm lại tác động. Định danh I11 và B-1/RF-B11 giúp chứng minh số lần thực hiện thực tế.

### Bộ Given–When–Then và nhánh biên phải có bằng chứng

| Mã | Given | When | Then và bằng chứng đạt |
|---|---|---|---|
| CS-G1 | v10 còn chọn C:2/D:1, C khả dụng 0, D ngừng bán | Xác nhận theo v10 | Không đơn/thu/giữ mới; chỉ đúng hai lý do; A/B không tự thành tập đã đồng ý |
| CS-G2 | v11 chỉ chọn A:2/B:1 và Q11 còn phù hợp | Chấp nhận lúc 09:02 | Một O-11/R11 A:2/B:1, tiền 930.000đ và phân bổ đúng; C/D/E còn lưu |
| CS-G3 | I11 đã chấp nhận nhưng mất phản hồi | Gửi lại I11/nội dung cũ rồi cùng I11 với A:3 | Lần đầu tra về O-11; lần đổi nội dung bị xung đột, không thêm đơn/giữ hoặc sửa lượng đơn cũ |
| CS-G4 | Nhánh thay CS02: KH-22 đã giữ B cuối; I11 kết thúc từ chối | Tra kết quả I11 và mọi giữ tạm A | Không nhận thiếu B ngầm; giữ tạm A của I11 về 0; không lấy B của KH-22 |
| CS-G5 | O-11 đã thu đủ 09:03, chưa hoàn tất giao | Đồng hồ chờ thu cũ tới 09:17 | Không giải phóng giữ phục vụ đơn; căn cứ thu và lượng thực hiện vẫn liên kết O-11 |
| CS-G6 | CS06 đã tạo RF-B11 360.000đ chưa có kết quả | Gửi lại R-B11 hoặc một hồ sơ khác nhắm B-1 | Quyền hoàn B-1 không tăng; khoản chờ vẫn được tính khi xét hạn mức |
| CS-G7 | RF-B11 đang chờ | Cùng xác nhận thành công đến hai lần | Chỉ hoàn 360.000đ; chờ về 0đ, ròng 570.000đ; B-1 chưa tự thành hàng bán được |
| CS-G8 | Nhánh thay CS04: hết giữ hợp lệ trước thu; B đã thuộc KH-22; không tiếp tục đơn | Khoản thu muộn thực nhận 930.000đ tới và thông báo được gửi lại | Ghi một thực thu và một nghĩa vụ hoàn toàn bộ 930.000đ; không hồi sinh giữ; không dùng khoản hoàn B 360.000đ |

CS-G4 và CS-G8 là các nhánh độc lập, không phải sự kiện sau CS08. Bằng chứng nhánh thu muộn phải phân biệt **một giao dịch tiền được báo lặp** với **hai giao dịch tiền thật khác nhau**. Chỉ trường hợp đầu mới loại tác động lặp; trường hợp thứ hai vẫn có hai khoản thực nhận phải đối soát. Khi các bằng chứng chưa khớp, hồ sơ mẫu cho phán quyết chưa đạt hoặc chưa đủ bằng chứng, không hợp thức hóa bằng cách sửa dữ kiện mong đợi.

## Lỗi thường gặp và cách sửa

| Sai lầm | Biểu hiện và hệ quả trong bộ đề | Cách sửa đặc tả hoặc kiểm thử |
|---|---|---|
| Chỉ kiểm tra sản phẩm có hiện hay không | C/D còn hiện nên cho là đạt, dù vẫn chốt được hàng không bán | Nghiệm thu khả năng chọn, nguyên nhân chặn và đầu ra đơn theo dòng |
| Gộp hết hàng với ngừng bán | D còn 5 vật lý nên nút mua bật lại | Tách quyền chào bán khỏi khả năng đáp ứng; kiểm tra cả hai ở mốc chấp nhận |
| Tự xóa dòng lỗi | Khách mất C/D và không hiểu giỏ đã đổi | Giữ ý định hoặc dùng thao tác xóa có căn cứ; hiển thị lý do và cho chọn tiếp rõ ràng |
| Tự bỏ chọn rồi đặt phần còn lại | Khách chọn bốn dòng nhưng chỉ nhận đơn A/B mà không đồng ý | Đặc tả chính sách tập mua; không đánh tráo lựa chọn của khách bằng tập hợp lệ do hệ thống lọc |
| Dùng tổng hàng lưu làm ngưỡng | A+E chưa đủ 900.000đ vẫn có M100 nhờ C/D | Tính nền từ đúng tập chọn hợp lệ; đối chiếu cả tập góp ngưỡng và tập nhận giảm |
| Giữ phần giảm cũ sau bỏ món | Bỏ B nhưng A vẫn còn giảm 60.000đ | Tính lại quyền mã ở giỏ trước chấp nhận; không xem phân bổ cũ là ưu đãi độc lập |
| Đồng nhất “còn 1” với giữ một | Hai khách đều tin đã có B, cả hai được cam kết | Ghi rõ mốc giữ; thử hai lượt cạnh tranh và đối chiếu tổng cam kết không vượt 1 |
| Đủ một phần nhưng tự giảm lượng | C yêu cầu 2, đơn âm thầm chỉ nhận 1 | Có xác nhận lượng mới và bản tiền mới trước nhận cam kết |
| Đổi nhà bán hoặc cấu hình để cứu đơn | D thay bằng sản phẩm tương tự nhưng phí/quyền mã đổi | Xem thay thế là quyết định cần chấp thuận, giữ lịch sử dòng và bên thực hiện |
| Xem hết chờ trình duyệt là không có đơn | Bấm lại sinh hai O-11 hoặc giữ lặp | Gắn tra cứu/gửi lại với ý định đã gửi; trạng thái chưa biết không phải thất bại |
| Hết hạn giỏ giải phóng cả đơn đã thu | Tác vụ 09:17 trả B của O-11 vào khả dụng | Tách đồng hồ giỏ, chờ thu và giữ phục vụ đơn; nghiệm thu theo mốc thực sự đạt |
| Hoàn theo giá hiện tại hoặc giá trước mã | Trả B hoàn 400.000đ hoặc lấy giỏ C/D mới tính lại | Dùng phân bổ lịch sử B 360.000đ và chính sách nguyên nhân trả đã chốt |
| Không tính khoản hoàn đang chờ | Hai hồ sơ cùng được cấp 360.000đ | Đối chiếu quyền đã duyệt/đang thực hiện, không chỉ tổng đã hoàn thành công |
| Dùng một kết quả cho mọi nhánh | Hoàn B 360.000đ khi toàn đơn không thực hiện hoặc ghi hoàn tiền COD chưa thu | Tách lịch sử ca và căn cứ nghĩa vụ; phân biệt giảm phải thu với hoàn thực thu |

Không phải mọi sai lệch đều sửa bằng cách thêm thông báo. Nếu sổ tiền hoặc lượng giữ sai, cần sửa chính quy tắc quyết định và đầu ra giao dịch. Thông báo chỉ giúp khách hiểu một kết quả đúng, không biến cam kết thiếu hàng thành hợp lệ.

## Bài thực hành

### Bài 1. Chọn đúng tập để tiếp tục mua

Khởi tạo lại G-11 v10. C vẫn khả dụng 0, D vẫn ngừng bán; E vẫn còn 3 quyển. Dùng nguyên mã M100 và phí 30.000đ của đề. Xét từng phương án dưới đây độc lập, chưa tạo đơn nào:

1. Khách giữ nguyên lựa chọn v10 rồi bấm đặt. Nêu tập yêu cầu, tập hợp lệ và kết quả phải chặn.
2. Khách bỏ chọn C/D/B, chỉ chọn A:2. Tính tiền hàng, quyền mã, phải thu.
3. Khách bỏ chọn C/D, chọn A:2/B:1/E:1. Tính nền và phân bổ M100 theo dòng, làm tròn đến đồng bằng phần nguyên trước rồi cấp đồng dư cho phần lẻ lớn hơn; nếu hòa thì A trước B trước E. Tính phải thu.
4. Trong phương án 3, C nhập lại 2 chiếc ngay khi khách đang xem báo giá. Có được tự chọn C hoặc tự thêm C vào tập đặt không? Cần làm gì nếu khách thực sự muốn mua C?

<details>
<summary>Tự đối chiếu Bài 1</summary>

1. Tập yêu cầu ở v10 là A:2/B:1/C:2/D:1; E chưa chọn. Tập hiện đủ điều kiện là A:2/B:1. Phải chặn chấp nhận toàn bộ lựa chọn hiện tại, nêu C thiếu lượng và D ngừng bán; không tự thu cho A/B hoặc tự xóa C/D.
2. Nền A là 600.000đ, nhỏ hơn 900.000đ nên M100 không có hiệu lực. Phải thu 600.000 + 30.000 = **630.000đ**. Không giữ giảm 60.000đ của một tập mua khác.
3. Nền A+B+E là 1.150.000đ. Giảm lý tưởng: A 52.173,913…đ, B 34.782,608…đ, E 13.043,478…đ. Phần nguyên tổng 99.998đ; hai đồng dư cấp A rồi B. Kết quả giảm A **52.174đ**, B **34.783đ**, E **13.043đ**, tổng đúng 100.000đ. Hàng ròng A 547.826đ, B 365.217đ, E 136.957đ; hai A mỗi chiếc 273.913đ. Tổng hàng ròng 1.050.000đ, phải thu **1.080.000đ**. Không dùng phần giảm 60.000/40.000 của ca A+B cho ca có thêm E.
4. Không. Nhập lại chỉ thay khả năng đáp ứng, không thay ý định chọn. Nếu muốn mua C, khách chọn mới và hệ thống kiểm tra toàn bộ điều kiện, giá và tập nhận mã cho phiên bản mới; C không thuộc tập nhận giảm trong chính sách đã nêu, nên phải đặc tả rõ việc thêm C tác động gì thay vì tự mở rộng mã.

</details>

### Bài 2. Món cuối, bản cũ và yêu cầu chưa biết kết quả

Khởi tạo lại ca chính A:2/B:1, Q11 phải thu 930.000đ. Xét hai nhánh độc lập:

- Nhánh X: KH-22 được chấp nhận giữ B cuối trước I11. Trong lúc xử lý I11, hệ thống từng tạm chiếm A:2 nhưng chưa nhận cam kết toàn bộ; I11 kết thúc với kết quả từ chối.
- Nhánh Y: I11 đã được chấp nhận thành O-11 với R11, nhưng phản hồi tới trình duyệt bị mất. Khách gửi lại I11, sau đó một tab cũ gửi I11 với A:3/B:1. Chưa có thay đổi đã được đồng ý và chưa có đơn mua thứ hai.

Yêu cầu:

1. Với X, xác định đơn, lượng giữ cuối của I11 và quyền thu tiền. Có được chuyển thành đơn chỉ mua A không?
2. Với Y, nêu kết quả của gửi lại đúng nội dung và gửi cùng I11 nhưng khác nội dung.
3. Nêu ít nhất bốn bằng chứng cần đọc để phân biệt X với Y, thay vì chỉ nhìn thông báo trình duyệt.
4. Viết hai tiêu chí Given–When–Then ngắn chứng minh B không bị bán quá một và cùng ý định không tạo hai đơn.

<details>
<summary>Tự đối chiếu Bài 2</summary>

1. X không có đơn được chấp nhận cho I11 theo chính sách đủ tập. B của KH-22 không bị lấy lại. Giữ tạm A:2 của I11 phải được giải quyết về không còn chiếm lượng khi kết quả từ chối đã xác định; không có quyền thu 930.000đ cho một đơn thành công giả. Đơn chỉ mua A cần khách chọn/đồng ý tập và báo giá mới, không sinh ngầm từ I11.
2. Y gửi lại đúng nội dung trả O-11 hoặc trạng thái của I11, không thêm R11, M100 hoặc đơn. Cùng I11 nhưng A:3 là xung đột nội dung; không áp thêm một chiếc và không thay O-11. Nếu muốn mua thêm thật, cần ý định mới được đồng ý và kiểm tra lượng hiện tại.
3. Bằng chứng gồm: kết quả nghiệp vụ cuối hoặc đang xác định của I11; danh tính/số đơn gắn I11; giữ A/B và chủ sở hữu/hạn tương ứng; tập và lượng khách đã đồng ý; khoản thực thu cùng danh tính giao dịch nếu có; trạng thái phần giỏ đã chuyển. Ít nhất bốn nhóm trong số này cần khớp nhau. Không dùng thông báo “không phản hồi” như bằng chứng không có đơn.
4. Ví dụ: “Given B có 1 khả dụng và KH-22 đã giữ 1, When I11 yêu cầu A:2/B:1, Then I11 không được nhận thêm B và không nhận đơn thiếu B ngầm”. “Given I11 đã có O-11 A:2/B:1, When cùng I11/nội dung được gửi lại, Then vẫn chỉ một O-11 và một bộ giữ cho đúng lượng, không một đơn thứ hai”.

</details>

### Bài 3. Hoàn một món không giống bỏ một món khỏi giỏ

Ca độc lập có đơn O-71 đã chấp nhận và thu đủ. Các dòng mua ban đầu là P:2, mỗi chiếc 250.000đ; Q:1 giá 500.000đ. Một mã giảm cố định 80.000đ được phân bổ tỷ trọng trên cả P/Q; phí giao 25.000đ không nhận giảm. Khi đặt còn hai dòng lưu khác: R hết hàng và S ngừng bán, cả hai đã được khách bỏ chọn. Chính sách bảo lưu tiền ròng hàng còn giữ khi trả do lỗi bên bán; phí không hoàn.

Yêu cầu:

1. Tính phân bổ giảm, tiền ròng mỗi P và Q, số thu ban đầu.
2. Khách trả một P, đã nhận trả hợp lệ; lệnh hoàn còn chờ. Xác định quyền hoàn, khoản đang xử lý và tiền ròng đã nhận trong khi chờ.
3. Cùng kết quả hoàn thành công đến hai lần. Xác định tổng hoàn và số tiền ròng cuối, đối chiếu với hàng còn giữ và phí.
4. Sau khi đặt, R nhập lại còn S mở bán lại. Hai dòng này có được thêm vào O-71 hoặc dùng để tính lại tiền hoàn P không?
5. Đổi sang nhánh độc lập: O-71 hết giữ trước thu, hàng Q cuối đã thuộc đơn khác; sau đó thực nhận đủ số tiền của câu 1, chính sách không tiếp tục đơn. Nêu nghĩa vụ hoàn và vì sao không dùng tiền hoàn một P.

<details>
<summary>Tự đối chiếu Bài 3</summary>

1. Tổng hàng là 1.000.000đ. P dòng 500.000đ nhận giảm 40.000đ, Q nhận 40.000đ. Mỗi P nhận giảm 20.000đ, ròng **230.000đ**; Q ròng **460.000đ**. Hàng ròng 920.000đ, phí 25.000đ, thu **945.000đ**.
2. Quyền hoàn của P được nhận trả là **230.000đ**. Khi đã gửi lệnh và đang chờ, 230.000đ chiếm quyền tương ứng; tổng hoàn thành công vẫn 0đ và tiền ròng đã nhận vẫn 945.000đ, nhưng có nghĩa vụ hoàn 230.000đ. Không ghi đã hoàn chỉ vì đã duyệt; không cấp thêm khoản đó cho hồ sơ cùng đơn vị.
3. Chỉ một khoản hoàn 230.000đ. Tiền ròng cuối là **715.000đ** = P còn giữ 230.000đ + Q 460.000đ + phí 25.000đ. Thông báo lần hai không tạo thêm nghĩa vụ và không tự làm hàng nhận trả khả dụng để bán.
4. Không. R/S là ý định còn lưu ngoài tập O-71; thay đổi khả năng mua hiện tại của chúng không viết lại cam kết lịch sử hay phần tiền của P. Muốn mua cần lượt chọn, báo giá và chấp nhận mới.
5. Nhánh không tiếp tục đơn có nghĩa vụ hoàn **toàn bộ thực nhận 945.000đ**, không phải 230.000đ. Nhánh này không có lịch sử giao đủ rồi trả một P. Không lấy lại Q của đơn khác, không cộng tiền nhánh vào ca hoàn P và không xem khoản thực thu đã thành công là chỉ một thông báo có thể bỏ qua.

</details>

### Bài 4. Thiết kế hồ sơ nghiệm thu từ giỏ hỗn hợp đến hai lần trả

Ca độc lập G-84 có P:3 giá 180.000đ/chiếc và Q:1 giá 360.000đ, cả hai đang bán và đủ lượng tại nguồn phục vụ. R:2 giá 80.000đ/chiếc đang bán nhưng khả dụng 0; S:1 giá 500.000đ ngừng bán dù vật lý còn 4. T:1 giá 120.000đ đang bán, đủ hàng nhưng khách chưa chọn. Ban đầu khách yêu cầu chọn P/Q/R/S; không có đơn nào.

Cho phép khách bỏ chọn dòng để mua phần còn lại, không tự sửa tập chọn và không nhận thiếu lượng. Mã G90 giảm 90.000đ nếu tiền trước mã của tập chọn hợp lệ đạt 800.000đ; P/Q/T được nhận giảm, chia tỷ trọng rồi chốt theo đơn vị. Phí giao 25.000đ không giảm. Chỉ giữ khi chấp nhận đủ tập. Q có đúng một khả dụng; cửa sổ chờ thu 15 phút, thu đủ trước hạn chuyển giữ sang phục vụ đơn. Chính sách trả do lỗi bên bán bảo lưu phân bổ hàng còn giữ và không hoàn phí.

Ca chính: khách tự bỏ chọn R/S, đồng ý chỉ P:3/Q:1, được chấp nhận O-84, thu và giao đủ. Sau đó nhận trả P-U1, lệnh HT-1 còn chờ; tiếp tục nhận trả P-U2 trong hồ sơ khác. Hai xác nhận thành công của HT-1 đến lặp trước khi HT-2 thành công. Không có giao dịch khác.

Yêu cầu:

1. Lập bảng đầu ra của lần mở giỏ và sau bỏ chọn, gồm tập yêu cầu/tập hợp lệ, lý do theo dòng và phần lưu lại. Tính phân bổ mã, giá ròng mỗi đơn vị cùng số phải thu O-84.
2. Dựng sổ quyền hoàn, khoản hoàn chờ/thành công và ròng tiền từ lần trả P-U1 tới sau khi cả hai khoản thành công. Nêu cách giải quyết hồ sơ thứ ba cùng P-U1 trong lúc HT-1 đang chờ.
3. R nhập lại 1 chiếc và S được mở bán sau khi O-84 đã giao. Xác định lựa chọn của hai dòng, điều kiện đặt R:2 và căn cứ hoàn P có bị đổi không. T vẫn không được khách chọn.
4. Xét nhánh thay thế độc lập trước chấp nhận: Q cuối đã được người khác giữ; I84 bị từ chối sau khi từng tạm chiếm P:3. Xác định lượng cuối, đơn và quyền thu. Xét tiếp một nhánh khác: O-84 đã hết giữ trước thu, sau đó thực nhận đủ tiền nhưng không tiếp tục đơn vì thiếu Q. Nêu nghĩa vụ hoàn.
5. Viết ít nhất bốn GWT phủ nội dung xung đột của ý định đặt, không tự chọn hàng nhập lại, hạn mức hoàn khi chờ và việc nhận hai thông báo thành công cùng giao dịch. Nêu bằng chứng tối thiểu để phán quyết, không chỉ ghi “có thông báo lỗi”.

<details>
<summary>Tự đối chiếu Bài 4</summary>

1. Ban đầu yêu cầu P:3/Q:1/R:2/S:1 nhưng chỉ P/Q hiện đủ điều kiện; phải chặn toàn bộ yêu cầu, nêu R thiếu lượng và S ngừng bán, không đưa T chưa chọn vào. Sau khách bỏ R/S, tập P/Q có nền 900.000đ, đủ G90; giảm P dòng 54.000đ và Q 36.000đ. Mỗi P giảm 18.000đ, ròng **162.000đ**; Q ròng **324.000đ**. Tổng hàng ròng 810.000đ, phí 25.000đ, phải thu **835.000đ**. R:2/S:1/T:1 còn lưu không chọn, không tham gia O-84.
2. Nhận trả P-U1 tạo quyền **162.000đ**; khi HT-1 chờ, hoàn thành công 0đ, chờ 162.000đ, ròng thực nhận vẫn 835.000đ. Nhận trả P-U2 hợp lệ cấp thêm đúng 162.000đ cho đơn vị khác: tổng quyền và tổng chờ 324.000đ, không 486.000đ. HT-1 thành công và báo lặp chỉ ghi 162.000đ một lần; còn chờ HT-2 162.000đ, ròng đã nhận 673.000đ nhưng còn nghĩa vụ 162.000đ. HT-2 thành công cho tổng hoàn **324.000đ**, chờ 0đ, ròng **511.000đ** = P-U3 162.000đ + Q 324.000đ + phí 25.000đ. Hồ sơ thứ ba nhắm P-U1 không được cấp thêm quyền; phải đối chiếu P-U1 với HT-1, không dựa riêng vào số hoàn đã thành công tại lúc nhận hồ sơ.
3. R/S vẫn bỏ chọn; thay đổi hàng chỉ làm mới khả năng đề nghị mua. R có 1 nhưng yêu cầu lưu 2 vẫn chưa đáp ứng đủ; có thể đề xuất 1 và chờ khách đồng ý bản mới, không tự nhận thiếu. S mở bán cần kiểm tra lại cấu hình/giá/nguồn hiện tại và khách chọn mới. T chưa chọn vẫn ngoài đơn. Mọi thay đổi đó không viết lại phân bổ 162.000đ của mỗi P đã chốt trong O-84.
4. Nhánh I84 từ chối không có đơn được chấp nhận; Q của người khác giữ nguyên, P tạm của I84 cuối cùng không còn chiếm lượng, không có quyền thu 835.000đ cho một cam kết thành công giả. Muốn chỉ mua P cần khách đồng ý tập mới: nền 540.000đ không đủ G90 và số phải thu sẽ là 565.000đ, không giữ phân bổ cũ. Ở nhánh O-84 hết giữ rồi thu muộn không tiếp tục, nghĩa vụ hoàn **toàn bộ thực nhận 835.000đ**, không dùng 162.000đ hay 324.000đ của ca trả P; không lấy lại Q đã thuộc giao dịch khác. Không cộng tiền và lượng giữa các nhánh.
5. Bộ GWT đạt có thể là: (a) Given I84 đã nhận P:3/Q:1, When cùng I84 đổi P:2, Then trả xung đột, O-84 cũ không đổi; bằng chứng bản đồng ý, kết quả I84 và dòng đơn. (b) Given R/S đã bỏ chọn, When R nhập 1/S mở bán, Then vẫn bỏ chọn, không thêm O-84; bằng chứng lựa chọn trước/sau và dòng đơn. (c) Given P-U1 có HT-1 162.000đ chờ, When hồ sơ khác đòi cùng P-U1, Then không cấp thêm; bằng chứng đơn vị trả, quyền đã cấp và khoản chờ. (d) Given HT-1 đang chờ, When cùng giao dịch thành công được báo hai lần, Then chỉ một khoản 162.000đ, HT-2 vẫn riêng; bằng chứng danh tính khoản hoàn, trạng thái và tổng tiền. Có thể bổ sung GWT Q cuối hoặc R:2 chỉ đủ 1, nhưng không thay bốn rủi ro được hỏi bằng bốn câu cùng kiểm tra thông báo.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao còn vật lý 5 chiếc không đủ để kết luận dòng ngừng bán có thể đặt, và vì sao không gọi chung với hết hàng?
2. Một thao tác cập nhật giỏ thành công có đủ bằng chứng rằng toàn bộ lựa chọn đã sẵn sàng chấp nhận đơn không?
3. Tại sao bỏ chọn một món trước đặt có thể làm món còn lại mất giảm, nhưng trả cùng món sau giao không nhất thiết làm lại giá đơn?
4. Nếu trình duyệt hết chờ ngay sau khi gửi đặt, điều gì cần xác định trước khi cho khách thử tạo giao dịch mua khác?
5. Vì sao phán quyết chỉ dựa vào tổng phải thu vẫn có thể bỏ sót lỗi nghiêm trọng, dù tổng ấy đúng đến đồng?
6. Vì sao nhận hàng trả vào kiểm tra, duyệt hoàn và nhận xác nhận hoàn thành công không được dùng thay nhau?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Số vật lý là một trục lượng, quyền nhận bán mới là trục chào bán. D bị dừng nên 5 vật lý không mở quyền mua; C vẫn đang bán nhưng thiếu lượng ở nguồn phục vụ, có cách tiếp tục khác. Nghiệm thu lý do theo dòng để không đề xuất sai hành động.
2. Chưa đủ. Cập nhật có thể chỉ lưu ý định hoặc tạo kết quả kèm cảnh báo theo nền tảng; cần đọc lại lựa chọn, điều kiện, tiền và kết quả chấp nhận. Trong chính sách bài, v10 dù hiện đủ dòng vẫn phải chặn vì C/D; kết quả thao tác không thay bằng chứng cam kết đơn.
3. Trước đặt, quyền mã được xét trên tập khách định mua hiện tại, nên bỏ B làm nền A còn 600.000đ và mất M100. Sau giao, bản phân bổ và chính sách nguyên nhân trả quyết định điều chỉnh: ca lỗi bên bán bảo lưu A 540.000đ và hoàn B 360.000đ. Không áp phép tính của giỏ chưa chốt vào mọi lần trả.
4. Phải xác định kết quả của cùng ý định: có O-11 chưa, lượng giữ của ai, tập nào đã được đồng ý và khoản thu nào có thật. Chưa biết không phải từ chối chắc chắn; gửi lại đúng phải tra về kết quả cũ để không tạo hai đơn hoặc hai giữ cho một ý định.
5. Tổng có thể đúng nhưng mua nhầm E chưa chọn, mất C/D khỏi giỏ, phân bổ sai giữa A/B hoặc có hai bộ giữ. Bằng chứng theo dòng/đơn vị, phần giỏ còn lại và danh tính tác động mới chứng minh kết quả đúng toàn bộ.
6. Nhận trả xác định hiện vật và lượng đủ điều kiện; duyệt hoàn xác định quyền, khoản chờ chiếm hạn mức; thành công tiền mới đổi tổng hoàn thực hiện. Hàng trong kiểm tra chưa bán lại được, và xác nhận tiền không tự cấp quyền nhập bán hoặc cho phép cấp hoàn lần nữa.

</details>

## Checklist nghiệm thu

- [ ] Khởi tạo lại bộ đề cho từng nhánh độc lập; đánh dấu rõ chuỗi nào nối tiếp để không cộng tồn hoặc tiền của hai ca.
- [ ] Đối chiếu đúng nhà bán, biến thể, đơn vị và nguồn phục vụ của từng dòng, không chỉ SKU hoặc tên hiển thị.
- [ ] G-11 v10 còn đủ năm ý định; C hết lượng, D ngừng bán và E chưa chọn được phân biệt bằng lý do/hành động.
- [ ] Xác nhận v10 không nhận đơn ngầm cho A/B; chỉ v11 do khách bỏ chọn C/D mới trở thành đầu vào Q11.
- [ ] Tính Q11: nền 1.000.000đ, M100 60.000/40.000, tiền từng A 270.000đ/B 360.000đ và tổng thu 930.000đ.
- [ ] Chạy bỏ B hoặc chọn A/E để chứng minh không lấy C/D hoặc dòng chưa chọn bù ngưỡng mã.
- [ ] Chạy nhập lại một phần và mở bán lại; không tự giảm lượng, chọn lại hay thêm hàng vào đơn lịch sử.
- [ ] Thử hai người tranh B cuối; tổng cam kết không vượt 1, lượt từ chối không để A bị giữ treo.
- [ ] Gửi lại đúng I11 và gửi cùng I11 khác lượng; chứng minh lần lượt tra kết quả cũ và xung đột, không sinh cam kết thêm.
- [ ] Kiểm tra 09:17 không giải phóng giữ phục vụ O-11 đã thu đủ 09:03; lượng xuất/giao không trở lại khả dụng giả.
- [ ] Trả B-1 và gửi lại khi hoàn đang chờ; hoàn thành công chỉ 360.000đ, ròng 570.000đ, hàng nhận về chưa tự được bán.
- [ ] Chạy riêng thu muộn không tiếp tục và COD chưa thu; phân biệt hoàn toàn bộ thực nhận với chỉ giảm nghĩa vụ phải thu.

## Ghi nhớ

Nghiệm thu giỏ hỗn hợp kết thúc khi người kiểm thử chứng minh được: ý định không mua ngay được giữ đúng, hàng không đủ quyền không lọt vào cam kết, tập mua có tiền đúng và chỉ một kết quả đặt được tạo cho một ý định. Theo thêm một lần trả hoặc tiền muộn giúp phát hiện việc đầu ra giỏ có thực sự đủ tin cậy để dùng ở các bước sau, thay vì chỉ làm tổng trên màn hình trông hợp lý.

## Tài liệu tham khảo

1. [Shopify Developers — Cart warnings](https://shopify.dev/docs/storefronts/headless/building-with-the-storefront-api/cart/cart-warnings). Tra cứu cảnh báo gắn mã lý do và dòng bị tác động, để không đồng nhất thao tác giỏ thành công với mọi món đều còn mua được; chính sách tự điều chỉnh của nền tảng không thay cho chính sách cần khách đồng ý của bài.
2. [commercetools — Carts API](https://docs.commercetools.com/api/projects/carts). Tra cứu bản biểu diễn giỏ, dòng hàng, phiên bản và việc tính lại giá/giảm để xây bằng chứng tái kiểm tra thay vì coi một lần đọc giỏ là cam kết bán.
3. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states). Tra cứu phân biệt lượng vật lý, khả dụng và đã cam kết, hỗ trợ kiểm chứng vì sao còn hàng vật lý hoặc vừa nhận trả chưa có nghĩa được bán tiếp.

Các nguồn giúp đối chiếu khái niệm và cách biểu diễn thực tế. Ngưỡng mã, số tiền, hạn 15 phút, chính sách đủ toàn bộ tập và chính sách hoàn trong bài là dữ kiện học tập đã công bố, không phải mặc định chung của các nền tảng này.

