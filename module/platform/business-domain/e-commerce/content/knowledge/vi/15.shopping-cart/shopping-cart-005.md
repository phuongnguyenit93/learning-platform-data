# Xử lý tăng giảm số lượng, xóa dòng và khôi phục dòng vừa xóa

> **Trọng tâm bài học:** Đặc tả tăng giảm lượng, xóa và khôi phục theo đúng ý định, phiên bản cùng tập dòng bị ảnh hưởng để lượng, tiền và quyền luôn nhất quán. **Nguyên tắc cốt lõi:** Khôi phục chỉ xin nhận lại nội dung đã xóa theo điều kiện hiện tại, không lấy lại giá hay tồn cũ; một yêu cầu gửi lại không được sửa giỏ, giữ quyền hoặc hoàn tiền lần thứ hai.

## Mục tiêu học tập

- Phân biệt lượng đích, lượng chênh, xóa, bỏ chọn và khôi phục một lần xóa bằng kết quả quan sát được.
- Tính lại nền mã, phân bổ đến từng đơn vị, quyền quà và tổng phí sau một thay đổi lượng hoặc dòng.
- Thiết kế điều kiện khôi phục theo hạn, phiên bản, cấu hình, khả dụng và sự chấp thuận khi giá đã đổi.
- Kiểm chứng xử lý nhiều tab, thông điệp lặp, phản hồi cũ và cạnh tranh với lần chốt đơn mà không mất ý định.
- Đối chiếu thay đổi báo giá giỏ với cam kết đơn, lượng giữ và quyền hoàn của từng đơn vị đã thanh toán.

## 1. Sửa giỏ là thay đổi ý định mua, không chỉ thay một con số

Khách tăng một dòng từ hai lên ba sản phẩm có thể làm thay đổi bậc giá, điều kiện dùng mã, số quà và phí giao. Khách giảm còn một sản phẩm có thể mất ngưỡng ưu đãi dù giá của sản phẩm ấy không đổi. Xóa một dòng rồi bấm “Khôi phục” lại đặt ra câu hỏi khác: hệ thống đang khôi phục nội dung khách muốn mua hay cả giá, tồn và quyền ưu đãi của mấy giây trước?

Để đặc tả đúng, cần theo dõi đồng thời ba lớp:

1. **Ý định:** khách muốn giữ dòng nào, số lượng bao nhiêu, có chọn dòng ấy để thanh toán không.
2. **Kết quả xét tại phiên bản giỏ:** lượng nào hiện mua được, giá và quyền dự kiến nào đang áp dụng, dòng nào đang lỗi hoặc cần khách quyết định.
3. **Cam kết đã phát sinh:** chỗ giữ tồn, lượt mã hoặc điểm đang giữ nếu cửa hàng có cơ chế đó; đơn và khoản thu đã được chấp nhận không còn là việc sửa giỏ thông thường.

Bài này dùng chính sách mẫu: **thao tác sửa giỏ thông thường chưa giữ hàng, lượt mã hay quà**. Hệ thống chỉ kiểm tra khả năng đáp ứng để phản hồi trung thực. Chỉ khi chấp nhận đặt hàng mới giữ đủ các nguồn cần cam kết. Nếu một sản phẩm có giữ hàng ngay trên giỏ, phải bổ sung quy tắc ở mục 8, không suy rằng mọi giỏ đều có giữ tồn.

Một kết quả đúng không phải chỉ là “số lượng trên màn hình đổi rồi”. Sau mỗi thao tác được chấp nhận, nội dung dòng, tổng tiền, điều kiện ưu đãi và trạng thái chọn mua phải cùng thuộc một phiên bản. Khi chưa biết thao tác thành công hay chưa, hệ thống không được giả định thất bại rồi tạo một thao tác mua mới.

## 2. Định nghĩa chính xác tăng, giảm, xóa và khôi phục

### 2.1. Tách lệnh đặt số lượng khỏi lệnh cộng hoặc trừ

Hai cách diễn đạt sau không tương đương khi yêu cầu có thể bị gửi lại:

| Ý nghĩa | Ví dụ | Kết quả khi cùng thao tác bị gửi lại |
|---|---|---|
| Đặt số lượng mong muốn | “Dòng L-A phải có 3 chiếc” | Vẫn là 3 chiếc nếu thao tác gốc đã được áp dụng |
| Thay đổi theo lượng chênh | “Cộng thêm 1 chiếc vào L-A” | Chỉ cộng một lần cho đúng mã thao tác; không cộng tiếp mỗi lần nhận lại |
| Xóa dòng | “Bỏ L-B khỏi tập dòng đang mua” | Vẫn đã xóa; không xóa nhầm một dòng mới vừa được thêm sau đó |
| Khôi phục lần xóa | “Khôi phục nội dung đã bỏ bởi lần xóa D-17” | Chỉ có một kết quả khôi phục; không thêm lại một bản sao qua mỗi lần bấm |

Trong ca mẫu, nút `+` hoặc `−` tạo **số lượng đích kèm phiên bản dòng mà khách đang thấy**. Cùng thao tác có một mã nhận diện ổn định khi gửi lại. Cách này giúp phân biệt “khách muốn ba chiếc” với “một phản hồi cũ vừa quay lại”, nhưng không tự giải quyết hết xung đột: nếu tab khác đã đổi cấu hình hoặc số lượng, cần xử lý phiên bản chứ không áp bừa số lượng đích cũ.

Nếu chọn cơ chế cộng/trừ chênh lệch, phải nêu rõ cách nhận diện hai lần bấm thực sự khác nhau. Hai lần bấm `+` có chủ ý là hai thao tác, khác với một lần bấm bị gửi lại do mất phản hồi.

### 2.2. Số lượng 0 không mặc nhiên có nghĩa giống nút xóa

Một dòng đang ở số lượng tối thiểu 1 có thể có ba thiết kế:

- Nút giảm bị vô hiệu; khách dùng nút xóa riêng.
- Giảm tiếp mở lựa chọn xóa, chưa xóa ngay.
- Nhập 0 được diễn giải thành yêu cầu xóa, và giao diện nói rõ điều đó.

Ca mẫu chọn **không nhận số lượng 0 như một số lượng hợp lệ**; muốn bỏ dòng phải dùng thao tác xóa. Không giữ một dòng mua giá 0, lượng 0 trong tổng đơn và cũng không tự đổi `0` thành `1` mà không giải thích. Nếu cần tính năng “để dành mua sau”, đó là trạng thái có tên riêng, không dùng số lượng 0 thay cho ý nghĩa ấy.

### 2.3. Xóa khác với bỏ chọn

Bỏ chọn L-B nghĩa là L-B còn ở giỏ nhưng không tham gia tập thanh toán hiện tại. Xóa L-B nghĩa là L-B rời tập dòng đang hiện hữu của giỏ; chỉ còn dữ kiện tối thiểu phục vụ lần xóa và khôi phục trong hạn. Cả hai có thể làm mất ngưỡng mã, nhưng khác nhau về nút khôi phục, trạng thái lựa chọn, quan hệ với combo và kết quả khi khách quay lại.

Khôi phục lần xóa không phải tạo lại một đơn cũ, hủy một lần hoàn tiền hay xin lại suất hàng đã thuộc người khác. Nó chỉ phục hồi một ý định mua còn đủ điều kiện xử lý tại thời điểm khôi phục.

## 3. Xác định đơn vị sửa và các ràng buộc số lượng

Trước khi mô tả nút tăng giảm, phải biết “một” trên dòng là một chiếc, hộp sáu chiếc, mét hay bộ sản phẩm. Một dòng có thể có bước tăng khác 1, số lượng tối thiểu theo chào bán và giới hạn tối đa theo người mua. Những quy tắc đó độc lập với lượng còn bán được tại thời điểm kiểm tra.

| Nhóm ràng buộc | Câu hỏi cần chốt | Ví dụ phản hồi cần nhìn thấy |
|---|---|---|
| Đơn vị và bước lượng | Có nhận lượng lẻ hoặc phải theo bội số? | “Mua theo hộp 6 chiếc; chọn 1 hoặc 2 hộp”, không tự đổi 7 chiếc thành 12 |
| Tối thiểu | Giảm dưới mức mua tối thiểu thì sao? | “Chào bán yêu cầu ít nhất 2 chiếc”, giữ bản được chấp nhận trước đó |
| Tối đa mỗi dòng | Có giới hạn trực tiếp trên một dòng? | Dòng chỉ cho tối đa 5 hộp |
| Tối đa cùng sản phẩm | Nhiều dòng khác cấu hình có dùng chung hạn mức không? | Hai dòng cùng SKU đã chiếm tổng 3/3 chiếc, không thể lách bằng thêm dòng |
| Tối đa theo khách/chương trình | Lịch sử mua hoặc đơn đang giữ có được tính không? | “Còn mua thêm 1 chiếc theo chương trình này” |
| Khả dụng hiện tại | Còn bao nhiêu tại nguồn đáp ứng thực tế? | “Chỉ có thể đáp ứng 3 chiếc ở địa chỉ đang chọn” |
| Điều kiện cấu hình | Thay lượng có làm cấu hình thành không hợp lệ? | Cần chọn đủ hai thành phần cho mỗi bộ |
| Trạng thái dòng/giỏ | Dòng còn được sửa hay đã chuyển sang đơn? | “Giỏ đã chốt; xem đơn O-17”, không âm thầm sửa đơn |

Ca mẫu chọn **nhận toàn bộ số lượng đích hoặc không nhận thay đổi đó**. Muốn 4 trong khi chỉ mua được 3 thì trả lý do và gợi ý 3; không tự giảm còn 3 rồi hiển thị như khách đã chọn. Nếu sản phẩm cho phép chấp nhận một phần, phải ghi rõ lượng được chấp nhận, chênh lệch so với yêu cầu và bước xác nhận của khách.

Không cộng các ràng buộc khác bản chất. “Tồn khả dụng 5” và “mỗi khách tối đa 3” cho trần thực tế 3, không phải 8. Với nhiều dòng dùng chung nguồn tồn, phải xét tổng nhu cầu chứ không kiểm tra riêng từng dòng đều thấy còn 3 rồi chấp nhận tổng 6.

### 3.1. Nhập tay là một thao tác có kết thúc rõ ràng

Khi khách đang gõ `12`, không nhất thiết gửi hai lần đổi sang `1` rồi `12`. Cần chốt thời điểm gửi: rời ô, nhấn xác nhận hoặc dừng nhập theo quy tắc giao diện. Trong lúc chưa chấp nhận, phân biệt lượng đang nhập với lượng chính thức của dòng.

Chuỗi rỗng, dấu âm, chữ, số quá lớn hoặc lượng không theo bước là dữ liệu chưa hợp lệ, không phải yêu cầu mua một đơn vị mặc định. Thông báo cần gắn vào dòng, giữ khả năng sửa và không để tổng thanh toán sử dụng một lượng mà khách chưa xác nhận.

## 4. Một thay đổi số lượng phải kéo theo phép tính nào?

### 4.1. Xác định toàn bộ tập bị ảnh hưởng

Một thay đổi trên L-A có thể làm biến đổi nhiều dòng khác. Thứ tự kiểm tra cần thống nhất với chính sách giá thực tế, không bắt buộc mọi cửa hàng dùng cùng một công thức. Ca mẫu dùng trình tự:

1. Xác định các dòng đang chọn mua và cấu hình hợp lệ.
2. Tính giá hàng theo số lượng và điều kiện chào bán hiện tại.
3. Xét phạm vi, ngưỡng và lượt của mã giảm.
4. Phân bổ giảm xuống đúng dòng và từng đơn vị để khớp tổng.
5. Xét quyền quà theo nền tiền được quy định riêng.
6. Tính phí giao dự kiến từ tập hàng, địa chỉ và dịch vụ hiện tại.
7. Tạo một kết quả giỏ nhất quán: dòng, cảnh báo, tiền hàng, giảm, phí và tổng.

Nếu khách dùng điểm hoặc số dư, sửa giỏ có thể làm số điểm cần giữ hoặc số tiền cần trả bằng từng nguồn đổi theo. Không gọi tất cả thay đổi ấy là “giảm giá”. Phải giữ nguyên bản chất từng sổ: khoản giảm làm thay đổi giá phải trả; số dư là nguồn thanh toán theo chính sách đã chọn; điểm có vòng đời riêng.

### 4.2. Không chỉ tính lại dòng vừa bấm

Giảm L-A có thể làm L-B mất phần mã đang được phân bổ, làm quà tự sinh không còn điều kiện và làm phí tăng vì mất hỗ trợ giao. Giao diện cần chỉ ra **chênh lệch có ý nghĩa**, chẳng hạn:

- L-A từ 2 còn 1 chiếc.
- Mã M100 không còn áp dụng vì nền xét còn 700.000đ dưới ngưỡng 900.000đ.
- Quà G không còn trong quyền dự kiến.
- Tổng phải trả dự kiến là 730.000đ.

Đây là một kết quả, không phải bốn thao tác độc lập mà mỗi thao tác có thể lưu thành công hoặc thất bại riêng. Không có phiên bản được chấp nhận nào mà lượng là bản mới còn mã và tổng vẫn là bản cũ. Nếu hiển thị lượng trước khi phản hồi xong, phải đánh dấu đang cập nhật và chưa cho chốt theo tổng cũ.

### 4.3. Giữ nguyên mã khác với giữ nguyên hiệu lực mã

Khi mất ngưỡng, cửa hàng có thể lưu mã M100 ở trạng thái “chưa đủ điều kiện” để áp lại nếu khách tăng hàng, hoặc xóa hẳn mã khỏi lựa chọn. Ca mẫu chọn giữ mã đã nhập ở trạng thái chưa đủ điều kiện, nhưng phần giảm bằng 0. Điều này không tiêu lượt mã, không bảo đảm mã còn hiệu lực khi khách thêm lại hàng và không tự thay bằng một mã khác có điều kiện khác.

## 5. Ví dụ hoàn chỉnh: tăng giảm, xóa và khôi phục một giỏ

### 5.1. Dữ kiện và chính sách đã chốt

Giỏ G-17 thuộc một khách, dùng VND nguyên đồng, có hai dòng được chọn mua. Các tình huống trong mục 5.2–5.5 độc lập nếu không nói tiếp nối; không cộng tiền hoặc tồn giữa các nhánh.

| Dòng | Nội dung | Số lượng | Giá một đơn vị | Tiền hàng trước mã |
|---|---|---:|---:|---:|
| L-A | Bình nước A, cùng cấu hình và nhà bán | 2 chiếc | 300.000đ | 600.000đ |
| L-B | Túi giữ nhiệt B | 1 chiếc | 400.000đ | 400.000đ |
| Tổng | Chỉ A và B tính tiền | 3 chiếc | | 1.000.000đ |

Chính sách mẫu:

- M100 giảm cố định 100.000đ khi nền hàng được chọn trước mã ít nhất 900.000đ; cả A và B thuộc phạm vi nhận giảm. Không có giảm khác, thuế thêm hoặc phí COD trong ca này.
- Phân bổ M100 theo tỷ trọng tiền hàng trước mã; lấy phần nguyên đến đồng rồi cấp phần dư theo phần lẻ lớn nhất, hòa thì theo định danh ổn định. Phân bổ tiếp tới từng đơn vị phải khớp tổng dòng.
- Quà G giá 0 có một suất dự kiến khi nền trước mã đạt 900.000đ. Chưa giữ quà ở giỏ. Quà không đóng góp lại vào nền mã hoặc ngưỡng quà.
- Phí giao dự kiến cố định 30.000đ trong mọi nhánh số học ở mục 5. Địa chỉ và dịch vụ không đổi.
- A hiện mua được tối đa 3 chiếc cho giỏ này; B còn một chiếc. Không có giữ hàng trên giỏ; giá và khả dụng phải kiểm tra lại khi đặt.
- Cửa sổ khôi phục một lần xóa là 30 giây, dùng mốc được hệ thống chấp nhận. Đúng mốc hết hạn là không còn quyền khôi phục lần xóa đó. Giỏ phải còn mở, dòng chưa có xung đột, và mọi điều kiện hiện tại vẫn phải được xét.

Tại phiên bản gốc v10, M100 phân bổ A 60.000đ, B 40.000đ. Tiền hàng ròng A 540.000đ, B 360.000đ; tổng tiền hàng ròng 900.000đ, cộng phí 30.000đ thành **930.000đ**. Nếu A có hai đơn vị A-1/A-2, mỗi đơn vị có 30.000đ giảm và 270.000đ tiền hàng ròng. Quà G giá 0 không làm tăng tổng.

### 5.2. Nhánh giảm A từ 2 xuống 1

Khách gửi U-11 trên bản v10, số lượng đích của L-A là 1. Kiểm tra hợp lệ và chưa có thao tác cạnh tranh. Hệ thống chấp nhận v11:

| Khoản | Trước giảm | Sau giảm |
|---|---:|---:|
| A | 600.000đ | 300.000đ |
| B | 400.000đ | 400.000đ |
| Nền xét M100/quà | 1.000.000đ | 700.000đ |
| M100 | 100.000đ | 0đ |
| Quà G | 1 suất dự kiến | Không còn đủ điều kiện |
| Phí giao | 30.000đ | 30.000đ |
| Tổng dự kiến | 930.000đ | **730.000đ** |

Tổng giảm 200.000đ, không phải 270.000đ hay 300.000đ. Khách bỏ một A giá 300.000đ nhưng đồng thời mất khoản giảm 100.000đ của cả giỏ. Không lấy phần giá ròng A-2 cũ là 270.000đ để trừ khỏi tổng giỏ vì đây là giỏ chưa chốt, chính sách cho phép tính lại toàn bộ quyền dự kiến.

Cũng không gọi chênh lệch 200.000đ là “hoàn tiền”. Ca này chưa có đơn hay tiền thu. Đầu ra là báo giá dự kiến mới, không phải một giao dịch hoàn.

### 5.3. Nhánh tăng A từ 2 lên 3

Bắt đầu lại từ v10. U-12 yêu cầu A bằng 3, trong trần khả dụng hiện tại. Nền hàng là 900.000 + 400.000 = 1.300.000đ, M100 vẫn giảm đúng 100.000đ, không phải giảm theo số lượng đơn vị.

| Dòng | Tiền trước mã | Giảm lý tưởng | Giảm chốt | Tiền hàng ròng |
|---|---:|---:|---:|---:|
| A × 3 | 900.000đ | 69.230,769…đ | 69.231đ | 830.769đ |
| B × 1 | 400.000đ | 30.769,230…đ | 30.769đ | 369.231đ |
| Tổng | 1.300.000đ | 100.000đ | 100.000đ | 1.200.000đ |

Phần nguyên mới là 99.999đ nên 1đ dư thuộc A. Mỗi A nhận 23.077đ giảm và có tiền hàng ròng 276.923đ; ba đơn vị khớp 830.769đ. Tổng gồm phí là **1.230.000đ**. Quyền quà vẫn chỉ một suất theo quy tắc ca này, không tăng thành ba quà vì A có ba chiếc.

Nếu khách nhập A = 4, không áp dụng rồi mới “sửa về 3”. Ca mẫu từ chối thay đổi, giữ phiên bản được chấp nhận trước đó và đề nghị chọn tối đa 3. Đây không phải lời hứa còn 3 ở lần chốt đơn sau.

### 5.4. Nhánh xóa B rồi khôi phục khi điều kiện không đổi

Bắt đầu lại từ v10. D-17 xóa L-B được chấp nhận lúc 10:00:00. Giỏ v11 của nhánh xóa chỉ còn A × 2. Nền còn 600.000đ, M100 giảm 0, không còn quyền quà dự kiến; phí 30.000đ, tổng **630.000đ**.

Thông báo “Đã xóa Túi giữ nhiệt B. Khôi phục” gắn với **D-17 và L-B đã xóa**, có hạn đến trước 10:00:30. Nó không trỏ tới “dòng thứ hai” trên màn hình, vì thứ tự có thể đổi. Dữ kiện khôi phục giữ lượng cũ 1, cấu hình cũ, nhà bán cũ và trạng thái được chọn mua cũ, nhưng không giữ quyền nhận giá B 400.000đ bằng mọi giá.

Khách khôi phục U-R17 lúc 10:00:12. Giỏ còn mở, chưa có thay đổi xung đột, giá và khả dụng không đổi. Phiên bản mới chứa A × 2, B × 1; mã được xét lại và đủ điều kiện, quà dự kiến được xét lại, tổng trở về **930.000đ**. Gửi lại U-R17 vẫn trả cùng kết quả này, không sinh B × 2 và không thêm suất quà.

### 5.5. Nhánh khôi phục khi giá B đã đổi

Bắt đầu từ lần xóa tương tự mục 5.4, nhưng trước khi khôi phục, giá B hiện tại tăng lên 450.000đ. Không có chính sách bảo lưu giá trên giỏ. Bản khôi phục dự kiến phải dùng nền A 600.000đ + B 450.000đ = 1.050.000đ.

M100 vẫn là 100.000đ. Phân bổ lý tưởng A 57.142,857…đ và B 42.857,142…đ; sau phần dư: A giảm 57.143đ, B giảm 42.857đ. Tiền hàng ròng A 542.857đ, B 407.143đ, khớp 950.000đ; cộng phí thành **980.000đ**. Nếu cần phân bổ A tới đơn vị, dùng thứ tự ổn định: một A ròng 271.428đ và A còn lại 271.429đ, tổng vẫn 542.857đ.

Ca mẫu chọn thông báo rõ chênh lệch và yêu cầu khách chấp thuận giá mới trước khi khôi phục vào tập chọn mua. Trong thời gian chờ, không tính B như đã được khôi phục và không cho chốt theo giá cũ 930.000đ. Nếu cửa hàng chọn khôi phục ngay kèm cảnh báo và yêu cầu kiểm tra ở checkout, phải đặc tả trạng thái đó riêng; không tuyên bố đồng thời rằng khách đã đồng ý giá mới.

Nếu B hết hàng, có thể đề nghị “thêm lại dưới dạng chưa mua được” theo chính sách sản phẩm, nhưng đó không phải khôi phục thành công một dòng đủ điều kiện thanh toán. Ca mẫu không tự thêm lại B vào tập chọn mua khi không đủ khả năng đáp ứng.

### 5.6. Sản phẩm bàn giao: hợp đồng sửa và sổ đầu-cuối G-17

Bộ quy tắc dưới đây ghép một lịch sử thành công từ dữ kiện mục 5.1 và nhánh khôi phục **không đổi điều kiện** ở mục 5.4 sang các mốc đơn ở mục 10. Không nối nhánh tăng A, giảm A hoặc tăng giá B vào lịch sử này. Mục tiêu bàn giao là để sản phẩm, kiểm thử và vận hành đối chiếu cùng một lần xóa, không chỉ mô phỏng nút bấm.

**Hợp đồng quyết định SD-G17:**

| Thành phần | Quy tắc đã chốt | Kết quả phải để lại |
|---|---|---|
| Đích và chủ thể | Chỉ khách có quyền sửa G-17 được tác động L-A, L-B hoặc D-17; không tìm dòng bằng vị trí hiển thị | Định danh giỏ, dòng và lần xóa đúng cấu hình/nhà bán |
| Ý nghĩa số lượng | Lệnh đặt lượng ghi số lượng đích và phiên bản căn cứ; nhận toàn bộ hoặc từ chối | Lượng đề nghị khác lượng đã chấp nhận được phân biệt |
| Chống lặp | Cùng mã/cùng nội dung trả một kết quả; khác nội dung là xung đột; thời hạn đối chiếu 24 giờ theo ca mẫu | Không tự đổi một lần gửi lại thành lần bấm mới |
| Xóa | Bỏ đúng dòng/phụ thuộc, lưu nội dung tối thiểu và hạn của D-17 | Giỏ mới cùng tiền/quyền mới; không sinh giao dịch giải phóng khi chưa giữ |
| Khôi phục | Kiểm tra D-17 chưa được khôi phục, giỏ còn sửa, trước hạn và đủ điều kiện hiện tại tại lúc chấp nhận | Một lần phục hồi, hoặc lý do chưa phục hồi; báo giá đổi cần đúng sự đồng ý |
| Phiên bản và tổng | Xét lại cả tập chọn mua, M100/quà/phí, không ghép lượng mới với tổng cũ | Bản giỏ có phân bổ khớp tổng và trạng thái chọn rõ |
| Chuyển sang đơn | Chỉ bản khách đã đồng ý mới được chấp nhận nếu giữ đủ nguồn | Liên kết I-17/O-17 với bản giỏ; mọi sửa giỏ đến sau không sửa đơn |
| Trả B | Dùng bản tiền O-17 và chính sách mục 10.3, không dùng giá giỏ hiện tại | Một quyền 360.000đ, có khoản đang chờ và số đã thành công riêng |

Để nhìn thấy lượng giữ, giả định độc lập bổ sung cho lịch sử này là trước khi chốt, nguồn phục vụ có A:3, B:1, G:1 khả dụng và chưa bị giữ bởi giao dịch nào. Mã/quà còn đủ quyền tại lúc chấp nhận. Giỏ thường không giữ, nên đến hết bước CS02 các con số khả dụng vẫn là A:3/B:1/G:1 nếu không có giao dịch khác. Hạn chờ thu của O-17 được thông báo riêng; ca chính thu thành công trước hạn. Sau khi thu đủ, hàng tiếp tục được cam kết cho đơn để thực hiện; không chạy lại hạn chờ thu cũ để tự giải phóng một đơn đã trả đủ tiền.

| Mốc | Đầu vào/sự kiện và bản kết quả | Dòng và quyền | Tồn/cam kết | Tiền đã thu/hoàn |
|---|---|---|---|---|
| CS00 | G-17 v10, A × 2/B × 1 | M100 100.000đ; G một suất dự kiến | Chưa giữ gì | Báo giá 930.000đ; thu 0đ |
| CS01 | D-17 chấp nhận 10:00:00, tạo v11 | Chỉ A × 2; M100 chưa đủ; không quà dự kiến; hạn D-17 trước 10:00:30 | Không có bút toán giải phóng | Báo giá 630.000đ; thu 0đ, hoàn 0đ |
| CS02 | U-R17 chấp nhận 10:00:12, tạo v12 | A × 2/B × 1 đúng cấu hình; M100 đủ; G một suất dự kiến; D-17 đã được khôi phục | Vẫn chưa giữ | Báo giá 930.000đ; chưa có thu/hoàn |
| CS03 | Khách đồng ý v12; I-17 được chấp nhận thành O-17 | Phân bổ A 60.000đ/B 40.000đ giảm; A ròng 540.000đ/B 360.000đ; G một suất cam kết | Giữ A:2/B:1/G:1 một lần; khả dụng còn A:1/B:0/G:0 | Nghĩa vụ thu 930.000đ; thực thu 0đ |
| CS04 | I-17 gửi lại; sau đó nhận tiền đủ trước hạn chờ thu | Trả cùng O-17; không tạo đơn hay suất mới | Không giữ thêm; cam kết đủ hàng của O-17 tiếp tục sau thu | Một khoản thực thu 930.000đ, không thu lặp |
| CS05 | Xuất và giao đủ đơn | Giữ nguyên giá lịch sử, G đã giao | Chuyển lượng giữ sang đã xuất đúng một lần; khả dụng còn A:1/B:0/G:0 nếu không có biến động khác | Thu lũy kế 930.000đ; hoàn 0đ |
| CS06 | R17-B được nhận trả đủ điều kiện theo mục 10.3; HT17-B đang chờ | B có quyền hoàn 360.000đ; G được giữ miễn điều chỉnh đúng giả định | B vào khu kiểm tra, chưa tăng tồn bán; không tạo lại giữ | Thu 930.000đ; hoàn thành công 0đ; đang hoàn 360.000đ |
| CS07 | HT17-B thành công, cùng thông báo tới lại | Đóng đúng nghĩa vụ, không cấp thêm quyền hoàn B | Không có bút toán tồn bán mới vì thông báo tiền | Hoàn thành công 360.000đ một lần; ròng 570.000đ = A 540.000đ + phí 30.000đ |

**Vì sao chọn thiết kế này?**

1. Lần xóa có căn cước riêng vì hai dòng cùng tên hoặc hai lần xóa cùng món không có cùng quyền khôi phục. Liên kết D-17 cho phép trả kết quả đã biết dù vị trí dòng đổi.
2. Khôi phục tạo bản mới thay vì chép cả v10, để giữ các thay đổi hợp lệ của dòng khác và kiểm tra lại tiền/quyền hiện tại. Chỉ trong nhánh không đổi điều kiện, tổng mới mới tình cờ bằng tổng cũ.
3. Cả tập ảnh hưởng được xét cùng bản vì mất ngưỡng M100 có thể thay tiền của B ngay cả khi khách chỉ sửa A. Phân bổ xuống đơn vị giữ căn cứ hoàn sau giao, không dùng chênh lệch báo giá để hoàn.
4. Sổ giỏ, giữ hàng và thu/hoàn tách nhau vì CS01 chưa giữ nên không thể “hoàn tồn”, còn CS06 mới đang hoàn nên chưa thể ghi đã trả tiền. Một lần gửi lại chỉ đọc kết quả, không làm phát sinh lại hiệu lực ở sổ khác.

### 5.7. Bộ Given–When–Then cho mẫu và nhánh biên

| Ca | Given — trạng thái đã có | When — sự kiện | Then — kết quả chấp nhận |
|---|---|---|---|
| GWT01 | G-17 v10, chưa có U-11, A chỉ được phép tối đa 3 | Đặt A = 1 hợp lệ theo U-11 | Một v11 có tổng 730.000đ, mã chưa đủ và không có quyền quà dự kiến; chưa có hoàn tiền |
| GWT02 | U-11 đã chấp nhận A = 1, phản hồi bị mất | Cùng U-11/cùng nội dung được gửi lại | Trả kết quả của U-11, không giảm thêm, không tạo một bản sửa có hiệu lực khác |
| GWT03 | D-17 chấp nhận 10:00:00, giỏ còn v11, B 400.000đ còn mua được | U-R17 được chấp nhận 10:00:12 | Tạo đúng v12, B × 1, tổng 930.000đ, chưa giữ hàng; gửi lại không thành B × 2 |
| GWT04 | D-17 chưa được khôi phục, hạn trước 10:00:30 | Yêu cầu hoặc chấp thuận báo giá đổi chỉ đến đúng/sau 10:00:30 | Không nhận khôi phục; đồng ý giá không kéo dài hạn; thêm mới phải là ý định khác |
| GWT05 | U-R17 đã thành công trước hạn và kết quả còn được lưu | Cùng yêu cầu được gửi lại sau 10:00:30 | Trả kết quả thành công đã biết, không bác bỏ lịch sử chỉ vì hiện tại đã hết cửa sổ |
| GWT06 | B đã được thêm thủ công lượng 1, D-17 chưa khôi phục; chính sách không tự gộp | Yêu cầu khôi phục D-17 | Yêu cầu xem lại lượng, không nhân thành 2; không đánh dấu khôi phục đã thành công |
| GWT07 | O-17 đã chấp nhận từ v12, R17-B có HT17-B 360.000đ đang chờ | Sửa giỏ cũ hoặc gửi lại hồ sơ trả | Không sửa O-17; khoản đang chờ vẫn chiếm quyền, không gửi thêm 360.000đ |
| GWT08 | Nhánh thay CS04 trở đi: chưa thu, đã hết giữ hợp lệ; B cuối được đơn khác giữ | Thực nhận muộn 930.000đ rồi cùng thông báo thu tới lại | Không lấy lại B; một nghĩa vụ hoàn đủ 930.000đ, ghi đúng đang chờ/thành công; không mở lại D-17 để giải quyết tiền |

GWT01 là nhánh giảm lượng riêng từ v10, không nối tiếp CS01 của lịch sử xóa. GWT04/GWT06/GWT08 cũng là các nhánh thay thế, không cộng thêm hàng hoặc tiền vào ca chính CS00–CS07. Khi B đổi giá theo mục 5.5, kết quả chờ đồng ý là **đề nghị 980.000đ**, không phải một v12 đã có B được chọn; tại mốc chấp nhận cần kiểm tra lại cả hạn và phiên bản, không chỉ nhớ rằng một hộp đồng ý đã được bấm.

## 6. Xóa dòng và xử lý các quan hệ phụ thuộc

### 6.1. Chọn phạm vi xóa trước khi đổi tổng

| Loại dòng bị xóa | Quyết định cần làm rõ | Điều không được tự suy |
|---|---|---|
| Hàng mua độc lập | Bỏ đúng lượng và dòng đó, xét lại quyền chung | Không xóa mọi dòng có cùng SKU nhưng khác nhà bán/cấu hình |
| Dòng cha combo bán nguyên bộ | Xóa cả bộ và nghĩa vụ của thành phần | Không để lại thành phần giá 0 không còn dòng cha |
| Thành phần combo tùy chọn | Bộ còn hợp lệ không; thay hay bỏ cả bộ? | Không làm mất một thành phần bắt buộc mà vẫn giữ giá bộ |
| Quà tự sinh | Khách có được từ chối quà không; quyền có còn để chọn lại? | Xóa quà không đồng nghĩa khách xóa hàng tạo điều kiện |
| Hàng mua làm đủ ngưỡng quà | Tính lại quyền, lựa chọn và khả dụng quà | Không giữ quà miễn phí khi điều kiện không còn nếu chính sách không bảo lưu |
| Dịch vụ đi kèm | Dịch vụ có đi theo từng đơn vị hàng không? | Không thu dịch vụ khắc tên cho món vừa xóa |

Không dùng một hiệu ứng giao diện duy nhất để che những quyết định khác nhau. Nếu xóa một thành phần làm hủy cả combo, cần báo rõ phạm vi trước khi chấp nhận; dữ kiện khôi phục phải đủ để tái dựng đúng nhóm hợp lệ, không chỉ tên dòng vừa bấm.

### 6.2. Xóa không làm mất lịch sử thao tác cần thiết

Sau xóa, dòng không còn tham gia tổng hiện tại, nhưng cần giữ liên kết tối thiểu giữa lần xóa, cấu hình và kết quả để xử lý gửi lại hoặc khôi phục. Không bắt buộc giữ bản sao mọi thông tin khách hàng trong dữ kiện khôi phục. Chỉ giữ cái cần cho việc khôi phục đúng ý định trong thời hạn và đối soát kết quả thao tác.

Một lượt xóa mới cùng sản phẩm không thay thế lần xóa cũ. Ví dụ khách xóa B, thêm B thủ công, rồi xóa B lần nữa. Hai thông báo khôi phục phải gắn đúng từng lần. Ca mẫu chỉ cho một lần xóa gần nhất còn hiển thị nút khôi phục, và kiểm tra xung đột với dòng đã thêm lại trước khi chấp nhận.

## 7. Khôi phục là một thao tác mới có điều kiện

### 7.1. Những gì được giữ và những gì phải xét lại

| Dữ kiện | Cách dùng lúc khôi phục |
|---|---|
| Ý định cũ | Dùng đúng sản phẩm/nhà bán/cấu hình/đơn vị/lượng đã xóa |
| Chọn mua cũ | Chỉ phục hồi trạng thái chọn nếu dòng hiện còn hợp lệ theo chính sách |
| Giá và phân bổ cũ | Dùng để giải thích chênh lệch, không mặc nhiên dùng để báo giá hiện tại |
| Tồn đã thấy | Kiểm tra lại khả dụng; không lấy lại hàng đã cam kết cho khách khác |
| Mã khách nhập | Có thể còn được lưu nhưng phải xét điều kiện, hiệu lực và lượt hiện tại |
| Quà cũ | Xét lại quyền và lựa chọn; không tạo thêm suất, không tự thay quà |
| Lần xóa và hạn | Kiểm tra đúng chủ thể/giỏ/lần xóa chưa được khôi phục và chưa hết hạn |
| Phiên bản hiện tại | Đánh giá xung đột trước khi tạo kết quả giỏ mới |

Khôi phục không có nghĩa quay toàn bộ giỏ về quá khứ. Nếu khách đã tăng A từ 2 lên 3 sau khi xóa B, khôi phục B chỉ xử lý B, không kéo A về 2. Toàn bộ quyền sẽ được tính trên giỏ hiện tại sau khi thêm lại B hợp lệ. Tổng có thể khác trước xóa và cần được giải thích bằng dữ kiện hiện tại.

### 7.2. Cùng món đã được thêm lại bằng đường khác

Có hai chính sách khả dĩ:

- **Gộp có kiểm soát:** thêm lượng của lần xóa vào dòng hiện hữu nếu mọi thuộc tính gộp còn tương đương, kiểm tra lại tổng lượng/hạn mức và chỉ thực hiện một lần.
- **Yêu cầu quyết định:** từ chối khôi phục tự động vì dòng tương đương đã tồn tại, cho khách xem số lượng hiện tại và lựa chọn lượng đích.

Ca mẫu dùng phương án thứ hai để tránh bất ngờ nhân lượng. Ví dụ B đã được thêm lại thủ công với lượng 1; khôi phục D-17 không tự biến thành 2. Trả “B đã có trong giỏ với 1 chiếc; hãy kiểm tra số lượng” và không tiêu dùng thao tác khôi phục như một lần thêm thành công. Không dùng cùng thông báo cho trường hợp khôi phục U-R17 đã thực sự thành công rồi bị gửi lại: trường hợp đó phải trả kết quả cũ, không báo xung đột mới.

### 7.3. Hết hạn hoặc giỏ không còn mở

Khôi phục đến đúng 10:00:30 trong ca mẫu đã hết hạn. Có thể cho khách thêm hàng lại bằng luồng mua thông thường, nhưng phải gọi đúng là thao tác mới, xét giá và lượng mới. Không đổi thời điểm D-17 hoặc lặng lẽ kéo dài hạn vì trình duyệt gửi chậm.

Nếu giỏ đã chuyển thành đơn, nút khôi phục cũ không được thêm dòng vào đơn hoặc mở lại giỏ cũ. Cung cấp liên kết xem đơn, hoặc cho tạo ý định mua mới theo chức năng có sẵn. Nếu đặt hàng đang chưa biết kết quả, phải giải quyết kết quả đặt trước; không vừa coi giỏ đã chốt để chặn sửa vừa cho khôi phục theo một nhánh khác.

## 8. Tồn kho, lượt ưu đãi và các nguồn giữ

### 8.1. Sửa giỏ chưa giữ hàng trong chính sách mẫu

Khi A tăng từ 2 lên 3, kiểm tra thấy còn 3 chỉ nói thay đổi **được phép về mặt khả dụng tại lần kiểm tra ấy**. Giỏ khác vẫn có thể chốt mua trước. Tại checkout, hệ thống phải kiểm tra và giữ đủ lượng cho toàn bộ tập dòng khách đã đồng ý; không chỉ giữ lượng tăng thêm cuối cùng mà quên hai chiếc ban đầu.

Khi xóa B, không có lượng giữ nào để giải phóng trong ca mẫu. Ghi một giao dịch “hoàn tồn 1 B” sẽ làm nguồn bán được tăng giả. Khi khôi phục B cũng không phải trừ tồn vật lý; chỉ lúc cam kết/giữ/xuất mới có các thay đổi tương ứng.

### 8.2. Nếu cửa hàng giữ hàng ngay trên giỏ

Không áp nguyên cách diễn giải ở mục 8.1. Cần chốt ít nhất:

1. Giữ thuộc dòng, giỏ, chủ thể nào và có hạn đến khi nào.
2. Tăng lượng giữ theo chênh lệch nào; nếu thiếu phần tăng, giữ cũ có còn nguyên không.
3. Giảm lượng phải giải phóng đúng phần giảm; gửi lại không giải phóng thêm.
4. Xóa giải phóng phần giữ chưa chuyển sang đơn; không hoàn tồn đã xuất hoặc phần của đơn khác.
5. Khôi phục phải xin giữ mới; không phục hồi mã giữ đã hết hạn nếu hàng đã thuộc cam kết khác.
6. Bản giá và quyền có được bảo lưu cùng chỗ giữ hay không; giữ hàng không tự giữ giá.

Ví dụ đang giữ A × 2, khách muốn 3 nhưng chỉ giữ thêm được 0. Chính sách có thể giữ nguyên 2 và báo không tăng được, hoặc giải phóng cả lượt khi khách hủy ý định. Không được giữ âm một chiếc, nhận 3 trên màn hình rồi mong đối soát sẽ sửa.

Lượt mã, điểm đổi và suất quà cũng cần cơ chế chênh lệch riêng nếu đang giữ. Mất ngưỡng mã phải giải phóng lượt đang giữ đúng chính sách, nhưng một dòng đã xóa không được giải phóng lượt của một đơn đã chấp nhận trước đó. Cùng một sự kiện gửi lại không làm điểm khả dụng tăng thêm lần hai.

## 9. Đồng thời, yêu cầu gửi lại và phản hồi đến sai thứ tự

### 9.1. Một lần bấm không đồng nghĩa một lần giao nhận thông điệp

Mỗi thao tác cần có ý định ổn định: giỏ, dòng hoặc lần xóa đích, nội dung yêu cầu và mã thao tác. Gửi lại cùng mã cùng nội dung phải trả kết quả đã biết hoặc trạng thái hiện tại của chính thao tác, không thực hiện tiếp. Cùng mã nhưng nội dung khác là xung đột, không được chọn nội dung nhận sau làm “bản mới”.

Ca mẫu có thời hạn lưu kết quả chống lặp được công bố là 24 giờ. Khi quá hạn mà khách không biết kết quả, phải đọc trạng thái giỏ/thao tác trước khi tạo một ý định mới. Không bảo đảm xử lý chống lặp vô thời hạn khi dữ liệu nhận diện đã không còn được giữ.

### 9.2. Hai tab đổi cùng một dòng

Giỏ v20 có A × 2. Tab T1 đặt A = 3 dựa v20; T2 đặt A = 1 cũng dựa v20. Ca mẫu chọn kiểm soát phiên bản: thao tác được chấp nhận trước tạo v21; thao tác còn lại nhận xung đột, đọc bản mới và để khách quyết định. Không giả định cộng `+1` và `−1` thành không thay đổi, vì khách của T2 có thể đã chọn số lượng đích 1 chứ không chỉ muốn giảm một đơn vị bất kỳ.

Nếu sản phẩm cho tuần tự hóa mọi lệnh chênh lệch, cần mô tả kết quả theo thứ tự được chấp nhận và ảnh hưởng đến mã, quà, hạn mức. Đó là một chính sách khác, không dùng lẫn với kiểm tra số lượng đích theo phiên bản cũ.

### 9.3. Phản hồi cũ không được lùi màn hình

T1 tăng A lên 3, sau đó thao tác hợp lệ khác giảm còn 2. Nếu phản hồi tăng lên 3 đến sau, giao diện không được quay lại 3 cùng tổng cũ. Mỗi phản hồi cần chỉ rõ phiên bản và kết quả của thao tác; giao diện chỉ nhận trạng thái mới hơn cho cùng giỏ hoặc chủ động đọc lại. Một thông báo lỗi của thao tác cũ cũng không được xóa cảnh báo mới của dòng khác.

### 9.4. Xóa cạnh tranh với sửa, khôi phục hoặc đặt hàng

- **Xóa với sửa lượng:** nếu xóa đã chấp nhận, lệnh sửa dòng cũ không tự tạo lại dòng. Nếu sửa đã chấp nhận, xóa theo phiên bản cũ cần áp chính sách xung đột thay vì bỏ cả lượng mới mà khách chưa thấy.
- **Hai lần khôi phục:** chỉ một lần hiệu lực cho cùng D-17; yêu cầu còn lại đọc kết quả, không thêm lượng.
- **Khôi phục với thêm thủ công:** áp chính sách mục 7.2 sau khi phân xử, không để cả hai cùng thấy “chưa tồn tại” rồi tạo hai dòng.
- **Sửa với chốt đơn:** chỉ một bản nội dung được chuyển thành cam kết. Nếu đơn đã chấp nhận v20, sửa v20 đến sau không được đổi dòng đơn. Nếu sửa v21 được chấp nhận trước, checkout dựa v20 không được thu theo bản khách chưa đồng ý.

### 9.5. Luồng quyết định cho một thao tác sửa giỏ

```mermaid
flowchart TD
    A["Nhận ý định và phiên bản căn cứ"] --> B{"Cùng mã thao tác đã biết?"}
    B -- "Có, cùng nội dung" --> C["Trả kết quả của chính thao tác"]
    B -- "Có, khác nội dung" --> E["Báo xung đột, không sửa giỏ"]
    B -- "Chưa" --> D{"Được phép sửa và đúng phiên bản?"}
    D -- "Không" --> E
    D -- "Có" --> F{"Loại thao tác"}
    F -- "Đặt số lượng" --> G["Kiểm tra lượng, cấu hình và hạn mức"]
    F -- "Xóa" --> H["Xác định đúng phạm vi và phụ thuộc"]
    F -- "Khôi phục" --> I["Kiểm tra lần xóa, hạn và điều kiện hiện tại"]
    G --> J{"Hợp lệ và đủ chấp thuận?"}
    H --> J
    I --> J
    J -- "Không" --> K["Giữ bản đã chấp nhận, nêu lý do"]
    J -- "Có" --> L["Tính lại tiền, quyền và tổng cùng bản"]
    L --> M["Phân xử lại điều kiện khi chấp nhận một phiên bản mới"]
```

Luồng mô tả kết quả nghiệp vụ, không khẳng định một lần kiểm tra sớm sẽ còn đúng đến lúc chấp nhận. Nếu phiên bản, hạn khôi phục hoặc điều kiện đã đổi trong lúc khách cân nhắc báo giá mới, phải trả chênh lệch hoặc xung đột thay vì dùng sự đồng ý cho bản cũ. Chờ khách đồng ý không tự kéo dài cửa sổ 30 giây của lần xóa. Trong chính sách mẫu, sửa giỏ không sinh bút toán giữ hoặc hoàn tồn; nếu có giữ trên giỏ, cần ghép các thay đổi nguồn giữ theo mục 8 vào cùng kết quả được chấp nhận.

## 10. Ranh giới với đơn hàng, thu tiền và hoàn một phần

### 10.1. Sau khi chấp nhận đặt hàng, sửa giỏ không sửa đơn

Giả sử giỏ gốc v10 được chấp nhận thành O-17, giữ A × 2/B × 1 và một suất G theo chính sách đặt hàng. Tổng đơn 930.000đ. Dòng A có tiền hàng ròng 540.000đ, B 360.000đ, phí 30.000đ. Một yêu cầu giảm lượng ở giỏ đã chốt phải trả trạng thái phù hợp và dẫn người mua tới xử lý đơn, không thay số tiền O-17 thành 730.000đ như nhánh sửa giỏ chưa cam kết.

Khách có thể có một giỏ mới trong lúc O-17 chờ giao. Xóa B khỏi giỏ mới không hủy B của O-17. Định danh dòng giỏ và dòng đơn phải được liên kết khi chuyển đổi nhưng không phải cùng một quyền sửa.

### 10.2. Tiền đến muộn sau khi chỗ giữ đã hết

Nhánh độc lập: O-17 được chấp nhận nhưng chưa thu; đến hết hạn, lượng giữ và suất được giải phóng hợp lệ. Khách khác đã giữ B cuối. Một khoản tiền thực nhận 930.000đ đến sau không cho phép lấy lại B hoặc khôi phục giỏ như đơn có thể giao bình thường.

Ca mẫu chọn không thực hiện O-17 khi không còn đủ hàng và hoàn lại toàn bộ khoản thực nhận 930.000đ theo một nghĩa vụ hoàn được theo dõi riêng. Trong lúc hoàn đang chờ, ghi “đã nhận tiền, đang xử lý hoàn”, không ghi “chưa thu tiền” hoặc “đã hoàn xong”. Cùng thông báo thu đến lại không tạo thêm đơn, suất quà hoặc khoản hoàn thứ hai. Không mở nút khôi phục D-17 để giải quyết một khoản thu muộn của đơn.

### 10.3. Trả một phần dùng cam kết lịch sử, không dùng phép sửa giỏ hiện tại

Nhánh thành công độc lập: O-17 thu đủ 930.000đ và giao đủ. Khách trả B đủ điều kiện; chính sách ca này bảo lưu phân bổ giá A, không hoàn phí giao đã thực hiện. Giả sử G đã được giải quyết theo một chính sách cho khách giữ quà không tính thêm tiền trong ca trả này. Khi đó quyền hoàn tiền hàng B là **360.000đ**, không phải giá hiện tại 400.000đ hay chênh lệch khi xóa B ở giỏ là 300.000đ.

Sau hoàn thành công, tiền ròng là 930.000 − 360.000 = **570.000đ**, bằng A 540.000đ + phí 30.000đ. Không tính thêm tiền hoàn cho G giá 0. Nếu có chính sách thu hồi quà hoặc xét lại ưu đãi, phải công bố và tính nhánh đó riêng; không ngầm khấu trừ giá tham khảo của G.

Trong lúc khoản hoàn 360.000đ đang xử lý, nó phải chiếm quyền hoàn tương ứng để một nhân viên khác hoặc một yêu cầu gửi lại không hoàn thêm 360.000đ. Việc hàng B về kho kiểm tra không mặc nhiên tăng tồn bán được; quyết định nhận hàng, khả năng bán lại và tiền hoàn là các sự kiện khác nhau.

## 11. Dữ liệu và tiêu chí nghiệm thu theo kết quả quan sát được

### 11.1. Bộ dữ kiện tối thiểu của kết quả sửa giỏ

| Nhóm | Nội dung cần có | Dùng để kiểm chứng |
|---|---|---|
| Đích thao tác | Giỏ, dòng ổn định, lần xóa nếu có, chủ thể được phép | Không sửa nhầm dòng khác cấu hình hoặc giỏ người khác |
| Ý định | Mã thao tác, loại đặt lượng/xóa/khôi phục, lượng đích, phiên bản căn cứ | Phân biệt gửi lại với ý định mua mới |
| Kết quả | Đã chấp nhận/từ chối/đang xử lý/xung đột, phiên bản mới | Không suy thành công chỉ từ lần bấm |
| Nội dung dòng | Cấu hình, lượng hợp lệ, chọn mua, quan hệ bộ/quà | Khôi phục đúng thứ khách từng chọn |
| Tiền và quyền | Giá, từng lớp giảm, phân bổ, phí, tổng, quyền/quà dự kiến | Tổng và dòng cùng bản, khớp phép tính |
| Khả năng mua | Kết quả xét, lý do không đủ, mốc kiểm tra, có giữ hay không | Không quảng bá kiểm tra tồn thành giữ hàng |
| Dữ kiện khôi phục | Lần xóa, nội dung tối thiểu, hạn, đã khôi phục hay chưa | Không thêm lượng hai lần hoặc tái dùng lần xóa cũ |
| Chuyển đổi | Đơn được tạo từ bản giỏ nào, kết quả chấp nhận | Không sửa giỏ làm biến đổi cam kết đơn |

Không cần đưa mọi khóa kỹ thuật lên màn hình, nhưng phải có đủ liên kết để người kiểm thử nhìn ra một thao tác chỉ tạo một kết quả. Không dùng số thứ tự vị trí dòng hoặc chỉ tên sản phẩm làm bằng chứng định danh.

### 11.2. Ma trận 24 tình huống trọng tâm

| Mã | Điều kiện và hành động | Kết quả nghiệm thu |
|---|---|---|
| AC01 | Giỏ gốc v10, giảm A từ 2 xuống 1 | A 300.000đ/B 400.000đ, M100 bằng 0, mất quyền quà dự kiến, tổng 730.000đ |
| AC02 | Giỏ gốc, tăng A lên 3 | Giảm A/B là 69.231/30.769đ; tiền hàng ròng 1.200.000đ; tổng 1.230.000đ |
| AC03 | Yêu cầu A = 4 khi trần hiện tại 3 | Không nhận thay đổi; giữ bản được chấp nhận, gợi ý tối đa 3 nhưng không tự chọn |
| AC04 | Nhập số âm, chữ, chuỗi rỗng hoặc lượng sai bước | Báo đúng ràng buộc, không biến thành lượng 1 hoặc cập nhật tổng bằng dữ liệu lỗi |
| AC05 | Nhập 0 theo chính sách mẫu | Không coi là lượng mua hợp lệ; hướng dẫn dùng xóa, không âm thầm xóa |
| AC06 | Hai dòng khác cấu hình dùng chung giới hạn tổng 3 | Tăng lượng không làm tổng nhu cầu vượt 3; tách dòng không lách hạn mức |
| AC07 | Xóa L-B gốc | B rời tập hiện hữu; A × 2; tổng 630.000đ, M100 chưa đủ điều kiện, không có quà dự kiến |
| AC08 | Bỏ chọn B thay vì xóa | B còn ở giỏ và chưa tham gia tập thanh toán; không có quyền khôi phục lần xóa giả |
| AC09 | Xóa dòng cha của bộ bán nguyên bộ | Không còn thành phần mồ côi hoặc dịch vụ đi kèm vẫn bị thu riêng trái chính sách |
| AC10 | Xóa một thành phần bắt buộc của bộ | Chặn hoặc yêu cầu quyết định đúng phạm vi; không giữ bộ thiếu thành phần như hợp lệ |
| AC11 | D-17 lúc 10:00:00, khôi phục lúc 10:00:12, điều kiện không đổi | B × 1 được khôi phục đúng cấu hình/chọn mua; xét lại M100/quà; tổng 930.000đ |
| AC12 | Khôi phục đến đúng 10:00:30 | Đã hết hạn; không lùi mốc xóa; thêm lại nếu muốn là ý định mới |
| AC13 | Khôi phục khi B tăng giá 450.000đ | Bản mới dự kiến tổng 980.000đ; có chênh lệch và chấp thuận theo chính sách, không thu theo 930.000đ |
| AC14 | Khôi phục khi B cuối đã thuộc cam kết người khác | Không lấy lại hàng hoặc báo đủ để chốt; giữ kết quả chưa khôi phục hợp lệ |
| AC15 | Sau xóa B, khách đã sửa A; khôi phục B | Không kéo A về lượng cũ; xét trên giỏ hiện tại, có xử lý phiên bản |
| AC16 | B được thêm thủ công trước khi khôi phục D-17 | Theo ca mẫu, yêu cầu kiểm tra lượng hiện tại; không tự cộng thành 2 |
| AC17 | Gửi lại cùng mã đặt lượng cùng nội dung | Một lần thay đổi, trả kết quả cũ/hiện tại đúng thao tác; không tăng thêm lượng |
| AC18 | Cùng mã thao tác nhưng lượng đích khác | Báo xung đột nội dung; không chọn nội dung đến sau làm ý định cũ |
| AC19 | Hai tab đặt A = 3 và A = 1 cùng căn cứ v20 | Chỉ một bản nhận trước; bản còn lại xung đột và đọc lại; không ghi đè mất thay đổi |
| AC20 | Phản hồi lượng 3 cũ đến sau bản lượng 2 mới | Màn hình và tổng không quay về bản cũ; giữ phiên bản mới hoặc đọc lại |
| AC21 | Hai yêu cầu khôi phục cùng D-17 được nhận gần nhau | Chỉ một lần khôi phục; không thêm hai B hoặc hai suất G |
| AC22 | Sửa/xóa giỏ cạnh tranh với chấp nhận đặt hàng | Một bản giỏ được chốt; thao tác đến sau không sửa đơn; checkout bản cũ không thu theo nội dung chưa đồng ý |
| AC23 | Đơn đã giải phóng giữ, B hết, nhận tiền muộn 930.000đ | Không khôi phục hàng; một nghĩa vụ hoàn toàn bộ 930.000đ, phân biệt đang hoàn/hoàn xong |
| AC24 | O-17 thành công, trả B theo chính sách mục 10.3; gửi lại và nhận kết quả hoàn lặp | Chỉ hoàn 360.000đ một lần; ròng 570.000đ; không thêm hoàn quà hay tăng tồn bán ngay |

Các con số chỉ là kết quả của chính sách mẫu. Khi thay mức ngưỡng hoặc cách xét quyền, phải đổi cả dữ kiện, dự kiến và tiêu chí, không giữ lại tổng cũ chỉ vì mẫu kiểm thử đã có sẵn.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả đối với khách hoặc đối soát | Cách sửa đặc tả |
|---|---|---|
| Coi mỗi thông điệp `+1` là một lần mua mới | Mất mạng làm lượng tăng hai lần | Nhận diện ý định, chống lặp theo mã/nội dung và có cách đọc kết quả chưa biết |
| Dùng cùng mã cho nhiều lần bấm thật sự khác nhau | Bấm hai lần nhưng chỉ tăng một lần | Phân biệt lần bấm mới với lần gửi lại của chính lần bấm trước |
| Chỉ tính lại dòng vừa sửa | Mã, quà, phí và tổng của giỏ lệch nhau | Xác định tập ảnh hưởng và trả một bản kết quả nhất quán |
| Tự ép lượng về mức tối đa | Khách mua lượng khác ý định mà không biết | Từ chối/gợi ý hoặc có chấp thuận lượng một phần rõ ràng |
| Dùng vị trí hiển thị để xóa | Sắp xếp lại giỏ làm mất dòng khác | Dùng định danh ổn định gắn với cấu hình và lần thao tác |
| Để lượng 0 thay cho xóa/bỏ chọn | Dòng ma còn ảnh hưởng ngưỡng hoặc sang đơn | Chốt ba hành động riêng và cách tham gia tổng của từng trạng thái |
| Xóa hàng mua nhưng giữ quà vô điều kiện | Phát quyền vượt chính sách hoặc thiếu quà thật khi giao | Xét lại quyền và quan hệ phụ thuộc; không đồng nhất quyền với dòng hiện vật |
| Khôi phục cả bản giỏ cũ | Mất các thay đổi khách làm sau lần xóa | Khôi phục đúng ý định đã xóa trên trạng thái hiện tại, xử lý xung đột |
| Khôi phục luôn giá/tồn cũ | Hứa giá không được bảo lưu hoặc bán vượt tồn | Kiểm tra điều kiện hiện tại và công khai chênh lệch; giữ hàng/giá phải có cam kết riêng |
| Dòng được thêm thủ công rồi vẫn tự khôi phục thêm | Nhân đôi số lượng hoặc vượt hạn mức | Chốt chính sách gộp có kiểm soát hay yêu cầu quyết định, phân xử nguyên vẹn |
| Phản hồi cũ ghi đè trạng thái mới | Số lượng và tổng nhảy lùi, khách chốt nhầm | Dùng phiên bản cùng kết quả, không nhận trạng thái cũ như bản hiện tại |
| Xóa giỏ không có giữ nhưng vẫn “hoàn tồn” | Tồn bán được tăng giả | Phân biệt kiểm tra với giữ, chỉ giải phóng lượng thực sự đang giữ |
| Sửa giỏ đã chốt để hủy một phần đơn | Giá lịch sử và nghĩa vụ thu/hoàn bị viết lại | Chuyển sang quy trình đơn, giữ bản cam kết và dùng quyền thao tác phù hợp |
| Lấy chênh lệch xóa giỏ làm tiền hoàn | Hoàn sai khi ưu đãi đã chốt khác kết quả tính lại giỏ | Dùng tiền thực trả theo dòng, chính sách hủy/trả và lịch sử hoàn đã/đang thực hiện |

## Bài thực hành

### Bài 1. Lượng đích, mã giảm và một lần xóa

Một giỏ độc lập có X × 2, giá 180.000đ/chiếc; Y × 1, giá 240.000đ. Cả hai được chọn. Mã M60 giảm 60.000đ khi nền trước mã ít nhất 500.000đ, phân bổ tỷ trọng tiền hàng; phí giao 20.000đ. Không có quà hoặc giảm khác, chưa có giữ tồn hay thu tiền. X tối đa 3 chiếc, Y tối đa 1 chiếc. Mọi ràng buộc khác đều hợp lệ.

Yêu cầu:

1. Tính tổng gốc, giảm từng dòng và tiền hàng ròng từng X.
2. Xét hai nhánh độc lập từ giỏ gốc: đặt X = 1; đặt X = 3. Tính nền, giảm, tổng gồm phí. Với nhánh X = 3, dùng phần nguyên rồi phần dư theo phần lẻ lớn nhất, hòa theo định danh ổn định; phân bổ tới ba X theo cùng nguyên tắc.
3. Từ giỏ gốc, xóa Y rồi khôi phục trong hạn khi điều kiện không đổi. Tính tổng sau mỗi bước và giải thích vì sao chưa có giao dịch hoàn tiền.
4. Cùng mã thao tác đặt X = 3 được gửi ba lần. Nêu lượng cuối và số lần quyền giảm được tạo.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Nền gốc 600.000đ, đủ M60. X nhận 36.000đ giảm, còn 324.000đ, mỗi X ròng 162.000đ; Y nhận 24.000đ giảm, còn 216.000đ. Tổng ròng 540.000đ + phí 20.000đ = **560.000đ**.
2. Nhánh X = 1: nền 180.000 + 240.000 = 420.000đ, không đủ mã, tổng **440.000đ**. Nhánh X = 3: nền 780.000đ; giảm lý tưởng X 41.538,461…đ, Y 18.461,538…đ. Phần nguyên 59.999đ nên 1đ dư về Y: X giảm 41.538đ, Y giảm 18.462đ. X ròng 498.462đ, mỗi X ròng 166.154đ; Y ròng 221.538đ. Tổng ròng 720.000đ + phí 20.000đ = **740.000đ**. Không cộng hai nhánh với nhau.
3. Xóa Y còn nền X 360.000đ, mất mã, tổng **380.000đ**. Khôi phục hợp lệ xét lại nền 600.000đ nên về **560.000đ**. Chưa thu tiền nên không có hoàn 180.000đ hay 216.000đ; chỉ có thay đổi báo giá giỏ.
4. Nếu thao tác được chấp nhận, lượng X là 3 một lần, không phải 5. M60 vẫn chỉ là một khoản giảm 60.000đ của một bản giỏ, không có ba lượt sử dụng hay ba khoản giảm. Trong chính sách chưa giữ trên giỏ, cũng chưa có lượt mã được tiêu dùng.

</details>

### Bài 2. Khôi phục không phải quay lui toàn bộ giỏ

Giỏ C-28 có P × 2 giá 250.000đ/chiếc và Q × 1 giá 500.000đ; phí giao 25.000đ. Mã M90 giảm 90.000đ khi nền trước mã từ 900.000đ, áp cho cả hai dòng theo tỷ trọng; không có quà hoặc giảm khác. Xóa Q được chấp nhận 09:00:00; hạn khôi phục 30 giây, đúng mốc cuối không hợp lệ. Lúc 09:00:08 khách tăng P lên 3 được chấp nhận. Giá Q đổi thành 550.000đ lúc 09:00:10, không bảo lưu giá giỏ. Có đủ hàng. Mọi thao tác nêu trong từng nhánh đều hợp lệ về chủ thể.

Yêu cầu:

1. Tính tổng gốc và tổng sau xóa Q, sau tăng P.
2. Lúc 09:00:15 khách khôi phục. Cần giữ lại lượng P nào? Tính bản giá mới, phân bổ M90 đến đồng theo phần dư lớn nhất và tổng phải trả dự kiến.
3. Nếu khách chưa chấp thuận giá mới, màn hình có được coi Q đã khôi phục vào tập thanh toán không theo chính sách mẫu của bài? Cần giải thích gì?
4. Hai nhánh độc lập: yêu cầu đến lúc 09:00:30; hoặc trước yêu cầu, Q đã được thêm thủ công lượng 1. Nêu cách xử lý, không cộng số lượng giữa các nhánh.

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Gốc nền 1.000.000đ, M90 90.000đ, tổng **935.000đ**. P/Q giảm 45.000đ mỗi dòng; P ròng 455.000đ, Q 455.000đ. Xóa Q còn P 500.000đ, không đủ mã, tổng **525.000đ**. Tăng P lên 3 có nền 750.000đ, vẫn không mã, tổng **775.000đ**.
2. Phải giữ P × 3, không phục hồi về P × 2. Bản mới có P 750.000đ, Q 550.000đ, nền 1.300.000đ, đủ M90. Giảm lý tưởng P 51.923,076…đ, Q 38.076,923…đ. Sau cấp 1đ dư cho Q, giảm P 51.923đ, Q 38.077đ; ròng P 698.077đ, Q 511.923đ. Tổng ròng 1.210.000đ + phí 25.000đ = **1.235.000đ**. Nếu cần phân bổ P, hai đơn vị ròng 232.692đ, một đơn vị 232.693đ theo định danh ổn định.
3. Chưa. Đây là đề nghị khôi phục kèm giá thay đổi, phải nói rõ Q tăng 50.000đ, M90 nay đủ ngưỡng trên tập mới và tổng dự kiến là 1.235.000đ. Chưa được cho chốt theo 935.000đ hoặc giả định khách đã đồng ý tổng mới. Các thay đổi P đã được chấp nhận trước vẫn còn hiệu lực.
4. Đúng 09:00:30 là hết hạn của lần xóa; muốn mua Q thì dùng một ý định thêm mới. Nếu Q đã thêm thủ công lượng 1 trước đó, ca mẫu báo xung đột/yêu cầu kiểm tra lượng, không tự thành Q × 2. Cần phân biệt trường hợp ấy với cùng yêu cầu khôi phục đã thành công rồi bị gửi lại, vốn phải trả kết quả thành công cũ.

</details>

### Bài 3. Hai tab, dòng vừa xóa và quyền hoàn của đơn

Tình huống độc lập bắt đầu từ giỏ G-17 v10 của mục 5. T1 gửi thao tác đặt A = 3 với mã U-A31 dựa v10. T2 gửi xóa B với mã D-B31 cũng dựa v10. Chính sách phiên bản của bài được áp dụng; không tự thử lại thao tác xung đột như ý định mới. Một nhánh thành công khác bắt đầu lại từ v10 được chấp nhận thành O-17, thu 930.000đ và giao đủ; khách trả B theo chính sách mục 10.3.

Yêu cầu:

1. Nếu U-A31 được chấp nhận trước, nêu kết quả lượng, tổng và cách xử lý D-B31. Nếu khách vẫn muốn xóa B sau khi đọc bản mới, bước nào cần diễn ra trước khi gửi lại ý định xóa?
2. Một phản hồi cũ v10 đến sau v11 với A × 3. Màn hình có được quay về tổng gốc không? Nêu dữ kiện để phát hiện.
3. Nhánh độc lập: D-B31 được chấp nhận trước, sau đó T1 gửi lệnh sửa B bằng mã dòng cũ. Có được coi đó là thêm lại không? Nếu khách bấm khôi phục D-B31 hai lần, cần bảo toàn điều gì?
4. Trong nhánh O-17 đã giao, đề xuất hoàn 300.000đ vì giỏ từ 930.000 xuống 630.000đ có đúng không? Tính số hoàn, tiền ròng và cách xử lý khi kết quả hoàn đến hai lần; phân biệt với nhận B vào kho kiểm tra.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. U-A31 chấp nhận tạo bản mới A × 3/B × 1, tổng **1.230.000đ**, phân bổ giảm 69.231/30.769đ. D-B31 dựa v10 đã cũ phải nhận xung đột, không tự xóa. Khách phải đọc bản mới, thấy lượng/giá/quyền hiện tại và xác nhận ý định xóa mới trên phiên bản mới; ý định mới có mã phù hợp, không đổi nội dung của D-B31 cũ để lách chống lặp.
2. Không. So phiên bản của kết quả và giỏ đang hiển thị; không dùng một phản hồi v10 để ghi đè v11. Có thể hiển thị kết quả thao tác cũ trong lịch sử mà không thay trạng thái giỏ hiện tại; nếu chưa chắc, đọc lại bản hiện hành.
3. Lệnh sửa B cũ không tự thêm lại B đã xóa; trả trạng thái dòng/phiên bản phù hợp. Khôi phục là thao tác có chủ đích gắn D-B31 và điều kiện hiện tại. Hai lần khôi phục cùng lần xóa chỉ có một kết quả, tối đa một B theo lượng đã xóa, không nhân quà, không giành hàng đã thuộc khách khác.
4. Không đúng: 300.000đ là chênh lệch báo giá khi xóa B ở giỏ chưa chốt, không phải tiền hàng ròng B của đơn. Trong O-17, B thực trả **360.000đ**; hoàn thành công một lần để tiền ròng còn **570.000đ** = A 540.000đ + phí 30.000đ. Trong lúc chờ, khoản hoàn vẫn chiếm quyền; hai thông báo thành công chỉ ghi một khoản 360.000đ. Nhận B vào khu kiểm tra không đồng nghĩa B đã đủ điều kiện tăng tồn bán được; không phát thêm tiền hoàn cho món quà giá 0 được cho giữ theo giả định của nhánh này.

</details>

### Bài 4. Thiết kế khôi phục có báo giá mới và khoản hoàn đang chờ

Ca độc lập C-62 có Z × 3, 170.000đ/chiếc và W × 1, 290.000đ. Mã C80 giảm 80.000đ trên toàn bộ hàng mua khi nền trước mã từ 750.000đ; phân bổ tỷ trọng, dùng phần dư lớn nhất như các bài trước. Phí 25.000đ cố định; không quà, điểm hoặc giảm khác. Mọi dòng đang chọn, chưa giữ hàng/tiền, đủ trần mua. Xóa W lúc 11:00:00 tạo c6 từ c5; hạn khôi phục trước 11:00:30. Lúc 11:00:10, khách giảm Z từ 3 xuống 2 thành công, tạo c7. W đổi giá 310.000đ lúc 11:00:15, không bảo lưu. Đề nghị khôi phục U-R62 được tạo 11:00:20 dựa c7; phải có chấp thuận giá mới và vẫn kiểm tra hạn lúc chấp nhận.

Có hai nhánh **độc lập**: A chấp thuận được nhận và hợp lệ lúc 11:00:25; B chỉ nhận chấp thuận lúc 11:00:31. Không có biến động khác. Nhánh A sau đó chốt c8 thành O-62 khi giữ đủ hàng; thu và giao đủ. Khách trả W đủ điều kiện, chính sách bảo lưu tiền Z và không hoàn phí. Một khoản hoàn HT-W62 đang chờ; yêu cầu trả và thông báo tiền có thể đến lặp.

Yêu cầu:

1. Tính tổng c5, phân bổ C80 đến từng Z và W; tính tổng c6, c7 khi chưa khôi phục.
2. Lập kết quả của hai nhánh A/B: lượng Z cần giữ, tổng đề nghị khi W giá mới, hiệu lực mã và phiên bản nào được chấp nhận. Nêu vì sao đề nghị U-R62 chưa có nghĩa W đã được chọn mua trở lại.
3. Nhánh A: tính nghĩa vụ thu, quyền hoàn W, khoản đang chiếm quyền khi HT-W62 chờ và ròng sau hai thông báo thành công. Phân biệt nhận W vào kiểm tra với bán lại W.
4. Nhánh độc lập từ c7: W đã được thêm thủ công lượng 1 trước khi chấp nhận khôi phục. Chọn kết quả theo chính sách không tự gộp của bài. So sánh với gửi lại U-R62 vốn đã thành công ở nhánh A sau hết cửa sổ.
5. Bàn giao tối thiểu năm GWT phủ: đổi giá/hạn, chống lặp, phiên bản, quyền hoàn đang chờ và tồn cuối. Với tồn cuối, giả sử tại lúc chốt nhánh A, W đã thuộc giữ của người khác và không nhận đơn thiếu hàng; chưa có tiền thực nhận. Nêu dữ kiện để vận hành giải thích từng kết quả.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. c5 có nền 800.000đ, C80 80.000đ. Z nhận giảm 51.000đ, còn 459.000đ; mỗi Z giảm 17.000đ, ròng 153.000đ. W nhận giảm 29.000đ, ròng 261.000đ. Tổng ròng 720.000đ + phí 25.000đ = **745.000đ**. c6 sau xóa chỉ còn Z × 3, nền 510.000đ dưới ngưỡng, tổng **535.000đ**. c7 còn Z × 2, nền 340.000đ, tổng **365.000đ**. Đó là các bản báo giá nối tiếp, chưa phát sinh hoàn.
2. Cả hai nhánh phải giữ Z × 2 đã được khách chấp nhận ở c7, không quay về 3. Đề nghị gồm Z 340.000đ + W 310.000đ = 650.000đ, dưới ngưỡng C80, không giảm; tổng **675.000đ**. Nhánh A chấp nhận trước hạn thành c8 với Z × 2/W × 1. Nhánh B không nhận khôi phục vì 11:00:31 đã qua hạn, giữ c7 và tổng 365.000đ; khách muốn W phải dùng ý định thêm mới. Trước khi chấp nhận, U-R62 chỉ là đề nghị, W chưa được đưa vào tập chọn mua và không được chốt một giỏ dựa trên sự đồng ý chưa nhận được.
3. O-62 thu 675.000đ một lần. W thực trả 310.000đ vì bản c8 không hưởng C80; không dùng 261.000đ của c5 hoặc giá tham chiếu 290.000đ. HT-W62 chờ chiếm **310.000đ** quyền hoàn: thành công 0đ, đang xử lý 310.000đ, phần còn được phép lập thêm cho cùng W là 0đ. Hai thông báo thành công cùng khoản chỉ ghi hoàn 310.000đ một lần; ròng **365.000đ** = Z 340.000đ + phí 25.000đ. W vào kiểm tra không tự tăng tồn bán được và không tạo một lần hoàn thứ hai.
4. Theo chính sách mẫu, W thêm thủ công gây xung đột cho khôi phục tự động; cho xem lượng hiện có và quyết định lại, không thành W × 2 hay đánh dấu U-R62 đã thêm thành công. Ngược lại, nếu U-R62 đã thành công ở nhánh A và còn trong thời hạn lưu kết quả, gửi lại đúng nội dung sau 11:00:30 phải trả c8/kết quả cũ, không lấy cửa sổ hiện tại để biến giao dịch thành thất bại. Nếu giỏ đã có bản mới hơn, tách lịch sử kết quả U-R62 khỏi bản hiện tại, không làm màn hình lùi về c8.
5. Một bộ GWT đạt yêu cầu: (a) đề nghị c7/675.000đ còn trước hạn, chấp thuận hợp lệ 11:00:25 thì tạo c8 đúng một lần; cùng đề nghị chỉ chấp thuận 11:00:31 thì không tạo c8; (b) U-R62 đã thành công, gửi lại cùng mã/nội dung thì đọc kết quả, không thêm W; khác nội dung báo xung đột; (c) giỏ đã có phiên bản tiếp theo sau c7 trước chấp thuận thì trả chênh lệch/xung đột, không ghi đè lượng khách mới chọn; (d) HT-W62 chờ, hồ sơ thứ hai cùng W đến thì không cấp thêm 310.000đ, kết quả tiền lặp không cộng thêm; (e) c8 hợp lệ nhưng W cuối không giữ được thì chưa chấp nhận O-62 đủ hàng, không tự lấy hàng người khác, không thu tiền hoặc đánh dấu đã hoàn khi chưa nhận tiền. Dữ kiện gồm giỏ/dòng/lần xóa, mã thao tác/nội dung/phiên bản, hạn và mốc nhận chấp thuận, báo giá 675.000đ, bản giữ, đơn và phân bổ theo đơn vị, hồ sơ trả, mã khoản hoàn cùng trạng thái thành công/đang chờ. Không tái sử dụng cùng số phiên bản cho nội dung khác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao gửi lại lệnh “đặt lượng bằng 3” không đủ an toàn nếu thiếu định danh ý định và phiên bản căn cứ?
2. Xóa dòng khác bỏ chọn ở điểm nào, dù hai hành động có thể tạo cùng tổng thanh toán?
3. Vì sao khôi phục phải xét lại giá và quyền, còn yêu cầu khôi phục đã thành công gửi lại sau hạn vẫn có thể được trả thành công?
4. Nếu khách đổi một dòng khác trong khi chờ đồng ý giá khôi phục, chỉ kiểm tra tổng cuối có đủ để chấp nhận không?
5. Trong giỏ thường chưa giữ hàng, xóa một dòng làm tăng tồn khả dụng có sai không? Nếu có giữ trên giỏ thì cần giải phóng phần nào?
6. Vì sao B của O-17 được hoàn 360.000đ thay vì 300.000đ chênh lệch khi xóa B khỏi giỏ gốc, và vì sao “đang hoàn” phải được tính vào hạn mức?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Lượng đích tránh cộng chênh lệch nhiều lần nhưng có thể ghi đè một ý định mới hơn. Mã/nội dung giúp nhận diện lần gửi lại; phiên bản giúp biết lệnh dựa trên bản nào. Hai lần khách thực sự quyết định khác nhau không được gộp thành một lần chỉ vì cùng lượng đích.
2. Bỏ chọn vẫn giữ dòng để khách quay lại chọn mua và không tạo lần xóa; xóa bỏ dòng hiện hữu và có thể tạo một quyền khôi phục có hạn. Quan hệ bộ/quà, dữ kiện tối thiểu và thông báo phải đúng hành động, không suy chúng giống nhau vì tổng tiền bằng nhau.
3. Khôi phục chưa thực hiện là xin chấp nhận một ý định mới trên điều kiện hiện tại, không phải bảo lưu quá khứ. Gửi lại thao tác đã thành công chỉ đọc kết quả trong thời hạn lưu; kiểm tra lịch sử chống lặp trước điều kiện cửa sổ hiện tại để không đảo sai thành công hoặc thêm lượng lần nữa.
4. Không. Tổng bằng nhau vẫn có thể khác lượng, phân bổ, nhà bán hoặc quyền. Phải đánh giá đúng bản giỏ, phạm vi đồng ý và điều kiện tại lúc chấp nhận; thay đổi có xung đột phải được báo và quyết định lại, không dùng sự đồng ý cho bản cũ.
5. Sai ở giỏ không giữ: chưa có phần cam kết nào để giải phóng, ghi tăng làm tồn bán được tăng giả. Nếu đang giữ thật, chỉ giải phóng lượng còn giữ thuộc dòng/giỏ đó, chưa chuyển sang đơn hoặc xuất; gửi lại không giải phóng lần hai. Khôi phục phải xin giữ mới nếu chính sách có giữ.
6. O-17 đã chốt B ròng 360.000đ; 300.000đ là hiệu số báo giá của giỏ sau khi đồng thời mất mã, không phải tiền lịch sử B. Khoản đang hoàn chiếm quyền vì có thể hoàn thành sau đó; bỏ qua nó cho phép hồ sơ khác cấp trùng trước khi phản hồi tiền tới.

</details>

## Checklist nghiệm thu

- [ ] Chốt ý nghĩa lượng đích/chênh, đơn vị, bước lượng, mức tối thiểu/tối đa và cách xử lý nhập 0 hoặc lỗi.
- [ ] Chứng minh hai lần bấm mới khác một thao tác gửi lại; cùng mã khác nội dung không ghi đè ý định cũ.
- [ ] Dùng đúng định danh dòng/cấu hình/nhà bán và lần xóa, không dùng vị trí hiển thị để xóa hoặc khôi phục.
- [ ] Tái tính cả tập chọn mua: lượng, mã, phân bổ từng đơn vị, quà, phí và tổng cùng thuộc một bản được chấp nhận.
- [ ] Kiểm thử xóa, bỏ chọn, xóa cha combo và thành phần bắt buộc; không để lại phụ thuộc mồ côi.
- [ ] Đối chiếu hạn khôi phục trước/đúng/sau mốc cuối và chấp thuận giá tới muộn; không kéo dài hạn khi chờ đồng ý.
- [ ] Giữ thay đổi hợp lệ trên dòng khác khi khôi phục; xử lý dòng thêm thủ công và hai yêu cầu khôi phục không nhân lượng.
- [ ] Thử giá đổi, mã hết hạn và món cuối đã thuộc khách khác; không khôi phục giá/tồn không được bảo lưu.
- [ ] Xử lý phiên bản nhiều tab, phản hồi cũ và sửa cạnh tranh chốt đơn; màn hình không lùi, đơn không bị sửa qua giỏ cũ.
- [ ] Chứng minh giỏ không giữ không có bút toán giải phóng; giỏ có giữ chỉ điều chỉnh đúng phần thực sự đang giữ.
- [ ] Đối soát tiền đến muộn với một nghĩa vụ hoàn và trạng thái thật; không nhận lại hàng đã thuộc cam kết khác.
- [ ] Kiểm chứng trả một phần bằng phân bổ lịch sử, cộng cả hoàn đang chờ vào phần đã cấp quyền; nhận hàng kiểm tra không tự tăng tồn bán.

## Ghi nhớ

Điểm cần giữ sau bài: tăng giảm, xóa và khôi phục phải bảo toàn ý định theo dòng cùng một bản tiền/quyền nhất quán. Ý định có thể được khôi phục, nhưng giá, khả dụng và cam kết tài chính không được quay lại quá khứ chỉ vì khách bấm một nút “Khôi phục”.

## Tài liệu tham khảo

1. [Shopify — Ajax Cart API reference](https://shopify.dev/docs/api/ajax/reference/cart). Tra cứu cập nhật lượng và nhận diện dòng; so sánh cách xóa bằng lượng 0 của API với chính sách số lượng 0 được chốt riêng trong bài.
2. [commercetools — Carts API](https://docs.commercetools.com/api/projects/carts). Tra cứu các thao tác thay lượng, bỏ dòng, tính lại giỏ và phiên bản khi cụ thể hóa yêu cầu trên một nền tảng.
3. [IETF — RFC 9110, Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-13). Tra cứu tiền điều kiện và đánh giá phiên bản khi bảo vệ một thay đổi; không thay thế quy tắc nhận diện ý định mua hoặc quyền khôi phục.

Các nguồn là tài liệu đối chiếu khi triển khai, không quy định mọi cửa hàng phải dùng cùng chính sách. Cửa sổ 30 giây, ngưỡng M100, không tự gộp khôi phục và cách xử lý quà là dữ kiện mẫu đã công khai, không được gán thành mặc định của các nền tảng tham khảo.

