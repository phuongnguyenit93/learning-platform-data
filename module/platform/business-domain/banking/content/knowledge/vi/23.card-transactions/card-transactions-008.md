# Thanh toán khác đồng tiền và chênh lệch giữa các thời điểm

Khi chủ thẻ thanh toán ở nước ngoài hoặc tại đơn vị chấp nhận thẻ thu bằng đồng tiền khác đồng tiền tài khoản thẻ, số tiền khách hàng nhìn thấy lúc cấp phép có thể khác số tiền cuối cùng được ghi sổ. Chênh lệch có thể phát sinh do tỷ giá được áp dụng ở các mốc khác nhau, phí chuyển đổi ngoại tệ, cách làm tròn, tiền boa/điều chỉnh của đơn vị chấp nhận thẻ hoặc thời điểm giao dịch được gửi bù trừ.

Ngân hàng phải giải thích được **đồng tiền nào được dùng ở từng chặng, tỷ giá lấy tại mốc nào, khoản giữ chỗ ban đầu là bao nhiêu, số tiền quyết toán cuối cùng là bao nhiêu và phí nào được cộng thêm**. Không được xem số tiền hiển thị ở trạng thái chờ là số tiền cuối cùng chắc chắn bị ghi Nợ. Cũng không được coi chênh lệch do tỷ giá hoặc phí là một giao dịch thứ hai nếu đó là phần điều chỉnh hợp lệ của giao dịch gốc.

Bài này tập trung vào thanh toán thẻ khác đồng tiền và chênh lệch giữa thời điểm cấp phép, bù trừ, quyết toán và ghi sổ. Nội dung làm rõ đồng tiền giao dịch, đồng tiền thanh toán của chủ thẻ và đồng tiền quyết toán; tỷ giá, phí, DCC, giữ chỗ, điều chỉnh và hoàn trả; cách phân biệt gửi lại một giao dịch với hai giao dịch hợp lệ cùng trừ tiền; cùng yêu cầu tải cao và đối soát. Tỷ giá và ngày áp dụng thực tế phải theo quy tắc tổ chức thẻ, hợp đồng phát hành thẻ, biểu phí và điều khoản sản phẩm của ngân hàng.

## 1. Ba đồng tiền cần phân biệt

Một giao dịch thẻ quốc tế có thể đi qua ba đồng tiền khác nhau. Nếu không tách riêng, ngân hàng dễ tính sai số tiền ghi Nợ hoặc giải thích nhầm chênh lệch.

| Đồng tiền | Ý nghĩa | Ví dụ |
|---|---|---|
| Đồng tiền giao dịch (transaction currency) | Đồng tiền đơn vị chấp nhận thẻ báo giá và yêu cầu thanh toán. | Khách mua hàng tại Pháp, hóa đơn là 100 EUR. |
| Đồng tiền thanh toán của chủ thẻ (cardholder billing currency) | Đồng tiền mà ngân hàng phát hành ghi Nợ tài khoản hoặc ghi dư nợ thẻ. | Tài khoản thanh toán/thẻ tín dụng của khách hàng bằng VND. |
| Đồng tiền quyết toán (settlement currency) | Đồng tiền dùng để quyết toán giữa các thành viên trong mạng lưới thẻ hoặc giữa các bên theo thỏa thuận. | Tổ chức thẻ quyết toán cho ngân hàng phát hành bằng USD. |

Đồng tiền giao dịch có thể là EUR, đồng tiền quyết toán là USD và đồng tiền tài khoản chủ thẻ là VND. Khi đó có thể có hai bước quy đổi: EUR sang USD theo quy tắc mạng lưới, sau đó USD sang VND theo quy tắc ngân hàng phát hành. Một số tuyến hoặc sản phẩm có thể sử dụng cấu trúc khác; phải lấy đúng dữ liệu thực tế trong clearing và settlement.

### 1.1. Không lấy đồng tiền quyết toán làm đồng tiền chủ thẻ

Nếu tổ chức thẻ quyết toán bằng USD, điều đó không có nghĩa tài khoản khách hàng phải bị ghi Nợ bằng USD. Ngân hàng phát hành phải xác định đồng tiền thanh toán của sản phẩm thẻ và quy tắc chuyển đổi tương ứng.

### 1.2. Thẻ đa tiền tệ

Một số sản phẩm liên kết thẻ với nhiều tài khoản tiền tệ. Khi giao dịch bằng EUR, sản phẩm có thể ưu tiên trừ tài khoản EUR nếu đáp ứng điều kiện, hoặc quy đổi từ một tài khoản khác theo thứ tự nguồn tiền đã công bố. Cần xác định:

- Danh sách đồng tiền được hỗ trợ.
- Thứ tự ưu tiên tài khoản nguồn.
- Điều kiện chọn tài khoản khi số dư không đủ.
- Có cho phép chia một giao dịch qua nhiều tài khoản hay không.
- Tỷ giá và phí áp dụng cho từng nguồn tiền.
- Cách hiển thị số dư và bút toán khi đổi nguồn.

Không tự suy luận rằng có tài khoản EUR thì giao dịch chắc chắn trừ EUR. Phải xét cấu hình sản phẩm, trạng thái tài khoản, số dư khả dụng và quy tắc định tuyến.

## 2. Các bên và vai trò trong giao dịch ngoại tệ

| Chủ thể | Vai trò | Dữ liệu quan trọng |
|---|---|---|
| Chủ thẻ | Thực hiện hoặc cho phép thanh toán. | Thẻ/tài khoản, đồng tiền thanh toán, hạn mức và xác thực. |
| Đơn vị chấp nhận thẻ (merchant) | Bán hàng và gửi yêu cầu cấp phép/clearing. | Đồng tiền giao dịch, số tiền, mã đơn hàng và dữ liệu giao dịch. |
| Ngân hàng thanh toán (acquirer) | Tiếp nhận giao dịch từ merchant và gửi qua mạng lưới thẻ. | Mã merchant, mã terminal, dữ liệu cấp phép và presentment. |
| Tổ chức thẻ/network | Định tuyến, áp dụng quy tắc chuyển đổi/clearing và quyết toán. | Tỷ giá theo quy tắc, ngày xử lý, đồng tiền quyết toán và mã tham chiếu. |
| Ngân hàng phát hành (issuer) | Cấp phép, giữ chỗ, ghi Nợ hoặc ghi dư nợ, thu phí và tra soát. | Tài khoản chủ thẻ, tỷ giá áp dụng, bút toán, phí và hạn mức. |
| Đơn vị cung cấp DCC | Có thể đưa ra lựa chọn thanh toán bằng đồng tiền của chủ thẻ tại điểm bán. | Tỷ giá DCC, phần chênh/markup, lựa chọn của chủ thẻ và bằng chứng đồng ý. |

Ngân hàng phát hành thường không tự quyết định tỷ giá ở mọi chặng. Có giao dịch sử dụng tỷ giá do tổ chức thẻ quy định, có giao dịch dùng tỷ giá ngân hàng theo điều khoản, và có giao dịch DCC do đơn vị chấp nhận thẻ/nhà cung cấp DCC đưa ra. Hồ sơ phải chỉ ra nguồn tỷ giá cụ thể.

## 3. Các mốc thời gian trong vòng đời giao dịch thẻ

Một giao dịch thẻ có thể trải qua nhiều mốc. Tỷ giá và số tiền cuối có thể được xác định ở một mốc sau thời điểm chủ thẻ chạm thẻ hoặc nhập PIN.

~~~mermaid
sequenceDiagram
    participant H as Chủ thẻ
    participant M as Merchant
    participant A as Acquirer
    participant N as Tổ chức thẻ
    participant I as Issuer
    H->>M: Mua hàng bằng đồng tiền giao dịch
    M->>A: Gửi yêu cầu cấp phép
    A->>N: Định tuyến yêu cầu
    N->>I: Chuyển yêu cầu cấp phép
    I->>I: Kiểm tra thẻ, số dư/hạn mức và rủi ro
    I-->>N: Chấp thuận hoặc từ chối
    N-->>A: Trả kết quả cấp phép
    A-->>M: Trả kết quả
    M-->>H: Hiển thị kết quả mua hàng
    Note over M,I: Merchant gửi dữ liệu clearing sau đó
    M->>A: Presentment/clearing
    A->>N: Gửi giao dịch bù trừ
    N->>I: Gửi dữ liệu tài chính cuối
    I->>I: Tính số tiền chủ thẻ và ghi sổ
    N->>A: Quyết toán theo lịch
~~~

| Mốc | Ý nghĩa nghiệp vụ | Tác động tiền và tỷ giá |
|---|---|---|
| Thời điểm mua hàng | Chủ thẻ đồng ý mua hàng bằng đồng tiền merchant báo giá. | Ghi nhận số tiền và đồng tiền gốc của giao dịch. |
| Thời điểm cấp phép (authorization) | Issuer kiểm tra điều kiện và phản hồi chấp thuận/từ chối. | Có thể tạo giữ chỗ dựa trên tỷ giá ước tính hoặc quy tắc tại thời điểm này. |
| Thời điểm merchant hoàn tất giao dịch | Merchant chốt số tiền cần thu, có thể sau khi giao hàng/dịch vụ. | Số tiền có thể thay đổi hợp lệ do tiền boa, điều chỉnh hoặc số lượng thực tế. |
| Thời điểm clearing/presentment | Merchant/acquirer gửi dữ liệu tài chính để yêu cầu thanh toán. | Số tiền cuối và dữ liệu quy đổi được xác định theo quy tắc tuyến. |
| Thời điểm settlement | Các thành viên quyết toán nghĩa vụ tiền. | Tiền được chuyển giữa các bên theo đồng tiền quyết toán và ngày giá trị. |
| Thời điểm issuer ghi sổ | Ngân hàng phát hành ghi Nợ tài khoản hoặc tăng dư nợ thẻ. | Chủ thẻ thấy giao dịch đã hạch toán, có thể khác số tiền đang chờ. |
| Thời điểm sao kê/hiển thị | Kênh ngân hàng cập nhật giao dịch cho khách hàng. | Có thể chậm hơn bút toán sổ cái hoặc hiển thị pending trước posted. |

Không mặc định ngày cấp phép, ngày clearing, ngày settlement và ngày ghi sổ là một ngày. Mỗi ngày có thể khác do múi giờ, ngày nghỉ, giờ cắt, lịch xử lý của merchant/acquirer/network và lịch hạch toán của issuer.

## 4. Tỷ giá áp dụng ở từng mốc

Điều khoản sản phẩm phải chỉ rõ nguồn tỷ giá và ngày áp dụng. Tỷ giá ở màn hình cấp phép có thể chỉ là ước tính để giữ chỗ; tỷ giá cuối có thể được xác định khi giao dịch được xử lý tài chính.

| Trường hợp | Nguồn tỷ giá có thể áp dụng | Điều cần lưu |
|---|---|---|
| Chuyển đổi qua tổ chức thẻ | Tỷ giá theo quy tắc của tổ chức thẻ tại ngày/mốc quy định. | Tổ chức thẻ, ngày áp dụng, đồng tiền đầu/cuối và tỷ giá. |
| Chuyển đổi tại ngân hàng phát hành | Tỷ giá ngân hàng theo điều khoản thẻ. | Loại tỷ giá, thời điểm chốt, bảng tỷ giá/phiên bản và quy tắc làm tròn. |
| DCC tại điểm bán | Tỷ giá do merchant hoặc nhà cung cấp DCC cung cấp. | Tỷ giá hiển thị, markup, đồng tiền được chọn và bằng chứng đồng ý. |
| Giao dịch qua nhiều đồng tiền trung gian | Có thể có nhiều lần chuyển đổi theo tuyến. | Từng cặp đồng tiền, tỷ giá và khoản phí ở mỗi chặng. |
| Hoàn tiền ngoại tệ | Theo quy tắc hoàn/điều chỉnh của mạng lưới và issuer. | Số tiền gốc, đồng tiền hoàn, ngày xử lý và tỷ giá/giá trị ghi Có. |

### 4.1. Tỷ giá tại cấp phép và tỷ giá khi ghi sổ

Giả sử chủ thẻ mua hàng 100 EUR. Khi cấp phép, issuer dùng tỷ giá ước tính 27.000 VND/EUR để giữ chỗ 2.700.000 VND. Merchant gửi clearing sau đó; theo điều khoản giả định, giao dịch được quy đổi ở tỷ giá 27.300 VND/EUR tại ngày xử lý clearing. Số tiền gốc cuối là 2.730.000 VND trước phí.

Chênh lệch 30.000 VND giữa khoản giữ chỗ và tiền gốc cuối là do tỷ giá khác nhau, không phải một giao dịch mua hàng thứ hai. Khi ghi sổ, issuer phải tất toán khoản giữ chỗ và ghi nhận số tiền cuối theo chính sách.

### 4.2. Không mặc định ngày tỷ giá là ngày chủ thẻ mua

Tùy quy tắc tuyến, tỷ giá có thể căn cứ vào ngày giao dịch được xử lý/clearing hoặc một mốc khác được công bố. Merchant có thể gửi presentment muộn. Nếu tỷ giá thay đổi giữa ngày mua và ngày xử lý, số tiền cuối có thể tăng hoặc giảm.

Ngân hàng cần giải thích mốc tỷ giá bằng điều khoản sản phẩm và dữ liệu của giao dịch, không dùng tỷ giá niêm yết hiện tại để tính ngược một giao dịch đã ghi sổ.

### 4.3. Làm tròn và độ chính xác

Khi quy đổi, cần xác định:

- Độ chính xác của tỷ giá lưu trong hồ sơ.
- Số chữ số thập phân của đồng tiền đích.
- Quy tắc làm tròn ở từng chặng.
- Làm tròn trước hay sau khi cộng phí.
- Có làm tròn ở cấp từng giao dịch hay tổng lô.
- Cách xử lý phần lẻ khi có nhiều giao dịch cùng clearing.

Không làm tròn tỷ giá quá sớm hoặc cộng phí vào số tiền gốc khi chưa xác định quy tắc. Sai lệch nhỏ ở nhiều giao dịch có thể tạo chênh lệch đáng kể khi đối soát theo lô.

## 5. Phí chuyển đổi ngoại tệ và các khoản phí khác

Phí chuyển đổi ngoại tệ thường được xác định theo biểu phí thẻ và có thể tính trên số tiền sau quy đổi. Cần tách phí ngân hàng phát hành, markup DCC và các khoản phí khác.

| Khoản | Bên có thể áp dụng | Cách xác định |
|---|---|---|
| Phí giao dịch ngoại tệ của issuer | Ngân hàng phát hành | Tỷ lệ hoặc số tiền cố định theo biểu phí thẻ. |
| Phí/markup chuyển đổi của tổ chức thẻ | Theo quy tắc mạng lưới và hợp đồng thành viên | Phụ thuộc tuyến và đồng tiền. |
| Markup DCC | Merchant/nhà cung cấp DCC | Chênh lệch trong tỷ giá DCC đã hiển thị cho chủ thẻ. |
| Phí giao dịch quốc tế | Ngân hàng phát hành hoặc bên liên quan | Theo điều khoản, có thể khác phí chuyển đổi. |
| Phí rút tiền mặt | Ngân hàng phát hành/ATM | Theo sản phẩm rút tiền, tách khỏi phí mua hàng. |
| Phí xử lý/điều chỉnh | Theo quy định sản phẩm và sự kiện | Chỉ thu khi có căn cứ, không phát sinh do retry kỹ thuật. |

### 5.1. Ví dụ tính số tiền ghi Nợ

Giả sử:

- Giá trị mua hàng: 100 EUR.
- Tỷ giá cuối theo quy tắc ví dụ: 27.300 VND/EUR.
- Phí giao dịch ngoại tệ issuer: 1% trên số tiền sau quy đổi.
- Không có phí DCC hoặc phí khác.

Tính:

| Thành phần | Cách tính | Số tiền |
|---|---:|---:|
| Giá trị gốc quy đổi | 100 × 27.300 | 2.730.000 VND |
| Phí ngoại tệ | 2.730.000 × 1% | 27.300 VND |
| Tổng ghi Nợ | 2.730.000 + 27.300 | 2.757.300 VND |

Tỷ giá và tỷ lệ phí chỉ là dữ liệu giả định để minh họa. Giao dịch thực tế phải dùng biểu phí và tỷ giá đúng ngày/mốc của sản phẩm.

### 5.2. Phí không được thu lặp khi có nhiều thông điệp

Nếu một giao dịch được gửi lại do timeout, ngân hàng không thu phí chuyển đổi hoặc phí giao dịch lần thứ hai cho cùng giao dịch gốc. Nếu có hai giao dịch mua hàng hợp lệ riêng, mỗi giao dịch có thể phát sinh phí riêng theo biểu phí.

## 6. DCC: thanh toán bằng đồng tiền của chủ thẻ tại điểm bán

DCC (Dynamic Currency Conversion) cho phép merchant hoặc nhà cung cấp dịch vụ đưa ra lựa chọn thanh toán bằng đồng tiền quen thuộc của chủ thẻ thay vì đồng tiền địa phương của merchant.

Ví dụ chủ thẻ có tài khoản VND mua hàng tại Nhật Bản. Merchant có thể đề nghị:

- Thanh toán bằng JPY: giao dịch giữ đồng tiền địa phương, issuer/network áp dụng quy tắc chuyển đổi theo thẻ.
- Thanh toán bằng VND qua DCC: merchant/DCC hiển thị số VND và tỷ giá của họ, chủ thẻ chọn chấp nhận.

### 6.1. Yêu cầu minh bạch khi chọn DCC

Trước khi chủ thẻ xác nhận, màn hình/biên lai cần thể hiện rõ:

- Số tiền bằng đồng tiền địa phương.
- Số tiền bằng đồng tiền DCC.
- Đồng tiền được chọn để thanh toán.
- Tỷ giá áp dụng.
- Markup/phí chuyển đổi nếu được yêu cầu hiển thị.
- Thông tin chủ thẻ đã chọn đồng tiền nào.

Không được tự động chọn DCC hoặc chuyển đổi mà không có sự đồng ý hợp lệ theo quy tắc áp dụng.

### 6.2. Tránh chuyển đổi hai lần

Nếu chủ thẻ đã chọn DCC bằng VND, issuer cần nhận diện đúng đồng tiền giao dịch đã được chuyển đổi tại điểm bán. Không áp dụng thêm một lần chuyển đổi như thể giao dịch vẫn là JPY, trừ khi dữ liệu clearing cho thấy cấu trúc tiền tệ khác theo quy tắc. Cần kiểm tra đồng tiền transaction và đồng tiền billing thực tế trong thông điệp.

### 6.3. So sánh hai lựa chọn

| Tiêu chí | Thanh toán bằng đồng tiền địa phương | Thanh toán qua DCC |
|---|---|---|
| Đồng tiền giao dịch | JPY/EUR/USD tùy nơi mua | Đồng tiền được DCC báo, ví dụ VND |
| Nguồn tỷ giá | Theo quy tắc network/issuer | Merchant/nhà cung cấp DCC |
| Phí/markup | Có thể có phí ngoại tệ issuer | Có markup trong tỷ giá DCC và có thể còn phí khác theo sản phẩm |
| Rủi ro chênh lệch | Có thể thay đổi giữa cấp phép và clearing | Số tiền DCC được xác định theo lựa chọn/tỷ giá tại điểm bán, nhưng vẫn cần kiểm tra cách issuer xử lý |
| Bằng chứng | Đồng tiền địa phương và dữ liệu quy đổi sau đó | Biên lai thể hiện lựa chọn DCC và tỷ giá |

Ngân hàng cần giải thích đúng khoản nào do DCC, khoản nào do biểu phí issuer. Không gọi markup DCC là phí issuer nếu ngân hàng không thu khoản đó.

## 7. Giữ chỗ và số dư khả dụng khi giao dịch ngoại tệ

Ở thời điểm cấp phép, ngân hàng có thể giữ chỗ theo số tiền quy đổi ước tính. Với thẻ ghi nợ, giữ chỗ làm giảm số dư khả dụng. Với thẻ tín dụng, giữ chỗ làm giảm hạn mức tín dụng còn có thể sử dụng. Số dư sổ cái hoặc dư nợ đã hạch toán có thể chưa thay đổi cho đến khi giao dịch được ghi sổ.

### 7.1. Ví dụ pending và posted khác nhau

Giả sử khách mua hàng 100 EUR:

- Tại cấp phép: tỷ giá 27.000 VND/EUR, giữ chỗ 2.700.000 VND.
- Khi clearing: tỷ giá cuối 27.300 VND/EUR, số tiền gốc là 2.730.000 VND.
- Phí ngoại tệ 1%: 27.300 VND.
- Tổng ghi Nợ cuối: 2.757.300 VND.

| Chỉ tiêu | Khi cấp phép | Khi ghi sổ cuối |
|---|---:|---:|
| Số tiền giao dịch quy đổi | 2.700.000 | 2.730.000 |
| Phí | Có thể giữ thêm theo chính sách hoặc chưa xác định | 27.300 |
| Khoản giữ chỗ | 2.700.000 hoặc mức dự phòng theo sản phẩm | Được tất toán |
| Ghi Nợ sổ cái | Chưa có | 2.757.300 |
| Chênh lệch so với giữ chỗ gốc | — | +57.300 |

Khi posted, ngân hàng phải giải phóng khoản giữ chỗ cũ và ghi nhận số tiền cuối. Không giữ nguyên 2.700.000 đồng rồi trừ thêm 2.757.300 đồng, vì như vậy cùng giao dịch bị tính hai lần vào khả dụng.

### 7.2. Giữ chỗ có thể bao gồm khoản dự phòng

Một số loại giao dịch như khách sạn, thuê xe, nhà hàng hoặc giao dịch có tiền boa có thể sử dụng số tiền cấp phép ước tính hoặc khoản dự phòng. Chính sách phải xác định cách điều chỉnh giữ chỗ khi số tiền cuối cao hơn hoặc thấp hơn.

Nếu số tiền cuối vượt số tiền đã giữ, ngân hàng cần kiểm tra điều kiện cấp phép bổ sung, hạn mức và quy tắc clearing. Không tự động chấp nhận mọi khoản vượt chỉ vì merchant đã gửi presentment.

### 7.3. Giữ chỗ hết hạn nhưng clearing đến muộn

Giữ chỗ có thể hết hạn trước khi merchant gửi clearing. Khi đó, số dư khả dụng có thể được phục hồi dù nghĩa vụ thanh toán chưa chắc đã kết thúc. Nếu clearing đến sau, ngân hàng phải xử lý theo quy tắc giao dịch muộn và điều khoản thẻ; không ghi nhận như một giao dịch mua mới không liên quan.

Nếu tài khoản không đủ tiền khi clearing đến, xử lý theo chính sách sản phẩm, thấu chi/hạn mức và nghĩa vụ của chủ thẻ. Không âm thầm tạo khoản vay hoặc vượt hạn mức nếu không có căn cứ.

## 8. Vì sao số tiền cuối khác số tiền cấp phép

| Nguyên nhân | Mô tả | Cách kiểm tra |
|---|---|---|
| Tỷ giá thay đổi | Tỷ giá ở mốc cấp phép khác mốc clearing/ghi sổ. | So sánh đồng tiền, nguồn tỷ giá và ngày áp dụng. |
| Phí ngoại tệ | Issuer thu phí theo tỷ lệ hoặc số tiền cố định. | Kiểm tra biểu phí và mã phí. |
| DCC | Merchant chuyển đổi tại điểm bán theo tỷ giá đã chọn. | Kiểm tra biên lai, đồng tiền transaction và tỷ giá DCC. |
| Tiền boa | Nhà hàng có thể hoàn tất số tiền sau khi khách ký hóa đơn. | Đối chiếu số tiền cấp phép và presentment cuối. |
| Tiền cọc/khách sạn/thuê xe | Số tiền cấp phép ban đầu là ước tính; merchant gửi số tiền cuối sau khi trả phòng/trả xe. | Kiểm tra loại giao dịch, điều chỉnh và chứng từ. |
| Giao dịch từng phần | Merchant gửi nhiều lần presentment hợp lệ trong phạm vi một lần cấp phép hoặc thỏa thuận. | Đối chiếu số tiền từng phần và tổng được phép thu. |
| Hủy một phần | Merchant giảm số tiền sau khi cấp phép. | Kiểm tra reversal/adjustment và số tiền cuối. |
| Clearing muộn | Merchant gửi dữ liệu tài chính sau nhiều ngày. | Kiểm tra ngày giao dịch, ngày presentment và quy tắc tỷ giá. |
| Sai dữ liệu hoặc presentment trùng | Một giao dịch bị gửi lặp hoặc số tiền không đúng. | Kiểm tra mã tham chiếu, dữ liệu merchant và lịch sử clearing. |

Không phải mọi chênh lệch đều là lỗi. Ngân hàng phải phân loại chênh lệch do tỷ giá, phí, điều chỉnh hợp lệ hay ghi nhận trùng.

## 9. Hủy cấp phép, reversal, refund và chargeback

Các thao tác này có ý nghĩa khác nhau và tác động số dư khác nhau.

| Nghiệp vụ | Thời điểm | Tác động |
|---|---|---|
| Authorization reversal | Sau khi cấp phép nhưng trước khi giao dịch được ghi sổ cuối, theo quy tắc tuyến. | Giải phóng toàn bộ/một phần khoản giữ chỗ. |
| Void/hủy tại merchant | Merchant hủy giao dịch trước presentment hoặc gửi reversal. | Ngân hàng xử lý giải phóng giữ chỗ khi nhận được thông điệp hợp lệ. |
| Refund/credit | Sau khi giao dịch gốc đã được ghi sổ. | Ghi Có/giảm dư nợ bằng một giao dịch hoàn tiền riêng, có liên kết giao dịch gốc. |
| Chargeback/dispute | Chủ thẻ tranh chấp giao dịch đã ghi sổ theo quy tắc thẻ. | Tạo hồ sơ tranh chấp và bút toán tạm thời/cuối cùng theo quy trình; không mặc định hoàn tiền ngay. |
| Re-presentment | Merchant gửi lại giao dịch sau chargeback hoặc theo quy tắc. | Xử lý theo hồ sơ tranh chấp, không coi là retry cấp phép thông thường. |

### 9.1. Reversal không phải refund

Nếu merchant hủy giao dịch khi khoản tiền mới được giữ chỗ, reversal giải phóng khoản giữ. Nếu giao dịch đã posted, merchant cần gửi refund hoặc thực hiện quy trình hoàn phù hợp. Không ghi Có refund chỉ vì nhận được reversal cho một authorization chưa ghi sổ.

### 9.2. Refund ngoại tệ có thể có chênh lệch

Ví dụ giao dịch mua 100 EUR đã được ghi Nợ 2.730.000 VND. Sau đó merchant refund 100 EUR. Tỷ giá tại thời điểm refund có thể khác tỷ giá lúc mua. Số tiền VND ghi Có có thể khác số tiền VND đã ghi Nợ ban đầu, tùy quy tắc mạng lưới và issuer.

Ngân hàng cần lưu đồng tiền/số tiền refund, tỷ giá và phí liên quan. Không tự đảm bảo khách hàng luôn nhận lại đúng số VND đã trả nếu điều khoản quy định quy đổi ở thời điểm xử lý refund. Nếu chính sách ngân hàng bù chênh lệch hoặc miễn phí, phải ghi nhận khoản bù riêng.

### 9.3. Chargeback không phải lệnh hoàn của merchant

Khi chủ thẻ khiếu nại, ngân hàng mở hồ sơ tranh chấp, thu thập chứng từ và xử lý theo thời hạn của tổ chức thẻ. Khoản Ghi Có tạm thời (nếu có) phải được đánh dấu tạm thời và có khả năng điều chỉnh lại theo kết quả. Không ghi đè giao dịch mua gốc.

## 10. Phân biệt retry một giao dịch với hai giao dịch hợp lệ

Giao dịch thẻ có thể được truyền lại ở bước authorization, clearing hoặc phản hồi. Cần xác định lớp thông điệp nào bị gửi lại.

**Retry cùng một giao dịch** là cùng một lần mua hàng/chỉ thị thanh toán được gửi lại do timeout hoặc mất phản hồi. Lần truyền lại phải liên kết với giao dịch gốc theo các mã tham chiếu và dữ liệu nghiệp vụ. Không tạo thêm lần giữ chỗ, ghi Nợ, phí hoặc tiêu thụ hạn mức cho cùng một nghĩa vụ.

**Hai giao dịch hợp lệ** là hai lần mua hàng/chỉ thị thanh toán riêng. Chúng có thể cùng merchant, cùng số tiền, cùng đồng tiền và diễn ra gần nhau. Mỗi giao dịch phải có bằng chứng giao dịch riêng và được xử lý độc lập.

| Tình huống | Dấu hiệu cần kiểm tra | Xử lý |
|---|---|---|
| POS gửi lại authorization do timeout | Mã trace/định danh giao dịch và nội dung gốc trùng; cùng lần mua. | Tra cứu kết quả gốc; không tạo authorization/giữ chỗ mới. |
| Chủ thẻ thực hiện hai lần mua riêng | Hai hóa đơn/đơn hàng hoặc hai lần xác nhận riêng, tham chiếu riêng. | Xử lý hai giao dịch và kiểm tra tổng hạn mức. |
| Merchant gửi lại cùng presentment | Cùng giao dịch gốc, mã tham chiếu clearing và dữ liệu tài chính trùng. | Nhận diện presentment trùng; không ghi sổ lần hai. |
| Một authorization có nhiều presentment hợp lệ | Giao dịch cho phép chia lần thu, có số tiền từng phần và tổng trong phạm vi được phép. | Ghi nhận từng phần, kiểm soát tổng tiền không vượt quy tắc. |
| Một giao dịch có tiền boa/điều chỉnh | Presentment cuối khác authorization nhưng thuộc cùng hóa đơn và loại giao dịch cho phép. | Ghi nhận điều chỉnh theo quy tắc; không coi là giao dịch mua độc lập. |
| Cùng merchant và cùng số tiền nhưng mã giao dịch khác | Có thể là hai lần mua riêng hoặc một bản gửi trùng. | Đối chiếu biên lai, thời gian, dữ liệu terminal, mã tham chiếu và trạng thái. |

### 10.1. Mã và dữ liệu dùng để đối chiếu

Tùy mạng lưới và thông điệp, hồ sơ có thể có:

- Mã authorization (authorization code).
- System Trace Audit Number (STAN).
- Retrieval Reference Number (RRN).
- Mã giao dịch của merchant/terminal.
- Mã tham chiếu giao dịch của mạng lưới thẻ.
- ARN hoặc mã tham chiếu của presentment khi có.
- Token/thẻ được sử dụng, ngày giờ, số tiền và đồng tiền.
- Mã đơn hàng, hóa đơn và thông tin thiết bị chấp nhận thẻ.

Không dựa vào một trường đơn lẻ. Một mã authorization có thể được tham chiếu trong nhiều thông điệp hợp lệ, chẳng hạn các presentment từng phần. Cần đối chiếu toàn bộ ngữ cảnh và quy tắc của loại giao dịch.

### 10.2. Ví dụ một giao dịch bị gửi lại

Chủ thẻ mua hàng 100 EUR. POS gửi authorization, issuer chấp thuận và giữ chỗ tương đương 2.700.000 VND. POS không nhận được phản hồi do lỗi đường truyền và gửi lại cùng yêu cầu.

Ngân hàng tra cứu authorization gốc, trả lại mã chấp thuận và trạng thái hiện hữu. Không tạo khoản giữ chỗ 2.700.000 VND thứ hai. Khi merchant gửi presentment, chỉ một giao dịch tài chính được ghi sổ.

### 10.3. Ví dụ hai giao dịch hợp lệ

Chủ thẻ mua hai món hàng riêng, mỗi món 100 EUR, cùng merchant và trong cùng vài phút. Có hai hóa đơn/đơn hàng và hai lần mua riêng. Nếu mỗi giao dịch có dữ liệu xác nhận riêng, ngân hàng có thể giữ chỗ và ghi Nợ tổng giá trị tương ứng cho cả hai. Không tự động gộp chúng thành một giao dịch chỉ vì số tiền giống nhau.

### 10.4. Một authorization, nhiều lần thu

Một số loại giao dịch có thể cho phép merchant gửi presentment một phần hoặc điều chỉnh theo quy tắc. Khi đó nhiều khoản ghi sổ có thể liên quan một authorization. Ngân hàng phải kiểm soát tổng tiền được thu, số tiền đã present, số còn lại và số tiền được phép theo loại giao dịch. Đây không phải lỗi retry nếu các phần thu là hợp lệ và có chứng từ.

## 11. Bút toán và biến động số dư

Tên tài khoản kế toán cụ thể phụ thuộc mô hình thẻ ghi nợ/thẻ tín dụng và sơ đồ tài khoản ngân hàng. Các ví dụ dưới đây minh họa quan hệ Nợ/Có.

### 11.1. Thẻ ghi nợ: authorization giữ chỗ

Khi cấp phép, ngân hàng có thể chỉ ghi nhận khoản giữ chỗ ngoài sổ cái hoặc trong sổ phụ giữ chỗ:

| Chỉ tiêu | Biến động |
|---|---:|
| Số dư sổ cái | Chưa thay đổi nếu mới giữ chỗ |
| Số dư khả dụng | Giảm theo số tiền giữ |
| Hạn mức thẻ | Giảm theo chính sách tài khoản |
| Bút toán ghi Nợ cuối | Chưa phát sinh |

Khi clearing được nhận và ghi sổ, khoản giữ chỗ được tất toán và bút toán Ghi Nợ được tạo theo số tiền cuối.

### 11.2. Thẻ ghi nợ: ghi sổ giao dịch ngoại tệ

Giả sử số tiền cuối gồm gốc 2.730.000 VND và phí 27.300 VND.

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Nghĩa vụ tiền gửi chủ thẻ | 2.730.000 |  |
| Khoản phải trả quyết toán tổ chức thẻ |  | 2.730.000 |
| Nghĩa vụ tiền gửi chủ thẻ | 27.300 |  |
| Thu nhập phí dịch vụ |  | 27.300 |

Khoản giữ chỗ 2.700.000 VND trước đó được giải phóng/tất toán. Không để khoản giữ chỗ tiếp tục trừ khả dụng sau khi bút toán cuối đã phản ánh cùng giao dịch.

### 11.3. Thẻ tín dụng

Với thẻ tín dụng, authorization thường làm giảm hạn mức còn khả dụng; khi clearing/posted, ngân hàng tăng dư nợ phải thu chủ thẻ và ghi nhận nghĩa vụ quyết toán với mạng lưới theo quy trình.

| Sự kiện | Hạn mức khả dụng | Dư nợ đã hạch toán |
|---|---|---|
| Authorization | Giảm theo khoản giữ chỗ | Chưa nhất thiết tăng |
| Clearing/posting | Giữ chỗ được tất toán/điều chỉnh | Tăng theo số tiền cuối và phí hợp lệ |
| Reversal | Phục hồi hạn mức phần giữ chỗ được giải phóng | Không đảo dư nợ nếu chưa posted |
| Refund | Tăng hạn mức theo quy tắc ghi Có | Giảm dư nợ khi refund được ghi sổ |

Không dùng số dư tài khoản thanh toán của chủ thẻ để giải thích hạn mức thẻ tín dụng nếu hai sản phẩm có sổ riêng.

### 11.4. Chênh lệch tỷ giá và phí phải tách riêng

Trong ví dụ 100 EUR, khoản 2.730.000 VND là giá trị mua hàng quy đổi; 27.300 VND là phí ngoại tệ giả định. Không gộp cả hai thành một số tiền giao dịch ngoại tệ nếu báo cáo và sao kê cần phân biệt phí.

## 12. Các loại giao dịch dễ có chênh lệch

| Loại giao dịch | Đặc điểm | Kiểm soát nghiệp vụ |
|---|---|---|
| Mua hàng thông thường | Authorization và clearing có thể cách nhau. | So sánh số tiền cấp phép và presentment. |
| Nhà hàng/tiền boa | Số tiền cuối có thể tăng sau khi khách ký. | Kiểm tra quy tắc cho phép tăng và hạn mức. |
| Khách sạn | Có thể giữ cọc và điều chỉnh khi trả phòng. | Theo dõi nhiều authorization, incremental authorization và số tiền cuối. |
| Thuê xe | Có thể giữ khoản dự phòng, phát sinh phí sau khi trả xe. | Kiểm tra chứng từ, điều kiện hợp đồng và clearing muộn. |
| Giao dịch không hiện diện thẻ | Có thể có xác thực bổ sung và dữ liệu merchant khác. | Đối chiếu loại giao dịch, xác thực và mã tham chiếu. |
| Giao dịch ngoại tuyến (offline) | Có thể được gửi clearing sau khi thiết bị kết nối lại. | Theo dõi ngày giao dịch, ngày nhận clearing và rủi ro hạn mức. |
| Rút tiền ATM ở nước ngoài | Có thể có phí ATM và phí issuer riêng. | Tách số tiền rút, phí ATM, phí issuer và tỷ giá. |
| Hoàn tiền ngoại tệ | Số tiền refund có thể quy đổi khác giao dịch gốc. | Liên kết giao dịch gốc và tính giá trị refund theo quy tắc. |

## 13. Giao dịch ngoại tệ bị từ chối, reversal hoặc clearing muộn

### 13.1. Từ chối authorization

Nếu issuer từ chối ngay tại authorization, không tạo khoản giữ chỗ cuối cùng. Merchant có thể thử lại theo hướng dẫn của mạng lưới, nhưng một yêu cầu bị từ chối không được chuyển thành thành công chỉ vì merchant tự đổi mã mà không có chỉ thị hợp lệ.

### 13.2. Reversal đến sau authorization

Nếu issuer đã giữ chỗ và nhận reversal hợp lệ, giải phóng đúng khoản giữ chỗ hoặc phần được hủy. Nếu reversal đến trễ sau khi clearing đã được ghi sổ, phải kiểm tra quan hệ với giao dịch tài chính; không vừa giải phóng giữ chỗ cũ vừa ghi Có như refund cho cùng khoản tiền.

### 13.3. Clearing đến sau khi giữ chỗ hết hạn

Giao dịch vẫn có thể được present theo quy tắc của tổ chức thẻ dù khoản giữ chỗ đã hết hạn. Issuer phải xác định clearing có hợp lệ, đúng hạn và khớp authorization hay không. Nếu hợp lệ, xử lý ghi sổ theo hợp đồng thẻ; nếu không khớp, chuyển tra soát/chargeback theo quy tắc. Không ghi nhận là giao dịch mới chỉ vì giữ chỗ đã hết hạn.

### 13.4. Presentment cao hơn authorization

Nếu số tiền clearing cao hơn số tiền authorization, kiểm tra:

- Loại merchant và giao dịch có cho phép tăng số tiền không.
- Có incremental authorization hoặc điều chỉnh hợp lệ không.
- Chênh lệch do tỷ giá, tiền boa hay khoản phí nào.
- Tổng số tiền có vượt giới hạn theo quy tắc không.
- Chủ thẻ có được thông báo và có chứng từ phù hợp không.

Không mặc định mọi chênh lệch là hợp lệ hoặc đều phải từ chối. Cần áp dụng đúng quy tắc mạng lưới và điều khoản thẻ.

## 14. Đối soát giao dịch ngoại tệ

Đối soát phải nối được dữ liệu merchant, authorization, clearing, settlement, issuer ledger và sao kê chủ thẻ.

| Nguồn | Trường cần đối chiếu | Mục tiêu |
|---|---|---|
| Biên lai merchant | Số tiền, đồng tiền, ngày giờ, DCC hoặc đồng tiền địa phương. | Xác định chủ thẻ đã chọn gì. |
| Authorization | Mã cấp phép, số tiền, đồng tiền, tỷ giá ước tính/giữ chỗ. | Xác định số tiền ban đầu bị giữ. |
| Clearing/presentment | Số tiền tài chính cuối, đồng tiền, mã tham chiếu, ngày xử lý. | Xác định merchant yêu cầu thu bao nhiêu. |
| Dữ liệu network | Đồng tiền quyết toán, tỷ giá, ngày áp dụng và phí theo tuyến. | Xác định giá trị quyết toán. |
| Sổ phụ issuer | Ghi Nợ/dư nợ, phí, giữ chỗ và bút toán điều chỉnh. | Xác định chủ thẻ bị ghi sổ bao nhiêu. |
| Tài khoản settlement | Dòng tiền quyết toán, ngày giá trị và khoản phí. | Xác định nghĩa vụ giữa thành viên. |
| Hồ sơ hoàn/chargeback | Mã giao dịch gốc, số tiền hoàn/tranh chấp và trạng thái. | Bảo đảm khoản trả được liên kết đúng giao dịch. |

### 14.1. Các phép đối chiếu

- Đồng tiền giao dịch và số tiền merchant gửi phải khớp biên lai, trừ điều chỉnh có căn cứ.
- Đồng tiền và tỷ giá chuyển đổi phải khớp quy tắc network/issuer/DCC.
- Số tiền quy đổi và phí phải tái lập được theo quy tắc làm tròn.
- Khoản giữ chỗ phải được giải phóng/tất toán khi giao dịch posted hoặc bị reversal.
- Số tiền ghi Nợ cuối phải khớp clearing và phí theo điều khoản.
- Dòng settlement phải khớp nghĩa vụ quyết toán theo đồng tiền settlement.
- Refund/chargeback phải tham chiếu giao dịch gốc và không bị ghi nhận trùng.

### 14.2. Không đối soát chỉ bằng số tiền VND

Hai giao dịch 100 EUR ở hai ngày khác nhau có thể tạo số tiền VND khác nhau do tỷ giá. Hai giao dịch cùng số tiền VND cũng có thể xuất phát từ các đồng tiền giao dịch khác nhau. Phải ghép theo mã tham chiếu và đồng tiền gốc, không chỉ theo số tiền đã quy đổi.

### 14.3. Chênh lệch do ngày xử lý

Nếu authorization ngày 10, clearing ngày 12 và settlement ngày 13, ngân hàng phải xác định tỷ giá áp dụng theo điều khoản tại đúng mốc. Không dùng tỷ giá ngày 10 để đối soát nếu quy tắc quy định tỷ giá ngày 12. Ngày ghi sổ của issuer có thể tiếp tục khác ngày settlement; cần lưu cả các mốc.

## 15. Tải cao, độ trễ và tính đúng của số dư

Trong các đợt mua sắm quốc tế, nhiều authorization và clearing có thể đến đồng thời. Một chủ thẻ có thể có nhiều giao dịch ngoại tệ đang pending; merchant có thể gửi reversal, presentment hoặc refund muộn. Ngân hàng phải giữ số dư và hạn mức chính xác trong khi chờ kết quả.

### 15.1. Cập nhật khả dụng khi nhiều giao dịch đồng thời

Nếu chủ thẻ có 20 triệu đồng khả dụng và có ba giao dịch cùng lúc, mỗi giao dịch được cấp phép tương đương 8 triệu đồng, ngân hàng không được để cả ba cùng dựa trên số dư ban đầu rồi giữ chỗ tổng 24 triệu đồng. Phải cập nhật khả dụng sau từng khoản giữ chỗ hoặc theo cơ chế kiểm soát đồng thời tương đương.

### 15.2. Tỷ giá ước tính không được ghi đè tỷ giá cuối

Mỗi giao dịch phải giữ lại tỷ giá/giá trị dùng ở authorization và dữ liệu tỷ giá/giá trị cuối tại clearing. Khi ghi sổ, phải tất toán khoản giữ chỗ ban đầu và ghi số tiền cuối. Không thay đổi lịch sử pending để làm như số tiền ban đầu luôn bằng số tiền cuối.

### 15.3. Chống presentment trùng và retry

Khi merchant/acquirer gửi lại cùng thông điệp, ngân hàng phải nhận diện theo mã tham chiếu và nội dung gốc. Một presentment trùng không được ghi Nợ lần hai. Hai giao dịch mua riêng phải được giữ riêng theo mã giao dịch, hóa đơn và bằng chứng chấp thuận.

Nếu một authorization có nhiều presentment hợp lệ, tổng số tiền được ghi sổ phải tuân thủ giới hạn và loại giao dịch; không loại bỏ mọi presentment thứ hai một cách máy móc.

### 15.4. Độ trễ và SLA

Cần xác định SLA cho:

- Phản hồi authorization.
- Cập nhật trạng thái pending.
- Nhận reversal và giải phóng giữ chỗ.
- Nhận clearing và tính số tiền cuối.
- Ghi sổ và cập nhật sao kê.
- Nhận settlement và đối soát.
- Xử lý refund, chargeback và giao dịch muộn.

Theo dõi P95/P99, tỷ lệ authorization đúng SLA, thời gian giữ chỗ đến khi tất toán, số lượng pending quá hạn, tỷ lệ presentment trùng, tỷ lệ chênh lệch tỷ giá ngoài ngưỡng và tuổi khoản settlement chưa khớp. SLA phản hồi cấp phép không đồng nghĩa SLA clearing hoặc settlement.

### 15.5. Giao dịch chưa rõ kết quả

Nếu issuer đã cấp phép nhưng chưa nhận clearing, giữ trạng thái authorization/pending theo thời hạn. Nếu clearing đến nhưng settlement chưa hoàn tất, theo dõi nghĩa vụ quyết toán riêng. Nếu sao kê chưa hiển thị nhưng sổ cái đã ghi, kiểm tra kênh hiển thị và ngày giá trị. Không tự tạo giao dịch mới để bù vào một trạng thái chưa rõ.

## 16. Sai lệch thường gặp và cách xử lý

| Sai lệch | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Pending thấp hơn posted | Số tiền cuối cao hơn khoản giữ chỗ. | Kiểm tra tỷ giá, phí, tiền boa và điều chỉnh merchant; giải phóng hold và ghi đúng số cuối. |
| Pending cao hơn posted | Số tiền cuối thấp hơn khoản giữ chỗ. | Tất toán hold và giải phóng phần dư. |
| Bị giữ chỗ nhưng không có clearing | Pending kéo dài hoặc hold đã hết hạn. | Kiểm tra thời hạn, reversal và trạng thái merchant; giải phóng theo quy tắc. |
| Có clearing nhưng không khớp authorization | Mã hoặc số tiền khác. | Kiểm tra presentment muộn, điều chỉnh hợp lệ hoặc giao dịch không có authorization. |
| Ghi Nợ hai lần cùng giao dịch | Hai bút toán có cùng tham chiếu gốc. | Xác định presentment trùng và hoàn/điều chỉnh theo quy trình. |
| Hai giao dịch hợp lệ bị gộp | Hai hóa đơn riêng nhưng hệ thống chỉ ghi một. | Kiểm tra hai lần mua và hai mã tham chiếu; xử lý từng giao dịch. |
| DCC bị tính chuyển đổi hai lần | Giao dịch đã ở đồng tiền billing nhưng issuer vẫn quy đổi như đồng tiền địa phương. | Kiểm tra đồng tiền transaction/billing và dữ liệu DCC; điều chỉnh phí/tỷ giá sai. |
| Phí ngoại tệ thu hai lần | Một giao dịch có hai khoản phí cùng loại. | Đối chiếu mã phí và sự kiện tính phí; hoàn khoản trùng. |
| Refund có giá trị VND khác giao dịch mua | Tỷ giá refund khác tỷ giá mua. | Kiểm tra điều khoản và tỷ giá refund; giải thích chênh lệch, không tự coi là thiếu hoàn. |
| Settlement lệch với sổ thẻ | Tổng settlement khác tổng nghĩa vụ issuer. | Tách theo đồng tiền, ngày giá trị, phí, hoàn và giao dịch đang chờ. |
| Merchant gửi clearing muộn | Giao dịch posted sau khi hold hết hạn. | Kiểm tra thời hạn và quy tắc network; xử lý theo mã giao dịch gốc. |
| Reversal và refund cùng xuất hiện | Có cả giải phóng hold và Ghi Có refund. | Xác định giao dịch đã posted chưa; tránh hoàn hai lần cho cùng nghĩa vụ. |

## 17. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra giao dịch thẻ khác đồng tiền và chênh lệch giữa các thời điểm. Tỷ giá, phí, ngày áp dụng và ngưỡng chấp nhận phải lấy từ điều khoản thẻ, quy tắc tổ chức thẻ và biểu phí đang có hiệu lực.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Chủ thẻ mua hàng bằng đồng tiền khác đồng tiền billing. | Lưu riêng đồng tiền giao dịch, đồng tiền billing và đồng tiền settlement nếu có. |
| AC-02 | Tỷ giá authorization khác tỷ giá clearing. | Pending phản ánh giá trị giữ chỗ; posted phản ánh số tiền cuối theo mốc tỷ giá quy định. |
| AC-03 | Số tiền clearing cao hơn pending do tỷ giá thay đổi. | Giải phóng/tất toán hold và ghi đúng số tiền cuối; không giữ hold cũ đồng thời trừ toàn bộ posted. |
| AC-04 | Số tiền clearing thấp hơn pending. | Ghi sổ số tiền cuối và giải phóng phần hold dư. |
| AC-05 | Có phí ngoại tệ issuer. | Tính phí đúng cơ sở, tỷ lệ, thời điểm và bên chịu; tách khỏi số tiền giao dịch gốc. |
| AC-06 | Merchant cung cấp DCC và chủ thẻ chọn đồng tiền billing. | Lưu số tiền gốc, số tiền DCC, tỷ giá, markup và bằng chứng lựa chọn; không chuyển đổi lần hai sai quy tắc. |
| AC-07 | Chủ thẻ chọn thanh toán bằng đồng tiền địa phương. | Không áp DCC; quy đổi theo quy tắc network/issuer và hiển thị phí đúng. |
| AC-08 | Giao dịch có nhiều đồng tiền trung gian. | Lưu từng bước quy đổi, tỷ giá, ngày áp dụng và phí tương ứng. |
| AC-09 | Tỷ giá thay đổi do clearing đến muộn. | Áp dụng đúng mốc theo điều khoản; không dùng tỷ giá hiện tại hoặc tỷ giá authorization trái quy tắc. |
| AC-10 | Số tiền cuối có phần lẻ cần làm tròn. | Áp dụng đúng độ chính xác và quy tắc làm tròn; tái lập được số tiền posted. |
| AC-11 | Merchant gửi reversal trước clearing. | Giải phóng hold đúng một lần; không tạo refund như giao dịch đã posted. |
| AC-12 | Merchant refund sau khi giao dịch đã posted. | Ghi nhận credit/refund riêng, liên kết giao dịch gốc và áp dụng quy tắc tỷ giá refund. |
| AC-13 | Clearing đến sau khi hold hết hạn. | Kiểm tra tính hợp lệ và quy tắc presentment muộn; không ghi nhận như giao dịch mới không liên quan. |
| AC-14 | Merchant gửi presentment trùng. | Nhận diện cùng giao dịch gốc; không ghi Nợ lần hai. |
| AC-15 | Chủ thẻ thực hiện hai lần mua riêng cùng merchant và cùng số tiền. | Hai giao dịch có bằng chứng riêng được xử lý riêng; không gộp chỉ vì nội dung giống nhau. |
| AC-16 | Một authorization có nhiều presentment từng phần hợp lệ. | Ghi nhận từng phần trong giới hạn được phép; tổng số tiền không vượt quy tắc giao dịch. |
| AC-17 | Tiền boa làm số tiền cuối cao hơn authorization. | Kiểm tra loại merchant, chứng từ và quy tắc điều chỉnh; chỉ ghi nhận phần tăng hợp lệ. |
| AC-18 | Pending đã hiển thị nhưng sổ cái chưa ghi Nợ. | Hiển thị rõ trạng thái chờ/giữ chỗ; không gọi là khoản đã posted. |
| AC-19 | Posted đã ghi sổ nhưng kênh sao kê chưa cập nhật. | Xác minh sổ cái và ngày giá trị; cập nhật hiển thị mà không ghi Nợ lần hai. |
| AC-20 | Giao dịch ngoại tệ trên thẻ tín dụng. | Giảm hạn mức ở authorization; tăng dư nợ theo số tiền cuối khi posted; xử lý refund theo quy tắc. |
| AC-21 | Giao dịch ngoại tệ trên thẻ ghi nợ. | Giữ chỗ làm giảm khả dụng; posted ghi Nợ đúng số tiền cuối và giải phóng hold cũ. |
| AC-22 | Nhiều authorization đồng thời trên cùng tài khoản. | Số dư khả dụng/hạn mức cập nhật nhất quán; không cấp phép vượt nguồn do dùng số dư cũ. |
| AC-23 | Nhiều retry của cùng authorization hoặc presentment. | Chỉ một tác động tài chính cho cùng thông điệp gốc; trả trạng thái hiện hữu. |
| AC-24 | Tải cao với nhiều clearing, reversal và refund đồng thời. | P95/P99 đạt SLA; không ghi trùng, không giữ chỗ sai và mọi khoản chờ có thể đối soát. |
| AC-25 | Đối soát issuer với network settlement. | Tổng tiền khớp theo đồng tiền, ngày giá trị, tỷ giá, phí, refund và giao dịch chờ. |
| AC-26 | Chủ thẻ khiếu nại số tiền posted khác pending. | Ngân hàng xuất được số tiền authorization, tỷ giá ước tính, clearing, tỷ giá cuối, phí và bút toán để giải thích. |

Một ca nghiệm thu cần lưu biên lai merchant, lựa chọn DCC nếu có, mã authorization, số tiền/đồng tiền gốc, tỷ giá và mốc áp dụng, clearing/presentment, settlement, phí, khoản giữ chỗ, bút toán posted và trạng thái sao kê. Với retry, phải chứng minh cùng một giao dịch không tạo thêm lần giữ chỗ hoặc Ghi Nợ. Với hai lần mua hợp lệ, phải có hai bằng chứng giao dịch riêng.

## 18. Checklist giải thích chênh lệch thanh toán ngoại tệ

- Đồng tiền merchant thu là gì?
- Đồng tiền billing của chủ thẻ là gì?
- Đồng tiền settlement của mạng lưới là gì?
- Chủ thẻ đã chọn DCC hay đồng tiền địa phương?
- Tỷ giá authorization lấy từ nguồn nào và tại thời điểm nào?
- Tỷ giá clearing/settlement được áp dụng theo điều khoản nào?
- Có nhiều bước quy đổi không; từng bước có được lưu riêng không?
- Số tiền pending là khoản giữ chỗ hay đã Ghi Nợ?
- Số tiền posted đã tất toán khoản giữ chỗ cũ chưa?
- Có phí ngoại tệ issuer, phí network, markup DCC hoặc phí khác không?
- Có tiền boa, điều chỉnh, presentment từng phần hoặc clearing muộn không?
- Reversal, refund và chargeback đã được phân biệt đúng chưa?
- Một giao dịch bị gửi lại có tạo thêm lần giữ chỗ, ghi Nợ hoặc phí không?
- Hai lần mua hợp lệ có được lưu bằng hai mã tham chiếu riêng không?
- Số dư/hạn mức trước và sau có khớp bút toán không?
- Settlement theo từng đồng tiền và ngày giá trị có đối soát được không?
- Giao dịch đang chờ có mã tham chiếu, thời hạn và người xử lý không?

Ngân hàng giải thích được chênh lệch ngoại tệ khi truy vết được đồng tiền giao dịch, đồng tiền billing, đồng tiền settlement, lựa chọn DCC, tỷ giá tại từng mốc, phí và bút toán cuối. Khoản pending phải được phân biệt với khoản posted; giữ chỗ cũ phải được tất toán khi ghi sổ cuối. Nhiều lần truyền cùng một giao dịch không được tạo thêm lần trừ tiền, trong khi hai lần mua độc lập có bằng chứng riêng vẫn phải được xử lý riêng. Đối soát theo mã tham chiếu, đồng tiền và ngày giá trị giúp giải thích chính xác số dư và hạn mức của chủ thẻ.

