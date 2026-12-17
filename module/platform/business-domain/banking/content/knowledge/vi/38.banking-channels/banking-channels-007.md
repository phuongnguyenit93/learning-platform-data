# Mất quyền truy cập trong khi còn lệnh chờ phê duyệt

Trong ngân hàng số, khách hàng hoặc người dùng doanh nghiệp có thể mất quyền truy cập sau khi đã tạo lệnh giao dịch nhưng trước khi lệnh được phê duyệt đầy đủ. Nguyên nhân có thể là quên mật khẩu, mất thiết bị xác thực, SIM bị khóa, tài khoản người dùng bị khóa do đăng nhập sai, token bị thu hồi, thay đổi vai trò, nhân viên nghỉ việc, nghi ngờ gian lận hoặc ngân hàng tạm dừng kênh để bảo vệ khách hàng.

Mất quyền truy cập là thay đổi trạng thái của **người dùng, thiết bị, phiên đăng nhập hoặc phương thức xác thực**. Nó không tự xác định trạng thái của **lệnh giao dịch**. Một lệnh đã được gửi và đang chờ người có thẩm quyền phê duyệt vẫn có thể tồn tại trong hàng đợi sau khi người tạo lệnh không đăng nhập được. Lệnh có thể tiếp tục chờ người phê duyệt khác, bị từ chối, bị hủy theo yêu cầu hợp lệ hoặc hết hạn theo chính sách. Không được tự động coi lệnh đã được phê duyệt, đã thất bại hoặc đã bị hủy chỉ vì người tạo mất quyền truy cập.

Ngân hàng phải kiểm soát riêng quyền truy cập, quyền tạo lệnh, quyền phê duyệt, quyền giải phóng lệnh và trạng thái tài chính. Khi khôi phục quyền truy cập, người dùng chỉ được thực hiện các hành động mà vai trò hiện tại cho phép. Khôi phục mật khẩu hoặc cấp lại thiết bị xác thực không được bỏ qua maker-checker, không tự phê duyệt lệnh cũ và không tạo một lệnh mới thay thế lệnh đang chờ.

## 1. Phân biệt trạng thái truy cập và trạng thái giao dịch

Đây là nguyên tắc quan trọng nhất của tình huống. Một người dùng có thể bị khóa trong khi lệnh của họ vẫn đang chờ phê duyệt; một người phê duyệt có thể bị thu hồi quyền trong khi lệnh đã có một phê duyệt hợp lệ; hoặc kênh đăng nhập có thể gián đoạn trong khi hệ thống thanh toán đã tiếp nhận lệnh.

| Đối tượng | Trạng thái ví dụ | Ý nghĩa nghiệp vụ |
|---|---|---|
| Người dùng | Active | Được phép đăng nhập theo phương thức và phạm vi đã cấp |
| Người dùng | Locked | Tạm khóa do chính sách bảo mật, đăng nhập sai hoặc yêu cầu kiểm soát |
| Người dùng | Suspended | Tạm đình chỉ quyền truy cập/quyền giao dịch trong thời gian rà soát |
| Người dùng | Revoked/Disabled | Quyền truy cập hoặc tư cách sử dụng đã bị thu hồi/vô hiệu hóa |
| Thiết bị/token | Active | Được đăng ký và còn hiệu lực xác thực |
| Thiết bị/token | Lost/Revoked | Không được dùng để xác thực hoặc phê duyệt mới |
| Phiên đăng nhập | Expired | Phiên hết hạn; người dùng cần xác thực lại |
| Phiên đăng nhập | Terminated | Phiên bị kết thúc bởi người dùng hoặc ngân hàng |
| Lệnh giao dịch | Draft | Chưa gửi để phê duyệt; chưa tạo nghĩa vụ xử lý thanh toán |
| Lệnh giao dịch | Pending approval | Đã gửi và đang chờ đủ số phê duyệt theo chính sách |
| Lệnh giao dịch | Partially approved | Đã có một hoặc một số phê duyệt nhưng chưa đủ quorum |
| Lệnh giao dịch | Approved/Ready | Đủ phê duyệt và chờ bước thực hiện/kiểm tra cuối nếu có |
| Lệnh giao dịch | Executing | Đã chuyển sang xử lý thanh toán |
| Lệnh giao dịch | Unknown | Chưa xác định được kết quả xử lý cuối cùng |
| Lệnh giao dịch | Settled | Đã hoàn tất thanh toán theo xác nhận hợp lệ |
| Lệnh giao dịch | Rejected/Cancelled/Expired | Không tiếp tục xử lý theo trạng thái cuối tương ứng |

### 1.1. Khóa người dùng không tự hủy lệnh

Ví dụ, nhân viên kế toán tạo lệnh chuyển 80.000.000 đồng và gửi phê duyệt. Sau đó điện thoại của nhân viên bị mất và ngân hàng khóa tài khoản đăng nhập. Lệnh đã gửi vẫn phải giữ mã giao dịch, số tiền, người thụ hưởng, thời điểm gửi, trạng thái phê duyệt và lịch sử xử lý. Người phê duyệt còn quyền có thể tiếp tục xem xét nếu chính sách không yêu cầu đình chỉ toàn bộ lệnh liên quan.

Nếu lý do khóa là nghi ngờ tài khoản bị chiếm đoạt, ngân hàng có thể phải tạm dừng lệnh chưa thực hiện và rà soát các lệnh do người dùng đó tạo. Việc tạm dừng phải là hành động kiểm soát có căn cứ, có người/đơn vị chịu trách nhiệm và có thời hạn rà soát; không âm thầm xóa lệnh.

### 1.2. Hết phiên đăng nhập không giống mất quyền phê duyệt

Phiên đăng nhập hết hạn chỉ yêu cầu xác thực lại. Quyền phê duyệt được cấp theo vai trò, tài khoản doanh nghiệp, hạn mức và trạng thái ủy quyền. Nếu vai trò vẫn còn hiệu lực, người phê duyệt có thể đăng nhập lại bằng phương thức được phép và tiếp tục xử lý. Nếu quyền phê duyệt đã bị thu hồi, đăng nhập thành công cũng không khôi phục quyền đó.

### 1.3. Khóa kênh không đồng nghĩa lệnh thanh toán đã thất bại

Nếu ứng dụng bị gián đoạn sau khi gửi lệnh, cần tra cứu mã lệnh trong hệ thống giao dịch và kênh thanh toán. Không kết luận thất bại chỉ vì màn hình không hiển thị kết quả. Nếu lệnh đã được chấp nhận hoặc đã chuyển sang hệ thống thanh toán, phải theo dõi trạng thái thực tế và tránh gửi lại bằng mã mới.

## 2. Các tình huống mất quyền truy cập thường gặp

| Tình huống | Người/đối tượng bị ảnh hưởng | Câu hỏi nghiệp vụ cần xác định |
|---|---|---|
| Quên mật khẩu hoặc khóa do nhập sai | Người tạo lệnh hoặc người phê duyệt | Lệnh đã gửi có tiếp tục chờ không? Có thể khôi phục quyền theo quy trình nào? |
| Mất điện thoại/SIM | Thiết bị và phương thức OTP/push approval | Token có bị thu hồi ngay không? Các lệnh chờ có cần rà soát do nguy cơ chiếm đoạt? |
| Thay thiết bị | Người dùng cần đăng ký thiết bị mới | Thiết bị cũ đã bị vô hiệu hóa chưa? Có cần xác minh bổ sung trước khi phê duyệt lệnh giá trị cao? |
| Token/chứng thư số hết hạn | Người phê duyệt | Chữ ký đã tạo trước khi hết hạn có hợp lệ không? Có thể ký lại trên phiên bản lệnh nào? |
| Tài khoản nghi ngờ bị chiếm đoạt | Người dùng và các lệnh liên quan | Có phải tạm dừng lệnh chưa thực hiện, thu hồi token và mở tra soát không? |
| Nhân viên nghỉ việc/chuyển vị trí | Người dùng doanh nghiệp | Ủy quyền phê duyệt nào cần thu hồi? Lệnh chờ do người này tạo hoặc duyệt được chuyển xử lý ra sao? |
| Quản trị viên doanh nghiệp thu hồi vai trò | Người tạo lệnh/người phê duyệt | Quyền mới có hiệu lực lúc nào? Các phê duyệt trước đó còn giá trị không? |
| Người đại diện pháp luật thay đổi | Tổ chức khách hàng | Hồ sơ pháp lý, người ký và ma trận ủy quyền có cần cập nhật trước giao dịch mới? |
| Tài khoản doanh nghiệp bị ngân hàng tạm đình chỉ | Nhiều người dùng trong cùng tổ chức | Lệnh nào bị dừng, lệnh nào đã được chấp nhận, và ai có quyền yêu cầu giải quyết? |
| Kênh ngân hàng số gián đoạn | Nhiều người dùng | Lệnh đã tiếp nhận được xử lý tiếp hay giữ chờ? Cách thông báo và tra cứu trạng thái? |
| Thiết bị xác thực bị thu hồi hàng loạt | Nhóm người dùng | Có kênh xác thực thay thế được phê duyệt không? Có rủi ro vượt kiểm soát maker-checker? |
| Người phê duyệt duy nhất không thể truy cập | Lệnh cần một hoặc nhiều phê duyệt | Có người thay thế hợp lệ trong ma trận ủy quyền không? Lệnh có hết hạn trước khi thay thế? |

### 2.1. Mất quyền truy cập do sự cố cá nhân

Quên mật khẩu, mất điện thoại hoặc đổi số điện thoại thường cần quy trình xác minh danh tính và đăng ký lại phương thức xác thực. Ngân hàng phải xác định lệnh đang chờ nào do người dùng tạo hoặc đã được người dùng phê duyệt, đặc biệt nếu thiết bị có nguy cơ bị người khác sử dụng.

### 2.2. Mất quyền do thay đổi tổ chức

Ở khách hàng doanh nghiệp, nhân viên có thể nghỉ việc, chuyển bộ phận hoặc bị thu hồi ủy quyền. Quyền cần được cập nhật theo hồ sơ pháp lý, quyết định của tổ chức và ma trận ủy quyền hiện hành. Người dùng mới được thêm vào không tự động kế thừa quyền phê duyệt của người cũ; cần cấp vai trò, hạn mức và phạm vi tài khoản riêng.

### 2.3. Mất quyền do biện pháp kiểm soát của ngân hàng

Ngân hàng có thể khóa người dùng, token hoặc kênh khi phát hiện hành vi bất thường, rủi ro lộ thông tin hoặc yêu cầu tuân thủ. Khi đó cần phân biệt lệnh chưa gửi, lệnh đã gửi chờ phê duyệt và lệnh đã chuyển sang xử lý thanh toán. Mức độ can thiệp phải tương ứng với rủi ro và quyền hợp đồng.

## 3. Vòng đời lệnh có nhiều bước phê duyệt

Trong kênh doanh nghiệp, lệnh thường được tạo bởi maker và được một hoặc nhiều checker/approver phê duyệt. Một số tổ chức có thêm bước kiểm soát hoặc release cuối cùng. Ma trận có thể quy định một người phê duyệt, hai người đồng phê duyệt, một người trong nhóm A cộng một người trong nhóm B, hoặc quorum theo số tiền.

```mermaid
flowchart TD
    A[Maker tạo lệnh] --> B[Lưu Draft]
    B --> C[Maker gửi lệnh]
    C --> D[Pending approval]
    D --> E[Kiểm tra người phê duyệt và ma trận quyền]
    E --> F{Đủ phê duyệt?}
    F -- Chưa --> G[Partially approved / tiếp tục chờ]
    G --> H{Có người đủ quyền còn khả dụng?}
    H -- Có --> E
    H -- Không --> I[Giữ chờ, chuyển quy trình thay thế hoặc hết hạn]
    F -- Đủ --> J[Approved / Ready]
    J --> K[Kiểm tra số dư, hạn mức, ngày hiệu lực và kiểm soát cuối]
    K --> L{Được thực hiện?}
    L -- Không --> M[Rejected / Cancelled / Exception]
    L -- Có --> N[Executing]
    N --> O{Có xác nhận cuối?}
    O -- Chưa rõ --> P[UNKNOWN / đối soát]
    O -- Có --> Q[Settled / Failed]
```

### 3.1. Draft

Lệnh còn ở trạng thái nháp chưa được gửi vào quy trình phê duyệt. Nếu maker mất quyền truy cập, lệnh nháp có thể được giữ, tự hết hạn hoặc bị xóa theo chính sách. Vì chưa được gửi, không được coi là đã có cam kết thanh toán hoặc đã giữ chỗ số dư, trừ khi ngân hàng có cơ chế reservation riêng và đã ghi nhận rõ.

### 3.2. Pending approval

Lệnh đã được gửi và đang chờ đủ người phê duyệt. Hệ thống phải giữ snapshot của nội dung lệnh, người tạo, người được chỉ định phê duyệt, hạn mức áp dụng, thời điểm gửi và deadline. Mất quyền truy cập của maker không xóa snapshot hoặc làm mất dấu vết.

### 3.3. Partially approved

Một hoặc một số người đã phê duyệt nhưng chưa đạt quorum. Ví dụ yêu cầu hai người phê duyệt nhưng mới có một chữ ký. Lệnh chưa được thực hiện nếu chính sách yêu cầu đủ hai chữ ký. Nếu một approver bị thu hồi quyền sau khi đã ký, ngân hàng phải áp dụng quy tắc hiệu lực phê duyệt tại thời điểm ký và lý do thu hồi; không tự động coi chữ ký hợp lệ hoặc vô hiệu trong mọi trường hợp.

### 3.4. Approved/Ready

Lệnh đã đủ số phê duyệt nhưng có thể còn chờ kiểm tra cuối, thời điểm thực hiện hoặc điều kiện số dư/hạn mức. `Approved` không đồng nghĩa `Settled`. Nếu người tạo mất quyền sau khi lệnh đã đủ phê duyệt, hệ thống vẫn cần kiểm tra các điều kiện thực hiện còn lại và các lệnh tạm dừng do rủi ro.

### 3.5. Executing, Unknown và Settled

Khi lệnh đã chuyển sang hệ thống thanh toán, mất quyền đăng nhập của maker/approver không thể tự đảo giao dịch. Nếu kết quả chưa rõ, giữ `UNKNOWN`, tra cứu bằng mã giao dịch gốc và đối chiếu sổ tiền. Chỉ khi có xác nhận hợp lệ mới chuyển `Settled` hoặc `Failed`.

## 4. Ma trận quyền maker-checker và điều kiện thay thế người phê duyệt

Quyền phê duyệt phải được xác định theo tài khoản doanh nghiệp, nhóm tài khoản, loại giao dịch, đồng tiền, hạn mức và vai trò. Không chỉ dựa vào việc người dùng có đăng nhập được hay không.

| Quy tắc quyền | Cách xác định | Ví dụ |
|---|---|---|
| Maker | Có quyền tạo và gửi lệnh trong phạm vi tài khoản | Kế toán lập lệnh trả nhà cung cấp |
| Checker/Approver | Có quyền phê duyệt lệnh theo vai trò và hạn mức | Kế toán trưởng duyệt lệnh do kế toán viên tạo |
| Dual control | Cần hai người khác nhau phê duyệt | Hai approver độc lập cho lệnh trên 500 triệu |
| Quorum theo nhóm | Cần ít nhất một người từ mỗi nhóm quyền | Một approver nhóm Tài chính và một approver nhóm Điều hành |
| Self-approval prohibited | Maker không được phê duyệt lệnh của chính mình | Người lập không được tự duyệt dù có vai trò approver |
| Substitute approver | Người thay thế được ủy quyền hợp lệ | Phó giám đốc tài chính duyệt thay khi giám đốc vắng mặt |
| Limit-based approval | Cấp phê duyệt phụ thuộc số tiền/loại tiền | Lệnh trên 2 tỷ cần cấp quản lý cao hơn |
| Account-scope approval | Người dùng chỉ duyệt một số tài khoản/đơn vị | Approver chi nhánh A không duyệt tài khoản chi nhánh B |

### 4.1. Người thay thế phải có ủy quyền hiện hành

Nếu approver duy nhất mất thiết bị, tổ chức có thể chỉ định người thay thế theo hồ sơ ủy quyền và ma trận quyền. Ngân hàng phải kiểm tra người thay thế có hiệu lực tại thời điểm phê duyệt, đúng tài khoản, hạn mức, loại giao dịch và nhóm ký. Không cho người dùng bất kỳ có quyền quản trị tự nhận vai trò approver chỉ để giải phóng hàng đợi.

### 4.2. Không tự chuyển quyền từ người cũ sang người mới

Khi nhân viên nghỉ việc, quyền của họ phải bị thu hồi theo ngày hiệu lực. Người thay thế cần được cấp quyền độc lập. Các lệnh chờ có thể được chuyển sang nhóm phê duyệt hoặc người thay thế theo quy trình, nhưng phải lưu ai đã chuyển, lý do, người tiếp nhận và thời điểm. Không thay tên approver trong lịch sử như thể người mới đã phê duyệt từ đầu.

### 4.3. Người phê duyệt đã ký trước khi bị khóa

Chính sách cần quy định chữ ký/phê duyệt được đánh giá theo trạng thái quyền tại thời điểm phê duyệt hay phải còn hiệu lực đến lúc thực hiện. Với thay đổi nhân sự thông thường, phê duyệt đã hoàn tất có thể vẫn có giá trị nếu quy tắc cho phép. Với sự cố bảo mật hoặc nghi ngờ tài khoản bị chiếm đoạt, ngân hàng có thể phải treo lệnh và rà soát lại phê duyệt. Mọi quyết định phải có căn cứ và dấu vết.

### 4.4. Không hạ số lượng chữ ký để giải quyết sự cố

Nếu ma trận yêu cầu hai người phê duyệt, việc một người mất quyền truy cập không cho phép giảm xuống một chữ ký. Cần chờ người thay thế hợp lệ, yêu cầu khách hàng cập nhật ủy quyền, hủy lệnh và tạo lệnh mới nếu phù hợp, hoặc để lệnh hết hạn theo chính sách. Ngoại lệ chỉ được áp dụng nếu hợp đồng và cơ chế phê duyệt cho phép rõ ràng.

## 5. Nội dung lệnh phải được khóa theo phiên bản đã phê duyệt

Một phê duyệt chỉ có ý nghĩa đối với đúng nội dung mà người phê duyệt đã xem. Nếu thay đổi người thụ hưởng, tài khoản nhận, số tiền, đồng tiền, phí, ngày giá trị hoặc nội dung trọng yếu khác, phê duyệt cũ không được tự động dùng cho phiên bản mới.

| Trường lệnh | Có thể làm thay đổi rủi ro? | Quy tắc khi thay đổi |
|---|---|---|
| Tài khoản nguồn | Có | Kiểm tra lại quyền sử dụng, số dư và hạn mức; phê duyệt lại nếu trọng yếu |
| Người thụ hưởng/tài khoản nhận | Có, rủi ro chuyển nhầm/gian lận | Hủy hiệu lực phê duyệt cũ và yêu cầu phê duyệt lại |
| Số tiền | Có | Kiểm tra hạn mức và số chữ ký theo mức tiền mới; phê duyệt lại |
| Đồng tiền | Có | Kiểm tra FX, hạn mức ngoại tệ, tỷ giá và quyền giao dịch ngoại hối |
| Ngày giá trị/ngày thực hiện | Có | Kiểm tra hiệu lực lệnh, cutoff, số dư và ngày hết hạn phê duyệt |
| Nội dung thanh toán | Có thể | Phê duyệt lại nếu thay đổi làm đổi mục đích/tuân thủ hoặc điều kiện hợp đồng |
| Phí và cách chịu phí | Có | Cập nhật số tiền ghi Nợ dự kiến và xác nhận nếu vượt ngưỡng |
| Mã tham chiếu | Tùy quy tắc | Không dùng mã tham chiếu để tạo giao dịch mới; lưu lịch sử thay đổi |

Mỗi phiên bản cần có `instruction_id`, `version`, hash/nội dung đã ký, thời điểm tạo và các approval record liên quan. Khi sửa đổi, tạo phiên bản mới hoặc lệnh mới theo quy tắc; không ghi đè nội dung cũ mà vẫn giữ các chữ ký trước đó.

## 6. Xử lý lệnh chờ khi maker mất quyền truy cập

Khi maker không thể đăng nhập, ngân hàng cần xác định lệnh đang ở trạng thái nào và nguyên nhân mất quyền. Cách xử lý khác nhau giữa lệnh nháp, lệnh đã gửi chờ phê duyệt và lệnh đã chuyển sang thanh toán.

| Trạng thái lệnh tại thời điểm mất quyền | Hướng xử lý | Điều cần giữ |
|---|---|---|
| Draft | Cho phép maker khôi phục để tiếp tục hoặc hủy theo chính sách; có thể tự hết hạn | Bản nháp, người tạo, thời điểm và lịch sử chỉnh sửa |
| Pending approval | Tiếp tục chờ approver hợp lệ; có thể chuyển nhóm/người thay thế theo ủy quyền | Nội dung lệnh, deadline, danh sách approver, lịch sử chuyển giao |
| Partially approved | Giữ các approval record; kiểm tra quyền và quorum còn lại | Ai đã ký, ký phiên bản nào, thời điểm và trạng thái quyền |
| Approved/Ready | Tiếp tục kiểm tra điều kiện thực hiện; tạm dừng nếu có cảnh báo bảo mật hoặc yêu cầu hợp lệ | Kết quả phê duyệt và kiểm tra cuối |
| Executing | Tra cứu kết quả tại hệ thống thanh toán | Payment reference, clearing, tài khoản nguồn và trạng thái thực tế |
| Unknown | Đối soát giao dịch gốc, không gửi lại bằng mã mới | Mã lệnh gốc, dấu thời gian, kết quả kênh và người xử lý |
| Settled | Tra cứu chứng từ giao dịch và xử lý tra soát nếu có | Bút toán, số dư, người thụ hưởng và xác nhận settlement |

### 6.1. Người tạo mất quyền nhưng approver vẫn hoạt động

Nếu lệnh đã gửi và không có dấu hiệu gian lận, approver còn quyền có thể tiếp tục xem xét theo ma trận. Approver phải nhìn thấy đầy đủ nội dung lệnh, người tạo, nguồn tạo, lịch sử sửa đổi, cảnh báo và thời gian chờ. Không cần người tạo đăng nhập lại chỉ để lệnh được phê duyệt nếu chính sách không yêu cầu xác nhận bổ sung.

### 6.2. Người phê duyệt mất quyền nhưng maker vẫn hoạt động

Maker không được tự phê duyệt thay. Hệ thống chuyển lệnh về hàng chờ approver đủ quyền hoặc thông báo tổ chức cập nhật ủy quyền. Nếu không còn approver hợp lệ trước deadline, lệnh hết hạn hoặc bị hủy theo điều khoản đã công bố.

### 6.3. Maker và approver cùng mất quyền

Nếu tất cả người có quyền trong chuỗi đều bị khóa hoặc token bị thu hồi, lệnh tiếp tục ở trạng thái chờ/tạm dừng. Ngân hàng liên hệ đầu mối khách hàng đã đăng ký để xác minh và hướng dẫn cập nhật quyền. Không dùng nhân viên ngân hàng để ký thay khách hàng trừ khi có cơ chế pháp lý/ủy quyền riêng được phê duyệt.

### 6.4. Tài khoản doanh nghiệp bị đình chỉ toàn bộ

Nếu ngân hàng đình chỉ toàn bộ người dùng/tài khoản doanh nghiệp, phải xác định phạm vi: lệnh chưa gửi, lệnh pending, lệnh approved chưa thực hiện và lệnh đang executing. Lệnh đã settlement cần xử lý tra soát/thu hồi theo quy trình riêng; không thể coi việc đình chỉ kênh là lệnh đảo giao dịch đã hoàn tất.

## 7. Quy trình khôi phục quyền truy cập

Khôi phục quyền truy cập phải xác minh đúng chủ thể và quyền đại diện. Mức xác minh phụ thuộc nguyên nhân mất quyền, loại khách hàng, giá trị giao dịch và rủi ro. Khôi phục chỉ mở lại quyền cần thiết, không tự cấp quyền cao hơn trước.

### 7.1. Khách hàng cá nhân

Có thể cần xác minh danh tính, phương thức liên hệ đã đăng ký, thiết bị, thông tin bảo mật và các yếu tố xác thực độc lập theo chính sách. Nếu mất thiết bị hoặc nghi ngờ SIM bị chiếm đoạt, phải thu hồi token/thiết bị cũ trước khi đăng ký mới. Với giao dịch giá trị cao hoặc có dấu hiệu gian lận, ngân hàng có thể áp dụng thời gian chờ hoặc xác minh bổ sung theo điều khoản/chính sách.

### 7.2. Khách hàng doanh nghiệp

Quy trình thường cần:

- Xác minh tổ chức và người đại diện hợp pháp.
- Kiểm tra văn bản ủy quyền/quyết định nhân sự có hiệu lực.
- Xác minh người đề nghị khôi phục có quyền quản trị hoặc quyền yêu cầu thay đổi người dùng.
- Thu hồi thiết bị/token cũ và ghi nhận lý do.
- Cấp lại phương thức xác thực cho đúng user ID.
- Kiểm tra vai trò maker, approver, admin, hạn mức và phạm vi tài khoản.
- Xác nhận ma trận phê duyệt sau thay đổi vẫn đáp ứng dual control/quorum.
- Thông báo cho đầu mối doanh nghiệp theo kênh đã đăng ký.

### 7.3. Không dùng khôi phục tài khoản để sửa lệnh

Nhân viên hỗ trợ có thể hỗ trợ khôi phục đăng nhập, nhưng không được tự thay người thụ hưởng, số tiền, tài khoản nguồn hoặc người phê duyệt trong lệnh đang chờ. Thay đổi lệnh phải do chủ thể có quyền thực hiện theo quy trình và được ghi nhận phiên bản.

### 7.4. Xác minh lại trước khi phê duyệt lệnh nhạy cảm

Sau khi cấp lại token hoặc thiết bị, có thể yêu cầu xác thực mạnh hơn cho các lệnh đang chờ có giá trị cao, người thụ hưởng mới hoặc thay đổi bất thường. Việc tăng xác thực phải áp dụng theo chính sách đã công bố; không được bỏ qua bước phê duyệt độc lập.

## 8. Hủy, thu hồi và hết hạn lệnh đang chờ

Lệnh pending có thể được hủy nếu chưa đạt trạng thái không thể hủy và người yêu cầu có quyền hợp lệ. Việc mất quyền truy cập của maker không tự tạo ra yêu cầu hủy. Ngân hàng cần xác định ai được yêu cầu hủy, lệnh còn ở giai đoạn nào và tác động đến khoản giữ số dư/hạn mức.

### 8.1. Ai có quyền hủy?

Tùy hợp đồng và kênh, quyền hủy có thể thuộc maker trước khi đủ phê duyệt, người có quyền quản trị giao dịch, approver theo quy định, người đại diện doanh nghiệp hoặc ngân hàng khi có căn cứ bảo mật/pháp lý. Không cho một người dùng không còn quyền hủy lệnh chỉ vì họ từng tạo lệnh đó.

### 8.2. Lệnh đã được phê duyệt nhưng chưa thực hiện

Nếu lệnh đã `Approved/Ready` nhưng chưa chuyển sang thanh toán, việc hủy phải theo điều kiện sản phẩm và kênh. Có thể cần người có thẩm quyền hủy hoặc xác nhận bổ sung. Nếu đã gửi sang hệ thống thanh toán, không thể coi thao tác hủy trên giao diện là hủy thành công; cần tra cứu trạng thái thực tế.

### 8.3. Hết hạn phê duyệt

Lệnh có thể có thời hạn chờ phê duyệt. Khi hết hạn, hệ thống chuyển `Expired` theo quy tắc, ghi lý do và giải phóng khoản giữ số dư/hạn mức nếu chưa có nghĩa vụ khác. Nếu lệnh đã được phê duyệt và đang chờ ngày thực hiện, cần dùng hạn hiệu lực riêng cho trạng thái đó; không dùng deadline chờ phê duyệt để hủy lệnh đã chuyển sang thanh toán.

### 8.4. Tạm dừng do nghi ngờ gian lận

Khi có cảnh báo compromise, ngân hàng có thể đặt lệnh ở trạng thái `Suspended/On hold` theo quyền kiểm soát. Trạng thái này phải khác `Cancelled` và `Rejected`. Cần lưu căn cứ, người ra quyết định, phạm vi lệnh bị ảnh hưởng, thời điểm bắt đầu, deadline rà soát và cách gỡ hold.

### 8.5. Không hủy giao dịch đã settlement bằng cách xóa lệnh

Nếu tiền đã chuyển và settlement thành công, việc mất quyền truy cập hoặc yêu cầu hủy sau đó được xử lý theo quy trình tra soát, recall hoặc hoàn trả phù hợp. Không xóa payment record hoặc ghi ngược số dư như thể giao dịch chưa từng xảy ra.

## 9. Số dư khả dụng, khoản giữ và hạn mức trong thời gian chờ

Một số kênh giữ chỗ tiền ngay khi lệnh được gửi; kênh khác chỉ kiểm tra số dư khi thực hiện. Chính sách phải nêu rõ thời điểm giữ chỗ, thời gian giữ, cách tính các lệnh đồng thời và điều kiện giải phóng.

### 9.1. Có giữ chỗ số dư khi gửi lệnh

Nếu ngân hàng giữ chỗ 80.000.000 đồng khi lệnh chuyển được gửi chờ phê duyệt, số dư khả dụng giảm tương ứng nhưng số dư sổ cái chưa chắc đã giảm. Khi lệnh bị từ chối, hủy hoặc hết hạn, khoản giữ được giải phóng. Khi lệnh thực hiện thành công, khoản giữ chuyển thành ghi Nợ/settlement theo quy trình, không vừa giữ chỗ vừa ghi Nợ hai lần.

### 9.2. Không giữ chỗ đến khi thực hiện

Nếu ngân hàng không giữ chỗ ở giai đoạn chờ phê duyệt, số dư khả dụng có thể được dùng cho giao dịch khác. Khi lệnh được phê duyệt, phải kiểm tra lại số dư/hạn mức trước khi thực hiện. Không dựa vào số dư tại thời điểm maker tạo lệnh để bảo đảm đủ tiền sau vài giờ/ngày.

### 9.3. Nhiều lệnh pending trên cùng tài khoản

Nếu nhiều lệnh cùng giữ chỗ, số dư khả dụng phải trừ tổng khoản giữ hợp lệ. Nếu không giữ chỗ, các lệnh phải được kiểm tra tuần tự/lũy kế khi đến bước thực hiện. Không để hai lệnh độc lập cùng đọc số dư cũ rồi cùng được chấp nhận vượt số dư.

Ví dụ tài khoản có số dư khả dụng 100.000.000 đồng. Hai lệnh độc lập mỗi lệnh 70.000.000 đồng đang chờ phê duyệt. Nếu chính sách giữ chỗ khi gửi, lệnh đầu có thể giữ 70 triệu; lệnh thứ hai chỉ được giữ tối đa 30 triệu hoặc bị từ chối/chờ tùy chính sách. Nếu không giữ chỗ, cả hai có thể ở pending nhưng khi thực hiện phải kiểm tra lũy kế; không được thanh toán 140 triệu từ nguồn chỉ có 100 triệu nếu không có hạn mức thấu chi hợp lệ.

### 9.4. Hạn mức giao dịch và hạn mức ngày

Lệnh pending có thể chiếm hạn mức giao dịch/ngày nếu chính sách tính theo lệnh đã được chấp nhận hoặc giữ chỗ. Khi lệnh bị hủy/hết hạn, phần hạn mức được giải phóng theo quy tắc. Nếu lệnh đã thực hiện, hạn mức sử dụng phải phản ánh giao dịch đã ghi nhận. Không tính một lệnh vừa ở pending vừa ở settled vào hạn mức hai lần.

### 9.5. Tài khoản bị phong tỏa hoặc hạn chế

Nếu tài khoản nguồn bị phong tỏa sau khi lệnh gửi nhưng trước khi thực hiện, ngân hàng kiểm tra loại phong tỏa, thời điểm hiệu lực, quyền trích nợ và quy tắc ưu tiên. Không tự động thực hiện lệnh chỉ vì đã được phê duyệt trước khi phong tỏa; cũng không tự hủy nếu cần xác minh nghĩa vụ đã phát sinh. Giao dịch phải đi qua quyết định kiểm soát đúng thẩm quyền.

## 10. Phân biệt retry cùng lệnh với hai lệnh độc lập

Người dùng mất quyền truy cập có thể không biết lệnh cũ đã được gửi hay chưa. Sau khi khôi phục, họ có thể bấm gửi lại hoặc tạo lệnh mới. Ngân hàng phải nhận diện đúng ý định và trạng thái tài chính để tránh ghi Nợ hai lần hoặc gộp nhầm hai lệnh hợp lệ.

| Tình huống | Dấu hiệu | Xử lý đúng |
|---|---|---|
| Retry cùng lệnh do không nhận được xác nhận | Cùng instruction/payment ID hoặc idempotency key, cùng payload | Tra cứu lệnh gốc và trả trạng thái; không tạo lệnh/ghi Nợ lần hai |
| Người dùng đăng nhập lại và mở lại lệnh pending | Cùng instruction ID, cùng version | Hiển thị trạng thái cũ; cho phép hành động tiếp theo nếu vai trò hiện tại cho phép |
| Người dùng tạo lệnh mới vì nghĩ lệnh cũ thất bại | ID mới nhưng nội dung giống lệnh cũ | Kiểm tra giao dịch gốc, cảnh báo trùng và yêu cầu xác nhận theo chính sách; không tự gộp hai lệnh |
| Hai lệnh độc lập hợp lệ | Hai ID, hai chỉ thị riêng, mỗi lệnh có phê duyệt hợp lệ | Xử lý riêng; có thể cùng trừ tiền nếu tổng số dư/hạn mức cho phép |
| Cùng ID nhưng nội dung thay đổi | ID/idempotency key cũ, payload khác | Từ chối xung đột; yêu cầu sửa theo phiên bản mới hoặc tạo lệnh mới có kiểm soát |
| Một lệnh bị hủy, sau đó tạo lệnh thay thế | ID cũ trạng thái cuối Cancelled; ID mới liên kết `replaces` | Xử lý lệnh mới độc lập sau khi kiểm tra lệnh cũ chưa thực hiện và khoản giữ đã giải phóng |

### 10.1. Ví dụ retry cùng lệnh

Maker tạo lệnh `TRF-9001` chuyển 40.000.000 đồng đến nhà cung cấp. Lệnh đã vào trạng thái `Pending approval`, nhưng điện thoại maker bị mất và tài khoản bị khóa. Sau khi được khôi phục, maker không nhìn thấy thông báo cũ nên gửi lại cùng `TRF-9001`.

Ngân hàng phải tra cứu `TRF-9001`, hiển thị trạng thái đang chờ phê duyệt và không tạo thêm lệnh. Nếu approver đủ quyền phê duyệt, lệnh tiếp tục theo quy trình. Tài khoản nguồn không bị ghi Nợ thêm do retry.

### 10.2. Ví dụ hai lệnh độc lập cùng trừ tiền

Doanh nghiệp có hai hóa đơn khác nhau, tạo `TRF-9001` chuyển 40.000.000 đồng cho nhà cung cấp A và `TRF-9002` chuyển 35.000.000 đồng cho nhà cung cấp B. Hai lệnh có ID riêng, người thụ hưởng riêng và được phê duyệt đúng ma trận. Nếu tài khoản có đủ số dư khả dụng và hạn mức, cả hai có thể được thực hiện, tổng ghi Nợ là 75.000.000 đồng. Không gộp thành retry chỉ vì cùng maker và cùng tài khoản nguồn.

### 10.3. Hai lệnh giống nội dung nhưng vẫn có thể độc lập

Hai lệnh có cùng số tiền, cùng người thụ hưởng và cùng tài khoản nguồn không nhất thiết là retry. Có thể doanh nghiệp thanh toán hai hóa đơn hoặc hai kỳ nghĩa vụ riêng. Cần căn cứ instruction ID, chỉ thị khách hàng, mã hóa đơn/tham chiếu, thời điểm tạo và phê duyệt. Nếu nghi ngờ trùng, cảnh báo để người có thẩm quyền xác nhận; không tự gộp hoặc tự hủy lệnh.

### 10.4. Lệnh thay thế sau khi hủy

Nếu lệnh cũ đã được hủy hợp lệ trước khi chuyển sang thanh toán, khách hàng có thể tạo lệnh mới với ID mới. Hệ thống cần liên kết `replaces_instruction_id`, xác nhận lệnh cũ ở trạng thái cuối, khoản giữ được giải phóng và chưa có settlement. Không cho phép lệnh mới dùng ID cũ để tránh nhập nhằng lịch sử.

## 11. Lệnh `UNKNOWN` khi người dùng không còn truy cập

Khi lệnh đã gửi sang hệ thống thanh toán nhưng chưa có phản hồi cuối, người dùng có thể mất quyền đăng nhập trong lúc ngân hàng đang đối soát. Việc người dùng không truy cập được không làm rõ kết quả giao dịch. Ngân hàng phải xử lý `UNKNOWN` theo mã giao dịch gốc.

### 11.1. Các câu hỏi phải xác minh

- Lệnh đã được ngân hàng tiếp nhận và cấp instruction ID chưa?
- Đã đủ phê duyệt theo ma trận chưa?
- Đã chuyển sang hệ thống thanh toán chưa?
- Tài khoản nguồn đã bị ghi Nợ hoặc giữ chỗ chưa?
- Clearing/đối tác đã xác nhận nhận lệnh hay settlement chưa?
- Người thụ hưởng đã được ghi Có chưa, nếu có thể xác minh?
- Có reversal, return hoặc refund tham chiếu giao dịch gốc không?
- Lệnh còn có thể hủy hay recall không?

### 11.2. Quy tắc xử lý

1. Giữ nguyên instruction ID/payment reference gốc.
2. Không yêu cầu khách hàng tạo lệnh mới khi kết quả lệnh gốc chưa rõ.
3. Tra cứu approval log, transaction journal, tài khoản nguồn, clearing và kênh đối tác.
4. Nếu tiền đã ghi Nợ và settlement thành công, cập nhật trạng thái `Settled` và cung cấp thông tin tra cứu qua kênh hỗ trợ đã xác minh.
5. Nếu lệnh chưa được gửi sang thanh toán, xác định có thể tiếp tục, hủy hoặc hết hạn theo trạng thái và quyền hiện hành.
6. Nếu lệnh bị từ chối cuối cùng, cập nhật `Failed/Rejected`, giải phóng khoản giữ và thông báo.
7. Nếu chưa rõ, giữ `UNKNOWN`, ghi tuổi ngoại lệ, người phụ trách và thời điểm cập nhật tiếp theo.

### 11.3. Không tiết lộ thông tin lệnh cho người chưa xác minh

Nếu người dùng gọi tổng đài từ số mới hoặc nhờ người khác tra cứu, ngân hàng phải xác minh danh tính và quyền đại diện trước khi cung cấp số tiền, người thụ hưởng hoặc trạng thái. Có thể thông báo đã tiếp nhận yêu cầu hỗ trợ mà không tiết lộ dữ liệu giao dịch nhạy cảm cho người chưa đủ quyền.

## 12. Tác động đến quyền phê duyệt sau khi khôi phục

Khôi phục truy cập có thể làm thay đổi người dùng hoặc thiết bị được phép thực hiện bước tiếp theo. Hệ thống phải đánh giá quyền tại thời điểm hành động và lưu lịch sử quyền tại thời điểm các hành động trước đó.

### 12.1. Người dùng được khôi phục cùng vai trò cũ

Nếu quyền chưa bị thu hồi và chỉ phiên đăng nhập/token bị khóa, sau xác minh người dùng có thể tiếp tục các hành động được phép. Tuy nhiên, nếu lệnh đã hết hạn hoặc đã bị hủy, không được mở lại trạng thái cũ bằng cách đăng nhập lại.

### 12.2. Người dùng được cấp vai trò mới

Nếu vai trò sau khôi phục khác vai trò cũ, quyền mới chỉ áp dụng từ thời điểm hiệu lực. Không dùng quyền mới để hợp thức hóa hành động cũ đã thực hiện khi người dùng chưa có quyền. Lệnh pending cần được đánh giá theo ma trận quyền hiện hành và quy tắc chuyển tiếp.

### 12.3. Người dùng bị thu hồi vĩnh viễn

Nếu người dùng đã bị disable/revoke, không cho đăng nhập lại bằng cách reset mật khẩu. Tổ chức cần đăng ký người dùng mới hoặc người thay thế theo hồ sơ hợp lệ. Lịch sử lệnh của người dùng cũ vẫn phải được giữ và có thể được xử lý bởi approver khác nếu được phép.

### 12.4. Token mới và chữ ký lệnh cũ

Chữ ký/phê duyệt điện tử gắn với danh tính, phương thức xác thực, nội dung lệnh và thời điểm ký. Cấp token mới không làm thay đổi chữ ký đã ghi nhận và cũng không tự tạo chữ ký cho phiên bản lệnh mới. Nếu cần phê duyệt lại, người có quyền phải xem đúng nội dung phiên bản mới và thực hiện xác thực theo quy trình.

## 13. Thông báo và trải nghiệm khách hàng

Thông báo phải giúp khách hàng hiểu rằng quyền truy cập và lệnh giao dịch là hai trạng thái khác nhau. Nội dung không được tiết lộ chi tiết bảo mật có thể hỗ trợ kẻ gian, nhưng cần đủ thông tin để khách hàng biết cách xử lý.

| Sự kiện | Thông báo phù hợp | Điều cần tránh |
|---|---|---|
| Phiên đăng nhập hết hạn | Yêu cầu đăng nhập/xác thực lại; lệnh đã gửi vẫn có trạng thái riêng | Không nói lệnh thất bại nếu chưa tra cứu |
| Token bị thu hồi | Thông báo phương thức xác thực không còn hiệu lực và cách đăng ký lại qua kênh chính thức | Không gửi OTP hoặc thông tin bí mật qua kênh không xác minh |
| Maker bị khóa, lệnh pending | Thông báo lệnh đang chờ phê duyệt và mã tra cứu phù hợp | Không cho rằng khóa maker tự hủy lệnh |
| Approver bị khóa | Thông báo tổ chức cần người có quyền hợp lệ khác hoặc cập nhật ủy quyền | Không gợi ý dùng chung tài khoản/mật khẩu |
| Lệnh hết hạn | Nêu lệnh đã hết hạn, số tham chiếu và cách tạo lệnh mới nếu cần | Không tạo lệnh thay thế tự động |
| Lệnh UNKNOWN | Thông báo đang xác minh kết quả, hướng dẫn không gửi lại lệnh mới | Không khẳng định thành công/thất bại khi chưa có bằng chứng |
| Lệnh settled | Cung cấp biên nhận và thông tin tham chiếu theo quyền truy cập | Không hiển thị dữ liệu cho người không có quyền |

### 13.1. Màn hình danh sách lệnh chờ

Người dùng có quyền nên nhìn thấy trạng thái lệnh, số tiền, ngày gửi, người tạo, số phê duyệt còn thiếu, deadline và hành động được phép. Nếu maker bị khóa, approver vẫn cần xem đủ thông tin để quyết định. Nếu người dùng mới được cấp quyền, chỉ hiển thị lệnh thuộc phạm vi được ủy quyền.

### 13.2. Thông báo cho người thay thế

Khi lệnh được chuyển sang approver thay thế, thông báo cần nêu mã lệnh, thời hạn, lý do chuyển giao ở mức phù hợp và nội dung cần xem xét. Không gửi dữ liệu vượt phạm vi quyền hoặc thông tin nhạy cảm của người dùng bị khóa.

### 13.3. Thông báo cho maker sau khôi phục

Sau khi maker đăng nhập lại, hiển thị danh sách lệnh do họ tạo cùng trạng thái hiện tại. Nếu lệnh đã được người khác phê duyệt, bị từ chối, hủy, hết hạn hoặc settlement, trạng thái phải phản ánh dữ liệu mới nhất. Không hiển thị lệnh cũ như đang chờ nếu đã có kết quả cuối.

## 14. Bút toán và biến động số dư theo từng trạng thái

Mất quyền truy cập tự nó không tạo bút toán. Bút toán phụ thuộc việc lệnh có giữ chỗ, ghi Nợ, chuyển tiền, bị từ chối, bị hủy hoặc được hoàn trả hay không.

### 14.1. Lệnh pending có giữ chỗ số dư

Giả sử tài khoản có số dư sổ cái 150.000.000 đồng và ngân hàng giữ chỗ 40.000.000 đồng khi maker gửi lệnh. Khi đó:

| Chỉ tiêu | Trước lệnh | Sau khi giữ chỗ |
|---|---:|---:|
| Số dư sổ cái | 150.000.000 | 150.000.000 |
| Khoản giữ cho lệnh | 0 | 40.000.000 |
| Số dư khả dụng | 150.000.000 | 110.000.000 |
| Số tiền đã ghi Nợ | 0 | 0 |

Giữ chỗ không đồng nghĩa đã thanh toán. Nếu maker mất quyền và lệnh bị hủy trước thực hiện, giải phóng 40.000.000 đồng. Nếu lệnh được thực hiện, khoản giữ chuyển thành ghi Nợ theo quy trình; không ghi Nợ hai lần.

### 14.2. Lệnh pending không giữ chỗ

Nếu không giữ chỗ, số dư sổ cái và khả dụng chưa thay đổi khi lệnh chờ phê duyệt. Khi đủ phê duyệt, ngân hàng kiểm tra lại số dư/hạn mức tại thời điểm thực hiện. Nếu không đủ tiền, lệnh có thể bị từ chối hoặc chuyển trạng thái chờ bổ sung theo chính sách; không tự ghi Nợ vượt số dư.

### 14.3. Lệnh chuyển tiền được thực hiện

Ví dụ lệnh 40.000.000 đồng đã được phê duyệt và thanh toán thành công:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 40.000.000 |  |
| Clearing/Nostro/tiền thanh toán |  | 40.000.000 |
| **Tổng** | **40.000.000** | **40.000.000** |

Tài khoản nguồn giảm 40.000.000 đồng; người thụ hưởng được ghi Có theo kết quả thanh toán. Bút toán thực tế phụ thuộc chuyển nội bộ hay liên ngân hàng và sơ đồ tài khoản của ngân hàng.

### 14.4. Lệnh bị hủy khi đang giữ chỗ

Nếu lệnh chưa được thực hiện và được hủy hợp lệ, ngân hàng giải phóng khoản giữ. Không tạo bút toán thanh toán. Nhật ký vẫn giữ lệnh, lý do hủy, người yêu cầu, người phê duyệt hủy và thời điểm giải phóng.

### 14.5. Lệnh UNKNOWN sau khi đã ghi Nợ

Nếu tài khoản nguồn đã bị ghi Nợ nhưng hệ thống chưa nhận được xác nhận cuối, không ghi Nợ lần hai và không hoàn tiền tự động. Đối soát clearing/Nostro/đối tác; nếu thành công, cập nhật settled; nếu thất bại và tiền được hoàn, ghi bút toán hoàn/đảo tham chiếu giao dịch gốc.

### 14.6. Phí giao dịch

Nếu phí được thu khi thực hiện, phải xác định phí đã được tính vào số tiền giữ chỗ hay ghi Nợ riêng. Nếu lệnh pending bị hủy trước khi phát sinh phí, không tự thu phí thực hiện trừ khi biểu phí/hợp đồng quy định phí hủy hoặc phí xử lý. Tránh thu trùng phí khi retry cùng lệnh.

## 15. Ngoại lệ và cách xử lý

| Ngoại lệ | Rủi ro | Hướng xử lý nghiệp vụ |
|---|---|---|
| Maker bị khóa nhưng lệnh vẫn pending | Lệnh bị bỏ quên hoặc bị xóa nhầm | Giữ lệnh và deadline; approver hợp lệ tiếp tục hoặc hủy theo quyền |
| Approver duy nhất mất thiết bị | Lệnh không thể đủ chữ ký | Thu hồi token cũ, xác minh và cấp người thay thế hợp lệ; không hạ quorum |
| Nhân viên nghỉ việc sau khi đã phê duyệt | Không rõ hiệu lực chữ ký trước đó | Kiểm tra thời điểm thu hồi, loại lý do và chính sách hiệu lực; lưu lịch sử |
| Token bị thu hồi do nghi ngờ compromise | Kẻ gian có thể đã tạo/phê duyệt lệnh | Tạm dừng lệnh liên quan theo thẩm quyền, rà soát audit trail và liên hệ khách hàng xác minh |
| Maker đăng nhập lại và gửi lệnh mới giống lệnh cũ | Ghi Nợ trùng | Tra cứu lệnh gốc, cảnh báo duplicate và yêu cầu xác nhận; không tự gộp hai lệnh |
| Retry cùng instruction ID nhưng payload đổi | Ghi đè số tiền/người thụ hưởng đã được phê duyệt | Từ chối xung đột; tạo version/lệnh mới và phê duyệt lại |
| Lệnh được phê duyệt trước khi tài khoản bị phong tỏa | Thanh toán trái trạng thái tài khoản hiện tại | Kiểm tra thời điểm hiệu lực phong tỏa và quyền thực hiện; tạm dừng nếu có căn cứ |
| Lệnh pending giữ chỗ nhưng đã hết hạn | Tiền bị giữ lâu không cần thiết | Chuyển Expired và giải phóng khoản giữ theo quy tắc |
| Lệnh pending không giữ chỗ, số dư đã bị dùng cho giao dịch khác | Không đủ tiền tại lúc thực hiện | Kiểm tra lại số dư; từ chối/chờ bổ sung theo chính sách |
| Lệnh đã gửi clearing nhưng màn hình vẫn pending | Gửi lại gây thanh toán trùng | Tra cứu payment reference và trạng thái clearing; không tạo lệnh mới |
| Lệnh UNKNOWN khi maker bị khóa | Không có người dùng tra cứu trạng thái | Bộ phận vận hành tra cứu theo mã gốc; xác minh người liên hệ trước khi cung cấp kết quả |
| Approver mới được cấp quyền sau khi lệnh đã tạo | Dùng quyền mới để phê duyệt không đúng phạm vi | Kiểm tra hiệu lực quyền và quy tắc chuyển tiếp; ghi nhận approver mới thực tế |
| Hai người phê duyệt cùng lúc ở nhiều kênh | Có thể vượt quorum hoặc tạo trạng thái không nhất quán | Chỉ ghi nhận mỗi approval ID một lần; kiểm tra version/quorum nguyên tử |
| Lệnh bị sửa sau một phê duyệt | Chữ ký cũ áp dụng cho nội dung mới | Tạo version mới và yêu cầu phê duyệt lại theo ma trận |
| Người dùng yêu cầu tổng đài hủy nhưng chưa xác minh | Hủy trái phép lệnh doanh nghiệp | Xác minh danh tính/ủy quyền và trạng thái lệnh trước khi nhận yêu cầu |
| Lệnh đã settled nhưng khách hàng yêu cầu hủy | Xóa hoặc đảo sai giao dịch đã hoàn tất | Chuyển tra soát/recall/return; giữ payment và bút toán gốc |
| Kênh xác thực dự phòng không đáp ứng dual control | Bỏ qua kiểm soát người thứ hai | Không dùng phương thức dự phòng trái chính sách; yêu cầu phương thức hợp lệ khác |
| Hạn mức thay đổi khi lệnh đang pending | Lệnh có thể vượt hạn mức mới | Xác định thời điểm kiểm tra hạn mức và điều khoản giữ chỗ; kiểm tra lại trước thực hiện nếu quy định |
| Lệnh trùng do nhiều tab/thiết bị | Một ý định tạo nhiều instruction | Dùng idempotency key và cảnh báo lệnh tương tự; phân biệt với hai chỉ thị độc lập |
| Phê duyệt đã đủ nhưng chưa thực hiện quá lâu | Hết hiệu lực giá, tỷ giá hoặc quyền | Áp dụng execution expiry; kiểm tra lại điều kiện và yêu cầu phê duyệt lại nếu cần |

## 16. Đối soát lệnh chờ và lịch sử quyền truy cập

Đối soát phải chứng minh được ai tạo lệnh, ai phê duyệt, nội dung phiên bản nào đã được ký, vì sao người dùng mất quyền, lệnh còn ở trạng thái nào và tiền đã biến động ra sao.

| Nguồn dữ liệu | Nội dung cần đối chiếu |
|---|---|
| User/access register | User ID, trạng thái, vai trò, ngày hiệu lực và lý do khóa/thu hồi |
| Device/token register | Thiết bị, token, ngày đăng ký, thu hồi, lý do và phương thức thay thế |
| Mandate/authorization | Người đại diện, văn bản ủy quyền, phạm vi, hạn mức và thời hạn |
| Approval matrix | Maker-checker, quorum, nhóm quyền, hạn mức và quy tắc self-approval |
| Instruction register | Instruction ID, version, amount, currency, source, beneficiary, value date và trạng thái |
| Approval log | Approval ID, approver, role tại thời điểm ký, version, timestamp và xác thực |
| Access/security log | Login, lock, unlock, session expiry, device revoke, cảnh báo và hành động bảo mật |
| Reservation ledger | Khoản giữ, thời điểm tạo, giải phóng/chuyển thành debit và số dư khả dụng |
| Payment/clearing | Payment reference, gửi lệnh, ACK/NAK, settlement, return và UNKNOWN |
| General ledger | Bút toán Nợ/Có, phí, hoàn tiền, tài khoản chờ và tham chiếu lệnh |
| Customer communication | Thông báo, người nhận, kênh, xác minh và nội dung đã cung cấp |

### 16.1. Đối chiếu quyền tại thời điểm phê duyệt

Với mỗi approval record, xác minh vai trò, hạn mức, phạm vi tài khoản và ủy quyền có hiệu lực tại timestamp ký. Nếu quyền bị thu hồi sau đó, lưu mốc thu hồi và lý do để xác định có cần đình chỉ lệnh hay không. Không chỉ nhìn trạng thái quyền hiện tại rồi kết luận chữ ký trước đây hợp lệ hoặc không hợp lệ.

### 16.2. Đối chiếu phiên bản lệnh

Mỗi approval phải tham chiếu đúng instruction ID và version. Nếu version thay đổi, kiểm tra phê duyệt cũ đã bị vô hiệu hóa theo chính sách chưa và version mới đã đủ quorum chưa. Không chấp nhận bản ghi phê duyệt chỉ tham chiếu instruction ID mà không thể xác định nội dung đã được duyệt.

### 16.3. Đối chiếu số dư và khoản giữ

Đối chiếu số dư sổ cái, số dư khả dụng, tổng khoản giữ, các lệnh đã ghi Nợ và các lệnh `UNKNOWN`. Mỗi khoản giữ phải gắn một instruction/payment reference và có trạng thái tạo, chuyển đổi, giải phóng hoặc hết hạn. Không để khoản giữ bị giải phóng hai lần hoặc tiếp tục tồn tại sau khi lệnh đã bị hủy/settled.

### 16.4. Đối chiếu cuối ngày

Cuối ngày, lập danh sách lệnh `Draft`, `Pending approval`, `Partially approved`, `Approved/Ready`, `Suspended`, `Executing`, `Unknown`, `Rejected`, `Cancelled`, `Expired` và `Settled`. Với lệnh có người dùng mất quyền, bổ sung lý do khóa/thu hồi, người thay thế, deadline, số phê duyệt còn thiếu và trạng thái khoản giữ. Các lệnh `UNKNOWN` cần có người phụ trách và tuổi ngoại lệ; không đóng đối soát chỉ vì người tạo không còn đăng nhập.

## 17. Tải cao, độ trễ và tính đúng số dư

Trong thời điểm cao điểm, nhiều người dùng có thể mất phiên đăng nhập, đổi thiết bị hoặc gửi lại yêu cầu cùng lúc. Một doanh nghiệp có thể có nhiều approver thay thế; nhiều lệnh pending có thể cùng sử dụng một tài khoản nguồn và hạn mức. Hệ thống phải xử lý nhanh nhưng không được làm sai trạng thái phê duyệt, giữ chỗ hoặc thanh toán.

### 17.1. Độ trễ theo mốc nghiệp vụ

Theo dõi riêng:

- Thời gian khóa/thu hồi người dùng hoặc token sau khi có yêu cầu hợp lệ.
- Thời gian xác minh danh tính và khôi phục quyền truy cập.
- Thời gian cập nhật ma trận quyền/ủy quyền và đồng bộ đến kênh giao dịch.
- Thời gian hiển thị trạng thái lệnh pending cho approver còn quyền.
- Thời gian chuyển giao lệnh sang approver thay thế.
- Thời gian kiểm tra lại số dư/hạn mức khi đủ phê duyệt.
- Thời gian hủy/expire và giải phóng khoản giữ.
- Thời gian tra cứu payment `UNKNOWN` và đối soát clearing.
- Thời gian cập nhật biên nhận, sổ khoản và thông báo khách hàng.

Chỉ tiêu p95/p99 phải được xác định theo SLA của ngân hàng, mức độ rủi ro và loại giao dịch. Khóa token bị nghi lộ cần ưu tiên theo mục tiêu bảo mật; hiển thị trạng thái lệnh và xử lý hàng đợi phải đáp ứng deadline phê duyệt; đối soát UNKNOWN cần có thời gian cập nhật và escalations. Không đặt một con số độ trễ chung cho mọi hành động nếu chưa có yêu cầu sản phẩm.

### 17.2. Tính đúng khi nhiều approver thao tác đồng thời

- Mỗi approval ID chỉ được ghi nhận một lần.
- Mỗi approval tham chiếu đúng instruction ID và version.
- Quorum phải được kiểm tra trên tập approver hợp lệ, không đếm cùng một người hai lần qua hai thiết bị.
- Maker không được trở thành checker cho chính lệnh của mình nếu self-approval bị cấm.
- Approver bị thu hồi quyền không được tạo phê duyệt mới sau thời điểm thu hồi có hiệu lực.
- Hai người phê duyệt đồng thời phải cập nhật trạng thái quorum nhất quán; không vượt hoặc thiếu số chữ ký.
- Chuyển giao sang approver thay thế không xóa approval history đã có.
- Sửa lệnh tạo version mới và không tái sử dụng phê duyệt của version cũ khi nội dung trọng yếu thay đổi.

### 17.3. Tính đúng số dư và hạn mức khi nhiều lệnh đồng thời

- Nếu có giữ chỗ, số dư khả dụng trừ tổng khoản giữ hợp lệ.
- Nếu không giữ chỗ, kiểm tra lại số dư/hạn mức tại thời điểm thực hiện.
- Hai lệnh độc lập không được cùng sử dụng một số dư khả dụng cũ để vượt số dư.
- Retry cùng instruction/payment ID không tạo khoản giữ, debit hoặc sử dụng hạn mức lần hai.
- Hai instruction ID độc lập được kiểm tra và ghi nhận riêng; nếu đủ số dư/hạn mức, cả hai có thể cùng thực hiện.
- Khi lệnh bị hủy/expire, giải phóng đúng khoản giữ một lần.
- Khi chuyển từ reservation sang debit, không tính cả hai vào giảm số dư khả dụng.
- Lệnh `UNKNOWN` giữ trạng thái đối soát; không giải phóng khoản giữ hoặc ghi nhận thất bại trước khi có kết quả cuối.
- Hạn mức ngày và hạn mức giao dịch được cập nhật đúng một lần theo trạng thái sử dụng thực tế.

### 17.4. Đối soát trong tải cao

Nếu một lệnh được gửi đồng thời qua web và mobile, kiểm tra idempotency key/instruction ID và payload. Nếu hai lệnh độc lập được tạo từ hai thiết bị, giữ hai ID và xử lý riêng. Nếu phản hồi thanh toán bị chậm, tra cứu cùng payment reference. Không gộp lệnh theo số tiền hoặc người thụ hưởng giống nhau; cũng không tách một retry thành hai khoản thanh toán.

## 18. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Maker tạo lệnh và gửi phê duyệt, sau đó tài khoản maker bị khóa | Lệnh vẫn tồn tại ở trạng thái pending với cùng instruction ID và nội dung đã gửi |
| AC-02 | Phiên đăng nhập hết hạn nhưng vai trò approver còn hiệu lực | Approver xác thực lại và tiếp tục xử lý theo quyền hiện hành |
| AC-03 | Token approver bị thu hồi | Token không thể tạo phê duyệt mới; lệnh chờ được chuyển sang người đủ quyền hoặc giữ chờ |
| AC-04 | Lệnh cần hai approver, mới có một người ký | Trạng thái partially approved; chưa chuyển executing |
| AC-05 | Approver thứ hai mất quyền trước khi ký | Không cho ký bằng quyền đã thu hồi; giữ quorum và chuyển người thay thế hợp lệ nếu có |
| AC-06 | Approver bị thu hồi quyền sau khi đã ký | Đánh giá phê duyệt theo thời điểm ký và lý do thu hồi; nếu nghi compromise, áp dụng hold/rà soát theo chính sách |
| AC-07 | Maker và approver là cùng một người, self-approval bị cấm | Từ chối phê duyệt của maker; không đạt quorum |
| AC-08 | Người thay thế được chỉ định bằng ủy quyền còn hiệu lực | Cho phép phê duyệt trong đúng tài khoản, loại giao dịch và hạn mức được cấp |
| AC-09 | Nhân viên nghỉ việc, quyền bị thu hồi | Không cho đăng nhập/phê duyệt mới; giữ lịch sử lệnh và approval cũ |
| AC-10 | Admin doanh nghiệp thêm người dùng mới | Người dùng mới chỉ có quyền sau khi được cấp vai trò/phạm vi/hạn mức hợp lệ |
| AC-11 | Một approver mất token, tổ chức đề nghị giảm quorum từ hai xuống một | Không tự giảm quorum; yêu cầu approver thay thế hoặc quyết định ngoại lệ có căn cứ |
| AC-12 | Maker khôi phục truy cập và mở lệnh cũ | Hiển thị trạng thái hiện tại; không tạo lệnh mới hoặc phê duyệt thay approver |
| AC-13 | Retry cùng instruction ID và cùng payload | Trả trạng thái lệnh gốc; không tạo instruction, reservation hoặc debit lần hai |
| AC-14 | Cùng instruction ID nhưng payload đổi amount/beneficiary | Từ chối xung đột; yêu cầu version/lệnh mới và phê duyệt lại |
| AC-15 | Hai instruction ID độc lập, cùng tài khoản, mỗi lệnh có phê duyệt riêng | Xử lý riêng; nếu đủ số dư/hạn mức, cả hai có thể được thực hiện |
| AC-16 | Hai lệnh độc lập 70 triệu trên tài khoản khả dụng 100 triệu, có giữ chỗ khi gửi | Tổng giữ chỗ không vượt 100 triệu; lệnh vượt được chờ/từ chối theo chính sách |
| AC-17 | Hai lệnh độc lập không giữ chỗ cùng được duyệt, tổng 140 triệu nhưng số dư 100 triệu | Kiểm tra lũy kế trước thực hiện; không ghi Nợ vượt số dư nếu không có hạn mức hợp lệ |
| AC-18 | Lệnh pending giữ chỗ 40 triệu trên số dư 150 triệu | Số dư sổ cái giữ 150 triệu, số dư khả dụng còn 110 triệu |
| AC-19 | Lệnh giữ chỗ bị hủy hợp lệ | Giải phóng 40 triệu một lần; không tạo bút toán thanh toán |
| AC-20 | Lệnh giữ chỗ được thực hiện thành công | Chuyển reservation thành debit/settlement; không tính giảm số dư hai lần |
| AC-21 | Lệnh pending không giữ chỗ, số dư giảm trước lúc thực hiện | Kiểm tra lại số dư/hạn mức tại thời điểm thực hiện; từ chối/chờ theo chính sách nếu thiếu |
| AC-22 | Tài khoản nguồn bị phong tỏa sau khi lệnh được duyệt nhưng trước khi thực hiện | Kiểm tra loại phong tỏa và thời điểm hiệu lực; tạm dừng nếu có căn cứ, không tự bỏ qua phong tỏa |
| AC-23 | Lệnh pending hết thời hạn phê duyệt | Chuyển expired, lưu lý do và giải phóng khoản giữ nếu chưa phát sinh nghĩa vụ thanh toán |
| AC-24 | Lệnh đã approved nhưng execution window hết hạn | Áp dụng expiry riêng cho bước thực hiện; kiểm tra lại điều kiện và yêu cầu phê duyệt lại nếu chính sách quy định |
| AC-25 | Lệnh đã chuyển clearing, người tạo bị khóa | Tra cứu trạng thái payment; không hủy hoặc coi thất bại chỉ vì người tạo mất quyền |
| AC-26 | Lệnh `UNKNOWN` và maker không truy cập được | Vận hành tra cứu cùng mã gốc, giữ trạng thái và không tạo payment ID mới |
| AC-27 | Tài khoản nguồn đã ghi Nợ nhưng giao diện chưa cập nhật | Đối soát clearing/sổ cái và cập nhật lệnh gốc; không ghi Nợ lần hai |
| AC-28 | Lệnh settled, khách hàng yêu cầu hủy do mất quyền truy cập | Chuyển quy trình tra soát/recall/return; giữ bút toán gốc và không xóa giao dịch |
| AC-29 | Lệnh bị sửa beneficiary sau một approval | Tạo version mới và yêu cầu phê duyệt lại theo ma trận |
| AC-30 | Lệnh bị sửa số tiền làm vượt ngưỡng phê duyệt | Tính lại cấp phê duyệt/quorum và yêu cầu phê duyệt mới |
| AC-31 | Approver mới có quyền sau khi lệnh được tạo | Kiểm tra hiệu lực quyền và quy tắc chuyển tiếp; log đúng người thực tế phê duyệt |
| AC-32 | Yêu cầu khôi phục tài khoản từ số điện thoại mới | Xác minh danh tính/ủy quyền trước khi cung cấp trạng thái lệnh hoặc cấp lại quyền |
| AC-33 | Thiết bị cũ bị mất | Thu hồi token/thiết bị cũ trước khi kích hoạt phương thức mới theo quy trình |
| AC-34 | Nghi ngờ tài khoản bị chiếm đoạt | Có thể tạm dừng lệnh liên quan theo thẩm quyền; lưu căn cứ, phạm vi và người xử lý |
| AC-35 | Lệnh được chuyển cho approver thay thế | Giữ nguyên maker, nội dung, version và approval history; ghi nhận người nhận thay thế |
| AC-36 | Hai approver cùng thao tác trên hai thiết bị | Mỗi approval ID được ghi nhận một lần; quorum được cập nhật nhất quán |
| AC-37 | Người dùng không còn quyền yêu cầu hủy gọi tổng đài | Không hủy trước khi xác minh danh tính, quyền đại diện và trạng thái lệnh |
| AC-38 | Lệnh bị từ chối sau khi giữ chỗ | Giải phóng reservation đúng một lần và giữ lý do từ chối |
| AC-39 | Lệnh có phí thu khi thực hiện nhưng bị hủy trước thực hiện | Không thu phí thực hiện nếu biểu phí/hợp đồng không có phí hủy riêng |
| AC-40 | Hai lệnh độc lập có cùng số tiền/người thụ hưởng nhưng reference khác | Không tự gộp; xác minh chỉ thị và xử lý riêng nếu hợp lệ |
| AC-41 | Một lệnh được gửi lại qua web và mobile | Nhận diện cùng idempotency key/instruction ID; trả trạng thái cũ |
| AC-42 | Hạn mức thay đổi trong lúc lệnh chờ phê duyệt | Áp dụng thời điểm kiểm tra theo chính sách; kiểm tra lại trước thực hiện nếu yêu cầu |
| AC-43 | Đối soát cuối ngày còn lệnh pending do người dùng bị khóa | Báo instruction ID, người tạo, lý do khóa, quorum còn thiếu, deadline và khoản giữ |
| AC-44 | Đối soát cuối ngày có lệnh UNKNOWN | Báo payment reference, amount, source account, clearing status, tuổi ngoại lệ và người phụ trách |
| AC-45 | Tải cao có nhiều lệnh/approver thao tác đồng thời | Giữ đúng quorum, version, reservation, số dư và hạn mức; p95/p99 theo SLA đã cấu hình |

### Checklist dữ liệu cần có khi người dùng mất quyền truy cập

- Customer ID/CIF, tổ chức, tài khoản nguồn và phạm vi dịch vụ.
- User ID, vai trò, trạng thái, ngày hiệu lực, lý do khóa/thu hồi và người thực hiện.
- Thiết bị/token, phương thức xác thực, ngày đăng ký/thu hồi và phương thức thay thế.
- Hồ sơ người đại diện, ủy quyền, ngày hiệu lực và người xác minh.
- Approval matrix: maker-checker, quorum, nhóm quyền, hạn mức, phạm vi tài khoản và self-approval rule.
- Instruction ID, version, loại giao dịch, amount, currency, source, beneficiary, value date và phí.
- Thời điểm tạo, gửi, nhận, phê duyệt, chuyển thực hiện, settlement và deadline.
- Approval ID, approver, vai trò tại thời điểm ký, version, timestamp và kết quả xác thực.
- Trạng thái lệnh, lý do hold/reject/cancel/expire và lịch sử chuyển giao người phê duyệt.
- Số dư sổ cái, số dư khả dụng, reservation, hạn mức ngày và hạn mức giao dịch.
- Payment reference, clearing/ACK/NAK, `UNKNOWN`, reversal, return và refund.
- Bút toán Nợ/Có, phí, tài khoản chờ, ngày giá trị và tham chiếu giao dịch.
- Thông báo khách hàng, kênh liên hệ, kết quả xác minh và người xử lý.
- Tuổi ngoại lệ, SLA/deadline, escalation và kết quả đối soát cuối ngày.

Khi các dữ liệu này được liên kết, ngân hàng có thể xác định ai còn quyền xử lý, lệnh nào vẫn chờ, phê duyệt nào còn hiệu lực, số tiền nào đang bị giữ và giao dịch nào đã thực sự thanh toán. Mất quyền truy cập không tự hủy lệnh; khôi phục quyền không tự phê duyệt lệnh. Retry cùng instruction/payment ID chỉ có một tác động tài chính, còn hai lệnh độc lập phải được kiểm tra và ghi nhận riêng theo số dư, hạn mức và ma trận phê duyệt.
