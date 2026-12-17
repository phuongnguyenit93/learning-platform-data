# Hạn mức thẻ theo loại giao dịch và kênh sử dụng

Hạn mức thẻ quy định số tiền tối đa hoặc tần suất tối đa mà chủ thẻ được phép sử dụng trong một giao dịch, một khoảng thời gian hoặc một nhóm giao dịch. Ngân hàng có thể áp dụng đồng thời hạn mức theo thẻ, tài khoản liên kết, loại giao dịch, kênh, quốc gia, đơn vị chấp nhận thẻ và tổng mức sử dụng. Một giao dịch chỉ được chấp nhận khi đáp ứng tất cả giới hạn có liên quan, thỏa điều kiện số dư hoặc hạn mức tín dụng còn khả dụng và vượt qua các kiểm soát khác.

Không nên xem một con số “hạn mức thẻ” là giới hạn duy nhất. Thẻ ghi nợ bị giới hạn bởi số dư khả dụng của tài khoản và các hạn mức giao dịch; thẻ tín dụng bị giới hạn bởi hạn mức tín dụng còn khả dụng, dư nợ đã ghi nhận, khoản cấp phép đang giữ và các hạn mức con. Hạn mức ATM, POS, thương mại điện tử, thanh toán không tiếp xúc và ứng tiền mặt có thể khác nhau dù cùng sử dụng một thẻ.

Bài viết tập trung vào nghiệp vụ ngân hàng: cách cấu hình và áp dụng hạn mức theo loại giao dịch/kênh, cách cộng dồn mức sử dụng, ảnh hưởng đến số dư và hạn mức còn lại, xử lý giao dịch đang giữ/chờ quyết toán, thay đổi hạn mức và các tình huống gửi lại lệnh. Các mức tiền trong ví dụ là giả định học tập; hạn mức thực tế phải theo sản phẩm, hợp đồng, quy định pháp luật, quy tắc tổ chức thẻ và chính sách quản trị rủi ro của ngân hàng.

## 1. Các khái niệm hạn mức cần phân biệt

### 1.1. Hạn mức mỗi giao dịch

Hạn mức mỗi giao dịch là số tiền tối đa được phép cho một lần thanh toán hoặc rút tiền. Ví dụ, thẻ có hạn mức rút ATM 8.000.000 đồng/lần. Một yêu cầu rút 9.000.000 đồng bị từ chối dù tổng hạn mức rút trong ngày và số dư tài khoản vẫn còn đủ.

### 1.2. Hạn mức theo ngày hoặc chu kỳ

Hạn mức theo ngày/chu kỳ là tổng số tiền hoặc số lần được phép trong một khoảng thời gian:

- Hạn mức ngày theo ngày lịch.
- Hạn mức theo ngày làm việc của ngân hàng.
- Hạn mức trong 24 giờ trượt kể từ thời điểm giao dịch.
- Hạn mức tuần/tháng hoặc chu kỳ sao kê.
- Hạn mức số lần giao dịch trong ngày, không chỉ tổng số tiền.

Thỏa thuận và cấu hình phải nêu rõ mốc bắt đầu/kết thúc chu kỳ, múi giờ, cách xử lý giao dịch sát thời điểm đổi ngày và việc giao dịch bị đảo có được khôi phục hạn mức hay không. “Hạn mức ngày” mà không có quy tắc xác định ngày có thể dẫn đến hai hệ thống tính khác nhau.

### 1.3. Hạn mức theo loại giao dịch

Một thẻ có thể có các hạn mức riêng cho:

- Thanh toán mua hàng tại POS.
- Thanh toán trực tuyến/e-commerce.
- Rút tiền mặt tại ATM.
- Ứng tiền mặt bằng thẻ tín dụng.
- Thanh toán định kỳ hoặc giao dịch do đơn vị bán hàng khởi tạo.
- Giao dịch đặt trước/giữ tiền như khách sạn, thuê xe hoặc trạm nhiên liệu.
- Giao dịch tại quầy hoặc giao dịch đặc thù theo sản phẩm.

Không đồng nhất rút tiền ATM bằng thẻ ghi nợ với ứng tiền mặt bằng thẻ tín dụng. Hai nghiệp vụ có bản chất, phí, lãi, hạn mức và cách tính dư nợ khác nhau.

### 1.4. Hạn mức theo kênh

Kênh mô tả cách thẻ được sử dụng hoặc cách giao dịch được xác thực, ví dụ:

| Kênh | Đặc điểm nghiệp vụ |
|---|---|
| ATM | Rút tiền mặt, truy vấn hoặc dịch vụ ATM; thường có giới hạn mỗi lần, ngày và số lần. |
| POS có mặt thẻ | Thanh toán tại thiết bị của đơn vị chấp nhận thẻ bằng chip, dải từ hoặc phương thức được hỗ trợ. |
| Contactless | Thanh toán không tiếp xúc; có thể có ngưỡng xác thực và giới hạn tích lũy riêng theo quy tắc áp dụng. |
| E-commerce | Thanh toán trực tuyến, thường không có mặt thẻ; có thể yêu cầu xác thực bổ sung. |
| Giao dịch qua ví/token | Thanh toán bằng thông tin thẻ được token hóa; cần xác định token có dùng chung hạn mức với thẻ gốc hay không. |
| Giao dịch định kỳ | Giao dịch theo ủy quyền trước hoặc do đơn vị bán hàng khởi tạo theo thỏa thuận. |
| Ứng tiền mặt | Rút tiền dựa trên hạn mức tiền mặt của thẻ tín dụng, thường có phí/lãi riêng. |

Một giao dịch có thể thuộc đồng thời một loại giao dịch và một kênh. Ví dụ thanh toán mua hàng trực tuyến bằng token trong ví vẫn là giao dịch mua hàng, được thực hiện qua kênh ví/token và có thể chịu cả hạn mức e-commerce lẫn hạn mức tổng mua hàng.

### 1.5. Hạn mức tổng hợp và hạn mức con

Hạn mức tổng hợp là trần bao phủ nhiều loại giao dịch hoặc kênh. Hạn mức con giới hạn một nhóm cụ thể bên trong trần tổng hợp.

Ví dụ, thẻ có hạn mức sử dụng trong ngày 40 triệu đồng, trong đó:

- ATM tối đa 20 triệu đồng/ngày.
- POS tối đa 20 triệu đồng/ngày.
- E-commerce tối đa 10 triệu đồng/ngày.
- Contactless tối đa 1 triệu đồng/lần và 5 triệu đồng/ngày, nhưng số tiền contactless được tính vào hạn mức POS và hạn mức tổng ngày, không cộng thêm ngoài các hạn mức đó.

Các giới hạn được áp dụng đồng thời. Một giao dịch có thể còn nằm trong hạn mức tổng nhưng vượt hạn mức con của kênh và vì vậy vẫn bị từ chối.

## 2. Hạn mức thẻ ghi nợ và thẻ tín dụng

### 2.1. Thẻ ghi nợ

Thẻ ghi nợ gắn với tài khoản thanh toán. Hạn mức thẻ không tạo thêm tiền trong tài khoản. Số tiền được phép sử dụng bị giới hạn bởi số dư khả dụng, hạn mức giao dịch, trạng thái tài khoản/thẻ và các hạn chế khác.

Số dư khả dụng có thể được mô tả khái quát:

\[
AvailableBalance = LedgerBalance - Holds - BlockedFunds - OtherReservedDebits
\]

Nếu sản phẩm có thấu chi, phần hạn mức thấu chi còn được phép sử dụng có thể được cộng theo quy tắc riêng. Không cộng hạn mức thấu chi vào số dư tiền gửi như thể đó là tiền của khách hàng.

Ví dụ, tài khoản có số dư sổ cái 30 triệu đồng, khoản giữ 4 triệu và phong tỏa 2 triệu. Số dư khả dụng là 24 triệu đồng. Dù hạn mức POS là 40 triệu/ngày, khách hàng không thể thanh toán một lần 25 triệu nếu không có thấu chi hợp lệ.

### 2.2. Thẻ tín dụng

Thẻ tín dụng sử dụng hạn mức tín dụng do ngân hàng cấp. Hạn mức còn khả dụng được xác định từ hạn mức được cấp sau khi trừ dư nợ và các khoản cấp phép/giữ tiền chưa được ghi sổ, cùng các khoản khác theo chính sách.

\[
AvailableCredit = CreditLimit - PostedOutstanding - PendingAuthorizations - OtherReservedAmounts
\]

Ví dụ, hạn mức tín dụng là 100 triệu đồng, dư nợ đã ghi sổ 35 triệu, giao dịch đang được cấp phép giữ 10 triệu và khoản phí/lãi phải tính vào hạn mức là 1 triệu. Hạn mức còn khả dụng theo giả định là 54 triệu đồng.

Hạn mức con theo mua hàng, e-commerce hoặc ứng tiền mặt không thay thế hạn mức tín dụng tổng. Một giao dịch phải đồng thời nằm trong hạn mức tín dụng còn khả dụng và các hạn mức con liên quan.

### 2.3. So sánh tác động số dư

| Nội dung | Thẻ ghi nợ | Thẻ tín dụng |
|---|---|---|
| Nguồn thanh toán | Số dư tài khoản liên kết, có thể gồm thấu chi được phép | Hạn mức tín dụng được cấp |
| Khi cấp phép | Thường tạo khoản giữ trên tài khoản; số dư khả dụng giảm | Giữ một phần hạn mức; hạn mức còn khả dụng giảm |
| Khi quyết toán | Ghi Nợ tài khoản tiền gửi | Ghi tăng dư nợ thẻ tín dụng |
| Khi hủy/đảo trước quyết toán | Giải phóng khoản giữ theo trạng thái | Giải phóng phần hạn mức đã giữ |
| Phí/thuế | Ghi Nợ theo quy tắc tài khoản và biểu phí | Có thể cộng vào dư nợ và sử dụng hạn mức theo hợp đồng |
| Ứng tiền mặt | Rút tiền từ tài khoản | Là giao dịch ứng tiền, chịu hạn mức/phí/lãi riêng |

## 3. Ma trận hạn mức theo sản phẩm, loại giao dịch và kênh

### 3.1. Các chiều cấu hình

Ngân hàng cần xác định hạn mức được áp dụng ở cấp nào:

- Cấp khách hàng: tổng hạn mức hoặc hạn chế chung theo hồ sơ.
- Cấp tài khoản: giới hạn gắn với tài khoản nguồn hoặc tài khoản tín dụng.
- Cấp thẻ: giới hạn riêng của từng thẻ vật lý/thẻ phụ.
- Cấp loại giao dịch: mua hàng, rút tiền, ứng tiền mặt, thanh toán định kỳ.
- Cấp kênh: ATM, POS, e-commerce, contactless, token/wallet.
- Cấp địa lý/đơn vị chấp nhận: nội địa/quốc tế, quốc gia, MCC hoặc nhóm đơn vị chấp nhận.
- Cấp thời gian: mỗi lần, ngày, tuần, tháng hoặc chu kỳ sao kê.

Nếu nhiều giới hạn cùng áp dụng, phải nêu quy tắc giao dịch phải đáp ứng tất cả giới hạn hay một giới hạn bao trùm. Mặc định nghiệp vụ an toàn là kiểm tra tất cả giới hạn có liên quan; không tự chọn giới hạn cao nhất để bỏ qua giới hạn con.

### 3.2. Ví dụ ma trận thẻ ghi nợ D-01

Các con số sau là giả định cho một thẻ ghi nợ VND:

| Loại giao dịch/kênh | Hạn mức mỗi lần | Hạn mức ngày | Quy tắc cộng dồn |
|---|---:|---:|---|
| Rút ATM | 8.000.000 | 20.000.000 | Tính vào hạn mức ATM và tổng ngày. |
| POS có mặt thẻ | 20.000.000 | 20.000.000 | Tính vào hạn mức POS và tổng ngày. |
| E-commerce | 10.000.000 | 10.000.000 | Tính vào hạn mức e-commerce và tổng ngày. |
| Contactless | 1.000.000 | 5.000.000 | Là tập con của POS; số tiền cũng tính vào POS và tổng ngày. |
| Tổng sử dụng trong ngày | – | 40.000.000 | Cộng ATM, POS, e-commerce; contactless không cộng lần thứ hai. |

Nếu khách hàng đã rút ATM 8 triệu, mua POS 12 triệu (trong đó 1 triệu contactless) và mua online 4 triệu, mức sử dụng ngày là 24 triệu; POS đã dùng 12 triệu, e-commerce 4 triệu, ATM 8 triệu. Giao dịch mới cần được kiểm tra trên các giới hạn còn lại tương ứng.

### 3.3. Ví dụ ma trận thẻ tín dụng C-02

Các con số sau là giả định cho một thẻ tín dụng có hạn mức 100 triệu đồng:

| Loại giao dịch/kênh | Hạn mức mỗi lần | Hạn mức ngày | Quy tắc |
|---|---:|---:|---|
| Mua hàng POS | 25.000.000 | 30.000.000 | Tính vào hạn mức mua hàng và hạn mức tín dụng tổng. |
| E-commerce | 15.000.000 | 20.000.000 | Đồng thời tính vào hạn mức mua hàng tổng. |
| Contactless | 1.000.000 | 5.000.000 | Tính trong hạn mức POS/mua hàng, không cộng ngoài. |
| Ứng tiền mặt ATM/quầy | 5.000.000 | 10.000.000 | Tính vào hạn mức ứng tiền mặt và hạn mức tín dụng tổng; phí/lãi theo hợp đồng. |
| Tổng mua hàng | – | 40.000.000 | Cộng POS và e-commerce, trong đó contactless là tập con POS. |
| Hạn mức tín dụng tổng | – | 100.000.000 | Bao phủ mua hàng, ứng tiền, phí/lãi và các khoản được tính vào hạn mức. |

Một giao dịch e-commerce 18 triệu đồng có thể bị từ chối vì vượt hạn mức mỗi lần 15 triệu dù hạn mức tín dụng tổng còn đủ. Một giao dịch ứng tiền mặt 6 triệu cũng bị từ chối nếu vượt giới hạn 5 triệu/lần dù tổng hạn mức còn khả dụng.

### 3.4. Hạn mức dùng chung giữa thẻ chính và thẻ phụ

Nếu thẻ chính và thẻ phụ dùng chung một tài khoản hoặc một hạn mức tín dụng, thỏa thuận phải xác định hạn mức dùng chung và hạn mức riêng từng thẻ. Ví dụ hạn mức tín dụng tổng 100 triệu, thẻ chính có hạn mức chi tiêu riêng 70 triệu và thẻ phụ 30 triệu. Tổng sử dụng của hai thẻ không được vượt 100 triệu; việc thẻ phụ còn 20 triệu không có nghĩa được sử dụng nếu hạn mức tổng đã hết.

Nếu thẻ phụ có hạn mức riêng nhưng không dùng chung hạn mức theo ngày, cần nêu rõ. Không mặc định thẻ phụ có hạn mức ngày riêng hoàn toàn; có thể vừa có giới hạn riêng của thẻ vừa có trần chung theo chủ tài khoản.

## 4. Quy tắc áp dụng nhiều hạn mức cùng lúc

### 4.1. Các điều kiện phải kiểm tra

Khi nhận một yêu cầu cấp phép, ngân hàng cần xác định tối thiểu:

1. Thẻ và tài khoản liên kết có hoạt động, chưa hết hạn, chưa khóa hoặc phong tỏa không.
2. Giao dịch thuộc loại nào: mua hàng, rút tiền, ứng tiền mặt, định kỳ hay loại khác.
3. Kênh thực hiện là ATM, POS, e-commerce, contactless, token/wallet hay kênh khác.
4. Quốc gia, đồng tiền, MCC và thông tin đơn vị chấp nhận có chịu giới hạn riêng không.
5. Số tiền có vượt hạn mức mỗi lần không.
6. Tổng mức sử dụng trong cửa sổ thời gian có vượt hạn mức ngày/tuần/tháng không.
7. Hạn mức tổng hợp và hạn mức con còn đủ không.
8. Số dư khả dụng hoặc hạn mức tín dụng còn khả dụng có đủ không.
9. Có quy tắc xác thực, kiểm soát rủi ro hoặc phê duyệt bổ sung nào cần áp dụng không.

Giao dịch chỉ được chấp nhận khi tất cả điều kiện bắt buộc đều đạt. Nếu một giới hạn bị vượt, ngân hàng trả mã từ chối phù hợp và không tạo khoản giữ/ghi Nợ như một giao dịch thành công. Nếu giao dịch đã được cấp phép một phần theo sản phẩm, phải thể hiện rõ số tiền được chấp nhận và số tiền còn lại bị từ chối.

### 4.2. Hạn mức còn lại được tính theo số tiền nào?

Thỏa thuận cần quy định giao dịch được tính vào hạn mức tại thời điểm cấp phép, quyết toán hay cả hai theo cách thay thế. Thông thường, khoản cấp phép được tính/dành ngay để ngăn khách hàng dùng cùng một phần hạn mức cho giao dịch khác; khi quyết toán, khoản giữ được thay bằng số tiền thực ghi sổ, không cộng thêm lần nữa.

Ví dụ, thẻ có hạn mức POS ngày 20 triệu. Giao dịch A được cấp phép 12 triệu nhưng chưa quyết toán. Hạn mức POS còn lại là 8 triệu theo quy tắc tính khoản cấp phép. Khi giao dịch A quyết toán đúng 12 triệu, tổng sử dụng vẫn là 12 triệu, không thành 24 triệu. Nếu giao dịch A bị hủy và khoản giữ được giải phóng, phần hạn mức được khôi phục theo chính sách và trạng thái thực tế.

### 4.3. Giao dịch đảo, hủy và hoàn tiền

Không phải mọi khoản hoàn đều khôi phục hạn mức như nhau:

- Hủy cấp phép trước quyết toán: giải phóng khoản giữ và khôi phục phần hạn mức đã dành.
- Đảo giao dịch sau khi đã ghi sổ: tạo bút toán đảo/điều chỉnh theo quy tắc; hạn mức được khôi phục theo thời điểm và số tiền được đảo.
- Hoàn tiền từ đơn vị chấp nhận sau quyết toán: ghi Có/giảm dư nợ hoặc tăng số dư theo sản phẩm; hạn mức có thể được khôi phục khi khoản hoàn được ghi nhận.
- Hoàn một phần: chỉ khôi phục phần hạn mức tương ứng với số tiền hoàn hợp lệ.
- Giao dịch đang tra soát: không tự khôi phục hạn mức trước khi có căn cứ, trừ khi chính sách cho phép giải phóng khoản giữ sau thời hạn nhất định.

## 5. Cách cộng dồn và xác định chu kỳ hạn mức

### 5.1. Cửa sổ ngày lịch và 24 giờ trượt

Hai cách tính có kết quả khác nhau:

| Cách tính | Ví dụ | Hệ quả |
|---|---|---|
| Ngày lịch | Từ 00:00 đến 23:59:59 theo múi giờ được quy định | Hạn mức được làm mới khi sang ngày mới. |
| 24 giờ trượt | Tính tổng giao dịch trong 24 giờ trước thời điểm hiện tại | Giao dịch cũ chỉ rời cửa sổ khi đủ 24 giờ. |
| Chu kỳ sao kê | Từ ngày bắt đầu đến ngày kết thúc kỳ sao kê | Mức sử dụng có thể không trùng tháng dương lịch. |

Thỏa thuận phải xác định múi giờ và cách xử lý khi thẻ được sử dụng ở quốc gia khác. Không cộng giao dịch theo giờ địa phương của ATM trong khi tính hạn mức theo giờ Việt Nam nếu quy tắc chưa nêu rõ.

### 5.2. Giao dịch đang chờ và giao dịch đã quyết toán

Để tránh dùng trùng hạn mức, ngân hàng thường cần tính các khoản cấp phép còn hiệu lực và các giao dịch đã ghi nhận trong cùng chu kỳ. Khi giao dịch chuyển từ trạng thái chờ sang quyết toán, khoản cấp phép phải được thay thế bằng số tiền thực quyết toán. Không cộng cả hai.

Nếu số tiền quyết toán khác số tiền cấp phép, thỏa thuận phải quy định cách xử lý phần chênh lệch, ví dụ tiền tip, khách sạn, thuê xe hoặc trạm nhiên liệu. Có thể cần cấp phép bổ sung, giữ thêm hoặc điều chỉnh hạn mức đã sử dụng theo quy tắc của tổ chức thẻ và sản phẩm.

### 5.3. Số lần giao dịch và tần suất

Hạn mức có thể giới hạn cả số lần giao dịch để kiểm soát tần suất, kể cả khi tổng tiền còn thấp. Ví dụ, tối đa 10 lần rút ATM/ngày và tối đa 20 triệu đồng/ngày. Sau 10 lần rút, yêu cầu thứ 11 bị từ chối dù tổng số tiền rút mới là 5 triệu đồng.

Thỏa thuận cần làm rõ giao dịch bị từ chối có tính vào số lần hay không, giao dịch bị hủy/đảo có được khôi phục số lượt không và một lần cấp phép bị gửi lại có được tính là một hay nhiều lần. Retry cùng giao dịch không được làm tăng số lượt sử dụng hạn mức.

## 6. Hạn mức theo từng kênh và loại giao dịch

### 6.1. ATM và rút tiền mặt bằng thẻ ghi nợ

Hạn mức ATM có thể gồm:

- Số tiền tối đa mỗi lần rút.
- Tổng tiền rút trong ngày/chu kỳ.
- Số lần rút trong ngày.
- Hạn mức riêng theo ATM, quốc gia hoặc loại tiền nếu sản phẩm quy định.
- Số dư khả dụng và giới hạn tiền mặt mà ATM có thể chi.

Một yêu cầu rút 8 triệu có thể nằm trong hạn mức thẻ nhưng ATM chỉ còn tiền mặt 5 triệu. Khi đó cần phân biệt từ chối do hạn mức thẻ với từ chối do khả năng chi trả của ATM. Nếu ngân hàng/ATM cho phép chi một phần, phải hiển thị số tiền thực chi và ghi nhận phần còn lại theo quy tắc; không ghi Nợ toàn bộ số tiền yêu cầu khi ATM chỉ xuất một phần.

### 6.2. POS có mặt thẻ

Thanh toán POS có thể chịu hạn mức mỗi lần, tổng ngày và hạn mức theo MCC/địa lý. Một giao dịch mua hàng 22 triệu có thể bị từ chối nếu hạn mức POS mỗi lần là 20 triệu, dù tài khoản có đủ tiền.

Giao dịch POS có thể bao gồm cấp phép trước, hoàn tất giao dịch với số tiền cuối cùng, điều chỉnh tăng/giảm hoặc đảo. Hạn mức phải phản ánh khoản đang giữ và số tiền cuối cùng theo đúng vòng đời; không tính lặp cấp phép và clearing.

### 6.3. Contactless

Contactless có thể có ngưỡng số tiền mỗi lần cần xác thực chủ thẻ, giới hạn tích lũy hoặc quy tắc yêu cầu xác thực lại sau một số giao dịch. Các ngưỡng cụ thể thay đổi theo thị trường, tổ chức thẻ, cấu hình phát hành và phương thức xác thực; không dùng một mức tiền cố định làm chuẩn cho mọi thẻ.

Ngân hàng cần quy định:

- Hạn mức mỗi lần contactless.
- Tổng tiền hoặc số lần contactless trong một cửa sổ.
- Quan hệ giữa contactless và hạn mức POS tổng.
- Khi nào yêu cầu xác thực bổ sung bằng PIN/biện pháp khác.
- Cách tính giao dịch contactless offline hoặc giao dịch được chuyển đến xử lý muộn.

Nếu contactless là tập con của POS, số tiền phải được tính vào cả kiểm soát contactless và POS nhưng chỉ cộng một lần vào hạn mức tổng. Không tạo hai khoản sử dụng tổng chỉ vì giao dịch mang hai nhãn kiểm soát.

### 6.4. E-commerce và giao dịch không có mặt thẻ

E-commerce thường có rủi ro khác POS có mặt thẻ. Hạn mức có thể thấp hơn, yêu cầu xác thực bổ sung hoặc hạn chế theo quốc gia/MCC. Ngân hàng cần phân biệt giao dịch mua hàng trực tuyến do chủ thẻ khởi tạo với giao dịch định kỳ do đơn vị chấp nhận khởi tạo theo ủy quyền trước.

Một giao dịch e-commerce được xác thực thành công vẫn phải kiểm tra hạn mức mỗi lần, hạn mức ngày, hạn mức tổng mua hàng và số dư/hạn mức tín dụng. Xác thực bổ sung không thay thế kiểm tra hạn mức.

### 6.5. Ví điện tử và token hóa

Thẻ được thêm vào ví có thể tạo token thanh toán. Thỏa thuận cần xác định:

- Token có dùng chung hạn mức với thẻ vật lý hay không.
- Có hạn mức riêng cho từng ví/thiết bị không.
- Khi mất thiết bị hoặc thu hồi token, các giao dịch đã cấp phép được xử lý thế nào.
- Giao dịch token được phân loại vào POS, e-commerce hay nhóm riêng.
- Hạn mức theo thẻ chính có bao phủ mọi token liên kết không.

Không cấp hạn mức mới ngoài hạn mức thẻ chỉ vì khách hàng thêm thẻ vào một ví khác, trừ khi sản phẩm quy định hạn mức riêng được phê duyệt.

### 6.6. Giao dịch định kỳ và do đơn vị bán hàng khởi tạo

Giao dịch định kỳ có thể được thực hiện theo ủy quyền trước, ví dụ phí thuê bao hàng tháng. Thỏa thuận cần nêu hạn mức mỗi kỳ, tổng theo tháng, điều kiện thay đổi số tiền và cách xử lý giao dịch vượt mức. Việc chủ thẻ không trực tiếp thao tác ở mỗi kỳ không làm mất nghĩa vụ kiểm tra hạn mức và trạng thái thẻ.

Nếu đơn vị bán hàng gửi lại một lần thanh toán định kỳ do không nhận phản hồi, ngân hàng phải đối chiếu mã tham chiếu để không ghi nhận hai lần cho cùng kỳ. Hai kỳ thanh toán khác nhau là hai nghĩa vụ riêng và có thể cùng sử dụng hạn mức nếu còn đủ.

### 6.7. Ứng tiền mặt bằng thẻ tín dụng

Ứng tiền mặt có thể có hạn mức thấp hơn mua hàng và chịu phí/lãi khác. Cần kiểm tra đồng thời:

- Hạn mức ứng tiền mỗi lần và trong ngày/chu kỳ.
- Hạn mức tín dụng tổng còn khả dụng.
- Phí ứng tiền và cách tính lãi theo hợp đồng.
- ATM/quầy và quốc gia được phép sử dụng.
- Hạn chế theo tình trạng thẻ/tài khoản và kiểm soát rủi ro.

Không áp dụng hạn mức POS cho ứng tiền mặt chỉ vì cả hai cùng dùng thẻ tín dụng. Phí ứng tiền có thể làm tăng dư nợ và giảm hạn mức còn khả dụng theo quy tắc sản phẩm.

## 7. Ví dụ tính hạn mức và quyết định giao dịch

### 7.1. Tình huống thẻ ghi nợ D-01

Thẻ D-01 có ma trận ở mục 3.2. Trong ngày, thẻ đã sử dụng:

| Giao dịch đã phát sinh | Số tiền | Nhóm hạn mức |
|---|---:|---|
| Rút ATM | 8.000.000 | ATM và tổng ngày |
| Mua POS bằng chip | 11.000.000 | POS và tổng ngày |
| Mua POS contactless | 1.000.000 | Contactless, POS và tổng ngày |
| Mua e-commerce | 4.000.000 | E-commerce và tổng ngày |
| **Tổng sử dụng ngày** | **24.000.000** | |

Số đã dùng theo nhóm:

- ATM: 8 triệu/20 triệu; còn 12 triệu.
- POS: 12 triệu/20 triệu; còn 8 triệu.
- Contactless: 1 triệu/5 triệu; còn 4 triệu; hạn mức mỗi lần 1 triệu.
- E-commerce: 4 triệu/10 triệu; còn 6 triệu.
- Tổng ngày: 24 triệu/40 triệu; còn 16 triệu.

Giả sử số dư khả dụng hiện tại của tài khoản liên kết là 30 triệu đồng.

**Yêu cầu A:** khách hàng thực hiện giao dịch e-commerce 7 triệu đồng. Giao dịch bị từ chối vì e-commerce còn 6 triệu, dù tổng ngày còn 16 triệu và số dư khả dụng còn 30 triệu.

**Yêu cầu B:** khách hàng thực hiện giao dịch POS 7 triệu đồng. Giao dịch nằm trong hạn mức POS còn 8 triệu, tổng ngày còn 16 triệu và số dư khả dụng 30 triệu; nếu các kiểm tra khác đạt, giao dịch được chấp nhận. Sau khi dành tiền, mức sử dụng POS là 19 triệu, tổng ngày là 31 triệu và số dư khả dụng giảm theo khoản giữ.

**Yêu cầu C:** khách hàng gửi lại cùng giao dịch POS 7 triệu do không nhận được phản hồi. Nếu đây là retry của cùng chỉ thị cấp phép, không được tính thêm 7 triệu vào POS và tổng ngày. Nếu khách hàng tạo một giao dịch mua mới độc lập 7 triệu, giao dịch mới phải được kiểm tra như một lần sử dụng khác; POS sẽ thành 26 triệu nếu cả hai đều được tính, vượt hạn mức 20 triệu và bị từ chối.

### 7.2. Tình huống thẻ tín dụng C-02

Thẻ C-02 có hạn mức tín dụng 100 triệu đồng. Tại thời điểm yêu cầu:

| Chỉ tiêu | Số tiền |
|---|---:|
| Hạn mức tín dụng được cấp | 100.000.000 |
| Dư nợ đã ghi sổ | 35.000.000 |
| Giao dịch đang được cấp phép giữ | 10.000.000 |
| Phí/lãi được tính vào hạn mức theo giả định | 1.000.000 |
| Hạn mức còn khả dụng | **54.000.000** |

Trong ngày, thẻ đã dùng 12 triệu POS, trong đó có 2 triệu contactless, và 8 triệu e-commerce. Tổng mức sử dụng mua hàng là 20 triệu; contactless đã nằm trong POS nên không cộng thêm vào tổng. Hạn mức mua hàng ngày là 40 triệu; e-commerce ngày là 20 triệu; POS ngày là 30 triệu.

- Yêu cầu e-commerce 18 triệu: bị từ chối nếu vượt hạn mức mỗi lần 15 triệu, dù hạn mức tín dụng còn khả dụng 54 triệu.
- Yêu cầu POS 12 triệu: nếu không có giao dịch khác đang giữ và các điều kiện đạt, POS ngày thành 24 triệu, mua hàng ngày thành 32 triệu, đều trong giới hạn; hạn mức tín dụng còn khả dụng giảm theo khoản cấp phép.
- Yêu cầu ứng tiền mặt 6 triệu: bị từ chối vì vượt hạn mức mỗi lần 5 triệu, dù hạn mức tín dụng tổng đủ.

### 7.3. Tự kiểm tra sau giao dịch

Sau mỗi quyết định, phải cập nhật/đối chiếu đúng các nhóm:

- Hạn mức mỗi lần còn lại không phải là một số dư cộng dồn; nó là trần kiểm tra cho từng giao dịch.
- Hạn mức ngày theo kênh giảm theo giao dịch đã cấp phép hoặc đã ghi nhận theo chính sách.
- Hạn mức tổng giảm theo tổng sử dụng, nhưng không cộng lại giao dịch thuộc tập con hai lần.
- Số dư khả dụng hoặc hạn mức tín dụng giảm theo khoản giữ/ghi nhận tài chính.
- Giao dịch bị từ chối không làm giảm số dư tài khoản; nếu đã có khoản giữ trước đó thì giải phóng theo trạng thái.

## 8. Giao dịch cấp phép trước, quyết toán và giữ tiền

### 8.1. Cấp phép trước

Khi đơn vị chấp nhận thẻ gửi yêu cầu cấp phép, ngân hàng kiểm tra hạn mức và khả dụng. Nếu chấp nhận, ngân hàng có thể dành số tiền trên tài khoản ghi nợ hoặc hạn mức tín dụng. Khoản giữ làm giảm phần khả dụng ngay cả khi chưa có bút toán quyết toán cuối cùng.

Ví dụ, thẻ ghi nợ có số dư sổ cái 20 triệu và số dư khả dụng 20 triệu. POS được cấp phép 5 triệu. Số dư sổ cái vẫn là 20 triệu nhưng số dư khả dụng giảm còn 15 triệu. Khi đơn vị chấp nhận gửi clearing 5 triệu, ngân hàng ghi Nợ 5 triệu và giải phóng khoản giữ tương ứng; số dư sổ cái còn 15 triệu, số dư khả dụng vẫn 15 triệu nếu không có biến động khác.

### 8.2. Số tiền quyết toán khác số tiền cấp phép

Một số loại giao dịch có thể có số tiền cuối cùng khác số tiền cấp phép, ví dụ tiền tip, khách sạn, thuê xe hoặc nhiên liệu. Ngân hàng phải áp dụng quy tắc của tổ chức thẻ và sản phẩm về cấp phép bổ sung, mức chênh cho phép, thời hạn giữ và số tiền được ghi sổ.

Không tự động cho phép mọi khoản clearing cao hơn authorization. Nếu khoản quyết toán vượt giới hạn được phép, xử lý theo quy tắc ngoại lệ và trách nhiệm của đơn vị chấp nhận thẻ; không ghi Nợ vượt số tiền được phép mà không có căn cứ.

### 8.3. Hủy và giải phóng khoản giữ

Khi đơn vị chấp nhận hủy giao dịch hoặc hết thời hạn cấp phép, khoản giữ được giải phóng theo quy tắc. Thời điểm giải phóng có thể phụ thuộc thông điệp reversal, thời hạn hiệu lực và chính sách ngân hàng. Không tự giải phóng khoản giữ chỉ vì khách hàng nói đã hủy đơn nếu ngân hàng chưa có bằng chứng hoặc điều kiện cho phép.

Nếu khoản giữ hết hạn nhưng clearing đến muộn, ngân hàng cần áp dụng quy tắc quyết toán muộn và kiểm soát số dư. Không giả định hết hạn giữ đồng nghĩa nghĩa vụ thanh toán đã bị hủy.

### 8.4. Hoàn tiền sau quyết toán

Hoàn tiền từ đơn vị chấp nhận thẻ sau khi giao dịch đã quyết toán thường là giao dịch ghi Có/điều chỉnh riêng. Với thẻ ghi nợ, số dư tài khoản tăng khi bút toán ghi Có hoàn tất. Với thẻ tín dụng, dư nợ giảm hoặc số dư có tăng theo sản phẩm. Hạn mức được khôi phục theo thời điểm và số tiền hoàn được ghi nhận; thông báo hoàn tiền không tự làm thay đổi số dư.

## 9. Giao dịch ngoại tệ và hạn mức quy đổi

Nếu thẻ được dùng ở nước ngoài hoặc giao dịch bằng ngoại tệ, hạn mức có thể được tính theo đồng tiền giao dịch, đồng tiền tài khoản hoặc đồng tiền thanh toán thẻ. Thỏa thuận cần xác định:

- Tỷ giá dùng để kiểm tra hạn mức tại thời điểm cấp phép.
- Biên độ/tỷ lệ dự phòng cho biến động tỷ giá nếu sản phẩm áp dụng.
- Phí chuyển đổi ngoại tệ và cách tính vào hạn mức.
- Tỷ giá thực tế khi quyết toán và cách xử lý chênh lệch.
- Múi giờ và chu kỳ hạn mức khi giao dịch ở nước ngoài.

Ví dụ, hạn mức e-commerce là 10 triệu VND/ngày. Một giao dịch 300 USD được quy đổi tạm tính 7,5 triệu VND theo tỷ giá cấp phép. Nếu có biên độ dự phòng theo chính sách, ngân hàng có thể dành một giá trị VND cao hơn để bảo vệ khả năng thanh toán. Khi quyết toán, số tiền quy đổi thực tế có thể khác; phải điều chỉnh phần giữ và ghi nhận đúng số tiền theo tỷ giá/biểu phí áp dụng.

Không dùng tỷ giá cuối kỳ để đánh giá lại mọi lần cấp phép nếu chính sách quy định tỷ giá tại thời điểm giao dịch. Không cộng số USD và VND trực tiếp vào một hạn mức tổng mà không quy đổi theo cùng một cơ sở.

## 10. Thay đổi hạn mức và quyền phê duyệt

### 10.1. Ai được yêu cầu thay đổi?

Thẻ cá nhân có thể cho phép chủ thẻ tự điều chỉnh một số hạn mức trong ứng dụng hoặc qua kênh được xác thực. Thẻ doanh nghiệp có thể yêu cầu quản trị viên hoặc người đại diện đăng ký thay đổi. Thẻ phụ có thể bị giới hạn bởi chủ thẻ chính hoặc chính sách doanh nghiệp.

Ngân hàng cần phân biệt quyền:

- Xem hạn mức hiện tại.
- Yêu cầu tăng/giảm hạn mức.
- Phê duyệt thay đổi.
- Thay đổi hạn mức tạm thời trong một khoảng thời gian.
- Khóa một kênh hoặc loại giao dịch.
- Khôi phục cấu hình mặc định.

Người có quyền xem sao kê không mặc nhiên có quyền tăng hạn mức. Người có quyền tạo lệnh chi của doanh nghiệp không mặc nhiên có quyền thay đổi hạn mức thẻ của nhân viên.

### 10.2. Kiểm soát thay đổi

Mỗi thay đổi cần lưu người yêu cầu, phương thức xác thực, người phê duyệt, hạn mức cũ/mới, phạm vi thẻ/kênh/loại giao dịch, thời điểm hiệu lực, thời điểm hết hiệu lực và lý do. Nếu tăng hạn mức vượt ngưỡng tự phục vụ, chuyển cấp phê duyệt theo chính sách.

Thay đổi hạn mức không được làm mất các khoản đã cấp phép trước đó. Ví dụ, giảm hạn mức POS từ 20 triệu xuống 10 triệu khi đã có khoản giữ 12 triệu cần có quy tắc xử lý khoản giữ hiện hữu; không tự đảo giao dịch hợp lệ đã được chấp nhận trừ khi có căn cứ.

### 10.3. Hạn mức tạm thời

Ngân hàng có thể cho phép tăng hạn mức tạm thời trong thời gian ngắn. Cần xác định chính xác thời điểm bắt đầu/kết thúc, múi giờ, giao dịch đã cấp phép trước khi hết hạn và cách trở về hạn mức cũ. Không kéo dài tự động nếu khách hàng chưa được xác thực và phê duyệt lại theo quy tắc.

## 11. Thẻ phụ, thẻ doanh nghiệp và hạn mức chia sẻ

### 11.1. Thẻ phụ

Thẻ phụ có thể dùng chung hạn mức tín dụng hoặc tài khoản của thẻ chính nhưng có giới hạn chi tiêu riêng. Cần xác định:

- Trần chung của toàn bộ thẻ.
- Trần riêng từng thẻ phụ.
- Hạn mức theo kênh của từng thẻ.
- Hạn mức ngày dùng chung hay riêng.
- Người có quyền thay đổi và khóa thẻ phụ.
- Cách tính giao dịch của các thẻ cùng lúc.

Nếu hai thẻ phụ cùng dùng hạn mức chung, ngân hàng phải cộng dồn giao dịch đã cấp phép và giao dịch đã ghi nhận của tất cả thẻ. Không kiểm tra từng thẻ riêng rồi cho phép tổng sử dụng vượt hạn mức chung.

### 11.2. Thẻ doanh nghiệp

Thẻ doanh nghiệp có thể có hạn mức theo nhân viên, phòng ban, loại chi phí, MCC, quốc gia hoặc khung giờ. Đơn vị có thể đặt hạn mức nhân viên thấp hơn hạn mức sản phẩm của ngân hàng. Giao dịch phải đáp ứng cả giới hạn ngân hàng và giới hạn doanh nghiệp đã đăng ký.

Thỏa thuận cần xác định ai chịu trách nhiệm khi nhân viên sử dụng sai mục đích, cách tạm khóa thẻ khi nghỉ việc và thời điểm thu hồi quyền. Việc doanh nghiệp đặt hạn mức nội bộ không thay thế hạn mức và kiểm soát bắt buộc của ngân hàng.

## 12. Ngoại lệ và cách xử lý

| Tình huống | Kiểm tra nghiệp vụ | Kết quả mong đợi |
|---|---|---|
| Giao dịch vượt hạn mức mỗi lần | So sánh số tiền với trần mỗi giao dịch | Từ chối; không chấp nhận chỉ vì hạn mức ngày còn đủ. |
| Giao dịch trong hạn mức mỗi lần nhưng vượt hạn mức ngày | Cộng dồn sử dụng theo đúng cửa sổ | Từ chối hoặc yêu cầu chờ sang chu kỳ mới theo chính sách. |
| Còn hạn mức tổng nhưng vượt hạn mức kênh | Kiểm tra hạn mức con của ATM/POS/e-commerce | Từ chối theo hạn mức kênh. |
| Hạn mức đủ nhưng số dư khả dụng thiếu | Đối chiếu số dư sổ cái, khoản giữ và phong tỏa | Từ chối do không đủ khả dụng; không nhầm với vượt hạn mức thẻ. |
| Hạn mức tín dụng tổng đủ nhưng hạn mức ứng tiền thiếu | Kiểm tra hạn mức con ứng tiền mặt | Từ chối ứng tiền; không dùng hạn mức mua hàng thay thế. |
| Giao dịch contactless vượt ngưỡng xác thực | Kiểm tra quy tắc xác thực và giới hạn contactless | Yêu cầu phương thức xác thực bổ sung hoặc từ chối theo quy tắc. |
| Contactless bị tính cả vào POS và cộng thêm lần nữa vào tổng | Kiểm tra quan hệ tập con | Chỉ cộng một lần vào tổng; vẫn kiểm tra giới hạn contactless và POS. |
| Giao dịch token/wallet có hạn mức riêng | Đối chiếu token với thẻ gốc và phạm vi chia sẻ | Áp dụng đúng hạn mức riêng/chung; không tạo thêm hạn mức ngoài hợp đồng. |
| Giao dịch ngoại tệ sát hạn mức | Kiểm tra tỷ giá cấp phép, biên độ và phí | Dùng cùng cơ sở quy đổi đã quy định; không vượt trần do thiếu dự phòng. |
| Giao dịch được cấp phép nhưng clearing cao hơn | Đối chiếu loại giao dịch, quy tắc chênh lệch và cấp phép bổ sung | Xử lý theo quy tắc tổ chức thẻ/sản phẩm; không tự động chấp nhận mọi chênh lệch. |
| Reversal đến sau khi khoản giữ đã hết hạn | Đối chiếu authorization gốc và trạng thái khoản giữ | Không giải phóng hai lần hoặc làm tăng hạn mức sai. |
| Hoàn tiền một phần | Đối chiếu số tiền hoàn và giao dịch gốc | Khôi phục số dư/hạn mức theo phần hoàn hợp lệ. |
| Thẻ chính và thẻ phụ cùng dùng hạn mức chung | Cộng dồn mọi giao dịch của nhóm thẻ | Không cho vượt trần chung. |
| Thẻ bị khóa nhưng giao dịch định kỳ vẫn đến | Kiểm tra loại giao dịch, thời điểm khóa và quy tắc recurring | Xử lý theo chính sách; không mặc định mọi giao dịch định kỳ được miễn kiểm soát. |
| Giao dịch offline/stand-in được gửi quyết toán muộn | Kiểm tra quy tắc chấp nhận ngoại tuyến và trách nhiệm | Đối chiếu hạn mức, trạng thái và rủi ro; xử lý chênh lệch theo chính sách. |
| Khách hàng yêu cầu tăng hạn mức nhưng chưa đủ thẩm quyền | Xác minh chủ thẻ/người đại diện và cấp duyệt | Không thay đổi cấu hình; yêu cầu xác thực/phê duyệt hợp lệ. |
| Gửi lại cùng yêu cầu cấp phép | Đối chiếu mã tham chiếu và dữ liệu giao dịch gốc | Trả trạng thái gốc; không giữ tiền hoặc tiêu thụ hạn mức lần hai. |
| Hai giao dịch độc lập cùng số tiền/cùng merchant | Đối chiếu mã giao dịch, thời điểm, xác thực và chỉ thị | Xử lý riêng nếu là hai giao dịch hợp lệ; mỗi giao dịch tiêu thụ hạn mức một lần. |

## 13. Phân biệt gửi lại cùng giao dịch với hai giao dịch độc lập

Đây là kiểm soát quan trọng để không từ chối nhầm giao dịch hợp lệ hoặc tiêu thụ hạn mức hai lần. Hai yêu cầu có cùng số tiền và cùng đơn vị chấp nhận không đủ để kết luận là trùng. Cần đối chiếu mã tham chiếu, thông tin cấp phép, thời điểm, thẻ, đơn vị chấp nhận, loại giao dịch và bằng chứng khách hàng đã khởi tạo.

### 13.1. Gửi lại cùng yêu cầu cấp phép

Khách hàng mua hàng 5.000.000 đồng tại cửa hàng M bằng thẻ D-01. Ngân hàng đã chấp nhận yêu cầu và giữ 5 triệu nhưng phản hồi bị mất. POS gửi lại cùng yêu cầu cấp phép với cùng tham chiếu giao dịch.

Kết quả đúng:

- Tra cứu yêu cầu cấp phép gốc và trả trạng thái đã có.
- Không tạo khoản giữ 5 triệu thứ hai.
- Không giảm số dư khả dụng thêm 5 triệu.
- Không tiêu thụ hạn mức POS/ngày thêm 5 triệu.
- Không tạo hai giao dịch tài chính trong báo cáo chỉ vì có hai lần truyền yêu cầu.

### 13.2. Hai giao dịch độc lập cùng số tiền

Khách hàng thực hiện hai lần mua hàng độc lập, mỗi lần 5 triệu đồng tại cùng cửa hàng M trong cùng ngày. Hai giao dịch có tham chiếu riêng, khách hàng xác nhận hai lần và mỗi lần có chứng từ mua hàng riêng.

Kết quả đúng:

- Xử lý từng giao dịch theo mã riêng.
- Nếu cả hai được cấp phép, tổng khoản giữ/mức sử dụng tăng 10 triệu đồng.
- Hạn mức POS và tổng ngày giảm theo cả hai giao dịch.
- Mỗi giao dịch có một bộ bút toán khi quyết toán.

Không gộp hai giao dịch chỉ vì cùng merchant, số tiền và thời gian gần nhau. Nếu một giao dịch là retry, không tính thành giao dịch độc lập chỉ vì có thêm lần gửi thông điệp.

### 13.3. So sánh

| Dấu hiệu | Retry cùng giao dịch | Hai giao dịch độc lập |
|---|---|---|
| Tham chiếu cấp phép | Cùng tham chiếu gốc hoặc có liên kết retry | Tham chiếu riêng cho từng lần mua/rút |
| Ý định khách hàng | Một lần mua/rút | Hai lần mua/rút riêng |
| Khoản giữ | Một khoản cho giao dịch gốc | Hai khoản giữ nếu cả hai được cấp phép |
| Mức sử dụng hạn mức | Chỉ tính một lần | Cộng dồn hai lần |
| Bút toán quyết toán | Một bộ cho giao dịch gốc | Một bộ cho mỗi giao dịch độc lập |
| Báo cáo | Một giao dịch, nhiều lần truyền nếu cần lưu | Hai giao dịch riêng |

### 13.4. Cạnh tranh hạn mức giữa hai giao dịch độc lập

Thẻ D-01 còn hạn mức POS 8 triệu. Hai giao dịch độc lập mỗi giao dịch 5 triệu đến gần như đồng thời. Ngân hàng không được cấp phép cả hai dựa trên cùng 8 triệu. Nếu giao dịch thứ nhất được chấp nhận và dành 5 triệu trước, hạn mức POS còn 3 triệu; giao dịch thứ hai phải bị từ chối hoặc xử lý theo quy tắc khác đã công bố.

## 14. Tải cao, độ trễ và tính đúng của số dư/hạn mức

Khi nhiều giao dịch thẻ phát sinh đồng thời, ngân hàng phải bảo đảm hạn mức tổng, hạn mức con và số dư khả dụng được kiểm tra nhất quán. Việc phản hồi nhanh không được làm cho hai giao dịch cùng sử dụng một phần hạn mức hoặc số dư.

### 14.1. Độ trễ cần theo dõi

- Thời gian kiểm tra trạng thái thẻ, số dư/hạn mức và phản hồi cấp phép.
- P95/P99 theo ATM, POS, e-commerce, contactless, token và ứng tiền mặt.
- Thời gian xử lý reversal, clearing, hoàn tiền và giải phóng khoản giữ.
- Tỷ lệ giao dịch chờ, timeout, gửi lại, từ chối theo từng mã lý do.
- Số khoản giữ quá thời hạn, khoản giữ không có clearing và clearing đến muộn.
- Tỷ lệ giao dịch được cấp phép nhưng vượt hạn mức khi tổng hợp cuối ngày.

Ngưỡng độ trễ phải theo SLA của sản phẩm và kênh. Giao dịch ATM/POS cần phản hồi trong thời gian ngắn hơn quy trình tra soát hoặc xử lý clearing; không gộp các chỉ tiêu thành một SLA chung.

### 14.2. Tính đúng hạn mức và số dư

Trong xử lý đồng thời cần bảo đảm:

- Một yêu cầu cấp phép được gửi lại không tạo thêm khoản giữ hoặc tiêu thụ hạn mức.
- Hai giao dịch độc lập được cộng dồn trước khi quyết định cấp phép.
- Hạn mức tổng và hạn mức con được kiểm tra đồng thời.
- Giao dịch thuộc tập con như contactless không bị cộng hai lần vào hạn mức tổng.
- Khoản cấp phép được thay bằng số tiền clearing, không cộng cả hai.
- Reversal/hủy giải phóng đúng khoản giữ gốc, không giải phóng khoản của giao dịch khác.
- Hoàn tiền khôi phục số dư/hạn mức theo số tiền được ghi nhận, không theo số thông báo.
- Thẻ chính/thẻ phụ dùng chung hạn mức phải được cộng dồn trên toàn nhóm.
- Tỷ giá, phí và biên độ quy đổi được áp dụng nhất quán cho hạn mức ngoại tệ.

### 14.3. Giao dịch chưa rõ kết quả

Nếu ngân hàng đã cấp phép nhưng phản hồi bị mất, tra cứu tham chiếu gốc và trạng thái khoản giữ. Không gửi lại bằng tham chiếu mới để thử lại. Nếu không rõ giao dịch đã quyết toán hay chưa, đối chiếu clearing, bút toán, trạng thái đơn vị chấp nhận và khoản giữ trước khi giải phóng hoặc ghi nhận lại.

Nếu giao dịch offline/stand-in được gửi đến sau thời điểm hạn mức đã thay đổi hoặc thẻ đã khóa, áp dụng quy tắc trách nhiệm và chấp nhận ngoại tuyến đã công bố. Không tự ghi nhận như giao dịch online đã được kiểm tra đầy đủ tại thời điểm hiện tại.

### 14.4. Đối soát cuối ngày

Đối soát cần so sánh:

1. Cấu hình hạn mức có hiệu lực tại thời điểm giao dịch.
2. Các yêu cầu cấp phép, tham chiếu gốc và phản hồi chấp nhận/từ chối.
3. Khoản giữ đang tồn tại, reversal và khoản đã giải phóng.
4. Clearing/presentment và bút toán ghi Nợ/ghi Có.
5. Mức sử dụng theo loại giao dịch, kênh, ngày và chu kỳ.
6. Giao dịch ngoại tệ, tỷ giá, phí và chênh lệch quyết toán.
7. Giao dịch hoàn tiền, hoàn một phần và số hạn mức được khôi phục.

Các sai lệch cần phát hiện gồm: một tham chiếu tạo hai khoản giữ; clearing bị tính thêm vào mức sử dụng đã cấp phép; contactless bị cộng hai lần; thẻ phụ không được cộng vào trần chung; giao dịch hoàn đã ghi Có nhưng hạn mức chưa cập nhật; hoặc hai giao dịch độc lập bị gộp nhầm. Mỗi sai lệch cần mã thẻ/giao dịch, kênh, loại giao dịch, số tiền, đồng tiền, thời điểm, hạn mức áp dụng, bút toán và người xử lý.

## 15. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây dùng để xác nhận hạn mức theo loại giao dịch và kênh. Mức tiền, chu kỳ, tỷ giá, quy tắc giữ tiền và thời hạn phải thay bằng cấu hình sản phẩm thực tế.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| CL-01 | Thẻ ghi nợ có số dư sổ cái 30 triệu, giữ 4 triệu, phong tỏa 2 triệu | Số dư khả dụng là 24 triệu; hạn mức thẻ không làm tăng số dư này. |
| CL-02 | Thẻ D-01 có hạn mức ATM 8 triệu/lần | Yêu cầu rút 9 triệu bị từ chối dù hạn mức ngày còn đủ. |
| CL-03 | D-01 đã rút 8 triệu, hạn mức ATM ngày 20 triệu | Hạn mức ATM còn 12 triệu trước giao dịch khác. |
| CL-04 | D-01 có POS ngày 20 triệu, đã dùng 12 triệu | Giao dịch POS 7 triệu có thể được chấp nhận nếu các điều kiện khác đạt; mức dùng POS thành 19 triệu. |
| CL-05 | D-01 còn e-commerce ngày 6 triệu | Giao dịch e-commerce 7 triệu bị từ chối dù hạn mức tổng ngày còn 16 triệu. |
| CL-06 | D-01 có tổng ngày 40 triệu, đã dùng 24 triệu | Hạn mức tổng còn 16 triệu; không vượt tổng dù các hạn mức con còn đủ. |
| CL-07 | Contactless là tập con POS và tổng ngày | Giao dịch contactless kiểm tra cả giới hạn contactless/POS nhưng chỉ cộng một lần vào tổng. |
| CL-08 | Contactless vượt ngưỡng cần xác thực theo cấu hình | Yêu cầu xác thực bổ sung hoặc từ chối theo quy tắc; không tự bỏ qua kiểm soát. |
| CL-09 | Thẻ tín dụng hạn mức 100 triệu, dư nợ 35 triệu, giữ 10 triệu, khoản khác 1 triệu | Hạn mức còn khả dụng theo ví dụ là 54 triệu. |
| CL-10 | C-02 có hạn mức e-commerce 15 triệu/lần | Giao dịch online 18 triệu bị từ chối dù hạn mức tín dụng tổng còn đủ. |
| CL-11 | C-02 có hạn mức ứng tiền 5 triệu/lần | Yêu cầu ứng tiền 6 triệu bị từ chối; không dùng hạn mức mua hàng thay thế. |
| CL-12 | Giao dịch được cấp phép 5 triệu, chưa clearing | Số dư khả dụng/hạn mức tín dụng giảm 5 triệu; số dư sổ cái/dư nợ chưa tăng do clearing. |
| CL-13 | Giao dịch 5 triệu clearing đúng 5 triệu | Thay khoản giữ bằng số tiền ghi sổ; không tính 10 triệu sử dụng. |
| CL-14 | Giao dịch bị hủy và reversal hợp lệ | Giải phóng đúng khoản giữ và khôi phục hạn mức theo số tiền được đảo. |
| CL-15 | Clearing cao hơn số tiền cấp phép | Áp dụng quy tắc chênh lệch/cấp phép bổ sung; không tự động chấp nhận mọi phần vượt. |
| CL-16 | Hoàn tiền một phần 2 triệu cho giao dịch 5 triệu | Ghi nhận hoàn 2 triệu và khôi phục hạn mức theo 2 triệu, không theo toàn bộ 5 triệu. |
| CL-17 | Giao dịch ngoại tệ 300 USD với tỷ giá cấp phép 25.000 VND/USD | Giá trị kiểm tra ban đầu là 7,5 triệu VND trước biên độ/phí theo cấu hình. |
| CL-18 | Tỷ giá quyết toán khác tỷ giá cấp phép | Điều chỉnh số tiền thực ghi sổ và khoản giữ theo quy tắc; không làm sai mức sử dụng. |
| CL-19 | Hai thẻ phụ cùng dùng hạn mức tổng 100 triệu | Cộng dồn giao dịch của cả hai thẻ; không cho vượt hạn mức chung. |
| CL-20 | Thẻ phụ có hạn mức riêng thấp hơn trần chung | Áp dụng đồng thời trần riêng thẻ phụ và trần chung. |
| CL-21 | Thẻ doanh nghiệp có giới hạn MCC/quốc gia | Giao dịch thuộc nhóm bị hạn chế bị từ chối/chuyển kiểm soát theo cấu hình. |
| CL-22 | Giao dịch định kỳ đến sau khi thẻ bị khóa | Xử lý theo trạng thái thẻ, loại recurring và chính sách; không mặc định được miễn kiểm soát. |
| CL-23 | Cùng yêu cầu cấp phép POS 5 triệu được gửi lại | Một khoản giữ và một lần tiêu thụ hạn mức; trả trạng thái gốc. |
| CL-24 | Hai giao dịch độc lập cùng merchant, mỗi giao dịch 5 triệu | Nếu cả hai hợp lệ, mỗi giao dịch có khoản giữ/bút toán riêng và tổng sử dụng 10 triệu. |
| CL-25 | Hạn mức POS còn 8 triệu, hai giao dịch độc lập mỗi giao dịch 5 triệu đến đồng thời | Không cấp phép cả hai dựa trên cùng 8 triệu; giao dịch được dành trước làm giảm hạn mức còn lại. |
| CL-26 | Một giao dịch contactless được ghi nhận ở POS và contactless | Báo cáo theo hai chiều phân loại nhưng không cộng hai lần vào tổng sử dụng. |
| CL-27 | Giao dịch offline/stand-in được clearing sau khi thẻ đã khóa | Xử lý theo quy tắc ngoại tuyến và trách nhiệm đã công bố; lưu chênh lệch và lý do. |
| CL-28 | Gửi lại reversal cho cùng giao dịch gốc | Chỉ giải phóng khoản giữ một lần; không khôi phục hạn mức lặp. |
| CL-29 | Tăng hạn mức tạm thời đã hết hiệu lực | Yêu cầu mới dùng hạn mức mặc định; giao dịch đã cấp phép trước đó xử lý theo quy tắc hiện hữu. |
| CL-30 | Tải cao với nhiều giao dịch cùng thẻ | Báo cáo P95/P99 theo kênh; không vượt số dư/hạn mức do xử lý đồng thời. |
| CL-31 | Đối soát phát hiện một giao dịch bị tính hai lần vào hạn mức | Xác định tham chiếu gốc, điều chỉnh mức sử dụng; không tạo bút toán tiền nếu không có giao dịch tài chính sai. |
| CL-32 | Thay đổi hạn mức do người không có thẩm quyền yêu cầu | Từ chối; giữ cấu hình cũ và lưu lý do. |

### 15.1. Tự đối chiếu thẻ ghi nợ D-01

Với các giao dịch đã dùng trong ngày:

1. ATM 8 triệu.
2. POS 11 triệu và contactless 1 triệu (contactless nằm trong POS).
3. E-commerce 4 triệu.
4. Tổng sử dụng là 8 + 12 + 4 = 24 triệu đồng.
5. ATM còn 12 triệu; POS còn 8 triệu; e-commerce còn 6 triệu; tổng ngày còn 16 triệu.
6. E-commerce 7 triệu bị từ chối vì vượt hạn mức kênh.
7. POS 7 triệu có thể được chấp nhận nếu khả dụng đủ; sau đó POS dùng 19 triệu và tổng ngày dùng 31 triệu.
8. Retry cùng giao dịch POS 7 triệu không làm tăng mức dùng; giao dịch POS mới độc lập 7 triệu sẽ làm tổng POS vượt 20 triệu và bị từ chối.

### 15.2. Tự đối chiếu thẻ tín dụng C-02

1. Hạn mức tín dụng 100 triệu.
2. Dư nợ 35 triệu, khoản cấp phép giữ 10 triệu và khoản khác 1 triệu.
3. Hạn mức còn khả dụng 54 triệu.
4. E-commerce 18 triệu bị từ chối vì vượt 15 triệu/lần.
5. POS 12 triệu có thể được chấp nhận nếu hạn mức POS, tổng mua hàng và các điều kiện khác còn đủ.
6. Ứng tiền mặt 6 triệu bị từ chối vì vượt 5 triệu/lần.

## 16. Checklist vận hành hạn mức thẻ

Trước khi chấp nhận giao dịch hoặc thay đổi hạn mức, cần xác nhận:

- [ ] Đã xác định thẻ, tài khoản liên kết và trạng thái hiệu lực.
- [ ] Đã phân loại đúng loại giao dịch và kênh sử dụng.
- [ ] Đã xác định hạn mức mỗi lần, hạn mức ngày/chu kỳ và hạn mức tổng hợp.
- [ ] Đã xác định quan hệ giữa hạn mức con và hạn mức tổng; không cộng tập con hai lần.
- [ ] Đã tính mức sử dụng từ khoản cấp phép còn hiệu lực và giao dịch đã ghi nhận.
- [ ] Đã kiểm tra số dư khả dụng của thẻ ghi nợ hoặc hạn mức tín dụng còn khả dụng của thẻ tín dụng.
- [ ] Đã áp dụng giới hạn theo quốc gia, MCC, token, thẻ phụ và loại giao dịch nếu có.
- [ ] Đã kiểm tra tỷ giá, phí và biên độ với giao dịch ngoại tệ.
- [ ] Đã xác định giao dịch cấp phép, clearing, reversal và hoàn tiền đúng trạng thái.
- [ ] Đã phân biệt retry cùng giao dịch với hai giao dịch độc lập.
- [ ] Đã kiểm tra quyền và phê duyệt khi thay đổi hạn mức.
- [ ] Đã lưu hạn mức cũ/mới, thời điểm hiệu lực và người phê duyệt.
- [ ] Đã có người phụ trách và thời hạn cho giao dịch chưa rõ kết quả.
- [ ] Đã đối soát số dư, khoản giữ, dư nợ và mức sử dụng hạn mức cuối ngày.

Hạn mức thẻ chỉ được áp dụng chính xác khi ngân hàng xác định đúng loại giao dịch, kênh, chu kỳ, phạm vi chia sẻ và số tiền còn khả dụng. Một lần gửi lại cùng yêu cầu không được tiêu thụ thêm hạn mức hoặc tạo thêm khoản giữ; hai giao dịch độc lập phải được kiểm tra và cộng dồn riêng. Khi cấp phép, quyết toán hoặc hoàn tiền chưa rõ kết quả, cần đối chiếu mã giao dịch, khoản giữ, bút toán và trạng thái đối tác trước khi thay đổi số dư hay khôi phục hạn mức.
