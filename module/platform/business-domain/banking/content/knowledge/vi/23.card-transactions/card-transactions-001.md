# Các bên trong giao dịch thẻ tại điểm bán và trực tuyến

Một giao dịch thẻ không chỉ diễn ra giữa chủ thẻ và người bán. Phía sau lần chạm thẻ tại POS hoặc lần nhập thông tin thẻ trên website là nhiều tổ chức cùng tham gia: ngân hàng phát hành thẻ, ngân hàng thanh toán cho người bán, tổ chức thẻ, đơn vị xử lý giao dịch, cổng thanh toán, đơn vị xác thực trực tuyến và đôi khi có ví điện tử hoặc đơn vị trung gian thanh toán. Mỗi bên chịu trách nhiệm cho một phần của giao dịch và có dữ liệu, trạng thái, phí, nghĩa vụ thanh toán riêng.

Để phân tích đúng nghiệp vụ, cần tách **xác thực và cấp phép giao dịch (authorization)**, **hoàn tất giao dịch tại người bán (capture)**, **bù trừ (clearing)**, **quyết toán giữa các tổ chức (settlement)** và **ghi sổ vào tài khoản thẻ/tài khoản người bán**. Một giao dịch được ngân hàng phát hành chấp thuận chưa có nghĩa người bán đã nhận tiền; một giao dịch hiển thị “đã thanh toán” trên website chưa chắc đã được quyết toán; một khoản giữ tiền trên thẻ ghi nợ chưa phải lúc nào cũng là bút toán ghi sổ cuối cùng.

Bài học tập trung vào vai trò của các bên trong giao dịch thẻ tại điểm bán (card-present/POS) và trực tuyến (card-not-present/e-commerce), cách thông điệp và tiền đi qua các bên, ảnh hưởng đến số dư/hạn mức, phí, hoàn tiền và tra soát. Tên trạng thái, thời điểm ghi sổ và cơ chế quyết toán cụ thể phụ thuộc tổ chức thẻ, loại thẻ, sản phẩm, hợp đồng và thị trường.

## 1. Các bên tham gia chính

### 1.1. Chủ thẻ và chủ tài khoản

**Chủ thẻ (cardholder)** là cá nhân được cấp thẻ hoặc được phép sử dụng thẻ theo hợp đồng. Chủ thẻ có thể là chủ tài khoản thanh toán, chủ thẻ phụ hoặc người sử dụng thẻ doanh nghiệp. Chủ tài khoản chịu nghĩa vụ thanh toán theo hợp đồng, nhưng người cầm thẻ thực hiện giao dịch có thể là người được ủy quyền.

Trong giao dịch, chủ thẻ:

- Khởi tạo giao dịch bằng cách chạm/cắm/quẹt thẻ, nhập thông tin thẻ hoặc xác nhận qua ví.
- Cung cấp hoặc xác thực yếu tố cần thiết như PIN, OTP, sinh trắc học hoặc xác thực 3-D Secure theo kênh.
- Chấp nhận số tiền, đồng tiền và thông tin người bán tại thời điểm xác nhận.
- Nhận thông báo, sao kê và thực hiện nghĩa vụ thanh toán nếu dùng thẻ tín dụng.
- Có quyền tra soát khi giao dịch không do mình thực hiện, sai số tiền, bị thu trùng hoặc hàng hóa/dịch vụ không được cung cấp theo điều kiện áp dụng.

Với thẻ ghi nợ, tác động thường liên quan đến số dư khả dụng của tài khoản tiền gửi. Với thẻ tín dụng, giao dịch sử dụng hạn mức tín dụng và làm tăng dư nợ thẻ khi được ghi sổ. Không đồng nhất “chủ thẻ” với “chủ tài khoản” trong thẻ phụ hoặc thẻ doanh nghiệp; quyền giao dịch và người chịu nghĩa vụ phải theo hợp đồng.

### 1.2. Người bán (merchant)

Người bán là đơn vị cung cấp hàng hóa/dịch vụ và chấp nhận thanh toán bằng thẻ. Người bán có thể là cửa hàng tại POS, website, ứng dụng, nền tảng đặt vé, đơn vị cung cấp dịch vụ định kỳ hoặc nhà cung cấp dịch vụ số.

Người bán chịu trách nhiệm:

- Hiển thị đúng tên đơn vị, số tiền, đồng tiền và nội dung mua hàng.
- Gửi yêu cầu thanh toán qua kênh chấp nhận thẻ đã đăng ký.
- Chỉ hoàn tất giao dịch theo điều kiện chấp nhận và quy trình của mình.
- Gửi capture/presentment đúng số tiền, đúng giao dịch và đúng thời hạn.
- Quản lý hoàn tiền, hủy giao dịch, chứng từ bán hàng và bằng chứng giao hàng/dịch vụ.
- Đối chiếu số giao dịch, phí chấp nhận thẻ (MDR) và số tiền ròng được quyết toán.

Một người bán có thể dùng nhiều cửa hàng, website hoặc nền tảng; mỗi điểm chấp nhận có thể có mã người bán (Merchant ID), mã thiết bị/điểm chấp nhận (Terminal ID) hoặc mã đơn hàng riêng. Những mã này giúp định tuyến và đối soát nhưng không thay thế mã giao dịch thẻ.

### 1.3. Ngân hàng phát hành (issuer)

Ngân hàng phát hành là tổ chức phát hành thẻ cho chủ thẻ và quản lý quan hệ tài khoản/hạn mức. Issuer chịu trách nhiệm:

- Quản lý trạng thái thẻ, tài khoản, hạn mức và quyền sử dụng.
- Xác thực dữ liệu thẻ và kiểm tra PIN/cryptogram hoặc yếu tố xác thực phù hợp theo tuyến.
- Đánh giá số dư khả dụng, hạn mức tín dụng, trạng thái thẻ và quy tắc rủi ro.
- Chấp thuận hoặc từ chối authorization.
- Nhận dữ liệu clearing/presentment và ghi sổ giao dịch vào tài khoản thẻ.
- Xử lý khiếu nại, tra soát, chargeback và hoàn trả theo quy tắc tổ chức thẻ.
- Tính phí/lãi liên quan đến thẻ theo hợp đồng sản phẩm.

Issuer là bên quyết định có cấp phép giao dịch trên tài khoản/hạn mức mà mình quản lý hay không. Việc issuer trả mã chấp thuận không có nghĩa issuer bảo đảm người bán đã giao hàng hoặc chủ thẻ không thể tranh chấp giao dịch sau đó.

### 1.4. Ngân hàng thanh toán (acquirer)

Ngân hàng thanh toán là tổ chức cung cấp dịch vụ chấp nhận thẻ và quyết toán cho người bán. Acquirer ký hợp đồng với người bán, cấp mã người bán/thiết bị, kết nối POS hoặc cổng thanh toán, tiếp nhận dữ liệu giao dịch và chuyển dữ liệu qua tổ chức thẻ.

Acquirer thường:

- Thẩm định và mở hồ sơ chấp nhận thẻ cho người bán.
- Cấp Merchant ID, Terminal ID hoặc cấu hình điểm chấp nhận.
- Tiếp nhận yêu cầu authorization từ POS/gateway và định tuyến đến tổ chức thẻ.
- Nhận dữ liệu capture/presentment, kiểm tra và gửi clearing.
- Nhận tiền quyết toán từ hệ thống/tổ chức thẻ và thanh toán cho người bán theo hợp đồng.
- Khấu trừ MDR, phí dịch vụ, khoản giữ lại/reserve hoặc khoản điều chỉnh được phép.
- Quản lý rủi ro người bán, giao dịch bất thường, chargeback và nghĩa vụ hoàn tiền.

Acquirer không phải lúc nào cũng là ngân hàng giữ tài khoản của người bán. Có mô hình payment facilitator/aggregator đứng giữa, thu hộ và phân bổ tiền cho các người bán phụ (sub-merchants). Khi đó phải xác định rõ ai là merchant of record, ai ký hợp đồng chấp nhận thẻ và ai chịu nghĩa vụ hoàn/chargeback.

### 1.5. Tổ chức thẻ (card scheme/network)

Tổ chức thẻ hoặc mạng lưới thẻ quy định tiêu chuẩn, quy tắc thành viên và hạ tầng trao đổi thông điệp giữa issuer, acquirer và các bên liên quan. Ví dụ về thương hiệu/mạng lưới phổ biến gồm Visa, Mastercard, JCB, American Express và các mạng nội địa; mô hình tổ chức và vai trò cụ thể có thể khác nhau.

Tổ chức thẻ có thể:

- Định tuyến thông điệp authorization giữa acquirer và issuer.
- Quy định tiêu chuẩn dữ liệu, mã phản hồi và quy trình clearing.
- Tính toán vị thế phải trả/phải nhận giữa các thành viên.
- Hỗ trợ hoặc điều phối settlement theo mô hình của mạng lưới.
- Đặt quy tắc chargeback, representment, arbitration và thời hạn tranh chấp.
- Thu phí mạng lưới và quy định interchange/assessment theo loại giao dịch.

Mạng lưới thẻ truyền thông điệp và quản lý quy tắc; không nên diễn đạt rằng mọi tổ chức thẻ trực tiếp giữ tiền hoặc tự quyết toán bằng một tài khoản duy nhất. Việc chuyển giá trị có thể đi qua ngân hàng thanh toán, ngân hàng quyết toán hoặc hạ tầng được chỉ định.

### 1.6. Đơn vị xử lý giao dịch (processor)

Processor cung cấp dịch vụ xử lý kỹ thuật/nghiệp vụ cho issuer, acquirer hoặc người bán. Processor có thể xử lý thông điệp authorization, capture, clearing, quản lý token, đối chiếu dữ liệu, chống gian lận hoặc cung cấp kết nối với mạng thẻ.

Processor không nhất thiết là bên phát hành thẻ, bên thanh toán cho người bán hay bên quyết định cuối cùng về hạn mức. Vai trò phụ thuộc hợp đồng thuê ngoài. Ngân hàng vẫn cần xác định bên chịu trách nhiệm cuối đối với quyết định cấp phép, bút toán, tiền quyết toán và xử lý tranh chấp.

### 1.7. Cổng thanh toán và đơn vị trung gian thanh toán

Trong giao dịch trực tuyến, người bán có thể kết nối với payment gateway hoặc payment service provider (PSP). Gateway thu nhận dữ liệu thanh toán từ website/app, mã hóa hoặc token hóa dữ liệu nhạy cảm, chuyển yêu cầu đến acquirer/processor và trả kết quả về người bán.

PSP có thể cung cấp nhiều dịch vụ hơn gateway, như hợp đồng chấp nhận thẻ, quản lý nhiều acquirer, chống gian lận, thanh toán nhiều phương thức, báo cáo và quyết toán cho sub-merchant. Không phải gateway nào cũng giữ tiền hoặc chịu trách nhiệm thanh toán cho người bán; cần đọc đúng mô hình hợp đồng và luồng tiền.

### 1.8. Đơn vị xác thực 3-D Secure (ACS) và bên hỗ trợ xác thực

Với giao dịch trực tuyến, 3-D Secure (3DS) có thể được dùng để xác thực chủ thẻ. ACS (Access Control Server) thường do issuer hoặc nhà cung cấp được issuer ủy quyền vận hành; ACS quyết định phương thức xác thực theo quy tắc và dữ liệu rủi ro của issuer.

Các bên/thành phần trong luồng 3DS có thể gồm:

- Người bán hoặc 3DS Requestor khởi tạo yêu cầu xác thực.
- 3DS Server của người bán/PSP điều phối thông điệp.
- Directory Server của tổ chức thẻ định tuyến thông điệp.
- ACS của issuer thực hiện xác thực hoặc trả kết quả phù hợp.

Kết quả 3DS là bằng chứng xác thực theo giao thức và quy tắc áp dụng; nó không đồng nghĩa giao dịch đã được issuer cấp phép hoặc đã quyết toán. Sau bước xác thực, yêu cầu authorization vẫn được xử lý riêng. Trách nhiệm chuyển dịch khi tranh chấp phụ thuộc loại giao dịch, kết quả xác thực, điều kiện miễn trừ và quy tắc tổ chức thẻ; không mặc định mọi giao dịch có OTP/3DS đều được miễn chargeback.

## 2. Các mã và dữ liệu nhận diện trong giao dịch thẻ

Một giao dịch có nhiều mã do các bên khác nhau tạo. Khi tra soát cần biết mã nào nhận diện lệnh, mã nào nhận diện thông điệp và mã nào hỗ trợ truy vết qua mạng lưới.

| Mã/dữ liệu | Ý nghĩa nghiệp vụ | Bên thường tạo hoặc quản lý |
|---|---|---|
| PAN/token | Định danh thẻ hoặc token thay thế PAN | Issuer/mạng token |
| Cardholder ID | Định danh chủ thẻ trong hệ thống issuer | Issuer |
| Merchant ID | Định danh người bán chấp nhận thẻ | Acquirer |
| Terminal ID | Định danh thiết bị/điểm chấp nhận | Acquirer/người bán |
| Order ID | Định danh đơn hàng trên hệ thống người bán | Merchant |
| Authorization code | Mã phản hồi chấp thuận authorization | Issuer/mạng lưới theo tuyến |
| STAN | Số kiểm soát giao dịch của thông điệp | Hệ thống gửi thông điệp |
| RRN | Tham chiếu truy xuất giao dịch | Mạng lưới/ngân hàng theo tuyến |
| ARN | Tham chiếu acquirer cho giao dịch đã được đưa vào clearing, nếu tuyến cung cấp | Acquirer/mạng lưới |
| Transaction ID | Định danh giao dịch trong hệ thống của một bên | Tùy hệ thống |
| 3DS Transaction ID/ECI/CAVV hoặc dữ liệu tương đương | Tham chiếu và kết quả xác thực 3DS theo giao thức | Các bên 3DS |
| Batch ID | Định danh lô capture/clearing | Merchant/acquirer |

Không dùng PAN đầy đủ trong báo cáo đối soát thông thường; áp dụng masking/tokenization và quyền truy cập theo chính sách bảo vệ dữ liệu thẻ. Một mã authorization không nhất thiết duy nhất toàn cầu hoặc đủ để tra cứu độc lập; thường phải kết hợp ngày, số tiền, Merchant ID, RRN/STAN và dữ liệu issuer/acquirer.

## 3. Giao dịch thẻ tại điểm bán (POS/card-present)

### 3.1. Các bên trong luồng POS

Luồng POS phổ biến có:

1. Chủ thẻ và thẻ vật lý hoặc thiết bị có token.
2. Người bán và POS/terminal.
3. Acquirer hoặc processor phục vụ người bán.
4. Tổ chức thẻ/mạng chuyển mạch.
5. Issuer phát hành thẻ.
6. Hạ tầng clearing/settlement và ngân hàng quyết toán.

POS có thể đọc chip, hỗ trợ contactless hoặc xử lý phương thức khác theo chuẩn và cấu hình. Thiết bị thu thập dữ liệu giao dịch, tạo thông điệp và chuyển qua acquirer; issuer nhận thông điệp để kiểm tra và trả kết quả. Thiết bị POS không tự quyết định số dư tài khoản và cũng không tự chuyển tiền sang người bán.

### 3.2. Các bước xử lý điển hình

**Bước 1 – Khởi tạo giao dịch:** người bán nhập số tiền, đồng tiền và thông tin hàng hóa/dịch vụ; chủ thẻ chạm/cắm thẻ hoặc xác nhận theo phương thức được hỗ trợ.

**Bước 2 – Gửi authorization:** POS gửi yêu cầu đến acquirer/processor. Acquirer kiểm tra cấu hình người bán, định tuyến và gửi qua mạng thẻ đến issuer.

**Bước 3 – Issuer đánh giá:** issuer kiểm tra trạng thái thẻ/tài khoản, hạn mức, số dư khả dụng, PIN/cryptogram hoặc dữ liệu xác thực, quy tắc rủi ro và các điều kiện sản phẩm. Issuer trả chấp thuận hoặc từ chối cùng mã phản hồi.

**Bước 4 – POS hiển thị kết quả:** acquirer trả kết quả về POS. Nếu được chấp thuận, người bán có thể hoàn tất bán hàng theo quy tắc của mình và cung cấp hóa đơn/biên nhận. Nếu bị từ chối, người bán không được hiểu mã từ chối là giao dịch đã thanh toán.

**Bước 5 – Capture/presentment:** người bán gửi dữ liệu giao dịch đã hoàn tất vào lô capture hoặc cơ chế gửi từng giao dịch. Số tiền capture có thể bằng số tiền authorization hoặc khác theo quy tắc (ví dụ tip, điều chỉnh hợp lệ, giao dịch một phần).

**Bước 6 – Clearing và settlement:** acquirer gửi dữ liệu clearing; mạng thẻ tính nghĩa vụ giữa issuer và acquirer. Sau đó các bên quyết toán theo lịch/cơ chế của mạng lưới. Issuer ghi sổ giao dịch vào tài khoản thẻ; acquirer thanh toán tiền ròng cho người bán theo hợp đồng.

Thứ tự và thời điểm ghi sổ có thể khác giữa thẻ ghi nợ, thẻ tín dụng, mạng nội địa và quốc tế. Một số giao dịch được ghi sổ dựa trên presentment sau authorization; một số mô hình có thể có cách xử lý khác. Cần xác định chính sách sản phẩm và trạng thái thực tế, không suy luận chỉ từ màn hình POS.

### 3.3. Sơ đồ luồng POS

Luồng điển hình:

**Chủ thẻ → Người bán/POS → Acquirer/Processor → Tổ chức thẻ → Issuer → phản hồi ngược về POS.**

Sau khi bán hàng hoàn tất:

**Người bán gửi capture → Acquirer gửi clearing → Tổ chức thẻ tính nghĩa vụ → Issuer và Acquirer quyết toán → Issuer ghi sổ thẻ, Acquirer trả tiền ròng cho người bán.**

Sơ đồ biểu diễn vai trò khái quát; clearing và settlement có thể được tổ chức theo lô, theo thời điểm hoặc qua ngân hàng quyết toán. Ghi sổ tài khoản chủ thẻ và thanh toán cho người bán có thể diễn ra ở các thời điểm khác nhau.

## 4. Giao dịch thẻ trực tuyến (e-commerce/card-not-present)

### 4.1. Các bên trong luồng trực tuyến

Ngoài chủ thẻ, người bán, issuer, acquirer và tổ chức thẻ, giao dịch trực tuyến thường có thêm:

- Website/app của người bán.
- Gateway/PSP hoặc payment facilitator.
- Processor của acquirer/issuer.
- Thành phần 3DS Server, Directory Server và ACS khi sử dụng 3DS.
- Dịch vụ token hóa, chống gian lận hoặc quản lý thông tin thanh toán.

Một bên có thể đảm nhiệm nhiều vai trò. Ví dụ PSP có thể vừa cung cấp gateway vừa là acquirer hoặc payment facilitator. Khi phân tích trách nhiệm, phải xác định ai nhận tiền từ mạng thẻ, ai trả cho merchant và ai quản lý sub-merchant.

### 4.2. Luồng trực tuyến không có 3DS

Khách hàng chọn hàng/dịch vụ, nhập dữ liệu thẻ hoặc chọn thẻ đã lưu/token trong ví, xác nhận số tiền. Website/PSP gửi yêu cầu qua gateway/acquirer, qua mạng thẻ đến issuer. Issuer kiểm tra và trả authorization. Người bán nhận kết quả và quyết định cho phép đặt hàng, giao hàng hoặc cung cấp dịch vụ theo chính sách.

Không có bước 3DS không đồng nghĩa giao dịch không được xác thực theo bất kỳ cách nào; issuer và các bên có thể áp dụng các kiểm tra rủi ro khác. Ngược lại, việc nhập OTP hay xác thực trên website không thay thế authorization.

### 4.3. Luồng trực tuyến có 3-D Secure

3DS bổ sung bước xác thực chủ thẻ trước hoặc trong quá trình authorization:

1. Người bán/PSP khởi tạo yêu cầu xác thực với thông tin đơn hàng, thiết bị, trình duyệt và dữ liệu giao dịch phù hợp.
2. 3DS Server gửi thông điệp qua Directory Server đến ACS của issuer.
3. ACS đánh giá và có thể thực hiện xác thực frictionless hoặc yêu cầu challenge (ví dụ OTP/app xác thực) tùy dữ liệu và quy tắc.
4. Kết quả xác thực được trả về người bán/PSP.
5. Người bán/PSP tiếp tục gửi authorization; issuer vẫn thực hiện kiểm tra cấp phép và trả kết quả riêng.
6. Nếu được chấp thuận và người bán hoàn tất đơn hàng, giao dịch đi tiếp qua capture, clearing và settlement.

Frictionless không có nghĩa không có kiểm tra; challenge không bảo đảm authorization sẽ được chấp thuận. Kết quả 3DS và mã xác thực liên quan cần được lưu để hỗ trợ tra soát và xác định trách nhiệm theo quy tắc.

### 4.4. Sơ đồ e-commerce có 3DS

Luồng xác thực và cấp phép điển hình:

**Chủ thẻ → Website/App → PSP/Gateway → 3DS Server → Directory Server → ACS của Issuer.**

Kết quả 3DS quay về PSP/người bán; sau đó:

**PSP/Gateway → Acquirer → Tổ chức thẻ → Issuer (authorization) → phản hồi cấp phép → Người bán.**

Capture và clearing được gửi sau khi người bán hoàn tất đơn hàng. 3DS là bước xác thực, không thay thế authorization, clearing hoặc settlement.

## 5. Authorization, capture, clearing và settlement

Đây là bốn mốc khác nhau, cần được quản lý trong vòng đời giao dịch.

| Mốc | Bên thực hiện/chịu trách nhiệm chính | Ý nghĩa | Tác động tiền |
|---|---|---|---|
| Authorization | Issuer quyết định; acquirer/network định tuyến | Cấp phép hoặc từ chối giao dịch trong phạm vi số tiền/điều kiện | Có thể tạo khoản giữ hoặc giảm hạn mức khả dụng; chưa nhất thiết là ghi sổ cuối |
| Capture | Người bán gửi, acquirer tiếp nhận | Xác nhận số tiền thực tế cần thanh toán theo giao dịch đã hoàn tất | Tạo dữ liệu để đưa vào presentment/clearing |
| Clearing | Tổ chức thẻ và các thành viên xử lý | Trao đổi dữ liệu giao dịch, tính nghĩa vụ/phí giữa các bên | Xác định khoản phải trả/phải nhận; có thể tổng hợp theo lô hoặc vị thế |
| Settlement | Ngân hàng/thành viên qua hạ tầng quyết toán | Chuyển giá trị thanh toán giữa issuer, acquirer và các bên liên quan | Tất toán nghĩa vụ liên ngân hàng; không đồng nhất với thời điểm merchant nhận tiền |

### 5.1. Authorization không phải thanh toán cuối

Khi issuer chấp thuận, issuer có thể:

- Giữ một khoản trên tài khoản thẻ ghi nợ, làm giảm số dư khả dụng.
- Giảm hạn mức tín dụng khả dụng của thẻ tín dụng.
- Ghi nhận trạng thái cấp phép trong hệ thống thẻ mà chưa ghi bút toán tài chính cuối.

Khoản giữ có thể hết hạn hoặc được giải phóng nếu người bán không capture trong thời hạn. Nếu người bán capture thấp hơn authorization, phần chênh lệch có thể được giải phóng theo quy tắc. Nếu capture cao hơn, phải có căn cứ và quy tắc cho phép; không mặc định mọi mức tăng đều hợp lệ.

### 5.2. Capture/presentment

Capture xác nhận số tiền người bán yêu cầu thu thực tế. Có giao dịch capture ngay sau authorization; có giao dịch capture sau khi giao hàng/dịch vụ; có mô hình capture một phần hoặc nhiều lần trong phạm vi được phép. Người bán phải giữ liên kết giữa order, authorization và capture.

Capture và presentment có liên quan nhưng không nhất thiết là cùng một thời điểm. Capture là thao tác người bán xác nhận số tiền cần thu; presentment là dữ liệu tài chính được gửi vào quy trình clearing của mạng lưới/acquirer. Một hệ thống có thể tạo capture trước rồi gửi presentment theo lô sau đó. Vì vậy, trạng thái “captured” chưa tự chứng minh giao dịch đã được clearing hoặc settlement.

Một giao dịch được authorization nhưng không capture có thể không tạo khoản thanh toán cuối. Một giao dịch đã capture nhưng gửi clearing muộn có thể gây lệch kỳ, hết hạn hoặc bị từ chối theo quy tắc mạng lưới.

### 5.3. Clearing và settlement

Clearing xác định dữ liệu và nghĩa vụ giữa thành viên. Settlement thực hiện chuyển giá trị theo cơ chế của tổ chức thẻ/đơn vị quyết toán. Có hệ thống quyết toán gộp hoặc ròng; một ngân hàng có thể có nhiều giao dịch mua bán thẻ trong cùng kỳ và chỉ thanh toán vị thế ròng với mạng lưới.

Do đó, không lấy tổng tiền của một giao dịch khách hàng làm số tiền settlement riêng lẻ nếu hệ thống quyết toán theo vị thế ròng. Tuy nhiên, hệ thống nội bộ vẫn phải truy vết được từng giao dịch gốc để đối soát, tính phí và xử lý tranh chấp.

## 6. Tác động đến số dư và hạn mức của chủ thẻ

### 6.1. Thẻ ghi nợ

Với thẻ ghi nợ, authorization thường làm giảm số dư khả dụng thông qua khoản giữ. Số dư sổ cái có thể chưa thay đổi cho đến khi presentment được ghi sổ. Khi giao dịch được ghi sổ, ngân hàng giảm nghĩa vụ tiền gửi khách hàng và ghi nhận nghĩa vụ thanh toán thẻ.

Ví dụ, tài khoản có số dư sổ cái 5.000.000 VND. Chủ thẻ thực hiện mua hàng 1.200.000 VND và issuer chấp thuận:

- Trước authorization: số dư sổ cái 5.000.000 VND, số dư khả dụng 5.000.000 VND.
- Sau authorization/giữ tiền: số dư sổ cái vẫn có thể là 5.000.000 VND; số dư khả dụng còn 3.800.000 VND.
- Khi presentment 1.200.000 VND được ghi sổ: số dư sổ cái còn 3.800.000 VND; khoản giữ tương ứng được tất toán, số dư khả dụng được tính lại theo các giao dịch và khoản giữ còn lại.

Nếu người bán không capture và khoản giữ hết hiệu lực, ngân hàng giải phóng 1.200.000 VND; số dư khả dụng tăng lại. Không ghi Có 1.200.000 VND như một giao dịch tiền vào nếu trước đó chỉ có khoản giữ chưa ghi sổ.

### 6.2. Thẻ tín dụng

Với thẻ tín dụng, authorization thường làm giảm hạn mức còn khả dụng; giao dịch được ghi sổ sẽ làm tăng dư nợ thẻ. Ví dụ hạn mức 50.000.000 VND, dư nợ hiện tại 10.000.000 VND, khả dụng 40.000.000 VND. Authorization 2.000.000 VND làm hạn mức khả dụng tạm thời còn 38.000.000 VND. Khi giao dịch được ghi sổ, dư nợ tăng lên 12.000.000 VND và khoản giữ được chuyển/đối chiếu theo quy tắc sản phẩm.

Nếu giao dịch bị hủy hoặc authorization hết hiệu lực, hạn mức khả dụng được phục hồi. Nếu giao dịch ghi sổ rồi mới refund, refund là một sự kiện ghi Có/điều chỉnh dư nợ riêng; không chỉ xóa giao dịch mua ban đầu.

### 6.3. Giao dịch ngoại tệ và số tiền cuối cùng

Với giao dịch khác đồng tiền tài khoản thẻ, số tiền authorization có thể được quy đổi tạm tính; số tiền presentment cuối cùng có thể khác do tỷ giá, ngày xử lý, phí chuyển đổi hoặc quy tắc mạng lưới. Issuer cần thể hiện rõ số tiền gốc, đồng tiền giao dịch, tỷ giá áp dụng, phí và số tiền ghi sổ.

Không cam kết số tiền VND cuối cùng chỉ dựa trên tỷ giá hiển thị lúc authorization nếu điều khoản cho phép áp dụng tỷ giá tại thời điểm clearing/posting. Khi có chênh lệch, phải đối chiếu dữ liệu giao dịch, đồng tiền và quy tắc quy đổi.

## 7. Phí giữa các bên

### 7.1. MDR – phí người bán trả cho acquirer

MDR (Merchant Discount Rate) là phí dịch vụ chấp nhận thẻ mà người bán phải trả theo hợp đồng. MDR có thể là tỷ lệ phần trăm, phí cố định hoặc cấu trúc kết hợp; có thể khác theo loại thẻ, loại giao dịch, kênh, quốc gia, ngành hàng, rủi ro và phương thức xác thực.

Người bán thường nhận số tiền ròng:

\[
\text{Tiền ròng người bán nhận}
= \text{Tiền giao dịch được quyết toán}
- \text{MDR}
- \text{Khoản khấu trừ hợp lệ khác}
\]

MDR là khoản phí theo hợp đồng giữa người bán và acquirer/PSP; không mặc định là khoản phí chủ thẻ phải trả. Nếu có surcharge hoặc phí khác thu từ chủ thẻ, phải tuân thủ luật, quy tắc mạng lưới và thỏa thuận riêng.

### 7.2. Interchange

Interchange là khoản phí trao đổi giữa acquirer và issuer theo quy tắc của tổ chức thẻ/mạng lưới. Trong nhiều mô hình, acquirer chịu interchange và issuer nhận khoản này; mức phí phụ thuộc loại thẻ, loại giao dịch, kênh, thị trường và điều kiện dữ liệu.

Interchange không phải MDR và cũng không nhất thiết là khoản phí hiển thị cho chủ thẻ. Acquirer cần tính interchange vào chi phí xử lý giao dịch; issuer cần đối chiếu khoản nhận theo clearing/settlement.

### 7.3. Phí tổ chức thẻ và processor

Tổ chức thẻ có thể thu assessment/network fee hoặc phí dịch vụ khác từ thành viên. Processor/gateway có thể thu phí xử lý theo hợp đồng. Các khoản này ảnh hưởng doanh thu/chi phí của issuer, acquirer hoặc PSP nhưng không được gộp nhầm với tiền gốc của giao dịch.

### 7.4. Ví dụ phí và tiền ròng người bán

Giả sử người bán có giao dịch thẻ thành công 1.000.000 VND. Hợp đồng quy định MDR 1,8%; giả sử interchange 0,7% và phí mạng lưới 0,1% để minh họa, chưa tính các chi phí khác:

- MDR: 1.000.000 × 1,8% = 18.000 VND.
- Interchange: 1.000.000 × 0,7% = 7.000 VND.
- Phí mạng lưới: 1.000.000 × 0,1% = 1.000 VND.
- Người bán nhận ròng: 1.000.000 − 18.000 = 982.000 VND.
- Phần MDR còn lại của acquirer trước các chi phí khác: 18.000 − 7.000 − 1.000 = 10.000 VND.

Các tỷ lệ trên chỉ là giả định minh họa, không phải biểu phí thị trường. Hợp đồng và quy tắc mạng lưới thực tế quyết định mức phí, bên chịu và cách quyết toán.

## 8. Bút toán minh họa tại issuer và acquirer

Tên tài khoản và thời điểm ghi sổ phụ thuộc sơ đồ kế toán của từng ngân hàng, loại thẻ và mô hình clearing. Các bút toán sau chỉ làm rõ quan hệ nghiệp vụ.

### 8.1. Issuer – thẻ ghi nợ

Giả sử giao dịch 1.000.000 VND được presentment và ghi sổ cho chủ thẻ ghi nợ. Bút toán minh họa:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 1.000.000 | |
| Phải trả thanh toán thẻ/clearing | | 1.000.000 |

Nợ tiền gửi khách hàng làm giảm nghĩa vụ tiền gửi của ngân hàng; Có phải trả clearing ghi nhận nghĩa vụ thanh toán với hệ thống thẻ. Khi settlement hoàn tất:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán thẻ/clearing | 1.000.000 | |
| Tài sản thanh toán tại ngân hàng quyết toán | | 1.000.000 |

Khoản giữ tại authorization thường được theo dõi như reservation/memo hoặc theo cơ chế nội bộ; không được tự động tạo một bút toán ghi Nợ tiền gửi đầy đủ rồi lại ghi Nợ lần nữa khi presentment.

### 8.2. Issuer – thẻ tín dụng

Với thẻ tín dụng, khi giao dịch 1.000.000 VND được ghi sổ:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải thu chủ thẻ tín dụng | 1.000.000 | |
| Phải trả thanh toán thẻ/clearing | | 1.000.000 |

Khi settlement, issuer tất toán khoản phải trả clearing bằng tài sản thanh toán. Sau đó, khoản phải thu chủ thẻ được quản lý trong sao kê và kỳ thanh toán theo hợp đồng tín dụng thẻ.

### 8.3. Acquirer – ghi nhận nghĩa vụ với người bán

Với giao dịch 1.000.000 VND đã được clearing, acquirer có thể ghi nhận:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải thu clearing/đơn vị quyết toán | 1.000.000 | |
| Phải trả người bán | | 1.000.000 |

Khi tổ chức thẻ/đơn vị quyết toán thanh toán vị thế của acquirer, giả sử tiền về ròng sau interchange 7.000 VND và phí mạng lưới 1.000 VND:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền tại ngân hàng quyết toán | 992.000 | |
| Chi phí interchange | 7.000 | |
| Chi phí mạng lưới | 1.000 | |
| Phải thu clearing/đơn vị quyết toán | | 1.000.000 |

Khi acquirer thanh toán người bán và khấu trừ MDR 18.000 VND:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả người bán | 1.000.000 | |
| Tiền tại ngân hàng quyết toán | | 982.000 |
| Thu nhập phí chấp nhận thẻ (MDR) | | 18.000 |

Theo ví dụ, acquirer nhận ròng 992.000 VND từ vị thế thẻ, trả người bán 982.000 VND và ghi nhận doanh thu MDR 18.000 VND; sau chi phí interchange 7.000 VND và network fee 1.000 VND, phần MDR còn lại trước chi phí vận hành là 10.000 VND. Thực tế có thể quyết toán gộp/ròng hoặc thu phí theo kỳ; bút toán cần theo sao kê clearing và hợp đồng của mạng lưới.

## 9. Hoàn tiền, reversal và chargeback

Các sự kiện sau giao dịch cần được phân biệt:

| Sự kiện | Ý nghĩa | Tác động điển hình |
|---|---|---|
| Void/cancel trước capture | Người bán hủy giao dịch chưa được presentment | Có thể giải phóng authorization hold; không nhất thiết có bút toán hoàn tiền |
| Authorization reversal | Thông điệp hủy/giải phóng một phần hoặc toàn bộ authorization | Giải phóng khoản giữ/hạn mức theo phản hồi và quy tắc |
| Refund | Người bán chủ động hoàn tiền sau giao dịch đã capture/ghi sổ | Tạo giao dịch hoàn riêng, ghi Có tài khoản thẻ theo trạng thái |
| Chargeback | Issuer khởi tạo tranh chấp theo yêu cầu chủ thẻ và quy tắc mạng lưới | Có thể ghi nợ lại acquirer/người bán theo quy trình tranh chấp |
| Representment | Acquirer/người bán gửi bằng chứng phản hồi chargeback | Có thể đảo kết quả tranh chấp nếu đáp ứng quy tắc |

Refund không phải lúc nào cũng làm tiền vào tài khoản ngay khi người bán bấm nút hoàn. Giao dịch hoàn có thể cần capture/clearing/settlement riêng. Chủ thẻ có thể thấy khoản hoàn đang chờ trước khi số dư sổ cái được cập nhật.

Chargeback cũng không đồng nghĩa người bán chắc chắn mất tiền cuối cùng. Acquirer và người bán có thể cung cấp chứng từ giao dịch, bằng chứng giao hàng, kết quả 3DS hoặc hồ sơ dịch vụ để phản hồi theo thời hạn. Kết quả phụ thuộc lý do tranh chấp và quy tắc mạng lưới.

## 10. Phân biệt retry authorization với hai giao dịch mua hợp lệ

Giao dịch thẻ có thể được gửi lại khi POS không nhận phản hồi, gateway timeout hoặc người bán không nhận được kết quả authorization. Cần phân biệt:

**Retry cùng một giao dịch:** cùng một ý định mua hàng và cùng lệnh thanh toán đã được tạo; lần gửi lại là để truy vấn/tiếp tục trạng thái giao dịch gốc. Các lần gửi có thể có mã thông điệp khác nhưng phải liên kết với cùng order/payment intent và dữ liệu giao dịch đã xác nhận. Không tạo thêm khoản giữ, ghi Nợ, capture, phí hoặc nghĩa vụ settlement cho cùng một giao dịch.

**Hai giao dịch mua độc lập:** chủ thẻ chủ động xác nhận hai lần mua riêng, mỗi giao dịch có bằng chứng chấp thuận riêng, có thể cùng người bán và cùng số tiền. Mỗi giao dịch được authorization/capture/clearing riêng; nếu cả hai hợp lệ, tài khoản hoặc hạn mức có thể bị tác động hai lần.

| Dấu hiệu | Retry cùng giao dịch | Hai giao dịch hợp lệ |
|---|---|---|
| Ý định mua hàng | Một đơn hàng/ý định thanh toán | Hai đơn hàng hoặc hai lần xác nhận độc lập |
| Order ID/payment intent | Cùng mã gốc | Hai mã riêng, hoặc hai xác nhận riêng được lưu |
| Authorization | Nhiều attempt có thể cùng tham chiếu một giao dịch | Mỗi giao dịch có authorization riêng |
| Khoản giữ/hạn mức | Một lần cho cùng nghĩa vụ | Mỗi giao dịch một lần |
| Capture | Một lần hoặc các capture hợp lệ theo quy tắc của cùng giao dịch | Capture riêng cho từng giao dịch |
| Ghi sổ chủ thẻ | Một lần cho cùng giao dịch | Mỗi giao dịch một lần |
| Phí/MDR | Không nhân theo số lần retry | Theo từng giao dịch theo hợp đồng |

Không kết luận giao dịch trùng chỉ vì cùng PAN/token, số tiền, người bán và thời điểm gần nhau. Cũng không kết luận hai giao dịch độc lập chỉ vì STAN hoặc mã message khác nhau; cần kiểm tra order/payment intent, bằng chứng chủ thẻ xác nhận và lịch sử authorization/capture.

### 10.1. Ví dụ POS timeout

Chủ thẻ mua hàng 600.000 VND. POS gửi authorization nhưng không nhận được phản hồi do đường truyền gián đoạn. Người bán gửi lại cùng yêu cầu theo mã giao dịch gốc; issuer đã chấp thuận lần đầu.

Kết quả đúng:

- Một giao dịch mua 600.000 VND.
- Một khoản giữ/hạn mức 600.000 VND.
- Một giao dịch capture 600.000 VND nếu người bán hoàn tất bán hàng.
- Một lần ghi sổ cho chủ thẻ.
- Các thông điệp retry được liên kết với cùng giao dịch gốc.

Nếu người bán khởi tạo một payment intent mới và chủ thẻ xác nhận mua thêm một món hàng khác 600.000 VND, đây có thể là giao dịch thứ hai hợp lệ; ngân hàng phải xử lý riêng và kiểm tra số dư/hạn mức còn lại.

### 10.2. Hai giao dịch cùng số tiền

Chủ thẻ mua hai đơn hàng riêng tại cùng cửa hàng, mỗi đơn 600.000 VND. Có hai mã đơn hàng và hai lần xác nhận. Dù cùng thẻ và cùng số tiền, hai giao dịch được xử lý riêng. Nếu issuer đã giữ 600.000 VND cho mỗi giao dịch, số dư khả dụng giảm tổng cộng 1.200.000 VND; không gộp thành một giao dịch chỉ vì dữ liệu tương tự.

## 11. Giao dịch offline, stand-in và giao dịch không rõ kết quả

Một số môi trường chấp nhận thẻ có thể hỗ trợ xử lý offline hoặc stand-in theo cấu hình và quy tắc mạng lưới. Trong stand-in, tổ chức thẻ hoặc processor có thể trả quyết định thay issuer khi issuer tạm thời không phản hồi, trong phạm vi giới hạn đã thiết lập. Quyết định stand-in không đồng nghĩa issuer đã trực tiếp kiểm tra mọi dữ liệu thời gian thực; issuer cần nhận dữ liệu sau đó và xử lý clearing/posting theo quy tắc.

Với giao dịch offline, POS có thể lưu dữ liệu để gửi sau. Điều này làm tăng rủi ro số dư/hạn mức đã thay đổi, thẻ bị khóa hoặc người bán gửi dữ liệu muộn. Ngân hàng cần quy định giới hạn, điều kiện chấp nhận và cách xử lý khi presentment không được issuer chấp nhận theo quy tắc.

Nếu timeout xảy ra sau khi issuer đã cấp phép nhưng POS/gateway không nhận được phản hồi, không được mặc định giao dịch thất bại. Cần tra cứu theo mã giao dịch gốc, RRN/STAN, authorization code, Merchant ID, thời gian và số tiền. Nếu đã có khoản giữ, không tạo khoản giữ thứ hai. Nếu đã capture hoặc ghi sổ, không gửi lại giao dịch tiền mới chỉ để nhận thông báo.

## 12. Đối soát giữa issuer, acquirer và người bán

Đối soát thẻ cần nối được:

1. **Người bán:** order ID, biên nhận, số tiền bán, capture, refund và lô gửi.
2. **Acquirer/processor:** Merchant ID, Terminal ID, authorization, capture, MDR, batch ID và số tiền phải trả người bán.
3. **Tổ chức thẻ:** mã tham chiếu, clearing, interchange, network fee, vị thế và trạng thái settlement.
4. **Issuer:** trạng thái thẻ/tài khoản, khoản giữ, presentment, bút toán chủ thẻ, phí và hoàn tiền.
5. **Ngân hàng quyết toán:** giá trị chuyển giữa thành viên, ngày giá trị và sao kê tài khoản settlement.

Các trường cần so sánh:

- Mã giao dịch gốc, RRN/STAN/ARN hoặc tham chiếu tương đương.
- Merchant ID, Terminal ID, order ID/payment intent.
- PAN/token đã masking, loại thẻ và kênh POS/e-commerce.
- Số tiền authorization, capture, clearing, refund và đồng tiền.
- Authorization code, mã phản hồi và kết quả 3DS nếu có.
- MDR, interchange, phí mạng lưới và các khoản điều chỉnh.
- Ngày giao dịch, ngày presentment, ngày giá trị và ngày settlement.
- Trạng thái ghi sổ chủ thẻ, số dư/hạn mức và tiền người bán nhận.

Đối soát phải kiểm tra cả số lượng và giá trị. Tổng clearing có thể khớp nhưng một giao dịch bị thiếu và một giao dịch khác bị gửi trùng cùng số tiền. Một lô merchant có thể khớp tổng nhưng sai Merchant ID hoặc nhầm terminal. Cần ghép từng giao dịch bằng tham chiếu và giữ ngoại lệ cho trường hợp không đủ bằng chứng.

## 13. Ngoại lệ nghiệp vụ thường gặp

| Ngoại lệ | Dấu hiệu | Xử lý nghiệp vụ |
|---|---|---|
| Issuer chấp thuận nhưng POS báo timeout | Có authorization ở issuer nhưng người bán không nhận kết quả | Tra cứu giao dịch gốc; không gửi lệnh mới trước khi biết trạng thái |
| Authorization có nhưng không capture | Có khoản giữ nhưng không có presentment | Theo dõi thời hạn; giải phóng khoản giữ theo quy tắc khi hết hiệu lực |
| Capture thấp hơn authorization | Số tiền thực tế thấp hơn số giữ | Ghi sổ số capture hợp lệ và giải phóng phần chênh |
| Capture cao hơn authorization | Presentment vượt số được cấp phép | Kiểm tra quy tắc, loại giao dịch và căn cứ điều chỉnh; không tự chấp nhận mọi chênh lệch |
| Presentment trễ | Người bán gửi clearing sau thời hạn | Xử lý theo quy tắc mạng lưới; xác định tác động lên chủ thẻ và quyền tranh chấp |
| Ghi Nợ thẻ nhưng người bán chưa nhận tiền | Issuer đã post nhưng merchant settlement còn chờ | Đối chiếu clearing/settlement; không ghi Nợ lại chủ thẻ |
| Người bán nhận tiền thiếu | MDR/phí/reserve hoặc giao dịch bị điều chỉnh | Đối chiếu hợp đồng, báo cáo settlement và khoản khấu trừ |
| Refund chưa vào tài khoản | Người bán đã tạo refund nhưng clearing/posting chưa hoàn tất | Tra cứu mã refund, trạng thái và ngày giá trị |
| Chargeback | Chủ thẻ tranh chấp giao dịch | Xử lý theo reason code, thời hạn và chứng từ của các bên |
| Giao dịch trùng | Nhiều authorization/capture/posting tương tự | Phân biệt retry với hai giao dịch có xác nhận riêng; hoàn/điều chỉnh theo kết quả |

## 14. Quyền và trách nhiệm khi có tranh chấp

Trách nhiệm không chỉ dựa trên việc giao dịch đã được chấp thuận hay chưa. Cần xem xét:

- Giao dịch card-present hay card-not-present.
- Dữ liệu chip/contactless/token/3DS và bằng chứng xác thực có hợp lệ không.
- Chủ thẻ có xác nhận giao dịch hay không.
- Người bán có chứng từ bán hàng, giao hàng hoặc cung cấp dịch vụ không.
- Số tiền capture có khớp với authorization và thỏa thuận không.
- Giao dịch có bị gửi trùng, ghi sổ trùng hoặc hoàn chưa đúng không.
- Quy tắc chargeback và thời hạn của tổ chức thẻ.

Issuer tiếp nhận khiếu nại của chủ thẻ và quyết định bước xử lý theo quy tắc. Acquirer làm việc với người bán, thu thập chứng từ và phản hồi. Người bán cung cấp hóa đơn, bằng chứng giao hàng/dịch vụ, chính sách hoàn/hủy và dữ liệu đơn hàng. Tổ chức thẻ điều phối quy trình theo quy tắc; kết quả cuối phụ thuộc chứng cứ và điều kiện áp dụng.

Không kết luận người bán chịu trách nhiệm chỉ vì giao dịch trực tuyến; cũng không kết luận issuer phải hoàn tiền ngay chỉ vì chủ thẻ không nhận ra tên hiển thị. Cần xác minh dữ liệu merchant descriptor, order, thời gian, địa điểm, người sử dụng thẻ và chứng từ.

## 15. Yêu cầu khi tải cao

Trong dịp khuyến mại, giờ ăn uống, bán vé hoặc ngày thanh toán định kỳ, lưu lượng authorization/capture có thể tăng mạnh. Yêu cầu nghiệp vụ cần xác định:

- **Độ trễ authorization:** đo thời gian từ POS/gateway gửi yêu cầu đến khi có phản hồi issuer; theo dõi SLA, p95/p99, tỷ lệ timeout, tỷ lệ từ chối kỹ thuật và giao dịch pending.
- **Tính đúng số dư/hạn mức:** một authorization chỉ giữ tiền hoặc giảm hạn mức một lần; retry không tạo reservation thứ hai; hai giao dịch mua độc lập vẫn kiểm tra trên số dư/hạn mức đã cập nhật.
- **Đồng bộ trạng thái:** POS, gateway, acquirer và issuer phải có khả năng tra cứu cùng giao dịch gốc; trạng thái timeout không được chuyển thành thất bại cuối nếu issuer đã chấp thuận.
- **Capture/clearing:** lô capture phải đối chiếu với authorization và giao dịch đã hoàn tất; không gửi capture trùng khi gửi lại batch.
- **Tính chính xác phí:** MDR, interchange và network fee phải tính trên giao dịch đủ điều kiện, không nhân theo số lần truyền.
- **Kết quả chưa rõ:** tra cứu authorization, capture, clearing, settlement và bút toán trước khi giải phóng khoản giữ, ghi Nợ lại hoặc tạo giao dịch mới.
- **Đối soát:** theo dõi số lượng, tổng tiền, phí, refund, chargeback và tuổi giao dịch chờ theo từng issuer/acquirer/merchant.

SLA phải nêu rõ điểm bắt đầu/kết thúc và trạng thái được tính là hoàn tất. Thời gian phản hồi của POS không phải thời gian settlement cho người bán. Dù tải cao, issuer phải bảo đảm không giữ/ghi Nợ trùng; acquirer phải bảo đảm không thanh toán người bán hai lần; các bên phải truy vết được giao dịch chưa rõ kết quả.

## 16. Ví dụ tổng hợp một giao dịch POS

Chủ thẻ dùng thẻ ghi nợ mua hàng 1.000.000 VND tại Merchant M. Acquirer A thu MDR 1,8%. Giả sử interchange 0,7% và phí mạng lưới 0,1% chỉ để minh họa; bỏ qua thuế và các chi phí khác.

**Luồng xử lý:**

1. Chủ thẻ chạm thẻ tại POS và xác nhận giao dịch 1.000.000 VND.
2. POS gửi authorization qua acquirer và tổ chức thẻ đến issuer.
3. Issuer kiểm tra thẻ, tài khoản, số dư khả dụng và chấp thuận.
4. Tài khoản chủ thẻ có thể bị giữ 1.000.000 VND; số dư khả dụng giảm tương ứng.
5. Người bán hoàn tất bán hàng và gửi capture 1.000.000 VND.
6. Acquirer gửi clearing; issuer ghi sổ giao dịch và giảm tiền gửi khách hàng.
7. Tổ chức thẻ/đơn vị quyết toán xác định nghĩa vụ giữa issuer và acquirer.
8. Acquirer thanh toán người bán 982.000 VND sau khi khấu trừ MDR 18.000 VND.

**Tác động issuer:** tài khoản tiền gửi khách hàng giảm 1.000.000 VND khi giao dịch được ghi sổ; nghĩa vụ thanh toán clearing tăng rồi được tất toán khi settlement.

**Tác động acquirer/người bán:**

| Thành phần | Số tiền |
|---|---:|
| Giá trị giao dịch gộp | 1.000.000 VND |
| MDR 1,8% | 18.000 VND |
| Tiền ròng người bán nhận | 982.000 VND |
| Interchange giả định 0,7% | 7.000 VND |
| Network fee giả định 0,1% | 1.000 VND |
| MDR còn lại trước chi phí khác | 10.000 VND |

Nếu POS timeout sau khi issuer đã chấp thuận, lần gửi lại phải tra cứu authorization gốc và không tạo thêm khoản giữ 1.000.000 VND. Nếu chủ thẻ thực hiện thêm một giao dịch mua độc lập 1.000.000 VND với xác nhận riêng, issuer có thể giữ thêm 1.000.000 VND và xử lý hai giao dịch riêng.

## 17. Tiêu chí nghiệm thu nghiệp vụ

Quy trình giao dịch thẻ tại POS và trực tuyến được nghiệm thu khi đáp ứng:

1. **Nhận diện đủ các bên:** xác định chủ thẻ/chủ tài khoản, merchant, issuer, acquirer, scheme, processor, gateway/PSP, ACS và đơn vị quyết toán khi có.
2. **Phân định trách nhiệm:** xác định rõ bên tiếp nhận chỉ thị, bên cấp phép, bên capture, bên clearing/settlement, bên ghi sổ và bên trả tiền cho merchant.
3. **Phân biệt POS và e-commerce:** lưu đúng kênh card-present/card-not-present, merchant/terminal/order và dữ liệu xác thực tương ứng.
4. **Authorization rõ ràng:** lưu số tiền, đồng tiền, mã phản hồi, authorization code, thời điểm, issuer và tham chiếu giao dịch.
5. **3DS được theo dõi riêng:** lưu kết quả xác thực và tham chiếu 3DS; không coi kết quả 3DS là bằng chứng authorization hoặc settlement.
6. **Quản lý khoản giữ/hạn mức:** authorization chấp thuận làm giảm số dư khả dụng/hạn mức theo chính sách; reversal/expiry giải phóng đúng phần chưa capture.
7. **Capture chính xác:** số tiền capture liên kết với authorization/order; chênh lệch, partial capture và nhiều capture chỉ được chấp nhận theo quy tắc.
8. **Clearing/settlement khớp:** dữ liệu presentment, nghĩa vụ, phí, vị thế và tiền quyết toán được đối chiếu; vẫn truy vết từng giao dịch khi settlement ròng.
9. **Ghi sổ issuer đúng:** thẻ ghi nợ giảm tiền gửi một lần; thẻ tín dụng tăng dư nợ một lần; khoản giữ không bị ghi Nợ trùng khi presentment.
10. **Thanh toán merchant đúng:** tiền gộp, MDR, reserve/điều chỉnh và tiền ròng người bán nhận khớp hợp đồng và sao kê.
11. **Phí tách biệt:** MDR, interchange, network fee, processor fee và phí chủ thẻ (nếu có) có bên chịu, căn cứ và bút toán riêng.
12. **Refund/reversal/chargeback rõ:** mỗi sự kiện liên kết giao dịch gốc, có trạng thái, số tiền, lý do, chứng từ và bút toán; không xóa lịch sử.
13. **Phân biệt retry với hai giao dịch:** retry cùng order/payment intent không tạo thêm khoản giữ, capture, ghi sổ hoặc phí; hai lần mua độc lập có xác nhận riêng được xử lý riêng.
14. **Xử lý timeout:** tra cứu theo mã giao dịch gốc, RRN/STAN/ARN hoặc tham chiếu phù hợp; không tạo giao dịch mới hoặc giải phóng tiền khi kết quả chưa rõ.
15. **Đối soát đầy đủ:** đối chiếu merchant, acquirer, scheme, issuer và ngân hàng quyết toán theo số lượng, giá trị, đồng tiền, ngày giá trị, phí và trạng thái.
16. **Đáp ứng SLA tải cao:** đo được độ trễ authorization/capture/settlement theo SLA, p95/p99 và tỷ lệ timeout; không phát sinh ghi Nợ, giữ tiền, capture hoặc thanh toán merchant trùng.
17. **Có lịch sử kiểm toán:** lưu dữ liệu đã masking/token hóa, mã tham chiếu, người bán, kênh, xác thực, trạng thái, phí, bút toán, hoàn tiền, tranh chấp và người xử lý.

## 18. Kết luận

Giao dịch thẻ tại POS và trực tuyến có nhiều bên tham gia với trách nhiệm khác nhau. Chủ thẻ khởi tạo và xác nhận giao dịch; người bán cung cấp hàng hóa/dịch vụ; acquirer phục vụ người bán và gửi dữ liệu; tổ chức thẻ định tuyến, quy định clearing và tranh chấp; issuer cấp phép và quản lý tài khoản/hạn mức; processor, gateway và ACS hỗ trợ xử lý theo hợp đồng.

Khi phân tích, phải tách authorization, capture, clearing, settlement và ghi sổ. Authorization có thể chỉ làm giảm số dư khả dụng hoặc hạn mức; presentment mới là căn cứ ghi sổ theo quy tắc sản phẩm; settlement giữa các thành viên khác với khoản tiền ròng acquirer trả cho người bán. Retry cùng giao dịch chỉ tạo một tác động kinh tế, trong khi hai lần mua độc lập có thể cùng làm giảm số dư/hạn mức hai lần. Khi timeout hoặc tải cao, các bên phải truy vấn mã gốc và đối soát thông điệp, bút toán, clearing, settlement trước khi gửi lại, hoàn tiền hoặc giải phóng khoản giữ.
