# Sai lệch ngày xử lý, ngày giá trị và đồng tiền

Khi đối soát giao dịch ngân hàng, số tiền hoặc ngày trên hai nguồn dữ liệu có thể khác nhau dù giao dịch vẫn đang được xử lý đúng. Một lệnh được chấp nhận ngày D có thể được ghi sổ ngày D+1, settlement ở một ngày khác và mang ngày giá trị D. Một khoản chuyển ngoại tệ có thể có số tiền gốc đúng nhưng số tiền quy đổi khác do tỷ giá, cách làm tròn hoặc phí ngân hàng trung gian. Nếu chỉ so sánh ngày và số tiền hiển thị mà không xét bản chất của từng mốc, ngân hàng có thể kết luận nhầm giao dịch thiếu tiền, ghi trùng, hoặc bỏ sót khoản phải điều chỉnh.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Đối soát và chênh lệch**. Nội dung tập trung vào phân tích sai lệch ngày xử lý, ngày ghi sổ, ngày settlement, ngày giá trị và đồng tiền; đối chiếu giữa sổ cái, sao kê tài khoản, clearing, tài khoản nostro/vostro và dữ liệu ngân hàng đối tác; xác định chênh lệch thời điểm, tỷ giá, phí, làm tròn, partial settlement và return; xử lý tài khoản chờ/suspense; và lập bút toán điều chỉnh có căn cứ.

Nguyên tắc cốt lõi là đối chiếu cùng một giao dịch theo mã tham chiếu, đồng tiền, số tiền gốc, ngày giá trị và trạng thái tài chính. Một lệnh bị gửi lại do timeout vẫn là lệnh gốc, không được ghi Nợ hoặc ghi nhận chênh lệch lần hai. Hai lệnh hợp lệ có chỉ thị riêng phải được đối chiếu riêng, dù cùng tài khoản, cùng số tiền hoặc cùng ngày. Khi tải cao, đối soát phải có SLA, không làm sai số dư và phải giữ được các khoản chưa rõ kết quả cho đến khi có bằng chứng cuối.

## 1. Sai lệch ngày và đồng tiền trong đối soát là gì?

Sai lệch ngày/đồng tiền là khác biệt giữa các nguồn ghi nhận về thời điểm hoặc giá trị quy đổi của cùng một giao dịch. Sai lệch có thể là:

- **Chênh lệch thời điểm (timing difference):** giao dịch đã xuất hiện ở một nguồn nhưng chưa xuất hiện ở nguồn còn lại do lịch xử lý, cut-off hoặc thời gian gửi nhận.
- **Chênh lệch ngày nghiệp vụ:** hai nguồn gán giao dịch vào ngày xử lý khác nhau theo lịch riêng.
- **Chênh lệch ngày ghi sổ:** thời điểm bút toán được ghi vào sổ cái khác nhau.
- **Chênh lệch ngày giá trị:** hai nguồn dùng ngày hiệu lực tài chính khác nhau.
- **Chênh lệch ngày settlement:** ngày quyết toán giữa các bên khác ngày ghi sổ hoặc ngày giá trị.
- **Chênh lệch đồng tiền:** hai nguồn trình bày số tiền bằng các đồng tiền khác nhau.
- **Chênh lệch tỷ giá:** số tiền quy đổi khác do tỷ giá, thời điểm chốt, spread hoặc nguồn tỷ giá.
- **Chênh lệch làm tròn:** khác biệt nhỏ do cách làm tròn ở từng dòng hoặc tổng lô.
- **Chênh lệch phí:** số tiền nhận ròng khác số tiền gửi do phí ngân hàng gửi, trung gian hoặc ngân hàng nhận.
- **Sai lệch thực:** thiếu, thừa, ghi trùng, sai ngày giá trị, sai đồng tiền hoặc sai bút toán mà không được giải thích bằng quy tắc hợp lệ.

Không phải mọi khác biệt đều là lỗi. Nhiệm vụ đối soát là xác định khác biệt nào được giải thích bởi quy trình và khác biệt nào cần điều tra/điều chỉnh.

## 2. Phân biệt các mốc ngày

Một giao dịch có thể có nhiều ngày cùng lúc. Không nên dùng một trường duy nhất để thay thế mọi mốc.

| Mốc ngày/thời điểm | Ý nghĩa | Câu hỏi đối soát |
|---|---|---|
| Created time/date | Khách hàng tạo lệnh | Khách hàng bắt đầu yêu cầu khi nào? |
| Received time/date | Ngân hàng nhận được yêu cầu | Lệnh đã đến kênh/ngân hàng lúc nào? |
| Accepted time/date | Ngân hàng chấp nhận xử lý lệnh | Lệnh đã đủ điều kiện và được nhận xử lý ngày nào? |
| Business date | Ngày nghiệp vụ theo lịch ngân hàng/sản phẩm | Lệnh thuộc ngày xử lý nào? |
| Posting date | Ngày bút toán ghi vào sổ cái | Số dư sổ cái thay đổi ngày nào? |
| Value date | Ngày hiệu lực tài chính | Ngày nào dùng để tính lãi hoặc hiệu lực nghĩa vụ? |
| Settlement date | Ngày quyết toán giữa các bên | Tiền được quyết toán ngày nào? |
| Statement date | Ngày dòng giao dịch xuất hiện trên sao kê | Nguồn sao kê thể hiện giao dịch vào ngày nào? |
| FX rate date/time | Thời điểm tỷ giá áp dụng | Tỷ giá nào và tại thời điểm nào được dùng? |
| Reconciliation date | Ngày ngân hàng chạy đối soát | Giao dịch được kiểm tra trong phiên nào? |

### Ví dụ một giao dịch qua ngày

Khách hàng tạo lệnh chuyển 100 triệu VND lúc 16:55 ngày D. Ngân hàng chấp nhận và giữ chỗ ngày D. Bút toán ghi Nợ được ghi sổ lúc 00:10 ngày D+1 do batch cuối ngày; ngày giá trị theo quy tắc sản phẩm là D; settlement với ngân hàng nhận hoàn tất D+1.

| Mốc | Giá trị |
|---|---|
| Created date | D |
| Accepted/business date | D |
| Posting date | D+1 |
| Value date | D |
| Settlement date | D+1 |

Đối soát phải ghép các mốc này với nhau. Không coi việc posting D+1 là ghi Nợ trễ hoặc sai nếu quy tắc sản phẩm đã cho phép posting sau cut-off với value date D.

## 3. Phân biệt ngày nghiệp vụ, ngày ghi sổ và ngày giá trị

Ba mốc này có mục đích khác nhau:

- Ngày nghiệp vụ xác định lệnh thuộc chu kỳ xử lý nào.
- Ngày ghi sổ xác định bút toán xuất hiện trên sổ cái và báo cáo kế toán.
- Ngày giá trị xác định thời điểm hiệu lực tài chính theo sản phẩm/hợp đồng.

Ví dụ, tiền chuyển đến tài khoản ngày D+1 nhưng value date là D theo thỏa thuận và quy tắc tuyến. Nếu hệ thống tính lãi tiền gửi từ ngày D+1 thay vì D, khách hàng có thể bị thiếu một ngày lãi. Ngược lại, nếu ghi value date D khi tiền chưa đủ điều kiện và không có căn cứ, ngân hàng có thể trả lãi sai.

### Các câu hỏi bắt buộc

- Sản phẩm dùng mốc nào để tính lãi?
- Ngày giá trị có thể lùi so với posting date trong trường hợp nào?
- Giao dịch được chấp nhận trước cut-off nhưng posting D+1 được xử lý ra sao?
- Lệnh được tạo trước cut-off nhưng accepted sau cut-off thuộc ngày nào?
- Ngày nghỉ có làm thay đổi ngày giá trị hoặc ngày đến hạn không?
- Khi sửa ngày giá trị, các khoản lãi/phí và báo cáo nào cần tính lại?

Không tự động sửa value date chỉ để khớp ngày trên sao kê. Cần căn cứ hợp đồng, lịch thanh toán, thông điệp đối tác và quy tắc sản phẩm.

## 4. Nguồn dữ liệu cần đối chiếu

Đối soát ngày và đồng tiền cần kết hợp nhiều nguồn vì mỗi nguồn ghi nhận một phần vòng đời giao dịch.

| Nguồn | Dữ liệu quan trọng | Vai trò |
|---|---|---|
| Sổ cái (GL) | Journal, posting date, tài khoản Nợ/Có, đồng tiền hạch toán | Xác nhận hiệu ứng kế toán |
| Sub-ledger/tài khoản khách hàng | Số dư, hold, value date, số tiền giao dịch | Xác nhận tác động lên khách hàng |
| Sao kê ngân hàng đối tác | Entry date, value date, amount, currency, reference | Xác nhận dòng tiền tại đối tác |
| Clearing/settlement | Số tiền, phiên, ngày settlement, trạng thái | Xác nhận nghĩa vụ thanh toán |
| Nostro statement | Số dư và biến động tài khoản ngân hàng tại đại lý | Xác nhận tiền thanh toán ngoại tệ/liên ngân hàng |
| Vostro statement | Số dư tài khoản ngân hàng đối tác mở tại ngân hàng mình | Đối chiếu nghĩa vụ với ngân hàng khác |
| Hệ thống tỷ giá | Tỷ giá mua/bán, nguồn, thời điểm, loại tỷ giá | Giải thích giá trị quy đổi |
| Hệ thống phí | Phí gửi, phí trung gian, phí nhận, thuế | Giải thích chênh lệch tiền ròng |
| Hệ thống chuyển tiền | Mã lệnh, mã tham chiếu, trạng thái, retry/return | Ghép đúng vòng đời giao dịch |
| Lịch ngày kinh doanh | Cut-off, ngày nghỉ, phiên thanh toán | Giải thích chênh lệch ngày |

Một dòng sao kê không có cùng mã giao dịch nội bộ vẫn có thể được ghép bằng tổ hợp tham chiếu, tài khoản, số tiền, đồng tiền, ngày và thông tin đối tác. Tuy nhiên, ghép mờ phải được đánh dấu độ tin cậy và chờ xác nhận khi có nhiều ứng viên.

## 5. Phân biệt chênh lệch thời điểm với sai lệch thực

### Chênh lệch thời điểm hợp lệ

Một giao dịch đã ghi Nợ trong sổ khách hàng nhưng chưa xuất hiện trên sao kê nostro vì ngân hàng đại lý cập nhật vào phiên tiếp theo. Nếu mã tham chiếu, số tiền, đồng tiền và trạng thái thanh toán phù hợp, khoản này có thể được ghi nhận là timing difference với ngày dự kiến đối chiếu lại.

### Sai lệch thực

Ví dụ:

- Sổ cái ghi Nợ 100 triệu nhưng sao kê ngân hàng chỉ xác nhận 90 triệu và không có phí/partial settlement giải thích.
- Một giao dịch có hai journal ghi Nợ cùng mã lệnh.
- Sao kê nostro có khoản ghi Nợ không có lệnh hoặc nghĩa vụ tương ứng.
- Value date trên sổ phụ khác hợp đồng và làm sai lãi.
- Giao dịch USD bị ghi nhận nhầm thành EUR.
- Tỷ giá áp dụng không phải tỷ giá đã chốt cho lệnh.

### Bảng phân loại

| Dấu hiệu | Phân loại ban đầu | Hành động |
|---|---|---|
| Có ở GL, chưa có ở sao kê đối tác; chưa quá SLA | Timing difference có thể hợp lệ | Theo dõi đến phiên kế tiếp |
| Có ở sao kê đối tác, chưa có ở GL | Thiếu ghi nhận hoặc đang chờ import | Tra cứu message/journal, không ghi bù tùy tiện |
| Cùng mã lệnh có hai ghi Nợ | Nghi trùng lặp | Kiểm tra retry và journal gốc |
| Khác số tiền do phí có chứng từ | Chênh lệch phí | Phân bổ đúng bên chịu phí |
| Khác số tiền quy đổi, số tiền gốc khớp | Chênh lệch tỷ giá/làm tròn | Kiểm tra quote và phương pháp quy đổi |
| Khác ngày nhưng value date đúng hợp đồng | Chênh lệch ngày ghi sổ/thời điểm | Giữ timing item, không sửa ngày |
| Value date sai và ảnh hưởng lãi | Sai lệch thực | Điều chỉnh ngày giá trị và tính lại lãi |
| Không ghép được đối tác/tham chiếu | Chưa xác định | Đưa suspense/exception, điều tra |

Không để một khoản ở trạng thái timing difference vô thời hạn. Mỗi khoản cần ngày phát sinh, số tiền, lý do, SLA, người phụ trách và ngày phải xem xét lại.

## 6. Quy tắc xác định ngày đối soát và ngày xử lý

Đối tác có thể sử dụng lịch ngày kinh doanh khác ngân hàng mình. Đối soát phải biết lịch nào áp dụng cho từng tuyến.

Các yếu tố:

- Giờ cut-off của ngân hàng gửi.
- Giờ cut-off của ngân hàng nhận hoặc đại lý.
- Ngày làm việc của đồng tiền thanh toán.
- Ngày nghỉ quốc gia và ngày nghỉ hệ thống thanh toán.
- Phiên clearing/settlement.
- Thời điểm nhận file sao kê.
- Ngày nghiệp vụ và múi giờ.
- Quy tắc chuyển ngày khi hệ thống gián đoạn.

### Ví dụ

Ngân hàng gửi lệnh USD ngày thứ Sáu trước cut-off Việt Nam. Ngân hàng đại lý tại thị trường USD nghỉ ngày thứ Hai. Lệnh có thể được accepted ngày thứ Sáu nhưng settlement vào ngày làm việc kế tiếp của tuyến. Sao kê nostro có thể xuất hiện sau đó với entry date và value date khác nhau.

Đối soát không nên kết luận thiếu tiền ngay khi sao kê chưa có trong ngày D. Cần xác định thời hạn bình thường của tuyến và giữ khoản chờ với tham chiếu gốc.

## 7. Đồng tiền giao dịch, đồng tiền tài khoản và đồng tiền báo cáo

Một giao dịch có thể liên quan nhiều đồng tiền. Cần phân biệt:

| Đồng tiền | Ý nghĩa | Ví dụ |
|---|---|---|
| Transaction currency | Đồng tiền khách hàng yêu cầu chuyển/nhận | USD 10.000 |
| Debit account currency | Đồng tiền tài khoản nguồn | VND |
| Credit account currency | Đồng tiền tài khoản nhận | USD hoặc VND |
| Settlement currency | Đồng tiền thanh toán với ngân hàng/đối tác | USD |
| Functional currency | Đồng tiền ghi nhận kế toán của pháp nhân/ngân hàng | VND |
| Reporting currency | Đồng tiền dùng cho báo cáo quản trị/hợp nhất | VND |

Không so sánh trực tiếp 10.000 USD với 251.000.000 VND mà kết luận sai lệch. Cần giữ số tiền gốc ở đồng tiền giao dịch và số tiền quy đổi ở đồng tiền chức năng/báo cáo.

### Trường dữ liệu cần lưu

- Số tiền và đồng tiền gốc.
- Số tiền ghi Nợ và đồng tiền tài khoản nguồn.
- Số tiền ghi Có và đồng tiền tài khoản nhận.
- Số tiền settlement và đồng tiền settlement.
- Tỷ giá, loại tỷ giá, nguồn và thời điểm chốt.
- Số tiền quy đổi và đồng tiền chức năng.
- Quy tắc làm tròn và độ chính xác.
- Phí từng bên và đồng tiền thu phí.

## 8. Tỷ giá áp dụng và thời điểm chốt tỷ giá

Tỷ giá cần được xác định theo sản phẩm, loại giao dịch, hướng mua/bán, thời điểm và nguồn được ngân hàng phê duyệt.

### Các loại tỷ giá có thể xuất hiện

- Tỷ giá khách hàng được báo và chấp nhận.
- Tỷ giá mua/bán theo bảng giá tại thời điểm giao dịch.
- Tỷ giá thương lượng cho khách hàng/doanh nghiệp.
- Tỷ giá tham chiếu để báo cáo hoặc đánh giá lại.
- Tỷ giá settlement của ngân hàng đại lý.
- Tỷ giá kế toán tại ngày ghi nhận/đánh giá lại.

Các tỷ giá này có thể khác nhau vì mục đích khác nhau. Không thay tỷ giá giao dịch đã chốt bằng tỷ giá cuối ngày chỉ để khớp báo cáo.

### Ví dụ quy đổi

Khách hàng chuyển 10.000 USD từ tài khoản VND. Tỷ giá bán USD được chốt là 25.100 VND/USD:

\[
10.000\times25.100=251.000.000\text{ VND}
\]

Tài khoản nguồn bị ghi Nợ 251 triệu VND cho phần gốc quy đổi, chưa tính phí nếu thu riêng. Nếu báo cáo đối soát dùng tỷ giá 25.050 VND/USD, giá trị quy đổi là:

\[
10.000\times25.050=250.500.000\text{ VND}
\]

Chênh lệch quy đổi báo cáo là 500.000 VND. Đây không phải thiếu tiền chuyển nếu khách hàng đã được áp dụng đúng tỷ giá 25.100 theo giao dịch. Cần tách chênh lệch tỷ giá giao dịch với chênh lệch đánh giá lại cuối kỳ.

### Hướng mua/bán

Ngân hàng phải xác định chiều giao dịch:

- Ngân hàng bán USD và mua VND từ khách hàng;
- Ngân hàng mua USD và trả VND cho khách hàng;
- Hoặc chuyển giữa hai tài khoản cùng đồng tiền.

Dùng nhầm tỷ giá mua thay cho tỷ giá bán có thể tạo chênh lệch lớn. Đối soát phải lưu loại quote và hướng giao dịch, không chỉ lưu một con số tỷ giá.

## 9. Chênh lệch do làm tròn

Chênh lệch làm tròn thường nhỏ nhưng có thể tích lũy trong lô lớn.

Các điểm cần thống nhất:

- Làm tròn tỷ giá đến bao nhiêu chữ số.
- Làm tròn số tiền quy đổi từng giao dịch hay chỉ tổng lô.
- Làm tròn phí và thuế riêng hay cộng trước khi làm tròn.
- Dùng quy tắc half-up, half-even hay quy tắc sản phẩm khác.
- Đơn vị tiền nhỏ nhất được phép hạch toán.
- Cách xử lý phần dư do tổng các dòng khác tổng đã quy đổi.

### Ví dụ

Ba khoản 1 USD, mỗi khoản quy đổi ở tỷ giá 25.100,45 VND/USD:

- Nếu tính và làm tròn từng dòng: mỗi dòng là 25.100 VND, tổng 75.300 VND.
- Nếu cộng số chưa làm tròn: 3 × 25.100,45 = 75.301,35 VND, làm tròn tổng là 75.301 VND.
- Chênh lệch là 1 VND.

Đây là chênh lệch do cách làm tròn, không phải giao dịch thiếu 1 VND. Ngân hàng cần áp dụng nhất quán phương pháp được phê duyệt và có tài khoản/nhóm xử lý rounding difference nếu quy định kế toán yêu cầu.

## 10. Chênh lệch do phí ngân hàng và phí trung gian

Trong chuyển tiền, số tiền gốc, phí của ngân hàng gửi, phí ngân hàng trung gian và số tiền người nhận thực nhận có thể khác nhau.

### Phân biệt cách chịu phí

| Cách chịu phí | Ý nghĩa tổng quát | Điều cần đối chiếu |
|---|---|---|
| OUR | Người gửi chịu các khoản phí theo thỏa thuận/tuyến | Phí được thu từ người gửi; kiểm tra khoản phí trung gian nếu có |
| SHA | Người gửi chịu phí ngân hàng gửi, người nhận chịu phí của bên nhận/trung gian theo tuyến | Tiền người nhận có thể thấp hơn số tiền gốc |
| BEN | Người nhận chịu phí theo quy tắc sản phẩm/tuyến | Số tiền được chuyển/nhận có thể bị trừ phí |

Tên và cách áp dụng thực tế phải theo điều kiện thanh toán, tuyến và thỏa thuận ngân hàng. Không kết luận thiếu tiền chỉ từ chênh lệch số tiền ghi Có của người nhận nếu phí trung gian được phép khấu trừ.

### Ví dụ phí trung gian

Lệnh chuyển 10.000 USD, ngân hàng gửi thu phí 20 USD riêng; ngân hàng trung gian khấu trừ 15 USD theo điều kiện SHA:

- Tài khoản nguồn bị ghi Nợ 10.020 USD nếu phí gửi được thu riêng cùng lúc.
- Số tiền gốc gửi đi là 10.000 USD.
- Ngân hàng trung gian khấu trừ 15 USD.
- Người nhận có thể nhận 9.985 USD.

Đối soát phải thể hiện 20 USD là phí ngân hàng gửi và 15 USD là phí trung gian. Không ghi nhận 15 USD thành thiếu tiền gốc nếu có bằng chứng phí hợp lệ. Nếu lệnh ghi OUR mà người nhận vẫn bị khấu trừ phí, cần kiểm tra thỏa thuận, tuyến và trách nhiệm bù phí.

## 11. Đối soát theo số tiền gốc và số tiền quy đổi

Để tránh nhầm lẫn, mỗi giao dịch ngoại tệ cần đối chiếu hai lớp:

1. **Lớp đồng tiền gốc:** số tiền yêu cầu, số tiền được chấp nhận, số tiền gửi đi, số tiền settlement và số tiền trả lại.
2. **Lớp đồng tiền quy đổi:** số tiền ghi Nợ tài khoản nguồn, số tiền ghi Có tài khoản nhận, tỷ giá và giá trị kế toán.

| Chỉ tiêu | Đồng tiền | Giá trị ví dụ |
|---|---|---:|
| Số tiền gốc | USD | 10.000 |
| Tỷ giá khách hàng chốt | VND/USD | 25.100 |
| Ghi Nợ tài khoản VND cho gốc | VND | 251.000.000 |
| Phí ngân hàng gửi | USD | 20 |
| Tổng ghi Nợ quy đổi nếu thu phí USD cùng tỷ giá | VND | 251.502.000 |
| Số tiền gửi đi | USD | 10.000 |
| Phí trung gian bị trừ | USD | 15 |
| Số tiền người nhận thực nhận | USD | 9.985 |

Giả định phí 20 USD cũng quy đổi theo 25.100 VND/USD, tổng ghi Nợ VND là 251.502.000. Nếu phí thu bằng VND theo biểu phí khác, phải dùng số tiền phí thực tế trên chứng từ thay vì suy ra theo tỷ giá gốc.

Không gộp phí vào số tiền gốc khi đối chiếu lệnh thanh toán. Giữ các trường riêng giúp xác định được tiền gốc, phí và chênh lệch.

## 12. Chênh lệch ngày giá trị và tác động đến lãi

Ngày giá trị có thể làm thay đổi số ngày tính lãi, đặc biệt với tiền gửi, tiền vay, tài khoản ngoại tệ và số dư nostro.

### Ví dụ tiền gửi

Khách hàng có khoản tiền gửi 500 triệu VND, lãi suất 4,8%/năm. Số tiền được ghi sổ ngày D+1 nhưng theo hợp đồng và bằng chứng nhận tiền, value date đúng là D. Nếu hệ thống tính lãi từ D+1, khách hàng bị thiếu một ngày lãi:

\[
500.000.000\times4,8\%\times\frac{1}{365}
=65.753,42\text{ VND}
\]

Khoản chênh lệch lãi minh họa khoảng 65.753 VND trước làm tròn. Cần xác minh ngày tiền thực sự đủ điều kiện và quy tắc hợp đồng trước khi điều chỉnh.

### Ví dụ khoản vay

Khoản vay có dư nợ 1 tỷ VND, lãi suất 12%/năm. Nếu ngày giá trị thu nợ bị ghi muộn một ngày không đúng hợp đồng, lãi tính thêm có thể là:

\[
1.000.000.000\times12\%\times\frac{1}{365}
=328.767,12\text{ VND}
\]

Nếu khách hàng đã thanh toán đúng hạn theo điều khoản nhưng hệ thống dùng sai value date, cần điều chỉnh ngày giá trị và tính lại lãi/phí quá hạn liên quan. Không chỉ ghi một khoản hoàn tiền mà bỏ qua lịch sử tính lãi.

### Ảnh hưởng tới nostro

Số dư nostro có thể có entry date D+1 và value date D. Việc tính lãi số dư với ngân hàng đại lý có thể dựa vào value date. Đối soát cần giữ cả hai mốc để tính lãi và kiểm tra số dư.

## 13. Chênh lệch ngày settlement và ngày ghi sổ

Settlement và posting có thể không xảy ra cùng thời điểm.

### Trường hợp phổ biến

- Ngân hàng ghi Nợ khách hàng ngay khi chấp nhận lệnh, settlement với ngân hàng nhận vào phiên sau.
- Ngân hàng nhận tiền vào nostro ngày D nhưng sao kê được phát hành hoặc nhập ngày D+1.
- Clearing ghi nhận nghĩa vụ theo ngày D, GL posting được batch vào D+1.
- Giao dịch thẻ được cấp phép D, clearing D+1 hoặc D+2.

Đối soát phải xác định khoản tiền đang ở clearing, nostro hay tài khoản khách hàng. Không ghi Nợ/ghi Có lần hai chỉ vì settlement được xác nhận sau posting.

### Ví dụ chuyển liên ngân hàng

Lệnh chuyển 50 triệu được ghi Nợ khách hàng ngày D. Ngân hàng chuyển ghi nhận khoản phải thanh toán qua clearing. Ngân hàng nhận xác nhận tiền vào ngày D+1:

- Ngày D: số dư khách hàng giảm 50 triệu.
- Ngày D: tài khoản clearing/đối ứng ghi nhận nghĩa vụ.
- Ngày D+1: settlement hoàn tất.
- Ngày D+1: ngân hàng nhận ghi Có tài khoản người thụ hưởng.

Nếu các journal và tham chiếu khớp, đây là luồng xử lý qua ngày, không phải giao dịch thiếu ghi Có tại ngày D.

## 14. Đối soát nostro và tài khoản ngoại tệ

Nostro là tài khoản ngân hàng mình mở tại ngân hàng khác, thường dùng để thanh toán bằng ngoại tệ hoặc qua ngân hàng đại lý. Đối soát nostro cần so sánh sổ nội bộ với sao kê ngân hàng giữ tài khoản.

### Các trường cần đối chiếu

- Tài khoản nostro và ngân hàng đại lý.
- Đồng tiền tài khoản.
- Opening balance và closing balance.
- Entry date và value date.
- Debit/credit amount và currency.
- Bank reference, transaction reference và narrative.
- Phí, lãi và điều chỉnh của ngân hàng đại lý.
- Lệnh thanh toán nội bộ và mã settlement.
- Giao dịch đang chờ hoặc chưa được ghi nhận ở một bên.

### Cầu nối số dư nostro

\[
\text{Closing nostro}
=\text{Opening nostro}
+\text{Credits}
-\text{Debits}
\]

Số dư theo sổ nội bộ phải được đối chiếu với số dư sao kê sau khi xem xét timing items, phí, lãi và điều chỉnh được xác nhận.

### Ví dụ

Sổ nội bộ ghi:

- Opening nostro: 1.000.000 USD.
- Credit: 200.000 USD.
- Debit: 150.000 USD.
- Closing theo sổ: 1.050.000 USD.

Sao kê ngân hàng đại lý thể hiện closing 1.049.985 USD vì có khoản phí 15 USD. Nếu phí được xác nhận và có căn cứ, đối soát ghi nhận phí đại lý 15 USD; closing sau điều chỉnh là 1.049.985 USD. Không để chênh lệch 15 USD ở timing difference nếu phí đã được xác nhận.

## 15. Đối soát clearing, tài khoản chờ và suspense

Clearing account phản ánh khoản phải thu/phải trả trong quá trình thanh toán. Suspense account dùng cho khoản chưa xác định được bản chất hoặc chưa ghép được với giao dịch phù hợp, theo chính sách kế toán.

### Phân biệt

| Tài khoản/nhóm | Mục đích | Không nên dùng để |
|---|---|---|
| Clearing | Theo dõi nghĩa vụ thanh toán đang qua hệ thống clearing | Che giấu sai lệch không có mã tham chiếu |
| Nostro | Theo dõi tiền tại ngân hàng đại lý | Thay thế sổ chi tiết khách hàng |
| Suspense | Tạm giữ khoản chưa xác định được đối ứng/bản chất | Giữ mọi chênh lệch quá hạn mà không có người xử lý |
| Fee receivable/payable | Theo dõi phí phải thu/phải trả | Gộp phí vào gốc giao dịch |
| FX gain/loss | Theo dõi chênh lệch tỷ giá theo chính sách | Dùng để cân mọi chênh lệch không rõ nguyên nhân |

### Quy tắc sử dụng suspense

- Ghi rõ nguồn phát sinh, đồng tiền, số tiền và ngày.
- Gắn mã tham chiếu hoặc thông tin ghép nối đã có.
- Chỉ định chủ xử lý và thời hạn.
- Không bù trừ giữa các khách hàng hoặc các đồng tiền nếu không có căn cứ.
- Chuyển khỏi suspense khi đã xác định bản chất và có phê duyệt.
- Báo cáo tuổi nợ/tuổi khoản chờ và escalations.

Không tự tạo bút toán lãi/lỗ tỷ giá để làm cho hai số tổng khớp khi chưa xác định tỷ giá đúng. Chênh lệch cần được giải thích trước khi điều chỉnh.

## 16. Sai lệch do tỷ giá và đánh giá lại cuối kỳ

Chênh lệch tỷ giá giao dịch và chênh lệch đánh giá lại cuối kỳ là hai nghiệp vụ khác nhau.

- Chênh lệch tỷ giá giao dịch phát sinh khi tỷ giá thực hiện khác tỷ giá ghi nhận/giá trị quy đổi theo quy tắc giao dịch.
- Chênh lệch đánh giá lại phát sinh khi số dư ngoại tệ còn tồn tại được quy đổi theo tỷ giá kế toán tại ngày báo cáo.
- Chênh lệch thanh toán phát sinh khi số tiền thực tế thanh toán khác giá trị ghi nhận trước đó.

### Ví dụ đánh giá lại

Ngân hàng có khoản phải thu 100.000 USD:

- Tỷ giá ghi nhận ban đầu: 25.000 VND/USD, tương đương 2.500.000.000 VND.
- Tỷ giá đánh giá cuối kỳ: 25.100 VND/USD, tương đương 2.510.000.000 VND.
- Chênh lệch đánh giá lại: 10.000.000 VND.

Khoản gốc vẫn là 100.000 USD. Chênh lệch 10 triệu VND là chênh lệch quy đổi theo tỷ giá đánh giá lại, không phải tiền USD mới phát sinh. Bút toán cụ thể phụ thuộc bản chất tài sản/nợ phải trả và chính sách kế toán.

Không thay số tiền gốc ngoại tệ trên giao dịch chỉ vì giá trị quy đổi VND thay đổi cuối kỳ.

## 17. Giao dịch partial settlement, return và phí khấu trừ

Không phải mọi giao dịch đều settlement đủ một lần. Có thể phát sinh thanh toán một phần, return một phần hoặc phí bị trừ ở giữa tuyến.

### Partial settlement

Lệnh 100.000 USD được thanh toán thành hai đợt:

- Đợt 1: 60.000 USD.
- Đợt 2: 40.000 USD.

Tại đợt 1, đối soát ghi nhận 60.000 USD đã settlement và 40.000 USD còn chờ. Không đóng lệnh khi phần còn lại chưa có trạng thái cuối.

### Return một phần

Lệnh gốc 100.000 USD đã settlement đợt đầu 60.000 USD; ngân hàng nhận sau đó trả lại 20.000 USD trong số đã settlement:

- Ghi nhận 20.000 USD thực nhận lại theo tham chiếu return.
- Trong 60.000 USD đã settlement, số tiền còn được giữ sau return là 40.000 USD.
- 40.000 USD chưa settlement tiếp tục chờ xử lý; tổng số tiền gốc chưa có kết quả cuối là 40.000 USD.
- Không đảo toàn bộ 100.000 USD.

### Phí bị khấu trừ

Nếu lệnh 100.000 USD, ngân hàng đại lý trừ 15 USD phí, số tiền còn 99.985 USD. Cần xác định:

- Phí có được phép khấu trừ theo lựa chọn chịu phí không?
- Phí được trừ vào tiền gốc hay thu riêng?
- Bên nào chịu phí theo thỏa thuận?
- Có chứng từ ngân hàng đại lý không?
- Phí có cần ghi nhận thuế hoặc phân bổ riêng không?

Chỉ khi đã xác minh phí và quy tắc, ngân hàng mới phân loại 15 USD là chênh lệch phí hợp lệ thay vì thiếu settlement.

## 18. Bút toán minh họa cho chênh lệch ngày và đồng tiền

Bút toán thực tế phụ thuộc sơ đồ tài khoản và chính sách kế toán. Các ví dụ dưới đây minh họa nguyên tắc phải giữ được số tiền gốc, giá trị quy đổi, phí và ngày.

### 18.1. Ghi nhận lệnh chuyển USD từ tài khoản VND

Khách hàng chuyển 10.000 USD, tỷ giá bán 25.100 VND/USD. Số tiền gốc quy đổi 251 triệu VND. Giả sử phí được thu riêng và không đưa vào journal gốc:

| Journal | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-FX-001 | Tiền gửi thanh toán khách hàng | 251.000.000 |  |
| JRN-FX-001 | Tài khoản thanh toán/clearing ngoại tệ quy đổi |  | 251.000.000 |
| **Tổng** |  | **251.000.000** | **251.000.000** |

Thông tin phụ trợ của journal cần lưu 10.000 USD, tỷ giá 25.100, ngày giá trị, ngày ghi sổ và tham chiếu lệnh.

### 18.2. Phí ngân hàng gửi

Giả sử ngân hàng thu phí 20 USD quy đổi 502.000 VND:

| Journal | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-FEE-001 | Tiền gửi thanh toán khách hàng | 502.000 |  |
| JRN-FEE-001 | Thu phí dịch vụ |  | 502.000 |
| **Tổng** |  | **502.000** | **502.000** |

Nếu phí thu bằng USD hoặc được khấu trừ từ số tiền gửi đi, journal và số tiền quy đổi phải phản ánh đúng đồng tiền thực tế; không áp dụng ví dụ VND này máy móc.

### 18.3. Phí đại lý ghi nhận theo sao kê nostro

Ngân hàng đại lý trừ 15 USD, tỷ giá kế toán 25.100:

| Journal | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-NOSTRO-FEE-001 | Chi phí ngân hàng đại lý | 376.500 |  |
| JRN-NOSTRO-FEE-001 | Nostro USD quy đổi |  | 376.500 |
| **Tổng** |  | **376.500** | **376.500** |

Journal trên minh họa theo đồng tiền chức năng VND; chi tiết giao dịch phải giữ khoản phí gốc 15 USD và tham chiếu sao kê nostro. Phải có sao kê/điện báo phí và xác định bên chịu phí trước khi ghi nhận. Nếu phí được thu lại từ khách hàng theo hợp đồng, khoản phải thu/phí thu cần được ghi riêng.

### 18.4. Điều chỉnh value date

Nếu ngày giá trị bị nhập sai và ảnh hưởng lãi, ngân hàng phải:

- Xác định value date đúng theo hợp đồng và bằng chứng.
- Tính lại lãi theo số dư và số ngày có hiệu lực.
- Ghi bút toán điều chỉnh lãi/hoàn phí theo phê duyệt.
- Giữ nguyên dấu vết ngày cũ, ngày mới và lý do điều chỉnh.
- Đối soát lại sao kê và báo cáo có liên quan.

Không sửa trực tiếp lịch sử journal để xóa dấu vết. Điều chỉnh cần có bút toán và audit trail theo quy trình.

## 19. Phân biệt retry một lệnh và hai lệnh hợp lệ độc lập khi đối soát

Sai lệch ngày/đồng tiền có thể khiến cùng một lệnh xuất hiện trong nhiều file hoặc nhiều ngày. Cần phân biệt retry với giao dịch độc lập.

### Một lệnh bị gửi lại

Khách hàng tạo PAY-001 chuyển 10.000 USD. Lệnh được chấp nhận ngày D và ghi Nợ tài khoản nguồn; kênh bị timeout nên gửi lại cùng PAY-001 ngày D+1:

| Dấu vết | Lần đầu | Lần gửi lại |
|---|---|---|
| Mã lệnh nghiệp vụ | PAY-001 | PAY-001 |
| Khóa chống gửi trùng | IDEM-PAY-001 | IDEM-PAY-001 |
| Request ID | REQ-01 | REQ-02 |
| Số tiền gốc | 10.000 USD | 10.000 USD |
| Tài khoản nguồn/đích | ACC-A/ACC-B | ACC-A/ACC-B |
| Ngày nghiệp vụ gốc | D | Giữ nguyên D |
| Posting date | D | Không phát sinh lần hai |
| Settlement | D+1 | Không tạo settlement mới |
| Tác động tiền/hạn mức | Một lần | 0 bổ sung |

Đối soát D+1 phải nhận diện request mới là retry của PAY-001. Không ghi Nợ lần hai, không tiêu thụ hạn mức ngày D+1, không tạo một khoản nostro debit thứ hai và không mở exception thiếu tiền mới.

### Hai lệnh độc lập hợp lệ

Khách hàng tạo:

- PAY-101: chuyển 10.000 USD cho nhà cung cấp A.
- PAY-102: chuyển 10.000 USD cho nhà cung cấp B.

Hai lệnh có mã nghiệp vụ và chỉ thị riêng. Nếu được phê duyệt và đủ tiền/hạn mức:

| Chỉ tiêu | Sau PAY-101 | Sau PAY-102 |
|---|---:|---:|
| Tổng số tiền gốc được chuyển | 10.000 USD | 20.000 USD |
| Tổng ghi Nợ tài khoản | Một lần | Hai lần |
| Hạn mức đã sử dụng | 10.000 USD | 20.000 USD |
| Số settlement gốc | Một | Hai |

Hai lệnh độc lập phải được đối soát thành hai giao dịch. Không gộp vì cùng số tiền, cùng ngày hoặc cùng tài khoản nguồn.

### Hai lệnh độc lập cùng lúc

Tài khoản có số dư khả dụng 15.000 USD. Hai lệnh riêng 10.000 USD và 8.000 USD đến đồng thời:

- Lệnh nào giữ chỗ trước sẽ sử dụng số tiền tương ứng.
- Sau khi giữ chỗ 10.000 USD, chỉ còn 5.000 USD; lệnh 8.000 USD không được chấp nhận.
- Sau khi giữ chỗ 8.000 USD, chỉ còn 7.000 USD; lệnh 10.000 USD không được chấp nhận.
- Không được chấp nhận cả hai dựa trên số dư 15.000 USD ban đầu.

### Dấu hiệu ghép

- Mã lệnh và khóa chống gửi trùng.
- End-to-end reference, bank reference, UETR hoặc mã tham chiếu tương ứng với tuyến.
- Tài khoản nguồn/đích, số tiền và đồng tiền.
- Ngày tạo, accepted, posting, settlement và value date.
- Chỉ thị khách hàng/chứng từ.
- Lịch sử retry, return và partial settlement.

Request ID khác nhau không chứng minh hai lệnh độc lập. Hai giao dịch cùng số tiền cũng không chứng minh retry. Phải đối chiếu chỉ thị và tham chiếu thanh toán.

## 20. Quy trình xử lý một khoản chênh lệch

1. Nhận diện nguồn phát hiện chênh lệch: GL, sao kê khách hàng, nostro, clearing hay báo cáo settlement.
2. Xác định mã giao dịch gốc và các tham chiếu liên quan.
3. Ghép theo tài khoản, số tiền gốc, đồng tiền, đối tác và ngày.
4. So sánh received/accepted/business/posting/settlement/value date.
5. So sánh số tiền gốc trước khi so số tiền quy đổi.
6. Kiểm tra tỷ giá, hướng mua/bán, thời điểm chốt và nguồn quote.
7. Kiểm tra phí, thuế, phí trung gian và lựa chọn chịu phí.
8. Kiểm tra cách làm tròn và cách tổng hợp lô.
9. Xác định giao dịch đã settlement toàn bộ, một phần hay đang chờ.
10. Phân loại timing difference, FX difference, fee difference, rounding hoặc sai lệch thực.
11. Gán người xử lý, SLA và bằng chứng cần bổ sung.
12. Nếu cần điều chỉnh, lập đề xuất có số tiền, đồng tiền, ngày và tài khoản kế toán.
13. Phê duyệt theo thẩm quyền.
14. Ghi bút toán điều chỉnh và cập nhật trạng thái exception.
15. Đối soát lại nguồn liên quan và đóng khoản chênh lệch khi đủ bằng chứng.

Không điều chỉnh chỉ để hai con số tổng bằng nhau. Mỗi điều chỉnh phải giải thích được nguyên nhân và tác động đến khách hàng, tài khoản nostro, phí, lãi hoặc kết quả kinh doanh.

## 21. Quyền xử lý và phê duyệt điều chỉnh

Sai lệch có thể ảnh hưởng số dư khách hàng, thu nhập phí, lãi, vị thế ngoại tệ và số dư ngân hàng đại lý. Quyền điều chỉnh phải dựa trên mức tiền, loại sai lệch và phạm vi ảnh hưởng.

| Vai trò | Trách nhiệm |
|---|---|
| Chuyên viên đối soát | Phân loại, ghép giao dịch, thu thập bằng chứng và đề xuất |
| Kiểm soát viên | Kiểm tra nguồn, phép tính và tính hợp lý của phân loại |
| Quản lý vận hành | Phê duyệt xử lý trong hạn mức được giao |
| Kế toán trưởng/đơn vị kế toán | Xác nhận tài khoản và bút toán |
| Treasury/FX | Xác nhận tỷ giá, vị thế ngoại tệ và chênh lệch FX |
| Bộ phận thanh toán | Xác nhận trạng thái clearing/settlement/return |
| Quản lý rủi ro/tuân thủ | Tham gia khi có dấu hiệu gian lận, vi phạm hoặc báo cáo bắt buộc |

### Hồ sơ điều chỉnh

- Mã exception và mã giao dịch gốc.
- Nguồn dữ liệu trước/sau.
- Ngày nghiệp vụ, posting date, value date và settlement date.
- Đồng tiền gốc, đồng tiền hạch toán và tỷ giá.
- Số tiền chênh lệch và cách tính.
- Nguyên nhân và bằng chứng.
- Tài khoản Nợ/Có đề xuất.
- Ảnh hưởng lãi, phí, số dư khách hàng và nostro.
- Người lập, người kiểm soát, người duyệt.
- Thời điểm hiệu lực và trạng thái sau điều chỉnh.

Không cho người lập tự phê duyệt điều chỉnh nếu quy chế yêu cầu phân tách nhiệm vụ. Không dùng tài khoản suspense như nơi ghi nhận cuối cùng cho khoản chênh lệch đã xác định được bản chất.

## 22. Tài khoản chênh lệch và tuổi khoản chờ

Mỗi khoản chênh lệch chưa giải quyết cần được quản lý như một nghĩa vụ có chủ sở hữu.

Các trường tối thiểu:

- Exception ID.
- Transaction/reference ID.
- Tài khoản và pháp nhân liên quan.
- Đồng tiền và số tiền gốc.
- Số tiền quy đổi và tỷ giá.
- Ngày phát sinh, ngày giá trị và ngày phát hiện.
- Phân loại chênh lệch.
- Trạng thái: mới, đang điều tra, chờ đối tác, chờ phê duyệt, đã điều chỉnh, đã đóng.
- Người/đơn vị phụ trách.
- SLA và ngày phải xem xét lại.
- Bằng chứng và trao đổi liên quan.
- Bút toán điều chỉnh và người phê duyệt.

### Phân loại tuổi khoản

Ngân hàng có thể đặt các dải theo SLA của từng tuyến, ví dụ:

- Trong thời hạn xử lý bình thường.
- Quá một phiên/ngày kinh doanh.
- Quá hai ngày kinh doanh.
- Quá SLA đối tác.
- Quá hạn cần escalations.

Các mốc cụ thể phải theo tuyến và loại giao dịch. Không áp một số ngày chung cho chuyển nội bộ, chuyển nhanh, SWIFT, nostro và giao dịch thẻ.

## 23. Tải cao, độ trễ và tính đúng của đối soát

Cuối ngày hoặc sau kỳ nghỉ, ngân hàng có thể nhận lượng lớn sao kê, file clearing, thông điệp return và journal trễ. Đối soát cần xử lý được khối lượng cao mà vẫn giữ chính xác số tiền, đồng tiền và ngày.

### Độ trễ cần đo

- Thời gian nhận và nhập sao kê/clearing file.
- Thời gian ghép giao dịch tự động.
- Thời gian phát hiện unmatched item.
- Thời gian phân loại timing/FX/fee/rounding.
- Thời gian tạo exception và phân công.
- Thời gian xác nhận từ ngân hàng đại lý.
- Thời gian phê duyệt và ghi bút toán điều chỉnh.
- Thời gian hoàn tất đối soát cuối ngày và đầu ngày mới.

Ví dụ SLA nội bộ minh họa: file nostro đã nhận đầy đủ có thể được nạp và kiểm tra cấu trúc P95 trong 2 phút; ghép tự động P95 trong 5 phút; các khoản unmatched có mã exception và người phụ trách trong 10 phút sau khi hoàn tất phiên. Đây là ngưỡng thiết kế minh họa, cần điều chỉnh theo dung lượng file và thỏa thuận đối tác.

### Tính đúng khi tải cao

- Không ghép một dòng sao kê với hai giao dịch nội bộ.
- Không bỏ sót giao dịch chỉ vì entry date và value date khác nhau.
- Không so sánh số tiền khác đồng tiền mà chưa quy đổi theo quy tắc.
- Không gộp phí vào gốc khi đối chiếu số tiền thanh toán.
- Không tạo bút toán hai lần khi file sao kê được gửi lại.
- Không coi retry là lệnh mới.
- Không gộp hai lệnh độc lập cùng số tiền.
- Không đóng timing item khi chưa có bằng chứng nguồn còn lại.
- Không tự điều chỉnh FX/rounding để ép cân.
- Mọi khoản unmatched phải có mã, tuổi khoản, người phụ trách và SLA.

### Timeout hoặc file đối tác đến muộn

1. Giữ nguyên ngày và tham chiếu giao dịch gốc.
2. Kiểm tra file đã được nhập chưa và có bị gửi lại không.
3. Kiểm tra checksum/sequence hoặc mã file theo quy tắc đối tác nếu có.
4. Tra cứu journal, clearing và trạng thái settlement.
5. Xác định khoản chênh lệch có phải timing item trong SLA không.
6. Không tạo bút toán bù khi chưa biết file gốc đã được xử lý chưa.
7. Khi file đến, ghép với exception đang mở và cập nhật kết quả.
8. Đối soát lại số dư, phí, FX và ngày giá trị.

## 24. Đối soát cuối ngày và cầu nối số dư

Đối soát cuối ngày cần xác nhận số dư trên sổ nội bộ, tài khoản nostro/vostro, clearing và các khoản chờ.

### Cầu nối sổ cái

\[
\text{Số dư cuối kỳ}
=\text{Số dư đầu kỳ}
+\text{Tổng ghi Có}
-\text{Tổng ghi Nợ}
\]

### Cầu nối tài khoản nostro

\[
\text{Closing nostro}
=\text{Opening nostro}
+\text{Credits}
-\text{Debits}
\]

### Cầu nối giá trị ngoại tệ

Đối với một khoản ngoại tệ:

\[
\text{Giá trị quy đổi}
=\text{Số tiền gốc ngoại tệ}\times\text{Tỷ giá áp dụng}
\]

Giá trị quy đổi phải ghi kèm tỷ giá, nguồn, thời điểm và quy tắc làm tròn. Không thay số tiền gốc khi chỉ có biến động tỷ giá đánh giá lại.

### Các câu hỏi đối soát cuối ngày

- Số dư opening/closing theo GL và sao kê có khớp sau timing items không?
- Tất cả giao dịch có cùng mã tham chiếu và đồng tiền gốc không?
- Posting date, value date và settlement date có được lưu riêng không?
- Có lệnh accepted D nhưng posting/settlement D+1 được giải thích không?
- Tỷ giá và hướng mua/bán có khớp quote đã chốt không?
- Phí ngân hàng gửi/trung gian/nhận đã được phân loại đúng không?
- Chênh lệch rounding có nằm trong chính sách không?
- Có partial settlement/return chưa hoàn tất không?
- Có lệnh retry bị ghi nhận hai lần không?
- Hai lệnh độc lập có bị gộp hoặc bỏ sót không?
- Suspense/timing items có tuổi khoản, chủ xử lý và SLA không?
- Bút toán điều chỉnh có bằng chứng và phê duyệt không?

## 25. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| REC-009-01 | Lưu các mốc thời gian | Có created, received, accepted, business, posting, settlement và value date khi áp dụng |
| REC-009-02 | Phân biệt ngày nghiệp vụ/ngày ghi sổ/ngày giá trị | Mỗi mốc được dùng đúng mục đích |
| REC-009-03 | Giao dịch qua cut-off | Xác định đúng ngày theo mốc và lịch sản phẩm |
| REC-009-04 | Ngày nghỉ/ngân hàng đại lý | Áp dụng đúng lịch tuyến và đồng tiền |
| REC-009-05 | Đối soát đa nguồn | Ghép GL, sub-ledger, clearing, nostro/vostro và statement |
| REC-009-06 | Chênh lệch thời điểm | Giữ timing item có SLA, không điều chỉnh tiền ngay |
| REC-009-07 | Sai lệch thực | Tạo exception và điều tra nguyên nhân |
| REC-009-08 | Đồng tiền gốc | Giữ số tiền và đồng tiền gốc độc lập với số tiền quy đổi |
| REC-009-09 | Đồng tiền tài khoản | Đối chiếu đúng đồng tiền ghi Nợ/ghi Có |
| REC-009-10 | Đồng tiền settlement | Đối chiếu đúng đồng tiền thanh toán với đối tác |
| REC-009-11 | Tỷ giá giao dịch | Dùng đúng quote, hướng mua/bán, nguồn và thời điểm |
| REC-009-12 | Tỷ giá đánh giá lại | Tách khỏi tỷ giá đã chốt cho giao dịch |
| REC-009-13 | Làm tròn | Áp dụng đúng quy tắc theo dòng/tổng và ghi nhận phần dư |
| REC-009-14 | Phí ngân hàng | Tách phí gửi, trung gian, nhận và xác định bên chịu |
| REC-009-15 | Phí khấu trừ | Không kết luận thiếu gốc nếu phí hợp lệ có bằng chứng |
| REC-009-16 | Value date tiền gửi | Tính lãi theo ngày hiệu lực và hợp đồng |
| REC-009-17 | Value date khoản vay | Tính lại lãi/quá hạn nếu ngày thu nợ bị ghi sai |
| REC-009-18 | Settlement D+1 | Ghép với lệnh accepted D mà không ghi nhận trùng |
| REC-009-19 | Nostro statement | Đối chiếu opening, credits, debits và closing |
| REC-009-20 | Clearing account | Theo dõi nghĩa vụ thanh toán đang chờ |
| REC-009-21 | Suspense account | Có nguyên nhân, chủ xử lý, SLA và không dùng làm tài khoản cuối |
| REC-009-22 | FX gain/loss | Ghi theo bản chất giao dịch/đánh giá lại, không dùng để ép cân |
| REC-009-23 | Partial settlement | Chỉ ghi nhận phần đã thanh toán, phần còn lại tiếp tục chờ |
| REC-009-24 | Return một phần | Chỉ đảo/ghi nhận số tiền thực nhận |
| REC-009-25 | Retry cùng lệnh | Không tạo ghi Nợ, settlement, phí hoặc exception lần hai |
| REC-009-26 | Hai lệnh độc lập | Đối soát riêng từng lệnh, dù cùng số tiền/tài khoản/ngày |
| REC-009-27 | File sao kê gửi lại | Không nhập và ghi nhận dòng giao dịch hai lần |
| REC-009-28 | Tải cao | Không ghép trùng/bỏ sót; mọi unmatched item có SLA |
| REC-009-29 | Bút toán điều chỉnh | Có nguyên nhân, bằng chứng, tài khoản Nợ/Có và phê duyệt |
| REC-009-30 | Đóng đối soát | GL, statement, nostro, FX, phí và timing items được khớp hoặc theo dõi có chủ sở hữu |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — posting D+1, value date D**

- Lệnh 100 triệu được accepted ngày D, ghi sổ ngày D+1, value date D theo quy tắc sản phẩm.
- Kết quả đạt: không coi posting D+1 là sai; lãi và báo cáo dùng đúng mốc tương ứng.

**Tình huống 2 — sai value date làm thiếu lãi**

- Tiền gửi 500 triệu, lãi suất 4,8%/năm, value date đúng là D nhưng hệ thống tính từ D+1.
- Kết quả đạt: xác minh căn cứ và điều chỉnh lãi một ngày khoảng 65.753 VND trước làm tròn.

**Tình huống 3 — chênh lệch tỷ giá**

- 10.000 USD được chốt 25.100 VND/USD nhưng báo cáo đánh giá dùng 25.050.
- Kết quả đạt: ghi nhận chênh lệch quy đổi 500.000 VND; không kết luận thiếu 500.000 VND tiền gốc.

**Tình huống 4 — phí trung gian**

- Lệnh 10.000 USD, ngân hàng gửi thu 20 USD riêng, ngân hàng trung gian khấu trừ 15 USD theo SHA.
- Kết quả đạt: tách phí gửi 20 USD, phí trung gian 15 USD và tiền người nhận 9.985 USD.

**Tình huống 5 — nostro lệch phí**

- Sổ nội bộ tính closing 1.050.000 USD; sao kê đại lý là 1.049.985 USD do phí 15 USD có chứng từ.
- Kết quả đạt: phân loại phí đại lý và điều chỉnh đúng, không để timing item vô thời hạn.

**Tình huống 6 — retry và hai lệnh độc lập**

- PAY-001 10.000 USD được gửi lại ngày D+1 do timeout; PAY-101 và PAY-102 mỗi lệnh 10.000 USD có chỉ thị riêng.
- Kết quả đạt: PAY-001 chỉ có một hiệu ứng tài chính; PAY-101 và PAY-102 được đối soát thành hai giao dịch.

**Tình huống 7 — partial settlement và return**

- Lệnh 100.000 USD settlement 60.000 USD, sau đó return 20.000 USD.
- Kết quả đạt: ghi nhận 60.000 USD đã settlement, 20.000 USD đã return theo tham chiếu, 40.000 USD còn lại tiếp tục theo dõi; không đóng lệnh khi chưa rõ phần còn lại.

## 26. Checklist rà soát sai lệch ngày và đồng tiền

Trước khi đóng một khoản chênh lệch, xác nhận:

1. Mã giao dịch gốc và tham chiếu ngân hàng là gì?
2. Có request retry hoặc file sao kê gửi lại không?
3. Chủ tài khoản, tài khoản đối tác và ngân hàng liên quan là ai?
4. Ngày tạo, received, accepted và business date là ngày nào?
5. Posting date, settlement date và statement date có khác nhau không?
6. Value date nào được quy định trong hợp đồng/tuyến?
7. Lệnh có qua cut-off hoặc ngày nghỉ không?
8. Múi giờ nào được dùng để xác định ngày?
9. Đồng tiền giao dịch, tài khoản, settlement và báo cáo là gì?
10. Số tiền gốc có khớp giữa các nguồn không?
11. Tỷ giá nào được chốt, hướng mua/bán và thời điểm là gì?
12. Có dùng tỷ giá đánh giá lại để so với tỷ giá giao dịch không?
13. Quy tắc làm tròn theo dòng hay tổng lô?
14. Có phí gửi, phí trung gian, phí nhận hoặc thuế không?
15. Phí do bên nào chịu và có bằng chứng không?
16. Giao dịch đã settlement toàn bộ hay một phần?
17. Có return/recall và tiền thực nhận chưa?
18. Chênh lệch là timing, FX, rounding, fee hay sai lệch thực?
19. Nếu dùng suspense, đã có chủ xử lý và SLA chưa?
20. Có cần điều chỉnh value date và tính lại lãi/phí không?
21. Bút toán điều chỉnh đã cân Nợ/Có và được phê duyệt chưa?
22. Sổ cái, sao kê khách hàng, clearing và nostro đã khớp chưa?
23. Hai lệnh độc lập có bị gộp thành một không?
24. Một lệnh retry có bị ghi nhận hai lần không?
25. Tất cả timing items còn lại có ngày xem xét lại và người chịu trách nhiệm không?

Sai lệch ngày xử lý, ngày giá trị và đồng tiền được đối soát đúng khi ngân hàng **ghép đúng giao dịch gốc, so sánh đúng đồng tiền và số tiền gốc, hiểu đúng từng mốc ngày, giải thích được tỷ giá/phí/làm tròn, và chỉ điều chỉnh khi có bằng chứng cùng phê duyệt**. Timing difference phải được theo dõi đến khi nguồn còn lại xuất hiện; sai lệch thực phải có bút toán điều chỉnh và audit trail. Retry cùng lệnh chỉ có một hiệu ứng tài chính, còn hai lệnh độc lập phải được đối soát riêng.
