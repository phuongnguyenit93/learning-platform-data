# Giữ tiền cho giao dịch thẻ và thời hạn theo thỏa thuận

Khi khách hàng thanh toán bằng thẻ, ngân hàng phát hành có thể nhận yêu cầu cấp phép (*authorization*) từ đơn vị chấp nhận thẻ. Nếu giao dịch được chấp thuận, ngân hàng thường giữ trước một khoản tiền hoặc một phần hạn mức để bảo đảm khả năng thanh toán khi đơn vị chấp nhận thẻ gửi dữ liệu hoàn tất giao dịch (*clearing/presentment*). Khoản giữ này thường được gọi là **authorization hold** hoặc **pre-authorization hold**.

Giữ tiền không đồng nghĩa với ghi nợ cuối cùng. Với thẻ ghi nợ, khoản giữ thường làm giảm số dư khả dụng của tài khoản liên kết nhưng chưa làm giảm số dư sổ cái. Với thẻ tín dụng, khoản giữ làm giảm hạn mức tín dụng còn có thể sử dụng nhưng chưa nhất thiết trở thành dư nợ đã ghi sổ. Khi dữ liệu hoàn tất được nhận và xử lý, ngân hàng chuyển khoản giữ thành giao dịch đã ghi nợ/ghi nhận dư nợ, đồng thời giải phóng phần giữ còn thừa. Nếu giao dịch bị hủy hoặc không được hoàn tất trong thời hạn áp dụng, khoản giữ được giải phóng theo quy tắc; việc giải phóng khoản giữ không tự động khẳng định rằng mọi nghĩa vụ thanh toán của giao dịch đã chấm dứt.

## 1. Phân biệt giữ tiền, ghi nợ và phong tỏa tài khoản

| Khái niệm | Bản chất nghiệp vụ | Tác động đến khách hàng |
|---|---|---|
| **Giữ tiền theo authorization** | Dành trước một khoản tiền/hạn mức sau khi ngân hàng chấp thuận yêu cầu cấp phép thẻ. Khoản giữ gắn với một giao dịch hoặc chuỗi giao dịch cụ thể. | Giảm số dư khả dụng của tài khoản thẻ ghi nợ hoặc hạn mức còn lại của thẻ tín dụng; thường chưa phải bút toán ghi nợ cuối cùng. |
| **Ghi nợ giao dịch thẻ** | Ghi nhận giao dịch đã được đơn vị chấp nhận thẻ hoàn tất và gửi dữ liệu thanh toán hợp lệ. | Làm giảm số dư sổ cái của tài khoản thẻ ghi nợ hoặc làm tăng dư nợ đã ghi sổ của thẻ tín dụng. |
| **Phong tỏa tài khoản/thẻ** | Hạn chế một phần hoặc toàn bộ khả năng sử dụng tài khoản/thẻ theo quyết định, yêu cầu bảo đảm hoặc kiểm soát rủi ro. | Có thể ngăn nhiều loại giao dịch, không chỉ một giao dịch thẻ cụ thể. |
| **Giữ tiền theo tranh chấp/biện pháp bảo đảm** | Giữ một khoản tiền theo hồ sơ tranh chấp, nghĩa vụ hoặc quyết định có thẩm quyền. | Có căn cứ, phạm vi và vòng đời riêng; không được gộp vào authorization hold của một giao dịch mua hàng. |

Authorization hold có phạm vi gắn với giao dịch thẻ. Không được dùng trạng thái giữ tiền của một giao dịch để thay đổi trạng thái toàn bộ tài khoản. Ngược lại, nếu thẻ hoặc tài khoản bị khóa, một authorization mới có thể bị từ chối dù khách hàng còn số dư.

## 2. Vòng đời giao dịch thẻ có giữ tiền

Một giao dịch thẻ có thể đi qua các trạng thái nghiệp vụ sau:

1. **Khởi tạo tại đơn vị chấp nhận thẻ:** đơn vị chấp nhận thẻ gửi yêu cầu cấp phép với số tiền, đồng tiền, thông tin đơn vị, loại giao dịch và dữ liệu thẻ/token.
2. **Ngân hàng phát hành kiểm tra:** xác thực thẻ, trạng thái thẻ/tài khoản, hạn mức, số dư khả dụng, kiểm soát gian lận và các quy tắc của sản phẩm.
3. **Chấp thuận hoặc từ chối:** nếu chấp thuận, ngân hàng trả kết quả cấp phép và mã tham chiếu/mã chấp thuận; nếu từ chối, không tạo khoản giữ có hiệu lực.
4. **Tạo khoản giữ:** ngân hàng dành trước số tiền được chấp thuận trên tài khoản thẻ ghi nợ hoặc hạn mức thẻ tín dụng. Khoản giữ phải liên kết với giao dịch gốc.
5. **Đơn vị chấp nhận thẻ hoàn tất hoặc hủy:** đơn vị chấp nhận thẻ gửi dữ liệu hoàn tất với số tiền thực tế, gửi yêu cầu đảo authorization (*authorization reversal*) hoặc không gửi dữ liệu trong thời hạn áp dụng.
6. **Clearing/presentment:** ngân hàng nhận dữ liệu giao dịch đã hoàn tất qua mạng thẻ/đơn vị thanh toán và kiểm tra khả năng ghép với authorization, số tiền, đồng tiền và tham chiếu.
7. **Ghi sổ và giải phóng khoản giữ:** ngân hàng ghi nhận giao dịch thanh toán, chuyển khoản giữ thành khoản đã ghi nợ/đã sử dụng hạn mức và giải phóng phần giữ không còn cần thiết.
8. **Quyết toán và đối soát:** các bên hoàn tất nghĩa vụ thanh toán; ngân hàng đối chiếu authorization, reversal, clearing, bút toán khách hàng và số liệu quyết toán.

Tên trạng thái có thể khác nhau theo mạng thẻ và sản phẩm. Hồ sơ nghiệp vụ phải định nghĩa rõ trạng thái nội bộ tương ứng với thông điệp nhận được; không đồng nhất “đã cấp phép”, “đã hoàn tất”, “đã clearing”, “đã quyết toán” và “đã ghi có/ghi nợ tài khoản”.

### Các trạng thái cần quản lý riêng

| Trạng thái | Ý nghĩa |
|---|---|
| Authorization approved | Ngân hàng chấp thuận yêu cầu cấp phép; khoản giữ được tạo theo quy tắc. |
| Authorization declined | Yêu cầu cấp phép bị từ chối; không có khoản giữ mới. |
| Hold active | Khoản giữ còn hiệu lực và đang ảnh hưởng đến số dư khả dụng/hạn mức còn lại. |
| Partial capture | Đơn vị chấp nhận thẻ đã hoàn tất một phần; phần giữ còn lại được theo dõi theo số tiền chưa hoàn tất. |
| Reversed | Authorization được đảo toàn bộ hoặc một phần; khoản giữ tương ứng được giải phóng khi ngân hàng nhận và xử lý reversal hợp lệ. |
| Hold expired/released | Khoản giữ hết thời hạn hoặc được giải phóng; đây là trạng thái của khoản giữ, không tự động là trạng thái cuối cùng của nghĩa vụ thanh toán. |
| Presented/cleared | Dữ liệu giao dịch hoàn tất đã được gửi vào quy trình clearing. |
| Posted | Giao dịch đã được ghi sổ trên tài khoản thẻ hoặc dư nợ thẻ. |
| Settled | Nghĩa vụ thanh toán giữa các bên đã được quyết toán theo quy trình liên quan. |

Một giao dịch có thể đã được ghi sổ cho khách hàng trong khi quyết toán giữa các tổ chức vẫn đang được xử lý. Cần phân biệt thời điểm ghi sổ khách hàng với thời điểm quyết toán liên ngân hàng.

## 3. Tác động của khoản giữ đến số dư và hạn mức

### Thẻ ghi nợ

Với thẻ ghi nợ liên kết tài khoản thanh toán, authorization hold thường làm giảm số dư khả dụng nhưng chưa làm giảm số dư sổ cái. Ví dụ, tài khoản có số dư sổ cái 20.000.000 VND. Đơn vị chấp nhận thẻ xin cấp phép 3.000.000 VND và ngân hàng chấp thuận.

| Thành phần | Trước authorization | Sau authorization |
|---|---:|---:|
| Số dư sổ cái | 20.000.000 VND | 20.000.000 VND |
| Khoản giữ giao dịch thẻ | 0 VND | 3.000.000 VND |
| Số dư khả dụng (giả định không có khoản khác) | 20.000.000 VND | 17.000.000 VND |

Nếu khách hàng thực hiện thêm lệnh chuyển tiền 18.000.000 VND, ngân hàng phải từ chối hoặc xử lý theo hạn mức/thấu chi được phép vì số dư khả dụng chỉ còn 17.000.000 VND. Không được dựa vào số dư sổ cái 20.000.000 VND để cho phép chi tiêu vượt số tiền còn sử dụng được.

### Thẻ tín dụng

Với thẻ tín dụng, khoản giữ thường làm giảm hạn mức tín dụng còn lại. Nếu hạn mức thẻ là 50.000.000 VND, dư nợ đã ghi sổ là 10.000.000 VND và authorization hold là 3.000.000 VND, hạn mức còn lại theo ví dụ là 37.000.000 VND. Khoản giữ chưa nhất thiết làm tăng dư nợ đã ghi sổ 3.000.000 VND; khi clearing được ghi nhận, khoản giữ chuyển thành giao dịch đã ghi sổ và phần hạn mức bị chiếm dụng không được tính hai lần.

### Nguyên tắc không trừ hai lần

Khi giao dịch 3.000.000 VND được clearing và ghi nợ:

- Trước clearing: số dư sổ cái vẫn là 20.000.000 VND; khoản giữ là 3.000.000 VND; số dư khả dụng là 17.000.000 VND.
- Sau khi ghi nợ: số dư sổ cái còn 17.000.000 VND; khoản giữ của giao dịch đã được giải phóng/tiêu thụ; số dư khả dụng vẫn là 17.000.000 VND nếu không có biến động khác.

Không được vừa giữ 3.000.000 VND vừa trừ thêm 3.000.000 VND khỏi số dư khả dụng sau khi bút toán ghi nợ đã thay thế khoản giữ. Ngược lại, nếu chỉ giải phóng khoản giữ mà chưa ghi nhận giao dịch clearing, số dư khả dụng tăng trở lại; ngân hàng phải có cơ chế theo dõi khoản clearing đến muộn theo quy tắc mạng thẻ và hợp đồng.

## 4. Số tiền authorization và số tiền hoàn tất thực tế

Số tiền đơn vị chấp nhận thẻ xin cấp phép có thể là số ước tính hoặc số tiền dự kiến. Số tiền cuối cùng có thể thấp hơn, bằng hoặc cao hơn tùy loại hình dịch vụ và quy tắc mạng thẻ.

| Tình huống | Quy tắc nghiệp vụ cần áp dụng |
|---|---|
| Số tiền hoàn tất bằng số tiền đã cấp phép | Ghi nợ đúng số tiền clearing; giải phóng toàn bộ khoản giữ tương ứng. |
| Số tiền hoàn tất thấp hơn số đã cấp phép | Ghi nợ số tiền thực tế được chấp nhận; giải phóng phần chênh lệch còn giữ. |
| Số tiền hoàn tất cao hơn số đã cấp phép | Kiểm tra có authorization bổ sung, incremental authorization hoặc mức dung sai được mạng thẻ/loại giao dịch cho phép hay không; không tự động ghi nợ phần vượt nếu không có căn cứ. |
| Hoàn tất một phần | Ghi nhận phần đã clearing; tiếp tục giữ phần còn lại nếu giao dịch và thỏa thuận cho phép các lần hoàn tất tiếp theo. |
| Nhiều lần hoàn tất cho một authorization | Cộng dồn số tiền đã hoàn tất, kiểm tra tổng với số tiền được cấp phép và giới hạn cho phép; tránh ghi nhận trùng. |
| Không có dữ liệu hoàn tất | Giữ đến mốc hết hạn áp dụng, sau đó giải phóng theo quy tắc; tiếp tục theo dõi presentment muộn nếu mạng thẻ cho phép. |

### Ví dụ: khách sạn giữ trước và quyết toán số tiền thấp hơn

Khách sạn xin authorization 10.000.000 VND cho chi phí dự kiến. Tài khoản thẻ ghi nợ của khách có số dư sổ cái 25.000.000 VND. Sau khi trả phòng, khách sạn gửi clearing 8.500.000 VND.

| Mốc | Số dư sổ cái | Khoản giữ | Số dư khả dụng |
|---|---:|---:|---:|
| Trước authorization | 25.000.000 VND | 0 VND | 25.000.000 VND |
| Sau authorization | 25.000.000 VND | 10.000.000 VND | 15.000.000 VND |
| Sau clearing 8.500.000 VND và giải phóng phần dư | 16.500.000 VND | 0 VND | 16.500.000 VND |

Phần 1.500.000 VND chênh lệch được giải phóng; giao dịch ghi nợ cuối cùng là 8.500.000 VND. Không giữ lại 10.000.000 VND sau khi đã ghi nợ 8.500.000 VND nếu không còn điều kiện giữ hợp lệ.

### Authorization bổ sung và hoàn tất nhiều lần

Một số loại giao dịch như khách sạn, thuê xe hoặc dịch vụ có chi phí thay đổi có thể yêu cầu tăng số tiền giữ. Đơn vị chấp nhận thẻ có thể gửi incremental authorization nếu tuyến thanh toán và quy tắc hỗ trợ. Ngân hàng phải phân biệt yêu cầu tăng thêm với yêu cầu authorization mới thay thế, xác định tổng số tiền được cấp phép và khoản giữ hiện tại.

Ví dụ, authorization ban đầu 10.000.000 VND và incremental authorization được chấp thuận thêm 4.000.000 VND. Tổng số tiền được bảo đảm có thể là 14.000.000 VND theo thông điệp và quy tắc của tuyến. Khi clearing 12.000.000 VND, ngân hàng ghi nợ 12.000.000 VND và giải phóng phần giữ còn lại 2.000.000 VND. Nếu yêu cầu bổ sung không được chấp thuận, không được coi tổng giữ đã tăng lên.

Với partial capture, nếu đơn vị chấp nhận thẻ dự kiến gửi nhiều lần hoàn tất, hồ sơ phải quản lý số tiền đã hoàn tất, số tiền còn được phép hoàn tất và phần giữ còn lại. Khi đã đạt tổng giới hạn hoặc đơn vị chấp nhận thẻ thông báo hoàn tất cuối cùng, phần giữ còn lại phải được giải phóng theo quy tắc.

## 5. Thời hạn giữ tiền và thời hạn hoàn tất giao dịch

Không có một thời hạn giữ tiền duy nhất phù hợp cho mọi giao dịch thẻ. Thời hạn cần được xác định theo loại giao dịch, mạng thẻ, nhóm ngành hàng (*merchant category*), loại authorization, thỏa thuận giữa ngân hàng phát hành và đơn vị thanh toán, quy định áp dụng và chính sách sản phẩm.

Đặc biệt, cần tách ba loại thời hạn:

1. **Thời hạn giữ tại ngân hàng phát hành:** khoảng thời gian khoản authorization hold tiếp tục làm giảm số dư khả dụng/hạn mức. Hết thời hạn này, ngân hàng có thể giải phóng khoản giữ theo chính sách và quy tắc liên quan.
2. **Thời hạn đơn vị chấp nhận thẻ được gửi dữ liệu hoàn tất:** khoảng thời gian đơn vị chấp nhận thẻ phải gửi presentment/clearing theo quy tắc mạng thẻ và thỏa thuận thanh toán. Thời hạn này có thể khác thời hạn giữ tại ngân hàng phát hành.
3. **Thời gian clearing và settlement:** khoảng thời gian xử lý dữ liệu hoàn tất và quyết toán giữa các bên sau khi giao dịch được gửi. Đây không phải là thời hạn giữ ban đầu.

Việc khoản giữ hết hạn không nhất thiết làm mất hiệu lực mọi quyền gửi presentment của đơn vị chấp nhận thẻ. Nếu dữ liệu hoàn tất đến muộn nhưng vẫn hợp lệ theo quy tắc mạng thẻ, ngân hàng có thể phải xử lý giao dịch theo điều kiện thanh toán dù khoản giữ đã được giải phóng. Khi đó số dư khả dụng có thể đã được khách hàng sử dụng cho giao dịch khác; ngân hàng phải áp dụng chính sách xử lý số dư âm, khoản phải thu hoặc rủi ro thanh toán đã được quy định.

### Các yếu tố quyết định thời hạn theo thỏa thuận

Hồ sơ thỏa thuận cần xác định tối thiểu:

- Loại giao dịch: mua hàng thông thường, đặt trước, khách sạn, thuê xe, nhà hàng có tiền boa, giao dịch không hiện diện thẻ, giao dịch định kỳ hoặc loại khác.
- Mạng thẻ và tuyến xử lý; quy tắc authorization, reversal, completion và presentment tương ứng.
- Nhóm ngành hàng và đặc tính dịch vụ; dịch vụ nào cần giữ trước trong thời gian khách hàng sử dụng.
- Thời điểm bắt đầu tính: thời điểm ngân hàng chấp thuận authorization, thời điểm đơn vị chấp nhận thẻ bắt đầu cung cấp dịch vụ hay mốc khác được quy định.
- Cách tính ngày: ngày lịch hay ngày làm việc, múi giờ, thời điểm chốt ngày và cách xử lý ngày nghỉ.
- Thời hạn giữ ban đầu, điều kiện gia hạn/incremental authorization, thời hạn tối đa và số lần gia hạn được phép.
- Thời hạn đơn vị chấp nhận thẻ gửi reversal hoặc clearing và trách nhiệm nếu gửi trễ.
- Cách giải phóng giữ khi hủy dịch vụ, giảm số tiền, hoàn tất một phần hoặc không có presentment.
- Cách xử lý presentment đến sau khi hold hết hạn hoặc sau khi thẻ/tài khoản thay đổi trạng thái.
- Nội dung thông báo cho chủ thẻ và đầu mối tra soát khi khoản giữ kéo dài hoặc bị giữ lại bất thường.

Thỏa thuận không được đặt thời hạn tùy ý trái với quy tắc mạng thẻ, quy định pháp luật hoặc chính sách sản phẩm. Khi các nguồn quy định khác nhau, ngân hàng phải xác định thứ tự áp dụng và thời hạn chặt hơn theo yêu cầu tuân thủ; không tự lấy thời hạn của một nhóm ngành hàng áp cho nhóm khác.

### Thông báo thời hạn cho khách hàng

Khách hàng cần được thông báo rằng khoản tiền đang bị giữ, số tiền, đồng tiền, đơn vị chấp nhận thẻ, thời điểm phát sinh và cách ước tính thời điểm giải phóng. Nếu số tiền cuối cùng có thể thay đổi, cần nói rõ khoản giữ là tạm thời và giao dịch chỉ được ghi nợ cuối cùng khi nhận/xử lý dữ liệu hoàn tất theo quy tắc.

Không cam kết một thời điểm giải phóng chính xác nếu ngân hàng phụ thuộc vào reversal hoặc presentment từ đơn vị chấp nhận thẻ. Khi đã hết thời hạn dự kiến nhưng khoản giữ vẫn tồn tại, phải có lý do, trạng thái tra soát và thời hạn cập nhật tiếp theo.

## 6. Giải phóng khoản giữ: reversal, hủy và hết hạn

Khoản giữ có thể được giải phóng trong các trường hợp:

- Đơn vị chấp nhận thẻ gửi authorization reversal hợp lệ để hủy toàn bộ authorization.
- Đơn vị chấp nhận thẻ gửi reversal một phần hoặc dữ liệu hoàn tất thấp hơn số tiền được giữ; phần không còn cần thiết được giải phóng.
- Giao dịch hết thời hạn giữ theo chính sách và quy tắc áp dụng, không có dữ liệu hoàn tất hợp lệ cần giữ tiền.
- Ngân hàng xác định khoản giữ được tạo trùng hoặc sai và có căn cứ điều chỉnh.

Phải phân biệt **authorization reversal** với **refund**:

- Reversal hủy hoặc giảm khoản cấp phép trước khi giao dịch được ghi nợ cuối cùng; tác động chính là giải phóng khoản giữ.
- Refund là giao dịch hoàn tiền sau khi giao dịch mua đã được ghi nhận; thường tạo một giao dịch ghi có riêng cho chủ thẻ và có tham chiếu tới giao dịch gốc.

Không ghi nhận refund để xử lý một khoản giữ chưa từng được ghi nợ. Ngược lại, nếu giao dịch đã được clearing và ghi nợ, chỉ giải phóng hold không làm tăng lại số dư sổ cái; cần xử lý refund/điều chỉnh đúng nghiệp vụ nếu khách hàng được hoàn tiền.

### Ví dụ hủy giao dịch trước clearing

Khách hàng có khoản giữ 2.000.000 VND từ một giao dịch đặt dịch vụ. Đơn vị chấp nhận thẻ hủy giao dịch và gửi reversal hợp lệ. Ngân hàng giải phóng 2.000.000 VND khỏi khoản giữ; số dư sổ cái không thay đổi, số dư khả dụng tăng lại tương ứng. Không tạo bút toán refund 2.000.000 VND vì chưa có khoản ghi nợ cuối cùng.

### Hết hạn khoản giữ

Nếu đơn vị chấp nhận thẻ không gửi reversal hoặc clearing trong thời hạn giữ, ngân hàng giải phóng khoản giữ theo chính sách. Hồ sơ authorization vẫn cần được lưu để đối chiếu nếu presentment đến sau. Hết hạn hold không phải là bằng chứng đơn vị chấp nhận thẻ đã hủy giao dịch; ngân hàng cần theo dõi các giao dịch đến muộn và áp dụng quy tắc tương ứng.

## 7. Bút toán và cách chuyển từ giữ tiền sang giao dịch đã ghi sổ

Với thẻ ghi nợ, khoản giữ thường được quản lý như khoản ghi nhớ/encumbrance để tính số dư khả dụng. Tùy thiết kế sổ cái, ngân hàng có thể có bút toán ngoại bảng hoặc tài khoản theo dõi nội bộ; không nên mặc định khoản giữ luôn tạo một bút toán nợ/có trên tài khoản tiền gửi khách hàng.

Khi clearing được chấp nhận, ví dụ giản lược:

| Sự kiện | Nợ | Có |
|---|---|---|
| Ghi nhận giao dịch thẻ đã hoàn tất | Tiền gửi khách hàng | Phải trả thanh toán thẻ/đơn vị thanh toán |
| Quyết toán với tổ chức thanh toán | Phải trả thanh toán thẻ/đơn vị thanh toán | Tiền tại ngân hàng thanh toán/tài khoản quyết toán |

Khoản giữ được đóng hoặc giảm tương ứng trong sổ theo dõi giữ tiền. Cần bảo đảm một giao dịch không vừa tiếp tục chiếm toàn bộ hold vừa làm giảm khả dụng thêm toàn bộ số tiền clearing. Nếu clearing thấp hơn hold, phần chênh lệch được giải phóng. Nếu clearing cao hơn hold, xử lý phần vượt theo authorization bổ sung, dung sai và quy tắc mạng thẻ.

Với thẻ tín dụng, authorization thường làm giảm hạn mức còn lại; khi clearing, ngân hàng ghi tăng dư nợ thẻ và chuyển số tiền từ phần đã giữ sang phần đã sử dụng. Các khoản phí, lãi hoặc điều chỉnh khác phải theo biểu phí và điều kiện sản phẩm, không gộp vào số tiền mua hàng nếu không có căn cứ.

## 8. Ngoại lệ thường gặp và cách xử lý

| Tình huống | Cách xử lý nghiệp vụ |
|---|---|
| Đơn vị chấp nhận thẻ gửi authorization trùng do timeout | Đối chiếu mã tham chiếu và dữ liệu gốc; cùng một yêu cầu không tạo hai khoản giữ. |
| Hai giao dịch mua hàng độc lập cùng số tiền tại cùng đơn vị | Nếu có hai authorization riêng được chấp thuận, tạo hai khoản giữ; không tự coi là trùng chỉ vì số tiền/thời điểm giống nhau. |
| Đơn vị chấp nhận thẻ hủy nhưng reversal chưa đến | Giữ theo trạng thái hiện có trong thời hạn áp dụng; tiếp nhận tra soát và giải phóng khi có căn cứ hoặc đến mốc hết hạn. |
| Clearing đến với số tiền thấp hơn authorization | Ghi nợ số tiền hoàn tất hợp lệ và giải phóng phần hold dư. |
| Clearing đến cao hơn authorization | Kiểm tra incremental authorization, dung sai và quy tắc ngành hàng/mạng thẻ; xử lý phần vượt theo quy định, không tự động chấp nhận mọi mức vượt. |
| Nhiều partial capture | Cộng dồn các lần hoàn tất theo mã authorization; theo dõi phần còn lại và giới hạn tổng được phép hoàn tất. |
| Clearing đến sau khi hold đã hết hạn | Kiểm tra tính hợp lệ của presentment và quy tắc mạng thẻ; xử lý ghi sổ/tra soát theo quy trình late presentment, không tạo lại hold như thể authorization mới. |
| Khách hàng đã sử dụng số tiền được giải phóng trước khi clearing muộn đến | Ghi nhận giao dịch nếu nghĩa vụ hợp lệ; xử lý thiếu số dư, thấu chi hoặc khoản phải thu theo hợp đồng và chính sách. |
| Đơn vị chấp nhận thẻ gửi refund sau khi giao dịch đã ghi sổ | Ghi nhận giao dịch hoàn riêng, liên kết giao dịch gốc; không xử lý như reversal của hold. |
| Giao dịch ngoại tệ có số tiền giữ và số tiền ghi sổ khác nhau | Kiểm tra tỷ giá authorization, tỷ giá clearing, đồng tiền thanh toán và quy tắc quy đổi; giải thích chênh lệch theo điều khoản. |
| Thẻ bị khóa sau khi authorization đã được chấp thuận | Việc khóa thẻ ngăn giao dịch mới theo phạm vi, nhưng không tự động xóa hold hoặc hủy nghĩa vụ của giao dịch đã được chấp thuận. |
| Tài khoản bị phong tỏa trong khi còn hold | Áp dụng quyết định phong tỏa cho việc sử dụng số dư; xử lý hold và clearing theo căn cứ, không tự giải phóng trái với quyết định. |

## 9. Phân biệt gửi lại authorization và hai giao dịch thẻ độc lập

Một yêu cầu authorization có thể được gửi lại do timeout hoặc mất phản hồi. Nếu thông điệp gửi lại là cùng một giao dịch gốc với mã tham chiếu và dữ liệu định danh phù hợp, ngân hàng phải trả lại kết quả đã xử lý và không tạo khoản giữ lần thứ hai.

Hai giao dịch độc lập có thể có cùng số tiền, cùng thẻ và cùng đơn vị chấp nhận thẻ nhưng có mã giao dịch riêng, thời điểm riêng và ý chí mua hàng riêng. Nếu cả hai được chấp thuận, ngân hàng tạo hai khoản giữ và có thể ghi nợ hai lần khi nhận hai dữ liệu hoàn tất hợp lệ.

Để phân biệt, cần đối chiếu tổ hợp dữ liệu như mã tham chiếu mạng thẻ, STAN/RRN hoặc định danh tương ứng, mã chấp thuận, số tiền, đồng tiền, đơn vị chấp nhận thẻ, thiết bị/điểm chấp nhận, thời điểm và lịch sử xử lý. Không dùng riêng số tiền và tên cửa hàng để kết luận giao dịch trùng. Nếu dữ liệu không đủ để xác định, đưa vào tra soát và không tạo khoản giữ thứ hai chỉ từ thông điệp gửi lại.

## 10. Tải cao, độ trễ và tính đúng của số dư

Khi nhiều giao dịch thẻ phát sinh đồng thời, ngân hàng cần đặt mục tiêu độ trễ riêng cho nhận authorization, kiểm tra số dư/hạn mức, tạo hold, nhận reversal, nhận clearing và cập nhật số dư khả dụng. Theo dõi p95/p99 theo từng chặng giúp xác định chậm tại ngân hàng phát hành, mạng thẻ hay xử lý sổ tài khoản. Phản hồi chấp thuận phải chỉ được gửi khi ngân hàng đã có quyết định cấp phép và kiểm soát khoản giữ theo quy tắc.

Các yêu cầu nghiệp vụ cần bảo đảm:

- Mỗi authorization gốc chỉ tạo một khoản giữ có hiệu lực; thông điệp gửi lại không tạo thêm hold.
- Hai authorization độc lập được quản lý riêng và cùng chiếm dụng số dư/hạn mức nếu cả hai được chấp thuận.
- Kiểm tra số dư khả dụng và tạo hold phải nhất quán khi nhiều giao dịch cùng lúc; không để nhiều authorization cùng sử dụng một phần số dư vượt khả năng.
- Khi clearing ghi sổ, khoản giữ tương ứng được tiêu thụ/giải phóng đồng bộ để không trừ tiền hai lần.
- Reversal, partial capture, incremental authorization và clearing phải liên kết được với giao dịch gốc và cập nhật đúng số tiền còn giữ.
- Thời hạn hold phải được tính nhất quán theo mốc bắt đầu, múi giờ, ngày lịch/ngày làm việc và điều kiện gia hạn đã quy định.
- Timeout khi chưa rõ authorization hoặc clearing đã được xử lý phải giữ trạng thái chờ xác minh; không tự tạo yêu cầu mới với mã khác.
- Khi hold hết hạn, hệ thống phải giải phóng phần giữ đúng thời điểm và tiếp tục theo dõi late presentment theo quy tắc; không coi hết hạn hold là hủy giao dịch.

### Đối soát giao dịch chưa rõ kết quả

Ví dụ, ngân hàng đã gửi phản hồi chấp thuận authorization 4.000.000 VND nhưng kênh xử lý bị timeout trước khi ghi nhận kết quả đầy đủ. Khi nhận lại cùng yêu cầu, ngân hàng cần tra cứu mã tham chiếu và kết quả authorization trước đó. Nếu đã chấp thuận và tạo hold, trả lại kết quả cũ; nếu đã từ chối, không tạo hold; nếu chưa xác định, đưa vào tra soát theo thông điệp gốc.

Với clearing bị timeout, ngân hàng cần xác định dữ liệu presentment đã được ghi sổ hay chưa bằng mã giao dịch và tham chiếu clearing. Nếu đã ghi sổ, không ghi nợ lần nữa; nếu chưa ghi sổ nhưng thông điệp hợp lệ đang chờ xử lý, tiếp tục xử lý cùng tham chiếu. Nếu hold đã được giải phóng do hết hạn, việc clearing muộn phải được đánh giá như late presentment theo quy tắc, không tái tạo authorization mới.

## 11. Đối soát cuối ngày và quản lý khoản giữ tồn đọng

Cuối ngày, ngân hàng cần đối chiếu danh sách authorization hold với dữ liệu reversal, clearing, bút toán tài khoản và hạn mức thẻ. Mỗi khoản giữ cần có tối thiểu:

- Mã tham chiếu authorization, mã chấp thuận và các định danh mạng thẻ liên quan.
- Số tiền, đồng tiền, ngày giờ cấp phép và mốc bắt đầu tính thời hạn.
- Đơn vị chấp nhận thẻ, nhóm ngành hàng, kênh và loại giao dịch.
- Số tiền giữ ban đầu, các lần tăng/giảm, số tiền đã capture và số còn giữ.
- Thời hạn giữ, thời hạn presentment và điều kiện gia hạn theo thỏa thuận.
- Trạng thái reversal, clearing, settlement, posting hoặc late presentment.
- Số dư khả dụng/hạn mức trước và sau biến động; bút toán liên quan.

Các đối chiếu quan trọng:

1. Tổng authorization được chấp thuận phải khớp với số hold đang mở, số đã reversal, số đã capture và số đã hết hạn/giải phóng; mọi chênh lệch phải có giải trình.
2. Tổng số tiền clearing đã ghi sổ phải khớp với các bút toán giao dịch thẻ và phần hold được tiêu thụ/giải phóng tương ứng.
3. Không còn hold đã hết hạn nhưng vẫn làm giảm số dư khả dụng, trừ trường hợp có căn cứ giữ mới hoặc quyết định hạn chế riêng.
4. Không có hold trùng do authorization retry; hai giao dịch độc lập phải có hai bộ tham chiếu riêng.
5. Các khoản clearing đến muộn sau khi hold hết hạn phải có danh sách theo dõi, căn cứ hợp lệ và kết quả xử lý.
6. Các giao dịch có số tiền clearing vượt authorization phải có bằng chứng incremental authorization, dung sai hoặc căn cứ quy tắc cho phép.

Khoản giữ tồn đọng quá thời hạn phải được phân loại theo đơn vị chấp nhận thẻ, nhóm ngành hàng, mạng thẻ và trạng thái thông điệp. Ngân hàng cần có quy trình tra soát hoặc giải phóng; không tự gia hạn chỉ để tránh sai lệch cuối ngày và không xóa hồ sơ authorization khi hold đã giải phóng.

## 12. Tiêu chí nghiệm thu nghiệp vụ

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| Authorization 3.000.000 VND được chấp thuận trên tài khoản ghi nợ có số dư 20.000.000 VND | Số dư sổ cái vẫn 20.000.000 VND; khoản giữ 3.000.000 VND; số dư khả dụng còn 17.000.000 VND. |
| Clearing đúng bằng số tiền authorization | Ghi nợ đúng số tiền clearing và giải phóng/tiêu thụ hold; không giảm số dư khả dụng hai lần. |
| Clearing thấp hơn authorization | Ghi nợ số tiền thực tế và giải phóng phần giữ dư. |
| Clearing cao hơn authorization | Chỉ xử lý phần vượt khi có incremental authorization, dung sai hoặc căn cứ quy tắc phù hợp; lưu lý do và tham chiếu. |
| Authorization được reversal toàn bộ trước clearing | Giải phóng hold; không tạo bút toán refund nếu chưa có giao dịch ghi nợ. |
| Authorization được reversal một phần | Giảm hold đúng phần được đảo; phần còn lại tiếp tục theo dõi đến clearing hoặc hết hạn. |
| Một authorization có nhiều partial capture | Cộng dồn số tiền đã capture; quản lý phần còn lại và không vượt giới hạn được phép. |
| Incremental authorization 4.000.000 VND được chấp thuận sau hold ban đầu 10.000.000 VND | Tổng hold theo ví dụ tăng lên 14.000.000 VND; clearing 12.000.000 VND dẫn đến ghi nợ 12.000.000 VND và giải phóng 2.000.000 VND. |
| Hold hết hạn nhưng clearing đến muộn | Kiểm tra tính hợp lệ của late presentment; không coi hold hết hạn là giao dịch đã bị hủy; xử lý số dư thiếu theo chính sách. |
| Cùng authorization được gửi lại do timeout | Trả trạng thái gốc; không tạo hold thứ hai. |
| Hai giao dịch thẻ độc lập có cùng số tiền tại cùng cửa hàng | Nếu có hai authorization riêng được chấp thuận, tạo hai hold và xử lý hai clearing riêng. |
| Thẻ bị khóa sau khi authorization đã chấp thuận | Không nhận giao dịch mới trái với trạng thái khóa; vẫn xử lý hold và clearing của giao dịch đã được chấp thuận theo quy tắc. |
| Hết thời hạn giữ theo thỏa thuận | Giải phóng hold theo đúng mốc và quy tắc; lưu hồ sơ để xử lý presentment muộn nếu phát sinh. |
| Đối soát cuối ngày | Authorization, reversal, capture, clearing, hold còn lại, bút toán và số dư khả dụng khớp hoặc có danh sách chênh lệch được xử lý. |

Một khoản giữ tiền thẻ được quản lý đúng khi ngân hàng giải thích được vì sao hold được tạo, số tiền và hạn mức bị giữ, thời hạn nào đang áp dụng, điều kiện nào cho phép gia hạn, khi nào khoản giữ được thay bằng giao dịch đã ghi sổ và phần nào phải giải phóng. Khi có timeout, reversal, partial capture hoặc presentment muộn, ngân hàng phải truy được lịch sử theo mã giao dịch gốc, không giữ tiền quá căn cứ và không ghi nợ khách hàng hai lần.
