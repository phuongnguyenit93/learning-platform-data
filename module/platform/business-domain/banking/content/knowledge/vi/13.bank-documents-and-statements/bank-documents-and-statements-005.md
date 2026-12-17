# Diễn giải giao dịch khi có nhiều ngân hàng trung gian

Một giao dịch chuyển tiền quốc tế có thể đi qua nhiều ngân hàng trung gian trước khi đến ngân hàng của người thụ hưởng. Mỗi ngân hàng có thể tham gia định tuyến, chuyển tiếp thông điệp thanh toán, thanh toán qua tài khoản đại lý (correspondent account), đổi ngoại tệ, kiểm tra tuân thủ hoặc thu phí. Vì vậy, nội dung trên sao kê của người chuyển, sao kê tài khoản đại lý của ngân hàng và sao kê của người nhận có thể khác nhau dù cùng phản ánh một giao dịch.

Khi diễn giải giao dịch, cần phân biệt **người trả tiền**, **ngân hàng của người trả**, **ngân hàng trung gian**, **ngân hàng của người thụ hưởng** và **người thụ hưởng**. Đồng thời phải tách số tiền khách hàng yêu cầu chuyển, số tiền thanh toán giữa các ngân hàng, phí bị khấu trừ và số tiền thực tế ghi có cho người nhận. Một dòng diễn giải ngắn trên sao kê không nhất thiết thể hiện đầy đủ toàn bộ chuỗi ngân hàng hoặc chứng minh người thụ hưởng đã nhận đủ tiền.

## 1. Các bên tham gia và vai trò của ngân hàng trung gian

| Bên tham gia | Vai trò nghiệp vụ | Thông tin thường được dùng để nhận diện |
|---|---|---|
| Người chuyển tiền (Ordering Customer/Debtor) | Khởi tạo lệnh, chịu nghĩa vụ thanh toán và phí theo thỏa thuận. | Tên, tài khoản, địa chỉ/thông tin định danh, mã khách hàng và nội dung chuyển tiền. |
| Ngân hàng của người chuyển (Ordering/ Debtor Agent) | Tiếp nhận lệnh, kiểm tra quyền, số dư/hạn mức, tuân thủ, ghi nợ và gửi lệnh thanh toán. | Tên ngân hàng, BIC/SWIFT hoặc mã định danh ngân hàng, mã tham chiếu lệnh. |
| Ngân hàng trung gian (Intermediary Bank) | Chuyển tiếp hoặc tham gia quyết toán khi ngân hàng gửi và ngân hàng nhận không có quan hệ thanh toán trực tiếp phù hợp. Có thể có nhiều ngân hàng trung gian. | Tên ngân hàng, BIC, tài khoản đại lý, mã tham chiếu liên ngân hàng. |
| Ngân hàng đại lý (Correspondent Bank) | Cung cấp tài khoản và dịch vụ thanh toán cho ngân hàng khác, thường bằng tài khoản nostro/vostro. Một ngân hàng đại lý có thể đồng thời là ngân hàng trung gian trong một giao dịch. | Tên ngân hàng, BIC, tài khoản nostro/vostro và loại tiền thanh toán. |
| Ngân hàng của người thụ hưởng (Creditor/Beneficiary Agent) | Nhận tiền hoặc thông điệp thanh toán, kiểm tra người nhận, ghi có tài khoản thụ hưởng hoặc xử lý ngoại lệ. | Tên ngân hàng, BIC, chi nhánh, tài khoản người nhận. |
| Người thụ hưởng (Beneficiary/Creditor) | Người hoặc tổ chức dự kiến nhận tiền theo lệnh. | Tên, số tài khoản/IBAN, địa chỉ và thông tin định danh theo yêu cầu. |

Không phải mọi giao dịch đều có đủ các vai trò ở các ngân hàng khác nhau. Ngân hàng của người chuyển có thể có quan hệ trực tiếp với ngân hàng nhận; trong trường hợp đó không cần ngân hàng trung gian. Một ngân hàng vừa là correspondent vừa là intermediary tùy vị trí của nó trong chuỗi thanh toán. Không gọi ngân hàng trung gian là người thụ hưởng hoặc ngân hàng nhận cuối cùng chỉ vì tên ngân hàng đó xuất hiện trong phần thông tin định tuyến.

### 1.1. Quan hệ tài khoản nostro và vostro

Khi hai ngân hàng duy trì tài khoản đại lý, cùng một tài khoản được gọi theo góc nhìn khác nhau:

- **Nostro**: “tài khoản của chúng tôi tại ngân hàng khác”. Ví dụ, Bank A gọi tài khoản USD của mình mở tại Bank B là tài khoản nostro.
- **Vostro**: “tài khoản của ngân hàng khác tại chúng tôi”. Từ góc nhìn Bank B, tài khoản USD của Bank A mở tại Bank B là tài khoản vostro.

Khi Bank A chuyển tiền qua tài khoản nostro tại Bank B, sao kê tài khoản nostro do Bank B cung cấp phản ánh biến động trên tài khoản liên ngân hàng của Bank A. Đây không phải sao kê tài khoản khách hàng cuối cùng. Bank A cần đối chiếu bút toán nostro với lệnh khách hàng và các khoản phí liên quan trước khi giải thích giao dịch cho khách hàng.

### 1.2. Chuỗi ngân hàng minh họa

```mermaid
flowchart LR
    P[Người chuyển] --> A[Bank A\nNgân hàng gửi]
    A --> B[Bank B\nNgân hàng trung gian 1]
    B --> C[Bank C\nNgân hàng trung gian 2]
    C --> D[Bank D\nNgân hàng thụ hưởng]
    D --> R[Người nhận]
```

Trong ví dụ, Bank A có thể sử dụng tài khoản USD tại Bank B; Bank B có thể quyết toán tiếp qua Bank C; Bank C có quan hệ tài khoản với Bank D. Người chuyển chỉ lập một lệnh đến người nhận, nhưng dòng tiền liên ngân hàng có thể phát sinh nhiều bút toán và nhiều tham chiếu ở các ngân hàng khác nhau.

## 2. Phân biệt luồng thông điệp và luồng tiền

Chuỗi thông điệp thanh toán và đường đi của tiền có liên quan nhưng không phải lúc nào cũng trùng nhau. Một ngân hàng có thể nhận thông điệp để xử lý hoặc thông báo khoản thanh toán, trong khi tiền được quyết toán qua một chuỗi tài khoản đại lý khác.

| Khái niệm | Nội dung | Ý nghĩa khi tra soát |
|---|---|---|
| Luồng thông điệp (payment instruction/message flow) | Thông tin lệnh được gửi giữa ngân hàng gửi, ngân hàng trung gian và ngân hàng nhận. | Cho biết ngân hàng nào đã nhận/chuyển thông tin và trạng thái xử lý lệnh. |
| Luồng tiền/quyết toán (funds/settlement flow) | Các khoản ghi nợ/ghi có trên tài khoản đại lý hoặc hệ thống thanh toán giữa các ngân hàng. | Cho biết tiền đã được quyết toán ở tài khoản nào, số tiền và ngày giá trị. |
| Ghi nợ khách hàng | Ngân hàng của người chuyển ghi nợ tài khoản khách hàng theo điều kiện đã công bố. | Không tự chứng minh ngân hàng nhận đã ghi có cho người thụ hưởng. |
| Ghi có người thụ hưởng | Ngân hàng nhận ghi có tài khoản người thụ hưởng sau kiểm tra. | Là bằng chứng quan trọng để xác nhận người nhận đã được ghi có. |

Trong luồng chuyển tiền dạng **serial**, thông điệp thanh toán có thể được chuyển qua từng ngân hàng trong chuỗi, mỗi ngân hàng tiếp tục xử lý và chuyển tiếp. Trong luồng **cover**, thông tin thanh toán cho ngân hàng thụ hưởng và luồng quyết toán bù trừ/cover có thể đi theo các đường khác nhau; ví dụ, ngân hàng nhận nhận thông điệp khách hàng từ ngân hàng gửi, trong khi tiền được chuyển qua một hoặc nhiều ngân hàng đại lý. Cách triển khai cụ thể phụ thuộc mạng thanh toán, đồng tiền và quan hệ đại lý.

Vì vậy, khi sao kê hoặc chứng từ cho thấy Bank B là ngân hàng trung gian, không thể kết luận tiền đã dừng tại Bank B. Cần xác định Bank B chỉ chuyển tiếp thông điệp, thực hiện quyết toán qua tài khoản đại lý hay thực sự là điểm cuối nhận tiền. Tương tự, việc một ngân hàng báo đã chuyển tiếp lệnh không đồng nghĩa ngân hàng kế tiếp đã ghi có cho người thụ hưởng.

## 3. Các loại số tiền cần phân biệt

Một giao dịch có nhiều số tiền khác nhau do phí và chuyển đổi ngoại tệ. Chứng từ phải cho biết mỗi số tiền thuộc bước nào.

| Số tiền | Ý nghĩa | Ví dụ |
|---|---|---|
| Số tiền khách hàng yêu cầu chuyển (instructed amount) | Số tiền và đồng tiền người chuyển chỉ thị thanh toán cho người thụ hưởng. | 10.000 USD. |
| Số tiền ngân hàng ghi nợ khách hàng | Số tiền bị trừ khỏi tài khoản nguồn; có thể gồm số tiền chuyển, phí và thuế theo thỏa thuận. | 10.000 USD cộng phí của Bank A. |
| Số tiền thanh toán liên ngân hàng (interbank settlement amount) | Số tiền được quyết toán giữa các ngân hàng sau khi áp dụng quy tắc thanh toán, phí và/hoặc chuyển đổi. | 9.980 USD được chuyển qua tài khoản đại lý sau một khoản phí bị khấu trừ. |
| Phí ngân hàng gửi | Phí do ngân hàng của người chuyển thu theo biểu phí. | Phí lập lệnh/chuyển tiền quốc tế. |
| Phí ngân hàng trung gian | Phí do một hoặc nhiều ngân hàng trung gian khấu trừ hoặc thu riêng theo quan hệ đại lý. | Bank B khấu trừ 15 USD khi xử lý khoản thanh toán. |
| Phí ngân hàng thụ hưởng | Phí ngân hàng nhận thu theo biểu phí hoặc thỏa thuận với người nhận. | Bank D thu 5 USD khi nhận tiền. |
| Số tiền thực ghi có người thụ hưởng | Số tiền ngân hàng nhận ghi có vào tài khoản người thụ hưởng sau phí và chuyển đổi. | 9.960 USD hoặc số tiền quy đổi sang đồng tiền tài khoản nhận. |

Không lấy số tiền ghi nợ khách hàng làm số tiền chắc chắn người thụ hưởng nhận được. Cũng không cộng mọi khoản phí vào số tiền thanh toán liên ngân hàng nếu phí được thu riêng. Trên chứng từ cần phân biệt phí đã thu từ người chuyển, phí bị khấu trừ khỏi khoản thanh toán và phí ngân hàng nhận thu riêng.

## 4. Phân bổ phí qua nhiều ngân hàng

Phí chuyển tiền quốc tế có thể phát sinh tại ngân hàng gửi, một hoặc nhiều ngân hàng trung gian và ngân hàng thụ hưởng. Cách phân bổ phí thường được thể hiện bằng chỉ thị người chịu phí như OUR, SHA hoặc BEN trong các luồng thanh toán có hỗ trợ.

| Mã phí | Cách hiểu nghiệp vụ | Tác động có thể thấy trên sao kê |
|---|---|---|
| OUR | Người chuyển chịu phí theo chỉ thị thanh toán. | Ngân hàng gửi có thể thu phí từ tài khoản người chuyển; các phí ngân hàng khác được xử lý theo thỏa thuận đại lý/chỉ thị. Cần kiểm tra nếu số tiền đến vẫn bị khấu trừ. |
| SHA | Người chuyển và người thụ hưởng chia sẻ phí theo quy tắc: người chuyển chịu phí của ngân hàng gửi, người nhận chịu các khoản phí ở phía ngân hàng trung gian/nhận theo luồng áp dụng. | Người thụ hưởng có thể nhận ít hơn số tiền chỉ thị do phí phía sau bị khấu trừ. |
| BEN | Người thụ hưởng chịu phí. | Phí có thể bị khấu trừ khỏi số tiền chuyển trước khi ghi có cho người thụ hưởng. |

Ý nghĩa và cách thực hiện OUR/SHA/BEN phụ thuộc loại thanh toán, đồng tiền, hành lang thanh toán, quy tắc mạng và thỏa thuận correspondent. Không cam kết người thụ hưởng chắc chắn nhận đủ số tiền chỉ thị chỉ dựa vào nhãn OUR nếu chưa kiểm tra điều khoản và kết quả quyết toán thực tế. Nếu ngân hàng gửi cam kết “người nhận nhận đủ”, cần xác định cơ chế bù phí và trách nhiệm xử lý phần thiếu.

### 4.1. Ví dụ phí bị khấu trừ qua hai ngân hàng trung gian

Giả sử người chuyển chỉ thị 10.000 USD, ngân hàng gửi thu phí riêng 15 USD. Theo phương án phí được áp dụng trong ví dụ, Bank B khấu trừ 20 USD và Bank D thu phí nhận tiền 10 USD từ khoản tiền đến. Người thụ hưởng nhận 9.970 USD.

```text
Số tiền chỉ thị chuyển                         10.000 USD
Phí ngân hàng gửi thu riêng                        15 USD
Phí Bank B khấu trừ khỏi khoản thanh toán          20 USD
Phí Bank D khấu trừ khi ghi có                     10 USD
Số tiền thực ghi có cho người thụ hưởng          9.970 USD
```

Đây là ví dụ minh họa, không phải biểu phí chung. Trên sao kê người chuyển có thể thấy ghi nợ 10.015 USD; sao kê nostro của ngân hàng gửi có thể phản ánh khoản thanh toán 9.980 USD và khoản phí; sao kê người thụ hưởng có thể chỉ thể hiện ghi có 9.970 USD. Nếu các khoản phí được thu riêng thay vì khấu trừ, số tiền thanh toán và số tiền ghi có sẽ khác.

### 4.2. Không thu phí hai lần

Nếu phí trung gian đã bị khấu trừ khỏi khoản thanh toán và ngân hàng gửi tiếp tục thu lại đúng khoản phí đó từ khách hàng, tổng phí khách hàng chịu có thể bị tính trùng. Trước khi thu bổ sung hoặc hoàn phí, ngân hàng phải đối chiếu chỉ thị phí, sao kê tài khoản đại lý, thông báo phí và biểu phí đã thỏa thuận. Không suy ra phí thực tế chỉ từ một mã phí trên lệnh.

## 5. Chuyển đổi ngoại tệ trong chuỗi ngân hàng

Một giao dịch có thể dùng đồng tiền của tài khoản người chuyển, đồng tiền thanh toán liên ngân hàng và đồng tiền tài khoản người thụ hưởng. Nếu các đồng tiền khác nhau, có thể phát sinh một hoặc nhiều lần quy đổi tại ngân hàng gửi, ngân hàng trung gian hoặc ngân hàng nhận.

| Đồng tiền | Ý nghĩa |
|---|---|
| Đồng tiền tài khoản nguồn | Đồng tiền tài khoản người chuyển bị ghi nợ. |
| Đồng tiền chỉ thị | Đồng tiền của số tiền người chuyển yêu cầu thanh toán. Có thể trùng hoặc khác đồng tiền nguồn. |
| Đồng tiền quyết toán | Đồng tiền dùng để thanh toán giữa các ngân hàng trên từng chặng. |
| Đồng tiền tài khoản thụ hưởng | Đồng tiền tài khoản người nhận được ghi có. |

Nếu có chuyển đổi, chứng từ cần làm rõ số tiền trước quy đổi, tỷ giá, thời điểm/tổ chức áp dụng tỷ giá, số tiền sau quy đổi, phí và đồng tiền ghi có. Nếu có nhiều lần quy đổi, mỗi lần phải có căn cứ và số liệu riêng. Không dùng tỷ giá ngân hàng gửi để giải thích số tiền ghi có nếu việc quy đổi cuối cùng do ngân hàng nhận thực hiện.

Ví dụ: người chuyển bị ghi nợ 10.000 USD; ngân hàng gửi chuyển 10.000 USD qua tài khoản đại lý; ngân hàng nhận quy đổi sang EUR theo tỷ giá tại thời điểm ghi có. Sao kê người thụ hưởng thể hiện số EUR, trong khi chứng từ người chuyển thể hiện USD. Để giải thích chênh lệch, cần có số tiền USD chỉ thị, số USD đến ngân hàng nhận, tỷ giá quy đổi, phí phía nhận và số EUR thực ghi có.

Nếu trung gian thực hiện đổi ngoại tệ, số tiền chặng sau có thể khác số tiền chặng trước. Phải phân biệt chênh lệch do tỷ giá với chênh lệch do phí. Phí không được ghi nhận như chênh lệch tỷ giá, và chênh lệch tỷ giá không được giải thích bằng một khoản phí không có chứng từ.

## 6. Nội dung diễn giải trên các loại sao kê

Một giao dịch có thể xuất hiện trên nhiều loại sao kê. Mỗi sao kê phản ánh tài khoản và góc nhìn của chủ thể phát hành.

| Loại chứng từ/sao kê | Chủ thể phát hành và người xem | Nội dung thường cần đối chiếu |
|---|---|---|
| Sao kê tài khoản người chuyển | Ngân hàng của người chuyển gửi cho khách hàng. | Ngày giao dịch, ngày giá trị, số tiền ghi nợ, phí, người nhận, ngân hàng nhận, nội dung thanh toán, mã tham chiếu và tỷ giá nếu có. |
| Thông báo giao dịch ghi nợ | Ngân hàng của người chuyển gửi sau khi ghi nợ hoặc tiếp nhận xử lý. | Trạng thái, số tiền ghi nợ, phí, mã lệnh và thời điểm. Không nhất thiết xác nhận người nhận đã được ghi có. |
| Sao kê tài khoản nostro/vostro | Ngân hàng đại lý phát hành cho ngân hàng duy trì tài khoản. | Bút toán quyết toán, số tiền/đồng tiền, ngày giá trị, phí ngân hàng đại lý, tham chiếu của ngân hàng gửi và thông tin ngân hàng đối ứng. |
| Sao kê tài khoản người thụ hưởng | Ngân hàng nhận phát hành cho người nhận. | Số tiền ghi có thực tế, đồng tiền, ngày giá trị, người chuyển, ngân hàng gửi, nội dung chuyển tiền và mã tham chiếu được giữ lại. |
| Thông báo phí/điện tra soát | Ngân hàng hoặc đối tác liên quan cung cấp. | Khoản phí cụ thể, ngân hàng thu, lý do, đồng tiền và tham chiếu giao dịch gốc. |
| Xác nhận trạng thái/tra cứu thanh toán | Ngân hàng gửi, ngân hàng nhận hoặc dịch vụ theo dõi thanh toán cung cấp. | Trạng thái từng chặng, thời điểm, mã tham chiếu và kết quả cuối nếu đã có. |

Không phải sao kê nào cũng hiển thị toàn bộ ngân hàng trung gian. Nội dung có thể bị rút gọn, chuẩn hóa hoặc cắt bớt do giới hạn trường diễn giải. Nếu tên người thụ hưởng, tên ngân hàng hoặc nội dung thanh toán bị rút gọn, cần tra cứu chứng từ gốc và mã tham chiếu thay vì suy đoán từ chuỗi mô tả ngắn.

## 7. Diễn giải và tham chiếu giao dịch

Diễn giải (narrative/remittance information) giúp con người nhận biết mục đích hoặc đối tượng thanh toán. Tham chiếu giao dịch giúp ngân hàng liên kết lệnh, thông điệp, bút toán và các lần tra soát. Hai thông tin này có mục đích khác nhau.

| Thông tin | Mục đích | Lưu ý khi tra cứu |
|---|---|---|
| Nội dung thanh toán/remittance information | Mô tả hóa đơn, hợp đồng, hàng hóa/dịch vụ hoặc lý do chuyển tiền. | Có thể bị rút gọn hoặc chuyển đổi ký tự; cần đối chiếu bản gốc. |
| Sender's reference | Tham chiếu do ngân hàng gửi tạo cho lệnh. | Có thể xuất hiện trên thông điệp và sao kê ngân hàng đại lý. |
| End-to-End ID | Mã tham chiếu xuyên suốt theo luồng ISO 20022 khi được sử dụng. | Hữu ích để nối lệnh khách hàng với thông điệp liên ngân hàng. |
| UETR | Mã tham chiếu duy nhất dùng trong các luồng SWIFT có hỗ trợ theo dõi tương ứng. | Có thể dùng để tra cứu trạng thái thanh toán; không phải mọi chuyển tiền nội địa đều có UETR. |
| Bank operation/reference | Mã nghiệp vụ hoặc mã bút toán của từng ngân hàng. | Mỗi ngân hàng có thể tạo mã riêng; cần bảng ánh xạ giữa các mã. |
| BIC/SWIFT | Định danh ngân hàng hoặc đơn vị ngân hàng trong luồng thanh toán. | BIC của intermediary không đồng nghĩa ngân hàng thụ hưởng. |
| Account/IBAN | Định danh tài khoản hoặc số tài khoản theo chuẩn áp dụng. | Phải kiểm tra đúng người nhận và ngân hàng quản lý tài khoản. |

Một lệnh có thể có nhiều mã tham chiếu: mã yêu cầu ở kênh khách hàng, mã lệnh nội bộ, tham chiếu ngân hàng gửi, UETR hoặc EndToEndId, tham chiếu từng chặng và mã bút toán trên sao kê nostro. Ngân hàng cần lưu quan hệ giữa các mã để tra cứu xuyên chuỗi. Không yêu cầu khách hàng phải cung cấp mã nội bộ của ngân hàng trung gian nếu ngân hàng gửi có thể tra cứu từ mã tham chiếu gốc.

### 7.1. Một số trường thông điệp thường gặp

Trong thanh toán SWIFT truyền thống, một thông điệp MT103 có thể mang thông tin lệnh chuyển tiền của khách hàng, gồm tham chiếu, ngày giá trị/đồng tiền/số tiền liên ngân hàng, thông tin ngân hàng trung gian, ngân hàng nhận, người thụ hưởng, nội dung thanh toán và chỉ thị phí. Trong môi trường ISO 20022, thông điệp pacs.008 thường mang thông tin chuyển tiền khách hàng giữa các tổ chức tài chính; pacs.009 có thể được dùng cho chuyển tiền giữa các tổ chức tài chính, gồm luồng cover tùy cấu trúc. Thông điệp trạng thái hoặc sao kê có thể được thể hiện qua các loại thông điệp khác tùy mạng và triển khai.

Các mã/loại thông điệp này chỉ là ví dụ tài liệu nghiệp vụ. Không phải mọi ngân hàng hoặc hành lang thanh toán đều dùng cùng chuẩn, cùng trường hoặc hiển thị toàn bộ dữ liệu đó trên sao kê khách hàng. Khi tra soát, phải căn cứ thông điệp thực tế được dùng và ánh xạ trường của hệ thống tham gia.

## 8. Cách đọc một dòng sao kê có ngân hàng trung gian

Khi đọc một dòng sao kê, nên lần lượt xác định:

1. Tài khoản nào được ghi nợ/ghi có và chủ tài khoản là ai.
2. Số tiền trên dòng sao kê là số tiền khách hàng, số tiền quyết toán hay số tiền sau quy đổi.
3. Đồng tiền, ngày hạch toán, ngày giá trị và ngày quyết toán nếu có.
4. Người chuyển/người nhận cuối cùng là ai; ngân hàng nào là ngân hàng gửi và ngân hàng nào là ngân hàng nhận.
5. Tên ngân hàng xuất hiện trong diễn giải là intermediary, correspondent hay beneficiary bank.
6. Phí được thu riêng hay khấu trừ khỏi khoản thanh toán; ai chịu phí theo chỉ thị.
7. Có chuyển đổi ngoại tệ hay không; nếu có, tỷ giá và số tiền trước/sau quy đổi.
8. Mã tham chiếu nào liên kết được với lệnh gốc và các chặng tiếp theo.
9. Trạng thái là đã ghi nợ, đã gửi, đã quyết toán hay đã ghi có cho người thụ hưởng.
10. Có chênh lệch cần tra soát hay chỉ là khác biệt hiển thị giữa các sao kê.

Ví dụ dòng sao kê người chuyển:

```text
15/06  INTL TRANSFER  BEN: NGUYEN A
DEBIT  USD 10,015.00
REF: BANKA-2025-000123
TO: BANK D / BENEFICIARY ACCT ****7890
INTERMEDIARY: BANK B
PURPOSE: INV 2025-061
```

Diễn giải trên cho biết tài khoản người chuyển bị ghi nợ 10.015 USD, có tham chiếu của Bank A, ngân hàng nhận được hiển thị là Bank D và Bank B được ghi là ngân hàng trung gian. Tuy nhiên, dòng này chưa cho biết Bank B đã khấu trừ bao nhiêu phí, Bank D đã ghi có hay chưa, hoặc người thụ hưởng nhận được bao nhiêu nếu có phí phía sau. Cần thêm chứng từ thanh toán/tra soát và sao kê phía nhận để kết luận số tiền cuối cùng.

## 9. Trạng thái thanh toán và ý nghĩa của sao kê

Các trạng thái thường gặp trong chuỗi thanh toán:

| Trạng thái nghiệp vụ | Ý nghĩa | Cách diễn giải cho khách hàng |
|---|---|---|
| Đã tiếp nhận | Ngân hàng nhận lệnh và tạo mã tham chiếu. | Lệnh đã được tiếp nhận, chưa khẳng định tiền đã rời ngân hàng gửi. |
| Đang kiểm tra | Đang xác minh thông tin, tuân thủ, nguồn tiền hoặc ngân hàng trung gian. | Lệnh đang được xử lý; có thể cần thêm chứng từ hoặc thời gian kiểm tra. |
| Đã ghi nợ khách hàng | Tài khoản nguồn đã bị ghi nợ theo chính sách. | Tiền đã bị trừ khỏi tài khoản nguồn; chưa đủ để kết luận người nhận đã được ghi có. |
| Đã gửi/đã chuyển tiếp | Thông điệp hoặc chỉ thị đã được gửi sang ngân hàng tiếp theo. | Lệnh đã rời bước xử lý hiện tại; cần theo dõi các chặng tiếp theo. |
| Đã quyết toán liên ngân hàng | Nghĩa vụ thanh toán giữa các ngân hàng đã được quyết toán theo luồng tương ứng. | Tiền đã được quyết toán ở cấp liên ngân hàng; ngân hàng nhận vẫn có thể cần kiểm tra trước khi ghi có. |
| Đã ghi có người thụ hưởng | Ngân hàng nhận xác nhận đã ghi có tài khoản người nhận. | Có thể xác nhận người thụ hưởng đã được ghi có theo số tiền/đồng tiền được xác nhận. |
| Bị từ chối | Một ngân hàng trong chuỗi từ chối xử lý. | Cần biết ngân hàng từ chối, lý do và việc tiền đã bị ghi nợ/hoàn lại chưa. |
| Đã trả lại (returned) | Khoản tiền được gửi ngược về ngân hàng gửi hoặc ngân hàng trước đó. | Số tiền hoàn có thể khác số tiền ban đầu do phí và tỷ giá; cần đối chiếu lý do và số thực nhận. |
| Chưa rõ kết quả | Chưa có bằng chứng cuối cùng về quyết toán hoặc ghi có. | Giữ trạng thái chờ tra soát; không khẳng định thành công hoặc thất bại. |

Một giao dịch có thể đã được ghi nợ trên sao kê khách hàng nhưng vẫn đang chờ tại ngân hàng trung gian. Tương tự, thông điệp được gửi đi thành công không có nghĩa tiền đã ghi có vào tài khoản người thụ hưởng. Nội dung trạng thái trên ứng dụng/sao kê phải mô tả đúng mốc nghiệp vụ đã hoàn tất.

## 10. Phân biệt gửi lại một lệnh với hai giao dịch hợp lệ

Khi khách hàng không nhận được phản hồi, họ có thể gửi lại lệnh chuyển tiền. Ngân hàng phải phân biệt việc gửi lại cùng một ý định với hai lệnh độc lập có cùng số tiền và người nhận.

| Tình huống | Dấu hiệu nhận diện | Xử lý đúng |
|---|---|---|
| Gửi lại cùng lệnh | Cùng mã yêu cầu gốc của khách hàng/kênh, cùng nội dung và cùng ý định; tham chiếu gốc/UETR (nếu có) được giữ liên kết. | Tra cứu giao dịch hiện có và trả trạng thái; không ghi nợ khách hàng hoặc gửi thanh toán lần hai. |
| Hai lệnh độc lập | Hai mã lệnh riêng, mỗi lệnh được khách hàng xác nhận riêng; có thể cùng người nhận, số tiền và nội dung. | Đánh giá từng lệnh theo số dư, hạn mức và quyền phê duyệt; cả hai có thể được thực hiện nếu hợp lệ. |
| Một lệnh bị ngân hàng trung gian từ chối rồi gửi lại theo cùng ý định | Có kết quả từ chối/hoàn trả của lệnh gốc và chỉ thị xử lý lại có căn cứ. | Xác định trạng thái cuối của lệnh gốc, tiền đã hoàn về chưa và tạo luồng xử lý tiếp theo có liên kết với lệnh gốc; không để hai lệnh cùng được thanh toán. |
| Khách hàng chủ động tạo lệnh mới sau khi lệnh cũ chưa rõ kết quả | Mã lệnh mới nhưng lệnh cũ chưa có kết quả cuối. | Cảnh báo nguy cơ trùng, tra cứu lệnh cũ và xác nhận ý định trước khi tiếp tục; không tự coi lệnh mới là retry hoặc tự động thanh toán cả hai. |

Không kết luận hai lệnh là trùng chỉ vì cùng số tiền, người nhận, ngân hàng trung gian hoặc thời điểm gần nhau. Ngược lại, không xem một lần gửi lại là giao dịch mới chỉ vì hệ thống nhận được một thông điệp mới. Mã tham chiếu, bằng chứng xác nhận và trạng thái lệnh gốc là căn cứ chính.

Ví dụ, khách hàng tạo lệnh `A-1001` chuyển 5.000 USD cho cùng người nhận. Ngân hàng đã ghi nợ nhưng phản hồi bị timeout; khách hàng bấm gửi lại cùng yêu cầu `A-1001`. Ngân hàng phải trả trạng thái của `A-1001`, không tạo lần ghi nợ hoặc thanh toán thứ hai. Nếu khách hàng chủ động tạo `A-1002` để chuyển thêm 5.000 USD, đây là ý định độc lập và phải được đánh giá riêng. Nếu `A-1001` vẫn chưa rõ kết quả, ngân hàng cần cảnh báo và xác minh trước khi cho `A-1002` đi tiếp để tránh thanh toán trùng ngoài ý muốn.

## 11. Tra soát giao dịch qua nhiều ngân hàng

Khi người chuyển hoặc người thụ hưởng báo chưa nhận được tiền, ngân hàng cần tra soát theo chuỗi thay vì chỉ kiểm tra sao kê tài khoản khách hàng. Hồ sơ tra soát nên liên kết:

- Mã yêu cầu tại kênh và mã giao dịch nội bộ của ngân hàng gửi.
- Tham chiếu ngân hàng gửi, UETR/EndToEndId nếu luồng có sử dụng.
- Thông điệp thanh toán gốc và các thông điệp sửa đổi, hủy, từ chối hoặc hoàn trả.
- Tên/BIC của từng ngân hàng trong chuỗi và vai trò của từng ngân hàng.
- Số tiền, đồng tiền, ngày giá trị và phí trên từng chặng có dữ liệu.
- Bút toán ghi nợ tài khoản khách hàng và bút toán tài khoản nostro/vostro liên quan.
- Xác nhận của ngân hàng trung gian và ngân hàng thụ hưởng.
- Chứng từ khách hàng cung cấp như sao kê người nhận, hóa đơn hoặc nội dung thanh toán.

### 11.1. Trình tự tra soát

1. Xác minh giao dịch khách hàng: lệnh gốc, quyền lập lệnh, số tiền, đồng tiền, người nhận và ngày giá trị.
2. Kiểm tra trạng thái tại ngân hàng gửi: đã ghi nợ, đã gửi, bị giữ để kiểm tra hay đã hủy.
3. Tra cứu tham chiếu liên ngân hàng và xác định ngân hàng đang giữ/đang xử lý khoản thanh toán.
4. Đối chiếu sao kê tài khoản đại lý: có khoản ghi nợ, ghi có, phí hoặc khoản treo tương ứng không.
5. Yêu cầu ngân hàng tiếp theo xác nhận đã nhận, từ chối, chuyển tiếp, quyết toán hay ghi có.
6. Nếu đã ghi có, lấy xác nhận số tiền, đồng tiền và ngày giá trị người thụ hưởng nhận được.
7. Nếu bị trả lại, xác định lý do, số tiền hoàn, phí bị khấu trừ và ngày giá trị hoàn.
8. Cập nhật trạng thái cuối, thông báo cho khách hàng và xử lý phí/chênh lệch nếu có căn cứ.

### 11.2. Không hoàn tiền khi kết quả còn chưa rõ

Nếu ngân hàng gửi chưa xác định được khoản tiền đã đến ngân hàng thụ hưởng hay chưa, tự động hoàn tiền cho người chuyển có thể tạo rủi ro trả tiền hai lần: người chuyển được hoàn tiền trong khi người thụ hưởng vẫn nhận được khoản thanh toán ban đầu. Ngược lại, giữ tiền vô thời hạn mà không tra soát cũng không phù hợp. Cần có trạng thái chờ, thời hạn xử lý theo quy định, đầu mối tra soát và quy tắc quyết định tiếp tục, hủy hoặc hoàn trả.

Chỉ thực hiện hoàn trả khi có căn cứ cho thấy khoản thanh toán đã bị từ chối/hoàn hoặc đã được thu hồi theo quy trình. Bút toán hoàn cần tham chiếu lệnh gốc; số tiền hoàn có thể khác do phí hoặc tỷ giá và phải giải thích được từng khoản chênh lệch.

## 12. Đối chiếu số tiền và diễn giải giữa các ngân hàng

Khi so sánh hai sao kê, không nên chỉ đối chiếu chuỗi diễn giải. Cần lập bảng đối chiếu theo định danh, số tiền, đồng tiền, ngày và trạng thái.

| Tiêu chí | Sao kê ngân hàng gửi | Sao kê ngân hàng trung gian/đại lý | Sao kê ngân hàng nhận |
|---|---|---|---|
| Chủ thể/tài khoản | Người chuyển và tài khoản nguồn. | Ngân hàng duy trì nostro/vostro. | Người thụ hưởng và tài khoản nhận. |
| Số tiền | Số tiền khách hàng bị ghi nợ và phí thu riêng nếu có. | Số tiền quyết toán từng chặng, phí hoặc khoản điều chỉnh. | Số tiền thực ghi có và phí phía nhận nếu có. |
| Đồng tiền | Đồng tiền tài khoản nguồn/chỉ thị. | Đồng tiền tài khoản đại lý hoặc đồng tiền quyết toán. | Đồng tiền tài khoản thụ hưởng. |
| Ngày | Ngày hạch toán/ngày giá trị của khách hàng. | Ngày hạch toán/ngày giá trị trên tài khoản đại lý. | Ngày ghi có/ngày giá trị người nhận. |
| Tham chiếu | Mã lệnh khách hàng và tham chiếu ngân hàng gửi. | Tham chiếu liên ngân hàng, nostro và phí. | Tham chiếu được ngân hàng nhận giữ lại. |
| Diễn giải | Người nhận, ngân hàng nhận, nội dung chuyển. | Ngân hàng đối ứng, mã thanh toán, phí và tham chiếu. | Người chuyển, ngân hàng gửi và nội dung thanh toán. |

Các khác biệt có thể hợp lệ nếu giải thích được:

- Ngày hạch toán khác ngày giá trị do lịch thanh toán hoặc giờ chốt.
- Số tiền ghi có thấp hơn số tiền chỉ thị do phí phía trung gian/ngân hàng nhận theo chỉ thị phí.
- Đồng tiền khác nhau do một hoặc nhiều lần quy đổi ngoại tệ.
- Nội dung diễn giải bị rút gọn hoặc mã hóa khác nhau nhưng tham chiếu gốc khớp.
- Mỗi ngân hàng dùng mã tham chiếu nội bộ khác nhau nhưng có bảng ánh xạ hoặc tham chiếu xuyên suốt.

Các khác biệt không thể giải thích, như thiếu bút toán, số tiền lệch không có phí/tỷ giá, người thụ hưởng không khớp hoặc một mã lệnh có nhiều lần ghi nợ, phải được đưa vào tra soát.

## 13. Tải cao, độ trễ và tính đúng của số dư

Trong giờ cao điểm hoặc khi hành lang thanh toán có nhiều ngân hàng trung gian, phản hồi có thể đến chậm hơn thời điểm ngân hàng ghi nợ hoặc gửi lệnh. Ngân hàng cần đặt mục tiêu độ trễ riêng cho tiếp nhận lệnh, ghi nợ khách hàng, gửi thông điệp, nhận xác nhận quyết toán và xác nhận ghi có cuối cùng. Các mục tiêu p95/p99 phải được quy định theo kênh, đồng tiền và loại thanh toán.

Các nguyên tắc nghiệp vụ cần bảo đảm:

- Một ý định thanh toán chỉ tạo một giao dịch tài chính; gửi lại cùng mã tham chiếu không ghi nợ hoặc gửi đi lần hai.
- Hai lệnh độc lập có mã riêng được đánh giá riêng; nếu cả hai hợp lệ thì cả hai có thể làm giảm số dư tài khoản nguồn.
- Kiểm tra số dư khả dụng và giữ chỗ theo thứ tự xử lý để các lệnh ghi nợ đồng thời không cùng sử dụng một phần tiền.
- Nếu ngân hàng ghi nợ khách hàng trước khi hoàn tất quyết toán, phải theo dõi khoản tiền đang chuyển/đang quyết toán và trạng thái hoàn trả; không hiển thị như đã ghi có cho người nhận.
- Nếu thông điệp đã gửi nhưng xác nhận cuối chưa về, giữ trạng thái đang xử lý/chưa rõ kết quả; không tự động gửi lệnh mới với mã khác.
- Số dư khách hàng phải nhất quán với bút toán đã ghi sổ, khoản giữ và khoản hoàn; không ghi nợ lần hai chỉ vì trạng thái ở kênh chưa cập nhật.
- Phí trung gian và phí ngân hàng nhận phải được ghi nhận theo đúng chỉ thị phí; không thu trùng khi đã bị khấu trừ trong khoản thanh toán.
- Khi trạng thái giữa các ngân hàng không đồng bộ, sao kê/thông báo phải nêu rõ mốc đã hoàn tất và thời điểm dữ liệu.

Nếu hai lệnh độc lập cùng tài khoản được gửi gần nhau, ngân hàng phải kiểm tra số dư khả dụng sau khi tính khoản giữ và giao dịch đã được chấp nhận trước đó. Ví dụ, số dư khả dụng 12.000 USD; hai lệnh độc lập mỗi lệnh 8.000 USD không thể cùng được ghi nợ nếu không có thấu chi/hạn mức phù hợp. Nếu một lệnh 8.000 USD được gửi lại cùng mã, chỉ một lần ghi nợ 8.000 USD được thực hiện.

## 14. Ngoại lệ thường gặp

| Ngoại lệ | Kiểm tra nghiệp vụ | Kết quả cần bảo đảm |
|---|---|---|
| Thiếu hoặc sai thông tin ngân hàng trung gian | BIC, tên ngân hàng, tài khoản đại lý và hành lang thanh toán. | Lệnh được sửa hoặc từ chối theo quy trình; không tự chọn ngân hàng trung gian không có căn cứ. |
| Ngân hàng trung gian từ chối | Mã/lý do từ chối, thời điểm và trạng thái tiền. | Xác định tiền đang ở đâu; xử lý sửa lệnh/hoàn trả và phí theo kết quả. |
| Ngân hàng nhận không tìm thấy khoản thanh toán | Tham chiếu, UETR/EndToEndId, ngày giá trị, số tiền và ngân hàng trung gian. | Tra soát từng chặng; không kết luận thất lạc chỉ từ một sao kê thiếu diễn giải. |
| Người thụ hưởng nhận thiếu tiền | Chỉ thị OUR/SHA/BEN, phí từng ngân hàng, tỷ giá và số tiền quyết toán. | Tách phí với chênh lệch tỷ giá; xác định bên chịu phí theo thỏa thuận. |
| Phí bị khấu trừ nhiều lần | Sao kê nostro, thông báo phí và bút toán thu phí khách hàng. | Không thu trùng; hoàn/điều chỉnh nếu có căn cứ. |
| Có nhiều lần đổi ngoại tệ | Đồng tiền từng chặng, tỷ giá, thời điểm và số tiền sau quy đổi. | Đối chiếu riêng từng lần; không gộp chênh lệch tỷ giá vào phí. |
| Tên ngân hàng trung gian bị hiển thị như ngân hàng nhận | BIC, vai trò ngân hàng trong thông điệp và tài khoản người thụ hưởng. | Sửa diễn giải hoặc giải thích vai trò; không xác nhận nhầm người nhận cuối. |
| Nội dung sao kê bị cắt ngắn | Chứng từ gốc và tham chiếu thanh toán. | Tra cứu từ dữ liệu gốc; không suy đoán nội dung bị thiếu. |
| Giao dịch bị giữ để kiểm tra tuân thủ | Yêu cầu bổ sung chứng từ, trạng thái kiểm tra và đơn vị xử lý. | Giữ trạng thái phù hợp; không báo đã hoàn tất trước khi có kết quả. |
| Giao dịch bị trả lại | Lý do trả, ngân hàng trả, số tiền/đồng tiền hoàn và phí. | Hoàn tiền theo số thực nhận và giải thích chênh lệch; liên kết với lệnh gốc. |
| Lệnh đã ghi nợ nhưng phản hồi timeout | Mã lệnh, bút toán khách hàng và trạng thái thanh toán từng chặng. | Trả trạng thái lệnh gốc; không ghi nợ hoặc chuyển tiền lần hai. |
| Hai lệnh độc lập cùng số tiền/người nhận | Mã lệnh và xác nhận riêng của khách hàng. | Xử lý độc lập nếu hợp lệ; không tự gộp hoặc bỏ một lệnh. |
| Ngân hàng trung gian đổi tên/sáp nhập | BIC, tên pháp lý, ngày hiệu lực và thông tin đại lý. | Đối chiếu theo định danh và thời điểm; giữ lịch sử tên trong chứng từ. |

## 15. Ví dụ nghiệp vụ tổng hợp

### Ví dụ A: Một khoản chuyển qua hai ngân hàng trung gian

Khách hàng tại Bank A yêu cầu chuyển 10.000 USD đến người thụ hưởng có tài khoản tại Bank D. Bank A không có quan hệ quyết toán USD trực tiếp với Bank D nên sử dụng Bank B và Bank C làm các ngân hàng trung gian theo tuyến thanh toán được thiết lập.

```mermaid
flowchart LR
    A[Khách hàng A] -->|Lệnh 10.000 USD| BA[Bank A]
    BA -->|Qua nostro USD| BB[Bank B]
    BB -->|Quyết toán tiếp| BC[Bank C]
    BC --> BD[Bank D]
    BD --> R[Người thụ hưởng]
```

Giả sử Bank A thu 15 USD riêng; Bank B khấu trừ 20 USD và Bank D thu 10 USD từ khoản đến. Bank A ghi nợ khách hàng 10.015 USD; số tiền sau phí Bank B là 9.980 USD; người thụ hưởng được ghi có 9.970 USD nếu không có chuyển đổi ngoại tệ và không có khoản phí khác. Sao kê Bank A, sao kê nostro của Bank A tại Bank B và sao kê Bank D sẽ có các số tiền/diễn giải khác nhau nhưng có thể đối chiếu qua tham chiếu và chứng từ.

Khi khách hàng hỏi vì sao người nhận thiếu 30 USD so với lệnh, ngân hàng cần giải thích 20 USD phí Bank B và 10 USD phí Bank D theo chỉ thị phí đã thỏa thuận. Không nói rằng Bank A đã thu 45 USD nếu 15 USD là phí riêng của Bank A và 30 USD bị khấu trừ ở phía sau.

### Ví dụ B: Đồng tiền tài khoản người nhận khác đồng tiền chuyển

Khách hàng bị ghi nợ 10.000 USD. Bank A chuyển USD qua các ngân hàng đại lý, nhưng tài khoản người thụ hưởng tại Bank D là EUR. Bank D quy đổi số tiền USD thực nhận sang EUR theo tỷ giá và quy tắc áp dụng tại thời điểm ghi có, đồng thời thu phí nhận tiền nếu có.

Để giải thích số tiền EUR, cần có ít nhất số USD Bank D nhận, tỷ giá USD/EUR, thời điểm áp dụng, phí nhận tiền và số EUR thực ghi có. Không thể lấy tỷ giá bán USD của Bank A tại ngày khách hàng lập lệnh để suy ra số EUR cuối cùng nếu Bank D thực hiện quy đổi.

### Ví dụ C: Gửi lại cùng lệnh sau timeout

Khách hàng tạo lệnh `A-1001` chuyển 5.000 USD. Bank A đã ghi nợ và gửi lệnh qua Bank B, nhưng kênh khách hàng bị timeout. Khách hàng gửi lại cùng yêu cầu `A-1001`.

Bank A tra cứu tham chiếu gốc và trả trạng thái hiện tại. Nếu lệnh đã ghi có tại Bank D, trả kết quả đã hoàn tất; nếu đang ở Bank C, giữ trạng thái đang xử lý; nếu bị trả lại, thông báo số tiền hoàn và phí theo kết quả. Trong mọi trường hợp, không tạo lệnh thanh toán thứ hai chỉ vì khách hàng gửi lại cùng ý định.

### Ví dụ D: Hai lệnh độc lập hợp lệ

Khách hàng tạo hai lệnh `A-2001` và `A-2002`, mỗi lệnh 5.000 USD đến cùng một người thụ hưởng. Khách hàng xác nhận riêng cả hai lệnh. Đây là hai giao dịch độc lập dù số tiền, người nhận và tuyến ngân hàng giống nhau. Nếu số dư khả dụng và hạn mức đủ, Bank A có thể ghi nợ tổng cộng 10.000 USD cộng phí theo từng lệnh. Mỗi lệnh cần có tham chiếu, trạng thái, phí và kết quả quyết toán riêng.

## 16. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận việc diễn giải giao dịch qua nhiều ngân hàng trung gian. Mức phí, thời hạn tra soát, mục tiêu độ trễ và quy tắc tỷ giá cụ thể phải lấy từ biểu phí, hợp đồng, quy định thanh toán và thỏa thuận đại lý có hiệu lực.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Một lệnh chuyển tiền đi qua từ hai ngân hàng trung gian trở lên. | Xác định đúng người chuyển, ngân hàng gửi, từng ngân hàng trung gian, ngân hàng thụ hưởng và người nhận cuối. |
| AC-02 | Sao kê người chuyển hiển thị tên ngân hàng trung gian. | Không diễn giải ngân hàng trung gian thành người thụ hưởng hoặc ngân hàng nhận cuối. |
| AC-03 | Ngân hàng gửi dùng tài khoản nostro tại ngân hàng đại lý. | Đối chiếu được bút toán nostro với lệnh khách hàng và tham chiếu liên ngân hàng; không nhầm sao kê nostro với sao kê khách hàng. |
| AC-04 | Luồng thông điệp và luồng tiền đi qua các tuyến khác nhau. | Xác định riêng trạng thái thông điệp và trạng thái quyết toán; không suy ra ghi có người nhận chỉ từ việc đã gửi thông điệp. |
| AC-05 | Chỉ thị phí OUR, SHA hoặc BEN. | Phân bổ phí theo chỉ thị và thỏa thuận áp dụng; thể hiện rõ phí ngân hàng gửi, phí trung gian và phí ngân hàng nhận. |
| AC-06 | Phí trung gian bị khấu trừ khỏi khoản thanh toán. | Số tiền ghi có người nhận được đối chiếu với số tiền chỉ thị trừ phí hợp lệ; không thu trùng. |
| AC-07 | Phí ngân hàng gửi thu riêng. | Số tiền ghi nợ khách hàng tách được tiền chuyển và phí; không cộng nhầm phí vào số tiền quyết toán. |
| AC-08 | Giao dịch có một lần chuyển đổi ngoại tệ. | Có số tiền trước/sau quy đổi, đồng tiền, tỷ giá, thời điểm và đơn vị áp dụng. |
| AC-09 | Giao dịch có nhiều lần chuyển đổi ngoại tệ. | Mỗi lần quy đổi được đối chiếu riêng; phân biệt chênh lệch tỷ giá với phí. |
| AC-10 | Sao kê các ngân hàng thể hiện diễn giải khác nhau. | Liên kết được cùng giao dịch bằng mã tham chiếu và dữ liệu gốc; giải thích được trường bị rút gọn/chuẩn hóa. |
| AC-11 | Người thụ hưởng báo chưa nhận tiền dù người chuyển đã bị ghi nợ. | Tra cứu trạng thái từng chặng; chỉ xác nhận đã nhận khi có bằng chứng ghi có từ ngân hàng thụ hưởng. |
| AC-12 | Giao dịch đã quyết toán liên ngân hàng nhưng ngân hàng nhận chưa ghi có. | Phân biệt quyết toán với ghi có cuối; xác định bước kiểm tra còn lại tại ngân hàng nhận. |
| AC-13 | Ngân hàng trung gian từ chối hoặc trả lệnh. | Ghi nhận lý do, số tiền/đồng tiền hoàn, phí và tham chiếu lệnh gốc; cập nhật trạng thái phù hợp. |
| AC-14 | Gửi lại cùng mã lệnh sau timeout. | Trả trạng thái lệnh cũ; không ghi nợ khách hàng hoặc gửi thanh toán lần hai. |
| AC-15 | Hai lệnh độc lập cùng số tiền và người nhận. | Xử lý riêng theo mã lệnh, số dư và hạn mức; không tự gộp thành một lệnh retry. |
| AC-16 | Hai lệnh ghi nợ cạnh tranh trên cùng tài khoản. | Số dư khả dụng và giữ chỗ được kiểm tra theo thứ tự; không cho phép tổng ghi nợ vượt khả năng sử dụng. |
| AC-17 | Giao dịch đang chờ xác nhận từ ngân hàng trung gian/ngân hàng nhận. | Giữ trạng thái chưa rõ kết quả và tra soát theo tham chiếu; không hoàn tiền hoặc gửi lại khi chưa đủ căn cứ. |
| AC-18 | Giao dịch chạy trong tải cao. | Độ trễ tiếp nhận, ghi nợ, gửi lệnh và cập nhật trạng thái đáp ứng mục tiêu p95/p99 đã thống nhất; không sai số dư hoặc thu phí trùng. |
| AC-19 | Đối soát cuối ngày giữa sao kê khách hàng, sao kê nostro và trạng thái thanh toán. | Khớp số tiền, đồng tiền, ngày giá trị, phí, mã tham chiếu và bút toán; sai lệch được đưa vào danh sách tra soát. |
| AC-20 | Khách hàng yêu cầu giải thích số tiền người thụ hưởng nhận được. | Cung cấp được số tiền chỉ thị, các phí bị khấu trừ, tỷ giá/quy đổi (nếu có), số tiền cuối và căn cứ cho từng chênh lệch. |

Một giao dịch qua nhiều ngân hàng chỉ được diễn giải đầy đủ khi ngân hàng xác định được vai trò từng bên, phân biệt luồng thông điệp với luồng tiền, nối được các mã tham chiếu, giải thích được phí và chuyển đổi ngoại tệ, đồng thời xác nhận đúng trạng thái cuối. Sao kê khách hàng, sao kê tài khoản đại lý và chứng từ ngân hàng nhận có thể khác nhau về nội dung và số tiền; các khác biệt phải được giải thích bằng bút toán, phí, tỷ giá, ngày giá trị và bằng chứng thanh toán, không bằng suy đoán từ một dòng diễn giải.
