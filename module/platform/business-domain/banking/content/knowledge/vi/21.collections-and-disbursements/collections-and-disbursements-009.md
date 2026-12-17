# Đối tác báo thành công nhưng khách hàng chưa được trừ tiền

Trong dịch vụ thu hộ qua đối tác, đối tác có thể thông báo giao dịch thành công trong khi tài khoản của khách hàng tại ngân hàng chưa có bút toán Ghi Nợ. Đây là sai lệch giữa trạng thái nghiệp vụ ở đối tác và trạng thái tài chính tại ngân hàng. Ngân hàng phải xác định đối tác đang gọi “thành công” theo nghĩa nào, lệnh thu đã được ngân hàng chấp nhận hay chưa, tài khoản khách hàng đã bị trừ tiền hay mới chỉ giữ chỗ, và tiền thanh toán giữa các bên đã được quyết toán hay chưa.

**Đối tác báo thành công không tự chứng minh tài khoản khách hàng đã bị Ghi Nợ.** Ngân hàng chỉ được xác nhận đã thu tiền từ khách hàng khi có bằng chứng ghi sổ hoặc trạng thái tài chính tương đương được sản phẩm cho phép. Nếu đối tác đã cung cấp hàng hóa/dịch vụ nhưng ngân hàng chưa thu được tiền, phải xác định bên đang chịu khoản phải thu hoặc rủi ro thanh toán; không tự động tạo một lệnh thu mới bằng mã khác để bù vào.

Bài này lấy luồng **thu hộ** làm trọng tâm: khách hàng là người trả tiền, tài khoản khách hàng là nguồn Ghi Nợ và đối tác là đơn vị khởi tạo/nhận kết quả thu. Phần cuối phân biệt với **chi hộ**, nơi ngân hàng thường Ghi Nợ tài khoản nguồn vốn/đối tác và Ghi Có người nhận; không mặc định tài khoản khách hàng nhận bị trừ tiền. Các ví dụ bút toán chỉ minh họa quan hệ Nợ/Có; tài khoản cụ thể phụ thuộc hợp đồng và sơ đồ kế toán của ngân hàng.

## 1. Phân biệt ba trạng thái thành công

Một giao dịch thu hộ có ít nhất ba kết quả cần theo dõi riêng.

| Trạng thái | Ý nghĩa | Bằng chứng cần có |
|---|---|---|
| Thành công tại đối tác | Đối tác đã chấp nhận giao dịch, xác nhận đơn hàng hoặc đánh dấu dịch vụ đã cung cấp theo quy trình của họ. | Mã giao dịch đối tác, trạng thái và thời điểm đối tác xác nhận. |
| Thu tiền thành công tại ngân hàng | Ngân hàng đã Ghi Nợ tài khoản khách hàng hoặc hoàn tất cơ chế thu được sản phẩm công nhận. | Mã giao dịch ngân hàng, bút toán Ghi Nợ, số dư trước/sau và trạng thái lệnh thu. |
| Quyết toán giữa ngân hàng và đối tác | Nghĩa vụ tiền giữa các bên đã được thanh toán/đối soát theo thỏa thuận. | Sao kê tài khoản thanh toán, báo cáo quyết toán, bảng đối soát và mã tham chiếu. |

Ba trạng thái có thể xuất hiện ở các thời điểm khác nhau. Đối tác có thể ghi nhận đơn hàng thành công trước khi nhận được phản hồi cuối từ ngân hàng; ngân hàng có thể Ghi Nợ khách hàng nhưng tiền chưa được quyết toán sang đối tác; hoặc đối tác đã nhận tiền quyết toán nhưng thông tin Ghi Nợ chưa được cập nhật đúng vào tài khoản khách hàng.

Không dùng một trường trạng thái chung để thay thế cả ba. Khi báo cáo cho khách hàng, phải nói rõ khoản tiền đã bị trừ hay chưa. Khi đối soát với đối tác, phải tách trạng thái đơn hàng khỏi trạng thái thu tiền và quyết toán.

### 1.1. Thành công nghiệp vụ không đồng nghĩa đã thu được tiền

Ví dụ khách hàng thanh toán hóa đơn điện 1.200.000 đồng qua ứng dụng của đối tác. Đối tác ghi nhận hóa đơn đã thanh toán và hiển thị thành công. Nếu ngân hàng chưa Ghi Nợ tài khoản khách hàng, ngân hàng chưa có bằng chứng khách hàng đã thanh toán bằng tiền trong tài khoản đó.

Có thể tồn tại một thỏa thuận cho phép đối tác cấp dịch vụ trước, ngân hàng thu tiền sau hoặc đối tác bảo đảm thanh toán. Khi đó, trạng thái thành công nghiệp vụ có thể hợp lệ theo hợp đồng, nhưng khoản tiền chưa thu từ khách hàng phải được theo dõi riêng. Không được diễn giải thành “tài khoản khách hàng đã bị trừ”.

### 1.2. Ghi Nợ thành công không đồng nghĩa đối tác đã quyết toán

Nếu ngân hàng đã Ghi Nợ tài khoản khách hàng nhưng đối tác chưa nhận tiền hoặc chưa cập nhật đơn hàng, ngân hàng phải đối chiếu nghĩa vụ thanh toán và trạng thái phía đối tác. Khách hàng không nên bị yêu cầu thanh toán lại trước khi ngân hàng xác định lệnh gốc đã đi đến đâu.

## 2. Phân biệt thu hộ và chi hộ

Cần xác định đúng chiều tiền trước khi kết luận ai phải bị trừ tiền.

| Nghiệp vụ | Tài khoản thường bị Ghi Nợ | Tài khoản/nghĩa vụ được Ghi Có | Ý nghĩa |
|---|---|---|---|
| Thu hộ từ tài khoản khách hàng | Tài khoản thanh toán của khách hàng trả tiền. | Khoản phải trả đối tác/đơn vị thu hoặc tài khoản quyết toán. | Khách hàng phải bị trừ tiền nếu lệnh thu được chấp nhận và thực hiện thành công. |
| Thu hộ bằng tiền mặt | Tiền mặt khách hàng nộp vào quầy/đại lý. | Khoản phải trả đối tác/đơn vị thu. | Không có Ghi Nợ tài khoản thanh toán khách hàng nếu khách hàng nộp tiền mặt. |
| Chi hộ từ nguồn vốn đối tác | Tài khoản nguồn vốn/tiền ký quỹ/tài khoản thanh toán của đối tác theo hợp đồng. | Tài khoản người thụ hưởng hoặc tiền mặt chi trả. | Người nhận thường được Ghi Có; tài khoản khách hàng nhận không bị Ghi Nợ. |
| Chi hộ ứng vốn ngân hàng | Tài khoản nguồn vốn hoặc khoản phải thu đối tác/khách hàng theo hợp đồng. | Tài khoản người thụ hưởng. | Phải xác định ai có nghĩa vụ hoàn trả nguồn vốn cho ngân hàng. |

Nếu đối tác báo chi hộ thành công nhưng người thụ hưởng chưa được Ghi Có, vấn đề nằm ở nguồn vốn, lệnh chi và tài khoản người nhận. Nếu đối tác báo thu hộ thành công nhưng người trả chưa bị Ghi Nợ, cần kiểm tra lệnh thu từ tài khoản khách hàng. Không dùng cùng một quy trình bút toán cho hai chiều nghiệp vụ.

## 3. Các bên và trách nhiệm

| Chủ thể | Trách nhiệm | Dữ liệu/bằng chứng |
|---|---|---|
| Khách hàng trả tiền | Xác nhận khoản thu, tài khoản nguồn, số tiền và nội dung theo phương thức được chấp thuận. | Chỉ thị thanh toán, xác thực, mã đơn hàng và thời điểm xác nhận. |
| Đối tác thu hộ | Tạo yêu cầu thu, cung cấp mã tham chiếu, thông báo trạng thái và đối soát khoản phải thu. | Mã giao dịch đối tác, mã đơn hàng, trạng thái và bảng quyết toán. |
| Ngân hàng | Kiểm tra quyền, số dư, hạn mức và trạng thái tài khoản; thực hiện Ghi Nợ; trả kết quả; hạch toán và tra soát. | Mã giao dịch ngân hàng, sổ phụ, bút toán, giữ chỗ và phản hồi. |
| Đơn vị thanh toán/trung gian | Chuyển thông điệp và/hoặc dòng tiền giữa các bên theo tuyến. | Mã tham chiếu, trạng thái tiếp nhận, quyết toán và sao kê. |
| Đơn vị cung cấp hàng hóa/dịch vụ | Cung cấp dịch vụ theo trạng thái thanh toán mà hợp đồng quy định. | Mã đơn hàng, bằng chứng cung cấp dịch vụ và chính sách hoàn/hủy. |
| Bộ phận vận hành/đối soát | Ghép giao dịch, xử lý sai lệch và xác định bên chịu khoản chưa thu/chưa trả. | Danh sách giao dịch lệch, biên bản đối soát và quyết định xử lý. |

Một bên có thể vừa là đối tác tích hợp vừa là đơn vị cung cấp dịch vụ. Dù vai trò gộp, hồ sơ vẫn phải phân biệt mã đơn hàng, mã yêu cầu thu, mã giao dịch ngân hàng và mã quyết toán.

## 4. Hồ sơ cần có cho một giao dịch thu hộ

Mỗi giao dịch phải được truy vết từ chỉ thị của khách hàng đến kết quả ghi sổ và đối soát.

| Hồ sơ | Trường cần lưu | Mục đích |
|---|---|---|
| Chỉ thị thanh toán của khách hàng | Tài khoản nguồn, số tiền, đồng tiền, người nhận tiền/đối tác, nội dung và xác thực. | Chứng minh khách hàng đã cho phép thu khoản tiền cụ thể. |
| Yêu cầu thu của đối tác | Mã đối tác, mã đơn hàng, mã yêu cầu thu, số tiền, hạn thanh toán. | Xác định nghĩa vụ mà đối tác yêu cầu thu. |
| Phản hồi của ngân hàng | Mã giao dịch ngân hàng, trạng thái, mã lý do, thời điểm và số tiền. | Xác định ngân hàng đã chấp nhận, giữ chỗ, Ghi Nợ hay từ chối. |
| Sổ phụ tài khoản nguồn | Số dư sổ cái/khả dụng trước và sau, bút toán, ngày giá trị. | Chứng minh tiền có thực sự bị trừ hay không. |
| Sổ giữ chỗ | Mã giữ chỗ, số tiền, thời điểm tạo, chuyển đổi hoặc giải phóng. | Phân biệt tiền bị giữ với tiền đã Ghi Nợ. |
| Hồ sơ phí | Mã phí, biểu phí, bên chịu phí và sự kiện tính phí. | Tránh thu phí khi chưa phát sinh dịch vụ hoặc thu trùng. |
| Báo cáo đối tác | Trạng thái đơn hàng, thời điểm báo thành công, mã giao dịch đối tác. | Xác định ý nghĩa của trạng thái thành công phía đối tác. |
| Hồ sơ quyết toán | Số tiền đối tác phải nhận, số tiền đã chuyển, phí/khấu trừ và ngày giá trị. | Đối chiếu dòng tiền giữa ngân hàng và đối tác. |
| Hồ sơ tra soát | Mã tham chiếu, lần truy vấn, phản hồi và người xử lý. | Xử lý giao dịch chưa rõ kết quả. |

Không ghép hai giao dịch chỉ bằng số tiền, tài khoản hoặc thời gian gần nhau. Cần có mã tham chiếu chung hoặc bảng ánh xạ giữa mã đối tác và mã ngân hàng.

## 5. Vòng đời thu hộ và điểm phát sinh Ghi Nợ

Một luồng thu hộ điển hình gồm các bước sau:

~~~mermaid
sequenceDiagram
    participant C as Khách hàng
    participant P as Đối tác
    participant B as Ngân hàng
    participant A as Tài khoản nguồn
    participant S as Tài khoản quyết toán

    C->>P: Chọn dịch vụ và xác nhận thanh toán
    P->>B: Gửi yêu cầu thu có mã tham chiếu
    B->>B: Kiểm tra chỉ thị, quyền, hạn mức
    B->>A: Kiểm tra số dư khả dụng và hạn chế
    alt Đủ điều kiện
        B->>A: Giữ chỗ hoặc Ghi Nợ theo sản phẩm
        B->>B: Ghi nhận trạng thái tài chính
        B-->>P: Phản hồi kết quả thu
        P-->>C: Cập nhật trạng thái dịch vụ
        B->>S: Quyết toán theo thỏa thuận
    else Không đủ điều kiện
        B-->>P: Từ chối với mã lý do
        P-->>C: Thông báo chưa thanh toán
    else Chưa rõ kết quả
        B-->>P: Trạng thái chờ/tra soát nếu tuyến hỗ trợ
    end
~~~

Sơ đồ là luồng khái quát. Một số sản phẩm giữ chỗ trước rồi mới Ghi Nợ; một số sản phẩm ghi Nợ trực tiếp; một số đối tác chỉ nhận kết quả cuối sau khi quyết toán. Hợp đồng phải xác định mốc nào được coi là thu thành công.

### 5.1. Các mốc phải phân biệt

- Khách hàng xác nhận thanh toán.
- Đối tác gửi yêu cầu thu.
- Ngân hàng tiếp nhận yêu cầu.
- Ngân hàng xác thực quyền và điều kiện tài khoản.
- Ngân hàng giữ chỗ số tiền.
- Ngân hàng ghi Nợ tài khoản khách hàng.
- Ngân hàng trả phản hồi cho đối tác.
- Đối tác xác nhận đơn hàng/dịch vụ.
- Ngân hàng và đối tác quyết toán.

Một mốc có thể hoàn tất trong vài giây, nhưng không được dùng thời điểm tiếp nhận thông điệp thay cho thời điểm Ghi Nợ. Nếu sản phẩm cho phép giữ chỗ, số dư khả dụng giảm ngay khi giữ chỗ nhưng số dư sổ cái chưa giảm. Khách hàng có thể thấy tiền “không dùng được” dù chưa có bút toán Ghi Nợ cuối.

### 5.2. Định nghĩa trạng thái thành công trong hợp đồng đối tác

Hợp đồng tích hợp phải định nghĩa chính xác trạng thái đối tác báo thành công là:

- Đối tác đã tiếp nhận đơn hàng.
- Đối tác đã gửi yêu cầu thu đến ngân hàng.
- Ngân hàng đã chấp nhận yêu cầu.
- Ngân hàng đã giữ chỗ tiền.
- Ngân hàng đã Ghi Nợ tài khoản khách hàng.
- Đối tác đã nhận được tiền quyết toán.

Nếu chỉ có nghĩa là “đối tác đã nhận yêu cầu” thì không được sử dụng trạng thái đó để khẳng định khách hàng đã trả tiền. Nếu đối tác chỉ được phép báo thành công sau khi nhận phản hồi Ghi Nợ cuối, trường hợp thiếu bút toán là sai lệch nghiêm trọng cần tra soát.

## 6. Ma trận xử lý khi đối tác báo thành công nhưng không thấy Ghi Nợ

| Bằng chứng phía ngân hàng | Trạng thái đối tác | Nhận định | Hành động |
|---|---|---|---|
| Có bút toán Ghi Nợ, sao kê khách hàng chưa cập nhật | Thành công | Có thể là chậm hiển thị hoặc kênh sao kê chưa đồng bộ. | Xác minh sổ phụ và ngày giá trị; cập nhật hiển thị, không thu lại. |
| Có giữ chỗ nhưng chưa Ghi Nợ | Thành công | Tiền đang bị hạn chế khả dụng nhưng chưa bị trừ khỏi sổ cái. | Kiểm tra điều kiện chuyển giữ chỗ thành Ghi Nợ; thông báo đúng trạng thái. |
| Lệnh thu đang chờ, chưa có kết quả cuối | Thành công | Chưa đủ bằng chứng thu tiền. | Tra cứu mã gốc; không gửi lệnh mới và không tự xác nhận đã trừ tiền. |
| Có phản hồi từ chối, không có Ghi Nợ | Thành công | Hai hệ thống mâu thuẫn; có thể đối tác báo sai hoặc dùng sai ý nghĩa trạng thái. | Đối soát phản hồi, yêu cầu đối tác điều chỉnh trạng thái; xác định trách nhiệm cung cấp dịch vụ. |
| Không tìm thấy yêu cầu thu tại ngân hàng | Thành công | Đối tác có thể chưa gửi yêu cầu, gửi sai định tuyến hoặc dùng mã không khớp. | Tra soát theo mã đối tác và thời điểm; không tự tạo lệnh thu mới. |
| Không có Ghi Nợ nhưng đã nhận tiền quyết toán từ đối tác | Thành công | Có dòng tiền đối tác nhưng chưa khớp nghĩa vụ thu khách hàng. | Ghi nhận khoản tiền chưa phân bổ/đối soát; không coi là bằng chứng khách hàng đã bị trừ. |
| Có Ghi Nợ nhưng số tiền hoặc tài khoản khác | Thành công | Có thể ghi nhầm giao dịch hoặc ánh xạ sai mã. | Khoanh vùng, đối chiếu dữ liệu xác thực và xử lý điều chỉnh có phê duyệt. |
| Có hai Ghi Nợ cho cùng chỉ thị | Thành công | Có nguy cơ thu trùng. | Dừng retry, xác định bút toán gốc/trùng và hoàn khoản thu thừa theo căn cứ. |

Không kết luận lỗi chỉ từ màn hình số dư. Phải kiểm tra sổ phụ, bút toán, giữ chỗ, ngày giá trị và trạng thái giao dịch. Ngược lại, không được dùng trạng thái đối tác để suy ra một bút toán ngân hàng chưa tồn tại.

## 7. Kiểm tra tài khoản nguồn và số tiền được phép thu

Trước khi Ghi Nợ, ngân hàng cần xác minh khách hàng đã cho phép khoản thu và tài khoản nguồn đáp ứng điều kiện.

| Điều kiện | Câu hỏi nghiệp vụ | Kết quả nếu không đạt |
|---|---|---|
| Quyền của khách hàng | Người yêu cầu có quyền sử dụng tài khoản và xác nhận giao dịch không? | Từ chối hoặc yêu cầu xác thực bổ sung. |
| Ủy quyền thu định kỳ | Ủy quyền còn hiệu lực, đúng đối tác, đúng phạm vi và số tiền không? | Không thu nếu thiếu/đã hủy/đã hết hiệu lực. |
| Số dư khả dụng | Số dư sau các giữ chỗ và phong tỏa có đủ tiền chuyển và phí không? | Từ chối hoặc chờ theo sản phẩm; không tự thấu chi. |
| Hạn mức | Giao dịch có nằm trong hạn mức mỗi lần, ngày và kênh không? | Từ chối hoặc yêu cầu cấp phê duyệt phù hợp. |
| Trạng thái tài khoản | Có bị khóa Ghi Nợ, đóng hoặc hạn chế không? | Từ chối hoặc xử lý theo phạm vi hạn chế. |
| Đồng tiền | Tài khoản có thể trả đúng đồng tiền hay cần quy đổi được chấp thuận? | Không tự quy đổi khi chưa có điều khoản và chấp thuận. |
| Thời hạn lệnh | Yêu cầu thu còn hiệu lực và chưa được xử lý trước đó không? | Từ chối lệnh hết hạn hoặc trả trạng thái gốc nếu đã xử lý. |

Nếu đối tác báo thành công nhưng ngân hàng từ chối vì tài khoản không đủ tiền, không có quyền thu hoặc bị khóa Ghi Nợ, ngân hàng không được tự ghi Nợ cưỡng bức sau đó chỉ để làm khớp trạng thái. Muốn thu lại phải có căn cứ ủy quyền còn hiệu lực, thông báo và kiểm tra lại điều kiện tại thời điểm thu.

### 7.1. Số dư sổ cái, khả dụng và giữ chỗ

Ví dụ tài khoản khách hàng có:

- Số dư sổ cái: 8.000.000 VND.
- Khoản phong tỏa/giữ chỗ khác: 1.500.000 VND.
- Số dư khả dụng: 6.500.000 VND.
- Khoản thu mới: 1.200.000 VND.
- Phí thu từ khách hàng: 3.000 VND.

Nếu sản phẩm giữ chỗ cả gốc và phí, số dư khả dụng sau giữ chỗ là 5.297.000 VND. Số dư sổ cái vẫn là 8.000.000 VND cho đến khi bút toán Ghi Nợ được ghi. Nếu đối tác báo thành công trong lúc ngân hàng mới giữ chỗ, không được nói số dư sổ cái đã giảm.

### 7.2. Không đủ tiền sau khi đối tác đã cung cấp dịch vụ

Nếu đối tác đã cấp dịch vụ nhưng ngân hàng không thể Ghi Nợ khách hàng do thiếu tiền, cần xem hợp đồng quy định ai chịu rủi ro:

- Đối tác chỉ cung cấp dịch vụ sau khi nhận xác nhận thu cuối cùng: đối tác có thể đã cấp dịch vụ sai quy trình.
- Đối tác được phép cấp dịch vụ theo xác nhận chấp nhận/ủy quyền: khoản chưa thu có thể là khoản phải thu theo thỏa thuận.
- Ngân hàng cam kết bảo đảm thanh toán trong một điều kiện cụ thể: cần xác định điều kiện bảo lãnh/ứng vốn đã phát sinh chưa.

Không tự tạo thấu chi hoặc ghi Nợ âm cho khách hàng nếu sản phẩm và hợp đồng không cho phép.

## 8. Bút toán khi thu hộ thành công

Tên tài khoản kế toán thực tế tùy sơ đồ tài khoản. Ví dụ khách hàng trả 1.200.000 VND cho đối tác; phí 3.000 VND do khách hàng chịu và thu riêng.

### 8.1. Ghi Nợ khách hàng và ghi nhận khoản phải trả đối tác

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Nghĩa vụ tiền gửi khách hàng | 1.200.000 |  |
| Khoản phải trả đối tác/thu hộ |  | 1.200.000 |

Khi thu phí:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Nghĩa vụ tiền gửi khách hàng | 3.000 |  |
| Thu nhập phí dịch vụ |  | 3.000 |

Tổng giảm nghĩa vụ tiền gửi khách hàng là 1.203.000 VND. Khoản phải trả đối tác là 1.200.000 VND, không bao gồm phí nếu phí thuộc ngân hàng.

### 8.2. Quyết toán cho đối tác

Khi ngân hàng chuyển tiền quyết toán cho đối tác:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Khoản phải trả đối tác/thu hộ | 1.200.000 |  |
| Tiền tại tài khoản thanh toán |  | 1.200.000 |

Nếu hợp đồng quy định đối tác thu phí hoặc ngân hàng khấu trừ phí trước khi trả, phải tách khoản phải trả gốc, phí đối tác, phí ngân hàng và số tiền thực chuyển. Không dùng một số tiền ròng để thay thế dữ liệu gốc.

## 9. Đối tác báo thành công nhưng không có bút toán Ghi Nợ

Đây là tình huống trọng tâm. Cách hạch toán phụ thuộc tiền đã đi đâu và ngân hàng có nghĩa vụ gì theo hợp đồng.

### 9.1. Không có Ghi Nợ, không có tiền quyết toán

Nếu ngân hàng không có bút toán Ghi Nợ, không có giữ chỗ và không nhận được tiền quyết toán, thì chưa có bằng chứng khách hàng đã trả tiền qua tài khoản. Không ghi giảm nghĩa vụ tiền gửi khách hàng và không tự tạo bút toán thu phí thành công.

Ngân hàng cần:

1. Tra cứu yêu cầu thu theo mã đối tác và mã giao dịch ngân hàng.
2. Xác định yêu cầu có được tiếp nhận hay không.
3. Kiểm tra phản hồi từ chối, timeout hoặc lỗi định tuyến.
4. Đối chiếu thời điểm đối tác báo thành công và ý nghĩa trạng thái.
5. Xác định đối tác đã cung cấp dịch vụ trên căn cứ nào.
6. Giữ hồ sơ sai lệch và phân công đơn vị xử lý.

Nếu lệnh chưa từng đến ngân hàng, không tự tạo lệnh thu mới bằng mã khác. Đối tác phải xác nhận lại chỉ thị/ủy quyền và tạo yêu cầu hợp lệ theo quy trình.

### 9.2. Đã giữ chỗ nhưng chưa Ghi Nợ

Nếu số dư khả dụng đã giảm do giữ chỗ, nhưng sổ phụ chưa có bút toán Ghi Nợ, ngân hàng phải xác định giữ chỗ còn hiệu lực hay đã hết hạn.

- Nếu lệnh còn đang xử lý, giữ chỗ theo thời hạn sản phẩm và tra cứu kết quả.
- Nếu lệnh bị từ chối cuối, giải phóng giữ chỗ một lần.
- Nếu lệnh đã được ghi Nợ nhưng giao diện chưa cập nhật, xác minh sổ phụ và bút toán.
- Nếu giữ chỗ đã hết hạn nhưng lệnh vẫn có thể quyết toán, cần áp dụng quy tắc tái xác thực số dư trước khi ghi Nợ.

Không vừa giải phóng giữ chỗ vừa ghi Nợ hoặc hoàn tiền thêm cho cùng nghĩa vụ.

### 9.3. Đối tác đã quyết toán tiền nhưng khách hàng chưa bị trừ

Nếu ngân hàng nhận tiền từ đối tác hoặc hệ thống thanh toán trước khi ghép được khoản thu với Ghi Nợ khách hàng, phải ghi nhận khoản tiền chưa phân bổ/đối soát theo chính sách kế toán.

Ví dụ minh họa khi nhận 1.200.000 VND chưa ghép được lệnh thu:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Tiền tại tài khoản thanh toán | 1.200.000 |  |
| Khoản thu chưa xác định/đối soát |  | 1.200.000 |

Khoản tiền này không phải thu nhập của ngân hàng và cũng không chứng minh tài khoản khách hàng đã bị trừ. Khi tìm được giao dịch gốc, kế toán chuyển khoản chưa xác định sang tài khoản đối ứng phù hợp theo hợp đồng; không tạo thêm khoản phải trả đối tác nếu khoản đó đã được ghi nhận.

### 9.4. Ngân hàng đã Ghi Nợ nhưng đối tác không nhận được phản hồi

Nếu sổ phụ khách hàng có bút toán Ghi Nợ nhưng đối tác không nhận được phản hồi, ngân hàng phải tra cứu mã giao dịch và trạng thái quyết toán. Không yêu cầu khách hàng thanh toán lại ngay. Nếu đối tác đã báo thành công, cần đối chiếu mã tham chiếu và xác định trạng thái đơn hàng đã được ghép với đúng khoản thu hay chưa.

### 9.5. Có Ghi Nợ nhưng đối tác báo chưa thành công

Đây là tình huống ngược lại: ngân hàng đã thu tiền nhưng đối tác chưa ghi nhận. Ngân hàng phải giữ bằng chứng Ghi Nợ, tra soát với đối tác và xác định cần cập nhật đơn hàng hay hoàn tiền. Không tự hoàn ngay nếu lệnh đã được quyết toán và đối tác đã nhận tiền; cần có căn cứ return/refund.

## 10. Phí và các khoản khấu trừ

Phí cần gắn với sự kiện phát sinh và bên chịu phí.

| Loại phí | Căn cứ tính | Xử lý khi đối tác báo thành công nhưng chưa Ghi Nợ |
|---|---|---|
| Phí thu hộ thành công | Giao dịch thu hoàn tất theo định nghĩa sản phẩm. | Chưa thu nếu điều kiện tính phí chưa xảy ra. |
| Phí yêu cầu/tra cứu | Dịch vụ tra cứu riêng được quy định trong biểu phí. | Chỉ thu nếu khách hàng đã yêu cầu và điều kiện phí phát sinh. |
| Phí đối tác | Hợp đồng ngân hàng–đối tác. | Theo số giao dịch hợp lệ/đã quyết toán; không suy ra từ trạng thái đối tác đơn phương. |
| Phí thanh toán trung gian | Thỏa thuận tuyến thanh toán. | Đối chiếu sao kê và mã phí thực tế. |
| Phí thất bại/từ chối | Chỉ khi biểu phí có quy định rõ. | Không tự thu chỉ vì đối tác báo thành công nhưng ngân hàng chưa thu được tiền. |

Nếu phí được thu từ tài khoản khách hàng, phải xác định thời điểm thu và có thể thu riêng hay gộp với khoản gốc. Không thu phí hai lần khi cùng yêu cầu bị gửi lại. Nếu đối tác báo thành công sai nhưng ngân hàng chưa cung cấp dịch vụ thu tiền, cần điều chỉnh trạng thái phí theo hợp đồng.

## 11. Hạn mức và quyền phê duyệt

Lệnh thu có thể chịu nhiều giới hạn khác nhau:

| Loại kiểm soát | Nội dung |
|---|---|
| Hạn mức mỗi lần | Số tiền tối đa của một lệnh thu. |
| Hạn mức ngày/kỳ | Tổng số tiền thu từ tài khoản trong một khoảng thời gian. |
| Hạn mức theo đối tác | Mức giao dịch được phép cho từng đối tác hoặc nhóm dịch vụ. |
| Hạn mức kênh | Giới hạn theo Internet Banking, Mobile Banking, quầy hoặc API. |
| Hạn mức ủy quyền | Giới hạn số tiền hoặc tần suất khách hàng đã cho phép đối tác thu. |
| Hạn mức tài khoản | Giới hạn Ghi Nợ, thấu chi hoặc số dư tối thiểu. |

Retry cùng một chỉ thị không được tiêu thụ hạn mức lần hai. Hai lệnh độc lập có hai xác nhận riêng phải được kiểm tra và tiêu thụ hạn mức riêng, dù cùng đối tác và số tiền.

Nếu khách hàng đã hủy ủy quyền thu định kỳ trước thời điểm lệnh được chấp nhận, ngân hàng phải từ chối lệnh theo hiệu lực hủy. Đối tác không thể dùng trạng thái thành công của hệ thống riêng để vượt qua việc khách hàng đã thu hồi ủy quyền.

## 12. Phân biệt gửi lại cùng yêu cầu với hai lệnh thu hợp lệ

Đây là điểm bắt buộc khi đối tác gửi lại yêu cầu do timeout hoặc không nhận được phản hồi.

**Gửi lại cùng một yêu cầu** là cùng chỉ thị thu đã được khách hàng xác nhận, cùng mã giao dịch gốc và cùng nội dung kinh tế. Đối tác có thể gửi lại nhiều lần, nhưng ngân hàng chỉ được tạo một tác động tài chính: một khoản giữ chỗ, một lần Ghi Nợ, một lần thu phí theo lệnh và một lần tiêu thụ hạn mức.

**Hai lệnh thu hợp lệ** là hai chỉ thị riêng, có mã giao dịch riêng và căn cứ xác nhận/ủy quyền riêng. Cùng khách hàng, cùng đối tác, cùng số tiền và cùng hóa đơn không đủ để kết luận là retry; nhưng nếu cùng một hóa đơn chỉ được phép thu một lần, phải kiểm tra trạng thái nghĩa vụ để không thu trùng theo nghiệp vụ.

| Tình huống | Nhận diện | Xử lý |
|---|---|---|
| Cùng mã yêu cầu thu được gửi lại | Cùng mã giao dịch gốc và nội dung. | Trả trạng thái gốc; không Ghi Nợ hoặc thu phí lần hai. |
| Cùng mã nhưng đổi số tiền/tài khoản | Cùng định danh nhưng nội dung khác. | Từ chối xung đột; yêu cầu mới hoặc quy trình sửa có xác nhận. |
| Hai mã yêu cầu riêng, hai chỉ thị khách hàng | Hai xác nhận và hai mã riêng. | Xử lý độc lập nếu nghĩa vụ, quyền và hạn mức cho phép. |
| Cùng một hóa đơn bị gửi bằng hai mã khác nhau | Hai mã kỹ thuật nhưng cùng mã hóa đơn/nghĩa vụ. | Kiểm tra quy tắc thu một lần; không tự coi là hai khoản phải thu độc lập. |
| Retry sau khi đã Ghi Nợ nhưng phản hồi timeout | Sổ phụ có bút toán gốc. | Trả trạng thái giao dịch gốc; không Ghi Nợ lần hai. |
| Retry khi ngân hàng chưa tìm thấy lệnh | Chưa có bằng chứng đã tiếp nhận. | Tra cứu theo mã đối tác và thời điểm; chỉ tiếp nhận một chỉ thị hợp lệ, không tự tạo mã mới. |

### 12.1. Ví dụ một yêu cầu thu bị gửi lại ba lần

Khách hàng A thanh toán hóa đơn 1.200.000 VND cho đối tác P. Mã yêu cầu thu gốc là COL-2026-000501. Do timeout, đối tác gửi lại hai lần với mã lần truyền khác nhau nhưng giữ nguyên mã yêu cầu thu gốc.

| Lần truyền | Mã lần truyền | Mã yêu cầu thu gốc | Kết quả |
|---|---|---|---|
| 1 | REQ-501-A | COL-2026-000501 | Ngân hàng đã Ghi Nợ; phản hồi bị timeout. |
| 2 | REQ-501-B | COL-2026-000501 | Ngân hàng trả trạng thái đang xử lý của lệnh gốc. |
| 3 | REQ-501-C | COL-2026-000501 | Ngân hàng trả trạng thái đã Ghi Nợ thành công. |

Kết quả đúng:

- Một mã yêu cầu thu gốc.
- Một bút toán Ghi Nợ 1.200.000 VND.
- Một khoản phí nếu biểu phí quy định.
- Một lần tiêu thụ hạn mức.
- Đối tác chỉ có một giao dịch thu tiền tương ứng.

Nếu ba lần truyền bị coi là ba lệnh, khách hàng có thể bị trừ 3.600.000 VND cho một hóa đơn. Ngân hàng phải đối chiếu mã gốc và sổ phụ để chứng minh số lần trừ thực tế.

### 12.2. Hai lệnh thu độc lập cùng số tiền

Nếu khách hàng có hai hóa đơn riêng, mỗi hóa đơn 1.200.000 VND, và xác nhận hai chỉ thị riêng, ngân hàng có thể ghi Nợ tổng 2.400.000 VND cộng phí theo quy tắc. Hai lệnh cần hai mã và hai căn cứ nghĩa vụ riêng. Nếu cùng một hóa đơn bị gửi hai mã, cần xác minh mã hóa đơn và quy tắc thanh toán một lần trước khi chấp nhận lần thứ hai.

## 13. Timeout và giao dịch chưa rõ kết quả

Timeout không có nghĩa lệnh thu thất bại. Ngân hàng cần xác định lệnh đã đi đến mốc nào trước khi xử lý tiếp.

| Thời điểm timeout | Bằng chứng cần tra cứu | Hành động |
|---|---|---|
| Trước khi ngân hàng tiếp nhận | Nhật ký API/kênh theo mã yêu cầu. | Xác định có hồ sơ gốc hay không; không tạo mã thay thế nếu chưa rõ. |
| Sau tiếp nhận, trước kiểm tra tài khoản | Trạng thái yêu cầu thu và lịch sử xử lý. | Tiếp tục tra cứu cùng mã; không tạo lệnh thứ hai. |
| Sau giữ chỗ, trước Ghi Nợ | Mã giữ chỗ, số tiền và trạng thái còn hiệu lực. | Giữ hoặc giải phóng theo kết quả cuối; không giữ lần hai. |
| Sau Ghi Nợ, trước phản hồi đối tác | Sổ phụ nguồn và mã bút toán. | Trả trạng thái gốc; không Ghi Nợ lại. |
| Sau phản hồi ngân hàng, trước khi đối tác nhận | Nhật ký gửi/nhận phản hồi và mã tham chiếu. | Gửi lại phản hồi của giao dịch gốc; không thực hiện lại giao dịch. |
| Sau đối tác báo thành công, trước quyết toán | Báo cáo đối tác và sổ thanh toán. | Đối chiếu nghĩa vụ phải trả; không coi đơn hàng là bằng chứng tiền đã quyết toán. |
| Sau quyết toán nhưng trước cập nhật đối soát | Sao kê tài khoản thanh toán và bảng quyết toán. | Ghép giao dịch theo mã gốc; không tạo khoản thu mới. |

### 13.1. Không có bút toán Ghi Nợ nhưng trạng thái ngân hàng đang chờ

Có thể lệnh chưa được xử lý đến bước Ghi Nợ hoặc đang chờ kiểm tra. Ngân hàng phải trả trạng thái chờ, nêu rõ chưa có bằng chứng Ghi Nợ và tiếp tục tra cứu. Không tự động hoàn phí hoặc giải phóng tiền nếu còn giữ chỗ hợp lệ.

### 13.2. Không có bút toán Ghi Nợ và đã có từ chối cuối

Khi có từ chối cuối và không có bút toán Ghi Nợ, giao dịch thu chưa thành công tại ngân hàng. Đối tác phải cập nhật trạng thái dịch vụ theo hợp đồng. Nếu đối tác đã cung cấp dịch vụ, khoản chưa thu phải được xử lý giữa đối tác và ngân hàng theo thỏa thuận; không mặc định chuyển thành khoản nợ của khách hàng.

### 13.3. Có Ghi Nợ nhưng phản hồi bị mất

Ngân hàng phải gửi lại kết quả của giao dịch gốc theo cùng tham chiếu. Không gửi lệnh thu mới. Nếu đối tác đã báo thành công, cần ghép trạng thái với mã giao dịch ngân hàng và xác nhận không có lần thu khác.

## 14. Tải cao, độ trễ và tính đúng của số dư

Trong giờ cao điểm, nhiều yêu cầu thu có thể đến cùng lúc từ một đối tác; đối tác có thể gửi lại do không nhận được phản hồi; các batch đối soát và quyết toán có thể chạy đồng thời. Ngân hàng phải bảo đảm số dư và trạng thái thu không bị sai.

### 14.1. Nhiều retry đồng thời của cùng một chỉ thị

Nếu ba yêu cầu cùng mã thu đến gần như đồng thời:

- Chỉ một yêu cầu được tạo tác động tài chính.
- Các yêu cầu còn lại liên kết với giao dịch gốc.
- Chỉ một khoản giữ chỗ được tạo.
- Chỉ một bút toán Ghi Nợ được ghi.
- Chỉ một lần thu phí và tiêu thụ hạn mức.
- Các phản hồi trả trạng thái hiện tại của cùng giao dịch.

Không để nhiều yêu cầu cùng đọc số dư ban đầu rồi cùng ghi Nợ.

### 14.2. Hai lệnh độc lập cùng trích một tài khoản

Nếu tài khoản có 1.500.000 VND khả dụng và hai lệnh thu độc lập, mỗi lệnh 1.000.000 VND, ngân hàng phải kiểm tra số dư sau khi giữ chỗ/ghi Nợ lệnh trước. Tối đa một lệnh có thể được thực hiện nếu không có thấu chi hoặc nguồn tiền bổ sung. Lệnh còn lại bị từ chối hoặc chờ theo chính sách.

Hai lệnh riêng là hai nghĩa vụ khác nhau; việc một lệnh bị từ chối do thiếu tiền không có nghĩa hai lệnh là retry.

### 14.3. Độ trễ và SLA

Cần xác định SLA cho:

- Tiếp nhận và xác thực yêu cầu thu từ đối tác.
- Kiểm tra quyền, số dư, hạn mức và hạn chế tài khoản.
- Giữ chỗ hoặc Ghi Nợ.
- Trả phản hồi thành công/từ chối cho đối tác.
- Cập nhật trạng thái giao dịch cho khách hàng.
- Ghép giao dịch và quyết toán với đối tác.
- Tra soát giao dịch chưa rõ kết quả.

Theo dõi P95/P99, tỷ lệ phản hồi trong SLA, tỷ lệ đối tác báo thành công nhưng không có Ghi Nợ, tỷ lệ ghi Nợ trùng, số giao dịch chờ, tuổi khoản chờ và thời gian đối soát. SLA phản hồi API không đồng nghĩa SLA quyết toán.

### 14.4. Đối soát giao dịch chưa rõ kết quả

Mỗi khoản chưa rõ cần có mã yêu cầu thu, mã giao dịch ngân hàng, tài khoản nguồn, số tiền, trạng thái giữ chỗ/Ghi Nợ, phản hồi đối tác và mã quyết toán. Khi kết quả đến muộn, cập nhật đúng giao dịch gốc; không tạo lệnh mới hoặc bút toán mới nếu nghĩa vụ đã được ghi nhận.

## 15. Đối soát ba phía: khách hàng, ngân hàng và đối tác

Đối soát cần kiểm tra cả giao dịch thu và nghĩa vụ thanh toán đối tác.

| Nguồn | Dữ liệu đối chiếu | Mục tiêu |
|---|---|---|
| Hệ thống đối tác | Mã đơn hàng, mã yêu cầu thu, trạng thái dịch vụ, số tiền và thời điểm báo thành công. | Xác định đối tác đã ghi nhận điều gì. |
| Hệ thống giao dịch ngân hàng | Mã giao dịch ngân hàng, mã đối tác, trạng thái và mã lý do. | Xác định yêu cầu có được tiếp nhận/xử lý. |
| Sổ phụ khách hàng | Ghi Nợ, giữ chỗ, hoàn tiền, số dư trước/sau. | Chứng minh khách hàng có bị trừ tiền hay không. |
| Sổ cái và tài khoản trung gian | Khoản phải trả đối tác, khoản chưa xác định, phí và bút toán điều chỉnh. | Xác định nghĩa vụ tài chính của ngân hàng. |
| Tài khoản thanh toán/quyết toán | Tiền đối tác chuyển đến/nhận đi, ngày giá trị và mã tham chiếu. | Xác nhận dòng tiền giữa các bên. |
| Báo cáo phí | Phí ngân hàng, phí đối tác, phí trung gian và bên chịu phí. | Đối chiếu phí đã thu/đã khấu trừ. |

### 15.1. Phân loại các khoản lệch

| Nhóm lệch | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Đối tác thành công, ngân hàng không có lệnh | Có trạng thái đối tác nhưng không tìm thấy mã yêu cầu ở ngân hàng. | Tra soát định tuyến/mã tham chiếu; yêu cầu đối tác giải thích và cập nhật trạng thái. |
| Đối tác thành công, ngân hàng đang chờ | Lệnh tồn tại nhưng chưa có kết quả cuối. | Giữ trạng thái chờ và tra cứu; không tự thu lại. |
| Đối tác thành công, ngân hàng từ chối | Có mã từ chối cuối và không có Ghi Nợ. | Điều chỉnh trạng thái đối tác; xử lý dịch vụ đã cung cấp theo hợp đồng. |
| Ngân hàng Ghi Nợ, đối tác chưa thành công | Sổ phụ có bút toán nhưng đơn hàng chưa cập nhật. | Đối soát mã giao dịch, cập nhật đối tác hoặc hoàn theo căn cứ. |
| Ngân hàng Ghi Nợ, đối tác đã quyết toán | Khách hàng đã bị trừ và đối tác nhận tiền. | Giao dịch thu hoàn tất; điều chỉnh hiển thị nếu khách hàng chưa thấy. |
| Đối tác đã quyết toán, khách hàng chưa Ghi Nợ | Có dòng tiền đối tác nhưng thiếu bút toán khách hàng. | Theo dõi khoản chưa phân bổ; xác định bên chịu nghĩa vụ, không tự Ghi Nợ lại. |
| Khách hàng bị Ghi Nợ hai lần | Hai bút toán cùng chỉ thị gốc. | Xác định khoản trùng và hoàn/điều chỉnh đúng một lần. |

### 15.2. Đối soát không chỉ bằng tổng tiền

Hai giao dịch cùng số tiền có thể là hai lệnh riêng; một lệnh gửi lại có thể có nhiều lần truyền. Phải ghép theo mã giao dịch gốc, mã yêu cầu thu, mã đơn hàng và mã bút toán. Tổng tiền cuối ngày chỉ dùng để kiểm tra tổng thể, không thay thế đối soát từng khoản.

### 15.3. Chênh lệch tiền và thời điểm

Đối tác có thể báo thành công trong ngày nhưng quyết toán theo lô vào ngày làm việc tiếp theo. Cần phân biệt:

- Ngày khách hàng bị Ghi Nợ.
- Ngày đối tác ghi nhận đơn hàng.
- Ngày ngân hàng ghi nhận khoản phải trả.
- Ngày dòng tiền quyết toán.
- Ngày giá trị và kỳ đối soát.

Không kết luận thiếu tiền chỉ vì hai bên dùng ngày ghi nhận khác nhau nếu hợp đồng quy định chu kỳ quyết toán khác nhau. Tuy nhiên, phải có khoản phải trả/đối ứng để giải thích số dư trong thời gian chờ.

## 16. Trách nhiệm và xử lý khi đối tác báo sai trạng thái

Hợp đồng dịch vụ cần quy định đối tác chỉ được báo thành công theo mốc nào, dữ liệu nào là căn cứ và ai chịu rủi ro khi trạng thái sai.

| Trường hợp | Trách nhiệm cần xác định |
|---|---|
| Đối tác báo thành công khi ngân hàng chưa chấp nhận yêu cầu | Đối tác phải điều chỉnh trạng thái và xử lý dịch vụ đã cấp theo hợp đồng. |
| Ngân hàng đã Ghi Nợ nhưng phản hồi không đến đối tác | Ngân hàng cung cấp bằng chứng giao dịch; hai bên đồng bộ trạng thái theo mã gốc. |
| Đối tác gửi sai mã tham chiếu | Đối tác sửa ánh xạ và phối hợp tra soát; không tạo lệnh thu mới thay thế tùy tiện. |
| Ngân hàng Ghi Nợ sai tài khoản/số tiền | Ngân hàng xử lý sai sót, hoàn/điều chỉnh theo thẩm quyền và thông báo. |
| Đối tác đã quyết toán nhưng ngân hàng chưa phân bổ | Ngân hàng ghi nhận khoản chưa xác định và đối soát để ghép đúng giao dịch. |
| Khách hàng đã nhận dịch vụ nhưng không có Ghi Nợ | Xác định nghĩa vụ theo hợp đồng; không tự động buộc khách hàng trả tiền lần nữa nếu chưa có căn cứ thu. |

### 16.1. Thông báo cho khách hàng

Nếu đối tác báo thành công nhưng ngân hàng chưa Ghi Nợ, thông báo cần nêu rõ giao dịch đang được kiểm tra, số tiền đã bị giữ hay chưa, khách hàng có cần thao tác lại hay không và thời điểm cập nhật tiếp theo. Không yêu cầu khách hàng thanh toán lại trước khi xác định lệnh gốc chưa được thực hiện.

Nếu đã Ghi Nợ nhưng đối tác chưa cập nhật, ngân hàng cần cung cấp mã tham chiếu và tình trạng tra soát. Nếu chưa Ghi Nợ và giao dịch bị từ chối cuối, cần nói rõ khách hàng chưa bị trừ tiền qua tài khoản ngân hàng.

## 17. Ngoại lệ nghiệp vụ

| Ngoại lệ | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Đối tác báo thành công nhưng không gửi mã ngân hàng | Không thể ghép giao dịch. | Tra soát bằng mã đối tác, tài khoản, số tiền và thời điểm; không ghép theo số tiền đơn thuần. |
| Khách hàng không đủ số dư | Ngân hàng từ chối Ghi Nợ. | Trả mã lý do; đối tác xử lý dịch vụ theo hợp đồng. |
| Tài khoản bị khóa Ghi Nợ | Yêu cầu thu không đủ quyền thực hiện. | Từ chối; không bỏ qua hạn chế vì đối tác báo thành công. |
| Ủy quyền thu đã bị hủy | Lệnh đến sau thời điểm hủy có hiệu lực. | Từ chối theo hiệu lực; yêu cầu căn cứ ủy quyền mới nếu muốn thu. |
| Giữ chỗ còn nhưng không có Ghi Nợ | Số dư khả dụng giảm, sổ cái không đổi. | Tra cứu trạng thái và thời hạn giữ chỗ; giải phóng hoặc chuyển Ghi Nợ theo kết quả. |
| Giao dịch đã Ghi Nợ nhưng sao kê chưa cập nhật | Core ledger có bút toán, giao diện chưa hiển thị. | Xác minh ngày giá trị và cập nhật hiển thị; không thu lại. |
| Đối tác gửi lại cùng yêu cầu bằng mã mới | Có nguy cơ tạo hai lệnh. | Dựa trên mã chỉ thị gốc/ủy quyền và nội dung để tra cứu; không tự động xử lý lệnh mới. |
| Hai hóa đơn riêng cùng số tiền | Hai nghĩa vụ độc lập. | Giữ hai mã hóa đơn và hai chỉ thị riêng. |
| Cùng hóa đơn bị gửi hai mã | Có thể là thu trùng. | Kiểm tra trạng thái nghĩa vụ và chính sách một lần; không Ghi Nợ lần hai nếu đã thanh toán. |
| Đối tác đã nhận quyết toán nhưng không tìm thấy Ghi Nợ | Có khoản tiền lệch giữa đối tác và khách hàng. | Theo dõi khoản chưa phân bổ, xác định nghĩa vụ và trách nhiệm hợp đồng. |
| Bút toán Ghi Nợ có nhưng đối tác báo thất bại | Trạng thái hai bên mâu thuẫn. | Tra soát, xác định đã quyết toán chưa và xử lý cập nhật/hoàn đúng căn cứ. |
| Batch đối soát chạy lại | Có thể tạo bản ghi thu/hoàn trùng. | Nhận diện mã giao dịch và mã kỳ đối soát; chỉ xử lý phần chưa ghi nhận. |

## 18. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra tình huống đối tác báo thành công nhưng tài khoản khách hàng chưa bị Ghi Nợ. Mã giao dịch, phí, hạn mức và SLA cụ thể lấy từ hợp đồng dịch vụ và cấu hình ngân hàng.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Đối tác báo thành công, ngân hàng có một bút toán Ghi Nợ đúng số tiền. | Xác định thu tiền thành công; ghép mã đối tác với mã ngân hàng và sổ phụ. |
| AC-02 | Đối tác báo thành công, ngân hàng không có Ghi Nợ và không có giữ chỗ. | Không kết luận khách hàng đã trả tiền; tra cứu mã gốc và xử lý sai lệch. |
| AC-03 | Đối tác báo thành công, ngân hàng có giữ chỗ nhưng chưa Ghi Nợ. | Hiển thị đúng tiền đang bị giữ; không báo đã trừ khỏi số dư sổ cái. |
| AC-04 | Đối tác báo thành công nhưng ngân hàng có từ chối cuối do thiếu số dư. | Không tạo Ghi Nợ; trả mã từ chối và xử lý trạng thái dịch vụ theo hợp đồng. |
| AC-05 | Đối tác báo thành công nhưng ngân hàng không tìm thấy yêu cầu thu. | Tra soát theo mã đối tác/thời điểm; không tự tạo lệnh thu mới bằng mã khác. |
| AC-06 | Đối tác đã chuyển tiền quyết toán nhưng chưa có Ghi Nợ khách hàng. | Ghi nhận khoản tiền chưa phân bổ/đối soát; không coi dòng tiền đối tác là bằng chứng khách hàng đã bị trừ. |
| AC-07 | Ngân hàng đã Ghi Nợ nhưng đối tác chưa nhận phản hồi. | Tra cứu mã giao dịch gốc và gửi lại trạng thái; không thu khách hàng lần hai. |
| AC-08 | Sao kê chưa hiển thị nhưng sổ phụ đã có Ghi Nợ. | Xác nhận theo sổ phụ/ngày giá trị; không tạo bút toán Ghi Nợ mới. |
| AC-09 | Tài khoản bị khóa Ghi Nợ hoặc ủy quyền thu hết hiệu lực. | Từ chối yêu cầu; không thực hiện chỉ vì đối tác báo thành công. |
| AC-10 | Hai lần truyền cùng mã yêu cầu thu. | Chỉ một lần giữ chỗ/Ghi Nợ/phí/tiêu thụ hạn mức; lần gửi lại trả trạng thái gốc. |
| AC-11 | Hai lệnh thu độc lập cùng số tiền và cùng đối tác. | Xử lý riêng nếu có hai mã chỉ thị và hai căn cứ nghĩa vụ; kiểm tra số dư cập nhật. |
| AC-12 | Cùng một hóa đơn được gửi bằng hai mã yêu cầu khác nhau. | Kiểm tra mã hóa đơn/trạng thái nghĩa vụ; không thu hai lần nếu hóa đơn chỉ được thanh toán một lần. |
| AC-13 | Cùng mã yêu cầu nhưng thay đổi số tiền hoặc tài khoản nguồn. | Từ chối xung đột; yêu cầu chỉ thị mới hoặc sửa lệnh có xác nhận hợp lệ. |
| AC-14 | Lệnh timeout sau khi đã giữ chỗ. | Tra cứu trạng thái giữ chỗ; không tạo khoản giữ chỗ thứ hai; giải phóng đúng một lần khi từ chối cuối. |
| AC-15 | Lệnh timeout sau khi đã Ghi Nợ. | Tra cứu bút toán và trạng thái tuyến; không Ghi Nợ lần hai hoặc tự hoàn khi chưa có kết quả. |
| AC-16 | Phí thu hộ chỉ phát sinh khi thu thành công. | Không thu phí thành công nếu chưa có Ghi Nợ hoặc trạng thái tài chính tương đương được quy định. |
| AC-17 | Phí yêu cầu/tra soát riêng có quy định. | Chỉ thu theo sự kiện và biểu phí riêng; không nhầm với phí thu hộ thành công. |
| AC-18 | Hạn mức ngày và hạn mức theo đối tác. | Retry chỉ tiêu thụ hạn mức một lần; hai lệnh riêng tiêu thụ riêng. |
| AC-19 | Đối tác báo thành công trước khi ngân hàng hoàn tất xử lý. | Trạng thái khách hàng thể hiện rõ chờ/đang xử lý; không khẳng định đã bị trừ tiền. |
| AC-20 | Ngân hàng đã Ghi Nợ nhưng đối tác chưa quyết toán. | Ghi nhận khoản phải trả/đối ứng; đối soát được số tiền và thời hạn quyết toán. |
| AC-21 | Tải cao với nhiều yêu cầu thu cùng tài khoản. | Số dư và hạn mức cập nhật nhất quán; không vượt khả năng chi trả; P95/P99 đạt SLA. |
| AC-22 | Batch đối soát hoặc phản hồi đối tác bị gửi lại. | Không tạo bút toán thu/hoàn trùng; kết quả trả về gắn với giao dịch gốc. |
| AC-23 | Khách hàng khiếu nại đối tác báo thành công nhưng tài khoản chưa bị trừ. | Xuất được mã yêu cầu, lần truyền, giữ chỗ, sổ phụ, bút toán, phản hồi và trạng thái quyết toán để giải thích. |
| AC-24 | Đối soát cuối ngày giữa đối tác, ngân hàng và tài khoản thanh toán. | Mỗi khoản lệch có nhóm nguyên nhân, số tiền, người xử lý và trạng thái; tổng tiền khớp theo từng đồng tiền. |

Một ca nghiệm thu cần lưu mã đơn hàng, mã yêu cầu thu gốc, mã lần truyền, mã giao dịch ngân hàng, tài khoản nguồn, số tiền, đồng tiền, phí, hạn mức, trạng thái giữ chỗ/Ghi Nợ, phản hồi đối tác và bằng chứng quyết toán. Với retry, phải chứng minh nhiều lần truyền cùng trỏ về một chỉ thị gốc. Với hai lệnh độc lập, phải có hai mã và hai căn cứ nghĩa vụ riêng.

## 19. Checklist xử lý đối tác báo thành công nhưng khách hàng chưa bị trừ tiền

- Đối tác định nghĩa “thành công” là chấp nhận đơn hàng, ngân hàng Ghi Nợ hay đã quyết toán?
- Đây là thu hộ từ tài khoản khách hàng hay chi hộ từ nguồn vốn đối tác?
- Có chỉ thị/ủy quyền hợp lệ của khách hàng cho khoản thu không?
- Mã yêu cầu thu của đối tác có ánh xạ đến mã giao dịch ngân hàng không?
- Tài khoản nguồn có bị khóa Ghi Nợ, phong tỏa hoặc hết hạn mức không?
- Có khoản giữ chỗ nào đang hiệu lực không?
- Sổ phụ có bút toán Ghi Nợ thật hay chỉ giao diện chưa cập nhật?
- Đối tác đã gửi yêu cầu thu, nhận phản hồi hay đã nhận tiền quyết toán?
- Nếu chưa Ghi Nợ, có căn cứ thu lại hay cần đối tác điều chỉnh trạng thái?
- Một yêu cầu bị gửi lại có tạo thêm giữ chỗ, Ghi Nợ, phí hoặc tiêu thụ hạn mức không?
- Hai lệnh độc lập có hai mã chỉ thị và hai nghĩa vụ riêng không?
- Nếu đối tác đã quyết toán trước, khoản tiền đang được theo dõi ở tài khoản đối ứng/chưa phân bổ nào?
- Phí đã phát sinh đúng sự kiện và đúng bên chịu chưa?
- Giao dịch timeout đã được tra cứu bằng mã gốc chưa?
- Đối soát cuối ngày có giải thích được mọi khoản lệch và người chịu trách nhiệm không?

Chỉ được kết luận khách hàng đã bị trừ tiền khi có bằng chứng Ghi Nợ hoặc cơ chế thu tương đương được sản phẩm quy định. Nếu đối tác báo thành công nhưng ngân hàng chưa ghi Nợ, phải giữ nguyên sự phân biệt giữa trạng thái dịch vụ, trạng thái thu và trạng thái quyết toán; xác định đúng bên chịu khoản chưa thu và xử lý theo hợp đồng. Cách này tránh thu khách hàng hai lần, tránh ghi nhận doanh thu/phí sai và giúp số dư tài khoản khớp với dòng tiền thực tế.

