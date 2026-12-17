# Thực hành giải thích một dòng sao kê bằng hồ sơ và bút toán

## 1. Mục tiêu của việc giải thích một dòng sao kê

Một dòng sao kê là cách ngân hàng trình bày một biến động trên tài khoản khách hàng. Để giải thích đúng, cần nối được dòng hiển thị với hồ sơ khách hàng, chỉ thị giao dịch, quyền phê duyệt, trạng thái xử lý, bút toán và biến động số dư.

Không thể chỉ đọc phần mô tả rồi suy đoán giao dịch. Một dòng ghi “CHUYEN KHOAN 18.500.000” chưa đủ để kết luận ai yêu cầu, người nhận là ai, lệnh có được phê duyệt đúng quyền không, tiền đã được chuyển đi hay mới giữ chỗ, và khoản phí có nằm trong số tiền đó hay được thu riêng.

Khi giải thích, phải trả lời được:

- Dòng sao kê thuộc tài khoản và chủ thể nào?
- Giao dịch phát sinh từ nhu cầu nào trong hồ sơ khách hàng?
- Ai khởi tạo, ai xác thực và ai phê duyệt?
- Số tiền ghi Nợ/Ghi Có được hiểu theo góc nhìn khách hàng ra sao?
- Ngày giao dịch, ngày hạch toán và ngày giá trị có ý nghĩa gì?
- Bút toán nào làm thay đổi số dư sổ cái?
- Có khoản giữ chỗ, phong tỏa, phí hoặc giao dịch chờ nào liên quan không?
- Dòng sao kê phản ánh kết quả đã ghi sổ hay chỉ là một yêu cầu đang xử lý?
- Có thể đối chiếu dòng đó với mã giao dịch và kết quả thanh toán nào?

Ví dụ trong bài dùng số liệu giả định để thực hành nghiệp vụ. Các mã, tên khách hàng, biểu phí và thời gian không đại diện cho ngân hàng cụ thể.

## 2. Hồ sơ khách hàng và bối cảnh giao dịch

### 2.1. Hồ sơ khách hàng minh họa

Công ty TNHH Sao Mai mở tài khoản thanh toán VND để nhận tiền bán hàng và thanh toán nhà cung cấp. Hồ sơ khách hàng và hồ sơ giao dịch kỳ vọng có các thông tin:

| Thuộc tính | Thông tin trong hồ sơ minh họa |
|---|---|
| Chủ tài khoản | Công ty TNHH Sao Mai |
| Loại tài khoản | Tài khoản thanh toán doanh nghiệp bằng VND |
| Mục đích sử dụng | Nhận doanh thu, thanh toán nhà cung cấp và chi phí vận hành |
| Nguồn tiền chính | Doanh thu bán hàng theo hợp đồng và hóa đơn |
| Nhóm người nhận thường xuyên | Nhà cung cấp nguyên vật liệu, vận chuyển và dịch vụ |
| Khoảng giá trị chuyển thường gặp | 5.000.000–30.000.000 đồng/lệnh |
| Kênh giao dịch | Ngân hàng điện tử doanh nghiệp |
| Quyền khởi tạo | Nhân viên kế toán được đăng ký |
| Quyền phê duyệt | Kế toán trưởng hoặc người đại diện theo ma trận chữ ký |
| Hạn mức | Theo hợp đồng và ma trận phê duyệt hiện hành |

Hồ sơ này giúp giải thích vì sao một khoản chuyển tiền cho nhà cung cấp có thể phù hợp với hoạt động của công ty. Tuy nhiên, việc phù hợp với hồ sơ không tự chứng minh giao dịch đã được phê duyệt đúng hoặc đã thanh toán thành công. Ngân hàng vẫn phải kiểm tra quyền, hạn mức, số dư và trạng thái giao dịch.

### 2.2. Sự kiện kinh tế làm phát sinh giao dịch

Công ty Sao Mai có hóa đơn mua nguyên vật liệu số AP-1287 từ Nhà cung cấp An Phú. Công ty yêu cầu chuyển 18.500.000 đồng từ tài khoản thanh toán để thanh toán hóa đơn.

Thông tin cần liên kết:

- Hồ sơ khách hàng: Công ty Sao Mai.
- Tài khoản nguồn: tài khoản thanh toán VND của Công ty Sao Mai.
- Chỉ thị thanh toán: mã lệnh FT261210001.
- Người thụ hưởng: Nhà cung cấp An Phú.
- Nội dung: thanh toán hóa đơn AP-1287.
- Số tiền: 18.500.000 đồng.
- Người khởi tạo: nhân viên kế toán có quyền.
- Người phê duyệt: người có thẩm quyền theo ma trận chữ ký.
- Kênh: ngân hàng điện tử doanh nghiệp.

Đây là mối liên hệ giữa mục đích giao dịch và hồ sơ khách hàng. Nếu người nhận không thuộc nhóm nhà cung cấp đã biết, số tiền vượt khoảng thông thường hoặc nội dung không có căn cứ, ngân hàng có thể cần rà soát thêm theo chính sách. Việc lệch khỏi hồ sơ là dấu hiệu cần đánh giá, không tự động là bằng chứng giao dịch sai phạm.

## 3. Dòng sao kê cần giải thích

Giả định sao kê tài khoản của Công ty Sao Mai hiển thị dòng sau:

| Trường | Giá trị minh họa |
|---|---|
| Ngày giao dịch | 10/12/2026 10:15 |
| Ngày hạch toán | 10/12/2026 |
| Ngày giá trị | 10/12/2026 |
| Mã tham chiếu | FT261210001 |
| Mô tả | CHUYEN KHOAN - THANH TOAN AP-1287 - AN PHU |
| Ghi Nợ | 18.500.000 VND |
| Ghi Có | — |
| Số dư sau giao dịch | 33.500.000 VND |

Giả định số dư sổ cái đầu kỳ ngay trước giao dịch là 52.000.000 đồng, không có giao dịch nào khác chen giữa thời điểm đó và dòng sao kê này. Phí chuyển tiền, nếu có, được thu thành một dòng riêng.

**Cách giải thích ở góc nhìn khách hàng:** tài khoản Công ty Sao Mai đã bị ghi Nợ 18.500.000 đồng để thực hiện lệnh chuyển tiền theo mã FT261210001. Sau khi hạch toán dòng chuyển tiền, số dư sổ cái giảm từ 52.000.000 đồng xuống 33.500.000 đồng.

Đây là cách diễn giải từ dữ liệu sao kê. Để kết luận giao dịch đúng người, đúng quyền và đúng trạng thái thanh toán, phải đối chiếu thêm hồ sơ và chứng từ bên dưới.

## 4. Giải thích các cột trên dòng sao kê

### 4.1. Ngày giao dịch

Ngày giao dịch thể hiện thời điểm khách hàng hoặc ngân hàng thực hiện sự kiện nghiệp vụ. Với chuyển tiền điện tử, thời điểm có thể gồm giờ, phút, giây và múi giờ theo kênh hoặc hệ thống.

Ngày giao dịch giúp xác định:

- Khi nào khách hàng khởi tạo hoặc xác nhận lệnh.
- Lệnh phát sinh trước hay sau khi thay đổi quyền, hạn mức hoặc trạng thái tài khoản.
- Lệnh thuộc kỳ sao kê nào theo quy tắc phát hành.
- Sự kiện có nằm trong ngày làm việc hoặc thời gian xử lý của hệ thống thanh toán không.

Không nên coi ngày giao dịch luôn là ngày bút toán được ghi vào sổ cái. Một lệnh có thể được tạo hôm trước nhưng được hạch toán vào ngày sau theo quy trình và giờ chốt.

### 4.2. Ngày hạch toán

Ngày hạch toán (booking date/posting date) là ngày bút toán được ghi nhận trên sổ tài khoản. Ngày này ảnh hưởng đến số dư sổ cái theo kỳ và thường là căn cứ để đối chiếu số dư đầu kỳ, phát sinh và cuối kỳ.

Nếu lệnh được tạo ngày 10/12 nhưng chỉ được ghi sổ ngày 11/12, sao kê có thể hiển thị ngày giao dịch 10/12 và ngày hạch toán 11/12. Cách hiển thị phụ thuộc định dạng sao kê; ngân hàng phải cung cấp đủ thông tin để khách hàng hiểu khoản tiền thuộc ngày nào và số dư đã thay đổi khi nào.

### 4.3. Ngày giá trị

Ngày giá trị (value date) là ngày được dùng để xác định thời điểm khoản tiền có hiệu lực cho mục đích tính lãi hoặc quy tắc tài chính liên quan. Ngày giá trị có thể trùng hoặc khác ngày hạch toán.

Ví dụ, một khoản ghi Có được hạch toán ngày làm việc hiện tại nhưng ngày giá trị là ngày làm việc trước đó theo quy tắc thanh toán. Khi giải thích lãi, ngân hàng phải dùng ngày giá trị theo điều khoản sản phẩm, không tự lấy ngày hiển thị đầu tiên trên sao kê.

Ngày giá trị không có nghĩa khách hàng luôn có quyền sử dụng tiền từ ngày đó nếu khoản ghi Có còn điều kiện chờ thu hoặc bị hạn chế. Phải phân biệt ngày giá trị với trạng thái khả dụng.

### 4.4. Ghi Nợ và Ghi Có theo góc nhìn khách hàng

Trên sao kê tài khoản khách hàng:

- **Ghi Nợ (Debit):** tiền bị trừ khỏi tài khoản khách hàng, ví dụ chuyển tiền ra, rút tiền, thu phí hoặc trả nợ.
- **Ghi Có (Credit):** tiền được cộng vào tài khoản khách hàng, ví dụ nhận chuyển khoản, nộp tiền hoặc nhận lãi.

Không được nhầm cột Ghi Nợ/Ghi Có của sao kê khách hàng với cách diễn đạt chung của tài khoản kế toán. Với tiền gửi, ngân hàng đang ghi nhận một khoản nợ phải trả đối với khách hàng:

- Khi khách hàng nộp tiền, nghĩa vụ tiền gửi của ngân hàng tăng: ghi Có tài khoản tiền gửi khách hàng.
- Khi khách hàng chuyển tiền ra, nghĩa vụ tiền gửi của ngân hàng giảm: ghi Nợ tài khoản tiền gửi khách hàng.

Do đó, dòng sao kê ghi Nợ 18.500.000 đồng là đúng với góc nhìn khách hàng và cũng tương ứng với bút toán Nợ tài khoản tiền gửi khách hàng trong sổ kế toán ngân hàng.

### 4.5. Mô tả và mã tham chiếu

Mô tả cần giúp khách hàng nhận diện bản chất giao dịch, nhưng không phải lúc nào cũng chứa đầy đủ thông tin về người khởi tạo, người phê duyệt hoặc trạng thái clearing. Mã tham chiếu là khóa quan trọng để tra cứu giao dịch trong hệ thống ngân hàng.

Khi tra soát, nên dùng mã tham chiếu kết hợp tài khoản, số tiền, thời điểm và người thụ hưởng. Không chỉ dựa trên mô tả hoặc số tiền vì hai giao dịch hợp lệ có thể có nội dung và giá trị giống nhau.

### 4.6. Số dư sau giao dịch

Số dư sau giao dịch thường là số dư sổ cái sau khi ghi nhận dòng hạch toán. Một số sao kê hoặc kênh hiển thị số dư khả dụng; nhãn phải được ghi rõ.

Với dòng ví dụ:

~~~text
Số dư sổ cái trước giao dịch: 52.000.000
Ghi Nợ chuyển tiền:           18.500.000
Số dư sổ cái sau giao dịch:   33.500.000
~~~

Nếu tài khoản có phong tỏa hoặc khoản giữ chỗ khác, số dư khả dụng có thể thấp hơn 33.500.000 đồng. Không kết luận số tiền còn có thể chi tiêu chỉ từ cột số dư nếu sao kê không nói rõ đây là số dư khả dụng.

## 5. Đối chiếu dòng sao kê với hồ sơ và chứng từ giao dịch

### 5.1. Hồ sơ cần tra cứu

Để giải thích dòng FT261210001, nhân viên ngân hàng cần đối chiếu các nguồn:

| Nguồn hồ sơ | Nội dung cần kiểm tra | Ý nghĩa |
|---|---|---|
| Hồ sơ khách hàng/CIF | Chủ tài khoản, loại hình khách hàng, trạng thái hồ sơ | Xác định đúng chủ thể |
| Hồ sơ tài khoản | Tài khoản nguồn, loại tiền, trạng thái, hạn chế | Xác định tài khoản có được ghi Nợ không |
| Hồ sơ giao dịch kỳ vọng | Mục đích, nguồn tiền, nhóm đối tác và quy mô | Đánh giá tính phù hợp với hoạt động |
| Lệnh chuyển tiền | Số tiền, người nhận, ngân hàng nhận, nội dung, mã tham chiếu | Xác định nội dung lệnh gốc |
| Nhật ký xác thực | Người khởi tạo, phương thức xác thực và thời điểm | Xác định lệnh có được tạo bởi chủ thể hợp lệ không |
| Nhật ký phê duyệt | Người phê duyệt, cấp duyệt, thời điểm và kết quả | Xác định điều kiện phê duyệt |
| Hồ sơ hạn mức | Hạn mức theo lệnh/ngày/kênh và phần đã sử dụng | Kiểm tra giao dịch có vượt giới hạn không |
| Bút toán tài khoản | Mã bút toán, tài khoản Nợ/Có, ngày hạch toán và số tiền | Xác nhận tác động lên số dư |
| Hệ thống thanh toán | Mã clearing, trạng thái gửi/nhận và kết quả | Xác định lệnh đã đi đến đâu |
| Chứng từ/kết quả giao dịch | Biên nhận hoặc xác nhận giao dịch theo kênh | Hỗ trợ giải thích cho khách hàng |

Không phải mọi thông tin nội bộ đều được hiển thị cho mọi người. Việc cung cấp sao kê, chứng từ hoặc chi tiết người thao tác phải tuân thủ quyền truy cập và bảo mật dữ liệu khách hàng.

### 5.2. Đối chiếu với mục đích giao dịch dự kiến

Dòng ghi Nợ 18.500.000 đồng cho Nhà cung cấp An Phú có thể phù hợp với hồ sơ Công ty Sao Mai vì:

- Công ty khai báo dùng tài khoản để thanh toán nhà cung cấp.
- Người nhận thuộc nhóm đối tác thương mại.
- Giá trị nằm trong khoảng giao dịch thường gặp 5–30 triệu đồng.
- Nội dung dẫn chiếu hóa đơn AP-1287.

Đây là dấu hiệu phù hợp, nhưng vẫn cần kiểm tra giao dịch thực tế có đúng chỉ thị và thẩm quyền hay không. Nếu tên người nhận khác với hồ sơ, tài khoản nhận thay đổi đột ngột hoặc giá trị vượt lớn so với thông lệ, ngân hàng cần xác minh thêm.

### 5.3. Đối chiếu quyền và phê duyệt

Với tài khoản doanh nghiệp, một giao dịch có thể yêu cầu một người khởi tạo và một hoặc nhiều người phê duyệt. Cần xác định:

- Người khởi tạo có nằm trong danh sách được đăng ký không?
- Người phê duyệt có đúng cấp và còn hiệu lực không?
- Ma trận chữ ký có yêu cầu đồng ký không?
- Giá trị giao dịch có vượt ngưỡng cần cấp duyệt bổ sung không?
- Tài khoản có bị tạm ngừng hoặc hạn chế ghi Nợ tại thời điểm chốt lệnh không?
- Hạn mức ngày có tính cả các giao dịch khác đã chấp nhận trong cùng ngày không?

Một lệnh phù hợp với mục đích nhưng thiếu chữ ký vẫn không đủ điều kiện. Ngược lại, một dòng sao kê đã ghi Nợ không nên được suy diễn là người yêu cầu đã được phê duyệt đúng nếu chưa kiểm tra nhật ký và hồ sơ quyền.

## 6. Từ lệnh giao dịch đến dòng sao kê

### 6.1. Các mốc xử lý

Một lệnh chuyển tiền có thể đi qua các mốc:

1. Khởi tạo lệnh.
2. Xác thực người thao tác.
3. Kiểm tra tài khoản, quyền, hạn mức và số dư khả dụng.
4. Phê duyệt theo ma trận nếu cần.
5. Giữ chỗ số tiền hoặc ghi Nợ theo mô hình sản phẩm.
6. Ghi bút toán lên tài khoản khách hàng.
7. Gửi lệnh sang hệ thống thanh toán.
8. Nhận trạng thái từ hệ thống thanh toán hoặc ngân hàng nhận.
9. Hoàn tất, từ chối, hoàn trả hoặc chuyển tra soát.

Sao kê tài khoản thường phản ánh bút toán đã ghi sổ. Một lệnh mới được tạo hoặc đang giữ chỗ chưa chắc đã xuất hiện như một dòng đã hạch toán. Nếu kênh hiển thị cả giao dịch chờ, phải phân biệt rõ trạng thái “đang xử lý” với “đã ghi sổ”.

### 6.2. Giữ chỗ trước khi ghi sổ

Giả sử trước khi ghi Nợ, ngân hàng giữ chỗ 18.500.000 đồng:

~~~text
Số dư sổ cái: 52.000.000 đồng (chưa đổi)
Khoản giữ chỗ: 18.500.000 đồng
Số dư khả dụng: 33.500.000 đồng
~~~

Khi giao dịch được ghi sổ:

- Số dư sổ cái giảm 18.500.000 đồng.
- Khoản giữ chỗ được chuyển thành đã quyết toán và loại khỏi danh sách giữ.
- Số dư khả dụng vẫn là 33.500.000 đồng nếu không có khoản giữ khác.

Không được trừ 18.500.000 đồng khỏi số dư sổ cái rồi vẫn tiếp tục trừ khoản giữ cũ. Làm như vậy sẽ giảm khả dụng hai lần.

### 6.3. Giao dịch thất bại trước khi ghi sổ

Nếu lệnh thất bại và chưa có bút toán ghi Nợ:

- Số dư sổ cái vẫn là 52.000.000 đồng.
- Khoản giữ chỗ được giải phóng khi có xác nhận thất bại và không còn xử lý dở dang.
- Số dư khả dụng trở lại mức trước khi giữ, giả sử không có khoản thay đổi khác.
- Không tạo dòng Ghi Nợ đã hạch toán trên sao kê.

Nếu lệnh đã ghi Nợ rồi mới có kết quả thất bại/hoàn trả, không chỉ giải phóng giữ chỗ. Phải xử lý bút toán hoàn trả hoặc đảo theo kết quả thanh toán, liên kết với giao dịch gốc.

### 6.4. Giao dịch đã ghi Nợ nhưng chưa rõ kết quả thanh toán

Có thể ngân hàng đã ghi Nợ tài khoản khách hàng nhưng chưa nhận được xác nhận cuối từ hệ thống thanh toán. Khi đó, dòng sao kê có thể đã xuất hiện trong khi trạng thái chuyển tiền vẫn đang chờ.

Nhân viên cần giải thích đúng: tài khoản đã bị ghi Nợ theo bút toán, còn trạng thái hoàn tất thanh toán đang được xác minh. Không được nói tiền đã đến người nhận nếu chưa có xác nhận tương ứng; cũng không được tự đảo bút toán chỉ vì phản hồi bị timeout.

## 7. Bút toán giải thích dòng Ghi Nợ 18.500.000 đồng

### 7.1. Bút toán trên sổ cái ngân hàng

Khi ngân hàng ghi Nợ tài khoản tiền gửi của Công ty Sao Mai để thực hiện chuyển tiền:

~~~text
Nợ  Tiền gửi khách hàng - Công ty Sao Mai       18.500.000
Có  Tài khoản thanh toán/clearing phải trả       18.500.000
~~~

Ý nghĩa:

- Nợ tiền gửi khách hàng làm giảm nghĩa vụ tiền gửi của ngân hàng đối với Công ty Sao Mai.
- Có tài khoản clearing phải trả ghi nhận số tiền ngân hàng phải chuyển qua hệ thống thanh toán theo luồng tương ứng.
- Số dư sổ cái của tài khoản khách hàng giảm đúng 18.500.000 đồng.

Khi lệnh được quyết toán qua hệ thống thanh toán, bút toán clearing tiếp theo có thể là:

~~~text
Nợ  Tài khoản thanh toán/clearing phải trả       18.500.000
Có  Tài khoản thanh toán tại ngân hàng trung ương/
   ngân hàng đại lý hoặc tài khoản quyết toán     18.500.000
~~~

Tài khoản kế toán cụ thể phụ thuộc hệ thống thanh toán và sơ đồ tài khoản của ngân hàng. Dòng sao kê khách hàng không nhất thiết thể hiện toàn bộ các bút toán clearing nội bộ.

### 7.2. Vì sao Ghi Nợ trên sao kê cũng là Nợ tiền gửi khách hàng trong sổ ngân hàng?

Tài khoản tiền gửi khách hàng là một khoản nợ phải trả của ngân hàng. Khi khách hàng gửi tiền, nghĩa vụ của ngân hàng tăng, nên ngân hàng ghi Có tài khoản tiền gửi khách hàng. Khi khách hàng rút hoặc chuyển tiền, nghĩa vụ giảm, nên ngân hàng ghi Nợ tài khoản tiền gửi khách hàng.

Vì vậy:

| Sự kiện | Sao kê khách hàng | Sổ kế toán ngân hàng |
|---|---|---|
| Khách hàng nộp 10 triệu | Ghi Có 10 triệu | Có tiền gửi khách hàng 10 triệu |
| Khách hàng chuyển ra 18,5 triệu | Ghi Nợ 18,5 triệu | Nợ tiền gửi khách hàng 18,5 triệu |
| Ngân hàng trả lãi 200 nghìn | Ghi Có 200 nghìn | Có tiền gửi khách hàng 200 nghìn, đối ứng chi phí lãi |
| Ngân hàng thu phí 5 nghìn | Ghi Nợ 5 nghìn | Nợ tiền gửi khách hàng 5 nghìn, đối ứng thu nhập phí/thuế |

Không được giải thích “Nợ” trên sao kê theo góc nhìn ngân hàng rằng khách hàng đang nợ ngân hàng 18.500.000 đồng. Dòng này có nghĩa tiền gửi của khách hàng đã giảm.

## 8. Đối chiếu số dư trước và sau dòng sao kê

### 8.1. Đối chiếu một giao dịch

Với số dư đầu là 52.000.000 đồng:

~~~text
Số dư trước giao dịch                 52.000.000
Ghi Nợ chuyển tiền                   (18.500.000)
Số dư sau giao dịch                   33.500.000
~~~

Phép tính khớp với số dư sau giao dịch trên sao kê. Đây là kiểm tra số học, chưa đủ chứng minh người nhận đã nhận tiền hoặc giao dịch được phê duyệt đúng.

### 8.2. Phí được thể hiện thành dòng riêng

Giả sử biểu phí minh họa quy định phí chuyển tiền là 5.000 đồng và thuế là 500 đồng. Ngân hàng thu tổng 5.500 đồng từ cùng tài khoản nhưng thể hiện thành dòng riêng:

| Dòng | Ghi Nợ | Số dư sau dòng |
|---|---:|---:|
| Số dư trước giao dịch | — | 52.000.000 |
| Chuyển tiền FT261210001 | 18.500.000 | 33.500.000 |
| Phí chuyển tiền và thuế | 5.500 | 33.494.500 |

Bút toán phí minh họa:

~~~text
Nợ  Tiền gửi khách hàng - Công ty Sao Mai          5.500
Có  Thu nhập phí dịch vụ                           5.000
Có  Thuế phải nộp                                    500
~~~

Phí và thuế thực tế phải theo biểu phí và quy định hiện hành. Nếu phí được thu từ tài khoản khác hoặc do bên thứ ba thanh toán, dòng sao kê và bút toán phải thể hiện đúng tài khoản thực tế bị ghi Nợ.

### 8.3. Phương trình đối chiếu cuối kỳ

Với toàn bộ giao dịch đã hạch toán trong kỳ:

~~~text
Số dư sổ cái cuối kỳ
= Số dư sổ cái đầu kỳ
  + tổng phát sinh Ghi Có đã hạch toán
  - tổng phát sinh Ghi Nợ đã hạch toán
~~~

Trong ví dụ:

~~~text
52.000.000 - 18.500.000 - 5.500
= 33.494.500 đồng
~~~

Các khoản giữ chỗ chưa ghi sổ không được cộng vào tổng Ghi Nợ đã hạch toán. Chúng được đối chiếu riêng khi tính số dư khả dụng.

## 9. Phân biệt số dư sổ cái, số dư khả dụng và dòng đang chờ

Một dòng sao kê đã hạch toán có thể cùng tồn tại với các khoản giữ hoặc phong tỏa khác. Ví dụ sau khi chuyển tiền và thu phí, số dư sổ cái là 33.494.500 đồng. Tài khoản còn:

- Giữ chỗ thẻ chưa quyết toán: 2.000.000 đồng.
- Phong tỏa theo căn cứ hợp lệ: 3.000.000 đồng.
- Không có thấu chi và không có khoản giữ khác.

Số dư khả dụng:

~~~text
33.494.500 - 2.000.000 - 3.000.000
= 28.494.500 đồng
~~~

Sao kê cần phân biệt số dư sổ cái và số dư khả dụng. Nếu chỉ có cột số dư sau giao dịch, không được tự hiểu đó là số tiền khách hàng có thể rút ngay.

### 9.1. Khi giao dịch còn giữ chỗ

Nếu lệnh chuyển tiền 18.500.000 đồng mới được giữ chỗ nhưng chưa ghi sổ:

- Số dư sổ cái vẫn 52.000.000 đồng.
- Số dư khả dụng giảm còn 33.500.000 đồng nếu không có khoản giữ khác.
- Kênh có thể hiển thị giao dịch chờ hoặc khoản giữ, nhưng không được trình bày như dòng Ghi Nợ đã hạch toán nếu chưa ghi sổ.

### 9.2. Khi giữ chỗ chuyển thành ghi sổ

Khi giao dịch thành công:

- Số dư sổ cái giảm 18.500.000 đồng.
- Khoản giữ tương ứng được tất toán.
- Số dư khả dụng không giảm thêm lần nữa nếu giữ đúng số tiền.

### 9.3. Khi giữ chỗ được giải phóng

Nếu lệnh thất bại và chưa ghi sổ:

- Số dư sổ cái không đổi.
- Khoản giữ được giải phóng.
- Số dư khả dụng tăng lại đúng số tiền được giải phóng.

Nếu đã ghi sổ trước đó, việc hoàn trả phải có bút toán riêng. Không được vừa giải phóng khoản giữ vừa ghi Có tiền gửi nếu như vậy làm tăng số dư hai lần.

## 10. Ngày giao dịch, ngày hạch toán và ngày giá trị khác nhau

### 10.1. Ví dụ ngày khác nhau

Giả sử lệnh chuyển được tạo vào 23:58 ngày 10/12/2026, ngân hàng ghi sổ vào 00:03 ngày 11/12/2026 và ngày giá trị theo quy tắc thanh toán là 11/12/2026.

| Trường | Giá trị | Cách hiểu |
|---|---|---|
| Ngày giao dịch | 10/12/2026 23:58 | Khách hàng xác nhận lệnh |
| Ngày hạch toán | 11/12/2026 | Bút toán làm thay đổi số dư sổ cái ngày 11/12 |
| Ngày giá trị | 11/12/2026 | Ngày áp dụng cho tính lãi/quy tắc giá trị |

Nếu ngày giá trị khác ngày hạch toán, cần kiểm tra quy tắc sản phẩm, ngày nghỉ và thỏa thuận thanh toán. Không tự sửa ngày giá trị chỉ để khớp ngày giao dịch.

### 10.2. Ảnh hưởng đến lãi

Với tài khoản có tính lãi theo số dư và ngày giá trị, chênh lệch một ngày có thể làm thay đổi lãi. Ví dụ một khoản Ghi Có được hạch toán ngày 11/12 nhưng có ngày giá trị 10/12; hệ thống tính lãi theo ngày giá trị nếu hợp đồng quy định. Ngược lại, khoản Ghi Nợ có ngày giá trị muộn hơn ngày hạch toán có thể có cách tính lãi khác.

Khi khách hàng khiếu nại lãi, phải đối chiếu ngày giá trị và cách tính theo hợp đồng, không chỉ cộng trừ các dòng theo ngày hiển thị.

## 11. Đối chiếu phí, thuế và bên chịu phí

Một giao dịch chuyển tiền có thể phát sinh phí, thuế hoặc phí bên thứ ba. Dòng sao kê cần được giải thích theo đúng tài khoản bị ghi Nợ và bên chịu phí.

### 11.1. Phí thu từ cùng tài khoản nguồn

Nếu Công ty Sao Mai chịu phí và phí được thu từ tài khoản nguồn:

- Dòng chuyển tiền ghi Nợ 18.500.000 đồng.
- Dòng phí ghi Nợ riêng 5.500 đồng, nếu sao kê tách phí.
- Số dư giảm tổng cộng 18.505.500 đồng.

Nếu sao kê gộp phí vào một dòng, phải có chi tiết cho biết giá trị chuyển tiền và phí để khách hàng đối chiếu. Không được trình bày 18.505.500 đồng như toàn bộ số tiền đến người thụ hưởng nếu người nhận chỉ nhận 18.500.000 đồng.

### 11.2. Phí thu từ tài khoản khác

Nếu phí được thu từ tài khoản B của cùng khách hàng hoặc từ bên thứ ba:

- Tài khoản A chỉ bị ghi Nợ 18.500.000 đồng cho giao dịch chính.
- Tài khoản B bị ghi Nợ phí theo chỉ dẫn và quyền thu hợp lệ.
- Hồ sơ phí liên kết với mã giao dịch FT261210001.
- Không hiển thị phí trên sao kê A như thể A đã bị ghi Nợ khoản phí.

Phải kiểm tra người chịu phí, chủ tài khoản trả phí, tài khoản thực tế bị ghi Nợ và ủy quyền thu phí. Quan hệ công ty mẹ/con hoặc cùng CIF không tự tạo quyền ghi nợ tài khoản khác.

### 11.3. Phí do người nhận chịu

Nếu người nhận chịu phí và phí được khấu trừ từ tiền nhận, ngân hàng phải phân biệt:

- Số tiền lệnh người gửi yêu cầu chuyển.
- Số tiền ghi Nợ tài khoản người gửi.
- Phí bị khấu trừ tại ngân hàng nhận hoặc bên trung gian.
- Số tiền ròng người nhận thực nhận.

Không kết luận người nhận đã nhận đủ số tiền lệnh nếu có khoản phí bị khấu trừ theo chỉ dẫn. Cũng không ghi Nợ người gửi thêm phí nếu người nhận đã chịu phí theo lựa chọn hợp lệ và không có khoản phí khác.

## 12. Phân biệt một lệnh gửi lại và hai giao dịch hợp lệ

Đây là điểm cần kiểm tra khi hai dòng sao kê có số tiền hoặc nội dung giống nhau. Không được kết luận trùng giao dịch chỉ dựa vào số tiền, người nhận hoặc thời gian gần nhau.

### 12.1. Một lệnh bị gửi lại do timeout

Công ty Sao Mai tạo lệnh FT261210001 chuyển 18.500.000 đồng cho An Phú. Ngân hàng đã ghi Nợ nhưng phản hồi về kênh bị timeout. Kênh gửi lại cùng mã tham chiếu và cùng nội dung.

Đây là một lệnh được truyền lại. Ngân hàng phải:

- Tra cứu mã FT261210001.
- Trả trạng thái của giao dịch gốc.
- Không tạo bút toán Ghi Nợ mới.
- Không tạo thêm một dòng sao kê tài chính cho cùng hiệu ứng.
- Không trừ tiền lần thứ hai.

Nếu cùng mã tham chiếu được gửi lại nhưng số tiền, tài khoản nguồn hoặc người thụ hưởng thay đổi, phải từ chối xung đột tham chiếu và đưa vào tra soát.

### 12.2. Hai lệnh hợp lệ cùng số tiền

Công ty Sao Mai có hai hóa đơn riêng cho cùng nhà cung cấp An Phú, mỗi hóa đơn 18.500.000 đồng. Kế toán tạo hai lệnh:

- Lệnh A: mã FT261210001, thanh toán hóa đơn AP-1287.
- Lệnh B: mã FT261210002, thanh toán hóa đơn AP-1291.

Hai lệnh có mã riêng, nội dung riêng và được xác thực/phê duyệt riêng. Nếu số dư, hạn mức và điều kiện thanh toán đáp ứng, ngân hàng xử lý cả hai. Hai dòng Ghi Nợ cùng số tiền là hợp lệ vì phản ánh hai nghĩa vụ thanh toán riêng.

### 12.3. Hai lệnh độc lập cạnh tranh số dư

Giả sử số dư khả dụng là 25.000.000 đồng và hai lệnh độc lập mỗi lệnh 18.500.000 đồng đến gần như đồng thời. Tổng yêu cầu 37.000.000 đồng vượt số dư khả dụng.

Ngân hàng phải kiểm tra và giữ chỗ/ghi Nợ trên số dư mới nhất:

1. Lệnh A được chấp nhận và dành 18.500.000 đồng.
2. Số dư khả dụng còn 6.500.000 đồng.
3. Lệnh B được kiểm tra lại và bị từ chối do không đủ số dư, trừ khi có thấu chi hợp lệ.

Không được để cả hai lệnh cùng đọc số dư 25.000.000 đồng rồi cùng được chấp nhận.

## 13. Giải thích các tình huống sai lệch thường gặp

| Dấu hiệu trên sao kê hoặc khiếu nại | Nguyên nhân có thể | Cần đối chiếu |
|---|---|---|
| Khách hàng thấy hai dòng cùng số tiền | Hai lệnh độc lập hoặc một giao dịch bị ghi sổ lặp | Mã tham chiếu, lệnh gốc, người phê duyệt và bút toán |
| Có dòng Ghi Nợ nhưng người nhận nói chưa nhận | Giao dịch đang clearing, ngân hàng nhận chưa ghi có hoặc giao dịch bị treo | Trạng thái thanh toán, mã clearing, tài khoản nhận và tra soát |
| Có khoản giữ nhưng không có dòng Ghi Nợ | Giao dịch mới được giữ chỗ, chưa ghi sổ | Trạng thái authorization/hold, thời điểm hết hạn và mã giao dịch |
| Số dư khả dụng thấp hơn số dư sao kê | Phong tỏa, giữ chỗ, tiền ghi Có chờ thu hoặc số dư tối thiểu | Danh sách khoản giữ và phạm vi hạn chế |
| Ngày giao dịch khác ngày hạch toán | Giao dịch qua giờ chốt, ngày nghỉ hoặc quy tắc xử lý | Timestamp, booking date và lịch xử lý |
| Số dư sau giao dịch không khớp phép tính | Thiếu dòng, giao dịch khác chen giữa, phí riêng hoặc sai bút toán | Toàn bộ phát sinh theo thứ tự hạch toán |
| Phí bị thu nhưng không nằm trong dòng chuyển | Phí được ghi thành dòng riêng hoặc thu từ tài khoản khác | Biểu phí, mã khoản phí và tài khoản bị ghi Nợ |
| Giao dịch hiển thị thành công nhưng bị hoàn sau đó | Thanh toán bị trả lại hoặc có điều chỉnh sau ghi sổ | Giao dịch gốc, mã hoàn trả, bút toán điều chỉnh |
| Dòng sao kê bị đảo | Bút toán đảo/hoàn trả liên kết với giao dịch gốc | Mã gốc, mã đảo, lý do và ngày hạch toán |
| Khách hàng không nhận ra mô tả | Nội dung bị rút gọn hoặc mã hóa theo kênh | Mã tham chiếu, đối tác và chứng từ lệnh |

### 13.1. Ghi Nợ đã có nhưng thanh toán chưa hoàn tất

Nếu tài khoản đã bị ghi Nợ nhưng hệ thống thanh toán chưa có kết quả cuối, cần giữ trạng thái chờ tra soát. Không được xóa dòng sao kê hoặc trả lời rằng tiền chắc chắn đã vào tài khoản người nhận.

Khi thanh toán hoàn tất, cập nhật trạng thái cuối. Nếu giao dịch bị trả lại và ngân hàng phải hoàn tiền, tạo bút toán Ghi Có liên kết với lệnh gốc. Dòng hoàn trả có thể xuất hiện vào ngày hạch toán khác; cần giải thích rõ đây là hoàn trả, không phải khoản tiền mới không liên quan.

### 13.2. Ghi Nợ hai lần cùng một mã

Nếu cùng mã tham chiếu có hai bút toán Ghi Nợ cho cùng nghĩa vụ, đây là dấu hiệu cần điều tra lỗi xử lý lặp. Ngân hàng phải kiểm tra liệu có hai bút toán hợp lệ riêng được liên kết nhầm mã hay không; nếu thực sự ghi Nợ trùng, thực hiện điều chỉnh/hoàn trả theo thẩm quyền.

Không xóa một dòng sao kê khỏi lịch sử. Cần có bút toán hoàn hoặc điều chỉnh để khách hàng và kế toán có thể đối chiếu.

### 13.3. Hai mã khác nhau nhưng khách hàng cho rằng bị trùng

Hai mã khác nhau có thể phản ánh hai lệnh độc lập, hoặc một lệnh bị tạo mới sau timeout. Cần xem lệnh được xác nhận riêng, chứng từ, người thụ hưởng, thời điểm và bối cảnh kinh tế. Không mặc định khác mã là hợp lệ; cũng không mặc định giống số tiền là trùng.

## 14. Cách giải thích sao kê theo từng loại sản phẩm

Nguyên tắc đọc Ghi Nợ/Ghi Có vẫn cần đặt trong loại sản phẩm và cấu trúc nghĩa vụ cụ thể.

| Loại sao kê | Các dòng thường gặp | Điểm cần giải thích |
|---|---|---|
| Tài khoản thanh toán | Nộp/rút tiền, chuyển khoản, phí, lãi | Số dư sổ cái, số dư khả dụng, ngày giá trị và khoản giữ |
| Thẻ | Mua hàng, hoàn tiền, phí, rút ATM, điều chỉnh | Phân biệt cấp phép giữ chỗ với quyết toán; số tiền giữ và số tiền quyết toán có thể khác |
| Tiền gửi có kỳ hạn | Gửi tiền, nhập lãi, trả lãi, đáo hạn, tất toán trước hạn | Gốc, lãi tích lũy, lãi thực trả, thuế/phí và ngày đáo hạn |
| Khoản vay | Giải ngân, trả gốc, lãi, phí, điều chỉnh | Dư nợ gốc, lãi phải trả, phần tiền được phân bổ và dư nợ còn lại |
| Tài khoản ngoại tệ | Ghi Nợ/Ghi Có ngoại tệ, quy đổi, phí | Nguyên tệ, tỷ giá, ngày giá trị và số tiền quy đổi |

### 14.1. Sao kê thẻ

Với thẻ, giao dịch có thể xuất hiện ở giai đoạn cấp phép trước khi quyết toán. Khoản giữ chỗ làm giảm khả dụng nhưng chưa chắc đã là bút toán cuối. Khi quyết toán, số tiền có thể khác số tiền giữ ban đầu do tiền boa, tỷ giá hoặc điều chỉnh theo quy tắc mạng thẻ.

Không cộng cả khoản giữ chỗ và khoản quyết toán như hai khoản chi độc lập nếu chúng cùng đại diện một giao dịch. Khi quyết toán, phải tất toán giữ chỗ cũ và ghi nhận số tiền thực tế theo dữ liệu thanh toán.

### 14.2. Sao kê tiền gửi có kỳ hạn

Một dòng trả lãi cần được giải thích theo số dư gốc, kỳ tính lãi, lãi suất, ngày giá trị, thuế và phương thức nhận lãi. Một dòng tất toán cần phân biệt gốc, lãi, khoản khấu trừ và số tiền ròng được chuyển về tài khoản thanh toán.

Nếu tiền gửi đang cầm cố hoặc bị hạn chế, dòng đáo hạn không tự chứng minh chủ sở hữu có thể sử dụng ngay toàn bộ tiền. Cần đối chiếu trạng thái ràng buộc và chỉ dẫn xử lý tiền đáo hạn.

### 14.3. Sao kê khoản vay

Một dòng Ghi Nợ trả nợ có thể được phân bổ vào gốc, lãi, phí hoặc khoản quá hạn theo thứ tự trong hợp đồng. Không được giải thích toàn bộ số tiền khách hàng trả là giảm dư nợ gốc. Cần xem bảng phân bổ và dư nợ sau thanh toán.

## 15. Đối soát dòng sao kê với sổ cái và hệ thống thanh toán

### 15.1. Ba lớp cần khớp

Để giải thích một dòng chuyển tiền, cần đối chiếu ba lớp:

1. **Sổ tài khoản khách hàng:** dòng sao kê, số dư trước/sau và mã bút toán.
2. **Sổ cái kế toán ngân hàng:** tài khoản tiền gửi khách hàng, clearing, phí và tài khoản quyết toán.
3. **Hệ thống thanh toán:** mã lệnh, trạng thái gửi, chấp nhận, từ chối, trả lại và mã giao dịch bên nhận.

Nếu ba lớp không khớp, cần xác định giao dịch đang ở trạng thái chờ hay có sai lệch. Không sửa dòng sao kê độc lập mà không xử lý bút toán và trạng thái thanh toán liên quan.

### 15.2. Các trường hợp đối soát

| Sổ tài khoản khách hàng | Sổ cái/clearing | Hệ thống thanh toán | Kết luận sơ bộ |
|---|---|---|---|
| Đã Ghi Nợ | Đã có bút toán và clearing phải trả | Đã thanh toán | Giao dịch đã đi qua các lớp; xác nhận kết quả cuối |
| Đã Ghi Nợ | Đã có bút toán | Đang chờ | Tiền đã rời số dư khách hàng; tiếp tục theo dõi thanh toán |
| Chưa Ghi Nợ, có giữ chỗ | Chưa có bút toán tiền gửi | Đang chờ | Giao dịch đang xử lý, chưa phải dòng đã hạch toán |
| Đã Ghi Nợ | Có bút toán | Bị từ chối/trả lại | Cần xử lý hoàn trả/đảo nếu tiền phải trả về khách hàng |
| Chưa Ghi Nợ, không giữ | Không có bút toán | Đã thanh toán | Sai lệch nghiêm trọng cần tra soát và xử lý bút toán |
| Hai lần Ghi Nợ cùng mã | Hai bút toán ghi Nợ | Một giao dịch thanh toán | Nghi ngờ ghi Nợ lặp; xác minh và điều chỉnh |

### 15.3. Đối soát số dư

Đối chiếu số dư khách hàng:

~~~text
Số dư cuối ngày
= Số dư đầu ngày
  + tổng Ghi Có đã hạch toán
  - tổng Ghi Nợ đã hạch toán
~~~

Đối chiếu clearing:

- Tổng lệnh đã ghi Nợ phải liên kết được với các khoản phải trả/clearing.
- Các khoản clearing đã thanh toán phải có mã quyết toán tương ứng.
- Lệnh bị trả lại phải có bút toán hoàn trả và trạng thái liên kết.
- Lệnh chưa rõ kết quả phải nằm trong danh sách chờ đối soát, không bị bỏ khỏi báo cáo.

## 16. Giao dịch chưa rõ kết quả và yêu cầu trong tải cao

### 16.1. Timeout không phải kết quả thất bại

Khi khách hàng gửi lệnh và không nhận phản hồi, có thể ngân hàng đã tiếp nhận, giữ tiền hoặc ghi sổ trước khi kết nối bị gián đoạn. Do đó, timeout chỉ cho biết kênh chưa nhận được kết quả; nó không chứng minh giao dịch chưa thực hiện.

Quy trình xử lý:

1. Giữ nguyên mã tham chiếu của lệnh gốc.
2. Tra cứu trạng thái ở kênh tiếp nhận, sổ tài khoản, sổ cái và hệ thống thanh toán.
3. Đối chiếu số tiền, tài khoản nguồn, người thụ hưởng và thời điểm.
4. Nếu đã ghi sổ, trả trạng thái của giao dịch gốc; không ghi Nợ lần nữa.
5. Nếu chưa ghi sổ và không còn xử lý dở dang, tiếp tục hoặc từ chối theo trạng thái hiện tại.
6. Nếu chưa xác định được, giữ trạng thái chờ tra soát và khoản giữ chỗ theo quy tắc.
7. Chỉ giải phóng tiền hoặc tạo bút toán hoàn trả khi có kết quả và căn cứ tương ứng.

### 16.2. Độ trễ cần theo dõi

Ngân hàng nên theo dõi riêng:

- Thời gian tra cứu hồ sơ khách hàng và quyền giao dịch.
- Thời gian kiểm tra số dư khả dụng và hạn mức.
- Thời gian tiếp nhận và phê duyệt lệnh.
- Thời gian tạo giữ chỗ và ghi sổ.
- Thời gian gửi lệnh, nhận phản hồi thanh toán và cập nhật trạng thái.
- Thời gian tạo sao kê và tra cứu giao dịch.
- Thời gian xử lý giao dịch chưa rõ kết quả và đối soát cuối ngày.

Theo dõi p50, p95, p99, tỷ lệ timeout và tỷ lệ giao dịch cần tra soát theo kênh, loại giao dịch và khung giờ. Mục tiêu phải lấy từ SLA của ngân hàng. Ví dụ minh họa, p95 tra cứu dòng giao dịch dưới 1 giây và p95 phản hồi tiếp nhận lệnh dưới 3 giây; đây không phải chuẩn chung cho mọi ngân hàng.

Không dùng thời gian phản hồi trung bình để che khuất các giao dịch có độ trễ cao. Cần theo dõi cả tỷ lệ giao dịch bị treo và tuổi của khoản chờ.

### 16.3. Tính đúng của số dư khi có nhiều lệnh đồng thời

Khi hai lệnh độc lập cùng ghi Nợ một tài khoản, ngân hàng phải kiểm tra trên số dư khả dụng mới nhất. Một lệnh được giữ chỗ hoặc ghi sổ sẽ làm giảm khả dụng của lệnh đến sau.

Yêu cầu:

- Mỗi mã lệnh chỉ tạo tối đa một hiệu ứng ghi sổ.
- Hai lệnh độc lập có mã riêng vẫn được đánh giá riêng.
- Không để hai lệnh cùng sử dụng một số dư cũ.
- Khoản giữ chỗ chuyển thành ghi Nợ hoặc giải phóng đúng một lần.
- Không tiếp tục trừ khoản giữ sau khi giao dịch đã ghi sổ.
- Phí và thuế được hạch toán đúng tài khoản.
- Số dư trên sao kê phải khớp sổ tài khoản và sổ cái.

### 16.4. Đối soát cuối ngày

Danh sách giao dịch chưa rõ kết quả cần có:

- Mã tham chiếu gốc.
- Tài khoản nguồn và người thụ hưởng.
- Số tiền, loại tiền và thời điểm.
- Trạng thái tiếp nhận, giữ chỗ, ghi sổ và clearing.
- Mã bút toán Ghi Nợ/Ghi Có.
- Số dư sổ cái và số dư khả dụng liên quan.
- Người/bộ phận chịu trách nhiệm và thời hạn xử lý.

Các ngoại lệ gồm dòng sao kê không có bút toán, bút toán không có dòng sao kê, lệnh đã ghi Nợ nhưng chưa có trạng thái thanh toán, khoản giữ không được giải phóng, giao dịch bị trả lại nhưng chưa hoàn tiền và hai bút toán Ghi Nợ cùng một mã. Mọi điều chỉnh phải có chứng từ và liên kết với giao dịch gốc.

## 17. Bài thực hành tự đối chiếu

### 17.1. Dữ kiện

Tài khoản Công ty Sao Mai có số dư sổ cái đầu kỳ 52.000.000 đồng. Trong ngày có các phát sinh:

| Thứ tự | Mã tham chiếu | Nội dung | Ghi Nợ | Ghi Có |
|---|---|---|---:|---:|
| 1 | FT261210001 | Thanh toán hóa đơn AP-1287 cho An Phú | 18.500.000 | — |
| 2 | FEE261210001 | Phí chuyển tiền và thuế | 5.500 | — |
| 3 | CR261210015 | Nhận tiền từ khách hàng Đại Phát | — | 12.000.000 |
| 4 | FT261210016 | Thanh toán hóa đơn AP-1291 cho An Phú | 18.500.000 | — |

Giả định cả bốn dòng đã hạch toán, không có khoản đảo/hoàn trả, không có giao dịch khác và không có thấu chi. Tài khoản còn khoản giữ chỗ thẻ 2.000.000 đồng và phong tỏa 3.000.000 đồng chưa phản ánh trong số dư sổ cái.

### 17.2. Yêu cầu tự giải

1. Tính số dư sổ cái cuối ngày.
2. Tính số dư khả dụng cuối ngày.
3. Giải thích vì sao hai dòng chuyển tiền 18.500.000 đồng có thể là hai giao dịch hợp lệ.
4. Nêu bằng chứng cần tra cứu để xác nhận mỗi lệnh được phê duyệt đúng quyền.
5. Nếu FT261210016 bị timeout sau khi ghi sổ và kênh gửi lại cùng mã, ngân hàng phải xử lý thế nào?

### 17.3. Đáp án tự kiểm tra

~~~text
Số dư sổ cái cuối ngày
= 52.000.000
  - 18.500.000
  -      5.500
  + 12.000.000
  - 18.500.000
= 26.994.500 đồng

Số dư khả dụng
= 26.994.500 - 2.000.000 - 3.000.000
= 21.994.500 đồng
~~~

Hai dòng chuyển tiền có mã tham chiếu khác nhau, nội dung hóa đơn khác nhau và được tạo/phê duyệt riêng nên có thể là hai giao dịch độc lập. Cần kiểm tra lệnh gốc, người khởi tạo, phê duyệt, người nhận, chứng từ và trạng thái clearing.

Nếu FT261210016 đã ghi sổ, lần gửi lại cùng mã và cùng nội dung chỉ nhận lại trạng thái giao dịch gốc; không ghi Nợ lần thứ hai. Nếu mã khác và có chỉ thị thanh toán riêng, phải đánh giá như một giao dịch mới trên số dư khả dụng còn lại.

## 18. Cách trả lời khi khách hàng hỏi về một dòng sao kê

Một câu trả lời nghiệp vụ nên nêu rõ:

1. **Giao dịch gì:** chuyển tiền, nộp/rút, thu phí, trả lãi hay điều chỉnh.
2. **Tài khoản nào:** tên chủ tài khoản và số tài khoản được phép hiển thị.
3. **Số tiền và chiều biến động:** ghi Nợ hay ghi Có theo góc nhìn khách hàng.
4. **Thời điểm:** ngày giao dịch, ngày hạch toán và ngày giá trị nếu khác nhau.
5. **Mã tham chiếu:** mã dùng để tra cứu và liên kết chứng từ.
6. **Tác động số dư:** số dư trước/sau và khác biệt giữa sổ cái với khả dụng nếu có.
7. **Trạng thái:** đã ghi sổ, đang chờ, đã thanh toán, bị trả lại hoặc đang tra soát.
8. **Căn cứ:** lệnh, xác thực, phê duyệt và bút toán liên quan.

Không cung cấp dữ liệu của người khác vượt quyền khách hàng được biết. Nếu khách hàng chỉ là người được ủy quyền xem sao kê, phạm vi thông tin được cung cấp phải theo quyền đã đăng ký.

## 19. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau kiểm tra khả năng giải thích một dòng sao kê từ hồ sơ đến bút toán và kết quả thanh toán. Giá trị, thời gian xử lý và biểu phí thực tế phải theo hợp đồng và chính sách ngân hàng.

### 19.1. Nhận diện và giải thích dòng sao kê

1. **Đúng chủ tài khoản:** Dòng sao kê được liên kết với đúng CIF, tài khoản và loại tiền.
2. **Đúng chiều:** Giao dịch chuyển tiền ra hiển thị Ghi Nợ theo góc nhìn khách hàng; tiền vào hiển thị Ghi Có.
3. **Đúng mô tả:** Mã tham chiếu, người thụ hưởng và nội dung lệnh có thể tra cứu từ dòng sao kê.
4. **Phân biệt ngày:** Ngày giao dịch, ngày hạch toán và ngày giá trị được lưu và hiển thị đúng vai trò.
5. **Số dư sau dòng:** Số dư sau giao dịch khớp số dư trước cộng Ghi Có trừ Ghi Nợ đã hạch toán.
6. **Số dư đúng loại:** Sao kê/kênh ghi rõ số dư đang hiển thị là số dư sổ cái hay số dư khả dụng.
7. **Không suy diễn:** Dòng Ghi Nợ không tự chứng minh người nhận đã nhận tiền nếu trạng thái thanh toán chưa xác nhận.

### 19.2. Liên kết hồ sơ, quyền và bút toán

8. **Hồ sơ phù hợp:** Giao dịch có thể được đối chiếu với mục đích, nguồn tiền và nhóm đối tác dự kiến.
9. **Quyền khởi tạo:** Người tạo lệnh có quyền trên tài khoản và loại giao dịch.
10. **Phê duyệt:** Giao dịch đáp ứng ma trận chữ ký, ngưỡng và cấp phê duyệt.
11. **Hạn mức:** Giao dịch được kiểm tra trên hạn mức theo lệnh/ngày/kênh còn hiệu lực.
12. **Bút toán đúng:** Lệnh chuyển tiền ra ghi Nợ tiền gửi khách hàng và Có clearing phải trả theo mô hình hạch toán.
13. **Clearing:** Bút toán thanh toán liên kết được với mã lệnh và trạng thái hệ thống thanh toán.
14. **Phí riêng:** Phí/thuế được thể hiện đúng số tiền, biểu phí và tài khoản thực tế bị ghi Nợ.
15. **Không ghi Nợ sai tài khoản:** Nếu phí được thu từ tài khoản khác, sao kê tài khoản nguồn giao dịch chính không hiển thị phí như khoản đã bị trừ tại đó.

### 19.3. Số dư và trạng thái chờ

16. **Giữ chỗ:** Giao dịch mới giữ chỗ làm giảm số dư khả dụng nhưng không làm giảm số dư sổ cái nếu chưa ghi sổ.
17. **Chuyển giữ thành ghi sổ:** Khi giao dịch thành công, giữ chỗ được tất toán và không trừ khả dụng lần thứ hai.
18. **Giải phóng:** Khi giao dịch thất bại và chưa ghi sổ, khoản giữ được giải phóng đúng một lần.
19. **Giao dịch đã Ghi Nợ nhưng chờ clearing:** Sao kê phản ánh bút toán; trạng thái thanh toán được hiển thị riêng và không bị kết luận thành công sớm.
20. **Ngày giá trị:** Lãi được tính theo ngày giá trị và điều khoản sản phẩm, không lấy nhầm ngày giao dịch.

### 19.4. Chống trùng, tải cao và đối soát

21. **Retry cùng mã:** Cùng mã tham chiếu và cùng nội dung được gửi lại sau timeout trả trạng thái gốc, không tạo dòng sao kê hoặc bút toán Ghi Nợ thứ hai.
22. **Xung đột mã:** Cùng mã nhưng khác tài khoản, số tiền hoặc người thụ hưởng bị từ chối và đưa vào tra soát.
23. **Hai lệnh độc lập:** Hai mã riêng, chỉ thị và phê duyệt riêng được xử lý độc lập nếu đủ số dư và hạn mức.
24. **Cạnh tranh số dư:** Hai lệnh đồng thời không cùng sử dụng một số dư khả dụng cũ để ghi Nợ vượt tiền.
25. **Đối chiếu số dư:** Số dư cuối kỳ khớp số dư đầu kỳ cộng Ghi Có trừ Ghi Nợ đã hạch toán.
26. **Đối chiếu clearing:** Mỗi dòng chuyển tiền có trạng thái clearing hoặc lý do nằm trong danh sách chờ.
27. **Độ trễ:** Báo cáo có p50, p95, p99 và tỷ lệ timeout cho tra cứu, tiếp nhận, ghi sổ, thanh toán và tra soát.
28. **Giao dịch chưa rõ:** Timeout không tự động được coi là thất bại; nhân viên tra cứu được bằng mã tham chiếu trước khi tạo lệnh thay thế.
29. **Ngoại lệ cuối ngày:** Dòng sao kê thiếu bút toán, bút toán thiếu dòng sao kê, giữ chỗ chưa giải phóng và hoàn trả chưa ghi nhận được liệt kê để xử lý.
30. **Dấu vết:** Mọi điều chỉnh/hoàn trả có mã liên kết giao dịch gốc, lý do, người phê duyệt, thời điểm và số tiền.

## 20. Nguyên tắc giải thích xuyên suốt

Một dòng sao kê chỉ được giải thích đầy đủ khi nối được bốn lớp: hồ sơ khách hàng, chỉ thị và quyền giao dịch, bút toán trên tài khoản, trạng thái thanh toán. Hồ sơ cho biết giao dịch có phù hợp với mục đích đã biết hay không; chỉ thị và phê duyệt cho biết ai có quyền yêu cầu; bút toán xác định số dư thay đổi; trạng thái clearing cho biết kết quả chuyển tiền đã đi đến đâu.

Ghi Nợ/Ghi Có trên sao kê được hiểu theo góc nhìn khách hàng. Với tiền gửi, Ghi Nợ làm giảm nghĩa vụ tiền gửi của ngân hàng và Ghi Có làm tăng nghĩa vụ đó. Ngày giao dịch, ngày hạch toán và ngày giá trị phải được phân biệt; số dư sổ cái và số dư khả dụng cũng phải được tách khi có giữ chỗ hoặc phong tỏa.

Một lệnh gửi lại cùng mã không được tạo thêm dòng Ghi Nợ; hai lệnh có mã riêng và được phê duyệt riêng có thể tạo hai dòng hợp lệ, nhưng phải cạnh tranh trên số dư khả dụng mới nhất. Khi kết quả chưa rõ, giữ mã tham chiếu, tra cứu sổ tài khoản, sổ cái và hệ thống thanh toán trước khi giải phóng tiền hoặc tạo lệnh mới. Trong tải cao, tốc độ phản hồi phải đi cùng số dư chính xác và khả năng đối soát đến từng dòng sao kê.
