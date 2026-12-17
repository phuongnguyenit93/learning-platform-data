# Phân tích miễn phí giao hàng theo hạng, giỏ hàng và khu vực

> **Trọng tâm bài học:** Phân tích quyền hỗ trợ giao theo đúng hạng, nền tiền hàng, vùng và cấu phần phí để xác định số khách thực trả cùng lượt bị giữ hoặc sử dụng. **Nguyên tắc cốt lõi:** Một cam kết thương mại chỉ hưởng một trần và một lượt; tách kiện, gửi lại hay trả một phần không tự nhân quyền, viết lại bản chốt hoặc hoàn phần hỗ trợ chưa từng thu.

## Mục tiêu học tập

- Xác định tập hàng đóng góp ngưỡng, vùng giao và cấu phần phí được hỗ trợ từ một bản giỏ cụ thể.
- Tính mức hỗ trợ, phí khách trả và tổng nghĩa vụ cho các tổ hợp hạng–giỏ–khu vực, kể cả biên ngưỡng và trần.
- Đặc tả mốc giữ, dùng và giải phóng lượt qua chấp nhận đơn, thu tiền, bàn giao và hủy.
- Đối chiếu tiền hoàn khi hủy trước giao hoặc trả sau giao, phân biệt nguyên nhân và số tiền khách thực trả.
- Viết tiêu chí Given–When–Then cho tách kiện, lượt cuối, hàng cuối, gửi lại và khoản thu đến sau hết hạn.

## 1. “Miễn phí giao hàng” là quyền gì và làm giảm khoản nào?

Một khách hạng Vàng thấy nhãn “miễn phí giao hàng” nhưng vẫn phải trả 45.000đ phí giao không nhất thiết là hệ thống tính sai. Có thể chương trình chỉ hỗ trợ tối đa 40.000đ cho phần phí giao tiêu chuẩn; phí tiêu chuẩn là 55.000đ và phụ phí hàng cồng kềnh là 30.000đ. Tuy nhiên, nếu màn hình chỉ ghi “miễn phí” mà không cho thấy giới hạn và phần không được hỗ trợ, khách không có đủ thông tin để đồng ý trả tiền.

Bài toán cần phân tích là **quyền hỗ trợ phí giao thực sự của một giao dịch**, không phải một cờ `freeShipping = true`. Phải trả lời đồng thời: khách nào được hưởng; giỏ nào đạt điều kiện; địa chỉ nào được phục vụ; dịch vụ và khoản phí nào được giảm; mức giảm tối đa bao nhiêu; quyền được chốt vào lúc nào; thay đổi đơn hoặc trả hàng có làm đổi kết quả hay không.

Tách ba giá trị ngay từ đầu:

| Giá trị | Ý nghĩa nghiệp vụ | Không được nhầm với |
|---|---|---|
| Phí giao được báo cho khách trước ưu đãi | Khoản cửa hàng đề nghị khách trả theo dịch vụ, địa chỉ và hàng cần giao | Chi phí hãng vận chuyển thực thu cửa hàng |
| Hỗ trợ phí giao | Phần giảm có căn cứ, gắn chương trình và phạm vi khoản phí | Giảm giá hàng hóa hoặc một khoản khách đã thanh toán |
| Phí giao khách trả | Phí được báo trừ đúng phần hỗ trợ đã áp dụng | Phí mặc định bằng 0 vì khách có hạng Vàng |

Trong bài này, mọi bảng chính sách, số tiền và thời điểm là **giả định học tập được khai báo**, không phải chính sách chung của các sàn. Không suy rộng điều kiện hoàn phí hoặc quyền thu thêm từ tên “miễn phí giao hàng”.

## 2. Viết điều kiện theo hạng, giỏ và khu vực thành một quyết định duy nhất

### 2.1. Chính sách mẫu P-GH-01

Cửa hàng có chương trình hỗ trợ phí giao cho khách đã xác định tài khoản hưởng quyền. Phiên bản P-GH-01 có các điều kiện sau:

| Hạng tại mốc chấp nhận | Khu vực giao hợp lệ | Tiền hàng xét ngưỡng tối thiểu | Phần được hỗ trợ | Trần hỗ trợ cho một đơn |
|---|---|---:|---|---:|
| Vàng | Z1 — nội thành phục vụ | 600.000đ | Phí giao tiêu chuẩn hợp lệ | 40.000đ |
| Vàng | Z2 — ngoại thành phục vụ | 600.000đ | Phí giao tiêu chuẩn hợp lệ | 25.000đ |
| Bạc | Z1 | 800.000đ | Phí giao tiêu chuẩn hợp lệ | 20.000đ |
| Bạc | Z2 | Không áp dụng | Không có | 0đ |
| Mọi hạng | Ngoài vùng hoặc chưa xác định vùng | Không xác lập quyền hỗ trợ | Không có quyền đã cam kết | Chưa được khẳng định hỗ trợ |

Điều kiện chung của **chính sách mẫu**:

- Đơn phải có **một địa chỉ giao đã được phân vùng**; P-GH-01 không tự hỗ trợ một đơn nhiều địa chỉ.
- Chỉ tiền ròng của hàng thuộc tập được xét mới đóng góp vào ngưỡng. Tiền ròng ở đây là giá hàng sau giảm giá hàng hóa hợp lệ, trước hỗ trợ phí giao.
- Hàng cồng kềnh C không đóng góp ngưỡng; phụ phí cồng kềnh và phụ phí nâng cấp dịch vụ không được hỗ trợ.
- Mỗi chủ thể hưởng quyền có một lượt cho tháng lịch UTC+7, theo **tháng của lần chấp nhận đơn đã chốt quyền**. Một đơn được cửa hàng tách thành nhiều kiện vẫn chỉ dùng một lượt.
- Giỏ hàng và báo giá chỉ là dự kiến. Quyền được giữ khi chấp nhận đơn cùng các điều kiện cần thiết; trước đó phải kiểm tra lại hạng, giỏ, địa chỉ, báo phí và lượt.
- Đơn trả trước chưa thanh toán có thời hạn giữ 15 phút. Thanh toán thành công trong hạn giữ bảo toàn quyền đã chấp nhận, kể cả sau đó hạng thay đổi.
- Lượt đang giữ chuyển sang đã sử dụng khi có lần bàn giao hàng thực tế đầu tiên được xác nhận cho đơn. Thanh toán thành công một mình chưa phải đã sử dụng lượt.
- Hủy toàn bộ trước bàn giao giải phóng lượt đang giữ. Đơn có hỗ trợ bằng 0 sau điều chỉnh hợp lệ trước bàn giao cũng không giữ lượt hỗ trợ nữa. Đã bàn giao thì không tự trả lại lượt khi khách trả hàng.
- Trong các ví dụ tiền bên dưới, không có thuế cộng thêm; tiền tính bằng đồng; không có giảm khác ngoài khoản được nêu.

Bảng phải được đọc như **phép giao điều kiện**, không phải ba ưu đãi độc lập cộng lại. Hạng Vàng không vượt qua việc địa chỉ ngoài vùng. Giỏ đủ 800.000đ không làm khách Bạc ở Z2 được hưởng chính sách vốn không áp dụng tại đó.

### 2.2. Tách quyền được xét khỏi kết quả tiền

Có thể mô tả một lần xét quyền bằng bộ kết quả:

```text
chủ thể hưởng quyền
+ phiên bản chính sách
+ hạng và kỳ hạng dùng xét
+ địa chỉ, vùng và dịch vụ dùng xét
+ tập dòng, số lượng, tiền xét ngưỡng
+ phí thuộc phạm vi hỗ trợ
+ trần, lượt và tháng của lượt
→ đủ/không đủ/chưa đủ dữ liệu
→ số hỗ trợ dự kiến hoặc đã cam kết
→ phần phí khách trả và lý do
```

“Chưa xác định vùng” khác “ngoài vùng”. Kết quả thứ nhất cần hoàn tất địa chỉ hoặc xử lý dữ liệu; kết quả thứ hai có thể là quyết định không áp dụng rõ ràng. Không dùng cùng một thông báo “bạn không có quyền” cho cả hai.

## 3. Xác định nền tiền và số lượng trên từng dòng giỏ

### 3.1. Chọn nền tiền trước khi xét đủ ngưỡng

Một điều kiện “đơn từ 600.000đ” chưa đủ để lập tiêu chí nghiệm thu. Cần làm rõ: trước hay sau mã giảm; có tính phí giao không; có tính quà, số dư thanh toán hoặc hàng không thuộc chương trình không; số lượng hết hàng được tính đến đâu.

Theo P-GH-01:

```text
Tiền xét ngưỡng
= tổng tiền ròng của các đơn vị hàng mua hợp lệ còn được chấp nhận

Không tính:
- phí giao và mọi phụ phí;
- hỗ trợ phí giao đang xét;
- quà giá 0đ;
- hàng bị loại khỏi tập xét;
- số lượng không còn được đặt trong bản giỏ dùng chấp nhận.
```

Số dư mua hàng dùng để trả tiền không tự làm giảm tiền xét ngưỡng: đó là nguồn chi trả, không phải giảm giá hàng hóa trong chính sách mẫu. Nếu điểm được đổi thành giảm giá hàng hóa, tác động phải được khai báo theo phiên bản chương trình; không đoán từ nhãn “dùng điểm”.

### 3.2. Bộ dữ kiện giỏ G-17

Khách U-17 đang hạng Vàng, còn một lượt tháng 06/2027. Giỏ có một địa chỉ thuộc Z1, chọn giao tiêu chuẩn:

| Dòng | Số lượng | Giá đơn vị trước mã | Thành tiền trước mã | Được xét ngưỡng? |
|---|---:|---:|---:|---|
| A | 2 | 250.000đ | 500.000đ | Có |
| B | 1 | 300.000đ | 300.000đ | Có |
| C — hàng cồng kềnh | 1 | 200.000đ | 200.000đ | Không |
| Tổng | 4 | — | 1.000.000đ | Tập xét ban đầu chỉ gồm A và B |

Mã H100 giảm 100.000đ **chỉ cho A và B**, được phép đi cùng P-GH-01. Mã đã được xác định hợp lệ bằng chính sách riêng. Phân bổ theo tỷ lệ giá trị trước mã 500.000:300.000:

| Dòng/đơn vị | Giảm H100 | Tiền ròng đã chốt | Đóng góp ngưỡng |
|---|---:|---:|---:|
| Hai A | 62.500đ | 437.500đ | 437.500đ |
| Mỗi A (chi tiết của dòng hai A, không cộng thêm) | 31.250đ | 218.750đ | 218.750đ |
| Một B | 37.500đ | 262.500đ | 262.500đ |
| Một C | 0đ | 200.000đ | 0đ |
| Tổng giỏ | 100.000đ | 900.000đ | 700.000đ |

700.000đ đạt ngưỡng 600.000đ của Vàng ở Z1. Không lấy 900.000đ để giải thích điều kiện, vì số đó có C bị loại. Cũng không lấy 660.000đ bằng cách trừ tiếp 40.000đ hỗ trợ phí giao vào nền xét, vì sẽ làm chính ưu đãi tự thay đổi điều kiện của nó.

Số lượng được mua và số lượng giữ tồn là dữ kiện khác: giỏ đủ ngưỡng không có nghĩa B cuối cùng đã được giữ. Nếu không chấp nhận được B, phải tính lại giỏ dùng chấp nhận hoặc đưa phương án khác cho khách, không chốt ưu đãi theo một dòng không thể bán.

### 3.3. Biên ngưỡng là kết quả có thể thử được

Với điều kiện “từ 600.000đ”, nền 600.000đ đạt, 599.999đ không đạt. Nếu hệ thống lưu tiền nguyên đồng thì dùng trực tiếp số nguyên; nếu có đơn vị tiền nhỏ hơn, phải chốt quy tắc quy đổi và làm tròn trước so ngưỡng. Không làm tròn hiển thị 599.999đ thành “600k” rồi dùng nhãn rút gọn quyết định quyền.

## 4. Khu vực và dịch vụ phải bám địa chỉ giao thực tế

### 4.1. Cần một kết quả phân vùng đủ tin cậy

Vùng hỗ trợ không phải địa chỉ đăng ký tài khoản, vị trí người đang mở ứng dụng hay địa chỉ đơn trước. Trong P-GH-01, đó là vùng của **địa chỉ giao đã chọn cho chính đơn này**.

Dữ liệu tối thiểu phục vụ quyết định gồm mã địa chỉ giao trong bản chốt, các thành phần địa chỉ cần cho việc phân vùng, mã vùng kết quả, phiên bản phân vùng hoặc báo phí đã dùng và mốc xác nhận. Không cần sao chép thêm thông tin cá nhân không dùng để tính quyền.

| Tình huống địa chỉ | Kết quả cần có | Cách thể hiện phù hợp |
|---|---|---|
| Địa chỉ hợp lệ, nằm chắc trong Z1 | Xét bảng Z1 cùng các điều kiện còn lại | Cho thấy mức hỗ trợ và phần phí khách trả |
| Địa chỉ mới thiếu thông tin để xác định vùng | Chưa thể xác nhận quyền hỗ trợ | Yêu cầu hoàn tất thông tin cần thiết; không tuyên bố đã miễn phí |
| Địa chỉ ngoài vùng chương trình nhưng vẫn giao được | Không có P-GH-01 | Báo phí đầy đủ, chỉ chấp nhận nếu khách đồng ý |
| Địa chỉ không được dịch vụ phục vụ | Không thể chấp nhận phương án giao đó | Yêu cầu đổi địa chỉ/dịch vụ hoặc bỏ phần hàng liên quan |
| Đổi sang địa chỉ khác sau khi báo phí | Báo phí/quyền cũ có thể không còn phù hợp | Xét lại bản đề nghị, không chỉ đổi chuỗi địa chỉ hiển thị |
| Bản đồ vùng được cập nhật sau khi đơn đã chấp nhận | Đơn cũ vẫn truy được vùng và cam kết lịch sử | Không tự viết lại phí của đơn đã chốt chỉ vì tra dữ liệu hiện tại |

Nếu vận hành sửa một địa chỉ phân vùng sai, phải lưu kết quả điều chỉnh và căn cứ. Quyền sửa dữ liệu địa chỉ không đồng nghĩa có quyền tự thu thêm tiền từ khách.

### 4.2. Tách các cấu phần phí để áp đúng giới hạn

Báo phí của G-17:

| Cấu phần | Tiền | P-GH-01 có hỗ trợ? |
|---|---:|---|
| Giao tiêu chuẩn | 55.000đ | Có, tối đa theo trần |
| Phụ phí hàng C cồng kềnh | 30.000đ | Không |
| Tổng phí trước hỗ trợ | 85.000đ | Nền hỗ trợ chỉ là 55.000đ |

Công thức cho bản chính sách mẫu:

```text
Hỗ trợ = min(phí tiêu chuẩn hợp lệ, trần của hạng–vùng)
Phí khách trả = tổng phí được chấp nhận − hỗ trợ
```

G-17: hỗ trợ = min(55.000, 40.000) = 40.000đ; khách trả phí 85.000 − 40.000 = 45.000đ. Tiền phải trả cả đơn = 900.000 + 45.000 = **945.000đ**.

Nếu riêng phí tiêu chuẩn là 25.000đ thì chỉ hỗ trợ 25.000đ, không cấp thừa 15.000đ thành giảm giá hàng. Nếu phí giao tiêu chuẩn đã là 0đ, không tạo hỗ trợ 40.000đ và trong P-GH-01 cũng không giữ lượt có mức hưởng thực tế bằng 0.

### 4.3. Nhánh chọn nhanh phải độc lập với ca chính

Giả sử G-17 chọn nâng cấp dịch vụ với **phần phụ phí nhanh 20.000đ được báo tách riêng**, còn phí tiêu chuẩn và cồng kềnh không đổi. Khi đó tổng phí trước hỗ trợ là 55.000 + 30.000 + 20.000 = 105.000đ; hỗ trợ vẫn 40.000đ; phí khách trả 65.000đ; cả đơn 965.000đ.

Đây là nhánh thay thế G-17, không cộng tiếp 20.000đ vào một lịch sử đơn vốn đã được trả và giao. Nếu nhà cung cấp chỉ báo một giá nhanh trọn gói, không có phần tiêu chuẩn được xác định và chính sách không bao phủ giá đó, không tự bịa 55.000đ làm nền giảm; phải có quy tắc được chốt cho loại báo phí ấy.

## 5. Chốt quyền từ giỏ dự kiến đến đơn có nghĩa vụ giao

### 5.1. Mỗi mốc có ý nghĩa khác nhau

| Mốc | Có thể nói chắc điều gì? | Chưa được nói chắc điều gì? |
|---|---|---|
| Xem sản phẩm hoặc đăng nhập | Có thể giới thiệu điều kiện chương trình | Đơn tương lai chắc được miễn phí |
| Giỏ có địa chỉ và báo phí còn hiệu lực | Có kết quả tạm tính theo bản giỏ và dữ liệu hiện có | Lượt và tồn đã thuộc riêng khách |
| Gửi yêu cầu đặt hàng | Có một ý định chấp nhận báo giá | Mọi điều kiện đã giữ thành công |
| Chấp nhận đơn nhất quán | Đã chốt số tiền và giữ các quyền/tồn cần thiết theo chính sách | Hàng đã giao hoặc lượt đã sử dụng |
| Thu tiền thành công trong hạn | Ghi nhận khoản thu; tiếp tục thực hiện đơn đã chốt | Có quyền tự đổi phí theo hạng hiện tại |
| Bàn giao hàng lần đầu | Thực hiện mốc dùng lượt của P-GH-01 | Cứ mỗi kiện bàn giao được dùng thêm lượt |
| Trả hàng/hoàn tiền | Xử lý theo chính sách trả và sổ giao dịch gốc | Tự động xét lại như một giỏ mới |

Khách chỉ nên nhìn thấy “đã xác nhận hỗ trợ 40.000đ” sau khi hệ thống thực sự chấp nhận kết quả đó. Nếu đã giữ lượt nhưng chưa giữ đủ tồn, trạng thái trung gian phải được phân biệt; thất bại toàn bộ cần giải phóng đúng lượt đang giữ, không để khách mất tháng ưu đãi vì một lần đặt không thành công.

### 5.2. Bản chốt cần liên kết với từng nguồn quyết định

Bản chốt của O-17 tạo từ G-17 có thể được mô tả:

```text
Chủ thể: U-17
Đơn: O-17; ý định đặt: I-17; bản giỏ: V3
Chính sách: P-GH-01
Hạng dùng xét: Vàng; kỳ hạng và mốc chấp nhận được lưu
Vùng: Z1; địa chỉ và báo phí tương ứng bản V3
Tập xét: A-1 218.750 + A-2 218.750 + B-1 262.500 = 700.000đ
C-1: không đóng góp ngưỡng; tiền ròng 200.000đ
Phí: tiêu chuẩn 55.000; cồng kềnh 30.000
Hỗ trợ đã chấp nhận: 40.000; khách trả phí: 45.000
Tiền hàng: 900.000; phải thu: 945.000
Lượt: U-17 / 06-2027 / đang giữ / gắn riêng O-17
```

Không chỉ lưu hạng “Vàng” rồi tra lại bảng hiện tại khi trả hàng. Cần biết điều kiện đã được chấp nhận theo phiên bản nào, trên tập hàng nào và với bao nhiêu tiền từng dòng.

### 5.3. Ví dụ quyền qua biên thời gian

Độc lập với các nhánh thay địa chỉ/hủy bên dưới, giả sử O-17 được chấp nhận lúc 23:58 ngày 30/06/2027 theo UTC+7; hạng Vàng của U-17 kết thúc lúc 00:00 ngày 01/07/2027, sau đó là Bạc. Khách trả thành công 945.000đ lúc 00:02, trong thời hạn giữ 15 phút.

O-17 giữ hỗ trợ 40.000đ theo bản đã chấp nhận, không hạ xuống 0đ vì giỏ 700.000đ không đạt ngưỡng Bạc 800.000đ ở thời điểm thanh toán. Lượt vẫn thuộc tháng 06/2027 do mốc chấp nhận đã chốt, dù hàng được bàn giao trong tháng 07. Một sự kiện muộn không được chuyển lượt sang tháng mới và làm tiêu nhầm quyền tháng mới.

Nếu giữ đã hết hạn trước khi nhận khoản thu, đó là nhánh khác ở mục 10, không áp dụng quy tắc “đã thu thì luôn phải giữ lại hỗ trợ”.

## 6. Tách giao, nhiều kho và nhiều ưu đãi không được nhân hỗ trợ

### 6.1. Tách kiện do cửa hàng không tạo giao dịch miễn phí mới

Trong O-17, cửa hàng có thể lấy A từ kho K1, B và C từ K2 rồi giao thành hai kiện. **Theo giả định của ca chính**, báo phí 85.000đ và hỗ trợ 40.000đ đã được chấp nhận cho cùng một nghĩa vụ giao tới một địa chỉ; việc cửa hàng tách kiện sau đó không làm đổi giá khách đã đồng ý.

| Cấp | Có thể phát sinh nhiều bản ghi? | Có nhân trần/lượt không? |
|---|---|---|
| Đơn O-17 | Một đơn thương mại | Một trần và một lượt theo P-GH-01 |
| Nhóm nghĩa vụ giao đã báo giá | Có định danh để đối soát | Không tự tạo thêm vì tách kho nội bộ |
| Kiện thực hiện K1/K2 | Có hai hoặc nhiều kiện | Không |
| Lần thử giao lại | Có thể nhiều lần | Không tự coi là lượt hỗ trợ mới |
| Chi phí đối tác vận chuyển | Có thể nhiều khoản chi của cửa hàng | Không tự chuyển thành khoản khách phải trả |

Nếu hệ thống cần phân bổ phí/hỗ trợ cho kiện để đối soát, đó là một phép phân bổ có bảo toàn tổng, không phải một lần tính ưu đãi mới. Ví dụ nội bộ chia 55.000đ phí tiêu chuẩn thành 35.000đ và 20.000đ thì có thể phân bổ hỗ trợ 40.000đ theo tỷ lệ và quy tắc làm tròn đã chọn: 25.455đ và 14.545đ; tổng vẫn 40.000đ. Việc phân bổ này không tự quyết định số hoàn khi một kiện có sự cố; điều kiện hoàn phí còn phải xét ở mục 8.

### 6.2. Một khách chọn hai địa chỉ là thay đổi thương mại

P-GH-01 mẫu chỉ hỗ trợ đơn một địa chỉ. Nếu khách muốn giao A tới Z1 và B/C tới Z2, phải đưa phương án hỗ trợ được cho phép, chẳng hạn tạo hai đơn thương mại riêng với báo phí, giỏ xét ngưỡng và quyền lượt riêng. Không được vừa giữ lời hứa cũ của một đơn, vừa âm thầm tách làm hai đơn để thu thêm phí.

Một chính sách khác có thể cho nhiều địa chỉ trong một đơn nhưng áp một ngân sách chung hoặc hỗ trợ một địa chỉ ưu tiên. Khi ấy phải chốt rõ đơn vị nhận hỗ trợ và cách chia trần. Đó là **biến thể chính sách**, không phải quy tắc có sẵn của P-GH-01.

### 6.3. Chọn giữa hỗ trợ theo hạng và mã phí giao

Giả sử có mã F60 hợp lệ, hỗ trợ tối đa 60.000đ trên đúng phần tiêu chuẩn 55.000đ; mã này **không cộng dồn** với P-GH-01. H100 giảm hàng hóa vẫn được phép dùng như ca chính. Hai phương án phí giao phải so sánh trên cùng G-17:

| Phương án độc lập | Hỗ trợ tiêu chuẩn | Phí khách trả | Tổng phải trả | Quyền bị giữ |
|---|---:|---:|---:|---|
| Theo hạng P-GH-01 | 40.000đ | 45.000đ | 945.000đ | Một lượt hạng |
| Dùng F60 | 55.000đ | 30.000đ | 930.000đ | Lượt mã F60 theo chính sách mã |

Không hỗ trợ 95.000đ bằng cách cộng 40.000đ với 55.000đ; tổng hỗ trợ trên nền tiêu chuẩn cũng không vượt 55.000đ. Nếu chọn F60 thì không giữ thêm lượt hạng không sử dụng. Nếu F60 không giữ thành công, phương án 945.000đ không được tự thay cho phương án 930.000đ mà khách đang chấp nhận; phải thông báo và xin khách chấp nhận giá mới trước khi đặt với số tiền tăng.

## 7. Thay đổi giỏ hoặc địa chỉ trước bàn giao

### 7.1. Phải tính chênh lệch từ nghĩa vụ mới, không chỉ hoàn giá dòng bỏ

Để cô lập tác động hỗ trợ giao, các nhánh của mục này dùng số tiền ròng H100 đã chốt cho từng đơn vị; không tính lại mã hàng hóa. Mỗi nhánh bắt đầu từ O-17 chưa bàn giao, đã thu 945.000đ và độc lập với nhánh khác. Nếu nghiệp vụ thực tế cho tính lại cả H100, phải xét lại lớp đó riêng, không dùng ngay kết quả dưới đây.

**Nhánh A — khách chủ động hủy B:** chính sách đã công bố và được khách chấp nhận cho xét lại ngưỡng hỗ trợ trước bàn giao. A/C vẫn giao; phí tiêu chuẩn 55.000đ và cồng kềnh 30.000đ không đổi.

| Khoản | Trước hủy | Sau hủy B |
|---|---:|---:|
| Tiền ròng A | 437.500đ | 437.500đ |
| Tiền ròng B | 262.500đ | 0đ |
| Tiền ròng C | 200.000đ | 200.000đ |
| Nền xét ngưỡng | 700.000đ | 437.500đ, không đạt 600.000đ |
| Phí trước hỗ trợ | 85.000đ | 85.000đ |
| Hỗ trợ | 40.000đ | 0đ |
| Nghĩa vụ thanh toán | 945.000đ | 722.500đ |

Số hoàn được duyệt là 945.000 − 722.500 = **222.500đ**, không phải 262.500đ của B. Phần chênh 40.000đ phải được giải thích là hỗ trợ giao không còn áp dụng trong phương án mới, không đổi tên thành “giá B còn được hoàn”. Lượt đang giữ được giải phóng vì không còn hỗ trợ thực tế, và B được giải phóng tồn đúng một lần.

**Nhánh B — cửa hàng không thể giao B:** giả định chính sách bảo lưu hỗ trợ giao đã cam kết khi lỗi thiếu hàng thuộc cửa hàng. Khi đó nghĩa vụ còn 437.500 + 200.000 + 85.000 − 40.000 = **682.500đ**, hoàn **262.500đ**; lượt vẫn đang giữ cho đơn còn hưởng hỗ trợ. Không dùng nhánh A để đẩy chi phí thiếu hàng của cửa hàng sang khách.

### 7.2. Bỏ hàng cồng kềnh có thể giảm cả tiền hàng lẫn phụ phí

**Nhánh C — khách hủy C trước bàn giao:** A/B vẫn đủ nền 700.000đ, phụ phí cồng kềnh 30.000đ không còn, phí tiêu chuẩn 55.000đ không đổi. Nghĩa vụ mới là 700.000 + 55.000 − 40.000 = **715.000đ**. Từ khoản đã thu 945.000đ, hoàn **230.000đ**, gồm 200.000đ tiền C và 30.000đ phụ phí không còn phát sinh. Lượt hỗ trợ vẫn đang giữ một lần, không giải phóng rồi giữ thêm một lượt chỉ vì nội bộ đổi kế hoạch đóng kiện.

### 7.3. Đổi khu vực phải báo lại số tiền và mức cam kết

**Nhánh D — đổi từ Z1 sang Z2 trước bàn giao:** giả sử các cấu phần phí vẫn là 85.000đ, tiền hàng vẫn 900.000đ, chỉ đổi vùng để cô lập tác động của trần. Hỗ trợ Vàng ở Z2 còn 25.000đ, phí khách trả 60.000đ, nghĩa vụ cả đơn **960.000đ**. Đơn đã thu 945.000đ thì còn 15.000đ cần thanh toán nếu họ chấp nhận phương án mới.

Không ghi “hoàn −15.000đ” và không tự trừ nguồn tiền đã lưu của khách. Phải trình bày phương án mới, yêu cầu chấp thuận/thu bổ sung theo luồng được phép, rồi mới chốt địa chỉ và cam kết thực hiện tương ứng. Khách từ chối thì giữ phương án cũ nếu còn thực hiện được, hoặc xử lý yêu cầu thay đổi/hủy theo chính sách; không cứ gửi hàng đến địa chỉ mới với một khoản nợ bất ngờ.

Nếu đổi địa chỉ còn làm phí tiêu chuẩn đổi, phải dùng báo phí mới thay vì chỉ thay trần. Ví dụ phí tiêu chuẩn mới 70.000đ và phụ phí vẫn 30.000đ thì nghĩa vụ là 900.000 + 100.000 − 25.000 = 975.000đ. Đây là nhánh báo phí khác với nhánh D, không cộng tiếp 15.000đ lần nữa.

## 8. Hủy toàn bộ, trả một phần và quyền hoàn phí

### 8.1. Hủy toàn bộ trước bàn giao không hoàn cả phần cửa hàng hỗ trợ

Với O-17 đã thu 945.000đ, chưa bàn giao gì, chính sách cho hủy toàn bộ và không còn khoản phí phải thu nào: hoàn **945.000đ**. Có thể giải thích bằng 900.000đ hàng hóa + 45.000đ phí khách thực trả. Không hoàn 900.000 + 85.000 = 985.000đ, vì 40.000đ hỗ trợ không phải tiền khách đã nộp.

Giải phóng tồn chưa xuất và lượt đang giữ theo định danh đơn, mỗi tài nguyên đúng một lần. Nếu lệnh hoàn còn chờ, chưa được ghi “đã hoàn 945.000đ”; khoản đang chờ vẫn phải chiếm hạn mức hoàn để yêu cầu lặp không tạo khoản hoàn thứ hai.

### 8.2. Trả hàng sau giao là chính sách khác với sửa giỏ trước giao

Nhánh độc lập: O-17 đã giao đủ và khách đã trả 945.000đ. Theo **chính sách giả định đã được khách biết trong ca này**, trả hàng vì đổi ý sau giao được hoàn tiền ròng của hàng trả; phí giao thực hiện không được hoàn; hỗ trợ đã hưởng không bị thu hồi khi ngưỡng hàng giữ giảm; lượt đã dùng không được cấp lại. Đây không phải khẳng định về quy định áp dụng cho mọi trường hợp thực tế.

Khách trả B được chấp nhận:

```text
Hoàn B = 262.500đ
Tiền còn giữ = 945.000 − 262.500 = 682.500đ
Đối chiếu = A 437.500 + C 200.000 + phí khách đã trả 45.000
```

Khách trả tiếp đúng một A ở hồ sơ khác, sau khi khoản hoàn B đã hoàn thành:

```text
Hoàn thêm A-1 = 218.750đ
Tổng hoàn hàng = 262.500 + 218.750 = 481.250đ
Tiền còn giữ = 945.000 − 481.250 = 463.750đ
Đối chiếu = A-2 218.750 + C 200.000 + phí khách đã trả 45.000
```

Không tính lại A theo giá niêm yết 250.000đ; không giảm cả 40.000đ hỗ trợ thêm một lần trên từng hồ sơ trả. Hai lần trả là một lịch sử nối tiếp trong nhánh này, khác với các nhánh độc lập ở mục 7.

### 8.3. Hoàn phí cần căn cứ theo dịch vụ và sự cố cụ thể

Sự cố không giao được, giao một phần do bên bán, dịch vụ nhanh không được thực hiện, khách đổi ý sau giao và phụ phí đã phát sinh là các nguyên nhân khác nhau. Với mỗi nguyên nhân cần chốt:

- Khoản phí nào còn là nghĩa vụ của khách, khoản nào được hủy hoặc hoàn?
- Phần phí đó khách thực trả bao nhiêu sau hỗ trợ, đã có hồ sơ hoàn nào đang chờ hay hoàn thành?
- Hỗ trợ được bảo lưu, giảm tương ứng hay kết thúc theo chính sách nào?
- Có bồi hoàn riêng ngoài tiền khách đã trả không? Nếu có, đó là khoản bồi hoàn có căn cứ riêng, không giả làm hoàn phí giao gốc.

Phân bổ 25.455đ/14.545đ hỗ trợ theo kiện ở mục 6 giúp truy vết nhưng không đủ để kết luận “kiện hai không giao thì hoàn 20.000đ”. Cần xem phí thương mại đã cam kết, phần dịch vụ còn thực hiện và chính sách xử lý sự cố; không lấy chi phí đối tác hoặc giá trị phân bổ nội bộ làm quyền hoàn mặc định.

### 8.4. Đối soát phải tách bốn cột tiền

| Cột | Câu hỏi cần trả lời |
|---|---|
| Nghĩa vụ mới được chấp nhận | Sau thay đổi, khách thực sự phải trả bao nhiêu? |
| Thu thành công ròng theo các giao dịch thu | Đã thu thực tế bao nhiêu, không tính giao dịch thất bại? |
| Hoàn thành công | Đã thực sự trả lại khách bao nhiêu? |
| Hoàn đang xử lý đã được giữ hạn mức | Bao nhiêu đang chờ và không được tạo thêm lệnh trùng? |

Nếu thu thành công là T, hoàn thành công là H, hoàn đang xử lý là P và nghĩa vụ mới là N thì phần còn có thể tạo hoàn thêm trong ca chỉ giảm nghĩa vụ là `max(0, T − H − P − N)`. Đây là giới hạn tạo lệnh, không phải số “đã hoàn”. Các ví dụ phải đồng thời tuân thủ hạn mức của dòng/khoản phí và các nguồn thanh toán; không dùng một công thức tổng để hoàn vượt đúng nguồn hoặc hoàn lại một đơn vị hai lần.

## 9. Lượt hỗ trợ và lượng hàng cuối phải được phân xử nhất quán

### 9.1. Cạnh tranh một lượt cuối của cùng khách

Giả sử U-17 mở hai giỏ đủ điều kiện, tồn hàng đủ cho cả hai, nhưng tháng chỉ còn một lượt. Hai ý định đặt khác nhau I-17 và I-18 không được cùng nhận kết quả “đã giữ hỗ trợ 40.000đ”. Một ý định thắng quyền giữ; ý định còn lại phải nhận kết quả lượt không còn khả dụng tại mốc chấp nhận.

Có thể đề nghị giỏ thua dùng mức phí đầy đủ: với cấu hình giống G-17 là 985.000đ thay vì 945.000đ. Đây chỉ là **đề nghị mới**; không tạo đơn 985.000đ hoặc thu thêm 40.000đ khi khách mới đồng ý 945.000đ. Nếu khách không chấp nhận, không giữ tồn/lượt mồ côi cho đơn chưa thành.

### 9.2. Cạnh tranh sản phẩm cuối là một phép thử riêng

Giả sử hai khách khác nhau đều có lượt hợp lệ nhưng B chỉ còn một sản phẩm khả dụng. Mỗi giỏ đều cần B để đạt ngưỡng. Kết quả chỉ được có một đơn cam kết B. Khách thua không được giữ hỗ trợ theo giỏ có B nếu B không được chấp nhận, và quyền/lượt tạm giữ cho ý định thất bại phải được giải phóng đúng.

Không trộn ca này với ca một lượt cùng chủ thể rồi kết luận cứ thấy một đơn thắng là tất cả quy tắc đều đúng. Cần biết tài nguyên nào bị tranh chấp và quan sát cả tồn, lượt, đơn cùng số tiền của bên thua.

### 9.3. Cùng ý định gửi lại không phải đơn mới

I-17 gửi lại vì mạng chậm phải trả về chính kết quả hiện tại của O-17 hoặc trạng thái đang xử lý của I-17. Không tạo thêm đơn, giữ thêm B, giữ thêm lượt, áp thêm 40.000đ hoặc thu thêm 945.000đ. Nếu cùng khóa I-17 nhưng nội dung đổi từ địa chỉ Z1 sang Z2, không coi là bản lặp hợp lệ; cần phản hồi xung đột nội dung hoặc luồng thay đổi có phiên bản riêng.

Thực thi kỹ thuật có thể dùng các cơ chế khác nhau, nhưng tiêu chí nghiệp vụ phải nhìn thấy được: số đơn cam kết, lượng giữ, số lượt giữ/dùng, tiền đã thu/hoàn và kết quả trả lại cho khách đều nhất quán.

## 10. Hết hạn, thanh toán muộn và các trạng thái không được đánh đồng

Luồng khái quát cho P-GH-01:

```mermaid
flowchart TD
    A["Giỏ, hạng, địa chỉ và báo phí"] --> B{"Đủ điều kiện xét quyền?"}
    B -- "Chưa đủ dữ liệu" --> C["Hoàn tất dữ liệu hoặc chọn phương án khác"]
    B -- "Không đủ" --> D["Báo phí không hỗ trợ để khách quyết định"]
    B -- "Đủ" --> E["Kiểm tra và giữ lượt cùng điều kiện đặt"]
    E --> F{"Tồn và quyền đều chấp nhận?"}
    F -- "Không" --> G["Kết thúc ý định; giải phóng phần đã giữ"]
    F -- "Có" --> H["Đơn chờ trả; chốt hỗ trợ và hạn giữ"]
    H --> I{"Thu thành công trong hạn?"}
    I -- "Có" --> J["Chờ bàn giao; tiếp tục giữ lượt"]
    I -- "Hết hạn hoặc hủy hợp lệ" --> K["Kết thúc cam kết; giải phóng đúng một lần"]
    J --> L["Bàn giao lần đầu; dùng một lượt"]
    J --> M["Hủy trước bàn giao; xử lý tiền và giải phóng lượt"]
    K --> N["Nếu nhận thu muộn: đối soát riêng, không tự phục hồi"]
    L --> O["Trả hàng hoặc sự cố theo bản chốt và lịch sử"]
```

### 10.1. Khi kết quả thu đến sau hết hạn

Nhánh độc lập từ O-17 chưa thu: hết 15 phút, đơn đã kết thúc hợp lệ, tồn B và lượt được giải phóng. Sau đó có thông báo thu thành công 945.000đ; trong lúc đó B hoặc lượt đã được cam kết cho đơn khác.

Không tự đưa O-17 trở lại đã xác nhận theo nhãn “đã trả tiền”, vì không còn bảo đảm hàng và quyền cũ. Theo phương án mẫu của ca này, khoản thu muộn được ghi nhận vào đối soát, không bàn giao đơn hết hạn, và được hoàn lại 945.000đ qua một hồ sơ duy nhất. Nếu muốn chào đơn mới thì đó là đề nghị độc lập theo tình trạng thực tế, chỉ thực hiện khi khách chấp nhận; không vừa hoàn đơn cũ vừa lấy khoản cũ làm đã trả cho đơn mới.

Thông báo thu lặp không tạo thêm khoản thu mới trong sổ đơn; thông báo hoàn lặp không tạo thêm hoàn. Nếu chưa rõ thu có thực sự thành công, trạng thái là đang xác minh, không phán đoán thất bại rồi giải phóng tài nguyên tùy tiện khi một xác nhận hợp lệ đang được phân xử.

### 10.2. Hủy và bàn giao đồng thời phải có một kết quả được chấp nhận

Nếu một tác vụ hủy toàn bộ trước bàn giao và xác nhận bàn giao lần đầu đến gần nhau, không thể vừa trả lại lượt vừa để một đơn đã được giao tiếp tục hưởng lượt đó ngoài sổ. Phải xác định chuyển trạng thái nào có hiệu lực trước theo quy tắc phân xử của đơn, phản hồi kết quả còn lại là xung đột/không còn hợp lệ, và giữ bằng chứng trạng thái được chấp nhận.

Đơn COD có thể được chấp nhận và giữ quyền khi chưa thu tiền; theo P-GH-01, bàn giao lần đầu vẫn dùng lượt. “COD chưa thu” không đồng nghĩa đơn không có quyền hỗ trợ, và hủy một đơn COD chưa thu không tạo khoản hoàn tiền mặt. Quyền được hưởng, tình trạng lượt và tình trạng tiền là ba trục khác nhau.

## 11. Dữ liệu và tiêu chí nghiệm thu theo kết quả quan sát được

### 11.1. Sổ quyết định tối thiểu

| Nhóm dữ liệu | Nội dung cần truy vết | Dùng giải thích điều gì? |
|---|---|---|
| Đơn và ý định | Mã đơn, khóa ý định, bản giỏ/bản đề nghị được chấp nhận | Gửi lại có phải cùng giao dịch? |
| Quyền theo hạng | Chủ thể hưởng, kỳ hạng, chính sách, mốc xét | Vì sao dùng Vàng thay vì hạng hiện tại? |
| Khu vực và dịch vụ | Bản địa chỉ, vùng, nguồn/bản báo phí, dịch vụ | Vì sao Z1 được hỗ trợ khác Z2? |
| Hàng và nền xét | Đơn vị dòng, tiền ròng, tập loại trừ, tổng xét | Vì sao giỏ 900.000đ chỉ xét 700.000đ? |
| Phí và hỗ trợ | Cấu phần phí, nền hợp lệ, trần, hỗ trợ, khách trả | Vì sao không bằng 0đ dù được hưởng? |
| Lượt | Chủ thể, tháng, đơn giữ, hạn, trạng thái giữ/dùng/giải phóng | Có tiêu hai lượt hoặc dùng nhầm tháng? |
| Thay đổi | Nguyên nhân, đề nghị cũ/mới, chấp thuận và chênh lệch | Tại sao hủy B chỉ hoàn 222.500đ? |
| Thực hiện và tiền | Mốc bàn giao, thu thành công, hoàn chờ/hoàn thành | Tiền đã về khách chưa; còn được hoàn thêm bao nhiêu? |

Không yêu cầu người vận hành mở dữ liệu nhạy cảm không cần thiết mới hiểu được phí. Màn hình có thể hiển thị hạng dùng xét, vùng, nền tính, phần hỗ trợ và lý do; thông tin liên hệ/địa chỉ chi tiết chỉ cho vai trò cần thực hiện giao hoặc sửa sai.

### 11.2. Ma trận nghiệm thu

Mỗi ca dưới đây có điều kiện ban đầu riêng, trừ ca ghi rõ nối tiếp. Không cộng kết quả tồn hay tiền giữa các ca độc lập.

| Mã | Điều kiện và sự kiện | Kết quả quan sát được |
|---|---|---|
| AC01 | G-17, Vàng/Z1, còn lượt, đủ tồn | Nền 700.000đ; hỗ trợ 40.000đ; phí khách 45.000đ; tổng 945.000đ |
| AC02 | Vàng/Z1, nền 600.000đ, phí tiêu chuẩn 55.000đ, còn lượt | Đạt ngưỡng; hỗ trợ 40.000đ, không yêu cầu phải lớn hơn ngưỡng |
| AC03 | Cùng điều kiện AC02 nhưng nền 599.999đ | Không đạt; báo phí không hỗ trợ, không giữ lượt |
| AC04 | G-17 đổi vùng Z2 trước chấp nhận, cấu phần phí không đổi | Hỗ trợ 25.000đ; phí khách 60.000đ; tổng 960.000đ |
| AC05 | Hạng Bạc/Z1, nền chỉ 700.000đ | Không đạt ngưỡng 800.000đ; không dùng bảng Vàng |
| AC06 | Bạc/Z2, nền 900.000đ | Không áp dụng P-GH-01 ở vùng đó; không suy từ giỏ cao |
| AC07 | Địa chỉ thiếu dữ liệu phân vùng | Trạng thái chưa đủ dữ liệu; không xác nhận hỗ trợ; không đồng nhất ngoài vùng |
| AC08 | Địa chỉ không được dịch vụ phục vụ | Không chấp nhận phương án giao; không chỉ bỏ ưu đãi rồi nhận đơn không thể giao |
| AC09 | Vàng/Z1 đạt nền, phí tiêu chuẩn 25.000đ, không phụ phí | Hỗ trợ 25.000đ, khách trả phí 0đ; không giảm thêm vào hàng |
| AC10 | Phí tiêu chuẩn đã 0đ, không cấu phần hợp lệ khác | Hỗ trợ thực tế 0đ; không giữ lượt P-GH-01 |
| AC11 | G-17 thêm phụ phí nhanh tách riêng 20.000đ | Tổng phí 105.000đ; hỗ trợ 40.000đ; tổng đơn 965.000đ |
| AC12 | O-17 được tách hai kiện sau chấp nhận | Phí/hỗ trợ khách không đổi; tổng hỗ trợ 40.000đ, chỉ một lượt |
| AC13 | G-17 có F60 hợp lệ không cộng dồn và chọn F60 | Hỗ trợ 55.000đ; tổng 930.000đ; không giữ thêm lượt hạng |
| AC14 | Cùng U-17 tranh lượt cuối bằng hai ý định, hàng đủ | Chỉ một ý định giữ hỗ trợ; bên thua được đề nghị giá mới, không tự thu tăng |
| AC15 | Hai khách đủ quyền tranh một B cuối | Chỉ một đơn cam kết B; bên thua không giữ quyền/tồn mồ côi |
| AC16 | Gửi lại đúng I-17 và nội dung không đổi | Trả cùng O-17 hoặc trạng thái đang xử lý; không thêm đơn/giữ/thu/lượt |
| AC17 | Dùng lại I-17 nhưng đổi địa chỉ Z1 thành Z2 | Không lẫn với bản lặp; yêu cầu thay đổi hoặc báo xung đột nội dung |
| AC18 | Chấp nhận lúc Vàng còn hiệu lực; thu trong hạn sau xuống Bạc | Giữ hỗ trợ 40.000đ theo bản chốt; lượt thuộc tháng chấp nhận |
| AC19 | Đơn hết hạn, đã giải phóng; nhận khoản thu muộn 945.000đ hai lần thông báo | Không phục hồi đơn mất quyền; đối soát và một hồ sơ hoàn 945.000đ, không nhân đôi |
| AC20 | Nhánh khách hủy B trước bàn giao như mục 7.1 | Nghĩa vụ 722.500đ; duyệt hoàn 222.500đ; giải phóng lượt vì hỗ trợ về 0 |
| AC21 | Nhánh bên bán thiếu B, bảo lưu hỗ trợ như mục 7.1 | Nghĩa vụ 682.500đ; duyệt hoàn 262.500đ; lượt còn giữ cho đơn |
| AC22 | Khách hủy C như mục 7.2 | Nghĩa vụ 715.000đ; hoàn 230.000đ; hỗ trợ/lượt giữ nguyên một lần |
| AC23 | Đã giao, trả B rồi A-1 theo mục 8.2 | Hai khoản 262.500đ và 218.750đ; tổng 481.250đ; tiền ròng 463.750đ; không hoàn/thu hồi hỗ trợ lặp |
| AC24 | Hủy toàn bộ trước bàn giao, đã thu 945.000đ; yêu cầu lặp khi hoàn chờ | Một nghĩa vụ hoàn 945.000đ; tồn/lượt giải phóng một lần; chờ không bị ghi hoàn thành |

## Ví dụ hoàn chỉnh: sổ quyền giao của O-17 từ giỏ đến hai lần trả

### Dữ kiện và hợp đồng đầu ra

Ca chính này nối các dữ kiện G-17, bản chốt O-17 ở mục 5.2 và nhánh trả sau giao ở mục 8.2 thành **một lịch sử duy nhất**. Không cộng các phương án hủy B, hủy C, đổi vùng hay dùng F60 vào lịch sử này. Dùng P-GH-01, một địa chỉ Z1, H100 được cộng hưởng; A-1/A-2 mỗi đơn vị ròng 218.750đ, B-1 ròng 262.500đ, C-1 ròng 200.000đ nhưng bị loại khỏi nền. Nền đủ điều kiện là 700.000đ; hàng 900.000đ; phí tiêu chuẩn 55.000đ, cồng kềnh 30.000đ; hỗ trợ 40.000đ; khách trả phí 45.000đ và cả đơn 945.000đ.

Chấp nhận lúc 23:58 ngày 30/06/2027 UTC+7; hạn giữ đến 00:13 ngày 01/07/2027, không coi mốc hết hạn là còn trong hạn. Hạng Vàng kết thúc lúc 00:00. Kho phục vụ có đủ A:2, B:1, C:1 cho ca này; lượng B khả dụng chỉ có một đơn vị trước khi chấp nhận. Thu thành công lúc 00:02. Kiện K1 chứa hai A, kiện K2 chứa B/C; bản phí thương mại không đổi. Chính sách trả sau giao bảo lưu hỗ trợ, không hoàn phí đã thực hiện và không cấp lại lượt đã dùng như mục 8.2.

Đầu ra nghiệp vụ phải gồm bản quyết định quyền GH-O17, liên kết I-17/V3/O-17, sổ lượt U-17/06-2027, nghĩa vụ giao gắn hai kiện và sổ thu/hoàn. Bản quyết định giữ đủ căn cứ ở mục 11.1, không chỉ một cờ miễn phí. Trong bảng dưới, T là thu thành công, H là hoàn thành công, P là hoàn đã giữ hạn mức nhưng chưa có kết quả, N là nghĩa vụ còn giữ sau thay đổi được chấp nhận; tất cả bằng đồng.

| Mốc | Sự kiện được chấp nhận | Quyền, lượt và hàng | Kết quả tiền phải đối chiếu |
|---|---|---|---|
| CS00 | Xem G-17/V3 lúc 23:57 | Vàng/Z1 dự kiến; lượt tháng 06 khả dụng; chưa giữ hàng hay lượt | Báo dự kiến 945.000đ; T/H/P = 0/0/0; chưa ghi đã thu |
| CS01 | Chấp nhận I-17 lúc 23:58 thành O-17 | GH-O17 chốt P-GH-01, hỗ trợ 40.000đ; giữ một lượt tháng 06 và A:2/B:1/C:1; B khả dụng còn 0 | N = 945.000; T/H/P = 0/0/0; hạn giữ 00:13 |
| CS02 | Nhận lại đúng I-17/V3 lúc 00:01 | Trả O-17 dù khách hiện Bạc; không thêm giữ hoặc thêm lượt | N vẫn 945.000; chưa tự tạo khoản thu |
| CS03 | Xác nhận thu 945.000đ lúc 00:02 | Thu trong hạn bảo toàn GH-O17; tiếp tục giữ để giao, lượt chưa dùng | T/H/P = 945.000/0/0; không thu thêm theo hạng Bạc |
| CS04 | Bàn giao K1 rồi K2 và xác nhận khách nhận đủ | K1 chuyển một lượt tháng 06 từ giữ sang dùng; K2 không dùng thêm; xuất đúng A:2/B:1/C:1, không còn giữ cho lượng đã xuất | N vẫn 945.000; phí khách vẫn 45.000; không nhân hỗ trợ theo hai kiện |
| CS05 | Chấp nhận trả B-1 theo R-B17, gửi lệnh HT-B17 | Quyền hỗ trợ được bảo lưu, lượt vẫn đã dùng; B nhận vào khu kiểm tra, không tự tăng tồn bán được | N = 682.500; T/H/P = 945.000/0/262.500; chưa ghi đã hoàn |
| CS06 | HT-B17 thành công, thông báo đến hai lần | Chỉ hoàn nghĩa vụ B-1 một lần; không khôi phục lượt | T/H/P = 945.000/262.500/0; tiền ròng 682.500 |
| CS07 | Chấp nhận trả A-1 theo R-A17, gửi HT-A17 | Còn A-2/C-1 ở khách; nhận A-1 riêng, không trả lại cả dòng hai A; lượt vẫn dùng một lần | N = 463.750; T/H/P = 945.000/262.500/218.750 |
| CS08 | HT-A17 thành công | Hai hồ sơ trả kết thúc theo từng đơn vị; không thu hồi thêm 40.000đ hoặc cấp lại lượt | T/H/P = 945.000/481.250/0; tiền ròng 463.750 = A-2 218.750 + C 200.000 + phí 45.000 |

Mốc 00:13 là hạn chờ thu cho đơn chưa thanh toán. Sau CS03 đã thu đủ hợp lệ trong hạn, đơn chuyển sang chờ thực hiện và tiếp tục giữ hàng/lượt theo bản chốt; tác vụ hết hạn chờ thu không được giải phóng chúng lúc 00:13 như thể chưa thu.

Lúc CS05 hoặc CS07, giới hạn tạo thêm hoàn cho nghĩa vụ đã duyệt bằng 0: CS05 là 945.000 − 0 − 262.500 − 682.500; CS07 là 945.000 − 262.500 − 218.750 − 463.750. Đây không phải kết luận rằng khách không có quyền nhận tiền; tiền của họ đã nằm trong hồ sơ đang xử lý. Chỉ kết quả thành công mới chuyển P sang H. Một khoản thất bại phải được đối soát và xử lý theo chính hồ sơ, không tạo một hồ sơ mới chỉ vì giao diện chờ lâu.

### Vì sao chọn cấu trúc này?

1. **Chốt nguồn quyền và tiền trên một quyết định:** GH-O17 giải thích đồng thời hạng tại 23:58, nền A/B, vùng Z1, trần và 45.000đ khách trả. Nhờ đó không lấy Bạc hiện tại hoặc bản đồ vùng mới để tính lại lời hứa cũ.
2. **Đặt lượt ở cấp đơn thương mại và kỳ chấp nhận:** việc K1 bàn giao sang tháng 07 chỉ chuyển trạng thái của lượt tháng 06. Kiện K2 hay thông báo bàn giao lặp không tiêu quyền tháng 07 hoặc cấp thêm ngân sách.
3. **Tách lượng xuất/nhận trả khỏi quyết toán:** một B nhận về chưa chắc bán lại được; hoàn B không phục hồi hai A hoặc cả bộ hàng. Ngược lại, chờ kiểm tra hàng không được dùng để tự đổi 262.500đ đã duyệt thành giá niêm yết.
4. **Giữ hạn mức cho hoàn đang chờ:** HT-B17/HT-A17 cùng định danh đơn vị và nghĩa vụ cho phép hai màn hình nhìn cùng kết quả. Cách này ngăn khoản đang chờ bị coi là chưa làm gì rồi phát sinh lệnh hoàn thêm.

### Bộ nghiệm thu Given–When–Then cho sản phẩm mẫu

Các ca CS-G1 đến CS-G6 bám lịch sử chính; CS-G7 và CS-G8 là nhánh độc lập, bắt đầu từ mốc được nêu, không cộng tiền hoặc tồn vào CS08.

| Mã | Given — điều kiện | When — sự kiện | Then — kết quả kiểm chứng |
|---|---|---|---|
| CS-G1 | G-17/V3 còn đủ hàng/lượt, Vàng còn hiệu lực lúc 23:58 | I-17 được chấp nhận | Một O-17, một GH-O17; nền 700.000đ, hỗ trợ 40.000đ, tổng 945.000đ; giữ đúng A:2/B:1/C:1 và một lượt tháng 06 |
| CS-G2 | O-17 đã chốt; hạng đã sang Bạc | Nhận lại I-17/V3 và thu 945.000đ trong hạn | Trả cùng đơn; ghi một khoản thu; không xét lại ngưỡng Bạc, không tăng giữ hay lượt |
| CS-G3 | O-17 thu đủ, cửa hàng tách hai kiện cùng nghĩa vụ | K1 và K2 lần lượt bàn giao | Chỉ lần bàn giao đầu chuyển một lượt sang dùng; tổng hỗ trợ 40.000đ, phí khách 45.000đ; lượng đã xuất không còn nằm trong giữ |
| CS-G4 | Đã giao đủ, R-B17 được nhận trả đúng B-1 | HT-B17 đã gửi và yêu cầu bị lặp | N = 682.500đ, P = 262.500đ, H = 0đ; không có khoản hoàn thứ hai và không hoàn phí 45.000đ |
| CS-G5 | HT-B17 đang xử lý | Hai thông báo thành công cùng giao dịch tới | H = 262.500đ, P = 0đ một lần; lượt tháng 06 vẫn đã dùng |
| CS-G6 | Hoàn B thành công; A-1 được nhận trả hợp lệ | HT-A17 thành công | Hoàn thêm 218.750đ; H lũy kế 481.250đ, tiền ròng 463.750đ; không trừ hỗ trợ thêm lần nữa |
| CS-G7 | Nhánh thay cho CS03 trở đi: chưa thu, đến 00:13 đã hết hạn hợp lệ và giải phóng; B thuộc giao dịch khác | Khoản thu muộn 945.000đ được xác nhận, thông báo lặp | Không phục hồi O-17; ghi một khoản thu muộn và một hồ sơ hoàn 945.000đ; chờ vẫn là P, không chiếm lại B/lượt |
| CS-G8 | Nhánh thay cho CS04: đã thu đủ, chưa bàn giao, khách chấp nhận hủy B và xét lại ngưỡng như mục 7.1 | Duyệt thay đổi và gửi hoàn | N = 722.500đ; hoàn chờ 222.500đ; giải phóng B và lượt do hỗ trợ về 0, không áp kết quả sau giao 262.500đ |

Nếu yêu cầu hủy của CS-G8 và bàn giao đầu tới đồng thời, phải có một chuyển trạng thái được chấp nhận làm căn cứ. Hủy thắng thì không bàn giao B và không dùng lượt vừa giải phóng. Bàn giao thắng thì yêu cầu không còn là hủy trước giao; phải trả kết quả xung đột hoặc chuyển sang đề nghị trả sau giao phù hợp, không ghi cả hai kết quả thắng. Khi chưa xác định được kết quả, thể hiện đang phân xử thay vì khẳng định đã hoàn và đã dùng lượt cùng lúc.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả trong giao dịch | Cách sửa đặc tả |
|---|---|---|
| Chỉ có cờ miễn phí theo hạng | Khách Vàng ở ngoài vùng vẫn bị hứa miễn phí | Lưu kết quả giao của hạng, giỏ, vùng, dịch vụ và lượt |
| Lấy tổng đơn có phí để xét ngưỡng | Phí cao tự giúp đơn đạt miễn phí | Định nghĩa nền xét bằng tiền ròng hàng hợp lệ |
| Tính C bị loại vào nền | G-17 bị giải thích sai là xét 900.000đ | Lưu tập dòng/đơn vị đóng góp và lý do loại |
| Trừ hỗ trợ giao vào nền xét của chính nó | Kết quả có thể tự đảo đủ/không đủ | Tách lớp giảm hàng khỏi lớp hỗ trợ phí |
| Áp trần lên cả phụ phí cồng kềnh/nhanh | Hỗ trợ nhầm khoản bị loại | Tách cấu phần phí và nền hỗ trợ rõ ràng |
| Nhân trần theo số kiện nội bộ | Tách kho làm giảm phí thêm dù khách không đổi đơn | Ràng trần và lượt với đơn vị thương mại đã chấp nhận |
| Tra hạng/vùng hiện tại để tính lại đơn cũ | Đơn đã chốt bị thu thêm hoặc đổi quyền sau đó | Dùng bản chốt, chỉ điều chỉnh theo sự kiện được phép |
| Chọn F60 nhưng vẫn giữ lượt hạng | Khách mất quyền chưa hưởng | Chỉ giữ tài nguyên của phương án thực sự được chấp nhận |
| Chốt hỗ trợ trước khi giữ hàng cần cho ngưỡng | Có lượt nhưng không có B để thực hiện giỏ đã hứa | Kết quả chấp nhận phải nhất quán cả hàng, quyền và tiền |
| Xử lý gửi lại như ý định mới | Nhân đơn, giữ tồn/lượt hoặc thu tiền lặp | Liên kết ý định với kết quả và kiểm tra nội dung/bản đề nghị |
| Hủy B luôn hoàn toàn bộ 262.500đ | Bỏ tác động đổi nghĩa vụ phí trong nhánh khách chủ động hủy | Tính chênh giữa nghĩa vụ cũ/mới và giải thích từng lớp |
| Thu hồi hỗ trợ sau giao bất kể nguyên nhân | Khách bị khấu trừ ngoài chính sách hoặc mỗi hồ sơ trừ một lần | Tách sửa giỏ, lỗi bên bán và trả sau giao; dùng quy tắc đã chốt |
| Hoàn cả 85.000đ phí gốc khi khách chỉ trả 45.000đ | Trả lại cả phần hỗ trợ không từng thu | Giới hạn theo phí khách thực trả, lịch sử và chính sách sự cố |
| Gộp thu/hoàn chờ với thành công; tự phục hồi đơn vì thu muộn | Hoàn hoặc cấp quyền vượt thực tế | Tách trạng thái tài nguyên, đơn và tiền; phân xử kết quả muộn có đối soát |

## Bài thực hành

### Bài 1. Đọc điều kiện thay vì nhìn nhãn hạng

Dùng P-GH-01. Mọi khách còn lượt, đủ tồn, một địa chỉ hợp lệ; không có phụ phí trừ khi nêu. Các ca độc lập:

1. Vàng/Z1 có 650.000đ hàng hợp lệ trước mã, mã hàng giảm 70.000đ trên đúng tập đó, phí tiêu chuẩn 50.000đ. Có được hỗ trợ không, phí khách trả bao nhiêu?
2. Vàng/Z2 có nền sau giảm 600.000đ, phí tiêu chuẩn 20.000đ, phụ phí 15.000đ không được hỗ trợ. Tính mức hỗ trợ và phí khách trả.
3. Bạc/Z1 có nền 800.000đ, phí tiêu chuẩn 18.000đ. Tính hỗ trợ; nếu chỉ có 799.999đ thì đổi gì?
4. Vàng có nền 900.000đ nhưng địa chỉ chưa phân vùng. Viết kết quả được phép hiển thị, và một kết quả không được phép hiển thị.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Nền = 650.000 − 70.000 = 580.000đ, không đạt 600.000đ. Hỗ trợ 0đ, khách trả phí 50.000đ. Nhãn Vàng không thay cho điều kiện giỏ.
2. Đạt đúng biên. Hỗ trợ min(20.000, 25.000) = 20.000đ; phí trước hỗ trợ 35.000đ; khách trả 15.000đ. Không dùng 5.000đ trần còn dư để giảm phụ phí.
3. Với 800.000đ: đạt, hỗ trợ min(18.000, 20.000) = 18.000đ, phí khách 0đ. Với 799.999đ: không đạt, hỗ trợ 0đ, phí khách 18.000đ.
4. Được hiển thị “Cần hoàn tất địa chỉ để xác nhận hỗ trợ phí giao”; chưa chốt quyền hoặc giữ lượt. Không được hiển thị “Đã miễn phí giao hàng” hoặc coi thiếu dữ liệu là chắc chắn ngoài vùng. Nếu đưa phương án trả phí đầy đủ thì đó phải là đề nghị rõ ràng mà khách chủ động chấp nhận.

</details>

### Bài 2. So sánh hai nguyên nhân hủy trước bàn giao

Một đơn Q độc lập có A tiền ròng 500.000đ, B 200.000đ; cả hai đóng góp ngưỡng. Khách Vàng/Z1, còn lượt, phí tiêu chuẩn 60.000đ, không phụ phí. Đơn đã thu đủ và chưa bàn giao. Không tính lại giảm hàng hóa; phí tiêu chuẩn không đổi khi bỏ B.

1. Tính tiền hàng, hỗ trợ, phí khách và số đã thu của Q.
2. Khách chủ động hủy B, đã đồng ý quy tắc xét lại ngưỡng trước bàn giao. Tính nghĩa vụ mới, số hoàn và trạng thái lượt.
3. Trong nhánh độc lập, cửa hàng thiếu B và bảo lưu hỗ trợ đã cam kết. Tính lại các kết quả của câu 2.
4. Với nhánh câu 2, lệnh hoàn đã gửi nhưng chưa có kết quả. Khách gửi lại yêu cầu cùng mã. Cần quan sát gì để xác nhận không hoàn lặp?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Tiền hàng 700.000đ; hỗ trợ min(60.000, 40.000) = 40.000đ; khách trả phí 20.000đ; đã thu 720.000đ.
2. Nền còn 500.000đ, mất điều kiện. Nghĩa vụ mới 500.000 + 60.000 = 560.000đ; duyệt hoàn 720.000 − 560.000 = 160.000đ. Lượt đang giữ được giải phóng vì không còn hỗ trợ, B được giải phóng tồn một lần. Không nói giá B tự đổi thành 160.000đ; B vẫn có tiền ròng 200.000đ, nhưng phí khách chịu tăng 40.000đ ở phương án mới.
3. Nghĩa vụ mới 500.000 + 60.000 − 40.000 = 520.000đ; duyệt hoàn 200.000đ. Lượt vẫn giữ cho hỗ trợ 40.000đ trên đơn còn thực hiện. Không cộng thêm hoàn 160.000đ của nhánh câu 2.
4. Chỉ một hồ sơ/lệnh cho nghĩa vụ hoàn 160.000đ; P đang xử lý chiếm đủ 160.000đ nên không tạo thêm. Sổ thu vẫn 720.000đ, H thành công vẫn 0đ cho tới xác nhận thật. Yêu cầu lặp trả lại chính hồ sơ/trạng thái cũ; tồn B và lượt không bị giải phóng thêm lần thứ hai.

</details>

### Bài 3. Một lượt cuối, tách kiện và hoàn nối tiếp

Một đơn R độc lập của khách Vàng/Z1 có hai đơn vị D, mỗi đơn vị tiền ròng 300.000đ; cả hai thuộc tập xét. Phí tiêu chuẩn 55.000đ, không phụ phí. Khách còn đúng một lượt và hàng đủ. Hai tab gửi cùng ý định I-R, cùng bản giỏ, rồi cửa hàng tách hai kiện mỗi kiện một D. Bản phí thương mại không đổi. Khách thanh toán và đã nhận đủ hàng.

Chính sách trả sau giao của R giống mục 8.2: hoàn tiền ròng hàng được nhận trả, không hoàn phí đã thực hiện, không thu hồi hỗ trợ, không cấp lại lượt.

1. Tính số tiền khách trả và số lượt bị giữ/sử dụng; yêu cầu lặp từ tab hai được trả kết quả gì?
2. Sau tách hai kiện, có được áp hỗ trợ 40.000đ cho từng kiện không? Nếu chi phí hãng vận chuyển cao hơn dự kiến, có tự tăng khoản phải thu khách không?
3. Khách trả D-1, hồ sơ hoàn 300.000đ đang chờ. Nhân viên khác nhận yêu cầu lặp của chính hồ sơ đó. Tính hạn mức hoàn thêm cho cùng nghĩa vụ; nêu trạng thái tiền đúng.
4. Khi hoàn D-1 đã thành công, khách trả tiếp D-2 bằng hồ sơ hợp lệ mới. Tính tổng hoàn hàng và số tiền cửa hàng còn giữ; quyền lượt kết thúc thế nào?
5. Thay toàn bộ lịch sử từ bước thanh toán bằng một nhánh độc lập: đơn chưa trả đã hết hạn và tài nguyên được giải phóng; sau đó nhận khoản thu muộn bằng số tiền câu 1. Đề xuất kết quả không làm nhân tài nguyên hoặc tiền.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Nền 600.000đ đạt; hỗ trợ 40.000đ; phí khách 15.000đ; phải trả 615.000đ. I-R chỉ có một kết quả đơn, một lần giữ lượt; bàn giao lần đầu dùng một lượt. Tab hai nhận chính đơn hoặc trạng thái đang xử lý của I-R, không thêm một đơn hay lượt.
2. Không. Tổng hỗ trợ vẫn 40.000đ cho cùng bản phí thương mại; khách vẫn trả phí 15.000đ. Chi phí của cửa hàng không tự biến thành khoản đã được khách đồng ý. Nếu cần thay đổi thương mại phải có căn cứ, phương án và chấp thuận phù hợp, không âm thầm tăng tiền.
3. Với T = 615.000đ, H = 0đ, P = 300.000đ, nghĩa vụ còn giữ N = 315.000đ, hạn mức hoàn thêm tổng là max(0, 615.000 − 0 − 300.000 − 315.000) = 0đ. Hồ sơ đang chờ, chưa ghi đã hoàn. Cùng đơn vị D-1 và cùng hồ sơ không phát sinh lệnh khác.
4. Hoàn thêm 300.000đ cho D-2; tổng hoàn hàng 600.000đ; cửa hàng còn giữ 15.000đ phí khách thực trả đã thực hiện. Lượt vẫn đã dùng một lần, không tự trả lại vì trả hết hàng sau giao; không hoàn 55.000đ phí trước hỗ trợ hoặc thêm 40.000đ hỗ trợ.
5. Không phục hồi đơn hết hạn hoặc giữ lại hàng/lượt vốn có thể đã thuộc giao dịch khác. Ghi nhận một khoản thu muộn 615.000đ cần đối soát; theo phương án mẫu, tạo một hồ sơ hoàn 615.000đ và chỉ ghi hoàn thành khi có xác nhận. Thông báo thu/hoàn lặp chỉ cập nhật chính giao dịch đó. Một đơn mới cần đề nghị và chấp thuận mới theo hàng, vùng, hạng và lượt thực tế; không dùng đồng thời khoản cũ cho đơn mới trong khi vẫn hoàn khoản ấy.

</details>

### Bài 4. Thiết kế lượt theo vùng khi thay đổi đơn và hoàn còn chờ

Tình huống độc lập Q-29 dùng P-GH-01. Khách U-29 hạng Vàng, một địa chỉ Z2, còn một lượt tháng 09/2027. Giỏ gồm D-1/D-2, mỗi đơn vị tiền ròng 400.000đ thuộc tập xét; E-1 tiền ròng 200.000đ, hàng cồng kềnh không góp ngưỡng. Không có mã hay khoản giảm khác. Báo phí tiêu chuẩn 30.000đ, phụ phí E 20.000đ; trả trước, hạn giữ 15 phút. Tồn đủ cho cả hai ý định ở câu 2 để chỉ cô lập tranh lượt, không tranh hàng.

Khách được phép hủy một D trước bàn giao, đã chấp nhận việc xét lại ngưỡng. Khi ấy phí tiêu chuẩn và phụ phí E vẫn giữ nguyên; không tính lại tiền ròng đơn vị. Mỗi câu ghi rõ nối tiếp hay thay thế để không cộng hai nhánh.

1. Lập bảng nền xét, hỗ trợ, phí khách trả và nghĩa vụ ban đầu; xác định khi nào lượt giữ chuyển sang dùng.
2. Hai ý định khác nhau I-Q1/I-Q2 cùng xin lượt cuối cho cấu hình trên. Nêu kết quả thắng/thua và số tiền đề nghị nếu bên thua không dùng hỗ trợ. Khách chỉ mới đồng ý giá có hỗ trợ; viết điều kiện để có thể đặt ở giá mới.
3. Nối tiếp ý định thắng đã thu đủ nhưng chưa bàn giao: khách hủy D-2 theo chính sách nêu trên. Tính nghĩa vụ mới, hoàn được duyệt, lượng cần giải phóng và trạng thái lượt.
4. Nối tiếp câu 3: khoản hoàn đang chờ và nhân viên thứ hai nhận đúng yêu cầu lặp; cửa hàng sau đó tách D-1/E-1 thành hai kiện. Viết ít nhất bốn tiêu chí Given–When–Then cho gửi lại, hoàn chờ, tách kiện và xác nhận hoàn thành công; chốt tiền ròng khi hoàn xong.
5. Nhánh độc lập thay toàn bộ câu 3–4: ý định thắng chưa thu đã hết hạn hợp lệ, tài nguyên được giải phóng và một đơn khác đang dùng lượt. Sau đó nhận khoản thu muộn bằng nghĩa vụ ban đầu hai lần thông báo. Đề xuất sổ tiền/lượt cuối, gồm cả lúc đang chờ hoàn và khi hoàn thành.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. Nền xét = 400.000 × 2 = 800.000đ, không cộng E. Vàng/Z2 đạt 600.000đ; hỗ trợ min(30.000, 25.000) = 25.000đ. Tiền hàng 1.000.000đ, phí trước hỗ trợ 50.000đ, khách trả phí 25.000đ, nghĩa vụ 1.025.000đ. Giữ một lượt lúc chấp nhận nhất quán; thu tiền không tự dùng lượt; chỉ bàn giao đầu mới dùng nếu đơn còn hưởng hỗ trợ.
2. Chỉ một ý định giữ được lượt; bên thua không được ghi đã hưởng hoặc giữ tài nguyên mồ côi. Giá không hỗ trợ là 1.000.000 + 50.000 = 1.050.000đ. Đây là đề nghị mới tăng 25.000đ, cần khách chủ động chấp nhận bản giá và điều kiện mới trước khi đặt/thu; không âm thầm tạo đơn giá ấy. Cùng I-Q1 gửi lại không phải ứng viên thứ ba.
3. Hàng còn 400.000 + 200.000 = 600.000đ nhưng nền hợp lệ chỉ 400.000đ, mất ngưỡng. Hỗ trợ về 0; nghĩa vụ N = 600.000 + 50.000 = 650.000đ. Hoàn 1.025.000 − 650.000 = 375.000đ, không phải toàn bộ 400.000đ giá D-2. Giải phóng một D chưa xuất và lượt đang giữ của đúng Q-29 vì hỗ trợ không còn; E và D-1 tiếp tục được giữ để thực hiện. Không giải phóng lượt đang thuộc đơn khác.
4. Một bộ tiêu chí đạt yêu cầu:
   - Given I-Q1 đã chấp nhận, When nhận đúng I-Q1 cùng bản, Then trả Q-29/trạng thái hiện tại, không thêm đơn, thu hoặc lượt.
   - Given T = 1.025.000, H = 0, P = 375.000, N = 650.000, When cùng yêu cầu hủy được nhận lại, Then hạn mức hoàn thêm = 0, chỉ một hồ sơ đang chờ; không gọi đó là đã hoàn.
   - Given thay đổi câu 3 đã chốt hỗ trợ 0, When tách D-1/E-1 hai kiện, Then tổng phí khách vẫn 50.000đ, nghĩa vụ 650.000đ; không xét mới theo kiện, không giữ/dùng lại lượt đã giải phóng.
   - Given đúng hồ sơ hoàn 375.000đ đang xử lý, When xác nhận thành công đến lặp, Then H = 375.000, P = 0 một lần; tiền ròng = 650.000đ = D-1 400.000 + E 200.000 + phí 50.000. Bàn giao sau đó không dùng lượt hỗ trợ của Q-29 vì không còn hỗ trợ.
5. Không khôi phục Q-29 hay thu hồi lượt của đơn khác. Ghi đúng một khoản thu muộn T = 1.025.000đ; nghĩa vụ đơn hết hạn N = 0. Theo phương án mẫu, một hồ sơ hoàn P = 1.025.000đ, H = 0 khi đang chờ, không tạo thêm hồ sơ do thông báo lặp. Khi thành công: H = 1.025.000đ, P = 0, tiền ròng 0đ; tài nguyên của Q-29 đã giải phóng vẫn không được phục hồi. Nếu chào đơn mới thì cần một đề nghị và chấp thuận riêng, không vừa hoàn khoản cũ vừa lấy khoản ấy làm đã thanh toán cho đơn mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao Vàng, đủ tiền hàng và địa chỉ giao hợp lệ vẫn có thể chưa được xác nhận hỗ trợ?
2. Vì sao không được trừ hỗ trợ giao vào chính nền tiền đang dùng xét ngưỡng của nó?
3. Một đơn chấp nhận trong tháng 06, bàn giao trong tháng 07, có nhất thiết dùng lượt tháng 07 không? Cần căn cứ nào?
4. Vì sao có thể phải hoàn 222.500đ khi hủy B trước bàn giao nhưng hoàn 262.500đ khi trả B sau giao trong bài này?
5. Phân bổ hỗ trợ 25.455đ/14.545đ cho hai kiện có đủ để kết luận số hoàn phí khi một kiện lỗi không?
6. Nếu khoản hoàn chưa có kết quả mà khách gửi lại, điều gì ngăn một khoản hoàn thứ hai? Nếu sau đó thu muộn đến thì có tự khôi phục lượt không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Còn phải kiểm tra phiên bản chương trình, tập hàng hợp lệ, dịch vụ/cấu phần phí và lượt khả dụng, đồng thời chấp nhận được hàng cần cho bản giỏ. Nhãn hạng và địa chỉ đầy đủ không chứng minh tồn/lượt đã thuộc khách; kết quả trước chấp nhận chỉ là dự kiến.
2. Nền xét được định nghĩa trước hỗ trợ phí. Tự trừ khoản đang xét tạo điều kiện vòng tròn, có thể làm ưu đãi tự mất hiệu lực. G-17 dùng 700.000đ A/B sau H100, không dùng 660.000đ sau trừ hỗ trợ 40.000đ.
3. Không. P-GH-01 ràng kỳ lượt theo tháng chấp nhận bằng UTC+7. Cần truy mốc chấp nhận, kỳ lượt và bản chính sách đã chốt; bàn giao chỉ chuyển giữ sang dùng trên chính lượt tháng 06, không mở lại quyết định kỳ.
4. Hai kết quả thuộc hai chính sách và thời điểm khác nhau đã khai báo. Hủy chủ động trước giao cho xét lại ngưỡng nên nghĩa vụ phí tăng 40.000đ; trả sau giao bảo lưu hỗ trợ và chỉ hoàn 262.500đ tiền ròng B. Không được chọn số có lợi cho cửa hàng mà bỏ nguyên nhân hoặc ghép hai nhánh.
5. Không. Đây là phân bổ đối soát bảo toàn tổng, không tự tạo quyền hoàn. Còn phải xác định nghĩa vụ dịch vụ còn lại, nguyên nhân sự cố, phần phí khách thực trả và chính sách bảo lưu/hoàn tương ứng; chi phí hãng vận chuyển cũng không thay cho các căn cứ đó.
6. Nghĩa vụ hoàn và đơn vị được trả phải gắn một hồ sơ; khoản P đang xử lý giữ hạn mức nên không bị coi là chưa hoàn gì để cấp lệnh mới. Chỉ xác nhận thật chuyển P sang H. Khoản thu muộn cần đối soát riêng theo đơn và tài nguyên thực tế, không tự phục hồi lượt/hàng đã giải phóng hoặc đang thuộc giao dịch khác.

</details>

## Checklist nghiệm thu

- [ ] Có bảng điều kiện giao của hạng, vùng, tập hàng, dịch vụ và lượt; phân biệt không đủ điều kiện với chưa đủ dữ liệu.
- [ ] Đối chiếu nền G-17 là 700.000đ sau H100, loại C/phí/quà và không trừ hỗ trợ vào nền của chính nó.
- [ ] Thử hai biên 599.999đ và 600.000đ với cùng các điều kiện khác.
- [ ] Tách được phí tiêu chuẩn, cồng kềnh và nhanh; hỗ trợ không vượt nền phí hợp lệ hoặc trần hạng–vùng.
- [ ] Lưu bản giỏ, địa chỉ/vùng, báo phí, chính sách, hạng và mốc khách chấp nhận, không chỉ nhãn miễn phí.
- [ ] Kiểm chứng mốc giữ/dùng/giải phóng lượt, kỳ tháng UTC+7 và hạn giữ khi qua đổi hạng/đổi tháng.
- [ ] Thử riêng một lượt cuối cùng chủ thể và một B cuối giữa hai khách; quan sát cả kết quả bên thua và tài nguyên được giải phóng.
- [ ] Gửi lại cùng ý định không thêm đơn/giữ/thu; cùng khóa khác địa chỉ phải phát hiện xung đột nội dung.
- [ ] Tách đơn thành nhiều kiện không nhân trần/lượt hoặc tự tăng phí khách theo chi phí nội bộ.
- [ ] Đối chiếu riêng hủy B chủ động, lỗi thiếu hàng, hủy C và đổi vùng; mọi thay đổi tăng tiền đều có bản đề nghị/chấp thuận phù hợp.
- [ ] Trả B rồi A-1 sau giao khớp hoàn lũy kế 481.250đ và tiền ròng 463.750đ; không hoàn phần hỗ trợ chưa thu.
- [ ] Hoàn đang chờ chiếm hạn mức, thông báo thành công lặp chỉ ghi một lần, thu muộn sau hết hạn không phục hồi tài nguyên.

## Ghi nhớ

Phân tích đúng miễn phí giao hàng là nối được **điều kiện quyền → phần phí được hỗ trợ → cam kết trên đơn → thay đổi nghĩa vụ → tiền và lượt thực tế**. Khi mỗi kết quả giải thích được bằng đúng bản giỏ, hạng, vùng và lịch sử, hệ thống mới tránh được cả hứa sai với khách lẫn cấp hoặc thu hồi quyền hai lần.

## Tài liệu tham khảo

Các nguồn dưới đây dùng đối chiếu cách mô tả điều kiện và các lớp giảm/hoàn trên một nền tảng thực tế, không phải căn cứ để coi P-GH-01 là chính sách Shopify hoặc áp mặc định cho mọi cửa hàng.

1. [Shopify Help Center — Free shipping discounts](https://help.shopify.com/en/manual/discounts/discount-types/free-shipping). Tra cứu các chiều điều kiện như vùng áp dụng, khách đủ quyền, ngưỡng mua và giới hạn sử dụng; phân biệt yêu cầu tiền mua với điều kiện phí giao.
2. [Shopify Help Center — Combining discounts](https://help.shopify.com/en/manual/discounts/discount-combinations). Tra cứu phân loại giảm hàng/đơn/phí giao, điều kiện cộng hưởng và thứ tự tính; dùng làm câu hỏi đối chiếu khi đặc tả H100 đi cùng hỗ trợ giao.
3. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Tra cứu hoàn từng phần, hoàn phí giao và lịch sử số tiền khả dụng; phân biệt quyết định hoàn tiền với thao tác nhận hàng về tồn.

