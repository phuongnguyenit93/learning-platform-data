# Thực hành đối chiếu báo giá với phí đã thu trên giao dịch

Trong nghiệp vụ ngân hàng, **báo giá phí** thể hiện số tiền khách hàng được thông báo trước khi thực hiện giao dịch; **phí đã thu** là khoản phí thực tế được ghi nhận khi giao dịch đi qua các bước xử lý theo quy định sản phẩm. Hai số tiền này cần được đối chiếu theo đúng điều kiện báo giá, biểu phí có hiệu lực, trạng thái giao dịch và bút toán trên tài khoản.

Không phải cứ số phí thực thu khác báo giá là ngân hàng thu sai. Chênh lệch có thể do khách hàng thay đổi số tiền, kênh giao dịch, loại tiền, người chịu phí, điều kiện miễn giảm hoặc do báo giá chỉ là ước tính cho khoản phí bên thứ ba. Ngược lại, một khoản phí đã được báo cố định và khách hàng chấp nhận trong thời hạn hiệu lực không được tự ý thay đổi khi ghi sổ. Việc đối chiếu phải chỉ ra được **điều kiện nào tạo ra mức phí kỳ vọng, quy tắc nào được dùng để thu, khoản tiền nào thực sự bị trừ và căn cứ xử lý chênh lệch**.

Bài này tập trung vào báo giá và thu phí trong các sản phẩm, dịch vụ ngân hàng như chuyển tiền, thanh toán, quản lý tài khoản, tiền gửi và dịch vụ liên quan. Các tỷ lệ, mức tối thiểu/tối đa, thuế và số tiền minh họa chỉ dùng để giải thích cách tính; khi triển khai phải thay bằng biểu phí, quy định thuế và chính sách được phê duyệt tại thời điểm giao dịch.

## 1. Phân biệt biểu phí, báo giá và phí đã thu

Ba khái niệm cần được quản lý riêng:

| Khái niệm | Ý nghĩa nghiệp vụ | Căn cứ xác định |
|---|---|---|
| Biểu phí | Bộ quy tắc quy định mức thu, cách tính, điều kiện áp dụng, miễn giảm và thời gian hiệu lực | Quyết định/phiên bản biểu phí được ngân hàng phê duyệt cho sản phẩm, khách hàng, kênh và loại giao dịch. |
| Báo giá phí | Kết quả tính phí cho một yêu cầu cụ thể tại một thời điểm, có thể là cố định hoặc ước tính | Thông tin giao dịch dự kiến, biểu phí áp dụng, ưu đãi, thuế, bên chịu phí và thời hạn báo giá. |
| Phí đã thu | Khoản phí thực tế được thu hoặc ghi nhận phải thu theo sự kiện nghiệp vụ | Giao dịch thực tế, phiên bản quy tắc được áp dụng, kết quả tính phí, bút toán và trạng thái thu tiền. |

Một biểu phí có thể được dùng để tạo nhiều báo giá. Mỗi báo giá cần lưu được điều kiện đầu vào và phiên bản biểu phí tại thời điểm tính. Một giao dịch có thể có nhiều cấu phần phí, ví dụ phí ngân hàng gửi, phí ngân hàng trung gian, phí ngân hàng nhận, phí xử lý ngoại tệ và thuế. Không cộng gộp các khoản này thành một con số không giải thích được nếu khách hàng hoặc bộ phận vận hành cần xác định nguyên nhân chênh lệch.

### 1.1. Báo giá cố định và báo giá ước tính

**Báo giá cố định** là mức phí ngân hàng cam kết áp dụng nếu giao dịch được thực hiện trong thời hạn và đúng điều kiện đã nêu. Nếu số tiền, loại tiền, kênh, người chịu phí hoặc thông tin khác thay đổi, ngân hàng phải xác định báo giá cũ còn áp dụng không và có cần báo giá mới hay không.

**Báo giá ước tính** là giá trị dự kiến khi một số cấu phần chưa thể xác định chính xác, thường gặp ở phí ngân hàng đại lý, phí chuyển tiền quốc tế hoặc chi phí phụ thuộc bên thứ ba. Báo giá phải chỉ rõ cấu phần nào là ước tính, cấu phần nào cố định, cách xác định phí cuối cùng và phạm vi chênh lệch có thể xảy ra nếu chính sách có quy định.

Không được trình bày báo giá ước tính như một mức phí cố định. Nếu phí bên thứ ba chưa xác định, giao diện và chứng từ cần thể hiện rõ khách hàng có thể chịu khoản phí phát sinh theo phương thức chịu phí đã chọn.

### 1.2. Phân biệt phí, thuế và khoản thu hộ

- **Phí dịch vụ ngân hàng:** khoản thu cho dịch vụ ngân hàng cung cấp, theo biểu phí và điều kiện áp dụng.
- **Thuế trên phí:** khoản thuế tính trên cơ sở tính thuế theo quy định hiện hành; cần xác định báo giá hiển thị đã bao gồm thuế hay chưa.
- **Phí bên thứ ba/thu hộ:** khoản do ngân hàng đại lý, tổ chức thanh toán hoặc đơn vị cung cấp khác thu; ngân hàng cần thể hiện rõ đây là khoản ước tính hay khoản thu thực tế đã xác nhận.
- **Lãi, tiền phạt hoặc khoản điều chỉnh hợp đồng:** có căn cứ và cách tính riêng; không được gộp nhầm vào phí dịch vụ giao dịch.

Việc tách cấu phần giúp khách hàng hiểu tổng chi phí và giúp ngân hàng hạch toán đúng doanh thu phí, thuế phải nộp, khoản phải trả bên thứ ba và khoản phải thu nếu có.

## 2. Điều kiện đầu vào quyết định mức phí

Một báo giá chỉ có ý nghĩa khi gắn với bộ điều kiện cụ thể. Trước khi so sánh báo giá và phí đã thu, cần xác định các thuộc tính sau:

| Thuộc tính | Câu hỏi nghiệp vụ | Ảnh hưởng đến phí |
|---|---|---|
| Khách hàng | Khách hàng cá nhân hay tổ chức? Thuộc phân khúc hoặc gói dịch vụ nào? | Có thể quyết định biểu phí riêng, ưu đãi hoặc miễn phí. |
| Sản phẩm/dịch vụ | Chuyển tiền, thanh toán hóa đơn, quản lý tài khoản, phát hành chứng từ, tiền gửi hay dịch vụ khác? | Xác định dòng biểu phí được áp dụng. |
| Loại giao dịch | Nội địa/quốc tế, trong/ngoài hệ thống, nhanh/thường, một lần/định kỳ? | Có thể có mức thu và cấu phần phí khác nhau. |
| Kênh | Quầy, ATM, Internet Banking, Mobile Banking, API doanh nghiệp hay kênh khác? | Biểu phí có thể khác theo kênh. |
| Số tiền và loại tiền | Số tiền gốc, đồng tiền ghi nợ, đồng tiền chuyển và đồng tiền nhận? | Xác định tỷ lệ, mức tối thiểu/tối đa, quy đổi và quy tắc làm tròn. |
| Bên chịu phí | Người chuyển, người nhận hay chia sẻ phí? | Quyết định tài khoản nào bị thu và cấu phần nào được khấu trừ khỏi tiền chuyển. |
| Địa bàn và ngân hàng liên quan | Trong nước, xuyên biên giới, ngân hàng hưởng hay ngân hàng trung gian nào? | Có thể phát sinh phí mạng lưới hoặc phí bên thứ ba. |
| Thời điểm | Giao dịch được báo giá và thực hiện lúc nào? | Xác định phiên bản biểu phí và thời hạn báo giá. |
| Ưu đãi/miễn giảm | Khách hàng có gói ưu đãi, miễn phí theo doanh số hoặc phê duyệt ngoại lệ không? | Thay đổi số phí, cơ sở tính hoặc điều kiện miễn. |
| Thuế | Phí đã bao gồm thuế hay thuế được tính riêng? | Ảnh hưởng tổng số tiền phải thu và cách hạch toán. |

Nếu một thuộc tính quan trọng thay đổi giữa lúc báo giá và lúc thực hiện, hệ thống phải áp dụng quy tắc đã công bố: giữ báo giá, tính lại, yêu cầu khách hàng xác nhận báo giá mới hoặc từ chối nếu không còn đủ điều kiện. Không được âm thầm thay đổi mức phí trong khi khách hàng vẫn đang chấp nhận một báo giá khác.

## 3. Nội dung cần lưu trên báo giá

Để đối chiếu được sau này, báo giá cần lưu tối thiểu:

- Mã báo giá duy nhất và mã khách hàng/quan hệ liên quan.
- Sản phẩm, loại giao dịch, kênh, tài khoản dự kiến thu phí và bên chịu phí.
- Số tiền giao dịch, loại tiền và các thông tin ảnh hưởng đến cách tính.
- Mã/phiên bản biểu phí và thời điểm hiệu lực của phiên bản đó.
- Mức phí trước ưu đãi, ưu đãi/miễn giảm, phí sau ưu đãi, thuế và tổng phí.
- Cấu phần cố định, cấu phần ước tính và khoản bên thứ ba nếu có.
- Quy tắc làm tròn, đồng tiền thu phí và tỷ giá nếu có quy đổi.
- Thời điểm tạo, thời điểm hết hạn và trạng thái báo giá.
- Nội dung đã hiển thị và bằng chứng khách hàng chấp nhận nếu sản phẩm yêu cầu.

Không chỉ lưu tổng phí. Nếu chỉ lưu “33.000 đồng”, bộ phận đối soát khó xác định đó là 30.000 đồng phí cộng 3.000 đồng thuế, hay một khoản phí 33.000 đồng đã bao gồm thuế. Cần giữ được phép tính và các thành phần tạo nên kết quả.

### 3.1. Vòng đời báo giá

Một vòng đời báo giá có thể gồm các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| Đã tạo | Hệ thống đã tính và lưu kết quả báo giá. |
| Đã hiển thị | Báo giá đã được cung cấp cho khách hàng trên kênh giao dịch. |
| Đã chấp nhận | Khách hàng đã đồng ý với báo giá theo cách thức được quy định. |
| Hết hạn | Đã quá thời hạn sử dụng báo giá. |
| Bị thay thế | Có báo giá mới thay cho báo giá cũ do thay đổi điều kiện. |
| Đã sử dụng | Báo giá được liên kết với giao dịch thực tế. |
| Đã hủy | Yêu cầu hoặc báo giá bị hủy theo quy trình. |

Trạng thái “đã hiển thị” không đồng nghĩa khách hàng đã chấp nhận. Trạng thái “đã chấp nhận” cũng không có nghĩa giao dịch đã ghi sổ. Báo giá phải được liên kết với giao dịch bằng mã tham chiếu để truy nguyên, nhưng không được dùng một báo giá cho nhiều giao dịch nếu chính sách không cho phép.

## 4. Cách tính phí kỳ vọng

### 4.1. Công thức cơ bản

Với biểu phí tính theo tỷ lệ, có mức tối thiểu và tối đa, công thức minh họa là:

\[
F_{gross}=\min(\max(A\times r,F_{min}),F_{max})
\]

Trong đó:

- (A): số tiền làm căn cứ tính phí theo biểu phí.
- (r): tỷ lệ phí.
- (F_{min}): mức phí tối thiểu.
- (F_{max}): mức phí tối đa.
- (F_{gross}): phí trước ưu đãi và thuế.

Sau đó áp dụng điều kiện miễn giảm và thuế theo đúng thứ tự quy định:

\[
F_{net}=F_{gross}-Discount
\]

\[
Tax=Round(TaxBase\times TaxRate)
\]

\[
TotalFee=F_{net}+Tax+ThirdPartyFee
\]

Các công thức này chỉ là khung minh họa. Biểu phí thực tế có thể quy định phí cố định, phí bậc thang, mức trần theo ngày, miễn phí một số giao dịch, thuế đã bao gồm trong phí hoặc cách tính khác. Cần áp dụng đúng thứ tự, cơ sở tính thuế, đơn vị tiền và quy tắc làm tròn của từng sản phẩm.

### 4.2. Ví dụ tỷ lệ phí có tối thiểu và tối đa

Giả sử biểu phí minh họa cho một lệnh chuyển tiền nội địa quy định:

- Tỷ lệ phí: 0,15% số tiền chuyển.
- Phí tối thiểu: 5.000 đồng.
- Phí tối đa: 30.000 đồng.
- Thuế giả định trong ví dụ: 10% trên phí sau ưu đãi.
- Không có ưu đãi và không có phí bên thứ ba.

Khách hàng báo giá chuyển 100.000.000 đồng:

\[
100.000.000\times0,15\%=150.000\text{ đồng}
\]

Do mức tối đa là 30.000 đồng, phí trước thuế là 30.000 đồng. Thuế là 3.000 đồng. Tổng phí kỳ vọng là 33.000 đồng nếu báo giá quy định phí chưa bao gồm thuế và khách hàng chịu toàn bộ phí.

Nếu số tiền chuyển chỉ là 1.000.000 đồng, phí theo tỷ lệ là 1.500 đồng, thấp hơn mức tối thiểu nên phí trước thuế là 5.000 đồng. Với giả định thuế tương tự, tổng phí là 5.500 đồng.

Các số liệu trên chỉ là dữ liệu thực hành; không đại diện biểu phí hay thuế suất áp dụng cho một ngân hàng cụ thể.

### 4.3. Phí bậc thang, phí cố định và miễn giảm

Với phí bậc thang, phải xác định biểu phí tính trên toàn bộ số tiền theo bậc đạt được hay tính lũy tiến từng phần. Hai cách có thể cho kết quả khác nhau. Ví dụ, biểu phí có thể thu 20.000 đồng cho giao dịch đến 50 triệu và 35.000 đồng cho giao dịch trên 50 triệu; hoặc tính một tỷ lệ riêng cho từng phần tiền. Không tự suy diễn cách tính từ tên “bậc thang”.

Với ưu đãi, cần kiểm tra điều kiện áp dụng: khách hàng có thuộc nhóm được hưởng không, gói dịch vụ còn hiệu lực không, giao dịch có nằm trong số lượt miễn phí hay doanh số miễn phí còn lại không, và cấp phê duyệt ngoại lệ có còn hiệu lực không.

Ví dụ, khách hàng được giảm 50% phí dịch vụ nhưng không được giảm thuế. Nếu phí trước ưu đãi là 30.000 đồng, phí sau giảm là 15.000 đồng; với thuế giả định 10% tính trên phí sau giảm, thuế là 1.500 đồng và tổng phí là 16.500 đồng. Nếu quy định thuế hoặc hợp đồng quy định cơ sở tính khác, phải dùng cơ sở đó và lưu cách tính.

### 4.4. Phí đã bao gồm thuế hay chưa

Hai cách báo giá thường gặp:

- **Phí chưa bao gồm thuế:** hiển thị phí dịch vụ, thuế và tổng số tiền riêng.
- **Phí đã bao gồm thuế:** hiển thị tổng phí đã gồm thuế; phần thuế vẫn cần được tách trong dữ liệu kế toán nếu quy định yêu cầu.

Không được cộng thuế lần thứ hai vào mức phí đã bao gồm thuế. Ngược lại, không được coi một báo giá chưa thuế là tổng số tiền cuối cùng mà khách hàng phải trả.

## 5. Tính phí thực tế khi giao dịch được thực hiện

Phí thực tế phải được xác định dựa trên dữ liệu giao dịch đã được chấp nhận và quy tắc có hiệu lực tại thời điểm áp dụng. Các bước kiểm tra gồm:

1. Xác định giao dịch đã thực sự được tiếp nhận, phê duyệt và đạt mốc thu phí nào theo sản phẩm.
2. Lấy mã báo giá và xác định báo giá còn hiệu lực, đã được khách hàng chấp nhận và đúng với giao dịch không.
3. So sánh số tiền, loại tiền, kênh, loại giao dịch, bên chịu phí và tài khoản thu phí giữa báo giá với giao dịch thực tế.
4. Xác định phiên bản biểu phí được dùng theo điều kiện hiệu lực và cam kết báo giá.
5. Tính lại từng cấu phần: phí cơ bản, mức tối thiểu/tối đa, ưu đãi, thuế, phí bên thứ ba và quy tắc làm tròn.
6. Đối chiếu số phí tính ra với số tiền thực tế đã ghi nợ, đã thu tiền mặt, đã bù trừ hoặc đã ghi nhận phải thu.
7. Kiểm tra bút toán, trạng thái giao dịch và trạng thái hoàn/đảo phí nếu có.

Mốc thu phí phải được quy định theo sản phẩm. Có dịch vụ thu ngay khi chấp nhận lệnh, có dịch vụ chỉ thu khi giao dịch hoàn tất, có dịch vụ ghi nhận phí theo kỳ hoặc thu sau. Nếu giao dịch thất bại trước mốc thu phí, ngân hàng không được coi phí đã thu là doanh thu cuối cùng trừ khi biểu phí/hợp đồng có quy định khoản phí xử lý riêng và khoản đó đã phát sinh hợp lệ.

### 5.1. Thời điểm hiệu lực biểu phí và báo giá

Khi biểu phí mới có hiệu lực, cần xác định giao dịch dùng mức phí nào. Nếu khách hàng đã chấp nhận báo giá cố định còn hạn, quy tắc cam kết của báo giá có thể yêu cầu giữ mức đã báo dù biểu phí thay đổi trước khi giao dịch được ghi sổ. Nếu báo giá đã hết hạn hoặc chỉ mang tính ước tính, ngân hàng áp dụng quy tắc đã công bố cho trường hợp đó.

Hồ sơ đối chiếu cần giữ ít nhất thời điểm tạo báo giá, thời điểm khách hàng chấp nhận, thời điểm gửi lệnh, thời điểm ghi sổ và khoảng hiệu lực của biểu phí. Không dùng riêng ngày chạy đối soát cuối ngày để chọn phiên bản biểu phí.

### 5.2. Thay đổi điều kiện giao dịch

Nếu khách hàng báo giá cho 100 triệu đồng trên kênh số nhưng sau đó đổi thành 150 triệu đồng tại quầy, ngân hàng phải kiểm tra lại mức phí theo kênh và số tiền mới. Nếu báo giá cũ chỉ có hiệu lực cho kênh số hoặc số tiền 100 triệu, không được dùng báo giá đó làm căn cứ cho giao dịch mới.

Các thay đổi cần xem xét gồm số tiền, loại tiền, tài khoản nguồn, sản phẩm, kênh, người chịu phí, ngân hàng hưởng, loại dịch vụ, thời điểm thực hiện và điều kiện ưu đãi. Tùy quy tắc sản phẩm, thay đổi có thể làm báo giá cũ hết hiệu lực hoặc chỉ làm thay đổi một cấu phần phí.

## 6. Đối chiếu báo giá với phí đã thu

### 6.1. Cấu trúc bảng đối chiếu

Một bản ghi đối chiếu tối thiểu nên có:

| Nhóm | Trường dữ liệu |
|---|---|
| Nhận diện | Mã khách hàng, mã báo giá, mã giao dịch, mã yêu cầu/idempotency, tài khoản liên quan. |
| Điều kiện báo giá | Sản phẩm, loại giao dịch, kênh, số tiền, loại tiền, bên chịu phí, thời hạn báo giá. |
| Căn cứ giá | Mã và phiên bản biểu phí, ngày hiệu lực, ưu đãi, phê duyệt miễn giảm. |
| Phí kỳ vọng | Phí trước giảm, khoản giảm, phí sau giảm, thuế, phí bên thứ ba, tổng phí kỳ vọng. |
| Phí thực tế | Phí tính theo giao dịch, số đã ghi nợ/thu, thuế thực tế, phí bên thứ ba đã xác nhận, tổng thực thu. |
| Kế toán | Mã bút toán, tài khoản ghi nợ, tài khoản doanh thu/thuế/phải trả, ngày ghi sổ. |
| Kết quả | Chênh lệch, loại sai lệch, trạng thái xử lý, người phụ trách, bằng chứng và thời hạn. |

Định nghĩa chênh lệch theo một chiều thống nhất:

\[
Variance=ActualFee-ExpectedFee
\]

- Variance bằng 0: số thực thu khớp số kỳ vọng theo báo giá và điều kiện giao dịch.
- Variance dương: số thực thu cao hơn số kỳ vọng; cần xác định khoản tăng có được giải thích và chấp nhận không.
- Variance âm: số thực thu thấp hơn số kỳ vọng; có thể là ưu đãi, miễn phí, thu thiếu hoặc giao dịch chưa thu đủ.

Không dùng một cột “chênh lệch” mà không lưu cấu phần. Ví dụ, tổng phí bằng nhau nhưng phí dịch vụ và thuế bị ghi sai tỷ trọng vẫn là sai lệch cần xử lý.

### 6.2. Ví dụ đối chiếu khớp

Theo ví dụ ở mục 4.2, báo giá cho lệnh 100 triệu đồng là:

| Cấu phần | Báo giá | Thực thu |
|---|---:|---:|
| Phí dịch vụ trước thuế | 30.000 | 30.000 |
| Thuế giả định 10% | 3.000 | 3.000 |
| Phí bên thứ ba | 0 | 0 |
| **Tổng** | **33.000** | **33.000** |

Variance = 33.000 - 33.000 = 0 đồng. Nếu giao dịch đã đạt mốc thu phí và các bút toán khớp, có thể đánh dấu đối chiếu thành công.

### 6.3. Ví dụ có chênh lệch

Giả sử báo giá hợp lệ là 33.000 đồng, nhưng giao dịch ghi nợ 55.000 đồng. Dữ liệu chi tiết cho thấy hệ thống đã áp dụng phí dịch vụ 50.000 đồng và thuế 5.000 đồng. Chênh lệch tổng là 22.000 đồng.

Không được tự động hoàn 22.000 đồng trước khi kiểm tra nguyên nhân. Cần xác minh:

- Báo giá có cố định và còn hiệu lực khi giao dịch được thực hiện không?
- Số tiền, kênh, loại giao dịch và bên chịu phí có giống báo giá không?
- Phiên bản biểu phí áp dụng có đúng không?
- Có khoản phí bên thứ ba hoặc phí phát sinh được công bố riêng không?
- Khách hàng có được áp dụng ưu đãi tại thời điểm giao dịch không?
- Thuế có được tính trên đúng cơ sở và đúng quy tắc làm tròn không?
- Có bị thu phí hai lần hoặc gộp phí của giao dịch khác không?

Nếu không có căn cứ cho khoản tăng và báo giá là cam kết cố định, ngân hàng cần xử lý khoản thu vượt theo quy trình điều chỉnh/hoàn phí, ghi nhận lý do và thông báo phù hợp. Nếu chênh lệch đến từ khoản bên thứ ba được báo là ước tính, cần đối chiếu chứng từ xác nhận khoản phí thực tế và điều kiện khách hàng đã chấp nhận.

## 7. Phân loại nguyên nhân chênh lệch

| Nhóm nguyên nhân | Ví dụ | Hướng xử lý |
|---|---|---|
| Sai điều kiện đầu vào | Báo giá 100 triệu nhưng lệnh thực tế 150 triệu; báo giá kênh số nhưng giao dịch tại quầy | Xác định báo giá cũ có còn áp dụng không; nếu không, kiểm tra đã có báo giá mới và khách hàng chấp nhận chưa. |
| Sai phiên bản biểu phí | Dùng biểu phí cũ hoặc mới không đúng mốc hiệu lực | Tính lại theo phiên bản có hiệu lực và cam kết báo giá; điều chỉnh khoản thu nếu sai. |
| Sai phân khúc/gói | Khách hàng đủ điều kiện miễn phí nhưng hệ thống áp phí chuẩn | Kiểm tra thời hạn gói, điều kiện doanh số và dữ liệu phân khúc; hoàn/thu bổ sung theo kết quả. |
| Sai ưu đãi/miễn giảm | Thiếu phê duyệt, ưu đãi hết hạn hoặc áp dụng nhầm tỷ lệ | Kiểm tra căn cứ và thời hạn phê duyệt; không tự tạo ngoại lệ để làm khớp. |
| Sai mức tối thiểu/tối đa | Không áp mức trần, áp sai mức tối thiểu hoặc nhầm đơn vị tiền | Tính lại theo quy tắc biểu phí và xác định phạm vi giao dịch bị ảnh hưởng. |
| Sai thuế | Cộng thuế hai lần, tính trên sai cơ sở hoặc nhầm phí đã gồm thuế | Tách lại phí và thuế; xử lý theo quy định thuế và kế toán áp dụng. |
| Sai làm tròn/đổi tiền | Làm tròn ở từng bước khác với quy tắc; dùng sai tỷ giá hoặc đồng tiền tính phí | Tính lại từng cấu phần theo quy tắc tiền tệ và thời điểm tỷ giá được quy định. |
| Phí bên thứ ba | Báo giá ước tính nhưng phí đại lý thực tế khác | Đối chiếu xác nhận của bên thứ ba, phương thức chịu phí và phần đã thông báo cho khách hàng. |
| Thu phí lặp | Một lệnh bị gửi lại nhưng bị thu phí hai lần | Tra cứu mã yêu cầu và mã giao dịch gốc; hoàn/đảo khoản thu trùng sau khi xác nhận. |
| Thu thiếu/chưa đến mốc thu | Giao dịch chưa hoàn tất hoặc phí được thu sau theo hợp đồng | Giữ trạng thái chờ; chỉ ghi nhận thu phí khi đạt điều kiện nghiệp vụ. |
| Hoàn/đảo phí | Giao dịch bị hủy hoặc hoàn tiền nhưng phí chưa được xử lý theo chính sách | Kiểm tra điều kiện hoàn phí, bút toán gốc và bút toán hoàn/đảo liên quan. |
| Hạch toán sai | Số tiền khách hàng bị trừ đúng nhưng phân bổ sai doanh thu/thuế/phải trả | Điều chỉnh phân loại kế toán có tham chiếu; không thu thêm khách hàng nếu tổng tiền đã đúng. |

Một chênh lệch có thể có nhiều nguyên nhân. Ví dụ, phí dịch vụ tính đúng nhưng thuế sai và phí bên thứ ba chưa xác nhận. Cần tách sai lệch theo cấu phần, tránh bù trừ một khoản thừa với một khoản thiếu rồi kết luận tổng phí khớp.

## 8. Phí đã thu, số dư và bút toán kế toán

### 8.1. Thu phí từ tài khoản thanh toán

Giả sử khách hàng chuyển 100 triệu đồng và chịu thêm 33.000 đồng phí gồm 30.000 đồng phí dịch vụ và 3.000 đồng thuế. Ngân hàng ghi nợ tài khoản khách hàng cho cả tiền chuyển và phí. Bút toán khái quát theo góc nhìn ngân hàng:

| Nợ | Có | Số tiền |
|---|---|---:|
| Nghĩa vụ tiền gửi phải trả khách hàng | Khoản phải trả thanh toán/chuyển tiền | 100.000.000 |
| Nghĩa vụ tiền gửi phải trả khách hàng | Doanh thu phí dịch vụ | 30.000 |
| Nghĩa vụ tiền gửi phải trả khách hàng | Thuế phải nộp | 3.000 |

Tổng ghi nợ nghĩa vụ tiền gửi của khách hàng là 100.033.000 đồng. Tổng các khoản có tương ứng là 100.033.000 đồng. Nếu số dư trước giao dịch là 500 triệu đồng và không có khoản giữ hoặc giao dịch khác, số dư sổ cái sau ghi nợ là 399.967.000 đồng.

Ví dụ này giả định phí và thuế được thu riêng từ tài khoản khách hàng, ngân hàng ghi nhận doanh thu phí và nghĩa vụ thuế tương ứng. Hệ thống kế toán thực tế có thể dùng tài khoản trung gian hoặc tài khoản phải thu/phải trả khác tùy thời điểm ghi nhận và quy định của ngân hàng.

### 8.2. Tách số dư sổ cái và số dư khả dụng

Nếu ngân hàng chỉ đặt giữ 33.000 đồng phí khi khách hàng xác nhận lệnh nhưng chưa ghi sổ, số dư khả dụng có thể giảm 33.000 đồng trong khi số dư sổ cái chưa đổi. Khi giao dịch đạt mốc thu phí, khoản giữ được chuyển thành bút toán thu phí. Nếu giao dịch thất bại và không phát sinh phí theo hợp đồng, khoản giữ phải được giải tỏa.

Đối chiếu cần phân biệt:

- Phí đã được tính nhưng chưa thu.
- Phí đã được giữ/dành tiền nhưng chưa ghi sổ.
- Phí đã ghi nợ khách hàng và ghi nhận vào sổ cái.
- Phí đã ghi nhận phải thu theo hợp đồng nhưng chưa thu được.
- Phí đã hoàn/đảo một phần hoặc toàn bộ.

Không gọi tất cả các trạng thái trên là “đã thu”. Báo cáo phí cần chỉ rõ số đã tính, số đã thu, số còn phải thu, số đang giữ và số đã hoàn.

### 8.3. Phí trừ vào tiền chuyển và bên chịu phí

Với chuyển tiền, lựa chọn người chuyển chịu phí, người nhận chịu phí hoặc chia sẻ phí ảnh hưởng đến số tiền ghi nợ và số tiền người thụ hưởng nhận được. Cần hiển thị rõ:

- Số tiền gốc khách hàng yêu cầu chuyển.
- Phí ngân hàng gửi.
- Phí ngân hàng trung gian/ngân hàng nhận nếu có và nếu có thể xác định.
- Đồng tiền và tài khoản thu từng khoản phí.
- Số tiền dự kiến người thụ hưởng nhận được nếu có khoản phí khấu trừ trên đường đi.

Không suy ra tổng phí chỉ từ số tiền ghi nợ tài khoản nguồn nếu tài khoản còn bị ghi nợ tiền chuyển, phí và khoản quy đổi ngoại tệ. Đối chiếu từng cấu phần và từng tài khoản để tránh tính một khoản phí hai lần.

## 9. Hoàn phí, đảo phí và giao dịch bị hủy

Điều kiện hoàn phí phụ thuộc biểu phí, hợp đồng, trạng thái giao dịch và nguyên nhân hủy. Có thể có các trường hợp:

- Giao dịch bị từ chối trước mốc thu phí: không thu phí hoặc giải tỏa khoản giữ nếu không có phí xử lý hợp lệ.
- Giao dịch đã ghi nợ phí nhưng bị hủy do lỗi ngân hàng: xử lý hoàn theo chính sách và căn cứ trách nhiệm.
- Giao dịch thành công nhưng khách hàng yêu cầu hủy sau đó: phí có thể không được hoàn nếu biểu phí quy định đã phát sinh dịch vụ.
- Phí thu nhầm hoặc thu trùng: hoàn/đảo khoản thu sai sau khi xác minh.
- Phí bên thứ ba đã phát sinh: phải kiểm tra điều kiện thu hồi từ bên thứ ba và thỏa thuận với khách hàng.

Không xóa bút toán thu phí ban đầu. Nếu hoàn phí, cần tạo bút toán hoàn/đảo tham chiếu đến giao dịch và bút toán gốc, thể hiện số tiền, cấu phần được hoàn, lý do, người phê duyệt và ngày hiệu lực.

Nếu chỉ hoàn một phần phí, phải xác định phần phí dịch vụ, thuế và khoản bên thứ ba được hoàn như thế nào. Việc hoàn thuế cần tuân theo quy định kế toán/thuế áp dụng; không mặc định hoàn một tỷ lệ trên tổng phí mà không tách cấu phần.

## 10. Phân biệt gửi lại một giao dịch với hai giao dịch hợp lệ

Đối chiếu phí phải dùng cùng nguyên tắc nhận diện giao dịch như đối chiếu tiền gốc. Một thông điệp bị gửi lại vì khách hàng chưa nhận được phản hồi là lần thử lại của cùng yêu cầu; hai lệnh kinh doanh độc lập là hai giao dịch riêng, dù cùng số tiền và người thụ hưởng.

### 10.1. Một lệnh bị gửi lại

Khách hàng tạo lệnh F-100 chuyển 100 triệu đồng, báo giá phí 33.000 đồng. Ngân hàng đã ghi nợ tiền chuyển và phí một lần nhưng phản hồi bị mất. Ứng dụng gửi lại F-100 với cùng mã yêu cầu và cùng nội dung.

Kết quả đúng:

- Ngân hàng tra cứu giao dịch gốc F-100 và trả lại trạng thái đã có hoặc trạng thái đang xử lý.
- Không tạo giao dịch chuyển tiền mới.
- Không thu phí lần thứ hai cho cùng lệnh.
- Không ghi nợ lại 100 triệu đồng hoặc 33.000 đồng.
- Nếu kết quả gốc chưa rõ, giữ trạng thái chờ xác minh; không tạo mã mới để thử lại.

Nếu số dư trước giao dịch là 500 triệu đồng, sau một lần ghi nợ 100.033.000 đồng còn 399.967.000 đồng. Lần gửi lại không làm số dư giảm thêm.

### 10.2. Hai lệnh độc lập

Khách hàng tạo F-101 và F-102, mỗi lệnh chuyển 100 triệu đồng, cùng người thụ hưởng nhưng có mã tham chiếu khác nhau và hai chỉ thị thanh toán độc lập. Cả hai được phê duyệt và đủ số dư. Nếu mỗi lệnh có phí 33.000 đồng theo báo giá hợp lệ, ngân hàng thu phí hai lần, mỗi lần gắn với một giao dịch riêng.

Tổng tiền ghi nợ là 200.066.000 đồng. Nếu số dư ban đầu là 500 triệu đồng và không có giao dịch khác, số dư còn 299.934.000 đồng. Không được gộp hai lệnh chỉ vì cùng số tiền hoặc người nhận; cũng không được coi lệnh thứ hai là gửi lại nếu mã và ý định giao dịch độc lập.

| Dấu hiệu | Gửi lại cùng lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Mã yêu cầu/giao dịch | Giống mã gốc | Mỗi lệnh có mã riêng |
| Nội dung | Phải khớp lệnh gốc | Có thể giống nhau nhưng là hai chỉ thị độc lập |
| Phê duyệt | Thuộc cùng một lệnh | Mỗi lệnh phải đáp ứng thẩm quyền riêng |
| Số lần thu phí | Một lần cho lệnh gốc | Một lần cho mỗi lệnh hợp lệ |
| Bút toán | Không ghi nợ lặp | Mỗi lệnh có bút toán riêng |

## 11. Đối soát phí khi tải cao và giao dịch chưa rõ kết quả

Khi số lượng báo giá và giao dịch tăng cao, ngân hàng phải giữ đúng quan hệ giữa báo giá, giao dịch, phí và bút toán. Độ trễ có thể tăng trong phạm vi SLA hoặc giao dịch có thể chuyển sang chờ xử lý; không được thu phí lặp, dùng sai biểu phí hoặc làm sai số dư để đạt thông lượng.

### 11.1. Yêu cầu về độ trễ

- Xác định SLA riêng cho thời gian tạo báo giá, thời gian khách hàng xác nhận, thời gian tính phí cuối cùng và thời gian ghi nhận khoản thu.
- Theo dõi P95/P99 theo kênh, loại giao dịch và cấu phần xử lý; tách thời gian xử lý nội bộ khỏi thời gian chờ ngân hàng trung gian.
- Đo tỷ lệ báo giá hết hạn, tỷ lệ giao dịch dùng báo giá cũ, tỷ lệ giao dịch chờ kết quả và tuổi tồn đọng đối soát phí.
- Khi tải cao, ưu tiên theo loại giao dịch và cam kết dịch vụ nhưng không bỏ qua kiểm tra biểu phí, ưu đãi, thuế hoặc quyền phê duyệt.

Ngưỡng thời gian cụ thể phải được thống nhất theo SLA sản phẩm và năng lực vận hành. Không áp một con số chung cho báo giá nội địa, chuyển tiền quốc tế và các dịch vụ có phụ thuộc bên thứ ba.

### 11.2. Tính đúng của phí và số dư

Trong xử lý đồng thời, cần bảo đảm:

- Cùng một mã yêu cầu gửi lại nhiều lần chỉ tạo một giao dịch và một lần thu phí.
- Hai mã yêu cầu độc lập được xử lý riêng, kể cả khi cùng khách hàng, số tiền và người thụ hưởng.
- Báo giá gắn với đúng khách hàng, kênh, số tiền, loại tiền, bên chịu phí và phiên bản biểu phí.
- Một ưu đãi hoặc quyền miễn phí không bị sử dụng vượt số lượt/doanh số được cấp do hai giao dịch đồng thời.
- Số dư khả dụng được kiểm tra sau khi đã tính các khoản giữ và các giao dịch cạnh tranh; không dùng cùng một phần số dư cho hai lệnh.
- Mỗi khoản thu phí có một tham chiếu duy nhất, liên kết với giao dịch và bút toán tương ứng.
- Bút toán phí, thuế và khoản phải trả bên thứ ba cân bằng; hoàn/đảo không xóa dấu vết khoản thu gốc.

Ví dụ, khách hàng còn một lượt miễn phí trong tháng và đồng thời gửi hai lệnh độc lập. Nếu quy tắc gói dịch vụ là miễn phí cho một giao dịch đầu tiên theo thứ tự chấp nhận, chỉ một lệnh được miễn; lệnh còn lại phải tính phí theo điều kiện gói. Không được để cả hai tiến trình cùng đọc trạng thái “còn một lượt” rồi miễn phí cả hai.

### 11.3. Giao dịch chưa rõ kết quả

Nếu ngân hàng đã gửi lệnh thanh toán hoặc ghi nhận phí nhưng mất phản hồi, cần tra cứu theo mã giao dịch gốc. Đối chiếu tối thiểu:

1. Báo giá đã được chấp nhận và điều kiện còn hiệu lực.
2. Lệnh khách hàng, mã yêu cầu, nội dung và kết quả phê duyệt.
3. Bút toán tiền chuyển, bút toán phí, thuế và các khoản giữ.
4. Trạng thái tại hệ thống thanh toán hoặc ngân hàng đối tác.
5. Phản hồi cuối cùng và trạng thái hoàn/đảo nếu có.

Nếu chưa xác định giao dịch thành công hay thất bại, không tạo lệnh mới bằng mã khác và không thu phí thêm. Khi giao dịch thất bại cuối cùng, xử lý khoản giữ và phí theo điều kiện sản phẩm. Nếu giao dịch đã thành công, giữ nguyên một lần ghi nợ và một lần thu phí tương ứng. Nếu phát hiện thu phí trùng, hoàn/đảo khoản trùng sau khi đối chiếu bằng chứng.

### 11.4. Đối soát cuối ngày

Đối soát cuối ngày nên so sánh bốn lớp:

- Báo giá đã tạo, đã hiển thị, đã chấp nhận, hết hạn hoặc bị thay thế.
- Giao dịch đã tiếp nhận, phê duyệt, thành công, thất bại hoặc chưa rõ kết quả.
- Phí đã tính, đã giữ, đã thu, phải thu, đã hoàn hoặc đã đảo.
- Bút toán sổ cái, sổ phụ khách hàng, doanh thu phí, thuế và khoản phải trả bên thứ ba.

Các sai lệch cần được đưa vào danh sách tồn đọng có mã báo giá, mã giao dịch, số tiền, cấu phần phí, thời điểm, trạng thái, nguyên nhân dự kiến, người phụ trách và thời hạn xử lý. Không tự tạo bút toán điều chỉnh chỉ để tổng phí cuối ngày khớp với báo cáo. Mọi điều chỉnh phải dựa trên kết quả xác minh và có tham chiếu đến khoản thu gốc.

## 12. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau dùng để xác nhận việc báo giá, thu phí và đối soát hoạt động đúng. Mức phí, thuế, thời hạn báo giá, ngưỡng làm tròn và SLA phải được thay bằng cấu hình thực tế đã phê duyệt.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| FEE-01 | Tạo báo giá cho giao dịch có đủ khách hàng, sản phẩm, kênh, số tiền và loại tiền | Báo giá lưu đúng điều kiện đầu vào, phiên bản biểu phí, thời hạn và các cấu phần phí. |
| FEE-02 | Báo giá cố định còn hạn, khách hàng đã chấp nhận và giao dịch không thay đổi điều kiện | Phí thực thu khớp báo giá theo từng cấu phần; không tự đổi mức phí. |
| FEE-03 | Báo giá ước tính có phí bên thứ ba chưa xác định | Hiển thị rõ cấu phần ước tính và phương thức xác định phí cuối cùng; không coi tổng ước tính là cam kết cố định. |
| FEE-04 | Số tiền tính theo tỷ lệ vượt mức tối đa của biểu phí | Áp dụng đúng mức trần; lưu số tiền gốc, tỷ lệ và mức trần đã áp dụng. |
| FEE-05 | Số tiền tính theo tỷ lệ thấp hơn mức tối thiểu | Áp dụng đúng mức tối thiểu theo biểu phí. |
| FEE-06 | Khách hàng có ưu đãi giảm 50% phí nhưng không giảm thuế theo ví dụ giả định | Phí dịch vụ giảm đúng 50%; thuế tính trên đúng cơ sở; tổng phí được tách rõ. |
| FEE-07 | Báo giá đã bao gồm thuế | Không cộng thuế lần thứ hai; dữ liệu kế toán vẫn tách cấu phần theo quy định. |
| FEE-08 | Báo giá chưa bao gồm thuế | Thuế và tổng phí phải trả được hiển thị riêng, tính đúng theo cơ sở áp dụng. |
| FEE-09 | Biểu phí thay đổi sau khi khách hàng chấp nhận báo giá cố định còn hạn | Áp dụng cam kết của báo giá hoặc quy tắc được công bố; lưu phiên bản và thời điểm làm căn cứ. |
| FEE-10 | Báo giá hết hạn trước khi khách hàng gửi lệnh | Yêu cầu báo giá mới hoặc xử lý theo quy tắc đã công bố; không dùng báo giá hết hạn như báo giá còn hiệu lực. |
| FEE-11 | Khách hàng đổi số tiền hoặc kênh sau khi báo giá | Kiểm tra lại điều kiện; yêu cầu báo giá mới/xác nhận mới nếu báo giá cũ không còn áp dụng. |
| FEE-12 | Báo giá 33.000 đồng, thực thu 33.000 đồng, các cấu phần khớp | Đánh dấu đối chiếu thành công và liên kết được bút toán. |
| FEE-13 | Báo giá 33.000 đồng, thực thu 55.000 đồng không có cấu phần phát sinh hợp lệ | Ghi nhận chênh lệch 22.000 đồng, chuyển xử lý và hoàn/điều chỉnh theo thẩm quyền sau xác minh. |
| FEE-14 | Phí dịch vụ đúng nhưng thuế bị tính hai lần | Phát hiện chênh lệch theo cấu phần thuế dù tổng tiền có thể gần đúng; xử lý phần thu sai. |
| FEE-15 | Phí bên thứ ba là ước tính, thực tế khác và có chứng từ xác nhận | Đối chiếu khoản thực tế với điều kiện báo giá và phương thức chịu phí; lưu bằng chứng. |
| FEE-16 | Giao dịch thất bại trước mốc thu phí, phí đang được giữ | Giải tỏa khoản giữ; không ghi nhận thu phí nếu không có khoản phí xử lý hợp lệ. |
| FEE-17 | Giao dịch thành công nhưng phản hồi bị mất, khách hàng gửi lại cùng mã | Chỉ một giao dịch và một lần thu phí; trả trạng thái giao dịch gốc. |
| FEE-18 | Hai giao dịch độc lập cùng số tiền và người thụ hưởng | Mỗi giao dịch có mã, báo giá và phí riêng; thu hai lần nếu cả hai hợp lệ. |
| FEE-19 | Khách hàng còn một lượt miễn phí, hai lệnh độc lập được xử lý đồng thời | Chỉ áp dụng miễn phí đúng một lượt theo quy tắc; lệnh còn lại tính phí nếu không còn quyền miễn. |
| FEE-20 | Thu phí từ tài khoản khách hàng theo ví dụ 100 triệu đồng tiền chuyển và 33.000 đồng phí | Tổng ghi nợ là 100.033.000 đồng; bút toán tiền chuyển, doanh thu phí và thuế cân bằng. |
| FEE-21 | Phí đã thu được hoàn một phần | Bút toán hoàn tham chiếu giao dịch gốc, tách đúng cấu phần được hoàn và giữ lịch sử khoản thu ban đầu. |
| FEE-22 | Đối soát cuối ngày có phí đã ghi nợ nhưng thiếu bút toán doanh thu/thuế tương ứng | Đưa vào danh sách sai lệch; không tạo bút toán tự động không có căn cứ. |
| FEE-23 | Chạy tải cao với nhiều báo giá và giao dịch | Báo cáo P95/P99 theo SLA; không ghi nợ lặp, dùng sai phiên bản biểu phí hoặc áp dụng ưu đãi vượt quyền. |
| FEE-24 | Giao dịch chưa rõ kết quả tại thời điểm cuối ngày | Giữ trạng thái chờ đối soát theo mã gốc; không thu phí lần hai hoặc hoàn tiền trước khi xác định kết quả. |

### 12.1. Ví dụ nghiệm thu xuyên suốt

Khách hàng doanh nghiệp có số dư sổ cái 500.000.000 đồng, không có khoản giữ. Biểu phí thực hành quy định phí chuyển tiền là 0,15%, tối thiểu 5.000 đồng, tối đa 30.000 đồng; thuế giả định là 10% trên phí dịch vụ. Khách hàng không có ưu đãi và chịu toàn bộ phí. Báo giá được xác nhận cho hai lệnh độc lập, mỗi lệnh 100.000.000 đồng.

1. Mỗi báo giá tính phí theo tỷ lệ là 150.000 đồng nhưng áp mức trần 30.000 đồng; thuế là 3.000 đồng; tổng phí mỗi lệnh là 33.000 đồng.
2. Lệnh F-101 được chấp nhận và ghi nợ tiền chuyển 100.000.000 đồng cùng phí 33.000 đồng. Số dư còn 399.967.000 đồng.
3. Phản hồi F-101 bị mất. Khách hàng gửi lại đúng mã F-101 và cùng nội dung. Ngân hàng trả trạng thái gốc, không ghi nợ thêm và không thu phí lần hai. Số dư vẫn 399.967.000 đồng.
4. Khách hàng gửi lệnh độc lập F-102 với mã khác, cùng số tiền và người thụ hưởng. Báo giá F-102 hợp lệ, lệnh đủ thẩm quyền và số dư khả dụng đủ. Ngân hàng ghi nợ thêm 100.033.000 đồng; số dư còn 299.934.000 đồng.
5. Đối soát cuối ngày phải có hai giao dịch thành công, hai lần thu phí 33.000 đồng, không có lần thu thứ ba cho retry F-101. Tổng ghi nợ tiền chuyển là 200.000.000 đồng, tổng phí và thuế là 66.000 đồng.

Kết quả nghiệm thu phải đối chiếu được báo giá F-101/F-102, mã giao dịch, số lần gửi, phiên bản biểu phí, phép tính từng cấu phần, hai bộ bút toán và số dư sau từng sự kiện. Chỉ nhìn tổng phí trong báo cáo cuối ngày là chưa đủ để xác định thu đúng.

## 13. Checklist đối chiếu cho vận hành

Trước khi đóng một khoản chênh lệch báo giá và phí đã thu, người xử lý cần xác nhận:

- [ ] Báo giá và giao dịch được liên kết đúng bằng mã tham chiếu.
- [ ] Báo giá đã được hiển thị/chấp nhận và còn hiệu lực theo điều kiện áp dụng.
- [ ] Số tiền, loại tiền, sản phẩm, kênh, bên chịu phí và tài khoản thu phí khớp với giao dịch thực tế.
- [ ] Phiên bản biểu phí và ngày hiệu lực được xác định đúng.
- [ ] Phí cơ bản, mức tối thiểu/tối đa, ưu đãi, miễn giảm, thuế và phí bên thứ ba đã được tính riêng.
- [ ] Quy tắc làm tròn và quy đổi tiền tệ được áp dụng đúng.
- [ ] Phân biệt được phí đã tính, đã giữ, đã thu, phải thu và đã hoàn.
- [ ] Số tiền ghi nợ khách hàng khớp với bút toán và số dư sau giao dịch.
- [ ] Đã kiểm tra retry cùng mã và hai lệnh độc lập để phát hiện thu phí lặp hoặc thu thiếu.
- [ ] Chênh lệch có nguyên nhân, bằng chứng, người phê duyệt và thời hạn xử lý.
- [ ] Bút toán hoàn/đảo có tham chiếu khoản thu gốc và không xóa lịch sử.
- [ ] Giao dịch chưa rõ kết quả được giữ trong danh sách đối soát, không tự động thu thêm hoặc hoàn tiền.

Mọi mức phí, thuế, ưu đãi, phí bên thứ ba và thời hạn báo giá phải được xác minh theo biểu phí, hợp đồng và quy định có hiệu lực tại thời điểm thực hiện. Nếu thiếu căn cứ để giải thích chênh lệch, giữ trạng thái cần xử lý và nêu rõ dữ liệu còn thiếu; không tự điều chỉnh số tiền để làm cho báo cáo khớp.
