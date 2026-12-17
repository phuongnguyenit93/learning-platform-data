# Một yêu cầu chuyển tiền và những lần gửi lại cùng yêu cầu

Trong giao dịch ngân hàng, khách hàng có thể nhấn nút chuyển tiền nhiều lần, ứng dụng có thể gửi lại thông điệp khi mất kết nối, hoặc ngân hàng gửi lại lệnh sang hệ thống thanh toán khi chưa nhận được phản hồi. Nhiều lần gửi không nhất thiết là nhiều giao dịch. Nếu các lần gửi là cùng một chỉ thị chuyển tiền, ngân hàng phải nhận diện đó là một yêu cầu duy nhất và không tạo thêm lần ghi Nợ, ghi Có, giữ tiền hay thu phí.

Ngược lại, khách hàng có thể chủ động lập hai lệnh chuyển tiền riêng biệt, cùng tài khoản nguồn, cùng người thụ hưởng và cùng số tiền. Nếu mỗi lệnh có chỉ thị riêng và được xác nhận hợp lệ, đó là hai giao dịch độc lập. Ngân hàng phải kiểm tra số dư, hạn mức và quyền cho từng lệnh; không được tự gộp chúng chỉ vì nội dung giống nhau.

Nghiệp vụ cần phân biệt ba khái niệm:

- **Yêu cầu chuyển tiền:** chỉ thị kinh doanh do khách hàng tạo và xác nhận, có nội dung cụ thể về tài khoản nguồn, người thụ hưởng, số tiền, đồng tiền, phí và thời điểm.
- **Lần gửi (attempt):** một lần thông điệp của cùng yêu cầu được gửi từ kênh đến ngân hàng hoặc từ ngân hàng đến hệ thống thanh toán. Một yêu cầu có thể có nhiều lần gửi.
- **Giao dịch tài chính:** nghĩa vụ đã được ngân hàng chấp nhận để xử lý, có mã giao dịch, trạng thái, khoản giữ và/hoặc bút toán. Một yêu cầu hợp lệ chỉ tạo một giao dịch tài chính dù có nhiều lần gửi lại.

Nguyên tắc xuyên suốt là một chỉ thị duy nhất chỉ được thực hiện tài chính một lần. Mọi lần gửi lại phải tham chiếu cùng định danh yêu cầu và trả về trạng thái của giao dịch đã tồn tại. Hai chỉ thị độc lập phải có định danh riêng, được xử lý và đối soát riêng.

## 1. Vì sao một yêu cầu có thể được gửi nhiều lần

Các tình huống thường gặp:

| Tình huống | Điều khách hàng/kênh nhìn thấy | Điều có thể đã xảy ra tại ngân hàng |
|---|---|---|
| Khách hàng nhấn nút nhiều lần vì màn hình chậm | Nhiều lần bấm nút chuyển tiền. | Lệnh đầu có thể đã được tiếp nhận; các lần bấm sau có thể là gửi lại cùng chỉ thị. |
| Ứng dụng mất kết nối sau khi gửi | Không nhận được thông báo thành công/thất bại. | Ngân hàng có thể đã tạo giao dịch, giữ tiền hoặc ghi Nợ nhưng phản hồi chưa về. |
| Kênh hết thời gian chờ (timeout) | Hiển thị “không rõ kết quả”, “đang xử lý” hoặc lỗi kết nối. | Giao dịch có thể đang xử lý ở core banking hoặc hệ thống thanh toán. |
| Ngân hàng gửi lại thông điệp sang hệ thống thanh toán | Hệ thống nhận thấy nhiều thông điệp giống nhau. | Lần gửi sau là retry của cùng chỉ thị, không phải lệnh khách hàng mới. |
| Hệ thống thanh toán gửi lại thông báo trạng thái | Ngân hàng nhận nhiều bản tin về cùng giao dịch. | Cần cập nhật cùng giao dịch, không tạo bút toán mới theo từng bản tin. |
| Khách hàng chủ động tạo lệnh mới | Có hai lần xác nhận chuyển tiền riêng biệt. | Có thể là hai giao dịch hợp lệ, dù số tiền và người thụ hưởng giống nhau. |

Một lần gửi lại có thể xuất phát từ khách hàng, kênh số, ngân hàng gửi hoặc hệ thống thanh toán. Dù nguồn gửi lại khác nhau, định danh của chỉ thị gốc phải được giữ để ngân hàng biết các thông điệp thuộc cùng một nghĩa vụ tài chính.

Không thể kết luận một giao dịch bị gửi lại chỉ dựa vào việc hai lệnh có cùng tài khoản nguồn, số tiền, người thụ hưởng hoặc nội dung chuyển khoản. Đây cũng là những thuộc tính hoàn toàn có thể giống nhau ở hai giao dịch độc lập.

## 2. Định danh yêu cầu và khóa nhận diện chống trùng

Để nhận diện cùng một chỉ thị, ngân hàng cần có mã yêu cầu do kênh tạo hoặc khóa nhận diện được thỏa thuận giữa kênh và ngân hàng. Khóa này thường được gọi là idempotency key. Khóa giúp ngân hàng xác định lần gửi sau có phải là lần gửi lại của cùng yêu cầu hay là một chỉ thị mới.

Một khóa nhận diện cần được xác định trong phạm vi phù hợp, chẳng hạn:

- Chủ thể gửi hoặc mã khách hàng/kênh đã xác thực.
- Kênh hoặc ứng dụng tạo chỉ thị.
- Loại nghiệp vụ, ví dụ chuyển tiền nội bộ hay chuyển tiền liên ngân hàng.
- Mã yêu cầu duy nhất trong phạm vi kênh và thời hạn lưu trữ.

Ngân hàng phải quy định rõ phạm vi duy nhất của khóa. Nếu chỉ dùng một chuỗi mã ngắn mà không gắn với khách hàng/kênh/nghiệp vụ, có thể xảy ra trùng khóa giữa hai khách hàng hoặc hai loại giao dịch khác nhau. Ngược lại, nếu mỗi lần retry tạo một khóa mới, cơ chế nhận diện sẽ không còn phân biệt được cùng chỉ thị.

### 2.1. Phân biệt các mã trong giao dịch

| Mã | Mục đích | Có thay đổi khi gửi lại cùng yêu cầu không? |
|---|---|---|
| Mã yêu cầu/khóa nhận diện | Nhận diện chỉ thị gốc từ khách hàng/kênh. | Không. Các lần gửi lại phải dùng cùng mã. |
| Mã giao dịch ngân hàng | Nhận diện giao dịch đã được ngân hàng tạo và quản lý. | Không. Mọi lần retry trả về cùng mã giao dịch nếu yêu cầu đã được tiếp nhận. |
| Mã lần gửi | Theo dõi từng lần thông điệp được gửi/nhận. | Có thể khác để phân biệt các lần thử, nhưng phải liên kết với cùng mã yêu cầu/giao dịch. |
| Mã tham chiếu hệ thống thanh toán | Tra cứu giao dịch tại hệ thống hoặc ngân hàng bên ngoài. | Theo quy tắc của tuyến; các lần gửi lại phải được liên kết với chỉ thị gốc và không tạo nghĩa vụ mới ngoài ý muốn. |
| Mã bút toán | Truy vết từng dòng ghi Nợ/Ghi Có trong sổ. | Không tạo thêm bút toán tài chính cho cùng một lần thực hiện chỉ vì có thêm lần gửi. |

Mã yêu cầu không thay thế mã giao dịch và mã tham chiếu thanh toán. Một yêu cầu có thể có một mã giao dịch ngân hàng, nhiều mã lần gửi và một hoặc nhiều mã tham chiếu kỹ thuật theo tuyến; tất cả phải truy ngược về cùng chỉ thị gốc.

### 2.2. Nội dung phải gắn với khóa

Khi nhận lại một khóa đã tồn tại, ngân hàng cần so sánh nội dung nghiệp vụ của yêu cầu mới với yêu cầu đã lưu. Các thuộc tính quan trọng gồm:

- Tài khoản nguồn và chủ tài khoản.
- Người thụ hưởng, ngân hàng nhận và tài khoản đích.
- Số tiền, đồng tiền và loại chuyển tiền.
- Phí, thuế và bên chịu phí.
- Nội dung/mục đích chuyển tiền nếu thuộc dữ liệu chỉ thị.
- Ngày giá trị hoặc lịch thực hiện nếu khách hàng đã xác định.
- Phiên bản nội dung lệnh và các thông tin có ảnh hưởng đến nghĩa vụ tài chính.

Nếu cùng khóa và cùng nội dung, xử lý như retry. Nếu cùng khóa nhưng nội dung thay đổi, ngân hàng phải trả lỗi xung đột hoặc yêu cầu tạo chỉ thị mới theo quy trình. Không được dùng khóa cũ để thay tài khoản thụ hưởng, tăng số tiền hoặc đổi đồng tiền sau khi khách hàng đã xác nhận.

## 3. Quy tắc xử lý khi nhận cùng một yêu cầu nhiều lần

Khi nhận một yêu cầu có khóa đã tồn tại, ngân hàng tra cứu giao dịch gốc và trả trạng thái hiện có. Không khởi tạo lại các tác động tài chính.

| Trạng thái giao dịch gốc | Cách xử lý khi nhận retry | Tác động tài chính |
|---|---|---|
| Chưa được tiếp nhận/không có bản ghi | Có thể tiếp nhận yêu cầu lần đầu sau khi xác thực khóa và nội dung. | Chỉ tạo một giao dịch. |
| Đang kiểm tra | Trả mã giao dịch và trạng thái đang kiểm tra. | Không tạo thêm lần kiểm tra tài chính, khoản giữ hay bút toán. |
| Chờ phê duyệt | Trả trạng thái chờ phê duyệt. | Không tạo lệnh thứ hai hoặc yêu cầu phê duyệt trùng. |
| Đã giữ tiền | Trả trạng thái đã giữ tiền/đang xử lý. | Không giữ thêm tiền hoặc hạn mức lần hai. |
| Đã ghi Nợ, chờ kết quả thanh toán | Trả trạng thái chờ xác nhận và mã tham chiếu. | Không ghi Nợ lần hai, không thu phí lần hai. |
| Đã hoàn tất | Trả kết quả và mã giao dịch cũ. | Không ghi Nợ/Ghi Có hoặc thu phí lần hai. |
| Bị từ chối cuối cùng | Trả lại cùng kết quả từ chối và lý do. | Không tự chạy lại lệnh với cùng khóa như một giao dịch mới. |
| Đã hủy hợp lệ | Trả trạng thái đã hủy. | Không tạo lại khoản giữ hoặc bút toán. |
| Đang hoàn trả/tra soát | Trả trạng thái xử lý hoàn trả/tra soát. | Không tạo lệnh thay thế hoặc hoàn tiền lần hai. |

Nếu yêu cầu đã kết thúc bằng từ chối cuối cùng do không đủ số dư, sai thông tin hoặc không đủ quyền, lần retry cùng khóa phải trả lại kết quả đã ghi nhận. Nếu khách hàng muốn sửa thông tin hoặc thực hiện lại sau khi điều kiện thay đổi, đó là một chỉ thị mới cần khóa mới và xác nhận mới. Quy tắc này ngăn việc một chỉ thị đã bị từ chối tự động trở thành một giao dịch khác khi trạng thái tài khoản thay đổi sau đó.

Nếu yêu cầu đang xử lý, ngân hàng phải cung cấp trạng thái đang xử lý thay vì trả lỗi chung khiến khách hàng tưởng lệnh chưa được nhận. Trạng thái phải đủ để khách hàng tra cứu mà không tạo thêm lệnh.

## 4. Cùng khóa nhưng nội dung khác nhau

Một khóa nhận diện chỉ đại diện cho một nội dung chỉ thị. Nếu khách hàng hoặc kênh gửi lại cùng khóa nhưng thay đổi số tiền, tài khoản nguồn, tài khoản thụ hưởng hoặc đồng tiền, đây không còn là retry hợp lệ của cùng nội dung.

Ví dụ:

| Lần nhận | Khóa | Nội dung | Kết quả mong đợi |
|---|---|---|---|
| 1 | K-1001 | Chuyển 2.000.000 VND từ A đến B. | Tiếp nhận và tạo giao dịch T-9001. |
| 2 | K-1001 | Chuyển 2.000.000 VND từ A đến B. | Trả giao dịch T-9001; không tạo giao dịch mới. |
| 3 | K-1001 | Chuyển 3.000.000 VND từ A đến B. | Từ chối xung đột khóa/nội dung; không tăng số tiền của T-9001. |
| 4 | K-1002 | Chuyển 3.000.000 VND từ A đến B. | Đây là chỉ thị mới; kiểm tra lại số dư, quyền và hạn mức. |

Ngân hàng không được chọn tùy ý nội dung đầu tiên hay nội dung cuối cùng để thực hiện khi cùng khóa có dữ liệu mâu thuẫn. Cần trả lỗi xung đột có thể tra cứu, giữ nguyên giao dịch gốc và yêu cầu khách hàng lập chỉ thị mới nếu muốn thay đổi.

## 5. Phân biệt retry với hai lệnh hợp lệ cùng trừ một tài khoản

Đây là điểm nghiệp vụ quan trọng nhất. Hai lệnh có thể giống nhau hoàn toàn về tài khoản nguồn, người thụ hưởng, số tiền, đồng tiền và nội dung, nhưng vẫn là hai giao dịch riêng nếu khách hàng chủ động xác nhận hai chỉ thị khác nhau.

### 5.1. Một lệnh gửi lại nhiều lần

Khách hàng A có tài khoản VND và yêu cầu chuyển 2.000.000 đồng cho B. Ứng dụng không nhận được phản hồi nên gửi lại cùng yêu cầu ba lần với cùng khóa K-1001.

- Ngân hàng chỉ tạo một giao dịch T-9001.
- Nếu cần giữ tiền, chỉ giữ 2.000.000 đồng một lần.
- Khi hạch toán, chỉ ghi Nợ tài khoản A 2.000.000 đồng một lần.
- Chỉ ghi Có tài khoản B 2.000.000 đồng một lần nếu giao dịch nội bộ và không có phí/khấu trừ.
- Chỉ thu phí dịch vụ một lần theo biểu phí.
- Cả ba lần gửi đều nhận lại mã T-9001 và trạng thái hiện tại.

### 5.2. Hai lệnh hợp lệ độc lập

Khách hàng A chủ động lập hai lệnh riêng, mỗi lệnh chuyển 2.000.000 đồng cho B, với hai khóa khác nhau K-1001 và K-1002. Nếu cả hai lệnh được xác nhận, đủ quyền, đủ hạn mức và đủ số dư, ngân hàng thực hiện hai giao dịch:

- Tạo hai mã giao dịch riêng.
- Mỗi giao dịch giữ tiền/ghi Nợ riêng.
- Tổng ghi Nợ A là 4.000.000 đồng cộng các khoản phí mà A chịu.
- B nhận tổng cộng 4.000.000 đồng nếu cả hai giao dịch ghi Có đủ và không có khoản khấu trừ.
- Mỗi giao dịch có trạng thái, chứng từ và phí riêng.

### 5.3. Bảng phân biệt

| Tiêu chí | Retry cùng lệnh | Hai lệnh độc lập |
|---|---|---|
| Ý chí khách hàng | Một chỉ thị, được gửi lại do chưa rõ phản hồi. | Hai chỉ thị được khách hàng xác nhận riêng. |
| Khóa nhận diện | Cùng khóa. | Khác khóa. |
| Mã giao dịch | Một mã giao dịch. | Hai mã giao dịch. |
| Số lần giữ tiền | Một lần cho cùng nghĩa vụ. | Mỗi lệnh có khoản giữ riêng nếu cần. |
| Số lần ghi Nợ | Một lần. | Hai lần nếu cả hai lệnh được thực hiện. |
| Số lần ghi Có người nhận | Một lần cho cùng nghĩa vụ. | Hai lần theo từng lệnh. |
| Phí | Thu một lần cho cùng dịch vụ. | Có thể thu riêng cho mỗi dịch vụ theo biểu phí. |
| Đối soát | Các lần gửi liên kết cùng giao dịch gốc. | Đối soát từng mã giao dịch riêng. |

Không gộp hai lệnh riêng chỉ vì giống số tiền và người nhận. Cũng không tách một lệnh thành nhiều giao dịch chỉ vì hệ thống nhận nhiều lần gửi.

## 6. Tác động đến số dư khả dụng, khoản giữ và hạn mức

Khi một lệnh được tiếp nhận, ngân hàng có thể giữ tiền hoặc hạn mức trước khi ghi sổ. Việc retry phải không tạo thêm khoản giữ cho cùng nghĩa vụ.

Ví dụ tài khoản A có số dư sổ cái 5.000.000 đồng và số dư khả dụng 5.000.000 đồng. A chuyển 2.000.000 đồng, phí 5.000 đồng. Ngân hàng giữ tổng 2.005.000 đồng trong lúc chờ xử lý:

| Thành phần | Trước lệnh | Sau khi giữ một lần | Nếu retry bị xử lý sai thành lần giữ thứ hai |
|---|---:|---:|---:|
| Số dư sổ cái | 5.000.000 | 5.000.000 | 5.000.000 |
| Khoản giữ | 0 | 2.005.000 | 4.010.000 |
| Số dư khả dụng | 5.000.000 | 2.995.000 | 990.000 |

Kết quả đúng là số dư khả dụng còn 2.995.000 đồng. Nếu retry tạo khoản giữ thứ hai, ngân hàng đã khóa tiền vượt nghĩa vụ thực tế dù chưa ghi Nợ. Khi giao dịch hạch toán, khoản giữ phải được chuyển đổi/giải phóng đồng thời để số dư khả dụng không bị trừ hai lần.

### 6.1. Hạn mức giao dịch

Nếu hạn mức ngày là 10.000.000 đồng và khách hàng gửi lại cùng lệnh 2.000.000 đồng ba lần, hạn mức chỉ sử dụng 2.000.000 đồng cho giao dịch đó, không phải 6.000.000 đồng. Nếu khách hàng chủ động tạo hai lệnh riêng 2.000.000 đồng, hạn mức sử dụng là 4.000.000 đồng nếu cả hai được chấp nhận.

Hạn mức phải tính cả giao dịch hoàn tất và khoản giữ/đang chờ theo chính sách. Khi retry cùng khóa, không tăng tổng đã sử dụng. Khi lệnh bị từ chối hoặc hủy hợp lệ, khoản giữ hạn mức được giải phóng đúng một lần.

### 6.2. Giao dịch đồng thời

Nếu hai lần gửi cùng khóa đến gần như đồng thời, chỉ một lần được quyền tạo giao dịch và giữ tiền. Lần còn lại phải nhận trạng thái của giao dịch đang được tạo hoặc đã tạo. Nếu hai khóa khác nhau đến đồng thời, đó là hai chỉ thị độc lập; ngân hàng phải kiểm tra số dư và hạn mức sao cho tổng nghĩa vụ không vượt khả năng chi trả.

## 7. Tác động đến bút toán và số dư tài khoản

Retry cùng lệnh không tạo bút toán mới. Khi giao dịch gốc được hạch toán, các dòng ghi Nợ/Ghi Có chỉ xuất hiện một lần cho nghĩa vụ đó.

Ví dụ chuyển nội bộ 2.000.000 đồng, phí 5.000 đồng do A chịu:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng A | 2.005.000 |  |
| Tiền gửi phải trả khách hàng B |  | 2.000.000 |
| Thu nhập phí dịch vụ |  | 5.000 |
| **Tổng** | **2.005.000** | **2.005.000** |

Nếu cùng lệnh được gửi lại ba lần, bảng bút toán trên vẫn chỉ được ghi nhận một lần. Nếu ngân hàng tạo ba giao dịch độc lập sai do không nhận diện retry, A có thể bị ghi Nợ 6.015.000 đồng và B được ghi Có 6.000.000 đồng; phần sai lệch này không thể giải quyết bằng cách chỉ sửa trạng thái hiển thị. Cần xác định bút toán trùng, liên kết giao dịch gốc và thực hiện hoàn/đảo theo quy trình.

Với chuyển tiền liên ngân hàng, ngân hàng gửi có thể ghi Nợ khách hàng và ghi Có khoản phải trả thanh toán. Retry không được tạo thêm khoản phải trả hoặc gửi thêm một lệnh thanh toán độc lập. Nếu hệ thống thanh toán đã nhận lệnh nhưng phản hồi bị mất, ngân hàng phải tra cứu mã tham chiếu trước khi quyết định gửi lại theo quy tắc của tuyến.

## 8. Phí và các khoản thu liên quan

Một yêu cầu chuyển tiền có thể phát sinh phí giao dịch, phí kênh, thuế trên phí hoặc phí bên thứ ba. Retry cùng yêu cầu không được tính phí dịch vụ lần thứ hai chỉ vì có thêm lần gửi.

| Trường hợp | Quy tắc phí |
|---|---|
| Retry khi giao dịch đang xử lý | Không tạo khoản phí mới; giữ nguyên phí đã tính/đã thu của giao dịch gốc. |
| Retry sau khi giao dịch hoàn tất | Trả trạng thái và biên nhận cũ; không thu phí lần nữa. |
| Retry sau khi giao dịch bị từ chối cuối cùng | Trả lại kết quả từ chối; phí chỉ áp dụng nếu điều khoản cho phép thu phí xử lý cho sự kiện đã phát sinh. |
| Lệnh mới có khóa khác | Tính phí riêng theo biểu phí nếu lệnh được chấp nhận và dịch vụ phát sinh. |
| Lệnh bị hủy trước khi cung cấp dịch vụ | Hoàn/không thu phí theo điều khoản; không tạo thêm phí do retry. |
| Giao dịch đã hạch toán rồi được hoàn | Xử lý hoàn phí và thuế theo căn cứ; tạo bút toán điều chỉnh liên kết giao dịch gốc. |

Nếu phí đã bị thu hai lần do retry bị xử lý sai, ngân hàng phải đối chiếu mã yêu cầu, mã phí và bút toán. Khoản thu thừa được hoàn/điều chỉnh bằng giao dịch mới có tham chiếu; không xóa dòng phí gốc.

## 9. Xử lý timeout và kết quả chưa rõ

Timeout không đồng nghĩa giao dịch thất bại. Ngân hàng có thể đã nhận lệnh hoặc ghi Nợ nhưng phản hồi chưa đến kênh. Vì vậy, trạng thái cần được chia rõ:

| Tình trạng thực tế | Thông tin nên trả cho khách hàng | Hành động nghiệp vụ |
|---|---|---|
| Chưa nhận được lệnh | Chưa ghi nhận yêu cầu. | Khách hàng có thể gửi lệnh; nếu chưa có mã yêu cầu, hướng dẫn tạo chỉ thị. |
| Đã nhận, chưa xử lý | Đã tiếp nhận, đang chờ xử lý. | Giữ nguyên mã yêu cầu; không tạo giao dịch mới. |
| Đã giữ tiền, chưa hạch toán | Đang xử lý; số tiền đã tạm giữ nếu sản phẩm cho phép hiển thị. | Tra cứu giao dịch gốc và giữ tiền một lần. |
| Đã ghi Nợ, chưa có phản hồi cuối | Đã ghi nhận ghi Nợ, đang chờ kết quả thanh toán. | Tra cứu mã tham chiếu; không ghi Nợ lần hai. |
| Đã ghi Có người nhận | Giao dịch hoàn tất. | Trả mã giao dịch và biên nhận cũ. |
| Bị từ chối nhưng phản hồi bị mất | Trạng thái từ chối và lý do đã xác định. | Trả kết quả từ chối cũ; không tự chạy lại cùng khóa. |
| Chưa xác định được trạng thái | Đang tra soát/chưa rõ kết quả. | Kiểm tra core banking, tài khoản thanh toán, hệ thống ngoài và sổ cái trước khi xử lý tiếp. |

Không hướng dẫn khách hàng tạo lệnh mới ngay khi chưa rõ kết quả. Cần hướng dẫn tra cứu bằng mã yêu cầu/mã giao dịch, chờ trạng thái hoặc liên hệ ngân hàng. Nếu khách hàng thực sự muốn chuyển thêm một khoản tiền, họ phải xác nhận đó là lệnh mới và hiểu rằng lệnh mới có thể tạo thêm nghĩa vụ ghi Nợ.

### 9.1. Khi nào được thử lại

Có thể gửi lại cùng yêu cầu khi chưa có bằng chứng yêu cầu đã được tiếp nhận, hoặc khi quy trình cho phép retry thông điệp với cùng khóa nhận diện. Trước khi gửi lại, cần kiểm tra trạng thái giao dịch gốc và khả năng nhận diện trùng tại hệ thống đích.

Không gửi lệnh mới với khóa khác chỉ để vượt qua timeout. Nếu trạng thái chưa rõ, phải tra cứu và đối soát trước. Nếu giao dịch đã bị từ chối cuối cùng và khách hàng sửa thông tin, tạo chỉ thị mới với mã mới.

### 9.2. Thời hạn lưu khóa nhận diện

Ngân hàng cần quy định thời hạn lưu khóa và dữ liệu đối chiếu đủ dài để bao phủ vòng đời giao dịch, thời gian phản hồi của tuyến thanh toán, thời hạn tra soát và yêu cầu lưu trữ. Nếu khóa bị xóa quá sớm, một lần gửi lại muộn có thể bị coi là giao dịch mới và ghi Nợ lần hai.

Với giao dịch đang xử lý, chưa rõ kết quả, đang hoàn trả hoặc có tranh chấp, không được hết hạn khóa chỉ vì đã qua thời gian retry thông thường. Cần lưu định danh giao dịch và dấu vết tài chính theo thời hạn lưu trữ hồ sơ ngân hàng. Sau khi hết thời hạn nhận retry, vẫn phải có cơ chế tra cứu lịch sử để ngăn một chỉ thị cũ được tạo lại do gửi lại muộn.

## 10. Retry ở từng chặng của giao dịch

Một giao dịch có thể đi qua nhiều chặng: kênh khách hàng, ngân hàng gửi, core banking, hệ thống thanh toán và ngân hàng nhận. Mỗi chặng có thể gửi lại thông điệp, nhưng không được tạo thêm nghĩa vụ tài chính.

| Chặng | Ví dụ retry | Kiểm soát cần có |
|---|---|---|
| Ứng dụng → ngân hàng | Ứng dụng gửi lại do không nhận phản hồi. | Giữ nguyên mã yêu cầu; trả mã giao dịch/trạng thái cũ. |
| Kênh → core banking | Kênh gửi lại lệnh tạo giao dịch. | Core tra cứu khóa trước khi tạo lệnh, giữ tiền hoặc ghi sổ. |
| Core → hệ thống thanh toán | Ngân hàng gửi lại thông điệp vì timeout. | Dùng tham chiếu phù hợp của tuyến; tra cứu trạng thái trước khi phát lệnh mới. |
| Hệ thống thanh toán → ngân hàng | Hệ thống gửi lại xác nhận/trạng thái. | Cập nhật cùng giao dịch; không tạo bút toán mới theo mỗi thông điệp. |
| Ngân hàng đại lý → ngân hàng hưởng | Thông điệp đến lặp hoặc cover được báo lại. | Liên kết với mã tham chiếu; không phân bổ cùng khoản cover hai lần. |
| Ngân hàng → thông báo khách hàng | Gửi lại SMS/push/email vì lỗi giao nhận. | Gửi lại thông báo không làm thay đổi trạng thái hoặc bút toán. |

Nếu tuyến thanh toán không hỗ trợ khóa idempotency trực tiếp, ngân hàng cần dùng mã tham chiếu và quy tắc tra cứu/đối soát của tuyến. Không được giả định mọi hệ thống bên ngoài xử lý retry giống nhau.

## 11. Hai lệnh độc lập cùng trừ một tài khoản

Khi khách hàng chủ động xác nhận hai lệnh riêng, ngân hàng phải xử lý từng lệnh như một nghĩa vụ riêng. Việc cùng tài khoản nguồn không có nghĩa lệnh thứ hai là retry.

Ví dụ A có số dư khả dụng 5.000.000 đồng. A tạo hai lệnh độc lập, mỗi lệnh chuyển 2.000.000 đồng và phí 5.000 đồng:

| Thành phần | Lệnh 1 | Lệnh 2 | Tổng |
|---|---:|---:|---:|
| Số tiền chuyển | 2.000.000 | 2.000.000 | 4.000.000 |
| Phí | 5.000 | 5.000 | 10.000 |
| Tổng ghi Nợ | 2.005.000 | 2.005.000 | 4.010.000 |

Nếu cả hai lệnh được chấp nhận, số dư khả dụng còn 990.000 đồng. Ngược lại, nếu lệnh đầu được gửi lại nhiều lần với cùng khóa, chỉ một lần ghi Nợ 2.005.000 đồng; số dư khả dụng còn 2.995.000 đồng.

Nếu khách hàng gửi hai lệnh độc lập đồng thời nhưng tổng số tiền vượt số dư khả dụng, ngân hàng phải áp dụng thứ tự tiếp nhận và kiểm tra số dư đã công bố. Ví dụ số dư khả dụng 3.000.000 đồng, hai lệnh độc lập mỗi lệnh 2.000.000 đồng và phí 5.000 đồng. Không được cho cả hai cùng đọc số dư cũ rồi cùng ghi Nợ 2.005.000 đồng. Một lệnh có thể được chấp nhận, lệnh còn lại bị từ chối hoặc chờ theo quy tắc; tổng nghĩa vụ không được vượt số dư/hạn mức hợp lệ.

## 12. Hủy, từ chối và hoàn trả khi đã có retry

### 12.1. Hủy trước hạch toán

Nếu khách hàng hủy khi giao dịch chưa hạch toán và việc hủy được chấp nhận, ngân hàng chuyển giao dịch sang trạng thái đã hủy và giải phóng khoản giữ/hạn mức đúng một lần. Các lần retry sau đó phải nhận trạng thái đã hủy; không được khởi tạo lại giao dịch.

### 12.2. Từ chối cuối cùng

Nếu lệnh bị từ chối do sai tài khoản, thiếu quyền, vượt hạn mức hoặc không đủ số dư, kết quả từ chối phải gắn với khóa yêu cầu. Retry cùng khóa không được tự chạy lại lệnh khi điều kiện thay đổi. Khách hàng cần sửa thông tin hoặc tạo chỉ thị mới có khóa mới.

### 12.3. Hoàn trả sau hạch toán

Nếu giao dịch đã ghi Nợ/Ghi Có rồi được hoàn, ngân hàng tạo giao dịch hoàn/đảo có tham chiếu đến giao dịch gốc. Retry của lệnh gốc không được tạo thêm giao dịch hoàn; yêu cầu tra cứu hoàn trả cũng phải có định danh riêng và trạng thái riêng.

### 12.4. Giao dịch bị trả lại từ ngân hàng nhận

Nếu chuyển tiền liên ngân hàng bị trả lại, ngân hàng gửi phải theo dõi khoản tiền quay về, phí bị khấu trừ và ngày giá trị. Không ghi Có lại khách hàng chỉ vì đã nhận một thông báo trả lại nếu tiền chưa về hoặc chưa có căn cứ ghi nhận khoản phải thu. Khi khoản tiền về, thực hiện hoàn/ghi Có theo bút toán và liên kết với giao dịch gốc.

## 13. Đối soát và truy vết giao dịch

Đối soát phải xác định một yêu cầu có bao nhiêu lần gửi, bao nhiêu mã giao dịch, bao nhiêu khoản giữ, bút toán và phí. Đối với một yêu cầu duy nhất, số lần gửi có thể nhiều nhưng số lần thực hiện tài chính chỉ một.

| Nhóm dữ liệu | Trường cần đối chiếu |
|---|---|
| Chỉ thị khách hàng | Khóa nhận diện, khách hàng, tài khoản nguồn, người thụ hưởng, số tiền, đồng tiền và nội dung. |
| Các lần gửi | Mã lần gửi, thời điểm, kênh/đầu gửi, kết quả nhận và mã giao dịch được trả về. |
| Giao dịch ngân hàng | Mã giao dịch, trạng thái, thời điểm tiếp nhận, phê duyệt, giữ tiền và hạch toán. |
| Số dư/hạn mức | Số dư trước/sau, số tiền giữ, hạn mức đã sử dụng và phần được giải phóng. |
| Bút toán | Mã bút toán, tài khoản Nợ/Có, số tiền, phí/thuế và mã giao dịch gốc. |
| Thanh toán bên ngoài | Mã tham chiếu, thông điệp gửi/nhận, trạng thái quyết toán và phản hồi trả lại. |
| Hoàn/đảo | Mã giao dịch gốc, mã hoàn, số tiền, lý do, phí và phê duyệt. |

Các sai lệch cần xử lý:

- Một khóa có hai mã giao dịch: xác định giao dịch trùng, trạng thái và bút toán; xử lý hoàn/đảo có liên kết nếu đã ghi sổ hai lần.
- Một mã giao dịch có hai khoản giữ: giải phóng khoản giữ thừa, kiểm tra số dư khả dụng và lịch sử lần gửi.
- Một yêu cầu có hai lần ghi Nợ: xác định bút toán gốc/trùng, bảo toàn lịch sử và hoàn/điều chỉnh theo phê duyệt.
- Một yêu cầu có hai lần thu phí: xác định mã phí và hoàn khoản thu trùng.
- Kênh trả timeout nhưng core đã hoàn tất: đồng bộ trạng thái và trả mã giao dịch cũ; không gửi lệnh mới.
- Thông điệp thanh toán bị gửi lại nhưng chỉ thị gốc đã quyết toán: trả trạng thái giao dịch gốc, không tạo lệnh mới.
- Hai khóa khác nhau bị gộp thành một giao dịch: tách lại theo chỉ thị độc lập và kiểm tra bút toán.
- Cùng khóa nhưng nội dung thay đổi: ghi nhận xung đột, không thay đổi lệnh đã tiếp nhận.

Giao dịch chưa rõ kết quả phải có tuổi tồn đọng, trạng thái tài khoản nguồn, khoản giữ, bút toán đã ghi, trạng thái hệ thống thanh toán, mã tham chiếu, người phụ trách và bước tra soát tiếp theo. Không kết luận thành công/thất bại chỉ dựa trên timeout của một chặng.

## 14. Yêu cầu khi tải giao dịch cao

Trong giờ cao điểm, nhiều lần gửi lại cùng một yêu cầu có thể đến gần như đồng thời, trong khi các lệnh độc lập cũng cùng sử dụng một tài khoản nguồn. Ngân hàng phải đảm bảo nhận diện đúng từng chỉ thị và kiểm soát tổng nghĩa vụ ghi Nợ.

**Độ trễ:** đo riêng thời gian nhận yêu cầu, tra cứu khóa, trả trạng thái cũ, kiểm tra số dư/hạn mức, giữ tiền, hạch toán và phản hồi. Có thể đặt mục tiêu tham khảo p95 trong 2 giây và p99 trong 5 giây cho việc nhận diện retry và trả trạng thái nội bộ ở tải thiết kế; SLA chính thức cần được chốt theo kênh và loại giao dịch. Không để thời gian xử lý nhanh hơn làm bỏ qua kiểm tra trùng.

**Tính đúng của số dư:** các lần gửi cùng khóa chỉ tạo một khoản giữ và một lần ghi Nợ. Các lệnh có khóa khác nhau phải được tính là nghĩa vụ riêng; tổng khoản giữ và ghi Nợ đang chờ không vượt số dư khả dụng cộng hạn mức hợp lệ. Khi khoản giữ chuyển thành bút toán, không trừ hai lần.

**Tính đúng hạn mức:** hạn mức ngày/cấp khách hàng chỉ tính một lần cho cùng giao dịch gốc. Hai lệnh độc lập sử dụng hạn mức riêng; kiểm tra cộng dồn phải nhất quán khi nhiều lệnh đến đồng thời.

**Tính đúng phí:** cùng yêu cầu chỉ thu một lần phí dịch vụ. Nếu phí đã thu nhưng giao dịch thất bại và phải hoàn, việc hoàn phí là một giao dịch điều chỉnh riêng. Hai lệnh độc lập có thể phát sinh hai lần phí theo biểu phí.

**Tính đúng trạng thái:** khi retry đến trong lúc giao dịch gốc đang tạo, ngân hàng phải trả trạng thái đang xử lý hoặc cùng mã giao dịch sau khi tạo xong. Không trả lỗi khiến kênh tự sinh khóa mới. Nếu cùng khóa nhưng nội dung khác, trả xung đột.

**Giao dịch chưa rõ kết quả:** khi timeout sau khi ghi Nợ hoặc gửi ra hệ thống thanh toán, tra cứu mã giao dịch và mã tham chiếu trước khi thử lại. Không tạo lệnh mới, không hoàn tiền hoặc giải phóng khoản giữ khi chưa xác định trạng thái cuối. Sau khi hệ thống phục hồi, đối chiếu các lần gửi, core banking, sổ phụ, sổ cái và phản hồi thanh toán.

**Đối soát sau tải cao:** báo cáo cần thể hiện số yêu cầu có nhiều lần gửi, số khóa xung đột, số giao dịch bị nghi trùng, khoản giữ tồn đọng, giao dịch đã ghi Nợ chưa có kết quả, phí thu trùng và sai lệch giữa sổ phụ với hệ thống thanh toán. Mỗi ngoại lệ cần người phụ trách và thời hạn xử lý.

## 15. Ví dụ tổng hợp: khách hàng gửi lại lệnh do timeout

Khách hàng A có số dư khả dụng 5.000.000 đồng. A chuyển 2.000.000 đồng cho B, phí 5.000 đồng. Kênh tạo khóa K-1001. Ngân hàng tiếp nhận, giữ 2.005.000 đồng và tạo giao dịch T-9001 nhưng phản hồi về ứng dụng bị timeout.

1. Ứng dụng gửi lại cùng yêu cầu K-1001 và cùng nội dung.
2. Ngân hàng tra cứu khóa K-1001, tìm thấy T-9001 đang xử lý.
3. Ngân hàng trả mã T-9001 và trạng thái đang xử lý; không tạo giao dịch mới.
4. Ứng dụng có thể gửi lại lần nữa nếu chưa nhận phản hồi; ngân hàng vẫn trả cùng mã T-9001.
5. Khi đủ điều kiện, ngân hàng ghi Nợ tài khoản A 2.005.000 đồng, ghi Có B 2.000.000 đồng và ghi nhận phí 5.000 đồng.
6. Khoản giữ 2.005.000 đồng được chuyển đổi/giải phóng cùng lúc với hạch toán; số dư sổ cái và số dư khả dụng A còn 2.995.000 đồng nếu không có giao dịch khác.
7. Nếu ứng dụng tiếp tục gửi lại K-1001 sau khi hoàn tất, ngân hàng trả trạng thái hoàn tất và biên nhận T-9001; không ghi Nợ hoặc thu phí lần hai.

Nếu A chủ động lập lệnh thứ hai chuyển thêm 2.000.000 đồng cho B, ứng dụng tạo khóa K-1002. Đây là chỉ thị độc lập. Ngân hàng kiểm tra số dư khả dụng còn 2.995.000 đồng; tổng nghĩa vụ lệnh mới là 2.005.000 đồng nên có thể đủ tiền nếu không có hạn chế khác. Sau khi thực hiện, số dư khả dụng còn 990.000 đồng.

Nếu A gửi K-1001 nhưng đổi số tiền thành 3.000.000 đồng, ngân hàng từ chối xung đột khóa và giữ nguyên giao dịch T-9001. Muốn chuyển 3.000.000 đồng, A phải tạo chỉ thị mới với khóa mới và xác nhận lại.

## 16. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| IDEM-001-01 | Nhận lần đầu một yêu cầu chuyển tiền có khóa mới. | Tạo một mã giao dịch, lưu nội dung chỉ thị và trạng thái ban đầu. |
| IDEM-001-02 | Nhận lại cùng khóa và cùng nội dung khi giao dịch đang xử lý. | Trả cùng mã giao dịch/trạng thái; không tạo giao dịch hoặc khoản giữ thứ hai. |
| IDEM-001-03 | Nhận lại cùng khóa và cùng nội dung sau khi giao dịch hoàn tất. | Trả kết quả/biên nhận cũ; không ghi Nợ, ghi Có hoặc thu phí lần hai. |
| IDEM-001-04 | Nhận lại cùng khóa khi giao dịch đang chờ phê duyệt. | Trả trạng thái chờ; không tạo thêm yêu cầu phê duyệt hoặc lần giữ tiền. |
| IDEM-001-05 | Nhận lại cùng khóa khi giao dịch bị từ chối cuối cùng. | Trả cùng lý do từ chối; không tự thực thi lại khi điều kiện tài khoản thay đổi. |
| IDEM-001-06 | Cùng khóa nhưng thay đổi số tiền. | Từ chối xung đột; giữ nguyên nội dung giao dịch gốc; không thay đổi số tiền đã xác nhận. |
| IDEM-001-07 | Cùng khóa nhưng thay đổi tài khoản thụ hưởng hoặc đồng tiền. | Từ chối xung đột hoặc yêu cầu chỉ thị mới; không ghi Có sang tài khoản khác. |
| IDEM-001-08 | Cùng khóa và hai lần gửi đến đồng thời. | Chỉ một giao dịch được tạo; lần còn lại nhận cùng mã/trạng thái; chỉ một khoản giữ. |
| IDEM-001-09 | Cùng khóa được gửi lại nhiều lần trước khi hạch toán. | Tổng khoản giữ bằng nghĩa vụ của một giao dịch; số dư khả dụng không bị giảm nhiều lần. |
| IDEM-001-10 | Cùng khóa được gửi lại sau khi đã ghi Nợ nhưng kết quả thanh toán chưa rõ. | Tra cứu giao dịch gốc; không ghi Nợ hoặc gửi thanh toán lần hai; trả trạng thái chờ. |
| IDEM-001-11 | Hai lệnh có khóa khác nhau, cùng tài khoản nguồn, người nhận và số tiền. | Xử lý như hai chỉ thị riêng; mỗi lệnh kiểm tra số dư/hạn mức và có mã giao dịch riêng. |
| IDEM-001-12 | Hai lệnh độc lập đến đồng thời nhưng tổng nghĩa vụ vượt số dư khả dụng. | Chỉ chấp nhận lệnh theo thứ tự/quy tắc đã công bố; không ghi Nợ vượt số dư/hạn mức. |
| IDEM-001-13 | Cùng lệnh được gửi lại nhiều lần nhưng có phí dịch vụ. | Chỉ thu phí một lần cho giao dịch gốc; phí trùng được phát hiện và điều chỉnh có tham chiếu. |
| IDEM-001-14 | Giao dịch gốc đã hủy và khách hàng gửi lại cùng khóa. | Trả trạng thái đã hủy; không tạo lại khoản giữ hoặc giao dịch. |
| IDEM-001-15 | Giao dịch gốc đã hoàn tất và khách hàng yêu cầu hoàn tiền. | Tạo quy trình hoàn riêng có mã và tham chiếu gốc; retry lệnh gốc không tạo thêm yêu cầu hoàn. |
| IDEM-001-16 | Hệ thống thanh toán gửi lại thông báo trạng thái cho cùng giao dịch. | Cập nhật trạng thái giao dịch hiện hữu; không tạo bút toán mới. |
| IDEM-001-17 | Một yêu cầu có nhiều lần gửi ở các chặng khác nhau. | Truy vết được mã yêu cầu, mã giao dịch, mã lần gửi và mã tham chiếu; xác định một nghĩa vụ tài chính. |
| IDEM-001-18 | Khóa nhận diện hết thời hạn thông thường nhưng giao dịch còn đang tra soát. | Không cho phép tạo lại nghĩa vụ tài chính từ yêu cầu cũ; vẫn tra cứu được lịch sử và trạng thái. |
| IDEM-001-19 | Kiểm tra số dư và hạn mức khi tải cao. | Retry cùng khóa chỉ sử dụng hạn mức một lần; lệnh độc lập được tính riêng; số dư không âm/vượt hạn mức trái phép. |
| IDEM-001-20 | Đối soát cuối ngày có giao dịch chưa rõ kết quả. | Có tuổi tồn đọng, mã tham chiếu, trạng thái giữ tiền/ghi Nợ, người phụ trách và bước tra soát; không gửi lệnh thay thế. |

Khi nghiệm thu, phải kiểm tra cả một lần gửi, nhiều lần gửi tuần tự, nhiều lần gửi đồng thời, cùng khóa khác nội dung, hai khóa độc lập giống nội dung, timeout trước/sau ghi Nợ, phí, hủy, từ chối, hoàn trả và giao dịch chưa rõ kết quả. Cần đối chiếu số dư sổ cái, số dư khả dụng, khoản giữ, hạn mức, phí và bút toán; chỉ kiểm tra thông báo thành công là chưa đủ.

## 17. Thuật ngữ nghiệp vụ

- **Retry:** gửi lại cùng một yêu cầu hoặc thông điệp khi chưa nhận được phản hồi hoặc cần thử lại theo quy tắc.
- **Idempotency:** nguyên tắc bảo đảm nhiều lần gửi cùng một chỉ thị không tạo nhiều lần thực hiện tài chính.
- **Idempotency key/khóa nhận diện:** mã dùng để nhận diện các lần gửi thuộc cùng một chỉ thị.
- **Yêu cầu chuyển tiền:** chỉ thị nghiệp vụ được khách hàng xác nhận với nội dung cụ thể.
- **Lần gửi (attempt):** một lần thông điệp được gửi/nhận trong quá trình xử lý cùng yêu cầu.
- **Mã giao dịch:** định danh giao dịch do ngân hàng tạo để theo dõi trạng thái và bút toán.
- **Mã tham chiếu thanh toán:** định danh dùng để tra cứu tại hệ thống thanh toán hoặc ngân hàng liên quan.
- **Timeout:** hết thời gian chờ phản hồi; không đồng nghĩa giao dịch thất bại.
- **Khoản giữ (hold):** số tiền dành riêng cho giao dịch đang chờ, làm giảm số dư khả dụng nhưng chưa nhất thiết làm giảm số dư sổ cái.
- **Giao dịch chưa rõ kết quả:** trạng thái chưa đủ bằng chứng để xác định đã hoàn tất, thất bại hay đang ở chặng nào.
- **Giao dịch độc lập:** chỉ thị mới có mã nhận diện riêng, được khách hàng xác nhận riêng và tạo nghĩa vụ tài chính riêng.

Phạm vi duy nhất của khóa, thời hạn lưu, cách xử lý trạng thái cuối, phí và hoàn trả phải theo sản phẩm, kênh, thỏa thuận thanh toán và chính sách ngân hàng đang có hiệu lực. Nguyên tắc xuyên suốt là giữ nguyên định danh của cùng chỉ thị qua các lần gửi lại, chỉ ghi nhận một lần giữ tiền/ghi Nợ/ghi Có/thu phí, phân biệt rõ các lệnh độc lập, và tra cứu đối soát giao dịch chưa rõ kết quả trước khi gửi lệnh thay thế.
