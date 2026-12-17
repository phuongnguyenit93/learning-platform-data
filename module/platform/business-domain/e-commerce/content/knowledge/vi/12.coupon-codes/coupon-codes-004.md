# Xác định thời điểm giữ lượt, trừ lượt và trả lại lượt sử dụng

> **Trọng tâm bài học:** Chọn và kiểm chứng các sự kiện giữ lượt, chuyển sang đã dùng, giải phóng giữ và khôi phục sau dùng cho đúng giỏ, đơn và khách. **Nguyên tắc cốt lõi:** Một quyền khan hiếm chỉ được cam kết cho một ý định mua tại một thời điểm; thay đổi lượt phải có căn cứ và chống lặp, không suy trực tiếp từ trạng thái tiền hoàn hoặc số món trả lại.

## Mục tiêu học tập

- Phân biệt giữ lượt, dùng lượt, giải phóng giữ và khôi phục sau dùng bằng tác động lên từng quỹ hạn mức.
- Thiết kế mốc cấp quyền, hạn giữ, sự kiện chuyển dùng và quy tắc phân xử tiền đến sát hoặc sau hạn cho đơn trả trước và COD.
- Tính số lượt có thể cấp mới, tiền thực trả từng phần số lượng và nghĩa vụ hoàn khi khách chỉ trả một phần đơn.
- Viết kết quả nghiệm thu cho lượt cuối, chiếc cuối, yêu cầu gửi lại, thông báo tiền lặp và nội dung giao dịch bị thay đổi.
- Đối chiếu bằng chứng của quyền, đơn, dòng hàng, thu tiền và hoàn tiền để phát hiện trừ kép, cấp lại sớm hoặc báo hoàn sai trạng thái.

Một mã giảm giá còn một lượt có thể cùng xuất hiện trong giỏ của hai khách. Nếu cửa hàng chỉ kiểm “còn lượt” khi khách nhập mã nhưng chỉ trừ khi tiền về, cả hai có thể được hứa cùng một quyền. Ngược lại, nếu cứ nhập mã là trừ vĩnh viễn, khách bỏ giỏ hoặc thanh toán không thành công sẽ làm mất lượt dù chưa mua được gì. Bài toán không phải tìm một thời điểm duy nhất cho mọi mã, mà là thiết kế **vòng đời quyền sử dụng** phù hợp với cam kết của từng loại đơn.

Trong bài này, “giữ lượt” là tạm chiếm một phần hạn mức cho một ý định mua có định danh; “trừ lượt” là ghi nhận ý định đó đã sử dụng quyền theo sự kiện được chọn; “trả lại lượt” là khôi phục phần quyền theo một quyết định có căn cứ. Ba việc phải tách khỏi hiển thị giảm giá, giữ hàng, thu tiền và hoàn tiền. Những mốc, giới hạn và chính sách được nêu trong ví dụ đều là giả định của cửa hàng mẫu để người học có thể tính và nghiệm thu, không phải quy tắc mặc định của mọi nền tảng.

## 1. Chốt “một lượt” đang đếm gì trước khi chọn thời điểm

### 1.1. Đơn vị sử dụng và phạm vi hạn mức

“Mỗi khách dùng một lần” có thể được hiểu là một lần nhập mã, một đơn được chấp nhận, một lần trả tiền thành công hoặc một lần nhận hàng. Các cách hiểu cho kết quả khác nhau khi khách có nhiều giỏ, thanh toán lại, hủy một phần hoặc đổi phương thức trả tiền. Người phân tích cần ghi rõ sự kiện nào tạo quyền, sự kiện nào làm quyền đã dùng và đối tượng nào chịu giới hạn.

| Phạm vi | Câu hỏi phải trả lời | Ví dụ về giới hạn |
|---|---|---|
| Toàn mã | Các giao dịch nào cùng tranh một quỹ lượt? | Mã `MOC100` có tối đa 100 lần sử dụng |
| Toàn chương trình | Nhiều mã có dùng chung giới hạn không? | 20 mã cá nhân cùng thuộc chiến dịch có 500 lượt |
| Người mua | Khách được nhận diện bằng gì và ở mốc nào? | Một lượt trên tài khoản đã xác thực trong cả chương trình |
| Đơn hoặc ý định mua | Gửi lại cùng việc có được đếm lại không? | Một đơn dùng một lượt dù kết quả thanh toán được thông báo nhiều lần |
| Dòng hoặc phần số lượng | Một lượt đem lợi ích cho bao nhiêu hàng? | Một lượt giảm cho tối đa hai chiếc của dòng đủ điều kiện |
| Ngân sách tiền | Một lượt có cần chiếm tiền tài trợ không? | Mỗi lần giảm tối đa 100.000đ, chịu thêm quỹ tiền còn lại |

Một mã có thể đồng thời vướng nhiều giới hạn. Còn lượt toàn mã không có nghĩa khách còn lượt riêng; còn cả hai không có nghĩa ngân sách đủ hoặc hàng còn bán được. Phải kiểm và giữ tất cả tài nguyên bắt buộc tại điểm cam kết, thay vì dùng kết quả của một quỹ để suy ra quỹ khác.

### 1.2. Không đồng nhất lượt với tiền giảm hoặc số món hàng

Đơn có hai áo và một túi, được giảm 100.000đ, có thể chỉ dùng **một lượt**. Trả lại một áo không tự tạo ra “một phần ba lượt”. Nếu chương trình thực sự giới hạn theo số đơn vị hàng được hưởng, cần một bộ đếm số lượng riêng, có cách xử lý phần lượng hủy/trả rõ ràng.

Tương tự, hoàn 270.000đ tiền áo không có nghĩa ngân sách khuyến mãi được cộng thêm 270.000đ. Tiền hoàn cho khách thuộc nghĩa vụ của giao dịch; mức tài trợ đã phân bổ cho chiếc áo và lượt sử dụng là hai thành phần khác. Mỗi thành phần cần chính sách khôi phục riêng, có thể cho kết quả khác nhau trên cùng một lần trả hàng.

### 1.3. Phân biệt người nhập mã với người sở hữu quyền

Khách nhập mã trong phiên chưa đăng nhập không nhất thiết đã được cấp quyền sử dụng cá nhân. Nếu giới hạn theo tài khoản, việc đăng nhập hoặc đổi tài khoản phải tạo ngữ cảnh cần đánh giá lại. Không chuyển giữ lượt của tài khoản A sang B chỉ vì cùng trình duyệt; cũng không trừ thêm lượt của A chỉ vì A mở lại giỏ trên thiết bị khác.

Với mua hộ, nhiều địa chỉ hoặc cùng một người trả cho nhiều người nhận, cửa hàng phải chọn chủ thể chịu hạn mức. Không dùng email, số điện thoại, địa chỉ và tài khoản thay nhau giữa các bước nếu hợp đồng chương trình chưa xác định quan hệ đó.

## 2. Tách các trạng thái của mã, của quyền và của giao dịch

### 2.1. Mã đang mở không đồng nghĩa một quyền cụ thể đang còn

Có ít nhất ba đối tượng độc lập:

- **Chương trình/mã:** đang cho tạo quyền mới hay đã tạm dừng, đóng, hết hạn.
- **Quyền sử dụng:** được giữ cho ai, cho ý định mua nào, đã dùng hay đã kết thúc, còn được khôi phục không.
- **Đơn và tiền:** đơn đã được chấp nhận, đang chờ thanh toán, đã thu tiền, hủy hoặc trả một phần; khoản hoàn đang xử lý hay đã thành công.

Một chương trình đóng lúc 10:30 vẫn có thể phải tôn trọng quyền đã được giữ lúc 10:29 theo hợp đồng. Ngược lại, chương trình còn mở không làm một quyền đã hết hạn tự có hiệu lực trở lại.

### 2.2. Mô hình trạng thái quyền tối thiểu

| Trạng thái quyền | Ý nghĩa | Tác động lên khả năng cấp quyền mới |
|---|---|---|
| Chưa có quyền | Mới xem trước hoặc đã từ chối | Không chiếm lượt |
| Đang giữ | Có giữ lượt còn hiệu lực cho một ý định mua | Chiếm hạn mức như một quyền chưa thể cấp cho người khác |
| Đã dùng | Đã đạt sự kiện trừ lượt của chính sách | Tiếp tục chiếm hạn mức; chuyển từ giữ sang dùng không chiếm thêm |
| Đã kết thúc giữ | Giữ tạm được giải phóng vì hết hạn, bỏ ý định hoặc lý do hợp lệ | Không còn chiếm lượt nếu giải phóng đã được ghi nhận có thẩm quyền |
| Đã khôi phục sau dùng | Quyền đã dùng được cấp lại theo quyết định cụ thể | Giảm lượng sử dụng ròng đúng một lần, không xóa lịch sử đã dùng |

“Đang đối soát thanh toán” không phải một lượt rảnh. Nếu chưa thể biết giao dịch cũ đã dùng quyền chưa, hệ thống phải có trạng thái xử lý hoặc cờ tranh chấp gắn vào quyền hiện tại và chặn cấp trùng phần tài nguyên đó. Quy tắc kết thúc bất định cần thời hạn vận hành và người chịu trách nhiệm, không được để khách treo vô hạn.

Một quyền đã kết thúc hoặc đã được khôi phục là một **lịch sử đã kết thúc**, không phải một giữ tạm để tái kích hoạt. Khách mua lại phải qua một yêu cầu mới, kiểm quyền hiện hành và nhận một giữ mới nếu còn đủ điều kiện.

### 2.3. Nguyên tắc đối chiếu bộ đếm

Với một quỹ lượt đơn giản không có điều chỉnh tăng giảm giới hạn trong thời gian quan sát:

```text
Số lượt có thể cấp mới
= Giới hạn hiệu lực
- Số lượt đang giữ hợp lệ
- Số lượt đã dùng ròng

Đã dùng ròng
= Tổng lượt đã dùng được ghi nhận
- Tổng lượt khôi phục sau dùng được chấp thuận
```

Công thức này là mô hình kiểm tra của cửa hàng mẫu, không thay cho việc định nghĩa giới hạn theo ngày, theo khách hay theo chương trình. Mỗi quỹ phải dùng đúng phạm vi và phiên bản. Với giới hạn theo ngày, cần ghi rõ quyền giữ bắt đầu trước nửa đêm được tính vào ngày nào khi tiền về sau nửa đêm.

**Chuyển một lượt đang giữ thành đã dùng:** đang giữ giảm một, đã dùng ròng tăng một, nên số có thể cấp mới không đổi. Nếu chỉ tăng đã dùng mà quên bỏ giữ, hệ thống trừ kép. Nếu xóa giữ trước rồi chờ một tác vụ khác mới ghi dùng, cửa hàng có thể cấp lượt ấy cho người thứ hai trong khoảng trống.

## 3. Chọn thời điểm giữ lượt theo mức cam kết

### 3.1. So sánh các mốc phổ biến

| Mốc đề xuất giữ | Lợi ích | Rủi ro cần đặc tả | Cách dùng phù hợp trong hợp đồng |
|---|---|---|---|
| Khi nhập hoặc áp mã trong giỏ | Khách thấy quyền đã được giữ sớm | Nhiều giỏ bỏ dở chiếm lượt, có thể bị giữ hàng loạt | Chỉ khi có định danh, thời hạn ngắn, giới hạn giữ và thông báo rõ |
| Khi bắt đầu bước trả tiền | Thu hẹp lượng giữ vào ý định mạnh hơn | Quay lại sửa giỏ, đổi thiết bị hoặc mở hai cửa sổ có thể giữ hai lần | Liên kết một ý định mua và phiên bản giỏ, không giữ theo mỗi lần tải trang |
| Khi chấp nhận đơn chờ thanh toán | Quyền gắn với đơn cụ thể, dễ truy vết | Đơn chờ lâu có thể giữ lượt quá hạn | Có hạn thanh toán, chính sách tiền đến muộn và kết thúc giữ |
| Chỉ khi nhận tiền | Không cần giữ sớm | Nhiều người có thể trả tiền theo tổng đã giảm nhưng chỉ còn một lượt | Chỉ an toàn nếu chưa hứa quyền giảm trước đó hoặc có cơ chế cấp quyền khác |

Không có một mốc luôn tốt nhất. Điểm phải chốt là: **khi nào cửa hàng bắt đầu hứa rằng khách được dùng mức giảm đã thấy?** Nếu tổng đã được chấp nhận và cửa hàng đang yêu cầu khách trả theo tổng giảm, quyền ấy phải có căn cứ đủ để không bị người khác lấy mất trong hạn đã hứa.

Giữ quá sớm làm giảm khả năng mua của người khác; giữ quá muộn làm tăng rủi ro thu sai hoặc phải hoàn ngoài ý muốn. Cửa hàng có thể dùng giai đoạn “giá xem trước” ở giỏ rồi chỉ giữ thật khi nhận đơn. Giao diện cần gọi đúng mức chắc chắn đó.

### 3.2. Điều kiện để một giữ thật sự có ý nghĩa

Một bản ghi giữ cần ít nhất:

1. Định danh quyền giữ riêng và định danh ý định mua/đơn.
2. Mã và phiên bản chương trình đã dùng, người mua chịu hạn mức.
3. Phiên bản giỏ, các dòng/đơn vị hưởng và số tiền giảm dự kiến được cam kết.
4. Các quỹ bị chiếm: lượt mã, lượt khách, lượt chương trình, ngân sách nếu có.
5. Thời điểm bắt đầu, hạn kết thúc và quy tắc có/không được gia hạn.
6. Mã yêu cầu chống lặp, nội dung được xác nhận và kết quả quyết định.
7. Sự kiện làm chuyển sang đã dùng hoặc kết thúc, cùng dấu vết đối chiếu.

Một chuỗi trạng thái “mã đã áp dụng” trên giao diện không đáp ứng các điều kiện này. Kết quả giữ phải đến từ nơi quyết định có thẩm quyền và có thể truy lại sau khi phản hồi bị mất.

### 3.3. Giữ lượt và giữ tồn là hai quyền nhưng phải cùng bảo vệ lần mua

Nếu giỏ không đủ hàng nhưng vẫn giữ thành công lượt cuối, cửa hàng đã chặn người khác dùng mã cho một đơn không thể nhận. Nếu giữ hàng thành công nhưng giữ mã thất bại mà vẫn báo tổng sau giảm, cửa hàng hứa quyền không có thật.

Khi chính sách chỉ nhận nguyên giỏ, điểm chấp nhận phải cho một kết quả nghiệp vụ thống nhất: đủ hàng, đủ quyền mã, đủ điều kiện giá và có một tổng được xác nhận; hoặc không nhận giỏ và không để quyền tạm treo. Có thể có xử lý trung gian ở bên trong, nhưng phải theo dõi đến bù trừ xong, không hiển thị đã nhận khi việc phối hợp còn chưa rõ.

Nếu cửa hàng cho mua phần hợp lệ, cần dựng lại giỏ/tổng cho phần đó và xin xác nhận đúng thay đổi. Không tự bỏ dòng để “cứu mã”, cũng không tự bỏ mã để thu thêm mà không cho khách biết.

## 4. Xác định sự kiện trừ lượt và chuyển giữ sang dùng

### 4.1. “Trừ lượt” phải là một sự kiện nghiệp vụ cụ thể

Các lựa chọn có thể là lúc chấp nhận đơn, xác nhận đủ tiền, bắt đầu thực hiện hoặc giao thành công. Mỗi lựa chọn kéo theo thời gian giữ, cách tính hạn mức và chính sách hủy khác nhau. Đặc tả cần nêu cả lý do chọn, không chỉ mô tả một trạng thái giao diện.

| Loại luồng mẫu | Sự kiện được chọn | Hệ quả cần bảo vệ |
|---|---|---|
| Trả trước, giữ tại nhận đơn | Tiền được xác nhận đầy đủ và đơn còn quyền hợp lệ tại quyết định cuối | Chuyển giữ sang dùng một lần; không tăng tổng lượt bị chiếm |
| COD, không có thu trực tuyến ngay | Chấp nhận đơn COD | Có thể ghi dùng ngay; việc chưa thu tiền không làm lượt trở thành rảnh |
| Đơn phải duyệt thủ công | Quyết định duyệt theo hợp đồng riêng | Thời gian chờ duyệt phải có hạn và quy tắc bảo vệ quyền |
| Thanh toán nhiều lần/nguồn | Đạt trạng thái thanh toán đáp ứng chính sách của đơn | Không trừ một lượt cho mỗi khoản hoặc mỗi nguồn |

Đây là các thiết kế mẫu để so sánh, không được trộn chúng trong cùng ví dụ mà không công bố. Nếu COD dùng tại nhận đơn còn trả trước dùng khi thu đủ, bộ kiểm thử phải chứng minh hai đường đều không cho cấp lại lượt đang cam kết.

### 4.2. Những sự kiện không đủ để gọi là đã dùng

- Khách bấm nút thanh toán hoặc được chuyển sang trang của bên trả tiền.
- Tạo yêu cầu thu nhưng chưa biết kết quả.
- Có một phản hồi thành công ở giao diện mà chưa khớp đơn, số tiền và tham chiếu.
- Chỉ xác thực phương tiện hoặc giữ hạn mức thẻ khi chính sách yêu cầu đã thu đủ.
- Một nguồn trong đơn nhiều nguồn đã trả nhưng nguồn còn lại chưa hoàn thành.
- Một thông báo đến không có đủ căn cứ để xác định nó thuộc lần mua nào.

Thông báo từ bên thanh toán có thể đến lặp hoặc không theo thứ tự. Chuyển quyền phải dựa vào kết quả có thể kiểm chứng của đúng nghĩa vụ, không dựa vào số lần nhận thông báo.

### 4.3. Đổi phương thức trả tiền không được trừ hai lần

Giả sử khách có đơn đang giữ lượt theo luồng trả trước rồi chọn COD. Cửa hàng phải quyết định có được đổi không, mức giảm còn đúng không, hạn mức nào giữ nguyên và khi nào chuyển quyền. Không tạo một quyền COD mới trong khi quyền trả trước vẫn đang giữ.

Nếu đổi phương thức làm khách mất điều kiện mã, tổng phải được tính và xác nhận lại trước khi cam kết thay đổi. Khoản tiền của phương thức cũ đến muộn phải được đối soát với giao dịch cũ; không vì đã đổi COD mà bỏ qua khoản đã thu hoặc coi đó là một đơn mới.

## 5. Thiết kế hạn giữ, gia hạn và cuộc đua với kết quả tiền

### 5.1. Ba đồng hồ không được gọi chung là “hạn mã”

Cần phân biệt:

- **Cửa sổ cấp quyền mới:** khi nào cho phép tạo một giữ mới.
- **Hạn của quyền đã giữ:** giữ đó còn được dùng tới khi nào, có tiếp tục sau lúc chương trình đóng không.
- **Hạn xử lý giao dịch và đối soát:** khi nào phải có kết quả thanh toán, hoặc quyết định xử lý tiền chưa rõ.

Ví dụ giả định: mã cho tạo quyền mới trong `[10:00, 10:30)` theo giờ cửa hàng UTC+07:00; mỗi quyền giữ được 15 phút kể từ lúc nhận đơn. Đơn nhận lúc 10:29:59 có hạn quyền 10:44:59, nếu hợp đồng cho bảo lưu sau khi chương trình đóng. Đơn mới tại đúng 10:30:00 không được tạo quyền. Gửi lại yêu cầu lúc 10:34 không dời hạn của đơn cũ. Trong hợp đồng mẫu, quyền giữ có hiệu lực theo khoảng [bắt đầu, hạn kết thúc): tại đúng hạn không tiếp nhận một quyết định dùng mới; việc giải phóng và xử lý kết quả tiền vẫn phải tuân thứ tự ở mục 5.3.

Nếu chính sách muốn mọi giữ đều kết thúc ở 10:30, cần ghi rõ giới hạn `min(thời điểm giữ + 15 phút, 10:30)` và không hứa 15 phút đầy đủ cho đơn 10:29:59. Cùng một giao diện đếm ngược không thể thay cho lựa chọn nghiệp vụ này.

### 5.2. Không cho gửi lại tự gia hạn

Gia hạn là một quyết định có điều kiện: tối đa mấy lần, ai được xin, có cần mã còn cho cấp mới không, ngân sách và hàng còn được giữ không, và có cần xác nhận lại tổng hay không. Tải lại trang, sửa thông tin không liên quan hoặc nhận lại kết quả cũ không phải một lần gia hạn.

Nếu được gia hạn, lưu hạn trước, hạn sau, lý do và định danh sự kiện gia hạn. Sự kiện gửi lại chỉ trả cùng kết quả. Không ghi một hạn mới chỉ vì thời điểm hệ thống xử lý lần lặp đã muộn hơn.

### 5.3. Chốt thứ tự quyết định khi hết hạn và tiền cùng đến

Trong cửa hàng mẫu của bài, quyết định nội bộ có thẩm quyền giữa **chấp nhận kết quả tiền để hoàn tất đơn** và **kết thúc quyền chờ thanh toán** có thứ tự duy nhất. Một trong hai kết quả thắng:

1. Kết quả tiền được chấp nhận trong quyền hợp lệ trước quyết định kết thúc: chuyển giữ sang dùng, đơn tiếp tục; tác vụ hết hạn sau đó không giải phóng quyền đã dùng.
2. Quyết định kết thúc hợp lệ xảy ra trước: quyền giữ đã giải phóng, đơn không tiếp tục; tiền thực đến sau đó được ghi nhận và xử lý hoàn theo nhánh tiền muộn, không phục hồi quyền cũ.

Quy tắc này là lựa chọn của ví dụ. Một cửa hàng khác có thể dùng thời điểm giao dịch đáng tin cậy từ bên thanh toán làm căn cứ đúng hạn, nhưng khi đó phải có cơ chế chờ/đối soát để **không cấp lại lượt trước khi biết kết quả của quyền cũ**. Không được vừa giải phóng ngay theo đồng hồ nhận thông báo, vừa cho một thông báo đến muộn hồi tố quyền đã dùng nếu điều đó vượt quỹ.

Nếu tại hạn mà trạng thái thực còn bất định, cần quy tắc xử lý riêng: tạm giữ tài nguyên trong khoảng đối soát được công bố, tạm dừng thu mới hoặc kết thúc kèm nghĩa vụ xử lý tiền muộn. Không mặc nhiên chọn kết quả thuận tiện cho từng luồng khác nhau.

## 6. Trả lại lượt: phân biệt giải phóng giữ và khôi phục quyền đã dùng

### 6.1. Giải phóng giữ chưa dùng

Khi một ý định chưa đạt sự kiện dùng, trả lại chỉ là kết thúc giữ một lần. Ví dụ: khách chủ động bỏ đơn đang chờ, hết hạn, không còn điều kiện nhận đơn và cửa hàng đã có căn cứ hủy ý định. Lượt đang giữ giảm; đã dùng ròng không thay đổi.

Nhận lỗi hiển thị hoặc một lần thanh toán thất bại chưa đủ để kết thúc mọi giữ nếu đơn vẫn cho phép thử phương thức khác trong hạn. Chính sách phải nói quyền đi cùng **đơn** hay chỉ cùng **lần thanh toán**. Trong bài mẫu, quyền theo đơn; thử thanh toán lần hai đúng hạn trên cùng đơn không giữ thêm lượt.

### 6.2. Khôi phục sau khi đã dùng

Quyền đã dùng cần một sự kiện khôi phục riêng. Không xóa dấu đã dùng để giả như giao dịch chưa từng tồn tại. Hồ sơ khôi phục phải liên kết:

- Quyền/đơn gốc và lần dùng gốc.
- Lý do được phép khôi phục, phạm vi toàn lượt hay lượng hưởng.
- Quyết định hủy/trả liên quan và phiên bản chính sách.
- Điều kiện tiên quyết như hủy toàn bộ đã được chấp nhận, không còn phần đơn thực hiện.
- Các bộ đếm được khôi phục và bộ đếm không được khôi phục.
- Mã sự kiện chống lặp, kết quả thành công/thất bại và người chịu trách nhiệm xử lý.

Nếu toàn mã và lượt khách được khôi phục nhưng chương trình đã đóng, khách vẫn không được tạo giữ mới ngoài thời gian. “Đã trả lại lượt” không có nghĩa “được gia hạn mã” hoặc “được bảo đảm lần mua sau”. Thông báo cho khách cần nói đúng điều đó.

### 6.3. Ma trận chính sách cần được duyệt

| Sự kiện | Lượt giữ trong chính sách mẫu | Lượt đã dùng trong chính sách mẫu | Tiền và hàng cần theo dõi riêng |
|---|---|---|---|
| Bỏ đơn trả trước khi chưa thu | Giải phóng đúng một lần nếu hủy hợp lệ | Không có lượt dùng để khôi phục | Kết thúc giữ hàng; kiểm tiền đến muộn |
| Một lần trả tiền thất bại, đơn còn hạn và được thử lại | Tiếp tục giữ cho cùng đơn | Chưa chuyển dùng | Không tạo đơn mới chỉ để thử trả |
| Hết hạn chờ, đã có quyết định kết thúc rõ | Giải phóng | Không tăng/giảm đã dùng | Tiền muộn không phục hồi đơn |
| Cửa hàng hủy toàn bộ trước giao vì không thể thực hiện | Nếu còn giữ thì giải phóng | Nếu đã dùng thì khôi phục một lượt theo chính sách mẫu | Theo dõi hoàn tiền đến kết quả, không nhầm khôi phục lượt với tiền đã về |
| Khách hủy toàn bộ sau khi đã dùng | Theo trạng thái thực | Không tự khôi phục trong chính sách mẫu | Chỉ hoàn khoản được chấp thuận |
| Trả một phần sau giao | Không còn giữ chờ | Không khôi phục lượt theo chính sách mẫu | Hoàn đúng thực trả phần được trả |
| Trả toàn bộ sau giao | Không còn giữ chờ | Không khôi phục lượt theo chính sách mẫu | Hoàn không vượt tiền lịch sử theo quyết định |
| Hủy/hoàn bị gửi lại | Không tác động thêm | Không khôi phục thêm | Không hoàn tiền, trả tồn hoặc cấp lượt lần hai |

Ma trận trên là lựa chọn huấn luyện, không phải khuyến nghị cứng cho mọi cửa hàng. Nếu doanh nghiệp muốn trả lại mã cho khách trả toàn bộ hoặc có lỗi vận hành, hãy sửa hợp đồng và ca nghiệm thu, chứ không để mỗi nhân viên áp một cách.

## 7. Sản phẩm mẫu: lượt cuối của mã và hai áo trong một dòng

### 7.1. Dữ kiện và hợp đồng cố định

Cửa hàng Mộc có chương trình `MOC100`, phiên bản P7, giảm cố định 100.000đ cho tiền hàng đủ điều kiện từ 900.000đ. Tập hàng hưởng gồm áo A và túi B của nhà bán S1. Tất cả giá trong ca đã là tiền hàng phải trả trước mã; không có thuế cộng riêng, phí giao, điểm hoặc nguồn thanh toán thứ hai. Giảm được phân bổ theo tỷ trọng tiền hàng; tiền nguyên đồng; phần dư dùng khóa ổn định nếu phát sinh.

- A giá 300.000đ/chiếc; B giá 400.000đ/chiếc.
- Giỏ G1 của K1 có hai A và một B: 1.000.000đ trước mã.
- Tồn đủ cho nhiều giỏ trong ca lượt cuối này, để không trộn thiếu hàng với thiếu lượt.
- Trong phạm vi ca này, giới hạn toàn mã là một lượt, chưa có lượt đang giữ hoặc đã dùng nên còn một lượt có thể cấp mới; chương trình còn đủ quỹ tài trợ cho một mức giảm 100.000đ; mỗi tài khoản tối đa một lượt.
- Cấp giữ tại chấp nhận nguyên giỏ thành đơn trả trước. Giữ 15 phút; trừ lượt khi xác nhận thu đầy đủ trong quyền hợp lệ. Một lần trả tiền thất bại không hủy đơn nếu còn hạn.
- Thời gian tạo quyền mới `[10:00, 10:30)`; quyền đã giữ được dùng hết 15 phút dù chương trình đóng lúc 10:30.
- Sau giao, trả một phần theo chính sách bảo lưu giảm của phần giữ lại; không khôi phục lượt. Hủy toàn bộ do cửa hàng không thể thực hiện trước giao thì được khôi phục một lượt đã dùng.

Các nhánh ở mục 7.4 là độc lập với kết quả cơ sở, không cộng số tiền hoặc lượt giữa các nhánh.

### 7.2. Kết quả cơ sở từ xem giỏ đến trả một áo

K1 và K2 cùng xem được mức giảm 100.000đ. Xem trước chưa giữ lượt. K1 gửi R1 lúc 10:20:00; điểm chấp nhận xác nhận đủ mọi điều kiện, giữ một lượt U1 và giữ đúng hàng, tạo O1, tổng 900.000đ, hạn quyền 10:35:00.

| Sự kiện đã xác nhận | Đang giữ | Đã dùng ròng | Có thể cấp mới | Kết quả giao dịch |
|---|---:|---:|---:|---|
| Trước R1 | 0 | 0 | 1 | Cả hai giỏ chỉ là xem trước |
| Chấp nhận R1/O1 | 1 | 0 | 0 | U1 thuộc K1/O1; yêu cầu K1 trả 900.000đ |
| K2 gửi R2 sau đó | 1 | 0 | 0 | Không cấp quyền mã cho K2; không thu theo tổng đã giảm |
| K1 gửi lại R1 cùng nội dung | 1 | 0 | 0 | Trả lại O1 và hạn 10:35:00; không tạo giữ hoặc đơn mới |
| Một lần trả tiền O1 thất bại lúc 10:23 | 1 | 0 | 0 | O1 vẫn cho thử lại trong hạn; không cấp lượt cho K2 |
| Xác nhận thu 900.000đ cho O1 lúc 10:26 | 0 | 1 | 0 | Chuyển U1 từ giữ sang dùng một lần |
| Tác vụ kiểm hết hạn chạy lúc 10:35 | 0 | 1 | 0 | Không giải phóng U1 vì nó không còn là giữ chờ |
| Sau giao, chấp thuận trả một A | 0 | 1 | 0 | Lập nghĩa vụ hoàn 270.000đ; không trả lượt |
| Nhận kết quả hoàn thành công, kể cả thông báo lặp | 0 | 1 | 0 | Một khoản hoàn 270.000đ; lượt dùng ròng vẫn bằng một |

K2 có thể được đề nghị bỏ mã và xem tổng khác nếu hàng còn và chính sách cho phép, nhưng cửa hàng không được tự chuyển R2 thành giao dịch 1.000.000đ. Khách phải xác nhận lựa chọn và tổng mới bằng một yêu cầu phù hợp.

Phân bổ tiền của O1:

| Dòng | Tiền trước mã | Giảm phân bổ | Tiền hàng thực trả | Lượng và tiền từng phần |
|---|---:|---:|---:|---|
| A × 2 | 600.000đ | 60.000đ | 540.000đ | Hai phần A, mỗi phần thực trả 270.000đ |
| B × 1 | 400.000đ | 40.000đ | 360.000đ | Một B thực trả 360.000đ |
| **Tổng** | **1.000.000đ** | **100.000đ** | **900.000đ** | **Một lượt U1 cho toàn lần mua** |

Sau trả một A và hoàn thành công 270.000đ, tiền giữ lại là A còn lại 270.000đ cộng B 360.000đ, tổng 630.000đ. Đối chiếu: `270.000 + 630.000 = 900.000đ`. Không hoàn giá niêm yết 300.000đ, không chạy lại ngưỡng 900.000đ trên phần giữ và không biến số lượng trả một thành một lượt mã được cấp lại.

### 7.3. Dấu vết cần bàn giao cho vận hành và kiểm thử

Kết quả O1 cần truy được R1, U1, K1, mã `MOC100`, P7, hai dòng với lượng và phân bổ gốc, các quỹ giữ, hạn 10:35:00, sự kiện chuyển dùng và tham chiếu khoản thu. Lần trả một A cần liên kết đúng phần lượng A, nghĩa vụ hoàn RF1 và kết quả thực 270.000đ.

Nếu bộ phận hỗ trợ chỉ thấy “mã đã hết lượt”, họ không biết O1 được bảo vệ hay chưa. Nếu chỉ thấy “đã hoàn 270.000đ”, họ cũng không biết có được khôi phục lượt không. Hai câu hỏi phải có hai dữ kiện riêng.

### 7.4. Ba nhánh độc lập để kiểm chính sách

**Nhánh A: O1 chưa thu và hết hạn.** Tới 10:35:00, quyết định kết thúc quyền được xác nhận trước mọi quyết định hoàn tất tiền. Đang giữ từ một về không, đã dùng ròng vẫn không. Vì mã đã đóng tạo mới từ 10:30, lượt không bị chiếm nữa nhưng không thể tạo giữ mới ngoài cửa sổ. Nếu tiền 900.000đ đến sau, ghi một khoản thu thực và một nghĩa vụ hoàn toàn khoản tiền muộn; không phục hồi O1/U1 và không để yêu cầu lặp tạo hai khoản hoàn.

**Nhánh B: đã thu, cửa hàng hủy toàn bộ trước giao.** Không thể thực hiện mọi dòng nên có quyết định hủy toàn bộ theo lý do được khôi phục của P7. U1 đã dùng được khôi phục đúng một lần; lượng dùng ròng giảm một. Cửa hàng theo dõi khoản hoàn 900.000đ đến khi có kết quả thực, độc lập với trạng thái lượt. Nếu mã đã đóng, không gọi việc khôi phục là gia hạn; nếu quỹ ngân sách cũng được khôi phục, phải có sự kiện riêng theo đúng mức tài trợ 100.000đ, không cộng 900.000đ vào quỹ ưu đãi.

**Nhánh C: khách bỏ một A trước khi O1 được nhận.** Giỏ mới còn A 300.000đ và B 400.000đ, tổng 700.000đ, không đạt ngưỡng mã. Không giữ lượt; mức 700.000đ cần khách xác nhận trước nhận đơn mới. Điều này khác với trả một A sau giao ở ca cơ sở, nơi tiền hoàn là 270.000đ từ lịch sử O1 và không tái xét ngưỡng như giỏ mới.

### 7.5. Sản phẩm bàn giao: bộ nghiệm thu Given–When–Then

Bộ dưới đây cùng bảng phân bổ O1 và dấu vết mục 7.3 tạo thành đầu ra hoàn chỉnh cho ca mẫu. Mỗi hàng kiểm trên dữ kiện của đúng nhánh; không cộng nhánh A hoặc B vào kết quả cơ sở. Các thời điểm dùng UTC+07:00.

| Mã | Given — điều kiện ban đầu | When — sự kiện cần phân xử | Then — kết quả phải quan sát | Bằng chứng đối chiếu |
|---|---|---|---|---|
| M01 | Còn một lượt, hàng đủ, G1 đạt ngưỡng | R1 được chấp nhận lúc 10:20 | Một O1/U1, giữ 1, dùng ròng 0, còn 0; tổng 900.000đ, hạn 10:35 | R1, phiên bản giỏ, K1, U1, O1, P7 và hạn gốc |
| M02 | U1 đã giữ lượt cuối; K2 chưa có quyền | R2 đến và K1 gửi lại R1 cùng nội dung | R2 không được cấp quyền mã và không bị thu theo tổng đã giảm; R1 trả O1, không thêm đơn/giữ và không dời hạn | Số quyền, số đơn, hạn 10:35 và lý do từ chối R2 |
| M03 | O1 còn được thử trả trong hạn, một lần thất bại 10:23 | Thu đủ 900.000đ được chấp nhận 10:26, rồi thông báo thành công lặp | Giữ 0, dùng ròng 1, còn 0; chỉ một chuyển dùng, một khoản thu thực | Tham chiếu thu gốc và một sự kiện chuyển U1 sang dùng |
| M04 | Ca cơ sở đã giao; A mỗi phần thực trả 270.000đ | Chấp thuận trả một A và sau đó nhận kết quả hoàn thành công | RF1 hoàn 270.000đ một lần, giữ lại 630.000đ; dùng ròng vẫn 1; không tái xét giỏ còn lại theo ngưỡng mới | Phần lượng A gốc, phân bổ 60.000đ của dòng A, RF1 và kết quả hoàn |
| M05 | Nhánh A chưa thu; kết thúc giữ lúc 10:35 đã thắng | Sau đó tiền thực 900.000đ đến, kể cả thông báo lặp | Không hồi sinh O1/U1; giữ 0, dùng ròng 0; một khoản thu thật và một nghĩa vụ hoàn muộn, không báo đã hoàn khi còn chờ | Quyết định kết thúc có thứ tự, tham chiếu thu, nghĩa vụ hoàn và trạng thái thực |
| M06 | Nhánh B đã dùng U1, chưa giao; chương trình đã đóng cấp mới; lý do hủy toàn bộ được P7 cho khôi phục | Cửa hàng xác nhận hủy rồi gửi lại cùng quyết định | Khôi phục đúng 1 lần, dùng ròng 0; hoàn 900.000đ theo dõi riêng; không cấp mới ngoài cửa sổ đã đóng | Quyết định hủy, sự kiện khôi phục liên kết U1, trạng thái hoàn, cửa sổ mã |

### 7.6. Vì sao chọn cách thiết kế này?

1. **Giữ tại lúc nhận nguyên giỏ, không giữ khi xem trước:** Mộc chỉ hứa quyền khi đồng thời chấp nhận hàng và tổng 900.000đ. Khách có thể so giá mà không chiếm lượt, còn người được nhận đơn không bị người khác lấy mất lượt trong hạn đã hứa.
2. **Quyền gắn O1, không gắn mỗi lần thử trả:** Một lỗi lúc 10:23 không phủ nhận cam kết của đơn còn hạn. Giữ U1 và hạn gốc giúp thử lại mà không cấp trùng quyền hoặc kéo dài thời gian bằng tải lại trang.
3. **Giữ lịch sử phân bổ theo phần số lượng:** Hai A cùng dòng vẫn có hai phần thực trả 270.000đ. Nhờ đó RF1 không hoàn nhầm giá niêm yết 300.000đ và không xóa mức giảm hợp lệ của B khi chỉ trả một A.
4. **Tách hoàn tiền, khôi phục lượt và cửa sổ tạo mới:** Nhánh B có thể khôi phục lượt trong khi hoàn tiền còn chờ, nhưng mã đã đóng vẫn không tạo quyền mới. Nhánh A có thể nhận tiền thật mà không phục hồi quyền cũ; vận hành phải xử lý nghĩa vụ tiền thay vì âm thầm nhận lại đơn đã hết hạn.

## 8. Phân xử tranh lượt, tranh hàng và yêu cầu gửi lại

### 8.1. Hai khách tranh lượt cuối

Điều kiện nghiệm thu không phải cả hai đều nhận thông báo “mã hợp lệ”. Với một lượt còn lại, tổng quyền đang giữ cộng đã dùng ròng phát sinh từ hai yêu cầu chỉ được bằng một. Người thắng có một quyền truy được; người thua nhận lý do hiện tại và lựa chọn tiếp theo, không bị thu sai tổng.

Một kết quả kiểm từ trước không được dùng để cấp quyền mà không phân xử lại tại nơi quyết định. Người thua không được lấy quyền bằng cách gửi lại cùng thông tin dưới một mã yêu cầu mới nếu quỹ vẫn bằng không.

### 8.2. Cùng khách mở hai giỏ

Nếu mỗi tài khoản tối đa một lượt, hai giỏ khác nhau của cùng K1 cũng phải tranh giới hạn cá nhân, kể cả toàn mã còn nhiều lượt. Nếu một giỏ đã giữ hợp lệ, giỏ còn lại không được coi K1 “chưa dùng nên vẫn có lượt”. Hạn mức phải tính cả quyền đang giữ đúng phạm vi.

Nếu cửa hàng cho chuyển quyền sang giỏ khác, đó là một thao tác thay thế được kiểm soát: kiểm lại nội dung, giá, ngưỡng, hàng và hạn; không để hai giỏ cùng giữ trong khoảng chuyển hoặc tự lấy lại quyền của đơn đã được nhận.

### 8.3. Tranh chiếc cuối là một ca độc lập

Đổi dữ kiện cho ca độc lập: còn hai lượt mã, tồn A đủ, nhưng chỉ còn một B hợp lệ. Mỗi khách có giỏ hai A và một B, đều có 1.000.000đ trước mã nên đạt ngưỡng 900.000đ. Chỉ tối đa một đơn nhận được B. Yêu cầu thua không được giữ một lượt mã treo hoặc chiếm ngân sách cho đơn không được nhận. Nếu thao tác giữ trung gian đã xảy ra, phải có kết quả bù trừ truy được; tác vụ bù trừ chạy lặp không cộng thêm lượt.

Cần cả ca hai khách tranh lượt khi hàng đủ và ca tranh hàng khi lượt đủ. Một ca vừa thiếu mọi thứ có thể che lỗi: hệ thống từ chối vì hết hàng nhưng vẫn cấp trùng lượt, hoặc từ chối vì hết lượt nhưng lại giữ tồn không được giải phóng.

### 8.4. Cùng mã yêu cầu và khác nội dung

- Cùng mã, cùng nội dung: trả kết quả cũ có liên kết tới trạng thái hiện tại, không giữ thêm, không dời hạn và không trừ thêm.
- Cùng mã, đổi số lượng/mã giảm/khách/phương thức làm thay đổi giao dịch: phát hiện xung đột nội dung; không chấp nhận như lần cũ.
- Mã mới cho một lần mua mới: đánh giá theo trạng thái hiện hành, không thừa hưởng quyền của mã yêu cầu cũ.
- Phản hồi cũ tới sau khi khách đổi giỏ: không được ghi đè quyền/tổng đang hiển thị cho phiên bản mới.

Đơn vị chống lặp không chỉ có ở bước tạo đơn. Chuyển dùng, giải phóng, khôi phục và hoàn tiền đều cần nhận diện cùng một sự kiện nghiệp vụ, dù mỗi lớp có tham chiếu riêng.

## 9. Hủy từng phần, trả hàng và thay đổi quyền sau cam kết

### 9.1. Quyền cấp đơn không chia theo phần tiền hoàn

Nếu mã tính một lượt cho một đơn, hủy một trong ba dòng không mặc nhiên khôi phục một phần lượt. Phải hỏi: phần đơn còn tiếp tục có giữ lợi ích của mã không; chính sách có thu hồi/bảo lưu lợi ích; khi nào đơn được coi là hủy toàn bộ; và sự kiện nào đủ làm khôi phục?

Với chính sách mẫu, một A bị cửa hàng hủy nhưng A còn lại và B tiếp tục thì không khôi phục lượt U1. Khoản hoàn cho A vẫn là phần thực trả lịch sử được quyết định, không thể vừa bảo lưu lợi ích cho phần còn lại vừa tự cấp lại toàn lượt nếu chính sách không cho phép. Nếu doanh nghiệp muốn cấp phiếu bù mới cho khách, đó là quyền lợi bù riêng, không phải xóa lịch sử U1.

### 9.2. Nhiều yêu cầu trả không được kích hoạt khôi phục nhiều lần

Khách có thể trả từng phần ở nhiều thời điểm. Phải đối chiếu số lượng đã giao, đã chấp thuận trả, nghĩa vụ hoàn đang chờ và hoàn lũy kế. Một thông báo trả lần hai không phải bằng chứng rằng toàn đơn đã được trả nếu còn hàng giữ lại.

Nếu chính sách chỉ khôi phục khi trả toàn bộ, cần một điều kiện tổng hợp có thể kiểm: toàn bộ lượng trong phạm vi đã đạt sự kiện được chọn, không còn nhánh trả bị từ chối và quyền chưa được khôi phục trước đó. Chỉ định “sau hoàn toàn bộ” cũng chưa đủ nếu có phí không hoàn hoặc nhiều nguồn tiền; phải chọn rõ toàn bộ **hàng trong phạm vi** hay toàn bộ **tiền đủ điều kiện**.

### 9.3. Không dùng thời điểm hoàn thành công như câu trả lời mặc định

Có cửa hàng muốn khôi phục lượt ngay khi hủy được duyệt; có nơi đợi kết quả hoàn. Cần cân nhắc việc khách bị chặn mua lại trong lúc đợi tiền, rủi ro dùng thêm quyền khi hủy chưa chắc chắn và phạm vi các nghĩa vụ đang mở. Sau khi chọn, thể hiện rõ:

- Nếu khôi phục trước tiền về, thông báo “lượt đã được khôi phục, tiền đang xử lý”, không nói hoàn tất mọi việc.
- Nếu đợi tiền về, trạng thái lượt vẫn chưa rảnh và cần theo dõi tới kết quả, không để tác vụ khác cấp lại sớm.
- Nếu khoản hoàn đang chưa rõ kết quả, không tạo một lần hoàn mới hoặc khôi phục lại chỉ vì hết thời gian chờ ở giao diện.

Tồn của hàng nhận lại cũng độc lập: tiền được hoàn hoặc lượt được khôi phục không chứng minh hàng đã qua kiểm tra và được bán lại.

## 10. Hồ sơ bàn giao, bảng quyết định và vận hành đối soát

### 10.1. Hồ sơ của một quyền sử dụng

| Nhóm dữ liệu | Nội dung cần lưu để giải thích |
|---|---|
| Định danh | Quyền, ý định mua/đơn, khách chịu hạn mức, mã, chương trình và phiên bản |
| Phạm vi được hưởng | Dòng, biến thể, nhà bán, phần lượng, cơ sở xét và số tiền giảm phân bổ |
| Tài nguyên | Quỹ lượt toàn mã, quỹ khách, quỹ chương trình, ngân sách nếu có; lượng chiếm từng quỹ |
| Thời gian | Thời điểm cấp, hạn, cửa sổ tạo mới, sự kiện gia hạn hợp lệ và múi giờ |
| Vòng đời | Trạng thái, sự kiện tạo/chuyển dùng/kết thúc/khôi phục, lý do và thứ tự quyết định |
| Liên kết tiền | Nghĩa vụ phải thu, lần thu xác nhận, nghĩa vụ hoàn, tham chiếu và kết quả thực |
| Chống lặp và bằng chứng | Mã yêu cầu, nội dung đối chiếu, kết quả cũ, liên kết sự kiện gốc và phiên bản chính sách |

Không lưu dư dữ liệu cá nhân chỉ để chống lặp. Cần định danh đủ để nối đúng người/quyền trong phạm vi nghiệp vụ; quyền xem dữ liệu hỗ trợ và nhật ký phải phù hợp với công việc vận hành.

### 10.2. Luồng quyết định tổng quát

```mermaid
flowchart TD
    A["Nhận yêu cầu của một ý định mua"] --> B{"Cùng mã và nội dung đã có kết quả?"}
    B -->|"Có"| C["Trả kết quả cũ; không gia hạn hoặc giữ thêm"]
    B -->|"Mã cũ, nội dung khác"| D["Báo xung đột; không tạo tác động mới"]
    B -->|"Yêu cầu mới"| E["Kiểm quyền, phiên bản giỏ, hàng và các quỹ"]
    E --> F{"Đủ căn cứ và giữ được toàn quyền bắt buộc?"}
    F -->|"Không"| G["Không nhận tổng đã giảm; kết thúc giữ trung gian nếu có"]
    F -->|"Có"| H["Nhận đơn, lưu giữ lượt và hạn"]
    H --> I{"Sự kiện nào thắng theo hợp đồng?"}
    I -->|"Đủ điều kiện dùng"| J["Chuyển giữ sang dùng một lần"]
    I -->|"Kết thúc giữ hợp lệ"| K["Giải phóng giữ; xử lý tiền muộn riêng"]
    I -->|"Chưa rõ"| L["Đối soát cùng quyền; chưa cấp lại"]
    L --> I
    J --> M{"Có quyết định được khôi phục sau dùng?"}
    M -->|"Không"| N["Giữ lịch sử; hoàn phần tiền hợp lệ nếu có"]
    M -->|"Có"| O["Khôi phục đúng phạm vi một lần; tiền và tồn theo dõi riêng"]
```

Luồng không quy định rằng mọi loại đơn đều chờ thu tiền để dùng mã. Nhãn “đủ điều kiện dùng” phải được thay bằng sự kiện cụ thể của từng hợp đồng, như trả trước hoặc COD ở mục 4.

### 10.3. Bảng quyết định rút gọn

| Mã | Điều kiện đã kiểm chứng | Kết quả về lượt |
|---|---|---|
| L01 | Khách mới xem mức giảm trong giỏ | Chưa giữ, chưa dùng; nhãn chỉ là xem trước |
| L02 | Nhận đơn trả trước, mọi quỹ/hàng đủ | Giữ một quyền có hạn cho đúng đơn |
| L03 | Còn mã toàn cục nhưng khách đã có một giữ hợp lệ đạt trần cá nhân | Không cấp quyền thứ hai |
| L04 | Tiền đủ được chấp nhận trong quyền hợp lệ | Chuyển giữ sang dùng, không chiếm thêm |
| L05 | Một lần thanh toán thất bại nhưng đơn vẫn được thử lại trong hạn | Giữ nguyên cùng quyền; không trừ hay giải phóng thêm |
| L06 | Kết thúc chờ đã thắng, sau đó tiền đến | Không phục hồi quyền; xử lý tiền muộn theo đúng nghĩa vụ |
| L07 | Hủy giữ được xác nhận và sự kiện lặp | Giải phóng một lần |
| L08 | Hủy toàn bộ do cửa hàng, thuộc lý do khôi phục sau dùng | Khôi phục một lượt theo chính sách; lưu lịch sử dùng gốc |
| L09 | Trả một phần sau giao trong chính sách mẫu | Không khôi phục lượt; hoàn tiền bám phân bổ gốc |
| L10 | Chương trình đóng, quyền giữ cũ còn được bảo lưu | Không cấp mới, vẫn xử lý quyền cũ đúng hạn |
| L11 | Kết quả chấp nhận hoặc tiền còn chưa rõ | Tra cùng tham chiếu, giữ trạng thái có trách nhiệm; không tạo việc mới để đoán |
| L12 | Cùng mã yêu cầu, khác lượng/mã/khách làm thay đổi giao dịch | Xử lý xung đột nội dung, không nhân đôi quyền |

Đối soát định kỳ cần tìm các giữ quá hạn chưa có kết luận, đơn đã dùng nhưng còn tính cả giữ, khôi phục không có nguồn, quyền đã giải phóng nhưng đơn vẫn tiếp tục dùng mã, hoặc hoàn tiền bị gọi nhầm là khôi phục ngân sách. Sửa sai phải là sự kiện điều chỉnh có bằng chứng; không sửa tay bộ đếm để tổng “trông hợp lý” rồi mất liên kết giao dịch.

## 11. Tiêu chí nghiệm thu có thể quan sát

1. **Xem trước không chiếm lượt:** Hai khách cùng áp mã tại giỏ khi còn một lượt. Trước điểm giữ đã chọn, bộ đếm không đổi và giao diện không tuyên bố cả hai đã được bảo đảm quyền.
2. **Giữ tại đúng điểm:** Khi nhận nguyên giỏ hợp lệ theo R1, tạo đúng một quyền cho đúng khách/đơn, lưu hạn, quỹ chiếm và tổng được xác nhận.
3. **Lượt cuối:** Hai yêu cầu mới cùng tranh một lượt khi hàng đủ. Chỉ một quyền được giữ hoặc đã dùng; bên thua không bị thu theo tổng đã giảm.
4. **Hạn mức cá nhân:** Cùng khách mở hai giỏ trong khi toàn mã còn nhiều lượt. Giữ ở giỏ thứ nhất được tính vào trần cá nhân, không cấp quyền vượt giới hạn ở giỏ thứ hai.
5. **Chiếc cuối:** Khi lượt đủ nhưng chỉ còn một đơn vị hàng, tối đa một đơn được nhận; yêu cầu thua không để lượt/ngân sách bị chiếm treo.
6. **Gửi lại:** Gửi lại R1 cùng nội dung trả O1 cùng quyền U1 và hạn ban đầu; số đơn, lượng giữ, lượt và khoản thu không tăng.
7. **Xung đột nội dung:** Dùng R1 nhưng đổi số lượng hoặc mã giảm. Hệ thống nhận diện xung đột, không coi phần đổi là nội dung đã được chấp nhận.
8. **Chuyển dùng:** Khi xác nhận thu đủ cho O1 đúng hợp đồng, đang giữ giảm một và đã dùng ròng tăng một trong cùng kết quả nghiệp vụ; khả năng cấp mới không tăng hoặc giảm thêm.
9. **Thông báo tiền lặp:** Nhận cùng kết quả thanh toán thành công nhiều lần không trừ thêm lượt, không trừ thêm quỹ và không thu thêm tiền.
10. **Thử thanh toán lại trong hạn:** Một lần thanh toán thất bại khi O1 vẫn cho thử lại không tạo quyền mới và không giải phóng U1 ngoài chính sách.
11. **Biên thời gian:** Theo cửa sổ mẫu, yêu cầu mới tại 10:30:00 không được cấp; quyền 10:29:59 được bảo lưu tới 10:44:59, và gửi lại không gia hạn.
12. **Hết hạn sau dùng:** Tác vụ hết hạn chạy sau khi U1 đã chuyển dùng không giải phóng U1 hoặc cấp lượt cho khách khác.
13. **Tiền muộn:** Nếu kết thúc giữ đã thắng trước kết quả tiền, ghi khoản tiền thật đến nhưng không phục hồi đơn; một nghĩa vụ hoàn được xử lý tới kết quả, không lặp do thử lại.
14. **Hủy giữ lặp:** Cùng quyết định hủy đơn chưa dùng đến nhiều lần chỉ giải phóng một lượt và đúng phần giữ hàng/ngân sách; không làm số có thể cấp mới vượt giới hạn.
15. **Khôi phục sau dùng:** Hủy toàn bộ do cửa hàng trước giao theo P7 tạo đúng một khôi phục liên kết U1. Lặp sự kiện không tăng thêm quyền; chương trình đóng vẫn không cho cấp mới.
16. **Trả một phần:** O1 đã thu 900.000đ, trả một A được chấp thuận. Nghĩa vụ hoàn là 270.000đ, phần giữ 630.000đ; lượt dùng ròng vẫn một theo chính sách mẫu.
17. **COD và đổi phương thức:** Đơn COD dùng ở nhận đơn theo hợp đồng riêng; đổi từ trả trước sang COD không tạo hai quyền. Nếu điều kiện mã thay đổi, phải xác nhận lại tổng và xử lý khoản tiền cũ đúng tham chiếu.
18. **Bằng chứng và trạng thái:** Một quyền bất định có tham chiếu và người theo dõi, không bị gọi là rảnh. Hoàn chưa xác nhận không hiện đã hoàn; khôi phục lượt không tự đồng nghĩa tiền về hoặc hàng bán lại được.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả có thể thấy | Cách sửa trong đặc tả |
|---|---|---|
| Nhập mã là đã dùng vĩnh viễn | Bỏ giỏ làm mất lượt, khách không mua được dù chưa có đơn | Tách xem trước, giữ và dùng; chọn sự kiện rõ |
| Chỉ đếm đã dùng, bỏ qua đang giữ | Hai giỏ cùng khách hoặc hai khách cùng nhận lượt cuối | Tính cả quyền giữ hợp lệ ở đúng quỹ |
| Chuyển dùng bằng cách tăng bộ đếm mà không bỏ giữ | Một đơn chiếm hai lượt | Thiết kế chuyển trạng thái bảo toàn tổng lượng bị chiếm |
| Xóa giữ rồi mới ghi dùng ở một kết quả khác | Lượt bị cấp lại trong khoảng trống | Bảo vệ chuyển quyền như một quyết định nghiệp vụ thống nhất |
| Tải lại trang làm hạn tăng 15 phút | Khách có thể giữ lượt vô hạn bằng gửi lại | Hạn gắn quyền gốc; gia hạn là sự kiện riêng có điều kiện |
| Hết hạn mã thì hủy mọi đơn đang chờ | Phá quyền đã được hứa bảo lưu | Tách cửa sổ cấp mới và hạn của quyền cũ |
| Một lần thanh toán thất bại là giải phóng mọi giữ | Đơn thử trả lại vẫn dùng tổng giảm nhưng quyền đã cấp cho người khác | Gắn quyền vào đơn hoặc lần trả theo hợp đồng, không suy từ lỗi một bước |
| Callback đến muộn luôn được hồi tố sau khi đã cấp lại lượt | Hai đơn cùng dùng một quyền khan hiếm | Chốt quy tắc phân xử và cơ chế đối soát trước khi giải phóng |
| Hoàn tiền tự động trả lượt | Khách trả một phần vẫn hưởng giảm còn lại và có thêm lượt ngoài chính sách | Tách chính sách hoàn, khôi phục lượt và ngân sách |
| Cộng tiền hoàn vào quỹ tài trợ | Quỹ ưu đãi tăng sai theo tiền hàng của khách | Khôi phục đúng thành phần tài trợ được duyệt, không dùng tổng hoàn |
| Xóa dấu dùng để sửa bộ đếm | Không giải thích được ai đã hưởng và vì sao được dùng lại | Lưu sự kiện khôi phục liên kết lần dùng gốc |
| Timeout nghĩa là chưa có tác động nên tạo yêu cầu mới | Trùng giữ, đơn, khoản thu hoặc hoàn | Tra và đối soát cùng ý định/tham chiếu trước khi tạo tác động mới |

## Bài thực hành

### Bài 1. Chọn mốc và đối chiếu bộ đếm

Một mã có giới hạn toàn mã hai lượt và mỗi tài khoản một lượt. Chưa có lượt đã dùng hoặc đang giữ lúc bắt đầu. Giỏ chỉ xem trước, giữ tại nhận đơn trả trước; dùng khi xác nhận thu đủ; một lần trả tiền thất bại không hủy đơn nếu còn hạn. Mỗi quyền giữ 10 phút; không có giới hạn ngân sách khác và hàng đủ. Các sự kiện theo thứ tự có thẩm quyền:

1. 09:00 K1 áp mã ở hai giỏ G1 và G2 nhưng chưa gửi nhận đơn.
2. 09:01 nhận G1 thành O1, giữ U1 tới 09:11.
3. 09:02 K1 gửi nhận G2; 09:03 K2 gửi nhận G3 thành O2, giữ U2 tới 09:13.
4. 09:04 một lần trả tiền O1 thất bại nhưng đơn được thử lại.
5. 09:05 O2 xác nhận thu đủ; 09:06 nhận lại cùng thông báo thành công.
6. 09:11 quyết định kết thúc O1/U1 thắng, chưa có tiền cho O1; 09:12 cùng sự kiện hết hạn U1 đến lại.

Yêu cầu:

1. Lập bảng đang giữ, đã dùng ròng và có thể cấp mới sau từng nhóm sự kiện.
2. Giải thích kết quả cho G2 của K1 và vì sao không lấy “chưa thanh toán” làm bằng chứng còn lượt riêng.
3. K1 gửi lại yêu cầu nhận G1 lúc 09:07 có được dời hạn tới 09:17 không?
4. Nếu tiền của O1 đến sau khi kết thúc U1, cần theo dõi điều gì và có tự phục hồi U1 không?

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Sau bước 1: giữ 0, dùng ròng 0, có thể cấp mới 2. Sau nhận O1: 1, 0, 1. G2 bị từ chối quyền do trần cá nhân nên không đổi; sau nhận O2: 2, 0, 0. O1 thất bại một lần vẫn là 2, 0, 0. O2 dùng: 1, 1, 0; thông báo lặp không đổi. U1 kết thúc: 0, 1, 1; sự kiện hết hạn lặp vẫn 0, 1, 1.
2. U1 đã chiếm trần cá nhân của K1 dù chưa chuyển dùng. G2 không được cấp quyền thứ hai; việc toàn mã lúc 09:02 còn một không bỏ qua quỹ cá nhân.
3. Không. Cùng yêu cầu/cùng nội dung nhận lại O1/U1 và hạn 09:11. Gia hạn chỉ được thực hiện nếu có một hợp đồng và sự kiện gia hạn riêng, không được tự sinh từ gửi lại.
4. Ghi đúng khoản thu thực, không phục hồi U1/O1 sau khi quyết định kết thúc đã thắng. Theo chính sách tiền muộn cần một nghĩa vụ xử lý/hoàn liên kết đúng khoản thu, theo dõi tới xác nhận thực và chống hoàn lặp. Không đánh dấu đã hoàn ngay khi mới phát lệnh.

</details>

### Bài 2. Hoàn một chiếc khác với khôi phục một lượt

Đơn O8 gồm ba A giá 200.000đ/chiếc và một B giá 400.000đ, tổng trước mã 1.000.000đ. Mã giảm cố định 100.000đ đã được giữ rồi dùng một lần khi thu thành công 900.000đ. Mã áp dụng cho cả A/B, phân bổ theo tỷ trọng tiền hàng; không có thuế, phí hoặc nguồn tiền khác. Giảm của A chia đều được cho ba chiếc. Chính sách bảo lưu giảm cho phần giữ lại khi trả sau giao; không khôi phục lượt khi trả một phần hoặc toàn bộ sau giao. Riêng hủy toàn bộ trước giao do cửa hàng không thể thực hiện thì được khôi phục đúng một lượt đã dùng. Chương trình đã đóng cấp quyền mới trước các sự kiện sau.

Các nhánh độc lập:

- Nhánh R: đã giao đủ, khách được chấp thuận trả một A, sau đó nhận xác nhận hoàn thành công; thông báo thành công gửi lại.
- Nhánh C: chưa giao hàng, cửa hàng được duyệt hủy toàn bộ theo lý do được khôi phục; khoản hoàn còn đang xử lý.

Yêu cầu:

1. Tính phân bổ giảm, thực trả mỗi chiếc A và tiền của B.
2. Ở R, tính nghĩa vụ hoàn và phần tiền giữ lại; nêu ảnh hưởng lên lượt.
3. Ở C, nêu số lượt được khôi phục và trạng thái tiền; có được nói khách chắc chắn dùng lại mã không?
4. Nếu một nhân viên cộng 900.000đ vào ngân sách chương trình từ nhánh C, cần chỉ ra sai ở đâu?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. A tổng 600.000đ nhận giảm 60.000đ, thực trả 540.000đ; mỗi A thực trả 180.000đ. B nhận giảm 40.000đ, thực trả 360.000đ. Tổng thực trả 900.000đ, một lượt mã.
2. Hoàn đúng một A 180.000đ, còn giữ hai A 360.000đ cộng B 360.000đ bằng 720.000đ. Đối chiếu 180.000 + 720.000 = 900.000đ. Lượt dùng ròng không thay đổi; nhận lại cùng kết quả hoàn không hoàn hoặc khôi phục thêm.
3. Theo giả định, khôi phục một lượt liên kết lần dùng O8 đúng một lần. Tiền đang xử lý phải nói đang xử lý, chưa gọi là đã hoàn. Chương trình đã đóng cấp mới nên khôi phục không bảo đảm được dùng lại, không gia hạn mã và không phục hồi đơn.
4. 900.000đ là tiền khách đã trả và cần được xử lý theo nghĩa vụ hoàn, không phải mức tài trợ. Nếu chính sách có khôi phục ngân sách ưu đãi, phải xét đúng khoản tài trợ 100.000đ và điều kiện khôi phục riêng; không suy từ tiền hoàn, cũng không tự đổi chính sách ngân sách chỉ vì lượt đã được khôi phục.

</details>

### Bài 3. Thiết kế ca cho cửa sổ đóng, chiếc cuối và gửi lại

Một cửa hàng cho mã `END20` giảm 20.000đ cho một B có giá 200.000đ. Không có phí hoặc thuế cộng riêng. Cửa sổ tạo giữ `[14:00, 14:10)` UTC+07:00; giữ tại nhận đơn trả trước, có hạn 5 phút kể từ lúc nhận; quyền cũ vẫn được dùng đến hạn riêng dù cửa sổ tạo giữ đã đóng. Dùng khi xác nhận thu đủ trong quyền hợp lệ theo quyết định có thẩm quyền. Không được nhận đơn nếu không giữ được hàng và quyền mã. Khôi phục sau dùng chỉ khi hủy toàn bộ trước giao do cửa hàng. Mọi dữ kiện sau là các ca độc lập, không cộng tài nguyên giữa các ca:

- Ca T: hàng/lượt đều đủ, R1 được nhận lúc 14:09:30; cùng yêu cầu gửi lại 14:11:00. Khách khác tạo yêu cầu mới đúng 14:10:00.
- Ca S: hai lượt mã còn rảnh nhưng chỉ còn một B. Hai khách cùng gửi đặt một B.
- Ca U: O1 đã được nhận 180.000đ, phản hồi nhận đơn bị mất nên khách gửi lại cùng R1/cùng nội dung; sau đó gửi R1 nhưng đổi số lượng thành hai B.
- Ca P: quyền O1 đã kết thúc theo quyết định có thẩm quyền; tiền thực đến 180.000đ sau đó và kết quả tiền được gửi hai lần.

Yêu cầu:

1. Nêu hạn của R1 trong T, kết quả lần gửi lại và yêu cầu mới ở mốc đóng.
2. Viết kết quả nghiệm thu cho S, gồm cả tài nguyên của người thua.
3. Nêu hai phản hồi khác nhau trong U và các tác động tuyệt đối không được lặp.
4. Nêu kết quả đơn, lượt và tiền của P; đề xuất bằng chứng cần thu để kiểm thử.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Hạn R1 là 14:14:30; gửi lại lúc 14:11 trả quyền cũ, không dời thành 14:16. Yêu cầu mới đúng 14:10 không được tạo giữ, dù có lượt rảnh. Phải lưu thời gian và quyền gốc để phân biệt hai kết quả.
2. Tối đa một O1/O2 nhận được B và một quyền mã tương ứng. Bên thua không bị thu 180.000đ theo một đơn không được nhận; lượt/ngân sách giữ trung gian nếu có phải được kết thúc đúng một lần. Đối chiếu tổng tồn cam kết bằng một, tổng giữ/dùng mã phát sinh từ đơn thắng bằng một; lượt còn lại không bị treo vì đơn thua.
3. R1/cùng nội dung trả kết quả O1 có thể truy được và trạng thái hiện tại; không tạo thêm đơn, giữ hàng, giữ lượt, gia hạn hoặc khoản thu. R1/khác lượng là xung đột nội dung, không được mượn kết quả cũ để nhận lượng tăng. Muốn đổi mua cần một thao tác mới hợp lệ, có giá/tồn/quyền được kiểm lại.
4. Không phục hồi O1 hoặc quyền cũ. Ghi một khoản tiền thực 180.000đ, một nghĩa vụ hoàn tiền muộn theo hợp đồng; chỉ ghi đã hoàn khi có kết quả xác nhận. Bằng chứng gồm thứ tự quyết định kết thúc, R1/U1/O1, hạn cũ, tham chiếu khoản thu, nghĩa vụ hoàn và kết quả lặp. Lặp thông báo tiền không chuyển quyền sang dùng, không giữ lại hàng đã giải phóng và không tạo hai khoản hoàn.

</details>

### Bài 4. Tổng hợp hồ sơ đối soát nhiều quỹ và khoản hoàn thất bại

Cửa hàng có mã `AUD100`, giảm cố định 100.000đ cho giỏ A/B từ 900.000đ. A giá 300.000đ/chiếc, B giá 400.000đ/chiếc; phân bổ theo tỷ trọng tiền hàng, không có phí, thuế hoặc nguồn tiền khác. Toàn mã tối đa ba lượt, mỗi tài khoản một lượt; ngân sách tài trợ 200.000đ. Mỗi đơn đủ điều kiện giữ 100.000đ ngân sách cùng một lượt. Giữ tại chấp nhận nguyên giỏ trả trước; dùng khi thu đủ được xác nhận; chuyển giữ thành dùng không chiếm thêm quỹ. Cửa sổ tạo mới `[16:00, 17:00)` UTC+07:00; quyền giữ 10 phút, không tự gia hạn từ gửi lại. Hàng đủ cho các đơn nêu dưới đây.

Chính sách của bài: trả hàng sau giao không khôi phục lượt và không hoàn ngân sách tài trợ; hoàn tiền theo thực trả của phần lượng gốc. Đơn chưa thu được kết thúc có thẩm quyền thì giải phóng phần lượt/ngân sách đang giữ một lần. Khoản hoàn thất bại đã được xác minh không được báo là thành công; muốn thử lại phải theo cùng nghĩa vụ, xác nhận lần cũ không còn tác động và định danh lần xử lý để không chi trả hai lần.

Tại 16:20, hồ sơ có thẩm quyền cho biết:

| Hồ sơ | Sự kiện đã xác nhận | Lượt và ngân sách gốc |
|---|---|---|
| O11/K1/U11 | Giỏ hai A và một B được nhận lúc 16:05; đã thu 900.000đ lúc 16:08, đã giao | U11 đã dùng một lần; ngân sách đã dùng 100.000đ |
| RF11 thuộc O11 | Chấp thuận trả một A; lần hoàn đã xác minh thất bại, chưa có khoản hoàn thành công | Chưa khôi phục lượt hoặc ngân sách; phân bổ gốc vẫn còn |
| O12/K2/U12 | Cùng giỏ hai A và một B, nhận 16:15, hạn 16:25; kết quả một lần trả tiền chưa rõ, chưa có quyết định kết thúc | U12 vẫn giữ một lượt và 100.000đ ngân sách |

Báo cáo đề xuất lại ghi “còn hai lượt và 100.000đ ngân sách”, đánh dấu RF11 “đã hoàn”, rồi đề nghị nhận thêm O13 của K3 với cùng giỏ lúc 16:20. Không có điều chỉnh giới hạn, đơn khác hoặc giao dịch nào ngoài hồ sơ trên.

Yêu cầu:

1. Lập bảng đúng tại 16:20 cho toàn mã và ngân sách: giới hạn, đang giữ, đã dùng ròng, còn có thể cấp. Nêu quyền còn lại riêng của K1 và K2.
2. Chỉ ra hai phép bỏ sót trong số liệu báo cáo, kết luận có thể nhận O13 theo tổng đã giảm tại 16:20 không và giải thích quỹ nào chặn.
3. Tính nghĩa vụ hoàn RF11, phần tiền giữ lại nếu sau này hoàn thành công và trạng thái phải hiển thị hiện tại; nêu điều kiện chống hoàn trùng khi thử xử lý lại.
4. Nhánh tiếp diễn: tới 16:25, quyết định kết thúc U12 thắng trước mọi kết quả tiền, không có tiền thực cho O12. Sau giải phóng và sự kiện kết thúc lặp, tính lại hai quỹ. Nếu K3 gửi yêu cầu mới hợp lệ lúc 16:26, tính trạng thái sau khi nhận O13.
5. Viết hai tiêu chí Given–When–Then đủ bằng chứng để nghiệm thu báo cáo đa quỹ và khoản hoàn thất bại; không chỉ kiểm một nhãn giao diện.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. Toàn mã: giới hạn 3, giữ 1 (U12), dùng ròng 1 (U11), còn `3 − 1 − 1 = 1`. Ngân sách: giới hạn 200.000đ, giữ 100.000đ, đã dùng ròng 100.000đ, còn 0đ. K1 đã dùng một và K2 đang giữ một nên cả hai đều còn 0 lượt riêng; chưa thanh toán xong không làm K2 có thêm quyền.
2. Báo cáo bỏ U12 khỏi phần chiếm lượt nên báo thừa một lượt, đồng thời bỏ 100.000đ ngân sách U12 đang giữ nên báo thừa ngân sách. K3 còn trần cá nhân và toàn mã còn một nhưng ngân sách bằng 0, vì vậy không nhận O13 ở tổng 900.000đ. Không dùng việc tiền O12 chưa rõ để tự giải phóng, cũng không âm thầm đổi tổng O13 thành 1.000.000đ.
3. Dòng A 600.000đ được giảm 60.000đ, thực trả 540.000đ; một A thực trả 270.000đ. RF11 còn nghĩa vụ 270.000đ; nếu hoàn thành công thì tiền giữ lại là 630.000đ. Hiện tại phải ghi lần hoàn thất bại và nghĩa vụ chưa hoàn tất, không ghi đã hoàn. Không khôi phục lượt hay ngân sách theo chính sách sau giao. Trước khi thử lại, xác minh trạng thái lần cũ; mọi lần xử lý nối cùng RF11 và khoản thu gốc, có định danh chống lặp riêng phù hợp. Chỉ một kết quả chi trả thực được ghi nhận cho nghĩa vụ này, không phát lệnh mới chỉ vì chờ lâu hoặc mất phản hồi.
4. Kết thúc U12 giải phóng giữ một lần: toàn mã giữ 0, dùng ròng 1, còn 2; ngân sách giữ 0đ, dùng 100.000đ, còn 100.000đ. Thông báo kết thúc lặp không thay đổi. Lúc 16:26 còn trong cửa sổ, K3 có trần cá nhân và hàng đủ nên O13 hợp lệ có thể giữ một lượt và 100.000đ: toàn mã giữ 1, dùng ròng 1, còn 1; ngân sách giữ 100.000đ, dùng 100.000đ, còn 0đ. Sự kiện kết thúc U12 đến lại sau đó không được giải phóng giữ mới của O13.
5. Ca thứ nhất: **Given** hồ sơ U11 đã dùng và U12 đang giữ chưa kết luận tại 16:20, **When** xuất báo cáo hoặc K3 yêu cầu nhận đơn, **Then** báo toàn mã còn 1 nhưng ngân sách 0đ, không cấp O13; đối chiếu U11/U12, quỹ và tham chiếu tiền thay vì chỉ đọc nhãn “còn mã”. Ca thứ hai: **Given** RF11 có nghĩa vụ 270.000đ và lần hoàn được xác minh thất bại, **When** kết quả thất bại bị gửi lặp, **Then** không tăng tiền đã hoàn, không khôi phục lượt/ngân sách và không sinh nghĩa vụ mới; đối chiếu RF11, lần xử lý, tham chiếu thu gốc và lịch sử chi trả thực.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lượt đang giữ phải tham gia kiểm trần “mỗi khách một lần”, dù khách chưa thanh toán thành công?
2. Chuyển một lượt từ đang giữ sang đã dùng làm số có thể cấp mới thay đổi thế nào? Dấu hiệu nào cho thấy đã trừ kép?
3. Cửa sổ tạo quyền đã đóng nhưng quyền cũ còn hạn. Hai thông điệp nào cần tách biệt khi giải thích cho khách?
4. Vì sao một lần thanh toán lỗi hoặc không nhận được phản hồi chưa đủ để kết luận quyền đã rảnh?
5. Khi toàn mã còn lượt nhưng không đủ ngân sách tài trợ hoặc không giữ được hàng, có được nhận tổng sau giảm rồi sửa sau không?
6. Hoàn tiền thành công và khôi phục lượt có bắt buộc xảy ra cùng nhau không? Cần bằng chứng gì để giải thích trường hợp chỉ một việc đã hoàn tất?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Giữ là một cam kết đang chiếm trần cá nhân. Bỏ qua nó cho phép cùng khách mở nhiều giỏ và nhận nhiều quyền trước khi bất kỳ giỏ nào trả tiền, làm giới hạn một lần mất tác dụng.
2. Đang giữ giảm 1, đã dùng ròng tăng 1 nên số cấp mới không đổi. Nếu một đơn vừa còn tính giữ vừa tăng dùng, tổng chiếm tăng 2 cho một quyền; đối chiếu lịch sử cùng định danh quyền để tìm trừ kép thay vì sửa tổng bằng tay.
3. “Không nhận thêm quyền mới” khác với “quyền của đơn đã nhận được bảo lưu tới hạn gốc”. Đóng chương trình không tự hủy quyền đã hứa bảo lưu, còn gửi lại quyền cũ không phải gia hạn hoặc cấp mới.
4. Lỗi có thể chỉ thuộc một lần thử trong khi đơn còn quyền thử lại, hoặc tác động đã xảy ra nhưng phản hồi bị mất. Cần kết quả có thẩm quyền của đúng ý định/quyền và quy tắc kết thúc bất định; không tạo đơn hay cấp quyền khác để đoán trạng thái.
5. Không. Cam kết tổng giảm đòi mọi tài nguyên bắt buộc đồng thời đáp ứng. Phải từ chối hoặc đưa ra lựa chọn mới để khách xác nhận; tài nguyên giữ trung gian của yêu cầu thua phải được kết thúc một lần, không treo và không làm bên khác nhận cùng chiếc cuối.
6. Không. Đây là hai quyết định theo hai chính sách riêng: trả một phần sau giao có thể hoàn tiền nhưng không khôi phục lượt; hủy toàn bộ do cửa hàng có thể khôi phục lượt khi hoàn còn chờ. Cần quyết định khôi phục liên kết lần dùng gốc và hồ sơ nghĩa vụ/kết quả hoàn thực, kèm phiên bản chính sách, để không suy trạng thái này từ trạng thái kia.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng đơn vị một lượt và các trần toàn mã, cá nhân, chương trình, số lượng, ngân sách có áp dụng; mỗi trần có phạm vi rõ ràng.
- [ ] Chỉ rõ mốc xem trước, mốc giữ, sự kiện chuyển dùng và lý do giải phóng/khôi phục; không dùng chung một nhãn “đã dùng mã”.
- [ ] Lưu quyền gắn khách, ý định mua/đơn, phiên bản giỏ, dòng/phần lượng, chính sách và hạn gốc để truy lại được cam kết.
- [ ] Đối chiếu `giới hạn − giữ hợp lệ − dùng ròng` trên từng quỹ; kiểm chuyển giữ sang dùng không trừ kép hoặc mở khoảng cấp lại.
- [ ] Kiểm ca hai khách tranh lượt cuối khi hàng đủ: tối đa một quyền và người thua không bị thu theo tổng đã giảm.
- [ ] Kiểm ca lượt đủ nhưng chỉ còn chiếc cuối: tối đa một đơn nhận hàng; người thua không còn giữ lượt, ngân sách hoặc tồn treo.
- [ ] Gửi lại cùng yêu cầu/nội dung không thêm đơn, tiền, quyền hoặc gia hạn; cùng yêu cầu/khác nội dung phải có kết quả xung đột.
- [ ] Kiểm riêng thời điểm đóng cấp mới, hạn của quyền cũ, múi giờ và tiền đến muộn; xác định quyết định nào thắng và ai xử lý bất định.
- [ ] Kiểm lỗi một lần thử tiền trong hạn, chuyển phương thức và thông báo thành công lặp theo sự kiện dùng cụ thể của trả trước/COD.
- [ ] Tính và đối chiếu tiền trả một phần từ phân bổ gốc đến phần số lượng; tổng hoàn thực cộng tiền giữ lại không vượt khoản thu liên quan.
- [ ] Tách quyết định khôi phục lượt, khôi phục ngân sách và trả tồn; mỗi việc có nguồn, điều kiện và chống lặp riêng, không suy từ tiền hoàn.
- [ ] Hiển thị đúng hoàn đang chờ/thất bại/thành công; tra cùng nghĩa vụ và lần xử lý trước khi thử lại, lưu bằng chứng và người chịu trách nhiệm tới khi có kết luận.

## Tổng kết

Giữ, dùng và trả lại lượt là các quyết định về quyền mua trong thời gian, không phải ba thao tác cộng trừ độc lập. Một đặc tả đạt yêu cầu phải nối được mã, khách, dòng hàng, đơn, hạn và tiền; chứng minh quyền không bị nhân đôi khi tranh phần cuối; đồng thời giải thích được vì sao một khoản hoàn cho khách không nhất thiết làm mã trở thành dùng lại được.

## Tài liệu tham khảo

Các chính sách Mộc, MOC100, END20 và AUD100 trong bài là hợp đồng huấn luyện giả định. Nguồn nền tảng dưới đây dùng để đối chiếu câu hỏi thiết kế, không mặc nhiên áp toàn bộ quy tắc của một nhà cung cấp cho cửa hàng mẫu.

1. [Shopify Help Center — Discount codes FAQ](https://help.shopify.com/en/manual/discounts/discounts-faq): Tra giới hạn toàn mã, giới hạn mỗi khách và ví dụ giữ lượt tại checkout. FAQ mô tả giải phóng khi thanh toán bị từ chối; đối chiếu với chính sách mẫu giữ theo đơn còn hạn để thấy cần chốt rõ ranh giới lần thử tiền và quyền của đơn.
2. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra cách yêu cầu gửi lại được nhận diện và kiểm tham số; dùng khi xác định chống lặp của lệnh tiền. Phạm vi và thời gian lưu khóa của nhà cung cấp không thay thế định danh nghĩa vụ hoặc lịch sử quyền cấp nghiệp vụ.
3. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn toàn phần/một phần, hoàn còn chờ hoặc thất bại và giới hạn tổng hoàn; dùng để tách lệnh hoàn khỏi kết quả tiền thực thay vì tự coi hoàn tiền là khôi phục lượt mã.
