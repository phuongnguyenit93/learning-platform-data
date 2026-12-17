# Dấu hiệu nghiệp vụ dùng để nhận diện cùng một lệnh

Trong chuyển tiền, một lệnh có thể được gửi nhiều lần vì ứng dụng không nhận được phản hồi, kết nối bị gián đoạn hoặc ngân hàng gửi lại thông điệp theo quy tắc của tuyến thanh toán. Nhiều lần truyền không đồng nghĩa với nhiều chỉ thị thanh toán. Ngược lại, hai lệnh có cùng tài khoản nguồn, người nhận và số tiền vẫn có thể là hai yêu cầu hợp lệ nếu khách hàng đã xác nhận hai lần độc lập.

Ngân hàng cần nhận diện **ý định giao dịch của khách hàng** và mã lệnh nghiệp vụ đã được chấp nhận, thay vì chỉ so sánh nội dung hiển thị hoặc số lượng thông điệp. Một lệnh nghiệp vụ có thể có nhiều lần gửi, nhiều thông điệp và nhiều phản hồi, nhưng chỉ được tạo một tác động kinh tế: một lần dành tiền, một lần ghi Nợ, một lần thu phí theo quy tắc và một nghĩa vụ thanh toán. Hai lệnh độc lập có mã và bằng chứng xác nhận riêng có thể tạo hai tác động kinh tế riêng.

Bài học tập trung vào dấu hiệu nghiệp vụ để nhận diện cùng một lệnh chuyển tiền, phân biệt retry với hai lệnh hợp lệ, xử lý dữ liệu cùng mã nhưng khác nội dung, và kiểm soát số dư, phí, bút toán khi có timeout hoặc tải cao. Kiến thức BA cơ bản và kỹ thuật hệ thống chung không phải phạm vi của bài này.

## 1. Phân biệt lệnh nghiệp vụ, lần gửi và thông điệp

Ba khái niệm phải được lưu và đối chiếu riêng:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Lệnh nghiệp vụ (business order) | Một chỉ thị thanh toán độc lập do khách hàng xác nhận và ngân hàng tiếp nhận | Khách hàng xác nhận chuyển 20 triệu đồng cho nhà cung cấp |
| Lần gửi/yêu cầu truyền (attempt) | Một lần kênh hoặc hệ thống gửi lại dữ liệu của lệnh nghiệp vụ | Ứng dụng gửi lại yêu cầu vì lần đầu không nhận phản hồi |
| Thông điệp thanh toán (message) | Bản tin được gửi giữa ngân hàng, hệ thống thanh toán hoặc ngân hàng nhận | Thông điệp chuyển tiền được gửi lại qua tuyến liên ngân hàng |

Một lệnh nghiệp vụ có thể có nhiều attempt và nhiều message. Các attempt/message đó phải liên kết về cùng mã lệnh gốc. Chúng không được tạo thêm một lần ghi Nợ hoặc một khoản phí chỉ vì xuất hiện thêm một bản tin.

Ngân hàng cần phân biệt thêm:

- **Mã yêu cầu của kênh:** do Mobile Banking, Internet Banking, quầy hoặc hệ thống doanh nghiệp tạo.
- **Mã lệnh của ngân hàng:** mã định danh nghiệp vụ được ngân hàng cấp khi tiếp nhận lệnh.
- **Mã thông điệp:** định danh từng bản tin gửi/nhận trên một tuyến.
- **Mã tham chiếu end-to-end:** tham chiếu xuyên suốt giữa các bên nếu tuyến hỗ trợ.
- **Mã quyết toán/bút toán:** tham chiếu ghi sổ và thanh toán giữa các ngân hàng.

Các mã này có quan hệ với nhau nhưng không thay thế cho nhau. Một lệnh có thể có nhiều mã thông điệp; một lô chuyển tiền có thể có mã lô và nhiều mã lệnh con; một lệnh có thể có nhiều bút toán liên quan như ghi Nợ, thu phí, hoàn trả. Muốn nhận diện cùng một lệnh phải truy được về mã lệnh nghiệp vụ gốc.

## 2. Idempotency trong nghiệp vụ chuyển tiền

Idempotency là quy tắc bảo đảm việc gửi lại cùng một yêu cầu nghiệp vụ không làm phát sinh thêm tác động tiền tệ. Nếu ngân hàng đã tiếp nhận hoặc xử lý lệnh, lần gửi lại phải trả về trạng thái/kết quả của lệnh gốc hoặc tiếp tục xử lý phần chưa hoàn tất. Ngân hàng không tạo lệnh mới chỉ vì nhận thêm một lần truyền.

Quy tắc này áp dụng cho toàn bộ tác động nghiệp vụ liên quan:

- Không dành/giữ tiền lần thứ hai cho cùng một lệnh.
- Không ghi Nợ tiền gốc lần thứ hai.
- Không thu phí giao dịch lần thứ hai.
- Không tạo nghĩa vụ clearing/settlement thứ hai.
- Không ghi Có người thụ hưởng lần thứ hai.
- Không phát hành chứng từ như thể có một giao dịch tiền tệ mới.

Idempotency không có nghĩa mọi giao dịch giống nhau đều là một. Hai lệnh riêng có thể cùng số tiền, cùng tài khoản nguồn, cùng người nhận, cùng nội dung và được xác nhận trong khoảng thời gian ngắn. Nếu có hai chỉ thị độc lập hợp lệ, ngân hàng phải xử lý như hai lệnh riêng.

Idempotency cũng không thay thế kiểm soát gian lận, hạn mức, xác thực hay phê duyệt. Một lệnh hợp lệ vẫn phải được kiểm tra số dư và quyền; quy tắc nhận diện retry chỉ ngăn một lệnh bị thực hiện lặp do gửi lại.

## 3. Dấu hiệu nghiệp vụ để nhận diện cùng một lệnh

Không dựa vào một trường đơn lẻ nếu trường đó không được định nghĩa là duy nhất trong phạm vi nghiệp vụ. Ngân hàng cần kết hợp định danh lệnh, bằng chứng xác nhận và nội dung giao dịch.

### 3.1. Định danh lệnh gốc

Các dấu hiệu mạnh nhất thường gồm:

1. Mã lệnh nghiệp vụ do ngân hàng cấp sau khi tiếp nhận.
2. Mã yêu cầu gốc do kênh gửi, được ngân hàng chấp nhận trong một phạm vi duy nhất.
3. Idempotency key đã gắn với lệnh nghiệp vụ và không thay đổi qua các lần retry.
4. Mã tham chiếu end-to-end hoặc mã giao dịch xuyên suốt do tuyến thanh toán quy định.
5. Mã lệnh con trong lô, nếu giao dịch được gửi theo batch.

Nếu cùng mã lệnh gốc được gửi lại, ngân hàng phải tìm lệnh đã lưu và trả về trạng thái hiện tại. Không cấp mã lệnh nghiệp vụ mới cho lần gửi lại.

### 3.2. Bằng chứng chỉ thị và xác nhận của khách hàng

Ngân hàng cần kiểm tra:

- Khách hàng/chủ thể nào đã tạo lệnh.
- Người lập và người phê duyệt theo mandate.
- Kênh, phiên giao dịch và phương thức xác thực.
- Thời điểm khách hàng xác nhận cuối cùng.
- Nội dung được khách hàng xác nhận tại thời điểm đó.
- Lệnh có được chấp nhận trước khi lần gửi lại đến hay không.

Với tài khoản doanh nghiệp, một lần người lập tạo lệnh và hai người có thẩm quyền cùng phê duyệt vẫn chỉ là một lệnh nếu các chữ ký cùng xác nhận một mã lệnh. Nếu người có thẩm quyền tạo một chỉ thị mới sau đó, đó có thể là lệnh thứ hai dù nội dung giống hệt.

### 3.3. Nội dung giao dịch

Đối chiếu các trường có ý nghĩa kinh tế:

| Trường | Vai trò khi nhận diện |
|---|---|
| Chủ tài khoản/tổ chức ra lệnh | Xác định chủ thể có ý định thanh toán |
| Tài khoản nguồn | Xác định nguồn tiền bị ảnh hưởng |
| Người thụ hưởng và tài khoản nhận | Xác định nghĩa vụ thanh toán |
| Ngân hàng nhận/định tuyến | Xác định tuyến thanh toán |
| Số tiền và đồng tiền | Xác định giá trị nghĩa vụ |
| Ngày giá trị/ngày thực hiện | Phân biệt các lần thanh toán theo lịch |
| Nội dung/mục đích thanh toán | Bổ sung bằng chứng về ý định |
| Phí và chỉ dẫn chịu phí | Xác định tổng tác động tài chính |
| Phiên bản lệnh đã xác nhận | Xác định nội dung nào được khách hàng phê duyệt |

Nội dung giao dịch giống nhau là dấu hiệu hỗ trợ, không phải bằng chứng quyết định. Hai hóa đơn định kỳ có thể có cùng người nhận và cùng số tiền nhưng là hai nghĩa vụ khác nhau. Ngược lại, một lệnh retry có thể được truyền với một số trường kỹ thuật thay đổi như thời điểm gửi hoặc mã message mới mà vẫn là cùng lệnh nghiệp vụ.

### 3.4. Dấu vết xử lý và bút toán

Kiểm tra xem mã lệnh gốc đã có:

- Khoản giữ chỗ hoặc số tiền đã dành.
- Bút toán ghi Nợ tài khoản nguồn.
- Bút toán phí/thuế.
- Thông điệp đã gửi tới hệ thống thanh toán.
- Phản hồi chấp nhận/từ chối.
- Bút toán clearing/settlement.
- Bằng chứng ghi Có tài khoản người thụ hưởng hoặc hoàn trả.

Nếu đã có một phần tác động, lần gửi lại phải tiếp tục từ trạng thái của lệnh gốc. Không được khởi tạo lại từ đầu và tạo thêm các tác động đã hoàn tất.

## 4. Thứ tự ưu tiên khi kết luận cùng lệnh hay lệnh riêng

Có thể áp dụng quy tắc quyết định sau:

| Dấu hiệu quan sát | Kết luận nghiệp vụ | Hành động |
|---|---|---|
| Cùng mã lệnh gốc/idempotency key, cùng nội dung đã xác nhận | Cùng một lệnh được gửi lại | Trả trạng thái lệnh gốc; không tạo thêm tác động tiền |
| Cùng mã lệnh gốc nhưng nội dung kinh tế khác | Xung đột dữ liệu hoặc sửa đổi không đúng quy trình | Từ chối lần gửi xung đột, giữ nguyên lệnh gốc và yêu cầu sửa đổi hợp lệ |
| Mã lệnh khác, có hai bằng chứng xác nhận độc lập | Hai lệnh nghiệp vụ riêng | Kiểm tra số dư, hạn mức, quyền và xử lý riêng từng lệnh |
| Mã lệnh khác nhưng không có bằng chứng chỉ thị thứ hai; nội dung gần như giống | Nghi vấn gửi trùng/chưa đủ bằng chứng | Tra cứu lệnh trước, xác minh với kênh/khách hàng theo quy tắc; không tự động gộp hoặc ghi Nợ thêm |
| Cùng số tiền/người nhận nhưng khác ngày thực hiện theo lịch | Có thể là hai lần thanh toán định kỳ riêng | Đối chiếu mã kỳ/lần thực hiện và chỉ thị gốc |
| Cùng lệnh gốc nhưng có mã message mới | Thường là lần truyền lại của cùng lệnh | Liên kết message mới với lệnh gốc; không tạo nghĩa vụ mới |

Thứ tự ưu tiên là: định danh lệnh gốc và bằng chứng xác nhận; sau đó đến nội dung giao dịch; cuối cùng là dấu vết xử lý và bút toán để xác nhận tác động đã xảy ra. Không kết luận hai lệnh là một chỉ vì số tiền, người nhận và thời điểm gần nhau.

## 5. Cùng mã nhưng nội dung khác: không coi là retry hợp lệ

Một mã yêu cầu/idempotency key chỉ được gắn với một nội dung lệnh đã xác nhận trong phạm vi quy định. Nếu cùng mã được gửi lại với số tiền, tài khoản nguồn, người thụ hưởng, đồng tiền, ngày thực hiện hoặc chỉ dẫn phí khác, ngân hàng phải coi đây là xung đột.

Ví dụ:

- Lần đầu: chuyển 20.000.000 VND đến tài khoản B, phí người gửi chịu.
- Lần gửi lại: vẫn dùng mã yêu cầu cũ nhưng đổi người nhận sang tài khoản C.

Đây không phải retry của cùng nội dung. Ngân hàng không được âm thầm ghi đè lệnh gốc hoặc coi nội dung mới là lệnh thứ hai. Cần trả lỗi xung đột và yêu cầu khách hàng tạo yêu cầu sửa đổi theo quy trình hoặc tạo lệnh mới với mã mới sau khi xác nhận lại.

Nếu khách hàng muốn sửa một lệnh đã được chấp nhận, phải xác định trạng thái hiện tại:

- Chưa gửi ra ngoài: có thể sửa theo quy trình và xác thực lại, lưu phiên bản trước/sau.
- Đã gửi nhưng chưa có kết quả cuối: chỉ sửa/hủy nếu tuyến cho phép và có xác nhận.
- Đã quyết toán/đã ghi Có: không sửa nội dung giao dịch gốc; thực hiện recall/hoàn trả hoặc lệnh mới theo quy tắc.

Không được dùng cùng một mã lệnh để đại diện cho hai nội dung kinh tế khác nhau.

## 6. Phân biệt retry với hai lệnh hợp lệ cùng tài khoản nguồn

### 6.1. Gửi lại cùng một lệnh

Khách hàng xác nhận chuyển 15.000.000 VND đến nhà cung cấp. Ứng dụng gửi yêu cầu, ngân hàng tiếp nhận và cấp mã lệnh T-100. Phản hồi về ứng dụng bị timeout; ứng dụng gửi lại cùng mã yêu cầu và nội dung.

Ngân hàng phải truy xuất T-100, trả về trạng thái hiện tại và tiếp tục xử lý nếu lệnh chưa hoàn tất. T-100 chỉ có một khoản giữ, một lần ghi Nợ, một khoản phí theo biểu phí và một nghĩa vụ thanh toán.

### 6.2. Hai lệnh độc lập cùng số tiền và người nhận

Khách hàng xác nhận chuyển 15.000.000 VND cho nhà cung cấp lần thứ nhất với mã T-100. Sau đó khách hàng chủ động tạo và xác nhận một lệnh thứ hai với mã T-101, cùng tài khoản nguồn, người nhận và số tiền.

Nếu cả hai lệnh đáp ứng quyền, hạn mức và số dư, đây là hai lệnh hợp lệ. Tài khoản có thể bị ghi Nợ tổng 30.000.000 VND cộng phí theo biểu phí. Không được tự động gộp T-100 và T-101 thành một lệnh chỉ vì dữ liệu giống nhau.

| Nội dung | Retry T-100 | Hai lệnh T-100 và T-101 |
|---|---|---|
| Chỉ thị khách hàng | Một lần xác nhận | Hai lần xác nhận độc lập |
| Mã lệnh nghiệp vụ | T-100 | T-100 và T-101 |
| Lần gửi | Có thể nhiều lần | Mỗi lệnh có thể cũng được gửi lại |
| Khoản giữ | Một lần | Mỗi lệnh một khoản |
| Ghi Nợ tiền gốc | 15.000.000 VND một lần | Tổng 30.000.000 VND nếu cả hai hoàn tất |
| Phí | Một lần theo T-100 | Theo từng lệnh nếu biểu phí quy định |
| Trạng thái | Một vòng đời | Hai vòng đời độc lập |

### 6.3. Hai lệnh gần giống nhưng thiếu bằng chứng xác nhận thứ hai

Nếu ngân hàng nhận hai yêu cầu có mã khác nhau nhưng chỉ có một bằng chứng khách hàng xác nhận, không nên tự kết luận đó là hai lệnh hợp lệ. Cần kiểm tra lịch sử kênh, thời điểm xác thực, chữ ký, mã giao dịch và trạng thái lệnh đầu. Trong thời gian xác minh, không tạo thêm bút toán hoặc gửi thanh toán cho yêu cầu chưa được chứng minh là chỉ thị độc lập.

## 7. Mã nhận diện và phạm vi duy nhất

Để mã nhận diện có ý nghĩa nghiệp vụ, ngân hàng phải quy định rõ:

- Ai tạo mã: kênh khách hàng, ngân hàng gửi hay hệ thống thanh toán.
- Phạm vi duy nhất: theo khách hàng, tài khoản, tổ chức, kênh, sản phẩm hay dịch vụ.
- Thời điểm mã được gắn với lệnh: khi khách hàng xác nhận hay khi ngân hàng tiếp nhận.
- Một mã có được dùng cho nhiều khoản trong một batch hay không.
- Thời gian ngân hàng phải nhận diện và lưu dấu vết retry.
- Cách xử lý khi mã hết hạn nhưng khách hàng gửi lại một yêu cầu có kết quả cũ chưa rõ.

Không dùng một mã lô làm mã duy nhất cho toàn bộ các lệnh con nếu mỗi lệnh có thể được xử lý độc lập. Với lô chuyển tiền doanh nghiệp, cần có:

- Mã lô để nhận diện lần nộp danh sách.
- Mã dòng/lệnh con cho từng khoản chuyển.
- Mã attempt của lần gửi lại lô hoặc từng dòng.

Nếu doanh nghiệp gửi lại toàn bộ lô vì không nhận được phản hồi, ngân hàng phải nhận diện từng dòng đã xử lý và chỉ tiếp tục phần chưa hoàn tất theo quy tắc. Không ghi Nợ lại các dòng đã hoàn tất.

### 7.1. Chuyển tiền định kỳ

Với lệnh chuyển tiền định kỳ, mã lịch thanh toán không đồng nghĩa với mã lệnh của từng lần thực hiện. Mỗi kỳ đến hạn tạo một lệnh nghiệp vụ riêng; các lần retry của cùng kỳ phải dùng cùng định danh lần thực hiện.

Ví dụ, lịch chuyển 5.000.000 VND vào ngày 25 hằng tháng có mã lịch S-01. Lần thực hiện tháng 3 là S-01/2027-03; lần thực hiện tháng 4 là S-01/2027-04. Retry của lần tháng 3 phải liên kết S-01/2027-03, còn lần tháng 4 là một lệnh mới dù số tiền và người nhận giống nhau.

## 8. Vòng đời lệnh và cách phản hồi khi retry

| Trạng thái lệnh gốc | Ý nghĩa | Xử lý khi nhận retry cùng mã |
|---|---|---|
| Nháp/chưa xác nhận | Chưa có chỉ thị cuối cùng | Không coi là lệnh thanh toán đã được chấp nhận |
| Đã xác nhận, chờ kiểm tra | Có chỉ thị nhưng chưa hoàn tất kiểm tra | Tiếp tục kiểm tra lệnh gốc; không tạo lệnh mới |
| Đã chấp nhận/chờ dành tiền | Ngân hàng đã nhận lệnh hợp lệ | Trả trạng thái chấp nhận; chỉ dành tiền một lần |
| Đã giữ tiền | Số tiền đã được dành | Trả trạng thái giữ tiền; không giữ thêm |
| Đã ghi Nợ | Sổ cái đã ghi Nợ | Trả trạng thái đã ghi Nợ; không ghi Nợ lần nữa |
| Đã gửi thanh toán/đang chờ | Thông điệp đã gửi nhưng chưa có kết quả cuối | Tra cứu cùng mã lệnh; không gửi nghĩa vụ mới |
| Đã quyết toán/đã ghi Có người hưởng | Giao dịch đã hoàn tất theo bằng chứng cuối | Trả kết quả hoàn tất của lệnh gốc |
| Bị từ chối cuối cùng | Lệnh đã kết thúc với lý do từ chối | Trả lại kết quả từ chối; không tự hồi sinh cùng mã |
| Đã hủy hợp lệ | Lệnh đã được hủy theo quy tắc | Trả trạng thái hủy; lệnh mới cần mã và xác nhận mới |
| Đang hoàn trả/đã hoàn trả | Giao dịch gốc được hoàn theo một sự kiện liên kết | Trả trạng thái hoàn trả; không ghi Nợ hoặc gửi lại lệnh gốc |
| Chưa rõ kết quả | Chưa đủ bằng chứng để kết luận | Tra cứu lệnh gốc và đối soát; không tạo lệnh mới |

Retry không làm thay đổi trạng thái lệnh gốc. Một lệnh đã bị từ chối cuối cùng không được biến thành lệnh mới chỉ vì khách hàng gửi lại cùng mã. Nếu khách hàng muốn thử lại sau khi sửa thông tin hoặc điều kiện, phải tạo lệnh mới hoặc sửa đổi theo quy trình được phép.

## 9. Tác động đến số dư, khoản giữ và phí

### 9.1. Retry trước khi ghi Nợ

Nếu lệnh đã được chấp nhận và giữ chỗ 15.005.000 VND (gồm 15 triệu tiền chuyển và 5.000 VND phí) nhưng phản hồi timeout, retry phải truy xuất khoản giữ cũ. Số dư khả dụng không giảm thêm 15.005.000 VND.

Nếu lệnh bị từ chối cuối cùng trước khi ghi Nợ, khoản giữ được giải phóng một lần theo mã lệnh gốc. Retry cùng mã sau đó chỉ nhận lại trạng thái từ chối; không tạo khoản giữ mới.

### 9.2. Retry sau khi ghi Nợ

Nếu tài khoản đã bị ghi Nợ 15.005.000 VND, lần gửi lại không được ghi Nợ thêm. Bút toán clearing, phí và thông điệp thanh toán tiếp tục gắn với lệnh gốc. Nếu ngân hàng nhận hoặc hệ thống thanh toán xác nhận hoàn tất, cập nhật trạng thái T-100; nếu kết quả chưa rõ, tra soát theo mã gốc.

### 9.3. Hai lệnh riêng cùng tài khoản

Giả sử số dư khả dụng ban đầu là 40.000.000 VND. Khách hàng xác nhận hai lệnh độc lập, mỗi lệnh chuyển 15.000.000 VND và phí 5.000 VND. Nếu cả hai được chấp nhận, tổng tiền cần dành là:

\[
2 \times (15.000.000 + 5.000) = 30.010.000\ \text{VND}
\]

Sau khi dành cả hai khoản, số dư khả dụng còn 9.990.000 VND. Đây là tác động hợp lệ của hai lệnh độc lập. Nếu cùng một lệnh bị gửi lại, số tiền dành vẫn chỉ là 15.005.000 VND và số dư khả dụng còn 24.995.000 VND.

### 9.4. Phí giao dịch

Phí gắn với lệnh nghiệp vụ, không gắn với số lần truyền. Nếu biểu phí thu một lần cho mỗi lệnh, retry cùng mã không thu thêm; hai lệnh độc lập có thể phát sinh hai khoản phí. Nếu phí chỉ thu khi thanh toán thành công, trạng thái từ chối trước khi hoàn tất phải được xử lý theo điều khoản đó.

Nếu một giao dịch bị hoàn trả sau khi đã ghi Nợ, việc hoàn phí phụ thuộc biểu phí và nguyên nhân. Không tự động hoàn phí chỉ vì thông điệp được gửi lại; cũng không thu phí mới khi retry.

## 10. Bút toán và xử lý hoàn/đảo

### 10.1. Một lệnh được ghi Nợ một lần

Giả sử lệnh T-100 chuyển 15.000.000 VND, phí 5.000 VND và ngân hàng ghi Nợ tài khoản khách hàng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 15.005.000 | |
| Phải trả thanh toán/clearing | | 15.000.000 |
| Thu nhập phí dịch vụ | | 5.000 |

Nếu nhận thêm hai thông điệp retry cùng T-100, không tạo thêm bút toán trên. Có thể có thêm bản ghi lịch sử attempt/message, nhưng không có thêm bút toán tiền.

### 10.2. Hai lệnh hợp lệ

Nếu T-100 và T-101 là hai chỉ thị độc lập, mỗi lệnh 15.000.000 VND và phí 5.000 VND, ngân hàng ghi nhận hai bộ tác động. Tổng ghi Nợ khách hàng là 30.010.000 VND; tổng nghĩa vụ clearing là 30.000.000 VND; tổng thu nhập phí là 10.000 VND theo giả định.

### 10.3. Lệnh đã ghi Nợ rồi bị từ chối/hoàn trả

Nếu T-100 đã ghi Nợ rồi hệ thống thanh toán từ chối hoặc ngân hàng nhận trả lại, ngân hàng phải ghi nhận bút toán hoàn/đảo liên kết với T-100 theo trạng thái và thời điểm thực tế. Không xóa bút toán gốc. Khi nhận retry cùng T-100, trả trạng thái hoàn trả hoặc từ chối; không ghi Nợ lại.

Ví dụ bút toán hoàn tiền gốc 15.000.000 VND:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán/clearing hoặc khoản phải thu hoàn | 15.000.000 | |
| Tiền gửi khách hàng | | 15.000.000 |

Tài khoản đối ứng thực tế phụ thuộc tiền đã đi đến clearing/settlement hay chưa. Phí 5.000 VND phải được xử lý riêng theo chính sách hoàn phí; không gộp vào tiền gốc hoàn nếu chưa có căn cứ.

## 11. Thay đổi nội dung lệnh và yêu cầu mới

Không phải mọi lần gửi lại đều là retry hợp lệ. Cần phân biệt:

| Tình huống | Phân loại | Xử lý |
|---|---|---|
| Gửi lại cùng mã, cùng nội dung đã xác nhận | Retry | Trả trạng thái lệnh gốc |
| Gửi cùng mã nhưng đổi số tiền/người nhận | Xung đột | Từ chối nội dung khác, không ghi đè |
| Khách hàng sửa lệnh trước khi ngân hàng chấp nhận | Sửa đổi chỉ thị | Lưu phiên bản, xác thực lại theo quy tắc |
| Khách hàng muốn sửa sau khi đã gửi thanh toán | Amendment/recall nếu tuyến hỗ trợ | Lưu yêu cầu sửa, chờ xác nhận; không tự sửa bút toán gốc |
| Khách hàng chủ động tạo lệnh mới sau khi lệnh cũ bị từ chối cuối cùng | Lệnh mới | Mã mới, xác nhận mới, kiểm tra lại số dư và quyền |
| Khách hàng xác nhận chuyển thêm cùng số tiền | Lệnh mới | Xử lý độc lập nếu có bằng chứng xác nhận riêng |

Khi tạo lệnh mới sau lệnh cũ bị từ chối, ngân hàng cần kiểm tra khoản giữ cũ đã được giải phóng và bút toán cũ đã được xử lý đúng chưa. Nếu kết quả lệnh cũ còn chưa rõ, không tạo lệnh mới làm tăng nguy cơ trả tiền hai lần.

## 12. Giao dịch theo lô và chuyển tiền định kỳ

### 12.1. Gửi lại toàn bộ lô

Một doanh nghiệp gửi lô 100 lệnh. Ngân hàng xử lý thành công 70 lệnh, 20 lệnh đang chờ và 10 lệnh bị từ chối. Nếu doanh nghiệp gửi lại toàn bộ tệp do chưa nhận báo cáo, ngân hàng phải nhận diện từng mã lệnh con:

- 70 lệnh đã hoàn tất: trả lại trạng thái, không ghi Nợ lại.
- 20 lệnh đang chờ: tiếp tục theo dõi cùng mã, không tạo nghĩa vụ mới.
- 10 lệnh bị từ chối cuối cùng: trả trạng thái từ chối; nếu doanh nghiệp muốn sửa và gửi lại, phải tạo lệnh mới theo quy tắc.

Không chỉ dựa vào mã tệp/lô để coi cả 100 dòng là một giao dịch. Mỗi lệnh con có vòng đời và tác động số dư riêng.

### 12.2. Chuyển tiền định kỳ

Với lịch thanh toán, mỗi lần thực hiện theo kỳ là một lệnh nghiệp vụ mới. Retry của lần thực hiện tháng 3 phải nhận diện cùng mã tháng 3; không được nhầm với lệnh tháng 4 có cùng số tiền và người nhận.

Nếu ngân hàng chạy lại batch định kỳ sau sự cố, phải kiểm tra từng lần thực hiện theo lịch và ngày đến hạn. Một kỳ đã ghi Nợ không được tạo lần thực hiện thứ hai; kỳ tiếp theo vẫn là lệnh mới nếu lịch và chỉ thị còn hiệu lực.

## 13. Timeout và kết quả chưa rõ

Timeout có thể xảy ra ở nhiều thời điểm: trước khi ngân hàng tiếp nhận, sau khi đã giữ tiền, sau khi ghi Nợ, sau khi gửi thông điệp hoặc sau khi ngân hàng nhận đã ghi Có. Cùng một biểu hiện “không có phản hồi” nhưng tác động tiền tệ khác nhau.

| Thời điểm timeout | Bằng chứng cần kiểm tra | Hành động an toàn |
|---|---|---|
| Trước khi có mã lệnh ngân hàng | Lịch sử tiếp nhận của kênh và mã yêu cầu khách hàng | Tìm yêu cầu gốc; không tự tạo lệnh mới nếu chưa rõ ngân hàng đã tiếp nhận |
| Sau khi chấp nhận, trước khi giữ tiền | Trạng thái lệnh và kiểm tra số dư | Tiếp tục lệnh gốc hoặc trả trạng thái; không tạo lệnh khác |
| Sau khi giữ tiền | Khoản giữ và số dư khả dụng | Truy xuất khoản giữ cũ; không giữ thêm |
| Sau khi ghi Nợ | Sổ cái, bút toán phí và tài khoản clearing | Không ghi Nợ lần hai; truy vấn lệnh gốc |
| Sau khi gửi thông điệp | Mã message, tham chiếu tuyến, phản hồi hệ thống thanh toán | Tra cứu cùng mã lệnh; không gửi nghĩa vụ mới |
| Sau khi ngân hàng nhận xử lý | Trạng thái ngân hàng nhận, clearing/settlement và bút toán người hưởng | Chờ xác nhận cuối hoặc tra soát; không hoàn/ghi Nợ lại theo suy đoán |
| Sau khi gửi lệnh hoàn | Mã lệnh hoàn, tài khoản quyết toán và phản hồi tuyến | Không gửi lệnh hoàn thứ hai trước khi xác định kết quả |

Trong trạng thái chưa rõ, ngân hàng cần giữ liên kết với lệnh gốc và đánh dấu đang tra soát. Không tự giải phóng khoản giữ nếu lệnh có thể đã được thanh toán; không gửi lệnh mới vì khách hàng không thấy thông báo; không ghi Có lại tiền nếu lệnh hoàn chưa được quyết toán.

## 14. Kiểm soát tải cao và xử lý đồng thời

Khi nhiều yêu cầu đến cùng lúc, ngân hàng phải bảo đảm hai việc khác nhau:

- Nhiều lần gửi cùng một mã lệnh chỉ tạo một tác động kinh tế.
- Hai lệnh độc lập phải cạnh tranh trên cùng số dư/hạn mức theo đúng thứ tự chấp nhận.

Ví dụ, số dư khả dụng là 20 triệu đồng. Khách hàng có một lệnh 12 triệu đồng bị gửi lại đồng thời qua hai request. Ngân hàng chỉ dành 12 triệu một lần, còn 8 triệu. Nếu khách hàng thực sự tạo hai lệnh riêng, mỗi lệnh 12 triệu, chỉ lệnh đầu có thể được chấp nhận nếu không có hạn mức bổ sung; lệnh thứ hai phải bị từ chối hoặc chờ theo quy tắc.

Yêu cầu nghiệp vụ khi tải cao:

- **Độ trễ:** đo thời gian từ tiếp nhận đến xác nhận trạng thái, dành tiền, ghi Nợ, gửi thông điệp và kết quả cuối; theo dõi SLA, p95/p99, tỷ lệ timeout và số lệnh pending.
- **Tính đúng số dư:** cùng lệnh không tạo hai khoản giữ/ghi Nợ; hai lệnh riêng phải cập nhật số dư khả dụng sau mỗi lần chấp nhận.
- **Tính đúng phí:** phí được gắn với lệnh nghiệp vụ, không nhân theo số lần retry hoặc message.
- **Tính nhất quán trạng thái:** các kênh phải trả cùng trạng thái lệnh gốc; không có kênh hiển thị thất bại trong khi kênh khác tạo lệnh mới cho cùng yêu cầu.
- **Kết quả chưa rõ:** timeout phải được tra cứu theo mã gốc, không suy luận từ việc không nhận phản hồi.
- **Đối soát:** so lệnh, attempt, message, khoản giữ, bút toán, clearing, settlement và tài khoản thụ hưởng; mọi lệch có chủ sở hữu và thời hạn.

SLA phải nêu rõ điểm bắt đầu/kết thúc và kết quả được tính là hoàn tất. Tốc độ phản hồi của kênh không thay thế tính đúng của số dư và kết quả thanh toán. Dưới tải cao, không được đánh đổi việc nhận diện lệnh gốc để tăng tốc bằng cách chấp nhận ghi Nợ lặp.

## 15. Đối soát và bằng chứng để kết luận

Khi nghi ngờ giao dịch trùng, đối soát theo thứ tự:

1. Xác định mã lệnh nghiệp vụ và mã yêu cầu gốc.
2. Kiểm tra bằng chứng khách hàng xác nhận: người lập, người duyệt, kênh, thời điểm và nội dung.
3. Liệt kê mọi attempt/message liên kết với mã gốc.
4. Đối chiếu số tiền giữ, ghi Nợ, phí và thuế theo lệnh.
5. Đối chiếu trạng thái clearing/settlement và tài khoản người thụ hưởng.
6. Kiểm tra có mã lệnh khác và bằng chứng chỉ thị độc lập hay không.
7. Xác định kết quả cuối cho từng lệnh và xử lý khoản lệch.

| Đối tượng đối chiếu | Câu hỏi kiểm tra |
|---|---|
| Lệnh khách hàng | Có một hay hai chỉ thị độc lập? Nội dung nào được xác nhận? |
| Mã lệnh và key | Các lần gửi có cùng mã gốc/key trong cùng phạm vi không? |
| Attempt/message | Có bao nhiêu lần truyền và chúng liên kết với lệnh nào? |
| Khoản giữ | Cùng lệnh có bị giữ tiền nhiều lần không? |
| Sổ cái | Có bao nhiêu bút toán ghi Nợ tiền gốc và phí? |
| Clearing/settlement | Có bao nhiêu nghĩa vụ thanh toán thực sự được gửi/quyết toán? |
| Ngân hàng nhận | Người hưởng đã được ghi Có một lần hay nhiều lần? |
| Hoàn trả/đảo | Có khoản hoàn nào đã được quyết toán hoặc còn chờ không? |

Không kết luận giao dịch trùng chỉ dựa vào hai dòng sao kê giống nhau hoặc cùng số tiền. Ngược lại, không kết luận hai lệnh riêng chỉ vì mã message khác nhau. Bằng chứng quan trọng là mã lệnh nghiệp vụ, chỉ thị khách hàng, trạng thái và tác động tiền thực tế.

## 16. Ví dụ tình huống để đối chiếu

### Tình huống A: Retry sau khi đã ghi Nợ

Khách hàng xác nhận chuyển 8.000.000 VND, phí 4.000 VND. Ngân hàng cấp mã A-001, ghi Nợ tài khoản 8.004.000 VND và gửi thông điệp. Ứng dụng timeout nên gửi lại cùng mã A-001.

Kết quả đúng:

- Một lệnh A-001.
- Một lần ghi Nợ 8.004.000 VND.
- Một khoản phí 4.000 VND.
- Các message retry liên kết với A-001.
- Trạng thái được truy vấn từ lệnh gốc; không phát sinh lần ghi Nợ thứ hai.

### Tình huống B: Hai lệnh độc lập cùng số tiền

Khách hàng xác nhận lệnh B-001 chuyển 8.000.000 VND, sau đó chủ động xác nhận lệnh B-002 cũng chuyển 8.000.000 VND cho cùng người nhận. Hai mã lệnh và hai bằng chứng xác nhận độc lập.

Nếu đủ số dư, ngân hàng xử lý hai lệnh. Tổng ghi Nợ là 16.008.000 VND nếu mỗi lệnh thu phí 4.000 VND. Đây không phải lỗi trùng lệnh.

### Tình huống C: Cùng mã nhưng đổi người nhận

Lệnh C-001 đã xác nhận chuyển 8.000.000 VND đến tài khoản X. Lần gửi lại dùng C-001 nhưng đổi người nhận sang tài khoản Y. Ngân hàng phải từ chối lần gửi xung đột, giữ nguyên lệnh C-001 và yêu cầu khách hàng sửa đổi/tạo lệnh mới theo quy trình. Không chuyển tiền đến Y dưới mã lệnh đã được xác nhận cho X.

### Tình huống D: Hai mã khác nhau nhưng chỉ có một xác nhận

Kênh gửi hai mã D-001 và D-002 có cùng tài khoản, người nhận, số tiền và thời điểm gần nhau, nhưng lịch sử xác thực chỉ có một lần khách hàng xác nhận. Ngân hàng chưa đủ căn cứ kết luận có hai lệnh hợp lệ. Cần truy vấn lịch sử kênh và mã yêu cầu gốc; không ghi Nợ lần thứ hai cho đến khi xác định được chỉ thị độc lập.

## 17. Tiêu chí nghiệm thu nghiệp vụ

Chức năng nhận diện cùng lệnh và xử lý retry được nghiệm thu khi đáp ứng các điều kiện sau:

1. **Định danh lệnh gốc:** mỗi chỉ thị được chấp nhận có mã nghiệp vụ ổn định; mã yêu cầu, mã lệnh, mã message và mã quyết toán được phân biệt và liên kết.
2. **Nhận diện retry:** cùng mã lệnh/key và cùng nội dung đã xác nhận được nhận diện là cùng một lệnh dù có nhiều attempt/message.
3. **Không nhân đôi tác động:** retry không tạo khoản giữ, ghi Nợ, phí, nghĩa vụ clearing/settlement hoặc ghi Có người hưởng lần thứ hai.
4. **Phân biệt hai lệnh hợp lệ:** hai chỉ thị độc lập có mã và bằng chứng xác nhận riêng được xử lý riêng dù cùng tài khoản, người nhận, số tiền và nội dung.
5. **Xử lý mã trùng nội dung khác:** cùng mã nhưng thay đổi trường kinh tế quan trọng bị từ chối/xử lý xung đột; không ghi đè lệnh gốc hoặc tự tạo nghĩa vụ mới.
6. **Kiểm tra bằng chứng xác nhận:** lưu chủ thể, người lập/người duyệt, kênh, thời điểm và nội dung được xác nhận; tài khoản tổ chức tuân thủ mandate.
7. **Phạm vi mã duy nhất rõ:** quy định phạm vi khách hàng/tài khoản/kênh/sản phẩm, mã lô và mã lệnh con, kỳ thực hiện định kỳ và thời hạn nhận diện retry.
8. **Trả đúng trạng thái lệnh gốc:** retry nhận trạng thái hiện tại hoặc kết quả cuối của lệnh; không hồi sinh lệnh đã từ chối/hủy và không tạo lệnh mới ngầm định.
9. **Xử lý sửa đổi đúng:** thay đổi người nhận, số tiền, đồng tiền, ngày thực hiện hoặc chỉ dẫn phí đi qua quy trình sửa đổi/tạo lệnh mới có xác thực và lịch sử.
10. **Số dư và phí đúng:** khoản giữ, số dư khả dụng, tiền gốc ghi Nợ và phí được tính theo lệnh; hai lệnh riêng được cộng dồn đúng.
11. **Hoàn/đảo có liên kết:** lệnh đã ghi Nợ rồi bị từ chối/hoàn trả được xử lý bằng bút toán liên kết; retry không ghi Nợ lại hoặc hoàn tiền lần hai.
12. **Xử lý timeout:** có thể tra cứu mã gốc tại kênh, ngân hàng gửi, hệ thống thanh toán, ngân hàng nhận và clearing/settlement; trạng thái chưa rõ không tự dẫn đến gửi lệnh mới.
13. **Kiểm soát tải cao/đồng thời:** hai lần gửi cùng mã chỉ tạo một tác động; hai lệnh riêng cạnh tranh số dư theo đúng hạn mức; không có số dư âm ngoài quy tắc.
14. **Đối soát đầy đủ:** đối chiếu được lệnh, attempt, message, khoản giữ, bút toán, phí, clearing, settlement, ghi Có và hoàn trả; so cả số lượng lẫn giá trị.
15. **Đáp ứng SLA:** đo được độ trễ tiếp nhận, tra cứu trạng thái và cập nhật kết quả theo SLA/p95/p99; tải cao không làm mất liên kết mã gốc hoặc phát sinh tác động trùng.
16. **Có lịch sử kiểm toán:** lưu mã gốc, key, nội dung đã xác nhận, lần gửi, phản hồi, thay đổi, người phê duyệt, bút toán và kết quả đối soát để tái dựng được quyết định.

## 18. Kết luận

Dấu hiệu quyết định để nhận diện cùng một lệnh là định danh nghiệp vụ gốc và bằng chứng về một chỉ thị khách hàng đã được xác nhận. Nhiều lần truyền, nhiều mã message hoặc nhiều phản hồi có thể cùng thuộc một lệnh. Ngân hàng phải liên kết chúng với mã gốc và bảo đảm chỉ một lần dành tiền, ghi Nợ, thu phí và thực hiện nghĩa vụ thanh toán.

Hai lệnh có cùng tài khoản nguồn, người nhận và số tiền vẫn là hai lệnh hợp lệ nếu có hai chỉ thị độc lập được xác thực và phê duyệt. Nếu cùng mã nhưng nội dung kinh tế thay đổi, đó là xung đột hoặc yêu cầu sửa đổi, không phải retry. Khi timeout hoặc tải cao, cần tra cứu mã gốc và đối soát số dư, bút toán, clearing, settlement trước khi gửi lại, hoàn tiền hay giải phóng khoản giữ.
