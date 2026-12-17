# Hạn chế ghi nợ trong khi vẫn tiếp nhận ghi có

Trong một số tình huống, ngân hàng cần ngăn tiền đi ra khỏi tài khoản nhưng vẫn cho phép tiền đi vào. Trạng thái này thường được gọi là **hạn chế ghi nợ** hoặc **debit block**. Tài khoản vẫn có thể nhận lương, tiền chuyển đến, tiền hoàn hoặc khoản thu hợp lệ, trong khi các lệnh rút tiền, chuyển tiền đi, thanh toán thẻ hoặc trích nợ bị từ chối theo phạm vi hạn chế.

Đây là một trạng thái vận hành có chủ đích. Nó khác với việc đóng tài khoản, khóa cả hai chiều ghi nợ và ghi có, phong tỏa toàn bộ tài sản hoặc chỉ tạm ngừng một kênh giao dịch. Nếu hồ sơ chỉ ghi chung “tài khoản bị khóa”, nhân viên vận hành có thể từ chối nhầm khoản tiền đến, hoặc ngược lại vẫn cho phép một khoản tiền đi ra qua kênh chưa được chặn.

Khi áp dụng hạn chế ghi nợ, ngân hàng phải xác định rõ căn cứ, phạm vi, thời điểm hiệu lực, giao dịch nào bị chặn, giao dịch ghi có nào vẫn được tiếp nhận, cách xử lý lệnh đang chờ và điều kiện gỡ hạn chế. Số dư kế toán vẫn phải phản ánh đúng mọi khoản ghi có hợp lệ; số dư được phép sử dụng để ghi nợ phải tuân theo trạng thái hạn chế.

## 1. Phân biệt hạn chế ghi nợ với các trạng thái tài khoản khác

Một tài khoản có thể có nhiều thuộc tính trạng thái cùng lúc: trạng thái vòng đời, trạng thái hoạt động, trạng thái hạn chế giao dịch và trạng thái số dư. Không nên dùng một trường trạng thái duy nhất để diễn đạt tất cả.

| Trạng thái nghiệp vụ | Ghi nợ | Ghi có | Ý nghĩa |
|---|---|---|---|
| Hoạt động bình thường | Cho phép nếu đủ điều kiện | Cho phép nếu đủ điều kiện | Tài khoản được sử dụng theo hợp đồng và hạn mức |
| Hạn chế ghi nợ | Chặn toàn bộ hoặc một phạm vi ghi nợ đã xác định | Tiếp nhận nếu khoản ghi có hợp lệ và chính sách cho phép | Ngăn tiền đi ra nhưng vẫn duy trì khả năng nhận tiền |
| Hạn chế ghi có | Cho phép ghi nợ nếu đủ điều kiện | Chặn, từ chối hoặc xử lý vào tài khoản chờ theo căn cứ | Không nhận thêm tiền vào tài khoản trong phạm vi quyết định |
| Hạn chế cả ghi nợ và ghi có | Chặn theo phạm vi quyết định | Chặn theo phạm vi quyết định | Tài khoản bị hạn chế hai chiều; cần quy tắc riêng cho bút toán điều chỉnh bắt buộc |
| Phong tỏa | Theo nội dung và phạm vi quyết định hợp pháp | Theo nội dung và phạm vi quyết định hợp pháp | Có thể giới hạn một phần hoặc toàn bộ số tiền/tài sản |
| Tạm ngừng một kênh | Chặn giao dịch từ kênh cụ thể | Có thể vẫn nhận từ kênh khác | Không đồng nghĩa tài khoản bị hạn chế ghi nợ trên mọi kênh |
| Đóng tài khoản | Không chấp nhận giao dịch sử dụng tài khoản như tài khoản hoạt động | Không tiếp nhận như tài khoản còn hiệu lực; xử lý khoản đến theo quy trình đóng | Quan hệ tài khoản đã chấm dứt hoặc đang hoàn tất đóng |

**Hạn chế ghi nợ không đồng nghĩa với phong tỏa toàn bộ tài khoản.** Một quyết định có thể yêu cầu chỉ chặn ghi nợ do khách hàng khởi tạo, trong khi khoản ghi có vẫn được hạch toán. Một quyết định pháp lý khác có thể yêu cầu phong tỏa số tiền cụ thể hoặc chặn cả hai chiều. Ngân hàng phải đọc đúng nội dung quyết định và áp dụng đúng loại trạng thái.

### Phạm vi hạn chế có thể khác nhau

Hạn chế ghi nợ cần chỉ rõ phạm vi áp dụng:

- **Theo tài khoản:** chặn ghi nợ trên một tài khoản xác định.
- **Theo khách hàng:** áp dụng trên một nhóm tài khoản hoặc dịch vụ của khách hàng, nếu quyết định cho phép.
- **Theo kênh:** chặn rút tiền ATM, giao dịch tại quầy, ứng dụng, web, API hoặc một kênh cụ thể.
- **Theo loại giao dịch:** chặn chuyển tiền đi, rút tiền mặt, thanh toán thẻ, trích nợ tự động hoặc một nhóm giao dịch.
- **Theo số tiền:** giữ lại hoặc hạn chế sử dụng một phần số dư, nếu quyết định có quy định rõ.
- **Theo thời gian:** áp dụng từ thời điểm bắt đầu đến khi hết hạn hoặc được gỡ bằng quyết định hợp lệ.

Không suy rộng hạn chế của một tài khoản sang mọi tài khoản của cùng khách hàng nếu phạm vi quyết định không cho phép. Ngược lại, nếu quyết định áp dụng ở cấp khách hàng và bao gồm tất cả tài khoản, ngân hàng phải bảo đảm các kênh và tài khoản liên quan đều thực thi nhất quán.

## 2. Căn cứ và hồ sơ áp dụng hạn chế ghi nợ

Hạn chế ghi nợ có thể phát sinh từ yêu cầu hợp pháp, biện pháp kiểm soát rủi ro, tình trạng hồ sơ khách hàng, yêu cầu xử lý gian lận hoặc quyết định vận hành theo hợp đồng. Mỗi căn cứ có thẩm quyền, phạm vi và điều kiện gỡ khác nhau. Ví dụ, yêu cầu của cơ quan có thẩm quyền phải được kiểm tra về tính hợp lệ và phạm vi; quyết định nội bộ do nghi ngờ gian lận phải theo chính sách và cấp phê duyệt của ngân hàng.

Không nên tự động áp dụng hạn chế ghi nợ chỉ vì một thông tin chưa được xác minh, một hồ sơ KYC đến hạn hoặc một cảnh báo trùng tên. Nếu chính sách cho phép biện pháp tạm thời, hồ sơ phải thể hiện căn cứ, người có thẩm quyền, phạm vi và thời hạn của biện pháp đó.

### Thông tin bắt buộc của quyết định

| Thuộc tính | Nội dung cần lưu |
|---|---|
| Mã quyết định | Định danh duy nhất để tra cứu và đối soát |
| Khách hàng và tài khoản | Mã khách hàng, số tài khoản, đồng tiền và chủ thể chịu tác động |
| Loại hạn chế | Chặn ghi nợ toàn bộ, một phần, theo kênh, theo loại giao dịch hoặc theo số tiền |
| Căn cứ | Văn bản, điều khoản, cảnh báo đã xác minh hoặc quyết định nội bộ theo chính sách |
| Phạm vi | Tài khoản, sản phẩm, giao dịch, kênh, số tiền và đối tượng được áp dụng |
| Thời điểm hiệu lực | Ngày giờ bắt đầu, múi giờ và thời điểm hết hiệu lực nếu có |
| Giao dịch ngoại lệ | Loại bút toán hoặc giao dịch được phép xử lý đặc biệt, người phê duyệt và giới hạn |
| Cấp phê duyệt | Người đề xuất, người kiểm tra, người quyết định và căn cứ thẩm quyền |
| Lý do hiển thị | Mã lý do nội bộ và nội dung giải thích phù hợp cho nhân viên/khách hàng |
| Điều kiện gỡ | Tài liệu cần bổ sung, kết luận tra soát, văn bản giải tỏa hoặc quyết định mới |
| Dấu vết | Người thao tác, thời điểm, phiên bản quyết định và lịch sử thay đổi |

Hồ sơ phải giữ được lịch sử các quyết định. Khi một hạn chế được thay đổi hoặc gỡ, không ghi đè quyết định cũ làm mất dấu vết. Cần ghi quyết định mới có liên kết đến quyết định trước, thời điểm hiệu lực và lý do thay đổi.

### Trạng thái xử lý gợi ý

| Trạng thái | Ý nghĩa | Hành vi nghiệp vụ |
|---|---|---|
| Chờ xác minh | Đã nhận thông tin nhưng căn cứ hoặc phạm vi chưa đủ rõ | Chưa áp dụng như quyết định cuối cùng; chỉ thực hiện biện pháp tạm thời nếu được phê duyệt |
| Chờ phê duyệt | Hồ sơ đã được lập và kiểm tra nhưng chưa đủ thẩm quyền quyết định | Không áp dụng hạn chế cuối cùng trước thời điểm hiệu lực |
| Đã lên lịch | Quyết định được duyệt và có thời điểm bắt đầu trong tương lai | Kích hoạt đúng thời điểm, không sớm hoặc muộn hơn |
| Đang hiệu lực | Hạn chế đang được áp dụng | Chặn đúng các giao dịch ghi nợ trong phạm vi |
| Chờ gỡ | Có yêu cầu gỡ nhưng chưa hoàn tất xác minh/phê duyệt | Tiếp tục áp dụng hạn chế hiện hành |
| Đã gỡ | Quyết định gỡ đã có hiệu lực | Khôi phục quyền theo trạng thái tài khoản và các hạn chế khác còn hiệu lực |
| Hết hiệu lực | Hạn chế tự hết theo thời hạn đã được duyệt | Gỡ đúng phạm vi khi hết hạn, trừ khi có quyết định khác thay thế |
| Bị thay thế | Có quyết định mới điều chỉnh hoặc thay thế | Áp dụng quyết định mới theo thời điểm hiệu lực |

## 3. Giao dịch ghi có vẫn được tiếp nhận như thế nào

Khi tài khoản đang bị hạn chế ghi nợ nhưng vẫn được phép nhận tiền, khoản ghi có phải qua các bước kiểm tra thông thường của loại giao dịch đó. Hạn chế ghi nợ không miễn kiểm tra thông tin người gửi, người nhận, đồng tiền, mục đích, sàng lọc bắt buộc, tính hợp lệ của lệnh hoặc quy tắc thanh toán.

Các khoản ghi có thường gặp có thể gồm:

- Lương hoặc khoản chi trả định kỳ từ đơn vị trả lương.
- Chuyển khoản đến từ tài khoản cùng ngân hàng hoặc ngân hàng khác.
- Tiền bán hàng, khoản thu từ khách hàng hoặc đối tác.
- Tiền hoàn từ giao dịch mua hàng, thẻ hoặc thanh toán trước đó.
- Tiền lãi tiền gửi hoặc khoản phân bổ theo hợp đồng.
- Khoản giải ngân, nếu khách hàng và khoản vay vẫn đủ điều kiện giải ngân.
- Khoản điều chỉnh ghi có có căn cứ, được phê duyệt theo quy trình kế toán.

Danh sách này không có nghĩa mọi khoản tiền đến đều bắt buộc phải ghi có. Ngân hàng vẫn có thể từ chối, trả lại hoặc đưa vào tài khoản chờ nếu tài khoản không tồn tại/đã đóng, sai thông tin người nhận, sai đồng tiền, lệnh không hợp lệ, có yêu cầu pháp lý hoặc có cảnh báo cần xử lý theo quy định. Cần phân biệt việc từ chối khoản ghi có ngay tại hệ thống nhận lệnh với việc đã ghi có rồi mới xử lý điều chỉnh.

### Quy trình xử lý một khoản ghi có

1. Tiếp nhận lệnh hoặc thông tin báo có từ kênh thanh toán.
2. Xác minh tài khoản thụ hưởng, trạng thái tài khoản và đồng tiền được phép nhận.
3. Kiểm tra nội dung thanh toán, thông tin người gửi, sàng lọc và các yêu cầu kiểm soát liên quan.
4. Xác định khoản tiền có thuộc phạm vi được phép ghi có theo quyết định hiện hành hay không.
5. Nếu hợp lệ, ghi nhận bút toán ghi có và cập nhật số dư đã ghi sổ.
6. Trả xác nhận cho hệ thống gửi hoặc bên thanh toán theo quy tắc của kênh.
7. Lưu mã tham chiếu, nguồn tiền, thời điểm, trạng thái và quyết định hạn chế đã được kiểm tra.

Kết quả của bước 4 phải được xác định rõ. Nếu quyết định chỉ chặn ghi nợ, khoản ghi có hợp lệ được tiếp tục. Nếu có quyết định chặn cả hai chiều hoặc phong tỏa khoản tiền đến, phải áp dụng đúng phạm vi đó.

### Ghi có không đồng nghĩa tiền có thể sử dụng

Một khoản tiền có thể được ghi có vào số dư kế toán nhưng chưa được phép sử dụng để ghi nợ. Khi tài khoản bị chặn toàn bộ ghi nợ:

- Số dư đã ghi sổ vẫn tăng theo khoản ghi có hợp lệ.
- Số dư khả dụng thông thường có thể tăng theo công thức sản phẩm, nhưng quyền ghi nợ thực tế vẫn bị chặn.
- Số tiền được phép ghi nợ trong thời gian hạn chế bằng 0 nếu quyết định chặn toàn bộ ghi nợ.
- Khi gỡ hạn chế, số dư khả dụng phải được tính lại từ số dư đã ghi sổ, các khoản giữ chỗ, phong tỏa và giới hạn còn hiệu lực.

Ví dụ, tài khoản có số dư đã ghi sổ 60 triệu đồng, không có khoản giữ chỗ. Ngân hàng áp dụng chặn toàn bộ ghi nợ nhưng vẫn nhận tiền. Sau đó tài khoản nhận thêm 15 triệu đồng lương. Số dư đã ghi sổ tăng lên 75 triệu đồng. Khách hàng không thể chuyển 10 triệu đồng ra ngoài trong thời gian hạn chế. Khi quyết định được gỡ và không có hạn chế nào khác, số dư được phép sử dụng có thể trở lại 75 triệu đồng theo quy tắc sản phẩm.

Không được báo cho khách hàng rằng khoản tiền đã ghi có chắc chắn có thể rút hoặc chuyển ngay. Nội dung thông báo cần phân biệt “đã nhận/đã ghi có” với “được phép sử dụng”.

## 4. Các giao dịch ghi nợ phải được kiểm soát

Khi hạn chế ghi nợ có hiệu lực, ngân hàng cần xác định các giao dịch nào thực sự làm giảm số dư khách hàng hoặc làm phát sinh nghĩa vụ thanh toán từ tài khoản. Chặn giao diện ứng dụng nhưng bỏ sót ATM, POS, API, quầy hoặc lệnh tự động là chưa đáp ứng nghiệp vụ.

| Nhóm giao dịch | Ví dụ | Xử lý khi chặn toàn bộ ghi nợ |
|---|---|---|
| Rút tiền | Rút tại quầy, ATM, ứng tiền mặt | Từ chối trước khi chi tiền; giải phóng giữ chỗ nếu đã tạo |
| Chuyển tiền đi | Chuyển nội bộ, liên ngân hàng, chuyển quốc tế | Không ghi nợ hoặc gửi thanh toán mới; trả mã lý do phù hợp |
| Thanh toán thẻ | Mua hàng POS, trực tuyến, giao dịch định kỳ bằng thẻ ghi nợ | Chặn cấp phép mới và xử lý giao dịch đã được cấp phép theo quy tắc thẻ |
| Trích nợ tự động | Thanh toán hóa đơn, khoản vay, lệnh định kỳ | Dừng hoặc đưa vào hàng chờ theo phạm vi và điều khoản; không tự bỏ qua quyết định |
| Phí dịch vụ | Phí quản lý, phí giao dịch, phí thẻ | Không ghi nợ tài khoản nếu thuộc phạm vi chặn; xử lý khoản phải thu hoặc ngoại lệ được duyệt |
| Thu nợ khoản vay | Trích nợ gốc, lãi, phí từ tài khoản | Chỉ thực hiện nếu quyết định và hợp đồng cho phép ngoại lệ; nếu không, theo dõi khoản đến hạn theo quy trình tín dụng |
| Mua ngoại tệ/đầu tư | Lệnh mua ngoại tệ, sản phẩm đầu tư trích tiền từ tài khoản | Từ chối hoặc chờ nếu tạo ra ghi nợ thuộc phạm vi |
| Thanh toán séc/ủy nhiệm chi | Thanh toán chứng từ đã xuất trình | Áp dụng quy tắc hiệu lực, thời điểm nhận và tính không thể hủy của từng loại công cụ |
| Điều chỉnh kế toán | Đảo bút toán, thu hồi khoản ghi có nhầm | Chỉ thực hiện theo căn cứ, quy trình và thẩm quyền riêng; không dùng như cách né hạn chế |

### Phí và nghĩa vụ tự động

Phí quản lý, phí giao dịch hoặc khoản thu định kỳ là giao dịch ghi nợ nếu được thu trực tiếp từ tài khoản. Nếu quyết định chặn toàn bộ ghi nợ không nêu ngoại lệ, hệ thống không được tự động trừ phí chỉ vì lịch thu đến hạn.

Ngân hàng cần xác định cách xử lý trong điều khoản và chính sách:

- Ghi nhận khoản phí phải thu và thu sau khi hạn chế được gỡ.
- Thu từ một tài khoản khác đã được khách hàng đăng ký và được phép sử dụng.
- Miễn hoặc không thu phí trong thời gian tài khoản không thể sử dụng, nếu chính sách quy định.
- Xin phê duyệt ngoại lệ nếu khoản thu bắt buộc có căn cứ riêng.

Không tạo bút toán ghi nợ rồi ghi có hoàn lại chỉ để thể hiện rằng hệ thống đã thử thu phí. Nếu chưa thu được, ghi nhận trạng thái chưa thu hoặc khoản phải thu theo quy tắc kế toán.

Với khoản vay đến hạn, cần phân biệt nghĩa vụ trả nợ của khách hàng với quyền trích nợ từ tài khoản. Hạn chế ghi nợ có thể ngăn phương thức thu nợ tự động nhưng không tự xóa nghĩa vụ trả nợ. Ngân hàng phải theo dõi khoản đến hạn, thông báo và xử lý theo hợp đồng, đồng thời chỉ trích nợ khi có căn cứ cho phép.

## 5. Số dư đã ghi sổ, số dư khả dụng và khoản bị giữ

Hạn chế ghi nợ ảnh hưởng trực tiếp đến khả năng sử dụng tiền, nhưng không nhất thiết thay đổi số dư kế toán. Cần phân biệt:

- **Số dư đã ghi sổ:** tổng số dư được phản ánh trong sổ chi tiết tài khoản sau các bút toán đã ghi nhận.
- **Số dư khả dụng thông thường:** số tiền có thể sử dụng theo sản phẩm sau khi tính các khoản giữ chỗ, phong tỏa, cam kết chi và hạn mức được phép.
- **Số dư được phép ghi nợ:** số tiền mà khách hàng có thể thực sự sử dụng sau khi áp dụng trạng thái hạn chế, phạm vi giao dịch và quyền phê duyệt.

Khi chặn toàn bộ ghi nợ, số dư được phép ghi nợ bằng 0 trong phạm vi tài khoản bị chặn, ngay cả khi số dư đã ghi sổ dương. Với hạn chế một phần hoặc chỉ chặn một số loại giao dịch, số dư được phép sử dụng phụ thuộc phạm vi còn được cho phép.

Ví dụ, tài khoản có số dư đã ghi sổ 100 triệu đồng, đang giữ chỗ 20 triệu đồng cho một giao dịch thẻ đã được cấp phép trước đó. Nếu ngân hàng chặn toàn bộ ghi nợ mới:

- Số dư đã ghi sổ vẫn là 100 triệu đồng.
- Khoản giữ chỗ 20 triệu đồng vẫn được theo dõi cho đến khi giao dịch thẻ được hoàn tất, hủy hoặc hết hiệu lực theo quy tắc.
- Không chấp nhận lệnh chuyển tiền mới 10 triệu đồng.
- Không tự xóa khoản giữ chỗ chỉ vì trạng thái hạn chế được bật.

Nếu giao dịch thẻ trước đó bị hủy và ngân hàng nhận được thông điệp giải phóng giữ chỗ hợp lệ, khoản giữ chỗ được giải phóng. Việc giải phóng làm tăng số dư khả dụng, không phải là bút toán ghi có mới nếu chưa từng ghi nợ.

### Hạn chế toàn bộ và hạn chế một phần

| Loại hạn chế | Cách xác định số tiền được phép ghi nợ |
|---|---|
| Chặn toàn bộ ghi nợ | Không cho phép giao dịch ghi nợ mới trong phạm vi tài khoản, kể cả khi số dư dương |
| Chặn một số loại giao dịch | Cho phép loại giao dịch không nằm trong phạm vi chặn nếu đủ các điều kiện khác |
| Giữ lại số tiền xác định | Số tiền bị giữ không được sử dụng; phần còn lại có thể được sử dụng nếu quyết định cho phép |
| Giới hạn theo kênh | Chặn giao dịch từ kênh bị nêu; kênh khác chỉ hoạt động nếu không bị quyết định hoặc chính sách chặn |
| Hạn mức ghi nợ thấp hơn bình thường | Tính số tiền còn được phép theo hạn mức, số đã sử dụng và thời điểm làm mới |

Không được suy ra số tiền được phép ghi nợ chỉ bằng cách lấy số dư trừ một con số nếu quyết định thực tế chặn theo loại giao dịch hoặc kênh. Quy tắc phải được chuyển thành điều kiện kiểm tra cụ thể để mọi kênh áp dụng giống nhau.

## 6. Bút toán khi tài khoản vẫn nhận ghi có

Hạn chế ghi nợ là một quyết định về quyền giao dịch. Nó không làm thay đổi nguyên tắc hạch toán: khoản ghi có hợp lệ vẫn phải được ghi nhận đúng tài khoản, đúng đồng tiền, đúng ngày giá trị và đúng tài khoản đối ứng.

### Ví dụ nhận chuyển khoản đến

Tài khoản thanh toán của khách hàng đang bị chặn toàn bộ ghi nợ nhưng vẫn được nhận tiền. Một đối tác chuyển 20 triệu đồng đến và lệnh hợp lệ.

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tài khoản thanh toán/đối soát phù hợp | Nợ | 20.000.000 VND |
| Tiền gửi thanh toán của khách hàng | Có | 20.000.000 VND |

Nếu số dư đã ghi sổ trước giao dịch là 50 triệu đồng, sau khi ghi có là 70 triệu đồng. Tài khoản vẫn không được thực hiện lệnh ghi nợ mới khi hạn chế còn hiệu lực. Tài khoản đối ứng cụ thể phụ thuộc loại thanh toán và sơ đồ tài khoản của ngân hàng.

### Ví dụ lệnh chuyển đi bị từ chối

Trong thời gian chặn ghi nợ, khách hàng gửi lệnh chuyển 5 triệu đồng. Ngân hàng từ chối lệnh trước khi ghi sổ:

- Không ghi nợ tiền gửi khách hàng.
- Không ghi có tài khoản người nhận hoặc tài khoản thanh toán.
- Không tính lệnh như một giao dịch đã hoàn tất để tiêu hao hạn mức, trừ khi chính sách có quy tắc giữ chỗ riêng.
- Lưu mã lý do từ chối, thời điểm, kênh và mã lệnh.

Nếu đã tạo khoản giữ chỗ trước khi phát hiện hạn chế, ngân hàng phải giải phóng khoản giữ chỗ nếu giao dịch bị từ chối và không còn nghĩa vụ chờ xử lý.

### Ví dụ ghi có và thu phí

Tài khoản có số dư 40 triệu đồng, bị chặn ghi nợ. Tài khoản nhận thêm 10 triệu đồng hợp lệ. Phí quản lý tháng 15.000 đồng đến kỳ thu:

- Ghi có 10 triệu đồng được hạch toán nếu khoản tiền đáp ứng điều kiện nhận.
- Số dư đã ghi sổ tăng từ 40 triệu lên 50 triệu đồng.
- Phí 15.000 đồng không được trừ nếu thuộc phạm vi chặn ghi nợ và không có ngoại lệ được duyệt.
- Phí có thể được ghi nhận phải thu hoặc xử lý theo điều khoản; không làm giảm số dư tiền gửi trong lúc hạn chế có hiệu lực.

Khi gỡ hạn chế, ngân hàng xử lý phí chưa thu theo chính sách và thỏa thuận, kiểm tra số dư và các hạn chế khác còn tồn tại trước khi ghi nợ.

## 7. Lệnh đang xử lý tại thời điểm hạn chế có hiệu lực

Đây là tình huống dễ phát sinh sai lệch vì một giao dịch có thể đã qua bước xác thực hoặc cấp phép nhưng chưa ghi sổ, hoặc đã ghi nợ nhưng chưa có xác nhận quyết toán. Ngân hàng phải xác định trạng thái của lệnh tại thời điểm hạn chế có hiệu lực.

| Trạng thái lệnh khi hạn chế bắt đầu | Cách xử lý cần xác định |
|---|---|
| Chưa tiếp nhận hoặc chưa xác thực | Từ chối khi lệnh được gửi đến nếu thuộc phạm vi chặn |
| Đã tiếp nhận nhưng chưa kiểm tra điều kiện | Kiểm tra hạn chế theo thời điểm áp dụng; từ chối hoặc chuyển chờ theo chính sách |
| Đã xác thực nhưng chưa ghi nợ | Xác định lệnh có được phép tiếp tục theo quy tắc hiệu lực; nếu dừng, hủy/giải phóng giữ chỗ đúng cách |
| Đã ghi nợ, chưa gửi thanh toán | Không xóa bút toán; xác định khả năng hủy và tạo bút toán đảo nếu hủy hợp lệ |
| Đã gửi ra hệ thống thanh toán, chưa quyết toán | Tra cứu trạng thái bên ngoài; không tự phát lệnh mới hoặc hoàn tiền khi chưa rõ kết quả |
| Đã quyết toán thành công | Giữ lịch sử giao dịch; hạn chế mới không tự đảo giao dịch đã hoàn tất |
| Đã thất bại, còn khoản giữ chỗ | Giải phóng giữ chỗ theo quy tắc, không tạo bút toán hoàn nếu chưa có ghi nợ đã ghi sổ |

### Xác định thời điểm hiệu lực

Quyết định cần xác định mốc áp dụng cho giao dịch đang dở dang. Tùy loại giao dịch và căn cứ, ngân hàng có thể sử dụng thời điểm nhận lệnh, thời điểm xác thực, thời điểm phê duyệt hoặc thời điểm ghi sổ. Mốc này phải được quy định trước và nhất quán giữa các kênh.

Ví dụ, một lệnh chuyển tiền đã được khách hàng xác thực và ghi nợ trước khi hạn chế bắt đầu, nhưng phản hồi từ hệ thống thanh toán chưa về. Nếu giao dịch đã được gửi và không thể hủy, ngân hàng phải tiếp tục tra soát trạng thái theo mã tham chiếu. Không được coi lệnh là giao dịch mới chỉ vì quyết định hạn chế xuất hiện sau đó.

Nếu một lệnh chưa ghi nợ và quyết định mới yêu cầu chặn ngay các lệnh chưa hoàn tất, ngân hàng phải từ chối hoặc hủy theo khả năng nghiệp vụ, giải phóng giữ chỗ và thông báo trạng thái phù hợp. Không được vừa giữ khoản tiền vừa báo giao dịch đã thất bại mà không có lý do.

## 8. Phân biệt một lệnh gửi lại với hai lệnh hợp lệ

Khi khách hàng không nhận được phản hồi, họ có thể gửi lại yêu cầu. Ngân hàng phải phân biệt yêu cầu lặp với hai lệnh độc lập. Nguyên tắc này áp dụng cả khi tài khoản đang bị hạn chế ghi nợ.

| Tình huống | Dấu hiệu nhận diện | Kết quả đúng |
|---|---|---|
| Một lệnh ghi nợ bị gửi lại do timeout | Cùng mã lệnh hoặc khóa chống trùng, cùng nội dung và tài khoản nguồn | Trả trạng thái lệnh gốc; không ghi nợ lần hai |
| Cùng khóa nhưng nội dung thay đổi | Số tiền, tài khoản, người nhận hoặc đồng tiền không khớp | Báo xung đột; không ghi đè lệnh gốc |
| Hai lệnh độc lập | Hai mã lệnh khác nhau, được xác thực/phê duyệt riêng | Đánh giá từng lệnh; có thể ghi nợ hai lần nếu không bị hạn chế và đủ điều kiện |
| Lệnh đầu bị từ chối do hạn chế, khách hàng gửi lại sau khi gỡ hạn chế | Mã lệnh mới hoặc yêu cầu mới sau thời điểm gỡ | Kiểm tra quyết định đang có hiệu lực và điều kiện giao dịch tại thời điểm yêu cầu mới |

Ví dụ, tài khoản có 90 triệu đồng và bị chặn ghi nợ. Khách hàng gửi lệnh 20 triệu đồng; ngân hàng từ chối vì hạn chế. Ứng dụng gửi lại cùng mã lệnh. Ngân hàng phải trả lại kết quả từ chối gốc, không tạo giao dịch mới. Sau khi hạn chế được gỡ, khách hàng lập lệnh mới với mã mới; ngân hàng kiểm tra số dư, hạn mức và quyền ký rồi mới xử lý.

Nếu khách hàng có hai lệnh độc lập 20 triệu đồng và 15 triệu đồng, cả hai được xác thực riêng sau khi hạn chế đã được gỡ, ngân hàng có thể ghi nợ tổng 35 triệu đồng nếu đủ điều kiện. Không được gộp hai lệnh thành một hoặc từ chối lệnh thứ hai chỉ vì số tiền và thời điểm gần nhau.

## 9. Tình huống ngoại lệ cần xử lý riêng

### Tiền lương và khoản chi trả định kỳ

Nếu tài khoản được phép nhận ghi có, tiền lương hợp lệ có thể được ghi có theo lệnh chi trả. Ngân hàng phải lưu thông tin người trả, mã lô và kết quả báo có. Việc khách hàng không thể rút hoặc chuyển tiền trong thời gian hạn chế cần được giải thích theo phạm vi và căn cứ quyết định, đồng thời tuân thủ yêu cầu bảo mật hoặc hạn chế tiết lộ nếu có.

### Tiền hoàn từ thẻ hoặc giao dịch mua hàng

Tiền hoàn thường là khoản ghi có gắn với giao dịch gốc. Nếu tài khoản vẫn nhận ghi có, khoản hoàn hợp lệ có thể được ghi có và tham chiếu giao dịch gốc. Ngân hàng phải tránh ghi có trùng khi thông điệp hoàn được gửi lại. Nếu giao dịch gốc đã bị ghi nợ và cần điều chỉnh, khoản hoàn là một bút toán ghi có mới; không xóa bút toán gốc.

### Thu hồi khoản ghi có nhầm

Nếu ngân hàng hoặc bên gửi phát hiện khoản ghi có nhầm, việc thu hồi làm giảm số dư và về bản chất có thể tạo ra một giao dịch ghi nợ hoặc bút toán điều chỉnh. Không được tự động ghi nợ tài khoản chỉ vì bên gửi yêu cầu. Cần kiểm tra căn cứ pháp lý, thỏa thuận, trạng thái tiền, quy trình tra soát và thẩm quyền. Nếu tài khoản đang bị chặn ghi nợ, khoản thu hồi phải đi theo ngoại lệ được phê duyệt hoặc quy trình pháp lý riêng; không dùng thao tác đảo để né hạn chế.

### Khoản ghi có từ giải ngân

Nếu khoản vay vẫn đủ điều kiện giải ngân và tài khoản nhận được phép ghi có, khoản giải ngân có thể được ghi có theo hợp đồng. Tuy nhiên, hạn chế ghi nợ trên tài khoản nhận không tự chứng minh khoản vay được phép giải ngân; ngân hàng vẫn phải kiểm tra điều kiện tín dụng, KYC, mục đích và tài khoản thụ hưởng. Nếu quyết định hạn chế hoặc hợp đồng ngăn việc giải ngân, phải dừng trước khi hạch toán.

### Tiền lãi tiền gửi

Tiền lãi đến kỳ có thể được ghi có nếu hợp đồng và sản phẩm quy định. Hạn chế ghi nợ không tự làm thay đổi cách tính lãi, kỳ hạn hoặc lãi suất. Nếu tiền lãi được trả vào chính tài khoản đang bị chặn ghi nợ và khoản ghi có được phép, ngân hàng hạch toán đúng kỳ và đồng tiền.

### Thuế, phí bắt buộc và điều chỉnh kế toán

Một số khoản khấu trừ có thể phát sinh từ nghĩa vụ pháp lý hoặc quy tắc kế toán. Ngân hàng phải xác định căn cứ và phạm vi áp dụng; không tự coi mọi khoản thuế/phí là ngoại lệ của debit block. Ngoại lệ cần có mã loại giao dịch, nguồn thẩm quyền, số tiền, người duyệt và dấu vết.

### Tài khoản có thấu chi hoặc số dư âm

Nếu tài khoản có thỏa thuận thấu chi, khoản ghi có đến có thể làm giảm số dư âm hoặc dư nợ thấu chi theo cơ chế sản phẩm. Đây là việc ghi có vào tài khoản và có thể làm giảm phần hạn mức đã sử dụng. Tuy nhiên, chặn ghi nợ vẫn có thể ngăn khách hàng tiếp tục rút hoặc chuyển tiền. Không tự động tái cấp hạn mức hoặc cho phép chi tiếp chỉ vì khoản ghi có làm giảm dư nợ.

## 10. Gỡ hạn chế và khôi phục quyền sử dụng

Gỡ hạn chế là một quyết định nghiệp vụ riêng. Việc khách hàng nộp đủ giấy tờ hoặc gửi yêu cầu không tự động gỡ hạn chế nếu chưa hoàn tất xác minh và phê duyệt theo căn cứ ban đầu.

Trước khi gỡ, ngân hàng cần:

1. Xác minh điều kiện gỡ đã được đáp ứng, chẳng hạn nhận văn bản giải tỏa, hoàn tất tra soát hoặc có kết luận kiểm soát.
2. Kiểm tra quyết định nào đang có hiệu lực và quyết định nào đã bị thay thế/hết hạn.
3. Xác định phạm vi gỡ: toàn bộ tài khoản, một phần số tiền, một kênh hoặc một loại giao dịch.
4. Phê duyệt bởi đúng cấp có thẩm quyền và lưu thời điểm hiệu lực.
5. Cập nhật trạng thái trên các kênh, sản phẩm và hệ thống liên quan.
6. Tính lại số dư khả dụng, hạn mức còn lại và khoản giữ chỗ; không tự giải phóng khoản giữ chỗ vẫn còn hiệu lực.
7. Xử lý phí hoặc khoản phải thu đang chờ theo hợp đồng và chính sách.
8. Thông báo cho khách hàng trong phạm vi được phép, lưu bằng chứng gửi thông báo.

Nếu có hai hạn chế độc lập cùng áp dụng, việc gỡ một hạn chế không làm mất hiệu lực của hạn chế còn lại. Ví dụ, quyết định nội bộ chặn ghi nợ do rủi ro gian lận đã được gỡ, nhưng tài khoản vẫn chịu một yêu cầu phong tỏa hợp pháp khác. Giao dịch ghi nợ vẫn phải bị chặn trong phạm vi yêu cầu còn hiệu lực.

### Kiểm tra sau khi gỡ

Sau khi gỡ, ngân hàng cần kiểm tra:

- Giao dịch ghi nợ mới được phép qua các kênh đúng phạm vi.
- Giao dịch thuộc hạn chế còn hiệu lực vẫn bị từ chối.
- Số dư đã ghi sổ không thay đổi chỉ vì thao tác gỡ.
- Số dư khả dụng được tính lại từ các khoản giữ chỗ, phong tỏa và nghĩa vụ hợp lệ.
- Hạn mức giao dịch được khôi phục theo cấu hình có hiệu lực, không tự đặt về mức tối đa.
- Các lệnh cũ bị từ chối không tự chạy lại nếu khách hàng chưa lập lệnh mới hoặc không có cơ chế thực hiện lại đã được phê duyệt.

## 11. Tải cao, độ trễ và tính đúng của số dư

Trong thời điểm tải cao, nhiều khoản ghi có và lệnh ghi nợ có thể cùng đến một tài khoản đang bị hạn chế. Hệ thống nghiệp vụ phải bảo đảm quyết định hạn chế được áp dụng nhất quán tại mọi kênh và mọi giao dịch được ghi sổ đúng một lần.

Các yêu cầu cần đáp ứng:

- Quyết định hạn chế có mã, phiên bản và thời điểm hiệu lực; giao dịch được đánh giá theo phiên bản có hiệu lực tại thời điểm xử lý.
- Khi nhiều khoản ghi có hợp lệ đến đồng thời, mỗi khoản được định danh riêng và chỉ ghi có một lần; retry cùng mã giao dịch không tạo thêm số dư.
- Lệnh ghi nợ mới trong phạm vi bị chặn phải bị từ chối dù số dư đã tăng do các khoản ghi có vừa đến.
- Nếu chỉ chặn một số loại ghi nợ, hệ thống phải phân biệt chính xác loại giao dịch được phép và bị chặn trên tất cả kênh.
- Việc bật/gỡ hạn chế không được làm mất các khoản giữ chỗ, tạo bút toán đảo sai hoặc thay đổi số dư đã ghi sổ.
- Mọi giao dịch và quyết định phải có mã tham chiếu để tra cứu từ tiếp nhận đến hạch toán và đối soát.

### Độ trễ và chỉ tiêu phục vụ

SLA cần xác định riêng:

- Thời gian từ khi quyết định có hiệu lực đến khi tất cả kênh thực thi hạn chế.
- Thời gian kiểm tra trạng thái hạn chế trong một lệnh ghi nợ.
- Thời gian tiếp nhận và hạch toán khoản ghi có hợp lệ.
- Thời gian cập nhật số dư và trả xác nhận cho kênh gửi.
- Thời gian gỡ hạn chế và đồng bộ quyền giao dịch trên các kênh.

Nên xác định p95, p99, thông lượng giờ cao điểm và tỷ lệ timeout cho từng mốc. Mục tiêu cụ thể phải dựa trên SLA sản phẩm và năng lực ngân hàng. Không coi hệ thống đạt chỉ vì lệnh bị chặn nhanh nếu khoản ghi có hợp lệ bị mất, ghi trùng hoặc số dư không khớp.

Nếu một kênh chưa nhận được bản cập nhật hạn chế, ngân hàng cần có quy tắc kiểm soát dự phòng đã được phê duyệt. Không để kênh đó tiếp tục ghi nợ chỉ vì trạng thái đồng bộ chậm. Ngược lại, nếu trạng thái gỡ chưa đồng bộ, không nên mở giao dịch trên một kênh trước khi các kiểm soát cần thiết đã xác nhận phiên bản mới.

### Đối soát cuối ngày

Đối soát phải nối được quyết định hạn chế với giao dịch và số dư:

| Nguồn đối chiếu | Thông tin cần so khớp |
|---|---|
| Hồ sơ quyết định hạn chế | Mã quyết định, phạm vi, thời điểm hiệu lực, phiên bản và trạng thái |
| Kênh tiếp nhận | Mã lệnh, loại giao dịch, tài khoản, thời điểm và kết quả cho phép/từ chối |
| Sổ chi tiết tài khoản | Bút toán ghi nợ/ghi có, ngày giá trị, số tiền và đồng tiền |
| Sổ cái | Tổng phát sinh và số dư cuối kỳ theo tài khoản kế toán |
| Hệ thống thanh toán | Mã tham chiếu bên ngoài, trạng thái gửi, quyết toán hoặc trả lại |
| Tài khoản trung gian/chờ xử lý | Khoản chưa phân bổ, chưa quyết toán hoặc đang tra soát |
| Khoản giữ chỗ | Giá trị, nguồn tạo, thời hạn và trạng thái giải phóng |

Các sai khác cần được đưa vào danh sách xử lý có chủ sở hữu, số tiền, đồng tiền, mã quyết định, mã giao dịch và hạn xử lý. Ví dụ:

- Có khoản ghi có tại hệ thống thanh toán nhưng không có bút toán tài khoản: xác định lỗi tiếp nhận, điều kiện người thụ hưởng hoặc khoản đang nằm ở tài khoản chờ.
- Có bút toán ghi có nhưng thông điệp thanh toán chưa xác nhận: kiểm tra nguồn quyết toán và nguy cơ ghi có trùng.
- Có lệnh ghi nợ được chấp nhận sau thời điểm hạn chế có hiệu lực: xác minh phiên bản quyết định mà kênh đã sử dụng và phạm vi giao dịch.
- Có khoản phí bị trừ trong khi toàn bộ ghi nợ bị chặn: xác định ngoại lệ có được duyệt hay là lỗi thực thi.
- Có khoản giữ chỗ không được giải phóng sau khi lệnh bị từ chối: đối chiếu mã lệnh và giải phóng theo quy tắc.
- Có giao dịch đã ghi nợ nhưng chưa rõ quyết toán: tiếp tục tra soát, không gửi lại hoặc hoàn tiền mù.

Không sửa số dư trực tiếp hoặc xóa bút toán để làm khớp. Điều chỉnh phải có tham chiếu đến giao dịch gốc, lý do, người phê duyệt và bút toán đối ứng.

## 12. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau xác nhận rằng trạng thái chặn ghi nợ được áp dụng đúng phạm vi, vẫn tiếp nhận khoản ghi có hợp lệ và giữ tính chính xác của số dư. Căn cứ, thời hạn, ngoại lệ, SLA và quyền phê duyệt cụ thể phải lấy từ chính sách và quyết định được phê duyệt.

| Mã | Dữ kiện và thao tác | Kết quả cần đạt |
|---|---|---|
| AL-01 | Tài khoản hoạt động bình thường được chuyển sang trạng thái chặn toàn bộ ghi nợ, vẫn nhận ghi có | Lệnh ghi nợ mới bị chặn trên mọi kênh trong phạm vi; khoản ghi có hợp lệ vẫn được tiếp nhận |
| AL-02 | Tài khoản bị chặn ghi nợ nhận khoản chuyển đến hợp lệ | Ghi có đúng một lần; số dư đã ghi sổ tăng đúng số tiền; quyền ghi nợ vẫn bị chặn |
| AL-03 | Khách hàng gửi lệnh chuyển tiền khi chặn ghi nợ đang hiệu lực | Từ chối trước khi ghi sổ; không giảm số dư; lưu mã lý do và tham chiếu |
| AL-04 | Khách hàng rút tiền tại quầy hoặc ATM trong thời gian hạn chế | Không chi tiền; không ghi nợ; giữ chỗ phát sinh trước đó được xử lý theo quy tắc |
| AL-05 | Tài khoản nhận tiền lương trong thời gian chặn ghi nợ | Khoản lương hợp lệ được ghi có nếu thuộc phạm vi nhận; số dư tăng nhưng không thể sử dụng để ghi nợ |
| AL-06 | Tài khoản nhận tiền hoàn từ giao dịch thẻ | Ghi có khoản hoàn đúng một lần và liên kết giao dịch gốc; không tự gỡ hạn chế |
| AL-07 | Phí quản lý đến hạn khi chặn toàn bộ ghi nợ | Không tự trừ phí nếu không có ngoại lệ; ghi nhận phải thu hoặc xử lý theo chính sách |
| AL-08 | Có khoản thu nợ tự động trong lúc hạn chế | Chỉ thực hiện nếu hợp đồng và quyết định cho phép; nếu không, theo dõi nghĩa vụ đến hạn mà không ghi nợ trái phạm vi |
| AL-09 | Tài khoản có số dư 60 triệu đồng, nhận thêm 15 triệu đồng khi chặn ghi nợ | Số dư đã ghi sổ là 75 triệu đồng; số tiền được phép ghi nợ vẫn bằng 0 khi chặn toàn bộ |
| AL-10 | Tài khoản có khoản giữ chỗ từ giao dịch thẻ trước khi chặn | Giữ nguyên theo trạng thái giao dịch; không tự giải phóng hoặc ghi nợ lại chỉ vì bật hạn chế |
| AL-11 | Quyết định chỉ chặn chuyển tiền đi nhưng cho phép một loại ghi nợ khác | Chỉ chặn đúng loại được nêu; loại khác vẫn qua đầy đủ điều kiện và kiểm soát |
| AL-12 | Quyết định chỉ áp dụng trên một tài khoản của khách hàng có nhiều tài khoản | Các tài khoản khác không bị chặn ngoài phạm vi; tài khoản đích bị chặn trên mọi kênh tương ứng |
| AL-13 | Quyết định chặn ghi nợ có thời điểm hiệu lực trong tương lai | Giao dịch trước thời điểm hiệu lực xử lý theo trạng thái cũ; giao dịch sau thời điểm đó áp dụng hạn chế |
| AL-14 | Lệnh đã xác thực nhưng chưa ghi nợ khi hạn chế bắt đầu | Xử lý theo mốc hiệu lực đã quy định; nếu dừng thì không ghi nợ và giải phóng giữ chỗ đúng cách |
| AL-15 | Lệnh đã ghi nợ và gửi thanh toán trước khi hạn chế bắt đầu nhưng chưa rõ kết quả | Tra cứu theo mã tham chiếu; không xóa bút toán hoặc gửi lệnh mới |
| AL-16 | Cùng một lệnh bị gửi lại nhiều lần trong khi tài khoản đang bị chặn | Trả kết quả từ chối của lệnh gốc; không tạo thêm giao dịch hoặc ghi nợ |
| AL-17 | Hai lệnh độc lập được gửi sau khi hạn chế đã gỡ | Đánh giá riêng; có thể ghi nợ cả hai nếu đủ số dư, hạn mức và quyền phê duyệt |
| AL-18 | Một khoản ghi có được gửi lại cùng mã tham chiếu | Chỉ ghi có một lần; trả trạng thái gốc cho lần gửi lại |
| AL-19 | Cùng mã tham chiếu ghi có nhưng nội dung/số tiền khác | Báo xung đột, không ghi đè khoản đã xử lý |
| AL-20 | Khoản ghi có không hợp lệ hoặc sai tài khoản thụ hưởng | Từ chối/trả lại/đưa vào xử lý chờ theo quy tắc; không ghi có nhầm tài khoản |
| AL-21 | Có yêu cầu thu hồi khoản ghi có nhầm trong lúc chặn ghi nợ | Kiểm tra căn cứ và thẩm quyền; không tự ghi nợ hoặc dùng bút toán đảo để né hạn chế |
| AL-22 | Có hai quyết định hạn chế cùng áp dụng, một quyết định được gỡ | Chỉ gỡ phạm vi của quyết định đó; quyết định còn hiệu lực tiếp tục được thực thi |
| AL-23 | Quyết định gỡ hạn chế được phê duyệt | Gỡ đúng phạm vi và thời điểm; số dư, khoản giữ chỗ và hạn mức được tính lại đúng |
| AL-24 | Tải cao với nhiều khoản ghi có và lệnh ghi nợ đồng thời | Không mất/ghi trùng khoản ghi có; mọi lệnh ghi nợ bị chặn đúng phạm vi; số dư khớp sổ cái |
| AL-25 | Đo thời gian áp dụng hạn chế trên các kênh | p95/p99 và thời gian đồng bộ đạt SLA đã cấu hình; không có kênh bỏ lọt lệnh ghi nợ |
| AL-26 | Đối soát phát hiện giao dịch không phù hợp quyết định hạn chế | Sai khác có chủ sở hữu, mã quyết định và mã giao dịch; chỉ đóng khi có bằng chứng và xử lý hợp lệ |

### Những lỗi nghiệp vụ cần tránh

- Dùng một trạng thái “khóa tài khoản” chung cho cả chặn ghi nợ, chặn ghi có, phong tỏa và đóng tài khoản.
- Chặn ghi nợ nhưng bỏ sót ATM, POS, API, quầy hoặc lệnh tự động.
- Từ chối khoản ghi có hợp lệ dù quyết định chỉ chặn ghi nợ.
- Coi số dư đã ghi sổ tăng đồng nghĩa khách hàng được quyền sử dụng tiền.
- Tự động trừ phí hoặc thu nợ trong lúc chặn toàn bộ ghi nợ mà không có ngoại lệ hợp lệ.
- Xóa khoản giữ chỗ của giao dịch đã cấp phép chỉ vì hạn chế mới được bật.
- Tự đảo bút toán hoặc thu hồi tiền ghi có nhầm mà không có căn cứ và thẩm quyền.
- Gỡ một hạn chế nhưng vô tình xóa các quyết định phong tỏa khác còn hiệu lực.
- Gửi lại lệnh mới khi giao dịch cũ đã ghi nợ nhưng chưa có kết quả quyết toán.
- Coi hai lệnh độc lập là một lệnh chỉ vì cùng số tiền, người gửi hoặc người nhận.
- Đánh giá tải cao chỉ theo thời gian phản hồi mà không kiểm tra số dư, số lượng bút toán và đối soát.

Hạn chế ghi nợ chỉ vận hành đúng khi ngân hàng kiểm soát được chiều tiền đi ra mà vẫn hạch toán đầy đủ chiều tiền đi vào theo quyết định có hiệu lực. Hồ sơ quyết định, trạng thái tài khoản, giao dịch và bút toán phải liên kết được với nhau để giải thích chính xác vì sao một khoản tiền được nhận, vì sao một lệnh bị chặn và số dư nào khách hàng thực sự được phép sử dụng.
