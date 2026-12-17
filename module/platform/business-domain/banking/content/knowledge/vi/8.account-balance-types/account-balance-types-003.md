# Ảnh hưởng của giao dịch chờ ghi sổ đến khả năng chi tiêu

Một giao dịch đã xuất hiện trên ứng dụng ngân hàng chưa chắc đã được ghi sổ vào tài khoản. Giao dịch có thể mới được cấp phép, đang giữ tiền, chờ ngân hàng thanh toán, chờ đối soát hoặc đã được quyết toán nhưng chưa đủ điều kiện ghi có cho khách hàng. Những trạng thái này tác động khác nhau đến số dư sổ cái, số dư khả dụng và hạn mức được sử dụng.

Trong nghiệp vụ ngân hàng, số tiền khách hàng có thể chi tiêu tại một thời điểm thường được xác định từ số dư đã hạch toán, các khoản đang giữ, hạn chế sử dụng và hạn mức tín dụng được phép rút. Vì vậy, cần xác định giao dịch đang ở chặng nào và khoản giữ đã được phản ánh vào số dư hay chưa. Nếu trừ một khoản giữ hai lần hoặc bỏ sót khoản giữ, ngân hàng có thể hiển thị sai số tiền khách hàng được phép sử dụng, chấp nhận chi vượt số dư hoặc từ chối nhầm một giao dịch hợp lệ.

Bài này tập trung vào ảnh hưởng của giao dịch chờ ghi sổ đối với tài khoản thanh toán, thẻ ghi nợ, thẻ tín dụng, tiền gửi và tài khoản doanh nghiệp. Các con số minh họa giả định không có phí, lãi hoặc hạn chế khác trừ khi nêu rõ. Quy tắc chính thức phải theo sản phẩm, hợp đồng, kênh thanh toán và chính sách ngân hàng.

## 1. Phân biệt các loại số dư và trạng thái giao dịch

### 1.1. Số dư sổ cái

Số dư sổ cái (ledger balance/book balance) là số tiền đã được ghi nhận trên sổ tài khoản đến thời điểm hạch toán. Đây là kết quả của các bút toán đã ghi sổ, chẳng hạn tiền gửi, rút tiền, chuyển khoản đã hạch toán, phí đã thu hoặc lãi đã ghi nhận.

Một giao dịch chờ cấp phép hoặc đang được giữ tiền có thể chưa làm thay đổi số dư sổ cái. Ví dụ, thẻ ghi nợ được cấp phép thanh toán 2.000.000 VND tại cửa hàng: ngân hàng có thể giảm số dư khả dụng ngay nhưng vẫn giữ nguyên số dư sổ cái cho đến khi nhận và hạch toán dữ liệu thanh toán cuối cùng.

### 1.2. Số dư khả dụng

Số dư khả dụng (available balance) là số tiền khách hàng có thể sử dụng tại thời điểm kiểm tra theo quy tắc của tài khoản. Giá trị này có thể thấp hơn số dư sổ cái vì có khoản giữ, khoản phong tỏa, giao dịch ghi nợ đang chờ, số dư tối thiểu phải duy trì hoặc hạn chế khác. Với sản phẩm cho phép thấu chi, số dư khả dụng có thể bao gồm phần hạn mức thấu chi còn được sử dụng.

Số dư khả dụng là căn cứ quan trọng để ngân hàng quyết định có chấp nhận một lệnh ghi nợ hay không. Tuy nhiên, không phải mọi khoản tiền hiển thị trong số dư sổ cái đều có thể chi tiêu ngay. Tiền gửi séc/chứng từ chưa thu được, tiền đến chưa quyết toán hoặc khoản bị hạn chế có thể chưa được tính vào khả dụng.

### 1.3. Khoản giữ và khoản phong tỏa

Khoản giữ (hold/reservation) là số tiền tạm thời được dành riêng cho một giao dịch hoặc nghĩa vụ cụ thể. Ví dụ: cấp phép thẻ, lệnh chuyển tiền đang chờ xử lý, khoản đặt cọc hoặc khoản thu nợ sắp đến hạn. Khoản giữ thường làm giảm số dư khả dụng nhưng chưa nhất thiết làm giảm số dư sổ cái.

Phong tỏa là biện pháp hạn chế quyền định đoạt theo căn cứ pháp lý, hợp đồng hoặc chính sách được phép. Phong tỏa có thể áp dụng cho toàn bộ tài khoản hoặc một số tiền cụ thể. Không đồng nhất khoản giữ giao dịch với phong tỏa pháp lý: lý do, thẩm quyền, phạm vi, thời hạn và quy trình giải tỏa khác nhau.

### 1.4. Giao dịch chờ ghi sổ

“Chờ ghi sổ” (pending) là nhãn trạng thái có thể được dùng cho nhiều giai đoạn khác nhau. Một giao dịch chờ có thể là:

- Đã được cấp phép và giữ tiền, đang chờ đơn vị chấp nhận thanh toán gửi dữ liệu quyết toán.
- Đã được ngân hàng tiếp nhận nhưng đang chờ kiểm tra hoặc phê duyệt.
- Đã gửi qua hệ thống thanh toán nhưng chưa có xác nhận quyết toán.
- Đã nhận tiền nhưng chưa xác định đủ tài khoản/người thụ hưởng để ghi có.
- Đã có kết quả xử lý nhưng bút toán chưa hoàn tất hoặc chưa được đồng bộ hiển thị.

Do đó, không thể suy ra ảnh hưởng số dư chỉ từ nhãn “pending”. Cần đọc trạng thái nghiệp vụ, trạng thái thanh toán, trạng thái bút toán và bản ghi khoản giữ.

### 1.5. Bảng phân biệt

| Khái niệm | Đã tác động sổ cái? | Có thể tác động số dư khả dụng? | Ý nghĩa |
|---|---|---|---|
| Giao dịch đã ghi sổ | Có | Có, theo chiều Nợ/Có và hạn chế liên quan | Bút toán đã được hạch toán |
| Cấp phép thẻ đang chờ | Thường chưa | Có, thường giảm khả dụng | Ngân hàng dành trước tiền hoặc hạn mức |
| Lệnh chuyển đang giữ tiền | Tùy kênh; có thể chưa | Có, thường giảm khả dụng | Tiền được dành cho lệnh đang xử lý |
| Tiền đến chưa quyết toán | Chưa ghi có khách hàng | Thông thường chưa tăng khả dụng | Chưa có đủ bằng chứng tiền đã nhận |
| Tiền đã quyết toán nhưng chờ xác định người nhận | Chưa ghi có tài khoản khách hàng | Không tăng khả dụng của khách hàng | Theo dõi ở khoản phải trả chờ xác định |
| Khoản phong tỏa | Không nhất thiết | Có, giảm khả dụng theo phạm vi | Hạn chế quyền sử dụng có căn cứ |
| Giao dịch đã đảo/hoàn | Có bút toán đối ứng riêng | Khả dụng cập nhật theo bút toán và khoản giữ | Không xóa lịch sử giao dịch gốc |

## 2. Cách xác định số dư khả dụng

### 2.1. Công thức nghiệp vụ khái quát

Có thể mô tả số tiền khả dụng như sau:

```text
Số dư khả dụng
  = Số dư sổ cái
  - Các khoản giữ/đặt trước chưa được phản ánh vào sổ cái
  - Các khoản hạn chế sử dụng khác
  + Phần thấu chi còn được phép sử dụng (nếu có)
  + Khoản ghi có chờ được ngân hàng cho phép sử dụng (nếu có)
```

Đây là công thức khái niệm, không phải một công thức áp dụng nguyên trạng cho mọi ngân hàng. Cần lưu ý:

- Nếu giao dịch ghi nợ đã được hạch toán làm giảm số dư sổ cái, không trừ thêm khoản giữ cũ của chính giao dịch đó.
- Nếu một giao dịch pending và một khoản hold cùng đại diện cho một lần giữ tiền, chỉ tính một lần.
- Tiền đến đang chờ quyết toán không được cộng vào khả dụng chỉ vì ứng dụng đã nhận thông điệp.
- Chỉ cộng thấu chi nếu hạn mức còn hiệu lực, chưa bị khóa và tài khoản đáp ứng điều kiện sử dụng.
- Khoản ghi có chờ chỉ được tính nếu sản phẩm và chính sách cho phép sử dụng trước khi hoàn tất hạch toán; phải xác định rõ rủi ro và điều kiện thu hồi.

### 2.2. Không đếm trùng pending debit và hold

Một giao dịch thẻ 1.500.000 VND có thể được hiển thị trong danh sách giao dịch chờ và đồng thời có một bản ghi hold 1.500.000 VND. Đây không phải hai khoản tiền cần trừ. Cả hai bản ghi cùng đại diện một lần cấp phép.

Khi giao dịch được quyết toán, ngân hàng ghi nợ số tiền thực tế và giải phóng khoản giữ tương ứng. Nếu bút toán ghi nợ đã làm giảm số dư sổ cái nhưng hold chưa được giải phóng, số dư khả dụng sẽ bị giảm hai lần. Đối soát phải bảo đảm một giao dịch chỉ có một tác động giữ tiền đang hiệu lực tại mỗi thời điểm.

### 2.3. Số dư tối thiểu và hạn chế khác

Một số tài khoản yêu cầu duy trì số dư tối thiểu hoặc có khoản tiền bị cầm cố, phong tỏa, bảo đảm nghĩa vụ. Những khoản này có thể không mang trạng thái pending nhưng vẫn làm giảm khả năng chi tiêu. Khi khách hàng hỏi vì sao số dư khả dụng thấp hơn số dư sổ cái, ngân hàng cần giải thích được từng thành phần: khoản giữ theo giao dịch, hạn chế theo sản phẩm, phong tỏa và số dư tối thiểu.

## 3. Vòng đời giao dịch chờ và tác động đến số dư

### 3.1. Cấp phép thẻ ghi nợ

Khi khách hàng quẹt/chạm thẻ hoặc thanh toán trực tuyến, đơn vị chấp nhận thanh toán gửi yêu cầu cấp phép. Ngân hàng phát hành kiểm tra thẻ, tài khoản liên kết, hạn mức, số dư khả dụng và kiểm soát rủi ro.

Nếu chấp thuận, ngân hàng có thể đặt giữ số tiền yêu cầu. Với thẻ ghi nợ liên kết tài khoản thanh toán, số dư khả dụng giảm ngay theo số tiền giữ; số dư sổ cái thường chưa đổi. Khi dữ liệu quyết toán được gửi đến, ngân hàng ghi nợ số tiền thực tế và giải phóng khoản giữ tương ứng.

Nếu giao dịch bị từ chối, không được giữ tiền lâu hơn quy tắc đã công bố. Nếu đã đặt giữ rồi nhận thông điệp hủy/đảo hợp lệ, khoản giữ phải được giải phóng. Nếu chỉ không nhận được dữ liệu quyết toán, việc hết hạn giữ không tự chứng minh giao dịch đã bị hủy; ngân hàng phải tuân theo quy tắc thời hạn cấp phép và xử lý giao dịch đến muộn.

### 3.2. Quyết toán thẻ và số tiền thực tế khác số tiền cấp phép

Số tiền cấp phép ban đầu có thể khác số tiền quyết toán. Ví dụ, nhà hàng có thể gửi cấp phép 1.000.000 VND rồi quyết toán 1.100.000 VND theo khoản tiền cuối cùng được chấp nhận; khách sạn hoặc đơn vị thuê xe có thể đặt cọc và chỉ quyết toán một phần sau khi hoàn tất dịch vụ. Quy tắc cụ thể phụ thuộc loại giao dịch, thỏa thuận thẻ và chính sách phát hành.

Khi quyết toán thấp hơn số tiền giữ, ngân hàng ghi nợ số tiền thực tế và giải phóng phần chênh lệch. Khi quyết toán cao hơn, phải áp dụng quy tắc cấp phép bổ sung, hạn mức và khả năng chi trả; không tự coi mọi phần vượt đều được khách hàng cho phép.

### 3.3. Lệnh chuyển tiền đi đang chờ xử lý

Với chuyển khoản, ngân hàng có thể kiểm tra số dư và đặt giữ trước khi gửi lệnh qua kênh thanh toán. Trong giai đoạn giữ tiền, số dư sổ cái có thể chưa thay đổi nhưng số dư khả dụng giảm. Một số kênh hoặc sản phẩm ghi nợ tài khoản ngay khi chấp nhận lệnh; khi đó số dư sổ cái giảm và không được tiếp tục trừ thêm khoản giữ cho cùng giao dịch.

Khi lệnh hoàn tất, bút toán ghi nợ được xác nhận và khoản giữ được chuyển hóa hoặc giải phóng theo cơ chế của kênh. Nếu lệnh bị từ chối trước quyết toán, ngân hàng giải phóng khoản giữ hoặc ghi Có lại tài khoản nếu đã ghi Nợ trước đó. Nếu kết quả chưa rõ do timeout, không tự tạo lệnh mới; phải tra cứu mã giao dịch gốc.

### 3.4. Chuyển tiền đến đang chờ

Thông điệp báo có đến chưa chắc tiền đã được quyết toán hoặc đủ điều kiện ghi có. Nếu ngân hàng chưa nhận được giá trị thanh toán, số dư sổ cái và khả dụng của người nhận không tăng. Nếu tiền đã quyết toán nhưng chưa xác định được tài khoản đích hoặc cần kiểm tra theo quy định, ngân hàng có thể ghi nhận khoản phải trả chờ xác định; khoản đó không phải số dư khả dụng của khách hàng.

Khi đủ điều kiện ghi có, ngân hàng chuyển nghĩa vụ từ khoản phải trả chờ xác định sang tiền gửi khách hàng. Chỉ khi bút toán và điều kiện sử dụng phù hợp, số dư sổ cái và khả dụng mới tăng.

### 3.5. Nộp séc/chứng từ và tiền chưa thu được

Khi khách hàng nộp séc hoặc chứng từ thanh toán, ngân hàng có thể ghi nhận khoản tiền chờ thu hoặc cấp một khoản ghi có tạm thời theo chính sách. Số dư hiển thị và số dư khả dụng có thể khác nhau do thời gian bù trừ, khả năng bị trả lại và quy định về tiền được sử dụng trước.

Nếu khoản ghi có tạm thời được phép sử dụng, ngân hàng phải xác định giới hạn, thời điểm có hiệu lực và cách thu hồi nếu séc bị trả. Nếu chưa được phép sử dụng, số tiền không được tính vào khả dụng. Khi chứng từ bị từ chối sau khi đã ghi có tạm thời, ngân hàng thực hiện bút toán điều chỉnh/thu hồi theo thỏa thuận và quy định, không xóa giao dịch gốc.

### 3.6. Thu nợ tự động, phí và lệnh định kỳ

Một khoản thu nợ hoặc lệnh định kỳ có thể được đặt giữ trước ngày đến hạn. Khi đó số dư khả dụng giảm trước khi bút toán ghi nợ phát sinh. Nếu lệnh bị hủy hoặc không đủ điều kiện thu, khoản giữ phải được giải phóng. Phí có thể được ghi nhận ngay khi dịch vụ phát sinh hoặc chỉ được ghi sổ theo kỳ; nếu ngân hàng dành tiền trước để thu phí, phải thể hiện rõ đó là khoản giữ.

Không được vừa ghi nợ khoản thu nợ vừa giữ nguyên reservation của chính khoản đó. Khi thu một phần do không đủ tiền, hệ thống phải thể hiện số tiền đã thu, số tiền còn thiếu, thứ tự phân bổ vào gốc/lãi/phí và trạng thái khoản vay.

## 4. Ví dụ tính toán khả năng chi tiêu

### 4.1. Hai khoản ghi nợ đang giữ và một khoản tiền đến chưa quyết toán

Tài khoản A có số dư sổ cái 10.000.000 VND. Trong ngày:

- Thẻ ghi nợ có một giao dịch được cấp phép 2.000.000 VND, đang giữ tiền.
- Khách hàng lập lệnh chuyển khoản 3.000.000 VND; ngân hàng đã chấp nhận và đặt giữ, chưa ghi nợ sổ cái.
- Có thông điệp chuyển đến 4.000.000 VND nhưng ngân hàng chưa xác nhận quyết toán.

Giả định cả hai khoản ghi nợ đang giữ đều hợp lệ và khoản tiền đến chưa được phép sử dụng:

| Thành phần | Số tiền |
|---|---:|
| Số dư sổ cái | 10.000.000 VND |
| Giữ cho thẻ | -2.000.000 VND |
| Giữ cho chuyển khoản | -3.000.000 VND |
| Tiền đến chưa quyết toán | Không cộng |
| Số dư khả dụng | 5.000.000 VND |

Nếu khách hàng tiếp tục lập lệnh chuyển 6.000.000 VND, ngân hàng phải từ chối hoặc yêu cầu phương thức tài trợ khác vì số dư khả dụng chỉ còn 5.000.000 VND, giả định không có thấu chi.

### 4.2. Thẻ quyết toán thấp hơn số tiền cấp phép

Tiếp tục ví dụ trên. Giao dịch thẻ được quyết toán 1.800.000 VND thay vì 2.000.000 VND. Ngân hàng ghi nợ 1.800.000 VND vào sổ cái và giải phóng toàn bộ khoản giữ 2.000.000 VND.

| Thành phần sau quyết toán thẻ | Số tiền |
|---|---:|
| Số dư sổ cái ban đầu | 10.000.000 VND |
| Ghi nợ thẻ đã quyết toán | -1.800.000 VND |
| Số dư sổ cái mới | 8.200.000 VND |
| Giữ chuyển khoản còn hiệu lực | -3.000.000 VND |
| Giữ thẻ còn hiệu lực | 0 VND |
| Số dư khả dụng mới | 5.200.000 VND |

Số dư khả dụng tăng 200.000 VND so với trước vì phần giữ thẻ 2.000.000 VND được thay bằng khoản ghi nợ thực tế 1.800.000 VND. Nếu ngân hàng ghi nợ 1.800.000 VND nhưng vẫn trừ tiếp khoản giữ 2.000.000 VND, khả dụng sẽ bị giảm sai 2.000.000 VND.

### 4.3. Chuyển khoản bị từ chối sau khi đã đặt giữ

Tài khoản có số dư sổ cái 12.000.000 VND. Lệnh chuyển 4.000.000 VND được chấp nhận bước đầu và giữ tiền, khiến khả dụng còn 8.000.000 VND. Sau đó hệ thống thanh toán trả từ chối hợp lệ trước khi ghi nợ cuối cùng.

Ngân hàng giải phóng khoản giữ 4.000.000 VND. Số dư sổ cái vẫn là 12.000.000 VND; số dư khả dụng trở lại 12.000.000 VND. Nếu ngân hàng đã ghi nợ sổ cái trước khi nhận từ chối, phải hạch toán bút toán ghi Có/đảo tương ứng; không chỉ xóa dòng pending trên màn hình.

### 4.4. Hai lệnh độc lập cùng cạnh tranh một số dư

Tài khoản B có số dư khả dụng 7.000.000 VND. Khách hàng lập hai lệnh chuyển độc lập, mỗi lệnh 5.000.000 VND, có hai mã lệnh khác nhau. Nếu cả hai được kiểm tra đồng thời trên cùng số dư cũ, không được chấp nhận cả hai rồi để khả dụng âm 3.000.000 VND.

Ngân hàng phải xét và đặt giữ theo một quyết định nhất quán trên tài khoản. Một lệnh có thể được chấp nhận và giữ 5.000.000 VND; lệnh còn lại bị từ chối do chỉ còn 2.000.000 VND khả dụng. Nếu tài khoản có thấu chi còn được phép đủ 3.000.000 VND và các điều kiện khác đáp ứng, kết quả có thể khác theo chính sách.

### 4.5. Thẻ tín dụng: hạn mức khả dụng và dư nợ

Thẻ tín dụng có hạn mức 50.000.000 VND, dư nợ đã ghi sổ 12.000.000 VND và một giao dịch cấp phép đang chờ 4.000.000 VND. Giả định không có khoản giữ hoặc phí khác:

| Chỉ tiêu | Số tiền |
|---|---:|
| Hạn mức thẻ | 50.000.000 VND |
| Dư nợ đã ghi sổ | 12.000.000 VND |
| Giao dịch cấp phép đang chờ | 4.000.000 VND |
| Hạn mức khả dụng | 34.000.000 VND |

Khi giao dịch 4.000.000 VND được quyết toán, dư nợ ghi sổ tăng lên 16.000.000 VND, khoản giữ được giải phóng và hạn mức khả dụng vẫn là 34.000.000 VND. Nếu giao dịch bị hủy và khoản giữ được giải phóng, dư nợ ghi sổ vẫn 12.000.000 VND và hạn mức khả dụng trở lại 38.000.000 VND.

Với thẻ tín dụng, “số dư khả dụng” thường là hạn mức còn được chi tiêu, không phải tiền gửi khách hàng có thể rút. Cần phân biệt dư nợ hiện tại, dư nợ sao kê, số tiền đến hạn và hạn mức còn lại.

## 5. Tác động theo từng loại sản phẩm

### 5.1. Tài khoản thanh toán và thẻ ghi nợ

Khả năng chi tiêu chủ yếu dựa trên số dư khả dụng, khoản giữ, hạn mức thấu chi (nếu có) và hạn chế tài khoản. Giao dịch thẻ được cấp phép thường giảm khả dụng trước khi giảm số dư sổ cái. Chuyển khoản có thể đặt giữ hoặc ghi nợ ngay tùy kênh. Ngân hàng cần quy định rõ mốc nào là thời điểm tiền không còn được dùng cho giao dịch khác.

### 5.2. Thẻ tín dụng

Giao dịch cấp phép thường chiếm dụng hạn mức trước khi trở thành dư nợ đã ghi sổ. Khi quyết toán, khoản chi tiêu được đưa vào dư nợ và khoản giữ tương ứng được giải phóng. Khoản thanh toán thẻ của khách hàng cũng có thể có trạng thái chờ; hạn mức chỉ được khôi phục theo quy tắc ghi nhận tiền thanh toán và mức độ chắc chắn của khoản tiền nhận được.

Không cộng khoản thanh toán thẻ đang chờ vào hạn mức khả dụng nếu ngân hàng chưa cho phép sử dụng trước. Nếu chính sách cho phép, cần kiểm soát khả năng khoản thanh toán bị trả lại và cách điều chỉnh hạn mức.

### 5.3. Tiền gửi tiết kiệm và tiền gửi có kỳ hạn

Tiền gửi có kỳ hạn không phải lúc nào cũng có khả năng chi tiêu như tài khoản thanh toán. Yêu cầu tất toán trước hạn có thể đang chờ xác nhận, tính lãi và kiểm tra điều kiện rút trước hạn. Trong thời gian xử lý, số dư sổ cái có thể chưa thay đổi; ngân hàng có thể đặt giữ khoản tiền dự kiến tất toán để ngăn giao dịch cạnh tranh, nếu điều khoản cho phép.

Khi tất toán, ngân hàng ghi giảm tiền gửi có kỳ hạn, tính lãi theo quy tắc rút trước hạn hoặc đáo hạn, khấu trừ thuế/phí nếu có và ghi Có vào tài khoản nhận. Không cho phép chi tiêu từ khoản tiền gửi chỉ vì yêu cầu tất toán đã được gửi.

### 5.4. Tài khoản doanh nghiệp

Tài khoản doanh nghiệp có thể có nhiều người lập lệnh, người duyệt, lệnh theo lô, hạn mức theo người dùng và hạn mức theo tài khoản. Lệnh đang chờ phê duyệt chưa chắc đã giữ tiền; chính sách phải quy định giữ tại thời điểm lập, khi đủ phê duyệt hay khi gửi thanh toán.

Nếu giữ tiền quá sớm, số dư khả dụng có thể giảm trong khi lệnh chưa được phê duyệt đầy đủ. Nếu giữ quá muộn, nhiều lệnh đồng thời có thể cùng sử dụng một số dư. Ngân hàng cần chọn mốc chiếm dụng hạn mức phù hợp, giải phóng khi lệnh hết hiệu lực/bị từ chối và bảo đảm retry cùng mã không giữ tiền lần hai.

### 5.5. Tài khoản có thấu chi

Với tài khoản được cấp hạn mức thấu chi, số dư khả dụng có thể gồm phần hạn mức còn được rút. Hạn mức phải còn hiệu lực, không bị giảm/khóa và giao dịch phải thuộc phạm vi được phép. Giao dịch pending có thể chiếm dụng hạn mức thấu chi trước khi ghi nợ sổ cái.

Ví dụ số dư sổ cái là -2.000.000 VND, hạn mức thấu chi là 10.000.000 VND và không có hạn chế khác; phần hạn mức còn lại theo cách tính đơn giản là 8.000.000 VND. Nếu có khoản giữ 3.000.000 VND, khả dụng còn 5.000.000 VND. Không được cộng toàn bộ hạn mức 10.000.000 VND vào số dư hiện tại thêm lần nữa.

## 6. Trạng thái, thời hạn giữ và ngoại lệ

### 6.1. Các trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Tác động khả dụng thường gặp |
|---|---|---|
| Chờ cấp phép | Ngân hàng chưa chấp thuận giao dịch | Chưa giữ tiền nếu chưa có quyết định cấp phép |
| Đã cấp phép/đang giữ | Đã chấp thuận bước đầu | Giảm khả dụng theo số tiền giữ |
| Đã gửi quyết toán | Đơn vị chấp nhận thanh toán đã gửi dữ liệu cuối | Tiếp tục giữ cho đến khi bút toán và giải phóng được xử lý |
| Đã ghi sổ | Bút toán đã hạch toán | Số dư sổ cái thay đổi; khoản giữ cũ phải được xử lý |
| Đã đảo/hủy | Có thông điệp đảo/hủy hợp lệ | Giải phóng khoản giữ hoặc ghi bút toán đối ứng |
| Hết hạn giữ | Hết thời hạn giữ theo quy tắc | Có thể giải phóng khả dụng; vẫn cần xử lý giao dịch đến muộn nếu phát sinh |
| Chưa rõ kết quả | Timeout hoặc thiếu xác nhận có thẩm quyền | Không tự tạo giao dịch mới; tra cứu trước khi giữ/ghi sổ lần nữa |
| Tranh chấp/khiếu nại | Khách hàng không thừa nhận hoặc giao dịch có vấn đề | Xử lý theo quy trình tra soát; không tùy tiện đảo số dư |

### 6.2. Hết hạn giữ không luôn đồng nghĩa giao dịch bị hủy

Khoản giữ có thời hạn theo loại thẻ, đơn vị chấp nhận thanh toán, kênh hoặc chính sách. Nếu hết hạn mà dữ liệu quyết toán chưa đến, ngân hàng có thể giải phóng khoản giữ để trả lại khả dụng. Tuy nhiên, giao dịch có thể được đơn vị chấp nhận thanh toán gửi đến muộn theo quy tắc của mạng lưới. Khi đó ngân hàng phải kiểm tra điều kiện xử lý giao dịch đến muộn và quản lý rủi ro tương ứng; không giả định rằng khoản giữ hết hạn đã xóa mọi nghĩa vụ thanh toán.

Nếu giao dịch đến muộn được ghi nợ sau khi hold đã giải phóng, số dư khả dụng có thể giảm tại thời điểm ghi sổ. Ngân hàng cần thông báo/tra soát theo quy tắc, kiểm tra hạn mức và không ghi nhận khoản giữ cũ lần nữa.

### 6.3. Giao dịch một phần hoặc nhiều lần quyết toán

Một giao dịch cấp phép có thể được quyết toán một phần, nhiều lần hoặc điều chỉnh theo đặc thù ngành hàng. Ngân hàng cần theo dõi số tiền đã quyết toán lũy kế, số tiền còn được giữ và số tiền còn lại có thể quyết toán theo quy tắc. Tổng số tiền ghi nợ không được vượt phạm vi cấp phép hoặc giới hạn được phép của loại giao dịch.

Ví dụ khoản giữ 5.000.000 VND, đơn vị chấp nhận thanh toán quyết toán lần đầu 2.000.000 VND. Ngân hàng ghi nợ 2.000.000 VND và giữ phần còn lại 3.000.000 VND nếu giao dịch cho phép quyết toán tiếp. Khi nhận lần quyết toán thứ hai 1.500.000 VND, ghi nợ thêm 1.500.000 VND và xử lý phần giữ còn lại theo tổng giá trị được phép. Không giải phóng toàn bộ khoản giữ sau lần đầu nếu vẫn còn nghĩa vụ quyết toán hợp lệ.

### 6.4. Giao dịch bị từ chối, đảo hoặc hoàn tiền

Từ chối trước ghi sổ thường giải phóng khoản giữ. Đảo giao dịch là bút toán đối ứng hoặc thông điệp hủy/đảo theo quy tắc, gắn với giao dịch gốc. Hoàn tiền thường là giao dịch mới ghi Có cho khách hàng sau khi người bán/đơn vị thanh toán thực hiện hoàn. Hoàn tiền không nhất thiết xuất hiện ngay khi người bán xác nhận trên màn hình.

Nếu khoản ghi nợ đã được hạch toán, không thể chỉ xóa dòng giao dịch gốc. Cần ghi bút toán đối ứng hoặc khoản hoàn riêng, cập nhật số dư và giữ liên kết tham chiếu. Nếu giao dịch chưa ghi sổ nhưng đã có hold, xử lý bằng giải phóng hold theo thông điệp hợp lệ.

### 6.5. Phí và tỷ giá

Phí có thể được giữ cùng giao dịch hoặc ghi nhận riêng. Với giao dịch ngoại tệ, số tiền giữ có thể được tính theo tỷ giá tạm tính; số tiền ghi nợ cuối cùng có thể khác do tỷ giá quyết toán, thời điểm chuyển đổi hoặc phí mạng lưới. Ngân hàng phải xác định rõ khoản chênh lệch ảnh hưởng đến số dư khả dụng như thế nào và cung cấp thông tin đủ để khách hàng đối chiếu.

Không dùng một khoản phí dự kiến để ghi nợ sổ cái khi chưa phát sinh nghĩa vụ theo biểu phí. Nếu giữ cả tiền giao dịch và phí dự kiến, phải thể hiện hai thành phần hoặc tổng giữ có thể giải thích, tránh thu phí hai lần khi quyết toán.

## 7. Phân biệt gửi lại một giao dịch với hai giao dịch hợp lệ

Khi ứng dụng hoặc ngân hàng gửi không nhận được phản hồi, một lệnh có thể được gửi lại. Ngân hàng phải phân biệt retry cùng lệnh với hai chỉ thị độc lập. Chỉ dựa vào số tiền, tài khoản và thời điểm gần nhau không đủ để kết luận giao dịch trùng.

### 7.1. Gửi lại cùng một lệnh

Một lần gửi lại là cùng giao dịch khi có cùng mã yêu cầu ổn định và cùng dữ liệu nghiệp vụ. Ngân hàng tra cứu giao dịch gốc, trả lại trạng thái hiện tại và không tạo thêm khoản giữ, bút toán ghi nợ hoặc tiêu thụ hạn mức. Nếu yêu cầu có cùng mã nhưng khác số tiền hoặc người thụ hưởng, phải báo xung đột và tra soát.

Ví dụ, khách hàng gửi lệnh `TRF-20261215-1001` chuyển 2.000.000 VND. Ứng dụng timeout và gửi lại đúng mã `TRF-20261215-1001`. Ngân hàng chỉ giữ 2.000.000 VND một lần và trả trạng thái của lệnh gốc.

### 7.2. Hai lệnh độc lập

Hai lệnh có hai mã khác nhau, được khách hàng lập và phê duyệt độc lập, phải được xét riêng dù cùng tài khoản nguồn, người nhận và số tiền. Nếu tài khoản có 5.000.000 VND khả dụng và có hai lệnh hợp lệ mỗi lệnh 2.000.000 VND, ngân hàng có thể chấp nhận cả hai và tổng số tiền giữ là 4.000.000 VND. Số dư khả dụng còn 1.000.000 VND trước khi ghi sổ, giả định không có hạn mức khác.

Không gộp hai lệnh hợp lệ thành một giao dịch hoặc loại bỏ một lệnh chỉ vì dữ liệu hiển thị giống nhau. Nếu khách hàng nói không chủ ý tạo lệnh thứ hai, xử lý theo quy trình khiếu nại/tra soát và bằng chứng xác thực; không sửa lịch sử đã ghi nhận.

### 7.3. Bảng quyết định

| Tình huống | Nhận diện | Tác động số dư và hạn mức |
|---|---|---|
| Cùng mã, cùng nội dung, gửi lại sau timeout | Một giao dịch đã tồn tại | Một lần giữ và một lần ghi nợ tối đa |
| Cùng mã nhưng nội dung khác | Xung đột dữ liệu | Không tạo giao dịch/hold mới theo dữ liệu thay đổi |
| Hai mã khác nhau, hai chỉ thị độc lập | Hai giao dịch hợp lệ | Mỗi lệnh kiểm tra và giữ tiền riêng |
| Hai lệnh độc lập cạnh tranh cùng số dư | Hai yêu cầu cùng lúc | Chỉ chấp nhận các lệnh có tổng giữ nằm trong khả dụng và hạn mức |
| Không rõ lệnh cũ đã ghi nợ hay chưa | Trạng thái chưa rõ | Tra cứu bút toán và kênh trước khi gửi lại; không trừ lần hai |

## 8. Quyền phê duyệt và kiểm tra hạn mức khi có giao dịch chờ

### 8.1. Hạn mức giao dịch và số dư khả dụng là hai điều kiện riêng

Một lệnh có thể đủ số dư nhưng vượt hạn mức ngày; hoặc nằm trong hạn mức nhưng không đủ số dư khả dụng. Lệnh chỉ được chấp nhận nếu đáp ứng đồng thời các điều kiện áp dụng: quyền của người lập, phê duyệt cần thiết, hạn mức đơn lẻ/ngày/kênh, số dư khả dụng và trạng thái tài khoản.

### 8.2. Khi nào khoản pending chiếm hạn mức?

Chính sách phải quy định mốc tiêu thụ hạn mức. Với lệnh chuyển tiền, hạn mức có thể bị chiếm dụng khi lệnh được chấp nhận hoặc khi ghi nợ; với thẻ, hạn mức thường bị giảm từ khi cấp phép. Nếu pending đã chiếm hạn mức, retry cùng mã không được chiếm thêm lần nữa. Nếu lệnh bị từ chối/hủy, hạn mức phải được hoàn lại theo quy tắc.

### 8.3. Phê duyệt nhiều cấp

Với tài khoản doanh nghiệp, lệnh có thể cần nhiều cấp phê duyệt. Cần xác định khoản giữ tiền được đặt khi tạo lệnh, sau khi đủ phê duyệt hay khi gửi đi. Nếu đặt giữ trước phê duyệt, phải có thời hạn và cơ chế giải phóng khi lệnh hết hạn hoặc bị từ chối. Nếu đặt giữ sau phê duyệt, phải bảo đảm nhiều lệnh đồng thời không cùng dùng một phần số dư.

Phê duyệt phải gắn với mã lệnh, tài khoản nguồn, người thụ hưởng, số tiền, loại tiền và phạm vi quyền. Nếu nội dung thay đổi, phải đánh giá lại phê duyệt và khoản giữ. Không dùng một phê duyệt cho hai mã lệnh khác nhau ngoài phạm vi ủy quyền.

## 9. Đối soát giao dịch chờ và xử lý kết quả chưa rõ

### 9.1. Các nguồn dữ liệu cần đối chiếu

Đối soát cần liên kết hồ sơ giao dịch, bản ghi cấp phép/hold, sổ tài khoản khách hàng, sổ kế toán, dữ liệu quyết toán của mạng lưới hoặc hệ thống thanh toán và sao kê ngân hàng liên quan. Mỗi nguồn có thể cập nhật ở thời điểm khác nhau; mã tham chiếu phải giúp truy vết xuyên suốt.

Các trường cần có gồm mã giao dịch khách hàng, mã nội bộ, mã tham chiếu kênh, tài khoản nguồn/đích, số tiền cấp phép, số tiền quyết toán, loại tiền, phí, tỷ giá, thời điểm cấp phép, thời điểm gửi/nhận quyết toán, thời điểm ghi sổ, thời điểm giải phóng hold và trạng thái cuối.

### 9.2. Các trường hợp lệch thường gặp

| Trường hợp | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Có hold nhưng không có giao dịch quyết toán | Khả dụng giảm, ledger chưa đổi | Kiểm tra trạng thái cấp phép, thời hạn và thông điệp hủy; giải phóng đúng quy tắc |
| Đã ghi nợ nhưng hold còn nguyên | Ledger giảm và khả dụng bị giảm quá mức | Liên kết bút toán với hold; giải phóng hold tương ứng |
| Có quyết toán nhưng chưa có bút toán | Dữ liệu kênh có giao dịch, sổ khách hàng chưa đổi | Tra cứu lô/bút toán; hạch toán hoặc đưa vào ngoại lệ theo thời điểm cut-off |
| Có bút toán nhưng thiếu xác nhận kênh | Ledger đã đổi, trạng thái kênh chưa rõ | Tra soát mã tham chiếu; không ghi nợ/ghi có lại |
| Hold đã hết hạn nhưng giao dịch đến muộn | Khả dụng đã tăng, sau đó nhận presentment | Kiểm tra quy tắc giao dịch đến muộn, ghi nhận một lần và xử lý rủi ro |
| Hai bản ghi cùng mã giao dịch | Có khả năng retry hoặc xử lý lặp | Xác định bản gốc; không nhân đôi bút toán hoặc khoản giữ |
| Hai mã độc lập cùng số tiền | Có thể là hai lệnh hợp lệ | Đối chiếu từng mã; không tự động loại một giao dịch |
| Tiền đến pending nhưng chưa quyết toán | Chỉ có thông điệp | Không cộng khả dụng; chờ bằng chứng quyết toán |

### 9.3. Xử lý timeout và trạng thái chưa rõ

Timeout chỉ cho biết chưa nhận được phản hồi trong thời gian chờ. Nó không chứng minh giao dịch thất bại hoặc thành công. Ngân hàng phải giữ mã giao dịch gốc, tra cứu trạng thái ở hệ thống thanh toán và sổ kế toán trước khi tạo lại lệnh, giải phóng hold hoặc ghi bút toán điều chỉnh.

Nếu lệnh đã được ghi nợ nhưng phản hồi chưa về, không gửi lệnh mới cùng mục đích. Nếu lệnh chưa ghi nợ và chưa có hold, có thể tiếp tục theo cơ chế retry của chính mã lệnh. Nếu trạng thái không thể xác định ngay, chuyển vào hàng đợi tra soát với tuổi khoản, số tiền, người phụ trách và thời hạn xử lý.

### 9.4. Đối soát cuối ngày

Cuối ngày, tổng các khoản giữ đang hiệu lực phải khớp với bản ghi hold chưa được chuyển hóa hoặc giải phóng. Tổng số giao dịch ghi nợ/ghi có đã hạch toán phải khớp với dữ liệu quyết toán theo quy tắc cut-off. Các khoản pending chưa kết thúc phải được chuyển tiếp sang ngày sau với trạng thái và người phụ trách.

Báo cáo cần thể hiện số lượng và tổng giá trị theo nhóm: hold thẻ, chuyển khoản đang giữ, giao dịch chờ quyết toán, ghi có chờ xác định, giao dịch đến muộn, giao dịch đã đảo/hoàn và khoản chờ tra soát. Không để một khoản pending biến mất khi hết ngày hoặc bị tính đồng thời ở hold và bút toán đã ghi sổ.

## 10. Yêu cầu khi tải giao dịch cao

### 10.1. Độ trễ theo từng mốc nghiệp vụ

Chỉ tiêu thời gian cần được đo riêng cho:

- Từ khi nhận yêu cầu đến khi trả kết quả cấp phép.
- Từ khi chấp nhận lệnh đến khi khoản giữ được phản ánh vào số dư khả dụng.
- Từ khi nhận dữ liệu quyết toán đến khi ghi sổ và giải phóng hold.
- Từ khi nhận thông điệp hủy/đảo đến khi khả dụng được khôi phục.
- Từ khi phát hiện trạng thái chưa rõ đến khi có kết quả tra soát.

Thông lượng đỉnh, độ trễ p95/p99, tỷ lệ timeout và tuổi giao dịch chờ phải được xác định theo kênh, loại sản phẩm và loại giao dịch. Không dùng một ngưỡng chung khi chưa có cam kết sản phẩm/kênh đã phê duyệt. Khách hàng cần nhận được phản hồi phân biệt rõ “đã tiếp nhận”, “đã giữ tiền”, “đã ghi sổ” và “đã hoàn tất”.

### 10.2. Tính đúng của số dư khi giao dịch đồng thời

Giả sử tài khoản có 6.000.000 VND khả dụng và đồng thời nhận ba lệnh độc lập, mỗi lệnh 3.000.000 VND. Ngân hàng không được để cả ba lệnh cùng đọc số dư 6.000.000 VND rồi cùng được chấp nhận. Việc kiểm tra và đặt giữ phải được thực hiện như một quyết định nhất quán trên cùng tài khoản.

Các yêu cầu nghiệp vụ:

- Tổng tiền giữ và ghi nợ của các lệnh đã chấp nhận không vượt số dư khả dụng cộng hạn mức được phép.
- Một mã lệnh chỉ tạo một lần giữ, một lần tiêu thụ hạn mức và một lần ghi nợ cuối cùng.
- Hai mã lệnh độc lập được xét riêng; nếu không đủ tiền cho tất cả, chấp nhận theo thứ tự hoặc quy tắc ưu tiên đã công bố.
- Khi hold chuyển thành bút toán ghi sổ, không làm giảm khả dụng hai lần.
- Khi lệnh bị từ chối/hủy, hold và hạn mức được giải phóng đúng một lần.

### 10.3. Theo dõi giao dịch pending kéo dài

Ngân hàng cần theo dõi số lượng, tổng giá trị và tuổi giao dịch pending theo từng trạng thái. Cảnh báo phải gắn với hành động: tra cứu mạng lưới, yêu cầu phản hồi từ ngân hàng đối tác, giải phóng hold theo quy tắc hoặc chuyển cấp. Không giải phóng khoản giữ chỉ vì hệ thống quá tải hoặc bộ đếm thời gian nội bộ hết hạn khi chưa kiểm tra điều kiện của kênh.

## 11. Hồ sơ giao dịch và dấu vết kiểm toán

Mỗi giao dịch chờ cần cho phép xác định vì sao số dư khả dụng thay đổi, khoản giữ nào đang hoạt động và khi nào bút toán cuối cùng phát sinh. Hồ sơ tối thiểu gồm:

| Nhóm dữ liệu | Nội dung |
|---|---|
| Định danh | Mã yêu cầu khách hàng, mã giao dịch nội bộ, mã tham chiếu thanh toán/thẻ và mã giao dịch gốc |
| Chủ thể | Chủ tài khoản, người lập lệnh, người phê duyệt, đơn vị chấp nhận thanh toán/ngân hàng đối tác |
| Số tiền | Số tiền yêu cầu, số tiền cấp phép, số tiền quyết toán, số tiền giữ, phí, tỷ giá và loại tiền |
| Trạng thái | Pending, hold, đã gửi, đã quyết toán, đã ghi sổ, đảo, hoàn, hết hạn hoặc chưa rõ |
| Số dư | Số dư sổ cái, số dư khả dụng trước/sau, hạn mức trước/sau và các khoản hạn chế |
| Thời gian | Thời điểm yêu cầu, cấp phép, đặt giữ, quyết toán, ghi sổ, giải phóng và phản hồi |
| Kế toán | Số bút toán, tài khoản Nợ/Có, tài khoản chờ và mã lô |
| Kiểm soát | Quyền/phê duyệt, kết quả kiểm tra, lý do từ chối và người xử lý ngoại lệ |

Không ghi đè trạng thái cũ. Khi hold được giải phóng, lưu lý do và sự kiện kích hoạt. Khi ghi sổ hoặc đảo, liên kết bút toán với giao dịch và hold gốc. Nhật ký phải đủ để tái dựng số dư khả dụng tại một thời điểm trong quá khứ.

## 12. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau xác nhận số dư khả dụng và hạn mức phản ánh đúng các giao dịch chờ. Thời hạn hold, ngưỡng p95/p99 và thứ tự xử lý lệnh đồng thời cần được cấu hình theo sản phẩm và kênh đã phê duyệt.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-BAL-PEND-01 | Tài khoản có số dư sổ cái 10.000.000 VND, chưa có hold | Số dư khả dụng là 10.000.000 VND nếu không có hạn chế khác |
| BANK-BAL-PEND-02 | Thẻ ghi nợ được cấp phép 2.000.000 VND | Số dư sổ cái chưa đổi; số dư khả dụng giảm 2.000.000 VND theo khoản giữ |
| BANK-BAL-PEND-03 | Một giao dịch pending và hold cùng mã đại diện một khoản 2.000.000 VND | Chỉ giảm khả dụng một lần, không trừ hai bản ghi |
| BANK-BAL-PEND-04 | Giao dịch thẻ quyết toán 1.800.000 VND từ hold 2.000.000 VND | Ghi nợ 1.800.000 VND, giải phóng hold; khả dụng tăng ròng 200.000 VND so với lúc giữ |
| BANK-BAL-PEND-05 | Giao dịch thẻ bị hủy và có thông điệp đảo hợp lệ | Giải phóng hold đúng một lần; không tạo bút toán ghi nợ cuối cùng |
| BANK-BAL-PEND-06 | Hold hết hạn nhưng chưa có kết quả quyết toán | Áp dụng quy tắc thời hạn; lưu trạng thái và xử lý giao dịch đến muộn nếu phát sinh |
| BANK-BAL-PEND-07 | Chuyển khoản 4.000.000 VND đã đặt giữ nhưng chưa ghi sổ | Ledger không đổi; khả dụng giảm 4.000.000 VND |
| BANK-BAL-PEND-08 | Chuyển khoản bị từ chối trước ghi sổ | Giải phóng hold; khả dụng trở lại đúng mức trước lệnh |
| BANK-BAL-PEND-09 | Chuyển khoản đã ghi nợ sổ cái | Ledger giảm đúng số tiền; hold của cùng giao dịch không bị trừ thêm |
| BANK-BAL-PEND-10 | Thông điệp tiền đến chưa có bằng chứng quyết toán | Không tăng ledger hoặc khả dụng của người nhận |
| BANK-BAL-PEND-11 | Tiền đến đã quyết toán nhưng chờ xác định người thụ hưởng | Ghi nhận khoản phải trả chờ xác định; không cộng vào khả dụng khách hàng |
| BANK-BAL-PEND-12 | Khoản tiền đến được xác minh và ghi có hợp lệ | Ledger và khả dụng tăng đúng số tiền được phép sử dụng |
| BANK-BAL-PEND-13 | Séc/chứng từ được ghi có tạm nhưng đang bị giữ | Hiển thị riêng tiền chờ thu và phần khả dụng theo chính sách |
| BANK-BAL-PEND-14 | Séc bị trả sau khi đã cấp ghi có tạm | Ghi nhận bút toán thu hồi/điều chỉnh theo quy trình; giữ lịch sử giao dịch gốc |
| BANK-BAL-PEND-15 | Thẻ tín dụng hạn mức 50.000.000 VND, dư nợ 12.000.000 VND, hold 4.000.000 VND | Hạn mức khả dụng là 34.000.000 VND |
| BANK-BAL-PEND-16 | Giao dịch thẻ tín dụng 4.000.000 VND được quyết toán | Dư nợ tăng lên 16.000.000 VND; hạn mức khả dụng vẫn 34.000.000 VND nếu không có thay đổi khác |
| BANK-BAL-PEND-17 | Hai lệnh độc lập 2.000.000 VND cùng tài khoản có khả dụng 5.000.000 VND | Có thể giữ cả hai; khả dụng còn 1.000.000 VND |
| BANK-BAL-PEND-18 | Cùng mã lệnh được gửi lại sau timeout | Trả trạng thái giao dịch gốc; không tạo hold, ghi nợ hoặc tiêu thụ hạn mức lần hai |
| BANK-BAL-PEND-19 | Cùng mã lệnh nhưng số tiền/người thụ hưởng thay đổi | Báo xung đột; không thay đổi giao dịch gốc hoặc tạo khoản giữ mới |
| BANK-BAL-PEND-20 | Hai mã lệnh khác nhau cùng số tiền/người nhận | Xử lý riêng nếu là hai chỉ thị độc lập; không tự động loại một lệnh |
| BANK-BAL-PEND-21 | Hai lệnh đồng thời cạnh tranh số dư không đủ | Tổng hold/ghi nợ không vượt khả dụng cộng hạn mức được phép |
| BANK-BAL-PEND-22 | Tài khoản có thấu chi nhưng hạn mức đã hết hiệu lực | Không cộng phần thấu chi vào số dư khả dụng |
| BANK-BAL-PEND-23 | Giao dịch ghi sổ nhưng hold cũ chưa giải phóng | Phát hiện lệch và giải phóng hold tương ứng; không giảm khả dụng hai lần |
| BANK-BAL-PEND-24 | Giao dịch pending chưa rõ kết quả khi đóng ngày | Chuyển tiếp trạng thái, số tiền, tuổi khoản và người xử lý sang kỳ sau |
| BANK-BAL-PEND-25 | Giao dịch ở tải đỉnh đã thống nhất | Đạt ngưỡng p95/p99 theo từng mốc; không sai số dư hoặc nhân đôi hold/bút toán |
| BANK-BAL-PEND-26 | Tra cứu số dư khả dụng tại một thời điểm quá khứ | Tái dựng được ledger, hold, hạn chế, hạn mức và giao dịch đã ghi sổ tại thời điểm đó |

### Ví dụ kiểm tra tổng hợp

Tài khoản thanh toán C có số dư sổ cái 15.000.000 VND và không có thấu chi. Trong cùng khoảng thời gian, khách hàng có một giao dịch thẻ ghi nợ được cấp phép 3.000.000 VND, một lệnh chuyển khoản độc lập 4.000.000 VND đã đặt giữ và một thông điệp chuyển đến 5.000.000 VND chưa có xác nhận quyết toán. Sau đó giao dịch thẻ được quyết toán 2.700.000 VND; lệnh chuyển khoản bị từ chối; khoản tiền đến chỉ được quyết toán vào ngày làm việc tiếp theo.

Kết quả cần quan sát:

1. Khi cả hai khoản ghi nợ đang giữ, số dư sổ cái vẫn 15.000.000 VND và số dư khả dụng là 8.000.000 VND. Khoản tiền đến 5.000.000 VND chưa được cộng.
2. Khi thẻ quyết toán 2.700.000 VND, số dư sổ cái giảm còn 12.300.000 VND; hold thẻ 3.000.000 VND được giải phóng. Hold chuyển khoản 4.000.000 VND còn hiệu lực nên khả dụng là 8.300.000 VND.
3. Khi chuyển khoản bị từ chối, hold 4.000.000 VND được giải phóng. Số dư sổ cái vẫn 12.300.000 VND và khả dụng tăng lên 12.300.000 VND.
4. Khi khoản tiền đến được quyết toán và ghi có hợp lệ 5.000.000 VND, số dư sổ cái tăng lên 17.300.000 VND; khả dụng tăng tương ứng nếu không có hạn chế khác.
5. Nếu thông điệp chuyển đến được gửi lại cùng mã, chỉ ghi có một lần. Nếu có một lệnh đến khác với mã tham chiếu độc lập, xử lý riêng.
6. Đối soát cuối ngày chứng minh hold thẻ đã được chuyển thành một bút toán 2.700.000 VND, hold chuyển khoản đã được giải phóng, khoản tiền đến vẫn chờ ở ngày đầu và không có khoản nào bị tính hai lần.

Khi nghiệm thu, phải đối chiếu đồng thời sổ cái, số dư khả dụng, các khoản giữ, dữ liệu cấp phép/quyết toán, bút toán và hạn mức. Một con số số dư trên màn hình mà không giải thích được các khoản pending và hold chưa đủ để kết luận nghiệp vụ đúng.
