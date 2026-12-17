# Xác định thông tin định danh và tham chiếu giữa giỏ với đơn

> **Trọng tâm bài học:** Thiết kế định danh và tham chiếu có lượng để lần từ phần giỏ đã chọn đến đúng tập đơn, giá đã chốt và quyền hoàn của từng phần mua. **Nguyên tắc cốt lõi:** Một ý định gửi lại chỉ được tạo tác động một lần; mọi đơn đã chấp nhận phải giữ căn cứ lịch sử độc lập với giỏ hiện tại, kể cả khi tổng tiền hoặc SKU trùng nhau.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt giỏ, dòng giỏ, phiên bản, phần chọn, đề nghị mua, kết quả chấp nhận và dòng đơn bằng ý nghĩa cùng phạm vi duy nhất của từng mã.
- Thiết kế ánh xạ nguồn–đích có lượng, vai trò và bản phân bổ tiền cho mua một phần, gộp nguồn và tách đơn theo nhà bán.
- Tính phần giỏ còn lại, nghĩa vụ tiền và quyền hoàn một phần từ bản đã chấp nhận mà không dựa vào dữ liệu giỏ hoặc giá hiện tại.
- Phân xử gửi lại cùng nội dung, xung đột nội dung, kết quả chưa rõ và ý định mua mới bằng kết quả quan sát được.
- Kiểm chứng các tham chiếu khi tranh món cuối, nhận tiền muộn hoặc nhận nhiều thông báo hoàn, đồng thời giới hạn dữ liệu theo quyền xem.

## 1. Định danh để biết đang tiếp tục giao dịch nào, không chỉ để tìm một màn hình

Khách thêm ba bình nước và một chiếc túi vào giỏ, chọn mua hai bình cùng túi, rồi bấm xác nhận. Kết nối bị ngắt trước khi màn hình trả kết quả. Khách bấm lại, sau đó thêm một bình mới vào phần giỏ còn lại. Nếu cửa hàng chỉ dựa vào mã sản phẩm và mã khách, lần bấm lại có thể tạo đơn thứ hai hoặc lấy nhầm bình vừa thêm. Nếu chỉ lưu một trường “đã chuyển thành đơn”, hệ thống có thể không giải thích được hai bình nào đã mua, một bình nào vẫn trong giỏ và bản giá nào làm căn cứ hoàn tiền.

Thông tin định danh và tham chiếu giải quyết ba câu hỏi khác nhau:

1. **Đối tượng nào?** Đây là giỏ, dòng giỏ, bản lựa chọn, lần đề nghị mua hay đơn hàng nào?
2. **Bản nào và trong phạm vi nào?** Khách đồng ý nội dung của phiên bản nào, với nhà bán, đơn vị hàng và quyền lợi nào?
3. **Liên hệ bằng sự kiện gì?** Dòng đơn bắt nguồn từ phần lượng nào đã được chấp nhận, chứ không chỉ “có cùng SKU” với dòng giỏ?

Bài này tập trung vào dữ liệu nghiệp vụ nối giỏ với đơn. Các mã như `G17`, `I17`, `O17` là nhãn ngắn để đọc ví dụ; không phải yêu cầu về thuật toán sinh mã. Một dự án có thể dùng mã khác, nhưng phải giữ được ý nghĩa, phạm vi duy nhất và các mối liên hệ cần đối chiếu. Không cần dạy lại kỹ thuật BA chung để nhận ra rằng một tổng tiền đúng vẫn có thể thuộc nhầm giao dịch.

### 1.1. Ba kết quả cần chứng minh được

- **Không nhân ý định:** cùng một đề nghị mua được gửi lại không tạo thêm đơn, thêm giữ hàng, thêm lượt ưu đãi hoặc thêm lần loại lượng khỏi giỏ.
- **Không mất ý định:** phần khách chưa mua và phần mới thêm không bị xóa khi cửa hàng cập nhật kết quả của lần mua trước.
- **Không viết lại lịch sử:** thay danh mục, giá, địa chỉ hiện tại hoặc giỏ hiện tại không đổi nội dung đã chấp nhận của đơn cũ.

Một mô hình tham chiếu chỉ phục vụ tra cứu “mở đơn từ giỏ” là chưa đủ. Nó còn phải dùng được khi kết quả chưa rõ, một lần mua sinh nhiều đơn, một dòng được tách lượng, nhận hàng nhiều đợt và khách chỉ trả một món.

## 2. Tách các đối tượng thường bị dùng chung một mã

### 2.1. Bảng phân biệt định danh

| Đối tượng | Nó định danh điều gì? | Không được coi là điều gì? | Ví dụ trong bài |
|---|---|---|---|
| Giỏ | Nơi lưu một tập ý định mua còn được tiếp tục theo chính sách | Một lần mua duy nhất hoặc đơn đã được nhận | `G17` |
| Dòng giỏ | Một lựa chọn mua có cùng ý nghĩa về hàng, nhà bán, cấu hình và điều kiện | Mã sản phẩm danh mục hoặc vị trí hiển thị | `CL-A` |
| Phiên bản giỏ | Một trạng thái nội dung để phát hiện bản cũ và giải thích thay đổi | Một giỏ mới hoặc một đơn mới | `G17/v7` |
| Bản lựa chọn mua | Phần dòng và lượng khách định mua trong lần này | Toàn bộ giỏ hoặc lượng hàng đã được giữ | `S17` |
| Bản báo giá | Nội dung tính tiền cùng phạm vi, căn cứ và hiệu lực đã xác định | Một lần thu tiền hoặc bảo đảm còn hàng nếu chưa có giữ | `Q17/v1` |
| Phiên xác nhận mua | Ngữ cảnh khách hoàn tất dữ liệu và xem lại trước xác nhận | Định danh chống tạo trùng của mọi thao tác tương lai | `CK17` |
| Đề nghị mua | Một ý định cụ thể gửi đến ranh giới chấp nhận, với nội dung xác định | Mỗi lần truyền qua mạng hoặc mỗi lần tải trang | `I17` |
| Kết quả chấp nhận | Quyết định nhận hoặc không nhận phần mua và tập đơn liên quan | Chỉ một thông báo giao diện | `AR17` |
| Đơn nghiệp vụ | Cam kết bán đã được cửa hàng chấp nhận trong phạm vi của đơn | Mã giỏ hoặc mã giao dịch ngân hàng | `O17` |
| Dòng đơn | Hàng, lượng, điều kiện và tiền theo cam kết đơn | Liên kết động đến dòng giỏ đang sửa | `OL-A`, `OL-B` |
| Phần phân bổ nguồn | Liên hệ có lượng từ nguồn giỏ đã chốt sang đích đơn | Bản sao thứ hai của lượng hàng phải giao | `M-A17` |

Một sản phẩm A có thể xuất hiện ở hai dòng giỏ vì khác nhà bán hoặc khác cấu hình khắc tên. Hai dòng đơn của hai lần mua cũng có thể cùng SKU. Do đó `SKU=A` không trả lời được “đây có phải cùng một lần mua không?”. Mã SKU là tham chiếu đến loại hàng; mã dòng giao dịch phân biệt nghĩa vụ cụ thể.

### 2.2. Mã khách không thay thế mã giỏ hoặc mã đề nghị mua

Cùng một khách có thể có giỏ thường, luồng Mua ngay và phần lưu mua sau. Hai khách khác nhau có thể mua cùng SKU vào cùng thời điểm. Khách vãng lai có thể đăng nhập trong hành trình, còn người nhận có thể không phải người mua. Vì vậy, tham chiếu chủ thể giúp kiểm tra quyền truy cập và quyền hưởng ưu đãi, nhưng không thay thế định danh của giỏ, phần chọn hay đề nghị mua.

Nếu hệ thống chuyển quyền quản lý giỏ khi đăng nhập, phải biết nguồn khách vãng lai nào được nhập vào giỏ tài khoản, phần lượng nào đã nhập và quyết định nhập nào được gửi lại. Không được dùng việc đổi mã khách làm lý do coi các đơn đã chấp nhận là giao dịch mới.

### 2.3. Mã nội bộ, mã công khai và mã bên ngoài

| Nhóm mã | Mục đích | Quy tắc cần đặc tả |
|---|---|---|
| Định danh nội bộ ổn định | Liên kết các hồ sơ trong phạm vi quản lý của hệ thống | Không tái sử dụng cho đối tượng khác; không đổi khi đổi cách hiển thị |
| Mã đơn khách nhìn thấy | Tra cứu, thông báo và trao đổi với hỗ trợ | Nêu phạm vi duy nhất: toàn nền tảng, theo nhà bán hoặc theo kênh; không suy từ chữ số rằng là cùng đơn |
| Mã tham chiếu đối tác | Đối chiếu với cổng thanh toán, kho hoặc nhà bán | Luôn lưu cùng loại nguồn, hệ thống nguồn và phạm vi tài khoản cần thiết |
| Mã thao tác hoặc thông điệp | Theo dấu một lần gửi hoặc một kết quả được nhận | Không dùng thay mã ý định nghiệp vụ; nhiều thông điệp có thể là cùng một kết quả |

“Mã 00123” của hai nhà bán chưa chắc là cùng đơn. Ngược lại, mã công khai đổi cách định dạng không làm đơn nội bộ biến thành đơn mới. Tài liệu bàn giao phải nói rõ mỗi trường trả lời câu hỏi nào thay vì gọi tất cả là `reference`.

## 3. Chốt phạm vi duy nhất, tính ổn định và vòng đời của từng mã

### 3.1. Phạm vi duy nhất cần viết thành điều kiện kiểm chứng được

Không nhất thiết mọi mã đều duy nhất trên toàn cầu. Điều cần thiết là khi có đủ ngữ cảnh đã quy định, cửa hàng chỉ tìm được đúng một đối tượng hoặc một nhóm có chủ đích. Ví dụ, một mã đơn nhà bán chỉ duy nhất trong phạm vi nhà bán; khi đối chiếu phải dùng cặp nhà bán và mã đơn. Nếu bỏ ngữ cảnh, hai hồ sơ có thể bị gộp nhầm.

Với đề nghị mua, cần thống nhất ít nhất các điểm sau:

- Mã đề nghị dùng cho một chủ thể được phép thao tác, một ngữ cảnh mua và một nội dung nghiệp vụ xác định.
- Gửi lại cùng mã với cùng nội dung là hỏi tiếp hoặc tiếp tục chính đề nghị đó.
- Gửi cùng mã nhưng khác phần mua, báo giá hoặc phương án giao không được coi là cập nhật ngầm; phải trả xung đột rõ.
- Tạo ý định mua mới sau khi kết quả trước đã được giải quyết phải có định danh mới, kể cả hàng và tổng tiền giống hệt.
- Khoảng thời gian hệ thống còn nhận diện được một lần gửi lại phải đủ cho chính sách phục hồi của hành trình; hết thời hạn lưu kết quả không tự chứng minh đề nghị trước chưa từng thành đơn.

Không dùng thời gian máy khách hoặc việc người dùng đóng trình duyệt để kết luận một ý định đã hết tồn tại. Cửa hàng phải kiểm tra kết quả đã chấp nhận, giữ đang có và nghĩa vụ tiền còn mở.

### 3.2. Những thay đổi không làm mất định danh đối tượng

Đổi nhãn hiển thị, sắp xếp giỏ, sửa mô tả sản phẩm hoặc cập nhật số điện thoại trong hồ sơ không tự tạo dòng giỏ mới. Ngược lại, đổi từ bình không khắc sang bình khắc có thể làm thay đổi đối tượng mua, nguồn lực và giá. Dự án có thể giữ mã dòng rồi tăng phiên bản, hoặc tạo dòng mới và lưu quan hệ thay thế. Cả hai đều cần chứng minh được nội dung trước và sau, phần lượng bị tác động và điểm khách đã đồng ý.

Không quyết định bằng một quy tắc kỹ thuật “mọi sửa đổi đều giữ mã” hoặc “mọi sửa đổi đều tạo mã”. Hãy hỏi thay đổi đó có làm khách mua một lời hứa khác không và lịch sử nào còn phải giải thích. Mã chỉ hữu ích khi vòng đời của nó phù hợp với nghiệp vụ.

### 3.3. Những trường hợp không được tái sử dụng mã cũ

- Một đơn bị hủy rồi khách đặt lại: đây là đề nghị mới, không phải gửi lại đề nghị cũ để làm sống lại đơn hủy.
- Một giỏ hết hạn được khôi phục nội dung vào giỏ mới: cần liên hệ nguồn khôi phục nếu có, nhưng không giả rằng báo giá và chỗ giữ cũ vẫn hiệu lực.
- Một dòng đã chuyển sang đơn, sau đó khách thêm đúng SKU lần nữa: phần thêm mới vẫn là ý định mới trong giỏ, không thuộc lượng đã mua.
- Một hồ sơ trả khác được mở cho cùng đơn vị đã trả: mã hồ sơ mới không làm phát sinh quyền hoàn mới cho đơn vị ấy.

## 4. Đóng băng bản nguồn trước khi chuyển thành cam kết đơn

### 4.1. Không để đơn trỏ động vào giỏ đang thay đổi

Một tham chiếu `order.cart_id = G17` giúp tìm được giỏ nguồn, nhưng không đủ tái dựng nội dung đã chấp nhận. Nếu G17 hiện chỉ còn A × 1 và C × 1, không thể suy rằng O17 đã mua các món đó. Phải giữ bản nguồn hoặc dữ kiện bất biến tương đương của lần mua: giỏ, phiên bản, phần chọn, báo giá, người hưởng quyền và phương án khách đồng ý.

Đơn có thể lưu các trường sao chép đã chốt hoặc trỏ đến hồ sơ lịch sử bất biến, tùy thiết kế. Yêu cầu nghiệp vụ là sau này đọc lại phải ra đúng hàng, lượng, tiền và điều kiện đã chấp nhận. Một đường dẫn tới bản hiện hành có thể bị chỉnh sửa không đáp ứng yêu cầu đó.

### 4.2. Dữ liệu tối thiểu của bản nguồn

| Cụm dữ liệu | Cần trả lời được | Ví dụ |
|---|---|---|
| Nguồn ý định | Giỏ và phiên bản nào, nguồn Mua ngay hay giỏ thường? | `G17/v7`, nguồn giỏ thường |
| Phần chọn | Dòng nào, lượng bao nhiêu, đơn vị nào? | `CL-A:2 chiếc`, `CL-B:1 chiếc` |
| Nội dung hàng | SKU, nhà bán, cấu hình, vai trò mua/bộ/quà nào? | A không khắc, hàng mua; G là quà |
| Căn cứ tiền | Báo giá và bản phân bổ nào, loại tiền và đơn vị nhỏ nhất? | `Q17/v1`, VND nguyên đồng |
| Quyền hữu hạn | Lượt mã, điểm hoặc suất quà nào được xét và chốt? | Một lượt M100 và một suất G |
| Xác nhận | Khách đồng ý bản nào, với ngữ cảnh giao và thu nào? | `CA17`, đồng ý Q17/v1 |
| Kết quả | Đề nghị nào được nhận, tạo các đơn nào? | `I17 → AR17 → O17` |

Không nhất thiết lưu lại mọi dữ liệu phân tích hoặc mọi lần rê chuột. Chỉ giữ đủ căn cứ cần để giải thích giao dịch, đúng quyền xem và chính sách lưu trữ của dự án. Ảnh chụp màn hình tổng tiền không thay cho bản phân bổ tiền có cấu trúc và định danh từng phần mua.

### 4.3. Cùng tổng tiền chưa chắc là cùng nội dung

Q17 có thể tính A mỗi chiếc 270.000đ, B 360.000đ và phí 30.000đ, tổng 930.000đ. Q18 độc lập có thể tính A mỗi chiếc 280.000đ, B 340.000đ và phí 30.000đ, tổng vẫn 930.000đ. Nếu khách trả B, hai bản đưa đến quyền tiền hàng lần lượt 360.000đ và 340.000đ theo giả định bảo lưu phần còn lại.

Vì vậy, đối chiếu nội dung của đề nghị không được chỉ so `total=930000`. Cần xác định đúng phần mua, cấu hình, bản tiền và điều kiện mà khách đã chấp nhận. Cùng mã I17 với Q18 thay cho Q17 là xung đột, không phải một bản gửi lại hợp lệ chỉ vì tổng không đổi.

## 5. Liên hệ nguồn–đích phải có lượng, vai trò và căn cứ tiền

### 5.1. Không mặc định một dòng giỏ chỉ sinh một dòng đơn

Các quan hệ dưới đây là những khả năng cần đặc tả, không phải yêu cầu mọi hệ thống đều phải hỗ trợ:

| Tình huống | Quan hệ hợp lý cần mô tả | Điều kiện đối chiếu |
|---|---|---|
| Chọn một phần lượng của dòng | Một dòng giỏ cấp nguồn cho lượng đã mua; phần khác còn trong giỏ | Lượng chuyển không vượt phần đã chấp nhận |
| Tách theo nhà bán hoặc điều kiện thực hiện | Một lần đề nghị mua có nhiều đơn và nhiều dòng đích | Tổng phần chuyển khớp phần được nhận, không cộng trùng cùng đơn vị |
| Gộp hai nguồn tương đương | Nhiều phần nguồn đi vào một dòng đích | Lưu lượng đóng góp của từng nguồn và không nhập một nguồn hai lần |
| Bộ có thành phần | Dòng thương mại và dòng thành phần có liên hệ cha–con | Không cộng giá bộ và giá thành phần hai lần |
| Quà sinh từ quyền lợi | Dòng quà gắn quyền của tập mua, có thể không do khách tự thêm | Không dựng một lượng hàng mua giả để làm nguồn quà |
| Hàng thay thế được khách chọn | Đích mới có quan hệ thay lựa chọn nguồn | Không làm như khách đã luôn chọn SKU mới |

Dòng giao hàng hoặc kiện có thể tiếp tục chia lượng của dòng đơn. Đó là bước thực hiện nghĩa vụ, không phải chuyển lại lượng khỏi giỏ lần nữa. Một dòng đơn giao thành hai kiện vẫn chỉ là lượng đã mua ban đầu.

### 5.2. Bản ánh xạ có nghĩa gì?

Một bản ánh xạ nguồn–đích nên thể hiện được:

- Nguồn là dòng nào trong bản nguồn nào; không chỉ tên hoặc SKU.
- Lượng nguồn được dùng, đơn vị lượng và quy tắc quy đổi nếu có hộp/chiếc.
- Đích là đơn, dòng đơn hoặc thành phần nào trong tập kết quả được chấp nhận.
- Vai trò của liên hệ: chuyển lượng mua, đóng góp vào dòng gộp, thành phần bộ, quà phát sinh hay thay thế đã đồng ý.
- Mã đề nghị và quyết định chấp nhận khiến liên hệ có hiệu lực.
- Phần phân bổ tiền nào thuộc lượng đích, hoặc cách tìm đến bản phân bổ bất biến ấy.

Ánh xạ là chứng cứ lượng đã đi đâu, không phải một nghĩa vụ giao bổ sung. Nếu `M-A17` ghi chuyển hai A từ `CL-A` sang `OL-A`, tồn và doanh thu vẫn tính từ nghĩa vụ đơn tương ứng; không cộng hai A ở bảng ánh xạ thêm lần nữa.

### 5.3. Các điều kiện bảo toàn

Với một bản nguồn và một quyết định chấp nhận, cần đối chiếu riêng từng đơn vị nghiệp vụ:

```text
Tổng lượng nguồn đã chuyển cho kết quả này
  = Tổng lượng hàng mua đích được chấp nhận từ nguồn đó

Lượng nguồn bị tiêu dùng bởi cùng một đề nghị gửi lại
  = Lượng đã chấp nhận ban đầu, không cộng thêm

Tổng tiền thực trả các đơn vị đích
  + phí thực trả cấp giao dịch được tính đúng một lần
  = nghĩa vụ tiền đã chốt của tập kết quả
```

Nếu có quà, lượng vật lý quà cần giao được đối chiếu với suất quà đã chấp nhận, không với một dòng hàng mua không tồn tại. Nếu có bộ, dùng đúng định mức đã chốt cho giao dịch; đổi cấu hình danh mục sau đó không đổi lượng thành phần lịch sử.

Đối chiếu lượng và tiền là hai phép kiểm khác nhau. Một ánh xạ có tổng lượng đúng vẫn có thể trỏ nhầm bản giá. Một tổng tiền đúng vẫn có thể đặt túi của nhà bán khác hoặc khấu trừ sai đơn vị được hoàn.

## 6. Ví dụ hoàn chỉnh: từ G17/v7 đến O17 rồi trả đúng B-1

### 6.1. Dữ kiện cố định và chính sách của ca chính

Toàn bộ ca chính dùng VND nguyên đồng và một nhà bán. Các nhánh thay thế ở mục khác là độc lập, không cộng vào lịch sử ca này.

| Dòng giỏ trong G17/v7 | Nội dung | Lượng lưu | Lượng chọn của S17 | Giá mỗi đơn vị trước mã |
|---|---|---:|---:|---:|
| CL-A | A, bình không khắc, đơn vị chiếc | 3 | 2 | 300.000đ |
| CL-B | B, túi giữ nhiệt, đơn vị chiếc | 1 | 1 | 400.000đ |
| CL-C | C, cốc, đơn vị chiếc | 1 | 0 | 200.000đ |

Chính sách mẫu:

1. Chỉ phần chọn A × 2 và B × 1 đi vào lần mua S17. C và một A chưa chọn không được tính vào ngưỡng mã hoặc tiền đơn.
2. M100 giảm 100.000đ khi phần hàng chọn A/B trước mã đạt ít nhất 1.000.000đ; tập nhận giảm là A/B, phân bổ theo giá trị trước mã.
3. Phần chọn đạt ngưỡng nhận một quà G giá 0đ. G không cộng vào nền mã hoặc nền tiền hàng, nhưng cần một suất và một đơn vị vật lý để thực hiện.
4. Phí giao của lần mua là 30.000đ, không nhận giảm từ M100.
5. Q17/v1 được lập lúc 09:00, có hiệu lực tiền đến trước 09:10 với đúng nội dung đã nêu; bản báo giá không tự giữ hàng hoặc lượt mã.
6. I17 được chấp nhận lúc 09:02, giữ đủ A:2/B:1/G:1, hạn chờ thu 09:17. Thu đủ trong hạn chuyển lượng giữ sang phục vụ đơn; tác vụ hạn chờ thu cũ không được giải phóng hàng của đơn đã thu đủ.
7. Sau giao đủ, B-1 lỗi được chấp nhận trả theo chính sách bảo lưu giá A, không hoàn phí giao đã thực hiện; cho khách giữ G và miễn mọi điều chỉnh liên quan quà. Đây là chính sách cụ thể của ví dụ, không phải quy tắc mặc định của mọi chương trình.

### 6.2. Tính và chốt tiền trước khi chuyển tham chiếu

Nền mã là 2 × 300.000 + 400.000 = 1.000.000đ, đủ ngưỡng. Phần A nhận giảm 60.000đ, mỗi A giảm 30.000đ. B nhận giảm 40.000đ.

| Đơn vị trong phần chọn | Nguồn | Giá trước mã | Giảm M100 | Tiền hàng đã chốt |
|---|---|---:|---:|---:|
| A-U1 | CL-A trong S17 | 300.000đ | 30.000đ | 270.000đ |
| A-U2 | CL-A trong S17 | 300.000đ | 30.000đ | 270.000đ |
| B-U1 | CL-B trong S17 | 400.000đ | 40.000đ | 360.000đ |
| G-U1 | Quyền quà của S17 | 0đ thu thêm | 0đ | 0đ |
| Tổng tiền hàng | Phần chọn, không gồm A còn lại/C | 1.000.000đ | 100.000đ | 900.000đ |

Nghĩa vụ tiền Q17/v1 bằng 900.000 + 30.000 = **930.000đ**. Không có khoản 200.000đ của C và không có khoản 300.000đ của A chưa chọn trong tổng này. Giá tham khảo của G, nếu có trên danh mục, không được ghi thành tiền khách đã trả.

### 6.3. Bộ định danh và ánh xạ của kết quả được nhận

| Mối liên hệ | Giá trị | Ý nghĩa phải đọc được |
|---|---|---|
| Giỏ nguồn | G17/v7 | Nguồn nội dung trước khi lấy phần chọn |
| Phiên xác nhận | CK17 | Hành trình hoàn tất dữ liệu, không thay mã đề nghị |
| Phần chọn | S17 | CL-A:2 chiếc và CL-B:1 chiếc |
| Bản tiền khách đồng ý | Q17/v1; xác nhận CA17 | 930.000đ cùng phân bổ và điều kiện tương ứng |
| Đề nghị mua | I17 | Một ý định của khách cho S17/Q17, không phải mỗi lần bấm gửi |
| Kết quả chấp nhận | AR17 | Nhận toàn bộ S17 theo chính sách ca chính |
| Tập đơn kết quả | O17 | Một đơn nghiệp vụ, không suy từ một giỏ rằng mã đơn phải là G17 |
| Ánh xạ M-A17 | G17/v7/CL-A, 2 chiếc → O17/OL-A, 2 chiếc | OL-A có A-U1/A-U2 với tiền ròng 270.000đ mỗi đơn vị |
| Ánh xạ M-B17 | G17/v7/CL-B, 1 chiếc → O17/OL-B, 1 chiếc | OL-B có B-U1 với tiền ròng 360.000đ |
| Liên hệ quà | Quyền G-S17 → O17/OL-G, 1 chiếc | Một suất quà sinh từ tập mua, không giả nguồn CL-C |

Một biểu diễn tối giản của hồ sơ bàn giao có thể như sau. Đây là ví dụ dữ liệu nghiệp vụ, không phải giao thức bắt buộc hay thiết kế cơ sở dữ liệu cuối cùng.

```json
{
  "purchaseIntentId": "I17",
  "source": {"cartId": "G17", "cartVersion": 7, "selectionId": "S17"},
  "acceptedQuote": {"quoteId": "Q17", "quoteVersion": 1, "currency": "VND", "total": 930000},
  "acceptanceId": "AR17",
  "orderIds": ["O17"],
  "purchaseMappings": [
    {"sourceLineId": "CL-A", "quantity": 2, "unit": "chiec", "orderId": "O17", "orderLineId": "OL-A"},
    {"sourceLineId": "CL-B", "quantity": 1, "unit": "chiec", "orderId": "O17", "orderLineId": "OL-B"}
  ],
  "giftRelation": {"benefitId": "G-S17", "orderId": "O17", "orderLineId": "OL-G", "quantity": 1}
}
```

Bản trên chưa thay thế sổ phân bổ tiền theo đơn vị, bản cấu hình và hồ sơ điều kiện đã chấp nhận. Nó cho biết cách nối đến những dữ kiện ấy. Không dùng một trường `total` để suy ngược rằng mọi đơn vị có cùng giá hoàn.

### 6.4. Nhật ký ca chính

| Mốc | Đối tượng và tham chiếu cần giữ | Lượng, tiền và kết quả quan sát được |
|---|---|---|
| 09:00, xem Q17/v1 | G17/v7 → S17 → Q17/v1 | Chưa có đơn/giữ chỉ vì đã tính được 930.000đ |
| 09:02, I17 được nhận | I17 → AR17 → O17; các ánh xạ M-A17/M-B17 và quyền G-S17 | Giữ A:2/B:1/G:1 một lần; ghi một nghĩa vụ 930.000đ; phần giỏ còn A:1/C:1 thành G17/v8 |
| 09:03, khách thêm một A | Thao tác mới làm G17/v9; không thuộc I17 | Giỏ còn A:2/C:1; không cộng thêm A vào O17 |
| 09:04, gửi lại I17 sau mất kết quả | Đọc cùng AR17/O17 từ nội dung I17 ban đầu | Không tạo đơn mới, không giữ thêm, không lấy tiếp A ở v9; giỏ vẫn A:2/C:1 |
| 09:05, thu đủ | Giao dịch thu CT17 tham chiếu đúng nghĩa vụ O17 | Thực thu 930.000đ một lần; không đổi tiền của bản Q17 dù danh mục đổi sau đó |
| Sau thu, xuất/giao đủ | Phần giao tham chiếu OL-A/OL-B/OL-G cùng lượng tương ứng | Xuất A:2/B:1/G:1; không tiếp tục đếm lượng đã xuất ở giữ chờ |
| Nhận B lỗi, duyệt R17 | R17 → O17/OL-B/B-U1 → phân bổ Q17/v1 | Một B vào kiểm tra; cấp một quyền hoàn 360.000đ; không tự tăng tồn bán được |
| RF17 đang chờ, khách gửi lại | RF17 và R17 không đổi; hồ sơ khác cùng B-U1 phải bị đối chiếu trùng quyền | 360.000đ đang xử lý đã chiếm quyền tương ứng; không tạo khoản hoàn mới |
| RF17 thành công hai thông báo | Cùng mã khoản hoàn, cùng nguồn kết quả | Chỉ ghi hoàn thành công 360.000đ một lần; tiền ròng 570.000đ |

Kết thúc ca chính: **930.000 − 360.000 = 570.000đ**, khớp A-U1 270.000 + A-U2 270.000 + phí 30.000. G được giữ theo ngoại lệ đã lưu nên không phát sinh tiền quà. Phần giỏ hiện tại A:2/C:1 vẫn độc lập với việc R17 được chấp nhận hay RF17 thành công.

### 6.5. Giải thích bốn lựa chọn thiết kế

1. **Tách I17 khỏi G17 và CK17:** Giỏ còn được sửa, còn phiên xác nhận có thể được mở lại. I17 gắn với S17/Q17 giúp lần gửi lại lúc 09:04 tìm đúng kết quả 09:02 mà không tiêu dùng hai A hiện có trong G17/v9. Nếu lấy mã giỏ làm lần mua, việc mua phần còn lại sẽ bị chặn nhầm hoặc sinh đơn trùng.
2. **Giữ cả bản nguồn lẫn bản phân bổ tiền:** G17/v7/S17 giải thích lượng đã mua; Q17/v1 giải thích quyền tiền hàng của B-U1 là 360.000đ. Chỉ giữ một trong hai không đủ, vì nguồn đúng vẫn có thể ghép với Q18 cùng tổng nhưng sai tiền hoàn.
3. **Tách ánh xạ lượng khỏi nghĩa vụ thực hiện:** M-A17 chứng minh hai A đi từ đâu đến đâu; giữ hàng và phần giao thể hiện cách thực hiện hai A ấy. Không cộng ba loại hồ sơ thành sáu A. Quà G có quyền riêng vì nó không bắt nguồn từ một dòng hàng mua được khách chọn.
4. **Gắn hoàn vào quyền lịch sử, không vào mã hồ sơ mới:** R17 và RF17 phải quay về OL-B/B-U1 cùng quyết định cho giữ G. Khoản đang hoàn đã chiếm quyền 360.000đ, nên mở hồ sơ thứ hai hoặc nhận thêm thông báo không tạo thêm tiền được hoàn.

### 6.6. Sản phẩm bàn giao hoàn chỉnh cho ca G17

Bộ đầu ra của ca này gồm bản nguồn ở mục 6.1, sổ phân bổ ở 6.2, bộ định danh/ánh xạ ở 6.3, nhật ký đầu-cuối ở 6.4 và bảng quyết định dưới đây. Các thành phần dùng cùng I17/AR17/O17 và được tra cứu cùng nhau; đoạn JSON không được dùng riêng như toàn bộ đặc tả.

| Mã | Given — Điều kiện đã biết | When — Sự kiện cần phân xử | Then — Đầu ra phải lưu hoặc trả |
|---|---|---|---|
| G17-01 | G17/v7 và S17/Q17 còn phù hợp, chưa có kết quả I17, giữ đủ A:2/B:1/G:1 | Chấp nhận I17 lúc 09:02 | Một AR17/O17, M-A17:2/M-B17:1, quyền G-S17:1; nghĩa vụ 930.000đ; giỏ còn A:1/C:1 |
| G17-02 | AR17/O17 đã tồn tại, giỏ hiện tại là v9 có A:2/C:1 | Gửi lại I17 đúng S17/Q17 | Trả cùng kết quả và trạng thái hiện tại; không thêm đơn/giữ/quyền, không sửa phần giỏ v9 |
| G17-03 | I17 được nhận với Q17; Q18 cùng tổng nhưng B chỉ còn 340.000đ | Gửi cùng I17 với Q18 | Trả xung đột nội dung; O17 và quyền hoàn B theo Q17 vẫn 360.000đ; không chấp nhận thay bản ngầm |
| G17-04 | Chưa xác định được tác động của I17 | Khách hỏi kết quả sau mất phản hồi | Trả đang đối chiếu theo I17 và phạm vi quyền; không kết luận không có đơn hoặc chỉ dẫn tạo ý định mới để thử lại |
| G17-05 | CT17 đã thu đủ 930.000đ trong hạn; lượng giữ đã chuyển phục vụ O17 | Tác vụ hết chờ thu cũ chạy sau đó | Không giải phóng A/B/G của O17; kết quả đối chiếu nêu nghĩa vụ hiện tại thay vì chỉ nhìn hạn cũ |
| G17-06 | Đã giao đủ, R17 duyệt B-U1; phí không hoàn, G được giữ không điều chỉnh | Khởi tạo RF17 rồi khách gửi lại R17 | Một quyền và một khoản hoàn 360.000đ đang xử lý; còn lại 570.000đ sau thành công, không tính lại theo giỏ v9 |
| G17-07 | RF17 đang chờ, chưa ghi hoàn thành công | Hai thông báo thành công cùng khoản RF17 đến | Chuyển đúng khoản thành công một lần; tổng thực hoàn 360.000đ, không phải 720.000đ; B trả về kiểm tra không tự tăng tồn bán được |
| G17-08 | Nhánh độc lập I-L17 đã hết giữ, B đã cấp nơi khác, chính sách không tiếp tục; CT-L17 thực nhận 930.000đ | Cùng kết quả thu muộn đến hai lần | Một thu và một nghĩa vụ trả lại 930.000đ theo đơn cũ; không phục hồi giữ, không chuyển sang I18, không cộng với RF17 của lịch sử ca chính |

**Ranh giới nghiệm thu:** Chỉ G17-01 mới tạo cam kết của ca chính; G17-02 là đọc/tiếp tục kết quả, G17-03 không thay đổi cam kết, G17-04 chưa đủ căn cứ kết luận thành công hay thất bại. Với G17-08, sổ cuối sau hoàn thành công có thu 930.000đ và hoàn 930.000đ, ròng 0đ; đây là nhánh thay thế, không phải phần tiếp nối của ca đã giao và hoàn B.

## 7. Gửi lại, kết quả chưa rõ và một lần mua mới phải có kết quả khác nhau

### 7.1. Ma trận quyết định tại ranh giới nhận đơn

| Trạng thái đã biết | Yêu cầu đến | Kết quả nghiệp vụ cần mô tả |
|---|---|---|
| Chưa có kết quả cho I17, nội dung hợp lệ | I17 với S17/Q17 đã xác định | Phân xử đúng một lần; chỉ ghi nhận các cam kết thật sự thành công |
| I17 đã được nhận | I17 cùng nội dung | Trả cùng tập đơn và trạng thái hiện tại của kết quả đó; không thực hiện lại tác động |
| I17 đã được nhận | I17 nhưng thay Q17 bằng Q18 | Báo xung đột nội dung, không đổi bản chốt O17; khách phải quyết định hành động tiếp theo |
| I17 chưa rõ vì hệ thống phụ trợ chưa trả kết quả | I17 cùng nội dung | Trả chưa rõ/đang đối chiếu theo cùng I17; không kết luận thất bại để tạo ý định mới |
| I17 đã bị từ chối dứt điểm, không có cam kết mở | Khách sửa phần mua và đồng ý bản mới | Đề nghị mới theo chính sách; vẫn giữ dấu vết I17 thất bại để giải thích |
| O17 đã giao xong hoặc đã hủy | Khách muốn mua lại đúng hàng | Tạo ý định mới và xét lại điều kiện; không dùng I17 để sống lại đơn cũ |

Việc một yêu cầu đến sau khi Q17 hết hiệu lực không đủ để từ chối đọc kết quả I17 đã được nhận trước đó. Cửa hàng cần nhận diện ý định và kết quả đã có trước khi xử lý như một đề nghị hoàn toàn mới. Ngược lại, một ý định chưa từng được nhận không được dùng báo giá hết hạn để tạo cam kết mới.

### 7.2. Chưa thấy đơn không phải bằng chứng không có đơn

Màn hình chưa nhận mã O17 có thể do mất phản hồi sau khi cửa hàng đã nhận đơn. Một dịch vụ thu hoặc giữ hàng cũng có thể chưa trả kết quả. Yêu cầu bàn giao nên chỉ rõ:

- Tra cứu bằng mã đề nghị nào và trong phạm vi quyền nào.
- Kết quả “đang đối chiếu” khác “đã từ chối” ra sao.
- Lượng hoặc tiền đang chưa rõ thuộc hồ sơ nào và không được dùng lại ở đâu.
- Điều kiện đủ để cho phép khởi tạo đề nghị thay thế mà không nhân cam kết.
- Màn hình giải thích gì cho khách khi chưa thể xác nhận có hoặc không có đơn.

Không yêu cầu khách tạo mã khác chỉ để thoát trạng thái chờ. Việc đó có thể chuyển từ một vấn đề chưa rõ thành hai nghĩa vụ thật. Nếu cần hỗ trợ vận hành, họ phải có đường tra đúng I17 và các tham chiếu liên quan, không tìm bằng mỗi số tiền 930.000đ.

### 7.3. Nhánh tiền đến muộn sau hết giữ

Nhánh này **độc lập** với ca đã thu/giao thành công ở mục 6. Giả định I-L17 đã có kết quả đơn chờ thu, chưa thu tiền, hết hạn giữ hợp lệ và giải phóng; B cuối đã được cấp cho giao dịch khác. Chính sách nhánh là không tiếp tục đơn nếu không còn đủ hàng. Sau đó thực nhận 930.000đ từ CT-L17 và nhận cùng thông báo hai lần.

Cần lưu CT-L17 tham chiếu nghĩa vụ gốc và một nghĩa vụ hoàn lại khoản thực nhận cho nhánh không thực hiện. Không giữ lại B của khách khác, không đổi CT-L17 sang đơn mới I18, không cộng hai lần tiền chỉ vì hai thông điệp. Khi hoàn thành công, khoản thu 930.000đ được hoàn 930.000đ một lần. Đây không phải hoàn B 360.000đ của ca giao thành công; không cộng hai nhánh thành 1.290.000đ tiền hoàn.

## 8. Nhiều đơn, gộp nguồn và thay dòng không được phá dấu vết

### 8.1. Một lần xác nhận sinh hai đơn

Xét một biến thể độc lập: một phần chọn có hàng của hai nhà bán, chính sách nhận toàn bộ hoặc không nhận và kết quả I-M1 gồm O-A cùng O-B. Phải có định danh tập kết quả hoặc quan hệ tương đương nối cả hai đơn với I-M1. Khách bấm lại không được chỉ tìm thấy O-A rồi coi O-B là đơn chưa tạo để tạo thêm một bản thứ hai.

Nếu việc xử lý chưa hoàn tất, cần phân biệt phần đã nhận, phần đang chờ và phần không nhận. Một mã đề nghị không tự chứng minh toàn bộ nhóm đã thành công. Quy tắc “nhận toàn bộ” cần có kết quả nghiệp vụ rõ cho tình huống không thể hoàn tất, thay vì để lại một đơn mồ côi mà khách không biết.

Với chính sách cho phép nhận một phần, phải cho khách biết phần nào được nhận và tổng nào thực sự trở thành nghĩa vụ. Phần bị từ chối không bị xóa khỏi giỏ như thể đã mua. Lượt ưu đãi toàn tập, phí và quyền quà phải theo chính sách đã xác định cho tập được nhận, không chia số học tùy tiện theo số đơn.

### 8.2. Một dòng giỏ tách theo nguồn giao

Nếu CL-A chọn hai chiếc nhưng giao một chiếc từ W1 và một chiếc từ W2, cần phân biệt:

- Ánh xạ từ giỏ sang **hai chiếc đã mua** của dòng đơn.
- Phân bổ thực hiện từ dòng đơn sang **hai nguồn hoặc hai phần giao**.
- Lượng giữ vật lý ứng với mỗi nguồn và trạng thái thực hiện.

Hai phần giao không có quyền cùng tham chiếu toàn bộ lượng hai chiếc rồi cộng thành bốn. Nếu đổi kho sau chấp nhận, thay hồ sơ thực hiện có thể cần thiết nhưng không đổi nguồn giỏ lịch sử hoặc định danh của lần mua. Tiền hoàn của một chiếc phải dựa vào đơn vị hoặc phần phân bổ đã chốt, không phụ thuộc sau cùng nó đi ở kiện số mấy.

### 8.3. Nhiều nguồn gộp vào một dòng đơn

Khi giỏ vãng lai và giỏ tài khoản được gộp, một dòng đơn có thể nhận lượng đóng góp từ hai dòng nguồn tương đương. Nếu nghiệp vụ cho phép, bản ánh xạ phải ghi từng phần đóng góp, quyết định gộp và lượng đã tiêu dùng. Không nhập lại nguồn vãng lai khi khách đăng nhập lại hoặc tải lại trang.

Hai nguồn cùng SKU nhưng khác nhà bán, cấu hình hoặc quyền bảo lưu chưa chắc tương đương. Không làm mất khác biệt đó chỉ để tạo một dòng đơn gọn. Nếu trình bày chung thành một nhóm trên giao diện, các dòng nghiệp vụ bên dưới vẫn phải phân biệt được để thực hiện và hoàn đúng.

### 8.4. Một dòng bị thay thế hoặc mất định danh hiện hành

Sau khi dòng giỏ được gộp, mã dòng cũ có thể không còn là dòng đang hiển thị. Đơn đã chấp nhận vẫn cần truy vết được đến bản nguồn lịch sử. Không bắt người đối soát phải tìm một CL-A đang tồn tại trong giỏ hiện tại mới cho phép hoàn B hoặc giải thích tiền.

Nếu khách đổi cấu hình trước khi chốt, phải xác định nguồn thay thế, phần lượng, bản giá và sự đồng ý tương ứng. Nếu đổi sau khi đơn đã nhận, đó là thay đổi cam kết đơn theo quy trình riêng; không sửa thẳng bản giỏ cũ rồi coi đơn tự cập nhật theo.

## 9. Giữ hàng, ưu đãi và tiền cần tham chiếu cùng ý định nhưng không thay thế nhau

### 9.1. Một mã chung để lần theo không phải một trạng thái chung

I17 là điểm nối giúp tìm giữ hàng, lượt mã và kết quả đơn, nhưng các hồ sơ đó có vòng đời riêng. “Đã có mã đơn” không đủ chứng minh đã thu tiền. “Thu thành công” không đủ chứng minh hàng trả đã đạt kiểm tra. “Giữ hết hạn” của bước chờ thu không được tự giải phóng lượng đã chuyển phục vụ đơn.

| Hồ sơ liên quan | Tham chiếu cần rõ | Lỗi nếu chỉ dùng một nhãn chung |
|---|---|---|
| Giữ hàng | Ý định/kết quả nhận, nguồn, SKU, lượng, đơn vị và hạn | Giữ thêm khi gửi lại hoặc giải phóng nhầm lượng của đơn đã thu đủ |
| Lượt mã hoặc điểm | Chủ thể quyền, chương trình/lô, lượng quyền và đối tượng sử dụng | Một mã giỏ khác tiêu lại quyền đã giữ cho I17 |
| Giao dịch thu | Nguồn thu, mã giao dịch, nghĩa vụ tiền và kết quả đơn | Gán khoản tiền muộn vào đơn mới chỉ vì cùng khách/cùng số tiền |
| Hồ sơ trả | Đơn/dòng/đơn vị hoặc lượng được nhận trả, quyết định chính sách | Mã hồ sơ mới mở lại quyền của B-U1 đã trả |
| Khoản hoàn | Nghĩa vụ được duyệt, nguồn tiền, mã giao dịch hoàn và trạng thái | Nhân tiền khi nhận nhiều thông báo thành công |

### 9.2. Tranh món cuối cần bằng chứng ở điểm cam kết

Hai giỏ khác nhau đều có thể tham chiếu cùng SKU B và cùng báo giá dự kiến. Chỉ khi có kết quả giữ hoặc cam kết hợp lệ mới có căn cứ nói B cuối thuộc giao dịch nào. Nghiệm thu phải quan sát được người thắng, người không đủ hàng và lượng giữ không vượt nguồn khả dụng. Không dùng việc hai giỏ có mã khác nhau làm lý do nhân tồn.

Cùng một I17 được gửi từ hai thiết bị cũng phải dẫn tới một kết quả, không phải mỗi thiết bị thắng riêng một lần giữ. Nếu hai ý định mới I17 và I18 thực sự cùng tranh một nguồn, định danh giúp tách cuộc cạnh tranh; quy tắc giữ đảm bảo chỉ lượng có thật được cam kết. Hai yêu cầu nghiệp vụ bổ sung nhau chứ không thay thế nhau.

### 9.3. Sổ hoàn theo đơn vị hoặc phần lượng

Không phải mọi hệ thống đều cần gắn số sê-ri cho từng chiếc. Với hàng đồng nhất, có thể theo lượng và các phần phân bổ đủ ổn định. Điều bắt buộc là tính được số lượng đã giao, đã nhận trả, đã được duyệt hoàn, đang hoàn và đã hoàn, không vượt phần đủ điều kiện.

Ví dụ OL-A có hai chiếc cùng giá 270.000đ; trả một chiếc có thể theo một phần lượng xác định. Nếu làm tròn khiến hai chiếc khác nhau một đồng, phải có quy tắc gắn phần dư ổn định và cách dùng nó khi hoàn nối tiếp. Không dùng thứ tự dòng hiện tại trên màn hình để quyết định chiếc nào có thêm một đồng.

## 10. Đầu ra dữ liệu, quyền xem và luồng đối chiếu

### 10.1. Bộ trường bàn giao không chỉ là danh sách mã

Đặc tả nên có ý nghĩa, phạm vi duy nhất, nơi sinh, thời điểm chốt, khả năng thay đổi và đối tượng được phép xem của từng định danh. Với mỗi quan hệ, mô tả bội số và điều kiện bảo toàn lượng/tiền. Với mỗi kết quả chưa rõ, mô tả đầu ra tra cứu và trạng thái được phép tiếp tục.

Một bảng bàn giao có thể dùng cấu trúc sau:

| Nhóm | Câu hỏi cần trả lời khi nghiệm thu |
|---|---|
| Giỏ và bản nguồn | Tìm được đúng giỏ, phiên bản và phần chọn ngay cả khi giỏ hiện tại đã khác không? |
| Đề nghị và nội dung | Phân biệt gửi lại với thay nội dung và mua mới không? |
| Tập kết quả | Có biết đủ mọi đơn con, phần chờ và phần từ chối của lần mua không? |
| Dòng và phân bổ | Mỗi phần lượng nguồn đi đúng đích và khớp tiền đã chốt không? |
| Thực hiện | Nguồn giữ, phần giao và quà tham chiếu đúng nghĩa vụ, không cộng lượng hai lần không? |
| Tiền và hoàn | Mỗi khoản thực thu/hoàn tìm được đúng nghĩa vụ, nguồn tiền và phần đủ điều kiện không? |
| Quyền truy cập | Người xem chỉ có dữ liệu thuộc quyền của họ, kể cả khi biết mã công khai không? |

### 10.2. Mã tham chiếu không phải chứng cứ được phép xem

Người nhận biết mã giao hàng không vì thế được xem toàn bộ lịch sử mua, số dư điểm hoặc dữ liệu chứng từ của người mua. Nhà bán An chỉ cần phần đơn và dữ liệu liên hệ cần để thực hiện trách nhiệm của họ, không mặc nhiên thấy phần giỏ chưa mua hoặc đơn của nhà bán Bình. Hỗ trợ vận hành cần đúng phạm vi để đối chiếu, không cần xuất mọi chi tiết riêng tư chỉ để tìm một I17.

Dữ liệu bất biến có nghĩa là bảo toàn nội dung giao dịch theo chính sách phù hợp, không có nghĩa sao chép thông tin nhạy cảm vào mọi bảng hoặc mọi thông báo lỗi. Không dùng mật khẩu, mã dùng một lần, toàn bộ dữ liệu thẻ hay bí mật thanh toán làm mã tham chiếu nghiệp vụ. Mã đơn dễ đọc nên giúp tra cứu, không thay cơ chế kiểm tra người có quyền thao tác.

### 10.3. Luồng đối chiếu tổng quát

```mermaid
flowchart TD
  A["Nhận đề nghị mua và ngữ cảnh được phép"] --> B{"Đã biết mã ý định này?"}
  B -->|"Có"| C{"Nội dung khớp bản đã gửi?"}
  C -->|"Không"| D["Trả xung đột; không sửa cam kết cũ"]
  C -->|"Có"| E["Đọc kết quả cũ hoặc trạng thái đang đối chiếu"]
  B -->|"Chưa"| F["Kiểm bản nguồn, phần chọn, báo giá và xác nhận"]
  F --> G{"Đủ điều kiện và giữ đủ nguồn?"}
  G -->|"Không"| H["Trả thiếu hoặc phương án mới; không giả đã mua"]
  G -->|"Chưa rõ"| I["Theo cùng ý định để đối chiếu; không tạo ý định thay"]
  G -->|"Có"| J["Chấp nhận tập kết quả và lập ánh xạ có lượng"]
  J --> K["Cập nhật đúng phần đã mua; giữ phần giỏ còn lại"]
  K --> L["Theo đơn, giao và tiền trên bản lịch sử"]
  L --> M["Trả một phần: đối chiếu đơn vị và quyền hoàn còn lại"]
```

Sơ đồ mô tả quyết định nghiệp vụ, không quy định cách cài đặt giao dịch phân tán. Nhánh chưa rõ phải được làm rõ bằng tham chiếu cụ thể chứ không vòng về tự nhận là một lần mua mới. Cũng không được trả cùng O17 cho một I17 có nội dung khác, vì như vậy khách có thể tưởng thay đổi đã được nhận.

## 11. Ma trận 24 tiêu chí nghiệm thu theo kết quả quan sát được

Các ca dưới đây kiểm tra dữ liệu và kết quả, không chỉ kiểm việc có tạo một chuỗi mã. Các nhánh “độc lập” thay dữ kiện ca chính, không cộng dồn tồn hoặc tiền với mục 6.

| Mã | Tình huống | Kết quả cần nhìn thấy |
|---|---|---|
| ID01 | Mở G17/v7 với ba A, một B, một C; chọn hai A và một B | S17 lưu đúng CL-A:2/CL-B:1; không chọn A còn lại hoặc C; có đơn vị lượng rõ |
| ID02 | Lập Q17/v1 cho S17 | Tổng 930.000đ; A ròng 270.000đ mỗi chiếc, B 360.000đ, phí 30.000đ; không có C trong nền |
| ID03 | Chỉ xem Q17 còn hiệu lực | Chưa có cam kết giữ B hoặc lượt M100 chỉ vì có báo giá; mức chắc chắn được thể hiện đúng |
| ID04 | I17 được nhận lúc 09:02 | Một AR17 và một O17; ánh xạ chuyển đúng hai A/một B; một quyền quà và một lượng G |
| ID05 | Khách còn A:1/C:1 sau chấp nhận | G17/v8 giữ nguyên phần chưa mua; không xóa toàn giỏ hoặc tự chọn C |
| ID06 | Thêm A mới sau chấp nhận rồi gửi lại I17 | Giỏ G17/v9 vẫn A:2/C:1; O17 không tăng lượng, không lấy tiếp A khỏi giỏ |
| ID07 | Gửi I17 cùng S17/Q17 hai lần từ hai thiết bị | Cùng tập kết quả O17; chỉ giữ A:2/B:1/G:1 và dùng quyền một lần |
| ID08 | Gửi I17 nhưng thay Q17 bằng Q18 cùng tổng 930.000đ | Trả xung đột nội dung; không thay B 360.000đ bằng 340.000đ trên O17 |
| ID09 | I17 đã nhận trước 09:10, yêu cầu đọc lại tới sau hạn báo giá | Vẫn đọc đúng O17 và bản chốt lịch sử; không tạo mới hoặc nói đơn mất hiệu lực chỉ vì Q17 hết hạn |
| ID10 | Đề nghị mới chưa được nhận đến đúng 09:10 của Q17 | Không dùng Q17 để nhận mới nếu chính sách khoảng hiệu lực kết thúc trước mốc đó; yêu cầu bản phù hợp |
| ID11 | Chưa rõ đã tạo O17 vì mất phản hồi | Trả trạng thái theo cùng I17 và đường đối chiếu; không kết luận thất bại từ việc khách chưa thấy mã đơn |
| ID12 | Hai giỏ độc lập tranh B cuối | Chỉ nguồn B thực có được cam kết một lần; bên còn lại có kết quả thiếu, không nhận đơn giả đủ hàng |
| ID13 | Hai nhà bán dùng cùng mã đơn công khai “00123” | Tra cứu với ngữ cảnh nhà bán ra hai đơn phân biệt; không gộp tiền hoặc hồ sơ trả |
| ID14 | CL-A được tách thành hai phần giao | Tổng phần giao là hai A đã mua, không thành bốn; nguồn giỏ lịch sử không bị đổi |
| ID15 | Hai nguồn tương đương gộp vào một dòng đích, rồi lặp yêu cầu gộp | Lưu từng lượng đóng góp và quyết định nguồn; không cộng lại cùng phần đã nhập |
| ID16 | Một lần mua sinh hai đơn theo chính sách đã nêu | Kết quả tra theo ý định cho đủ tập đơn và trạng thái từng phần; gửi lại không sinh đơn con trùng |
| ID17 | Quà G tự phát sinh từ S17 | OL-G trỏ đúng quyền G-S17, không giả là phần mua của CL-C và không sinh tiền thu thêm |
| ID18 | Danh mục hoặc giỏ hiện tại đã đổi sau nhận đơn | Đọc O17 vẫn ra A/B, cấu hình, phân bổ Q17/v1; không tính hoàn theo giá hiện tại |
| ID19 | Thu đủ 930.000đ trong hạn rồi tác vụ hết chờ thu cũ chạy | Không giải phóng lượng đã chuyển phục vụ O17; không nhân tiền khi cùng kết quả thu gửi lại |
| ID20 | B-U1 được nhận trả theo ca chính | Một quyền hoàn 360.000đ tham chiếu OL-B/B-U1 và chính sách miễn điều chỉnh G; B vào kiểm tra, chưa tự thành hàng bán được |
| ID21 | R17 gửi lại hoặc hồ sơ khác xin cùng B-U1 khi RF17 đang chờ | Không cấp thêm quyền; khoản đang xử lý chiếm đúng 360.000đ, trạng thái có thể tra lại |
| ID22 | RF17 thành công được báo hai lần | Chỉ một hoàn 360.000đ; ròng 570.000đ khớp A 540.000đ và phí 30.000đ |
| ID23 | Nhánh tiền muộn không tiếp tục, CT-L17 thực nhận 930.000đ tới lặp | Gắn đúng nhánh/đơn cũ, một nghĩa vụ trả lại 930.000đ; không gán sang ý định mới, không cộng với hoàn B của ca chính |
| ID24 | Người không có quyền biết mã O17 hoặc người nhận chỉ biết mã kiện | Không được xem/sửa dữ liệu ngoài phạm vi cho phép; mã dễ đọc không thay kiểm tra quyền truy cập |

Khi viết kết quả nghiệm thu, ghi “đã đối chiếu dữ liệu hồ sơ” khác “đã chạy ca trên hệ thống thật”. Bài học cung cấp mô hình và kết quả kỳ vọng, không khẳng định một nền tảng cụ thể đã đáp ứng các ca trên.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả trong e-commerce | Cách mô tả lại cho đúng |
|---|---|---|
| Dùng SKU làm mã dòng giỏ và dòng đơn | Hai nhà bán hoặc hai cấu hình bị trộn; hoàn nhầm món | Tách loại hàng khỏi lựa chọn mua và dòng cam kết; giữ ngữ cảnh nhà bán/cấu hình |
| Dùng mã giỏ làm mã duy nhất của lần mua | Một giỏ mua từng phần nhiều lần bị xem là một giao dịch | Có định danh đề nghị và phần chọn cho mỗi lần mua thật sự |
| Đổi mã ý định sau mọi lần mất kết nối | Một lần bấm có thể thành hai đơn/giữ/thu | Gửi lại cùng ý định và đối chiếu kết quả trước khi quyết định thay thế |
| Coi mọi yêu cầu cùng I17 là cùng nội dung | Thay lựa chọn nhưng vẫn trả đơn cũ như đã cập nhật | So nội dung nghiệp vụ, trả xung đột khi không khớp; không chỉ so tổng |
| Chỉ lưu `cartId` trên đơn | Giỏ hiện tại không còn thể hiện phần đã mua | Giữ bản nguồn và phân bổ bất biến, hoặc tham chiếu đến hồ sơ lịch sử tương đương |
| Lấy thứ tự dòng làm định danh | Sắp xếp màn hình đổi món được sửa hoặc được hoàn | Dùng mã ổn định và lượng/phần phân bổ rõ; vị trí chỉ phục vụ trình bày |
| Chuyển nguyên lượng dòng giỏ dù khách chỉ chọn một phần | Xóa mất A chưa mua hoặc giao vượt lượng | Ánh xạ có lượng, chốt đúng tập chọn và cập nhật phần còn lại |
| Trỏ mỗi phần giao vào toàn bộ lượng dòng rồi cộng | Hai phần giao của hai A thành nghĩa vụ bốn A | Phân biệt nguồn mua với phân bổ thực hiện; tổng phần lượng không vượt nghĩa vụ |
| Gán quà vào một dòng mua bất kỳ để đủ quan hệ | C bị coi là đã mua, quà có tiền hoàn giả | Liên hệ quà với quyền/tập mua, tách vai trò quà và hàng mua |
| Đối chiếu thanh toán bằng khách và số tiền | Khoản thu muộn bị gán sang đơn mới giống tổng | Dùng mã nguồn thu, giao dịch và nghĩa vụ được xác định; không chuyển nghĩa vụ ngầm |
| Mã hồ sơ trả mới là quyền hoàn mới | B-U1 được hoàn hai lần qua hai hồ sơ | Đối chiếu đơn vị/phần lượng đã giao và tổng quyền đang/đã xử lý |
| Báo giá hết hạn thì xóa liên hệ đơn | Không giải thích được O17 hoặc từ chối đọc kết quả cũ | Hiệu lực nhận mới khác lịch sử đã nhận; giữ quan hệ phù hợp vòng đời |
| Biết mã đơn thì được xem mọi dữ liệu | Lộ phần giỏ chưa mua hoặc dữ liệu người mua cho người nhận | Kiểm quyền theo vai trò và phạm vi, không dùng mã làm sự cho phép |
| Dùng một trường `reference` cho mọi loại mã | Không biết đó là giỏ, ý định, khoản thu hay thông báo | Đặt nghĩa và loại rõ; lưu nguồn/phạm vi để tra đúng đối tượng |

Các quy tắc này cần được thể hiện bằng dữ kiện đầu vào và kết quả cụ thể. “Không tạo trùng” không đủ nếu không nói trùng theo ý định, dòng, lượng, quyền hay tiền. Tương tự, “giữ lịch sử” không đủ nếu sau khi sửa giỏ, cửa hàng vẫn phải dùng giá hiện tại để đoán tiền hoàn.

## Bài thực hành

Bốn bài độc lập với nhau và với ca G17. Mỗi bài có giả định riêng; không mang phí, mã hoặc tiền của bài trước sang bài sau. Lập các hồ sơ và bảng số liệu của mình trước khi mở đáp án.

### Bài 1. Mua một phần giỏ rồi thêm lại cùng SKU

Giỏ H1/v4 có P × 4, giá 120.000đ/chiếc; Q × 1 giá 220.000đ; R × 1 giá 90.000đ chưa chọn. Khách chọn P × 2 và Q × 1. Mã D46 giảm 46.000đ cho phần P/Q đạt ngưỡng 460.000đ, phân bổ theo giá trị trước mã. Phí giao 20.000đ không nhận giảm. Báo giá B1 đã được khách đồng ý và đề nghị J1 được nhận toàn bộ; không có quà hoặc điểm.

Sau khi J1 được nhận và phần mua đã loại khỏi giỏ, khách thêm một P mới. Trình duyệt gửi lại J1 với nội dung B1 cũ. Sau thu và giao đủ, khách được nhận trả Q theo chính sách bảo lưu phần P, phí đã thực hiện không hoàn.

Yêu cầu:

1. Đề xuất bộ định danh và các quan hệ nguồn–đích tối thiểu; chỉ rõ lượng từ từng dòng nguồn.
2. Tính giảm, tiền ròng P/Q và tổng nghĩa vụ; số lượng nào không tham gia nền mã?
3. Tính phần giỏ còn lại sau nhận đơn và sau thêm P; gửi lại J1 phải ảnh hưởng gì?
4. Tính quyền hoàn Q và tiền ròng sau hoàn; giải thích vì sao không dùng giỏ hiện tại để tính.

<details>
<summary>Đáp án tự đối chiếu bài 1</summary>

1. Có H1/v4, phần chọn S-H1, B1, đề nghị J1, kết quả A-J1, đơn O-J1 và các dòng OL-P/OL-Q. Ánh xạ từ dòng P của H1/v4 dùng 2 chiếc sang OL-P:2, từ dòng Q dùng 1 sang OL-Q:1. Dòng R và hai P chưa chọn không bị đánh dấu là đã mua. Mã có thể khác, nhưng phải giữ được bản nguồn, lượng và kết quả đúng một lần.
2. Nền 240.000 + 220.000 = 460.000đ, đủ ngưỡng. D46 tương ứng giảm 10%: phần P giảm 24.000đ, ròng 216.000đ, mỗi chiếc 108.000đ; Q giảm 22.000đ, ròng 198.000đ. Hàng ròng 414.000đ, thêm phí 20.000đ thành 434.000đ. R và hai P chưa chọn không tham gia nền mã của B1.
3. Sau nhận, giỏ còn P:2/R:1; sau thêm mới còn P:3/R:1. Gửi lại J1 đọc cùng O-J1, không lấy thêm hai P, không xóa P mới, không tạo đơn hoặc lượt D46 thêm.
4. Hoàn Q 198.000đ một lần; ròng 434.000 − 198.000 = 236.000đ, khớp hai P đã mua 216.000đ + phí 20.000đ. Giỏ hiện tại có ba P/R là ý định còn lại, không phải căn cứ giá và lượng của O-J1.

</details>

### Bài 2. Một lần mua, hai đơn và hai khoản hoàn khác trạng thái

Tập chọn S2 của giỏ H2 có X × 2 giá 200.000đ/chiếc của nhà bán An và Y × 1 giá 600.000đ của nhà bán Bình. Mã M100 giảm 100.000đ trên toàn bộ 1.000.000đ hàng chọn, phân bổ theo giá trị trước mã. Phí An 15.000đ, phí Bình 25.000đ; cả hai phí không nhận giảm. Chính sách nhận toàn bộ hoặc không nhận. J2 được nhận thành hai đơn O-An2/O-Binh2, mỗi đơn có thể giao nhiều kiện; cả hai được thu và giao đủ. Dữ liệu giá và phí được bảo lưu.

Một X được nhận trả ở R-X2, khoản hoàn đang xử lý. Sau đó Y được nhận trả ở R-Y2; phí giao không hoàn. Hai mã đơn công khai của hai nhà bán tình cờ đều là “0021”.

Yêu cầu:

1. Lập quan hệ từ J2 đến các đơn, dòng, phần nguồn và các kiện; nêu vì sao hai mã công khai giống nhau không làm hai đơn là một.
2. Tính tiền hàng, phí và nghĩa vụ của từng đơn; đối chiếu tổng tập mua.
3. Tính quyền hoàn X/Y, tổng đang hoàn và tiền ròng sau cả hai thành công. Trong lúc X đang chờ, hồ sơ mới nhắm cùng X được xử lý thế nào?
4. Mô tả kết quả nếu J2 được gửi lại hoặc thông báo hoàn X thành công đến hai lần; nêu dữ kiện cần thấy để kết luận đúng.

<details>
<summary>Đáp án tự đối chiếu bài 2</summary>

1. J2 có một kết quả tập mua nối O-An2/O-Binh2. Phần nguồn X:2 đi vào dòng X của O-An2; Y:1 vào dòng Y của O-Binh2. Mỗi kiện chỉ phân bổ lượng trong nghĩa vụ dòng, không tạo thêm phần chuyển khỏi giỏ. Cặp nhà bán/mã công khai “0021” phân biệt hai đơn, còn mã nội bộ giữ hai đối tượng ổn định.
2. X nhận giảm 40.000đ cho hai chiếc, ròng 360.000đ, mỗi chiếc 180.000đ; An cần thu 375.000đ. Y giảm 60.000đ, ròng 540.000đ; Bình cần thu 565.000đ. Tổng 375.000 + 565.000 = 940.000đ = hàng ròng 900.000 + phí 40.000.
3. Quyền hoàn một X là 180.000đ; Y là 540.000đ; nếu cả hai đều đang xử lý thì tổng chờ 720.000đ, không được gọi là đã hoàn thành công. Sau cả hai thành công, ròng 940.000 − 720.000 = 220.000đ, khớp một X còn lại 180.000đ + hai phí 40.000đ. Hồ sơ mới nhắm cùng X phải đối chiếu quyền đã cấp/đang xử lý, không cấp thêm 180.000đ.
4. Gửi lại J2 trả đủ tập hai đơn, không tạo một O-Binh2 thứ hai. Hai thông báo hoàn X chỉ ghi thành công cùng khoản 180.000đ một lần. Cần thấy kết quả J2, ánh xạ lượng, phân bổ giá X/Y, mã quyền R-X2, mã khoản hoàn, nguồn thông báo và trạng thái từng khoản. Chỉ đếm hai thông điệp hoặc hai dòng có SKU X không đủ kết luận có hai nghĩa vụ.

</details>

### Bài 3. Cùng tổng khác phân bổ, món cuối và tiền đến muộn

Giỏ H3 có M × 2 giá 250.000đ/chiếc và N × 1 giá 300.000đ. Khách chọn đủ. Báo giá C1 giảm D80 là 80.000đ theo tỷ trọng M/N, phí giao 20.000đ, tổng 740.000đ. C1 có hiệu lực đến trước 16:10. C2 độc lập thay bản tiền: M ròng 230.000đ/chiếc, N ròng 260.000đ, phí 20.000đ; tổng vẫn 740.000đ.

Nhánh A: J3 được nhận theo C1 lúc 16:09, thu đủ trong hạn giữ và giao đủ. Khách trả N theo chính sách bảo lưu M, không hoàn phí.

Nhánh B độc lập: J-L3 đã có đơn chờ thu theo C1 nhưng chưa thu, hết hạn giữ hợp lệ 16:24 và giải phóng. N cuối được cấp cho giao dịch khác. Chính sách không tiếp tục đơn khi thiếu hàng. Sau đó thực nhận 740.000đ và cùng thông báo đến hai lần.

Yêu cầu:

1. Tính phân bổ của C1 và so quyền hoàn N của C1 với C2. Vì sao J3 với nội dung C2 không phải gửi lại hợp lệ của J3/C1?
2. Ở nhánh A, yêu cầu gửi lại J3 đến 16:12 phải trả gì? Tính khoản hoàn N và tiền ròng cuối.
3. Ở nhánh B, mô tả tham chiếu của tiền muộn và nghĩa vụ trả lại. Có được lấy N từ giao dịch khác hoặc tự gán tiền sang đề nghị mới không?
4. Nêu tối thiểu bốn ca nghiệm thu có đầu vào và kết quả rõ để kiểm chứng mô hình; không cộng tiền hoàn hai nhánh.

<details>
<summary>Đáp án tự đối chiếu bài 3</summary>

1. Nền C1 800.000đ; giảm 80.000đ là 10%. Hai M giảm 50.000đ, ròng 450.000đ, mỗi M 225.000đ. N giảm 30.000đ, ròng 270.000đ. Tổng hàng 720.000đ + phí 20.000đ = 740.000đ. N của C2 chỉ có 260.000đ tiền hàng ròng. Đổi C1 thành C2 thay nội dung phân bổ và quyền hoàn, dù tổng như nhau; cùng J3 phải trả xung đột thay vì sửa đơn đã nhận.
2. 16:12 đọc lại kết quả J3 đã nhận lúc 16:09, không dùng việc C1 hết hiệu lực để xóa đơn hoặc tạo đơn mới. Hoàn N 270.000đ một lần; ròng 740.000 − 270.000 = 470.000đ, khớp hai M 450.000đ + phí 20.000đ.
3. Ghi đúng một khoản thực nhận 740.000đ từ nguồn thu vào nghĩa vụ của đơn J-L3 và một nghĩa vụ trả lại 740.000đ theo chính sách không tiếp tục. Không lấy N của giao dịch khác, không chuyển tiền sang ý định mới chỉ vì cùng khách hoặc tổng. Mỗi thông báo không tạo thêm một khoản thu. Chờ hoàn và đã hoàn phải phân biệt.
4. Ví dụ bốn ca: (a) J3/C1 đã nhận, gửi lại cùng nội dung sau 16:10 thì trả cùng kết quả và không thêm giữ; (b) cùng J3 nhưng C2 thì xung đột, N cũ vẫn 270.000đ; (c) R-N đang chờ, hồ sơ khác cùng N thì không cấp quyền thêm; (d) tiền nhánh B đến lặp thì một thu 740.000đ/một nghĩa vụ hoàn 740.000đ và không phục hồi giữ. Có thể thêm ca nhận hai thông báo hoàn thành công chỉ ghi một lần. Hoàn N 270.000đ của A và hoàn toàn bộ 740.000đ của B là hai lịch sử thay thế, không cộng thành khoản chi của một đơn.

</details>

### Bài 4. Gộp nguồn, mua một phần và đối chiếu hai khoản hoàn

Dùng VND nguyên đồng, đơn vị chiếc, không có quà/điểm hoặc khoản thuế cộng thêm. Giỏ vãng lai HG4/v2 có dòng LG4: P không khắc × 2 của nhà bán An, giá 150.000đ/chiếc. Giỏ tài khoản HA4/v6 có LA4: P không khắc × 2 cùng nhà bán/điều kiện; LE4: P khắc chữ Lan × 1 giá 190.000đ; LQ4: Q × 1 của nhà bán Bình giá 400.000đ. P khắc và P không khắc cùng mã sản phẩm nhưng không tương đương về cấu hình.

Quyết định gộp MG4 đã được nhận một lần, tạo HA4/v7 với dòng LM4 chứa bốn P không khắc và giữ riêng LE4/LQ4. Lịch sử gộp lưu hai chiếc từ LG4 và hai chiếc từ LA4; gửi lại MG4 không được nhập lại nguồn. Khách chọn S4 gồm LM4:3, LE4:1, LQ4:1. Phần ba P không khắc được gắn nguồn đóng góp ổn định: hai chiếc từ LG4 và một từ LA4; chiếc chưa chọn thuộc phần còn lại của LA4.

Báo giá Q4/v1 giảm 104.000đ trên hàng chọn đạt ngưỡng 1.040.000đ, phân bổ theo giá trị trước mã. Phí An 20.000đ, phí Bình 30.000đ không nhận giảm. Q4 có hiệu lực đến trước 17:10. Chính sách nhận toàn bộ hoặc không nhận. Trong nhánh chính, J4 được nhận lúc 17:09 thành O-An4/O-Binh4 và thắng Q cuối; mọi nguồn được giữ đủ đúng một lần, sau đó thu/giao đủ. Khách thêm hai P không khắc mới vào giỏ còn lại, rồi gửi lại cả MG4 và J4 lúc 17:12 với nội dung gốc.

Sau giao, một P không khắc thuộc phần nguồn LG4 được duyệt trả, khoản RF-P4 đang xử lý. P khắc cũng được duyệt trả theo ngoại lệ đã được nhà bán chấp thuận, khoản RF-E4 đã hoàn thành công. Chính sách bảo lưu giá các món giữ lại, không hoàn phí đã thực hiện; chưa có khoản hoàn nào khác. Một hồ sơ mới yêu cầu trả lại chính chiếc P không khắc đang thuộc RF-P4.

**Nhánh biên độc lập:** Giao dịch khác thắng Q cuối trước khi J4 được nhận; J4 chưa được chấp nhận, chưa thu tiền và không để lại giữ/quyền mở. Áp dụng chính sách nhận toàn bộ hoặc không nhận. Nhánh này không có các sự kiện thêm hai P hoặc hoàn hàng của nhánh chính.

Yêu cầu:

1. Vẽ hoặc lập bảng hai tầng tham chiếu: từ HG4/v2 và HA4/v6 qua MG4 tới HA4/v7; từ S4/Q4/J4 tới tập đơn và các dòng. Chỉ rõ phần lượng nguồn còn lại, không cộng lịch sử gộp thành nghĩa vụ giao.
2. Tính giảm và tiền hàng ròng từng loại P không khắc/P khắc/Q, nghĩa vụ của hai đơn và tổng tập mua.
3. Tính giỏ sau chấp nhận, sau thêm hai P và sau gửi lại MG4/J4 lúc 17:12. Giải thích vì sao Q4 hết hạn nhận mới không xóa kết quả đã nhận.
4. Lập sổ quyền hoàn phân biệt đang xử lý/đã thành công; tính thực hoàn, ròng hiện tại và ròng sau cả hai khoản thành công. Xử lý hồ sơ mới nhắm cùng chiếc và thông báo thành công RF-P4 đến lặp.
5. Đưa ra ít nhất bốn tiêu chí Given–When–Then cho gộp lặp, cùng SKU khác cấu hình, hoàn đang chờ và nhánh thua Q cuối; nêu kết quả giỏ/đơn/tiền của nhánh biên.

<details>
<summary>Đáp án tự đối chiếu bài 4</summary>

1. Tầng gộp có MG4: HG4/v2/LG4:2 và HA4/v6/LA4:2 đóng góp vào HA4/v7/LM4:4. LE4:1 và LQ4:1 tiếp tục riêng; cấu hình khắc Lan không bị gộp vào LM4. Tầng mua có J4 → kết quả AR4 → O-An4/O-Binh4; HA4/v7/LM4:3 → O-An4/OL-P4:3, LE4:1 → O-An4/OL-E4:1 và LQ4:1 → O-Binh4/OL-Q4:1. Trong ba P đã mua, lưu phân bổ truy nguồn LG4:2/LA4:1; phần chưa chọn là LA4:1 còn ở LM4. Hai tầng mô tả cùng dòng chảy, không cộng 4 chiếc gộp với 3 chiếc mua thành bảy chiếc phải giao. Q4/v1 cùng căn cứ cấu hình, tiền và xác nhận là bản lịch sử của AR4.
2. Nền 450.000 + 190.000 + 400.000 = 1.040.000đ. Giảm 104.000đ tương ứng 10%: P không khắc giảm 45.000đ, ròng 405.000đ cho ba chiếc, mỗi chiếc 135.000đ; P khắc giảm 19.000đ, ròng 171.000đ; Q giảm 40.000đ, ròng 360.000đ. O-An4 thu 405.000 + 171.000 + 20.000 = 596.000đ. O-Binh4 thu 360.000 + 30.000 = 390.000đ. Tổng 986.000đ = hàng ròng 936.000đ + phí 50.000đ; tổng giảm khớp 104.000đ.
3. Sau nhận còn LM4:1 P không khắc; không còn LE4/LQ4 chưa mua. Thêm hai P mới thì giỏ còn ba P không khắc, trong đó một chiếc cũ chưa chọn và hai chiếc mới. Gửi lại MG4 không đưa hai chiếc LG4 về giỏ nữa; gửi lại J4 không lấy tiếp ba chiếc hiện tại. Giỏ vẫn ba P, tập kết quả vẫn hai đơn cũ. Lúc 17:12 không được nhận mới bằng Q4 hết hạn, nhưng vẫn phải đọc lại J4 đã được nhận hợp lệ lúc 17:09.
4. RF-P4 chiếm quyền 135.000đ đang xử lý, thực hoàn thành công còn 0đ đối với chiếc này. RF-E4 đã hoàn thành công 171.000đ. Tổng quyền đã cấp là 306.000đ, gồm chờ 135.000đ và thành công 171.000đ; tổng thực hoàn hiện tại chỉ 171.000đ, nên ròng hiện tại là 986.000 − 171.000 = 815.000đ. Sau RF-P4 thành công, thực hoàn 306.000đ, ròng 680.000đ = hai P còn lại 270.000đ + Q 360.000đ + phí 50.000đ. Hồ sơ mới phải đối chiếu đúng chiếc/phần lượng đã cấp quyền, không cấp thêm 135.000đ. Thông báo RF-P4 lặp chỉ ghi một thành công 135.000đ; không làm ròng giảm thêm. Không lấy giá P khắc hoặc giá hiện tại áp cho chiếc P không khắc.
5. Bốn ca mẫu: (a) Given MG4 đã nhận và J4 đã mua ba P, When gửi lại MG4 sau thêm mới, Then phần còn lại vẫn ba P và nguồn LG4 không nhập lần hai; (b) Given P khắc Lan cùng mã sản phẩm với P thường, When gộp giỏ, Then LE4 riêng với bản cấu hình và tiền 190.000đ trước mã; (c) Given RF-P4 đang chiếm quyền chiếc P đã chọn, When hồ sơ khác yêu cầu cùng chiếc, Then không phát sinh quyền hoặc khoản hoàn thứ hai; (d) Given chưa nhận J4, Q cuối đã cấp cho giao dịch khác và không có cam kết mở, When phân xử J4 theo chính sách toàn bộ, Then từ chối toàn tập, không tạo đơn được chấp nhận/không thu/không tiêu lượt mã/không còn giữ. Giỏ nhánh biên vẫn LM4:4, LE4:1, LQ4:1 của HA4/v7 vì chưa mua món nào; MG4 vẫn là quyết định gộp đã hoàn thành, không bị hoàn tác hay thực hiện lại. Nếu chọn mua phần còn hàng phải có bản chọn/báo giá/đồng ý và ý định mới phù hợp, không âm thầm nhận riêng O-An4.

</details>

Điểm cuối của bài là khả năng chỉ đúng **ý định nào, bản nào, lượng nào và nghĩa vụ nào**. Khi đọc một đơn đã chấp nhận, người mua và vận hành phải lần được về phần giỏ nguồn mà không phụ thuộc giỏ hiện tại. Khi đọc một giỏ đang tiếp tục, phải biết phần nào chưa mua mà không nhập lại lượng của đơn cũ. Khi trả một phần, phải tìm được quyền lịch sử và phần còn lại chưa xử lý, không đoán từ tổng tiền hoặc mã SKU.

## Câu hỏi tự kiểm tra

1. Vì sao cặp mã giỏ và SKU không đủ xác định chiếc hàng đã được khách chấp nhận mua?
2. Hai báo giá cùng tổng tiền nhưng khác phân bổ giảm có được coi là cùng nội dung của một đề nghị gửi lại không?
3. Khác biệt giữa đọc lại kết quả đã nhận sau hạn báo giá và nhận một đề nghị mới bằng báo giá đã hết hạn là gì?
4. Khi một dòng đơn giao thành hai kiện, quan hệ nào chứng minh nguồn mua và quan hệ nào chứng minh lượng thực hiện?
5. Vì sao khoản hoàn đang xử lý phải chiếm quyền dù chưa được ghi là thực hoàn thành công?
6. Hai nhà bán cùng dùng mã đơn công khai 00123 thì cần gì để tra đúng đơn và để quyết định có cho người hỏi xem không?
7. Nếu nhà cung cấp kỹ thuật không còn lưu khóa gửi lại sau thời hạn của họ, có thể kết luận ý định cũ chưa từng được nhận không?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

1. **Không đủ bản và phần lượng:** Cùng giỏ có thể mua nhiều lần, cùng SKU có thể khác nhà bán/cấu hình và một dòng chỉ mua một phần. Cần bản nguồn, định danh dòng, phần chọn/lượng, đề nghị và kết quả chấp nhận để lần tới đúng dòng/đơn vị đã mua.
2. **Không:** Phân bổ khác làm quyền hoàn một phần khác dù tổng bằng nhau. Phải so nội dung nghiệp vụ đã chốt, không chỉ tổng; cùng mã ý định với bản khác phải có kết quả xung đột rõ thay vì cập nhật ngầm.
3. **Đọc lịch sử khác tạo cam kết:** Ý định đã nhận hợp lệ vẫn trả kết quả cũ và trạng thái hiện tại của nó sau hạn báo giá. Ý định mới chưa được nhận không có quyền dùng điều kiện hết hạn để tạo đơn; cần bản còn phù hợp và sự đồng ý tương ứng.
4. **Ánh xạ giỏ–đơn khác phân bổ giao:** Nguồn mua có bản giỏ/dòng/phần lượng đi vào dòng đơn. Hai kiện chỉ chia lượng đã mua của dòng đó; tổng giao không vượt nghĩa vụ và không tiêu lượng giỏ lần thứ hai.
5. **Ngăn dùng lại cùng quyền:** Nếu chỉ trừ quyền khi hoàn thành công, hai hồ sơ đồng thời có thể cùng chiếm phần tiền của một đơn vị. Theo dõi riêng đã cấp quyền/đang xử lý/đã thành công; chỉ giải phóng phần chờ khi có kết quả dứt điểm đủ căn cứ, không khi chỉ mất phản hồi.
6. **Cần cả ngữ cảnh và quyền:** Cặp nhà bán/mã công khai hoặc định danh nội bộ ổn định giúp phân biệt đối tượng. Sau khi tìm đúng vẫn phải kiểm tra vai trò và phạm vi người hỏi; biết mã không tự cấp quyền xem giỏ, tiền hoặc đơn khác.
7. **Không:** Hết hạn lưu khóa kỹ thuật chỉ nói khả năng nhận diện gửi lại ở tầng đó đã thay đổi. Phải đối chiếu kết quả nghiệp vụ, đơn, giữ và tiền liên quan trước khi cho phép ý định thay thế; không dựa vào việc không còn khóa để tạo thêm cam kết.

</details>

## Checklist nghiệm thu

- [ ] Mỗi loại mã có ý nghĩa, phạm vi duy nhất và vòng đời; mã SKU, mã giỏ, ý định, đơn và thông điệp không bị dùng thay nhau.
- [ ] Đơn tra được đúng bản nguồn, phần chọn, cấu hình, nhà bán và báo giá đã được khách đồng ý dù giỏ hiện tại đã đổi.
- [ ] Mọi phần lượng mua có ánh xạ nguồn–đích cùng đơn vị; phần chưa chọn và phần thêm mới không bị xóa khi gửi lại.
- [ ] Gộp nguồn lưu lượng đóng góp từng nguồn và quyết định gộp; phát lại quyết định không nhập nguồn lần hai.
- [ ] Cùng ý định/cùng nội dung trả đúng tập kết quả; cùng mã/khác nội dung trả xung đột mà không viết lại cam kết.
- [ ] Kết quả chưa rõ có đường tra theo cùng ý định, không bị coi là thất bại chỉ vì mất phản hồi hoặc chưa thấy mã đơn.
- [ ] Một lần mua nhiều đơn tra đủ các phần chờ/nhận/từ chối; tách kiện hoặc đổi kho không nhân lượng hàng đã mua.
- [ ] Tổng tiền hàng ròng và phí khớp nghĩa vụ đã chốt; quà có quyền và lượng vật lý riêng, không phát sinh tiền hoàn giả.
- [ ] Ca hai ý định tranh món cuối cho thấy cam kết không vượt tồn; thu đủ trong hạn ngăn tác vụ hết giữ cũ giải phóng nhầm.
- [ ] Tiền muộn gắn đúng nghĩa vụ gốc và chính sách tiếp tục/không tiếp tục; thông báo lặp không nhân khoản thu hoặc khoản hoàn.
- [ ] Hoàn một phần dùng phân bổ lịch sử; quyền đang chờ và đã hoàn không vượt lượng/tiền đủ điều kiện, đồng thời không tự tăng tồn bán được.
- [ ] Người chỉ biết mã công khai không xem được dữ liệu ngoài quyền; hồ sơ truy vết không chứa bí mật thanh toán hoặc phần giỏ chưa mua không cần thiết.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức để đối chiếu cách biểu diễn dữ liệu và hành vi của từng nền tảng. Chúng không phải chính sách nghiệp vụ chung: tên trường, vòng đời mã, thời hạn chống lặp, cách giữ hàng hoặc hoàn ưu đãi phải được đặc tả riêng cho dự án. Các quy tắc G17 và bài tập là giả định học tập đã nêu, không phải cam kết sẵn có của các nhà cung cấp.

1. [Shopify Storefront API — Cart](https://shopify.dev/docs/api/storefront/latest/objects/Cart). Tra cứu định danh giỏ, tập dòng, người mua và chi phí ước tính có thể thay đổi tại checkout; dùng để đối chiếu sự khác nhau giữa ý định trong giỏ và cam kết đã chốt.
2. [Shopify Storefront API — CartLine](https://shopify.dev/docs/api/storefront/latest/objects/CartLine). Tra cứu định danh dòng riêng với merchandise, quantity, thuộc tính và phân bổ giảm; dùng để rà việc không coi SKU hoặc vị trí hiển thị là toàn bộ danh tính giao dịch.
3. [commercetools HTTP API — Orders](https://docs.commercetools.com/api/projects/orders). Tra cứu việc tạo Order từ Cart, id/version, orderNumber và các dữ liệu dòng/tiền/thực hiện; dùng làm ví dụ tham khảo khi lập danh mục định danh và quan hệ giỏ–đơn của một sản phẩm cụ thể.
4. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests). Tra cứu nhận diện yêu cầu gửi lại, so tham số và thời hạn lưu kết quả theo phiên bản API; dùng để phân biệt bảo vệ lặp của nhà cung cấp với lịch sử ý định và nghĩa vụ nghiệp vụ của cửa hàng.
