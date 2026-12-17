# Biến động số dư khi phí được thu cùng giao dịch chính

Trong ngân hàng, một giao dịch chính có thể phát sinh thêm phí dịch vụ và thuế trên phí. Khi khách hàng chuyển tiền, rút tiền, thanh toán thẻ, tất toán tiền gửi hoặc trả nợ, số tiền khách hàng nhìn thấy trên lệnh có thể khác tổng số tiền thực tế bị ghi Nợ. Muốn giải thích đúng số dư, ngân hàng phải tách số tiền giao dịch chính, phí, thuế, khoản giữ và các khoản điều chỉnh liên quan.

Ví dụ, khách hàng chuyển 1.000.000 đồng và chịu phí 5.000 đồng. Người thụ hưởng có thể nhận đủ 1.000.000 đồng, trong khi tài khoản nguồn bị ghi Nợ 1.005.000 đồng. Nếu dịch vụ có thuế trên phí, tổng ghi Nợ còn bao gồm khoản thuế được tính theo phân loại và mức thuế có hiệu lực. Không được cộng phí vào tiền chuyển của người thụ hưởng nếu thỏa thuận quy định người gửi chịu phí riêng.

Khi phân tích biến động số dư, cần phân biệt:

- **Số tiền giao dịch chính:** giá trị chuyển, rút, thanh toán, gửi, tất toán hoặc trả nợ theo chỉ thị/hợp đồng.
- **Phí dịch vụ:** khoản thu của ngân hàng hoặc khoản phí của bên thứ ba được thu theo thỏa thuận.
- **Thuế trên phí:** khoản thuế được tính theo bản chất dịch vụ và quy định có hiệu lực; có dịch vụ không chịu thuế hoặc có cách xử lý khác.
- **Tổng nghĩa vụ của khách hàng:** số tiền giao dịch chính cộng phí, thuế và các khoản khác mà khách hàng phải chịu.
- **Số tiền thực nhận:** số tiền được ghi Có cho người thụ hưởng hoặc tài khoản đích sau khi áp dụng quy tắc phân bổ phí.

Một giao dịch có thể tạo nhiều dòng bút toán nhưng chỉ là một nghĩa vụ nghiệp vụ. Ngược lại, hai lệnh hợp lệ có mã chỉ thị khác nhau có thể tạo hai nghĩa vụ và hai lần thu phí dù cùng số tiền, cùng tài khoản nguồn và cùng người thụ hưởng.

## 1. Các loại số dư cần theo dõi

### 1.1. Số dư sổ cái

Số dư sổ cái (ledger balance) là số dư được hình thành từ các bút toán đã hạch toán vào sổ phụ tài khoản và sổ cái. Khi phí được thu bằng một bút toán ghi Nợ đã hoàn tất, số dư sổ cái giảm theo tổng số tiền đã ghi Nợ, không chỉ theo số tiền giao dịch chính.

Ví dụ, tài khoản có số dư sổ cái 2.000.000 đồng. Khách hàng chuyển 1.000.000 đồng và chịu phí 5.000 đồng. Sau khi hạch toán đủ cả hai khoản, số dư sổ cái còn 995.000 đồng. Nếu phí được thu bằng một bút toán riêng nhưng cùng thời điểm xử lý, kết quả cuối cùng vẫn phải phản ánh tổng giảm 1.005.000 đồng.

### 1.2. Số dư khả dụng

Số dư khả dụng (available balance) là số tiền khách hàng được phép sử dụng tại thời điểm tra cứu sau khi xét khoản giữ, nghĩa vụ ghi Nợ đang chờ, hạn chế và hạn mức được phép. Số dư khả dụng có thể thấp hơn số dư sổ cái.

Một cách diễn giải thường dùng cho tài khoản thanh toán là:

`Số dư khả dụng = Số dư sổ cái - Khoản giữ chưa nằm trong nghĩa vụ ghi Nợ - Nghĩa vụ ghi Nợ đang chờ chưa được giữ + Hạn mức thấu chi còn khả dụng + Khoản ghi Có đang chờ được phép sử dụng`

Cần loại trừ các khoản đã được tính ở thành phần khác. Nếu khoản ghi Nợ đang chờ đã được bao phủ bằng khoản giữ, không trừ thêm lần nữa. Khi bút toán ghi Nợ được hạch toán, khoản giữ/nghĩa vụ chờ phải được giải phóng hoặc chuyển đổi đồng thời. Khoản ghi Có đang chờ chỉ được cộng nếu chính sách sản phẩm cho phép sử dụng trước khi quyết toán.

### 1.3. Khoản giữ hoặc tiền phong tỏa

Khoản giữ (hold) là phần tiền được dành riêng cho một giao dịch hoặc nghĩa vụ chưa hoàn tất. Tiền giữ làm giảm số dư khả dụng nhưng chưa nhất thiết làm giảm số dư sổ cái. Phong tỏa theo quyết định pháp lý hoặc kiểm soát rủi ro có thể có phạm vi và thời hạn khác với khoản giữ giao dịch thông thường.

Khoản giữ phải liên kết với mã giao dịch, số tiền, loại tiền, lý do, thời điểm tạo, thời hạn và điều kiện giải phóng. Khi phí được giữ cùng giao dịch chính, cần xác định khoản giữ gồm tiền chuyển và phí hay chỉ gồm một phần. Không được tạo khoản giữ mới cho cùng lệnh khi kênh gửi lại yêu cầu.

### 1.4. Giao dịch ghi Nợ/Ghi Có đang chờ

Giao dịch đang chờ là nghĩa vụ đã được tiếp nhận hoặc chấp nhận nhưng chưa hoàn tất hạch toán hoặc quyết toán. Cần phân biệt lệnh đang chờ phê duyệt, khoản đã giữ, khoản đã ghi Nợ nhưng chờ phản hồi thanh toán và khoản ghi Có đang chờ xác nhận.

Trạng thái “đang chờ” không có nghĩa mọi khoản đều phải trừ khỏi số dư khả dụng theo cùng cách. Nếu đã giữ tiền, không trừ thêm như một nghĩa vụ ghi Nợ chưa giữ. Nếu đã hạch toán, số tiền đã nằm trong số dư sổ cái và không được tiếp tục trừ như khoản chờ.

### 1.5. Số dư theo sản phẩm

Một khách hàng có thể đồng thời có số dư tài khoản thanh toán, tiền gửi có kỳ hạn, dư nợ vay, lãi phải trả, phí phải thu và hạn mức tín dụng. Các số dư này có bản chất khác nhau, không được cộng gộp thành một số dư khả dụng duy nhất.

| Sản phẩm/đại lượng | Ý nghĩa | Khi thu phí cùng giao dịch chính |
|---|---|---|
| Tài khoản thanh toán | Tiền gửi không kỳ hạn khách hàng có thể sử dụng theo điều kiện tài khoản. | Ghi Nợ tổng nghĩa vụ gồm tiền giao dịch, phí và thuế mà khách hàng chịu. |
| Tiền gửi có kỳ hạn | Khoản gốc gửi và lãi tích lũy theo hợp đồng. | Phí tất toán hoặc dịch vụ được khấu trừ theo điều khoản; không tự ý thay đổi gốc/lãi ngoài quy tắc. |
| Dư nợ gốc khoản vay | Nghĩa vụ hoàn trả vốn của khách hàng. | Tiền trả nợ được phân bổ vào gốc, lãi, phí theo hợp đồng; phí không mặc nhiên làm giảm dư nợ gốc. |
| Lãi phải thu/lãi phải trả | Khoản lãi tích lũy hoặc đến hạn. | Phân biệt tiền trả lãi với phí xử lý/thu nợ; hạch toán theo tài khoản riêng. |
| Hạn mức thấu chi | Phần tín dụng cho phép tài khoản chi vượt số dư tiền gửi. | Phí chỉ làm giảm khả năng sử dụng hạn mức nếu khoản thu được phép sử dụng thấu chi và được tính vào nghĩa vụ. |
| Hạn mức thẻ | Giới hạn chi tiêu còn lại của thẻ. | Giao dịch thẻ và phí có thể cùng sử dụng hạn mức; khoản cấp phép giữ chỗ phải được giải phóng/chuyển đổi khi quyết toán. |
| Khoản phải thu phí | Phí đã phát sinh nhưng chưa thu tiền. | Khi thu tiền, tất toán khoản phải thu; không ghi nhận doanh thu lần thứ hai cho cùng dịch vụ. |

## 2. Phí được thu cùng giao dịch chính theo cách nào

“Thu cùng giao dịch” mô tả quan hệ nghiệp vụ giữa phí và dịch vụ chính. Về kế toán, ngân hàng có thể ghi một bút toán tổng hợp hoặc nhiều dòng bút toán riêng trong cùng một lần xử lý. Dù chọn cách nào, hệ thống vẫn phải truy vết được từng cấu phần.

| Cách thu | Mô tả | Tác động đến số dư |
|---|---|---|
| Thu gộp trong tổng ghi Nợ | Một giao dịch ghi Nợ tổng tiền chuyển/rút/thanh toán cộng phí và thuế. | Số dư giảm theo tổng nghĩa vụ; chứng từ phải tách rõ các cấu phần. |
| Thu bằng dòng ghi Nợ riêng | Giao dịch chính và phí có hai dòng ghi Nợ nhưng cùng liên kết với một yêu cầu. | Tổng giảm vẫn bằng giao dịch chính cộng phí/thuế; cần bảo đảm cả hai dòng cùng thành công hoặc xử lý nhất quán. |
| Giữ tiền trước, hạch toán sau | Ngân hàng giữ tổng tiền dự kiến, sau đó ghi sổ khi đủ điều kiện. | Số dư sổ cái chưa đổi khi chỉ giữ; số dư khả dụng giảm theo khoản giữ. |
| Thu từ tài khoản khác | Tiền giao dịch chính trừ từ tài khoản nguồn, phí trừ từ tài khoản thu phí đã đăng ký. | Mỗi tài khoản có biến động riêng; phải kiểm tra quyền và số dư của cả hai. |
| Khấu trừ vào số tiền nhận | Phí được trừ khỏi số tiền đến người thụ hưởng theo thỏa thuận. | Số tiền ghi Có thực tế thấp hơn số tiền gốc chuyển; phải thể hiện rõ phí do người nhận chịu. |
| Ghi nhận phải thu | Dịch vụ đã phát sinh nhưng chưa thu được phí ngay. | Số dư tài khoản khách hàng chưa giảm; khoản phải thu phí được theo dõi riêng và thu sau theo hợp đồng. |

Không được chỉ dựa vào việc hai dòng bút toán có cùng thời điểm để kết luận chúng là một giao dịch. Mỗi khoản phí cần có mã phí, mã giao dịch gốc, bên chịu phí, cơ sở tính và trạng thái thu. Nếu thu phí qua tài khoản khác, phải có liên kết giữa giao dịch chính và giao dịch thu phí.

## 3. Xác định tổng số tiền ghi Nợ và số tiền thực nhận

Với giao dịch mà người gửi chịu phí:

`Tổng ghi Nợ tài khoản nguồn = Số tiền giao dịch chính + Phí người gửi chịu + Thuế trên phí (nếu có) + Khoản thu khác hợp lệ`

`Số tiền người thụ hưởng nhận = Số tiền giao dịch chính - Khoản phí người nhận chịu - Khoản khấu trừ hợp lệ khác`

Hai công thức cần được áp dụng theo điều khoản sản phẩm và quy tắc của kênh. Nếu người gửi chịu toàn bộ phí, người thụ hưởng có thể nhận đủ số tiền giao dịch chính. Nếu người nhận chịu phí hoặc phí được chia sẻ, số tiền thực nhận có thể thấp hơn.

### 3.1. Ví dụ người gửi chịu phí

Khách hàng A có số dư sổ cái 2.000.000 đồng và số dư khả dụng 2.000.000 đồng. A chuyển 1.000.000 đồng cho B, phí là 5.000 đồng. Giả sử ví dụ này không phát sinh thuế trên phí và không có khoản thu khác.

| Thành phần | Số tiền |
|---|---:|
| Tiền chuyển cho B | 1.000.000 |
| Phí A chịu | 5.000 |
| Thuế | 0 |
| Tổng ghi Nợ A | 1.005.000 |
| Ghi Có B | 1.000.000 |

Sau khi hạch toán, số dư sổ cái A còn 995.000 đồng; số dư B tăng 1.000.000 đồng. Nếu trước đó ngân hàng giữ 1.005.000 đồng, khoản giữ được chuyển đổi khi ghi Nợ và không làm số dư khả dụng giảm thêm lần nữa.

### 3.2. Ví dụ có thuế trên phí

Giả sử phí trước thuế là 5.000 đồng và mã dịch vụ đã được xác nhận áp dụng thuế suất 10% tại ngày giao dịch. Thuế là 500 đồng; tổng ghi Nợ A là 1.005.500 đồng. Mức 10% chỉ là giả định minh họa phép tính, không phải mức thuế mặc định cho dịch vụ chuyển tiền.

Nếu dịch vụ thuộc diện không chịu thuế hoặc có cách xử lý khác, không tự tạo dòng thuế theo ví dụ này. Mã thuế, mức thuế, giá tính thuế và thời điểm áp dụng phải theo quy định hiện hành và cấu hình đã phê duyệt.

### 3.3. Phí do người nhận chịu

Giả sử lệnh chuyển 1.000.000 đồng quy định người nhận chịu phí 5.000 đồng và kênh thanh toán cho phép khấu trừ phí tại ngân hàng nhận. Ngân hàng gửi có thể ghi Nợ A 1.000.000 đồng; ngân hàng nhận ghi Có B 995.000 đồng và phân bổ 5.000 đồng phí theo quy tắc giữa các bên. Thực tế có thể có phí ngân hàng trung gian hoặc phí ngân hàng nhận riêng; cần thể hiện từng cấu phần, không suy diễn rằng mọi kênh đều trừ phí theo cách này.

## 4. Bút toán khi phí được thu cùng giao dịch chính

Các ví dụ sau dùng tên tài khoản kế toán mô tả. Tên và mã tài khoản thực tế phụ thuộc hệ thống tài khoản của ngân hàng; nguyên tắc là bút toán cân đối, phân tách tiền gửi khách hàng, nghĩa vụ thanh toán, doanh thu phí và thuế phải nộp.

### 4.1. Chuyển tiền nội bộ

A chuyển 1.000.000 đồng cho B, A chịu phí 5.000 đồng, không xét thuế trong ví dụ. Khi ghi sổ:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng A | 1.005.000 |  |
| Tiền gửi phải trả khách hàng B |  | 1.000.000 |
| Thu nhập phí dịch vụ |  | 5.000 |
| **Tổng** | **1.005.000** | **1.005.000** |

Tiền gửi khách hàng là khoản nợ phải trả của ngân hàng. Ghi Nợ tiền gửi A làm giảm nghĩa vụ phải trả A; ghi Có tiền gửi B làm tăng nghĩa vụ phải trả B; phần phí ghi Có doanh thu phí theo quy tắc kế toán. Nếu phí có thuế, phần thuế phải được ghi Có vào tài khoản thuế phải nộp hoặc tài khoản phù hợp, không gộp vào doanh thu phí.

### 4.2. Chuyển tiền liên ngân hàng

Khi A chuyển tiền ra ngân hàng khác và chịu phí, ngân hàng gửi có thể ghi:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng A | 1.005.000 |  |
| Phải trả thanh toán/liên ngân hàng |  | 1.000.000 |
| Thu nhập phí dịch vụ |  | 5.000 |
| **Tổng** | **1.005.000** | **1.005.000** |

Khi nghĩa vụ thanh toán được quyết toán, tài khoản phải trả thanh toán được tất toán với tài khoản tiền gửi thanh toán hoặc tài khoản đối ứng tương ứng. Nếu phí ngân hàng trung gian được thu sau, khoản phí đó cần được ghi nhận theo chứng từ và quy tắc của kênh, có thể làm phát sinh một dòng điều chỉnh riêng. Không tự ghi phí dự kiến thành phí thực tế nếu chưa có căn cứ.

### 4.3. Rút tiền mặt có thu phí

Khách hàng rút 2.000.000 đồng tại quầy và chịu phí 10.000 đồng. Nếu thu cùng một lần:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng | 2.010.000 |  |
| Tiền mặt tại quỹ |  | 2.000.000 |
| Thu nhập phí dịch vụ |  | 10.000 |
| **Tổng** | **2.010.000** | **2.010.000** |

Số dư tài khoản giảm 2.010.000 đồng, còn tiền mặt khách hàng nhận là 2.000.000 đồng. Biên nhận phải tách tiền mặt giao, phí và tổng ghi Nợ. Nếu phí thu từ tài khoản khác, phải ghi nhận đúng tài khoản chịu phí.

### 4.4. Thanh toán thẻ hoặc giao dịch có giữ chỗ

Khi khách hàng thanh toán 500.000 đồng và dự kiến chịu phí 5.000 đồng, ngân hàng/công ty thẻ có thể giữ 505.000 đồng theo quy tắc cấp phép. Trong giai đoạn chỉ giữ chỗ, số dư sổ cái chưa giảm; số dư khả dụng giảm 505.000 đồng. Khi giao dịch được quyết toán, khoản giữ được chuyển thành bút toán ghi Nợ và phí được ghi nhận theo dữ liệu quyết toán.

Nếu số tiền quyết toán khác số tiền giữ, hệ thống phải điều chỉnh khoản giữ: ghi Nợ đúng số thực tế và giải phóng phần thừa, hoặc xử lý phần chênh lệch theo quy tắc cho phép. Không giữ nguyên khoản giữ cũ sau khi đã ghi Nợ, vì sẽ làm giảm số dư khả dụng hai lần.

### 4.5. Trả nợ khoản vay có phí thu cùng kỳ

Giả sử khách hàng thanh toán kỳ nợ gồm 900.000 đồng gốc, 100.000 đồng lãi và 20.000 đồng phí thu nợ. Tổng ghi Nợ tài khoản thanh toán là 1.020.000 đồng. Bút toán minh họa:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng | 1.020.000 |  |
| Dư nợ gốc cho vay |  | 900.000 |
| Lãi phải thu/thu nhập lãi |  | 100.000 |
| Thu nhập phí dịch vụ |  | 20.000 |
| **Tổng** | **1.020.000** | **1.020.000** |

Dư nợ gốc giảm 900.000 đồng, không phải 1.020.000 đồng. Phần lãi và phí được phân bổ vào tài khoản riêng. Nếu hợp đồng quy định thứ tự thu khác hoặc có khoản quá hạn, ngân hàng phải áp dụng thứ tự đó; không mặc định thu phí trước hoặc thu gốc trước.

### 4.6. Tất toán tiền gửi có phí

Khi khách hàng tất toán khoản tiền gửi có kỳ hạn, ngân hàng xác định gốc, lãi được hưởng sau điều chỉnh (nếu tất toán trước hạn), phí tất toán nếu có và số tiền ròng chuyển vào tài khoản thanh toán. Ví dụ gốc 100.000.000 đồng, lãi sau điều chỉnh 300.000 đồng, phí 20.000 đồng, không xét thuế:

`Số tiền ghi Có tài khoản nhận = 100.000.000 + 300.000 - 20.000 = 100.280.000 đồng`

Phí phải được ghi nhận riêng; không được giảm số dư gốc tiền gửi trong quá trình tính toán mà không có bút toán/điều khoản phù hợp. Sao kê cần thể hiện gốc tất toán, lãi, phí và số tiền ròng khách hàng nhận.

## 5. Thu phí cùng giao dịch nhưng từ tài khoản khác

Một số sản phẩm cho phép khách hàng chọn tài khoản thu phí khác với tài khoản nguồn. Khi đó, ngân hàng phải kiểm tra quyền và số dư của cả hai tài khoản. Ví dụ:

- Tài khoản A1 chuyển 1.000.000 đồng cho B.
- Tài khoản A2 được đăng ký để thu phí 5.000 đồng.
- Lệnh chính chỉ được thực hiện nếu A1 đủ điều kiện ghi Nợ; phí chỉ được thu nếu A2 còn hiệu lực, thuộc quyền khách hàng và đủ số dư/hạn mức.

Nếu A1 đủ tiền nhưng A2 không đủ tiền, quy tắc sản phẩm phải quyết định giao dịch chính bị từ chối toàn bộ, được tiếp tục và ghi nhận khoản phải thu phí, hay dùng một phương thức thu phí dự phòng đã đăng ký. Không được tự động chuyển sang trừ phí từ A1 nếu khách hàng chưa chấp thuận hoặc hợp đồng không cho phép.

Khi thu phí từ tài khoản khác, sao kê A1 thể hiện tiền giao dịch chính; sao kê A2 thể hiện phí và thuế. Cả hai dòng phải liên kết với cùng mã giao dịch gốc để khách hàng và bộ phận đối soát hiểu đây là một dịch vụ có hai tài khoản chịu tiền.

## 6. Cách tính phí, thuế và làm tròn

Trước khi kiểm tra số dư, ngân hàng cần xác định chính xác số phí và thuế phải thu. Phí có thể là mức cố định, tỷ lệ phần trăm, bậc phí, phí tối thiểu/tối đa hoặc tổng hợp nhiều cấu phần.

| Cấu phần | Quy tắc cần lưu |
|---|---|
| Phí cố định | Số tiền, đồng tiền, sự kiện phát sinh và bên chịu phí. |
| Phí theo tỷ lệ | Cơ sở tính, tỷ lệ, mức tối thiểu, mức tối đa và thời điểm xác định giá trị. |
| Phí theo bậc | Ngưỡng từng bậc, cách cộng dồn hoặc áp dụng một bậc cho toàn bộ giá trị. |
| Thuế trên phí | Mã phân loại thuế, giá tính thuế, mức thuế và ngày hiệu lực. |
| Phí ngoại tệ | Đồng tiền tính phí, tỷ giá, nguồn tỷ giá, thời điểm và quy tắc làm tròn. |
| Miễn/giảm | Điều kiện khách hàng, chương trình, phê duyệt và thời hạn áp dụng. |
| Phí bên thứ ba | Bên cung cấp, chứng từ, số tiền thực tế và cách thu hộ/chi hộ. |

Nếu phí trước thuế là 10.000 đồng và dịch vụ được xác nhận chịu thuế theo mức 10% trong ví dụ minh họa, thuế là 1.000 đồng; tổng phí và thuế là 11.000 đồng. Mức thuế phải được xác nhận theo dịch vụ thực tế và quy định có hiệu lực. Không áp dụng một mã thuế chung cho mọi loại phí ngân hàng.

Quy tắc làm tròn cần được xác định ở cấp dòng phí, dòng thuế hay tổng giao dịch. Nếu thuế được tính trên từng khoản phí rồi cộng lại, kết quả có thể khác với cách cộng phí trước rồi tính thuế một lần. Hệ thống phải dùng một quy tắc đã được phê duyệt và thể hiện nhất quán trên bút toán, hóa đơn và sao kê.

## 7. Tác động đến số dư theo trạng thái giao dịch

| Trạng thái | Số dư sổ cái | Số dư khả dụng | Cách xử lý phí |
|---|---|---|---|
| Mới tiếp nhận | Không đổi. | Thường không đổi nếu chưa giữ tiền. | Chưa thu phí trừ khi sự kiện thu phí đã phát sinh hợp lệ theo hợp đồng. |
| Đang kiểm tra | Không đổi. | Có thể giảm nếu đã tạo khoản giữ theo chính sách. | Phí dự kiến phải được tính vào khoản giữ nếu khách hàng chịu và có thể thu cùng giao dịch. |
| Chờ phê duyệt | Không đổi nếu chưa hạch toán. | Giảm theo khoản giữ nếu đã giữ. | Không tạo thêm khoản giữ phí khi yêu cầu được gửi lại. |
| Đã giữ tiền | Không đổi. | Giảm theo tổng tiền giữ, gồm phí/thuế nếu quy tắc yêu cầu. | Phải gắn khoản giữ phí với giao dịch chính. |
| Đã hạch toán | Giảm theo tổng ghi Nợ thực tế. | Giảm tương ứng; khoản giữ được giải phóng/chuyển đổi. | Doanh thu phí và thuế phải được phân bổ đúng, không ghi trùng. |
| Đã gửi thanh toán/chờ quyết toán | Theo cách hạch toán của kênh; có thể đã giảm. | Phản ánh khoản đã ghi Nợ hoặc đang giữ, không trừ hai lần. | Không thu lại phí chỉ vì chưa có phản hồi cuối cùng. |
| Bị từ chối trước hạch toán | Không đổi. | Khoản giữ được giải phóng nếu không còn nghĩa vụ. | Không thu phí nếu sự kiện tính phí chưa phát sinh, trừ khi hợp đồng cho phép thu phí xử lý riêng. |
| Hủy sau khi đã hạch toán | Không tự tăng lại. | Chỉ tăng khi có bút toán hoàn/đảo hợp lệ. | Hoàn phí và điều chỉnh thuế/chứng từ theo quy định. |
| Hoàn trả một phần | Tăng/giảm theo bút toán hoàn thực tế. | Cập nhật theo khoản hoàn và các khoản còn giữ. | Xác định phần phí được hoàn và phần dịch vụ đã cung cấp. |

Không được thay đổi số dư sổ cái chỉ bằng cách đổi trạng thái giao dịch. Mọi khoản thu hoặc hoàn sau hạch toán phải có bút toán mới, tham chiếu giao dịch gốc và lưu dấu vết.

## 8. Số dư khả dụng và điều kiện đủ tiền khi thu phí cùng lúc

Trước khi thực hiện giao dịch, ngân hàng cần kiểm tra tổng nghĩa vụ mà khách hàng chịu. Nếu người gửi chịu phí và thuế, số tiền cần kiểm tra thường là tiền chuyển cộng phí và thuế, không chỉ là tiền chuyển.

Ví dụ, A có số dư sổ cái 1.000.000 đồng, không có hạn mức thấu chi. A muốn chuyển 995.000 đồng, phí 5.000 đồng và không có thuế. Tổng ghi Nợ là 1.000.000 đồng, nên giao dịch có thể đủ tiền nếu không có khoản giữ hoặc nghĩa vụ đang chờ. Nếu A chuyển 1.000.000 đồng và phí 5.000 đồng, tổng nghĩa vụ là 1.005.000 đồng; giao dịch phải bị từ chối hoặc xử lý theo phương thức thu phí được hợp đồng cho phép.

Nếu tài khoản có khoản giữ 100.000 đồng, số dư khả dụng còn 900.000 đồng dù số dư sổ cái là 1.000.000 đồng. Một lệnh chuyển 895.000 đồng kèm phí 5.000 đồng có thể vừa đủ; lệnh 900.000 đồng cộng phí sẽ vượt khả năng chi trả. Không được chỉ so sánh tiền chuyển với số dư sổ cái rồi bỏ qua phí.

Với tài khoản thấu chi, phần hạn mức còn khả dụng chỉ được cộng khi hạn mức đã được phê duyệt, có hiệu lực và cho phép chi trả khoản phí đó. Nếu hạn mức dự kiến hoặc đang chờ phê duyệt, không được cộng vào số dư khả dụng.

## 9. Miễn phí, thu phí thất bại và hoàn phí

### 9.1. Miễn phí hoặc giảm phí

Nếu khách hàng đủ điều kiện miễn phí, hệ thống phải áp dụng trước khi tính tổng nghĩa vụ. Không tạo dòng ghi Nợ phí rồi hoàn ngay chỉ để mô phỏng miễn phí, trừ khi quy trình sản phẩm quy định rõ. Nếu giảm phí theo chương trình, lưu mức phí gốc, mức giảm, phí thực thu, thuế tương ứng và căn cứ áp dụng.

### 9.2. Giao dịch chính thành công nhưng thu phí thất bại

Nếu quy trình cho phép giao dịch chính hoàn tất khi phí không thu được, ngân hàng phải ghi nhận khoản phải thu phí hoặc cơ chế thu sau được phê duyệt. Nếu không cho phép tách rời, giao dịch chính phải thất bại toàn bộ trước khi hạch toán. Không để trạng thái giao dịch hiển thị thành công nhưng không rõ phí đã thu, còn phải thu hay được miễn.

### 9.3. Phí thu thành công nhưng giao dịch chính thất bại

Nếu phí đã bị ghi Nợ nhưng giao dịch chính bị từ chối trước khi dịch vụ được cung cấp, ngân hàng phải xác định phí có được phép thu cho hoạt động xử lý đã thực hiện hay không. Nếu không đủ căn cứ, hoàn phí và điều chỉnh chứng từ. Không giữ lại phí chỉ vì đã có bút toán nếu điều khoản không cho phép.

### 9.4. Hoàn phí hoặc đảo phí

Hoàn phí phải liên kết với khoản thu gốc, số tiền, mã phí, thuế, lý do, người phê duyệt và chứng từ điều chỉnh. Nếu chỉ hoàn một phần, cần tính đúng phần phí và thuế được điều chỉnh. Không xóa bút toán gốc hoặc sửa sao kê lịch sử.

## 10. Phân biệt gửi lại cùng lệnh với hai giao dịch hợp lệ

Đây là kiểm soát quan trọng để tránh ghi Nợ và thu phí trùng. Khi kênh timeout, người dùng có thể gửi lại cùng yêu cầu dù giao dịch đầu tiên đã được tiếp nhận hoặc hạch toán.

### 10.1. Gửi lại cùng một lệnh

Nếu cùng khóa nhận diện yêu cầu và cùng nội dung lệnh được gửi lại, ngân hàng phải trả về mã giao dịch và trạng thái đã có. Chỉ có một giao dịch tài chính, một lần giữ tiền, một lần ghi Nợ và một lần thu phí cho cùng sự kiện dịch vụ. Nếu cùng khóa nhưng nội dung khác, hệ thống phải từ chối xung đột hoặc yêu cầu tạo lệnh mới.

### 10.2. Hai lệnh độc lập

Hai lệnh có mã chỉ thị khác nhau là hai yêu cầu riêng biệt, dù cùng tài khoản nguồn, số tiền và người thụ hưởng. Nếu cả hai được khách hàng xác nhận và đáp ứng điều kiện, ngân hàng có thể thực hiện hai lần và thu phí cho từng dịch vụ. Mỗi lệnh phải được kiểm tra số dư khả dụng, hạn mức và quyền phê duyệt tại thời điểm xử lý.

Ví dụ, tài khoản A có số dư khả dụng 3.000.000 đồng. A chủ động tạo hai lệnh riêng, mỗi lệnh chuyển 1.000.000 đồng và phí 5.000 đồng. Nếu không có hạn chế khác, tổng ghi Nợ là 2.010.000 đồng và số dư còn 990.000 đồng. Nếu lệnh thứ nhất được gửi lại ba lần với cùng khóa, tổng ghi Nợ vẫn chỉ là 1.005.000 đồng cho lệnh đó.

Không dùng riêng tổ hợp tài khoản, số tiền và người thụ hưởng để kết luận hai yêu cầu trùng. Phải dựa vào khóa nhận diện hoặc mã chỉ thị đã được quy định cho kênh.

## 11. Đối soát số dư, phí và giao dịch cuối ngày

Đối soát cần xác nhận số tiền chính, phí, thuế, bút toán và số dư cùng phản ánh một kết quả. Các nhóm dữ liệu tối thiểu:

| Nhóm đối chiếu | Nội dung cần khớp |
|---|---|
| Lệnh và giao dịch | Mã lệnh, mã giao dịch, tài khoản nguồn/đích, số tiền chính, đồng tiền và trạng thái. |
| Giao dịch và biểu phí | Mã phí, bên chịu phí, công thức, mức phí, miễn giảm và phiên bản có hiệu lực. |
| Phí và thuế | Phân loại thuế, giá tính thuế, mức thuế, tiền thuế và thời điểm áp dụng. |
| Giao dịch và sổ phụ | Tổng ghi Nợ, số tiền thực nhận, ngày hạch toán, số dư trước/sau và khoản giữ. |
| Sổ phụ và sổ cái | Tổng bút toán Nợ bằng Có; doanh thu phí, thuế phải nộp và tài khoản trung gian được phân loại đúng. |
| Giao dịch và hệ thống thanh toán | Mã tham chiếu, thông điệp gửi/nhận, trạng thái quyết toán và khoản trả lại. |
| Phí và hóa đơn/chứng từ | Mã giao dịch, mã phí, giá trước thuế, thuế, tổng tiền, mã hóa đơn và trạng thái phát hành. |
| Hoàn phí và điều chỉnh | Mã giao dịch gốc, lý do, phê duyệt, bút toán đối ứng và chứng từ điều chỉnh. |

Các sai lệch thường gặp:

- Số dư khách hàng bị trừ đúng tiền chuyển nhưng thiếu phí: kiểm tra cấu hình thu phí, tài khoản thu phí và khoản phải thu.
- Phí bị thu hai lần cho cùng mã yêu cầu: đối chiếu khóa nhận diện, bút toán và sự kiện thu phí; tạo hoàn/đảo có liên kết nếu xác định thu trùng.
- Phí đã thu nhưng không có doanh thu hoặc thuế tương ứng: kiểm tra bút toán phân bổ và mã thuế.
- Doanh thu phí đã ghi nhưng tài khoản khách hàng chưa bị trừ: kiểm tra khoản phải thu và trạng thái thu tiền.
- Giao dịch đã ghi Nợ nhưng chưa có phản hồi quyết toán: tra cứu mã tham chiếu, không gửi lệnh thay thế hoặc thu phí lần hai.
- Khoản giữ còn tồn tại sau khi bút toán đã ghi Nợ: giải phóng/chuyển đổi khoản giữ theo quy tắc để tránh giảm số dư khả dụng hai lần.
- Tiền người thụ hưởng nhận khác số tiền lệnh: xác định phí người nhận chịu, phí ngân hàng trung gian, phí chia sẻ hoặc khoản trả lại.
- Số dư sau giao dịch không khớp tổng ghi Nợ: kiểm tra thứ tự hạch toán, giao dịch đồng thời, làm tròn và bút toán điều chỉnh.

Giao dịch chưa rõ kết quả cần có tuổi tồn đọng, trạng thái tiền, khoản phí đã thu/chưa thu, mã tham chiếu, người phụ trách và bước tra cứu tiếp theo. Không tự động hoàn tiền hoặc giải phóng khoản giữ khi chưa xác định nghĩa vụ thanh toán đã phát sinh hay chưa.

## 12. Yêu cầu khi tải giao dịch cao

Khi có nhiều lệnh cùng ghi Nợ một tài khoản, hệ thống phải bảo đảm cả tiền giao dịch chính và phí được kiểm tra trong cùng quy tắc khả năng chi trả. Hai giao dịch không được cùng đọc một số dư cũ rồi cùng ghi Nợ vượt số dư khả dụng.

**Độ trễ:** đo riêng thời gian tiếp nhận, tính phí/thuế, kiểm tra tổng nghĩa vụ, giữ tiền, hạch toán và trả trạng thái. Có thể đặt mục tiêu tham khảo cho giao dịch nội bộ là p95 phản hồi trong 2 giây và p99 trong 5 giây ở tải thiết kế; SLA chính thức phải được chốt theo kênh và loại giao dịch. Giao dịch liên ngân hàng cần tách thời gian phản hồi nội bộ khỏi thời gian quyết toán của hệ thống bên ngoài.

**Tính đúng số dư:** tổng khoản giữ và nghĩa vụ ghi Nợ chưa hạch toán không được vượt số dư khả dụng cộng hạn mức hợp lệ. Khi phí được thu cùng giao dịch, tổng nghĩa vụ phải bao gồm phí và thuế khách hàng chịu. Một khoản giữ đã được chuyển thành bút toán không được trừ thêm trong phép tính số dư khả dụng.

**Tính đúng phí và thuế:** mỗi lệnh có một sự kiện thu phí duy nhất cho cùng dịch vụ. Gửi lại cùng khóa không tạo thêm phí, thuế hoặc hóa đơn. Hai lệnh độc lập được xử lý và thu phí riêng khi đáp ứng điều kiện.

**Xử lý timeout:** nếu ngân hàng đã tiếp nhận hoặc hạch toán nhưng kênh chưa nhận phản hồi, trả trạng thái đang xử lý/chờ xác nhận với cùng mã giao dịch. Không coi timeout là thất bại; không gửi lệnh mới để thay thế. Khi kết nối phục hồi, tra cứu và đối soát giao dịch, khoản giữ, bút toán, phí, thuế và kết quả thanh toán.

**Đối soát sau tải cao:** báo cáo cần nêu số lượng và giá trị giao dịch chờ, phí chờ thu, khoản giữ còn tồn, giao dịch bị gửi lại, giao dịch trùng bị chặn và chênh lệch giữa sổ phụ, sổ cái, hệ thống thanh toán và hóa đơn. Mọi điều chỉnh phải có tham chiếu và phê duyệt.

## 13. Ví dụ tổng hợp từ tiếp nhận đến xác nhận

Khách hàng A có số dư sổ cái và số dư khả dụng 2.000.000 đồng. A tạo lệnh chuyển nội bộ 1.000.000 đồng cho B, phí 5.000 đồng, không xét thuế trong ví dụ.

1. **Tiếp nhận:** ngân hàng cấp mã giao dịch, lưu khóa nhận diện, tài khoản nguồn/đích, số tiền chuyển và mã phí.
2. **Kiểm tra:** tài khoản A được phép ghi Nợ; người gửi có quyền; hạn mức đáp ứng; tổng nghĩa vụ là 1.005.000 đồng.
3. **Giữ tiền:** nếu quy trình yêu cầu, ngân hàng giữ 1.005.000 đồng. Số dư sổ cái vẫn là 2.000.000 đồng; số dư khả dụng còn 995.000 đồng.
4. **Hạch toán:** ghi Nợ tiền gửi A 1.005.000 đồng; ghi Có tiền gửi B 1.000.000 đồng; ghi Có thu nhập phí 5.000 đồng. Tổng Nợ bằng tổng Có.
5. **Cập nhật số dư:** số dư sổ cái A còn 995.000 đồng; số dư khả dụng cũng còn 995.000 đồng nếu không có khoản giữ khác. Khoản giữ cho lệnh được giải phóng/chuyển đổi cùng lúc, không trừ thêm 1.005.000 đồng.
6. **Thông báo:** biên nhận thể hiện tiền chuyển 1.000.000 đồng, phí 5.000 đồng, tổng ghi Nợ 1.005.000 đồng, số dư sau giao dịch và mã tham chiếu.
7. **Gửi lại:** nếu A gửi lại cùng khóa do timeout, ngân hàng trả về mã giao dịch cũ và không tạo bút toán hoặc phí mới.
8. **Đối soát:** cuối ngày, đối chiếu lệnh, bút toán, phí, sao kê A, ghi Có B và trạng thái giao dịch. Nếu thiếu phản hồi, giữ trạng thái chờ và tra cứu mã tham chiếu.

Nếu A chủ động tạo lệnh thứ hai 1.000.000 đồng với mã mới, ngân hàng xem đó là giao dịch độc lập. Với số dư khả dụng còn 995.000 đồng, lệnh thứ hai không đủ tiền để chuyển 1.000.000 đồng cộng phí 5.000 đồng và phải bị từ chối hoặc xử lý theo cơ chế thu phí được phê duyệt.

## 14. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BAL-FEE-01 | Khách hàng chuyển tiền và chịu phí riêng. | Tổng ghi Nợ bằng tiền chuyển cộng phí và thuế hợp lệ; số tiền người thụ hưởng đúng theo bên chịu phí. |
| BAL-FEE-02 | Phí được thu cùng giao dịch bằng một bút toán tổng hợp. | Số dư giảm đúng tổng nghĩa vụ; chứng từ vẫn tách được tiền chính, phí và thuế. |
| BAL-FEE-03 | Phí được ghi thành dòng Nợ riêng nhưng liên kết giao dịch chính. | Tổng biến động số dư tương đương cách thu gộp; có thể truy vết cùng mã giao dịch gốc. |
| BAL-FEE-04 | Phí được giữ trước khi hạch toán. | Số dư sổ cái không đổi khi chỉ giữ; số dư khả dụng giảm theo tổng tiền giữ; khi hạch toán không trừ lần hai. |
| BAL-FEE-05 | Tài khoản có khoản giữ và nghĩa vụ ghi Nợ đang chờ. | Mỗi nghĩa vụ được tính đúng một lần trong số dư khả dụng; không trừ trùng khoản giữ. |
| BAL-FEE-06 | Tổng tiền chuyển và phí lớn hơn số dư khả dụng. | Giao dịch bị từ chối hoặc xử lý theo phương thức thu phí hợp đồng cho phép; không ghi Nợ vượt số dư/hạn mức. |
| BAL-FEE-07 | Tài khoản có thấu chi đang hiệu lực. | Chỉ phần hạn mức còn khả dụng và được phép dùng cho phí mới được tính vào khả năng chi trả. |
| BAL-FEE-08 | Phí được thu từ tài khoản khác tài khoản nguồn. | Kiểm tra quyền và số dư cả hai tài khoản; sao kê mỗi tài khoản thể hiện đúng phần bị ghi Nợ và cùng tham chiếu giao dịch. |
| BAL-FEE-09 | Trả nợ khoản vay gồm gốc, lãi và phí. | Tổng ghi Nợ khớp tổng thanh toán; dư nợ gốc giảm đúng phần phân bổ vào gốc, lãi và phí ghi nhận riêng. |
| BAL-FEE-10 | Tất toán tiền gửi có phí. | Gốc, lãi, phí và số tiền ròng được tính đúng hợp đồng; sao kê thể hiện rõ từng cấu phần. |
| BAL-FEE-11 | Dịch vụ có thuế trên phí. | Phí, thuế và tổng ghi Nợ khớp mã thuế/giá tính thuế có hiệu lực; không áp dụng thuế mặc định cho mọi phí. |
| BAL-FEE-12 | Khách hàng gửi lại cùng lệnh sau timeout. | Trả cùng mã giao dịch; chỉ một lần ghi Nợ, giữ tiền, sử dụng hạn mức và thu phí cho cùng dịch vụ. |
| BAL-FEE-13 | Khách hàng tạo hai lệnh hợp lệ có mã khác nhau. | Mỗi lệnh được kiểm tra độc lập; có thể thu hai lần phí nếu cả hai dịch vụ phát sinh hợp lệ và đủ số dư/hạn mức. |
| BAL-FEE-14 | Phí thu thành công nhưng giao dịch chính thất bại. | Xử lý hoàn phí/giữ lại phí theo hợp đồng và sự kiện dịch vụ; bút toán và chứng từ điều chỉnh có liên kết. |
| BAL-FEE-15 | Giao dịch đã hạch toán nhưng kết quả thanh toán chưa rõ. | Không ghi Nợ hoặc thu phí lần hai; giữ trạng thái chờ, tra cứu mã tham chiếu và đối soát trước khi hoàn tất. |
| BAL-FEE-16 | Nhiều giao dịch đồng thời cùng trừ tiền và phí. | Số dư khả dụng và hạn mức luôn chính xác; không có ghi Nợ vượt khả năng chi trả hoặc bút toán trùng. |
| BAL-FEE-17 | Đối soát cuối ngày giữa giao dịch, sổ phụ, sổ cái, phí và chứng từ. | Tổng Nợ bằng Có; số dư, doanh thu phí, thuế và hóa đơn khớp; sai lệch có người phụ trách và trạng thái xử lý. |
| BAL-FEE-18 | Kiểm tra độ trễ ở tải thiết kế. | Đạt p95/p99 đã thống nhất cho tiếp nhận, tính phí, kiểm tra số dư và phản hồi; giao dịch chưa rõ kết quả vẫn truy vết được. |

Khi nghiệm thu, phải kiểm tra số dư trước và sau giao dịch, số dư khả dụng, khoản giữ, hạn mức, tổng ghi Nợ, số tiền thực nhận, phí, thuế và bút toán. Chỉ kiểm tra thông báo thành công hoặc một dòng sao kê không đủ để xác nhận tính đúng của biến động số dư.

## 15. Thuật ngữ nghiệp vụ

- **Số dư sổ cái (ledger balance):** số dư hình thành từ các bút toán đã hạch toán.
- **Số dư khả dụng (available balance):** số tiền khách hàng có thể sử dụng sau khi xét khoản giữ, nghĩa vụ đang chờ và hạn mức được phép.
- **Khoản giữ (hold):** số tiền dành riêng cho nghĩa vụ đang chờ, thường làm giảm số dư khả dụng nhưng chưa làm giảm số dư sổ cái.
- **Tổng ghi Nợ:** tổng số tiền thực tế bị trừ khỏi tài khoản nguồn, gồm tiền giao dịch chính và các khoản phí/thuế khách hàng chịu.
- **Phí thu cùng giao dịch:** khoản phí gắn với sự kiện dịch vụ chính và được thu hoặc ghi nhận trong cùng quy trình nghiệp vụ.
- **Khoản phải thu phí:** phí đã phát sinh nhưng ngân hàng chưa thu được tiền.
- **Đảo/hoàn giao dịch:** bút toán mới đối ứng hoặc giao dịch hoàn trả có tham chiếu đến giao dịch gốc; không xóa lịch sử.
- **Khóa nhận diện yêu cầu:** mã dùng để nhận biết các lần gửi lại cùng chỉ thị và ngăn tạo thêm nghĩa vụ tài chính cho cùng lệnh.

Tên tài khoản kế toán, thời điểm thu phí, cách xử lý thuế và phương thức thu tiền cụ thể phải theo hợp đồng, biểu phí, chính sách kế toán và quy định hiện hành của ngân hàng. Nguyên tắc xuyên suốt là tổng ghi Nợ phải đúng với nghĩa vụ khách hàng chịu; số dư sổ cái và số dư khả dụng phải phản ánh đúng trạng thái; phí và thuế được phân bổ riêng; một lệnh gửi lại không tạo thêm khoản thu; và mọi giao dịch chưa rõ kết quả phải được tra cứu, đối soát trước khi kết luận.
