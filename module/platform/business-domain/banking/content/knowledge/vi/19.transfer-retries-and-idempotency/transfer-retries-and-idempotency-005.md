# Cùng mã tham chiếu nhưng nội dung giao dịch thay đổi

Trong chuyển tiền ngân hàng, mã tham chiếu được dùng để nhận diện một yêu cầu nghiệp vụ xuyên suốt từ lúc tiếp nhận, xác thực, phê duyệt, ghi nợ tài khoản đến khi gửi thanh toán và đối soát. Khi khách hàng hoặc kênh gửi lại cùng một yêu cầu vì timeout, mất kết nối hoặc không nhận được phản hồi, ngân hàng phải nhận diện đó là lần gửi lại của giao dịch gốc nếu mã tham chiếu và nội dung nghiệp vụ không thay đổi.

Nếu cùng mã tham chiếu nhưng số tiền, đồng tiền, tài khoản nguồn, người hưởng, ngân hàng hưởng, mục đích hoặc điều kiện thanh toán thay đổi, đó không còn là lần gửi lại nguyên trạng. Đây là **xung đột nội dung của cùng mã tham chiếu**. Ngân hàng không được ghi đè dữ liệu gốc, âm thầm thực hiện nội dung mới hoặc tạo thêm bút toán ghi nợ dựa trên mã đã được dùng. Cần trả kết quả xung đột, giữ nguyên giao dịch gốc và yêu cầu quy trình sửa/hủy hoặc tạo lệnh mới theo trạng thái hiện tại.

Quy tắc này bảo vệ ba điều cốt lõi:

- Một nghĩa vụ thanh toán chỉ làm giảm số dư tài khoản nguồn và sử dụng hạn mức một lần.
- Hai lệnh hợp lệ, có mã tham chiếu riêng và được phê duyệt riêng, vẫn được thực hiện độc lập dù số tiền và người hưởng giống nhau.
- Khi kết quả giao dịch gốc chưa rõ, ngân hàng phải tra cứu chính giao dịch đó; không dùng nội dung đã sửa để thay thế và không hoàn tiền hoặc ghi nợ lần nữa khi chưa có căn cứ.

## 1. Mã tham chiếu nhận diện điều gì?

Mã tham chiếu là định danh do kênh khách hàng, doanh nghiệp hoặc ngân hàng cấp theo quy tắc đã thống nhất. Phạm vi duy nhất của mã phải được xác định rõ: theo khách hàng, tài khoản, kênh, loại nghiệp vụ hay toàn ngân hàng. Một mã chỉ có ý nghĩa chống trùng khi các bên hiểu cùng một phạm vi và duy trì nó trong suốt vòng đời giao dịch.

Trong chuyển tiền, hồ sơ nên liên kết các mã sau:

| Mã | Ý nghĩa |
|---|---|
| Mã tham chiếu phía khách hàng | Mã khách hàng gửi để nhận diện yêu cầu của mình |
| Mã yêu cầu/ngân hàng | Mã do ngân hàng tạo khi tiếp nhận yêu cầu |
| Mã lệnh thanh toán | Mã của lệnh chuyển tiền cụ thể được chấp nhận xử lý |
| Mã phê duyệt | Liên kết quyết định của người có thẩm quyền với nội dung đã duyệt |
| Mã bút toán | Liên kết ghi nợ, phí, clearing, hoàn trả và điều chỉnh với giao dịch |
| Mã tham chiếu liên ngân hàng | Mã dùng tra cứu trạng thái trên hệ thống thanh toán/ngân hàng nhận |
| Mã tra soát | Mã hồ sơ điều tra khi giao dịch chưa rõ, bị trả lại hoặc có khiếu nại |

Các mã này có quan hệ nhưng không nhất thiết giống nhau. Mã tham chiếu khách hàng không thay thế mã thanh toán liên ngân hàng; mã bút toán cũng không nên được dùng làm mã lệnh gửi ra ngoài. Khi nhận lại yêu cầu, ngân hàng cần tìm đúng giao dịch gốc bằng mã trong phạm vi đã thỏa thuận rồi kiểm tra nội dung và trạng thái.

### Phạm vi duy nhất của mã

Nếu khách hàng A và khách hàng B đều gửi mã PAY-001, không thể kết luận đó là cùng một yêu cầu nếu mã chỉ duy nhất trong phạm vi từng khách hàng. Ngược lại, nếu ngân hàng quy định mã duy nhất trên toàn bộ tài khoản doanh nghiệp/kênh API, việc tái sử dụng mã trong phạm vi đó có thể là xung đột.

Hồ sơ và thỏa thuận kênh cần xác định:

- Bên nào tạo mã và bên nào chịu trách nhiệm bảo đảm mã duy nhất.
- Phạm vi duy nhất của mã.
- Thời gian lưu và tra cứu mã.
- Cách xử lý khi cùng mã được gửi lại sau thời gian dài.
- Quy tắc khi mã đã bị từ chối, hủy hoặc hoàn tất.
- Cách tạo mã mới cho một nghĩa vụ thanh toán mới hoặc một lệnh thay thế.

Không tự giải quyết xung đột bằng cách thêm thời gian, số thứ tự hoặc ký tự vào mã khách hàng gửi rồi coi đó là một giao dịch hợp lệ mới. Nếu cần mã lệnh nội bộ mới, phải duy trì liên kết rõ ràng với mã tham chiếu gốc và quy trình nghiệp vụ.

## 2. Nội dung nghiệp vụ nào phải được so sánh?

Để xác định một yêu cầu có phải retry nguyên trạng hay không, ngân hàng cần so sánh các trường ảnh hưởng đến nghĩa vụ thanh toán, quyền, định tuyến, số tiền bị ghi nợ và số tiền người hưởng nhận.

| Nhóm | Trường cần so sánh | Vì sao quan trọng |
|---|---|---|
| Tài khoản nguồn | Chủ tài khoản, số tài khoản, loại tài khoản | Xác định nơi trích tiền và quyền định đoạt |
| Người ra lệnh | Người lập, người ký, người đại diện/ủy quyền | Xác định quyền và phạm vi phê duyệt |
| Người hưởng | Tên, số tài khoản/IBAN/thẻ/bí danh | Xác định người nhận tiền |
| Ngân hàng hưởng | Mã ngân hàng, BIC/SWIFT, chi nhánh nếu cần | Xác định tuyến nhận |
| Số tiền | Số tiền chuyển, đồng tiền chuyển | Xác định nghĩa vụ và số tiền thanh toán |
| Ngoại hối | Đồng tiền nguồn, tỷ giá, thời điểm chốt, số tiền quy đổi | Xác định số tiền tài khoản nguồn bị ghi nợ |
| Phí | Loại phí, số tiền, cách phân bổ OUR/SHA/BEN nếu hỗ trợ | Ảnh hưởng tổng ghi nợ và số tiền người hưởng nhận |
| Nội dung | Mục đích, hóa đơn, hợp đồng, kỳ nghĩa vụ, nội dung chuyển tiền | Xác định bản chất và căn cứ thanh toán |
| Thời gian | Ngày thực hiện, ngày giá trị, lịch thanh toán | Ảnh hưởng điều kiện và kỳ nghĩa vụ |
| Tuyến | Chuyển nhanh/thường, nội địa/quốc tế, ngân hàng trung gian | Có thể thay đổi phí, thời gian và điều kiện |
| Điều kiện bổ sung | Chứng từ, lựa chọn nhận tiền, điều kiện phê duyệt | Xác định lệnh có còn trong phạm vi đã duyệt |

### Trường không nhất thiết làm thay đổi nghĩa vụ

Một số dữ liệu phục vụ vận hành có thể thay đổi khi gửi lại mà không làm thay đổi nội dung nghiệp vụ, ví dụ thời điểm gửi lại, số lần thử, mã phiên kết nối hoặc mã theo dõi của kênh. Các trường này không được dùng để biến một yêu cầu đã thực hiện thành yêu cầu mới.

Tuy nhiên, không phải mọi trường được gọi là metadata đều vô hại. Thay đổi kênh có thể làm thay đổi quyền, phí, hạn mức hoặc phương thức xác thực. Thay đổi ngày giá trị, lựa chọn phí hay tỷ giá có thể làm thay đổi nghĩa vụ tài chính. Ngân hàng phải xác định rõ trường nào là dữ liệu vận hành và trường nào là điều kiện giao dịch.

### So sánh theo dữ liệu đã được khách hàng xác nhận

Ngân hàng nên lưu bản nội dung đã được xác nhận tại thời điểm chấp nhận, gồm:

- Giá trị gốc của từng trường nghiệp vụ.
- Đồng tiền và độ chính xác số tiền.
- Phiên bản thông tin người hưởng.
- Báo giá/tỷ giá và thời điểm hiệu lực nếu có.
- Phí và lựa chọn phân bổ phí.
- Mục đích, chứng từ và kỳ nghĩa vụ.
- Người lập/ký/duyệt và thời điểm xác thực.

Khi nhận lại cùng mã, so sánh với bản đã lưu. Không so sánh với hồ sơ người hưởng hiện tại hoặc biểu phí hiện tại nếu chúng đã thay đổi sau lần gửi gốc.

## 3. Phân loại kết quả khi cùng mã được gửi lại

| Mã tham chiếu | Nội dung gửi lại | Trạng thái giao dịch gốc | Kết luận nghiệp vụ | Hành động |
|---|---|---|---|---|
| Cùng | Không đổi | Bất kỳ trạng thái đã có | Retry cùng yêu cầu | Trả trạng thái/kết quả gốc; không tạo bút toán mới |
| Cùng | Có thay đổi trường nghiệp vụ | Chưa ghi nợ, đang chờ duyệt | Xung đột nội dung | Từ chối nội dung gửi lại; hướng dẫn sửa/hủy theo quy trình |
| Cùng | Có thay đổi trường nghiệp vụ | Đã giữ chỗ hoặc ghi nợ | Xung đột có rủi ro tài chính | Giữ nguyên lệnh gốc; không ghi nợ/giữ chỗ thêm; tra soát nếu trạng thái chưa rõ |
| Cùng | Có thay đổi trường nghiệp vụ | Đã gửi/đang quyết toán | Không được sửa lệnh đã gửi | Trả xung đột; chỉ xử lý yêu cầu hủy/thu hồi theo tuyến |
| Cùng | Có thay đổi trường nghiệp vụ | Đã thành công | Mã đã được sử dụng cho giao dịch hoàn tất | Từ chối tái sử dụng mã; yêu cầu mã mới cho nghĩa vụ mới |
| Cùng | Có thay đổi trường nghiệp vụ | Đã từ chối cuối cùng | Mã vẫn gắn với yêu cầu đã kết thúc | Không ghi đè lịch sử; yêu cầu lệnh mới với mã mới nếu khách hàng muốn gửi lại sau khi sửa |
| Cùng | Có thay đổi trường nghiệp vụ | Đã trả lại/hoàn tiền | Giao dịch gốc đã có kết quả trả lại | Giữ hồ sơ gốc; lệnh mới phải có mã mới và kiểm tra lại điều kiện |

**Cùng mã + cùng nội dung** là trường hợp duy nhất được coi là retry nguyên trạng. Cùng mã nhưng thay đổi một trường ảnh hưởng nghĩa vụ phải được xử lý như xung đột hoặc quy trình sửa đổi có kiểm soát, không phải retry.

### Không so sánh chỉ bằng số tiền

Hai lệnh có cùng số tiền 10 triệu đồng nhưng khác người hưởng là hai nghĩa vụ khác nhau. Hai lệnh có cùng người hưởng nhưng khác hóa đơn hoặc kỳ thanh toán cũng có thể là hai nghĩa vụ riêng. Ngược lại, cùng mã tham chiếu với số tiền khác dù người hưởng không đổi vẫn là xung đột với yêu cầu gốc.

Không được suy ra trùng lệnh chỉ từ tổ hợp số tiền + người hưởng + thời gian gần nhau. Mã tham chiếu và căn cứ nghĩa vụ phải được dùng cùng nhau.

## 4. Những thay đổi thường gặp và cách xử lý

| Trường bị thay đổi | Ví dụ | Kết luận |
|---|---|---|
| Số tiền | Lần đầu 10 triệu, lần sau 12 triệu | Xung đột; không dùng mã cũ để ghi nợ 12 triệu |
| Đồng tiền | Lần đầu VND, lần sau USD | Xung đột; cần lệnh mới, báo giá và phê duyệt mới |
| Tài khoản nguồn | Từ tài khoản thanh toán A sang B | Xung đột; thay đổi nơi trích tiền và quyền |
| Người hưởng | Từ Công ty A sang Công ty B | Xung đột trọng yếu; không gửi theo người hưởng mới |
| Số tài khoản hưởng | Cùng tên nhưng số tài khoản khác | Xung đột; có thể chuyển đến chủ thể khác |
| Ngân hàng hưởng | Thay đổi mã ngân hàng/BIC | Xung đột định tuyến; không tự chuyển tuyến |
| Phí | OUR đổi thành SHA hoặc BEN | Xung đột điều kiện tài chính; phải xác nhận lại |
| Tỷ giá | Báo giá cũ đổi sang tỷ giá mới | Xung đột số tiền nguồn; cần báo giá và xác nhận lại |
| Ngày giá trị | Từ ngày hôm nay sang ngày khác | Xung đột thời điểm nghĩa vụ |
| Mục đích/nội dung | Từ thanh toán hóa đơn A sang hóa đơn B | Xung đột căn cứ thanh toán và có thể cả kiểm soát |
| Chứng từ | Thay hóa đơn hoặc hợp đồng đính kèm | Cần đánh giá lại mục đích và phê duyệt |
| Người ký | Đổi người ký hoặc người duyệt | Phải xác minh quyền; không dùng phê duyệt cũ cho nội dung mới |

### Thay đổi chỉ ở cách trình bày

Một số thay đổi có thể chỉ là định dạng, chẳng hạn khoảng trắng thừa trong nội dung tham chiếu hoặc chữ hoa/chữ thường của trường không phân biệt hoa thường theo chuẩn dữ liệu. Ngân hàng có thể chuẩn hóa trước khi so sánh nếu quy tắc đã được công bố và không làm thay đổi ý nghĩa.

Không tự chuẩn hóa:

- Số tài khoản bằng cách bỏ chữ số 0 ở đầu.
- Số tiền bằng cách đổi dấu thập phân hoặc làm tròn.
- Đồng tiền bằng cách suy đoán từ quốc gia.
- Tên người hưởng bằng cách thay bằng tên gần giống.
- Mã ngân hàng bằng cách tự ánh xạ sang ngân hàng khác.

Mọi phép chuẩn hóa phải có quy tắc xác định, áp dụng nhất quán và lưu được giá trị gốc. Nếu không chắc thay đổi có làm đổi nghĩa vụ hay không, xử lý là xung đột để kiểm tra, không tự coi là tương đương.

## 5. Vì sao không được ghi đè giao dịch gốc?

Khi một mã đã được tiếp nhận, ngân hàng có thể đã thực hiện một hoặc nhiều hành động:

- Xác thực người lập/ký và kiểm tra quyền.
- Phê duyệt số tiền, người hưởng và mục đích.
- Giữ chỗ số dư khả dụng.
- Ghi nợ tài khoản nguồn.
- Thu phí hoặc chốt tỷ giá.
- Ghi nhận khoản phải trả/clearing.
- Gửi thông điệp sang hệ thống thanh toán.
- Nhận xác nhận hoặc thông điệp trả lại.

Nếu nội dung bị ghi đè, các bằng chứng phê duyệt và bút toán sẽ không còn phản ánh giao dịch thực tế. Ví dụ, người duyệt đã chấp thuận chuyển 10 triệu đồng cho nhà cung cấp A. Nếu cùng mã được gửi lại với 15 triệu đồng cho nhà cung cấp B và ngân hàng ghi đè nội dung, quyết định phê duyệt cũ bị áp dụng sai đối tượng và sai số tiền.

Do đó:

- Bản nội dung gốc phải bất biến sau khi được chấp nhận.
- Nội dung gửi lại khác phải được lưu thành sự kiện xung đột, không thay bản gốc.
- Số dư, khoản giữ chỗ, phí và hạn mức chỉ bị tác động bởi giao dịch được chấp nhận hợp lệ.
- Mọi sửa đổi phải có quy trình, người yêu cầu, người duyệt, thời điểm hiệu lực và liên kết với giao dịch gốc.

## 6. Xử lý theo trạng thái giao dịch gốc

### Chưa được chấp nhận hoặc đang chờ phê duyệt

Nếu yêu cầu gốc mới ở trạng thái nháp/chờ xác thực/chờ duyệt, nội dung gửi lại khác vẫn không được ghi đè cùng mã. Ngân hàng cần trả thông báo xung đột và hướng dẫn khách hàng:

- Hủy yêu cầu cũ nếu khách hàng không còn muốn thực hiện.
- Tạo yêu cầu mới với mã mới và nội dung đúng.
- Hoặc sử dụng chức năng sửa đổi chính thức nếu sản phẩm cho phép, giao dịch chưa tạo nghĩa vụ tài chính và quy trình yêu cầu phê duyệt lại.

Nếu thay đổi được thực hiện qua chức năng sửa đổi hợp lệ, cần lưu phiên bản trước/sau. Phê duyệt phải gắn với phiên bản cuối cùng, không giữ phê duyệt của nội dung cũ.

### Đã giữ chỗ nhưng chưa ghi nợ

Nếu giao dịch gốc đã giữ chỗ, yêu cầu thay đổi có thể ảnh hưởng số tiền giữ và số dư khả dụng. Ngân hàng không được giữ thêm tiền theo nội dung mới trong khi khoản giữ cũ vẫn còn.

Nếu khách hàng yêu cầu sửa/hủy và sản phẩm cho phép:

1. Xác định lệnh gốc chưa ghi nợ/chưa gửi.
2. Kiểm tra quyền sửa/hủy và phê duyệt cần thiết.
3. Giải phóng khoản giữ chỗ cũ theo trạng thái.
4. Tạo lệnh mới hoặc phiên bản mới có mã tham chiếu phù hợp.
5. Kiểm tra lại số dư, hạn mức, phí và quyền trước khi giữ chỗ mới.

Không thay đổi số tiền giữ chỗ mà không lưu dấu vết. Nếu khoản giữ chỗ chưa được giải phóng, lệnh mới phải tính khoản đó vào số dư khả dụng.

### Đã ghi nợ nhưng chưa gửi

Nếu ngân hàng đã ghi nợ tài khoản nguồn nhưng chưa gửi thông điệp thanh toán, cần xác định có thể hủy giao dịch theo quy trình hay không. Nếu hủy hợp lệ, phải tạo bút toán hoàn/đảo có tham chiếu và giải phóng các nghĩa vụ liên quan. Sau đó, lệnh mới phải được tạo với mã mới, kiểm tra lại quyền và phê duyệt.

Không dùng nội dung gửi lại khác để sửa lệnh đã ghi nợ vì số tiền và người hưởng đã được ghi nhận trong sổ. Nếu không chắc lệnh đã được gửi hay chưa, phải tra cứu trước khi hủy hoặc hoàn.

### Đã gửi và đang chờ phản hồi

Khi thông điệp đã gửi sang hệ thống thanh toán, ngân hàng chuyển không thể tự sửa người hưởng, số tiền hoặc đồng tiền trong thông điệp cũ. Nội dung gửi lại khác cùng mã phải bị từ chối xung đột.

Nếu khách hàng muốn thay đổi, tiếp nhận yêu cầu hủy/thu hồi theo tuyến. Khả năng hủy phụ thuộc trạng thái quyết toán và quy tắc ngân hàng hưởng. Chỉ sau khi lệnh cũ có kết quả cuối cùng và tiền đã được hoàn/giải phóng theo căn cứ mới xem xét tạo lệnh thay thế.

### Đã thành công

Nếu giao dịch gốc đã thành công, cùng mã với nội dung thay đổi phải luôn bị từ chối sử dụng lại. Ngân hàng trả kết quả gốc và thông báo mã đã được dùng. Nếu khách hàng có nghĩa vụ mới, phải tạo mã mới và phê duyệt riêng.

Không hoàn tiền giao dịch gốc chỉ vì khách hàng gửi lại cùng mã với người hưởng hoặc số tiền khác. Muốn thu hồi giao dịch đã thành công cần yêu cầu thu hồi riêng và căn cứ theo quy định thanh toán.

### Đã từ chối hoặc trả lại

Nếu lệnh đã bị từ chối cuối cùng hoặc trả lại, mã cũ vẫn gắn với lịch sử đó. Khi khách hàng sửa dữ liệu và muốn gửi lại, ngân hàng cần tạo lệnh mới, mã mới và thực hiện lại kiểm tra. Nếu trả lại đã phát sinh tiền hoàn, phải đối chiếu số tiền thực về, phí và chênh lệch ngoại hối trước khi chấp nhận lệnh mới.

Không tái sử dụng mã cũ với nội dung mới chỉ vì giao dịch trước không thành công. Điều đó sẽ làm mất khả năng phân biệt lần thanh toán cũ với lệnh thay thế.

## 7. Sửa đổi hợp lệ khác với xung đột nội dung

Không phải mọi thay đổi đều bị cấm. Một số sản phẩm có chức năng sửa lệnh trước khi ghi nợ hoặc trước khi gửi. Tuy nhiên, sửa đổi phải là một quy trình nghiệp vụ được xác thực, có dấu vết và có phê duyệt tương ứng.

| Tiêu chí | Retry nguyên trạng | Sửa đổi hợp lệ | Xung đột cùng mã |
|---|---|---|---|
| Mục đích | Gửi lại cùng yêu cầu do chưa nhận được phản hồi | Khách hàng chủ động thay đổi lệnh qua chức năng được phép | Nội dung gửi lại khác bản đã gắn với mã |
| Mã tham chiếu | Giữ nguyên | Có thể giữ mã gốc kèm phiên bản sửa đổi hoặc tạo mã mới theo quy tắc sản phẩm | Cùng mã nhưng nội dung bị thay đổi ngoài quy trình |
| Nội dung | Không đổi các trường nghiệp vụ | Thay đổi được xác nhận và lưu lịch sử | Khác nhưng không có yêu cầu sửa đổi hợp lệ |
| Phê duyệt | Dùng kết quả phê duyệt gốc nếu còn hiệu lực | Đánh giá và phê duyệt lại phần thay đổi | Không được dùng phê duyệt gốc cho nội dung mới |
| Bút toán | Không phát sinh lần hai | Điều chỉnh/giữ chỗ/ghi sổ theo quy trình | Không phát sinh bút toán mới |
| Kết quả | Trả trạng thái giao dịch gốc | Tạo phiên bản/lệnh mới có liên kết | Từ chối và trả thông tin xung đột |

### Điều kiện tối thiểu để sửa đổi

Một sửa đổi chỉ được coi là hợp lệ khi:

- Lệnh chưa ở trạng thái không thể sửa theo tuyến.
- Người yêu cầu có quyền sửa hoặc hủy.
- Nội dung trước và sau được lưu đầy đủ.
- Các trường thay đổi được kiểm tra lại, gồm người hưởng, số tiền, đồng tiền, phí, tỷ giá và mục đích.
- Phê duyệt cũ được đánh giá còn hiệu lực hay phải phê duyệt lại.
- Khoản giữ chỗ/bút toán cũ được điều chỉnh đúng trước khi tạo nghĩa vụ mới.
- Có mã phiên bản hoặc mã lệnh thay thế để đối soát.

Nếu sản phẩm không hỗ trợ sửa đổi, khách hàng phải hủy lệnh cũ (nếu có thể) và tạo lệnh mới. Không giả lập sửa đổi bằng cách gửi payload mới cùng mã tham chiếu.

## 8. Tác động đến số dư và bút toán

Quy tắc chống xung đột phải được phản ánh rõ trong số dư tài khoản nguồn, phí, tài khoản phải trả/clearing và khoản hoàn.

### Ví dụ: cùng mã, số tiền thay đổi

Giả sử tài khoản nguồn có 50.000.000 VND. Khách hàng gửi yêu cầu mã TRF-2026-008 chuyển 10.000.000 VND cho Công ty An Phát. Ngân hàng chấp nhận, ghi nợ và gửi lệnh. Sau đó khách hàng gửi lại cùng mã nhưng số tiền đổi thành 12.000.000 VND.

Kết quả đúng:

- Giao dịch gốc giữ số tiền 10.000.000 VND và người hưởng Công ty An Phát.
- Yêu cầu thứ hai được trả xung đột vì cùng mã nhưng số tiền khác.
- Không ghi nợ thêm 12.000.000 VND.
- Không thay đổi người hưởng hoặc số tiền của giao dịch gốc.
- Số dư đã ghi sổ vẫn phản ánh đúng một lần ghi nợ 10.000.000 VND (cộng phí nếu có).
- Nếu lệnh gốc chưa rõ kết quả, tiếp tục tra cứu lệnh 10.000.000 VND theo mã ban đầu.

Giả sử không có phí và lệnh được ghi nợ ngay khi chấp nhận:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán của khách hàng | Nợ | 10.000.000 VND |
| Phải trả thanh toán/clearing | Có | 10.000.000 VND |

Số dư đã ghi sổ giảm từ 50.000.000 xuống 40.000.000 VND. Payload thứ hai không tạo bút toán.

### Ví dụ: cùng mã, người hưởng thay đổi

Lệnh gốc chuyển 7.000.000 VND cho Công ty Minh Long. Yêu cầu gửi lại cùng mã nhưng đổi tài khoản nhận sang cá nhân khác. Ngân hàng phải trả xung đột, kể cả số tiền không đổi. Thay người hưởng là thay đổi trọng yếu về đích thanh toán và có thể làm thay đổi mục đích, sàng lọc, quyền nhận tiền và phê duyệt.

Không được ghi nợ lần hai, không được chuyển tiền cho người hưởng mới và không sửa bản ghi gốc. Nếu lệnh gốc chưa gửi, khách hàng có thể yêu cầu hủy/sửa theo quy trình; nếu đã gửi, phải tra cứu khả năng hủy/thu hồi.

### Ví dụ: hai lệnh hợp lệ cùng số tiền

Khách hàng có số dư 50.000.000 VND và tạo hai lệnh:

- Mã TRF-A: 10.000.000 VND cho Công ty An Phát, thanh toán hóa đơn A.
- Mã TRF-B: 10.000.000 VND cho Công ty An Phát, thanh toán hóa đơn B.

Hai lệnh có mã riêng, căn cứ riêng và phê duyệt riêng. Nếu đủ số dư, hạn mức và điều kiện, ngân hàng có thể ghi nợ tổng 20.000.000 VND. Số dư còn 30.000.000 VND. Không loại bỏ lệnh thứ hai chỉ vì cùng người hưởng và số tiền.

### Phí và tỷ giá

Nếu lệnh gốc đã thu phí hoặc chốt tỷ giá, retry nguyên trạng không được thu phí/chốt tỷ giá lần hai. Nếu nội dung gửi lại thay đổi lựa chọn phí, đồng tiền hoặc tỷ giá, đó là xung đột. Một lệnh mới chỉ được chấp nhận sau khi khách hàng xác nhận báo giá và phí mới.

Với giao dịch ngoại tệ, bút toán phải theo số tiền và tỷ giá đã chốt ở giao dịch gốc. Không tính lại số tiền nguồn theo tỷ giá hiện tại chỉ vì khách hàng gửi lại cùng mã. Nếu lệnh cũ bị hủy hợp lệ và hoàn tiền, chênh lệch tỷ giá và phí phải được xử lý theo chính sách, sau đó lệnh mới được báo giá và xác nhận lại.

## 9. Tác động đến hạn mức và quyền phê duyệt

Một payload xung đột không được làm tăng hạn mức đã sử dụng hoặc tạo thêm yêu cầu phê duyệt như một giao dịch hợp lệ. Tuy nhiên, nếu lệnh gốc đã giữ chỗ hoặc ghi nợ, khoản đó vẫn phải được tính vào số dư và hạn mức theo chính sách.

### Hạn mức

Ngân hàng cần phân biệt:

- Hạn mức theo từng lệnh.
- Hạn mức tổng trong ngày/kỳ.
- Hạn mức theo tài khoản nguồn/khách hàng.
- Hạn mức theo người ký hoặc nhóm phê duyệt.
- Hạn mức theo đồng tiền, thị trường hoặc tuyến.
- Hạn mức theo người hưởng hoặc mục đích nếu có.

Khi nhận cùng mã với nội dung thay đổi:

- Không cộng thêm số tiền mới vào tổng giao dịch hợp lệ.
- Không giải phóng khoản giữ chỗ của lệnh gốc chỉ vì payload mới bị xung đột.
- Không giảm hạn mức đã sử dụng của lệnh gốc khi chưa có kết quả hủy/hoàn.
- Ghi nhận xung đột để tra cứu nhưng không tính là lệnh thanh toán thứ hai.

Nếu khách hàng tạo mã mới cho một lệnh độc lập, lệnh mới phải được kiểm tra hạn mức trên tổng nghĩa vụ hiện tại, gồm lệnh gốc đã ghi nợ/giữ chỗ và các lệnh khác.

### Quyền phê duyệt

Phê duyệt gắn với nội dung đã được duyệt. Nếu số tiền, người hưởng, đồng tiền, mục đích hoặc tài khoản nguồn thay đổi, phê duyệt cũ không tự động bao phủ nội dung mới.

Ví dụ, người ký doanh nghiệp có hạn mức 100 triệu đồng và đã duyệt lệnh 80 triệu đồng cho nhà cung cấp A. Payload cùng mã đổi thành 95 triệu đồng cho nhà cung cấp B. Ngân hàng phải báo xung đột; không coi phê duyệt 80 triệu đồng là phê duyệt cho 95 triệu đồng hoặc cho nhà cung cấp B.

Nếu khách hàng muốn sửa lệnh trước khi gửi, cần xác thực quyền sửa, kiểm tra lại ma trận ký và lấy phê duyệt cho nội dung cuối cùng. Nếu người ký không đủ quyền, lệnh mới phải chờ cấp phê duyệt phù hợp.

## 10. Quy trình xử lý xung đột cùng mã tham chiếu

Khi nhận yêu cầu có mã đã tồn tại nhưng nội dung khác, quy trình nghiệp vụ nên diễn ra như sau:

1. Tra cứu mã tham chiếu trong đúng phạm vi khách hàng/kênh/loại nghiệp vụ.
2. Lấy bản nội dung gốc đã được tiếp nhận và trạng thái hiện tại.
3. So sánh các trường nghiệp vụ ảnh hưởng số tiền, người hưởng, quyền, phí, tỷ giá, mục đích và tuyến.
4. Xác định trường nào khác và mức độ ảnh hưởng.
5. Đánh dấu yêu cầu đến sau là xung đột; không thay đổi bản gốc.
6. Trả thông báo có mã tham chiếu, trạng thái gốc và trường xung đột trong phạm vi được phép tiết lộ.
7. Nếu khách hàng muốn thay đổi, hướng dẫn quy trình sửa/hủy hoặc tạo mã mới theo trạng thái.
8. Nếu giao dịch gốc đã ghi nợ/gửi hoặc chưa rõ kết quả, chuyển tra soát theo mã gốc.
9. Lưu nhật ký xung đột, thời điểm, kênh, trường khác biệt và người xử lý.

### Thông tin phản hồi cho khách hàng

Phản hồi cần đủ để khách hàng hiểu:

- Mã tham chiếu đã được sử dụng.
- Giao dịch gốc đang ở trạng thái nào.
- Yêu cầu gửi lại có trường nghiệp vụ khác với giao dịch gốc.
- Ngân hàng chưa thực hiện nội dung thay đổi bằng mã đó.
- Khách hàng cần dùng quy trình sửa/hủy hoặc tạo mã mới như thế nào.

Không tiết lộ dữ liệu nhạy cảm của người hưởng hoặc nội dung kiểm soát nội bộ vượt quá phạm vi cho phép. Không chỉ trả lỗi chung duplicate nếu khách hàng cần biết cách xử lý; cần chỉ rõ mã đã tồn tại và yêu cầu liên hệ/điều chỉnh theo kênh hợp lệ.

## 11. Các trường hợp cần phân biệt kỹ

### Cùng mã, cùng nội dung, khác thời điểm gửi

Đây là retry nguyên trạng. Trả trạng thái giao dịch gốc: đang chờ, thành công, thất bại hoặc trả lại. Không tạo giao dịch, bút toán, phí hoặc hạn mức mới.

### Cùng mã, thay đổi nội dung mô tả nhưng không đổi nghĩa vụ

Nếu thay đổi chỉ là ký tự trình bày không làm đổi nghĩa vụ và có quy tắc chuẩn hóa được phê duyệt, ngân hàng có thể coi là tương đương. Nếu nội dung mô tả là căn cứ hóa đơn, kỳ thanh toán hoặc mục đích, phải coi thay đổi là trọng yếu và xử lý xung đột.

### Cùng mã, thay đổi trường tùy chọn

Trường tùy chọn như ghi chú cho người nhận có thể vẫn quan trọng nếu người hưởng dùng nó để đối chiếu hóa đơn. Chính sách cần phân loại trường tùy chọn nào được phép thay đổi, ở trạng thái nào và có cần phê duyệt lại không. Không mặc định trường không bắt buộc là trường không ảnh hưởng nghiệp vụ.

### Cùng mã, nội dung giống nhưng người ký khác

Nếu người ký khác nhưng nội dung lệnh không đổi, phải kiểm tra xem đây là retry từ kênh khác hay một lần xác thực mới. Nếu lệnh đã được chấp nhận và phê duyệt, không tạo thêm giao dịch. Nếu phê duyệt cũ chưa hoàn tất, người ký mới phải được xác thực và quyền được đánh giá theo quy trình. Mã tham chiếu không được dùng để bỏ qua kiểm soát chữ ký.

### Cùng mã, nội dung khác sau khi lệnh đã bị từ chối

Từ chối cuối cùng không biến mã cũ thành mã trống. Nếu khách hàng sửa tài khoản nhận hoặc số tiền, phải tạo yêu cầu mới với mã mới và thực hiện kiểm tra lại. Nếu ngân hàng cho phép sửa trong cùng hồ sơ, phải dùng chức năng sửa đổi có phiên bản và lưu trạng thái từ chối trước đó.

### Hai lệnh riêng nhưng cùng tham chiếu hóa đơn

Một hóa đơn có thể được thanh toán nhiều đợt. Hai lệnh có mã riêng có thể hợp lệ nếu hợp đồng cho phép trả theo đợt, mỗi đợt có số tiền và kỳ đến hạn rõ ràng, tổng đã trả không vượt nghĩa vụ. Ngược lại, dùng cùng hóa đơn để thanh toán toàn bộ số tiền hai lần có thể là trùng nghĩa vụ dù mã tham chiếu ngân hàng khác nhau. Kiểm soát chống trùng không thay thế kiểm tra nghĩa vụ kinh tế.

## 12. Tải cao và nhiều yêu cầu đồng thời

Trong giờ cao điểm, khách hàng có thể gửi lại cùng mã nhiều lần trong khi một lệnh khác cũng đang được tạo trên cùng tài khoản. Ngân hàng phải phân biệt các trường hợp theo mã và nội dung, đồng thời kiểm tra tổng số dư/hạn mức trên tài khoản nguồn.

Các yêu cầu nghiệp vụ:

- Một mã tham chiếu trong đúng phạm vi chỉ gắn với một bản nội dung giao dịch đã được tiếp nhận.
- Cùng mã và cùng nội dung trả về cùng một trạng thái/kết quả nghiệp vụ.
- Cùng mã và nội dung khác phải trả xung đột; không tạo thêm giữ chỗ, ghi nợ, phí hoặc lệnh thanh toán.
- Hai mã khác nhau được đánh giá là hai yêu cầu độc lập, kể cả khi cùng người hưởng/số tiền.
- Tổng số tiền của các lệnh độc lập phải được kiểm tra trên số dư khả dụng và hạn mức cập nhật mới nhất.
- Lệnh đã giữ chỗ/ghi nợ nhưng chưa rõ kết quả vẫn được tính vào số dư/hạn mức theo chính sách.
- Thay đổi nội dung sau khi phê duyệt phải được phê duyệt lại; không để nhiều yêu cầu cùng mã tạo ra hai quyết định khác nhau.
- Mọi lần gửi lại phải có liên kết đến mã yêu cầu gốc và không tạo thêm phí, tỷ giá hoặc bút toán.

### Ví dụ nhiều yêu cầu đồng thời

Tài khoản có số dư khả dụng 30 triệu đồng. Hai yêu cầu độc lập có mã khác nhau:

- Lệnh A: 20 triệu đồng, người hưởng X.
- Lệnh B: 15 triệu đồng, người hưởng Y.

Ngân hàng phải kiểm tra tổng 35 triệu đồng và chỉ chấp nhận theo thứ tự/quy tắc nếu đủ số dư hoặc hạn mức thấu chi. Không thể để cả hai lệnh cùng đọc số dư 30 triệu đồng rồi ghi nợ tổng 35 triệu.

Nếu trong lúc đó lệnh A được gửi lại cùng mã nhưng số tiền đổi từ 20 lên 25 triệu đồng, yêu cầu gửi lại phải bị từ chối xung đột. Nó không phải lệnh C và không được tính thêm vào hạn mức như giao dịch mới; lệnh A gốc vẫn chiếm 20 triệu đồng theo trạng thái hiện tại.

### Độ trễ và SLA

Đo riêng:

- Thời gian tra cứu mã tham chiếu và lấy trạng thái gốc.
- Thời gian so sánh nội dung và trả kết quả retry/xung đột.
- Thời gian kiểm tra số dư, khoản giữ chỗ và hạn mức cho lệnh mới.
- Thời gian phê duyệt và ghi sổ lệnh độc lập.
- Thời gian gửi thanh toán và nhận kết quả cuối.
- Thời gian đối soát giao dịch chưa rõ kết quả.

SLA nên quy định p95/p99, thông lượng theo kênh và tỷ lệ timeout. Mục tiêu cụ thể phụ thuộc năng lực ngân hàng. Không đánh giá đạt chỉ bằng tốc độ trả phản hồi nếu cùng mã nhưng payload khác vẫn lọt qua và gây ghi nợ trùng.

## 13. Đối soát giao dịch chưa rõ kết quả

Timeout có thể xảy ra trước khi ngân hàng tiếp nhận, sau khi ghi nợ, sau khi gửi thông điệp hoặc sau khi ngân hàng hưởng đã ghi có. Do đó, không thể kết luận thất bại chỉ từ việc khách hàng không nhận được phản hồi.

### Dữ liệu cần tra cứu

| Nguồn | Nội dung |
|---|---|
| Hồ sơ yêu cầu | Mã tham chiếu, bản nội dung gốc, các payload gửi lại và trường khác biệt |
| Xác thực/phê duyệt | Người lập/ký/duyệt, nội dung được duyệt và thời điểm |
| Tài khoản nguồn | Số dư đầu, khoản giữ chỗ, bút toán ghi nợ/hoàn và số dư hiện tại |
| Phí/ngoại hối | Phí đã thu, tỷ giá đã chốt, số tiền nguồn và số tiền thanh toán |
| Sổ cái/clearing | Khoản phải trả, tài khoản trung gian, quyết toán và hoàn trả |
| Hệ thống thanh toán | Mã tham chiếu liên ngân hàng, trạng thái gửi, nhận, quyết toán hoặc trả lại |
| Tra soát | Mã hồ sơ, ngân hàng phản hồi, người xử lý và kết quả |

### Quy trình đối soát

1. Giữ nguyên mã tham chiếu và bản nội dung gốc.
2. Xác định lần xử lý cuối cùng đã đến mốc nào: tiếp nhận, phê duyệt, giữ chỗ, ghi nợ, gửi hay quyết toán.
3. So khớp các bút toán theo mã lệnh gốc; xác định đã có ghi nợ, phí hoặc clearing chưa.
4. Tra cứu trạng thái hệ thống thanh toán bằng mã tham chiếu liên ngân hàng.
5. Nếu thành công, trả kết quả gốc; từ chối payload khác cùng mã.
6. Nếu đang xử lý, tiếp tục tra soát; không tạo lệnh thay thế và không hoàn tiền mù.
7. Nếu thất bại trước ghi nợ, kết thúc lệnh gốc; lệnh mới cần mã mới và kiểm tra lại.
8. Nếu đã ghi nợ và tiền đã quay về, ghi Có lại theo số tiền thực nhận và bút toán hoàn có liên kết.
9. Nếu đã ghi có sai người hưởng, thực hiện tra soát/thu hồi theo quy tắc; không tự ghi nợ tài khoản người nhận.
10. Nếu kết quả vẫn chưa rõ, giữ trạng thái chưa rõ, giao chủ sở hữu và thời hạn xử lý; không tái sử dụng mã với nội dung khác.

### Bảng quyết định theo trạng thái

| Ghi nợ tài khoản nguồn | Thông điệp thanh toán | Kết quả bên ngoài | Hành động |
|---|---|---|---|
| Chưa | Chưa gửi | Chưa có | Có thể kết thúc yêu cầu; lệnh mới cần mã mới |
| Đã giữ chỗ | Chưa gửi | Chưa có | Tra cứu và giải phóng giữ chỗ nếu hủy hợp lệ |
| Đã ghi nợ | Chưa xác định đã gửi | Chưa có | Kiểm tra nhật ký gửi và bút toán; không ghi nợ lại |
| Đã ghi nợ | Đã gửi | Đang xử lý | Giữ trạng thái chờ và tra soát cùng mã |
| Đã ghi nợ | Đã gửi | Thành công | Đóng giao dịch gốc; không thực hiện payload thay đổi |
| Đã ghi nợ | Đã gửi | Bị trả lại, tiền chưa về | Theo dõi khoản hoàn; chưa ghi Có lại nếu chưa có căn cứ |
| Đã ghi nợ | Đã gửi | Tiền đã về | Ghi Có lại theo số tiền thực nhận và quy tắc |

## 14. Ví dụ nghiệp vụ tổng hợp

### Tình huống A: cùng mã, số tiền tăng

Khách hàng gửi mã CORP-INV-2401 để chuyển 80.000.000 VND cho Nhà cung cấp A. Lệnh đã được phê duyệt và ghi nợ. Sau timeout, hệ thống khách hàng gửi lại cùng mã nhưng số tiền là 90.000.000 VND.

Kết quả:

- So sánh phát hiện số tiền khác.
- Trả xung đột; giữ nguyên giao dịch gốc 80 triệu đồng.
- Không ghi nợ thêm 90 triệu đồng.
- Không tự xin thêm hạn mức hoặc dùng phê duyệt 80 triệu cho 90 triệu.
- Tra cứu trạng thái của lệnh 80 triệu theo mã tham chiếu gốc.
- Nếu khách hàng muốn chuyển 90 triệu, phải xử lý lệnh gốc theo trạng thái, tạo mã mới và phê duyệt lại.

### Tình huống B: cùng mã, đổi người hưởng

Lệnh gốc chuyển 25.000.000 VND cho Công ty B. Payload gửi lại cùng mã đổi tài khoản hưởng sang Công ty C nhưng giữ nguyên số tiền và nội dung hóa đơn.

Kết quả:

- Đây là thay đổi người hưởng/tài khoản nhận, không phải retry.
- Không gửi tiền cho Công ty C theo mã gốc.
- Nếu lệnh chưa gửi, khách hàng có thể yêu cầu hủy/sửa theo quy trình; cần xác minh Công ty C có quyền nhận khoản thanh toán và kiểm tra lại chứng từ.
- Nếu lệnh đã gửi, chỉ xử lý yêu cầu hủy/thu hồi theo tuyến.

### Tình huống C: cùng mã, chỉ đổi ghi chú

Lệnh gốc có nội dung “Thanh toán hóa đơn 01/2026”. Payload gửi lại có thêm khoảng trắng cuối chuỗi nhưng mã hóa đơn và nội dung nghĩa vụ không đổi. Nếu quy tắc chuẩn hóa đã cho phép loại bỏ khoảng trắng thừa ở cuối trường ghi chú, có thể coi là cùng nội dung nghiệp vụ. Nếu khách hàng đổi thành “Thanh toán hóa đơn 02/2026”, đó là thay đổi kỳ/nghĩa vụ và phải báo xung đột.

### Tình huống D: hai lệnh hợp lệ cùng người hưởng

Doanh nghiệp cần thanh toán hai hóa đơn riêng, mỗi hóa đơn 12 triệu đồng cho cùng một nhà cung cấp. Hai lệnh có mã tham chiếu riêng, mã hóa đơn riêng và phê duyệt riêng. Ngân hàng phải kiểm tra tổng 24 triệu đồng trên tài khoản nguồn và có thể xử lý cả hai nếu đủ số dư/hạn mức. Không coi lệnh thứ hai là retry chỉ vì người hưởng và số tiền giống nhau.

## 15. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra nhận diện retry, phát hiện xung đột cùng mã, bảo vệ số dư/hạn mức, quyền phê duyệt và đối soát. Phạm vi duy nhất của mã, quy tắc chuẩn hóa, thời điểm ghi nợ và SLA phải được xác định trong thỏa thuận kênh và sản phẩm.

| Mã | Dữ kiện và thao tác | Kết quả cần đạt |
|---|---|---|
| RI-01 | Gửi lần đầu mã tham chiếu mới với nội dung hợp lệ | Tạo một hồ sơ yêu cầu và liên kết mã lệnh nội bộ |
| RI-02 | Gửi lại cùng mã, cùng tài khoản nguồn, người hưởng, số tiền và điều kiện | Trả trạng thái/kết quả gốc; không tạo bút toán mới |
| RI-03 | Cùng mã nhưng số tiền đổi từ 10 lên 12 triệu VND | Báo xung đột; không ghi nợ 12 triệu hoặc ghi đè 10 triệu |
| RI-04 | Cùng mã nhưng đổi đồng tiền VND sang USD | Báo xung đột; không chốt tỷ giá hoặc ghi nợ lần hai |
| RI-05 | Cùng mã nhưng đổi tài khoản nguồn | Báo xung đột; không trích tiền từ tài khoản mới |
| RI-06 | Cùng mã nhưng đổi người hưởng | Báo xung đột; không gửi tiền đến người hưởng mới |
| RI-07 | Cùng mã nhưng đổi số tài khoản/IBAN người hưởng | Báo xung đột; giữ nguyên đích nhận của lệnh gốc |
| RI-08 | Cùng mã nhưng đổi mã ngân hàng/BIC | Báo xung đột định tuyến; không tự chuyển qua ngân hàng khác |
| RI-09 | Cùng mã nhưng đổi lựa chọn phí OUR/SHA/BEN | Báo xung đột điều kiện phí; không tính phí theo nội dung mới |
| RI-10 | Cùng mã nhưng đổi tỷ giá hoặc báo giá đã chốt | Trả kết quả gốc/xung đột; không âm thầm áp dụng tỷ giá mới |
| RI-11 | Cùng mã nhưng đổi ngày giá trị | Báo xung đột nếu ngày giá trị ảnh hưởng nghĩa vụ/tuyến |
| RI-12 | Cùng mã nhưng đổi mục đích hoặc mã hóa đơn | Báo xung đột; yêu cầu kiểm tra lại mục đích/chứng từ |
| RI-13 | Cùng mã nhưng đổi người ký | Không tạo giao dịch mới; kiểm tra quyền xác thực/phê duyệt theo trạng thái |
| RI-14 | Cùng mã, chỉ thay đổi khoảng trắng cuối ghi chú và quy tắc cho phép chuẩn hóa | Coi là tương đương theo quy tắc; lưu dữ liệu gốc và dữ liệu chuẩn hóa |
| RI-15 | Cùng mã, ghi chú đổi từ hóa đơn tháng 1 sang tháng 2 | Báo xung đột vì thay đổi kỳ/nghĩa vụ |
| RI-16 | Giao dịch gốc đang chờ duyệt, payload cùng mã thay số tiền | Không ghi đè; hướng dẫn hủy/sửa đổi hợp lệ và phê duyệt lại |
| RI-17 | Giao dịch gốc đã giữ chỗ, payload cùng mã đổi người hưởng | Không giữ chỗ thêm; giữ nguyên khoản gốc và xử lý sửa/hủy theo quyền |
| RI-18 | Giao dịch gốc đã ghi nợ nhưng chưa gửi, khách hàng yêu cầu sửa | Chỉ sửa qua quy trình hủy/đảo có kiểm soát; không thay payload trực tiếp |
| RI-19 | Giao dịch gốc đã gửi, payload cùng mã đổi số tiền | Báo xung đột; tra cứu/hủy/thu hồi theo tuyến, không sửa thông điệp đã gửi |
| RI-20 | Giao dịch gốc đã thành công, cùng mã được gửi với nội dung khác | Từ chối tái sử dụng mã; trả kết quả gốc |
| RI-21 | Giao dịch gốc đã từ chối cuối, khách hàng sửa số tài khoản | Yêu cầu mã mới hoặc quy trình sửa đổi có phiên bản; kiểm tra lại toàn bộ điều kiện |
| RI-22 | Giao dịch gốc đã trả lại và tiền đã hoàn | Giữ hồ sơ trả lại; lệnh thay thế dùng mã mới và kiểm tra lại phí/tỷ giá |
| RI-23 | Hai mã riêng cùng chuyển 10 triệu VND cho cùng người hưởng | Xử lý như hai nghĩa vụ độc lập nếu đủ số dư, hạn mức và phê duyệt |
| RI-24 | Hai mã riêng cùng người hưởng nhưng hóa đơn khác nhau | Kiểm tra căn cứ từng nghĩa vụ; không gộp hoặc loại trùng chỉ theo người hưởng |
| RI-25 | Cùng mã gửi từ hai phiên/kênh gần như đồng thời với cùng nội dung | Chỉ một giao dịch được tạo; các lần còn lại nhận cùng trạng thái |
| RI-26 | Cùng mã gửi đồng thời với hai payload khác nhau | Một nội dung được tiếp nhận theo quy tắc; nội dung còn lại báo xung đột; không có hai lần ghi nợ |
| RI-27 | Payload xung đột đến sau khi lệnh gốc đã ghi nợ | Không tạo bút toán ghi nợ/clearing/phí mới; số dư phản ánh đúng lệnh gốc |
| RI-28 | Payload xung đột đến khi lệnh gốc chưa rõ kết quả | Giữ nguyên lệnh gốc và tra soát; không hoàn tiền hoặc gửi lệnh mới mù |
| RI-29 | Lệnh gốc đã chốt tỷ giá và thu phí, khách hàng gửi lại cùng nội dung | Không chốt tỷ giá hoặc thu phí lần hai |
| RI-30 | Cùng mã nhưng phạm vi khách hàng/kênh khác theo quy tắc mã | Xử lý theo phạm vi duy nhất đã công bố; không nhầm mã của hai chủ thể |
| RI-31 | Tài khoản nguồn có 30 triệu, hai lệnh độc lập 20 và 15 triệu | Kiểm tra tổng số dư/hạn mức; không chấp nhận cả hai dựa trên cùng số dư cũ |
| RI-32 | Tải cao với retry và lệnh mới đồng thời | p95/p99 đạt SLA; retry không ghi trùng; lệnh mới vẫn được kiểm tra số dư/hạn mức |
| RI-33 | Giao dịch timeout sau khi ghi nợ và gửi đi | Tra cứu cùng mã liên ngân hàng; không gửi lại hoặc hoàn tiền mù |
| RI-34 | Đối soát cuối ngày có cùng mã nhưng payload xung đột | Có bản gốc, payload xung đột, trường khác biệt, trạng thái, chủ sở hữu và hạn xử lý |
| RI-35 | Điều chỉnh/đảo giao dịch gốc theo yêu cầu hủy hợp lệ | Bút toán điều chỉnh có mã gốc, lý do, người duyệt và số tiền/đồng tiền thực tế |

### Những lỗi nghiệp vụ cần tránh

- Coi cùng mã tham chiếu là retry dù số tiền, người hưởng hoặc điều kiện đã thay đổi.
- Ghi đè nội dung giao dịch gốc bằng payload đến sau.
- Dùng phê duyệt cũ cho số tiền, người hưởng, tài khoản nguồn hoặc mục đích mới.
- Ghi nợ, thu phí, chốt tỷ giá hoặc giữ chỗ lần hai khi cùng mã được gửi lại.
- Giải phóng khoản giữ chỗ hoặc hạn mức của lệnh gốc chỉ vì payload mới bị xung đột.
- Coi mọi thay đổi ở trường mô tả là vô hại mà không xem nội dung đó có xác định hóa đơn/kỳ nghĩa vụ hay không.
- Coi hai lệnh có cùng người hưởng và số tiền là trùng dù mã và căn cứ nghĩa vụ riêng.
- Tái sử dụng mã cũ sau khi giao dịch đã thành công, bị từ chối hoặc trả lại.
- Tự sửa lệnh đã gửi thay vì tra cứu khả năng hủy/thu hồi.
- Hoàn tiền khi chưa xác định tiền đã quay về hoặc chưa có căn cứ.
- Đánh giá tải cao chỉ bằng tốc độ phản hồi mà không kiểm tra số dư, hạn mức, phí và clearing.

Cùng mã tham chiếu nhưng nội dung nghiệp vụ khác phải được phát hiện trước khi tạo tác động tài chính mới. Ngân hàng cần giữ nguyên giao dịch gốc, trả trạng thái hoặc thông báo xung đột phù hợp, và chỉ cho phép thay đổi qua quy trình được xác thực, phê duyệt và có dấu vết. Nhờ đó, một lệnh gửi lại không bị ghi nợ hai lần, còn các lệnh độc lập hợp lệ vẫn được thực hiện đầy đủ và đối soát riêng.
