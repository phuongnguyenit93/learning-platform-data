# Ngân hàng đối tác chấp nhận lệnh nhưng chưa xác nhận ghi có

Trong chuyển tiền liên ngân hàng, ngân hàng nhận lệnh có thể gửi phản hồi chấp nhận xử lý nhưng chưa xác nhận đã ghi Có vào tài khoản người thụ hưởng. Đây là trạng thái trung gian cần được quản lý riêng. “Đã chấp nhận lệnh” cho biết yêu cầu đã vượt qua một bước tiếp nhận hoặc kiểm tra theo quy tắc của kênh; nó không tự chứng minh tiền đã được quyết toán cuối cùng, đã vào tài khoản người nhận hoặc đã có thể sử dụng.

Ngân hàng gửi phải theo dõi khoản tiền đã trừ hoặc đã giữ của người chuyển, trạng thái thanh toán qua hệ thống liên ngân hàng và nghĩa vụ của ngân hàng nhận. Ngân hàng nhận phải xác định lệnh có thể được ghi Có hay cần chờ kiểm tra, từ chối hoặc trả lại. Hai bên cần đối chiếu bằng cùng mã tham chiếu và trạng thái có ý nghĩa thống nhất.

Không gửi lại một lệnh bằng mã mới chỉ vì chưa nhận được xác nhận ghi Có. Nếu lệnh gốc đã được đối tác chấp nhận hoặc đã quyết toán, một lệnh mới có thể khiến người chuyển bị ghi Nợ hai lần. Đồng thời, không được coi mọi lần ghi Nợ trùng là lỗi nếu khách hàng thực sự xác nhận hai lệnh riêng biệt. Phải phân biệt ý chí của khách hàng, mã chỉ thị và kết quả từng giao dịch.

## 1. Phân biệt các trạng thái trong chuyển tiền liên ngân hàng

Chuyển tiền liên ngân hàng có thể đi qua ngân hàng gửi, kênh thanh toán/đơn vị chuyển mạch hoặc bù trừ, ngân hàng nhận và tài khoản người thụ hưởng. Tên trạng thái cụ thể tùy hệ thống và thỏa thuận giữa các bên, nhưng về nghiệp vụ cần phân biệt các mốc sau:

| Trạng thái/mốc | Ý nghĩa | Điều chưa thể kết luận |
|---|---|---|
| Đã khởi tạo | Khách hàng nhập và xác nhận chỉ thị | Ngân hàng chưa chắc đã tiếp nhận |
| Đã tiếp nhận tại ngân hàng gửi | Ngân hàng gửi đã nhận yêu cầu và cấp mã | Chưa chắc đã kiểm tra xong hoặc ghi Nợ |
| Đã xác thực/phê duyệt | Người gửi và quyền giao dịch đã được kiểm tra | Chưa chứng minh ngân hàng nhận đã nhận lệnh |
| Đã giữ tiền | Ngân hàng gửi dành trước số tiền cho lệnh | Số dư sổ cái có thể chưa giảm |
| Đã ghi Nợ người gửi | Số dư sổ cái người gửi đã giảm | Chưa chứng minh người nhận đã được ghi Có |
| Đã gửi qua kênh thanh toán | Ngân hàng gửi đã chuyển thông điệp/lệnh ra hệ thống liên ngân hàng | Chưa chắc đối tác đã chấp nhận hoặc quyết toán |
| Đối tác/kênh đã tiếp nhận | Hệ thống trung gian hoặc ngân hàng nhận đã nhận thông điệp | Chưa chắc ngân hàng nhận chấp nhận xử lý |
| Ngân hàng nhận chấp nhận lệnh | Đối tác xác nhận lệnh đủ điều kiện để tiếp tục xử lý theo phạm vi phản hồi | Chưa chắc tài khoản người thụ hưởng đã được ghi Có |
| Đã quyết toán liên ngân hàng | Nghĩa vụ tiền giữa các ngân hàng đã được quyết toán theo cơ chế của kênh | Chưa chắc người thụ hưởng đã có số dư khả dụng |
| Đã ghi Có người thụ hưởng | Sổ cái ngân hàng nhận đã ghi tăng tài khoản đích | Chưa chắc toàn bộ khoản tiền được sử dụng nếu có phong tỏa/giữ |
| Đã khả dụng | Tiền được phép sử dụng theo trạng thái tài khoản và quy định | Không có nghĩa người nhận đã rút hoặc chi tiêu |
| Bị từ chối/trả lại/hoàn tất | Kết quả cuối theo quy tắc của kênh | Cần xem rõ đó là từ chối trước quyết toán hay trả lại sau quyết toán |

Một số kênh có thể gộp nhiều bước trong một phản hồi. Ví dụ, xác nhận cuối của hệ thống thanh toán có thể đồng thời là bằng chứng quyết toán; kênh khác chỉ xác nhận ngân hàng nhận đã nhận thông điệp. Vì vậy, ngân hàng phải biết chính xác phản hồi đến từ đâu và định nghĩa trạng thái trong thỏa thuận dịch vụ.

### “Đối tác chấp nhận” có thể có nhiều nghĩa

Phản hồi chấp nhận có thể là:

- Hệ thống chuyển mạch đã nhận và chuyển tiếp được thông điệp.
- Hệ thống bù trừ đã chấp nhận lệnh vào phiên xử lý.
- Ngân hàng nhận đã nhận lệnh và chấp nhận tiếp tục kiểm tra.
- Ngân hàng nhận xác nhận lệnh hợp lệ theo kiểm tra ban đầu nhưng đang chờ ghi sổ.
- Ngân hàng nhận xác nhận đã nhận nghĩa vụ thanh toán theo quy tắc của kênh.

Các ý nghĩa này không tương đương. Trên màn hình vận hành và chứng từ khách hàng, cần hiển thị đúng chủ thể phản hồi và bước đã đạt. Không chuyển trạng thái sang “người thụ hưởng đã nhận tiền” nếu phản hồi chỉ là xác nhận tiếp nhận hoặc chấp nhận xử lý.

### Phân biệt ghi Có với khả dụng

Ngay cả khi ngân hàng nhận xác nhận ghi Có, tài khoản đích có thể đang bị phong tỏa, hạn chế hoặc có khoản giữ. Số dư sổ cái tăng nhưng số dư khả dụng không nhất thiết tăng cùng mức. Vì vậy cần lưu riêng thời điểm ghi Có và thời điểm tiền được phép sử dụng nếu hai mốc khác nhau.

## 2. Trách nhiệm của các bên

### Ngân hàng gửi

Ngân hàng gửi chịu trách nhiệm tiếp nhận và xác thực chỉ thị của khách hàng, kiểm tra quyền giao dịch, số dư và hạn mức, ghi nhận khoản giữ/ghi Nợ theo quy trình, gửi lệnh qua đúng kênh, theo dõi phản hồi và xử lý tra soát. Ngân hàng gửi phải giữ mã chỉ thị ổn định qua các lần retry và bảo đảm một chỉ thị không bị ghi Nợ nhiều lần.

Khi đối tác đã chấp nhận nhưng chưa xác nhận ghi Có, ngân hàng gửi phải:

- Giữ trạng thái giao dịch ở mức “đang xử lý/chờ xác nhận ghi Có” hoặc trạng thái tương đương.
- Lưu mã giao dịch nội bộ, mã tham chiếu của kênh và mã phản hồi của đối tác.
- Xác định tiền người gửi đang ở trạng thái giữ, đã ghi Nợ, đã quyết toán hay đang theo dõi qua tài khoản trung gian.
- Tra cứu trạng thái gốc trước khi gửi lại, hủy hoặc hoàn tiền.
- Chủ động theo dõi thời hạn phản hồi và khởi tạo tra soát khi vượt ngưỡng.
- Thông báo cho khách hàng theo đúng trạng thái thực tế.

### Ngân hàng nhận

Ngân hàng nhận chịu trách nhiệm tiếp nhận lệnh, kiểm tra thông tin tài khoản thụ hưởng và các điều kiện nhận tiền, thực hiện kiểm soát theo quy định, ghi Có khi đủ điều kiện hoặc từ chối/trả lại theo quy tắc. Khi đã chấp nhận nhưng chưa ghi Có, ngân hàng nhận phải có trạng thái nội bộ cho biết lệnh đang chờ xử lý và lý do.

Ngân hàng nhận cần bảo đảm:

- Không ghi Có hai lần cho cùng một chỉ thị.
- Không ghi Có nhầm tài khoản hoặc loại tiền.
- Nếu tài khoản nhận bị đóng, sai thông tin hoặc không đủ điều kiện, trả kết quả từ chối/trả lại theo kênh.
- Nếu cần rà soát bổ sung, giữ lệnh trong trạng thái chờ có người phụ trách và thời hạn.
- Khi ghi Có, gửi xác nhận có mã tham chiếu, số tiền, loại tiền và thời điểm.
- Nếu đã quyết toán nhưng chưa thể ghi Có, theo dõi nghĩa vụ phải trả/tiền chờ theo quy định kế toán và quy trình tra soát.

### Đơn vị vận hành kênh thanh toán

Hệ thống chuyển mạch, bù trừ hoặc quyết toán có thể cung cấp mã tham chiếu, trạng thái tiếp nhận, kết quả phiên xử lý, kết quả quyết toán hoặc thông tin trả lại. Phạm vi trách nhiệm tùy mô hình. Không được suy ra ngân hàng nhận đã ghi Có chỉ từ trạng thái “đã chuyển thành công” của ngân hàng gửi hoặc trạng thái “đã nhận thông điệp” của kênh.

Ngân hàng gửi và ngân hàng nhận cần thống nhất:

- Ý nghĩa của từng mã trạng thái và mã phản hồi.
- Mốc nào được coi là chấp nhận, mốc nào là quyết toán cuối.
- Thời hạn phản hồi, tra soát và trả lại.
- Cách xử lý lệnh trùng, lệnh không rõ kết quả và thông điệp đến muộn.
- Cách đối chiếu phiên bù trừ/quyết toán với từng giao dịch.

## 3. Điều kiện và thông tin cần kiểm tra trước khi gửi lệnh

### Thông tin người chuyển và tài khoản nguồn

Ngân hàng gửi kiểm tra chủ tài khoản, người được ủy quyền nếu có, phương thức xác thực, hạn mức kênh, hạn mức ngày, yêu cầu phê duyệt kép và trạng thái tài khoản. Số dư khả dụng phải đủ cho số tiền chuyển và phí mà người gửi chịu. Nếu có thấu chi, chỉ sử dụng phần hạn mức còn hiệu lực và được phép dùng cho loại giao dịch này.

Các lệnh đã giữ tiền hoặc đang chờ phải được tính vào khả năng chi. Không để hai lệnh đồng thời cùng sử dụng một phần số dư hoặc hạn mức.

### Thông tin người thụ hưởng

Kiểm tra số tài khoản hoặc định danh người nhận, tên người thụ hưởng theo mức xác minh của kênh, ngân hàng nhận, mã định tuyến và loại tiền. Tài khoản nhận có thể hợp lệ về cấu trúc nhưng đã đóng, bị hạn chế nhận tiền, không nhận loại tiền đó hoặc cần rà soát thêm.

Nếu ngân hàng gửi có dịch vụ xác minh tên người nhận, kết quả cần được thể hiện đúng mức tin cậy. Không tự sửa tên người thụ hưởng hoặc thay tài khoản nhận dựa trên phỏng đoán.

### Thông tin giao dịch

Lệnh phải có số tiền, loại tiền, nội dung, phí và bên chịu phí, thời điểm yêu cầu, kênh thanh toán, mã chỉ thị duy nhất và thông tin bổ sung bắt buộc của kênh. Nếu có quy đổi ngoại tệ, phải lưu số tiền nguồn, số tiền đích, tỷ giá, thời điểm áp dụng và phí liên quan.

Mã chỉ thị của khách hàng phải liên kết với mã giao dịch ngân hàng gửi, mã tham chiếu kênh và mã giao dịch do ngân hàng nhận trả về. Các mã có thể khác nhau nhưng cần ánh xạ được để tra soát xuyên suốt.

## 4. Khi ngân hàng nhận chấp nhận nhưng chưa ghi Có

Đây là trạng thái trọng tâm của bài. Ngân hàng nhận có thể đã xác nhận chấp nhận lệnh, nhưng việc ghi Có vào tài khoản người thụ hưởng chưa được xác nhận. Có nhiều nguyên nhân và cách xử lý khác nhau.

### Các nguyên nhân thường gặp

| Nguyên nhân | Biểu hiện | Hướng kiểm tra |
|---|---|---|
| Đang xếp hàng ghi sổ | Đối tác đã nhận và chấp nhận lệnh nhưng lệnh chưa đến bước ghi Có | Kiểm tra hàng đợi, thời gian xử lý và mã lệnh tại ngân hàng nhận |
| Chờ kiểm tra bổ sung | Lệnh cần rà soát thông tin, mục đích hoặc cảnh báo | Xác định nội dung cần kiểm tra, người phụ trách và thời hạn |
| Tài khoản nhận có hạn chế | Tài khoản tồn tại nhưng bị phong tỏa, đóng hoặc hạn chế ghi Có | Xác định phạm vi hạn chế và kết quả xử lý hợp lệ |
| Sai khác dữ liệu thụ hưởng | Tên, số tài khoản hoặc loại tiền không khớp | Đối chiếu dữ liệu gốc; không tự sửa thông tin |
| Chưa hoàn tất quyết toán | Lệnh được chấp nhận xử lý nhưng phiên quyết toán chưa hoàn tất | Kiểm tra trạng thái clearing/settlement của kênh |
| Đã quyết toán, chưa ghi Có | Tiền giữa các ngân hàng đã quyết toán nhưng ngân hàng nhận chưa hạch toán tài khoản khách hàng | Tra soát khoản phải trả/tiền chờ tại ngân hàng nhận |
| Phản hồi ghi Có bị chậm/mất | Tài khoản có thể đã được ghi Có nhưng xác nhận chưa đến ngân hàng gửi | Tra cứu bằng mã gốc, không gửi lệnh mới |
| Lỗi xử lý tại ngân hàng nhận | Đối tác chấp nhận nhưng thao tác ghi sổ bị lỗi | Ngân hàng nhận phải xác định trạng thái sổ cái và xử lý phần tồn đọng |

Không thể chọn hướng hoàn tiền chỉ từ việc chưa nhận được xác nhận ghi Có. Trước tiên phải xác định lệnh đã quyết toán chưa, tài khoản người nhận đã được ghi Có chưa và phản hồi có bị chậm hay không.

### Trạng thái nên quản lý

Một mô hình trạng thái nghiệp vụ có thể gồm:

1. SENT: ngân hàng gửi đã chuyển lệnh qua kênh.
2. PARTNER_ACCEPTED: đối tác đã chấp nhận xử lý theo ý nghĩa mã phản hồi.
3. SETTLEMENT_PENDING: đang chờ quyết toán liên ngân hàng, nếu kênh có bước này.
4. SETTLED_CREDIT_PENDING: nghĩa vụ thanh toán đã quyết toán nhưng chưa có xác nhận ghi Có người thụ hưởng.
5. BENEFICIARY_CREDITED: ngân hàng nhận xác nhận đã ghi Có.
6. BENEFICIARY_CREDITED_RESTRICTED: đã ghi Có nhưng tiền chưa khả dụng đầy đủ do hạn chế tại tài khoản nhận.
7. REJECTED: lệnh bị từ chối trước khi hoàn tất.
8. RETURN_PENDING / RETURNED: đang xử lý trả lại hoặc đã trả lại tiền theo quy tắc kênh.
9. UNKNOWN_RECONCILIATION: chưa đủ bằng chứng xác định kết quả, đang tra soát.

Đây là tên trạng thái minh họa. Ngân hàng phải ánh xạ với mã thực tế của kênh và không tạo ra một trạng thái “thành công” chung làm mất khác biệt giữa chấp nhận, quyết toán và ghi Có.

## 5. Thời điểm trừ tiền người gửi và hạch toán tại ngân hàng gửi

Thời điểm ghi Nợ phụ thuộc điều khoản dịch vụ và thiết kế thanh toán. Có thể ghi Nợ ngay khi lệnh được chấp nhận tại ngân hàng gửi, giữ tiền trước rồi ghi Nợ khi gửi/được chấp nhận, hoặc ghi Nợ theo mốc khác được công bố. Chứng từ phải nêu đúng chính sách áp dụng.

### Giữ tiền trước, ghi Nợ sau

Nếu ngân hàng gửi giữ tiền khi lệnh được chấp nhận:

- Số dư sổ cái người gửi chưa thay đổi.
- Số dư khả dụng giảm theo số tiền giữ và phí nếu được giữ cùng.
- Khi lệnh chuyển sang bước ghi Nợ, khoản giữ được chuyển thành bút toán ghi Nợ; không giảm khả dụng lần thứ hai.
- Nếu lệnh bị từ chối trước ghi Nợ, khoản giữ phải được giải phóng đúng một lần.

Ví dụ tài khoản có số dư sổ cái 20.000.000 đồng. Khách hàng chuyển 6.000.000 đồng và chịu phí 3.000 đồng. Sau khi giữ 6.003.000 đồng, số dư sổ cái vẫn là 20.000.000 đồng, số dư khả dụng còn 13.997.000 đồng nếu không có khoản khác. Khi ghi Nợ, số dư sổ cái giảm còn 13.997.000 đồng; khoản giữ được tất toán mà không làm giảm khả dụng thêm lần nữa.

### Ghi Nợ ngay khi gửi lệnh

Nếu chính sách quy định ghi Nợ khi lệnh được gửi qua kênh, số dư sổ cái người gửi giảm theo số tiền chuyển và phí tại thời điểm ghi sổ. Việc đối tác chấp nhận nhưng chưa xác nhận ghi Có không làm phát sinh lần ghi Nợ thứ hai. Khoản tiền đối ứng được theo dõi theo cơ chế thanh toán và kế toán của ngân hàng.

### Bút toán minh họa khi người gửi đã bị ghi Nợ nhưng chưa có xác nhận ghi Có

Với mô hình theo dõi khoản chuyển liên ngân hàng đang xử lý, bút toán minh họa tại ngân hàng gửi có thể là:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng A | 6.000.000 | |
| Khoản chuyển liên ngân hàng chờ quyết toán/phải trả | | 6.000.000 |

Khi khoản thanh toán được quyết toán theo cơ chế của kênh, ngân hàng xử lý tài khoản trung gian/tiền thanh toán tương ứng. Ví dụ minh họa:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Khoản chuyển liên ngân hàng chờ quyết toán/phải trả | 6.000.000 | |
| Tài khoản thanh toán liên ngân hàng | | 6.000.000 |

Các tài khoản nêu trên chỉ mô tả bản chất theo dõi khoản tiền đi qua quy trình. Trong thực tế có thể dùng tài khoản phải trả, tài khoản thanh toán, tài khoản clearing, tài khoản Nostro hoặc tài khoản chờ khác tùy cơ chế quyết toán và chính sách kế toán. Nếu quyết toán đã hoàn tất nhưng người nhận chưa được ghi Có, phải xác định tài khoản theo dõi khoản phải thu/tra soát với ngân hàng nhận hoặc nghĩa vụ còn lại theo thỏa thuận; không mặc định khoản tiền vẫn nằm ở tài khoản chờ trước quyết toán.

### Phân biệt trạng thái thanh toán với trạng thái ghi sổ

Kênh có thể quyết toán trước khi ngân hàng nhận ghi Có cho người thụ hưởng. Khi đó tiền giữa các ngân hàng đã chuyển giao theo quy tắc quyết toán nhưng nghĩa vụ của ngân hàng nhận với khách hàng vẫn chưa được phản ánh đầy đủ. Ngân hàng gửi cần lưu bằng chứng quyết toán và yêu cầu ngân hàng nhận hoàn tất ghi Có hoặc xử lý trả lại.

Ngược lại, một số hệ thống thanh toán có thể yêu cầu ngân hàng nhận chỉ xác nhận chấp nhận sau khi đã đủ điều kiện ghi Có hoặc quyết toán. Không suy luận thứ tự này cho mọi kênh; phải dựa vào quy tắc chính thức của hệ thống đang sử dụng.

## 6. Trách nhiệm ghi Có và hạch toán tại ngân hàng nhận

Sau khi chấp nhận lệnh, ngân hàng nhận phải hoàn tất kiểm tra và ghi Có đúng tài khoản thụ hưởng theo thời hạn, điều kiện của kênh và chính sách. Nếu chưa thể ghi Có, phải xác định lý do và theo dõi khoản tiền nhận được.

### Trước khi ghi Có

Ngân hàng nhận kiểm tra:

- Tài khoản thụ hưởng có tồn tại và đang ở trạng thái nhận tiền.
- Tên, số tài khoản, loại tiền và thông tin định tuyến khớp dữ liệu nhận.
- Có phong tỏa, hạn chế, yêu cầu pháp lý hoặc rà soát bắt buộc không.
- Khoản tiền đã được quyết toán hoặc có căn cứ nhận theo cơ chế của kênh chưa.
- Lệnh đã được xử lý trước đó chưa; có mã trùng hoặc thông điệp gửi lại không.

Nếu đủ điều kiện, ghi Có tài khoản người thụ hưởng và phát hành xác nhận có mã tham chiếu. Nếu chưa đủ, chuyển chờ hoặc từ chối/trả lại theo quy tắc; không để lệnh ở trạng thái chấp nhận vô thời hạn mà không có người phụ trách.

### Bút toán ghi Có người thụ hưởng

Khi ngân hàng nhận đã ghi nhận nghĩa vụ tiền gửi cho người thụ hưởng, bút toán khái quát có thể là:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tài khoản thanh toán liên ngân hàng/khoản phải thu từ ngân hàng gửi | 6.000.000 | |
| Tiền gửi phải trả khách hàng B | | 6.000.000 |

Đây là ví dụ cho trường hợp ngân hàng nhận ghi nhận khoản phải thu/tiền quyết toán từ ngân hàng gửi. Nếu tiền đã quyết toán trước đó, tài khoản Nợ đối ứng có thể là tài khoản tiền thanh toán hoặc tài khoản clearing. Tên và thời điểm hạch toán phải theo cơ chế thanh toán thực tế.

### Đã ghi Có nhưng chưa khả dụng

Nếu tài khoản người nhận bị phong tỏa hoặc có hạn chế, số dư sổ cái có thể tăng nhưng số dư khả dụng không tăng tương ứng. Ngân hàng nhận phải thông báo đúng trạng thái và xử lý theo căn cứ hạn chế. Không trả lại tiền cho ngân hàng gửi chỉ vì người nhận chưa thể sử dụng tiền.

### Chấp nhận rồi phát hiện không thể ghi Có

Nếu đối tác đã gửi phản hồi chấp nhận nhưng sau đó phát hiện tài khoản nhận không hợp lệ hoặc có hạn chế, ngân hàng nhận phải cập nhật trạng thái theo quy tắc, gửi thông điệp từ chối/trả lại hoặc tra soát. Phản hồi chấp nhận ban đầu vẫn phải được lưu; không xóa hoặc ghi đè lịch sử để chỉ còn trạng thái cuối.

## 7. Xử lý khi ngân hàng nhận chưa xác nhận ghi Có

### Ngân hàng gửi cần làm gì?

1. Tra cứu giao dịch theo mã chỉ thị gốc, mã ngân hàng gửi và mã tham chiếu kênh.
2. Xác định đối tác đã chấp nhận ở tầng nào và ý nghĩa chính xác của phản hồi.
3. Kiểm tra người gửi đã bị giữ tiền hay ghi Nợ; xác định số tiền, phí và thời điểm.
4. Kiểm tra trạng thái clearing/settlement: chưa quyết toán, đang quyết toán hay đã quyết toán cuối.
5. Gửi yêu cầu tra soát trạng thái ghi Có cho ngân hàng nhận qua kênh được quy định.
6. Theo dõi thời hạn phản hồi, lưu mã vụ việc và người phụ trách.
7. Chỉ hoàn/đảo khi có căn cứ xác nhận thất bại/trả lại hoặc quyết định xử lý hợp lệ.

### Ngân hàng nhận cần phản hồi gì?

Phản hồi tra soát cần xác định:

- Lệnh có tồn tại trong hệ thống nhận không.
- Mã tham chiếu và mã giao dịch tương ứng.
- Đã ghi Có hay chưa; nếu có, thời điểm, số tiền, loại tiền và trạng thái khả dụng.
- Nếu chưa ghi Có, lý do và bước xử lý tiếp theo.
- Nếu bị từ chối, mã/lý do từ chối và trạng thái tiền.
- Nếu đã trả lại, mã trả lại, số tiền, thời điểm và tham chiếu quyết toán.

Không chỉ trả lời “đã nhận lệnh” lần nữa khi câu hỏi của ngân hàng gửi là “đã ghi Có cho người thụ hưởng chưa?”. Phản hồi phải trả lời đúng nội dung tra soát.

### Các hướng kết thúc

| Kết quả tra soát | Hướng xử lý tại ngân hàng gửi |
|---|---|
| Ngân hàng nhận xác nhận đã ghi Có | Cập nhật giao dịch gốc thành đã ghi Có/hoàn tất theo quy tắc; không ghi Nợ lại |
| Ngân hàng nhận đã ghi Có nhưng tiền bị hạn chế | Thông báo đã ghi Có nhưng khả dụng bị hạn chế; không tự hoàn tiền |
| Ngân hàng nhận chưa ghi Có, lệnh vẫn đang xử lý | Tiếp tục chờ trong thời hạn quy định; theo dõi settlement và trách nhiệm của đối tác |
| Ngân hàng nhận từ chối trước quyết toán | Hủy/giải phóng khoản giữ hoặc hoàn/đảo số đã ghi Nợ theo quy trình |
| Ngân hàng nhận đã trả lại tiền | Đối chiếu tiền trả về và ghi Có lại người gửi đúng một lần |
| Đã quyết toán nhưng chưa ghi Có và chưa trả lại | Mở vụ việc tra soát với đối tác; theo dõi khoản phải thu/phải trả phù hợp, không tự kết luận thất bại |
| Không có phản hồi hoặc phản hồi mâu thuẫn | Giữ trạng thái chưa rõ kết quả, đối chiếu kênh và hai ngân hàng; không gửi lệnh mới |

## 8. Phân biệt retry với hai lệnh chuyển tiền hợp lệ

Một lệnh liên ngân hàng có thể được gửi lại bởi khách hàng, ngân hàng gửi hoặc cơ chế truyền thông điệp khi không nhận được phản hồi. Retry phải tiếp tục tham chiếu lệnh gốc. Nếu tạo lệnh mới với mã khác, hệ thống có thể thực hiện hai khoản chuyển riêng.

### Một lệnh bị gửi lại

Khách hàng có số dư khả dụng 15.000.000 đồng và lập một lệnh chuyển 5.000.000 đồng đến ngân hàng B. Ngân hàng gửi đã ghi Nợ và ngân hàng B phản hồi chấp nhận lệnh, nhưng xác nhận ghi Có chưa về. Ứng dụng hoặc nhân viên gửi lại cùng chỉ thị vì nghĩ lần đầu chưa thành công.

Hệ thống phải nhận diện cùng mã chỉ thị/mã nghiệp vụ, tra cứu trạng thái gốc và trả trạng thái “đối tác đã chấp nhận, chờ xác nhận ghi Có” hoặc trạng thái hiện tại. Không tạo lệnh thứ hai, không ghi Nợ thêm 5.000.000 đồng và không gửi lại thông điệp như một giao dịch mới.

### Hai lệnh hợp lệ cùng trừ tiền một tài khoản

Khách hàng có số dư khả dụng 15.000.000 đồng và chủ động xác nhận hai lệnh độc lập, mỗi lệnh 5.000.000 đồng, có hai mã chỉ thị riêng và hai người thụ hưởng hoặc cùng một người thụ hưởng. Nếu cả hai lệnh đều được xác thực, vượt hạn mức và đủ số dư, ngân hàng gửi ghi Nợ tổng cộng 10.000.000 đồng. Mỗi lệnh được theo dõi trạng thái chấp nhận, quyết toán và ghi Có riêng. Đây là hai giao dịch hợp lệ.

| Dấu hiệu | Retry cùng một lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Ý chí khách hàng | Một lần xác nhận; lần sau gửi lại do timeout/mất phản hồi | Hai lần xác nhận độc lập |
| Mã chỉ thị | Cùng mã gốc | Hai mã riêng |
| Mã tham chiếu kênh | Cùng giao dịch gốc hoặc có quan hệ retry được kênh định nghĩa | Hai tham chiếu giao dịch độc lập |
| Ghi Nợ người gửi | Tối đa một lần | Mỗi lệnh một lần |
| Ghi Có người nhận | Một lần cho lệnh gốc | Mỗi lệnh một lần nếu ngân hàng nhận đủ điều kiện |
| Đối soát | Tra cứu trạng thái của giao dịch gốc | Đối chiếu riêng từng lệnh và kết quả |

Không gộp hai lệnh vì cùng số tiền, tài khoản nguồn hoặc người thụ hưởng. Cũng không coi nhiều lần gửi cùng một thông điệp là nhiều chỉ thị hợp lệ. Mã chỉ thị và bằng chứng xác nhận của khách hàng là căn cứ phân biệt.

### Retry thông điệp giữa các ngân hàng

Ngân hàng gửi có thể truyền lại thông điệp cho đối tác khi chưa nhận được phản hồi. Việc truyền lại phải tuân theo quy tắc của kênh, giữ mã tham chiếu hoặc cặp mã liên kết retry và cho phép ngân hàng nhận nhận diện giao dịch đã xử lý. Ngân hàng nhận phải tra cứu giao dịch trước khi ghi Có; thông điệp lặp không được tạo thêm bút toán.

Nếu kênh cấp mã thông điệp mới cho lần truyền lại, phải có trường tham chiếu đến giao dịch gốc và quy tắc chống xử lý trùng tương ứng. Không giả định rằng mọi mã thông điệp mới đều là một ý chí thanh toán mới của khách hàng.

## 9. Hủy, thu hồi và trả lại tiền

### Hủy trước khi đối tác chấp nhận

Nếu lệnh chưa được đối tác chấp nhận và chưa quyết toán, ngân hàng gửi có thể yêu cầu hủy theo quy tắc của kênh. Nếu người gửi đã bị giữ tiền, giải phóng khoản giữ khi hủy được xác nhận. Nếu đã ghi Nợ, hoàn/đảo theo trạng thái thực tế và quy trình kế toán.

### Yêu cầu thu hồi sau khi đối tác chấp nhận

Sau khi đối tác đã chấp nhận, ngân hàng gửi không được mặc định có thể hủy đơn phương. Khả năng thu hồi phụ thuộc thời điểm, trạng thái quyết toán, quy tắc hệ thống thanh toán và sự đồng ý/căn cứ từ ngân hàng nhận hoặc người thụ hưởng. Gửi yêu cầu thu hồi không đồng nghĩa tiền đã được trả lại.

### Trả lại trước hoặc sau quyết toán

Nếu lệnh bị từ chối trước quyết toán, kênh có thể trả kết quả từ chối mà chưa có dòng tiền thanh toán cuối. Nếu đã quyết toán, việc trả lại có thể là một giao dịch hoàn trả riêng từ ngân hàng nhận về ngân hàng gửi. Cần phân biệt:

- **Từ chối:** lệnh không được chấp nhận/không tiếp tục trước khi hoàn tất.
- **Hủy:** lệnh được dừng theo quyền và quy tắc tại thời điểm cho phép.
- **Thu hồi:** yêu cầu lấy lại lệnh/tiền đã gửi; có thể cần đối tác hoặc người thụ hưởng đồng ý.
- **Trả lại:** ngân hàng nhận chuyển tiền ngược về ngân hàng gửi theo quy tắc trả lại.
- **Hoàn tiền cho khách hàng:** ngân hàng gửi ghi Có lại tài khoản người chuyển sau khi có căn cứ và nhận diện đúng số tiền phải hoàn.

### Bút toán hoàn trả minh họa

Nếu ngân hàng gửi đã ghi Nợ khách hàng và theo dõi khoản chuyển chờ, sau khi nhận được tiền trả lại hợp lệ, bút toán khái quát có thể là:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tài khoản thanh toán liên ngân hàng/tiền nhận trả về | 5.000.000 | |
| Tiền gửi phải trả khách hàng A | | 5.000.000 |

Nếu tiền trả về đang được ghi nhận qua tài khoản chờ, cần tất toán tài khoản chờ trước hoặc theo quy trình hạch toán đã duyệt. Không ghi Có khách hàng trước khi xác minh tiền đã về hoặc có căn cứ ghi nhận khoản phải thu đủ điều kiện. Không ghi Có hai lần khi vừa nhận thông báo trả lại vừa nhận tiền thực tế.

Nếu ngân hàng nhận đã ghi Có người thụ hưởng, không được tự ý ghi Nợ tài khoản đó để hoàn trả khi chưa có căn cứ. Việc thu hồi sau ghi Có phải tuân thủ quy tắc kênh, hợp đồng và quy định pháp lý.

## 10. Phí, tỷ giá và số tiền thực nhận

Chứng từ cần tách số tiền chuyển, phí ngân hàng gửi, phí trung gian/ngân hàng nhận nếu biết, loại tiền và tỷ giá. Với chuyển ngoại tệ, số tiền người gửi bị trừ có thể khác số tiền người thụ hưởng nhận do tỷ giá và phí.

Nếu đối tác chấp nhận lệnh nhưng chưa ghi Có, phí phải được xử lý theo sự kiện phát sinh và biểu phí:

- Phí tiếp nhận/xử lý có thể phát sinh theo điều kiện riêng, kể cả khi lệnh chưa hoàn tất, nếu đã được công bố và hợp lệ.
- Phí chuyển thành công chỉ được thu khi sự kiện thu phí tương ứng đã phát sinh.
- Phí bị hoàn hoặc không hoàn phải theo điều khoản, không tự động hoàn mọi loại phí khi giao dịch trả lại.
- Nếu giao dịch trả lại có phí ngân hàng đối tác, phải xác định bên chịu phí và chứng từ.

Ví dụ khách hàng chuyển 5.000.000 đồng, phí ngân hàng gửi 3.000 đồng. Nếu người gửi chịu phí, tổng ghi Nợ là 5.003.000 đồng; số tiền gửi qua kênh là 5.000.000 đồng. Nếu người nhận thực nhận thấp hơn do phí ngân hàng nhận/trung gian, chứng từ phải thể hiện điều kiện phí và dữ liệu có được từ đối tác; không tự suy ra số tiền nhận cuối khi chưa có xác nhận.

## 11. Tra soát khi chưa có xác nhận ghi Có

Tra soát phải tập trung vào câu hỏi cụ thể: đối tác đã chấp nhận ở mức nào, đã quyết toán chưa, đã ghi Có tài khoản người thụ hưởng chưa và nếu chưa thì tiền đang được theo dõi ở đâu.

### Bộ thông tin tra soát

Ngân hàng gửi cần cung cấp:

- Mã chỉ thị khách hàng và mã giao dịch nội bộ.
- Mã tham chiếu của kênh thanh toán và mã phản hồi chấp nhận.
- Ngân hàng gửi/nhận, tài khoản nguồn/đích, tên người thụ hưởng.
- Số tiền, loại tiền, phí và tỷ giá nếu có.
- Thời điểm gửi, thời điểm đối tác chấp nhận, thời điểm ghi Nợ và ngày giá trị.
- Trạng thái quyết toán nếu kênh cung cấp.
- Chứng từ/biên nhận và các lần retry có liên quan.
- Câu hỏi tra soát rõ ràng: xác nhận ghi Có, lý do chưa ghi Có, trạng thái trả lại hoặc xác nhận giao dịch trùng.

### Thời hạn và cấp xử lý

Thời hạn phản hồi phải theo quy tắc của kênh và thỏa thuận giữa ngân hàng. Khi vượt thời hạn, vụ việc cần được chuyển cấp vận hành/đối soát hoặc đầu mối quan hệ ngân hàng đối tác. Không tự đặt một SLA chung cho mọi kênh. Mỗi vụ việc phải có thời điểm mở, hạn phản hồi, người phụ trách, lần nhắc và kết quả.

### Kết quả tra soát cần được lưu

Lưu phản hồi gốc của đối tác, thời điểm nhận, mã vụ việc, kết luận, hành động tài chính và người phê duyệt. Nếu đối tác xác nhận đã ghi Có, cập nhật trạng thái giao dịch gốc và thông báo khách hàng. Nếu xác nhận chưa ghi Có nhưng lệnh còn xử lý, tiếp tục theo dõi. Nếu xác nhận trả lại, đối chiếu tiền thực nhận và hoàn cho khách hàng đúng một lần.

## 12. Đối soát cuối ngày giữa ngân hàng gửi, kênh và ngân hàng nhận

Đối soát phải nối được bốn lớp:

1. Chỉ thị và xác thực của khách hàng.
2. Trạng thái giao dịch tại ngân hàng gửi.
3. Thông điệp, trạng thái clearing/settlement và phản hồi của kênh.
4. Trạng thái ghi Có/trả lại và sổ phụ tại ngân hàng nhận.

### Các nhóm giao dịch phải đối chiếu

| Nhóm | Nội dung đối chiếu | Hướng xử lý sai lệch |
|---|---|---|
| Đã ghi Nợ, đối tác chấp nhận, chưa ghi Có | Mã gốc, trạng thái đối tác, settlement, tài khoản nhận | Mở/tiếp tục tra soát; không ghi Nợ lại |
| Đã ghi Nợ, chưa có phản hồi đối tác | Kiểm tra kênh có nhận lệnh không, có mã tham chiếu không | Tra cứu kênh trước khi retry |
| Đã quyết toán, chưa ghi Có | Số tiền quyết toán, khoản phải thu/phải trả, xác nhận ngân hàng nhận | Yêu cầu ngân hàng nhận ghi Có hoặc trả lại |
| Đã ghi Có, ngân hàng gửi chưa cập nhật | Bằng chứng ghi Có và mã tham chiếu | Cập nhật trạng thái gốc; không gửi lệnh mới |
| Đã bị từ chối nhưng tiền chưa hoàn | Trạng thái từ chối, khoản giữ, bút toán ghi Nợ | Giải phóng giữ hoặc hoàn/đảo theo đúng mốc |
| Đã trả lại nhưng khách hàng chưa được hoàn | Tiền trả về, tài khoản chờ và bút toán hoàn khách hàng | Hoàn đúng một lần sau khi đối chiếu |
| Một mã chỉ thị có nhiều thông điệp | Mã gốc, quan hệ retry, bút toán và kết quả từng thông điệp | Loại trừ xử lý trùng, xác định kết quả cuối |
| Hai mã chỉ thị riêng cùng số tiền | Hai lần xác nhận và hai bộ trạng thái | Giữ hai giao dịch riêng nếu đều hợp lệ |

### Đối chiếu số tiền

Với từng giao dịch, đối chiếu số tiền người gửi bị ghi Nợ, phí, số tiền ngân hàng gửi đưa vào kênh, số tiền quyết toán và số tiền ngân hàng nhận ghi Có/trả lại. Nếu có phí hoặc tỷ giá, phần chênh lệch phải giải thích được bằng điều khoản và chứng từ.

Tổng số tiền ghi Nợ khách hàng không nhất thiết bằng tổng tiền ghi Có người thụ hưởng nếu có phí, quy đổi hoặc giao dịch trả lại; nhưng mọi chênh lệch phải được phân loại và truy vết. Không bù trừ nhiều giao dịch khác nhau chỉ để khớp tổng ngày nếu chưa có đối chiếu theo mã giao dịch.

### Tài khoản chuyển tiền chờ

Các khoản đã ghi Nợ nhưng chưa có kết quả cuối phải được theo dõi trong tài khoản chờ/phải trả/phải thu thích hợp theo chính sách kế toán. Mỗi khoản có tuổi nợ, mã tham chiếu, trạng thái, số tiền, loại tiền, ngân hàng đối tác, người phụ trách và thời hạn. Không để khoản treo không có chủ sở hữu hoặc tự động xóa khi quá ngày.

Nếu giao dịch đã quyết toán nhưng chưa ghi Có, phải phân loại khác với giao dịch chưa quyết toán. Hai trường hợp có rủi ro và cách xử lý khác nhau; không gom vào một tài khoản hoặc trạng thái không phân biệt nếu điều đó làm mất thông tin về nơi đang giữ nghĩa vụ.

## 13. Khi tải giao dịch tăng cao

Chuyển tiền liên ngân hàng chịu ảnh hưởng của giờ cao điểm, phiên bù trừ, thời gian phản hồi của ngân hàng nhận, giới hạn của kênh và sự cố kết nối. Ngân hàng cần đặt mục tiêu độ trễ theo từng kênh cho tiếp nhận, gửi thông điệp, phản hồi chấp nhận, quyết toán, xác nhận ghi Có và tra soát. Theo dõi p95/p99, tỷ lệ timeout, số lệnh đối tác đã chấp nhận nhưng chưa ghi Có, tuổi của khoản chờ và thời gian đóng vụ việc.

Trong mọi mức tải:

- Một chỉ thị chỉ được ghi Nợ tối đa một lần.
- Một chỉ thị chỉ được ghi Có tối đa một lần tại ngân hàng nhận.
- Retry phải giữ quan hệ với mã gốc và không tạo chỉ thị mới.
- Hai chỉ thị riêng được khách hàng xác nhận phải được xử lý riêng.
- Số dư khả dụng, khoản giữ và hạn mức phải được kiểm tra nhất quán trước khi chấp nhận lệnh.
- Phản hồi chấp nhận của đối tác không được hiển thị thành xác nhận ghi Có nếu hai trạng thái khác nhau.
- Nếu đã ghi Nợ mà chưa rõ kết quả, giữ trạng thái chờ và tra cứu mã gốc trước khi retry, hủy hoặc hoàn.
- Nếu đã quyết toán nhưng chưa ghi Có, phải theo dõi nghĩa vụ với ngân hàng nhận; không tự coi tiền đã quay về.
- Khoản tiền trả lại chỉ được ghi Có cho người gửi một lần sau khi đối chiếu đúng mã và số tiền.
- Đối soát cuối ngày phải phát hiện các lệnh chưa rõ kết quả, giao dịch trùng, khoản trả lại chưa hoàn và khoản quyết toán chưa ghi Có.

Không hạ tiêu chuẩn kiểm tra hoặc gửi lệnh mới để cải thiện tỷ lệ phản hồi. Độ trễ được đánh giá cùng tỷ lệ ghi Nợ trùng, ghi Có trùng, sai số dư, tuổi khoản treo và khả năng tra soát. Một giao dịch chậm nhưng có trạng thái rõ, tiền được theo dõi đầy đủ và có thời hạn xử lý có thể được quản lý; một giao dịch phản hồi nhanh nhưng không chứng minh được tiền đến đâu là không đạt.

## 14. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra sự khác nhau giữa chấp nhận lệnh, quyết toán, ghi Có và khả dụng. Thời hạn phản hồi, thời điểm quyết toán, quy tắc trả lại và phí phải theo quy định của kênh cùng thỏa thuận giữa các ngân hàng.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| IB-01 | Ngân hàng gửi mới tiếp nhận lệnh | Có mã giao dịch và trạng thái tiếp nhận; chưa khẳng định đối tác đã nhận |
| IB-02 | Kênh xác nhận đã tiếp nhận thông điệp | Hiển thị đã gửi/đã tiếp nhận theo đúng tầng; chưa coi là ghi Có |
| IB-03 | Ngân hàng nhận chấp nhận xử lý nhưng chưa xác nhận ghi Có | Trạng thái chờ xác nhận ghi Có; không thông báo người thụ hưởng đã nhận tiền |
| IB-04 | Đối tác chấp nhận lệnh và ngân hàng gửi đã ghi Nợ | Người gửi giảm đúng một lần; lưu mã phản hồi và trạng thái chưa ghi Có |
| IB-05 | Ngân hàng gửi chỉ giữ tiền, chưa ghi Nợ | Số dư sổ cái không đổi; số dư khả dụng giảm đúng khoản giữ |
| IB-06 | Đối tác xác nhận ghi Có người thụ hưởng | Cập nhật trạng thái lệnh gốc, lưu thời điểm và mã tham chiếu; không ghi Nợ lại |
| IB-07 | Người nhận đã ghi Có nhưng tài khoản bị hạn chế | Số dư sổ cái tăng; khả dụng phản ánh hạn chế; không tự hoàn tiền |
| IB-08 | Kênh đã quyết toán nhưng ngân hàng nhận chưa ghi Có | Theo dõi khoản phải thu/phải trả phù hợp và tra soát ngân hàng nhận |
| IB-09 | Đối tác chấp nhận nhưng phiên quyết toán chưa hoàn tất | Giữ trạng thái chờ quyết toán; không tuyên bố đã hoàn tất |
| IB-10 | Tài khoản nhận không hợp lệ trước khi ghi Nợ | Từ chối lệnh; số dư người gửi không đổi |
| IB-11 | Tài khoản nhận không hợp lệ sau khi ghi Nợ | Theo dõi khoản chuyển chờ và xử lý từ chối/trả lại; không để tiền mất dấu |
| IB-12 | Một lệnh bị gửi lại cùng mã sau timeout | Tra cứu lệnh gốc; chỉ một lần ghi Nợ và một lần ghi Có |
| IB-13 | Hai lệnh riêng có hai mã chỉ thị và được khách hàng xác nhận riêng | Xử lý độc lập; ghi Nợ riêng từng lệnh nếu đủ điều kiện |
| IB-14 | Ngân hàng gửi truyền lại thông điệp cho đối tác | Đối tác nhận diện quan hệ retry; không ghi Có trùng |
| IB-15 | Không có phản hồi sau khi gửi lệnh | Giữ trạng thái chưa rõ; tra cứu kênh trước khi gửi lại |
| IB-16 | Đối tác xác nhận từ chối trước quyết toán | Giải phóng khoản giữ hoặc hoàn/đảo ghi Nợ theo đúng trạng thái |
| IB-17 | Giao dịch đã quyết toán nhưng chưa ghi Có | Mở tra soát; không tự ghi Nợ lại hoặc đánh dấu thất bại |
| IB-18 | Đối tác xác nhận đã trả lại tiền | Đối chiếu tiền trả về và ghi Có người gửi đúng một lần |
| IB-19 | Có yêu cầu thu hồi sau khi đối tác chấp nhận | Xử lý theo quy tắc kênh; không coi yêu cầu thu hồi là tiền đã trả |
| IB-20 | Phí do người gửi chịu | Tổng ghi Nợ gồm tiền chuyển và phí đúng; số tiền gửi qua kênh được tách riêng |
| IB-21 | Có quy đổi ngoại tệ | Chứng từ có tiền nguồn, tiền đích, tỷ giá, thời điểm và phí |
| IB-22 | Đối tác gửi xác nhận ghi Có muộn sau khi ngân hàng gửi mở tra soát | Cập nhật cùng giao dịch gốc; không tạo giao dịch mới |
| IB-23 | Hai thông điệp có cùng nội dung nhưng mã chỉ thị khác nhau | Kiểm tra ý chí khách hàng; không tự gộp thành một giao dịch |
| IB-24 | Đối soát cuối ngày có khoản chờ | Mỗi khoản có mã, số tiền, loại tiền, ngân hàng đối tác, tuổi khoản, người phụ trách và hạn xử lý |
| IB-25 | Tải cao gây timeout sau khi đối tác đã chấp nhận | Giữ mã gốc, không ghi Nợ lại; tra cứu trạng thái ghi Có/quyết toán |
| IB-26 | Một giao dịch đã ghi Nợ, đã quyết toán nhưng chưa xác nhận ghi Có | Không hoàn tự động; tiếp tục tra soát với ngân hàng nhận và theo dõi nghĩa vụ |
| IB-27 | Sao kê/biên nhận được phát hành khi lệnh còn chờ | Hiển thị đúng trạng thái chờ; không ghi là thành công cuối |
| IB-28 | Kết thúc tra soát với kết quả ghi Có hoặc trả lại | Lưu phản hồi đối tác, kết luận, bút toán và thông báo khách hàng theo kết quả |

Một ca nghiệm thu cần kiểm tra mã chỉ thị khách hàng, mã giao dịch ngân hàng gửi, mã tham chiếu kênh, phản hồi ngân hàng nhận, trạng thái quyết toán, bút toán Nợ/Có, số dư người gửi, số dư người nhận, phí và trạng thái khả dụng. Nếu chưa có xác nhận ghi Có, phải chứng minh được khoản tiền đang được theo dõi ở đâu, ai chịu trách nhiệm và bước xử lý tiếp theo là gì.

## 15. Những lỗi nghiệp vụ cần tránh

- Coi phản hồi tiếp nhận/chấp nhận của đối tác là bằng chứng người thụ hưởng đã được ghi Có.
- Coi đã ghi Nợ người gửi là tiền đã được quyết toán liên ngân hàng.
- Coi đã quyết toán là người nhận chắc chắn có số dư khả dụng.
- Gửi lại bằng mã mới khi lệnh gốc đã được đối tác chấp nhận nhưng chưa xác nhận ghi Có.
- Ghi Nợ người gửi hai lần cho cùng một chỉ thị.
- Ghi Có người thụ hưởng hai lần do đối tác nhận lại cùng thông điệp.
- Gộp hai lệnh hợp lệ thành một chỉ vì cùng số tiền và người nhận.
- Tự động hoàn tiền khi chưa biết lệnh đã quyết toán hoặc người nhận đã được ghi Có chưa.
- Coi yêu cầu thu hồi là xác nhận tiền đã quay về.
- Ghi Có lại người gửi khi mới nhận thông báo trả lại nhưng chưa đối chiếu số tiền và mã giao dịch.
- Không phân biệt khoản chuyển chưa quyết toán với khoản đã quyết toán nhưng chưa ghi Có.
- Để khoản chờ không có người phụ trách, thời hạn và mã tham chiếu.
- Hiển thị trạng thái thành công trong khi ngân hàng nhận mới chỉ chấp nhận xử lý.
- Điều chỉnh số dư tổng hoặc xóa lịch sử giao dịch để làm khớp đối soát.

Giao dịch liên ngân hàng đạt yêu cầu khi ngân hàng xác định rõ đối tác đã chấp nhận ở mức nào, tiền đã được giữ/ghi Nợ và quyết toán đến đâu, người thụ hưởng đã được ghi Có hay chưa; mọi trạng thái đều có mã tham chiếu, trách nhiệm xử lý và bằng chứng. Khi kết quả chưa rõ, phải tra soát giao dịch gốc và bảo toàn số dư, bút toán, quyền lợi của cả người chuyển lẫn người nhận.
