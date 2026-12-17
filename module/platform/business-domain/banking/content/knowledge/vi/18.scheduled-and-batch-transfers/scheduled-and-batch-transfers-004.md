# Thay đổi hoặc hủy lịch khi một kỳ đang xử lý

Lệnh chuyển tiền theo lịch thường được dùng để thanh toán định kỳ, trả lương, trả nhà cung cấp hoặc chuyển tiền vào một ngày đã xác định. Một lịch có thể tạo ra nhiều kỳ thực hiện; mỗi kỳ lại có thể tạo một hoặc nhiều lệnh thanh toán. Khi khách hàng yêu cầu đổi số tiền, ngày chuyển, tài khoản nguồn, người thụ hưởng hoặc hủy lịch đúng lúc một kỳ đang được xử lý, ngân hàng phải xác định yêu cầu đó ảnh hưởng đến phần nào của nghĩa vụ thanh toán.

Điểm cần phân biệt là **lịch định kỳ**, **một kỳ phát sinh từ lịch**, **lệnh thanh toán đã được tạo cho kỳ đó** và **từng giao dịch thành phần trong một lô**. Hủy lịch có thể dừng các kỳ tương lai, nhưng không tự động thu hồi một lệnh đã gửi đi hoặc đảo một giao dịch đã ghi sổ. Thay đổi lịch cũng không mặc nhiên sửa nội dung của kỳ hiện tại nếu kỳ đó đã được chốt, phê duyệt hoặc gửi sang hệ thống thanh toán.

Ngân hàng cần quy định rõ mốc khóa của mỗi kỳ, trạng thái có thể thay đổi/hủy, thời điểm thay đổi có hiệu lực, cách xử lý khoản giữ tiền, phí, quyền phê duyệt và các giao dịch chưa rõ kết quả. Đối với lệnh theo lô, trạng thái của từng dòng phải được quản lý riêng vì một số dòng có thể đã thành công trong khi các dòng khác còn chờ hoặc bị từ chối.

## 1. Phân biệt lịch, kỳ thực hiện, lệnh thanh toán và lô

| Đối tượng | Ý nghĩa nghiệp vụ | Ví dụ |
|---|---|---|
| Lịch chuyển tiền (schedule) | Cấu hình chỉ dẫn cách tạo các kỳ thanh toán trong tương lai | Chuyển 5.000.000 đồng vào ngày 25 hằng tháng |
| Kỳ thực hiện (occurrence/instance) | Một lần đến hạn cụ thể được sinh ra từ lịch | Kỳ tháng 12, đến hạn ngày 25/12 |
| Lệnh thanh toán | Yêu cầu thanh toán cụ thể được tạo cho một kỳ | Lệnh chuyển 5.000.000 đồng của kỳ tháng 12 |
| Giao dịch thanh toán | Sự kiện thực hiện lệnh qua hệ thống nội bộ/liên ngân hàng | Ghi Nợ tài khoản nguồn, gửi lệnh và ghi Có người hưởng |
| Lô thanh toán (batch) | Tập hợp nhiều lệnh/giao dịch thành phần được xử lý theo một đợt | Lô trả lương gồm 300 dòng cho 300 nhân viên |
| Dòng lô (batch item) | Một giao dịch độc lập trong lô | Dòng trả lương cho nhân viên A |

Một lịch có thể sinh một kỳ mỗi tháng; một kỳ có thể sinh một lệnh; một lô có thể chứa nhiều dòng lệnh. Mỗi đối tượng phải có mã định danh riêng và liên kết được với đối tượng cha. Không dùng một mã lịch duy nhất thay cho mã kỳ hoặc mã giao dịch vì cần tra soát từng lần thực hiện.

### 1.1. Lịch và kỳ hiện tại không có cùng trạng thái

Lịch có thể đang `ACTIVE` trong khi kỳ tháng này đã `PROCESSING`. Nếu khách hàng hủy lịch, hệ thống có thể dừng các kỳ tương lai nhưng kỳ đang xử lý vẫn phải được tra cứu riêng. Ngược lại, nếu khách hàng hủy kỳ hiện tại nhưng vẫn muốn các kỳ sau tiếp tục, lịch có thể vẫn `ACTIVE` sau khi kỳ hiện tại được hủy hợp lệ.

Không gộp trạng thái lịch và trạng thái kỳ thành một cờ duy nhất. Nếu lịch chuyển sang `CANCELLED`, hồ sơ vẫn cần thể hiện kỳ nào đã hoàn tất, kỳ nào đã hủy và kỳ nào đang chờ kết quả.

### 1.2. Lô không phải một giao dịch tài chính duy nhất

Một lô có thể có trạng thái tổng `PROCESSING` trong khi một số dòng đã ghi Nợ/Có, một số dòng bị từ chối và một số dòng đang chờ. Hủy lô không được đảo toàn bộ các dòng đã hoàn tất. Ngân hàng phải xác định phạm vi hủy: dừng việc gửi các dòng chưa xử lý, gửi yêu cầu hủy cho các dòng còn có thể hủy, hoặc chỉ dừng các lô/kỳ tiếp theo.

## 2. Các loại thay đổi và phạm vi ảnh hưởng

Yêu cầu thay đổi lịch cần xác định trường nào được thay đổi và thời điểm bắt đầu áp dụng. Thay đổi cấu hình tương lai không tự động sửa lệnh đã tạo cho kỳ hiện tại.

| Loại thay đổi | Ví dụ | Phạm vi cần xử lý |
|---|---|---|
| Số tiền | Tăng từ 5.000.000 lên 6.000.000 đồng | Áp dụng cho kỳ chưa được chốt theo chỉ thị; kỳ đã tạo lệnh cần xử lý riêng |
| Ngày thực hiện | Chuyển từ ngày 25 sang ngày 28 | Xác định kỳ hiện tại đã qua giờ cắt lệnh chưa và ngày mới có phải ngày làm việc |
| Tần suất | Hằng tháng đổi thành hai tuần một lần | Xác định kỳ tiếp theo, tránh sinh trùng hoặc bỏ sót kỳ |
| Ngày bắt đầu/kết thúc | Kéo dài lịch thêm sáu tháng hoặc kết thúc sớm | Cập nhật phạm vi kỳ tương lai; không xóa lịch sử các kỳ đã phát sinh |
| Tài khoản nguồn | Đổi tài khoản thanh toán A sang B | Kiểm tra quyền sở hữu, trạng thái, số dư/hạn mức và phê duyệt trên tài khoản mới |
| Người thụ hưởng | Đổi tài khoản nhận hoặc thông tin người nhận | Xác thực thay đổi, kiểm tra danh sách người hưởng và phê duyệt lại theo quy tắc |
| Phương thức/phí | Đổi kênh hoặc lựa chọn bên chịu phí | Tính lại phí và số tiền ghi Nợ/ghi Có cho các kỳ chưa chốt; yêu cầu xác nhận nếu tổng tiền thay đổi |
| Nội dung chuyển | Đổi mã hóa đơn hoặc nội dung thanh toán | Áp dụng cho kỳ tương lai hoặc lệnh chưa phát hành; lưu phiên bản nội dung |
| Hủy lịch | Không tiếp tục các kỳ sau | Dừng sinh kỳ tương lai; xử lý kỳ hiện tại theo trạng thái riêng |
| Tạm dừng/tiếp tục | Bỏ qua một hoặc nhiều kỳ rồi chạy lại | Lưu phạm vi kỳ bị bỏ qua, ngày hiệu lực và cách tính kỳ tiếp theo |

### 2.1. Thay đổi chỉ áp dụng từ kỳ tương lai

Đây là cách xử lý mặc định an toàn khi một kỳ hiện tại đã được tạo hoặc đang thực hiện. Ví dụ lịch chuyển 5.000.000 đồng ngày 25 hằng tháng; ngày 25/12 lệnh đã được tạo và đang gửi đi. Khách hàng yêu cầu từ tháng 1 đổi thành 6.000.000 đồng vào ngày 28. Ngân hàng ghi nhận phiên bản lịch mới có hiệu lực từ kỳ tháng 1; lệnh tháng 12 tiếp tục được xử lý theo nội dung đã chốt.

Hồ sơ phải ghi rõ `effective_from_occurrence` hoặc ngày hiệu lực tương đương. Không sửa số tiền kỳ tháng 12 thành 6.000.000 đồng nếu lệnh đó đã được khách hàng phê duyệt và gửi đi.

### 2.2. Thay đổi kỳ hiện tại trước mốc khóa

Nếu kỳ hiện tại chưa được chốt, chưa phê duyệt hoặc chưa gửi lệnh, ngân hàng có thể cho phép sửa nội dung kỳ theo điều khoản. Sau thay đổi, phải kiểm tra lại số dư, hạn mức, người hưởng, phí và quyền phê duyệt. Nếu số tiền/tài khoản/người hưởng thay đổi đáng kể, cần xác thực hoặc phê duyệt lại.

Việc sửa một kỳ đã được tạo nhưng chưa phát hành phải lưu cả giá trị trước và sau. Nếu khách hàng thay đổi nhiều lần, chỉ phiên bản cuối có hiệu lực cho việc thực hiện; lịch sử các phiên bản trước vẫn phải tra cứu được.

### 2.3. Thay đổi sau mốc khóa

Sau mốc khóa, kỳ có thể đã được đưa vào danh sách xử lý, giữ tiền, phê duyệt hoặc gửi sang hệ thống thanh toán. Thay đổi lúc này phải được xử lý như yêu cầu riêng đối với kỳ hiện tại, không được ghi đè lệnh đã phát hành. Tùy trạng thái, ngân hàng có thể từ chối thay đổi, cho phép hủy nếu còn khả năng, hoặc tiếp nhận yêu cầu cho kỳ tương lai.

## 3. Mốc khóa và trạng thái xử lý của một kỳ

Ngân hàng cần định nghĩa mốc khóa theo từng sản phẩm/kênh. Mốc khóa có thể là thời điểm trước giờ gửi lệnh, thời điểm bắt đầu tạo lệnh, thời điểm giữ tiền hoặc thời điểm gửi sang hệ thống thanh toán. Các mốc này phải được công bố phù hợp với sản phẩm và dùng nhất quán khi xác định yêu cầu thay đổi có kịp áp dụng hay không.

| Trạng thái kỳ/lệnh | Ý nghĩa | Có thể thay đổi/hủy? | Xử lý tiền |
|---|---|---|---|
| `SCHEDULED` | Kỳ đã được lập lịch, chưa đến thời điểm xử lý | Thường có thể sửa/hủy theo quyền | Chưa chiếm dụng tiền, trừ khi sản phẩm giữ trước |
| `DUE` | Đã đến ngày đến hạn nhưng chưa bắt đầu xử lý | Có thể còn sửa/hủy nếu chưa qua mốc khóa | Kiểm tra số dư và hạn mức khi chuẩn bị chạy |
| `CREATED` | Đã tạo hồ sơ lệnh cho kỳ | Có thể sửa/hủy nếu lệnh chưa chốt và chính sách cho phép | Chưa ghi Nợ; có thể chưa giữ tiền |
| `VALIDATED` | Đã kiểm tra dữ liệu/tài khoản ban đầu | Có thể yêu cầu sửa và kiểm tra lại; hủy theo quyền | Chưa mặc nhiên ghi Nợ |
| `PENDING_APPROVAL` | Chờ người có thẩm quyền phê duyệt | Có thể hủy hoặc sửa theo quy tắc; thay đổi nội dung có thể làm mất hiệu lực phê duyệt cũ | Có thể giữ tiền tạm thời nếu điều khoản cho phép |
| `APPROVED` | Đã được phê duyệt, chưa gửi thanh toán | Có thể hủy trước khi phát hành; sửa trường trọng yếu cần phê duyệt lại | Khoản giữ có thể đang hiệu lực |
| `RESERVED` / `FUNDS_HELD` | Đã giữ tiền cho kỳ | Có thể hủy nếu chưa gửi và được phép; phải giải tỏa khi hủy hoàn tất | Số dư khả dụng giảm, sổ cái thường chưa đổi nếu chưa ghi Nợ |
| `SUBMITTED` / `SENT` | Đã gửi lệnh sang hệ thống thanh toán | Không sửa nội dung lệnh; chỉ yêu cầu hủy/thu hồi nếu phương thức hỗ trợ | Tiếp tục giữ hoặc đã ghi Nợ theo mô hình sản phẩm |
| `PROCESSING` | Đang xử lý ở ngân hàng/đối tác | Chỉ có thể yêu cầu hủy nếu còn khả năng; chờ xác nhận | Không giải phóng khi kết quả chưa rõ |
| `POSTED` | Đã ghi sổ | Không sửa trực tiếp; cần bút toán đảo/điều chỉnh nếu có căn cứ | Số dư sổ cái đã thay đổi |
| `SETTLED` / `COMPLETED` | Đã hoàn tất theo phương thức thanh toán | Không thể hủy như lệnh chưa thực hiện; có thể yêu cầu hoàn trả/thu hồi riêng | Giao dịch đã có tác động tài chính cuối |
| `CANCEL_REQUESTED` | Đã gửi yêu cầu hủy nhưng chưa có kết quả | Chờ xác nhận từ hệ thống/đối tác | Tiếp tục giữ tiền hoặc theo dõi khoản đã ghi Nợ; chưa giải phóng chỉ vì đã gửi yêu cầu |
| `CANCELLED` | Hủy đã được xác nhận và hoàn tất | Không xử lý lại cùng yêu cầu | Giải tỏa khoản giữ nếu chưa ghi Nợ; nếu đã ghi Nợ thì cần hoàn/đảo theo căn cứ |
| `UNKNOWN` / `PENDING_RECONCILIATION` | Chưa rõ lệnh đã thực hiện hay chưa | Không tạo lệnh thay thế; tra cứu cùng mã | Giữ trạng thái kiểm soát cho đến khi có kết quả đủ căn cứ |
| `REJECTED` | Bị từ chối cuối cùng | Kết thúc lệnh; lịch có thể tiếp tục kỳ sau tùy quy tắc | Giải phóng khoản giữ; phí xử lý chỉ thu nếu có căn cứ |

### 3.1. Mốc khóa phải được lưu theo từng kỳ

Hồ sơ kỳ cần lưu thời điểm đến hạn, giờ cắt, thời điểm chốt dữ liệu, thời điểm phê duyệt, thời điểm giữ tiền và thời điểm gửi lệnh. Nếu khách hàng gửi yêu cầu thay đổi cùng lúc tiến trình xử lý bắt đầu, ngân hàng phải xác định thứ tự theo mốc thời gian và trạng thái đã ghi nhận. Không để hai kết quả cùng được coi là có hiệu lực: một lệnh theo nội dung cũ và một lệnh theo nội dung mới.

### 3.2. Hủy yêu cầu khác với hủy thành công

`CANCEL_REQUESTED` chỉ có nghĩa ngân hàng đã tiếp nhận hoặc gửi yêu cầu hủy. Lệnh chỉ chuyển `CANCELLED` khi có xác nhận hủy theo quy tắc của phương thức. Nếu đối tác đã quyết toán, yêu cầu hủy có thể bị từ chối; khi đó ngân hàng phải thông báo lệnh đã hoàn tất và hướng dẫn quy trình tra soát/hoàn trả nếu phù hợp.

## 4. Thay đổi lịch khi kỳ hiện tại đang xử lý

Khi một kỳ đang ở `PROCESSING`, cần tách nội dung yêu cầu của khách hàng thành hai phần: thay đổi cấu hình từ các kỳ sau và yêu cầu can thiệp vào kỳ hiện tại. Hai phần có thể có kết quả khác nhau.

Ví dụ lịch trả tiền nhà cung cấp 20.000.000 đồng vào ngày 15 hằng tháng. Kỳ tháng này đã được phê duyệt và gửi sang hệ thống thanh toán. Khách hàng yêu cầu đổi tài khoản nhận và giảm số tiền xuống 18.000.000 đồng. Ngân hàng không được sửa lệnh đang gửi thành nội dung mới. Cần xác định lệnh cũ còn có thể hủy không; đồng thời có thể ghi nhận cấu hình kỳ sau theo tài khoản và số tiền mới sau khi xác thực/phê duyệt.

| Trạng thái kỳ hiện tại | Yêu cầu khách hàng | Cách xử lý |
|---|---|---|
| Chưa tạo lệnh | Đổi số tiền/ngày/tài khoản/người hưởng | Cập nhật phiên bản lịch hoặc kỳ; kiểm tra lại điều kiện và quyền |
| Đã tạo nhưng chưa phê duyệt | Sửa nội dung | Cập nhật bản nháp kỳ, vô hiệu kết quả kiểm tra cũ nếu liên quan và yêu cầu duyệt theo nội dung mới |
| Đã phê duyệt, chưa gửi | Sửa nội dung trọng yếu | Hủy hiệu lực phê duyệt cũ; xác thực/phê duyệt lại; không dùng chữ ký cũ cho nội dung mới |
| Đã giữ tiền, chưa gửi | Hủy hoặc đổi số tiền | Điều chỉnh/giải tỏa khoản giữ đúng chênh lệch; kiểm tra lại số dư và phê duyệt trước khi gửi |
| Đã gửi, chưa có kết quả cuối | Đổi nội dung | Không sửa lệnh đã gửi; tra cứu trạng thái, gửi yêu cầu hủy nếu còn được phép; yêu cầu mới phải có mã riêng sau khi xử lý rủi ro trùng |
| Đã ghi Nợ/đã quyết toán | Hủy hoặc đổi số tiền | Không xóa bút toán; xử lý hoàn trả/thu hồi riêng nếu có căn cứ; thay đổi lịch chỉ ảnh hưởng kỳ tương lai |
| Đã bị từ chối cuối | Sửa và thực hiện lại | Tạo yêu cầu thực hiện lại theo quy tắc; xác định đây là lần thực hiện mới hay retry cùng lệnh |
| Chưa rõ kết quả | Khách hàng muốn gửi lại ngay | Tra soát lệnh cũ trước; không tạo lệnh mới có thể thanh toán trùng |

### 4.1. Thay đổi tài khoản nguồn

Đổi tài khoản nguồn có thể làm thay đổi số dư khả dụng, hạn mức, chủ sở hữu, quyền ký và điều kiện thu phí. Ngân hàng cần xác minh tài khoản mới thuộc đúng khách hàng/đơn vị có quyền, đang hoạt động và cho phép ghi Nợ loại giao dịch này.

Nếu kỳ hiện tại đã giữ tiền ở tài khoản nguồn cũ, không tự chuyển khoản giữ sang tài khoản mới. Phải hủy/giải tỏa khoản giữ cũ theo trạng thái, sau đó tạo khoản giữ mới trên tài khoản mới nếu lệnh chưa được gửi và thay đổi được phép. Nếu lệnh đã gửi, việc đổi tài khoản nguồn chỉ áp dụng cho kỳ chưa phát hành sau này.

### 4.2. Thay đổi người thụ hưởng

Thay người hưởng là thay đổi trọng yếu vì làm thay đổi nơi nhận tiền. Phải xác thực chỉ thị, kiểm tra thông tin tài khoản đích và danh sách người hưởng đã đăng ký, đồng thời áp dụng phê duyệt lại nếu sản phẩm yêu cầu. Nếu lệnh đã gửi, không sửa người hưởng trong hồ sơ giao dịch cũ; yêu cầu hủy/thu hồi phải được xử lý riêng và có xác nhận.

### 4.3. Thay đổi số tiền và phí

Nếu số tiền tăng, phải kiểm tra phần tăng thêm có được phép giữ và có đủ số dư/hạn mức hay không. Nếu số tiền giảm trước khi gửi, khoản giữ có thể được giảm tương ứng; nếu đã gửi, chỉ có thể thay đổi khi phương thức hỗ trợ sửa lệnh và đối tác xác nhận. Phí phải được tính lại theo phiên bản biểu phí và phương thức thu được chấp thuận. Không âm thầm thay đổi số tiền ghi Nợ hoặc phí sau khi khách hàng đã phê duyệt.

### 4.4. Thay đổi ngày thực hiện

Ngày mới phải được kiểm tra với giờ cắt, ngày nghỉ/lễ, ngày giá trị và quy tắc của hệ thống thanh toán. Nếu ngày mới đã qua hoặc nằm ngoài thời hạn được phép, cần từ chối hoặc yêu cầu ngày khác. Nếu dời kỳ hiện tại sang ngày sau, ngân hàng phải xác định khoản giữ có tiếp tục hiệu lực, hết hạn hay cần tính lại; không để tiền bị giữ lâu hơn điều khoản.

## 5. Hủy lịch định kỳ và hủy một kỳ

Hủy lịch và hủy một kỳ là hai yêu cầu khác nhau. Khách hàng có thể muốn dừng tất cả các kỳ tương lai nhưng vẫn để kỳ hiện tại hoàn tất; hoặc muốn bỏ riêng kỳ hiện tại nhưng giữ lịch cho các tháng sau.

| Loại yêu cầu | Phạm vi | Tác động |
|---|---|---|
| Hủy lịch từ thời điểm hiệu lực | Dừng sinh/thực hiện các kỳ tương lai theo ngày hiệu lực | Các kỳ đã hoàn tất giữ nguyên; kỳ hiện tại xử lý theo trạng thái riêng |
| Hủy một kỳ cụ thể | Dừng một occurrence đã xác định | Các kỳ khác vẫn tiếp tục nếu lịch còn hiệu lực |
| Bỏ qua một kỳ (skip) | Không thực hiện kỳ này nhưng giữ lịch cho kỳ tiếp theo | Không tạo giao dịch thanh toán cho kỳ bị bỏ qua; lưu lý do và trạng thái |
| Tạm dừng lịch (pause) | Không sinh/thực hiện kỳ trong khoảng thời gian tạm dừng | Lịch có thể tiếp tục sau ngày kết thúc tạm dừng theo quy tắc |
| Hủy toàn bộ lô chưa phát hành | Dừng tất cả dòng lô chưa được gửi/ghi sổ | Dòng đã hoàn tất không bị đảo; dòng đang gửi phải tra cứu/hủy riêng |
| Hủy một số dòng trong lô | Dừng các dòng được chỉ định | Dòng khác tiếp tục theo trạng thái riêng |

### 5.1. Hủy lịch khi kỳ hiện tại chưa bắt đầu

Nếu chưa có kỳ nào được tạo cho ngày đến hạn hiện tại, ngân hàng có thể hủy lịch theo quyền và thời hạn quy định. Hồ sơ phải lưu ngày hủy, người yêu cầu, xác thực/phê duyệt và kỳ cuối cùng đã thực hiện. Không xóa các kỳ đã hoàn tất hoặc chứng từ cũ.

### 5.2. Hủy lịch khi kỳ hiện tại đang chờ phê duyệt

Nếu kỳ hiện tại chưa gửi đi, ngân hàng có thể hủy kỳ và dừng các kỳ tương lai nếu yêu cầu là hủy toàn lịch. Nếu chỉ hủy lịch tương lai, kỳ hiện tại vẫn tiếp tục khi khách hàng xác nhận phạm vi đó. Giao diện phải làm rõ khách hàng đang chọn “hủy kỳ này”, “hủy từ kỳ sau” hay “hủy toàn bộ”.

### 5.3. Hủy lịch khi kỳ hiện tại đã gửi đi

Hủy lịch chỉ ngăn các kỳ sau được tạo. Lệnh hiện tại phải được xử lý theo khả năng hủy của hệ thống thanh toán. Nếu đã gửi nhưng chưa quyết toán, ngân hàng có thể gửi yêu cầu hủy/thu hồi theo phương thức. Nếu yêu cầu chưa có xác nhận, trạng thái vẫn là chờ và khoản giữ/tiền đã ghi Nợ phải được theo dõi.

Nếu lệnh đã hoàn tất, không thể “hủy lịch” để xóa giao dịch đã xảy ra. Muốn lấy lại tiền phải có yêu cầu hoàn trả/thu hồi theo quy định và sự hợp tác của ngân hàng nhận/người hưởng khi cần.

### 5.4. Tạm dừng và tiếp tục

Tạm dừng cần xác định ngày bắt đầu, ngày kết thúc, các kỳ bị bỏ qua và quy tắc kỳ tiếp theo. Nếu tiếp tục sau ngày kết thúc, ngân hàng phải tránh tạo bù nhiều kỳ đã bỏ qua trừ khi khách hàng đã chọn rõ phương án chạy bù. Nếu có chạy bù, từng kỳ phải có mã riêng, số tiền, ngày thực hiện và phê duyệt phù hợp.

## 6. Xử lý lô khi một số dòng đang được thực hiện

Lệnh theo lô thường có trạng thái tổng và trạng thái từng dòng. Trạng thái tổng chỉ tóm tắt tiến độ; không được dùng để kết luận tất cả dòng đều có cùng kết quả.

| Trạng thái dòng | Ý nghĩa | Hành động hủy |
|---|---|---|
| `DRAFT` | Dòng mới nhập, chưa xác nhận | Có thể sửa/xóa theo quyền lập lô |
| `VALIDATED` | Đã kiểm tra dữ liệu ban đầu | Có thể sửa và kiểm tra lại nếu chưa phê duyệt |
| `PENDING_APPROVAL` | Chờ duyệt lô/dòng | Có thể loại dòng hoặc hủy theo quyền; thay đổi trọng yếu cần duyệt lại |
| `APPROVED` | Đã duyệt nhưng chưa gửi | Có thể hủy dòng trước khi phát hành; cần lưu dấu vết |
| `QUEUED` | Đang chờ gửi | Có thể dừng nếu chưa phát hành; xác định rõ dòng đã được lấy khỏi hàng đợi hay chưa |
| `SUBMITTED` / `PROCESSING` | Đã gửi hoặc đang xử lý | Yêu cầu hủy theo từng dòng nếu phương thức hỗ trợ; chờ kết quả riêng |
| `POSTED` / `SETTLED` | Đã ghi sổ/quyết toán | Không xóa hoặc hủy bằng thao tác lô; xử lý hoàn trả/đảo riêng nếu có căn cứ |
| `REJECTED` | Bị từ chối cuối cùng | Không cần hủy; xử lý lại chỉ khi có yêu cầu hợp lệ mới |
| `UNKNOWN` | Chưa rõ kết quả | Tra soát từng dòng; không gửi lại bằng mã mới |
| `CANCELLED` | Đã xác nhận hủy | Giải phóng khoản giữ tương ứng nếu chưa ghi Nợ |

### 6.1. Hủy lô không có nghĩa mọi dòng đều hủy

Ví dụ lô trả lương có 100 dòng. 60 dòng đã ghi Có người nhận, 20 dòng đang xử lý và 20 dòng chưa gửi. Khách hàng yêu cầu hủy lô. Ngân hàng phải:

- Giữ nguyên kết quả 60 dòng đã hoàn tất; không đảo tự động.
- Gửi yêu cầu hủy cho 20 dòng đang xử lý nếu phương thức còn cho phép; theo dõi từng phản hồi.
- Dừng 20 dòng chưa gửi và giải phóng khoản giữ tương ứng sau khi hủy được xác nhận.
- Cập nhật trạng thái lô thành trạng thái tổng phù hợp, ví dụ `PARTIALLY_CANCELLED` hoặc `PARTIALLY_COMPLETED`, không báo toàn lô đã hủy.

### 6.2. Sửa một dòng trong lô

Nếu một dòng sai tài khoản hoặc số tiền nhưng chưa gửi, có thể sửa theo quyền và yêu cầu phê duyệt lại. Nếu dòng đã gửi, không sửa trực tiếp dữ liệu lệnh; cần tra cứu, yêu cầu hủy/thu hồi nếu có thể và tạo dòng/lệnh mới sau khi xử lý rủi ro trùng. Dòng mới phải có mã riêng và tham chiếu dòng cũ để đối soát.

### 6.3. Phiên bản file/lô

Nếu khách hàng tải lại file lương hoặc file thanh toán do timeout, ngân hàng phải xác định đây là bản gửi lại của cùng lô hay một lô mới. Hồ sơ lô cần có mã batch, phiên bản, dấu nhận diện nội dung, người gửi, thời điểm và trạng thái. Cùng mã lô/phiên bản được gửi lại không tạo thêm các dòng thanh toán; một lô mới được xác nhận riêng có thể chứa các khoản thanh toán hợp lệ trùng số tiền/người nhận.

Không chỉ dựa vào tổng số dòng hoặc tổng tiền để gộp lô. Hai lô riêng có thể giống hệt nhau về dữ liệu nhưng vẫn là hai đợt thanh toán độc lập nếu khách hàng đã xác nhận riêng và có mã lô khác nhau.

## 7. Tác động lên số dư khả dụng, khoản giữ và bút toán

Lịch chuyển tiền có thể chiếm dụng tiền ở thời điểm tạo lịch, trước kỳ đến hạn, khi kỳ được chấp nhận hoặc ngay trước khi gửi lệnh. Ngân hàng phải xác định rõ chính sách giữ tiền. Không được giả định mọi lịch đều giữ tiền ngay từ lúc khách hàng đăng ký.

| Mô hình | Tác động trước ngày thực hiện | Khi kỳ bị hủy |
|---|---|---|
| Không giữ trước | Số dư khả dụng chưa giảm cho đến khi kỳ được xử lý | Không cần giải tỏa; nếu đã ghi Nợ thì xử lý hoàn/đảo theo căn cứ |
| Giữ tiền khi đến kỳ | Số dư khả dụng giảm khi khoản giữ được tạo; số dư sổ cái chưa đổi | Giải phóng đúng khoản giữ sau khi hủy được xác nhận |
| Giữ tiền từ khi đăng ký lịch | Số dư khả dụng có thể giảm sớm hoặc số dư bị cam kết theo sản phẩm | Giải phóng phần kỳ chưa sử dụng; tính đúng số kỳ còn lại |
| Ghi Nợ ngay khi phát hành lệnh | Số dư sổ cái giảm; tiền có thể chuyển vào tài khoản clearing/chờ | Nếu hủy thành công sau ghi Nợ, cần bút toán hoàn/đảo theo kết quả; không chỉ bỏ khoản giữ |

### 7.1. Ví dụ giữ tiền khi kỳ đến hạn

Tài khoản có số dư sổ cái và số dư khả dụng 30.000.000 đồng. Lịch có kỳ chuyển 8.000.000 đồng, phí 5.000 đồng. Khi kỳ đến hạn và được chấp nhận, ngân hàng giữ 8.005.000 đồng:

| Thành phần | Trước khi giữ | Sau khi giữ |
|---|---:|---:|
| Số dư sổ cái | 30.000.000 | 30.000.000 |
| Khoản giữ kỳ hiện tại | 0 | 8.005.000 |
| Số dư khả dụng | 30.000.000 | 21.995.000 |

Nếu kỳ bị hủy hợp lệ trước khi gửi và chưa ghi Nợ, ngân hàng giải phóng 8.005.000 đồng; số dư khả dụng trở lại 30.000.000 đồng. Nếu lệnh đã ghi Nợ, không giải phóng khoản giữ như thể chưa có bút toán; phải xử lý theo kết quả thanh toán.

### 7.2. Ghi sổ khi lệnh thành công

Giả sử chuyển tiền nội bộ 8.000.000 đồng và phí 5.000 đồng do bên gửi chịu. Bút toán minh họa:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng bên gửi | 8.005.000 |  |
| Tiền gửi khách hàng bên nhận |  | 8.000.000 |
| Thu nhập phí dịch vụ |  | 5.000 |
| **Tổng** | **8.005.000** | **8.005.000** |

Sau ghi sổ, khoản giữ tương ứng được tất toán. Không trừ thêm 8.005.000 đồng khỏi số dư khả dụng sau khi số dư sổ cái đã giảm theo bút toán.

### 7.3. Hủy trước khi ghi Nợ

Nếu kỳ bị hủy khi tiền chỉ đang giữ, không phát sinh bút toán ghi Nợ tiền chuyển. Hủy được xác nhận sẽ giải phóng khoản giữ. Nếu biểu phí có phí hủy riêng, chỉ thu khi điều khoản đã công bố và điều kiện phát sinh phí đã đạt; không giữ phí chuyển thành công nếu giao dịch chưa thực hiện và không có căn cứ.

### 7.4. Hủy sau khi đã ghi Nợ

Nếu tiền đã ghi Nợ và chuyển vào tài khoản clearing/chờ, việc hủy yêu cầu có thể tạo giao dịch hoàn trả/đảo. Bút toán hoàn phải liên kết với lệnh gốc và phản ánh số tiền thực tế được hoàn. Nếu tiền đã đến người hưởng, có thể cần yêu cầu thu hồi/hoàn trả qua ngân hàng nhận; không tự ghi Có lại toàn bộ cho bên gửi khi chưa có căn cứ.

### 7.5. Lô có kết quả một phần

Với lô nhiều dòng, khoản giữ phải được quản lý theo từng dòng hoặc phần nghĩa vụ xác định. Khi một số dòng thành công, tất toán khoản giữ và ghi sổ cho các dòng đó; các dòng bị hủy được giải phóng; các dòng chưa rõ tiếp tục bị kiểm soát theo trạng thái. Không giải phóng toàn bộ khoản giữ của lô khi vẫn còn dòng đang xử lý có khả năng thanh toán.

## 8. Quyền phê duyệt, hạn mức và xác thực thay đổi

Thay đổi lịch có thể làm thay đổi nghĩa vụ thanh toán, người nhận hoặc số tiền ghi Nợ. Vì vậy, quyền thay đổi lịch cần được kiểm soát tương tự quyền lập lệnh, đặc biệt với tài khoản doanh nghiệp và lịch trả lương/nhà cung cấp.

| Hành động | Kiểm soát cần áp dụng |
|---|---|
| Tạo lịch | Xác thực chủ thể, quyền lập, người hưởng, số tiền, tần suất, tài khoản nguồn và điều khoản |
| Thay đổi số tiền | Kiểm tra hạn mức giao dịch/kỳ, tổng lũy kế ngày và quyền phê duyệt theo số tiền mới |
| Đổi tài khoản nguồn | Xác minh quyền trên tài khoản mới, trạng thái, hạn mức và số dư khả dụng |
| Đổi người thụ hưởng | Xác thực thay đổi, kiểm tra danh sách người hưởng và yêu cầu duyệt lại nếu cần |
| Đổi ngày/tần suất | Kiểm tra giờ cắt, số kỳ phát sinh, tránh sinh trùng và quy tắc ngày nghỉ |
| Hủy kỳ | Xác minh người yêu cầu có quyền hủy kỳ đó; không hủy các kỳ khác ngoài phạm vi |
| Hủy lịch | Xác minh quyền dừng toàn lịch và ngày hiệu lực; xác định kỳ hiện tại có tiếp tục hay không |
| Hủy dòng lô | Kiểm tra quyền trên lô và phạm vi dòng; lưu người duyệt và kết quả từng dòng |

### 8.1. Tài khoản doanh nghiệp và nguyên tắc lập/duyệt

Người lập lịch có thể không có quyền tự duyệt thay đổi số tiền hoặc người thụ hưởng. Nếu cấu hình yêu cầu hai hoặc nhiều người duyệt, thay đổi trọng yếu phải đáp ứng đủ chữ ký theo ma trận quyền. Người duyệt cần thấy nội dung trước/sau và phạm vi kỳ bị ảnh hưởng.

Nếu lịch được duyệt cho số tiền 5.000.000 đồng nhưng sau đó tăng lên 50.000.000 đồng, phê duyệt cũ không tự động bao phủ số tiền mới. Tương tự, đổi người thụ hưởng hoặc tài khoản nguồn có thể làm mất hiệu lực phê duyệt cũ ngay cả khi số tiền không đổi.

### 8.2. Kiểm tra hạn mức tại thời điểm thực hiện

Việc tạo lịch thành công không bảo đảm mọi kỳ tương lai chắc chắn được thực hiện. Khi đến từng kỳ, ngân hàng cần kiểm tra lại trạng thái tài khoản, số dư khả dụng, hạn mức còn lại, phong tỏa, quyền giao dịch và điều kiện sản phẩm. Nếu hạn mức ngày đã được sử dụng bởi giao dịch khác, kỳ có thể bị từ chối hoặc chờ theo quy tắc.

Với lô, cần xác định hạn mức tính theo từng dòng, tổng lô hay tổng giao dịch trong ngày. Nếu kiểm tra theo tổng lô, hệ thống phải xác định rõ trường hợp một số dòng bị từ chối có làm thay đổi số tiền được phê duyệt còn lại hay không.

### 8.3. Thay đổi sau phê duyệt

Mọi thay đổi trường trọng yếu sau khi phê duyệt phải làm mất hiệu lực phê duyệt cũ đối với phần bị thay đổi và yêu cầu phê duyệt lại. Các trường trọng yếu thường gồm tài khoản nguồn, người hưởng, số tiền, đồng tiền, ngày thực hiện và cách phân bổ phí. Thay đổi mô tả không ảnh hưởng nghĩa vụ có thể không cần duyệt lại nếu chính sách quy định.

## 9. Retry, chống thực hiện trùng và hai lệnh hợp lệ

Khi kỳ đang xử lý, khách hàng hoặc hệ thống có thể gửi lại yêu cầu thay đổi/hủy do không nhận được phản hồi. Ngân hàng phải phân biệt retry cùng yêu cầu với yêu cầu mới và phân biệt một kỳ bị chạy lại với hai lịch/kỳ độc lập.

| Tình huống | Định danh | Xử lý đúng | Tác động tài chính |
|---|---|---|---|
| Retry yêu cầu hủy cùng kỳ | Cùng mã yêu cầu/khóa idempotency và mã kỳ | Trả trạng thái xử lý của yêu cầu hủy ban đầu | Không giải tỏa tiền hoặc đảo bút toán lần hai |
| Retry chạy cùng kỳ | Cùng mã lịch, mã occurrence và mã lệnh | Tra cứu kết quả hiện có; không tạo lệnh thanh toán thứ hai | Một lần ghi Nợ/ghi Có cho cùng nghĩa vụ |
| Hai kỳ độc lập của cùng lịch | Hai mã occurrence khác nhau | Xử lý từng kỳ theo ngày/số tiền/quy tắc | Có thể có hai lần chuyển tiền hợp lệ |
| Hai lịch độc lập cùng nội dung | Hai mã lịch riêng và chỉ thị riêng | Xử lý riêng theo từng lịch | Có thể trừ tiền hai lần nếu cả hai lệnh hợp lệ và đủ điều kiện |
| Retry tải lại cùng file lô | Cùng mã batch/phiên bản hoặc khóa nhận diện lô | Trả kết quả lô/dòng đã xử lý; không tạo bản sao thanh toán | Không ghi Nợ trùng |
| Hai lô được gửi riêng | Hai mã batch/phiên bản riêng và xác nhận riêng | Xử lý từng lô, kể cả nội dung giống nhau | Có thể phát sinh hai bộ giao dịch hợp lệ |

### 9.1. Retry cùng kỳ không tạo thêm lệnh

Lịch `SCH-1001` sinh kỳ `OCC-2026-12`, lệnh `PAY-9001` chuyển 5.000.000 đồng. Ngân hàng đã gửi lệnh nhưng phản hồi bị timeout. Tiến trình chạy lại cùng kỳ hoặc khách hàng bấm kiểm tra/gửi lại. Ngân hàng phải tra cứu `PAY-9001` và trả trạng thái hiện có; không tạo lệnh `PAY-9002` chỉ vì lần đầu chưa nhận phản hồi.

Nếu lệnh đã ghi Nợ hoặc đã thanh toán, không ghi Nợ lần hai. Nếu trạng thái chưa rõ, giữ hồ sơ ở `UNKNOWN`, tra cứu mã tham chiếu và đối soát trước khi quyết định bước tiếp theo.

### 9.2. Hai kỳ độc lập cùng số tiền

Một lịch chuyển 5.000.000 đồng vào ngày 5 và một lịch khác chuyển 5.000.000 đồng vào ngày 20 cho cùng người hưởng. Đây là hai lịch độc lập; nếu cả hai đến hạn và hợp lệ, ngân hàng phải thực hiện hai lần. Tương tự, kỳ tháng 12 và kỳ tháng 1 là hai occurrence riêng dù cùng số tiền và người nhận.

Không gộp hai kỳ thành một chỉ vì cùng số tiền/tài khoản. Ngược lại, không coi lần chạy lại của cùng occurrence là kỳ mới.

### 9.3. Định danh lô và từng dòng

Mỗi lô cần có mã batch và phiên bản; mỗi dòng có mã item ổn định trong phạm vi lô. Khi cùng lô được gửi lại, ngân hàng nhận diện từng dòng đã xử lý, chưa xử lý hoặc đang chờ. Nếu một dòng bị thay đổi số tiền/người hưởng nhưng vẫn dùng mã item cũ, phải phát hiện xung đột nội dung.

Hai dòng hợp lệ trong cùng lô có thể có cùng số tiền và cùng người hưởng nhưng vẫn là hai giao dịch độc lập nếu có mã item riêng và chỉ thị riêng. Không dùng số tiền/tài khoản làm khóa duy nhất để loại trùng.

### 9.4. Retry yêu cầu thay đổi/hủy

Yêu cầu thay đổi/hủy cần có mã riêng, liên kết mã lịch và mã kỳ. Nếu khách hàng gửi lại cùng yêu cầu do timeout, ngân hàng trả trạng thái đã tiếp nhận/đã hoàn tất của yêu cầu đó. Nếu khách hàng tạo yêu cầu mới với phạm vi khác, phải xác định yêu cầu nào có hiệu lực theo thứ tự và mốc khóa; không để hai yêu cầu cạnh tranh làm một kỳ vừa được hủy vừa được phát hành.

## 10. Xử lý kết quả chưa rõ và đối soát

Khi một kỳ đang `PROCESSING` nhưng không có phản hồi cuối, ngân hàng phải xác định lệnh đã rời hệ thống chưa, tiền đã bị ghi Nợ chưa, đối tác đã nhận lệnh chưa và có thể hủy được không. Timeout không phải bằng chứng lệnh thất bại hoặc hủy thành công.

### 10.1. Trình tự tra soát kỳ chưa rõ

1. Giữ nguyên mã lịch, mã occurrence, mã lệnh và khóa idempotency.
2. Kiểm tra trạng thái khoản giữ và sổ phụ tài khoản nguồn: chưa giữ, đang giữ hay đã ghi Nợ.
3. Tra cứu mã tham chiếu ở hệ thống thanh toán/đối tác để xác định đã nhận, đang xử lý, đã quyết toán hay bị từ chối.
4. Nếu đã hoàn tất, cập nhật kỳ thành công và tất toán khoản giữ tương ứng; không chạy lại lệnh.
5. Nếu bị từ chối cuối hoặc hủy được xác nhận, giải phóng khoản giữ hoặc ghi nhận hoàn trả theo mô hình hạch toán.
6. Nếu vẫn chưa rõ, giữ trạng thái `UNKNOWN`, mở ngoại lệ và tiếp tục tra soát theo thời hạn.
7. Chỉ tạo lệnh mới khi đã xác định lệnh cũ không thể thực hiện hoặc đã bị hủy/từ chối cuối, đồng thời có chỉ thị hợp lệ cho lần thực hiện mới.

### 10.2. Đối soát lịch và từng kỳ

Đối soát phải nối cấu hình lịch, phiên bản lịch, danh sách occurrence, lệnh thanh toán, bút toán, khoản giữ, kết quả hệ thống thanh toán và thông báo khách hàng.

| Nguồn | Nội dung cần đối chiếu |
|---|---|
| Hồ sơ lịch | Mã lịch, phiên bản, tần suất, ngày hiệu lực, ngày kết thúc, trạng thái và chỉ thị hủy/tạm dừng |
| Hồ sơ kỳ | Mã occurrence, ngày đến hạn, số tiền, người hưởng, tài khoản nguồn và trạng thái |
| Yêu cầu thay đổi/hủy | Mã yêu cầu, phạm vi, giá trị trước/sau, người yêu cầu, phê duyệt và thời điểm hiệu lực |
| Hồ sơ lệnh | Mã lệnh, khóa idempotency, nội dung đã chốt, trạng thái gửi và mã tham chiếu |
| Sổ phụ tài khoản nguồn | Khoản giữ, dòng ghi Nợ, phí và số dư trước/sau |
| Sổ phụ người hưởng | Dòng ghi Có, phí nhận và trạng thái ghi nhận |
| Sổ cái/clearing | Bút toán Nợ/Có, tài khoản trung gian và khoản hoàn/đảo |
| Hồ sơ lô | Mã batch, phiên bản, từng item, trạng thái và kết quả từng dòng |
| Nhật ký xử lý | Thời điểm chốt, retry, yêu cầu hủy, phản hồi đối tác và người xử lý |

### 10.3. Các sai lệch cần phát hiện

- Lịch đã hủy nhưng vẫn sinh kỳ mới sau ngày hiệu lực hủy.
- Lịch đã thay đổi nhưng kỳ tương lai vẫn dùng phiên bản cũ ngoài phạm vi cho phép.
- Kỳ hiện tại đã gửi nhưng hồ sơ bị sửa trực tiếp thành nội dung mới.
- Một occurrence tạo hai lệnh thanh toán do retry/chạy lại.
- Hai occurrence độc lập bị gộp thành một vì cùng số tiền/người hưởng.
- Yêu cầu hủy đã gửi nhưng kỳ bị đánh dấu `CANCELLED` khi chưa có xác nhận.
- Kỳ đã hủy nhưng khoản giữ chưa giải phóng hoặc giải phóng hai lần.
- Kỳ đã ghi Nợ nhưng bị xử lý như chưa ghi Nợ và tiếp tục trừ khoản giữ.
- Lô có dòng đã thành công nhưng bị đảo khi hủy toàn lô.
- Dòng lô bị thay đổi sau phê duyệt nhưng không yêu cầu duyệt lại.
- Số tiền ghi Nợ/ghi Có khác số tiền và phí đã chấp thuận.
- Giao dịch `UNKNOWN` bị tạo lệnh thay thế trước khi tra soát.
- Phí bị thu trùng hoặc không được hoàn theo điều khoản khi kỳ bị hủy.
- Số dư khả dụng không khớp danh mục khoản giữ/kỳ đang xử lý.

Mỗi ngoại lệ cần có mã lịch, mã kỳ, mã lệnh/dòng lô, số tiền, trạng thái từng hệ thống, khoản giữ/bút toán, yêu cầu thay đổi/hủy liên quan, đơn vị phụ trách, thời hạn và bằng chứng đóng. Không dùng bút toán tổng hợp để làm khớp số dư khi chưa xác định được kỳ hoặc dòng nguồn.

## 11. Tải cao, độ trễ và tính đúng của số dư

Lệnh theo lịch thường được xử lý theo đợt vào đầu ngày, cuối ngày hoặc giờ cắt lệnh. Lô trả lương/thanh toán nhà cung cấp có thể có số lượng lớn và nhiều dòng cùng tài khoản nguồn. Khi tải cao, ngân hàng phải giữ đúng thứ tự giữa thay đổi/hủy và phát hành kỳ, bảo đảm không có lệnh trùng và số dư khả dụng được tính nhất quán.

### 11.1. Độ trễ theo mốc nghiệp vụ

Theo dõi riêng:

- Thời gian tiếp nhận và xác thực yêu cầu thay đổi/hủy.
- Thời gian xác định phiên bản lịch và mốc khóa của kỳ hiện tại.
- Thời gian chốt danh sách occurrence đến hạn.
- Thời gian kiểm tra số dư/hạn mức và tạo khoản giữ.
- Thời gian phê duyệt lô/kỳ và gửi lệnh.
- Thời gian nhận xác nhận, kết quả thanh toán và kết quả hủy.
- Thời gian giải phóng khoản giữ, ghi sổ và cập nhật trạng thái từng dòng.
- Thời gian đối soát các kỳ `UNKNOWN` và đóng ngoại lệ.

Mục tiêu p95/p99 và thời hạn tối đa phải được xác định theo kênh, số lượng dòng lô, loại thanh toán và phụ thuộc đối tác. Phản hồi “đã nhận yêu cầu hủy” khác “đã hủy thành công”; “đã nhận lô” khác “mọi dòng đã thanh toán”. Khách hàng cần thấy trạng thái riêng của lịch, kỳ và từng dòng lô khi có kết quả một phần.

### 11.2. Tính đúng số dư khi nhiều kỳ cùng chạy

- Kiểm tra số dư khả dụng phải tính đến tất cả khoản giữ và lệnh đang xử lý trên cùng tài khoản nguồn.
- Các kỳ/lệnh độc lập không được cùng sử dụng một số dư cũ nếu tổng nghĩa vụ vượt số dư/hạn mức.
- Một occurrence chỉ tạo một khoản giữ và một lệnh thanh toán cho cùng nghĩa vụ.
- Khi kỳ bị hủy, chỉ giải phóng khoản giữ tương ứng với kỳ đó sau khi xác nhận hủy.
- Khi lệnh đã ghi Nợ, không tiếp tục trừ khoản giữ như một nghĩa vụ chưa ghi sổ.
- Khi một dòng lô thành công, không đảo dòng đó chỉ vì các dòng khác bị hủy/từ chối.
- Khi thay đổi số tiền, điều chỉnh khoản giữ theo chênh lệch và kiểm tra lại số dư/hạn mức trước khi phát hành.
- Khi đổi tài khoản nguồn, giải quyết khoản giữ cũ và tạo khoản giữ mới theo đúng trạng thái; không chiếm dụng cả hai tài khoản ngoài ý muốn.
- Phí phải được tính theo đúng phiên bản và chỉ thu một lần cho cùng lệnh.

### 11.3. Xử lý thay đổi/hủy đồng thời với tiến trình chạy kỳ

Nếu yêu cầu hủy và tiến trình phát hành cùng xảy ra, ngân hàng phải có quy tắc ưu tiên dựa trên thời điểm tiếp nhận hợp lệ và mốc khóa. Kết quả phải xác định duy nhất: hoặc yêu cầu hủy được chấp nhận trước khi lệnh phát hành, hoặc lệnh đã phát hành và yêu cầu hủy trở thành yêu cầu hủy/thu hồi riêng. Không được vừa báo đã hủy kỳ vừa gửi lệnh thanh toán cho kỳ đó.

Nếu thay đổi lịch đến sau khi kỳ đã được chốt, phiên bản mới chỉ áp dụng từ kỳ hiệu lực tiếp theo. Việc ghi nhận phải lưu thời điểm tiếp nhận, thời điểm chốt kỳ, phiên bản lịch được sử dụng và kết quả xử lý. Trường hợp đồng thời có nhiều yêu cầu, thứ tự áp dụng phải rõ ràng và có thể tra cứu.

### 11.4. Đối soát cuối ngày

Cuối ngày cần đối chiếu số lịch đến hạn, số kỳ được tạo, số kỳ bị bỏ qua/hủy, số lệnh đã gửi, số lệnh thành công, bị từ chối, đang chờ và chưa rõ; tổng tiền giữ, tổng ghi Nợ/Có, phí và số tiền đã giải phóng. Với lô, phải đối chiếu từng dòng và tổng lô.

Danh sách ngoại lệ phải có tuổi ngoại lệ và đơn vị chịu trách nhiệm. Không chốt lô thành công khi còn dòng chưa rõ mà không có trạng thái và kế hoạch xử lý. Không coi lịch đã hủy là đã xử lý xong nếu vẫn còn kỳ hiện tại đang gửi hoặc khoản giữ chưa được giải quyết.

## 12. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Khách hàng thay đổi số tiền lịch trước khi kỳ được tạo | Phiên bản lịch mới lưu giá trị trước/sau và ngày hiệu lực; kỳ tương lai dùng số tiền mới |
| AC-02 | Khách hàng đổi số tiền sau khi kỳ đã được tạo nhưng chưa phê duyệt | Kỳ được cập nhật theo quyền; kết quả kiểm tra cũ được đánh giá lại; lưu lịch sử |
| AC-03 | Khách hàng đổi số tiền sau khi kỳ đã phê duyệt nhưng chưa gửi | Phê duyệt cũ mất hiệu lực với nội dung thay đổi; yêu cầu xác thực/phê duyệt lại |
| AC-04 | Khách hàng đổi số tiền sau khi lệnh đã gửi | Không sửa trực tiếp lệnh đã gửi; xử lý yêu cầu hủy nếu còn được phép và áp dụng thay đổi cho kỳ tương lai |
| AC-05 | Khách hàng đổi ngày thực hiện sang ngày nghỉ/lễ | Áp dụng quy tắc ngày làm việc/ngày giá trị; không tự dịch ngày ngoài điều khoản |
| AC-06 | Khách hàng đổi tài khoản nguồn trước khi kỳ phát hành | Kiểm tra quyền, trạng thái, số dư và hạn mức tài khoản mới; khoản giữ cũ được giải quyết đúng |
| AC-07 | Khách hàng đổi người thụ hưởng sau khi lệnh đã gửi | Không sửa người hưởng trong lệnh cũ; yêu cầu hủy/thu hồi riêng nếu hỗ trợ và lưu xác nhận |
| AC-08 | Khách hàng yêu cầu hủy toàn lịch khi chưa có kỳ hiện tại | Dừng tạo kỳ tương lai từ ngày hiệu lực; lịch sử các kỳ đã hoàn tất vẫn được giữ |
| AC-09 | Khách hàng hủy lịch khi kỳ hiện tại đang chờ phê duyệt | Dừng các kỳ tương lai; xử lý kỳ hiện tại đúng phạm vi khách hàng chọn và quyền hủy |
| AC-10 | Khách hàng chỉ hủy một kỳ nhưng giữ lịch | Chỉ occurrence được chỉ định chuyển sang hủy; các kỳ sau tiếp tục theo phiên bản lịch còn hiệu lực |
| AC-11 | Khách hàng chọn bỏ qua một kỳ | Kỳ được đánh dấu `SKIPPED`/tương đương; không tạo giao dịch thanh toán; kỳ sau vẫn theo lịch |
| AC-12 | Khách hàng tạm dừng lịch trong ba kỳ rồi tiếp tục | Các kỳ trong thời gian tạm dừng không chạy; quy tắc tiếp tục không tự chạy bù nếu chưa được chọn |
| AC-13 | Kỳ đã giữ tiền nhưng chưa gửi được hủy hợp lệ | Giải phóng đúng khoản giữ; số dư sổ cái không đổi nếu chưa ghi Nợ |
| AC-14 | Yêu cầu hủy đã gửi sang đối tác nhưng chưa có xác nhận | Giữ trạng thái `CANCEL_REQUESTED`; không đánh dấu hủy hoàn tất hoặc giải phóng tiền chỉ vì đã gửi yêu cầu |
| AC-15 | Kỳ đã hoàn tất rồi khách hàng yêu cầu hủy | Không xóa/đảo tự động; chuyển quy trình hoàn trả/thu hồi nếu có căn cứ |
| AC-16 | Lệnh timeout sau khi đã gửi và khách hàng yêu cầu chạy lại kỳ | Tra cứu cùng mã lệnh/occurrence; không tạo lệnh mới trước khi rõ kết quả |
| AC-17 | Retry cùng mã yêu cầu hủy sau khi lần đầu đã thành công | Trả trạng thái cũ; không giải phóng khoản giữ hoặc đảo bút toán lần hai |
| AC-18 | Hai lịch độc lập cùng số tiền, tài khoản nguồn và người hưởng | Xử lý hai lịch riêng theo mã lịch/kỳ; nếu hợp lệ có thể tạo hai lần ghi Nợ/Có |
| AC-19 | Hai kỳ khác nhau của cùng lịch cùng đến hạn do quy tắc chạy bù | Mỗi kỳ có mã occurrence riêng; kiểm tra số dư/hạn mức và phê duyệt riêng; không gộp nhầm |
| AC-20 | Một lô có 60 dòng thành công, 20 dòng đang xử lý và 20 dòng chưa gửi; khách hàng yêu cầu hủy | Giữ kết quả 60 dòng; yêu cầu hủy/tra soát 20 dòng đang xử lý; dừng 20 dòng chưa gửi và giải phóng khoản giữ sau xác nhận |
| AC-21 | Khách hàng hủy một dòng trong lô trước khi gửi | Chỉ dòng được chọn bị hủy; dòng khác tiếp tục; trạng thái tổng lô phản ánh kết quả một phần |
| AC-22 | Một dòng lô đã ghi Nợ/Có nhưng khách hàng hủy toàn lô | Không đảo dòng đã hoàn tất; xử lý các dòng còn lại theo trạng thái riêng |
| AC-23 | Tải lại cùng file lô/mã batch sau timeout | Nhận diện cùng batch/phiên bản; trả trạng thái các dòng đã xử lý; không tạo giao dịch trùng |
| AC-24 | Hai lô riêng có nội dung giống nhau nhưng mã batch khác và được xác nhận riêng | Xử lý độc lập theo từng lô; không tự gộp chỉ vì nội dung giống nhau |
| AC-25 | Cùng mã item lô nhưng thay số tiền/người hưởng | Phát hiện xung đột nội dung; không sửa dòng đã được phê duyệt/gửi |
| AC-26 | Một kỳ bị từ chối do không đủ số dư | Không ghi Nợ tiền chuyển; giải phóng khoản giữ nếu có; xử lý kỳ tiếp theo theo chính sách retry/skip |
| AC-27 | Tài khoản nguồn bị phong tỏa trước ngày thực hiện | Kiểm tra phạm vi hạn chế; không thực hiện ghi Nợ trái căn cứ; lưu lý do và trạng thái kỳ |
| AC-28 | Số tiền lịch tăng làm vượt hạn mức hoặc số dư khả dụng | Không phát hành kỳ mới với số tiền vượt; yêu cầu xử lý theo hạn mức/phê duyệt và lưu kết quả |
| AC-29 | Thay đổi trường trọng yếu sau phê duyệt | Yêu cầu phê duyệt lại; không dùng phê duyệt cũ cho tài khoản/người hưởng/số tiền mới |
| AC-30 | Yêu cầu hủy và tiến trình phát hành đến đồng thời | Chỉ có một kết quả theo mốc khóa/thứ tự tiếp nhận; không vừa đánh dấu hủy vừa gửi lệnh |
| AC-31 | Kỳ đã ghi Nợ nhưng bị hủy/hoàn trả theo căn cứ | Bút toán hoàn/đảo liên kết lệnh gốc; số dư và phí phản ánh số tiền thực hoàn |
| AC-32 | Đối soát phát hiện kỳ bị hủy nhưng khoản giữ còn hiệu lực | Tạo ngoại lệ và giải phóng đúng một lần sau xác nhận; số dư khả dụng khớp |
| AC-33 | Đối soát phát hiện một occurrence tạo hai lệnh | Xác định giao dịch đã thực hiện, ngăn xử lý tiếp và điều chỉnh/hoàn trả giao dịch trùng theo thẩm quyền |
| AC-34 | Tải cao với nhiều lịch cùng tài khoản nguồn | Số dư/hạn mức được kiểm tra nhất quán; không chấp nhận tổng nghĩa vụ vượt số dư/hạn mức trái phép |
| AC-35 | Tải cao có nhiều retry cùng occurrence hoặc batch | Mỗi kỳ/dòng chỉ tạo một nghĩa vụ thanh toán; trạng thái từng dòng và tổng lô nhất quán; p95/p99 theo mục tiêu |
| AC-36 | Cuối ngày còn kỳ `UNKNOWN` hoặc yêu cầu hủy chờ phản hồi | Có danh sách mã lịch/kỳ/lệnh, số tiền, khoản giữ/bút toán, tuổi ngoại lệ và đơn vị phụ trách; không tự kết luận thành công/hủy |

### Checklist dữ liệu cần có để tra soát

- Mã lịch, phiên bản lịch, ngày hiệu lực, tần suất, ngày kết thúc và trạng thái.
- Mã occurrence/kỳ, ngày đến hạn, giờ cắt, thời điểm chốt và phiên bản lịch được dùng.
- Mã lệnh thanh toán, khóa idempotency, mã tham chiếu đối tác và trạng thái từng chặng.
- Tài khoản nguồn, người hưởng, số tiền, đồng tiền, phí và phương thức thu.
- Mã yêu cầu thay đổi/hủy, phạm vi, giá trị trước/sau, thời điểm tiếp nhận và ngày hiệu lực.
- Người lập, người xác thực, người phê duyệt, quyền/hạn mức và lịch sử phê duyệt lại.
- Số dư sổ cái, số dư khả dụng, khoản giữ, số tiền đã ghi Nợ/Có và tài khoản đối ứng.
- Mã batch, phiên bản lô, mã item từng dòng và trạng thái từng dòng nếu là thanh toán theo lô.
- Lịch sử retry, hủy, thu hồi, từ chối, hoàn trả và phản hồi của hệ thống thanh toán.
- Kết quả đối soát, tuổi ngoại lệ, đơn vị phụ trách và bằng chứng đóng.

Khi các dữ liệu này liên kết đầy đủ, ngân hàng có thể xác định thay đổi nào được áp dụng cho kỳ hiện tại hay kỳ tương lai, lệnh nào còn có thể hủy, tiền nào đang bị giữ hoặc đã ghi sổ và từng dòng lô đã đạt kết quả gì. Hủy lịch không xóa giao dịch đã hoàn tất; yêu cầu hủy đang chờ không đồng nghĩa đã hủy thành công; retry cùng kỳ không tạo thêm lệnh, còn hai kỳ/lịch/lô độc lập vẫn được xử lý riêng theo chỉ thị và quyền phê duyệt.
