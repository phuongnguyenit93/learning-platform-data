# Điều chỉnh số tiền tất toán khi khách hàng thanh toán muộn

## 1. Bản chất nghiệp vụ

Số tiền tất toán là tổng nghĩa vụ khách hàng phải thanh toán để chấm dứt khoản vay tại một ngày giá trị cụ thể. Số tiền này không phải một con số cố định cho mọi ngày. Khi khách hàng thanh toán muộn hơn ngày dự kiến trên báo giá, dư nợ và lãi phát sinh có thể thay đổi; phí, khoản quá hạn, tiền đã nhận và các khoản được miễn/giảm cũng phải được tính lại theo hợp đồng.

Một báo giá tất toán luôn gắn với:

- Khoản vay và khách hàng cụ thể.
- Ngày lập báo giá.
- Ngày giá trị dự kiến dùng để tính số tiền tất toán.
- Các thành phần nghĩa vụ tại ngày giá trị đó.
- Thời hạn hiệu lực của báo giá.
- Phương thức và tài khoản nhận tiền.
- Điều kiện để ngân hàng xác nhận khoản vay đã tất toán.

Nếu báo giá được lập cho ngày 30/06 nhưng tiền chỉ có ngày giá trị 02/07, ngân hàng phải xác định lại lãi đến ngày 02/07. Tuy nhiên, nếu tiền đã được nhận đúng ngày giá trị 30/06 và việc ghi sổ nội bộ bị chậm đến 02/07, không tự động tính thêm lãi chỉ vì thời điểm hạch toán muộn. Ngày giá trị thanh toán phải được xác định theo chứng từ, quy định tài khoản và hợp đồng.

Phải phân biệt ba mốc:

1. **Ngày khách hàng khởi tạo thanh toán:** thời điểm khách bấm xác nhận hoặc gửi lệnh.
2. **Ngày ngân hàng nhận/ghi nhận tiền:** thời điểm tiền vào tài khoản hoặc được ngân hàng thụ hưởng xác nhận.
3. **Ngày giá trị thanh toán:** ngày được công nhận để giảm nghĩa vụ theo hợp đồng và quy định áp dụng.

Không lấy ngày khởi tạo lệnh thay cho ngày giá trị nếu tiền chưa thực sự được nhận hoặc chưa đủ căn cứ công nhận. Cũng không dùng ngày hạch toán nội bộ muộn hơn để thu thêm lãi nếu ngày giá trị đã được xác nhận sớm hơn.

Bài này tập trung vào việc cập nhật báo giá tất toán khi ngày thanh toán thay đổi, cách tính lãi phát sinh thêm, phí trả trước, khoản quá hạn, tiền đã thu, tất toán một phần, đóng khoản vay, giải chấp và đối soát. Các tỷ lệ và số tiền là giả định đào tạo; hợp đồng tín dụng, biểu phí, điều khoản ngày giá trị và chính sách kế toán của ngân hàng quyết định cách xử lý thực tế.

## 2. Thành phần số tiền tất toán

### 2.1. Công thức tổng quát

Tại ngày giá trị tất toán:

\[
\begin{aligned}
\text{Số tiền tất toán} ={}&
\text{Dư nợ gốc còn lại}\\
&+\text{Lãi trong hạn tích lũy đến ngày giá trị}\\
&+\text{Lãi quá hạn/lãi chậm trả hợp lệ}\\
&+\text{Phí đến hạn chưa thu}\\
&+\text{Phí trả nợ trước hạn (nếu có)}\\
&+\text{Chi phí hợp lệ khác}\\
&-\text{Khoản tiền đã nhận nhưng chưa phản ánh trong số dư thành phần, nếu được công nhận}\\
&-\text{Khoản miễn/giảm/hoàn hợp lệ}
\end{aligned}
\]

Mỗi thành phần phải có căn cứ và kỳ tính riêng. Không gộp mọi khoản vào dư nợ gốc hoặc lấy tổng tiền đã trích làm số tiền trả gốc.

Nếu dư nợ gốc, lãi phải thu và phí phải thu đã được cập nhật sau các khoản thanh toán trước đó, không trừ các khoản đã phân bổ thêm lần nữa. Chỉ trừ khoản tiền đã nhận nhưng chưa được phản ánh trong số dư thành phần và được công nhận làm giảm nghĩa vụ tại ngày giá trị.

### 2.2. Các thành phần cần xác định

| Thành phần | Ý nghĩa | Căn cứ |
|---|---|---|
| Dư nợ gốc | Phần gốc đã giải ngân còn phải trả tại ngày giá trị | Sổ khoản vay và khế ước nhận nợ |
| Lãi trong hạn | Lãi phát sinh trên gốc trong hạn từ sau ngày tính lãi gần nhất đến ngày giá trị tất toán | Hợp đồng, lãi suất, ngày giá trị |
| Lãi quá hạn | Lãi tính trên phần gốc quá hạn theo điều khoản và quy định áp dụng | Lịch đến hạn, trạng thái quá hạn |
| Lãi chậm trả trên lãi | Khoản phát sinh trên lãi đến hạn chưa thanh toán nếu hợp đồng/quy định cho phép | Điều khoản riêng |
| Phí quản lý/dịch vụ | Phí đã phát sinh, đến hạn nhưng chưa thu | Biểu phí và hợp đồng |
| Phí trả nợ trước hạn | Phí khi khách tất toán trước thời hạn nếu có thỏa thuận | Điều khoản trả trước |
| Chi phí xử lý hợp lệ | Chi phí được phép thu và có chứng từ | Hợp đồng, căn cứ và chứng từ |
| Khoản đã thanh toán | Tiền đã nhận và được phân bổ vào nghĩa vụ | Sao kê và sổ phân bổ |
| Khoản miễn/giảm | Phần nghĩa vụ được cấp có thẩm quyền miễn/giảm | Quyết định/phụ lục |
| Khoản hoàn/bù trừ | Tiền thừa hoặc khoản được hoàn theo thỏa thuận | Chứng từ hoàn/bù trừ |

### 2.3. Không tính trùng lãi

Nếu báo giá đã bao gồm lãi từ 01/06 đến hết 29/06 cho ngày giá trị 30/06, khi cập nhật sang ngày 02/07 chỉ cộng phần lãi của khoảng ngày tăng thêm từ 30/06 đến 02/07. Không tính lại toàn bộ lãi từ 01/06 rồi cộng thêm khoản lãi cũ lần nữa.

Nếu hệ thống đã ghi nhận lãi phải thu theo ngày, báo giá tất toán phải lấy số dư lãi còn phải trả đến ngày giá trị. Nếu dùng công thức tính lại, phải đối chiếu với số lãi đã ghi nhận để tránh cộng trùng.

### 2.4. Không tự cộng lãi vào gốc

Lãi tích lũy chưa thanh toán vẫn là nghĩa vụ lãi riêng. Chỉ cộng vào dư nợ gốc nếu có thỏa thuận vốn hóa hợp lệ và bút toán chuyển đổi tương ứng. Việc khách hàng thanh toán muộn hơn ngày báo giá không tự tạo căn cứ vốn hóa lãi.

## 3. Hồ sơ khoản vay mẫu

### 3.1. Thông tin khoản vay

Ngân hàng cấp cho Công ty TNHH Hưng Phát khoản vay vốn lưu động:

| Thuộc tính | Giá trị |
|---|---|
| Mã khách hàng | CUS-HP-055 |
| Mã hợp đồng | HĐTD-2027-055 |
| Mã khoản vay | LN-HP-2027-055 |
| Số tiền gốc ban đầu | 1.000.000.000 VND |
| Dư nợ gốc tại ngày 01/06/2027 | 800.000.000 VND |
| Loại khoản vay | Không quay vòng |
| Lãi suất | 12%/năm, cố định trong ví dụ |
| Cơ sở tính lãi | Actual/365 |
| Ngày trả lãi gần nhất | 01/06/2027 |
| Kỳ tính lãi đang mở | 01/06/2027 đến ngày giá trị thanh toán |
| Phí trả trước hạn | 0,5% trên dư nợ gốc trả trước |
| Phí xử lý tất toán | 500.000 VND, đến hạn tại tất toán |
| Vốn hóa lãi | Không |
| Phương thức thanh toán | Chuyển khoản vào tài khoản thu nợ của ngân hàng |
| Ngày dự kiến tất toán | 30/06/2027 |

Khoản vay không quay vòng. Khi tất toán đủ, dư nợ gốc về 0 và hạn mức rút vốn không được khôi phục. Phí trả trước trong ví dụ được tính trên dư nợ gốc còn lại tại ngày tất toán; nếu hợp đồng thực tế quy định cơ sở khác thì phải dùng đúng điều khoản đó.

### 3.2. Điều khoản liên quan

| Điều khoản | Nội dung giả định |
|---|---|
| Lãi trong hạn | 12%/năm, Actual/365, tính trên dư nợ gốc thực tế |
| Ngày giá trị | Ngày ngân hàng nhận được tiền hợp lệ theo quy định tài khoản và hợp đồng |
| Phí trả trước | 0,5% trên phần gốc trả trước |
| Phí xử lý tất toán | 500.000 VND |
| Hiệu lực báo giá | Đến hết ngày giá trị ghi trên báo giá |
| Thanh toán sau ngày hiệu lực | Ngân hàng lập lại báo giá theo ngày giá trị mới |
| Lãi quá hạn | Chỉ áp dụng nếu nghĩa vụ gốc đã quá hạn theo lịch và đủ điều kiện chuyển quá hạn |
| Vốn hóa lãi | Không được tự động vốn hóa lãi chưa thanh toán |
| Hoàn tất tất toán | Sau khi tiền nhận đủ, phân bổ hết nghĩa vụ, dư nợ và khoản phải thu liên quan về 0 |

### 3.3. Hồ sơ báo giá lần đầu

Ngày 28/06/2027, khách hàng yêu cầu tất toán vào ngày 30/06/2027. Ngân hàng lập báo giá PAY-HP-20270628-01:

| Thành phần | Cơ sở tính | Số tiền |
|---|---|---:|
| Dư nợ gốc | Số dư gốc còn lại | 800.000.000 |
| Lãi trong hạn | 800 triệu × 12% × 29/365 | 7.627.397 |
| Phí trả trước | 800 triệu × 0,5% | 4.000.000 |
| Phí xử lý tất toán | Mức cố định | 500.000 |
| Lãi quá hạn | Không có | 0 |
| **Tổng tất toán đến 30/06** | | **812.127.397** |

Báo giá có hiệu lực đến hết ngày 30/06/2027 và giả định khách hàng thanh toán đủ vào ngày giá trị đó. Số lãi 29 ngày được tính theo khoảng nửa mở từ 01/06 đến 30/06: tính ngày đầu, không tính ngày cuối.

### 3.4. Hồ sơ phải lưu

- Hợp đồng tín dụng và phụ lục về lãi/phí trả trước.
- Khế ước nhận nợ và lịch trả nợ.
- Sổ dư nợ gốc tại thời điểm lập báo giá.
- Bản ghi lãi suất và cơ sở tính lãi.
- Báo giá tất toán có ngày giá trị và thời hạn hiệu lực.
- Bảng tính từng thành phần gốc, lãi, phí và khoản điều chỉnh.
- Thông báo và xác nhận của khách hàng.
- Chứng từ chuyển tiền, sao kê và ngày giá trị.
- Bút toán thu, phân bổ, điều chỉnh và đóng khoản vay.

## 4. Vì sao số tiền tất toán thay đổi khi thanh toán muộn

### 4.1. Lãi tiếp tục phát sinh trên gốc

Khi báo giá có ngày giá trị 30/06 nhưng khách thanh toán ngày 02/07, dư nợ gốc 800 triệu vẫn tồn tại trong khoảng thời gian bổ sung nếu chưa có ngày giá trị thanh toán sớm hơn được công nhận. Lãi tiếp tục phát sinh theo hợp đồng.

Với lãi suất 12%/năm, Actual/365:

\[
\text{Lãi 2 ngày bổ sung}
= 800.000.000 \times 12\% \times \frac{2}{365}
\]

Khi làm tròn tổng lãi đến ngày giá trị mới, lãi 31 ngày từ 01/06 đến 02/07 là:

\[
\text{Lãi 31 ngày}
= 800.000.000 \times 12\% \times \frac{31}{365}
= 8.153.425\text{ VND}
\]

Lãi đã tính trong báo giá đến 30/06 là 7.627.397 VND. Phần tăng theo chênh lệch số lãi đã làm tròn ở cấp kỳ là 526.028 VND.

Không làm tròn riêng phần lãi hai ngày rồi cộng nếu chính sách quy định làm tròn trên tổng lãi đến ngày giá trị. Nếu ngân hàng làm tròn theo ngày, phải áp dụng nhất quán theo chính sách và hợp đồng; số chênh lệch một vài đồng phải được giải thích bằng quy tắc làm tròn.

### 4.2. Phí trả trước có thể giữ nguyên hoặc thay đổi

Trong ví dụ, phí trả trước bằng 0,5% dư nợ gốc trả trước. Nếu dư nợ gốc không thay đổi trong hai ngày bổ sung, phí vẫn là 4 triệu.

Nếu hợp đồng tính phí theo:

- Dư nợ gốc tại ngày tất toán: tính lại trên dư nợ tại ngày giá trị mới.
- Số tiền trả trước: tính trên phần gốc thực trả tại ngày đó.
- Tỷ lệ theo thời gian còn lại: phải xác định thời hạn còn lại tại ngày giá trị mới.
- Mức phí cố định: giữ nguyên theo biểu phí có hiệu lực.

Không mặc định phí trả trước tăng theo số ngày chậm. Chỉ điều chỉnh nếu cơ sở tính phí hoặc mức phí thay đổi theo hợp đồng/biểu phí có hiệu lực.

### 4.3. Phí xử lý và chi phí khác

Phí xử lý tất toán 500.000 VND trong ví dụ là khoản cố định. Việc báo giá hết hiệu lực không làm phát sinh thêm một khoản phí xử lý mới nếu hợp đồng không quy định. Nếu biểu phí thay đổi giữa hai ngày, phải xác định phiên bản biểu phí và quy tắc chuyển tiếp được áp dụng.

### 4.4. Lãi quá hạn không tự phát sinh chỉ vì báo giá hết hạn

Báo giá tất toán hết hiệu lực và khoản vay chuyển quá hạn là hai sự kiện khác nhau.

- Nếu khoản vay vẫn trong hạn và khách chỉ thanh toán muộn hơn ngày dự kiến tất toán, phần lãi bổ sung thường là lãi trong hạn trên dư nợ theo điều khoản.
- Nếu ngày đến hạn gốc đã qua và phần gốc chưa được trả, có thể phát sinh lãi quá hạn trên phần gốc quá hạn theo hợp đồng và quy định áp dụng.
- Nếu lãi đến hạn chưa thanh toán, chỉ tính lãi chậm trả trên lãi khi có căn cứ riêng.

Không áp dụng lãi quá hạn trên toàn bộ dư nợ chỉ vì khách không thanh toán trong thời hạn báo giá. Phải xác định ngày đến hạn gốc, phần gốc quá hạn và điều khoản chuyển quá hạn.

## 5. Tính lại báo giá theo ngày giá trị mới

### 5.1. Công thức cập nhật

Khi khách thanh toán muộn, ngân hàng lấy số dư tại ngày giá trị mới:

\[
\begin{aligned}
\text{Tất toán mới} ={}&
\text{Gốc còn lại tại ngày giá trị mới}\\
&+\text{Lãi tích lũy đến ngày giá trị mới}\\
&+\text{Lãi quá hạn/lãi chậm trả hợp lệ}\\
&+\text{Phí trả trước tính theo hợp đồng}\\
&+\text{Phí và chi phí còn phải thu}\\
&-\text{Tiền đã nhận chưa phản ánh trong các số dư thành phần}\\
&-\text{Miễn/giảm/hoàn hợp lệ}
\end{aligned}
\]

Nếu chưa có giao dịch gốc hoặc thanh toán nào trong khoảng thời gian chậm, gốc vẫn là 800 triệu. Nếu khách đã trả một phần gốc trong khoảng đó, phải cập nhật gốc trước rồi tính lãi theo từng khoảng ngày.

### 5.2. Báo giá cập nhật ngày 02/07/2027

Khách không chuyển tiền vào ngày 30/06 như báo giá đầu tiên. Ngày 02/07/2027 ngân hàng xác nhận tiền có ngày giá trị 02/07. Lãi được tính lại từ 01/06 đến 02/07 là 31 ngày:

| Thành phần | Cơ sở tính | Số tiền |
|---|---|---:|
| Dư nợ gốc | Số dư gốc còn lại | 800.000.000 |
| Lãi trong hạn | 800 triệu × 12% × 31/365 | 8.153.425 |
| Phí trả trước | 800 triệu × 0,5% | 4.000.000 |
| Phí xử lý tất toán | Mức cố định | 500.000 |
| Lãi quá hạn | Không có căn cứ phát sinh trong ví dụ | 0 |
| **Tổng tất toán đến 02/07** | | **812.653.425** |

Số tiền tăng so với báo giá cũ:

\[
812.653.425 - 812.127.397 = 526.028\text{ VND}
\]

Khoản tăng 526.028 VND là phần lãi bổ sung theo cách làm tròn tổng kỳ. Không thay đổi phí trả trước hoặc phí xử lý vì cơ sở tính và mức phí trong ví dụ không đổi.

### 5.3. Khi khách chuyển thiếu theo báo giá cũ

Nếu khách chỉ chuyển 812.127.397 VND ngày 02/07:

- Ngân hàng ghi nhận số tiền thực nhận theo ngày giá trị được công nhận.
- Nghĩa vụ tất toán tại 02/07 là 812.653.425 VND.
- Phần thiếu là 526.028 VND.
- Không đóng khoản vay hoặc xác nhận tất toán hoàn tất.
- Theo thứ tự phân bổ trong hợp đồng, tiền đã nhận được phân bổ vào các nghĩa vụ; phần thiếu được theo dõi riêng.
- Khách được thông báo số còn phải thanh toán và ngày giá trị dự kiến nếu tiếp tục thanh toán.

Nếu hợp đồng cho phép một khoản thanh toán đủ để chấm dứt gốc nhưng còn phí/lãi nhỏ chưa thu, ngân hàng phải xử lý theo điều khoản và thẩm quyền; không tự tuyên bố tất toán khi vẫn còn nghĩa vụ phải thu.

### 5.4. Khi ngày giá trị được công nhận là 30/06 dù ghi sổ ngày 02/07

Có trường hợp ngân hàng nhận được tiền đúng hạn qua kênh thanh toán nhưng bút toán nội bộ hoặc đối soát liên ngân hàng hoàn tất sau đó. Nếu chứng từ và quy định ngày giá trị xác nhận 30/06:

- Dùng ngày giá trị 30/06 để xác định lãi.
- Không cộng thêm hai ngày lãi chỉ vì bút toán nội bộ tạo ngày 02/07.
- Lưu chứng từ chứng minh ngày giá trị 30/06.
- Đối chiếu ngày hạch toán, ngày giao dịch và ngày giá trị.

Nếu khách chỉ khởi tạo lệnh ngày 30/06 nhưng tiền chỉ được nhận và có ngày giá trị 02/07, không tự lùi ngày giá trị về 30/06.

## 6. Các trường hợp ngày thanh toán khác nhau

| Tình huống | Ngày dùng tính tất toán | Cách xử lý |
|---|---|---|
| Khách trả đúng ngày ghi trên báo giá | Ngày giá trị dự kiến | Dùng số tiền báo giá nếu không có thay đổi khác |
| Khách trả sau ngày báo giá hết hiệu lực | Ngày giá trị mới được công nhận | Tính lại lãi và thành phần thay đổi |
| Khách khởi tạo lệnh trước hạn, tiền vào sau | Theo quy tắc ngày giá trị và bằng chứng thanh toán | Không mặc định ngày khởi tạo là ngày thanh toán |
| Tiền nhận đúng hạn nhưng hạch toán nội bộ muộn | Ngày giá trị được công nhận | Không tính thêm lãi do chậm hạch toán nội bộ |
| Khách trả trước ngày báo giá | Ngày giá trị thực tế | Tính lại lãi giảm theo số ngày và phí theo điều khoản |
| Khách trả một phần trước, phần còn lại sau | Ngày giá trị từng khoản | Tính lãi trên gốc còn lại theo từng khoảng |
| Tiền bị ngân hàng thụ hưởng từ chối | Chưa có ngày thanh toán hợp lệ | Không giảm nghĩa vụ; xử lý lệnh bị trả |
| Tiền đang tra soát | Chưa xác định hiệu lực tài chính | Giữ trạng thái chưa rõ, đối soát trước khi xác nhận |

## 7. Thanh toán một phần trước ngày tất toán

### 7.1. Gốc giảm theo ngày giá trị

Giả sử khách trả trước 200 triệu gốc ngày 25/06, ngân hàng xác nhận ngày giá trị 25/06. Dư nợ gốc giảm từ 800 triệu xuống 600 triệu từ ngày đó. Nếu khách tất toán phần còn lại ngày 02/07:

- Từ 01/06 đến 25/06: tính lãi trên 800 triệu trong 24 ngày.
- Từ 25/06 đến 02/07: tính lãi trên 600 triệu trong 7 ngày.
- Phí trả trước được tính theo phần gốc thực trả và cơ sở trong hợp đồng.
- Số tiền tất toán ngày 02/07 bao gồm 600 triệu gốc còn lại và lãi của hai khoảng.

Không tính lãi 800 triệu cho toàn bộ 31 ngày sau khi đã nhận 200 triệu gốc ngày 25/06.

### 7.2. Ví dụ tính lãi khi trả một phần

\[
\begin{aligned}
\text{Lãi}={}&800.000.000 \times 12\% \times \frac{24}{365}\\
&+600.000.000 \times 12\% \times \frac{7}{365}
\end{aligned}
\]

Theo quy tắc làm tròn tổng lãi ở cuối kỳ, ngân hàng tính trên số chính xác của hai khoảng rồi làm tròn một lần. Phí trả trước 200 triệu có thể là 1 triệu nếu hợp đồng tính 0,5% trên phần gốc trả trước; phần gốc 600 triệu tất toán sau đó có phí riêng theo điều khoản áp dụng cho lần trả này.

### 7.3. Không cộng khoản tiền đang chờ xử lý vào phần gốc đã trả

Nếu khách chuyển 200 triệu nhưng giao dịch đang tra soát, ngân hàng chưa được giảm gốc chỉ dựa trên ảnh chụp lệnh chuyển tiền. Khi xác nhận tiền có hiệu lực, cập nhật ngày giá trị và tính lại lãi. Nếu tiền bị trả về, dư nợ không giảm và báo giá phải được tính lại theo ngày giá trị thanh toán sau đó.

## 8. Phân biệt tất toán trước hạn và xử lý khoản vay quá hạn

### 8.1. Tất toán trước hạn khi khoản vay đang trong hạn

Khi khách chủ động trả toàn bộ dư nợ trước ngày đáo hạn:

- Thu gốc còn lại.
- Thu lãi trong hạn đến ngày giá trị.
- Thu phí trả trước nếu hợp đồng quy định.
- Thu phí và chi phí hợp lệ khác còn phải thu.
- Không áp dụng lãi quá hạn nếu chưa có nghĩa vụ gốc quá hạn.

### 8.2. Tất toán sau ngày đáo hạn

Nếu ngày đáo hạn đã qua và khách chưa trả đủ:

- Xác định phần gốc đến hạn chưa trả.
- Xác định ngày chuyển quá hạn theo hợp đồng và quy định.
- Tính lãi quá hạn trên phần gốc quá hạn.
- Xác định lãi trong hạn trên phần gốc chưa đến hạn nếu còn.
- Xác định lãi chậm trả trên lãi nếu có căn cứ.
- Cộng phí/chi phí được phép thu và trừ khoản đã thanh toán.

Không áp dụng cùng một công thức lãi cho cả phần gốc trong hạn và phần gốc quá hạn nếu hợp đồng quy định mức khác nhau.

### 8.3. Báo giá tất toán trong quá trình thu hồi nợ

Nếu khoản vay đang trong quy trình thu hồi:

- Báo giá phải phản ánh số dư gốc, lãi và chi phí tại ngày giá trị.
- Khoản miễn/giảm hoặc thỏa thuận xử lý nợ phải có phê duyệt và thời hạn hiệu lực.
- Nếu khách thanh toán sau ngày hiệu lực của thỏa thuận, xác định khoản nào còn hiệu lực và khoản nào cần phê duyệt lại.
- Không tự bỏ lãi quá hạn hoặc phí thu hồi khỏi báo giá nếu chưa có quyết định hợp lệ.
- Không dùng báo giá cũ sau khi đã có thay đổi số dư, bút toán hoặc thỏa thuận.

## 9. Quy trình lập và cập nhật báo giá tất toán

| Bước | Nghiệp vụ | Kết quả cần lưu |
|---|---|---|
| 1. Tiếp nhận yêu cầu | Xác minh khách hàng, khoản vay và ngày dự kiến tất toán | Mã yêu cầu, người yêu cầu, ngày dự kiến |
| 2. Chốt ngày giá trị giả định | Xác định ngày dự kiến nhận tiền theo kênh | Ngày giá trị và quy tắc cut-off |
| 3. Lấy dư nợ gốc | Tra cứu số dư gốc sau các khoản giải ngân/thu gốc có hiệu lực | Dư nợ gốc tại mốc tính |
| 4. Tính lãi | Tính lãi đến ngày giá trị theo từng khoảng dư nợ/lãi suất | Bảng tính lãi và số ngày |
| 5. Tính lãi quá hạn | Chỉ tính trên nghĩa vụ đã chuyển quá hạn theo căn cứ | Phần gốc/lãi quá hạn và kỳ |
| 6. Tính phí | Phí trả trước, phí xử lý và phí khác theo hợp đồng | Cơ sở tính và biểu phí |
| 7. Trừ khoản đã thu | Trừ tiền đã nhận và phân bổ hợp lệ | Mã giao dịch và chi tiết phân bổ |
| 8. Áp dụng miễn/giảm | Kiểm tra quyết định còn hiệu lực | Mã phê duyệt và số tiền điều chỉnh |
| 9. Kiểm tra độc lập | Kiểm tra số dư, ngày, công thức và thẩm quyền | Người lập/người kiểm soát |
| 10. Phát hành báo giá | Ghi ngày lập, ngày giá trị, ngày hết hiệu lực và số tiền | Mã báo giá, phiên bản |
| 11. Theo dõi thanh toán | Tra cứu tiền nhận, ngày giá trị và số tiền thực nhận | Chứng từ và trạng thái |
| 12. Cập nhật nếu muộn | Tính lại các thành phần theo ngày giá trị mới | Báo giá mới và liên kết báo giá cũ |
| 13. Phân bổ và tất toán | Thu, phân bổ, kiểm tra số dư về 0 | Bút toán và trạng thái khoản vay |
| 14. Đóng hồ sơ | Phát hành xác nhận, xử lý tài sản bảo đảm theo điều kiện | Xác nhận tất toán và chứng từ giải chấp |

## 10. Trạng thái báo giá và khoản vay

### 10.1. Trạng thái báo giá

| Trạng thái | Ý nghĩa | Xử lý |
|---|---|---|
| Đang lập | Đang lấy số dư và tính các thành phần | Chưa gửi khách |
| Chờ kiểm soát | Chờ người có thẩm quyền kiểm tra | Chưa phát hành |
| Đã phát hành | Báo giá đã gửi khách, có ngày hiệu lực | Theo dõi thanh toán |
| Đã hết hiệu lực | Đã qua ngày hiệu lực mà chưa có thanh toán hợp lệ | Lập lại báo giá nếu khách tiếp tục |
| Đã thay thế | Có báo giá mới thay cho phiên bản cũ | Liên kết hai phiên bản |
| Đã thanh toán đủ | Tiền đã nhận đủ theo ngày giá trị và được phân bổ | Chờ xác nhận số dư về 0 |
| Đã hủy | Yêu cầu tất toán bị hủy hợp lệ | Theo dõi khoản vay bình thường |

### 10.2. Trạng thái khoản vay

| Trạng thái | Ý nghĩa |
|---|---|
| Đang hoạt động | Còn dư nợ hoặc nghĩa vụ chưa tất toán |
| Chờ tất toán | Có yêu cầu và báo giá tất toán còn hiệu lực |
| Chờ nhận tiền | Khách đang thanh toán, chưa có xác nhận tiền |
| Chờ đối soát | Tiền đã gửi/nhận nhưng kết quả hoặc ngày giá trị chưa rõ |
| Đã nhận một phần | Đã nhận tiền nhưng còn nghĩa vụ |
| Chờ phân bổ | Tiền đã ghi Có nhưng chưa phân bổ hết vào nghĩa vụ |
| Đã trả hết nghĩa vụ | Gốc, lãi, phí và khoản phải thu hợp lệ đều bằng 0 |
| Đã đóng | Hoàn tất bước đóng khoản vay theo quy trình |

Không chuyển khoản vay sang “đã đóng” chỉ vì báo giá đã phát hành hoặc khách hàng đã gửi lệnh chuyển tiền. Cần có tiền nhận hợp lệ, phân bổ thành công và số dư nghĩa vụ bằng 0.

## 11. Bút toán và biến động số dư

Các bút toán dưới đây là ví dụ giản lược. Tài khoản kế toán cụ thể, thời điểm ghi nhận doanh thu và cách xử lý phí phải theo hệ thống tài khoản và chính sách kế toán của ngân hàng.

### 11.1. Ghi nhận lãi phát sinh

Lãi từ 01/06 đến 30/06 là 7.627.397 VND:

| Tài khoản tại ngân hàng | Nợ | Có |
|---|---:|---:|
| Lãi phải thu cho vay | 7.627.397 | |
| Thu nhập lãi cho vay | | 7.627.397 |

Lãi phát sinh làm tăng lãi phải thu, không làm tăng dư nợ gốc.

Nếu ngân hàng đã ghi nhận 7.627.397 VND đến ngày 30/06, phần lãi bổ sung đến ngày giá trị 02/07 là 526.028 VND theo cách làm tròn tổng kỳ. Ghi nhận phần tăng thêm:

| Tài khoản tại ngân hàng | Nợ | Có |
|---|---:|---:|
| Lãi phải thu cho vay | 526.028 | |
| Thu nhập lãi cho vay | | 526.028 |

Tổng lãi phải thu của kỳ tại ngày giá trị 02/07 là 8.153.425 VND. Không ghi nhận lại toàn bộ 8.153.425 VND nếu 7.627.397 VND đã được ghi nhận trước đó.

### 11.2. Ghi nhận phí trả trước và phí xử lý

Khi phí phát sinh/đến hạn theo chính sách:

| Tài khoản tại ngân hàng | Nợ | Có |
|---|---:|---:|
| Phải thu phí trả trước | 4.000.000 | |
| Thu nhập phí hoặc khoản phí chờ phân bổ | | 4.000.000 |
| Phải thu phí xử lý tất toán | 500.000 | |
| Thu nhập phí hoặc khoản phí chờ phân bổ | | 500.000 |

Thời điểm ghi nhận và phân loại phí phải theo chính sách kế toán. Nếu phí chỉ phát sinh khi tất toán thực tế, không ghi nhận sớm khi mới phát hành báo giá.

### 11.3. Thu đủ theo báo giá cập nhật

Ngày 02/07 khách thanh toán đủ 812.653.425 VND:

| Tài khoản tại ngân hàng | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán/tiền nhận từ ngân hàng khác | 812.653.425 | |
| Cho vay khách hàng — dư nợ gốc | | 800.000.000 |
| Lãi phải thu cho vay | | 8.153.425 |
| Phải thu phí trả trước | | 4.000.000 |
| Phải thu phí xử lý tất toán | | 500.000 |
| **Tổng** | **812.653.425** | **812.653.425** |

Sau phân bổ:

- Dư nợ gốc bằng 0.
- Lãi phải thu của kỳ được tất toán.
- Phí phải thu được thu đủ.
- Không còn số dư chờ phân bổ.
- Khoản vay đủ điều kiện chuyển sang bước xác nhận tất toán.

### 11.4. Thu theo báo giá cũ nhưng tiền đến muộn

Nếu ngày 02/07 ngân hàng chỉ nhận 812.127.397 VND theo báo giá cũ:

- Tiền đã nhận được ghi nhận vào tài khoản tiền gửi/tiền nhận.
- Phân bổ theo thứ tự hợp đồng.
- Tổng nghĩa vụ tại ngày giá trị 02/07 là 812.653.425 VND.
- Còn thiếu 526.028 VND nếu các thành phần khác không thay đổi.
- Không ghi giảm gốc hoặc đóng khoản vay nếu số tiền nhận chưa đủ theo quy tắc tất toán.

Nếu thứ tự phân bổ quy định thu lãi/phí trước gốc, số tiền đã nhận có thể làm giảm hết lãi và phí nhưng chưa tất toán hết gốc; phải tính theo đúng thứ tự, không mặc định số tiền thiếu chính là lãi.

### 11.5. Tiền thừa

Nếu khách chuyển 820 triệu trong khi số tiền tất toán là 812.653.425 VND:

- Phân bổ 812.653.425 VND vào nghĩa vụ.
- Phần thừa là 7.346.575 VND.
- Theo dõi khoản tiền thừa/chờ hoàn hoặc chờ chỉ thị bù trừ.
- Chỉ hoàn về tài khoản được xác minh hoặc bù trừ nghĩa vụ khác khi có căn cứ và chấp thuận.
- Không tự ghi phần thừa thành khoản tiền gửi mới hoặc trả trước một khoản vay khác.

### 11.6. Tiền đã nhận nhưng chưa rõ khoản vay

Nếu ngân hàng nhận được tiền nhưng thiếu mã tham chiếu:

| Tài khoản tại ngân hàng | Nợ | Có |
|---|---:|---:|
| Tiền gửi/tiền nhận từ kênh thanh toán | 812.653.425 | |
| Tiền thu nợ chờ phân bổ | | 812.653.425 |

Sau khi xác minh đúng khách hàng, khoản vay và báo giá, phân bổ từ tài khoản chờ vào gốc, lãi và phí. Không ghi Có dư nợ gốc toàn bộ số tiền khi chưa xác định thành phần.

## 12. Phân biệt retry, thanh toán độc lập và giao dịch chưa rõ kết quả

### 12.1. Một lệnh thanh toán bị gửi lại

Khách tạo một lệnh thanh toán 812.653.425 VND với mã PAY-HP-20270702-01. Kênh trả về timeout nên ứng dụng gửi lại cùng mã.

Đây vẫn là một lệnh thanh toán:

- Tra cứu mã gốc và trạng thái tại tài khoản nhận.
- Nếu tiền đã được ghi Có, tiếp tục phân bổ khoản tiền đã nhận; không ghi Có thêm lần nữa.
- Nếu kênh xác nhận chưa thực hiện, có thể gửi lại cùng mã theo quy trình.
- Nếu chưa rõ, giữ trạng thái chờ đối soát; không tạo mã mới cho cùng chỉ thị.

### 12.2. Hai khoản thanh toán hợp lệ độc lập

Nếu khách hàng chủ động tạo hai lệnh khác mã, có xác nhận riêng và hai dòng tiền riêng, đó là hai khoản thanh toán độc lập. Ví dụ khách chuyển 500 triệu vào ngày 01/07 và 312.653.425 VND vào ngày 02/07:

- Khoản thứ nhất được ghi nhận theo ngày giá trị 01/07.
- Ngân hàng phân bổ 500 triệu theo thứ tự hợp đồng và cập nhật dư nợ.
- Tính lãi trên gốc còn lại từ ngày giá trị 01/07 đến ngày nhận khoản thứ hai.
- Khoản thứ hai được phân bổ vào nghĩa vụ còn lại theo báo giá cập nhật.

Không gộp hai lệnh thành một giao dịch nếu cần giữ hai ngày giá trị khác nhau. Không coi retry cùng mã là một khoản thanh toán mới.

### 12.3. Giao dịch chưa rõ kết quả

Khi khách cho biết đã chuyển tiền nhưng ngân hàng chưa xác nhận:

1. Tra cứu mã tham chiếu của lệnh chuyển.
2. Kiểm tra tài khoản nhận và trạng thái tiền vào.
3. Kiểm tra ngày giá trị được công nhận.
4. Kiểm tra sổ khoản vay đã ghi nhận thanh toán chưa.
5. Kiểm tra báo giá có còn hiệu lực tại ngày giá trị không.
6. Nếu tiền đã nhận nhưng chưa phân bổ, xử lý khoản tiền chờ phân bổ.
7. Nếu tiền chưa nhận và giao dịch bị từ chối, yêu cầu thanh toán lại theo báo giá mới.
8. Nếu chưa rõ, không xác nhận tất toán và không tạo bút toán giảm gốc lần hai.

## 13. Hoàn tất tất toán và thu hồi tài sản bảo đảm

### 13.1. Điều kiện xác nhận tất toán

Chỉ xác nhận khoản vay đã tất toán khi:

- Đã nhận đủ tiền theo ngày giá trị được công nhận.
- Tiền đã được phân bổ vào gốc, lãi và phí.
- Dư nợ gốc bằng 0.
- Lãi phải thu bằng 0.
- Phí và chi phí hợp lệ phải thu bằng 0.
- Không còn giao dịch thu/hoàn/điều chỉnh đang chờ có thể làm thay đổi số dư.
- Đối soát tiền, sổ khoản vay và sổ cái đã khớp.

Nếu có số dư thừa, xử lý theo quy trình hoàn/bù trừ; không giữ khoản vay ở trạng thái chưa tất toán chỉ vì còn tiền thừa nếu mọi nghĩa vụ đã được thanh toán, nhưng phải có trạng thái tiền thừa riêng và chưa đóng hoàn toàn hồ sơ nếu quy trình yêu cầu hoàn tiền trước.

### 13.2. Xác nhận tất toán

Thông báo/xác nhận tất toán nên thể hiện:

- Mã khách hàng và mã khoản vay.
- Ngày giá trị tất toán.
- Tổng tiền đã nhận.
- Chi tiết gốc, lãi, phí và khoản điều chỉnh.
- Dư nợ gốc sau tất toán.
- Xác nhận không còn nghĩa vụ trong phạm vi khoản vay đã tất toán.
- Tình trạng tài sản bảo đảm và bước giải chấp tiếp theo nếu có.

Không ghi “không còn nghĩa vụ” nếu vẫn còn phí, lãi, khoản phải thu hoặc nghĩa vụ liên quan chưa được giải quyết.

### 13.3. Giải chấp tài sản bảo đảm

Giải chấp là bước nghiệp vụ riêng sau khi đáp ứng điều kiện giải chấp. Cần kiểm tra:

- Khoản vay đã tất toán theo sổ.
- Các nghĩa vụ khác được bảo đảm bằng cùng tài sản đã được xử lý.
- Không còn phong tỏa hoặc tranh chấp/lệnh ngăn chặn theo hồ sơ.
- Người có thẩm quyền đã phê duyệt giải chấp.
- Chứng từ giải chấp và bàn giao giấy tờ được lập đầy đủ.

Không tự động giải chấp tài sản chỉ vì một báo giá tất toán đã được thanh toán theo số tiền khách tự tính.

## 14. Ngoại lệ và cách xử lý

| Tình huống | Cách xử lý nghiệp vụ | Tác động |
|---|---|---|
| Báo giá hết hiệu lực, chưa nhận tiền | Lập lại theo ngày giá trị mới | Lãi tiếp tục phát sinh theo hợp đồng |
| Tiền đến sau ngày báo giá nhưng ngày giá trị vẫn đúng hạn | Dùng ngày giá trị được công nhận | Không tính lãi do chậm hạch toán nội bộ |
| Khách chỉ khởi tạo lệnh trước hạn, tiền vào sau | Dùng ngày giá trị hợp lệ | Có thể phát sinh thêm lãi |
| Khách trả thiếu theo báo giá cũ | Phân bổ tiền nhận, xác định số thiếu tại ngày giá trị mới | Chưa đóng khoản vay |
| Khách trả thừa | Theo dõi tiền thừa, hoàn/bù trừ có căn cứ | Không tự tăng khoản vay khác |
| Gốc đã trả một phần trước tất toán | Cập nhật gốc theo ngày giá trị và chia khoảng lãi | Lãi kỳ sau tính trên gốc mới |
| Phí trả trước thay đổi theo thời gian còn lại | Tính lại theo điều khoản và biểu phí | Không mặc định giữ phí cũ |
| Khoản vay chuyển quá hạn | Tách gốc quá hạn và tính lãi theo điều khoản | Có thể tăng số tiền tất toán |
| Có quyết định miễn/giảm | Áp dụng trong phạm vi và thời hạn được duyệt | Giảm nghĩa vụ hợp lệ |
| Tiền vào nhưng thiếu mã tham chiếu | Ghi nhận chờ phân bổ, xác minh | Chưa đóng khoản vay |
| Kênh thanh toán timeout | Tra cứu mã và sao kê trước retry | Không thu hai lần |
| Giao dịch bị trả về | Đảo/điều chỉnh theo chứng từ | Nghĩa vụ chưa được tất toán |
| Số dư gốc về 0 nhưng còn phí/lãi | Tiếp tục theo dõi khoản phải thu | Chưa xác nhận tất toán toàn bộ |
| Có khoản tiền thừa | Xác định chủ sở hữu và hướng xử lý | Theo dõi riêng đến khi hoàn/bù trừ |
| Hai lệnh thanh toán độc lập | Ghi nhận theo từng mã và ngày giá trị | Tính lại lãi giữa hai lần nhận tiền |

## 15. Đối soát cuối ngày và kiểm tra số dư

### 15.1. Các nguồn phải đối chiếu

| Nguồn | Nội dung |
|---|---|
| Hợp đồng và phụ lục | Lãi suất, cơ sở ngày, phí trả trước, ngày giá trị và điều kiện tất toán |
| Báo giá tất toán | Ngày lập, ngày giá trị, ngày hết hiệu lực, thành phần và phiên bản |
| Sổ khoản vay | Dư nợ gốc đầu/cuối ngày, giải ngân, thu gốc và điều chỉnh |
| Sổ lãi phải thu | Lãi phát sinh, lãi đã thu, lãi quá hạn và điều chỉnh |
| Sổ phí | Phí trả trước, phí xử lý, miễn/giảm và hoàn |
| Tài khoản tiền gửi/kênh thanh toán | Tiền thực nhận, ngày giá trị, giao dịch bị trả |
| Sổ tiền chờ phân bổ | Tiền nhận chưa xác định khoản vay hoặc chưa phân bổ |
| Sổ cái | Bút toán gốc, lãi, phí, tiền và điều chỉnh |
| Hồ sơ tài sản bảo đảm | Trạng thái giải chấp sau tất toán |

### 15.2. Phương trình dư nợ gốc

\[
\text{Dư nợ gốc cuối ngày}
= \text{Dư nợ đầu ngày}
+ \text{Gốc giải ngân}
- \text{Gốc đã thu}
\pm \text{Điều chỉnh hợp lệ}
\]

Không cộng lãi tích lũy hoặc phí vào gốc nếu không có sự kiện vốn hóa hợp lệ.

### 15.3. Phương trình lãi phải thu

\[
\text{Lãi phải thu cuối ngày}
= \text{Lãi đầu ngày}
+ \text{Lãi phát sinh}
- \text{Lãi đã thu}
- \text{Miễn/giảm/điều chỉnh hợp lệ}
\]

Lãi phát sinh phải được tính theo từng khoảng dư nợ và ngày giá trị. Nếu gốc giảm trong kỳ, phải chia kỳ tại ngày giá trị thu gốc.

### 15.4. Đối chiếu báo giá và tiền thực nhận

So sánh:

- Tổng tiền báo giá tại ngày giá trị.
- Số tiền thực nhận.
- Ngày giá trị được công nhận.
- Gốc, lãi, phí đã phân bổ.
- Số còn thiếu hoặc tiền thừa.
- Phiên bản báo giá đã được dùng.

Nếu tiền thực nhận bằng báo giá cũ nhưng ngày giá trị muộn hơn, phải tính lại số tiền cần thiết. Không tự động đánh dấu đã tất toán chỉ vì số tiền chuyển bằng tổng báo giá trước đó.

### 15.5. Kiểm soát báo giá hết hiệu lực

Cuối ngày, lập danh sách báo giá:

- Đã hết hiệu lực nhưng chưa nhận tiền.
- Đã nhận tiền nhưng chưa đối soát ngày giá trị.
- Đã nhận một phần.
- Đã có báo giá mới thay thế.
- Đã nhận đủ nhưng chưa phân bổ.
- Đã tất toán nhưng còn khoản tiền thừa hoặc hồ sơ giải chấp.

Mỗi báo giá hết hiệu lực phải được liên kết với phiên bản mới nếu khách tiếp tục thanh toán. Không sửa đè báo giá cũ; giữ lại số tiền, ngày giá trị, thời hạn và lý do thay thế để giải thích khiếu nại.

## 16. Tải cao và yêu cầu độ trễ

Vào ngày cuối tháng, ngày đáo hạn hoặc các đợt tất toán hàng loạt, ngân hàng cần:

- Tính báo giá theo đúng ngày giá trị và phiên bản dư nợ.
- Đảm bảo cùng một khoản thanh toán không tạo hai bút toán thu.
- Cập nhật lãi theo ngày giá trị, không theo thời điểm phản hồi của kênh.
- Tách các khoản thanh toán độc lập và giữ riêng từng mã tham chiếu.
- Đối soát báo giá cũ, báo giá mới và tiền thực nhận.
- Không đóng khoản vay khi còn tiền chờ phân bổ hoặc nghĩa vụ chưa rõ.
- Giữ được lịch sử điều chỉnh báo giá và thành phần thay đổi.

Có thể đặt mục tiêu tham chiếu p95 dưới 2 giây cho truy vấn báo giá tất toán và p99 dưới 5 giây cho phản hồi trạng thái thu tiền nội bộ trong điều kiện tải bình thường. Đây là giả định SLA để kiểm thử, không phải chuẩn chung cho mọi ngân hàng. Việc tính báo giá danh mục lớn hoặc đối soát liên ngân hàng cần SLA riêng.

Khi tải cao, tính đúng của dư nợ và ngày giá trị quan trọng hơn phản hồi thành công tức thời. Nếu chưa rõ tiền đã vào hay chưa, giữ trạng thái chờ đối soát; không tự phát hành lệnh thu mới hoặc đóng khoản vay để đáp ứng thời gian phản hồi.

## 17. Tình huống thực hành

### 17.1. Đề bài

Dựa trên hồ sơ HĐTD-2027-055:

1. Dư nợ gốc tại ngày 01/06/2027 là 800.000.000 VND.
2. Lãi suất 12%/năm, Actual/365; ngày trả lãi gần nhất là 01/06/2027.
3. Phí trả trước 0,5% trên dư nợ gốc trả trước.
4. Phí xử lý tất toán là 500.000 VND.
5. Ngày 28/06 ngân hàng lập báo giá cho ngày giá trị 30/06.
6. Khách không thanh toán ngày 30/06; ngân hàng nhận tiền với ngày giá trị 02/07.
7. Không có lãi quá hạn, khoản thu khác, miễn/giảm hoặc thay đổi dư nợ gốc trong khoảng thời gian này.

Yêu cầu:

- Tính lãi trong báo giá ngày 30/06.
- Tính lại lãi và tổng tất toán ngày 02/07.
- Xác định phần tăng so với báo giá cũ.
- Phân biệt ngày khách khởi tạo lệnh, ngày ngân hàng nhận tiền, ngày hạch toán và ngày giá trị.
- Xử lý nếu khách chỉ chuyển số tiền theo báo giá cũ.
- Nêu điều kiện để đóng khoản vay và giải chấp tài sản bảo đảm.

### 17.2. Hướng dẫn tự đối chiếu

Ngày giá trị 30/06:

- Số ngày từ 01/06 đến 30/06 theo khoảng nửa mở: 29 ngày.
- Lãi: 800.000.000 × 12% × 29/365 = 7.627.397 VND.
- Phí trả trước: 4.000.000 VND.
- Phí xử lý: 500.000 VND.
- Tổng: 812.127.397 VND.

Ngày giá trị 02/07:

- Số ngày từ 01/06 đến 02/07: 31 ngày.
- Lãi: 800.000.000 × 12% × 31/365 = 8.153.425 VND.
- Phí trả trước: 4.000.000 VND.
- Phí xử lý: 500.000 VND.
- Tổng: 812.653.425 VND.
- Tăng so với báo giá cũ: 526.028 VND theo cách làm tròn tổng lãi.

Nếu khách chỉ chuyển 812.127.397 VND ngày 02/07, khoản còn thiếu là 526.028 VND theo giả định các thành phần khác không đổi. Chưa xác nhận tất toán cho đến khi nghĩa vụ được thanh toán đủ và đối soát xong.

## 18. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| PAY-01 | Báo giá lập cho ngày giá trị 30/06 | Lưu ngày lập, ngày giá trị, ngày hết hiệu lực và mã báo giá |
| PAY-02 | Gốc 800 triệu, lãi 12%, 29 ngày Actual/365 | Lãi 7.627.397 VND |
| PAY-03 | Phí trả trước 0,5% trên gốc 800 triệu | Phí 4.000.000 VND |
| PAY-04 | Phí xử lý cố định | Phí 500.000 VND theo giả định |
| PAY-05 | Tổng báo giá đến 30/06 | 812.127.397 VND |
| PAY-06 | Thanh toán ngày giá trị 02/07 | Tính lãi 31 ngày, không dùng báo giá cũ |
| PAY-07 | Gốc 800 triệu, lãi 12%, 31 ngày Actual/365 | Lãi 8.153.425 VND |
| PAY-08 | Tổng tất toán đến 02/07 | 812.653.425 VND |
| PAY-09 | So sánh báo giá cũ và mới | Tăng 526.028 VND theo cách làm tròn tổng kỳ |
| PAY-10 | Khách trả theo báo giá cũ vào 02/07 | Còn thiếu 526.028 VND; chưa đóng khoản vay |
| DATE-01 | Khách khởi tạo lệnh 30/06, tiền có ngày giá trị 02/07 | Tính theo ngày giá trị 02/07 |
| DATE-02 | Tiền có ngày giá trị 30/06, hạch toán nội bộ 02/07 | Không tính thêm lãi do chậm hạch toán nội bộ |
| DATE-03 | Giao dịch bị ngân hàng thụ hưởng từ chối | Không giảm nghĩa vụ và không xác nhận tất toán |
| DATE-04 | Giao dịch đang tra soát | Giữ trạng thái chờ đối soát |
| INT-01 | Báo giá hết hiệu lực nhưng khoản vay vẫn trong hạn | Không tự áp dụng lãi quá hạn chỉ vì báo giá hết hiệu lực |
| INT-02 | Gốc đã chuyển quá hạn theo hợp đồng | Tính lãi quá hạn trên đúng phần gốc quá hạn |
| INT-03 | Lãi đến hạn chưa trả | Chỉ tính lãi chậm trả nếu có căn cứ |
| INT-04 | Lãi tích lũy chưa thanh toán | Không tự cộng vào dư nợ gốc |
| FEE-01 | Phí trả trước tính trên gốc còn lại | Tính theo dư nợ tại ngày giá trị mới |
| FEE-02 | Phí cố định và báo giá hết hiệu lực | Không tự phát sinh phí xử lý lần hai |
| FEE-03 | Biểu phí thay đổi | Dùng phiên bản có hiệu lực theo hợp đồng/quy tắc chuyển tiếp |
| BAL-01 | Gốc trả một phần ngày 25/06 | Giảm gốc theo ngày giá trị 25/06 |
| BAL-02 | Gốc giảm giữa kỳ | Chia khoảng tính lãi theo dư nợ trước/sau ngày giá trị |
| BAL-03 | Tiền trả một phần đang tra soát | Chưa giảm gốc cho đến khi xác nhận hiệu lực |
| BAL-04 | Khách chuyển thừa | Theo dõi tiền thừa, hoàn/bù trừ có căn cứ |
| BAL-05 | Khách trả thiếu theo báo giá cũ | Phân bổ tiền nhận và giữ nghĩa vụ còn thiếu |
| IDEM-01 | Retry cùng mã thanh toán | Không ghi nhận tiền vào hoặc phân bổ hai lần |
| IDEM-02 | Hai khoản thanh toán khác mã, khác ngày giá trị | Ghi nhận riêng và tính lãi giữa hai lần |
| IDEM-03 | Timeout sau khi tiền đã ghi Có | Tiếp tục phân bổ tiền đã nhận; không tạo lần thu thứ hai |
| IDEM-04 | Timeout chưa rõ tiền đã vào hay chưa | Chờ đối soát; không đóng khoản vay |
| LED-01 | Ghi nhận lãi phát sinh | Tăng lãi phải thu, không tăng dư nợ gốc |
| LED-02 | Thu đủ báo giá cập nhật | Phân bổ đúng gốc, lãi, phí và tổng Nợ/Có cân bằng |
| LED-03 | Thu theo báo giá cũ nhưng đến muộn | Còn nghĩa vụ thiếu; không xác nhận tất toán |
| LED-04 | Tiền nhận chưa rõ khoản vay | Theo dõi tiền chờ phân bổ |
| LED-05 | Tiền thừa | Theo dõi khoản phải hoàn/bù trừ riêng |
| CLOSE-01 | Gốc, lãi và phí đều bằng 0 | Đủ điều kiện xác nhận hết nghĩa vụ |
| CLOSE-02 | Còn phí/lãi phải thu | Không chuyển khoản vay sang đã đóng |
| CLOSE-03 | Còn giao dịch chưa rõ kết quả | Chờ đối soát trước khi đóng |
| CLOSE-04 | Tài sản bảo đảm còn ràng buộc nghĩa vụ khác | Chưa giải chấp tài sản |
| CLOSE-05 | Tất toán đủ và đủ điều kiện giải chấp | Lập xác nhận và hồ sơ giải chấp đúng thẩm quyền |
| REC-01 | Đối chiếu báo giá và tiền thực nhận | Khớp ngày giá trị, thành phần và số tiền |
| REC-02 | Đối chiếu dư nợ gốc | Đầu kỳ + giải ngân - gốc thu ± điều chỉnh = cuối kỳ |
| REC-03 | Đối chiếu lãi phải thu | Đầu kỳ + lãi phát sinh - lãi thu - điều chỉnh = cuối kỳ |
| REC-04 | Báo giá hết hiệu lực | Giữ phiên bản cũ và liên kết báo giá mới |
| REC-05 | Tiền nhận nhưng chưa phân bổ | Đã phân bổ + chờ phân bổ khớp tiền nhận |
| PERF-01 | Nhiều báo giá tất toán đồng thời | Không dùng sai phiên bản dư nợ hoặc ngày giá trị |
| PERF-02 | Retry hàng loạt | Không tạo bút toán thu trùng |
| PERF-03 | Truy vấn báo giá tải cao | Đạt SLA p95/p99 đã thống nhất, số tiền vẫn chính xác |
| PERF-04 | Giao dịch chưa rõ kết quả khi tải cao | Giữ chờ đối soát; không đánh dấu tất toán giả |

## 19. Kết luận mẫu hồ sơ

Khoản vay LN-HP-2027-055 có dư nợ gốc 800 triệu VND tại ngày 01/06/2027, lãi suất 12%/năm theo Actual/365, phí trả trước 0,5% trên gốc và phí xử lý 500.000 VND. Báo giá lập ngày 28/06 cho ngày giá trị 30/06 là 812.127.397 VND, gồm 800 triệu gốc, 7.627.397 VND lãi, 4 triệu phí trả trước và 500.000 VND phí xử lý.

Khách thanh toán với ngày giá trị 02/07 nên lãi được tính lại trong 31 ngày từ 01/06 đến 02/07, bằng 8.153.425 VND. Tổng tất toán mới là 812.653.425 VND, tăng 526.028 VND so với báo giá cũ. Phí không đổi vì cơ sở và mức phí trong ví dụ không đổi; không phát sinh lãi quá hạn chỉ vì báo giá hết hiệu lực.

Nếu khách chỉ chuyển số tiền theo báo giá cũ, ngân hàng ghi nhận và phân bổ số tiền thực nhận nhưng còn thiếu 526.028 VND; khoản vay chưa được xác nhận tất toán. Nếu ngày giá trị vẫn là 30/06 nhưng bút toán nội bộ hoàn tất ngày 02/07, không tính thêm lãi do chậm hạch toán nội bộ.

Hồ sơ chỉ được đóng khi tiền nhận đủ, ngày giá trị đã xác minh, gốc/lãi/phí được phân bổ, số dư nghĩa vụ bằng 0 và đối soát khớp. Giải chấp tài sản bảo đảm là bước riêng, cần kiểm tra các nghĩa vụ liên quan và phê duyệt đúng thẩm quyền. Retry cùng mã không tạo lần thu thứ hai; hai khoản thanh toán độc lập phải được ghi nhận theo từng mã và ngày giá trị.

## 20. Những điểm cần nhớ

- Báo giá tất toán gắn với một ngày giá trị và thời hạn hiệu lực cụ thể.
- Số tiền tất toán gồm gốc, lãi đến ngày giá trị, phí và khoản hợp lệ khác, trừ các khoản đã thanh toán/miễn giảm.
- Khi thanh toán muộn, cập nhật lãi theo ngày giá trị mới và dư nợ thực tế.
- Ngày khởi tạo lệnh, ngày ngân hàng nhận tiền, ngày hạch toán và ngày giá trị có thể khác nhau.
- Không tính thêm lãi nếu ngày giá trị đã được công nhận đúng hạn nhưng hạch toán nội bộ chậm.
- Báo giá hết hiệu lực không tự làm khoản vay chuyển quá hạn.
- Phí trả trước chỉ thay đổi theo cơ sở và mức phí trong hợp đồng/biểu phí.
- Gốc trả một phần làm thay đổi lãi các ngày tiếp theo từ ngày giá trị.
- Tiền nhận chưa rõ hoặc chưa phân bổ không đủ điều kiện để xác nhận tất toán.
- Đóng khoản vay và giải chấp tài sản bảo đảm cần kiểm tra riêng.
- Retry cùng mã chỉ có một hiệu lực tài chính; hai khoản thanh toán độc lập phải được giữ riêng.
- Đối soát phải nối báo giá, ngày giá trị, dòng tiền, sổ gốc, sổ lãi, sổ phí và xác nhận tất toán.
