# Xác định điều kiện gộp giỏ vãng lai với giỏ của tài khoản

> Gộp giỏ là hợp nhất những lựa chọn mua mà khách được quyền tiếp tục, không phải sao chép mọi dòng và giữ nguyên mọi ưu đãi. Nguyên tắc cốt lõi là chỉ gộp khi xác định đúng chủ thể, đúng phạm vi giao dịch và đúng phiên bản; sau gộp vẫn phải kiểm chứng giá, quyền dùng ưu đãi và khả năng đáp ứng từng dòng.

## Mục tiêu học tập

- Xác định khi nào một giỏ vãng lai đủ điều kiện đưa vào giỏ của tài khoản đang đăng nhập.
- Phân biệt dòng có thể cộng số lượng với dòng phải giữ riêng hoặc cần khách giải quyết xung đột.
- Tính lại tiền hàng và ưu đãi sau gộp mà không tự hứa giữ hàng, giữ giá hoặc bảo đảm thanh toán.
- Viết tiêu chí nghiệm thu cho đăng nhập lặp, chỉnh giỏ đồng thời, tranh sản phẩm cuối và gửi lại yêu cầu.
- Truy vết từ dòng giỏ đã hợp nhất đến giá đã chốt của đơn để xử lý trả một phần đúng căn cứ.

## 1. Đăng nhập chưa đủ để quyết định cách gộp

Khách có thể chọn một chiếc áo khi chưa đăng nhập, rồi thấy trong tài khoản đã lưu hai chiếc áo từ hôm trước. Đăng nhập trả lời câu hỏi “tài khoản nào đã được xác thực?”, nhưng chưa trả lời đầy đủ:

- Giỏ trước đăng nhập có thực sự thuộc ngữ cảnh khách đang được quyền sử dụng không?
- Hai dòng đang nói về cùng chào bán, cùng biến thể và cùng điều kiện không?
- Khách muốn mua thêm một chiếc hay chỉ đang tiếp tục một ý định đã lưu ở thiết bị khác?
- Hai chiếc đã lưu còn được bán với giá cũ và đủ điều kiện dùng mã cũ không?
- Một trong hai giỏ có đang gắn với phiên chốt hoặc khoản thanh toán chưa rõ kết quả không?

BA cần mô tả **hợp đồng gộp giỏ**: điều kiện đầu vào, cách tạo kết quả, giới hạn được thay đổi và thông tin phải báo cho khách. Không chọn “cộng tất cả” chỉ vì đây là thao tác dễ cài đặt.

Bài học tập trung vào nghiệp vụ giỏ của cửa hàng hoặc nền tảng thương mại điện tử. Các mã hàng, số tiền và chính sách dưới đây là giả định học tập, không phải cấu hình mặc định của một sản phẩm phần mềm cụ thể.

### 1.1. Kết quả gộp và kết quả đặt hàng là hai việc khác nhau

| Hoạt động | Kết quả được xác nhận | Chưa được suy ra |
|---|---|---|
| Đăng nhập | Tài khoản đang được xác thực trong phiên | Mọi giỏ trên thiết bị đều được chuyển cho tài khoản đó |
| Gộp giỏ thành công | Có một bản lựa chọn mua mới, đã áp dụng quy tắc gộp | Đã nhận bán mọi lượng mong muốn |
| Kiểm tra tồn | Biết khả dụng theo nguồn và thời điểm kiểm tra | Hàng đã được dành riêng cho khách |
| Giữ hàng | Có lượng được giữ theo đúng cơ chế và hiệu lực | Đã thu tiền hoặc giao hàng |
| Tạo đơn | Có hồ sơ giao dịch theo bộ điều kiện được chấp nhận | Thanh toán chắc chắn thành công |
| Hoàn tiền | Có thay đổi ở chiều tiền theo kết quả thực hiện | Giỏ hiện tại được phép sửa lại giá của đơn cũ |

Một màn hình “Đã gộp giỏ” chỉ nên xác nhận việc hợp nhất lựa chọn. Nếu có dòng bị loại, lượng cần giảm hoặc mã không còn hợp lệ, thông báo phải nêu phần đó, thay vì che dưới nhãn thành công chung.

## 2. Kiểm tra chủ thể và phạm vi trước khi đọc nội dung để gộp

### 2.1. Có quyền đối với cả giỏ nguồn và giỏ đích

Giỏ vãng lai thường được nối với một ngữ cảnh truy cập có cơ chế nhận diện riêng. Tài khoản được xác thực không tự động được phép lấy bất kỳ giỏ nào nếu biết mã của nó. Yêu cầu gộp cần được kiểm chứng rằng phiên đang có quyền sử dụng giỏ nguồn, đồng thời có quyền sửa giỏ đích của tài khoản.

Không dùng các dấu hiệu yếu sau làm căn cứ duy nhất để chuyển giỏ:

- Trùng địa chỉ email đã nhập vào biểu mẫu chưa xác minh.
- Trùng tên người nhận, số điện thoại giao hàng hoặc địa chỉ giao.
- Cùng thiết bị dùng chung trong gia đình hoặc ở cửa hàng.
- Mã giỏ có trong một đường dẫn nhưng không có bằng chứng được quyền sử dụng.

Ví dụ: khách A đăng xuất, khách B đăng nhập trên cùng trình duyệt. Không được lấy giỏ đã thuộc tài khoản A để gộp sang B. Với giỏ vãng lai thực sự còn lại trên thiết bị, chính sách cần xác định có tiếp tục đề xuất gộp hay yêu cầu người đang sử dụng lựa chọn rõ ràng. Cách trình bày không được làm lộ nội dung giỏ tài khoản khác.

### 2.2. Hai giỏ nằm trong phạm vi có thể hợp nhất

| Điều kiện cần đối chiếu | Vì sao ảnh hưởng nghiệp vụ | Hướng xử lý khi khác |
|---|---|---|
| Cửa hàng hoặc nền tảng sở hữu giỏ | Quy tắc giá, bên bán và cam kết có thể độc lập | Không tự chuyển qua cửa hàng khác |
| Đồng tiền của bản tính | Không thể cộng trực tiếp hai số tiền khác đồng tiền | Giữ riêng hoặc chuyển sang luồng đổi thị trường có xác nhận |
| Kênh hoặc thị trường được bán | Danh mục, điều kiện cung cấp và ưu đãi có thể khác | Đánh giá lại theo phạm vi đích, chỉ chuyển phần được phép |
| Loại khách và quyền mua | Giá hợp đồng, giới hạn tài khoản hoặc điều kiện xác minh không đi theo phiên vãng lai | Áp chính sách của chủ thể đã xác minh, không sao chép quyền cũ |
| Trạng thái giỏ | Giỏ đang chuyển đổi thành giao dịch có thể không còn là lựa chọn tự do | Tách hồ sơ đang chốt hoặc đang xác minh tiền khỏi phần được gộp |
| Người nhận hoặc cách đáp ứng gắn với dòng | Hàng cá nhân hóa, quyền số và gói giao có thể khác | Giữ riêng hoặc yêu cầu xác nhận, không gộp chỉ vì cùng SKU |

Nếu nền tảng cho phép thay đổi đồng tiền hoặc thị trường, đó là một quyết định có điều kiện riêng. “Gộp được” không có nghĩa giá cũ đã được quy đổi đúng, hàng được bán ở mọi nơi hoặc điều kiện cũ vẫn còn hiệu lực.

### 2.3. Đồng ý gộp là một lựa chọn mua, không phải đồng ý với mọi thay đổi

Có thể thiết kế gộp tự động nếu chính sách đã rõ và kết quả dễ nhìn, hoặc cho khách chọn giữ giỏ tài khoản, thay bằng giỏ hiện tại, hay kết hợp hai giỏ. BA phải xác định cụ thể cách nào được dùng. Không mặc định mọi cửa hàng phải dùng cùng một cách.

Dù tự động hay có câu hỏi, những thay đổi ảnh hưởng số lượng, giá, quyền ưu đãi hoặc cách đáp ứng phải được thể hiện trước khi khách xác nhận chốt đơn. Không chèn thêm sản phẩm vào một đơn đang thu tiền chỉ vì khách vừa đăng nhập.

## 3. Xác định khi nào hai dòng là cùng một lựa chọn

### 3.1. Khóa tương đương nghiệp vụ không chỉ là mã sản phẩm cha

Hai áo cùng mẫu nhưng khác cỡ không được cộng thành một dòng. Ngay cả cùng biến thể, hai chào bán của hai nhà bán khác nhau cũng có thể có giá, nguồn tồn và trách nhiệm trả hàng khác nhau.

Một bộ tiêu chí tương đương có thể gồm:

1. Cùng chào bán và bên bán chịu cam kết.
2. Cùng biến thể hoặc đơn vị bán: một chiếc không đồng nghĩa một hộp.
3. Cùng nội dung cấu hình được mua: khắc tên, kích cỡ đặt riêng, gói thành phần hoặc người được cấp quyền số.
4. Cùng loại điều kiện giá có thể kết hợp theo chính sách, không gộp tùy tiện hàng giá hợp đồng với hàng công khai.
5. Cùng yêu cầu đáp ứng cần giữ riêng ở cấp lựa chọn nếu yêu cầu đó làm thay đổi quyền lợi.

Không nhất thiết đưa kho vào khóa dòng thương mại. Nếu khách mua hai sản phẩm giống nhau từ cùng chào bán nhưng cửa hàng cấp hàng từ hai kho, hệ thống có thể giữ một dòng thương mại và hai phân bổ thực hiện. Chia nguồn giao không được tự nhân đôi lượng mua hoặc lượt ưu đãi.

### 3.2. Chọn quy tắc lượng và nói rõ ý nghĩa

| Quy tắc giả định | Ý nghĩa | Rủi ro phải kiểm soát |
|---|---|---|
| Cộng lượng hai giỏ | Khách muốn mua thêm từ hai tập lựa chọn | Tăng lượng ngoài dự tính nếu hai giỏ là bản tiếp tục của cùng ý định |
| Giữ lượng lớn hơn | Bảo toàn mức mong muốn cao hơn khi chính sách coi hai giỏ là hai bản của cùng lựa chọn | Làm mất ý định mua thêm nếu khách thực sự muốn cộng |
| Ưu tiên một giỏ | Một nguồn được chọn làm kết quả | Xóa mất lựa chọn ở nguồn còn lại nếu khách chưa được biết |
| Hỏi khi trùng dòng | Khách quyết định lượng cuối | Không được dùng giá hoặc tồn đã cũ trong lúc khách cân nhắc |

Các quy tắc này là phương án nghiệp vụ, không phải các phép tính có thể hoán đổi tùy ý. Trong ví dụ của bài, cửa hàng dùng **cộng lượng để lập đề xuất**, sau đó yêu cầu khách giải quyết lượng vượt mức được phép. Không được âm thầm giảm lượng rồi ghi rằng mọi mong muốn đã được gộp đầy đủ.

Giới hạn cần kiểm lại gồm mức mua tối thiểu, bội số đóng gói, giới hạn mỗi khách, lượng tối đa một dòng và khả dụng của đúng chào bán. Hàng tạm ngừng bán có thể được giữ trong danh sách cần xử lý hoặc đưa vào mục lưu sau, nhưng không được tính như dòng đủ điều kiện chốt.

### 3.3. Tách ba loại lượng để không hứa sai

- **Lượng mong muốn sau gộp:** kết quả kết hợp lựa chọn theo chính sách, ví dụ ba cốc.
- **Lượng đang được đề nghị chốt:** phần khách đã chọn tiếp tục sau giải quyết xung đột, ví dụ hai cốc.
- **Lượng đã giữ có hiệu lực:** phần đã được cơ chế giữ chỗ xác nhận; có thể vẫn bằng không dù hai cốc đang hiện trên giỏ.

Nếu chưa có giữ, kiểm tra thấy hai chiếc không ngăn khách khác mua trước. Khi chốt phải xử lý tranh chấp tài nguyên theo cơ chế có kiểm soát; không dựa vào con số từng hiển thị trên giỏ.

## 4. Giá và ưu đãi phải được đánh giá lại đúng thời điểm

### 4.1. Không mang tổng tiền cũ đi qua bước gộp

Giỏ nguồn có thể lưu một giá đã xem, còn giỏ tài khoản chứa giá được tính từ một ngày trước. Bản tính mới phải dựa vào chính sách thực tế của cửa hàng về thời điểm bảo đảm giá. Nếu chưa có cam kết giữ giá, không lấy giá thấp nhất của hai giỏ như một quyền đương nhiên.

Cần phân biệt:

- Giá hiển thị trước đăng nhập.
- Giá áp dụng cho tài khoản đã xác minh tại lúc tính lại.
- Bản tính khách đã chấp nhận để chốt đơn.
- Giá và phân bổ ưu đãi đã lưu trên dòng đơn sau chốt.

Ba bản đầu có thể thay đổi có kiểm soát. Bản cuối là căn cứ lịch sử; việc gộp giỏ sau này không sửa ngược một giao dịch đã tồn tại.

### 4.2. Danh sách mã không phải tổng quyền giảm

Khi giỏ vãng lai có mã X và tài khoản có mã Y, gộp giỏ không tạo quyền dùng cả X lẫn Y. Phải kiểm tra riêng:

- Khách có thuộc đối tượng được dùng mã sau đăng nhập không?
- Mã có còn hiệu lực, còn lượt và còn thỏa phạm vi hàng hoặc bên bán không?
- Ngưỡng tính trước hay sau ưu đãi sản phẩm; có gồm phí giao không?
- Hai ưu đãi có được kết hợp không, và ưu tiên chọn mã theo cách nào?
- Một lượt đã được dành cho phiên chốt khác có thể chuyển sang giỏ mới không?

Đăng nhập không tự tạo khách mới để hưởng mã “lần mua đầu”. Việc đổi mã giỏ hoặc hợp nhất hai giỏ cũng không tự đặt lại số lần được hưởng ưu đãi. Trạng thái sử dụng phải được gắn với đúng chủ thể và sự kiện theo chính sách.

Giỏ có mã không hợp lệ nên nhận kết quả giải thích được. Nếu cửa hàng tự chọn ưu đãi tốt hơn trong nhóm không cộng dồn, BA phải mô tả cách tính và cách thông báo. Nếu cần khách chọn thì bản gộp phải giữ trạng thái cần chọn, không tự chốt một mã một cách khó giải thích.

### 4.3. Không nhân đôi lượt giữ khi chuyển giỏ

Có cửa hàng chỉ giữ hàng lúc chốt, có nơi giữ sớm hơn. Nếu nguồn đã có giữ chỗ hoặc lượt ưu đãi, thao tác gộp cần quyết định rõ giữ đó được chuyển, tiếp tục hay giải phóng. Không được tạo giữ mới rồi quên giữ cũ, cũng không giải phóng giữ cũ trước khi biết kết quả chuyển mà vẫn báo khách được bảo đảm lượng cũ.

Trong phạm vi ví dụ của bài, giỏ không giữ hàng hay lượt mã. Vì vậy gộp chỉ tạo lựa chọn và bản tính; giữ chỗ thuộc bước chốt tiếp theo. Các trường hợp khác phải có quy tắc chuyển tài nguyên riêng, không áp nguyên ví dụ này.

## 5. Một lần gộp phải có kết quả nhất quán dù bị gửi lại

```mermaid
flowchart TD
    A["Khách đăng nhập và yêu cầu gộp giỏ"] --> B["Kiểm chứng quyền với giỏ nguồn và giỏ đích"]
    B --> C{"Phạm vi và trạng thái cho phép?"}
    C -->|Không| D["Giữ nguyên nguồn và trả lý do phù hợp"]
    C -->|Có| E["Đọc đúng phiên bản của hai giỏ"]
    E --> F["Ghép dòng theo tiêu chí tương đương"]
    F --> G["Tính lại lượng, giá và quyền ưu đãi"]
    G --> H{"Có xung đột cần khách quyết định?"}
    H -->|Có| I["Hiển thị phương án cùng phần chưa được chấp nhận"]
    I --> J["Khách xác nhận lựa chọn trên phiên bản còn hiệu lực"]
    H -->|Không| J
    J --> K["Lưu một kết quả gộp và dấu liên kết nguồn"]
    K --> L["Gửi lại cùng yêu cầu nhận cùng kết quả nghiệp vụ"]
```

### 5.1. Đầu vào của quyết định cần có phiên bản

Một bản đề nghị gộp nên chỉ ra giỏ nguồn, giỏ đích và phiên bản của chúng. Trong khi điện thoại đang hiển thị đề nghị, khách có thể sửa giỏ tài khoản trên máy tính. Kết quả không được ghi đè thay đổi mới dựa trên bản cũ.

Ví dụ: đề nghị đang dùng A9 phiên bản 4 có hai cốc; tab khác sửa thành một cốc ở phiên bản 5. Khi khách xác nhận đề nghị cũ, hệ thống cần phát hiện phiên bản không còn phù hợp và tính lại hoặc yêu cầu xác nhận lại. Không ghi kết quả ba cốc từ bản 4 đè lên bản 5 rồi coi đó là lựa chọn mới nhất của khách.

### 5.2. Gửi lại cùng yêu cầu không cộng nguồn lần thứ hai

Yêu cầu gộp cần có cách nhận diện trong đúng phạm vi khách, hai giỏ và nội dung đã gửi. Lần đầu cộng một cốc nguồn vào hai cốc đích không có nghĩa lần gửi lại được cộng thêm một cốc nữa.

Sau khi kết quả đã lưu, nguồn cần có dấu đã được xử lý và liên kết tới kết quả tương ứng. Tùy thiết kế, nguồn có thể được đánh dấu đã gộp hoặc không còn được dùng để lặp lại tác động. Không cần xóa lịch sử để đạt tính duy nhất.

Nếu cùng mã yêu cầu nhưng đổi tài khoản, đổi nguồn hoặc đổi nội dung, đó là xung đột, không phải bản gửi lại hợp lệ. Ngược lại, nếu lần gộp cũ đã thành công và khách chủ động thêm hàng mới sau đó, không được chặn mọi lần gộp tương lai chỉ vì thiết bị từng có một giỏ vãng lai.

### 5.3. Giỏ đang chốt không được biến thành một nguồn tự do

Phải có quy tắc cho các trạng thái sau:

| Trạng thái có bằng chứng | Hướng xử lý nghiệp vụ |
|---|---|
| Chỉ có giỏ đang sửa, chưa giữ, chưa tạo nghĩa vụ tiền | Có thể lập đề nghị gộp nếu các điều kiện khác đạt |
| Có phiên chốt còn hiệu lực | Không tự sửa nội dung đang chốt; tiếp tục phiên đó hoặc hủy/chuyển theo quy tắc rõ ràng |
| Khoản thanh toán chưa rõ kết quả | Theo dõi giao dịch gốc; không coi phần hàng ấy là giỏ mới để thu lần nữa |
| Đã tạo đơn từ giỏ | Đơn giữ lịch sử riêng; không nhập ngược dòng đơn thành lựa chọn cần mua lại |
| Có hàng được thêm mới sau lần chuyển đổi | Nhận diện phần lựa chọn mới theo quy tắc, không trộn với nghĩa vụ cũ |

Cần tách quyền xem hoặc liên kết đơn vãng lai vào tài khoản khỏi thao tác gộp giỏ. Gộp thành công không chứng minh tài khoản được quyền xem mọi đơn có cùng email.

## 6. Ví dụ hoàn chỉnh: gộp giỏ, giải quyết vượt lượng rồi hoàn một phần

### 6.1. Bối cảnh và chính sách của cửa hàng Mộc

Khách đang có quyền dùng giỏ vãng lai G7 và vừa đăng nhập tài khoản A9. Giỏ tài khoản thuộc đúng A9, không có phiên chốt hoạt động hay khoản thanh toán đang xác minh. Hai giỏ cùng cửa hàng, đồng tiền VND và cùng thị trường bán. Giỏ chưa giữ hàng hoặc dành lượt ưu đãi.

| Nguồn | Dòng | Lượng đang chọn | Thông tin giá từng lưu |
|---|---|---:|---:|
| G7 | Cốc xanh, SKU COC-XANH, chào bán của Mộc | 1 | 220.000 đồng/chiếc |
| G7 | Bình trắng, SKU BINH-TRANG, chào bán của Mộc | 1 | 300.000 đồng/chiếc |
| A9 | Cốc xanh, cùng SKU và chào bán | 2 | 210.000 đồng/chiếc |
| A9 | Túi vải, SKU TUI-VAI, chào bán của Mộc | 1 | 160.000 đồng/chiếc |

Chính sách giả định:

- Cùng SKU, chào bán và cấu hình thì cộng lượng để lập đề xuất. Các dòng trong đề đủ tiêu chí tương đương.
- Giá áp dụng khi tính lại: cốc 200.000, bình 300.000, túi 160.000 đồng; giá từng lưu chưa được bảo đảm.
- Cốc giảm sản phẩm 10%; bình và túi không có giảm sản phẩm.
- Mã VANG30 từ G7 giảm 30.000 nếu tiền hàng sau giảm sản phẩm đạt 600.000. Mã TK41 của A9 giảm 41.000 nếu nền tương tự đạt 800.000; A9 đủ điều kiện sử dụng theo dữ kiện.
- Hai mã không cộng dồn. Khách được xem hai lựa chọn hợp lệ và chọn một. Không có giới hạn lượt hay điều kiện khác trong ca này.
- Phí giao của phương án đã xác nhận là 30.000 đồng, không nằm trong nền xét ngưỡng hoặc phân bổ mã.
- Cốc còn hai chiếc khả dụng khi lập đề xuất. Bình và túi đủ lượng. Đây chưa phải giữ chỗ.
- Khi trả một phần được chấp nhận, không tính lại ưu đãi của hàng giữ lại; không hoàn phí giao trong nhánh này; hoàn theo phần tiền hàng đã chốt trên đơn.

### 6.2. Giải quyết lượng trước khi đưa ra tổng tiền cuối

Lượng mong muốn của cốc là `1 + 2 = 3 chiếc`, nhưng chỉ kiểm tra thấy hai chiếc khả dụng. Bản đề nghị nêu rõ “Bạn chọn tổng cộng 3 cốc; hiện chỉ có thể đề nghị tiếp tục 2. Một chiếc còn lại chưa được chấp nhận”.

Khách chọn tiếp tục **2 cốc, 1 bình và 1 túi**. Mong muốn một cốc còn thiếu không được ghi thành đã đặt, cũng không tự nhân thành dòng của một nhà bán khác. Nếu chính sách hỗ trợ lưu sau, có thể lưu mong muốn đó riêng với lời giải thích rằng không phải cam kết có hàng.

Nếu khách không đồng ý giảm lượng, giỏ giữ trạng thái cần giải quyết; không tự sang bước thu tiền cho ba cốc.

### 6.3. Bản tính sau giải quyết xung đột

| Dòng | Giá trước giảm | Giảm sản phẩm | Nền sau giảm sản phẩm | TK41 phân bổ | Tiền hàng thực trả |
|---|---:|---:|---:|---:|---:|
| 2 cốc × 200.000 | 400.000 | 40.000 | 360.000 | 18.000 | 342.000 |
| 1 bình × 300.000 | 300.000 | 0 | 300.000 | 15.000 | 285.000 |
| 1 túi × 160.000 | 160.000 | 0 | 160.000 | 8.000 | 152.000 |
| **Tổng** | **860.000** | **40.000** | **820.000** | **41.000** | **779.000** |

Cả hai mã đều đạt ngưỡng trên nền 820.000 đồng. Nếu chọn VANG30, tiền hàng là `820.000 − 30.000 = 790.000`, tổng gồm phí giao là **820.000 đồng**. Nếu chọn TK41, tổng là `779.000 + 30.000 = 809.000 đồng`. Khách chọn TK41; không có kết quả hợp lệ cộng cả hai mã thành giảm 71.000 đồng.

Phân bổ TK41 theo tỷ lệ nền của từng dòng: `41.000 / 820.000 = 5%`. Vì vậy cốc nhận 18.000, bình 15.000, túi 8.000 đồng. Hai cốc có cùng điều kiện giá nên mỗi cốc có tiền hàng thực trả **171.000 đồng**. Không phát sinh làm tròn trong ca này; nếu tỷ lệ khác tạo phần lẻ, chính sách phân bổ phải bảo đảm tổng phân bổ bằng đúng khoản giảm và truy vết được đến phần lượng hoàn.

### 6.4. Nhật ký kết quả đầu-cuối

| Mốc | Kết quả nghiệp vụ | Điều chưa được suy ra hoặc phải giữ nguyên |
|---|---|---|
| Xác thực A9 | Xác nhận quyền tài khoản và quyền với G7 | Không tự gắn đơn cũ của email khác |
| Lập đề nghị M7 | Cốc mong muốn 3; đề nghị tiếp tục 2; giá được tính lại | Chưa giữ hai cốc |
| Khách xác nhận | Chọn 2 cốc, 1 bình, 1 túi và TK41; tổng 809.000 | Không coi phần thiếu 1 cốc là đã mua |
| Lưu kết quả gộp | A9 có bản giỏ mới; G7 được liên kết tới lần gộp M7 | Gửi lại M7 không cộng thêm G7 |
| Chốt giỏ | Kiểm lại điều kiện; trong nhánh thành công giữ đủ 2 cốc, 1 bình, 1 túi | Không lấy kết quả kiểm tồn ở M7 thay cho xác nhận giữ |
| Tạo đơn O7 | Lưu các dòng và bản tính 809.000 đã được chấp nhận | Đơn không thay đổi theo giỏ A9 sửa sau này |
| Thu tiền thành công | Ghi đã thu 809.000 theo giao dịch của O7 | Chưa chứng minh hàng đã giao |
| Giao đủ | Có bằng chứng giao các phần lượng của O7 | Còn quyền hậu mãi theo chính sách |
| Chấp nhận trả 1 cốc | Giới hạn đúng một cốc và tiền hoàn 171.000 | Không hoàn theo giá cũ 220.000 hoặc giá hiện tại |
| Hoàn thành hoàn | Ghi một khoản hoàn 171.000; tiền thu ròng còn 638.000 | Gửi lại thông báo hoàn không tạo lần hoàn mới |

Đối soát độc lập sau hoàn: một cốc giữ lại 171.000 + bình 285.000 + túi 152.000 + phí giao 30.000 = **638.000 đồng**. Đơn vẫn ghi nhận lịch sử mua hai cốc và trả một, không sửa dòng gốc thành chỉ từng mua một cốc.

### 6.5. Bộ quyết định BA bàn giao

1. **Quyền và phạm vi:** chỉ A9 có quyền sửa giỏ đích; nguồn G7 được kiểm chứng trong ngữ cảnh hiện tại; đồng tiền và thị trường phù hợp.
2. **Lượng và tồn:** cộng để tìm mong muốn, không cộng để hứa bán; quyết định giảm từ ba xuống hai phải có căn cứ và lựa chọn của khách.
3. **Giá và ưu đãi:** tính lại trên bộ lượng cuối, mã không cộng dồn, nền ngưỡng không gồm phí giao; lưu phân bổ 18.000/15.000/8.000 khi chốt đơn.
4. **Tính duy nhất:** M7 chỉ tác động một lần; O7 và giao dịch thu có liên kết riêng, không dùng một nhãn “thành công” thay cho cả ba hoạt động.
5. **Hậu mãi:** trả một cốc truy về tiền thực trả 171.000 trên O7, không truy về giá tạm của G7 hoặc giá giỏ A9 hôm trả.

### 6.6. Các nhánh ngoại lệ độc lập

- **Cốc cuối bị khách khác giữ trước lúc chốt:** nếu không giữ đủ hai cốc, không chấp nhận nguyên bản tính 809.000. Cửa hàng phải báo thiếu và yêu cầu quyết định theo chính sách; nếu khách đổi còn một cốc, phải tính lại ngưỡng mã, không giữ TK41 chỉ vì trước đó từng đủ 800.000.
- **A9 được sửa ở tab khác trước xác nhận M7:** phát hiện phiên bản khác, không ghi đè. Tính lại đề nghị trên bản phù hợp và cho khách thấy thay đổi cần xác nhận.
- **M7 đã lưu nhưng phản hồi bị mất:** gửi lại nhận kết quả của M7 hoặc tiến độ đang xử lý; lượng cốc không tăng lại và không tạo thêm một nguồn G7 để cộng tiếp.
- **Phát hiện G7 đã tạo đơn có tiền chưa rõ:** dừng gộp phần đang thuộc giao dịch đó, theo dõi đơn và giao dịch gốc. Không “giải quyết” bằng tạo giỏ mới rồi thu thêm 809.000.

Các nhánh này không cộng dồn vào luồng hoàn một cốc ở trên. Mỗi nhánh có đầu vào và kết quả riêng để kiểm thử.

## 7. Tiêu chí nghiệm thu theo rủi ro gộp giỏ

### AC1 — Đăng nhập không đủ để chiếm giỏ nguồn

**Given** tài khoản B đã xác thực nhưng giỏ nguồn được xác định thuộc tài khoản A, **When** B gửi yêu cầu gộp dựa trên mã giỏ đó, **Then** không chuyển hoặc làm lộ các dòng của A cho B; giỏ của A không bị thay đổi.

### AC2 — Phạm vi không phù hợp không được cộng trực tiếp

**Given** hai giỏ dùng hai đồng tiền khác nhau và không có luồng chuyển thị trường đã được chấp nhận, **When** khách yêu cầu gộp, **Then** không cộng số tiền hoặc giả định các điều kiện cũ vẫn giữ; trả hướng xử lý phù hợp mà không ghi đè một phần kết quả.

### AC3 — Khác biến thể không bị gộp nhầm

**Given** giỏ vãng lai có áo cỡ M còn tài khoản có áo cùng mẫu cỡ L, **When** gộp theo tiêu chí tương đương, **Then** giữ hai lựa chọn phân biệt; không tạo một dòng hai áo không xác định cỡ.

### AC4 — Vượt lượng phải được giải quyết rõ

**Given** mong muốn cốc sau gộp là ba nhưng chỉ đề nghị tiếp tục được hai, **When** khách xem kết quả, **Then** thấy lượng mong muốn, lượng cần quyết định và ảnh hưởng giá/ưu đãi; chưa có lựa chọn hợp lệ thì không chốt mua ba cốc hoặc âm thầm coi lượng thiếu đã hoàn tất.

### AC5 — Không cộng dồn mã bị loại trừ

**Given** cả VANG30 và TK41 đạt ngưỡng nhưng chính sách không cho cộng dồn, **When** khách chọn TK41 trên bộ lượng của ví dụ, **Then** tổng trước thu là 809.000, chỉ có TK41 trong bản tính được chọn; không giảm thêm 30.000 từ mã nguồn.

### AC6 — Gửi lại không cộng nguồn hai lần

**Given** M7 đã được lưu cho đúng A9, G7 và nội dung xác nhận, **When** cùng yêu cầu được gửi lại, **Then** trả kết quả liên quan M7, không cộng thêm một cốc, bình hoặc lượt mã. Nếu dùng cùng mã nhưng thay giỏ nguồn hoặc nội dung, hệ thống phát hiện xung đột.

### AC7 — Hai giỏ không mất thay đổi đồng thời

**Given** đề nghị dùng A9 phiên bản 4 nhưng A9 đã chuyển phiên bản 5 trước khi xác nhận, **When** xác nhận đề nghị cũ, **Then** không ghi đè bản 5 theo dữ kiện cũ; kết quả gộp mới phải dựa trên phiên bản được kiểm chứng.

### AC8 — Tranh cốc cuối không bán vượt

**Given** ở bước chốt chỉ còn một cốc khả dụng và hai yêu cầu độc lập cùng cần chiếc đó, **When** cơ chế giữ xử lý chúng, **Then** tổng lượng giữ hợp lệ cho chiếc cuối không vượt một. Kết quả gộp giỏ trước đó không cho phép yêu cầu thua vẫn được coi giữ thành công.

### AC9 — Hoàn không lấy giá từ giỏ hiện tại

**Given** O7 đã thu và giao đủ theo ví dụ, một cốc đủ điều kiện trả, **When** hoàn được thực hiện thành công, **Then** hoàn 171.000 một lần, còn tiền thu ròng 638.000; sửa hoặc gộp lại giỏ A9 không thay công thức này.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả ở giao dịch | Cách sửa cụ thể |
|---|---|---|
| Trùng email thì chuyển mọi giỏ hoặc đơn | Lộ dữ liệu và nhầm chủ thể chịu quyền lợi | Xác minh quyền nguồn/đích; tách gộp giỏ với liên kết đơn |
| Cùng mã sản phẩm cha thì cộng dòng | Mất cỡ, bên bán, đơn vị hoặc nội dung cá nhân hóa | Chốt tiêu chí tương đương đầy đủ trước quy tắc lượng |
| Cộng cả hai tổng tiền đã lưu | Giá cũ, ưu đãi cũ và phí bị cộng sai | Lập bộ lượng cuối rồi tính lại theo phạm vi và chính sách giá |
| Gộp là giữ hàng | Khách tưởng có cam kết với lượng chưa được dành riêng | Tách kết quả gộp, kiểm tra tồn và xác nhận giữ |
| Cứ thiếu hàng thì giảm lượng im lặng | Khách nhận đơn khác mong muốn; ưu đãi có thể sai ngưỡng | Giải thích phần thiếu, yêu cầu quyết định và tính lại tiền |
| Gửi lại thì chạy phép cộng lần nữa | Tăng lượng, thay tiền hoặc nhân lượt ưu đãi | Nhận diện lần gộp và dấu đã xử lý nguồn |
| Phiên bản mới nhất là màn hình khách đang mở | Ghi đè thay đổi từ thiết bị khác bằng dữ kiện cũ | Kiểm chứng phiên bản trên hệ thống ở lúc lưu |
| Giỏ đang có đơn vẫn nhập lại như hàng chưa mua | Tạo mua, giữ hoặc thu trùng khi tiền gốc chưa rõ | Tách phần đã chuyển đổi khỏi lựa chọn mới |
| Dùng giá sau gộp hôm nay để hoàn đơn trước | Hoàn thiếu hoặc vượt tiền đã thu | Hoàn theo dòng đơn và phân bổ đã chốt, có lịch sử trả/hoàn |

## Bài thực hành

### Bài 1 — Dòng nào có thể gộp?

Giỏ vãng lai có 1 áo mẫu A cỡ M màu xanh của nhà bán N; 1 áo cùng mẫu cỡ L của N; 1 cốc có nội dung khắc “Lan”. Giỏ tài khoản có 2 áo mẫu A cỡ M màu xanh của N; 1 áo cùng mẫu cỡ M màu xanh của nhà bán P; 1 cốc cùng loại nhưng khắc “Minh”. Giả định cùng phạm vi bán, đủ quyền nguồn/đích và chính sách cộng lượng với dòng tương đương.

Hãy chỉ ra kết quả lượng từng lựa chọn, tiêu chí nào ngăn gộp nhầm và dữ liệu phải kiểm thêm trước khi chốt. Không giả định cùng tên sản phẩm là cùng chào bán.

### Bài 2 — Gộp làm thay đổi quyền dùng mã

Nguồn có 1 hộp X, đích có 1 hộp X và 1 sản phẩm Y. Hai hộp X tương đương, giá mỗi hộp 250.000, Y giá 200.000; không có giảm sản phẩm. Mã TAI60 giảm 60.000 nếu tiền hàng đạt 600.000, không tính phí giao 20.000. Giỏ không giữ hàng. Đề nghị gộp là 2 X và 1 Y; trước lúc chốt chỉ còn 1 X, khách chọn mua 1 X và 1 Y. Không có ưu đãi khác.

Tính tổng của đề nghị ban đầu, tổng đúng sau lựa chọn mới, mức thay đổi khách cần thấy và kết quả nếu khách chỉ chấp nhận tổng cũ. Viết thêm điều kiện để lần gộp gửi lại không tiếp tục cộng X.

### Bài 3 — Phân biệt gộp, mua và hậu mãi

Một lần gộp R5 đã lưu thành giỏ tài khoản phiên bản 8. Từ bản đó đã tạo O5 và thu 560.000 đồng, gồm 3 khăn cùng loại giá niêm yết 200.000/chiếc, được giảm 60.000 chia đều và phí giao 20.000. Đã giao đủ. Sau đó khách mở tab vãng lai cũ và gửi lại R5; đồng thời yêu cầu trả 1 khăn. Theo chính sách giả định, yêu cầu trả được chấp nhận, không tính lại ưu đãi của khăn giữ lại và không hoàn phí giao.

Hãy xác định: bản gửi lại được làm gì; dữ liệu nào làm căn cứ tiền hoàn; số hoàn và tiền thu ròng khi hoàn thành; hành vi nào không được dùng để “đơn giản hóa” lịch sử giỏ hoặc đơn. Nếu kết quả hoàn chưa rõ, có thể gửi một lệnh hoàn mới chỉ vì tab cũ xuất hiện lại không?

### Bài 4 — Đặc tả gộp có thay đổi đồng thời và chiếc cuối

G12 có 1 sản phẩm P, giỏ tài khoản A12 phiên bản 6 có 1 P và 1 Q. Hai nguồn cùng cửa hàng, VND, cùng thị trường; quyền nguồn/đích đã được kiểm chứng, các dòng P tương đương. Chính sách là cộng lượng để lập đề nghị, chưa giữ hàng. P giá 200.000 đồng, Q giá 150.000 đồng, không có giảm sản phẩm. Mã GIAM50 giảm 50.000 nếu tiền hàng đạt 500.000 đồng; phí giao cố định 20.000 không thuộc nền ngưỡng. Không có ưu đãi khác.

M12 đang hiển thị đề nghị từ phiên bản 6. Trước khi khách xác nhận, một tab khác lưu A12 phiên bản 7 với **1 P và 2 Q**. Xác nhận cũ phải bị phát hiện, không được ghi đè bản 7. Khi lập lại đề nghị từ bản 7, P chỉ còn đúng **1 chiếc khả dụng**, Q đủ lượng. Khách được đề nghị chọn tiếp tục 1 P và 2 Q; chưa có giữ chỗ nào của các giỏ này. Ở bước chốt sau gộp, chính sách chỉ chấp nhận đơn và khởi tạo thu khi giữ đủ toàn bộ lượng khách đã xác nhận; nếu giữ thiếu phải xử lý hoàn tác phần giữ của lần chốt đó.

Hãy bàn giao: (a) bảng lượng và tổng tiền của đề nghị cũ, đề nghị theo bản 7 trước giải quyết thiếu, và lựa chọn cuối; (b) kết quả của xác nhận cũ và điều kiện để lưu kết quả gộp mới; (c) ba tiêu chí Given–When–Then cho gửi lại kết quả gộp, hai khách cùng chốt chiếc P cuối và bản tính thay đổi. Không giả định gộp thành công là giữ P thành công; không tạo đơn hoặc thu tiền chỉ vì có đề nghị gộp.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1:** Chỉ hai dòng áo cỡ M màu xanh của N tương đương, cho lượng mong muốn 3. Áo cỡ L của N giữ riêng lượng 1; áo cỡ M của P giữ riêng lượng 1 vì khác chào bán/bên bán; hai cốc khắc khác nội dung giữ thành hai lựa chọn lượng 1 mỗi loại. Cần kiểm lại lượng cho phép, tồn đúng nguồn, giá và ưu đãi của từng lựa chọn cùng khả năng đáp ứng. Kết quả mong muốn không tự chứng minh đã giữ đủ hàng.

**Bài 2:** Đề nghị ban đầu có tiền hàng `2 × 250.000 + 200.000 = 700.000`, đạt ngưỡng; tổng là `700.000 − 60.000 + 20.000 = 660.000 đồng`. Sau giảm còn 1 X, nền hàng là 450.000, không đạt 600.000 nên mã không còn hợp lệ. Tổng mới là `450.000 + 20.000 = 470.000 đồng`. Khách thấy giảm lượng một hộp đồng thời mất giảm 60.000; tổng giảm 190.000, không phải 250.000. Không tự giữ mã hoặc thu theo xác nhận của phương án cũ. Nếu chưa chấp nhận bộ lượng và giá mới, chưa được coi có xác nhận hợp lệ cho phương án 470.000. Lần gộp phải lưu dấu nguồn cùng nhận diện và kết quả, để gửi lại trả kết quả đã có thay vì cộng X lần nữa; lúc chốt vẫn kiểm chứng các điều kiện cần thiết.

**Bài 3:** R5 gửi lại chỉ tra hoặc trả kết quả đã lưu trong phạm vi yêu cầu gốc; không khôi phục ba khăn thành ý định mua mới, không tạo thêm O5 hoặc thu tiếp 560.000. Tiền hàng thực trả là `600.000 − 60.000 = 540.000`, mỗi khăn 180.000. Hoàn 1 khăn là **180.000 đồng**; thu ròng khi hoàn thành còn **380.000 đồng** = 2 khăn giữ lại × 180.000 + phí giao 20.000. Căn cứ là bản chốt O5 và phần lượng/lịch sử hoàn, không phải giỏ hiện tại hoặc tab cũ. Giữ lịch sử mua 3, giao 3, trả 1; không sửa thành chưa từng mua chiếc được trả. Khi hoàn chưa rõ, theo dõi giao dịch hoàn gốc và lượng/tiền đã dành cho yêu cầu đang xử lý, không tạo một lần hoàn độc lập do mở lại tab hoặc gửi lại thao tác.

**Bài 4:** Bảng kết quả theo chính sách đã cho:

| Phương án | Lượng mong muốn hoặc được chọn | Tiền hàng | GIAM50 | Tổng có phí giao |
|---|---|---:|---:|---:|
| Đề nghị M12 dùng A12 phiên bản 6 | 2 P, 1 Q | 550.000 | 50.000 | 520.000 |
| Đề nghị lập lại từ A12 phiên bản 7, chưa giải quyết thiếu | 2 P, 2 Q | 700.000 | 50.000 | 670.000 |
| Lựa chọn cuối sau khi khách chấp nhận giảm lượng P | 1 P, 2 Q | 500.000 | 50.000 | 470.000 |

Xác nhận cũ không được lưu 2 P và 1 Q đè lên bản 7, cũng không được tự chuyển thành chấp nhận 670.000 hoặc 470.000. Phải đọc lại đúng hai nguồn còn đủ điều kiện, cho khách biết lượng P thiếu, tính lại trên bộ lượng cuối và nhận xác nhận cho bản đề nghị còn hiệu lực. Mã vẫn đạt ngưỡng ở phương án cuối vì **tiền hàng đúng bằng 500.000**, không phải nhờ cộng phí giao. Kết quả lưu cần gắn phiên bản nguồn/đích và dấu G12 đã được xử lý; bản tính 470.000 mới là căn cứ để tiếp tục, chưa phải bằng chứng có hàng hoặc đã thu tiền.

1. **Given** kết quả gộp mới đã lưu cho đúng A12, G12 và nội dung được khách xác nhận, **When** cùng yêu cầu được gửi lại do mất phản hồi, **Then** trả kết quả/tiến độ tương ứng, không cộng thêm P hay Q. Nếu thay nội dung dưới cùng mã, phát hiện xung đột; không biến thành một lần gộp mới.
2. **Given** chỉ còn một P và hai khách độc lập cùng chốt một P, chưa có giữ trước, **When** xử lý giữ, **Then** tổng giữ hợp lệ không vượt một; yêu cầu thua phải nhận kết quả không đáp ứng, không được coi đã giữ P chỉ vì đã gộp giỏ. Theo chính sách chỉ chấp nhận đơn khi giữ đủ bộ lượng, không tạo cam kết thành công hoặc khởi tạo thu cho phương án không giữ đủ; mọi phần giữ cần hoàn tác được xử lý có truy vết.
3. **Given** khách đang xác nhận đề nghị dựa trên bản 6 nhưng bản 7 đã tồn tại, **When** xác nhận đến, **Then** phát hiện dữ liệu cũ và yêu cầu xác nhận lại phương án còn hiệu lực. Không suy rằng đồng ý 520.000 cho 2 P, 1 Q cũng là đồng ý 470.000 cho 1 P, 2 Q, vì số tiền giảm không làm hai bộ hàng trở thành cùng cam kết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tài khoản đã đăng nhập vẫn phải được kiểm tra quyền với giỏ nguồn, kể cả khi hai nơi ghi cùng email?
2. Cùng SKU nhưng khác nội dung khắc hoặc khác bên bán có thể cộng thành một dòng không? Cần căn cứ nào ngoài tên sản phẩm?
3. Khi nào quy tắc giữ lượng lớn hơn phù hợp hơn cộng lượng, và vì sao BA không được đổi qua lại hai quy tắc mà không chốt chính sách?
4. Vì sao dấu nguồn đã gộp và kiểm tra phiên bản đích giải quyết hai rủi ro khác nhau, không thể thay thế cho nhau?
5. Nếu một giỏ đã chuyển thành đơn có thanh toán chưa rõ, tại sao gộp các dòng đó vào giỏ mới không phải cách an toàn để khách mua tiếp?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Xác thực tài khoản không chứng minh quyền sử dụng mọi giỏ cùng dấu liên hệ.** Email nhập chưa xác minh, thiết bị dùng chung hoặc mã giỏ bị chia sẻ có thể nối tới người khác. Kiểm chứng quyền của cả nguồn và đích giúp không chuyển lựa chọn hay làm lộ giỏ của chủ thể khác.
2. **Không được tự cộng nếu khác biệt làm thay đổi lựa chọn hoặc cam kết.** Nội dung khắc là cấu hình khách mua, còn bên bán xác định chào bán và trách nhiệm thực hiện/hậu mãi. Chỉ gộp khi toàn bộ tiêu chí tương đương đã chốt đều khớp, không chỉ SKU hoặc nhãn hiển thị.
3. **Giữ lượng lớn hơn có thể phù hợp khi hai giỏ là hai bản tiếp tục của cùng ý định theo chính sách.** Cộng lượng lại phù hợp khi khách muốn mua thêm từ hai nguồn. Đổi quy tắc tùy lúc có thể tăng hàng ngoài ý muốn hoặc làm mất nhu cầu mua thêm, nên phải xác định ý nghĩa và cho khách thấy lượng cuối.
4. **Dấu nguồn ngăn cùng phần lựa chọn bị cộng lần nữa; phiên bản bảo vệ thay đổi mới của giỏ đích.** Một thao tác chỉ chạy một lần vẫn có thể ghi đè tab vừa sửa nếu dùng bản cũ. Ngược lại, dùng phiên bản mới mà bỏ dấu nguồn vẫn có thể cộng nguồn lần thứ hai. Phải kiểm soát cả tính duy nhất lẫn điều kiện lưu.
5. **Đơn và khoản tiền gốc đã có vòng đời cần tiếp tục đối soát.** Nhập lại như hàng chưa mua có thể giữ tồn, tạo đơn hoặc thu thêm trong khi lần cũ vẫn thành công sau đó. Theo dõi giao dịch gốc, tách lựa chọn mới thật sự và chỉ mở lần mua mới theo quyết định rõ ràng, không dùng gộp để che kết quả chưa biết.

</details>

## Checklist nghiệm thu

- [ ] Kiểm chứng quyền với giỏ nguồn và giỏ tài khoản đích trước khi chuyển hoặc hiển thị nội dung.
- [ ] Đối chiếu cửa hàng, đồng tiền, thị trường và trạng thái; có kết quả rõ cho cặp giỏ không đủ điều kiện gộp.
- [ ] Chốt tiêu chí tương đương của chào bán, biến thể, đơn vị và cấu hình; khác bên bán hoặc cá nhân hóa không bị gộp nhầm.
- [ ] Nêu rõ quy tắc lượng; tách lượng mong muốn, lượng khách chọn tiếp tục và lượng đã giữ có hiệu lực.
- [ ] Lượng vượt tồn hoặc giới hạn cần quyết định được hiển thị, không bị âm thầm giảm rồi coi đã đáp ứng đủ.
- [ ] Tính lại giá, nền ngưỡng, quyền và khả năng kết hợp mã trên bộ lượng cuối; phí giao không bị đưa sai vào nền ưu đãi.
- [ ] Đề nghị gộp gắn phiên bản nguồn/đích; thay đổi đồng thời không bị ghi đè bởi xác nhận cũ.
- [ ] Cùng yêu cầu/cùng nội dung trả kết quả gốc, nguồn đã gộp không bị cộng tiếp; cùng mã/khác nội dung được phát hiện xung đột.
- [ ] Giữ hàng hoặc lượt ưu đãi có cơ chế chuyển/nhả riêng; kiểm thử chiếc cuối không cho tổng lượng giữ hợp lệ vượt khả dụng.
- [ ] Đơn và thanh toán đã phát sinh được tách khỏi giỏ tự do; hoàn một phần truy về phân bổ trên dòng đơn, gồm cả lượng/tiền đang xử lý.

## 8. Ghi nhớ khi bàn giao quy tắc gộp

Một đặc tả gộp giỏ có thể kiểm chứng phải chỉ ra **ai được gộp, giỏ nào được gộp, dòng nào tương đương, lượng được chọn ra sao và điều kiện tiền nào phải tính lại**. Nó cũng phải nói rõ các trường hợp chưa được chuyển thành cam kết: hàng chưa giữ, giá chưa xác nhận, ưu đãi chưa kiểm hoặc tiền gốc chưa rõ.

Kết quả tốt không chỉ là một giỏ trông gọn hơn. Từ từng dòng sau gộp phải truy được nguồn lựa chọn, lần quyết định và bản tiền đã chấp nhận; từ đơn đã tạo phải tính được tiền hoàn của một phần lượng mà không phụ thuộc vào việc khách đăng xuất, đổi thiết bị hay tiếp tục gộp giỏ trong tương lai.

## Tài liệu tham khảo

1. [commercetools — Cart merge strategies](https://docs.commercetools.com/learning-implement-carts-and-shopping-lists/manage-signups-and-signins/cart-merge-strategies). Tra cứu lựa chọn gộp vào giỏ tài khoản, dùng giỏ vãng lai làm giỏ mới và tiêu chí khớp dòng. Đây là ví dụ nền tảng có quy tắc giữ lượng lớn hơn cho dòng khớp, không phải mặc định cho chính sách cộng lượng của cửa hàng Mộc trong bài.
2. [commercetools — Carts and Orders APIs overview](https://docs.commercetools.com/api/carts-orders-apis-overview). Tra cứu mục **Cart merge** về điều kiện phạm vi, đồng tiền và trạng thái, cùng quan hệ giỏ–đơn–thanh toán; dùng để lập câu hỏi rà soát hợp đồng gộp và tránh nhập ngược nghĩa vụ đã phát sinh thành lựa chọn tự do.
3. [Shopify Storefront API — Cart](https://shopify.dev/docs/api/storefront/latest/objects/Cart). Tra cứu các dòng hàng, danh tính người mua, mã giảm và chi phí ước tính có thể thay đổi ở bước chốt; giúp đối chiếu vì sao bản tiền sau đăng nhập/gộp chưa tự là giá lịch sử của đơn.
