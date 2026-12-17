# Mua bán ngoại tệ gắn với chuyển tiền hoặc giải ngân

Khi khách hàng chuyển tiền hoặc nhận khoản giải ngân bằng một đồng tiền khác với đồng tiền đang có trong tài khoản, ngân hàng có thể phải thực hiện một giao dịch mua bán ngoại tệ kèm theo. Giao dịch ngoại tệ quyết định số tiền khách hàng phải trả hoặc được nhận; lệnh chuyển tiền hoặc giải ngân quyết định tiền được chuyển đến đâu và nghĩa vụ nào được ghi nhận. Hai nghiệp vụ liên quan chặt chẽ nhưng có trạng thái, mã tham chiếu, thời điểm hiệu lực và bút toán riêng.

Ví dụ, khách hàng có tiền VND và yêu cầu chuyển 1.000 USD ra nước ngoài. Ngân hàng bán 1.000 USD cho khách hàng theo tỷ giá bán chuyển khoản, thu VND từ tài khoản nguồn rồi sử dụng USD để thanh toán qua ngân hàng đại lý. Nếu chỉ nhìn lệnh chuyển tiền, sẽ thiếu thông tin về tỷ giá và số VND bị trừ; nếu chỉ nhìn giao dịch ngoại tệ, sẽ không biết USD được dùng cho lệnh chuyển nào và đã thanh toán cho người hưởng hay chưa.

Bài này tập trung vào mua bán ngoại tệ gắn với chuyển tiền và giải ngân: xác định chiều mua/bán, loại tỷ giá, thời hạn báo giá, nguồn tiền, khoản giữ, hạn mức, phê duyệt, bút toán hai đồng tiền, xử lý hủy/return và đối soát. Cần phân biệt retry cùng chỉ thị với hai lệnh hợp lệ độc lập có cùng số tiền và người hưởng. Khi tải cao, yêu cầu độ trễ theo từng chặng, tính đúng của số dư và cách xử lý giao dịch chưa rõ kết quả. Các mức tỷ giá và tài khoản kế toán trong ví dụ chỉ nhằm minh họa; phải thay bằng biểu tỷ giá, hợp đồng, quy tắc sản phẩm và sơ đồ tài khoản đã được ngân hàng phê duyệt.

## 1. Hai nghiệp vụ và mối liên hệ

### 1.1. Giao dịch mua bán ngoại tệ

Giao dịch ngoại tệ (FX deal) là thỏa thuận đổi một đồng tiền lấy một đồng tiền khác theo tỷ giá, số tiền, ngày giá trị và điều kiện đã xác nhận. Trong nghiệp vụ ngân hàng bán lẻ/doanh nghiệp, khách hàng có thể:

- Bán ngoại tệ cho ngân hàng và nhận VND hoặc một đồng tiền khác.
- Mua ngoại tệ từ ngân hàng bằng VND hoặc một đồng tiền khác.
- Chuyển đổi giữa hai tài khoản ngoại tệ thuộc cùng khách hàng nếu sản phẩm cho phép.
- Mua ngoại tệ để thanh toán chuyển tiền ra nước ngoài.
- Bán ngoại tệ để nhận tiền vào tài khoản hoặc thanh toán một nghĩa vụ bằng đồng tiền khác.
- Chuyển đổi số tiền giải ngân từ đồng tiền khoản vay sang đồng tiền khách hàng nhận, nếu hợp đồng và quy định cho phép.

FX deal cần có mã riêng, hướng mua/bán, cặp tiền, số tiền từng đồng tiền, tỷ giá, phí, ngày giao dịch, ngày giá trị, thời hạn báo giá và trạng thái thực hiện.

### 1.2. Lệnh chuyển tiền

Lệnh chuyển tiền là chỉ thị đưa tiền tới người hưởng hoặc tài khoản đích. Lệnh có thể là chuyển nội bộ, chuyển liên ngân hàng, chuyển quốc tế hoặc chuyển theo lô. Lệnh chuyển tiền cần có mã giao dịch, người gửi, người hưởng, tài khoản nguồn, ngân hàng nhận, số tiền/loại tiền thanh toán, phí, ngày giá trị và trạng thái thanh toán.

Một lệnh chuyển tiền có thể không cần FX nếu đồng tiền nguồn và đồng tiền thanh toán giống nhau. Nếu khác nhau, FX deal có thể được thực hiện trước hoặc đồng thời với lệnh chuyển tiền theo quy trình sản phẩm.

### 1.3. Lệnh giải ngân

Giải ngân là nghiệp vụ ngân hàng thực hiện nghĩa vụ cho vay theo hợp đồng, bằng cách ghi Có vào tài khoản khách hàng hoặc thanh toán cho bên thụ hưởng. Hồ sơ giải ngân phải xác định:

- Đồng tiền ghi nhận dư nợ gốc.
- Số tiền gốc được phê duyệt và số tiền thực tế giải ngân.
- Đồng tiền khách hàng nhận hoặc đồng tiền ngân hàng thanh toán cho bên thụ hưởng.
- Tỷ giá chuyển đổi và bên chịu rủi ro tỷ giá.
- Phí, thuế và khoản khấu trừ được phép.
- Ngày giải ngân, ngày giá trị và lịch trả nợ.
- Tài khoản nhận tiền hoặc tài khoản của bên thụ hưởng.

Không đồng nhất đồng tiền khoản vay với đồng tiền giải ngân. Một khoản vay có thể được định danh bằng VND nhưng tiền được thanh toán bằng ngoại tệ theo hợp đồng; hoặc khoản vay ngoại tệ được quy đổi sang VND để giải ngân. Cách ghi nhận dư nợ và nghĩa vụ trả nợ phải theo hợp đồng.

### 1.4. Quan hệ giữa các mã nghiệp vụ

Một giao dịch chuyển tiền có thể liên kết một FX deal; một khoản giải ngân cũng có thể liên kết một FX deal. Cần lưu riêng:

| Đối tượng | Mã tham chiếu | Câu hỏi nghiệp vụ |
|---|---|---|
| Yêu cầu báo giá | Quote ID | Khách hàng được báo giá nào, trong thời hạn nào? |
| Giao dịch ngoại tệ | FX Deal ID | Ngân hàng mua/bán bao nhiêu, theo tỷ giá nào? |
| Chuyển tiền | Transfer ID | Tiền được gửi cho ai, qua tuyến nào, trạng thái ra sao? |
| Khoản vay | Loan ID/Facility ID | Dư nợ gốc được ghi nhận bằng đồng tiền nào? |
| Lần giải ngân | Disbursement ID | Khoản vay đã được giải ngân bao nhiêu, vào ngày nào? |
| Thanh toán cho bên nhận | Payment/Settlement Reference | Tiền đã rời tài khoản thanh toán và được ngân hàng nhận xác nhận chưa? |

Liên kết mã giúp truy vết từ yêu cầu của khách hàng đến tỷ giá, bút toán, tiền ra/vào và nghĩa vụ cuối cùng. Không dùng một mã duy nhất thay cho toàn bộ các nghiệp vụ nếu việc đó làm mất khả năng nhận diện từng trạng thái.

## 2. Xác định khách hàng mua hay bán ngoại tệ

### 2.1. Cặp tiền và cách đọc tỷ giá

Một cặp tiền có thể được biểu diễn dưới dạng A/B, nghĩa là số đơn vị tiền B cho một đơn vị tiền A. Ví dụ USD/VND = 25.100/25.250 nghĩa là một USD có giá mua và giá bán khác nhau tính bằng VND theo cách niêm yết của ngân hàng.

Trong cách niêm yết thông dụng:

- **Bid (giá mua của ngân hàng):** ngân hàng mua đồng tiền cơ sở A từ khách hàng và trả đồng tiền định giá B.
- **Ask/Offer (giá bán của ngân hàng):** ngân hàng bán đồng tiền cơ sở A cho khách hàng và nhận đồng tiền định giá B.
- **Spread:** chênh lệch giữa giá bán và giá mua của ngân hàng.

Cần kiểm tra quy ước cặp tiền trong bảng tỷ giá của ngân hàng. Không lấy tên cặp tiền rồi suy đoán chiều mua/bán nếu hệ thống đang niêm yết theo cách khác.

### 2.2. Khách hàng mua USD bằng VND

Khách hàng cần USD để chuyển tiền hoặc nhận giải ngân bằng USD trong khi nguồn tiền là VND. Ngân hàng bán USD cho khách hàng và thu VND theo giá bán (ask) áp dụng.

Ví dụ tỷ giá USD/VND được báo:

- Ngân hàng mua USD: 25.100 VND/USD.
- Ngân hàng bán USD: 25.250 VND/USD.

Khách hàng mua 1.000 USD phải trả:

1.000 × 25.250 = 25.250.000 VND.

Nếu phí chuyển tiền là 100.000 VND và thu riêng bằng VND, tổng số tiền cần trích là 25.350.000 VND. Phí không được cộng vào số USD người hưởng nếu thỏa thuận quy định khách hàng chịu phí bằng VND.

### 2.3. Khách hàng bán USD lấy VND

Khách hàng có 1.000 USD và muốn nhận VND. Ngân hàng mua USD từ khách hàng theo giá mua (bid).

Với tỷ giá mua 25.100 VND/USD, số VND trước phí là:

1.000 × 25.100 = 25.100.000 VND.

Không áp dụng giá bán 25.250 VND/USD cho chiều khách hàng bán USD. Dùng sai chiều tỷ giá làm sai số tiền ghi Có khách hàng và kết quả kinh doanh ngoại tệ.

### 2.4. Khi khách hàng chuyển tiền bằng ngoại tệ đang có

Nếu tài khoản nguồn và đồng tiền chuyển giống nhau, không cần chuyển đổi ngoại tệ cho phần tiền gốc. Ví dụ khách hàng có USD và chuyển 1.000 USD từ tài khoản USD; ngân hàng ghi Nợ USD theo lệnh và xử lý thanh toán USD. Phí có thể thu bằng USD hoặc VND theo biểu phí.

Không tạo FX deal giả chỉ để ghi nhận một khoản chuyển tiền cùng đồng tiền. Nếu khách hàng chọn thu phí bằng VND, có thể phát sinh một giao dịch chuyển đổi riêng cho phí nếu sản phẩm quy định.

### 2.5. Khi có hai lần chuyển đổi

Một giao dịch có thể phải qua hai cặp tiền nếu nguồn, đồng tiền thanh toán và đồng tiền nhận khác nhau. Ví dụ tài khoản nguồn EUR, lệnh thanh toán USD và tài khoản nhận nội địa VND. Phải xác định rõ có một hay hai giao dịch FX, tỷ giá từng cặp, thứ tự quy đổi và phí. Không tự quy đổi EUR sang VND rồi VND sang USD nếu ngân hàng có cặp EUR/USD trực tiếp hoặc hợp đồng quy định cách khác.

## 3. Số tiền cố định và số tiền quy đổi

### 3.1. Cố định số tiền người hưởng nhận

Khách hàng chỉ định người hưởng phải nhận đúng 1.000 USD. Số VND khách hàng phải trả phụ thuộc tỷ giá bán tại thời điểm chốt deal, cộng phí theo lựa chọn OUR/SHA/BEN hoặc biểu phí tương ứng.

Nếu tỷ giá thay đổi trước khi khách hàng chấp nhận báo giá, số VND cần trả có thể thay đổi. Sau khi deal được xác nhận và khóa theo điều khoản, không tự ý thay tỷ giá chỉ vì thị trường biến động.

### 3.2. Cố định số tiền nguồn

Khách hàng chỉ định chỉ sử dụng 25.000.000 VND để mua USD. Số USD có thể chuyển phụ thuộc tỷ giá và cách xử lý phí. Với giá bán 25.250 VND/USD, giá trị quy đổi trước phí là khoảng 990,099 USD. Nếu sản phẩm chỉ cho phép hai chữ số thập phân, số tiền có thể là 990,09 USD hoặc 990,10 USD tùy quy tắc làm tròn và giới hạn số tiền.

Ngân hàng phải thông báo rõ số tiền ngoại tệ thực tế và phần VND còn dư/được thu thêm. Nếu khách hàng giới hạn tối đa 25.000.000 VND, quy tắc làm tròn không được khiến số VND bị trích vượt giới hạn; nếu cần làm tròn lên, phải xin khách hàng chấp thuận số tiền nguồn cao hơn. Không hiển thị 1.000 USD như thể khách hàng đã mua đủ nếu số VND được ủy quyền không đủ.

### 3.3. Phí nằm trong hay ngoài số tiền quy đổi

Trước khi xác nhận, cần nêu rõ:

- Phí chuyển tiền thu riêng hay trừ vào số tiền gửi đi.
- Phí ngoại tệ có được tính vào tổng số tiền quy đổi không.
- Khách hàng chọn OUR, SHA hay BEN theo tuyến có hỗ trợ hay không.
- Phí ngân hàng trung gian có thể bị khấu trừ sau khi lệnh rời ngân hàng gửi hay không.
- Phí được thu bằng đồng tiền nào và tỷ giá nào nếu phải quy đổi.

Không tự trừ phí từ số tiền người hưởng phải nhận nếu khách hàng đã chọn phương án đảm bảo người hưởng nhận đủ và tuyến thanh toán hỗ trợ.

### 3.4. Làm tròn và đơn vị tiền tệ

Mỗi đồng tiền có quy tắc số chữ số thập phân và đơn vị thanh toán riêng. Hệ thống cần áp dụng quy tắc làm tròn được ngân hàng phê duyệt cho:

- Số tiền ngoại tệ được mua/bán.
- Số tiền quy đổi sang đồng tiền nguồn.
- Phí và thuế.
- Giá trị ghi sổ và giá trị thanh toán.
- Chênh lệch do làm tròn.

Phải giữ cả tỷ giá, số tiền gốc và số tiền sau làm tròn để có thể giải thích chênh lệch. Không tự làm tròn từng dòng rồi cộng nếu hợp đồng quy định làm tròn trên tổng giao dịch, hoặc ngược lại.

## 4. Báo giá, chốt tỷ giá và hiệu lực giao dịch

### 4.1. Báo giá tham khảo và báo giá có hiệu lực

Báo giá tham khảo giúp khách hàng ước tính số tiền quy đổi; không nhất thiết là cam kết mua/bán. Báo giá có hiệu lực phải xác định được cặp tiền, chiều mua/bán, số tiền, tỷ giá, thời hạn, ngày giá trị và điều kiện áp dụng.

Khách hàng cần biết họ đang xem tỷ giá tham khảo hay đã nhận một báo giá có thể chấp nhận. Không hiển thị một tỷ giá như đã khóa nếu khách hàng chưa xác nhận và ngân hàng chưa chốt deal.

### 4.2. Nội dung tối thiểu của báo giá

Một báo giá cần lưu:

- Quote ID.
- Khách hàng, tài khoản nguồn và tài khoản nhận/đích.
- Cặp tiền và chiều ngân hàng mua/bán.
- Số tiền cố định và số tiền quy đổi.
- Bid/ask hoặc tỷ giá khách hàng được áp dụng.
- Phí, thuế và phương thức chịu phí.
- Ngày giao dịch, ngày giá trị và múi giờ.
- Thời điểm phát hành và thời điểm hết hiệu lực.
- Điều kiện về số dư, hạn mức, phê duyệt và loại giao dịch.
- Kênh báo giá và người/đơn vị có thẩm quyền nếu báo giá thủ công.

Nếu một trường trọng yếu thay đổi, cần phát hành báo giá mới hoặc quy trình sửa đổi được phép; không sửa nội dung báo giá đã khách hàng chấp nhận mà không lưu lịch sử.

### 4.3. Chấp nhận báo giá

Khách hàng chấp nhận báo giá trong thời hạn và theo phương thức xác nhận được quy định. Ngân hàng kiểm tra lại số dư khả dụng, quyền giao dịch, hạn mức ngoại tệ, hạn mức chuyển tiền, phê duyệt và điều kiện của sản phẩm. Tùy sản phẩm, việc chấp nhận có thể đồng thời tạo FX deal và đặt giữ tiền; hoặc tạo giao dịch ngoại tệ trước rồi mới thực hiện chuyển tiền sau.

Cần lưu chính xác thời điểm khách hàng xác nhận, thời điểm ngân hàng nhận được xác nhận và thời điểm deal được chốt. Nếu xác nhận đến sau khi báo giá hết hiệu lực, không tự áp dụng tỷ giá cũ. Phải xin báo giá mới và khách hàng xác nhận lại.

### 4.4. Khóa tỷ giá và giữ tiền

Khi báo giá được chấp nhận, ngân hàng có thể khóa tỷ giá và giữ số tiền nguồn cần thiết. Hai sự kiện phải được quản lý riêng:

- **Khóa tỷ giá:** xác định mức quy đổi theo thỏa thuận trong thời hạn/điều kiện đã chốt.
- **Giữ tiền:** dành số dư khả dụng để bảo đảm khách hàng có đủ nguồn thực hiện.

Khóa tỷ giá không tự động có nghĩa tiền đã bị ghi Nợ. Đặt hold cũng không đồng nghĩa ngoại tệ đã được thanh toán cho người hưởng. Nếu sản phẩm chỉ khóa tỷ giá trong một thời hạn ngắn và không giữ tiền, phải nêu rõ rủi ro số dư không còn đủ khi đến lúc thực hiện.

### 4.5. Báo giá hết hạn hoặc thay đổi điều kiện

Nếu báo giá hết hạn trước khi khách hàng chấp nhận, ngân hàng phát hành báo giá mới. Nếu khách hàng đã chấp nhận và deal đã chốt hợp lệ, thay đổi thị trường không tự làm mất hiệu lực deal, trừ điều kiện đã nêu trong thỏa thuận.

Nếu số tiền, loại tiền, tài khoản nguồn, người hưởng hoặc ngày giá trị thay đổi, phải đánh giá lại báo giá, hạn mức, xác thực và phê duyệt. Thay đổi người hưởng hoặc mục đích chuyển tiền không phải điều chỉnh tỷ giá đơn thuần.

### 4.6. Thay đổi ngày giá trị

Ngày giá trị có thể là ngày giao dịch, ngày làm việc kế tiếp hoặc ngày theo tuyến thanh toán. Ngày nghỉ của ngân hàng, thị trường tiền tệ, đồng tiền hoặc ngân hàng đại lý có thể làm thay đổi ngày thanh toán. Báo giá phải nói rõ ngày giá trị và cách xử lý khi ngày đó không làm việc.

Không dùng tỷ giá của một ngày nhưng âm thầm chuyển ngày giá trị sang ngày khác nếu điều khoản không cho phép. Nếu ngày giá trị thay đổi làm thay đổi tỷ giá/phí, cần tính lại và xác nhận theo thỏa thuận.

## 5. Mua ngoại tệ để chuyển tiền

### 5.1. Luồng nghiệp vụ cơ bản

Khách hàng có VND, yêu cầu chuyển 1.000 USD cho người hưởng. Luồng nghiệp vụ có thể gồm:

1. Tiếp nhận chỉ thị chuyển tiền và hồ sơ mục đích.
2. Kiểm tra người gửi, người hưởng, tài khoản, hạn mức và chứng từ.
3. Báo giá bán USD cho khách hàng; nêu số VND cần trích và phí.
4. Khách hàng xác nhận báo giá và lệnh chuyển.
5. Ngân hàng kiểm tra số dư khả dụng và quyền phê duyệt; đặt hold hoặc ghi nhận theo quy tắc sản phẩm.
6. Chốt FX deal và liên kết với Transfer ID.
7. Ghi nhận nghĩa vụ thanh toán USD, gửi lệnh qua tuyến thanh toán.
8. Đối soát Nostro/clearing, phí và trạng thái người hưởng.
9. Đóng FX deal và lệnh chuyển theo bằng chứng thanh toán; xử lý ngoại lệ nếu có.

Có sản phẩm thực hiện bước FX và transfer trong một giao dịch tổng hợp. Dù vậy, hồ sơ vẫn phải cho biết phần nào là đổi tiền, phần nào là thanh toán ra ngoài.

### 5.2. Ví dụ số tiền và số dư

Giả định:

- Tài khoản nguồn A có 40.000.000 VND khả dụng.
- Khách hàng yêu cầu người hưởng nhận 1.000 USD.
- Tỷ giá bán USD được chốt là 25.250 VND/USD.
- Phí chuyển tiền thu riêng là 100.000 VND.
- Khách hàng chịu toàn bộ phí ngân hàng gửi; phí ngân hàng trung gian nếu phát sinh sẽ xử lý theo thỏa thuận riêng.

Số VND mua 1.000 USD là 25.250.000 VND. Tổng cần trích từ A là 25.350.000 VND.

| Chỉ tiêu | Trước giao dịch | Sau khi đặt hold |
|---|---:|---:|
| Số dư sổ cái A | 40.000.000 VND | 40.000.000 VND |
| Hold FX và chuyển tiền | 0 VND | 25.350.000 VND |
| Số dư khả dụng A | 40.000.000 VND | 14.650.000 VND |

Khi ghi Nợ, ngân hàng chuyển hold thành các khoản ghi nhận theo nghiệp vụ: 25.250.000 VND cho giá trị mua USD và 100.000 VND phí. Không tiếp tục trừ khả dụng thêm 25.350.000 VND sau khi hold đã được chuyển hóa.

### 5.3. Nếu chỉ đủ tiền mua ngoại tệ nhưng không đủ phí

Nếu khách hàng có 25.300.000 VND khả dụng, đủ tiền mua 1.000 USD nhưng thiếu phí 100.000 VND, ngân hàng xử lý theo điều khoản:

- Từ chối toàn bộ nếu phí là điều kiện bắt buộc để thực hiện lệnh.
- Cho phép khách hàng chọn phương án phí khác nếu sản phẩm hỗ trợ.
- Cho phép thu phí từ tài khoản khác chỉ khi khách hàng đã chỉ định và tài khoản đủ điều kiện.

Không tự giảm số USD người hưởng nhận để bù phí nếu khách hàng đã chỉ định số tiền nhận cố định.

### 5.4. Nếu khách hàng cố định số tiền VND

Nếu khách hàng chỉ định dùng đúng 25.000.000 VND để chuyển, ngân hàng tính số USD theo tỷ giá đã chốt và quy tắc làm tròn. Khách hàng phải xác nhận số USD cuối cùng. Nếu phí được thu riêng, phải kiểm tra thêm khả dụng; nếu phí được trừ trong 25.000.000 VND, số USD chuyển sẽ thấp hơn. Không tự suy đoán cách phân bổ.

### 5.5. Khi nguồn là tài khoản ngoại tệ khác

Nếu khách hàng có EUR nhưng muốn chuyển USD, ngân hàng xác định cặp EUR/USD và chiều giao dịch. Không lấy tỷ giá USD/VND rồi quy đổi vòng qua VND trừ khi quy trình/biểu tỷ giá quy định. Cần xác định tài khoản EUR có đủ khả dụng, phí thu bằng đồng tiền nào và tài khoản Nostro nào được sử dụng để thanh toán USD.

## 6. Bán ngoại tệ khi khách hàng nhận hoặc chuyển VND

### 6.1. Khách hàng nhận VND từ nguồn USD

Khách hàng có 1.000 USD và muốn nhận VND. Ngân hàng mua 1.000 USD theo giá mua 25.100 VND/USD. Số tiền quy đổi trước phí là 25.100.000 VND.

Ngân hàng cần xác định USD được ghi Nợ từ tài khoản khách hàng hay nhận từ một khoản chuyển đến; VND được ghi Có vào tài khoản nào; phí thu riêng hay khấu trừ; và giao dịch có cần chờ tiền USD thực nhận hay không.

### 6.2. Chuyển tiền USD vào, ghi Có VND

Nếu khách hàng nhận 1.000 USD từ nước ngoài nhưng chỉ thị ngân hàng quy đổi sang VND và ghi Có tài khoản VND, cần phân biệt:

- Ngân hàng đã nhận được USD thực tế hay mới có thông báo chuyển tiền.
- Số tiền USD thực nhận sau phí trung gian.
- Tỷ giá mua USD áp dụng và thời điểm chốt.
- Phí nhận tiền, phí ngân hàng đại lý và khoản khấu trừ.
- Số VND thực ghi Có.

Không quy đổi dựa trên số tiền thông báo nếu tiền thực nhận thấp hơn hoặc giao dịch chưa được quyết toán.

### 6.3. Ví dụ số tiền thực nhận thấp hơn

Giả sử thông báo chuyển đến là 1.000 USD nhưng Nostro chỉ nhận 985 USD do ngân hàng trung gian khấu trừ 15 USD. Nếu khách hàng đã chọn quy đổi toàn bộ số tiền thực nhận và tỷ giá mua là 25.100 VND/USD, giá trị quy đổi là:

985 × 25.100 = 24.723.500 VND.

Ngân hàng phải giải thích số tiền thực nhận, phí bị khấu trừ và số VND ghi Có. Không tính 1.000 USD rồi ghi Có 25.100.000 VND nếu ngân hàng chỉ nhận 985 USD, trừ khi có cơ chế ứng trước hoặc cam kết riêng được phê duyệt.

### 6.4. Khách hàng bán ngoại tệ để trả nghĩa vụ VND

Khách hàng có thể bán USD lấy VND để trả nợ, thanh toán hóa đơn hoặc chuyển khoản nội địa. Cần liên kết FX deal với nghĩa vụ VND và kiểm tra khoản tiền sau quy đổi có đủ cho số phải trả, phí và khoản giữ hay không. Nếu số VND nhận được thấp hơn nghĩa vụ, không tự ghi nhận đã thanh toán đủ.

## 7. Mua bán ngoại tệ gắn với giải ngân khoản vay

### 7.1. Phân biệt đồng tiền khoản vay và đồng tiền giải ngân

Hợp đồng phải xác định đồng tiền của dư nợ gốc. Đồng tiền giải ngân là đồng tiền thực tế khách hàng hoặc bên thụ hưởng nhận được. Hai đồng tiền có thể giống hoặc khác nhau.

Ví dụ:

- Khoản vay gốc 505.000.000 VND, ngân hàng bán 20.000 USD để thanh toán cho nhà cung cấp. Giá trị USD được xác định theo tỷ giá thỏa thuận tương ứng 505.000.000 VND.
- Khoản vay gốc 20.000 USD, ngân hàng giải ngân VND cho khách hàng theo tỷ giá đã thỏa thuận. Dư nợ vẫn được quản lý bằng USD nếu hợp đồng quy định, còn VND là số tiền giải ngân quy đổi.

Không tự đổi đồng tiền dư nợ chỉ vì khách hàng nhận tiền bằng đồng tiền khác.

### 7.2. Khoản vay VND, giải ngân bằng USD

Giả định hợp đồng cho phép khoản vay gốc 505.000.000 VND được thanh toán bằng 20.000 USD theo tỷ giá thỏa thuận 25.250 VND/USD. Ngân hàng cần kiểm tra:

- Hạn mức tín dụng và điều kiện giải ngân.
- Số tiền gốc VND còn được giải ngân.
- Chứng từ và người thụ hưởng của khoản giải ngân.
- Tỷ giá áp dụng, ngày giá trị và phí.
- Số USD thực tế cần thanh toán.
- Phần chênh lệch hoặc phí không thuộc dư nợ gốc.

Nếu 20.000 USD được thanh toán đủ, khoản vay ghi nhận tăng dư nợ gốc 505.000.000 VND theo hợp đồng. Không ghi dư nợ thành 20.000 USD chỉ vì bên thụ hưởng nhận USD.

### 7.3. Khoản vay USD, giải ngân bằng VND

Giả định khoản vay gốc 20.000 USD, hợp đồng cho phép giải ngân vào tài khoản VND theo tỷ giá 25.250 VND/USD. Số VND quy đổi là 505.000.000 VND trước phí/khấu trừ.

Dư nợ gốc được ghi nhận là 20.000 USD nếu hợp đồng quy định; khoản VND ghi Có là số tiền giải ngân quy đổi. Khách hàng phải được thông báo nghĩa vụ trả nợ bằng USD, cách quy đổi khi thu nợ bằng VND và ai chịu rủi ro khi tỷ giá thay đổi.

Không dùng 505.000.000 VND làm số dư gốc của khoản vay USD. Nếu khách hàng trả nợ bằng VND, ngân hàng sẽ cần một giao dịch quy đổi theo điều khoản vào ngày trả nợ.

### 7.4. Giải ngân thẳng cho nhà cung cấp

Nếu ngân hàng thanh toán ngoại tệ trực tiếp cho nhà cung cấp, cần liên kết Loan ID, Disbursement ID, FX Deal ID và Transfer ID. Tiền vay không nhất thiết được ghi Có vào tài khoản thanh toán của khách hàng trước; ngân hàng có thể ghi nhận khoản phải thu cho vay và nghĩa vụ thanh toán cho bên thụ hưởng.

Hồ sơ phải chứng minh khoản giải ngân đúng mục đích, đúng người hưởng, đúng số tiền và đúng đồng tiền được phê duyệt. Nếu người hưởng hoặc số tiền thay đổi, cần phê duyệt lại theo hợp đồng và thẩm quyền.

### 7.5. Giải ngân nhiều đợt

Một khoản vay có thể giải ngân nhiều đợt, mỗi đợt có số tiền, tỷ giá, ngày giá trị và người hưởng khác nhau. Không dùng một tỷ giá cho tất cả các đợt nếu hợp đồng quy định chốt tỷ giá tại từng lần giải ngân. Mỗi đợt phải có mã riêng và được tính vào tổng hạn mức đã giải ngân.

Nếu một đợt được gửi lại do timeout, tra cứu Disbursement ID/FX Deal ID gốc; không giải ngân hoặc đổi ngoại tệ lần hai. Đợt tiếp theo là nghĩa vụ độc lập khi có chỉ thị và phê duyệt riêng.

### 7.6. Lãi, phí và nghĩa vụ trả nợ

Cần xác định lãi tính trên dư nợ bằng đồng tiền nào, ngày bắt đầu tính lãi, phí giải ngân và phí chuyển tiền. Nếu đồng tiền dư nợ khác đồng tiền khách hàng nhận, tỷ giá quy đổi khi trả nợ có thể làm số VND cần trả thay đổi. Không dùng tỷ giá giải ngân để tính mọi kỳ trả nợ nếu hợp đồng không quy định.

## 8. Số dư, hold và hạn mức trong chuỗi FX-transfer/disbursement

### 8.1. Tài khoản nguồn và số dư khả dụng

Trước khi chốt deal hoặc thực hiện thanh toán, ngân hàng xác định tài khoản nguồn, loại tiền, số dư sổ cái, số dư khả dụng, hold khác, phong tỏa, số dư tối thiểu và hạn mức thấu chi. Với giao dịch mua ngoại tệ, nguồn tiền có thể là VND; với giao dịch bán ngoại tệ, nguồn tiền có thể là tài khoản ngoại tệ.

Số dư cần đủ cho cả giá trị quy đổi và các khoản phí khách hàng phải chịu. Nếu phí thu bằng đồng tiền khác, cần tính đúng số tiền và tỷ giá phí. Không dùng số dư sổ cái thay cho số dư khả dụng.

### 8.2. Thời điểm đặt hold

Tùy sản phẩm, hold có thể được đặt khi khách hàng chấp nhận báo giá, khi lệnh chuyển được phê duyệt hoặc ngay trước khi ghi Nợ. Điều khoản cần nêu mốc hold và thời điểm giải phóng nếu:

- Báo giá hết hạn mà chưa chốt deal.
- Khách hàng hủy lệnh trước khi FX được thực hiện.
- Lệnh chuyển bị từ chối trước khi tiền rời ngân hàng.
- Giao dịch đã ghi Nợ nhưng đang chờ settlement.
- Một phần tiền được thanh toán và phần còn lại bị return.

Hold phải gắn với đúng FX Deal ID/Transfer ID. Không giữ cùng một khoản hai lần chỉ vì hai hệ thống cùng theo dõi FX và transfer.

### 8.3. Hạn mức ngoại tệ và hạn mức chuyển tiền

Cần kiểm tra riêng:

- Hạn mức mua/bán ngoại tệ theo khách hàng, sản phẩm, mục đích và quy định.
- Hạn mức chuyển tiền theo kênh, ngày, loại tiền và người hưởng.
- Hạn mức giải ngân theo hợp đồng tín dụng và lịch giải ngân.
- Hạn mức phê duyệt theo số tiền quy đổi hoặc giá trị gốc.
- Hạn mức tổng các giao dịch đã thực hiện và đang chờ.

Một lệnh có thể đủ hạn mức chuyển tiền nhưng không đủ hạn mức mua ngoại tệ; hoặc đủ hạn mức FX nhưng không đáp ứng điều kiện chuyển tiền. Phải kiểm tra tất cả giới hạn liên quan trước khi cam kết thực hiện.

### 8.4. Quyền phê duyệt

Quyền phê duyệt có thể phụ thuộc số tiền, cặp tiền, khách hàng, mục đích, tỷ giá, biên độ giá, tuyến thanh toán và loại khoản vay. Giao dịch ngoài biên độ tỷ giá hoặc vượt thẩm quyền cần cấp duyệt phù hợp. Không chia nhỏ một giao dịch thành nhiều deal để né hạn mức hoặc maker-checker.

Với khách hàng doanh nghiệp, người lập lệnh FX, người duyệt chuyển tiền và người duyệt giải ngân có thể là các vai trò khác nhau. Cần xác định một phê duyệt bao phủ nghiệp vụ nào và không tái sử dụng phê duyệt cho giao dịch mới không cùng phạm vi.

### 8.5. Nhiều giao dịch đồng thời trên một tài khoản

Nếu khách hàng có hai lệnh độc lập cùng lúc, mỗi lệnh phải được kiểm tra trên số dư khả dụng sau các hold đã được chấp nhận. Ví dụ tài khoản có 40.000.000 VND; hai lệnh độc lập mỗi lệnh cần 25.350.000 VND. Không thể chấp nhận cả hai nếu không có hạn mức hợp lệ, dù mỗi lệnh riêng lẻ nhỏ hơn số dư ban đầu.

Nếu yêu cầu thứ hai là retry cùng chỉ thị của yêu cầu thứ nhất, không đặt hold mới và không tiêu thụ hạn mức lần hai. Phải xác định tính duy nhất của chỉ thị trước khi phân bổ số dư.

## 9. Phí, thuế và chi phí liên quan

### 9.1. Spread ngoại tệ

Spread là một phần trong giá mua/bán ngân hàng báo cho khách hàng. Không ghi nhận spread như một khoản phí riêng nếu sản phẩm thể hiện spread trong tỷ giá. Nếu có phí giao dịch FX riêng, phải trình bày tách biệt.

### 9.2. Phí chuyển tiền và phí ngân hàng đại lý

Phí chuyển tiền của ngân hàng gửi, phí ngân hàng trung gian và phí ngân hàng nhận là các khoản khác nhau. Cần xác định bên chịu phí theo OUR/SHA/BEN hoặc lựa chọn tương đương. Phí bị khấu trừ từ số tiền chuyển không được tự động coi là chênh lệch tỷ giá.

### 9.3. Phí giải ngân

Phí giải ngân, phí cam kết, phí thu xếp hoặc phí chuyển tiền có thể được thu riêng hoặc khấu trừ vào số tiền giải ngân nếu hợp đồng cho phép. Nếu khấu trừ phí, phải phân biệt số tiền gốc khoản vay được giải ngân với số tiền thực nhận của khách hàng/nhà cung cấp.

### 9.4. Phí khi giao dịch bị hủy hoặc return

Nếu FX deal đã chốt nhưng transfer bị hủy, có thể phát sinh chi phí unwind hoặc chênh lệch tỷ giá tùy điều khoản. Không thu phí hủy hoặc phí FX nếu hợp đồng/biểu phí không có căn cứ. Nếu transfer đã gửi và bị return, phí correspondent đã phát sinh cần được đối chiếu bằng chứng và phân bổ theo thỏa thuận.

### 9.5. Thuế và cách hiển thị

Các khoản thuế/phí áp dụng tùy sản phẩm và quy định. Hệ thống phải phân biệt tiền gốc, phí, thuế và spread; hiển thị số tiền khách hàng phải trả và số tiền người hưởng nhận theo cách rõ ràng. Không gộp tất cả vào một dòng “chênh lệch” không giải thích được.

## 10. Bút toán và biến động số dư

### 10.1. Nguyên tắc ghi nhận

Một chuỗi FX và chuyển tiền có thể tạo nhiều sự kiện tài chính:

1. Đặt hold trên tài khoản nguồn.
2. Chốt FX deal.
3. Ghi Nợ đồng tiền nguồn.
4. Ghi nhận nghĩa vụ hoặc số dư ngoại tệ cần thanh toán.
5. Thanh toán qua tài khoản Nostro/clearing.
6. Thu phí.
7. Nhận return hoặc điều chỉnh nếu có.

Bút toán thực tế phụ thuộc sơ đồ tài khoản đa tiền tệ và cách ngân hàng quản lý vị thế ngoại tệ. Các bảng dưới đây mô tả sự kiện và tài khoản đối ứng khái niệm; không thay thế hệ thống tài khoản kế toán của ngân hàng.

### 10.2. Khách hàng mua USD bằng VND để chuyển đi

Với ví dụ 1.000 USD × 25.250 = 25.250.000 VND, phí 100.000 VND:

| Sự kiện | Tài khoản/đối tượng chịu tác động | Biến động |
|---|---|---|
| Đặt hold | Tài khoản VND của khách hàng | Khả dụng giảm 25.350.000 VND; sổ cái chưa đổi |
| Chốt FX | Hồ sơ FX deal | Ghi nhận nghĩa vụ bán 1.000 USD và thu 25.250.000 VND theo tỷ giá chốt |
| Ghi Nợ nguồn | Tiền gửi phải trả khách hàng bằng VND | Giảm 25.250.000 VND |
| Thu phí | Tiền gửi phải trả khách hàng bằng VND và tài khoản thu phí | Giảm thêm 100.000 VND theo biểu phí |
| Gửi thanh toán | Tài khoản FX payable/clearing USD | Giảm nghĩa vụ USD khi thanh toán |
| Quyết toán | Nostro USD | Giảm tài sản USD theo giá trị thanh toán thực tế |

Ở sổ chi tiết, FX deal và transfer phải liên kết với nhau. Không ghi Nợ VND lần nữa khi transfer gửi đi nếu khoản tiền đã được thu qua FX deal và được chuyển vào nghĩa vụ thanh toán USD.

### 10.3. Khách hàng bán USD và nhận VND

Với ví dụ khách hàng bán 1.000 USD theo giá mua 25.100 VND/USD:

| Sự kiện | Tài khoản/đối tượng chịu tác động | Biến động |
|---|---|---|
| Đặt hold (nếu có) | Tài khoản USD khách hàng | Khả dụng USD giảm 1.000 USD |
| Chốt FX | Hồ sơ FX deal | Ghi nhận ngân hàng mua 1.000 USD và trả 25.100.000 VND |
| Ghi Nợ USD | Tiền gửi phải trả khách hàng bằng USD | Giảm 1.000 USD |
| Ghi Có VND | Tiền gửi phải trả khách hàng bằng VND | Tăng 25.100.000 VND trước phí |
| Thu phí | Tài khoản phí theo biểu phí | Giảm số tiền được ghi Có hoặc thu riêng theo thỏa thuận |

Nếu USD đến từ chuyển tiền quốc tế, chỉ ghi Có VND sau khi có căn cứ nhận tiền và chốt tỷ giá theo quy trình. Không ghi Có VND chỉ từ thông báo chuyển tiền khi Nostro chưa nhận giá trị, trừ khi ngân hàng có cơ chế ứng trước được phê duyệt.

### 10.4. Bút toán khái niệm cho hai chân ngoại tệ

Trong hệ thống kế toán đa tiền tệ, giao dịch chuyển đổi cần được phản ánh theo từng đồng tiền và quy đổi sang đồng tiền hạch toán của ngân hàng. Ví dụ khách hàng mua USD bằng VND:

- Chân VND: ghi giảm nghĩa vụ tiền gửi VND của khách hàng và ghi nhận đối ứng vào tài khoản ngoại hối/clearing theo sơ đồ tài khoản.
- Chân USD: ghi nhận nghĩa vụ USD phải thanh toán cho khách hàng/lệnh chuyển; khi thanh toán, tất toán nghĩa vụ USD và ghi giảm Nostro USD.
- Chênh lệch do tỷ giá, spread và định giá vị thế được ghi nhận theo chính sách kế toán ngoại hối.

Không tự chọn một tài khoản doanh thu để cân bằng mọi giao dịch FX. Phải xác định vị thế, tài khoản trung gian, ngày giá trị, đồng tiền hạch toán và quy tắc ghi nhận chênh lệch tỷ giá.

### 10.5. Khoản vay VND giải ngân bằng USD

Giả sử dư nợ gốc được phê duyệt 505.000.000 VND và ngân hàng thanh toán 20.000 USD theo tỷ giá 25.250 VND/USD. Sự kiện kế toán khái niệm:

| Chân nghiệp vụ | Tài khoản | Biến động |
|---|---|---|
| Ghi nhận khoản cho vay | Khoản phải thu cho vay VND | Tăng dư nợ gốc 505.000.000 VND |
| Nghĩa vụ thanh toán | FX payable/clearing USD | Ghi nhận nghĩa vụ thanh toán 20.000 USD |
| Thanh toán nhà cung cấp | Nostro USD | Giảm 20.000 USD khi thanh toán |
| Phí giải ngân (nếu có) | Tài khoản phí và khoản phải trả/tiền gửi | Ghi riêng theo hợp đồng |

Dư nợ khoản vay vẫn là 505.000.000 VND nếu hợp đồng quy định khoản vay VND. Không ghi dư nợ 20.000 USD chỉ vì nhà cung cấp nhận USD.

### 10.6. Khoản vay USD giải ngân bằng VND

Nếu khoản vay gốc 20.000 USD, giải ngân VND 505.000.000 VND theo tỷ giá 25.250:

| Chân nghiệp vụ | Tài khoản | Biến động |
|---|---|---|
| Ghi nhận khoản cho vay | Khoản phải thu cho vay USD | Tăng dư nợ gốc 20.000 USD |
| Quy đổi giải ngân | FX payable/clearing theo hai đồng tiền | Ghi nhận nghĩa vụ VND tương ứng 505.000.000 VND |
| Ghi Có khách hàng | Tiền gửi phải trả khách hàng VND | Tăng 505.000.000 VND trước phí/khấu trừ |
| Phí/khấu trừ | Tài khoản phí và các khoản phải thu | Ghi riêng theo hợp đồng |

Nếu khách hàng nhận VND nhưng phải trả nợ USD, số VND cần trả trong tương lai phụ thuộc tỷ giá áp dụng khi thanh toán, trừ khi hợp đồng quy định cơ chế khác. Rủi ro tỷ giá phải được giải thích trong hồ sơ và thông báo.

### 10.7. Hold chuyển thành bút toán

Khi một khoản hold được chuyển thành ghi Nợ, phải giải phóng hoặc chuyển hóa đúng khoản hold đã đặt. Ví dụ đã hold 25.350.000 VND cho FX và phí, khi ghi Nợ đúng số tiền đó thì khả dụng không được giảm thêm 25.350.000 VND lần thứ hai. Nếu phí thay đổi hoặc số tiền thực hiện thấp hơn, giải phóng phần hold dư và ghi rõ chênh lệch.

## 11. Hủy, sửa đổi, hết hạn và return

### 11.1. Hủy trước khi chốt FX deal

Nếu khách hàng chưa chấp nhận báo giá hoặc deal chưa được chốt, có thể hủy yêu cầu theo quy tắc. Không ghi nhận giao dịch mua/bán ngoại tệ; giải phóng hold nếu đã đặt. Lưu trạng thái quote hết hạn/hủy và lý do.

### 11.2. FX deal đã chốt nhưng transfer chưa gửi

Nếu FX deal đã chốt và ngân hàng đã nhận cam kết mua/bán ngoại tệ, việc hủy transfer không tự động hủy FX deal. Cần kiểm tra điều khoản hủy, trạng thái tiền và khả năng unwind. Nếu được phép unwind, xác định tỷ giá áp dụng, phí và chênh lệch. Không mặc định đảo lại theo tỷ giá ban đầu nếu thỏa thuận quy định giao dịch đảo theo tỷ giá hiện tại.

### 11.3. Transfer đã gửi ra ngoài

Nếu lệnh đã gửi qua ngân hàng đại lý/hệ thống thanh toán, yêu cầu hủy có thể trở thành recall/tra soát. Ngân hàng phải theo dõi trạng thái tiền và xác nhận từ đối tác. Không ghi Có lại khách hàng chỉ vì đã gửi yêu cầu hủy.

### 11.4. Transfer bị return

Khi tiền ngoại tệ thực sự quay về, ngân hàng xác định số tiền thực nhận, loại tiền, phí correspondent và ngày giá trị. Nếu FX deal ban đầu đã hoàn tất, việc đổi lại ngoại tệ sang VND có thể là giao dịch mới hoặc nghiệp vụ unwind theo hợp đồng. Cần xác định:

- Return về bằng đồng tiền nào.
- Số tiền thực nhận sau phí.
- Tỷ giá nào áp dụng cho việc quy đổi lại.
- Khách hàng chịu hay ngân hàng chịu phí/chênh lệch.
- Có quyền đối trừ với khoản tạm ứng hoặc khoản phải thu nào không.
- Số tiền cuối cùng ghi Có cho khách hàng.

Không hoàn đúng số VND ban đầu một cách tự động nếu số ngoại tệ return, phí hoặc tỷ giá khác với giao dịch gốc.

### 11.5. Return một phần

Nếu chỉ một phần tiền được return, phần đã thanh toán và phần được trả lại phải được quản lý riêng. Không đóng toàn bộ transfer hoặc FX deal nếu còn phần thanh toán chưa rõ. Tính toán phí/tỷ giá theo phần tiền thực nhận và điều khoản.

### 11.6. Sai thông tin người hưởng hoặc tài khoản nhận

Nếu người hưởng/tài khoản đích sai, cần xác định có thể sửa thông điệp hay phải hủy và lập lệnh mới. Nếu FX deal đã chốt, thay đổi người hưởng không nhất thiết làm thay đổi tỷ giá nhưng có thể làm thay đổi phí, ngày giá trị hoặc điều kiện kiểm soát. Không dùng cùng Transfer ID để thay đổi một chỉ thị trọng yếu mà không có quy trình amendment được phê duyệt.

### 11.7. Báo giá hết hạn trong khi chờ chứng từ

Nếu khách hàng chưa chấp nhận báo giá mà hồ sơ chuyển tiền còn thiếu, báo giá có thể hết hạn. Sau khi đủ chứng từ, ngân hàng phát hành báo giá mới. Nếu khách hàng đã chốt FX deal trước khi phát sinh yêu cầu bổ sung hồ sơ, xử lý theo điều khoản deal và quy trình kiểm soát; không tự repricing chỉ vì RFI kéo dài nếu deal đã có hiệu lực và không có điều khoản cho phép.

## 12. Retry và phân biệt hai giao dịch độc lập

### 12.1. Retry cùng chỉ thị FX/transfer

Một chỉ thị có thể được gửi lại do timeout, mất kết nối hoặc khách hàng bấm lại. Nếu cùng mã chỉ thị và cùng dữ liệu trọng yếu, đây là retry. Ngân hàng phải tra cứu FX Deal ID và Transfer ID gốc, trả trạng thái hiện tại và bảo đảm:

- Chỉ một FX deal được chốt cho cùng chỉ thị.
- Chỉ một lần giữ/ghi Nợ nguồn cho cùng nghĩa vụ.
- Không mua/bán ngoại tệ lần hai.
- Không gửi hai lệnh thanh toán cho cùng chỉ thị.
- Không thu phí giao dịch lần hai.
- Không tiêu thụ hạn mức ngoại tệ/chuyển tiền lần hai.

Nếu lần gửi trước đã chốt tỷ giá và ghi nhận FX deal nhưng phản hồi về kênh bị mất, lần retry phải trả lại deal gốc, không lấy tỷ giá thị trường mới.

### 12.2. Cùng mã nhưng dữ liệu thay đổi

Nếu cùng mã nhưng số tiền, cặp tiền, tài khoản nguồn, người hưởng hoặc đồng tiền thanh toán thay đổi, báo xung đột. Không ghi đè deal gốc. Nếu cần sửa, thực hiện amendment hợp lệ hoặc hủy/lập chỉ thị mới theo trạng thái giao dịch.

### 12.3. Hai lệnh độc lập cùng số tiền và người hưởng

Hai lệnh có mã riêng, được khách hàng xác nhận riêng và phục vụ hai nghĩa vụ khác nhau là hai giao dịch độc lập, dù cùng tài khoản nguồn, người hưởng, số tiền và tỷ giá. Mỗi lệnh có thể cần một FX deal riêng, hold riêng, kiểm tra hạn mức riêng và phí theo biểu phí.

Ví dụ doanh nghiệp có hai hóa đơn INV-1001 và INV-1002, mỗi hóa đơn 1.000 USD cho cùng nhà cung cấp. Doanh nghiệp lập hai Transfer ID riêng và hai FX Deal ID riêng. Ngân hàng không được gộp thành một khoản 2.000 USD nếu chỉ thị và chứng từ yêu cầu hai khoản riêng; cũng không được từ chối lệnh thứ hai chỉ vì số tiền/người hưởng giống lệnh thứ nhất.

### 12.4. Một FX deal cấp tiền cho nhiều transfer

Nếu sản phẩm cho phép khách hàng mua một tổng lượng ngoại tệ rồi phân bổ cho nhiều lệnh chuyển, phải có chỉ thị phân bổ rõ ràng. Ví dụ một FX deal mua 2.000 USD có thể tài trợ hai transfer 1.000 USD nếu khách hàng xác nhận và quy tắc cho phép. Khi đó:

- FX Deal ID là một giao dịch mua 2.000 USD.
- Mỗi transfer có mã riêng.
- Tổng phân bổ không vượt 2.000 USD.
- Phần chưa phân bổ được theo dõi như số dư ngoại tệ/chờ sử dụng theo sản phẩm.
- Không tạo thêm FX deal cho retry của từng transfer.

Không tự gộp hai chỉ thị độc lập thành một FX deal nếu việc đó làm thay đổi báo giá, phí, hạn mức hoặc quyền phê duyệt.

### 12.5. Bảng phân biệt

| Trường hợp | Dấu hiệu | Cách xử lý |
|---|---|---|
| Cùng mã, cùng dữ liệu, gửi lại | Retry của một chỉ thị | Trả trạng thái gốc; không FX, hold, ghi Nợ hoặc transfer lần hai |
| Cùng mã, tỷ giá/amount/beneficiary thay đổi | Xung đột | Không ghi đè; amendment hợp lệ hoặc mã mới |
| Hai mã transfer riêng, hai hóa đơn riêng | Hai ý định độc lập | Hai lệnh và FX deal theo chỉ thị; kiểm tra tổng số dư/hạn mức |
| Hai transfer cùng người hưởng, cùng số tiền nhưng khác kỳ | Hai nghĩa vụ | Xử lý riêng theo kỳ và chứng từ |
| Một FX deal được phân bổ cho hai transfer | Một giao dịch FX, nhiều lệnh thanh toán | Theo dõi tổng ngoại tệ mua và từng phần phân bổ |
| Transfer retry sau khi FX đã chốt | Cùng FX Deal ID và Transfer ID | Không dùng tỷ giá mới, không mua ngoại tệ lần hai |
| Transfer mới sau khi lệnh cũ đã return | Mã mới, chỉ thị mới | Báo giá, xác thực, hạn mức và phê duyệt lại theo quy tắc |

## 13. Ngoại lệ và quyết định nghiệp vụ

| Tình huống | Rủi ro | Hướng xử lý |
|---|---|---|
| Báo giá hết hạn trước khi khách hàng xác nhận | Dùng sai tỷ giá | Phát báo giá mới; yêu cầu xác nhận lại |
| Khách hàng xác nhận sau hạn nhưng hệ thống nhận muộn | Chốt deal sai hiệu lực | Kiểm tra timestamp và múi giờ; không tự áp dụng giá cũ |
| Đủ tiền mua ngoại tệ nhưng thiếu phí | Ghi Nợ không đủ điều kiện | Từ chối hoặc xin khách hàng chọn phương án phí hợp lệ |
| Số dư bị giảm bởi lệnh khác sau khi báo giá | Không đủ nguồn khi thực hiện | Kiểm tra lại khả dụng; không tự tạo thấu chi |
| Tỷ giá thay đổi sau khi deal đã chốt | Repricing sai cam kết | Giữ điều kiện deal đã chốt hoặc xử lý theo điều khoản hủy |
| FX deal đã chốt nhưng transfer bị từ chối | Deal và lệnh lệch trạng thái | Xử lý unwind/giữ ngoại tệ theo hợp đồng; không đảo tự động |
| Transfer đã gửi nhưng chưa rõ settlement | Có nguy cơ gửi lại và trả hai lần | Tra cứu mã gốc/Nostro; giữ trạng thái unknown |
| Return về thấp hơn số tiền đi | Hoàn sai số tiền | Đối chiếu phí và tỷ giá; ghi Có theo giá trị thực nhận và điều khoản |
| Một phần transfer được return | Đóng giao dịch quá sớm | Tách phần đã thanh toán và phần return/pending |
| Thay người hưởng sau khi FX chốt | Thanh toán sai người nhận | Xác thực amendment/cancel; rà soát FX deal và phí |
| Hai lệnh độc lập bị gộp thành một | Mất một nghĩa vụ thanh toán | Khôi phục theo hai mã và chứng từ; không chỉ so tổng tiền |
| Retry tạo FX deal thứ hai | Khách hàng bị đổi tiền hai lần | Tra cứu cùng mã; đảo/điều chỉnh sai sót theo quy trình |
| Hai lệnh cùng số tiền nhưng khác hóa đơn bị chặn nhầm | Từ chối giao dịch hợp lệ | Xác minh chứng từ và xác nhận riêng; xử lý từng lệnh |
| Khoản vay ngoại tệ giải ngân bằng VND | Ghi sai đồng tiền dư nợ | Theo hợp đồng; tách dư nợ gốc và số tiền quy đổi |
| Tỷ giá giải ngân thay đổi sau phê duyệt | Vượt số tiền vay hoặc thiếu tiền nhận | Xác định cơ chế chốt tỷ giá và yêu cầu phê duyệt/xác nhận lại |
| Ngân hàng đại lý khấu trừ phí | Chênh lệch giữa số tiền đi và nhận | Ghi nhận phí theo sao kê và lựa chọn OUR/SHA/BEN |
| Ngày giá trị rơi vào ngày nghỉ | Sai ngày settlement/tỷ giá | Dùng lịch tuyến và điều khoản ngày giá trị |
| Giao dịch vượt hạn mức FX nhưng đủ hạn mức transfer | Cam kết không hợp lệ | Từ chối/đưa phê duyệt theo hạn mức FX riêng |
| Giao dịch vượt thẩm quyền do quy đổi tỷ giá | Phê duyệt không đủ cấp | Tính giá trị quy đổi theo quy tắc và chuyển cấp duyệt đúng |
| Khoản vay chưa đủ điều kiện giải ngân | Giải ngân trước điều kiện | Không chốt/chi ngoại tệ trước khi đủ điều kiện hợp đồng |

### 13.1. Khi tỷ giá thay đổi giữa lúc báo giá và ghi Nợ

Cần xác định deal đã được chốt hay mới là quote. Nếu đã chốt hợp lệ, số tiền phải trả theo điều kiện deal; nếu chưa chốt, phát hành báo giá mới. Nếu tài khoản không đủ tiền ở thời điểm ghi Nợ dù khách hàng đã chấp nhận, xử lý theo điều khoản về điều kiện nguồn tiền và hiệu lực deal; không tự thay đổi tỷ giá hoặc tạo khoản thấu chi.

### 13.2. Khi khách hàng đổi số tiền sau khi chốt deal

Thay đổi số tiền có thể làm thay đổi tỷ giá, phí, hạn mức và nghĩa vụ. Nếu quy trình cho phép sửa một phần, phải tính số dư deal chưa sử dụng và ghi nhận điều chỉnh. Nếu không, hủy/unwind deal cũ và tạo deal mới theo phê duyệt. Không dùng lại một mã deal cho số tiền khác mà không có lịch sử.

### 13.3. Khi ngân hàng giải ngân nhưng chuyển tiền chưa thành công

Nếu khoản vay đã được ghi nhận giải ngân nhưng transfer chưa settlement, ngân hàng cần xác định khoản vay đã phát sinh theo điều khoản chưa, tiền đang nằm ở clearing/Nostro hay đã return. Không tự đảo dư nợ chỉ vì người hưởng chưa nhận tiền. Nếu giải ngân bị hủy hợp lệ trước khi nghĩa vụ phát sinh, thực hiện điều chỉnh theo hợp đồng và bút toán được duyệt.

## 14. Đối soát FX, chuyển tiền và giải ngân

### 14.1. Đối soát theo chuỗi nghiệp vụ

Đối soát cần đi qua các lớp:

1. **Chỉ thị khách hàng:** số tiền, loại tiền, người hưởng, mục đích, tài khoản nguồn và xác nhận.
2. **Báo giá:** Quote ID, bid/ask, tỷ giá, phí, ngày giá trị, thời điểm hết hiệu lực.
3. **FX deal:** FX Deal ID, chiều mua/bán, hai số tiền, trạng thái chốt/hủy/settle.
4. **Chuyển tiền:** Transfer ID, thông điệp, ngân hàng đại lý, trạng thái và số tiền gửi.
5. **Giải ngân:** Loan ID, Disbursement ID, dư nợ gốc, số tiền giải ngân và điều kiện hợp đồng.
6. **Sổ kế toán:** hold, ghi Nợ/Có, FX clearing/position, Nostro, phí, khoản phải thu và chênh lệch.
7. **Kết quả cuối:** settlement, return, refund, khoản chưa rõ và số dư khách hàng.

Không đối soát chỉ bằng tổng VND hoặc tổng ngoại tệ. Cần nối được từng mã và từng chân tiền tệ.

### 14.2. Đối chiếu số tiền hai đồng tiền

Với mỗi FX deal, đối chiếu:

- Số tiền đồng tiền nguồn.
- Số tiền đồng tiền đích.
- Tỷ giá và chiều mua/bán.
- Phí, thuế và khoản làm tròn.
- Giá trị quy đổi theo đồng tiền hạch toán.
- Ngày giá trị và ngày thực tế thanh toán.
- Chênh lệch tỷ giá hoặc phí phát sinh.

Sai lệch phải có nguyên nhân: phí correspondent, tỷ giá khác theo thỏa thuận, làm tròn, điều chỉnh, return một phần hoặc bút toán sai. Không gộp các khoản chênh lệch vào một số tổng không giải thích được.

### 14.3. Đối soát Nostro và clearing

Đối với chuyển quốc tế, đối chiếu số ngoại tệ đã ghi nhận là phải trả với số thực trích trên Nostro, thông điệp thanh toán và xác nhận từ ngân hàng đại lý. Nếu FX deal đã chốt nhưng transfer chưa gửi, số ngoại tệ có thể còn ở tài khoản chờ/ngoại tệ của khách hàng theo sản phẩm. Nếu transfer đã gửi nhưng chưa có sao kê xác nhận, giữ trạng thái pending/unknown.

### 14.4. Đối soát giải ngân

Đối chiếu số tiền giải ngân được phê duyệt, số dư gốc khoản vay tăng, số tiền quy đổi, số tiền người hưởng nhận, phí khấu trừ và bút toán thanh toán. Nếu khoản vay được ghi bằng VND nhưng giải ngân USD, so tổng giá trị VND gốc với giá trị USD theo tỷ giá đã thỏa thuận. Nếu khoản vay USD nhưng giải ngân VND, đối chiếu số dư gốc USD và số VND thực ghi Có.

### 14.5. Bảng sai lệch thường gặp

| Sai lệch | Dấu hiệu | Hướng xử lý |
|---|---|---|
| FX deal có nhưng transfer không có | Deal đã chốt, không có Transfer ID hoặc lệnh bị từ chối | Kiểm tra tiền ngoại tệ đang ở đâu và xử lý theo điều khoản |
| Transfer có nhưng thiếu FX deal | Nguồn và đích khác tiền tệ, không có giao dịch quy đổi liên kết | Dừng đóng hồ sơ; tra cứu nguồn ngoại tệ và bút toán |
| FX deal một lần, ghi Nợ nguồn hai lần | Một Deal ID có nhiều bút toán Nợ | Xác định bút toán trùng, điều chỉnh và xử lý phí |
| Transfer gửi hai lần cùng mã | Một chỉ thị có nhiều thông điệp thanh toán | Tra cứu trạng thái đối tác; xử lý bản tin lặp |
| Hai transfer riêng bị gộp | Hai mã chỉ thị nhưng một FX/transfer record không có phân bổ | Khôi phục từng nghĩa vụ và phân bổ tiền đúng |
| Tỷ giá ghi sổ khác tỷ giá xác nhận | Quote/deal và ledger không khớp | Kiểm tra hiệu lực quote, chiều bid/ask, timestamp và phê duyệt |
| Hold còn sau khi đã ghi Nợ | Khả dụng giảm hai lần | Đối chiếu hold-to-post và giải phóng phần hold đã chuyển hóa |
| Return về nhưng khách hàng chưa được ghi Có | Nostro tăng, clearing/return chưa tất toán | Xử lý return, FX unwind/convert và hoàn theo điều khoản |
| Người hưởng nhận thiếu | Phí trung gian hoặc sai số tiền gửi | Đối chiếu OUR/SHA/BEN, phí và thông điệp thanh toán |
| Dư nợ khoản vay sai đồng tiền | Loan ledger ghi theo đồng tiền giải ngân thay vì đồng tiền hợp đồng | Điều chỉnh theo hợp đồng và sơ đồ tài khoản |

### 14.6. Đối soát cuối ngày

Báo cáo cuối ngày cần tách:

- Quote còn hiệu lực, quote hết hạn và quote đã chấp nhận.
- FX deal đã chốt, đang chờ ghi Nợ, đã settle, đã unwind hoặc đang tra soát.
- Transfer đã gửi, đã hoàn tất, return pending và unknown.
- Disbursement đã phê duyệt, đã ghi nhận dư nợ, đã thanh toán và chưa rõ kết quả.
- Hold nguồn, số dư đã ghi Nợ/Có, phí và chênh lệch.
- Số tiền theo từng đồng tiền và giá trị quy đổi.
- Deal/transfer/disbursement quá hạn hoặc thiếu người phụ trách.

Tổng số FX deal đã chốt phải đối chiếu với bút toán nguồn và vị thế ngoại tệ. Tổng transfer đã gửi phải đối chiếu với clearing/Nostro. Tổng giải ngân phải đối chiếu với dư nợ gốc và giá trị đã thanh toán. Không cộng một khoản hold và một bút toán ghi Nợ thành hai lần sử dụng tiền.

### 14.7. Giao dịch chưa rõ kết quả

Nếu timeout sau khi khách hàng chấp nhận quote, tra cứu Quote ID/FX Deal ID trước khi báo giá mới. Nếu FX deal đã chốt, không chốt deal thứ hai cho cùng chỉ thị. Nếu timeout sau khi gửi transfer, tra cứu Transfer ID, thông điệp, Nostro và đối tác; không gửi lệnh mới khi chưa rõ trạng thái.

Nếu FX đã thực hiện nhưng transfer chưa rõ, theo dõi hai trạng thái riêng. Nếu transfer đã hoàn tất nhưng phản hồi về kênh bị mất, chỉ cập nhật trạng thái gốc. Nếu tiền đã return nhưng chưa đồng bộ, đối chiếu sao kê trước khi hoàn khách hàng.

## 15. Yêu cầu khi tải cao

### 15.1. Độ trễ theo từng chặng

Đo riêng:

- Thời gian lấy tỷ giá và phát hành quote.
- Thời gian khách hàng xác nhận và ngân hàng kiểm tra hiệu lực quote.
- Thời gian kiểm tra số dư, hạn mức FX, hạn mức transfer và quyền phê duyệt.
- Thời gian đặt hold và chốt FX deal.
- Thời gian ghi Nợ đồng tiền nguồn và ghi nhận nghĩa vụ ngoại tệ.
- Thời gian phát lệnh transfer hoặc disbursement.
- Thời gian nhận xác nhận settlement/return và cập nhật trạng thái.
- Thời gian đối soát số tiền hai đồng tiền, phí và tỷ giá.

Theo dõi thông lượng đỉnh, p95/p99, tỷ lệ quote hết hạn, timeout, lỗi phê duyệt, lệnh pending, tuổi khoản unknown và giá trị tiền đang hold. Ngưỡng thời gian phải theo sản phẩm, kênh, cặp tiền và tuyến thanh toán đã cam kết; không đặt một con số chung cho mọi giao dịch.

### 15.2. Tính đúng số dư và tỷ giá khi có nhiều yêu cầu

Khi nhiều khách hàng hoặc nhiều lệnh cùng truy cập một tài khoản, mỗi lệnh phải kiểm tra trên số dư khả dụng sau các hold đã được chấp nhận. Khi nhiều giao dịch FX cùng dùng hạn mức ngoại tệ/ngày, hạn mức phải được tính nhất quán theo số tiền và tỷ giá áp dụng.

Không để hai lệnh độc lập cùng đọc một số dư ban đầu rồi cùng được chấp nhận vượt khả năng. Không dùng một quote đã hết hạn cho nhiều yêu cầu sau thời điểm hiệu lực.

### 15.3. Tính đúng khi retry

Retry cùng chỉ thị phải giữ mã gốc. Không phát hành FX deal mới, không ghi Nợ nguồn, không tiêu thụ hạn mức hoặc gửi transfer lần hai. Nếu khách hàng lập chỉ thị mới, cấp mã mới và kiểm tra lại điều kiện. Không dùng fingerprint chỉ gồm số tiền/người hưởng để gộp hai lệnh hợp lệ độc lập.

### 15.4. Kiểm soát khi tỷ giá biến động nhanh

Trong thời điểm tỷ giá thay đổi nhanh, phải kiểm soát thời hạn quote, thời điểm xác nhận, biên độ giá và quyền phê duyệt. Nếu quote hết hiệu lực, yêu cầu báo giá mới. Nếu deal đã chốt, giữ đúng cam kết hoặc xử lý theo điều khoản hủy; không tự thay tỷ giá sau khi đã xác nhận.

### 15.5. Đối soát khi phản hồi chậm

Khi hệ thống thanh toán hoặc ngân hàng đại lý phản hồi chậm, giao dịch có thể ở trạng thái unknown. Cần có hàng đợi theo mã giao dịch, tuổi khoản, giá trị và đơn vị phụ trách. Không chạy lại toàn bộ batch FX/transfer/disbursement. Các khoản đã ghi Nợ/đã chốt chỉ được tra cứu và đồng bộ trạng thái, không thực hiện lại.

### 15.6. Cảnh báo và kiểm soát hạn mức

Cảnh báo khi quote gần hết hạn, hold gần hết hiệu lực, giao dịch vượt hạn mức, FX deal chưa có transfer liên kết, transfer chưa có settlement, return chưa được xử lý hoặc khoản vay đã ghi nhận nhưng chưa thanh toán. Mỗi cảnh báo phải chỉ ra mã giao dịch, số tiền từng đồng tiền, trạng thái và hành động tiếp theo.

## 16. Hồ sơ và dấu vết kiểm toán

Mỗi chuỗi FX-transfer/disbursement phải đủ dữ liệu để tái dựng ý định, tỷ giá, phê duyệt, bút toán và kết quả. Tối thiểu lưu:

| Nhóm dữ liệu | Nội dung |
|---|---|
| Khách hàng | Mã khách hàng, chủ tài khoản, người lập/duyệt và quyền giao dịch |
| Chỉ thị | Mã chỉ thị, mục đích, tài khoản nguồn, người hưởng, số tiền và đồng tiền |
| Quote | Quote ID, cặp tiền, chiều mua/bán, bid/ask, tỷ giá, thời điểm phát hành/hết hạn |
| FX deal | FX Deal ID, số tiền hai đồng tiền, tỷ giá chốt, ngày giá trị, trạng thái và điều kiện |
| Transfer | Transfer ID, ngân hàng nhận/đại lý, số tiền, phí, mã thông điệp và trạng thái |
| Loan | Loan ID, đồng tiền gốc, hạn mức, Disbursement ID, số tiền giải ngân và điều kiện |
| Số dư | Ledger/available trước và sau, hold, phong tỏa và tài khoản nguồn |
| Hạn mức | Hạn mức FX, transfer, tín dụng, số đã dùng và số còn lại |
| Phê duyệt | Người phê duyệt, cấp duyệt, thời điểm, căn cứ và ngoại lệ |
| Kế toán | Bút toán hai đồng tiền, FX position/clearing, Nostro, phí và chênh lệch |
| Kết quả | Settlement, return, unwind, refund, unknown và bằng chứng đối tác |
| Lịch sử | Retry, amendment, hủy, báo giá mới, người xử lý và thời điểm |

Không ghi đè Quote ID hoặc FX Deal ID đã chốt. Báo giá mới phải có mã mới; amendment cần lưu giá trị trước/sau. Retry giữ mã chỉ thị gốc và tạo attempt mới trong hồ sơ. Giao dịch đảo/hoàn phải có mã riêng và tham chiếu deal/transfer ban đầu.

## 17. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra chiều mua/bán, tỷ giá, số dư, hạn mức, bút toán và liên kết giữa FX với chuyển tiền/giải ngân. Biểu tỷ giá, phí, ngày giá trị, hạn mức, thời gian quote và quyền phê duyệt phải lấy từ sản phẩm/hợp đồng đã được duyệt.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-FX-LINK-01 | Khách hàng mua 1.000 USD bằng VND | Áp dụng giá bán USD; số VND phải trả được tính đúng |
| BANK-FX-LINK-02 | Khách hàng bán 1.000 USD nhận VND | Áp dụng giá mua USD; không dùng nhầm giá bán |
| BANK-FX-LINK-03 | Cặp tiền A/B được niêm yết theo B cho một A | Xác định đúng đồng tiền cơ sở, đồng tiền định giá và chiều bid/ask |
| BANK-FX-LINK-04 | Nguồn và đồng tiền chuyển giống nhau | Không tạo FX deal cho phần tiền gốc nếu không có chuyển đổi |
| BANK-FX-LINK-05 | Khách hàng cố định số tiền người hưởng nhận | Tính số tiền nguồn theo tỷ giá và phí; hiển thị rõ tổng cần trích |
| BANK-FX-LINK-06 | Khách hàng cố định số tiền nguồn | Tính số tiền ngoại tệ nhận được và quy tắc làm tròn; yêu cầu xác nhận |
| BANK-FX-LINK-07 | Phí thu riêng bằng VND | Không cộng phí vào số tiền ngoại tệ người hưởng nhận |
| BANK-FX-LINK-08 | Phí được khấu trừ vào số tiền chuyển theo thỏa thuận | Hiển thị đúng số tiền người hưởng thực nhận và bên chịu phí |
| BANK-FX-LINK-09 | Quote hết hạn trước khi khách hàng chấp nhận | Không dùng tỷ giá cũ; phát quote mới và yêu cầu xác nhận |
| BANK-FX-LINK-10 | Khách hàng xác nhận trong thời hạn quote | Lưu timestamp, quote ID và tỷ giá được chấp nhận |
| BANK-FX-LINK-11 | Khách hàng xác nhận sau thời hạn quote | Không chốt theo quote hết hạn; yêu cầu báo giá mới |
| BANK-FX-LINK-12 | Quote được chấp nhận nhưng số dư khả dụng không đủ | Không ghi Nợ/settle vượt nguồn; xử lý theo điều kiện deal và thông báo |
| BANK-FX-LINK-13 | Quote được chấp nhận và hold được đặt | Sổ cái chưa đổi nếu mới hold; khả dụng giảm đúng một lần |
| BANK-FX-LINK-14 | Hold chuyển thành ghi Nợ | Giải phóng/chuyển hóa hold; không giảm khả dụng hai lần |
| BANK-FX-LINK-15 | Một giao dịch FX gắn với một transfer | Lưu liên kết FX Deal ID và Transfer ID; đối soát được hai trạng thái |
| BANK-FX-LINK-16 | FX deal đã chốt nhưng transfer chưa gửi | Theo dõi ngoại tệ/nghĩa vụ riêng; không tự tạo transfer hoặc unwind |
| BANK-FX-LINK-17 | Transfer đã gửi qua ngân hàng đại lý | Đối chiếu mã thanh toán, Nostro và trạng thái người hưởng |
| BANK-FX-LINK-18 | Ngân hàng nhận USD nhưng chỉ thực nhận 985 USD từ lệnh 1.000 USD | Quy đổi theo giá trị thực nhận và xử lý 15 USD phí theo thỏa thuận |
| BANK-FX-LINK-19 | Khoản vay gốc VND giải ngân bằng USD | Dư nợ ghi bằng VND theo hợp đồng; USD là đồng tiền thanh toán |
| BANK-FX-LINK-20 | Khoản vay gốc USD giải ngân bằng VND | Dư nợ ghi bằng USD; số VND ghi Có tính theo tỷ giá đã thỏa thuận |
| BANK-FX-LINK-21 | Giải ngân thẳng cho nhà cung cấp | Liên kết Loan ID, Disbursement ID, FX Deal ID và Transfer ID; không bắt buộc ghi Có tài khoản khách hàng nếu hợp đồng quy định trả thẳng |
| BANK-FX-LINK-22 | Một khoản vay giải ngân nhiều đợt | Mỗi đợt có mã, số tiền, tỷ giá, ngày giá trị và phê duyệt riêng |
| BANK-FX-LINK-23 | Giao dịch vượt hạn mức FX nhưng không vượt hạn mức transfer | Từ chối/chuyển phê duyệt theo hạn mức FX; không chỉ kiểm tra hạn mức transfer |
| BANK-FX-LINK-24 | Giao dịch vượt thẩm quyền theo giá trị quy đổi | Chuyển đúng cấp phê duyệt; không chia nhỏ để né hạn mức |
| BANK-FX-LINK-25 | Một chỉ thị cùng mã được gửi lại sau timeout | Trả trạng thái FX/transfer gốc; không chốt FX, ghi Nợ hoặc gửi tiền lần hai |
| BANK-FX-LINK-26 | Cùng mã chỉ thị nhưng số tiền/cặp tiền/người hưởng thay đổi | Báo xung đột; không ghi đè deal gốc |
| BANK-FX-LINK-27 | Hai transfer độc lập cùng số tiền và người hưởng nhưng khác hóa đơn | Xử lý riêng theo hai chỉ thị; không tự gộp hoặc từ chối chỉ vì giống dữ liệu bề mặt |
| BANK-FX-LINK-28 | Hai lệnh độc lập cùng lúc cần tổng nguồn lớn hơn số dư khả dụng | Không chấp nhận tổng hold/ghi Nợ vượt khả dụng và hạn mức hợp lệ |
| BANK-FX-LINK-29 | Một FX deal mua 2.000 USD được phân bổ cho hai transfer 1.000 USD | Tổng phân bổ không vượt 2.000 USD; từng transfer có trạng thái riêng |
| BANK-FX-LINK-30 | Transfer bị hủy trước khi FX deal chốt | Không ghi nhận FX deal; giải phóng hold nếu có |
| BANK-FX-LINK-31 | FX deal đã chốt, transfer bị hủy | Xử lý unwind/giữ ngoại tệ theo điều khoản; tính chênh lệch và phí có căn cứ |
| BANK-FX-LINK-32 | Transfer đã gửi và có yêu cầu recall | Không coi recall request là tiền đã về; tiếp tục tra soát |
| BANK-FX-LINK-33 | Return thực nhận thấp hơn số tiền chuyển | Đối chiếu phí/tỷ giá; ghi nhận theo giá trị thực nhận và phân bổ chênh lệch đúng |
| BANK-FX-LINK-34 | Return một phần | Tách phần đã thanh toán và phần return/pending; không đóng toàn bộ khi còn nghĩa vụ |
| BANK-FX-LINK-35 | Return về sau khi FX ban đầu đã hoàn tất | Áp dụng cơ chế unwind/FX mới theo hợp đồng; không tự động dùng tỷ giá gốc |
| BANK-FX-LINK-36 | Hold còn tồn tại sau khi đã ghi Nợ | Phát hiện và giải phóng phần hold đã chuyển hóa; khả dụng không bị giảm hai lần |
| BANK-FX-LINK-37 | Đối soát FX deal, transfer và Nostro cuối ngày | Khớp mã, số tiền hai đồng tiền, tỷ giá, phí, bút toán và settlement |
| BANK-FX-LINK-38 | Timeout sau khi FX deal đã chốt nhưng trước phản hồi cho khách hàng | Tra cứu Deal ID; retry không tạo deal mới hoặc lấy tỷ giá mới |
| BANK-FX-LINK-39 | Timeout sau khi transfer đã gửi | Tra cứu Transfer ID/Nostro/đối tác; không gửi lệnh mới khi trạng thái chưa rõ |
| BANK-FX-LINK-40 | Tải cao trong giờ tỷ giá biến động | Đạt p95/p99 theo SLA; quote hết hạn được xử lý đúng; không dùng sai tỷ giá |
| BANK-FX-LINK-41 | Hai lệnh cùng tài khoản và tỷ giá nhưng khác mã chỉ thị | Xử lý theo từng chỉ thị và kiểm tra tổng số dư/hạn mức; không gộp theo fingerprint |
| BANK-FX-LINK-42 | Khách hàng sửa số tiền sau khi chốt FX | Amendment/unwind và phê duyệt theo quy tắc; lưu giá trị trước/sau |
| BANK-FX-LINK-43 | Khoản vay đã ghi nhận nhưng transfer giải ngân chưa settlement | Theo dõi dư nợ và tiền clearing riêng; không tự đảo dư nợ chỉ vì người hưởng chưa xác nhận |
| BANK-FX-LINK-44 | Tra cứu một giao dịch đã return | Tái dựng được quote, FX deal, transfer, số tiền return, phí, tỷ giá và số tiền cuối ghi Có |

### Ví dụ kiểm tra tổng hợp

Khách hàng doanh nghiệp A có tài khoản nguồn 40.000.000 VND. A yêu cầu chuyển 1.000 USD cho nhà cung cấp B. Ngân hàng báo giá bán USD 25.250 VND/USD, quote có hiệu lực đến 10:05. Phí chuyển tiền thu riêng 100.000 VND. A xác nhận quote lúc 10:04 và người có thẩm quyền duyệt lệnh. Ngân hàng đặt hold tổng 25.350.000 VND, chốt FX Deal ID FX-1001 và Transfer ID TR-1001. Sau khi ngân hàng gửi lệnh, kênh của A timeout nên người dùng bấm gửi lại cùng mã chỉ thị. Sau đó, A lập thêm một lệnh độc lập 1.000 USD cho cùng nhà cung cấp nhưng thanh toán hóa đơn INV-1002; lệnh thứ hai có mã riêng. Lệnh thứ hai phải được kiểm tra trên số dư khả dụng còn lại sau hold của lệnh đầu; phí của mỗi lệnh là 100.000 VND và không có phí correspondent trong ví dụ.

Kết quả cần quan sát:

1. FX-1001 được chốt theo giá bán 25.250 VND/USD; giá trị quy đổi là 25.250.000 VND và tổng hold gồm phí là 25.350.000 VND.
2. Retry của TR-1001 giữ nguyên mã chỉ thị và liên kết FX-1001; ngân hàng tra cứu trạng thái gốc, không chốt FX lần hai, không ghi Nợ/giữ tiền lần hai và không gửi transfer thứ hai.
3. Lệnh mới cho INV-1002 là một ý định độc lập, có mã transfer và FX deal riêng, được báo giá/xác nhận và phê duyệt theo quy tắc; việc chấp nhận còn phụ thuộc số dư khả dụng sau lệnh đầu.
4. Nếu cả hai lệnh độc lập được chấp nhận, tổng hold cần thiết là 50.700.000 VND. Với khả dụng ban đầu 40.000.000 VND, ngân hàng không thể giữ và thực hiện cả hai nếu không có nguồn/hạn mức hợp lệ bổ sung; phải áp dụng thứ tự/quy tắc xử lý đã công bố.
5. Nếu khách hàng chỉ gửi lại TR-1001, tổng hold vẫn là 25.350.000 VND và khả dụng còn 14.650.000 VND, không phải hai lần hold.
6. Khi TR-1001 settlement, ghi nhận một lần chuyển 1.000 USD và một lần thu phí 100.000 VND; không ghi Nợ VND lần hai vì retry.
7. Đối soát cuối ngày thể hiện một FX deal và một transfer cho chỉ thị đầu tiên, một attempt retry cùng mã, một chỉ thị độc lập thứ hai nếu đã đủ điều kiện thực hiện, và số dư/hold/phí theo từng mã.

Khi nghiệm thu, phải đối chiếu quote, chiều bid/ask, thời điểm xác nhận, FX Deal ID, Transfer ID, hóa đơn, số dư khả dụng, hold, hạn mức, phê duyệt, bút toán VND/USD, phí và bằng chứng settlement. Chỉ nhìn tổng VND bị trừ hoặc tổng USD chuyển đi không đủ để xác định giao dịch nào là retry và giao dịch nào là nghĩa vụ độc lập.
