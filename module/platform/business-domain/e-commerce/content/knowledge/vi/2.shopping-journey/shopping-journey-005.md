# Xử lý hành trình mua trên nhiều thiết bị và nhiều phiên truy cập

> Trọng tâm bài học là nối đúng ý định mua và cam kết của từng dòng hàng khi khách bắt đầu trên điện thoại, sửa giỏ trên máy tính rồi quay lại phiên cũ. Nguyên tắc cốt lõi là dựa vào hồ sơ được hệ thống chấp nhận, không để một bản giỏ cũ tạo thêm đơn, giữ thêm tồn hoặc làm sai quyền được hoàn của giao dịch đã chốt.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt dữ liệu đang hiển thị trên thiết bị với giỏ, phiên chốt đơn, đơn hàng và giao dịch tiền được hệ thống công nhận.
- Đặc tả quy tắc tiếp tục, hợp nhất và xử lý xung đột giỏ khi khách đăng nhập, đổi thiết bị hoặc mở lại phiên cũ.
- Xác định lại giá, quyền dùng ưu đãi và khả năng giữ hàng sau mỗi thay đổi có ý nghĩa, thay vì mang nguyên kết quả tính tiền cũ sang phiên mới.
- Viết tiêu chí nghiệm thu cho chốt đơn đồng thời, gửi lại yêu cầu, đăng xuất khi tiền đang xử lý và trả một phần từ thiết bị khác.

## 1. Liên tục về hành trình không có nghĩa là mọi màn hình giống nhau

Một khách mở cùng cửa hàng trên điện thoại và máy tính có thể nhìn thấy hai ảnh chụp dữ liệu khác nhau. Bản trên điện thoại được tải trước khi khách sửa số lượng ở máy tính; một thiết bị có thể mất mạng; một phiên có thể đã hết quyền truy cập. Không thể lấy việc cùng hiển thị biểu tượng giỏ hàng làm bằng chứng hai màn hình đang thao tác cùng một giỏ hợp lệ.

Trong bài này, **thiết bị** là nơi khách tương tác; **phiên truy cập** là một lần hoặc một chuỗi truy cập được hệ thống nhận diện; **danh tính khách** là chủ thể được phép xem và thực hiện giao dịch. Ba khái niệm không đồng nhất:

| Tình huống | Điều có thể xác định | Điều không được tự suy ra |
|---|---|---|
| Một khách dùng hai thiết bị, cùng đăng nhập đúng tài khoản | Hai phiên có thể được cấp quyền tiếp tục giỏ của tài khoản | Hai thiết bị luôn có cùng phiên bản giỏ hoặc cùng giá |
| Hai người dùng chung máy tính | Thiết bị có thể giống nhau | Giỏ, địa chỉ và đơn của người trước thuộc người sau |
| Khách chưa đăng nhập mở cửa hàng trên thiết bị khác | Có thêm một phiên ẩn danh | Phiên đó là cùng người với giỏ ẩn danh trên thiết bị đầu |
| Khách đăng xuất rồi mở lại trang cũ | Trang có thể còn dữ liệu đã tải | Trang còn quyền sửa giỏ tài khoản hoặc xem giao dịch |
| Khách chuyển từ trình duyệt sang ứng dụng | Kênh tương tác thay đổi | Mọi mã giỏ hoặc kết quả thanh toán tự động được chuyển an toàn |

Kết quả nghiệp vụ cần đạt không phải là “đồng bộ tất cả mọi thứ”. Kết quả là **đúng người tiếp tục đúng hồ sơ giao dịch, biết dữ liệu nào còn hiệu lực và không làm lặp tác động đã thực hiện**.

Phạm vi của bài là quy tắc thương mại và kết quả khách quan sát được. Cách triển khai đăng nhập, mã phiên và hạ tầng đồng bộ phải đáp ứng các quy tắc đó, nhưng không thay thế việc chốt chính sách giỏ và đơn.

## 2. Tách các hồ sơ cần tiếp tục giữa các phiên

Không nên dùng một trạng thái “đã đồng bộ” cho cả giỏ, tiền và hàng. Mỗi hồ sơ có quyền sở hữu, khả năng thay đổi và bằng chứng hoàn tất riêng.

| Hồ sơ | Ý nghĩa trong hành trình | Khi khách đổi thiết bị |
|---|---|---|
| Giỏ đang lựa chọn | Danh sách dòng khách còn có thể sửa | Tải phiên bản được phép truy cập; đối chiếu thay đổi trước khi ghi |
| Bản tính tiền | Kết quả theo dòng, ưu đãi, phí và điều kiện tại một lần tính | Kiểm tra điều kiện hiệu lực; tính lại nếu đầu vào hoặc điều kiện đã thay đổi |
| Phiên chốt đơn | Hồ sơ khách đang xác nhận một phiên bản giỏ và điều kiện mua cụ thể | Tiếp tục đúng phiên nếu còn hợp lệ; không tự nhân bản như một lần mua mới |
| Giữ hàng | Phân bổ tài nguyên cho giao dịch với điều kiện và hạn giữ cụ thể | Xem kết quả thực tế ở hệ thống; mở lại màn hình không gia hạn giữ hàng mặc định |
| Đơn đã được chấp nhận | Cam kết bán với các dòng, giá và điều kiện đã chốt | Đọc kết quả của đơn; không sửa lịch sử bằng dữ liệu giỏ ở thiết bị mới |
| Giao dịch thu tiền | Một ý định thu và các kết quả xử lý liên quan | Theo dõi giao dịch gốc khi kết quả chưa rõ; không kết luận thất bại vì trang cũ không phản hồi |
| Trả hàng và hoàn tiền | Yêu cầu đối với phần lượng, phần tiền của đơn gốc | Kiểm tra quyền thao tác và số còn có thể trả hoặc hoàn trên cùng hồ sơ |

**Nguồn chuẩn** trong bài là hồ sơ được hệ thống chấp nhận, không phải bản sao đang nằm ở một thiết bị. Một đơn đã chấp nhận trên máy tính vẫn tồn tại khi điện thoại còn hiển thị nút “Thanh toán”. Ngược lại, dòng giỏ đã được lưu ở tài khoản chưa chứng minh sản phẩm đã được giữ.

Để truy vết đủ, bản mô tả nghiệp vụ cần nối được: chủ sở hữu giỏ, mã giỏ, phiên bản giỏ, mã phiên chốt đơn, mã đơn sau khi tạo, dòng đơn và các mã xử lý thu/hoàn. Đây là **quan hệ nghiệp vụ cần bảo toàn**, không bắt buộc mọi hệ thống dùng đúng các tên trường trên.

### 2.1. Phân biệt tiếp tục một lần mua với mua thêm lần nữa

Cùng khách, cùng SKU và cùng số tiền không đủ chứng minh hai yêu cầu là bản gửi lại. Khách có thể chủ động đặt hai đơn giống nhau để gửi hai địa chỉ hoặc mua thêm cho người khác.

- **Tiếp tục hoặc gửi lại cùng phiên chốt đơn:** giữ quan hệ với ý định mua gốc; không tạo thêm đơn, thêm giữ hàng hoặc khoản thu chỉ vì đổi thiết bị.
- **Khởi tạo một lần mua mới có xác nhận:** tạo hồ sơ mới theo chính sách, vẫn kiểm tra giá và tồn hiện tại.
- **Không rõ khách muốn tiếp tục hay mua mới:** hiển thị đơn/phiên đang tồn tại và hỏi theo hành động rõ ràng, không âm thầm suy đoán bằng độ giống nhau của giỏ.

Mã chống gửi lặp của từng thao tác và việc nhận diện một phiên chốt đơn dùng chung có vai trò khác nhau. Nếu hai thiết bị phát sinh hai mã yêu cầu khác nhau nhưng cùng cố hoàn tất **một phiên chốt đơn**, hệ thống vẫn phải bảo vệ việc phiên đó chỉ chuyển thành một đơn nghiệp vụ. Chỉ kiểm tra từng mã yêu cầu riêng lẻ là chưa đủ cho trường hợp này.

## 3. Nhận diện chủ sở hữu trước khi nối giỏ

Một chính sách giỏ đa thiết bị phải trả lời hai câu hỏi tách biệt: “đây là giỏ của ai?” và “phiên hiện tại được phép làm gì với giỏ đó?”. Không lấy địa chỉ IP, hình thức thiết bị hoặc việc khách nhập cùng một địa chỉ email làm bằng chứng đủ để nối hồ sơ riêng tư.

### 3.1. Giỏ tài khoản

Theo mô hình giả định của bài, sau khi xác thực đúng tài khoản, khách có thể truy cập giỏ tài khoản trên các thiết bị được phép. Mỗi phiên vẫn phải được kiểm tra quyền đối với từng hành động. Không vì hai phiên từng đăng nhập cùng tài khoản mà cho phép một phiên đã đăng xuất tiếp tục đọc đơn, địa chỉ hoặc khởi tạo hoàn tiền.

Khi tài khoản có nhiều giỏ theo cửa hàng, thị trường hoặc đơn vị kinh doanh, phải giữ đúng phạm vi đó. Không trộn dòng của hai cửa hàng chỉ vì cùng tài khoản nếu điều kiện giá, bên bán và quyền mua không tương thích.

### 3.2. Giỏ ẩn danh

Giỏ ẩn danh có thể gắn với một phiên hoặc cơ chế nhận diện của kênh hiện tại. Khách không đương nhiên có quyền mở giỏ đó trên thiết bị khác chỉ vì nói rằng “đây là tôi”. Muốn cung cấp tiếp tục đa thiết bị phải có cơ chế được chấp thuận để xác nhận quyền với hồ sơ và quy tắc cho trường hợp quyền đã hết hiệu lực.

Nếu không hỗ trợ chuyển giỏ ẩn danh, thông báo đúng giới hạn: khách có thể cần đăng nhập để tiếp tục trên thiết bị khác, hoặc lựa chọn lại sản phẩm. Không hứa “giỏ luôn theo bạn” trong khi hệ thống chỉ lưu ở một trình duyệt.

### 3.3. Đăng nhập trên máy dùng chung

Giỏ đang tồn tại trong một phiên công cộng không tự chứng minh toàn bộ nội dung là của người vừa đăng nhập. Quy tắc hợp nhất cần cân nhắc quyền riêng tư và lựa chọn của khách:

1. Xác minh phiên hiện tại được phép sử dụng giỏ nguồn.
2. Phân biệt giỏ tài khoản đã lưu với giỏ ẩn danh của phiên hiện tại.
3. Hiển thị phương án tiếp tục phù hợp, không để lộ đơn, địa chỉ hoặc dữ liệu của người trước.
4. Chỉ tạo bản giỏ kết quả sau khi lựa chọn được hệ thống chấp nhận.

Đăng xuất cần làm mất quyền thao tác của phiên đối với hồ sơ tài khoản và tránh hiển thị dữ liệu riêng ở màn hình còn mở. **Đăng xuất không đồng nghĩa hủy đơn đã đặt, dừng một khoản tiền đang xử lý hoặc giải phóng một giữ hàng thuộc giao dịch đã chấp nhận.** Những tác động đó phải đi qua hành động nghiệp vụ riêng.

## 4. Hợp nhất giỏ phải là một quyết định có quy tắc

“Lấy giỏ mới nhất” chỉ có nghĩa nếu xác định được mới nhất theo hồ sơ nào và quyền sửa nào. Thời gian trên thiết bị có thể không thống nhất, nên không dùng giờ hiển thị của khách làm căn cứ duy nhất để ghi đè.

Một bộ chính sách khả thi có thể cho khách ba lựa chọn: dùng giỏ tài khoản, dùng lựa chọn của phiên hiện tại, hoặc xem bản hợp nhất trước khi chấp nhận. Đây là phương án thiết kế của bài, không phải yêu cầu mọi cửa hàng phải có cả ba nút.

### 4.1. Nhận diện dòng trùng trước khi quyết định số lượng

Hai dòng cùng tên sản phẩm chưa chắc là cùng dòng mua. Khi xác định có thể gộp, cần xem biến thể, bên bán hoặc chào bán, đơn vị bán, điều kiện tùy chỉnh và những đặc điểm làm thay đổi cam kết. Một áo cỡ M không thay thế áo cỡ L; cùng biến thể nhưng khác nhà bán có thể có giá và điều kiện trả khác nhau.

Kho cấp hàng thường là phạm vi đáp ứng của dòng, không tự động là lý do tạo thêm một dòng thương mại mới. Nếu hệ thống lựa chọn tách dòng theo nguồn đáp ứng, phải tránh nhân đôi số lượng và ưu đãi khi trình bày lại cho khách.

| Loại xung đột | Cách giải quyết cần được chốt | Rủi ro nếu làm ngầm |
|---|---|---|
| Cùng dòng, tài khoản có 1 và giỏ nguồn có 2 | Chọn giữ 1, lấy 2 hoặc cộng thành 3 theo chính sách có giải thích | Khách mua nhiều hơn dự định |
| Cùng SKU nhưng khác nhà bán | Giữ riêng hoặc yêu cầu lựa chọn lại chào bán | Chuyển cam kết và chính sách mà khách chưa chấp nhận |
| Mã ưu đãi xuất hiện ở hai giỏ | Tính lại quyền dùng và quy tắc kết hợp cho giỏ kết quả | Cộng hai mã không được phép cộng |
| Một dòng đã ngừng bán | Giữ dưới dạng cần xử lý hoặc loại khỏi bản chốt với thông báo | Khách tưởng dòng đó vẫn được mua |
| Dòng có số lượng vượt giới hạn mua | Chặn chốt hoặc đề nghị lượng hợp lệ | Dùng hợp nhất để vượt hạn mức |
| Đã có giữ hàng ở một phiên chốt đơn | Xử lý giữ đó theo phiên chốt gốc; không sao chép quyền giữ vào giỏ hợp nhất | Hai giỏ cùng nhận một phần tồn |

Nếu chọn cộng số lượng, việc **gửi lại cùng một yêu cầu hợp nhất** không được cộng lần thứ hai. Cần nhận diện lần hợp nhất đã thực hiện và trả lại kết quả tương ứng. Không thay thế bằng mẹo “khóa nút trên màn hình”, vì thiết bị khác hoặc phản hồi chậm vẫn có thể gửi lại.

### 4.2. Không hợp nhất những thứ đã trở thành cam kết

Hợp nhất giỏ là xử lý lựa chọn mua đang mở, không phải gộp các đơn đã chốt hoặc xóa lịch sử thanh toán. Khi một nguồn đã chuyển thành đơn:

- Cho khách xem đơn đã tạo và phần lựa chọn nào chưa được mua.
- Không đưa toàn bộ dòng của đơn cũ vào giỏ mới rồi báo đây là giỏ đã đồng bộ.
- Nếu khách chọn “mua lại”, coi đó là lần mua mới; tải lại điều kiện hiện hành, không khôi phục giá hoặc giữ tồn cũ mặc định.

## 5. Xử lý phiên cũ, sửa đồng thời và thiết bị mất mạng

### 5.1. Phát hiện bản sửa dựa trên phiên bản cũ

Giả sử thiết bị A đang hiển thị giỏ G phiên bản 7. Thiết bị B tăng số lượng và được hệ thống chấp nhận thành phiên bản 8. Sau đó A đổi mã ưu đãi trên bản 7. Có ít nhất hai lựa chọn thiết kế an toàn:

- Từ chối bản ghi dựa trên phiên bản cũ và yêu cầu A tải lại bản 8 trước khi xác nhận thay đổi.
- Ghép những thay đổi thực sự độc lập theo quy tắc đã định nghĩa, sau đó trả bản kết quả và tính tiền mới cho A xác nhận.

Không được mặc định mọi thay đổi là độc lập. Đổi mã giảm và tăng lượng có thể làm thay đổi ngưỡng ưu đãi, giới hạn mua hoặc phí giao. Bài này dùng phương án thứ nhất cho thao tác ảnh hưởng tổng tiền: **phát hiện xung đột, tải bản mới, khách xác nhận lại**.

### 5.2. Dữ liệu offline chỉ là đề xuất chưa được chấp nhận

Thiết bị mất mạng có thể cho khách sửa lựa chọn tạm thời, nhưng phải thể hiện rõ chưa được hệ thống chấp nhận. Khi kết nối lại:

1. Kiểm tra quyền truy cập hiện tại; không dùng lại quyền đã mất vì đăng xuất hoặc đổi tài khoản.
2. Đọc trạng thái giỏ và phiên chốt đơn gốc.
3. So sánh đề xuất offline với phiên bản hiện hành.
4. Giải quyết xung đột theo chính sách trước khi ghi.
5. Tính lại và thông báo mọi thay đổi về giá, ưu đãi, phí hoặc khả năng đáp ứng.

Không cho một hàng đợi offline âm thầm phát lệnh đặt hàng của tài khoản trước sau khi thiết bị đã chuyển sang tài khoản khác. Một hành động mua cần gắn với chủ thể và điều kiện mua mà khách thực sự xác nhận.

### 5.3. Không nhân tồn và tiền khi nhiều phiên cùng chốt

Giỏ được lưu không phải giữ hàng. Nếu hai phiên cố mua chiếc cuối, chỉ lượng giữ hợp lệ của giao dịch thắng được tính. Nếu cả hai cùng tiếp tục một phiên chốt đơn, việc thành công trên phiên thứ nhất phải trở thành kết quả để phiên thứ hai đọc lại, không phải cơ hội tạo thêm một giữ.

Nếu hai phiên tạo **hai lần mua độc lập**, cơ chế kiểm soát tồn vẫn phải ngăn tổng giữ vượt khả dụng. Không cần ép chúng thành một đơn chỉ vì cùng tài khoản. Chính sách hạn mức mua theo khách, nếu có, là kiểm tra bổ sung riêng và phải được chốt rõ.

```mermaid
flowchart TD
    A["Khách mở giỏ trên thiết bị khác"] --> B["Kiểm tra danh tính và quyền với hồ sơ"]
    B --> C{"Quyền hợp lệ?"}
    C -->|Không| D["Yêu cầu xác nhận quyền hoặc bắt đầu giỏ được phép"]
    C -->|Có| E["Đọc giỏ và phiên chốt đơn hiện hành"]
    E --> F{"Phiên chốt đã có đơn?"}
    F -->|Có| G["Hiển thị đơn và tiến độ tiền hoặc giao hàng"]
    F -->|Chưa| H["Đối chiếu phiên bản và giải quyết xung đột giỏ"]
    H --> I["Tính lại giá ưu đãi và phí theo dòng"]
    I --> J["Khách xác nhận điều kiện còn hiệu lực"]
    J --> K["Kiểm tra và giữ đúng lượng tài nguyên"]
    K --> L["Chấp nhận một kết quả cho phiên chốt đơn"]
    L --> M["Theo dõi giao dịch tiền gốc khi chưa rõ kết quả"]
```

## 6. Ví dụ hoàn chỉnh: sửa giỏ trên máy tính, quay lại điện thoại để thanh toán

### 6.1. Bối cảnh và chính sách giả định

Khách Lan có tài khoản trên cửa hàng Mây. Điện thoại A và máy tính B đều đăng nhập đúng tài khoản và được phép truy cập cùng giỏ G-52. Cửa hàng dùng một giỏ tài khoản trong phạm vi cửa hàng này.

- Dòng P: Bình P, cùng biến thể và chào bán, đơn giá 300.000 đồng/chiếc.
- Dòng Q: Túi Q, đơn giá 400.000 đồng/chiếc.
- Mã G100 giảm 100.000 đồng cho tiền hàng từ 900.000 đồng; tất cả P và Q đủ điều kiện, không cộng mã khác.
- Khoản giảm được phân bổ tỷ lệ theo giá trước giảm; các đơn vị giống nhau trên cùng dòng được chia đều. Dữ kiện ví dụ không tạo phần lẻ cần làm tròn.
- Phí giao một đơn là 30.000 đồng, không được tính vào ngưỡng mã. Các giá trong ví dụ là số tiền khách phải trả trước giảm; không cộng thêm khoản thuế hoặc phí khác.
- Chính sách trả một phần: không thu hồi ưu đãi của hàng giữ lại; không hoàn phí giao đã thực hiện; tiền hoàn theo phần tiền hàng đã phân bổ.
- Cửa hàng chỉ chấp nhận toàn bộ giỏ nếu giữ được đầy đủ hàng. Bản tính có hiệu lực đến khi điều kiện đã công bố thay đổi hoặc hết hạn; lúc chốt vẫn phải kiểm tra khả năng đáp ứng.

### 6.2. Hai màn hình đang thấy hai bản khác nhau

| Mốc | Thiết bị A | Thiết bị B | Hồ sơ được hệ thống chấp nhận |
|---|---|---|---|
| M1 | Đọc G-52 phiên bản 7: 1 P và 1 Q | Chưa mở | Phiên bản 7, tiền hàng 700.000; G100 chưa đủ ngưỡng; tổng 730.000 |
| M2 | Vẫn hiển thị bản 7 | Tăng P lên 2 và được chấp nhận | Phiên bản 8: 2 P và 1 Q |
| M3 | Bấm tiếp tục thanh toán từ bản 7 | Xem tổng theo bản 8 | Chưa cho A xác nhận bằng một bản không còn khớp |
| M4 | Tải lại, thấy P tăng từ 1 lên 2, chấp nhận bản 8 | Không sửa thêm | Tạo phiên chốt C-52 gắn với bản 8 và điều kiện giá đã xác nhận |
| M5 | Gửi lệnh hoàn tất C-52 | Đồng thời mở lại C-52 | Một kết quả đặt hàng cho C-52, không có hai đơn |

Hệ thống không được âm thầm đổi số lượng của A rồi thu tổng mới mà không thể hiện thay đổi. Cũng không ghi lại bản 7 chỉ vì A gửi sau B; điều đó sẽ làm mất lựa chọn tăng số lượng đã được chấp nhận ở máy tính.

### 6.3. Bản tiền phải được chốt theo từng dòng

| Thành phần | Trước giảm | Phân bổ G100 | Tiền hàng khách trả |
|---|---:|---:|---:|
| P: 2 × 300.000 | 600.000 | 60.000 | 540.000 |
| Q: 1 × 400.000 | 400.000 | 40.000 | 360.000 |
| **Tổng hàng** | **1.000.000** | **100.000** | **900.000** |
| Phí giao | 30.000 | 0 | 30.000 |
| **Tổng phải thu** | | | **930.000** |

Mỗi Bình P có tiền hàng thực trả **270.000 đồng**. Giá trị này phải còn truy xuất được từ đơn gốc khi khách gửi yêu cầu trả bằng một thiết bị khác. Không lấy bảng tính của G-52 bản 7 để tính tiền hoàn cho đơn đã chốt theo bản 8.

### 6.4. Sản phẩm đầu ra: hồ sơ và các bất biến

| Hồ sơ | Kết quả cần ghi nhận |
|---|---|
| G-52 phiên bản 8 | Hai P và một Q; khách đã nhìn thấy thay đổi từ bản 7 |
| C-52 | Chủ sở hữu Lan; liên kết bản 8; điều kiện chốt toàn giỏ; tổng phải thu 930.000 |
| Giữ hàng | Đúng hai P và một Q thuộc giao dịch, không nhân đôi do hai thiết bị mở cùng phiên |
| O-52 | Đơn duy nhất từ C-52, giữ giá và phân bổ ưu đãi theo bảng trên |
| T-52 | Giao dịch thu gắn O-52; số đã thu chỉ tăng khi có kết quả thành công hợp lệ |
| Yêu cầu trả R-52 | Đúng O-52, đúng dòng P, lượng 1 và người có quyền; không phải sửa trực tiếp giỏ cũ |
| Hoàn F-52 | Một nghĩa vụ hoàn 270.000 đồng của R-52; theo dõi trạng thái thực hiện độc lập |

Luồng thành công đầu-cuối: Lan xác nhận bản 8, cửa hàng giữ đủ hàng, tạo O-52 một lần và thu thành công 930.000 đồng qua T-52. Sau khi giao đủ, Lan đăng nhập trên máy tính khác và được chấp nhận trả một Bình P. R-52 hoàn 270.000 đồng; sau khi có bằng chứng hoàn thành, tiền khách còn thực chi là **660.000 đồng**. Đối chiếu: 270.000 cho bình còn giữ + 360.000 cho túi + 30.000 phí giao = 660.000.

Bốn lựa chọn thiết kế có tác dụng cụ thể:

1. **Giữ phiên bản giỏ được xác nhận** giúp phát hiện điện thoại đang chốt lựa chọn cũ, thay vì ghi đè lượng mới hoặc thu tiền của một giỏ khách chưa thấy.
2. **Cho hai thiết bị đọc cùng C-52** giúp việc tiếp tục phiên đã chốt không tạo thêm O-52, kể cả khi hai lệnh có mã yêu cầu riêng.
3. **Tách hồ sơ thu tiền khỏi phản hồi của trình duyệt** giúp xử lý mất mạng mà không khởi tạo khoản thu khác chỉ vì trang chưa hiện thành công.
4. **Trả hàng từ đơn gốc, không từ giỏ đang mở** giúp đổi thiết bị không thay đổi quyền hoàn, phân bổ ưu đãi hoặc lịch sử lượng đã giao.

### 6.5. Các nhánh ngoại lệ độc lập

Các nhánh dưới đây dùng để kiểm thử riêng; không cộng dồn các số tiền hoàn giữa các nhánh.

| Nhánh | Dữ kiện thay đổi | Kết quả phải có |
|---|---|---|
| E1: P còn đúng một chiếc trước khi chốt | Bản 8 cần hai P nhưng chỉ giữ được một | Không báo thành công toàn giỏ; giải phóng phần giữ đã thử tạo cho lần chốt thất bại. Không tự giảm P xuống một rồi thu 730.000 hoặc 930.000; đề nghị khách xem lại giỏ mới và điều kiện ưu đãi |
| E2: Trang A mất phản hồi sau khi gửi C-52 | Hệ thống đã tạo O-52, T-52 đang xác minh | B truy cập C-52 thấy O-52 và trạng thái đang xử lý; không tạo đơn và khoản thu mới |
| E3: Lan đăng xuất khi T-52 đang xử lý | Trang cũ còn nút và thông tin đã tải | Trang cũ không được quyền thao tác tiếp; giao dịch trên hệ thống vẫn được theo dõi. Khi xác thực lại, Lan xem kết quả gốc |
| E4: Hai thiết bị cùng trả cùng một Bình P | Cùng R-52 được gửi lại hoặc hai yêu cầu cùng tranh phần lượng | Gửi lại R-52 trả kết quả hiện có. Yêu cầu mới phải tính lượng đã dành cho R-52 đang xử lý; không cho cùng một đơn vị hàng bị hoàn hai lần |

Nhánh E4 không có nghĩa chặn mọi lần trả tiếp theo. Sau khi một Bình P đã được xử lý, Bình P thứ hai có thể được xét theo yêu cầu mới nếu còn đủ điều kiện. Tổng lượng trả được chấp nhận và đang xử lý không vượt lượng hợp lệ của dòng; tổng tiền đã hoàn cộng phần đã dành cho yêu cầu còn hiệu lực không vượt giới hạn được phép hoàn.

## 7. Theo dõi thanh toán khi khách rời phiên hoặc quay lại từ kênh khác

Một trang thanh toán đóng lại chỉ là một thay đổi ở kênh tương tác, không phải kết quả cuối của việc thu tiền. Phải phân biệt:

- Khách chưa gửi yêu cầu thu và chỉ rời màn hình.
- Đã gửi yêu cầu nhưng chưa có kết quả rõ.
- Đã xác nhận thu thành công nhưng màn hình chưa cập nhật.
- Đã có kết quả thất bại đủ căn cứ để xử lý tiếp.

Nếu khách quay lại từ thiết bị khác trong trạng thái chưa rõ, hiển thị tiến độ gốc và các hành động hợp lệ. Không mặc định nút “Thử lại” tạo giao dịch tiền mới. Cách cho phép thử lại phụ thuộc kết quả và phương thức thanh toán, nhưng yêu cầu nghiệp vụ là không thu trùng và phải đối soát được từng tác động.

Nếu giữ hàng hết hạn trong khi kết quả tiền đến muộn, việc mở lại trang không tự khôi phục hàng. Cần kiểm tra khả năng đáp ứng và chính sách đã công bố cho khoản thu đến muộn: tiếp tục nếu còn đủ điều kiện, hoặc xử lý không đáp ứng và khoản tiền liên quan. Không được lấy hàng đã cấp hợp lệ cho khách khác chỉ để làm cho màn hình cũ trông thành công.

Khi một lần mua đã chuyển thành đơn, giỏ ở thiết bị khác cần được trình bày như lựa chọn cũ hoặc giỏ mới theo chính sách. Không xóa các dòng mua thêm sau đó chỉ vì chúng trùng SKU với đơn vừa đặt. Việc dọn giỏ cần có căn cứ theo phiên bản và phần lựa chọn đã được dùng để tạo đơn.

## 8. Tiêu chí nghiệm thu cho hành trình đa thiết bị

Các tiêu chí sử dụng chính sách đã nêu trong bài. Trước khi triển khai thực tế phải thay các giả định bằng chính sách cửa hàng được xác nhận.

### AC1 — Không ghi đè từ bản cũ

**Given** A đọc G-52 bản 7 và B đã sửa thành bản 8, **When** A gửi thay đổi ảnh hưởng giỏ dựa trên bản 7, **Then** hệ thống phát hiện xung đột, không ghi đè bản 8 một cách âm thầm; A được xem bản hiện hành và lựa chọn tiếp theo.

### AC2 — Mã ưu đãi được đánh giá lại

**Given** giỏ hợp nhất làm thay đổi lượng hoặc nền tính tiền, **When** khách tiếp tục chốt, **Then** điều kiện G100 được tính trên giỏ kết quả; mã có trong giỏ nguồn không đồng nghĩa được giữ quyền dùng bất kể ngưỡng.

### AC3 — Hai thiết bị, một phiên chốt đơn

**Given** A và B đều có quyền tiếp tục C-52, **When** cả hai gửi lệnh hoàn tất cùng phiên, **Then** C-52 chỉ có một đơn nghiệp vụ được chấp nhận; không nhân lượng giữ hay nghĩa vụ thu vì hai lệnh đến từ hai thiết bị.

### AC4 — Chiếc cuối không được hứa hai lần

**Given** một SKU còn một chiếc khả dụng và hai lần mua độc lập cùng yêu cầu một chiếc, **When** xử lý giữ hàng, **Then** tổng giữ hợp lệ không vượt một; phiên thua được thông báo không đáp ứng theo chính sách, không báo đơn thành công chỉ vì giỏ từng lưu đủ hàng.

### AC5 — Hợp nhất gửi lại không tăng lượng lần hai

**Given** chính sách đã chọn cộng lượng khi hợp nhất nguồn X vào giỏ G và lần hợp nhất đó đã được chấp nhận, **When** cùng yêu cầu được gửi lại do mất phản hồi, **Then** trả lại kết quả hợp nhất đã có, không cộng thêm cùng lượng một lần nữa.

### AC6 — Đăng xuất không hủy giao dịch ngầm

**Given** T-52 đang xác minh và Lan đăng xuất ở A, **When** kết quả thu hợp lệ đến, **Then** hệ thống cập nhật T-52/O-52 theo quy tắc giao dịch; A không còn quyền thao tác riêng tư. Không coi đăng xuất là yêu cầu hủy đơn hay xóa nghĩa vụ hoàn.

### AC7 — Trả một phần trên thiết bị mới

**Given** O-52 đã giao đủ theo bản chốt 930.000 đồng, **When** Lan có quyền truy cập trên thiết bị mới và trả một Bình P được duyệt, **Then** tính hoàn 270.000 đồng theo đơn gốc; không dùng giỏ hiện tại hoặc giá hôm trả hàng để thay số đó.

### AC8 — Không lộ hồ sơ trên máy dùng chung

**Given** người trước đã đăng xuất và người sau bắt đầu một phiên khác, **When** mở giỏ hoặc đơn, **Then** không tự nối đơn, địa chỉ hoặc quyền thao tác của người trước vào người sau chỉ vì cùng thiết bị; quyền với hồ sơ cần được xác minh lại.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa |
|---|---|---|
| Mỗi thiết bị có một giỏ nhưng cùng gọi là giỏ tài khoản | Khách không biết đâu là lựa chọn có hiệu lực | Xác định hồ sơ chung hoặc nhiều giỏ rõ ràng, kèm quy tắc lựa chọn và tiếp tục |
| Cứ lấy bản có thời gian thiết bị mới nhất | Ghi đè bằng đồng hồ sai hoặc dữ liệu offline cũ | Dùng phiên bản được hệ thống chấp nhận và quy tắc xung đột có kiểm chứng |
| Hợp nhất bằng cách cộng mọi dòng trùng tên | Mua tăng lượng hoặc đổi biến thể, nhà bán mà không biết | So khớp đúng đặc điểm dòng; chốt cách xử lý lượng và cho khách xác nhận |
| Khôi phục giỏ kèm nguyên quyền ưu đãi và giữ tồn | Chốt giảm sai hoặc hứa hàng không còn | Kiểm tra lại điều kiện; giữ hàng thuộc đúng hồ sơ, không thuộc bản sao màn hình |
| Mỗi thiết bị tự tạo mã chống trùng là đủ | Cùng phiên chốt vẫn có thể thành hai đơn | Bảo vệ cả chuyển trạng thái của phiên chốt và việc gửi lặp từng yêu cầu |
| Xóa giỏ trên mọi thiết bị theo SKU sau khi đặt | Mất dòng khách vừa thêm cho lần mua mới | Xác định phần giỏ và phiên bản thực sự được dùng tạo đơn |
| Khách thoát trang thì coi thanh toán thất bại | Thu lại trong khi lần trước đang xử lý hoặc đã thành công | Đọc tiến độ giao dịch gốc, phân biệt lỗi hiển thị với kết quả tiền |
| Chỉ trừ lượng đã hoàn xong khi xét yêu cầu trả mới | Hai phiên cùng được nhận trả phần lượng còn đang xử lý | Tính cả lượng và tiền đã được dành cho yêu cầu còn hiệu lực; giải phóng khi yêu cầu bị từ chối hoặc hủy đúng quy tắc |

## Bài thực hành

### Bài 1 — Chọn kết quả khi hợp nhất có xung đột số lượng

Giỏ tài khoản có 1 chiếc áo SKU A-M của nhà bán S. Giỏ ẩn danh hiện tại có 2 chiếc cùng SKU và cùng nhà bán, cùng điều kiện tùy chỉnh. Chính sách cho khách chọn giữ lượng tài khoản hoặc cộng hai giỏ, nhưng phải hiển thị bản kết quả trước chốt. Giá 200.000 đồng/chiếc; mã giảm 10% cho tiền hàng từ 500.000 đồng, không có trần, không có phí hoặc ưu đãi khác.

Hãy tính tiền của hai lựa chọn, nêu nội dung cần cho khách xác nhận và mô tả kết quả nếu yêu cầu hợp nhất theo phương án cộng bị gửi lại.

### Bài 2 — Phiên điện thoại chốt giỏ cũ

A đang thấy một Bình P giá 300.000 đồng và một Túi Q giá 400.000 đồng. B đã đổi giỏ thành hai Bình P và một Túi Q. Mã G100 giảm 100.000 đồng cho tiền hàng từ 900.000 đồng, áp dụng cho cả hai dòng, không cộng mã khác; phân bổ giảm theo tỷ lệ giá trước giảm. Phí giao 30.000 đồng không nằm trong ngưỡng mã; không có thuế hoặc phí thêm. A bấm thanh toán, chưa có đơn hoặc giao dịch thu nào được tạo.

Hãy nêu kết quả hệ thống phải trả cho A trước khi thu tiền, bảng phân bổ của phiên bản mới và hai hành vi không được làm ngầm. Không giả định A chắc chắn đồng ý với lượng mới.

### Bài 3 — Cùng yêu cầu trả trên hai thiết bị

Một đơn đã giao 2 sản phẩm cùng dòng, mỗi sản phẩm thực trả 180.000 đồng; phí giao 20.000 đồng đã thực hiện và không hoàn. Chưa có hoàn tiền. Khách gửi yêu cầu R1 trả 1 sản phẩm ở A; R1 được chấp nhận và đang chờ hoàn. Ở B, khách gửi lại R1, rồi tạo R2 yêu cầu trả 2 sản phẩm. Mọi điều kiện trả khác đều được coi đã thỏa mãn; hệ thống phải kiểm soát lượng và tiền đã dành cho yêu cầu được chấp nhận đang xử lý.

Hãy xác định lượng còn có thể dành cho một yêu cầu mới, số tiền dành cho R1, cách xử lý bản gửi lại và kết quả của R2 theo lượng đề nghị. Nếu khách sửa thành yêu cầu mới trả sản phẩm còn lại thì tổng tiền hàng tối đa có thể hoàn là bao nhiêu? Tách tiền đã hoàn thực tế khỏi nghĩa vụ còn chờ.

### Bài 4 — Thiết kế luồng tiếp tục sau offline và mất phản hồi tiền

Minh có quyền với cùng giỏ tài khoản trên điện thoại A và máy tính B. A mất mạng khi đang thấy G-90 bản 3 có một X. B đã lưu G-90 bản 4 gồm hai X và một Y. X giá 400.000 đồng/chiếc, Y giá 200.000 đồng/chiếc. Mã M10 giảm 10% tiền hàng khi đạt 800.000 đồng, không có trần và áp dụng cả hai dòng; phân bổ theo giá trước giảm. Phí giao 20.000 đồng không tính vào ngưỡng hoặc nền giảm; không có phí, thuế hay mã khác.

Chính sách là phát hiện bản sửa cũ và yêu cầu khách xác nhận lại; một phiên chốt chỉ tạo một đơn. Sau khi A kết nối lại và xác thực hợp lệ, Minh đã xem rõ thay đổi, đồng ý bản 4 và tiếp tục C-90 mà B đang mở. A và B cùng gửi hoàn tất C-90 với hai mã yêu cầu khác nhau. Cửa hàng giữ đủ hai X và chiếc Y cuối cho C-90; giữ còn hiệu lực suốt thời gian xác minh tiền. Một yêu cầu thu được gửi nhưng hai màn hình chưa nhận kết quả. A đăng xuất; sau đó kết quả thu thành công tới hệ thống hai lần cho cùng giao dịch. Chưa giao hàng tại thời điểm nhận tin tiền.

Nhánh hậu mãi độc lập tiếp tục sau khi đã xác minh thu một lần và giao đủ: Minh đăng nhập hợp lệ trên thiết bị C, được duyệt trả một X. Không tính lại ưu đãi của hàng giữ lại; phí giao đã thực hiện không hoàn. Chưa có yêu cầu trả hoặc hoàn nào khác.

Hãy bàn giao: (a) bảng tiền theo dòng của bản 4 và tổng thu; (b) bảng trạng thái được phép cho C-90, lượng giữ, giao dịch thu và quyền của A sau đăng xuất; (c) bốn tiêu chí Given–When–Then bảo vệ bản cũ, hai lệnh hoàn tất, tin tiền lặp và đăng xuất; (d) tiền hoàn một X và số tiền khách còn thực chi sau khi hoàn thành. Chỉ rõ điều chưa thể kết luận về giao hàng từ kết quả thu tiền.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1:** Giữ lượng tài khoản nghĩa là 1 × 200.000 = **200.000 đồng**, chưa đạt ngưỡng mã. Cộng hai giỏ thành 3 chiếc, tiền trước giảm **600.000 đồng**, giảm **60.000 đồng**, còn **540.000 đồng**. Khách cần thấy SKU, biến thể, nhà bán, lượng sau hợp nhất và vì sao quyền giảm khác nhau; không chỉ thấy một tổng tiền mới. Cùng yêu cầu hợp nhất đã chấp nhận được gửi lại phải nhận kết quả cũ, không thành 5 chiếc. Việc chọn giữ lượng không tự xóa nguồn nào nếu chính sách chưa xác định cách xử lý nguồn sau lựa chọn.

**Bài 2:** A phải được thông báo bản đang thấy đã cũ, xem hai P và một Q với kết quả giá mới, sau đó xác nhận hoặc điều chỉnh. Bản mới: tiền hàng P 600.000, Q 400.000; G100 phân bổ 60.000 cho P và 40.000 cho Q; P trả 540.000, Q trả 360.000, cộng phí giao 30.000 thành **930.000 đồng**. Không được tự chốt bản cũ bằng cách ghi đè lượng B đã sửa, cũng không được tự thu 930.000 khi A chỉ vừa bấm từ một màn hình tổng 730.000. Nếu A không đồng ý, chưa có căn cứ tạo nghĩa vụ thu theo bản mới.

**Bài 3:** R1 chiếm **1 sản phẩm** và một nghĩa vụ hoàn **180.000 đồng** đang xử lý; chưa có dữ kiện đã hoàn thành nên tiền đã hoàn thực tế vẫn là **0**. Còn 1 sản phẩm có thể được xét dành cho yêu cầu mới. Gửi lại R1 trả tiến độ hiện có, không dành thêm một sản phẩm hoặc tạo khoản hoàn mới. R2 yêu cầu 2 sản phẩm vượt lượng còn lại nên phải bị từ chối hoặc được yêu cầu sửa theo chính sách; không âm thầm nhận cả hai. Nếu khách gửi yêu cầu mới hợp lệ cho 1 sản phẩm còn lại, tổng tiền hàng tối đa được hoàn cho cả hai yêu cầu là **360.000 đồng**, không phải 380.000 vì phí giao không hoàn. Chỉ tăng tiền đã hoàn khi có kết quả hoàn thành; các nghĩa vụ đang chờ vẫn phải được tính để chặn hoàn vượt.

**Bài 4:** Bản 3 chỉ có một X, tiền hàng 400.000 đồng, chưa đủ ngưỡng M10; không phải căn cứ thu cho bản 4. Bản 4 được tính như sau:

| Thành phần | Trước giảm | Giảm M10 | Khách trả |
|---|---:|---:|---:|
| Hai X | 800.000 | 80.000 | 720.000 |
| Một Y | 200.000 | 20.000 | 180.000 |
| Phí giao | 20.000 | 0 | 20.000 |
| **Tổng** | **1.020.000** | **100.000** | **920.000** |

| Điểm quan sát | Kết quả có căn cứ | Không được làm hoặc suy ra |
|---|---|---|
| A vừa kết nối lại với bản 3 | Kiểm quyền, phát hiện bản cũ, cho xem bản 4 trước khi chấp nhận | Không tự ghi bản 3 đè bản 4 hoặc thu theo lượng mới khi chưa có xác nhận |
| Hai thiết bị hoàn tất C-90 | Cùng một đơn được chấp nhận; giữ đúng hai X và một Y theo dữ kiện | Không tạo đơn hoặc giữ chiếc Y thứ hai chỉ vì hai mã yêu cầu khác nhau |
| Tiền đang xác minh và A đăng xuất | Tiếp tục theo dõi một giao dịch thu; A không còn quyền riêng tư của phiên đã đăng xuất | Không hủy đơn hoặc nhả giữ ngầm; không coi mất màn hình là thất bại tiền |
| Nhận hai thông báo thành công của cùng khoản thu | Ghi đã thu 920.000 đồng một lần, nối đúng đơn gốc | Không tăng thành 1.840.000 đồng, không tạo lần giao thứ hai; chưa có bằng chứng đã giao |

Bốn tiêu chí có thể viết:

1. **Given** A mang bản 3 trong khi hệ thống đã chấp nhận bản 4, **When** A kết nối và tiếp tục, **Then** bản 4 không bị ghi đè; khách thấy thay đổi và phải xác nhận trước chốt. Điều này bảo vệ lựa chọn được hệ thống chấp nhận mà không ép khách mua thêm.
2. **Given** A và B đều có quyền với C-90, **When** hai lệnh có mã riêng cùng hoàn tất phiên, **Then** chỉ một đơn và một lần giữ hai X, một Y được công nhận. Khóa chống lặp từng lệnh không thay thế bất biến chuyển đổi của C-90.
3. **Given** khoản thu của C-90 đã được ghi thành công 920.000 đồng, **When** thông báo cùng kết quả được gửi lại, **Then** trả hoặc ghi nhận tiến độ cũ mà không tăng số đã thu, tạo đơn hay nghĩa vụ giao trùng. Tiền thành công vẫn chưa chứng minh hàng đã giao.
4. **Given** A đã đăng xuất trong lúc tiền đang xác minh, **When** trang cũ gửi hành động riêng tư hoặc kết quả tiền tới hệ thống, **Then** từ chối hành động không còn quyền của A nhưng vẫn cập nhật giao dịch gốc theo bằng chứng hợp lệ. Đăng xuất là mất quyền phiên, không phải lệnh hủy mua.

Trong nhánh hậu mãi, mỗi X có tiền thực trả `720.000 / 2 = 360.000 đồng`. Một X được duyệt trả tạo nghĩa vụ hoàn **360.000 đồng**, không phải giá niêm yết 400.000 đồng. Chỉ khi hoàn thành, tiền thực chi còn **560.000 đồng** = 360.000 cho X giữ lại + 180.000 cho Y + 20.000 phí giao. Thiết bị C chỉ là kênh gửi yêu cầu; căn cứ hoàn vẫn là dòng của đơn được chốt từ bản 4.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng đăng nhập một tài khoản chưa đủ để gộp mọi giỏ của khách trên mọi cửa hàng hoặc thị trường?
2. Vì sao thời điểm sửa do điện thoại cung cấp không nên là căn cứ duy nhất để chọn bản giỏ được phép ghi đè?
3. Hai thiết bị tạo hai mã chống gửi lặp khác nhau khi hoàn tất cùng một phiên chốt. Vì sao kiểm từng mã vẫn có thể chưa bảo vệ được số đơn?
4. Vì sao đăng xuất hoặc đóng trang thanh toán không chứng minh khoản thu đã bị hủy hay thất bại?
5. Sau khi chốt đơn từ bản giỏ cũ, vì sao không nên xóa mọi dòng trùng SKU trong giỏ hiện tại trên các thiết bị?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Danh tính và phạm vi mua là hai điều kiện khác nhau.** Cùng người có thể mua ở cửa hàng, bên bán hoặc thị trường có giá, tiền tệ và quyền mua khác nhau. Chỉ nối những hồ sơ tương thích theo chính sách đã xác nhận; không dùng tài khoản làm lý do xóa các ranh giới đó.
2. **Đồng hồ thiết bị không chứng minh thứ tự thay đổi được chấp nhận.** Một bản offline cũ có thể mang giờ mới hơn hoặc đồng hồ sai. Phải đối chiếu phiên bản hiện hành và chính sách giải quyết xung đột, rồi cho khách xác nhận thay đổi ảnh hưởng giao dịch.
3. **Mỗi mã chỉ nhận diện lần gửi lại trong phạm vi của nó.** Hai mã khác nhau có thể đều là lệnh hợp lệ về hình thức nhưng cùng muốn chuyển một phiên chốt thành đơn. Cần thêm bất biến một kết quả đặt hàng cho phiên đó, không tự gộp mọi lần mua độc lập của cùng khách.
4. **Đó là sự kiện của kênh và quyền truy cập, không phải bằng chứng kết quả tiền.** Yêu cầu thu đã gửi vẫn có thể đang xử lý hoặc đã thành công. Hệ thống tiếp tục theo dõi giao dịch gốc; muốn hủy phải có hành động nghiệp vụ và kết quả xử lý riêng.
5. **SKU giống nhau không chứng minh lựa chọn hiện tại đã được mua.** Khách có thể vừa thêm lại SKU cho lần mua mới hoặc sửa lượng sau khi chốt. Dọn giỏ phải dựa vào phiên bản và phần lựa chọn đã chuyển đổi, tránh xóa ý định mới hoặc đưa đơn cũ trở lại để thu lần nữa.

</details>

## Checklist nghiệm thu

- [ ] Xác định giỏ thuộc ai, phạm vi cửa hàng nào và quyền của từng phiên trước khi cho tiếp tục hoặc hợp nhất.
- [ ] Phân biệt bản hiển thị trên thiết bị với giỏ hiện hành, bản tính đã xác nhận, phiên chốt, đơn và giao dịch tiền.
- [ ] Mỗi cách hợp nhất quy định rõ nhận diện dòng và cách xử lý lượng, mã ưu đãi, dòng không còn bán cùng nguồn đã chuyển thành đơn.
- [ ] Yêu cầu hợp nhất gửi lại không cộng lượng lần nữa; không chỉ dựa vào việc khóa nút trên giao diện.
- [ ] Bản sửa cũ hoặc hàng đợi offline được đối chiếu quyền và phiên bản; không ghi đè ngầm sau khi đổi tài khoản hoặc thay điều kiện mua.
- [ ] Thay đổi lượng, giá, ưu đãi hoặc phí được trình bày để khách xác nhận; bản tính cũ không tự cấp quyền giảm và giữ tồn mới.
- [ ] Hai lệnh từ hai thiết bị hoàn tất cùng một phiên chốt không tạo đơn, lượng giữ hoặc nghĩa vụ thu trùng; hai lần mua độc lập vẫn được phân biệt.
- [ ] Tranh chiếc cuối không làm tổng giữ hợp lệ vượt khả dụng; mở lại trang không tự gia hạn hoặc khôi phục phần giữ đã mất.
- [ ] Đăng xuất chặn quyền phiên cũ nhưng không hủy đơn ngầm; tiền chưa rõ tiếp tục được đối soát trên giao dịch gốc và xử lý kết quả lặp một lần.
- [ ] Trả từ thiết bị mới truy về dòng đơn đã chốt; xét cả lượng và tiền đang dành cho yêu cầu còn hiệu lực, không dùng giỏ mới hay giá mới để hoàn.

## 9. Ghi nhớ khi bàn giao yêu cầu

Hành trình đa thiết bị chỉ thực sự liên tục khi khách tiếp tục được đúng hồ sơ, thấy rõ những điều đã đổi và không bị yêu cầu tạo lại giao dịch chỉ vì mất màn hình. Giỏ có thể sửa; bản tính có điều kiện; phiên chốt đơn cần bảo vệ kết quả chuyển trạng thái; đơn, tiền và quyền hậu mãi phải giữ lịch sử riêng.

Với mỗi điểm chuyển thiết bị hoặc phiên, hãy chỉ rõ: ai được tiếp tục, dữ liệu nào là bản hiện hành, thay đổi nào cần khách xác nhận, lượng nào đã được giữ và nghĩa vụ tiền nào đang tồn tại. Những câu trả lời đó mới bảo vệ được chiếc cuối, khoản thu duy nhất và số tiền hoàn đúng cho từng dòng đơn hàng.

## Tài liệu tham khảo

1. [commercetools — Carts and Orders overview](https://docs.commercetools.com/api/carts-orders-overview). Tra cứu giỏ khách đăng nhập/ẩn danh, phạm vi cửa hàng và các lựa chọn hợp nhất để đặt câu hỏi về chính sách tiếp tục giữa phiên. Hành vi hợp nhất của nền tảng là ví dụ cụ thể, không phải quy tắc bắt buộc cộng lượng của mọi cửa hàng.
2. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests). Tra cứu phạm vi nhận diện yêu cầu gửi lại, kiểm nội dung và vòng đời khóa; dùng để phân biệt bảo vệ một thao tác với bất biến chỉ một đơn cho một phiên chốt. Không suy ra một khóa có hiệu lực vĩnh viễn hoặc bao trùm toàn bộ luồng nghiệp vụ.
3. [Stripe — Fulfill orders](https://docs.stripe.com/checkout/fulfillment). Tra cứu việc theo dõi kết quả thanh toán ngoài trang quay về và xử lý các lần gọi lặp, kể cả đồng thời, cho cùng Checkout Session. Dùng để rà tình huống khách đổi thiết bị, đóng trang hoặc mất mạng; không coi màn hình thành công là bằng chứng duy nhất của khoản thu hay giao hàng.
