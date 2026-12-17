# Phân biệt ý định mua, giỏ hàng, phiên chốt đơn và đơn đã tạo

> Trọng tâm bài học là phân biệt điều khách đang cân nhắc, bộ điều kiện đang xác nhận và giao dịch đã được ghi nhận: thêm sản phẩm vào giỏ chưa chứng minh hàng đã được giữ hoặc tiền đã được thu. Nguyên tắc cốt lõi là tại mỗi điểm chuyển tiếp phải chỉ rõ hệ thống mới biết điều gì, đã hứa điều gì với khách và phải bảo vệ điều gì nếu yêu cầu bị gửi lại.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt tín hiệu ý định mua với giỏ hàng, phiên chốt đơn và bản ghi đơn hàng bằng dữ liệu cùng cam kết của từng đối tượng.
- Xác định thời điểm chốt giá, kiểm tra quyền dùng ưu đãi, giữ tài nguyên và xác nhận giao dịch ở cấp dòng hàng.
- Mô tả quan hệ giữa phiên bản giỏ, phiên chốt, yêu cầu đặt hàng và đơn được tạo mà không dùng một mã chung cho mọi mục đích.
- Viết tiêu chí nghiệm thu cho giỏ thay đổi, tranh mua đơn vị cuối, mất phản hồi khi đặt hàng và trả một phần đơn đã mua.

## 1. Bốn khái niệm trả lời bốn câu hỏi khác nhau

Trong bài này, “phiên chốt đơn” là một đối tượng nghiệp vụ phục vụ việc xác nhận giao dịch, không phải tên gọi khác của phiên đăng nhập hay một tab trình duyệt. Một ứng dụng có thể dùng tên checkout, checkout session hoặc hồ sơ thanh toán. Điều quan trọng là xác định nội dung và hiệu lực thực tế, không áp một tên kỹ thuật thành quy tắc chung cho mọi cửa hàng.

| Khái niệm | Câu hỏi nó trả lời | Dữ liệu điển hình | Không thể tự suy ra |
| --- | --- | --- | --- |
| Ý định mua | Khách đang quan tâm hoặc muốn mua thứ gì? | Sản phẩm vừa xem, yêu cầu “mua lại”, hành động bấm mua ngay, nhu cầu số lượng | Đã có giao dịch được chấp nhận, đã giữ hàng hay đã thanh toán |
| Giỏ hàng | Khách đang cân nhắc mua những dòng nào? | Chào bán, biến thể, lượng dự kiến, mã ưu đãi đang thử, bản tính tiền tạm | Mọi dòng vẫn có thể bán với đúng giá đó khi chốt |
| Phiên chốt đơn | Khách đang xác nhận bộ điều kiện giao dịch nào, trong phạm vi hiệu lực nào? | Phiên bản giỏ, người mua, địa chỉ/điểm nhận, lựa chọn giao, bảng tính tiền, điều kiện ưu đãi, thời hạn | Đã tạo đơn, đã thu tiền hoặc mọi tài nguyên đều đã được giữ |
| Đơn đã tạo | Hệ thống đã ghi nhận bản giao dịch nào để theo dõi và xử lý tiếp? | Mã đơn, dòng đã chốt, chính sách liên quan, trạng thái tiếp nhận, tiền và đáp ứng | Đơn đã được chấp nhận cuối cùng, đã thanh toán, đã giao hay đã hoàn tất |

Bốn đối tượng có liên hệ nhưng không thay thế nhau. Một khách có thể xem nhiều sản phẩm nhưng không có giỏ; một giỏ có thể không bao giờ đi đến chốt; một phiên chốt có thể hết hạn trước khi tạo đơn. Đơn đã tạo còn có thể đang chờ xử lý hoặc bị từ chối ở một bước sau, tùy hợp đồng nghiệp vụ của hệ thống.

Đặc biệt, nút **Mua ngay** không làm mất các công việc của bước chốt. Giao diện có thể bỏ qua màn hình giỏ nhưng hệ thống vẫn phải xác định dòng mua, lượng, giá, ưu đãi, cách nhận và điều kiện tiếp nhận. Không nên ghi yêu cầu rằng “không có màn hình giỏ thì không cần kiểm tra phiên bản giá”.

## 2. Ý định mua là tín hiệu, chưa phải cam kết giao dịch

Một lần xem sản phẩm, lưu yêu thích hoặc bấm “mua lại” thể hiện mức quan tâm khác nhau. Các hành động này không đủ để tự quyết định khách đã chấp nhận tổng tiền cụ thể. Ngay cả câu nói “tôi muốn mua hai chiếc” cũng có thể còn thiếu màu, người bán, địa chỉ giao và các điều kiện phải xác nhận.

Trong phạm vi thương mại điện tử, cần tách ít nhất hai loại:

- **Tín hiệu hành vi:** xem chi tiết, so sánh, thêm giỏ. Có thể dùng để hiểu hành trình nhưng không tự tạo nghĩa vụ thu tiền hoặc giao hàng.
- **Yêu cầu giao dịch:** khách xác nhận đặt một bộ dòng hàng theo điều kiện được hiển thị. Yêu cầu này cần mã nhận diện, kết quả và quy tắc xử lý lại rõ ràng.

Không nên coi “cùng ý định trong đầu khách” là khóa nhận diện có thể kiểm chứng. Khi khách mất phản hồi rồi bấm lại, hệ thống chỉ có thể chống trùng dựa trên một yêu cầu nghiệp vụ đã được định danh và phạm vi được chốt, không phải suy đoán rằng hai giỏ giống nhau luôn là cùng giao dịch.

Ví dụ, khách chủ động mua lại cùng một sản phẩm cho hai địa chỉ vào hai ngày khác nhau là hai giao dịch hợp lệ. Chống trùng bằng tổ hợp khách + sản phẩm sẽ chặn nhầm. Ngược lại, cùng một yêu cầu đặt hàng bị gửi lại ba lần vì mạng lỗi không nên tạo ba đơn.

## 3. Giỏ hàng là tập lựa chọn có thể thay đổi

### 3.1. Dòng giỏ phải đủ định danh để tính đúng

Một dòng giỏ không chỉ cần mã sản phẩm và số lượng. Với bài toán nhiều biến thể hoặc nhiều nhà bán, cần xác định đúng chào bán đang được cân nhắc:

| Thành phần | Vì sao ảnh hưởng giao dịch |
| --- | --- |
| Sản phẩm và biến thể | Màu hoặc kích cỡ khác có thể khác giá, tồn và điều kiện giao |
| Chào bán và bên bán | Cùng sản phẩm nhưng khác người bán có thể khác cam kết và nguồn hàng |
| Đơn vị bán và số lượng | Một hộp không đồng nghĩa một chiếc; quy cách mua ảnh hưởng giá và lượng cần giữ |
| Thông tin cá nhân hóa nếu có | Hai món cùng mã nhưng khác nội dung khắc không thể luôn gộp thành một dòng |
| Phiên bản cập nhật | Giúp phát hiện khách đang chốt dựa trên bản giỏ đã cũ |

Giá trong giỏ có thể chỉ là một bản tính tham khảo. Phải ghi rõ thời điểm và điều kiện hiệu lực nếu cửa hàng muốn bảo đảm giá đó. Việc lưu một giá trị vào trường `unitPrice` không tự làm giá đó thành giá được bảo đảm.

### 3.2. Có trong giỏ không đồng nghĩa có quyền giữ hàng

Nếu chính sách là **chỉ giữ hàng khi tiếp nhận đặt hàng**, thêm sản phẩm cuối vào giỏ không ngăn người khác mua. Trang giỏ nên phản ánh tính chất này; tiêu chí nghiệm thu không được yêu cầu vừa “không giữ trong giỏ” vừa “luôn bảo đảm hàng cho mọi giỏ đã thêm”.

Nếu cửa hàng chủ động giữ tài nguyên ngay khi thêm giỏ, phải bổ sung quy tắc về phạm vi giữ, thời hạn, lượng tối đa, giải phóng và cách xử lý lặp. Khi đó giỏ vẫn là giỏ, nhưng có một cam kết giữ hàng riêng đi kèm. Không thể dùng một nhãn “giỏ hoạt động” thay cho trạng thái của từng khoản giữ.

Điều tương tự áp dụng với ưu đãi: nhập mã và thấy giảm giá thử không nhất thiết đã tiêu thụ một lượt dùng. Phân tích phải xác định lượt ưu đãi được kiểm tra, dành chỗ hoặc sử dụng ở điểm nào, và khi nào được trả lại nếu giao dịch thất bại.

### 3.3. Phiên bản giỏ giải quyết điều gì?

Giả sử giỏ `C-21`, phiên bản 7, có hai bình và một sổ. Tab A mở trang chốt dựa trên bản 7; tab B giảm số bình còn một và tạo bản 8. Khi tab A đặt hàng, cần một kết quả đã thỏa thuận:

1. Từ chối chốt bản cũ, hiển thị thay đổi và yêu cầu xác nhận lại; hoặc
2. Cho phép chốt một bản chụp độc lập đã được giữ hiệu lực theo chính sách, đồng thời trình bày rõ khách đang mua bộ dòng nào.

Không có một lựa chọn bắt buộc cho mọi hệ thống. Nhưng không được âm thầm dùng lượng của bản 8 với tổng tiền khách xác nhận ở bản 7, hoặc lấy lại địa chỉ mới rồi giữ phí giao của địa chỉ cũ.

## 4. Phiên chốt đơn là hồ sơ xác nhận điều kiện giao dịch

Phiên chốt gắn các quyết định vốn còn rời rạc trong giỏ thành một bộ điều kiện đủ để khách cân nhắc xác nhận. Nó thường cần trả lời:

- Ai đang mua và ai nhận hàng hoặc nhận quyền sử dụng?
- Dòng nào được mua, từ chào bán nào, với lượng nào?
- Đơn giá, giảm theo dòng, giảm toàn giỏ và phí giao được tính ra sao?
- Khách có quyền dùng ưu đãi không; quyền đó còn phải kiểm tra lại ở điểm nào?
- Nhận hàng bằng cách nào, phạm vi cam kết là ngày dự kiến hay thời hạn đã bảo đảm?
- Bản tính có hiệu lực đến lúc nào; hết hiệu lực hoặc điều kiện thay đổi thì làm gì?
- Tài nguyên đã được giữ chưa; nếu có, giữ cho những dòng nào và hết hạn khi nào?

### 4.1. Ba việc không được gộp

| Việc | Ý nghĩa | Ví dụ không được đánh đồng |
| --- | --- | --- |
| Tính hợp lệ | Điều kiện đang đáp ứng tại thời điểm kiểm tra | Tồn đang đủ lúc mở trang không bảo đảm đủ lúc đặt nếu chưa giữ |
| Giữ quyền/tài nguyên | Dành riêng một phần năng lực trong phạm vi, thời hạn xác định | Giữ hàng không chứng minh đã giữ được lượt mã giảm khan hiếm |
| Xác nhận của khách | Khách đồng ý bộ điều kiện được trình bày | Nhấn xác nhận không tự chứng minh cổng đã thu tiền thành công |

Một phiên có thể đang mở nhưng một khoản giữ đã hết hạn; một khoản giữ có thể còn hiệu lực trong khi bản tính phí giao không còn phù hợp vì khách đổi địa chỉ. Vì vậy cần ghi rõ những thay đổi nào làm mất hiệu lực của phần nào. Không chỉ có một nút “reset checkout” không giải thích lý do.

### 4.2. Đừng nhầm phiên chốt với phiên đăng nhập

Khách có thể mở nhiều tab trên cùng tài khoản; phiên đăng nhập vẫn còn nhưng trang chốt đã cũ. Khách vãng lai có thể chốt giao dịch bằng cơ chế nhận diện phù hợp mà chưa đăng nhập. Mã phiên chốt cũng không phải bằng chứng đủ để ai có mã cũng được xem địa chỉ hoặc thao tác trên giao dịch của người khác.

Về yêu cầu nghiệp vụ, cần chỉ rõ chủ thể được tiếp tục phiên, cách khôi phục khi đổi thiết bị và dữ liệu nào phải xác nhận lại. Không giải quyết bằng cách bỏ kiểm tra sở hữu hoặc cho rằng mọi phiên cùng tài khoản đều có cùng giỏ mới nhất.

## 5. Đơn đã tạo không phải điểm kết thúc hành trình

### 5.1. Tách bốn chiều trạng thái

| Chiều trạng thái | Câu hỏi cần theo dõi | Ví dụ |
| --- | --- | --- |
| Tiếp nhận/cam kết bán | Yêu cầu đã được chấp nhận đến mức nào? | Đã tiếp nhận, đang kiểm tra, đã chấp nhận, bị từ chối |
| Thanh toán | Tiền đang ở đâu theo bằng chứng? | Chưa thu, đang xác minh, đã thu, có khoản phải hoàn |
| Đáp ứng hàng hoặc quyền | Phần nào đã được giữ, giao hoặc cấp? | Đang giữ, chờ giao, giao một phần, đã giao |
| Hậu mãi | Phần nào đang được xét hủy, trả hoặc hoàn? | Yêu cầu mở, đã chấp nhận trả một phần, đang hoàn, đã hoàn |

Tên trạng thái cụ thể có thể khác. Yêu cầu cốt lõi là không dùng một kết quả làm bằng chứng cho kết quả khác. Một mã đơn tồn tại không chứng minh đã thu tiền; thu đủ tiền không chứng minh đã giao đủ hai dòng; hết hạn phiên chốt cũng không tự xóa nghĩa vụ của một khoản tiền đã thu.

### 5.2. Chọn thời điểm tạo đơn một cách có chủ đích

Có hệ thống tạo bản ghi đơn trước khi chuyển sang cổng thanh toán. Có hệ thống hoàn tất một bước thanh toán hoặc giữ tiền rồi mới tiếp nhận đơn theo quy tắc của mình. Bài này không bắt buộc một thứ tự duy nhất.

BA phải viết rõ hợp đồng quan sát được:

- Khi nào cấp mã để khách tra cứu?
- Trước khi có mã đó, dùng gì để tìm kết quả của yêu cầu chưa rõ?
- Nếu tạo đơn trước kiểm tra cuối, trạng thái nào thể hiện đơn chưa được chấp nhận và trường hợp nào chuyển sang từ chối?
- Nếu kết quả thu tiền đến sau khi giao dịch hết hiệu lực, ai đối chiếu, còn khả năng đáp ứng không và nghĩa vụ tiền xử lý thế nào?
- Điều kiện nào cho phép thông báo “Đặt hàng thành công”, “Đã thanh toán” hoặc “Đã hoàn tiền”?

Không nên ghi một sự kiện chung là “khách mua” cho cả thêm giỏ, gửi yêu cầu, tạo bản ghi và xác nhận đã thu. Chọn sự kiện có nghĩa cụ thể giúp thông báo, vận hành và kiểm thử cùng hiểu một điểm chốt.

## 6. Quan hệ và điểm chuyển tiếp giữa bốn đối tượng

Sơ đồ sau mô tả một thiết kế giả định: giỏ không giữ hàng; phiên chốt dùng để xác nhận; thao tác đặt hàng mới kiểm tra và giữ hàng. Đây là một lựa chọn để phân tích, không phải sơ đồ bắt buộc của mọi nền tảng.

```mermaid
flowchart TD
    A["Ý định hoặc tín hiệu quan tâm"] --> B["Giỏ có dòng hàng và phiên bản"]
    B --> C["Mở phiên chốt từ bản giỏ xác định"]
    C --> D["Kiểm tra địa chỉ, giá, ưu đãi và phí"]
    D --> E["Khách xác nhận bộ điều kiện"]
    E --> F["Tiếp nhận yêu cầu đặt có mã chống trùng"]
    F --> G{"Còn hợp lệ và giữ đủ tài nguyên?"}
    G -->|Không| H["Trả kết quả từ chối hoặc yêu cầu xác nhận lại"]
    H --> B
    G -->|Có| I["Tạo đơn theo bản chốt và ghi kết quả yêu cầu"]
    I --> J["Theo dõi tiền và đáp ứng từng dòng"]
    J --> K["Xử lý hủy, trả và hoàn theo phần lượng"]
    F -->|Gửi lại cùng mã và nội dung| L["Tra giao dịch gốc, không tạo tác động mới"]
    L --> M{"Kết quả gốc là gì?"}
    M -->|Thành công| J
    M -->|Đang xử lý| N["Hiển thị tiến độ của yêu cầu gốc"]
    M -->|Đã từ chối| H
```

Nhánh gửi lại trong sơ đồ không hứa rằng mọi yêu cầu đều đã có đơn. Nếu yêu cầu gốc đang xử lý thì trả tiến độ; nếu đã bị từ chối thì trả đúng kết quả từ chối; nếu thành công thì trả đơn đã được tạo. Phải xác định kết quả gốc trước khi chọn màn hình tiếp theo.

### 6.1. Các quan hệ cần xác định, không mặc định

- Một giỏ có thể được mở qua nhiều lượt chốt vì khách quay lại sửa, thay địa chỉ hoặc phiên trước hết hạn.
- Một lần chốt có thể sinh một đơn hoặc một nhóm đơn con theo nhà bán nếu mô hình đã quy định. Không tự tính nhiều đơn con là nhiều lần đặt nhầm.
- Một yêu cầu đặt logic cần một kết quả ổn định trong phạm vi chống trùng đã công bố; kết quả có thể là nhóm đơn, không nhất thiết chỉ một mã đơn.
- Một đơn có thể có nhiều lần thử thanh toán nhưng mỗi lần thu thực tế cần được kiểm soát để không thu vượt nghĩa vụ.
- Một đơn có thể có nhiều yêu cầu trả cho các phần lượng khác nhau. Mỗi yêu cầu mới không phải một lần gửi lại của yêu cầu cũ.

Vì vậy, `cartId`, `checkoutId`, mã yêu cầu đặt, `orderId`, mã giao dịch tiền và mã yêu cầu hoàn không nên được coi là các tên gọi đồng nghĩa. Việc hệ thống kỹ thuật có dùng chung một giá trị ở vài vị trí cũng không làm mất trách nhiệm phân biệt phạm vi nghiệp vụ.

## 7. Sản phẩm mẫu: chốt giỏ rồi trả một phần

### 7.1. Dữ kiện và chính sách giả định

Cửa hàng Mây tự bán và tự chịu trách nhiệm với khách. Khách dùng giỏ `C-21`, bản 7, để mở phiên `S-71`.

| Dòng | Mặt hàng | Lượng | Đơn giá | Tiền trước giảm |
| --- | --- | ---: | ---: | ---: |
| L1 | Bình xanh | 2 chiếc | 300.000 đồng | 600.000 đồng |
| L2 | Sổ trắng | 1 quyển | 200.000 đồng | 200.000 đồng |
| Tổng hàng | | | | 800.000 đồng |

Chính sách của tình huống:

1. Mã giảm 80.000 đồng cho tiền hàng được phân bổ theo tỷ lệ trước giảm; cả hai dòng đủ điều kiện. Mã chỉ có hiệu lực cho giao dịch được tiếp nhận và được kiểm tra lại khi đặt; việc xem bản tính chưa tiêu thụ một lượt.
2. Phí giao 30.000 đồng cho cả đơn, không được giảm. Giá đã bao gồm mọi thành phần phải trả khác của ví dụ.
3. Giỏ và phiên chốt **không giữ hàng**. Lúc đặt, phải giữ đủ cả hai dòng; không chấp nhận một phần. Nếu không giữ đủ thì nhả phần đã giữ cho chính yêu cầu đó và không tạo đơn được chấp nhận.
4. Phiên bản tính có hiệu lực 15 phút nếu các điều kiện không đổi. Khi đặt vẫn phải kiểm tra lại quyền ưu đãi và khả năng giữ hàng. Đổi dòng, lượng hoặc điều kiện làm thay đổi tiền thì phải xác nhận bản mới.
5. Trong thiết kế này, đơn được tạo sau khi giữ đủ hàng và ghi nhận quyền dùng ưu đãi thành công; ban đầu ở trạng thái chờ thanh toán. Chỉ một yêu cầu đặt logic được phép chuyển đổi thành công từ phiên này. Nếu quá trình tiếp nhận thất bại sau một phần tác động, phải hoàn tác đúng các phần giữ và lượt mã của chính yêu cầu đó, hoặc theo dõi việc hoàn tác còn mở; không để một yêu cầu thất bại tiêu thụ tài nguyên không thời hạn.
6. Khi trả một phần đã được chấp nhận, không tính lại ưu đãi của hàng giữ lại. Không hoàn phí giao trong nhánh đã giao đủ dưới đây. Tiền hoàn theo tiền hàng thực trả của phần lượng được trả.

### 7.2. Bản tính phải trả của phiên S-71

| Thành phần | Trước giảm | Giảm phân bổ | Khách phải trả |
| --- | ---: | ---: | ---: |
| L1: 2 bình | 600.000 | 60.000 | 540.000 |
| L2: 1 sổ | 200.000 | 20.000 | 180.000 |
| Phí giao | 30.000 | 0 | 30.000 |
| Tổng | 830.000 | 80.000 | 750.000 |

Một bình nhận giảm 30.000 đồng và có tiền thực trả 270.000 đồng. Bản tính này phải gắn với bản giỏ, địa chỉ/phương thức giao và chính sách cụ thể. Chỉ ghi `total = 750.000` mà không giữ phần phân bổ sẽ làm mất căn cứ hoàn một bình sau này.

### 7.3. Bảng đầu-cuối và kết quả bàn giao

| Điểm | Dữ kiện mới biết hoặc cam kết mới phát sinh | Kết quả quan sát được |
| --- | --- | --- |
| Khách xem bình | Có tín hiệu quan tâm, chưa có yêu cầu mua xác định | Không giữ hàng, không tạo đơn hay thu tiền |
| Khách thêm vào C-21 | Có bộ dòng dự kiến bản 7 | Cho sửa giỏ; hiển thị giá theo hiệu lực đã công bố |
| Mở S-71 | Có bản tính 750.000 và điều kiện dùng mã/giao hàng | Hiển thị đúng hai bình, một sổ; không khẳng định đã giữ hàng |
| Xác nhận đặt với mã yêu cầu R-71 | Có yêu cầu mua đúng nội dung đã xác nhận | Kiểm tra phiên, bản giỏ, giá, ưu đãi và giữ đủ từng dòng |
| Tiếp nhận thành công | Giữ 2 bình và 1 sổ; ghi nhận lượt mã; tạo O-71 | S-71 đã chuyển đổi; R-71 trỏ đến O-71; đơn chờ thanh toán |
| Khách gửi lại R-71 cùng nội dung | Không có ý định giao dịch mới được định danh | Trả O-71 hoặc tiến độ gốc; không giữ thêm, dùng mã thêm hoặc tạo O-72 |
| Xác nhận đã thu 750.000 | Có bằng chứng tiền của giao dịch gắn O-71 | Đơn được ghi nhận đã thu; chưa tự đánh dấu đã giao |
| Giao đủ | Có bằng chứng đáp ứng 2 bình và 1 sổ | Lịch sử giao được giữ theo dòng |
| Khách được duyệt trả 1 bình | Phần lượng trả là 1 trong 2 bình của L1 | Quyền hoàn tiền hàng 270.000; L2 không thay đổi |
| Hoàn thành hoàn 270.000 | Có kết quả hoàn thực tế | Khách thực chi còn 480.000; hoàn lặp không tạo thêm khoản tiền |

Đối chiếu sau hoàn: một bình giữ lại 270.000 + một sổ 180.000 + phí giao 30.000 = **480.000 đồng**. Không sửa giỏ cũ để thay cho bản ghi trả hàng, cũng không sửa số lượng gốc của O-71 thành một bình như thể khách chưa từng mua hai bình.

### 7.4. Vì sao cần những quyết định này?

- **Giữ phiên bản giỏ:** biết khách đồng ý bộ dòng nào, tránh lấy tổng 750.000 ghép với một cấu hình mới.
- **Tách giá xem thử và giá đã chốt:** thay đổi sau mua không làm mất dấu căn cứ tính tiền của O-71.
- **Tách yêu cầu đặt và đơn:** khi mất phản hồi, R-71 giúp tìm kết quả thay vì ép khách gửi một giao dịch mới để tra cứu.
- **Lưu phân bổ ở dòng:** hoàn một bình có thể kiểm chứng độc lập; không lấy một nửa tổng đơn hoặc giá hiện tại để hoàn.

### 7.5. Các nhánh ngoại lệ độc lập

**Nhánh A: bình còn một chiếc lúc đặt.** Dù bản tính đã hiển thị hai chiếc, chính sách chưa giữ hàng nên R-71 không được tiếp nhận đủ lượng. Phản hồi phải chỉ rõ thiếu hàng. Không tự giảm còn một bình rồi thu một số tiền mới mà chưa xin xác nhận lại của khách. Những phần giữ của yêu cầu thất bại phải được giải phóng đúng một lần.

**Nhánh B: tab khác sửa giỏ thành bản 8.** Theo chính sách của ví dụ, R-71 dựa bản 7 bị chặn để khách xác nhận lại. O-71 chỉ được tạo nếu các điều kiện đúng ở điểm chốt; không dùng dữ liệu mới âm thầm để “giúp khách”. Nếu O-71 đã được tạo trước khi sửa giỏ, việc sửa giỏ không làm đổi đơn đã chốt.

**Nhánh C: đã tạo O-71 nhưng phản hồi bị mất.** Gửi lại đúng R-71 phải trả kết quả của O-71. Cùng R-71 nhưng đổi số bình thành ba là xung đột nội dung, không phải bản gửi lại hợp lệ. Một R-72 khác trên S-71 đã chuyển đổi cũng không được dùng để vượt quy tắc chỉ chuyển đổi một lần; cần tra trạng thái phiên và dẫn về giao dịch hiện có hoặc báo xung đột.

**Nhánh D: phiên chốt hết hạn sau khi đơn đã tạo.** Hết hạn phần bản tính không tự hủy O-71. Phải xem quy tắc đơn chờ thanh toán và trạng thái thực tế. Nếu đơn bị hủy, giữ hàng đã nhả mà tiền đến muộn, không tự giao dựa vào tồn cũ; phải đối chiếu khoản thu và thực hiện chính sách tiền/đáp ứng đã công bố.

## 8. Các tiêu chí nghiệm thu trọng yếu

### AC1 — Thêm giỏ không tạo cam kết ngầm

**Given** chính sách không giữ hàng trong giỏ và chưa có yêu cầu đặt, **When** khách thêm chiếc cuối vào giỏ, **Then** hệ thống chỉ cập nhật lựa chọn của khách; không thông báo đã giữ hàng, không tạo đơn được chấp nhận hoặc ghi đã thu tiền.

### AC2 — Xác nhận đúng bản giỏ và bản tính

**Given** S-71 dựa trên C-21 bản 7, giỏ đã đổi sang bản 8 trước thao tác đặt, **When** khách gửi yêu cầu từ S-71 theo chính sách ví dụ, **Then** hệ thống yêu cầu xác nhận lại bộ điều kiện hiện hành; không ghép nội dung bản 8 với tiền của bản 7.

### AC3 — Hai khách tranh đơn vị cuối

**Given** chỉ còn một chiếc khả dụng, hai khách đang có hai phiên chốt chưa giữ hàng và mỗi người yêu cầu mua một chiếc, **When** hai yêu cầu đặt được xử lý, **Then** tối đa một yêu cầu giữ được chiếc đó và được chấp nhận; yêu cầu còn lại nhận kết quả thiếu hàng. Hai màn hình cùng hiện còn hàng trước đó không cho phép tạo hai cam kết bán.

### AC4 — Mất phản hồi không làm lặp tác động

**Given** R-71 đã tạo O-71 và ghi nhận phần giữ cùng lượt ưu đãi, **When** cùng khách gửi lại R-71 với cùng nội dung, **Then** chỉ trả giao dịch/kết quả gốc, không tạo thêm đơn, giữ thêm hàng, tiêu thụ thêm mã hoặc khởi tạo khoản thu mới. Nếu R-71 còn đang xử lý, trả trạng thái đang xử lý hoặc kết quả tra cứu phù hợp thay vì coi chưa có đơn là chưa từng nhận yêu cầu.

### AC5 — Không dùng khóa cũ cho nội dung mới

**Given** R-71 đã gắn với nội dung mua hai bình và một sổ, **When** khách dùng R-71 với lượng hoặc điều kiện khác, **Then** trả xung đột và hướng dẫn xác nhận lại bằng quy trình hợp lệ; không thay đơn đã tạo và không tự diễn giải đây là một lần mua mới.

### AC6 — Phiên đã chuyển đổi không bị dùng lại để tạo thêm

**Given** S-71 chỉ cho một lần chuyển đổi thành công và đã tạo O-71, **When** một yêu cầu đặt khác được gửi vào cùng phiên, **Then** kiểm tra trạng thái chuyển đổi, không tạo đơn thứ hai chỉ vì mã yêu cầu mới khác R-71. Khách chủ động mua thêm phải đi qua một lượt chốt mới được xác nhận rõ.

### AC7 — Đơn không thay đổi theo giỏ sau mua

**Given** O-71 đã chốt 750.000 với phân bổ theo bảng, **When** khách xóa dòng sổ trong giỏ hoặc giá bình ngoài danh mục tăng, **Then** bản chốt và nghĩa vụ của O-71 không đổi theo các chỉnh sửa đó. Hủy hoặc sửa đơn phải đi qua quy trình được phép của chính đơn.

### AC8 — Trả một phần dùng căn cứ đơn đã chốt

**Given** O-71 đã thu đủ, giao đủ và chấp nhận trả một bình theo chính sách ví dụ, **When** tính khoản hoàn, **Then** hoàn tiền hàng 270.000, không hoàn phí giao và không thay L2. Phải tính cả lượng/tiền đã dành cho yêu cầu trả hoặc hoàn đang xử lý để không cho các yêu cầu đồng thời hoàn vượt phần còn đủ điều kiện.

## Lỗi thường gặp và cách sửa

| Cách mô tả sai hoặc thiếu | Hệ quả | Cách làm rõ |
| --- | --- | --- |
| “Đã thêm giỏ nên hàng thuộc về khách” | Hứa quá tồn hoặc phải giữ không thời hạn trái chính sách | Xác định riêng điểm giữ, thời hạn và cách thông báo cho khách |
| “Đã sang checkout nên giá không thể đổi” | Bỏ kiểm tra điều kiện giá, mã và địa chỉ | Công bố phần nào được bảo đảm, phần nào cần kiểm tra lại |
| “Có mã đơn nghĩa là đã thanh toán” | Giao khi chưa có bằng chứng thu hoặc bỏ sót tiền đến muộn | Tách tiếp nhận, tiền, đáp ứng và hậu mãi |
| “Mất phản hồi thì tạo một checkout khác” | Tạo nhiều giao dịch cho một yêu cầu chưa rõ kết quả | Tra bằng mã yêu cầu gốc trước khi cho phát sinh giao dịch mới |
| “Khóa chống trùng là mã giỏ” | Chặn khách mua lại hợp lệ hoặc không phát hiện chuyển đổi phiên lặp | Định danh đúng yêu cầu đặt và kiểm tra cả trạng thái phiên theo hợp đồng |
| “Trả hàng là giảm lượng trong giỏ” | Mất lịch sử mua, giao và căn cứ hoàn | Dùng dòng đơn cùng phần lượng, yêu cầu trả và giao dịch hoàn riêng |
| “Đơn tổng là một trạng thái duy nhất” | Một dòng đã giao che mất dòng chưa giao hoặc đang hoàn | Tổng hợp trạng thái từ phạm vi xử lý thực tế, không xóa chi tiết dòng |

## Bài thực hành

### Bài 1 — Gọi đúng tên sự kiện

Một khách lần lượt đi qua các điểm trong hành trình: xem tai nghe; thêm hai tai nghe vào giỏ; mở màn hình chốt có phí giao; xác nhận yêu cầu R-8; hệ thống tạo đơn O-8 chờ thu; cổng xác nhận thu đủ; kho mới chỉ giao một chiếc. Hãy ghi kết luận có thể chứng minh ở mỗi điểm và ít nhất một kết luận chưa được phép suy ra. Chỉ ra vì sao không nên dùng chung tên “mua thành công” cho tất cả các điểm.

### Bài 2 — Hai tab, một bản giỏ cũ

S-10 tính từ C-10 bản 4: ba bút, 50.000 đồng/chiếc, không ưu đãi; phí giao 20.000 đồng. Sau đó tab B sửa giỏ còn hai bút, tạo bản 5. Chính sách yêu cầu đặt chỉ dùng bản giỏ hiện hành và khách phải xác nhận mọi thay đổi lượng hoặc tiền. Tab A gửi từ S-10. Hãy tính tiền của hai bản, xác định phản hồi đúng và viết một tiêu chí nghiệm thu để không chốt sai. Chưa có giữ hàng hay thu tiền trong tình huống.

### Bài 3 — Truy kết quả khi phản hồi bị mất

S-20 cho đúng một lần chuyển đổi thành công. R-20 với nội dung mua một đèn đã tạo O-20, nhưng khách không thấy phản hồi. Xét riêng ba lần gửi tiếp: cùng R-20 cùng nội dung; cùng R-20 nhưng hai đèn; R-21 khác mã nhưng vẫn đặt từ S-20 đã chuyển đổi. Hãy phân biệt kết quả đúng và tác động nào không được phát sinh. Không giả định rằng thay mã yêu cầu luôn chứng minh một ý định mua thêm hợp lệ.

### Bài 4 — Hoàn theo dòng, không theo giỏ hiện tại

Đơn đã thu và giao đủ gồm hai áo, mỗi áo 400.000 đồng, cùng một mũ 200.000 đồng. Giảm toàn tiền hàng 100.000 đồng, phân bổ tỷ lệ giá trước giảm; cả hai dòng đủ điều kiện, không thu hồi giảm của phần giữ lại. Phí giao 25.000 đồng không hoàn trong nhánh này. Khách đã xóa giỏ cũ và giá áo mới là 450.000 đồng. Khách được chấp nhận trả đúng một áo, chưa có lần trả/hoàn nào khác. Hãy tính khoản thu ban đầu, tiền hoàn và thực chi còn lại; nêu dữ liệu dùng làm căn cứ.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1:** Có thể bàn giao bảng phân loại sau:

| Điểm quan sát | Kết luận có bằng chứng | Chưa được suy ra |
| --- | --- | --- |
| Xem tai nghe | Có tín hiệu quan tâm | Khách đã đồng ý mua hai chiếc với tổng tiền cụ thể |
| Thêm hai chiếc vào giỏ | Có tập lựa chọn dự kiến | Hai chiếc đã được dành riêng cho khách |
| Mở màn hình chốt có phí giao | Có bộ điều kiện đang được xác nhận | Giá và tài nguyên đã được bảo đảm không điều kiện |
| Gửi R-8 | Có yêu cầu giao dịch định danh | Yêu cầu đã được chấp nhận và có đơn |
| Tạo O-8 chờ thu | Có bản ghi đơn để theo dõi | Đã thu đủ tiền |
| Cổng xác nhận thu đủ | Có bằng chứng thu hợp lệ gắn đúng giao dịch | Kho đã giao đủ hai chiếc |
| Kho giao một chiếc | Đã đáp ứng một phần lượng | Khách đã nhận đủ đơn và hết quyền hậu mãi |

Dùng chung nhãn “mua thành công” làm mất các điều kiện kiểm chứng: một tín hiệu hành vi bị hiểu thành cam kết, hoặc một kết quả thu tiền bị hiểu thành giao đủ. Tên sự kiện phải thể hiện chính việc đã xảy ra.

**Bài 2:** Bản 4 có tổng `3 × 50.000 + 20.000 = 170.000 đồng`; bản 5 có tổng `2 × 50.000 + 20.000 = 120.000 đồng`. S-10 không còn dùng được để đặt theo chính sách đã cho. Phải trình bày hai bút cùng tổng 120.000 để khách xác nhận, không tự đặt ba bút hay thu 170.000. Tiêu chí: **Given** S-10 dựa bản 4 và giỏ hiện bản 5, **When** nhận yêu cầu từ S-10, **Then** không tạo cam kết mua từ bản cũ, hiển thị thay đổi và yêu cầu xác nhận lại trước khi đặt.

**Bài 3:** Cùng mã/cùng nội dung trả O-20 hoặc kết quả gốc; cùng mã/khác nội dung trả xung đột, không sửa O-20. R-21 phải gặp kiểm tra S-20 đã chuyển đổi, không tạo đơn khác dù không trùng mã R-20. Cả ba nhánh đều không được giữ thêm hàng, tiêu thụ thêm ưu đãi hoặc thu thêm chỉ từ việc gửi lại. Mua thêm hợp lệ cần một lượt chốt mới để khách xác nhận rõ, không dùng lại phiên đã hoàn tất.

**Bài 4:** Tiền hàng trước giảm là 1.000.000 đồng. Hai áo nhận 80.000 giảm nên còn 720.000, tức 360.000 mỗi áo; mũ nhận 20.000 giảm nên còn 180.000. Tổng thu ban đầu là `720.000 + 180.000 + 25.000 = 925.000 đồng`. Hoàn một áo **360.000 đồng**; thực chi còn **565.000 đồng** = một áo 360.000 + mũ 180.000 + phí giao 25.000. Dùng dòng đơn, phân bổ ưu đãi và chính sách đã chốt, lượng đã giao/được chấp nhận trả cùng lịch sử nghĩa vụ hoàn; không dùng giỏ đã xóa hoặc giá áo 450.000 hiện tại.

</details>

## Câu hỏi tự kiểm tra

1. Hai giỏ có cùng khách, sản phẩm và số lượng có đủ căn cứ kết luận là một giao dịch bị gửi trùng không? Vì sao?
2. Vì sao phải phân biệt hiệu lực của phiên chốt với vòng đời của đơn đã tạo từ phiên đó?
3. Kiểm tra còn hàng, giữ hàng và giữ quyền dùng ưu đãi khác nhau thế nào? Vì sao một kết quả không tự chứng minh hai kết quả còn lại?
4. Một lần chốt sinh hai đơn con theo nhà bán có luôn là lỗi tạo đơn trùng không? Cần đối chiếu điều gì trước khi kết luận?
5. Đã có mã đơn nhưng phản hồi thanh toán chưa rõ thì thông tin nào nên được thể hiện cho khách, thay vì tự báo đã thu hoặc bắt khách tạo giao dịch mới?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Không.** Khách có thể chủ động mua thêm cùng hàng cho người nhận khác hoặc ở một lần mua khác. Cần đối chiếu yêu cầu đặt đã định danh, chủ thể, nội dung và phạm vi chống trùng; giống nội dung giỏ không tự chứng minh giống yêu cầu nghiệp vụ.
2. **Phiên chốt xác định bộ điều kiện để chuyển đổi; đơn lưu cam kết đã phát sinh và việc xử lý tiếp theo.** Khi đơn đã tạo, phiên hết hạn không xóa một khoản đã thu hoặc tự quyết định hủy đơn. Phải kiểm tra chính sách đơn chờ thanh toán, giữ hàng và kết quả tiền của chính đơn để chọn nhánh xử lý.
3. **Kiểm tra là xác nhận điều kiện tại một thời điểm; giữ là dành riêng tài nguyên trong một phạm vi và thời hạn.** Hàng còn lúc kiểm tra có thể bị khách khác lấy nếu chưa giữ. Giữ được hàng cũng không chứng minh còn lượt ưu đãi: mỗi tài nguyên cần kết quả riêng và quy tắc hoàn tác khi không đủ điều kiện chốt.
4. **Không, nếu hợp đồng nghiệp vụ cho phép một kết quả đặt gồm nhiều đơn con.** Đối chiếu nhóm đơn với yêu cầu đặt gốc, cách chia dòng và phạm vi của từng nhà bán; mỗi phần lượng, ưu đãi và nghĩa vụ tiền chỉ được ghi đúng một lần. Lỗi là lặp tác động ngoài thiết kế, không phải đơn thuần số mã đơn lớn hơn một.
5. **Cho biết đơn/yêu cầu nào đang được theo dõi và thanh toán đang xác minh theo giao dịch gốc.** Chưa có bằng chứng thì không tuyên bố đã thu, nhưng cũng không kết luận chưa thu để tạo lần thu mới. Khách cần cách tra tiến độ; kết quả đến sau được đối chiếu về đúng đơn, kể cả khi giữ hàng đã hết hiệu lực và phải xử lý nghĩa vụ tiền riêng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi sự kiện được gọi đúng là quan tâm, thay đổi giỏ, xác nhận điều kiện, tiếp nhận đặt, thu tiền hoặc đáp ứng; không dùng một nhãn thành công cho mọi bước.
- [ ] Dòng giỏ xác định được chào bán, biến thể, đơn vị bán và lượng; không gộp nhầm khác biệt làm đổi giá hoặc cam kết.
- [ ] Phiên chốt gắn đúng bản giỏ, điều kiện giao và bản tính; có kết quả rõ khi tab khác sửa giỏ hoặc điều kiện mất hiệu lực.
- [ ] Phân biệt giá ước tính với phần được bảo đảm; thay đổi lượng hoặc tiền cần xác nhận theo chính sách trước khi đặt.
- [ ] Xác định riêng thời điểm kiểm tra, giữ, tiêu thụ và giải phóng hàng cùng lượt ưu đãi; lỗi giữa chừng có nhánh hoàn tác được theo dõi.
- [ ] Ca hai khách mua đơn vị cuối không cho tổng lượng giữ hợp lệ vượt lượng khả dụng.
- [ ] Gửi lại cùng mã/cùng nội dung tra kết quả gốc; cùng mã/khác nội dung bị phát hiện xung đột, không sửa ngầm giao dịch.
- [ ] Phiên đã chuyển đổi không sinh thêm giao dịch ngoài hợp đồng chỉ vì khách đổi mã yêu cầu.
- [ ] Bản chốt đơn và phân bổ ưu đãi không đổi theo giỏ hoặc danh mục hiện tại; hậu mãi truy về dòng và phần lượng đúng.
- [ ] Tách tiếp nhận, tiền, đáp ứng và hậu mãi; tính cả lượng/tiền đang dành cho yêu cầu xử lý để không trả hoặc hoàn vượt.

## 9. Ghi nhớ khi bàn giao yêu cầu

Bộ mô tả hành trình đạt mức có thể triển khai phải trả lời được **đối tượng nào thay đổi**, **điều kiện nào vừa được khách xác nhận**, **tài nguyên nào đang được giữ** và **kết quả nào dùng làm bằng chứng**. Không chỉ đặt bốn tên lên một sơ đồ tuyến tính rồi coi mọi bước phía trước đều đã bảo đảm bước phía sau.

Giỏ giúp khách lựa chọn; phiên chốt tập hợp và kiểm tra điều kiện; yêu cầu đặt là thao tác cần có kết quả có thể tra lại; đơn lưu giao dịch để thực hiện và hậu mãi. Giữ ranh giới này giúp xử lý được những tình huống rất thường gặp: nhiều tab, giá thay đổi, sản phẩm cuối, nhấn lại vì mất mạng và chỉ trả một món trong đơn. Sau khi đơn đã chốt, mọi tính toán tiền và quyền lợi phải lần được về đúng dòng cùng điều kiện của giao dịch đó.

## Tài liệu tham khảo

1. [Shopify Storefront API — Cart](https://shopify.dev/docs/api/storefront/latest/objects/Cart). Tra cứu dòng giỏ, chi phí ước tính và đường chuyển sang checkout; đối chiếu vì sao giỏ phản ánh lựa chọn mua, chưa thay thế giao dịch đã chốt.
2. [Stripe — How Checkout works](https://docs.stripe.com/payments/checkout/how-checkout-works). Tra cứu vòng đời Checkout Session, hiệu lực phiên và sự kiện giao dịch. Đây là một ví dụ nền tảng, không quy định thời hạn hay thứ tự bắt buộc cho mọi cửa hàng.
3. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests). Tra cứu cơ chế nhận diện lần gửi lại, so khớp nội dung và giới hạn phạm vi hiệu lực. Dùng làm ví dụ kỹ thuật để đặt câu hỏi BA về chống trùng, không thay cho toàn bộ chính sách đặt hàng của cửa hàng.
