# Tỷ giá niêm yết, tỷ giá thỏa thuận và chênh lệch giá

Ngân hàng mua và bán ngoại tệ theo tỷ giá được công bố hoặc theo báo giá riêng đã được phê duyệt. Cùng một cặp tiền thường có hai mức giá: tỷ giá ngân hàng mua ngoại tệ từ khách hàng và tỷ giá ngân hàng bán ngoại tệ cho khách hàng. Khoảng cách giữa hai mức giá là chênh lệch mua/bán (spread). Khi giao dịch, ngân hàng phải xác định đúng chiều mua/bán, cặp tiền, nguồn giá, thời điểm hiệu lực, số tiền, ngày giá trị và điều kiện áp dụng.

**Tỷ giá niêm yết** là mức giá được ngân hàng công bố theo phân khúc, kênh, loại giao dịch hoặc khung số tiền. **Tỷ giá thỏa thuận** là mức giá riêng được ngân hàng và khách hàng thống nhất cho một giao dịch cụ thể, thường dựa trên số tiền, khách hàng, thời hạn, ngày giá trị, thanh khoản và thẩm quyền phê duyệt. **Chênh lệch giá** là khoảng cách giữa giá mua và giá bán; đây là một thành phần của cơ chế định giá, không mặc nhiên là khoản phí dịch vụ hay lợi nhuận đã thực hiện.

Trong nghiệp vụ ngân hàng, phải nhìn tỷ giá từ phía ngân hàng:

- Khi khách hàng bán ngoại tệ cho ngân hàng, ngân hàng **mua** ngoại tệ và áp dụng tỷ giá mua.
- Khi khách hàng mua ngoại tệ từ ngân hàng, ngân hàng **bán** ngoại tệ và áp dụng tỷ giá bán.
- Nếu ngân hàng đưa ra báo giá riêng, giao dịch chỉ được thực hiện theo giá đó khi đúng khách hàng, cặp tiền, chiều giao dịch, số tiền, ngày giá trị, thời hạn hiệu lực và điều kiện được duyệt.

Tỷ giá là căn cứ trực tiếp xác định số tiền ghi Nợ và ghi Có ở hai đồng tiền. Chọn sai chiều mua/bán có thể làm khách hàng bị thu hoặc được trả sai số tiền, đồng thời làm sai vị thế ngoại tệ và kết quả kinh doanh của ngân hàng.

## 1. Cách đọc cặp tiền và chiều mua/bán

Một cặp tiền được viết theo dạng A/B, trong đó A là đồng tiền cơ sở (base currency), B là đồng tiền định giá (quote currency). Tỷ giá cho biết cần bao nhiêu đơn vị B để đổi một đơn vị A.

Ví dụ tỷ giá USD/VND = 25.000 có nghĩa là 1 USD tương đương 25.000 VND. Khi cặp tiền được niêm yết theo quy ước này:

- USD là đồng tiền cơ sở.
- VND là đồng tiền định giá.
- Tỷ giá được biểu thị bằng số VND cho một USD.
- Muốn đổi số USD sang VND thì nhân số USD với tỷ giá.
- Muốn đổi số VND sang USD thì chia số VND cho tỷ giá, nếu cùng một mức giá và chưa xét phí/làm tròn.

### 1.1. Tỷ giá mua và tỷ giá bán theo góc nhìn ngân hàng

| Hành động của khách hàng | Hành động của ngân hàng | Giá áp dụng |
|---|---|---|
| Khách hàng bán USD, nhận VND. | Ngân hàng mua USD và trả VND. | Tỷ giá mua USD/VND (bid). |
| Khách hàng mua USD, trả VND. | Ngân hàng bán USD và nhận VND. | Tỷ giá bán USD/VND (ask/offer). |
| Khách hàng bán EUR, nhận USD. | Ngân hàng mua EUR và trả USD. | Tỷ giá mua EUR/USD. |
| Khách hàng mua EUR, trả USD. | Ngân hàng bán EUR và nhận USD. | Tỷ giá bán EUR/USD. |

Không xác định tỷ giá bằng cách nhìn đồng tiền khách hàng muốn nhận rồi chọn tùy ý. Phải xác định ngân hàng đang mua đồng tiền cơ sở hay bán đồng tiền cơ sở trong cặp tiền được báo.

### 1.2. Ví dụ cặp USD/VND

Giả sử bảng giá của ngân hàng công bố:

| Cặp tiền | Ngân hàng mua USD | Ngân hàng bán USD |
|---|---:|---:|
| USD/VND | 24.900 | 25.100 |

Nếu khách hàng bán 10.000 USD cho ngân hàng:

\[
10.000 \times 24.900 = 249.000.000\ \text{VND}
\]

Ngân hàng ghi Nợ tài khoản USD của khách hàng 10.000 USD và ghi Có tài khoản VND của khách hàng 249.000.000 VND, trước phí riêng nếu có.

Nếu khách hàng mua 10.000 USD từ ngân hàng:

\[
10.000 \times 25.100 = 251.000.000\ \text{VND}
\]

Ngân hàng ghi Nợ tài khoản VND của khách hàng 251.000.000 VND và ghi Có tài khoản USD 10.000 USD, trước phí riêng nếu có.

## 2. Tỷ giá niêm yết

Tỷ giá niêm yết là bảng giá ngân hàng công bố cho khách hàng hoặc kênh giao dịch. Một bảng giá có thể chứa nhiều mức cho cùng cặp tiền tùy phân khúc khách hàng, số tiền, loại giao dịch, kênh, chi nhánh hoặc ngày giá trị.

Một bản ghi tỷ giá niêm yết cần xác định tối thiểu:

- Cặp tiền và chiều mua/bán.
- Tỷ giá và đơn vị yết giá.
- Loại khách hàng hoặc phân khúc được áp dụng.
- Kênh áp dụng: quầy, ngân hàng điện tử, doanh nghiệp, giao dịch tiền mặt hoặc chuyển khoản.
- Ngưỡng số tiền hoặc bậc giá nếu có.
- Ngày bắt đầu và kết thúc hiệu lực.
- Thời điểm công bố/cập nhật và phiên bản bảng giá.
- Ngày giá trị và điều kiện giao dịch.
- Người/đơn vị phê duyệt hoặc nguồn giá được sử dụng.

### 2.1. Giá niêm yết theo phân khúc và số tiền

Ngân hàng có thể công bố tỷ giá khác nhau cho khách hàng cá nhân, khách hàng doanh nghiệp, khách hàng ưu tiên hoặc giao dịch có quy mô lớn. Ví dụ bảng giá chuyển khoản USD/VND có thể khác bảng giá mua/bán tiền mặt. Giao dịch lớn có thể được yêu cầu lấy báo giá riêng thay vì tự động dùng mức bán lẻ.

| Thuộc tính | Ví dụ quy tắc | Ý nghĩa kiểm soát |
|---|---|---|
| Phân khúc khách hàng | Cá nhân, doanh nghiệp, khách hàng ưu tiên. | Không áp dụng nhầm bảng giá của nhóm khác. |
| Loại giao dịch | Tiền mặt, chuyển khoản, giao dịch ngoại tệ trên tài khoản. | Phân biệt chi phí xử lý và điều kiện của từng loại. |
| Ngưỡng số tiền | Dưới 5.000 USD; từ 5.000 đến dưới 50.000 USD; từ 50.000 USD trở lên. | Chọn đúng bậc giá hoặc chuyển sang báo giá riêng. |
| Kênh | Quầy, ứng dụng, Internet Banking, giao dịch doanh nghiệp. | Chọn đúng giá đã công bố cho kênh. |
| Ngày giá trị | Giao ngay hoặc ngày giá trị thỏa thuận. | Không dùng giá giao ngay cho nghĩa vụ có ngày giá trị khác nếu điều khoản không cho phép. |

Các con số ngưỡng trong ví dụ chỉ để minh họa cách phân tầng, không phải biểu phí hay quy định bắt buộc của mọi ngân hàng.

### 2.2. Cập nhật và hiệu lực bảng giá

Tỷ giá có thể thay đổi trong ngày theo biến động thị trường, thanh khoản, vị thế ngoại tệ và quyết định của ngân hàng. Mỗi lần cập nhật cần có phiên bản, thời điểm hiệu lực và người/đơn vị phê duyệt. Kênh giao dịch phải xác định được bảng giá đang có hiệu lực tại thời điểm khách hàng xác nhận.

Nếu bảng giá mới được công bố, giao dịch đã được chấp nhận và khóa giá theo bảng cũ vẫn phải xử lý theo điều kiện đã xác nhận, trừ khi điều khoản báo giá quy định khác. Không được tự động thay tỷ giá đã khóa chỉ vì bảng giá hiện tại đã đổi.

Nếu kênh hiển thị giá cũ do dữ liệu lưu đệm, ngân hàng cần xác định giá đó còn hiệu lực hay không. Nếu hết hiệu lực, không được cho khách hàng xác nhận theo một mức giá đã hết hạn; cần lấy giá mới và yêu cầu khách hàng xác nhận lại.

## 3. Tỷ giá mua, tỷ giá bán và chênh lệch giá

Với một cặp tiền A/B, ngân hàng thường niêm yết:

- **Bid:** giá ngân hàng mua một đơn vị A và trả B.
- **Ask/Offer:** giá ngân hàng bán một đơn vị A và nhận B.
- **Spread:** chênh lệch giữa ask và bid.

Với ví dụ USD/VND:

\[
\text{Spread} = 25.100 - 24.900 = 200\ \text{VND/USD}
\]

Giá giữa (mid-rate) trong ví dụ là:

\[
\text{Mid} = \frac{24.900 + 25.100}{2} = 25.000\ \text{VND/USD}
\]

Spread có thể được biểu thị bằng số đơn vị tiền định giá trên một đơn vị tiền cơ sở, hoặc quy đổi thành điểm cơ bản (basis points) theo quy ước định giá. Khi so sánh spread, phải dùng cùng cặp tiền, cùng thời điểm, cùng loại giao dịch và cùng đơn vị.

### 3.1. Spread không đồng nghĩa với lợi nhuận đã thực hiện

Khoảng cách giữa tỷ giá bán và tỷ giá mua tạo vùng giá ngân hàng dùng để định giá hai chiều. Tuy nhiên, không thể lấy toàn bộ spread nhân với số tiền rồi kết luận đó là lợi nhuận ròng. Ngân hàng còn chịu rủi ro biến động giá, chi phí vốn, chi phí thanh khoản, chi phí phòng ngừa rủi ro, chi phí vận hành, vị thế tồn kho và các khoản điều chỉnh kế toán.

Kết quả kinh doanh ngoại tệ chỉ được xác định sau khi xét giá vốn/vị thế, giao dịch đối ứng, phí, định giá lại và chính sách kế toán. Spread là một thành phần định giá, không phải một dòng phí dịch vụ mặc định.

### 3.2. Không nhầm spread với phí giao dịch

| Khoản mục | Bản chất | Cách thể hiện |
|---|---|---|
| Chênh lệch mua/bán | Khác biệt giữa giá ngân hàng mua và giá ngân hàng bán. | Nằm trong tỷ giá được áp dụng cho giao dịch. |
| Phí giao dịch ngoại tệ | Khoản phí ngân hàng thu riêng theo biểu phí/hợp đồng. | Có thể ghi thành dòng phí riêng, kèm thuế nếu có. |
| Phí chuyển tiền/ngân hàng đại lý | Chi phí của tuyến thanh toán hoặc bên thứ ba. | Phân bổ theo chỉ thị và thỏa thuận; không tự gộp vào spread. |
| Chênh lệch tỷ giá ghi sổ | Khác biệt giữa tỷ giá giao dịch và giá trị ghi sổ/vị thế. | Hạch toán theo chính sách kế toán và quản trị rủi ro. |

Khách hàng cần được biết tỷ giá áp dụng và phí thu riêng. Nếu sản phẩm có phí, báo giá hoặc xác nhận giao dịch phải nêu rõ số tiền phí, đồng tiền thu, bên chịu phí và thuế tương ứng.

## 4. Cách tính tỷ giá theo chiều yết giá

Trước khi tính, cần xác định đồng tiền cơ sở, đồng tiền định giá và chiều ngân hàng mua/bán. Với tỷ giá A/B = r:

- Đổi A sang B: số tiền B = số tiền A × r.
- Đổi B sang A: số tiền A = số tiền B ÷ r.

Đối với giao dịch thực tế, phải dùng đúng bid hoặc ask theo chiều giao dịch; không lấy một tỷ giá duy nhất cho cả hai chiều.

### 4.1. Đảo chiều cặp tiền

Nếu cặp A/B có bid là b và ask là a, cặp ngược B/A có:

\[
\text{Bid}_{B/A} = \frac{1}{a}, \qquad
\text{Ask}_{B/A} = \frac{1}{b}
\]

Khi đảo cặp tiền, phải đảo cả chiều bid/ask. Không lấy nghịch đảo của bid làm bid mới và nghịch đảo của ask làm ask mới vì sẽ đảo sai thứ tự giá.

Ví dụ nếu USD/VND bid 24.900 và ask 25.100, thì cặp VND/USD có bid xấp xỉ 1/25.100 và ask xấp xỉ 1/24.900, theo đơn vị USD cho một VND.

### 4.2. Tỷ giá chéo

Khi ngân hàng không niêm yết trực tiếp một cặp tiền, tỷ giá có thể được xác định từ hai cặp có đồng tiền trung gian. Ví dụ cặp EUR/VND có thể được tính từ EUR/USD và USD/VND. Cần sử dụng đúng chiều bid/ask ở từng chặng theo quy tắc định giá của ngân hàng; không nhân hai mức giá tùy ý hoặc dùng giá giữa nếu giao dịch yêu cầu giá thực hiện.

Với tỷ giá chéo, báo giá phải lưu các cặp cấu thành, nguồn giá, thời điểm, phương pháp tính, số chữ số thập phân và mức giá cuối được phê duyệt. Nếu một cặp thành phần hết hiệu lực hoặc không còn thanh khoản, không được tiếp tục dùng tỷ giá chéo cũ như báo giá có thể giao dịch.

## 5. Tỷ giá thỏa thuận

Tỷ giá thỏa thuận là mức giá riêng ngân hàng đưa ra và khách hàng chấp nhận cho một giao dịch hoặc một nhóm giao dịch được xác định. Mức giá có thể tốt hơn bảng niêm yết do quy mô giao dịch, quan hệ khách hàng, khả năng phòng ngừa rủi ro, nguồn ngoại tệ, thời điểm và điều kiện thị trường.

Tỷ giá thỏa thuận không phải quyền tự chọn giá của nhân viên. Ngân hàng phải quy định khách hàng đủ điều kiện, giới hạn số tiền, biên độ cho phép, thẩm quyền báo giá và phê duyệt ngoại lệ.

### 5.1. Thông tin bắt buộc của một báo giá thỏa thuận

Một báo giá có thể thực hiện cần xác định:

- Mã báo giá và khách hàng được báo giá.
- Cặp tiền, chiều mua/bán và số tiền.
- Tỷ giá, đơn vị yết giá và số tiền dự kiến ở đồng tiền còn lại.
- Ngày giao dịch và ngày giá trị.
- Thời điểm phát hành và thời hạn hết hiệu lực.
- Nguồn giá tham chiếu, biên độ/điều chỉnh và người báo giá.
- Phí, thuế và các chi phí khác nếu có.
- Điều kiện thanh toán/giao nhận tiền và điều kiện chứng từ.
- Cấp phê duyệt hoặc giới hạn dealer áp dụng.

Nếu thiếu số tiền hoặc ngày giá trị, ngân hàng cần xác định đây là báo giá tham khảo hay báo giá có thể thực hiện. Không được dùng báo giá tham khảo như một cam kết giá cố định.

### 5.2. Báo giá tham khảo và báo giá chắc chắn

| Loại báo giá | Ý nghĩa | Cách xử lý |
|---|---|---|
| Báo giá tham khảo (indicative) | Cho khách hàng biết mức giá ước tính tại một thời điểm. | Có thể thay đổi; phải lấy báo giá chắc chắn trước khi khách hàng xác nhận giao dịch. |
| Báo giá chắc chắn (firm/executable quote) | Mức giá ngân hàng cam kết trong điều kiện xác định và thời hạn hiệu lực. | Nếu khách hàng chấp nhận đúng hạn và đủ điều kiện, ngân hàng thực hiện theo giá đã khóa. |
| Báo giá hết hạn | Đã qua thời gian hiệu lực hoặc điều kiện không còn đáp ứng. | Không được chấp nhận theo giá cũ; lấy báo giá mới và xác nhận lại. |
| Báo giá bị hủy | Ngân hàng hoặc khách hàng hủy theo điều kiện cho phép trước khi giao dịch được chốt. | Lưu lý do và trạng thái; không tạo bút toán giao dịch nếu chưa thực hiện. |

### 5.3. Chấp nhận và khóa giá

Khi khách hàng chấp nhận báo giá chắc chắn, ngân hàng cần ghi nhận thời điểm chấp nhận, mã báo giá, nội dung được chấp nhận, người xác nhận và kết quả kiểm tra điều kiện. Giá phải được khóa cho giao dịch cụ thể trong thời hạn đã cam kết.

Nếu khách hàng chấp nhận sau khi báo giá hết hạn, ngân hàng phải lấy giá mới. Nếu khách hàng thay đổi số tiền, chiều mua/bán, cặp tiền hoặc ngày giá trị, báo giá cũ không còn áp dụng trừ khi điều khoản cho phép và cấp có thẩm quyền phê duyệt lại.

Nếu khách hàng chấp nhận đúng hạn nhưng hệ thống timeout, ngân hàng phải tra cứu mã báo giá/mã yêu cầu trước khi tạo giao dịch mới. Không được báo giá lại với mức khác rồi ghi nhận thêm một giao dịch nếu giao dịch đầu đã được chấp nhận.

## 6. Yếu tố hình thành tỷ giá và spread

Tỷ giá niêm yết và tỷ giá thỏa thuận có thể chịu ảnh hưởng của:

- Tỷ giá thị trường liên ngân hàng hoặc nguồn giá được ngân hàng phê duyệt.
- Thanh khoản của cặp tiền và quy mô giao dịch.
- Biến động thị trường trong thời gian báo giá.
- Ngày giá trị, kỳ hạn và điểm kỳ hạn (forward points) nếu giao dịch không phải giao ngay.
- Chi phí vốn và khả năng huy động đồng tiền cần giao.
- Vị thế ngoại tệ hiện tại và giới hạn rủi ro của ngân hàng.
- Chi phí phòng ngừa rủi ro, chi phí vận hành và chi phí thanh toán.
- Phân khúc khách hàng, doanh số, quan hệ và điều khoản hợp đồng.
- Phí hoặc chi phí bên thứ ba được tính riêng theo sản phẩm.

Không nên mô tả spread là một con số cố định cho mọi cặp tiền và mọi thời điểm. Cặp tiền thanh khoản thấp, số tiền lớn, thời điểm thị trường biến động hoặc ngày giá trị khác có thể cần biên độ khác.

### 6.1. Giá tham chiếu và biên độ

Ngân hàng có thể bắt đầu từ giá tham chiếu đã được phê duyệt, sau đó điều chỉnh biên độ mua/bán theo chính sách. Giá tham chiếu phải có nguồn và thời điểm rõ ràng. Nhân viên không được tự dùng một giá trên website bên ngoài hoặc giá của ngày trước để thay thế nguồn giá nội bộ được phép.

Giá khách hàng nhận được cần phản ánh đúng chiều giao dịch. Nếu khách hàng bán ngoại tệ, mức thỏa thuận có thể cao hơn tỷ giá mua niêm yết; nếu khách hàng mua ngoại tệ, mức thỏa thuận có thể thấp hơn tỷ giá bán niêm yết. Mức điều chỉnh phải nằm trong giới hạn cho phép hoặc có phê duyệt ngoại lệ.

### 6.2. Giao dịch kỳ hạn

Với giao dịch có ngày giá trị trong tương lai, tỷ giá thỏa thuận có thể gồm tỷ giá giao ngay và điểm kỳ hạn theo kỳ hạn/đồng tiền. Không áp dụng tỷ giá giao ngay cho hợp đồng kỳ hạn nếu báo giá đã bao gồm forward points. Ngày giao nhận, số tiền, ngày giá trị và điều kiện tất toán phải được xác định trong xác nhận giao dịch.

## 7. Phê duyệt và giới hạn báo giá

Ngân hàng cần phân quyền ai được xem giá, ai được báo giá, ai được chấp nhận giao dịch và ai được phê duyệt mức giá ngoài biên độ. Quyền có thể khác nhau theo cặp tiền, số tiền, khách hàng, loại giao dịch và kênh.

| Kiểm soát | Nội dung cần xác định |
|---|---|
| Hạn mức giao dịch | Số tiền tối đa theo một giao dịch, khách hàng, nhân viên, chi nhánh hoặc kênh. |
| Hạn mức vị thế ngoại tệ | Giới hạn vị thế mở theo từng đồng tiền/cặp tiền và toàn ngân hàng. |
| Biên độ giá | Mức tối thiểu/tối đa được phép lệch so với giá tham chiếu hoặc bảng niêm yết. |
| Thẩm quyền dealer | Ai được báo giá và chốt giá trong từng ngưỡng. |
| Phê duyệt ngoại lệ | Cấp nào duyệt giá ngoài biên độ, spread thấp hoặc giao dịch vượt hạn mức thông thường. |
| Kiểm soát đối tác/khách hàng | Điều kiện khách hàng, hồ sơ, nguồn tiền và hạn mức được cấp. |
| Kiểm soát ngày giá trị | Giao dịch giao ngay/kỳ hạn có được phép theo sản phẩm và hạn mức không. |
| Phân tách nhiệm vụ | Người tạo, người phê duyệt và người hạch toán/đối chiếu theo nguyên tắc kiểm soát nội bộ. |

Nếu giá thỏa thuận thấp hơn mức sàn hoặc cao hơn mức trần đã quy định, hệ thống phải yêu cầu phê duyệt đúng cấp trước khi chốt. Không được lưu giao dịch ở trạng thái đã hoàn tất trong khi phê duyệt còn thiếu.

## 8. Tác động đến số dư và bút toán của khách hàng

Tỷ giá quyết định giá trị trao đổi giữa hai đồng tiền. Khi khách hàng bán ngoại tệ, số dư đồng tiền bán giảm và số dư đồng tiền nhận tăng. Khi khách hàng mua ngoại tệ, số dư đồng tiền trả giảm và số dư đồng tiền mua tăng.

### 8.1. Khách hàng bán USD, nhận VND

Khách hàng bán 10.000 USD cho ngân hàng theo tỷ giá mua 24.900 VND/USD. Số tiền VND trước phí:

\[
10.000 \times 24.900 = 249.000.000\ \text{VND}
\]

Sổ phụ tài khoản khách hàng thể hiện:

| Tài khoản khách hàng | Ghi Nợ | Ghi Có |
|---|---:|---:|
| Tài khoản USD | 10.000 USD |  |
| Tài khoản VND |  | 249.000.000 VND |

### 8.2. Khách hàng mua USD, trả VND

Khách hàng mua 10.000 USD theo tỷ giá bán 25.100 VND/USD. Số tiền VND trước phí:

\[
10.000 \times 25.100 = 251.000.000\ \text{VND}
\]

Sổ phụ tài khoản khách hàng thể hiện:

| Tài khoản khách hàng | Ghi Nợ | Ghi Có |
|---|---:|---:|
| Tài khoản VND | 251.000.000 VND |  |
| Tài khoản USD |  | 10.000 USD |

Đây là các dòng trên tài khoản khách hàng theo hai đồng tiền. Sổ cái đa tiền tệ của ngân hàng còn phải phản ánh vị thế ngoại tệ, tài khoản thanh toán/đại lý, giá trị ghi sổ và chênh lệch tỷ giá theo chính sách kế toán. Không cộng trực tiếp số USD và VND như cùng một đơn vị tiền.

### 8.3. Phí riêng

Giả sử khách hàng mua 10.000 USD với tỷ giá bán 25.100 và phí giao dịch 50.000 VND:

- Tiền mua ngoại tệ: 251.000.000 VND.
- Phí riêng: 50.000 VND.
- Tổng ghi Nợ tài khoản VND: 251.050.000 VND.
- Ghi Có tài khoản USD: 10.000 USD.

Nếu phí được thu từ tài khoản khác hoặc bằng USD, chứng từ phải thể hiện đúng tài khoản/đồng tiền thu. Không được vừa đưa phí vào tỷ giá vừa trừ thêm như phí riêng nếu khách hàng chưa được thông báo và điều khoản không quy định.

## 9. Tác động đến vị thế ngoại tệ và kết quả kinh doanh

Giao dịch với khách hàng làm thay đổi tài sản, nghĩa vụ và vị thế ngoại tệ của ngân hàng. Khi ngân hàng mua USD từ khách hàng, lượng USD ngân hàng nắm giữ hoặc vị thế mua tăng; khi ngân hàng bán USD, lượng USD giảm. Bộ phận nguồn vốn/kinh doanh ngoại tệ cần theo dõi vị thế theo từng đồng tiền và giới hạn được duyệt.

Giá thực hiện với khách hàng có thể khác giá tham chiếu hoặc giá vốn của ngân hàng. Phần chênh lệch được đánh giá cùng vị thế và các giao dịch phòng ngừa rủi ro; không mặc định toàn bộ spread là lợi nhuận đã thực hiện.

Các khoản cần phân biệt:

- Giá trị ngoại tệ theo tỷ giá giao dịch với khách hàng.
- Giá trị ghi sổ của tài sản/nợ ngoại tệ.
- Giá trị giao dịch đối ứng hoặc phòng ngừa rủi ro.
- Chênh lệch đã thực hiện khi đóng vị thế.
- Chênh lệch đánh giá lại vị thế còn mở.
- Phí dịch vụ và thuế thu riêng.

Khi đối chiếu kết quả kinh doanh, cần dùng cùng đồng tiền quy đổi, cùng thời điểm và cùng quy tắc định giá. Không lấy tỷ giá niêm yết cuối ngày nhân với toàn bộ doanh số trong ngày để kết luận lợi nhuận thực tế.

## 10. Vòng đời báo giá và giao dịch ngoại tệ

| Trạng thái | Ý nghĩa | Quy tắc xử lý |
|---|---|---|
| Tham khảo | Giá hiển thị để khách hàng ước tính. | Chưa phải cam kết thực hiện; cần báo giá chắc chắn nếu sản phẩm yêu cầu. |
| Đã phát hành báo giá | Ngân hàng gửi giá cho khách hàng với thời hạn/điều kiện. | Lưu mã báo giá, cặp tiền, chiều, số tiền, ngày giá trị và thời điểm hết hạn. |
| Chờ khách hàng chấp nhận | Khách hàng chưa xác nhận. | Chưa tạo nghĩa vụ giao dịch cuối cùng; báo giá có thể hết hạn. |
| Đã chấp nhận/khóa giá | Khách hàng chấp nhận đúng điều kiện trong thời hạn. | Gắn tỷ giá với giao dịch cụ thể; kiểm tra hạn mức và phê duyệt. |
| Chờ phê duyệt | Giá hoặc số tiền vượt thẩm quyền thông thường. | Chưa thực hiện tài chính cho đến khi đủ phê duyệt. |
| Đã xác nhận giao dịch | Các điều kiện đã đạt và giao dịch được chốt. | Tạo mã giao dịch, nghĩa vụ hai đồng tiền và lịch thanh toán. |
| Đang thanh toán | Đang ghi sổ/chuyển tiền/giao nhận ngoại tệ. | Theo dõi số tiền từng đồng tiền và ngày giá trị. |
| Đã tất toán | Hai bên đã hoàn tất nghĩa vụ theo xác nhận. | Đối chiếu bút toán, phí, vị thế và chứng từ. |
| Hết hạn/hủy | Báo giá không còn hiệu lực hoặc giao dịch bị hủy hợp lệ. | Không dùng giá cũ; giải phóng khoản giữ nếu có và lưu lịch sử. |

Một báo giá đã chấp nhận có thể tạo nghĩa vụ ngay cả khi tiền chưa được chuyển. Ngược lại, báo giá mới phát hành nhưng chưa được khách hàng chấp nhận không được ghi nhận như một giao dịch ngoại tệ đã tất toán.

## 11. Giao dịch chưa rõ kết quả và thay đổi tỷ giá

Nếu khách hàng chấp nhận báo giá nhưng kênh timeout, ngân hàng phải tra cứu mã báo giá và mã yêu cầu trước khi tạo giao dịch mới. Có thể xảy ra:

- Báo giá đã phát hành nhưng chưa được chấp nhận.
- Khách hàng đã chấp nhận và giao dịch đã được tạo, nhưng phản hồi không đến kênh.
- Giao dịch đã ghi Nợ một đồng tiền nhưng chưa hoàn tất chuyển/giao đồng tiền còn lại.
- Giao dịch đã được gửi đến hệ thống thanh toán nhưng chưa có xác nhận quyết toán.

Trong các trường hợp chưa rõ, không tự động báo giá mới rồi ghi nhận giao dịch lần hai. Cần tra cứu trạng thái, xác định giá đã khóa hay chưa, số dư đã bị giữ/ghi Nợ chưa và nghĩa vụ còn lại của từng đồng tiền.

Nếu giao dịch đã khóa giá hợp lệ, thay đổi bảng giá sau đó không làm thay đổi tỷ giá giao dịch gốc. Nếu báo giá hết hạn trước khi khách hàng chấp nhận, cần lấy giá mới và yêu cầu khách hàng xác nhận lại.

## 12. Phân biệt retry cùng giao dịch với hai giao dịch ngoại tệ độc lập

Một yêu cầu đổi ngoại tệ có thể được gửi lại do timeout. Ngân hàng phải phân biệt lần gửi lại cùng yêu cầu với khách hàng chủ động thực hiện một giao dịch đổi ngoại tệ khác.

### 12.1. Retry cùng giao dịch

Nếu cùng mã yêu cầu/khóa nhận diện và cùng nội dung báo giá được gửi lại, ngân hàng tra cứu giao dịch gốc và trả về cùng mã giao dịch/trạng thái. Không ghi Nợ tài khoản nguồn lần hai, không ghi Có ngoại tệ lần hai, không thu phí lần hai và không sử dụng thêm hạn mức vị thế cho cùng một giao dịch.

Nếu cùng mã yêu cầu nhưng thay đổi số tiền, cặp tiền, chiều mua/bán hoặc tỷ giá, đây là xung đột nội dung. Ngân hàng không được âm thầm thay đổi giao dịch đã chốt.

### 12.2. Hai giao dịch hợp lệ

Nếu khách hàng chủ động xác nhận hai giao dịch riêng với hai mã yêu cầu khác nhau, mỗi giao dịch là một nghĩa vụ riêng dù cùng tài khoản nguồn, cùng cặp tiền và cùng số tiền. Ngân hàng kiểm tra số dư, hạn mức khách hàng, hạn mức dealer và vị thế ngoại tệ cho từng giao dịch; tổng tác động phải được cộng dồn.

| Tiêu chí | Retry cùng giao dịch | Hai giao dịch độc lập |
|---|---|---|
| Mã yêu cầu/khóa nhận diện | Cùng mã. | Khác mã. |
| Báo giá | Cùng mã báo giá/nội dung đã chấp nhận. | Có báo giá/chấp nhận riêng cho từng giao dịch. |
| Mã giao dịch | Một mã giao dịch. | Hai mã giao dịch. |
| Ghi Nợ/Ghi Có | Một lần cho mỗi đồng tiền. | Mỗi giao dịch ghi sổ riêng. |
| Phí | Không thu lại do retry. | Có thể thu phí riêng theo biểu phí. |
| Hạn mức/vị thế | Tính một lần cho giao dịch gốc. | Cộng dồn hai giao dịch. |

Ví dụ khách hàng mua 10.000 USD một lần và ứng dụng gửi lại cùng yêu cầu ba lần: ngân hàng chỉ ghi Nợ VND và ghi Có USD một lần. Nếu khách hàng chủ động mua 10.000 USD hai lần bằng hai mã yêu cầu riêng, tổng giao dịch là 20.000 USD và phải kiểm tra hạn mức, số dư, vị thế cho cả hai.

## 13. Chứng từ và thông tin xác nhận giao dịch

Xác nhận giao dịch ngoại tệ cần đủ dữ liệu để khách hàng và ngân hàng đối chiếu:

| Trường | Nội dung |
|---|---|
| Mã giao dịch/mã báo giá | Định danh giao dịch và báo giá được chấp nhận. |
| Khách hàng | Chủ thể giao dịch và tài khoản liên quan. |
| Cặp tiền | Đồng tiền cơ sở và đồng tiền định giá. |
| Chiều giao dịch | Khách hàng mua hay bán ngoại tệ; ngân hàng mua hay bán. |
| Số tiền ngoại tệ | Số tiền mua/bán theo đồng tiền cơ sở. |
| Tỷ giá áp dụng | Bid/ask hoặc tỷ giá thỏa thuận, đơn vị yết giá. |
| Số tiền đối ứng | Số tiền phải ghi Nợ/Ghi Có ở đồng tiền còn lại. |
| Phí/thuế | Khoản thu riêng, đồng tiền thu và bên chịu. |
| Ngày giá trị | Ngày thanh toán/giao nhận theo thỏa thuận. |
| Thời hạn báo giá | Thời điểm phát hành, chấp nhận và hết hiệu lực. |
| Phê duyệt | Cấp duyệt và điều kiện ngoại lệ nếu có. |
| Trạng thái | Đã chấp nhận, đang thanh toán, đã tất toán, hủy hoặc chưa rõ kết quả. |

Nếu tỷ giá thỏa thuận khác bảng niêm yết, chứng từ cần nêu rõ mức giá thực hiện và không gây hiểu nhầm rằng bảng niêm yết là giá cuối cùng của giao dịch.

## 14. Sai lệch thường gặp và cách xử lý

| Sai lệch | Nguyên nhân có thể | Cách xử lý nghiệp vụ |
|---|---|---|
| Khách hàng bán USD nhưng bị áp tỷ giá bán của ngân hàng. | Đảo chiều mua/bán. | Kiểm tra cặp tiền và vai trò ngân hàng; điều chỉnh số tiền và bút toán nếu ghi sai. |
| Giá hiển thị khác giá xác nhận. | Bảng giá thay đổi, dữ liệu lưu đệm hoặc báo giá hết hạn. | Đối chiếu phiên bản và thời điểm; xác định khách hàng đã chấp nhận giá nào. |
| Tỷ giá thỏa thuận ngoài biên độ nhưng không có phê duyệt. | Sai thẩm quyền hoặc thiếu kiểm soát. | Giữ giao dịch ở trạng thái chờ; yêu cầu cấp duyệt hoặc xử lý theo quy trình ngoại lệ. |
| Số tiền VND không khớp phép tính. | Sai chiều nhân/chia, sai số tiền cơ sở hoặc làm tròn. | Tính lại theo cặp tiền, chiều yết giá và quy tắc làm tròn. |
| Spread bị tính thành phí riêng lần nữa. | Nhầm cơ chế định giá với biểu phí. | Tách tỷ giá, phí dịch vụ và thuế; hoàn/điều chỉnh khoản thu sai. |
| Báo giá hết hạn nhưng vẫn được chấp nhận. | Không kiểm tra thời hạn hiệu lực. | Từ chối chốt theo giá cũ; lấy báo giá mới và xác nhận lại. |
| Giao dịch đã chấp nhận nhưng bị tạo lại sau timeout. | Không nhận diện retry. | Tra cứu mã yêu cầu/mã báo giá; giữ một lần ghi Nợ/Ghi Có và một mã giao dịch. |
| Hai giao dịch độc lập bị coi là trùng. | Dùng tài khoản/số tiền/cặp tiền thay cho mã yêu cầu. | Tách theo chỉ thị và báo giá riêng; xử lý từng giao dịch. |
| Vị thế ngoại tệ vượt giới hạn sau nhiều giao dịch. | Không kiểm tra cộng dồn hoặc cập nhật vị thế chậm. | Dừng giao dịch vượt hạn mức, báo cấp có thẩm quyền và đối chiếu các giao dịch đang chờ. |
| Số tiền ghi sổ khác số tiền giao nhận. | Phí, ngày giá trị, tỷ giá hoặc clearing không khớp. | Đối chiếu xác nhận giao dịch, tài khoản Nostro và chứng từ thanh toán. |

## 15. Đối soát cuối ngày

Đối soát ngoại hối cần nối bảng giá, báo giá thỏa thuận, giao dịch đã chấp nhận, tài khoản khách hàng, vị thế ngoại tệ và khoản thanh toán.

| Nhóm dữ liệu | Nội dung cần đối chiếu |
|---|---|
| Bảng giá | Cặp tiền, bid/ask, phiên bản, thời điểm hiệu lực, phân khúc và kênh. |
| Báo giá riêng | Mã báo giá, khách hàng, số tiền, chiều, tỷ giá, thời hạn và cấp phê duyệt. |
| Chấp nhận | Thời điểm khách hàng xác nhận, nội dung đã chấp nhận và mã giao dịch. |
| Tài khoản khách hàng | Số tiền ghi Nợ/Ghi Có ở từng đồng tiền, phí và số dư trước/sau. |
| Sổ cái/vị thế | Tài khoản ngoại tệ, tài khoản đối ứng, vị thế mở, giá vốn và chênh lệch. |
| Thanh toán | Nostro/Vostro, số tiền, đồng tiền, ngày giá trị và trạng thái quyết toán. |
| Hạn mức | Hạn mức khách hàng, dealer, vị thế, số đã sử dụng và phần còn lại. |
| Hủy/điều chỉnh | Mã giao dịch gốc, lý do, bút toán đảo/hoàn và phê duyệt. |

Các sai lệch thường gặp:

- Giao dịch dùng sai phiên bản bảng giá: kiểm tra thời điểm chấp nhận và hiệu lực của từng phiên bản.
- Giao dịch thỏa thuận không có bằng chứng chấp nhận: không coi báo giá là giao dịch đã chốt.
- Giao dịch đã chấp nhận nhưng chưa ghi Nợ/Ghi Có đủ hai đồng tiền: theo dõi nghĩa vụ còn lại và trạng thái thanh toán.
- Tài khoản khách hàng đã ghi Nợ nhưng Nostro chưa biến động: kiểm tra tài khoản trung gian và ngày giá trị; không ghi Nợ lần hai.
- Vị thế ngoại tệ không khớp tổng giao dịch: đối chiếu giao dịch chờ, giao dịch đối ứng, hủy/đảo và đánh giá lại.
- Phí bị ghi trùng hoặc spread bị tính thêm thành phí: kiểm tra biểu phí và xác nhận giao dịch.
- Retry cùng mã báo giá tạo hai giao dịch: xác định bút toán trùng và thực hiện điều chỉnh có tham chiếu.
- Hai giao dịch riêng bị gộp: tách theo mã yêu cầu/báo giá và đối chiếu số tiền từng giao dịch.

Giao dịch chưa rõ kết quả cần có mã yêu cầu, mã báo giá, mã giao dịch, cặp tiền, số tiền từng đồng tiền, tỷ giá đã khóa hay chưa, trạng thái ghi Nợ/Ghi Có, vị thế liên quan, ngày giá trị, người phụ trách và thời hạn tra soát.

## 16. Yêu cầu khi tải giao dịch cao

Trong giờ thị trường biến động, nhiều khách hàng có thể yêu cầu báo giá cùng lúc và cùng một khách hàng có thể gửi lại yêu cầu do timeout. Ngân hàng phải giữ đúng giá đã cam kết, kiểm soát vị thế và tránh ghi nhận giao dịch trùng.

**Độ trễ:** đo riêng thời gian lấy giá tham chiếu, tính bid/ask, tạo báo giá, kiểm tra hạn mức, phê duyệt, khóa giá và ghi nhận giao dịch. Có thể đặt mục tiêu tham khảo p95 trong 2 giây và p99 trong 5 giây cho báo giá nội bộ ở tải thiết kế; ngưỡng chính thức phải theo cặp tiền, kênh và SLA đã thống nhất. Giá trả về phải có thời điểm và thời hạn hiệu lực rõ.

**Tính đúng của giá:** mỗi báo giá phải gắn với đúng phiên bản nguồn giá, cặp tiền, chiều, số tiền, ngày giá trị và thời hạn. Không dùng dữ liệu lưu đệm đã hết hạn. Nếu thị trường thay đổi trước khi khách hàng chấp nhận và báo giá không còn hiệu lực, phải báo giá lại; nếu khách hàng đã chấp nhận đúng hạn, giữ nguyên giá theo cam kết.

**Tính đúng số dư:** giao dịch chỉ được ghi Nợ/Ghi Có một lần cho mỗi đồng tiền. Khoản giữ phải đúng số tiền đối ứng và phí; khi hạch toán, không trừ lần hai. Nếu nhiều giao dịch độc lập cùng tài khoản, kiểm tra số dư và hạn mức cộng dồn.

**Tính đúng vị thế và phê duyệt:** vị thế ngoại tệ phải cập nhật theo giao dịch đã chấp nhận và trạng thái thanh toán; không bỏ sót giao dịch đang chờ. Khi vượt giới hạn, dừng chốt hoặc yêu cầu phê duyệt đúng cấp; không cho phép nhân viên tự nới hạn mức.

**Retry và giao dịch chưa rõ:** cùng mã yêu cầu/mã báo giá và cùng nội dung phải trả cùng mã giao dịch/trạng thái; không báo giá mới hoặc ghi sổ lần hai. Hai mã yêu cầu độc lập là hai giao dịch và phải cộng dồn hạn mức/vị thế. Khi timeout sau chấp nhận, tra cứu giao dịch gốc trước khi thử lại.

**Đối soát sau cao điểm:** tổng hợp báo giá hết hạn, báo giá đã chấp nhận chưa tất toán, giao dịch ghi Nợ một đồng tiền nhưng chưa hoàn tất đồng tiền còn lại, vị thế gần/vượt giới hạn, giao dịch retry nghi trùng và phí chưa khớp. Mỗi ngoại lệ phải có người phụ trách, số tiền, đồng tiền và thời hạn xử lý.

## 17. Ví dụ tổng hợp: khách hàng mua USD theo báo giá thỏa thuận

Khách hàng doanh nghiệp A cần mua 100.000 USD để thanh toán cho đối tác. Bảng niêm yết USD/VND của ngân hàng tại thời điểm yêu cầu là bid 24.900 và ask 25.100. A đủ điều kiện xin báo giá riêng. Dealer đưa ra tỷ giá bán thỏa thuận 25.060 VND/USD, có hiệu lực 30 giây, với điều kiện thanh toán trong ngày. Mức giá được cấp có thẩm quyền phê duyệt theo giới hạn.

1. **Tiếp nhận yêu cầu:** ngân hàng xác minh A, tài khoản nguồn VND, hồ sơ/mục đích mua ngoại tệ, số tiền 100.000 USD và ngày giá trị.
2. **Tạo báo giá:** dealer lấy giá tham chiếu hiện hành, xác định chiều ngân hàng bán USD, tạo báo giá 25.060 VND/USD và gắn mã Q-1001.
3. **Phê duyệt:** hệ thống kiểm tra mức giá so với biên độ và hạn mức dealer/vị thế; cấp có thẩm quyền phê duyệt nếu thuộc ngưỡng phải duyệt.
4. **Khách hàng chấp nhận:** A xác nhận Q-1001 trong thời hạn 30 giây. Ngân hàng khóa giá và tạo giao dịch FX-9001.
5. **Tính số tiền VND:** 100.000 × 25.060 = 2.506.000.000 VND. Nếu phí riêng là 100.000 VND, tổng ghi Nợ VND là 2.506.100.000 VND.
6. **Ghi sổ khách hàng:** ghi Nợ tài khoản VND 2.506.000.000 VND cho giao dịch mua USD và ghi Có tài khoản USD 100.000 USD; phí 100.000 VND được ghi nhận riêng.
7. **Thanh toán và vị thế:** ngân hàng cập nhật vị thế USD, theo dõi nghĩa vụ giao USD và đối chiếu tài khoản thanh toán/đại lý theo ngày giá trị.
8. **Xác nhận:** khách hàng nhận xác nhận có mã FX-9001, cặp tiền, chiều mua, tỷ giá, số tiền hai đồng tiền, phí, ngày giá trị và trạng thái.
9. **Retry:** nếu ứng dụng gửi lại cùng yêu cầu Q-1001 sau timeout, ngân hàng trả FX-9001 và trạng thái hiện có; không ghi Nợ VND hoặc ghi Có USD lần hai.
10. **Giao dịch độc lập:** nếu A chủ động yêu cầu mua thêm 100.000 USD bằng báo giá/mã yêu cầu mới, ngân hàng kiểm tra lại giá, số dư, hạn mức và vị thế; tổng giao dịch là 200.000 USD nếu cả hai được chấp nhận.

Nếu A chấp nhận sau khi Q-1001 hết hạn, ngân hàng phải lấy báo giá mới. Không được tự động dùng 25.060 VND/USD sau thời hạn nếu không có thỏa thuận gia hạn hợp lệ.

## 18. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| FX-003-01 | Khách hàng bán USD và nhận VND theo bảng giá niêm yết. | Dùng tỷ giá mua USD/VND; ghi Nợ USD và ghi Có VND đúng số tiền. |
| FX-003-02 | Khách hàng mua USD và trả VND theo bảng giá niêm yết. | Dùng tỷ giá bán USD/VND; ghi Nợ VND và ghi Có USD đúng số tiền. |
| FX-003-03 | Cùng cặp tiền có bid và ask. | Bid thấp hơn ask theo quy ước; spread và mid được tính đúng, cùng đơn vị. |
| FX-003-04 | Khách hàng giao dịch ở phân khúc/kênh khác nhau. | Chọn đúng bảng giá theo phân khúc, loại giao dịch và kênh đã công bố. |
| FX-003-05 | Số tiền thuộc bậc giá khác nhau. | Áp dụng đúng ngưỡng/bậc giá; lưu căn cứ lựa chọn mức giá. |
| FX-003-06 | Bảng giá được cập nhật trong ngày. | Lưu phiên bản và thời điểm hiệu lực; giao dịch đã khóa giá không bị đổi ngược. |
| FX-003-07 | Kênh gửi yêu cầu với giá lưu đệm đã hết hạn. | Không cho chốt theo giá hết hạn; lấy giá mới và yêu cầu khách hàng xác nhận. |
| FX-003-08 | Khách hàng yêu cầu báo giá thỏa thuận. | Báo giá gắn đúng khách hàng, cặp tiền, chiều, số tiền, ngày giá trị, thời hạn và người báo. |
| FX-003-09 | Báo giá tham khảo được hiển thị. | Không ghi nhận là cam kết giá; cần báo giá chắc chắn theo quy trình trước khi chốt. |
| FX-003-10 | Khách hàng chấp nhận báo giá chắc chắn đúng hạn. | Khóa đúng tỷ giá, tạo mã giao dịch và giữ nguyên giá theo điều kiện đã chấp nhận. |
| FX-003-11 | Khách hàng chấp nhận sau khi báo giá hết hạn. | Từ chối giá cũ; phát hành báo giá mới và yêu cầu xác nhận lại. |
| FX-003-12 | Tỷ giá thỏa thuận vượt biên độ hoặc thẩm quyền dealer. | Chuyển phê duyệt đúng cấp; chưa chốt/hạch toán khi chưa đủ phê duyệt. |
| FX-003-13 | Giao dịch có phí dịch vụ riêng. | Tách tỷ giá/spread khỏi phí/thuế; tổng ghi Nợ/Ghi Có đúng và chứng từ thể hiện riêng. |
| FX-003-14 | Đảo chiều cặp tiền A/B sang B/A. | Đảo đúng bid/ask bằng nghịch đảo chéo; không đảo sai thứ tự giá. |
| FX-003-15 | Tính tỷ giá chéo từ hai cặp tiền. | Lưu cặp cấu thành, chiều bid/ask, nguồn và thời điểm; tính đúng tỷ giá cuối. |
| FX-003-16 | Giao dịch có ngày giá trị khác giao ngay. | Áp dụng đúng giá/điểm kỳ hạn theo ngày giá trị; xác nhận nghĩa vụ hai đồng tiền. |
| FX-003-17 | Khách hàng gửi lại cùng yêu cầu sau timeout. | Trả cùng mã giao dịch/trạng thái; không ghi Nợ/Ghi Có hoặc thu phí lần hai. |
| FX-003-18 | Khách hàng thực hiện hai giao dịch FX riêng cùng cặp tiền và số tiền. | Hai mã giao dịch độc lập; kiểm tra số dư, hạn mức và vị thế cộng dồn. |
| FX-003-19 | Nhiều giao dịch cùng lúc làm vị thế tiến gần/vượt giới hạn. | Cập nhật vị thế kịp thời; chặn hoặc yêu cầu phê duyệt theo hạn mức, không tự nới giới hạn. |
| FX-003-20 | Giao dịch đã khóa giá nhưng một đồng tiền chưa được thanh toán. | Theo dõi nghĩa vụ, khoản giữ, trạng thái và ngày giá trị; không báo hoàn tất khi chưa đủ điều kiện. |
| FX-003-21 | Đối soát cuối ngày bảng giá, báo giá, sổ phụ và vị thế. | Khớp mã báo giá/giao dịch, tỷ giá, số tiền hai đồng tiền, phí, bút toán, Nostro và vị thế. |
| FX-003-22 | Tải giao dịch đạt mức thiết kế. | Đạt p95/p99 đã thống nhất; không dùng giá hết hạn, ghi sổ trùng hoặc vượt hạn mức. |

Khi nghiệm thu, phải kiểm tra cả hai chiều mua/bán, bảng giá nhiều phân khúc, cập nhật giá, báo giá thỏa thuận, hết hạn, phê duyệt ngoại lệ, phí riêng, tỷ giá chéo, ngày giá trị, retry và giao dịch độc lập. Cần đối chiếu số tiền ở cả hai đồng tiền, phí, số dư tài khoản, vị thế và chứng từ; chỉ kiểm tra con số tỷ giá hiển thị là chưa đủ.

## 19. Thuật ngữ nghiệp vụ

- **Cặp tiền (currency pair):** hai đồng tiền được biểu thị theo dạng A/B.
- **Đồng tiền cơ sở (base currency):** đồng tiền đứng trước trong cặp tiền.
- **Đồng tiền định giá (quote currency):** đồng tiền đứng sau trong cặp tiền.
- **Tỷ giá mua (bid):** mức giá ngân hàng mua đồng tiền cơ sở và trả đồng tiền định giá.
- **Tỷ giá bán (ask/offer):** mức giá ngân hàng bán đồng tiền cơ sở và nhận đồng tiền định giá.
- **Spread:** khoảng cách giữa tỷ giá bán và tỷ giá mua.
- **Mid-rate:** mức giá giữa bid và ask, thường dùng làm tham chiếu, không mặc nhiên là giá thực hiện.
- **Tỷ giá niêm yết:** tỷ giá ngân hàng công bố theo phân khúc, kênh, loại giao dịch hoặc ngưỡng số tiền.
- **Tỷ giá thỏa thuận:** tỷ giá riêng được ngân hàng và khách hàng chấp nhận cho giao dịch cụ thể.
- **Báo giá tham khảo (indicative):** giá ước tính chưa phải cam kết thực hiện.
- **Báo giá chắc chắn (firm quote):** báo giá có thể thực hiện trong thời hạn và điều kiện xác định.
- **Tỷ giá chéo (cross rate):** tỷ giá được tính từ hai hoặc nhiều cặp tiền có đồng tiền trung gian.
- **Ngày giá trị (value date):** ngày hiệu lực thanh toán/giao nhận ngoại tệ.
- **Điểm kỳ hạn (forward points):** phần điều chỉnh vào tỷ giá giao ngay cho giao dịch có ngày giá trị tương lai.
- **Vị thế ngoại tệ:** trạng thái tài sản/nợ hoặc cam kết ngoại tệ của ngân hàng theo từng đồng tiền.
- **Khóa giá:** xác nhận tỷ giá áp dụng cho giao dịch sau khi khách hàng chấp nhận báo giá hợp lệ.

Tỷ giá, nguồn giá, spread, phí, hạn mức, thẩm quyền và điều kiện giao dịch phải căn cứ chính sách, hợp đồng và quy định đang có hiệu lực. Nguyên tắc xuyên suốt là xác định đúng chiều mua/bán, sử dụng đúng giá còn hiệu lực, tách spread khỏi phí riêng, khóa giá theo xác nhận hợp lệ, kiểm soát vị thế và hạn mức, đồng thời bảo đảm một yêu cầu retry chỉ tạo một giao dịch tài chính.
