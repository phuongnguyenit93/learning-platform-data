# Lệnh chuyển tiền định kỳ và các kỳ thực hiện

Lệnh chuyển tiền định kỳ là chỉ thị được khách hàng lập và phê duyệt trước để ngân hàng tạo các lần chuyển tiền theo lịch đã thỏa thuận. Mỗi kỳ đến hạn tạo ra một **lần thực hiện** có ngày dự kiến, số tiền, người hưởng, tài khoản nguồn, điều kiện kiểm tra và trạng thái riêng. Việc chỉ thị còn hiệu lực không có nghĩa mọi kỳ đều chắc chắn được thanh toán: từng lần thực hiện vẫn phải đáp ứng quyền giao dịch, số dư khả dụng, hạn mức, điều kiện người hưởng, lịch thanh toán và các kiểm soát đang có hiệu lực.

Lệnh chuyển theo lô là tập hợp nhiều lệnh được gửi hoặc xử lý cùng đợt, thường từ một tệp hoặc một danh sách giao dịch. Một lô có thể chứa nhiều người hưởng, số tiền, ngày thực hiện và mục đích khác nhau. Trạng thái của lô không thay thế trạng thái của từng giao dịch thành phần; lô có thể được tiếp nhận trong khi một số dòng bị từ chối, một số dòng chờ phê duyệt và một số dòng được thanh toán.

Trong nghiệp vụ này cần phân biệt:

- **Chỉ thị định kỳ:** thỏa thuận dài hạn quy định tài khoản nguồn, người hưởng, số tiền/cách tính, tần suất, ngày bắt đầu/kết thúc và cách xử lý ngoại lệ.
- **Kỳ thực hiện:** một lần đến hạn theo lịch của chỉ thị.
- **Lệnh thanh toán của kỳ:** yêu cầu cụ thể được tạo cho kỳ đó và có mã giao dịch riêng.
- **Lô thanh toán:** nhóm các lệnh được xử lý cùng đợt; mỗi dòng vẫn có định danh và kết quả riêng.

Một kỳ tháng 5 và một kỳ tháng 6 có cùng số tiền, cùng người hưởng nhưng là hai nghĩa vụ thanh toán hợp lệ khác nhau. Ngược lại, gửi lại cùng lệnh kỳ tháng 5 do timeout là lần gửi lại của một giao dịch, không phải kỳ mới. Phải giữ định danh kỳ để chống ghi nợ trùng mà không vô tình loại bỏ các lần thanh toán hợp lệ.

## 1. Phân biệt chỉ thị định kỳ, kỳ thực hiện và lệnh theo lô

| Khái niệm | Nội dung nghiệp vụ | Đơn vị theo dõi |
|---|---|---|
| Chỉ thị định kỳ | Điều kiện khách hàng ủy quyền cho ngân hàng thực hiện lặp theo lịch | Mã chỉ thị |
| Lịch thanh toán | Quy tắc xác định các ngày đến hạn | Phiên bản lịch |
| Kỳ thực hiện | Một lần đến hạn được sinh từ lịch | Mã kỳ/sequence |
| Lệnh chuyển của kỳ | Lệnh cụ thể sau khi kiểm tra điều kiện kỳ đó | Mã giao dịch |
| Lô thanh toán | Nhóm nhiều lệnh được tiếp nhận/xử lý cùng đợt | Mã lô và mã từng dòng |
| Kết quả quyết toán | Kết quả cuối cùng của một lệnh qua tuyến thanh toán | Mã tham chiếu thanh toán |

### Lệnh định kỳ

Ví dụ, khách hàng ủy quyền chuyển 8.000.000 VND vào ngày 5 hằng tháng từ tài khoản thanh toán của mình sang tài khoản người thân, bắt đầu từ tháng 1 và kết thúc vào tháng 12. Chỉ thị có 12 kỳ dự kiến. Mỗi kỳ cần kiểm tra trạng thái chỉ thị, ngày thực hiện, số dư, hạn mức, người hưởng và các điều kiện tại thời điểm đến hạn.

Nếu kỳ tháng 3 thất bại do không đủ số dư, ngân hàng phải xử lý theo chính sách đã công bố: bỏ qua kỳ, thử lại trong khoảng thời gian cho phép hoặc chờ khách hàng bổ sung tiền và yêu cầu thực hiện lại. Không tự hiểu rằng kỳ tháng 3 được cộng vào kỳ tháng 4 để chuyển gấp đôi, trừ khi chỉ thị quy định rõ cách bù kỳ bị lỡ.

### Lệnh theo lô

Ví dụ, doanh nghiệp gửi một lô trả lương gồm 300 dòng vào cuối tháng. Lô có tổng số tiền kiểm soát, số dòng và ngày thực hiện; từng dòng có người hưởng, tài khoản nhận, số tiền và mã tham chiếu. Một dòng sai tài khoản không nhất thiết làm toàn bộ lô thất bại nếu chính sách cho phép xử lý từng dòng độc lập. Ngược lại, nếu lỗi cấu trúc tệp hoặc tổng kiểm soát không khớp, ngân hàng có thể từ chối toàn bộ lô trước khi tạo lệnh thành phần.

Không dùng mã lô thay cho mã giao dịch của từng dòng. Tra soát một khoản trả lương phải xác định được dòng nào, tài khoản nào, số tiền nào và trạng thái nào trong lô.

## 2. Hồ sơ chỉ thị định kỳ

Chỉ thị phải đủ chi tiết để ngân hàng xác định chính xác từng kỳ và phạm vi ủy quyền. Các trường cần quản lý gồm:

| Nhóm | Thông tin | Ý nghĩa kiểm soát |
|---|---|---|
| Định danh | Mã chỉ thị, khách hàng, tài khoản nguồn | Ghép đúng quyền và tài khoản bị trích tiền |
| Người hưởng | Tên, loại định danh, tài khoản/IBAN, ngân hàng hưởng | Xác định đúng đích nhận |
| Số tiền | Số tiền cố định hoặc công thức tính theo hợp đồng | Xác định nghĩa vụ từng kỳ |
| Đồng tiền | Đồng tiền nguồn, đồng tiền chuyển và đồng tiền nhận | Kiểm tra quy đổi, phí và tuyến |
| Tần suất | Hằng ngày, tuần, tháng, quý hoặc quy tắc khác | Sinh kỳ đến hạn |
| Ngày đến hạn | Ngày trong tuần/tháng hoặc ngày cụ thể | Xác định ngày dự kiến của mỗi kỳ |
| Ngày bắt đầu/kết thúc | Phạm vi hiệu lực của chỉ thị | Không sinh kỳ ngoài thời hạn |
| Quy tắc ngày nghỉ | Chuyển ngày trước/sau, bỏ qua hoặc xử lý theo lịch riêng | Tránh tự suy diễn ngày thực hiện |
| Xử lý thiếu tiền | Bỏ qua, thử lại, chờ hoặc hành động khác được hỗ trợ | Xác định kết quả khi số dư không đủ |
| Kỳ bị lỡ | Bỏ kỳ, thực hiện bù một lần hoặc xử lý từng kỳ | Ngăn chuyển thiếu hoặc chuyển dồn ngoài ý muốn |
| Phê duyệt | Người lập, người ký, người duyệt và hạn mức | Xác định chỉ thị được ủy quyền hợp lệ |
| Phí/tỷ giá | Cách thu phí, thời điểm báo giá/chốt tỷ giá | Xác định số tiền nguồn và số tiền nhận |
| Thông báo | Kênh và thời điểm thông báo thành công/thất bại | Giúp khách hàng biết kết quả từng kỳ |
| Trạng thái | Nháp, chờ duyệt, hiệu lực, tạm dừng, hết hạn, hủy | Kiểm soát việc sinh kỳ mới |

Chỉ thị phải lưu ngày tạo, ngày có hiệu lực, phiên bản, người thay đổi và nội dung được khách hàng xác nhận. Không ghi đè thông tin người hưởng hoặc lịch cũ làm mất cơ sở giải thích các kỳ đã thực hiện.

### Số tiền cố định và số tiền biến đổi

Lệnh định kỳ có thể dùng:

- Số tiền cố định, ví dụ 5 triệu đồng mỗi tháng.
- Số tiền theo hóa đơn/thông báo từng kỳ.
- Số tiền tính theo tỷ lệ hoặc lịch trả nợ được hợp đồng xác định.
- Số tiền tối đa, trong đó số thực hiện được xác định theo yêu cầu/điều kiện từng kỳ.

Nếu số tiền thay đổi theo từng kỳ, ngân hàng cần có nguồn dữ liệu hoặc xác nhận hợp lệ để xác định số tiền. Không tự lấy số tiền kỳ trước làm số tiền kỳ sau khi chỉ thị yêu cầu số tiền theo hóa đơn mới. Với lệnh có số tiền tối đa, phải kiểm tra số thực hiện không vượt giới hạn đã được ủy quyền.

### Người hưởng và tài khoản nguồn

Chỉ thị có thể chỉ định một người hưởng cố định hoặc danh sách người hưởng. Thay đổi tài khoản nguồn hoặc người hưởng có thể làm thay đổi quyền, rủi ro và điều kiện phê duyệt; cần xác thực và phê duyệt lại theo chính sách.

Nếu tài khoản người hưởng đóng, đổi ngân hàng hoặc không còn nhận đồng tiền đó, các kỳ sau không được tiếp tục gửi bằng dữ liệu cũ mà không kiểm tra. Lệnh đã gửi phải giữ nguyên dữ liệu người hưởng tại thời điểm gửi để tra soát.

## 3. Xác định lịch và sinh các kỳ thực hiện

Lịch định kỳ phải mô tả rõ cách xác định ngày đến hạn, đặc biệt với tháng có số ngày khác nhau, ngày cuối tuần, ngày nghỉ và múi giờ.

### Các kiểu lịch thường gặp

| Kiểu lịch | Ví dụ | Quy tắc cần xác định |
|---|---|---|
| Hằng ngày | Mỗi ngày làm việc | Có chạy cả ngày nghỉ không; giờ cắt nào áp dụng |
| Hằng tuần | Mỗi thứ Sáu | Nếu thứ Sáu là ngày nghỉ thì chuyển ngày hay bỏ kỳ |
| Hai tuần/lần | Mỗi 14 ngày từ ngày bắt đầu | Tính theo chu kỳ ngày hay tuần lịch |
| Hằng tháng theo ngày | Ngày 5 hằng tháng | Ngày đó không tồn tại trong tháng thì xử lý thế nào |
| Hằng tháng theo ngày làm việc | Ngày làm việc cuối cùng mỗi tháng | Lịch ngày làm việc của thị trường nào được dùng |
| Hằng quý | Ngày cố định trong tháng đầu/cuối quý | Xác định mốc quý và ngày đến hạn |
| Theo ngày cụ thể | 15/03, 15/06, 15/09 | Mỗi ngày là một kỳ độc lập |
| Theo lịch nghĩa vụ | Ngày trả nợ theo hợp đồng | Dùng lịch trả nợ và quy tắc điều chỉnh hợp đồng |

### Ngày 29, 30 và 31 hằng tháng

Nếu chỉ thị đặt ngày 31, tháng 2 không có ngày 31; tháng 4, 6, 9 và 11 cũng không có ngày 31. Sản phẩm phải quy định rõ:

- Chuyển sang ngày cuối tháng.
- Chuyển sang ngày làm việc trước/sau theo quy tắc đã chọn.
- Bỏ kỳ ở tháng không có ngày tương ứng.
- Dùng quy tắc khác đã được khách hàng xác nhận.

Không tự mặc định mọi lệnh ngày 31 đều chạy vào ngày cuối tháng. Cùng một ngày đặt lịch nhưng quy tắc khác nhau có thể làm phát sinh ngày thực hiện và số kỳ khác nhau.

Ví dụ, chỉ thị chuyển 2 triệu đồng vào ngày 31 hằng tháng:

| Tháng | Nếu dùng quy tắc ngày cuối tháng | Ngày dự kiến |
|---|---|---|
| Tháng 1 | Có ngày 31 | 31/01 |
| Tháng 2 | Không có ngày 31 | Ngày cuối tháng 2 |
| Tháng 4 | Không có ngày 31 | 30/04 |
| Tháng 5 | Có ngày 31 | 31/05 |

Đây chỉ là ví dụ cho quy tắc ngày cuối tháng; ngày thực hiện cuối cùng còn phụ thuộc lịch làm việc và điều kiện sản phẩm.

### Ngày lịch và ngày làm việc

Ngày đến hạn theo lịch có thể rơi vào cuối tuần/ngày nghỉ. Cần phân biệt:

- **Ngày lịch:** ngày được xác định từ tần suất và ngày trong chỉ thị.
- **Ngày thực hiện dự kiến:** ngày ngân hàng dự kiến xử lý sau khi áp dụng quy tắc ngày nghỉ.
- **Ngày ghi nợ:** ngày tài khoản nguồn thực sự bị ghi sổ theo quy trình.
- **Ngày giá trị:** ngày có hiệu lực tài chính theo tuyến thanh toán.
- **Ngày người hưởng nhận tiền:** ngày ngân hàng hưởng ghi có hoặc cho phép sử dụng tiền.

Các mốc này không mặc nhiên giống nhau. Nếu lệnh chạy ngày thứ Hai do ngày đến hạn Chủ nhật, ngân hàng cần thông báo rõ ngày thực hiện dự kiến và ngày giá trị nếu có ảnh hưởng.

### Thị trường và lịch nghỉ

Với chuyển tiền liên ngân hàng/quốc tế, lịch nghỉ có thể khác nhau giữa ngân hàng chuyển, hệ thống thanh toán, ngân hàng trung gian và ngân hàng hưởng. Chỉ thị phải xác định lịch nào quyết định việc tạo kỳ và lịch nào quyết định gửi thanh toán.

Nếu ngân hàng chuyển làm việc nhưng tuyến thanh toán đóng cửa, kỳ có thể được tạo và kiểm tra nhưng chưa gửi được. Không ghi nhận là đã thanh toán chỉ vì kỳ đã được sinh hoặc lệnh đã được duyệt.

## 4. Quy tắc kỳ bị lỡ và ngày thực hiện

Một kỳ có thể bị lỡ do tài khoản không đủ tiền, chỉ thị tạm dừng, hồ sơ hết hiệu lực, ngày nghỉ, tuyến gián đoạn hoặc chưa có phê duyệt. Cách xử lý phải được quy định trước.

| Chính sách kỳ bị lỡ | Cách xử lý | Rủi ro cần kiểm soát |
|---|---|---|
| Bỏ kỳ | Kết thúc kỳ không thực hiện; kỳ kế tiếp theo lịch bình thường | Khách hàng có thể còn nghĩa vụ chưa thanh toán |
| Thử lại trong khoảng thời gian | Tạo lần thử lại cho cùng kỳ đến khi thành công hoặc hết hạn | Không được tạo nhiều khoản ghi nợ cho cùng kỳ |
| Chờ khách hàng bổ sung tiền | Giữ kỳ ở trạng thái chờ và thông báo | Phải có thời hạn chờ và quy tắc hết hạn |
| Thực hiện bù một lần | Gộp nghĩa vụ kỳ bị lỡ vào lần thực hiện sau nếu chỉ thị cho phép | Số tiền phải được khách hàng ủy quyền và không vượt hạn mức |
| Thực hiện từng kỳ còn thiếu | Tạo từng kỳ độc lập sau khi khách hàng xác nhận | Phải kiểm tra lại tổng số dư, hạn mức và thời điểm |

Không tự động cộng dồn kỳ bị lỡ vào kỳ kế tiếp nếu chỉ thị không quy định. Ví dụ, khách hàng đặt chuyển 3 triệu đồng mỗi tháng; kỳ tháng 2 thiếu tiền. Kỳ tháng 3 không mặc nhiên được chuyển 6 triệu đồng. Nếu chính sách là bỏ kỳ, tháng 3 chỉ chuyển 3 triệu đồng. Nếu có cơ chế bù kỳ, phải lưu rõ kỳ nào được bù và tổng số tiền đã xác nhận.

### Thử lại và ngày hết hạn

Nếu chỉ thị cho phép thử lại, cần xác định:

- Khoảng thời gian được thử lại.
- Số lần thử tối đa hoặc điều kiện dừng.
- Thời điểm kiểm tra số dư lại.
- Cách xử lý nếu ngày thử lại rơi vào ngày nghỉ.
- Phí có thu mỗi lần thử hay chỉ khi thanh toán thành công.
- Khi nào kỳ chuyển từ chờ sang bỏ qua/thất bại cuối cùng.

Các lần thử lại của cùng kỳ phải dùng cùng mã kỳ và cùng định danh nghĩa vụ; mã lần thử có thể khác nhưng không được tạo thêm kỳ mới. Nếu khách hàng sửa số tiền hoặc người hưởng sau khi kỳ thất bại, phải có yêu cầu thay đổi hợp lệ và lưu lịch sử.

## 5. Kiểm tra quyền, hạn mức và điều kiện trước mỗi kỳ

Phê duyệt chỉ thị định kỳ không thay thế mọi kiểm tra tại thời điểm từng kỳ. Tình trạng tài khoản, người ký, hạn mức, người hưởng và quy định có thể thay đổi trong thời gian chỉ thị còn hiệu lực.

### Kiểm tra quyền và trạng thái chỉ thị

Trước khi sinh hoặc gửi lệnh kỳ, cần xác định:

- Chỉ thị đã được phê duyệt và đang có hiệu lực chưa?
- Ngày thực hiện có nằm trong khoảng bắt đầu/kết thúc không?
- Chỉ thị có bị tạm dừng, hủy, hết hạn hoặc bị thay thế không?
- Người lập và người phê duyệt có quyền tại thời điểm tạo chỉ thị không?
- Có thay đổi người hưởng, tài khoản nguồn hoặc số tiền cần phê duyệt lại không?
- Tài khoản nguồn có bị phong tỏa, hạn chế ghi nợ hoặc đóng không?
- Có giới hạn pháp lý/sản phẩm mới áp dụng cho kỳ hiện tại không?

Nếu quyền người ký doanh nghiệp đã bị thu hồi, ngân hàng cần áp dụng quy tắc hiệu lực đối với chỉ thị đã được phê duyệt trước đó. Không tự giả định chỉ thị luôn còn hiệu lực bất kể thay đổi quyền; cũng không tự hủy mọi chỉ thị nếu hợp đồng cho phép tiếp tục. Cần căn cứ điều khoản ủy quyền và quy định ngân hàng.

### Kiểm tra số dư khả dụng

Mỗi kỳ phải kiểm tra số dư khả dụng tại thời điểm thực hiện. Số dư này cần tính các khoản giữ chỗ, lệnh chuyển khác đang chờ, phí thu cùng lệnh và hạn mức thấu chi được phép.

Ví dụ, tài khoản có số dư đã ghi sổ 20 triệu đồng, khoản giữ chỗ 4 triệu đồng cho giao dịch thẻ và một lệnh chuyển khác đang giữ 5 triệu đồng. Số dư khả dụng trước khi xét hạn mức thấu chi còn 11 triệu đồng. Nếu kỳ định kỳ cần chuyển 12 triệu đồng và phí 10.000 đồng, lệnh không đủ điều kiện theo số dư khả dụng.

Không kiểm tra số dư khi tạo chỉ thị rồi coi kết quả đó có hiệu lực cho mọi kỳ trong tương lai. Không sử dụng số dư cũ khi nhiều lệnh cùng đến hạn trên một tài khoản.

### Hạn mức tổng hợp

Hạn mức có thể áp dụng theo:

- Mỗi lệnh và tổng trong ngày.
- Tài khoản nguồn hoặc khách hàng.
- Người ký/phê duyệt.
- Kênh, sản phẩm và loại chuyển tiền.
- Người hưởng hoặc nhóm người hưởng.
- Đồng tiền và thị trường.
- Số tiền tối đa được ủy quyền trong chỉ thị.

Nếu nhiều kỳ hoặc lệnh theo lô cùng trừ một tài khoản, phải tính tổng số tiền đã ghi nợ, đang giữ chỗ và các khoản được tính vào hạn mức theo chính sách. Không chỉ kiểm tra từng lệnh riêng lẻ rồi để tổng vượt hạn mức.

### Phê duyệt chỉ thị và phê duyệt từng kỳ

Sản phẩm có thể cho phép một lần phê duyệt chỉ thị bao phủ các kỳ có số tiền và người hưởng cố định. Tuy nhiên, một số trường hợp cần phê duyệt từng kỳ, chẳng hạn số tiền biến đổi, người hưởng thay đổi, vượt hạn mức hoặc mục đích cần chứng từ mới.

Phải nêu rõ phạm vi ủy quyền:

| Phạm vi phê duyệt | Kiểm soát |
|---|---|
| Phê duyệt một lần cho toàn bộ chỉ thị | Chỉ áp dụng khi số tiền, người hưởng, lịch và điều kiện nằm trong phạm vi đã ký |
| Phê duyệt theo từng kỳ | Mỗi kỳ phải được người có thẩm quyền duyệt trước khi gửi |
| Phê duyệt khi thay đổi | Thay đổi trọng yếu tạo phiên bản mới và yêu cầu phê duyệt lại |
| Phê duyệt ngoại lệ | Dùng cho kỳ vượt ngưỡng hoặc có điều kiện đặc biệt; phải có căn cứ và thời hạn |

Không mở rộng quyền từ một chỉ thị cố định sang việc tự ý thay đổi số tiền, người hưởng hoặc tài khoản nguồn.

## 6. Quy trình thực hiện một kỳ định kỳ

Mỗi kỳ nên có chuỗi trạng thái và kết quả riêng để khách hàng, giao dịch viên và bộ phận đối soát biết tiền đã đi đến đâu.

1. **Đến ngày lịch:** xác định kỳ đến hạn từ phiên bản chỉ thị có hiệu lực.
2. **Áp dụng lịch ngày nghỉ:** tính ngày thực hiện dự kiến theo quy tắc đã xác nhận.
3. **Kiểm tra chỉ thị:** trạng thái, thời hạn, quyền và lịch sử thay đổi.
4. **Xác định số tiền:** dùng số tiền cố định hoặc dữ liệu hợp lệ của kỳ.
5. **Kiểm tra người hưởng/tuyến:** dữ liệu nhận, ngân hàng, đồng tiền và trạng thái hỗ trợ.
6. **Kiểm tra quyền và phê duyệt:** áp dụng phê duyệt toàn chỉ thị hoặc phê duyệt từng kỳ.
7. **Kiểm tra số dư/hạn mức:** tính cả lệnh khác đã ghi nợ hoặc giữ chỗ.
8. **Tính phí/tỷ giá:** chốt hoặc báo giá lại theo quy tắc sản phẩm.
9. **Tạo lệnh kỳ:** cấp mã giao dịch gắn với mã chỉ thị và mã kỳ.
10. **Giữ chỗ/ghi nợ:** thực hiện theo mốc đã quy định.
11. **Gửi thanh toán:** định tuyến qua hệ thống thanh toán phù hợp.
12. **Cập nhật kết quả:** thành công, từ chối, trả lại, chờ hoặc chưa rõ.
13. **Thông báo và lưu chứng từ:** gửi kết quả kỳ và giữ mã tham chiếu để tra soát.

Nếu một kỳ thất bại trước khi ghi nợ, không phát sinh bút toán giảm tiền gửi. Nếu đã ghi nợ nhưng chưa có kết quả thanh toán, phải giữ trạng thái tra soát và không tạo một lệnh kỳ khác để thay thế.

### Các trạng thái của kỳ

| Trạng thái | Ý nghĩa | Tác động cần theo dõi |
|---|---|---|
| Chưa đến hạn | Kỳ đã được xác định nhưng chưa đến ngày thực hiện | Chưa giữ tiền/ghi nợ |
| Đến hạn | Đã đến ngày lịch | Chưa đồng nghĩa đã chấp nhận thanh toán |
| Chờ kiểm tra | Đang kiểm tra chỉ thị, người hưởng, số dư và hạn mức | Chưa gửi lệnh |
| Chờ phê duyệt | Thiếu phê duyệt của kỳ hoặc ngoại lệ | Không gửi trước khi đủ duyệt |
| Chờ tiền | Số dư khả dụng chưa đủ | Xử lý theo chính sách thiếu tiền |
| Đã giữ chỗ | Tiền được dành cho kỳ | Giảm số dư khả dụng theo số tiền/chi phí được giữ |
| Đã ghi nợ/đã gửi | Tài khoản nguồn đã bị ghi nợ và lệnh đã gửi theo quy tắc | Theo dõi clearing/quyết toán |
| Thành công | Thanh toán hoàn tất theo xác nhận của tuyến | Đóng nghĩa vụ kỳ |
| Thất bại/từ chối | Lệnh kết thúc không thanh toán | Giải phóng giữ chỗ hoặc hoàn tiền nếu đã ghi nợ |
| Đã trả lại | Tiền quay về sau khi đã gửi | Ghi nhận hoàn/đảo theo số tiền thực nhận |
| Chưa rõ kết quả | Chưa xác định được thành công hay thất bại | Tra soát theo mã giao dịch gốc |
| Bỏ qua | Kỳ kết thúc theo chính sách không thực hiện | Không tự tạo kỳ thay thế |

Trạng thái chỉ thị và trạng thái kỳ là hai lớp riêng. Chỉ thị có thể đang hoạt động trong khi một kỳ bị bỏ qua hoặc thất bại. Một kỳ thành công không có nghĩa chỉ thị đã kết thúc.

## 7. Lệnh chuyển tiền theo lô

Lệnh theo lô thường dùng để trả lương, thanh toán nhà cung cấp, chi hoa hồng hoặc thanh toán nhiều nghĩa vụ trong cùng một đợt. Ngân hàng cần kiểm soát cả cấu trúc lô và từng dòng giao dịch.

### Hồ sơ lô

Một lô có thể cần:

- Mã lô duy nhất và mã khách hàng/tổ chức gửi.
- Tài khoản nguồn và đồng tiền nguồn.
- Ngày yêu cầu thực hiện và ngày thực hiện dự kiến.
- Tổng số dòng, tổng số tiền theo từng đồng tiền.
- Mã từng dòng, người hưởng, ngân hàng hưởng và số tiền.
- Nội dung/mục đích thanh toán và mã tham chiếu hóa đơn/lương.
- Người lập, người ký, người duyệt và thời điểm phê duyệt.
- Phiên bản tệp, mã kiểm soát và trạng thái tiếp nhận.

### Kiểm tra cấp lô và cấp dòng

| Cấp kiểm tra | Nội dung | Kết quả có thể xảy ra |
|---|---|---|
| Tệp/lô | Cấu trúc, định dạng, chữ ký, mã khách hàng, tổng dòng và tổng tiền | Chấp nhận hoặc từ chối toàn bộ lô |
| Quyền gửi lô | Người lập/ký, hạn mức tổng, tài khoản nguồn | Chờ duyệt hoặc từ chối lô |
| Dòng giao dịch | Người hưởng, tài khoản, số tiền, đồng tiền, mục đích | Dòng hợp lệ, dòng lỗi hoặc dòng chờ |
| Tổng số dư/hạn mức | Tổng nghĩa vụ của các dòng được chấp nhận | Chấp nhận một phần hoặc toàn bộ theo chính sách |
| Thanh toán | Gửi, quyết toán, trả lại từng dòng | Mỗi dòng có trạng thái cuối riêng |

Nếu tệp có 300 dòng nhưng một dòng sai tài khoản, hệ thống có thể từ chối dòng đó và xử lý 299 dòng còn lại nếu hợp đồng dịch vụ cho phép xử lý từng dòng. Nếu tổng số tiền trên tệp không khớp tổng kiểm soát hoặc chữ ký tệp không hợp lệ, có thể phải từ chối toàn bộ trước khi tạo giao dịch.

Không báo “lô thành công” chỉ vì tệp đã được tải lên hoặc tiếp nhận. Cần hiển thị số dòng thành công, thất bại, chờ và tổng tiền tương ứng.

### Chống trùng tệp và chống trùng dòng

Gửi lại toàn bộ tệp do timeout phải được nhận diện bằng mã lô/khóa chống trùng và nội dung tệp. Nếu cùng mã lô nhưng tổng tiền hoặc dòng giao dịch khác, phải báo xung đột.

Hai dòng trong cùng lô có cùng người hưởng và số tiền vẫn có thể là hai khoản thanh toán hợp lệ, ví dụ hai hóa đơn riêng hoặc hai kỳ lương. Chỉ được coi là trùng khi mã dòng/khóa nghiệp vụ và nội dung chỉ ra cùng một nghĩa vụ. Không loại bỏ dòng chỉ vì các trường người hưởng và số tiền giống nhau.

Mỗi dòng cần có mã duy nhất trong phạm vi lô và liên kết với mã thanh toán bên ngoài. Khi gửi lại một dòng, không gửi lại toàn bộ lô nếu các dòng khác đã được quyết toán.

## 8. Thay đổi, tạm dừng và hủy chỉ thị

Chỉ thị định kỳ có thể được thay đổi trong thời hạn hiệu lực, nhưng phải xác định thời điểm áp dụng. Thay đổi lịch, số tiền, tài khoản nguồn hoặc người hưởng có thể ảnh hưởng các kỳ chưa thực hiện.

### Thay đổi chỉ thị

Các thay đổi thường gặp:

- Đổi số tiền cố định hoặc công thức xác định số tiền.
- Đổi ngày trong tháng, tần suất hoặc quy tắc ngày nghỉ.
- Đổi người hưởng, tài khoản nhận hoặc ngân hàng hưởng.
- Đổi tài khoản nguồn.
- Đổi thời hạn kết thúc hoặc số kỳ còn lại.
- Đổi quy tắc xử lý thiếu tiền/kỳ bị lỡ.

Mỗi thay đổi cần lưu phiên bản cũ và mới, người yêu cầu, người phê duyệt, thời điểm yêu cầu, thời điểm hiệu lực và các kỳ bị ảnh hưởng. Không sửa hồi tố các kỳ đã hoàn tất.

Nếu thay đổi có hiệu lực trước ngày thực hiện kỳ tiếp theo, áp dụng phiên bản mới cho kỳ đó. Nếu kỳ đã được tạo, giữ nguyên dữ liệu đã xác nhận hoặc hủy kỳ và tạo lại theo quy trình có kiểm soát; không âm thầm thay đổi số tiền/người hưởng của lệnh đã ghi nợ hoặc đã gửi.

### Tạm dừng

Khi chỉ thị được tạm dừng:

- Không sinh kỳ mới sau thời điểm tạm dừng có hiệu lực.
- Các kỳ đã tạo nhưng chưa ghi nợ/gửi được xử lý theo quy tắc hủy/chờ đã công bố.
- Các kỳ đã ghi nợ/gửi tiếp tục được tra soát đến kết quả cuối; không tự xóa.
- Các khoản giữ chỗ phải được giải phóng nếu lệnh bị hủy hợp lệ và không còn nghĩa vụ.
- Khi mở lại, xác định ngày tiếp tục và cách xử lý kỳ bị lỡ.

Tạm dừng không mặc nhiên hủy chỉ thị và không tự động hoàn tiền cho kỳ đã gửi.

### Hủy chỉ thị

Hủy chỉ thị ngăn các kỳ tương lai được sinh sau thời điểm hủy có hiệu lực. Nếu kỳ đến hạn đã được ghi nợ hoặc gửi đi, ngân hàng phải xử lý theo trạng thái giao dịch và quy tắc hủy/thu hồi; không thể coi thao tác hủy chỉ thị là hủy ngược mọi lệnh đã gửi.

Khách hàng cần nhận xác nhận ngày hủy có hiệu lực và số kỳ đã hoàn tất, đang chờ, bị bỏ qua hoặc còn tra soát. Nếu có lệnh đang chờ, thông báo phải nêu rõ lệnh đó vẫn cần được xử lý đến kết quả cuối.

## 9. Thiếu tiền, vượt hạn mức và các ngoại lệ theo kỳ

| Tình huống | Cách xử lý nghiệp vụ | Tác động cần kiểm soát |
|---|---|---|
| Số dư khả dụng không đủ | Bỏ kỳ, thử lại hoặc chờ bổ sung theo chỉ thị | Không ghi nợ vượt số dư/hạn mức |
| Tài khoản bị phong tỏa/hạn chế ghi nợ | Dừng kỳ và kiểm tra phạm vi quyết định | Không dùng số dư dương để bỏ qua hạn chế |
| Chỉ thị hết hạn | Không tạo kỳ sau ngày kết thúc | Không tiếp tục chuyển theo quyền đã hết hạn |
| Người ký bị thu hồi quyền | Kiểm tra hiệu lực chỉ thị và yêu cầu phê duyệt theo quy định | Không dùng quyền cũ trái căn cứ |
| Người hưởng đóng tài khoản | Dừng gửi và yêu cầu cập nhật thông tin | Không tiếp tục dùng tài khoản cũ |
| Ngân hàng hưởng/tuyến ngừng hỗ trợ | Chờ hoặc chuyển tuyến khác nếu được phép và khách hàng xác nhận | Không tự đổi tuyến gây thay đổi phí/ngày nhận |
| Ngày thực hiện là ngày nghỉ | Áp dụng quy tắc ngày nghỉ đã xác nhận | Không tự chuyển ngày |
| Số tiền biến đổi nhưng thiếu dữ liệu kỳ | Chờ bổ sung hoặc phê duyệt | Không dùng số tiền kỳ trước để thay thế |
| Phí/tỷ giá thay đổi | Báo giá và xác nhận lại nếu cần | Không trừ phí/tỷ giá ngoài thỏa thuận |
| Vượt hạn mức ngày | Chờ kỳ/duyệt hoặc từ chối theo chính sách | Tính cả các lệnh khác trên cùng tài khoản |
| Chỉ thị bị thay đổi trong lúc kỳ đang xử lý | Áp dụng phiên bản và thời điểm hiệu lực; tra soát nếu xung đột | Không thay đổi lệnh đã gửi |
| Lệnh timeout sau ghi nợ | Tra cứu mã kỳ/lệnh gốc | Không tạo lệnh mới hoặc hoàn tiền mù |

### Không đủ tiền: không tự chuyển một phần

Nếu chỉ thị yêu cầu chuyển 10 triệu đồng nhưng số dư khả dụng chỉ còn 7 triệu đồng, ngân hàng không tự chuyển 7 triệu đồng trừ khi chỉ thị cho phép chuyển một phần và khách hàng đã xác nhận cách tính. Nếu không có điều khoản đó, kỳ phải được đánh dấu thiếu tiền và xử lý theo chính sách.

### Thử lại không tạo kỳ mới

Giả sử kỳ tháng 6 đến hạn nhưng thiếu tiền. Ngày hôm sau khách hàng nộp thêm tiền và ngân hàng thử lại theo chính sách của chỉ thị. Đây vẫn là kỳ tháng 6, có cùng mã kỳ và nghĩa vụ 10 triệu đồng; không phải kỳ tháng 7. Lịch tháng 7 vẫn tạo một kỳ riêng khi đến hạn.

### Vượt hạn mức do nhiều lệnh cùng ngày

Nếu chỉ thị định kỳ chuyển 20 triệu đồng và khách hàng đồng thời lập lệnh chuyển 15 triệu đồng, cả hai cùng dùng một tài khoản có hạn mức chuyển trong ngày 30 triệu đồng. Ngân hàng phải xét tổng số tiền đã ghi nợ/giữ chỗ theo thứ tự và quy tắc đã công bố. Không chấp nhận cả hai chỉ vì mỗi lệnh riêng lẻ đều dưới 30 triệu đồng.

## 10. Bút toán và biến động số dư

Mỗi kỳ thành công làm giảm tiền gửi của khách hàng và phát sinh thanh toán đến người hưởng. Nếu ngân hàng ghi nợ ngay khi chấp nhận lệnh, khoản phải trả/clearing được ghi nhận; nếu dùng giữ chỗ, số dư khả dụng giảm trước khi số dư đã ghi sổ thay đổi.

### Ví dụ một kỳ định kỳ

Khách hàng có số dư đã ghi sổ 50.000.000 VND. Chỉ thị đến kỳ chuyển 8.000.000 VND, phí 5.000 VND thu riêng. Giả sử lệnh được ghi nợ ngay khi chấp nhận và ngân hàng ghi nhận khoản phải trả thanh toán:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán của khách hàng | Nợ | 8.000.000 VND |
| Phải trả thanh toán/clearing | Có | 8.000.000 VND |
| Tiền gửi thanh toán của khách hàng | Nợ | 5.000 VND |
| Thu nhập phí dịch vụ | Có | 5.000 VND |

Số dư đã ghi sổ còn 41.995.000 VND. Khi tuyến thanh toán quyết toán, ngân hàng tất toán khoản phải trả/clearing với tài khoản quyết toán phù hợp; không ghi nợ tài khoản khách hàng thêm lần nữa.

### Giữ chỗ trước khi ghi nợ

Nếu sản phẩm giữ chỗ 8.005.000 VND trước:

- Số dư đã ghi sổ vẫn là 50.000.000 VND.
- Số dư khả dụng giảm 8.005.000 VND.
- Khi lệnh được chấp nhận và ghi sổ, giảm tiền gửi theo số tiền chuyển và phí.
- Nếu lệnh bị từ chối trước ghi sổ, giải phóng khoản giữ chỗ.

Không vừa trừ khoản giữ chỗ khỏi số dư khả dụng vừa ghi nhận khoản giữ chỗ như một bút toán ghi nợ tiền gửi nếu sản phẩm chưa đến mốc ghi sổ.

### Kỳ thất bại trước khi ghi nợ

Nếu lệnh không đủ số dư và bị bỏ qua trước khi ghi nợ:

- Không ghi Nợ tiền gửi khách hàng.
- Không phát sinh Có phải trả thanh toán.
- Không thu phí nếu biểu phí quy định chỉ thu khi giao dịch thành công/được chấp nhận.
- Lưu kỳ thất bại và lý do.

### Đã ghi nợ nhưng bị trả lại

Nếu ngân hàng hưởng trả lại tiền:

- Ghi nhận tiền hoàn về tài khoản clearing/nostro.
- Ghi Có lại tài khoản nguồn theo số tiền và đồng tiền thực nhận hoàn.
- Xử lý phí theo chính sách và nguyên nhân trả lại.
- Liên kết bút toán hoàn với mã kỳ và lệnh gốc.

Không tạo kỳ mới để hoàn tiền hoặc ghi có thủ công không có căn cứ. Nếu trả lại một phần hoặc khác đồng tiền, phải đối chiếu số tiền thực về và chênh lệch tỷ giá.

### Lô nhiều giao dịch

Với lô 300 dòng, tổng tiền lô có thể được kiểm tra ở cấp tổng, nhưng bút toán và trạng thái từng dòng cần truy vết. Nếu một dòng 2 triệu đồng bị trả lại, không đảo toàn bộ 300 dòng. Chỉ điều chỉnh dòng liên quan và cập nhật tổng lô theo kết quả thực tế.

## 11. Phân biệt retry cùng kỳ với hai kỳ hợp lệ

Đây là nguyên tắc trọng tâm của lệnh định kỳ. Một khoản chuyển bị gửi lại do timeout không phải kỳ mới. Hai kỳ đến hạn ở hai tháng khác nhau là hai giao dịch hợp lệ dù số tiền, người hưởng và nội dung giống nhau.

| Tình huống | Dấu hiệu | Kết quả đúng |
|---|---|---|
| Cùng kỳ gửi lại do timeout | Cùng mã chỉ thị, mã kỳ, mã lệnh/khóa chống trùng và cùng nội dung | Trả trạng thái của lệnh gốc; không ghi nợ, thu phí hoặc gửi thanh toán lần hai |
| Cùng mã kỳ nhưng số tiền/người hưởng thay đổi | Nội dung khác với lệnh đã tiếp nhận | Báo xung đột; không ghi đè lệnh gốc |
| Hai kỳ tháng khác nhau | Cùng chỉ thị nhưng sequence/ngày đến hạn khác | Tạo hai lệnh độc lập; xử lý từng kỳ nếu đủ điều kiện |
| Kỳ cũ thử lại sau khi thiếu tiền | Cùng mã kỳ, lần thử mới | Tiếp tục cùng nghĩa vụ kỳ cũ; không tạo kỳ mới |
| Kỳ cũ thất bại cuối cùng, khách hàng yêu cầu chuyển lại | Yêu cầu mới sau khi kỳ cũ đã kết thúc | Tạo lệnh mới có căn cứ; kiểm tra lại quyền, số dư và hạn mức |
| Hai dòng lô cùng số tiền/người hưởng | Mã dòng/ nghĩa vụ riêng | Xử lý độc lập nếu mỗi dòng là khoản thanh toán hợp lệ |
| Gửi lại toàn bộ tệp lô | Cùng mã lô và nội dung tệp | Trả kết quả lô gốc; không tạo lại các dòng đã tiếp nhận |

Ví dụ, chỉ thị chuyển 8 triệu đồng vào ngày 5 hằng tháng. Kỳ tháng 5 đã ghi nợ và gửi đi nhưng kênh bị timeout. Lệnh được gửi lại cùng mã kỳ tháng 5. Hệ thống phải trả trạng thái gốc, không ghi nợ thêm 8 triệu đồng.

Đến ngày 5 tháng 6, chỉ thị tạo kỳ tháng 6 với mã kỳ mới. Dù người hưởng và số tiền đều là 8 triệu đồng, đây là giao dịch hợp lệ thứ hai. Nếu đủ điều kiện, ngân hàng phải ghi nợ thêm 8 triệu đồng cho kỳ tháng 6. Không dùng khóa chống trùng của kỳ tháng 5 để loại bỏ kỳ tháng 6.

### Khóa định danh kỳ

Định danh nghiệp vụ nên liên kết:

- Mã chỉ thị.
- Sequence/kỳ đến hạn.
- Ngày lịch và ngày thực hiện.
- Phiên bản chỉ thị.
- Mã lệnh thanh toán.
- Mã lô/dòng nếu kỳ được gom vào lô.
- Mã tham chiếu của hệ thống thanh toán.

Cùng mã kỳ và cùng nội dung là retry; cùng mã kỳ nhưng nội dung khác là xung đột; mã kỳ khác là nghĩa vụ khác và cần được đánh giá độc lập. Không dùng riêng tổ hợp người hưởng + số tiền + ngày gần nhau để quyết định trùng.

## 12. Thay đổi lịch và quy tắc chuyển tiếp

Thay đổi ngày thực hiện có thể ảnh hưởng số kỳ, ngày ghi nợ, ngày giá trị và hạn mức. Cần xác định thay đổi áp dụng từ kỳ nào.

Ví dụ, chỉ thị đang chuyển vào ngày 5 hằng tháng và khách hàng yêu cầu đổi sang ngày 10:

- Nếu thay đổi có hiệu lực trước khi kỳ hiện tại được tạo, áp dụng ngày 10 cho kỳ đó nếu điều khoản cho phép.
- Nếu kỳ ngày 5 đã được tạo nhưng chưa ghi nợ, hủy/điều chỉnh kỳ theo quy trình và tạo kỳ mới có tham chiếu.
- Nếu kỳ ngày 5 đã ghi nợ/gửi, không đổi ngày của giao dịch đã gửi; thay đổi chỉ áp dụng cho các kỳ tương lai theo thời điểm hiệu lực.

Nếu đổi tần suất từ hằng tháng sang hằng tuần, phải xác định ngày bắt đầu chu kỳ mới và cách xử lý các kỳ nằm giữa hai lịch. Không tạo thêm kỳ cho cùng một khoảng nghĩa vụ chỉ vì cả lịch cũ và lịch mới cùng sinh.

### Gia hạn hoặc rút ngắn thời hạn

Khi gia hạn, chỉ thị cần được xác nhận/phê duyệt trước ngày hết hạn. Khi rút ngắn thời hạn, không sinh kỳ sau ngày kết thúc mới. Các kỳ đã thực hiện hoặc đã gửi vẫn được lưu và đối soát.

### Tạm dừng rồi tiếp tục

Nếu khách hàng tạm dừng hai tháng rồi tiếp tục, cần xác định các kỳ trong thời gian dừng được bỏ qua hay bù. Ngày tiếp tục không mặc nhiên làm phát sinh thanh toán dồn cho mọi kỳ đã bỏ lỡ. Cần dùng chính sách kỳ bị lỡ và sự xác nhận của khách hàng.

## 13. Lệnh theo lô: tiếp nhận, phê duyệt và kết quả từng dòng

### Tổng kiểm soát

Khi tiếp nhận lô, ngân hàng cần kiểm tra:

- Mã lô và phiên bản tệp.
- Danh tính khách hàng gửi và tài khoản nguồn.
- Số dòng khai báo so với số dòng thực tế.
- Tổng tiền theo từng đồng tiền so với tổng dòng.
- Mã dòng duy nhất và dữ liệu bắt buộc.
- Chữ ký/xác thực lô và quyền người lập/người duyệt.
- Ngày thực hiện và hạn mức tổng.

Nếu số dòng thực tế là 100 nhưng tệp khai báo 99, hoặc tổng tiền kiểm soát khác tổng tiền các dòng, lô phải được đưa vào trạng thái lỗi cấu trúc/chờ xác minh theo quy tắc. Không tự bỏ dòng cuối hoặc sửa tổng tiền mà không có xác nhận.

### Xử lý một phần

Nếu lô được phép xử lý từng dòng, mỗi dòng có thể có kết quả:

- Hợp lệ và chờ gửi.
- Thiếu thông tin người hưởng.
- Không đủ số dư/hạn mức.
- Chờ phê duyệt.
- Đã ghi nợ/đã gửi.
- Thành công.
- Bị trả lại.
- Chưa rõ kết quả.

Tổng lô phải được tính lại từ trạng thái từng dòng. Không đánh dấu cả lô thành công khi còn dòng chưa rõ kết quả. Không hoàn toàn bộ lô khi chỉ một dòng bị trả lại.

### Sửa và gửi lại lô

Nếu lô bị từ chối do lỗi dữ liệu trước khi tạo giao dịch thành phần, khách hàng có thể sửa tệp và gửi lại theo mã lô/phiên bản mới. Nếu một số dòng đã được chấp nhận hoặc gửi đi, không được gửi lại toàn bộ các dòng đó như lệnh mới. Chỉ gửi lại dòng bị từ chối hoặc dòng có trạng thái đã kết thúc, theo mã và quy tắc cho phép.

## 14. Đối soát các kỳ và lô vào cuối ngày

Đối soát cần kết nối chỉ thị, lịch, kỳ, lệnh, bút toán và kết quả thanh toán. Chỉ đối chiếu tổng tiền theo ngày có thể che khuất một kỳ bị thiếu và một kỳ bị ghi trùng.

### Đối chiếu chỉ thị định kỳ

Với từng chỉ thị, xác định:

- Số kỳ dự kiến đến hạn trong ngày.
- Số kỳ đã sinh.
- Số kỳ đang chờ kiểm tra/phê duyệt/tiền.
- Số kỳ đã giữ chỗ hoặc ghi nợ.
- Số kỳ thành công, thất bại, bị bỏ qua hoặc trả lại.
- Số kỳ chưa rõ kết quả và tuổi tồn.
- Các kỳ chưa đến hạn và các kỳ bị hủy do thay đổi chỉ thị.

Mỗi kỳ đến hạn phải có một kết quả hoặc trạng thái đang xử lý có chủ sở hữu. Không để kỳ mất khỏi danh sách chỉ vì tiến trình batch đã kết thúc.

### Đối chiếu lệnh theo lô

| Lớp | Nội dung đối chiếu |
|---|---|
| Tệp/lô | Mã lô, phiên bản, số dòng, tổng tiền theo đồng tiền |
| Dòng lệnh | Mã dòng, người hưởng, số tiền, phí, trạng thái |
| Tài khoản nguồn | Tổng ghi nợ, giữ chỗ, hoàn tiền và số dư |
| Sổ cái | Tiền gửi khách hàng, phí, clearing/phải trả và quyết toán |
| Hệ thống thanh toán | Mã tham chiếu, ngân hàng nhận, trạng thái gửi/thành công/trả lại |
| Tra soát | Dòng chưa rõ, chủ sở hữu, thời hạn và kết quả xử lý |

### Xử lý giao dịch chưa rõ kết quả

Nếu kỳ đã ghi nợ nhưng chưa có phản hồi cuối:

1. Giữ mã chỉ thị, mã kỳ và mã lệnh gốc.
2. Tra cứu sổ chi tiết tài khoản nguồn và bút toán clearing.
3. Tra cứu trạng thái trên hệ thống thanh toán bằng mã tham chiếu.
4. Nếu thành công, cập nhật kỳ thành công; không gửi lại.
5. Nếu đang xử lý, giữ trạng thái chờ và tiếp tục tra soát.
6. Nếu thất bại trước ghi nợ, giải phóng giữ chỗ và xử lý theo chính sách kỳ bị lỡ.
7. Nếu đã ghi nợ và tiền đã quay về, ghi Có lại theo số tiền thực nhận và liên kết với kỳ gốc.
8. Nếu chưa xác định được, giữ trạng thái chưa rõ và giao chủ sở hữu xử lý; không tạo một kỳ mới để thay thế.

Đối với lô, áp dụng quy trình trên theo từng dòng. Một dòng chưa rõ không được khiến ngân hàng gửi lại các dòng đã thành công.

## 15. Tải cao, độ trễ và tính đúng của số dư

Lệnh định kỳ thường tập trung vào một số ngày như đầu tháng, ngày trả lương hoặc ngày thanh toán hóa đơn. Lệnh theo lô có thể tạo hàng nghìn giao dịch trong một đợt. Ngân hàng phải bảo đảm không sinh thiếu kỳ, không tạo trùng lệnh và không sử dụng một số dư cũ cho nhiều giao dịch đồng thời.

Các yêu cầu nghiệp vụ:

- Mỗi chỉ thị và kỳ có định danh ổn định; chạy lại tiến trình không sinh thêm cùng kỳ.
- Mỗi dòng lô có mã duy nhất trong lô và khóa chống trùng theo nghĩa vụ.
- Hai kỳ khác nhau của cùng chỉ thị vẫn là hai giao dịch hợp lệ.
- Hai lệnh độc lập cùng trừ một tài khoản phải kiểm tra tổng số dư khả dụng và hạn mức.
- Giữ chỗ/ghi nợ phải được tính vào các kỳ và lệnh tiếp theo theo đúng chính sách.
- Lịch ngày nghỉ, giờ cắt và ngày giá trị phải nhất quán theo thị trường/tuyến.
- Sửa đổi chỉ thị phải có thời điểm hiệu lực; không thay đổi lệnh đã gửi.
- Trạng thái từng kỳ/dòng phải được cập nhật dù batch xử lý một phần hoặc bị gián đoạn.
- Retry không tạo thêm phí, giao dịch ngoại hối, bút toán ghi nợ hoặc thông điệp thanh toán.
- Giao dịch chưa rõ kết quả phải được đưa vào hàng đợi đối soát với tuổi tồn và chủ sở hữu.

### Độ trễ và SLA

Đo riêng các mốc:

1. Thời gian sinh kỳ từ lịch.
2. Thời gian kiểm tra chỉ thị, quyền, người hưởng và hạn mức.
3. Thời gian kiểm tra số dư và giữ chỗ/ghi nợ.
4. Thời gian xử lý và phê duyệt lô.
5. Thời gian gửi từng lệnh đến tuyến thanh toán.
6. Thời gian nhận phản hồi và quyết toán.
7. Thời gian cập nhật trạng thái từng kỳ/dòng.
8. Thời gian đối soát và xử lý các giao dịch chưa rõ.

SLA có thể quy định p95/p99 cho thời gian sinh kỳ, xử lý mỗi dòng, hoàn tất batch, cập nhật trạng thái và tuổi tồn tra soát; thông lượng theo số kỳ/dòng và tỷ lệ lỗi. Giá trị mục tiêu phải dựa trên quy mô và cam kết của ngân hàng. Không coi batch hoàn tất là đạt nếu còn kỳ mất trạng thái, ghi nợ trùng hoặc sai tổng số tiền.

### Xử lý khi batch gián đoạn

Nếu batch bị dừng giữa chừng:

- Xác định dòng nào chưa xử lý, dòng nào đã giữ chỗ, dòng nào đã ghi nợ và dòng nào đã gửi.
- Giữ nguyên mã lô, mã dòng, mã kỳ và mã lệnh đã tạo.
- Chạy tiếp phần chưa xử lý theo trạng thái đã lưu; không tạo lại dòng đã hoàn tất.
- Tra cứu các lệnh đã gửi nhưng chưa có phản hồi trước khi gửi lại.
- Đối chiếu tổng số dòng/tổng tiền trước và sau khi tiếp tục.

Không đánh dấu lại toàn bộ lô là chưa chạy chỉ vì tiến trình bị lỗi. Điều đó có thể tạo thêm giao dịch cho các dòng đã thành công.

## 16. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau kiểm tra chỉ thị, kỳ, lệnh, lô, bút toán, hạn mức và đối soát. Lịch ngày nghỉ, thời điểm ghi nợ, phí, hạn mức và SLA cụ thể phải lấy từ sản phẩm và chính sách được phê duyệt.

| Mã | Dữ kiện và thao tác | Kết quả cần đạt |
|---|---|---|
| SBT-01 | Khách hàng tạo chỉ thị chuyển 8 triệu VND ngày 5 hằng tháng từ tháng 1 đến tháng 12 | Lưu đủ 12 kỳ dự kiến, ngày bắt đầu/kết thúc, tài khoản nguồn và người hưởng |
| SBT-02 | Chỉ thị có số tiền cố định | Mỗi kỳ dùng đúng số tiền đã được ủy quyền |
| SBT-03 | Chỉ thị có số tiền biến đổi theo hóa đơn | Chỉ tạo số tiền kỳ khi có dữ liệu/chứng từ hợp lệ; không dùng số kỳ trước thay thế |
| SBT-04 | Chỉ thị ngày 31 hằng tháng với quy tắc ngày cuối tháng | Sinh đúng ngày theo quy tắc cho tháng không có ngày 31 |
| SBT-05 | Chỉ thị rơi vào ngày nghỉ và quy tắc chuyển sang ngày làm việc kế tiếp | Ngày thực hiện dự kiến được tính đúng theo lịch đã chọn |
| SBT-06 | Chỉ thị rơi vào ngày nghỉ nhưng chính sách là bỏ kỳ | Kỳ được đánh dấu bỏ qua; không tự chuyển ngày |
| SBT-07 | Chỉ thị hết hạn trước ngày đến hạn kế tiếp | Không sinh kỳ sau ngày hết hạn |
| SBT-08 | Chỉ thị bị tạm dừng trước khi kỳ tiếp theo được tạo | Không sinh kỳ mới sau thời điểm tạm dừng có hiệu lực |
| SBT-09 | Khách hàng hủy chỉ thị khi một kỳ đã gửi đi | Ngăn kỳ tương lai; kỳ đã gửi tiếp tục tra soát đến kết quả cuối |
| SBT-10 | Khách hàng đổi người hưởng hoặc tài khoản nguồn | Xác thực/phê duyệt lại theo chính sách; lưu phiên bản cũ và mới |
| SBT-11 | Khách hàng đổi lịch từ ngày 5 sang ngày 10 | Áp dụng từ kỳ có hiệu lực; không sửa hồi tố kỳ đã ghi nợ/gửi |
| SBT-12 | Kỳ đến hạn nhưng số dư khả dụng thấp hơn số tiền và phí | Không ghi nợ vượt số dư; xử lý theo chính sách thiếu tiền |
| SBT-13 | Chỉ thị thiếu tiền có chính sách thử lại trong 3 ngày | Thử lại cùng mã kỳ trong thời hạn; không tạo kỳ mới hoặc ghi nợ trùng |
| SBT-14 | Kỳ tháng 6 thất bại và kỳ tháng 7 đến hạn | Xử lý hai kỳ riêng; không tự cộng dồn thành một khoản |
| SBT-15 | Chỉ thị quy định bù một kỳ bị lỡ vào kỳ sau | Ghi rõ kỳ được bù, tổng số tiền và căn cứ ủy quyền; kiểm tra hạn mức |
| SBT-16 | Chỉ thị không cho phép chuyển một phần nhưng số dư chỉ đủ một phần | Không tự chuyển một phần; đánh dấu thiếu tiền theo chính sách |
| SBT-17 | Tài khoản nguồn bị phong tỏa/hạn chế ghi nợ | Dừng kỳ theo phạm vi quyết định; không dùng số dư dương để bỏ qua |
| SBT-18 | Người ký doanh nghiệp bị thu hồi quyền trong khi chỉ thị còn hiệu lực | Xử lý theo điều khoản và quy tắc quyền; không mặc nhiên dùng quyền cũ |
| SBT-19 | Hai lệnh độc lập cùng ngày tổng vượt hạn mức ngày | Tính tổng nghĩa vụ/giữ chỗ và chỉ chấp nhận theo thứ tự/quy tắc |
| SBT-20 | Kỳ tháng 5 đã ghi nợ, gửi đi và timeout; gửi lại cùng mã kỳ | Trả trạng thái gốc; không ghi nợ, thu phí hoặc gửi thông điệp lần hai |
| SBT-21 | Kỳ tháng 5 và tháng 6 có cùng số tiền/người hưởng | Hai mã kỳ riêng; xử lý cả hai nếu đủ điều kiện |
| SBT-22 | Cùng mã kỳ nhưng thay đổi số tiền hoặc tài khoản nhận | Báo xung đột; không ghi đè lệnh đã tiếp nhận |
| SBT-23 | Lệnh bị từ chối trước ghi nợ | Không phát sinh bút toán tiền gửi/clearing; giải phóng giữ chỗ nếu có |
| SBT-24 | Lệnh đã ghi nợ nhưng ngân hàng hưởng trả lại | Ghi nhận tiền hoàn và ghi Có lại theo mã kỳ/lệnh gốc; xử lý phí theo chính sách |
| SBT-25 | Lô có 300 dòng, một dòng sai tài khoản, xử lý từng dòng được hỗ trợ | Từ chối dòng lỗi; các dòng hợp lệ có trạng thái riêng và được xử lý |
| SBT-26 | Tổng số dòng hoặc tổng tiền kiểm soát của tệp không khớp | Từ chối/chờ xác minh lô theo quy tắc; không tự bỏ dòng hoặc sửa tổng |
| SBT-27 | Hai dòng trong cùng lô có cùng người hưởng và số tiền nhưng mã nghĩa vụ riêng | Xử lý độc lập nếu mỗi dòng hợp lệ; không tự loại trùng |
| SBT-28 | Gửi lại cùng tệp lô và cùng mã lô sau timeout | Trả kết quả lô gốc; không tạo lại các dòng đã tiếp nhận |
| SBT-29 | Cùng mã lô nhưng nội dung hoặc tổng tiền thay đổi | Báo xung đột; yêu cầu mã/phiên bản mới theo quy trình |
| SBT-30 | Batch bị gián đoạn sau khi một phần dòng đã ghi nợ/gửi | Chạy tiếp phần chưa xử lý; không tạo lại dòng đã hoàn tất |
| SBT-31 | Kỳ định kỳ thành công 8 triệu VND, phí 5.000 VND thu riêng | Ghi nợ tài khoản nguồn 8.005.000 VND; clearing 8 triệu và phí 5.000 theo sơ đồ |
| SBT-32 | Kỳ chỉ được giữ chỗ 8.005.000 VND | Số dư khả dụng giảm; số dư đã ghi sổ chưa giảm cho đến mốc ghi nợ |
| SBT-33 | Đối soát cuối ngày các kỳ đến hạn | Mỗi kỳ có trạng thái, mã lệnh, số tiền, chủ sở hữu và hạn xử lý nếu còn chờ |
| SBT-34 | Tải cao vào ngày đầu tháng và batch nhiều dòng | p95/p99, thông lượng và tỷ lệ lỗi đạt SLA; số dư/hạn mức không bị vượt hoặc ghi trùng |
| SBT-35 | Kỳ đã ghi nợ nhưng chưa rõ kết quả quyết toán | Tra cứu mã tham chiếu; không sinh kỳ thay thế hoặc hoàn tiền mù |

### Những lỗi nghiệp vụ cần tránh

- Coi chỉ thị định kỳ là một giao dịch duy nhất thay vì tập hợp các kỳ riêng.
- Coi lô đã tiếp nhận là toàn bộ các dòng đã thanh toán.
- Dùng cùng một mã giao dịch cho các kỳ tháng khác nhau.
- Dùng người hưởng + số tiền để xác định trùng mà không xét mã kỳ/nghĩa vụ.
- Tự cộng kỳ bị lỡ vào kỳ tiếp theo khi chưa có ủy quyền.
- Dùng số dư lúc tạo chỉ thị cho các kỳ trong tương lai.
- Không tính các khoản giữ chỗ và lệnh khác khi kiểm tra số dư/hạn mức.
- Tự chuyển một phần khi chỉ thị không cho phép.
- Hủy chỉ thị rồi xóa các lệnh đã ghi nợ/gửi.
- Thay đổi người hưởng/lịch/số tiền trên kỳ đã gửi mà không lưu lịch sử và phê duyệt.
- Gửi lại toàn bộ tệp sau timeout dù một số dòng đã thành công.
- Coi timeout là thất bại hoặc hoàn tiền khi chưa tra cứu trạng thái gốc.
- Đánh dấu cả lô thành công khi còn dòng thất bại hoặc chưa rõ.
- Đánh giá batch chỉ bằng tốc độ mà không đối chiếu số kỳ, số dòng, tổng tiền, phí và clearing.

Lệnh định kỳ và lệnh theo lô chỉ được coi là hoàn tất khi từng kỳ/từng dòng có kết quả được xác định, số tiền ghi nợ và phí khớp với lệnh, trạng thái thanh toán được xác nhận và các khoản chưa rõ có mã tham chiếu cùng chủ sở hữu xử lý. Định danh chỉ thị, kỳ, lệnh và dòng lô phải liên kết để ngân hàng chống gửi trùng một nghĩa vụ mà vẫn thực hiện đầy đủ các kỳ và khoản thanh toán hợp lệ khác nhau.
