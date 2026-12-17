# Quản lý giới hạn lượt dùng theo mã, khách và chiến dịch

> **Trọng tâm:** Đặc tả giới hạn lượt theo mã, khách và chiến dịch bằng đúng đơn vị đếm, phạm vi và vòng đời quyền của từng lần mua. **Nguyên tắc cốt lõi:** Mọi giới hạn bắt buộc phải cùng còn chỗ khi nhận đơn; chuyển giữ sang dùng không trừ thêm và hoàn tiền không tự khôi phục lượt.

## Mục tiêu học tập

- Phân biệt trần toàn mã, khách-mã, toàn chiến dịch và khách-chiến dịch bằng khóa phạm vi cụ thể.
- Tính lượng chiếm và chỗ nhận mới từ lượt đang giữ, đã dùng và các điều chỉnh có tham chiếu.
- Thiết kế sự kiện giữ, chuyển dùng, giải phóng và khôi phục cho trả trước hoặc COD mà không đếm lặp.
- Kiểm chứng lượt cuối, hai giỏ cùng khách, hạn giữ qua giờ đóng và yêu cầu gửi lại bằng bằng chứng có thể tái hiện.
- Đối chiếu số lượt với từng dòng hưởng, phân bổ thực trả và khoản hoàn lịch sử khi xử lý một phần đơn.

## 1. Một mã còn lượt chưa có nghĩa lần mua này còn quyền dùng

Khách nhập một mã đang còn hạn và được báo giảm 100.000đ. Cùng lúc đó, khách có thể mở một giỏ khác trên ứng dụng; một người khác có thể tranh lượt cuối của mã; và một mã khác trong cùng chiến dịch có thể vừa dùng hết giới hạn chung. Nếu mỗi màn hình chỉ kiểm một bộ đếm “đã dùng”, cả ba lần mua đều có thể được hứa cùng một quyền không còn tồn tại.

Bài toán không dừng ở việc thêm trường `max_uses` cho mã. Người phân tích nghiệp vụ phải chỉ ra **đếm việc gì, đếm cho ai, trong phạm vi nào, từ sự kiện nào và khi nào được trả lại quyền**. Kết quả đếm phải nối được với đúng giỏ, đúng dòng hưởng, một lần nhận đơn và một lịch sử tiền có thể đối chiếu.

Bài học tập trung vào các giới hạn lượt của mã ưu đãi trong thương mại điện tử. Những tình huống dưới đây là chính sách giả định để học cách đặc tả; chúng không phải mặc định của một nền tảng hoặc quy định bắt buộc với mọi cửa hàng. Giá và tiền được dùng để minh họa quyền của từng dòng, không thay thế bài toán kế toán hay cấu hình kỹ thuật chi tiết.

Sau khi hoàn thành, người học cần xây được:

- Một bảng hợp đồng giới hạn theo mã, khách, chiến dịch và mối liên hệ giữa các giới hạn.
- Một vòng đời quyền giữ, dùng và giải phóng không đếm hai lần cùng một lần mua.
- Bảng quyết định cho lượt cuối, nhiều giỏ của cùng khách, đổi mã và yêu cầu gửi lại.
- Căn cứ giải thích vì sao giỏ được giảm ở bước xem trước nhưng chưa chắc được cam kết lượt.
- Tiêu chí nghiệm thu nối số lượt với lượng hàng, tiền đã chấp nhận và hoàn một phần sau mua.

## 2. Chốt đơn vị đếm trước khi chọn giới hạn

### 2.1. “Một lượt” phải là một sự kiện nghiệp vụ có định danh

Câu “mỗi khách được dùng một lần” còn thiếu ít nhất ba điều: khách nào được nhận diện, hành động nào được tính là dùng và giới hạn áp vào mã hay toàn chiến dịch. Không được suy ba điều này từ vị trí nhập mã trên giao diện.

| Đơn vị có thể được chọn | Ví dụ về điều đang bị giới hạn | Không được tự đồng nhất với |
|---|---|---|
| Lần sử dụng ưu đãi đã cam kết | Một quyền hưởng gắn với một đơn và mã | Số lần khách gõ mã hoặc bấm thử áp |
| Đơn có hưởng ưu đãi | Một đơn có ít nhất một dòng được giảm thực tế | Số dòng hoặc số kiện giao của đơn |
| Khách khác nhau đã hưởng | Một khách chỉ xuất hiện một lần trong tập người hưởng | Tổng số đơn đã dùng của các khách |
| Đơn vị hàng hưởng giảm | Mỗi chiếc được giảm chiếm một suất | Một lượt mã cho toàn giỏ |
| Lần phát hành hoặc nhận mã | Một mã được cấp cho một khách | Lần dùng mã thành công khi mua |

Bài này dùng **một lần sử dụng mã gắn với một đơn được chấp nhận** làm đơn vị theo dõi. Trong chính sách mẫu, đơn trả trước có quyền đang giữ khi được nhận, rồi chuyển sang đã dùng khi thanh toán được xác nhận hợp lệ. Hai giai đoạn thuộc cùng một lần sử dụng, không phải hai lượt. Đơn gồm ba sản phẩm vẫn chiếm một lượt nếu chỉ một mã của chiến dịch được áp.

Nếu doanh nghiệp chọn đếm số lượng hàng, cần thêm lượng của từng dòng vào quyền bị giữ. Không thể lấy bộ đếm một lượt của bài mẫu để giải bài toán “100 chiếc đầu tiên” mà không thay hợp đồng.

### 2.2. Lượt không phải tiền giảm, tồn kho hoặc ngân sách

Một lượt có thể tạo giảm 30.000đ ở giỏ nhỏ và 100.000đ ở giỏ lớn. Còn một lượt không chứng minh quỹ tài trợ đủ 100.000đ; đủ quỹ cũng không chứng minh khách chưa dùng hết lượt. Tương tự, mã còn lượt nhưng chiếc hàng cuối đã được người khác giữ thì đơn vẫn không được nhận theo lời hứa cũ.

Nên mô tả các tài nguyên độc lập:

| Tài nguyên | Đơn vị kiểm soát | Câu hỏi phải trả lời |
|---|---|---|
| Lượt của mã | Lần sử dụng | Mã này còn có thể cam kết thêm bao nhiêu lần? |
| Lượt của khách | Lần sử dụng theo người mua đã nhận diện | Lần mua này có vượt quyền cá nhân không? |
| Lượt chiến dịch | Lần sử dụng trên toàn tập mã liên quan | Nhiều mã có đang cùng ăn vào giới hạn chung không? |
| Ngân sách | Số tiền tài trợ theo đồng tiền xác định | Lợi ích dự kiến có nằm trong quỹ được phép cam kết không? |
| Hàng khả dụng | Lượng đúng SKU/chào bán/nguồn đáp ứng | Có đủ lượng để nhận đúng các dòng khách mua không? |

Phép tính giảm chỉ được dùng để xác định nghĩa vụ tiền và quỹ cần giữ. Không lấy số tiền giảm làm số lượt. Không lấy số lượng hàng trong giỏ làm số lượt nếu chính sách chưa chọn đơn vị đó.

## 3. Mô hình các phạm vi giới hạn cùng áp dụng

### 3.1. Ít nhất ba trục, thường có bốn ràng buộc

Một mã công khai có thể được nhiều khách dùng; một khách có thể được cấp nhiều mã; một chiến dịch có thể phát hành mã trên nhiều kênh. Vì vậy, cần phân biệt các khóa phạm vi sau.

| Phạm vi | Khóa nhận diện mẫu | Ví dụ giới hạn | Ý nghĩa |
|---|---|---|---|
| Toàn mã | `code_id` | Mã VIP100 tối đa 3 lượt | Tất cả khách cùng chia giới hạn của mã |
| Khách trên mã | `customer_id + code_id` | Mỗi khách tối đa 1 lượt VIP100 | Khách không dùng lại cùng mã ở đơn thứ hai |
| Toàn chiến dịch | `campaign_id` | Chiến dịch C12 tối đa 5 lượt | Mọi mã thuộc C12 cùng chia một trần |
| Khách trên chiến dịch | `customer_id + campaign_id` | Mỗi khách tối đa 1 lượt trong C12 | Đổi mã khác của C12 không tạo quyền cá nhân mới |

Các giới hạn này là điều kiện **cùng phải đạt**, không phải các lựa chọn để dùng giới hạn còn rộng nhất. Khi nhận một lượt mới, nó phải có chỗ trên mọi phạm vi bắt buộc của lần mua đó.

Ví dụ độc lập: VIP100 còn hai lượt, mã APP100 còn mười lượt, nhưng cả hai cùng thuộc C12 và C12 chỉ còn một lượt. Hai khách dùng hai mã không được cùng nhận ưu đãi nếu một lượt chiến dịch chỉ cho phép một lần sử dụng mới. Đếm riêng từng mã mà không kiểm C12 sẽ vượt chiến dịch dù không mã nào vượt trần riêng.

Một ví dụ khác: khách K1 đã dùng VIP100 thuộc C12. APP100 vẫn còn lượt và K1 chưa từng dùng APP100. Nếu C12 giới hạn mỗi khách một lượt thì K1 vẫn không được dùng APP100. Nếu C12 chỉ giới hạn theo từng mã và không có trần khách trên chiến dịch thì kết luận có thể khác. Bảng hợp đồng phải nêu rõ có hoặc không có ràng buộc thứ tư; không được tự suy theo tên chiến dịch.

### 3.2. Mã hiển thị không nhất thiết là khóa đếm

Khách có thể nhập chữ thường, chữ hoa hoặc có khoảng trắng. Cửa hàng cần công bố chính sách chuẩn hóa cho phép; sau khi nhận diện, phải đưa về cùng một mã nội bộ nếu chúng là các cách nhập của cùng mã. Không tạo bộ đếm riêng cho `VIP100` và `vip100` nếu quy tắc coi đó là một mã.

Ngược lại, hai mã có chuỗi gần giống nhau không tự động là cùng quyền. Mã thay thế cho một mã bị lộ có thể dùng chung nhóm quyền và lịch sử; mã của chiến dịch mới có thể có lịch sử khác. Việc liên kết cần do chính sách quản lý mã xác nhận, không đoán từ tiền tố chuỗi.

Các tình huống nên phân biệt:

- Đổi cách viết, tên hiển thị hoặc kênh giới thiệu: không tự xóa lịch sử của mã.
- Đóng mã cũ, phát mã thay thế trong cùng chiến dịch: xác định giới hạn dùng chung, khách đã hưởng có còn được hưởng hay không.
- Mở chiến dịch mới: không tự mang hoặc tự bỏ lịch sử cá nhân nếu chưa có quy tắc liên chiến dịch.
- Sao chép cấu hình mã: một bản sao cấu hình không phải bằng chứng đã cấp thêm ngân sách hoặc quyền lượt.

## 4. Hợp đồng giới hạn cần bàn giao

Một giới hạn chỉ có giá trị khi cùng lúc mô tả được đơn vị đếm, chủ thể, cửa sổ và vòng đời. Bảng sau là mẫu nội dung phân tích, không phải yêu cầu về tên cột của phần mềm.

| Nhóm thông tin | Nội dung cần chốt | Một câu đặc tả chưa đủ |
|---|---|---|
| Danh tính | Mã nội bộ, chiến dịch, tập mã dùng chung quyền | “Mã bắt đầu bằng VIP” |
| Chủ thể | Người mua xác thực nào chịu giới hạn, nguồn nhận diện | “Một người chỉ một lần” |
| Đơn vị | Một lần sử dụng, một đơn, một người hay một lượng hàng | “Tối đa 100” |
| Trần | Trần riêng của mã, khách-mã, chiến dịch, khách-chiến dịch | “Theo số còn trên banner” |
| Cửa sổ | Toàn đời, một ngày, kỳ chiến dịch hay khoảng trượt | “Mỗi tháng” mà không nêu mốc và múi giờ |
| Sự kiện giữ | Khi nào được chiếm quyền và giữ bao lâu | “Áp mã là giữ” mà không định nghĩa áp ở đâu |
| Sự kiện dùng | Khi nào chuyển từ giữ sang đã dùng | “Thanh toán” mà không rõ yêu cầu hay kết quả |
| Khôi phục | Sự kiện nào trả lại giữ hoặc đảo lượt đã dùng | “Hủy thì trả lượt” cho mọi loại hủy |
| Quyền cũ | Hết đợt nhận mới có tiếp tục quyền đang giữ không | “Mã hết hạn thì vô hiệu mọi đơn” |
| Thay đổi | Đổi giỏ, đổi mã, tách/gộp đơn, sửa giới hạn | “Lấy cấu hình mới nhất” |
| Chống lặp | Cùng yêu cầu/cùng kết quả chỉ gây tác động một lần | “Tự thử lại khi lỗi” |
| Bằng chứng | Liên kết đơn, dòng hưởng, quyền giữ và lịch sử sự kiện | Chỉ lưu một số tổng `used` |

**Trần không khai báo** khác **trần bằng không**. Không khai báo có thể nghĩa không giới hạn ở phạm vi đó nếu hợp đồng quy định như vậy; bằng không có thể nghĩa không nhận lượt mới. Cũng không dùng dữ liệu chưa tải được như không giới hạn.

Với giới hạn “mỗi ngày”, phải chọn thời điểm xếp lần sử dụng vào ngày: thời điểm giữ, nhận đơn hay xác nhận dùng. Nếu lượt được giữ trước nửa đêm và thanh toán sau nửa đêm, nó không được tự tiêu hao hai ngày hoặc không tiêu hao ngày nào. Đổi múi giờ giao diện không tạo một ngày quota mới.

Nếu dùng khoảng trượt, phải định nghĩa độ dài, mốc xét và các quyền đang giữ có thuộc phép đếm hay không. Không diễn giải “24 giờ” thành ngày lịch rồi dùng chung bộ kỳ vọng.

## 5. Nhận diện khách mà không gán nhầm quyền

### 5.1. Ai là khách chịu giới hạn?

Ở cửa hàng mẫu, giới hạn cá nhân gắn với **tài khoản người mua đã xác thực**, không gắn với người nhận hàng, địa chỉ hoặc chủ thẻ. Hai người gửi hàng về cùng một địa chỉ không mặc nhiên là một khách. Một người dùng hai địa chỉ cũng không mặc nhiên thành hai khách.

Trong mô hình doanh nghiệp, người mua có thể là tài khoản công ty còn người thao tác là nhân viên. Quyền “mỗi công ty một lượt” khác “mỗi nhân viên một lượt”. Hợp đồng phải chọn rõ chủ thể nào. Không đổi khóa đếm giữa màn xem giỏ và nhận đơn.

Nếu chương trình dùng chính sách khác, ví dụ giới hạn theo số điện thoại đã xác minh hoặc một nhóm tài khoản đã được hợp nhất, cần nêu nguồn xác nhận và quy trình xử lý tranh chấp. Những dấu hiệu như thiết bị, địa chỉ mạng hay tên giống nhau chỉ có thể hỗ trợ một quyết định kiểm tra riêng, không tự trở thành bằng chứng hai người là một trong bài toán lượt cá nhân.

### 5.2. Khách chưa đăng nhập, đăng nhập lại và hợp nhất tài khoản

Với chính sách mẫu yêu cầu nhận diện người mua, khách chưa đăng nhập nhận kết quả **chưa đủ dữ kiện để xác nhận lượt cá nhân**, không được coi là chưa từng dùng. Sau đăng nhập phải đánh giá lại cùng mã và giỏ. Giá trước đăng nhập chỉ là xem trước nếu còn điều kiện chưa xác định.

Khi đổi tài khoản trên cùng thiết bị:

- Không giữ lại kết luận K1 chưa dùng cho K2.
- Không tự chuyển quyền đang giữ của K1 cho K2.
- Nếu giỏ được chuyển hợp lệ sang K2, phải tạo phiên bản ngữ cảnh mới và kiểm quyền của K2 theo chính sách.
- Đơn đã nhận của K1 không đổi người chịu lịch sử chỉ vì người dùng đăng nhập K2 để xem tiếp.

Khi hai tài khoản được hợp nhất có thẩm quyền, cần bảo toàn toàn bộ lịch sử quyền và dấu vết quyết định. Không cộng các quyền giữ thành hai quyền mới; không xóa lượt đã dùng vì đổi mã khách. Nếu sau hợp nhất lịch sử vượt giới hạn hiện hành, chặn lượt mới theo chính sách nhưng không tự thu hồi ưu đãi của đơn đã nhận. Xử lý hậu quả của hợp nhất và việc sửa dữ liệu phải có quyết định riêng.

## 6. Vòng đời: xem trước, giữ, dùng và trả quyền

### 6.1. Những trạng thái cần phân biệt

Một lần áp mã nên có định danh nghiệp vụ liên kết với ý định đặt hàng. Tên trạng thái có thể khác giữa các hệ thống nhưng ý nghĩa không được trộn.

| Trạng thái nghiệp vụ | Có chiếm quyền nhận mới? | Bằng chứng đi kèm |
|---|---|---|
| Xem trước đủ điều kiện | Chưa, theo chính sách mẫu | Phiên bản giỏ và kết quả kiểm tại thời điểm xem |
| Đang giữ cho đơn đã nhận | Có, ở mọi giới hạn liên quan | Đơn, mã giữ, chủ thể, hạn giữ và các phạm vi bị giữ |
| Đã dùng | Có, thay cho quyền giữ cũ | Sự kiện xác nhận hợp lệ; liên kết cùng lần sử dụng |
| Giữ đã giải phóng | Không còn chiếm quyền giữ | Lý do hết hạn/hủy, thứ tự kết thúc và bằng chứng xử lý |
| Lượt dùng được đảo theo quyết định riêng | Không còn chiếm lượt đã dùng theo phạm vi được duyệt | Tham chiếu lượt gốc, phạm vi đảo và người có thẩm quyền |

Bài mẫu không có chuyện “lượt âm” để bù tùy ý. Một quyền giải phóng hoặc một lượt được đảo phải tham chiếu đúng quyền gốc. Thông báo hủy bị gửi lại không được tiếp tục cộng lượt khả dụng.

### 6.2. Công thức quyền khả dụng

Trong một phạm vi cụ thể, theo chính sách giữ-chuyển-dùng của bài mẫu:

```text
Lượt chiếm chỗ = lượt đã dùng còn hiệu lực + lượt đang giữ còn hiệu lực

Lượt còn để nhận mới = trần - lượt chiếm chỗ

Một yêu cầu mới chiếm 1 lượt chỉ được nhận nếu
mọi phạm vi bắt buộc đều còn ít nhất 1 lượt.
```

“Còn hiệu lực” phải được quyết định bởi nguồn có thẩm quyền. Không chỉ nhìn đồng hồ giao diện thấy quá giờ rồi coi quyền đã được trả; tác vụ hết hạn và xác nhận thanh toán có thể đến cạnh nhau. Đặc tả cần một thứ tự phân xử để cùng quyền chỉ kết thúc theo một đường hợp lệ.

Nếu giảm trần xuống thấp hơn lượng đang chiếm, số còn có thể nhỏ hơn không trong phép đối chiếu. Kết quả đó báo rằng không nhận thêm, không phải lệnh tự hủy các đơn hoặc quyền cũ. Có thể trình bày `0 lượt nhận mới` cho vận hành cùng phần vượt cần rà soát; không được che lịch sử vượt bằng cách sửa số đã dùng.

### 6.3. Chuyển giữ sang dùng không chiếm lần thứ hai

Ví dụ phạm vi mã có trần 5, đã dùng 2, đang giữ 1. Trước xác nhận thanh toán, lượng chiếm là 3. Khi quyền giữ đó chuyển sang đã dùng: đã dùng thành 3, đang giữ thành 0, lượng chiếm vẫn là 3. Nếu chỉ tăng số đã dùng mà quên giảm số giữ, mã sẽ mất một lượt không có giao dịch tương ứng.

Chiều ngược lại cũng cần bảo vệ: không giải phóng quyền giữ đã chuyển sang đã dùng khi tác vụ hết hạn đến muộn. Sự kiện đến sau không được xử lý chỉ theo nội dung cũ mà bỏ qua trạng thái hiện hành.

### 6.4. Lượt COD cần hợp đồng riêng

Nếu cho COD, không thể chờ “thu tiền trực tuyến thành công” để bắt đầu tính lượt trong khi nhiều đơn COD đã được nhận. Một chính sách khả thi là chuyển thành đã dùng ngay lúc chấp nhận đơn COD, rồi quy định riêng sự kiện hủy nào được đảo. Chính sách khác có thể giữ qua giai đoạn xác nhận đơn với một hạn được kiểm soát.

Dù chọn cách nào, không bỏ qua COD khỏi lượng chiếm, không để giữ vô hạn và không coi ghi nhận giao thành công là bằng chứng đã đối soát tiền thu hộ. Bài tính chính ở mục 8 là trả trước; các con số của nó không được cộng vào một nhánh COD giả định.

## 7. Tranh lượt cuối, gửi lại và thay đổi giỏ

### 7.1. Kiểm đủ trên cùng một lần chấp nhận

Giỏ hợp lệ về ưu đãi cần đồng thời có lượng hàng, lượt mã, lượt chiến dịch, quyền cá nhân và các tài nguyên bắt buộc khác. Kết quả nhận đơn phải bảo đảm không có hai yêu cầu cùng nhận một chỗ cuối. Bài học không bắt buộc một giải pháp lưu trữ cụ thể; yêu cầu nghiệp vụ là **tổng cam kết quan sát được không vượt các giới hạn và một yêu cầu thất bại không để quyền treo**.

Không được cho cả hai khách thành công rồi mới tìm người thua để thu hồi giảm sau đó. Nếu kế hoạch có mã không giữ được, trả kết quả không nhận theo tổng cũ. Muốn mua không mã thì phải báo tổng mới và nhận xác nhận phù hợp, không tự tạo đơn giá cao hơn cho khách.

```mermaid
flowchart TD
    A["Nhận yêu cầu đặt hàng và phiên bản giỏ"] --> B{"Đã có cùng mã yêu cầu?"}
    B -->|"Có, cùng nội dung"| C["Trả kết quả hiện có, không tạo thêm quyền"]
    B -->|"Có, khác nội dung"| D["Báo xung đột, không sửa giao dịch cũ"]
    B -->|"Chưa"| E["Xác định khách, mã, chiến dịch và dòng hưởng"]
    E --> F{"Đủ dữ kiện và đúng điều kiện?"}
    F -->|"Không"| G["Không nhận theo ưu đãi chưa hợp lệ"]
    F -->|"Có"| H{"Đủ mọi lượt, tồn và tài nguyên bắt buộc?"}
    H -->|"Không"| I["Không tạo cam kết thiếu; giải thích kết quả mới"]
    H -->|"Có"| J["Nhận đơn và giữ đúng một bộ quyền có hạn"]
    J --> K{"Kết quả trước hạn theo thứ tự có thẩm quyền?"}
    K -->|"Thanh toán hợp lệ"| L["Chuyển giữ sang dùng, bảo toàn tiền từng dòng"]
    K -->|"Hủy hoặc hết hạn"| M["Kết thúc giữ đúng một lần; tiền đến muộn xử lý riêng"]
    L --> N["Sau mua: trả từng phần theo phân bổ lịch sử"]
```

Trong sơ đồ, kiểm đủ và nhận đơn là kết quả nghiệp vụ cần bảo vệ trước các cuộc đua. Sơ đồ không cho phép tạo đơn thành công trước, rồi giữ lượt ở một bước có thể thất bại mà không xử lý hậu quả.

### 7.2. Hai giỏ của cùng khách

Trần toàn mã còn nhiều không giải quyết giới hạn cá nhân. Nếu mỗi khách được dùng C12 một lượt, hai giỏ của K1 trên web và ứng dụng vẫn cùng tranh một chỗ cá nhân. Một giỏ được nhận và giữ quyền; giỏ kia không được hứa thêm ưu đãi chỉ vì đơn thứ nhất chưa trả tiền.

Khi giỏ được nhận đầu tiên hết hạn và quyền đã được giải phóng có thẩm quyền, K1 có thể gửi **yêu cầu mới** nếu các điều kiện nhận mới còn đạt. Việc gửi lại yêu cầu cũ đã hết hạn không tự tạo quyền giữ mới hoặc gia hạn quyền cũ.

### 7.3. Cùng yêu cầu không phải một lượt mới

Cần chốt ít nhất ba nhánh:

1. Cùng mã yêu cầu, cùng nội dung: nối cùng đơn và cùng lần sử dụng; trả đúng trạng thái hiện có, không giữ thêm tồn, trừ thêm lượt hoặc thu thêm tiền.
2. Cùng mã yêu cầu nhưng đổi lượng, mã ưu đãi, tài khoản hoặc địa chỉ ảnh hưởng: nhận diện xung đột; không ghi đè giao dịch cũ bằng đầu vào mới.
3. Mã yêu cầu mới: vẫn phải kiểm các giới hạn chung và cá nhân. Đổi mã yêu cầu không tạo thêm quyền ngoài trần.

Phản hồi đầu tiên bị mất không phải bằng chứng đơn chưa được nhận. Trước một lần thử mới phải tra được kết quả theo ý định cũ hoặc có kết luận xử lý rõ ràng. Không dùng thao tác “thử lại” của giao diện để tạo chuỗi giữ nối tiếp vô hạn.

### 7.4. Đổi mã và bỏ dòng

Trước nhận đơn, đổi mã tạo một kế hoạch ưu đãi mới cho phiên bản giỏ mới. Nếu chỉ xem trước không giữ lượt thì chưa có gì để giải phóng. Nếu cửa hàng có chính sách giữ trước nhận đơn, phải bổ sung vòng đời riêng và chứng minh đổi mã không giữ cả hai quá giới hạn; không mượn mặc định của bài mẫu.

Sau nhận đơn, không tự đổi mã trên đơn cũ để giải phóng quyền cá nhân rồi nhận lại cùng ưu đãi. Sửa giao dịch đã cam kết phải có chính sách điều chỉnh, dấu vết tiền và lượt tương ứng.

Bỏ một dòng trước nhận đơn có thể làm mất ngưỡng. Khi đó, khoản giảm và tổng phải trả phải được tính lại. Chỉ giải thích “mã còn lượt” là chưa đủ vì giỏ mới có thể không còn đủ điều kiện hưởng.

## 8. Sản phẩm mẫu: một lượt chiến dịch từ nhận đơn tới hoàn một phần

### 8.1. Dữ liệu và chính sách cố định

Cửa hàng có chiến dịch C12 với hai mã VIP100 và APP100. Bài mẫu chỉ cho một mã của C12 trên một đơn. Mã giảm 100.000đ tiền hàng cho giỏ có hàng đủ quyền từ 900.000đ; áp cho hai SKU A và B của nhà bán S1, phân bổ theo tỷ trọng giá trị tiền hàng đủ quyền. Không có giảm trực tiếp, thuế tách riêng, phí giao, số dư trả tiền hoặc quà trong ca này.

Giỏ của K1 gồm hai A giá 300.000đ/chiếc và một B giá 400.000đ. Tổng trước mã là 1.000.000đ. A còn đúng hai chiếc có thể nhận mới; B đủ tồn. Khách K2 cũng muốn mua hai A và một B với cùng mức giá, nhưng nhập APP100. Cả hai là người mua đã xác thực, chưa có lượt giữ hoặc đã dùng trong C12.

| Phạm vi | Trần | Đã dùng trước ca | Đang giữ trước ca | Còn nhận mới trước ca |
|---|---:|---:|---:|---:|
| VIP100 | 3 | 1 | 0 | 2 |
| APP100 | 4 | 1 | 0 | 3 |
| C12 | 3 | 2 | 0 | 1 |
| K1 trên VIP100 | 1 | 0 | 0 | 1 |
| K1 trên C12 | 1 | 0 | 0 | 1 |
| K2 trên APP100 | 1 | 0 | 0 | 1 |
| K2 trên C12 | 1 | 0 | 0 | 1 |

Các lượt đã dùng trước ca thuộc khách khác, không phải các đơn sẽ được tạo bên dưới. Không cộng hai lần lượt mã vào bảng C12: hai lượt C12 đã dùng chính là hai lượt hiện có của VIP100 và APP100.

Chính sách thời gian và khôi phục:

- C12 nhận quyền mới trong khoảng từ 09:00 đến trước 10:00 ngày mẫu, theo giờ Việt Nam.
- Khi được nhận, đơn trả trước giữ lượt và tồn trong 10 phút, dù hạn giữ đi qua mốc 10:00; muốn trả tiền trong quyền đó phải được xác nhận trước hạn giữ.
- Đúng tại hạn giữ được coi là đã hết hạn, trừ khi bằng chứng thứ tự xác nhận cho thấy quyền đã chuyển hợp lệ trước đó. Không dùng thời gian phát yêu cầu từ máy khách làm mốc thắng.
- Thanh toán hợp lệ chuyển giữ sang đã dùng, không trừ thêm lượt.
- Hết hạn hoặc hủy đơn chưa trả tiền giải phóng quyền đang giữ một lần.
- Lượt đã dùng không được khôi phục khi khách trả một phần hoặc trả toàn bộ sau mua trong chiến dịch mẫu. Hàng trả và tiền hoàn được xử lý riêng.
- Với đơn đã nhận và thanh toán, trả một phần được chấp thuận vẫn bảo lưu ưu đãi của hàng giữ lại; hoàn theo thực trả lịch sử, không chạy lại ngưỡng bằng giỏ còn lại.

### 8.2. Xem trước và chấp nhận lượt cuối

Lúc 09:58, hai khách xem trước đều có thể thấy 900.000đ với nhãn kết quả chưa cam kết lượt. Hai màn hình không đại diện hai lượt đã giữ.

Theo thứ tự quyết định có thẩm quyền, R1 của K1 được nhận lúc 09:59 thành O1 và đứng trước R2, giữ hai A, một B và một bộ quyền VIP100/C12/K1. Hạn giữ của O1 là 10:09. R2 của K2 được xử lý sau, khi C12 không còn chỗ nhận mới và hai A không còn khả dụng để nhận thêm. R2 không tạo đơn thành công, không giữ thêm lượt APP100, không giữ B treo và không phát yêu cầu thu 900.000đ.

Vận hành có thể thấy nhiều nguyên nhân cùng chặn R2. Thông điệp cho khách phải dựa trên chính sách ưu tiên giải thích và quyền công bố. Không được nói APP100 đã hết lượt riêng: mã đó vẫn còn ba lượt, nhưng C12 và tồn A không đủ. Cũng không hứa bỏ mã sẽ mua được hai A, vì thiếu hàng là điều kiện độc lập.

| Phạm vi sau khi R1 được nhận | Đã dùng | Đang giữ | Lượng chiếm | Còn nhận mới |
|---|---:|---:|---:|---:|
| VIP100 | 1 | 1 | 2 | 1 |
| APP100 | 1 | 0 | 1 | 3 |
| C12 | 2 | 1 | 3 | 0 |
| K1 trên VIP100 | 0 | 1 | 1 | 0 |
| K1 trên C12 | 0 | 1 | 1 | 0 |
| K2 trên APP100 | 0 | 0 | 0 | 1 |

K2 chưa mất quyền cá nhân hoặc lượt mã vì lần nhận thất bại. Tuy nhiên, còn quyền riêng không đảm bảo có tài nguyên chiến dịch hoặc hàng cho một yêu cầu mới.

### 8.3. Tiền lịch sử của O1

| Dòng | Lượng | Tiền trước mã | Giảm phân bổ | Thực trả tiền hàng |
|---|---:|---:|---:|---:|
| A | 2 | 600.000đ | 60.000đ | 540.000đ |
| B | 1 | 400.000đ | 40.000đ | 360.000đ |
| **Tổng** | | **1.000.000đ** | **100.000đ** | **900.000đ** |

Mỗi A có thực trả 270.000đ trong ca chia đều chính xác này. Khoản giảm 100.000đ là lợi ích của một lượt C12; không phải 100.000 lượt hay ba lượt vì có ba chiếc hàng.

K1 gửi lại R1 cùng nội dung lúc 10:01 vì không thấy phản hồi đầu. Kết quả vẫn là O1 với hạn 10:09, không gia hạn tới 10:11. Không đánh giá như một lần nhận mới rồi từ chối “mỗi khách một lượt” cho chính giao dịch đang tồn tại. Quy tắc cá nhân chặn lần mua mới, không chặn truy xuất kết quả cũ.

### 8.4. Chuyển dùng, giao và trả một phần

Lúc 10:04, O1 được xác nhận thanh toán đủ 900.000đ trong quyền còn hiệu lực. Mã đã qua giờ nhận mới nhưng quyền O1 đã giữ còn hợp lệ theo chính sách. Các phạm vi chuyển như sau:

| Phạm vi | Đã dùng sau thanh toán | Đang giữ sau thanh toán | Tổng chiếm có đổi không? |
|---|---:|---:|---|
| VIP100 | 2 | 0 | Không, vẫn 2 |
| C12 | 3 | 0 | Không, vẫn 3 |
| K1 trên VIP100 | 1 | 0 | Không, vẫn 1 |
| K1 trên C12 | 1 | 0 | Không, vẫn 1 |

Thông báo thanh toán thành công bị gửi hai lần vẫn chỉ ghi một lần chuyển. Tác vụ hết hạn lúc 10:09 đến sau không giải phóng lượt đã dùng hoặc lượng đã chuyển sang phân bổ cho đơn trả tiền.

Sau khi giao đủ, cửa hàng chấp thuận K1 trả một A theo chính sách mẫu. Nghĩa vụ hoàn tiền hàng là **270.000đ**. B và A còn giữ có thực trả 360.000đ và 270.000đ, tổng 630.000đ. Khi bên thanh toán xác nhận hoàn thành công:

```text
Đã thu O1:                         900.000đ
Đã hoàn cho một A:                 270.000đ
Tiền của hàng khách giữ:           630.000đ
Đối chiếu:          270.000đ + 630.000đ = 900.000đ
```

Trước xác nhận kết quả, chỉ ghi phải hoàn hoặc đang hoàn; không báo đã hoàn. Gửi lại yêu cầu trả hoặc thông báo hoàn không tạo nghĩa vụ mới cho cùng chiếc A.

Số lượt đã dùng không đổi sau lần trả này: C12 vẫn đã dùng ba lượt, VIP100 đã dùng hai lượt, K1 trên C12 đã dùng một lượt. **Hoàn 270.000đ không trả lại một lượt**. Nếu có quỹ tài trợ được khôi phục theo chính sách khác thì khoản khôi phục quỹ cũng không tự làm tăng lượt; ca chính không giả định có phép khôi phục quỹ.

### 8.5. Nhánh độc lập: hủy khi còn giữ và tiền đến muộn

Nhánh này bắt đầu lại từ O1 vừa được nhận ở 09:59, chưa thanh toán. Nó không nối tiếp nhánh đã giao và trả hàng ở trên.

K1 hủy O1 lúc 10:02, quyền giữ kết thúc có thẩm quyền. VIP100 giảm đang giữ từ một về không; C12 từ một về không; các phạm vi của K1 cũng được giải phóng. Hai A không còn bị O1 giữ, nhưng việc chúng có thể bán hay không vẫn phải kiểm tình trạng hàng hiện hành.

C12 lại có một chỗ về mặt số lượt. Tuy nhiên, lúc này đã sau 10:00 nên yêu cầu nhận mới vẫn bị chặn bởi cửa sổ tạo quyền. **Trả lại lượt không đồng nghĩa mở lại thời gian chiến dịch**.

Nếu tiền 900.000đ đến sau hủy, ghi nhận khoản tiền thực đến và điều phối nghĩa vụ hoàn đúng khoản thu đó; không phục hồi O1, không tái chiếm lượt và không tạo đơn mới. Thông báo tiền đến lặp không tạo hai khoản hoàn. Không nhập khoản hoàn muộn này vào phép hoàn 270.000đ của nhánh đã giao, vì đây là hai nhánh độc lập.

### 8.6. Sản phẩm bàn giao: quy tắc chuyển trạng thái và bằng chứng nghiệm thu

Bộ dữ liệu ở mục 8.1, hai bảng đếm, phân bổ tiền O1 và bảng dưới đây tạo một gói đầu ra cho phát triển/kiểm thử. Mỗi dòng là một quy tắc Given–When–Then; các bước trong nhánh chính nối theo thứ tự, riêng nhánh hủy ở mục 8.5 phải dựng lại trạng thái ban đầu. Thực thi cần trả được mã đơn, mã quyền và kết quả từng phạm vi, không chỉ một nhãn thành công.

| Quy tắc | Given — Dữ kiện kiểm soát | When — Sự kiện | Then — Kết quả và bằng chứng phải có |
|---|---|---|---|
| LU-01 — Nhận lượt cuối | C12 đã dùng 2/giữ 0, trần 3; A khả dụng 2; K1 và K2 đủ quyền riêng | R1 đứng trước R2 trong thứ tự chấp nhận | Một O1 giữ 2 A, 1 B và một quyền ở VIP100, C12, K1-VIP100, K1-C12. R2 không tạo cam kết/thu mới; APP100 vẫn đã dùng 1/giữ 0, không có B treo của R2 |
| LU-02 — Trả kết quả cũ | R1 đã liên kết O1, hạn 10:09 và thực trả 900.000đ | R1 cùng nội dung đến lúc 10:01 | Trả O1 hiện hành, cùng mã quyền/hạn gốc; không kiểm như giao dịch mới để báo K1 hết lượt. Nếu cùng R1 nhưng đổi lượng/mã thì trả xung đột, không sửa O1 |
| LU-03 — Chuyển dùng | O1 còn quyền hợp lệ; C12 đã dùng 2/giữ 1 | Tiền 900.000đ được xác nhận hợp lệ lúc 10:04, thông báo đến lặp | C12 thành đã dùng 3/giữ 0; VIP100 thành đã dùng 2/giữ 0. Cùng quyền và cùng khoản thu chỉ chuyển một lần; hết hạn 10:09 không giải phóng lượng đã chuyển |
| LU-04 — Trả đúng phần | O1 đã giao đủ; A-1 là một trong hai chiếc A, thực trả 270.000đ; chưa có nghĩa vụ trả cho chiếc này | Chấp thuận trả A-1 và tạo RF1 | Một nghĩa vụ 270.000đ gắn đúng dòng/lượng gốc; phần hàng giữ 630.000đ. Trước kết quả tiền chưa ghi đã hoàn; số lượt mã, khách và C12 giữ nguyên |
| LU-05 — Kết quả hoàn | RF1 đang xử lý và vẫn giữ quyền tiền cho cùng chiếc A-1 | Nhận hoàn thành công rồi nhận lại cùng kết quả | Tổng hoàn 270.000đ đúng một lần, thu ròng 630.000đ; tổng hoàn cộng tiền hàng giữ bằng 900.000đ. Yêu cầu trả cùng chiếc không tạo nghĩa vụ mới, không trả thêm lượt |
| LU-06 — Hủy độc lập | Dựng lại O1 đang giữ, chưa trả như mục 8.5 | Hủy lúc 10:02 rồi nhận tiền 900.000đ sau đó | Giữ được kết thúc một lần tại mọi phạm vi gốc. Cửa sổ nhận mới đã đóng nên không tự nhận ưu đãi mới; tiền thực đến đi vào một nghĩa vụ xử lý/hoàn riêng, không phục hồi O1 hoặc cộng vào RF1 của nhánh chính |

**Bốn điểm phân tích thiết kế:**

1. **Giới hạn là phép giao của các quyền:** giữ toàn mã mà chưa có chỗ C12 hoặc quyền K1 sẽ tạo cam kết không thể thực hiện. Bảng bàn giao vì vậy liệt kê từng phạm vi và liên kết về một lần sử dụng, không cộng bốn giới hạn thành bốn lượt chiến dịch.
2. **Một định danh quyền xuyên suốt giữ–dùng–kết thúc:** thanh toán và hết hạn cùng tham chiếu quyền gốc. Cách này cho phép chứng minh tổng chiếm không tăng khi chuyển dùng và không giảm sai vì sự kiện cũ đến muộn.
3. **Mốc nhận mới khác hạn thực hiện quyền cũ:** O1 thanh toán sau 10:00 nhưng trước 10:09 vẫn hợp lệ theo chính sách đã chốt. Trả lại một chỗ sau 10:00 không mở cửa sổ mới; đồng hồ giao diện không thể thay thứ tự có thẩm quyền.
4. **Lượt và tiền có vòng đời độc lập:** RF1 dựa trên 270.000đ của A-1, trong khi C12 vẫn đã dùng ba lượt. Không lấy tỷ lệ tiền hoàn để tạo 0,3 lượt hoặc khôi phục một lượt mà hợp đồng cấm trả lại.

**Ngoại lệ chưa đủ bằng chứng:** nếu lúc R2 đến chỉ đọc được chỗ APP100 nhưng chưa xác định được lịch sử K2-C12 hoặc trạng thái lượt C12, kết luận là chưa xác nhận được quyền nhận mới. Giữ kết quả kiểm cùng phiên bản và hướng dẫn thử lại/đối chiếu theo chính sách; không hiểu dữ liệu thiếu là chưa từng dùng. Nếu R2 chưa từng được chấp nhận thì không giữ tài nguyên riêng kéo dài; nếu kết quả chấp nhận R2 chưa rõ thì tra theo R2 trước khi phát ý định mới. Các nhánh này không tự thay trạng thái hoặc tiền O1.

## 9. Hủy, hoàn, tách đơn và sửa giới hạn

### 9.1. Bảng khôi phục phải tách theo sự kiện

| Sự kiện | Tác động theo chính sách mẫu | Điều không được suy thêm |
|---|---|---|
| Bỏ mã khỏi giỏ xem trước | Đánh giá giỏ mới, chưa có giữ để trả | Không tăng bộ đếm như đã hủy một lượt |
| Hủy đơn chưa trả tiền còn giữ | Kết thúc giữ ở các phạm vi liên quan một lần | Không tự mở lại cửa sổ chiến dịch |
| Hết hạn giữ chưa trả tiền | Kết thúc giữ theo thứ tự có thẩm quyền | Không áp tác vụ hết hạn lên quyền đã chuyển dùng |
| Đã trả tiền, giao rồi trả một phần | Hoàn theo thực trả; lượt đã dùng giữ nguyên | Không chia một lượt thành phần lẻ theo tiền hoàn |
| Đã trả tiền, trả toàn bộ sau mua | Hoàn theo chính sách tiền; lượt mẫu không khôi phục | Không mặc định mọi chiến dịch đều giống vậy |
| Chỉnh lỗi ghi nhận lượt được duyệt | Đảo đúng lượt gốc, đúng phạm vi theo quyết định | Không sửa số tổng mà mất tham chiếu |

Nếu doanh nghiệp muốn khôi phục lượt đã dùng khi hủy toàn bộ trước giao, phải bổ sung điều kiện: phải hủy những dòng nào, đã hoàn thành công hay chỉ có quyết định hoàn, chương trình còn nhận mới hay không, số lượt nào được trả lại và kết quả lặp xử lý thế nào. Chính sách đó phải được trình bày như một biến thể, không áp ngầm vào bài mẫu.

Một đơn có hàng không hưởng mã bị hủy không nhất thiết làm mất hoặc trả quyền của mã. Tác động cần dựa trên đơn vị tính lượt và chính sách đã cam kết. Tương tự, trả một trong ba chiếc không có nghĩa khôi phục một phần ba lượt nếu đơn vị là một lần sử dụng.

### 9.2. Tách kiện không tạo lượt; tách giao dịch cần quy tắc

Một đơn hưởng một lượt có thể được giao bằng ba kiện. Phát sinh kiện thứ hai không được tiêu thêm lượt hoặc cấp thêm mã. Các dòng và khoản giảm vẫn truy về một lần sử dụng gốc.

Nếu cửa hàng thực sự tách thành nhiều đơn thương mại trước chấp nhận, phải chốt chiến dịch đếm đơn hay một ý định mua được phép chia. Nếu sau chấp nhận chỉ tách vận hành, cần giữ liên kết quyền gốc; không dùng số đơn con mới làm số lượt mới một cách máy móc. Một lần hoàn ở đơn con cũng không tự đảo lượt của toàn giao dịch gốc.

Với việc gộp đơn, không xóa lịch sử hai lần hưởng đã có thành một lần chỉ vì cùng xuất một kiện. Cách giao và cách ghi nhận quyền phải được đối chiếu nhưng không đồng nhất.

### 9.3. Tăng, giảm trần và sửa cấu hình

Tăng trần chiến dịch không tự tăng trần mã hoặc quyền cá nhân. Nếu C12 tăng từ ba lên bốn lượt nhưng K1 đã dùng một trên C12, K1 vẫn không nhận mới theo giới hạn cá nhân một lượt. Ngược lại, tăng trần riêng APP100 không tạo chỗ ở C12 khi chiến dịch đã đầy.

Giảm trần phải phân biệt nhận mới với quyền đã cam kết. Có thể chặn thêm lượt từ phiên bản cấu hình mới, nhưng không tự hủy đơn đã nhận, sửa tiền hoặc thu hồi quyền lịch sử. Nếu doanh nghiệp chủ động phải xử lý các cam kết đó, cần quyết định và luồng giao tiếp riêng.

Hồ sơ điều chỉnh cần có giá trị cũ/mới, hiệu lực nhận mới, lý do, người có thẩm quyền và phạm vi giữ/dùng đang tồn tại. Không sửa ngày bắt đầu để làm lịch sử cũ “biến mất” khỏi kỳ đếm.

## 10. Bảng quyết định và hồ sơ truy vết

### 10.1. Bảng quyết định rút gọn

Các dòng sau mô tả những ca độc lập, trừ khi nêu rõ cùng O1.

| Mã | Điều kiện | Kết quả cần đặc tả |
|---|---|---|
| Q01 | Mã còn lượt, khách đã dùng hết trên chiến dịch | Không nhận mới; đổi mã cùng chiến dịch không vượt giới hạn cá nhân |
| Q02 | Khách chưa dùng mã nhưng chiến dịch hết chỗ | Không giữ riêng mã rồi báo nhận đơn thành công |
| Q03 | Khách chưa xác thực, chương trình bắt buộc giới hạn cá nhân | Chưa xác nhận được quyền; yêu cầu dữ kiện cần thiết, không coi lịch sử bằng không |
| Q04 | Cùng R1 và cùng nội dung đã có O1 | Trả O1 hiện có, không giữ/thu/trừ thêm |
| Q05 | Cùng R1 nhưng đổi lượng hoặc mã | Xung đột nội dung; không sửa âm thầm O1 |
| Q06 | Hai yêu cầu mới cùng tranh một chỗ C12 | Tối đa một quyền được cam kết; bên không nhận không để giữ treo |
| Q07 | Hai giỏ cùng K1, trần khách-C12 bằng một | Tối đa một quyền cá nhân đang chiếm, dù hai mã khác nhau |
| Q08 | Quyền O1 còn hạn sau khi hết giờ nhận mới | Cho tiếp tục đúng quyền cũ; không nhận giao dịch mới theo chính sách mẫu |
| Q09 | Hủy quyền giữ, thông báo hủy đến hai lần | Giải phóng đúng một lần và đúng các phạm vi gốc |
| Q10 | Thanh toán hợp lệ đã chuyển dùng, tác vụ hết hạn đến muộn | Không trả lại lượt đã dùng; tổng chiếm không đổi khi chuyển |
| Q11 | Trả một A của O1 đã giao | Nghĩa vụ 270.000đ; lượt đã dùng không đổi; không xét lại ngưỡng của giỏ còn lại |
| Q12 | Tăng trần chiến dịch nhưng mã hoặc cá nhân vẫn hết | Không nhận mới nếu bất kỳ giới hạn bắt buộc nào vẫn không đủ |

### 10.2. Hồ sơ phải giải thích được một kết luận

Không chỉ lưu số tổng đang giữ và đã dùng. Để nhóm vận hành và kiểm thử truy vết, cần nối được:

- Mã nội bộ, chiến dịch và phiên bản chính sách tại thời điểm quyết định.
- Chủ thể chịu giới hạn và nguồn xác nhận người mua, không ghi dư thông tin cá nhân không cần thiết.
- Đơn vị đếm, cửa sổ và từng giới hạn đã kiểm; nguyên nhân chặn đủ để đối chiếu.
- Ý định mua, mã yêu cầu, phiên bản giỏ và các dòng/lượng đủ quyền.
- Mã quyền giữ, thời điểm nhận, hạn giữ và thứ tự các sự kiện cạnh tranh.
- Liên kết từ giữ sang dùng hoặc kết thúc; tham chiếu gốc của một lần đảo/giải phóng.
- Đơn đã nhận, giá và phân bổ ưu đãi của từng dòng/lượng; không dùng tổng đơn thay toàn bộ bằng chứng.
- Nghĩa vụ trả/hoàn, khoản đang xử lý, kết quả đã xác nhận và lũy kế đúng phần hàng.

Thông điệp công khai nên giúp khách hành động mà không tiết lộ tài khoản khác, số người đang giữ quyền hay chi tiết kiểm soát nội bộ không được phép công bố. Khi nhiều giới hạn cùng không đạt, chọn lời giải thích chính theo quy tắc ổn định nhưng vẫn giữ đủ nguyên nhân nội bộ cho đối chiếu.

Nếu bộ đếm tổng và lịch sử quyền không khớp, không tự tăng số còn lượt cho đẹp. Tạm bảo vệ nhận mới theo chính sách xử lý bất nhất, phân công đối chiếu, và sửa bằng điều chỉnh truy vết được. Một chênh lệch tổng không tự cho phép hoàn, thu hoặc hủy giao dịch của khách.

## 11. Tiêu chí nghiệm thu có thể quan sát

1. **Đếm đúng đơn vị:** Cho đơn có hai A và một B dùng một mã C12, khi được nhận trả trước thì tạo một lần sử dụng đang giữ, không phải ba lần theo lượng hàng.
2. **Toàn mã:** Cho VIP100 chỉ còn một chỗ và hai khách đủ mọi điều kiện khác, khi cùng nhận mới thì tối đa một quyền VIP100 được cam kết.
3. **Chiến dịch chung:** Cho VIP100 và APP100 đều còn chỗ riêng nhưng C12 còn một, khi hai khách dùng hai mã thì tổng quyền mới C12 tối đa bằng một.
4. **Khách trên mã:** Cho K1 đã dùng một VIP100 và trần khách-mã là một, yêu cầu mới dùng VIP100 không được nhận ưu đãi dù toàn mã còn lượt.
5. **Khách trên chiến dịch:** Cho K1 đã dùng VIP100 thuộc C12, khi dùng APP100 cũng thuộc C12 thì bị chặn nếu trần khách-C12 bằng một.
6. **Hai giỏ cùng khách:** Cho K1 chưa dùng nhưng mở hai giỏ song song, khi cả hai cùng nhận mới thì chỉ tối đa một quyền khách-C12 đang chiếm; đơn thứ nhất chưa trả tiền không làm giới hạn bị bỏ qua.
7. **Thiếu nhận diện:** Cho chương trình đòi nhận diện người mua và khách chưa đăng nhập, hệ thống không kết luận chưa từng dùng và không tạo cam kết dựa trên kết luận đó.
8. **Cùng yêu cầu:** Cho R1 đã tạo O1, khi cùng R1 và nội dung đến lại thì nhận cùng O1/hạn giữ hiện có; không giữ thêm tồn, lượt, quỹ hoặc phát thu mới.
9. **Xung đột yêu cầu:** Cho R1 đã dùng với hai A, khi gửi R1 với ba A hoặc mã khác thì phát hiện xung đột, không sửa O1 hoặc coi phần tăng là đã có quyền.
10. **Không đủ nhiều tài nguyên:** Cho lượt còn nhưng hai A đã bị giữ, yêu cầu mới không được báo thành công theo tổng mã; quyền đã giữ riêng cho yêu cầu thất bại được xử lý hết, không treo.
11. **Chuyển dùng:** Cho C12 đã dùng hai và đang giữ một, khi chính quyền đó được thanh toán hợp lệ thì thành đã dùng ba/đang giữ không; tổng chiếm vẫn ba, kể cả kết quả tiền lặp.
12. **Giải phóng một lần:** Cho quyền giữ chưa dùng bị hủy, khi thông báo hủy đến hai lần thì lượng đang giữ chỉ giảm một lần ở mọi phạm vi và không giảm lượt đã dùng của giao dịch khác.
13. **Hạn và giờ nhận mới:** Cho O1 giữ đến 10:09 và C12 đóng nhận mới lúc 10:00, thanh toán O1 được xác nhận lúc 10:04 vẫn hợp lệ theo mẫu; yêu cầu mới lúc 10:04 không được hưởng quyền cũ.
14. **Tiền sau kết thúc:** Cho O1 đã hủy rồi tiền đến, hệ thống không phục hồi đơn hay lượt; khoản thu thực và nghĩa vụ hoàn được theo dõi một lần tới kết quả.
15. **Sự kiện hết hạn đến muộn:** Cho quyền đã chuyển dùng trước hạn, tác vụ hết hạn không giải phóng lượt hoặc lượng đã phân bổ cho đơn đã trả tiền.
16. **Hoàn một phần:** Cho O1 đã thu/giao đủ, một A được chấp thuận trả thì nghĩa vụ hoàn 270.000đ; khi xác nhận hoàn thành công, giữ 630.000đ còn lại và lượt đã dùng không đổi.
17. **Khôi phục và thay trần:** Cho chỉ tăng trần C12, khách hoặc mã vẫn hết quyền thì yêu cầu mới vẫn bị chặn; giảm trần không tự đổi tiền hoặc hủy các đơn đã cam kết.
18. **Đối chiếu phạm vi:** Từ mỗi quyền của ca mẫu truy được mã, khách, chiến dịch, đơn và sự kiện gốc; tổng các quyền hiện hành khớp lượng chiếm từng phạm vi, không cộng lại các nhánh độc lập.

## Lỗi thường gặp và cách sửa

| Lỗi đặc tả | Hậu quả có thể quan sát | Cách sửa |
|---|---|---|
| Chỉ kiểm toàn mã | Khách dùng nhiều lần hoặc nhiều mã vượt trần chiến dịch | Kiểm đồng thời các phạm vi bắt buộc và nêu rõ phạm vi không áp |
| Đếm lần bấm áp mã | Khách thử mã vài lần đã mất lượt dù chưa đặt | Tách xem trước khỏi quyền được cam kết và sự kiện tính dùng |
| Chỉ tính đơn đã trả, bỏ lượt đang giữ | Hai giỏ cùng khách hoặc nhiều người cùng nhận lượt cuối | Tính cả quyền giữ còn hiệu lực vào lượng chiếm |
| Chuyển giữ sang dùng mà vẫn để giữ | Mất lượt khả dụng không có thêm giao dịch | Liên kết một quyền xuyên suốt, đối chiếu tổng trước/sau chuyển |
| Đổi mã là xóa lịch sử cá nhân | Một khách vượt giới hạn của cùng chiến dịch | Kiểm khách-chiến dịch ngoài khách-mã khi chính sách yêu cầu |
| Chưa đăng nhập nghĩa là chưa từng dùng | Cấp quyền khi không đủ dữ kiện cá nhân | Tách chưa xác định với chưa dùng đã có bằng chứng |
| Hủy/hoàn luôn trả mọi quyền | Khách dùng lại trái chính sách hoặc lượt tăng lặp | Bảng sự kiện khôi phục riêng cho giữ, dùng, quỹ và lượng hàng |
| Hết chiến dịch thì xóa cả quyền cũ | Từ chối khoản thanh toán trong quyền đã được giữ hợp lệ | Tách giờ nhận mới với hạn của từng quyền đang giữ |
| Gửi lại tạo đơn hoặc gia hạn mới | Nhân đôi giữ, vượt lượt, kéo dài quyền trái cam kết | Nối cùng ý định/nội dung; xung đột khi đổi nội dung; hạn cũ không tự tăng |
| Hoàn theo giá mới hoặc chạy lại ngưỡng | Hoàn sai một chiếc, thu hồi ưu đãi phần giữ ngoài chính sách | Dùng dòng/lượng và phân bổ thực trả lịch sử |
| Gọi yêu cầu hoàn là đã hoàn | Báo sai tiền, dễ tạo lần hoàn trùng khi chờ | Tách nghĩa vụ, yêu cầu, kết quả và quyền đang chờ giải quyết |
| Sửa trần hoặc tổng đã dùng để khớp màn hình | Mất dấu cam kết, không giải thích được giao dịch trước | Điều chỉnh có phiên bản và tham chiếu; đối chiếu lịch sử thay vì xóa dấu vết |

## Bài thực hành

Các bài sau độc lập với nhau và với các nhánh của ca xuyên suốt. Không cộng quyền giữ, lượt dùng hoặc tiền giữa các bài. Mỗi bài cần nêu không chỉ có được dùng mã hay không mà cả phạm vi quyết định và tác động lên tiền nếu có.

### Bài 1. Nhiều mã, một chiến dịch và hai giỏ của một người

Chiến dịch C20 có mã X và Y. Tất cả đều còn trong giờ nhận mới, hàng đủ tồn và không có giới hạn ngân sách trong bài. Một lần dùng là một đơn; trần X bằng 5, X đã dùng 3/đang giữ 1; trần Y bằng 8, Y đã dùng 2/đang giữ 0. C20 có trần 10, đã dùng 5/đang giữ 1. Mỗi khách được một lượt trên mỗi mã và một lượt trên toàn C20.

K1 đã dùng X trong C20 một lần, chưa dùng Y. K2 chưa có lượt đã dùng X/Y nhưng có một đơn X đang giữ hiệu lực; đây chính là lượt X đang giữ duy nhất trong số tổng trên. K3 chưa có lịch sử trong C20. Ba người cùng xem giỏ đủ ngưỡng.

1. Tính lượt nhận mới còn lại của X, Y và C20 trước các yêu cầu mới.
2. K1 dùng Y có được nhận không? K2 mở giỏ mới dùng Y có được nhận không? Nêu giới hạn quyết định.
3. K3 có thể xin một lượt X hay Y không nếu xét độc lập tại trạng thái ban đầu?
4. Nếu quyền giữ X của K2 hết hạn và được giải phóng có thẩm quyền, K2 có chắc dùng được X bằng yêu cầu mới không? Nêu các điều phải kiểm lại.

<details>
<summary>Tự đối chiếu Bài 1</summary>

1. X còn `5 - 3 - 1 = 1`; Y còn `8 - 2 - 0 = 6`; C20 còn `10 - 5 - 1 = 4`. Những số này là chỗ nhận mới toàn phạm vi, chưa phải quyền cá nhân.
2. K1 không được Y vì đã dùng một lượt C20. K2 không được Y ở giỏ mới vì quyền X đang giữ đã chiếm một lượt khách-C20. Chưa trả tiền không có nghĩa quyền cá nhân còn trống. Hai lần bị từ chối không làm giảm lượt toàn mã hoặc chiến dịch.
3. K3 có thể được xét một X hoặc một Y vì mỗi lựa chọn riêng đều đủ các lượt được nêu và các điều kiện khác đang đạt. Nếu K3 gửi đồng thời hai giỏ thì chỉ tối đa một được nhận do trần khách-C20. Không nhận cả hai chỉ vì chúng là hai mã khác nhau.
4. Chưa chắc. K2 có lại chỗ cá nhân khi giải phóng đã hoàn tất, nhưng phải kiểm thời gian nhận mới, chỗ của X/C20, điều kiện giỏ, nhận diện và tài nguyên hàng hiện tại. Các yêu cầu khác có thể đã chiếm hết chỗ mới được giải phóng. Gửi lại yêu cầu cũ hết hạn không tự mở một lượt mới.

</details>

### Bài 2. Số lượt và tiền của một chiếc trả lại

Đơn D30 trả trước dùng mã Z, gồm hai A giá 300.000đ/chiếc và một B giá 400.000đ, đều đủ quyền. Mã giảm 100.000đ theo tỷ trọng tiền hàng, không thuế tách riêng, không phí, không nguồn trả khác. Đơn đã được nhận và thanh toán đủ 900.000đ trong hạn rồi giao đủ. Lượt Z, chiến dịch và khách đều đã chuyển từ giữ sang dùng. Chính sách đã chấp nhận bảo lưu giảm của hàng giữ lại và **không khôi phục lượt đã dùng khi trả sau mua**. Chưa có khoản hoàn trước đó.

1. Lập phân bổ giảm và thực trả cho A, B, một chiếc A.
2. Khi chấp thuận trả một A, nghĩa vụ hoàn là bao nhiêu? Trước/sau kết quả hoàn thành công nên ghi gì?
3. Nếu kết quả hoàn bị gửi lại hai lần, số hoàn lũy kế và số lượt thay đổi thế nào?
4. Nếu sau đó A còn lại cũng được chấp thuận trả, tính hoàn bổ sung và tiền của B còn giữ. Có xét ngưỡng 900.000đ lại để thu hồi ưu đãi B không?

<details>
<summary>Tự đối chiếu Bài 2</summary>

1. A góp 600.000đ trên tổng 1.000.000đ, nhận giảm 60.000đ, thực trả 540.000đ cho hai chiếc; mỗi chiếc thực trả 270.000đ. B nhận giảm 40.000đ, thực trả 360.000đ. Tổng thực trả 900.000đ.
2. Nghĩa vụ cho một A là 270.000đ. Sau chấp thuận nhưng chưa có kết quả chỉ ghi phải hoàn/đang hoàn với tham chiếu cụ thể; khi xác nhận thành công mới ghi đã hoàn 270.000đ. Phần hàng khách giữ có thực trả 630.000đ.
3. Một nghĩa vụ và cùng kết quả không làm tăng hoàn lần hai: lũy kế 270.000đ. Lượt đã dùng của mã, khách và chiến dịch giữ nguyên theo chính sách. Không chuyển thành 0,5 lượt hoặc trả lại một lượt đầy đủ.
4. Hoàn bổ sung 270.000đ cho A còn lại; hoàn lũy kế 540.000đ, B giữ 360.000đ, tổng đối chiếu 900.000đ. Không xét ngưỡng bằng giỏ mới vì chính sách mẫu đã bảo lưu giảm của hàng giữ lại. Lượt đã dùng vẫn không khôi phục; B không bị tự thu thêm 40.000đ.

</details>

### Bài 3. Lượt cuối, hạn giữ và yêu cầu gửi lại

Chiến dịch C40 có mã M và N, mỗi mã còn nhiều chỗ riêng. C40 chỉ còn một chỗ nhận mới; mỗi khách tối đa một lượt trên C40. Giỏ K4 và K5 đều gồm một A giá 600.000đ và một B giá 400.000đ. M/N đều giảm cố định 100.000đ cho giỏ từ 900.000đ, phân bổ tỷ trọng; không phí, thuế tách riêng hoặc nguồn khác. Tồn A chỉ một; B đủ. C40 đóng nhận mới lúc 15:00; đơn trả trước được nhận giữ quyền trong 10 phút, được thanh toán trong quyền cũ sau giờ đóng. Đúng hạn giữ là hết hạn. Hủy/hết hạn chỉ giải phóng giữ chưa chuyển dùng.

Theo thứ tự có thẩm quyền, yêu cầu R4 của K4 dùng M được nhận lúc 14:59 thành D40, hạn 15:09. R5 của K5 dùng N đến sau. R4 cùng nội dung được gửi lại lúc 15:02. Xét hai nhánh độc lập:

- Nhánh A: D40 được xác nhận thanh toán đủ tiền lúc 15:05; tác vụ hết hạn đến lúc 15:09.
- Nhánh B: D40 bị hủy có thẩm quyền lúc 15:03, chưa trả; lúc 15:06 nhận thông báo tiền 900.000đ đến và bị gửi lặp.

1. Kết quả R5 là gì? Có thể tự tạo đơn không mã cho K5 không?
2. R4 gửi lại trả kết quả nào, hạn giữ có thành 15:12 không?
3. Trong nhánh A, quyền lượt chuyển thế nào và tác vụ 15:09 phải làm gì?
4. Trong nhánh B, quyền đã giải phóng có cho nhận đơn ưu đãi mới lúc 15:04 không? Tiền đến sau hủy phải nối với việc gì, không được làm gì?
5. Viết ba bằng chứng tối thiểu để chứng minh không trùng lượt, tồn và tiền.

<details>
<summary>Tự đối chiếu Bài 3</summary>

1. R5 không được nhận theo ưu đãi vì C40 và A đều không đủ để tạo cam kết mới. Không giữ thêm lượt N hoặc giữ B treo. Không tự tạo đơn không mã: ngoài thay tổng tiền còn thiếu chính A; khách phải có lựa chọn mới hợp lệ và xác nhận phù hợp nếu muốn mua phần khác.
2. Trả D40 hiện có với cùng quyền, tổng 900.000đ và hạn 15:09. Không tạo đơn mới, không giữ thêm, không thu mới và không tự gia hạn thành 15:12. Nếu R4 đổi nội dung thì phải xử lý xung đột thay vì sửa D40.
3. Một quyền giữ của M/C40/K4 chuyển thành đã dùng; tổng chiếm không đổi. Quyền vẫn hợp lệ sau 15:00 vì đã được giữ trước giờ đóng và thanh toán trước 15:09. Tác vụ hết hạn không giải phóng quyền đã dùng hoặc tồn đã phân bổ cho đơn trả tiền.
4. Không nhận ưu đãi mới lúc 15:04 vì đã đóng cửa sổ tạo quyền, dù số lượt còn về mặt tài nguyên. Khoản thu thực 900.000đ sau hủy cần một nghĩa vụ xử lý tiền và tham chiếu chống lặp, theo dõi tới hoàn đủ khoản cần hoàn. Không phục hồi đơn, không tái giữ lượt/tồn và không tạo hai khoản hoàn vì thông báo lặp. Không cộng kết quả nhánh A vào B.
5. Có thể chọn: liên kết một R4 với một D40 và một quyền giữ; lịch sử chuyển trạng thái của mọi phạm vi cùng hạn/thứ tự quyết định; lịch sử giữ A không vượt một và không treo B của R5; một khoản thu thực và một nghĩa vụ hoàn theo tham chiếu ở B; bảng đối chiếu số đang giữ/đã dùng trước sau mỗi sự kiện. Ba bằng chứng được chọn phải phủ đủ lượt, lượng và tiền, không chỉ ảnh chụp nhãn “thành công”.

</details>

### Bài 4. Thiết kế giới hạn giao nhau qua ngày và hoàn từng phần

Bài này độc lập hoàn toàn với C12/C20/C40. Chiến dịch C50 nhận quyền mới suốt hai ngày mẫu D và D+1, theo giờ Việt Nam. Một lượt là một đơn. Trần chiến dịch là 4 lượt **mỗi ngày lịch**, trần khách-C50 là 1 lượt **mỗi ngày lịch**; ngày ghi nhận được chốt tại lúc chấp nhận đơn và không đổi khi thanh toán sau nửa đêm. Trần toàn mã M là 3, N là 5, cùng trần khách-mã là 1 đều tính **toàn đời**. Không có giới hạn số quyền giữ chung qua hai ngày ngoài các trần đã nêu. Nhận diện khách bằng tài khoản đã xác thực; không có giới hạn quỹ, hàng đủ trong bài, không phí/thuế tách riêng hoặc nguồn tiền khác.

Trước 23:58 ngày D, M đã dùng 1/giữ 0, N đã dùng 1/giữ 0; C50 ngày D đã dùng 2/giữ 0. Hai lượt đã dùng thuộc khách khác. K7 chưa dùng M hoặc N. Lúc 23:58 ngày D, R7 của K7 dùng M được nhận thành U7, giữ một lượt đến 00:08 ngày D+1. Khoảng giữ là nửa mở, đúng hạn là hết hạn. Bảng đếm đầu ngày D+1 bằng không cho các khóa ngày D+1; không chuyển U7 sang ngày mới và không xóa U7 khỏi lịch sử ngày D.

M/N cùng giảm 80.000đ cho tiền hàng từ 700.000đ, phân bổ tỷ trọng. Mỗi giỏ gồm 2 P giá 250.000đ/chiếc và 1 Q giá 300.000đ. Trả trước chuyển giữ sang dùng; trả sau mua không khôi phục lượt và bảo lưu ưu đãi phần giữ. Xét lúc 00:01 ngày D+1, trước bất kỳ yêu cầu mới nào của K7:

1. Lập lượng đã dùng/đang giữ/còn nhận mới của M, N, C50 ngày D và C50 ngày D+1 sau khi U7 được nhận. Nêu vì sao U7 không biến mất khi đổi ngày.
2. Xét **độc lập trên trạng thái đó**, K7 gửi yêu cầu mới dùng M hoặc dùng N: từng lựa chọn có vượt giới hạn nào? Không suy một giới hạn “mỗi khách một lần toàn đời C50” chưa có trong đề.
3. Chọn nhánh K7 dùng N tại 00:01 thành U8. U7 thanh toán hợp lệ lúc 00:04. Nêu thay đổi ở M, N và hai ngày C50; tác vụ hết hạn U7 lúc 00:08 có được giải phóng lượt không?
4. U8 sau đó cũng thanh toán hợp lệ, giao đủ; một P của U8 được chấp thuận trả, chưa có hoàn trước đó. Tính phân bổ giảm, tiền hoàn và tiền hàng giữ. Khi RF8 chưa rõ kết quả rồi thông báo thành công đến lặp, cần giữ những liên kết nào để không hoàn hoặc khôi phục lượt hai lần?
5. Viết ba Given–When–Then kiểm chứng đổi ngày, đổi nội dung với mã yêu cầu cũ và hoàn đang chờ; mỗi tiêu chí phải có kết quả quan sát được.

<details>
<summary>Tự đối chiếu Bài 4</summary>

1. Sau nhận U7: M đã dùng 1/giữ 1/còn 1; N đã dùng 1/giữ 0/còn 4. C50 ngày D đã dùng 2/giữ 1/còn 1; C50 ngày D+1 đã dùng 0/giữ 0/còn 4. U7 có khóa kỳ ngày D và vẫn đang giữ tới hạn gốc; mở kỳ mới chỉ tạo bộ đếm khác, không kết thúc quyền cũ hoặc xóa lịch sử. K7-M toàn đời đang giữ 1, K7-C50 ngày D đang giữ 1.
2. M bị chặn bởi K7-M toàn đời đã bị U7 chiếm, dù toàn M còn một và kỳ C50 mới còn bốn. N có thể được xét nhận vì K7-N chưa chiếm, K7-C50 ngày D+1 chưa chiếm, N còn bốn, mọi điều kiện khác đã cho đạt. Hai đánh giá độc lập này không phải nhận cả hai. Nếu doanh nghiệp muốn cấm hai quyền giữ qua kỳ thì phải khai báo ràng buộc bổ sung, không tự suy từ trần theo ngày.
3. Khi U8 nhận: N đã dùng 1/giữ 1/còn 3; C50 ngày D+1 đã dùng 0/giữ 1/còn 3, K7-C50 ngày D+1 đang giữ 1. Thanh toán U7 chuyển M thành đã dùng 2/giữ 0/còn 1; C50 ngày D thành đã dùng 3/giữ 0/còn 1. Tổng chiếm của từng phạm vi liên quan U7 giữ nguyên; N và ngày D+1 không đổi bởi thanh toán U7. Tác vụ 00:08 không được giải phóng quyền đã dùng. Khi U8 thanh toán hợp lệ sau đó, N thành đã dùng 2/giữ 0, C50 ngày D+1 thành đã dùng 1/giữ 0, tổng chiếm mỗi phạm vi vẫn giữ nguyên.
4. Giỏ U8 trước giảm 800.000đ. P nhận giảm 50.000đ, thực trả 450.000đ cho hai chiếc, tức 225.000đ mỗi chiếc; Q giảm 30.000đ, thực trả 270.000đ. Tổng thu 720.000đ. Nghĩa vụ cho một P là 225.000đ, hàng giữ 495.000đ, đối chiếu 720.000đ. RF8 chưa rõ phải giữ quyền tiền cho đúng chiếc P và tham chiếu cùng nghĩa vụ; không tạo lệnh mới cho cùng phần vì timeout. Thành công lặp vẫn chỉ hoàn 225.000đ. Lượt N/K7-N/C50 ngày D+1 đã dùng giữ nguyên theo chính sách; không khôi phục lượt và không áp lại ngưỡng 700.000đ lên hàng giữ.
5. Ba tiêu chí mẫu: (a) **Cho** U7 giữ trước nửa đêm và kỳ đếm theo lúc chấp nhận, **khi** mở ngày D+1, **thì** U7 còn ở ngày D, tổng giữ M toàn đời không giảm và kỳ mới không có bản sao U7. (b) **Cho** R7 gắn U7 dùng M, **khi** gửi lại R7 nhưng thay mã N hoặc lượng P, **thì** trả xung đột nội dung, không sửa U7 hay giữ thêm N. (c) **Cho** RF8 cho một P chưa rõ kết quả, **khi** yêu cầu cùng chiếc và xác nhận thành công đến lặp, **thì** chỉ một nghĩa vụ 225.000đ, lũy kế hoàn 225.000đ và các lượt đã dùng không đổi. Mỗi tiêu chí phải có lịch sử quyền/kỳ, đơn hoặc tham chiếu tiền làm bằng chứng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao kiểm trần toàn mã và trần khách-mã vẫn chưa đủ khi nhiều mã thuộc cùng chiến dịch?
2. Số lượt khả dụng có đổi khi một quyền giữ hợp lệ chuyển thành đã dùng không, và vì sao?
3. Đổi địa chỉ giao hàng hoặc đổi cách viết mã có tự tạo một chủ thể hoặc bộ lịch sử mới không?
4. Điều gì khác nhau giữa hết cửa sổ nhận quyền mới và hết hạn của một quyền đã được giữ?
5. Vì sao hoàn toàn bộ tiền hàng không mặc nhiên trả lại lượt hoặc xóa lịch sử dùng mã?
6. Nếu số tổng đang giữ khác lịch sử quyền, có thể sửa tổng cho khớp màn hình rồi tiếp tục nhận mới không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra</summary>

1. Hai mã có thể cùng tranh trần chiến dịch, còn một khách có thể đổi mã để vượt trần khách-chiến dịch. Mọi phạm vi bắt buộc phải cùng còn chỗ; không lấy giới hạn rộng nhất thay các giới hạn còn lại.
2. Không đổi trong mô hình bài mẫu: tăng đã dùng một và giảm giữ một trên cùng quyền, tổng chiếm không đổi. Tăng đã dùng mà để nguyên giữ sẽ mất lượt không có giao dịch mới; giải phóng sau chuyển dùng sẽ cấp dư quyền.
3. Không tự tạo. Chủ thể theo nguồn nhận diện đã chốt; địa chỉ là ngữ cảnh giao, không mặc nhiên là khách. Cách nhập đã được chuẩn hóa về cùng mã nội bộ dùng chung lịch sử; mã thay thế thật sự phải có chính sách liên kết riêng.
4. Cửa sổ nhận mới quyết định có tạo quyền cho yêu cầu mới hay không; hạn giữ điều khiển quyền đã có. Theo chính sách mẫu, thanh toán sau giờ đóng nhưng trong hạn cũ vẫn hợp lệ, còn lượt được trả sau giờ đóng không tự mở lại chiến dịch.
5. Quyền tiền và lượt thuộc hai hợp đồng khác nhau. Hoàn bám tiền thực trả của dòng/lượng; khôi phục lượt cần sự kiện và điều kiện được duyệt. Mẫu không khôi phục lượt đã dùng khi trả sau mua dù hoàn hết, nhằm giữ đúng giới hạn đã chọn.
6. Không. Cần bảo vệ nhận mới theo chính sách bất nhất, đối chiếu các quyền gốc và sửa bằng điều chỉnh có tham chiếu. Sửa số tổng đơn lẻ có thể cấp lại một chỗ đã cam kết, mất dấu giao dịch và không chứng minh được tiền hoặc quyền của khách.

</details>

## Checklist nghiệm thu

- [ ] Mỗi giới hạn nêu đơn vị đếm, khóa phạm vi, trần, kỳ và nguồn nhận diện; phân biệt không khai báo, bằng không và chưa tải được.
- [ ] Có ca riêng cho toàn mã, khách-mã, chiến dịch và khách-chiến dịch; đổi mã cùng chiến dịch không vượt trần cá nhân áp dụng.
- [ ] Lượng chiếm gồm các quyền giữ còn hiệu lực và đã dùng còn hiệu lực; tổng đếm truy được về từng quyền gốc.
- [ ] Hai yêu cầu tranh lượt cuối hoặc hai giỏ cùng khách chỉ tạo tối đa quyền được phép, kể cả khi dùng hai mã khác nhau.
- [ ] Quyền mã, tồn đúng SKU/chào bán và các tài nguyên bắt buộc được bảo vệ ở cùng điểm chấp nhận; bên không nhận không để giữ treo.
- [ ] Gửi lại cùng mã/cùng nội dung trả giao dịch hiện có và hạn cũ; cùng mã/khác nội dung bị phát hiện xung đột.
- [ ] Chuyển giữ sang dùng giữ nguyên tổng chiếm; sự kiện thanh toán lặp và tác vụ hết hạn cũ không trừ thêm hoặc trả nhầm lượt.
- [ ] Hạn giữ, giờ nhận mới, mốc bằng hạn, múi giờ và kỳ qua nửa đêm có ca biên với thứ tự có thẩm quyền.
- [ ] Hủy/hết hạn, COD và đảo lượt đã dùng có chính sách riêng; giải phóng tham chiếu đúng quyền và chỉ tác động một lần.
- [ ] Đổi giỏ trước nhận tính lại ngưỡng/tổng và xác nhận khi cần; thiếu dữ kiện khách hoặc lịch sử không bị coi là chưa từng dùng.
- [ ] Hoàn từng phần đối chiếu đúng dòng/lượng, phân bổ lịch sử, quyền tiền đang xử lý và lũy kế; không tự khôi phục lượt hoặc xét lại giỏ cũ.
- [ ] Tách kiện, thay trần, hợp nhất tài khoản và đối chiếu bất nhất giữ được lịch sử; thông điệp khách không lộ dữ liệu người khác.

## Kết luận và gói bàn giao

Giới hạn lượt có tác dụng khi mọi phạm vi nói cùng một ngôn ngữ về lần sử dụng, chủ thể và thời điểm. Một giỏ đủ điều kiện về tiền chỉ được cam kết ưu đãi khi còn chỗ ở toàn bộ ràng buộc cần thiết; một quyền đã dùng hoặc một khoản hoàn không được xử lý như thao tác xem giỏ mới.

Gói bàn giao của bài gồm hợp đồng bốn phạm vi, bảng sự kiện giữ/dùng/khôi phục, dữ liệu ca độc lập, bảng quyết định và tiêu chí nghiệm thu nối được tới đơn, dòng hưởng và lịch sử tiền. Nếu nhóm khác có thể tái hiện lượt cuối, gửi lại, tiền đến muộn và hoàn một phần mà không phải tự đoán chính sách, phần phân tích đã có nền tảng để triển khai và kiểm thử.


## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu khái niệm phạm vi giới hạn và cách nền tảng mô tả lượt, không biến hợp đồng C12/C50 thành mặc định của sản phẩm. Đặc biệt, trần khách-chiến dịch, cách gắn kỳ đếm và chính sách không khôi phục sau trả hàng trong bài là quyết định thiết kế mẫu cần được đặc tả riêng.

1. [Shopify Help Center — Discount codes FAQ](https://help.shopify.com/en/manual/discounts/discounts-faq): Tra cứu giới hạn tổng lượt, một lượt theo khách và việc quyền có thể đang bị giữ khi thanh toán chưa hoàn tất; đối chiếu vì sao chỉ đếm đã trả tiền là thiếu.
2. [Shopify Help Center — Discount codes](https://help.shopify.com/en/manual/discounts/discount-methods/discount-codes): Tra cứu số lần dùng, ngày hiệu lực và phạm vi một hạn chế gắn với một discount; dùng để tránh suy trần toàn chiến dịch từ nhãn mỗi khách một lần.
3. [Stripe API — The Promotion Code object](https://docs.stripe.com/api/promotion_codes/object): Tra cứu mã khách nhập, khách được phép dùng, thời điểm hết hạn, trần lượt và số lượt đã ghi nhận của một promotion code; phân biệt mã hiển thị với định danh/phạm vi quyền.
4. [Stripe API — The Coupon object](https://docs.stripe.com/api/coupons/object): Tra cứu trần sử dụng tổng của coupon và số lần đã dùng; đối chiếu lớp ưu đãi được nhiều mã tham chiếu mà không giả định mọi hệ thống có cùng mô hình chiến dịch.
