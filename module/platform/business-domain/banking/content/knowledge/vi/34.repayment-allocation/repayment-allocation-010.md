# Thu nợ bằng đồng tiền khác đồng tiền khoản vay

Khoản vay được quản lý bằng một đồng tiền nhưng khách hàng có thể muốn trả nợ từ tài khoản bằng đồng tiền khác. Khi đó, ngân hàng phải xác định nghĩa vụ đến hạn theo **đồng tiền khoản vay**, thực hiện quy đổi ngoại tệ theo tỷ giá và thời điểm được phép áp dụng, sau đó phân bổ số tiền đã quy đổi vào gốc, lãi và phí theo hợp đồng.

Ví dụ, khoản vay bằng USD có nghĩa vụ đến hạn 9.050 USD, trong đó gồm gốc 8.000 USD, lãi 1.000 USD và phí 50 USD. Khách hàng trả từ tài khoản VND. Nếu tỷ giá bán chuyển khoản của ngân hàng là 25.500 VND/USD và được áp dụng cho giao dịch, số tiền VND cần trích là 230.775.000 VND. Sau khi quy đổi và ghi nhận đủ 9.050 USD, ngân hàng mới phân bổ vào các nghĩa vụ của khoản vay.

Điểm kiểm soát quan trọng là tách ba việc: xác định số nợ theo đồng tiền khoản vay, quy đổi số tiền từ tài khoản nguồn và ghi nhận khoản thu nợ theo ngày giá trị. Tỷ giá thay đổi không làm thay đổi số gốc USD khách hàng còn nợ; nó làm thay đổi số VND cần có để thanh toán nghĩa vụ USD. Không được ghi giảm gốc chỉ vì đã gửi lệnh trích tiền hoặc nhận thông báo ngân hàng nguồn đã xử lý nếu tiền chưa được nhận và phân bổ theo quy tắc.

## 1. Các đồng tiền trong một giao dịch thu nợ

Một giao dịch thu nợ khác đồng tiền khoản vay có thể liên quan đến nhiều loại tiền. Cần phân biệt:

- **Đồng tiền khoản vay (L):** đồng tiền ghi nhận gốc, lãi, phí và nghĩa vụ phải trả trong hợp đồng/khế ước.
- **Đồng tiền tài khoản nguồn (C):** đồng tiền của tài khoản bị trích tiền để thanh toán.
- **Đồng tiền thanh toán (S):** đồng tiền thực tế được chuyển qua kênh thanh toán hoặc hệ thống quyết toán. Có thể trùng với đồng tiền khoản vay hoặc khác, tùy luồng thanh toán.
- **Đồng tiền báo cáo:** đồng tiền dùng để tổng hợp báo cáo quản trị/kế toán; việc quy đổi báo cáo không phải là thanh toán của khách hàng.

Ví dụ khoản vay USD, tài khoản trích VND và hệ thống thanh toán nhận USD:

| Thành phần | Đồng tiền | Ví dụ |
|---|---|---:|
| Dư nợ và nghĩa vụ khoản vay | USD | 8.000 USD gốc |
| Tài khoản nguồn | VND | Tài khoản thanh toán VND |
| Tiền sau quy đổi | USD | 9.050 USD |
| Đồng tiền báo cáo | VND | Giá trị quy đổi phục vụ báo cáo |

Nếu tài khoản nguồn cùng đồng tiền khoản vay, ngân hàng không cần giao dịch FX cho phần đó. Nếu tài khoản nguồn khác đồng tiền khoản vay, phải có giao dịch quy đổi hoặc thỏa thuận thanh toán ngoại tệ tương ứng. Không tự quy đổi chỉ vì báo cáo nội bộ đang hiển thị một đồng tiền khác.

### 1.1. Xác định chiều mua/bán ngoại tệ

Chiều mua/bán phụ thuộc đồng tiền khách hàng đưa vào và đồng tiền ngân hàng cần cung cấp để trả nợ:

- Khách hàng dùng VND trả khoản vay USD: ngân hàng bán USD cho khách hàng và nhận VND. Thông thường áp dụng tỷ giá bán chuyển khoản USD, nếu biểu tỷ giá/hợp đồng quy định.
- Khách hàng dùng USD trả khoản vay VND: ngân hàng mua USD của khách hàng và dùng giá trị VND sau quy đổi để thu nợ. Thông thường áp dụng tỷ giá mua chuyển khoản USD, nếu biểu tỷ giá/hợp đồng quy định.
- Khách hàng dùng EUR trả khoản vay USD: cần tỷ giá EUR/USD trực tiếp hoặc quy đổi chéo qua đồng tiền trung gian theo thỏa thuận và chính sách.

Không mặc định dùng tỷ giá mua khi khách hàng cần ngân hàng cung cấp đồng tiền khoản vay; cũng không mặc định dùng tỷ giá bán nếu giao dịch có tỷ giá cố định/đàm phán riêng đã được phê duyệt.

### 1.2. Tỷ giá áp dụng

Tỷ giá có thể là:

- Tỷ giá niêm yết của ngân hàng tại thời điểm giao dịch.
- Tỷ giá chuyển khoản mua/bán theo đúng chiều giao dịch.
- Tỷ giá thỏa thuận riêng đã được phê duyệt.
- Tỷ giá cố định/forward hoặc tỷ giá khóa trước theo sản phẩm.
- Tỷ giá theo công thức được ghi trong hợp đồng tín dụng hoặc thỏa thuận ngoại hối.

Hồ sơ giao dịch cần lưu nguồn tỷ giá, loại tỷ giá, cặp tiền, chiều mua/bán, thời điểm lấy, thời hạn hiệu lực, người/phân hệ báo giá và mã giao dịch FX. Không chỉ lưu một con số tỷ giá mà thiếu căn cứ để xác định vì sao giao dịch dùng mức đó.

## 2. Xác định nghĩa vụ theo đồng tiền khoản vay

Trước khi quy đổi, ngân hàng phải xác định số nghĩa vụ thực tế đến hạn theo đồng tiền khoản vay. Một bảng nghĩa vụ có thể gồm:

- Gốc đến hạn theo lịch.
- Gốc quá hạn hoặc gốc được yêu cầu trả trước theo căn cứ.
- Lãi trong hạn phát sinh đến ngày giá trị.
- Lãi quá hạn/lãi chậm trả nếu đã phát sinh.
- Phí trả nợ, phí dịch vụ hoặc khoản thu hợp lệ.
- Khoản đã thu, khoản được miễn/giảm hoặc khoản đang chờ phân bổ.

Gọi \(D_L\) là tổng nghĩa vụ phải thu bằng đồng tiền khoản vay sau khi trừ các khoản đã được ghi nhận hợp lệ:

\[
D_L = G_L + I_L + F_L + O_L - C_L
\]

Trong đó \(G_L\) là gốc, \(I_L\) là lãi, \(F_L\) là phí, \(O_L\) là nghĩa vụ khác và \(C_L\) là khoản đã thu/được ghi Có hợp lệ. Các thành phần phải được xác định riêng trước khi cộng tổng.

Thứ tự phân bổ tiền vào phí, lãi và gốc phải theo hợp đồng và quy định áp dụng. Ví dụ minh họa trong bài này dùng thứ tự **phí đến hạn → lãi đến hạn → gốc đến hạn**. Đây không phải thứ tự bắt buộc cho mọi ngân hàng hoặc sản phẩm; nếu hợp đồng quy định thứ tự khác thì phải áp dụng thứ tự đó.

### 2.1. Phí có đồng tiền riêng

Phí có thể được quy định bằng đồng tiền khoản vay, đồng tiền tài khoản nguồn hoặc một đồng tiền khác. Phải xác định rõ:

- Phí được tính bằng đồng tiền nào.
- Phí được quy đổi cùng giao dịch thu nợ hay thu riêng.
- Tỷ giá và ngày giá trị dùng cho phí.
- Phí FX có tách riêng hay đã nằm trong tỷ giá.
- Phí được thu trước hay sau khi phân bổ gốc/lãi.

Không quy đổi phí hai lần. Nếu phí đã được tính thành USD trong nghĩa vụ khoản vay, cộng vào tổng USD rồi quy đổi một lần. Nếu phí được thu riêng bằng VND, không cộng nó vào tổng USD rồi lại thu thêm VND lần nữa.

## 3. Công thức quy đổi

Để tránh nhầm chiều tỷ giá, ký hiệu:

\[
R_{C/L} = \text{số đơn vị tiền C cho một đơn vị tiền L}
\]

Ví dụ \(R_{VND/USD}=25.500\) nghĩa là 1 USD đổi được 25.500 VND theo tỷ giá áp dụng.

### 3.1. Biết số nợ bằng đồng tiền khoản vay, tính số tiền tài khoản nguồn

Nếu khách hàng cần thanh toán \(D_L\) bằng đồng tiền khoản vay và tài khoản nguồn dùng đồng tiền C:

\[
D_C = \operatorname{Round}_C(D_L \times R_{C/L})
\]

Số tiền trích tài khoản nguồn được làm tròn theo đơn vị tiền tệ và quy tắc của ngân hàng. Với VND, đơn vị hạch toán thường là đồng; với USD có thể là cent. Phải áp dụng đúng quy tắc làm tròn đã công bố, không tự chọn làm tròn lên/xuống để cân đối giao dịch.

### 3.2. Biết số tiền khách hàng có thể trả bằng đồng tiền tài khoản nguồn

Nếu khách hàng chỉ định hoặc chỉ có số tiền \(A_C\) trong đồng tiền C:

\[
A_L = \operatorname{Round}_L(A_C / R_{C/L})
\]

Đây là số tiền đồng tiền khoản vay có thể nhận sau quy đổi, trước khi phân bổ. Nếu làm tròn xuống theo quy tắc sản phẩm, phần giá trị lẻ còn lại phải được xử lý minh bạch trong tài khoản nguồn/khoản chờ; không được âm thầm thu thêm.

### 3.3. Quy đổi chéo

Nếu không có tỷ giá trực tiếp giữa đồng tiền tài khoản nguồn và đồng tiền khoản vay, ngân hàng có thể sử dụng tỷ giá chéo theo quy định. Ví dụ:

\[
R_{EUR/USD}=R_{EUR/VND}/R_{USD/VND}
\]

Chỉ dùng công thức và nguồn tỷ giá được ngân hàng phê duyệt. Cần lưu cả hai tỷ giá thành phần, thời điểm lấy, chiều mua/bán của từng chân và cách xử lý chênh lệch. Không ghép tùy tiện tỷ giá mua của một chân với tỷ giá bán của chân còn lại.

### 3.4. Tỷ giá và phí chuyển đổi

Nếu tỷ giá đã bao gồm biên độ mua/bán, không cộng thêm một khoản phí FX trùng bản chất trừ khi biểu phí quy định rõ. Nếu phí chuyển đổi là khoản riêng, phải hiển thị riêng số tiền, đồng tiền, cách tính và thời điểm thu. Khách hàng phải biết tổng tiền bị trích khỏi tài khoản nguồn trước khi xác nhận.

## 4. Ví dụ: trả khoản vay USD từ tài khoản VND

Giả định tại ngày đến hạn:

- Khoản vay và nghĩa vụ được quản lý bằng USD.
- Gốc đến hạn: 8.000 USD.
- Lãi đến hạn: 1.000 USD.
- Phí đến hạn: 50 USD.
- Không có khoản đã thu, miễn/giảm hoặc nợ khác.
- Hợp đồng quy định phân bổ phí trước, sau đó lãi, cuối cùng là gốc.
- Tài khoản nguồn là VND.
- Tỷ giá bán chuyển khoản USD áp dụng: 25.500 VND/USD.
- Tỷ giá được khóa cho giao dịch trong thời hạn báo giá 10 phút.

Tổng nghĩa vụ:

\[
D_{USD}=8.000+1.000+50=9.050\ \text{USD}
\]

Số tiền VND cần trích:

\[
D_{VND}=9.050\times25.500
=230.775.000\ \text{VND}
\]

Khi khách hàng xác nhận và giao dịch thành công:

| Thành phần | Đồng tiền khoản vay | Phân bổ |
|---|---:|---|
| Phí đến hạn | 50 USD | Thanh toán đủ |
| Lãi đến hạn | 1.000 USD | Thanh toán đủ |
| Gốc đến hạn | 8.000 USD | Thanh toán đủ |
| Tổng quy đổi | 9.050 USD | Tương ứng 230.775.000 VND |

Sau khi số tiền USD được ghi nhận vào khoản vay theo ngày giá trị:

- Phí phải thu 50 USD được thanh toán.
- Lãi phải thu 1.000 USD được thanh toán.
- Dư nợ gốc giảm 8.000 USD.
- Nếu không còn nghĩa vụ khác đến hạn, kỳ trả này được đánh dấu đã thanh toán.

Số dư gốc của khoản vay phải giảm 8.000 USD, không phải 230.775.000 VND. Số VND là giá trị trích tài khoản nguồn để mua USD thanh toán nghĩa vụ.

## 5. Trả một phần khi tài khoản nguồn không đủ tiền

Nếu khách hàng chỉ có 229.500.000 VND và ngân hàng áp dụng cùng tỷ giá 25.500 VND/USD:

\[
A_{USD}=229.500.000/25.500=9.000\ \text{USD}
\]

Giả sử hợp đồng cho phép nhận trả một phần và vẫn áp dụng thứ tự phí → lãi → gốc:

| Thành phần | Nghĩa vụ trước thu | Được phân bổ | Còn phải thu |
|---|---:|---:|---:|
| Phí | 50 USD | 50 USD | 0 USD |
| Lãi | 1.000 USD | 1.000 USD | 0 USD |
| Gốc | 8.000 USD | 7.950 USD | 50 USD |
| Tổng | 9.050 USD | 9.000 USD | 50 USD |

Kết quả:

- Tài khoản VND bị trích 229.500.000 VND.
- Ngân hàng ghi nhận 9.000 USD sau quy đổi.
- Phí 50 USD và lãi 1.000 USD được thanh toán.
- Gốc giảm 7.950 USD.
- Còn 50 USD gốc chưa thanh toán.

Không đánh dấu toàn bộ kỳ trả là đã thanh toán nếu còn 50 USD gốc đến hạn. Phần còn thiếu được theo dõi theo ngày đến hạn và quy tắc quá hạn/ân hạn trong hợp đồng. Không tự áp dụng trạng thái quá hạn chỉ vì giao dịch quy đổi được một phần trước thời điểm nghĩa vụ đến hạn; phải xét ngày đến hạn và thời gian gia hạn được phép.

Nếu hợp đồng yêu cầu thanh toán đủ toàn bộ kỳ mới được ghi nhận, ngân hàng có thể giữ tiền ở trạng thái chờ phân bổ hoặc xử lý theo điều khoản thanh toán thiếu. Không tự chọn một cách phân bổ khác để làm cho kỳ trả được đánh dấu hoàn tất.

## 6. Trả thừa và xử lý số dư sau quy đổi

Giả sử nghĩa vụ là 9.050 USD nhưng khách hàng xác nhận trích 242.250.000 VND theo tỷ giá 25.500 VND/USD:

\[
242.250.000/25.500=9.500\ \text{USD}
\]

Sau khi phân bổ 9.050 USD vào phí, lãi và gốc, còn dư 450 USD. Phần dư không tự động được dùng để trả trước gốc hoặc thanh toán kỳ sau nếu khách hàng chưa có chỉ thị và hợp đồng không quy định.

Ngân hàng cần xác định:

- Hoàn lại phần dư bằng đồng tiền nguồn hay đồng tiền khoản vay.
- Giữ trong tài khoản chờ/tiền thừa để khách hàng chỉ định.
- Chuyển sang trả trước gốc nếu có yêu cầu hợp lệ và đáp ứng điều kiện.
- Áp dụng tỷ giá nào nếu phải đổi lại USD sang VND.
- Ai chịu chênh lệch tỷ giá và phí phát sinh khi hoàn.

Nếu hoàn lại bằng VND, không mặc định hoàn đúng 11.475.000 VND (450 USD × 25.500) khi tỷ giá hoàn khác hoặc điều khoản quy định giao dịch hoàn riêng. Phải dựa vào cấu trúc giao dịch FX ban đầu, quy tắc hoàn và tỷ giá áp dụng được phê duyệt. Lưu số tiền dư, đồng tiền, tỷ giá và căn cứ hoàn.

## 7. Tỷ giá thay đổi và thời điểm chốt

Tỷ giá có thể thay đổi giữa lúc khách hàng xem báo giá, xác nhận, ngân hàng trích tiền và tiền được ghi nhận vào khoản vay. Quy trình phải xác định rõ thời điểm chốt tỷ giá:

- Khi hiển thị báo giá.
- Khi khách hàng xác nhận giao dịch.
- Khi ngân hàng thực hiện giao dịch FX.
- Khi tiền được chuyển/ghi Có vào tài khoản thu nợ.
- Khi khoản vay được ghi nhận ngày giá trị.

Nếu ngân hàng khóa tỷ giá 10 phút và khách hàng xác nhận trong thời gian này, giao dịch dùng tỷ giá khóa theo điều kiện báo giá. Nếu báo giá hết hạn trước khi giao dịch FX được thực hiện, cần lấy tỷ giá mới và thông báo số tiền trích mới để khách hàng xác nhận lại khi số tiền thay đổi. Không âm thầm trích thêm VND theo tỷ giá mới.

### 7.1. Ví dụ báo giá hết hạn

Nghĩa vụ 9.050 USD:

| Tỷ giá bán USD | Số VND cần trích |
|---:|---:|
| 25.500 VND/USD | 230.775.000 VND |
| 25.700 VND/USD | 232.585.000 VND |
| Chênh lệch | 1.810.000 VND |

Nếu báo giá 25.500 đã hết hạn và tỷ giá mới là 25.700, khách hàng cần được thông báo số tiền mới. Nếu khách hàng không đồng ý, giao dịch chưa được xác nhận ở tỷ giá mới; xử lý theo lựa chọn thanh toán khác và điều khoản đến hạn.

### 7.2. Ngày giá trị

Ngày giá trị quyết định ngày khoản vay được ghi nhận đã nhận tiền và ngày bắt đầu giảm dư nợ/tính lãi trên số dư mới. Phải phân biệt:

- Ngày khách hàng gửi yêu cầu.
- Ngày tài khoản nguồn bị trích.
- Ngày giao dịch FX được thực hiện.
- Ngày tiền vào tài khoản thanh toán/thu nợ.
- Ngày giá trị ghi Có cho khoản vay.

Nếu khách hàng gửi lệnh trước hạn nhưng tiền chỉ được nhận sau ngày đến hạn, cách xác định có thanh toán đúng hạn hay không phải theo hợp đồng và quy tắc thanh toán. Không lấy thời điểm khách hàng nhấn nút làm bằng chứng khoản vay đã được thanh toán.

### 7.3. Ngày nghỉ và giờ cắt giao dịch

Nếu ngày đến hạn rơi vào ngày nghỉ hoặc giao dịch được gửi sau giờ cắt, ngân hàng áp dụng quy tắc ngày làm việc, ngày giá trị và lịch FX/thanh toán theo hợp đồng. Cần thông báo trước nếu việc đổi ngày giá trị có thể làm thay đổi lãi hoặc trạng thái quá hạn. Không tự dùng tỷ giá của ngày gửi yêu cầu nếu giao dịch thực tế được thực hiện vào ngày khác và hợp đồng không cho phép.

## 8. Chi phí quy đổi và cách hiển thị cho khách hàng

Khách hàng cần biết tổng nghĩa vụ theo đồng tiền khoản vay và số tiền sẽ bị trích từ tài khoản nguồn. Màn hình/báo giá nên thể hiện:

- Gốc đến hạn, lãi, phí và khoản khác bằng đồng tiền khoản vay.
- Tỷ giá, chiều mua/bán và nguồn tỷ giá.
- Thời điểm báo giá và thời hạn hiệu lực.
- Số tiền quy đổi dự kiến bằng đồng tiền tài khoản nguồn.
- Phí chuyển đổi riêng nếu có.
- Tổng tiền bị trích tối đa và tài khoản nguồn.
- Ngày giá trị dự kiến và cách xử lý khi tiền đến muộn.
- Quy tắc làm tròn và phần dư do quy đổi.

Nếu tỷ giá đã bao gồm spread, không hiển thị spread như một khoản phí riêng trừ khi ngân hàng thực sự thu riêng. Nếu phí FX tách riêng, ví dụ phí 100.000 VND, khách hàng cần thấy tổng bị trích là số VND quy đổi cộng phí 100.000 VND. Phí không được trừ vào số USD dùng để trả nợ nếu hợp đồng quy định thu phí riêng bằng VND.

## 9. Phân bổ tiền sau quy đổi

Sau khi số tiền được ghi nhận bằng đồng tiền khoản vay, ngân hàng phân bổ theo thứ tự của hợp đồng. Việc phân bổ không được thực hiện trực tiếp trên số VND nếu nghĩa vụ khoản vay là USD, trừ khi sản phẩm có quy tắc hạch toán đặc biệt được phê duyệt.

Quy trình:

1. Xác định nghĩa vụ gốc, lãi, phí và khoản khác bằng đồng tiền khoản vay tại ngày giá trị.
2. Xác định số tiền nguồn và tỷ giá được khách hàng chấp thuận.
3. Thực hiện quy đổi và xác nhận số tiền thực nhận bằng đồng tiền khoản vay.
4. Phân bổ vào các thành phần theo thứ tự hợp đồng.
5. Cập nhật dư nợ gốc, lãi phải thu, phí phải thu và khoản còn thiếu/thừa.
6. Ghi nhận ngày giá trị, trạng thái và thông báo kết quả cho khách hàng.

### 9.1. Phân bổ theo nhiều khoản vay

Nếu khách hàng có nhiều khoản vay USD nhưng chỉ định trả một khoản, phải gắn giao dịch với đúng mã khoản vay. Không tự chia tiền theo tỷ lệ dư nợ hoặc chuyển sang khoản vay khác nếu không có chỉ thị/căn cứ.

Nếu khách hàng yêu cầu trả nhiều khoản vay bằng một giao dịch VND, ngân hàng phải lập chi tiết từng khoản nghĩa vụ USD, phí/lãi tương ứng, tổng số USD cần mua và quy tắc phân bổ. Nếu các khoản vay có tỷ giá, ngày giá trị hoặc loại phí khác nhau, phải xác định cách xử lý theo từng hợp đồng.

### 9.2. Nghĩa vụ đến hạn khác nhau

Nếu một khoản vay có cả gốc đến hạn, lãi đến hạn và gốc quá hạn, thứ tự phân bổ phải theo hợp đồng. Nếu có nhiều kỳ quá hạn, cần xác định thứ tự theo ngày đến hạn hoặc quy tắc thu nợ đã thỏa thuận. Không tự chọn khoản nợ có số tiền nhỏ nhất để làm sạch trạng thái.

## 10. Bút toán và tác động đến số dư

Sơ đồ tài khoản cụ thể tùy ngân hàng và chính sách kế toán. Ví dụ dưới đây tách chân VND của giao dịch FX, chân USD thu nợ và phân bổ trong sổ khoản vay. Không dùng một bút toán đơn vị tiền tệ để thay thế việc ghi nhận hai chân ngoại tệ.

### 10.1. Chân VND: trích tài khoản khách hàng

Khách hàng trả 9.050 USD từ tài khoản VND, tỷ giá 25.500 VND/USD, số tiền trích là 230.775.000 VND:

- Ghi Nợ tài khoản tiền gửi/thanh toán VND của khách hàng 230.775.000 VND.
- Ghi Có tài khoản đối ứng FX/thu tiền VND theo sơ đồ tài khoản của ngân hàng.
- Lưu mã giao dịch FX, tỷ giá, số VND, số USD và thời điểm thực hiện.

### 10.2. Chân USD: ghi nhận tiền dùng trả nợ

Khi ngân hàng đã có 9.050 USD sẵn sàng để thu nợ:

| Tài khoản khoản vay/thu nợ | Nợ USD | Có USD |
|---|---:|---:|
| Tiền thanh toán/thu nợ USD | 9.050 | |
| Phải thu phí | | 50 |
| Lãi phải thu | | 1.000 |
| Cho vay khách hàng – dư nợ gốc | | 8.000 |
| **Tổng** | **9.050** | **9.050** |

Đây là ví dụ theo thứ tự phân bổ phí → lãi → gốc. Nếu hợp đồng có thứ tự khác, các dòng Có được điều chỉnh theo nghĩa vụ thực tế. Tài khoản thu nợ USD chỉ được ghi Nợ khi tiền USD đã được nhận/ghi nhận theo ngày giá trị, không phải ngay khi yêu cầu FX được gửi.

### 10.3. Phí FX

Nếu có phí quy đổi riêng 100.000 VND, ghi nhận và thu riêng bằng VND theo chính sách:

| Tài khoản | Nợ VND | Có VND |
|---|---:|---:|
| Tiền gửi khách hàng/tiền thanh toán | 100.000 | |
| Phải thu phí FX hoặc thu nhập phí | | 100.000 |

Không cộng 100.000 VND vào số USD dùng giảm gốc/lãi nếu phí được thu riêng bằng VND.

### 10.4. Chênh lệch tỷ giá và báo cáo

Gốc khoản vay vẫn được theo dõi bằng USD. Giá trị quy đổi sang VND trong báo cáo có thể thay đổi theo tỷ giá đánh giá; thay đổi đó không phải là khoản khách hàng đã trả thêm hoặc dư nợ gốc USD tăng/giảm. Chênh lệch tỷ giá, doanh thu mua bán ngoại tệ và các tài khoản đối ứng được ghi nhận theo chính sách kế toán của ngân hàng.

Không dùng số VND quy đổi trong báo cáo để thay thế số dư gốc USD trên sổ khoản vay.

## 11. Giao dịch bị trả lại, hoàn tiền và đảo bút toán

Nếu tài khoản nguồn đã bị trích VND nhưng giao dịch FX hoặc chuyển USD sang tài khoản thu nợ thất bại, ngân hàng phải xác định tiền đang ở chân nào:

- VND đã bị trích nhưng FX chưa thực hiện.
- FX đã thực hiện, USD đang ở tài khoản trung gian/clearing.
- USD đã chuyển nhưng chưa được ghi Có vào khoản vay.
- Khoản vay đã được ghi giảm nhưng giao dịch sau đó bị trả lại/đảo.

Không đánh dấu khoản vay đã thanh toán chỉ vì VND đã bị trích nếu USD chưa được nhận theo quy tắc. Không tự hoàn tiền theo tỷ giá hiện tại nếu giao dịch FX ban đầu đã thực hiện; phải tra cứu mã FX gốc và quy tắc đảo/hoàn.

Nếu khoản thu nợ đã được ghi nhận rồi bị đảo hợp lệ:

- Khôi phục gốc/lãi/phí theo các bút toán đảo liên quan.
- Tính lại nghĩa vụ và lãi theo ngày giá trị thực tế.
- Khôi phục trạng thái kỳ trả nợ hoặc khoản quá hạn nếu có căn cứ.
- Xử lý chân FX và số tiền VND hoàn lại theo giao dịch gốc/quy tắc ngoại hối.
- Liên kết bút toán đảo với giao dịch thu nợ và mã FX ban đầu.
- Thông báo khách hàng về số tiền, tỷ giá và trạng thái cuối cùng.

## 12. Phân biệt retry với hai lệnh thu nợ hợp lệ

Khách hàng có thể gửi lại lệnh thu nợ vì ứng dụng không nhận được phản hồi. Ngân hàng phải phân biệt một lệnh bị gửi lại với hai chỉ thị thanh toán độc lập.

**Retry cùng lệnh:** cùng mã yêu cầu thu nợ gốc, cùng khoản vay, tài khoản nguồn, đồng tiền nguồn, số tiền, ngày giá trị dự kiến và chỉ thị đã xác thực. Lần gửi lại phải tra cứu trạng thái lệnh gốc và giao dịch FX đã gắn với nó. Không trích VND lần hai, không mua/bán ngoại tệ lần hai, không phân bổ gốc/lãi/phí lần hai.

**Hai lệnh hợp lệ độc lập:** khách hàng xác nhận hai chỉ thị riêng, mỗi chỉ thị có mã yêu cầu riêng. Cùng một tài khoản VND có thể bị trích hai lần nếu khách hàng thực sự xác nhận hai khoản thanh toán hợp lệ và số dư đủ. Mỗi lệnh cần được quy đổi theo tỷ giá được chấp thuận cho chính lệnh đó, sau đó phân bổ vào nghĩa vụ tương ứng. Nếu hai lệnh cùng trả một kỳ nợ, lệnh thứ hai phải tính lại số còn phải thu sau lệnh thứ nhất; không thu vượt nghĩa vụ rồi tự ghi giảm thêm gốc nếu không có chỉ thị.

| Dấu hiệu | Retry cùng lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Mã yêu cầu gốc | Cùng mã | Hai mã riêng |
| Chỉ thị khách hàng | Một chỉ thị được gửi lại | Hai chỉ thị xác nhận độc lập |
| Giao dịch FX | Một giao dịch FX gắn với lệnh gốc | Mỗi lệnh có giao dịch FX riêng nếu cần |
| Trích tài khoản nguồn | Một lần | Mỗi lệnh một lần |
| Phân bổ vào khoản vay | Một lần | Theo từng số tiền thực nhận |
| Tỷ giá | Tỷ giá đã khóa/thực hiện của lệnh gốc | Tỷ giá hợp lệ cho từng lệnh |
| Đối soát | Mọi lần gửi nối về một mã gốc | Đối chiếu riêng từng mã và chân FX |

Không kết luận hai lệnh là retry chỉ vì cùng số tiền, cùng tài khoản hoặc cùng khoản vay. Cũng không coi hai thông điệp là hai lệnh hợp lệ nếu chỉ có một chỉ thị khách hàng. Cần đối chiếu mã yêu cầu, xác thực, mã giao dịch FX, sao kê tài khoản nguồn, chân thanh toán USD và bút toán thu nợ.

## 13. Timeout và giao dịch chưa rõ kết quả

Timeout có thể xảy ra ở từng giai đoạn: trích tài khoản nguồn, thực hiện FX, chuyển tiền, nhận USD, phân bổ vào khoản vay hoặc gửi thông báo. Mỗi giai đoạn có bằng chứng riêng.

Thông tin cần tra cứu:

- Mã yêu cầu thu nợ gốc.
- Mã giao dịch trích tài khoản nguồn và trạng thái ghi sổ VND.
- Mã báo giá/tỷ giá đã chấp thuận và thời hạn hiệu lực.
- Mã giao dịch FX, cặp tiền, chiều mua/bán, tỷ giá và hai số tiền.
- Mã lệnh chuyển USD/clearing/settlement.
- Tài khoản trung gian và tài khoản thu nợ USD.
- Bút toán gốc, lãi, phí và ngày giá trị.
- Số dư khoản vay trước/sau và phần nghĩa vụ còn lại.

### 13.1. Trạng thái nghiệp vụ đề xuất

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Đã tiếp nhận | Nhận yêu cầu thu nợ | Kiểm tra quyền và nghĩa vụ |
| Đã báo giá FX | Có tỷ giá và số tiền dự kiến | Chờ khách hàng xác nhận trong hạn |
| Đã xác nhận | Khách hàng chấp thuận số tiền/tỷ giá | Thực hiện trích tiền và FX |
| Đã trích nguồn | Tài khoản nguồn đã bị ghi Nợ | Kiểm tra kết quả FX |
| Đã thực hiện FX | Đã mua/bán ngoại tệ theo mã deal | Theo dõi chuyển/ghi Có đồng tiền khoản vay |
| Chờ nhận tiền | Tiền đang qua kênh thanh toán | Tra soát, không gửi lệnh trùng |
| Đã nhận đồng tiền khoản vay | Tiền đã vào tài khoản thu nợ | Phân bổ theo hợp đồng |
| Đã phân bổ | Gốc/lãi/phí đã được ghi nhận | Đối soát số dư và kỳ trả |
| Chờ tra soát | Có chân giao dịch chưa rõ | Giữ liên kết mã gốc, chưa retry |
| Đã đảo/hoàn | Giao dịch thất bại hoặc được hoàn theo căn cứ | Đảo đúng chân FX và bút toán thu nợ |

Nếu VND đã bị trích nhưng chưa có kết quả FX, không trích lần hai. Nếu FX đã thực hiện nhưng phản hồi bị timeout, tra cứu mã deal trước khi tạo giao dịch mới. Nếu USD đã được ghi nhận vào tài khoản thu nợ nhưng khoản vay chưa cập nhật, đối soát sổ thu nợ trước khi yêu cầu khách hàng thanh toán lại.

## 14. Ngoại lệ nghiệp vụ

| Ngoại lệ | Rủi ro | Cách xử lý |
|---|---|---|
| Dùng sai chiều tỷ giá | Trích thiếu/thừa tiền khách hàng | Xác định ngân hàng đang mua hay bán đồng tiền khoản vay; đối chiếu biểu tỷ giá |
| Báo giá hết hạn | Dùng tỷ giá không còn hiệu lực | Lấy báo giá mới và yêu cầu khách hàng xác nhận nếu số tiền thay đổi |
| Tỷ giá khóa nhưng giao dịch FX chưa thực hiện | Mất căn cứ giá hoặc phát sinh chênh lệch | Kiểm tra thời hạn và điều kiện khóa; không tự gia hạn |
| Tài khoản nguồn thiếu tiền | Không đủ ngoại tệ sau quy đổi | Báo số tiền có thể thanh toán, xử lý trả một phần nếu hợp đồng cho phép |
| Phí FX thu trùng | Khách hàng bị thu quá mức | Tách phí khỏi spread, kiểm tra mã giao dịch và hoàn khoản thu trùng |
| Phí bằng đồng tiền khác | Quy đổi hai lần hoặc dùng sai tỷ giá | Xác định đồng tiền phí và xử lý riêng |
| Trả một phần | Kỳ nợ bị đánh dấu đã thanh toán dù còn thiếu | Phân bổ đúng thứ tự, giữ số dư còn phải thu và trạng thái kỳ |
| Trả thừa | Tiền dư tự động giảm gốc ngoài chỉ thị | Giữ/hoàn/chuyển theo chỉ thị và điều khoản |
| Có nhiều khoản vay | Tiền vào sai khoản vay | Bắt buộc liên kết mã khoản vay và chỉ thị phân bổ |
| Nhiều khế ước cùng đồng tiền | Phân bổ sai ngày/lãi/phí | Xác định khế ước được thanh toán theo hợp đồng |
| Chênh ngày giá trị | Tính lãi hoặc trạng thái quá hạn sai | Đối chiếu ngày trích, ngày FX, ngày nhận và ngày giá trị |
| Ngày nghỉ/giờ cắt | Tỷ giá hoặc ngày ghi Có không đúng | Áp dụng lịch FX/thanh toán và điều khoản ngày làm việc |
| VND đã trích, USD chưa về | Khách hàng bị trích tiền nhưng khoản vay chưa giảm | Tra soát tài khoản trung gian và chân thanh toán USD |
| Retry cùng mã | Trích tiền và quy đổi hai lần | Tra cứu mã gốc, chỉ xử lý một giao dịch FX và một lần phân bổ |
| Hai lệnh độc lập | Bị gộp nhầm hoặc bỏ sót một khoản trả hợp lệ | Xác thực từng chỉ thị, kiểm tra số dư và nghĩa vụ còn lại |
| FX đã thực hiện, thông báo timeout | Tạo deal thứ hai | Tra cứu mã deal và tiếp tục trạng thái gốc |
| Hoàn tiền sau biến động tỷ giá | Hoàn sai số VND hoặc tạo chênh lệch không rõ | Dựa vào deal gốc và quy tắc hoàn/đảo được phê duyệt |
| Số tiền quy đổi có phần lẻ | Lệch nhỏ giữa tài khoản nguồn và khoản vay | Áp dụng quy tắc làm tròn, ghi nhận phần dư/thiếu minh bạch |

## 15. Đối soát giao dịch thu nợ khác đồng tiền

Đối soát cần nối đủ bốn lớp: nghĩa vụ khoản vay, tài khoản nguồn, giao dịch FX và sổ khoản vay.

### 15.1. Đối soát nghĩa vụ khoản vay

- Gốc, lãi, phí và khoản khác đến hạn bằng đồng tiền khoản vay.
- Số tiền đã thu/được miễn/đang chờ phân bổ.
- Thứ tự phân bổ theo hợp đồng.
- Dư nợ và nghĩa vụ còn lại sau giao dịch.
- Ngày giá trị và trạng thái kỳ trả nợ.

### 15.2. Đối soát tài khoản nguồn

- Tài khoản và đồng tiền bị trích.
- Số tiền thực tế ghi Nợ.
- Mã giao dịch, ngày giờ và ngày giá trị.
- Phí bị trích riêng (nếu có).
- Giao dịch hoàn/trả lại hoặc khoản tiền đang chờ.

### 15.3. Đối soát giao dịch FX

- Mã báo giá và mã giao dịch FX.
- Cặp tiền, chiều mua/bán và nguồn tỷ giá.
- Tỷ giá, thời điểm, thời hạn hiệu lực.
- Số tiền ở cả hai chân và quy tắc làm tròn.
- Spread/phí FX và khoản chênh lệch.
- Trạng thái thực hiện, hủy, đảo hoặc hoàn.

### 15.4. Đối soát chân thanh toán và sổ khoản vay

- Số tiền đồng tiền khoản vay đã được nhận.
- Mã lệnh chuyển/clearing/settlement và ngày giá trị.
- Số tiền phân bổ vào gốc, lãi, phí.
- Bút toán thu nợ và bút toán FX liên quan.
- Khoản còn treo hoặc chưa khớp.
- Trạng thái cuối cùng đã thông báo khách hàng.

### 15.5. Ví dụ đối soát đầy đủ

Với nghĩa vụ 9.050 USD và tỷ giá 25.500 VND/USD:

| Lớp đối soát | Giá trị phải khớp |
|---|---:|
| Nghĩa vụ khoản vay | 9.050 USD |
| Tài khoản nguồn bị trích | 230.775.000 VND |
| Giao dịch FX | Bán 9.050 USD, nhận 230.775.000 VND theo tỷ giá 25.500 |
| Tiền USD vào thu nợ | 9.050 USD |
| Phân bổ phí | 50 USD |
| Phân bổ lãi | 1.000 USD |
| Giảm dư nợ gốc | 8.000 USD |

Nếu tài khoản nguồn bị trích 230.775.000 VND nhưng chân FX chỉ ghi nhận 9.000 USD, cần tìm khoản chênh 50 USD hoặc 1.275.000 VND tương ứng theo tỷ giá đã dùng. Không đánh dấu kỳ trả đủ và không tự ghi giảm gốc 8.000 USD khi chân thu nợ chưa đủ bằng chứng.

## 16. Yêu cầu khi tải cao

Vào ngày đến hạn hàng loạt, biến động tỷ giá hoặc thời điểm cuối ngày, nhiều khách hàng có thể cùng trả nợ từ tài khoản khác đồng tiền khoản vay. Hệ thống phải giữ nhất quán tỷ giá, số tiền hai chân, ngày giá trị và phân bổ nợ.

- **Độ trễ báo giá:** đo thời gian lấy tỷ giá và tính số tiền nguồn; theo dõi SLA, p95/p99 và tuổi báo giá.
- **Độ trễ thu nợ:** đo từ lúc xác nhận đến khi trích nguồn, thực hiện FX, nhận đồng tiền khoản vay và cập nhật sổ khoản vay.
- **Tính đúng số dư:** số tiền gốc giảm phải bằng số gốc được phân bổ bằng đồng tiền khoản vay; không dùng giá trị VND quy đổi để giảm gốc USD.
- **Nhất quán tỷ giá:** mọi chân của cùng giao dịch dùng đúng mã deal và tỷ giá đã chấp thuận; không lấy tỷ giá mới giữa chừng mà không có căn cứ.
- **Xử lý đồng thời:** hai lệnh độc lập phải kiểm tra số dư nguồn và nghĩa vụ còn lại theo thứ tự; retry cùng mã chỉ tạo một giao dịch FX.
- **Kiểm soát hạn mức và số dư:** không cho hai lệnh cùng trích vượt số dư tài khoản do cùng đọc một số dư cũ; không thu vượt nghĩa vụ khi chưa có chỉ thị.
- **Kết quả chưa rõ:** tra cứu trạng thái tại từng chân VND, FX, USD settlement và khoản vay trước khi gửi lại.
- **Đối soát:** tự phát hiện giao dịch VND đã trích nhưng chưa có USD, USD đã về nhưng chưa phân bổ, hoặc khoản vay đã giảm nhưng chân FX chưa hoàn tất.
- **Thông báo:** khách hàng thấy tỷ giá, thời hạn báo giá, số tiền trích, số tiền được ghi nhận trả nợ và khoản còn thiếu/thừa.

SLA cần tách thời gian báo giá, xác nhận, trích tài khoản nguồn, thực hiện FX, thanh toán ngoại tệ và ghi sổ khoản vay. Phản hồi thành công ở một chân không chứng minh toàn bộ giao dịch đã hoàn tất.

## 17. Tiêu chí nghiệm thu nghiệp vụ

Chức năng thu nợ bằng đồng tiền khác đồng tiền khoản vay được nghiệm thu khi đáp ứng:

1. **Xác định đúng đồng tiền:** lưu đồng tiền khoản vay, tài khoản nguồn, đồng tiền thanh toán và đồng tiền báo cáo riêng.
2. **Xác định đúng chiều FX:** dùng tỷ giá mua/bán phù hợp với chiều giao dịch hoặc tỷ giá thỏa thuận được duyệt.
3. **Nguồn tỷ giá rõ:** lưu nguồn, thời điểm, loại tỷ giá, mã báo giá, thời hạn hiệu lực và người/phân hệ cung cấp.
4. **Công thức đúng chiều:** tính số tiền nguồn từ nghĩa vụ khoản vay hoặc số tiền khoản vay từ số dư nguồn đúng đơn vị.
5. **Làm tròn đúng:** áp dụng quy tắc làm tròn theo đồng tiền và lưu phần dư/thiếu phát sinh.
6. **Không tính phí trùng:** phân biệt spread đã nằm trong tỷ giá với phí FX thu riêng.
7. **Xác định nghĩa vụ đúng:** gốc, lãi, phí và khoản khác được tính bằng đồng tiền khoản vay tại ngày giá trị.
8. **Phân bổ đúng hợp đồng:** áp dụng thứ tự phân bổ phí/lãi/gốc đã thỏa thuận; không dùng một thứ tự mặc định cho mọi sản phẩm.
9. **Trả đủ:** số tiền nguồn quy đổi đủ nghĩa vụ; kỳ trả chỉ được đánh dấu hoàn tất khi các thành phần đến hạn được ghi nhận.
10. **Trả một phần:** phân bổ đúng số tiền nhận được, cập nhật dư nợ và nghĩa vụ còn thiếu; không đánh dấu hoàn tất sai.
11. **Trả thừa:** phần dư được giữ/hoàn/phân bổ tiếp theo chỉ thị và hợp đồng; không tự giảm gốc ngoài chỉ thị.
12. **Tỷ giá hết hạn:** lấy báo giá mới và yêu cầu xác nhận lại nếu số tiền nguồn thay đổi; không âm thầm trích thêm.
13. **Ngày giá trị đúng:** phân biệt ngày gửi yêu cầu, ngày trích, ngày FX, ngày nhận tiền và ngày ghi Có khoản vay.
14. **Bút toán hai chân:** chân đồng tiền nguồn, chân ngoại tệ và bút toán khoản vay liên kết cùng mã giao dịch; bút toán cân bằng theo sơ đồ tài khoản.
15. **Dư nợ theo đồng tiền khoản vay:** gốc USD chỉ giảm theo số USD được phân bổ, không giảm theo số VND quy đổi.
16. **Retry an toàn:** gửi lại cùng mã yêu cầu không trích tiền, thực hiện FX hoặc phân bổ nợ lần hai.
17. **Hai lệnh độc lập:** hai chỉ thị riêng có mã riêng được xử lý riêng, kiểm tra số dư tài khoản và nghĩa vụ còn lại tại từng lần.
18. **Timeout theo từng chân:** tra cứu giao dịch nguồn, mã FX, settlement ngoại tệ và sổ khoản vay trước khi gửi lại/hoàn tiền.
19. **Đối soát đầy đủ:** nghĩa vụ, số tiền nguồn, tỷ giá, hai chân FX, tiền ngoại tệ nhận, bút toán và dư nợ khớp.
20. **Đáp ứng SLA tải cao:** đo p95/p99 cho báo giá, trích tiền, FX, settlement và cập nhật khoản vay; không phát sinh trích trùng hoặc dùng tỷ giá sai.
21. **Thông báo minh bạch:** khách hàng nhận số tiền nguồn, tỷ giá, phí, số nợ được thanh toán và phần còn lại.
22. **Lịch sử kiểm toán:** lưu chỉ thị, mã giao dịch, tỷ giá, ngày giá trị, phân bổ, bút toán, ngoại lệ và quyết định phê duyệt.

## 18. Bài tập tự kiểm tra

Các tình huống dưới đây độc lập; không cộng dồn dữ kiện giữa các câu:

1. Khoản vay USD có gốc đến hạn 8.000 USD, lãi 1.000 USD và phí 50 USD. Khách hàng trả từ tài khoản VND; tỷ giá bán chuyển khoản là 25.500 VND/USD. Tính số VND cần trích và nêu các bước sau quy đổi.
2. Khách hàng chỉ có 229.500.000 VND, tỷ giá 25.500 VND/USD. Với thứ tự phân bổ phí 50 USD, lãi 1.000 USD rồi gốc, xác định số gốc được trả và nghĩa vụ còn thiếu.
3. Báo giá 25.500 VND/USD hết hạn trước khi FX được thực hiện; tỷ giá mới là 25.700. Xác định số tiền mới và điều kiện cần có trước khi trích tài khoản.
4. Tài khoản VND đã bị trích, giao dịch FX báo timeout. Khách hàng gửi lại cùng mã yêu cầu. Nêu các mã và tài khoản cần tra cứu để tránh trích/đổi ngoại tệ lần hai.
5. Khách hàng gửi hai chỉ thị độc lập từ cùng một tài khoản VND để trả hai khoản nợ USD. Xác định cách kiểm tra số dư nguồn, tỷ giá, nghĩa vụ từng khoản và cách đối soát riêng hai lệnh.

Khi trả lời, cần nêu đồng tiền khoản vay, đồng tiền nguồn, số nghĩa vụ, chiều tỷ giá, nguồn và thời điểm tỷ giá, số tiền quy đổi, ngày giá trị, thứ tự phân bổ, dư nợ sau thu, phí và bằng chứng đối soát. Không dùng số tiền quy đổi phục vụ báo cáo để thay thế số gốc theo đồng tiền khoản vay.

## 19. Kết luận

Thu nợ bằng đồng tiền khác đồng tiền khoản vay cần xác định nghĩa vụ bằng đồng tiền khoản vay trước, sau đó mới quy đổi từ đồng tiền tài khoản nguồn theo đúng chiều tỷ giá, nguồn báo giá và thời điểm hiệu lực. Số tiền sau quy đổi được phân bổ vào gốc, lãi và phí theo hợp đồng; dư nợ gốc chỉ giảm theo số tiền được ghi nhận bằng đồng tiền khoản vay tại ngày giá trị hợp lệ.

Ngân hàng phải làm rõ phí FX, quy tắc làm tròn, trả thiếu/thừa, ngày giá trị và cách hoàn/đảo giao dịch. Khi retry, hai lệnh độc lập, timeout hoặc tải cao, cần truy vết mã yêu cầu, mã FX, hai chân tiền tệ, tài khoản trung gian và bút toán khoản vay trước khi hành động để tránh trích tiền, quy đổi hoặc ghi giảm dư nợ hai lần.
