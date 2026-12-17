# Quản lý thời gian, ngân sách và giới hạn số lượt hưởng ưu đãi

> **Trọng tâm:** Đặc tả cửa sổ tạo quyền, từng quỹ tài trợ và giới hạn lượt của đúng giao dịch, kể cả khi nhiều người cùng tranh phần cuối. **Nguyên tắc cốt lõi:** Chỉ cam kết khi mọi giới hạn bắt buộc cùng đủ; chuyển giữ sang dùng không trừ kép, còn hoàn tiền khách và khôi phục tài nguyên chương trình là hai quyết định riêng.

## Mục tiêu học tập

- Phân biệt giờ công bố, cửa sổ nhận quyền mới, hạn quyền từng đơn và thời điểm có bằng chứng thanh toán.
- Tính khả dụng từ ngân sách hoặc lượt đã duyệt, đã dùng, đang giữ và khoản chờ cần bảo vệ ở đúng phạm vi.
- Thiết kế chuyển trạng thái quyền gắn với dòng, lượng, nguồn tài trợ và mã yêu cầu mà không nhân đôi cam kết.
- Kiểm chứng ca tranh suất cuối, biên thời gian, hủy trước hưởng và kết quả tiền đến muộn.
- Đối chiếu hoàn từng phần với phân bổ lịch sử, rồi xác định riêng khoản quỹ hoặc lượt được phép khôi phục.

Một chương trình “giảm 10%, tối đa 100.000đ, dành cho 10 đơn đầu tiên” không kết thúc ở công thức tính giảm. Hai khách có thể cùng nhìn thấy lượt cuối, cùng được báo giảm và cùng gửi yêu cầu đặt hàng trước khi đồng hồ trên màn hình chạm giờ kết thúc. Một khoản thanh toán có thể đến sau hạn giữ quyền; một đơn đã được giảm có thể chỉ trả lại một chiếc. Nếu chỉ lưu ngày bắt đầu, ngày kết thúc và một bộ đếm, cửa hàng chưa kiểm soát được lời hứa đã đưa cho khách, ngân sách còn được phép cam kết và số tiền của phần đơn được hoàn.

Bài học tập trung vào ba loại giới hạn gắn với giao dịch thương mại điện tử: **khi nào một quyền ưu đãi được tạo hoặc tiếp tục thực hiện, bao nhiêu ngân sách còn được phép cam kết, và ai được dùng bao nhiêu lượt**. Các con số, lịch và chính sách dưới đây là dữ liệu giả định để học và nghiệm thu, không phải quy định mặc định của một nền tảng hay quy định pháp luật hiện hành.

## 1. Ba giới hạn phải được phân xử trên cùng một lần mua

### 1.1. Còn thời gian không có nghĩa còn quyền lợi

Cửa hàng mở chương trình trong một giờ. Tại phút thứ mười, thời gian vẫn còn nhưng ngân sách có thể đã được giữ hết cho các đơn chờ trả tiền. Ngược lại, chương trình có thể còn ngân sách khi đã qua giờ nhận quyền mới. Một khách cũng có thể không được tham gia nữa vì đã dùng hết lượt cá nhân, dù toàn chương trình vẫn đang mở.

Một lần áp dụng chỉ hợp lệ khi đồng thời có đủ:

- Đúng chương trình và phiên bản chính sách cho người mua, dòng hàng, kênh và điều kiện giao dịch đang xét.
- Sự kiện tạo quyền xảy ra trong cửa sổ được phép, hoặc có một quyền cũ còn hiệu lực được chính sách cho tiếp tục.
- Mức giảm hoặc quyền lợi dự kiến nằm trong ngân sách còn có thể cam kết.
- Các giới hạn lượt toàn chương trình, theo đợt, theo khách và theo mã đều còn đủ.
- Hàng hóa, quà tặng hoặc khả năng giao cần thiết cũng đáp ứng được tại điểm tạo cam kết.

Điều kiện thời gian, ngân sách và số lượt không thay thế nhau. Tăng ngân sách không tự tăng số lượt; thêm lượt không kéo dài thời gian; còn lượt ưu đãi không giữ được chiếc hàng cuối nếu tồn đã hết.

### 1.2. Tách ba câu hỏi trước khi đặt tên trạng thái

| Câu hỏi | Đối tượng phải trả lời | Ví dụ kết luận |
|---|---|---|
| Cửa hàng có nhận quyền mới không? | Chương trình hoặc một cửa sổ của chương trình | Đang nhận, đã hết giờ nhận, tạm dừng nhận mới |
| Giao dịch cụ thể còn được dùng quyền đã giữ không? | Quyền ưu đãi gắn với đơn, khách và phiên bản giỏ | Còn hạn đến 10:09:59; đã hết hạn; đã chuyển sang hưởng chính thức |
| Khoản tiền và hàng của giao dịch đã đi đến đâu? | Dòng đơn, khoản thu, khoản hoàn và việc giao | Đã thu 920.000đ; giao đủ; đang hoàn một chiếc |

Không dùng trạng thái “chương trình kết thúc” để tự hủy mọi đơn đã nhận trước đó. Cũng không dùng trạng thái “thanh toán đang xử lý” để kéo dài quyền giữ mã vô hạn. Mỗi kết luận cần căn cứ và điểm chuyển riêng.

## 2. Thiết kế hợp đồng thời gian thay vì chỉ nhập hai ngày

### 2.1. Chọn sự kiện mà cửa sổ đang kiểm soát

Một chương trình có thể công bố từ ngày hôm trước, nhận lượt mới từ 09:00, ngừng nhận lúc 10:00 và cho những đơn đã được nhận trả tiền đến hạn riêng. Những mốc này khác nhau.

| Mốc | Ý nghĩa cần đặc tả | Điều không được suy diễn |
|---|---|---|
| Công bố | Khách bắt đầu nhìn thấy nội dung chương trình | Đã được quyền áp dụng ngay |
| Bắt đầu nhận quyền mới | Sự kiện đủ điều kiện sớm nhất | Mọi yêu cầu đã mở trang trước đó đều có quyền |
| Kết thúc nhận quyền mới | Sau mốc này không nhận lượt mới | Quyền đã được nhận hợp lệ đều mất ngay |
| Kết thúc giữ quyền của từng đơn | Hạn hoàn thành một điều kiện đang chờ | Cứ tải lại trang là gia hạn |
| Hạn ghi nhận kết quả | Cách xử lý kết quả tới muộn và việc đối soát | Callback đến trễ luôn đồng nghĩa khách trả tiền trễ |
| Kết thúc xử lý sau mua | Hoàn tất các nghĩa vụ còn mở của đơn cũ | Đóng chiến dịch thì không cần xử lý hoàn nữa |

Nếu chương trình thực sự yêu cầu **thu tiền thành công trong thời gian mở bán**, phải nói rõ đó là điều kiện tạo hoặc hoàn tất quyền. Không đổi ngầm từ “đơn được nhận trong giờ” thành “tiền phải về trong giờ” sau khi khách đã xác nhận.

### 2.2. Quy định múi giờ, dấu bằng và nguồn thời gian

Với cửa sổ mẫu `[09:00:00, 10:00:00)` theo `Asia/Ho_Chi_Minh`:

- Sự kiện tạo quyền tại 09:00:00 thuộc chương trình.
- Sự kiện tại 09:59:59 còn thuộc chương trình nếu các điều kiện khác đạt.
- Sự kiện đúng 10:00:00 không tạo quyền mới.
- Đồng hồ đếm ngược trên điện thoại chỉ để trình bày; quyết định dùng thời điểm có thẩm quyền của sự kiện nghiệp vụ.

Cần chốt độ chính xác dùng để so sánh. Một bài kiểm thử không thể chỉ ghi “lúc 10 giờ” khi hệ thống phân xử đến mili giây. Nếu có nhiều vùng giờ hoặc cửa sổ theo ngày địa phương, phải xác định ngày và múi giờ của **bucket giới hạn** được chọn, không dựa vào máy khách tự khai.

Tách thời điểm phát sinh được nguồn thanh toán xác nhận khỏi thời điểm cửa hàng nhận thông báo. Nếu chính sách dùng thời điểm trả tiền thực, nhóm kiểm thử phải có bằng chứng về thời điểm đó. Nếu bằng chứng chưa đủ tin cậy, kết quả là chờ đối soát, không tự coi khách đúng hạn hay cố tình trễ hạn.

### 2.3. Thời hạn quyền cũ là một điều khoản độc lập

Ví dụ: quyền được chấp nhận trước 10:00 có hạn thanh toán 10 phút tính từ lúc nhận đơn. Chương trình ngừng nhận quyền mới lúc 10:00 nhưng một đơn được nhận lúc 09:59:59 vẫn có quyền trả đến trước 10:09:59, nếu chính sách dùng khoảng nửa mở và không có điều kiện hủy khác.

Quyền này phải gắn với:

- Đúng khách, đơn hoặc ý định mua và các dòng/lượng đã được chấp nhận.
- Phiên bản chính sách, giá, ưu đãi và phân bổ tiền đã dùng.
- Thời điểm nhận, hạn hết hiệu lực và điều kiện hoàn tất.
- Các lượng đang chiếm ngân sách, lượt và tài nguyên liên quan.

Tăng số lượng, đổi nhà bán hoặc thay mã không được tự hưởng hạn của quyền cũ. Cửa hàng cần quy tắc sửa giao dịch: phần nào được bảo lưu, phần nào phải đánh giá lại và khi nào cần khách xác nhận tổng mới. Không có chính sách bảo lưu thì không tự bịa quyền giữ cho một giỏ chỉ mới được xem trước.

## 3. Xác định ngân sách đang giới hạn thứ gì

### 3.1. Mỗi ngân sách cần đơn vị, phạm vi và khoản chịu trách nhiệm

Một ưu đãi giảm tiền hàng có thể dùng ngân sách bằng VND. Một quà tặng có thể bị giới hạn theo số chiếc, đồng thời có ngân sách tài trợ theo giá vốn quy ước. Một mã miễn phí giao có thể giới hạn phần phí được cửa hàng tài trợ, không phải toàn bộ phí vận chuyển của đơn.

Không cộng các đại lượng khác đơn vị vào một ô “ngân sách còn lại”. Nếu có hai giới hạn, ghi thành hai điều kiện phải cùng đạt.

| Thành phần | Câu hỏi cần chốt | Ví dụ giả định |
|---|---|---|
| Đồng tiền | Giới hạn bằng đồng nào? Có được quy đổi không? | Ngân sách chỉ bằng VND; không quy đổi từ giá hiển thị USD |
| Phạm vi | Toàn chiến dịch, ngày, kênh, nhà bán hay nguồn tài trợ? | Một quỹ chung cho toàn chiến dịch và quỹ con theo nhà bán |
| Khoản được ghi vào quỹ | Mức giảm thực tế, trần giảm hay chi phí tài trợ? | Ghi mức giảm tiền hàng thực sự được cam kết |
| Thành phần loại trừ | Thuế, phí giao, số dư dùng trả có thuộc quỹ không? | Phí giao và thẻ quà tặng dùng thanh toán không làm giảm quỹ tiền hàng |
| Điểm giữ và điểm ghi dùng | Khi nhận đơn hay khi thu tiền? | Nhận đơn giữ quỹ; thu tiền hợp lệ chuyển sang đã dùng |
| Chính sách hoàn quỹ | Hủy, trả hàng, bù tiền có khôi phục không? | Hủy trước hưởng giải phóng; sau hưởng không tự khôi phục |

Ở chương trình có nhiều nhà tài trợ, tổng ưu đãi khách nhận không nhất thiết bằng khoản ghi vào một quỹ. Chẳng hạn khách được giảm 100.000đ, cửa hàng chịu 60.000đ và nhà bán chịu 40.000đ. Khi đó phải đối chiếu được cả tổng lợi ích lẫn từng nguồn chịu trách nhiệm, không ghi 100.000đ vào cả hai quỹ.

### 3.2. Tách đã dùng, đang giữ và khả dụng

Với cùng một phạm vi và đơn vị tiền, mô hình đơn giản là:

```text
Ngân sách khả dụng cho quyền mới
= Ngân sách được phê duyệt
- Ngân sách đã ghi dùng
- Ngân sách đang giữ hợp lệ
- Ngân sách đang chờ phân xử mà chính sách vẫn phải bảo vệ
```

Trong ví dụ không có khoản chờ phân xử riêng:

```text
1.000.000đ được duyệt - 800.000đ đã dùng - 80.000đ đang giữ
= 120.000đ còn có thể cam kết
```

Một yêu cầu giảm 100.000đ có thể được giữ. Sau đó quỹ còn 20.000đ, dù tiền của đơn mới chưa được thu. Nếu chỉ trừ khi thanh toán thành công, nhiều đơn chờ trả tiền có thể cùng được hứa vượt quỹ.

Khi quyền giữ chuyển thành đã dùng, phải là **chuyển khoản chiếm dụng**, không phải trừ thêm lần nữa. Giữ 100.000đ rồi ghi dùng 100.000đ không làm quỹ giảm tổng cộng 200.000đ.

### 3.3. Mức giữ phải đủ bảo vệ lời hứa nhưng không giả làm chi phí cuối

Nếu giỏ đã đủ dữ kiện, giữ đúng mức giảm được cam kết. Nếu số tiền còn phụ thuộc lượng cân, tỷ giá hoặc phí chưa biết, có ba hướng chính sách khả thi:

1. Chưa tạo quyền giảm cuối cho tới khi đủ dữ kiện; trình bày rõ đó là xem trước.
2. Giữ một trần được xác định theo hợp đồng, rồi chuyển phần thực tế sang đã dùng và giải phóng phần không cần.
3. Bảo đảm một quyền cố định bằng một khoản giữ xác định, nhưng yêu cầu xác nhận mới nếu giao dịch thay đổi ngoài phạm vi đó.

Không chọn cách giữ một số thấp tùy ý rồi tự giảm lợi ích đã hứa khi tiền thật lớn hơn. Ngược lại, giữ trần 100.000đ cho mọi đơn dù mức thực tế chỉ 20.000đ có thể làm chương trình trông như hết quỹ sớm; nếu chọn cách này, phải xem đó là một chính sách bảo vệ có chủ ý và có thời hạn, không gọi 100.000đ là chi phí đã phát sinh.

## 4. Giới hạn lượt phải nêu rõ đơn vị đếm và chủ thể

### 4.1. Một “lượt” có thể là nhiều thứ khác nhau

| Cách đếm | Ví dụ | Ca dễ đếm sai |
|---|---|---|
| Một lần hưởng trên đơn | Một đơn có hai dòng hưởng mã vẫn dùng một lượt | Đếm hai lượt vì có hai dòng giảm |
| Một đơn vị hàng được hưởng | Mỗi khách tối đa hai chiếc giảm giá | Một dòng số lượng ba bị coi là một |
| Một bộ đủ điều kiện | Mua hai A kèm một B được một quyền | Dùng lại cùng chiếc B cho hai bộ |
| Một mã phát riêng | Mã cá nhân chỉ dùng một giao dịch | Gửi lại yêu cầu dùng mã bị coi là lần dùng thứ hai |
| Một khách trong kỳ | Mỗi tài khoản một lượt trong ngày | Mở hai phiên giỏ rồi cùng nhận hai lượt |
| Một chiến dịch | Tối đa 10 giao dịch được hưởng | Đổi ngày hoặc đổi phiên bản vô tình đặt lại tổng |

Phải tách hạn mức **số đơn** khỏi hạn mức **số lượng hàng** và khỏi trần **tiền giảm mỗi đơn**. Một đơn được giảm 100.000đ không nói nó tiêu thụ một hay hai đơn vị quyền nếu chương trình đang đếm chiếc hàng.

### 4.2. Khóa đếm cần ổn định và đủ phạm vi

Một hạn mức cá nhân cần biết “cá nhân” được nhận diện bằng gì trong chương trình: tài khoản đã xác thực, mã khách được phát quyền, hoặc một chủ thể khác đã được chốt. Thiết bị, phiên trình duyệt, email nhập ở ô tự do hoặc tên hiển thị không tự trở thành định danh chắc chắn.

Dùng đúng dữ kiện được phép và cần thiết cho điều kiện đã chọn; không thu thêm thông tin nhạy cảm chỉ để khiến hạn mức có vẻ chắc chắn hơn. Với khách chưa đăng nhập mà chính sách cần xác minh quyền cá nhân, kết quả có thể là cần xác minh trước khi cam kết, không phải tự cho thêm một lượt mới.

Khóa hạn mức nên trả lời được các chiều nghiệp vụ:

```text
Chương trình + kỳ giới hạn + loại giới hạn + chủ thể áp dụng
```

Ví dụ, hạn mức ngày của khách K1 khác với tổng hạn mức suốt chiến dịch. Một đơn gần nửa đêm phải ghi nó đã chiếm bucket nào. Đổi ngày không tự xóa quyền đang giữ ở bucket cũ, và gửi lại cùng yêu cầu không chuyển giao dịch sang bucket mới để được thêm lượt.

### 4.3. Tính cả lượt đang giữ

Trong chương trình tối đa 10 đơn, đã hưởng 8 đơn và đang giữ 1 đơn thì chỉ còn 1 lượt có thể nhận mới. Tương tự, khách được dùng một lượt mà đang có một đơn giữ quyền chưa hết hạn thì không được tạo đơn thứ hai dùng cùng hạn mức.

Công thức cho một giới hạn đơn giản:

```text
Lượt còn có thể nhận
= Trần lượt - Lượt đã dùng - Lượt đang giữ - Lượt chờ phân xử cần bảo vệ
```

Đừng chỉ kiểm một giới hạn. Một yêu cầu có thể qua quỹ chung nhưng hết quỹ con nhà bán, hoặc còn lượt cá nhân nhưng hết lượt chương trình. Kết quả cuối phải chứng minh **tất cả các bucket bắt buộc** còn đủ, không chọn bucket thuận lợi nhất.

## 5. Vòng đời quyền ưu đãi và tác động lên từng giới hạn

Một quyền ưu đãi gắn với một giao dịch, không phải một cờ toàn cục trên tài khoản. Mô hình dưới đây minh họa chính sách nhận đơn trước, giữ quyền trong thời hạn, rồi chuyển sang hưởng khi tiền hợp lệ được xác nhận. Cửa hàng dùng điểm ghi hưởng khác phải đổi rõ bảng sự kiện, không trộn hai mô hình trong cùng bộ ca.

| Sự kiện | Trạng thái quyền | Ngân sách/lượt theo chính sách mẫu | Điều phải giữ đúng |
|---|---|---|---|
| Xem trang hoặc nhập mã | Chỉ có kết quả xem trước | Chưa giữ, chưa dùng | Không hứa chắc lượt cuối |
| Yêu cầu nhận đơn được chấp nhận | Đang giữ cho đơn | Tăng đang giữ đúng một lần | Cùng dòng/lượng, giá, quyền và hạn đã xác nhận |
| Thanh toán hợp lệ trong hạn | Đã hưởng | Chuyển đang giữ sang đã dùng | Không trừ kép; không đổi tổng đơn |
| Yêu cầu bị từ chối trước nhận | Không có quyền | Không thay đổi | Không để giữ quỹ/lượt treo |
| Hủy trước hưởng, tiền được xác định chưa thu | Đã chấm dứt | Giải phóng đúng phần đang giữ một lần | Không phục hồi hàng không được phép bán |
| Hết hạn, kết quả tiền còn chưa rõ | Hết quyền thực hiện, chờ đối soát tiền | Phần rủi ro giữ ở trạng thái chờ theo chính sách | Không hiển thị đã thu/đã hoàn; không giữ vô thời hạn thiếu đầu mối |
| Đã hưởng rồi trả một phần | Quyền cũ được lưu lịch sử | Không tự khôi phục quỹ/lượt trong mẫu | Tính tiền hoàn từ thực trả của lượng trả |
| Mở lại chương trình | Quyết định nhận mới mới | Không tự phục hồi quyền đã hủy | Dùng phiên bản và giới hạn hiện hành cho yêu cầu mới |

Cần quy định ai xử lý các khoản chờ phân xử, bằng chứng nào đóng được việc và thời hạn cập nhật tiếp theo. Không lấy việc “chờ ngân hàng” làm trạng thái vô thời hạn không có chủ sở hữu; cũng không giải phóng mọi quyền rồi tự động nhận lại đơn cũ khi có tiền đến muộn.

### 5.1. Số lượt cam kết, số đơn hưởng và chi phí ròng là ba chỉ tiêu

Một đơn đã hưởng mã rồi trả một chiếc có thể còn là một đơn đã dùng lượt, dù lợi ích kinh tế ròng giảm đi. Cần đặt tên tách biệt:

- Lượt đã được ghi hưởng theo chính sách chương trình.
- Tổng mức giảm đã cam kết hoặc đã ghi dùng vào quỹ.
- Lợi ích ròng còn gắn với phần hàng khách giữ sau trả/hủy được chấp thuận.
- Số tiền đã thực thu và thực hoàn.

Không sửa báo cáo sử dụng lượt chỉ để ép nó bằng số đơn đang còn hàng. Cũng không lấy tổng tiền hoàn làm số tiền khôi phục ngân sách: khoản hoàn bao gồm tiền hàng khách thực trả, không chỉ là phần tài trợ của chương trình.

## 6. Thời gian, quỹ, lượt và tồn phải cùng quyết định một cam kết

### 6.1. Nhìn thấy lượt cuối không có nghĩa giữ được lượt cuối

Hai giỏ có thể cùng hiển thị mã hợp lệ từ dữ liệu mới vài giây trước. Tại điểm nhận đơn, kết quả có thẩm quyền phải phân xử một lần cho toàn bộ ràng buộc cần thiết.

```mermaid
flowchart TD
    A["Nhận ý định mua và phiên bản giỏ"] --> B{"Cùng mã yêu cầu đã có kết quả?"}
    B -->|"Có, cùng nội dung"| C["Trả giao dịch đã có, không tạo thêm quyền"]
    B -->|"Có, khác nội dung"| D["Báo xung đột, yêu cầu xác nhận phù hợp"]
    B -->|"Chưa có"| E["Xác định dòng, khách, chương trình và thời điểm"]
    E --> F{"Đúng điều kiện và cửa sổ tạo quyền?"}
    F -->|"Không hoặc chưa đủ căn cứ"| G["Không tạo cam kết, giải thích đúng nguyên nhân"]
    F -->|"Có"| H["Tính lợi ích và các bucket quỹ, lượt, tồn cần giữ"]
    H --> I{"Đủ đồng thời mọi giới hạn bắt buộc?"}
    I -->|"Không"| G
    I -->|"Có"| J["Chấp nhận một đơn với quyền, phân bổ và hạn đã chốt"]
    J --> K{"Hoàn tất điều kiện trong hạn?"}
    K -->|"Có bằng chứng hợp lệ"| L["Chuyển giữ sang dùng, không trừ kép"]
    K -->|"Không hoặc tiền chưa rõ"| M["Chấm dứt hoặc đối soát theo chính sách, không tự phục hồi"]
    L --> N["Sau mua xử lý đúng dòng, lượng và tiền lịch sử"]
```

Trong sơ đồ, “đủ đồng thời” là một yêu cầu về kết quả nghiệp vụ: không được có hai đơn cùng chiếm một suất cuối hoặc một đơn được nhận mà thiếu một phần quyền bắt buộc. Bài học không mặc định một giải pháp khóa kỹ thuật cụ thể.

### 6.2. Không để thất bại của một ràng buộc làm rơi rớt phần giữ khác

Giả sử hệ thống đã tạm kiểm được ngân sách nhưng chiếc cuối vừa được đơn khác nhận. Nếu chính sách là nhận nguyên giỏ, yêu cầu thất bại không được để lại một lượt mã hay 100.000đ quỹ bị giữ mà không gắn với giao dịch hợp lệ. Nếu cửa hàng cho mua phần còn lại, phải tạo một phương án mới với tổng, ưu đãi và lượng còn mua được để khách xác nhận; không âm thầm bỏ dòng rồi vẫn thu theo tổng cũ.

Khi kết quả thực sự chưa rõ, không giả vờ đã giải phóng thành công. Ghi được phần nào đã tạo cam kết, phần nào đang chờ kết thúc và ai chịu trách nhiệm đối soát. Một phản hồi lỗi trên màn hình không đủ chứng minh không có đơn.

### 6.3. Gửi lại là kiểm tra kết quả cũ, không phải xin quyền lần nữa

Cùng mã yêu cầu và cùng nội dung phải nối về một giao dịch và một tập quyền. Không tăng đang giữ, tăng lượt cá nhân, thu thêm tiền hay gia hạn chỉ vì khách bấm lại. Cùng mã nhưng đổi số lượng hoặc đổi mã ưu đãi là xung đột nội dung, không được dùng danh tính cũ để giữ giá hoặc kéo dài lượt.

Sau thời điểm chương trình đóng, gửi lại yêu cầu đã thành công vẫn có thể trả thông tin đơn cũ. Đây không phải cấp một quyền mới sau giờ. Ngược lại, một yêu cầu chưa từng được nhận không có quyền chỉ vì máy khách ghi nó đã bấm trước khi đồng hồ kết thúc.

## 7. Sản phẩm mẫu: lượt cuối, quỹ giữ và một lần hoàn sau mua

### 7.1. Dữ kiện cố định

Cửa hàng Mộc có chương trình P10 phiên bản V3, ngày mẫu 15/01/2027, múi giờ `Asia/Ho_Chi_Minh`:

- Nhận quyền mới trong `[09:00:00, 10:00:00)` theo thời điểm quyết định nhận đơn.
- Mã giảm 10% tiền hàng sau giảm trực tiếp cho giỏ đủ 900.000đ, tối đa 100.000đ mỗi đơn; trong ca này không có giảm trực tiếp khác.
- A giá 300.000đ/chiếc, B giá 400.000đ/chiếc. Cả hai được góp ngưỡng và nhận giảm. Tiền ghi ở đây là tiền hàng đã đủ cơ sở, không có thuế tách riêng trong bài tính.
- Phí giao 20.000đ, không góp ngưỡng, không nhận phân bổ giảm và không hoàn khi trả một phần sau giao theo giả định mẫu.
- Quỹ 1.000.000đ; đã ghi dùng cho giao dịch khác 800.000đ; đang giữ cho một giao dịch khác 80.000đ. Còn có thể cam kết 120.000đ.
- Trần toàn chương trình 10 đơn; đã dùng 8 lượt; đang giữ 1 lượt cho giao dịch khác. Còn một lượt. Mỗi tài khoản được dùng một lượt suốt chương trình.
- K1 và K2 đều đã xác minh, chưa dùng hoặc giữ lượt cá nhân. Tồn khả dụng A đúng hai chiếc, B đủ. Quyết định nhận yêu cầu nguyên giỏ, không tự nhận bớt.
- Quyền được nhận hợp lệ có hạn hoàn tất thanh toán 10 phút. Tại đúng hạn là hết quyền. Đơn đã trả hợp lệ không bị tác vụ hết hạn chờ thanh toán hủy.
- Hủy trước hưởng khi xác định chưa thu giải phóng giữ một lần. Đã hưởng rồi trả một phần không tự khôi phục quỹ hoặc lượt; bảo lưu ưu đãi của phần hàng còn giữ, không chạy lại ngưỡng.

K1 và K2 đều có giỏ hai A và một B, cùng nhận kết quả xem trước 100.000đ giảm. Kết quả xem trước chưa giữ gì.

### 7.2. Tính tiền và lượng quyền cần giữ

| Thành phần | A, hai chiếc | B, một chiếc | Tổng |
|---|---:|---:|---:|
| Tiền hàng trước mã | 600.000đ | 400.000đ | 1.000.000đ |
| Cơ sở góp ngưỡng | 600.000đ | 400.000đ | 1.000.000đ, đạt 900.000đ |
| Giảm P10 phân bổ theo tỷ trọng | 60.000đ | 40.000đ | 100.000đ |
| Tiền hàng thực trả | 540.000đ | 360.000đ | 900.000đ |
| Phí giao ngoài phân bổ | Không gộp vào dòng hàng | Không gộp vào dòng hàng | 20.000đ |
| Tổng khách xác nhận | | | 920.000đ |

Mức quỹ cần giữ là 100.000đ, không phải 920.000đ, không phải 1.000.000đ tiền hàng và không phải hai lượt vì dòng A có hai chiếc. Giao dịch cần một lượt chương trình, một lượt cá nhân K1 hoặc K2 và hai A cùng một B theo đúng cam kết hàng.

### 7.3. Phân xử và chuyển trạng thái

Giả sử K1 được quyết định chấp nhận trước, tại 09:59:59. Yêu cầu R1 cùng nội dung nhận đơn O1. K2 được phân xử sau, khi lượt cuối và hai A đã thuộc O1.

| Bước | Kết quả cho khách | Bằng chứng và tổng kiểm soát |
|---|---|---|
| Trước nhận | Cả hai chỉ có xem trước | Quỹ dùng 800.000đ, giữ 80.000đ, khả dụng 120.000đ; lượt dùng 8, giữ 1, còn 1 |
| Chấp nhận R1 của K1 | O1 có tổng 920.000đ, quyền P10 V3 và hạn trước 10:09:59 | Quỹ giữ tăng 100.000đ thành 180.000đ; khả dụng 20.000đ. Lượt giữ thành 2; khả dụng 0. K1 giữ 1 lượt |
| Phân xử K2 | Không nhận giỏ nguyên vẹn với cam kết cũ | Không tạo đơn/thu/giữ mới; quỹ và lượt không tăng thêm. Lý do hiển thị theo kết quả còn hiệu lực, không tuyên bố quỹ bằng không khi quỹ còn 20.000đ |
| Nhận lại R1, cùng nội dung | Trả O1 và trạng thái hiện tại | Vẫn một O1; không thêm 100.000đ giữ, không gia hạn, không thêm lượt |
| Đúng 10:00:00 | P10 dừng nhận quyền mới | O1 không mất quyền chỉ vì chương trình đã đóng |
| K1 thanh toán hợp lệ lúc 10:05:00, nhận bằng chứng lúc 10:06:00 | O1 được ghi thu 920.000đ và tiếp tục thực hiện | Quỹ dùng thành 900.000đ, giữ còn 80.000đ; khả dụng vẫn 20.000đ. Lượt dùng thành 9, giữ còn 1; tổng chiếm vẫn 10 |
| Tác vụ xét hết hạn lúc 10:09:59 | Không hủy O1 đã hoàn tất điều kiện | Không giải phóng quỹ/lượt đã chuyển sang dùng; không giải phóng hàng đang thực hiện |

K2 có thể được đề xuất giỏ không mã hoặc chờ hàng khác, nhưng mỗi phương án cần đủ hàng và một tổng mới được xác nhận. Không thể vì P10 hết lượt mà vẫn nhận nguyên giỏ hai A không tồn tại. Không tự đặt hàng thay khách.

### 7.4. Trả một phần sau giao không viết lại quỹ và lượt lịch sử

O1 được thu 920.000đ, giao đủ, chưa hoàn gì. Sau đó khách được chấp thuận trả **một A**. Phân bổ lịch sử của mỗi A là giảm 30.000đ, thực trả 270.000đ. Chính sách mẫu giữ nguyên ưu đãi của hàng còn giữ và không hoàn phí giao.

```text
Nghĩa vụ hoàn tiền hàng của một A = 270.000đ
Tiền hàng giữ lại = 270.000đ của A còn lại + 360.000đ của B = 630.000đ
Phí giao giữ lại = 20.000đ
920.000đ đã thu = 270.000đ hoàn + 650.000đ giữ lại
```

Chỉ khi bên thanh toán xác nhận khoản RF1 thành công mới ghi đã hoàn 270.000đ. Nếu phản hồi RF1 đến hai lần, lũy kế hoàn vẫn là 270.000đ. Trong lúc kết quả chưa rõ, nghĩa vụ RF1 vẫn chiếm đúng quyền hoàn đang chờ, không tạo RF2 độc lập cho cùng chiếc.

Theo chính sách không khôi phục sau hưởng của P10:

- K1 vẫn đã dùng một lượt; chương trình vẫn đã dùng 9 lượt và đang giữ một lượt khác.
- Quỹ đã ghi dùng vẫn 900.000đ; không lấy 270.000đ tiền hoàn để cộng vào quỹ.
- Lợi ích giảm ròng trên phần hàng K1 còn giữ là 70.000đ: 30.000đ của A còn lại và 40.000đ của B. Đây là chỉ tiêu khác với 100.000đ quỹ đã ghi dùng cho O1.
- Chương trình đã đóng vẫn tiếp tục theo dõi nghĩa vụ hoàn của O1; không cần mở lại chiến dịch để hoàn tiền.

### 7.5. Nhánh độc lập: hủy trước hưởng và tiền đến muộn

Nhánh này bắt đầu lại từ lúc R1 được nhận; **không cộng dồn với nhánh O1 đã trả và giao ở trên**. Giả sử O1 chưa được thu, quyền hết hạn và việc hủy được chấp thuận. Sau khi xác định không có khoản thu đang chưa rõ, phần giữ 100.000đ và một lượt của O1 được giải phóng đúng một lần. Trạng thái quỹ trở về dùng 800.000đ, giữ 80.000đ; lượt trở về dùng 8, giữ 1. Tuy vậy chương trình đã qua 10:00 nên không nhận quyền mới chỉ vì còn quỹ và lượt.

Nếu sau hủy xuất hiện khoản thu thực tế 920.000đ của O1, phải ghi nhận tiền thực đến và xử lý một nghĩa vụ hoàn theo nhánh hủy toàn bộ mẫu. Không tự hồi sinh đơn, giữ lại hai A, khôi phục mã hay thu thêm. Nếu trước đó kết quả thanh toán chưa rõ thì khoản giữ rủi ro cần được theo dõi đến kết luận, không được vừa ghi “đã chắc chắn chưa thu” vừa có khoản thu chưa đối soát.

### 7.6. Gói quy tắc đầu-cuối bàn giao cho phát triển và kiểm thử

Các bảng tiền và chuyển trạng thái ở trên là dữ liệu chuẩn. Bảng dưới đây chốt kết quả bắt buộc của cùng hợp đồng P10 V3; nhánh hủy vẫn độc lập với nhánh đã giao.

| Quy tắc | Given — trạng thái đầu vào | When — sự kiện có thẩm quyền | Then — đầu ra và bằng chứng phải có |
|---|---|---|---|
| QG-01 — Tạo quyền | Còn 120.000đ quỹ, một lượt và hai A; K1 còn quyền cá nhân | R1 được nhận tại 09:59:59 | Một O1 tổng 920.000đ, giữ 100.000đ quỹ/một lượt/hàng đúng lượng, hạn trước 10:09:59; lưu P10 V3 và phân bổ A 60.000đ, B 40.000đ |
| QG-02 — Phân xử phần cuối | O1 đã giữ phần cuối; K2 chỉ có kết quả xem trước | Yêu cầu K2 được quyết định sau R1 | Không tạo cam kết cũ cho K2; không tăng giữ hoặc thu. Phương án thay thế phải có đủ hàng và xác nhận mới |
| QG-03 — Gửi lại qua giờ đóng | R1 đã có O1 và cùng nội dung | R1 đến lại sau 10:00 | Trả O1/trạng thái hiện tại và hạn ban đầu, không tạo lượt hoặc đơn ở cửa sổ mới; khác nội dung thì báo xung đột |
| QG-04 — Chuyển giữ sang dùng | O1 có bằng chứng thanh toán hợp lệ trong hạn | Xác nhận thu 920.000đ; tác vụ hết hạn chạy sau đó | Ghi quỹ dùng 900.000đ, giữ 80.000đ, còn 20.000đ; lượt dùng 9, giữ 1. Không hủy O1 hoặc trừ lần hai |
| QG-05 — Hoàn đúng phần | O1 đã giao; một A được chấp thuận trả, chưa hoàn | Lập RF1 rồi nhận kết quả thành công hai lần | Một nghĩa vụ và một khoản hoàn 270.000đ; giữ 650.000đ gồm phí. Quỹ/lượt không khôi phục trong chính sách P10 |
| QG-06 — Nhánh hủy độc lập | O1 chưa hưởng, đã xác minh chưa thu; quyền chấm dứt | Giải phóng rồi có tiền thực 920.000đ đến muộn | Giải phóng phần giữ của O1 đúng một lần; ghi tiền đến và nghĩa vụ hoàn 920.000đ. Không phục hồi đơn, mã hay tồn, không nhận mới sau giờ đóng |

**Vì sao chọn thiết kế này?**

1. **Quyền gắn với giao dịch thay vì màn hình:** cùng ý định mua, nội dung và O1 nối được mọi lần gửi lại; một giỏ xem trước không được biến thành bằng chứng đã giữ suất.
2. **Một cam kết bao trùm nhiều giới hạn:** chỉ đủ quỹ nhưng thiếu lượt hoặc hàng vẫn không tạo O1. Điều này ngăn việc trừ đúng từng bộ đếm riêng nhưng toàn giao dịch lại hứa quá nguồn lực.
3. **Giữ và dùng là hai trạng thái của cùng khoản:** bảng sau thu phải bảo toàn tổng chiếm dụng. Lưu liên kết chuyển trạng thái giúp phát hiện trừ kép, giải phóng nhầm và tác vụ hết hạn đến trễ.
4. **Tiền khách tách khỏi chi phí ưu đãi:** RF1 hoàn 270.000đ thực trả, không phải 30.000đ phần giảm và cũng không phải 100.000đ toàn mã. Chính sách khôi phục được xét riêng nên báo cáo quỹ không âm thầm sửa quyền hoàn.

**Ngoại lệ cần điều phối:** nếu tới hạn mà nguồn thanh toán chưa cho biết tiền có hợp lệ trong hạn hay không, không chuyển sang đã hưởng chỉ nhờ màn hình khách, cũng không phát lệnh thu mới. Ghi trạng thái quyền và khoản rủi ro theo hợp đồng, cùng tham chiếu thanh toán, người xử lý và mốc cập nhật. Khi có bằng chứng, xử lý một trong hai kết quả đã chốt: tiếp tục quyền hợp lệ hoặc ghi tiền của giao dịch đã chấm dứt và thực hiện nghĩa vụ hoàn. Không vừa giải phóng suất cho đơn mới vừa hồi sinh O1 dùng lại suất ấy.

## 8. Sửa lịch, thêm quỹ và khôi phục quyền cần chính sách phiên bản

### 8.1. Thay đổi chỉ áp dụng cho phạm vi được quyết định

Gia hạn chương trình có thể cho phép nhận quyền mới sau 10:00, nhưng cần một quyết định có phiên bản và thời điểm hiệu lực. Nó không mặc nhiên sửa hạn thanh toán của mọi đơn cũ. Tương tự, tăng quỹ thêm 200.000đ không tăng trần từ 10 lên 12 lượt nếu không có quyết định riêng.

| Thay đổi | Kết quả cần chốt | Điều không tự làm |
|---|---|---|
| Tăng quỹ | Tăng khả dụng từ lúc nào, ở quỹ nào | Nhân bản quỹ cũ hoặc xóa khoản đã dùng |
| Giảm quỹ | Có chặn nhận mới không, xử lý cam kết cũ thế nào | Hủy giảm đã nhận chỉ vì quỹ mới thấp hơn mức chiếm dụng |
| Tăng số lượt | Thêm vào bucket nào, có mở lại quyền cá nhân không | Đặt lại lượt của mọi khách về không |
| Kéo dài thời gian nhận | Cửa sổ mới và phiên bản mới | Phục hồi quyền đã hủy hoặc gia hạn hàng loạt |
| Tạm dừng nhận mới | Ngừng tạo quyền, tiếp tục xử lý đơn cũ theo chính sách | Dừng hoàn tiền hoặc ghi đơn đã trả là mất quyền |
| Sửa sai một giao dịch | Bằng chứng, phần điều chỉnh, người có quyền và lý do | Chạy lại toàn bộ đơn như giỏ hiện tại |

Nếu quỹ giảm xuống thấp hơn tổng đã dùng và đang giữ, hệ thống phải thể hiện thiếu khả dụng cho nhận mới và xử lý theo quyết định đã chốt, không che phần vượt bằng cách sửa lịch sử sử dụng. Không phát sinh thu bổ sung cho khách chỉ để bù ngân sách marketing.

### 8.2. Hoàn quỹ và hoàn lượt là hai cấu hình riêng

Một chương trình khác có thể cho hoàn lại phần quỹ của lượng hàng bị trả nhưng không trả lại lượt. Khi đó cần xác định chính xác:

1. Sự kiện đủ căn cứ khôi phục: chấp thuận trả, nhận hàng, kết quả hoàn hay sự kiện khác.
2. Khoản được khôi phục là phần tài trợ gốc của lượng đó, không phải toàn bộ tiền hoàn cho khách.
3. Khoản nào đã khôi phục, phần nào còn có thể khôi phục và chống lặp theo cùng sự kiện.
4. Quỹ được cộng về bucket lịch sử hay một quỹ hiện hành nào đã được phê duyệt.
5. Chương trình hết giờ có cho dùng lại tài nguyên ấy không; nếu không, chỉ báo cáo số còn nhưng không mở nhận mới.

Trong O1, phần giảm gốc của một A là 30.000đ. Nếu chính sách khác cho khôi phục quỹ theo lượng trả thì căn cứ tối đa của sự kiện này là 30.000đ, **không phải 270.000đ** và cũng không phải 100.000đ toàn mã. Đây chỉ là minh họa một chính sách khác, không thay đổi kết quả của P10 đang dùng trong ca chính.

Không tự thay chính sách hồi tố với những đơn đã được nhận dưới một hợp đồng khác. Các quyết định điều chỉnh riêng cần lưu được quan hệ với quyền cũ và không làm phát sinh lợi ích kép.

## 9. Thông báo và hồ sơ quyết định phải phản ánh đúng nguyên nhân

### 9.1. Đừng gọi mọi từ chối là “hết mã”

| Kết quả có căn cứ | Hướng thông báo | Hành động có thể hữu ích |
|---|---|---|
| Chưa tới giờ nhận | Chương trình chưa bắt đầu nhận quyền | Xem thời điểm bắt đầu được công bố |
| Đã hết giờ nhận mới | Chương trình đã kết thúc cho đơn mới | Xem ưu đãi khác nếu có thật |
| Không đủ quỹ cho mức giảm này | Không còn đủ ngân sách áp dụng cho giỏ hiện tại | Xem phương án không mã sau khi tính và xác nhận lại |
| Hết lượt toàn chương trình | Số lượt áp dụng đã được dùng hoặc giữ hết | Không hứa chắc sẽ có lượt nếu một đơn khác hủy |
| Khách đã có quyền đang giữ | Có giao dịch đang chiếm lượt cá nhân | Mở đúng đơn hiện có, không bắt tạo đơn khác |
| Chưa xác minh khách hoặc phương thức | Chưa đủ dữ kiện để xác nhận quyền | Hoàn thành đúng dữ kiện còn thiếu |
| Kết quả tiền chưa rõ | Đang kiểm tra thanh toán của đơn này | Theo dõi cùng tham chiếu và mốc cập nhật |
| Quyền cũ còn hạn nhưng chương trình đã đóng | Đơn này vẫn giữ quyền đến hạn riêng | Tiếp tục đúng giao dịch cũ trong phạm vi được phép |

Nếu nhiều điều kiện cùng không đạt, chọn thứ tự giải thích có chủ ý. Không phải vì chỉ hiển thị “hết lượt” mà được bỏ kiểm tra tồn, giá hoặc ngân sách. Không công bố các số liệu nội bộ, thông tin khách khác hay dấu hiệu kiểm soát bị hạn chế chỉ để giải thích chi tiết hơn.

### 9.2. Hồ sơ tối thiểu để tra cứu một lần hưởng

| Nhóm bằng chứng | Nội dung cần truy được | Mục đích |
|---|---|---|
| Quy tắc | Mã chiến dịch, phiên bản, cửa sổ, cách giữ/dùng/khôi phục | Biết đang xét hợp đồng nào |
| Ngữ cảnh | Chủ thể quyền, kênh, dòng/biến thể/chào bán, lượng, đồng tiền | Không dùng đúng mã cho sai đối tượng |
| Thời gian | Mốc có thẩm quyền, hạn quyền, nguồn và trạng thái kết quả tiền | Phân xử đúng và phát hiện sự kiện đến muộn |
| Phân bổ | Cơ sở ngưỡng, mức giảm, phần tiền của từng dòng/lượng | Tính hoàn lịch sử và đối chiếu nguồn tài trợ |
| Tài nguyên | Bucket quỹ/lượt, lượng giữ, lượng dùng, giải phóng, khoản chờ | Chứng minh không vượt trần và không trừ kép |
| Chống lặp | Ý định mua, nội dung, đơn, các sự kiện chuyển trạng thái | Gửi lại không tạo thêm cam kết |
| Sau mua | Lượng hủy/trả, nghĩa vụ và kết quả hoàn, quyết định khôi phục nếu có | Không hoàn hoặc cộng lại tài nguyên hai lần |

Lưu đủ bằng chứng cho mục đích này, không nhân bản dữ liệu cá nhân vào mọi nhật ký. Bảng điều khiển phải tách “khả dụng cho nhận mới”, “đang giữ”, “đang chờ phân xử” và “đã dùng”, đồng thời ghi mốc cập nhật. Số liệu báo cáo trễ không được trở thành nơi cấp quyền ưu đãi cuối cùng.

## 10. Tiêu chí nghiệm thu có thể quan sát

Các ca dưới đây dùng hợp đồng P10 trừ khi nói rõ là biến thể độc lập. Mỗi ca phải đặt lại dữ liệu theo trạng thái đầu vào, không nối mọi ca thành một chuỗi sử dụng quỹ.

| Mã | Đầu vào hoặc sự kiện | Kết quả phải quan sát được |
|---|---|---|
| TG-01 | Yêu cầu mới ngay trước 09:00, đúng 09:00 và đúng 10:00 | Chỉ mốc bắt đầu thuộc cửa sổ; mốc trước bắt đầu và mốc kết thúc không tạo quyền mới |
| TG-02 | Máy khách hiện còn một giây nhưng quyết định nhận sau 10:00 | Không dùng đồng hồ máy khách để cấp quyền mới; không giữ quỹ/lượt cho yêu cầu bị từ chối |
| TG-03 | Còn 120.000đ quỹ nhưng lượt khả dụng bằng không | Không nhận thêm quyền P10; báo đúng hết lượt chứ không ghi ngân sách bằng không |
| TG-04 | Còn một lượt nhưng quỹ khả dụng 99.999đ, mức cần giữ 100.000đ | Không cam kết thiếu một đồng; không tự giảm mức đã trình bày nếu chưa có phương án được khách xác nhận |
| TG-05 | Quỹ khả dụng đúng 100.000đ, một lượt và đủ hàng | Có thể nhận đúng một giao dịch nếu các điều kiện khác đạt; khả dụng sau nhận bằng không, không âm |
| TG-06 | Hai khách cùng có xem trước hợp lệ cho một lượt và hai A cuối | Tối đa một giỏ nguyên vẹn được nhận; tổng quỹ/lượt/tồn không vượt cam kết; bên thua không bị thu hoặc giữ treo |
| TG-07 | Cùng khách mở hai giỏ, mỗi giỏ độc lập nhìn còn một lượt cá nhân | Chỉ một giao dịch chiếm được lượt; không vượt trần cá nhân vì hai phiên khác nhau |
| TG-08 | R1 được nhận, sau đó gửi lại cùng mã và nội dung hai lần | Một O1, một lượng giữ, cùng hạn ban đầu; không thêm lượt, không gia hạn và không tạo khoản thu mới |
| TG-09 | Dùng R1 đã có nhưng thay A từ hai lên ba | Phát hiện nội dung khác; không coi phần tăng là quyền cũ và không âm thầm nâng tổng |
| TG-10 | Chương trình đóng sau khi O1 được nhận, tiền hợp lệ lúc 10:05 | O1 tiếp tục theo hạn riêng; chuyển giữ sang dùng một lần, không đánh giá lại như đơn mới |
| TG-11 | O1 đã hưởng rồi tác vụ hết hạn chờ thanh toán chạy | Không hủy O1, không trả lại quỹ/lượt đã dùng và không giải phóng hàng đang thực hiện |
| TG-12 | Hủy trước hưởng khi chưa thu được xác định, sự kiện hủy gửi lại | Giải phóng đúng 100.000đ và một lượt của O1 một lần; không động vào 80.000đ hoặc lượt của giao dịch khác |
| TG-13 | Quyền hết hạn, khoản thu còn chưa rõ | Không ghi đã thu/đã hoàn; có tham chiếu, khoản chờ phân xử và đầu mối xử lý; không tự tạo một khoản thu mới |
| TG-14 | O1 đã hủy, tiền 920.000đ đến muộn | Ghi tiền thực, không phục hồi đơn/mã/tồn; theo dõi một nghĩa vụ hoàn của nhánh hủy mẫu |
| TG-15 | O1 đã thu và giao, một A được chấp thuận trả | Nghĩa vụ tiền hàng 270.000đ; phần giữ 650.000đ gồm phí giao; không chạy lại ngưỡng hoặc hoàn 300.000đ |
| TG-16 | Xác nhận thành công RF1 gửi lại, chính sách không khôi phục sau hưởng | Đã hoàn lũy kế vẫn 270.000đ; quỹ dùng và lượt dùng không tự giảm; K1 không được dùng lại lượt |
| TG-17 | Tăng quỹ 200.000đ nhưng trần lượt và giờ đóng không đổi | Chỉ số tiền được cập nhật theo hiệu lực; không tự tăng lượt hoặc mở nhận sau 10:00 |
| TG-18 | Đổi ngày hoặc đổi phiên bản rồi gửi lại R1 cũ | Trả giao dịch và bucket lịch sử phù hợp; không tạo quyền ở bucket mới hoặc đặt lại lượt cá nhân |

Bộ bằng chứng cần cho thấy tiền và quyền của cả bên được nhận lẫn bên không được nhận. Chụp một màn hình “áp mã thành công” không chứng minh được ngân sách không bị vượt hay phần giữ thất bại đã được kết thúc đúng.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả trong giao dịch | Cách đặc tả đúng hơn |
|---|---|---|
| Ngân sách chỉ giảm sau khi thu tiền | Nhiều đơn đang chờ cùng được hứa vượt quỹ | Tính phần đang giữ và phần chờ cần bảo vệ trước nhận mới |
| Giữ rồi ghi dùng bằng một lần trừ độc lập khác | Quỹ bị trừ kép, chương trình hết sớm | Chuyển cùng khoản chiếm dụng từ giữ sang dùng |
| Mọi dòng được giảm đều là một lượt | Đơn nhiều dòng tiêu hao sai trần | Chốt đơn vị lượt: đơn, chiếc, bộ hay mã |
| Mỗi lần gọi lại là một lần dùng | Bấm lại tạo thêm giữ, đơn hoặc khoản thu | Nối cùng ý định và nội dung về kết quả cũ |
| Giờ kết thúc xóa mọi quyền của đơn cũ | Đơn đã nhận đúng hạn bị mất mã giữa bước trả tiền | Tách cửa sổ nhận mới và hạn của quyền đã nhận |
| Báo cáo còn một lượt là lời hứa đã giữ | Hai khách cùng được bảo đảm suất cuối | Xem trước có điều kiện; cam kết tại quyết định có thẩm quyền |
| Còn ngân sách thì tăng quỹ giải quyết được mọi từ chối | Vẫn vượt lượt cá nhân, trần chiến dịch hoặc tồn | Phân xử riêng mọi bucket bắt buộc và tài nguyên hàng |
| Hủy/hoàn luôn khôi phục mọi quỹ và lượt | Tạo quyền lặp hoặc vượt quỹ sau các sự kiện gửi lại | Có chính sách khôi phục riêng theo sự kiện, phạm vi và phần gốc |
| Cộng tiền hoàn 270.000đ vào quỹ giảm giá | Khôi phục cả tiền khách đã trả, không chỉ phần tài trợ | Nếu chính sách cho hoàn quỹ thì chỉ căn cứ phần giảm gốc 30.000đ của một A |
| Trả một chiếc thì tính mã lại từ giỏ hiện tại | Truy thu lợi ích hoặc hoàn sai phần thực trả | Bám dòng/lượng và phân bổ lịch sử cùng chính sách sau mua |
| Timeout tiền là đã thất bại, nên thử thu/hoàn mới | Nhân đôi dòng tiền và làm mất dấu quyền đang chờ | Phân biệt chưa rõ, thất bại có bằng chứng và thành công; đối soát cùng tham chiếu |
| Gia hạn hoặc mở lại là phục hồi đơn đã hủy | Tái giữ hàng, tái dùng lượt hoặc phát sinh thu không có lựa chọn mới | Phiên bản mới cho nhận mới; quyết định xử lý đơn cũ tách riêng |

## Bài thực hành

Mỗi bài là một tình huống độc lập. Tự viết quyết định và đối chiếu các tổng trước khi mở đáp án. Những chính sách không được nêu không được suy từ một bài khác.

### Bài 1. Có tiền nhưng không có đủ mọi quyền

Chương trình X nhận đơn mới trong `[13:00:00, 14:00:00)` theo giờ Việt Nam. Ngân sách 500.000đ, đã dùng 320.000đ, đang giữ 90.000đ, không có khoản chờ riêng. Trần tám lượt/chiến dịch, đã dùng năm, đang giữ hai. Mỗi khách tối đa một lượt. Khách K chưa dùng nhưng đang giữ một lượt trong số hai lượt đang giữ nói trên. Giỏ mới của K cần giảm 60.000đ, một lượt chương trình và một lượt cá nhân; hàng đủ.

1. Tính ngân sách và lượt chương trình còn có thể nhận. K có được nhận thêm giỏ tại 13:30 không? Nêu đúng giới hạn chặn.
2. Một khách M chưa giữ/dùng lượt gửi hai yêu cầu độc lập cùng lúc, mỗi yêu cầu cần 60.000đ và một lượt. Tối đa bao nhiêu yêu cầu được nhận, và các tổng sau kết quả đó là gì?
3. Nếu tăng quỹ thêm 100.000đ mà không thay các điều kiện khác, câu trả lời cho giỏ mới của K có thay đổi không?
4. Một yêu cầu hoàn toàn mới được quyết định đúng 14:00:00 có thể dùng phần quỹ còn lại không?

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Khả dụng tiền là `500.000 - 320.000 - 90.000 = 90.000đ`; khả dụng lượt chương trình là `8 - 5 - 2 = 1`. K vẫn không được giữ thêm vì lượt cá nhân đã bị giao dịch hiện có chiếm. Không được nói chương trình hết toàn bộ ngân sách hoặc hết toàn bộ lượt.
2. Tối đa một yêu cầu của M được nhận. Sau nhận, quỹ giữ là 150.000đ, khả dụng 30.000đ; lượt giữ là ba, khả dụng bằng không. M giữ một lượt cá nhân. Bên không được nhận không có đơn/thu/giữ mới. Nếu sau đó bên thắng gửi lại cùng mã/nội dung thì kết quả vẫn là giao dịch đó, không thêm một yêu cầu thắng khác.
3. Không. Quỹ có thể tăng nhưng lượt cá nhân của K vẫn đang bị chiếm. K có thể tiếp tục hoặc xử lý đúng giao dịch hiện có theo chính sách, không tự có lượt thứ hai.
4. Không, vì mốc kết thúc bị loại khỏi cửa sổ. Còn quỹ không mở lại quyền nhận mới.

</details>

### Bài 2. Hoàn tiền hàng khác khôi phục ngân sách

Chương trình Y giảm 100.000đ cho giỏ từ 900.000đ; toàn bộ tiền hàng góp ngưỡng và nhận giảm theo tỷ trọng. Đơn O2 mua hai A, mỗi chiếc 300.000đ, và một B giá 400.000đ. Không có thuế hoặc phí tách riêng; đã thu và giao đủ 900.000đ. Mỗi đơn hưởng một lượt, khách tối đa một lượt. Chính sách bảo lưu ưu đãi của phần giữ; không tự khôi phục quỹ hoặc lượt sau hưởng. Hiện chưa có khoản hoàn nào.

1. Phân bổ 100.000đ giảm xuống hai dòng, xác định thực trả của một A và của B.
2. Khách được chấp thuận trả một A. Xác định nghĩa vụ hoàn, tiền phần giữ và phép đối chiếu với tiền đã thu.
3. Yêu cầu RF2 timeout rồi thông báo thành công đến hai lần. Viết kết quả về tiền, quỹ và lượt; có tạo RF3 độc lập để thử lại không?
4. Trong một chính sách khác, chỉ phần giảm gốc của lượng trả được khôi phục quỹ một lần nhưng lượt không khôi phục. Số tiền có thể khôi phục cho một A là bao nhiêu? Phân biệt nó với tiền khách nhận.

<details>
<summary>Tự đối chiếu bài 2</summary>

1. A nhận 60.000đ giảm cho hai chiếc, thực trả dòng 540.000đ, mỗi chiếc 270.000đ. B nhận 40.000đ giảm, thực trả 360.000đ.
2. Nghĩa vụ hoàn là 270.000đ. Phần giữ là `270.000 + 360.000 = 630.000đ`; `270.000 + 630.000 = 900.000đ` đã thu. Không dùng 300.000đ giá A hôm nay hoặc chạy lại ngưỡng 900.000đ trên giỏ còn lại.
3. Timeout là chưa rõ kết quả, cần giữ tham chiếu và quyền hoàn đang chờ, không tạo RF3 độc lập cho cùng việc. Sau bằng chứng thành công, hoàn lũy kế 270.000đ một lần; thông báo lặp không tăng số đó. Chính sách Y không khôi phục quỹ/lượt; khách vẫn đã dùng một lượt, quỹ của O2 vẫn ghi dùng 100.000đ. Mức giảm ròng trên hàng giữ 70.000đ là chỉ tiêu khác.
4. Chính sách khác có căn cứ khôi phục tối đa 30.000đ phần giảm gốc của một A, tại sự kiện được chính sách đó quy định và có chống lặp. Tiền hoàn khách là 270.000đ; hai khoản không thay thế nhau. Không cộng cả 270.000đ hoặc toàn mã 100.000đ vào quỹ.

</details>

### Bài 3. Lượt cuối qua mốc kết thúc và kết quả tiền đến muộn

Chương trình Z nhận quyền mới trong `[09:00:00, 10:00:00)`. Trước ca, quỹ còn đúng 80.000đ có thể giữ, còn một lượt chương trình; hai khách U và V đều còn lượt cá nhân. Mỗi giỏ có A 500.000đ và B 300.000đ, được giảm cố định 80.000đ phân bổ theo tỷ trọng; không thuế/phí riêng. Tồn A chỉ còn một, B đủ. Chính sách nhận nguyên giỏ, quyền được nhận có hạn mười phút, không gia hạn khi gửi lại. Chương trình cho đơn đã nhận hợp lệ trước giờ đóng hoàn tất trong hạn riêng. Hủy trước hưởng giải phóng giữ một lần khi tiền chưa thu đã xác định; tiền thực đến sau hủy tạo nghĩa vụ hoàn, không phục hồi đơn.

U có yêu cầu R3 được nhận lúc 09:59:58 thành O3; V được phân xử ngay sau đó và không được nhận. Các câu 2 và 3 là hai nhánh độc lập từ O3 chưa thanh toán.

1. Viết các lượng quyền U giữ, tổng U xác nhận, hạn thanh toán và kết quả cho V. Nếu U gửi lại R3 cùng nội dung sau 10:00 thì sao?
2. Nhánh đúng hạn: bằng chứng xác nhận tiền hợp lệ lúc 10:05, thông báo đến lúc 10:06. Quyền của O3 có bị mất vì Z đã đóng không? Tác vụ hết hạn phải làm gì?
3. Nhánh hết hạn: không có khoản thu chưa rõ, O3 được xác nhận hủy khi hết hạn và giải phóng. Sau đó nhận một khoản thu thực 720.000đ. Nêu việc phải ghi nhận, số tiền nghĩa vụ hoàn của nhánh và điều không được tự làm.
4. Đề xuất ba tiêu chí nghiệm thu để chứng minh gửi lại, mốc thời gian và lượt cuối không tạo cam kết kép.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. U giữ 80.000đ quỹ, một lượt chương trình, một lượt cá nhân, một A và một B cho O3. Tổng xác nhận là `500.000 + 300.000 - 80.000 = 720.000đ`; phân bổ giảm A 50.000đ, B 30.000đ, thực trả A 450.000đ và B 270.000đ. Hạn hoàn tất là trước 10:09:58 nếu dùng khoảng nửa mở. V không có đơn/thu/giữ mới. R3 cùng nội dung sau 10:00 trả O3 và trạng thái hiện tại, không phải quyền mới, không giữ/thu thêm hoặc gia hạn.
2. O3 không mất quyền chỉ vì chương trình ngừng nhận mới. Chuyển 80.000đ và một lượt từ đang giữ sang đã dùng đúng một lần. Tác vụ hết hạn không hủy đơn đã hoàn tất điều kiện, không giải phóng quyền hoặc hàng đã chuyển sang thực hiện.
3. Ghi nhận một khoản thu thực 720.000đ cho giao dịch đã hủy, theo dõi nghĩa vụ hoàn 720.000đ và kết quả của nó. Không tự phục hồi O3, giữ lại A, cấp mã mới hay gọi tiền đã hoàn ngay khi mới gửi yêu cầu. Chương trình đã đóng nên tài nguyên vừa giải phóng cũng không tạo quyền nhận mới.
4. Có thể dùng ba ca: (a) đồng thời R3 và yêu cầu của V chỉ tạo tối đa một đơn và một tập quyền; bên thua không để giữ treo; (b) gửi lại R3 cùng nội dung trả cùng O3, tổng giữ/thu không đổi, còn cùng mã khác nội dung bị phát hiện; (c) yêu cầu mới đúng 10:00 bị từ chối trong khi O3 nhận trước giờ vẫn được hoàn tất theo hạn riêng, và sự kiện hết hạn gửi lặp không giải phóng thêm. Mỗi ca phải có dữ liệu đầu vào, mốc có thẩm quyền và tổng sau sự kiện kiểm chứng được.

</details>

### Bài 4. Thiết kế giới hạn nhiều nguồn tài trợ và khôi phục đúng phần

Chương trình W phiên bản V1 nhận quyền mới trong `[18:00:00, 19:00:00)` giờ Việt Nam; mỗi đơn giữ mười phút, không gia hạn do gửi lại. Khách được giảm cố định 120.000đ cho tiền hàng từ 1.000.000đ; mọi hàng dưới đây cùng nhà bán S, đều góp ngưỡng và hưởng giảm theo tỷ trọng. Không có thuế hoặc giảm khác. Giỏ có hai A giá 400.000đ/chiếc và một B giá 400.000đ; phí giao 20.000đ không hưởng giảm và không hoàn khi trả một phần sau giao. Tồn A còn đúng hai chiếc, B đủ. Nhận nguyên giỏ.

Khoản giảm được tài trợ 60% bởi cửa hàng và 40% bởi S. Quỹ cửa hàng được duyệt 500.000đ, đã dùng 360.000đ, đang giữ cho đơn khác 60.000đ. Quỹ S được duyệt 200.000đ, đã dùng 110.000đ, đang giữ cho đơn khác 40.000đ. Không có khoản chờ riêng. Trần sáu lượt toàn chương trình, đã dùng bốn, đang giữ một cho đơn khác; mỗi khách tối đa một lượt. Khách N chưa dùng/giữ, gửi R4 được nhận lúc 18:59:58 thành O4.

Chính sách riêng của W: khi thanh toán hợp lệ trong hạn, chuyển giữ sang dùng; sau giao, chấp thuận trả một phần khôi phục **phần tài trợ gốc của lượng trả đúng một lần tại sự kiện chấp thuận**, không khôi phục lượt. Việc khôi phục được ghi thành điều chỉnh liên kết sử dụng gốc, không xóa lịch sử. Ưu đãi phần hàng giữ được bảo lưu. Sau 19:00 không nhận quyền mới, kể cả có tài nguyên được trả lại. Giả sử O4 đã thu đúng tiền và giao đủ, rồi chấp thuận trả một A, chưa có hoàn hoặc khôi phục trước đó.

1. Tính tiền giảm và thực trả từng dòng, tổng xác nhận, khoản cần giữ ở từng quỹ và các khả dụng sau nhận O4. Nếu quỹ S chỉ còn 47.999đ khả dụng thì có được giữ đủ quỹ cửa hàng rồi vẫn nhận đơn không?
2. Xác định hạn của O4 và kết quả khi R4 cùng nội dung đến lại lúc 19:01. Nếu bằng chứng xác nhận tiền hợp lệ lúc 19:05 thì các quỹ/lượt thay đổi thế nào?
3. Tính nghĩa vụ hoàn một A, tiền phần giữ, khoản khôi phục từng quỹ và khả dụng từng quỹ sau khôi phục. Có dùng tiền hoàn khách làm số cộng quỹ không?
4. Sự kiện chấp thuận trả được gửi lại; RF4 timeout rồi thành công hai lần. Viết kết quả cuối về quỹ, lượt và tiền; quyền ưu đãi mới có được mở lại lúc 19:20 không?
5. Viết ba Given–When–Then độc lập để bắt lỗi: chỉ kiểm quỹ tổng mà bỏ quỹ con, gia hạn do gửi lại và khôi phục quỹ/lượt sai khi hoàn một phần.

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. Tiền hàng 1.200.000đ, đủ ngưỡng. A nhận giảm 80.000đ, thực trả dòng 720.000đ, mỗi A 360.000đ; B giảm 40.000đ, thực trả 360.000đ. Tổng xác nhận là 1.080.000đ tiền hàng cộng 20.000đ phí, bằng **1.100.000đ**. Giữ cửa hàng 72.000đ, S 48.000đ; cửa hàng giữ tổng 132.000đ, khả dụng 8.000đ; S giữ tổng 88.000đ, khả dụng 2.000đ. Lượt giữ thành hai, còn không lượt; N giữ một lượt cá nhân. Nếu S chỉ còn 47.999đ thì thiếu một đồng, không nhận cam kết cũ và không để giữ quỹ cửa hàng treo. Phương án khác phải theo chính sách và được khách xác nhận, không tự hạ mức giảm.
2. Hạn là **trước 19:09:58**. R4 gửi lại lúc 19:01 trả O4 và cùng hạn ban đầu, không xin quyền mới. Nếu thanh toán hợp lệ trong hạn được xác nhận, cửa hàng chuyển 72.000đ sang dùng: đã dùng 432.000đ, giữ còn 60.000đ, khả dụng vẫn 8.000đ; S đã dùng 158.000đ, giữ 40.000đ, còn 2.000đ. Lượt chuyển thành dùng năm, giữ một; không có phần khả dụng mới từ việc chuyển trạng thái.
3. Hoàn tiền hàng một A là **360.000đ**. Phần giữ là 360.000đ A còn lại cộng 360.000đ B cộng 20.000đ phí, bằng 740.000đ; đối chiếu 360.000đ + 740.000đ = 1.100.000đ đã thu. Phần giảm gốc của một A là 40.000đ, khôi phục cửa hàng 24.000đ và S 16.000đ theo chính sách W. Quỹ cửa hàng có mức dùng ròng sau điều chỉnh 408.000đ, giữ 60.000đ, khả dụng 32.000đ; S dùng ròng 142.000đ, giữ 40.000đ, khả dụng 18.000đ. Lịch sử dùng gốc và khoản điều chỉnh vẫn tồn tại. Không cộng 360.000đ tiền khách nhận vào quỹ tài trợ.
4. Chấp thuận trả lặp không cộng lại 24.000đ/16.000đ; hoàn RF4 chưa rõ thì theo dõi cùng nghĩa vụ/tham chiếu và quyền tiền đang chờ, không tạo khoản độc lập. Sau xác nhận thành công, lũy kế hoàn một lần 360.000đ; trạng thái quỹ như câu 3 và lượt vẫn dùng năm, giữ một, N đã dùng một. Khôi phục quỹ không khôi phục lượt; giờ đóng cũng không thay đổi nên không tạo quyền mới lúc 19:20. Việc cộng quỹ tại chấp thuận trả và ghi kết quả hoàn tại xác nhận tiền là hai sự kiện độc lập đã được hợp đồng quy định.
5. Ba ca hợp lệ: **(a)** Given cửa hàng còn 80.000đ nhưng S chỉ còn 47.999đ, When R4 cần phần tài trợ 72.000đ/48.000đ, Then không nhận O4, không chiếm lượt/tồn hoặc để giữ quỹ cửa hàng treo; **(b)** Given O4 được nhận 18:59:58, When cùng R4/cùng nội dung đến 19:01, Then trả O4 và hạn trước 19:09:58, không đổi các tổng giữ; **(c)** Given O4 đã giao và chấp thuận trả một A, When chấp thuận và kết quả RF4 đều gửi lặp, Then khôi phục đúng 24.000đ/16.000đ một lần, lượt không trả lại, hoàn thành công 360.000đ một lần. Mỗi ca phải đặt lại trạng thái riêng và đối chiếu các bucket liên quan.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao còn ngân sách và thời gian vẫn có thể phải từ chối một quyền mới?
2. Chương trình đóng nhận mới có đồng nghĩa mọi đơn chờ thanh toán mất ưu đãi không?
3. Vì sao chuyển giữ sang dùng không được làm khả dụng giảm thêm một lần?
4. Một lần trả hàng làm giảm lợi ích ròng, hoàn tiền khách và khôi phục quỹ có luôn cùng số tiền không?
5. Khi callback đến muộn, cần phân biệt những mốc thời gian nào trước khi kết luận đúng hạn?
6. Vì sao đổi ngày, gia hạn hoặc sửa phiên bản không được tự đặt lại hạn mức cá nhân?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Các giới hạn là điều kiện đồng thời: có thể hết lượt khách, hết quỹ con, thiếu hàng hoặc chưa đủ bằng chứng dù hai chỉ số khác còn. Phải kiểm đúng mọi phạm vi, không chọn một chỉ số thuận lợi thay cho toàn quyết định.
2. Không. Cửa sổ tạo quyền và hạn của giao dịch cũ là hai điều khoản khác nhau. Đơn đã nhận hợp lệ tiếp tục trong phạm vi/hạn đã chốt, trừ quyết định riêng có căn cứ; không gia hạn chỉ do tải lại.
3. Cùng khoản chiếm dụng chỉ đổi trạng thái. Nếu vừa giảm giữ vừa tăng dùng đúng lượng, tổng đã chiếm không đổi; trừ thêm sẽ làm chương trình hết quỹ giả và từ chối khách dù còn tài nguyên.
4. Không. Khách nhận thực trả của lượng trả, còn quỹ nếu được phục hồi chỉ căn cứ phần tài trợ gốc theo chính sách; lượt là đại lượng khác. P10 hoàn 270.000đ cho một A nhưng không cộng quỹ; một chính sách khác có thể chỉ cộng 30.000đ tài trợ.
5. Phải tách mốc nguồn xác nhận giao dịch tiền phát sinh, mốc cửa hàng nhận thông báo và hạn quyền đã cam kết. Đến chậm không tự chứng minh trả muộn; khi chưa có bằng chứng đủ tin cậy phải đối soát, không tự thu hoặc phục hồi quyền.
6. Hạn mức thuộc chương trình, kỳ và chủ thể đã xác định. Thay phiên bản kỹ thuật hoặc thời gian nhận mới không xóa giao dịch và giữ quyền cũ; đặt lại ngầm có thể cấp lượt kép hoặc cho yêu cầu gửi lại chuyển sang bucket mới.

</details>

## Checklist nghiệm thu

- [ ] Chốt cửa sổ nhận mới, hạn quyền từng đơn, múi giờ, độ chính xác và kết quả tại dấu bằng.
- [ ] Nêu nguồn thời gian có thẩm quyền, tách thời điểm tiền phát sinh khỏi lúc nhận callback.
- [ ] Xác định đồng tiền, phạm vi và phần tài trợ của từng quỹ; tổng tài trợ khớp lợi ích cam kết.
- [ ] Tính khả dụng từ dùng, giữ và chờ cần bảo vệ; có ca đủ tổng nhưng thiếu một quỹ con.
- [ ] Định nghĩa đơn vị lượt, kỳ và chủ thể; tính lượt đang giữ ở mọi phiên của cùng khách.
- [ ] Chứng minh quyết định nhận đồng thời bảo vệ đủ quỹ/lượt/tồn; bên thua không bị thu hoặc giữ treo.
- [ ] Chuyển giữ sang dùng bảo toàn tổng chiếm dụng; tác vụ hết hạn không giải phóng quyền đã hưởng.
- [ ] Cùng mã/cùng nội dung trả một giao dịch và hạn cũ; khác nội dung bị phát hiện, không nhân quyền.
- [ ] Có đường xử lý tiền chưa rõ và tiền đến sau hủy với đầu mối, tham chiếu, mốc cập nhật và nghĩa vụ tiền cụ thể.
- [ ] Hoàn từng phần bám thực trả lịch sử; tách tiền hoàn khách, phần tài trợ có thể phục hồi và chính sách lượt.
- [ ] Khôi phục quỹ hoặc lượt có sự kiện, bucket và chống lặp riêng; chương trình hết giờ không tự nhận mới.
- [ ] Sửa lịch/quỹ/trần giữ lịch sử và phiên bản; giao diện không hứa kết quả chắc chắn từ báo cáo trễ.

## 11. Kết luận và gói bàn giao

Quản lý ưu đãi theo thời gian, quỹ và số lượt là quản lý **quyền đã cam kết cho từng giao dịch**, không chỉ quản lý một đồng hồ và ba con số trên trang quản trị. Mô hình phải chỉ ra quyền nào được tạo mới, quyền nào đang giữ, phần nào đã dùng, phần nào còn chờ và sự kiện nào kết thúc từng phần.

Gói bàn giao có thể kiểm chứng cần gồm hợp đồng cửa sổ và hạn quyền; định nghĩa ngân sách, bucket và đơn vị lượt; bảng sự kiện giữ/dùng/giải phóng/khôi phục; dữ kiện tính tiền từng dòng; cùng bộ ca tại biên thời gian, quỹ và lượt. Với đơn đã mua, phải truy được phân bổ và nghĩa vụ hoàn từ lịch sử mà không chạy lại giỏ hiện tại. Khi các phần đó nhất quán, cửa hàng mới có thể nói rõ với khách **đang còn cơ hội được áp dụng**, **đã giữ quyền cho đơn này** hay **đã hưởng ưu đãi**, mà không hứa vượt nguồn lực hoặc làm sai tiền của phần đơn được trả lại.


## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu khái niệm và hành vi nền tảng; mô hình giữ quỹ, các bucket tài trợ và chính sách khôi phục trong bài là hợp đồng giả định cần được đặc tả riêng, không phải mặc định chung của các dịch vụ.

1. [Shopify Help Center — Amount off discounts](https://help.shopify.com/en/manual/discounts/discount-types/percentage-fixed-amount) — Tra cứu thời gian hiệu lực theo múi giờ cửa hàng, giới hạn tổng lượt, giới hạn mỗi khách và phạm vi hàng góp điều kiện.
2. [Stripe Docs — Add discounts, Full page](https://docs.stripe.com/payments/checkout/discounts.md?ui=full-page) — Đối chiếu hạn dùng và trần lượt ở coupon/promotion code, cùng ràng buộc giữa mã và coupon gốc; không suy cơ chế giữ ngân sách từ một trường trần lượt.
3. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds) — Tra cứu hoàn một phần, giới hạn hoàn lũy kế và phân biệt yêu cầu hoàn với kết quả đang chờ hoặc đã xác nhận.
4. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests) — Tham khảo ý nghĩa gửi lại cùng khóa và so nội dung; đặc tả nghiệp vụ vẫn phải bảo vệ quyền và lịch sử lâu hơn giới hạn lưu khóa của từng nhà cung cấp nếu cần.
