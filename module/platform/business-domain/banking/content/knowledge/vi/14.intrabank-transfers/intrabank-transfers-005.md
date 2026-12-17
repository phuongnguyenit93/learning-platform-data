# Thu phí chuyển tiền từ bên gửi hoặc bên nhận

Khi khách hàng chuyển tiền giữa hai tài khoản trong cùng ngân hàng, ngân hàng có thể thu phí dịch vụ từ bên gửi, bên nhận hoặc phân bổ phí cho cả hai bên nếu sản phẩm và thỏa thuận cho phép. Quy tắc thu phí phải xác định rõ ai là người chịu phí, tài khoản nào bị ghi Nợ, phí được trừ vào số tiền chuyển hay thu riêng, thời điểm thu và cách xử lý khi giao dịch thất bại hoặc chưa rõ kết quả.

Trong nghiệp vụ chuyển tiền nội bộ, cần tách bốn giá trị: **số tiền chuyển theo lệnh**, **số tiền thực ghi Nợ bên gửi**, **số tiền thực ghi Có bên nhận** và **phí dịch vụ ngân hàng**. Các giá trị này có thể bằng nhau hoặc khác nhau tùy phương án thu phí. Không được hiển thị một số tiền chung khiến khách hàng hiểu nhầm số tiền người nhận sẽ nhận được hoặc số tiền tài khoản nguồn sẽ bị trừ.

Việc lựa chọn bên chịu phí không tự động xác định cách hạch toán. Ví dụ, bên nhận có thể chịu phí bằng cách nhận số tiền ròng sau khi khấu trừ, hoặc nhận đủ số tiền chuyển rồi bị ghi Nợ một khoản phí riêng. Hai cách này có tác động khác nhau lên tài khoản nhận và phải được công bố, chấp thuận theo điều khoản áp dụng.

## 1. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa nghiệp vụ |
|---|---|
| Số tiền chuyển (`P`) | Số tiền được ghi trên lệnh chuyển tiền; cần xác định đây là số tiền gộp hay số tiền người nhận phải thực nhận |
| Bên gửi | Chủ thể khởi tạo lệnh và tài khoản nguồn bị ghi Nợ tiền chuyển |
| Bên nhận | Chủ thể nhận tiền và tài khoản đích được ghi Có theo lệnh, có thể chịu thêm phí theo thỏa thuận |
| Bên chịu phí | Bên có nghĩa vụ trả phí dịch vụ chuyển tiền theo điều khoản/ lựa chọn hợp lệ |
| Tài khoản thu phí | Tài khoản thực tế bị ghi Nợ khoản phí; có thể là tài khoản nguồn hoặc tài khoản đích |
| Phí chuyển tiền (`F`) | Khoản ngân hàng thu cho dịch vụ chuyển tiền, theo biểu phí hoặc điều kiện gói dịch vụ |
| Thuế/khoản thu liên quan (`T`) | Khoản phải thu thêm nếu quy định và biểu phí áp dụng; cần thể hiện riêng khi cần |
| Số tiền ghi Nợ bên gửi | Tổng tiền bị trừ ở tài khoản nguồn, có thể gồm tiền chuyển, phí và khoản thu liên quan |
| Số tiền ghi Có bên nhận | Số tiền thực tế vào tài khoản đích sau khi áp dụng phương án thu phí |

Một lệnh có thể ghi số tiền chuyển 1.000.000 đồng nhưng tài khoản nguồn bị ghi Nợ 1.005.000 đồng nếu bên gửi chịu phí 5.000 đồng. Nếu bên nhận chịu phí bằng cách khấu trừ vào tiền chuyển, tài khoản đích có thể chỉ được ghi Có 995.000 đồng. Nếu bên nhận chịu phí riêng, tài khoản đích có thể được ghi Có 1.000.000 đồng rồi bị ghi Nợ phí 5.000 đồng theo cơ chế đã chấp thuận.

### 1.1. Ba câu hỏi phải được trả lời độc lập

1. **Ai chịu phí?** Bên gửi, bên nhận hay hai bên cùng chịu theo tỷ lệ/số tiền cụ thể?
2. **Thu từ tài khoản nào?** Tài khoản nguồn, tài khoản đích hay một tài khoản khác đã được chỉ định hợp lệ?
3. **Khấu trừ theo cách nào?** Cộng phí vào số tiền ghi Nợ, trừ phí khỏi số tiền ghi Có, hay tạo một giao dịch thu phí riêng?

Không suy ra câu trả lời thứ hai và thứ ba chỉ từ lựa chọn “bên gửi trả phí” hoặc “bên nhận trả phí”. Hồ sơ sản phẩm phải định nghĩa đầy đủ cả ba.

## 2. Các phương án phân bổ phí

### 2.1. Bên gửi chịu toàn bộ phí

Bên gửi trả phí dịch vụ chuyển tiền. Cách phổ biến là ghi Nợ tài khoản nguồn bằng số tiền chuyển cộng phí và khoản thu liên quan (nếu có), trong khi tài khoản nhận được ghi Có đủ số tiền chuyển.

Ví dụ, khách hàng chuyển 1.000.000 đồng, phí 5.000 đồng, chưa tính thuế:

| Thành phần | Số tiền |
|---|---:|
| Ghi Nợ tài khoản bên gửi | 1.005.000 đồng |
| Ghi Có tài khoản bên nhận | 1.000.000 đồng |
| Phí ngân hàng thu | 5.000 đồng |

Nếu biểu phí quy định phí được thu riêng, hệ thống có thể tạo một dòng ghi Nợ phí riêng trên tài khoản nguồn. Dù hiển thị thành một hay hai dòng, tổng số tiền bên gửi phải trả vẫn phải được thông báo trước khi xác nhận và tổng bút toán phải cân bằng.

### 2.2. Bên nhận chịu phí bằng cách khấu trừ vào tiền chuyển

Bên nhận chịu phí và ngân hàng khấu trừ phí trực tiếp từ số tiền được chuyển. Khi đó, số tiền ghi trên lệnh có thể là số tiền gộp; người nhận thực nhận ít hơn phí.

Ví dụ, lệnh chuyển 1.000.000 đồng, phí 5.000 đồng do bên nhận chịu:

| Thành phần | Số tiền |
|---|---:|
| Ghi Nợ tài khoản bên gửi | 1.000.000 đồng |
| Ghi Có tài khoản bên nhận | 995.000 đồng |
| Phí ngân hàng thu từ số tiền chuyển | 5.000 đồng |

Phương án này chỉ phù hợp khi điều khoản và giao diện lệnh xác định rõ 1.000.000 đồng là số tiền gộp trước phí. Nếu khách hàng nhập 1.000.000 đồng với ý nghĩa người nhận phải thực nhận đủ 1.000.000 đồng, hệ thống không được tự trừ 5.000 đồng khiến người nhận nhận thiếu. Khi số tiền nhập là số tiền ròng người nhận phải nhận, ngân hàng phải tính tổng số tiền cần chuyển/thu theo quy tắc đã công bố hoặc yêu cầu khách hàng xác nhận lại.

### 2.3. Bên nhận chịu phí bằng cách thu riêng trên tài khoản đích

Người nhận được ghi Có đủ số tiền chuyển, sau đó tài khoản của người nhận bị ghi Nợ khoản phí riêng. Cách này chỉ được áp dụng khi ngân hàng có căn cứ hợp đồng/điều khoản và sự chấp thuận phù hợp để thu phí từ tài khoản nhận.

Ví dụ, bên nhận nhận 1.000.000 đồng và chịu phí 5.000 đồng:

| Thành phần | Số tiền |
|---|---:|
| Ghi Có tài khoản bên nhận từ lệnh chuyển | 1.000.000 đồng |
| Ghi Nợ tài khoản bên nhận phí riêng | 5.000 đồng |
| Tăng ròng số dư bên nhận | 995.000 đồng |

Tài khoản bên nhận phải được kiểm tra điều kiện thu phí. Nếu phí được thu ngay sau khi ghi Có nhưng số dư khả dụng bị hạn chế, ngân hàng phải áp dụng đúng chính sách: chờ thu, thu khi đủ tiền, ghi nhận phải thu nếu được phép hoặc không thực hiện phương án thu riêng. Không tự tạo số dư âm hoặc ghi Nợ vượt quyền.

### 2.4. Hai bên cùng chịu phí

Ngân hàng có thể phân bổ phí cho cả bên gửi và bên nhận nếu biểu phí/sản phẩm cho phép và cách phân bổ được xác định trước. Có thể chia theo tỷ lệ, số tiền cố định hoặc quy tắc riêng.

Ví dụ, phí tổng 6.000 đồng, bên gửi chịu 4.000 đồng và bên nhận chịu 2.000 đồng. Nếu bên nhận chịu bằng cách khấu trừ vào tiền chuyển, bên gửi bị ghi Nợ 1.004.000 đồng, bên nhận được ghi Có 998.000 đồng và ngân hàng thu tổng phí 6.000 đồng. Nếu bên nhận chịu bằng cách thu riêng, bên nhận có thể được ghi Có đủ 1.000.000 đồng rồi bị ghi Nợ 2.000 đồng.

Tổng phần phí phân bổ phải bằng tổng phí phải thu. Không được làm tròn từng phần khiến tổng thu cao hơn biểu phí; quy tắc làm tròn và xử lý phần lẻ phải được quy định.

### 2.5. Miễn phí hoặc giảm phí

Gói tài khoản, chương trình ưu đãi hoặc phân khúc khách hàng có thể miễn/giảm phí chuyển tiền. Hệ thống phải xác định điều kiện áp dụng theo khách hàng, tài khoản, kênh, loại giao dịch, thời gian và số lượt còn lại.

Miễn phí không làm thay đổi số tiền chuyển hoặc loại bỏ giao dịch khỏi sổ phụ. Giao dịch vẫn phải được ghi nhận đầy đủ; chỉ khoản phí được miễn hoặc giảm. Nếu một giao dịch được miễn phí nhưng sau đó điều kiện ưu đãi bị xác định sai, mọi khoản thu bổ sung phải có căn cứ, thông báo và phê duyệt theo chính sách, không tự ý ghi Nợ hồi tố.

## 3. Biểu phí và quy tắc xác định phí

Phí có thể là số tiền cố định, tỷ lệ phần trăm, phí theo bậc giá trị, phí theo kênh hoặc kết hợp nhiều thành phần. Hệ thống phải dùng đúng phiên bản biểu phí tại thời điểm được quy định trong sản phẩm.

| Yếu tố | Quy tắc cần xác định |
|---|---|
| Loại chuyển tiền | Chuyển nội bộ giữa tài khoản cùng ngân hàng, cùng chủ thể hay khác chủ thể; loại tài khoản nguồn/đích |
| Kênh giao dịch | Quầy, ngân hàng số, ATM/kênh tự phục vụ hoặc kênh doanh nghiệp |
| Phân khúc khách hàng | Cá nhân, doanh nghiệp, khách hàng ưu tiên, nhóm được ưu đãi |
| Gói dịch vụ | Số lượt miễn phí, điều kiện số dư/doanh số, phạm vi tài khoản được hưởng |
| Giá trị giao dịch | Mức phí cố định, tỷ lệ, ngưỡng tối thiểu/tối đa hoặc bậc phí |
| Đồng tiền | Đồng tiền tính phí, tỷ giá quy đổi nếu phí khác đồng tiền chuyển |
| Bên chịu phí | Bên gửi, bên nhận hoặc phân bổ giữa hai bên |
| Phương thức thu | Thu riêng, cộng vào số tiền ghi Nợ, khấu trừ từ số tiền ghi Có |
| Thuế/khoản liên quan | Mức thu, cơ sở tính, quy tắc làm tròn và tài khoản kế toán đối ứng |
| Hiệu lực | Ngày giờ bắt đầu/kết thúc, phiên bản biểu phí và điều kiện chuyển tiếp |

### 3.1. Phí cố định và phí theo tỷ lệ

Ví dụ phí cố định 5.000 đồng cho mỗi lệnh hợp lệ; hoặc phí 0,05% số tiền chuyển, tối thiểu 2.000 đồng và tối đa 20.000 đồng. Với công thức tỷ lệ, cần xác định cơ sở tính là số tiền gộp trên lệnh hay số tiền ròng người nhận thực nhận.

Nếu phí theo tỷ lệ và có mức tối thiểu/tối đa, công thức minh họa:

\[
F = \min(F_{max},\;\max(F_{min},\;P \times r))
\]

Trong đó (P) là cơ sở tính phí được biểu phí xác định và (r) là tỷ lệ phí. Nếu có ưu đãi, cần xác định áp dụng trước hay sau khi tính mức tối thiểu/tối đa.

### 3.2. Phiên bản biểu phí và thời điểm áp dụng

Hồ sơ giao dịch cần lưu mã biểu phí/phiên bản, thời điểm tính phí và kết quả tính. Nếu biểu phí thay đổi trong ngày, ngân hàng phải xác định mốc hiệu lực theo điều khoản: lúc khách hàng gửi lệnh, lúc lệnh được chấp nhận hay lúc giao dịch ghi sổ. Không được tính lại bằng biểu phí mới cho giao dịch đã được chấp nhận theo biểu phí cũ nếu quy tắc không cho phép.

Nếu khách hàng thay đổi kênh hoặc sửa lệnh làm thay đổi điều kiện tính phí trước khi giao dịch được chấp nhận, phải tính lại và hiển thị số phí mới để khách hàng xác nhận. Sau khi lệnh đã được thực hiện, không sửa phí chỉ bằng cách ghi đè dữ liệu tính phí ban đầu.

### 3.3. Thuế và làm tròn

Nếu phí thuộc diện chịu thuế hoặc có khoản thu liên quan, hệ thống phải phân biệt phí trước thuế, thuế và tổng tiền thu. Ví dụ trong bài toán bút toán dưới đây giả định phí chưa gồm thuế để đơn giản. Khi áp dụng thực tế, tài khoản Có thu nhập phí và tài khoản Có thuế phải trả cần được tách theo sơ đồ kế toán và quy định hiện hành.

Với phí tỷ lệ, phải xác định đơn vị làm tròn, số chữ số thập phân, cách làm tròn từng thành phần và tổng phí. Cùng một giao dịch được tính lại do retry phải cho ra cùng kết quả nếu đầu vào và phiên bản biểu phí không đổi.

## 4. Chấp thuận của bên chịu phí

Ngân hàng phải có căn cứ để thu phí từ đúng bên. Bên gửi xác nhận lệnh chuyển và thông tin phí hiển thị; nếu bên nhận chịu phí, điều khoản tài khoản/sản phẩm hoặc thỏa thuận liên quan phải cho phép ngân hàng thu phí theo cách đã công bố.

Trước khi khách hàng xác nhận lệnh, màn hình hoặc chứng từ phải thể hiện:

- Số tiền chuyển theo lệnh và số tiền người nhận dự kiến thực nhận.
- Bên chịu phí và số phí từng bên phải trả.
- Tài khoản bị ghi Nợ phí và cách thu phí.
- Tổng số tiền dự kiến bị ghi Nợ từ tài khoản nguồn.
- Điều kiện miễn/giảm phí và thuế/khoản liên quan nếu có.
- Cách xử lý phí khi lệnh bị từ chối, hủy, hoàn trả hoặc chưa rõ kết quả.

Nếu bên gửi chọn “bên nhận trả phí”, ngân hàng cần bảo đảm lựa chọn này nằm trong phạm vi điều khoản cho phép. Không được coi lựa chọn của bên gửi là sự chấp thuận của bên nhận nếu ngân hàng không có thỏa thuận trước với bên nhận cho phép khấu trừ. Nếu không đủ căn cứ, phải áp dụng phương án bên gửi chịu phí hoặc yêu cầu lựa chọn khác theo sản phẩm.

### 4.1. Tài khoản nhận không đủ tiền để thu phí riêng

Trong phương án thu phí riêng từ tài khoản nhận, ngân hàng cần xác định cách xử lý khi tài khoản nhận không đủ số dư khả dụng:

- Ghi Có đủ số tiền chuyển và để phí chờ thu nếu điều khoản cho phép.
- Thu phí khi tài khoản có đủ số dư theo cơ chế đã công bố.
- Không thực hiện phương án thu riêng nếu sản phẩm yêu cầu thu phí đồng thời và không đủ tiền.
- Dùng phương án khấu trừ từ tiền chuyển chỉ khi khách hàng đã chấp thuận rõ cách tính số tiền ròng.

Không tự chuyển nghĩa vụ phí từ bên nhận sang bên gửi sau khi giao dịch đã được chấp nhận nếu bên gửi chưa chấp thuận tổng tiền ghi Nợ mới. Cũng không tự tạo khoản phải thu hoặc số dư âm nếu sản phẩm và quy định không cho phép.

### 4.2. Tài khoản doanh nghiệp và quyền phê duyệt

Đối với tài khoản doanh nghiệp, người lập lệnh có thể chọn bên chịu phí nhưng không nhất thiết có quyền chấp thuận mọi khoản thu hoặc thay đổi thỏa thuận phí. Ngân hàng phải áp dụng ma trận quyền: người lập, người duyệt, hạn mức giao dịch và điều kiện đồng ký.

Nếu phê duyệt của doanh nghiệp áp dụng cho tổng số tiền bị ghi Nợ, cần tính cả phí bên gửi chịu. Nếu hạn mức chỉ tính số tiền chuyển, hệ thống vẫn phải kiểm tra đủ số dư cho tổng tiền chuyển và phí. Cách xác định hạn mức phải được quy định rõ; không tự thay đổi cơ sở hạn mức giữa các kênh.

## 5. Tác động lên số dư và bút toán

Với chuyển tiền nội bộ, tài khoản nguồn và tài khoản đích cùng nằm trong ngân hàng. Phần tiền chuyển là giảm nghĩa vụ tiền gửi đối với bên gửi và tăng nghĩa vụ tiền gửi đối với bên nhận. Phí dịch vụ là khoản thu riêng của ngân hàng, được ghi nhận vào tài khoản thu nhập phí và các tài khoản thuế/phải trả liên quan nếu có.

Các ví dụ dưới đây giả định giao dịch thành công, phí chưa gồm thuế, không có hạn chế khác và bút toán được ghi sổ cùng thời điểm. Sơ đồ tài khoản cụ thể có thể khác giữa các ngân hàng.

### 5.1. Bên gửi chịu phí

Lệnh chuyển 1.000.000 đồng, phí 5.000 đồng do bên gửi trả. Bút toán tổng hợp minh họa:

| Tài khoản | Nợ (VND) | Có (VND) | Ý nghĩa |
|---|---:|---:|---|
| Tiền gửi khách hàng bên gửi | 1.005.000 |  | Giảm tiền gửi gồm tiền chuyển và phí |
| Tiền gửi khách hàng bên nhận |  | 1.000.000 | Tăng tiền gửi của người nhận |
| Thu nhập phí dịch vụ |  | 5.000 | Ghi nhận phí ngân hàng thu |
| **Tổng** | **1.005.000** | **1.005.000** | **Tổng Nợ bằng tổng Có** |

Số dư bên gửi giảm 1.005.000 đồng; số dư bên nhận tăng 1.000.000 đồng. Phí không được cộng vào số tiền ghi Có bên nhận.

### 5.2. Bên nhận chịu phí bằng cách khấu trừ vào tiền chuyển

Lệnh có số tiền gộp 1.000.000 đồng; phí 5.000 đồng được khấu trừ trước khi ghi Có bên nhận:

| Tài khoản | Nợ (VND) | Có (VND) | Ý nghĩa |
|---|---:|---:|---|
| Tiền gửi khách hàng bên gửi | 1.000.000 |  | Ghi Nợ đúng số tiền gộp của lệnh |
| Tiền gửi khách hàng bên nhận |  | 995.000 | Ghi Có số tiền ròng người nhận thực nhận |
| Thu nhập phí dịch vụ |  | 5.000 | Ghi nhận phí do bên nhận chịu |
| **Tổng** | **1.000.000** | **1.000.000** | **Tổng Nợ bằng tổng Có** |

Số dư bên gửi giảm 1.000.000 đồng; số dư bên nhận tăng ròng 995.000 đồng. Lệnh và biên nhận phải thể hiện số tiền gộp 1.000.000 đồng, phí 5.000 đồng và số tiền thực nhận 995.000 đồng. Nếu khách hàng yêu cầu người nhận thực nhận 1.000.000 đồng, ví dụ này không phù hợp nếu không tính lại số tiền gộp.

### 5.3. Bên nhận chịu phí thu riêng

Lệnh chuyển 1.000.000 đồng; ngân hàng ghi Có đủ 1.000.000 đồng cho bên nhận rồi thu phí riêng 5.000 đồng từ tài khoản đích:

| Tài khoản | Nợ (VND) | Có (VND) | Ý nghĩa |
|---|---:|---:|---|
| Tiền gửi khách hàng bên gửi | 1.000.000 |  | Giảm tiền gửi bên gửi |
| Tiền gửi khách hàng bên nhận | 5.000 |  | Thu phí riêng từ bên nhận |
| Tiền gửi khách hàng bên nhận |  | 1.000.000 | Ghi Có toàn bộ tiền chuyển |
| Thu nhập phí dịch vụ |  | 5.000 | Ghi nhận phí ngân hàng thu |
| **Tổng** | **1.005.000** | **1.005.000** | **Tổng Nợ bằng tổng Có** |

Sau hai bút toán, số dư bên nhận tăng ròng 995.000 đồng. Tuy nhiên, lịch sử phải thể hiện rõ một khoản ghi Có tiền chuyển 1.000.000 đồng và một khoản ghi Nợ phí 5.000 đồng, thay vì chỉ hiển thị một khoản nhận ròng không giải thích được.

### 5.4. Hai bên cùng chịu phí

Giả sử tổng phí 6.000 đồng, bên gửi chịu 4.000 đồng và bên nhận chịu 2.000 đồng bằng cách khấu trừ vào tiền chuyển. Lệnh chuyển gộp 1.000.000 đồng:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng bên gửi | 1.004.000 |  |
| Tiền gửi khách hàng bên nhận |  | 998.000 |
| Thu nhập phí dịch vụ |  | 6.000 |
| **Tổng** | **1.004.000** | **1.004.000** |

Nếu bên nhận chịu phần 2.000 đồng bằng cách thu riêng, bên nhận được ghi Có đủ 1.000.000 đồng và bị ghi Nợ phí 2.000 đồng. Cách thu phải nhất quán với chỉ thị và điều khoản.

### 5.5. Phí và thuế

Nếu phí 5.000 đồng có thuế 500 đồng, tổng nghĩa vụ phí bên chịu phí là 5.500 đồng. Bút toán Có có thể tách 5.000 đồng vào thu nhập phí và 500 đồng vào tài khoản thuế phải trả theo quy định. Không ghi toàn bộ 5.500 đồng vào thu nhập phí nếu sơ đồ kế toán yêu cầu tách thuế.

### 5.6. Số dư khả dụng và hạn mức

Khi bên gửi chịu phí, hệ thống phải kiểm tra số dư khả dụng đủ cho tiền chuyển, phí và khoản thu liên quan. Ví dụ lệnh chuyển 1.000.000 đồng, phí 5.000 đồng; số dư khả dụng chỉ có 1.002.000 đồng thì không đủ để chấp nhận nếu không có hạn mức/thấu chi hợp lệ, dù tiền chuyển riêng lẻ nhỏ hơn số dư.

Nếu bên nhận chịu phí bằng cách khấu trừ vào số tiền chuyển, tài khoản nguồn có thể chỉ cần đủ 1.000.000 đồng; tài khoản nhận nhận ròng 995.000 đồng. Nếu thu riêng từ tài khoản đích, ngân hàng phải kiểm tra khả năng thu phí của tài khoản nhận theo thời điểm và điều khoản. Không tự động coi phí là một phần của hạn mức chuyển nếu quy định hạn mức chỉ tính tiền gốc; tuy nhiên, tổng tiền ghi Nợ vẫn phải đủ số dư khả dụng.

## 6. Trạng thái giao dịch và thời điểm thu phí

Phí có thể được tính khi tiếp nhận lệnh, giữ chỗ khi chấp nhận, ghi Nợ khi giao dịch được thực hiện hoặc thu riêng sau khi giao dịch thành công. Quy tắc phải xác định mốc nào tạo nghĩa vụ phí và mốc nào được coi là thu phí thực tế.

| Trạng thái lệnh | Xử lý phí |
|---|---|
| `CREATED` | Có thể ước tính phí để hiển thị; chưa ghi nhận đã thu |
| `PENDING_AUTH` / `PENDING_APPROVAL` | Chỉ giữ phí nếu điều khoản cho phép; nếu bị từ chối/hết hạn phải giải phóng phần giữ |
| `ACCEPTED` | Chốt phiên bản biểu phí và phương án chịu phí; có thể giữ tiền chuyển/phí theo quy tắc |
| `PROCESSING` / `UNKNOWN` | Tiếp tục tra cứu; không thu lần hai do timeout và không kết luận miễn phí/thất bại khi chưa rõ |
| `POSTED` / `COMPLETED` | Ghi nhận phí theo phương án đã chấp thuận; xác định bên chịu phí và tài khoản bị ghi Nợ |
| `REJECTED` trước khi thực hiện | Giải phóng khoản giữ; chỉ thu phí từ chối nếu biểu phí và điều khoản nêu rõ |
| `CANCELLED` | Xử lý phí theo thời điểm hủy và quy tắc đã công bố; không mặc nhiên giữ phí chuyển thành công |
| `RETURNED` / `REVERSED` | Xử lý phí theo chính sách hoàn phí/đảo phí; tạo giao dịch riêng có tham chiếu đến phí và giao dịch gốc |

### 6.1. Giữ phí và thu phí là hai trạng thái khác nhau

Nếu ngân hàng giữ 1.005.000 đồng trên tài khoản bên gửi cho lệnh 1.000.000 đồng cộng phí 5.000 đồng, số dư khả dụng giảm 1.005.000 đồng nhưng số dư sổ cái chưa đổi nếu chưa ghi Nợ. Khi lệnh thành công, khoản giữ chuyển thành ghi Nợ và được tất toán. Nếu lệnh bị từ chối cuối cùng, cả phần giữ tiền chuyển và phần giữ phí được giải phóng, trừ khoản phí từ chối riêng nếu có căn cứ.

Nếu đã ghi Nợ tiền chuyển nhưng phí được thu riêng sau, hồ sơ phải thể hiện trạng thái phí chưa thu. Không ghi nhận phí đã thu chỉ vì phí đã được tính hoặc đã được giữ.

### 6.2. Giao dịch chưa rõ kết quả

Khi chuyển tiền nội bộ bị timeout, ngân hàng phải tra cứu theo mã lệnh. Nếu giao dịch đã ghi Nợ/Có, phí phải được xử lý theo phương án ban đầu; retry cùng mã không tạo thêm khoản phí. Nếu chưa rõ kết quả, không tự giải phóng phí hoặc thu lại bằng mã mới chỉ vì chưa nhận được phản hồi.

Nếu bên nhận chịu phí bằng cách trừ vào tiền chuyển, việc ghi Có ròng chỉ được thực hiện khi giao dịch đạt trạng thái ghi sổ theo quy tắc. Nếu giao dịch đang `UNKNOWN`, ngân hàng phải tránh vừa ghi Có đủ tiền, vừa giữ phí ở nơi khác mà không có trạng thái giải thích rõ.

## 7. Xử lý lỗi, hủy, hoàn trả và hoàn phí

Phí chuyển tiền và tiền chuyển là hai thành phần khác nhau. Khi giao dịch bị từ chối, hủy hoặc hoàn trả, ngân hàng phải xác định nghĩa vụ phí theo biểu phí, thời điểm phát sinh và nguyên nhân. Không phải mọi giao dịch hoàn trả đều tự động hoàn toàn bộ phí, nhưng mọi khoản phí giữ lại phải có căn cứ đã công bố.

| Tình huống | Tiền chuyển | Phí |
|---|---|---|
| Lệnh bị từ chối trước khi ghi sổ | Không ghi Có bên nhận; giải phóng tiền giữ hoặc không ghi Nợ | Không thu phí chuyển thành công; phí từ chối chỉ thu nếu được quy định rõ |
| Lệnh bị hủy trước khi gửi/được chấp nhận | Không thực hiện chuyển | Giải phóng phí đã giữ; nếu có phí hủy riêng phải có điều khoản |
| Lệnh đã ghi sổ nhưng người nhận yêu cầu trả lại | Xử lý một giao dịch hoàn trả riêng | Phí gốc xử lý theo điều khoản; phí hoàn trả nếu có phải được công bố và tính riêng |
| Lệnh bị đảo do lỗi ngân hàng | Đảo/hoàn trả tiền theo kết quả xác minh | Hoàn phí nếu chính sách/quy định yêu cầu hoặc ngân hàng xác định thu phí không đúng |
| Chuyển tiền thành công nhưng khách hàng khiếu nại nội dung | Tra soát giao dịch gốc; không tự đảo tiền | Phí được xử lý theo kết quả và điều khoản; không tự động hoàn chỉ vì có khiếu nại |
| Bên nhận không đủ tiền để thu phí riêng | Ghi Có tiền chuyển theo phương án được phép hoặc xử lý chờ | Thu phí theo cơ chế đã chấp thuận; không tự chuyển sang bên gửi |

### 7.1. Hoàn phí

Nếu ngân hàng thu sai, thu trùng do lỗi hệ thống hoặc áp dụng sai ưu đãi, phải lập giao dịch hoàn phí tham chiếu khoản thu gốc. Ví dụ phí 5.000 đồng bị thu hai lần cho cùng một lệnh do retry; ngân hàng xác minh một lần thu hợp lệ và một lần thu trùng, sau đó hoàn 5.000 đồng bằng giao dịch riêng. Không xóa dòng phí thứ hai khỏi lịch sử.

Nếu khách hàng được miễn phí nhưng hệ thống đã thu, hoàn phí phải liên kết với điều kiện ưu đãi và phiên bản biểu phí. Nếu giao dịch bị trả lại do sai thông tin người thụ hưởng, việc hoàn phí phụ thuộc điều khoản và nguyên nhân; phải thông báo rõ khoản phí nào được hoàn và khoản nào được giữ hợp lệ.

### 7.2. Phí không được thu trùng khi đảo và thực hiện lại

Nếu lệnh gốc bị đảo và khách hàng tạo lệnh mới, đây là giao dịch mới có mã riêng. Phí của lệnh mới được tính theo biểu phí tại thời điểm áp dụng. Phí của lệnh cũ được hoàn/giữ theo kết quả và điều khoản. Không gộp hai giao dịch thành một chỉ vì cùng số tiền và người thụ hưởng; cũng không giữ phí của lệnh cũ và thu thêm phí mới nếu điều khoản không cho phép.

## 8. Retry cùng lệnh và hai lệnh chuyển tiền độc lập

Hệ thống phải phân biệt lần gửi lại cùng một lệnh do timeout với hai lệnh riêng do khách hàng chủ động xác nhận. Quy tắc này áp dụng cả với tiền chuyển và phí.

| Tiêu chí | Retry cùng lệnh | Hai lệnh độc lập |
|---|---|---|
| Mã lệnh/khóa idempotency | Cùng mã lệnh và khóa ban đầu | Mỗi lệnh có mã/khóa riêng |
| Nội dung | Phải khớp với dữ liệu đã lưu cho khóa đó | Có thể giống hệt nhau nhưng là hai ý định riêng |
| Tính phí | Dùng kết quả tính phí đã lưu của lệnh gốc | Tính phí riêng cho từng lệnh theo biểu phí có hiệu lực |
| Thu phí | Một lần cho cùng nghĩa vụ phí | Có thể thu hai lần nếu cả hai giao dịch thành công và biểu phí cho phép |
| Tác động số dư | Không tạo thêm lần ghi Nợ tiền chuyển hoặc phí | Mỗi lệnh tạo tác động riêng theo bên chịu phí |

### 8.1. Ví dụ retry cùng lệnh

Khách hàng gửi lệnh `TRF-1001` chuyển 2.000.000 đồng, bên gửi chịu phí 5.000 đồng. Ngân hàng đã ghi Nợ 2.005.000 đồng và ghi Có 2.000.000 đồng cho bên nhận nhưng phản hồi về ứng dụng bị mất. Ứng dụng gửi lại cùng mã lệnh/khóa idempotency.

Ngân hàng phải trả trạng thái và mã giao dịch cũ. Không ghi Nợ thêm 2.005.000 đồng, không ghi Có thêm 2.000.000 đồng và không thu phí thêm 5.000 đồng. Biên nhận cấp lại phải tham chiếu giao dịch gốc.

Nếu cùng khóa idempotency được gửi lại nhưng thay bên chịu phí, số tiền hoặc tài khoản đích, hệ thống phải phát hiện xung đột nội dung và không sửa lệnh đã xử lý.

### 8.2. Ví dụ hai lệnh riêng biệt cùng trừ một tài khoản

Khách hàng chủ động tạo hai lệnh riêng, mỗi lệnh chuyển 2.000.000 đồng cho cùng người nhận; bên gửi chịu phí 5.000 đồng/lệnh. Hai lệnh có mã khác nhau và đều được xác thực/phê duyệt hợp lệ. Nếu cả hai thành công, tài khoản nguồn bị ghi Nợ tổng cộng 4.010.000 đồng, tài khoản nhận được ghi Có tổng cộng 4.000.000 đồng và ngân hàng thu 10.000 đồng phí.

Không được coi lệnh thứ hai là retry chỉ vì số tiền và người nhận giống nhau. Ngược lại, nếu hai lần gửi là cùng một khóa, chỉ được tính và thu phí một lần cho cùng lệnh.

### 8.3. Khóa phí phải gắn với mã lệnh

Hồ sơ phí cần có mã nghĩa vụ phí liên kết mã lệnh, loại phí, bên chịu phí, tài khoản thu phí, số tiền, phiên bản biểu phí và trạng thái thu. Khi chạy lại xử lý, ngân hàng tra cứu cả giao dịch chuyển và nghĩa vụ phí. Nếu chuyển tiền đã hoàn tất nhưng phí chưa thu do lỗi, tiếp tục xử lý đúng nghĩa vụ phí đã lưu; không tạo nghĩa vụ phí mới.

## 9. Hồ sơ giao dịch và dữ liệu cần lưu

Để giải thích số tiền bị trừ và số tiền người nhận thực nhận, hồ sơ chuyển tiền phải lưu cả thông tin gốc và kết quả phân bổ phí.

| Nhóm dữ liệu | Trường cần lưu |
|---|---|
| Lệnh chuyển | Mã lệnh, khóa idempotency, ngày giờ, kênh, tài khoản nguồn/đích, người thụ hưởng, số tiền và đồng tiền |
| Bên chịu phí | Bên gửi, bên nhận, hai bên hoặc bên khác theo thỏa thuận; căn cứ lựa chọn |
| Phương thức thu | Cộng vào ghi Nợ nguồn, khấu trừ tiền chuyển, ghi Nợ riêng tài khoản nhận hoặc phân bổ |
| Biểu phí | Mã/phiên bản, công thức, mức tối thiểu/tối đa, ưu đãi và thời điểm áp dụng |
| Kết quả tính phí | Phí gộp, thuế, phần bên gửi, phần bên nhận, số tiền thực nhận và tổng ghi Nợ nguồn |
| Chấp thuận | Người xác nhận, kênh, thời điểm, nội dung hiển thị và phiên bản điều khoản |
| Giao dịch | Mã giao dịch, trạng thái, thời điểm ghi Nợ/Có, tham chiếu hệ thống nội bộ |
| Hạch toán | Bút toán Nợ/Có, tài khoản thu nhập phí, thuế phải trả, tài khoản tiền gửi và ngày hạch toán |
| Ngoại lệ | Lý do từ chối/hủy/hoàn trả, trạng thái chưa rõ, mã tra soát và người xử lý |
| Lịch sử | Thay đổi bên chịu phí, hoàn phí, đảo phí, retry và kết quả đối soát |

Không chỉ lưu số phí cuối cùng. Cần lưu cách tính và cơ sở tính để có thể tái hiện khoản phí tại thời điểm khách hàng xác nhận.

## 10. Đối soát tiền chuyển và phí

Đối soát phải bảo đảm tiền chuyển, tiền ghi Có bên nhận và phí được phân bổ đúng theo lệnh. Với giao dịch nội bộ, ngân hàng có thể kiểm tra đồng thời sổ phụ hai tài khoản và tài khoản thu nhập phí.

| Nguồn | Nội dung cần khớp |
|---|---|
| Lệnh chuyển tiền | Số tiền gộp, bên chịu phí, phương thức thu, tài khoản nguồn/đích và xác nhận của khách hàng |
| Kết quả tính phí | Phiên bản biểu phí, công thức, ưu đãi, thuế, phần từng bên chịu và tổng phí |
| Sổ phụ bên gửi | Số tiền ghi Nợ, phí ghi Nợ riêng (nếu có), số dư trước/sau |
| Sổ phụ bên nhận | Số tiền ghi Có, phí khấu trừ/ghi Nợ riêng và số dư trước/sau |
| Sổ cái | Tổng Nợ/Có tiền gửi, thu nhập phí, thuế phải trả và tài khoản liên quan |
| Hồ sơ trạng thái | Lệnh đã hoàn tất, bị từ chối, hủy, trả lại hay chưa rõ kết quả |
| Hồ sơ hoàn phí | Mã phí gốc, lý do hoàn, số tiền hoàn và bút toán đối ứng |

Các sai lệch cần phát hiện:

- Bên gửi bị ghi Nợ tiền chuyển nhưng bên nhận chưa được ghi Có và không có trạng thái chờ hợp lệ.
- Bên nhận nhận đủ tiền nhưng vẫn bị trừ phí theo phương án khấu trừ, dẫn đến thu phí hai lần.
- Bên nhận chịu phí nhưng hệ thống lại ghi Nợ phí từ bên gửi.
- Phí được tính theo biểu phí mới dù lệnh đã được chấp nhận theo phiên bản cũ.
- Số tiền ròng người nhận nhận khác số đã hiển thị trước khi xác nhận.
- Giao dịch retry làm phát sinh hai khoản phí hoặc hai bút toán ghi Nợ.
- Hai lệnh độc lập bị gộp nhầm và chỉ thu một khoản phí.
- Phí đã thu nhưng không có bút toán Có tài khoản thu nhập phí/thuế tương ứng.
- Phí được miễn nhưng vẫn bị ghi Nợ hoặc được hoàn trùng.
- Giao dịch bị từ chối nhưng khoản giữ phí không được giải phóng.

Mỗi ngoại lệ phải có mã lệnh, mã nghĩa vụ phí, số tiền chuyển, số tiền ghi Nợ/Có, bên chịu phí, phiên bản biểu phí, bút toán và người/đơn vị phụ trách. Không dùng bút toán tổng hợp để làm khớp chênh lệch khi chưa xác định được giao dịch nguồn.

## 11. Tải cao, độ trễ và tính đúng số dư

Trong giờ cao điểm, số lượng chuyển tiền nội bộ và yêu cầu tính phí có thể tăng mạnh. Hệ thống phải bảo đảm cùng một lệnh chỉ có một kết quả tài chính, phí được tính nhất quán và số dư hai tài khoản phản ánh đúng phương án thu.

### 11.1. Độ trễ theo mốc nghiệp vụ

Theo dõi riêng:

- Thời gian tiếp nhận và xác thực lệnh.
- Thời gian tra biểu phí và xác định bên chịu phí.
- Thời gian hiển thị tổng tiền ghi Nợ và số tiền thực nhận để khách hàng xác nhận.
- Thời gian kiểm tra số dư, hạn mức và phê duyệt.
- Thời gian giữ tiền, ghi Nợ/Có và ghi nhận phí.
- Thời gian cập nhật sao kê hai bên và trạng thái giao dịch.
- Thời gian đối soát và xử lý phí chưa rõ kết quả.

Mục tiêu p95/p99 và thời hạn tối đa cần được xác định theo kênh và loại giao dịch. Phản hồi “đã tính phí” khác với “đã thu phí”; “đã chấp nhận lệnh” khác với “đã ghi Nợ/Có”. Khách hàng phải thấy rõ trạng thái và số tiền thực tế trước/sau giao dịch theo phạm vi kênh.

### 11.2. Tính đúng của số dư và phí khi xử lý đồng thời

- Kiểm tra số dư khả dụng bên gửi phải tính cả tiền chuyển, phí bên gửi chịu và các khoản thu liên quan.
- Nếu bên nhận chịu phí riêng, phải kiểm tra điều kiện thu từ tài khoản nhận theo thời điểm đã công bố; không tạo số dư âm trái phép.
- Nếu bên nhận chịu phí bằng cách khấu trừ, số tiền ghi Có phải là số ròng đã được khách hàng chấp thuận.
- Lệnh chỉ có một nghĩa vụ phí cho cùng mã lệnh/khóa idempotency.
- Hai lệnh độc lập phải có hai mã riêng, kiểm tra số dư và tính phí riêng; không dùng cùng số dư cũ để chấp nhận vượt khả năng thanh toán.
- Ghi Nợ tiền chuyển, ghi Có tiền nhận và ghi nhận phí phải nhất quán; tổng Nợ/Có phải cân bằng.
- Nếu lệnh chưa rõ kết quả, không thu phí lần hai hoặc giải phóng khoản giữ trước khi tra cứu trạng thái.
- Hoàn phí phải liên kết với phí gốc và chỉ được ghi nhận một lần.

### 11.3. Đối soát cuối ngày

Cuối ngày, ngân hàng cần so khớp số lệnh thành công, số lệnh từ chối/hủy, tổng tiền chuyển, tổng phí theo bên chịu, số phí miễn/giảm, số phí đã thu, số phí chờ thu và số phí đã hoàn. Với giao dịch nội bộ, tổng ghi Nợ bên gửi phải đối chiếu với tổng ghi Có bên nhận cộng phí và các khoản điều chỉnh hợp lệ.

Các lệnh `UNKNOWN` phải được liệt kê riêng với mã lệnh, số tiền, phí dự kiến/đã ghi nhận, bên chịu phí, trạng thái sổ phụ hai bên và mã tham chiếu. Không kết luận phí đã thu chỉ từ bảng tính phí; phải có bằng chứng ghi Nợ và bút toán đối ứng. Không gửi lại lệnh thu phí bằng mã mới chỉ vì chưa nhận được phản hồi.

## 12. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Bên gửi chịu phí 5.000 đồng cho lệnh chuyển 1.000.000 đồng | Bên gửi bị ghi Nợ 1.005.000 đồng; bên nhận được ghi Có 1.000.000 đồng; phí ghi nhận 5.000 đồng |
| AC-02 | Bên nhận chịu phí bằng khấu trừ vào số tiền chuyển gộp 1.000.000 đồng | Bên gửi bị ghi Nợ 1.000.000 đồng; bên nhận được ghi Có ròng 995.000 đồng; phí 5.000 đồng được ghi nhận |
| AC-03 | Bên nhận chịu phí thu riêng sau khi nhận tiền | Bên nhận được ghi Có đủ tiền chuyển và bị ghi Nợ phí riêng theo thỏa thuận; sao kê thể hiện hai dòng rõ ràng |
| AC-04 | Hai bên cùng chịu phí theo tỷ lệ/số tiền đã công bố | Tổng phần phí hai bên bằng tổng phí; số tiền ghi Nợ/Có đúng từng bên và không thu vượt |
| AC-05 | Khách hàng nhập số tiền là số tiền người nhận phải thực nhận | Hệ thống không tự khấu trừ làm người nhận nhận thiếu; phải tính tổng tiền hoặc yêu cầu xác nhận lại theo quy tắc |
| AC-06 | Bên gửi chọn bên nhận trả phí nhưng không có căn cứ cho phép thu từ tài khoản nhận | Không tự động ghi Nợ tài khoản nhận; yêu cầu phương án hợp lệ hoặc áp dụng lựa chọn đã được chấp thuận |
| AC-07 | Tài khoản nguồn không đủ tiền cho số tiền chuyển cộng phí bên gửi chịu | Từ chối/chờ theo quy tắc; không ghi Nợ vượt số dư/hạn mức hợp lệ |
| AC-08 | Tài khoản nhận không đủ tiền để thu phí riêng | Áp dụng đúng cơ chế chờ thu/không thu/điều kiện sản phẩm; không tạo số dư âm trái phép |
| AC-09 | Giao dịch thuộc gói miễn phí | Không thu phí trong phạm vi quyền lợi; giao dịch chuyển tiền vẫn được ghi nhận đầy đủ |
| AC-10 | Khách hàng vượt lượt miễn phí hoặc điều kiện ưu đãi | Tính phí theo đúng phiên bản biểu phí và định mức đã sử dụng |
| AC-11 | Biểu phí thay đổi sau khi lệnh đã được chấp nhận | Lệnh áp dụng phiên bản phí theo mốc hiệu lực đã quy định; không tính lại hồi tố tùy tiện |
| AC-12 | Phí tính theo tỷ lệ có mức tối thiểu/tối đa | Phí được tính đúng cơ sở, ngưỡng, thuế và quy tắc làm tròn; lưu kết quả tính |
| AC-13 | Phí có thuế/khoản thu liên quan | Tách đúng phí và thuế theo sơ đồ kế toán; tổng tiền khách hàng trả được hiển thị rõ |
| AC-14 | Lệnh bị từ chối trước khi ghi sổ | Giải phóng khoản giữ tiền/phí; không thu phí chuyển thành công trừ khi có phí từ chối được công bố |
| AC-15 | Lệnh bị hủy sau khi đã giữ tiền và phí | Chỉ giải phóng/thu phí theo trạng thái hủy và điều khoản; không giữ phí chuyển thành công trái căn cứ |
| AC-16 | Giao dịch hoàn trả sau khi đã thành công | Xử lý tiền hoàn và phí theo quy tắc riêng; bút toán hoàn trả/hoàn phí có tham chiếu gốc |
| AC-17 | Retry cùng mã lệnh sau timeout khi đã ghi Nợ/Có và thu phí | Trả kết quả cũ; không ghi Nợ/Có hoặc thu phí lần hai |
| AC-18 | Cùng khóa idempotency nhưng thay bên chịu phí/số tiền/tài khoản nhận | Phát hiện xung đột nội dung; không sửa giao dịch đã lưu |
| AC-19 | Hai lệnh độc lập cùng số tiền và cùng người nhận | Tính phí và xử lý riêng; nếu cả hai thành công thì mỗi lệnh có tác động tiền/phí riêng |
| AC-20 | Phí bên nhận được thu riêng nhưng giao dịch ghi Có bị pending | Không thu phí như thể đã nhận tiền nếu điều khoản quy định thu sau khi ghi Có; trạng thái phải được tra cứu |
| AC-21 | Tài khoản doanh nghiệp có điều kiện đồng ký/hạn mức | Lệnh và tổng tiền ghi Nợ/chi phí được kiểm tra theo ma trận quyền; không bỏ qua phê duyệt |
| AC-22 | Hoàn phí do thu trùng cùng lệnh | Chỉ hoàn phần thu trùng; giao dịch hoàn phí tham chiếu khoản phí gốc và không xóa lịch sử |
| AC-23 | Đối soát phát hiện bên nhận bị trừ phí hai lần | Tạo ngoại lệ, xác minh từng mã nghĩa vụ phí và hoàn phần thu sai có bút toán riêng |
| AC-24 | Đối soát phát hiện bên gửi bị thu phí dù lựa chọn bên nhận chịu phí | Xác định lỗi phân bổ; xử lý hoàn/điều chỉnh và cập nhật trạng thái đúng bên chịu phí |
| AC-25 | Tải cao với nhiều lệnh cùng tài khoản nguồn | Kiểm tra số dư/hạn mức nhất quán; không chấp nhận vượt số dư do xử lý đồng thời |
| AC-26 | Tải cao có nhiều retry cùng mã lệnh | Mỗi lệnh chỉ có một lần ghi Nợ/Có và một nghĩa vụ phí; p95/p99 theo mục tiêu |
| AC-27 | Cuối ngày còn lệnh `UNKNOWN` | Có danh sách lệnh, phí, bên chịu phí, trạng thái sổ phụ và đơn vị tra soát; không tự thu lại hoặc giải phóng sai |
| AC-28 | Tổng hợp đối soát cuối ngày | Tổng ghi Nợ bên gửi khớp ghi Có bên nhận cộng phí/thuế/điều chỉnh hợp lệ; mọi chênh lệch có mã ngoại lệ |

### Checklist dữ liệu cần có để tra soát phí chuyển tiền

- Mã lệnh chuyển, khóa idempotency, mã giao dịch và ngày giờ.
- Tài khoản nguồn/đích, CIF hai bên, người thụ hưởng và đồng tiền.
- Số tiền gộp trên lệnh và số tiền người nhận được xác nhận là phải thực nhận.
- Bên chịu phí, tài khoản thu phí và phương thức khấu trừ/thu riêng.
- Mã phiên bản biểu phí, công thức, mức tối thiểu/tối đa và quyền lợi miễn giảm.
- Phí gộp, thuế, phần bên gửi chịu, phần bên nhận chịu và tổng phí.
- Tổng tiền ghi Nợ nguồn, số tiền ghi Có đích và số tiền ròng bên nhận.
- Bằng chứng chấp thuận, người lập/duyệt và hạn mức áp dụng.
- Trạng thái lệnh, thời điểm ghi Nợ/Có, phí đã thu/đang giữ/chờ thu.
- Bút toán Nợ/Có, tài khoản thu nhập phí/thuế và giao dịch hoàn phí/đảo nếu có.
- Lịch sử retry, tra soát, ngoại lệ và bằng chứng đóng.

Khi các dữ liệu này được liên kết, ngân hàng có thể giải thích rõ số tiền khách hàng yêu cầu chuyển, số tiền bên gửi thực trả, số tiền bên nhận thực nhận và phí ngân hàng thu từ ai. Mỗi lệnh có một nghĩa vụ phí theo đúng điều khoản; retry cùng lệnh không phát sinh phí lần hai, còn hai lệnh hợp lệ độc lập được tính phí riêng và đối soát theo từng mã giao dịch.
