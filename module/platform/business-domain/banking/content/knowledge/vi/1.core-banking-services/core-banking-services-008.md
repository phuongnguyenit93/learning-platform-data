# Vòng đời giao dịch từ tiếp nhận đến xác nhận kết quả

Trong ngân hàng lõi (core banking), một yêu cầu của khách hàng đi qua nhiều trạng thái trước khi trở thành biến động số dư đã được ghi nhận và có kết quả cuối cùng. Nhận được yêu cầu không có nghĩa là ngân hàng đã trừ tiền; phê duyệt không đồng nghĩa với đã hạch toán; đã hạch toán một giao dịch chuyển tiền liên ngân hàng cũng chưa chắc đồng nghĩa với ngân hàng nhận đã ghi Có cho người thụ hưởng.

Khi theo dõi một giao dịch, cần phân biệt ba đối tượng:

- **Lệnh giao dịch** là chỉ thị kinh doanh mà khách hàng hoặc hệ thống được ủy quyền gửi đến ngân hàng, chẳng hạn chuyển 5 triệu đồng từ tài khoản A đến tài khoản B.
- **Giao dịch** là bản ghi nghiệp vụ do ngân hàng tiếp nhận và quản lý xuyên suốt vòng đời, có mã tham chiếu, trạng thái và kết quả.
- **Bút toán** là ghi nhận kế toán làm thay đổi số dư tài khoản khách hàng hoặc tài khoản kế toán liên quan. Một giao dịch có thể sinh nhiều bút toán, nhưng mỗi bút toán phải cân đối theo nguyên tắc ghi sổ kép.

Một hồ sơ giao dịch cần cho phép truy ngược từ lệnh ban đầu đến các lần kiểm tra, phê duyệt, giữ tiền, bút toán, thông điệp thanh toán, kết quả đối soát và thông báo gửi khách hàng. Đây là cơ sở để xác định tiền đang ở đâu, ai chịu trách nhiệm xử lý và ngân hàng có thể xác nhận kết quả nào.

## 1. Hồ sơ khách hàng và tài khoản quyết định giao dịch có được thực hiện hay không

Trước khi nhận xử lý một lệnh, ngân hàng phải xác định đúng khách hàng, tài khoản và quyền sử dụng tài khoản. Hồ sơ thường bao gồm:

| Thành phần hồ sơ | Quy tắc nghiệp vụ cần kiểm tra |
|---|---|
| Hồ sơ khách hàng (CIF) | Khách hàng đã được định danh; thông tin KYC còn hiệu lực; trạng thái khách hàng có cho phép sử dụng dịch vụ hay không. |
| Chủ tài khoản và người được ủy quyền | Người gửi lệnh là chủ tài khoản, người đại diện hoặc người được ủy quyền hợp lệ; phạm vi ủy quyền còn hiệu lực và bao phủ loại giao dịch đang thực hiện. |
| Hồ sơ tài khoản | Tài khoản tồn tại, đúng loại tiền, đúng chủ sở hữu và đang ở trạng thái cho phép giao dịch. |
| Trạng thái hạn chế | Tài khoản có bị phong tỏa, tạm khóa, hạn chế ghi Nợ, hạn chế ghi Có, đóng hoặc chờ xử lý hồ sơ pháp lý hay không. |
| Sản phẩm và điều kiện | Điều khoản tiền gửi, tài khoản thanh toán, khoản vay hoặc hạn mức thấu chi có cho phép giao dịch và cách tính phí, lãi, ngày giá trị như thế nào. |
| Kênh và thiết bị | Kênh gửi lệnh có được phép cho loại giao dịch, giá trị, người thụ hưởng và thời điểm hiện tại hay không. |

Trạng thái tài khoản phải được áp dụng đúng chiều. Ví dụ, tài khoản bị hạn chế ghi Nợ có thể vẫn nhận tiền vào nhưng không được chuyển tiền ra; tài khoản bị hạn chế ghi Có có thể không nhận được khoản tiền mới dù vẫn còn số dư. Tài khoản đã đóng không được tiếp tục dùng cho lệnh mới, còn giao dịch phát sinh trước thời điểm đóng phải được xử lý theo quy định lưu vết và tất toán của ngân hàng.

Với tiền gửi có kỳ hạn, cần kiểm tra ngày đáo hạn, điều kiện tất toán trước hạn và cách tính lại lãi. Với khoản vay, cần kiểm tra dư nợ, kỳ đến hạn, khoản quá hạn và quy tắc phân bổ tiền thu nợ vào gốc, lãi, phí hoặc khoản phạt. Với tài khoản có thấu chi hoặc hạn mức tín dụng, phải xác định phần hạn mức còn được sử dụng và các điều kiện khiến hạn mức bị giảm hoặc tạm ngừng.

## 2. Các bước trong vòng đời giao dịch

### 2.1. Tiếp nhận lệnh và tạo mã tham chiếu

Lệnh có thể đến từ quầy, Internet Banking, Mobile Banking, ATM, hệ thống thanh toán, đối tác hoặc một hệ thống nội bộ. Ngân hàng ghi nhận tối thiểu:

- Mã lệnh của kênh gửi và mã giao dịch nội bộ do ngân hàng cấp.
- Khách hàng, tài khoản nguồn, người thụ hưởng và thông tin ngân hàng nhận nếu là giao dịch liên ngân hàng.
- Loại giao dịch, số tiền, loại tiền, nội dung, phí và bên chịu phí.
- Thời điểm gửi, kênh, ngày giao dịch dự kiến, ngày giá trị và thông tin lịch thực hiện nếu là lệnh định kỳ.
- Khóa nhận diện yêu cầu duy nhất (idempotency key) hoặc mã chỉ thị nghiệp vụ để nhận biết một yêu cầu được gửi lại.

Ngân hàng cần lưu nguyên nội dung lệnh đã tiếp nhận và phiên bản dữ liệu được khách hàng xác nhận. Nếu khách hàng sửa số tiền hoặc người thụ hưởng sau khi xác nhận, đó là một phiên bản lệnh khác và phải được kiểm tra, phê duyệt lại theo chính sách.

### 2.2. Kiểm tra điều kiện nghiệp vụ

Ngân hàng kiểm tra tính hợp lệ của thông tin và điều kiện thực hiện, bao gồm:

1. Tài khoản nguồn và tài khoản nhận tồn tại, đúng loại tiền hoặc có quy tắc chuyển đổi tiền tệ được phép.
2. Trạng thái tài khoản và hồ sơ khách hàng cho phép giao dịch theo đúng chiều ghi Nợ hoặc ghi Có.
3. Số tiền lớn hơn mức tối thiểu, không vượt giới hạn tối đa của sản phẩm, kênh, khách hàng và loại giao dịch.
4. Người gửi lệnh có quyền thực hiện; chữ ký, xác thực hoặc ủy quyền đáp ứng yêu cầu.
5. Thông tin người thụ hưởng, ngân hàng nhận, mục đích chuyển tiền và dữ liệu bắt buộc đầy đủ.
6. Giao dịch không vi phạm quy định kiểm soát rủi ro, phòng chống gian lận, cấm vận hoặc các hạn chế pháp lý áp dụng.
7. Thời điểm gửi nằm trong lịch xử lý hoặc có quy tắc chuyển sang ngày làm việc tiếp theo.

Kết quả kiểm tra phải chỉ rõ điều kiện nào không đạt. Lệnh bị từ chối ở bước này chưa làm thay đổi số dư sổ cái. Nếu ngân hàng đã tạo khoản giữ tiền trong một bước trước đó, khoản giữ phải được giải phóng theo đúng trạng thái và lý do từ chối.

### 2.3. Kiểm tra số dư, hạn mức và giữ tiền

Ngân hàng phải kiểm tra khả năng chi trả tại thời điểm có hiệu lực, không chỉ dựa vào số dư khách hàng nhìn thấy ở một thời điểm trước đó. Với tài khoản thanh toán, các đại lượng thường được quản lý riêng:

| Đại lượng | Ý nghĩa |
|---|---|
| Số dư sổ cái (ledger balance) | Số dư hình thành từ các bút toán đã hạch toán. |
| Khoản đang giữ (hold) | Tiền bị phong tỏa hoặc dành riêng cho một nghĩa vụ chưa hoàn tất, ví dụ lệnh chuyển tiền đang chờ xử lý. |
| Khoản ghi Nợ đang chờ | Nghĩa vụ chi tiền đã được chấp nhận nhưng chưa được phản ánh vào số dư sổ cái. Không được trừ lần thứ hai sau khi bút toán ghi Nợ đã được hạch toán. |
| Số dư khả dụng (available balance) | Số tiền khách hàng có thể sử dụng sau khi xét các khoản giữ, nghĩa vụ đang chờ và phần thấu chi được phép. |
| Hạn mức thấu chi còn lại | Phần hạn mức được cấp nhưng chưa sử dụng và vẫn đủ điều kiện sử dụng. |

Với tài khoản thanh toán thông thường, có thể diễn giải:

`Số dư khả dụng = Số dư sổ cái - Khoản giữ chưa nằm trong nghĩa vụ ghi Nợ - Nghĩa vụ ghi Nợ chưa hạch toán + Hạn mức thấu chi còn khả dụng`

Công thức thực tế phải theo chính sách sản phẩm. Mỗi nghĩa vụ ghi Nợ chỉ được tính một lần: nếu đã được trừ trong khoản giữ thì không trừ thêm lần nữa trong nhóm nghĩa vụ ghi Nợ đang chờ; khi chuyển sang hạch toán, khoản giữ hoặc khoản chờ được giải phóng/chuyển đổi đồng thời với bút toán ghi Nợ. Khoản ghi Có đang chờ chỉ được cộng vào số dư khả dụng nếu ngân hàng cho phép khách hàng sử dụng trước khi hoàn tất thanh toán. Không được cộng một khoản tiền chưa chắc chắn vào khả năng chi trả.

Với hạn mức tín dụng, cần theo dõi riêng hạn mức được duyệt, dư nợ đã sử dụng, khoản cấp phép hoặc giữ chỗ và phần hạn mức còn khả dụng. Một khoản thanh toán có thể làm giảm dư nợ, nhưng cách phân bổ vào gốc, lãi, phí và khoản quá hạn phải theo hợp đồng tín dụng; không mặc định toàn bộ tiền nhận được đều làm giảm gốc.

Nếu nghiệp vụ cần giữ tiền trước khi hạch toán, khoản giữ phải gắn với mã giao dịch, số tiền, loại tiền, thời hạn và điều kiện giải phóng. Không được tạo nhiều khoản giữ cho cùng một lệnh chỉ vì kênh gửi lại yêu cầu. Khi lệnh bị hủy hợp lệ hoặc bị từ chối, ngân hàng giải phóng đúng khoản giữ liên quan. Khi giao dịch được hạch toán, khoản giữ được chuyển đổi hoặc giải phóng cùng với việc ghi sổ để không trừ tiền hai lần.

### 2.4. Xác thực và phê duyệt

Phê duyệt được quyết định theo hồ sơ khách hàng, loại giao dịch và ma trận thẩm quyền. Các yếu tố thường ảnh hưởng gồm số tiền, loại tiền, kênh, người thụ hưởng mới hay đã đăng ký, quốc gia nhận, mức rủi ro, tài khoản doanh nghiệp và số người ký cần thiết.

Đối với tài khoản doanh nghiệp, lệnh có thể cần một hoặc nhiều người ký theo nguyên tắc đồng kiểm soát. Hệ thống phải xác định rõ:

- Người lập lệnh có được quyền tạo lệnh hay không.
- Người duyệt có đúng vai trò và còn hạn mức phê duyệt hay không.
- Số lượng chữ ký đã đủ theo hồ sơ tài khoản chưa.
- Nội dung được duyệt có trùng khớp với nội dung chuẩn bị hạch toán hay không.
- Lệnh có thay đổi sau khi được duyệt hay không.

Nếu số tiền, tài khoản nguồn, người thụ hưởng hoặc loại giao dịch thay đổi, phê duyệt cũ không tự động áp dụng cho nội dung mới. Lệnh phải quay lại bước xác thực hoặc phê duyệt tương ứng. Việc phê duyệt thành công chỉ xác nhận quyền thực hiện; số dư chỉ thay đổi khi bút toán được ghi nhận.

### 2.5. Hạch toán và cập nhật số dư

Khi tất cả điều kiện được đáp ứng, ngân hàng ghi nhận bút toán vào sổ phụ tài khoản khách hàng và sổ cái kế toán. Các bút toán liên quan phải cân đối theo loại tiền và được liên kết với cùng mã giao dịch. Giao dịch chỉ được coi là đã hạch toán khi việc ghi sổ hoàn tất theo quy tắc của ngân hàng.

Ví dụ, khách hàng A chuyển nội bộ 5.000.000 đồng cho khách hàng B. Bỏ qua phí, bút toán nhìn từ sổ kế toán của ngân hàng có thể được thể hiện như sau:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng A | 5.000.000 |  |
| Tiền gửi phải trả khách hàng B |  | 5.000.000 |

Tiền gửi khách hàng là khoản nợ phải trả của ngân hàng. Vì vậy, ghi Nợ tài khoản tiền gửi A làm giảm nghĩa vụ phải trả cho A; ghi Có tài khoản tiền gửi B làm tăng nghĩa vụ phải trả cho B. Trên sao kê khách hàng, kết quả được thể hiện tương ứng là A bị ghi Nợ 5.000.000 đồng và B được ghi Có 5.000.000 đồng.

Nếu ngân hàng thu phí 5.000 đồng từ A, phí phải được thể hiện bằng bút toán riêng hoặc cấu phần bút toán có thể truy vết:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng A | 5.000 |  |
| Thu nhập phí dịch vụ |  | 5.000 |

Sau giao dịch và phí, số dư sổ cái của A giảm tổng cộng 5.005.000 đồng; số dư của B tăng 5.000.000 đồng. Biên nhận phải thể hiện rõ số tiền chuyển, phí, tổng tiền ghi Nợ và mã tham chiếu.

Đối với chuyển tiền ra ngân hàng khác, bút toán khái niệm khi ngân hàng ghi Nợ khách hàng có thể là:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng | Số tiền chuyển |  |
| Phải trả thanh toán / tài khoản trung gian thanh toán |  | Số tiền chuyển |

Khi nghĩa vụ thanh toán liên ngân hàng được quyết toán, ngân hàng tất toán khoản phải trả thanh toán với tài khoản tiền gửi thanh toán tại ngân hàng trung ương hoặc tài khoản thanh toán tương ứng. Tên tài khoản và thời điểm ghi nhận cụ thể phụ thuộc mô hình hạch toán, kênh thanh toán và quy định kế toán của ngân hàng. Điều cần bảo đảm là bút toán khách hàng, nghĩa vụ thanh toán và dòng tiền quyết toán có thể đối chiếu với nhau.

### 2.6. Gửi thanh toán, quyết toán và ghi nhận kết quả bên ngoài

Với giao dịch nội bộ, ngân hàng có thể ghi Nợ và ghi Có hai tài khoản trong cùng một quy trình hạch toán. Với giao dịch liên ngân hàng, ngân hàng gửi thông điệp qua hệ thống thanh toán tương ứng và nhận phản hồi từ hệ thống hoặc ngân hàng nhận.

Ba mốc cần phân biệt:

- **Đã tiếp nhận:** ngân hàng đã nhận lệnh và cấp mã tham chiếu.
- **Đã hạch toán:** bút toán liên quan đã được ghi nhận vào sổ của ngân hàng; số dư khách hàng thay đổi theo bút toán đó.
- **Đã quyết toán hoặc hoàn tất tại hệ thống thanh toán:** nghĩa vụ giữa các ngân hàng đã được xử lý theo cơ chế của kênh thanh toán. Việc ghi Có cho người thụ hưởng tại ngân hàng nhận có thể là một bước tiếp theo và phải căn cứ vào xác nhận phù hợp.

Không nên dùng một trạng thái chung như “thành công” cho cả ba mốc. Nếu ngân hàng đã ghi Nợ khách hàng nhưng chưa nhận kết quả cuối cùng từ hệ thống thanh toán, trạng thái cần thể hiện rõ đang chờ xác nhận hoặc cần đối soát. Ngân hàng phải thông báo đúng điều đã biết và không cam kết người thụ hưởng đã nhận tiền khi chưa có căn cứ.

### 2.7. Xác nhận cho khách hàng và lưu hồ sơ

Thông báo cho khách hàng cần phản ánh trạng thái thực tế, gồm mã giao dịch, thời điểm, số tiền, phí, tài khoản liên quan, người thụ hưởng và trạng thái xử lý. Nếu giao dịch chưa có kết quả cuối cùng, thông báo phải nêu rõ đang xử lý hoặc chờ đối soát, đồng thời cung cấp mã tra cứu.

Biên nhận và lịch sử giao dịch cần phân biệt ngày giao dịch, ngày hạch toán, ngày giá trị và ngày quyết toán khi các mốc này khác nhau. Hồ sơ phải giữ được dấu vết người lập, người duyệt, thay đổi nội dung, phản hồi từ kênh thanh toán, bút toán và các thao tác xử lý ngoại lệ.

## 3. Trạng thái giao dịch và tác động đến tiền

Tên trạng thái có thể khác giữa các ngân hàng, nhưng ý nghĩa nghiệp vụ cần được xác định thống nhất. Bảng dưới đây mô tả một vòng đời tham khảo:

| Trạng thái | Ý nghĩa | Tác động đến số dư |
|---|---|---|
| Đã tiếp nhận | Lệnh được ghi nhận và có mã tham chiếu. | Chưa thay đổi số dư sổ cái; có thể chưa giữ tiền. |
| Đang kiểm tra | Ngân hàng kiểm tra hồ sơ, tài khoản, hạn mức và rủi ro. | Chưa thay đổi số dư sổ cái. |
| Chờ phê duyệt | Đang chờ đủ xác thực hoặc chữ ký. | Chưa hạch toán; nếu chính sách cho phép, khoản tiền có thể đang được giữ. |
| Đã phê duyệt | Đã đủ thẩm quyền để thực hiện. | Chưa tự động đồng nghĩa với đã ghi Nợ hoặc ghi Có. |
| Đã giữ tiền | Một phần số dư khả dụng được dành cho lệnh. | Số dư sổ cái không đổi; số dư khả dụng giảm. |
| Đã hạch toán | Bút toán đã ghi nhận vào sổ. | Số dư sổ cái và số dư khả dụng thay đổi theo bút toán và việc giải phóng khoản giữ. |
| Đã gửi thanh toán | Lệnh đã được gửi đến hệ thống hoặc ngân hàng nhận. | Phụ thuộc cách hạch toán; có thể đang chờ kết quả quyết toán. |
| Đã quyết toán | Nghĩa vụ thanh toán giữa các bên đã hoàn tất theo kênh. | Các tài khoản thanh toán liên quan được cập nhật; cần đối chiếu với ghi nhận khách hàng. |
| Bị từ chối | Lệnh không đáp ứng điều kiện hoặc bị bên xử lý từ chối. | Không tạo bút toán ghi Nợ/Ghi Có thành công; khoản giữ liên quan phải được giải phóng nếu không còn nghĩa vụ. |
| Đã hủy | Lệnh được hủy hợp lệ trước thời điểm không thể hủy. | Nếu chưa hạch toán, giải phóng khoản giữ; nếu đã hạch toán thì phải xử lý theo quy trình đảo bút toán. |
| Chưa rõ kết quả / chờ đối soát | Ngân hàng chưa có đủ bằng chứng để kết luận kết quả cuối cùng. | Giữ nguyên trạng thái tài chính đã xác nhận; không tự ghi Nợ lần nữa và không tự giải phóng khoản giữ khi nghĩa vụ có thể đã phát sinh. |
| Đã hoàn trả / đã đảo | Khoản tiền được hoàn lại hoặc bút toán gốc được đảo theo một giao dịch liên kết. | Có bút toán mới đối ứng; lịch sử giao dịch gốc vẫn được lưu. |

Không được chuyển một giao dịch đã hạch toán sang “đã hủy” chỉ bằng cách sửa trạng thái. Nếu cần trả lại tiền, ngân hàng phải tạo giao dịch hoàn trả hoặc bút toán đảo có mã tham chiếu liên kết với giao dịch gốc, lý do, thời điểm và người thực hiện. Cách này giữ được lịch sử số dư và cho phép đối chiếu.

## 4. Phân biệt lệnh gửi lại với hai lệnh chuyển tiền hợp lệ

Đây là quy tắc đặc biệt quan trọng khi kênh giao dịch bị chậm hoặc mất phản hồi. Khách hàng có thể bấm gửi lại vì không thấy kết quả, trong khi yêu cầu đầu tiên đã được ngân hàng tiếp nhận hoặc thậm chí đã hạch toán.

### 4.1. Một lệnh được gửi lại nhiều lần

Nếu khách hàng gửi lại cùng một chỉ thị do timeout, mất kết nối hoặc không nhận được phản hồi, ngân hàng phải nhận diện đó là cùng một yêu cầu. Khóa nhận diện lệnh (idempotency key), mã chỉ thị của kênh hoặc cơ chế tương đương cần được giữ ổn định qua các lần gửi lại.

Với cùng khóa và cùng nội dung lệnh:

- Ngân hàng trả về mã giao dịch và trạng thái hiện tại hoặc kết quả cuối cùng của giao dịch đã tạo.
- Không tạo giao dịch tài chính mới, không giữ tiền lần thứ hai và không sinh thêm bút toán ghi Nợ.
- Nếu lệnh gốc đang xử lý, phản hồi phải cho biết lệnh đang xử lý; không diễn giải việc chưa có phản hồi là lệnh thất bại.

Nếu cùng khóa nhưng nội dung khác, chẳng hạn số tiền hoặc người thụ hưởng thay đổi, ngân hàng phải từ chối xung đột hoặc yêu cầu tạo một lệnh mới theo quy tắc nghiệp vụ. Không được âm thầm thay nội dung của lệnh đã nhận.

### 4.2. Hai lệnh độc lập cùng trừ một tài khoản

Hai lệnh có mã chỉ thị và khóa nhận diện khác nhau là hai yêu cầu độc lập, kể cả khi chúng có cùng tài khoản nguồn, người thụ hưởng và số tiền. Nếu khách hàng thực sự xác nhận hai lần chuyển tiền, ngân hàng có thể thực hiện cả hai khi mỗi lệnh đáp ứng điều kiện và tài khoản đủ khả năng chi trả.

Ví dụ, tài khoản A có số dư khả dụng 10.000.000 đồng:

- Lệnh X chuyển 6.000.000 đồng, khóa `TX-1001`.
- Lệnh Y chuyển 6.000.000 đồng, khóa `TX-1002`.

Hai lệnh có khóa khác nhau. Nếu ngân hàng xử lý đồng thời, không được để cả hai cùng đọc số dư 10.000.000 đồng rồi cùng ghi Nợ, khiến tài khoản âm ngoài hạn mức được phép. Ngân hàng phải giữ tiền hoặc kiểm tra và ghi Nợ theo cơ chế bảo đảm tính nhất quán trên tài khoản. Kết quả hợp lệ là một lệnh được chấp nhận và lệnh còn lại bị từ chối hoặc chờ xử lý vì không đủ số dư; tổng số tiền đã giữ và đã ghi Nợ không được vượt quá số tiền có thể sử dụng.

Nếu tài khoản có 15.000.000 đồng khả dụng, cả hai lệnh 6.000.000 đồng có thể được thực hiện và tổng số tiền ghi Nợ là 12.000.000 đồng, nếu các điều kiện khác đều đạt. Ngân hàng không được gộp hai lệnh thành một chỉ vì chúng có cùng số tiền và người thụ hưởng.

| Tiêu chí | Gửi lại cùng một lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Khóa nhận diện / mã chỉ thị | Giống nhau | Khác nhau |
| Mục đích | Lặp yêu cầu do chưa nhận được phản hồi | Khách hàng chủ động tạo hai chỉ thị riêng |
| Mã giao dịch nội bộ | Một mã giao dịch được trả lại qua các lần gửi | Mỗi lệnh có mã giao dịch riêng |
| Bút toán ghi Nợ | Tối đa một lần cho cùng nghĩa vụ | Mỗi lệnh có thể tạo bút toán riêng nếu đủ điều kiện |
| Kiểm tra số dư | Không được kiểm tra rồi trừ tiền như một giao dịch mới | Mỗi lệnh phải tham gia kiểm tra số dư và hạn mức; việc kiểm tra đồng thời phải ngăn chi vượt khả năng thanh toán |

Không nên dùng riêng tổ hợp số tiền, tài khoản và người thụ hưởng để kết luận hai lệnh là trùng nhau. Khách hàng có thể hợp lệ khi chuyển cùng một số tiền cho cùng một người thụ hưởng nhiều lần. Việc nhận diện lệnh gửi lại phải dựa trên mã chỉ thị hoặc khóa duy nhất được quản lý theo vòng đời yêu cầu.

## 5. Hạn mức, ngày giao dịch và quyền phê duyệt

Một lệnh đủ số dư vẫn có thể bị từ chối vì vượt hạn mức hoặc thiếu thẩm quyền. Ngân hàng thường áp dụng nhiều lớp giới hạn:

| Loại giới hạn | Ví dụ quy tắc |
|---|---|
| Theo tài khoản | Số tiền tối đa mỗi giao dịch, số dư tối thiểu phải duy trì, hạn mức thấu chi. |
| Theo khách hàng | Tổng tiền chuyển trong ngày, tổng giá trị giao dịch theo loại tiền hoặc nhóm người thụ hưởng. |
| Theo kênh | Hạn mức Internet Banking, Mobile Banking, ATM hoặc quầy có thể khác nhau. |
| Theo người dùng và vai trò | Người lập, người duyệt và người ký có hạn mức và phạm vi ủy quyền riêng. |
| Theo người thụ hưởng và rủi ro | Người thụ hưởng mới, giao dịch quốc tế hoặc giao dịch có dấu hiệu bất thường có thể cần bước xác thực bổ sung. |
| Theo thời gian | Giờ cut-off, ngày nghỉ, ngày làm việc và lịch của hệ thống thanh toán ảnh hưởng đến ngày xử lý hoặc ngày giá trị. |

Hạn mức phải được tính trên các giao dịch đã thực hiện và các khoản đang giữ hoặc đang chờ theo chính sách. Nếu hai lệnh được gửi đồng thời, ngân hàng không được để cả hai cùng sử dụng một phần hạn mức còn lại vượt quá giới hạn. Khi lệnh bị từ chối hoặc hủy hợp lệ, phần hạn mức đã giữ phải được hoàn lại đúng một lần.

Ngày giao dịch là ngày ngân hàng tiếp nhận hoặc xử lý lệnh theo quy định; ngày hạch toán là ngày bút toán được ghi sổ; ngày giá trị là ngày dùng để tính lãi hoặc xác định hiệu lực tài chính; ngày quyết toán là ngày nghĩa vụ giữa các bên được thanh toán. Các ngày này có thể trùng hoặc khác nhau. Với lệnh sau giờ cut-off, ngân hàng cần thông báo rõ lệnh được xử lý trong ngày hay chuyển sang ngày làm việc tiếp theo.

## 6. Ngoại lệ và cách xử lý khi chưa rõ kết quả

### 6.1. Timeout sau khi gửi lệnh

Timeout chỉ cho biết kênh chưa nhận được phản hồi trong thời gian chờ; nó không chứng minh ngân hàng chưa nhận lệnh hoặc giao dịch đã thất bại. Cách xử lý phụ thuộc điểm cuối cùng đã xác nhận:

- Nếu ngân hàng xác định chưa tiếp nhận lệnh, kênh có thể gửi lại theo cơ chế nhận diện yêu cầu.
- Nếu lệnh đã được tiếp nhận, phải tra cứu bằng mã chỉ thị hoặc khóa nhận diện và trả về cùng mã giao dịch.
- Nếu đã giữ tiền hoặc đã hạch toán nhưng chưa nhận được phản hồi cuối cùng, phải duy trì liên kết giữa khoản tiền và giao dịch; không tạo một lệnh mới để thử lại.
- Nếu ngân hàng chưa xác định được kết quả tại hệ thống thanh toán, giao dịch chuyển sang trạng thái chưa rõ kết quả hoặc chờ đối soát. Việc giải phóng tiền, hoàn tiền hoặc xác nhận thành công chỉ được thực hiện khi có bằng chứng phù hợp.

Tra cứu trạng thái cần dựa trên mã giao dịch nội bộ, mã lệnh kênh, mã tham chiếu của hệ thống thanh toán và khóa nhận diện. Khi có kết quả mới, ngân hàng cập nhật cùng giao dịch gốc và lưu dấu vết nguồn xác nhận.

### 6.2. Đã ghi Nợ nhưng chưa có xác nhận từ ngân hàng nhận

Đây là tình huống thường gặp ở chuyển tiền liên ngân hàng. Ngân hàng gửi có thể đã ghi Nợ khách hàng và gửi lệnh đi, nhưng phản hồi từ hệ thống thanh toán hoặc ngân hàng nhận bị chậm. Nhân viên không được kết luận ngay rằng tiền đã mất hoặc giao dịch thất bại.

Ngân hàng cần kiểm tra trạng thái thông điệp gửi, phản hồi chấp nhận hoặc từ chối, dữ liệu quyết toán và sao kê tài khoản thanh toán. Nếu lệnh đã quyết toán, cập nhật trạng thái và hoàn tất xác nhận. Nếu lệnh bị từ chối hoặc được trả lại, thực hiện hoàn trả hoặc đảo bút toán theo quy trình. Nếu chưa có bằng chứng, giữ trạng thái chờ đối soát và theo dõi đến khi có kết quả.

### 6.3. Nhận thông điệp lặp hoặc phản hồi không theo thứ tự

Hệ thống thanh toán có thể gửi lại thông điệp do không nhận được xác nhận kỹ thuật, hoặc các phản hồi có thể đến muộn. Ngân hàng phải nhận diện thông điệp theo mã tham chiếu và loại sự kiện để không ghi nhận cùng một kết quả tài chính hai lần. Một phản hồi đến muộn không được làm giao dịch quay ngược từ trạng thái đã hoàn tất sang trạng thái cũ.

Nếu nhận hai thông điệp có nội dung mâu thuẫn, giao dịch cần được đưa vào hàng đợi kiểm tra. Chỉ cập nhật trạng thái tài chính sau khi đối chiếu nguồn có thẩm quyền, thời điểm hiệu lực và quy tắc của kênh thanh toán.

### 6.4. Hủy và hoàn trả

Lệnh chưa hạch toán có thể được hủy nếu chưa vượt qua mốc không thể hủy của kênh thanh toán; khoản giữ liên quan được giải phóng. Lệnh đã hạch toán phải được xử lý bằng giao dịch hoàn trả hoặc bút toán đảo. Bút toán mới cần liên kết giao dịch gốc, ghi rõ lý do và số tiền hoàn trả. Nếu chỉ hoàn một phần, phải lưu số tiền còn lại và trạng thái xử lý phần chưa hoàn.

Không xóa giao dịch gốc hoặc sửa số tiền lịch sử để làm cho số dư trông như chưa từng có giao dịch. Sao kê phải thể hiện được cả giao dịch ban đầu và giao dịch hoàn trả/đảo.

## 7. Đối soát cuối ngày

Đối soát xác định các bản ghi nghiệp vụ, bút toán và dòng tiền thanh toán có cùng phản ánh một kết quả hay không. Với chuyển tiền, ngân hàng thường cần đối chiếu ít nhất các nhóm dữ liệu sau:

| Nhóm đối chiếu | Nội dung cần khớp |
|---|---|
| Lệnh và giao dịch nội bộ | Mã lệnh, mã giao dịch, tài khoản, số tiền, loại tiền, trạng thái và thời điểm tiếp nhận. |
| Giao dịch và sổ phụ khách hàng | Số tiền ghi Nợ/Ghi Có, phí, ngày hạch toán, số dư trước và sau giao dịch. |
| Giao dịch và sổ cái | Tổng bút toán Nợ bằng tổng bút toán Có theo từng loại tiền; tài khoản trung gian phản ánh đúng nghĩa vụ đang chờ. |
| Lệnh gửi và phản hồi hệ thống thanh toán | Mã tham chiếu, số tiền, loại tiền, trạng thái chấp nhận/từ chối và thông tin quyết toán. |
| Tài khoản thanh toán và sao kê đối tác | Dòng tiền thực tế, ngày giá trị, khoản quyết toán, khoản trả lại và số dư tài khoản thanh toán. |
| Phí và doanh thu | Phí đã thông báo, phí đã thu, miễn giảm và bút toán thu nhập phí. |

Các trường hợp không khớp cần được phân loại, có người hoặc bộ phận phụ trách và thời hạn xử lý:

- Có giao dịch nội bộ nhưng không tìm thấy thông điệp gửi: kiểm tra hàng đợi gửi và trạng thái phát hành lệnh.
- Có thông điệp được chấp nhận nhưng thiếu bút toán hoặc thiếu cập nhật sổ phụ: kiểm tra kết quả hạch toán và xử lý bổ sung theo quy tắc kiểm soát.
- Có ghi Nợ khách hàng nhưng chưa có kết quả quyết toán: tiếp tục tra cứu và đối soát; không gửi một lệnh mới thay thế.
- Có dòng tiền quyết toán nhưng không tìm thấy giao dịch nội bộ: đưa vào tài khoản chờ xử lý hoặc quy trình tra soát, không tự ghi Có cho một tài khoản khách hàng chưa xác định.
- Có thông điệp hoặc dòng tiền bị lặp: xác định cùng nghĩa vụ hay hai nghĩa vụ riêng trước khi tạo bút toán điều chỉnh.
- Có chênh lệch phí, tỷ giá, ngày giá trị hoặc làm tròn: đối chiếu điều khoản sản phẩm và biểu phí có hiệu lực tại thời điểm giao dịch.

Giao dịch chưa rõ kết quả phải có tuổi tồn đọng, lý do, bằng chứng đã tra cứu và hành động tiếp theo. Cuối ngày không được tự động đánh dấu thành công chỉ để đóng phiên; cũng không được tự động hoàn tiền khi chưa xác định khoản thanh toán đã được quyết toán hay chưa. Khi cần điều chỉnh, phải tạo bút toán có tham chiếu và lưu dấu vết phê duyệt.

## 8. Yêu cầu khi tải giao dịch cao

Tải cao làm tăng khả năng nhiều lệnh cùng kiểm tra một tài khoản, nhiều kênh gửi lại cùng một yêu cầu và phản hồi thanh toán đến chậm. Các yêu cầu nghiệp vụ cần đo được bằng kết quả đối với khách hàng và sổ sách.

**Độ trễ phản hồi:** xác định riêng thời gian tiếp nhận, thời gian trả trạng thái đã hạch toán cho giao dịch nội bộ và thời gian gửi/nhận phản hồi của kênh liên ngân hàng. Có thể đặt mục tiêu tham khảo cho giao dịch nội bộ: 95% phản hồi kết quả hạch toán trong 2 giây và 99% trong 5 giây ở tải thiết kế. Các ngưỡng chính thức phải được chốt theo SLA, loại giao dịch và năng lực vận hành. Không dùng thời gian phản hồi của kênh để hứa thời điểm quyết toán liên ngân hàng nếu ngân hàng không kiểm soát được lịch của hệ thống bên ngoài.

**Tính đúng của số dư:** mọi lệnh ghi Nợ đồng thời trên cùng tài khoản phải được kiểm tra theo số dư và hạn mức có hiệu lực tại thời điểm ghi nhận. Tổng số tiền đã giữ và đã ghi Nợ không được vượt số dư khả dụng cộng phần thấu chi được phép. Không được mất bút toán, ghi trùng bút toán hoặc tạo số dư tạm thời vượt hạn mức do hai giao dịch cùng đọc một số dư cũ.

**Nhận diện yêu cầu gửi lại:** cùng một khóa nhận diện và cùng nội dung phải luôn quy về một giao dịch tài chính duy nhất, kể cả khi yêu cầu được gửi lại nhiều lần qua nhiều kênh hoặc sau khi kết nối phục hồi. Khóa phải được lưu đủ lâu để bao phủ thời gian khách hàng và hệ thống có thể gửi lại theo chính sách.

**Xử lý khi quá tải:** ngân hàng cần có quy tắc tiếp nhận, xếp hàng và trả trạng thái rõ ràng. Nếu chưa thể xác nhận kết quả trong thời gian phản hồi, trả trạng thái đang xử lý hoặc chờ đối soát cùng mã tra cứu. Không báo thất bại chỉ vì hết thời gian chờ, và không yêu cầu khách hàng tạo lệnh mới để thay thế một lệnh chưa rõ kết quả.

**Đối soát sau tải cao:** sau khi hàng đợi và kết nối ổn định, phải đối chiếu các lệnh đã tiếp nhận, bút toán đã ghi, thông điệp đã gửi, phản hồi đã nhận và dòng tiền quyết toán. Các giao dịch chưa khớp cần được giữ trong danh sách xử lý đến khi có bằng chứng kết luận. Báo cáo vận hành cần thể hiện số lượng và giá trị giao dịch chờ, tuổi tồn đọng, giao dịch trùng bị chặn, giao dịch bị từ chối và chênh lệch chưa xử lý.

## 9. Ví dụ xuyên suốt: chuyển tiền từ tiếp nhận đến đối soát

Khách hàng A có tài khoản thanh toán VND với số dư sổ cái và số dư khả dụng đều là 12.000.000 đồng. A tạo lệnh chuyển 5.000.000 đồng cho B tại ngân hàng khác; phí chuyển tiền là 5.000 đồng và A chịu phí.

1. **Tiếp nhận:** ngân hàng cấp mã giao dịch `FT-2026-00081`, lưu khóa nhận diện của lệnh, tài khoản nguồn, người thụ hưởng, số tiền và phí.
2. **Kiểm tra:** tài khoản A đang hoạt động, không bị hạn chế ghi Nợ; người gửi có quyền giao dịch; người thụ hưởng và thông tin ngân hàng nhận hợp lệ; số tiền nằm trong hạn mức.
3. **Khả năng chi trả:** ngân hàng xác định tổng nghĩa vụ là 5.005.000 đồng. Nếu cần giữ tiền trước khi gửi, số dư khả dụng giảm tương ứng nhưng số dư sổ cái vẫn là 12.000.000 đồng.
4. **Phê duyệt:** xác thực của A đáp ứng chính sách cho giao dịch này. Nếu lệnh cần phê duyệt bổ sung, ngân hàng chỉ tiếp tục khi đủ thẩm quyền.
5. **Hạch toán:** khi ngân hàng ghi sổ, tài khoản tiền gửi phải trả A giảm 5.005.000 đồng; khoản phải trả thanh toán tăng 5.000.000 đồng và thu nhập phí tăng 5.000 đồng theo cấu trúc tài khoản kế toán áp dụng. Số dư sổ cái của A còn 6.995.000 đồng.
6. **Gửi và chờ kết quả:** ngân hàng gửi lệnh 5.000.000 đồng đến hệ thống thanh toán. Nếu phản hồi bị timeout, giao dịch giữ mã `FT-2026-00081` và trạng thái chờ xác nhận; không tạo thêm lệnh hoặc ghi Nợ A lần thứ hai.
7. **Đối soát:** ngân hàng tra cứu mã tham chiếu, phản hồi hệ thống thanh toán và dữ liệu quyết toán. Khi có bằng chứng quyết toán, cập nhật trạng thái và thông báo kết quả phù hợp. Nếu lệnh bị trả lại, tạo giao dịch hoàn trả hoặc đảo theo quy trình và liên kết với mã giao dịch gốc.

Nếu A bấm gửi lại lệnh ở bước 6 với cùng khóa nhận diện, ngân hàng trả về trạng thái của `FT-2026-00081`. Nếu A chủ động tạo một lệnh thứ hai với khóa mới, ngân hàng xem đó là chỉ thị độc lập và kiểm tra lại số dư khả dụng, hạn mức và quyền phê duyệt trước khi thực hiện.

## 10. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây có thể dùng để xác nhận vòng đời giao dịch đã phản ánh đúng quy tắc ngân hàng:

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| AC-01 | Gửi một lệnh hợp lệ và nhận được mã giao dịch. | Có một mã giao dịch duy nhất; lưu đầy đủ lệnh, tài khoản, số tiền, loại tiền, thời điểm và kênh gửi. |
| AC-02 | Gửi lại cùng khóa nhận diện và cùng nội dung sau khi timeout. | Trả về cùng mã giao dịch và trạng thái; chỉ có một nghĩa vụ tài chính, một lần giữ tiền và tối đa một lần ghi Nợ cho lệnh đó. |
| AC-03 | Dùng cùng khóa nhận diện nhưng thay số tiền hoặc người thụ hưởng. | Yêu cầu bị từ chối do xung đột hoặc được yêu cầu tạo lệnh mới; không sửa nội dung lệnh đã tiếp nhận. |
| AC-04 | Tạo hai lệnh riêng biệt cùng tài khoản nguồn, cùng số tiền và người thụ hưởng. | Mỗi lệnh có mã riêng; cả hai chỉ được thực hiện khi từng lệnh đáp ứng điều kiện và tổng tiền không vượt số dư khả dụng cộng hạn mức được phép. |
| AC-05 | Hai lệnh ghi Nợ đồng thời có tổng giá trị lớn hơn khả năng chi trả. | Không xảy ra ghi Nợ vượt số dư khả dụng và hạn mức; kết quả chấp nhận/từ chối nhất quán, có thể tra cứu. |
| AC-06 | Tài khoản bị hạn chế ghi Nợ hoặc người gửi không đủ thẩm quyền. | Lệnh bị từ chối hoặc chuyển đúng bước phê duyệt; không có bút toán ghi Nợ thành công. |
| AC-07 | Giao dịch đã hạch toán nhưng chưa có phản hồi quyết toán. | Hiển thị trạng thái chờ xác nhận/đối soát; không gửi lệnh thay thế, không ghi Nợ lần hai và không thông báo đã hoàn tất khi chưa đủ căn cứ. |
| AC-08 | Một giao dịch bị hủy trước hạch toán hoặc được hoàn trả sau hạch toán. | Trước hạch toán: giải phóng đúng khoản giữ. Sau hạch toán: tạo bút toán hoàn trả/đảo liên kết với giao dịch gốc; không xóa lịch sử. |
| AC-09 | Đối chiếu bút toán của một giao dịch. | Tổng Nợ bằng tổng Có theo từng loại tiền; số dư sổ phụ khớp với các bút toán đã hạch toán và tài khoản trung gian được giải thích. |
| AC-10 | Đối soát cuối ngày có giao dịch chưa rõ kết quả. | Giao dịch nằm trong danh sách chờ có mã tham chiếu, lý do, tuổi tồn đọng, bộ phận phụ trách và bước xử lý tiếp theo; không tự kết luận thành công hoặc thất bại. |
| AC-11 | Chạy tải giao dịch nội bộ ở mức tải thiết kế. | Đạt ngưỡng độ trễ p95/p99 đã thống nhất; số dư và hạn mức vẫn chính xác khi có lệnh đồng thời và lệnh gửi lại. |
| AC-12 | Khách hàng tra cứu biên nhận và sao kê. | Hiển thị đúng mã giao dịch, số tiền, phí, tổng ghi Nợ, thời điểm và trạng thái; phân biệt tiếp nhận, hạch toán và quyết toán khi các mốc khác nhau. |

Khi chốt tiêu chí hiệu năng, ngân hàng cần ghi rõ tải thiết kế, tỷ lệ giao dịch theo kênh, loại giao dịch được đo, điểm bắt đầu/kết thúc đo độ trễ và ngưỡng p95/p99. Với tiêu chí số dư, cần kiểm tra cả số dư sổ cái, số dư khả dụng, khoản giữ, hạn mức và các bút toán phát sinh; chỉ kiểm tra thông báo trên màn hình là chưa đủ.

## 11. Thuật ngữ nghiệp vụ

- **Hạch toán (posting):** ghi nhận bút toán làm thay đổi sổ phụ hoặc sổ cái theo quy tắc kế toán.
- **Quyết toán (settlement):** hoàn tất nghĩa vụ thanh toán giữa các bên tham gia theo cơ chế của hệ thống thanh toán.
- **Đối soát (reconciliation):** so sánh các nguồn dữ liệu liên quan để xác định giao dịch khớp, thiếu, thừa, lặp hoặc chưa rõ kết quả.
- **Khoản giữ (hold):** phần tiền hoặc hạn mức tạm dành riêng cho một nghĩa vụ, làm giảm khả năng sử dụng nhưng chưa nhất thiết làm thay đổi số dư sổ cái.
- **Số dư khả dụng (available balance):** số tiền khách hàng có thể sử dụng sau khi xét khoản giữ, nghĩa vụ đang chờ và hạn mức được phép.
- **Đảo bút toán (reversal):** ghi nhận bút toán đối ứng có liên kết với giao dịch gốc để sửa sai hoặc hoàn lại giá trị theo quy trình được phê duyệt.
- **Khóa nhận diện yêu cầu (idempotency key):** mã giúp ngân hàng nhận ra các lần gửi lại cùng một chỉ thị và ngăn tạo thêm nghĩa vụ tài chính cho cùng yêu cầu.

Các tên trạng thái, tài khoản kế toán, thời điểm ghi Nợ và cơ chế quyết toán cụ thể phụ thuộc sản phẩm, kênh và quy định của từng ngân hàng. Khi áp dụng, phải dùng cấu hình và quy trình đang có hiệu lực tại ngân hàng, đồng thời bảo đảm các nguyên tắc xuyên suốt: một lệnh chỉ tạo đúng nghĩa vụ tài chính của nó; số dư và hạn mức không bị sử dụng vượt quyền; mọi bút toán cân đối và truy vết được; kết quả chưa rõ phải được tra cứu và đối soát trước khi kết luận.
