# Xác định quyền xem đơn và yêu cầu hậu mãi của từng vai trò

> Trọng tâm là xác định một người được xem phần nào của đơn và được yêu cầu thay đổi quyền lợi nào, dựa trên quan hệ đã được kiểm chứng với giao dịch. Nguyên tắc cốt lõi: biết mã đơn, đã trả tiền hoặc đang nhận một kiện hàng không tự cấp toàn quyền với mọi dòng, mọi khoản tiền và mọi yêu cầu hậu mãi của đơn.

## Mục tiêu học tập

- Phân biệt quyền xem thông tin, quyền gửi yêu cầu, quyền quyết định và quyền thực hiện hậu mãi trong cùng một giao dịch thương mại điện tử.
- Lập ma trận quyền theo vai trò, dòng hàng, phần lượng, kiện giao và khoản tiền thay vì chỉ dùng một nhãn “chủ đơn”.
- Xác định kết quả khi người đặt, người trả tiền, người nhận hàng và nhân viên vận hành không phải cùng một người.
- Viết tiêu chí nghiệm thu cho liên kết đơn, yêu cầu gửi lại, tranh quyền trên cùng phần hàng và hoàn một phần đang xử lý.
- Tính và đối chiếu quyền hoàn mà không để người có quyền truy cập thay đổi giá đã chốt, lấy hàng đã được giữ hoặc tạo khoản hoàn trùng.

## 1. Quyền phải gắn với giao dịch và hành động cụ thể

Trong cửa hàng trực tuyến, câu hỏi “ai được xem đơn?” thường được trả lời quá sớm bằng một điều kiện: tài khoản đăng nhập trùng mã khách hàng. Điều kiện đó chưa xử lý được mua vãng lai, mua quà, nhờ thanh toán, nhiều người nhận, nhân viên chăm sóc khách hàng hoặc quyền được chia sẻ rồi thu hồi.

Một người có thể đồng thời giữ nhiều vai trò, nhưng mỗi quan hệ cần có căn cứ riêng. Nếu An đặt hàng, Minh thanh toán và Mai nhận một phần quà thì:

- An có quan hệ với ý định đặt mua và bộ điều kiện đã chấp nhận.
- Minh có quan hệ với giao dịch thanh toán đã thực hiện; điều đó không tự chứng minh Minh được đọc địa chỉ của mọi người nhận.
- Mai có quan hệ với phần lượng được giao cho Mai; điều đó không tự chứng minh Mai được hủy món còn lại của người khác.
- Nhân viên cửa hàng có thẩm quyền phục vụ một công việc, không trở thành người mua hoặc chủ sở hữu tiền của khách.

Bài học không quy định một chính sách duy nhất cho mọi cửa hàng. Bộ chính sách dưới đây là giả định học tập, phải được cửa hàng xác nhận trước khi đưa vào đặc tả. Cần giữ hai câu hỏi tách biệt:

1. **Có thẩm quyền làm việc này không?** Đây là quyết định về quyền của chủ thể trong một phạm vi.
2. **Việc này có đủ điều kiện nghiệp vụ không?** Đây là quyết định về trạng thái hàng, tiền, thời hạn và chính sách đã áp dụng cho giao dịch.

Người có quyền yêu cầu trả không có nghĩa mọi yêu cầu của họ đều được chấp nhận. Ngược lại, hàng đủ điều kiện trả không có nghĩa bất kỳ người biết mã hàng nào cũng có thể mở yêu cầu trên đơn đó.

### 1.1. Đơn vị của quyết định quyền

Một quyết định quyền có thể được mô tả bằng sáu thành phần:

| Thành phần | Câu hỏi nghiệp vụ cần trả lời | Ví dụ |
|---|---|---|
| Chủ thể | Ai đang thực hiện và được nhận diện bằng bằng chứng nào? | Tài khoản U-A của An; phiên nhận quà đã xác minh của Mai |
| Quan hệ | Chủ thể liên quan thế nào tới giao dịch này? | Người đặt O-208; người nhận phần giao D-M |
| Hành động | Xem, gửi yêu cầu, sửa, duyệt hay thực hiện điều gì? | Xem tiến độ kiện; yêu cầu trả 1 cốc; khởi tạo hoàn |
| Đối tượng/phạm vi | Quyền áp dụng tới đơn, dòng, phần lượng hay khoản tiền nào? | L1, một đơn vị được phân cho Mai; không phải cả L1 |
| Điều kiện hiệu lực | Quan hệ còn hiệu lực và giao dịch đang ở trạng thái nào? | Chia sẻ còn hiệu lực; hàng đã giao và chưa dành cho yêu cầu khác |
| Dữ liệu/kết quả được phép | Được thấy những trường nào và tạo thay đổi nào? | Thấy hướng dẫn trả; tạo hồ sơ chờ xét; không đổi nơi nhận tiền |

Không nên chỉ mô tả “role = RECEIVER được gọi trả hàng”. Cùng một người nhận có thể có quyền trên một kiện nhưng không có quyền trên kiện khác. Tương tự, một nhân viên được phân công xem vụ việc không nhất thiết có quyền duyệt hoặc gửi hoàn tiền.

### 1.2. Quyền đọc cũng có phạm vi

Xem một đơn không nhất thiết là xem toàn bộ đơn. Cần tách tối thiểu:

- **Thông tin thực hiện:** mặt hàng thuộc phần được giao, số lượng, mốc giao và yêu cầu bổ sung liên quan.
- **Thông tin thương mại:** giá đã chốt, ưu đãi, phí, tổng tiền và căn cứ tính hoàn.
- **Thông tin thanh toán:** bằng chứng khoản thu/hoàn liên quan và trạng thái tiền.
- **Thông tin liên hệ:** tên, địa chỉ, kênh liên hệ của người có liên quan.
- **Thông tin vận hành nội bộ:** phân công, ghi chú xử lý, quyết định và dữ liệu cần thiết cho nhân viên.

Một trang theo dõi cho người nhận có thể chỉ hiện “cửa hàng đang xử lý trả 1 cốc” mà không hiện tổng đơn và thông tin người trả tiền. Một phiếu thu cho Minh có thể xác nhận đã thu 950.000 đồng mà không đưa toàn bộ địa chỉ của Mai và Linh. Việc chọn trường phải dựa vào nhiệm vụ cần phục vụ, không dựa vào khả năng tiện tay trả về cả hồ sơ.

## 2. Tách bốn lớp quyền trong hậu mãi

Một luồng “trả hàng và hoàn tiền” thường chứa nhiều hành động khác nhau. Nếu gộp thành một quyền `RETURN_ORDER`, người nhận hàng có thể vô tình được quyền duyệt tiền hoặc nhân viên tiếp nhận có thể tự chuyển tiền.

| Lớp quyền | Ý nghĩa | Không được suy ra từ quyền này |
|---|---|---|
| Xem | Đọc trường được cho phép trong phạm vi giao dịch | Được thay đổi giao dịch hoặc đọc trường bị che |
| Khởi tạo yêu cầu | Đề nghị hủy, trả, đổi hoặc kiểm tra một vấn đề | Đề nghị đã được chấp nhận; hàng/tiền đã thay đổi |
| Quyết định | Chấp nhận hoặc từ chối yêu cầu theo thẩm quyền và căn cứ | Khoản hoàn đã được thực hiện thành công |
| Thực hiện | Làm tác vụ đã được duyệt: thu hồi hàng, ghi nhận nhận trả, gửi hoàn | Được đổi phạm vi, số tiền hoặc nơi hoàn ngoài quyết định |

Còn một lớp cần mô tả riêng là **theo dõi kết quả**. Người đã gửi yêu cầu cần có cách biết vụ việc đang ở đâu trong phạm vi được cho phép. Quyền theo dõi không tự cho phép sửa yêu cầu đang được duyệt hoặc xem yêu cầu của người nhận khác.

### 2.1. Hủy, trả và hoàn không dùng chung một bộ điều kiện

- **Yêu cầu hủy:** cần xác định phần lượng chưa được thực hiện tới mốc không thể hủy theo chính sách. Quyền hủy đơn không thể tự thu hồi kiện đã giao.
- **Yêu cầu trả:** cần gắn với dòng và phần lượng đã giao, điều kiện trả, lịch sử và lượng đang được dành cho yêu cầu khác.
- **Yêu cầu đổi:** cần xét cả quyền trả phần cũ và khả năng đáp ứng phần mới. Được gửi yêu cầu đổi không tự giữ được biến thể cuối.
- **Hoàn tiền:** cần có căn cứ tiền và quyết định hợp lệ. Được yêu cầu trả không đồng nghĩa được tùy chọn một tài khoản nhận tiền mới.

Đặc tả phải nêu kết quả khi chỉ một phần đạt điều kiện. Ví dụ An có quyền yêu cầu hủy hai dòng, nhưng dòng L1 đã bàn giao vận chuyển còn L2 chưa chuẩn bị: hệ thống đánh giá riêng từng phạm vi, không dùng một kết quả “có quyền” để hủy tất cả.

### 2.2. Một yêu cầu có thể do nhiều người cùng theo dõi

Người đặt có thể cần biết người nhận đã mở yêu cầu trả. Người trả tiền có thể cần biết khoản hoàn của giao dịch mình đã trả. Cửa hàng có thể cho phép những cách theo dõi đó, nhưng phải xác định rõ:

- Ai được thấy lý do, ảnh hoặc bằng chứng khách gửi?
- Ai chỉ thấy trạng thái tổng và khoản tiền liên quan?
- Người nhận khác có được biết có yêu cầu hay không?
- Nếu quyền chia sẻ bị thu hồi thì ai tiếp tục theo dõi nghĩa vụ đã phát sinh?

Không nên phát tán mọi chi tiết cho mọi vai trò chỉ để các bên “đồng bộ”. Cần cung cấp đúng phần thông tin giúp mỗi bên thực hiện trách nhiệm của mình.

## 3. Ma trận quyền theo vai trò và phạm vi

Ma trận sau là **chính sách giả định của cửa hàng Mộc** trong bài. Cửa hàng bán trực tiếp; An là người đặt, Minh trả qua cổng thanh toán, Mai và Linh nhận các phần hàng khác nhau. Mọi vai trò đều phải được xác minh trong đúng giao dịch.

| Vai trò đã xác minh | Được xem | Được gửi yêu cầu | Không được tự thực hiện |
|---|---|---|---|
| Người đặt An | Toàn bộ dòng và điều kiện thương mại của đơn; trạng thái tiền đã được phép hiển thị; thông tin giao do An cung cấp | Hủy phần đủ điều kiện; trả/đổi phần hàng đủ điều kiện; đề nghị sửa thông tin theo mốc cho phép | Duyệt yêu cầu của chính mình; tự ghi đã nhận trả; thay nguồn tiền đã thu hoặc chuyển khoản hoàn sang người khác |
| Người thanh toán Minh | Phiếu thu, giao dịch thu/hoàn của mình và mã đối chiếu cần thiết | Hỏi về khoản thu hoặc hoàn của mình, báo sự cố tiền | Hủy/đổi mọi mặt hàng chỉ vì đã thanh toán; xem địa chỉ không cần thiết; phủ quyết quyết định trả hợp lệ chỉ vì không phải người nhận |
| Người nhận Mai | Phần hàng phân cho Mai, địa chỉ giao của mình và tiến độ/yêu cầu hậu mãi trong phạm vi đó | Đề nghị trả/đổi phần đã nhận, chưa thuộc yêu cầu khác; báo nhận thiếu | Trả phần của Linh; xem toàn bộ ưu đãi/tổng tiền; tự duyệt hoàn hoặc đổi nơi nhận tiền |
| Người nhận Linh | Phần hàng và tiến độ của mình | Tương tự Mai nhưng chỉ trên phần của Linh | Mở yêu cầu đối với phần của Mai hoặc sửa yêu cầu của Mai |
| Người được chia sẻ quyền | Đúng trường và hành động ghi trong quyền chia sẻ còn hiệu lực | Chỉ hành động được chia sẻ cụ thể | Tự mở rộng quyền sang đơn khác, phần hàng khác hoặc cấp tiếp cho người khác |
| Nhân viên tiếp nhận được phân công | Dữ liệu cần cho vụ việc; trường nhạy cảm bị che nếu không cần | Tạo hồ sơ hỗ trợ từ đề nghị đã xác minh; bổ sung thông tin liên quan | Tự duyệt mọi đề nghị; tự đổi tổng hoàn; dùng thông tin liên hệ để nhận quyền của khách |
| Nhân viên duyệt được phân công | Hồ sơ và căn cứ cần thiết cho quyết định trên phạm vi được giao | Ra quyết định chấp nhận/từ chối trong thẩm quyền | Sửa giá bán gốc; tự coi việc duyệt là bằng chứng tiền đã về khách |
| Nhân viên/tác vụ thực hiện hoàn | Quyết định hoàn đã được duyệt, giao dịch nguồn và số còn được thực hiện | Gửi thực hiện đúng nghĩa vụ hoàn được duyệt | Đổi người thụ hưởng, tạo thêm nghĩa vụ do nhận tin lặp, tự duyệt khoản ngoài quyết định |

Ma trận không có nghĩa một người cần được nhận diện bằng tên hiển thị. Quyết định dùng định danh và quan hệ đã được kiểm chứng; tên chỉ giúp người vận hành đọc hồ sơ.

### 3.1. Tránh ba cách suy quyền sai

**Trùng email không phải bằng chứng đủ để nhận mọi đơn.** Một địa chỉ có thể là liên hệ nhận thông báo, địa chỉ dùng chung hoặc đã thay đổi chủ thể. Cần quy trình chứng minh quan hệ với đơn; chỉ sau đó mới xác định quyền theo vai trò.

**Cùng phiên trình duyệt không phải cùng chủ thể.** Sau khi An đăng xuất và Bình đăng nhập trên cùng máy, Bình không nhận các quyền của An. Trang đã mở cũng không phải một giấy phép cho hành động tiếp theo.

**Nhân viên tìm thấy hồ sơ không phải được toàn quyền.** Quyền tìm kiếm phục vụ tiếp nhận không đồng nghĩa quyền xem dữ liệu đầy đủ, duyệt yêu cầu hoặc thay đổi nơi hoàn. Nếu cần chuyển cấp, hồ sơ phải tới người có thẩm quyền thay vì dùng tài khoản của người khác để làm tiếp.

### 3.2. Khi một người có nhiều vai trò

Nếu Minh cũng được An chia sẻ quyền xem tiến độ của phần giao cho Mai, Minh có thể sử dụng các quyền riêng đã được cấp. Không vì vậy mà suy ra được thêm quyền xem địa chỉ của Linh hoặc đổi tiền hoàn.

Đặc tả cần nêu cách tổng hợp quyền theo chính sách. Trong bài này, mỗi hành động được cho phép khi có **ít nhất một quan hệ còn hiệu lực cho đúng hành động và phạm vi**, nhưng vẫn phải tuân thủ các ràng buộc của giao dịch và lệnh hạn chế hiện hành. Quyền trên một phần không mở rộng thành quyền toàn đơn. Nếu quy tắc có xung đột chưa được cửa hàng chốt, kết quả là chuyển xác minh/chuyển cấp, không mặc định chọn quyền rộng nhất.

## 4. Kiểm tra quyền ở cả đầu vào và lúc thực hiện

Việc ẩn một nút chỉ giúp hướng dẫn người dùng. Nó không đủ chứng minh giao dịch đã được bảo vệ. Đặc tả nghiệm thu phải xét cả trường hợp người dùng gửi lại yêu cầu cũ, dùng liên kết đã hết hiệu lực hoặc thay tham số dòng/phần lượng.

```mermaid
flowchart TD
    A["Nhận yêu cầu xem hoặc hậu mãi"] --> B["Xác minh chủ thể và quan hệ với giao dịch"]
    B --> C{"Có quyền trên hành động và phạm vi?"}
    C -->|Không| D["Từ chối hoặc chuyển xác minh, không tiết lộ phần ngoài quyền"]
    C -->|Có| E["Đối chiếu phiên bản và trạng thái hàng, tiền"]
    E --> F{"Đủ điều kiện nghiệp vụ và lượng còn được yêu cầu?"}
    F -->|Không| G["Trả kết quả có căn cứ trong phạm vi được xem"]
    F -->|Có| H["Ghi nhận một yêu cầu gắn đúng dòng và phần lượng"]
    H --> I["Người có thẩm quyền xét và quyết định"]
    I --> J["Kiểm tra quyền thực hiện và phần nghĩa vụ chưa hoàn tất"]
    J --> K["Thực hiện hàng hoặc tiền theo quyết định đã duyệt"]
    K --> L["Cập nhật bằng chứng, hiển thị theo quyền của từng vai trò"]
```

### 4.1. Các điểm cần quyết định lại

| Điểm xử lý | Điều cần kiểm chứng | Ví dụ rủi ro nếu chỉ kiểm tra lúc mở trang |
|---|---|---|
| Mở trang chi tiết | Chủ thể có quyền đọc trường nào của đơn hiện tại | Mai thấy cả địa chỉ Linh khi dùng liên kết giao quà |
| Gửi yêu cầu | Chủ thể còn quyền, đúng phạm vi và phiên bản | Quyền chia sẻ đã bị thu hồi nhưng trang cũ vẫn gửi hủy |
| Sửa/bổ sung yêu cầu | Người thao tác có quyền với hồ sơ này và trường được sửa | Người trả tiền sửa lý do nhận thiếu của người nhận |
| Xét duyệt | Người duyệt có thẩm quyền, căn cứ còn hợp lệ và lượng chưa bị dành cho hồ sơ khác | Hai nhân viên duyệt cùng một chiếc do đọc số dư cũ |
| Thực hiện | Có quyết định hợp lệ, đúng nghĩa vụ, số còn phải làm và giao dịch nguồn | Nhận lại thông báo duyệt làm gửi thêm khoản hoàn |
| Xem kết quả | Quan hệ hiện hành và trường được phép hiển thị | Người đã bị thu hồi quyền vẫn đọc ảnh hoặc liên hệ khách gửi mới |

### 4.2. Thu hồi quyền không xóa nghĩa vụ đã hợp lệ

Giả sử người được chia sẻ đã gửi một yêu cầu trả hợp lệ, sau đó An thu hồi quyền chia sẻ:

- Không cho người đó gửi thêm hành động ngoài quyền hiện tại chỉ vì họ là người tạo hồ sơ.
- Không tự xóa lịch sử yêu cầu hoặc đảo quyết định đúng chỉ để làm hồ sơ “khớp quyền”.
- Phải chốt ai được tiếp tục xem/theo dõi và ai xử lý phần việc còn mở.
- Nếu đã có nghĩa vụ hoàn được duyệt hợp lệ thì việc hoàn tiếp tục theo quy trình của cửa hàng, không tự biến mất vì thay đổi người truy cập.

Cần tách quyền **của tác nhân đang thao tác** khỏi căn cứ **của nghĩa vụ đã phát sinh**. Một tác vụ hệ thống có thể thực hiện nghĩa vụ đã duyệt bằng thẩm quyền vận hành của nó; không được giả làm khách cũ hoặc mượn phiên đăng nhập đã hết hiệu lực.

### 4.3. Liên kết và mã tra cứu có phạm vi

Cửa hàng có thể dùng đường dẫn để khách vãng lai hoặc người nhận truy cập tiến độ. Đặc tả phải xác định liên kết phục vụ việc gì, phạm vi nào, có thể bị thu hồi không và khi cần chứng minh thêm thì chuyển sang luồng nào. Không đưa khóa hay thông tin bí mật thật vào tài liệu học tập.

Mã đơn trên hóa đơn hoặc nhãn kiện giúp tra cứu đối tượng, không phải bằng chứng được phép đọc mọi trường. Khi người không có quyền thử một mã khác, phản hồi không được vô tình xác nhận người đó đang dò đúng một đơn của người khác. Nội dung lỗi cụ thể phải được cửa hàng thiết kế sao cho khách hợp lệ có đường tiếp tục xác minh mà không làm lộ hồ sơ ngoài phạm vi.

## 5. Quyền hậu mãi phải bảo vệ cả phần lượng và phần tiền

Một đơn có hai chiếc cùng SKU vẫn có thể được giao cho hai người. Nếu chỉ kiểm tra quyền ở cấp dòng, Mai có thể được phép yêu cầu trả cả hai chiếc dù chỉ nhận một chiếc.

### 5.1. Từ dòng thương mại tới phần được phân quyền

Giả sử L1 gồm 2 cốc cùng loại. Có thể mô tả phần giao bằng bảng nghiệp vụ:

| Phân bổ | Dòng | Số lượng | Người nhận | Trạng thái |
|---|---|---:|---|---|
| D-M-1 | L1 | 1 | Mai | Đã giao |
| D-L-1 | L1 | 1 | Linh | Đã giao |

Bảng phân bổ không tự thay thế dòng thương mại. Cả hai phần vẫn dùng điều kiện giá và ưu đãi của L1 đã chốt. Nó giúp xác định quyền của người nhận, bằng chứng giao và phạm vi yêu cầu hậu mãi. Nếu cửa hàng không theo dõi từng đơn vị vật lý bằng mã riêng, vẫn phải có cách xác định phần lượng nào thuộc ai và đã được dành cho yêu cầu nào; không giả rằng hai yêu cầu khác mã luôn là hai chiếc khác nhau.

Quy tắc lượng trong chính sách ví dụ:

**Lượng còn có thể mở yêu cầu trả = lượng đã giao đủ điều kiện trong phạm vi − lượng đã trả/đã chốt xử lý trả − lượng đang được dành cho yêu cầu đang xét.**

Phải xác định các nhóm trạng thái không trừ chồng cùng một phần lượng. Khi yêu cầu chuyển từ đang xét sang chấp nhận, đó là chuyển trạng thái của cùng phân bổ, không phải trừ thêm lần nữa. Yêu cầu bị từ chối có thể nhả lượng đã dành nếu không còn căn cứ giữ, theo quy tắc đã chốt.

### 5.2. Không chỉ chặn trùng theo mã yêu cầu

Ba tình huống phải được xử lý khác nhau:

1. **Cùng người, cùng mã, cùng nội dung:** trả kết quả yêu cầu ban đầu, không tạo thêm giữ lượng hoặc khoản hoàn.
2. **Cùng mã nhưng nội dung khác:** phát hiện xung đột; không âm thầm sửa yêu cầu gốc hoặc nhận thêm phần lượng.
3. **Mã khác nhưng cùng phần hàng:** vẫn phải đối chiếu lịch sử và lượng đang được dành. Mã khác không tạo thêm quyền hoàn cho cùng một chiếc.

An và Mai đều có thể có quyền yêu cầu trên chiếc cốc của Mai. Đó là hai chủ thể đủ thẩm quyền, không phải hai lần được quyền trả chiếc đó. Bất biến nghiệp vụ nằm ở đối tượng và phần lượng, không chỉ ở người gửi.

### 5.3. Căn cứ tính hoàn không phụ thuộc người đang xem

Giá trị hoàn được xác định từ bản chốt và quyết định chính sách của giao dịch, không từ vai trò đang mở màn hình. Người đặt thấy giá 270.000 đồng, người nhận không thấy giá toàn đơn và nhân viên thấy bảng phân bổ đều đang thao tác trên **cùng một quyền lợi tiền**.

Một quyền xem rộng hơn không cho phép:

- Lấy giá niêm yết hiện tại để thay số hoàn đã tính theo giá gốc của đơn.
- Cộng thêm ưu đãi thành tiền được hoàn khi khách chưa trả khoản đó.
- Ghi đã hoàn khi mới duyệt hoặc mới gửi tác vụ.
- Đổi người nhận tiền vì người tạo yêu cầu trả khác người thanh toán.
- Bỏ qua khoản hoàn đang xử lý và gửi một khoản mới vì người khác hỏi lại.

Nếu người yêu cầu không được xem một số dữ liệu tài chính, cửa hàng phải chốt cách thông báo đủ để họ hiểu kết quả hậu mãi mà không mở rộng quyền đọc. Có thể báo trạng thái xử lý phần hàng và hướng người đặt/người trả tiền tới kênh đối chiếu phù hợp. Không nên biến việc che tiền thành lý do không ai có thể theo dõi nghĩa vụ hoàn.

## 6. Ví dụ hoàn chỉnh: ba vai trò, hai người nhận và một lần hoàn

### 6.1. Dữ kiện và chính sách giả định

Cửa hàng Mộc nhận đơn O-208:

- An dùng tài khoản U-A đặt quà, là người đã chấp nhận điều kiện mua.
- Minh thanh toán 950.000 đồng qua giao dịch PAY-208. Việc trả tiền được liên kết với đơn, không tự cấp quyền tài khoản người mua cho Minh.
- Mai nhận 1 cốc của L1 và 1 túi của L2. Linh nhận chiếc cốc còn lại của L1.
- Không có thuế hoặc khoản phải cộng thêm ngoài số liệu dưới đây.
- Mã giảm 100.000 đồng do cửa hàng tài trợ, phân bổ theo giá hàng trước giảm. Các đơn vị cùng dòng có điều kiện giá giống nhau.
- Chính sách cho phép An yêu cầu hậu mãi toàn đơn; Mai/Linh chỉ yêu cầu trên phần đã nhận của mình. Người nhận chỉ xem thông tin thực hiện cần thiết, không xem tổng tiền hoặc địa chỉ người nhận khác.
- Nếu chấp nhận trả một cốc, hoàn tiền hàng thực trả; không tính lại ưu đãi của hàng giữ lại và không hoàn phí giao đã thực hiện trong nhánh này.
- Khoản hoàn trả về giao dịch thanh toán nguồn. Người gửi yêu cầu không tự chọn một người thụ hưởng mới.

| Dòng | Hàng | Số lượng | Tiền trước giảm | Giảm phân bổ | Tiền hàng thực trả |
|---|---|---:|---:|---:|---:|
| L1 | Cốc xanh | 2 × 300.000 | 600.000 | 60.000 | 540.000 |
| L2 | Túi vải | 1 × 400.000 | 400.000 | 40.000 | 360.000 |
| Tổng hàng | | 3 | 1.000.000 | 100.000 | 900.000 |
| Phí giao phần cốc | | | 30.000 | 0 | 30.000 |
| Phí giao túi | | | 20.000 | 0 | 20.000 |
| **Tổng phải trả** | | | **1.050.000** | **100.000** | **950.000** |

Mỗi cốc có tiền hàng thực trả `540.000 / 2 = 270.000 đồng`. Phần lượng của Mai và Linh không làm nhân đôi giảm 60.000 đồng; mỗi chiếc nhận 30.000 đồng giảm đã phân bổ.

### 6.2. Nhật ký đầu-cuối và quyết định quyền

| Mốc | Sự kiện | Quyết định quyền và nghiệp vụ | Kết quả cần giữ |
|---|---|---|---|
| E1 | An xác nhận giỏ và hai người nhận | An được tạo đơn cho các địa chỉ đã cung cấp; chốt bản tiền và phần giao | O-208, L1/L2, phân bổ D-M-1/D-L-1 và phần túi của Mai |
| E2 | Giữ 2 cốc và 1 túi | Kiểm khả dụng và giữ đúng hàng; quyền xem của các vai trò không thay điều kiện giữ | Một tập phân bổ hàng gắn đơn, không giữ lại khi người nhận mở liên kết |
| E3 | Minh thanh toán | Ghi nhận PAY-208 thu đủ 950.000 sau khi có bằng chứng; không biến Minh thành người đặt | Một giao dịch thu, vai trò người thanh toán đã được liên kết |
| E4 | Hai phần giao được xác nhận hoàn tất | Cập nhật bằng chứng theo phần lượng; không chỉ dùng tổng nhãn đơn | Mai đã nhận 1 cốc + 1 túi; Linh đã nhận 1 cốc |
| E5 | Mai mở trang nhận quà | Xác minh đúng quan hệ nhận của Mai; chỉ trả trường được phép | Không lộ địa chỉ Linh, dữ liệu phương thức trả của Minh hoặc toàn bộ tổng đơn |
| E6 | Mai yêu cầu trả chiếc cốc mình nhận, mã R-M-1 | Mai có quyền trên D-M-1; kiểm lượng đủ điều kiện và chưa dành nơi khác | Yêu cầu đang xét, dành 1 cốc của Mai; chưa ghi đã trả hoặc đã hoàn |
| E7 | An gửi mã khác yêu cầu trả chính chiếc cốc đó | An có quyền gửi hậu mãi nhưng phần này đang thuộc R-M-1 | Không dành chiếc cốc lần hai; trả thông tin yêu cầu hiện có trong phạm vi An được xem hoặc chuyển hợp nhất xử lý theo chính sách |
| E8 | Nhân viên được phân công xác nhận đủ điều kiện và nhận trả | Chỉ người có thẩm quyền cập nhật bước tương ứng; không tự nhập hàng vào tồn bán được khi chưa kiểm tra | Đã nhận trả 1 cốc; còn phải xét khả năng tái bán riêng |
| E9 | Người duyệt chấp nhận hoàn | Dùng bản chốt và chính sách nhánh; không hoàn theo 300.000 niêm yết | Nghĩa vụ REF-208-1, 270.000 đồng, nguồn PAY-208 |
| E10 | Tác vụ gửi hoàn, kết quả chưa cuối | Được thực hiện đúng nghĩa vụ, không tạo nghĩa vụ mới | “Đang hoàn 270.000”, chưa phải “Đã hoàn” |
| E11 | Có xác nhận hoàn thành | Đối chiếu đúng giao dịch và số tiền, cập nhật một lần | Đã hoàn 270.000; tiền thu ròng 680.000 |
| E12 | Nhận lại thông báo hoặc Mai hỏi lại | Trả kết quả hiện có, không thực hiện thêm | Không có khoản hoàn thứ hai; lịch sử quan hệ và người thao tác vẫn truy vết được |

Ở E7, không phải An thiếu quyền với đơn. Yêu cầu bị chặn vì **phần lượng đã được dành cho một hồ sơ đang xử lý**. Thông báo cần phân biệt hai nguyên nhân, nhưng chỉ cung cấp những chi tiết người yêu cầu được xem.

### 6.3. Bảng đối soát cuối luồng

| Thành phần | Kết quả |
|---|---:|
| Tiền đã thu thành công | 950.000 đồng |
| Tiền đã hoàn thành công | 270.000 đồng |
| Tiền thu ròng sau hoàn | 680.000 đồng |
| Cốc Linh giữ lại | 270.000 đồng tiền hàng |
| Túi Mai giữ lại | 360.000 đồng tiền hàng |
| Phí giao không hoàn theo nhánh | 50.000 đồng |
| Kiểm tra độc lập phần khách còn chi | 270.000 + 360.000 + 50.000 = 680.000 đồng |

Phần hàng đã trả là chiếc thuộc Mai. Không ghi L1 chưa từng giao chiếc đó và không giảm phần đã nhận của Linh. Linh vẫn có thể gửi yêu cầu riêng cho cốc của mình nếu đủ điều kiện; không chặn mọi hậu mãi trên L1 chỉ vì L1 đã có một yêu cầu hoàn.

Minh được đối chiếu khoản thu 950.000 và khoản hoàn 270.000 của giao dịch mình trả theo chính sách ví dụ. Mai theo dõi tình trạng yêu cầu của mình; quyền đó không cho Mai chuyển 270.000 đồng sang một tài khoản khác. An thấy hồ sơ và số dư để quản lý cam kết của đơn.

### 6.4. Những quyết định thiết kế cần bàn giao

1. **Phân quyền theo phần lượng:** cùng L1 nhưng Mai không nhận quyền của Linh. Cần liên kết yêu cầu với D-M-1, không chỉ với `L1 + quantity = 1` mà không biết phần nào đã dành.
2. **Tách yêu cầu khỏi quyết định:** Mai tạo R-M-1 không đồng nghĩa hàng đã được chấp nhận trả hoặc tiền đã được duyệt hoàn. Nhân viên thực hiện từng bước bằng thẩm quyền riêng.
3. **Tách người yêu cầu và nguồn hoàn:** dòng tiền theo PAY-208, không theo tài khoản đang xem hồ sơ. Thông tin cần cho đối chiếu có thể được chia theo vai trò.
4. **Khống chế quyền lợi đang xử lý:** An và Mai có thể có quyền chồng nhau, nhưng tổng lượng và tiền dành cho cùng phần không được chồng. Khóa nhận diện yêu cầu không thay thế kiểm tra số dư nghiệp vụ.
5. **Bảo toàn bản chốt:** việc đổi địa chỉ liên hệ hoặc liên kết đơn vào tài khoản sau này không tính lại giảm giá, không giữ thêm cốc và không thay số tiền đã thu.

### 6.5. Các nhánh ngoại lệ độc lập

Các nhánh sau không cộng dồn vào kết quả E1–E12:

- **Mai dùng liên kết của mình để xem phần Linh:** hệ thống không trả phần ngoài quyền; không xác nhận chi tiết của Linh trong thông báo lỗi. Không dùng việc Mai biết mã đơn làm căn cứ mở rộng.
- **Minh yêu cầu hủy túi vì đã trả tiền:** cửa hàng hướng Minh tới phạm vi hỏi về tiền hoặc quy trình chứng minh/quyền bổ sung; không tự hủy L2 theo vai trò người thanh toán.
- **An thu hồi chia sẻ trong khi người được chia sẻ đang mở trang:** lượt gửi tiếp theo đánh giá quyền hiện hành. Lịch sử và nghĩa vụ đã hợp lệ được giữ để người có quyền tiếp tục xử lý.
- **Cửa hàng chỉ còn một cốc, hai người được An ủy quyền cùng đặt bằng hai yêu cầu độc lập:** cả hai đều có quyền đặt nhưng chỉ một yêu cầu được giữ chiếc cuối theo khả dụng. Quyền người dùng không làm tăng tồn. Yêu cầu thua nhận kết quả không đáp ứng; không được trả lời thành công chỉ vì vai trò hợp lệ.
- **REF-208-1 đã gửi nhưng chưa rõ kết quả:** không cấp thêm một khoản 270.000 vì người trả tiền và người nhận cùng hỏi. Giữ một nghĩa vụ đang theo dõi và đối chiếu kết quả nguồn.

## 7. Tiêu chí nghiệm thu theo vai trò và bất biến

### AC1 — Quyền xem bị giới hạn đúng phần giao

**Given** Mai chỉ có quan hệ nhận D-M-1 và phần túi của mình, **When** Mai mở chi tiết O-208 qua quyền đã xác minh, **Then** phản hồi chỉ chứa trường được phép cho hai phần đó; không có địa chỉ Linh, dữ liệu thanh toán không cần thiết hoặc đường mở toàn đơn ngoài quyền.

### AC2 — Người thanh toán không tự thành chủ đơn

**Given** Minh đã thanh toán PAY-208 nhưng chưa có quyền quản lý mua hàng, **When** Minh gửi yêu cầu hủy L2, **Then** không thay đổi trạng thái hàng hoặc cam kết của L2; hệ thống cung cấp đường xử lý phù hợp với quyền của Minh thay vì tự suy quyền từ khoản thu.

### AC3 — Quyền trên một đơn vị không thành quyền cả dòng

**Given** Mai nhận 1 trong 2 cốc và cốc còn lại thuộc Linh, **When** Mai yêu cầu trả 2 cốc, **Then** không tiếp nhận 2 cốc như một yêu cầu hợp lệ trong phạm vi Mai. Hệ thống cho Mai biết cần sửa phạm vi hoặc xử lý theo quy tắc đã công bố, không tự lấy phần Linh.

### AC4 — Gửi lại và yêu cầu khác mã không tăng quyền hoàn

**Given** R-M-1 đang dành chiếc cốc của Mai, **When** Mai gửi lại cùng mã/cùng nội dung hoặc An mở mã khác cho chính chiếc đó, **Then** không tạo thêm lượng đang xử lý hoặc nghĩa vụ hoàn trùng. Cùng mã nhưng thay nội dung phải được nhận diện là xung đột, không sửa ngầm yêu cầu gốc.

### AC5 — Thu hồi quyền có hiệu lực với thao tác tiếp theo

**Given** một quyền chia sẻ đã bị thu hồi sau lúc mở trang, **When** người được chia sẻ gửi thao tác hủy hoặc đọc thông tin mới, **Then** đánh giá quyền hiện hành và không cho phép ngoài quyền; hồ sơ hợp lệ cũ không bị xóa hoặc đổi tiền chỉ vì sự thu hồi.

### AC6 — Duyệt hoàn và hoàn thành là hai sự kiện

**Given** REF-208-1 được duyệt 270.000 và đang gửi tới cổng, **When** người có quyền xem hồ sơ, **Then** không hiển thị “Đã hoàn” trước bằng chứng hoàn thành; người không có quyền thay nơi nhận không thể sửa nơi hoàn qua thao tác xem/sửa yêu cầu.

### AC7 — Nhận tin lặp không làm hoàn tiền lần hai

**Given** REF-208-1 đã hoàn thành một lần, **When** kết quả hoàn hoặc thông báo duyệt được nhận lại, **Then** tổng hoàn thành công vẫn 270.000; tiền thu ròng vẫn 680.000; cốc của Linh và túi của Mai không bị tác động.

### AC8 — Hợp lệ về quyền vẫn phải tuân thủ tồn cuối

**Given** chỉ còn một cốc khả dụng và hai yêu cầu đặt độc lập đều có chủ thể được phép, **When** cả hai kiểm tra và giữ hàng, **Then** tổng giữ hợp lệ không vượt một; chỉ yêu cầu giữ thành công được chuyển tới bước tiếp theo theo chính sách. Gửi lại một yêu cầu đã xử lý không tạo thêm giữ.

### AC9 — Thẩm quyền vận hành không mở rộng căn cứ thương mại

**Given** nhân viên được phân công xử lý R-M-1, **When** nhân viên hoàn tất hồ sơ, **Then** chỉ hành động nằm trong thẩm quyền mới được ghi nhận; giá 300.000, giảm 30.000/chiếc và số hoàn 270.000 vẫn truy về bản chốt, không bị đổi thành giá hiện tại để tiện xử lý.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Biết mã đơn là được xem toàn bộ | Người nhận hoặc người ngoài đọc dữ liệu của chủ thể khác | Tách mã tra cứu khỏi bằng chứng quyền; trả trường theo quan hệ và phạm vi |
| Người trả tiền được hủy mọi hàng | Cam kết của người đặt/người nhận bị thay đổi ngoài quyền | Gắn quyền hỏi về tiền với giao dịch thanh toán; cấp quyền mua hàng riêng khi có căn cứ |
| Có quyền trả ở cấp dòng thì được trả mọi lượng | Người nhận một chiếc có thể mở trả cả hai | Theo dõi phân bổ theo người nhận và phần lượng đã/đang xử lý |
| Mỗi yêu cầu khác mã đều tạo một quyền hoàn mới | Hai người có quyền chồng nhau được hoàn cùng chiếc hai lần | Kiểm soát lượng, tiền và nghĩa vụ gốc ngoài kiểm tra mã gửi lại |
| Ẩn nút là đủ bảo vệ hành động | Trang cũ hoặc tham số bị đổi vẫn tác động ngoài quyền | Đặc tả kiểm tra quyền tại nhận yêu cầu và các bước quyết định/thực hiện |
| Thu hồi quyền là xóa yêu cầu đang xử lý | Mất lịch sử và bỏ quên nghĩa vụ hợp lệ với khách | Chặn hành động mới ngoài quyền nhưng bàn giao hồ sơ và nghĩa vụ còn mở |
| Nhân viên tiếp nhận cũng có thể tự duyệt và gửi hoàn | Một lần nhập nhầm trở thành thay đổi hàng/tiền không kiểm soát | Tách quyền xem, tiếp nhận, quyết định và thực hiện theo công việc |
| Hoàn về người gửi yêu cầu gần nhất | Tiền lệch khỏi giao dịch nguồn, dễ đổi người thụ hưởng | Cố định căn cứ nguồn tiền và chỉ xử lý ngoại lệ qua quy trình được phê duyệt |
| Quyền được xem giá cho phép sửa số hoàn | Bản chốt bị thay bởi dữ liệu hiện tại hoặc ý kiến người vận hành | Quyền đọc và sửa độc lập; tính tiền từ dữ kiện, phân bổ và quyết định hợp lệ |

## Bài thực hành

### Bài 1 — Lập ma trận cho một đơn mua quà

Hoa đặt O-301 gồm 1 đèn và 2 quyển sách, cung cấp địa chỉ cho cả hai người nhận. Nam thanh toán. Vân nhận đèn và 1 sách; Dũng nhận sách còn lại. Chính sách giả định: người đặt xem điều kiện thương mại toàn đơn, địa chỉ giao đã cung cấp và yêu cầu hậu mãi toàn bộ phần đủ điều kiện; người trả chỉ xem giao dịch thu/hoàn của mình; người nhận xem phần của mình, địa chỉ của mình và được đề nghị trả phần đã nhận. Chỉ nhân viên được giao mới quyết định chấp nhận và thực hiện từng bước hậu mãi.

Hãy lập bảng cho bốn người với bốn hành động: xem địa chỉ Dũng, xem tổng tiền đơn, yêu cầu trả đèn, yêu cầu trả sách của Dũng. Nêu rõ trường hợp nào chưa đủ quyền dù biết mã O-301. Không tự cấp thêm quyền cho Nam từ quan hệ thanh toán.

### Bài 2 — Đối chiếu hai yêu cầu trên cùng phần hàng

Đơn O-302 có 3 bình cùng loại, giá 200.000 đồng/chiếc, giảm 60.000 đồng cho dòng. Đã thu 565.000 đồng gồm 540.000 tiền hàng và 25.000 phí giao. Chính sách không hoàn phí giao trong nhánh trả một phần, không tính lại giảm của phần giữ lại. Hương đặt và trả tiền; Thảo nhận 1 bình, Hương nhận 2 bình.

Thảo có quyền yêu cầu trả bình mình nhận. R-T đã được chấp nhận, đang dành 1 bình và nghĩa vụ hoàn 180.000 đồng chưa có kết quả cuối. Hương mở R-H khác mã để trả chính bình Thảo đang xử lý, sau đó mở R-H2 cho 1 trong 2 bình mình nhận, đủ điều kiện theo dữ kiện.

Hãy xác định lượng còn có thể mở mới theo từng phần, cách xử lý R-H và R-H2, số tiền hoàn tối đa của hai phần được chấp nhận và tiền thu ròng khi cả hai nghĩa vụ hoàn thành. Nêu trạng thái tiền tại thời điểm chỉ mới duyệt, chưa hoàn thành. Không cộng cùng bình Thảo thành hai lần trả.

### Bài 3 — Quyền thay đổi trong lúc hồ sơ đang mở

An chia sẻ cho Bình quyền xem tiến độ và gửi yêu cầu trả trên L1 của O-303. Bình gửi R-B hợp lệ cho 1 chiếc; cửa hàng đã nhận hồ sơ nhưng chưa quyết định. Sau đó An thu hồi chia sẻ. Trang của Bình còn mở và gửi lệnh sửa R-B để đổi nơi hoàn sang thông tin Bình mới nhập. Chính sách giả định: chia sẻ không bao gồm quyền thay nguồn hoàn; thu hồi áp dụng ngay với lượt thao tác tiếp theo; nghĩa vụ đã phát sinh hợp lệ phải tiếp tục được người có quyền quản lý.

Hãy viết ba tiêu chí Given–When–Then cho lượt sửa, việc giữ lịch sử và cách tiếp tục xử lý hồ sơ. Phân biệt việc từ chối lượt thao tác mới với kết luận rằng yêu cầu trả ban đầu không hợp lệ. Không suy ra tiền đã được duyệt hoặc đã hoàn từ việc R-B được tiếp nhận.

### Bài 4 — Thiết kế nghiệm thu cho quyền đọc và hai nghĩa vụ hoàn

Huy đặt O-304 gồm 4 cốc cùng loại, 150.000 đồng/chiếc, giảm 60.000 đồng cho cả dòng và phí giao 30.000 đồng. Bảo thanh toán đủ một lần. Lan nhận 1 cốc, Thu nhận 3 cốc; tất cả đã giao. Chính sách giả định: giảm chia đều, không tính lại khi trả một phần, không hoàn phí giao; khoản hoàn về giao dịch Bảo đã trả. Huy xem điều kiện thương mại toàn đơn và có quyền yêu cầu trả phần đủ điều kiện; Bảo chỉ đối chiếu tiền của mình; Lan và Thu chỉ xem phần thực hiện của mình, không xem giá toàn đơn hoặc địa chỉ của nhau. Người duyệt và tác vụ gửi hoàn là hai thẩm quyền riêng.

R-L dành chiếc của Lan và được duyệt hoàn 135.000 đồng, đang gửi nhưng chưa có kết quả cuối. Huy dùng mã khác yêu cầu trả chính chiếc đó. R-T của Thu cho 2 trong 3 cốc được tiếp nhận và duyệt, chưa gửi hoàn. Không có khoản hoàn thành công nào khác. Trong ca này, quyền truy cập của Lan chỉ được cấp qua chia sẻ cụ thể, không có căn cứ cấp quyền độc lập nào khác; Thu vẫn có quyền đọc và yêu cầu trả phần mình còn hiệu lực. Sau đó hệ thống thu hồi chia sẻ của Lan; lịch sử R-L hợp lệ vẫn còn, nghĩa vụ hoàn không bị hủy.

Hãy bàn giao: (a) bảng gồm phạm vi đọc và hành động được phép cho Huy, Bảo, Lan, Thu và tác vụ gửi hoàn tại thời điểm này; (b) bảng lượng còn có thể mở yêu cầu mới theo người nhận, nghĩa vụ tiền và tiền thu ròng trước/sau khi cả hai hoàn thành; (c) ba tiêu chí Given–When–Then cho yêu cầu chồng của Huy, lượt truy cập mới của Lan và việc nhận lặp kết quả hoàn. Chỉ nêu dữ liệu cần cho từng vai trò; không cấp toàn quyền cho tác vụ chỉ vì nó thực hiện chuyển tiền.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1.** Theo chính sách đề bài, Hoa được xem địa chỉ đã cung cấp của Dũng và tổng tiền, có thể yêu cầu trả đèn hoặc sách của Dũng nếu phần đó đủ điều kiện. Nam không có quyền đọc hai trường đó hoặc yêu cầu trả hai phần chỉ từ vai trò thanh toán; Nam xem khoản thu/hoàn của mình. Vân không xem địa chỉ Dũng hoặc tổng tiền; Vân có thể yêu cầu trả đèn đã nhận nhưng không yêu cầu trả sách của Dũng. Dũng xem địa chỉ/tiến độ phần của mình, không xem tổng tiền, không yêu cầu trả đèn; có thể yêu cầu trả sách mình nhận. Mọi “có thể yêu cầu” vẫn cần kiểm tra trạng thái/điều kiện, không phải quyền tự duyệt. Biết mã đơn không mở rộng ma trận này.

Ma trận đầu ra cho Bài 1:

| Người | Xem địa chỉ Dũng | Xem tổng tiền đơn | Yêu cầu trả đèn | Yêu cầu trả sách của Dũng |
|---|---|---|---|---|
| Hoa | Có | Có | Có, nếu phần hàng đủ điều kiện | Có, nếu phần hàng đủ điều kiện |
| Nam | Không | Không từ vai trò thanh toán | Không | Không |
| Vân | Không | Không | Có, nếu phần hàng đủ điều kiện | Không |
| Dũng | Có, địa chỉ của mình | Không | Không | Có, nếu phần hàng đủ điều kiện |

**Bài 2.** Mỗi bình thực trả `(600.000 − 60.000) / 3 = 180.000 đồng`. Phần Thảo có 1 bình và đã dành cho R-T nên còn 0 bình có thể mở yêu cầu mới trong lúc R-T có hiệu lực. Phần Hương có 2 bình chưa dành theo dữ kiện, có thể mở R-H2 cho 1 bình; sau khi tiếp nhận đúng sẽ còn 1 bình chưa dành. R-H không tạo thêm quyền hoặc khoản hoàn cho bình Thảo; hướng Hương tới hồ sơ đang có trong phạm vi được xem, không tăng lượng xử lý. Nếu R-T và R-H2 đều được chấp nhận, tổng nghĩa vụ hoàn cho hai bình là `180.000 × 2 = 360.000 đồng`. Khi hoàn thành cả hai, tiền thu ròng `565.000 − 360.000 = 205.000 đồng`, gồm 180.000 tiền bình giữ lại và 25.000 phí giao. Nếu mới duyệt mà chưa có hoàn thành thì tiền đã hoàn thành công vẫn 0; theo dõi riêng khoản phải hoàn/đang hoàn 360.000 theo tiến độ thật, không gọi 205.000 là tiền thu ròng thực tế đã giảm. Mỗi nghĩa vụ cập nhật một lần khi có bằng chứng.

**Bài 3.** Tiêu chí thứ nhất: **Given** chia sẻ đã bị thu hồi và không từng cho quyền thay nguồn hoàn, **When** Bình gửi lệnh sửa, **Then** từ chối thay đổi ngoài quyền, không cập nhật nơi hoàn hoặc giả làm An. Tiêu chí thứ hai: **Given** R-B đã được tiếp nhận hợp lệ trước thu hồi, **When** quyền thay đổi, **Then** giữ lịch sử người gửi, phần lượng và tình trạng hồ sơ; không xóa hoặc coi tiếp nhận đồng nghĩa đã duyệt. Tiêu chí thứ ba: **Given** hồ sơ còn mở, **When** cửa hàng tiếp tục xét, **Then** người có thẩm quyền sử dụng dữ kiện, chính sách và căn cứ nguồn tiền của giao dịch để ra quyết định; An hoặc chủ thể còn quyền theo dõi phần kết quả được phép. Không dùng phiên Bình đã mất quyền để thực hiện nghĩa vụ và không bỏ quên hồ sơ vì người tạo không còn quyền mới.

**Bài 4.** Giá thực trả mỗi cốc là `(4 × 150.000 − 60.000) / 4 = 135.000 đồng`; tổng đã thu là `540.000 + 30.000 = 570.000 đồng`.

| Chủ thể | Phạm vi đọc tại thời điểm đánh giá | Hành động được phép và giới hạn |
|---|---|---|
| Huy | Điều kiện thương mại và hồ sơ hậu mãi toàn đơn theo chính sách | Đề nghị trả phần còn đủ điều kiện; không tạo hồ sơ thứ hai trên chiếc Lan đang được dành, không tự duyệt hoặc đổi nguồn hoàn |
| Bảo | Khoản thu 570.000 và tiến độ khoản hoàn liên quan tới giao dịch mình trả | Đối chiếu/hỏi về tiền; không từ đó được xem địa chỉ hai người nhận hoặc sửa yêu cầu trả của họ |
| Lan | Lượt truy cập mới bị đánh giá theo quyền hiện hành; dữ kiện không cấp một quyền độc lập nào còn hiệu lực | Không tiếp tục đọc/sửa qua chia sẻ đã thu hồi; không xóa R-L hoặc đảo nghĩa vụ hợp lệ chỉ vì mất quyền mới |
| Thu | Phần 3 cốc của mình, tình trạng R-T và phần lượng liên quan | Theo dõi R-T và đề nghị trả chiếc còn lại nếu đủ điều kiện; không xem phần Lan, tổng tiền hoặc tự gửi hoàn |
| Tác vụ gửi hoàn | Mã nghĩa vụ, quyết định được duyệt, giao dịch nguồn, số còn thực hiện và kết quả cần đối chiếu | Gửi đúng nghĩa vụ chưa được thực hiện; không đọc tùy tiện ảnh/lý do không cần thiết, tự duyệt, đổi số tiền hoặc chuyển nơi hoàn |

| Phạm vi | Lượng đã giao | Lượng đã dành cho hồ sơ có hiệu lực | Còn có thể mở mới theo dữ kiện |
|---|---:|---:|---:|
| Lan | 1 | 1 cho R-L | 0 |
| Thu | 3 | 2 cho R-T | 1 |

Mã mới của Huy không làm phần Lan tăng từ 1 thành 2. R-L tương ứng 135.000 đồng, R-T tương ứng `2 × 135.000 = 270.000 đồng`; tổng nghĩa vụ là **405.000 đồng**, trong đó 135.000 đang gửi và 270.000 đã duyệt nhưng chưa gửi. Tại điểm quan sát chưa có hoàn thành, tổng hoàn thành công vẫn **0**, tiền thu ròng vẫn **570.000 đồng**; không trừ khoản đã duyệt như tiền đã trả xong. Sau khi cả hai hoàn thành đúng một lần, tiền thu ròng là **165.000 đồng**, kiểm tra bằng 135.000 tiền cốc Thu giữ lại + 30.000 phí giao. Hai bình diện lượng và tiền chuyển trạng thái theo cùng hồ sơ, không trừ lượng đã dành lần nữa lúc duyệt hoặc lúc hoàn.

Ba tiêu chí có thể viết:

1. **Given** R-L đang dành chiếc của Lan và Huy có quyền hậu mãi toàn đơn, **When** Huy mở mã khác cho đúng chiếc này, **Then** không dành thêm lượng hoặc tạo thêm nghĩa vụ; cung cấp kết quả hồ sơ đang có trong phạm vi Huy được xem. Quyền của Huy hợp lệ nhưng số dư phần hàng không còn.
2. **Given** chia sẻ của Lan đã bị thu hồi, **When** trang cũ đọc dữ liệu mới hoặc gửi sửa R-L, **Then** đánh giá lại quyền và từ chối phần ngoài quyền hiện hành; vẫn giữ người tạo, quyết định và nghĩa vụ R-L để tác nhân còn thẩm quyền tiếp tục. Không suy từ quyền trước đây thành quyền đọc vĩnh viễn.
3. **Given** R-L hoặc R-T đã hoàn thành theo mã nghĩa vụ tương ứng, **When** nhận lại kết quả hoặc người dùng hỏi lại, **Then** chỉ trả/cập nhật cùng kết quả; sau cả hai hoàn thành, tổng hoàn vẫn 405.000, không vượt phần tiền của 3 cốc đã chấp nhận trả, không tác động chiếc Thu còn giữ. Tác vụ đối chiếu đúng nguồn và nghĩa vụ thay vì tạo lần chuyển tiền mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao xác minh danh tính thành công chưa đủ để cho một người xem mọi trường của đơn họ biết mã?
2. Một người đồng thời là người trả tiền và người được chia sẻ quyền xem tiến độ có được tự kết hợp hai vai trò thành quyền duyệt hoàn không? Vì sao?
3. Vì sao yêu cầu khác mã nhưng nhắm cùng phần hàng vẫn có thể bị chặn dù cả hai người gửi đều có thẩm quyền?
4. Thu hồi quyền của người tạo hồ sơ khác gì với hủy căn cứ của một nghĩa vụ hậu mãi đã được duyệt hợp lệ?
5. Vì sao tác vụ thực hiện hoàn cần biết số còn phải thực hiện, trong khi không nhất thiết cần được xem toàn bộ dữ liệu liên hệ và bằng chứng khách gửi?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Danh tính trả lời ai đang truy cập; quyền trả lời được làm gì với đối tượng nào.** Cần quan hệ với đúng đơn và quy tắc trường đọc. Một người nhận đã xác minh vẫn không được tự đọc địa chỉ người nhận khác hoặc tổng đơn nếu chính sách không cấp.
2. **Không.** Tổng hợp chỉ dùng những quyền thật sự đã cấp trong đúng hành động và phạm vi, không suy ra quyền mới từ việc có nhiều vai trò. Xem tiến độ và đối chiếu tiền đều không phải quyết định chấp nhận hoàn; quyền duyệt cần căn cứ riêng.
3. **Thẩm quyền không nhân đôi phần lượng.** Hai người có thể cùng được đề nghị trả một chiếc, nhưng chiếc đó đã được dành cho hồ sơ có hiệu lực thì không còn số dư để nhận thêm. Mã chống gửi lại và kiểm soát số dư giải quyết hai vấn đề khác nhau, phải dùng cả hai.
4. **Thu hồi thay đổi hành động truy cập mới của tác nhân, không tự xóa lịch sử hay nghĩa vụ đúng đã phát sinh.** Nếu muốn hủy hoặc điều chỉnh nghĩa vụ cần một căn cứ/quyết định nghiệp vụ tương ứng. Tác nhân còn thẩm quyền phải tiếp tục quản lý việc mở, không mượn phiên đã bị thu hồi.
5. **Số dư giúp thực hiện đúng một lần và không vượt quyết định; dữ liệu dư không giúp hoàn tốt hơn.** Tác vụ cần nối nghĩa vụ, nguồn và bằng chứng kết quả, nhưng chỉ đọc thêm trường thật sự phục vụ nhiệm vụ được cấp. Phạm vi tối thiểu giảm khả năng lộ thông tin và không biến quyền chuyển tiền thành quyền quản lý toàn đơn.

</details>

## Checklist nghiệm thu

- [ ] Mỗi vai trò được xác minh bằng quan hệ cụ thể với đơn, phần giao hoặc giao dịch tiền, không chỉ tên/email/mã đơn.
- [ ] Ma trận đọc nêu rõ trường được thấy và trường bị giới hạn cho từng phạm vi của người đặt, người trả và người nhận.
- [ ] Quyền xem, gửi yêu cầu, quyết định và thực hiện được đặc tả riêng, không suy lẫn từ một nhãn vai trò.
- [ ] Dòng nhiều người nhận có phân bổ phần lượng; yêu cầu của một người không lấy phần của người khác.
- [ ] Lượt đọc, sửa và thực hiện mới đều đánh giá quyền hiện hành; trang đang mở không giữ quyền đã bị thu hồi.
- [ ] Từ chối truy cập không tiết lộ chi tiết đơn/phần hàng ngoài quyền, đồng thời khách hợp lệ có đường xác minh phù hợp.
- [ ] Cùng mã/cùng nội dung trả kết quả gốc; cùng mã/khác nội dung bị phát hiện xung đột; khác mã/cùng phần lượng không tạo quyền lợi trùng.
- [ ] Số dư trả/hoàn tính cả phần đang được dành và không trừ chồng khi cùng hồ sơ chuyển trạng thái.
- [ ] Tiền hoàn nối về bản giá, ưu đãi, quyết định và giao dịch nguồn; người đang xem không tự đổi số tiền hoặc người thụ hưởng.
- [ ] Tách duyệt, đang gửi và hoàn thành bằng bằng chứng; thu hồi chia sẻ không bỏ quên nghĩa vụ đã hợp lệ hoặc làm hoàn lại khi nhận tin lặp.

## 8. Ghi nhớ khi bàn giao đặc tả

Một bảng vai trò chỉ có “xem đơn: có/không” chưa đủ cho giao dịch có nhiều người tham gia. Cần đi từ **chủ thể đã xác minh → quan hệ với giao dịch → hành động → phạm vi → điều kiện → kết quả được phép**. Tại mọi bước, quyền quyết định ai được làm việc gì; trạng thái hàng, tiền và chính sách quyết định việc đó có thể được chấp nhận hay không.

Bộ bàn giao tốt cần nối được ma trận trường đọc, ma trận hành động, phân bổ dòng/phần lượng, thẩm quyền nhân viên và lịch sử quyết định. Khi hai vai trò đều có quyền trên một chiếc, hệ thống vẫn chỉ có một chiếc và một quyền lợi tiền tương ứng. Khi thay tài khoản hoặc thu hồi chia sẻ, cam kết đã chốt không tự thay giá, tự nhả hàng hoặc tự biến mất. Khi khoản hoàn chưa rõ kết quả, thêm người hỏi không phải lý do tạo thêm khoản hoàn.

Đích cuối của phân tích là bảo đảm đúng người nhìn thấy đúng phần cần thiết, đúng người được gửi đề nghị, đúng người quyết định và đúng nghĩa vụ được thực hiện một lần. Nhờ đó quyền truy cập hỗ trợ hậu mãi mà không trở thành cách thay đổi hàng, tiền hoặc quyền lợi của người khác.

## Tài liệu tham khảo

1. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html). Tra cứu quyền tối thiểu, đánh giá quyền ở mỗi yêu cầu và kiểm soát theo quan hệ/thuộc tính; dùng để rà ranh giới trường đọc và hành động, không suy quyền từ định danh đối tượng.
2. [Shopify Help Center — Self-serve returns and cancellations](https://help.shopify.com/en/manual/fulfillment/managing-orders/returns/self-serve-returns). Đối chiếu cơ chế khách gửi yêu cầu từ trang trạng thái, cửa hàng xét chấp nhận/từ chối và điều kiện mặt hàng; đây là ví dụ nền tảng, không thay bộ chính sách chia vai trò giả định của bài.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds). Tra cứu hoàn một phần, nhiều khoản hoàn trong giới hạn khoản thu và kết quả hoàn đang chờ/thất bại; dùng để phân biệt nghĩa vụ được duyệt với bằng chứng thực hiện, không tự đồng nhất người gửi hậu mãi với người thụ hưởng.
