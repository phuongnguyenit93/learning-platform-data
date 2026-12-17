# Xử lý tổ hợp biến thể không tồn tại hoặc chưa được mở bán

> Trọng tâm là xác định đúng lựa chọn khách đang yêu cầu có phải một mặt hàng được phép nhận bán ở thời điểm chốt hay không. Nguyên tắc cốt lõi: một tổ hợp xuất hiện trên bộ chọn, một SKU đã được tạo hoặc một chiếc hàng đang có trong kho đều chưa đủ chứng minh cửa hàng đã cam kết bán tổ hợp đó cho khách.

## Mục tiêu học tập

- Phân biệt tổ hợp không tồn tại, tổ hợp chưa mở bán, tổ hợp ngừng nhận đơn và tổ hợp đang bán nhưng không đủ lượng khả dụng.
- Chuyển ma trận biến thể thành kết quả chọn hàng, kiểm tra giỏ và điều kiện chấp nhận đơn có thể kiểm chứng.
- Đặc tả hành vi khi danh mục thay đổi giữa lúc khách xem hàng, giữ chỗ, chốt đơn và gửi lại yêu cầu.
- Tính lại giá, quyền dùng ưu đãi và tiền hoàn của từng dòng mà không tráo biến thể hoặc dùng trạng thái hiện tại để sửa lịch sử.
- Viết tiêu chí nghiệm thu cho tổ hợp bị chặn, hai khách tranh biến thể cuối và khoản thanh toán có kết quả đến muộn.

## 1. Không có tổ hợp và chưa nhận bán là hai quyết định khác nhau

Một sản phẩm áo có thuộc tính màu và cỡ. Danh sách màu gồm xanh, đỏ; danh sách cỡ gồm M, L, XL. Từ đó có thể tạo ra sáu cặp về mặt toán học, nhưng không được kết luận cửa hàng có sáu mặt hàng để bán. Nhà sản xuất có thể không làm đỏ XL; cửa hàng có thể đã nhập xanh XL nhưng chưa mở bán; xanh L có thể đang bán nhưng chiếc cuối đang được giữ cho người khác.

Phân tích phải trả lời lần lượt:

1. Cặp giá trị có nằm trong tập lựa chọn hợp lệ của sản phẩm không?
2. Có đúng mặt hàng hoặc chào bán tương ứng không, hay chỉ có tên tùy chọn?
3. Mặt hàng đó có được nhận đơn trong kênh, thị trường và thời gian của giao dịch không?
4. Khách có đủ điều kiện mua và chọn đúng đơn vị bán không?
5. Lượng còn có thể cam kết có đủ cho yêu cầu mới không?

Năm câu hỏi liên quan nhau nhưng không được thay thế cho nhau. Tồn kho bằng một không trả lời câu hỏi đã mở bán; một ngày mở bán trong tương lai không chứng minh tổ hợp đã được tạo; một mã SKU đúng cũng không chứng minh chào bán của nhà bán đang được phép nhận đơn.

### 1.1. Tách bốn trục trước khi đặt nhãn cho khách

| Trục quyết định | Câu hỏi nghiệp vụ | Ví dụ kết quả |
|---|---|---|
| Cấu trúc biến thể | Các giá trị có kết hợp thành mặt hàng hợp lệ không? | Xanh–M hợp lệ; Đỏ–XL không có trong ma trận |
| Hiệu lực nhận bán | Cửa hàng có nhận đơn mới cho mặt hàng này ở phạm vi hiện tại không? | Đã lên lịch nhưng chưa đến giờ; đang nhận; tạm dừng |
| Điều kiện giao dịch | Khách và lần mua này có được dùng chào bán không? | Chỉ dành cho nhóm được duyệt; chỉ áp dụng trên kênh xác định |
| Khả năng đáp ứng | Có thể cam kết bao nhiêu đơn vị cho yêu cầu mới? | Một chiếc khả dụng; không còn khả dụng; chỉ cho đặt trước theo hạn mức |

Không nhất thiết hệ thống phải lưu đúng bốn trường như bảng. Yêu cầu nghiệp vụ là có thể giải thích và kiểm chứng riêng từng quyết định. Nếu dữ liệu nguồn gộp nhiều ý nghĩa trong một nhãn “Không khả dụng”, BA vẫn phải hỏi nhãn đó chặn hành động nào, cho phép hành động nào và xử lý đơn cũ ra sao.

### 1.2. Bảng phân biệt các trường hợp dễ nhầm

| Trường hợp | Điều đã biết | Chưa được suy ra | Hướng xử lý |
|---|---|---|---|
| Tổ hợp không tồn tại | Không có mặt hàng hợp lệ cho đúng bộ lựa chọn | Sẽ có hàng nếu chờ; có thể đổi sang tổ hợp gần giống | Ngăn tạo dòng mua; chỉ rõ lựa chọn cần thay đổi |
| Tổ hợp tồn tại, chưa mở bán | Có mặt hàng nhưng chưa nhận đơn mới trong phạm vi xét | Chỉ cần tăng tồn là mua được; đã có giá chốt | Hiển thị trạng thái chờ mở theo chính sách; không cho chốt sớm |
| Đang bán, không đủ khả dụng | Mặt hàng và hiệu lực bán hợp lệ nhưng lượng mới chưa đáp ứng | Mặt hàng bị xóa; đã hết vĩnh viễn | Thông báo thiếu lượng; chỉ cho đặt trước nếu có luồng được phê duyệt |
| Tạm dừng nhận đơn mới | Trước đây có thể bán, hiện tại chặn giao dịch mới | Mọi đơn cũ phải hủy; mọi khoản thu phải hoàn ngay | Chặn mới; xử lý nghĩa vụ đã phát sinh theo quy tắc riêng |
| Không bán ở kênh đang xem | Có thể bán ở một phạm vi khác | Khách đã được chấp nhận mua qua phạm vi hiện tại | Giải thích giới hạn phù hợp; không tự chuyển giỏ sang kênh khác |
| Đã nhận bán nhưng tiền đang xác minh | Đã có cam kết hoặc yêu cầu gốc cần theo dõi | Được tạo đơn khác vì lần mở trang mới thấy không bán | Tra giao dịch gốc và xử lý tiền theo cùng hồ sơ |

Các tên trên là thuật ngữ của bài học, không phải bộ trạng thái bắt buộc cho mọi nền tảng. Điều quan trọng là những trạng thái khác bản chất không bị xử lý bằng cùng một tác động ngầm.

## 2. Ma trận biến thể là căn cứ, không phải tích của các danh sách thuộc tính

### 2.1. Lưu quan hệ tổ hợp có thực

Một ma trận đơn giản có thể được trình bày như sau:

| Màu / Cỡ | M | L | XL |
|---|---|---|---|
| Xanh | Có mặt hàng, đang nhận bán | Có mặt hàng, đang nhận bán | Có mặt hàng, chưa mở bán |
| Đỏ | Có mặt hàng, chưa mở bán | Có mặt hàng, đang nhận bán | Không tồn tại tổ hợp |

Danh sách cỡ chung của sản phẩm có XL không có nghĩa mọi màu đều có XL. Tương tự, tìm thấy sản phẩm cha không chứng minh tìm thấy đúng biến thể con. Khi khách đã chọn Đỏ và XL, kết quả phải bám đúng cặp Đỏ–XL, không được lấy trạng thái XL của Xanh hoặc trạng thái Đỏ–L để suy ra mua được.

Với sản phẩm có ba thuộc tính như màu, cỡ, kiểu tay, kiểm tra phải xét toàn bộ bộ lựa chọn. Cặp Xanh–M có thể hợp lệ với tay ngắn nhưng không hợp lệ với tay dài. Một phần lựa chọn đúng chưa đủ chấp nhận dòng mua.

### 2.2. Phân biệt chưa chọn đủ với chọn đủ nhưng sai

- **Chưa chọn đủ:** khách mới chọn màu Xanh, chưa chọn cỡ. Hệ thống cần mời hoàn tất lựa chọn; chưa có một dòng bán xác định để hứa giá cuối và giữ hàng.
- **Chọn đủ, tổ hợp không tồn tại:** khách chọn Đỏ–XL. Hệ thống có thể chỉ rõ cỡ XL không được cung cấp cho màu Đỏ, nhưng không được tự đổi cỡ thành L rồi cho rằng khách đã đồng ý.
- **Chọn đủ, tổ hợp tồn tại nhưng chưa mở:** khách chọn Xanh–XL. Thông tin cần nêu là chưa nhận bán, không phải lỗi khách chưa chọn cỡ.
- **Chọn đủ, đang bán nhưng lượng yêu cầu quá lớn:** khách chọn Xanh–L, yêu cầu hai chiếc khi chỉ còn một khả dụng. Đây là vấn đề lượng, không phải cấu trúc tổ hợp.

Cách phân loại này làm thay đổi thông báo, khả năng sửa giỏ và tiêu chí kiểm thử. Nếu tất cả đều trả về “Sản phẩm không hợp lệ”, khách không biết nên đổi lựa chọn, giảm lượng hay chờ một lần mở bán khác.

### 2.3. Định danh phải theo mặt hàng và chào bán thực tế

Dòng giỏ cần nối được lựa chọn khách thấy với mặt hàng được nhận bán: sản phẩm, bộ giá trị biến thể, đơn vị bán, chào bán hoặc nhà bán nếu có, cùng số lượng. Không dùng riêng tên “Áo Xanh M” làm khóa nghiệp vụ vì tên hiển thị có thể được sửa, dịch hoặc dùng lại.

Một sản phẩm gốc có cùng biến thể nhưng được hai nhà bán chào bán vẫn có hai phạm vi quyết định nhận bán. Nhà bán A chưa mở bán không được xử lý bằng cách giữ hàng của B mà không thông báo cho khách. Tương tự, quy cách hộp hai chiếc không được âm thầm thay cho chiếc lẻ chỉ vì chúng dùng cùng nguồn hàng vật lý.

Các trường tối thiểu của **sản phẩm phân tích** không nhất thiết là thiết kế cơ sở dữ liệu. Có thể bàn giao một bảng đủ truy vết:

| Nội dung cần đối chiếu | Mục đích |
|---|---|
| Mặt hàng và bộ lựa chọn được khách xác nhận | Không tráo cỡ, màu, quy cách hoặc nhà bán |
| Phạm vi nhận bán | Giải thích vì sao mặt hàng được nhận ở lần mua này |
| Mốc và phiên bản điều kiện đã kiểm tra | Phân biệt kết quả cũ với điều kiện đang có hiệu lực |
| Lượng và tài nguyên đã được giữ | Không coi kết quả xem trang là một lần giữ hàng |
| Giá và ưu đãi của dòng đã chốt | Tính tiền và hậu mãi theo đúng cam kết |
| Mã yêu cầu cùng kết quả gốc | Nhận diện gửi lại mà không tạo tác động mới |

## 3. Từ bộ chọn đến chấp nhận đơn: kiểm tra ở đúng điểm chốt

### 3.1. Bộ chọn phải giúp khách sửa đúng lựa chọn

Có nhiều cách trình bày hợp lệ: ẩn cặp không có, vô hiệu hóa tùy chọn, hoặc cho chọn rồi giải thích rõ. BA cần chốt hành vi cho từng trạng thái thay vì áp một cách hiển thị cho mọi trường hợp.

Ví dụ khi màu Đỏ đang được chọn:

- Cỡ XL không có trong ma trận: không cho thêm vào giỏ; thông điệp không hứa ngày có hàng.
- Cỡ M đã có mặt hàng nhưng chưa mở: có thể hiển thị “Chưa mở bán” nếu chính sách công khai thông tin này.
- Cỡ L đang bán nhưng hết khả dụng: hiển thị đúng khả năng mua hiện tại; không biến nút “Thông báo khi có hàng” thành đơn đặt trước.

Nếu khách đổi màu từ Xanh sang Đỏ trong khi đang giữ lựa chọn XL, phải xét lại toàn bộ tổ hợp. Có thể bỏ lựa chọn XL và yêu cầu chọn cỡ khác, hoặc giữ XL như một lựa chọn đang bị chặn để khách tự sửa. Trong cả hai cách, không được âm thầm đưa một biến thể khác vào dòng giỏ.

### 3.2. Kiểm tra khi thêm giỏ không thay cho kiểm tra khi nhận đơn

Giỏ có thể là tập dự định mua và tồn tại lâu hơn hiệu lực của dữ liệu đang hiển thị. Theo chính sách của bài này, thêm giỏ chưa giữ hàng và chưa bảo đảm được mua. Điều kiện nhận bán, số lượng, giá và quyền ưu đãi phải được xác minh lại trước khi khách xác nhận bộ điều kiện cuối và trước khi hệ thống chấp nhận cam kết.

Nếu một tổ hợp chưa mở được lưu trong danh sách yêu thích hoặc giỏ dự kiến, phải nói rõ đó không phải phần hàng đã dành cho khách. Một bộ đếm ngày mở bán cũng không thay cho kết quả kiểm tra có thẩm quyền của hệ thống khi nhận yêu cầu.

Không cần từ chối mọi đơn chỉ vì danh mục có phiên bản mới. Ví dụ đổi mô tả của một sản phẩm khác không làm cam kết áo này mất hiệu lực. Cần đối chiếu **những điều kiện liên quan đến dòng đang chốt**. Nếu thay đổi làm khác mặt hàng, giá, ưu đãi, phạm vi nhận bán hoặc lượng đáp ứng, phải xử lý theo quy tắc của thay đổi đó.

### 3.3. Luồng quyết định tham khảo

```mermaid
flowchart TD
    A["Nhận lựa chọn và mã yêu cầu của khách"] --> B{"Là gửi lại cùng yêu cầu đã tiếp nhận?"}
    B -->|Có| C["Trả kết quả hoặc tiến độ của giao dịch gốc"]
    B -->|Không| D["Đối chiếu đầy đủ thuộc tính, mặt hàng và chào bán"]
    D --> E{"Có đúng tổ hợp hợp lệ?"}
    E -->|Không| F["Chặn dòng và yêu cầu khách sửa lựa chọn"]
    E -->|Có| G{"Đang được nhận bán trong phạm vi xét?"}
    G -->|Không| H["Giải thích trạng thái và không tạo cam kết mới"]
    G -->|Có| I["Tính lại tiền, ưu đãi và kiểm tra lượng"]
    I --> J{"Khách chấp nhận và giữ đủ theo chính sách?"}
    J -->|Không| K["Trả kết quả chưa chốt và xử lý giữ tạm"]
    J -->|Có| L["Ghi cam kết dòng cùng giá và phân bổ đã chốt"]
    L --> M["Theo dõi tiền và đáp ứng theo giao dịch gốc"]
```

Nhánh gửi lại ở đầu sơ đồ giả định hệ thống đã xác minh đúng khách, đúng phạm vi mã và cùng nội dung yêu cầu. Cùng mã nhưng đổi cỡ hoặc đổi số lượng không được đi vào nhánh trả kết quả cũ như thể hai nội dung giống nhau. Phải phát hiện xung đột và yêu cầu một ý định mới hợp lệ.

### 3.4. Bảng quyết định chấp nhận một yêu cầu mới

| Tổ hợp và hiệu lực | Điều kiện lượng | Kết quả với yêu cầu mới | Tác động tiền và ưu đãi |
|---|---|---|---|
| Chưa chọn đủ thuộc tính | Chưa xét | Yêu cầu hoàn tất lựa chọn | Không coi tổng ước tính là giá đã chấp nhận |
| Không tồn tại tổ hợp | Dù nguồn sản phẩm cha còn hàng | Chặn dòng | Không giữ SKU khác, không tiêu thụ lượt mã cho một đơn bị chặn |
| Có tổ hợp, chưa mở bán | Dù kho có hàng | Chưa nhận mua | Không tự chuyển thành đặt trước hoặc khởi tạo thu theo luồng đã bị chặn |
| Đang nhận bán | Lượng khả dụng không đủ | Chặn hoặc đề xuất sửa theo chính sách | Tính lại mọi điều kiện bị ảnh hưởng và cần khách xác nhận |
| Đang nhận bán | Lượng đủ và khách chấp nhận | Có thể chấp nhận khi các điều kiện được bảo vệ | Chốt dòng, giữ đúng tài nguyên, ghi giá và phân bổ ưu đãi |
| Bị dừng trước điểm chấp nhận | Trước đó đã có giữ tạm | Không tự nâng giữ tạm thành đơn thành công | Nhả giữ theo thiết kế; theo dõi tiền nếu thực tế đã phát sinh |

“Tác động không được có” cần được kiểm chứng cả khi xử lý lỗi giữa chừng. Không đủ nếu màn hình chỉ báo từ chối nhưng một lượt mã đã bị sử dụng hoặc một chiếc hàng vẫn bị giữ vô thời hạn.

## 4. Thay đổi trạng thái và xử lý đồng thời

### 4.1. Chọn rõ thời điểm hiệu lực

Đối với một tổ hợp chưa mở, cần xác định thời điểm bắt đầu nhận đơn và cách xác định mốc đó. Nếu công khai giờ mở, nội dung trên các kênh phải diễn đạt cùng ý nghĩa. Đồng hồ trên thiết bị khách hoặc thời điểm khách nhấn nút không tự là căn cứ để vượt điều kiện của hệ thống nhận đơn.

Bài này dùng quy tắc giả định: một yêu cầu mới chỉ được chấp nhận khi mặt hàng đang nhận bán tại điểm chấp nhận. Mặt hàng được mở sau đó không biến một yêu cầu đã bị từ chối trước mốc thành đơn thành công. Khách có thể gửi yêu cầu mới sau khi được biết điều kiện mới; hệ thống không tự đặt hộ chỉ vì khách từng chọn mặt hàng đó.

### 4.2. Đã giữ tạm trước lúc đóng bán thì sao?

Đây là chính sách phải được chốt, không có một đáp án mặc định cho mọi cửa hàng. Hai lựa chọn thường cần so sánh trong thiết kế:

- Cho hoàn tất trong thời hạn giữ đã được xác nhận, kể cả sau khi ngừng nhận yêu cầu mới.
- Yêu cầu còn hiệu lực bán tại điểm chấp nhận cuối; giữ tạm không đủ để vượt mốc đóng.

Không được trộn hai cách giữa giao diện và xử lý đơn. Trong ví dụ của bài, chọn **cách thứ hai**: nếu hiệu lực bán kết thúc trước điểm chấp nhận thì không nhận đơn mới; phần giữ tạm phải được giải phóng đúng một lần. Sau điểm chấp nhận, ngừng bán thông thường không tự làm mất cam kết đã có. Tình huống bắt buộc ngừng đáp ứng vì vấn đề riêng phải có quy trình ngoại lệ được phê duyệt, không suy ra từ nhãn bán hiện tại.

### 4.3. Chiếc cuối và thay đổi hiệu lực là hai rủi ro khác nhau

Hai khách có thể cùng nhìn thấy một Xanh–L đang bán và còn một chiếc. Cả hai vượt kiểm tra trang không có nghĩa cả hai được giữ. Kết quả hợp lệ phải bảo vệ cùng lúc:

- Đúng tổ hợp và phạm vi đang được nhận tại điểm chấp nhận.
- Tổng lượng giữ hoặc cam kết hợp lệ không vượt lượng được phép phân bổ.
- Cùng một ý định gửi lại không tiêu thụ thêm lượng hoặc thêm lượt ưu đãi.

Nếu một yêu cầu thắng chiếc cuối rồi nhánh xử lý thất bại trước khi nhận đơn, việc nhả hàng cần có căn cứ và có thể phục hồi. Không cộng lại hai lần vì nhận hai thông báo lỗi. Khi mặt hàng đang đóng bán, việc nhả một chiếc về kho cũng không tự mở lại nhận đơn.

### 4.4. Đơn cũ, yêu cầu cũ và ý định mới không đi chung một nhánh

| Đối tượng đang xử lý | Danh mục hiện tại đã đóng bán | Hành vi cần phân biệt |
|---|---|---|
| Yêu cầu mua hoàn toàn mới | Có tác động trực tiếp tới điều kiện mới | Kiểm tra và chặn nhận mới theo chính sách |
| Gửi lại cùng yêu cầu từng bị từ chối | Không tự đổi kết quả cũ | Trả lại kết quả của yêu cầu đó; mua lại cần ý định mới |
| Gửi lại cùng yêu cầu đã chấp nhận | Không xóa kết quả thành công đã có | Trả đơn gốc hoặc tiến độ, không tạo thêm đơn |
| Thông báo thu tiền cho giao dịch đã chấp nhận | Không dùng trạng thái mới để phủ nhận khoản tiền thực tế | Đối chiếu giao dịch gốc và tiếp tục nghĩa vụ |
| Kết quả thu tiền của yêu cầu chưa được chấp nhận | Có sự cố cần xử lý, không phải bằng chứng mở bán | Xác minh khoản thu và thực hiện phương án tiền của nhánh không đáp ứng |
| Trả hàng của đơn đã giao | Căn cứ là đơn và chính sách đã chốt | Xét đúng lượng và tiền của dòng cũ, không chặn chỉ vì SKU ngừng bán |

Không được dùng việc “tạo lại yêu cầu mới cho dễ” để giải quyết kết quả tiền chưa rõ. Đó có thể là cách tạo thêm khoản thu trong lúc khoản cũ đã thành công nhưng phản hồi chưa đến.

## 5. Ví dụ hoàn chỉnh: một tổ hợp bị chặn, một giỏ được chấp nhận

Các số tiền, mã và chính sách dưới đây là dữ liệu giả định phục vụ học tập. Các nhánh ngoại lệ độc lập, không cộng dồn vào số liệu của luồng chính.

### 5.1. Bộ mặt hàng và quy tắc của cửa hàng Mây

Sản phẩm P-AO có hai thuộc tính màu và cỡ. Phạm vi xét là cửa hàng trực tuyến trong cùng thị trường; mọi giá dưới đây đã là giá dùng để tính ví dụ, không phát sinh thuế hoặc phí khác ngoài phí giao được nêu.

| Tổ hợp | Mã mặt hàng | Hiệu lực nhận đơn mới | Giá một chiếc | Lượng khả dụng ban đầu |
|---|---|---|---:|---:|
| Xanh–M | XM | Đang nhận bán | 300.000 | 4 |
| Xanh–L | XL | Đang nhận bán | 360.000 | 1 |
| Xanh–XL | XXL | Chưa mở bán | Chưa chốt trong ví dụ | 2 |
| Đỏ–M | DM | Chưa mở bán | Chưa chốt trong ví dụ | 3 |
| Đỏ–L | DL | Đang nhận bán nhưng không còn khả dụng | 350.000 | 0 |
| Đỏ–XL | Không có | Không tồn tại tổ hợp | Không áp dụng | Không áp dụng |

Mã XL trong bảng là mã giả định của Xanh–L, không phải tên cỡ XL. Bộ bàn giao phải giữ cả mã và thuộc tính để người đọc không nhầm hai ý nghĩa này.

Chính sách giả định:

- Thêm giỏ chưa giữ hàng; chỉ nhận toàn giỏ khi mọi dòng có thể chấp nhận.
- XM được giảm riêng 10%; XL được giảm riêng 5%.
- Mã đơn G10 giảm thêm 10% tiền hàng sau giảm riêng nếu tổng tiền hàng sau giảm riêng từ 800.000 đồng. Cả hai dòng đều đủ điều kiện; không có mức trần.
- Giảm toàn đơn được phân bổ theo đúng giá trị sau giảm riêng. Dữ kiện ca này không tạo phần lẻ đồng.
- Phí giao toàn giỏ là 30.000 đồng, không nằm trong cơ sở giảm.
- Khi chấp nhận trả một phần, không tính lại ưu đãi của hàng giữ lại, không hoàn phí giao trong nhánh này.
- Chưa mở bán không phải đặt trước; thời điểm danh mục thay đổi không tự đổi đơn đã chấp nhận.

### 5.2. Yêu cầu bị chặn trước khi có cam kết

Khách An chọn Đỏ–XL. Hệ thống xác định không có tổ hợp tương ứng; không tạo dòng mua cho DM hoặc DL để thay thế. Khách được yêu cầu chọn lại. Không giữ hàng, không phát sinh đơn, khoản thu hay tiêu thụ lượt G10 chỉ vì khách bấm thêm.

An chuyển sang Đỏ–M. DM có ba chiếc nhưng chưa mở bán. Kết quả đúng là chưa nhận mua, không phải “còn ba chiếc nên chấp nhận”. Khách không nhận một giá chốt cho DM trong ví dụ này. Nếu muốn thông báo khi mở bán thì đó là nhu cầu riêng, không có nghĩa hệ thống đã tạo một đơn đặt trước.

Sau đó An chủ động chọn lại giỏ: **2 XM và 1 XL**. Đây là giỏ mới cần kiểm tra điều kiện đầy đủ, không phải kết quả thay thế ngầm của yêu cầu DM.

### 5.3. Bản tính khách chấp nhận

| Thành phần | XM: 2 chiếc | XL: 1 chiếc | Tổng |
|---|---:|---:|---:|
| Tiền trước giảm | 600.000 | 360.000 | 960.000 |
| Giảm riêng | 60.000 | 18.000 | 78.000 |
| Sau giảm riêng | 540.000 | 342.000 | 882.000 |
| G10 phân bổ | 54.000 | 34.200 | 88.200 |
| Tiền hàng thực trả | 486.000 | 307.800 | 793.800 |

Tổng sau giảm riêng 882.000 đồng đạt ngưỡng 800.000 đồng. G10 giảm 88.200 đồng. Cộng phí giao 30.000 đồng, tổng khách chấp nhận trả là **823.800 đồng**.

Mỗi XM có tiền hàng thực trả **243.000 đồng**, gồm giá 300.000 trừ giảm riêng 30.000 và giảm G10 phân bổ 27.000. Phần tiền của XL là 307.800 đồng. Không được dùng giá niêm yết để tính hoàn sau này.

### 5.4. Nhật ký đầu-cuối và sản phẩm bàn giao

| Mốc | Kết quả nghiệp vụ cần có | Hàng | Tiền và quyền lợi |
|---|---|---|---|
| An xác nhận giỏ mới | Đúng XM × 2, XL × 1 và bản tính đã nêu | Chưa coi việc xem tổng là giữ hàng | An chấp nhận 823.800 đồng và điều kiện ca này |
| Tiếp nhận R-101 | Mã gắn đúng khách và nội dung giỏ | Kiểm tra hiệu lực cùng khả năng phân bổ | Chưa tự kết luận đã thu |
| Chấp nhận O-101 | Hai mặt hàng đang được nhận; giữ thành công đúng nguồn | XM giữ 2, XL giữ 1; lượng khả dụng mới còn XM 2, XL 0 | Ghi bản phân bổ tiền; G10 không bị sử dụng lặp |
| Gửi lại R-101 cùng nội dung | Trả O-101 hoặc tiến độ của nó | Không giữ XM thêm 2 hoặc XL thêm 1 | Không tạo khoản thu thứ hai |
| Thu tiền có xác nhận | Liên kết đúng giao dịch thu với O-101 | Không suy ra đã giao từ việc thu tiền | Đã thu 823.800 đồng |
| XL ngừng nhận bán mới | Cập nhật phạm vi cho yêu cầu mới | Không tự nhả lượng đã cam kết cho O-101 | Không đổi giá và không tự hủy O-101 |
| Cửa hàng giao đủ | Giao 2 XM và 1 XL theo cam kết | Ghi lượng thực giao, kết thúc giữ tương ứng | Không chốt hậu mãi bằng trạng thái danh mục hiện tại |
| An trả 1 XM, đã được chấp nhận | Phạm vi là 1/2 chiếc XM của O-101 | Kiểm nhận riêng, không tăng khả dụng trước điều kiện nhập lại | Quyền hoàn tiền hàng 243.000 đồng |
| Khởi tạo hoàn | Một nghĩa vụ hoàn có mã xác định | Lượng trả đang xử lý không được nhận thêm lần hai | Đang hoàn 243.000, chưa nói khách đã nhận tiền |
| Hoàn thành có bằng chứng | Đối chiếu đúng nghĩa vụ và kết quả | Lịch sử mua/giao/đã trả được giữ | Đã hoàn 243.000, khách còn thực chi 580.800 đồng |

Kiểm tra cuối luồng:

- Tiền khách thực chi: `823.800 − 243.000 = 580.800 đồng`.
- Phần khách còn giữ: một XM 243.000 + một XL 307.800 + phí giao 30.000 = **580.800 đồng**.
- Lượng XM đã đặt và giao là hai; đã trả một. Không sửa số lượng đặt gốc xuống một để che lịch sử.
- XL đang đóng bán nhưng khách vẫn giữ quyền theo giao dịch cũ. Nếu yêu cầu trả XL phát sinh sau đó, phải xét chính sách và phần tiền còn được hoàn; không kết luận “SKU không bán nên không xử lý hậu mãi”.

### 5.5. Vì sao chọn cách phân tích này?

1. **Phân biệt cấu trúc với hiệu lực:** Đỏ–XL không có mặt hàng; Đỏ–M có mặt hàng nhưng chưa nhận bán. Cùng bị chặn mua nhưng lý do và cách khách sửa khác nhau.
2. **Chốt theo đúng mặt hàng:** hai XM và một XL không thể đổi thành ba chiếc áo bất kỳ. Khả năng đáp ứng, ưu đãi và giá gắn với từng dòng đã được xác nhận.
3. **Bảo vệ chiếc cuối tại điểm cam kết:** kết quả xem trang không phân bổ XL. Chỉ một yêu cầu được giữ chiếc đó trong cùng thời điểm theo chính sách không bán vượt.
4. **Giữ căn cứ tiền khi danh mục đổi:** đóng bán XL không xóa phân bổ của O-101; hoàn XM theo 243.000 đồng, không theo giá mới hoặc theo tổng tiền chia đều ba chiếc.
5. **Tách chấp nhận khỏi tiền và giao:** có đơn, thu tiền, giao đủ và hoàn thành hoàn là những bằng chứng khác nhau; sự thay đổi của danh mục không thay thế cho chúng.

### 5.6. Các nhánh ngoại lệ độc lập

**Nhánh A — Người khác lấy chiếc XL cuối trước điểm chấp nhận.** Nếu XL không còn đủ khả dụng, chính sách toàn giỏ khiến R-101 chưa thể chấp nhận thành công. Không giữ hai XM vô thời hạn hoặc thu 823.800 như luồng thành công. Nếu An muốn bỏ XL, phải tạo bản tính mới: hai XM sau giảm riêng là 540.000 đồng, không đạt ngưỡng G10; cộng phí giao là **570.000 đồng**. Khách phải xác nhận 570.000, không giữ nguyên giảm G10 của giỏ cũ.

**Nhánh B — DM mở bán sau lần bị từ chối.** Việc mở DM không tự chạy lại yêu cầu cũ để tạo đơn. Gửi lại cùng mã của yêu cầu đã từ chối trả lại kết quả gốc. Khách chủ động mua theo yêu cầu mới thì kiểm tra giá, ưu đãi, lượng và hiệu lực hiện tại; không dùng giá “chưa chốt” của ca trước.

**Nhánh C — XL bị dừng trước điểm chấp nhận nhưng sau giữ tạm.** Theo chính sách ví dụ, giữ tạm không cho vượt mốc hiệu lực bán. Không chấp nhận đơn mới; nhả lượng tương ứng đúng một lần. Nếu một khoản tiền thực tế đã được thu do luồng lỗi hoặc kết quả về muộn, phải ghi nhận và xử lý nghĩa vụ tiền theo giao dịch gốc, không xóa bằng nhãn “không hợp lệ”.

**Nhánh D — Dùng lại R-101 nhưng đổi cỡ.** Nếu An gửi R-101 với nội dung thay XL bằng DM, đó là xung đột nội dung, không phải lần gửi lại O-101. Không sửa dòng đã chấp nhận hoặc trả O-101 như thể đã chứa DM. Thay đổi ý định phải đi qua yêu cầu mới hoặc luồng sửa đơn được phép.

## 6. Tiêu chí nghiệm thu theo rủi ro

Các tiêu chí áp dụng theo chính sách giả định của bài. Khi triển khai khác, phải thay điều kiện rõ ràng chứ không dùng cùng tiêu chí cho hai chính sách mâu thuẫn.

### AC1 — Không sinh mặt hàng từ tích thuộc tính

**Given** sản phẩm có màu Đỏ và cỡ XL trong các danh sách chung nhưng ma trận không có Đỏ–XL, **When** khách chọn đúng cặp đó và gửi yêu cầu, **Then** không có dòng mua thành công, giữ hàng hay khoản thu cho tổ hợp; hệ thống không tự thay bằng Đỏ–L hoặc Xanh–XL.

### AC2 — Có hàng nhưng chưa mở vẫn chưa nhận mua

**Given** DM tồn tại, có ba chiếc khả dụng nhưng đang chưa mở bán, **When** yêu cầu mua DM được xử lý trước hiệu lực mở, **Then** kết quả chưa nhận bán; không tự tạo đặt trước, đơn thành công hoặc tiêu thụ lượt ưu đãi cho giao dịch bị chặn.

### AC3 — Chọn đủ nhưng thiếu lượng không bị gán sai lỗi

**Given** Xanh–L hợp lệ và đang nhận bán, chỉ có một chiếc khả dụng, **When** khách yêu cầu hai chiếc, **Then** thông tin phân biệt thiếu lượng với tổ hợp không tồn tại; không giảm xuống một rồi thu tiền mà chưa được khách chấp nhận.

### AC4 — Chiếc cuối chỉ được cam kết một lần

**Given** XL đang nhận và còn một chiếc, hai khách độc lập cùng yêu cầu một chiếc, **When** xử lý chấp nhận theo chính sách không bán vượt, **Then** chỉ một yêu cầu có thể được giữ hoặc cam kết chiếc đó; yêu cầu còn lại nhận kết quả thiếu lượng. Thứ tự khách được nêu trong tình huống không chứng minh ai thắng.

### AC5 — Danh mục thay đổi trước chốt phải xét đúng phạm vi

**Given** giỏ đã tính G10 gồm XM và XL, XL không còn được nhận trước điểm chấp nhận, **When** khách chọn bỏ XL để tiếp tục, **Then** hệ thống tính lại hai XM thành 570.000 đồng gồm phí giao, yêu cầu xác nhận điều kiện mới, không âm thầm thu giá cũ hoặc giữ ưu đãi không còn đạt ngưỡng.

### AC6 — Đóng bán không xóa kết quả yêu cầu đã chấp nhận

**Given** R-101 đã tạo O-101 hợp lệ rồi XL đóng bán mới, **When** An gửi lại cùng R-101 và nội dung không đổi, **Then** nhận giao dịch gốc hoặc tiến độ; không bị xử lý như mua mới, không tạo thêm đơn, giữ thêm hàng hoặc thu lại tiền.

### AC7 — Cùng mã, khác biến thể là xung đột

**Given** R-101 thuộc giỏ hai XM và một XL, **When** dùng cùng mã nhưng đổi XL thành DM, **Then** phát hiện nội dung khác; không ghi đè cam kết cũ và không xem đó là một lần lặp hợp lệ.

### AC8 — Quyền hoàn theo dòng cũ dù tổ hợp hiện tại đổi

**Given** O-101 đã thu đủ và giao đủ, chính sách trả một phần được áp dụng, **When** trả một XM được chấp nhận và hoàn có xác nhận, **Then** hoàn 243.000 đồng, thực chi còn 580.800 đồng; không tính theo giá hiện tại và không hoàn phí giao của ca này. Gửi lại cùng nghĩa vụ hoàn không tạo khoản hoàn thứ hai.

### AC9 — Kết quả tiền đến muộn không biến thành mở bán ngầm

**Given** yêu cầu mới chưa được chấp nhận vì tổ hợp không còn hiệu lực nhưng có thông báo đã thu tiền cần đối chiếu, **When** thông báo được tiếp nhận, **Then** xác minh giao dịch gốc, theo dõi nghĩa vụ tiền và phương án không đáp ứng; không tự mở lại tổ hợp hoặc xác nhận giao hàng chỉ để làm trạng thái khớp nhau.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Ghép mọi màu với mọi cỡ để tạo lựa chọn mua | Khách mua một tổ hợp chưa từng được cung cấp | Dùng tập tổ hợp hợp lệ; kiểm tra đầy đủ mọi thuộc tính tạo biến thể |
| Thấy SKU và tồn dương nên cho chốt | Bán sớm mặt hàng chưa được mở hoặc bán sai kênh | Kiểm tra hiệu lực nhận bán riêng với sự tồn tại và lượng |
| Đổi tổ hợp không hợp lệ sang lựa chọn gần nhất | Giao sai cỡ, sai màu hoặc sai nhà bán dù tổng tiền trông hợp lý | Đề xuất rõ lựa chọn thay thế, chỉ đổi khi khách xác nhận |
| Dùng một nhãn hết hàng cho mọi lý do chặn | Khách được hứa chờ hàng dù tổ hợp không có; kiểm thử không phân biệt lỗi | Chuẩn hóa ý nghĩa lý do, hành động tiếp theo và điều chưa được cam kết |
| Chỉ kiểm tra lúc thêm giỏ | Giỏ cũ vượt mốc đóng bán hoặc dùng giá/ưu đãi hết hiệu lực | Kiểm tra điều kiện liên quan tại điểm chấp nhận; xử lý bản tính thay đổi |
| Đóng bán là hủy mọi đơn và nhả mọi giữ | Mất cam kết đã nhận, có thể bán lượng của đơn cũ cho khách mới | Tách chặn mới khỏi tác động lên giữ tạm, đơn được nhận và hậu mãi |
| Xóa dòng bị chặn nhưng giữ nguyên mã giảm toàn đơn | Tổng tiền không còn đáp ứng ngưỡng mà vẫn hưởng giảm | Tính lại toàn bộ phạm vi bị ảnh hưởng và xin khách xác nhận |
| Yêu cầu đã từ chối được tự chạy lại khi tổ hợp mở | Phát sinh mua ngoài ý định hiện tại; dễ thu tiền hoặc tạo đơn không mong muốn | Giữ kết quả gốc; một lần mua mới phải có nhận diện và xác nhận mới |
| Hoàn dựa vào danh mục hiện tại thay vì bản chốt | Hoàn thiếu, hoàn vượt hoặc chặn quyền hợp lệ vì SKU ngừng bán | Truy dòng, phần lượng, phân bổ ưu đãi và lịch sử hoàn của đơn gốc |

## Bài thực hành

### Bài 1 — Phân loại đúng lý do chặn

Sản phẩm bình có hai màu Trắng, Đen và ba dung tích 350, 500, 750 ml. Cửa hàng cung cấp: Trắng–350 đang bán còn bốn; Trắng–500 đã tạo nhưng chưa mở còn hai; Đen–500 đang bán nhưng khả dụng bằng không. Các tổ hợp khác không tồn tại. Thêm giỏ không giữ hàng; không có luồng đặt trước được chấp thuận.

Với bốn yêu cầu độc lập: Trắng–750 một chiếc; Trắng–500 một chiếc; Đen–500 một chiếc; Trắng–350 năm chiếc, hãy lập bảng gồm lý do, điều có thể thông báo, tác động không được phát sinh và thông tin khách cần sửa. Không tự gán một ngày có hàng.

### Bài 2 — Loại một dòng có thể làm mất quyền ưu đãi

Giỏ dự kiến gồm A × 2 với giá 200.000 đồng/chiếc và B × 1 với giá 300.000 đồng/chiếc. Không có giảm riêng. Mã G giảm 10% toàn bộ tiền hàng khi tiền hàng từ 600.000 đồng, phân bổ theo giá trị dòng; phí giao 20.000 đồng, không giảm. Giỏ chưa được chấp nhận và B được phát hiện chưa mở bán.

1. Tính tổng dự kiến nếu cả hai dòng đủ điều kiện bán.
2. Nếu khách chủ động bỏ B, tính tổng mới; viết điều phải xác nhận trước khi nhận đơn.
3. Xét **nhánh độc lập**: giả sử A và B đã được chấp nhận hợp lệ khi đều đang mở, đã thu và giao đủ; sau đó B đóng bán. Chính sách trả không tính lại ưu đãi của hàng giữ lại, không hoàn phí giao. Tính hoàn một A, thu ròng sau hoàn và giải thích vì sao không áp bản tính chỉ có A của câu 2.

### Bài 3 — Tách giữ tạm, đóng bán và yêu cầu gửi lại

Mặt hàng V đang mở và còn một chiếc. Chính sách quy định phải còn hiệu lực bán tại điểm chấp nhận cuối; giữ tạm chưa phải đơn thành công. R-A giữ tạm V, chưa được chấp nhận. Sau đó V đóng bán. Sự kiện nhả giữ tạm được gửi hai lần. R-A nhận kết quả không được nhận bán. V được mở lại ở một lượt sau; khách gửi lại cùng R-A và cùng nội dung.

Hãy viết kết quả của từng mốc, bất biến về lượng khả dụng sau hai lần nhả, và cách xử lý lần gửi lại khi đã mở lại. Thêm một tình huống độc lập: nếu R-B đã được chấp nhận **trước** lúc đóng bán, lần gửi lại R-B cần khác R-A ở đâu? Không tự giả định đã thu tiền trong bất kỳ nhánh nào; nêu cách xử lý nếu sau đó có bằng chứng thu của một yêu cầu không được chấp nhận.

### Bài 4 — Bàn giao khi biến thể mở lại nhưng khoản hoàn còn chờ

Cửa hàng có BM5 (bình mờ 500 ml) là tổ hợp hợp lệ, BM7 (bình mờ 750 ml) không tồn tại và BG5 (bình bóng 500 ml) tồn tại nhưng chưa mở bán lúc tiếp nhận yêu cầu R-CU. R-CU bị từ chối, không giữ hàng và không thu tiền. Gửi lại cùng mã và nội dung yêu cầu luôn trả kết quả gốc; mua mới cần một yêu cầu mới.

Trước đó, đơn O-8 đã được chấp nhận, thu đủ và giao hai BM5, mỗi chiếc giá 240.000 đồng. Giảm riêng 10% cho BM5; mã đơn giảm tiếp 10% tiền hàng sau giảm riêng khi phần tiền đó từ 400.000 đồng. Cả hai chiếc đều đủ điều kiện, phân bổ đều, không có trần. Phí giao 20.000 đồng không giảm. Trả một phần không tính lại ưu đãi của hàng giữ lại và không hoàn phí giao. Hai đơn vị đã giao được theo dõi riêng là U1, U2; định danh này dùng cho ca kiểm thử, không bắt buộc mọi hệ thống phải quản lý số sê-ri.

Sau khi giao, BM5 tạm đóng nhận đơn mới. Yêu cầu R-TRA cho U1 đã được chấp nhận và khoản hoàn đúng tiền thực trả của U1 đang xử lý, chưa có bằng chứng hoàn thành; U2 chưa được yêu cầu trả. Sau đó BM5 mở lại với giá niêm yết mới 260.000 đồng; BG5 cũng mở và còn hai chiếc khả dụng. Khách gửi lại R-CU không đổi, chọn BM7 qua một liên kết cũ, và gửi R-KHAC để trả lại **chính U1** đã thuộc R-TRA. Tồn kho cho mua mới và việc nhập lại hàng trả được quản lý riêng; mở bán không tự xác nhận đã nhận lại U1.

Hãy bàn giao: (a) bảng kết quả cho ba yêu cầu vừa nhận, chỉ rõ có được tạo cam kết mới không; (b) tổng đã thu, đã hoàn thành hoàn, đang hoàn và thu ròng tại thời điểm quan sát, cùng số thu ròng sau khi R-TRA hoàn thành; (c) ba tiêu chí Given–When–Then bảo vệ trạng thái biến thể, căn cứ tiền và phần lượng. Không cộng ba yêu cầu độc lập thành một đơn mới; không coi mở lại là bằng chứng hoàn tiền hoặc nhập lại tồn.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1.**

| Yêu cầu | Lý do | Hướng thông báo và sửa | Không được phát sinh |
|---|---|---|---|
| Trắng–750 × 1 | Không tồn tại tổ hợp | Cho biết dung tích này không được cung cấp với màu đã chọn; khách chọn lại | Không giữ Trắng–350 hoặc thay dung tích ngầm |
| Trắng–500 × 1 | Có mặt hàng nhưng chưa mở | Cho biết chưa nhận mua trong phạm vi hiện tại; chưa hứa ngày mở nếu không có dữ kiện | Không coi hai chiếc trong kho là cam kết và không tự đặt trước |
| Đen–500 × 1 | Đang bán nhưng không còn khả dụng | Nêu chưa đáp ứng được lượng mới; khách có thể đổi lựa chọn theo ý muốn | Không đổi thành Trắng–500 và không tự cho đặt trước |
| Trắng–350 × 5 | Tổ hợp đúng, lượng vượt bốn khả dụng | Yêu cầu sửa lượng hoặc chọn phương án khác có xác nhận; bốn cũng chưa được bảo đảm chỉ từ trang xem | Không tự nhận bốn, thu tiền hoặc giữ năm |

Cả bốn nhánh chưa tạo một đơn thành công thì không được có khoản thu hay lượt mã bị tiêu thụ như một đơn thành công chỉ vì kiểm tra thất bại. Nếu có giữ tạm trong kiến trúc thực tế, cần quan sát cả việc nhả đúng phạm vi.

**Bài 2.** Tiền hàng dự kiến 700.000 đồng; G giảm 70.000 đồng gồm A 40.000, B 30.000. Tiền hàng còn 630.000; cộng phí 20.000, tổng dự kiến **650.000 đồng**. Khi bỏ B trước chấp nhận, chỉ còn A 400.000, không đạt ngưỡng 600.000; tổng mới **420.000 đồng**. Phải nói rõ mã không còn áp dụng, xác nhận lại lượng và 420.000; chưa xác nhận thì không chốt theo ý khách.

Ở nhánh độc lập đã chốt giỏ đầy đủ hợp lệ, A được phân bổ giảm 40.000 cho hai chiếc nên mỗi A thực trả **180.000 đồng**. Hoàn một A là 180.000; thu ròng **470.000 đồng** = một A 180.000 + B 270.000 + phí 20.000. Không áp 420.000 của nhánh giỏ mới vì đó là một bối cảnh khác: nhánh hậu mãi phải giữ điều kiện đã chấp nhận và chính sách không tính lại ưu đãi.

**Bài 3.** Giữ tạm R-A chưa tạo cam kết bán. Khi V đóng trước điểm chấp nhận, R-A bị chặn theo chính sách; lượng tạm giữ cần nhả một lần. Nếu trước giữ có một chiếc khả dụng, giữ làm lượng dành cho yêu cầu mới về không; sau hai thông báo nhả cho cùng phân bổ chỉ trở lại một, không thành hai. Dù kho có một chiếc, trong thời gian đóng V vẫn không được nhận mua mới.

Khi V mở lại, gửi lại cùng R-A trả kết quả từ chối gốc; không âm thầm tạo đơn. Khách muốn mua theo đợt hiện tại cần yêu cầu mới và được kiểm tra lại. R-B đã được chấp nhận trước đóng thì gửi lại trả đơn/tiến độ của R-B, không bị đánh thành mua mới và không giữ thêm chiếc. Chưa có bằng chứng tiền thì không nói đã thu hoặc đã hoàn. Nếu khoản thu cho yêu cầu không được chấp nhận thực sự xuất hiện, phải đối chiếu giao dịch gốc, ghi nghĩa vụ xử lý tiền và theo dõi đến kết quả; không tạo cam kết giao V chỉ để hợp thức hóa khoản thu.

**Bài 4.** Bảng kết quả theo đúng phạm vi:

| Yêu cầu | Kết quả và việc còn phải làm | Cam kết mới và tác động bị cấm |
|---|---|---|
| Gửi lại R-CU cho BG5 | Trả kết quả từ chối gốc dù BG5 nay đã mở; khách muốn mua phải chủ động gửi yêu cầu mới | Không tự nhận đơn, giữ hai chiếc hoặc thu tiền theo ý định cũ |
| Chọn BM7 qua liên kết cũ | Không có tổ hợp hợp lệ; yêu cầu khách chọn lại và giải thích đúng lý do | Không tạo BM7 hoặc thay bằng BM5/BG5 chỉ vì hai mã kia có thể bán |
| R-KHAC trả U1 | Phát hiện phần lượng U1 đã dành cho R-TRA đang xử lý; nối hoặc phản hồi trạng thái yêu cầu hiện có theo thiết kế | Không tạo nghĩa vụ hoàn thứ hai cho U1; không chặn sai quyền xét trả U2 nếu có yêu cầu hợp lệ sau này |

Tiền hàng trước giảm `2 × 240.000 = 480.000 đồng`; giảm riêng 48.000, còn 432.000 nên đạt ngưỡng 400.000. Mã đơn giảm 43.200, tiền hàng thực trả còn 388.800; cộng phí 20.000 thành **408.800 đồng đã thu**. Mỗi đơn vị thực trả `388.800 / 2 = 194.400 đồng`.

| Thời điểm | Đã thu | Hoàn thành hoàn | Đang hoàn | Thu ròng theo tiền đã xác nhận |
|---|---:|---:|---:|---:|
| Đang quan sát, chưa có kết quả hoàn R-TRA | 408.800 | 0 | 194.400 | 408.800 |
| Sau khi R-TRA hoàn thành có bằng chứng | 408.800 | 194.400 | 0 | 214.400 |

Không lấy giá mới 260.000 để tính hoàn O-8; **214.400 đồng** ở hàng sau bằng U2 thực trả 194.400 cộng phí giao 20.000. Trước khi có kết quả hoàn, không trình bày con số dự kiến đó như thu ròng hiện tại. Việc mở lại BM5/BG5 chỉ thay điều kiện nhận mua mới, không thay tiền hoặc lịch sử U1/U2.

Ba tiêu chí nghiệm thu có thể viết:

1. **Given** R-CU đã bị từ chối khi BG5 chưa mở, **When** khách gửi lại đúng mã và nội dung sau khi BG5 mở, **Then** nhận kết quả từ chối gốc; không tạo đơn, giữ hàng hoặc khoản thu mới. Cần yêu cầu mới để thể hiện ý định mua theo điều kiện hiện tại.
2. **Given** O-8 đã chốt tiền và R-TRA đang hoàn U1, **When** BM5 mở lại ở giá 260.000, **Then** căn cứ hoàn vẫn 194.400; chưa có xác nhận hoàn thì hiển thị đang xử lý, chưa tăng tổng hoàn thành hoặc tự nhập lại tồn.
3. **Given** U1 đã nằm trong phạm vi trả đang xử lý của R-TRA, **When** nhận R-KHAC nhắm cùng U1, **Then** không dành thêm lượng hoặc tạo thêm khoản hoàn cho U1, dù mã yêu cầu khác; U2 được giữ trạng thái riêng và chỉ xét theo điều kiện của một yêu cầu thực sự nhắm U2.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có màu Đỏ và cỡ XL trong hai danh sách tùy chọn không chứng minh có biến thể Đỏ–XL?
2. Vì sao “không tồn tại”, “chưa mở” và “đang bán nhưng thiếu lượng” không nên dùng chung một hướng dẫn “chờ có hàng”?
3. Một chiếc vừa được nhả giữ trong lúc mặt hàng đóng bán có làm mặt hàng được nhận đơn mới trở lại không? Vì sao?
4. Vì sao gửi lại một yêu cầu bị từ chối và gửi lại một yêu cầu đã chấp nhận cần tra kết quả gốc trước khi xét mua mới?
5. Khi ngừng bán một tổ hợp đã có đơn giao thành công, vì sao quyền trả một phần phải dùng bản chốt cũ thay vì giá và cấu hình hiện tại?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Danh sách giá trị chỉ mô tả từng thuộc tính, không mô tả quan hệ kết hợp.** Cần đối chiếu đầy đủ bộ thuộc tính với tập mặt hàng có thực; tích toán học có thể chứa những tổ hợp nhà sản xuất hoặc cửa hàng không cung cấp.
2. **Ba nguyên nhân dẫn tới ba cách sửa khác nhau.** Tổ hợp không tồn tại cần đổi lựa chọn; chưa mở phải theo chính sách hiệu lực; thiếu lượng phải giảm lượng hoặc chọn phương án đáp ứng được phép. Hứa chờ chung làm khách hiểu sai rằng mọi tổ hợp chắc chắn sẽ được bán hoặc nhận đặt trước.
3. **Không.** Nhả giữ thay đổi lượng có thể phân bổ, còn đóng bán là điều kiện nhận đơn riêng. Nếu chỉ dùng tồn dương để mở giao dịch, việc khôi phục một phân bổ sẽ vô tình vượt quyết định dừng bán.
4. **Vì lần gửi lại không biểu đạt một ý định mua mới.** Yêu cầu bị từ chối giữ kết quả từ chối dù danh mục đã mở; yêu cầu đã chấp nhận nối về đơn/tiến độ cũ dù danh mục đã đóng. Nếu bỏ qua quan hệ đó, hệ thống có thể tạo cam kết, giữ hàng hoặc thu tiền lặp.
5. **Bản chốt là căn cứ quyền lợi của giao dịch đã phát sinh.** Giá mới hoặc tổ hợp hiện tại không chứng minh khách đã trả bao nhiêu cho phần lượng cũ. Giữ phân bổ ưu đãi và lịch sử trả/hoàn giúp hoàn đúng phần còn được xét, không hoàn vượt hoặc mất quyền chỉ vì mặt hàng dừng bán.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt chưa chọn đủ thuộc tính với đã chọn đủ nhưng tổ hợp không tồn tại.
- [ ] Đối chiếu toàn bộ bộ lựa chọn với đúng mặt hàng, đơn vị bán và chào bán; không tự thay màu, cỡ hoặc nhà bán.
- [ ] Ghi riêng căn cứ tồn tại, hiệu lực nhận bán, điều kiện giao dịch và lượng khả dụng của dòng.
- [ ] Thông báo lý do chặn giúp khách sửa đúng; không hứa ngày mở hoặc đặt trước khi chưa có chính sách.
- [ ] Xác định điểm chấp nhận và hiệu lực liên quan, kể cả khi đã có giữ tạm trước lúc đóng.
- [ ] Giỏ thay đổi do dòng bị chặn phải tính lại giá, ngưỡng và phân bổ ưu đãi, rồi yêu cầu khách xác nhận.
- [ ] Hai khách tranh biến thể cuối không làm tổng phân bổ hợp lệ vượt lượng được phép bán.
- [ ] Nhả giữ và nhận thông báo lặp không làm tăng khả dụng hai lần hoặc tự mở bán trở lại.
- [ ] Gửi lại cùng mã/cùng nội dung trả kết quả gốc; cùng mã/khác nội dung không ghi đè cam kết.
- [ ] Đóng hoặc mở lại tổ hợp không tự hủy đơn cũ, đổi căn cứ hoàn, xác nhận thu/hoàn tiền hoặc nhập lại hàng trả.
- [ ] Kiểm tra cả lượng và tiền đang dành cho yêu cầu hậu mãi để hai mã khác nhau không hoàn trùng cùng phần hàng.

## 7. Ghi nhớ khi bàn giao quy tắc biến thể

Một lựa chọn mua hợp lệ phải đi từ bộ thuộc tính đầy đủ đến đúng mặt hàng và đúng phạm vi nhận bán. Không tồn tại, chưa mở, thiếu lượng và đang đóng đều có thể làm khách không mua được, nhưng không cùng lý do và không cùng hướng xử lý.

Bộ bàn giao cần thể hiện được ba ranh giới: trước khi khách chấp nhận điều kiện, tại điểm cam kết hàng và sau khi giao dịch đã phát sinh. Ở ranh giới đầu, thay đổi biến thể có thể làm thay đổi cả quyền ưu đãi và tổng tiền. Ở điểm cam kết, phải bảo vệ cả hiệu lực bán lẫn chiếc cuối. Sau khi đã nhận đơn, trạng thái danh mục hiện tại không được xóa lịch sử giá, tự chuyển nhà bán hoặc làm mất quyền hậu mãi.

Chất lượng đặc tả không nằm ở số lượng nhãn trạng thái. Nó nằm ở khả năng chứng minh một dòng bị chặn không làm giữ nhầm hàng, một lần gửi lại không tạo thêm cam kết, và một phần hàng trả được hoàn đúng tiền đã phân bổ ngay cả khi tổ hợp không còn được mở bán.

## Tài liệu tham khảo

1. [Shopify Help Center — Adding variants](https://help.shopify.com/en/manual/products/variants/add-variants). Tra cứu quan hệ giữa tổ hợp tùy chọn và biến thể, cùng việc quản lý giá/tồn theo từng biến thể. Dùng để đối chiếu mô hình mặt hàng, không suy rằng mọi tích thuộc tính đều được cửa hàng cung cấp.
2. [Shopify Help Center — Publishing and unpublishing product variants](https://help.shopify.com/en/manual/products/variants/publish-variants). Tra cứu hiệu lực hiển thị theo kênh/catalog và sự khác biệt giữa giữ dữ liệu biến thể với ngừng cung cấp trên một phạm vi. Cơ chế nền tảng cụ thể không thay thế chính sách điểm chấp nhận giả định trong bài.
3. [Shopify Help Center — Product status and availability](https://help.shopify.com/en/manual/products/product-status). Tra cứu trạng thái sản phẩm và khả dụng theo kênh để đặt câu hỏi đúng về điều kiện mua; không đồng nhất bị ẩn khỏi tìm kiếm, ngừng bán và thiếu lượng tồn.
