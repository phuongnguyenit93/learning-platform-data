# Cấp phép giao dịch và số tiền được giữ trên tài khoản

Khi chủ thẻ thanh toán tại cửa hàng, trên website hoặc qua ứng dụng, ngân hàng phát hành thẻ thường nhận một yêu cầu cấp phép trước khi giao dịch được quyết toán. Nếu cấp phép thành công, ngân hàng có thể giữ một khoản tiền trên tài khoản thanh toán hoặc dành một phần hạn mức tín dụng cho giao dịch. Khoản giữ này làm giảm số dư khả dụng hoặc hạn mức còn dùng được, nhưng chưa nhất thiết là khoản ghi nợ đã hạch toán cuối cùng.

Đây là điểm cần phân biệt trong nghiệp vụ thẻ:

- **Cấp phép (authorization):** ngân hàng kiểm tra thẻ, trạng thái, số dư/hạn mức, giới hạn và rủi ro rồi trả kết quả cho yêu cầu giao dịch.
- **Giữ tiền/giữ hạn mức (authorization hold):** khoản tiền hoặc hạn mức được dành riêng sau khi cấp phép để tránh khách hàng dùng cùng nguồn tiền cho giao dịch khác.
- **Bù trừ/đòi tiền (clearing/presentment):** đơn vị chấp nhận thẻ gửi dữ liệu giao dịch thực tế để các bên xác định số tiền phải thanh toán.
- **Ghi sổ (posting):** ngân hàng ghi nhận khoản mua/chi thực tế vào tài khoản thẻ hoặc tài khoản thanh toán.
- **Giải phóng giữ tiền (hold release):** khoản giữ được gỡ khi giao dịch bị hủy/đảo, hoàn tất với số tiền thấp hơn hoặc hết thời hạn giữ theo quy tắc áp dụng.

Một giao dịch được cấp phép không đồng nghĩa người bán đã nhận tiền cuối cùng hoặc giao dịch đã được ghi sổ. Ngược lại, việc khoản giữ hiển thị biến mất cũng không nhất thiết có nghĩa giao dịch bị hủy: dữ liệu bù trừ có thể đến sau khi khoản giữ hết hạn và vẫn được xử lý theo quy tắc của sản phẩm, mạng thẻ và thỏa thuận chấp nhận thẻ.

Trong bài này, các con số và thời hạn minh họa là giả định để giải thích nghiệp vụ. Thời gian giữ, mức chênh lệch được chấp nhận, cách xử lý giao dịch đến muộn và quy tắc bù trừ phải căn cứ sản phẩm, mạng thẻ, hợp đồng và chính sách ngân hàng đang áp dụng.

## 1. Cấp phép giao dịch thẻ là gì?

Cấp phép là bước ngân hàng phát hành thẻ trả lời yêu cầu của đơn vị chấp nhận thẻ thông qua ngân hàng thanh toán và mạng thẻ. Yêu cầu thường chứa thông tin thẻ hoặc token, đơn vị chấp nhận, số tiền, đồng tiền, thời điểm, loại giao dịch và dữ liệu nhận diện điểm chấp nhận.

Ngân hàng phát hành thẻ đánh giá tối thiểu các nhóm điều kiện:

| Nhóm kiểm tra | Nội dung nghiệp vụ |
|---|---|
| Trạng thái thẻ | Thẻ đang hoạt động, chưa hết hạn, không bị khóa, báo mất hoặc thu hồi |
| Chủ thẻ và xác thực | Giao dịch có đáp ứng phương thức xác thực áp dụng cho kênh và loại giao dịch không |
| Tài khoản/hạn mức | Số dư khả dụng, hạn mức tín dụng, hạn mức tiền mặt và hạn mức theo kênh |
| Giới hạn sử dụng | Hạn mức mỗi giao dịch/ngày, quốc gia, loại tiền, loại đơn vị chấp nhận, thương mại điện tử, contactless |
| Rủi ro | Dấu hiệu gian lận, tốc độ giao dịch bất thường, địa điểm, thiết bị và lịch sử sử dụng |
| Thông tin giao dịch | Số tiền, đồng tiền, mã đơn vị chấp nhận, loại giao dịch và dữ liệu bắt buộc |
| Nghĩa vụ đang chờ | Các khoản đã giữ chỗ, giao dịch đang chờ và giao dịch đã ghi nợ có liên quan |

Kết quả có thể là chấp thuận toàn bộ, chấp thuận một phần nếu sản phẩm/mạng thẻ hỗ trợ, từ chối hoặc yêu cầu xử lý theo nhánh đặc biệt. Ngân hàng cần lưu lý do nghiệp vụ tương ứng để giải thích cho chủ thẻ và đơn vị chấp nhận trong phạm vi được phép.

### Chấp thuận không phải quyết toán

Khi trả kết quả chấp thuận, ngân hàng xác nhận giao dịch có thể tiếp tục theo điều kiện cấp phép và dành tiền/hạn mức tương ứng. Người bán vẫn phải gửi dữ liệu hoàn tất/bù trừ đúng hạn và đúng quy tắc. Giao dịch có thể không được gửi bù trừ, bị đảo, bị gửi với số tiền cuối khác hoặc phát sinh tra soát.

Không được cập nhật tài khoản khách hàng như đã mua hàng hoàn tất chỉ vì nhận được phản hồi cấp phép. Trạng thái chờ cấp phép, đã cấp phép, đã gửi bù trừ, đã ghi sổ và đã hoàn phải được phân biệt.

## 2. Số dư đã ghi sổ, số dư khả dụng và khoản giữ

Với thẻ ghi nợ gắn tài khoản thanh toán, cần phân biệt số dư đã ghi sổ với số dư khả dụng. Với thẻ tín dụng, cần phân biệt dư nợ đã ghi sổ, giao dịch đang chờ và hạn mức tín dụng còn lại.

### Thẻ ghi nợ

Giả sử tài khoản thanh toán có:

- Số dư đã ghi sổ: 12.000.000 VND.
- Khoản giữ từ giao dịch trước: 2.000.000 VND.
- Giao dịch mua mới được cấp phép: 4.500.000 VND.
- Không có thấu chi hoặc khoản điều chỉnh khác.

Sau khi giữ khoản mới:

| Chỉ tiêu | Trước cấp phép mới | Sau cấp phép mới |
|---|---:|---:|
| Số dư đã ghi sổ | 12.000.000 | 12.000.000 |
| Khoản giữ đang hiệu lực | 2.000.000 | 6.500.000 |
| Số dư khả dụng | 10.000.000 | 5.500.000 |

Khoản 4.500.000 VND chưa phải bút toán ghi nợ cuối cùng. Nó làm giảm số dư khả dụng vì ngân hàng dành tiền cho giao dịch.

Nếu người bán gửi bù trừ cuối cùng 4.200.000 VND, ngân hàng ghi nợ 4.200.000 VND và giải phóng 300.000 VND còn dư của khoản giữ. Sau ghi sổ:

| Chỉ tiêu | Giá trị |
|---|---:|
| Số dư đã ghi sổ | 7.800.000 VND |
| Khoản giữ còn hiệu lực từ giao dịch này | 0 VND |
| Khoản giữ khác còn hiệu lực | 2.000.000 VND |
| Số dư khả dụng | 5.800.000 VND |

Số dư khả dụng tăng 300.000 VND so với mức 5.500.000 VND ngay sau cấp phép vì số tiền thực ghi sổ thấp hơn khoản đã giữ.

### Thẻ tín dụng

Giả sử thẻ có hạn mức 50.000.000 VND, dư nợ đã ghi sổ 10.000.000 VND và các giao dịch đang giữ hạn mức là 5.000.000 VND. Hạn mức còn sử dụng trước giao dịch mới là 35.000.000 VND.

Một giao dịch mới được cấp phép 8.000.000 VND:

| Chỉ tiêu | Trước cấp phép mới | Sau cấp phép mới |
|---|---:|---:|
| Hạn mức thẻ | 50.000.000 | 50.000.000 |
| Dư nợ đã ghi sổ | 10.000.000 | 10.000.000 |
| Khoản đang giữ hạn mức | 5.000.000 | 13.000.000 |
| Hạn mức còn sử dụng | 35.000.000 | 27.000.000 |

Khi giao dịch được bù trừ và ghi sổ 7.500.000 VND, dư nợ đã ghi sổ tăng lên 17.500.000 VND; khoản giữ 8.000.000 VND được tất toán và giải phóng phần chênh 500.000 VND. Khoản giữ cũ 5.000.000 VND vẫn còn hiệu lực, vì vậy hạn mức còn sử dụng trở thành 27.500.000 VND, giả định không có giao dịch hoặc thanh toán khác.

Một số ứng dụng hiển thị giao dịch đang chờ ngay trong số dư thẻ tổng hợp, trong khi màn hình khác tách dư nợ đã ghi sổ và khoản đang chờ. Cần dùng định nghĩa của sản phẩm để giải thích cho chủ thẻ, không cộng khoản giữ hai lần vào dư nợ.

### Công thức kiểm soát

Với tài khoản ghi nợ, công thức đơn giản trong trường hợp không có thấu chi, phong tỏa khác hoặc khoản điều chỉnh:

Số dư khả dụng = Số dư đã ghi sổ - Tổng khoản giữ đang hiệu lực

Nếu sản phẩm cho phép thấu chi, cần cộng phần hạn mức thấu chi còn sử dụng theo quy tắc. Các khoản phong tỏa pháp lý, tiền ký quỹ hoặc khoản giữ khác cũng phải được tính riêng.

Với thẻ tín dụng:

Hạn mức còn sử dụng = Hạn mức được cấp - Dư nợ tính hạn mức - Khoản giữ chưa ghi sổ - Các khoản sử dụng hạn mức khác

Thành phần “dư nợ tính hạn mức” và “khoản sử dụng hạn mức khác” phụ thuộc hợp đồng thẻ. Không được giả định mọi loại phí, giao dịch trả góp, tiền mặt ứng trước hoặc giao dịch đang tranh chấp có cách tính giống nhau.

## 3. Khoản giữ được tạo, thay đổi và giải phóng như thế nào?

Khoản giữ được tạo khi ngân hàng chấp thuận một giao dịch và sản phẩm quy định cần dành tiền/hạn mức. Khoản giữ phải liên kết với giao dịch gốc và có số tiền, đồng tiền, thời điểm bắt đầu, thời hạn hiệu lực, trạng thái và mã tham chiếu.

### Các loại tình huống thường gặp

| Tình huống | Mục đích giữ | Cách kết thúc thông thường |
|---|---|---|
| Mua hàng tại POS | Dành tiền cho khoản mua đã được chấp thuận | Ghi sổ theo dữ liệu bù trừ hoặc giải phóng khi bị đảo/hết hạn |
| Mua hàng trực tuyến | Dành hạn mức trong lúc người bán xử lý đơn | Ghi sổ khi người bán hoàn tất; giải phóng nếu đơn bị hủy/không hoàn tất |
| Đặt phòng khách sạn | Giữ khoản ước tính hoặc tiền bảo đảm chi phí | Hoàn tất khi trả phòng, điều chỉnh theo số thực tế hoặc giải phóng |
| Thuê xe | Giữ tiền bảo đảm và chi phí ước tính | Hoàn tất khi trả xe; có thể tăng/giảm theo thời gian và phát sinh |
| Nhà hàng có tiền tip | Giữ số tiền ban đầu hoặc số ước tính | Bù trừ số cuối cùng theo quy tắc áp dụng |
| Trạm nhiên liệu tự phục vụ | Giữ số tiền ước tính trước khi biết lượng nhiên liệu mua | Bù trừ số thực tế và giải phóng phần dư |
| Giao dịch ngoại tệ | Dành số tiền ước tính theo tỷ giá tại thời điểm cấp phép | Ghi sổ theo dữ liệu bù trừ và quy tắc quy đổi |

Không phải mọi giao dịch đều dùng cùng một thời hạn giữ. Thời hạn có thể phụ thuộc loại giao dịch, kênh, mạng thẻ, ngành hàng, thị trường và thỏa thuận của ngân hàng.

### Thông tin của khoản giữ

Mỗi khoản giữ cần có:

- Mã giao dịch ngân hàng và mã tham chiếu cấp phép.
- Thẻ/tài khoản được sử dụng, có thể dùng token hoặc định danh bảo vệ.
- Đơn vị chấp nhận và ngân hàng thanh toán.
- Số tiền, đồng tiền cấp phép và số tiền quy đổi dự kiến nếu có.
- Thời điểm cấp phép và thời điểm hết hạn giữ.
- Mã phê duyệt và kết quả cấp phép.
- Loại giao dịch: mua hàng, đặt cọc, tăng thêm, hoàn tất, đảo hoặc loại khác.
- Trạng thái bù trừ, ghi sổ, đảo, giải phóng hoặc tra soát.

Khoản giữ phải được quản lý theo giao dịch gốc, không chỉ theo tổng số tiền đang chờ trên tài khoản. Khi người bán gửi bù trừ hoặc đảo, ngân hàng cần xác định đúng khoản giữ để tất toán hoặc giải phóng.

## 4. Vòng đời từ cấp phép đến ghi sổ

Một giao dịch thẻ thông thường có thể đi qua các mốc sau:

1. Chủ thẻ đưa thẻ/token và xác nhận giao dịch tại điểm bán hoặc kênh trực tuyến.
2. Đơn vị chấp nhận gửi yêu cầu cấp phép qua ngân hàng thanh toán/mạng thẻ.
3. Ngân hàng phát hành kiểm tra thẻ, quyền, số dư/hạn mức, giới hạn và rủi ro.
4. Ngân hàng trả chấp thuận, chấp thuận một phần hoặc từ chối.
5. Nếu chấp thuận, ngân hàng tạo khoản giữ hoặc dành hạn mức theo quy tắc.
6. Người bán cung cấp hàng hóa/dịch vụ và quyết định hoàn tất, hủy hoặc điều chỉnh giao dịch.
7. Người bán gửi dữ liệu bù trừ/đòi tiền.
8. Các bên đối chiếu dữ liệu, xử lý sai khác và quyết toán.
9. Ngân hàng phát hành ghi sổ số tiền thực tế, giải phóng phần giữ còn dư và cập nhật số dư/hạn mức.

Không phải giao dịch nào cũng có đầy đủ các bước giống nhau. Một số giao dịch được hoàn tất ngay, một số giao dịch cần đặt cọc trước rồi hoàn tất sau; một số giao dịch ngoại tuyến hoặc xử lý dự phòng có thể không có cấp phép trực tuyến theo luồng thông thường.

### Trạng thái cấp phép và trạng thái tài chính

| Trạng thái | Ý nghĩa | Tác động đến tiền/hạn mức |
|---|---|---|
| Đã tiếp nhận yêu cầu | Ngân hàng nhận yêu cầu, đang kiểm tra | Chưa kết luận có giữ |
| Được chấp thuận | Ngân hàng cho phép tiếp tục | Tạo giữ/dành hạn mức nếu loại giao dịch yêu cầu |
| Chấp thuận một phần | Chỉ một phần số tiền được chấp thuận | Chỉ giữ phần được chấp thuận |
| Bị từ chối | Không cấp phép | Không tạo khoản giữ mới |
| Đã đảo cấp phép | Người bán/ngân hàng gửi thông điệp đảo phù hợp | Giải phóng khoản giữ còn hiệu lực theo số tiền đảo |
| Chờ bù trừ | Đã cấp phép nhưng chưa nhận dữ liệu hoàn tất | Khoản giữ có thể vẫn còn |
| Đã nhận bù trừ | Dữ liệu đòi tiền đã đến | Đối chiếu số tiền và điều kiện trước ghi sổ |
| Đã ghi sổ | Số tiền thực tế đã được hạch toán | Cập nhật dư nợ/số dư; tất toán khoản giữ liên quan |
| Đã hoàn tiền | Có giao dịch hoàn sau khi ghi sổ | Ghi Có/giảm dư nợ theo giao dịch hoàn |
| Chưa rõ kết quả | Chưa xác định được trạng thái cuối | Tra soát; không tự tạo giao dịch mới |

Chấp thuận là trạng thái cho phép giao dịch tiếp tục, không phải trạng thái đã quyết toán. Đã đảo cấp phép cũng khác với hoàn tiền: đảo thường xử lý khoản giữ trước khi ghi sổ, còn hoàn tiền là một giao dịch ghi Có sau khi khoản mua đã được ghi sổ.

## 5. Giao dịch hoàn tất với số tiền thấp hơn hoặc cao hơn khoản giữ

Số tiền cấp phép có thể là số ước tính hoặc số tối đa dự kiến. Số tiền cuối cùng được xác định khi người bán hoàn tất dịch vụ và gửi bù trừ.

### Số tiền cuối thấp hơn khoản giữ

Ví dụ, khách sạn cấp phép giữ 5.000.000 VND cho chi phí dự kiến. Khi trả phòng, số thực tế là 4.300.000 VND.

- Ngân hàng ghi sổ 4.300.000 VND.
- Khoản giữ 5.000.000 VND được tất toán.
- Phần chênh 700.000 VND được giải phóng.
- Chủ thẻ không bị ghi nợ 5.000.000 và thêm 4.300.000 VND.

### Số tiền cuối cao hơn khoản giữ

Ví dụ, nhà hàng cấp phép 1.000.000 VND trước tip, sau đó số cuối là 1.150.000 VND. Ngân hàng phải kiểm tra loại giao dịch, quy tắc mạng thẻ, ngưỡng chênh lệch và việc có cần cấp phép bổ sung hay không.

Tùy loại giao dịch và thỏa thuận:

- Người bán có thể gửi yêu cầu tăng thêm (incremental authorization) để xin cấp phép phần bổ sung.
- Mạng thẻ có thể cho phép một mức chênh lệch nhất định cho một số ngành hàng.
- Dữ liệu bù trừ có thể đến với số tiền khác nhưng được xử lý theo quy tắc ngoại lệ của tuyến.
- Phần vượt có thể bị từ chối hoặc đưa vào tra soát nếu không đáp ứng điều kiện.

Không tự áp dụng một tỷ lệ chênh lệch cho mọi ngành hàng. Ngân hàng phải cấu hình theo quy tắc sản phẩm/mạng thẻ và phân loại giao dịch. Cũng không được coi phần vượt đã được khách hàng phê duyệt nếu không có căn cứ cấp phép hoặc điều khoản phù hợp.

### Tăng thêm khoản cấp phép

Một giao dịch đặt phòng hoặc thuê xe có thể phát sinh thêm ngày lưu trú, nhiên liệu, phí dịch vụ hoặc thiệt hại. Người bán có thể gửi yêu cầu cấp phép tăng thêm gắn với giao dịch ban đầu.

Ngân hàng cần kiểm tra:

- Yêu cầu tăng thêm có tham chiếu đúng giao dịch gốc không?
- Tổng số tiền đã được cấp phép và phần tăng thêm có vượt giới hạn không?
- Thẻ/tài khoản còn đủ số dư/hạn mức tại thời điểm yêu cầu không?
- Chủ thẻ có cần xác thực hoặc thông báo bổ sung theo sản phẩm không?
- Khoản giữ cũ được cập nhật hay khoản giữ tăng thêm được tạo riêng?

Nếu phần tăng thêm bị từ chối, khoản cấp phép ban đầu vẫn phải được xử lý theo trạng thái riêng. Không xóa khoản giữ gốc chỉ vì yêu cầu tăng thêm thất bại.

## 6. Giao dịch đặt cọc và hoàn tất sau

Một số ngành hàng không biết số tiền cuối cùng tại thời điểm chủ thẻ cung cấp thẻ. Khi đó, người bán gửi yêu cầu cấp phép trước (pre-authorization) để giữ tiền hoặc hạn mức; sau khi dịch vụ hoàn tất mới gửi số tiền cuối cùng.

### Khách sạn

Khách sạn có thể giữ khoản ước tính cho tiền phòng và chi phí phát sinh. Khi trả phòng, người bán gửi số tiền thực tế. Nếu số thực tế thấp hơn, phần dư được giải phóng. Nếu cao hơn, cần cấp phép tăng thêm hoặc áp dụng quy tắc chênh lệch phù hợp.

Không được coi khoản giữ ban đầu là khoản thu cuối cùng. Cũng không được giải phóng toàn bộ khoản giữ chỉ vì khách đã trả phòng nếu chưa có dữ liệu hoàn tất/đảo và quy tắc hết hạn chưa được áp dụng.

### Thuê xe

Tiền giữ có thể bao gồm chi phí thuê dự kiến và khoản bảo đảm. Số tiền cuối có thể thay đổi theo số ngày thuê, nhiên liệu, phí trả xe khác địa điểm hoặc chi phí hợp lệ khác. Hồ sơ phải liên kết yêu cầu cấp phép ban đầu, các lần tăng thêm và số tiền hoàn tất cuối.

### Nhà hàng và tiền tip

Tùy thị trường và quy tắc mạng thẻ, số tiền cấp phép có thể chưa bao gồm tiền tip. Khi người bán gửi số tiền cuối cùng, ngân hàng cần phân loại đúng loại giao dịch và kiểm tra chênh lệch theo quy tắc. Không tự xem mọi phần tăng thêm là gian lận hoặc tự cho phép mọi mức tăng.

### Giao dịch có nhiều lần hoàn tất

Một khoản cấp phép có thể được hoàn tất một lần hoặc nhiều lần nếu loại giao dịch và quy tắc tuyến cho phép, ví dụ giao hàng nhiều đợt hoặc dịch vụ thực hiện từng phần. Tổng các lần đòi tiền phải được kiểm soát theo số đã cấp phép, phần tăng thêm được chấp thuận và giới hạn áp dụng. Một lần hoàn tất bị gửi lại không được tạo thêm lần ghi sổ.

## 7. Đảo cấp phép, hủy giao dịch và giải phóng khoản giữ

Đảo cấp phép (authorization reversal) là thông điệp cho biết giao dịch đã được cấp phép sẽ không tiếp tục hoặc chỉ tiếp tục với số tiền thấp hơn. Khi nhận được thông điệp đảo hợp lệ và ghép đúng giao dịch gốc, ngân hàng giải phóng toàn bộ hoặc một phần khoản giữ.

### Đảo toàn bộ

Nếu người bán hủy đơn trước khi giao hàng và gửi đảo toàn bộ:

- Giữ nguyên hồ sơ cấp phép gốc.
- Đối chiếu thông điệp đảo với mã giao dịch, người bán, số tiền và đồng tiền.
- Giải phóng khoản giữ tương ứng.
- Cập nhật trạng thái thành đã đảo/hủy trước ghi sổ.
- Không tạo bút toán ghi Có như một khoản hoàn tiền nếu chưa có ghi nợ thực tế.

### Đảo một phần

Nếu khoản giữ ban đầu là 2.000.000 VND và người bán xác nhận chỉ sử dụng 1.500.000 VND, phần 500.000 VND có thể được giải phóng theo thông điệp đảo một phần hoặc quy tắc hoàn tất. Ngân hàng phải bảo đảm phần còn lại được liên kết với giao dịch sẽ ghi sổ.

### Hủy tại điểm bán không đồng nghĩa đã đảo

Nhân viên cửa hàng có thể bấm hủy trên thiết bị nhưng thông điệp đảo chưa được gửi hoặc chưa được ngân hàng nhận. Khi đó khoản giữ có thể vẫn còn hiển thị. Ngân hàng cần tra cứu thông điệp và áp dụng thời hạn giữ theo quy tắc, không khẳng định khoản tiền đã được giải phóng chỉ dựa trên lời xác nhận tại quầy.

### Đảo khác hoàn tiền

| Tiêu chí | Đảo cấp phép | Hoàn tiền |
|---|---|---|
| Thời điểm | Trước khi giao dịch được ghi sổ cuối cùng | Sau khi giao dịch đã được ghi sổ |
| Tác động chính | Giải phóng khoản giữ | Tạo giao dịch ghi Có/giảm dư nợ |
| Bút toán | Thường không đảo một khoản ghi nợ đã ghi sổ vì chưa có ghi nợ cuối | Có bút toán hoàn tiền riêng |
| Liên kết | Mã cấp phép gốc | Mã giao dịch mua gốc và mã hoàn |
| Tra soát | Đối chiếu khoản giữ và thông điệp đảo | Đối chiếu giao dịch mua, hoàn tiền và số tiền thực nhận |

Nếu giao dịch mua đã ghi sổ, người bán cần thực hiện hoàn tiền theo quy trình. Không dùng đảo cấp phép để xóa bút toán đã ghi sổ.

## 8. Hết hạn khoản giữ và giao dịch đến muộn

Khoản giữ không tồn tại vô thời hạn. Ngân hàng áp dụng thời hạn theo loại giao dịch, mạng thẻ, sản phẩm và thỏa thuận. Khi hết hạn mà chưa có dữ liệu hoàn tất hoặc đảo, khoản giữ có thể được giải phóng để số dư khả dụng/hạn mức trở lại.

Tuy nhiên, giải phóng khoản giữ không nhất thiết hủy nghĩa vụ thanh toán của người bán. Dữ liệu bù trừ có thể đến sau thời điểm giữ hết hạn và vẫn có thể được xử lý theo quy tắc áp dụng. Khi đó:

- Ngân hàng phải xác định dữ liệu bù trừ có liên quan đến cấp phép cũ không.
- Kiểm tra thời hạn gửi bù trừ, số tiền, người bán, đồng tiền và quy tắc giao dịch đến muộn.
- Không tạo khoản giữ mới chỉ để thay thế một khoản giữ đã hết hạn nếu không có yêu cầu cấp phép hợp lệ.
- Nếu giao dịch được ghi sổ sau khi đã giải phóng khoản giữ, số dư tài khoản hoặc hạn mức có thể bị giảm tại thời điểm ghi sổ; cần áp dụng chính sách xử lý số dư âm/vượt hạn mức.
- Giải thích rõ với chủ thẻ rằng giao dịch hiển thị lại có thể là khoản mua cũ được gửi bù trừ, không nhất thiết là một lần mua mới.

### Không giữ tiền hai lần khi có giao dịch đến muộn

Nếu khoản giữ cũ đã hết hạn nhưng giao dịch gốc vẫn còn khả năng được bù trừ, ngân hàng cần duy trì khả năng tra cứu lịch sử cấp phép và đối chiếu với dữ liệu bù trừ. Không được coi dữ liệu đến muộn là một giao dịch mới chỉ vì khoản giữ không còn trong danh sách giữ đang hiệu lực.

### Thời hạn giải phóng

Thời hạn giữ cần được quản lý theo nhóm giao dịch và nguồn quy tắc. Không dùng một con số ngày chung cho mua hàng POS, khách sạn, thuê xe, giao dịch ngoại tệ và giao dịch dự phòng. Khi thay đổi thời hạn, cần lưu phiên bản chính sách, ngày hiệu lực và cách xử lý khoản giữ đang tồn tại.

## 9. Giao dịch từ chối, chấp thuận một phần và giao dịch dự phòng

### Từ chối cấp phép

Giao dịch có thể bị từ chối do thẻ bị khóa, hết hạn, không đủ số dư/hạn mức, vượt giới hạn, sai dữ liệu hoặc rủi ro. Nếu từ chối trước khi giữ, không được làm giảm số dư khả dụng hoặc hạn mức. Nếu đã có khoản giữ tạm thời do xử lý trước đó, cần giải phóng theo trạng thái và tránh để khoản giữ treo.

Không nên thông báo cho chủ thẻ một lý do nhạy cảm thuộc kiểm soát gian lận/tuân thủ nếu chính sách không cho phép. Nội dung phản hồi cần phù hợp mã phản hồi và quy định của ngân hàng.

### Chấp thuận một phần

Một số luồng hỗ trợ chấp thuận số tiền thấp hơn số tiền yêu cầu. Ví dụ, yêu cầu mua hàng 1.000.000 VND nhưng số dư khả dụng chỉ đủ 700.000 VND. Nếu giao dịch được chấp thuận một phần 700.000 VND:

- Chỉ giữ 700.000 VND.
- Người bán phải nhận biết và chấp nhận khoản chấp thuận một phần theo quy tắc.
- Phần 300.000 VND còn thiếu phải được thanh toán bằng phương thức khác hoặc xử lý theo thỏa thuận.
- Không ghi sổ 1.000.000 VND nếu chỉ có 700.000 VND được chấp thuận và hoàn tất.

Không phải mọi loại thẻ, giao dịch hoặc mạng thẻ đều hỗ trợ chấp thuận một phần. Nếu không hỗ trợ, ngân hàng trả kết quả theo quy tắc từ chối.

### Giao dịch dự phòng/stand-in

Khi ngân hàng phát hành không phản hồi trong thời gian cho phép, mạng thẻ hoặc bên xử lý có thể cấp phép dự phòng theo tham số đã thỏa thuận (stand-in processing). Giao dịch có thể được chấp thuận dựa trên giới hạn và dữ liệu rủi ro có sẵn, sau đó ngân hàng phát hành nhận dữ liệu để ghi nhận và đối soát.

Ngân hàng cần xác định:

- Loại giao dịch nào được phép cấp phép dự phòng.
- Giới hạn số tiền, số lần và nhóm thẻ/đơn vị chấp nhận.
- Cách xử lý khi giao dịch dự phòng đến bù trừ.
- Cách cập nhật số dư/hạn mức khi thông tin đến sau.
- Trách nhiệm khi số dư không đủ hoặc thẻ lẽ ra phải bị chặn.

Không coi giao dịch dự phòng là giao dịch bị từ chối chỉ vì hệ thống phát hành không ghi nhận cấp phép trực tuyến tại thời điểm mua. Cũng không bỏ qua đối soát vì giao dịch được chấp thuận bởi bên xử lý dự phòng.

### Giao dịch ngoại tuyến/store-and-forward

Một số thiết bị có thể lưu giao dịch để gửi sau khi kết nối trở lại. Trong thời gian ngoại tuyến, ngân hàng có thể chưa cấp phép trực tuyến và chưa tạo khoản giữ. Khi dữ liệu đến, ngân hàng phải kiểm tra loại giao dịch, giới hạn ngoại tuyến, thời hạn và trách nhiệm theo thỏa thuận. Rủi ro thiếu số dư/hạn mức có thể cao hơn vì chủ thẻ đã sử dụng tiền cho giao dịch khác.

## 10. Hạn mức thẻ và quyền sử dụng

Khoản giữ ảnh hưởng trực tiếp đến khả năng sử dụng thẻ. Ngân hàng phải xác định đúng loại hạn mức và mức đã sử dụng tại thời điểm cấp phép.

### Các loại hạn mức

| Loại hạn mức | Ví dụ kiểm soát |
|---|---|
| Hạn mức tín dụng tổng | Tổng dư nợ và khoản giữ không vượt mức sử dụng cho phép |
| Hạn mức mua hàng | Giới hạn giá trị giao dịch mua theo ngày/tháng |
| Hạn mức tiền mặt | Rút tiền ATM/ứng tiền mặt theo ngày hoặc kỳ |
| Hạn mức mỗi giao dịch | Số tiền tối đa cho một lần cấp phép |
| Hạn mức kênh | POS, thương mại điện tử, contactless, giao dịch qua ứng dụng |
| Hạn mức địa lý/loại tiền | Quốc gia, khu vực hoặc đồng tiền được phép |
| Hạn mức theo ngành hàng | Nhóm đơn vị chấp nhận được phép hoặc bị giới hạn |
| Hạn mức thẻ phụ | Giới hạn được phân bổ cho từng thẻ phụ trong tài khoản chính |
| Hạn mức doanh nghiệp | Giới hạn theo công ty, phòng ban, nhân viên hoặc trung tâm chi phí |

Khi cấp phép, ngân hàng phải kiểm tra tổng các khoản đã ghi sổ và giữ chỗ theo đúng loại hạn mức. Một giao dịch có thể đồng thời tiêu thụ hạn mức mua hàng theo ngày và hạn mức tín dụng tổng; không chỉ kiểm tra một hạn mức rồi bỏ qua hạn mức còn lại.

### Thẻ phụ và thẻ doanh nghiệp

Thẻ phụ có thể dùng chung hạn mức tài khoản chính hoặc có hạn mức riêng. Nếu nhiều thẻ phụ cùng giao dịch, ngân hàng cần tính cả tổng sử dụng của tài khoản chính và giới hạn riêng từng thẻ.

Với thẻ doanh nghiệp, người quản lý có thể đặt giới hạn theo nhân viên, loại chi phí, ngành hàng hoặc thời gian. Cấp phép kiểm tra quyền sử dụng đã cấu hình; quy trình duyệt chi phí sau giao dịch của doanh nghiệp là bước khác. Không coi cấp phép thành công là bằng chứng hóa đơn/chi phí đã được doanh nghiệp chấp nhận quyết toán.

### Thay đổi hạn mức khi khoản giữ còn tồn

Nếu hạn mức giảm trong lúc có khoản giữ đang hiệu lực, ngân hàng cần xác định:

- Có cho phép hạn mức mới thấp hơn tổng dư nợ và khoản giữ hiện tại không?
- Giao dịch đã được cấp phép trước đó có tiếp tục được hoàn tất không?
- Các giao dịch mới bị từ chối hay chỉ phần vượt bị hạn chế?
- Có cần thông báo chủ thẻ hoặc quản trị viên doanh nghiệp không?

Không xóa khoản giữ cũ chỉ để làm tổng sử dụng thấp hơn hạn mức mới. Việc thay đổi phải theo điều khoản thẻ và quyết định quản lý hạn mức.

## 11. Giao dịch ngoại tệ và chênh lệch số tiền

Khi chủ thẻ thanh toán bằng đồng tiền khác đồng tiền tài khoản hoặc đồng tiền thẻ, số tiền cấp phép có thể được quy đổi theo tỷ giá tại thời điểm xử lý. Số tiền ghi sổ có thể khác do tỷ giá, thời điểm bù trừ, phí chuyển đổi hoặc cách làm tròn.

### Hai mốc quy đổi

| Mốc | Ý nghĩa |
|---|---|
| Cấp phép | Tạo khoản giữ ước tính theo số tiền và tỷ giá áp dụng ở thời điểm cấp phép |
| Bù trừ/ghi sổ | Xác định số tiền cuối cùng theo dữ liệu bù trừ và quy tắc quy đổi/biểu phí |

Ví dụ, giao dịch mua 100 EUR được cấp phép với số tiền quy đổi tạm tính 2.700.000 VND. Khi bù trừ, số tiền quy đổi theo tỷ giá áp dụng là 2.735.000 VND và phí ngoại tệ là 27.350 VND nếu biểu phí quy định thu riêng. Ngân hàng phải thể hiện rõ:

- Số tiền nguyên tệ 100 EUR.
- Số tiền VND tạm giữ.
- Số tiền VND thực ghi sổ.
- Phí ngoại tệ và cách tính.
- Chênh lệch giữa khoản giữ và số tiền cuối.

Không coi chênh lệch quy đổi là một giao dịch mua thứ hai. Không thu phí hai lần do yêu cầu cấp phép bị gửi lại.

### Chọn đồng tiền thanh toán

Một số điểm bán cho phép chủ thẻ chọn trả bằng đồng tiền địa phương hoặc đồng tiền của thẻ (dynamic currency conversion). Nếu chủ thẻ chọn đồng tiền thẻ, tỷ giá và phí có thể do bên cung cấp dịch vụ chuyển đổi áp dụng; nếu chọn đồng tiền địa phương, quy tắc quy đổi của mạng thẻ/ngân hàng có thể áp dụng. Lựa chọn phải được chủ thẻ xác nhận và lưu trong dữ liệu giao dịch.

Nếu lựa chọn đồng tiền thay đổi giữa cấp phép và bù trừ, ngân hàng cần kiểm tra quy tắc của tuyến; không tự coi đây là retry nguyên trạng.

## 12. Các trường hợp đặc biệt ảnh hưởng đến khoản giữ

### Giao dịch không tiếp xúc và giao dịch trực tuyến

Thẻ không tiếp xúc, giao dịch qua ví điện tử/token và thương mại điện tử có thể có phương thức xác thực khác nhau. Dù cách xác thực khác, nếu giao dịch được cấp phép và cần giữ tiền, số tiền giữ phải liên kết với đúng giao dịch và token/thẻ nguồn. Việc đổi token hoặc thiết bị không tự tạo giao dịch mua mới.

### Giao dịch định kỳ và giao dịch do người bán khởi tạo

Giao dịch định kỳ hoặc giao dịch do người bán khởi tạo theo ủy quyền có thể được gửi khi chủ thẻ không trực tiếp thao tác ở thời điểm đó. Ngân hàng cần kiểm tra dấu hiệu ủy quyền, trạng thái thẻ, hạn mức và quy tắc cho loại giao dịch. Không yêu cầu một lần xác thực chủ thẻ mới cho mọi lần thu nếu mô hình ủy quyền và quy tắc cho phép xử lý định kỳ; nhưng phải xử lý đúng trường hợp ủy quyền đã bị hủy hoặc thẻ bị chặn.

### Giao dịch ATM

Rút tiền ATM thường là giao dịch tài chính có yêu cầu cấp phép và ghi nợ theo luồng tiền mặt, không nhất thiết vận hành như khoản giữ mua hàng chờ người bán hoàn tất. Nếu ATM báo không nhả tiền nhưng tài khoản đã bị ghi nợ, cần tra soát trạng thái ATM, nhật ký tiền mặt và thông điệp đảo/điều chỉnh. Không giải phóng khoản giữ hoặc ghi Có lại chỉ dựa trên lời báo của chủ thẻ khi chưa kiểm tra kết quả thực tế.

### Giao dịch hoàn tiền

Hoàn tiền là giao dịch ghi Có riêng liên kết với giao dịch mua gốc. Số tiền hoàn có thể bằng hoặc nhỏ hơn số tiền mua; hoàn một phần phải cập nhật đúng dư nợ/số dư. Nếu khoản mua chưa ghi sổ và chỉ còn khoản giữ, người bán nên gửi đảo cấp phép phù hợp thay vì hoàn tiền theo một giao dịch chưa được ghi sổ.

## 13. Bút toán và biến động tài khoản

Hạch toán cụ thể phụ thuộc sơ đồ tài khoản và mốc ghi sổ của ngân hàng. Cần phân biệt khoản giữ mang tính ghi nhớ với bút toán tài chính thực tế.

### Khi cấp phép thẻ ghi nợ

Nếu ngân hàng chỉ tạo khoản giữ, không ghi nợ tài khoản tiền gửi ngay:

- Không phát sinh bút toán Nợ tiền gửi khách hàng cho số tiền mua.
- Tạo bản ghi giữ tiền/ghi nhớ để giảm số dư khả dụng.
- Lưu số tiền, đồng tiền, thời hạn và mã cấp phép.

Một số hệ thống có sổ phụ hoặc tài khoản ghi nhớ cho khoản giữ; đây không phải khoản doanh thu hay khoản phải trả đã quyết toán.

### Khi bù trừ và ghi sổ thẻ ghi nợ

Giả sử giao dịch cuối cùng là 4.200.000 VND:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán của chủ thẻ | Nợ | 4.200.000 VND |
| Phải trả thanh toán thẻ/clearing | Có | 4.200.000 VND |

Sau khi ghi sổ, khoản giữ gốc 4.500.000 VND được tất toán và phần chênh 300.000 VND được giải phóng. Không ghi nợ thêm 4.200.000 VND trên khoản giữ đã trừ vào số dư khả dụng.

### Khi ghi sổ thẻ tín dụng

Theo mô hình hạch toán minh họa, ngân hàng ghi nhận khoản phải thu chủ thẻ và nghĩa vụ thanh toán cho bên chấp nhận:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Phải thu chủ thẻ/dư nợ thẻ | Nợ | 7.500.000 VND |
| Phải trả thanh toán thẻ/clearing | Có | 7.500.000 VND |

Khoản giữ hạn mức 8.000.000 VND được tất toán; dư nợ đã ghi sổ tăng 7.500.000 VND và phần chênh 500.000 VND được giải phóng. Không cộng cả 8 triệu giữ và 7,5 triệu ghi sổ thành dư nợ 15,5 triệu.

### Khi đảo trước ghi sổ

Nếu giao dịch 2.000.000 VND bị hủy và ngân hàng nhận đảo hợp lệ trước khi ghi sổ:

- Giải phóng khoản giữ 2.000.000 VND.
- Không tạo bút toán hoàn tiền nếu chưa có khoản ghi nợ.
- Lưu liên kết giữa thông điệp đảo và cấp phép gốc.

### Khi hoàn sau ghi sổ

Nếu giao dịch mua 2.000.000 VND đã ghi sổ và người bán hoàn 500.000 VND:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Phải trả thanh toán thẻ/clearing | Nợ | 500.000 VND |
| Tiền gửi thanh toán của chủ thẻ hoặc giảm phải thu chủ thẻ | Có | 500.000 VND |

Tác động thực tế đến tài khoản tiền gửi hoặc dư nợ phụ thuộc thẻ ghi nợ hay tín dụng và quy trình ghi sổ. Khoản hoàn phải có mã riêng và tham chiếu giao dịch mua gốc.

## 14. Retry, giao dịch trùng và hai khoản mua hợp lệ

Chủ thẻ hoặc đơn vị chấp nhận có thể gửi lại yêu cầu cấp phép khi không nhận được phản hồi. Ngân hàng cần phân biệt retry cùng một giao dịch với hai giao dịch mua độc lập có cùng số tiền và cùng người bán.

| Tình huống | Dấu hiệu nghiệp vụ | Kết quả đúng |
|---|---|---|
| Retry cùng yêu cầu cấp phép | Cùng mã tham chiếu giao dịch, cùng thẻ/token, người bán, số tiền, đồng tiền và nội dung | Trả kết quả cấp phép gốc; không tạo khoản giữ thứ hai |
| Cùng mã nhưng số tiền thay đổi | Payload khác số tiền gốc | Báo xung đột; không ghi đè khoản giữ |
| Cùng mã nhưng đổi đơn vị chấp nhận hoặc đồng tiền | Đích nhận/điều kiện khác | Báo xung đột; không cấp phép như retry |
| Hai lần mua độc lập | Hai tham chiếu giao dịch riêng, mỗi lần có hành vi mua riêng | Kiểm tra và giữ tiền/hạn mức riêng nếu đủ điều kiện |
| Một lần mua có cấp phép tăng thêm | Tham chiếu tăng thêm gắn với giao dịch gốc và loại giao dịch hỗ trợ | Cập nhật tổng giữ theo quy tắc; không coi là lần mua mới |
| Một giao dịch được bù trừ nhiều phần | Nhiều lần hoàn tất hợp lệ cùng liên kết cấp phép gốc | Tổng bù trừ không vượt phạm vi được phép |
| Người bán gửi lại dữ liệu bù trừ | Cùng mã giao dịch bù trừ và nội dung | Không ghi sổ lần hai |

Ví dụ, chủ thẻ mua hàng 1.500.000 VND tại cửa hàng A. Yêu cầu cấp phép bị timeout ở thiết bị bán hàng và được gửi lại cùng tham chiếu. Ngân hàng phải trả kết quả gốc và chỉ có một khoản giữ 1.500.000 VND.

Nếu chủ thẻ thực sự quay lại mua một món hàng khác cũng trị giá 1.500.000 VND, giao dịch thứ hai có tham chiếu riêng. Đây là giao dịch hợp lệ khác và có thể tạo khoản giữ thứ hai nếu đủ số dư/hạn mức. Không dùng riêng số tiền, người bán và thời gian gần nhau để kết luận trùng.

### Retry sau khi đã ghi sổ

Nếu dữ liệu bù trừ đã được ghi sổ, việc gửi lại cùng dữ liệu không được tạo bút toán Nợ/Có lần hai. Nếu cùng mã nhưng số tiền hoặc người bán thay đổi, phải báo xung đột hoặc xử lý theo quy trình điều chỉnh được cho phép. Không sửa bản ghi giao dịch đã ghi sổ để thay thế bằng nội dung mới.

## 15. Giao dịch chưa rõ kết quả và đối soát cuối ngày

Timeout có thể xảy ra trước khi cấp phép, sau khi khoản giữ được tạo, sau khi người bán gửi bù trừ hoặc khi ngân hàng đang cập nhật kết quả. Ngân hàng không được suy luận thất bại chỉ từ việc thiết bị bán hàng hoặc ứng dụng chưa nhận được phản hồi.

### Dữ liệu cần tra cứu

| Nguồn | Thông tin cần đối chiếu |
|---|---|
| Hồ sơ thẻ | Thẻ/token, trạng thái, tài khoản/hạn mức liên kết |
| Yêu cầu cấp phép | Mã tham chiếu, số tiền, đồng tiền, người bán, thời điểm, kết quả |
| Khoản giữ | Số tiền, thời điểm tạo, số đã giải phóng, số còn hiệu lực, thời hạn |
| Dữ liệu đảo | Mã giao dịch gốc, số tiền đảo, người gửi, thời điểm nhận |
| Dữ liệu bù trừ | Mã giao dịch, số tiền thực tế, đồng tiền, ngày giao dịch và người bán |
| Sổ chi tiết | Số dư đầu, khoản giữ, bút toán ghi nợ/ghi Có và số dư cuối |
| Sổ cái/clearing | Khoản phải trả thanh toán thẻ, quyết toán và điều chỉnh |
| Tra soát | Mã hồ sơ, chủ sở hữu, nguyên nhân, tuổi tồn và kết quả |

### Quy trình xử lý

1. Tìm giao dịch theo mã tham chiếu cấp phép và định danh thẻ/token trong phạm vi cho phép.
2. Xác định yêu cầu đã được chấp thuận, từ chối hay chấp thuận một phần.
3. Kiểm tra khoản giữ có được tạo, đã bị đảo, đã hết hạn hay đã chuyển thành ghi sổ.
4. Tra cứu dữ liệu bù trừ theo tham chiếu gốc và người bán.
5. Nếu bù trừ đã ghi sổ, trả kết quả gốc; không tạo khoản giữ hoặc bút toán lần hai.
6. Nếu đã đảo và chưa ghi sổ, xác nhận khoản giữ được giải phóng; không tạo giao dịch hoàn giả.
7. Nếu khoản giữ hết hạn nhưng dữ liệu bù trừ đến sau, đánh giá theo quy tắc giao dịch đến muộn; không coi là giao dịch mua mới chỉ vì không còn hold.
8. Nếu chưa rõ, giữ hồ sơ tra soát và trạng thái riêng; không gửi lệnh cấp phép mới với nội dung đã thay đổi dưới cùng mã.
9. Nếu chủ thẻ khiếu nại không nhận hàng/không nhận tiền ATM, xử lý theo quy trình tra soát giao dịch và chứng cứ của điểm chấp nhận/ATM.

### Đối soát cuối ngày

| Lớp đối chiếu | Nội dung |
|---|---|
| Cấp phép | Tổng yêu cầu, chấp thuận, chấp thuận một phần, từ chối và giao dịch dự phòng |
| Khoản giữ | Số dư giữ đầu kỳ, giữ mới, tăng thêm, đảo/giải phóng, chuyển ghi sổ và tồn cuối kỳ |
| Bù trừ | Số giao dịch, tổng tiền theo đồng tiền, giao dịch đến muộn, giao dịch không khớp cấp phép |
| Tài khoản thẻ | Ghi nợ thẻ ghi nợ, tăng dư nợ thẻ tín dụng, phí và hoàn tiền |
| Clearing/quyết toán | Số phải trả mạng thẻ/ngân hàng thanh toán, số đã quyết toán và chênh lệch |
| Tra soát | Giao dịch chưa rõ, khoản giữ quá hạn, giao dịch bị gửi trùng và khoản điều chỉnh |

Phải giải thích được:

Khoản giữ cuối kỳ = Khoản giữ đầu kỳ + Giữ mới + Tăng thêm - Đảo/giải phóng - Phần giữ được tất toán khi ghi sổ

Và theo từng giao dịch:

Số tiền đã ghi sổ = Số tiền bù trừ được chấp nhận, sau điều chỉnh hợp lệ

Các công thức cần áp dụng theo đồng tiền và loại giao dịch; không cộng số tiền khác đồng tiền trước khi quy đổi theo quy tắc. Nếu một khoản giữ đã được tất toán bằng ghi sổ, không tiếp tục tính khoản đó trong số dư giữ cuối kỳ.

## 16. Tải cao, độ trễ và tính đúng của số dư

Trong giờ cao điểm, nhiều giao dịch thẻ có thể đến cùng lúc trên một tài khoản hoặc một thẻ. Nếu hai yêu cầu độc lập cùng đọc một số dư cũ, ngân hàng có thể chấp thuận tổng số tiền vượt số dư khả dụng hoặc hạn mức.

Các yêu cầu nghiệp vụ:

- Mỗi giao dịch cấp phép có định danh ổn định và phạm vi duy nhất rõ ràng.
- Retry cùng nội dung trả lại cùng kết quả và không tạo khoản giữ thứ hai.
- Cùng mã với nội dung thay đổi phải bị phát hiện là xung đột trước khi tạo tác động tài chính.
- Hai giao dịch mua độc lập có mã riêng phải được kiểm tra và giữ tiền riêng.
- Việc tạo, tăng, giảm và giải phóng khoản giữ phải được phản ánh nhất quán trong số dư khả dụng/hạn mức.
- Ghi sổ phải tất toán khoản giữ liên quan đúng một lần; không vừa giữ vừa ghi nợ cùng số tiền sau khi đã chuyển trạng thái.
- Các khoản giữ hết hạn, giao dịch đến muộn, giao dịch dự phòng và giao dịch ngoại tuyến phải có quy tắc riêng.
- Dữ liệu bù trừ không khớp phải vào hàng đợi đối soát với mã tham chiếu và chủ sở hữu.

### Độ trễ và SLA

Đo riêng:

1. Thời gian nhận và kiểm tra yêu cầu cấp phép.
2. Thời gian đánh giá thẻ, số dư/hạn mức và rủi ro.
3. Thời gian phản hồi cho ngân hàng thanh toán/mạng thẻ.
4. Thời gian cập nhật khoản giữ và số dư khả dụng.
5. Thời gian nhận dữ liệu đảo và giải phóng khoản giữ.
6. Thời gian nhận bù trừ, ghi sổ và cập nhật hạn mức.
7. Thời gian đối soát giao dịch chưa rõ hoặc đến muộn.

SLA nên quy định p95/p99, thông lượng theo kênh và loại giao dịch, tỷ lệ timeout, số khoản giữ quá hạn và tuổi tồn tra soát. Mục tiêu cụ thể phụ thuộc cam kết của ngân hàng và mạng thẻ. Không đánh giá đạt chỉ bằng tốc độ phản hồi nếu số dư khả dụng sai, khoản giữ bị nhân đôi hoặc giao dịch bù trừ ghi sổ hai lần.

### Hai giao dịch độc lập trên cùng tài khoản

Ví dụ tài khoản thẻ ghi nợ có số dư khả dụng 10.000.000 VND. Hai yêu cầu mua độc lập lần lượt là 7.000.000 VND và 5.000.000 VND. Tổng yêu cầu là 12.000.000 VND. Ngân hàng phải cập nhật khoản giữ theo thứ tự/quy tắc đã xác định; không chấp thuận cả hai dựa trên cùng số dư 10 triệu.

Nếu giao dịch 7 triệu bị retry cùng mã, ngân hàng trả kết quả gốc, không giữ thêm 7 triệu. Giao dịch 5 triệu vẫn là yêu cầu độc lập và phải được đánh giá trên số dư khả dụng còn lại sau khi khoản giữ 7 triệu đã được ghi nhận.

## 17. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau kiểm tra cấp phép, giữ tiền/hạn mức, bù trừ, ghi sổ, đảo, hoàn và đối soát. Thời hạn giữ, ngưỡng chênh lệch và khả năng chấp thuận một phần phải lấy từ cấu hình sản phẩm và quy tắc mạng thẻ có hiệu lực.

| Mã | Dữ kiện và thao tác | Kết quả cần đạt |
|---|---|---|
| CT-01 | Thẻ hợp lệ, đủ số dư/hạn mức và giao dịch trong giới hạn | Chấp thuận theo số tiền yêu cầu và tạo khoản giữ nếu loại giao dịch yêu cầu |
| CT-02 | Thẻ bị khóa/báo mất/hết hạn | Từ chối theo quy tắc; không tạo khoản giữ mới |
| CT-03 | Số dư khả dụng không đủ và không hỗ trợ chấp thuận một phần | Từ chối; số dư và khoản giữ không thay đổi |
| CT-04 | Yêu cầu 1.000.000 VND được chấp thuận một phần 700.000 VND | Chỉ giữ 700.000; người bán phải xử lý phần còn thiếu theo quy tắc |
| CT-05 | Tài khoản có số dư 12 triệu, hold cũ 2 triệu, cấp phép mới 4,5 triệu | Số dư ghi sổ vẫn 12 triệu; tổng hold 6,5 triệu; số dư khả dụng 5,5 triệu |
| CT-06 | Hold 4,5 triệu, bù trừ cuối 4,2 triệu | Ghi nợ 4,2 triệu; giải phóng 300.000; không ghi nợ cả 4,5 và 4,2 |
| CT-07 | Thẻ tín dụng hạn mức 50 triệu, dư nợ 10 triệu, hold 5 triệu, cấp phép mới 8 triệu | Hạn mức còn sử dụng giảm từ 35 triệu xuống 27 triệu; dư nợ ghi sổ chưa tăng trước bù trừ |
| CT-08 | Giao dịch tín dụng 8 triệu được bù trừ 7,5 triệu | Dư nợ ghi sổ tăng 7,5 triệu; giải phóng 500.000 hold; không cộng hai lần |
| CT-09 | Người bán hủy giao dịch trước ghi sổ và gửi đảo toàn bộ hợp lệ | Giải phóng hold; không tạo bút toán hoàn tiền nếu chưa ghi nợ |
| CT-10 | Hold 2 triệu nhận đảo một phần 500.000 | Giải phóng đúng 500.000; phần còn lại được theo dõi theo giao dịch gốc |
| CT-11 | Người bán bấm hủy nhưng ngân hàng chưa nhận thông điệp đảo | Không báo đã giải phóng; tiếp tục theo dõi hold và thời hạn |
| CT-12 | Giao dịch mua đã ghi sổ, sau đó người bán hoàn 500.000 | Tạo giao dịch hoàn riêng liên kết giao dịch mua; không dùng reversal cấp phép để xóa bút toán |
| CT-13 | Hold hết hạn nhưng bù trừ đến sau | Kiểm tra quy tắc presentment đến muộn; không coi là giao dịch mua mới chỉ vì hold không còn |
| CT-14 | Giao dịch khách sạn có pre-auth 5 triệu, hoàn tất 4,3 triệu | Ghi sổ 4,3 triệu và giải phóng 700.000 còn lại |
| CT-15 | Giao dịch nhà hàng có cấp phép 1 triệu, số cuối 1,15 triệu | Kiểm tra quy tắc tip/ngưỡng hoặc incremental auth; không tự áp dụng tỷ lệ chung |
| CT-16 | Giao dịch thuê xe có yêu cầu tăng thêm gắn với pre-auth gốc | Kiểm tra đúng giao dịch gốc, hạn mức và số tiền tăng; không tạo lần mua độc lập ngoài căn cứ |
| CT-17 | Một cấp phép được hoàn tất thành hai lần theo quy tắc cho phép | Tổng bù trừ được kiểm soát; không vượt phạm vi được phép |
| CT-18 | Một lần hoàn tất bị gửi lại cùng mã và nội dung | Không ghi sổ lần hai |
| CT-19 | Cùng mã cấp phép nhưng payload thay số tiền | Báo xung đột; không ghi đè khoản giữ gốc |
| CT-20 | Cùng mã nhưng đổi người bán/đồng tiền | Báo xung đột; không cấp phép như retry |
| CT-21 | Cùng mã và cùng nội dung gửi lại sau timeout | Trả kết quả cấp phép gốc; không tạo hold thứ hai |
| CT-22 | Hai lần mua độc lập cùng người bán, cùng số tiền nhưng tham chiếu riêng | Đánh giá và giữ tiền riêng nếu đủ số dư/hạn mức |
| CT-23 | Giao dịch ngoại tệ 100 EUR được giữ tạm tính 2,7 triệu VND, bù trừ 2,735 triệu VND | Ghi sổ theo số tiền quy đổi cuối và phí hợp lệ; giải phóng/chênh lệch được giải thích |
| CT-24 | Chủ thẻ chọn DCC hoặc đồng tiền địa phương | Lưu lựa chọn và áp dụng đúng quy tắc quy đổi; không âm thầm đổi đồng tiền |
| CT-25 | Giao dịch stand-in được chấp thuận khi ngân hàng phát hành không phản hồi | Tiếp nhận và đối soát theo giới hạn stand-in; không loại bỏ khỏi danh sách bù trừ |
| CT-26 | Giao dịch ngoại tuyến được gửi sau khi kết nối lại | Kiểm tra giới hạn, thời hạn và rủi ro; ghi nhận theo quy tắc, không giả định đã có hold trước |
| CT-27 | Nhiều thẻ phụ dùng chung hạn mức chính | Tổng sử dụng gồm dư nợ/hold của các thẻ phụ không vượt hạn mức chính |
| CT-28 | Hạn mức thẻ giảm khi hold đang tồn tại | Áp dụng điều khoản thay đổi hạn mức; không xóa hold cũ để làm đẹp số sử dụng |
| CT-29 | Hai giao dịch độc lập 7 triệu và 5 triệu cùng đến khi khả dụng 10 triệu | Không chấp thuận cả hai dựa trên cùng số dư cũ |
| CT-30 | Giao dịch ATM báo không nhả tiền nhưng tài khoản bị ghi nợ | Tra soát nhật ký ATM và thông điệp đảo/điều chỉnh; chỉ hoàn khi có căn cứ |
| CT-31 | Giao dịch định kỳ do người bán khởi tạo sau khi ủy quyền bị hủy | Kiểm tra trạng thái ủy quyền/thẻ; xử lý theo quy tắc, không mặc định chấp thuận |
| CT-32 | Đối soát hold đầu kỳ, hold mới, tăng thêm, đảo, ghi sổ và tồn cuối | Phương trình khoản giữ khớp theo từng giao dịch và đồng tiền |
| CT-33 | Giao dịch đã ghi sổ nhận lại dữ liệu bù trừ cùng mã | Không ghi Nợ/Có lần hai; trả trạng thái gốc |
| CT-34 | Giao dịch chưa rõ kết quả cuối ngày | Có mã cấp phép, mã bù trừ, số tiền, hold, trạng thái, chủ sở hữu và hạn xử lý |
| CT-35 | Tải cao với nhiều giao dịch trên cùng tài khoản/thẻ | p95/p99 đạt SLA; số dư khả dụng và hạn mức không bị cấp vượt hoặc giữ trùng |
| CT-36 | Hold hết hạn được giải phóng nhưng presentment hợp lệ đến sau | Ghi nhận theo quy tắc đến muộn; số dư/hạn mức cập nhật đúng và có dấu vết |

### Những lỗi nghiệp vụ cần tránh

- Coi cấp phép thành công là giao dịch đã quyết toán hoặc đã ghi sổ.
- Trừ khoản giữ khỏi số dư ghi sổ rồi tiếp tục trừ lần nữa khi bù trừ.
- Cộng cả hold và số tiền đã ghi sổ vào dư nợ sau khi hold đã được tất toán.
- Giữ nguyên toàn bộ khoản cấp phép khi số tiền bù trừ thấp hơn mà không giải phóng phần dư.
- Tự áp dụng một tỷ lệ chênh lệch cho tip, khách sạn, thuê xe và mọi loại giao dịch.
- Coi người bán bấm hủy là ngân hàng đã nhận đảo.
- Dùng reversal cho giao dịch đã ghi sổ thay vì xử lý refund.
- Coi hold hết hạn là bằng chứng nghĩa vụ thanh toán đã bị hủy.
- Gửi lại cùng yêu cầu sau timeout làm tạo thêm hold hoặc ghi sổ hai lần.
- Coi hai lần mua hợp lệ cùng số tiền/người bán là một giao dịch trùng.
- Bỏ qua giao dịch stand-in hoặc ngoại tuyến khi đối soát.
- Đánh giá tải cao chỉ bằng tốc độ cấp phép mà không kiểm tra tính đúng của số dư, hạn mức và khoản giữ.

Một giao dịch thẻ chỉ được đối soát đầy đủ khi ngân hàng nối được yêu cầu cấp phép, khoản giữ, dữ liệu đảo/tăng thêm, dữ liệu bù trừ, bút toán ghi sổ và trạng thái quyết toán. Số dư khả dụng hoặc hạn mức phải phản ánh đúng khoản giữ còn hiệu lực và số tiền đã ghi sổ, để một lần gửi lại không làm giảm tiền hai lần và các giao dịch mua độc lập hợp lệ vẫn được xử lý riêng.
