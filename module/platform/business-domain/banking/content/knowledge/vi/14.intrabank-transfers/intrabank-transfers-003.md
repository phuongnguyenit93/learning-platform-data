# Kiểm tra tài khoản nhận tiền trước khi chấp nhận lệnh

## 1. Mục đích và phạm vi kiểm tra

Trong chuyển tiền nội bộ, tài khoản nguồn và tài khoản nhận đều được quản lý tại cùng ngân hàng. Trước khi chấp nhận lệnh, ngân hàng phải xác định tài khoản nhận có đúng định danh, đúng loại sản phẩm và **được phép nhận khoản ghi Có theo loại giao dịch đang yêu cầu** hay không.

Một số tài khoản tồn tại nhưng không thể nhận mọi loại tiền hoặc mọi loại giao dịch. Ví dụ, tài khoản đã đóng không nhận ghi Có thông thường; tài khoản đang bị hạn chế có thể chỉ cấm ghi Nợ nhưng vẫn nhận tiền; tài khoản tiền gửi có kỳ hạn không nhất thiết nhận được khoản chuyển đến như tài khoản thanh toán; tài khoản vay có thể chỉ nhận khoản thu nợ theo đúng mã hợp đồng. Vì vậy, chỉ kiểm tra số tài khoản có tồn tại là chưa đủ.

Bài này tập trung vào kiểm tra bên nhận trong chuyển tiền nội bộ. Ngân hàng vẫn phải kiểm tra riêng tài khoản nguồn, quyền lập/duyệt, số dư khả dụng, hạn mức và các điều kiện thanh toán khác. Kết quả hợp lệ của tài khoản nhận không tự động làm cho toàn bộ lệnh chuyển tiền được chấp nhận.

Các câu hỏi nghiệp vụ cần trả lời:

- Số tài khoản hoặc định danh nhận có ánh xạ đến đúng một tài khoản nội bộ không?
- Tên người thụ hưởng có phù hợp với thông tin tài khoản và yêu cầu chuyển tiền không?
- Tài khoản đang hoạt động, đã đóng, không hoạt động hay đang bị hạn chế?
- Hạn chế hiện tại có cấm ghi Có, cấm riêng loại giao dịch này hay chỉ hạn chế chủ tài khoản rút/sử dụng tiền sau khi nhận?
- Loại tài khoản, đồng tiền và mục đích thanh toán có phù hợp với khoản tiền đến không?
- Có yêu cầu xác minh bổ sung, kiểm soát tuân thủ hoặc phê duyệt đặc biệt không?
- Kết quả kiểm tra có còn hiệu lực tại thời điểm ghi sổ không?
- Nếu trạng thái tài khoản thay đổi hoặc kết quả giao dịch chưa rõ, ngân hàng giữ, từ chối hay tra soát như thế nào?

## 2. Dữ liệu cần có của người thụ hưởng

### 2.1. Thông tin định danh nhận tiền

Một lệnh chuyển nội bộ thường cần các thông tin sau:

| Trường thông tin | Mục đích kiểm tra |
|---|---|
| Số tài khoản nhận | Tra cứu tài khoản đích trong ngân hàng |
| Mã ngân hàng/đơn vị nội bộ (nếu có) | Xác định đúng hệ thống, chi nhánh hoặc phân vùng tài khoản |
| Tên người thụ hưởng | Đối chiếu với tên chủ tài khoản hoặc tên pháp lý của tổ chức |
| Đồng tiền tài khoản nhận | Xác định có thể ghi Có trực tiếp hay cần nghiệp vụ quy đổi được hỗ trợ |
| Loại tài khoản/sản phẩm | Xác định quy tắc nhận tiền và hạch toán |
| Số tiền, đồng tiền lệnh | Kiểm tra giới hạn nhận và khả năng ghi Có |
| Nội dung/mục đích chuyển tiền | Phục vụ phân loại, kiểm soát và quy tắc sản phẩm |
| Mã tham chiếu lệnh | Định danh yêu cầu để truy vấn trạng thái và chống ghi nhận trùng |

Nếu người gửi chọn người thụ hưởng đã lưu, ngân hàng vẫn phải kiểm tra định danh tài khoản tại thời điểm tạo lệnh. Danh sách người thụ hưởng đã lưu chỉ là dữ liệu hướng dẫn nhập lệnh; tài khoản có thể đã đóng, thay đổi trạng thái hoặc bị hạn chế kể từ lần lưu trước.

### 2.2. Chuẩn hóa dữ liệu đầu vào

Trước khi tra cứu, ngân hàng chuẩn hóa các trường theo quy tắc đã công bố:

- Loại bỏ khoảng trắng hoặc ký tự phân cách không có ý nghĩa trong số tài khoản.
- Kiểm tra độ dài, tập ký tự, tiền tố và chữ số kiểm tra nếu cấu trúc tài khoản có quy định.
- Chuẩn hóa mã đồng tiền theo danh mục ngân hàng.
- Chuẩn hóa tên để so sánh nhưng vẫn giữ nguyên tên pháp lý gốc để hiển thị/chứng từ.
- Xác định số tài khoản là tài khoản thanh toán, tài khoản vay, tài khoản thẻ, tài khoản chuyên thu hay mã định danh phụ.

Không tự sửa số tài khoản gần giống, đổi một chữ số hoặc đoán tài khoản từ tên người nhận. Nếu định danh không hợp lệ hoặc không ánh xạ duy nhất, yêu cầu người gửi nhập lại hoặc chọn đúng người thụ hưởng.

### 2.3. Tài khoản thật và định danh thay thế

Một số kênh cho phép chuyển tiền bằng số điện thoại, mã khách hàng, mã QR, alias hoặc mã tài khoản ảo. Ngân hàng phải phân giải định danh thay thế về tài khoản đích có hiệu lực, đồng thời kiểm tra:

- Alias đã được đăng ký và xác thực cho chủ thể nào.
- Alias còn hiệu lực, chưa bị thu hồi hoặc chuyển sang tài khoản khác.
- Ánh xạ trả về một tài khoản đích duy nhất tại thời điểm tra cứu.
- Người gửi được hiển thị đủ thông tin xác nhận theo chính sách bảo mật.
- Mã tài khoản ảo có thể nhận đúng loại giao dịch và được hạch toán về đúng hợp đồng/khách hàng.

Không coi alias là chủ tài khoản. Khi alias được đổi hoặc thu hồi, các lệnh mới phải dùng ánh xạ hiện tại; giao dịch cũ vẫn phải giữ nguyên tài khoản đích đã xác nhận lúc tiếp nhận.

## 3. Xác minh tài khoản nhận tồn tại và đúng chủ thể

### 3.1. Tra cứu tài khoản nội bộ

Ngân hàng tra cứu theo định danh tài khoản trong nguồn dữ liệu có thẩm quyền. Kết quả phải xác định được tối thiểu:

- Tài khoản có tồn tại và thuộc ngân hàng đang xử lý không.
- Tài khoản có trạng thái cho phép nhận tiền không.
- Chủ tài khoản là cá nhân, tổ chức hay chủ thể khác.
- Tên chủ tài khoản hoặc tên hiển thị hợp lệ.
- Đồng tiền, loại sản phẩm và các điều kiện nhận ghi Có.
- Các hạn chế có hiệu lực tác động đến khoản ghi Có dự kiến.

Nếu số tài khoản không tồn tại, không được tạo một khoản ghi Có tạm vào tài khoản gần giống. Nếu dữ liệu tra cứu không sẵn sàng hoặc không đủ mới để kết luận, lệnh phải ở trạng thái chờ xác minh hoặc bị từ chối tạm thời theo chính sách; không suy diễn từ kết quả cache cũ.

### 3.2. Đối chiếu tên người thụ hưởng

Ngân hàng cần xác định cách so sánh tên theo loại khách hàng và dữ liệu đã xác minh:

- Cá nhân: họ tên trên hồ sơ định danh, tên giao dịch được ngân hàng chấp nhận và các trường hợp thay đổi tên hợp lệ.
- Tổ chức: tên pháp lý, tên giao dịch hoặc tên viết tắt đã được đăng ký.
- Tài khoản đồng sở hữu: tên hiển thị và quy tắc xác nhận theo cấu hình sản phẩm.
- Tài khoản chuyên thu/ảo: tên người thụ hưởng có thể là tên tổ chức nhận tiền hoặc mã tham chiếu hợp đồng, theo quy tắc sản phẩm.

Kết quả so sánh có thể được chia thành khớp, khớp theo quy tắc chuẩn hóa, không khớp hoặc không thể xác minh. Các khác biệt như dấu tiếng Việt, thứ tự họ tên, tên viết tắt hoặc tên pháp lý cũ/mới phải được xử lý theo quy tắc được ngân hàng phê duyệt; không tự bỏ qua khác biệt trọng yếu.

Việc hiển thị tên để người gửi xác nhận giúp giảm chuyển nhầm, nhưng không thay thế xác minh quyền lập lệnh của tài khoản nguồn, không chứng minh người gửi có quan hệ với người nhận và không phải sự đồng ý của người thụ hưởng đối với giao dịch.

### 3.3. Bảo vệ dữ liệu người thụ hưởng

Ngân hàng chỉ hiển thị thông tin cần thiết để người gửi xác nhận đúng người nhận, ví dụ tên đã che bớt hoặc tên tổ chức theo chính sách kênh. Không cung cấp số dư, số điện thoại, địa chỉ, tình trạng phong tỏa, nguyên nhân khóa tài khoản hoặc thông tin nhạy cảm khác.

Đối với truy vấn không có xác thực hoặc có dấu hiệu dò số tài khoản, ngân hàng cần giới hạn số lần tra cứu và thông điệp trả về. Không để API xác minh trở thành công cụ liệt kê tài khoản đang tồn tại. Thông điệp cho người dùng cần đủ hướng dẫn sửa lệnh nhưng không tiết lộ thông tin vượt quyền.

## 4. Kiểm tra trạng thái và khả năng nhận ghi Có

### 4.1. Phân biệt trạng thái tài khoản

Trạng thái chung của tài khoản không đủ để quyết định khả năng nhận tiền. Cần kiểm tra trạng thái và quyền giao dịch theo chiều ghi Có:

| Trạng thái/tình huống | Cách đánh giá đối với lệnh ghi Có nội bộ |
|---|---|
| Đang hoạt động | Có thể nhận nếu loại tiền, sản phẩm, hạn mức và kiểm soát khác đều phù hợp |
| Mới mở/chưa kích hoạt đầy đủ | Kiểm tra trạng thái cho phép nhận tiền; có sản phẩm chỉ cho phép nhận/nộp nhưng chưa cho rút |
| Không hoạt động/ngủ đông | Xác định quy tắc nhận tiền; có thể nhận nhưng tiền bị giữ hoặc cần xác minh trước khi sử dụng |
| Đã đóng/tất toán | Không nhận ghi Có thông thường; xử lý từ chối hoặc hoàn trả theo quy trình |
| Tạm khóa theo yêu cầu khách hàng | Xác định khóa có cấm ghi Có hay chỉ khóa kênh/ghi Nợ |
| Phong tỏa một phần | Kiểm tra số tiền và chiều giao dịch bị hạn chế; không mặc định mọi ghi Có đều bị cấm |
| Phong tỏa toàn bộ ghi Nợ | Có thể vẫn nhận tiền nếu căn cứ cho phép ghi Có; số tiền nhận có thể tiếp tục bị hạn chế |
| Phong tỏa cả ghi Nợ và ghi Có | Không ghi Có vào tài khoản nếu căn cứ yêu cầu cấm; xử lý tiền đến theo chỉ dẫn |
| Bị hạn chế theo quyết định/cảnh báo tuân thủ | Áp dụng đúng phạm vi, thời hạn và quyền phê duyệt; có thể chuyển kiểm tra thủ công |
| Đang chuyển đổi sản phẩm hoặc thay đổi chủ tài khoản | Xác minh thời điểm hiệu lực và tài khoản nhận tiền hợp lệ trong giai đoạn chuyển tiếp |

Không suy ra tài khoản “khóa” luôn không nhận tiền. Khóa thẻ, khóa đăng nhập ngân hàng số, khóa ghi Nợ và phong tỏa ghi Có là những biện pháp khác nhau. Phải kiểm tra đúng loại hạn chế và phạm vi giao dịch.

### 4.2. Phân biệt cấm ghi Có và hạn chế sử dụng tiền sau khi nhận

Một số căn cứ chỉ hạn chế chủ tài khoản rút/chuyển tiền sau khi tiền đã ghi Có. Trong trường hợp đó, khoản chuyển nội bộ có thể được ghi Có nhưng số dư khả dụng không tăng tương ứng hoặc phần tiền mới ghi Có tiếp tục bị phong tỏa.

Ví dụ tài khoản nhận có số dư ghi sổ 20 triệu đồng, đang bị phong tỏa ghi Nợ 10 triệu đồng nhưng vẫn được nhận tiền. Lệnh chuyển nội bộ 5 triệu đồng được ghi Có hợp lệ:

- Số dư ghi sổ tăng từ 20 lên 25 triệu đồng.
- Nếu phong tỏa 10 triệu đồng tiếp tục áp dụng cho tổng số dư và không có hạn chế khác, số dư khả dụng là 15 triệu đồng.
- Không ghi Nợ tài khoản nhận hoặc tự động hoàn trả 5 triệu chỉ vì chủ tài khoản chưa được phép rút tiền.

Ngược lại, nếu căn cứ cấm ghi Có, lệnh không được hạch toán vào tài khoản nhận. Ngân hàng phải xử lý theo chỉ dẫn pháp lý/sản phẩm, ví dụ từ chối trước khi ghi Nợ nguồn, hoặc hoàn trả nếu đã nhận tiền vào tài khoản trung gian.

### 4.3. Kiểm tra loại tài khoản và mục đích nhận

| Loại tài khoản đích | Kiểm tra bổ sung |
|---|---|
| Tài khoản thanh toán | Được nhận chuyển tiền nội bộ, đúng đồng tiền và trạng thái ghi Có |
| Tài khoản tiết kiệm không kỳ hạn | Sản phẩm có cho phép nhận chuyển khoản trực tiếp hay phải qua tài khoản thanh toán liên kết |
| Tiền gửi có kỳ hạn | Có được ghi tăng gốc ngoài ngày mở/tái tục hay không; thông thường phải theo quy tắc sản phẩm riêng |
| Tài khoản vay/thu nợ | Mã hợp đồng vay, kỳ phải thu, số tiền được phân bổ vào gốc/lãi/phí và thứ tự phân bổ |
| Tài khoản thẻ tín dụng | Mã thẻ/hợp đồng, hạn mức, số dư nợ và quy tắc ghi nhận thanh toán thẻ |
| Tài khoản chuyên thu/ảo | Mã hóa đơn/hợp đồng, trạng thái khoản phải thu và quy tắc phân bổ tiền |
| Tài khoản ký quỹ/escrow | Mục đích ký quỹ, bên thụ hưởng và điều kiện giải ngân/ghi Có |
| Tài khoản đồng sở hữu | Quy tắc nhận tiền và quyền quản lý theo hợp đồng; không tự suy diễn quyền từ một người đồng sở hữu |

Nếu tài khoản đích là tài khoản vay hoặc thẻ, ghi Có có thể được phân bổ vào nghĩa vụ nợ thay vì tạo số dư tiền gửi có thể rút. Người gửi cần thấy đúng tên sản phẩm và kết quả dự kiến. Không cho phép chuyển nhầm vào tài khoản kỹ thuật/thu hộ chỉ vì mã tài khoản có cấu trúc hợp lệ.

### 4.4. Kiểm tra đồng tiền

Ngân hàng xác định đồng tiền lệnh và đồng tiền tài khoản nhận:

- Nếu cùng đồng tiền, ghi Có theo đúng số tiền lệnh, sau khi kiểm tra điều kiện sản phẩm.
- Nếu khác đồng tiền, chỉ chấp nhận khi sản phẩm hỗ trợ chuyển đổi; phải có tỷ giá, chiều mua/bán, phí, số tiền ghi Có và xác nhận của khách hàng.
- Nếu tài khoản đích không hỗ trợ đồng tiền hoặc không có cơ chế chuyển đổi, từ chối hoặc yêu cầu người gửi chọn tài khoản phù hợp.

Không tự đổi tiền theo tỷ giá nội bộ mà không hiển thị và lấy xác nhận cần thiết. Số tiền ghi Nợ tài khoản nguồn và số tiền ghi Có tài khoản nhận phải được xác định rõ trước khi chấp nhận.

## 5. Giới hạn nhận tiền và kiểm soát tuân thủ

### 5.1. Hạn mức và điều kiện sản phẩm

Tài khoản nhận có thể chịu giới hạn theo loại sản phẩm, trạng thái KYC, số tiền tối đa một giao dịch, tổng nhận trong ngày, số lượng giao dịch hoặc điều kiện hợp đồng. Ngân hàng cần phân biệt:

- Hạn mức ghi Có của tài khoản nhận.
- Hạn mức của kênh chuyển tiền hoặc loại giao dịch.
- Hạn mức theo hồ sơ khách hàng/loại sản phẩm.
- Số tiền được ghi Có nhưng bị giữ lại, phong tỏa hoặc phân bổ vào khoản phải thu.

Nếu số tiền vượt hạn mức nhận, kết quả phải theo quy tắc: từ chối toàn bộ, chờ phê duyệt hoặc chuyển sang tài khoản/sản phẩm khác khi khách hàng chủ động xác nhận. Không tự chia một lệnh thành nhiều khoản ghi Có để lách hạn mức.

### 5.2. Kiểm tra tuân thủ và dấu hiệu bất thường

Tùy loại giao dịch, ngân hàng áp dụng kiểm soát theo chính sách và quy định có liên quan, ví dụ sàng lọc danh sách hạn chế, theo dõi giao dịch bất thường, kiểm tra thông tin người gửi/người nhận hoặc xác minh nguồn tiền khi cần.

Kết quả kiểm soát có thể là cho phép tiếp tục, yêu cầu bổ sung thông tin, chuyển kiểm tra thủ công hoặc từ chối theo căn cứ. Không dùng một cờ cảnh báo chưa được đánh giá làm lý do tự động phong tỏa vô thời hạn. Cũng không bỏ qua cảnh báo bắt buộc chỉ vì chuyển tiền cùng một ngân hàng.

Thông điệp trả cho người gửi phải tuân thủ nguyên tắc bảo mật. Có thể hiển thị “giao dịch cần xác minh thêm” thay vì tiết lộ chi tiết cảnh báo, danh sách sàng lọc hoặc hồ sơ nội bộ.

### 5.3. Kiểm tra quan hệ giữa người gửi và người nhận

Chuyển tiền nội bộ có thể là chuyển giữa hai tài khoản cùng một khách hàng hoặc giữa hai khách hàng khác nhau. Ngân hàng cần phân biệt:

- Tài khoản cùng chủ: vẫn phải kiểm tra quyền giao dịch và trạng thái cả hai tài khoản.
- Tài khoản khác chủ: đối chiếu tên người thụ hưởng và thông tin người gửi đã xác thực.
- Tài khoản tổ chức: xác định tài khoản đích có phải tài khoản chuyên thu hoặc tài khoản được chỉ định không.
- Giao dịch theo hợp đồng: kiểm tra mã khoản vay, mã hóa đơn hoặc tham chiếu được yêu cầu.

Việc hai tài khoản cùng CIF không miễn kiểm tra tài khoản nhận. Tương tự, khác CIF không tự làm giao dịch bất hợp lệ nếu người gửi có quyền và giao dịch đáp ứng quy định.

## 6. Kết quả kiểm tra và quyết định chấp nhận lệnh

### 6.1. Các trạng thái kết quả

Kết quả kiểm tra tài khoản nhận nên phân biệt rõ:

| Kết quả | Ý nghĩa | Hướng xử lý |
|---|---|---|
| Hợp lệ/đủ điều kiện ghi Có | Tài khoản được xác minh, sản phẩm và trạng thái cho phép nhận | Tiếp tục kiểm tra nguồn, quyền, số dư, hạn mức và phê duyệt |
| Không tồn tại/định danh sai | Không tìm thấy tài khoản hoặc alias không ánh xạ hợp lệ | Từ chối; yêu cầu người gửi kiểm tra lại thông tin |
| Không được phép nhận | Tài khoản đóng hoặc căn cứ hiện hành cấm ghi Có loại giao dịch này | Từ chối/chuyển xử lý theo căn cứ; không ghi Nợ nguồn nếu chưa chấp nhận tài chính |
| Sai loại tài khoản/sản phẩm | Tài khoản không nhận được loại chuyển tiền đang yêu cầu | Hướng dẫn chọn đúng tài khoản hoặc kênh sản phẩm |
| Không khớp thông tin người thụ hưởng | Tên hoặc chủ thể không đáp ứng quy tắc xác nhận | Yêu cầu xác nhận lại hoặc từ chối theo mức độ sai lệch |
| Vượt hạn mức nhận | Số tiền hoặc tần suất vượt giới hạn áp dụng | Từ chối toàn bộ hoặc chuyển phê duyệt nếu chính sách cho phép |
| Cần xác minh thêm | Dữ liệu không đủ, trạng thái chưa rõ hoặc kiểm soát tuân thủ cần rà soát | Chuyển trạng thái chờ; chưa ghi Nợ/ghi Có cuối cùng |
| Dịch vụ tra cứu không sẵn sàng | Không thể xác minh trạng thái hiện tại | Thử lại truy vấn có kiểm soát hoặc báo tạm thời chưa xử lý được |

Không gộp “không tồn tại”, “đã đóng” và “đang bị phong tỏa” thành một kết quả nội bộ vì cách xử lý tiền khác nhau. Tuy nhiên, nội dung hiển thị cho người gửi có thể được giới hạn để bảo vệ thông tin khách hàng.

### 6.2. Điều kiện chấp nhận lệnh

Chỉ chấp nhận lệnh khi tối thiểu các điều kiện sau đều đạt:

1. Tài khoản đích được xác định duy nhất và thông tin nhận tiền hợp lệ.
2. Tên/chủ thể nhận đáp ứng quy tắc xác nhận áp dụng.
3. Tài khoản đích được phép nhận đúng loại giao dịch, loại tiền và số tiền.
4. Không có hạn chế ghi Có đang hiệu lực cấm giao dịch.
5. Hạn mức nhận và kiểm soát tuân thủ đáp ứng hoặc đã được phê duyệt ngoại lệ.
6. Tài khoản nguồn, người lập/duyệt, số dư khả dụng và hạn mức gửi cũng hợp lệ.
7. Khách hàng đã xác nhận số tiền, người thụ hưởng, phí/tỷ giá nếu có.
8. Mã lệnh được ghi nhận duy nhất để tránh tạo giao dịch trùng.

“Chấp nhận lệnh” phải có định nghĩa rõ trong sản phẩm. Một số kênh có thể xác nhận đã tiếp nhận yêu cầu nhưng giao dịch còn chờ kiểm tra cuối; trạng thái này không được trình bày như đã chuyển tiền thành công. Ngân hàng phải phân biệt đã nhận yêu cầu, đã chấp nhận nghiệp vụ, đã giữ tiền, đã ghi Nợ, đã ghi Có và hoàn tất.

### 6.3. Thời hạn hiệu lực của kết quả tra cứu

Kết quả tra cứu tài khoản nhận chỉ phản ánh trạng thái tại thời điểm kiểm tra. Tài khoản có thể bị đóng, phong tỏa, thay đổi loại sản phẩm hoặc vượt hạn mức trước khi ngân hàng ghi sổ.

Vì vậy, ngân hàng phải xác định thời hạn hiệu lực của kết quả và thực hiện kiểm tra lại tại bước ghi sổ hoặc trong cùng giao dịch kiểm soát số dư. Nếu kết quả cũ đã hết hiệu lực, không dùng dữ liệu cũ để chấp nhận giao dịch mới.

## 7. Quy trình kiểm tra tài khoản nhận

### 7.1. Luồng nghiệp vụ chuẩn

1. Nhận thông tin người thụ hưởng và lệnh chuyển từ kênh đã xác thực.
2. Chuẩn hóa số tài khoản/alias, mã đồng tiền và dữ liệu tên.
3. Tra cứu tài khoản nội bộ và xác định chủ thể, sản phẩm, trạng thái.
4. Kiểm tra khả năng ghi Có, hạn mức nhận, hạn chế và yêu cầu tuân thủ.
5. Đối chiếu tên người thụ hưởng; hiển thị thông tin xác nhận phù hợp cho người gửi.
6. Nếu tài khoản nhận hợp lệ, kiểm tra tài khoản nguồn, quyền lập/duyệt, số dư và hạn mức gửi.
7. Tính phí/tỷ giá (nếu có) và yêu cầu xác nhận cuối cùng.
8. Ghi nhận mã lệnh duy nhất và chuyển sang trạng thái được chấp nhận theo định nghĩa sản phẩm.
9. Kiểm tra lại điều kiện ghi Có ngay trước khi hạch toán nếu có khoảng thời gian giữa xác minh và ghi sổ.
10. Ghi Nợ tài khoản nguồn và ghi Có tài khoản nhận theo một giao dịch kế toán nhất quán.
11. Trả kết quả và lưu tham chiếu hai bút toán, số dư trước/sau và trạng thái cuối.

Nếu bất kỳ bước bắt buộc nào chưa đạt, lệnh phải được từ chối hoặc giữ ở trạng thái chờ phù hợp. Không ghi Nợ nguồn chỉ để giữ chỗ một giao dịch mà tài khoản nhận chưa được xác minh, trừ khi sản phẩm có cơ chế giữ tiền được công bố và quy định rõ cách giải phóng.

### 7.2. Phân biệt kiểm tra trước và kiểm tra tại thời điểm ghi sổ

Kiểm tra trước giúp người gửi phát hiện sai số tài khoản, sai tên hoặc tài khoản không nhận được tiền. Kiểm tra tại thời điểm ghi sổ bảo vệ ngân hàng trước thay đổi trạng thái xảy ra sau lần kiểm tra đầu.

Ví dụ: lúc 10:00 tài khoản nhận đang hoạt động và được phép ghi Có. Người gửi xác nhận lệnh lúc 10:01. Trước khi ghi sổ lúc 10:02, ngân hàng nhận được quyết định phong tỏa cấm ghi Có có hiệu lực ngay. Lệnh phải được đánh giá lại theo căn cứ và thời điểm hiệu lực; không chỉ dựa vào kết quả tra cứu lúc 10:00.

Nếu ngân hàng đã giữ tiền ở nguồn, phải giải phóng khi lệnh không thể tiếp tục và chưa có bút toán ghi Nợ cuối cùng. Nếu đã ghi Nợ nhưng chưa ghi Có do lỗi bất thường, chuyển xử lý giao dịch dở dang và đối soát theo mã gốc; không tự tạo lệnh mới.

## 8. Tác động số dư và bút toán chuyển tiền nội bộ

### 8.1. Chuyển cùng đồng tiền

Khách hàng chuyển 5.000.000 VND từ tài khoản A sang tài khoản B trong cùng ngân hàng. Giả sử lệnh hợp lệ, không có phí và cả hai tài khoản cùng đồng tiền:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng – tài khoản A | 5.000.000 | |
| Tiền gửi khách hàng – tài khoản B | | 5.000.000 |

Số dư ghi sổ tài khoản A giảm 5 triệu đồng; tài khoản B tăng 5 triệu đồng. Tổng nghĩa vụ tiền gửi của ngân hàng không đổi nếu không có phí hoặc điều chỉnh khác. Giao dịch nội bộ không làm phát sinh dòng tiền mặt hoặc thanh toán liên ngân hàng.

### 8.2. Tài khoản nhận được phép ghi Có nhưng tiền bị hạn chế sử dụng

Giả sử B có số dư ghi sổ 20 triệu đồng và đang bị phong tỏa ghi Nợ 10 triệu đồng, nhưng căn cứ vẫn cho phép nhận tiền. Khi ghi Có 5 triệu đồng:

- Số dư ghi sổ B tăng lên 25 triệu đồng.
- Khoản phong tỏa 10 triệu đồng vẫn được theo dõi riêng.
- Số dư khả dụng là 15 triệu đồng nếu phong tỏa áp dụng trên tổng số dư và không có khoản hạn chế khác.

Không từ chối ghi Có chỉ vì số dư khả dụng của B đang thấp hoặc bằng 0 nếu căn cứ chỉ cấm ghi Nợ. Ngược lại, không cho phép chủ tài khoản rút khoản tiền mới nhận nếu lệnh phong tỏa tiếp tục hạn chế sử dụng.

### 8.3. Tài khoản nhận không được phép ghi Có

Nếu B đã đóng hoặc có căn cứ cấm ghi Có, ngân hàng phải chặn trước khi ghi Nợ nguồn. Nếu hệ thống đã ghi Nợ nguồn nhưng ghi Có đích thất bại do trạng thái thay đổi hoặc lỗi xử lý, giao dịch được coi là chưa hoàn tất; phải tra soát mã gốc và hoàn trả/đảo theo quy trình sau khi xác minh B chưa nhận tiền.

Không ghi Có vào một tài khoản trung gian rồi coi như khách hàng đã nhận tiền nếu sản phẩm không quy định tài khoản trung gian. Nếu cần tài khoản chờ, phải có quy tắc riêng về quyền sở hữu, thời hạn và xử lý hoàn trả.

### 8.4. Phí và chuyển đổi tiền tệ

Nếu có phí chuyển tiền, cần xác định phí thu ở tài khoản nguồn hay thu riêng. Ví dụ chuyển 5 triệu VND, phí 5.000 VND thu riêng từ A:

- Ghi Nợ tiền gửi A 5.005.000 VND.
- Ghi Có tiền gửi B 5.000.000 VND.
- Ghi Có thu nhập phí 5.000 VND theo bút toán riêng hoặc cấu trúc tài khoản phù hợp.

Nếu hai tài khoản khác đồng tiền và ngân hàng cho phép chuyển đổi, phải tách bút toán tiền gửi nguồn, tài khoản đích, tài khoản đối ứng ngoại tệ và chênh lệch tỷ giá theo chính sách kế toán. Số tiền người gửi bị ghi Nợ, số tiền người nhận được ghi Có và phí phải được xác nhận trước khi chấp nhận.

## 9. Lệnh gửi lại, lệnh hợp lệ trùng nội dung và trạng thái chưa rõ

### 9.1. Gửi lại cùng một lệnh

Người gửi tạo lệnh chuyển 5 triệu VND từ A đến B với mã `IB-1001`. Ngân hàng đã ghi Nợ A và ghi Có B, nhưng phản hồi về kênh bị mất. Kênh gửi lại cùng mã `IB-1001` và cùng dữ liệu.

Đây là **một lệnh bị gửi lại**. Ngân hàng tra cứu mã gốc và trả trạng thái hiện tại; không ghi Nợ A lần hai và không ghi Có B lần hai. Nếu cùng mã nhưng tài khoản nguồn, tài khoản nhận, số tiền hoặc đồng tiền thay đổi, phải từ chối xung đột dữ liệu.

### 9.2. Hai lệnh hợp lệ có cùng nội dung

Người gửi chủ động tạo hai lệnh `IB-2001` và `IB-2002`, mỗi lệnh 5 triệu VND từ A đến B. Nếu người gửi xác nhận riêng từng lệnh và cả hai đều vượt qua kiểm tra, đây là hai giao dịch hợp lệ. Ngân hàng phải xử lý từng lệnh riêng, kiểm tra lại số dư và hạn mức sau lệnh đầu.

| Tiêu chí | Gửi lại cùng lệnh | Hai lệnh độc lập |
|---|---|---|
| Mã lệnh | Cùng mã `IB-1001` | Hai mã `IB-2001`, `IB-2002` |
| Ý định | Một lần chuyển, gửi lại do chưa nhận kết quả | Hai lần chuyển được xác nhận riêng |
| Kiểm tra tài khoản nhận | Trả trạng thái lệnh gốc; không tạo lần ghi Có mới | Kiểm tra điều kiện ghi Có cho từng lệnh |
| Tác động tài khoản A | Tối đa một lần ghi Nợ | Hai lần ghi Nợ nếu cả hai lệnh thành công |
| Tác động tài khoản B | Tối đa một lần ghi Có | Hai lần ghi Có nếu cả hai lệnh thành công |

Không chặn lệnh thứ hai chỉ vì số tiền, tài khoản nguồn và người thụ hưởng giống lệnh trước. Cũng không coi một lần gửi lại là lệnh mới chỉ vì thời điểm nhận khác nhau.

### 9.3. Giao dịch chưa rõ kết quả

Nếu kênh bị timeout sau khi gửi lệnh, trạng thái có thể là đã tiếp nhận, đang kiểm tra, đã giữ tiền, đã ghi Nợ/ghi Có hoặc chưa xác định. Ngân hàng cần tra cứu theo mã lệnh gốc và tham chiếu bút toán.

Với chuyển tiền nội bộ, việc đối soát tập trung vào sổ phụ nguồn và đích, nhật ký giao dịch, bút toán sổ cái và trạng thái giao dịch trong cùng ngân hàng. Không gửi lại thành mã mới khi chưa xác định lệnh cũ đã hạch toán hay chưa.

Nếu cả Nợ và Có đã được ghi nhận, trả trạng thái thành công. Nếu cả hai chưa được ghi nhận, có thể xử lý lại lệnh gốc sau khi xác minh điều kiện còn hiệu lực. Nếu chỉ một phía đã ghi nhận do lỗi bất thường, chuyển ngoại lệ; xác định bút toán đối ứng và khôi phục tính cân bằng trước khi đóng giao dịch.

## 10. Tải cao, độ trễ và tính nhất quán số dư

Trong giờ cao điểm, nhiều lệnh có thể cùng nhắm tới một tài khoản nhận. Ngân hàng phải đảm bảo tra cứu tài khoản nhận đủ nhanh nhưng vẫn sử dụng trạng thái có thẩm quyền tại thời điểm ghi sổ.

Các yêu cầu nghiệp vụ cần xác định:

- SLA p95/p99 cho tra cứu số tài khoản, xác minh tên và kiểm tra khả năng ghi Có.
- Thời gian tối đa từ lúc xác nhận người thụ hưởng đến lúc ghi sổ hoặc trả kết quả cuối.
- Tần suất cập nhật trạng thái đóng, phong tỏa, giới hạn nhận và thay đổi sản phẩm trên các kênh.
- Cách xử lý khi dữ liệu tài khoản nhận không đồng bộ hoặc dịch vụ tra cứu bị gián đoạn.
- Cách bảo đảm nhiều lệnh đồng thời không vượt hạn mức nhận hoặc ghi Có vào tài khoản vừa bị cấm nhận.
- Số lượng giao dịch chờ xác minh, tuổi giao dịch và cấp xử lý khi vượt SLA.

Có thể đặt mục tiêu tham chiếu p95 không quá 1 giây cho bước tra cứu nội bộ đơn giản, nhưng đây chỉ là giả định để xây dựng SLA, không phải chuẩn chung. Mốc thực tế cần đo theo tải, kiến trúc sổ cái, số lượng kiểm soát và yêu cầu kênh.

Khi nhiều lệnh cùng ghi Có một tài khoản có giới hạn nhận, việc kiểm tra và cập nhật hạn mức phải nhất quán. Ví dụ tài khoản B chỉ còn khả năng nhận 8 triệu đồng trong ngày; hai lệnh 5 triệu đồng đến đồng thời. Ngân hàng không được để cả hai cùng kiểm tra thấy còn đủ 8 triệu rồi cùng ghi Có vượt giới hạn. Lệnh thứ hai phải đánh giá lại sau khi lệnh thứ nhất chiếm dụng hạn mức.

Không dùng cache trạng thái tài khoản quá hạn để chấp nhận giao dịch. Có thể dùng dữ liệu đã tra cứu để hiển thị nhanh, nhưng trước khi ghi sổ phải xác nhận trạng thái có hiệu lực nếu có nguy cơ thay đổi giữa hai bước.

## 11. Đối soát cuối ngày và xử lý sai lệch

### 11.1. Đối soát theo lệnh

Đối với mỗi lệnh chuyển nội bộ, ngân hàng cần đối chiếu:

- Mã lệnh duy nhất, kênh khởi tạo và thời điểm xác nhận.
- Tài khoản nguồn, tài khoản nhận, chủ thể nhận và đồng tiền.
- Kết quả tra cứu tài khoản nhận tại thời điểm chấp nhận và kết quả kiểm tra lại tại thời điểm ghi sổ.
- Trạng thái tài khoản, hạn mức nhận và căn cứ hạn chế có liên quan.
- Số tiền ghi Nợ nguồn, số tiền ghi Có đích và phí.
- Mã bút toán, tham chiếu sổ phụ nguồn/đích và trạng thái cuối.
- Các lần gửi lại cùng mã và kết quả trả về cho kênh.

### 11.2. Các sai lệch phải phát hiện

- Nguồn đã ghi Nợ nhưng tài khoản đích chưa ghi Có.
- Đích đã ghi Có nhưng nguồn chưa ghi Nợ.
- Một mã lệnh tạo hai lần ghi Nợ hoặc hai lần ghi Có.
- Hai mã lệnh hợp lệ bị gộp thành một giao dịch.
- Ghi Có vào tài khoản đã đóng hoặc đang bị cấm nhận tại thời điểm ghi sổ.
- Số tiền ghi Có không khớp lệnh do sai đồng tiền, tỷ giá hoặc phí.
- Hạn mức nhận bị vượt do các lệnh đồng thời.
- Tài khoản nhận được ghi Có nhưng số dư khả dụng hiển thị sai do hạn chế không được cập nhật.

### 11.3. Xử lý giao dịch dở dang

Nếu chỉ có một phía bút toán, giao dịch phải được đưa vào danh sách ngoại lệ có mã lệnh, tài khoản, số tiền, thời điểm và người xử lý. Cần xác định nguyên nhân trước khi ghi bút toán bù hoặc hoàn trả. Không tạo một lệnh chuyển mới để sửa giao dịch cũ.

Nếu tài khoản đích đã ghi Có nhưng nguồn chưa ghi Nợ, cần kiểm tra bút toán gốc và cơ chế bảo đảm cân bằng của sổ cái; nếu ghi Có sai, thực hiện bút toán đảo/thu hồi theo thẩm quyền và quy định pháp luật/hợp đồng. Nếu nguồn đã ghi Nợ nhưng đích chưa ghi Có, xác minh đích chưa nhận tiền trước khi hoàn trả nguồn. Mọi bút toán điều chỉnh phải tham chiếu mã gốc.

## 12. Ngoại lệ thường gặp

| Tình huống | Cách xử lý | Dấu vết cần lưu |
|---|---|---|
| Số tài khoản sai định dạng | Từ chối trước khi tra cứu; yêu cầu nhập lại | Dữ liệu nhận, quy tắc kiểm tra và thông báo |
| Không tìm thấy tài khoản | Từ chối; không tạo bút toán | Mã lệnh, số tài khoản đã chuẩn hóa và kết quả tra cứu |
| Alias hết hiệu lực hoặc ánh xạ nhiều tài khoản | Không tự chọn đích; yêu cầu xác thực/cập nhật alias | Alias, thời điểm tra cứu và kết quả phân giải |
| Tên người thụ hưởng không khớp | Hiển thị cảnh báo hoặc từ chối theo quy tắc; không tự sửa tên | Tên nhập, tên xác minh theo phạm vi được lưu và quyết định |
| Tài khoản đã đóng | Không ghi Có; hướng dẫn người gửi chọn tài khoản khác | Trạng thái, thời điểm hiệu lực và mã lệnh |
| Tài khoản ngủ đông nhưng vẫn được phép nhận | Ghi Có theo chính sách; áp dụng hạn chế sử dụng sau nhận nếu có | Trạng thái, căn cứ nhận tiền và số dư trước/sau |
| Tài khoản chỉ bị khóa ghi Nợ | Cho phép ghi Có nếu căn cứ không cấm; cập nhật số dư khả dụng đúng | Phạm vi khóa, số tiền ghi Có và số tiền bị hạn chế |
| Tài khoản bị cấm ghi Có | Từ chối hoặc xử lý tiền theo căn cứ; không ghi Có vào tài khoản | Văn bản/căn cứ, phạm vi và người phê duyệt |
| Tài khoản vay/thẻ/chuyên thu nhận sai loại giao dịch | Từ chối hoặc chuyển đúng nghiệp vụ sản phẩm; không ghi Có như tài khoản thanh toán | Mã hợp đồng, loại tài khoản và lý do |
| Khác đồng tiền và sản phẩm không hỗ trợ quy đổi | Từ chối; không tự quy đổi | Đồng tiền lệnh/đích và quy tắc sản phẩm |
| Vượt hạn mức nhận | Từ chối hoặc chờ phê duyệt theo chính sách | Hạn mức, số đã nhận và số tiền yêu cầu |
| Dữ liệu tra cứu không sẵn sàng | Chờ xác minh hoặc trả lỗi tạm thời; không dựa vào dữ liệu cũ | Thời điểm lỗi, nguồn dữ liệu và số lần thử |
| Tài khoản bị hạn chế sau bước tra cứu | Kiểm tra lại trước ghi sổ; dừng lệnh nếu căn cứ cấm ghi Có | Kết quả trước/sau và thời điểm hiệu lực |
| Cùng mã lệnh được gửi lại | Trả trạng thái lệnh gốc; không ghi Nợ/Có lần hai | Mã gốc, số lần nhận và tham chiếu bút toán |
| Hai lệnh riêng cùng số tiền | Xử lý độc lập nếu mỗi lệnh được xác nhận và đủ điều kiện | Hai mã lệnh và hai cặp bút toán |
| Giao dịch chỉ ghi nhận một phía | Chuyển tra soát; xác minh sổ phụ nguồn/đích trước khi đảo/hoàn | Mã lệnh, bút toán đã có, người xử lý và kết quả |

## 13. Ví dụ nghiệp vụ tổng hợp

### Ví dụ 1: Tài khoản nhận hoạt động và được phép ghi Có

Khách hàng A chuyển 5 triệu VND từ tài khoản A sang tài khoản B trong cùng ngân hàng. B tồn tại, đang hoạt động, đúng tên người thụ hưởng và không có hạn chế ghi Có. Tài khoản nguồn đủ số dư và người gửi đã phê duyệt hợp lệ.

Ngân hàng chấp nhận lệnh, ghi Nợ A 5 triệu và ghi Có B 5 triệu. Số dư ghi sổ A giảm 5 triệu; số dư ghi sổ B tăng 5 triệu. Hai bút toán tham chiếu cùng một mã lệnh.

### Ví dụ 2: Tài khoản nhận bị phong tỏa ghi Nợ nhưng vẫn nhận được tiền

Tài khoản B có số dư 20 triệu VND và bị phong tỏa ghi Nợ 10 triệu, nhưng căn cứ không cấm ghi Có. A chuyển 5 triệu VND đến B. Ngân hàng cho phép ghi Có nếu các điều kiện khác đạt. Số dư ghi sổ B tăng lên 25 triệu; số dư khả dụng là 15 triệu nếu khoản phong tỏa tiếp tục áp dụng trên tổng số dư.

### Ví dụ 3: Tài khoản nhận đã đóng

Người gửi nhập số tài khoản B đã được tất toán. Tra cứu xác định tài khoản không còn được phép nhận ghi Có. Ngân hàng từ chối trước khi ghi Nợ A, hiển thị thông báo phù hợp và yêu cầu người gửi kiểm tra lại thông tin. Không phát sinh bút toán trên A hoặc B.

### Ví dụ 4: Hai lệnh độc lập cùng chuyển 5 triệu

Người gửi xác nhận hai lệnh riêng `IB-2001` và `IB-2002`, cùng chuyển 5 triệu từ A đến B. Đây là hai giao dịch hợp lệ nếu từng lệnh đáp ứng số dư, hạn mức và kiểm tra tài khoản nhận. Ngân hàng ghi Nợ A tổng 10 triệu và ghi Có B tổng 10 triệu qua hai mã lệnh riêng.

Nếu kênh gửi lại `IB-2001` do mất phản hồi, ngân hàng chỉ trả trạng thái của lệnh gốc; không tạo thêm cặp bút toán. Không gộp `IB-2002` chỉ vì số tiền và người nhận giống lệnh thứ nhất.

## 14. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau xác nhận ngân hàng kiểm tra đúng tài khoản nhận trước khi chấp nhận chuyển tiền nội bộ. Hạn mức, điều kiện sản phẩm, thông tin hiển thị và thời gian SLA thực tế phải theo chính sách ngân hàng.

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| BEN-01 | Số tài khoản đúng định dạng và tồn tại | Tra cứu đúng một tài khoản đích; trả thông tin xác nhận trong phạm vi được phép |
| BEN-02 | Số tài khoản sai định dạng | Từ chối trước tra cứu; không tạo lệnh tài chính |
| BEN-03 | Số tài khoản không tồn tại | Từ chối; không ghi Nợ nguồn hoặc ghi Có đích |
| BEN-04 | Alias hợp lệ ánh xạ một tài khoản | Phân giải đúng tài khoản và lưu phiên bản ánh xạ tại thời điểm xác nhận |
| BEN-05 | Alias hết hạn hoặc ánh xạ không duy nhất | Không tự chọn tài khoản; yêu cầu xác minh/cập nhật |
| BEN-06 | Tên người thụ hưởng khớp hồ sơ | Hiển thị thông tin xác nhận phù hợp và cho phép tiếp tục kiểm tra |
| BEN-07 | Tên người thụ hưởng sai khác trọng yếu | Cảnh báo/từ chối theo quy tắc; không tự sửa dữ liệu |
| BEN-08 | Tên khác dấu/thứ tự hoặc tên giao dịch hợp lệ | Áp dụng quy tắc chuẩn hóa đã phê duyệt; lưu tên gốc và kết quả so sánh |
| BEN-09 | Truy vấn không được xác thực hoặc có dấu hiệu dò tài khoản | Giới hạn thông tin và tần suất; không để lộ danh sách tài khoản tồn tại |
| BEN-10 | Tài khoản nhận đang hoạt động | Cho phép tiếp tục nếu loại tiền, sản phẩm và hạn mức phù hợp |
| BEN-11 | Tài khoản nhận đã đóng | Không chấp nhận ghi Có; không ghi Nợ tài khoản nguồn |
| BEN-12 | Tài khoản mới mở/chưa kích hoạt đầy đủ | Áp dụng đúng quyền nhận tiền của trạng thái sản phẩm |
| BEN-13 | Tài khoản ngủ đông nhưng được phép nhận | Ghi Có theo chính sách; số dư khả dụng phản ánh hạn chế sử dụng nếu có |
| BEN-14 | Tài khoản chỉ bị khóa ghi Nợ | Cho phép ghi Có nếu căn cứ không cấm; không từ chối chỉ vì tài khoản bị khóa ghi Nợ |
| BEN-15 | Tài khoản bị cấm ghi Có | Từ chối/chuyển xử lý theo căn cứ; không ghi Có vào tài khoản |
| BEN-16 | Tài khoản bị phong tỏa một phần | Kiểm tra phạm vi và số tiền; không coi mọi khoản ghi Có đều bị cấm |
| BEN-17 | Tài khoản bị phong tỏa cả ghi Nợ và ghi Có | Không ghi Có thông thường; xử lý tiền đến theo chỉ dẫn |
| BEN-18 | Tài khoản tiền gửi có kỳ hạn | Chỉ nhận nếu sản phẩm cho phép và đúng nghiệp vụ mở/tái tục |
| BEN-19 | Tài khoản vay/thẻ/chuyên thu | Kiểm tra mã hợp đồng và quy tắc phân bổ; không ghi Có như tài khoản thanh toán thông thường |
| BEN-20 | Tài khoản nhận đồng tiền khác lệnh | Chỉ tiếp tục khi có quy tắc chuyển đổi, tỷ giá/phí và xác nhận hợp lệ |
| BEN-21 | Tài khoản nhận không hỗ trợ đồng tiền lệnh | Từ chối hoặc yêu cầu tài khoản phù hợp; không tự quy đổi |
| BEN-22 | Vượt hạn mức nhận | Từ chối/chờ phê duyệt theo chính sách; không chia lệnh để lách hạn mức |
| BEN-23 | Tài khoản nhận cùng chủ với tài khoản nguồn | Vẫn kiểm tra trạng thái, loại sản phẩm và điều kiện ghi Có |
| BEN-24 | Tài khoản nhận khác chủ | Đối chiếu người thụ hưởng và thực hiện kiểm soát tuân thủ áp dụng |
| BEN-25 | Tài khoản thay đổi trạng thái sau bước tra cứu | Kiểm tra lại trước ghi sổ; dừng nếu trạng thái mới cấm ghi Có |
| BEN-26 | Dữ liệu tra cứu không sẵn sàng | Không chấp nhận dựa trên cache cũ; chuyển chờ hoặc lỗi tạm thời |
| SRC-01 | Tài khoản nhận hợp lệ nhưng nguồn thiếu số dư | Từ chối/chờ theo quy tắc nguồn; không ghi Có đích |
| SRC-02 | Người gửi thiếu quyền phê duyệt | Từ chối; không phát sinh bút toán |
| POST-01 | Chuyển 5 triệu giữa hai tài khoản cùng VND | Ghi Nợ nguồn 5 triệu và ghi Có đích 5 triệu cùng mã lệnh |
| POST-02 | Tài khoản đích được nhận nhưng tiền bị phong tỏa sử dụng | Số dư ghi sổ tăng; số dư khả dụng tính đúng hạn chế |
| POST-03 | Có phí chuyển tiền | Thu phí riêng đúng biểu phí; số tiền người nhận không bị giảm sai |
| POST-04 | Cùng mã lệnh được gửi lại sau khi hoàn tất | Trả trạng thái gốc; không ghi Nợ/Có lần hai |
| POST-05 | Hai mã lệnh riêng cùng số tiền và tài khoản nhận | Xử lý độc lập; ghi nhận hai giao dịch nếu đều hợp lệ |
| POST-06 | Cùng mã lệnh nhưng thay đổi tài khoản nhận/số tiền | Từ chối xung đột; không tạo tác động tài chính mới |
| REC-01 | Chuyển tiền đã ghi Nợ nguồn và ghi Có đích | Hai sổ phụ và tham chiếu bút toán khớp cùng mã lệnh |
| REC-02 | Chỉ ghi nhận một phía bút toán | Chuyển ngoại lệ; tra soát trước khi đảo/hoàn; không tạo lệnh mới |
| REC-03 | Giao dịch chưa rõ kết quả sau timeout | Tra cứu mã gốc; không gửi lại bằng mã mới hoặc ghi trùng |
| PERF-01 | Nhiều lệnh đồng thời tới tài khoản có hạn mức nhận | Không vượt hạn mức; trạng thái và số dư được cập nhật nhất quán |
| PERF-02 | Tải tra cứu tài khoản tăng | Đạt SLA p95/p99 đã thống nhất; không dùng dữ liệu trạng thái hết hiệu lực |

Khi nghiệm thu, cần đối chiếu thông tin người thụ hưởng, trạng thái và hạn chế tài khoản đích, số dư nguồn/đích, hạn mức, quyền phê duyệt, mã lệnh và hai phía bút toán. Một lệnh chỉ được chấp nhận khi tài khoản nhận đủ điều kiện ghi Có tại thời điểm xử lý; một lần gửi lại không được tạo thêm biến động số dư.

## 15. Những điểm cần nhớ

- Kiểm tra tài khoản nhận phải xác minh cả định danh, chủ thể, loại sản phẩm, đồng tiền và khả năng ghi Có.
- Tài khoản tồn tại không đồng nghĩa được phép nhận mọi loại giao dịch.
- Khóa ghi Nợ khác với cấm ghi Có; phong tỏa phải được đọc theo đúng phạm vi và căn cứ.
- Tài khoản vay, thẻ, tiền gửi có kỳ hạn và tài khoản chuyên thu có quy tắc ghi Có riêng.
- Kết quả tra cứu tên chỉ hỗ trợ xác nhận người nhận; không thay thế quyền lập/duyệt lệnh hoặc kiểm soát nguồn.
- Phải kiểm tra lại trạng thái tài khoản nhận trước ghi sổ nếu trạng thái có thể thay đổi sau lần tra cứu đầu.
- Chuyển nội bộ cùng đồng tiền làm giảm số dư nguồn và tăng số dư đích theo cùng số tiền; phí và chuyển đổi tiền tệ được hạch toán riêng.
- Gửi lại cùng mã là một lệnh; hai mã riêng được người gửi xác nhận là hai lệnh độc lập dù cùng số tiền và người nhận.
- Khi tải cao hoặc kết quả chưa rõ, phải giữ mã gốc, đối chiếu cả sổ phụ nguồn và đích trước khi ghi lại, hoàn trả hoặc đóng giao dịch.
