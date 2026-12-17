# Xác định thời điểm cộng điểm và điều kiện thu hồi điểm

> **Trọng tâm bài học:** Xác định nền điểm theo từng đơn vị hàng, mốc chuyển từ dự kiến sang chờ rồi khả dụng và căn cứ thu hồi khi lượng đủ điều kiện giảm. **Nguyên tắc cốt lõi:** Chỉ cấp hoặc đảo đúng phần quyền chưa xử lý; chấp nhận trả, hoàn tiền và phục hồi điểm đã đổi là ba quyết định riêng, không được nhân lặp hoặc biến điểm thiếu thành khoản tự thu tiền.

## Mục tiêu học tập

- Tính nền tích và số điểm từng đơn vị sau phân bổ ưu đãi, nêu được tác động của quy tắc làm tròn.
- Xác định hạn cấp từ mốc giao, xác nhận thu và thời gian chờ, kể cả dữ liệu đến muộn hoặc giao nhiều đợt.
- Phân biệt hủy điểm chờ, thu hồi điểm đã cấp, phục hồi điểm đổi và bù phần điểm đã tiêu.
- Thiết kế sổ quyết định theo nguồn quyền để chấp nhận trả một phần không làm mất điểm của hàng khách giữ.
- Viết tiêu chí nghiệm thu cho đủ hạn đồng thời với trả hàng, yêu cầu gửi lại, hoàn tiền còn chờ và tiền đến sau hết giữ.

## 1. Một đơn được trả tiền chưa chắc đã được cộng điểm khả dụng

Khách thanh toán một giỏ có ba mặt hàng, cửa hàng giao làm hai đợt, rồi khách trả một món đã nhận. Nếu hệ thống cộng toàn bộ điểm ngay khi thấy “thanh toán thành công”, khách có thể tiêu điểm của phần hàng chưa giao. Nếu chờ toàn đơn hoàn tất, khách lại phải chờ một món giao chậm dù những món khác đã đủ điều kiện. Khi trả một phần, trừ một tỷ lệ điểm trên tổng đơn còn có thể sai vì các dòng không cùng giá, không cùng phạm vi tích điểm và không cùng thời điểm đủ điều kiện.

Đề bài của BA không dừng ở chọn một trạng thái đơn để gắn nút “cộng điểm”. Cần xác định **điểm được hình thành từ đơn vị hàng nào, dựa trên số tiền nào, khi nào thành quyền có thể sử dụng và sự kiện nào làm giảm quyền đó**. Sau đó phải giải thích được số chờ, số khả dụng, số đã tiêu và phần cần bù trừ khi một hồ sơ trả hàng được chấp nhận.

Trong bài, “điểm tích” là quyền được thưởng từ giao dịch mua hàng; “điểm đổi” là điểm khách tiêu để hưởng giảm giá. Hai chiều này có thể liên quan cùng dòng hàng nhưng không phải cùng một bút toán. Mọi tỷ lệ, thời hạn và cách xử lý dưới đây là **chính sách giả định của tình huống học tập**, không phải quy định bắt buộc cho mọi chương trình.

### 1.1. Bốn câu hỏi phải có câu trả lời riêng

| Câu hỏi | Ví dụ quyết định cần chốt | Sai lệch nếu bỏ qua |
|---|---|---|
| Khi nào giao dịch đủ điều kiện sinh điểm? | Có tiền đã xác nhận và hàng đã được khách nhận | Đơn chỉ mới đặt cũng tạo quyền tiêu |
| Khi nào điểm có thể dùng? | Sau bảy ngày kể từ lúc giao thành công từng đơn vị | Dòng giao chậm kéo dài chờ của cả đơn hoặc được cộng sớm |
| Sự kiện nào làm mất phần điểm đã hứa? | Hủy lượng chưa giao; chấp nhận trả lượng đã nhận | Hoàn tiền gửi lặp kéo theo trừ điểm lặp |
| Nếu điểm đã tiêu thì thu hồi bằng cách nào? | Ghi phần phải bù, không tự rút thêm tiền khách | Che mất nghĩa vụ thu hồi hoặc tạo số khả dụng âm khó hiểu |

Một quyền điểm có thể đã có căn cứ nhưng chưa khả dụng. Một yêu cầu hoàn tiền có thể đang chờ bên xử lý nhưng quyết định trả hàng đã làm thay đổi quyền tích. Hai chiều thời gian này cần được đặc tả độc lập.

## 2. Xác định đơn vị sinh điểm và nền tiền được tính

### 2.1. Dòng đơn chưa luôn là đơn vị đủ nhỏ

Dòng A có số lượng hai chiếc nhưng giao chiếc đầu ngày 01, chiếc sau ngày 03. Nếu chương trình tính thời hạn chờ theo ngày nhận hàng, hai chiếc phải có hai lịch hoặc hai phần số lượng theo lịch. Không nhất thiết phải tạo hai dòng thương mại hiển thị cho khách, nhưng dữ liệu nghiệp vụ phải phân biệt được:

- Dòng đơn gốc và đơn vị hoặc nhóm số lượng có cùng tiền, chính sách, mốc giao.
- Tiền phân bổ cho từng đơn vị sau các lớp ưu đãi liên quan.
- Số lượng đã giao, chưa giao, đã được chấp nhận trả và còn đủ điều kiện.
- Phần điểm đang chờ, đã khả dụng và đã điều chỉnh của chính phần lượng đó.

Một hồ sơ trả một chiếc A không được tùy ý chọn chiếc có điểm cao hơn chỉ vì hai chiếc cùng SKU. Nếu làm tròn tạo chênh một điểm hoặc hai chiếc có mốc giao khác nhau, cần định danh đơn vị hoặc quy tắc lựa chọn ổn định, có thể giải thích cho khách và vận hành.

### 2.2. Nền tích khác với tổng khách chuyển khoản

Chính sách phải nói rõ điểm tính trên lớp tiền nào. Các phương án sau là những mô hình khác nhau, không được dùng thay nhau trong một ví dụ:

| Thành phần tiền | Phương án của ca chính | Câu hỏi phải xác định khi chính sách khác |
|---|---|---|
| Giá niêm yết hàng mua | Không lấy trực tiếp làm nền | Có thưởng trên giá trước giảm không? |
| Giảm theo dòng, hạng, combo hoặc mã | Trừ trước khi tính nền | Khoản nào do bên bán tài trợ, khoản nào vẫn được tích? |
| Giảm do đổi điểm | Trừ trước khi tích | Có cho vừa đổi vừa tích trên phần đã được giảm không? |
| Phí giao hàng | Không tích điểm | Dịch vụ hay phụ phí nào được tính nếu có? |
| Quà giá 0đ | Không tự có nền tích | Có điểm thưởng quà riêng, với quyền và điều kiện riêng không? |
| Số dư mua hàng dùng để trả | Không tự làm giảm nền hàng | Đây là nguồn trả hay là một khoản khuyến mãi? |
| Tiền hoàn do thu thừa | Không tự làm giảm điểm hàng | Có thật sự thay đổi giá trị hàng khách giữ không? |

Phân loại nguồn trả rất quan trọng. Nếu số dư mua hàng chỉ là phương tiện thanh toán, khách trả bằng số dư và khách trả bằng ngân hàng vẫn có thể được tích như nhau. Nếu có loại số dư khuyến mại làm thay đổi nền, phải mô tả rõ loại đó và không suy từ chữ “số dư”.

### 2.3. Chốt thứ tự và làm tròn

Trong ca chính: phân bổ giảm thương mại xuống đơn vị hàng, phân bổ giảm do đổi điểm, rồi tính điểm tích bằng phần nguyên của tiền nền từng đơn vị chia 1.000đ. Ví dụ đơn vị có nền 240.900đ tạo 240 điểm; 900đ lẻ không tự được chuyển sang đơn vị khác.

Một chương trình khác có thể làm tròn theo dòng hoặc theo toàn giao dịch. Khi đó phải xác định cách phân điểm xuống đơn vị để còn thu hồi được. Không lấy kết quả làm tròn toàn đơn khi cộng, rồi làm tròn từng dòng khi thu hồi mà không có quy tắc phần dư. Với hai đơn vị có nền 1.600đ mỗi đơn vị:

- Làm tròn xuống từng đơn vị: 1 + 1 = 2 điểm.
- Làm tròn xuống tổng: phần nguyên của 3.200/1.000 là 3 điểm.

Nếu chọn cách tổng ba điểm, phải chốt đơn vị nào mang hai điểm, đơn vị nào mang một điểm và giữ nguyên phân bổ đó qua các lần trả. Không thay thứ tự phân điểm theo cách sắp xếp màn hình hiện tại.

## 3. Mô tả các mốc thời gian thay vì dựa vào một nhãn đơn

### 3.1. Những mốc có thể tác động đến quyền

| Mốc | Bằng chứng nghiệp vụ cần có | Tác động được giả định trong bài |
|---|---|---|
| Khách xem giỏ | Giá và điều kiện hiện tại | Hiển thị điểm dự kiến, chưa ghi vào tài khoản |
| Chấp nhận đơn | Bản tiền, lượng và chính sách đã được chốt | Ghi kế hoạch tích theo đơn vị, chưa khả dụng |
| Xác nhận thực thu | Giao dịch thu hợp lệ gắn đúng đơn | Đáp ứng một điều kiện; không thay bằng chứng giao |
| Giao thành công | Đơn vị/nhóm lượng và lúc nhận đã xác nhận | Kết hợp điều kiện tiền để mở lịch chờ |
| Đủ hạn chờ | Đến đúng hạn và không có lượng bị loại hợp lệ | Chuyển phần điểm còn đủ điều kiện sang khả dụng |
| Chấp nhận trả hàng | Lượng trả hợp lệ, nguyên nhân và chính sách | Hủy điểm còn chờ hoặc thu hồi điểm đã cấp của lượng ấy |
| Xác nhận hoàn tiền | Khoản hoàn của hồ sơ thành công | Đóng phần thực hiện tiền; không trừ điểm lần nữa |
| Hủy quyết định trả | Sự kiện điều chỉnh có thẩm quyền và lý do | Xem xét phục hồi đúng phần đã điều chỉnh; không sửa lịch sử cũ |

### 3.2. Đặt hàng, thu tiền và nhận hàng không thay thế nhau

Đối với thanh toán trước, có thể có tiền trước giao nhiều ngày. Đối với COD, đã giao thành công chưa chắc dữ liệu xác nhận thu đủ đã đến. Cần chọn một chính sách cho trường hợp lệch mốc.

Chính sách ca chính là: **một đơn vị được mở lịch chờ khi cả giao thành công và phần thu tương ứng đều đã được xác nhận; hạn khả dụng không sớm hơn bảy ngày sau mốc giao và không sớm hơn lúc điều kiện thu được xác nhận**. Nếu thu được xác nhận sau ngày giao hơn bảy ngày, đơn vị được xem xét cấp ngay tại lần xử lý hợp lệ đó, miễn không có lượng trả đã được chấp nhận. Đây không phải cộng ngược quyền tiêu vào những ngày hệ thống chưa có căn cứ thu.

Ví dụ độc lập: đơn vị X giao ngày 01 lúc 10:00; hạn bảy ngày là ngày 08 lúc 10:00. Xác nhận thu đến ngày 05 thì vẫn đợi ngày 08. Xác nhận thu đến ngày 10 thì không ghi rằng khách đã có thể tiêu từ ngày 08; quyền khả dụng được ghi từ ngày 10 sau kiểm tra các điều kiện còn lại. Bản ghi vẫn giữ ngày giao gốc để giải thích vì sao không phải chờ thêm bảy ngày từ ngày 10.

Với thu một phần toàn đơn, không tự cho mỗi dòng cùng được coi “đã thu”. Phải có quy tắc phân thu hoặc điều kiện đủ tiền ở cấp đơn. Có thể chọn chỉ xét khi cả đơn đã thu đủ, hoặc xác nhận từng phần phục vụ từng lượng hàng; chính sách cần nhất quán với hoàn tiền. Ca chính dưới đây đã thu đủ trước giao nên không sử dụng thêm một giả định phân thu từng phần.

### 3.3. Thời gian sự kiện và thời gian ghi nhận

Một thông báo giao ngày 03 có thể đến ngày 05; cần giữ cả lúc thực tế được xác nhận giao và lúc hệ thống nhận thông tin. Hạn chờ tính theo mốc nào phải được công bố rõ. Không vì chạy lại dữ liệu mà đẩy hạn chờ về “bảy ngày sau hôm nay”.

Nếu sự kiện đến trễ làm khách lẽ ra đã đủ hạn, chỉ cấp phần còn đủ điều kiện sau đối chiếu các hồ sơ hủy/trả đã biết. Không cấp toàn bộ rồi ngay lập tức thu hồi chỉ để tạo một lịch sử giả. Múi giờ và quy ước biên phải rõ: khoảng chờ kết thúc tại mốc đã xác định; trước mốc một đơn vị thời gian vẫn chưa đủ, đúng mốc mới có thể được xét.

## 4. Dùng sổ quyền để tách điểm chờ, điểm khả dụng và phần phải bù

### 4.1. Các trạng thái thuộc về quyền điểm, không chỉ thuộc về đơn

| Thành phần | Ý nghĩa | Có thể đem đổi hàng không? |
|---|---|---|
| Dự kiến | Ước tính theo giỏ hoặc bản đơn chưa đủ căn cứ | Không |
| Chờ | Đã có căn cứ theo chính sách nhưng chưa đến hạn hoặc còn điều kiện chờ | Không |
| Khả dụng | Đã được cấp và chưa bị tiêu, giữ hoặc hết hạn | Có, trong phạm vi chính sách |
| Đang giữ để đổi | Điểm đã dành cho một ý định đặt khác, chưa tiêu cuối cùng | Không được đem dùng tiếp |
| Đã dùng | Đã tiêu theo giao dịch đổi được chấp nhận | Không |
| Đã thu hồi | Phần quyền tích bị giảm bởi sự kiện hợp lệ | Không |
| Phải bù | Phần cần thu hồi nhưng không còn đủ nguồn có thể bù ngay | Không; không phải một khoản tự động thu ngân hàng |

Không phải mọi chương trình đều hiển thị từng thành phần này, nhưng đặc tả phải biết các đại lượng khác nhau. Một số tổng trên giao diện không đủ thay thế sổ chi tiết để chứng minh rằng cùng một lần trả chưa bị trừ điểm hai lần.

### 4.2. Những điều kiện phải giữ đúng

1. Điểm khả dụng để đặt mới không âm. Nếu cho phép ghi tài khoản âm như một mô hình nghiệp vụ, vẫn cần tách rõ phần được phép sử dụng là 0 và phần nghĩa vụ phải bù; không để số âm bị hiểu thành quyền rút tiền.
2. Một phần điểm chờ bị hủy không đồng thời bị thu hồi khỏi khả dụng nếu nó chưa từng được cấp.
3. Tổng phần điểm tích còn hiệu lực phải truy về lượng hàng còn đủ điều kiện theo chính sách lịch sử của giao dịch.
4. Thông báo giao hoặc thu lặp không tạo thêm một đợt cấp mới.
5. Hai hồ sơ trả khác mã nhưng cùng nhắm một đơn vị không được thu hồi vượt quyền điểm của đơn vị đó.
6. Điểm đổi được hoàn lại là chiều phục hồi quyền đã tiêu; nó không phải cấp thêm điểm tích từ hàng được trả.
7. Khoản điểm đã bị giữ cho ý định đổi khác không được âm thầm lấy đi rồi vẫn cho đơn kia tiếp tục dùng số cũ. Phải giải quyết trạng thái giữ và khả năng hoàn tất giao dịch đó theo quy tắc đã chốt.

### 4.3. Sổ nên giải thích được điều gì?

Mỗi biến động cần có chủ tài khoản, nguồn đơn/dòng/đơn vị, loại quyền, số điểm, chiều biến động, chính sách, sự kiện làm căn cứ và liên kết với điều chỉnh trước đó nếu có. Lịch sử hiển thị có thể nhóm các biến động cho dễ đọc, nhưng không xóa liên kết gốc khi vận hành cần giải thích số dư.

“Đảo bút toán” ở đây có nghĩa tạo biến động bù có căn cứ. Không xóa một khoản đã cấp khỏi lịch sử rồi sửa tổng thành số mới. Một hồ sơ đang chờ nhận hàng trả cũng không nên bị trình bày như đã thu hồi hoàn tất nếu chính sách chỉ cho điều chỉnh sau chấp nhận trả.

## 5. Chốt chính sách mẫu cho đơn O-610

Tất cả số liệu trong mục 5–7 thuộc cùng ca chính, trừ nơi được ghi rõ là nhánh thay thế độc lập.

### 5.1. Giỏ và cam kết tiền

Khách M mua hai A giá 300.000đ/chiếc, một B giá 400.000đ và một C giá 200.000đ. Mã M100 giảm 100.000đ chỉ trên A và B, phân bổ theo giá trước mã. Khách đổi 10.000 điểm để giảm thêm 100.000đ, cũng chỉ phân bổ trên A và B sau mã. Phí giao 30.000đ, không được giảm bằng điểm và không được tích. Không có quà trong ca chính.

| Đơn vị | Giá trước giảm | Giảm M100 | Sau mã | Giảm do đổi điểm | Nền tích, cũng là tiền hàng thực trả | Điểm đổi đã tiêu phân bổ | Điểm tích dự kiến |
|---|---:|---:|---:|---:|---:|---:|---:|
| A-1 | 300.000đ | 30.000đ | 270.000đ | 30.000đ | 240.000đ | 3.000 | 240 |
| A-2 | 300.000đ | 30.000đ | 270.000đ | 30.000đ | 240.000đ | 3.000 | 240 |
| B-1 | 400.000đ | 40.000đ | 360.000đ | 40.000đ | 320.000đ | 4.000 | 320 |
| C-1 | 200.000đ | 0đ | 200.000đ | 0đ | 200.000đ | 0 | 200 |
| **Tổng** | **1.200.000đ** | **100.000đ** | **1.100.000đ** | **100.000đ** | **1.000.000đ** | **10.000** | **1.000** |

Tổng phải thu bằng tiền là 1.000.000 + 30.000 = **1.030.000đ**. Khách có 12.000 điểm trước đặt; sau khi tiêu 10.000 điểm vào O-610 còn 2.000 điểm khả dụng. Tỷ lệ đổi 100 điểm = 1.000đ trong ca này chỉ dùng để giải thích 10.000 điểm đã đổi thành giảm 100.000đ; tỷ lệ tích là 1 điểm/1.000đ nền đủ điều kiện. Không đảo lẫn hai tỷ lệ.

### 5.2. Điều kiện tích, hoàn và thu hồi đã chọn

- Chốt tỷ lệ, phạm vi, nền và phân bổ theo bản đơn được chấp nhận. Thay đổi chương trình sau đó không viết lại O-610.
- Đã thu đủ 1.030.000đ trước lần giao đầu. Tiền thu có một giao dịch xác nhận, không chỉ là màn hình chuyển hướng thành công.
- Giao từng đơn vị thành công tạo điểm chờ tương ứng; đúng bảy ngày sau mốc giao, điểm còn đủ điều kiện được chuyển sang khả dụng.
- Đơn vị chưa giao không được ghi điểm chờ chỉ vì toàn đơn đã trả tiền; vẫn có thể hiển thị kế hoạch dự kiến của phần chưa giao.
- Khi chấp nhận trả một đơn vị, thu hồi đúng điểm tích gắn đơn vị đó. Nếu còn chờ thì hủy chờ; nếu đã khả dụng thì trừ phần có thể bù và xử lý thiếu theo quy tắc phần phải bù.
- Khi chấp nhận trả B-1, bảo lưu tiền của các món khách giữ, không thu hồi thêm phần mã M100. Hoàn 320.000đ tiền hàng và phục hồi riêng 4.000 điểm đổi của B-1. Phí giao không hoàn trong ca này.
- Điểm đổi được phục hồi có hiệu lực sử dụng 30 ngày từ lúc phục hồi theo chính sách riêng của ví dụ. Không âm thầm cho rằng điểm phục hồi mang hạn gốc nếu hạn gốc đã hết.
- Quyền tích của A/C không bị xóa chỉ vì có một phần trả. Lượt dùng mã M100 không được cấp lại do trả B trong ca này.

Việc khôi phục điểm đổi tại mốc chấp nhận trả là một lựa chọn chính sách trong bài. Nếu thực tế chọn mốc hoàn tiền thành công, phải chuyển sự kiện phục hồi sang mốc đó và đặc tả kết quả khi hoàn tiền chậm; không giữ cả hai để cấp lặp.

## 6. Ví dụ hoàn chỉnh: theo dõi O-610 từ chấp nhận đến cấp và thu hồi theo đơn vị

### 6.1. Lịch ca chính

Thời gian dưới đây cùng múi giờ UTC+7. Các mốc được chọn để người học có thể đối chiếu chính xác bảy ngày, không áp dụng cách hiểu “đầu ngày thứ bảy”.

| Sự kiện | Thời điểm | Lượng hàng và quyết định điểm |
|---|---|---|
| Chấp nhận và thu đủ O-610 | 01/05/2027 09:00 | Tiêu 10.000 điểm đổi; 1.000 điểm tích mới còn dự kiến |
| K1 giao thành công | 01/05/2027 10:00 | A-1 và B-1: chờ 240 + 320 = 560 |
| K2 giao thành công | 03/05/2027 15:00 | A-2 và C-1: thêm chờ 240 + 200 = 440 |
| K1 đủ bảy ngày | 08/05/2027 10:00 | Chuyển 560 từ chờ sang khả dụng |
| Chấp nhận trả B-1 | 09/05/2027 11:00 | Thu hồi 320 điểm tích; phục hồi 4.000 điểm đổi; duyệt hoàn 320.000đ |
| Khoản hoàn B thành công | 09/05/2027 16:00 | Xác nhận tiền hoàn; không trừ 320 hoặc cộng 4.000 điểm lần nữa |
| K2 đủ bảy ngày | 10/05/2027 15:00 | Chuyển 440 còn chờ sang khả dụng |

### 6.2. Sổ điểm ca chính

| Sau sự kiện | Khả dụng | Điểm tích đang chờ của O-610 | Tích đã cấp lũy kế | Tích đã thu hồi lũy kế | Điểm đổi được phục hồi lũy kế |
|---|---:|---:|---:|---:|---:|
| Trước đặt | 12.000 | 0 | 0 | 0 | 0 |
| Chấp nhận O-610 | 2.000 | 0 | 0 | 0 | 0 |
| Giao K1 | 2.000 | 560 | 0 | 0 | 0 |
| Giao K2 | 2.000 | 1.000 | 0 | 0 | 0 |
| K1 đủ hạn | 2.560 | 440 | 560 | 0 | 0 |
| Chấp nhận trả B-1 | 6.240 | 440 | 560 | 320 | 4.000 |
| Hoàn tiền B thành công | 6.240 | 440 | 560 | 320 | 4.000 |
| K2 đủ hạn | **6.680** | **0** | **1.000** | **320** | **4.000** |

Tại lúc chấp nhận trả B: 2.560 − 320 + 4.000 = 6.240. Số tích ròng còn hiệu lực của O-610 là 1.000 − 320 = **680 điểm**, đúng bằng A-1 240 + A-2 240 + C-1 200.

Đối chiếu tổng cuối ca:

```text
Khả dụng cuối = ban đầu − điểm đổi đã tiêu + điểm đổi phục hồi + tích ròng
              = 12.000 − 10.000 + 4.000 + 680
              = 6.680 điểm
```

Không nói khách được “thưởng thêm 4.680 điểm vì trả hàng”. Trong mức tăng sau đặt có 4.000 là hoàn quyền đã tiêu của B, chỉ 680 là tích ròng từ các món còn giữ.

### 6.3. Đối chiếu tiền và hàng độc lập với điểm

Tiền thực thu 1.030.000đ; hoàn B 320.000đ; ròng còn 710.000đ. Giá trị các món khách giữ A-1/A-2/C-1 là 240.000 + 240.000 + 200.000 = 680.000đ; cộng phí giao 30.000đ bằng 710.000đ.

Không hoàn thêm 40.000đ tiền mặt cho phần B từng dùng điểm đổi, vì 4.000 điểm đã được phục hồi riêng. Không hoàn theo 400.000đ giá trước mã, và không cộng 320 điểm bị thu hồi thành một khoản tiền phải nộp. B-1 được nhận về vào khu kiểm tra; việc có được đưa lại lên tồn bán là quyết định chất lượng khác, không phải điều kiện để cộng điểm cho hàng khách đã trả.

### 6.4. Sản phẩm bàn giao: hợp đồng quyết định QD-O610

Các bảng tiền mục 5 và lịch/sổ mục 6.1–6.3 là dữ liệu đầu vào và đầu ra của cùng một đặc tả. Gói bàn giao dưới đây nối chúng thành quyết định có thể kiểm chứng; không phải một bộ tỷ lệ mới. Trước đặt chỉ có 12.000 điểm cũ; không có giao dịch điểm khác, không có điểm đang giữ trong ca chính và các mốc đều theo UTC+7.

| Thành phần của QD-O610 | Giá trị hoặc quy tắc đã chốt | Bằng chứng đầu ra để đối soát |
|---|---|---|
| Đối tượng quyền | Chủ M; O-610; A-1/A-2/B-1/C-1; phiên bản chính sách của mục 5 | Mỗi đơn vị có một nguồn tích; không gộp lịch hai chiếc A thành một hạn |
| Bản tiền | A-1/A-2: 240.000đ và 3.000 điểm đổi mỗi chiếc; B-1: 320.000đ và 4.000 điểm đổi; C-1: 200.000đ, không đổi điểm | Tiền hàng 1.000.000đ; thu cùng phí 1.030.000đ; điểm đổi đã tiêu 10.000 |
| Điều kiện mở và kết thúc chờ | Cần giao và xác nhận thu; hạn không sớm hơn giao + bảy ngày hoặc lúc xác nhận thu | K1: 560 tại 08/05 10:00; K2: 440 tại 10/05 15:00; không cấp trước biên |
| Quyết định trả RB-610 | Ngày 09/05 11:00 chấp nhận đúng B-1; bản giá các món giữ không đổi | Liên kết B-1 với thu hồi 320 tích, phục hồi 4.000 điểm đổi và nghĩa vụ hoàn tiền 320.000đ |
| Thực hiện từng chiều | Điều chỉnh điểm tại chấp nhận trả; hoàn tiền theo trạng thái khoản HTB-610 | Khi tiền còn chờ, điểm đã là 6.240 và chờ 440; callback tiền không tạo điều chỉnh điểm thứ hai |
| Giới hạn xử lý lại | Cùng nguồn giao/cấp hoặc cùng lượng đã được nhận trả không tạo quyền mới, dù mã nhận tin/hồ sơ khác | B-1 tối đa 320 tích bị loại và 4.000 điểm đổi phục hồi; tổng hoàn B tối đa 320.000đ theo hồ sơ hợp lệ |
| Kết thúc ca chính | A-1/A-2/C-1 còn ở khách; B-1 ở khu kiểm tra hàng trả; không có giữ cho lượng đã giao | 6.680 khả dụng, chờ 0, tích ròng 680; hoàn 320.000đ, tiền ròng 710.000đ; mã M100 không được cấp lại |

“Giới hạn xử lý lại” không chỉ dựa vào khóa của một thông báo. Đặc tả phải đối chiếu nguồn đơn vị và quyền đã thực hiện. Khi HTB-610 chưa có kết quả, 320.000đ đang xử lý vẫn chiếm hạn mức của nghĩa vụ hoàn B; một yêu cầu xem lại không được mở thêm một lệnh 320.000đ. Nếu có một khoản hoàn thất bại được xác nhận, việc thử lại là tiếp tục cùng nghĩa vụ, không phải một lần trả B hay một lần thu hồi điểm mới.

### 6.5. Vì sao chọn thiết kế này?

1. **Giữ tiền nền và lịch theo đơn vị:** A-1 và A-2 cùng giá nhưng khác ngày nhận. Liên kết nhỏ đến đơn vị cho phép cấp A-1 đúng hạn mà không cấp sớm A-2, đồng thời truy đúng 320 của B khi trả.
2. **Chọn chấp nhận trả làm mốc điều chỉnh quyền:** Kể từ mốc ấy B không còn được dùng làm căn cứ tích; chờ callback hoàn sẽ cho phép tiêu thưởng của hàng đã được chấp nhận trả. Trạng thái tiền vẫn phải hiển thị thật là đang chờ, không ghi đã hoàn chỉ vì điểm đã sửa.
3. **Tách phục hồi điểm đổi khỏi cấp điểm tích:** Khoản +4.000 trả lại quyền từng tiêu, có hạn dùng riêng 30 ngày; nó không được đưa vào báo cáo 680 tích ròng hay đổi thành 40.000đ hoàn tiền bổ sung.
4. **Đối soát quyền ròng thay vì xóa lịch sử:** Giữ 560 đã cấp và 320 đã thu hồi chứng minh được đường đi thực tế. Sửa 560 thành 240 sẽ che mất tác động của hồ sơ trả, làm khó phân biệt gửi lại và điều chỉnh có thẩm quyền.

### 6.6. Tiêu chí Given–When–Then cho gói QD-O610

| Mã | Given — dữ kiện trước hành động | When — sự kiện | Then — đầu ra phải khớp |
|---|---|---|---|
| CS-G1 | Đơn đã được chấp nhận và xác nhận thu đủ; chưa có giao nào | Xử lý thu hoặc mở lại trang đơn | Khả dụng 2.000 sau tiêu điểm đổi; tích 1.000 chỉ dự kiến, chờ 0; không cộng vì đã có tiền |
| CS-G2 | K1 giao A-1/B-1 và chưa đủ hạn | Nhận cùng kết quả giao qua hai lần tiếp nhận | Chỉ một nguồn 240 và 320; chờ 560, không phải 1.120; khả dụng vẫn 2.000 |
| CS-G3 | K1/K2 đã giao, không có trả; trước 08/05 10:00 | Đến đúng biên K1 rồi tác vụ chạy lại | Cấp đúng 560 một lần; khả dụng 2.560, chờ 440, giữ lịch K2 đến 10/05 15:00 |
| CS-G4 | Ca chính sau CS-G3, B-1 đủ điều kiện trả, chưa được nhận trả ở hồ sơ nào | Chấp nhận RB-610 ngày 09/05 11:00 | Thu hồi 320 tích, phục hồi riêng 4.000 đổi; khả dụng 6.240, chờ 440; duyệt 320.000đ tiền, chưa gọi là tiền đã hoàn |
| CS-G5 | RB-610 đã chấp nhận, HTB-610 đang chờ | Gửi lại RB-610 hoặc hồ sơ khác cùng B-1 | Trả kết quả/trạng thái đã xử lý hoặc xung đột cùng lượng; không thêm thu hồi, phục hồi hay lệnh hoàn vượt hạn mức |
| CS-G6 | HTB-610 thực sự thành công và không có giao dịch mới | Kết quả tiền đến hai lần, sau đó K2 đủ hạn | Ghi hoàn thành công 320.000đ một lần; cấp 440 K2 một lần; kết thúc 6.680, chờ 0, ròng tiền 710.000đ |
| CS-G7 | Nhánh độc lập: B được chấp nhận trả ngày 05/05 trước khi cấp K1 | Đến lần lượt hạn K1/K2 và thông báo giao B cũ tới lại | Hủy 320 chờ, không trừ khả dụng 320; +4.000 đổi một lần; chỉ cấp 240 A-1 rồi 440 K2; cuối vẫn 6.680 |
| CS-G8 | Nhánh độc lập: đủ hạn K1 và chấp nhận trả B cùng mốc 08/05 10:00, không có giao dịch khác | Hai quyết định được phân xử theo một thứ tự thực tế | Hoặc hủy chờ B rồi cấp A, hoặc cấp K1 rồi thu hồi B; sau cả hai cùng một phục hồi đổi, khả dụng 6.240, chờ 440, B không còn quyền tích |

### 6.7. Trường hợp biên: cùng thời điểm nhưng không được cộng hai lịch sử

CS-G7 và CS-G8 là các nhánh thay thế ca chính, không nối tiếp ngày 09/05. Với CS-G8, ngay trước mốc có 2.000 khả dụng và 1.000 chờ. Nếu trả được chấp nhận trước, bỏ 320 chờ B, cấp 240 A-1 và phục hồi 4.000 đổi: 2.000 + 240 + 4.000 = 6.240. Nếu cấp trước, 2.000 + 560 − 320 + 4.000 cũng bằng 6.240. Cả hai còn 440 chờ của K2; không được vừa hủy 320 chờ vừa thu hồi 320 khả dụng của B. Bảng lịch sử phải chỉ rõ thứ tự thật đã xảy ra thay vì ghi cả hai khả năng thành các bút toán của một tài khoản.

## 7. Thu hồi trong những nhánh khác nhau

Các nhánh trong mục này **thay thế** diễn biến trả B của ca chính, không cộng dồn vào bảng mục 6.

### 7.1. Trả khi điểm còn chờ

Giữ nguyên ca đến trước mốc K1 đủ hạn, nhưng chấp nhận trả B-1 ngày 05/05. Khi đó hủy 320 điểm chờ của B, không trừ 320 khỏi khả dụng vì B chưa từng được cấp. Phục hồi 4.000 điểm đổi theo chính sách, nên khả dụng từ 2.000 thành 6.000; điểm chờ còn 680.

Đến 08/05 chỉ cấp 240 điểm A-1; đến 10/05 cấp 440 của A-2/C-1. Cuối ca vẫn 6.680 nếu không có giao dịch khác. Kết quả cuối giống ca chính nhưng **đường đi và loại điều chỉnh khác nhau**, nên không thể thay lịch sử chờ bằng một khoản trừ khả dụng cho tiện.

### 7.2. Khách đã tiêu hết phần có thể thu hồi

Giả sử sau khi K1 đủ hạn, tài khoản có 2.560 điểm. Khách dùng 2.500 điểm cho một giao dịch khác đã được chấp nhận, chỉ còn 60 khả dụng; không có điểm đang giữ trong nhánh này. Khi B-1 được chấp nhận trả, cần thu hồi 320 điểm tích: bù được 60, còn **260 điểm phải bù**.

Đồng thời O-610 phải phục hồi 4.000 điểm đổi của B. Chính sách nhánh này cho phép điểm phục hồi bù phần phải bù trước: 4.000 bù 260, còn **3.740 khả dụng**, phần phải bù về 0. Khi K2 đủ hạn, thêm 440 thành **4.180**.

Đối chiếu độc lập: 12.000 − 10.000 − 2.500 + 4.000 + 680 = 4.180. Người xem có thể thấy các biến động +4.000, thu hồi 320 và giao dịch đổi 2.500; giao diện không nên chỉ hiện “hoàn 3.740 điểm” làm khách tưởng chỉ được phục hồi từng đó.

Nếu không có điểm đổi để phục hồi, phần phải bù 260 phải tồn tại đến khi có nguồn được phép bù theo chính sách. Không tự chuyển thành khoản thu ngân hàng, không từ chối nhận lại hàng chỉ vì điểm đã tiêu, và không cấp lại 320 như một khoản thưởng khi xử lý hoàn tiền.

### 7.3. Có điểm đang giữ cho một đơn khác

Nếu cùng tài khoản còn 60 khả dụng nhưng có 2.500 điểm đang giữ cho ý định đặt chưa chấp nhận, cần quyết định rõ quyền ưu tiên. Có thể chọn bảo vệ giữ đã được cam kết cho đến hết hạn, hoặc hủy/giảm giữ theo quy tắc có thông báo và bắt xác nhận lại tổng tiền của giỏ kia. Không được vừa dùng 2.500 để bù vừa cho giỏ kia tiêu đủ 2.500.

Bài này không mặc định quyền thu hồi luôn cao hơn quyền giữ. Đặc tả phải ghi được kết quả cho cả thời điểm trước và sau khi đơn kia đã được chấp nhận. Khi một phần giữ bị giải phóng, cần áp dụng việc bù phần phải bù trước khi tính số khả dụng mới nếu chương trình chọn cơ chế đó.

### 7.4. Hủy trước giao và điều chỉnh không liên quan đến hàng

- Hủy B trước giao: bỏ kế hoạch tích 320; nếu chưa có chờ thì không tạo bút toán hủy chờ giả. Quyền hoàn 4.000 điểm đổi theo chính sách hủy phải xử lý riêng.
- Hoàn 20.000đ vì thu phí giao thừa: ca chính không tích trên phí, nên không thu hồi điểm hàng. Không xem mọi giao dịch có nhãn “refund” là lý do trừ điểm.
- Giảm thêm tiền hàng sau bán: xác định khoản điều chỉnh có làm giảm nền tích theo chính sách không. Nếu có, tính quyền tích mới và chênh lệch, không lấy số tiền hoàn nhân một tỷ lệ bất kỳ khi còn các lớp giảm khác.
- Đổi B sang hàng khác: tách đóng quyền của B khỏi hình thành quyền hàng thay, tránh vừa giữ điểm B vừa cấp đủ điểm hàng mới hoặc trừ điểm B hai lần ở bước đổi và bước hoàn.

## 8. Những điều kiện thu hồi cần được viết thành quy tắc kiểm chứng

### 8.1. Chọn mốc đủ căn cứ, không chọn tên nút

“Khách bấm trả” chỉ là yêu cầu, chưa chắc đã có hàng trả hoặc điều kiện được chấp nhận. Chính sách có thể cho tạm giữ một phần quyền trong lúc xét, nhưng phải phân biệt biện pháp tạm thời với thu hồi cuối cùng. Ca chính chỉ điều chỉnh khi **chấp nhận trả đúng lượng**.

Nếu khách gửi yêu cầu rồi hủy trước chấp nhận, không phát sinh thu hồi. Nếu vận hành chấp nhận nhầm rồi điều chỉnh, tạo quyết định phục hồi có liên kết với điều chỉnh ban đầu. Nếu sau đó hồ sơ lại được chấp nhận, đối chiếu quyền ròng đã điều chỉnh, không lặp cả chuỗi cấp/trừ như một đơn mới.

### 8.2. Tính chênh lệch theo lượng còn đủ điều kiện

Có hai cách mô tả tương đương khi chính sách không đổi và phân bổ gốc đã chốt:

- Thu hồi đúng quyền điểm gắn đơn vị được chấp nhận trả.
- Tính quyền tích được giữ sau thay đổi, so với quyền ròng trước thay đổi, chỉ điều chỉnh chênh lệch chưa thực hiện.

Cách thứ hai cần thiết với thưởng theo ngưỡng. Ví dụ độc lập: chương trình thưởng thêm 500 điểm một lần cho giá trị hàng đủ điều kiện còn giữ từ 1.000.000đ. Giá trị giảm xuống 950.000đ có thể làm mất cả 500 điểm thưởng, ngoài điểm theo từng dòng. Khi đó phải có **quyền thưởng ngưỡng riêng**, không phân bổ bừa 500 điểm xuống dòng rồi vừa thu cả thưởng ở cấp đơn vừa thu phần phân bổ ở cấp dòng.

Nếu chính sách bảo lưu thưởng sau khi đã cấp, hoặc mất ngưỡng do lỗi bên bán được miễn thu hồi, ghi đúng ngoại lệ và căn cứ. Không tự áp dụng quy tắc khắt khe hơn tại thời điểm khách trả.

### 8.3. Khác biệt nguyên nhân và loại quyền

| Tình huống | Điều phải xác định | Không được mặc định |
|---|---|---|
| Khách đổi ý trả hàng | Lượng đủ điều kiện, chính sách được chấp thuận | Luôn thu lại mọi quyền cấp đơn |
| Bên bán không giao đủ | Có bảo lưu thưởng ngưỡng/hạng không? | Lỗi bán hàng làm khách mất toàn bộ quyền không có căn cứ |
| Hàng trả lỗi | Điểm theo hàng, điểm thưởng và quyền bồi hoàn | Mọi điều chỉnh đều là tiền phạt |
| Hoàn tiền do thao tác thu trùng | Có đơn vị hàng nào bị loại không? | Hai lần thu đồng nghĩa hai lần tích rồi một lần thu hồi |
| Khiếu nại khoản thu | Điểm bị tạm hạn chế hay thu hồi cuối? | Vừa phát sinh tranh chấp đã có kết luận hàng trả |
| Giao thiếu được bù sau | Lịch tích của lượng bù, nguồn liên kết | Tự dùng ngày giao đầu của lượng chưa bao giờ nhận |

## 9. Đồng thời, gửi lại và sự kiện đến muộn

### 9.1. Một kết quả nghiệp vụ phải chỉ tác động một lần

Thông báo giao A-1 đến lại, thao tác “xử lý điểm” chạy lại hoặc khách tải lại trang đều phải trả trạng thái của cùng quyền tích. Không sinh thêm 240 điểm chỉ vì một thông báo có mã tiếp nhận kỹ thuật mới nhưng vẫn mô tả cùng sự kiện giao của cùng đơn vị.

Tương tự, một hồ sơ trả R-B có thể tạo nhiều thông báo trạng thái; lần chấp nhận hợp lệ chỉ thu hồi 320 điểm một lần. Nếu nhân viên khác tạo R-B2 cho cùng B-1, cần kiểm tra lượng đã được nhận trả/đang được chấp nhận, không chỉ kiểm tra mã hồ sơ khác nhau.

### 9.2. Đủ hạn và chấp nhận trả cùng lúc

Nếu tác vụ cấp điểm và quyết định trả cùng xảy ra quanh hạn của B, hai kết quả cuối hợp lệ có thể là:

1. Trả được chấp nhận trước: hủy 320 chờ, không cấp B.
2. Cấp được xác nhận trước: cấp 320 rồi thu hồi 320 theo hồ sơ trả.

Cả hai phải kết thúc không còn quyền tích B, không chờ B và không trừ 320 hai lần. Lịch sử phải phản ánh thứ tự quyết định thật, không yêu cầu các thành phần độc lập tự đoán cùng một trạng thái toàn đơn.

### 9.3. Món cuối và đơn không được chấp nhận

Khách có thể thấy 320 điểm dự kiến cho B trong giỏ, nhưng một người khác giữ B cuối trước khi O-610 được chấp nhận. Nếu không tạo được cam kết hàng theo chính sách, không tiêu điểm đổi cuối cùng rồi để lại điểm tích cho một đơn không thể thực hiện. Điểm đổi đã giữ phải được giải phóng hoặc chuyển đúng trạng thái theo kết quả ý định đặt; điểm dự kiến không biến thành khả dụng.

Giữ hàng và giữ điểm đổi là hai nguồn lực nhưng cùng phải đi tới một kết quả thương mại có thể giải thích. Gửi lại một ý định đặt khi kết quả chưa biết cần trả kết quả hiện tại, không mở một lần giữ khác “đề phòng”.

### 9.4. Tiền đến sau hết hạn

Nhánh độc lập: đơn chưa có tiền, hết hạn giữ và bị hủy hợp lệ; B cuối đã được giao dịch khác cam kết. Sau đó có khoản tiền thực nhận đến muộn. Chính sách nhánh này không tiếp tục đơn và phải xử lý hoàn khoản thu muộn.

Ghi nhận thực thu và nghĩa vụ hoàn đúng một lần, nhưng không phục hồi điểm đổi đã giải phóng rồi tiêu lại nếu chưa có cam kết mới, không cấp điểm tích chỉ vì có tiền, không giành lại tồn của khách khác. Thông báo thu muộn lặp cũng không tạo lượt tích hay hoàn lặp. Nếu muốn tiếp tục bằng phương án khác, đó là đề xuất mới cần hàng, quyền và chấp thuận phù hợp, không phải tự sửa đơn cũ.

## 10. Dữ liệu và luồng để bàn giao yêu cầu

### 10.1. Bộ dữ kiện tối thiểu

| Nhóm | Thông tin cần giữ | Dùng để giải thích điều gì? |
|---|---|---|
| Chủ quyền | Tài khoản/chủ thể được tích tại lúc chốt; liên kết khi có thay đổi định danh hợp lệ | Không cộng cho tài khoản đang đăng nhập thay vì chủ giao dịch |
| Nguồn hàng | Đơn, dòng, đơn vị/nhóm lượng, bản tiền | Điểm nào thuộc lượng nào |
| Chính sách | Phiên bản, tỷ lệ, nền, làm tròn, hạn chờ, hạn dùng, ngoại lệ | Vì sao không dùng chương trình hiện tại |
| Lịch | Giao thực tế, xác nhận thu, bắt đầu/chấm dứt chờ, lúc xử lý | Đủ hạn chưa, có thông tin đến trễ không |
| Quyền tích | Dự kiến, chờ, cấp, hủy chờ, thu hồi, phục hồi do điều chỉnh | Số ròng còn hiệu lực |
| Quyền đổi | Điểm đã dùng phân bổ và phần phục hồi | Không hoàn hai lần hoặc quy thành tiền sai |
| Nguồn trả | Khoản thu, phân bổ khi cần, khoản hoàn theo nguồn và trạng thái | Thu hồi điểm không bị lặp theo mỗi khoản hoàn |
| Hồ sơ điều chỉnh | Lượng được chấp nhận, lý do, người quyết định, liên kết đảo | Có đủ căn cứ để thay đổi quyền chưa |
| Đối soát | Định danh sự kiện và kết quả đã xử lý; lượng/điểm đã điều chỉnh | Phân biệt gửi lại với giao dịch mới |

Không cần lưu lại mọi dữ liệu cá nhân để chứng minh một khoản 320 điểm. Chỉ giữ định danh và bằng chứng phục vụ quyền giao dịch trong phạm vi được phép; nội dung nghiệp vụ cần chỉ rõ ai có thể xem hoặc sửa quyết định, không biến báo cáo điểm thành bản sao đầy đủ thông tin thanh toán.

### 10.2. Luồng quyết định theo từng phần quyền

```mermaid
flowchart TD
    A["Nhận sự kiện của đơn vị hàng"] --> B{"Cùng kết quả đã xử lý?"}
    B -- "Có" --> C["Trả lịch sử và trạng thái hiện tại"]
    B -- "Không" --> D{"Hủy hoặc chấp nhận trả hợp lệ?"}
    D -- "Có" --> E{"Quyền tích đang ở đâu?"}
    E -- "Dự kiến hoặc chờ" --> F["Bỏ dự kiến hoặc hủy chờ đúng lượng"]
    E -- "Đã được cấp" --> G["Thu hồi chênh lệch chưa xử lý"]
    G --> H["Bù nguồn được phép và ghi phần còn phải bù"]
    F --> I["Xử lý riêng phục hồi điểm đổi nếu đủ căn cứ"]
    H --> I
    D -- "Không" --> J{"Đủ căn cứ giao và thu?"}
    J -- "Chưa" --> K["Giữ dự kiến hoặc chờ điều kiện còn thiếu"]
    J -- "Đủ" --> L{"Đủ hạn và lượng còn đủ điều kiện?"}
    L -- "Chưa" --> M["Giữ lịch chờ đúng mốc"]
    L -- "Đủ" --> N["Cấp phần quyền chưa cấp"]
    I --> O["Ghi liên kết và đối soát tiền lượng điểm"]
    N --> O
```

Sơ đồ không thay bảng chính sách. “Xử lý riêng” phải nói rõ mốc, số điểm, hạn dùng và tương tác với phần phải bù. Luồng cấp cũng phải xét lượng đã được chấp nhận trả, kể cả khi thông báo giao tới trễ hơn thông báo trả.

## 11. Ma trận tiêu chí nghiệm thu

Các ca N01–N24 dùng chính sách ca chính trừ nơi nêu rõ nhánh độc lập. Bảng tập trung kết quả có thể đối chiếu, không chỉ kiểm tra thông báo “thành công”.

| Mã | Dữ kiện và hành động | Kết quả phải quan sát được |
|---|---|---|
| N01 | Giỏ dự kiến 1.000 điểm, khách chỉ tải lại | Không đổi số dư khả dụng hoặc tạo điểm chờ |
| N02 | O-610 đã thu đủ, chưa giao | Khả dụng 2.000 sau đổi điểm; tích mới chỉ dự kiến |
| N03 | K1 giao A-1/B-1 hợp lệ | Chờ tăng 560; khả dụng chưa tăng |
| N04 | Cùng xác nhận K1 được gửi hai lần | Chờ vẫn 560; một nguồn quyền trên mỗi đơn vị |
| N05 | K2 giao ngày 03 lúc 15:00 | Chờ tổng 1.000, có hai hạn 08/05 10:00 và 10/05 15:00 |
| N06 | Trước 08/05 10:00 một đơn vị thời gian | K1 chưa được cấp chỉ vì đã sang cùng ngày |
| N07 | Đúng 08/05 10:00, không có hồ sơ loại lượng | Chuyển 560 một lần; khả dụng 2.560; chờ 440 |
| N08 | Tác vụ đủ hạn K1 chạy lại | Không cấp thêm 560 |
| N09 | Nhánh trả B được chấp nhận ngày 05 | Hủy 320 chờ, không trừ khả dụng 320; phục hồi 4.000 riêng |
| N10 | Ca chính chấp nhận trả B ngày 09 | Thu hồi 320 đã cấp; phục hồi 4.000; khả dụng 6.240 |
| N11 | R-B gửi lại khi khoản hoàn 320.000đ đang chờ | Không thu hồi thêm 320 hoặc phục hồi thêm 4.000 |
| N12 | Khoản hoàn R-B thành công và thông báo lặp | Tiền hoàn một lần, điểm không thay đổi thêm |
| N13 | Một hồ sơ khác cùng nhận trả B-1 | Không chấp nhận điều chỉnh vượt một đơn vị hoặc vượt 320 điểm |
| N14 | Đúng hạn K2 sau khi B đã trả | Cấp 440, không xét lại A/C theo tổng đơn đã giảm; cuối 6.680 |
| N15 | Chương trình hiện tại đổi sang 2 điểm/1.000đ | O-610 vẫn theo bản đã chốt, không cấp thêm hoặc thu theo tỷ lệ mới |
| N16 | Hoàn tiền do phí giao bị thu thừa, không đổi hàng | Không trừ điểm hàng vì nền ca chính loại phí |
| N17 | Nhánh đã tiêu 2.500 sau K1 | Thu hồi 320 từ 60 khả dụng và 260 phải bù; phục hồi 4.000 bù còn 3.740 |
| N18 | Nhánh có 2.500 điểm đang giữ cho ý định khác | Không vừa lấy giữ để bù vừa cho đơn khác tiêu nguyên số đó; kết quả theo chính sách ưu tiên được chọn |
| N19 | Cấp đủ hạn và chấp nhận trả B đồng thời | Cuối không còn quyền tích B, không chờ B, không thu hồi vượt 320 |
| N20 | Giao đến trễ sau khi B đã được chấp nhận trả | Không cấp lại 320 B chỉ vì vừa nhận thông báo giao |
| N21 | Nhánh COD: xác nhận thu đến sau ngày giao bảy ngày | Chỉ cấp khi đủ căn cứ thu; giữ mốc giao gốc, không lùi quyền tiêu vào quá khứ |
| N22 | B cuối thuộc đơn khác, ý định đặt bị từ chối | Không tích khả dụng, không tiêu/giữ điểm đổi thêm do gửi lại |
| N23 | Nhánh hủy hợp lệ rồi nhận tiền muộn, không tiếp tục | Ghi thực thu/nghĩa vụ hoàn một lần; không cấp điểm tích hoặc giành lại B |
| N24 | Đối chiếu kết thúc ca chính | 680 điểm tích ròng; 4.000 điểm đổi phục hồi; 6.680 khả dụng; 320.000đ hoàn và 710.000đ tiền ròng |

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả trong nghiệp vụ | Cách sửa yêu cầu |
|---|---|---|
| Cộng toàn bộ khi có đơn mới | Đơn không được giao vẫn tạo quyền tiêu | Tách dự kiến và căn cứ đủ điều kiện theo đơn vị |
| Chỉ dùng trạng thái thanh toán | Trả tiền trước được tích cả phần chưa nhận | Kết hợp bằng chứng giao với điều kiện thu đã chọn |
| Chờ toàn đơn hoàn tất | Phần giao đầu bị kéo dài vô cớ | Lưu lịch theo phần lượng nếu chương trình hứa theo lúc nhận |
| Tính bảy ngày từ mỗi lần xử lý | Chạy lại làm đổi hạn, khách không đoán được | Chốt mốc sự kiện và công thức hạn |
| Trừ ngay khi khách bấm yêu cầu trả | Hồ sơ bị từ chối vẫn làm mất quyền | Phân biệt yêu cầu, tạm hạn chế và chấp nhận cuối |
| Trả khi chờ vẫn trừ khả dụng | Mất điểm cũ dù chưa từng được hưởng điểm mới | Hủy đúng quyền chờ của lượng trả |
| Mỗi khoản hoàn tiền lại thu hồi | Hoàn nhiều nguồn hoặc thông báo lặp trừ nhiều lần | Gắn một điều chỉnh quyền với hồ sơ/lượng được chấp nhận |
| Phục hồi điểm đổi thành điểm tích | Báo cáo thưởng và hạn dùng sai, dễ hoàn cả tiền lẫn điểm | Dùng hai loại quyền và hai chiều biến động riêng |
| Hoàn tiền thu thừa cũng trừ điểm | Không đổi hàng nhưng khách mất thưởng | Xác định khoản hoàn có thay đổi nền tích hay không |
| Dùng chính sách mới cho đơn cũ | Khách không thể đối chiếu cam kết lịch sử | Giữ bản nền/tỷ lệ/làm tròn và mốc chốt |
| Thu hồi bằng tổng giảm chia tổng đơn | Sai giữa dòng có/không tích và khác số lượng | Thu theo nguồn đơn vị hoặc chênh lệch quyền có phân bổ |
| Điểm đã tiêu thì bỏ qua thu hồi | Khách tiêu sớm được giữ thưởng của hàng trả | Ghi phần phải bù cùng chính sách bù minh bạch |
| Tự dùng điểm đang giữ nhưng không đổi đơn khác | Một điểm tài trợ hai giao dịch | Giải quyết giữ và quyền của đơn kia nhất quán |
| Xóa khoản cấp gốc rồi sửa tổng | Không giải thích được thông báo lặp và phục hồi nhầm | Ghi biến động bù có liên kết và lý do |

## Bài thực hành

### Bài 1. Chọn mốc cộng thay vì chọn nhãn đơn

Chính sách giả định: 1 điểm/1.000đ tiền hàng sau giảm; tính xuống từng đơn vị; phí giao không tích. Điểm khả dụng khi vừa đủ bảy ngày từ lúc giao và đã xác nhận thu. Đơn D có X nền 180.000đ và Y nền 120.000đ; thu đủ ngày 01/06/2027 09:00. X giao ngày 02/06 lúc 10:00; Y giao ngày 05/06 lúc 16:00. Không đổi điểm ở đơn D, tài khoản ban đầu có 500 điểm. Y được chấp nhận trả ngày 08/06 lúc 11:00, tiền hoàn ngày 10/06.

1. Lập lượng điểm chờ sau mỗi lần giao và hạn của từng đơn vị.
2. Nêu biến động ngày 08/06 và ngày 09/06 lúc 10:00.
3. Đến 12/06 lúc 16:00 khách còn bao nhiêu điểm khả dụng, điểm chờ và điểm tích ròng từ D?
4. Thông báo hoàn Y gửi hai lần có làm thay đổi kết quả không? Nêu lý do bằng nguồn quyền.

<details>
<summary>Đối chiếu bài 1</summary>

1. X tạo 180 chờ, hạn 09/06 10:00; Y tạo 120 chờ, hạn 12/06 16:00. Sau giao X chờ 180; sau giao Y chờ 300. Tiền đã thu đủ không làm Y được tích trước giao.
2. Ngày 08 chấp nhận trả Y: hủy 120 chờ, không trừ 120 khỏi 500 khả dụng. Ngày 09 đúng 10:00 cấp 180 của X, khả dụng 680, chờ 0.
3. Đến ngày 12 không cấp Y vì quyền ấy đã hủy; khả dụng 680, chờ 0, tích ròng của D là 180.
4. Không đổi. Cùng lượng Y đã bị loại một lần tại quyết định trả; xác nhận hoàn là bước tiền, không phải nguồn để thu hồi quyền Y lần nữa.

</details>

### Bài 2. Đối chiếu tiền, điểm đổi và thu hồi sau khi khách đã tiêu

Bài này độc lập với O-610. Khách có 5.000 điểm; dùng 2.000 để giảm 20.000đ cho U/V. Giá sau giảm thương mại nhưng trước đổi điểm: U 180.000đ, V 120.000đ. Phân bổ giảm do đổi điểm theo tỷ trọng 180:120. Phí giao 15.000đ không tích. Tích 1 điểm/1.000đ nền sau đổi điểm, xuống từng đơn vị. Đã thu đủ và hai món đều đã đủ hạn cấp. Sau đó khách dùng 3.200 điểm cho giao dịch khác đã chấp nhận; không có điểm đang giữ. V được chấp nhận trả, bảo lưu tiền U, phí không hoàn, phục hồi điểm đổi V; điểm phục hồi được dùng bù phần phải bù trước.

1. Tính tiền hàng U/V, điểm đổi phân bổ, điểm tích từng món và tổng tiền thực thu.
2. Tính khả dụng ngay trước lần trả V.
3. Tính điểm phải thu hồi, số thiếu cần bù trước khi phục hồi điểm đổi, rồi số khả dụng cuối.
4. Tính tiền hoàn và tiền ròng còn giữ. Chỉ ra vì sao không cộng thêm phần giảm do điểm vào khoản tiền hoàn.

<details>
<summary>Đối chiếu bài 2</summary>

1. Tỷ trọng U/V là 60%/40%. Giảm điểm U 12.000đ = 1.200 điểm; V 8.000đ = 800 điểm. Tiền hàng U 168.000đ, V 112.000đ; tích 168 và 112, tổng 280. Thực thu 280.000 + 15.000 = 295.000đ.
2. Sau dùng 2.000 còn 3.000; sau cấp 280 có 3.280; sau giao dịch khác tiêu 3.200 còn 80.
3. Thu hồi tích V 112: bù 80, còn phải bù 32. Phục hồi 800 điểm đổi: 32 bù thiếu, 768 khả dụng. Đối chiếu tổng: 5.000 − 2.000 − 3.200 + 800 + 168 = 768.
4. Hoàn tiền V 112.000đ; ròng 183.000đ = U 168.000 + phí 15.000. Đã phục hồi 800 điểm tương ứng phần giảm V nên hoàn thêm 8.000đ tiền mặt sẽ hoàn hai lần quyền đã sử dụng.

</details>

### Bài 3. Thiết kế điều kiện xử lý đồng thời và điểm thưởng ngưỡng

Bài này độc lập. Đơn E không đổi điểm, đã thu đủ và giao đủ; 1.200 điểm tích thường đã được cấp theo nền hàng 1.200.000đ. Có thêm quyền thưởng ngưỡng T500: 500 điểm nếu nền hàng còn giữ từ 1.000.000đ; cấp cùng mốc, phải thu hồi nếu mất ngưỡng, trừ ngoại lệ lỗi bên bán được phê duyệt. Tài khoản chỉ có các điểm của E, chưa tiêu hay giữ điểm. Món Z có nền 300.000đ và 300 điểm tích, được chấp nhận trả vì khách đổi ý. Khoản hoàn Z đang chờ. Hai nhân viên gửi quyết định cùng Z qua hai hồ sơ khác nhau; đồng thời một thông báo giao Z cũ được gửi lại.

1. Tính quyền tích thường, thưởng ngưỡng và khả dụng phải còn sau lần trả hợp lệ.
2. Viết kết quả cho hai hồ sơ và thông báo giao cũ để không điều chỉnh lặp.
3. Nếu hoàn tiền Z thành công sau ba ngày, điểm có thay đổi thêm không?
4. Trong nhánh thay thế độc lập, Z bị trả do lỗi bên bán và đã có quyết định bảo lưu T500. Kết quả khác gì và cần lưu căn cứ nào?

<details>
<summary>Đối chiếu bài 3</summary>

1. Nền hàng giữ 900.000đ, dưới ngưỡng 1.000.000đ. Thu hồi 300 tích thường của Z và 500 thưởng T500; còn 900 tích thường, 0 thưởng ngưỡng, khả dụng 900. T500 là quyền riêng, không vừa thu toàn bộ 500 vừa thu một phần phân bổ 500 xuống Z.
2. Chỉ một quyết định nhận trả cùng một đơn vị Z được chấp nhận. Hồ sơ kia trả trạng thái lượng đã được xử lý hoặc xung đột, không trừ thêm 300/500. Thông báo giao cũ không tạo thêm quyền, không khôi phục Z và không làm lại hạn chờ.
3. Không. Mốc điều chỉnh quyền là chấp nhận trả; khoản tiền thành công chỉ đóng bước thực hiện tiền của cùng hồ sơ.
4. Vẫn thu hồi 300 tích thường của hàng trả; giữ T500 theo ngoại lệ được phê duyệt. Khả dụng 1.400 = 900 + 500. Lưu chính sách/điều khoản ngoại lệ, nguyên nhân lỗi bên bán, quyết định có thẩm quyền và liên kết với T500, thay vì chỉ ghi tay “không trừ”. Nhánh này không cộng tiếp vào kết quả 900 của nhánh khách đổi ý.

</details>

### Bài 4. Thiết kế lịch cấp với xác nhận thu muộn và thu hồi sau khi điểm đã tiêu

Tình huống độc lập O-940, múi giờ UTC+7. Khách có 50 điểm khả dụng ban đầu, không đổi điểm cho đơn này, không có giữ/hết hạn/giao dịch điểm khác ngoài các sự kiện dưới đây. Đơn có P-1 và P-2, nền mỗi chiếc 250.900đ, cùng Q-1 nền 199.900đ; phí giao 20.000đ không tích. Không có mã hoặc giảm khác. Tích xuống từng đơn vị theo 1 điểm/1.000đ; khoản lẻ không chuyển sang đơn vị khác. Bản chính sách yêu cầu cả giao và xác nhận thu, không khả dụng sớm hơn giao + bảy ngày và lúc xác nhận thu. Quyền tích còn dự kiến khi chưa đủ căn cứ thu; chỉ phần đủ căn cứ nhưng chưa đủ hạn mới vào chờ. Không có thưởng ngưỡng.

P-1 giao 01/07/2027 10:00; P-2/Q-1 giao 03/07 15:00. Khoản COD đã thực thu đủ, nhưng bằng chứng xác nhận hợp lệ cho cả 721.700đ chỉ được ghi nhận ngày 10/07 12:00. Q-1 đã được chấp nhận trả ngày 09/07 11:00; khoản hoàn của Q được chờ xác minh tiền thu, không phục hồi quyền tích Q. Chính sách bảo lưu tiền P và không hoàn phí. Sau lúc đủ căn cứ thu, ngày 10/07 12:30 khách tiêu 280 điểm cho giao dịch khác đã được chấp nhận; không còn điểm giữ. Ngày 10/07 14:00 chấp nhận trả đúng P-1; hoàn P-1 đang chờ. Thu hồi điểm tích ngay tại chấp nhận trả; phần không còn để trừ ghi phải bù. Điểm tích mới đủ hạn sẽ bù phần phải bù trước, chỉ dư mới khả dụng. Các khoản hoàn Q/P-1 cuối cùng đều được xác nhận thành công đúng một lần.

1. Lập bảng nền, điểm tích dự kiến và hạn giao + bảy ngày từng đơn vị. Đối chiếu số thực thu.
2. Lập sổ khả dụng/chờ/phải bù sau các mốc 09/07 11:00 và 10/07 12:00, 12:30, 14:00, 15:00. Nêu riêng số tích đã cấp và thu hồi; không ghi quyền tiêu ngược về ngày 08/07.
3. Tính các nghĩa vụ hoàn tiền Q/P-1, hạn mức khi còn chờ và tiền ròng khi cả hai hoàn thành; giải thích vì sao bù điểm không tạo thêm một khoản thu hoặc hoàn tiền.
4. Viết ít nhất bốn ca Given–When–Then cho hai hồ sơ cùng P-1, giao cũ tới lại, xác nhận thu tới lại và kết quả hoàn lặp.
5. Nêu dữ liệu bàn giao tối thiểu và hai thông báo ngắn cho khách tại 14:00/15:00, phân biệt khoản hoàn còn chờ với điểm đã điều chỉnh.

<details>
<summary>Đối chiếu bài 4</summary>

1. P-1/P-2 cùng có 250 điểm, Q-1 có 199, tổng dự kiến 699. Nền hàng 250.900 × 2 + 199.900 = 701.700đ; cộng phí 20.000đ đúng 721.700đ thực thu. Hạn theo giao: P-1 ngày 08/07 10:00; P-2/Q-1 ngày 10/07 15:00. Xác nhận thu chỉ có lúc 10/07 12:00 nên P-1 không khả dụng từ ngày 08; Q đã bị loại trước căn cứ thu, không bao giờ được cấp trong ca này.
2. Sổ kết quả sau mỗi mốc:

   | Mốc | Khả dụng | Chờ | Phải bù | Tích đã cấp lũy kế | Tích đã thu hồi lũy kế | Giải thích |
   |---|---:|---:|---:|---:|---:|---|
   | 09/07 11:00 | 50 | 0 | 0 | 0 | 0 | Bỏ 199 dự kiến Q; chưa có quyền chờ/khả dụng để trừ |
   | 10/07 12:00 | 300 | 250 | 0 | 250 | 0 | Cấp P-1 ngay vì đã quá hạn giao; P-2 chờ tới 15:00; không mở lại Q |
   | 10/07 12:30 | 20 | 250 | 0 | 250 | 0 | Tiêu 280 cho giao dịch khác một lần |
   | 10/07 14:00 | 0 | 250 | 230 | 250 | 250 | Thu hồi quyền 250 của P-1, bù 20 sẵn có, thiếu 230; P-2 chưa đủ hạn không bị tiêu trước |
   | 10/07 15:00 | 20 | 0 | 0 | 500 | 250 | Cấp 250 P-2: 230 bù phần thiếu, 20 thành khả dụng; không cấp lại P-1/Q |

   “Đã thu hồi 250” trong sổ quyền gồm 20 đã bù ngay và 230 phải bù tại 14:00, không có nghĩa đã rút thêm 230 khỏi một nguồn khả dụng chưa tồn tại. Sổ thực hiện bù và sổ quyền phải thể hiện cả hai phần. Đối chiếu cuối: 50 ban đầu − 280 đã tiêu + 250 tích ròng P-2 = 20; không có điểm đổi phục hồi để cộng thêm.
3. Hoàn Q 199.900đ và P-1 250.900đ; lũy kế 450.800đ. Khi một hoặc cả hai lệnh chưa có kết quả, phần đã gửi còn chiếm hạn mức tương ứng; xem lại hồ sơ không được mở thêm một lệnh đủ số tiền. Thực thu 721.700đ − tổng hoàn đã thành công 450.800đ = 270.900đ, đúng P-2 250.900đ + phí 20.000đ. Điểm phải bù 230 là nghĩa vụ trong chương trình điểm, không phải tự thu 230đ hay giảm bớt hoàn tiền; khoản điểm mới dùng bù cũng không tạo một lần hoàn tiền mới.
4. Bốn GWT mẫu: (a) P-1 đã được chấp nhận trả, khi hồ sơ thứ hai cùng đơn vị được gửi, thì trả kết quả lượng đã xử lý/xung đột, không thu hồi thêm 250 hoặc duyệt tiền lần hai; (b) Q đã bị loại, khi giao cũ đến lại, thì Q không được mở lịch/cấp 199; (c) xác nhận thu đủ đã xử lý lúc 12:00, khi cùng bằng chứng đến lần nữa, thì không cấp lại P-1 hoặc tạo thêm chờ P-2; (d) khoản hoàn P-1 đã thành công, khi callback lặp, thì tiền đã hoàn vẫn 250.900đ cho P-1 và điểm không biến động. Mỗi ca phải đối chiếu cả nguồn đơn vị và nghĩa vụ, không chỉ mã thông báo.
5. Bàn giao: chủ tài khoản; đơn/đơn vị; bản tiền/nền/tỷ lệ/làm tròn; mốc giao và lúc nhận tin; bằng chứng thu đủ và thời điểm xác nhận; nguồn quyền dự kiến/chờ/cấp; hồ sơ nhận trả; số thu hồi, số đã bù, còn phải bù; liên kết khoản hoàn và trạng thái; dấu vết xử lý lại cùng lý do. Tại 14:00 có thể nói: “Điểm tích của P-1 đã được điều chỉnh: 0 điểm dùng được, 230 điểm cần bù; 250 điểm P-2 còn chờ. Hoàn 250.900đ cho P-1 đang xử lý.” Tại 15:00: “P-2 vừa đủ hạn 250 điểm: 230 bù phần còn thiếu, 20 điểm dùng được. Trạng thái hoàn tiền được theo dõi riêng.” Không báo tiền đã về nếu chưa có xác nhận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phải lưu cả mốc giao thực tế và lúc hệ thống nhận thông tin thay vì cứ cộng bảy ngày từ lúc tác vụ chạy?
2. Khi trả được chấp nhận trong thời gian chờ, vì sao không trừ một số điểm tương ứng khỏi khả dụng cũ của khách?
3. Một khoản hoàn chỉ sửa phí giao bị thu thừa có nhất thiết làm giảm điểm tích của hàng mua không?
4. Hai món có nền 1.600đ mỗi món tạo bao nhiêu điểm nếu làm tròn xuống từng đơn vị? Vì sao cách làm tròn tổng đòi hỏi thêm bản phân bổ?
5. Điểm của hàng trả đã được tiêu ở giao dịch khác. Có được bỏ qua thu hồi hoặc tự lấy tiền ngân hàng để bù không?
6. Cấp đủ hạn và chấp nhận trả xảy ra cùng thời điểm. Cần cố ép mọi hệ thống luôn “trả trước” hay cần giữ điều kiện kết quả nào?

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Mốc giao xác định hạn chính sách, còn lúc nhận tin giải thích khi nào hệ thống đủ bằng chứng để xử lý. Chạy lại không được đẩy hạn liên tục hoặc cho khách quyền tiêu ngược về thời điểm chưa đủ căn cứ thu; phải xét cả lượng đã trả trước khi cấp trễ.
2. Phần chờ chưa từng trở thành quyền tiêu. Hủy đúng phần chờ của nguồn hàng trả giữ nguyên điểm cũ; trừ khả dụng sẽ thu hồi một quyền chưa cấp. Nếu có điểm đổi phải phục hồi thì đó là chiều riêng, không lấy nó để che lỗi trừ nhầm.
3. Không. Cần xác định khoản hoàn có làm thay đổi nền tích không; ca chính loại phí giao nên chỉ sửa tiền phí, không loại quyền tích của đơn vị khách vẫn giữ. Tên giao dịch “hoàn tiền” không đủ làm căn cứ thu hồi điểm hàng.
4. Mỗi món được 1 nên tổng 2 điểm. Nếu làm tròn tổng 3.200đ thì được 3; phải chốt món mang 2, món mang 1 và lưu ổn định để khi trả một món không tùy tiện thu cả 3 hoặc mất dấu phần dư.
5. Không được bỏ qua nghĩa vụ thu hồi và cũng không được tự lấy tiền ngân hàng. Ghi quyền phải thu hồi và phần chưa thể bù; áp dụng nguồn/thứ tự bù đã được chốt, bảo vệ điểm đang giữ theo chính sách. Đây không phải quyền tự rút tiền, và giao dịch đổi cũ vẫn cần dấu vết riêng.
6. Có thể có các thứ tự hợp lệ khác nhau, nhưng mỗi nguồn chỉ được thực hiện một lần và cuối phải khớp quyền ròng của lượng còn đủ điều kiện. Hàng đã được chấp nhận trả không còn chờ hay tích hiệu lực; không vừa hủy chờ vừa thu hồi khả dụng cho cùng phần quyền. Lịch sử ghi đúng thứ tự thật.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu nền sau từng lớp giảm trên từng đơn vị; phí/quà/nguồn số dư được phân loại rõ, không lấy tổng chuyển khoản làm nền mặc định.
- [ ] Chốt làm tròn và phân bổ phần dư nếu có; tính lại cùng dữ kiện cho cùng số điểm kể cả đổi thứ tự hiển thị.
- [ ] Kiểm tra điểm trên giỏ chỉ dự kiến, chưa giao/đủ căn cứ thu không tự khả dụng; mốc chờ có điều kiện cụ thể.
- [ ] Kiểm thử trước/đúng/sau hạn từng đơn vị và quy đổi UTC+7 nhất quán; tác vụ chạy lại không làm đổi hạn.
- [ ] Giao nhiều đợt tạo đúng lịch theo lượng; cấp phần đầu không kéo phần sau đến sớm hay bắt phần đầu chờ toàn đơn.
- [ ] Trả trước hạn chỉ hủy phần chưa cấp; trả sau hạn thu hồi đúng quyền đã cấp của đơn vị, không trừ hai loại cùng lúc.
- [ ] Tách điểm tích bị loại, điểm đổi được phục hồi cùng hạn dùng, nghĩa vụ hoàn tiền và trạng thái thực hiện khoản hoàn.
- [ ] Với điểm đã tiêu/đang giữ, kiểm chứng số bù, phần phải bù và ưu tiên nguồn đã chốt; không tạo khả dụng âm hay tự thu tiền ngoài chính sách.
- [ ] Gửi lại giao/thu/cấp/trả/hoàn không lặp quyền; hai hồ sơ khác mã cùng đơn vị không vượt lượng hoặc hạn mức.
- [ ] Phân xử cấp đủ hạn và nhận trả đồng thời, thông báo giao đến trễ, hủy rồi thu muộn; cuối khớp tiền, hàng và điểm.
- [ ] Đối chiếu ca O-610: tích ròng 680, phục hồi đổi 4.000, khả dụng 6.680; hoàn 320.000đ và ròng tiền 710.000đ.
- [ ] Lưu bản chính sách, nguồn đơn vị và liên kết điều chỉnh có thể giải thích; phân quyền xem/sửa, không sao chép dữ liệu thanh toán thừa.

## Ghi nhớ

Điểm cốt lõi của bài là dựng được lịch và nguồn quyền theo hàng thực mua, thực nhận và còn được giữ. Khi căn cứ tiền, hàng, chính sách và các lần điều chỉnh đã tách rõ, BA có thể giải thích vì sao một phần đang chờ, một phần được dùng và một phần phải thu hồi mà không làm sai tiền hoàn hoặc nhân đôi quyền lợi qua các lần gửi lại.

## Tài liệu tham khảo

1. [Talon.One — Manage loyalty programs](https://docs.talon.one/docs/product/loyalty-programs/manage-loyalty-programs). Tra các lựa chọn ngày kích hoạt, hạn dùng và cách đảo điểm khi trả một phần; dùng để xác định rõ tham số chính sách, không coi bảy ngày trong bài là mặc định của công cụ.
2. [Talon.One — Use negative points](https://docs.talon.one/docs/product/loyalty-programs/profile-based/use-negative-points). Tra cách biểu diễn phần thu hồi thiếu nguồn và bù khi điểm mới khả dụng. Đây là tham chiếu mô hình tùy cấu hình, không buộc chương trình phải dùng tài khoản âm hoặc đồng nhất nó với nợ tiền.
3. [Square — Search for Balance-Changing Loyalty Events](https://developer.squareup.com/docs/loyalty-api/loyalty-events). Tra sổ sự kiện thay đổi điểm, nguồn tích, đổi và điều chỉnh để thiết kế khả năng giải thích lịch sử. Cơ chế tự điều chỉnh của một nền tảng phải được đối chiếu với mốc nghiệp vụ đã chọn trước khi tích hợp, không chạy thêm một đường thu hồi song song.
