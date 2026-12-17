# Số tiền hoàn khác số tiền gốc do phí hoặc tỷ giá

Trong chuyển tiền ngân hàng, số tiền ngân hàng nhận lại khi một giao dịch bị trả về có thể khác số tiền đã ghi Nợ tài khoản khách hàng hoặc số tiền ban đầu gửi đi. Chênh lệch thường xuất phát từ phí ngân hàng trung gian, phí ngân hàng thụ hưởng, phí trả lệnh, khấu trừ theo điều kiện chuyển tiền hoặc biến động tỷ giá giữa ngày chuyển và ngày hoàn. Một số trường hợp chỉ hoàn một phần tiền gốc; trường hợp khác hoàn đủ số tiền theo đồng tiền thanh toán nhưng khách hàng nhận ít hơn khi quy đổi về đồng tiền tài khoản.

Không thể kết luận ngân hàng hoàn thiếu chỉ bằng cách so sánh số tiền ghi Nợ ban đầu với số tiền ghi Có khi hoàn. Cần xác định **số tiền gốc theo từng đồng tiền, số tiền đã quyết toán, các khoản phí bị khấu trừ, tỷ giá và ngày quy đổi, điều khoản phân bổ phí/rủi ro tỷ giá, số tiền ròng thực nhận và số tiền ngân hàng phải trả lại khách hàng**. Mỗi khoản chênh lệch phải có căn cứ, được phân loại và truy vết đến giao dịch gốc.

## 1. Phân biệt các số tiền trong một giao dịch chuyển tiền bị hoàn

Một lệnh chuyển tiền quốc tế hoặc liên ngân hàng có thể có nhiều số tiền ở các chặng. Không dùng một trường “amount” để đại diện cho tất cả.

| Khoản tiền | Ý nghĩa | Nguồn đối chiếu |
|---|---|---|
| Số tiền khách hàng yêu cầu chuyển | Số tiền khách hàng nhập và xác nhận | Chỉ thị chuyển tiền, xác nhận giao dịch |
| Số tiền ghi Nợ tài khoản nguồn | Tổng số tiền thực tế bị trừ khỏi tài khoản khách hàng, có thể gồm tiền chuyển và phí thu riêng | Sổ phụ tài khoản, bút toán ghi Nợ, chứng từ thu phí |
| Số tiền gốc chuyển qua mạng | Số tiền và đồng tiền ngân hàng gửi đưa vào thông điệp thanh toán | Thông điệp thanh toán, mã tham chiếu mạng |
| Số tiền ngân hàng thụ hưởng dự kiến nhận | Số tiền sau khi áp dụng quy tắc phí, tỷ giá và định tuyến | Chỉ thị thanh toán, báo giá, điều khoản phí |
| Số tiền ngân hàng trung gian khấu trừ | Phí hoặc khoản khấu trừ tại một chặng trung gian | Sao kê nostro, thông báo phí, thông điệp hoàn trả |
| Số tiền hoàn gộp | Số tiền ngân hàng gửi/đối tác hoàn trước khi trừ các khoản phí hoặc điều chỉnh tiếp theo | Thông điệp hoàn trả, xác nhận đối tác |
| Phí bị khấu trừ trên đường hoàn | Phí ngân hàng trung gian, ngân hàng nhận hoặc phí xử lý hoàn | Thông báo phí, sao kê tài khoản thanh toán |
| Số tiền hoàn ròng ngân hàng thực nhận | Số tiền thực tế được ghi Có vào tài khoản nostro/tài khoản thanh toán | Sao kê nostro, báo cáo quyết toán |
| Số tiền khách hàng được hoàn | Số tiền ngân hàng ghi Có lại tài khoản nguồn theo hợp đồng và phân bổ phí/rủi ro tỷ giá | Bảng tính hoàn, phê duyệt và bút toán ghi Có |

Ví dụ, khách hàng bị ghi Nợ 1.000 USD, ngân hàng gửi 1.000 USD qua mạng, nhưng ngân hàng trung gian khấu trừ 30 USD khi hoàn. Ngân hàng gửi chỉ nhận lại 970 USD. Khoản chênh lệch 30 USD cần được xác minh là phí nào, ai chịu theo điều khoản và có được khấu trừ vào số tiền hoàn khách hàng hay ngân hàng phải chịu.

Nếu số tiền gốc được chuyển bằng EUR nhưng tài khoản khách hàng bằng USD, phải lưu cả số tiền EUR trên thông điệp và số USD ghi Nợ. Khi hoàn, cũng phải lưu số tiền EUR thực nhận và số USD được ghi Có lại. So sánh số tiền khác đồng tiền mà không quy đổi theo tỷ giá và ngày tương ứng sẽ dẫn đến kết luận sai.

## 2. Phân loại nguyên nhân chênh lệch

Chênh lệch giữa số tiền gốc và số tiền hoàn có thể do một hoặc nhiều nguyên nhân. Mỗi nguyên nhân có cách tính và bên chịu trách nhiệm khác nhau.

| Nguyên nhân | Biểu hiện | Bằng chứng cần có |
|---|---|---|
| Phí ngân hàng trung gian | Số tiền hoàn bị trừ trước khi về ngân hàng gửi | Sao kê nostro, thông báo phí hoặc chi tiết khấu trừ của ngân hàng đại lý |
| Phí ngân hàng thụ hưởng | Ngân hàng nhận khấu trừ phí trước khi hoàn | Thông báo hoàn trả và bảng phí của ngân hàng nhận |
| Phí xử lý hoàn | Đối tác thu phí do từ chối, sửa hoặc trả lệnh | Mã lý do hoàn, thông báo phí và điều khoản dịch vụ |
| Phí chuyển tiền ban đầu không hoàn lại | Khách hàng được hoàn tiền chuyển nhưng không được hoàn phí ban đầu | Biểu phí và xác nhận thu phí lúc lập lệnh |
| Chênh lệch tỷ giá | Tiền hoàn được quy đổi ở tỷ giá khác tỷ giá chuyển ban đầu | Tỷ giá ban đầu, tỷ giá hoàn, thời điểm và chứng từ giao dịch ngoại hối |
| Hoàn một phần | Chỉ một phần gốc được trả lại | Thông điệp hoàn, lý do hoàn một phần và số tiền còn lại |
| Khấu trừ nghĩa vụ hợp lệ | Có khoản được phép bù trừ hoặc thu hồi theo thỏa thuận | Hợp đồng, quyết định xử lý và chứng từ bù trừ |
| Sai lệch chưa giải thích | Số tiền nhận khác thông điệp, không có chứng từ phí hoặc tỷ giá | Hồ sơ tra soát với ngân hàng đối tác; chưa được tự phân loại thành phí |

Không được mặc định mọi chênh lệch đều là phí ngân hàng trung gian. Nếu không có bằng chứng, phải mở ngoại lệ tra soát và giữ nguyên số tiền thực nhận trong tài khoản chờ phù hợp. Không tự ghi giảm khoản phải trả khách hàng chỉ để khớp số tiền.

## 3. Phân biệt phí chuyển tiền ban đầu và phí phát sinh khi hoàn

Phí chuyển tiền ban đầu và phí hoàn trả là hai khoản khác nhau, có thể được thu ở hai thời điểm và do các bên khác nhau chịu.

| Loại phí | Thời điểm phát sinh | Ví dụ | Cách đối chiếu |
|---|---|---|---|
| Phí ngân hàng gửi khi lập lệnh | Khi khách hàng xác nhận hoặc khi lệnh được xử lý | Phí dịch vụ chuyển tiền | Biểu phí, xác nhận khách hàng và bút toán thu phí |
| Phí ngân hàng trung gian khi chuyển đi | Khi thông điệp đi qua ngân hàng đại lý | Phí đại lý hoặc phí xử lý tại chặng trung gian | Thông điệp và sao kê nostro |
| Phí ngân hàng nhận | Khi ngân hàng thụ hưởng nhận hoặc ghi Có | Phí nhận tiền theo sản phẩm | Bảng phí ngân hàng nhận và xác nhận người thụ hưởng |
| Phí ngân hàng trung gian khi hoàn | Khi khoản tiền quay lại qua một hoặc nhiều ngân hàng | Phí chuyển tiếp/hoàn trả | Thông báo khấu trừ và sao kê tài khoản thanh toán |
| Phí ngân hàng gửi xử lý hoàn | Khi ngân hàng gửi tiếp nhận và xử lý tiền hoàn | Phí tra soát hoặc xử lý hoàn nếu biểu phí cho phép | Biểu phí, điều khoản và chứng từ thu phí |

Nếu phí chuyển tiền ban đầu không hoàn lại, khách hàng có thể nhận lại toàn bộ tiền gốc nhưng vẫn không được hoàn phí ban đầu. Nếu phí hoàn được trừ trực tiếp vào số tiền ngân hàng nhận, số tiền khách hàng được hoàn có thể thấp hơn số tiền gốc. Hai khoản phải được trình bày riêng để khách hàng hiểu vì sao số tiền ròng khác số tiền đã ghi Nợ.

Không thu cùng một khoản phí hai lần. Nếu 30 USD đã bị ngân hàng trung gian khấu trừ vào số tiền hoàn và khách hàng chịu khoản phí đó, ngân hàng không được tiếp tục ghi Nợ thêm 30 USD dưới dạng phí hoàn nếu không có khoản phí khác, căn cứ riêng và thông báo rõ.

## 4. Điều khoản phân bổ phí giữa người gửi và người nhận

Với chuyển tiền quốc tế, chỉ thị có thể quy định cách phân bổ phí giữa người gửi, ngân hàng gửi, ngân hàng trung gian và người nhận. Một số mã lựa chọn phí thường gặp:

| Mã/loại chỉ thị | Cách hiểu thông dụng | Điều cần kiểm tra |
|---|---|---|
| OUR | Người gửi chịu phí theo thỏa thuận dịch vụ | Phạm vi phí được bao gồm, khoản phí thực tế của ngân hàng trung gian/nhận và cơ chế thu bổ sung nếu có |
| SHA | Người gửi chịu phí ngân hàng gửi; phí các ngân hàng khác thường do người nhận chịu | Số tiền người nhận thực nhận và các khoản khấu trừ tại từng chặng |
| BEN | Người nhận chịu các khoản phí theo điều kiện dịch vụ | Phí được khấu trừ vào tiền chuyển/tiền hoàn và số tiền ròng người nhận hoặc người gửi nhận |

Ý nghĩa chi tiết và khả năng áp dụng phụ thuộc mạng thanh toán, ngân hàng đại lý, đồng tiền, quốc gia và điều khoản của dịch vụ. Không hứa rằng lựa chọn OUR luôn bảo đảm người nhận hoặc người gửi nhận đúng một số tiền tuyệt đối nếu có khoản phí ngoài phạm vi thỏa thuận hoặc quy tắc bắt buộc khác.

Khi lệnh bị trả về, phải xem điều khoản phí áp dụng cho giao dịch ban đầu và điều khoản riêng cho việc hoàn trả. Không mặc định mã OUR/SHA/BEN của lệnh gốc tự quyết định toàn bộ phí phát sinh khi hoàn. Cần xác định:

- Phí ban đầu đã thu ở ngân hàng gửi có hoàn lại không.
- Phí trung gian khi chuyển đi đã bị khấu trừ chưa.
- Phí ngân hàng nhận có phát sinh trước khi trả tiền không.
- Phí ngân hàng trung gian trên đường hoàn do bên nào chịu.
- Phí xử lý hoàn của ngân hàng gửi có được phép thu không.
- Khách hàng đã được thông báo và chấp thuận cách tính nào.

## 5. Chênh lệch do tỷ giá giữa ngày chuyển và ngày hoàn

Khi tiền chuyển và tiền hoàn đi qua hai đồng tiền, số tiền quy đổi có thể khác nhau dù số tiền theo đồng tiền thanh toán không đổi. Tỷ giá áp dụng khi chuyển thường được xác lập tại thời điểm giao dịch ngoại hối ban đầu; tỷ giá khi hoàn có thể được xác lập vào ngày ngân hàng nhận và xử lý tiền hoàn, tùy thỏa thuận.

Các dữ liệu phải lưu:

- Đồng tiền tài khoản nguồn.
- Số tiền và đồng tiền khách hàng yêu cầu chuyển.
- Tỷ giá ban đầu, chiều yết giá và thời điểm hiệu lực.
- Số tiền sau quy đổi được gửi qua mạng.
- Ngày giá trị của giao dịch ngoại hối ban đầu.
- Số tiền và đồng tiền hoàn thực nhận.
- Các khoản phí bị khấu trừ và đồng tiền thu phí.
- Tỷ giá áp dụng khi hoàn, chiều yết giá và thời điểm hiệu lực.
- Số tiền ghi Có lại tài khoản khách hàng.
- Chênh lệch tỷ giá và bên chịu rủi ro theo hợp đồng.

Không chỉ lưu con số tỷ giá như 0,92 hoặc 1,08 mà thiếu chiều yết giá. Phải thể hiện rõ ví dụ “1 USD = 0,92 EUR” hoặc “1 EUR = 1,0870 USD”. Nếu không, phép quy đổi có thể bị đảo chiều.

### 5.1. Ví dụ chuyển USD sang EUR và hoàn lại bằng EUR

Giả sử:

- Khách hàng có tài khoản USD và yêu cầu chuyển số tiền tương đương 1.000 USD.
- Tỷ giá ban đầu: 1 USD = 0,92 EUR.
- Số tiền gửi qua mạng: 920 EUR.
- Khi hoàn, ngân hàng nhận lại 920 EUR trước phí; phí ngân hàng trung gian bị khấu trừ 40 EUR.
- Số tiền hoàn ròng: 880 EUR.
- Tỷ giá tại ngày hoàn: 1 USD = 0,90 EUR.

Số tiền quy đổi về USD theo tỷ giá ngày hoàn:

\[
\text{USD hoàn} = \frac{880\ \text{EUR}}{0,90\ \text{EUR/USD}}
= 977,78\ \text{USD}
\]

Khách hàng nhận 977,78 USD nếu điều khoản quy định quy đổi tiền hoàn theo tỷ giá ngày hoàn và khách hàng chịu khoản phí 40 EUR. Chênh lệch so với 1.000 USD ban đầu là:

\[
977,78 - 1.000 = -22,22\ \text{USD}
\]

Để giải thích chênh lệch, tách hai thành phần:

- Biến động tỷ giá: 920 EUR quy đổi ở tỷ giá hoàn 0,90 tương đương 1.022,22 USD, cao hơn 1.000 USD ban đầu 22,22 USD.
- Phí 40 EUR quy đổi theo tỷ giá hoàn tương đương 44,44 USD.
- Tác động ròng: 22,22 USD tăng do tỷ giá trừ 44,44 USD phí = giảm 22,22 USD.

Đây là ví dụ minh họa số học. Việc khách hàng được nhận 977,78 USD, được hoàn 1.000 USD hay được nhận số tiền khác phải theo hợp đồng, lựa chọn chịu phí, quy tắc tỷ giá và chính sách xử lý hoàn của ngân hàng. Không mặc định ngân hàng phải dùng tỷ giá ban đầu hoặc tỷ giá ngày hoàn nếu điều khoản chưa quy định.

### 5.2. Hoàn cùng đồng tiền với tài khoản nguồn

Nếu khách hàng bị ghi Nợ 1.000 USD và ngân hàng nhận lại 970 USD, không có chuyển đổi tiền tệ khi hoàn, chênh lệch 30 USD có thể là phí đã bị khấu trừ. Ngân hàng phải xác định khoản phí đó thuộc ngân hàng nào và ai chịu:

- Nếu khách hàng chịu phí và điều khoản cho phép khấu trừ, số tiền ghi Có khách hàng có thể là 970 USD.
- Nếu ngân hàng gửi chịu phí hoặc đã cam kết hoàn đủ gốc, ngân hàng có thể phải ghi Có khách hàng 1.000 USD và tự chịu phần thiếu 30 USD theo bút toán chi phí/thu hồi phù hợp.
- Nếu 970 USD là khoản hoàn một phần, phần còn lại 30 USD phải tiếp tục được tra soát; không tự ghi nhận là phí.

## 6. Công thức đối chiếu số tiền hoàn

Trước tiên, phải quy đổi mọi khoản về cùng đồng tiền và cùng cơ sở so sánh. Công thức khái quát:

\[
\text{Số tiền hoàn ròng}
= \text{Số tiền hoàn gộp}
- \text{Phí bị khấu trừ}
- \text{Khoản khấu trừ hợp lệ khác}
\]

Nếu số tiền hoàn ròng khác đồng tiền tài khoản khách hàng:

\[
\text{Số tiền quy đổi}
= \text{Số tiền hoàn ròng}
\times \text{Tỷ giá theo chiều yết giá đã xác định}
\]

Hoặc chia cho tỷ giá nếu tỷ giá được yết theo chiều ngược lại. Trên chứng từ phải nêu rõ chiều yết giá để người kiểm tra tái lập phép tính.

Số tiền ghi Có lại khách hàng còn phụ thuộc phân bổ phí và rủi ro tỷ giá:

\[
\text{Tiền khách hàng nhận}
= \text{Số tiền hoàn ròng quy đổi}
\pm \text{Khoản ngân hàng chịu/thu riêng theo hợp đồng}
\]

Đây là khung đối chiếu, không phải công thức tự động áp dụng cho mọi sản phẩm. Khoản phí thu riêng phải được thể hiện riêng; nếu phí đã bị trừ khỏi tiền hoàn gộp thì không được trừ lần nữa.

## 7. Quy trình tra soát khi số tiền hoàn khác số tiền gốc

Tra soát phải đi từ chỉ thị gốc đến từng chặng tiền và kết thúc bằng một bảng phân bổ chênh lệch có thể kiểm tra lại.

1. **Xác định giao dịch gốc:** tra cứu mã lệnh ngân hàng, mã tham chiếu khách hàng, mã tham chiếu mạng, tài khoản nguồn, người thụ hưởng, số tiền và đồng tiền.
2. **Xác định trạng thái gốc:** đã ghi Nợ chưa, đã gửi mạng chưa, đã quyết toán chưa, ngân hàng nhận đã ghi Có chưa và lý do trả tiền.
3. **Xác định luồng hoàn:** ai khởi tạo hoàn, ngân hàng nào trả, ngày gửi hoàn, ngày ngân hàng gửi nhận thông điệp và mã tham chiếu hoàn.
4. **Đối chiếu số tiền theo từng chặng:** số tiền gốc, số tiền đã quyết toán, số tiền ngân hàng trung gian nhận, phí bị trừ, số tiền hoàn gộp và số tiền hoàn ròng.
5. **Kiểm tra đồng tiền và tỷ giá:** xác định có quy đổi khi chuyển đi hoặc khi hoàn không; lấy tỷ giá, chiều yết giá, ngày giá trị và thời điểm hiệu lực.
6. **Xác định bên chịu phí/rủi ro:** đọc chỉ thị OUR/SHA/BEN hoặc thỏa thuận tương ứng, biểu phí và điều khoản hoàn trả.
7. **Tính số tiền khách hàng được nhận:** tách phí ban đầu, phí hoàn, phí trung gian, chênh lệch tỷ giá và phần hoàn thiếu chưa giải thích.
8. **Phê duyệt kết quả:** người có thẩm quyền xác nhận khoản khấu trừ, khoản ngân hàng chịu hoặc khoản cần tiếp tục tra soát.
9. **Ghi sổ và thông báo:** ghi Có khách hàng hoặc tài khoản chờ phù hợp, hạch toán phí/chênh lệch riêng và gửi chứng từ giải thích.
10. **Đóng tra soát:** chỉ đóng khi số tiền, đồng tiền, phí, tỷ giá, bút toán và bằng chứng đối tác khớp hoặc có quyết định xử lý ngoại lệ.

Không đóng tra soát chỉ vì tiền đã về tài khoản nostro. Cần xác định khoản tiền thuộc giao dịch nào, có bị khấu trừ gì và số tiền nào được trả cho khách hàng.

## 8. Hồ sơ và bằng chứng cần lưu

Hồ sơ phải đủ để một nhân viên khác có thể tái lập lý do chênh lệch mà không cần dựa vào giải thích miệng.

| Hồ sơ | Nội dung cần lưu | Mục đích |
|---|---|---|
| Chỉ thị chuyển tiền gốc | Số tiền, đồng tiền, tài khoản nguồn, người nhận, mã lệnh, mã tham chiếu, ngày và điều khoản phí | Xác định nghĩa vụ ban đầu |
| Chứng từ ghi Nợ | Số tiền chuyển, phí thu riêng, tỷ giá và tổng tiền ghi Nợ | Xác định tác động số dư khách hàng |
| Thông điệp thanh toán | Số tiền, đồng tiền, ngân hàng trung gian, ngân hàng thụ hưởng, mã tham chiếu mạng | Xác định số tiền gửi qua từng chặng |
| Xác nhận quyết toán | Số tiền và ngày thanh toán thực tế | Xác định nghĩa vụ đã hoàn tất |
| Thông điệp hoàn trả | Mã lý do hoàn, số tiền, đồng tiền, mã tham chiếu giao dịch gốc và ngày hoàn | Xác định nguyên nhân và số tiền hoàn |
| Sao kê nostro | Dòng tiền ghi Nợ/Ghi Có, ngày hạch toán, ngày giá trị, phí và mã tham chiếu | Xác minh tiền thực nhận và khấu trừ |
| Chứng từ phí | Ngân hàng thu, loại phí, số tiền, đồng tiền, bên chịu phí | Chứng minh chênh lệch do phí |
| Chứng từ tỷ giá | Tỷ giá ban đầu và tỷ giá hoàn, chiều yết giá, thời điểm và ngày giá trị | Tái lập chênh lệch ngoại hối |
| Bảng tính hoàn | Số tiền gộp, phí, số tiền ròng, tỷ giá, số tiền ghi Có khách hàng | Giải thích kết quả cuối cùng |
| Phê duyệt ngoại lệ | Người lập, người duyệt, căn cứ và quyết định phân bổ | Kiểm soát khoản khấu trừ hoặc bù đắp |

Nếu đối tác chỉ gửi một số tiền hoàn mà không nêu phí, ngân hàng cần yêu cầu chi tiết hoặc mở tra soát. Không tự gán phần chênh lệch thành phí ngân hàng trung gian chỉ dựa vào việc số tiền nhận nhỏ hơn số tiền gốc.

## 9. Trạng thái hoàn trả và xử lý từng trường hợp

Hoàn trả là một giao dịch riêng có liên kết với lệnh gốc. Có thể có các trạng thái:

| Trạng thái | Ý nghĩa | Tác động số dư |
|---|---|---|
| Đang yêu cầu hoàn/thu hồi | Ngân hàng gửi yêu cầu đối tác trả tiền | Chưa ghi Có khách hàng nếu tiền chưa thực nhận hoặc chưa đủ căn cứ |
| Đối tác xác nhận trả | Đối tác chấp nhận xử lý hoàn | Chưa đồng nghĩa tiền đã về |
| Đang chuyển hoàn | Tiền đang đi qua các ngân hàng trung gian | Theo dõi khoản phải thu/hoàn chờ, chưa ghi Có khách hàng nếu chưa nhận tiền theo chính sách |
| Đã nhận hoàn gộp | Ngân hàng nhận được khoản tiền hoàn trước hoặc sau một số khấu trừ | Ghi nhận vào tài khoản thanh toán hoặc tài khoản chờ, gắn với mã gốc |
| Đã xác minh phí/tỷ giá | Đã có căn cứ cho chênh lệch | Xác định số tiền ròng được hoàn và bên chịu khoản thiếu |
| Đã ghi Có khách hàng | Số tiền hoàn được chuyển vào tài khoản nguồn hoặc tài khoản nhận hợp lệ | Số dư khách hàng tăng theo số tiền thực ghi Có |
| Hoàn một phần/chờ phần còn lại | Mới nhận một phần tiền hoàn | Ghi nhận phần đã nhận; tiếp tục theo dõi số tiền còn thiếu |
| Đã đóng tra soát | Các khoản chênh lệch được giải thích và xử lý | Tổng bút toán, phí và số tiền khách hàng nhận đã được đối chiếu |

Nếu tài khoản nguồn đã đóng hoặc bị hạn chế ghi Có, ngân hàng phải xử lý tiền hoàn theo quy trình tài khoản chờ hoặc liên hệ khách hàng để xác minh tài khoản nhận hợp lệ. Không tự chuyển sang tài khoản khác chỉ vì tài khoản cũ không nhận được tiền.

## 10. Bút toán khi tiền hoàn về

Bút toán phải phản ánh tiền thực nhận, nghĩa vụ với khách hàng và khoản phí/chênh lệch theo đúng bên chịu. Không xóa hoặc sửa bút toán chuyển tiền gốc; giao dịch hoàn được ghi nhận bằng bút toán mới có tham chiếu giao dịch ban đầu.

### 10.1. Giao dịch gốc và hoàn cùng đồng tiền

Giả sử khách hàng đã chuyển 1.000 USD. Ngân hàng đã ghi Nợ khách hàng và quyết toán qua tài khoản nostro.

**Khi ghi Nợ khách hàng và ghi nhận nghĩa vụ chuyển tiền:**

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng USD | 1.000 | |
| Phải trả chuyển tiền quốc tế USD | | 1.000 |

**Khi quyết toán đi qua nostro:**

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Phải trả chuyển tiền quốc tế USD | 1.000 | |
| Tiền gửi tại ngân hàng đại lý (nostro) USD | | 1.000 |

Giả sử giao dịch bị trả; chứng từ cho thấy khoản hoàn gộp là 1.000 USD, ngân hàng trung gian khấu trừ 30 USD phí và ngân hàng gửi thực nhận 970 USD.

**Khi nhận tiền hoàn ròng vào nostro, đồng thời ghi nhận phí bị khấu trừ:**

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi tại ngân hàng đại lý (nostro) USD | 970 | |
| Chi phí phí ngân hàng trung gian USD | 30 | |
| Phải trả tiền hoàn/chuyển tiền chờ xác minh USD | | 1.000 |

**Nếu khách hàng chịu phí 30 USD và được hoàn 970 USD:**

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Phải trả tiền hoàn/chuyển tiền chờ xác minh USD | 1.000 | |
| Tiền gửi khách hàng USD | | 970 |
| Thu hồi phí ngân hàng trung gian/thu phí dịch vụ USD | | 30 |

Khoản thu hồi phí 30 USD bù cho chi phí phí trung gian đã ghi nhận khi tiền hoàn về. Không ghi Nợ thêm 30 USD vào khách hàng nếu khoản phí đã được khấu trừ trực tiếp trước khi ngân hàng nhận 970 USD và không có khoản phí riêng khác được phép thu. Hồ sơ phải thể hiện khách hàng được hoàn ròng 970 USD và 30 USD đã bị khấu trừ tại chặng trung gian.

**Nếu ngân hàng chịu phí và cam kết hoàn đủ 1.000 USD cho khách hàng:**

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Phải trả tiền hoàn/chuyển tiền chờ xác minh USD | 1.000 | |
| Tiền gửi khách hàng USD | | 1.000 |

Chi phí phí trung gian 30 USD đã được ghi nhận ở bút toán nhận tiền hoàn và do ngân hàng chịu trong trường hợp này. Đây là sơ đồ minh họa; tài khoản chi phí, khoản phải thu đối tác hoặc cách ghi nhận khác phải theo sơ đồ kế toán và căn cứ thu hồi thực tế của ngân hàng.

### 10.2. Phí được thu riêng, không khấu trừ vào tiền hoàn

Nếu ngân hàng nhận lại đủ 1.000 USD nhưng có một khoản phí 30 USD được phép thu riêng từ khách hàng, có thể ghi:

| Nghiệp vụ | Tài khoản Nợ | Tài khoản Có | Số tiền |
|---|---|---|---:|
| Nhận hoàn đủ | Nostro USD | Phải trả tiền hoàn USD | 1.000 |
| Ghi Có tiền hoàn cho khách hàng | Phải trả tiền hoàn USD | Tiền gửi khách hàng USD | 1.000 |
| Thu phí hoàn riêng theo điều khoản | Tiền gửi khách hàng USD | Thu phí dịch vụ/Phải thu phí | 30 |

Trong trường hợp này, khách hàng được ghi Có 1.000 USD rồi bị thu riêng 30 USD, nên số dư tăng ròng 970 USD. Chứng từ phải thể hiện rõ hai bút toán. Không vừa ghi Có 970 USD vừa ghi Nợ phí 30 USD nếu khoản 30 USD đã được khấu trừ trong số tiền hoàn; làm như vậy sẽ tính phí hai lần.

### 10.3. Hoàn bằng đồng tiền khác đồng tiền tài khoản

Nếu tiền gốc được ghi Nợ bằng USD nhưng khoản hoàn nhận về bằng EUR, ngân hàng phải theo dõi số EUR thực nhận và giao dịch quy đổi riêng. Ví dụ ngân hàng nhận 880 EUR và chuyển đổi thành 977,78 USD theo tỷ giá hoàn 1 USD = 0,90 EUR:

- Ghi nhận 880 EUR vào nostro EUR và khoản phải trả hoàn bằng EUR.
- Thực hiện giao dịch ngoại hối theo tỷ giá và ngày hiệu lực được xác nhận.
- Ghi nhận số USD tương ứng, chênh lệch tỷ giá và phí theo sơ đồ kế toán.
- Ghi Có tài khoản khách hàng USD theo số tiền được xác định theo hợp đồng và phê duyệt.

Không ghi Có USD theo một số tiền tự ước lượng từ tỷ giá thị trường. Phải dùng giao dịch FX thực tế hoặc quy tắc tỷ giá được thỏa thuận, lưu chiều yết giá và chứng từ.

## 11. Hoàn một phần và nhiều lần hoàn

Một lệnh gốc có thể được trả lại toàn bộ hoặc một phần. Một số hệ thống đối tác có thể gửi nhiều thông điệp hoàn cho cùng một giao dịch gốc. Ngân hàng phải phân biệt một thông điệp hoàn bị gửi lại với nhiều khoản hoàn một phần hợp lệ.

| Trường hợp | Dấu hiệu | Xử lý |
|---|---|---|
| Một khoản hoàn toàn bộ | Một mã hoàn, số tiền bằng phần gốc được trả theo thông điệp | Đối chiếu phí và tỷ giá, sau đó xử lý một lần |
| Hoàn một phần | Số tiền hoàn nhỏ hơn phần gốc chưa được trả | Ghi nhận phần đã nhận; theo dõi phần còn lại theo mã lệnh gốc |
| Nhiều lần hoàn hợp lệ | Cùng mã lệnh gốc nhưng các mã hoàn khác nhau và có số tiền riêng | Ghi nhận từng khoản một lần; cộng dồn và đối chiếu tổng với nghĩa vụ gốc |
| Một thông điệp hoàn bị gửi lại | Cùng mã hoàn và cùng nội dung | Trả trạng thái khoản hoàn gốc; không ghi Có hoặc ghi tăng nostro lần hai |
| Hai thông điệp hoàn khác mã nhưng cùng số tiền | Có thể là hai khoản hoàn hoặc một khoản bị gửi trùng | Kiểm tra mã hoàn, sao kê nostro, mã tham chiếu mạng và xác nhận đối tác |

Tổng số tiền hoàn không được vượt quá số tiền có thể hoàn của giao dịch gốc, sau khi xét các khoản đã hoàn, phí hợp lệ và các điều chỉnh có căn cứ. Nếu tổng hoàn vượt, phải mở ngoại lệ; không tự ghi nhận phần vượt vào tài khoản khách hàng.

Ví dụ, lệnh gốc 1.000 USD bị hoàn hai lần: lần đầu 600 USD, lần sau 370 USD, tổng 970 USD. Nếu chứng từ cho thấy 30 USD là phí trung gian được phép khấu trừ và khách hàng chịu phí, tổng hoàn ròng 970 USD có thể được giải thích. Nếu không có chứng từ phí, phần chênh lệch 30 USD vẫn phải tiếp tục tra soát.

## 12. Phân biệt hoàn trả, hủy, thu hồi và đảo bút toán

Các thuật ngữ này có tác động khác nhau:

| Hành động | Ý nghĩa | Tác động tiền |
|---|---|---|
| Hủy trước khi gửi | Chỉ thị bị dừng trước khi chuyển qua mạng hoặc phát sinh nghĩa vụ không thể thu hồi | Giải phóng giữ chỗ; không cần ghi Có hoàn tiền nếu chưa ghi Nợ |
| Yêu cầu thu hồi (recall) | Ngân hàng gửi đề nghị đối tác trả lại tiền đã gửi | Chưa có tiền về cho đến khi đối tác chấp nhận và thực hiện |
| Hoàn trả (return) | Ngân hàng nhận/đối tác trả lại khoản tiền theo quy tắc thanh toán | Có luồng tiền hoàn riêng; số tiền có thể bị khấu trừ phí hoặc quy đổi |
| Đảo bút toán (reversal) | Ghi bút toán đối ứng để sửa một ghi nhận kế toán sai hoặc theo quy tắc nghiệp vụ | Phải tham chiếu bút toán gốc; không đồng nghĩa tiền đã quay về từ ngân hàng khác |
| Hoàn tiền cho khách hàng | Ngân hàng ghi Có lại tài khoản khách hàng theo số tiền được xác định | Là tác động số dư khách hàng, có thể sau khi đã nhận và xác minh tiền hoàn |

Không coi yêu cầu thu hồi đã gửi là tiền hoàn đã nhận. Không đảo bút toán ghi Nợ khách hàng chỉ vì ngân hàng đã gửi yêu cầu recall. Khi tiền thực sự về, ghi nhận giao dịch hoàn và xử lý phí/tỷ giá theo chứng từ.

## 13. Các trường hợp cần tiếp tục tra soát

Một số trường hợp chưa đủ căn cứ để xác định số tiền khách hàng được hoàn:

- Ngân hàng nhận thông báo “returned” nhưng chưa có số tiền hoặc đồng tiền hoàn.
- Số tiền về nostro thấp hơn thông điệp hoàn nhưng không có chi tiết phí.
- Thông điệp hoàn có số tiền khác sao kê nostro.
- Tiền hoàn về bằng đồng tiền khác với đồng tiền lệnh gốc mà chưa có tỷ giá.
- Có nhiều mã hoàn cho cùng lệnh gốc nhưng không rõ là các phần hoàn hay thông điệp trùng.
- Ngân hàng đại lý ghi Có nostro nhưng không tìm thấy mã giao dịch gốc.
- Khách hàng khiếu nại phí đã bị thu ở cả ngân hàng gửi và ngân hàng trung gian.
- Số tiền hoàn đã được ghi Có khách hàng nhưng sau đó có thông điệp điều chỉnh/thu hồi từ đối tác.

Trong các trường hợp này, khoản tiền phải được ghi nhận và theo dõi theo tài khoản chờ phù hợp; nhân viên cần mở tra soát với đối tác. Không tự chọn tỷ giá, không ước lượng phí, không ghi Có vượt số tiền đã xác minh và không đóng tra soát chỉ vì khách hàng đã nhận một phần tiền.

## 14. Phê duyệt và trách nhiệm xử lý chênh lệch

Quyết định ai chịu khoản chênh lệch có thể ảnh hưởng trực tiếp đến số dư khách hàng và chi phí ngân hàng. Vì vậy, người lập bảng tính hoàn không nên tự phê duyệt ngoại lệ do mình lập.

Hồ sơ phê duyệt cần có:

- Số tiền gốc và số tiền đã ghi Nợ khách hàng.
- Số tiền và đồng tiền ngân hàng thực nhận khi hoàn.
- Bảng kê từng khoản phí và bằng chứng.
- Tỷ giá ban đầu, tỷ giá hoàn, ngày và chiều yết giá.
- Số tiền khách hàng được ghi Có và khoản ngân hàng chịu/thu riêng.
- Căn cứ hợp đồng, biểu phí, lựa chọn OUR/SHA/BEN hoặc điều khoản tương ứng.
- Người lập, người kiểm tra, người phê duyệt và thời điểm.
- Mã lệnh gốc, mã hoàn, mã bút toán và mã tra soát.

Các khoản vượt ngưỡng giá trị, chênh lệch không có chứng từ hoặc trường hợp ngân hàng phải bù phí/tỷ giá cần chuyển cấp có thẩm quyền theo ma trận phê duyệt. Không chia nhỏ khoản chênh lệch để né hạn mức phê duyệt.

## 15. Tải cao, độ trễ và chống ghi nhận hoàn trùng

Khi nhiều thông điệp hoàn được gửi đồng thời hoặc đối tác gửi lại thông điệp sau timeout, ngân hàng phải bảo đảm mỗi khoản hoàn chỉ làm tăng số dư nostro và số dư khách hàng một lần. Đồng thời, một giao dịch gốc có thể có nhiều khoản hoàn một phần hợp lệ, nên không được chặn tất cả chỉ vì cùng mã giao dịch gốc.

Các yêu cầu nghiệp vụ:

- Mỗi khoản hoàn có mã hoàn hoặc định danh đối tác đủ để nhận diện riêng.
- Cùng mã hoàn, cùng nội dung được gửi lại chỉ trả trạng thái cũ; không ghi Có nostro, tài khoản chờ hoặc khách hàng lần hai.
- Các mã hoàn khác nhau cùng tham chiếu một lệnh gốc được xét riêng; kiểm tra số tiền cộng dồn và lý do hoàn một phần.
- Số tiền hoàn ròng được tính từ số tiền gộp trừ các khoản phí có chứng từ, không dùng giá trị ước tính.
- Tỷ giá hoàn phải gắn với ngày, thời điểm, chiều yết giá và giao dịch FX thực tế hoặc quy tắc đã thỏa thuận.
- Số dư khách hàng chỉ tăng khi khoản hoàn được xác minh và được phép ghi Có; khoản chưa rõ được theo dõi riêng.
- Đo p95/p99 từ khi nhận thông điệp hoàn đến khi đối chiếu nostro, xác định phí/tỷ giá, phê duyệt và ghi Có khách hàng.
- Nếu trạng thái hoàn chưa rõ, tra cứu mã hoàn và mã giao dịch gốc; không tạo bút toán hoàn mới để thử lại.

Độ trễ xử lý không được làm sai số tiền hoàn. Nếu thông điệp đã nhận nhưng chưa có sao kê nostro, ngân hàng cần giữ trạng thái chờ xác minh. Nếu tiền đã về nhưng thiếu chi tiết phí, có thể ghi nhận vào tài khoản chờ theo chính sách và tiếp tục tra soát trước khi quyết định số tiền khách hàng được nhận.

## 16. Đối soát cuối ngày và đóng tra soát

Đối soát cần thực hiện theo từng đồng tiền và từng tài khoản thanh toán/nostro, đồng thời liên kết về lệnh gốc và mã hoàn.

Các nội dung tối thiểu:

1. Mã lệnh gốc, mã tham chiếu khách hàng và mã tham chiếu mạng.
2. Số tiền gốc, đồng tiền, tỷ giá ban đầu và tổng tiền ghi Nợ tài khoản nguồn.
3. Số tiền đã gửi, số tiền đã quyết toán và trạng thái tại ngân hàng thụ hưởng.
4. Mã hoàn, lý do hoàn, ngày gửi hoàn, ngày nhận thông điệp và ngày giá trị.
5. Số tiền hoàn gộp, phí từng ngân hàng, đồng tiền phí và số tiền hoàn ròng.
6. Tỷ giá hoàn, thời điểm hiệu lực, chiều yết giá và số tiền quy đổi.
7. Số tiền đã ghi Có khách hàng, phí thu riêng và khoản ngân hàng chịu.
8. Các khoản hoàn một phần, các lần hoàn khác nhau và số tiền còn phải tra soát.
9. Bút toán nostro, tài khoản chờ, tiền gửi khách hàng, thu phí, chi phí và chênh lệch tỷ giá.
10. Các giao dịch chưa rõ kết quả, người phụ trách, thời hạn và bằng chứng còn thiếu.

Một tra soát chỉ được đóng khi số tiền gốc, số tiền hoàn thực nhận, phí, tỷ giá, số tiền khách hàng được ghi Có và các bút toán đã khớp với chứng từ. Nếu một phần chênh lệch vẫn chưa có bằng chứng, phần đó phải tiếp tục được theo dõi; không đóng toàn bộ hồ sơ bằng cách gắn nhãn “phí ngân hàng”.

## 17. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| RET-01 | Lệnh gốc 1.000 USD được hoàn đủ 1.000 USD cùng đồng tiền | Ghi nhận tiền hoàn và ghi Có khách hàng theo điều khoản; không phát sinh chênh lệch không giải thích. |
| RET-02 | Lệnh gốc 1.000 USD, ngân hàng nhận lại 970 USD và có chứng từ phí trung gian 30 USD | Phân loại đúng phí, xác định bên chịu và số tiền khách hàng được hoàn; không tự coi là hoàn thiếu. |
| RET-03 | Lệnh gốc 1.000 USD, nhận 970 USD nhưng không có chứng từ giải thích 30 USD | Mở tra soát; giữ phần chênh lệch chưa rõ; không tự ghi nhận là phí. |
| RET-04 | Phí chuyển tiền ban đầu không hoàn lại nhưng tiền gốc được trả đủ | Hoàn tiền gốc theo điều khoản; thể hiện riêng phí ban đầu không được hoàn. |
| RET-05 | Phí hoàn đã bị khấu trừ vào số tiền nhận | Ghi nhận số tiền hoàn ròng; không thu lại cùng khoản phí lần thứ hai. |
| RET-06 | Ngân hàng nhận lại đủ tiền gốc và thu phí hoàn riêng từ khách hàng | Ghi Có tiền hoàn và ghi Nợ phí riêng theo điều khoản; chứng từ thể hiện hai dòng. |
| RET-07 | Giao dịch có lựa chọn OUR và ngân hàng trung gian vẫn khấu trừ phí | Kiểm tra phạm vi cam kết OUR, bằng chứng phí và trách nhiệm bù/thu hồi; không mặc định khách hàng phải chịu. |
| RET-08 | Giao dịch có lựa chọn SHA hoặc BEN | Phân bổ phí theo điều khoản; giải thích khoản bị khấu trừ tại ngân hàng nhận/trung gian. |
| RET-09 | Lệnh gốc 1.000 USD đổi thành 920 EUR; hoàn 880 EUR ở tỷ giá 1 USD = 0,90 EUR | Tính ra 977,78 USD trước các khoản khác; lưu phí 40 EUR và tác động tỷ giá riêng. |
| RET-10 | Tỷ giá hoàn được cung cấp nhưng không nêu chiều yết giá | Không tính hoàn cuối cùng cho đến khi xác minh chiều yết giá và chứng từ tỷ giá. |
| RET-11 | Tiền hoàn bằng đồng tiền khác đồng tiền tài khoản nguồn | Ghi nhận tiền thực nhận theo đồng tiền hoàn; quy đổi theo thỏa thuận và lưu giao dịch FX riêng. |
| RET-12 | Lệnh gốc và tiền hoàn cùng đồng tiền nhưng số tiền thấp hơn | Xác minh phí, hoàn một phần hoặc khoản khấu trừ hợp lệ; không quy kết chênh lệch tỷ giá. |
| RET-13 | Lệnh được hoàn một phần 600 USD, phần còn lại chưa về | Ghi nhận 600 USD; theo dõi số tiền còn lại theo mã lệnh gốc và trạng thái riêng. |
| RET-14 | Hai khoản hoàn riêng 600 USD và 370 USD cùng tham chiếu lệnh gốc 1.000 USD | Xét từng mã hoàn; cộng dồn 970 USD và đối chiếu khoản phí/thiếu còn lại. |
| RET-15 | Cùng một mã hoàn được đối tác gửi lại sau timeout | Trả trạng thái khoản hoàn gốc; không ghi tăng nostro, tài khoản chờ hoặc khách hàng lần hai. |
| RET-16 | Hai mã hoàn khác nhau cùng số tiền và cùng mã lệnh gốc | Kiểm tra mã hoàn, sao kê nostro và xác nhận đối tác; không tự động gộp hoặc bỏ một khoản. |
| RET-17 | Tiền hoàn về nostro nhưng chưa xác định được giao dịch gốc | Ghi nhận vào tài khoản chờ phù hợp; tra cứu theo mã tham chiếu và không ghi Có nhầm khách hàng. |
| RET-18 | Đã gửi yêu cầu recall nhưng chưa nhận tiền hoàn | Giữ trạng thái yêu cầu thu hồi; không ghi Có khách hàng hoặc đảo bút toán gốc chỉ từ yêu cầu recall. |
| RET-19 | Lệnh gốc đã ghi Nợ và quyết toán, sau đó nhận hoàn ròng | Giữ nguyên bút toán gốc; ghi bút toán nhận hoàn và ghi Có khách hàng riêng có tham chiếu. |
| RET-20 | Ngân hàng chịu phần phí để hoàn đủ số tiền gốc cho khách hàng | Ghi nhận phần ngân hàng bù bằng tài khoản chi phí/khoản phải thu phù hợp; số tiền khách hàng được ghi Có đúng cam kết. |
| RET-21 | Phí đã bị trừ khỏi tiền hoàn nhưng hệ thống tiếp tục tạo thêm bút toán thu phí | Phát hiện nguy cơ thu trùng; chỉ một khoản phí được ghi nhận theo chứng từ và điều khoản. |
| RET-22 | Tài khoản nguồn đã đóng khi tiền hoàn về | Theo dõi khoản hoàn ở tài khoản chờ và xác minh tài khoản nhận hợp lệ; không tự chuyển sang tài khoản khác. |
| RET-23 | Ngày giá trị hoàn khác ngày hạch toán nhận tiền | Lưu riêng hai ngày; áp dụng ngày giá trị cho tính lãi/báo cáo khi có căn cứ. |
| RET-24 | Đối soát phát hiện số tiền hoàn trên thông điệp khác sao kê nostro | Lập ngoại lệ theo mã hoàn, đồng tiền, phí và ngày giá trị; không tự điều chỉnh số tiền. |
| RET-25 | Nhiều thông điệp hoàn đến đồng thời cho một lệnh gốc | Chống ghi nhận trùng theo mã hoàn; cho phép các khoản hoàn một phần có mã riêng và không vượt nghĩa vụ còn lại. |
| RET-26 | Đóng tra soát khi còn chênh lệch chưa có chứng từ phí/tỷ giá | Không đóng; tiếp tục theo dõi phần chênh lệch, người phụ trách và thời hạn xử lý. |

Xử lý số tiền hoàn khác số tiền gốc đạt yêu cầu khi mọi khoản tiền được so sánh trên cùng đồng tiền và cơ sở, phí được chứng minh và phân bổ đúng bên chịu, tỷ giá có ngày và chiều yết giá rõ ràng, số tiền khách hàng được ghi Có tuân theo thỏa thuận, các khoản hoàn một phần được cộng dồn đúng, và mọi giao dịch chưa rõ kết quả được tra soát đến khi có bằng chứng cuối cùng.
