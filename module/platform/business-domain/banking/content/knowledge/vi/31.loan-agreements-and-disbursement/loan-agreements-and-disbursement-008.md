# Lệnh giải ngân đã trích nguồn nhưng chưa đến người hưởng

Trong nghiệp vụ giải ngân, ngân hàng có thể đã ghi nhận khoản vay hoặc trích tiền từ tài khoản nguồn, đồng thời đã gửi lệnh thanh toán sang hệ thống trung gian/ngân hàng nhận, nhưng người hưởng chưa xác nhận nhận được tiền. Đây là tình huống cần theo dõi riêng trạng thái khoản vay, trạng thái lệnh thanh toán và trạng thái quyết toán. Không thể kết luận giao dịch thất bại chỉ vì người hưởng chưa thấy tiền; cũng không thể coi giao dịch hoàn tất chỉ vì tài khoản nguồn đã bị ghi Nợ.

Ngân hàng cần xác định tiền đang ở đâu, ai đang giữ/kiểm soát khoản tiền, lệnh đã được chấp nhận hay chưa, đã quyết toán liên ngân hàng chưa, tài khoản người hưởng có được ghi Có chưa và khoản vay đã được ghi nhận dư nợ theo thời điểm nào. Mọi bước xử lý phải gắn với cùng mã lệnh giải ngân để tránh ghi Nợ, ghi Có hoặc ghi tăng dư nợ hai lần.

Chủ đề này tập trung vào tình huống lệnh giải ngân đã trích nguồn nhưng chưa đến người hưởng: cách phân biệt trạng thái, tác động đến số dư và dư nợ, bút toán trung gian, tra soát, hoàn trả, gửi lại lệnh và đối soát cuối ngày.

## 1. Phân biệt trích nguồn, gửi lệnh, quyết toán và ghi Có người hưởng

Một lệnh giải ngân thường đi qua nhiều mốc nghiệp vụ. Các mốc này có thể do nhiều hệ thống/bộ phận xác nhận và không đồng nghĩa với nhau.

| Mốc | Ý nghĩa | Bằng chứng thường dùng |
|---|---|---|
| Phê duyệt giải ngân | Khoản vay và lần rút vốn được duyệt, điều kiện giải ngân đạt. | Quyết định tín dụng, hợp đồng, checklist điều kiện, phê duyệt lệnh. |
| Trích nguồn/ghi nhận giải ngân | Ngân hàng ghi Nợ nguồn tiền hoặc ghi nhận khoản vay đã giải ngân theo chính sách kế toán và hợp đồng. | Bút toán, sổ phụ, mã giải ngân, ngày giá trị. |
| Gửi lệnh thanh toán | Chỉ thị thanh toán được gửi tới hệ thống thanh toán/ngân hàng nhận. | Mã lệnh, mã tham chiếu, thời điểm gửi và phản hồi tiếp nhận. |
| Được hệ thống thanh toán chấp nhận | Lệnh qua kiểm tra định dạng/tài khoản/quy tắc và được nhận xử lý. | Trạng thái accepted/received hoặc thông báo tương đương. |
| Quyết toán liên ngân hàng | Tiền được chuyển qua tài khoản thanh toán/đại lý theo cơ chế của tuyến thanh toán. | Xác nhận quyết toán, biến động tài khoản thanh toán/Nostro hoặc thông điệp liên quan. |
| Ngân hàng người hưởng chấp nhận | Ngân hàng nhận đã tiếp nhận lệnh và đang xử lý ghi Có. | Phản hồi ngân hàng nhận, mã tham chiếu giao dịch. |
| Ghi Có người hưởng | Tiền đã được ghi Có vào tài khoản người thụ hưởng theo xác nhận hợp lệ. | Xác nhận ghi Có, sao kê hoặc phản hồi cuối cùng của ngân hàng nhận. |
| Bị từ chối/trả lại | Lệnh không thể thực hiện hoặc tiền đã được trả về ngân hàng chuyển. | Mã lý do từ chối/trả lại, giao dịch hoàn trả và biến động tài khoản. |

Tài khoản nguồn có thể là khoản vay được giải ngân, tài khoản tiền gửi của khách hàng, tài khoản thanh toán của ngân hàng hoặc tài khoản trung gian. Phải xác định rõ nguồn trong từng sản phẩm. Nếu tiền được giải ngân trực tiếp cho nhà cung cấp, khách hàng vay có thể không nhận tiền vào tài khoản tiền gửi của mình nhưng vẫn là bên có nghĩa vụ trả nợ theo hợp đồng và điều kiện giải ngân.

## 2. Các trạng thái nghiệp vụ cần phân biệt

Không nên gộp mọi trường hợp người hưởng chưa nhận tiền vào một trạng thái “thất bại”. Mỗi trạng thái dẫn đến cách xử lý và tác động hạn mức/số dư khác nhau.

| Trạng thái | Ý nghĩa | Xử lý chính |
|---|---|---|
| Chưa gửi | Đã lập lệnh nhưng chưa chuyển sang hệ thống thanh toán. | Kiểm tra điều kiện, có thể sửa/hủy theo thẩm quyền. |
| Đã gửi, chờ phản hồi | Lệnh đã rời hệ thống khởi tạo nhưng chưa có phản hồi tiếp nhận cuối. | Tra cứu theo mã gốc; không gửi lệnh mới bằng mã khác. |
| Đã tiếp nhận | Hệ thống thanh toán/ngân hàng nhận đã nhận lệnh. | Theo dõi xử lý tiếp; chưa mặc nhiên là người hưởng đã nhận tiền. |
| Đang quyết toán | Lệnh đang đi qua tuyến thanh toán, chưa có xác nhận cuối. | Theo dõi tài khoản thanh toán/trung gian và giữ trạng thái khoản tiền. |
| Đã quyết toán, chờ ghi Có | Tiền đã được chuyển đến ngân hàng nhận hoặc đã quyết toán theo tuyến, nhưng chưa có xác nhận ghi Có cuối. | Tra soát ngân hàng nhận; không đảo giao dịch chỉ vì chậm hiển thị. |
| Chưa rõ kết quả | Không xác định được lệnh đã thành công hay thất bại do timeout/mất phản hồi. | Giữ nguyên tham chiếu và đối chiếu; không tạo giao dịch trùng. |
| Bị từ chối trước quyết toán | Lệnh bị từ chối trước khi tiền được chuyển đi. | Hủy/giải phóng khoản giữ; đảo bút toán nếu đã ghi nhận theo quy trình. |
| Trả lại sau quyết toán | Tiền đã đi qua tuyến nhưng ngân hàng nhận trả về. | Ghi nhận khoản tiền hoàn về, đối chiếu lý do và xử lý dư nợ/nguồn tiền theo hợp đồng. |
| Ghi Có thành công | Người hưởng đã nhận tiền. | Hoàn tất trạng thái thanh toán và lưu bằng chứng. |
| Đã hủy hợp lệ | Lệnh được dừng trước thời điểm không thể thu hồi. | Xác nhận lệnh đã bị hủy; giải phóng phần chưa sử dụng theo quy tắc. |

Một phản hồi “đã tiếp nhận” chỉ chứng minh lệnh đã được nhận xử lý. Một phản hồi “đã quyết toán” có thể chứng minh nghĩa vụ giữa các ngân hàng đã được hoàn tất theo tuyến, nhưng chưa phải lúc nào cũng là bằng chứng tài khoản người hưởng đã ghi Có. Cần đọc đúng trạng thái và ý nghĩa của từng thông điệp.

## 3. Vì sao tiền đã trích nguồn nhưng người hưởng chưa nhận

Các nguyên nhân thường gặp:

- Thông tin tài khoản người hưởng sai, thiếu hoặc không còn hoạt động.
- Tên người hưởng không khớp quy tắc kiểm tra của ngân hàng nhận.
- Ngân hàng nhận đang kiểm tra tuân thủ, AML/sanctions hoặc yêu cầu chứng từ bổ sung.
- Lệnh được gửi ngoài giờ xử lý hoặc gần thời điểm đóng phiên thanh toán.
- Hệ thống thanh toán/ngân hàng nhận chậm phản hồi hoặc đang bảo trì.
- Lệnh bị giữ để kiểm tra hạn mức, mục đích hoặc thông tin người thụ hưởng.
- Sai mã ngân hàng, chi nhánh, loại tiền hoặc tuyến thanh toán.
- Ngân hàng nhận đã nhận tiền nhưng chưa ghi Có do tài khoản bị phong tỏa, đóng hoặc không đủ điều kiện nhận.
- Lệnh đã bị từ chối/trả lại nhưng phản hồi chưa được cập nhật về hệ thống nguồn.
- Tiền đã ghi Có nhưng thông báo cho khách hàng hoặc dữ liệu hiển thị bị chậm.

Việc xác định nguyên nhân phải dựa trên mã phản hồi, chứng từ thanh toán và xác nhận từ ngân hàng liên quan. Không tự suy đoán từ thời gian chậm hoặc từ lời báo của người hưởng.

## 4. Thông tin cần tra cứu cho một lệnh giải ngân

Mỗi lần giải ngân cần có một bộ định danh để nối quyết định tín dụng, chỉ thị của khách hàng, bút toán và giao dịch thanh toán.

| Nhóm thông tin | Trường cần lưu/tra cứu |
|---|---|
| Khoản vay | Mã khách hàng, mã hợp đồng, mã facility, mã đợt rút vốn, số tiền được duyệt và số dư hạn mức. |
| Chỉ thị giải ngân | Mã yêu cầu, thời điểm khách hàng xác nhận, người phê duyệt, mục đích và nội dung thanh toán. |
| Tài khoản nguồn | Số tài khoản/mã tài khoản, đồng tiền, số tiền bị trích, số dư trước/sau và ngày giá trị. |
| Người hưởng | Tên, số tài khoản, ngân hàng nhận, chi nhánh/tuyến, đồng tiền và thông tin định danh cần thiết. |
| Thanh toán | Mã giao dịch thanh toán, mã tham chiếu end-to-end, mã ngân hàng nhận, thời điểm gửi và phản hồi. |
| Quyết toán | Mã phiên/lô, tài khoản thanh toán/Nostro, ngày giá trị và số tiền đã quyết toán. |
| Bút toán | Mã bút toán gốc, tài khoản Nợ/Có, trạng thái hạch toán, mã đảo/hoàn nếu có. |
| Tra soát | Mã tra soát, ngân hàng liên quan, lý do, người phụ trách, thời hạn và kết quả. |

Không dùng riêng số tiền, ngày hoặc tài khoản nguồn để nhận diện giao dịch. Hai lệnh giải ngân độc lập có thể cùng số tiền, cùng tài khoản nguồn và cùng người hưởng nhưng vẫn là hai nghĩa vụ riêng nếu khách hàng đã lập hai chỉ thị hợp lệ.

## 5. Tác động đến tài khoản nguồn và dư nợ khoản vay

Phải phân biệt việc trích tiền từ tài khoản tiền gửi với việc ghi nhận khoản vay đã giải ngân. Tùy cấu trúc sản phẩm, nguồn tiền có thể được hình thành bằng bút toán cho vay hoặc bằng việc trích một tài khoản tiền gửi đã có số dư.

### 5.1. Giải ngân từ khoản vay và chuyển thẳng cho người hưởng

Nếu ngân hàng ghi nhận khoản vay đã giải ngân và chuyển tiền trực tiếp cho nhà cung cấp, một cách hạch toán minh họa khi tạo nghĩa vụ thanh toán là:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Cho vay khách hàng/dư nợ gốc | 300.000.000 |  |
| Phải trả thanh toán/clearing giải ngân |  | 300.000.000 |

Khi tiền được quyết toán qua tài khoản thanh toán của ngân hàng:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán/clearing giải ngân | 300.000.000 |  |
| Tiền gửi thanh toán tại ngân hàng trung ương/Nostro |  | 300.000.000 |

Trong mô hình này, dư nợ có thể đã được ghi nhận khi ngân hàng thực hiện giải ngân theo hợp đồng, trong khi tài khoản người hưởng chưa được xác nhận ghi Có. Phần tiền đang trên tuyến thanh toán phải được theo dõi đến khi có kết quả cuối cùng.

### 5.2. Chuyển tiền từ tài khoản tiền gửi của khách hàng

Nếu nguồn là tài khoản tiền gửi đã có số dư, bút toán khởi tạo lệnh có thể là:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán của khách hàng | 300.000.000 |  |
| Phải trả chuyển tiền/clearing |  | 300.000.000 |

Khi quyết toán:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Phải trả chuyển tiền/clearing | 300.000.000 |  |
| Tiền gửi thanh toán tại ngân hàng trung ương/Nostro |  | 300.000.000 |

Khi người hưởng chưa nhận tiền, ngân hàng phải xác định khoản phải trả/clearing còn tồn tại ở đâu và tiền đã rời tài khoản thanh toán của ngân hàng hay chưa. Không ghi Nợ tài khoản nguồn lần hai khi khách hàng hỏi hoặc gửi lại yêu cầu cùng lệnh.

### 5.3. Không đồng nhất số dư tài khoản với dư nợ

Nếu nguồn là khoản vay, số dư dư nợ tăng theo số tiền được ghi nhận giải ngân; nếu nguồn là tài khoản tiền gửi, số dư tiền gửi giảm theo số tiền đã ghi Nợ. Hai chỉ tiêu này khác nhau.

Một lệnh có thể đồng thời làm dư nợ khoản vay tăng và tạo khoản phải trả thanh toán, nhưng chưa làm tài khoản tiền gửi của người hưởng tăng. Ngân hàng cần theo dõi cả ba: dư nợ, khoản tiền trên tuyến thanh toán và trạng thái ghi Có người hưởng.

## 6. Thời điểm ghi nhận dư nợ và bắt đầu tính lãi

Thời điểm ghi nhận giải ngân, ngày giá trị, ngày bắt đầu tính lãi và thời điểm người hưởng thực nhận có thể không trùng nhau. Phải căn cứ hợp đồng tín dụng, thỏa thuận giải ngân, quy tắc sản phẩm và chính sách kế toán.

Các câu hỏi cần xác định:

- Khi nào ngân hàng coi khoản vay đã được giải ngân: lúc phê duyệt, lúc ghi Nợ khoản vay, lúc gửi lệnh hay lúc thanh toán không thể hủy?
- Lãi bắt đầu tính từ ngày giải ngân, ngày giá trị hay mốc khác theo hợp đồng?
- Nếu lệnh bị trả lại do thông tin người hưởng sai, khoản vay được đảo hay vẫn còn dư nợ để chuyển lại?
- Nếu chậm do ngân hàng hoặc hệ thống thanh toán, khách hàng có phải chịu lãi trong thời gian chưa nhận tiền không?
- Nếu khách hàng nhận tiền chậm do ngân hàng nhận kiểm tra tuân thủ, nghĩa vụ trả nợ và lãi được xử lý thế nào?

Không mặc định tính lãi từ thời điểm ghi Nợ nguồn trong mọi trường hợp. Nếu tiền chưa được giải ngân hợp lệ theo hợp đồng hoặc đã được hoàn trả và đảo giao dịch, cần điều chỉnh ngày hiệu lực và lãi tương ứng theo chính sách. Nếu ngân hàng đã hoàn tất nghĩa vụ giải ngân theo thỏa thuận và khoản tiền đang chờ ghi Có tại ngân hàng nhận, cách tính lãi phải theo điều khoản đã được khách hàng chấp nhận và quy định áp dụng.

## 7. Theo dõi tài khoản trung gian và khoản tiền đang chuyển

Khi nguồn đã bị trích nhưng người hưởng chưa nhận, tiền có thể nằm ở một trong các vị trí:

- Khoản phải trả/clearing chờ gửi đi.
- Tài khoản thanh toán của ngân hàng tại ngân hàng trung ương hoặc ngân hàng đại lý.
- Tài khoản thanh toán của ngân hàng nhận sau khi quyết toán.
- Tài khoản trung gian/chờ xử lý tại ngân hàng nhận.
- Khoản tiền đã được trả lại nhưng chưa được ghép với lệnh gốc.
- Tài khoản treo/suspense do chưa xác định được bản chất hoặc chủ thể hưởng.

Mỗi khoản treo phải có mã giao dịch gốc, đồng tiền, số tiền, ngày giá trị, ngân hàng đối tác, trạng thái, lý do và người phụ trách. Tài khoản suspense là nơi theo dõi tạm thời khi chưa xác định được cách phân loại cuối cùng; không được dùng để che giấu chênh lệch hoặc kéo dài vô thời hạn.

Nếu khoản tiền nằm tại tài khoản trung gian của ngân hàng nhận, ngân hàng chuyển cần tra soát với ngân hàng nhận để xác định đã ghi Có, đang kiểm tra hay bị từ chối. Không thể kết luận người hưởng đã nhận chỉ dựa trên việc tài khoản Nostro của ngân hàng chuyển đã giảm.

## 8. Các kịch bản xử lý chính

| Kịch bản | Dấu hiệu xác nhận | Hướng xử lý |
|---|---|---|
| Chậm xử lý nhưng lệnh hợp lệ | Hệ thống thanh toán/ngân hàng nhận xác nhận đang xử lý. | Theo dõi đến SLA; thông báo trạng thái, không tạo lệnh mới. |
| Sai thông tin người hưởng | Mã lỗi hoặc ngân hàng nhận yêu cầu sửa thông tin. | Xác minh khách hàng, sửa theo quy trình; nếu lệnh đã không thể sửa thì chờ trả lại và lập lệnh mới có tham chiếu. |
| Tài khoản người hưởng đóng/không tồn tại | Ngân hàng nhận từ chối hoặc trả lại tiền. | Ghi nhận tiền hoàn, xác minh tài khoản mới và chỉ chuyển lại theo chỉ thị hợp lệ. |
| Bị giữ để kiểm tra tuân thủ | Có yêu cầu xác minh hoặc trạng thái hold từ ngân hàng nhận. | Phối hợp cung cấp hồ sơ; không tự hủy/đổi người hưởng để né kiểm tra. |
| Đã quyết toán nhưng chưa ghi Có | Có bằng chứng quyết toán, chưa có xác nhận ghi Có người hưởng. | Tra soát ngân hàng nhận; theo dõi khoản tiền đã chuyển và thời hạn phản hồi. |
| Không rõ đã thành công hay thất bại | Timeout, thiếu phản hồi hoặc trạng thái mâu thuẫn. | Giữ nguyên mã lệnh; tra cứu cả hệ thống thanh toán, sổ cái và ngân hàng nhận. |
| Bị trả lại sau khi đã quyết toán | Có giao dịch trả tiền và số tiền về tài khoản thanh toán. | Ghép tiền hoàn với lệnh gốc, xác định dư nợ/nguồn tiền và bút toán điều chỉnh. |
| Ghi Có một phần | Người hưởng nhận một phần hoặc thanh toán được tách theo chỉ thị. | Ghi nhận phần thành công; giữ/đối soát phần còn lại, không coi toàn bộ lệnh đã hoàn tất. |

## 9. Lệnh bị từ chối trước khi quyết toán

Nếu lệnh bị từ chối trước khi tiền rời ngân hàng chuyển, cần xác định bút toán trích nguồn đã tạo ở bước nào.

- Nếu chỉ có khoản giữ chỗ, giải phóng khoản giữ chỗ; không tạo bút toán đảo tiền thật.
- Nếu đã ghi Nợ tài khoản nguồn và Có tài khoản phải trả/clearing nhưng chưa thanh toán, đảo hoặc hoàn bút toán theo mã gốc để trả tiền về nguồn.
- Nếu khoản vay đã được ghi nhận giải ngân nhưng chưa hoàn tất nghĩa vụ thanh toán theo hợp đồng, xem xét đảo ghi nhận giải ngân và điều chỉnh dư nợ/ngày lãi theo chính sách.
- Nếu lệnh chỉ sai thông tin nhưng có thể sửa trước khi gửi lại, lưu lịch sử thay đổi và phê duyệt; không tạo khoản giải ngân mới nếu chỉ thị tài chính chưa thay đổi.

Ví dụ lệnh giải ngân 300 triệu bị từ chối do số tài khoản người hưởng không hợp lệ, tiền chưa rời ngân hàng. Nếu bút toán ban đầu là Nợ dư nợ 300 triệu/Có phải trả thanh toán 300 triệu, ngân hàng có thể đảo bút toán gốc bằng tham chiếu rõ ràng: Nợ phải trả thanh toán 300 triệu/Có dư nợ 300 triệu, nếu theo chính sách khoản vay chưa được coi là giải ngân có hiệu lực. Nếu hợp đồng quy định khoản vay đã giải ngân và tiền phải được giữ để chuyển lại, phải dùng cơ chế tài khoản treo/tiền chờ xử lý phù hợp thay vì tự ý đảo dư nợ.

## 10. Lệnh đã quyết toán nhưng chưa ghi Có người hưởng

Đây là trường hợp cần tra soát chặt chẽ vì tiền có thể đã rời ngân hàng chuyển và được chuyển đến ngân hàng nhận.

Ngân hàng chuyển cần:

- Kiểm tra ngày giá trị, mã giao dịch, số tiền, đồng tiền và ngân hàng nhận.
- Lấy bằng chứng hệ thống thanh toán đã quyết toán.
- Gửi yêu cầu tra soát với ngân hàng nhận, kèm mã tham chiếu và thông tin người hưởng.
- Yêu cầu xác nhận tiền đang ở tài khoản nào, có bị hold, từ chối hay đã ghi Có.
- Theo dõi thời hạn trả lời và escalations theo SLA/thoả thuận đối tác.
- Thông báo khách hàng trạng thái đang tra soát, không hứa thời điểm ghi Có khi chưa có xác nhận.

Nếu ngân hàng nhận xác nhận đã ghi Có, cập nhật trạng thái hoàn tất dù thông báo ban đầu bị chậm. Nếu ngân hàng nhận xác nhận không ghi Có và đã trả tiền, ghép giao dịch hoàn trả với lệnh gốc. Nếu ngân hàng nhận chưa tìm thấy giao dịch, tiếp tục tra soát theo mã thanh toán và tài khoản quyết toán, không tự tạo lệnh mới.

## 11. Tiền trả lại và cách xử lý khoản vay

Khi tiền quay về, phải xác định lý do, số tiền thực nhận, ngày giá trị và trạng thái khoản vay trước khi quyết định đảo dư nợ hay chuyển lại.

Các trường hợp:

1. **Lệnh chưa hoàn tất giải ngân theo hợp đồng:** tiền về và giao dịch gốc được đảo; dư nợ được giảm/khôi phục theo bút toán đảo, lãi và phí được điều chỉnh tương ứng.
2. **Khoản vay đã được coi là giải ngân, tiền được giữ để chuyển lại theo chỉ thị:** khoản tiền hoàn được ghi nhận vào tài khoản chờ xử lý/tiền phải trả theo chính sách; dư nợ không tự giảm cho đến khi có quyết định nghiệp vụ phù hợp.
3. **Khách hàng yêu cầu chuyển sang tài khoản khác:** xác minh yêu cầu thay đổi, chủ tài khoản, mục đích và phê duyệt; chỉ lập lệnh mới sau khi lệnh cũ đã có kết quả cuối.
4. **Tiền trả lại không đủ số tiền ban đầu:** ghi nhận phần đã về, giữ phần thiếu để tra soát, không đảo toàn bộ giao dịch nếu chưa có căn cứ.
5. **Tiền trả về sai đồng tiền hoặc có phí/khấu trừ:** đối chiếu số tiền gốc, phí ngân hàng trung gian, tỷ giá và điều khoản; ghi nhận chênh lệch riêng.

### 11.1. Bút toán hoàn trả minh họa

Giả sử khoản vay đã được ghi nhận 300 triệu đồng và thanh toán qua tài khoản Nostro. Sau đó ngân hàng nhận trả lại đủ 300 triệu đồng. Nếu quyết định nghiệp vụ là đảo khoản giải ngân do nghĩa vụ chưa hoàn tất, bút toán minh họa:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán tại ngân hàng trung ương/Nostro | 300.000.000 |  |
| Cho vay khách hàng/dư nợ gốc |  | 300.000.000 |

Nếu khoản vay vẫn được coi là đã giải ngân và tiền chỉ đang chờ chuyển lại, bút toán có thể ghi nhận tiền về vào tài khoản phải trả/clearing chờ xử lý thay vì ghi Có dư nợ ngay. Cách hạch toán cuối cùng phụ thuộc hợp đồng, thời điểm nghĩa vụ giải ngân hoàn tất và chính sách kế toán.

Không ghi Có dư nợ hai lần: một lần khi tiền hoàn về và một lần nữa khi người hưởng nhận tiền sau khi chuyển lại. Khi chuyển lại, nếu khoản vay vẫn còn dư nợ, chỉ thanh toán từ khoản tiền đang chờ xử lý; không tạo thêm khoản vay mới.

## 12. Thay đổi thông tin người hưởng và gửi lại

Nếu khách hàng yêu cầu thay đổi người hưởng/tài khoản sau khi lệnh đã được gửi, ngân hàng phải xác định lệnh còn có thể sửa/hủy hay đã không thể thu hồi.

- Trước khi gửi lệnh: cập nhật chỉ thị, xác minh lại người hưởng và phê duyệt theo quy trình.
- Đã gửi nhưng chưa được ngân hàng nhận chấp nhận: yêu cầu hủy/sửa theo tuyến thanh toán; chờ xác nhận.
- Đã được chấp nhận nhưng chưa quyết toán: chỉ sửa/hủy nếu quy tắc tuyến cho phép và có xác nhận.
- Đã quyết toán: không tự sửa thông tin của lệnh gốc; thực hiện tra soát/thu hồi hoặc chờ trả lại.
- Đã ghi Có người hưởng: xử lý theo cơ chế thu hồi tiền/hoàn trả và thỏa thuận; không coi là có thể đổi người hưởng bằng cách sửa lệnh cũ.

Khi lệnh cũ bị trả lại đầy đủ và có kết quả cuối, ngân hàng có thể lập lệnh mới theo chỉ thị đã xác minh. Lệnh mới cần liên kết với lệnh cũ để theo dõi chuỗi xử lý, nhưng có mã giao dịch thanh toán mới vì đó là một lần thanh toán mới.

## 13. Phân biệt retry cùng lệnh với hai lệnh giải ngân hợp lệ

Đây là kiểm soát quan trọng khi nguồn tiền đã bị trích nhưng người hưởng chưa nhận. Nếu nhầm retry thành lệnh mới, khách hàng có thể bị ghi Nợ hai lần hoặc khoản vay tăng dư nợ hai lần. Nếu nhầm hai lệnh độc lập thành retry, ngân hàng có thể bỏ sót một nghĩa vụ thanh toán hợp lệ.

### 13.1. Retry cùng lệnh

Retry là gửi lại cùng chỉ thị do không nhận được phản hồi hoặc trạng thái chưa rõ. Lệnh retry phải có cùng khóa nhận diện/mã yêu cầu gốc và cùng nội dung tài chính. Ngân hàng tra cứu trạng thái của lệnh gốc và trả lại cùng mã/trạng thái.

Không được:

- Trích nguồn lần hai.
- Ghi tăng dư nợ lần hai.
- Tạo thêm reservation hạn mức cho cùng một lệnh.
- Thu phí giải ngân/chuyển tiền lần hai nếu không có căn cứ.
- Gửi một lệnh thanh toán mới bằng mã khác khi lệnh cũ chưa có kết quả cuối.

Nếu cùng mã yêu cầu nhưng số tiền, đồng tiền, người hưởng hoặc mục đích thay đổi, đây là xung đột nội dung. Phải xử lý như yêu cầu điều chỉnh/tạo lệnh mới theo thẩm quyền, không ghi đè giao dịch đã chốt.

### 13.2. Hai lệnh giải ngân độc lập

Hai lệnh là độc lập khi khách hàng chủ động lập và xác nhận riêng, có mã yêu cầu riêng, mục đích/người hưởng/số tiền được phê duyệt riêng và đáp ứng hạn mức. Hai lệnh có thể cùng trích từ một facility hoặc cùng một tài khoản nguồn.

Ví dụ facility còn hạn mức khả dụng 500 triệu đồng. Khách hàng có hai hóa đơn riêng và gửi:

- D-001: giải ngân 200 triệu đồng cho nhà cung cấp X.
- D-002: giải ngân 250 triệu đồng cho nhà cung cấp Y.

Nếu cả hai được phê duyệt, ngân hàng có thể trích nguồn tổng 450 triệu đồng; dư nợ tăng theo tổng số đã giải ngân hợp lệ và hạn mức còn lại là 50 triệu đồng, trước các khoản sử dụng/giữ chỗ khác.

Nếu D-001 bị gửi lại ba lần cùng mã sau timeout, tổng trích nguồn vẫn chỉ là 200 triệu đồng cho D-001. D-002 vẫn là lệnh độc lập và có thể trích thêm 250 triệu đồng nếu đủ điều kiện.

| Tiêu chí | Retry cùng lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Mã yêu cầu | Cùng mã/khóa nhận diện gốc. | Hai mã khác nhau. |
| Chỉ thị khách hàng | Một lần xác nhận được gửi lại. | Hai chỉ thị được xác nhận riêng. |
| Người hưởng/số tiền | Nội dung phải trùng với lệnh gốc. | Có thể khác; mỗi lệnh có thông tin riêng. |
| Trích nguồn | Một lần. | Mỗi lệnh trích riêng theo số tiền đã duyệt. |
| Dư nợ | Tăng một lần theo số tiền thực giải ngân. | Tăng theo tổng số tiền của hai lệnh thực hiện thành công. |
| Mã thanh toán | Một giao dịch gốc. | Hai giao dịch riêng. |
| Hạn mức | Tính một lần cho lệnh gốc. | Cộng dồn cả hai lệnh. |

### 13.3. Hai lệnh cùng ghi Nợ một tài khoản tiền gửi

Nếu khách hàng có tài khoản thanh toán nguồn và lập hai lệnh chuyển tiền độc lập, cả hai có thể cùng ghi Nợ tài khoản đó nếu số dư khả dụng và điều kiện thanh toán đáp ứng. Ví dụ tài khoản có số dư khả dụng 500 triệu đồng, lệnh P-001 chuyển 200 triệu và P-002 chuyển 250 triệu. Khi cả hai thành công, tài khoản bị ghi Nợ tổng 450 triệu đồng, còn 50 triệu đồng.

Nếu P-001 timeout và khách hàng gửi lại cùng mã, ngân hàng chỉ xử lý P-001 một lần; không ghi Nợ thêm 200 triệu đồng. P-002 vẫn được xử lý riêng. Không được gộp hai lệnh hợp lệ thành một vì cùng tài khoản nguồn, cũng không được coi retry của P-001 là lệnh thứ ba.

## 14. Tác động đến hạn mức và reservation khi lệnh đang chuyển

Khi yêu cầu giải ngân được duyệt, ngân hàng có thể giữ chỗ hạn mức trước khi gửi tiền. Khi nguồn đã bị trích hoặc khoản vay đã ghi nhận giải ngân, reservation phải được chuyển đổi theo quy tắc; không được giữ cả reservation và dư nợ của cùng khoản như hai lần sử dụng.

| Trạng thái | Hạn mức | Dư nợ |
|---|---|---|
| Đã duyệt, chưa giữ chỗ | Chưa giảm hoặc giảm theo quy tắc sản phẩm. | Chưa tăng. |
| Đã giữ chỗ, chưa trích nguồn | Phần khả dụng giảm theo reservation. | Chưa tăng. |
| Đã trích nguồn/đã ghi nhận giải ngân, đang chuyển | Reservation chuyển thành phần đã sử dụng; nếu còn giữ tạm thì phải loại trừ khỏi tính trùng. | Tăng theo số tiền được ghi nhận giải ngân theo hợp đồng/chính sách. |
| Đã ghi Có người hưởng | Phần sử dụng được xác nhận hoàn tất. | Không tăng thêm lần nữa. |
| Bị trả lại và đảo giải ngân | Giải phóng phần sử dụng/khôi phục hạn mức theo chính sách. | Giảm theo bút toán đảo hợp lệ. |
| Tiền trả về nhưng khoản vay vẫn được coi là đã giải ngân | Theo dõi khoản tiền chờ chuyển lại; không tự khôi phục hạn mức. | Giữ dư nợ theo quyết định nghiệp vụ/hợp đồng. |
| Chưa rõ kết quả | Giữ phần hạn mức liên quan cho đến khi xác định. | Không ghi tăng thêm khi retry; giữ số đã ghi nhận cho đến khi có kết quả. |

Nếu ngân hàng có chính sách ghi nhận dư nợ tại thời điểm trích nguồn, khoản thanh toán đang chuyển không được coi là một lần giải ngân thứ hai khi người hưởng ghi Có. Nếu chính sách chỉ ghi nhận dư nợ khi thanh toán cuối cùng, reservation phải được duy trì cho đến mốc đó.

## 15. Phí, lãi và ngày giá trị

Phải tách số tiền gốc giải ngân khỏi phí chuyển tiền, phí ngân hàng trung gian, thuế và lãi. Nếu phí được khấu trừ vào tiền chuyển, người hưởng có thể nhận số tiền ròng thấp hơn số tiền gốc; chứng từ phải thể hiện rõ.

Ví dụ khoản vay giải ngân 300 triệu đồng, phí chuyển tiền 50.000 đồng do khách hàng chịu:

- Gốc giải ngân theo hợp đồng: 300.000.000 đồng.
- Phí chuyển tiền: 50.000 đồng.
- Số tiền chuyển đến người hưởng có thể là 300.000.000 đồng nếu phí thu riêng, hoặc 299.950.000 đồng nếu phí được trừ vào số chuyển và hợp đồng/chỉ thị cho phép.
- Không giảm dư nợ gốc xuống 299.950.000 đồng chỉ vì phí bị trừ khỏi số tiền người hưởng nhận nếu khoản vay được giải ngân đủ 300 triệu đồng.

Ngày hạch toán, ngày giá trị của ngân hàng chuyển, ngày quyết toán liên ngân hàng và ngày ghi Có tại ngân hàng nhận có thể khác nhau. Khi tính lãi, phí chậm trả hoặc xác định ngày hoàn thành giải ngân, phải dùng mốc được quy định trong hợp đồng và chính sách, không thay thế bằng timestamp kỹ thuật.

Nếu lệnh bị trả lại và có phí ngân hàng trung gian đã phát sinh, cần xác định bên chịu phí theo hợp đồng/biểu phí và thông báo minh bạch. Không tự động thu lại phí chuyển tiền cho lệnh gửi lại nếu retry chỉ là thao tác lặp của cùng chỉ thị.

## 16. Thay đổi, hủy và thu hồi lệnh

Khả năng hủy lệnh phụ thuộc trạng thái và quy tắc tuyến thanh toán:

| Trạng thái lệnh | Có thể hủy/sửa không? | Kiểm soát |
|---|---|---|
| Nháp/chưa gửi | Thường có thể theo phân quyền. | Lưu lịch sử thay đổi, xác nhận lại nội dung và phê duyệt. |
| Đã gửi, chưa được chấp nhận | Có thể gửi yêu cầu hủy, chờ xác nhận. | Không coi là hủy chỉ vì đã gửi yêu cầu hủy. |
| Đã chấp nhận/chưa quyết toán | Tùy tuyến; phải nhận xác nhận hủy. | Giữ reservation/tiền chờ đến khi có kết quả. |
| Đã quyết toán | Thường không sửa trực tiếp lệnh gốc; có thể gửi yêu cầu thu hồi. | Theo dõi phản hồi ngân hàng nhận và khả năng thu hồi. |
| Đã ghi Có người hưởng | Không thể đơn phương đảo ghi Có chỉ bằng sửa lệnh gốc. | Xử lý hoàn trả/thu hồi theo quy định và sự phối hợp của các bên. |
| Đã trả lại | Có thể lập lệnh mới sau khi ghép đủ khoản tiền hoàn và xác minh chỉ thị. | Lệnh mới có mã mới, liên kết với lệnh gốc. |

Không dùng thao tác hủy trên màn hình nội bộ làm bằng chứng tiền đã dừng ở ngân hàng nhận. Phải có xác nhận từ tuyến thanh toán hoặc ngân hàng nhận theo quy trình.

## 17. Giao dịch một phần thành công hoặc trả lại một phần

Một lệnh có thể được xử lý theo nhiều phần nếu tuyến thanh toán, hợp đồng hoặc chỉ thị cho phép. Cần tách số tiền thành công, số tiền đang chờ và số tiền bị trả lại.

Ví dụ lệnh 300 triệu đồng:

| Thành phần | Số tiền | Trạng thái |
|---|---:|---|
| Đã ghi Có người hưởng | 180.000.000 | Thành công |
| Đang tra soát | 70.000.000 | Chưa rõ kết quả |
| Bị trả lại | 50.000.000 | Đã nhận tiền hoàn |
| Tổng | 300.000.000 |  |

Không đánh dấu toàn bộ lệnh thành công hoặc thất bại. Dư nợ và bút toán phải phản ánh phần thực sự được coi là giải ngân theo hợp đồng; phần tiền hoàn và phần chưa rõ cần theo dõi riêng. Nếu khoản vay không cho phép giải ngân từng phần, phải xử lý theo điều khoản và phê duyệt, không tự chia lệnh.

## 18. Đối soát cuối ngày và quản lý khoản treo

Đối soát cần nối lệnh giải ngân, sổ phụ nguồn, sổ cái, hệ thống thanh toán, ngân hàng nhận và xác nhận người hưởng.

| Nhóm dữ liệu | Nội dung cần đối chiếu |
|---|---|
| Hợp đồng/đợt giải ngân | Mã khoản vay, mã đợt, số tiền, mục đích, người hưởng và điều kiện. |
| Tài khoản nguồn | Số tiền ghi Nợ, ngày hạch toán, ngày giá trị và số dư trước/sau. |
| Sổ cái | Dư nợ, tài khoản phải trả/clearing, tài khoản thanh toán và bút toán đảo/hoàn. |
| Lệnh thanh toán | Mã gốc, mã end-to-end, ngân hàng nhận, thời điểm gửi và phản hồi. |
| Quyết toán | Số tiền, đồng tiền, tài khoản Nostro/settlement và ngày giá trị. |
| Người hưởng | Xác nhận ghi Có, từ chối, hold hoặc yêu cầu bổ sung. |
| Hoàn trả | Mã giao dịch trả lại, số tiền, phí, lý do và ngày nhận tiền. |
| Hạn mức | Reservation, số đã sử dụng, dư nợ và phần khả dụng. |
| Tra soát | Mã vụ việc, tuổi tồn, đối tác, người phụ trách và hạn xử lý. |

Các sai lệch thường gặp:

- Tài khoản nguồn đã ghi Nợ nhưng không tìm thấy mã lệnh thanh toán.
- Lệnh đã quyết toán nhưng ngân hàng nhận chưa xác nhận ghi Có.
- Người hưởng báo chưa nhận nhưng ngân hàng nhận xác nhận đã ghi Có.
- Tiền hoàn đã về Nostro nhưng chưa ghép với lệnh gốc.
- Bút toán clearing còn treo dù giao dịch đã hoàn tất.
- Dư nợ đã tăng nhưng lệnh thanh toán bị từ chối và chưa đảo theo chính sách.
- Reservation còn tồn tại sau khi đã chuyển thành dư nợ.
- Một lệnh retry tạo hai lần ghi Nợ hoặc hai mã thanh toán.
- Hai lệnh độc lập cùng tài khoản nguồn bị gộp thành một.
- Lệnh thành công một phần bị đánh dấu hoàn tất toàn bộ.
- Phí hoặc chênh lệch đồng tiền không khớp số tiền hoàn.

Mỗi khoản treo cần có tuổi tồn theo giờ/ngày, số tiền, đồng tiền, mã lệnh gốc, vị trí tiền gần nhất được xác nhận, đối tác đang xử lý, nguyên nhân và người chịu trách nhiệm. Khoản treo vượt SLA phải được escalated; không để trạng thái chờ vô thời hạn.

## 19. Thông báo khách hàng và quản lý khiếu nại

Thông báo cần trung thực theo trạng thái đã xác minh:

- Đã trích nguồn nhưng lệnh đang xử lý.
- Ngân hàng đã gửi/đã được hệ thống thanh toán tiếp nhận.
- Đã quyết toán nhưng đang chờ xác nhận ghi Có.
- Đang tra soát với ngân hàng nhận.
- Lệnh bị từ chối và tiền đang được hoàn về.
- Tiền đã được ghi Có người hưởng.

Không dùng câu “chuyển khoản thành công” khi chỉ có xác nhận gửi lệnh hoặc trích nguồn. Không hứa một thời điểm nhận tiền cụ thể nếu ngân hàng chưa có cam kết từ tuyến thanh toán/ngân hàng nhận.

Nếu khách hàng khiếu nại, ngân hàng cần cung cấp mã tham chiếu, số tiền, ngày giờ, ngân hàng nhận và trạng thái tra soát trong phạm vi được phép. Nếu lỗi do ngân hàng, xử lý phí/lãi/thiệt hại theo quy định, hợp đồng và quy trình khiếu nại; không tự động quy trách nhiệm cho khách hàng.

## 20. Yêu cầu khi tải giao dịch cao

Trong giờ cao điểm giải ngân, nhiều lệnh có thể được gửi đồng thời từ cùng một facility hoặc tài khoản nguồn. Ngân hàng phải duy trì độ trễ phù hợp nhưng ưu tiên tính đúng của số dư, dư nợ, hạn mức và trạng thái người hưởng.

**Độ trễ:** đo riêng thời gian tiếp nhận lệnh, trích nguồn, gửi thanh toán, nhận phản hồi, xác nhận quyết toán và xác nhận ghi Có. Có thể đặt mục tiêu tham khảo p95 trong 2 giây và p99 trong 5 giây cho xử lý nội bộ/ghi nhận trạng thái ở tải thiết kế; thời gian xử lý liên ngân hàng và tra soát bên ngoài theo SLA của tuyến thanh toán. Mục tiêu chính thức cần được ngân hàng thống nhất theo sản phẩm và kênh.

**Tính đúng số dư:** mỗi lệnh độc lập chỉ ghi Nợ nguồn một lần. Retry cùng mã lệnh phải trả trạng thái cũ và không ghi Nợ lần hai. Hai lệnh riêng đã được khách hàng xác nhận có thể cùng ghi Nợ một tài khoản nếu số dư khả dụng và điều kiện cho phép; tổng số tiền bị giữ/ghi Nợ phải được cộng dồn.

**Tính đúng dư nợ:** khoản vay chỉ tăng dư nợ theo số tiền giải ngân được ghi nhận hợp lệ. Khi tiền đến người hưởng, không ghi tăng dư nợ thêm lần nữa. Khi lệnh thất bại/trả lại, chỉ đảo dư nợ theo điều kiện hợp đồng và bút toán được phê duyệt.

**Tính đúng hạn mức:** reservation của một lệnh chuyển thành mức sử dụng/dư nợ tương ứng; không giữ cả hai như hai khoản độc lập. Lệnh chưa rõ kết quả tiếp tục chiếm phần hạn mức liên quan cho đến khi đối soát; không cấp lại phần đó cho yêu cầu mới.

**Retry và lệnh độc lập:** cùng mã yêu cầu và cùng nội dung là retry; hai mã yêu cầu riêng, hai chỉ thị được xác nhận riêng là hai giao dịch độc lập. Không dùng riêng tài khoản nguồn, số tiền hoặc người hưởng để kết luận trùng.

**Đối soát sau cao điểm:** tổng hợp lệnh đã trích nguồn nhưng chưa ghi Có, lệnh chưa rõ kết quả, tiền hoàn chưa ghép, clearing/suspense quá hạn, reservation chưa chuyển đổi và giao dịch có dấu hiệu ghi Nợ trùng. Mỗi ngoại lệ phải có mã lệnh, số tiền, đồng tiền, tuổi tồn, người phụ trách và thời hạn xử lý.

## 21. Ví dụ tổng hợp: khoản vay giải ngân cho nhà cung cấp nhưng người hưởng chưa nhận

Doanh nghiệp A được duyệt khoản vay đầu tư thiết bị. Đợt giải ngân D-001 là 300.000.000 đồng, thanh toán trực tiếp cho nhà cung cấp X theo hóa đơn và hợp đồng mua máy. Điều kiện giải ngân đã được xác nhận đạt. Ngân hàng ghi nhận khoản vay và trích nguồn, sau đó gửi lệnh thanh toán nhưng nhà cung cấp chưa xác nhận nhận tiền.

### 21.1. Trạng thái ban đầu

- Mã khoản vay: LN-100.
- Mã đợt giải ngân: D-001.
- Mã lệnh thanh toán: PAY-001.
- Số tiền: 300.000.000 đồng.
- Người hưởng: nhà cung cấp X.
- Nguồn: khoản vay LN-100.
- Trạng thái: đã trích nguồn, đã gửi lệnh, chưa có xác nhận ghi Có.

Ngân hàng kiểm tra bút toán ghi nhận khoản vay và tài khoản phải trả/clearing; kiểm tra mã PAY-001 trong hệ thống thanh toán; đối chiếu ngày giá trị và tài khoản Nostro. Ngân hàng không tạo D-002 chỉ vì người hưởng báo chưa nhận.

### 21.2. Tra soát và kết quả

Ngân hàng nhận xác nhận đã tiếp nhận PAY-001 nhưng đang kiểm tra tài khoản người hưởng. Ngân hàng chuyển mở tra soát, gửi lại thông tin người hưởng và chứng từ cần thiết. Trong thời gian này, khoản tiền tiếp tục được theo dõi theo trạng thái đang chuyển; dư nợ và hạn mức được xử lý theo thời điểm ghi nhận giải ngân trong hợp đồng/chính sách.

Sau đó có hai kết quả có thể xảy ra:

**Trường hợp A – ghi Có thành công:** ngân hàng nhận xác nhận tài khoản X đã ghi Có đủ 300 triệu đồng. PAY-001 chuyển hoàn tất. Ngân hàng đóng khoản treo/clearing tương ứng; dư nợ LN-100 vẫn là 300 triệu đồng, không tăng thêm.

**Trường hợp B – trả lại đủ tiền:** ngân hàng nhận từ chối do tài khoản X đóng và trả lại 300 triệu đồng. Ngân hàng ghép khoản hoàn với PAY-001, xác định khoản vay đã hoàn tất giải ngân hay chưa theo hợp đồng. Nếu phải đảo giải ngân, ghi bút toán đảo có tham chiếu, giảm dư nợ 300 triệu và khôi phục hạn mức theo chính sách. Nếu khoản vay vẫn được coi là đã giải ngân và tiền đang chờ chuyển lại, giữ dư nợ và theo dõi khoản tiền hoàn trong tài khoản chờ xử lý cho đến khi có chỉ thị hợp lệ.

### 21.3. Retry và yêu cầu mới

Nếu kênh doanh nghiệp gửi lại PAY-001 cùng mã và nội dung sau timeout, ngân hàng tra cứu PAY-001 và trả trạng thái gốc; không trích nguồn hoặc ghi tăng dư nợ lần hai.

Nếu doanh nghiệp có hóa đơn thứ hai và chủ động lập D-002/PAY-002 với số tiền 120 triệu đồng cho nhà cung cấp Y, đây là yêu cầu độc lập. Ngân hàng kiểm tra hạn mức còn lại, điều kiện và chứng từ riêng; nếu hợp lệ, D-002 có thể được giải ngân độc lập dù cùng khoản vay LN-100. Tổng dư nợ có thể tăng thêm 120 triệu đồng khi khoản giải ngân này được ghi nhận hợp lệ.

## 22. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| LAD-008-01 | Khoản vay được duyệt nhưng chưa có lệnh giải ngân. | Không ghi tăng dư nợ hoặc ghi Nợ tài khoản nguồn. |
| LAD-008-02 | Lệnh giải ngân được duyệt và đã giữ chỗ nhưng chưa trích nguồn. | Hạn mức khả dụng giảm theo reservation; dư nợ chưa tăng nếu chưa đạt mốc ghi nhận giải ngân. |
| LAD-008-03 | Lệnh 300 triệu đã trích nguồn và gửi thanh toán, chưa có xác nhận người hưởng. | Theo dõi trạng thái đang chuyển/tra soát; không đánh dấu hoàn tất chỉ vì nguồn đã bị trích. |
| LAD-008-04 | Hệ thống thanh toán mới xác nhận tiếp nhận lệnh. | Chỉ cập nhật đã tiếp nhận; chưa kết luận người hưởng đã nhận tiền. |
| LAD-008-05 | Có xác nhận quyết toán liên ngân hàng nhưng chưa xác nhận ghi Có. | Theo dõi đã quyết toán/chờ ghi Có; mở tra soát ngân hàng nhận khi quá SLA. |
| LAD-008-06 | Ngân hàng nhận xác nhận ghi Có đủ tiền. | Đóng trạng thái thanh toán; không ghi tăng dư nợ lần hai. |
| LAD-008-07 | Lệnh bị từ chối trước khi tiền rời ngân hàng. | Giải phóng reservation/đảo bút toán theo trạng thái thực tế và chính sách; không tạo giao dịch hoàn tiền giả. |
| LAD-008-08 | Lệnh đã quyết toán nhưng ngân hàng nhận trả lại tiền. | Ghép tiền hoàn với lệnh gốc, xác định số tiền thực về và xử lý dư nợ theo hợp đồng/chính sách. |
| LAD-008-09 | Lệnh đã trích nguồn nhưng timeout, chưa rõ thành công hay thất bại. | Tra cứu mã gốc; không tạo lệnh mới hoặc trích nguồn lần hai. |
| LAD-008-10 | Cùng mã lệnh được gửi lại nhiều lần với nội dung giống nhau. | Trả cùng mã/trạng thái; chỉ một lần ghi Nợ nguồn và một lần ghi nhận dư nợ. |
| LAD-008-11 | Cùng mã lệnh nhưng thay đổi số tiền/người hưởng. | Phát hiện xung đột nội dung; không ghi đè giao dịch gốc; xử lý điều chỉnh/tạo mới theo thẩm quyền. |
| LAD-008-12 | Hai lệnh D-001 và D-002 có mã riêng, cùng trích từ một facility. | Xử lý độc lập nếu cả hai được xác nhận/phê duyệt; cộng dồn hạn mức và dư nợ đúng. |
| LAD-008-13 | Hai lệnh P-001 và P-002 cùng ghi Nợ một tài khoản tiền gửi. | Nếu hai chỉ thị hợp lệ và đủ số dư, ghi Nợ riêng từng lệnh; retry một lệnh không tạo lần ghi Nợ thứ hai. |
| LAD-008-14 | Lệnh bị trả lại đủ tiền và khoản vay chưa được coi là giải ngân hoàn tất. | Đảo bút toán gốc có tham chiếu; giảm dư nợ/khôi phục hạn mức theo chính sách. |
| LAD-008-15 | Tiền trả lại nhưng khoản vay vẫn được coi là đã giải ngân, chờ chuyển lại. | Theo dõi tiền hoàn ở tài khoản chờ xử lý; không tự giảm dư nợ hoặc cấp lại hạn mức. |
| LAD-008-16 | Chỉ một phần lệnh 300 triệu được ghi Có người hưởng. | Tách phần thành công, phần đang chờ và phần trả lại; không đánh dấu toàn lệnh hoàn tất. |
| LAD-008-17 | Lệnh bị từ chối do tài khoản người hưởng đóng/sai. | Ghi nhận mã lý do, tra soát/hoàn tiền; chỉ chuyển lại sau khi có kết quả cuối và chỉ thị hợp lệ. |
| LAD-008-18 | Lệnh đang bị ngân hàng nhận giữ để kiểm tra tuân thủ. | Theo dõi hold và cung cấp hồ sơ hợp lệ; không né kiểm tra bằng cách đổi người hưởng/lập lệnh mới. |
| LAD-008-19 | Reservation được chuyển thành dư nợ khi giải ngân. | Reservation được giải phóng/chuyển đổi đúng một lần; không trừ hạn mức đồng thời hai lần. |
| LAD-008-20 | Tiền đã quyết toán nhưng chưa có phản hồi ghi Có. | Tra soát theo mã tham chiếu và tài khoản quyết toán; không coi timeout là thất bại. |
| LAD-008-21 | Khoản hoàn về không đủ số tiền gốc hoặc có phí trung gian. | Ghi nhận phần đã về, theo dõi phần thiếu và hạch toán phí/chênh lệch riêng. |
| LAD-008-22 | Phí chuyển tiền được thu riêng hoặc khấu trừ vào số chuyển. | Thể hiện đúng số gốc, phí, thuế và số ròng người hưởng nhận; không tự giảm dư nợ gốc. |
| LAD-008-23 | Xác định ngày bắt đầu tính lãi khi lệnh chưa đến người hưởng. | Áp dụng đúng hợp đồng, ngày giá trị và mốc hoàn tất giải ngân; không mặc định theo thời điểm kỹ thuật. |
| LAD-008-24 | Đối soát cuối ngày có khoản clearing/suspense chưa khớp. | Có mã lệnh, số tiền, đồng tiền, tuổi tồn, vị trí tiền, người phụ trách và hạn xử lý. |
| LAD-008-25 | Nhiều lệnh giải ngân đồng thời ở tải thiết kế. | Đạt SLA p95/p99 đã thống nhất; số dư nguồn, dư nợ, reservation và trạng thái người hưởng không bị ghi nhận trùng. |

Khi nghiệm thu, phải kiểm tra đầy đủ các mốc từ phê duyệt đến ghi Có người hưởng, cả trường hợp bị từ chối, trả lại, hold, timeout, thành công một phần và hoàn tiền. Cần đối chiếu bút toán nguồn, tài khoản clearing/Nostro, xác nhận ngân hàng nhận, dư nợ và hạn mức; chỉ kiểm tra trạng thái hiển thị trên kênh khách hàng là chưa đủ.

## 23. Thuật ngữ nghiệp vụ

- **Trích nguồn:** ghi Nợ tài khoản nguồn hoặc ghi nhận số tiền được sử dụng để thực hiện giải ngân.
- **Giải ngân:** thực hiện cấp tiền theo khoản vay và điều kiện hợp đồng; mốc ghi nhận phụ thuộc sản phẩm/chính sách.
- **Ngân hàng chuyển:** ngân hàng khởi tạo và gửi lệnh thanh toán.
- **Ngân hàng nhận:** ngân hàng nhận lệnh và thực hiện ghi Có người hưởng.
- **Quyết toán (settlement):** hoàn tất nghĩa vụ thanh toán giữa các bên tham gia theo tuyến.
- **Ghi Có người hưởng:** ghi nhận tiền vào tài khoản người thụ hưởng.
- **Clearing:** tài khoản/quá trình trung gian dùng để theo dõi khoản phải trả hoặc khoản chờ quyết toán.
- **Suspense:** tài khoản treo theo dõi khoản tiền chưa xác định được bản chất/đối tượng cuối cùng; phải được tra soát và xử lý.
- **Nostro:** tài khoản ngân hàng duy trì tại ngân hàng khác/ngân hàng đại lý để thanh toán.
- **Reservation:** phần hạn mức tạm giữ cho yêu cầu giải ngân đang xử lý.
- **Retry:** gửi lại cùng một chỉ thị với cùng khóa nhận diện; không tạo thêm lần trích nguồn/giải ngân.
- **Return:** giao dịch bị ngân hàng nhận/tuyến thanh toán trả lại và tiền quay về ngân hàng chuyển.
- **Recall:** yêu cầu thu hồi lệnh/tiền sau khi đã gửi, phụ thuộc khả năng và phản hồi của bên nhận.
- **Giao dịch chưa rõ kết quả:** lệnh đã được gửi/tiếp nhận nhưng chưa đủ bằng chứng xác định thành công hay thất bại.

Thời điểm ghi nhận dư nợ, tính lãi, giải phóng hạn mức, phân bổ phí và đảo bút toán phải theo hợp đồng, quy tắc tuyến thanh toán, chính sách kế toán và quy định đang có hiệu lực. Nguyên tắc xuyên suốt là trích nguồn không đồng nghĩa người hưởng đã nhận tiền; phải theo dõi khoản đang chuyển đến kết quả cuối, không trích nguồn hai lần cho retry và không gộp hai lệnh độc lập chỉ vì cùng tài khoản nguồn.
