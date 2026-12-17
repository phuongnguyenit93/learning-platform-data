# Thiết kế khóa nhận diện một lần xác nhận mua để chống tạo trùng

> **Trọng tâm bài học:** Thiết kế danh tính ổn định cho một lần khách xác nhận mua và ràng buộc danh tính đó với dữ kiện đã đồng ý để phân biệt gửi lại với mua thêm. **Nguyên tắc cốt lõi:** Cùng lần xác nhận phải hội tụ về cùng kết quả có thẩm quyền, không nhân tác động lên đơn, giữ hàng, quyền ưu đãi hoặc tiền; biết khóa không thay thế quyền truy cập.

## Mục tiêu học tập

- Phân biệt khóa lần xác nhận mua với mã giỏ, phiên bản dữ kiện, mã lần gửi và mã đơn.
- Thiết kế hợp đồng khóa có chủ thể, phạm vi, dữ kiện ràng buộc, kết quả và giới hạn lưu giữ rõ ràng.
- Phân loại gửi lại, xung đột nội dung và mua thêm hợp lệ mà không tự suy ý định từ giỏ giống nhau.
- Kiểm chứng riêng số đơn, lượng giữ, lượt ưu đãi và tác động tiền khi yêu cầu đồng thời hoặc phản hồi bị mất.
- Đặc tả cách tìm kết quả có quyền và xử lý an toàn khi hết hạn hỗ trợ hoặc chưa rõ tác động cũ.

## 1. Một lần mua có thể đi qua nhiều lần gửi

Khách bấm **Xác nhận mua**, màn hình quay lâu rồi báo mất kết nối. Khách bấm lại, ứng dụng tự gửi lại, hoặc nhân viên hỗ trợ tiếp tục thao tác từ một màn hình khác. Ba lần gửi không nhất thiết là ba lần muốn mua. Nếu mỗi lần nhận đều tạo đơn, cửa hàng có thể giữ tồn hai lần, trừ quyền dùng mã hai lần và khởi tạo hai giao dịch thanh toán cho cùng một quyết định mua.

Chiều ngược lại cũng quan trọng: khách có thể thật sự muốn mua thêm một đơn giống hệt đơn vừa đặt. Cùng người mua, cùng sản phẩm, cùng số lượng và cùng địa chỉ chưa đủ để kết luận là trùng. Tự loại đơn thứ hai bằng nội dung giỏ có thể làm mất một giao dịch hợp lệ.

Bài toán phân tích nghiệp vụ là xác định **đâu là một lần xác nhận mua có danh tính ổn định**, rồi quy định các lần gửi liên quan phải hội tụ về một kết quả nghiệp vụ. Khóa nhận diện không chỉ giúp đếm đơn; nó phải bảo vệ cả các quyền và nghĩa vụ phát sinh từ lần xác nhận đó.

Trong bài này:

- **Một lần xác nhận mua** là một ý định mua được khách xác nhận với một bộ dữ kiện và cam kết cụ thể.
- **Gửi lại** là cố tiếp tục hoặc tìm lại kết quả của chính lần xác nhận ấy, không phải tự tạo một lần mua mới.
- **Mua thêm** là một ý định mua mới được xác nhận riêng, dù bộ sản phẩm có thể giống hệt.
- **Chống tác động lặp** nghĩa là không tạo thêm tác động nghiệp vụ cho một hành động đã được công nhận; điều đó không đồng nghĩa không được lưu thêm nhật ký tiếp nhận.

Các quy ước, mã và số tiền dưới đây là dữ liệu học tập của cửa hàng giả định. Thời hạn giữ khóa, chính sách chấp nhận đơn và cách cấp quyền dùng mã phải được chốt cho từng hệ thống; không có một thời hạn cố định phù hợp cho mọi cửa hàng.

## 2. Phân biệt các định danh trước khi thiết kế khóa

### 2.1. Bảy đối tượng dễ bị gọi chung là “mã yêu cầu”

| Định danh | Trả lời câu hỏi nào? | Có thể có bao nhiêu cho một lần mua? | Không được dùng để suy ra điều gì? |
| :--- | :--- | :--- | :--- |
| Mã giỏ hàng | Khách đang lựa chọn trong giỏ nào? | Một giỏ có thể phục vụ nhiều lần mua theo thời gian | Cùng giỏ không có nghĩa cùng lần xác nhận |
| Phiên bản giỏ hoặc bản chào đã xác nhận | Khách đã thấy và đồng ý với bộ dữ kiện nào? | Một lần xác nhận phải trỏ đúng bản được đồng ý | Bản chào chưa chứng minh cửa hàng đã nhận đơn |
| Khóa lần xác nhận mua | Các lần gửi nào thuộc cùng một quyết định mua? | Một khóa ổn định trong phạm vi đã quy định | Có khóa chưa chứng minh đã có đơn hoặc đã thu tiền |
| Mã lần gửi kỹ thuật | Lần truyền hoặc lần nhận thông điệp nào? | Có thể nhiều khi gửi lại | Hai mã lần gửi khác nhau chưa chắc là hai lần mua |
| Mã đơn hàng | Cam kết bán đã được chấp nhận nào? | Theo chính sách bài này, tối đa một đơn cho một lần xác nhận | Mã đơn không thay thế danh tính trước lúc tạo đơn |
| Mã nghiệp vụ giữ hàng, dùng ưu đãi, thu tiền | Tác động cụ thể nào đang được thực hiện? | Mỗi loại có danh tính và phạm vi riêng | Một đơn duy nhất chưa chứng minh các tác động chỉ xảy ra một lần |
| Mã thông báo | Bản tin gửi khách hoặc bản tin đối tác nào? | Có thể nhiều kênh và nhiều lần gửi | Số thông báo không phải số đơn hoặc số khoản thu |

Không nên để một trường `request_id` vừa nghĩa là một lần mua, vừa nghĩa là một lần truyền, rồi dùng nó ở mọi báo cáo. Cần đặt tên hoặc mô tả vai trò đủ rõ để kiểm thử và vận hành phân biệt được.

### 2.2. Khóa phải tồn tại trước rủi ro tạo trùng

Nếu chỉ sinh mã đơn sau khi đã tạo đơn, hai yêu cầu đồng thời có thể cùng đi đến bước tạo và nhận hai mã đơn khác nhau. Kiểm tra hai mã đơn sau đó chỉ giúp phát hiện hậu quả, không ngăn việc giữ hàng hoặc thu tiền hai lần.

Khóa của lần xác nhận cần được cấp hoặc xác lập trước khi luồng có thể tạo tác động không được phép lặp. Cách cấp có thể khác nhau giữa các hệ thống, nhưng đặc tả nghiệp vụ phải trả lời:

1. Sự kiện nào bắt đầu một lần xác nhận mua?
2. Danh tính ổn định được cấp ở đâu và được đưa qua những kênh nào?
3. Lần gửi lại tìm lại danh tính đó như thế nào?
4. Sự kiện nào chứng minh khách bắt đầu một lần mua mới?
5. Khi chưa biết kết quả cũ, giao diện và hỗ trợ có được cấp danh tính mới không?

Khóa có thể được sinh ở ứng dụng hoặc được máy chủ cấp cho phiên xác nhận, nhưng không được giả định mọi kênh tự hiểu cùng một ý nghĩa. Nếu web và ứng dụng đều tự tạo khóa mới cho cùng một quyết định mua, thiết kế vẫn có thể tạo trùng ở cấp nghiệp vụ.

## 3. Chốt hợp đồng của “một lần xác nhận mua”

### 3.1. Đừng bắt đầu bằng độ dài chuỗi khóa

Một chuỗi đủ khó trùng không giải quyết được việc hệ thống thay khóa sau mỗi lần bấm. Ngược lại, một chuỗi giữ nguyên mãi cho cả tài khoản có thể chặn mọi đơn tiếp theo. Trước khi chọn hình thức mã, BA cần chốt hợp đồng ý nghĩa:

| Thành phần hợp đồng | Câu hỏi cần trả lời | Quy ước minh họa |
| :--- | :--- | :--- |
| Chủ thể | Ai đang xác nhận và ai có quyền xem kết quả? | Tài khoản B-82 trong cửa hàng S-01 |
| Phạm vi khóa | Khóa phân biệt trong miền nào? | Cửa hàng, chủ thể và loại nghiệp vụ xác nhận mua |
| Bộ dữ kiện được xác nhận | Sản phẩm, lượng, quyền lợi và tổng nào? | Bản chào Q-82-v3 được khách đồng ý |
| Mốc bắt đầu | Lúc nào một ý định được coi là đã hình thành? | Khách xác nhận bản chào còn đủ điều kiện gửi |
| Kết quả hợp lệ | Có thể trả về những loại kết quả nào? | Đang xử lý, đã nhận đơn, từ chối có căn cứ, cần xác minh |
| Gửi lại | Khi nào được tiếp tục dùng khóa cũ? | Tìm kết quả hoặc tiếp tục cùng lần xác nhận với cùng dữ kiện |
| Thay đổi | Điều gì làm yêu cầu không còn là cùng lần xác nhận? | Đổi số lượng, phương án giao hoặc phiên bản giá đã xác nhận |
| Kết thúc và lưu giữ | Khi nào ngừng tạo tác động, còn giữ bằng chứng gì? | Quyết định cuối không bị gửi lại làm phát sinh đơn mới |

Khách bỏ màn hình hoặc hết phiên đăng nhập không tự chứng minh lần mua thất bại. Đơn có thể đã được nhận trong khi phản hồi bị mất. Đây là lý do cần tách vòng đời màn hình khỏi vòng đời xác nhận mua.

### 3.2. Ba câu hỏi về thay đổi nội dung

Khi dữ liệu khác nhau giữa hai lần gửi, không chỉ so sánh mọi ký tự trong thông điệp. Cần phân biệt:

- **Khác về ý định/cam kết:** từ hai áo thành ba áo, đổi địa chỉ làm thay phí, chọn trả trước thay cho COD theo chính sách cửa hàng. Những thay đổi này không được âm thầm sửa một lần mua đã được chấp nhận.
- **Khác về biểu diễn nhưng cùng nghĩa:** đổi thứ tự các dòng dữ liệu, khác khoảng trắng ở trường không có ý nghĩa nghiệp vụ, cùng một số tiền được biểu diễn theo quy ước đã thống nhất. Cần quy tắc tương đương rõ ràng.
- **Khác về theo dõi kỹ thuật:** mã lần truyền, thời điểm thiết bị gửi lại, thông tin đo tốc độ màn hình. Không nên biến các thay đổi này thành một ý định mua mới.

Một quy tắc đối chiếu dữ kiện phải được định nghĩa theo nghĩa nghiệp vụ và có phiên bản. Không giao cho từng kênh tự chọn vài trường rồi kết luận “giống giỏ”. Cũng không được bỏ qua trường quan trọng chỉ để tỷ lệ gửi lại thành công cao hơn.

### 3.3. Thay đổi sau khi đơn đã được nhận là nghiệp vụ khác

Nếu lần xác nhận K-82 đã tạo đơn O-82 với hai áo, yêu cầu đổi thành ba áo không nên được xử lý như một lần gửi lại của K-82. Có hai hướng khác nhau, tùy chính sách:

- Khách tạo một lần mua mới cho nhu cầu bổ sung, dùng danh tính mới và kiểm tra lại tồn/ưu đãi/giá hiện tại.
- Khách yêu cầu sửa O-82 qua luồng thay đổi đơn, có quyền, mốc khóa, phiên bản và xử lý chênh lệch riêng.

Cả hai đều không được làm biến mất bằng chứng khách từng xác nhận hai áo. Khóa chống tạo trùng không phải quyền sửa đơn đã chốt.

## 4. Phạm vi, chủ thể và cách cấp khóa

### 4.1. Một khóa không nên đứng một mình

Giả sử hai cửa hàng đều có chuỗi K-100. Nếu miền phân biệt được chốt là theo cửa hàng, chúng không phải cùng một lần mua. Nếu hệ thống tiếp nhận nhiều loại thao tác, cùng chuỗi ở yêu cầu tạo đơn và yêu cầu hoàn tiền cũng không được tự động xem là cùng nghiệp vụ.

Một bản ghi nhận diện có thể được mô tả bằng bộ:

```text
Cửa hàng: S-01
Chủ thể hoặc phiên xác nhận đã được ràng buộc: B-82
Loại nghiệp vụ: CONFIRM_PURCHASE
Khóa lần xác nhận: K-82
Bản dữ kiện đã xác nhận: Q-82-v3
Quy tắc đối chiếu dữ kiện: RULE-IDENTITY-v1
```

Đây là mô hình thảo luận nghiệp vụ, không bắt buộc mỗi thành phần đều do trình duyệt gửi hoặc trở thành một cột độc lập. Điều bắt buộc là hệ thống xác định miền phân biệt một cách đáng tin cậy, không chỉ tin vào mã tài khoản hoặc cửa hàng do phía gọi tự khai.

### 4.2. Khóa không phải quyền truy cập

Biết K-82 không có nghĩa được xem địa chỉ, số điện thoại hay kết quả thanh toán của B-82. Mỗi lần tìm kết quả vẫn phải kiểm tra quyền trong đúng cửa hàng và đúng đối tượng. Khóa khó đoán chỉ là một đặc tính hỗ trợ, không thay cho xác thực hoặc kiểm tra quyền.

Không nhét số điện thoại, email hoặc địa chỉ đầy đủ vào khóa để “dễ hỗ trợ tra cứu”. Những dữ liệu đó có thể thay đổi, có thể giống nhau giữa nhiều đơn và có nguy cơ bị lộ qua lịch sử truy cập hay nhật ký. Có thể dùng định danh không mang nghĩa cá nhân và liên kết đến thông tin được bảo vệ ở nơi có quyền phù hợp.

Với khách không đăng nhập, cần một cơ chế ràng buộc phiên xác nhận và bằng chứng truy cập phù hợp. Không mặc nhiên cấp quyền xem toàn bộ đơn chỉ vì khách gửi lại cùng một chuỗi khóa.

### 4.3. Quy tắc cấp và giữ khóa qua thao tác

| Tình huống | Cách hiểu lần mua | Cách xử lý khóa theo hợp đồng minh họa |
| :--- | :--- | :--- |
| Bấm lại vì nút chưa phản hồi | Cùng lần xác nhận | Dùng khóa hiện tại, tìm/tiếp tục kết quả cũ |
| Tự gửi lại sau lỗi kết nối | Cùng lần xác nhận | Không sinh khóa mới chỉ vì thêm lần truyền |
| Tải lại màn hình đang chờ | Chưa biết kết quả của lần hiện tại | Khôi phục tham chiếu xác nhận và tra cứu có quyền |
| Mở trang chi tiết đơn đã thành công | Xem kết quả đã có | Dẫn đến cùng mã đơn, không gọi tạo lần mua mới |
| Bấm “Mua thêm một đơn tương tự” và xác nhận lại | Ý định mới | Cấp khóa mới, kiểm tra lại điều kiện hiện tại |
| Chỉnh giỏ trước khi gửi xác nhận | Bộ dữ kiện mới cần xác nhận | Chuẩn bị lần xác nhận phù hợp bản dữ kiện mới |
| Chỉnh giỏ trong khi lần cũ chưa rõ kết quả | Hai vấn đề phải giải quyết riêng | Không tự thay khóa cũ; làm rõ kết quả cũ trước hoặc trình bày rõ rủi ro mua thêm |
| Nhân viên xử lý yêu cầu khách hỏi đơn đang chờ | Tìm/tiếp tục việc cũ | Dùng tham chiếu cũ trong quyền hỗ trợ, không tạo đơn thay thế chỉ vì chưa thấy phản hồi |

Một nút bị vô hiệu hóa trên giao diện có ích cho trải nghiệm, nhưng không bảo vệ được trước tự gửi lại, hai tab, hai thiết bị hoặc thông điệp đến đồng thời. Quy tắc nhận diện phải được thực thi ở nơi có quyền quyết định chấp nhận và phát sinh tác động.

## 5. Ràng buộc khóa với bộ dữ kiện khách đã xác nhận

### 5.1. Những nhóm dữ kiện cần đối chiếu

Không phải hệ thống nào cũng có cùng mô hình giỏ và bản chào. BA cần lập danh sách các trường có thể làm thay đổi cam kết mua trong phạm vi cửa hàng:

| Nhóm | Dữ kiện minh họa | Vì sao ảnh hưởng nhận diện? |
| :--- | :--- | :--- |
| Bên bán và tiền tệ | Cửa hàng, đơn vị bán, VND | Một bộ sản phẩm ở bên bán khác không phải cùng cam kết |
| Hàng hóa | Biến thể, số lượng, lựa chọn kèm theo | Quyết định giữ tồn và số tiền theo từng dòng |
| Phiên bản giá | Bản chào, đơn giá và kết quả tính đã được xác nhận | Tránh gửi lại với giá hiện tại thay giá khách đã đồng ý |
| Quyền lợi | Mã áp dụng, phân bổ giảm, quyền thành viên liên quan | Quyết định giá thực trả và quyền dùng ưu đãi |
| Giao nhận | Nhóm giao, phương án, phạm vi địa chỉ tác động dịch vụ/phí | Có thể đổi cam kết giao và tổng tiền |
| Thanh toán | Lựa chọn trả trước/COD và phần nghĩa vụ tương ứng | Có thể đổi cửa chấp nhận và nghĩa vụ thu |
| Điều khoản cần đồng ý | Chính sách hoặc điều kiện đặc biệt có phiên bản | Cần chứng minh khách đã chấp nhận đúng nội dung |

Không dùng chữ ký hoặc dấu đối chiếu nội dung để thay toàn bộ bằng chứng. Một giá trị đối chiếu có thể giúp phát hiện thay đổi, nhưng người vận hành vẫn cần biết bản dữ kiện gốc là gì, quy tắc nào được áp dụng và vì sao yêu cầu mới bị xem là khác.

### 5.2. Không đọc giỏ đang sống để xử lý lại lần cũ

K-82 ràng buộc với Q-82-v3 có hai áo. Sau khi gửi, khách đổi giỏ thành ba áo cho nhu cầu khác. Nếu cửa hàng nhận lại K-82 rồi đọc giỏ hiện hành, kết quả của cùng một danh tính có thể biến từ hai thành ba áo.

Quy tắc nên thể hiện rõ:

> Cùng một lần xác nhận phải được đối chiếu với dữ kiện đã gắn cho lần đó, không với trạng thái giỏ đang thay đổi. Dữ liệu mới không được âm thầm ghi đè dữ kiện cũ.

Nếu Q-82-v3 chưa được cửa hàng chấp nhận và đã hết điều kiện áp dụng, kết quả phải giải thích cần báo giá hoặc xác nhận mới. Không trả thành công cho một tổng mới mà khách chưa đồng ý. Nếu đã tạo O-82 hợp lệ, giá hiện tại thay đổi không làm lần gửi lại tự tạo O-83 hoặc đổi giá O-82.

### 5.3. Phân biệt khóa với mã dùng ưu đãi

Khóa xác nhận nhận diện một ý định mua; mã ưu đãi nhận diện một quyền hoặc chương trình áp dụng. Hai khách có thể dùng cùng mã công khai nhưng không cùng lần mua. Một khách gửi lại K-82 không được tiêu thụ thêm lượt dùng mã chỉ vì hệ thống lại chạy qua bước kiểm tra ưu đãi.

Cần tách ít nhất ba sự thật:

1. Khách đã đề nghị sử dụng quyền gì ở bản xác nhận?
2. Cửa hàng đã giữ hoặc công nhận quyền nào cho đơn nào?
3. Khi hủy hoặc trả một phần, quyền lợi được giữ, trả lại hay thu hồi theo chính sách nào?

Không phục hồi quyền dùng mã khi chỉ nhận một lần gửi lại. Cũng không trừ thêm lượt dùng mã vì phản hồi lần tạo đơn đầu bị mất.

## 6. Vòng đời xử lý và kết quả trả về

### 6.1. Trạng thái của xác nhận không phải trạng thái đơn

Sơ đồ sau kết hợp vòng đời của lần xác nhận với cửa xử lý một lần gửi. Nó thể hiện sự hội tụ về công việc cũ, không mô tả giao dịch lưu trữ hoặc bắt buộc một kỹ thuật triển khai:

```mermaid
flowchart TD
    A["Nhận khóa và dữ kiện xác nhận"] --> B{"Đúng chủ thể và phạm vi quyền?"}
    B -- "Không" --> X["Từ chối truy cập, không lộ đơn"]
    B -- "Có" --> C{"Đã có lần xác nhận trong miền khóa?"}
    C -- "Có" --> D{"Dữ kiện tương đương bản gốc?"}
    D -- "Không" --> Y["Báo xung đột, giữ nguyên kết quả cũ"]
    D -- "Có" --> E["Tìm hoặc tiếp tục cùng công việc"]
    C -- "Chưa có, đủ bằng chứng nhận mới" --> F["Tiếp nhận và ràng buộc dữ kiện"]
    F --> G["Một công việc có quyền chốt điều kiện"]
    E --> H["Trả trạng thái hoặc kết quả có thẩm quyền"]
    G -- "Đạt" --> I["Chấp nhận và liên kết một đơn"]
    G -- "Không đạt" --> J["Lưu từ chối có căn cứ"]
    G -- "Chưa rõ tác động" --> K["Chờ xác minh, không tạo tác động thay thế"]
    I --> H
    J --> H
    K --> H
```

Nhánh “chưa có” chỉ hợp lệ khi đã qua kiểm soát bằng chứng và giới hạn hỗ trợ, không phải chỉ vì một màn hình chưa tìm thấy mã. Nếu hai lần gửi cùng đến nhánh này, cửa chốt vẫn phải bảo đảm một công việc có thẩm quyền như mục 9.2; sơ đồ không cho phép cả hai tự quyết nhận đơn.

Đây là vòng đời của công việc xác nhận mua. Sau khi đã nhận đơn, O-82 còn có các trục tiền, giao nhận, hủy và hậu mãi. O-82 được giao xong không làm K-82 trở thành lời mời tạo đơn tiếp theo khi khách gửi lại.

“Chưa biết kết quả” trên thiết bị là nhận thức của phía gọi, không nhất thiết là một trạng thái cuối của cửa hàng. Có thể cửa hàng đã chấp nhận nhưng phản hồi chưa tới, hoặc đang chờ xác minh tác động. Không được suy `timeout` thành “chưa có đơn”.

### 6.2. Hợp đồng kết quả cho gửi lại

| Kết quả đang có | Cùng khóa, cùng dữ kiện nên nhận gì? | Không được làm gì? |
| :--- | :--- | :--- |
| Đang xử lý với chủ sở hữu công việc rõ | Thông tin đang xử lý và cách tìm lại kết quả | Khởi tạo một luồng chấp nhận độc lập thứ hai |
| Đã chấp nhận | Cùng định danh đơn và kết quả nhận đơn có căn cứ | Tạo đơn mới vì lần gọi hiện tại chưa biết mã đơn |
| Đã từ chối có căn cứ | Kết quả từ chối của lần xác nhận đó theo hợp đồng đã chốt | Âm thầm đổi lần từ chối thành lần mua mới chỉ vì tồn vừa tăng |
| Đang xác minh tác động | Trạng thái chờ và phạm vi đã biết, có đường hỗ trợ | Đổi khóa để vượt kiểm soát hoặc khẳng định chưa thu tiền |
| Không tìm thấy bản ghi | Xử lý theo kiểm soát chưa từng tiếp nhận và bằng chứng liên quan | Mặc định chưa có tác động nếu dữ liệu tra cứu chưa đủ tin cậy |
| Thông điệp có dữ kiện khác | Kết quả xung đột nhận diện, không sửa kết quả cũ | Chọn dữ liệu đến sau ghi đè dữ liệu ban đầu |

Cần phân biệt không tìm thấy trong màn hình hỗ trợ, chưa đồng bộ báo cáo và thực sự chưa tiếp nhận nghiệp vụ. Báo cáo cập nhật chậm không phải bằng chứng đủ để tạo lại.

### 6.3. Chính sách với kết quả từ chối và thử lại

Ví dụ K-A bị từ chối vì không còn áo tại thời điểm quyết định. Năm phút sau kho có thêm hàng. Khách gửi lại K-A là tìm/tiếp tục lần xác nhận cũ hay yêu cầu đánh giá lại điều kiện mới? Hệ thống cần một quy ước, không để phụ thuộc vào người viết từng màn hình.

Trong hợp đồng của bài này, **một từ chối cuối cùng có căn cứ vẫn là kết quả của K-A**. Nếu khách muốn thử mua lại khi điều kiện thay đổi, giao diện hiển thị đề nghị mới, khách xác nhận mới và có khóa mới. Trước đó phải chắc chắn K-A không có tác động chưa giải quyết cần bù hoặc đối soát.

Một lỗi kỹ thuật trước khi công việc được tiếp nhận không nhất thiết tạo ra từ chối nghiệp vụ cuối cùng. Đặc tả cần phân loại lỗi theo bằng chứng: chưa tiếp nhận, đã tiếp nhận đang xử lý, đã có kết quả, hay kết quả chưa xác minh. Không gom mọi lỗi thành nút “tạo khóa mới”.

## 7. Ma trận nhận diện các yêu cầu nhìn có vẻ giống nhau

| Khóa | Dữ kiện được xác nhận | Bối cảnh | Kết luận nghiệp vụ | Kết quả cần kiểm chứng |
| :--- | :--- | :--- | :--- | :--- |
| K-1 như cũ | Bản Q-1 như cũ | Phản hồi bị mất | Gửi lại cùng lần mua | Trả cùng kết quả, không thêm đơn/tác động |
| K-1 như cũ | Bản Q-2 đổi số lượng | Đang xử lý K-1 | Xung đột dữ kiện | Không ghi đè; làm rõ lần cũ và xác nhận thay đổi riêng |
| K-1 như cũ | Bản Q-1 như cũ | Đơn đã hủy sau khi nhận | Vẫn tìm kết quả lần mua cũ | Dẫn cùng đơn và trạng thái phù hợp; không tạo lại |
| K-2 mới | Bản giống Q-1 | Khách bấm mua thêm có xác nhận | Lần mua mới hợp lệ về ý định | Kiểm lại tồn, ưu đãi, giá; có thể nhận đơn mới |
| K-2 mới | Bản giống Q-1 | Ứng dụng tự đổi khóa sau mất kết nối | Thiếu bảo vệ liên tục ý định | Không gọi đây là chống trùng đúng chỉ vì mỗi khóa có một đơn |
| Chuỗi K-1 | Bản Q-1 | Chủ thể khác không có quyền | Không được truy cập kết quả cũ | Không lộ dữ liệu đơn; xử lý theo quyền và miền phân biệt |
| K-1 như cũ | Chỉ mã lần gửi đổi | Cùng dữ kiện nghiệp vụ | Không phải lần mua mới | Thêm nhật ký nhận được nếu cần, không thêm nghĩa vụ |
| K-1 như cũ | Dòng được đổi thứ tự theo quy tắc tương đương | Nội dung nghiệp vụ không đổi | Có thể là cùng dữ kiện | Đối chiếu theo quy tắc đã công bố, không theo ý từng kênh |

Điểm quan trọng của dòng khóa mới nhưng tự phát sinh là: khóa chỉ bảo vệ những lần gửi thật sự cùng mang danh tính. Khi chính ứng dụng làm mất quan hệ đó, việc bổ sung một trường khóa không đủ. BA cần chỉ ra cách khôi phục lần xác nhận và hành vi giao diện khi chưa rõ kết quả, thay vì hứa hệ thống sẽ đoán đúng ý khách bằng giỏ hàng.

Không nên tự gộp hai khóa khác nhau chỉ vì tổng tiền và thời gian gần nhau. Có thể đánh dấu để kiểm tra hoặc hỏi lại khi phù hợp, nhưng quyết định chặn, gộp hoặc hủy một lần mua phải có chính sách và căn cứ riêng.

## 8. Ví dụ hoàn chỉnh: phản hồi mất nhưng không mất danh tính lần mua

### 8.1. Dữ kiện và chính sách của ca chính

Cửa hàng S-01 bán cho khách B-82. Bản chào Q-82-v3 được khách xác nhận với dữ kiện:

| Dòng | Hàng | Số lượng | Đơn giá | Tiền trước giảm | Giảm được phân bổ | Tiền hàng thực trả |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| L1 | Áo A, cỡ M | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| L2 | Bình B | 1 | 200.000 | 200.000 | 20.000 | 180.000 |
| Tổng hàng | | 3 | | 800.000 | 80.000 | 720.000 |

Phí giao là 30.000 đồng cho cả đơn. Tổng khách xác nhận trả trước bằng thẻ là **750.000 đồng**. Mỗi áo mang giá trị thực trả 270.000 đồng. Các số tiền trong ca là giá phải trả đã bao gồm các thành phần cần thiết theo giả định, không cộng thêm thuế hay khoản phí khác.

Quyền dùng mã VC-82 được giữ và công nhận tối đa một lần cho chính đơn được nhận. Tồn dành bán đủ áo nhưng chỉ còn một bình. Cửa hàng chấp nhận đơn sau khi xác lập được quyền hàng và quyền ưu đãi; thanh toán tiếp tục bằng một nghiệp vụ gắn với đơn đó. Khách khác không được chiếm phần đã giữ hợp lệ.

Khóa K-82 gắn với chủ thể B-82, S-01, loại xác nhận mua và Q-82-v3. Lần mua này không được cấp khóa khác chỉ vì mất phản hồi. Ca không giả định hủy hoặc hết hạn giữ trong lúc đang xử lý các lần gửi đầu.

### 8.2. Ba lần gửi, một quyết định nhận đơn

| Bước | Sự kiện | Bằng chứng/kết quả nghiệp vụ | Điều không phát sinh thêm |
| :--- | :--- | :--- | :--- |
| A | B-82 xác nhận Q-82-v3 với K-82 | Ghi nhận lần xác nhận và dữ kiện gốc | Chưa được tự nói đã thu tiền |
| B | Yêu cầu R-1 đang được giải quyết | Một công việc có quyền quyết định K-82 | Không cho R-2 tự lập luồng nhận đơn độc lập |
| C | Thiết bị gửi lại R-2 cùng K-82/Q-82-v3 | Nhận trạng thái đang xử lý hoặc kết quả nếu đã có | Không giữ thêm hai áo và một bình |
| D | Cửa hàng chấp nhận và liên kết O-820 | O-820 có L1/L2, giữ hàng và quyền VC-82 đúng một lần | Không tạo O-821 cho cùng K-82 |
| E | Phản hồi nhận đơn của R-1 bị mất | Cửa hàng vẫn có kết quả K-82 → O-820 | Mất phản hồi không xóa quyết định D |
| F | Thiết bị gửi R-3 cùng K-82/Q-82-v3 | Nhận O-820 và trạng thái tiền hiện có | Không gọi tạo khoản thu độc lập mới |
| G | Kết quả thu 750.000 được xác minh cho nghiệp vụ tiền của O-820 | Một khoản thu thành công 750.000 | Thông báo lặp không làm tổng thu thành 1.500.000 |

Ở C, thời điểm phản hồi phụ thuộc trạng thái đã được xác lập, nên không cần hứa lúc nào cũng trả ngay mã đơn. Cần hứa điều quan trọng hơn: không có hai quyền quyết định nhận đơn độc lập cho cùng lần xác nhận.

### 8.3. Bản bàn giao cuối của ca nhận đơn

```text
Lần xác nhận: K-82
Phạm vi: S-01 / B-82 / CONFIRM_PURCHASE
Dữ kiện đã xác nhận: Q-82-v3
Kết quả nhận đơn: ACCEPTED
Đơn liên kết: O-820
Dòng được nhận: L1 x 2, L2 x 1
Tiền hàng sau giảm: 720.000 VND
Phí giao khách chịu: 30.000 VND
Tổng phải trả: 750.000 VND
Quyền ưu đãi được công nhận: VC-82 cho O-820, một lần
Quyền hàng: hai áo và một bình cho O-820, không tăng theo R-1/R-2/R-3
Nghiệp vụ thu: một nghĩa vụ thu 750.000 gắn O-820
Kết quả tiền đã xác minh cuối ca: thu thành công 750.000 VND
Nhật ký nhận được: ba lần gửi cùng lần xác nhận
Số đơn được nhận từ K-82: một
```

Bản ghi này không bắt buộc là một đối tượng duy nhất trong hệ thống. Nó mô tả các bằng chứng tối thiểu cần truy được khi nghiệm thu và khi khách báo bị tạo trùng.

Bốn lựa chọn thiết kế đáng chú ý:

1. **Giữ K-82 qua mất phản hồi:** thiết bị không cần đoán D đã xảy ra hay chưa; gửi lại vẫn tìm cùng công việc và cùng đơn.
2. **Ràng buộc Q-82-v3:** nếu giỏ thay đổi sau D, đơn không bị sửa ngầm; một yêu cầu mang K-82 nhưng khác dữ kiện bị nhận diện là xung đột.
3. **Đối chiếu từng tác động:** số đơn bằng một chưa đủ; quyền VC-82, quyền hàng và nghiệp vụ tiền đều có bằng chứng không bị nhân theo số lần gửi.
4. **Tách nhận đơn khỏi kết quả tiền:** O-820 đã được nhận không tự chứng minh thu thành công; F phải phản ánh trạng thái tiền thật, không tạo lần thu thay thế để làm màn hình xanh.

### 8.4. Nhánh biên: khách khác tranh bình cuối

Khách B-83 gửi một lần xác nhận riêng K-83 có một bình sau khi O-820 đã giữ bình cuối hợp lệ. K-83 không phải bản lặp của K-82 vì là ý định và chủ thể khác.

Kết quả phải tuân theo tồn dành bán và chính sách chấp nhận. Trong ca này B-83 không được nhận cam kết bình đã thuộc quyền giữ O-820. K-83 nhận kết quả không đủ hàng cho phương án đang xác nhận; cửa hàng có thể đề nghị phương án mới nhưng không tự thay sản phẩm hoặc giá.

Nếu một kết quả thu đến muộn cho một lần xác nhận không được chấp nhận, phải giữ bằng chứng khoản tiền thật và xử lý theo luồng ngoại lệ/hoàn thích hợp. Không dùng “đã có tiền” để tự lấy bình của O-820, và không tái gửi tạo đơn dưới khóa mới để hợp thức hóa thiếu tồn.

### 8.5. Nhánh hậu mãi: trả một áo không làm thay lần xác nhận gốc

Sau khi O-820 giao đủ, khách được duyệt trả một áo. Chính sách ca giữ nguyên phân bổ giảm gốc, không hoàn phí giao và không xét lại ưu đãi phần giữ. Giá trị được hoàn là **270.000 đồng**, không phải 300.000.

Một nghĩa vụ hoàn RF-820-1 được lập cho đúng áo và khoản thu của O-820. Nếu yêu cầu hoàn gửi lại, danh tính chống lặp của nghiệp vụ hoàn phải giữ ổn định theo hợp đồng hoàn; không lấy K-82 làm danh tính cho mọi lần trả trong tương lai.

Sau hoàn thành công:

- Tổng thu lịch sử: 750.000 đồng.
- Tổng hoàn thành công: 270.000 đồng.
- Thu ròng: 480.000 đồng.
- Hàng khách giữ: một áo 270.000 và một bình 180.000, cộng phí 30.000 bằng 480.000 đồng.
- Gửi lại K-82 vẫn dẫn O-820, không tạo đơn mua lại để thay áo đã trả.
- Nhận lại áo và nhập bán lại là hai bước khác nhau; quyền hàng không tự tăng chỉ vì có một thông báo yêu cầu hoàn.

Danh tính lần mua được bảo toàn trong suốt lịch sử, còn các hành động phát sinh có danh tính và quyền riêng. Đây là cách tránh biến một khóa thành “mã vạn năng” không giải thích được tác động nào đang được bảo vệ.

## 9. Bảo vệ đơn, hàng, ưu đãi và tiền bằng các quan hệ rõ ràng

### 9.1. Không chỉ nghiệm thu số lượng đơn

Một hệ thống có thể tạo đúng một O-820 nhưng vẫn giữ hàng hai lần nếu hai yêu cầu cùng chạy bước giữ trước khi cùng nhận lại mã đơn. Nó cũng có thể chỉ hiện một giao dịch trên giao diện trong khi đã gửi hai lệnh thu ra ngoài.

Cần xác định hạt nghiệp vụ và điều kiện bảo toàn cho từng tác động:

| Tác động | Hạt cần nhận diện | Điều kiện sau các lần gửi lại K-82 |
| :--- | :--- | :--- |
| Nhận đơn | Lần xác nhận đã ràng buộc dữ kiện | Tối đa một cam kết đơn được nhận |
| Giữ hàng | Đơn, dòng/phần lượng và loại giữ hợp lệ | Không tăng lượng giữ chỉ vì thêm lần truyền |
| Dùng ưu đãi | Quyền dùng, phạm vi và cam kết đơn liên quan | Không trừ thêm lượt, không nhân số giảm |
| Khởi tạo tiền | Nghĩa vụ tiền và danh tính hành động thu | Không sinh hành động thu độc lập thứ hai do tìm lại kết quả |
| Ghi nhận kết quả tiền | Giao dịch thật và tác động đã áp dụng | Bản tin lặp không cộng lần hai |
| Thông báo | Sự kiện nghiệp vụ và chính sách gửi | Có thể gửi lại có kiểm soát nhưng không coi là đơn mới |

Khóa ở biên nhận yêu cầu và định danh ở từng tác động phải có liên kết. Không bắt buộc mọi nơi dùng cùng một chuỗi. Việc lấy một khóa dùng cho mọi mục đích có thể gây xung đột giữa thu lần đầu, thu bổ sung hợp lệ và hoàn một phần.

### 9.2. Yêu cầu đồng thời phải có một kết quả có thẩm quyền

Nếu R-1 và R-2 cùng hỏi “chưa có K-82 đúng không?” rồi cùng tạo tác động, một bước kiểm tra trước riêng lẻ không đủ. Đặc tả nghiệp vụ cần yêu cầu chỉ một công việc có quyền chốt nhận đơn cho danh tính đó, công việc còn lại phải dùng kết quả hoặc trạng thái đã có.

Không cần BA chọn kỹ thuật lưu trữ cụ thể để viết yêu cầu này. Nhưng cần tiêu chí kiểm thử thực tế với hai yêu cầu đồng thời, không chỉ hai yêu cầu tuần tự sau khi mọi thứ đã xong.

Các kết quả được phép khi chồng thời điểm có thể là:

- Một yêu cầu nhận kết quả đã chấp nhận, yêu cầu kia nhận cùng kết quả.
- Một yêu cầu đang xử lý, yêu cầu kia nhận đang xử lý; sau đó cả hai tra được cùng kết quả cuối.
- Phát hiện khác dữ kiện dưới cùng danh tính và trả xung đột, không trộn dữ kiện của hai bản.

Không được có hai đơn được nhận độc lập rồi tự động hủy bớt một đơn mà vẫn báo “không tạo trùng”. Hủy bù là xử lý hậu quả có thể cần thiết, nhưng không đáp ứng điều kiện nguyên thủy nếu hàng, mã hoặc tiền đã bị ảnh hưởng hai lần.

### 9.3. Khóa không thay cửa kiểm tra điều kiện mua

Một khóa mới không cấp thêm tồn, không vượt hạn mức ưu đãi và không mặc nhiên có quyền mua với giá cũ. Mỗi ý định mua mới phải được đánh giá theo chính sách hiện hành trước khi trở thành cam kết mới.

Cùng khóa đã chấp nhận phải bảo toàn kết quả nhận đơn cũ; khóa mới cho mua thêm phải kiểm điều kiện mới. Phân biệt hai điều này giúp không lẫn “giữ giá đã chốt” với “cho phép đặt vô hạn ở giá cũ”.

## 10. Hết hạn, mất thông tin và kết quả chưa rõ

### 10.1. Có ít nhất ba loại thời hạn

| Thời hạn | Nó điều khiển việc gì? | Không được đồng nhất với |
| :--- | :--- | :--- |
| Hạn của bản chào | Khách còn có thể xác nhận giá/điều kiện đó không? | Hạn giữ bằng chứng của đơn đã nhận |
| Hạn giữ hàng hoặc quyền ưu đãi | Quyền tạm thời còn hiệu lực không? | Bằng chứng chưa từng có đơn/tiền |
| Thời hạn hỗ trợ gửi lại và lưu dấu nhận diện | Hệ thống có thể tìm lại/xử lý lần xác nhận trong phạm vi nào? | Quyền tạo lại tác động sau khi mất dấu |

Một thông báo có thể đến sau một trong các thời hạn này. Vì vậy cần quy tắc cho yêu cầu cũ, kết quả tiền muộn và bằng chứng đơn đã tồn tại. Không nên sao chép một con số thời hạn từ nhà cung cấp thanh toán rồi dùng cho toàn bộ vòng đời đơn.

### 10.2. Xóa bản ghi hỗ trợ không biến lần mua cũ thành mới

Giả sử một cơ chế hỗ trợ gửi lại đã hết thời gian lưu, nhưng O-820 vẫn tồn tại và có lịch sử tiền. Nếu K-82 được gửi lại, hệ thống không được dựa duy nhất vào việc thiếu bản ghi ngắn hạn để khẳng định đây là lần xác nhận chưa từng gặp.

BA cần chốt một trong các kết quả phù hợp chính sách và thiết kế dữ liệu:

- Tìm lại liên kết bằng bằng chứng còn được phép giữ và trả kết quả có quyền.
- Từ chối yêu cầu cũ ngoài cửa hỗ trợ, hướng khách tra đơn/nhờ xác minh, không tự tạo tác động mới.
- Yêu cầu một lần xác nhận mới sau khi đã làm rõ tác động cũ và được khách đồng ý mua mới.

Không hứa có thể tìm lại vô hạn nếu chính sách dữ liệu không cho phép. Cũng không coi sự thiếu bằng chứng do đã xóa là bằng chứng chắc chắn của việc chưa mua. Cần trình bày đúng giới hạn và ngăn hành vi có thể tạo thêm nghĩa vụ ngoài ý khách.

### 10.3. Thiết bị mất khóa hoặc đổi tài khoản

Nếu thiết bị mất dữ liệu chờ và khách chỉ nhớ “tôi vừa bấm mua”, tra cứu cần dùng các bằng chứng có quyền: danh sách đơn gần đây, tham chiếu xác nhận đã được lưu, trạng thái tiền và hỗ trợ xác minh. Không yêu cầu khách công khai khóa trong một kênh ai cũng xem được.

Đổi tài khoản không được tự chuyển quyền sở hữu K-82. Sau đăng xuất/đăng nhập khác, màn hình không được hiển thị dữ liệu đơn của người trước chỉ vì còn khóa trong bộ nhớ. Tương tự, nhân viên chỉ nên xem dữ liệu thuộc quyền được giao; có khóa không mở rộng quyền của họ.

## 11. Hợp đồng giao diện và bằng chứng cho vận hành

### 11.1. Thông điệp phải tách tiếp nhận và nhận đơn

| Trạng thái đã biết | Thông điệp phù hợp về ý nghĩa | Thông điệp dễ gây sai |
| :--- | :--- | :--- |
| Chưa có phản hồi xác minh | Đang kiểm tra kết quả lần xác nhận, chưa tạo lần mua mới | Đặt thất bại, hãy đặt lại ngay |
| Đã tiếp nhận, chưa chốt | Đang xử lý cùng lần xác nhận | Đã đặt thành công khi chưa có cam kết |
| Đã nhận O-820 | Đơn O-820 đã được nhận; tiền có trạng thái riêng | Đã thanh toán nếu mới khởi tạo giao dịch |
| Cùng khóa nhưng thay dữ kiện | Nội dung không khớp lần xác nhận trước; cần giải quyết lần cũ | Đã cập nhật đơn theo giỏ mới |
| Từ chối cuối do hết hàng | Lần xác nhận này không được nhận; muốn mua lại cần xác nhận mới khi có hàng | Tự gửi lại cho đến khi hệ thống nhận |

Nút “Thử lại” cần nêu rõ là tìm/tiếp tục lần hiện tại hay bắt đầu mua mới. Nếu hai hành vi có hậu quả khác nhau nhưng dùng cùng một nhãn, khách khó biết mình sắp tạo thêm nghĩa vụ gì.

### 11.2. Bộ câu hỏi hỗ trợ phải trả lời được

Khi khách nói bị đặt hai lần, nhân viên cần tra được:

1. Có bao nhiêu lần xác nhận mua và bằng chứng khách đồng ý cho từng lần?
2. Những lần gửi nào mang cùng danh tính, những lần nào có dữ kiện khác?
3. Mỗi lần xác nhận đã liên kết đơn nào và quyết định ở thời điểm nào?
4. Có giữ hàng, sử dụng ưu đãi hoặc khởi tạo tiền nhiều hơn chính sách cho phép không?
5. Hai khoản ghi nợ nhìn giống nhau là hai giao dịch thật, bản lặp báo cáo hay các loại tác động tiền khác nhau?
6. Công việc nào đang chờ xác minh và ai chịu trách nhiệm giải quyết?
7. Nếu phải hủy/hoàn để khắc phục, hồ sơ nào liên kết nguyên nhân và kết quả để không bù hai lần?

Nhật ký cần đủ để nối sự kiện nhưng không thu thập thừa dữ liệu nhạy cảm. Dữ liệu truy vết nên dùng tham chiếu nghiệp vụ; không lưu thông tin xác thực, bí mật thanh toán hoặc toàn bộ dữ liệu cá nhân vào chuỗi khóa.

## 12. Tiêu chí nghiệm thu cho khóa nhận diện lần xác nhận

Các tiêu chí sau kiểm tra ý nghĩa nghiệp vụ; có thể chuyển thành bộ kiểm thử theo các kênh thực tế.

| Mã | Cho trước | Khi | Thì |
| :--- | :--- | :--- | :--- |
| AC-01 | K-82/Q-82-v3 đã nhận O-820 | Gửi lại cùng K-82 và dữ kiện tương đương | Nhận lại O-820, không thêm đơn hoặc tác động hàng/ưu đãi/tiền |
| AC-02 | Hai yêu cầu cùng K-82 đến chồng thời điểm | Cả hai đi vào cửa quyết định nhận đơn | Chỉ một công việc có quyền chốt; kết quả hội tụ, không hai cam kết độc lập |
| AC-03 | K-82 đang xử lý Q-82-v3 | Yêu cầu khác mang K-82 nhưng tăng L1 lên ba áo | Báo xung đột, không trộn lượng hoặc ghi đè dữ kiện |
| AC-04 | Phản hồi mất sau khi O-820 đã được nhận | Thiết bị tiếp tục cùng lần xác nhận | Không dùng mất phản hồi làm lý do tự cấp lần mua mới |
| AC-05 | Khách chủ động xác nhận mua thêm bản giống giỏ cũ | Gửi khóa mới có bằng chứng ý định mới | Đánh giá điều kiện hiện tại; không tự gộp vào O-820 chỉ vì giống giỏ |
| AC-06 | K-82 đã được nhận, giỏ hiện hành đã thay đổi | Gửi lại K-82 với tham chiếu bản cũ | Kết quả vẫn dựa vào Q-82-v3, không đọc giỏ mới để đổi cam kết |
| AC-07 | Quyền VC-82 đã công nhận cho O-820 | Nhận ba lần gửi cùng xác nhận | Chỉ một lượt quyền dùng được công nhận, phân bổ giảm vẫn 60.000/20.000 |
| AC-08 | O-820 giữ bình cuối hợp lệ | K-83 của khách khác xin cùng bình | Không chấp nhận đồng thời hai quyền giữ vượt tồn dành bán |
| AC-09 | Kết quả thu của O-820 chưa rõ | Khách gửi lại yêu cầu nhận đơn | Tiếp tục tìm kết quả theo nghiệp vụ tiền gốc, không tự phát sinh thu độc lập |
| AC-10 | Đã xác minh thu 750.000 cho một giao dịch | Nhận lại bản tin của chính giao dịch đó | Tổng thu vẫn 750.000, không cộng theo số lần nhận |
| AC-11 | Người khác biết chuỗi K-82 nhưng không có quyền | Họ tìm kết quả | Không lộ thông tin đơn hoặc cho thay đổi đơn |
| AC-12 | Một lần xác nhận đã từ chối cuối vì hết hàng | Hàng được bổ sung, khách gửi lại khóa cũ | Trả kết quả theo hợp đồng từ chối, không âm thầm tạo cam kết mới |
| AC-13 | Cơ chế gửi lại ngắn hạn đã hết lưu nhưng còn đơn có bằng chứng | Yêu cầu cũ xuất hiện lại | Không coi thiếu bản ghi ngắn hạn là quyền tạo thêm đơn |
| AC-14 | O-820 đã giao rồi hoàn một áo 270.000 | Gửi lại K-82 | Vẫn trỏ O-820; không tạo mua lại, thu ròng vẫn 480.000 |
| AC-15 | Hai khóa khác nhau tạo hai tác động không mong đợi do ứng dụng đổi khóa | Điều tra sự cố | Thể hiện đứt quan hệ ý định, không báo đạt chỉ vì mỗi khóa có một đơn |
| AC-16 | Khách đổi tài khoản trên thiết bị còn dữ liệu chờ | Mở lại màn hình | Kiểm tra lại quyền, không hiện đơn của tài khoản trước |

Ngoài kết quả hiển thị, mỗi ca phải đối chiếu các sổ hàng, quyền ưu đãi và tiền liên quan. Không nghiệm thu chỉ bằng ảnh màn hình có một mã đơn.

## Lỗi thường gặp và cách sửa

| Cách làm | Hệ quả thực tế | Cách sửa yêu cầu |
| :--- | :--- | :--- |
| Sinh khóa mới ở mỗi lần bấm | Hai lần bấm cùng ý định vẫn là hai danh tính | Cấp một lần cho quyết định mua, giữ qua các lần tìm/tiếp tục kết quả |
| Dùng mã giỏ làm khóa mãi mãi | Chặn lần mua tiếp theo hoặc lẫn giỏ đã sửa | Tách giỏ, bản xác nhận và lần mua; có hành vi mua thêm rõ |
| Dùng toàn bộ nội dung giỏ làm khóa | Hai lần mua thật giống nhau bị gộp; dữ kiện không quan trọng có thể làm tách trùng | Dùng danh tính ý định và quy tắc đối chiếu nội dung riêng |
| Chỉ ẩn nút sau khi bấm | Không xử lý được tự gửi lại, hai tab hoặc yêu cầu đồng thời | Bảo vệ ở cửa chấp nhận có thẩm quyền và kiểm thử chồng thời điểm |
| Tạo mã đơn rồi mới kiểm trùng | Đơn hoặc tác động đã phát sinh trước kiểm tra | Xác lập danh tính trước rủi ro tác động, liên kết kết quả về danh tính |
| Chỉ bảo đảm một bản ghi đơn | Vẫn giữ tồn, trừ lượt mã hoặc gửi thu hai lần | Nghiệm thu riêng từng loại tác động với định danh và bằng chứng nguồn |
| Cùng khóa nhưng dữ kiện mới ghi đè dữ kiện cũ | Lần gửi lại biến thành sửa giá/lượng không có đồng ý | Báo xung đột; thay đổi đơn hoặc xác nhận mua mới theo luồng riêng |
| Gộp đơn bằng cùng email và khoảng thời gian ngắn | Chặn nhầm đơn quà tặng hoặc nhu cầu mua thêm thật | Dùng bằng chứng ý định, không dùng dấu hiệu gần giống thay danh tính |
| Hết hạn là xóa sạch rồi nhận như mới | Yêu cầu cũ đến muộn tạo thêm đơn hoặc thu | Chốt cửa hỗ trợ, bằng chứng dài hạn phù hợp và kết quả an toàn ngoài cửa |
| Thấy khóa đúng thì trả đủ thông tin đơn | Người biết khóa xem được dữ liệu không thuộc quyền | Kiểm tra chủ thể, miền và quyền ở mỗi lần tra cứu/thao tác |
| Lấy K-82 làm mã duy nhất cho mọi lần thu/hoàn về sau | Chặn tác động hợp lệ mới hoặc gộp sai các nghiệp vụ khác nhau | Giữ quan hệ cha–con, mỗi nghiệp vụ có phạm vi nhận diện riêng |
| Timeout luôn được coi là thất bại cuối | Đặt lại khi đơn hoặc khoản thu cũ thực tế đã thành công | Phân loại theo bằng chứng tiếp nhận và kết quả, có trạng thái cần xác minh |

Một cơ chế khắc phục sự cố có thể cần hủy bù hoặc hoàn bù, nhưng không dùng nó làm lý do chấp nhận thiết kế tạo tác động trùng thường xuyên. Khắc phục cũng phải có danh tính để tránh bù nhiều lần cho một sự cố.

## Bài thực hành

Các bài dưới đây độc lập; không cộng số tiền, tồn hay lượt mã giữa các bài.

### Bài 1. Cùng khóa nhưng có phải cùng dữ kiện?

**Dữ kiện:** Khách C-1 xác nhận bản Q1 gồm một túi 400.000 đồng, giảm 40.000, phí giao 20.000; tổng 380.000. Khóa là K1. Đơn D1 đã được nhận theo Q1, chưa có thông tin xác minh thu tiền. Ba yêu cầu tiếp theo lần lượt là:

- A: K1/Q1, chỉ khác mã lần truyền.
- B: K1 nhưng nội dung thành hai túi, tổng mới chưa được khách xác nhận.
- C: K2 với nội dung giống Q1 sau khi khách chọn rõ “mua thêm một đơn” và xác nhận lại.

**Yêu cầu:** Phân loại A/B/C; nêu kết quả được phép và điều kiện phải kiểm tra. Có được nói D1 đã thanh toán chỉ vì lần xác nhận đã được nhận không?

<details>
<summary>Tự đối chiếu bài 1</summary>

A là tìm lại cùng lần mua, cần dẫn D1 và trạng thái tiền có bằng chứng, không thêm giữ hàng/quyền mã/khởi tạo tiền độc lập. B là xung đột dưới cùng danh tính; không sửa D1 hoặc nhận hai túi bằng dữ liệu khách chưa xác nhận. C là ý định mua mới, có thể tạo đơn khác nếu điều kiện hiện tại đạt; vẫn phải kiểm tra tồn, giá, quyền ưu đãi và quyền thao tác, không bảo đảm nhận mã giảm cũ.

Tổng của Q1 là 400.000 − 40.000 + 20.000 = 380.000 đồng. D1 được nhận chỉ chứng minh cam kết theo cửa chấp nhận đã chốt, không chứng minh đã thu 380.000. Trạng thái tiền phải lấy từ nghiệp vụ tiền liên kết.

</details>

### Bài 2. Phản hồi mất và ba sổ không cùng đúng

**Dữ kiện:** K-B xác nhận hai quyển sách, mỗi quyển 150.000 đồng, không giảm giá, phí giao 15.000; tổng 315.000. Sau hai lần gửi cùng K-B và cùng dữ kiện, chỉ có đơn O-B, nhưng hệ thống có hai bản giữ, mỗi bản giữ hai quyển. Có hai lệnh khởi tạo thu độc lập P1/P2, chưa biết kết quả cuối. Màn hình chỉ hiển thị O-B một lần.

**Yêu cầu:** Đánh giá có đạt chống trùng không; chỉ ra số lượng và tiền đang có rủi ro; nêu thông tin cần xác minh trước khi khắc phục và ba tiêu chí chống tái diễn. Không tự giả định P1/P2 đã thu hoặc thất bại.

<details>
<summary>Tự đối chiếu bài 2</summary>

Chưa đạt. Một đơn đúng không che được giữ bốn quyển cho nhu cầu hai quyển. Phần giữ vượt nhu cầu là hai quyển, cần xác minh bản nào hợp lệ và tác động nguồn trước khi giải phóng; không xóa mù khi hàng có thể đã chuyển sang bước thực hiện khác.

P1/P2 là hai hành động thu độc lập có nguy cơ tác động tổng 630.000 nếu cả hai thực sự thu 315.000, nhưng hiện chưa đủ bằng chứng để khẳng định đã thu 630.000. Cần xác minh danh tính giao dịch, trạng thái từng lần, quan hệ nghĩa vụ và các tác động đã áp dụng; giữ đường xử lý kết quả muộn.

Ba tiêu chí: cùng xác nhận hội tụ một công việc chấp nhận; gửi lại không thêm lượng giữ ngoài hai quyển hợp lệ; tìm lại kết quả tiền không khởi tạo hành động thu độc lập mới. Khi nhận kết quả trùng của một giao dịch thật, sổ tiền không cộng lần hai. Biện pháp bù nếu cần phải có phạm vi và lịch sử riêng, không làm mất chứng cứ sự cố.

</details>

### Bài 3. Hai thiết bị và món hàng cuối

**Dữ kiện:** Tồn dành bán của ly C còn một. Giá ly là 180.000 đồng, phí giao 20.000, không có ưu đãi. Một khách dùng hai thiết bị. Thiết bị web đang chờ kết quả K-W; ứng dụng không khôi phục thông tin đó và tự cấp K-A khi khách bấm “kiểm tra đơn vừa đặt”. O-W đã được nhận và giữ ly theo K-W. K-A chưa được chấp nhận. Không có khoản thu đã xác minh cho K-A.

**Yêu cầu:** Vì sao bảo vệ “mỗi khóa tối đa một đơn” vẫn chưa đủ? Cần sửa hợp đồng giao diện và cách tiếp tục lần mua như thế nào? Nếu K-A nhận kết quả thu thành công 200.000 đến muộn dù không được nhận đơn, có được lấy ly của O-W để nhận thêm K-A không?

<details>
<summary>Tự đối chiếu bài 3</summary>

Khách muốn tìm lần đã đặt, không muốn mua thêm, nhưng ứng dụng đã đổi ý nghĩa thao tác thành một danh tính mua mới. Mỗi khóa có một đơn vẫn có thể tạo hai nghĩa vụ ngoài ý khách nếu còn đủ hàng; trong ca này tồn một chỉ làm lộ thêm rủi ro tranh quyền giữ.

Nút kiểm tra phải tìm lại công việc/đơn có quyền, hoặc đưa vào xác minh nếu không khôi phục được. Nếu khách thật sự muốn mua thêm, cần một hành vi xác nhận riêng và kiểm tra điều kiện hiện tại. Không tự đoán hai khóa là cùng ý định chỉ bằng mã sản phẩm; phải sửa chỗ làm mất quan hệ và có bằng chứng xử lý.

Tổng nghĩa vụ của một ly là 180.000 + 20.000 = 200.000. Nếu tiền của K-A thực sự thu thành công muộn, ghi nhận tiền thật và mở ngoại lệ/hoàn theo chính sách. Không tước quyền giữ hợp lệ của O-W hoặc coi một khoản tiền là quyền tạo thêm tồn. Trong ca giả định không còn phương án thực hiện được chấp nhận, cần giải quyết nghĩa vụ tiền riêng thay vì nhận thêm một đơn thiếu hàng.

</details>

### Bài 4. Thiết kế bản bàn giao cho lần mua và lần hoàn độc lập

**Dữ kiện:** Khách xác nhận K-D gồm ba hộp, đơn giá 120.000 đồng; giảm cấp đơn 36.000 chia đều 12.000 mỗi hộp; phí giao 18.000. Cùng K-D/dữ kiện được gửi ba lần, đơn O-D được nhận một lần và khoản thu đã xác minh là 342.000. Sau giao đủ, khách được duyệt trả hai hộp. Chính sách giữ giảm phần còn lại, không hoàn phí giao. Yêu cầu hoàn H-D đã được tiếp nhận cho hai hộp, chưa có kết quả giao dịch cuối. Khách gửi lại H-D rồi gửi lại K-D.

**Yêu cầu:** Lập bản bàn giao danh tính và kết quả cho K-D, O-D, H-D; tính quyền hoàn và thu ròng nếu hoàn thành công; nêu điều phải chặn khi hoàn đang chờ; viết bốn tiêu chí Given–When–Then, bao phủ tạo đơn, tác động hàng/tiền, hoàn lặp và lịch sử sau trả.

<details>
<summary>Tự đối chiếu bài 4</summary>

Tiền hàng gốc 3 × 120.000 = 360.000; sau giảm còn 324.000; cộng phí 18.000 thành 342.000. Mỗi hộp thực trả 108.000; quyền hoàn hai hộp là 216.000. Nếu hoàn thành công, thu ròng còn 126.000, bằng một hộp 108.000 cộng phí giao 18.000.

| Danh tính | Phạm vi và kết quả cần giữ |
| :--- | :--- |
| K-D | Một lần xác nhận với bản dữ kiện đã chốt, ba lần truyền, một O-D |
| O-D | Ba hộp đã giao, tổng thu lịch sử 342.000, phân bổ giảm 12.000 mỗi hộp |
| H-D | Một nghĩa vụ/luồng yêu cầu hoàn cho hai hộp thuộc O-D, giá trị 216.000, có danh tính tác động tiền riêng |

Khi H-D đang chờ kết quả, phải giữ phạm vi quyền hai hộp và 216.000 đang được giải quyết. Không lập nghĩa vụ độc lập mới cho cùng hai hộp hoặc giải phóng hạn mức chỉ vì phản hồi chậm. Không ghi đã hoàn thành công khi mới tiếp nhận.

Bốn tiêu chí mẫu:

1. **Given** K-D đã liên kết O-D, **When** nhận lần gửi thứ ba cùng dữ kiện, **Then** vẫn trả O-D, không thêm đơn hoặc thêm tác động giữ/dùng quyền/thu độc lập.
2. **Given** khoản thu 342.000 đã được áp dụng cho O-D, **When** nhận bản tin lặp của giao dịch đó, **Then** tổng thu vẫn 342.000; nhật ký nhận tin có thể tăng nhưng số tiền không tăng.
3. **Given** H-D đang giải quyết 216.000 cho hai hộp, **When** khách gửi lại H-D, **Then** tiếp tục/tìm kết quả cùng nghĩa vụ, không có hai quyền hoàn 216.000 độc lập cho cùng lượng.
4. **Given** hoàn 216.000 đã thành công, **When** gửi lại K-D, **Then** dẫn cùng O-D với lịch sử thu 342.000, hoàn 216.000, ròng 126.000; không tạo đơn mua lại hoặc xóa lịch sử giao ba hộp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai lần mua có sản phẩm và tổng tiền giống hệt nhau vẫn có thể cần hai khóa khác nhau?
2. Vì sao khóa xác nhận phải được xác lập trước nguy cơ tạo tác động, thay vì chỉ dùng mã đơn sinh sau cùng?
3. Cùng khóa nhưng mã lần truyền đổi có khác với cùng khóa nhưng số lượng đổi không? Căn cứ phân biệt là gì?
4. Một báo cáo không tìm thấy khóa sau khi hết thời hạn lưu có đủ để tạo lại đơn không? Vì sao?
5. Vì sao người biết đúng khóa vẫn phải được kiểm tra quyền mỗi lần tra cứu kết quả?
6. Đã có một đơn duy nhất thì cần kiểm tra thêm những tác động nào trước khi kết luận chống trùng đạt? Khóa lần mua có thay được danh tính của mọi lần hoàn không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Khách có thể chủ động mua thêm sau khi đã xác nhận lần đầu. Khóa nhận diện quyết định mua, không phải mẫu giỏ; lần mua mới cần bằng chứng đồng ý mới và đánh giá tồn, giá, quyền lợi hiện tại, không được tự gộp vì nội dung giống nhau.
2. Hai luồng có thể phát sinh hai cam kết và tác động trước khi có hai mã đơn để so sánh. Danh tính ổn định phải hiện diện tại cửa quyết định và liên kết được với kết quả; phát hiện hai đơn rồi hủy bù không chứng minh đã ngăn trùng.
3. Có khác. Mã lần truyền mô tả lần gửi kỹ thuật, còn số lượng làm đổi cam kết hàng và tiền. Phải đối chiếu bằng quy tắc tương đương có phiên bản với bản đã xác nhận; không so mọi ký tự máy móc và cũng không bỏ qua trường nghiệp vụ quan trọng.
4. Không. Mất bản ghi hỗ trợ ngắn hạn, báo cáo trễ và chưa từng tiếp nhận là ba tình huống khác nhau. Cần bằng chứng được phép giữ hoặc kết quả ngoài cửa hỗ trợ an toàn; thiếu dấu không phải bằng chứng chắc chắn chưa từng có đơn hay tiền.
5. Khóa chỉ giúp tìm đúng lần xác nhận, không cấp quyền xem địa chỉ hoặc thao tác với đơn. Ràng buộc cửa hàng, chủ thể và quyền hiện tại ngăn lộ kết quả khi khóa bị biết hoặc thiết bị đổi tài khoản.
6. Cần đối chiếu lượng giữ theo dòng, lượt/quyền ưu đãi, khởi tạo nghiệp vụ thu và kết quả giao dịch thật; một đơn có thể che nhiều tác động trùng. Mỗi nghiệp vụ hoàn có phạm vi và danh tính riêng liên kết về đơn/khoản thu, vì một đơn có thể có nhiều lần hoàn hợp lệ chứ không chỉ một hành động duy nhất mang khóa mua.

</details>

## Checklist nghiệm thu

- [ ] Chỉ rõ sự kiện và bằng chứng bắt đầu một lần xác nhận; phân biệt với ý định mua thêm đã đồng ý riêng.
- [ ] Xác lập danh tính trước cửa phát sinh tác động và giữ ổn định qua bấm lại, tải lại, mất phản hồi, hỗ trợ tra cứu.
- [ ] Ghi rõ miền khóa theo cửa hàng, chủ thể/phiên và loại nghiệp vụ; không tin riêng các mã phía gọi tự khai.
- [ ] Ràng buộc đúng bản dữ kiện đã xác nhận; quy tắc tương đương chỉ rõ trường làm thay đổi cam kết và có phiên bản.
- [ ] Cùng khóa và dữ kiện khác trả xung đột, không trộn lượng hoặc sửa ngầm đơn đã nhận theo giỏ hiện hành.
- [ ] Hai lần gửi đồng thời hội tụ một công việc có quyền chốt và cùng kết quả cuối, không tạo hai đơn rồi hủy bù để che trùng.
- [ ] Đối chiếu từng dòng hàng và chứng minh lượng giữ không tăng theo số lần gửi; người khác không lấy phần giữ hợp lệ của đơn cũ.
- [ ] Đối chiếu riêng lượt dùng quyền ưu đãi và phân bổ giảm; gửi lại không trừ thêm lượt hoặc phục hồi quyền tùy ý.
- [ ] Tìm kết quả tiền chưa rõ không khởi tạo nghiệp vụ thu độc lập mới; thông báo trùng một giao dịch không cộng tiền lần hai.
- [ ] Phân biệt hạn bản chào, hạn giữ và hạn hỗ trợ gửi lại; yêu cầu cũ ngoài cửa không mặc nhiên được nhận như một lần mua mới.
- [ ] Tra cứu kiểm tra lại quyền và không lộ đơn khi đổi tài khoản; khóa và nhật ký không chứa dữ liệu cá nhân hoặc bí mật không cần thiết.
- [ ] Sau hủy/trả, khóa mua vẫn dẫn đơn gốc; quyền hoàn, lệnh hoàn và lịch sử tiền có danh tính riêng, không tạo mua lại hoặc hoàn trùng.

## Ghi nhớ

Một đặc tả tốt không chỉ có câu “API phải idempotent”. Nó chỉ rõ **danh tính của quyết định mua, dữ kiện được ràng buộc, kết quả được dùng lại và từng tác động không được lặp**. Nhờ vậy đội giao diện, đơn hàng, kho, ưu đãi, thanh toán và hỗ trợ có cùng cách hiểu về một lần khách thực sự muốn mua.

## Tài liệu tham khảo

1. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra vai trò khóa, đối chiếu dữ kiện và giới hạn lưu giữ; phân biệt hợp đồng API v1/v2 thay vì suy một kiểu trả kết quả hay một thời hạn chung cho vòng đời đơn.
2. [Amazon Builders’ Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): Tra phân biệt ý định mới với yêu cầu giống nội dung, phản hồi tương đương về nghĩa và yêu cầu đến muộn; dùng để đặt câu hỏi thiết kế, không thay chính sách bán hàng của ca.
3. [PayPal Developer — Idempotency](https://developer.paypal.com/api/rest/reference/idempotency/): Tra phạm vi theo loại nghiệp vụ, yêu cầu đồng thời và cách tìm kết quả khi phản hồi chưa rõ; kiểm tra hỗ trợ và thời hạn của từng API, không coi khóa thanh toán là bảo đảm chống trùng cho cả đơn, kho và ưu đãi.
