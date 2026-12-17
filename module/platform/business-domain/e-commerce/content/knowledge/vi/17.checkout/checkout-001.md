# Xác định dữ liệu phải hoàn tất trước khi khách xác nhận mua

> **Trọng tâm bài học:** Xác định dữ liệu bắt buộc theo đúng tập mua và phương án nhận, rồi gắn giá, quyền, phí, cách trả cùng sự đồng ý vào một bản đề nghị có thể đối chiếu. **Nguyên tắc cốt lõi:** Đủ biểu mẫu không đồng nghĩa đã được nhận đơn; một lần gửi lại, đổi dữ liệu hay thu tiền muộn không được nhân cam kết hoặc viết lại tiền của từng đơn vị đã chốt.

## Mục tiêu học tập

- Lập ma trận dữ kiện bắt buộc, tùy chọn và không áp dụng theo giao tận nơi, nhận tại điểm cùng phương thức thanh toán.
- Phân biệt dữ liệu thiếu, không hợp lệ, không nhất quán và đã cũ để xác định đúng lựa chọn khách cần thực hiện.
- Tính và đối chiếu giá, giảm, quà, phí cùng quyền hoàn theo từng đơn vị của tập khách xác nhận.
- Thiết kế bản chấp thuận và đầu ra nhận đơn gắn với đúng chủ thể, phiên bản, nguồn lực và ý định đặt.
- Kiểm chứng kết quả khi thiếu món cuối, gửi lại, hết hiệu lực hoặc khoản thu đến sau giải phóng mà không tạo tác động lặp.

## 1. Hoàn tất dữ liệu là làm rõ một cam kết mua, không phải điền kín biểu mẫu

Một khách đã chọn hai bình nước và một chiếc túi, nhập địa chỉ, chọn chuyển khoản rồi bấm “Xác nhận mua”. Hệ thống vẫn có thể chưa đủ căn cứ nhận đơn: giỏ vừa đổi số lượng ở thiết bị khác, mã chỉ áp dụng cho một nhà bán, địa chỉ mới không được phục vụ hoặc món quà cuối đã được người khác giữ. Ngược lại, bắt khách điền ngày sinh, thông tin xuất chứng từ và một địa chỉ giao khi họ chọn nhận tại điểm có thể làm biểu mẫu trông đầy đủ nhưng không giúp xác định đúng giao dịch.

Câu hỏi của bước chốt đơn là: **khách đang xác nhận tập hàng nào, với điều kiện nào, phải trả bao nhiêu, ai có nghĩa vụ giao hoặc nhận, và bằng chứng nào đủ để cửa hàng chấp nhận đúng một lần?** Một trường có giá trị chỉ trả lời được câu hỏi ấy khi giá trị đúng nghĩa, thuộc đúng phiên bản và còn dùng được ở mốc quyết định.

Trong bài này, “xác nhận mua” là hành động khách gửi đề nghị đặt hàng theo bản tổng kết đã xem. “Chấp nhận đơn” là kết quả cửa hàng đã kiểm tra các điều kiện bắt buộc và nhận cam kết tương ứng. Hai sự kiện có thể diễn ra sát nhau, nhưng không được mặc định đồng nhất. Giỏ hợp lệ và nút bấm sáng không tự bảo đảm còn món hàng cuối khi đề nghị được phân xử.

Cần tách ba mức hoàn tất:

| Mức | Câu hỏi đã trả lời | Điều chưa được suy ra |
|---|---|---|
| Đủ để trình bày đề nghị | Có tập hàng, nơi nhận, phương án giao và bản tiền có thể giải thích | Chưa chắc nguồn lực còn đủ khi khách gửi |
| Đủ để khách gửi xác nhận | Các dữ kiện bắt buộc của phương án đã được nhập, kiểm tra; khách đang xem đúng bản | Chưa phải đã giữ hàng, thu tiền hoặc nhận đơn |
| Đủ để cửa hàng chấp nhận | Bản đề nghị còn đúng; giữ hàng/quyền và các điều kiện nhận đơn được giải quyết nhất quán | Chưa phải đã trả tiền, đã xuất kho hoặc đã giao |

Thiết kế yêu cầu phải chỉ rõ dữ liệu nào thuộc mỗi mức. Không dùng một nhãn chung “checkout hoàn tất” để che các điều kiện chưa giải quyết. Nội dung sau tập trung vào giao dịch thương mại điện tử theo từng dòng hàng, không thay bằng danh sách kỹ thuật nhập liệu hoặc kiến thức phân tích nghiệp vụ chung.

## 2. Xác định đúng đối tượng và phạm vi mà khách sắp xác nhận

Trước khi liệt kê trường, cần định danh những đối tượng mà các trường mô tả. Cùng một tổng tiền có thể tương ứng hai tập mua khác nhau; cùng một mã sản phẩm có thể do hai nhà bán cung cấp; cùng một người mua có thể nhận hàng ở nơi khác với người nhận chứng từ.

### 2.1. Những đối tượng tối thiểu phải phân biệt

| Đối tượng | Ý nghĩa nghiệp vụ | Điều kiện cần biết trước xác nhận |
|---|---|---|
| Chủ thể mua | Người hoặc tài khoản chịu trách nhiệm cho lượt mua, theo chính sách cửa hàng | Đã xác định khách đăng nhập hay khách vãng lai; quyền nào được xét cho họ |
| Giỏ và phiên bản | Nơi lưu ý định và các thay đổi đã được chấp nhận | Đang dùng bản nào, còn cho phép đặt mới không |
| Tập chọn mua | Phần dòng và lượng khách thực sự muốn đặt lần này | Không lẫn phần bỏ chọn hoặc lưu mua sau |
| Dòng mua | Sản phẩm, biến thể, cấu hình, nhà bán, điều kiện giao dịch | Đủ để xác định thứ phải giao và cách tính tiền |
| Nhóm thực hiện | Phần lượng được phục vụ bởi phương án giao/nhận cụ thể | Mỗi đơn vị được phục vụ đúng một lần, không bị bỏ sót |
| Bản tổng kết | Bộ tiền, hàng, quyền lợi, phí và điều kiện trình cho khách | Thuộc đúng đầu vào; còn hiệu lực; các thay đổi đã được chấp thuận |
| Ý định đặt | Một lần khách thực sự muốn chuyển phần chọn thành đơn | Nhận diện được khi gửi lại; khác với một lượt mua mới |
| Đơn đã chấp nhận | Cam kết lịch sử được cửa hàng nhận | Không dùng dữ kiện hiện tại để viết lại phần đã chốt |

Một đơn vị mua không chỉ là SKU. Hai dòng cùng mã bình có thể khác tên khắc, nhà bán hoặc thời điểm giao. Nếu chưa phân biệt, biểu mẫu có thể đủ tên, số điện thoại, địa chỉ nhưng đơn vẫn không thể thực hiện đúng.

### 2.2. Phần không mua không được tham gia điều kiện chốt

Giả sử giỏ lưu A × 2, B × 1 và C × 1; khách chỉ chọn A và B. C không được dùng để đạt ngưỡng mã, tăng trọng lượng tính giao của phần đang mua hoặc được xóa khỏi giỏ sau khi A/B thành đơn. Nếu C đã ngừng bán nhưng không được chọn, cần cho khách biết trạng thái lưu của C, không tự biến C thành lý do chặn mọi giao dịch khác.

Quy tắc này có ngoại lệ khi các dòng có phụ thuộc thật. Một thành phần bắt buộc của bộ không thể bị bỏ chọn như hàng lẻ; quà chỉ đi cùng quyền từ tập hàng mua hợp lệ. Bản đề nghị phải nói rõ chọn theo nguyên dòng hay theo từng phần lượng, cũng như các quan hệ bộ/quà phát sinh. Không âm thầm bổ sung món trả tiền để làm một cấu hình trở lại hợp lệ.

### 2.3. Mỗi lần gửi phải trỏ tới nội dung có thể đối chiếu

“Giỏ mới nhất của khách” không đủ để giải thích điều họ đã đồng ý. Cần biết bản giỏ, tập chọn, bản tiền và phương án nhận được dùng cho ý định này. Nếu một tab khác sửa giỏ sau khi khách xem tổng kết, hệ thống phải nhận ra khác biệt trước khi nhận một cam kết mới.

Định danh bản không thay thế dữ liệu bên trong. Mã Q71 chỉ có ích khi có thể lần ra chính xác Q71 chứa A:2/B:1, địa chỉ nào, điều kiện mã nào và tổng bao nhiêu. Ngược lại, lưu rời các con số mà không biết chúng thuộc cùng bản nào cũng không tạo được một đề nghị nhất quán.

## 3. Dựng ma trận dữ liệu theo điều kiện mua thay vì một danh sách bắt buộc cố định

Một trường chỉ nên bắt buộc khi thiếu nó thì không thể định giá, phân xử quyền, thực hiện, liên hệ cần thiết hoặc giải thích cam kết đã nhận. Cần nêu ai cung cấp, ai xác nhận tính hợp lệ và mốc nào phải hoàn tất; không chỉ đặt dấu sao trên giao diện.

### 3.1. Ma trận cốt lõi

| Nhóm dữ liệu | Dữ liệu cần có | Khi nào bắt buộc | Cách xác định đã hoàn tất |
|---|---|---|---|
| Phạm vi mua | Giỏ, phiên bản, dòng được chọn và số lượng | Mọi lần đặt | Tập không rỗng; lượng đúng đơn vị; không có thay đổi chưa xử lý |
| Hàng phải giao | Biến thể, cấu hình, đơn vị bán, nhà bán, vai trò bộ/quà | Theo loại hàng được chọn | Có thể mô tả chính xác nghĩa vụ từng đơn vị, không còn lựa chọn bắt buộc bỏ trống |
| Chủ thể và quyền | Khách vãng lai/đăng nhập; căn cứ nhóm, hạng hoặc lượt ưu đãi đang dùng | Khi quyết định tiền hoặc quyền phụ thuộc chủ thể | Quyền có căn cứ tại mốc được chính sách chọn; không chỉ có nhãn màn hình |
| Liên hệ | Người nhận hoặc đầu mối liên hệ, kênh liên hệ phù hợp | Theo phương án thực hiện | Có dữ liệu thực dùng được; bản che trên màn hình không thay bản đã xác minh |
| Nơi/cách nhận | Địa chỉ phục vụ hoặc điểm nhận, dịch vụ và thời gian có ràng buộc | Theo phương án giao/nhận | Phục vụ được đúng phần lượng; phí và điều kiện đã tính theo lựa chọn đó |
| Tiền và quyền lợi | Giá, giảm, điểm đổi, quà, phí, tổng trả và phân bổ | Mọi lần đặt có tác động tương ứng | Tổng khớp; không âm; đúng phạm vi; phân biệt khoản giảm và nguồn thanh toán |
| Cách thanh toán | Phương thức được chọn và các điều kiện nhận đơn của phương thức | Mọi lần đặt cần lựa chọn phương thức | Phù hợp tập hàng, nơi nhận và tổng; không đồng nghĩa đã thu tiền |
| Điều kiện mua | Những điều kiện ảnh hưởng thực hiện hoặc quyền lợi; sự đồng ý khi cần | Khi có điều kiện hoặc thay đổi cần khách quyết định | Khách chấp thuận đúng bản; không mặc định đồng ý vì đã xem một thông báo |
| Chống thực hiện lặp | Ý định đặt và kết quả đã có hoặc còn chưa rõ | Mọi yêu cầu có thể gửi lại | Phân biệt được gửi lại với ý định mới; không nhân đơn, giữ, lượt hay thu |
| Bằng chứng kết quả | Nội dung được nhận, lý do chưa nhận hoặc kết quả chưa rõ | Khi phân xử đề nghị | Khách và vận hành đọc được cùng kết quả, không suy từ trạng thái nút |

“Bắt buộc” phải gắn với phương án đang chọn. Với nhận tại điểm, mã điểm có thể thay địa chỉ giao tận nơi nhưng không tự thay yêu cầu liên hệ. Với hàng có cấu hình, lựa chọn khắc tên có thể bắt buộc dù tên người mua đã có. Với phương thức trả trước, dữ kiện để chuyển sang bước thanh toán có thể bắt buộc; kết quả thanh toán thành công thường phát sinh sau, tùy chính sách nhận đơn.

### 3.2. Ba phép kiểm tra khác nhau

1. **Có giá trị:** trường nơi nhận không rỗng, phương thức thanh toán đã được chọn.
2. **Có nghĩa và hợp lệ:** điểm nhận tồn tại trong phạm vi phục vụ; cấu hình được bán; số lượng là bội số của đơn vị bán khi chính sách yêu cầu.
3. **Nhất quán và còn hiệu lực:** nơi nhận ấy là nơi đã dùng tính phí cho bản tiền đang hiển thị; quyền theo hạng được xét đúng mốc; bản xác nhận chưa bị thay bởi sửa lượng.

Ví dụ: địa chỉ đã nhập đầy đủ nhưng thuộc vùng không giao B không đạt phép kiểm tra thứ hai. Địa chỉ mới phục vụ được nhưng phí hiển thị còn của địa chỉ cũ không đạt phép kiểm tra thứ ba. Không nên chữa cả hai bằng thông báo chung “Vui lòng kiểm tra lại thông tin”.

### 3.3. Dữ liệu có thể thiếu mà không chặn đặt

Ghi chú giao hàng tùy chọn, thông tin tiếp thị, tên gọi thân mật hoặc dữ kiện phục vụ phân tích không nên bị biến thành điều kiện mua chỉ để hồ sơ đẹp hơn. Nếu không xuất chứng từ theo yêu cầu trong phương án mẫu, không bắt người mua điền một bộ dữ kiện không dùng cho giao dịch ấy. Khi thật sự có yêu cầu chứng từ, phải lập quy tắc riêng theo chính sách và yêu cầu áp dụng của cửa hàng; bài này không quy định nghĩa vụ pháp lý cho mọi nơi.

Dữ liệu thiếu phải có cách biểu diễn rõ: “không áp dụng”, “khách không yêu cầu” khác với “chưa nhập nhưng bắt buộc”. Giá trị mặc định có thể giúp thao tác nhanh, nhưng không được dùng một địa chỉ hoặc lựa chọn cũ như bằng chứng khách đã chọn cho lần mua này.

## 4. Hoàn tất thông tin hàng mua và quyền lợi đến từng dòng

Một bước chốt đơn đúng không chỉ cho biết tổng hàng và tổng tiền. Nó cần đủ nội dung để trả lời vì sao khách mua đúng món đó, được quyền đó và sau này được hoàn phần tiền nào.

### 4.1. Danh tính và nghĩa vụ của dòng

Với mỗi dòng được chọn, cần xác định:

- Mã sản phẩm và biến thể đủ phân biệt màu, cỡ, dung tích hoặc lựa chọn ảnh hưởng hàng nhận.
- Nhà bán hoặc bên có nghĩa vụ cung cấp theo mô hình giao dịch.
- Cấu hình có thu tiền hoặc có tác động thực hiện: khắc tên, thành phần bộ, đơn vị đóng gói.
- Số lượng, đơn vị bán và quy đổi cần thiết để đối chiếu giữ/giao. Hai hộp không được ngầm hiểu là hai chiếc.
- Vai trò: hàng mua độc lập, dòng thương mại của bộ, thành phần vật lý hoặc quà giá 0 đồng.
- Phạm vi được chọn, quan hệ với dòng khác và điều kiện xử lý thiếu một phần.

Tên và hình ảnh giúp nhận diện nhưng không thay các dữ kiện ấy. Nếu có cùng một bình vừa mua vừa nhận quà, cần giữ riêng vai trò và căn cứ quyền; không gộp hết vào một dòng rồi bình quân tiền theo cách làm quà có số tiền hoàn không được xác lập.

### 4.2. Giá và giảm phải giải thích được trên đúng tập nhận

Mỗi lớp tiền cần trả lời ba câu: tính từ nền nào, nhận trên những đơn vị nào, và có bị chặn/cộng hưởng với lớp khác không. Nếu chỉ lưu tổng giảm 100.000đ, khách và vận hành không biết một B trả lại đáng được hoàn 360.000đ hay 400.000đ.

Một cấu trúc đối chiếu tiền có thể viết như sau:

```text
Tiền hàng theo lượng đã chọn
− giảm giá được phân bổ trên các đơn vị đủ điều kiện
− giá trị đổi điểm được xác định là khoản giảm theo chính sách mẫu
+ phí khách phải trả sau hỗ trợ
= nghĩa vụ thanh toán của đề nghị

Nguồn thanh toán thành công
− khoản hoàn thành công
= tiền thực giữ; đây không phải chính tổng đề nghị khi chưa thu đủ.
```

Điểm đổi chỉ là một lớp giảm nếu chính sách sản phẩm đã định nghĩa như vậy. Số dư mua hàng dùng trả tiền phải nằm ở sổ nguồn thanh toán, không đồng thời trừ vào giá hàng như mã. Thông tin đủ trước xác nhận là bản chất và cách áp dụng rõ ràng của từng quyền, không phải dán ba loại thành nhãn “tiết kiệm”.

Khi phân bổ đến đồng, phải chốt cách xử lý phần dư và thứ tự đơn vị ổn định. Dùng vị trí hiển thị làm tiêu chí phân phần dư sẽ khiến khách đổi sắp xếp là đổi hạn mức hoàn. Sau chấp nhận, bản phân bổ theo đơn vị phải bám đơn lịch sử; không tính lại bằng giá danh mục hôm trả hàng.

### 4.3. Quà và ưu đãi cần trạng thái, không chỉ giá trị

Có quyền nhận quà khác với đã chọn quà và khác với quà đã được giữ để thực hiện. Nếu chương trình yêu cầu khách chọn một trong hai món, dữ liệu lựa chọn phải hoàn tất hoặc có chính sách cho phép chọn sau được nói rõ. Không tự lấy món đầu danh sách để làm cho nút xác nhận sáng.

Mã đã nhập có thể đang không đủ ngưỡng hoặc hết lượt. Cần trả một trong các kết quả có nghĩa: áp dụng đúng bản, không áp dụng với lý do và tổng mới được khách biết, hoặc chặn chờ quyết định nếu mất quyền làm thay đổi lựa chọn mua. Không giữ nguyên một con số giảm đã hết hiệu lực chỉ vì ô mã còn chữ.

## 5. Hoàn tất nơi nhận, phương án thực hiện và liên hệ theo đúng phạm vi

Nơi nhận không phải thông tin phụ gắn sau cùng. Nó có thể đổi tập hàng phục vụ được, kho nguồn, thời gian nhận, phí giao, quyền hỗ trợ và phương thức thanh toán được phép chọn.

### 5.1. Tách ba vai trò thông tin

| Vai trò | Dùng cho quyết định nào | Không được tự thay thế |
|---|---|---|
| Người mua/chủ thể hưởng | Xét nhóm, hạng, lượt, trách nhiệm lượt mua | Không mặc định là người nhận vật lý |
| Người nhận/liên hệ thực hiện | Giao, nhận tại điểm, xử lý sự cố của phần hàng | Không mặc định có quyền thay mọi điều kiện tiền của người mua |
| Bên nhận thông tin chứng từ nếu có | Lập và gửi đầu ra chứng từ theo yêu cầu phù hợp | Không được làm đổi nơi giao vật lý chỉ vì thay dữ liệu chứng từ |

Một địa chỉ lưu có thể là nguồn gợi ý. Bản đề nghị cần sử dụng một phiên bản cụ thể của nơi nhận đã chọn. Nếu khách sửa địa chỉ trong sổ địa chỉ sau chấp nhận đơn, không được tự viết lại đơn đang giao. Thay đổi đơn là một nghiệp vụ riêng với kiểm tra khả năng và chấp thuận cần thiết.

Không thu thập thêm dữ liệu cá nhân chỉ vì có thể. Giữ những chi tiết cần thực hiện và giải thích giao dịch; thông báo trên giao diện hoặc cho bộ phận không cần nội dung nhạy cảm nên dùng biểu diễn che thích hợp. Bản che không phải bằng chứng có một số liên hệ thực dùng được: hệ thống phải biết bản đầy đủ cần dùng đã được cung cấp và kiểm tra theo quy tắc của phương án.

### 5.2. Phương án giao phải phủ đủ lượng, không phủ lặp

Với mỗi đơn vị mua hoặc nhận quà đã cam kết, phải có phương án thực hiện hợp lệ: giao tận nơi, nhận tại điểm hoặc cách khác do cửa hàng cho phép. Nếu tách thành nhiều nhóm, cần biết nhóm nào nhận lượng nào, phí nào chỉ thu một lần, hỗ trợ nào có trần chung và trạng thái nào mới chỉ là dự kiến.

Một dòng A × 2 có thể được chia hai kho; không có nghĩa khách mua A × 4. Tổng phần lượng trong các nhóm phải đúng lượng mua. Thay kho nội bộ không nhất thiết cần hỏi lại khách nếu không đổi cam kết; đổi ngày nhận, số tiền hoặc nhà bán thì có thể ảnh hưởng quyết định và cần quy tắc rõ.

Dữ liệu cần hoàn tất không nhất thiết bao gồm số vận đơn. Số vận đơn thường chỉ xuất hiện khi thực hiện giao; bắt có số ấy trước khi khách xác nhận là đặt sai mốc. Cần biết dịch vụ/cam kết nhận nào đang được đề nghị và có thể phục vụ, không phải bịa ra chứng từ tương lai.

### 5.3. Nơi nhận đổi làm bản tổng kết cũ không còn đủ căn cứ

Khách đổi từ vùng Z1 sang Z2 sau khi xem phí 10.000đ. Nếu Z2 mất hỗ trợ 20.000đ, tổng mới tăng dù hàng không đổi. Bản đề nghị cũ phải bị đánh dấu không còn dùng được cho lựa chọn mới; cần tính lại và trình chênh lệch. Nếu B không giao tới Z2, chỉ tăng phí là chưa đủ: phải xử lý phần hàng không phục vụ được hoặc để khách chọn lại.

Khi chính sách cho mua phần đủ, không tự bỏ B và nhận A. Đó là thay đổi tập mua và có thể mất mã/quà. Cần khách xác nhận phương án mới trước khi coi dữ liệu đã hoàn tất.

## 6. Hoàn tất phương thức thanh toán mà không đánh đồng với kết quả thu tiền

Ở mốc khách chuẩn bị xác nhận, cần biết phương thức được chọn có phục vụ giao dịch không và cửa hàng sẽ nhận đơn theo điều kiện nào. Không phải mọi phương thức đều cần kết quả thu trước khi tạo cam kết, cũng không phải chọn “chuyển khoản” là đã có tiền.

### 6.1. Phân định dữ kiện trước và sau xác nhận

| Dữ kiện | Mốc cần hoàn tất trong chính sách mẫu | Sai lệch nếu trộn mốc |
|---|---|---|
| Phương thức khách chọn | Trước gửi xác nhận | Nhận đơn với cách thu khách chưa chọn |
| Điều kiện sử dụng phương thức | Trước nhận đề nghị: phù hợp tổng, nơi nhận, loại hàng và ràng buộc chương trình | Hiển thị tổng theo một phương thức nhưng gửi theo phương thức khác |
| Phần nguồn trả dự kiến nếu có nhiều nguồn | Trước khách đồng ý bản tiền liên quan | Không biết còn phải trả thêm bao nhiêu |
| Tham chiếu bước thanh toán an toàn nếu phương thức cần | Theo luồng của phương thức | Dùng dữ liệu bí mật không cần thiết trong bản đơn |
| Xác nhận thực thu | Khi có bằng chứng thành công của giao dịch tiền | Tạo biên nhận hoặc quyền hoàn từ một lựa chọn chưa thu |
| Kết quả hoàn | Khi nguồn hoàn xác nhận kết quả phù hợp | Ghi “đã hoàn” ngay khi mới gửi yêu cầu |

Không yêu cầu lưu mật khẩu thanh toán, mã xác thực dùng một lần hoặc thông tin thẻ bí mật trong hồ sơ chốt đơn để “đủ dữ liệu”. Yêu cầu nghiệp vụ cần tham chiếu phù hợp của phương thức và trạng thái có thể đối chiếu, không cần phơi bày dữ liệu xác thực cho người không có nhiệm vụ.

### 6.2. Hai chính sách nhận đơn cần được viết khác nhau

- **Nhận đơn chờ thanh toán:** cửa hàng chấp nhận nội dung, giữ lượng trong một cửa sổ chờ thu và đặt trạng thái tiền chưa thu. Hạn chờ thu và hành động khi hết hạn phải rõ.
- **Chỉ nhận sau một điều kiện thanh toán:** bước xác nhận của khách dẫn tới đề nghị hoặc tiến trình chờ; chưa được trình bày như đơn đã được nhận trước khi đủ điều kiện chính sách. Vẫn phải quản lý ý định và kết quả chưa rõ để không phát sinh lặp.

Hai phương án có thể hợp lý cho hai cửa hàng khác nhau. Không chọn một cách ngầm trong đặc tả bằng cách gọi tất cả là “tạo đơn”. Bài tập và ví dụ của bài dùng chính sách cụ thể để người học tính được kết quả.

Với COD, trước xác nhận phải biết khách chọn COD hợp lệ và số dự kiến phải thu. Không ghi đã thu hoặc lập hoàn tiền mặt khi chưa có thu thực tế. Khi giảm nghĩa vụ trước giao, có thể cần cập nhật số phải thu thay vì phát lệnh hoàn.

## 7. Ví dụ hoàn chỉnh: bộ dữ liệu đủ để nhận một đề nghị mua

Các dữ kiện sau là tình huống giả lập riêng của bài. Ký hiệu liên hệ và địa chỉ là tham chiếu dữ liệu mẫu đã được kiểm tra trong hệ thống giả lập, không phải các chuỗi che được dùng thay một số điện thoại hoặc địa chỉ thực tế.

### 7.1. Chính sách và đầu vào

Cửa hàng dùng chính sách nhận đơn chờ chuyển khoản. Thêm giỏ không giữ hàng. Trước khi chấp nhận phải giữ được toàn bộ hàng mua và quà thuộc đề nghị; thiếu một phần thì chưa nhận phương án ấy. Không tự đặt phần còn đủ. Khi thu đủ trong hạn, chuyển sang phục vụ giao; hạn chờ thu cũ không tự giải phóng nghĩa vụ đã chuyển. Hàng chỉ rời tồn vật lý khi có xuất thực tế, không phải vì đổi nhãn đơn.

| Dòng | Nội dung | Lượng lưu | Lượng chọn | Giá trước mã |
|---|---|---:|---:|---:|
| L-A | Bình A, đen 750 ml, nhà bán An, không khắc | 2 chiếc | 2 chiếc | 300.000đ/chiếc |
| L-B | Túi B, xanh, nhà bán An | 1 chiếc | 1 chiếc | 400.000đ/chiếc |
| L-C | Cốc C, nhà bán An | 1 chiếc | 0 chiếc | 200.000đ/chiếc, không tính lần này |
| L-D | Trà D đã ngừng bán, chỉ đang lưu | 1 hộp | 0 hộp | Không tính lần này |

- Khách KH-71 đăng nhập; nơi nhận ADD-71 thuộc vùng Z1, người nhận và CONTACT-71 đã kiểm tra phù hợp phương án giao.
- Phần chọn là S71 = A:2/B:1. Giỏ G71 v8 còn cho phép đặt mới. Các dòng C/D không đóng góp ngưỡng, phí hoặc lượng giữ của lần này.
- Mã M100 giảm 100.000đ cho A/B khi tiền A/B trước mã đạt 1.000.000đ; chia giảm theo tỷ trọng tiền trước mã. Không có lớp giảm khác hoặc điểm đổi.
- Quyền GIFT-71 tặng một khăn G giá 0đ nếu tiền hàng A/B sau mã đạt ít nhất 900.000đ. Quà G đã được khách chọn. Không được thay quà tự động.
- Phí tiêu chuẩn cho S71 ở Z1 là 30.000đ; quyền theo hạng đang hợp lệ tại mốc chấp nhận hỗ trợ 20.000đ, khách trả 10.000đ. Quà không làm phát sinh phí khác trong ca này.
- Q71 lập 10:00, còn hiệu lực trước 10:10; đúng 10:10 phải đánh giá lại. Q71 gắn với G71-v8/S71/ADD-71 và các điều kiện trên. Hạn này không tự giữ hàng.
- Lúc kiểm tra giữ cuối: A khả dụng 2 chiếc, B 1 chiếc, G 1 chiếc ở nguồn phục vụ. Các nguồn không trùng lặp với hàng đã hứa cho đơn khác.
- KH-71 đồng ý Q71 và gửi ý định I71 lúc 10:05. Khi chấp nhận, cửa sổ chờ thu/giữ kéo dài đến trước 10:20; không có bảo lưu giá riêng ngoài bản đơn đã nhận.
- Đối với ca trả hàng sau giao: bảo lưu tiền ròng các món giữ, phí giao đã thực hiện không hoàn và miễn thu hồi quà theo quyết định của chính ca. Đây là giả định học tập, không phải chính sách mặc định cho mọi cửa hàng.

### 7.2. Tự đối chiếu tiền và dữ liệu

Tiền được chọn là 2 × 300.000 + 400.000 = 1.000.000đ, đủ ngưỡng M100. A nhận 60.000đ giảm, B nhận 40.000đ. Hai A cùng giá nên mỗi chiếc nhận 30.000đ giảm và còn 270.000đ. B còn 360.000đ.

| Đơn vị | Trước mã | Phân bổ M100 | Tiền hàng ròng | Vai trò khi giữ |
|---|---:|---:|---:|---|
| A-1 | 300.000 | 30.000 | 270.000 | Giữ 1 A |
| A-2 | 300.000 | 30.000 | 270.000 | Giữ 1 A |
| B-1 | 400.000 | 40.000 | 360.000 | Giữ 1 B |
| G-1 | 0 | 0 | 0 | Giữ 1 G theo GIFT-71 |
| Tổng hàng | 1.000.000 | 100.000 | 900.000 | A:2/B:1/G:1 |

Tiền hàng sau mã 900.000đ vừa đạt ngưỡng quà. Khách phải trả **900.000 + 30.000 − 20.000 = 910.000đ**. C không giúp đạt ngưỡng, D không làm thất bại S71. Giảm của M100 và hỗ trợ giao là hai lớp có phạm vi khác nhau; không phân bổ hỗ trợ giao vào B rồi hạ quyền hoàn hàng B xuống 350.000đ.

Để coi đề nghị hoàn tất dữ liệu, bảng tính trên phải đi cùng các lựa chọn thực hiện, phương thức và sự đồng ý đúng bản. Nếu thiếu CONTACT-71, chọn quà còn bỏ trống hoặc Q71 đang dùng ADD-70, tổng 910.000đ dù tính đúng vẫn chưa là đề nghị hoàn tất.

### 7.3. Diễn biến ca thành công

| Sự kiện | Dữ liệu hoặc kết quả phải lưu | Đối chiếu hàng/tiền |
|---|---|---|
| 10:00 trình Q71 | G71-v8, S71, ADD-71, giao Z1, M100, GIFT-71, hỗ trợ 20.000đ, chuyển khoản | 910.000đ dự kiến; chưa thu, chưa giữ |
| 10:05 gửi I71 và chấp nhận | Nội dung Q71 còn đúng; đủ liên hệ/cấu hình; giữ đủ; một O71 gắn I71 | A:2/B:1/G:1 đã dành một lần; phải thu 910.000đ, thực thu 0 |
| 10:06 gửi lại I71 do mất phản hồi | Trả O71 và trạng thái hiện có; không xét như đề nghị mới theo giỏ còn lại | Không tăng giữ, không tạo đơn hoặc khoản phải thu thứ hai |
| 10:12 thu đủ thành công | Giao dịch CT71 xác nhận cho O71 | Thực thu 910.000đ; chuyển giữ sang nghĩa vụ phục vụ, không vừa giữ vừa trừ hai lần |
| 10:20 tác vụ chờ thu cũ | Nhận ra O71 đã được thu đủ và chuyển giai đoạn | Không giải phóng A/B/G chỉ vì hạn cũ đến |
| Xuất/giao đủ | Xuất đúng các đơn vị O71, thực hiện quyền GIFT-71 | C/D vẫn ở giỏ; lượng đã xuất không còn bị giữ thêm |
| Chấp nhận trả B-1 | R71-B gắn B-1 và phân bổ lịch sử | Duyệt hoàn 360.000đ, nhận B vào nơi kiểm tra; không tự tăng khả dụng |
| Hoàn RF71-B thành công, kết quả đến lại | Một nghĩa vụ và một kết quả tiền | Tổng hoàn 360.000đ một lần; ròng 550.000đ = hai A 540.000đ + phí 10.000đ |

Phần dữ liệu chốt trước xác nhận giúp giải được cả bước trả một phần. Nếu O71 chỉ có tổng 910.000đ mà không biết B-1 là 360.000đ, nhóm hoàn tiền phải đoán hoặc lấy giá danh mục hiện tại. Việc lưu đủ không có nghĩa làm nghiệp vụ trả ngay ở checkout; nó là bảo toàn căn cứ cho lần thực hiện sau.

### 7.4. Các nhánh thay thế không cộng dồn vào ca chính

**B thiếu trước chấp nhận:** nếu khách khác đã giữ B cuối, I71 chưa được nhận thành O71 theo chính sách đủ toàn bộ. Giữ tạm A/G nếu có phải được giải quyết đúng phạm vi; không để treo như một đơn đã được nhận. Khách có thể chọn phương án khác, nhưng phải có bản tiền và sự đồng ý mới. Không giữ nguyên mã M100 sau khi tự bỏ B.

**Q71 hết hiệu lực trước khi gửi:** lúc 10:10 hoặc muộn hơn, cần đánh giá lại. Có thể giá và tổng vẫn giống, nhưng phải có kết quả hiện hành đủ căn cứ. Không nhận một bản đã hết hạn chỉ vì số cuối chưa đổi.

**Đổi địa chỉ sau xem Q71:** nếu ADD-72 thuộc Z2 mất hỗ trợ 20.000đ nhưng vẫn phục vụ đủ A/B/G và phí tiêu chuẩn vẫn 30.000đ, tổng mới là 930.000đ. Cần Q72 gắn ADD-72 và sự đồng ý mới. Đây là một nhánh riêng, không phải khoản thu thêm của O71 đã chấp nhận ADD-71.

**Thu đến sau hết giữ:** thay ca thu 10:12 bằng nhánh chưa thu cho đến hết 10:20; hệ thống đã giải phóng hợp lệ, B được dành cho đơn khác và chính sách không tiếp tục O71 thiếu B. Sau đó thực nhận 910.000đ phải được ghi nhận gắn đúng giao dịch và tạo nghĩa vụ hoàn toàn bộ 910.000đ một lần. Không lấy lại B của người khác, không “đánh dấu thất bại” rồi bỏ qua khoản thực thu, không cộng khoản hoàn này vào nhánh trả B 360.000đ của ca chính.

### 7.5. Sản phẩm bàn giao CK-Q71: dữ kiện, điều kiện và kết quả

Bộ dưới đây là một đặc tả nghiệp vụ có thể bàn giao để thiết kế màn hình tổng kết và dựng ca nghiệm thu. Các tham chiếu người nhận, địa chỉ và liên hệ đều trỏ vào dữ liệu mẫu có bản còn truy xuất; không thay dữ liệu thật bằng chuỗi che rồi coi là đủ. Ba trạng thái đầu ra tách riêng là **đề nghị cần sửa**, **kết quả đang được phân xử** và **cam kết đã được nhận**. Không gom chúng vào một cờ “đã hoàn tất”.

| Khối của CK-Q71 | Nội dung đã hoàn tất của ca chính | Điều kiện đạt và kết quả khi không đạt |
|---|---|---|
| Chủ thể và phạm vi | KH-71; G71-v8; S71 gồm L-A × 2, L-B × 1; C/D chỉ lưu | Chủ thể có quyền dùng giỏ; tập không rỗng và chưa bị sửa. Khác phiên bản phải trả bản cần đối chiếu, không lấy “giỏ mới nhất” thay S71 |
| Nghĩa vụ hàng | A đen 750 ml, không khắc, nhà bán An, hai chiếc; B xanh, An, một chiếc | Biến thể/cấu hình/đơn vị phải xác định được. Thiếu lựa chọn bắt buộc trả lỗi đúng dòng, không tự chọn |
| Nơi nhận và liên hệ | ADD-71 phiên bản được chọn; vùng Z1; đầu mối nhận và CONTACT-71 hợp lệ | Phục vụ đủ S71 và G; liên hệ phù hợp phương án. Thiếu liên hệ cho bổ sung; ngoài vùng cần lựa chọn phương án khác |
| Quyền và quà | M100 đúng nền A/B; GIFT-71 với G-1 đã chọn; hỗ trợ giao 20.000đ tại mốc chấp nhận | Lựa chọn quà và căn cứ từng quyền phải hoàn tất. G thiếu không được tự bỏ; lượt hữu hạn nếu có phải giải quyết theo nguồn riêng |
| Tiền theo đơn vị | A-1 270.000đ; A-2 270.000đ; B-1 360.000đ; G-1 0đ; phí 10.000đ; tổng 910.000đ | Tổng con bằng tổng; giảm đúng tập; phí không làm đổi phân bổ hàng. Thay phân bổ có ý nghĩa phải được khách quyết định đúng bản |
| Phương thức | Chuyển khoản, nhận đơn chờ thu; chưa có thực thu khi gửi I71 | Phương thức phù hợp nơi nhận/tập mua. Không ghi thành công thu hoặc quyền hoàn chỉ từ lựa chọn này |
| Bằng chứng đồng ý | KH-71 đồng ý Q71 gắn G71-v8/S71/ADD-71, các quyền và cách trả; gửi I71 lúc 10:05 | Đồng ý phải trỏ đúng nội dung còn dùng được trước 10:10. Cờ đồng ý của bản khác không đạt |
| Quyết định nhận | I71 chưa có kết quả cũ; giữ đủ A:2/B:1/G:1; nhận O71 lúc 10:05, chờ thu trước 10:20 | Kiểm tra ý định trước xử lý mới. Nếu không đủ nguồn thì chưa nhận phương án, giải quyết đúng phần giữ tạm của ý định ấy; chưa rõ thì theo dõi, không nhận thêm |
| Hồ sơ lịch sử | O71 giữ bản nội dung, căn cứ quyền, phân bổ đơn vị và sự đồng ý; I71 liên kết O71; thu CT71 và hoàn RF71-B là các sự kiện sau | Mỗi sự kiện gắn đúng đơn và lượng; không cho dữ liệu danh mục, địa chỉ hoặc hạng hiện tại ghi đè bản đã chốt |

Dữ liệu chỉ đủ cho bước đang xét: tham chiếu O71 và giữ là đầu ra của quyết định nhận, CT71 là bằng chứng thu sau đó, còn RF71-B chỉ phát sinh khi đã có căn cứ trả B. Không bắt khách điền các mã nội bộ chưa tồn tại; cũng không lược bỏ đầu ra vận hành chỉ vì chúng không phải ô nhập trên màn hình.

**Bốn lý do thiết kế:**

1. **Bắt buộc theo phương án thay vì theo một biểu mẫu chung:** cùng người mua có thể nhận tại điểm hoặc giao tận nơi. Tách điều kiện giúp trường hợp điểm nhận không phục vụ một dòng dẫn tới chọn lại phương án, thay vì ép nhập địa chỉ không liên quan.
2. **Chấp thuận nội dung chứ không chỉ tổng:** B-1 có thể đổi quyền hoàn dù tổng không đổi. Gắn sự đồng ý với tập mua, phân bổ và cách nhận ngăn việc thu đúng số nhưng giao hoặc hoàn sai cam kết.
3. **Nhận diện ý định trước tái kiểm tra giỏ:** sau nhận O71, phần A/B đã rời phạm vi giỏ có thể đặt. Gửi lại I71 phải tìm O71 trước; nếu kiểm tra giỏ trước sẽ dễ báo thất bại sai hoặc đặt lại dựa trên C/D.
4. **Chốt căn cứ và tách vòng đời:** hạn Q71, hạn chờ thu, nguồn giữ, thu và trả không cùng ý nghĩa. Tách chúng bảo vệ hàng đã được thu đủ khỏi tác vụ hết hạn cũ và giữ được quyền hoàn B-1 đúng 360.000đ.

### 7.6. Bộ Given–When–Then cho hồ sơ CK-Q71

Mỗi hàng ngoại lệ khởi tạo lại dữ kiện được nêu; không cộng vào lịch sử thành công ở mục 7.3. Đối với ca thu muộn, tiền được ghi nhận thực sự trước khi xác định nghĩa vụ hoàn, không dùng từ “thất bại” để xóa khoản thu.

| Mã | Given — dữ kiện trước sự kiện | When — sự kiện | Then — đầu ra có thể kiểm chứng |
|---|---|---|---|
| CK-G1 | S71 và Q71 đúng tiền nhưng CONTACT-71 bắt buộc chưa được cung cấp | KH-71 xin gửi xác nhận | Chưa nhận phương án; chỉ rõ liên hệ cần bổ sung, giữ các lựa chọn hợp lệ; không tự đánh dấu đã có liên hệ vì có tên người mua |
| CK-G2 | Khách đổi ADD-71 sang ADD-72/Z2, chưa đồng ý Q72 930.000đ | Tab cũ gửi I71 theo Q71 910.000đ | Trả đề nghị đã cũ và thay đổi 20.000đ cùng nơi nhận; không nhận Q72 dưới sự đồng ý Q71, không thu hoặc giữ như một đơn đã nhận |
| CK-G3 | Dữ liệu của CK-Q71 đủ, còn hiệu lực 10:05 và giữ toàn bộ thành công | Phân xử I71 | Một O71 chờ thu 910.000đ, thực thu 0đ; A:2/B:1/G:1 được dành đúng một lần; C/D không bị chuyển theo |
| CK-G4 | CK-G3 đã nhận O71 nhưng khách chưa thấy phản hồi | I71 cùng nội dung được gửi lại sau khi giỏ thay đổi | Trả O71/trạng thái hiện có; không thêm đơn, nghĩa vụ tiền, quà hoặc giữ. Đổi lượng dưới I71 phải được báo xung đột, không sửa O71 ngầm |
| CK-G5 | Nhánh trước chấp nhận: hàng mua đủ nhưng G cuối thuộc ý định khác | I71 xin nhận đủ A/B/G | Không nhận phương án thiếu hoặc thay quà tự động; giải quyết phần giữ tạm của I71, không giải phóng G của người khác; có phương án khác thì cần bản đồng ý mới |
| CK-G6 | Thu CT71 910.000đ thành công 10:12 và nghĩa vụ đã chuyển sang phục vụ | Hạn chờ thu cũ 10:20 tới hoặc sự kiện thu đến lại | Không giải phóng hàng của O71, không thu thêm hoặc trừ tồn hai lần; dữ kiện thu và kết quả nhận vẫn truy được từ I71 |
| CK-G7 | O71 thu/giao đủ, R71-B đã được nhận và RF71-B 360.000đ đang chờ | Gửi lại hồ sơ trả, rồi hai xác nhận thành công cùng RF71-B tới | Trong khi chờ không cấp lại 360.000đ; sau xác nhận chỉ hoàn một lần, tiền ròng 550.000đ; hàng trả ở khu kiểm tra không tự thành khả dụng |
| CK-G8 | Nhánh độc lập: trước 10:20 chưa thu; hết giữ/giải phóng hợp lệ; B thuộc đơn khác, không tiếp tục O71 | Thực nhận muộn CT71-L 910.000đ, thông báo đến lại | Một thực thu và một nghĩa vụ hoàn toàn bộ 910.000đ; không phục hồi B hoặc cộng thêm khoản hoàn B 360.000đ; trạng thái đang hoàn khác đã hoàn |

## 8. Kiểm tra lại và xin xác nhận đúng phiên bản ở ranh giới nhận đơn

Dữ liệu hoàn tất có thể trở nên cũ trong khoảng từ lúc trình tổng kết đến lúc nhận đề nghị. Đặc tả cần chọn mốc kiểm tra lại và kết quả khi thay đổi, không chỉ nêu “validate trước submit”.

### 8.1. Những thay đổi phải được nhận diện

| Thay đổi | Vì sao quan trọng | Đầu ra phải rõ |
|---|---|---|
| Lượng hoặc phần chọn | Đổi tập mua, ngưỡng, giữ hàng và tiền | Bản tổng kết mới; không dùng sự đồng ý của tập cũ |
| Biến thể/cấu hình/nhà bán | Có thể cùng tổng nhưng khác nghĩa vụ | Hiển thị thay đổi theo dòng; xác nhận đúng nội dung |
| Giá hoặc phạm vi giảm | Có thể tổng tăng, giảm hoặc không đổi nhưng phân bổ khác | Giải thích cả tổng và phần từng dòng bị ảnh hưởng |
| Nơi nhận/dịch vụ | Đổi phục vụ, nguồn, thời gian, phí, phương thức | Tính lại điều kiện liên quan, không chỉ địa chỉ hiển thị |
| Hạng, điểm hoặc lượt mã | Quyền dự kiến có thể không còn theo mốc chính sách | Bảo lưu có căn cứ hoặc đề nghị mới; không dùng nhãn cũ |
| Khả dụng hàng/quà | Có thể không giữ được phương án đã xem | Không chấp nhận thiếu ngầm; lựa chọn thay đổi có chấp thuận |
| Phương thức thanh toán | Có thể đổi điều kiện nhận đơn hoặc ưu đãi | Tổng và cam kết đúng phương thức đang chọn |

Không nhất thiết hỏi lại vì mọi thay đổi hiển thị nhỏ. Cần định nghĩa thế nào là thay đổi ảnh hưởng cam kết. Sửa dấu cách không làm đổi cấu hình khác với đổi tên khắc hoặc đổi địa chỉ giao. Khi quyết định cho phép tự chuẩn hóa, phải bảo toàn nghĩa khách đã chọn và có thể giải thích.

### 8.2. Cùng tổng không phải cùng nội dung

Q1 có A ròng 540.000đ, B 360.000đ, phí 10.000đ; Q2 có A 520.000đ, B 380.000đ, phí vẫn 10.000đ. Cả hai đều 910.000đ nhưng quyền hoàn B khác nhau. Không dùng điều kiện duy nhất “tổng thanh toán không đổi” để bỏ qua xác nhận thay đổi cần thiết. Nhà bán, cấu hình, lịch giao và nghĩa vụ quà cũng có thể đổi mà tổng không đổi.

Khách đồng ý Q1 không có nghĩa đồng ý Q2. Ngược lại, một phản hồi Q1 đến muộn không được làm giao diện quay lại bản cũ sau khi khách đã xem Q2. Ghi nhận sự đồng ý phải có đối tượng rõ: ai đồng ý, bản nào, cho ý định và phạm vi nào, ở mốc nào. Một cờ chung `daDongY=true` không đủ chứng minh điều ấy.

### 8.3. Sơ đồ quyết định trước và khi nhận đề nghị

```mermaid
flowchart TD
    A["Khách gửi xác nhận theo một ý định"] --> B{"Ý định đã có hồ sơ xử lý?"}
    B -->|"Có"| L{"Nội dung khớp yêu cầu đã ghi nhận?"}
    L -->|"Không"| M["Trả xung đột nội dung, không sửa cam kết ngầm"]
    L -->|"Có"| C["Trả hoặc tra cứu đúng kết quả cũ, không thực hiện mới"]
    B -->|"Chưa"| D{"Đủ dữ liệu bắt buộc của phương án?"}
    D -->|"Không"| E["Chỉ rõ dữ kiện thiếu, giữ ý định để khách sửa"]
    D -->|"Có"| F{"Đúng bản tiền, tập mua và chấp thuận còn dùng được?"}
    F -->|"Không"| G["Trình thay đổi và lấy lựa chọn hoặc chấp thuận mới"]
    F -->|"Có"| H{"Giữ đủ hàng, quyền và đủ điều kiện nhận đơn?"}
    H -->|"Không"| I["Không nhận phương án thiếu; giải quyết giữ tạm đúng phạm vi"]
    H -->|"Có"| J["Nhận một cam kết, chốt dữ liệu lịch sử và trả kết quả"]
    J --> K["Tiếp tục thu hoặc thực hiện theo phương thức đã chọn"]
```

Nhận diện ý định cũ nằm trước kiểm tra giỏ còn sửa được. Một giỏ đã chuyển phần chọn sang đơn có thể không còn dữ liệu như lúc đặt; nếu gửi lại bị xử lý như đặt mới trên giỏ hiện tại, hệ thống sẽ báo sai hoặc tạo đơn khác thay vì trả kết quả đã nhận.

## 9. Giữ hàng, quyền hữu hạn và xử lý yêu cầu chưa biết kết quả

Biểu mẫu đủ không giải quyết được tranh chấp món cuối. Bước chấp nhận cần kiểm tra và dành nguồn lực theo chính sách, trong cùng một quyết định nghiệp vụ có kết quả nhất quán.

### 9.1. Đủ dữ liệu khác với đã có nguồn lực

Nhãn “còn 1” cho biết một nhận định về khả dụng tại phạm vi và thời điểm nhất định. Nó không cho biết KH-71 đã sở hữu chỗ giữ. Phải biết nguồn, đơn vị, lượng và nghĩa vụ mà chỗ giữ phục vụ. Hàng mua, quà, lượt mã hoặc điểm là các loại nguồn lực khác nhau, có vòng đời khác nhau; cùng cần phân xử đúng một lần nhưng không được gộp thành một số dư.

Nếu chính sách nhận đủ A/B/G, kết quả thiếu G cũng phải được xử lý trước khi nhận phương án ấy. Có thể cửa hàng chọn chính sách cho tiếp tục không quà hoặc chọn sau, nhưng phải công bố rõ và nhận sự lựa chọn cần thiết. Không được lấy việc G có giá 0 để xóa nghĩa vụ quà khỏi quyết định.

### 9.2. Hạn giỏ, hạn báo giá và hạn giữ không thay nhau

- Hạn giỏ quyết định còn được dùng giỏ ấy để phát sinh đề nghị mới hay cần mở lại/tạo bản khác.
- Hạn báo giá quyết định bản giá/quyền/phí có còn được dùng làm căn cứ theo chính sách không.
- Hạn chờ thu/giữ quyết định khi nào giải phóng nếu chưa chuyển sang nghĩa vụ tiếp theo hợp lệ.

Giỏ có thể hết hạn sau khi O71 được chấp nhận; điều đó không tự hủy O71. Báo giá hết hạn sau khi nhận đơn không tự đổi tiền đơn. Sau thu đủ đúng hạn, đồng hồ chờ thu cũ không được giải phóng hàng đang phục vụ. Trả hàng có thể phát sinh hoàn tiền nhưng hàng nhận về còn phải kiểm tra trước khi có thể hứa bán lại.

### 9.3. Gửi lại và yêu cầu mới phải có kết quả khác nhau

| Tình huống | Cách hiểu | Kết quả không được làm |
|---|---|---|
| Cùng ý định, cùng nội dung, mất phản hồi | Gửi lại để biết kết quả lần trước | Tạo đơn/giữ/lượt/thu thứ hai |
| Cùng ý định nhưng đổi lượng hoặc phương án | Xung đột nội dung cần giải quyết | Âm thầm coi là cùng giao dịch hoặc tự bù chênh lệch |
| Kết quả lần trước chưa rõ | Chưa biết cam kết có được nhận không | Coi chưa thành công là chắc chắn thất bại rồi đặt lại |
| Khách thật sự mua thêm cùng hàng | Ý định mới, vẫn chịu nguồn lực và hạn mức chung | Từ chối mọi lần mua sau chỉ vì SKU hoặc số tiền trùng |

Hành động vô hiệu hóa nút giúp giảm bấm lặp nhưng không phải quy tắc nghiệp vụ đủ. Hai thiết bị có thể gửi đồng thời; kết nối có thể mất sau khi cửa hàng đã nhận đơn; thông báo thanh toán có thể đến lại. Dữ liệu trước xác nhận phải đủ để lần ra một ý định cụ thể và kết quả của nó, không chỉ dựa vào màn hình hiện tại.

## 10. Đầu ra cần bàn giao và cách xử lý dữ liệu thiếu

Sản phẩm phân tích nên cho nhóm thiết kế, thực hiện và nghiệm thu biết điều kiện nào thiếu, thiếu ảnh hưởng gì và khách có thể làm gì. Không chỉ ghi “hiển thị lỗi khi thiếu thông tin”.

### 10.1. Bản đồ điều kiện hoàn tất

Với mỗi điều kiện, mô tả ít nhất:

1. Phạm vi: cấp checkout, nhóm thực hiện, dòng hay đơn vị.
2. Nguồn: khách chọn, dữ liệu giao dịch, chính sách hoặc kết quả kiểm tra khả năng phục vụ.
3. Mốc kiểm tra: khi nhập, khi đổi đầu vào, trước trình tổng kết hoặc khi chấp nhận.
4. Kết quả: đạt, thiếu, không hợp lệ, đã cũ, đang chưa rõ hoặc không áp dụng.
5. Hành động: cho sửa, yêu cầu chọn lại, trình thay đổi, chặn phương án hoặc trả kết quả cũ.
6. Bằng chứng: giá trị hoặc tham chiếu bản được dùng để đối chiếu, không thu thập vượt nhu cầu.

Ví dụ: “Chọn giao tận nơi cho B nhưng thiếu nơi nhận” khác “đã nhập nơi nhận ngoài vùng B được phục vụ”. Trường hợp đầu cho bổ sung; trường hợp sau cần đổi nơi/cách nhận hoặc quyết định tập mua. Nếu dùng cùng thông báo “Nhập địa chỉ”, khách nhập lại nhiều lần vẫn không giải quyết được.

### 10.2. Dữ liệu lịch sử cần đủ nhưng không thu gom vô hạn

Bản đã chấp nhận cần truy được tập hàng, cấu hình, bên bán, phân bổ giá/giảm, quyền/quà, phí, phương thức, nơi/cách nhận, căn cứ chính sách và chấp thuận đúng bản. Tham chiếu tới bản còn truy xuất được có thể phục vụ đối chiếu; một tham chiếu trỏ vào dữ liệu luôn bị ghi đè không đủ.

Không cần sao chép toàn bộ hồ sơ khách, lịch sử đăng nhập hoặc dữ liệu thanh toán bí mật vào từng đơn. Cần chọn đúng dữ liệu phục vụ quyết định và giải thích. Với quyền theo hạng, lưu căn cứ và mốc đã dùng tốt hơn chỉ lưu hạng hiện tại rồi đọc lại hôm có khiếu nại.

### 10.3. Kết quả cho khách và vận hành phải thống nhất

- **Chưa gửi được:** chỉ rõ những dữ kiện khách có thể bổ sung; giữ các phần đã nhập hợp lệ khi có thể.
- **Đề nghị đã cũ:** đưa thay đổi có ý nghĩa và bản cần quyết định, không tự nhận đơn theo bản khác.
- **Chưa nhận do thiếu nguồn lực:** nói rõ phương án không được nhận, giữ tạm được giải quyết ra sao và lựa chọn tiếp theo nào cần khách quyết định.
- **Đã nhận:** trả tham chiếu đơn và nội dung đã chốt; phân biệt chưa thu với thu thành công.
- **Chưa biết kết quả:** cho cách theo dõi ý định ấy, không khuyên khách liên tục đặt mới.

Vận hành phải thấy được cùng một kết quả nghiệp vụ. Không để giao diện nói “đặt thất bại” trong khi kho đang giữ hàng và một O71 đã tồn tại; cũng không nói “đã hoàn tất” khi mới đủ biểu mẫu nhưng chưa nhận đơn.

## 11. Ma trận tiêu chí nghiệm thu theo kết quả quan sát được

Dùng bộ dữ kiện mục 7 khi không nêu thay đổi. Mỗi nhánh độc lập phải được khởi tạo lại đúng trạng thái; không cộng tiền hoặc lượng từ các nhánh vào ca chính.

| Mã | Tiền đề và thao tác | Kết quả cần quan sát |
|---|---|---|
| CK01 | S71 chỉ chọn A/B, C bỏ chọn và D ngừng bán chỉ đang lưu | Tổng/ngưỡng/giữ chỉ dùng A/B và quà có quyền; không chặn S71 vì D |
| CK02 | L-A yêu cầu cấu hình bắt buộc nhưng chưa có lựa chọn hợp lệ | Chưa cho nhận đề nghị; chỉ đúng dòng và lựa chọn thiếu; không tự chọn giá trị mặc định |
| CK03 | Có tên người mua nhưng thiếu CONTACT-71 bắt buộc cho giao tận nơi | Chưa đạt điều kiện liên hệ; tên không thay kênh liên hệ dùng được |
| CK04 | Khách chọn nhận tại điểm hợp lệ, không giao tận nơi | Kiểm tra dữ liệu của phương án điểm nhận; không đòi địa chỉ giao không dùng tới |
| CK05 | ADD-71 đầy đủ nhưng giả lập ngoài vùng phục vụ B | Không coi đủ chữ là đủ phục vụ; chưa nhận phương án đầy đủ A/B |
| CK06 | Tập S71, M100 và phí như ca chính | A giảm 60.000đ, B giảm 40.000đ; tiền hàng 900.000đ, khách trả 910.000đ |
| CK07 | Quà cần chọn nhưng lựa chọn còn trống | Không tự chọn G để qua điều kiện; yêu cầu quyết định theo chính sách |
| CK08 | Chọn G hợp lệ nhưng G cuối bị khách khác giữ trước nhận đơn | Chưa nhận phương án đủ A/B/G; không âm thầm bỏ hoặc thay quà |
| CK09 | Q71 còn dùng được, đủ dữ liệu và nguồn lực lúc 10:05 | Một O71 gắn I71; giữ đúng A:2/B:1/G:1; phải thu 910.000đ, thực thu 0 |
| CK10 | Chọn chuyển khoản nhưng chưa có kết quả thu | Không đánh dấu đã thu; không sinh quyền hoàn từ khoản chưa nhận |
| CK11 | ADD-71 đổi sang ADD-72 làm mất hỗ trợ 20.000đ trước xác nhận | Trình bản 930.000đ và thay đổi liên quan; cần sự đồng ý đúng bản mới |
| CK12 | Q1/Q2 cùng 910.000đ nhưng B ròng đổi 360.000 thành 380.000đ | Nhận diện khác phân bổ, áp quy tắc xác nhận thay đổi; không so duy nhất tổng |
| CK13 | G71-v8 đã trình, tab khác sửa lượng thành v9 | Không dùng đồng ý Q71-v8 để nhận nội dung v9 ngầm; trả khác biệt phù hợp |
| CK14 | Gửi Q71 đúng 10:10 hoặc sau đó | Đánh giá lại theo khoảng hiệu lực; không nhận bản hết hạn chỉ vì tổng chưa đổi |
| CK15 | Hai khách đều thấy B khả dụng 1 rồi cùng xin giữ | Chỉ một cam kết được dành B cuối; bên còn lại có kết quả thiếu rõ ràng |
| CK16 | O71 đã được nhận nhưng phản hồi mất; gửi lại I71 cùng nội dung | Trả O71; không thêm đơn, giữ, quà hoặc khoản phải thu |
| CK17 | Gửi lại I71 nhưng đổi B:1 thành B:2 | Trả xung đột nội dung hoặc quy trình thay đổi rõ; không tự coi cùng giao dịch |
| CK18 | Kết quả I71 vẫn chưa rõ | Theo dõi/giải quyết đúng ý định; không lấy giỏ hiện tại để đặt thêm lần mới |
| CK19 | Thu đủ 910.000đ lúc 10:12; tác vụ chờ thu chạy 10:20 | Không giải phóng nghĩa vụ A/B/G đã chuyển sang phục vụ; không đếm giữ/xuất hai lần |
| CK20 | Nhánh độc lập: hết giữ, B thuộc người khác, thực nhận muộn 910.000đ và kết quả đến lại | Một khoản thực thu và một nghĩa vụ hoàn toàn bộ; không lấy B lại hoặc tiếp tục ngầm |
| CK21 | Sau giao ca chính, nhận B-1 và duyệt trả theo giả định | Quyền hoàn 360.000đ từ lịch sử; B về nơi kiểm tra, chưa tự tăng khả dụng |
| CK22 | R71-B và RF71-B đang chờ; yêu cầu lặp hoặc hồ sơ khác nhắm B-1 | Không cấp quyền hoàn B-1 lần hai; khoản đang xử lý vẫn chiếm phần quyền ấy |
| CK23 | RF71-B thành công và hai thông báo cùng khoản tới | Tổng hoàn vẫn 360.000đ; ròng 550.000đ = A 540.000đ + phí 10.000đ |
| CK24 | Sau chấp nhận, hồ sơ khách đổi nơi nhận/hạng hoặc giá danh mục đổi | Không tự viết lại O71; mọi thay đổi cam kết phải qua nghiệp vụ riêng có căn cứ |

Các ca trên là yêu cầu nghiệm thu đề xuất trong bài học, không phải tuyên bố đã chạy một hệ thống thật. Dữ liệu mong đợi giúp người học phát hiện thiếu điều kiện trước khi chuyển cho nhóm thực hiện.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả nhìn thấy được | Cách sửa trong yêu cầu |
|---|---|---|
| Dùng số trường không rỗng làm thước đo duy nhất | Địa chỉ không phục vụ được vẫn qua bước chốt | Tách có giá trị, hợp lệ và nhất quán/còn hiệu lực |
| Bắt mọi khách nhập cùng một bộ trường | Nhận tại điểm vẫn bị chặn vì thiếu địa chỉ giao | Quy định bắt buộc theo phương án và mục đích thực sự |
| Cộng cả hàng bỏ chọn vào ngưỡng | Khách được mã nhờ món không mua | Chốt tập chọn và nền xét quyền theo đúng dòng/lượng |
| Chỉ lưu SKU và tổng lượng | Nhầm nhà bán, cấu hình, đơn vị hoặc vai trò quà | Định danh nghĩa vụ từng dòng và quan hệ bộ/quà |
| Chỉ so tổng trước khi nhận lại sự đồng ý | Tổng không đổi nhưng quyền hoàn hoặc lịch giao đổi ngầm | So nội dung ảnh hưởng cam kết, gồm phân bổ và phương án |
| Dùng nhãn hạng hiện tại thay căn cứ quyết định | Đơn cũ đổi quyền mỗi lần khách được nâng/hạ hạng | Chọn mốc xét, lưu căn cứ và bản lịch sử |
| Xem quà giá 0 là dữ liệu trang trí | Nhận đơn dù quà bắt buộc đã hết hoặc tự thay món | Tách quyền, lựa chọn và khả năng thực hiện quà |
| Coi chọn phương thức là đã thu | COD/chuyển khoản chưa nhận vẫn có biên nhận hoặc hoàn | Tách lựa chọn, phải thu, thực thu và trạng thái hoàn |
| Hiển thị “còn 1” như chỗ giữ của khách | Hai người đều tin mình đã được dành món cuối | Nêu mức cam kết, giữ theo nguồn và phân xử trước nhận |
| Chỉ vô hiệu hóa nút để chống lặp | Hai thiết bị vẫn tạo hai đơn hoặc hai lần giữ | Nhận diện ý định và trả kết quả cũ trước xử lý mới |
| Dùng một hạn chung cho giỏ, giá và giữ | Giải phóng hàng của đơn đã thu hoặc dùng giá hết hạn | Mô tả từng đồng hồ và sự kiện chuyển nghĩa vụ |
| Tính tiền hoàn bằng giá danh mục lúc trả | B bị hoàn 400.000đ thay 360.000đ đã trả | Giữ phân bổ lịch sử và quyền hoàn theo đơn vị |
| Thu gom dữ liệu cá nhân/thanh toán để “đủ hồ sơ” | Lưu dữ liệu không cần cho quyết định hoặc thực hiện | Thu đúng mục đích, dùng tham chiếu thích hợp, không đưa bí mật xác thực vào đơn |
| Báo “đặt thất bại” khi chưa biết kết quả | Khách đặt lại trong khi đơn trước vẫn giữ hàng | Biểu diễn kết quả chưa rõ và cách theo dõi cùng ý định |

## Bài thực hành

### Bài 1. Xác định thiếu dữ liệu hay sai phương án

Cửa hàng giả lập nhận đơn chờ trả trước. Một giỏ có X × 2 giá 250.000đ/chiếc và Y × 1 giá 200.000đ, đều được chọn. Mã P70 giảm 70.000đ nếu tiền X/Y trước mã đạt 700.000đ; chia theo tỷ trọng. Giao tận nơi phí 30.000đ, không hỗ trợ. Nhận tại điểm S1 phí 0, nhưng S1 không phục vụ Y. Liên hệ bắt buộc cho cả hai cách nhận; dữ liệu chứng từ chỉ cần khi khách chọn yêu cầu đó.

Khách chọn S1, đã có liên hệ hợp lệ, không yêu cầu chứng từ. Bản tổng kết cũ vẫn hiện giao tận nơi và 660.000đ. Khách muốn đặt nguyên X/Y, không đồng ý bỏ Y.

1. Liệt kê điều kiện chưa hoàn tất; phân biệt dữ liệu thiếu, dữ liệu không nhất quán và phương án không phục vụ được.
2. Có được bắt khách nhập địa chỉ giao để “sửa lỗi” của lựa chọn S1 không? Có được tự bỏ Y không?
3. Nếu khách đổi sang giao tận nơi, cung cấp nơi nhận phục vụ đủ X/Y và chấp thuận bản đúng, tính tiền từng dòng và tổng.
4. Sau nhận đơn, khách trả một X theo chính sách bảo lưu các món giữ và không hoàn phí đã thực hiện. Tính quyền hoàn; nêu dữ liệu trước xác nhận giúp giải thích kết quả.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Không thiếu liên hệ hoặc dữ liệu chứng từ vì lần lượt đã hợp lệ và không áp dụng. S1 không phục vụ Y là không hợp lệ với phương án nguyên X/Y. Bản tổng kết giao tận nơi không khớp S1 là không nhất quán. Chưa có phương án toàn phần được phục vụ và bản tiền đúng để nhận đơn; không thể coi tổng cũ hợp lệ vì biểu mẫu không rỗng.
2. Không bắt địa chỉ giao như điều kiện của S1. Có thể đề nghị khách chuyển sang giao tận nơi; chỉ khi khách chọn phương án ấy mới cần nơi nhận tương ứng. Không được tự bỏ Y vì khách muốn mua nguyên tập và đã không chấp thuận thay đổi.
3. X tổng 500.000đ, Y 200.000đ, đủ ngưỡng. X nhận 50.000đ giảm, ròng 450.000đ, mỗi X 225.000đ. Y nhận 20.000đ giảm, ròng 180.000đ. Tổng hàng 630.000đ, cộng phí 30.000đ thành 660.000đ. Con số bằng bản cũ không khiến bản S1 sai trở nên được chấp thuận.
4. Hoàn một X là 225.000đ, không phải giá niêm yết 250.000đ hoặc lấy nửa tổng có phí. Sau hoàn, tiền ròng 435.000đ = X còn lại 225.000đ + Y 180.000đ + phí 30.000đ. Cần bản tập mua/phương án được đồng ý, phân bổ giảm đến X-1/X-2, nguồn thu và quyền hoàn của đơn lịch sử; nhận hàng trả và tăng khả dụng là quyết định khác.

</details>

### Bài 2. Cùng tổng nhưng chưa đồng ý cùng cam kết

Ca này độc lập với bài 1. Khách K8 có A × 2 và B × 1, đã chọn đủ. Q8 lập 09:00 theo địa chỉ Z1: hai A ròng 540.000đ, B ròng 360.000đ, phí khách trả 10.000đ, tổng 910.000đ. Q8 còn dùng trước 09:10. Hệ thống giả lập yêu cầu khách đồng ý lại khi phân bổ tiền theo đơn vị, nhà bán hoặc cam kết nhận thay đổi, kể cả tổng bằng nhau.

Lúc 09:04, khách đổi sang địa chỉ Z2. Phương án vẫn đủ hàng, nhưng báo giá Q9 có hai A ròng 520.000đ, B ròng 380.000đ, phí 10.000đ, tổng 910.000đ. Q9 còn dùng trước 09:12. Khách đã xem Q9 nhưng tab cũ gửi I8 tham chiếu Q8 lúc 09:05. Chưa có đơn hoặc chỗ giữ của I8. Sau đó khách đồng ý Q9, gửi ý định đúng nội dung lúc 09:06 và cửa hàng nhận O9. Chính sách nhận đơn chờ thu 15 phút kể từ nhận.

1. Giải thích tại sao I8 không thể được nhận ngầm theo Q9.
2. Nêu bộ dữ kiện cần gắn với lần đồng ý Q9 và hạn chờ thu của O9.
3. Sau thu/giao đủ, nhận B và duyệt trả bảo lưu tiền các món giữ, không hoàn phí. Tính quyền hoàn và tiền ròng, đối chiếu với Q8.
4. Nếu phản hồi Q8 đến giao diện sau khi Q9 đã được đồng ý, hoặc I8 bị gửi lại, kết quả nên thể hiện gì?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. I8 tham chiếu Q8/Z1 trong khi đầu vào hiện tại là Z2/Q9. Dù tổng cùng 910.000đ, phân bổ A/B đổi và quyền hoàn B tăng 20.000đ; sự đồng ý theo chính sách chưa có. Cần kết quả đề nghị đã cũ và lựa chọn/đồng ý đúng bản, không tự thu/giữ theo Q9 dưới tên Q8.
2. Gắn K8, giỏ/phiên bản và tập chọn, Q9, Z2/phương án nhận, phân bổ A-1/A-2/B-1, phí, phương thức, điều kiện còn dùng và ý định đặt được nhận. O9 nhận lúc 09:06 nên hạn chờ thu là trước 09:21 theo chính sách. Hạn Q9 09:12 không tự hủy O9 đã được nhận.
3. B ròng O9 là 380.000đ; hoàn đúng một lần khoản này sau các điều kiện trả/nguồn thu phù hợp. Tiền ròng 910.000 − 380.000 = 530.000đ = hai A 520.000đ + phí 10.000đ. Nếu dùng Q8 sẽ hoàn 360.000đ, thiếu 20.000đ so với cam kết O9.
4. Phản hồi cũ không đưa giao diện quay lại Q8 hoặc đánh dấu Q8 đã được chấp thuận. I8 chưa từng được nhận phải trả trạng thái của chính nó, không tạo O8 dựa vào giỏ hiện tại hoặc mượn kết quả O9 nếu hai ý định thực sự khác nhau. Đối với ý định đã tạo O9, gửi lại cùng nội dung trả O9; nếu khách muốn mua thêm, cần ý định mới chịu nguồn lực chung.

</details>

### Bài 3. Món cuối, dữ liệu đầy đủ và tiền đến sau hết giữ

Ca này độc lập. Cửa hàng bán M × 2 giá 300.000đ/chiếc và N × 1 giá 400.000đ. Mã V100 giảm 100.000đ trên M/N nếu tiền trước mã đạt 1.000.000đ, chia theo tỷ trọng. Phí khách trả 20.000đ, không có quà, điểm hoặc hỗ trợ khác. Nguồn phục vụ ban đầu có M:2/N:1. Hai khách K1/K2 đều đã nhập đủ dữ liệu hợp lệ và thấy cùng khả dụng. Chính sách nhận nguyên tập, không nhận thiếu ngầm; giữ chỉ phát sinh khi phân xử nhận đề nghị.

K1 được nhận O1 lúc 15:00, chờ thu đến trước 15:15; K2 không giữ được N. Giả định O1 không có khoản thu trước hạn, hết giữ hợp lệ lúc 15:15, toàn bộ M/N được giải phóng và N sau đó được dành cho giao dịch khác. Cửa hàng không tiếp tục O1 khi thiếu N. Lúc 15:18 có khoản thu thực sự của O1, thông báo thành công đến hai lần. Đồng thời K1 mở giỏ cũ và bấm gửi lại cùng ý định O1.

1. Tính tiền phải thu của O1 và phân bổ từng đơn vị.
2. Nêu kết quả đúng cho K2; vì sao dữ liệu đủ và nút xác nhận sáng chưa bảo đảm có N?
3. Xác định kết quả hàng/tiền sau 15:18. Phân biệt nghĩa vụ hoàn và hoàn thành công.
4. Đề xuất ít nhất bốn điều kiện nghiệm thu cho gửi lại, thông báo lặp, giỏ cũ và dữ liệu cần giữ để xử lý tình huống.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. M tổng 600.000đ nhận 60.000đ giảm, ròng 540.000đ, mỗi M 270.000đ. N nhận 40.000đ giảm, ròng 360.000đ. Hàng ròng 900.000đ, tổng phải thu 920.000đ.
2. K2 chưa được nhận nguyên tập nếu thiếu N; không coi thành công với M riêng và không giữ mã cũ trên một tập bị bỏ món ngầm. Đủ dữ liệu chỉ cho biết đề nghị có thể được phân xử; nhãn khả dụng là nhận định có thời điểm, không phải chỗ giữ riêng. K1 đã nhận N cuối nên K2 phải có kết quả thiếu cùng lựa chọn tiếp theo cần quyết định.
3. Ghi một khoản thực thu 920.000đ cho O1, không nhân vì hai thông báo. Không lấy N của giao dịch khác hoặc tự phục hồi giữ cũ. Theo nhánh không tiếp tục, tạo một nghĩa vụ hoàn toàn bộ 920.000đ. Khi mới gửi hoàn, ghi đang xử lý, không ghi đã hoàn; chỉ kết quả thành công phù hợp mới giảm tiền thực giữ. Không cộng hoàn một phần N 360.000đ vào khoản hoàn toàn bộ của nhánh này.
4. Có thể kiểm chứng: gửi lại ý định cũ trả O1/trạng thái hiện có dù giỏ đã đổi; thông báo thu lặp không tạo khoản thu/hoàn thứ hai; kết quả chưa rõ của hoàn vẫn chiếm nghĩa vụ đã gửi; mở giỏ cũ không cho đặt mới bằng bản tiền hoặc chỗ giữ hết hạn; cùng ý định nhưng đổi lượng trả xung đột; dữ liệu gồm bản tập mua/phân bổ, nguồn/phiên bản giữ và giải phóng, I1/O1, giao dịch thu thực tế, quyết định không tiếp tục và từng trạng thái hoàn. Một đề nghị mua mới cần ý định mới và phải kiểm tra lại nguồn hiện tại.

</details>

### Bài 4. Thiết kế bộ dữ liệu chấp nhận khi chuyển từ giao tận nơi sang nhận tại điểm

Tình huống độc lập. Giỏ G51-v5 của KH-51 lưu P × 2 giá 240.000đ/chiếc, Q × 1 giá 320.000đ và R × 1 giá 90.000đ. Chỉ P/Q được chọn. P/Q là hàng tiêu chuẩn bán theo chiếc bởi An, không còn lựa chọn biến thể/cấu hình bắt buộc bỏ trống; KH-51 có quyền dùng giỏ và các dữ kiện khác của tập mua đã hợp lệ. Mã M80 giảm 80.000đ nếu tiền P/Q trước mã từ 800.000đ, chia theo tỷ trọng tiền trước mã. Quà K giá 0đ được hưởng nếu tiền P/Q sau mã từ 720.000đ; KH-51 đã chọn đúng món K trước xác nhận, quyền quà phải được xét cùng bản tiền. Phần nguồn ban đầu có P:2/Q:1/K:1, không giữ khi thêm giỏ; cửa hàng nhận nguyên tập gồm quà, không tự bỏ món.

Q51 tính cho giao tận nơi Z1: phí 35.000đ, hỗ trợ 15.000đ, khách trả phí 20.000đ. Lúc 11:03 KH-51 đổi sang nhận tại điểm T1. T1 phục vụ đủ P/Q/K, phí 0đ, không có hỗ trợ giao; yêu cầu đầu mối nhận, liên hệ dùng được và mã điểm T1. Không yêu cầu địa chỉ giao hoặc thông tin chứng từ nếu khách không yêu cầu chứng từ. Đầu mối đã có, nhưng liên hệ còn thiếu; giao diện vẫn hiện tổng của Q51 và phương án Z1. Khách chưa từng có đơn hoặc chỗ giữ cho lượt này.

Sau khi khách bổ sung liên hệ hợp lệ và chọn rõ T1, Q52 được lập lúc 11:04 theo G51-v5, còn hiệu lực trước 11:14, phương thức chuyển khoản. Khách đồng ý Q52, I51 được nhận thành O51 lúc 11:08, giữ đủ và chờ thu đến trước 11:23. Ca chính thu đủ 11:16, xuất/giao đủ ở T1. Sau đó nhận trả P-2, bảo lưu giá hàng giữ và miễn thu hồi K theo chính sách riêng của ca; không có phí để hoàn. RF51-P2 đang chờ rồi cùng một xác nhận thành công đến hai lần. R không được mua trong O51.

1. Lập danh sách dữ kiện thiếu, dữ kiện không nhất quán và dữ kiện không áp dụng trước Q52; nêu thao tác cần khách thực hiện, không tự chọn thay khách.
2. Tính phân bổ M80 theo P-1/P-2/Q-1, quyền K và tổng Q51/Q52; giải thích vì sao cùng tập hàng vẫn phải thay bản chấp thuận.
3. Thiết kế đầu ra nhận O51 bằng ít nhất sáu nhóm thông tin và xác định hai hạn 11:14/11:23 dùng cho quyết định nào. Có được đòi giao dịch thu thành công trước hành động gửi xác nhận trong chính sách này không?
4. Tính quyền hoàn P-2, hạn mức còn lại khi RF51-P2 chờ và tiền ròng sau thành công lặp. Nêu kết quả đối với R, K và khả dụng P nhận trả.
5. Nhánh thay thế: O51 chưa thu đến hết giữ hợp lệ 11:23, Q được dành cho đơn khác; không tiếp tục thiếu Q. Khoản thực thu 11:25 đến lặp. Xác định tiền phải hoàn, trạng thái và tác động lên Q; không trộn với ca P-2.
6. Viết tối thiểu bốn GWT để kiểm chứng liên hệ thiếu, phương án mới, gửi lại I51 và hồ sơ trả khi đang chờ. Nêu kết quả khi cùng I51 nhưng đổi Q:1 thành Q:2.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. Liên hệ bắt buộc còn thiếu; cần cho KH-51 bổ sung và kiểm tra theo T1. Tổng/phương án Z1 của Q51 không nhất quán với lựa chọn T1, cần tính và trình Q52; không chữa bằng cách bắt nhập địa chỉ giao. Dữ kiện chứng từ không áp dụng do khách không yêu cầu; địa chỉ giao không áp dụng cho nhận T1. Khách cần xác nhận đúng T1, đầu mối/liên hệ, K đã chọn, phương thức và bản Q52; không lấy giá trị mặc định làm sự đồng ý.
2. P tổng 480.000đ, Q 320.000đ, nền 800.000đ đủ mã. P giảm 48.000đ, mỗi P giảm 24.000đ và còn 216.000đ; Q giảm 32.000đ, còn 288.000đ. Tổng hàng 720.000đ đúng ngưỡng quà K; K có giá 0đ nhưng vẫn cần giữ và giao. Q51 là 720.000 + 35.000 − 15.000 = 740.000đ; Q52 là 720.000đ. R không đóng góp nền hoặc tiền. Đổi nơi/cách nhận, phí và điều kiện liên hệ làm Q51 không còn là bản khách đang mua; phải chấp thuận Q52 chứ không chỉ cập nhật một con số.
3. Có thể dùng bảy nhóm: (a) KH-51/G51-v5 và P:2/Q:1, R bỏ chọn; (b) hàng P/Q tiêu chuẩn, không còn cấu hình bắt buộc bỏ trống, bán theo chiếc bởi An và nghĩa vụ từng đơn vị; (c) T1, đầu mối và tham chiếu liên hệ hợp lệ; (d) M80, K đã chọn, phân bổ 216.000/216.000/288.000, phí 0đ; (e) chuyển khoản, nhận đơn chờ thu, thực thu 0đ khi nhận; (f) sự đồng ý Q52/I51 lúc 11:08; (g) kết quả giữ P:2/Q:1/K:1 và O51, hạn chờ thu, tham chiếu nguồn. Hạn Q52 11:14 chặn dùng Q52 cho đề nghị mới hết hiệu lực; không tự hủy O51 đã nhận 11:08. Hạn 11:23 dùng cho chờ thu/giữ khi chưa chuyển giai đoạn. Chính sách không đòi đã thu trước hành động gửi xác nhận; thu 11:16 trong hạn chuyển nghĩa vụ sang phục vụ, đồng hồ cũ không được giải phóng sau đó.
4. Quyền P-2 là 216.000đ. Khi đã gửi RF51-P2 đúng số ấy, quyền còn được cấp thêm cho chính P-2 là 0đ kể cả kết quả chưa rõ; hồ sơ khác không được chiếm lại cùng đơn vị. Hai xác nhận thành công chỉ làm hoàn lũy kế 216.000đ; tiền ròng 720.000 − 216.000 = 504.000đ = P-1 216.000 + Q 288.000. R vẫn lưu trong giỏ, không bị xóa vì O51; K được miễn thu hồi có căn cứ của ca, không sinh tiền hoàn; P nhận về còn ở nơi kiểm tra, chưa tự tăng khả dụng.
5. Ghi một thực thu 720.000đ gắn giao dịch của O51 và một nghĩa vụ hoàn toàn bộ 720.000đ. Khi mới tạo/gửi hoàn là đang xử lý; chỉ kết quả thành công mới ghi đã hoàn và tiền ròng về 0đ. Không lấy Q của đơn khác hoặc tự phục hồi giữ O51; không cộng thêm khoản P-2 216.000đ vì đây là nhánh không giao hàng, thay cho ca chính. Giữ dấu vết giải phóng và quyết định không tiếp tục để giải thích vì sao có thực thu nhưng không phục vụ.
6. Bộ GWT có thể là: (a) Given chọn T1 nhưng thiếu liên hệ, When xác nhận, Then chỉ rõ liên hệ thiếu và chưa nhận đơn; (b) Given chỉ đồng ý Q51/Z1, When gửi trong ngữ cảnh T1/Q52, Then trả bản cần đồng ý và không tự chốt Q52; (c) Given I51 đã nhận O51, When gửi lại cùng nội dung dù giỏ chỉ còn R, Then trả O51, không thêm giữ/đơn/thu; (d) Given RF51-P2 còn chờ, When hồ sơ khác nhắm P-2, Then không cấp thêm quyền hoàn và dẫn về kết quả đang xử lý. Cùng I51 đổi Q:2 phải trả xung đột nội dung hoặc quy trình thay đổi có căn cứ, không sửa O51 ngầm; ý định mới thật sự mua thêm phải được kiểm tra nguồn hiện tại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một địa chỉ không rỗng có thể vẫn không đạt điều kiện trước xác nhận, và lỗi “thiếu” khác “ngoài vùng phục vụ” ở lựa chọn tiếp theo nào?
2. Khi nào mã điểm nhận có thể thay địa chỉ giao nhưng không thay yêu cầu liên hệ hoặc cấu hình hàng?
3. Vì sao một tổng 910.000đ không đủ làm bằng chứng khách đã đồng ý cùng giao dịch?
4. Tại sao phải tra kết quả ý định cũ trước khi kiểm tra giỏ hiện tại còn được chốt không?
5. Nếu báo giá hết hạn sau nhận đơn nhưng trước thu đúng hạn, dữ liệu nào còn được dùng? Điều gì khác khi khoản thu tới sau giải phóng hợp lệ?
6. Trong O71, vì sao chọn chuyển khoản chưa tạo quyền hoàn, còn nhận trả B không tự làm B bán được ngay?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Địa chỉ có chữ có thể không được phương án phục vụ, hoặc khác địa chỉ dùng tính phí. Thiếu thì cho bổ sung dữ kiện cần thiết; ngoài vùng thì cần chọn nơi/cách nhận hoặc tập mua khác có chấp thuận; nhập lại cùng địa chỉ không chữa được giới hạn phục vụ.
2. Khi chính phương án nhận tại điểm dùng điểm cụ thể và không giao tận nơi, địa chỉ giao không áp dụng. Cửa hàng vẫn cần biết ai nhận, cách liên hệ cần thiết và biến thể/cấu hình phải giao; ba nhóm phục vụ ba quyết định khác nhau nên không thay thế nhau.
3. Tổng không thể hiện nhà bán, cấu hình, lịch nhận, tập chọn hoặc phân bổ hoàn. Q1/Q2 cùng 910.000đ mà B 360.000/380.000đ khác cam kết; cần sự đồng ý đúng bản nội dung theo quy tắc thay đổi đã chọn.
4. Nhận đơn có thể đã chuyển phần chọn ra khỏi giỏ. Nếu đọc giỏ hiện tại trước, lần gửi lại có thể bị báo thiếu hoặc đặt nhầm phần còn lại. Trả kết quả I71/O71 trước xử lý mới bảo toàn đúng một cam kết và cho phép giải quyết kết quả chưa rõ.
5. Bản lịch sử của đơn đã được nhận vẫn là căn cứ, không bị hạn báo giá viết lại; thu đúng hạn chuyển hàng sang nghĩa vụ phục vụ. Nếu trước đó chưa thu và đã hết/giải phóng giữ hợp lệ, tiền tới muộn không giành lại hàng; phải ghi thực thu rồi xử lý theo quyết định tiếp tục hay hoàn của nhánh, không bỏ qua tiền.
6. Lựa chọn chỉ xác định cách dự định trả; quyền hoàn tiền cần căn cứ thực thu và quyết định phù hợp. Nhận B liên quan lượng và chất lượng hàng trả, trong khi hoàn là sổ tiền; B cần kiểm tra điều kiện bán lại trước khi tăng khả dụng, không phụ thuộc việc thông báo hoàn vừa thành công.

</details>

## Checklist nghiệm thu

- [ ] Ma trận chỉ rõ dữ kiện bắt buộc/tùy chọn/không áp dụng theo từng cách nhận và phương thức được hỗ trợ.
- [ ] Tập chọn, lượng và quan hệ bộ/quà không lấy hàng bỏ chọn để đạt ngưỡng hoặc giữ thừa.
- [ ] Mỗi dòng đủ biến thể, cấu hình, nhà bán, đơn vị và nghĩa vụ nhận để không còn lựa chọn bắt buộc bỏ trống.
- [ ] Kiểm tra tách biệt thiếu giá trị, không hợp lệ, không nhất quán và đã cũ; mỗi kết quả có hành động khách thực hiện được.
- [ ] Nơi nhận, liên hệ và phạm vi phục vụ khớp chính bản dùng tính giá/quyền/phí; không thu dữ liệu không phục vụ giao dịch.
- [ ] Bản tiền khớp tổng con theo đơn vị, phân biệt giảm với nguồn trả; ca Q71 đạt 270.000/270.000/360.000 và phí 10.000đ.
- [ ] Sự đồng ý gắn đúng chủ thể, nội dung, phiên bản và ý định; cùng tổng khác phân bổ không được chốt ngầm.
- [ ] Giữ đủ hàng/quà/quyền theo chính sách mới nhận; thiếu món cuối không tự bỏ/thay và không làm treo giữ của ý định bị từ chối.
- [ ] Gửi lại cùng nội dung trả đúng kết quả cũ; đổi nội dung dưới cùng ý định có kết quả xung đột, chưa rõ không bị coi thất bại chắc chắn.
- [ ] Hạn giỏ, hạn báo giá và hạn chờ thu độc lập; thu đủ đúng hạn chuyển nghĩa vụ, tác vụ hạn cũ không giải phóng sai hàng.
- [ ] Ca thu muộn không tiếp tục có một thực thu và một nghĩa vụ hoàn toàn bộ; trạng thái chờ/thành công không lẫn và không lấy lại hàng đã cam kết cho người khác.
- [ ] Trả B của O71 chỉ hoàn 360.000đ một lần, ròng 550.000đ; giữ căn cứ lịch sử và kiểm tra hàng trả trước bán lại.

## Kết luận

Hoàn tất dữ liệu trước xác nhận mua nghĩa là làm cho một quyết định có thể hiểu, thực hiện và đối chiếu đúng: tập hàng, quyền, tiền, phương án nhận, phương thức và sự đồng ý đều thuộc cùng một đề nghị. Nhận đơn sau đó vẫn phải giải quyết nguồn lực cùng các kết quả chưa rõ, còn tiền và quyền đã chốt phải được bảo toàn theo từng đơn vị khi thực hiện hoặc trả một phần.

## Tài liệu tham khảo

1. [Shopify Help Center — Editing the checkout form options](https://help.shopify.com/en/manual/checkout-settings/checkout-form-options). Tra cứu cách phân định thông tin liên hệ, tên và địa chỉ bắt buộc/tùy chọn trong checkout; dùng như ví dụ nền tảng để xây ma trận theo phương án, không coi cấu hình của một sản phẩm là quy tắc chung cho mọi cửa hàng.
2. [commercetools — Carts API](https://docs.commercetools.com/api/projects/carts). Tra cứu mô hình giỏ, phiên bản, dòng hàng, địa chỉ, giảm và thông tin giao; đối chiếu việc lấy lại giỏ không tự bảo đảm giá/quyền hiện hành, cần có bước tái đánh giá phù hợp.
3. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests). Tra cứu nguyên tắc nhận diện lần gửi lại cùng yêu cầu và phát hiện nội dung khác dưới cùng khóa; đây là tham khảo cho ranh giới thao tác tiền, không thay thiết kế ý định đặt, hạn mức và nguồn lực cấp đơn.

Các số tiền, hạn và chính sách nhận/giữ/hoàn trong bài là giả định nghiệp vụ của từng ca học, không được suy thành chính sách mặc định của các nền tảng tham khảo.
