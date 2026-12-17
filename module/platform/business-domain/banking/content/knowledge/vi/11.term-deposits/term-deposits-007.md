# Rút một phần gốc và phần tiền gửi còn lại

Rút một phần gốc là nghiệp vụ khách hàng nhận lại một phần số tiền đã gửi có kỳ hạn trước ngày đáo hạn, trong khi phần gốc chưa rút tiếp tục được quản lý theo điều kiện tiền gửi đã thỏa thuận. Nghiệp vụ này chỉ thực hiện khi sản phẩm và hợp đồng cho phép. Ngân hàng phải xác định số tiền được rút, lãi áp dụng cho phần rút trước hạn, cách duy trì phần gốc còn lại, thời điểm hiệu lực và các khoản tiền đang bị giữ hoặc cầm cố.

Rút một phần gốc không giống tất toán toàn bộ khoản tiền gửi. Phần gốc rút ra được thanh toán cho khách hàng; phần còn lại vẫn là nghĩa vụ tiền gửi của ngân hàng nếu hợp đồng tiếp tục có hiệu lực. Không được tự động áp lãi suất rút trước hạn cho toàn bộ khoản tiền gửi nếu điều khoản và quy định áp dụng chỉ yêu cầu tính lại trên phần rút. Cũng không được mặc định phần còn lại giữ nguyên lãi suất và ngày đáo hạn nếu sản phẩm quy định điều kiện khác.

Để xử lý đúng, cần tách ba giá trị: **gốc được yêu cầu rút**, **gốc còn lại sau khi rút** và **lãi phải trả cho phần gốc rút trước hạn**. Mỗi giá trị phải được tính, phê duyệt, ghi nhận và đối soát theo căn cứ riêng.

## 1. Các thành phần của khoản tiền gửi có kỳ hạn

Một khoản tiền gửi có kỳ hạn thường được nhận diện bằng hợp đồng hoặc mã khoản tiền gửi, tài khoản liên kết, khách hàng đứng tên, số tiền gốc, loại tiền, ngày gửi, ngày đáo hạn, lãi suất, phương thức trả lãi và chỉ thị khi đáo hạn.

| Thành phần | Ý nghĩa nghiệp vụ |
|---|---|
| Gốc ban đầu | Số tiền khách hàng đã gửi khi mở khoản tiền gửi |
| Gốc hiện tại | Số tiền gốc còn được ngân hàng ghi nhận trước yêu cầu rút |
| Gốc yêu cầu rút | Số tiền khách hàng muốn nhận lại |
| Gốc được chấp thuận rút | Số tiền đáp ứng điều kiện sản phẩm, quyền khách hàng và kiểm soát |
| Gốc còn lại | Gốc hiện tại trừ số tiền gốc đã rút thành công |
| Lãi theo kỳ hạn | Lãi tính theo lãi suất và điều kiện của khoản tiền gửi |
| Lãi phần rút trước hạn | Lãi tính riêng trên số gốc được rút trước ngày đáo hạn theo quy định và thỏa thuận áp dụng |
| Lãi đã trả trước/định kỳ | Khoản lãi khách hàng đã nhận trước thời điểm rút, cần được đối chiếu khi tính lại |
| Khoản giữ/phong tỏa/cầm cố | Phần gốc không được tự do rút do nghĩa vụ hoặc quyết định kiểm soát |
| Ngày đáo hạn | Ngày kết thúc kỳ hạn của khoản tiền gửi hoặc phần còn lại theo điều khoản |
| Chỉ thị đáo hạn | Cách xử lý gốc và lãi khi đến hạn: tái tục, tất toán hoặc phương án khác |

Không dùng số dư tài khoản thanh toán để thay thế số gốc của khoản tiền gửi có kỳ hạn. Khoản tiền gửi có thể có mã hợp đồng riêng và số dư được quản lý trong sổ phụ tiền gửi; tài khoản thanh toán chỉ là nơi nhận tiền khi khách hàng rút gốc hoặc lãi.

### Công thức xác định phần gốc

Gọi:

- \(P_0\): gốc hiện tại ngay trước giao dịch rút.
- \(P_w\): gốc được chấp thuận rút.
- \(P_r\): gốc còn lại sau khi giao dịch rút được ghi nhận thành công.

\[
P_r = P_0 - P_w
\]

Điều kiện cơ bản là \(0 < P_w < P_0\), trừ trường hợp sản phẩm cho phép rút toàn bộ và khi đó nghiệp vụ phải được xử lý như tất toán. Ngoài ra, \(P_r\) phải đáp ứng số dư tối thiểu còn lại, bội số rút tối thiểu và các giới hạn khác của sản phẩm.

Nếu khoản tiền gửi đã có lần rút một phần trước đó, \(P_0\) là gốc còn lại hiện tại chứ không phải gốc ban đầu. Tổng gốc đã rút lũy kế và gốc còn lại phải đối chiếu được với gốc ban đầu, sau khi xét các nghiệp vụ hợp lệ khác như tái tục hoặc điều chỉnh theo hợp đồng.

## 2. Điều kiện được rút một phần gốc

Không phải mọi khoản tiền gửi có kỳ hạn đều mặc nhiên cho phép rút một phần. Trước khi nhận yêu cầu, nhân viên phải kiểm tra điều khoản sản phẩm và trạng thái khoản tiền gửi.

### Điều kiện sản phẩm và hợp đồng

Hồ sơ sản phẩm cần xác định:

- Có cho phép rút một phần trước ngày đáo hạn hay không.
- Số tiền tối thiểu cho mỗi lần rút và số dư tối thiểu phải duy trì.
- Số lần được rút một phần trong một kỳ hạn.
- Có giới hạn về bội số, mệnh giá hoặc loại tiền không.
- Lãi suất áp dụng cho phần gốc rút trước hạn.
- Phần gốc còn lại tiếp tục theo lãi suất ban đầu, được tái định giá hay phải lập thỏa thuận/khoản tiền gửi mới.
- Ngày đáo hạn của phần còn lại có giữ nguyên hay thay đổi theo điều khoản.
- Cách xử lý lãi đã trả trước hoặc đã trả định kỳ.
- Cách xử lý chỉ thị tự động tái tục khi khoản tiền gửi bị rút một phần.

Nếu sản phẩm không cho phép rút một phần, ngân hàng phải thông báo phương án hợp lệ, chẳng hạn tất toán toàn bộ rồi mở khoản mới, nếu khách hàng đồng ý và chính sách cho phép. Không tự chia khoản tiền gửi hoặc thay đổi lãi suất mà chưa có chỉ thị và xác nhận của khách hàng.

### Kiểm tra trạng thái khoản tiền gửi

| Trạng thái | Cách xử lý |
|---|---|
| Đang hoạt động, chưa đến hạn | Có thể xem xét rút một phần nếu điều khoản cho phép |
| Đã đến hạn nhưng chưa xử lý đáo hạn | Áp dụng quy tắc đáo hạn và chỉ thị hiện hành; không tự coi là rút trước hạn |
| Đã tái tục sang kỳ mới | Kiểm tra kỳ hạn mới, ngày hiệu lực và điều kiện rút của kỳ hiện tại |
| Đang cầm cố/thế chấp | Kiểm tra phạm vi bảo đảm và chấp thuận giải chấp một phần; không tự giảm tài sản bảo đảm |
| Đang phong tỏa hoặc có quyết định ngăn giao dịch | Dừng hoặc chuyển cấp kiểm soát theo căn cứ |
| Đang có yêu cầu tất toán/rút tiền khác chờ xử lý | Đối chiếu yêu cầu trước, tránh sử dụng trùng phần gốc |
| Đã tất toán/đóng | Không tạo giao dịch rút trên khoản tiền gửi đã đóng |

### Xác minh người yêu cầu

Ngân hàng phải xác minh đúng chủ sở hữu khoản tiền gửi hoặc người đại diện có quyền yêu cầu rút gốc. Nếu khoản tiền gửi có đồng chủ sở hữu, áp dụng quy tắc đồng thuận trong hợp đồng. Người được ủy quyền chỉ được rút gốc khi văn bản ủy quyền có phạm vi phù hợp, còn hiệu lực và đáp ứng yêu cầu xác thực.

Nếu người yêu cầu chỉ có quyền nhận lãi hoặc tra cứu, không suy rộng thành quyền rút gốc. Với khoản tiền gửi dùng làm tài sản bảo đảm, phải kiểm tra cả quyền của bên nhận bảo đảm và điều kiện giải chấp trước khi chấp nhận rút.

### Kiểm tra khoản tiền bị giữ hoặc cam kết

Số gốc có thể lớn hơn số tiền được phép rút vì một phần đang bị cầm cố, phong tỏa hoặc dành cho nghĩa vụ khác. Cần xác định phần gốc tự do, phần bị hạn chế và số tiền tối thiểu phải duy trì sau giao dịch.

Ví dụ, khoản tiền gửi có gốc 100 triệu đồng, trong đó 40 triệu đồng đang bảo đảm khoản vay. Nếu chưa có chấp thuận giải chấp, số tiền tối đa có thể xem xét rút không thể bao gồm phần 40 triệu đồng đó; còn phải xét số dư tối thiểu và điều kiện sản phẩm. Không giải phóng cầm cố chỉ bằng cách giảm số gốc trên màn hình.

## 3. Cách tính lãi khi rút một phần trước hạn

Khi khoản tiền gửi cho phép rút một phần trước ngày đáo hạn, cần tính lãi riêng cho phần gốc rút và phần gốc còn lại. Mức lãi cụ thể phải tuân theo quy định hiện hành, thỏa thuận tiền gửi và biểu lãi suất áp dụng tại thời điểm tương ứng. Không tự đặt một mức lãi cố định cho mọi sản phẩm.

### Lãi của phần gốc rút trước hạn

Phần gốc được rút trước hạn thường được tính lãi theo mức lãi suất rút trước hạn áp dụng cho phần đó, theo quy định và thỏa thuận của khoản tiền gửi. Mức này có thể khác đáng kể so với lãi suất kỳ hạn đã thỏa thuận ban đầu.

Với cách tính lãi đơn theo ngày, công thức minh họa:

\[
I_w = P_w \times r_w \times \frac{d}{B}
\]

Trong đó:

- \(I_w\): tiền lãi của phần gốc rút.
- \(P_w\): số tiền gốc được rút.
- \(r_w\): lãi suất rút trước hạn áp dụng cho phần rút.
- \(d\): số ngày tính lãi theo quy tắc sản phẩm.
- \(B\): cơ sở ngày trong năm theo hợp đồng/chính sách.

Nếu lãi suất thay đổi theo từng giai đoạn hoặc quy tắc ngày có cách tính riêng, phải chia kỳ tính thành các khoảng phù hợp. Nếu đã trả lãi định kỳ hoặc trả trước, đối chiếu số lãi đã trả với số lãi được hưởng sau khi tính lại; khoản chênh lệch chỉ được thu hồi/khấu trừ khi hợp đồng và quy định cho phép, đồng thời phải có cách tính và chứng từ rõ ràng.

### Lãi của phần gốc còn lại

Phần gốc còn lại tiếp tục được xử lý theo điều khoản sản phẩm. Có thể gặp các trường hợp:

1. **Giữ nguyên kỳ hạn và lãi suất ban đầu:** phần gốc còn lại tiếp tục tính lãi theo mức đã thỏa thuận đến ngày đáo hạn gốc.
2. **Tái lập khoản tiền gửi:** phần còn lại được tạo thành hợp đồng/khoản tiền gửi mới với kỳ hạn, lãi suất và ngày đáo hạn được khách hàng xác nhận.
3. **Điều chỉnh theo điều kiện sản phẩm:** lãi suất hoặc ngày đáo hạn thay đổi theo quy tắc đã công bố khi rút một phần.

Không được tự chọn phương án có lợi cho ngân hàng hoặc khách hàng nếu hợp đồng không quy định. Khi phần còn lại tiếp tục theo hợp đồng gốc, việc rút một phần không làm khởi động lại kỳ hạn từ ngày rút; ngày gửi ban đầu và ngày đáo hạn vẫn được giữ nếu đó là điều kiện đã thỏa thuận.

### Ví dụ tính lãi riêng cho hai phần

Giả sử một khoản tiền gửi có gốc 100.000.000 đồng, kỳ hạn 180 ngày, lãi suất kỳ hạn 5,5%/năm. Sau 90 ngày, khách hàng yêu cầu rút 30.000.000 đồng. Sản phẩm cho phép rút một phần; phần gốc còn lại 70.000.000 đồng tiếp tục theo lãi suất 5,5%/năm đến ngày đáo hạn gốc. Giả định lãi suất rút trước hạn áp dụng cho phần rút là 0,1%/năm và cơ sở tính là 365 ngày.

**Phần gốc rút:**

\[
I_w = 30.000.000 \times 0,1\% \times \frac{90}{365}
\approx 7.397\ \text{đồng}
\]

Khách hàng nhận 30.000.000 đồng gốc và khoảng 7.397 đồng lãi, trước các điều chỉnh/thuế (nếu có) theo quy định áp dụng.

**Phần gốc còn lại:**

\[
P_r = 100.000.000 - 30.000.000
= 70.000.000\ \text{đồng}
\]

Nếu hợp đồng quy định phần còn lại giữ nguyên kỳ hạn và lãi suất, phần 70.000.000 đồng tiếp tục tính lãi theo 5,5%/năm đến ngày đáo hạn ban đầu. Với cách tính lãi đơn 180 ngày:

\[
I_r = 70.000.000 \times 5,5\% \times \frac{180}{365}
\approx 1.898.630\ \text{đồng}
\]

Số lãi này là tổng lãi của phần còn lại trong toàn bộ kỳ hạn 180 ngày, không phải lãi chỉ tính từ ngày rút. Nếu ngân hàng đã ghi nhận/trả lãi cho 90 ngày đầu, khi đến hạn chỉ thanh toán phần lãi còn phải trả sau khi đối chiếu số đã trả.

Ví dụ này giả định lãi đơn, không có lãi trả trước, không có thay đổi lãi suất và phần còn lại giữ nguyên điều khoản. Thực tế phải dùng đúng quy ước ngày, làm tròn, kỳ tính lãi, cách trả lãi và điều khoản sản phẩm.

## 4. Quy trình rút một phần gốc

### Bước 1: Tiếp nhận yêu cầu

Ghi nhận khách hàng, mã khoản tiền gửi, tài khoản liên kết, số gốc hiện tại, số tiền muốn rút, loại tiền, tài khoản nhận hoặc phương thức nhận tiền và thời điểm yêu cầu. Làm rõ khách hàng muốn rút một phần gốc hay rút lãi đến hạn/đã phát sinh.

Tạo mã yêu cầu rút ổn định để tra cứu. Nếu khách hàng hoặc nhân viên gửi lại do mất phản hồi, dùng mã gốc để kiểm tra trạng thái; không tạo một lệnh rút mới chỉ vì màn hình chưa hiển thị kết quả.

### Bước 2: Xác minh khách hàng và quyền rút

Kiểm tra danh tính, chữ ký/phương thức xác thực, đồng chủ sở hữu, người đại diện hoặc người được ủy quyền. Đối chiếu quyền rút gốc với quyền nhận lãi và quyền yêu cầu thay đổi chỉ thị đáo hạn.

Nếu quyền không đủ, giấy tờ hết hạn theo chính sách hoặc có tranh chấp, dừng xử lý và chuyển đúng cấp. Không giải ngân tiền gốc cho người chỉ có quyền tra cứu hoặc nhận thông tin.

### Bước 3: Kiểm tra điều kiện sản phẩm và trạng thái khoản tiền gửi

Tra cứu điều khoản cho phép rút một phần, mức rút tối thiểu, số dư tối thiểu còn lại, số lần rút, ngày đáo hạn, lãi suất rút trước hạn và phương thức xử lý phần còn lại. Kiểm tra cầm cố, phong tỏa, khoản giữ, yêu cầu tất toán/rút khác đang chờ và các hạn chế.

Nếu sản phẩm không cho phép rút một phần, thông báo phương án khác và chỉ thực hiện khi khách hàng đồng ý. Nếu khoản tiền gửi đã đáo hạn, chuyển sang xử lý đáo hạn thay vì áp dụng lãi suất rút trước hạn.

### Bước 4: Tính số gốc còn lại và lãi

Tính \(P_r = P_0 - P_w\), kiểm tra số dư tối thiểu và phần gốc bị hạn chế. Tính lãi của phần rút theo mức rút trước hạn; xác định lãi của phần còn lại theo điều khoản. Đối chiếu lãi đã trả trước hoặc trả định kỳ và các khoản thu/khấu trừ hợp lệ.

Kết quả tính phải thể hiện riêng:

- Gốc được rút.
- Lãi được trả cho phần rút.
- Khoản điều chỉnh lãi đã trả trước/định kỳ nếu có căn cứ.
- Phí hoặc thuế nếu áp dụng.
- Tổng tiền khách hàng nhận.
- Gốc còn lại và ngày đáo hạn.
- Lãi suất, phương thức trả lãi và chỉ thị đáo hạn tiếp tục áp dụng.

### Bước 5: Thông báo và xác nhận khách hàng

Thông báo rõ số gốc rút, lãi nhận được, tổng tiền thanh toán, gốc còn lại, lãi suất của phần còn lại, ngày đáo hạn và thay đổi đối với chỉ thị tái tục. Khách hàng xác nhận trước khi ngân hàng ghi nhận lệnh rút.

Nếu số tiền lãi thấp hơn kỳ vọng do áp dụng lãi suất rút trước hạn, nhân viên cần giải thích căn cứ và phép tính. Không yêu cầu khách hàng xác nhận một con số tổng mà không thể hiện cách tách gốc và lãi.

### Bước 6: Phê duyệt và thực hiện thanh toán

Kiểm tra hạn mức giao dịch, quyền của người lập và người duyệt, quy tắc duyệt kép và trạng thái khoản tiền gửi. Khi được duyệt, ghi nhận giảm gốc đúng \(P_w\), thanh toán gốc và lãi theo phương thức đã chọn. Nếu trả vào tài khoản thanh toán, tài khoản nhận phải đúng chủ thể và loại tiền; nếu trả tiền mặt, thực hiện kiểm đếm và chứng từ theo quy trình quỹ.

Không giảm gốc khi mới tạo yêu cầu hoặc khi chưa có quyết định chấp thuận. Không thanh toán tiền hai lần khi cùng một yêu cầu được gửi lại.

### Bước 7: Cập nhật phần tiền gửi còn lại

Sau khi giao dịch thành công, cập nhật gốc còn lại, trạng thái khoản tiền gửi, lãi suất, ngày đáo hạn, phương thức trả lãi và chỉ thị đáo hạn. Nếu hệ thống tách khoản tiền gửi thành hợp đồng mới, phải liên kết hợp đồng mới với hợp đồng gốc và lưu rõ phần gốc chuyển sang.

Nếu giao dịch thất bại trước ghi sổ, giữ nguyên gốc ban đầu. Nếu đã ghi giảm gốc nhưng thanh toán chưa rõ kết quả, giữ trạng thái chờ đối soát và không tạo yêu cầu rút mới.

### Bước 8: Cấp chứng từ và hoàn tất

Chứng từ phải thể hiện số tiền gốc rút, lãi trả, tổng thanh toán, số gốc còn lại, ngày đáo hạn, lãi suất và mã giao dịch. Khách hàng cần có khả năng tra cứu lịch sử rút một phần và điều kiện còn hiệu lực của phần tiền gửi còn lại.

## 5. Tác động đến số dư, bút toán và tài khoản nhận tiền

### Tác động lên khoản tiền gửi có kỳ hạn

Khi rút một phần gốc thành công:

- Gốc của khoản tiền gửi giảm đúng số tiền được chấp thuận rút.
- Gốc còn lại tiếp tục được ghi nhận là nghĩa vụ tiền gửi.
- Lãi phần rút được tính theo quy tắc rút trước hạn.
- Lãi phần còn lại tiếp tục theo điều khoản của phần tiền gửi còn hiệu lực.
- Ngày đáo hạn và chỉ thị đáo hạn chỉ thay đổi nếu hợp đồng/sản phẩm quy định và khách hàng đã được thông báo, xác nhận.

Rút gốc không làm thay đổi số tiền đã rút ở các lần trước. Mỗi lần rút phải có mã giao dịch riêng, gắn với mã khoản tiền gửi và lịch sử gốc trước/sau.

### Bút toán khái quát

Giả sử khách hàng rút 30.000.000 đồng gốc và được trả 7.397 đồng lãi vào tài khoản thanh toán. Với mô hình kế toán ghi nhận tiền gửi có kỳ hạn là khoản phải trả khách hàng, bút toán khái quát có thể là:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi có kỳ hạn phải trả khách hàng | 30.000.000 | |
| Lãi phải trả khách hàng (hoặc tài khoản chi phí/lãi phải trả theo cách hạch toán) | 7.397 | |
| Tiền gửi thanh toán của khách hàng | | 30.007.397 |

Nếu trả bằng tiền mặt, tài khoản Có đối ứng sẽ là tiền mặt tại quỹ thay vì tiền gửi thanh toán. Tên tài khoản kế toán và cách ghi nhận lãi phụ thuộc hệ thống tài khoản của ngân hàng. Nếu đã trích lãi theo lãi suất kỳ hạn cao hơn cho phần rút, phải điều chỉnh phần lãi tích lũy vượt mức trước khi thanh toán; không ghi nhận đồng thời cả lãi kỳ hạn và lãi rút trước hạn cho cùng phần gốc.

Phần gốc còn lại 70.000.000 đồng tiếp tục là khoản tiền gửi phải trả. Nếu không có nghiệp vụ khác, không ghi giảm thêm phần này. Nếu sản phẩm tạo một hợp đồng mới cho phần còn lại, việc chuyển số dư giữa các mã hợp đồng phải bảo đảm tổng nghĩa vụ tiền gửi không đổi.

### Tác động lên tài khoản nhận tiền

Nếu thanh toán vào tài khoản thanh toán, số dư tài khoản nhận tăng bằng tổng gốc và lãi thực trả, sau khi trừ các khoản khấu trừ hợp lệ nếu có. Nếu thanh toán bằng tiền mặt, quỹ giảm theo số tiền giao thực tế. Nếu chuyển đến ngân hàng khác, chỉ xác nhận đã thanh toán theo trạng thái của kênh; không coi thông điệp đã gửi là bằng chứng người nhận đã nhận tiền cuối cùng.

Nếu giao dịch rút được ghi nợ khỏi khoản tiền gửi nhưng lệnh thanh toán sang tài khoản nhận chưa rõ kết quả, phải theo dõi khoản phải trả/tiền chờ xử lý theo quy trình. Không ghi giảm gốc lần nữa khi retry và không tạo thêm khoản tiền gửi để bù.

## 6. Đáo hạn và chỉ thị của phần gốc còn lại

Rút một phần gốc có thể làm thay đổi số tiền được xử lý khi đáo hạn, nhưng không mặc nhiên làm thay đổi ngày đáo hạn. Ngân hàng phải xác định chính xác phần gốc còn lại tiếp tục theo hợp đồng nào và chỉ thị nào.

### Phần còn lại giữ nguyên kỳ hạn

Nếu sản phẩm cho phép giữ nguyên hợp đồng gốc, phần gốc còn lại tiếp tục đến ngày đáo hạn ban đầu với lãi suất đã thỏa thuận cho phần đó. Tại ngày đáo hạn, ngân hàng tính lãi theo điều khoản, trừ phần lãi đã trả trước/định kỳ và xử lý theo chỉ thị hiện hành.

### Tái lập khoản tiền gửi cho phần còn lại

Nếu điều khoản yêu cầu tạo khoản tiền gửi mới, phải xác định ngày bắt đầu, kỳ hạn, lãi suất, ngày đáo hạn và phương thức trả lãi mới. Khách hàng cần được thông báo và xác nhận. Không âm thầm tạo kỳ hạn mới khiến ngày đáo hạn bị kéo dài hoặc lãi suất thay đổi.

### Chỉ thị tự động tái tục

Sau khi rút một phần, chỉ thị tái tục phải được xem xét theo sản phẩm:

- Tái tục toàn bộ gốc còn lại.
- Tái tục gốc và lãi chưa nhận.
- Chuyển gốc/lãi về tài khoản thanh toán.
- Tạm dừng tái tục để khách hàng lựa chọn.

Nếu chỉ thị ban đầu ghi tái tục toàn bộ nhưng khoản tiền gửi đã bị rút một phần, cần xác định chỉ thị có tiếp tục áp dụng cho số gốc còn lại không. Không tái tục theo số gốc ban đầu hoặc cộng lãi đã thanh toán vào gốc lần nữa.

### Rút một phần đúng ngày đáo hạn

Nếu khách hàng yêu cầu nhận một phần gốc tại ngày đáo hạn, đó là cách phân chia khoản tiền đến hạn theo chỉ thị, không nhất thiết là rút trước hạn. Lãi được tính theo kỳ hạn đã hoàn tất và điều khoản đáo hạn. Cần phân biệt ngày giá trị và thời điểm xử lý thực tế, đặc biệt khi ngày đáo hạn rơi vào ngày nghỉ hoặc ngày không làm việc.

## 7. Các ngoại lệ cần xử lý

### Số tiền rút làm phần còn lại thấp hơn mức tối thiểu

Nếu \(P_r\) thấp hơn số dư tối thiểu phải duy trì, từ chối số tiền rút được yêu cầu hoặc đề xuất phương án khác theo điều khoản, chẳng hạn rút ít hơn hoặc tất toán toàn bộ. Không tự giảm số tiền rút mà không có xác nhận của khách hàng.

### Rút hết gốc

Nếu \(P_w = P_0\), đây là tất toán toàn bộ khoản tiền gửi. Phải chuyển sang quy trình tất toán, tính lãi cho toàn bộ gốc theo điều kiện áp dụng và đóng khoản tiền gửi sau khi hoàn tất. Không để hợp đồng ở trạng thái đang hoạt động với gốc bằng 0 nếu sản phẩm quy định phải đóng.

### Khoản tiền gửi đang cầm cố

Nếu một phần gốc bảo đảm cho khoản vay, kiểm tra giá trị tài sản bảo đảm còn lại sau khi rút. Chỉ giải chấp một phần khi bên nhận bảo đảm và cấp có thẩm quyền chấp thuận, đồng thời tỷ lệ bảo đảm vẫn đáp ứng điều kiện. Không dùng yêu cầu rút một phần để làm giảm tài sản bảo đảm ngoài phê duyệt.

### Lãi đã trả trước hoặc trả định kỳ

Nếu khách hàng đã nhận lãi trước hoặc theo kỳ, cần tính lại phần lãi thuộc gốc rút theo điều khoản. Nếu phải thu hồi phần lãi đã trả vượt, phải xác định căn cứ hợp đồng, số tiền, cách thu và chứng từ. Không tự động trừ vào gốc còn lại hoặc tài khoản khác nếu chưa được phép.

### Đồng chủ sở hữu hoặc người đại diện

Áp dụng đúng quy tắc đồng thuận và quyền ký. Người được ủy quyền rút gốc phải có quyền rõ ràng; quyền nhận lãi hoặc quản lý giấy tờ không mặc nhiên bao gồm quyền rút gốc. Nếu ủy quyền hết hạn hoặc bị thu hồi trong lúc yêu cầu đang chờ, kiểm tra thời điểm hiệu lực và trạng thái lệnh trước khi thực hiện.

### Tranh chấp, phong tỏa hoặc quyết định pháp lý

Khi khoản tiền gửi bị phong tỏa, kê biên, tranh chấp hoặc có chỉ thị ngăn giao dịch, dừng rút phần bị ảnh hưởng và chuyển cấp pháp chế/kiểm soát theo quy trình. Không giải phóng một phần gốc nếu chưa có căn cứ xác định phần đó không thuộc phạm vi hạn chế.

### Giao dịch rút đã ghi giảm gốc nhưng chưa thanh toán

Nếu khoản tiền gửi đã giảm gốc nhưng lệnh trả tiền sang tài khoản nhận bị timeout, không tạo lệnh rút mới. Tra cứu mã thanh toán gốc, kiểm tra tài khoản nhận, tài khoản chờ và bút toán. Nếu khoản tiền đã được ghi Có, trả trạng thái lệnh gốc; nếu thất bại, hoàn/đảo theo quy trình; nếu chưa rõ, tiếp tục tra soát.

## 8. Phân biệt retry và hai lần rút gốc hợp lệ

Đây là điểm quan trọng để bảo đảm không giảm gốc hai lần do gửi lại lệnh, đồng thời không gộp nhầm hai yêu cầu riêng của khách hàng.

| Tình huống | Dấu hiệu | Kết quả đúng |
|---|---|---|
| Gửi lại cùng yêu cầu rút | Cùng mã chỉ thị/mã giao dịch gốc; lần sau do timeout hoặc mất phản hồi | Trả trạng thái lệnh gốc; chỉ giảm gốc một lần |
| Hai yêu cầu rút riêng biệt | Hai mã riêng, khách hàng xác nhận riêng từng lần và mỗi lần đủ điều kiện | Xử lý độc lập; gốc giảm theo tổng hai lần rút |
| Yêu cầu thứ hai vượt số gốc còn lại | Hai chỉ thị riêng nhưng tổng số tiền rút vượt gốc khả dụng hoặc vi phạm mức tối thiểu | Chấp nhận theo thứ tự hợp lệ hoặc từ chối/chuyển xử lý; không cho gốc âm |
| Lệnh đầu chưa rõ kết quả | Đã có thể giảm gốc hoặc thanh toán nhưng chưa có phản hồi cuối | Tra cứu lệnh đầu; không tạo yêu cầu mới bằng mã khác để thử lại |

### Ví dụ: cùng một yêu cầu bị gửi lại

Khoản tiền gửi có gốc 100.000.000 đồng. Khách hàng yêu cầu rút 30.000.000 đồng bằng mã chỉ thị TD-001. Hệ thống đã ghi giảm gốc còn 70.000.000 đồng và gửi tiền nhưng phản hồi bị mất. Khi yêu cầu được gửi lại với cùng mã TD-001, ngân hàng phải trả trạng thái của giao dịch gốc. Gốc còn lại vẫn là 70.000.000 đồng; không giảm thêm 30.000.000 đồng.

### Ví dụ: hai lần rút riêng biệt

Khoản tiền gửi có gốc 100.000.000 đồng, sản phẩm cho phép rút từng phần và yêu cầu gốc còn lại tối thiểu 20.000.000 đồng. Khách hàng xác nhận hai yêu cầu độc lập: rút 30.000.000 đồng với mã TD-101 và rút 20.000.000 đồng với mã TD-102. Nếu cả hai được duyệt, tổng gốc rút là 50.000.000 đồng và gốc còn lại là 50.000.000 đồng. Đây là hai lần rút hợp lệ, không phải một lần rút bị ghi trùng.

Nếu hai yêu cầu đến gần như đồng thời, hệ thống phải giữ chỗ hoặc cập nhật gốc khả dụng tuần tự để không cả hai cùng được chấp nhận dựa trên gốc ban đầu 100.000.000 đồng khi tổng rút vượt giới hạn.

### Quy tắc nhận diện

- Giữ nguyên mã chỉ thị qua các lần retry.
- Lưu ý chí xác nhận của khách hàng cho từng yêu cầu riêng.
- Kiểm tra gốc còn lại sau các lệnh đã được chấp nhận hoặc đã giữ chỗ.
- Không gộp hai yêu cầu riêng chỉ vì cùng số tiền, cùng tài khoản nhận hoặc cùng thời điểm.
- Không xem nhiều thông điệp cùng mã là nhiều yêu cầu rút.

## 9. Đối soát và xử lý giao dịch chưa rõ kết quả

### Trạng thái chưa rõ kết quả

Một yêu cầu rút có thể đã được tiếp nhận, phê duyệt hoặc ghi giảm gốc nhưng chưa có kết quả thanh toán cuối cùng. Trạng thái này phải được quản lý riêng; không tự đánh dấu thành công hoặc thất bại chỉ dựa trên timeout.

Thông tin cần tra cứu:

- Mã khoản tiền gửi, mã yêu cầu rút và mã thanh toán.
- Gốc trước giao dịch, gốc yêu cầu rút và gốc sau giao dịch.
- Lãi phần rút, lãi phần còn lại và cách xử lý lãi đã trả trước.
- Người yêu cầu, người duyệt và quyền có hiệu lực tại thời điểm tiếp nhận/phê duyệt.
- Tài khoản nhận, số tiền, loại tiền và phương thức thanh toán.
- Bút toán giảm gốc, bút toán lãi, bút toán ghi Có tài khoản nhận hoặc chi tiền mặt.
- Kết quả từ hệ thống thanh toán và trạng thái tài khoản nhận.

Nếu thanh toán thành công, cập nhật lệnh gốc và không ghi giảm gốc lần nữa. Nếu thanh toán thất bại sau khi đã giảm gốc, thực hiện hoàn/đảo để khôi phục gốc hoặc ghi nhận khoản phải trả theo quy trình được phê duyệt; phải liên kết với giao dịch gốc. Nếu chưa rõ, giữ trạng thái tra soát, không tạo lệnh rút mới và không tự tăng gốc để cân số dư.

### Đối soát cuối ngày

Đối soát phải khớp giữa hợp đồng tiền gửi, sổ phụ tiền gửi, sổ cái, tài khoản nhận tiền và chứng từ thanh toán. Các điểm kiểm tra gồm:

- Gốc trước giao dịch trừ gốc rút thành công bằng gốc còn lại.
- Tổng gốc rút lũy kế và gốc còn lại đối chiếu được với gốc ban đầu, sau khi xét các nghiệp vụ hợp lệ khác.
- Lãi phần rút được tính đúng lãi suất rút trước hạn và số ngày.
- Lãi phần còn lại được tính theo đúng điều khoản và ngày đáo hạn.
- Lãi đã trả trước/định kỳ được đối chiếu, không trả trùng hoặc thu hồi sai.
- Bút toán giảm gốc khớp số tiền đã thanh toán.
- Không có giao dịch giảm gốc hai lần do retry.
- Hai yêu cầu rút riêng biệt được phản ánh thành hai giao dịch riêng.
- Khoản tiền đã giảm khỏi tiền gửi nhưng chưa được thanh toán được theo dõi trong tài khoản chờ/phải trả.
- Khoản tiền gửi đang cầm cố/phong tỏa không bị giảm gốc vượt phạm vi được phép.
- Chỉ thị đáo hạn sau rút một phần khớp với gốc còn lại và điều khoản đã xác nhận.

Mỗi sai lệch cần có mã vụ việc, mã khoản tiền gửi, mã giao dịch, số tiền gốc, tiền lãi, loại tiền, số dư trước/sau, nguyên nhân, người xử lý, cấp phê duyệt và kết quả. Điều chỉnh phải tham chiếu bút toán gốc; không sửa trực tiếp gốc hoặc số dư tổng để làm khớp báo cáo.

### Khi tải giao dịch tăng cao

Ngân hàng cần đặt mục tiêu độ trễ theo kênh cho tiếp nhận yêu cầu, xác minh, tính lãi, phê duyệt, ghi giảm gốc và thanh toán. Theo dõi p95/p99, tỷ lệ timeout, số yêu cầu rút chờ xử lý, số giao dịch chưa rõ kết quả, thời gian đối soát và tỷ lệ điều chỉnh sai lệch.

Trong mọi mức tải:

- Gốc khả dụng phải được kiểm tra và dành chỗ nhất quán khi nhiều yêu cầu rút đến đồng thời.
- Tổng gốc được chấp nhận rút không được vượt gốc còn lại sau khi trừ phần bị giữ/cầm cố và phải đáp ứng số dư tối thiểu.
- Một mã chỉ thị chỉ được giảm gốc và thanh toán tối đa một lần.
- Hai chỉ thị riêng được khách hàng xác nhận phải được xử lý riêng nếu cả hai đủ điều kiện.
- Lãi phần rút và phần còn lại phải được tính trên đúng gốc, đúng thời gian và đúng mức lãi suất.
- Nếu timeout sau ghi giảm gốc, tra cứu trạng thái thanh toán của lệnh gốc trước khi retry.
- Không bỏ qua phê duyệt hoặc kiểm tra tài sản bảo đảm để rút ngắn thời gian.
- Đối soát cuối ngày phải xác định được khoản gốc đã giảm nhưng chưa thanh toán và khoản đã thanh toán nhưng chưa cập nhật trạng thái.

Tốc độ xử lý chỉ đạt yêu cầu khi gốc còn lại, lãi phải trả, số tiền khách hàng nhận và bút toán đều chính xác. Không được chấp nhận hai yêu cầu đồng thời cùng sử dụng một phần gốc hoặc trả lãi hai lần chỉ vì hệ thống phản hồi chậm.

## 10. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra điều kiện rút, tính lãi, số gốc còn lại, thanh toán và đối soát. Mức rút tối thiểu, số dư tối thiểu, lãi suất rút trước hạn, cách tính ngày và thẩm quyền phải lấy từ hợp đồng cùng chính sách được ngân hàng phê duyệt.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| TD-01 | Khoản tiền gửi có điều khoản cho phép rút một phần và khách hàng đủ quyền | Tiếp nhận yêu cầu theo đúng mã khoản tiền gửi |
| TD-02 | Sản phẩm không cho phép rút một phần | Từ chối thao tác này hoặc đề xuất tất toán/mở mới theo lựa chọn được khách hàng xác nhận |
| TD-03 | Số tiền rút nhỏ hơn mức tối thiểu | Từ chối và thông báo điều kiện sản phẩm |
| TD-04 | Gốc còn lại thấp hơn số dư tối thiểu | Không chấp nhận số tiền rút; đề xuất phương án hợp lệ và chờ khách hàng xác nhận |
| TD-05 | Khoản tiền gửi có phần gốc đang cầm cố | Không rút phần bị ràng buộc nếu chưa có chấp thuận giải chấp |
| TD-06 | Người yêu cầu chỉ có quyền nhận lãi/tra cứu | Từ chối rút gốc nếu không có quyền phù hợp |
| TD-07 | Tài khoản đồng sở hữu hoặc có người đại diện | Áp dụng đúng quy tắc đồng thuận và phạm vi đại diện |
| TD-08 | Khoản tiền gửi đã đáo hạn | Xử lý theo quy tắc đáo hạn, không tự áp lãi suất rút trước hạn |
| TD-09 | Khách hàng rút 30 triệu từ gốc 100 triệu | Gốc còn lại là 70 triệu nếu giao dịch thành công và không có điều chỉnh khác |
| TD-10 | Rút trước hạn một phần | Lãi phần rút được tính theo mức rút trước hạn và quy tắc ngày áp dụng |
| TD-11 | Phần gốc còn lại được giữ nguyên kỳ hạn theo hợp đồng | Tiếp tục áp dụng lãi suất và ngày đáo hạn đã thỏa thuận cho phần còn lại |
| TD-12 | Sản phẩm yêu cầu lập khoản tiền gửi mới cho phần còn lại | Lưu hợp đồng mới, lãi suất, ngày bắt đầu/đáo hạn và xác nhận khách hàng |
| TD-13 | Đã trả lãi định kỳ hoặc trả trước | Đối chiếu lãi đã trả và điều chỉnh đúng theo hợp đồng; không trả/thu hồi trùng |
| TD-14 | Giao dịch được duyệt và thanh toán vào tài khoản thanh toán | Giảm gốc đúng số tiền; ghi Có đúng tổng gốc và lãi được trả |
| TD-15 | Giao dịch được thanh toán bằng tiền mặt | Giảm gốc đúng số tiền; quỹ giảm đúng số tiền giao thực tế và có chứng từ |
| TD-16 | Khách hàng rút toàn bộ gốc | Chuyển sang quy trình tất toán; đóng khoản tiền gửi theo điều kiện sản phẩm |
| TD-17 | Lệnh rút đã gửi nhưng chưa được duyệt | Không giảm gốc và không thanh toán trước khi có phê duyệt |
| TD-18 | Một yêu cầu rút bị gửi lại cùng mã sau timeout | Trả trạng thái lệnh gốc; chỉ giảm gốc và thanh toán tối đa một lần |
| TD-19 | Hai yêu cầu rút riêng biệt có hai mã và được xác nhận riêng | Xử lý độc lập; tổng gốc còn lại phản ánh cả hai lần rút |
| TD-20 | Hai yêu cầu đồng thời có tổng số tiền vượt gốc khả dụng | Chỉ chấp nhận phần đáp ứng điều kiện theo thứ tự/quy tắc; không để gốc âm hoặc thấp hơn mức tối thiểu |
| TD-21 | Đã giảm gốc nhưng kết quả thanh toán chưa rõ | Chuyển chờ đối soát; không tạo yêu cầu rút mới hoặc tự tăng gốc |
| TD-22 | Thanh toán thất bại sau khi đã giảm gốc | Hoàn/đảo hoặc khôi phục theo quy trình, có liên kết với giao dịch gốc |
| TD-23 | Có khoản phong tỏa/cầm cố hoặc yêu cầu pháp lý | Không rút vượt phần được phép; lưu căn cứ và quyết định |
| TD-24 | Đáo hạn sau khi đã rút một phần | Tính lãi và xử lý đúng gốc còn lại cùng chỉ thị đáo hạn đã xác nhận |
| TD-25 | Đối soát cuối ngày | Gốc, lãi, thanh toán, số dư khoản tiền gửi và tài khoản nhận khớp từng mã giao dịch |
| TD-26 | Tải cao gây timeout hoặc xử lý đồng thời | Giữ mã chỉ thị, kiểm soát gốc khả dụng và không ghi giảm gốc/trả tiền trùng |

Một ca nghiệm thu phải kiểm tra trạng thái hợp đồng, gốc trước/sau, gốc bị giữ/cầm cố, gốc rút, lãi phần rút, lãi phần còn lại, lãi đã trả, ngày đáo hạn, chỉ thị tái tục, tài khoản nhận, bút toán và trạng thái thanh toán. Chỉ kiểm tra số tiền khách hàng nhận là chưa đủ để chứng minh phần tiền gửi còn lại được duy trì đúng.

## 11. Những lỗi nghiệp vụ cần tránh

- Cho phép rút một phần khi sản phẩm hoặc hợp đồng không có điều khoản này.
- Tính lãi suất rút trước hạn trên toàn bộ gốc dù chỉ một phần được rút và điều khoản quy định tính riêng.
- Tính lãi phần còn lại từ ngày rút thay vì ngày gửi ban đầu khi hợp đồng yêu cầu giữ nguyên kỳ hạn.
- Tự đổi ngày đáo hạn hoặc lãi suất của phần còn lại mà chưa có căn cứ và xác nhận.
- Bỏ qua số dư tối thiểu, phần gốc cầm cố hoặc phong tỏa.
- Nhầm rút gốc với rút lãi đã đến kỳ.
- Không đối chiếu lãi đã trả trước/định kỳ khi tính lại lãi phần rút.
- Giảm gốc khi yêu cầu chưa được duyệt hoặc chưa đủ điều kiện thanh toán.
- Ghi giảm gốc hai lần khi cùng một yêu cầu được gửi lại do timeout.
- Gộp hai yêu cầu rút riêng thành một hoặc coi retry là hai lần rút.
- Để hai yêu cầu đồng thời cùng sử dụng một phần gốc khả dụng.
- Tạo khoản tiền gửi mới cho phần còn lại mà không liên kết lịch sử và không thông báo điều kiện.
- Tự thay đổi chỉ thị tái tục sau khi rút một phần.
- Hoàn/đảo gốc khi chưa xác định kết quả thanh toán hoặc sửa trực tiếp số dư để cân sổ.

Rút một phần gốc đạt yêu cầu khi ngân hàng xác minh đúng quyền khách hàng, đáp ứng điều kiện sản phẩm, tính riêng lãi của phần rút và phần còn lại, thanh toán đúng số tiền, duy trì đúng gốc và điều khoản còn hiệu lực, đồng thời lưu đầy đủ lịch sử và đối soát được mọi bút toán. Nếu kết quả thanh toán chưa rõ, phải giữ nguyên mã giao dịch và tra soát trước khi thực hiện bất kỳ lần rút tiếp theo nào.
