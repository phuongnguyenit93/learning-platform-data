# Thông báo thành công hoặc hoàn tiền bị nhận nhiều lần

Trong giao dịch ngân hàng, khách hàng có thể nhận cùng một thông báo chuyển tiền thành công nhiều lần hoặc nhận thông báo hoàn tiền lặp lại qua SMS, email, ứng dụng và kênh chăm sóc khách hàng. Việc một thông báo được gửi hoặc nhận nhiều lần không có nghĩa giao dịch tài chính đã được thực hiện nhiều lần. Ngân hàng phải phân biệt **giao dịch gốc**, **sự kiện nghiệp vụ phát sinh từ giao dịch** và **lần gửi thông báo đến khách hàng**.

Một lệnh chuyển tiền thành công chỉ được ghi Nợ tài khoản nguồn theo số lần hạch toán hợp lệ của lệnh đó. Một khoản hoàn tiền chỉ được ghi Có theo số tiền hoàn đã được chấp nhận và thực hiện. Thông báo thành công hoặc thông báo hoàn tiền không tự tạo bút toán. Nếu hệ thống gửi lại cùng thông báo do mất xác nhận nhận tin, số dư tài khoản không được thay đổi thêm.

Ngược lại, hai lệnh chuyển tiền độc lập có mã chỉ thị riêng, được khách hàng xác nhận và được ngân hàng chấp nhận riêng có thể cùng trừ tiền trên một tài khoản, kể cả khi cùng số tiền và cùng người thụ hưởng. Ngân hàng không được gộp chúng chỉ vì nội dung giống nhau. Tương tự, hai khoản hoàn tiền độc lập có thể được ghi Có riêng nếu có hai căn cứ hoàn hợp lệ và tổng số tiền không vượt nghĩa vụ được hoàn hoặc khoản bồi hoàn được phê duyệt.

Bài viết tập trung vào nghiệp vụ ngân hàng: trạng thái chuyển tiền, trạng thái hoàn, chứng từ, mã tham chiếu, biến động số dư, bút toán, thông báo khách hàng và đối soát. Không coi việc gửi thông báo là bằng chứng duy nhất để kết luận tiền đã chuyển, đã đến người nhận hoặc đã hoàn về tài khoản.

## 1. Phân biệt giao dịch, sự kiện và thông báo

### 1.1. Ba lớp thông tin

| Lớp | Ví dụ | Ý nghĩa nghiệp vụ | Có làm thay đổi số dư? |
|---|---|---|---|
| Giao dịch tài chính | Lệnh chuyển tiền T-701; khoản hoàn R-701 | Nghĩa vụ thanh toán hoặc hoàn trả được ngân hàng xử lý | Có, khi bút toán hợp lệ được ghi sổ. |
| Sự kiện nghiệp vụ | T-701 đã ghi Nợ; T-701 đã quyết toán; R-701 đã ghi Có | Ghi nhận một thay đổi trạng thái có ý nghĩa đối với giao dịch | Bản thân sự kiện là bằng chứng/trạng thái; bút toán tương ứng chỉ được ghi một lần. |
| Thông báo | SMS báo chuyển thành công; push báo hoàn tiền; email xác nhận | Truyền đạt trạng thái đã được xác định đến khách hàng | Không. Gửi lại hoặc nhận lại thông báo không tạo bút toán. |

Một giao dịch có thể phát sinh nhiều sự kiện trong vòng đời và mỗi sự kiện có thể được thông báo qua nhiều kênh. Ví dụ, lệnh chuyển tiền có thể lần lượt được tiếp nhận, phê duyệt, ghi Nợ, gửi đi, quyết toán và xác nhận người thụ hưởng đã nhận tiền. Ngân hàng có thể gửi một thông báo ở mỗi mốc theo chính sách. Nếu một thông báo bị gửi lại, đó vẫn là cùng một sự kiện của giao dịch gốc.

### 1.2. Các mã cần phân biệt

| Mã | Phạm vi | Quy tắc sử dụng |
|---|---|---|
| `instruction_id` | Chỉ thị khách hàng | Nhận diện yêu cầu chuyển tiền ban đầu; retry cùng yêu cầu phải tham chiếu đúng chỉ thị gốc. |
| `transaction_id` | Giao dịch tài chính được ngân hàng xử lý | Nhận diện một giao dịch đã được tạo và theo dõi trong vòng đời ngân hàng. |
| `event_id` | Một sự kiện nghiệp vụ cụ thể | Cùng một sự kiện được phát lại phải giữ khả năng nhận diện là sự kiện đã xử lý. |
| `notification_id` | Một lần gửi thông báo qua một kênh | Mỗi lần thử gửi có thể có mã riêng, nhưng phải tham chiếu cùng sự kiện/giao dịch. |
| `refund_id` | Một khoản hoàn cụ thể | Nhận diện một nghĩa vụ hoàn toàn bộ hoặc một phần; không dùng mã thông báo thay cho mã hoàn. |
| `original_transaction_id` | Giao dịch gốc được hoàn | Liên kết khoản hoàn với khoản chuyển ban đầu để kiểm tra số tiền còn được hoàn. |
| `posting_reference` | Chứng từ/bút toán ghi sổ | Chứng minh biến động sổ cái đã xảy ra; thông báo không thay thế tham chiếu này. |

Không dùng `notification_id` làm mã giao dịch tài chính. Cùng một `event_id` có thể có nhiều `notification_id`; các lần gửi đó không được tạo nhiều `posting_reference` cho cùng một khoản ghi Nợ hoặc ghi Có.

### 1.3. Bằng chứng quyết định trạng thái

Trạng thái chuyển tiền hoặc hoàn tiền phải dựa trên bằng chứng nghiệp vụ phù hợp, ví dụ:

- Chứng từ ghi Nợ tài khoản nguồn và trạng thái lệnh thanh toán.
- Xác nhận quyết toán từ hệ thống thanh toán/ngân hàng nhận.
- Chứng từ ghi Có tài khoản thụ hưởng hoặc xác nhận cuối cùng được ngân hàng chấp nhận.
- Chứng từ hoàn trả từ ngân hàng đối tác và bút toán ghi Có lại tài khoản khách hàng.
- Mã bút toán, số tiền, đồng tiền, ngày hạch toán và ngày giá trị.

Việc SMS đã gửi thành công chỉ chứng minh kênh thông báo đã chuyển tin theo cơ chế của kênh. Việc ứng dụng đã nhận push không chứng minh giao dịch đã quyết toán. Nếu thông báo nói “đã hoàn tiền” nhưng chưa có bút toán ghi Có, trạng thái cần được kiểm tra và đính chính theo bằng chứng tài chính.

## 2. Tình huống A: thông báo chuyển tiền thành công được nhận nhiều lần

### 2.1. Dữ liệu giao dịch

Khách hàng Nguyễn An chuyển 12.000.000 đồng từ tài khoản A đến tài khoản B tại ngân hàng khác. Lệnh T-701 đã được phê duyệt, ghi Nợ và quyết toán thành công. Sau khi có xác nhận phù hợp, ngân hàng phát hành thông báo thành công qua ứng dụng và SMS. Do kênh thông báo gửi lại sau khi không nhận được xác nhận giao tin, khách hàng nhận hai SMS có cùng nội dung.

| Thuộc tính | Giá trị giả định |
|---|---|
| Mã chỉ thị | INS-701 |
| Mã giao dịch | T-701 |
| Mã sự kiện thành công | EVT-T701-SUCCESS |
| Mã lần gửi thông báo | NTF-701-SMS-01 và NTF-701-SMS-02 |
| Tài khoản nguồn | A – tài khoản thanh toán VND của Nguyễn An |
| Tài khoản thụ hưởng | B – tài khoản VND tại ngân hàng khác |
| Số tiền chuyển | 12.000.000 đồng |
| Số dư A trước giao dịch | 50.000.000 đồng |
| Khoản giữ hiện hữu trên A | 3.000.000 đồng |
| Số dư khả dụng trước giao dịch | 47.000.000 đồng |
| Phí | Không xét trong tình huống |
| Kết quả thanh toán | Đã quyết toán; có bằng chứng ngân hàng thụ hưởng đã ghi Có |
| Thông báo | Cùng nội dung thành công được nhận hai lần qua SMS |

### 2.2. Kết quả tài chính đúng

Lệnh T-701 chỉ ghi Nợ tài khoản A một lần 12 triệu đồng. Số dư sau ghi Nợ:

| Chỉ tiêu | Trước T-701 | Sau T-701 |
|---|---:|---:|
| Số dư sổ cái A | 50.000.000 | 38.000.000 |
| Khoản giữ hiện hữu | 3.000.000 | 3.000.000 |
| Số dư khả dụng A | 47.000.000 | 35.000.000 |
| Số tiền ghi Có cho B | 0 | 12.000.000 |

Thông báo SMS-01 và SMS-02 cùng tham chiếu T-701/EVT-T701-SUCCESS. Việc khách hàng nhận hai SMS không làm số dư A giảm thêm 12 triệu đồng và cũng không làm B nhận thêm 12 triệu đồng.

### 2.3. Cách ghi nhận thông báo

| Lần gửi | Mã sự kiện | Mã thông báo | Kết quả kênh | Tác động tài chính |
|---|---|---|---|---|
| 1 | EVT-T701-SUCCESS | NTF-701-SMS-01 | Đã gửi/đã nhận theo xác nhận kênh | Không có. |
| 2 | EVT-T701-SUCCESS | NTF-701-SMS-02 | Gửi lại cùng nội dung | Không có. |

Nhật ký thông báo phải cho biết lần thứ hai là gửi lại sự kiện đã phát sinh. Không tạo thêm giao dịch T-701 mới, không tạo thêm bút toán và không tăng số lượng giao dịch thành công trong báo cáo tài chính. Báo cáo vận hành có thể đếm hai lần gửi thông báo để đo hiệu quả kênh, nhưng báo cáo giao dịch chỉ đếm một giao dịch tài chính.

## 3. Tình huống B: thông báo hoàn tiền được nhận nhiều lần

### 3.1. Dữ liệu giao dịch gốc và khoản hoàn

Khách hàng Lê Bình chuyển 8.000.000 đồng từ tài khoản C đến người thụ hưởng tại ngân hàng khác. Lệnh T-702 đã ghi Nợ C nhưng sau đó bị ngân hàng nhận từ chối vì tài khoản thụ hưởng không hợp lệ. Ngân hàng gửi nhận lại tiền và thực hiện hoàn 8.000.000 đồng về tài khoản C theo khoản hoàn R-702. Khách hàng nhận ba thông báo “đã hoàn tiền” do kênh push và SMS gửi lại cùng sự kiện.

| Thuộc tính | Giá trị giả định |
|---|---|
| Mã giao dịch gốc | T-702 |
| Mã chỉ thị gốc | INS-702 |
| Tài khoản nguồn | C – tài khoản thanh toán VND của Lê Bình |
| Số tiền chuyển ban đầu | 8.000.000 đồng |
| Số dư C trước chuyển | 30.000.000 đồng |
| Số dư C sau khi ghi Nợ T-702 | 22.000.000 đồng |
| Lý do thất bại | Tài khoản thụ hưởng không hợp lệ |
| Mã khoản hoàn | R-702 |
| Mã sự kiện hoàn | EVT-R702-CREDITED |
| Số tiền hoàn được duyệt | 8.000.000 đồng |
| Số tiền thực tế ghi Có lại C | 8.000.000 đồng |
| Số dư C sau hoàn một lần | 30.000.000 đồng |
| Thông báo hoàn | Cùng sự kiện được gửi/nhận ba lần |

Giả định không có phí chuyển tiền hoặc phí hoàn trả trong ví dụ. Nếu có phí bị giữ lại, số tiền hoàn và số dư phải được tính theo thỏa thuận phí và bằng chứng thực tế; không tự mặc định luôn hoàn đủ số tiền ban đầu.

### 3.2. Dòng tiền và số dư đúng

| Mốc | Sự kiện | Biến động tài khoản C | Số dư C |
|---|---|---:|---:|
| Ban đầu | Trước chuyển tiền | – | 30.000.000 |
| 1 | T-702 ghi Nợ | -8.000.000 | 22.000.000 |
| 2 | T-702 bị từ chối; khoản hoàn đang chờ | 0 | 22.000.000 |
| 3 | R-702 được ghi Có | +8.000.000 | 30.000.000 |
| 4 | Thông báo hoàn được gửi lại lần 2 | 0 | 30.000.000 |
| 5 | Thông báo hoàn được gửi lại lần 3 | 0 | 30.000.000 |

Chỉ sự kiện ghi Có R-702 làm tăng số dư C. Hai lần gửi lại thông báo không làm tăng số dư. Nếu ngân hàng ghi Có 8 triệu đồng ba lần chỉ vì có ba thông báo, số dư C sẽ sai thành 46 triệu đồng; đó là lỗi hạch toán nghiêm trọng.

### 3.3. Bằng chứng hoàn tiền

Trước khi thông báo “đã hoàn tiền”, ngân hàng cần có bằng chứng khoản hoàn đã được ghi Có vào tài khoản khách hàng, hoặc trạng thái cuối cùng tương đương theo quy trình. Các mốc sau không đồng nghĩa với nhau:

- Đã yêu cầu ngân hàng đối tác trả tiền.
- Ngân hàng đối tác chấp nhận yêu cầu hoàn.
- Tiền đã được gửi về ngân hàng gửi.
- Nostro của ngân hàng gửi đã nhận tiền.
- Ngân hàng đã ghi Có lại tài khoản khách hàng.
- Thông báo hoàn tiền đã được gửi đến khách hàng.

Nếu mới nhận xác nhận ngân hàng đối tác đã khởi tạo hoàn nhưng tiền chưa về, trạng thái phù hợp là “đang hoàn/chờ nhận tiền”, không phải “đã hoàn vào tài khoản”. Nếu tiền đã về Nostro nhưng đang chờ xác minh, chưa được ghi Có tài khoản khách hàng, phải nêu rõ khoản tiền đang chờ xử lý.

## 4. Mẫu hồ sơ sự kiện và thông báo

### 4.1. Hồ sơ giao dịch gốc

Hồ sơ chuyển tiền phải giữ các trường tối thiểu:

| Nhóm | Trường dữ liệu |
|---|---|
| Chỉ thị | Mã chỉ thị, thời điểm khách hàng tạo, kênh, người xác thực, nội dung yêu cầu. |
| Giao dịch | Mã giao dịch, tài khoản nguồn, người thụ hưởng, ngân hàng nhận, số tiền, đồng tiền, phí. |
| Quyền và hạn mức | Chủ tài khoản, người lập/người duyệt, hạn mức giao dịch/ngày, kết quả kiểm tra số dư khả dụng. |
| Trạng thái | Các mốc tiếp nhận, phê duyệt, dành tiền, ghi Nợ, gửi đi, quyết toán, thành công/từ chối. |
| Bút toán | Mã chứng từ, dòng Nợ/Có, số tiền, ngày hạch toán, ngày giá trị. |
| Đối tác | Mã tham chiếu ngân hàng nhận, tham chiếu xuyên suốt, bằng chứng quyết toán hoặc từ chối. |

### 4.2. Hồ sơ sự kiện thông báo

| Trường | Nội dung cần lưu |
|---|---|
| `event_id` | Mã sự kiện nghiệp vụ, ví dụ EVT-T701-SUCCESS hoặc EVT-R702-CREDITED. |
| `transaction_id` | Giao dịch gốc mà sự kiện thuộc về. |
| `refund_id` | Mã khoản hoàn nếu sự kiện liên quan hoàn tiền. |
| Loại sự kiện | Chuyển thành công, bị từ chối, hoàn đã ghi Có, hoàn đang xử lý hoặc loại khác. |
| Nội dung đã duyệt | Mẫu thông báo, số tiền, đồng tiền và trạng thái được phép công bố. |
| Kênh | SMS, email, push, thông báo trong ứng dụng hoặc quầy. |
| `notification_id` | Mã của từng lần gửi qua kênh. |
| Thời điểm | Thời điểm tạo sự kiện, tạo thông báo, gửi, nhận xác nhận hoặc thất bại. |
| Kết quả | Đã gửi, đã nhận xác nhận kênh, thất bại, gửi lại hoặc hết hạn. |
| Liên kết chứng từ | Mã bút toán hoặc bằng chứng tài chính làm căn cứ cho nội dung thông báo. |

Thông tin cá nhân và nội dung nhạy cảm cần được giới hạn theo chính sách bảo mật. Nhật ký phải đủ để xác định khách hàng nhận cùng một thông báo bao nhiêu lần mà không cần sao chép toàn bộ dữ liệu tài khoản vào mọi bản ghi gửi.

### 4.3. Hồ sơ khoản hoàn

Mỗi khoản hoàn cần có:

- Mã `refund_id` duy nhất và mã giao dịch gốc.
- Lý do hoàn: lệnh bị từ chối, hủy hợp lệ, hoàn một phần, thu hồi hoặc điều chỉnh.
- Số tiền gốc được hoàn, đồng tiền và phí được hoàn/không hoàn.
- Số tiền còn được hoàn của giao dịch gốc.
- Bằng chứng tiền đã quay về ngân hàng và ngày giá trị.
- Tài khoản khách hàng nhận hoàn.
- Người lập, người duyệt và căn cứ phê duyệt nếu cần.
- Mã bút toán ghi Có, ngày hạch toán và trạng thái cuối cùng.
- Mã sự kiện hoàn và lịch sử các lần gửi thông báo.

Không tạo khoản hoàn chỉ từ một thông báo “đã hoàn”. Khoản hoàn phải được xác nhận bằng trạng thái thanh toán và bút toán tương ứng.

## 5. Vòng đời chuyển tiền, hoàn tiền và thông báo

### 5.1. Trạng thái chuyển tiền

| Trạng thái | Ý nghĩa | Tác động số dư thường gặp |
|---|---|---|
| Đã tiếp nhận | Ngân hàng nhận chỉ thị | Chưa thay đổi số dư nếu chưa dành tiền. |
| Chờ phê duyệt | Đang xác minh quyền/hạn mức | Chưa ghi Nợ; có thể chưa dành tiền. |
| Đã dành tiền | Số tiền được giữ cho lệnh | Số dư khả dụng giảm; số dư sổ cái chưa giảm. |
| Đã ghi Nợ | Bút toán ghi Nợ tài khoản nguồn hoàn tất | Số dư sổ cái giảm một lần. |
| Đang chuyển | Lệnh đã gửi đi, đang chờ chặng tiếp theo | Không ghi Nợ lần nữa khi thông điệp được gửi lại. |
| Đã quyết toán/đã ghi Có người nhận | Có bằng chứng hoàn tất theo định nghĩa sản phẩm | Không phát sinh thêm ghi Nợ nguồn. |
| Bị từ chối/thất bại | Lệnh không hoàn tất | Nếu đã ghi Nợ, cần theo dõi khoản hoàn; nếu chỉ dành tiền, giải phóng khoản giữ. |

### 5.2. Trạng thái hoàn tiền

| Trạng thái | Ý nghĩa | Tác động số dư khách hàng |
|---|---|---|
| Chưa yêu cầu hoàn | Chưa có quyết định hoàn | Không thay đổi. |
| Yêu cầu hoàn | Đã tạo yêu cầu/tra soát hoàn | Chưa tự động ghi Có. |
| Được chấp nhận hoàn | Có quyết định hoặc xác nhận đối tác chấp nhận hoàn | Chưa nhất thiết tiền đã về tài khoản khách hàng. |
| Đang hoàn | Tiền đang đi về ngân hàng gửi hoặc chờ đối soát | Chưa ghi Có khách hàng nếu chưa đủ điều kiện. |
| Đã nhận tiền hoàn | Ngân hàng đã nhận tiền hoàn/được xác nhận quyết toán | Có thể ghi Có sau kiểm tra và xử lý. |
| Đã ghi Có khách hàng | Bút toán hoàn đã vào tài khoản | Số dư sổ cái tăng theo số tiền thực ghi Có. |
| Hoàn thất bại/đang tra soát | Chưa xác định hoặc hoàn không thành công | Không ghi Có suy đoán; tiếp tục đối soát. |

### 5.3. Trạng thái thông báo

Trạng thái thông báo phải độc lập với trạng thái tài chính:

- Chờ tạo, đã tạo, chờ gửi.
- Đã gửi đến nhà cung cấp kênh.
- Kênh xác nhận đã nhận hoặc đã chuyển đến thiết bị nếu có dữ liệu.
- Gửi thất bại, gửi lại hoặc hết hạn.

Thông báo có thể thất bại dù giao dịch tài chính thành công. Ngược lại, thông báo có thể được gửi thành công trong khi trạng thái tài chính đang chờ, nếu nội dung chỉ nói “đã tiếp nhận yêu cầu”. Mẫu thông báo phải khớp trạng thái thực tế và không sử dụng từ “thành công” hoặc “đã hoàn tiền” khi chưa có bằng chứng phù hợp.

## 6. Bút toán và biến động số dư

### 6.1. Chuyển tiền ra ngoài

Với khoản chuyển 12 triệu đồng từ tài khoản A đến ngân hàng khác, sơ đồ bút toán khái quát theo góc nhìn ngân hàng gửi có thể là:

| Nợ | Có | Số tiền |
|---|---|---:|
| Nghĩa vụ tiền gửi phải trả khách hàng A | Phải trả chuyển tiền/clearing | 12.000.000 |

Khi quyết toán qua tài khoản đại lý hoặc hệ thống thanh toán:

| Nợ | Có | Số tiền |
|---|---|---:|
| Phải trả chuyển tiền/clearing | Tiền gửi tại ngân hàng đại lý hoặc tài khoản quyết toán | 12.000.000 |

Đây là sơ đồ khái quát; tài khoản thực tế phụ thuộc phương thức thanh toán, hệ thống tài khoản và chính sách kế toán. Điểm cần giữ là ghi Nợ nghĩa vụ tiền gửi của khách hàng chỉ một lần cho giao dịch T-701. Gửi lại thông báo thành công không tạo thêm bút toán ở bất kỳ chặng nào.

### 6.2. Chuyển tiền nội bộ

Nếu chuyển giữa hai tài khoản cùng ngân hàng, bút toán có thể trực tiếp:

| Nợ | Có | Số tiền |
|---|---|---:|
| Nghĩa vụ tiền gửi khách hàng A | Nghĩa vụ tiền gửi khách hàng B | 12.000.000 |

Nếu thông báo thành công bị gửi hai lần, số dư A vẫn chỉ giảm 12 triệu và B chỉ tăng 12 triệu. Không phát sinh dòng Nợ/Có thứ hai chỉ vì thông báo được gửi lại.

### 6.3. Ghi Có khoản hoàn

Khi ngân hàng đã nhận lại tiền và đủ điều kiện ghi Có khách hàng C, bút toán minh họa:

| Nợ | Có | Số tiền |
|---|---|---:|
| Phải trả khoản hoàn/tiền hoàn nhận về | Nghĩa vụ tiền gửi phải trả khách hàng C | 8.000.000 |

Sau khi bút toán này hoàn tất, số dư C tăng 8 triệu đồng. Ba thông báo cùng sự kiện R-702 không tạo ba dòng ghi Có.

Nếu ngân hàng đã ghi Nợ khoản phải trả hoàn nhưng tiền hoàn thực tế chưa về, cần xem xét tài khoản phải thu/clearing và chính sách kế toán phù hợp. Không ghi Có khách hàng chỉ vì ngân hàng gửi đã phát lệnh hoàn nếu chưa có căn cứ cho phép ứng trước.

### 6.4. Phí và khoản hoàn một phần

Nếu lệnh gốc có phí, cần xác định phí có được hoàn hay không theo biểu phí và nguyên nhân thất bại. Ví dụ khách hàng bị ghi Nợ 8.005.000 đồng gồm 8 triệu tiền chuyển và 5.000 phí; ngân hàng nhận lại 8 triệu nhưng phí 5.000 không được hoàn theo điều khoản. Khi đó, số dư khách hàng được ghi Có 8 triệu, không phải 8.005.000 đồng. Chứng từ phải giải thích phần phí còn lại và bút toán phí được theo dõi riêng.

Nếu hoàn một phần, ví dụ giao dịch gốc 10 triệu được duyệt hoàn 4 triệu, chỉ ghi Có 4 triệu khi khoản hoàn đó được thực hiện. Số tiền còn được hoàn tối đa là 6 triệu, trừ trường hợp có khoản bồi hoàn khác được phê duyệt riêng. Không tự coi phần còn lại đã hoàn tất.

## 7. Quy tắc nhận diện thông báo trùng và khoản hoàn trùng

### 7.1. Cùng sự kiện, nhiều lần gửi

Đây là trường hợp một sự kiện tài chính duy nhất được gửi qua nhiều kênh hoặc gửi lại nhiều lần. Các dấu hiệu:

- Cùng `transaction_id` hoặc `refund_id`.
- Cùng `event_id` và loại sự kiện.
- Nội dung, số tiền, đồng tiền và trạng thái giống nhau.
- Mỗi lần gửi có thể có `notification_id` khác nhau.
- Chỉ có một bộ bút toán tài chính cho sự kiện đó.

Kết quả xử lý: lưu từng lần gửi để đo lường kênh, liên kết về cùng sự kiện, không tạo bút toán hoặc giao dịch mới.

### 7.2. Cùng giao dịch nhưng có hai sự kiện hợp lệ khác nhau

Một giao dịch có thể có nhiều sự kiện theo thời gian, ví dụ “đã tiếp nhận”, “đã ghi Nợ”, “đã quyết toán”. Đây không phải thông báo trùng nếu mỗi thông báo phản ánh một mốc khác nhau. Tuy nhiên, các sự kiện đó vẫn thuộc cùng một giao dịch và không được làm phát sinh ghi Nợ lặp.

Ví dụ, T-701 gửi thông báo “đã tiếp nhận” lúc 09:00 và “đã hoàn tất” lúc 09:05. Hai thông báo có loại sự kiện và thời điểm khác nhau, nhưng chỉ có một giao dịch chuyển 12 triệu.

### 7.3. Hai giao dịch chuyển độc lập

Nếu khách hàng tạo T-801 và T-802 với hai mã chỉ thị riêng, hai lần xác thực riêng và hai nghĩa vụ thanh toán riêng, cả hai có thể được thực hiện dù cùng tài khoản nguồn, cùng người thụ hưởng và cùng số tiền.

Không dùng riêng tổ hợp số tiền + người nhận + thời gian gần nhau để gộp giao dịch. Cần đối chiếu mã chỉ thị, xác thực của khách hàng, thời điểm chấp nhận, nội dung mục đích và chứng từ. Nếu cả hai lệnh được chấp nhận hợp lệ và đủ số dư khả dụng, mỗi lệnh được ghi Nợ một lần.

### 7.4. Một khoản hoàn bị thông báo nhiều lần hay hai khoản hoàn riêng?

| Dấu hiệu | Cùng khoản hoàn được thông báo nhiều lần | Hai khoản hoàn độc lập |
|---|---|---|
| `refund_id` | Cùng một mã hoàn | Hai mã hoàn riêng |
| `event_id` | Cùng sự kiện hoàn đã ghi Có | Mỗi khoản hoàn có sự kiện riêng |
| Chứng từ hoàn | Một quyết định/kết quả hoàn | Hai quyết định hoặc hai phần hoàn được phê duyệt riêng |
| Bằng chứng tiền | Một lần nhận tiền hoàn cho cùng nghĩa vụ | Hai lần nhận/ghi Có riêng hoặc hai khoản hoàn phần đã được xác minh |
| Ghi Có | Một lần cho số tiền hoàn | Một lần cho mỗi khoản hoàn hợp lệ |
| Tổng hoàn | Không vượt số tiền đã được hoàn | Tổng các phần không vượt số tiền còn được hoàn, trừ bồi hoàn riêng có căn cứ |

## 8. Hoàn tiền một phần và nhiều lần hoàn hợp lệ

Không phải cứ cùng giao dịch gốc có hai khoản ghi Có là trùng. Có thể có hoàn một phần theo nhiều đợt, nhưng từng đợt phải có mã, số tiền và căn cứ riêng.

### 8.1. Ví dụ hoàn hai phần cho một giao dịch gốc

Giao dịch T-810 đã ghi Nợ khách hàng 10.000.000 đồng. Ngân hàng đối tác xác nhận hoàn theo hai đợt:

| Khoản hoàn | Mã hoàn | Số tiền | Trạng thái |
|---|---|---:|---|
| Đợt 1 | R-810-A | 4.000.000 | Đã nhận và ghi Có khách hàng |
| Đợt 2 | R-810-B | 6.000.000 | Đã nhận và ghi Có khách hàng |
| **Tổng** | | **10.000.000** | **Đã hoàn đủ gốc** |

Hai khoản hoàn là hợp lệ nếu có bằng chứng riêng cho từng phần và tổng hoàn không vượt 10 triệu đồng. Nếu thông báo của R-810-A được gửi lại ba lần, vẫn chỉ ghi Có 4 triệu cho R-810-A một lần.

### 8.2. Kiểm soát số tiền còn được hoàn

Số tiền tối đa còn được hoàn có thể được theo dõi khái quát:

\[
RefundableRemaining = OriginalDebitedAmount - ValidRefundedAmount
\]

Trong đó, `ValidRefundedAmount` là tổng các khoản hoàn đã được thực hiện hợp lệ, không phải tổng số thông báo hoàn đã gửi. Khoản hoàn đang được duyệt hoặc đang chuyển có thể được dành trong hạn mức hoàn để tránh hai yêu cầu cùng hoàn vượt số tiền; phải phân biệt khoản đã ghi Có và khoản đang chờ.

Nếu T-810 đã hoàn 4 triệu và có yêu cầu hoàn tiếp 7 triệu, số tiền yêu cầu vượt số dư còn được hoàn 6 triệu. Ngân hàng phải từ chối hoặc điều chỉnh yêu cầu theo căn cứ, không ghi Có đủ 7 triệu chỉ vì có hai mã yêu cầu khác nhau.

### 8.3. Hai giao dịch gốc độc lập cùng được hoàn

Nếu T-811 và T-812 là hai lệnh chuyển độc lập, mỗi lệnh 10 triệu đồng và mỗi lệnh bị từ chối, hai khoản hoàn 10 triệu có thể được ghi Có riêng vào cùng một tài khoản. Tổng tiền hoàn 20 triệu là hợp lệ nếu mỗi khoản gắn với một giao dịch gốc và có bằng chứng riêng.

Không cộng hai khoản hoàn vào cùng một `original_transaction_id` nếu chúng thực tế thuộc hai giao dịch gốc khác nhau. Ngược lại, không tách một khoản hoàn thành hai mã chỉ để tránh kiểm soát hạn mức hoàn.

## 9. Quy tắc trạng thái và nội dung thông báo

### 9.1. Không để thông báo cũ làm lùi trạng thái

Thông báo có thể đến không đúng thứ tự. Ví dụ, thông báo “đang xử lý” bị chậm và đến sau thông báo “đã thành công”. Ngân hàng không được đưa giao dịch từ trạng thái hoàn tất về trạng thái đang xử lý chỉ vì nhận một sự kiện cũ muộn hơn.

Việc cập nhật trạng thái cần xét thời điểm sự kiện, loại sự kiện, mã giao dịch, trạng thái hiện tại và quy tắc chuyển trạng thái hợp lệ. Sự kiện cũ có thể được lưu vào nhật ký nhưng không làm lùi trạng thái tài chính đã xác nhận.

### 9.2. Nội dung thông báo phải đúng mốc

| Trạng thái thực tế | Nội dung phù hợp | Nội dung cần tránh |
|---|---|---|
| Đã tiếp nhận lệnh | “Ngân hàng đã tiếp nhận yêu cầu chuyển tiền…” | “Chuyển tiền thành công”. |
| Đã ghi Nợ, đang chuyển | “Tài khoản đã bị ghi Nợ; giao dịch đang được xử lý…” | “Người nhận đã nhận tiền” khi chưa có bằng chứng. |
| Đã xác nhận người nhận được ghi Có | “Giao dịch đã hoàn tất/ người nhận đã được ghi Có” theo định nghĩa sản phẩm | Gửi lại một thông báo mới với mã giao dịch khác. |
| Đã yêu cầu hoàn | “Ngân hàng đang xử lý yêu cầu hoàn…” | “Đã hoàn tiền vào tài khoản”. |
| Tiền hoàn đang về | “Khoản hoàn đang được xử lý/đối soát…” | “Đã cộng tiền” khi chưa ghi Có. |
| Đã ghi Có tiền hoàn | “Đã ghi Có khoản hoàn X đồng vào tài khoản…” | Thông báo số tiền khác với bút toán thực tế. |

Thông báo nên có mã tham chiếu giao dịch/hoàn, số tiền, đồng tiền, thời điểm và trạng thái phù hợp. Không hiển thị toàn bộ số tài khoản hoặc dữ liệu nhạy cảm nếu không cần thiết.

### 9.3. Sửa thông báo sai

Nếu ngân hàng đã gửi thông báo thành công nhưng sau đó xác định giao dịch chưa hoàn tất hoặc bị đảo, cần gửi thông báo đính chính theo chính sách, liên kết với thông báo gốc và giải thích trạng thái mới. Không xóa lịch sử thông báo cũ. Nếu đã ghi Có tiền hoàn nhưng sau đó bút toán bị đảo do lỗi, phải thông báo và xử lý số dư theo căn cứ riêng; không coi thông báo ban đầu là chứng từ thay thế bút toán.

## 10. Ngoại lệ và cách xử lý

| Tình huống | Kiểm soát cần thực hiện | Kết quả mong đợi |
|---|---|---|
| Cùng thông báo thành công được gửi hai lần | So sánh `event_id`, `transaction_id` và mã bút toán | Lưu hai lần gửi; chỉ một giao dịch và một bộ bút toán. |
| Thông báo gửi thất bại nhưng giao dịch thành công | Tra cứu trạng thái tài chính và gửi lại thông báo theo sự kiện gốc | Không thực hiện lại giao dịch; chỉ thử gửi thông báo. |
| Thông báo đến trước khi bút toán được xác nhận | Đối chiếu posting và trạng thái thanh toán | Chưa công bố thành công; đính chính nếu đã gửi sai. |
| Thông báo cũ đến sau thông báo mới | So sánh thứ tự và thời điểm sự kiện | Lưu sự kiện cũ nhưng không làm lùi trạng thái hiện tại. |
| Cùng thông báo hoàn tiền được gửi nhiều kênh | Liên kết cùng `refund_id`/`event_id` | Một khoản hoàn, nhiều lần gửi; không ghi Có lặp. |
| Có thông báo hoàn nhưng tiền chưa về | Đối chiếu ngân hàng đối tác, Nostro và trạng thái hoàn | Chuyển trạng thái đang hoàn/chờ; chưa ghi Có khách hàng nếu chưa đủ căn cứ. |
| Tiền hoàn đã về nhưng chưa ghi Có khách hàng | Đối chiếu khoản phải trả hoàn và điều kiện tài khoản | Theo dõi khoản chờ; ghi Có khi đủ điều kiện, không thông báo đã cộng tiền trước. |
| Bút toán hoàn đã ghi Có nhưng thông báo thất bại | Tra cứu `refund_id` và posting | Gửi lại thông báo; không ghi Có lần hai. |
| Một khoản hoàn được chia hai đợt | Kiểm tra hai `refund_id`, số tiền và quyết định | Ghi Có mỗi đợt một lần; tổng không vượt khoản được hoàn. |
| Hai giao dịch gốc riêng cùng được hoàn | Kiểm tra hai `original_transaction_id` | Xử lý hai khoản hoàn riêng, kể cả cùng tài khoản nhận. |
| Hai thông điệp hoàn giống nhau nhưng khác mã hoàn | Đối chiếu quyết định, tiền thực nhận và giao dịch gốc | Không tự động coi là hai khoản hợp lệ; xác minh trước khi ghi Có. |
| Hai lệnh chuyển độc lập cùng số tiền/cùng người nhận | Đối chiếu chỉ thị và xác thực khách hàng | Ghi Nợ mỗi lệnh nếu cả hai hợp lệ và đủ số dư. |
| Một lệnh chuyển được gửi lại cùng mã | Tra cứu trạng thái lệnh gốc và các bút toán | Không tạo lần ghi Nợ thứ hai. |
| Tài khoản nguồn không đủ số dư cho hai lệnh độc lập | Kiểm tra khả dụng cộng dồn và thứ tự chấp nhận | Chỉ chấp nhận lệnh đủ điều kiện; không dùng trùng số dư. |
| Khoản hoàn vượt số tiền gốc còn được hoàn | Đối chiếu tổng hoàn đã ghi Có và đang được dành | Từ chối/chờ xử lý phần vượt; yêu cầu căn cứ bồi hoàn riêng nếu có. |
| Thông báo hoàn ghi sai số tiền | Đối chiếu `refund_id` và bút toán | Đính chính nội dung; không sửa bút toán nếu bút toán đúng. |
| Giao dịch bị đảo sau khi đã gửi thông báo thành công | Kiểm tra căn cứ đảo và trạng thái cuối cùng | Lưu thông báo gốc, phát hành đính chính và xử lý bút toán đảo có tham chiếu. |

## 11. Tải cao, độ trễ và tính đúng của số dư

Khi tải cao, một giao dịch có thể tạo nhiều sự kiện và nhiều lần gửi thông báo do timeout hoặc kênh không phản hồi. Ngân hàng phải bảo đảm số dư và bút toán được kiểm soát độc lập với số lần gửi tin. Tăng số lần thử gửi thông báo không được làm tăng số lần ghi Nợ hoặc ghi Có.

### 11.1. Độ trễ cần theo dõi

- SLA từ lúc tiếp nhận lệnh đến khi có trạng thái tài chính cuối cùng.
- P95/P99 thời gian ghi Nợ, quyết toán, ghi Có người nhận và hoàn tiền.
- P95/P99 thời gian tạo và gửi thông báo sau khi sự kiện nghiệp vụ đã được xác nhận.
- Tỷ lệ thông báo gửi lại, gửi thất bại, nhận muộn hoặc đến sai thứ tự.
- Số giao dịch thành công nhưng chưa thông báo được và số thông báo đã gửi nhưng giao dịch còn chờ.
- Số khoản hoàn đang chờ, tuổi tồn đọng và tỷ lệ hoàn chưa đối soát được.

Phải đo riêng độ trễ tài chính và độ trễ thông báo. Một giao dịch có thể hoàn tất đúng SLA tài chính nhưng thông báo đến muộn; hoặc thông báo được gửi nhanh trong khi giao dịch còn đang xử lý. Hai chỉ số không thay thế nhau.

### 11.2. Tính đúng của số dư khi có retry

Trong xử lý đồng thời, cần bảo đảm:

- Một `transaction_id` chỉ có một lần ghi Nợ gốc theo trạng thái được chấp nhận.
- Cùng sự kiện thành công được gửi nhiều lần không tạo thêm giao dịch hoặc bút toán.
- Một `refund_id` chỉ tạo một lần ghi Có cho số tiền hoàn của mã đó.
- Nhiều khoản hoàn độc lập phải được kiểm tra tổng số tiền còn được hoàn của giao dịch gốc.
- Hai chỉ thị chuyển tiền độc lập được kiểm tra cộng dồn số dư khả dụng và hạn mức trước khi chấp nhận.
- Thông báo đến muộn không làm lùi trạng thái tài chính đã xác nhận.
- Phí và thuế chỉ được ghi nhận theo số lần nghiệp vụ hợp lệ, không theo số lần gửi thông báo.
- Bút toán đảo/hoàn có tham chiếu gốc và không xóa lịch sử giao dịch.

### 11.3. Giao dịch chưa rõ kết quả

Nếu ngân hàng đã ghi Nợ nhưng chưa rõ lệnh đã quyết toán hay chưa, cần tra cứu theo mã lệnh gốc, đối chiếu khoản giữ, bút toán, clearing/Nostro và phản hồi đối tác. Không tạo lệnh mới chỉ vì thông báo thành công chưa đến.

Nếu ngân hàng đã yêu cầu hoàn nhưng chưa rõ tiền đã về, tiếp tục theo dõi khoản hoàn theo `refund_id` và giao dịch gốc. Không ghi Có khách hàng chỉ dựa trên thông báo “đã yêu cầu hoàn” hoặc “đối tác đã chấp nhận hoàn”.

Nếu đã ghi Có khách hàng nhưng thông báo bị gửi lại, tra cứu bút toán hoàn và trả trạng thái gốc. Nếu chưa ghi Có, thông báo cần phản ánh đang xử lý; không tạo bút toán để khớp thông báo.

### 11.4. Đối soát cuối ngày

Đối soát cần tách ba nhóm:

1. **Giao dịch tài chính:** chỉ thị, mã giao dịch, bút toán ghi Nợ/Ghi Có, quyết toán, hoàn và đảo.
2. **Sự kiện nghiệp vụ:** các mốc thành công, thất bại, yêu cầu hoàn, hoàn đã ghi Có và đính chính.
3. **Thông báo:** số lần gửi, kênh, kết quả gửi/nhận, thông báo gửi lại và thông báo đến muộn.

Đối chiếu giao dịch tài chính với sổ cái, sổ phụ, clearing/Nostro và xác nhận ngân hàng đối tác. Đối chiếu sự kiện với trạng thái hiện tại và bút toán tương ứng. Đối chiếu thông báo với sự kiện để phát hiện thông báo trùng, thiếu thông báo hoặc thông báo sai trạng thái.

Các sai lệch cần phát hiện:

- Một sự kiện thành công tạo hai lần ghi Nợ.
- Một `refund_id` tạo hai lần ghi Có.
- Có thông báo hoàn nhưng không có bút toán hoàn.
- Có bút toán hoàn nhưng thông báo báo thất bại hoặc chưa cập nhật.
- Hai giao dịch độc lập bị gộp thành một do nội dung giống nhau.
- Cùng một lệnh bị gửi lại nhưng tạo hai mã giao dịch tài chính.
- Tổng tiền hoàn vượt số tiền được hoàn của giao dịch gốc.
- Trạng thái hiện tại bị lùi do sự kiện cũ đến muộn.

Mỗi sai lệch cần có mã giao dịch, mã sự kiện, mã hoàn nếu có, mã thông báo, tài khoản, số tiền, đồng tiền, thời điểm, posting reference, trạng thái và người xử lý. Không tạo bút toán điều chỉnh chỉ để làm số liệu thông báo khớp với số dư; phải xác định sự kiện tài chính nào đã thực sự xảy ra.

## 12. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra việc gửi lại thông báo và xử lý khoản hoàn. Phí, thời gian, trạng thái cuối cùng và quy tắc hoàn phải theo hợp đồng và chính sách ngân hàng thực tế.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| RI-01 | T-701 chuyển 12 triệu, A có 50 triệu trước giao dịch | Ghi Nợ A một lần; số dư sổ cái còn 38 triệu. |
| RI-02 | T-701 thành công, cùng sự kiện được gửi hai SMS | Có hai bản ghi gửi thông báo nhưng chỉ một giao dịch và một lần ghi Nợ. |
| RI-03 | Thông báo thành công được gửi qua SMS, email và push | Mỗi kênh có bản ghi gửi riêng; tất cả tham chiếu cùng sự kiện; không đổi số dư. |
| RI-04 | Thông báo thất bại nhưng giao dịch đã quyết toán | Gửi lại thông báo theo mã sự kiện; không thực hiện lại lệnh chuyển. |
| RI-05 | Thông báo “đã tiếp nhận” đến trước xác nhận tài chính | Không hiển thị thành công cuối cùng khi chưa có bằng chứng. |
| RI-06 | Thông báo “đang xử lý” đến muộn sau “đã thành công” | Lưu lịch sử nhưng không làm lùi trạng thái tài chính. |
| RI-07 | T-702 ghi Nợ 8 triệu, sau đó R-702 ghi Có hoàn 8 triệu | Số dư C trở về 30 triệu sau một lần hoàn. |
| RI-08 | Cùng EVT-R702-CREDITED được thông báo ba lần | Chỉ có một lần ghi Có 8 triệu; ba lần gửi không tạo bút toán mới. |
| RI-09 | Đã có thông báo “đã yêu cầu hoàn” nhưng tiền chưa về | Trạng thái là đang hoàn/chờ; không ghi Có khách hàng. |
| RI-10 | Tiền hoàn đã về Nostro nhưng chưa đủ điều kiện ghi Có | Theo dõi khoản phải trả hoàn/chờ; số dư khách hàng chưa tăng. |
| RI-11 | R-702 đã ghi Có khách hàng nhưng SMS thất bại | Gửi lại thông báo; không ghi Có lần hai. |
| RI-12 | T-810 có hai khoản hoàn R-810-A 4 triệu và R-810-B 6 triệu | Hai khoản hoàn được ghi Có riêng; tổng không vượt gốc 10 triệu. |
| RI-13 | T-810 đã hoàn 4 triệu, yêu cầu hoàn tiếp 7 triệu | Chỉ còn tối đa 6 triệu được hoàn; xử lý phần vượt theo căn cứ. |
| RI-14 | T-811 và T-812 là hai giao dịch gốc độc lập, mỗi giao dịch 10 triệu bị từ chối | Có thể ghi Có hai khoản hoàn 10 triệu riêng khi đủ bằng chứng; không gộp giao dịch gốc. |
| RI-15 | Một `refund_id` được gửi thông báo qua nhiều kênh | Mỗi thông báo tham chiếu cùng khoản hoàn; một lần ghi Có. |
| RI-16 | Hai thông điệp hoàn có mã khác nhau nhưng cùng giao dịch gốc và cùng số tiền | Chuyển xác minh; không tự động ghi Có cả hai. |
| RI-17 | T-801 và T-802 có hai chỉ thị độc lập, cùng tài khoản nguồn, cùng người nhận, mỗi lệnh 5 triệu | Ghi Nợ hai lần nếu cả hai được xác thực/phê duyệt và đủ số dư; mỗi lệnh có mã riêng. |
| RI-18 | Một chỉ thị T-801 bị gửi lại cùng mã nhiều lần | Chỉ một giao dịch tài chính và một lần ghi Nợ. |
| RI-19 | Tài khoản có khả dụng 8 triệu, hai lệnh độc lập mỗi lệnh 5 triệu | Không chấp nhận cả hai dựa trên cùng số dư; kiểm tra lại khả dụng sau lệnh được chấp nhận trước. |
| RI-20 | Giao dịch chuyển có phí và khoản hoàn không hoàn phí theo điều khoản | Hoàn đúng tiền gốc; phí được theo dõi riêng và giải thích rõ. |
| RI-21 | Khoản hoàn bị khấu trừ phí ngân hàng trung gian | Ghi Có số tiền thực nhận theo căn cứ; tách phí và người chịu phí. |
| RI-22 | Thông báo hoàn ghi 8 triệu nhưng bút toán chỉ ghi Có 7,9 triệu | Phát hiện sai lệch nội dung; đính chính thông báo hoặc xử lý bút toán theo bằng chứng, không tự cộng thêm 100.000 đồng. |
| RI-23 | Thông báo thành công được gửi nhưng sau đó giao dịch bị đảo hợp lệ | Giữ lịch sử thông báo gốc, phát hành đính chính và ghi nhận bút toán đảo có tham chiếu. |
| RI-24 | Hệ thống nhận lại sự kiện hoàn sau khi đã ghi Có | Tra cứu `refund_id` và posting; không ghi Có lặp. |
| RI-25 | Tải cao làm nhiều thông báo của cùng sự kiện được gửi lại | Báo cáo P95/P99 và số lần gửi; số dư và số bút toán không đổi do retry thông báo. |
| RI-26 | Nhiều lệnh độc lập cùng tài khoản được gửi đồng thời | Cộng dồn số tiền đã dành/đã ghi Nợ; không vượt số dư khả dụng và hạn mức. |
| RI-27 | Có thông báo hoàn nhưng không có bút toán hoàn tương ứng | Đưa vào danh sách sai lệch; không kết luận khách hàng đã nhận tiền. |
| RI-28 | Có bút toán hoàn nhưng thiếu thông báo | Giao dịch tài chính vẫn đúng; tạo nhiệm vụ gửi thông báo theo sự kiện gốc. |
| RI-29 | Đối soát thấy một `refund_id` có hai posting reference ghi Có | Chặn/điều tra khoản ghi trùng; điều chỉnh bằng bút toán có căn cứ, giữ lịch sử. |
| RI-30 | Cuối ngày còn khoản hoàn chưa rõ kết quả | Có mã giao dịch gốc, mã hoàn, số tiền, trạng thái, ngân hàng đang xử lý, người phụ trách và hạn xử lý. |

### 12.1. Tự đối chiếu tình huống thông báo thành công

Với T-701:

1. Số dư A ban đầu 50.000.000 đồng.
2. T-701 ghi Nợ 12.000.000 đồng một lần.
3. Số dư sổ cái A còn 38.000.000 đồng.
4. Khoản giữ cũ 3.000.000 đồng vẫn còn; số dư khả dụng là 35.000.000 đồng.
5. EVT-T701-SUCCESS được gửi qua hai notification ID khác nhau.
6. Hai lần gửi không tạo thêm giao dịch, bút toán hoặc biến động số dư.

### 12.2. Tự đối chiếu tình huống hoàn tiền

Với T-702/R-702:

1. Số dư C ban đầu 30.000.000 đồng.
2. T-702 ghi Nợ 8.000.000 đồng; số dư còn 22.000.000 đồng.
3. R-702 được thực hiện và ghi Có 8.000.000 đồng một lần; số dư trở lại 30.000.000 đồng.
4. EVT-R702-CREDITED được gửi ba lần; số dư vẫn 30.000.000 đồng.
5. Nếu có hai khoản hoàn hợp lệ, phải có hai `refund_id` và bằng chứng riêng; tổng hoàn phải nằm trong số tiền còn được hoàn.

## 13. Checklist vận hành

Trước khi xác nhận trạng thái và gửi thông báo, người xử lý cần kiểm tra:

- [ ] Đã xác định đúng chỉ thị và giao dịch gốc.
- [ ] Đã phân biệt giao dịch tài chính, sự kiện nghiệp vụ và lần gửi thông báo.
- [ ] Đã có bằng chứng cho trạng thái thành công, quyết toán hoặc hoàn tiền.
- [ ] Mã sự kiện liên kết đúng `transaction_id` hoặc `refund_id`.
- [ ] Mỗi lần gửi có `notification_id` riêng nhưng cùng tham chiếu sự kiện gốc khi retry.
- [ ] Nội dung thông báo phản ánh đúng trạng thái và số tiền thực tế.
- [ ] Gửi lại thông báo không tạo bút toán ghi Nợ/Ghi Có mới.
- [ ] Gửi lại chỉ thị chuyển tiền cùng mã không tạo giao dịch tài chính thứ hai.
- [ ] Hai chỉ thị độc lập được xác minh riêng và kiểm tra cộng dồn số dư khả dụng.
- [ ] Mỗi khoản hoàn có mã riêng, liên kết giao dịch gốc và căn cứ hoàn.
- [ ] Tổng hoàn đã ghi Có và đang được dành không vượt số tiền được hoàn.
- [ ] Phí được hoàn/không hoàn theo biểu phí và có bút toán riêng.
- [ ] Sự kiện cũ đến muộn không làm lùi trạng thái tài chính.
- [ ] Bút toán đảo/hoàn có tham chiếu và giữ lịch sử giao dịch gốc.
- [ ] Đã đối chiếu sổ cái, clearing/Nostro, khoản hoàn và nhật ký thông báo.
- [ ] Mọi kết quả chưa rõ có người phụ trách, trạng thái và thời hạn xử lý.

Một thông báo chỉ được coi là chính xác khi nội dung khớp với trạng thái tài chính đã được xác minh. Nhiều lần gửi cùng thông báo phải được ghi nhận như nhiều lần truyền tin của cùng một sự kiện; chỉ thị độc lập và khoản hoàn độc lập phải được nhận diện bằng mã, hồ sơ, căn cứ và bút toán riêng. Số dư khách hàng thay đổi theo giao dịch tài chính hợp lệ, không thay đổi theo số lần thông báo được gửi hoặc nhận.
