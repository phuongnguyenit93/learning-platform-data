# Số tiền gốc, số tiền quy đổi và quy tắc làm tròn

Trong giao dịch ngoại tệ, số tiền khách hàng nhập trên lệnh, số tiền sau quy đổi, số tiền bị ghi Nợ tài khoản nguồn và số tiền người hưởng thực nhận có thể khác nhau. Sự khác biệt có thể đến từ chiều tỷ giá, tỷ giá mua/bán của ngân hàng, thời điểm khóa tỷ giá, phí thu riêng hoặc khấu trừ, quy tắc làm tròn và phí của ngân hàng trung gian/ngân hàng nhận.

Ngân hàng phải xác định rõ **số tiền gốc và đồng tiền gốc**, **chiều và giá trị tỷ giá**, **số tiền quy đổi trước làm tròn**, **số tiền quy đổi được ghi sổ**, **phí và khoản khấu trừ**, **tổng tiền ghi Nợ** và **số tiền ròng ghi Có**. Không thể kiểm tra một giao dịch ngoại tệ chỉ bằng cách nhìn hai con số tiền mà không biết đơn vị tiền, chiều tỷ giá, thời điểm áp dụng và quy tắc làm tròn.

Bài này tập trung vào cách xác định số tiền gốc, số tiền quy đổi và cách làm tròn trong nghiệp vụ ngân hàng. Các ví dụ dùng tỷ giá minh họa; tỷ giá thực tế, số chữ số thập phân, thời điểm hiệu lực và cách làm tròn phải theo sản phẩm, hợp đồng, quy định và chính sách kế toán áp dụng.

## 1. Phân biệt các số tiền trong giao dịch ngoại tệ

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Số tiền gốc (principal/original amount) | Số tiền được chỉ định trong lệnh, kèm đồng tiền gốc | 1.234,56 USD |
| Đồng tiền nguồn | Đồng tiền của tài khoản bị ghi Nợ hoặc số tiền khách hàng đưa vào đổi | USD |
| Đồng tiền đích | Đồng tiền cần chuyển/ghi Có cho người hưởng hoặc tài khoản nhận | VND |
| Tỷ giá giao dịch | Giá dùng để đổi một đồng tiền sang đồng tiền khác, có chiều xác định | 25.432,75 VND cho 1 USD |
| Số tiền quy đổi chưa làm tròn | Kết quả phép tính theo tỷ giá với độ chính xác trung gian | 31.398.255,84 VND |
| Số tiền quy đổi ghi sổ | Số tiền được ghi nhận theo đơn vị nhỏ nhất và quy tắc làm tròn của đồng tiền đích | 31.398.256 VND nếu làm tròn đến đồng gần nhất |
| Phí chuyển đổi/phí dịch vụ | Khoản thu riêng theo biểu phí hoặc hợp đồng | 5 USD hoặc 100.000 VND |
| Tổng tiền ghi Nợ | Tổng tiền thực tế trừ khỏi tài khoản nguồn, gồm gốc và các khoản thu riêng được phép | 1.239,56 USD nếu phí 5 USD thu riêng |
| Số tiền ròng ghi Có | Số tiền cuối cùng vào tài khoản người hưởng sau các khoản khấu trừ hợp lệ | Có thể thấp hơn số tiền quy đổi nếu có phí nhận/trung gian |

Một giao dịch có thể có nhiều đồng tiền: đồng tiền tài khoản nguồn, đồng tiền lệnh, đồng tiền quyết toán giữa các ngân hàng và đồng tiền tài khoản người hưởng. Hồ sơ phải lưu từng số tiền kèm mã tiền tệ, không lưu một giá trị số mà thiếu đơn vị.

### 1.1. Số tiền gốc không nhất thiết là số tiền người hưởng nhận

Khách hàng có thể nhập số tiền gốc là 1.000 USD và yêu cầu chuyển sang VND. Nếu tỷ giá là 25.000 VND/USD, số tiền quy đổi là 25.000.000 VND trước phí. Nếu ngân hàng nhận thu phí 20.000 VND từ tiền đến, người hưởng có thể chỉ được ghi Có 24.980.000 VND.

Ngược lại, khách hàng có thể yêu cầu người hưởng nhận đúng 25.000.000 VND. Khi đó ngân hàng phải tính số tiền nguồn cần thu theo tỷ giá và cách thu phí đã chọn. Hai chỉ thị này khác nhau và cần được thể hiện rõ trên màn hình xác nhận.

### 1.2. Số tiền quy đổi khác tổng tiền ghi Nợ

Nếu tài khoản nguồn là USD, lệnh chuyển USD sang VND và ngân hàng thu phí riêng 5 USD, số tiền gốc dùng để quy đổi vẫn là số tiền lệnh; tổng tiền ghi Nợ tài khoản nguồn bằng tiền gốc cộng phí USD. Không cộng phí USD vào số tiền gốc rồi nhân tỷ giá nếu hợp đồng quy định phí thu riêng.

Nếu phí được thu bằng VND, phải xác định phí được tính sau quy đổi hay quy đổi từ đồng tiền khác, tỷ giá nào dùng cho phí và làm tròn riêng ra sao. Không gộp phí vào số tiền quy đổi mà không thể hiện thành phần.

## 2. Cách đọc chiều tỷ giá

Tỷ giá luôn phải đi cùng quy ước đồng tiền đứng trước/đứng sau và đơn vị của giá. Cùng một con số có thể tạo ra kết quả hoàn toàn khác nếu đọc ngược chiều.

### 2.1. Đồng tiền yết giá và đồng tiền định giá

Giả sử tỷ giá được viết:

\[
USD/VND = 25.000
\]

Trong ví dụ này, cách hiểu là **1 USD đổi được 25.000 VND**. USD là đồng tiền cơ sở, VND là đồng tiền định giá. Nếu đổi 100 USD sang VND:

\[
100\ USD \times 25.000\ \frac{VND}{USD} = 2.500.000\ VND
\]

Đơn vị USD triệt tiêu, kết quả còn VND. Đây là cách kiểm tra nhanh để tránh nhân/chia ngược chiều.

Nếu tỷ giá được yết theo chiều ngược lại, ví dụ `VND/USD = 0,00004 USD cho 1 VND`, phép tính phải theo đơn vị của báo giá đó. Không chỉ nhìn tên cặp tiền để tự suy ra phép nhân hay phép chia nếu hệ thống sử dụng quy ước hiển thị khác.

### 2.2. Công thức nhân và chia

Nếu tỷ giá `R` được định nghĩa là số đơn vị tiền B cho một đơn vị tiền A:

\[
R = \frac{B}{A}, \qquad Amount_B = Amount_A \times R
\]

Nếu tỷ giá được định nghĩa là số đơn vị tiền A cho một đơn vị tiền B:

\[
R = \frac{A}{B}, \qquad Amount_B = \frac{Amount_A}{R}
\]

Trên chứng từ và giao diện, nên ghi rõ dạng `1 USD = 25.000 VND` hoặc `25.000 VND/USD` thay vì chỉ hiển thị `25.000`. Nếu tỷ giá hiển thị rút gọn, người dùng vẫn cần xem được chiều tỷ giá và đồng tiền áp dụng.

### 2.3. Tỷ giá mua và tỷ giá bán của ngân hàng

Ngân hàng thường có giá mua (bid) và giá bán (ask/offer). Hai mức giá phản ánh chiều giao dịch từ góc nhìn của ngân hàng:

| Tình huống từ góc nhìn khách hàng | Hoạt động của ngân hàng | Mức tỷ giá thường áp dụng |
|---|---|---|
| Khách hàng bán ngoại tệ cho ngân hàng, nhận nội tệ | Ngân hàng mua ngoại tệ | Giá mua (bid) của ngân hàng đối với ngoại tệ đó |
| Khách hàng dùng nội tệ mua ngoại tệ | Ngân hàng bán ngoại tệ | Giá bán (ask) của ngân hàng đối với ngoại tệ đó |
| Khách hàng bán ngoại tệ A để nhận ngoại tệ B | Ngân hàng mua A và cung cấp B | Xác định theo cặp tiền, chiều yết giá và cơ chế quy đổi chéo của ngân hàng |

Ví dụ ngân hàng niêm yết USD/VND mua 24.950 và bán 25.050. Nếu khách hàng bán USD cho ngân hàng, số VND nhận được thường tính theo giá mua 24.950 VND/USD. Nếu khách hàng mua USD bằng VND, số VND phải trả thường tính theo giá bán 25.050 VND/USD.

Không áp dụng một tỷ giá duy nhất cho cả hai chiều nếu biểu phí/niêm yết có bid và ask. Hồ sơ phải lưu loại tỷ giá, chiều giao dịch, nguồn giá, thời điểm và phiên bản bảng giá.

### 2.4. Tỷ giá khách hàng và tỷ giá tham chiếu

Tỷ giá tham chiếu, tỷ giá thị trường hoặc tỷ giá kế toán có thể khác tỷ giá ngân hàng thực sự áp dụng cho khách hàng. Tỷ giá giao dịch có thể bao gồm biên độ, điều chỉnh theo sản phẩm, phân khúc, kênh hoặc thỏa thuận riêng.

Khi giải thích chênh lệch, phải xác định khách hàng đã được báo tỷ giá nào, thời điểm nào, tỷ giá đó có được khóa hay không và tỷ giá thực tế nào được dùng khi ghi sổ. Không dùng tỷ giá tham chiếu sau giao dịch để thay thế tỷ giá đã xác nhận.

## 3. Xác định số tiền gốc và số tiền đích theo chỉ thị khách hàng

Trước khi tính, ngân hàng phải biết khách hàng đang chỉ định số tiền ở đồng tiền nào và muốn kiểm soát số tiền nào.

| Loại chỉ thị | Số tiền khách hàng nhập | Số tiền cần xác định | Tác động |
|---|---|---|---|
| Chuyển số tiền gốc cố định | Số tiền ở đồng tiền nguồn | Số tiền đích theo tỷ giá | Tổng tiền nguồn thường là gốc cộng phí thu riêng |
| Người hưởng cần nhận đủ số tiền đích | Số tiền ở đồng tiền đích | Số tiền nguồn cần thu để tạo đủ số tiền đích và xử lý phí | Cần tính ngược tỷ giá; phí có thể làm tăng tiền ghi Nợ |
| Đổi tiền giữa hai tài khoản cùng khách hàng | Số tiền trừ từ tài khoản nguồn hoặc số tiền muốn nhận ở tài khoản đích | Số tiền tương ứng ở tài khoản còn lại | Phải xác định tài khoản nào là số tiền cố định |
| Nhận kiều hối/tiền đến | Số tiền/đồng tiền quyết toán nhận được | Số tiền ghi Có tài khoản người hưởng | Phụ thuộc phí nhận, tỷ giá nhận và đồng tiền tài khoản |
| Thanh toán thẻ ngoại tệ | Số tiền giao dịch theo đồng tiền người bán/mạng thẻ | Số tiền quy đổi về đồng tiền tài khoản/thẻ | Có thể có tỷ giá mạng thẻ, tỷ giá ngân hàng và phí chuyển đổi |

### 3.1. Khách hàng cố định số tiền gốc

Khách hàng yêu cầu chuyển 1.234,56 USD và nhận VND. Với tỷ giá 25.432,75 VND/USD:

\[
1.234,56 \times 25.432,75 = 31.398.255,84\ VND
\]

Nếu đồng tiền đích được ghi sổ đến đơn vị VND và quy tắc là làm tròn đến đồng gần nhất, số tiền ghi Có trước phí là 31.398.256 VND. Số tiền gốc vẫn là 1.234,56 USD; số tiền ghi Có là kết quả quy đổi đã làm tròn.

### 3.2. Khách hàng cố định số tiền người hưởng cần nhận

Khách hàng muốn người hưởng nhận đúng 25.000.000 VND. Nếu tỷ giá là 25.000 VND/USD và không có phí bị khấu trừ từ tiền đích:

\[
Amount_{USD} = \frac{25.000.000\ VND}{25.000\ VND/USD} = 1.000\ USD
\]

Nếu người hưởng còn bị khấu trừ phí 20.000 VND từ tiền đến, để người hưởng nhận ròng 25.000.000 VND thì số tiền đích trước phí phải là 25.020.000 VND. Số USD nguồn cần chuyển phải được tính lại theo tỷ giá và quy tắc làm tròn của đồng tiền nguồn. Nếu phí trung gian chưa xác định, ngân hàng không được cam kết số tiền ròng chính xác trừ khi có cơ chế bảo đảm.

### 3.3. Xác định tổng tiền ghi Nợ

Nếu số tiền gốc là `P_s` trong đồng tiền nguồn và phí thu riêng cùng đồng tiền là `F_s`, tổng ghi Nợ có thể là:

\[
Debit_s = P_s + F_s + Tax_s + Other_s
\]

Chỉ cộng các khoản thực sự thu từ tài khoản nguồn. Nếu phí thu bằng đồng tiền đích hoặc bị khấu trừ từ tiền chuyển, phải tính riêng theo đồng tiền đó. Không cộng trực tiếp các số tiền khác đồng tiền.

### 3.4. Thay đổi số tiền sau khi báo giá

Nếu khách hàng thay đổi số tiền gốc, đồng tiền nguồn/đích hoặc bên chịu phí, ngân hàng phải tính lại số tiền quy đổi và tổng ghi Nợ. Nếu tỷ giá đang được khóa, cần xác định báo giá có còn hiệu lực cho số tiền mới hay không. Nếu vượt ngưỡng giá trị hoặc biên độ cho phép, có thể phải lấy báo giá mới và yêu cầu khách hàng xác nhận lại.

## 4. Độ chính xác của tỷ giá và số tiền

Tỷ giá có thể có nhiều chữ số thập phân hơn số tiền được phép ghi sổ. Không được làm tròn tỷ giá quá sớm khiến kết quả quy đổi sai đáng kể, đặc biệt với số tiền lớn hoặc giao dịch qua nhiều đồng tiền.

### 4.1. Độ chính xác tỷ giá

Hồ sơ báo giá cần lưu:

- Giá trị tỷ giá đầy đủ được dùng trong phép tính, không chỉ giá hiển thị rút gọn.
- Cặp tiền và chiều yết giá.
- Loại giá: mua, bán, giá khách hàng, giá nội bộ hoặc giá theo thỏa thuận.
- Nguồn giá và thời điểm lấy giá.
- Thời điểm bắt đầu/kết thúc hiệu lực hoặc thời gian giữ báo giá.
- Quy tắc làm tròn tỷ giá khi hiển thị và độ chính xác dùng khi tính.
- Mã báo giá hoặc phiên bản bảng giá liên kết với lệnh.

Ví dụ tỷ giá tính nội bộ có thể là 25.432,7568 VND/USD trong khi màn hình hiển thị 25.432,76. Nếu phép tính dùng giá đã làm tròn trên màn hình thay vì giá giao dịch đầy đủ, số tiền quy đổi có thể khác. Chứng từ cần thể hiện tỷ giá áp dụng theo độ chính xác đã thỏa thuận; có thể hiển thị ít chữ số hơn nhưng phải lưu được giá tính thực tế.

### 4.2. Độ chính xác đồng tiền

Không phải đồng tiền nào cũng có hai chữ số thập phân. Một số đồng tiền có đơn vị nhỏ nhất bằng 1/100, một số có 1/10 hoặc 1/1. Ngân hàng cần dựa trên danh mục tiền tệ và quy tắc sản phẩm để xác định số chữ số thập phân hợp lệ. Với VND, giao dịch thanh toán thường ghi nhận đến đồng; không tự giả định mọi đồng tiền đều có 2 số lẻ.

Độ chính xác số tiền, độ chính xác tỷ giá và độ chính xác trung gian là ba cấu hình khác nhau. Không dùng số chữ số hiển thị của tỷ giá làm số chữ số thập phân hợp lệ của số tiền.

### 4.3. Tính toán với độ chính xác trung gian

Ngân hàng nên giữ đủ độ chính xác trong các bước tính trung gian và chỉ làm tròn tại mốc nghiệp vụ đã quy định, chẳng hạn khi xác định số tiền thanh toán cuối cùng bằng đồng tiền đích. Nếu phải làm tròn ở từng chặng vì mỗi chặng có quyết toán riêng, lưu kết quả từng chặng và quy tắc đã áp dụng.

Không dùng kiểu số dấu phẩy động nhị phân để làm phép tính tiền có thể ảnh hưởng đến số tiền ghi sổ. Dùng kiểu số thập phân có độ chính xác được kiểm soát hoặc biểu diễn số tiền bằng đơn vị nhỏ nhất; kết quả phải tái lập được từ số tiền gốc, tỷ giá và quy tắc làm tròn.

## 5. Các quy tắc làm tròn

Làm tròn phải được quy định theo đồng tiền, loại giao dịch, kênh, mục đích hiển thị hay ghi sổ và thỏa thuận với khách hàng. Ngân hàng không được tùy tiện chọn cách làm tròn theo kết quả thuận lợi cho một bên.

### 5.1. Làm tròn đến đơn vị nhỏ nhất của đồng tiền

Nếu đồng tiền đích có hai chữ số thập phân, số tiền thường được làm tròn đến 0,01 đơn vị; nếu đồng tiền chỉ ghi nhận đến đơn vị nguyên, làm tròn đến 1 đơn vị. Độ chính xác thực tế phải theo quy tắc tiền tệ và sản phẩm.

Ví dụ 1.234,56 USD × 25.432,75 VND/USD = 31.398.255,84 VND. Nếu quy tắc làm tròn đến đồng gần nhất, kết quả là 31.398.256 VND. Phần 0,16 VND không được chuyển thành một khoản phí tùy ý; đó là phần chênh do quy tắc làm tròn.

### 5.2. Half-up (nửa lên)

Với quy tắc half-up, nếu chữ số đầu tiên bị loại bằng 5 hoặc lớn hơn, làm tròn tăng một đơn vị ở chữ số cuối được giữ. Ví dụ 5,005 làm tròn đến hai chữ số thập phân thành 5,01.

### 5.3. Half-even (nửa về số chẵn)

Với quy tắc half-even, trường hợp đúng giữa hai giá trị được làm tròn về giá trị có chữ số cuối cùng được giữ là số chẵn. Ví dụ 5,005 làm tròn đến hai chữ số thập phân thành 5,00 vì chữ số hàng phần trăm đang là 0 (chẵn); 5,015 làm tròn thành 5,02 vì chữ số hàng phần trăm đang là 1 (lẻ).

Half-even có thể giảm xu hướng làm tròn tăng trong tập giao dịch lớn, nhưng chỉ được sử dụng khi chính sách/chuẩn kế toán và hợp đồng cho phép. Nếu sản phẩm quy định half-up thì không tự đổi sang half-even.

### 5.4. Cắt bỏ (truncate) và làm tròn xuống

Cắt bỏ loại các chữ số vượt độ chính xác mà không xét phần bị loại; làm tròn xuống chọn giá trị thấp hơn theo hướng xác định. Hai cách này không đồng nghĩa với làm tròn gần nhất. Với số âm, phải xác định rõ hướng về 0 hay về âm vô hạn nếu quy tắc có áp dụng.

Không sử dụng cắt bỏ cho số tiền thanh toán nếu hợp đồng/chính sách yêu cầu làm tròn gần nhất. Nếu một sản phẩm dùng cắt bỏ để xác định số tiền quy đổi hoặc phí, cần công bố và kiểm thử riêng.

### 5.5. Làm tròn tiền mặt và tiền ghi tài khoản

Tiền mặt có thể có quy tắc làm tròn theo mệnh giá thực tế khi chi trả. Giao dịch chuyển khoản hoặc ghi sổ điện tử thường tuân theo đơn vị nhỏ nhất được phép của đồng tiền và không tự áp dụng quy tắc làm tròn tiền mặt. Phải tách số tiền trên sổ tài khoản với số tiền giao thực tế tại quầy nếu có chênh lệch do mệnh giá.

### 5.6. Làm tròn tỷ giá hiển thị và số tiền tính toán

Tỷ giá hiển thị có thể được rút gọn để dễ đọc, nhưng phép tính phải dùng tỷ giá giao dịch đầy đủ theo chính sách. Nếu khách hàng xác nhận tỷ giá hiển thị là tỷ giá cam kết, ngân hàng phải bảo đảm số tiền tính ra phù hợp với cách báo giá đó. Không hiển thị một tỷ giá nhưng âm thầm tính bằng giá khác mà không có cơ chế giải thích/điều khoản.

## 6. Thời điểm làm tròn và quy tắc tính phí

Thời điểm làm tròn ảnh hưởng đến kết quả. Làm tròn từng giao dịch, từng dòng, từng chặng hoặc sau khi cộng tổng có thể tạo ra chênh lệch. Ngân hàng phải xác định rõ đơn vị tính và mốc làm tròn.

### 6.1. Làm tròn từng giao dịch hay tổng lô

Giả sử ba khoản độc lập, mỗi khoản sau quy đổi có giá trị 1,005 đơn vị tiền đích và đồng tiền đích ghi nhận đến hai chữ số. Nếu làm tròn half-up từng giao dịch, mỗi khoản là 1,01, tổng là 3,03. Nếu cộng trước rồi làm tròn, 3 × 1,005 = 3,015 và làm tròn đến hai chữ số là 3,02.

Chênh lệch 0,01 xuất hiện vì hai cách làm tròn khác nhau. Nếu hợp đồng tính/ghi nhận theo từng giao dịch, làm tròn từng giao dịch; nếu nghĩa vụ chỉ được xác định trên tổng lô, áp dụng quy tắc tổng lô. Không thay đổi cách tính giữa bảng kê, bút toán và báo cáo.

### 6.2. Phí tính theo tỷ lệ

Phí phần trăm cần xác định cơ sở tính và đồng tiền thu. Ví dụ phí 0,5% trên số tiền quy đổi 31.398.256 VND là 156.991,28 VND. Nếu phí được ghi nhận đến đồng gần nhất theo half-up, phí là 156.991 VND. Nếu phí tối thiểu/tối đa áp dụng, phải kiểm tra ngưỡng sau khi xác định cơ sở tính theo hợp đồng.

Không làm tròn tỷ lệ phí trước khi nhân nếu chính sách quy định tỷ lệ đầy đủ. Không tính phí trên số tiền sau phí nếu hợp đồng quy định tính trên số tiền gốc. Phí và thuế cần được làm tròn theo quy tắc riêng nếu có.

### 6.3. Phí thu bằng đồng tiền khác

Nếu giao dịch quy đổi USD sang VND nhưng phí thu bằng USD, cần tính phí USD theo biểu phí USD và cộng vào tổng ghi Nợ USD. Nếu phí thu bằng VND, tính phí theo cơ sở và quy tắc VND. Nếu phí tính bằng một đồng tiền thứ ba, phải có tỷ giá riêng và thời điểm áp dụng; không lấy tỷ giá của tiền gốc/đích một cách mặc định.

### 6.4. Phí trung gian và phí ngân hàng nhận

Phí trung gian có thể bị khấu trừ ở chặng sau khi ngân hàng gửi đã tính số tiền quy đổi. Ngân hàng phải phân biệt số tiền ngân hàng gửi phát đi, số tiền ngân hàng trung gian chuyển tiếp và số tiền ngân hàng nhận ghi Có. Không coi phần chênh lệch là lỗi làm tròn nếu có chứng từ phí; cũng không ghi nhận phí đối tác là thu nhập của ngân hàng gửi.

### 6.5. Không làm tròn lặp lại

Nếu số tiền quy đổi đã được làm tròn và lưu vào hồ sơ giao dịch, các bước tiếp theo phải dùng giá trị đã chốt theo đúng mốc. Không tính lại từ tỷ giá hiển thị rút gọn rồi làm tròn lần nữa, gây lệch một hoặc nhiều đơn vị tiền nhỏ nhất. Nếu có thay đổi tỷ giá hợp lệ trước khi khách hàng xác nhận, phải tạo báo giá/phiên bản mới thay vì ghi đè giá trị cũ.

## 7. Quy đổi chéo qua đồng tiền trung gian

Khi không có tỷ giá trực tiếp giữa đồng tiền nguồn A và đồng tiền đích C, ngân hàng có thể dùng đồng tiền trung gian B. Hồ sơ cần lưu cả hai tỷ giá, thứ tự quy đổi, độ chính xác trung gian và thời điểm của từng tỷ giá.

Ví dụ quy đổi EUR sang VND qua USD:

\[
EUR \rightarrow USD \rightarrow VND
\]

Nếu:

- 1 EUR = 1,08 USD;
- 1 USD = 25.000 VND;
- Số tiền gốc là 100 EUR;

thì kết quả trung gian là 108 USD và kết quả trước làm tròn là 2.700.000 VND. Nếu tỷ giá EUR/USD hoặc USD/VND có nhiều chữ số thập phân, phải dùng giá trị đầy đủ theo báo giá của từng chặng.

### 7.1. Làm tròn ở từng chặng

Nếu đồng tiền trung gian được quyết toán thực tế giữa hai ngân hàng, số tiền ở chặng đó có thể phải làm tròn theo đơn vị tiền tệ của B trước khi chuyển sang chặng tiếp theo. Nếu B chỉ là đơn vị tính toán nội bộ, có thể giữ độ chính xác cao hơn và chỉ làm tròn tại đồng tiền đích theo chính sách.

Không tự động làm tròn sau mỗi phép nhân nếu giao dịch không có quyết toán ở chặng trung gian. Ngược lại, không giữ nhiều chữ số vượt quy tắc khi chặng trung gian đã thực sự chuyển/ghi sổ số tiền đến đơn vị nhỏ nhất.

### 7.2. Lưu dấu vết quy đổi chéo

Hồ sơ cần lưu số tiền đầu vào, tỷ giá và chiều từng chặng, số tiền trung gian trước/sau làm tròn, số tiền cuối, phí từng chặng và số tiền quyết toán. Khi có chênh lệch, ngân hàng phải xác định nó phát sinh ở tỷ giá nào, thời điểm nào hay do phí/rounding; không gộp thành một tỷ giá tổng nếu cần tra soát từng chặng.

## 8. Tỷ giá khóa, thời điểm áp dụng và ngày giá trị

Tỷ giá có thể thay đổi theo thị trường. Ngân hàng phải xác định khi nào tỷ giá được báo, khi nào khách hàng chấp thuận, khi nào tỷ giá được khóa và thời điểm nào dùng để ghi sổ.

| Mốc | Ý nghĩa nghiệp vụ |
|---|---|
| Thời điểm lấy giá | Thời điểm hệ thống lấy giá từ nguồn/bảng giá |
| Thời điểm báo giá | Thời điểm khách hàng được xem tỷ giá và số tiền ước tính/chốt |
| Thời điểm khách hàng xác nhận | Thời điểm khách hàng chấp thuận số tiền và điều kiện giao dịch |
| Thời hạn hiệu lực báo giá | Khoảng thời gian khách hàng có thể chấp thuận mức giá đó |
| Thời điểm khóa tỷ giá | Mốc ngân hàng cam kết áp dụng tỷ giá cho lệnh theo điều khoản |
| Thời điểm ghi Nợ/ghi Có | Mốc hạch toán vào tài khoản nguồn/đích |
| Ngày giá trị (value date) | Ngày có hiệu lực thanh toán/lãi theo quy tắc sản phẩm và thị trường |

### 8.1. Báo giá hết hạn trước khi khách hàng xác nhận

Nếu báo giá hết hạn, ngân hàng phải lấy báo giá mới và hiển thị lại số tiền quy đổi/tổng tiền ghi Nợ. Không dùng mức giá cũ như thể đã được khóa. Nếu khách hàng không đồng ý, lệnh không được tiếp tục theo mức giá mới.

### 8.2. Tỷ giá đã khóa nhưng xử lý bị chậm

Nếu tỷ giá đã được khóa hợp lệ, việc xử lý chậm trong phạm vi cam kết không tự động cho phép ngân hàng thay tỷ giá. Nếu điều khoản quy định tỷ giá chỉ khóa trong thời hạn nhất định hoặc có sự kiện làm lệnh không còn hợp lệ, phải xử lý theo điều khoản đã chấp thuận và thông báo khách hàng.

### 8.3. Ngày giá trị khác ngày giao dịch

Ngày khách hàng lập lệnh, ngày ngân hàng ghi Nợ, ngày quyết toán ngoại tệ và ngày giá trị có thể khác nhau. Chênh lệch ngày nghỉ, giờ cắt lệnh, múi giờ và lịch nghỉ của từng đồng tiền có thể ảnh hưởng ngày giá trị và tỷ giá nếu sản phẩm quy định. Hồ sơ cần lưu múi giờ, ngày giờ và ngày giá trị của từng chặng.

### 8.4. Tỷ giá thỏa thuận

Với giao dịch lớn, khách hàng có thể được báo giá riêng. Hồ sơ phải lưu người có thẩm quyền báo/duyệt giá, khách hàng, số tiền tối đa được áp dụng, cặp tiền, chiều giá, thời hạn và điều kiện hủy báo giá. Không dùng tỷ giá thỏa thuận cho số tiền vượt phạm vi hoặc cho giao dịch khác nếu chưa được chấp thuận.

## 9. Tác động đến số dư và bút toán

Giao dịch ngoại tệ có thể làm thay đổi hai tài khoản khách hàng ở hai đồng tiền khác nhau. Ngân hàng cần theo dõi số dư từng đồng tiền và các tài khoản vị thế/clearing ngoại tệ. Không cộng số dư USD và VND thành một số tiền danh nghĩa nếu không có quy tắc quy đổi báo cáo.

### 9.1. Ví dụ khách hàng đổi USD sang VND

Khách hàng bán 100 USD từ tài khoản USD và nhận VND vào tài khoản VND. Tỷ giá khách hàng được chấp thuận là 25.000 VND/USD; không thu phí.

| Tài khoản khách hàng | Biến động |
|---|---:|
| Tài khoản USD | Ghi Nợ 100 USD |
| Tài khoản VND | Ghi Có 2.500.000 VND |

Đây là hai biến động trên hai đồng tiền. Sổ cái ngân hàng cần hạch toán hai chân ngoại tệ qua tài khoản vị thế/clearing phù hợp và ghi nhận chênh lệch tỷ giá/spread theo chính sách kế toán. Không ghi một bút toán Nợ 100 USD và Có 2.500.000 VND rồi kết luận cân bằng chỉ vì hai số có cùng giá trị quy đổi theo tỷ giá khách hàng.

### 9.2. Minh họa hai chân hạch toán theo đồng tiền

Với mô hình kiểm soát đơn giản, có thể theo dõi riêng:

| Chân USD | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng USD | 100 USD |  |
| Tài khoản vị thế/clearing USD |  | 100 USD |

| Chân VND | Nợ | Có |
|---|---:|---:|
| Tài khoản vị thế/clearing VND | 2.500.000 VND |  |
| Tiền gửi khách hàng VND |  | 2.500.000 VND |

Đây là cách minh họa kiểm soát từng đồng tiền; tài khoản vị thế, clearing, tài sản/nợ ngoại tệ và ghi nhận spread thực tế phải theo sơ đồ tài khoản và chính sách kế toán của ngân hàng. Tổng hợp báo cáo theo đồng tiền chức năng cần dùng tỷ giá kế toán phù hợp, không dùng tỷ giá khách hàng một cách tùy tiện.

### 9.3. Thu phí riêng

Nếu ngân hàng thu phí 2 USD riêng từ tài khoản USD, ghi Nợ tiền gửi khách hàng USD 2 USD và Có thu nhập phí/thuế phải nộp theo sơ đồ tài khoản. Tài khoản VND vẫn được ghi Có 2.500.000 VND. Tổng ghi Nợ tài khoản USD là 102 USD, nhưng số tiền gốc dùng quy đổi vẫn là 100 USD.

### 9.4. Ghi nhận số tiền quy đổi đã làm tròn

Nếu phép tính tạo ra 31.398.255,84 VND và số tiền ghi sổ được làm tròn thành 31.398.256 VND, hồ sơ phải lưu cả giá trị chưa làm tròn và giá trị ghi sổ. Phần chênh lệch do làm tròn được xử lý theo chính sách tài khoản làm tròn/chênh lệch phù hợp hoặc được phản ánh trong số tiền giao dịch đã chốt. Không tự cộng phần chênh vào phí dịch vụ.

### 9.5. Hoàn/hủy giao dịch ngoại tệ

Nếu giao dịch chưa ghi sổ và báo giá/cấp phép được hủy hợp lệ, giải tỏa khoản giữ theo đúng đồng tiền tài khoản nguồn; không tạo bút toán hoàn tiền nếu chưa ghi Nợ. Nếu giao dịch đã ghi sổ, hoàn tiền/đảo phải tham chiếu giao dịch gốc và xác định đồng tiền hoàn, tỷ giá áp dụng, phí hoàn và chênh lệch tỷ giá theo điều khoản.

Không tự động dùng tỷ giá hiện tại để hoàn đúng số tiền gốc đã đổi nếu hợp đồng quy định hoàn theo số tiền/đồng tiền gốc. Cũng không mặc nhiên hoàn theo tỷ giá cũ trong mọi tình huống; cần xác định đây là sửa sai/đảo giao dịch gốc, refund thương mại hay giao dịch chuyển tiền mới. Chênh lệch tỷ giá phải được ghi nhận riêng theo chính sách.

## 10. Phân biệt retry cùng lệnh và hai giao dịch ngoại tệ độc lập

Giao dịch ngoại tệ có rủi ro nhân đôi số tiền và chênh lệch tỷ giá nếu khách hàng gửi lại khi chưa nhận phản hồi. Ngân hàng cần gắn báo giá, xác nhận khách hàng, khóa idempotency và bút toán với cùng lệnh gốc.

| Tiêu chí | Retry cùng lệnh | Hai giao dịch độc lập |
|---|---|---|
| Ý định | Một lần đổi/chuyển ngoại tệ được gửi lại vì chưa có phản hồi | Khách hàng chủ động xác nhận hai giao dịch riêng |
| Mã yêu cầu/khóa | Dùng lại khóa gốc | Mỗi giao dịch có mã/khóa riêng |
| Báo giá | Dùng báo giá đã khóa cho lệnh gốc nếu còn hiệu lực | Mỗi giao dịch có báo giá và thời điểm chấp thuận riêng |
| Số tiền quy đổi | Trả lại kết quả đã tính/lưu cho lệnh gốc | Tính riêng theo từng tỷ giá và quy tắc làm tròn |
| Phí | Một nghĩa vụ phí cho lệnh gốc | Tính phí riêng theo biểu phí/hợp đồng |
| Bút toán | Tối đa một lần cho từng chân tiền tệ | Có thể phát sinh hai bộ bút toán độc lập |
| Hạn mức | Không tiêu hao hạn mức lần hai do retry | Kiểm tra từng lệnh và tổng lũy kế |

### 10.1. Ví dụ retry cùng lệnh

Khách hàng xác nhận đổi 1.000 USD sang VND theo tỷ giá khóa 25.000 VND/USD. Hệ thống đã ghi Nợ 1.000 USD và ghi Có 25.000.000 VND, nhưng ứng dụng không nhận được phản hồi. Khách hàng gửi lại cùng khóa idempotency.

Ngân hàng phải trả mã giao dịch và kết quả cũ, không đổi lại theo tỷ giá mới, không ghi Nợ thêm 1.000 USD, không ghi Có thêm 25.000.000 VND và không thu phí lần hai. Nếu giao dịch chưa rõ kết quả, tra cứu lệnh và bút toán gốc trước khi xử lý tiếp.

### 10.2. Ví dụ hai giao dịch độc lập cùng tài khoản

Khách hàng chủ động xác nhận hai lệnh riêng, mỗi lệnh đổi 1.000 USD sang VND. Lệnh thứ nhất dùng tỷ giá đã khóa 25.000 VND/USD, lệnh thứ hai dùng tỷ giá đã khóa 25.050 VND/USD. Nếu cả hai hợp lệ, tài khoản USD bị ghi Nợ tổng 2.000 USD và tài khoản VND được ghi Có tổng 50.050.000 VND trước phí. Hai giao dịch có báo giá, mã giao dịch và kết quả làm tròn riêng.

Không gộp hai lệnh vì cùng số tiền và tài khoản nguồn. Ngược lại, không để một lệnh duy nhất được gửi lại tạo thêm một lần đổi theo tỷ giá mới.

### 10.3. Cùng khóa nhưng thay đổi số tiền hoặc đồng tiền

Nếu cùng khóa được gửi lại nhưng thay số tiền gốc, đồng tiền nguồn/đích hoặc người hưởng, hệ thống phải phát hiện xung đột. Không tính lại theo tỷ giá hiện tại hoặc thay báo giá gốc. Nếu khách hàng muốn giao dịch mới, cần xác nhận một lệnh mới với báo giá, phí và phê duyệt phù hợp.

## 11. Ngoại lệ và cách xử lý

| Tình huống | Rủi ro | Hướng xử lý |
|---|---|---|
| Không rõ chiều tỷ giá | Nhân/chia ngược làm sai số tiền | Xác minh đơn vị tỷ giá, đồng tiền cơ sở/định giá và báo giá gốc trước khi tính |
| Dùng nhầm bid/ask | Khách hàng bị áp dụng sai giá mua/bán | Xác định khách hàng mua hay bán ngoại tệ từ góc nhìn ngân hàng; kiểm tra bảng giá tại thời điểm chấp thuận |
| Tỷ giá hiển thị khác tỷ giá tính | Số tiền khách hàng xác nhận không tái lập được | Kiểm tra giá đầy đủ, quy tắc hiển thị và phiên bản báo giá; điều chỉnh theo thẩm quyền nếu sai |
| Báo giá hết hạn | Giao dịch dùng tỷ giá không còn hiệu lực | Lấy báo giá mới và yêu cầu khách hàng xác nhận lại; không dùng giá cũ nếu chưa khóa |
| Tỷ giá khóa nhưng xử lý chậm | Thay tỷ giá trái cam kết | Kiểm tra thời hạn và điều kiện khóa; áp dụng đúng điều khoản đã chấp thuận |
| Làm tròn quá sớm | Chênh số tiền quy đổi | Tính với độ chính xác trung gian; làm tròn tại mốc quy định và lưu cả trước/sau |
| Dùng sai số chữ số thập phân của đồng tiền | Ghi sổ số tiền không hợp lệ | Tra danh mục tiền tệ và quy tắc sản phẩm; kiểm tra đơn vị nhỏ nhất |
| Dùng half-up thay half-even hoặc ngược lại | Sai một đơn vị nhỏ nhất ở điểm giữa | Dùng đúng chế độ làm tròn đã quy định; lưu cấu hình và phiên bản |
| Làm tròn từng giao dịch thay vì tổng lô | Tổng payout lệch bảng kê | Xác định cơ sở tính theo hợp đồng; áp dụng nhất quán và đối soát từng dòng/tổng |
| Phí bị tính trên sai cơ sở | Tổng tiền ghi Nợ/ghi Có sai | Kiểm tra cơ sở tính, đồng tiền phí, tỷ lệ, ngưỡng và thời điểm làm tròn |
| Phí bị khấu trừ hai lần | Người hưởng nhận thiếu hoặc người gửi bị trừ thừa | Đối chiếu phí thu riêng và phí khấu trừ từ gốc; hoàn khoản thu trùng có tham chiếu |
| Quy đổi qua đồng tiền trung gian bị làm tròn sai | Chênh lệch tích lũy giữa các chặng | Lưu tỷ giá và số tiền từng chặng; chỉ làm tròn tại mốc quyết toán thực tế |
| Giao dịch bị retry sau khi tỷ giá thay đổi | Một lệnh bị thực hiện hai tỷ giá | Tra cứu khóa gốc; retry trả kết quả cũ, không lấy báo giá mới |
| Hai lệnh độc lập cùng số tiền bị gộp | Bỏ sót một giao dịch hợp lệ | Dựa trên mã lệnh và xác nhận riêng; xử lý từng lệnh |
| Hoàn tiền dùng tỷ giá không đúng điều khoản | Khách hàng nhận thiếu/thừa do chênh tỷ giá | Phân loại reversal/sửa sai/refund/giao dịch mới; dùng đúng đồng tiền và quy tắc hoàn |
| Số tiền ghi Có khác số tiền quyết toán | Không xác định được phí hay chênh tỷ giá | Đối chiếu số tiền gốc, số tiền quy đổi, phí, tỷ giá và ngày giá trị từng chặng |
| Tài khoản nguồn không đủ tổng gốc và phí | Ghi Nợ vượt số dư/hạn mức | Kiểm tra tổng nghĩa vụ bằng đồng tiền nguồn trước khi chấp nhận/giữ tiền |
| Đồng tiền nguồn/đích bị cấu hình sai | Ghi nhầm tài khoản hoặc quy đổi sai | Chặn trước ghi sổ; xác minh chỉ thị khách hàng và mã tiền tệ |

## 12. Đối soát số tiền gốc, quy đổi và phần chênh lệch

Đối soát cần tái lập được số tiền từ lệnh gốc đến số tiền ghi sổ và số tiền người hưởng nhận. Không chỉ so sánh số tiền gốc với số tiền đích vì hai giá trị thuộc hai đồng tiền khác nhau.

| Nguồn dữ liệu | Nội dung cần đối chiếu |
|---|---|
| Chỉ thị khách hàng | Số tiền gốc, đồng tiền nguồn/đích, số tiền cố định là gốc hay số tiền người hưởng cần nhận |
| Báo giá | Cặp tiền, chiều tỷ giá, bid/ask, tỷ giá đầy đủ, nguồn giá, thời điểm và thời hạn khóa |
| Hồ sơ tính toán | Số tiền trước làm tròn, số chữ số trung gian, chế độ làm tròn và số tiền sau làm tròn |
| Hồ sơ phí | Bên chịu phí, đồng tiền phí, cơ sở tính, tỷ lệ, mức tối thiểu/tối đa, thuế và trạng thái thu |
| Lệnh thanh toán | Số tiền gửi đi, đồng tiền thanh toán, mã tham chiếu và chỉ thị phân bổ phí |
| Ngân hàng trung gian/nhận | Số tiền thực nhận, phí bị khấu trừ, tỷ giá nhận và số tiền ghi Có |
| Sổ phụ khách hàng | Số tiền ghi Nợ nguồn, số tiền ghi Có đích, phí và số dư trước/sau |
| Sổ cái/FX position | Bút toán theo từng đồng tiền, tài khoản vị thế/clearing, thu nhập/chi phí tỷ giá và chênh lệch làm tròn |
| Nhật ký giao dịch | Retry, phiên bản báo giá, thay đổi chỉ thị, thời điểm xác nhận và trạng thái từng chặng |

### 12.1. Tái lập phép tính

Với mỗi giao dịch, cần tái lập theo thứ tự:

1. Xác định số tiền gốc và đồng tiền gốc.
2. Xác định chiều tỷ giá, loại giá và giá trị đầy đủ đã được chấp thuận.
3. Tính số tiền quy đổi với độ chính xác trung gian đã quy định.
4. Áp dụng quy tắc làm tròn tại đúng mốc và theo đúng đồng tiền.
5. Tính phí/thuế riêng theo đồng tiền và cơ sở hợp đồng.
6. Xác định tổng ghi Nợ nguồn và số tiền ròng ghi Có đích.
7. Đối chiếu với số tiền quyết toán và số tiền thực ghi sổ ở từng bên.

Nếu kết quả không khớp, phân loại chênh lệch do tỷ giá, phí, làm tròn, ngày giá trị, khấu trừ trung gian hay lỗi dữ liệu. Không ghi nhận mọi chênh lệch vào tài khoản phí hoặc thu nhập tỷ giá khi chưa xác định nguyên nhân.

### 12.2. Chênh lệch làm tròn

Chênh lệch làm tròn cần có tài khoản/chỉ tiêu theo dõi phù hợp và quy tắc giới hạn. Nếu từng giao dịch làm tròn đến đơn vị nhỏ nhất, tổng chênh lệch giữa tổng kết quả chưa làm tròn và tổng số tiền ghi sổ có thể tích lũy. Đối soát phải so sánh theo cùng phương pháp: tổng từng dòng đã làm tròn hay tổng lô được làm tròn một lần.

Không dùng tài khoản chênh lệch làm tròn để che các sai lệch tỷ giá hoặc phí. Chênh lệch phải nằm trong ngưỡng được phê duyệt, có nguyên nhân và có thể truy ngược đến các giao dịch nguồn.

### 12.3. Giao dịch chưa rõ kết quả

Nếu ngân hàng đã ghi Nợ nguồn nhưng chưa rõ người hưởng đã nhận số tiền quy đổi hay chưa, giữ mã lệnh và báo giá gốc, tra cứu mã tham chiếu và đối chiếu tài khoản thanh toán/clearing. Không gửi lại bằng mã mới hoặc tính lại theo tỷ giá mới khi lệnh cũ vẫn có thể được thanh toán.

Nếu lệnh bị trả lại bằng đồng tiền khác hoặc số tiền khác do phí/tỷ giá, phải đối chiếu từng chặng và xác định nghĩa vụ hoàn theo hợp đồng. Không tự ghi Có số tiền gốc vào tài khoản nguồn mà bỏ qua chênh lệch tỷ giá, phí và đồng tiền thực nhận.

## 13. Tải cao, độ trễ và tính đúng số dư

Trong giờ cao điểm hoặc khi thị trường biến động, nhiều lệnh ngoại tệ có thể được báo giá, xác nhận và xử lý đồng thời. Ngân hàng phải duy trì tính nhất quán giữa tỷ giá được chấp thuận, số tiền quy đổi, phí, khoản giữ và bút toán; không để retry tạo một giao dịch với tỷ giá khác hoặc ghi sổ hai lần.

### 13.1. Độ trễ theo mốc nghiệp vụ

Theo dõi riêng:

- Thời gian lấy giá và tạo báo giá.
- Thời gian khách hàng xem, xác nhận và khóa tỷ giá.
- Thời gian kiểm tra số dư/hạn mức theo đồng tiền nguồn.
- Thời gian tính số tiền quy đổi, phí và tổng ghi Nợ.
- Thời gian giữ tiền, ghi Nợ và gửi lệnh thanh toán.
- Thời gian nhận xác nhận quyết toán và ghi Có đồng tiền đích.
- Thời gian cập nhật tỷ giá/đối soát chênh lệch ở các chặng.
- Thời gian xử lý lệnh `UNKNOWN`, hoàn trả và chênh lệch làm tròn.

Mục tiêu p95/p99 và thời hạn tối đa cần được xác định theo kênh, cặp tiền, giá trị giao dịch và phụ thuộc thị trường/đối tác. Báo giá hết hạn, tỷ giá đã khóa, lệnh đã gửi và giao dịch đã quyết toán là các mốc khác nhau; giao diện phải thể hiện đúng mốc đang có.

### 13.2. Tính đúng số dư và số tiền

- Kiểm tra đủ số dư nguồn cho tiền gốc và mọi khoản phí thu từ tài khoản nguồn.
- Dùng đúng tỷ giá, chiều giá, loại giá và phiên bản báo giá đã được khách hàng chấp thuận.
- Tính bằng độ chính xác thập phân được kiểm soát; không làm tròn trung gian ngoài quy tắc.
- Áp dụng đúng đơn vị nhỏ nhất của đồng tiền đích và chế độ làm tròn.
- Lưu cả số tiền chưa làm tròn và số tiền ghi sổ.
- Phí/thuế được tính và làm tròn riêng theo đồng tiền/cơ sở đã quy định.
- Cùng khóa idempotency chỉ có một bộ bút toán cho giao dịch gốc.
- Hai giao dịch độc lập được tính riêng theo báo giá, phí và số tiền từng lệnh.
- Khi ghi Nợ, khoản giữ tương ứng được tất toán để không giảm số dư khả dụng hai lần.
- Giao dịch `UNKNOWN` không được tự giải phóng, ghi Nợ lại hoặc đổi tỷ giá trước khi tra cứu.
- Các chân tiền tệ và tài khoản vị thế/clearing phải đối chiếu được theo mã giao dịch.

### 13.3. Đối soát trong ngày và cuối ngày

Đối soát trong ngày cần phát hiện lệnh đã khóa tỷ giá nhưng chưa ghi Nợ, lệnh đã ghi Nợ nhưng chưa có xác nhận quyết toán, giao dịch ghi Có sai số tiền do làm tròn và phí bị thu trùng. Cuối ngày, đối chiếu tổng tiền theo từng đồng tiền, tỷ giá áp dụng, số tiền quy đổi, phí/thuế, chênh lệch làm tròn, giao dịch hoàn và số dư tài khoản vị thế/clearing.

Danh sách ngoại lệ phải có mã giao dịch, cặp tiền, số tiền gốc, tỷ giá, số tiền chưa làm tròn, số tiền ghi sổ, phí, số dư bị ảnh hưởng, trạng thái từng chặng, tuổi ngoại lệ và đơn vị phụ trách. Không cộng tổng USD với tổng VND nếu chưa quy đổi theo tỷ giá báo cáo được quy định.

## 14. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Khách hàng đổi 100 USD sang VND với tỷ giá 25.000 VND/USD | Số tiền quy đổi trước phí là 2.500.000 VND; lưu số tiền gốc và chiều tỷ giá |
| AC-02 | Cùng cặp tiền nhưng khách hàng bán USD cho ngân hàng | Áp dụng giá mua (bid) theo bảng giá đã chấp thuận |
| AC-03 | Khách hàng dùng VND mua USD | Áp dụng giá bán (ask) theo bảng giá đã chấp thuận |
| AC-04 | Tỷ giá hiển thị theo VND/USD | Công thức nhân số USD với VND/USD; kết quả có đơn vị VND |
| AC-05 | Tỷ giá được cung cấp theo chiều USD/VND ngược quy ước hiển thị của kênh | Hệ thống xác định đúng đơn vị và phép nhân/chia; không suy ra từ chuỗi cặp tiền đơn lẻ |
| AC-06 | Khách hàng nhập số tiền gốc 1.234,56 USD với tỷ giá 25.432,75 VND/USD | Kết quả trước làm tròn là 31.398.255,84 VND |
| AC-07 | Số tiền đích VND ghi sổ đến đồng gần nhất theo quy tắc đã chọn | Ghi Có 31.398.256 VND; lưu cả giá trị trước và sau làm tròn |
| AC-08 | Khách hàng yêu cầu người hưởng nhận đủ 25.000.000 VND, tỷ giá 25.000 VND/USD, không có phí khấu trừ | Số tiền gốc cần quy đổi là 1.000 USD |
| AC-09 | Người hưởng cần nhận đủ 25.000.000 VND nhưng phí nhận 20.000 VND bị trừ từ tiền đến | Tính số tiền đích gộp 25.020.000 VND; với tỷ giá 25.000 VND/USD, số tiền nguồn là 1.000,80 USD trước phí khác; hiển thị tổng ghi Nợ tương ứng |
| AC-10 | Phí 5 USD thu riêng trên lệnh gốc 1.000 USD | Tổng ghi Nợ nguồn là 1.005 USD; số tiền quy đổi vẫn dựa trên 1.000 USD |
| AC-11 | Phí thu bằng đồng tiền đích | Tính phí riêng bằng đồng tiền đích; không cộng trực tiếp vào số tiền nguồn |
| AC-12 | Phí tỷ lệ 0,5% trên 31.398.256 VND | Phí chưa làm tròn là 156.991,28 VND; số ghi nhận theo đúng quy tắc làm tròn đã cấu hình |
| AC-13 | Báo giá có tỷ giá đầy đủ 25.432,7568 nhưng hiển thị 25.432,76 | Phép tính dùng tỷ giá giao dịch đầy đủ theo điều khoản; lưu cả giá tính và giá hiển thị |
| AC-14 | Báo giá hết hạn trước khi khách hàng xác nhận | Lấy báo giá mới, tính lại số tiền và yêu cầu xác nhận; không dùng giá hết hạn |
| AC-15 | Tỷ giá đã khóa hợp lệ nhưng xử lý trong thời hạn cam kết | Giữ tỷ giá đã khóa theo điều khoản; không tự áp dụng giá thị trường mới |
| AC-16 | Tỷ giá khóa vượt phạm vi số tiền thỏa thuận | Không áp dụng cho phần vượt; lấy báo giá/phê duyệt mới và xác nhận lại |
| AC-17 | Kết quả quy đổi 5,005 EUR làm tròn hai chữ số theo half-up | Kết quả là 5,01 EUR |
| AC-18 | Kết quả quy đổi 5,005 EUR làm tròn hai chữ số theo half-even | Kết quả là 5,00 EUR; chế độ làm tròn được lưu và tái lập |
| AC-19 | Kết quả quy đổi 5,015 EUR theo half-even | Kết quả là 5,02 EUR |
| AC-20 | Đồng tiền đích chỉ ghi nhận đến đơn vị nguyên | Làm tròn theo quy tắc đồng tiền/sản phẩm; không lưu số lẻ không hợp lệ vào sổ khách hàng |
| AC-21 | Tính ba giao dịch riêng mỗi giao dịch 1,005 đơn vị, làm tròn từng giao dịch half-up đến hai số lẻ | Mỗi dòng là 1,01; tổng dòng là 3,03 và khớp bảng kê theo từng giao dịch |
| AC-22 | Phí có mức tối thiểu/tối đa và tính theo tổng kỳ | Tính trên đúng tổng kỳ theo hợp đồng; không làm tròn từng giao dịch nếu cơ sở là tổng kỳ |
| AC-23 | Quy đổi EUR sang VND qua USD | Lưu tỷ giá EUR/USD và USD/VND, số tiền trung gian và kết quả VND; tính theo đúng chiều từng chặng |
| AC-24 | Đồng tiền trung gian chỉ là đơn vị tính nội bộ | Giữ độ chính xác trung gian theo chính sách; không làm tròn sớm ngoài quy tắc |
| AC-25 | Đồng tiền trung gian được quyết toán thực tế | Làm tròn tại mốc quyết toán theo đơn vị nhỏ nhất và lưu số tiền từng chặng |
| AC-26 | Giao dịch ngoại tệ có phí trung gian bị khấu trừ | Tách số tiền gửi, phí trung gian, số tiền ngân hàng nhận và số tiền người hưởng ghi Có |
| AC-27 | Giao dịch đổi 100 USD sang 2.500.000 VND | Sổ khách hàng ghi Nợ 100 USD và Có 2.500.000 VND; hạch toán hai chân qua tài khoản vị thế/clearing phù hợp |
| AC-28 | Thu thêm phí 2 USD riêng | Tổng ghi Nợ tài khoản USD là 102 USD; số tiền VND ghi Có không thay đổi nếu phí thu riêng bằng USD |
| AC-29 | Giao dịch chưa ghi sổ bị hủy sau khi khóa tỷ giá | Giải tỏa khoản giữ đúng đồng tiền nguồn; không tạo bút toán refund nếu chưa ghi Nợ |
| AC-30 | Giao dịch đã ghi sổ được hoàn | Tạo giao dịch hoàn liên kết gốc; áp dụng đúng đồng tiền/tỷ giá/phí theo loại hoàn và điều khoản |
| AC-31 | Retry cùng khóa sau khi tỷ giá thị trường thay đổi | Trả kết quả cũ theo báo giá gốc; không đổi tỷ giá hoặc ghi Nợ/Có lần hai |
| AC-32 | Cùng khóa idempotency nhưng thay số tiền/đồng tiền | Phát hiện xung đột; không tính lại hoặc sửa lệnh gốc |
| AC-33 | Hai lệnh độc lập cùng đổi 1.000 USD nhưng có hai tỷ giá khóa khác nhau | Tính và ghi sổ riêng; tổng biến động khớp hai lệnh và hai báo giá |
| AC-34 | Hai lệnh ngoại tệ độc lập đồng thời trên cùng tài khoản nguồn | Kiểm tra tổng tiền gốc và phí với số dư/hạn mức; không chấp nhận vượt do đọc cùng số dư cũ |
| AC-35 | Giao dịch `UNKNOWN` sau khi đã ghi Nợ nguồn | Giữ mã lệnh và tỷ giá gốc; tra cứu tham chiếu/clearing; không gửi lệnh mới hoặc tính lại giá |
| AC-36 | Đối soát phát hiện số tiền ghi Có lệch do làm tròn | Tái lập phép tính, xác định chế độ làm tròn và điều chỉnh theo thẩm quyền; không ghi lệch vào phí |
| AC-37 | Đối soát phát hiện phí thu hai lần | Xác định một nghĩa vụ phí cho retry; hoàn khoản thu trùng bằng giao dịch riêng |
| AC-38 | Tải cao có nhiều retry cùng khóa | Một bộ báo giá, một khoản giữ và một bộ bút toán cho cùng lệnh; p95/p99 theo mục tiêu |
| AC-39 | Tải cao có nhiều lệnh độc lập cùng tài khoản nguồn | Mỗi lệnh được tính riêng; số dư/hạn mức cập nhật nhất quán và không vượt khả năng thanh toán |
| AC-40 | Cuối ngày còn giao dịch ngoại tệ `UNKNOWN` | Báo cáo mã giao dịch, cặp tiền, gốc, tỷ giá, số tiền quy đổi, phí, số dư và tuổi ngoại lệ; không tự kết luận thất bại |
| AC-41 | Đóng giao dịch ngoại tệ sau đối soát | Có bằng chứng tỷ giá, phép tính, làm tròn, bút toán hai chân, phí và kết quả quyết toán khớp |

### Checklist dữ liệu cần có để tái lập số tiền ngoại tệ

- Mã giao dịch, mã yêu cầu, khóa idempotency và mã tham chiếu thanh toán.
- Số tiền gốc, đồng tiền nguồn, đồng tiền đích và chỉ thị số tiền gốc hay số tiền ròng.
- Cặp tiền, chiều tỷ giá, bid/ask, loại giá, nguồn giá và tỷ giá đầy đủ.
- Thời điểm lấy giá, thời điểm khách hàng xác nhận, thời hạn khóa, ngày giao dịch và ngày giá trị.
- Số tiền quy đổi chưa làm tròn, số chữ số trung gian, chế độ làm tròn và số tiền ghi sổ.
- Quy tắc đơn vị nhỏ nhất của đồng tiền và quy tắc làm tròn tiền mặt/ghi tài khoản nếu khác nhau.
- Phí/thuế, đồng tiền thu, bên chịu phí, cơ sở tính, tỷ lệ và phiên bản biểu phí.
- Số tiền tổng ghi Nợ nguồn, số tiền quyết toán từng chặng và số tiền ròng ghi Có đích.
- Tỷ giá và số tiền từng chặng nếu quy đổi chéo hoặc có ngân hàng trung gian.
- Bút toán theo từng đồng tiền, tài khoản vị thế/clearing, chênh lệch tỷ giá và chênh lệch làm tròn.
- Lịch sử retry, thay đổi báo giá, hủy, hoàn trả, tra soát và kết quả đối soát.

Khi các dữ liệu này liên kết đầy đủ, ngân hàng có thể tái lập số tiền từ chỉ thị ban đầu đến số tiền ghi sổ, giải thích chênh lệch do tỷ giá/phí/làm tròn và chứng minh tổng tiền ghi Nợ khớp số dư nguồn. Retry cùng lệnh phải dùng lại báo giá và kết quả đã chốt; hai giao dịch độc lập được tính, làm tròn và hạch toán riêng.
