# Xác định điều kiện nhập mã và điều kiện thực sự được sử dụng mã

> **Trọng tâm:** Đặc tả riêng việc tiếp nhận chuỗi, xác minh quyền theo ngữ cảnh và cam kết sử dụng mã cho đúng dòng mua. **Nguyên tắc cốt lõi:** Nhập được hoặc xem trước có giảm chưa tạo quyền giữ; tiền, lượt mã và quyền hoàn phải bám đúng giao dịch đã được chấp nhận.

## Mục tiêu học tập

- Phân biệt tiếp nhận, nhận diện, đủ điều kiện xem trước, giữ quyền và ghi nhận đã dùng bằng bằng chứng của từng bước.
- Thiết kế điều kiện nhập và sử dụng theo đúng người mua, kênh, vùng, dòng hàng và phiên bản ngữ cảnh.
- Tính cơ sở ngưỡng, phân bổ khoản giảm và nghĩa vụ hoàn của từng phần lượng trong giỏ nhiều nhà bán.
- Xây dựng kết quả nghiệm thu khi tranh suất cuối, dùng mã qua hai thiết bị, gửi lại hoặc tiền đến sau khi quyền đã kết thúc.
- Thiết kế thông báo và hành động tiếp theo để không tiết lộ quyền riêng, không hứa giảm khi thiếu dữ kiện và không thu theo tổng chưa được xác nhận.

## 1. Nhập được mã không có nghĩa được giảm tiền

Khách gõ `MOC100`, bấm **Áp dụng** và nhìn thấy dòng “Mã hợp lệ”. Câu đó có thể chỉ nói chuỗi ký tự được tiếp nhận, mã có tồn tại, giỏ đang đủ điều kiện xem trước hoặc quyền sử dụng đã được giữ cho một đơn. Bốn ý nghĩa này không thay thế nhau. Nếu giao diện dùng cùng một thông báo cho mọi giai đoạn, khách có thể tưởng đã được giữ mức giảm dù chưa đăng nhập, chưa chọn đúng địa chỉ hoặc suất cuối đã được người khác nhận.

Người phân tích nghiệp vụ cần xác định **hệ thống đang chấp nhận điều gì ở mỗi bước**, rồi nối kết quả đó với tiền của từng dòng, lượng tồn được giữ và quyền sử dụng mã. Bài học này không bàn cách thiết kế một ô nhập đẹp hay cách triển khai dịch vụ kỹ thuật; đầu ra là một hợp đồng quyết định đủ rõ để nhóm phát triển, kiểm thử và vận hành cho cùng kết quả.

| Lớp quyết định | Câu hỏi phải trả lời | Kết luận chưa được suy ra |
|---|---|---|
| Tiếp nhận đầu vào | Có cho nhập, dán hoặc gửi chuỗi này tại điểm hiện tại không? | Mã tồn tại hoặc khách được hưởng |
| Nhận diện mã | Chuỗi đã chuẩn hóa xác định mã/chương trình nào, trong phạm vi được phép tra cứu? | Giỏ đủ điều kiện, còn lượt hoặc còn ngân sách |
| Đánh giá theo ngữ cảnh | Người mua, kênh, thời gian, dòng hàng và các điều kiện liên quan có đạt không? | Quyền đã được giữ, đơn đã được nhận hoặc tiền đã được thu |
| Cam kết quyền sử dụng | Có thể giữ quyền, giữ hàng và nhận đúng bộ tiền đã xác nhận không? | Thanh toán đã thành công |
| Ghi nhận đã dùng | Sự kiện nào chuyển quyền đang giữ thành lượt đã dùng? | Khách đã nhận hàng hoặc sau này được cấp lại mã |

Một mã có thể **được nhập nhưng chưa đủ dữ kiện để đánh giá**. Một mã có thể **đủ điều kiện xem trước nhưng không còn tài nguyên để cam kết**. Ngược lại, mã hết thời gian nhận quyền mới không nhất thiết làm mất quyền của đơn đã được chấp nhận trước đó, nếu hợp đồng chương trình cho bảo lưu trong hạn thanh toán.

Trong bài, các tên mã, giá, hạn mức và chính sách của cửa hàng Mộc đều là dữ kiện giả định để thực hành. Không coi chúng là mặc định của mọi nền tảng hoặc kết luận pháp lý về khuyến mãi.

## 2. Viết hợp đồng của mã trước khi xét quyền nhập

### 2.1. Mã là cách gọi tới một quyền, không phải toàn bộ quyền

Chuỗi khách nhìn thấy là **mã nhập**. Phía nghiệp vụ còn có định danh mã, chương trình được liên kết, phiên bản chính sách, loại phát hành và phạm vi chủ thể được dùng. Hai chuỗi khác nhau có thể cùng trỏ tới một chương trình và dùng chung giới hạn; một chương trình cũng có thể có nhiều mã cấp riêng cho từng người.

Ví dụ, `MOC100` là mã công khai của chương trình P100. `LAN-P100` là mã riêng cấp cho tài khoản Lan. Nếu hai mã cùng dùng quỹ P100, việc thay chuỗi không tạo thêm quỹ. Nếu giới hạn chương trình là một lượt cho mỗi khách, nhập hai mã thuộc P100 không mặc nhiên tạo hai quyền giảm trong cùng đơn.

Không nên gộp mọi khái niệm vào một trường “mã đã dùng”. Cần trả lời riêng: ai được nhập; ai được dùng; một lần dùng được đếm ở cấp mã hay chương trình; mã có được chuyển nhượng không; mã có phải được lưu về tài khoản trước không.

### 2.2. Các trường cần chốt trong hợp đồng

| Nhóm dữ kiện | Nội dung cần xác định | Ví dụ về sự mơ hồ cần loại bỏ |
|---|---|---|
| Nhận diện và chuẩn hóa | Định danh mã/chương trình, phiên bản, chữ hoa-thường, khoảng trắng, ký tự được chấp nhận | Tự xóa dấu gạch nối làm hai mã khác nhau thành một |
| Điểm nhập | Giỏ, bước thanh toán, đơn chưa trả tiền, kênh hỗ trợ nào được phép nhận | Cho sửa mã trên đơn đã chấp nhận như đang sửa giỏ |
| Đối tượng | Tài khoản được cấp, thành viên, khách mới, người trả tiền hoặc người nhận nào được xét | Người nhận là thành viên nhưng người mua không đủ quyền |
| Phạm vi giao dịch | Cửa hàng, nhà bán, tiền tệ, kênh, khu vực, phương thức trả tiền | Mã được quảng bá trên ứng dụng nhưng quyền dùng lại bị suy từ đường dẫn quảng cáo |
| Phạm vi hàng | Dòng/lượng góp ngưỡng, dòng/lượng hưởng giảm và phần bị loại | Cộng cả hàng nhà bán khác để vượt ngưỡng dành cho S1 |
| Quyền lợi | Công thức, trần, làm tròn, thứ tự kết hợp, thành phần tiền được giảm | Giảm tiền hàng bị hiểu thành giảm cả phí giao |
| Tài nguyên | Lượt toàn chương trình, lượt mỗi khách, ngân sách, suất quà, giữ quyền đang mở | Chỉ đếm lượt đã trả tiền, bỏ qua nhiều đơn đang giữ |
| Thời gian | Mốc xét, múi giờ, khoảng nhận quyền mới, hạn giữ và sự kiện ghi đã dùng | Đồng hồ giao diện kết thúc nhưng đơn đã giữ quyền còn hạn |
| Sau mua | Hủy, trả một phần, hoàn tiền, khôi phục lượt hoặc cấp mã thay thế | Cứ có hoàn tiền là tự cộng lại lượt dùng |

Mã chưa được nhận diện không phải một mức giá bằng không. Thiếu dữ kiện điều kiện không phải khách đã thất bại. Cần giữ các trạng thái này tách biệt để không biến việc chưa biết thành một quyền hoặc một lời từ chối không có căn cứ.

## 3. Điều kiện được nhập: quyết định tiếp nhận, chưa phải quyết định tiền

### 3.1. Chọn điểm nhập và mức dữ kiện tối thiểu

Cửa hàng có thể cho khách chưa đăng nhập nhập mã để lưu ý định, rồi yêu cầu đăng nhập trước khi đánh giá quyền cá nhân. Cửa hàng khác có thể chỉ cho nhập sau khi chọn cửa hàng và tiền tệ. Cả hai cách cần một quy tắc rõ, không nên suy từ việc ô nhập hiện hay ẩn.

Nếu cho khách chưa đăng nhập nhập mã thành viên, kết quả phù hợp là “Đã lưu mã để kiểm tra sau khi đăng nhập”, không phải “Đã giảm 100.000đ”. Nếu mã chỉ có thể dùng sau khi chọn vùng giao, không nên giả định vùng mặc định đủ điều kiện để hiện tổng chắc chắn.

| Tình trạng ở điểm nhập | Chính sách tiếp nhận mẫu | Trạng thái tiền phù hợp |
|---|---|---|
| Giỏ chưa có hàng | Có thể lưu mã chờ đánh giá nếu chương trình cho phép | Chưa có khoản giảm được áp dụng |
| Chưa đăng nhập, mã cần quyền tài khoản | Nhận chuỗi hoặc yêu cầu đăng nhập theo thiết kế đã chốt | Chưa xác định quyền cá nhân |
| Chưa chọn địa chỉ, mã phụ thuộc vùng giao | Giữ mã ứng viên, yêu cầu dữ kiện vùng tối thiểu | Tổng có điều kiện, chưa đủ căn cứ chốt |
| Đã có đơn được chấp nhận | Không sửa mã bằng đường thay đổi giỏ thông thường | Dùng tiền và quyền của đơn đã nhận |
| Chuỗi không đáp ứng định dạng được công bố | Từ chối đầu vào và nêu cách sửa phù hợp | Không tự đổi thành một mã gần giống |
| Mã được nhận diện nhưng đang không thể đánh giá do lỗi | Cho thử lại hoặc theo dõi trạng thái chưa xác định | Không coi là hợp lệ hoặc không đủ điều kiện chắc chắn |

Ẩn ô nhập là một quyết định trải nghiệm, không phải hàng rào quyền sử dụng. Yêu cầu gửi từ giỏ cũ, một thiết bị khác hoặc kênh khác vẫn phải được xét theo hợp đồng có thẩm quyền ở điểm tạo cam kết.

### 3.2. Chuẩn hóa không được làm đổi danh tính mã

Quy tắc mẫu có thể cho bỏ khoảng trắng đầu/cuối và không phân biệt chữ hoa-thường. Khi đó ` moc100 ` và `MOC100` cùng nhận diện P100. Nhưng không được tự bỏ dấu, đổi số `0` thành chữ `O` hoặc ghép các phần nếu chưa có chính sách, vì những biến đổi này có thể chỉ sang mã khác.

Cần chốt cách xử lý chuỗi rỗng, ký tự không được hỗ trợ, mã dài vượt giới hạn và việc khách dán nhiều mã cùng lúc. Nếu chỉ hỗ trợ một mã chủ động, đừng âm thầm chọn một mã trong danh sách khách dán. Nếu hỗ trợ nhiều mã, mỗi mã vẫn cần kết quả và quan hệ kết hợp riêng.

Phản hồi lỗi nhập nên giúp người có mã đúng tự sửa, nhưng không trở thành cách dò mã riêng hoặc thông tin tài khoản khác. Một thông báo công khai như “Mã chưa thể áp dụng cho lần mua này” có thể đi kèm hành động đăng nhập/kiểm tra điều kiện; không cần nói mã riêng đang thuộc về người cụ thể nào.

## 4. Điều kiện được sử dụng: xét đúng người và đúng ngữ cảnh

### 4.1. Người nhập, người mua, người trả và người nhận không luôn là một

Mã cấp riêng cần gắn với chủ thể mà chương trình đã định nghĩa. Không suy rằng ai biết chuỗi đều là chủ quyền. Một nhân viên có thể nhập mã thay khách; một người có thể mua tặng; cùng một tài khoản có thể nhận nhiều địa chỉ. Hợp đồng phải chỉ ra vai trò nào được xét.

Với “khách mới”, cần định nghĩa sự kiện làm mất quyền: từng tạo đơn, từng có đơn được chấp nhận hay từng hoàn tất lần mua. Nếu chương trình chọn “chưa có lần mua thành công”, vẫn cần tính quyền đang giữ ở các đơn song song để không cho một người đồng thời dùng nhiều lần. Đây là ranh giới giữa **chưa có lịch sử dùng xong** và **còn quyền để giữ thêm**.

Mã cấp riêng có thể cho phép lưu vào ví ưu đãi nhưng chưa cho đổi thành lợi ích. Việc bấm “Lưu mã” chỉ chứng minh đã thu nhận đề xuất theo chính sách; không mặc nhiên giữ ngân sách, tồn kho hay mức giá của một giỏ chưa tồn tại.

### 4.2. Dùng ba trạng thái cho từng điều kiện

| Trạng thái | Ý nghĩa | Hệ quả mẫu |
|---|---|---|
| ĐẠT | Có đủ bằng chứng cho điều kiện tại ngữ cảnh/mốc xét | Được đi tiếp tới điều kiện khác và tài nguyên |
| KHÔNG ĐẠT | Có bằng chứng điều kiện không thỏa | Không cam kết quyền theo nhánh đó; nêu hành động hữu ích nếu có |
| CHƯA XÁC ĐỊNH | Thiếu dữ kiện hoặc nguồn có thẩm quyền chưa trả kết quả | Không hứa giảm chắc chắn; không tự biến thành khách không đủ quyền |

Một khách chưa đăng nhập khác khách đã xác minh không thuộc nhóm. Địa chỉ chưa đủ chi tiết khác địa chỉ đã xác định nằm ngoài vùng. Bên xác minh phương thức trả tiền chưa phản hồi khác phương thức đã biết là không được hỗ trợ.

Khi có nhiều điều kiện, kết luận cuối cần giữ dấu vết những gì đã biết và chưa biết. Nếu đã có một chặn bắt buộc rõ ràng, hệ thống có thể không cần gọi thêm dữ liệu không cần thiết; khi đó điều kiện chưa chạy phải ghi “chưa đánh giá”, không tô thành đạt.

### 4.3. Ngữ cảnh cần đánh giá lại

- Đổi tài khoản hoặc trạng thái thành viên làm thay đổi bằng chứng quyền người mua.
- Đổi kênh tạo đơn có thể làm đổi quyền tham gia, dù sản phẩm và giá không đổi.
- Đổi địa chỉ hoặc nhóm giao có thể làm đổi vùng được giảm phí và tổng được xác nhận.
- Đổi phương thức trả tiền có thể làm mất quyền chương trình dành riêng cho một phương tiện.
- Đổi nhà bán, biến thể hoặc lượng làm thay đổi tập hàng góp ngưỡng và tập hưởng.
- Qua mốc thời gian, thay phiên bản chương trình hoặc hết hạn giữ quyền có thể buộc đánh giá mới cho giao dịch chưa được nhận.

Không phải sự kiện nào cũng cho phép viết lại giao dịch đã chấp nhận. Tài khoản mất hạng sau ngày mua không tự làm mất ưu đãi lịch sử của đơn, trừ một quy trình điều chỉnh có căn cứ và chính sách riêng. Bài học phân biệt đánh giá giỏ mới với giải quyết hậu quả sau mua, không đặt ra quyền tự thu hồi ưu đãi.

## 5. Giỏ đủ điều kiện phải được chứng minh tới dòng và phần lượng

### 5.1. Tách ba phạm vi của chương trình

Một mã có thể yêu cầu tổng hàng S1 đạt ngưỡng nhưng chỉ giảm cho dòng áo; một mã khác dùng toàn bộ hàng hợp lệ để xét ngưỡng và chia giảm cho tất cả dòng hưởng. Cần nêu riêng:

1. **Tập góp điều kiện:** dòng và phần lượng được tính vào ngưỡng tiền/số lượng.
2. **Tập hưởng:** dòng, nhóm giao hoặc phần lượng nhận lợi ích.
3. **Tập phân bổ:** nơi ghi khoản giảm để tính thực trả và hoàn từng phần.

Tập phân bổ không nên chứa dòng 0đ hoặc hàng bị loại chỉ để phép cộng dễ làm. Nếu có quà, thẻ quà tặng được bán như hàng hóa, hàng trả trước hay hàng nhà bán khác, phải có quy tắc tham gia cụ thể. Một nguồn số dư dùng để trả không phải hàng góp ngưỡng và cũng không phải khoản giảm thứ hai.

### 5.2. Chốt cơ sở ngưỡng và thứ tự tính

“Mã cho đơn từ 900.000đ” chưa nói rõ xét trước hay sau giảm dòng, có gồm thuế hay phí giao, dùng tiền của nhà bán nào. Hợp đồng cần gắn tên với cơ sở tiền. Ví dụ:

```text
Cơ sở MOC100 = tiền hàng của các dòng S1 đủ phạm vi,
               sau giảm trực tiếp của dòng,
               trước chính khoản giảm MOC100,
               không gồm phí giao và hàng S2.
Điều kiện ngưỡng: cơ sở MOC100 >= 900.000đ.
Quyền lợi: giảm cố định 100.000đ vào tập hưởng S1 hợp lệ,
           không vượt tiền còn được giảm của tập đó.
```

Nếu có ưu đãi khác, quyền được kết hợp và thứ tự áp dụng là hai quyết định khác nhau. Một mã bị loại vì không được dùng cùng mã khách đang giữ không nên được mô tả là chuỗi sai. Khi khách đổi mã chủ động, cần cho thấy tổng mới và quyền nào sẽ bị thay thế; không tự dùng một mã riêng hiếm chỉ vì nó làm tổng thấp hơn mà chưa có chính sách cho phép.

### 5.3. Còn suất khác với đạt công thức

Giỏ có thể đủ ngưỡng và đúng nhóm nhưng không còn ngân sách hoặc lượt. Vì vậy kết quả cần phân biệt “đủ điều kiện về giỏ” với “không thể giữ quyền lúc này”. Nếu cùng lúc không giữ được hàng và mã, cửa hàng không nên để một quyền tạm treo không có đơn hoặc không có hạn kết thúc.

Thứ cần nghiệm thu là kết quả nhất quán: tổng lượng và quyền đã cam kết không vượt giới hạn, không thu theo tổng chưa được khách chấp nhận. Nhóm phân tích không cần áp đặt một kiểu triển khai kỹ thuật, nhưng phải đặc tả trường hợp thành công, thất bại, đang xử lý và đối soát khi một bước chưa rõ kết quả.

## 6. Từ mã ứng viên đến lượt đã dùng

### 6.1. Vòng đời nghiệp vụ mẫu

| Trạng thái | Bằng chứng đang có | Tác động quyền và tiền trong chính sách mẫu |
|---|---|---|
| Đã nhập | Chuỗi và giỏ/ngữ cảnh liên quan | Chưa giữ lượt, quỹ, hàng hoặc tạo khoản thu |
| Đã nhận diện | Biết mã và phiên bản chương trình | Chưa bảo đảm đủ điều kiện |
| Chờ dữ kiện | Biết điều kiện còn thiếu | Không hiển thị giảm như tổng chắc chắn được nhận |
| Đủ điều kiện xem trước | Bản tính có dòng hưởng và cơ sở rõ | Chưa chiếm suất; có thể thay đổi trước cam kết |
| Đang phân xử nhận đơn | Yêu cầu có định danh ý định và bộ tiền đã xác nhận | Không cho yêu cầu mới vượt qua cùng giới hạn; kết quả chưa rõ phải được theo dõi |
| Đang giữ quyền cho đơn | Có đơn, lượng giữ và quyền ưu đãi cùng hạn | Tính vào quyền đang bận, chưa tính thêm như một lượt đã dùng khác |
| Đã dùng | Sự kiện ghi dùng theo hợp đồng đã xảy ra | Chuyển từ giữ sang dùng đúng một lần; không trừ tài nguyên hai lần |
| Đã kết thúc quyền giữ | Có sự kiện hủy/hết hạn hợp lệ | Giải phóng theo chính sách, không tạo ưu đãi hoặc đơn mới |

Sự kiện “đã dùng” có thể khác nhau giữa các chương trình. Với đơn trả trước, mẫu ở mục 7 dùng sự kiện thanh toán thành công trong hạn. Với COD, cửa hàng có thể chọn nhận đơn hoặc một mốc thực hiện khác. Không lấy “chưa thu được tiền” làm lý do bỏ đếm mọi quyền COD đang cam kết nếu điều đó cho phép khách giữ vô hạn lượt một lần.

### 6.2. Hai loại hạn không được nhập làm một

**Khoảng nhận quyền mới** quyết định yêu cầu mới có được tham gia. **Hạn giữ quyền của đơn** quyết định một cam kết cũ còn được tiếp tục tới đâu. Nếu chương trình ngừng nhận mới lúc 10:00 và đơn được nhận lúc 09:59 với quyền thanh toán tới 10:09, thanh toán lúc 10:03 có thể vẫn dùng đúng mã đã giữ. Điều đó chỉ đúng khi hợp đồng đã nêu bảo lưu và không có sự kiện chấm dứt quyền khác.

Ngược lại, giỏ chỉ từng xem trước mã lúc 09:59 nhưng chưa được nhận đơn thì không có quyền cũ để mang qua 10:00. Một ảnh chụp màn hình hoặc mã báo giá hết hiệu lực không tự tạo ngoại lệ.

### 6.3. Xác nhận của khách gắn với bộ tiền và quyền nào?

Cần lưu được khách xác nhận phiên bản giỏ nào, mã/kế hoạch ưu đãi nào, dòng hưởng nào, tổng tiền nào và điều kiện cần biết nào. Nếu tổng không đổi nhưng mã đổi từ công khai sang mã riêng một lần, hoặc nhà bán/biến thể đổi, đó vẫn có thể là thay đổi có ý nghĩa cần xác nhận theo chính sách.

Khi không giữ được mã đã xác nhận, không tự thu giá không mã. Trả về phương án mới, giải thích quyền đã đổi và yêu cầu xác nhận phù hợp. Trạng thái “đang xử lý” không nên bị trình bày như “áp dụng thất bại, hãy tạo đơn khác” khi yêu cầu trước có thể đã tạo đơn và giữ quyền.

## 7. Sản phẩm mẫu: từ nhập MOC100 đến cam kết và hoàn một chiếc

### 7.1. Dữ kiện và chính sách cố định

Cửa hàng Mộc có giỏ G1 như sau. Giá trong ca đã là giá hàng phải tính theo dữ kiện mẫu; không phát sinh khoản thuế tách thêm. Phí giao là 30.000đ cho cả đơn, không thuộc cơ sở xét mã, không được mã giảm và không hoàn trong nhánh trả hàng mẫu.

| Dòng | Nhà bán | Biến thể | Số lượng | Đơn giá | Tiền hàng trước mã | Góp ngưỡng MOC100 | Nhận giảm MOC100 |
|---|---|---|---:|---:|---:|---|---|
| A | S1 | Áo đen M | 2 chiếc | 300.000đ | 600.000đ | Có | Có |
| B | S1 | Túi nâu | 1 chiếc | 400.000đ | 400.000đ | Có | Có |
| C | S2 | Bình xanh | 1 chiếc | 200.000đ | 200.000đ | Không | Không |
| **Tổng** | | | | | **1.200.000đ** | **1.000.000đ** | **A và B** |

Hợp đồng P100/MOC100 phiên bản V1:

- Mã được công khai và cho nhập trên giỏ ứng dụng ngay cả trước đăng nhập. Chuẩn hóa chỉ bỏ khoảng trắng đầu/cuối và không phân biệt chữ hoa-thường.
- Quyền dùng dành cho tài khoản thành viên đã xác minh, tạo đơn trên ứng dụng, địa chỉ nhận thuộc vùng N. Trong ca này chưa áp dụng điều kiện loại thẻ hoặc ngân hàng.
- Cơ sở ngưỡng là hàng S1 sau giảm dòng, trước MOC100, không gồm phí và S2; từ 900.000đ trở lên. Dữ kiện G1 không có khoản giảm dòng khác.
- Giảm cố định 100.000đ cho A và B, chia theo tiền hàng được hưởng; không dùng đồng thời mã giảm hàng khác. Một lượt cho mỗi tài khoản, tính cả quyền đang giữ.
- Khoảng nhận quyền mới ngày giả định 18/12/2026 là từ 09:00 tới trước 10:00, múi giờ UTC+07:00. Thời điểm phân xử nhận đơn là mốc có thẩm quyền, không phải giờ trên thiết bị khách.
- Bản xem trước không giữ suất. Khi nhận đơn trả trước, giữ đồng thời quyền ưu đãi và lượng hàng trong 10 phút từ mốc nhận, kể cả hạn đó đi qua 10:00. Đơn thanh toán thành công trong hạn chuyển quyền giữ sang đã dùng một lần.
- Hết hạn mà chưa có tiền, đơn chấm dứt theo quy trình mẫu và giải phóng quyền đúng một lần. Tiền thật đến sau đó phải được ghi nhận, đối soát và xử lý hoàn; không tự phục hồi đơn.
- Trả một phần sau giao bảo lưu mức giảm của phần giữ lại, hoàn theo thực trả phân bổ lịch sử. Không khôi phục lượt mã sau một lần trả hoặc hoàn của đơn đã dùng.

### 7.2. Ba bước có kết quả khác nhau

**Bước 1 — 09:55, chưa đăng nhập:** Khách K1 nhập ` moc100 `. Đầu vào được tiếp nhận và nhận diện thành MOC100, nhưng chưa xác minh quyền tài khoản hoặc vùng nhận. Màn hình có thể cho biết điều kiện mẫu cần hoàn tất; không ghi K1 đã được giữ 100.000đ.

**Bước 2 — 09:58, đầy đủ dữ kiện:** K1 đã đăng nhập đúng tài khoản thành viên, kênh ứng dụng, địa chỉ vùng N. Hàng còn đủ, chưa có lượt đang giữ hoặc đã dùng của K1. Bản xem trước Q1 tính cơ sở 1.000.000đ và giảm 100.000đ. Tại lúc này, chương trình báo còn một suất chung nhưng Q1 chưa giữ nó.

**Bước 3 — 09:59, nhận đơn:** K1 xác nhận G1/Q1 và gửi ý định mua R1. Tại điểm phân xử, hệ thống vẫn xác minh đúng bộ tiền, đủ hàng và còn suất. R1 được nhận thành D1, giữ hai A, một B, một C và một quyền P100 tới 10:09. Khách K2 có cùng bản xem trước không được hứa thêm suất cuối; nếu thất bại, K2 chỉ được chọn lại phương án khác sau khi thấy tiền thay đổi.

### 7.3. Đối chiếu tiền của bản được chấp nhận

| Thành phần | A | B | C | Tổng |
|---|---:|---:|---:|---:|
| Trước MOC100 | 600.000đ | 400.000đ | 200.000đ | 1.200.000đ |
| Tỷ trọng trong tập hưởng | 60% | 40% | Không thuộc tập | 100% của A+B |
| Giảm MOC100 | 60.000đ | 40.000đ | 0đ | 100.000đ |
| **Thực trả tiền hàng** | **540.000đ** | **360.000đ** | **200.000đ** | **1.100.000đ** |

Phí giao 30.000đ làm tổng phải trả D1 bằng **1.130.000đ**. Hai chiếc A có cùng thực trả 270.000đ/chiếc trong ca này. Số tiền giảm không phải 120.000đ vì mã không phải giảm 10% toàn giỏ; cũng không được chia giảm cho C chỉ vì C xuất hiện trong cùng một đơn.

Lúc 10:03, D1 thanh toán thành công đủ 1.130.000đ, vẫn trong hạn giữ. Quyền P100 chuyển từ đang giữ sang đã dùng. Việc chương trình đã ngừng nhận quyền mới lúc 10:00 không làm khoản tiền hợp lệ này thành tiền đến muộn. Lượng giữ cho đơn trả tiền cũng không được tác vụ hết hạn chờ thanh toán lúc 10:09 giải phóng nhầm.

### 7.4. Yêu cầu gửi lại và các nhánh trước cam kết

Sau khi D1 đã nhận, K1 gửi lại R1 cùng nội dung. Hệ thống trả kết quả của D1, không đánh giá như yêu cầu nhận quyền mới sau 10:00, không tạo thêm đơn, giữ tồn hay lượt mã. Nếu vẫn dùng R1 nhưng đổi A từ hai thành ba chiếc, đó là xung đột nội dung; không có quyền âm thầm tăng lượng trong D1.

Hai thay đổi sau đây là **ca độc lập từ giỏ G1 trước khi tạo D1**, không phải thao tác tiếp nối trên đơn đã trả tiền:

| Thay đổi giỏ trước cam kết | Cơ sở MOC100 mới | Quyền dùng | Tiền phải xác nhận lại |
|---|---:|---|---:|
| Bớt một A, giữ B và C | 300.000 + 400.000 = 700.000đ | Không đạt ngưỡng | 300.000 + 400.000 + 200.000 + 30.000 = **930.000đ** |
| Bỏ C, giữ hai A và B | 1.000.000đ | Vẫn đạt nếu các điều kiện khác còn đúng | 1.000.000 − 100.000 + 30.000 = **930.000đ** |

Cùng tổng 930.000đ nhưng hai trường hợp có lý do, tập hàng và quyền mã khác nhau. Không thể chỉ so tổng để quyết định giữ lại nhãn “đã dùng mã”. Ở nhánh bớt A, giảm một món 300.000đ chỉ làm tổng giảm 200.000đ so với G1 đã có mã, vì giỏ mới mất khoản giảm 100.000đ.

### 7.5. Hoàn một phần của D1 sau giao

D1 đã trả đủ và giao đủ. Khách trả một A, yêu cầu được chấp thuận theo chính sách mẫu. Dòng A đã thực trả 540.000đ cho hai chiếc, nên nghĩa vụ hoàn tiền hàng của một A là **270.000đ**. Không hoàn giá niêm yết 300.000đ và không xét lại ngưỡng theo giỏ còn giữ.

| Đối chiếu sau khi khoản hoàn RF1 thành công | Số tiền |
|---|---:|
| Một A đã hoàn | 270.000đ |
| Một A giữ lại | 270.000đ |
| B giữ lại | 360.000đ |
| C giữ lại | 200.000đ |
| Phí giao không hoàn theo giả định | 30.000đ |
| **Đã hoàn + phần giữ** | **270.000 + 860.000 = 1.130.000đ** |

Khi mới lập RF1, trạng thái là phải hoàn hoặc đang xử lý; chỉ ghi đã hoàn sau bằng chứng kết quả tiền thành công. Kết quả RF1 gửi lại không tăng hoàn lũy kế. Lượt P100 đã dùng không được cấp lại chỉ vì hoàn một chiếc; đây là chính sách rõ của tình huống, không phải kết luận áp cho mọi cửa hàng.

### 7.6. Sản phẩm bàn giao: quy tắc chuyển trạng thái và bằng chứng nghiệm thu

Bộ bàn giao dùng đúng G1, P100/V1, R1 và D1 ở trên. Các hàng sau là một hành trình thành công; hàng có điều kiện ngoại lệ chỉ là nhánh thay thế tại điểm nêu, không cộng tiền hoặc tài nguyên với hành trình chính.

| Quy tắc | Given — dữ kiện đã có | When — sự kiện | Then — kết quả và bằng chứng phải giữ |
|---|---|---|---|
| NM-01 — Tiếp nhận | 09:55, K1 chưa đăng nhập hoặc chưa có vùng; chuỗi có thể chuẩn hóa thành MOC100 | Khách bấm áp dụng | Lưu ý định/ứng viên theo chính sách, nêu dữ kiện thiếu; số quyền giữ, đơn và khoản thu đều chưa tăng. Bằng chứng phân biệt nhận diện được mã với quyền chưa xác định |
| NM-02 — Xem trước | 09:58, K1 đúng thành viên/kênh/vùng; A+B là 1.000.000đ | Lập Q1 cho G1 | Giảm A 60.000đ, B 40.000đ, C 0đ; tổng 1.130.000đ gồm phí; chưa chiếm suất. Q1 gắn phiên bản giỏ và P100/V1 |
| NM-03 — Nhận và giữ | 09:59, K1 đã xác nhận Q1; tại điểm phân xử còn đủ hàng và suất | R1 được chấp nhận thành D1 | Có một D1, một quyền P100 cùng lượng hàng của G1 giữ tới 10:09; ghi bộ tiền, chủ quyền, hạn và liên kết giữ. Nếu không giữ được một quyền bắt buộc, không nhận tổng cũ; xử lý kết thúc/đối soát mọi phần giữ dở |
| NM-04 — Dùng và gửi lại | D1 còn hạn; tiền 1.130.000đ được xác nhận lúc 10:03 | Chuyển quyền sang đã dùng; sau đó nhận lại R1 cùng nội dung | Một lượt đã dùng thay cho một quyền giữ, không trừ kép; trả D1/trạng thái hiện tại khi gửi lại. Đếm đơn, lượng cam kết, lượt và tiền không tăng do lặp |
| NM-05 — Quyền hoàn | D1 đã thu/giao đủ, một A được chấp thuận trả, chưa có hoàn trước | Tạo RF1 cho lượng trả một | Nghĩa vụ tiền hàng 270.000đ gắn A của D1; phần giữ gồm phí là 860.000đ. Chưa ghi đã hoàn khi chỉ gửi yêu cầu; không xét lại ngưỡng hiện tại hoặc cấp lại lượt |
| NM-06 — Kết quả tiền | RF1 đang xử lý cùng nghĩa vụ/tham chiếu | Nhận bằng chứng hoàn thành công rồi nhận lại cùng kết quả | Ghi một khoản hoàn thành công 270.000đ; 270.000đ + 860.000đ = 1.130.000đ. Sự kiện lặp không tăng hoàn lũy kế, không giải phóng quyền mã đã dùng |

**Bốn điểm phân tích thiết kế:**

1. **Tách phản hồi theo bằng chứng:** NM-01 không dùng nhãn đã giảm của NM-02/NM-03, vì biết mã không chứng minh người mua hoặc vùng. Giao diện vẫn cho khách sửa/hoàn thiện mà không hứa một quyền chưa tồn tại.
2. **Tách tập hàng và phạm vi tiền:** C xuất hiện trong cùng đơn nhưng không góp ngưỡng hoặc nhận giảm. Lưu riêng phần A+B và phân bổ 60.000đ/40.000đ làm kết quả mua lẫn trả một chiếc đều kiểm chứng được.
3. **Phân xử cả hàng lẫn suất tại cam kết:** Q1 có thể đúng khi tạo nhưng tài nguyên đổi trước R1. Quy tắc nhận hoặc kết thúc/đối soát phần dở bảo vệ khách thắng, khách thua và giới hạn chung; không lấy tính đúng của công thức để thay bằng chứng có quyền.
4. **Nối cùng ý định và lịch sử:** R1 cùng nội dung nối D1, RF1 nối nghĩa vụ của một A. Việc chương trình đóng hoặc giỏ mới thay đổi không biến tác động cũ thành một lần dùng/hoàn mới.

**Nhánh ngoại lệ — nguồn xác minh thành viên chưa rõ:** Tại 09:58, nếu nguồn quyền tài khoản chưa trả kết quả, kết luận là chưa xác định quyền chứ không phải đã đủ hay chắc chắn không đạt. Giữ rõ phiên bản đang chờ; không khóa suất hoặc thu tổng có mã chỉ vì một phản hồi cũ từng báo là thành viên. Khi bằng chứng đủ tới nơi, chỉ đánh giá tiếp cho ngữ cảnh còn hiện hành; nếu mốc nhận mới đã từ 10:00 thì không cấp P100 cho một giỏ chưa có quyền cũ. Nếu sau đó khách chọn mua không mã, cần bản tiền không mã và xác nhận riêng, không tự thu thay.

## 8. Suất cuối, chiếc cuối và yêu cầu gửi lại

### 8.1. Không dùng kết quả xem trước để giữ hai lần cùng một quyền

Hai bản xem trước cùng thấy còn một suất không có nghĩa cả hai đều được nhận. Tại điểm cam kết cần bảo vệ đồng thời giới hạn của chương trình, tài khoản, ngân sách và hàng liên quan. Nếu quyền mã đã được giữ cho yêu cầu thắng, yêu cầu thua không được nhận tổng tiền có mã rồi thu bù sau.

Ca kiểm thử chiếc cuối độc lập: A chỉ còn một chiếc, B còn đủ; mỗi khách mua một A và hai B của S1, tiền hàng góp ngưỡng 1.100.000đ. Cả hai người đều là thành viên hợp lệ trong vùng/kênh, chương trình chỉ còn một suất. Chỉ tối đa một yêu cầu được nhận cả một A và quyền mã. Bên không được nhận phải không có đơn thành công với bộ tiền cũ, không có khoản thu mới và không giữ một phần tài nguyên vô thời hạn.

Nếu không đủ khả năng nhận toàn giỏ mà cửa hàng cho mua phần còn lại, phải xem đó là phương án có tiền và điều kiện mã mới để khách xác nhận. Không tự bỏ chiếc A rồi giữ nguyên quyền mã của tập hàng cũ.

### 8.2. Một tài khoản dùng hai thiết bị

Giới hạn một lượt mỗi khách cần tính quyền đang giữ. Nếu thiết bị thứ nhất đã tạo D1 và giữ P100, thiết bị thứ hai không được dùng việc D1 chưa thanh toán để nhận thêm quyền P100 cho đơn khác. Nếu khách muốn thay phương án mua, phải có bước kết thúc/chuyển quyền theo chính sách, không để hai đơn cùng hứa một lượt.

Ngược lại, chỉ nhập mã ở thiết bị thứ nhất chưa nên chặn người đó nhập ở thiết bị thứ hai nếu bước nhập chưa giữ quyền. Hợp đồng cần chỉ rõ lúc nào tài nguyên trở thành “đang bận”, nếu không hành vi gõ thử sẽ vô tình khóa quyền mua.

### 8.3. Gửi lại cùng việc khác với mua lần mới

Với cùng ý định R1 và cùng nội dung, trả kết quả đã có hoặc trạng thái hiện tại của cùng việc. Với cùng R1 nhưng nội dung khác, báo xung đột cần xử lý. Với một ý định mua mới thật sự, xét lại điều kiện hiện hành và quyền còn lại; không tự xem mọi giỏ giống nhau là lỗi lặp.

Đổi mã định danh gửi yêu cầu không tạo quyền vượt một-lượt-mỗi-khách. Ngược lại, sự kiện thanh toán hoặc hoàn bị gửi lặp không tạo thêm một lần dùng, một lần giải phóng hay một khoản tiền. Khóa nhận diện sự kiện và liên kết nghĩa vụ phải giải thích được cùng việc nghiệp vụ, không chỉ cùng chuỗi mã giảm.

### 8.4. Chưa rõ kết quả không phải thất bại chắc chắn

Nếu khách mất kết nối ngay sau chốt, phải có cách xem trạng thái của cùng R1/D1. Không hướng dẫn tạo một yêu cầu tiền mới khi lần trước có thể đã thành công. Khi kết quả thanh toán chưa rõ sát hạn, hợp đồng phải nêu cách phân xử và đối soát; không vừa giải phóng quyền, vừa cho kết quả đến muộn tự nhận lại suất đã cấp cho khách khác.

## 9. Thay đổi dữ kiện, kết thúc giữ và hậu quả sau mua

### 9.1. Khi nào cần tính lại?

| Sự kiện | Trước nhận đơn | Sau nhận đơn |
|---|---|---|
| Bớt/tăng lượng | Xét lại ngưỡng, trần và tập hưởng | Theo quy trình sửa/hủy một phần với căn cứ đã nhận |
| Đổi biến thể hoặc nhà bán | Đánh giá phạm vi và nguồn giá mới | Không âm thầm thay dòng gốc |
| Đăng nhập/đổi tài khoản | Xác minh lại quyền chủ thể | Không chuyển mã riêng hoặc nghĩa vụ tiền sang tài khoản khác bằng việc mở lại giỏ |
| Đổi địa chỉ | Xét vùng, phí và quyền liên quan | Xử lý thay đổi thực hiện theo chính sách đã cam kết |
| Đổi phương thức trả | Xét lại quyền phương thức, tổng và yêu cầu xác nhận | Không tự sửa giá lịch sử khi kết quả tiền đến |
| Hết hạn nhận mới | Giỏ chưa có quyền giữ phải xét theo mốc hiện hành | Quyền cũ chỉ tiếp tục trong điều kiện/hạn đã cấp |
| Trả hàng sau giao | Không áp dụng | Tính quyền hoàn theo dòng/lượng, phân bổ và chính sách gốc |

Kết quả trả về từ giỏ V4 không được ghi đè V5 đã đổi địa chỉ hoặc mã, dù tổng V4 nhìn hấp dẫn hơn. Thông báo, tiền và danh sách điều kiện phải cùng thuộc phiên bản ngữ cảnh. Nếu một nguồn còn thiếu, nêu phần chưa xác định thay vì ghép giá cũ với phí mới.

### 9.2. Giải phóng và khôi phục không cùng nghĩa

Giải phóng quyền giữ vì đơn chưa trả tiền hết hạn làm tài nguyên không còn bận cho đơn đó. Khôi phục một mã đã dùng sau hoàn tiền là chính sách cấp quyền mới hoặc phục hồi quyền riêng. Không dùng chung một thao tác “cộng lượt” cho cả hai.

Một lần hủy có thể cần giải phóng tồn nhưng không đưa hàng bị chặn chất lượng trở lại bán được. Một khoản hoàn có thể hoàn tất nhưng chương trình đã hết thời gian nhận mới. Một mã được cấp lại có thể có thời hạn khác và cần định danh mới. Các vòng đời này phải được theo dõi riêng, không suy “hủy xong” nghĩa là mọi thứ quay về trạng thái ban đầu.

### 9.3. Phương thức trả tiền có điều kiện cần tránh vòng lặp

Nếu mã chỉ dành cho phương tiện X, cần xác định bằng chứng nào đủ để tính giảm và nhận đơn. Khách chọn biểu tượng X chưa đồng nghĩa một khoản tiền qua X đã được xác nhận. Tuy nhiên, yêu cầu phải thu xong mới được biết tổng cũng có thể tạo vòng lặp: chưa có tổng thì không biết phải thu bao nhiêu.

Hợp đồng có thể dùng một bước xác minh phương tiện trước cam kết, một quyền có điều kiện với lộ trình thất bại rõ, hoặc chỉ áp lợi ích sau mua theo chương trình đã công bố. Chọn một cách và nêu đúng sự thật trên giao diện. Không giả định “thu theo giá có mã rồi tính sau” khi chưa có chính sách cho chênh lệch hoặc sự đồng ý của khách.

## 10. Hồ sơ quyết định và bảng phân xử bàn giao

### 10.1. Thông tin cần lưu để giải thích một lần áp mã

| Nhóm bằng chứng | Nội dung tối thiểu theo nhu cầu nghiệp vụ |
|---|---|
| Nhận diện | Mã đã chuẩn hóa, định danh mã/chương trình, phiên bản được đánh giá |
| Ngữ cảnh | Ý định mua, phiên bản giỏ, kênh, chủ thể được xét, vùng và thời điểm phân xử |
| Điều kiện | Kết quả từng điều kiện, dữ kiện hoặc nguồn bằng chứng, phần còn thiếu/chưa đánh giá |
| Tiền | Dòng/lượng góp ngưỡng, cơ sở tiền, tập hưởng, công thức, khoản giảm và phân bổ |
| Cam kết | Mã đơn, quyền đang giữ, hạn giữ, lượng tồn liên quan, sự kiện chuyển trạng thái |
| Sau mua | Dòng/lượng hủy hoặc trả, chính sách hoàn, nghĩa vụ, khoản đang xử lý và kết quả tiền |

Chỉ lưu và công bố dữ kiện cần thiết cho vai trò được phép. Người mua cần biết hành động và quyền tiền của họ, không cần thấy ngân sách nội bộ chính xác hoặc chi tiết tài khoản khác. Nhân viên hỗ trợ có thể cần dấu vết khác đội tiếp thị; mức truy cập phải được chốt cùng hợp đồng giải thích.

### 10.2. Bảng quyết định rút gọn

| Mã quy tắc | Dữ kiện | Kết quả cần có |
|---|---|---|
| D01 | Chuỗi rỗng hoặc sai định dạng được công bố | Không đánh giá quyền; chỉ rõ lỗi đầu vào cần sửa |
| D02 | Chuỗi được chuẩn hóa và nhận diện | Gắn đúng định danh, chưa tự giữ quyền |
| D03 | Mã riêng không thuộc chủ thể lần mua | Không cấp lợi ích; không tiết lộ chủ quyền người khác |
| D04 | Thiếu đăng nhập/địa chỉ bắt buộc | Giữ trạng thái chờ dữ kiện, không coi giảm là chắc chắn |
| D05 | Có bằng chứng một điều kiện bắt buộc không đạt | Không cam kết mã; hiển thị lý do/hành động phù hợp |
| D06 | Điều kiện đạt nhưng không còn suất/quỹ | Phân biệt thất bại tài nguyên với mã sai; không thu tổng cũ |
| D07 | Cùng ý định và cùng nội dung đã có D1 | Trả D1 hoặc trạng thái của cùng việc, không xét như nhận mới |
| D08 | Cùng ý định nhưng nội dung khác | Xử lý xung đột, không âm thầm sửa cam kết |
| D09 | Đủ điều kiện và giữ được mọi quyền bắt buộc | Nhận đúng bộ tiền đã xác nhận, liên kết đơn và hạn quyền |
| D10 | Tiền thành công trong hạn của đơn đã nhận | Chuyển giữ sang dùng đúng một lần |
| D11 | Đơn đã kết thúc rồi tiền thật tới | Ghi tiền và đối soát, không tự phục hồi đơn hoặc suất |
| D12 | Trả một phần của đơn đã dùng | Dùng lịch sử và chính sách sau mua; không tự cấp lại mã |

```mermaid
flowchart TD
    A["Khách gửi mã và ngữ cảnh mua"] --> B{"Đầu vào được tiếp nhận?"}
    B -- "Không" --> C["Báo lỗi nhập hoặc yêu cầu đúng điểm nhập"]
    B -- "Có" --> D{"Cùng ý định đã có kết quả?"}
    D -- "Có, cùng nội dung" --> E["Trả kết quả hoặc trạng thái của cùng việc"]
    D -- "Có, khác nội dung" --> F["Báo xung đột, không sửa cam kết"]
    D -- "Chưa có" --> G["Nhận diện mã và phiên bản chương trình"]
    G --> H{"Đủ dữ kiện có thẩm quyền?"}
    H -- "Chưa" --> I["Chờ dữ kiện, chưa hứa giảm chắc chắn"]
    H -- "Đủ" --> J{"Đúng người, giỏ và điều kiện?"}
    J -- "Không" --> K["Giải thích kết quả theo đúng phạm vi"]
    J -- "Có" --> L["Lập bản tính và nhận xác nhận của khách"]
    L --> M{"Tại điểm nhận còn đủ hàng và quyền?"}
    M -- "Không" --> K
    M -- "Có" --> N["Nhận đơn và giữ quyền trong hạn"]
    N --> O["Theo dõi tiền, kết thúc giữ và quyền hoàn lịch sử"]
```

Sơ đồ không coi việc vẽ mũi tên là bảo đảm mọi bước đã xong. Mỗi điểm quyết định cần có đầu vào, trạng thái đang xử lý và bằng chứng kết quả. Kiểm tra lại ở điểm nhận là cần thiết khi bản tính và xác nhận của khách cách nhau một khoảng hoặc tài nguyên có thể bị người khác giữ.

## 11. Tiêu chí nghiệm thu có thể quan sát

1. **Nhận chuỗi không cấp tiền:** Cho khách chưa đăng nhập nhập MOC100 đúng định dạng. Khi cửa hàng nhận đầu vào, không tạo đơn, giữ suất, giữ hàng hoặc ghi khoản giảm như cam kết; yêu cầu dữ kiện còn thiếu rõ ràng.
2. **Chuẩn hóa đúng giới hạn:** Cho chính sách chỉ bỏ khoảng trắng ngoài và không phân biệt hoa-thường. Khi gửi ` moc100 ` thì nhận diện MOC100; khi tự ý đổi ký tự bên trong thì không được coi là cùng mã nếu không có quy tắc đó.
3. **Bảo vệ mã riêng:** Cho mã cấp tài khoản A nhưng người mua là B. Khi B biết chuỗi và nhập, không nhận quyền của A và không được biết thông tin cá nhân của A qua thông báo.
4. **Chưa biết khác không đạt:** Cho mã phụ thuộc vùng mà địa chỉ chưa đủ. Khi đánh giá, kết quả là chờ dữ kiện, khác với địa chỉ đã xác minh ngoài vùng; cả hai đều không cam kết giảm chắc chắn.
5. **Cơ sở đúng tập hàng:** Cho G1 của mục 7. Khi xét ngưỡng, dùng 1.000.000đ của A+B, không dùng 1.200.000đ gồm C hoặc 1.230.000đ gồm phí.
6. **Phân bổ đúng dòng:** Cho G1 đủ quyền. Khi xác nhận mã, giảm A 60.000đ, B 40.000đ, C 0đ; tiền hàng 1.100.000đ và tổng có phí 1.130.000đ.
7. **Bớt hàng trước nhận:** Cho G1 chưa thành đơn, bớt một A. Khi tính lại, cơ sở 700.000đ không đạt, tổng mới 930.000đ; không giữ mã chỉ vì tổng có C/phí vượt 900.000đ.
8. **Đổi ngữ cảnh bắt buộc:** Cho giỏ từng đủ mã, sau đó đổi từ vùng N sang vùng không áp dụng. Khi chốt từ màn hình cũ, không dùng kết quả vùng N; tiền và quyền thay đổi phải được trình bày/xác nhận phù hợp.
9. **Mã kết hợp bị loại:** Cho khách đang giữ một mã khác không được kết hợp P100. Khi nhập MOC100, phân biệt xung đột kế hoạch với mã sai và không tự dùng cả hai.
10. **Suất cuối:** Cho hai khách cùng đủ điều kiện, còn một suất và hàng theo ca độc lập mục 8.1. Khi hai yêu cầu tranh quyền, chỉ tối đa một cam kết thành công; yêu cầu thua không bị thu tổng cũ và không giữ tài nguyên treo.
11. **Giới hạn khách qua hai thiết bị:** Cho tài khoản đã giữ P100 ở D1. Khi thiết bị khác tạo ý định mới, không nhận thêm lượt dù D1 chưa chuyển sang đã dùng.
12. **Giỏ cũ qua giờ kết thúc:** Cho khách chỉ có bản xem trước, chưa nhận đơn. Khi điểm phân xử nhận mới từ 10:00 trở đi, không cấp P100 theo hợp đồng thời gian mẫu, dù khách bấm trước đó trên thiết bị.
13. **Bảo lưu đúng quyền cũ:** Cho D1 nhận 09:59, giữ tới 10:09, thanh toán 10:03. Khi có kết quả thành công, quyền chuyển sang dùng một lần và không bị coi là nhận mới sau giờ đóng.
14. **Gửi lại không nhân tác động:** Cho R1 đã tạo D1. Khi gửi lại cùng R1/cùng nội dung sau khi chương trình đóng, trả kết quả của D1; số đơn, lượng giữ, lượt và khoản thu không tăng.
15. **Mã yêu cầu cũ với giỏ mới:** Cho R1 đã dùng cho hai A. Khi gửi R1 với ba A hoặc mã khác, báo xung đột; không sửa D1 hoặc hợp thức hóa phần tăng bằng quyền cũ.
16. **Tiền đến sau chấm dứt:** Cho đơn đã hết quyền hợp lệ và kết thúc. Khi tiền thật đến muộn, ghi nhận tiền và nghĩa vụ xử lý; không tự hồi sinh đơn, giữ hàng hoặc lấy lại suất đã cấp cho người khác.
17. **Hoàn đúng lịch sử:** Cho D1 đã trả/giao đủ và một A được chấp thuận trả. Khi RF1 thành công, hoàn 270.000đ, giữ 860.000đ; không xét lại ngưỡng hoặc hoàn theo giá mới.
18. **Không cấp lại hoặc hoàn trùng:** Cho RF1 chưa rõ rồi nhận kết quả thành công lặp. Khi xử lý, theo dõi cùng nghĩa vụ, lũy kế hoàn chỉ tăng 270.000đ một lần và không tự cấp lại lượt P100 theo chính sách mẫu.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả với khách hoặc vận hành | Cách sửa đặc tả |
|---|---|---|
| “Nhập thành công” được viết như “đã giữ ưu đãi” | Khách tin có quyền chưa từng được cam kết | Đặt tên trạng thái và bằng chứng của từng bước |
| Ai biết mã đều được dùng | Mã riêng bị chuyển quyền ngoài chính sách | Gắn quyền với đúng tài khoản/vai trò và nguồn xác minh |
| Chưa có địa chỉ bị coi là ngoài vùng | Từ chối sai hoặc ép khách thử nhiều lần | Tách chưa xác định với không đạt và nêu dữ kiện tối thiểu |
| Tổng toàn giỏ quyết định mọi ngưỡng | Hàng bị loại hoặc phí giúp vượt ngưỡng sai | Chỉ ra tập dòng/lượng và lớp tiền góp điều kiện |
| Nhập mã thứ hai là tự cộng thêm giảm | Tổng và tiền hoàn sai do kế hoạch không được phép | Chốt quyền kết hợp, thứ tự và lựa chọn của khách |
| Chỉ đếm lượt đã thanh toán | Một khách hoặc nhiều khách giữ quá số quyền có thật | Tính cả quyền đang giữ, chuyển trạng thái không đếm đôi |
| Mã hết hạn thì hủy cả quyền của đơn đã nhận | Mất cam kết thanh toán vẫn còn hạn | Tách khoảng nhận mới với hạn quyền của từng đơn |
| Chương trình đóng nhưng bản xem trước được coi là ngoại lệ | Cấp ưu đãi sau mốc không có căn cứ | Dùng mốc phân xử có thẩm quyền và bằng chứng quyền cũ |
| Gửi lại thì đánh giá như yêu cầu mới | Từ chối nhầm đơn cũ hoặc nhân đôi giữ/thu | Nối cùng ý định, nội dung và kết quả đã có |
| Giữ mã được nhưng không giữ được hàng, không có lối kết thúc | Suất hoặc tồn bị treo, khách khác bị chặn | Đặc tả kết quả phối hợp và lộ trình giải phóng/đối soát |
| Trả hàng thì tính lại giỏ hiện tại và cộng lượt mã | Hoàn sai thực trả, tự tạo quyền mới ngoài chính sách | Dùng phân bổ lịch sử và quy tắc khôi phục riêng |
| Gửi lệnh hoàn là đã hoàn | Thông báo sai và dễ phát sinh hoàn trùng khi chờ | Tách nghĩa vụ, yêu cầu, tham chiếu và kết quả tiền thực |

## Bài thực hành

Các bài dưới là những bộ dữ kiện độc lập, không cộng dồn lượt, lượng hoặc tiền với D1 ở mục 7. Người học nên ghi kết quả kỳ vọng trước khi mở phần tự đối chiếu.

### Bài 1. Chuỗi được nhận ở giai đoạn nào?

Cửa hàng cho nhập mã trên giỏ ứng dụng dù chưa đăng nhập. Chuẩn hóa chỉ bỏ khoảng trắng đầu/cuối và không phân biệt hoa-thường. Mã công khai APP50 yêu cầu tài khoản thành viên đã xác minh và địa chỉ vùng A; chưa xét ngưỡng tiền trong bài này. Mã riêng LAN50 chỉ thuộc tài khoản Lan. Bấm lưu mã không giữ lượt, quỹ hoặc hàng. Hai mã không được dùng chung. Không có đơn nào trước các câu hỏi.

1. Khách chưa đăng nhập nhập ` app50 ` và chưa có địa chỉ. Có thể xác nhận điều gì, chưa thể xác nhận điều gì?
2. Khách đã xác minh không phải thành viên, địa chỉ thuộc A, nhập APP50. Khác gì câu 1?
3. Tài khoản Minh nhập LAN50. Kết quả và thông tin không được công bố là gì?
4. Khách dán `APP 50` có khoảng trắng giữa chuỗi. Có được tự coi là APP50 không?
5. Khách đang dùng APP50 rồi nhập LAN50 trên cùng giỏ của Lan. Nhóm phân tích phải làm rõ lựa chọn và kết quả tiền thế nào trước khi đổi mã?

<details>
<summary>Tự đối chiếu Bài 1</summary>

1. Có thể tiếp nhận và nhận diện APP50 sau chuẩn hóa. Quyền thành viên và vùng còn chưa xác định; không cam kết giảm hoặc giữ tài nguyên. Nêu đăng nhập/địa chỉ cần bổ sung.
2. Đã có bằng chứng không đạt điều kiện thành viên, không phải chỉ thiếu dữ kiện. Không cấp quyền APP50; địa chỉ đúng vùng không bù cho điều kiện người mua sai.
3. Minh không nhận quyền LAN50. Không tiết lộ thông tin cá nhân hoặc lịch sử của Lan; đưa thông báo công khai và hành động phù hợp, không dùng thông báo để xác nhận chủ quyền của người khác.
4. Không. Chính sách không cho xóa khoảng trắng ở giữa. Chỉ có thể yêu cầu kiểm tra lại, không tự sửa danh tính mã.
5. Phải phân biệt nhập ứng viên với thay mã đang áp dụng. Xác minh Lan có quyền, không kết hợp hai mã, trình bày mã/quyền bị thay cùng tổng mới và lấy xác nhận phù hợp theo chính sách. Chưa đủ dữ liệu giá của hai mã để tự kết luận mã nào lợi hơn hoặc áp một mức giảm cụ thể.

</details>

### Bài 2. Đạt ngưỡng của ai và hoàn theo tiền nào?

Giỏ H gồm hai áo A của S1, 250.000đ/chiếc; một túi B của S1, 300.000đ; một bình C của S2, 200.000đ. Không có giảm dòng, thuế tách thêm hoặc ưu đãi khác. Phí giao cố định 20.000đ. Mã S1-80 chỉ dành cho thành viên đã xác minh trên ứng dụng; khách trong bài đã đủ người/kênh/vùng/thời gian và còn quyền tài nguyên.

Mã yêu cầu hàng S1 từ 800.000đ, không gồm S2 và phí; giảm cố định 80.000đ cho hàng S1, chia theo tỷ trọng tiền hàng. Quyền được giữ khi nhận đơn trả trước, ghi đã dùng khi thu thành công trong hạn. Trả một phần sau giao bảo lưu ưu đãi của phần giữ, không hoàn phí và không cấp lại lượt.

1. Tính cơ sở ngưỡng, khoản giảm từng dòng, thực trả từng dòng và tổng phải trả của H.
2. Nếu bớt một A **trước nhận đơn**, cơ sở và tổng mới là bao nhiêu? Có giữ giảm 80.000đ không?
3. Nếu thay vì bớt A, bỏ C trước nhận, mã có còn đạt và tổng mới bao nhiêu?
4. Trong một nhánh khác, H đã nhận, thu đủ và giao đủ; một A được chấp thuận trả. Nghĩa vụ hoàn bao nhiêu, phần giữ gồm phí còn bao nhiêu?
5. Hệ thống đã lập yêu cầu hoàn của câu 4 nhưng chưa có kết quả tiền. Có được báo đã hoàn và cấp lại mã không?
6. Giải thích vì sao câu 2 và câu 4 không được cùng chạy lại mã trên giỏ còn lại.

<details>
<summary>Tự đối chiếu Bài 2</summary>

1. Hàng S1 là A 500.000đ + B 300.000đ = 800.000đ, đạt đúng dấu bằng. Giảm A 50.000đ, B 30.000đ, C 0đ. Thực trả A 450.000đ, B 270.000đ, C 200.000đ; tiền hàng 920.000đ, cộng phí 20.000đ thành **940.000đ**. Một A có thực trả 225.000đ.
2. Cơ sở mới 250.000 + 300.000 = 550.000đ, không đạt. Không giữ khoản giảm cũ. Tổng mới 250.000 + 300.000 + 200.000 + 20.000 = **770.000đ**, cần xác nhận phù hợp trước nhận.
3. Cơ sở S1 vẫn 800.000đ, mã còn đạt nếu các điều kiện khác không đổi. Tổng mới 800.000 − 80.000 + 20.000 = **740.000đ**.
4. Hoàn một A là **225.000đ**. Phần giữ là một A 225.000đ + B 270.000đ + C 200.000đ + phí 20.000đ = **715.000đ**. Đối chiếu 225.000 + 715.000 = 940.000đ.
5. Chỉ ghi phải hoàn/đang xử lý theo sự thật. Chưa có bằng chứng thành công thì không báo đã hoàn. Chính sách không khôi phục lượt sau trả một phần nên không tự cấp lại mã, kể cả khi hoàn đã xong.
6. Câu 2 là thay một giỏ chưa cam kết, phải xét điều kiện hiện hành và tiền mới. Câu 4 giải quyết quyền của đơn đã thu/giao theo phân bổ và chính sách lịch sử; xét lại như giỏ mới sẽ thu hồi khoản giảm của phần giữ ngoài chính sách và làm sai tiền hoàn.

</details>

### Bài 3. Lượt cuối trước giờ đóng và một yêu cầu bị mất phản hồi

Chương trình LAST60 nhận quyền mới từ 09:00 tới trước 10:00, UTC+07:00. Mã cho thành viên đủ điều kiện mua hàng S1 từ 600.000đ; giảm cố định 60.000đ, không giảm phí. Một khách tối đa một lượt, tính cả giữ đang mở. Tại 09:59 chỉ còn một suất chung và một A; B còn đủ. Mỗi khách K1, K2 đều có giỏ độc lập gồm một A giá 400.000đ và một B giá 200.000đ, phí 20.000đ; mọi điều kiện người/kênh/vùng đã đạt. Không có khoản khác.

Khi nhận đơn trả trước, cửa hàng giữ quyền và hàng trong 5 phút kể từ mốc nhận; thanh toán thành công trong hạn chuyển sang đã dùng. Hợp đồng cho giữ quyền qua giờ chương trình ngừng nhận mới. Giỏ chỉ xem trước không giữ suất. Ca trả một phần bảo lưu ưu đãi, chia giảm theo tỷ trọng A:B, không hoàn phí, không cấp lại lượt.

1. Hai khách cùng xem trước đủ điều kiện có được cùng hứa suất? Khi cùng gửi chốt, những kết quả tổng thể nào phải được bảo vệ?
2. Giả sử R1 của K1 được nhận thành D1 lúc 09:59, nhưng K1 mất phản hồi. K1 gửi lại R1 cùng nội dung lúc 10:01. Phải xử lý ra sao?
3. D1 nhận tiền thành công lúc 10:02. Có vi phạm giờ đóng không? Tổng thu đúng bao nhiêu và lượt được đếm thế nào?
4. Cũng với R1, K1 đổi lượng A thành hai chiếc sau khi D1 đã nhận. Hệ thống được làm gì và không được làm gì?
5. Nhánh độc lập: D1 chưa có tiền, đã chấm dứt hợp lệ lúc hết hạn 10:04, sau đó tiền 580.000đ đến lúc 10:05. Có được tự phục hồi đơn và suất không?
6. Nhánh thành công của câu 3 đã giao đủ, K1 trả A được chấp thuận. Hoàn tiền hàng A bao nhiêu? Nếu kết quả hoàn đến hai lần thì thay đổi gì?

<details>
<summary>Tự đối chiếu Bài 3</summary>

1. Không. Xem trước chỉ chứng minh điều kiện trên ảnh dữ kiện. Tối đa một cam kết được nhận cả một A và suất. Bên thua không được thu theo tổng cũ, không có đơn thành công vượt tồn/lượt và không giữ tài nguyên vô thời hạn. Một phương án mua khác, nếu có, phải được đánh giá và xác nhận riêng.
2. Nối tới D1 và trả kết quả/trạng thái của cùng R1. Không xét như đơn mới sau 10:00, không thêm lượt hoặc giữ hàng/thu trùng.
3. Không vi phạm vì D1 có quyền cũ tới 10:04. Tiền hàng 600.000 − 60.000 = 540.000đ, cộng phí 20.000đ nên thu **560.000đ**. Chuyển một quyền đang giữ sang một lượt đã dùng, không cộng thành hai. Số tiền 580.000đ ở câu 5 là tiền thật khác tổng đúng, phải ghi nhận/đối soát theo nhánh riêng chứ không sửa tổng D1 để khớp.
4. Nhận diện xung đột nội dung với R1. Không tự tăng lượng trong D1 hoặc dùng quyền cũ cho một chiếc tăng thêm; phải có quy trình thay đổi/ý định mới hợp lệ nếu khách muốn mua khác.
5. Không. Ghi nhận đúng khoản tiền thật 580.000đ, đối chiếu với đơn đã chấm dứt và xử lý nghĩa vụ hoàn/ngoại lệ theo quy trình. Không dùng tiền đến muộn để giành lại A hoặc suất đã có thể cấp cho người khác; không giả định chỉ cần hoàn chênh 20.000đ khi đơn không còn quyền thực hiện.
6. Giảm phân bổ A 40.000đ, B 20.000đ; thực trả A **360.000đ**, B 180.000đ. Hoàn A 360.000đ, giữ B và phí 200.000đ; tổng 560.000đ. Kết quả lặp vẫn cùng một nghĩa vụ, không tăng hoàn lũy kế hoặc cấp lại lượt.

</details>

### Bài 4. Thiết kế tiếp nhận và sử dụng khi hai mã cho cùng tổng

Giỏ J độc lập gồm A của S1: hai chiếc, 280.000đ/chiếc; B của S1: một chiếc, 240.000đ; C của S2: một chiếc, 300.000đ. Không giảm dòng hoặc thuế tách thêm; phí giao cố định 20.000đ không giảm/không hoàn. Mã cá nhân K-80 thuộc tài khoản K, không chuyển nhượng, một lượt tính cả giữ đang mở. Mã công khai WEB80 có quyền riêng; hai mã không cộng dồn. Cả hai cùng yêu cầu hàng S1 từ 800.000đ, giảm 80.000đ vào A+B theo tỷ trọng; C không góp hoặc nhận giảm. Mọi giá trị chia đều nguyên đồng. Trả một phần sau giao bảo lưu giảm của phần giữ, không tự cấp lại lượt. Chuẩn hóa chỉ bỏ khoảng trắng ngoài và không phân biệt chữ hoa-thường, không xóa gạch nối.

Ứng dụng cho lưu chuỗi trước đăng nhập mà chưa giữ lượt. Khi tài khoản K đã xác minh, giỏ V7/địa chỉ vùng được phép đang đủ mọi điều kiện và tài nguyên; khách chủ động chọn K-80. V8 là phiên bản đổi tài khoản từ K sang L trước nhận đơn, cùng các dòng và phí; L có thể dùng WEB80 nhưng không sở hữu K-80. Không có quyền giữ nào cho V7/V8. Các câu 4–5 là nhánh độc lập của K còn V7 và được nhận thành đơn DJ, đã thu/giao đủ, không tiếp nối việc đổi sang L. Câu 6 là nhánh trước nhận riêng, chưa có DJ.

1. Khách chưa đăng nhập nhập “ k-80 ”; hệ thống được xác nhận gì? Có được tự biến “K80” thành K-80 không?
2. Tính cơ sở ngưỡng, giảm/thực trả từng dòng và tổng của V7 khi K dùng K-80. Vì WEB80 có thể cho cùng tổng, có được tự thay mã K đã chọn không?
3. Phản hồi quyền của V7 tới sau khi màn hình đã chuyển V8/L. Thiết kế trạng thái mã, tiền và bước tiếp theo; thông tin nào về K không được lộ cho L?
4. DJ đã được nhận bằng ý định RJ và K-80. Khi RJ cùng nội dung được gửi lại hoặc RJ bị đổi sang WEB80, phải trả hai loại kết quả nào?
5. Một A của DJ được chấp thuận trả. Tính nghĩa vụ tiền hàng và phần giữ gồm phí; khi yêu cầu hoàn chưa rõ kết quả, có được phát một nghĩa vụ mới hoặc cấp lại K-80 không?
6. Ở nhánh trước nhận riêng, K bớt một A nhưng giữ B+C. Tính ngưỡng và tổng mới; giải thích vì sao không dùng số tiền hoàn ở câu 5 để suy tổng của giỏ mới.

<details>
<summary>Tự đối chiếu Bài 4</summary>

1. Có thể tiếp nhận, chuẩn hóa thành K-80 và lưu ứng viên theo chính sách, chưa xác minh sở hữu hay cam kết giảm/giữ. Không tự thêm gạch nối vào K80 vì chính sách không cho sửa ký tự bên trong; hai chuỗi chưa được chứng minh cùng danh tính.
2. Cơ sở S1 là 560.000 + 240.000 = 800.000đ, đạt đúng ngưỡng. Tỷ trọng 70%/30% nên giảm A 56.000đ, B 24.000đ, C 0đ; thực trả A 504.000đ, B 216.000đ, C 300.000đ, phí 20.000đ; tổng **1.040.000đ**. Một A là 252.000đ. Không tự thay K-80 bằng WEB80 chỉ vì bằng tổng: danh tính/quyền một lượt bị tiêu dùng khác nhau và khách đã chọn; phải theo chính sách thay mã và xác nhận phù hợp.
3. Không để kết quả V7 xác nhận quyền K-80 cho L/V8. K-80 không đủ quyền cho người mua L; đưa thông báo công khai không tiết lộ danh tính, lịch sử dùng hoặc số quyền còn của K. Có thể trình bày WEB80 như phương án riêng, xác minh cho V8 và lấy lựa chọn/xác nhận phù hợp trước nhận. V8 chưa có phương án mã được xác nhận thì không được thu tổng có mã. Nếu chọn mua không mã, tổng của cùng hàng/phí là 1.120.000đ, phải thể hiện đúng trạng thái đó thay vì âm thầm thu.
4. Cùng RJ/cùng nội dung trả DJ hoặc trạng thái hiện tại, không thêm đơn, giữ, lượt hay thu. RJ với WEB80 là khác nội dung đã được nhận: báo xung đột, không sửa ưu đãi lịch sử của DJ; đổi thực sự phải theo quy trình riêng có căn cứ, không tái dùng kết quả cũ cho lựa chọn mới.
5. Nghĩa vụ hoàn một A là **252.000đ**; phần giữ một A 252.000đ + B 216.000đ + C 300.000đ + phí 20.000đ = **788.000đ**. Tổng 252.000 + 788.000 = 1.040.000đ. Khi chưa rõ kết quả, giữ cùng nghĩa vụ/tham chiếu để đối soát, không giả định thất bại rồi hoàn mới; không cấp lại K-80 theo chính sách đã nêu.
6. S1 còn 280.000 + 240.000 = 520.000đ, không đạt ngưỡng, giảm bằng 0. Tổng mới 280.000 + 240.000 + 300.000 + 20.000 = **840.000đ**, cần xác nhận phù hợp. Câu 5 bảo toàn ưu đãi lịch sử của DJ nên phần giữ 788.000đ; câu 6 chưa có cam kết nên tính lại quyền theo giỏ mới. Hai khoản chênh không phải lỗi cộng và không được bù qua lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhận diện được một mã khác với được hưởng mã ở giỏ hiện tại?
2. Thiếu địa chỉ khác với địa chỉ ngoài vùng ở bằng chứng và hành động tiếp theo thế nào?
3. Vì sao giữ mã tại nhận đơn phải tính cả quyền đang giữ trên thiết bị khác?
4. Tại sao chương trình đóng không tự biến một lần thanh toán trong hạn của đơn đã nhận thành nhận quyền mới?
5. Hai bộ tiền bằng tổng có chứng minh được thay mã mà không cần xét lại quyền không?
6. Hoàn một phần và trả lại lượt dùng mã có phải cùng một quyết định không? Khi kết quả hoàn chưa rõ thì cần giữ gì?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra</summary>

1. Nhận diện gắn chuỗi với định danh/chương trình; quyền hưởng còn phụ thuộc chủ thể, phạm vi hàng, thời gian và các điều kiện khác. Ngay cả đủ điều kiện xem trước vẫn chưa chứng minh giữ được hàng, quỹ hoặc lượt tại cam kết.
2. Thiếu địa chỉ là chưa đủ căn cứ, cần dữ kiện vùng tối thiểu hoặc chờ nguồn xác minh; ngoài vùng là có bằng chứng không đạt, có thể đề nghị lựa chọn hợp lệ khác. Không chuyển cả hai thành cùng lời từ chối hoặc hứa giảm chắc chắn.
3. Một quyền một-lượt có thể đang bận cho đơn chưa trả tiền. Bỏ qua quyền đang giữ khiến hai ý định mới cùng nhận một lượt; còn việc chỉ nhập mã chưa giữ thì không được khóa oan thiết bị khác.
4. Quyền của đơn có hạn riêng và bằng chứng đã được cấp trước mốc đóng theo hợp đồng. Thanh toán đúng hạn chỉ chuyển quyền cũ sang đã dùng; giỏ chỉ xem trước không có quyền đó và không được dùng cùng ngoại lệ.
5. Không. Mã có thể thuộc chủ thể, hạn dùng và nguồn tài nguyên khác nhau; phân bổ xuống dòng hoặc quyền sau mua cũng có thể khác. Cần so bộ tiền lẫn danh tính/quyền đã xác nhận, không chỉ tổng cuối.
6. Không. Hoàn dựa trên dòng/lượng và thực trả lịch sử; cấp lại lượt là chính sách tài nguyên riêng. Khi hoàn chưa rõ, theo dõi cùng nghĩa vụ, tham chiếu và phần quyền tiền đang xử lý để không phát sinh hoàn trùng hoặc thông báo đã hoàn trước bằng chứng.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt được tiếp nhận, nhận diện, xem trước, giữ quyền và đã dùng bằng tên trạng thái cùng bằng chứng quan sát được.
- [ ] Kiểm thử chuỗi rỗng, hoa-thường, khoảng trắng ngoài và ký tự giữa theo đúng chính sách chuẩn hóa, không tự đổi danh tính mã.
- [ ] Xác minh đúng người mua/chủ quyền mã; thông báo công khai không lộ danh tính hoặc lịch sử của tài khoản khác.
- [ ] Tách không đạt, chưa xác định và chưa đánh giá; có hành động bổ sung dữ kiện chứ không tự hứa hoặc từ chối chắc chắn.
- [ ] Cơ sở ngưỡng, tập hưởng, phân bổ và khoản phí khớp cùng dòng/lượng/nhà bán; có ca đạt đúng ngưỡng và hàng bị loại vẫn làm tổng toàn giỏ cao.
- [ ] Thay mã chủ động, tài khoản, địa chỉ hoặc biến thể được đánh giá cho phiên bản mới; phản hồi cũ không ghi đè tiền và quyền hiện hành.
- [ ] Tranh suất cuối và chiếc cuối chỉ có tối đa số cam kết được phép; thất bại không thu tổng cũ hoặc để quyền giữ dở vô hạn.
- [ ] Giới hạn khách tính cả giữ đang mở; chuyển giữ sang dùng đúng một lần và không nhân quyền giữa các thiết bị.
- [ ] Kiểm thử mốc đóng nhận mới riêng với hạn giữ quyền cũ; tiền trong hạn không bị coi như giỏ mới, tiền sau chấm dứt không tự hồi sinh đơn.
- [ ] Cùng ý định/cùng nội dung nhận cùng kết quả hoặc trạng thái; mã yêu cầu cũ với nội dung mới báo xung đột thay vì sửa cam kết.
- [ ] Hoàn từng phần bám phân bổ lịch sử, lượng trả và hoàn lũy kế; khoản đang xử lý có tham chiếu, kết quả lặp không tạo thêm nghĩa vụ hoặc tiền.
- [ ] Quy tắc giải phóng giữ, khôi phục lượt đã dùng và đưa hàng về bán được tách riêng; kiểm chứng thông báo chỉ nói kết quả tiền đã có.

## Kết luận

Kết quả bàn giao của bài học phải nối được ba câu: **vì sao chuỗi được tiếp nhận, vì sao lần mua được quyền hưởng, và bằng chứng nào đã biến quyền đó thành cam kết**. Khi các câu này tách rõ, giao diện không cần hứa quá sớm, cuộc đua suất cuối không làm vượt quyền và tiền của từng phần đơn vẫn giải thích được sau nhiều lần gửi lại hoặc trả hàng.

## Tài liệu tham khảo

Các nguồn sau cung cấp khái niệm và hành vi của từng nền tảng để đối chiếu; hợp đồng Mộc, thời hạn giữ và quy tắc bảo lưu/khôi phục trong bài là giả định phân tích, không phải mặc định áp dụng chung.

1. [Shopify Storefront API — CartDiscountCode](https://shopify.dev/docs/api/storefront/latest/objects/CartDiscountCode): Tra cứu sự khác nhau giữa chuỗi mã và tính áp dụng với nội dung giỏ hiện tại.
2. [Shopify Help Center — Discount codes FAQ](https://help.shopify.com/en/manual/discounts/discounts-faq): Đối chiếu giới hạn tổng/mỗi khách, thời hạn và việc giữ lượt trong quá trình thanh toán chưa hoàn tất.
3. [Shopify Help Center — Combining discounts](https://help.shopify.com/en/manual/discounts/discount-combinations): Tra cứu quyền kết hợp và phản hồi khi nhiều mã không được cùng áp dụng, thay vì coi mọi xung đột là chuỗi sai.
4. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds): Đối chiếu hoàn một phần, giới hạn tổng hoàn và trạng thái xử lý tiền; không suy gửi yêu cầu đã là hoàn thành.
