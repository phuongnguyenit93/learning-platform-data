# Hạch toán nhiều đồng tiền và phần chênh lệch quy đổi

Giao dịch ngân hàng có thể được yêu cầu bằng một đồng tiền, ghi nhận trên tài khoản bằng đồng tiền khác và báo cáo trên đồng tiền kế toán của ngân hàng. Vì vậy, một giao dịch ngoại tệ không chỉ có một con số. Ngân hàng cần theo dõi số tiền theo đồng tiền giao dịch, số tiền ghi vào tài khoản khách hàng, tỷ giá đã áp dụng, giá trị quy đổi phục vụ kế toán và các khoản chênh lệch phát sinh khi ghi sổ hoặc thanh toán.

Hạch toán đa tiền tệ phải bảo đảm ba điều: số tiền khách hàng được báo giá và ghi nhận đúng theo hợp đồng; sổ phụ theo từng đồng tiền khớp với sổ cái và tài khoản thanh toán tương ứng; chênh lệch tỷ giá được xác định đúng nguyên nhân, thời điểm và chính sách kế toán. Một giao dịch bị gửi lại không được tạo thêm bút toán; hai giao dịch độc lập được phép thực hiện phải có hai bộ bút toán riêng, dù cùng tài khoản nguồn và cùng số tiền.

Phân tích nghiệp vụ cần phân biệt **đồng tiền giao dịch**, **đồng tiền tài khoản**, **đồng tiền chức năng/kế toán**, **đồng tiền báo cáo**, **tỷ giá khách hàng**, **tỷ giá ghi sổ** và **tỷ giá đánh giá lại**. Không mặc định các tỷ giá này giống nhau. Tỷ giá quy đổi có thể thay đổi theo chiều mua/bán, sản phẩm, kênh, thời điểm, ngày giá trị, nguồn giá và thỏa thuận với khách hàng.

## 1. Các đồng tiền trong một giao dịch ngân hàng

Một giao dịch có thể chứa nhiều trường tiền tệ khác nhau. Trước khi tính số tiền ghi Nợ/Có, cần xác định ý nghĩa của từng trường.

| Khái niệm | Ý nghĩa nghiệp vụ | Ví dụ |
|---|---|---|
| Transaction currency | Đồng tiền mà lệnh, hóa đơn, khoản vay hoặc nghĩa vụ được định danh | Chuyển 1.000 USD cho nhà cung cấp |
| Source account currency | Đồng tiền của tài khoản bị ghi Nợ | Tài khoản nguồn bằng VND |
| Destination account currency | Đồng tiền của tài khoản được ghi Có | Tài khoản nhận bằng USD hoặc VND |
| Settlement currency | Đồng tiền thực tế được chuyển qua Nostro, clearing hoặc ngân hàng đại lý | Ngân hàng thanh toán 1.000 USD qua Nostro USD |
| Functional/accounting currency | Đồng tiền dùng để ghi nhận giá trị kế toán của pháp nhân ngân hàng theo chính sách áp dụng | VND tại một pháp nhân hạch toán bằng VND |
| Presentation/reporting currency | Đồng tiền dùng để trình bày báo cáo quản trị hoặc báo cáo hợp nhất | VND hoặc đồng tiền báo cáo tập đoàn |
| Contract currency | Đồng tiền ghi trong hợp đồng hoặc nghĩa vụ với khách hàng | Khoản vay gốc 100.000 USD |
| Fee currency | Đồng tiền dùng để thu phí | Phí chuyển tiền 50.000 VND hoặc 2 USD |

### 1.1. Đồng tiền giao dịch không nhất thiết là đồng tiền tài khoản

Khách hàng có thể yêu cầu chuyển 1.000 USD từ tài khoản VND. Ngân hàng phải bán USD cho khách hàng theo tỷ giá và điều kiện đã thỏa thuận, ghi Nợ tài khoản VND theo số tiền quy đổi và chuyển 1.000 USD qua kênh thanh toán. Nếu tài khoản nhận là VND, ngân hàng nhận có thể quy đổi USD sang VND theo tỷ giá và quy tắc của họ.

### 1.2. Đồng tiền tài khoản không nhất thiết là đồng tiền kế toán

Ngân hàng có thể duy trì tài khoản Nostro USD hoặc sổ phụ tiền gửi USD nhưng báo cáo kế toán của pháp nhân bằng VND. Số dư USD phải được giữ nguyên theo đơn vị USD trên sổ phụ; giá trị tương đương VND được lưu để tổng hợp sổ cái và báo cáo. Khi tỷ giá thay đổi, giá trị VND của khoản mục USD có thể thay đổi dù số lượng USD không đổi.

### 1.3. Đồng tiền báo cáo có thể khác đồng tiền chức năng

Một tập đoàn ngân hàng có thể hợp nhất báo cáo bằng một đồng tiền khác với đồng tiền chức năng của công ty con. Việc quy đổi phục vụ hợp nhất cần tuân theo chuẩn mực và chính sách áp dụng; không sửa số dư nguyên tệ trên sổ phụ của pháp nhân chỉ để làm khớp báo cáo hợp nhất.

### 1.4. Không cộng trực tiếp các số tiền khác đồng tiền

Không được cộng 10.000 USD với 200 triệu VND như cùng một đơn vị. Khi tổng hợp, phải quy đổi theo tỷ giá, ngày và mục đích báo cáo được xác định. Báo cáo cần lưu cả số tiền nguyên tệ và số tiền quy đổi để người đọc truy ngược được kết quả.

## 2. Mốc thời gian ảnh hưởng đến tỷ giá và hạch toán

Tỷ giá và giá trị ghi sổ có thể phụ thuộc vào thời điểm giao dịch. Cần tách ngày khách hàng yêu cầu, ngày ngân hàng chấp nhận tỷ giá, ngày hạch toán, ngày giá trị và ngày thanh toán.

| Mốc | Ý nghĩa | Tác động nghiệp vụ |
|---|---|---|
| Request/Instruction time | Khách hàng tạo yêu cầu | Chưa chắc đã khóa tỷ giá hoặc phát sinh nghĩa vụ |
| Quote time | Ngân hàng cung cấp báo giá | Bắt đầu thời hạn hiệu lực báo giá nếu có |
| Trade/Deal date | Hai bên chốt giao dịch ngoại hối | Xác định tỷ giá giao dịch và nghĩa vụ theo deal |
| Booking date | Ngày ghi nhận trên sổ | Quyết định kỳ kế toán và trạng thái ghi sổ |
| Value date | Ngày giá trị áp dụng cho thanh toán/ghi nhận lãi theo sản phẩm | Có thể khác booking date |
| Settlement date | Ngày tiền thực tế được thanh toán giữa các ngân hàng | Đối chiếu Nostro/clearing và khoản phải trả/phải thu |
| Revaluation date | Ngày đánh giá lại khoản mục ngoại tệ | Xác định tỷ giá đánh giá lại theo chính sách |
| Statement date | Ngày lập sao kê/báo cáo | Chốt dữ liệu hiển thị cho khách hàng hoặc đơn vị quản trị |

### 2.1. Tỷ giá đã khóa và tỷ giá còn biến động

Nếu khách hàng chấp nhận báo giá có hiệu lực trong 30 giây, ngân hàng phải lưu thời điểm báo giá, thời điểm chấp nhận và điều kiện khóa giá. Nếu khách hàng gửi lệnh sau khi báo giá hết hạn, hệ thống phải lấy báo giá mới hoặc yêu cầu xác nhận lại. Không được âm thầm áp dụng tỷ giá mới nhưng vẫn hiển thị khách hàng đã chấp nhận tỷ giá cũ.

### 2.2. Ngày giao dịch và ngày giá trị

Giao dịch spot, forward, chuyển tiền và tiền gửi ngoại tệ có thể có quy tắc ngày giá trị khác nhau. Tỷ giá chốt tại trade date không nhất thiết là tỷ giá đánh giá lại vào ngày báo cáo. Nếu ngày giá trị rơi vào ngày nghỉ của một trong hai đồng tiền, ngày thanh toán có thể được điều chỉnh theo quy ước thị trường và điều khoản sản phẩm.

### 2.3. Cutoff và múi giờ

Ngân hàng cần xác định cutoff theo kênh, đồng tiền, thị trường và ngân hàng đại lý. Lệnh đến sau cutoff có thể được xử lý vào ngày làm việc tiếp theo hoặc theo ngày giá trị đã thỏa thuận. Mọi timestamp cần có múi giờ/nguồn thời gian để tránh dùng nhầm tỷ giá cuối ngày hoặc ngày hạch toán.

### 2.4. Giao dịch chờ qua ngày

Nếu lệnh đã chốt tỷ giá nhưng chưa settlement, cần xác định ngân hàng đang có khoản phải trả/phải thu ngoại tệ nào, giá trị ghi sổ ra sao và có cần đánh giá lại cuối ngày hay không. Không lấy tỷ giá mới để thay thế giá giao dịch đã khóa nếu hợp đồng không cho phép; chênh lệch phát sinh được xử lý theo vị thế và chính sách kế toán.

## 3. Các loại tỷ giá và nguồn tỷ giá

Không có một tỷ giá duy nhất dùng cho mọi mục đích. Hệ thống cần định danh loại tỷ giá, chiều áp dụng, nguồn, thời điểm hiệu lực, ngày giá trị và người/phê duyệt nếu có override.

| Loại tỷ giá | Mục đích | Lưu ý |
|---|---|---|
| Customer buy/sell rate | Tỷ giá ngân hàng báo cho khách hàng | Phụ thuộc ngân hàng mua hay bán ngoại tệ cho khách hàng |
| Bid/ask market rate | Giá thị trường ngân hàng có thể mua/bán | Phải xác định chiều bid/ask và cặp tiền |
| Treasury deal rate | Tỷ giá giao dịch giữa ngân hàng và treasury/đối tác | Gắn deal ID, đối tác, ngày giao dịch và ngày giá trị |
| Accounting/booking rate | Tỷ giá dùng để ghi nhận giá trị tương đương đồng tiền kế toán | Theo chính sách kế toán và nguồn được phê duyệt |
| Closing rate | Tỷ giá dùng để đánh giá lại khoản mục tiền tệ tại ngày báo cáo | Phải xác định nguồn và thời điểm chốt |
| Card scheme rate | Tỷ giá chuyển đổi trong mạng thẻ theo quy tắc scheme | Có thể khác tỷ giá ngân hàng bán cho khách hàng; phí FX có thể riêng |
| Cash rate | Tỷ giá mua/bán ngoại tệ tiền mặt | Có thể khác tỷ giá chuyển khoản |
| Forward rate | Tỷ giá áp dụng cho giao dịch kỳ hạn | Bao gồm kỳ hạn/điểm kỳ hạn và điều khoản deal |
| Regulatory/reference rate | Tỷ giá tham chiếu theo yêu cầu báo cáo/quản lý | Không mặc nhiên là tỷ giá giao dịch với khách hàng |

### 3.1. Xác định chiều mua/bán

Tỷ giá phải gắn với góc nhìn của ngân hàng. Nếu báo giá 1 USD = 25.000 VND:

- Khách hàng bán USD cho ngân hàng: ngân hàng mua USD; áp dụng chiều mua USD theo bảng giá tương ứng.
- Khách hàng mua USD từ ngân hàng: ngân hàng bán USD; áp dụng chiều bán USD theo bảng giá tương ứng.
- Nếu báo giá được niêm yết theo VND/USD, phải tính theo đúng đơn vị “VND cho một USD”.

Không chọn bid/ask chỉ dựa trên tên cột của hệ thống mà không xác định chiều giao dịch. Quy tắc làm tròn và spread phải được công bố theo sản phẩm.

### 3.2. Nguồn tỷ giá

Nguồn có thể là bảng tỷ giá ngân hàng, treasury dealing, nhà cung cấp dữ liệu thị trường, hệ thống thẻ hoặc tỷ giá tham chiếu được phê duyệt. Mỗi nguồn cần lưu tên, mã nguồn, timestamp, độ mới, trạng thái và cơ chế fallback. Nếu nguồn giá không cập nhật hoặc vượt ngưỡng stale, giao dịch cần bị chặn, chuyển kiểm tra hoặc dùng nguồn dự phòng được phê duyệt.

### 3.3. Tỷ giá khách hàng và tỷ giá treasury

Tỷ giá khách hàng bao gồm spread/markup theo chính sách sản phẩm. Treasury có thể hedge hoặc giao dịch bù vị thế ở một tỷ giá khác. Chênh lệch giữa tỷ giá khách hàng và tỷ giá treasury có thể là biên lợi nhuận/chi phí FX, nhưng cách ghi nhận phải theo chính sách doanh thu và kế toán; không mặc định toàn bộ spread được ghi nhận ngay khi quote.

### 3.4. Tỷ giá kế toán và tỷ giá thanh toán

Tỷ giá dùng để quy đổi số tiền sang đồng tiền chức năng có thể khác tỷ giá khách hàng chốt. Chênh lệch cần được ghi nhận vào tài khoản phù hợp theo chính sách. Không thay tỷ giá giao dịch của khách hàng bằng tỷ giá kế toán để tính lại số tiền khách hàng phải trả.

### 3.5. Tỷ giá đánh giá lại

Tỷ giá đánh giá lại dùng để đo lường giá trị khoản mục ngoại tệ tại ngày lập báo cáo. Tỷ giá này không phải báo giá giao dịch mới cho khách hàng. Nếu ngân hàng áp dụng chuẩn mực yêu cầu đánh giá lại các khoản mục tiền tệ, cần xác định khoản mục nào được đánh giá, tỷ giá nào áp dụng và nơi ghi nhận chênh lệch.

## 4. Công thức quy đổi và kiểm soát báo giá

Trước khi tính, xác định cặp tiền và đơn vị tỷ giá. Ví dụ tỷ giá 25.000 VND/USD nghĩa là một USD đổi được 25.000 VND theo chiều và loại giá đang xét.

### 4.1. Khách hàng dùng VND mua USD

Nếu khách hàng cần nhận 1.000 USD và tỷ giá ngân hàng bán USD là 25.000 VND/USD:

- Tiền quy đổi trước phí = 1.000 × 25.000 = 25.000.000 VND.
- Nếu phí chuyển tiền là 50.000 VND, tổng tiền ghi Nợ = 25.050.000 VND.
- Số tiền chuyển đi vẫn là 1.000 USD; phí không được cộng vào số tiền beneficiary nhận nếu điều khoản không quy định như vậy.

### 4.2. Khách hàng bán USD nhận VND

Nếu khách hàng bán 1.000 USD cho ngân hàng và tỷ giá ngân hàng mua USD là 24.800 VND/USD:

- Tiền VND trước phí = 1.000 × 24.800 = 24.800.000 VND.
- Nếu phí là 20.000 VND, số tiền ghi Có ròng có thể là 24.780.000 VND nếu biểu phí cho phép thu từ tiền quy đổi.
- Sao kê cần tách số tiền quy đổi gộp, phí và số tiền ròng.

### 4.3. Quy đổi theo chiều ngược

Nếu tỷ giá được niêm yết USD/VND nhưng giao dịch yêu cầu tính USD từ VND, phải chia cho tỷ giá; nếu cần tính VND từ USD thì nhân. Không nhân hoặc chia theo thói quen mà không kiểm tra đơn vị.

### 4.4. Tỷ giá chéo

Nếu cần đổi EUR sang JPY nhưng ngân hàng chỉ có báo giá EUR/USD và USD/JPY, tỷ giá chéo được tính từ hai tỷ giá cùng chiều và cùng thời điểm. Nếu một tỷ giá là bid và tỷ giá kia là ask, phải áp dụng đúng chiều mua/bán; không lấy trung bình tùy tiện. Hệ thống cần lưu cả hai tỷ giá cấu thành và tỷ giá chéo cuối để có thể tái lập phép tính.

### 4.5. Báo giá có hiệu lực

Một quote cần tối thiểu:

- Quote ID và customer/deal reference.
- Cặp tiền, chiều mua/bán và đơn vị tỷ giá.
- Tỷ giá, spread/markup và phí nếu báo giá đã bao gồm.
- Số tiền nguồn, số tiền đích và quy tắc làm tròn.
- Thời điểm phát hành, thời điểm hết hạn và ngày giá trị.
- Kênh, phân khúc khách hàng và hạn mức áp dụng.
- Nguồn tỷ giá và người/phê duyệt nếu có override.

Khách hàng chấp nhận quote phải được liên kết với quote ID. Nếu payload thay đổi số tiền, đồng tiền hoặc beneficiary sau khi quote được chấp nhận, cần kiểm tra lại hiệu lực và phê duyệt theo chính sách.

## 5. Spread, phí và số tiền khách hàng thực trả/nhận

Spread là phần chênh giữa giá mua và giá bán hoặc phần markup ngân hàng áp dụng so với giá tham chiếu. Phí là khoản thu dịch vụ riêng. Hai khoản này không nên bị gộp vào một tỷ giá mà không thể giải thích.

| Thành phần | Cách xác định | Cần thể hiện cho khách hàng |
|---|---|---|
| Market/reference rate | Giá tham chiếu theo nguồn và thời điểm | Có thể hiển thị nếu sản phẩm công bố |
| Customer rate | Tỷ giá áp dụng sau bid/ask và spread | Tỷ giá khách hàng thực tế chấp nhận |
| FX spread/markup | Chênh lệch giữa giá tham chiếu và giá khách hàng | Cách tính/đã bao gồm trong tỷ giá hay thu riêng |
| Transfer fee | Phí chuyển tiền theo biểu phí | Đồng tiền, người chịu phí, thời điểm thu |
| Intermediary/beneficiary bank fee | Phí ngân hàng trung gian/ngân hàng nhận | Có thể chưa biết chính xác trước khi thanh toán nếu phụ thuộc đối tác |
| Tax/withholding | Thuế/khấu trừ nếu quy định áp dụng | Cơ sở, tỷ lệ và số tiền |
| Rounding adjustment | Chênh do làm tròn theo đơn vị tiền | Cách xử lý và tài khoản hạch toán |

### 5.1. Phí tách riêng với số tiền chuyển

Lệnh chuyển 1.000 USD có thể ghi Nợ khách hàng 25.050.000 VND, trong đó 25.000.000 VND là tiền quy đổi và 50.000 VND là phí. Payment ra ngoài vẫn là 1.000 USD. Hệ thống không được gửi 1.002 USD chỉ vì phí đã được cộng vào số tiền ghi Nợ VND.

### 5.2. Phí OUR/SHA/BEN và phí ngân hàng trung gian

Với chuyển tiền quốc tế, cách phân bổ phí phụ thuộc chỉ thị và tuyến thanh toán. OUR thường là người gửi chịu phí theo điều kiện dịch vụ; SHA chia phí theo quy tắc; BEN trừ phí từ số tiền người hưởng. Cần mô tả chính xác loại phí được ngân hàng biết trước và phí có thể bị khấu trừ bởi ngân hàng trung gian/nhận. Không hứa beneficiary chắc chắn nhận đủ số tiền gốc nếu tuyến phí cho phép khấu trừ.

### 5.3. Phí thu bằng đồng tiền khác

Nếu tiền chuyển là USD nhưng phí thu bằng VND, phải dùng tỷ giá/phương thức tính phí được công bố. Nếu phí thu bằng USD, cần kiểm tra số dư USD riêng. Không trừ phí USD từ tài khoản VND nếu chưa có cơ chế quy đổi và báo giá tương ứng.

### 5.4. Phí phát sinh sau giao dịch

Một số phí ngân hàng đại lý hoặc phí trả về chỉ được biết sau settlement. Cần ghi nhận theo quy trình và thỏa thuận, phân biệt phí đã báo trước với phí phát sinh từ đối tác. Nếu điều chỉnh số tiền khách hàng chịu, cần căn cứ hợp đồng và thông báo; không sửa số tiền principal của giao dịch gốc.

## 6. Quy tắc làm tròn và độ chính xác

Mỗi đồng tiền có đơn vị nhỏ nhất được cấu hình theo chuẩn và sản phẩm. Tỷ giá có thể có nhiều chữ số thập phân hơn số tiền tài khoản. Nếu làm tròn ở các bước khác nhau, tổng số tiền có thể lệch một vài đơn vị nhỏ.

### 6.1. Làm tròn số tiền đích

Ví dụ đổi 1.234,56 USD sang VND theo tỷ giá 24.875,35 VND/USD:

- Giá trị chưa làm tròn = 1.234,56 × 24.875,35.
- Số tiền ghi Có VND được làm tròn theo đơn vị nhỏ nhất của VND được cấu hình.
- Số tiền tương đương kế toán có thể giữ độ chính xác nội bộ cao hơn trước khi tổng hợp.

Không làm tròn tỷ giá quá sớm rồi mới nhân, nếu điều đó làm sai số tiền khách hàng đã chấp nhận. Cần thống nhất thứ tự: lấy rate, tính số tiền gốc, làm tròn theo đồng tiền đích, tính phí và xác định tổng debit/credit.

### 6.2. Làm tròn tỷ giá

Tỷ giá hiển thị có thể được làm tròn để khách hàng dễ đọc, nhưng phép tính phải sử dụng tỷ giá giao dịch đã lưu với độ chính xác được phê duyệt. Nếu tỷ giá hiển thị khác tỷ giá tính toán, phải bảo đảm quy tắc công bố không gây hiểu nhầm và có thể tái lập kết quả.

### 6.3. Chênh lệch làm tròn

Nếu số tiền quy đổi có phần lẻ không thể ghi vào đơn vị tiền nhỏ nhất, phần chênh được xử lý theo chính sách: làm tròn theo quy tắc, ghi nhận vào tài khoản rounding difference hoặc phân bổ theo từng giao dịch. Không tự điều chỉnh principal của khách hàng mà không có quy tắc và bằng chứng.

### 6.4. Tổng hợp nhiều giao dịch

Tổng số tiền quy đổi từng giao dịch sau làm tròn có thể khác tổng của số tiền gộp trước làm tròn. Chính sách phải xác định làm tròn ở cấp từng giao dịch hay cấp batch. Sao kê khách hàng phải khớp với tổng các dòng đã ghi sổ; báo cáo batch cần giải thích chênh lệch nếu có.

### 6.5. Đơn vị tiền và cấu hình

Danh mục currency cần có mã ISO, số chữ số thập phân, đơn vị nhỏ nhất, quy tắc cash rounding nếu áp dụng và trạng thái được phép giao dịch. Không suy ra số chữ số thập phân chỉ từ tên đồng tiền; cấu hình sản phẩm và quy định kế toán phải được kiểm soát phiên bản.

## 7. Cấu trúc dữ liệu và bút toán đa tiền tệ

Một dòng bút toán đa tiền tệ nên lưu cả số tiền nguyên tệ và giá trị quy đổi. Số tiền nguyên tệ phục vụ đối chiếu tài khoản ngoại tệ; giá trị chức năng phục vụ cân đối sổ cái của pháp nhân.

| Trường dữ liệu | Ý nghĩa |
|---|---|
| Journal ID / Line ID | Định danh bút toán và từng dòng |
| Transaction ID / Payment ID | Liên kết đến giao dịch nghiệp vụ gốc |
| Account/GL code | Tài khoản sổ cái hoặc tài khoản phụ |
| Debit/Credit | Chiều Nợ/Có |
| Transaction currency | Đồng tiền của số tiền nguyên tệ |
| Transaction amount | Số tiền nguyên tệ |
| Functional currency | Đồng tiền kế toán |
| Functional amount | Giá trị quy đổi theo đồng tiền chức năng |
| Exchange rate | Tỷ giá được dùng để tính functional amount |
| Rate type/source | Loại và nguồn tỷ giá |
| Rate timestamp/date | Thời điểm/ngày tỷ giá có hiệu lực |
| Value date | Ngày giá trị |
| Posting date | Ngày hạch toán |
| Deal/Quote ID | Báo giá hoặc deal ngoại hối liên quan |
| FX difference code | Phân loại chênh lệch tỷ giá nếu có |
| Reversal/reference ID | Tham chiếu bút toán gốc nếu đảo/hoàn |
| Maker/Approver | Người tạo và người duyệt theo quyền |

### 7.1. Cân bằng theo đồng tiền chức năng

Sổ cái của pháp nhân phải cân bằng theo đồng tiền chức năng theo quy tắc kế toán. Với journal đa tiền tệ, mỗi dòng có thể giữ amount nguyên tệ và functional amount. Các tài khoản control/clearing/FX position được dùng để phản ánh chênh lệch giữa các đồng tiền; không cộng trực tiếp nguyên tệ khác nhau để kiểm tra tổng Nợ/Có.

### 7.2. Sổ phụ theo đồng tiền

Số dư tài khoản khách hàng USD phải được quản lý bằng USD; số dư Nostro EUR bằng EUR. Nếu một tài khoản chỉ được phép giữ một đồng tiền, hệ thống phải từ chối ghi Có sai đồng tiền hoặc tạo giao dịch quy đổi theo sản phẩm. Không để số dư VND và USD cùng nằm trong một số dư không có currency code.

### 7.3. Tài khoản FX position/clearing

Tài khoản vị thế ngoại tệ hoặc clearing có thể dùng để nối bút toán giữa nguồn tiền khách hàng, giao dịch treasury và thanh toán Nostro. Tài khoản này phải có quy tắc đối chiếu, tuổi số dư và điều kiện đóng. Không dùng suspense/FX clearing như tài khoản chứa mọi chênh lệch mà không có owner hoặc thời hạn xử lý.

### 7.4. Giá trị quy đổi không thay thế amount nguyên tệ

Nếu 1.000 USD tương đương 25.000.000 VND tại tỷ giá giao dịch, sổ phụ USD vẫn ghi 1.000 USD. Nếu tỷ giá đánh giá lại cuối ngày thành 25.100 VND/USD, giá trị tương đương kế toán thay đổi thành 25.100.000 VND nhưng số dư nguyên tệ vẫn là 1.000 USD.

## 8. Ví dụ hạch toán khách hàng mua ngoại tệ

Các bút toán dưới đây là ví dụ minh họa, giả định pháp nhân ghi sổ bằng VND. Tài khoản GL cụ thể, cách ghi nhận FX spread và thời điểm ghi nhận doanh thu phải theo chart of accounts, chính sách kế toán và hợp đồng thực tế.

### 8.1. Chuyển từ tài khoản VND sang tài khoản USD cùng ngân hàng

Khách hàng chuyển 25.000.000 VND để mua 1.000 USD theo tỷ giá 25.000 VND/USD. Bỏ qua phí. Tài khoản VND giảm và tài khoản USD tăng.

| Dòng | Tài khoản | Nợ/Có | Nguyên tệ | Giá trị quy đổi VND |
|---|---|---|---:|---:|
| 1 | Tiền gửi thanh toán khách hàng VND | Nợ | 25.000.000 VND | 25.000.000 |
| 2 | Tiền gửi thanh toán khách hàng USD | Có | 1.000 USD | 25.000.000 |
| | **Tổng** | | | **Nợ = Có: 25.000.000 VND** |

Đây là ví dụ quy đổi nội bộ giữa hai nghĩa vụ tiền gửi. Không ghi nhận thêm 1.000 USD vào tài khoản khách hàng lần thứ hai khi xử lý thông điệp xác nhận/retry của cùng giao dịch.

### 8.2. Chuyển 1.000 USD ra ngoài, phí thu bằng VND

Khách hàng có tài khoản VND, yêu cầu ngân hàng bán 1.000 USD để chuyển ra nước ngoài. Tỷ giá bán 25.000 VND/USD, phí 50.000 VND. Tổng debit là 25.050.000 VND.

| Dòng | Tài khoản | Nợ/Có | Nguyên tệ | Giá trị quy đổi VND |
|---|---|---|---:|---:|
| 1 | Tiền gửi khách hàng VND | Nợ | 25.050.000 VND | 25.050.000 |
| 2 | Phải trả thanh toán ngoại tệ/clearing USD | Có | 1.000 USD | 25.000.000 |
| 3 | Thu nhập phí dịch vụ | Có | 50.000 VND | 50.000 |
| | **Tổng** | | | **Nợ = Có: 25.050.000 VND** |

Khi thanh toán Nostro USD:

| Dòng | Tài khoản | Nợ/Có | Nguyên tệ | Giá trị quy đổi VND |
|---|---|---|---:|---:|
| 1 | Phải trả thanh toán ngoại tệ/clearing USD | Nợ | 1.000 USD | 25.000.000 |
| 2 | Nostro USD | Có | 1.000 USD | 25.000.000 |
| | **Tổng** | | | **Nợ = Có: 25.000.000 VND** |

Ví dụ giả định clearing payable và Nostro có cùng giá trị quy đổi tại thời điểm settlement. Nếu giá trị ghi sổ thay đổi giữa booking và settlement, xử lý chênh lệch theo mục 12.

### 8.3. Khách hàng bán USD nhận VND

Khách hàng nhận 1.000 USD từ nước ngoài vào Nostro của ngân hàng và yêu cầu quy đổi sang VND. Ngân hàng mua USD theo tỷ giá 24.800 VND/USD, ghi Có cho khách hàng 24.800.000 VND trước phí. Giả sử giá trị quy đổi ghi sổ của số USD nhận vào tại tỷ giá carrying 24.750 VND/USD là 24.750.000 VND.

| Dòng | Tài khoản | Nợ/Có | Nguyên tệ | Giá trị quy đổi VND |
|---|---|---|---:|---:|
| 1 | Nostro USD | Nợ | 1.000 USD | 24.750.000 |
| 2 | Lỗ chênh lệch tỷ giá đã thực hiện (theo giả định) | Nợ | 50.000 VND | 50.000 |
| 3 | Tiền gửi thanh toán khách hàng VND | Có | 24.800.000 VND | 24.800.000 |
| | **Tổng** | | | **Nợ = Có: 24.800.000 VND** |

Ví dụ này giả định Nostro tăng 1.000 USD với carrying value 24.750.000 VND và nghĩa vụ ghi Có cho khách hàng là 24.800.000 VND; phần thiếu 50.000 VND được ghi nhận là lỗ theo cấu trúc minh họa. Trong thực tế, phần chênh có thể đi qua tài khoản FX position/clearing hoặc tài khoản khác tùy thời điểm deal và cách ghi nhận giá vốn.

### 8.4. Khách hàng nhận USD vào tài khoản USD

Nếu ngân hàng nhận 1.000 USD vào Nostro và ghi Có 1.000 USD vào tài khoản khách hàng USD, số tiền nguyên tệ hai bên khớp. Giá trị quy đổi VND được ghi theo tỷ giá kế toán tại thời điểm ghi nhận; nếu Nostro có carrying value khác, phần chênh xử lý theo chính sách FX.

Không tự động đổi 1.000 USD thành VND chỉ vì đồng tiền chức năng là VND. Khách hàng có tài khoản USD được ghi Có USD nếu điều khoản tài khoản cho phép.

## 9. Hạch toán chuyển tiền ngoại tệ và thanh toán liên ngân hàng

Chuyển tiền ngoại tệ có thể phát sinh khoản phải trả/clearing trước khi Nostro bị ghi Nợ. Cần theo dõi từng trạng thái để tránh ghi nhận settlement hai lần.

### 9.1. Ghi nhận lệnh chuyển USD đã được chấp nhận

Khách hàng chuyển 1.000 USD từ tài khoản USD ra ngân hàng khác. Khi ngân hàng ghi Nợ khách hàng và ghi nhận nghĩa vụ thanh toán:

| Tài khoản | Nợ/Có | Nguyên tệ | Giá trị quy đổi VND |
|---|---|---:|---:|
| Tiền gửi khách hàng USD | Nợ | 1.000 USD | Theo tỷ giá ghi sổ |
| Phải trả chuyển tiền/clearing USD | Có | 1.000 USD | Cùng giá trị quy đổi ban đầu |

Nếu ngân hàng chỉ giữ chỗ trước khi gửi, ledger có thể chưa ghi Nợ; khi đó chỉ có reservation. Hệ thống phải phân biệt hold với posted debit.

### 9.2. Khi Nostro bị ghi Nợ

Khi ngân hàng đại lý xác nhận thanh toán:

| Tài khoản | Nợ/Có | Nguyên tệ |
|---|---|---:|
| Phải trả chuyển tiền/clearing USD | Nợ | 1.000 USD |
| Nostro USD | Có | 1.000 USD |

Giá trị VND của hai dòng có thể khác nếu tỷ giá ghi sổ thay đổi. Phần chênh được xử lý theo chính sách đánh giá lại/settlement; không điều chỉnh số USD khách hàng đã chuyển nếu không có căn cứ.

### 9.3. Chuyển tiền qua ngân hàng trung gian

Nếu giao dịch đi qua một hoặc nhiều ngân hàng trung gian, số tiền beneficiary nhận có thể giảm do phí hoặc bị trả về. Cần lưu gross amount, fee từng bên nếu biết, net amount, đồng tiền từng chặng và reference của từng ngân hàng. Không gộp phí trung gian vào FX difference nếu bản chất là phí dịch vụ.

### 9.4. Chuyển tiền bị trả lại

Nếu payment USD bị trả lại, ngân hàng nhận lại tiền qua Nostro hoặc tài khoản clearing. Chỉ ghi Có lại khách hàng khi tiền hoàn đã được xác nhận và theo điều khoản phí/FX áp dụng. Nếu tỷ giá hoàn khác tỷ giá ban đầu, phải xác định ai chịu chênh lệch theo hợp đồng và nguyên nhân trả tiền; không mặc định luôn hoàn đúng số VND đã ghi Nợ ban đầu.

## 10. Chênh lệch tỷ giá: phân loại nguyên nhân

Chênh lệch tỷ giá không phải một loại duy nhất. Cần xác định nó phát sinh do giao dịch khách hàng, chênh lệch giá mua/bán, thay đổi tỷ giá thị trường, đánh giá lại cuối kỳ, làm tròn hay sai sót xử lý.

| Loại chênh lệch | Nguyên nhân | Cách xử lý điển hình |
|---|---|---|
| Customer spread | Tỷ giá mua/bán khách hàng khác tỷ giá tham chiếu | Theo dõi biên giá/thu nhập FX theo chính sách |
| Treasury execution difference | Tỷ giá hedge/treasury khác tỷ giá khách hàng hoặc giá dự kiến | Ghi nhận kết quả kinh doanh FX/position theo chính sách |
| Realized FX difference | Khoản mục tiền tệ được thanh toán/thu hồi ở tỷ giá khác carrying amount | Ghi nhận chênh lệch đã thực hiện theo chuẩn mực/chính sách |
| Unrealized/revaluation difference | Đánh giá lại khoản mục tiền tệ còn tồn tại tại ngày báo cáo | Ghi nhận lãi/lỗ đánh giá lại theo chính sách |
| Settlement timing difference | Tỷ giá hoặc carrying value thay đổi giữa booking và settlement | Đối chiếu ngày, rate và xử lý chênh lệch |
| Rounding difference | Làm tròn amount/rate ở các bước | Ghi vào tài khoản rounding hoặc phân bổ theo quy tắc |
| Fee difference | Phí ngân hàng đại lý/merchant/đối tác khác dự kiến | Ghi phí riêng, không gọi là FX difference |
| Rate-source mismatch | Hai hệ thống dùng nguồn hoặc timestamp tỷ giá khác nhau | Xác minh nguồn chuẩn, rate ID và điều chỉnh nếu cần |
| Posting error | Sai chiều mua/bán, sai cặp tiền, sai tỷ giá hoặc sai amount | Đảo/điều chỉnh theo quy trình lỗi hạch toán |

### 10.1. Spread không đồng nghĩa realized FX gain

Ngân hàng có thể báo khách hàng tỷ giá bán USD 25.000 VND/USD trong khi tỷ giá treasury tham chiếu là 24.950. Phần chênh 50 VND/USD là spread theo báo giá. Tuy nhiên, kết quả kinh doanh cuối cùng còn phụ thuộc giá vốn ngoại tệ, hedge, thời điểm settlement, chi phí và cách ghi nhận doanh thu. Không kết luận spread bằng lợi nhuận ròng nếu chưa đối chiếu vị thế.

### 10.2. Realized FX difference

Chênh lệch đã thực hiện có thể phát sinh khi thu hồi hoặc thanh toán một khoản mục ngoại tệ có giá trị carrying khác với giá trị quy đổi tại ngày settlement. Cần xác định số lượng ngoại tệ đã thanh toán, carrying amount tương ứng và tỷ giá settlement. Nếu chỉ thanh toán một phần, chỉ tính realized difference cho phần đã thanh toán; phần còn lại tiếp tục được quản lý như khoản mục còn tồn tại.

### 10.3. Unrealized FX difference

Chênh lệch chưa thực hiện phát sinh khi đánh giá lại khoản mục tiền tệ ngoại tệ còn số dư tại ngày báo cáo. Đây là thay đổi giá trị kế toán do tỷ giá, không phải dòng tiền mới từ khách hàng. Cần tách khỏi phí, spread và lỗi hạch toán.

### 10.4. Không ghi chênh lệch tỷ giá để che lỗi

Nếu sai số do nhập nhầm tỷ giá, chọn nhầm chiều mua/bán, sai đồng tiền hoặc gửi lặp, không được đẩy toàn bộ vào tài khoản FX gain/loss để làm cân sổ. Phải xác định lỗi gốc, đảo/điều chỉnh đúng transaction và lưu người phê duyệt.

## 11. Đánh giá lại khoản mục ngoại tệ cuối ngày/cuối kỳ

Đánh giá lại nhằm trình bày đúng giá trị đồng tiền chức năng của các khoản mục tiền tệ ngoại tệ còn tồn tại. Phạm vi, tỷ giá và tài khoản ghi nhận phải theo chuẩn mực kế toán, quy định địa phương và chính sách ngân hàng áp dụng.

### 11.1. Khoản mục tiền tệ và phi tiền tệ

Khoản mục tiền tệ thường là tiền mặt, tiền gửi, phải thu/phải trả và nghĩa vụ nhận/trả một số tiền cố định hoặc xác định được bằng ngoại tệ. Tài sản phi tiền tệ đo theo giá gốc có thể không được đánh giá lại theo cùng cách. Không áp dụng một rule revaluation cho mọi tài sản chỉ vì có đồng tiền ngoại tệ trong mô tả.

### 11.2. Ví dụ đánh giá lại tài sản Nostro USD

Giả sử ngân hàng có 100.000 USD trong Nostro. Carrying amount trước đánh giá là 2.470.000.000 VND, tương ứng 24.700 VND/USD. Tỷ giá closing được phê duyệt là 24.850 VND/USD:

- Giá trị mới = 100.000 × 24.850 = 2.485.000.000 VND.
- Giá trị tăng = 15.000.000 VND.
- Nếu khoản mục được đánh giá lại theo chính sách, ghi tăng tài sản Nostro và ghi nhận lãi đánh giá lại 15.000.000 VND.

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Nostro USD - điều chỉnh giá trị quy đổi | 15.000.000 | |
| Lãi chênh lệch tỷ giá đánh giá lại | | 15.000.000 |
| **Tổng** | **15.000.000** | **15.000.000** |

Số dư nguyên tệ vẫn là 100.000 USD. Chỉ giá trị quy đổi VND thay đổi.

### 11.3. Ví dụ đánh giá lại khoản phải trả USD

Ngân hàng có nghĩa vụ phải trả 100.000 USD, carrying amount 2.470.000.000 VND. Closing rate tăng từ 24.700 lên 24.850 VND/USD; nghĩa vụ VND tăng thêm 15.000.000 VND.

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Lỗ chênh lệch tỷ giá đánh giá lại | 15.000.000 | |
| Phải trả USD - điều chỉnh giá trị quy đổi | | 15.000.000 |
| **Tổng** | **15.000.000** | **15.000.000** |

### 11.4. Đánh giá lại theo từng đồng tiền và tài khoản

Hệ thống cần xác định số dư nguyên tệ tại thời điểm cutoff, tỷ giá closing, carrying amount, số tiền đánh giá lại và journal. Không đánh giá lại một khoản mục đã tất toán hoặc đã được xử lý bằng giao dịch đảo mà vẫn còn trong danh sách số dư. Không đánh giá trùng cùng một position qua nhiều sổ phụ.

### 11.5. Reversal bút toán đánh giá lại

Một số chính sách ghi bút toán đánh giá lại tự đảo đầu kỳ sau; một số chính sách cập nhật carrying amount và xử lý khi settlement. Cần quy định rõ cơ chế để tránh vừa tự đảo vừa ghi nhận chênh lệch settlement trên carrying amount đã được cập nhật. Mỗi revaluation batch cần có ngày, rate set, version và reversal reference nếu áp dụng.

### 11.6. Tỷ giá closing và nguồn dữ liệu

Tỷ giá closing phải có nguồn được phê duyệt, timestamp, cặp tiền, chiều/đơn vị và quy tắc ngày nghỉ. Nếu thiếu tỷ giá của một cặp tiền, dùng fallback chỉ khi chính sách cho phép; ghi rõ nguồn thay thế và cảnh báo. Không tự lấy tỷ giá khách hàng của giao dịch gần nhất làm closing rate.

## 12. Chênh lệch giữa booking và settlement

Một giao dịch có thể được ghi nhận theo tỷ giá giao dịch, sau đó thanh toán ngoại tệ vào ngày khác. Nếu giá trị đồng tiền chức năng của khoản phải trả/phải thu thay đổi, ngân hàng có thể phát sinh chênh lệch đã thực hiện hoặc điều chỉnh theo chuẩn mực.

### 12.1. Ví dụ khoản phải trả USD

Ngân hàng ghi nhận khoản phải trả 1.000 USD ở carrying rate 25.000 VND/USD, tương đương 25.000.000 VND. Đến settlement, carrying amount được xác định theo rate 25.100 VND/USD, tương đương 25.100.000 VND. Nếu chính sách yêu cầu remeasure trước settlement, phần tăng nghĩa vụ 100.000 VND được ghi nhận là lỗ FX/điều chỉnh tương ứng. Khi thanh toán, debit payable 1.000 USD và credit Nostro 1.000 USD theo giá trị carrying hiện tại.

### 12.2. Ví dụ thu hồi khoản phải thu USD

Ngân hàng có khoản phải thu 1.000 USD, carrying 25.000.000 VND. Khi thu USD, giá trị quy đổi theo tỷ giá settlement là 25.100.000 VND. Nếu thu đủ 1.000 USD, khoản phải thu được tất toán và chênh lệch 100.000 VND được xử lý theo chính sách FX. Nếu chỉ thu 600 USD, phần đã thu được xử lý realized; 400 USD còn lại tiếp tục là khoản phải thu ngoại tệ và được đánh giá theo quy tắc.

### 12.3. Không thay tỷ giá khách hàng sau khi đã chốt

Nếu khách hàng đã chấp nhận tỷ giá cố định, việc tỷ giá thị trường thay đổi trước settlement không tự cho phép ngân hàng thu thêm tiền khách hàng. Ngân hàng quản lý rủi ro/hedge và chênh lệch trên vị thế của mình. Chỉ điều chỉnh số tiền khách hàng khi hợp đồng quy định tỷ giá thả nổi hoặc điều kiện thay đổi hợp lệ.

### 12.4. Giao dịch forward

Giao dịch kỳ hạn có tỷ giá và ngày đáo hạn được thỏa thuận trước. Cần theo dõi deal ID, notional, currency pair, forward rate, value date, collateral/margin và nghĩa vụ thanh toán. Giá trị hợp lý của hợp đồng có thể thay đổi trước ngày đáo hạn theo chuẩn mực/chính sách; không dùng tỷ giá spot hiện tại để thay thế forward rate đã chốt khi thực hiện nghĩa vụ.

## 13. Giao dịch một phần, nhiều lần và phần dư ngoại tệ

Một nghĩa vụ ngoại tệ có thể được thanh toán nhiều lần. Hệ thống phải theo dõi amount gốc, amount đã thanh toán, amount còn lại và chênh lệch tỷ giá trên từng phần.

### 13.1. Thanh toán một phần

Khoản phải trả 1.000 USD được thanh toán 600 USD trước. Khi đó:

| Chỉ tiêu | Số tiền |
|---|---:|
| Nghĩa vụ ban đầu | 1.000 USD |
| Đã settlement | 600 USD |
| Còn phải trả | 400 USD |

Chỉ 600 USD được chuyển khỏi khoản phải trả; 400 USD vẫn tồn tại. Chênh lệch FX đã thực hiện chỉ tính cho 600 USD theo carrying amount tương ứng; 400 USD được quản lý và đánh giá lại theo quy tắc.

### 13.2. Thanh toán nhiều đợt theo cùng hợp đồng

Nếu hợp đồng quy định ba đợt 300, 300 và 400 USD, mỗi đợt có payment reference riêng nhưng liên kết cùng obligation/contract ID. Không xem ba lần thanh toán là retry. Cần kiểm tra tổng đã trả không vượt nghĩa vụ và không trả trùng một installment.

### 13.3. Số tiền thực nhận khác số tiền gửi

Ngân hàng trung gian có thể khấu trừ phí hoặc trả thiếu. Ghi nhận amount sent, intermediary fee nếu biết, amount received và residual receivable/payable. Không tự ghi giảm nghĩa vụ gốc bằng số tiền ròng nếu hợp đồng quy định người trả phải chịu phí và nghĩa vụ vẫn là số tiền gộp.

### 13.4. Partial reversal/return

Nếu chỉ một phần payment được trả lại, liên kết return với payment gốc và ghi nhận số tiền hoàn thực tế. Phần đã thanh toán thành công vẫn giữ trạng thái settled; phần trả lại trở thành nghĩa vụ/receivable cần xử lý. Không đảo toàn bộ payment khi chỉ một phần bị trả.

## 14. Ngoại tệ trong tiền gửi, khoản vay và thu nợ

Sản phẩm tiền gửi và tín dụng ngoại tệ cần giữ đúng đồng tiền hợp đồng, đồng tiền tài khoản thu/chi và cách quy đổi khi khách hàng trả bằng đồng tiền khác.

### 14.1. Tiền gửi ngoại tệ

Tiền gửi USD phải theo dõi gốc USD, lãi USD, ngày đến hạn và điều kiện rút. Nếu khách hàng rút bằng VND theo thỏa thuận quy đổi, cần áp dụng tỷ giá/chiều giá được công bố tại thời điểm quy đổi. Không tự đổi số dư tiền gửi USD sang VND trong sổ phụ trước khi khách hàng yêu cầu hoặc điều khoản sản phẩm cho phép.

### 14.2. Khoản vay ngoại tệ

Khoản vay gốc 100.000 USD phải theo dõi dư nợ gốc, lãi, phí, kỳ hạn và lịch trả bằng USD. Báo cáo VND cần quy đổi theo tỷ giá báo cáo, nhưng nghĩa vụ hợp đồng của khách hàng vẫn là USD nếu hợp đồng không quy định chuyển đổi.

### 14.3. Khách hàng trả nợ bằng đồng tiền khác

Nếu khách hàng có dư nợ USD nhưng thanh toán bằng VND, ngân hàng phải xác định tỷ giá trả nợ, ngày áp dụng, thành phần được thanh toán và số USD tương ứng. Nếu thu 25.000.000 VND theo tỷ giá 25.000 VND/USD, giá trị thanh toán là 1.000 USD trước phí. Nếu tỷ giá thay đổi hoặc khách hàng chỉ trả một phần, tính phần dư nợ USD còn lại và chênh lệch theo chính sách.

### 14.4. Waterfall thu nợ đa tiền tệ

Nếu khoản vay có gốc/lãi/phí bằng USD nhưng tiền nhận bằng VND, trước hết xác định số tiền USD quy đổi theo tỷ giá được phép; sau đó phân bổ theo waterfall hợp đồng: phí, lãi đến hạn, lãi quá hạn, gốc hoặc thứ tự đã thỏa thuận. Không tự phân bổ theo thứ tự tài khoản kế toán nếu khác điều khoản tín dụng. Phần VND dư sau quy đổi được xử lý theo quy tắc làm tròn/hoàn trả.

### 14.5. Miễn giảm và cơ cấu khoản vay

Miễn/giảm lãi, phí hoặc cơ cấu nợ có thể cần phê duyệt riêng. Nếu khoản vay ngoại tệ được cơ cấu nhưng khách hàng trả bằng VND, phải xác định tỷ giá áp dụng cho từng kỳ, ngày hiệu lực, số dư nguyên tệ và phần chênh. Không dùng tỷ giá hiện tại để sửa ngược lịch sử dư nợ nếu không có nghiệp vụ chuyển đổi nợ được phê duyệt.

## 15. Hạch toán phí và thuế bằng nhiều đồng tiền

Phí có thể được định giá bằng một đồng tiền nhưng thu bằng đồng tiền khác. Cần xác định phí gross, currency, FX rate, tax, net amount và tài khoản thu nhập/thuế phải trả.

### 15.1. Phí USD thu từ tài khoản VND

Nếu phí dịch vụ 2 USD và tỷ giá thu phí 25.000 VND/USD, số tiền phí quy đổi là 50.000 VND. Ghi Nợ khách hàng VND 50.000 và Có thu nhập phí theo chính sách. Nếu thuế áp dụng, tách phần thuế phải nộp; không ghi toàn bộ gross fee thành thu nhập ròng.

### 15.2. Phí USD thu từ tài khoản USD

Nếu tài khoản khách hàng là USD, thu 2 USD trực tiếp bằng USD; functional amount được quy đổi theo tỷ giá kế toán tại thời điểm ghi nhận. Không tạo giao dịch đổi VND sang USD nếu phí đã được định danh và thu bằng USD.

### 15.3. Phí ngân hàng đại lý

Phí bị ngân hàng trung gian trừ khỏi Nostro cần được đối chiếu với payment reference, statement và điều khoản chịu phí. Nếu ngân hàng phải chịu phí, ghi chi phí; nếu khách hàng chịu, ghi khoản phải thu/thu phí theo hợp đồng. Không làm giảm số tiền principal của giao dịch trong sổ nghiệp vụ nếu phí là khoản riêng.

### 15.4. Thuế và khấu trừ

Thuế/withholding cần có căn cứ, loại thuế, tỷ lệ, đồng tiền và ngày áp dụng. Nếu phải quy đổi sang đồng tiền chức năng để ghi nhận nghĩa vụ thuế, lưu tỷ giá và nguồn. Không tự tính thuế từ spread hoặc phí nếu chưa có quy tắc thuế áp dụng.

## 16. Đảo, hoàn và sửa sai giao dịch ngoại tệ

Giao dịch ngoại tệ đã ghi sổ phải được đảo hoặc điều chỉnh bằng bút toán có tham chiếu. Không xóa lịch sử hoặc sửa tỷ giá cũ mà không để lại dấu vết.

### 16.1. Đảo trước settlement

Nếu lệnh bị từ chối trước khi tiền đi, ngân hàng có thể giải phóng hold và đảo các bút toán pending/clearing theo quy trình. Nếu khách hàng đã bị ghi Nợ, phải ghi Có hoàn tương ứng và đối chiếu tài khoản clearing. Tỷ giá hoàn phụ thuộc việc giao dịch đã được chốt hay chỉ là reservation; không áp dụng một cách tính cho mọi trạng thái.

### 16.2. Hoàn sau settlement

Nếu tiền đã đi và ngân hàng nhận được return/refund, ghi nhận tiền về theo đồng tiền thực nhận, phí bị giữ và chênh lệch FX. Nếu khách hàng được hoàn bằng VND trong khi payment gốc là USD, phải xác định tỷ giá hoàn theo hợp đồng/quy tắc và ghi rõ số USD đã thu hồi cùng số VND ghi Có.

### 16.3. Sửa sai tỷ giá

Nếu dùng sai rate type, sai chiều bid/ask hoặc sai timestamp, cần xác định ảnh hưởng khách hàng, số dư nguyên tệ, functional amount, phí và P&L. Điều chỉnh có thể cần bút toán đảo và bút toán đúng, hoặc journal điều chỉnh được phê duyệt. Không sửa trực tiếp rate của journal đã posted nếu làm mất dấu vết.

### 16.4. Sai đồng tiền

Nếu ghi Có 1.000 EUR vào tài khoản USD do mapping sai, cần xác định tiền thực nhận, khả năng trả lại/đổi tiền, quyền của khách hàng và trạng thái thanh toán. Không đơn giản đổi currency code trên dòng sổ phụ đã ghi; phải xử lý bằng giao dịch đảo/điều chỉnh có tham chiếu và bút toán tương ứng.

### 16.5. Reversal của đánh giá lại

Nếu revaluation batch được tự đảo đầu kỳ sau, phải kiểm tra journal reversal đã hoàn tất trước khi chạy batch mới. Nếu chính sách cập nhật carrying value trực tiếp, không tạo reversal bổ sung. Một position không được đồng thời giữ cả giá trị cũ và giá trị mới trong cùng phép tính.

## 17. Retry, idempotency và hai giao dịch ngoại tệ độc lập

Giao dịch ngoại tệ có rủi ro đặc biệt khi retry vì tỷ giá có thể đã hết hạn hoặc đã thay đổi. Ngân hàng phải phân biệt yêu cầu gửi lại cùng deal với yêu cầu khách hàng tạo một giao dịch mới.

| Tình huống | Dấu hiệu | Xử lý đúng | Tác động tiền |
|---|---|---|---|
| Retry cùng lệnh sau timeout | Cùng transaction/deal ID, idempotency key và payload | Tra cứu trạng thái gốc; trả kết quả hiện có | Một lần debit/credit và một lần sử dụng quote |
| Cùng lệnh nhưng quote đã hết hạn trước khi chấp nhận | Cùng instruction nhưng chưa có deal lock hợp lệ | Lấy quote mới và yêu cầu khách hàng chấp nhận nếu cần | Không dùng rate hết hạn |
| Retry sau khi đã khóa tỷ giá | Cùng deal ID và quote đã được chấp nhận | Tiếp tục cùng deal theo rate đã khóa, không tạo deal mới | Không đổi amount hoặc rate do retry |
| Cùng ID nhưng payload/rate thay đổi | ID cũ, amount/currency/beneficiary/quote khác | Từ chối xung đột; tạo version hoặc deal mới theo chính sách | Không ghi đè giao dịch gốc |
| Hai giao dịch độc lập | Hai deal/transaction ID, hai chỉ thị riêng | Xử lý riêng, kiểm tra số dư/hạn mức và rate từng giao dịch | Có thể có hai lần debit/credit hợp lệ |
| Hai giao dịch độc lập cùng tài khoản và cùng cặp tiền | ID riêng, hai quote/chỉ thị | Không gộp chỉ vì amount/currency giống nhau | Hai bộ bút toán riêng |
| Một deal có nhiều lần settlement | Cùng deal ID, settlement references riêng, amount từng phần | Theo dõi đã settle/còn lại | Không coi mỗi settlement là deal mới |
| Return rồi giao dịch thay thế | Payment cũ có return cuối, payment mới có ID mới | Liên kết replaces/retry context và kiểm tra tiền đã về | Ghi nhận return và payment mới riêng |

### 17.1. Retry cùng deal đã khóa tỷ giá

Khách hàng chấp nhận quote 25.000 VND/USD cho 1.000 USD. Ngân hàng đã tạo deal ID và ghi nhận lệnh nhưng ứng dụng timeout trước khi hiển thị biên nhận. Khi khách hàng gửi lại cùng instruction/deal reference, hệ thống phải trả trạng thái gốc và tiếp tục cùng deal; không lấy tỷ giá hiện tại để tạo deal thứ hai hoặc ghi Nợ thêm 25.000.000 VND.

### 17.2. Retry khi chưa chốt quote

Nếu khách hàng chỉ mở màn hình báo giá nhưng chưa chấp nhận, không có deal đã khóa. Khi gửi lại sau khi quote hết hạn, ngân hàng phải báo giá mới và cho khách hàng xác nhận. Không coi thao tác xem quote là giao dịch mua bán ngoại tệ đã hoàn tất.

### 17.3. Hai giao dịch độc lập cùng tài khoản

Khách hàng tạo hai deal riêng: mua 1.000 USD và mua 500 USD, mỗi deal có quote/ID riêng. Nếu tài khoản đủ 37.500.000 VND theo tỷ giá 25.000 VND/USD và phí được tính riêng, ngân hàng có thể thực hiện cả hai. Tổng USD nhận là 1.500 USD; tổng VND principal là 37.500.000. Đây là hai giao dịch hợp lệ, không phải retry.

### 17.4. Không gộp theo số tiền và tỷ giá giống nhau

Hai lệnh có thể được tạo cùng lúc, cùng số tiền, cùng tỷ giá nhưng phục vụ hai nghĩa vụ riêng. Cần kiểm tra ID, quote acceptance, contract/reference và approval. Không gộp thành một giao dịch hoặc bỏ một journal chỉ vì các giá trị trùng nhau.

## 18. Giao dịch UNKNOWN và đối soát đa tiền tệ

UNKNOWN xuất hiện khi ngân hàng chưa nhận được kết quả cuối từ payment rail, Nostro, ngân hàng đại lý hoặc hệ thống sổ cái. Với giao dịch ngoại tệ, cần theo dõi đồng thời số tiền nguyên tệ, giá trị quy đổi, tỷ giá khóa, tỷ giá ghi sổ và khoản chênh lệch đang chờ xử lý.

### 18.1. Các câu hỏi phải xác minh

- Khách hàng đã chấp nhận quote/deal chưa; quote còn hiệu lực tại thời điểm chấp nhận không?
- Deal ID và transaction ID đã được tạo chưa?
- Tài khoản nguồn đã bị giữ chỗ hay ghi Nợ?
- Số tiền nguyên tệ đã được gửi qua clearing/Nostro chưa?
- Nostro đã bị ghi Nợ/Có chưa và ngày giá trị là ngày nào?
- Đối tác đã xác nhận nhận/settle/return chưa?
- Có phí ngân hàng trung gian hoặc khoản khấu trừ không?
- Tỷ giá ghi sổ và tỷ giá settlement đang dùng là loại nào?
- Có partial settlement hoặc phần dư chưa thanh toán không?
- Có bút toán FX difference/rounding đang chờ đối soát không?

### 18.2. Quy tắc xử lý UNKNOWN

1. Giữ nguyên transaction ID, deal ID, quote ID và payment reference gốc.
2. Không tạo deal/payment mới bằng mã khác chỉ vì chưa có ACK.
3. Tra cứu transaction journal, reservation, customer account, clearing, Nostro và statement ngân hàng đại lý.
4. Xác định tiền nguyên tệ đã đi hay chưa; không suy ra từ số tiền quy đổi VND.
5. Nếu settlement thành công, cập nhật trạng thái và ghi nhận các dòng tiền một lần.
6. Nếu bị return, ghi nhận số tiền/đồng tiền thực nhận và xử lý FX difference theo chính sách.
7. Nếu partial settlement, cập nhật phần đã thanh toán và phần còn lại.
8. Nếu chưa rõ, giữ UNKNOWN, ghi tuổi ngoại lệ, owner và deadline tra soát.

### 18.3. Không giải phóng hold hoặc deal exposure quá sớm

Nếu Nostro chưa xác nhận nhưng payment có thể đã đi, không giải phóng hold hoặc ghi thất bại trước khi tra soát. Nếu quote/deal đã khóa và khách hàng có nghĩa vụ theo hợp đồng, không hủy deal chỉ vì phản hồi chậm. Quyết định hủy/đảo phải dựa trên trạng thái thực tế và điều khoản.

### 18.4. Đối soát tỷ giá

Khi amount gửi, amount nhận hoặc functional amount khác nhau, kiểm tra rate type, source, timestamp, value date, spread, fee, rounding và partial settlement. Không ghi toàn bộ residual vào FX gain/loss trước khi xác định nguyên nhân.

## 19. Đối soát cuối ngày và cuối kỳ

Đối soát đa tiền tệ phải nối sổ phụ theo currency, sổ cái functional currency, deal register, rate table, Nostro statement, clearing, phí và revaluation batch.

| Nguồn dữ liệu | Nội dung cần đối chiếu |
|---|---|
| Customer account subledger | Số dư nguyên tệ, giao dịch Nợ/Có, hold, phí và ngày giá trị |
| Transaction/deal register | Transaction ID, deal ID, quote ID, cặp tiền, amount, rate và trạng thái |
| FX rate table | Rate type, source, bid/ask, timestamp, value date, version và override |
| Treasury deal/position | Deal ID, notional, currency pair, rate, maturity và hedge/offset |
| GL journal | Functional amount, debit/credit, FX account, fee income/expense và reversal |
| FX position/clearing | Số dư theo từng currency, tuổi khoản treo và reference |
| Nostro statement | Số tiền nguyên tệ, value date, bank reference, fee, debit/credit và balance |
| Payment/clearing | Payment ID, settlement, partial, return, refund và UNKNOWN |
| Fee/tax register | Gross fee, fee currency, FX conversion, tax và net income |
| Revaluation register | Position, closing rate, carrying amount, revaluation delta và reversal |
| Rounding register | Giao dịch nguồn, amount chưa làm tròn, amount đã làm tròn và residual |
| Exception register | Rate mismatch, currency mismatch, stale rate, duplicate, UNKNOWN và owner |

### 19.1. Đối chiếu số dư nguyên tệ

Với từng tài khoản/currency:

Opening foreign currency balance + foreign currency credits - foreign currency debits = closing foreign currency balance.

Phải đối chiếu cả giao dịch đã posted, khoản giữ và giao dịch đang chờ theo đúng bucket. Không cộng reservation vào ledger balance nếu sản phẩm chỉ quản lý reservation ngoài sổ cái.

### 19.2. Đối chiếu giá trị đồng tiền chức năng

Tổng functional amount của các journal phải cân bằng theo quy tắc kế toán. Nếu có chênh lệch, phân tích theo transaction ID, rate, currency, rounding, fee và tài khoản FX clearing. Không chỉ so tổng VND toàn ngân hàng vì lỗi ở một cặp tiền có thể bị bù trừ bởi lỗi khác.

### 19.3. Đối chiếu Nostro

Đối chiếu opening balance, debit, credit, fee, value date, bank reference và closing balance theo từng currency. Các dòng statement không có payment reference cần được tra soát; các payment đã gửi nhưng chưa xuất hiện trên statement phải nằm trong danh sách outstanding/UNKNOWN.

### 19.4. Đối chiếu revaluation

Đối chiếu position nguyên tệ, carrying amount trước revaluation, closing rate, amount sau revaluation, FX gain/loss và journal ID. Kiểm tra không có position đã đóng nhưng vẫn được đánh giá lại; không đánh giá trùng cùng position ở nhiều sổ.

### 19.5. Danh sách ngoại lệ cuối ngày

Báo cáo cần có transaction/deal ID, currency pair, source/destination currency, amount, customer rate, accounting rate, rate source/time, functional amount, payment reference, Nostro status, fee, rounding residual, FX difference, outstanding amount, UNKNOWN age và owner. Các cảnh báo gồm stale rate, quote expired, amount mismatch, currency mismatch, duplicate debit, partial settlement quá hạn, Nostro lệch, FX clearing treo và revaluation chưa đảo/ghi nhận.

## 20. Tải cao, độ trễ và tính đúng số dư

Trong thời điểm cao điểm, nhiều giao dịch ngoại tệ có thể được báo giá, chấp nhận, ghi sổ và thanh toán đồng thời. Một tài khoản VND có thể mua ngoại tệ qua nhiều lệnh; một Nostro có thể phục vụ nhiều payment; tỷ giá có thể cập nhật liên tục. Hệ thống phải giữ đúng quote, amount, reservation, currency position và journal.

### 20.1. Độ trễ theo mốc nghiệp vụ

Theo dõi riêng:

- Thời gian lấy tỷ giá và xác định nguồn giá hợp lệ.
- Thời gian tạo quote, thời gian hiển thị và thời hạn khách hàng chấp nhận.
- Thời gian khóa deal và xác nhận số tiền cuối.
- Thời gian kiểm tra số dư/hạn mức và tạo reservation.
- Thời gian ghi journal đa tiền tệ và cập nhật sổ phụ.
- Thời gian gửi payment/clearing và nhận ACK/NAK.
- Thời gian cập nhật Nostro và settlement.
- Thời gian xử lý partial settlement, return và refund.
- Thời gian chạy revaluation và đối soát cuối ngày.

Chỉ tiêu p95/p99 cần được cấu hình theo kênh, cặp tiền, loại sản phẩm và SLA. Tỷ giá được hiển thị phải có độ mới trong giới hạn; nếu feed giá chậm, giao dịch cần được chặn hoặc dùng nguồn dự phòng được phê duyệt. Không hy sinh tính đúng của tỷ giá/amount để rút ngắn thời gian phản hồi.

### 20.2. Tính đúng khi nhiều lệnh đồng thời

- Mỗi quote/deal phải gắn đúng transaction ID và chỉ được chấp nhận một lần theo điều kiện.
- Một retry cùng deal ID không được khóa lại tỷ giá khác hoặc ghi Nợ lần hai.
- Hai deal độc lập phải kiểm tra số dư/hạn mức lũy kế và được ghi sổ riêng.
- Không cho hai lệnh cùng sử dụng một số dư khả dụng cũ để vượt số dư.
- Reservation phải chuyển thành debit hoặc release đúng một lần.
- Mỗi journal phải lưu amount nguyên tệ và functional amount theo rate/version được phê duyệt.
- Cặp tiền và chiều mua/bán phải nhất quán giữa quote, payment và journal.
- Fee currency phải tách khỏi principal; không gửi phí thành amount beneficiary ngoài chỉ thị.
- Làm tròn theo currency precision; residual được hạch toán theo chính sách.
- Partial settlement chỉ giảm outstanding amount theo số thực thanh toán.
- UNKNOWN không được coi là thất bại và không được retry bằng deal/payment ID mới trước khi đối soát.
- Revaluation chỉ chạy một lần cho đúng position và ngày báo cáo.

### 20.3. Đối soát khi phản hồi chậm

Nếu Nostro/đối tác phản hồi chậm, giữ payment reference và deal ID gốc. Tra cứu statement, SWIFT/clearing, nostro transaction log và tài khoản khách hàng. Nếu tiền đã đi, không gửi lại; nếu chưa có kết quả, giữ UNKNOWN và owner. Nếu có return, ghi nhận đồng tiền và số tiền thực về; xử lý tỷ giá hoàn theo hợp đồng và chính sách.

## 21. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Khách hàng chuyển 25.000.000 VND mua 1.000 USD ở 25.000 VND/USD | Tính đúng 1.000 USD; số tiền principal ghi Nợ là 25.000.000 VND trước phí |
| AC-02 | Khách hàng mua USD, phí 50.000 VND thu riêng | Tổng debit 25.050.000 VND; payment vẫn là 1.000 USD |
| AC-03 | Khách hàng bán 1.000 USD ở tỷ giá mua 24.800 VND/USD | Giá trị quy đổi gộp là 24.800.000 VND trước phí |
| AC-04 | Giao dịch có tài khoản nguồn VND và settlement USD | Lưu riêng source currency VND, settlement currency USD và functional amount |
| AC-05 | Tài khoản khách hàng USD nhận 1.000 USD | Sổ phụ ghi đúng 1.000 USD; không tự đổi sang VND chỉ vì functional currency là VND |
| AC-06 | Tỷ giá được niêm yết 25.000 VND/USD | Hệ thống nhân USD với rate để tính VND và chia VND cho rate để tính USD |
| AC-07 | Giao dịch mua/bán USD | Chọn đúng chiều ngân hàng bán USD hay mua USD; không đảo bid/ask |
| AC-08 | Quote hết hạn trước khi khách hàng chấp nhận | Không dùng rate hết hạn; lấy quote mới và yêu cầu xác nhận nếu cần |
| AC-09 | Khách hàng chấp nhận quote còn hiệu lực | Lưu quote ID, timestamp, rate, amount và acceptance gắn với deal |
| AC-10 | Retry cùng deal sau timeout | Tra cứu deal gốc; không tạo deal mới, không khóa rate khác và không debit lần hai |
| AC-11 | Cùng deal ID nhưng payload đổi amount/currency | Từ chối xung đột; không ghi đè quote/deal gốc |
| AC-12 | Hai giao dịch độc lập cùng cặp tiền và cùng amount | Tạo hai deal/transaction ID và hai bộ bút toán riêng |
| AC-13 | Tỷ giá khách hàng khác tỷ giá treasury | Lưu hai rate riêng và xác định spread/FX result theo chính sách |
| AC-14 | Phí thu bằng VND cho payment USD | Ghi principal và fee riêng; không cộng fee vào amount USD gửi beneficiary |
| AC-15 | Phí thu bằng USD từ tài khoản USD | Ghi Nợ phí USD riêng; functional amount quy đổi theo rate kế toán |
| AC-16 | OUR/SHA/BEN được chọn | Áp dụng đúng phân bổ phí; thông báo phần phí trung gian có thể phát sinh theo tuyến |
| AC-17 | Rate source bị stale quá ngưỡng | Chặn giao dịch hoặc dùng nguồn fallback được phê duyệt; ghi source và cảnh báo |
| AC-18 | Tỷ giá chéo EUR/JPY dùng EUR/USD và USD/JPY | Lưu hai rate cấu thành, chiều bid/ask và tỷ giá chéo tái lập được |
| AC-19 | Amount đích có phần lẻ nhỏ hơn đơn vị tiền | Làm tròn theo currency precision và quy tắc sản phẩm; lưu residual |
| AC-20 | Tỷ giá hiển thị được làm tròn | Tính toán dùng rate giao dịch đầy đủ; rate đã chấp nhận có thể truy xuất |
| AC-21 | Journal đa tiền tệ được tạo | Mỗi dòng có transaction amount/currency và functional amount/currency |
| AC-22 | Journal ghi nợ VND, ghi có USD | Cân bằng theo functional currency và giữ nguyên số tiền từng đồng tiền |
| AC-23 | Chuyển nội bộ VND sang USD 1.000 USD ở rate 25.000 | Debit tiền gửi VND 25 triệu, credit tiền gửi USD 1.000 USD với functional equivalent khớp |
| AC-24 | Chuyển 1.000 USD ra ngoài từ tài khoản VND, fee 50.000 VND | Debit khách hàng 25.050.000 VND; credit payable 1.000 USD tương đương 25 triệu và fee income 50.000 VND |
| AC-25 | Nostro xác nhận thanh toán 1.000 USD | Debit clearing payable USD và credit Nostro USD đúng một lần |
| AC-26 | Nostro statement có phí trung gian | Ghi fee riêng theo người chịu phí; không gộp vào FX difference |
| AC-27 | Giao dịch USD được ghi sổ nhưng chưa settlement qua đêm | Theo dõi payable/receivable USD và đánh giá lại nếu chính sách yêu cầu |
| AC-28 | Khoản mục tiền tệ USD 100.000 có carrying rate 24.700 và closing rate 24.850 | Tính revaluation delta 15.000.000 VND theo giả định |
| AC-29 | Tài sản Nostro USD tăng giá trị quy đổi khi revaluation | Debit tài sản và credit FX gain theo chính sách; nguyên tệ không đổi |
| AC-30 | Khoản phải trả USD tăng giá trị quy đổi khi revaluation | Credit liability và debit FX loss theo chính sách; nguyên tệ không đổi |
| AC-31 | Position đã tất toán trước ngày revaluation | Không đánh giá lại như số dư còn tồn tại |
| AC-32 | Revaluation batch được tự đảo đầu kỳ sau | Lưu batch/reversal ID; không đảo trùng hoặc tính carrying amount hai lần |
| AC-33 | Thanh toán 600 USD trên payable 1.000 USD | Outstanding còn 400 USD; realized FX chỉ tính phần 600 USD đã settle |
| AC-34 | Payment 1.000 USD bị return một phần 300 USD | Ghi nhận return 300 USD và residual 700 USD theo trạng thái thực tế |
| AC-35 | Khách hàng vay 100.000 USD trả nợ bằng VND | Quy đổi theo rate/ngày được hợp đồng cho phép; phân bổ waterfall và giữ dư nợ USD |
| AC-36 | Khách hàng nhận 1.000 USD vào tài khoản USD | Ghi Có 1.000 USD; không quy đổi nếu không có yêu cầu/điều khoản |
| AC-37 | Sai chiều bid/ask được phát hiện sau posting | Đảo/điều chỉnh có phê duyệt và tham chiếu journal gốc; không sửa mất lịch sử |
| AC-38 | Ghi nhầm EUR vào tài khoản USD | Không sửa currency code trực tiếp; điều tra và ghi bút toán đảo/điều chỉnh đúng |
| AC-39 | Payment UNKNOWN, Nostro chưa có ACK | Giữ reference gốc, tra cứu; không gửi payment mới bằng mã khác |
| AC-40 | Payment đã ghi Nợ khách hàng nhưng clearing chưa rõ | Không ghi Nợ lần hai và không hoàn tự động; giữ UNKNOWN và đối soát |
| AC-41 | Nostro xác nhận settlement sau khi UNKNOWN | Cập nhật payment gốc, clearing payable và Nostro một lần |
| AC-42 | Quote/deal đã khóa nhưng market rate thay đổi trước settlement | Giữ rate khách hàng đã chốt theo hợp đồng; xử lý market/hedge difference ở vị thế ngân hàng |
| AC-43 | Hai deal độc lập đồng thời dùng cùng tài khoản VND | Kiểm tra số dư và hạn mức lũy kế; không vượt số dư khả dụng |
| AC-44 | Fee USD được thu bằng VND | Tính theo rate được phê duyệt, lưu fee currency/rate và số VND thu |
| AC-45 | Revaluation thiếu rate cho một currency pair | Dùng fallback chỉ khi được phép; ghi nguồn thay thế và cảnh báo, nếu không thì đưa ngoại lệ |
| AC-46 | Tổng số tiền từng giao dịch sau rounding khác tổng batch trước rounding | Báo cáo residual theo chính sách; sổ phụ và GL vẫn đối chiếu được |
| AC-47 | Return được ghi nhận sau settlement | Ghi dòng tiền hoàn riêng có reference gốc; không xóa payment ban đầu |
| AC-48 | Giao dịch có nhiều partial settlement | Mỗi settlement giảm outstanding đúng amount; không coi là payment/deal mới không liên quan |
| AC-49 | Tải cao có nhiều retry cùng deal ID | Một deal chỉ có một lần sử dụng quote và một tác động debit/credit |
| AC-50 | Tải cao có hai deal độc lập cùng tài khoản | Hai giao dịch được kiểm tra và ghi sổ riêng; số dư/hạn mức lũy kế chính xác |
| AC-51 | Tải cao có nhiều cặp tiền và tỷ giá cập nhật liên tục | Mỗi giao dịch dùng đúng rate version/timestamp đã chấp nhận; p95/p99 theo SLA |
| AC-52 | Đối soát cuối ngày có FX clearing treo | Báo currency, amount, rate, reference, tuổi khoản treo và owner |
| AC-53 | Đối soát Nostro có statement amount lệch payment | Phân tích fee, partial settlement, rate, value date và return; không tự đẩy vào FX gain/loss |
| AC-54 | Đối soát revaluation cuối kỳ | Position, carrying amount, closing rate, delta và journal khớp; không có position trùng |
| AC-55 | Đóng ngày đa tiền tệ | Số dư nguyên tệ, functional GL, Nostro, fee, FX gain/loss, rounding và UNKNOWN được đối chiếu; không có debit/credit trùng |

### Checklist dữ liệu cần có cho một giao dịch đa tiền tệ

- Transaction ID, instruction ID, deal ID, quote ID và payment reference.
- Customer/CIF, tài khoản nguồn/đích, loại sản phẩm và người thụ hưởng.
- Transaction currency, source account currency, destination currency và settlement currency.
- Functional/accounting currency và reporting currency nếu khác nhau.
- Amount nguồn, amount đích, amount fee, tax, gross/net và partial outstanding.
- Currency pair, chiều mua/bán, bid/ask, customer rate, treasury rate và accounting rate.
- Rate type/source, timestamp, value date, quote expiry, rate version và override approval.
- Spread/markup, phí ngân hàng, phí trung gian, phí beneficiary và người chịu phí.
- Currency precision, rounding method, amount trước/sau rounding và residual.
- Journal ID/line ID, GL code, debit/credit, transaction amount và functional amount.
- FX position/clearing, Nostro statement, settlement/return/refund và ngày giá trị.
- Carrying amount, closing rate, revaluation delta, gain/loss và reversal reference.
- Trạng thái lệnh, reservation, approval, UNKNOWN age, owner và kết quả đối soát.

Khi các dữ liệu này được liên kết, ngân hàng có thể giải thích khách hàng đã mua/bán bao nhiêu ngoại tệ theo tỷ giá nào, tài khoản nào bị ghi Nợ/Có, số tiền nguyên tệ và giá trị kế toán thay đổi ra sao, chênh lệch thuộc spread, settlement, revaluation, fee hay rounding. Một retry cùng deal/payment ID chỉ có một tác động tài chính; hai giao dịch độc lập phải có hai bộ bút toán riêng và được kiểm tra lũy kế theo số dư, hạn mức và tỷ giá đã chấp nhận.
