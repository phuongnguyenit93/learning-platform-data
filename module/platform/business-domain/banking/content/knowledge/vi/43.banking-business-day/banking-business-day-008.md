# Khóa sổ khi còn khoản chờ xác nhận hoặc chờ đối soát

Khóa sổ cuối ngày ngân hàng là việc chốt dữ liệu kế toán và trạng thái vận hành tại một mốc ngày nghiệp vụ, đồng thời xác định rõ những giao dịch đã hoàn tất, những khoản còn đang xử lý và những chênh lệch cần tiếp tục tra soát. Khóa sổ không có nghĩa mọi giao dịch trong ngày đều đã có kết quả cuối cùng. Chuyển tiền liên ngân hàng, giao dịch thẻ, khoản thu chưa xác định người nhận, lệnh bị timeout hoặc file đối soát đến muộn có thể còn tồn tại khi đến giờ cắt.

Điều quan trọng là không trộn lẫn các trạng thái. Tiền đang clearing chưa chắc đã được quyết toán; tiền đã quyết toán nhưng chưa xác định người nhận có thể nằm ở tài khoản suspense; tiền đã ghi Có tài khoản khách hàng nhưng chưa gắn hóa đơn là khoản thu chưa phân bổ ở sổ công nợ; lệnh chi đang được giữ làm giảm số dư khả dụng nhưng chưa chắc đã làm giảm số dư sổ cái. Mỗi trạng thái phải có bút toán, số dư, người xử lý và quy tắc chuyển trạng thái tương ứng.

Khóa sổ phải bảo toàn được số dư sổ cái, số dư khả dụng, hạn mức, khoản giữ, clearing, suspense và các sổ phụ. Giao dịch chưa rõ kết quả phải được mang sang ngày sau với mã tham chiếu, ngày giá trị, tuổi tồn, chủ sở hữu xử lý và thời hạn tra soát. Không tự ghi nhận thành công, thất bại hoặc điều chỉnh số dư chỉ để làm cho báo cáo cuối ngày cân.

Các giờ cắt, thời gian chờ, tài khoản kế toán và số liệu trong bài là giả định học tập. Thực tế phải theo lịch nghiệp vụ của ngân hàng, loại tiền, kênh thanh toán, quy tắc hệ thống thanh toán, hợp đồng và chính sách kế toán được phê duyệt.

## 1. Bản chất của khóa sổ cuối ngày

### 1.1. Chốt một ngày nghiệp vụ

Ngày nghiệp vụ là ngày mà ngân hàng dùng để gom và báo cáo các giao dịch theo lịch vận hành. Mỗi giao dịch có thể mang nhiều mốc thời gian:

- Thời điểm khách hàng khởi tạo lệnh.
- Thời điểm ngân hàng tiếp nhận và kiểm tra lệnh.
- Thời điểm tiền bị giữ hoặc hạn mức bị đặt chỗ.
- Thời điểm ngân hàng gửi lệnh sang hệ thống thanh toán.
- Thời điểm giao dịch được quyết toán.
- Ngày giá trị có hiệu lực tài chính.
- Ngày ghi sổ kế toán.
- Thời điểm giao dịch được đối chiếu và xác nhận cuối cùng.

Không lấy một mốc thay cho tất cả. Lệnh được tạo trước giờ cắt nhưng chưa được ngân hàng tiếp nhận hợp lệ có thể thuộc ngày nghiệp vụ sau. Giao dịch đã quyết toán đúng ngày nhưng file sao kê đến muộn có thể được ghi sổ sau, với ngày giá trị gốc được giữ theo quy tắc.

### 1.2. Mục tiêu của khóa sổ

Khóa sổ phải xác nhận được:

- Tổng số dư đầu ngày, phát sinh Nợ/Có đã ghi sổ và số dư cuối ngày.
- Số dư khả dụng sau khi trừ khoản giữ, phong tỏa và nghĩa vụ đặt chỗ.
- Số tiền đã quyết toán, đang clearing, chưa rõ kết quả, đã trả lại hoặc đã đảo.
- Số dư các tài khoản suspense, clearing, tài khoản thanh toán và tài khoản đối ứng.
- Mức sử dụng hạn mức và hạn mức còn khả dụng theo từng khách hàng/sản phẩm.
- Các giao dịch chưa khớp giữa sổ phụ, sổ cái, sao kê ngân hàng đại lý và hệ thống thanh toán.
- Các khoản tồn được chuyển ngày, lý do, người xử lý và hạn hoàn tất.

### 1.3. Khóa sổ không xóa trạng thái chờ

Một khoản chờ chưa có kết quả cuối vẫn là một phần của tình hình cuối ngày. Phải giữ nguyên trạng thái phù hợp và thể hiện trên báo cáo open items. Không được:

- Tự coi lệnh timeout là thất bại rồi cho khách hàng dùng lại tiền khi ngân hàng nhận có thể đã xử lý.
- Tự coi lệnh đã gửi là thành công và ghi giảm số dư sổ cái khi chưa có căn cứ.
- Xóa khoản giữ để làm tăng số dư khả dụng khi lệnh vẫn còn hiệu lực.
- Ghi Có một tài khoản khách hàng chỉ vì tên hoặc số tiền gần giống.
- Bù trừ các khoản suspense không liên quan để đưa số dư về 0.
- Đẩy mọi sai lệch vào một tài khoản chờ mà không có mã giao dịch và người phụ trách.

## 2. Ngày nghiệp vụ, giờ cắt và ngày giá trị

### 2.1. Các loại ngày cần phân biệt

| Mốc | Ý nghĩa | Ví dụ |
|---|---|---|
| Initiation timestamp | Khách hàng tạo lệnh | 16:58 ngày 30/06. |
| Acceptance timestamp | Ngân hàng tiếp nhận lệnh hợp lệ | 16:59 ngày 30/06. |
| Cut-off time | Mốc nhận lệnh để xử lý trong ngày | 17:00 ngày 30/06 theo giả định. |
| Settlement timestamp | Tiền được quyết toán giữa các bên | 09:15 ngày 01/07. |
| Value date | Ngày hiệu lực tài chính của giao dịch | Có thể là 30/06 hoặc 01/07 tùy kênh/quy tắc. |
| Posting date/accounting date | Ngày bút toán được ghi vào sổ | Có thể là 01/07 nếu kết quả đến sau khi khóa sổ. |
| Reconciliation date | Ngày ngân hàng nhận đủ bằng chứng đối chiếu | Có thể sau ngày settlement. |

Ngày giá trị và ngày ghi sổ không nhất thiết giống nhau. Nếu giao dịch được xác nhận sau giờ khóa sổ nhưng ngày giá trị là ngày trước, phải xử lý theo chính sách bút toán đến muộn/điều chỉnh ngày trước. Không tự sửa báo cáo ngày đã khóa hoặc tự backdate bút toán nếu chưa có quyền.

### 2.2. Giờ cắt theo kênh và đồng tiền

Mỗi kênh có thể có giờ cắt khác nhau:

- Chuyển khoản nội bộ.
- Chuyển khoản liên ngân hàng nhanh.
- Chuyển khoản theo lô/clearing.
- Chuyển tiền quốc tế và ngân hàng đại lý.
- Thanh toán thẻ và quyết toán với tổ chức thẻ.
- Nộp/rút tiền mặt tại quầy hoặc ATM.
- Thu hộ, tài khoản chuyên thu và tài khoản ảo.

Giờ cắt còn phụ thuộc lịch làm việc của hệ thống thanh toán, ngân hàng đại lý, đồng tiền và ngày nghỉ. Không dùng một giờ cắt chung cho mọi loại giao dịch.

### 2.3. Múi giờ và ngày nghỉ

Ngày nghiệp vụ phải được xác định theo lịch và múi giờ được cấu hình cho sản phẩm/kênh. Giao dịch xuyên biên giới có thể được xử lý theo múi giờ của ngân hàng gửi, ngân hàng nhận hoặc hệ thống thanh toán. Cần lưu timestamp có múi giờ và ngày nghiệp vụ đã quy đổi; không suy ra ngày chỉ từ chuỗi thời gian không có múi giờ.

Nếu giao dịch rơi vào ngày nghỉ, cần áp dụng quy tắc ngày làm việc kế tiếp, ngày giá trị và lãi/phí theo hợp đồng. Không tự chuyển mọi giao dịch ngày nghỉ sang ngày sau nếu hệ thống thanh toán vẫn hoạt động.

### 2.4. Quy tắc phân loại giao dịch quanh giờ cắt

Với giao dịch gần giờ cắt, phải xác định:

- Lệnh đã được ngân hàng tiếp nhận hợp lệ trước hay sau cut-off.
- Ngân hàng đã giữ tiền/hạn mức chưa.
- Kênh đã chấp nhận xử lý trong ngày hay chuyển sang ngày sau.
- Có mã settlement hoặc xác nhận từ ngân hàng nhận chưa.
- Ngày giá trị theo quy tắc kênh là ngày nào.

Thông báo “đã gửi” không đồng nghĩa với “đã quyết toán”. Trạng thái cuối phải dựa trên bằng chứng từ hệ thống thanh toán/sao kê.

## 3. Vòng đời giao dịch và trạng thái tại giờ khóa sổ

### 3.1. Các trạng thái nghiệp vụ

| Trạng thái | Ý nghĩa | Xử lý khi khóa sổ |
|---|---|---|
| Initiated | Khách hàng tạo lệnh | Chưa ghi nhận thành công; kiểm tra đã được ngân hàng tiếp nhận chưa. |
| Accepted | Ngân hàng tiếp nhận và kiểm tra sơ bộ đạt | Có thể đã giữ tiền/hạn mức; chưa mặc nhiên là settled. |
| Held/reserved | Tiền hoặc hạn mức được giữ để chờ xử lý | Trừ khỏi khả dụng theo chính sách; theo dõi riêng với sổ cái. |
| Sent | Lệnh đã gửi sang hệ thống thanh toán/đối tác | Chờ phản hồi; có thể thành công, từ chối hoặc chưa rõ kết quả. |
| Acknowledged | Đối tác xác nhận đã nhận thông điệp | Chưa chắc đã quyết toán; cần phân biệt ACK tiếp nhận và settlement confirmation. |
| Settled | Giao dịch được quyết toán theo quy tắc kênh | Ghi nhận theo ngày giá trị và sơ đồ kế toán. |
| Posted | Bút toán đã ghi sổ | Tác động đến số dư sổ cái. |
| Rejected | Lệnh bị từ chối trước khi hoàn tất | Giải phóng khoản giữ nếu có; không ghi Nợ cuối cùng nếu chưa post. |
| Returned | Tiền đã chuyển nhưng sau đó bị trả lại | Ghi nhận dòng tiền trả và khôi phục nghĩa vụ theo đúng giao dịch gốc. |
| Reversed | Giao dịch/bút toán được đảo theo xác nhận hợp lệ | Ghi bút toán đảo liên kết với giao dịch gốc. |
| Unknown/uncertain | Timeout hoặc thiếu xác nhận cuối | Giữ trạng thái chờ; tra soát trước khi retry hoặc giải phóng tiền. |

### 3.2. Phân biệt ACK và settlement

ACK có thể chỉ xác nhận thông điệp đã đến hệ thống nhận. Nó không nhất thiết xác nhận tiền đã được chuyển cho người thụ hưởng. Cần biết loại xác nhận đang nhận:

- ACK tiếp nhận thông điệp.
- Xác nhận hợp lệ về mặt định dạng.
- Xác nhận chấp nhận xử lý.
- Xác nhận quyết toán.
- Xác nhận ghi Có tài khoản thụ hưởng.

Chỉ trạng thái được quy định là kết quả cuối của kênh mới đủ làm căn cứ hoàn tất giao dịch.

### 3.3. Trạng thái không được gộp

Không gộp các trạng thái held, sent, settled, posted thành một trạng thái “đã xử lý”. Mỗi trạng thái có tác động khác nhau:

- Held làm giảm số dư khả dụng hoặc hạn mức còn lại.
- Settled xác nhận nghĩa vụ thanh toán đã được thực hiện theo kênh.
- Posted tác động đến sổ cái.
- Rejected giải phóng khoản giữ theo quy tắc.
- Unknown giữ nguyên nghĩa vụ tra soát cho đến khi có kết quả.

## 4. Phân loại các khoản còn mở khi khóa sổ

### 4.1. Clearing/settlement pending

Khoản clearing phản ánh tiền đang trong quá trình thanh toán hoặc chờ quyết toán. Có thể bao gồm tiền chuyển đi đã gửi, tiền chuyển đến đang chờ nhận, giao dịch thẻ chờ quyết toán hoặc khoản thanh toán qua ngân hàng đại lý.

Không ghi nhận tiền đã nhận cuối cùng nếu chỉ có bằng chứng khách hàng đã khởi tạo lệnh hoặc tài khoản nguồn bị ghi Nợ nhưng hệ thống nhận chưa quyết toán.

### 4.2. Suspense liability

Tiền đã quyết toán nhưng chưa xác định được người thụ hưởng hoặc tài khoản đích hợp lệ có thể được ghi nhận vào tài khoản phải trả chờ xử lý. Cần mã giao dịch, đồng tiền, ngày giá trị, nguồn gửi, lý do chưa xác định và người phụ trách.

Khi đã xác định được người thụ hưởng, chuyển từ suspense sang tài khoản tiền gửi đúng đối tượng. Nếu phải trả lại, giảm suspense khi việc hoàn trả được thực hiện theo quy tắc kế toán. Không tự ghi nhận suspense thành thu nhập do tồn lâu.

### 4.3. Khoản thu chưa phân bổ

Nếu tài khoản khách hàng đã xác định và tiền đã ghi Có, nhưng thiếu mã hóa đơn/mục đích thanh toán, đây thường là khoản thu chưa phân bổ ở sổ phụ công nợ của khách hàng. Không tạo suspense GL lần nữa cho cùng dòng tiền.

### 4.4. Khoản giữ (hold/reservation)

Khoản giữ làm giảm số dư khả dụng hoặc hạn mức còn lại, nhưng chưa nhất thiết là bút toán giảm tiền gửi trên sổ cái. Ví dụ:

- Lệnh chuyển tiền đang chờ xác nhận.
- Giao dịch thẻ đã được ủy quyền nhưng chưa quyết toán.
- Tiền bị phong tỏa theo hợp đồng hoặc yêu cầu pháp lý.
- Khoản ký quỹ hoặc số tiền đặt chỗ cho nghĩa vụ.

Mỗi khoản giữ phải liên kết với giao dịch/nghĩa vụ, số tiền, đồng tiền, ngày bắt đầu, điều kiện giải phóng và quyền phê duyệt.

### 4.5. Giao dịch chưa rõ kết quả

Nếu hệ thống bị timeout sau khi gửi lệnh, chưa biết ngân hàng nhận đã thực hiện hay chưa. Đây là trạng thái unknown, không phải rejected. Giữ nguyên mã lệnh gốc, tra cứu trạng thái qua kênh chính thức và không tạo lệnh mới bằng mã khác cho đến khi xác định kết quả.

### 4.6. Bảng phân loại nhanh

| Khoản còn mở | Tiền đã quyết toán? | Ảnh hưởng sổ cái | Ảnh hưởng khả dụng/hạn mức |
|---|---|---|---|
| Lệnh chi đang giữ | Chưa chắc | Chưa giảm nếu chưa post | Giảm theo số tiền hold |
| Lệnh đã gửi, chưa có kết quả | Chưa rõ | Theo trạng thái bút toán thực tế; không tự ghi Nợ lần hai | Thường tiếp tục giữ tiền nếu lệnh còn hiệu lực |
| Tiền đến đã settled, chưa rõ người nhận | Có | Tăng tài sản quyết toán và tăng suspense liability | Chưa ghi Có số dư khả dụng của khách hàng cụ thể |
| Tiền đã ghi Có khách hàng, thiếu invoice | Có | Tăng tiền gửi khách hàng | Tăng số dư khách hàng; công nợ chưa phân bổ ở sổ phụ |
| Giao dịch thẻ authorized, chưa clearing | Chưa quyết toán cuối | Thường chưa ghi sổ cuối cùng | Giảm khả dụng theo hold |
| Return pending | Đang chờ tiền quay về | Không tự ghi giảm suspense trước khi có căn cứ | Theo dõi khoản phải trả và trạng thái return |

## 5. Tác động đến số dư, khoản giữ và hạn mức

### 5.1. Số dư sổ cái

Số dư sổ cái phản ánh các bút toán đã ghi sổ:

\[
ClosingLedger = OpeningLedger + PostedCredits - PostedDebits + PostedAdjustments
\]

Chỉ cộng các khoản đã post theo quy tắc kế toán. Lệnh initiated, held hoặc sent chưa post không tự làm giảm số dư sổ cái.

### 5.2. Số dư khả dụng

Mô hình đơn giản cho tài khoản thanh toán:

\[
AvailableBalance = LedgerBalance - ActiveHolds - LegalBlocks + AvailableOverdraft
\]

Phải xác định khoản giữ nào còn hiệu lực tại giờ khóa sổ. Không trừ một khoản vừa được ghi Nợ vừa còn nằm trong hold sau khi chuyển trạng thái; cũng không giải phóng hold khi lệnh vẫn có thể được thực hiện.

### 5.3. Hạn mức giao dịch và hạn mức tín dụng

Hạn mức còn khả dụng có thể bị ảnh hưởng bởi:

- Giao dịch đã sử dụng hạn mức và đã ghi sổ.
- Khoản đặt chỗ cho lệnh đang chờ.
- Cam kết tín dụng còn hiệu lực.
- Khoản cấp tín dụng đã giải ngân.
- Khoản phong tỏa hoặc điều kiện hạn mức theo hợp đồng.

Khi giao dịch được post hoặc cam kết được giải phóng, phải chuyển mức sử dụng giữa các trạng thái tương ứng. Không vừa giữ reservation vừa cộng toàn bộ giao dịch đã post cho cùng một nghĩa vụ.

### 5.4. Không dùng số dư khả dụng thay cho sổ cái

Số dư khả dụng có thể thấp hơn sổ cái vì khoản giữ. Chênh lệch này không phải sai lệch kế toán nếu từng khoản giữ hợp lệ, có thời hạn và truy nguyên được. Ngược lại, nếu hold đã hết hiệu lực nhưng chưa giải phóng, số dư khả dụng bị thấp sai.

## 6. Xử lý khoản tiền vào còn chờ

### 6.1. Tiền vào chưa quyết toán

Nếu chỉ có thông báo từ ngân hàng gửi hoặc khách hàng cung cấp ảnh lệnh chuyển:

- Chưa ghi nhận tiền đã nhận cuối cùng.
- Theo dõi trạng thái clearing.
- Tra cứu mã giao dịch và ngân hàng gửi/nhận.
- Không tăng số dư khả dụng của người thụ hưởng khi chưa có căn cứ.
- Nếu đến sau giờ cắt, áp dụng ngày nghiệp vụ và ngày giá trị theo kênh.

### 6.2. Tiền đã quyết toán nhưng chưa xác định người nhận

Ghi nhận tài sản quyết toán và nghĩa vụ suspense theo sơ đồ tài khoản. Mở hồ sơ tra soát với:

- Bank transaction ID/settlement reference.
- Tài khoản nguồn, ngân hàng gửi, payer.
- Tài khoản thụ hưởng khai báo và dữ liệu nhận được.
- Số tiền, đồng tiền, ngày giá trị.
- Nguyên nhân chưa thể ghi Có.
- Bằng chứng cần bổ sung, người phụ trách và hạn xử lý.

### 6.3. Tiền đã ghi Có khách hàng nhưng chưa rõ hóa đơn

Giữ tiền trong tài khoản khách hàng theo trạng thái đã ghi sổ. Đánh dấu khoản thu chưa phân bổ ở sổ phụ công nợ nếu phù hợp. Không giữ lại tiền hoặc chuyển vào suspense chỉ vì khách hàng chưa chỉ định hóa đơn.

### 6.4. Tiền vào sau giờ cắt

Nếu tiền được quyết toán sau giờ cắt, cần xác định ngày giá trị và ngày nghiệp vụ theo quy tắc. Không mặc định ghi nhận vào ngày trước chỉ vì người gửi tạo lệnh trước cut-off. Nếu ngân hàng nhận xác nhận ngày giá trị trước nhưng file đến muộn, xử lý theo quy tắc late posting và giữ nguyên bằng chứng thời gian.

## 7. Xử lý khoản tiền ra còn chờ

### 7.1. Lệnh chi đã giữ nhưng chưa gửi

Giữ tiền ở trạng thái reservation. Số dư sổ cái chưa giảm; số dư khả dụng giảm. Nếu lệnh hết hạn hoặc bị hủy hợp lệ trước khi gửi, giải phóng hold đúng một lần.

### 7.2. Lệnh đã gửi nhưng chưa có kết quả cuối

Giữ mã lệnh gốc và khoản reservation. Tra cứu trạng thái ở ngân hàng nhận/clearing. Không gửi lại bằng mã mới chỉ vì khách hàng chưa thấy thông báo thành công.

### 7.3. Lệnh đã quyết toán nhưng posting đến muộn

Nếu có bằng chứng settlement, ghi nhận theo quy tắc kế toán và ngày giá trị. Nếu ngày posting rơi vào ngày sau, đưa vào danh sách late settlement/late posting để đối chiếu với ngày nghiệp vụ gốc. Không ghi nhận một giao dịch hai lần khi file sao kê và thông điệp realtime cùng đến.

### 7.4. Lệnh bị từ chối

Nếu lệnh bị từ chối trước khi ghi sổ:

- Không ghi Nợ cuối cùng.
- Giải phóng hold đúng một lần.
- Ghi nhận mã từ chối và lý do.
- Cập nhật số dư khả dụng.

Nếu đã có bút toán tạm hoặc clearing, xử lý theo sơ đồ tài khoản và trạng thái thực tế; không chỉ xóa dòng pending.

### 7.5. Giao dịch bị trả lại sau khi đã chuyển

Return là một dòng tiền/sự kiện riêng liên kết với giao dịch gốc. Cần ghi nhận số tiền thực trả lại, phí nếu có căn cứ, ngày giá trị và tác động khôi phục số dư. Không coi lệnh return đã tạo là tiền đã quay về.

## 8. Quy trình khóa sổ cuối ngày

### 8.1. Chốt cửa sổ tiếp nhận theo lịch

Xác định ngày nghiệp vụ, múi giờ, cut-off từng kênh/đồng tiền và các luồng được phép tiếp tục sau giờ cắt. Những giao dịch tiếp nhận sau cut-off phải được phân loại theo lịch kênh, không tự động gán vào ngày đã khóa.

### 8.2. Chốt phát sinh đã ghi sổ

Lấy số dư đầu ngày, các bút toán Nợ/Có đã post và điều chỉnh hợp lệ. Kiểm tra tổng Nợ bằng tổng Có theo từng batch/sổ cái và đảm bảo mọi bút toán có mã giao dịch, ngày giá trị, ngày posting và tài khoản đối ứng.

### 8.3. Chụp trạng thái các khoản giữ

Tổng hợp hold/reservation theo:

- Tài khoản, khách hàng và sản phẩm.
- Mã giao dịch hoặc nghĩa vụ gốc.
- Số tiền, đồng tiền và ngày bắt đầu.
- Trạng thái hiện tại và lý do giữ.
- Thời hạn/điều kiện giải phóng.
- Người tạo, người phê duyệt và đơn vị xử lý.

Đối chiếu hold với lệnh pending, giao dịch thẻ, phong tỏa pháp lý và cam kết. Không để khoản giữ mồ côi không có giao dịch tham chiếu.

### 8.4. Chốt clearing và settlement

Đối chiếu tổng lệnh gửi, ACK, settlement confirmation, return và reversal với dữ liệu ngân hàng thanh toán/đối tác. Tách khoản đã quyết toán khỏi khoản chỉ mới gửi hoặc mới được tiếp nhận.

### 8.5. Chốt suspense và open items

Mỗi khoản tồn phải có mã case, số tiền, đồng tiền, ngày giá trị, tuổi tồn, nguyên nhân, người phụ trách, hạn tra soát và hành động tiếp theo. Phân loại theo mức trọng yếu và loại rủi ro; các khoản lớn, có dấu hiệu gian lận hoặc ảnh hưởng số dư khách hàng cần chuyển cấp theo quy định.

### 8.6. Đối chiếu sổ phụ và sổ cái

Đối chiếu tiền gửi, cho vay, thẻ, ký quỹ, clearing, suspense, tài khoản nostro/vostro và các tài khoản trung gian. Tổng số dư sổ phụ phải khớp sổ cái sau các khoản điều chỉnh hợp lệ. Chênh lệch chưa giải thích phải có mã break, không được bù trừ bằng một bút toán tổng không rõ nguồn.

### 8.7. Phê duyệt khóa sổ

Người lập báo cáo và người phê duyệt phải được phân quyền. Trường hợp ngoại lệ, điều chỉnh sau giờ cắt, back-value hoặc force close phải có căn cứ, số tiền, ảnh hưởng và phê duyệt theo ma trận quyền. Không dùng quyền quản trị để bỏ qua giao dịch chưa rõ kết quả.

### 8.8. Chuyển khoản tồn sang ngày sau

Khi ngày nghiệp vụ được khóa:

- Giữ nguyên transaction ID và settlement reference.
- Giữ ngày giá trị gốc nếu đã xác định.
- Ghi nhận ngày posting/điều chỉnh thực tế.
- Chuyển trạng thái pending/unknown/return pending sang sổ theo dõi ngày sau.
- Giữ khoản hold nếu nghĩa vụ vẫn có thể được thực hiện.
- Giao case cho đơn vị/người phụ trách và đặt thời hạn tra soát.
- Không tạo lệnh thanh toán mới cho cùng chỉ thị khi chưa xác định kết quả lệnh cũ.

## 9. Tình huống thực hành EOD-2027-06-30

### 9.1. Dữ kiện đầu ngày

Tài khoản doanh nghiệp A-001 có số dư sổ cái đầu ngày 30/06/2027 là 1.000 triệu VND. Trong ngày:

| Phát sinh đã ghi sổ | Số tiền |
|---|---:|
| Tổng tiền vào đã post | +300 triệu |
| Tổng tiền ra đã post | -250 triệu |
| **Số dư sổ cái trước các khoản chờ** | **1.050 triệu** |

Ngoài ra, tài khoản có khoản giữ hợp lệ từ trước là 30 triệu. Số dư khả dụng trước các lệnh mới là:

\[
Available = 1.050 - 30 = 1.020\ triệu\ VND
\]

### 9.2. Ba lệnh chuyển tiền chưa có kết quả cuối

| Mã lệnh | Số tiền | Chỉ thị | Trạng thái lúc 16:55 |
|---|---:|---|---|
| PAY-701 | 120 triệu | Lệnh độc lập thứ nhất | Đã gửi, chưa có settlement cuối |
| PAY-702 | 120 triệu | Lệnh độc lập thứ hai | Đã gửi, chưa có settlement cuối |
| PAY-703 | 40 triệu | Lệnh độc lập thứ ba | Timeout sau khi gửi, chưa rõ kết quả |
| **Tổng** | **280 triệu** | | |

PAY-701 và PAY-702 được khách hàng tạo thành hai chỉ thị riêng, mỗi lệnh có mã lệnh và xác thực riêng. Cả hai cùng xuất phát từ A-001 và cùng số tiền 120 triệu, nhưng là hai nghĩa vụ thanh toán độc lập. Thông điệp PAY-702 sau đó được gửi lại với cùng mã chỉ thị gốc; lần gửi lại này là retry, không phải lệnh thứ ba.

Theo giả định, ngân hàng đã giữ tiền cho cả ba lệnh. Tổng hold mới là 280 triệu. Tổng hold cuối ngày gồm khoản cũ 30 triệu và ba lệnh mới 280 triệu:

\[
TotalHolds = 30 + 120 + 120 + 40 = 310\ triệu\ VND
\]

Số dư khả dụng sau khi giữ:

\[
Available = 1.050 - 310 = 740\ triệu\ VND
\]

### 9.3. Trạng thái tại thời điểm khóa sổ

| Chỉ tiêu | Giá trị cuối ngày 30/06 |
|---|---:|
| Số dư sổ cái | 1.050 triệu |
| Khoản giữ cũ | 30 triệu |
| Hold PAY-701 | 120 triệu |
| Hold PAY-702 | 120 triệu |
| Hold PAY-703 | 40 triệu |
| Tổng khoản giữ | 310 triệu |
| Số dư khả dụng | 740 triệu |
| Tiền đã ghi Nợ cho ba lệnh chờ | 0 |
| Trạng thái | Ba lệnh pending/unknown, chờ đối soát |

Không ghi giảm sổ cái 280 triệu chỉ vì ba lệnh đã gửi. Không giải phóng hold 280 triệu chỉ vì chưa nhận được phản hồi. Báo cáo EOD phải thể hiện ledger 1.050 triệu và available 740 triệu, cùng danh sách ba lệnh còn mở.

### 9.4. Kết quả nhận được ngày 01/07

Giả định kết quả tra soát ngày sau:

- PAY-701 được ngân hàng nhận xác nhận đã quyết toán; ngày giá trị là 30/06, nhưng ngân hàng nhận thông điệp xác nhận sau khi ngày 30/06 đã khóa sổ. Bút toán được ghi ngày 01/07 theo quy tắc late posting, giữ value date 30/06.
- PAY-702 bị từ chối; không có dòng tiền chuyển đi cuối cùng. Hold 120 triệu được giải phóng.
- PAY-703 được quyết toán ngày 01/07; value date và posting date đều là 01/07. Hold 40 triệu chuyển thành giao dịch đã ghi sổ.
- Thông điệp retry PAY-702 cùng mã gốc không tạo thêm hold hoặc bút toán.

### 9.5. Số dư sau khi xử lý các kết quả

Sổ cái sau hai khoản ghi Nợ thực tế:

\[
Ledger = 1.050 - 120 - 40 = 890\ triệu\ VND
\]

Các hold của PAY-701 và PAY-703 được giải phóng khi chuyển sang ghi sổ; hold PAY-702 được giải phóng do từ chối. Chỉ còn hold cũ 30 triệu:

\[
Available = 890 - 30 = 860\ triệu\ VND
\]

| Chỉ tiêu | Cuối 30/06 | Sau xử lý ngày 01/07 |
|---|---:|---:|
| Số dư sổ cái | 1.050 triệu | 890 triệu |
| Hold cũ | 30 triệu | 30 triệu |
| Hold PAY-701 | 120 triệu | 0 |
| Hold PAY-702 | 120 triệu | 0 |
| Hold PAY-703 | 40 triệu | 0 |
| Số dư khả dụng | 740 triệu | 860 triệu |
| Tổng tiền ra được ghi sổ trong ba lệnh | 0 | 160 triệu |

Ảnh chụp khóa sổ ngày 30/06 vẫn thể hiện ledger 1.050 triệu và available 740 triệu. Khoản PAY-701 có value date 30/06 nhưng posting date 01/07 phải xuất hiện trong báo cáo late posting/điều chỉnh ngày trước; việc có mở lại kỳ hoặc điều chỉnh báo cáo ngày 30/06 hay không phải theo chính sách kế toán và quyền phê duyệt. PAY-703 thuộc ngày 01/07. Không âm thầm ghi cả hai vào ngày 30/06 hoặc gán cả hai vào ngày 01/07 mà bỏ mất ngày giá trị.

## 10. Bút toán và cách chuyển trạng thái

Tên tài khoản dưới đây mang tính mô tả. Tài khoản clearing, tiền gửi, suspense và đối ứng thực tế phải theo sơ đồ tài khoản ngân hàng.

### 10.1. Giao dịch đã post trong ngày

Nếu khách hàng chuyển 250 triệu đã quyết toán:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng nguồn | Tiền thanh toán/clearing hoặc tiền gửi người thụ hưởng | 250.000.000 |

Bút toán phải gắn mã giao dịch và ngày giá trị. Với chuyển nội bộ, tài khoản đối ứng có thể là tiền gửi của người nhận.

### 10.2. Lệnh chi đang hold

Hold 120 triệu chưa phải bút toán giảm tiền gửi nếu chưa có settlement/posting. Theo dõi trong sổ phụ hold/reservation:

| Chỉ tiêu | Trước hold | Sau hold |
|---|---:|---:|
| Số dư sổ cái | 1.050 triệu | 1.050 triệu |
| Số dư khả dụng | 1.020 triệu | 900 triệu |
| Hold mới | 0 | 120 triệu |

Không ghi Nợ tiền gửi 120 triệu chỉ vì đã tạo hold.

### 10.3. Khi lệnh được quyết toán và ghi sổ

Khi PAY-701 120 triệu được xác nhận thành công:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán khách hàng A-001 | Tiền thanh toán/clearing hoặc tài khoản người thụ hưởng | 120.000.000 |

Đồng thời giải phóng hold PAY-701 đúng một lần. Nếu hold không được giải phóng, số dư khả dụng bị trừ hai lần.

### 10.4. Khi lệnh bị từ chối

PAY-702 bị từ chối trước settlement:

- Không ghi Nợ tiền gửi 120 triệu.
- Giải phóng hold PAY-702 120 triệu.
- Lưu mã từ chối, thời điểm và nguồn xác nhận.
- Cập nhật số dư khả dụng tăng 120 triệu.

### 10.5. Tiền đến đã settled nhưng chưa xác định người nhận

Nếu ngân hàng nhận 50 triệu nhưng chưa xác định tài khoản người thụ hưởng:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tài sản quyết toán/tiền tại ngân hàng thanh toán | | 50.000.000 |
| | Phải trả chờ xử lý – suspense liability | 50.000.000 |

Khi xác định được khách hàng A:

| Nợ | Có | Số tiền |
|---|---|---:|
| Phải trả chờ xử lý – suspense liability | | 50.000.000 |
| | Tiền gửi thanh toán khách hàng A | 50.000.000 |

Nếu tài khoản A đã được ghi Có và chỉ thiếu mã hóa đơn, không ghi thêm suspense GL cho cùng dòng tiền.

### 10.6. Return hoặc reversal

Nếu khoản đã chuyển bị trả lại, ghi nhận dòng tiền về và bút toán đối ứng liên kết với giao dịch gốc. Nếu chỉ mới tạo yêu cầu return nhưng chưa có tiền quay về, giữ trạng thái return pending; không giảm nghĩa vụ hoặc tăng số dư khách hàng như thể đã nhận tiền.

## 11. Phân biệt retry và hai lệnh độc lập khi khóa sổ

### 11.1. Retry cùng lệnh

Một lệnh PAY-702 đã được tiếp nhận và giữ 120 triệu. Kênh gửi không nhận được phản hồi nên gửi lại thông điệp cùng mã lệnh gốc PAY-702.

Kết quả đúng:

- Tra cứu mã lệnh gốc và trạng thái hiện tại.
- Trả lại trạng thái pending/held/rejected/settled của lệnh gốc.
- Không tạo hold 120 triệu lần hai.
- Không ghi Nợ thêm lần hai.
- Không gửi thêm tiền sang ngân hàng nhận.
- Không tạo thêm open item độc lập.

### 11.2. Hai lệnh độc lập cùng tài khoản, cùng số tiền

PAY-701 và PAY-702 đều 120 triệu từ A-001. Chúng có hai mã chỉ thị riêng, hai lần xác thực riêng và hai nghĩa vụ thanh toán riêng. Nếu cả hai được thực hiện, ngân hàng phải ghi nhận hai khoản 120 triệu; không gộp chỉ vì tài khoản nguồn và số tiền giống nhau.

### 11.3. Dấu hiệu cần đối chiếu

| Dấu hiệu | Retry | Hai lệnh độc lập |
|---|---|---|
| Mã chỉ thị gốc | Cùng mã hoặc liên kết retry rõ ràng | Hai mã riêng |
| Sự kiện xác thực | Một lần xác thực cho lệnh gốc | Có căn cứ xác thực riêng cho từng lệnh |
| Nghĩa vụ thanh toán | Một nghĩa vụ | Hai nghĩa vụ |
| Hold | Một hold | Hai hold riêng |
| Dòng tiền quyết toán | Một dòng | Có thể có hai dòng riêng |
| Đối soát | Nhiều thông điệp, một giao dịch | Hai giao dịch riêng |

Không deduplicate chỉ theo tài khoản nguồn, số tiền, người thụ hưởng hoặc thời gian gần nhau. Cũng không mặc định hai mã thông điệp khác nhau là hai lệnh nếu một mã chỉ là retry do ngân hàng/đối tác gửi lại.

## 12. Ngoại lệ và cách xử lý

| Tình huống | Kiểm tra nghiệp vụ | Kết quả mong đợi |
|---|---|---|
| Lệnh tạo trước cut-off nhưng được ngân hàng tiếp nhận sau cut-off | Kiểm tra acceptance timestamp và quy tắc kênh | Xác định ngày nghiệp vụ theo acceptance/cut-off, không chỉ theo thời điểm khách hàng tạo lệnh. |
| Có ACK nhưng chưa có settlement | Xác định loại ACK | Giữ trạng thái chờ; không kết luận tiền đã quyết toán. |
| Tài khoản nguồn đã bị trừ nhưng ngân hàng nhận chưa xác nhận | Tra cứu transaction ID và clearing | Giữ unknown; không gửi lệnh mới bằng mã khác. |
| Tiền vào đã settled nhưng chưa xác định người nhận | Kiểm tra tài khoản đích và remittance | Ghi suspense liability, mở case tra soát. |
| Tài khoản khách hàng đã được ghi Có nhưng thiếu invoice ID | Kiểm tra account holder | Giữ tiền gửi khách hàng; theo dõi unapplied cash ở sổ công nợ. |
| File sao kê đến sau khóa sổ | Đối chiếu settlement reference và ngày giá trị | Ghi nhận late posting theo chính sách; không tạo giao dịch trùng. |
| Giao dịch có value date ngày trước, posting ngày sau | Kiểm tra bằng chứng và quyền back-value | Giữ hai mốc ngày; xử lý điều chỉnh kỳ theo chính sách. |
| Lệnh bị từ chối sau khi hold | Đối chiếu hold ID và rejection code | Giải phóng hold đúng một lần; không ghi Nợ cuối cùng. |
| Lệnh đã settled nhưng hold chưa giải phóng | Đối chiếu settlement và reservation | Chuyển hold sang posted và giải phóng reservation; tránh trừ khả dụng hai lần. |
| Lệnh timeout, sau đó khách hàng gửi lại cùng ID | Tra cứu lệnh gốc | Retry trả trạng thái gốc; không tạo hold hoặc posting lần hai. |
| Hai lệnh riêng cùng số tiền và tài khoản | Kiểm tra mã lệnh/xác thực riêng | Ghi nhận độc lập nếu có hai chỉ thị hợp lệ. |
| Thanh toán một phần | Đối chiếu số tiền settled và phần còn lại | Chỉ giảm hold/ghi sổ phần đã thực hiện; phần chưa thực hiện tiếp tục theo trạng thái. |
| Return mới gửi, chưa có kết quả | Tra cứu return reference | Giữ return pending; không ghi nhận tiền đã về. |
| Return thành công một phần | Đối chiếu số tiền thực nhận lại | Giảm nghĩa vụ theo phần trả thành công; phần còn lại tiếp tục chờ. |
| Reversal đến sau khóa sổ | Đối chiếu giao dịch gốc, ngày giá trị và ngày reversal | Ghi bút toán đảo liên kết; báo cáo late reversal. |
| Ngày nghỉ hoặc hệ thống thanh toán đóng | Kiểm tra lịch kênh và đồng tiền | Chuyển ngày nghiệp vụ theo lịch; giữ nguyên dấu vết khởi tạo. |
| Tỷ giá thay đổi khi giao dịch ngoại tệ đang chờ | Kiểm tra ngày giá trị và quy tắc tỷ giá | Không tự quy đổi theo tỷ giá hiện tại nếu giao dịch đã có tỷ giá chốt hợp lệ. |
| Phí bị khấu trừ | Kiểm tra bên chịu phí và hợp đồng | Hạch toán phí riêng; không tự giảm số phải trả. |
| Hold không có giao dịch tham chiếu | Tra cứu nguồn tạo hold | Mở break; không xóa bằng bút toán tổng. |
| Suspense tồn lâu | Kiểm tra tuổi tồn, chủ sở hữu và căn cứ pháp lý | Escalate; không tự chuyển sang thu nhập. |
| Sổ phụ và GL không khớp | Đối chiếu theo tài khoản và transaction ID | Tạo break có người xử lý; không force balance. |
| Hạn mức bị giữ nhưng lệnh đã hủy | Kiểm tra trạng thái hủy có hiệu lực | Giải phóng reservation theo đúng quyền và ngày hiệu lực. |
| Có lệnh phong tỏa pháp lý | Kiểm tra nội dung, phạm vi và thời hạn | Không giải phóng hoặc chuyển tiền trái lệnh. |

## 13. Tải cao, độ trễ và tính đúng của khóa sổ

Cuối ngày, đặc biệt sau giờ cắt hoặc sau kỳ nghỉ, số lượng thông điệp thanh toán, file sao kê, giao dịch thẻ và yêu cầu tra soát có thể tăng mạnh. Ngân hàng phải bảo đảm kết quả tiền và trạng thái giao dịch không phụ thuộc vào thứ tự thông điệp đến.

### 13.1. Chỉ số cần theo dõi

- P95/P99 từ khi tiếp nhận lệnh đến khi xác định trạng thái cuối.
- P95/P99 từ settlement đến posting.
- P95/P99 từ khi nhận file sao kê đến khi đối chiếu xong.
- Tuổi tồn đọng lệnh unknown, clearing pending, suspense và return pending.
- Số lượng/giá trị hold chưa giải phóng.
- Tỷ lệ retry, duplicate posting, duplicate hold và reversal lệch.
- Tỷ lệ giao dịch được đối soát tự động và tỷ lệ break cần xử lý thủ công.
- Thời gian hoàn tất khóa sổ theo từng kênh, đồng tiền và đơn vị.

SLA phải tách thời gian xử lý nội bộ khỏi thời gian chờ ngân hàng đại lý, clearing, tổ chức thẻ, ngân hàng nhận hoặc khách hàng.

### 13.2. Tính đúng khi nhiều giao dịch đồng thời

- Mỗi chỉ thị thanh toán có mã gốc duy nhất và trạng thái riêng.
- Retry cùng chỉ thị không tạo thêm hold, bút toán hoặc dòng tiền.
- Hai lệnh độc lập có hai chỉ thị và căn cứ xác thực riêng phải được xử lý riêng.
- Kiểm tra số dư và giữ tiền phải dựa trên số dư khả dụng mới nhất.
- Khi chuyển hold sang posted, giải phóng hold tương ứng đúng một lần.
- Khi từ chối, giải phóng hold đúng một lần.
- Tổng hold không vượt số tiền được phép giữ và phải truy nguyên được.
- Không để cùng một settlement được ghi sổ từ cả realtime message và statement file.
- Số dư sổ cái, khả dụng, clearing và suspense phải đối chiếu được theo từng giao dịch.
- Không force close bằng cách xóa hoặc net các khoản chưa rõ kết quả.

### 13.3. Giao dịch chưa rõ kết quả

Nếu kênh timeout, tra cứu bằng mã chỉ thị gốc, mã giao dịch ngân hàng, settlement reference và trạng thái hold. Không tạo lệnh mới trước khi xác định lệnh gốc thành công, thất bại hay còn xử lý.

Nếu đã có settlement nhưng chưa có posting, đưa vào late settlement queue và đối chiếu ngày giá trị. Nếu chưa có settlement, tiếp tục clearing/unknown theo quy tắc. Nếu giao dịch bị từ chối, giải phóng hold sau khi có xác nhận cuối. Nếu giao dịch đã thành công, chuyển hold sang bút toán đúng một lần.

## 14. Đối soát cuối ngày

### 14.1. Đối soát sổ cái và sổ phụ

Đối chiếu:

1. Số dư đầu ngày từng tài khoản GL.
2. Tổng phát sinh Nợ/Có đã post trong ngày.
3. Tổng bút toán điều chỉnh, reversal và late posting.
4. Số dư cuối ngày GL.
5. Tổng số dư sổ phụ tiền gửi, cho vay, thẻ, ký quỹ và tài khoản khác.
6. Các khoản giữ và phong tỏa được theo dõi ngoài sổ cái hoặc trong sổ phụ.

### 14.2. Đối soát clearing/settlement

Đối chiếu theo từng kênh:

- Tổng lệnh gửi và lệnh nhận.
- ACK tiếp nhận và settlement confirmation.
- Giao dịch thành công, từ chối, trả lại và đảo.
- Tổng tiền theo đồng tiền và ngày giá trị.
- Số dư tài khoản nostro/vostro hoặc tài khoản thanh toán liên quan.
- File sao kê và thông điệp realtime.

Không cộng cùng một giao dịch từ hai nguồn dữ liệu nếu chúng là hai thông báo về cùng settlement.

### 14.3. Đối soát khoản giữ và số dư khả dụng

Với từng tài khoản, đối chiếu:

- Ledger balance.
- Hold/reservation còn hiệu lực.
- Phong tỏa pháp lý và ký quỹ.
- Giao dịch đã post nhưng hold chưa giải phóng.
- Hold đã hết hiệu lực nhưng chưa giải phóng.
- Available balance theo công thức sản phẩm.

### 14.4. Đối soát suspense và khoản chưa rõ

Đối chiếu:

- Số dư đầu kỳ suspense theo đồng tiền.
- Khoản settled-unmatched mới.
- Khoản đã ghi Có đúng người thụ hưởng.
- Khoản đã hoàn trả thành công.
- Reversal và điều chỉnh.
- Danh sách open items theo tuổi tồn, người phụ trách và SLA.

Phương trình kiểm soát tham khảo:

\[
ClosingSuspense = OpeningSuspense + NewSettledUnmatched - CreditedToBeneficiary - Returned - ValidReversals
\]

### 14.5. Break và điều kiện đóng

Mỗi break phải có:

- Mã break và mã giao dịch/settlement liên quan.
- Số tiền, đồng tiền, ngày giá trị và tài khoản.
- Chênh lệch giữa hai nguồn dữ liệu.
- Nguyên nhân đã biết hoặc thông tin còn thiếu.
- Mức độ trọng yếu/rủi ro.
- Người phụ trách, cấp phê duyệt và hạn xử lý.
- Hành động tiếp theo và bằng chứng đóng break.

Một ngày có thể được khóa với open items được kiểm soát nếu chính sách cho phép, nhưng không được tuyên bố đối soát hoàn tất khi vẫn còn chênh lệch chưa giải thích. Phải phân biệt trạng thái “closed with open items” với “fully reconciled”.

## 15. Báo cáo và bàn giao khoản tồn sang ngày sau

### 15.1. Báo cáo cuối ngày

Báo cáo tối thiểu cần có:

- Số dư đầu/cuối ngày theo tài khoản và đồng tiền.
- Tổng Nợ/Có đã post.
- Tổng hold và phong tỏa.
- Số dư khả dụng.
- Tổng clearing và suspense.
- Số lượng/giá trị lệnh pending, unknown, return pending và late posting.
- Tổng break chưa xử lý theo tuổi tồn và mức độ trọng yếu.
- Các giao dịch vượt SLA hoặc cần cấp quản lý xử lý.

### 15.2. Hồ sơ bàn giao

Mỗi khoản tồn cần giữ:

- Transaction ID/request ID và settlement reference.
- Khách hàng/tài khoản liên quan.
- Số tiền, đồng tiền, ngày khởi tạo, ngày giá trị và ngày posting dự kiến.
- Trạng thái hiện tại và lịch sử chuyển trạng thái.
- Hold ID, số tiền đang giữ và điều kiện giải phóng.
- Bằng chứng đã có, phản hồi từ ngân hàng/đối tác.
- Nguyên nhân chưa hoàn tất và bước tiếp theo.
- Người phụ trách, đơn vị, SLA và người nhận bàn giao.

### 15.3. Tiếp tục xử lý ngày sau

Đầu ngày mới, đối chiếu open items với sao kê và phản hồi mới. Không khởi tạo lại giao dịch chỉ vì đã chuyển ngày. Nếu nhận kết quả mới:

- Cập nhật trạng thái gốc.
- Giữ liên kết ngày giá trị và ngày posting.
- Ghi bút toán hoặc giải phóng hold theo kết quả.
- Đóng break khi có đủ bằng chứng.
- Nếu cần điều chỉnh kỳ đã khóa, xin phê duyệt theo chính sách và lưu dấu vết.

## 16. Tiêu chí nghiệm thu nghiệp vụ

Các số liệu trong tình huống là giả định. Giờ cắt, ngày giá trị, cách ghi nhận late posting và điều kiện cho phép khóa sổ còn open items phải theo chính sách thực tế.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BD-01 | Opening ledger 1.000m, posted credits300m, posted debits250m | Closing ledger trước pending là1.050m. |
| BD-02 | Có hold cũ30m | Available trước lệnh mới là1.020m. |
| BD-03 | PAY-701120m, PAY-702120m, PAY-70340m đều được hold | Tổng hold mới280m; tổng hold gồm hold cũ là310m. |
| BD-04 | Ba lệnh pending, chưa post | Ledger vẫn1.050m; available740m. |
| BD-05 | PAY-701 và PAY-702 cùng nguồn, cùng số tiền nhưng có hai chỉ thị riêng | Xử lý là hai lệnh độc lập; giữ riêng240m. |
| BD-06 | Thông điệp PAY-702 gửi lại cùng mã gốc | Không tạo hold hoặc posting lần hai. |
| BD-07 | Có ACK tiếp nhận nhưng chưa settlement | Không kết luận giao dịch đã quyết toán. |
| BD-08 | Lệnh bị từ chối trước settlement | Không ghi Nợ cuối cùng; giải phóng hold đúng một lần. |
| BD-09 | Lệnh được settlement và post sau khóa sổ | Ghi late posting theo chính sách, giữ value date gốc nếu hợp lệ. |
| BD-10 | PAY-701 settled value date30/06, posting01/07 | Ghi nhận value date30/06 và posting date01/07; có báo cáo late posting. |
| BD-11 | PAY-702 bị từ chối | Giải phóng hold120m; không phát sinh debit. |
| BD-12 | PAY-703 settled ngày01/07 với số tiền40m | Ghi Nợ40m ngày nghiệp vụ01/07 theo ngày giá trị. |
| BD-13 | Sau PAY-701120m và PAY-70340m đã post | Ledger còn890m. |
| BD-14 | Chỉ còn hold cũ30m | Available cuối là860m. |
| BD-15 | Tiền vào đã settled nhưng chưa xác định người nhận | Ghi nhận suspense liability; không ghi Có tài khoản đoán theo tên. |
| BD-16 | Tài khoản người nhận hợp lệ, chỉ thiếu invoice ID | Ghi Có tiền gửi khách hàng; theo dõi unapplied cash ở sổ công nợ. |
| BD-17 | Tiền vào mới ở clearing pending | Chưa ghi nhận như tiền đã nhận cuối cùng. |
| BD-18 | Return được tạo nhưng chưa có kết quả | Giữ return pending; không giảm suspense như đã hoàn trả. |
| BD-19 | Return thành công một phần | Giảm suspense theo phần tiền thực trả; phần còn lại tiếp tục chờ. |
| BD-20 | Hold chuyển sang posted | Giải phóng hold tương ứng; không trừ số dư khả dụng hai lần. |
| BD-21 | Hold hết hạn hoặc lệnh bị hủy hợp lệ | Giải phóng đúng hold liên kết; lưu lý do và thời điểm. |
| BD-22 | Giao dịch gần giờ cắt | Dùng acceptance/cut-off và quy tắc kênh để xác định ngày nghiệp vụ. |
| BD-23 | Ngày nghỉ của một đồng tiền/kênh | Áp dụng lịch đúng kênh; không dùng lịch chung cho mọi giao dịch. |
| BD-24 | File sao kê và realtime message cùng mô tả một settlement | Chỉ ghi nhận một dòng tiền; giữ hai nguồn làm bằng chứng đối chiếu. |
| BD-25 | Hai giao dịch độc lập cùng tài khoản và số tiền | Ghi nhận hai giao dịch nếu có hai chỉ thị/settlement riêng. |
| BD-26 | Suspense GL và sổ chi tiết lệch | Tạo break theo transaction ID, số tiền, đồng tiền và người xử lý. |
| BD-27 | Số dư khả dụng không bằng ledger trừ các hold/block hợp lệ | Xác định hold thiếu/trùng hoặc giao dịch chuyển trạng thái chưa hoàn tất. |
| BD-28 | Hàng nghìn lệnh cùng đến cuối ngày | P95/P99 và backlog được theo dõi; không duplicate hold/posting. |
| BD-29 | Open item quá SLA | Có escalation, owner, hạn xử lý mới và bằng chứng tra soát. |
| BD-30 | Khóa sổ còn giao dịch unknown hoặc break chưa giải quyết | Báo cáo rõ “closed with open items”; không tuyên bố fully reconciled. |

## 17. Checklist khóa sổ khi còn khoản chờ

- [ ] Đã xác định ngày nghiệp vụ, múi giờ và cut-off theo từng kênh/đồng tiền.
- [ ] Đã phân biệt initiation, acceptance, settlement, value date và posting date.
- [ ] Đã chốt số dư đầu ngày, tổng phát sinh đã post và số dư cuối ngày.
- [ ] Đã chụp danh sách hold/reservation và kiểm tra từng mã giao dịch.
- [ ] Đã tách clearing pending, suspense liability và unapplied cash.
- [ ] Đã xác định giao dịch settled, posted, rejected, returned, reversed và unknown.
- [ ] ACK tiếp nhận không bị coi nhầm là settlement.
- [ ] Retry cùng mã lệnh không tạo hold/bút toán lần hai.
- [ ] Hai lệnh độc lập cùng tài khoản/số tiền được theo dõi riêng.
- [ ] Hold chuyển sang posted hoặc rejected được giải phóng đúng một lần.
- [ ] Số dư khả dụng và hạn mức được tính từ trạng thái mới nhất.
- [ ] GL, subledger, clearing, suspense và sao kê được đối chiếu.
- [ ] Mọi break có mã, số tiền, đồng tiền, ngày giá trị và người phụ trách.
- [ ] Open items có tuổi tồn, SLA, hành động tiếp theo và cấp escalation.
- [ ] Late posting/late reversal giữ được ngày giá trị và ngày ghi sổ riêng.
- [ ] Việc khóa sổ còn open items có phê duyệt theo chính sách.
- [ ] Báo cáo phân biệt ngày đã khóa với trạng thái fully reconciled.

Khóa sổ đúng là chốt chính xác những gì đã được ghi sổ và công khai phần còn chờ với trạng thái, số tiền, ngày giá trị và trách nhiệm xử lý rõ ràng. Clearing, suspense, unapplied cash và hold là các khái niệm khác nhau; mỗi loại có tác động riêng đến sổ cái, số dư khả dụng và hạn mức. Khi kết quả đến muộn, phải cập nhật theo giao dịch gốc và giữ riêng ngày giá trị với ngày posting. Retry cùng chỉ thị không tạo thêm giao dịch; hai lệnh độc lập từ cùng tài khoản phải được ghi nhận riêng nếu có hai chỉ thị và nghĩa vụ thanh toán thực tế.
