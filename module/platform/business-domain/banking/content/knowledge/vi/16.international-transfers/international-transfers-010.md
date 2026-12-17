# Thực hành đối chiếu lệnh gốc, phí trung gian và tiền người hưởng nhận

## 1. Mục tiêu đối chiếu chuyển tiền quốc tế

Trong chuyển tiền quốc tế, số tiền khách hàng yêu cầu chuyển, số tiền ngân hàng gửi qua mạng thanh toán và số tiền người hưởng thực nhận có thể khác nhau. Chênh lệch có thể đến từ phí ngân hàng gửi, phí ngân hàng trung gian, phí ngân hàng nhận, cách phân bổ phí, tỷ giá quy đổi và quy tắc thanh toán của từng tuyến.

Khi giải thích một khoản chuyển tiền, ngân hàng cần nối được bốn lớp:

1. **Lệnh gốc:** chỉ thị ban đầu của khách hàng, gồm số tiền, loại tiền, người hưởng, ngân hàng nhận, mục đích, ngày giá trị và lựa chọn bên chịu phí.
2. **Số tiền ngân hàng gửi:** số tiền và loại tiền thực tế được phát hành qua hệ thống thanh toán, sau khi áp dụng các quy tắc phí và quy đổi.
3. **Các khoản phí trên đường đi:** phí ngân hàng gửi, ngân hàng trung gian, ngân hàng nhận và các khoản thuế/chi phí khác.
4. **Tiền người hưởng nhận:** số tiền ròng được ghi có vào tài khoản người hưởng sau các khoản khấu trừ và quy đổi tại ngân hàng nhận.

Không thể kết luận ngân hàng gửi thiếu tiền chỉ vì người hưởng nhận ít hơn số tiền trên lệnh gốc. Cũng không thể kết luận mọi chênh lệch đều do phí trung gian; cần có dữ liệu thanh toán, bảng phí, tỷ giá và chứng từ ghi có của ngân hàng nhận.

Các số liệu, mã lệnh, tên khách hàng, tỷ giá và mức phí trong bài là ví dụ học tập. Mức phí và cách xử lý thực tế phải theo hợp đồng, biểu phí, lựa chọn OUR/SHA/BEN, tuyến thanh toán và thỏa thuận giữa các ngân hàng.

## 2. Các số tiền cần phân biệt

### 2.1. Số tiền trên lệnh gốc

Lệnh gốc là chỉ thị đã được khách hàng tạo và xác nhận. Các trường quan trọng gồm:

- Tài khoản nguồn và chủ tài khoản.
- Số tiền và loại tiền khách hàng yêu cầu chuyển.
- Tên, số tài khoản/IBAN và địa chỉ người hưởng nếu cần.
- Ngân hàng nhận, mã định tuyến và thông tin ngân hàng trung gian nếu được chỉ định.
- Nội dung thanh toán, hóa đơn hoặc mục đích chuyển tiền.
- Ngày giao dịch và ngày giá trị.
- Bên chịu phí: OUR, SHA hoặc BEN, nếu tuyến và sản phẩm hỗ trợ.
- Tài khoản thu phí, biểu phí và phương thức quy đổi ngoại tệ.
- Mã tham chiếu nội bộ và mã theo dõi thanh toán.

Số tiền lệnh gốc là căn cứ để đối chiếu chỉ thị của khách hàng. Tuy nhiên, phải xem trường số tiền có ý nghĩa là số tiền người hưởng cần nhận hay tổng số tiền trước khi trừ phí. Hai cách thiết kế sản phẩm có thể khác nhau; biểu mẫu và xác nhận giao dịch phải nói rõ.

### 2.2. Số tiền bị ghi Nợ tài khoản nguồn

Tổng tiền bị ghi Nợ có thể gồm:

- Giá trị quy đổi của số tiền chuyển.
- Phí ngân hàng gửi.
- Thuế trên phí hoặc thuế giao dịch nếu áp dụng.
- Phí trung gian/ngân hàng nhận được thu trước theo lựa chọn OUR.
- Chênh lệch tỷ giá hoặc khoản phí quy đổi theo hợp đồng.

Không phải khoản nào cũng được thu cùng lúc. Có ngân hàng thu phí gửi ngay khi tiếp nhận, có ngân hàng thu khi phát hành, có khoản phí trung gian chỉ xác định được sau khi ngân hàng đại lý quyết toán. Sao kê phải thể hiện rõ khoản nào đã thu, khoản nào đang giữ và khoản nào sẽ được điều chỉnh sau.

### 2.3. Số tiền gửi qua hệ thống thanh toán

Đây là số tiền được ngân hàng phát hành trong thông điệp thanh toán hoặc chuyển qua tuyến quyết toán. Số tiền này có thể:

- Bằng số tiền lệnh gốc nếu phí được thu riêng.
- Thấp hơn số tiền lệnh gốc nếu phí được khấu trừ từ khoản chuyển.
- Được quy đổi sang loại tiền khác theo chỉ thị và tỷ giá đã xác nhận.
- Bị ngân hàng trung gian khấu trừ trước khi chuyển tiếp nếu lựa chọn phí và quy tắc tuyến cho phép.

Không dùng số tiền trên lệnh gốc thay cho số tiền thực tế phát hành. Cần đối chiếu bản ghi lệnh, thông điệp gửi đi và kết quả thanh toán.

### 2.4. Số tiền người hưởng thực nhận

Số tiền người hưởng nhận là khoản ghi Có thực tế tại ngân hàng thụ hưởng. Nó có thể thấp hơn số tiền ngân hàng gửi do:

- Phí ngân hàng trung gian.
- Phí ngân hàng nhận.
- Phí xử lý hoặc phí ghi Có theo biểu phí của ngân hàng nhận.
- Quy đổi tiền tệ tại ngân hàng nhận.
- Chênh lệch tỷ giá hoặc phí chuyển đổi.
- Khấu trừ hợp lệ khác theo quy định của nước nhận hoặc thỏa thuận.

Nếu người hưởng nhận bằng loại tiền khác với loại tiền ngân hàng gửi, cần tách số tiền nguyên tệ được gửi, tỷ giá ngân hàng nhận áp dụng và số tiền ghi Có cuối cùng. Không so sánh trực tiếp hai con số khác loại tiền mà không quy đổi theo tỷ giá và thời điểm tương ứng.

### 2.5. Bảng thuật ngữ đối chiếu

| Thuật ngữ | Ý nghĩa nghiệp vụ |
|---|---|
| Original instruction amount | Số tiền trên lệnh gốc của khách hàng |
| Source account debit | Tổng tiền bị ghi Nợ tài khoản nguồn |
| Transfer principal | Phần tiền chuyển cho người hưởng trước các khoản phí bị trừ trên tuyến |
| Originating bank charge | Phí ngân hàng gửi |
| Intermediary/correspondent charge | Phí ngân hàng trung gian/ngân hàng đại lý |
| Beneficiary bank charge | Phí ngân hàng nhận |
| Net beneficiary amount | Số tiền ròng người hưởng được ghi Có |
| Charge bearer | Bên chịu phí theo lựa chọn OUR/SHA/BEN |
| Value date | Ngày giá trị dùng cho thanh toán/tính lãi theo quy tắc liên quan |
| UETR/reference | Mã tham chiếu hoặc mã theo dõi dùng để tra cứu, tùy tuyến và hệ thống |

## 3. Phân biệt OUR, SHA và BEN

Lựa chọn bên chịu phí quyết định phí được thu riêng từ người gửi hay khấu trừ vào số tiền chuyển. Tên gọi và khả năng hỗ trợ phụ thuộc kênh, loại tiền, quốc gia và ngân hàng tham gia.

### 3.1. OUR — người gửi chịu phí

Theo lựa chọn OUR, người gửi chịu các khoản phí theo phạm vi dịch vụ và thỏa thuận của tuyến. Ngân hàng gửi có thể thu trước phí của mình và khoản phí dự kiến của ngân hàng trung gian/ngân hàng nhận, hoặc thu bổ sung khi có số liệu thực tế.

Mục tiêu của OUR là để người hưởng nhận đủ số tiền chuyển được chỉ định, trong phạm vi ngân hàng có thể kiểm soát và theo quy tắc của tuyến. Không nên cam kết tuyệt đối người hưởng luôn nhận đủ trong mọi trường hợp, vì ngân hàng nhận hoặc cơ quan tại nước nhận có thể áp dụng khoản thu riêng ngoài phạm vi ngân hàng gửi đã kiểm soát.

Ngân hàng phải quy định:

- Phí nào đã bao gồm trong báo giá OUR.
- Phí nào được thu trước và phí nào thu bổ sung sau.
- Cách xử lý nếu phí thực tế cao hơn hoặc thấp hơn dự kiến.
- Có hoàn phần phí thu thừa hay không và thời hạn hoàn.
- Khách hàng được thông báo thế nào nếu không thể bảo đảm đủ số tiền người hưởng nhận.

### 3.2. SHA — chia sẻ phí

Theo lựa chọn SHA, người gửi chịu phí của ngân hàng gửi; các khoản phí của ngân hàng trung gian và ngân hàng nhận thường được khấu trừ từ số tiền chuyển hoặc thu theo quy tắc của các ngân hàng liên quan.

Vì vậy, người hưởng có thể nhận ít hơn số tiền trên lệnh gốc. Ngân hàng gửi cần giải thích rằng phần chênh lệch có thể phát sinh ở các ngân hàng trong tuyến và không nhất thiết là lỗi ghi Nợ của ngân hàng gửi.

### 3.3. BEN — người hưởng chịu phí

Theo lựa chọn BEN, các khoản phí theo phạm vi áp dụng được khấu trừ từ số tiền chuyển; người hưởng chịu phí bằng cách nhận số tiền ròng thấp hơn. Tùy cách thiết kế sản phẩm, phí ngân hàng gửi cũng có thể được trừ vào số tiền lệnh trước khi phát hành.

Ngân hàng phải nói rõ số tiền khách hàng nhập là số tiền trước phí hay số tiền người hưởng cần nhận. Nếu khách hàng yêu cầu người hưởng nhận đủ 1.000 USD nhưng chọn BEN, hai yêu cầu có thể mâu thuẫn; cần xác nhận lại lựa chọn phí hoặc số tiền gốc trước khi chấp nhận.

### 3.4. Bảng so sánh

| Nội dung | OUR | SHA | BEN |
|---|---|---|---|
| Phí ngân hàng gửi | Người gửi chịu | Người gửi chịu | Người hưởng chịu theo phạm vi áp dụng |
| Phí trung gian | Người gửi chịu theo thỏa thuận tuyến | Thường khấu trừ từ khoản chuyển | Khấu trừ từ khoản chuyển |
| Phí ngân hàng nhận | Người gửi chịu theo thỏa thuận tuyến | Thường do người hưởng chịu | Người hưởng chịu |
| Tiền người hưởng nhận | Hướng tới đủ số tiền chỉ định, tùy phạm vi kiểm soát | Có thể thấp hơn do phí tuyến/nhận | Thấp hơn do các khoản phí bị khấu trừ |
| Số tiền ghi Nợ người gửi | Có thể gồm gốc và phí thu riêng/thu trước | Gốc và phí ngân hàng gửi | Thường là khoản chuyển trước phí; phí được khấu trừ khỏi khoản chuyển theo cách sản phẩm quy định |
| Rủi ro cần giải thích | Phí thực tế khác dự kiến hoặc khoản thu ngoài phạm vi | Không biết chính xác phí cuối cùng tại lúc tạo lệnh | Người hưởng nhận thấp hơn số tiền gốc |

Không suy luận cách thu phí chỉ từ ba chữ OUR/SHA/BEN. Phải đối chiếu lựa chọn trong lệnh gốc, biểu phí, thông điệp gửi và bảng quyết toán phí thực tế.

## 4. Hồ sơ và chứng từ cần dùng để đối chiếu

### 4.1. Hồ sơ khách hàng và hồ sơ mục đích

Hồ sơ khách hàng giúp xác định ai ra lệnh và giao dịch có phù hợp với hoạt động đã biết hay không:

- CIF, chủ tài khoản, trạng thái hồ sơ và loại khách hàng.
- Tài khoản nguồn, loại tiền và quyền ghi Nợ.
- Người khởi tạo, người phê duyệt và ma trận chữ ký.
- Mục đích chuyển tiền, hợp đồng, hóa đơn hoặc chứng từ hỗ trợ.
- Người hưởng và quan hệ với khách hàng.
- Hạn mức theo lệnh, ngày, kênh và loại tiền.
- Yêu cầu tuân thủ, ngoại hối hoặc chứng từ theo tuyến.

Việc giao dịch phù hợp với hồ sơ không thay thế bằng chứng thanh toán. Ngược lại, chênh lệch phí không tự chứng minh khách hàng khai sai mục đích.

### 4.2. Lệnh gốc và phiên bản lệnh

Lệnh gốc cần lưu:

- Mã tham chiếu nội bộ.
- Ngày giờ tạo và ngày giờ xác nhận.
- Tài khoản nguồn và người hưởng.
- Số tiền, loại tiền và loại tiền người hưởng nhận.
- Bên chịu phí.
- Tỷ giá báo và tỷ giá đã chốt.
- Ngày giá trị.
- Nội dung thanh toán.
- Người khởi tạo, người phê duyệt và kết quả xác thực.
- Phiên bản trước/sau nếu có sửa lệnh.

Nếu số tiền hoặc người hưởng thay đổi sau phê duyệt, phải xác định có cần xác thực/phê duyệt lại hay không. Không dùng phê duyệt cho lệnh cũ để phát hành một lệnh có giá trị khác.

### 4.3. Chứng từ ngân hàng gửi và ngân hàng trung gian

Tùy tuyến, chứng từ có thể gồm:

- Bản ghi thông điệp thanh toán phát hành.
- Mã tham chiếu ngân hàng gửi và mã tham chiếu bên ngoài.
- Mã theo dõi như UETR đối với giao dịch SWIFT có sử dụng.
- Thông tin ngân hàng trung gian và ngân hàng thụ hưởng.
- Số tiền/loại tiền được phát hành.
- Lựa chọn OUR/SHA/BEN.
- Ngày gửi, ngày giá trị và trạng thái tiếp nhận.
- Thông báo phí hoặc khoản khấu trừ từ ngân hàng đại lý.
- Điện điều chỉnh, hoàn trả hoặc yêu cầu tra soát nếu có.

Không phải mọi tuyến đều có đủ mọi mã hoặc thông điệp. Cần dùng mã thực tế mà kênh cung cấp; không tự tạo UETR hoặc mã ngân hàng nhận để lấp chỗ trống.

### 4.4. Chứng từ phía người hưởng

Để xác định số tiền thực nhận, có thể cần:

- Sao kê tài khoản người hưởng.
- Giấy báo Có hoặc xác nhận ghi Có của ngân hàng nhận.
- Ngày ghi Có và loại tiền ghi Có.
- Số tiền trước/sau quy đổi.
- Phí ngân hàng nhận được thu riêng hoặc khấu trừ.
- Tỷ giá ngân hàng nhận sử dụng.
- Nội dung tham chiếu của giao dịch.

Ngân hàng gửi không phải lúc nào cũng được phép truy cập trực tiếp sao kê người hưởng. Khi thiếu chứng từ phía người hưởng, kết luận cần nêu rõ dữ liệu hiện có chỉ xác nhận số tiền đã gửi hoặc số tiền ngân hàng nhận báo lại, chưa xác nhận số tiền cuối cùng được ghi Có.

## 5. Bài thực hành: chuyển 1.000 USD từ tài khoản VND

### 5.1. Dữ kiện minh họa

Công ty Sao Mai yêu cầu chuyển tiền cho nhà cung cấp ở nước ngoài:

| Thuộc tính | Giá trị |
|---|---|
| Tài khoản nguồn | Tài khoản thanh toán VND của Công ty Sao Mai |
| Số tiền trên lệnh gốc | 1.000 USD |
| Loại tiền người hưởng nhận | USD |
| Tỷ giá bán USD minh họa | 25.000 VND/USD |
| Giá trị quy đổi tiền chuyển | 25.000.000 VND |
| Phí ngân hàng gửi | 10 USD tương đương 250.000 VND |
| Phí ngân hàng trung gian | 15 USD |
| Phí ngân hàng nhận | 5 USD |
| Tổng phí theo tuyến | 30 USD |
| Giả định | Không có thuế khác, không có quy đổi tại ngân hàng nhận và phí trung gian/nhận đúng như số liệu |

Tổng phí tuyến 30 USD gồm 10 USD phí ngân hàng gửi, 15 USD phí ngân hàng trung gian và 5 USD phí ngân hàng nhận. Với ví dụ này, phí ngân hàng gửi được quy đổi và thu riêng nếu người gửi chịu; các khoản phí trung gian/nhận được xử lý theo lựa chọn OUR/SHA/BEN.

### 5.2. Trường hợp OUR

Người gửi chịu toàn bộ 30 USD phí theo giả định. Ngân hàng thu:

~~~text
Tiền chuyển:             1.000 USD x 25.000 = 25.000.000 VND
Phí ngân hàng gửi:          10 USD x 25.000 =    250.000 VND
Phí trung gian và nhận:     20 USD x 25.000 =    500.000 VND
Tổng ghi Nợ:                                      25.750.000 VND
~~~

Ngân hàng phát hành 1.000 USD cho người hưởng theo lệnh. Các khoản phí trung gian và ngân hàng nhận được thanh toán/đối ứng theo thỏa thuận tuyến. Người hưởng dự kiến nhận 1.000 USD nếu các khoản phí đã được bao phủ và không có khoản thu ngoài phạm vi OUR.

Nếu phí trung gian thực tế là 18 USD thay vì 15 USD, ngân hàng phải xử lý chênh lệch 3 USD theo điều khoản: thu bổ sung, tự chịu hoặc điều chỉnh theo cơ chế đã công bố. Không được tự ý ghi Nợ thêm mà không có căn cứ thu phí.

### 5.3. Trường hợp SHA

Người gửi chịu phí ngân hàng gửi 10 USD; phí trung gian và ngân hàng nhận bị khấu trừ trên tuyến theo giả định:

~~~text
Tiền chuyển:             1.000 USD x 25.000 = 25.000.000 VND
Phí ngân hàng gửi:          10 USD x 25.000 =    250.000 VND
Tổng ghi Nợ người gửi:                          25.250.000 VND

Người hưởng nhận:
1.000 USD - 15 USD - 5 USD = 980 USD
~~~

Trong trường hợp này, ngân hàng gửi đã phát hành đủ 1.000 USD theo lệnh. Người hưởng chỉ nhận 980 USD do phí trung gian và phí ngân hàng nhận bị khấu trừ. Muốn kết luận chính xác, phải có dữ liệu khoản khấu trừ thực tế; 980 USD ở đây là kết quả theo giả định.

### 5.4. Trường hợp BEN

Người hưởng chịu cả phí ngân hàng gửi, trung gian và ngân hàng nhận. Giả định tổng 30 USD được khấu trừ từ khoản chuyển 1.000 USD:

~~~text
Số tiền lệnh trước phí:             1.000 USD
Phí ngân hàng gửi:                    10 USD
Số tiền còn lại chuyển tiếp:          990 USD
Phí ngân hàng trung gian:              15 USD
Số tiền đến ngân hàng nhận:            975 USD
Phí ngân hàng nhận:                     5 USD
Tiền người hưởng thực nhận:            970 USD
~~~

Theo giả định sản phẩm, người gửi bị ghi Nợ giá trị quy đổi của 1.000 USD, tức 25.000.000 VND; phí được khấu trừ khỏi số tiền chuyển nên người hưởng nhận 970 USD. Nếu biểu mẫu của ngân hàng định nghĩa số tiền nhập là số tiền người hưởng phải nhận ròng, phải tính ngược tổng số tiền cần chuyển và xác nhận lại với khách hàng; không áp dụng phép tính trên một cách máy móc.

### 5.5. So sánh ba kết quả

| Chỉ tiêu | OUR | SHA | BEN |
|---|---:|---:|---:|
| Số tiền lệnh gốc | 1.000 USD | 1.000 USD | 1.000 USD |
| Phí ngân hàng gửi | Người gửi trả 10 USD | Người gửi trả 10 USD | Khấu trừ 10 USD |
| Phí trung gian | Người gửi trả 15 USD | Khấu trừ 15 USD | Khấu trừ 15 USD |
| Phí ngân hàng nhận | Người gửi trả 5 USD | Khấu trừ 5 USD | Khấu trừ 5 USD |
| Tổng ghi Nợ người gửi | 25.750.000 VND | 25.250.000 VND | 25.000.000 VND |
| Người hưởng nhận | 1.000 USD | 980 USD | 970 USD |

Các con số trên chỉ đúng theo giả định phí đã nêu. Thực tế có thể khác nếu ngân hàng nhận thu phí riêng sau khi ghi Có, tỷ giá khác, phí phát sinh thêm hoặc tuyến thanh toán không hỗ trợ cách phân bổ phí đã chọn.

## 6. Đối chiếu lệnh gốc với thông điệp thanh toán

### 6.1. Các trường phải khớp

Khi kiểm tra một khoản chuyển quốc tế, cần so sánh lệnh gốc với dữ liệu phát hành:

| Trường | Lệnh gốc | Dữ liệu phát hành cần kiểm tra |
|---|---|---|
| Người gửi | Chủ tài khoản và tên khách hàng | Ordering customer/nguồn thanh toán |
| Người hưởng | Tên và tài khoản/IBAN | Beneficiary name/account |
| Ngân hàng nhận | Ngân hàng và mã định tuyến | Bank identifier/routing |
| Số tiền | Số tiền và loại tiền khách hàng yêu cầu | Số tiền/loại tiền phát hành |
| Bên chịu phí | OUR/SHA/BEN | Chỉ dẫn charge bearer trên thông điệp nếu có |
| Ngày giá trị | Ngày khách hàng yêu cầu | Value date/settlement date |
| Mục đích | Hóa đơn, hợp đồng, nội dung | Remittance information/payment details |
| Tham chiếu | Mã lệnh nội bộ | Mã tham chiếu bên ngoài và mã theo dõi |

Nếu số tiền hoặc người hưởng trên thông điệp khác lệnh gốc, phải xác định có sửa lệnh hợp lệ hay sai sót phát hành. Không giải thích chênh lệch bằng phí nếu thực tế trường số tiền gốc đã bị thay đổi.

### 6.2. Kiểm tra phiên bản lệnh

Một lệnh có thể được sửa trước khi phát hành, ví dụ thay đổi tài khoản người hưởng hoặc số tiền. Khi đó cần lưu:

- Nội dung lệnh ban đầu.
- Nội dung sau sửa.
- Người yêu cầu sửa và thời điểm.
- Người phê duyệt lại nếu thay đổi trọng yếu.
- Tỷ giá và biểu phí áp dụng cho phiên bản cuối.
- Mã thông điệp phát hành tương ứng.

Không đối chiếu sao kê với bản nháp cũ nếu lệnh đã được sửa hợp lệ trước khi gửi. Cũng không chấp nhận bản sửa sau khi phát hành như thể đó là nội dung gốc.

### 6.3. Kiểm tra người chịu phí

Đối chiếu lựa chọn OUR/SHA/BEN với:

- Chỉ thị khách hàng đã xác nhận.
- Thông điệp thanh toán.
- Khoản phí đã thu ở ngân hàng gửi.
- Thông báo phí từ ngân hàng trung gian.
- Sao kê hoặc giấy báo Có của người hưởng.

Nếu lệnh gốc là OUR nhưng thông điệp được phát hành theo SHA, đây là sai lệch cần điều tra; không thể giải thích rằng người hưởng nhận thiếu là điều bình thường của SHA khi khách hàng đã chọn OUR.

## 7. Đối chiếu phí trung gian

### 7.1. Phí trung gian là gì?

Ngân hàng gửi và ngân hàng nhận có thể không có quan hệ thanh toán trực tiếp cho một loại tiền hoặc tuyến cụ thể. Giao dịch đi qua một hoặc nhiều ngân hàng trung gian/ngân hàng đại lý. Các ngân hàng này có thể thu phí xử lý, phí chuyển tiếp hoặc khoản phí theo thỏa thuận đại lý.

Phí trung gian có thể:

- Được thu riêng ngoài số tiền chuyển.
- Bị khấu trừ từ số tiền đang chuyển.
- Được thông báo sau khi giao dịch đã đi qua tuyến.
- Khác với mức phí ước tính ban đầu.
- Phát sinh nhiều lần nếu có nhiều ngân hàng trung gian.

Ngân hàng gửi cần phân biệt phí đã báo cho khách hàng, phí đã thu, phí ngân hàng đại lý thực tế khấu trừ và phần chênh lệch cần xử lý.

### 7.2. Chứng cứ xác định phí trung gian

Có thể sử dụng:

- Thông báo phí hoặc debit advice từ ngân hàng đại lý.
- Sao kê tài khoản Nostro của ngân hàng gửi.
- Dữ liệu tracking của giao dịch.
- Thông điệp điều chỉnh hoặc yêu cầu tra soát.
- Báo Có của ngân hàng nhận nếu có chi tiết khoản khấu trừ.
- Biểu phí hoặc thỏa thuận đại lý áp dụng cho tuyến.

Không lấy chênh lệch giữa số tiền lệnh và tiền người hưởng nhận rồi tự gán toàn bộ cho phí trung gian. Chênh lệch có thể gồm phí ngân hàng nhận, quy đổi tiền tệ, phí thuế hoặc lỗi thông tin.

### 7.3. Một hay nhiều ngân hàng trung gian

Một tuyến có thể có nhiều ngân hàng trung gian. Khi đó, tổng phí trung gian là tổng các khoản thực tế được xác nhận trên tuyến, nhưng cần tránh:

- Cộng cùng một debit advice hai lần.
- Coi phí ngân hàng nhận là phí trung gian.
- Cộng khoản phí đã thu trước vào phí thực tế lần nữa.
- Coi một khoản điều chỉnh/hoàn phí là một khoản phí mới.

Mỗi khoản phí nên được liên kết với mã lệnh, ngân hàng thu, loại phí, loại tiền, số tiền, ngày hạch toán và chứng từ nguồn.

### 7.4. Phí ước tính và phí thực tế

Nếu ngân hàng báo trước phí trung gian 15 USD nhưng thực tế nhận debit advice 18 USD:

~~~text
Phí ước tính: 15 USD
Phí thực tế:  18 USD
Chênh lệch:    3 USD
~~~

Xử lý chênh lệch phụ thuộc lựa chọn phí:

- OUR: xem điều khoản về thu bổ sung, ngân hàng tự chịu hoặc điều chỉnh cho khách hàng.
- SHA: người hưởng có thể nhận thấp hơn dự kiến nếu phí thực tế bị khấu trừ từ tiền chuyển; cần giải thích bằng chứng.
- BEN: phần phí tăng có thể làm số tiền người hưởng nhận thấp hơn nữa.

Không tự động ghi Nợ thêm 3 USD tương đương vào tài khoản khách hàng nếu chưa có thỏa thuận thu bổ sung và quyền thu hợp lệ.

## 8. Đối chiếu tiền người hưởng nhận

### 8.1. Từ số tiền phát hành đến số tiền ròng

Một cách đối chiếu tổng quát:

~~~text
Tiền người hưởng nhận
= Số tiền ngân hàng nhận chuyển tiếp
  - phí trung gian còn bị khấu trừ
  - phí ngân hàng nhận bị khấu trừ
  - khoản khấu trừ hợp lệ khác
  +/- điều chỉnh do quy đổi tiền tệ
~~~

Phải xác định khoản phí nào đã được thu riêng và khoản nào đã bị trừ vào tiền chuyển. Không trừ lại phí đã được thanh toán riêng theo OUR.

### 8.2. Phí ngân hàng nhận thu riêng hay khấu trừ

Ngân hàng nhận có thể:

- Khấu trừ phí ngay trước khi ghi Có số tiền ròng.
- Ghi Có đủ số tiền nhận rồi thu phí riêng từ tài khoản người hưởng.
- Thu phí theo biểu phí tài khoản vào thời điểm khác.

Ba cách này tạo ra số tiền ghi Có và số dư cuối của người hưởng khác nhau. Khi khách hàng gửi khiếu nại, phải xác định họ đang hỏi “số tiền được ghi Có từ lệnh chuyển” hay “số dư tài khoản sau khi ngân hàng nhận thu phí”.

### 8.3. Quy đổi tại ngân hàng nhận

Nếu ngân hàng gửi phát hành USD nhưng tài khoản người hưởng là EUR, ngân hàng nhận có thể quy đổi USD sang EUR theo tỷ giá của mình. Khi đó:

- Số tiền USD phát hành vẫn có thể đúng lệnh.
- Số tiền EUR ghi Có phụ thuộc tỷ giá và phí tại ngân hàng nhận.
- Ngân hàng gửi không nên dùng tỷ giá bán USD/VND của mình để giải thích số tiền EUR cuối cùng.
- Cần sao kê hoặc giấy báo Có phía người hưởng để xác nhận tỷ giá và khoản khấu trừ.

Ví dụ, ngân hàng nhận nhận 1.000 USD và quy đổi theo tỷ giá 0,92 EUR/USD, trước phí. Số tiền quy đổi là 920 EUR. Nếu ngân hàng nhận thu phí 5 EUR riêng, số dư người hưởng có thể tăng ròng 915 EUR; nếu phí bị khấu trừ trước ghi Có, giấy báo Có có thể chỉ thể hiện 915 EUR.

## 9. Bút toán và biến động số dư

### 9.1. Ghi Nợ tài khoản nguồn

Giả sử khách hàng chuyển 1.000 USD từ tài khoản VND theo tỷ giá 25.000 VND/USD. Giá trị gốc quy đổi là 25.000.000 VND.

Bút toán khái quát khi ngân hàng ghi Nợ tiền gửi khách hàng và ghi nhận nghĩa vụ chuyển tiền:

~~~text
Nợ  Tiền gửi khách hàng - tài khoản nguồn VND       25.000.000
Có  Tài khoản chuyển tiền quốc tế chờ xử lý/
    nghĩa vụ thanh toán ngoại tệ                     25.000.000
~~~

Phần Có có thể được ghi nhận theo giá trị VND quy đổi hoặc qua tài khoản ngoại tệ và tài khoản đối ứng FX tùy mô hình kế toán. Bút toán trên chỉ mô tả bản chất ghi giảm tiền gửi và hình thành nghĩa vụ chuyển tiền.

### 9.2. Thu phí ngân hàng gửi

Nếu phí ngân hàng gửi là 250.000 VND và thu riêng:

~~~text
Nợ  Tiền gửi khách hàng                               250.000
Có  Thu nhập phí dịch vụ                              250.000
~~~

Nếu có thuế, cần tách tài khoản thuế phải nộp theo quy định. Nếu phí được thu từ tài khoản khác hoặc do bên thứ ba chịu, phải ghi Nợ đúng tài khoản và liên kết với lệnh gốc.

### 9.3. Thanh toán ngoại tệ qua tài khoản Nostro

Khi ngân hàng phát hành USD và thanh toán qua tài khoản đại lý, bút toán khái quát có thể là:

~~~text
Nợ  Nghĩa vụ chuyển tiền quốc tế/clearing phải trả USD
Có  Tiền gửi tại ngân hàng đại lý (Nostro) USD
~~~

Số tiền và tài khoản đối ứng phụ thuộc cách ngân hàng quản lý ngoại tệ, tuyến và thời điểm quyết toán. Dòng sao kê khách hàng không nhất thiết thể hiện toàn bộ bút toán Nostro.

### 9.4. Phí ngân hàng trung gian

Nếu ngân hàng trung gian khấu trừ phí từ tài khoản Nostro, ngân hàng cần xác định khoản phí thuộc trách nhiệm của ai theo lựa chọn OUR/SHA/BEN và hạch toán vào khoản phải thu, chi phí hoặc khoản thu hộ tương ứng theo mô hình kế toán.

Không ghi giảm thêm tiền gửi khách hàng chỉ vì Nostro bị khấu trừ, trừ khi có căn cứ thu phí bổ sung theo hợp đồng và đã xử lý quyền thu.

### 9.5. Đối chiếu tổng tiền bị ghi Nợ

Với trường hợp OUR trong ví dụ:

~~~text
Tiền chuyển quy đổi:                 25.000.000 VND
Phí ngân hàng gửi:                      250.000 VND
Phí trung gian và ngân hàng nhận:       500.000 VND
Tổng ghi Nợ khách hàng:              25.750.000 VND
~~~

Với SHA:

~~~text
Tiền chuyển quy đổi:                 25.000.000 VND
Phí ngân hàng gửi:                      250.000 VND
Tổng ghi Nợ khách hàng:              25.250.000 VND
Phí trung gian và nhận bị khấu trừ trên tuyến: 20 USD
~~~

Với BEN theo giả định phí được khấu trừ từ tiền chuyển:

~~~text
Tổng ghi Nợ khách hàng:              25.000.000 VND
Phí bị khấu trừ từ khoản chuyển:          30 USD
Tiền người hưởng nhận:                   970 USD
~~~

Sao kê cần chỉ rõ các khoản thu riêng và số tiền chuyển, để khách hàng không hiểu nhầm tổng ghi Nợ là số tiền người hưởng nhận.

## 10. Đối chiếu tỷ giá và ngày giá trị

### 10.1. Các loại tỷ giá

Trong một giao dịch có thể xuất hiện nhiều tỷ giá:

- Tỷ giá ngân hàng gửi bán ngoại tệ cho khách hàng.
- Tỷ giá nội bộ/giá vốn dùng cho hạch toán và quản trị ngoại tệ.
- Tỷ giá của ngân hàng trung gian nếu có quy đổi.
- Tỷ giá ngân hàng nhận dùng khi quy đổi sang loại tiền tài khoản người hưởng.
- Tỷ giá áp dụng cho phí được thu bằng loại tiền khác.

Không dùng một tỷ giá duy nhất để giải thích tất cả các khoản. Phải lưu tỷ giá, nguồn tỷ giá, thời điểm báo, thời điểm chốt và loại tiền áp dụng cho từng phép quy đổi.

### 10.2. Tỷ giá đã chốt và tỷ giá hết hiệu lực

Nếu khách hàng đã chấp nhận báo giá có thời hạn, ngân hàng phải áp dụng đúng tỷ giá đã chốt trong thời hạn và điều kiện báo giá. Nếu lệnh chưa được phát hành khi báo giá hết hiệu lực:

- Kiểm tra điều khoản về hiệu lực báo giá.
- Báo tỷ giá mới nếu cần.
- Yêu cầu khách hàng xác nhận lại nếu số tiền ghi Nợ hoặc số tiền người hưởng thay đổi.
- Lưu báo giá cũ, báo giá mới và xác nhận.

Không tự đổi tỷ giá sau khi khách hàng đã chấp nhận mà không có căn cứ.

### 10.3. Ngày giao dịch, ngày hạch toán và ngày giá trị

Các mốc có thể khác nhau:

| Mốc | Ý nghĩa |
|---|---|
| Ngày tạo lệnh | Khách hàng khởi tạo yêu cầu |
| Ngày xác nhận | Khách hàng hoàn tất xác thực/phê duyệt |
| Ngày hạch toán | Bút toán ghi Nợ/Ghi Có trên tài khoản khách hàng |
| Ngày gửi | Thông điệp được phát hành ra hệ thống thanh toán |
| Ngày giá trị | Ngày có hiệu lực tài chính theo tuyến và điều khoản |
| Ngày ngân hàng nhận ghi Có | Ngày tài khoản người hưởng được ghi Có |

Nếu lệnh được tạo sau giờ chốt, ngày gửi và ngày giá trị có thể lùi sang ngày làm việc tiếp theo. Phí và tỷ giá phải được áp dụng theo điều khoản đã xác nhận; nếu có thay đổi, cần thông báo và xử lý theo cơ chế sản phẩm.

## 11. Xử lý chênh lệch giữa lệnh gốc và tiền người hưởng nhận

### 11.1. Chênh lệch đúng do phí theo lựa chọn

Nếu khách hàng chọn SHA hoặc BEN và ngân hàng có chứng cứ phí bị khấu trừ trên tuyến, chênh lệch có thể đúng với lựa chọn phí. Ngân hàng cần cung cấp:

- Số tiền lệnh gốc.
- Số tiền ngân hàng gửi.
- Bên chịu phí.
- Các khoản phí đã biết và nơi thu.
- Số tiền người hưởng nhận nếu có chứng từ.

Không gọi đây là lỗi chuyển thiếu nếu số tiền đã được xử lý đúng lệnh và quy tắc phí.

### 11.2. Chênh lệch không giải thích được

Nếu số tiền người hưởng nhận thấp hơn nhưng không có chứng từ phí hoặc tỷ giá, cần tra soát. Không tự gán chênh lệch cho phí trung gian.

Các bước:

1. Đối chiếu lệnh gốc và phiên bản cuối.
2. Kiểm tra số tiền/loại tiền phát hành.
3. Tra cứu thông điệp thanh toán và mã theo dõi.
4. Đối chiếu lựa chọn OUR/SHA/BEN.
5. Kiểm tra phí ngân hàng gửi, trung gian và ngân hàng nhận.
6. Xác minh có quy đổi tiền tệ tại ngân hàng nhận hay không.
7. Yêu cầu chứng từ ghi Có hoặc sao kê từ người hưởng nếu cần.
8. Xác định phần chênh lệch thuộc phí, tỷ giá, sai thông tin hay lỗi thanh toán.
9. Thực hiện hoàn phí, yêu cầu hoàn trả hoặc điều chỉnh theo thẩm quyền.

### 11.3. OUR nhưng người hưởng nhận thiếu

Nếu khách hàng chọn OUR nhưng người hưởng nhận ít hơn số tiền chỉ định:

- Kiểm tra ngân hàng gửi đã phát hành đúng số tiền và đúng chỉ dẫn phí chưa.
- Xác định ngân hàng trung gian nào khấu trừ và khoản đó có nằm trong phí đã thu của OUR không.
- Kiểm tra ngân hàng nhận có thu phí riêng ngoài phạm vi thỏa thuận không.
- Yêu cầu ngân hàng liên quan giải thích hoặc hoàn trả nếu khấu trừ không đúng.
- Nếu ngân hàng gửi đã thu phí nhưng không thanh toán khoản phí thuộc trách nhiệm mình, xử lý theo cam kết dịch vụ.

Không trả lời khách hàng rằng OUR luôn bảo đảm tuyệt đối người hưởng nhận đủ mà không xem phạm vi thỏa thuận và tuyến.

### 11.4. SHA nhưng người hưởng nhận ít hơn dự kiến

Nếu SHA, người hưởng có thể chịu phí trung gian và ngân hàng nhận. Cần xác minh khoản khấu trừ thực tế. Nếu tổng phí khác mức ước tính, giải thích rõ mức phí nào đã biết trước, mức nào chỉ xác định sau và ngân hàng nào thu.

### 11.5. BEN nhưng người hưởng nhận ít hơn dự kiến

Với BEN, các khoản phí được khấu trừ từ tiền chuyển. Nếu người hưởng nhận ít hơn nữa, kiểm tra có khoản phí phát sinh thêm, quy đổi tiền tệ hoặc thuế tại nước nhận không. Cần phân biệt phí đã nằm trong mô hình BEN với khoản thu ngoài phạm vi dự kiến.

## 12. Hoàn trả, hủy và điều chỉnh phí

### 12.1. Lệnh chưa gửi ra ngoài

Nếu lệnh chưa được phát hành, ngân hàng có thể hủy theo quyền và điều khoản. Kết quả:

- Giải phóng khoản giữ chỗ hoặc đảo bút toán chờ.
- Hoàn phí đã thu nếu điều khoản quy định.
- Giải phóng hạn mức đã dành.
- Không tạo bút toán clearing hoặc Nostro cho lệnh chưa gửi.

Nếu phí xử lý hồ sơ vẫn được thu theo hợp đồng, phải thể hiện rõ khoản phí đó; không tự coi mọi khoản phí đều được hoàn.

### 12.2. Lệnh đã gửi ra ngoài

Sau khi thông điệp đã được phát hành, khách hàng yêu cầu hủy không đồng nghĩa giao dịch có thể dừng ngay. Ngân hàng cần dùng quy trình recall/tra soát của tuyến:

- Xác định thông điệp và ngân hàng đang giữ lệnh.
- Gửi yêu cầu thu hồi nếu kênh cho phép.
- Theo dõi phản hồi của ngân hàng nhận/ngân hàng trung gian.
- Xác định có thể thu hồi toàn bộ hay một phần.
- Ghi nhận phí recall và bên chịu phí theo điều khoản.
- Chỉ ghi Có lại khách hàng khi tiền hoàn trả được xác nhận và hạch toán.

Không hứa chắc chắn thu hồi nếu người hưởng đã được ghi Có hoặc ngân hàng nhận không chấp thuận.

### 12.3. Hoàn trả sau thanh toán

Nếu giao dịch bị trả lại:

- Xác định số tiền ngân hàng gửi đã quay về là bao nhiêu.
- Xác định phí nào được hoàn và phí nào không hoàn theo điều khoản.
- Xác định tỷ giá hoàn trả và chênh lệch tỷ giá.
- Ghi Có lại tài khoản khách hàng theo số tiền thực nhận được hoàn.
- Liên kết giao dịch hoàn trả với lệnh gốc.

Không tự ghi Có đúng số tiền VND ban đầu nếu ngân hàng chỉ nhận lại một số tiền ngoại tệ khác hoặc tỷ giá hoàn trả khác. Phải trình bày rõ chênh lệch tỷ giá và phí.

### 12.4. Điều chỉnh phí sau quyết toán

Nếu phí trung gian thực tế khác phí ước tính, điều chỉnh cần:

- Mã lệnh gốc.
- Ngân hàng thu phí.
- Số tiền và loại tiền.
- Phí đã thu trước.
- Phí thực tế.
- Chênh lệch phải thu/hoàn.
- Căn cứ OUR/SHA/BEN và điều khoản.
- Người phê duyệt và ngày hạch toán.

Không thu bổ sung hoặc hoàn phí hai lần khi cùng một debit advice được gửi lại.

## 13. Phân biệt gửi lại cùng lệnh với hai lệnh hợp lệ

Một giao dịch quốc tế có thể bị gửi lại do timeout hoặc có hai lệnh riêng cùng số tiền, cùng người hưởng. Việc phân biệt phải dựa trên mã lệnh, chỉ thị, xác thực và phê duyệt.

### 13.1. Một lệnh được gửi lại

Công ty Sao Mai tạo lệnh X chuyển 1.000 USD cho nhà cung cấp A. Ngân hàng đã ghi Nợ và phát hành thông điệp nhưng kênh bị timeout. Ứng dụng gửi lại cùng mã tham chiếu và cùng nội dung.

Đây là cùng một lệnh. Ngân hàng phải:

- Tra cứu mã lệnh gốc và mã thông điệp đã phát hành.
- Trả trạng thái hiện có.
- Không tạo thêm lệnh chuyển 1.000 USD.
- Không ghi Nợ tài khoản nguồn lần thứ hai.
- Không thu lại phí ngân hàng gửi hoặc phí OUR lần thứ hai.
- Không phát hành thông điệp thứ hai cho cùng nghĩa vụ.

Nếu cùng mã tham chiếu được gửi lại nhưng khác số tiền, người hưởng, loại tiền hoặc lựa chọn phí, phải từ chối xung đột dữ liệu và đưa vào tra soát.

### 13.2. Hai lệnh hợp lệ cùng số tiền

Công ty Sao Mai có hai hóa đơn riêng, mỗi hóa đơn 1.000 USD, cùng trả cho một nhà cung cấp:

- Lệnh A: mã FT-A, thanh toán hóa đơn INV-1001, 1.000 USD.
- Lệnh B: mã FT-B, thanh toán hóa đơn INV-1002, 1.000 USD.

Hai lệnh có mã riêng, chứng từ riêng và được xác thực/phê duyệt riêng. Nếu số dư, hạn mức, hồ sơ và điều kiện ngoại hối đáp ứng, ngân hàng xử lý cả hai. Tổng giá trị chuyển là 2.000 USD, không phải một lệnh bị trùng.

### 13.3. Hai lệnh độc lập cạnh tranh số dư

Giả sử số dư khả dụng quy đổi đủ cho 1.500 USD, nhưng hai lệnh độc lập mỗi lệnh 1.000 USD đến gần như đồng thời. Ngân hàng không được để cả hai cùng sử dụng một số dư cũ. Lệnh được chấp nhận trước sẽ dành tiền hoặc ghi Nợ theo mô hình; lệnh còn lại phải được kiểm tra trên số dư và hạn mức mới nhất.

Nếu hai lệnh đã được giữ tiền hợp lệ, tổng giữ phải phản ánh cả hai. Không gộp chúng thành một lệnh hoặc trừ phí hai lần cho một lệnh do retry.

## 14. Tải cao, độ trễ và tính đúng của số dư

Trong thời điểm tải cao, nhiều lệnh quốc tế có thể cùng được tạo, xác thực, quy đổi và gửi. Tính đúng của số dư và phí quan trọng không kém tốc độ tiếp nhận.

### 14.1. Độ trễ cần đo

Ngân hàng nên theo dõi riêng:

- Tra cứu hồ sơ khách hàng, tài khoản và quyền.
- Kiểm tra hạn mức và số dư khả dụng.
- Báo giá và chốt tỷ giá.
- Tính phí OUR/SHA/BEN và thuế.
- Tiếp nhận, xác thực và phê duyệt lệnh.
- Giữ tiền/ghi Nợ và phát hành thông điệp.
- Nhận xác nhận từ ngân hàng trung gian/ngân hàng nhận.
- Tra cứu trạng thái, phí thực tế và hoàn trả.
- Đối soát cuối ngày.

Theo dõi p50, p95, p99, tỷ lệ timeout và tỷ lệ lệnh cần tra soát theo tuyến, loại tiền, ngân hàng nhận, giá trị giao dịch và khung giờ. Mục tiêu cụ thể do ngân hàng đặt theo SLA. Ví dụ minh họa: p95 tra cứu lệnh dưới 1 giây và p95 phản hồi tiếp nhận dưới 3 giây; đây không phải chuẩn chung cho mọi ngân hàng.

Không dùng thời gian phản hồi tiếp nhận làm thời gian hoàn tất thanh toán. Chuyển tiền quốc tế có thể đi qua nhiều ngân hàng và múi giờ; cần đo riêng thời gian phát hành, tiếp nhận, quyết toán và ghi Có người hưởng nếu có dữ liệu.

### 14.2. Tính đúng số dư và phí

Ngân hàng cần bảo đảm:

- Một lệnh chỉ tạo một hiệu ứng ghi Nợ.
- Phí ngân hàng gửi được thu đúng một lần.
- Phí OUR thu trước được đối chiếu với phí trung gian thực tế.
- Khoản giữ chỗ chuyển thành ghi Nợ hoặc giải phóng đúng một lần.
- Hai lệnh độc lập cùng tài khoản cạnh tranh trên số dư khả dụng mới nhất.
- Không dùng tỷ giá hết hiệu lực.
- Không áp dụng lại phí khi chỉ có retry cùng mã.
- Không ghi Nợ bổ sung nếu thiếu căn cứ thu phí.
- Số tiền người hưởng nhận được giải thích theo loại tiền và khoản phí thực tế.

Nếu ngân hàng giữ tiền theo tổng giá trị gốc và phí dự kiến, khi phí thực tế thấp hơn phải giải phóng phần thừa; nếu cao hơn, chỉ thu bổ sung theo điều khoản. Không để khoản giữ phí treo vô thời hạn.

### 14.3. Giao dịch chưa rõ kết quả

Timeout có thể xảy ra sau khi ngân hàng đã ghi Nợ, sau khi phát hành thông điệp hoặc khi ngân hàng trung gian đã tiếp nhận. Vì vậy:

1. Giữ nguyên mã tham chiếu nội bộ và mã theo dõi bên ngoài nếu đã có.
2. Tra cứu trạng thái trong sổ tài khoản, sổ cái, hệ thống thanh toán và dữ liệu ngân hàng đại lý.
3. Đối chiếu số tiền, loại tiền, người hưởng, lựa chọn phí và ngày giá trị.
4. Nếu đã phát hành, không gửi lại lệnh mới chỉ vì mất phản hồi.
5. Nếu chưa phát hành và không còn xử lý dở dang, tiếp tục hoặc hủy theo quy tắc.
6. Nếu chưa rõ phí, không thu bổ sung dựa trên ước tính chưa được xác nhận.
7. Nếu chưa rõ người hưởng đã nhận tiền chưa, không ghi Có lại khách hàng như giao dịch đã hoàn trả.
8. Cập nhật trạng thái khi có bằng chứng và lưu lịch sử từng lần tra cứu.

### 14.4. Đối soát cuối ngày

Đối soát cần nối:

- Lệnh gốc và phiên bản cuối.
- Tài khoản nguồn, số tiền, loại tiền và tỷ giá.
- Lựa chọn OUR/SHA/BEN.
- Tổng tiền đã ghi Nợ khách hàng.
- Phí ngân hàng gửi và thuế.
- Số tiền phát hành ra ngoài.
- Mã thông điệp, mã theo dõi và trạng thái tuyến.
- Phí ngân hàng trung gian/ngân hàng nhận đã xác nhận.
- Số tiền người hưởng được ghi Có nếu có chứng từ.
- Khoản giữ chỗ, phí ước tính và phần chênh lệch cần thu/hoàn.
- Bút toán hoàn trả, recall hoặc điều chỉnh.

Ngoại lệ gồm: lệnh đã ghi Nợ nhưng chưa có bằng chứng gửi; thông điệp đã gửi nhưng không có bút toán; OUR nhưng phí bị khấu trừ không rõ; SHA/BEN có khoản khấu trừ chưa giải thích; phí bị thu hai lần; tỷ giá áp dụng sai phiên bản; người hưởng nhận khác số tiền báo Có; khoản hoàn trả chưa được ghi Có lại khách hàng.

Mỗi ngoại lệ cần có mã tham chiếu, số tiền, loại tiền, tuyến, ngân hàng liên quan, người phụ trách và thời hạn xử lý. Không điều chỉnh số dư hoặc phí trực tiếp để làm khớp báo cáo nếu chưa có chứng từ và phê duyệt.

## 15. Ví dụ sai lệch và cách kết luận

| Tình huống | Dữ kiện | Cách kết luận/tra soát |
|---|---|---|
| SHA nhận thiếu đúng phí | Lệnh 1.000 USD, phí trung gian 15 USD và phí nhận 5 USD được xác nhận | Người hưởng nhận 980 USD theo giả định; đối chiếu debit advice và giấy báo Có |
| BEN nhận thiếu | Lệnh 1.000 USD, tổng phí 30 USD bị khấu trừ | Người hưởng nhận 970 USD theo giả định; kiểm tra phí nào đã khấu trừ và không thu lại |
| OUR nhưng bị khấu trừ | Người hưởng nhận 985 USD dù lệnh OUR 1.000 USD | Xác định khoản 15 USD do ngân hàng nào thu, có nằm trong phí OUR đã bao phủ không |
| Tỷ giá ngân hàng nhận khác | Ngân hàng gửi chuyển USD, tài khoản nhận EUR | Đối chiếu số USD đến, tỷ giá ngân hàng nhận và số EUR ghi Có |
| Phí ngân hàng nhận thu riêng | Người hưởng được ghi Có 1.000 USD rồi bị thu phí 5 USD | Phân biệt số tiền ghi Có từ lệnh với số dư ròng sau phí tài khoản |
| Phí ước tính khác phí thực tế | Ước tính 15 USD, thực tế 18 USD | Xử lý chênh lệch theo OUR/SHA/BEN và quyền thu phí |
| Cùng mã bị gửi lại | Một lệnh 1.000 USD, cùng mã và nội dung gửi lại sau timeout | Trả trạng thái lệnh gốc, không ghi Nợ hoặc thu phí lần hai |
| Hai mã riêng cùng số tiền | Hai hóa đơn độc lập, mỗi lệnh 1.000 USD | Có thể là hai lệnh hợp lệ; kiểm tra hồ sơ và phê duyệt riêng |
| Ghi Nợ nhưng chưa rõ ngân hàng nhận | Sổ tài khoản đã ghi Nợ, tracking chưa có kết quả cuối | Giữ trạng thái tra soát, không kết luận người hưởng đã nhận |
| Hoàn trả khác số tiền gốc | Ngân hàng nhận trả lại 990 USD sau phí | Đối chiếu phí không hoàn, tỷ giá và số tiền thực nhận trước khi ghi Có lại khách hàng |

### 15.1. Kết luận mẫu khi khách hàng nhận thiếu theo SHA

“Lệnh chuyển của Quý khách được lập với số tiền 1.000 USD và lựa chọn phí SHA. Ngân hàng gửi đã phát hành 1.000 USD theo lệnh. Theo thông tin tuyến thanh toán, ngân hàng trung gian khấu trừ 15 USD và ngân hàng nhận khấu trừ 5 USD, nên số tiền còn lại là 980 USD. Chúng tôi đang đối chiếu chứng từ phí và kết quả ghi Có của ngân hàng nhận để xác nhận khoản khấu trừ thực tế.”

Chỉ dùng nội dung này khi các khoản 15 USD và 5 USD đã được xác nhận. Nếu chưa có bằng chứng, phải nói rõ đang tra soát, không trình bày số phí giả định như kết quả thật.

### 15.2. Kết luận mẫu khi OUR nhưng nhận thiếu

“Lệnh của Quý khách được xác nhận theo lựa chọn OUR. Chúng tôi đang kiểm tra số tiền đã phát hành, các khoản phí ngân hàng gửi đã thu và khoản khấu trừ phát sinh tại ngân hàng trung gian/ngân hàng nhận. Khi có chứng từ tuyến thanh toán, ngân hàng sẽ xác định khoản nào thuộc phạm vi phí đã bao phủ và hướng xử lý phần chênh lệch.”

Không khẳng định người hưởng chắc chắn phải nhận đủ nếu chưa xác minh phạm vi cam kết của tuyến và các khoản thu tại nước nhận.

## 16. Bài tập tự đối chiếu

### 16.1. Dữ kiện

Một doanh nghiệp chuyển 2.500 EUR cho nhà cung cấp tại châu Âu từ tài khoản VND. Tỷ giá bán EUR minh họa là 27.000 VND/EUR. Phí ngân hàng gửi là 12 EUR tương đương 324.000 VND. Phí trung gian là 8 EUR; phí ngân hàng nhận là 4 EUR. Giả định không có quy đổi tại ngân hàng nhận, không có thuế khác và mọi khoản phí được xác nhận đúng như số liệu.

### 16.2. Yêu cầu tự giải

1. Tính giá trị quy đổi của số tiền lệnh gốc.
2. Tính tổng ghi Nợ người gửi theo OUR.
3. Tính tổng ghi Nợ người gửi và số tiền người hưởng nhận theo SHA.
4. Tính số tiền người hưởng nhận theo BEN nếu toàn bộ phí 24 EUR được khấu trừ từ số tiền chuyển.
5. Nêu dữ liệu cần có để xác nhận số tiền người hưởng thực nhận.
6. Nếu ngân hàng nhận thông báo phí 6 EUR thay vì 4 EUR, xác định cách xử lý chênh lệch theo từng lựa chọn phí.

### 16.3. Đáp án tự kiểm tra

Giá trị quy đổi tiền chuyển:

~~~text
2.500 EUR x 27.000 VND/EUR
= 67.500.000 VND
~~~

**OUR:**

~~~text
Tiền chuyển:                    67.500.000 VND
Phí ngân hàng gửi:                 324.000 VND
Phí trung gian + ngân hàng nhận:
(8 + 4) EUR x 27.000 =             324.000 VND
Tổng ghi Nợ:                    68.148.000 VND
Người hưởng dự kiến nhận:          2.500 EUR
~~~

**SHA:**

~~~text
Tổng ghi Nợ người gửi
= 67.500.000 + 324.000
= 67.824.000 VND

Người hưởng nhận
= 2.500 - 8 - 4
= 2.488 EUR
~~~

**BEN:**

~~~text
Người hưởng nhận
= 2.500 - 12 - 8 - 4
= 2.476 EUR

Tổng ghi Nợ người gửi theo giả định
= 67.500.000 VND
~~~

Để xác nhận số tiền thực nhận, cần mã tham chiếu, thông điệp phát hành, lựa chọn phí, debit advice của ngân hàng trung gian và giấy báo Có/sao kê người hưởng. Nếu phí ngân hàng nhận là 6 EUR thay vì 4 EUR, OUR cần kiểm tra phạm vi phí đã thu và điều chỉnh theo thỏa thuận; SHA làm người hưởng nhận ít hơn 2 EUR; BEN làm người hưởng nhận ít hơn 2 EUR nữa theo giả định khấu trừ từ khoản chuyển. Không tự thu thêm từ người gửi nếu chưa có căn cứ.

## 17. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau kiểm tra việc đối chiếu lệnh gốc, phí trung gian và số tiền người hưởng nhận. Tỷ giá, biểu phí và cách xử lý thực tế phải theo hợp đồng, tuyến thanh toán và quy định hiện hành.

### 17.1. Lệnh gốc và số tiền

1. **Đúng lệnh gốc:** Lệnh lưu số tiền, loại tiền, người hưởng, ngân hàng nhận, ngày giá trị và lựa chọn phí.
2. **Đúng phiên bản:** Mọi thay đổi số tiền/người hưởng/loại tiền sau tạo lệnh được lưu lịch sử và phê duyệt lại khi cần.
3. **Tách số tiền:** Hệ thống phân biệt số tiền lệnh gốc, số tiền ghi Nợ người gửi, số tiền phát hành và số tiền ròng người hưởng nhận.
4. **Đúng tỷ giá:** Tỷ giá, nguồn, thời điểm báo và thời điểm chốt được lưu cho từng phép quy đổi.
5. **Đúng ngày:** Ngày tạo lệnh, ngày hạch toán, ngày gửi, ngày giá trị và ngày ngân hàng nhận ghi Có được phân biệt.
6. **Đúng quyền:** Người khởi tạo và phê duyệt đáp ứng quyền, hạn mức và hồ sơ khách hàng.

### 17.2. Phí OUR/SHA/BEN

7. **OUR:** Người gửi được tính các khoản phí thuộc phạm vi OUR theo thỏa thuận; phí thu trước và phí thực tế được đối chiếu.
8. **SHA:** Phí ngân hàng gửi được thu từ người gửi; phí trung gian/ngân hàng nhận được phản ánh theo quy tắc khấu trừ/thu của tuyến.
9. **BEN:** Các khoản phí thuộc phạm vi BEN được khấu trừ từ số tiền chuyển theo cách sản phẩm đã công bố.
10. **Rõ nghĩa số tiền:** Biểu mẫu xác định số tiền khách hàng nhập là số tiền trước phí hay số tiền người hưởng cần nhận.
11. **Không thu trùng:** Một khoản phí có cùng mã/chứng từ nguồn không bị thu hoặc hạch toán hai lần.
12. **Phí thực tế:** Phí thực tế khác ước tính được xử lý theo OUR/SHA/BEN và điều khoản, không tự động ghi Nợ bổ sung.
13. **Phí ngân hàng nhận:** Hệ thống phân biệt phí bị khấu trừ trước ghi Có với phí thu riêng sau ghi Có.
14. **Phí bên thứ ba:** Nếu phí thu từ tài khoản khác, phải có căn cứ và ghi Nợ đúng tài khoản chịu phí.

### 17.3. Đối chiếu người hưởng và bút toán

15. **Số tiền phát hành:** Số tiền/loại tiền trên thông điệp khớp lệnh gốc hoặc phiên bản cuối đã phê duyệt.
16. **Mã theo dõi:** Mỗi giao dịch có mã tham chiếu nội bộ và mã bên ngoài/UETR nếu tuyến hỗ trợ.
17. **Phí trung gian:** Mỗi khoản khấu trừ có ngân hàng thu, số tiền, loại tiền, ngày và chứng từ.
18. **Số tiền ròng:** Số tiền người hưởng nhận được tính từ số tiền phát hành trừ phí/khấu trừ thực tế và điều chỉnh quy đổi.
19. **Quy đổi tại ngân hàng nhận:** Khi khác loại tiền, tỷ giá ngân hàng nhận và số tiền ghi Có được lưu nếu có dữ liệu.
20. **Bút toán nguồn:** Tài khoản khách hàng bị ghi Nợ đúng số tiền và phí theo mô hình thu phí đã chọn.
21. **Clearing/Nostro:** Bút toán thanh toán liên kết được với mã lệnh và dữ liệu ngân hàng đại lý.
22. **Hoàn trả:** Tiền hoàn được ghi Có theo số tiền thực nhận, tỷ giá và phí được xử lý; liên kết với giao dịch gốc.

### 17.4. Retry, tải cao và đối soát

23. **Retry cùng lệnh:** Cùng mã tham chiếu và cùng nội dung được gửi lại chỉ trả trạng thái gốc; không ghi Nợ, thu phí hoặc phát hành lần hai.
24. **Xung đột tham chiếu:** Cùng mã nhưng khác số tiền, người hưởng, loại tiền hoặc lựa chọn phí bị từ chối và đưa vào tra soát.
25. **Hai lệnh hợp lệ:** Hai mã riêng và chỉ thị riêng cùng số tiền được xử lý độc lập nếu đủ quyền, hạn mức và số dư.
26. **Cạnh tranh số dư:** Nhiều lệnh đồng thời không cùng sử dụng một số dư khả dụng cũ.
27. **Độ trễ:** Báo cáo có p50, p95, p99 và tỷ lệ timeout cho tra cứu, báo giá, tiếp nhận, phát hành, tracking và đối soát.
28. **Kết quả chưa rõ:** Timeout không tự động bị coi là thất bại; phải tra cứu mã lệnh và mã bên ngoài trước khi gửi lại hoặc hoàn tiền.
29. **Đối soát phí:** Tổng phí đã thu, phí trung gian thực tế, phí ngân hàng nhận và phần chênh lệch khớp chứng từ.
30. **Đối soát người hưởng:** Số tiền người hưởng nhận được xác nhận bằng dữ liệu ngân hàng nhận; nếu thiếu dữ liệu, trạng thái kết luận phải nêu rõ giới hạn.
31. **Ngoại lệ cuối ngày:** Lệnh ghi Nợ chưa có trạng thái gửi, phí không có chứng từ, OUR bị khấu trừ, hoàn trả thiếu hoặc số tiền người hưởng không khớp được đưa vào danh sách xử lý.
32. **Dấu vết:** Mọi thay đổi phí, tỷ giá, số tiền, trạng thái và điều chỉnh lưu người thực hiện, người phê duyệt, thời điểm và mã tham chiếu.

## 18. Nguyên tắc vận hành xuyên suốt

Đối chiếu chuyển tiền quốc tế phải bắt đầu từ lệnh gốc và kết thúc ở số tiền người hưởng thực nhận nếu có đủ bằng chứng. Số tiền lệnh, số tiền bị ghi Nợ, số tiền phát hành, phí từng ngân hàng và số tiền ròng người hưởng nhận là các đại lượng khác nhau; không được gộp thành một con số duy nhất khi giải thích.

OUR, SHA và BEN xác định cách phân bổ phí, nhưng phạm vi cụ thể phải theo sản phẩm và tuyến thanh toán. Phí ước tính cần được đối chiếu với phí thực tế; tỷ giá và ngày giá trị phải được lưu theo từng thời điểm; phí ngân hàng nhận thu riêng phải được phân biệt với phí khấu trừ trước khi ghi Có.

Một lệnh gửi lại cùng mã không được tạo thêm lần ghi Nợ hoặc lần phát hành; hai lệnh độc lập có mã và chứng từ riêng có thể cùng được thực hiện nếu đủ điều kiện và số dư. Khi kết quả chưa rõ, phải tra cứu mã lệnh, thông điệp, dữ liệu ngân hàng đại lý và chứng từ người hưởng trước khi gửi lại, thu bổ sung hoặc hoàn tiền. Trong tải cao, độ trễ thấp phải đi cùng tính đúng của số dư, phí và khả năng đối soát từng khoản khấu trừ.
