# Quan hệ giữa nghĩa vụ thanh toán và kết quả quyết toán

## 1. Hai quan hệ nghiệp vụ phải theo dõi riêng

Trong chuyển tiền liên ngân hàng, một lệnh của khách hàng tạo ra quan hệ giữa **khách hàng và ngân hàng phục vụ**, đồng thời có thể tạo ra nghĩa vụ giữa **ngân hàng chuyển và ngân hàng nhận**. Hai quan hệ liên quan với nhau nhưng không phải một sự kiện duy nhất.

- **Nghĩa vụ thanh toán của khách hàng:** khách hàng yêu cầu ngân hàng chuyển một khoản tiền cho người thụ hưởng và phải đáp ứng điều kiện của tài khoản, quyền giao dịch, số dư, hạn mức, phí, thông tin người nhận và các kiểm soát áp dụng.
- **Nghĩa vụ thực hiện thanh toán của ngân hàng chuyển:** khi lệnh được chấp nhận theo hợp đồng và quy tắc dịch vụ, ngân hàng phải xử lý lệnh, gửi thông điệp thanh toán, theo dõi trạng thái, xử lý sai lệch và thông báo kết quả theo cam kết.
- **Nghĩa vụ liên ngân hàng:** ngân hàng chuyển và ngân hàng nhận phát sinh khoản phải thu/phải trả thông qua hệ thống thanh toán, ngân hàng đại lý hoặc thỏa thuận quyết toán.
- **Kết quả quyết toán:** khoản tiền giữa các ngân hàng được thanh toán theo cơ chế của hệ thống, ví dụ quyết toán tổng tức thời, quyết toán ròng theo phiên hoặc quyết toán qua tài khoản ngân hàng đại lý.

Vì vậy, cần phân biệt rõ các mốc: ngân hàng tiếp nhận lệnh, chấp nhận lệnh, ghi Nợ khách hàng, gửi thông điệp, bù trừ, quyết toán liên ngân hàng, ghi Có người thụ hưởng và hoàn tất nghĩa vụ với khách hàng. Một trạng thái không tự động chứng minh các trạng thái sau đã xảy ra.

**Clearing (bù trừ/xử lý bù trừ)** là quá trình tiếp nhận, kiểm tra, đối chiếu, trao đổi thông tin thanh toán và xác định nghĩa vụ giữa các thành viên theo quy tắc hệ thống. **Settlement (quyết toán)** là việc chuyển tiền giữa các ngân hàng tham gia hoặc ngân hàng quyết toán để hoàn thành nghĩa vụ tài chính liên ngân hàng. Quy tắc hệ thống và pháp luật áp dụng xác định thời điểm quyết toán có tính chung cuộc.

Một giao dịch có thể đã được chấp nhận và ghi Nợ khách hàng nhưng chưa quyết toán liên ngân hàng. Ngược lại, hệ thống có thể đã quyết toán nghĩa vụ giữa các ngân hàng nhưng ngân hàng nhận chưa hoàn tất ghi Có cho người thụ hưởng do kiểm tra tài khoản hoặc xử lý ngoại lệ. Nghiệp vụ phải quản lý được cả hai phía.

## 2. Các chủ thể và nghĩa vụ tương ứng

| Chủ thể | Nghĩa vụ/quyền nghiệp vụ | Dấu vết cần có |
|---|---|---|
| Người chuyển tiền | Cung cấp chỉ thị chính xác, xác thực, đủ tiền và chấp nhận phí/tỷ giá theo thỏa thuận | Lệnh chuyển, xác thực, thông tin người thụ hưởng và xác nhận phí |
| Ngân hàng chuyển | Kiểm tra lệnh, ghi nhận nghĩa vụ với khách hàng, gửi thông điệp, bảo đảm thanh khoản và theo dõi kết quả | Mã lệnh khách hàng, mã thanh toán, bút toán nguồn và trạng thái gửi |
| Hệ thống thanh toán/bù trừ | Tiếp nhận, kiểm tra, định tuyến, xác định nghĩa vụ và chuyển thông tin quyết toán theo quy tắc | Mã tham chiếu hệ thống, trạng thái xử lý, vị thế ròng hoặc giao dịch tổng |
| Ngân hàng quyết toán | Thực hiện chuyển tiền trên tài khoản quyết toán của các thành viên theo quy tắc | Sao kê tài khoản quyết toán, thời điểm và mã quyết toán |
| Ngân hàng nhận | Tiếp nhận thông điệp, kiểm tra tài khoản đích, nhận tiền quyết toán và ghi Có/đưa vào trạng thái chờ theo quy tắc | Mã giao dịch đến, bút toán nhận và kết quả ghi Có |
| Người thụ hưởng | Nhận tiền theo điều kiện tài khoản và thông báo của ngân hàng nhận | Sao kê, thông báo ghi Có hoặc thông tin tra cứu giao dịch |

Một ngân hàng có thể đồng thời là thành viên thanh toán, ngân hàng quyết toán hoặc sử dụng ngân hàng đại lý. Vai trò thực tế phụ thuộc mô hình tham gia hệ thống; không được mặc định mọi ngân hàng đều trực tiếp giữ tài khoản quyết toán tại ngân hàng trung ương.

## 3. Vòng đời của một lệnh chuyển liên ngân hàng

### 3.1. Các mốc trạng thái

| Mốc | Sự kiện | Ý nghĩa đối với khách hàng | Ý nghĩa liên ngân hàng |
|---|---|---|---|
| 1. Tiếp nhận | Ngân hàng nhận yêu cầu từ kênh | Đã nhận yêu cầu, chưa chắc đã chấp nhận | Chưa nhất thiết phát sinh nghĩa vụ thanh toán liên ngân hàng |
| 2. Kiểm tra và chấp nhận | Xác minh người gửi, người nhận, số dư, hạn mức và tuân thủ | Ngân hàng xác nhận lệnh đủ điều kiện theo quy tắc dịch vụ | Chuẩn bị tạo thông điệp thanh toán |
| 3. Giữ tiền/ghi Nợ | Dành tiền hoặc ghi Nợ tài khoản nguồn | Số dư khả dụng/ghi sổ thay đổi theo trạng thái | Có thể hình thành khoản phải trả thanh toán của ngân hàng chuyển |
| 4. Gửi thông điệp | Gửi lệnh tới hệ thống thanh toán | Khách hàng có thể thấy đang xử lý | Hệ thống nhận lệnh để kiểm tra và định tuyến |
| 5. Clearing | Kiểm tra, đối chiếu, xác định nghĩa vụ | Chưa đủ căn cứ kết luận người nhận đã có tiền | Xác định giao dịch hợp lệ và nghĩa vụ tổng/ròng |
| 6. Settlement | Chuyển tiền giữa các thành viên/tài khoản quyết toán | Nghĩa vụ liên ngân hàng được hoàn tất theo quy tắc hệ thống | Vị thế quyết toán được ghi nhận; có thể là chung cuộc theo quy tắc |
| 7. Ghi Có người nhận | Ngân hàng nhận ghi Có tài khoản hoặc ghi nhận khoản chờ | Người thụ hưởng được nhận tiền theo điều kiện tài khoản | Hoàn tất bước phân phối tiền tại ngân hàng nhận |
| 8. Thông báo kết quả | Trả trạng thái cuối cho ngân hàng chuyển/khách hàng | Khách hàng biết thành công, thất bại hoặc đang tra soát | Hai ngân hàng đối chiếu trạng thái và bút toán |

Thứ tự và cách gộp các mốc phụ thuộc hệ thống thanh toán. Với một số cơ chế, quyết toán và ghi Có được xử lý gần như đồng thời; với cơ chế khác, ngân hàng nhận có thể ghi Có sau khi nhận thông báo quyết toán. Bài toán nghiệp vụ phải mô tả đúng quy tắc của hệ thống tham gia.

### 3.2. Tiếp nhận lệnh không đồng nghĩa đã thanh toán

Thông báo “đã tiếp nhận” chỉ xác nhận ngân hàng đã nhận yêu cầu. “Đã chấp nhận” nghĩa là lệnh vượt qua kiểm tra tại thời điểm đó. “Đã ghi Nợ” cho biết tài khoản khách hàng đã giảm số dư ghi sổ. “Đã gửi” cho biết thông điệp đã được chuyển đi. Các trạng thái này chưa tự chứng minh hệ thống đã quyết toán hoặc người thụ hưởng đã nhận được tiền.

Ngân hàng cần định nghĩa rõ trạng thái hiển thị cho khách hàng. Không hiển thị “thành công” nếu mới chỉ có xác nhận gửi thông điệp hoặc xác nhận clearing mà settlement/ghi Có còn chưa hoàn tất theo quy tắc dịch vụ. Nếu sản phẩm cam kết ghi Có cho người nhận trước khi settlement cuối cùng, phải công bố và quản lý rủi ro tương ứng.

### 3.3. Thời điểm nghĩa vụ khách hàng được hoàn thành

Thời điểm nghĩa vụ thanh toán của khách hàng được coi là hoàn thành phải được xác định theo hợp đồng dịch vụ, quy tắc hệ thống thanh toán và pháp luật áp dụng. Có sản phẩm xác định hoàn thành khi ngân hàng ghi Nợ và chấp nhận lệnh không thể hủy; có sản phẩm gắn với thời điểm người thụ hưởng được ghi Có; quy tắc hệ thống cũng có thể xác định thời điểm lệnh trở nên không thể thu hồi hoặc quyết toán chung cuộc.

Không tự chọn một mốc chung cho mọi kênh. Tài liệu sản phẩm cần trả lời:

- Khi nào ngân hàng được phép ghi Nợ khách hàng?
- Khách hàng có thể hủy lệnh tới trạng thái nào?
- Khi nào ngân hàng chuyển tiền có nghĩa vụ không thể đơn phương hủy lệnh?
- Khi nào nghĩa vụ giữa các ngân hàng trở nên chung cuộc?
- Khi nào người thụ hưởng có quyền sử dụng số tiền ghi Có?
- Nếu một mốc đã hoàn thành nhưng mốc tiếp theo thất bại, ngân hàng nào chịu trách nhiệm xử lý và thông báo?

## 4. Clearing và settlement trong các mô hình quyết toán

### 4.1. Quyết toán tổng tức thời (RTGS)

Trong mô hình gross settlement, mỗi giao dịch hoặc lệnh thanh toán được quyết toán riêng lẻ trên tài khoản quyết toán của thành viên. Với mô hình thời gian thực, lệnh được xử lý khi đáp ứng điều kiện hệ thống và thành viên có đủ thanh khoản.

Ví dụ ngân hàng A phải chuyển 10 triệu VND cho ngân hàng B. Khi lệnh được quyết toán:

- Tài khoản quyết toán của A bị ghi Nợ 10 triệu VND.
- Tài khoản quyết toán của B được ghi Có 10 triệu VND.
- Nghĩa vụ thanh toán liên ngân hàng của giao dịch được hoàn tất theo quy tắc chung cuộc của hệ thống.

Ưu điểm nghiệp vụ là từng giao dịch có kết quả quyết toán riêng và rủi ro tích lũy giữa các thành viên được giới hạn theo cơ chế. Tuy nhiên, ngân hàng chuyển cần đủ thanh khoản tại thời điểm gửi; lệnh có thể bị xếp hàng hoặc từ chối nếu không đủ tiền hay vi phạm điều kiện hệ thống.

### 4.2. Quyết toán ròng theo phiên

Trong mô hình deferred net settlement, hệ thống tập hợp các giao dịch trong một khoảng thời gian, tính tổng nghĩa vụ phải trả và phải nhận của từng thành viên, sau đó quyết toán phần ròng theo phiên hoặc lịch đã công bố.

Ví dụ trong một phiên, ngân hàng A có:

| Giao dịch | Nghĩa vụ của A |
|---|---:|
| Chuyển cho ngân hàng B | Trả 10 triệu VND |
| Chuyển cho ngân hàng C | Trả 4 triệu VND |
| Nhận từ ngân hàng D | Nhận 6 triệu VND |
| Tổng vị thế ròng | Phải trả 8 triệu VND |

Tổng giao dịch đi của A là 14 triệu VND, tổng giao dịch đến là 6 triệu VND. Nếu quy tắc hệ thống cho phép bù trừ đa phương các khoản này, nghĩa vụ quyết toán ròng của A là trả 8 triệu VND. Settlement 8 triệu không có nghĩa chỉ có một lệnh khách hàng trị giá 8 triệu; từng lệnh 10 triệu, 4 triệu và 6 triệu vẫn phải được theo dõi riêng để ghi sổ và tra soát.

Trong mô hình ròng, khách hàng có thể đã bị ghi Nợ và ngân hàng chuyển đã ghi nhận khoản phải trả trước khi phiên quyết toán diễn ra. Ngân hàng phải quản lý nghĩa vụ chờ quyết toán, thanh khoản, hạn mức và khả năng hệ thống không hoàn tất phiên.

### 4.3. Quyết toán qua ngân hàng đại lý

Nếu hai ngân hàng không cùng tham gia một hệ thống quyết toán trực tiếp hoặc thanh toán bằng ngoại tệ, nghĩa vụ có thể được thực hiện qua tài khoản nostro/vostro tại ngân hàng đại lý hoặc ngân hàng trung gian.

- Nostro là tài khoản ngân hàng của mình mở tại một ngân hàng khác, nhìn từ phía ngân hàng sở hữu tài khoản.
- Vostro là tài khoản của ngân hàng khác được duy trì trên sổ của ngân hàng đang cung cấp dịch vụ.

Ví dụ ngân hàng A có tài khoản USD tại ngân hàng đại lý X. Khi A chuyển USD cho ngân hàng B qua X, tài khoản nostro USD của A tại X có thể bị ghi Nợ và tài khoản của ngân hàng nhận/đại lý tương ứng được ghi Có theo chuỗi thanh toán. Ngân hàng A phải đối chiếu sao kê đại lý, thông điệp thanh toán và khoản ghi Nợ khách hàng.

Việc ngân hàng A gửi chỉ thị tới X chưa đủ chứng minh tiền đã được ghi Có cuối cùng cho ngân hàng B. Cần theo dõi ngân hàng trung gian, phí bị khấu trừ, tỷ giá (nếu có), thời điểm giá trị và thông tin tham chiếu.

### 4.4. So sánh các mô hình

| Tiêu chí | RTGS/gross | Net settlement theo phiên | Qua ngân hàng đại lý |
|---|---|---|---|
| Đối tượng quyết toán | Từng lệnh/giao dịch | Vị thế ròng của thành viên | Các khoản trên tài khoản đại lý và chuỗi trung gian |
| Thời điểm | Theo thời gian thực hoặc gần thời gian thực | Theo phiên/lịch quyết toán | Theo giờ hoạt động và quy tắc ngân hàng đại lý |
| Nhu cầu thanh khoản | Đủ tiền cho từng lệnh tại thời điểm xử lý | Đủ tiền cho vị thế ròng khi đến phiên | Đủ số dư trên tài khoản nostro hoặc hạn mức tín dụng đại lý |
| Trạng thái khách hàng | Có thể chờ settlement của từng lệnh | Có thể đã ghi Nợ trước khi vị thế ròng được quyết toán | Có thể chờ qua nhiều ngân hàng trung gian |
| Rủi ro nổi bật | Thiếu thanh khoản làm lệnh chờ/từ chối | Không hoàn tất nghĩa vụ ròng hoặc thiếu tiền tại phiên | Chậm, phí, sai thông tin, chênh lệch sao kê và rủi ro đại lý |
| Đối soát | Mã lệnh và bút toán quyết toán từng giao dịch | Giao dịch chi tiết cộng với bảng vị thế ròng | Lệnh gốc, thông điệp trung gian, sao kê nostro/vostro và phí |

Một ngân hàng có thể sử dụng nhiều mô hình tùy đồng tiền, loại giao dịch, hệ thống và tuyến thanh toán. Không áp dụng giả định RTGS cho một tuyến đang quyết toán ròng hoặc qua đại lý.

## 5. Nghĩa vụ và bút toán tại ngân hàng chuyển

### 5.1. Ghi Nợ khách hàng và ghi nhận khoản phải trả

Giả sử khách hàng A chuyển 10.000.000 VND từ tài khoản thanh toán tại ngân hàng X sang tài khoản của người thụ hưởng tại ngân hàng Y. Không có phí và lệnh đã được chấp nhận, ngân hàng X ghi Nợ tiền gửi khách hàng.

Trong trường hợp ngân hàng ghi Nợ trước khi settlement, bút toán minh họa:

| Tài khoản kế toán tại ngân hàng X | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng A | 10.000.000 | |
| Phải trả chuyển tiền liên ngân hàng/chờ quyết toán | | 10.000.000 |

Số dư ghi sổ tài khoản khách hàng giảm 10 triệu đồng. Ngân hàng X có khoản nghĩa vụ phải trả trong thanh toán liên ngân hàng. Khoản phải trả này không được coi là đã tất toán chỉ vì tài khoản khách hàng đã bị ghi Nợ.

Tên và cấu trúc tài khoản trung gian thực tế tùy hệ thống kế toán ngân hàng. Ý nghĩa nghiệp vụ cần bảo đảm là khoản đã thu từ khách hàng nhưng chưa hoàn tất chuyển giao liên ngân hàng vẫn được theo dõi như nghĩa vụ đang xử lý.

### 5.2. Khi settlement hoàn tất

Giả sử ngân hàng X quyết toán 10 triệu VND qua tài khoản thanh toán tại ngân hàng trung ương hoặc ngân hàng quyết toán. Bút toán minh họa:

| Tài khoản kế toán tại ngân hàng X | Nợ | Có |
|---|---:|---:|
| Phải trả chuyển tiền liên ngân hàng/chờ quyết toán | 10.000.000 | |
| Tiền gửi thanh toán tại ngân hàng quyết toán | | 10.000.000 |

Khoản phải trả liên ngân hàng của X được tất toán; tài sản tiền gửi thanh toán của X giảm. Nếu settlement ròng, bút toán thanh toán sử dụng số tiền ròng đã được hệ thống xác nhận, trong khi chi tiết nghĩa vụ của từng giao dịch vẫn phải được phân bổ và đối chiếu.

### 5.3. Phí chuyển tiền

Nếu khách hàng chịu phí 5.000 VND, ngân hàng có thể ghi nhận riêng:

| Tài khoản kế toán tại ngân hàng X | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng A | 5.000 | |
| Thu nhập phí dịch vụ | | 5.000 |

Tổng số tiền ghi Nợ khách hàng là 10.005.000 VND, nhưng nghĩa vụ thanh toán tới ngân hàng Y vẫn là 10.000.000 VND nếu phí không thuộc số tiền chuyển. Không cộng phí vào số settlement rồi làm người nhận bị ghi Có sai.

## 6. Nghĩa vụ và bút toán tại ngân hàng nhận

### 6.1. Nhận settlement trước rồi ghi Có khách hàng

Nếu ngân hàng Y chỉ ghi Có khách hàng sau khi xác nhận tiền đã quyết toán, bút toán minh họa khi nhận tiền quyết toán:

| Tài khoản kế toán tại ngân hàng Y | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán tại ngân hàng quyết toán | 10.000.000 | |
| Phải trả chuyển tiền đến/chờ phân bổ | | 10.000.000 |

Sau khi xác minh tài khoản đích được phép nhận, Y ghi Có khách hàng:

| Tài khoản kế toán tại ngân hàng Y | Nợ | Có |
|---|---:|---:|
| Phải trả chuyển tiền đến/chờ phân bổ | 10.000.000 | |
| Tiền gửi khách hàng B | | 10.000.000 |

Số dư ghi sổ B tăng 10 triệu đồng; số dư khả dụng phụ thuộc hạn chế tài khoản, phong tỏa và quy tắc sản phẩm. Khoản phải trả chờ phân bổ được tất toán.

### 6.2. Ghi Có khách hàng trước settlement

Một số quy tắc dịch vụ có thể cho phép ngân hàng Y ghi Có người thụ hưởng dựa trên thông điệp hợp lệ hoặc cam kết thanh toán trước khi nhận settlement cuối cùng. Khi đó, Y đang cấp tín dụng/ứng trước hoặc chấp nhận rủi ro đối tác theo cơ chế đã phê duyệt.

Ngân hàng phải xác định:

- Ghi Có là tạm thời hay không thể thu hồi?
- Khách hàng được sử dụng tiền ngay hay chỉ nhìn thấy số dư chờ?
- Nếu settlement bị từ chối hoặc không hoàn tất, ngân hàng có quyền thu hồi khoản đã ghi Có theo hợp đồng/quy định nào?
- Ai phê duyệt mức độ rủi ro và hạn mức ứng trước?
- Khoản ghi Có được hạch toán vào tiền gửi khách hàng hay tài khoản chờ/khả năng thu hồi?

Không được hiển thị khoản tiền tạm ghi Có như số dư khả dụng cuối cùng nếu ngân hàng vẫn có thể phải thu hồi. Cũng không tự động ghi Nợ lại tài khoản người thụ hưởng nếu settlement thất bại mà chưa có căn cứ thu hồi.

### 6.3. Tài khoản nhận không thể ghi Có

Settlement giữa các ngân hàng có thể đã hoàn tất, nhưng ngân hàng Y phát hiện tài khoản người thụ hưởng đã đóng, bị cấm ghi Có hoặc sai định danh. Khi đó, nghĩa vụ liên ngân hàng đã được quyết toán không tự động biến mất. Y phải ghi nhận khoản tiền chưa thể phân phối vào tài khoản chờ xử lý/phải trả phù hợp, sau đó thực hiện hoàn trả hoặc xử lý theo quy tắc hệ thống và pháp luật.

Ngân hàng Y không được tự giữ tiền vô thời hạn hoặc ghi Có vào một tài khoản gần giống. Phải có thời hạn tra soát, chủ thể xử lý, căn cứ hoàn trả và mã tham chiếu giao dịch gốc.

## 7. Phân biệt trạng thái khách hàng và trạng thái quyết toán

### 7.1. Ma trận trạng thái

| Trạng thái khách hàng | Trạng thái liên ngân hàng | Diễn giải và xử lý |
|---|---|---|
| Chưa ghi Nợ | Chưa gửi | Lệnh mới tiếp nhận/chờ xác minh; chưa có biến động tiền gửi |
| Đã giữ tiền | Chưa gửi hoặc đang chờ | Số dư khả dụng giảm; chưa nhất thiết giảm số dư ghi sổ |
| Đã ghi Nợ | Đã gửi, chưa clearing | Theo dõi khoản phải trả; khách hàng không nên gửi lệnh mới cùng mã |
| Đã ghi Nợ | Clearing thành công, chưa settlement | Lệnh đã qua xử lý bù trừ; nghĩa vụ liên ngân hàng chưa hoàn tất |
| Đã ghi Nợ | Settlement đã hoàn tất, chưa có xác nhận ghi Có đích | Ngân hàng chuyển tra soát ngân hàng nhận; không ghi Nợ lại |
| Đã ghi Nợ | Settlement và ghi Có đích hoàn tất | Có thể trả kết quả thành công theo quy tắc dịch vụ |
| Đã ghi Nợ | Settlement thất bại/từ chối | Xác định khoản tiền còn ở đâu; hoàn trả/giải phóng theo quy tắc |
| Đã ghi Có đích tạm thời | Settlement chưa hoàn tất | Theo dõi khoản ứng trước/rủi ro thu hồi; không coi settlement đã hoàn thành |
| Chưa ghi Có đích | Settlement đã hoàn tất | Khoản tiền đến chờ phân bổ/tra soát; nghĩa vụ với ngân hàng chuyển vẫn cần xử lý |

### 7.2. Trạng thái cuối và nội dung thông báo

Ngân hàng cần dùng trạng thái tách bạch như `RECEIVED`, `ACCEPTED`, `DEBITED`, `SENT`, `CLEARED`, `SETTLED`, `CREDITED`, `RETURNED`, `REJECTED`, `PENDING_RECONCILIATION`. Đây là tên trạng thái minh họa; hệ thống thực tế có thể dùng bộ mã khác nhưng phải xác định rõ ý nghĩa.

Thông báo cho khách hàng cần phản ánh đúng mốc đã đạt. Ví dụ:

- “Đã tiếp nhận lệnh” khi ngân hàng mới nhận yêu cầu.
- “Đang xử lý” khi lệnh đã được chấp nhận/ghi Nợ nhưng đang chờ clearing hoặc settlement.
- “Đã chuyển thành công” khi điều kiện thành công theo sản phẩm đã đạt, bao gồm mốc ghi Có người nhận nếu dịch vụ cam kết mốc đó.
- “Đang tra soát” khi kết quả từ hệ thống hoặc ngân hàng nhận chưa xác định.
- “Đã hoàn trả” khi tiền đã thực sự được ghi Có lại cho khách hàng, không chỉ khi ngân hàng gửi yêu cầu hoàn trả.

## 8. Rủi ro thanh khoản và hạn mức quyết toán

### 8.1. Thanh khoản ở ngân hàng chuyển

Ngân hàng chuyển có thể đã ghi Nợ khách hàng nhưng chưa có đủ tiền trên tài khoản quyết toán để hoàn tất nghĩa vụ. Với RTGS, lệnh có thể xếp hàng chờ thanh khoản; với net settlement, ngân hàng phải chuẩn bị đủ tiền cho vị thế ròng tại thời điểm phiên quyết toán.

Ngân hàng cần theo dõi:

- Số tiền phải trả theo từng hệ thống, đồng tiền và phiên.
- Số dư tài khoản quyết toán và hạn mức thấu chi/quyết toán được cấp.
- Dòng tiền dự kiến đến và đi, thời điểm cắt phiên và ưu tiên thanh toán.
- Lệnh đang xếp hàng, tuổi lệnh và giá trị nghĩa vụ chưa quyết toán.
- Mức tập trung nghĩa vụ vào một ngân hàng nhận hoặc một thời điểm trong ngày.

Không sử dụng tiền khách hàng đã bị ghi Nợ cho mục đích khác nếu khoản tiền đang đại diện cho nghĩa vụ chuyển đi. Nếu thiếu thanh khoản, trạng thái phải thể hiện lệnh đang chờ quyết toán; bộ phận ngân quỹ/quản lý thanh khoản phải xử lý theo thẩm quyền.

### 8.2. Hạn mức thành viên và hạn mức giao dịch

Hệ thống thanh toán có thể quy định hạn mức cho thành viên, giới hạn giá trị từng lệnh, giới hạn vị thế ròng hoặc yêu cầu ký quỹ/tài sản bảo đảm. Ngân hàng cần phân biệt hạn mức của khách hàng với hạn mức tham gia hệ thống.

Một lệnh có thể đủ số dư khách hàng nhưng chưa được gửi hoặc quyết toán do ngân hàng chạm hạn mức thanh toán. Ngược lại, ngân hàng còn đủ hạn mức hệ thống nhưng khách hàng không đủ số dư khả dụng. Hai điều kiện phải được kiểm tra độc lập.

### 8.3. Bảo đảm thanh khoản cho quyết toán ròng

Với quyết toán ròng, ngân hàng cần dự báo vị thế ròng theo phiên, kiểm tra mức thiếu hụt và chuẩn bị nguồn tiền. Nếu một thành viên không thể thanh toán vị thế ròng, hệ thống có thể áp dụng quy trình xử lý thành viên mất khả năng thanh toán, ví dụ sử dụng tài sản bảo đảm, hạn mức dự phòng, loại bỏ giao dịch theo quy tắc hoặc cơ chế phân bổ tổn thất. Quy tắc cụ thể phải lấy từ bộ quy định hệ thống; không tự suy ra từ một mô hình khác.

## 9. Hủy lệnh, hoàn trả và đảo giao dịch

### 9.1. Hủy trước khi quyết toán

Khả năng hủy phụ thuộc trạng thái và quy tắc hệ thống. Trước khi lệnh được gửi, ngân hàng có thể hủy theo điều kiện dịch vụ. Sau khi gửi nhưng trước clearing/settlement, ngân hàng có thể gửi yêu cầu hủy hoặc thu hồi; yêu cầu này chỉ thành công nếu hệ thống và ngân hàng nhận chấp thuận theo quy tắc.

Không coi việc ngân hàng chuyển gửi yêu cầu hủy là lệnh đã bị hủy. Phải chờ kết quả xác nhận và cập nhật khoản giữ/ghi Nợ theo trạng thái thực tế.

### 9.2. Hoàn trả sau khi quyết toán

Sau khi settlement đã chung cuộc, giao dịch thường không thể bị đảo trực tiếp trong sổ quyết toán. Nếu cần trả tiền do sai thông tin hoặc yêu cầu hoàn trả, ngân hàng phải tạo giao dịch hoàn trả mới theo quy tắc hệ thống, có tham chiếu giao dịch gốc và sự chấp thuận cần thiết.

Hoàn trả là một giao dịch mới có chiều tiền ngược lại; không xóa lịch sử giao dịch gốc. Ngân hàng phải phân biệt hoàn trả do ngân hàng nhận không thể ghi Có, hoàn trả theo yêu cầu người gửi và thu hồi do lỗi/nhầm lẫn.

### 9.3. Đảo bút toán nội bộ

Đảo bút toán sổ cái tại ngân hàng không tự động đảo được settlement giữa hai ngân hàng. Nếu tiền đã quyết toán, ngân hàng cần xử lý khoản phải thu/phải trả phát sinh từ yêu cầu hoàn trả và chờ giao dịch hoàn trả thực sự hoàn tất.

Không ghi Có lại tài khoản khách hàng chỉ vì ngân hàng đã tạo bút toán đảo ở một phía nếu tiền chưa được thu hồi hoặc settlement chưa được hoàn trả. Bút toán đảo phải gắn với mã giao dịch gốc, lý do, người phê duyệt và trạng thái tiền.

## 10. Retry, hai lệnh hợp lệ và chống thanh toán trùng

### 10.1. Một lệnh được gửi lại

Khách hàng tạo lệnh 10 triệu VND với mã `IBP-1001`. Ngân hàng X đã ghi Nợ khách hàng và gửi thông điệp sang hệ thống thanh toán. Kênh không nhận được phản hồi nên gửi lại cùng mã `IBP-1001` với cùng tài khoản nguồn, người nhận, số tiền và đồng tiền.

Đây là **một nghĩa vụ thanh toán của khách hàng được gửi lại**, không phải lệnh thứ hai. Ngân hàng phải tra cứu trạng thái gốc và trả kết quả hiện tại; không ghi Nợ khách hàng lần hai, không tạo thêm nghĩa vụ phải trả và không gửi một lệnh thanh toán độc lập sang hệ thống.

Nếu cùng mã nhưng thay đổi tài khoản nhận, số tiền hoặc đồng tiền, ngân hàng từ chối xung đột dữ liệu và yêu cầu mã mới. Không được dùng lại mã cũ cho một ý định thanh toán khác.

### 10.2. Hai lệnh hợp lệ cùng số tiền và người nhận

Khách hàng chủ động lập hai lệnh riêng `IBP-2001` và `IBP-2002`, mỗi lệnh 10 triệu VND cho cùng người thụ hưởng. Nếu mỗi lệnh được xác nhận riêng, đủ số dư, hạn mức và điều kiện thanh toán, đó là hai nghĩa vụ độc lập. Ngân hàng phải tạo hai tham chiếu, hai lần ghi Nợ và hai nghĩa vụ thanh toán liên ngân hàng.

Không gộp hai lệnh thành một chỉ vì số tiền và người nhận giống nhau. Không chặn lệnh thứ hai chỉ vì nó được lập gần thời điểm lệnh thứ nhất.

| Tiêu chí | Retry cùng lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Mã khách hàng | Cùng mã `IBP-1001` | Hai mã riêng `IBP-2001`, `IBP-2002` |
| Ý định | Một lần thanh toán, gửi lại để lấy kết quả | Hai lần thanh toán được xác nhận riêng |
| Nghĩa vụ khách hàng | Một nghĩa vụ | Hai nghĩa vụ |
| Ghi Nợ nguồn | Tối đa một lần | Mỗi lệnh một lần nếu được chấp nhận |
| Thông điệp liên ngân hàng | Một lệnh gốc; bản gửi lại phải nhận diện cùng giao dịch | Hai thông điệp/lệnh riêng |
| Clearing/settlement | Không tạo vị thế thanh toán thứ hai | Mỗi giao dịch được tính vào nghĩa vụ theo quy tắc hệ thống |

### 10.3. Retry ở các tầng khác nhau

Một lệnh có thể được gửi lại giữa kênh khách hàng và ngân hàng, giữa ngân hàng và hệ thống thanh toán, hoặc giữa hệ thống thanh toán và ngân hàng nhận. Mỗi tầng cần giữ tham chiếu end-to-end và mã giao dịch của tầng tương ứng.

Việc hệ thống thanh toán gửi lại thông điệp do chưa nhận ACK không tạo nghĩa vụ thanh toán mới nếu đó là cùng giao dịch gốc. Ngân hàng nhận phải nhận diện bản tin lặp và trả lại trạng thái đã xử lý. Nếu hai thông điệp có cùng mã nhưng nội dung khác nhau, chuyển ngoại lệ và không tự ghi Có.

## 11. Giao dịch chưa rõ kết quả và xử lý sai lệch

### 11.1. Nguyên tắc xử lý

Khi ngân hàng chuyển đã ghi Nợ khách hàng nhưng không nhận được phản hồi settlement hoặc trạng thái từ ngân hàng nhận, giao dịch phải ở trạng thái chưa rõ kết quả. Không được tự kết luận thất bại chỉ vì timeout; cũng không được kết luận thành công chỉ vì đã gửi thông điệp.

Ngân hàng cần:

1. Giữ mã lệnh khách hàng và mã tham chiếu thanh toán gốc.
2. Xác định tiền đã bị ghi Nợ, giữ chỗ hay vẫn chưa bị tác động.
3. Tra cứu trạng thái với hệ thống thanh toán và ngân hàng nhận bằng mã gốc.
4. Đối chiếu vị thế clearing, kết quả settlement và tài khoản quyết toán.
5. Xác định ngân hàng nhận đã ghi Có người thụ hưởng hay khoản tiền đang chờ phân bổ.
6. Chỉ hoàn trả hoặc giải phóng tiền sau khi có căn cứ kết quả cuối cùng.
7. Thông báo khách hàng theo trạng thái thực tế và thời hạn tra soát.

### 11.2. Các tình huống điển hình

| Tình huống | Tình trạng tiền | Cách xử lý |
|---|---|---|
| Đã ghi Nợ khách hàng, chưa gửi thông điệp | Ngân hàng đang giữ nghĩa vụ chuyển tiền | Tiếp tục gửi lệnh gốc hoặc hoàn trả theo điều kiện hủy |
| Đã gửi, chưa có ACK | Chưa rõ hệ thống đã nhận hay chưa | Tra cứu mã gốc; không tạo mã mới |
| Clearing thành công, settlement chưa hoàn tất | Có nghĩa vụ liên ngân hàng đang chờ quyết toán | Theo dõi vị thế, thanh khoản và phiên settlement |
| Settlement thất bại do thiếu thanh khoản | Nghĩa vụ chưa được thanh toán | Xử lý theo quy tắc hệ thống; cập nhật khách hàng và hoàn trả nếu lệnh bị kết thúc |
| Settlement thành công, chưa có xác nhận ghi Có | Tiền đã chuyển giữa các ngân hàng nhưng chưa xác nhận phân phối cho người nhận | Tra soát ngân hàng nhận; không ghi Nợ khách hàng lần hai |
| Ngân hàng nhận không thể ghi Có | Tiền đã quyết toán hoặc đang ở tài khoản chờ | Xử lý khoản chờ và giao dịch hoàn trả theo quy tắc |
| Khách hàng bị ghi Nợ hai lần do retry | Hai khoản ghi Nợ nhưng chỉ một nghĩa vụ gốc | Điều tra mã lệnh, hoàn trả khoản ghi Nợ trùng sau khi xác minh |
| Hai lệnh riêng bị gộp nhầm | Một nghĩa vụ chưa được thực hiện dù khách đã yêu cầu hai lần | Kiểm tra hai mã, xử lý lệnh còn thiếu nếu còn hiệu lực |

### 11.3. Thời hạn và trách nhiệm tra soát

Quy trình tra soát phải xác định ngân hàng đầu mối, đơn vị chịu trách nhiệm, thời hạn phản hồi của hệ thống và ngân hàng đối tác, thời điểm cập nhật khách hàng và cấp phê duyệt bút toán điều chỉnh. Giao dịch tồn lâu cần được phân loại theo giá trị, tuổi giao dịch, trạng thái tiền và rủi ro đối tác.

Không để khoản tiền đã ghi Nợ khách hàng nằm trong tài khoản trung gian không có người phụ trách. Không tự chuyển khoản phải trả sang thu nhập hoặc xóa khoản treo chỉ vì quá thời hạn xử lý thông thường.

## 12. Đối soát clearing, settlement và sổ khách hàng

### 12.1. Ba lớp đối soát

**Đối soát giao dịch khách hàng:** đối chiếu lệnh gốc, số tiền, phí, tài khoản nguồn, trạng thái ghi Nợ và thông báo cho khách.

**Đối soát clearing:** đối chiếu danh sách lệnh gửi/nhận, mã tham chiếu, trạng thái hợp lệ/từ chối, tổng giá trị giao dịch và vị thế ròng theo thành viên/phiên.

**Đối soát settlement:** đối chiếu vị thế phải trả/phải nhận với sao kê tài khoản quyết toán hoặc tài khoản nostro/vostro, thời điểm giá trị, số tiền và mã settlement.

Ba lớp phải liên kết bằng mã tham chiếu và có khả năng truy ngược từ giao dịch khách hàng đến dòng clearing và bút toán settlement. Một bảng vị thế ròng khớp không đủ chứng minh từng lệnh khách hàng đã được ghi Có đúng; một sổ phụ khách hàng khớp cũng không đủ chứng minh nghĩa vụ liên ngân hàng đã quyết toán.

### 12.2. Ví dụ đối soát quyết toán ròng

Trong phiên, ngân hàng A gửi 2 lệnh cho B, mỗi lệnh 10 triệu VND; gửi 1 lệnh 4 triệu VND cho C; nhận 6 triệu VND từ D. Clearing xác định tổng phải trả 24 triệu, tổng phải nhận 6 triệu, vị thế ròng phải trả là 18 triệu VND.

Đối soát cần xác nhận:

- Có đủ ba lệnh đi với tổng 24 triệu và một lệnh đến 6 triệu.
- Mỗi lệnh có mã khách hàng/tham chiếu riêng và trạng thái clearing hợp lệ.
- Vị thế ròng của A trong phiên là phải trả 18 triệu.
- Tài khoản quyết toán của A bị ghi Nợ 18 triệu theo sao kê.
- Các khoản phải trả chi tiết được tất toán tương ứng; không còn khoản nào bị tính hai lần hoặc bỏ sót.
- Ngân hàng nhận đã ghi Có người thụ hưởng hoặc ghi nhận ngoại lệ có tham chiếu cho từng lệnh.

Nếu sao kê cho thấy A chỉ bị ghi Nợ 17 triệu, không được tự điều chỉnh một khoản lệnh 1 triệu để ép tổng khớp. Phải xác định sai lệch nằm ở danh sách clearing, vị thế ròng, phí, điều chỉnh của hệ thống hay sao kê settlement.

### 12.3. Các chỉ tiêu đối soát

- Tổng số lệnh và tổng giá trị theo từng đồng tiền, hệ thống, phiên và thành viên.
- Tổng ghi Nợ khách hàng, phí và tổng nghĩa vụ chuyển tiền.
- Tổng clearing hợp lệ, bị từ chối, bị hủy và đang chờ.
- Vị thế ròng phải trả/phải nhận của ngân hàng.
- Số tiền quyết toán thực tế và thời điểm giá trị.
- Số giao dịch ngân hàng nhận đã ghi Có, đang chờ phân bổ hoặc hoàn trả.
- Số dư các tài khoản phải trả/phải thu chuyển tiền và tài khoản trung gian.
- Số giao dịch retry, giao dịch trùng, giao dịch chỉ có một phía bút toán và khoản treo quá hạn.

## 13. Tải cao, thời gian xử lý và thanh khoản

Trong giờ cao điểm hoặc trước giờ đóng phiên, số lệnh chờ clearing và settlement có thể tăng nhanh. Yêu cầu nghiệp vụ cần xác định SLA riêng cho:

- Thời gian xác minh lệnh và người thụ hưởng.
- Thời gian ghi Nợ khách hàng và gửi thông điệp.
- Thời gian nhận ACK và kết quả clearing.
- Thời gian chờ settlement theo từng hệ thống/phiên.
- Thời gian ngân hàng nhận ghi Có hoặc trả mã ngoại lệ.
- Thời gian tra soát khi không có kết quả cuối.

Chỉ tiêu p95/p99 phải được đặt theo từng công đoạn và lịch vận hành thực tế. Có thể dùng mục tiêu tham chiếu p95 dưới 2 giây cho tiếp nhận/kiểm tra nội bộ, nhưng thời gian clearing và settlement phụ thuộc hệ thống, phiên, thanh khoản và lịch hoạt động; không thể cam kết cùng một SLA cho mọi tuyến.

Ngân hàng cần theo dõi theo thời gian thực hoặc theo chu kỳ phù hợp:

- Giá trị và số lượng lệnh đã ghi Nợ nhưng chưa clearing.
- Giá trị nghĩa vụ đã clearing nhưng chưa settlement.
- Vị thế ròng dự kiến của phiên và nguồn thanh khoản sẵn có.
- Lệnh bị xếp hàng do thiếu thanh khoản và thời gian tồn tại.
- Giao dịch đã settlement nhưng chưa được ngân hàng nhận xác nhận ghi Có.
- Khoản treo/tra soát theo tuổi, giá trị và đối tác.

Khi tải cao, không được bỏ qua kiểm tra hạn mức, trạng thái tài khoản, chống lệnh trùng hoặc tính chính xác của vị thế ròng. Nếu hệ thống chưa xác định được trạng thái, giữ giao dịch ở trạng thái chờ và tra cứu theo mã gốc thay vì tạo giao dịch mới.

## 14. Ngoại lệ nghiệp vụ

| Tình huống | Cách xử lý | Dấu vết cần lưu |
|---|---|---|
| Khách hàng đủ tiền nhưng ngân hàng thiếu thanh khoản quyết toán | Xếp hàng/chờ theo quy tắc hệ thống; thông báo đúng trạng thái; không báo thành công | Số dư khách hàng, vị thế, hạn mức và thời điểm chờ |
| Lệnh bị hệ thống thanh toán từ chối trước clearing | Cập nhật từ chối; giải phóng/hoàn trả theo trạng thái ghi Nợ | Mã từ chối, mã lệnh gốc và bút toán |
| Clearing thành công nhưng settlement bị hoãn | Giữ khoản phải trả và theo dõi phiên tiếp theo theo quy tắc | Vị thế clearing, lý do hoãn, thanh khoản và tuổi khoản treo |
| Thành viên không hoàn tất vị thế ròng | Kích hoạt quy trình xử lý theo quy tắc hệ thống | Vị thế, tài sản bảo đảm, quyết định và kết quả |
| Settlement thành công nhưng ngân hàng nhận chưa ghi Có | Tra soát khoản tiền đến; không ghi Nợ khách hàng lại | Sao kê quyết toán, thông điệp đến và trạng thái tài khoản nhận |
| Tài khoản đích bị cấm ghi Có sau clearing | Xử lý theo quy tắc dừng/hoàn trả; nếu đã settlement thì ghi nhận khoản chờ | Thời điểm hiệu lực hạn chế và mã settlement |
| Thông điệp thanh toán bị gửi lại | Nhận diện cùng mã gốc; không tạo vị thế hoặc bút toán thứ hai | Mã end-to-end, mã hệ thống và số lần nhận |
| Hai lệnh riêng bị nhận diện nhầm là trùng | Khôi phục hai giao dịch riêng sau khi xác minh ý định và mã | Hai mã khách hàng, hai xác nhận và kết quả xử lý |
| Sao kê nostro khác thông điệp thanh toán | Đối chiếu giá trị, phí, ngày giá trị và ngân hàng trung gian | Sao kê, thông điệp, mã tham chiếu và chênh lệch |
| Ngân hàng nhận hoàn trả sau settlement | Ghi nhận giao dịch hoàn trả mới, tham chiếu lệnh gốc | Mã hoàn trả, lý do, số tiền và bút toán |
| Chỉ ghi Nợ khách hàng nhưng thiếu settlement | Theo dõi khoản phải trả, tra soát hệ thống và thanh khoản | Sổ phụ nguồn, clearing, settlement và tuổi giao dịch |
| Đã settlement nhưng ngân hàng chuyển chưa cập nhật trạng thái | Đối chiếu sao kê và thông điệp; cập nhật trạng thái lệnh gốc | Mã settlement, thời điểm và người xử lý |

## 15. Ví dụ nghiệp vụ tổng hợp

### Ví dụ 1: Chuyển 10 triệu qua RTGS

Khách hàng tại ngân hàng X yêu cầu chuyển 10 triệu VND sang tài khoản tại ngân hàng Y. X xác minh và ghi Nợ khách hàng, đồng thời ghi nhận khoản phải trả chuyển tiền. X gửi lệnh RTGS; khi tài khoản quyết toán của X bị ghi Nợ và tài khoản của Y được ghi Có, nghĩa vụ liên ngân hàng được quyết toán theo quy tắc hệ thống. Y kiểm tra tài khoản đích và ghi Có khách hàng. X chỉ thông báo hoàn tất theo mốc thành công đã công bố trong dịch vụ.

### Ví dụ 2: Chuyển qua quyết toán ròng

Trong phiên, X có 14 triệu VND nghĩa vụ chuyển đi và 6 triệu VND nhận về. Hệ thống xác định vị thế ròng X phải trả 8 triệu VND. Các lệnh khách hàng vẫn được ghi nhận riêng; settlement 8 triệu VND chỉ tất toán vị thế ròng. Nếu X không đủ thanh khoản tại thời điểm quyết toán, phải xử lý theo quy tắc thành viên và cập nhật trạng thái từng lệnh bị ảnh hưởng.

### Ví dụ 3: Đã ghi Nợ nhưng chưa có kết quả settlement

Khách hàng bị ghi Nợ 10 triệu VND; X đã gửi lệnh nhưng không nhận được phản hồi cuối. X giữ mã lệnh gốc, tra cứu hệ thống và kiểm tra vị thế. Không gửi mã mới hoặc ghi Nợ khách hàng lần hai. Khi xác nhận settlement thành công, X cập nhật trạng thái và tiếp tục đối chiếu ghi Có tại Y; khi xác nhận thất bại, X hoàn trả theo quy tắc và bút toán phù hợp.

### Ví dụ 4: Settlement hoàn tất nhưng tài khoản đích không thể nhận

Hệ thống đã quyết toán 10 triệu VND từ X sang Y. Y phát hiện tài khoản đích đã đóng nên không thể ghi Có. Y ghi nhận khoản tiền đến chờ xử lý, thông báo/tra soát theo quy tắc và tạo giao dịch hoàn trả nếu đủ điều kiện. Không đảo ngược bút toán settlement gốc bằng một thao tác nội bộ đơn phương.

### Ví dụ 5: Retry và hai lệnh hợp lệ

Khách gửi lệnh `IBP-1001` 10 triệu VND. X đã ghi Nợ và gửi lệnh nhưng phản hồi bị mất. Kênh gửi lại cùng mã; X trả trạng thái lệnh gốc, không tạo thêm nghĩa vụ. Sau đó khách chủ động tạo `IBP-2001` cũng 10 triệu VND cho cùng người nhận. Đây là lệnh thứ hai độc lập; X kiểm tra lại số dư, hạn mức và xử lý riêng.

## 16. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau xác nhận ngân hàng quản lý đúng nghĩa vụ khách hàng, nghĩa vụ liên ngân hàng, kết quả clearing/settlement và số dư. Thời điểm hoàn thành, hạn mức, lịch phiên và cơ chế hoàn trả thực tế phải theo hợp đồng, pháp luật và quy tắc hệ thống thanh toán áp dụng.

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| OBL-01 | Khách hàng gửi lệnh hợp lệ | Ghi nhận đúng nghĩa vụ theo điều kiện dịch vụ; lưu mã lệnh và xác thực |
| OBL-02 | Lệnh mới chỉ được tiếp nhận | Không thông báo đã thanh toán; chưa tạo trạng thái thành công cuối |
| OBL-03 | Ghi Nợ khách hàng trước settlement | Số dư khách hàng giảm; khoản phải trả/chờ quyết toán được ghi nhận riêng |
| OBL-04 | Khách hàng hủy trước mốc không thể hủy | Hủy theo quy tắc; giải phóng/hoàn tiền đúng trạng thái |
| OBL-05 | Khách hàng yêu cầu hủy sau khi lệnh đã gửi | Chỉ hủy khi hệ thống/đối tác xác nhận; không coi yêu cầu hủy là kết quả hủy |
| CLR-01 | Lệnh được hệ thống clearing chấp nhận | Lưu mã tham chiếu, trạng thái và nghĩa vụ tương ứng |
| CLR-02 | Lệnh bị từ chối trước clearing | Cập nhật từ chối; xử lý khoản đã ghi Nợ/giữ tiền theo quy tắc |
| CLR-03 | Quyết toán ròng gồm nhiều lệnh khách hàng | Đối chiếu chi tiết từng lệnh với tổng vị thế ròng; không gộp mất giao dịch |
| SET-01 | Lệnh RTGS được quyết toán | Ghi nhận số tiền và thời điểm settlement; tất toán khoản phải trả tương ứng |
| SET-02 | Vị thế ròng được quyết toán | Tài khoản quyết toán khớp vị thế ròng; các khoản chi tiết được phân bổ đúng |
| SET-03 | Ngân hàng đại lý ghi Nợ nostro | Đối chiếu sao kê, mã tham chiếu, phí và ngày giá trị |
| SET-04 | Thiếu thanh khoản tại thời điểm settlement | Lệnh chờ/từ chối theo quy tắc; không báo thành công và không ghi nhận đã quyết toán |
| SET-05 | Settlement đã chung cuộc | Không đảo trực tiếp settlement gốc; hoàn trả phải theo giao dịch mới và quy tắc |
| BEN-01 | Ngân hàng nhận đã nhận settlement và tài khoản đích hợp lệ | Ghi Có đúng người thụ hưởng; tất toán khoản phải trả chờ phân bổ |
| BEN-02 | Settlement xong nhưng tài khoản đích đã đóng | Ghi nhận tiền đến chờ xử lý; hoàn trả theo quy tắc, không ghi Có sai tài khoản |
| BEN-03 | Tài khoản đích bị cấm ghi Có | Không ghi Có; lưu căn cứ và trạng thái khoản tiền đến |
| BEN-04 | Ngân hàng nhận ghi Có trước settlement theo sản phẩm | Quản lý rõ khoản ứng trước, tính tạm thời/chung cuộc và quyền thu hồi |
| BAL-01 | Chuyển 10 triệu VND, không phí | Ghi Nợ nguồn 10 triệu và ghi Có đích 10 triệu; tham chiếu cùng giao dịch |
| BAL-02 | Chuyển 10 triệu, phí 5.000 VND thu riêng | Ghi Nợ khách hàng 10.005.000; nghĩa vụ liên ngân hàng vẫn 10 triệu |
| BAL-03 | Ghi Nợ khách hàng nhưng chưa settlement | Khoản phải trả vẫn được theo dõi; không ghi nhận đã tất toán |
| BAL-04 | Settlement xong nhưng chưa ghi Có người nhận | Khoản tiền đến chờ phân bổ/tra soát; không bỏ sót nghĩa vụ với ngân hàng chuyển |
| RET-01 | Cùng mã lệnh khách hàng được gửi lại | Trả trạng thái gốc; không ghi Nợ hoặc tạo nghĩa vụ liên ngân hàng lần hai |
| RET-02 | Hệ thống thanh toán gửi lại cùng thông điệp/mã gốc | Không tạo clearing/settlement thứ hai; trả trạng thái đã xử lý |
| RET-03 | Cùng mã nhưng thay đổi số tiền hoặc người nhận | Từ chối xung đột; không tạo giao dịch mới |
| RET-04 | Hai mã riêng cùng số tiền/người nhận | Xử lý hai nghĩa vụ độc lập nếu từng lệnh hợp lệ |
| REC-01 | Đối soát giao dịch khách hàng | Lệnh, phí, số dư nguồn và trạng thái khớp |
| REC-02 | Đối soát clearing | Danh sách lệnh, trạng thái và vị thế ròng khớp |
| REC-03 | Đối soát settlement | Sao kê tài khoản quyết toán/nostro khớp nghĩa vụ được xác nhận |
| REC-04 | Chỉ có một phía bút toán hoặc thiếu trạng thái cuối | Đưa vào ngoại lệ có người xử lý; không tạo lệnh mới để sửa |
| REC-05 | Giao dịch settlement thành công nhưng người nhận chưa được ghi Có | Có mã tra soát và khoản tiền chờ; xử lý đến khi ghi Có/hoàn trả |
| LIQ-01 | Ngân hàng chạm hạn mức hoặc thiếu thanh khoản | Theo dõi lệnh chờ và vị thế; xử lý theo quy tắc thành viên |
| LIQ-02 | Nhiều lệnh đồng thời làm tăng vị thế ròng | Tính vị thế và nhu cầu thanh khoản chính xác; không vượt hạn mức |
| PERF-01 | Tải cao trong giờ đóng phiên | Đạt SLA p95/p99 đã thống nhất; không mất, trùng hoặc ghi sai lệnh |
| PERF-02 | Timeout khi chưa rõ kết quả | Tra cứu mã gốc và trạng thái settlement; không gửi lại bằng mã mới |

Khi nghiệm thu, cần chứng minh được mối liên hệ từ lệnh khách hàng đến thông điệp clearing, vị thế quyết toán, sao kê tài khoản quyết toán và bút toán ghi Có người thụ hưởng. Một lệnh chỉ được coi là hoàn tất theo đúng mốc cam kết; một lần gửi lại không tạo nghĩa vụ hoặc biến động số dư thứ hai.

## 17. Những điểm cần nhớ

- Nghĩa vụ của khách hàng với ngân hàng và nghĩa vụ giữa các ngân hàng là hai quan hệ liên quan nhưng khác nhau.
- Clearing xác định/đối chiếu nghĩa vụ; settlement thực hiện chuyển tiền giữa các thành viên theo quy tắc hệ thống.
- Ghi Nợ khách hàng hoặc gửi thông điệp không tự chứng minh settlement đã hoàn tất.
- RTGS quyết toán từng lệnh; net settlement quyết toán vị thế ròng; ngân hàng đại lý quyết toán qua tài khoản nostro/vostro và chuỗi trung gian.
- Ngân hàng phải theo dõi khoản phải trả/phải thu chuyển tiền khi khách hàng đã bị ghi Nợ nhưng settlement chưa hoàn tất.
- Settlement hoàn tất nhưng người thụ hưởng chưa được ghi Có vẫn là một ngoại lệ phải xử lý và đối soát.
- Hoàn trả sau settlement thường là giao dịch mới có tham chiếu giao dịch gốc; không xóa lịch sử settlement.
- Retry cùng mã là một nghĩa vụ; hai mã riêng được khách hàng xác nhận là hai lệnh độc lập.
- Khi tải cao hoặc kết quả chưa rõ, phải giữ trạng thái trung thực, theo dõi thanh khoản và đối chiếu cả ba lớp: khách hàng, clearing và settlement.
