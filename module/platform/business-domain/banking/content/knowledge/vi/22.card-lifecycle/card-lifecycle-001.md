# Quan hệ giữa chủ thẻ, thẻ và tài khoản thanh toán

Trong nghiệp vụ thẻ, chủ thẻ, thẻ và tài khoản thanh toán là ba đối tượng có quan hệ với nhau nhưng không đồng nhất. Chủ thẻ là cá nhân hoặc người sử dụng được ngân hàng cấp quyền sử dụng thẻ; thẻ là phương tiện/định danh thanh toán được phát hành; tài khoản thanh toán là nơi ghi nhận tiền gửi và các biến động tiền đối với thẻ ghi nợ. Với thẻ tín dụng, quan hệ tài chính thường đi qua tài khoản thẻ và hạn mức tín dụng, sau đó khách hàng mới thanh toán dư nợ từ tài khoản thanh toán. Với thẻ trả trước, giá trị sử dụng có thể được quản lý trong số dư thẻ riêng.

Một người có thể sử dụng nhiều thẻ; một tài khoản có thể liên kết nhiều thẻ; một thẻ có thể có thẻ vật lý và token số; chủ thẻ phụ có thể sử dụng thẻ trên tài khoản do người khác sở hữu. Vì vậy, khi giao dịch phát sinh, ngân hàng phải xác định đúng người có quyền sử dụng, đúng thẻ, đúng tài khoản nguồn tiền hoặc tài khoản thẻ, đúng hạn mức và đúng người chịu nghĩa vụ thanh toán. Không thể suy ra chủ sở hữu tài khoản chỉ từ tên in trên thẻ, hoặc suy ra mọi giao dịch của các thẻ liên kết đều có cùng quyền và hạn mức.

Bài này tập trung vào quan hệ nghiệp vụ giữa chủ thẻ, thẻ và tài khoản thanh toán trong vòng đời thẻ. Phân tích cách liên kết được tạo, thay đổi, tạm dừng và chấm dứt; cách thẻ ghi nợ, thẻ tín dụng, thẻ trả trước và thẻ phụ tác động đến số dư/hạn mức; cách xử lý giao dịch đang chờ khi thay đổi liên kết; và hồ sơ cần có để đối soát, giải quyết tranh chấp. Các quy tắc cụ thể phụ thuộc sản phẩm, hợp đồng, loại thẻ, quy định và chính sách ngân hàng phát hành.

## 1. Ba đối tượng nghiệp vụ cốt lõi

### 1.1. Chủ thẻ (cardholder)

Chủ thẻ là cá nhân được phát hành thẻ hoặc được ngân hàng ghi nhận là người sử dụng thẻ theo hợp đồng. Trong một số sản phẩm, người đứng tên trên thẻ đồng thời là chủ tài khoản; trong các sản phẩm khác, người sử dụng thẻ có thể khác chủ sở hữu tài khoản hoặc bên chịu nghĩa vụ thanh toán.

Các vai trò thường gặp:

- **Chủ thẻ chính:** người ký hợp đồng/chủ thể chính của quan hệ thẻ và có quyền quản lý thẻ chính theo điều khoản.
- **Chủ thẻ phụ/người sử dụng được ủy quyền:** người được cấp thẻ phụ hoặc quyền sử dụng thẻ gắn với tài khoản/hạn mức của chủ thẻ chính.
- **Người đại diện doanh nghiệp:** người có quyền ký hoặc quản lý quan hệ thẻ doanh nghiệp theo hồ sơ pháp lý và ủy quyền.
- **Người sử dụng thẻ doanh nghiệp:** nhân viên được doanh nghiệp/ngân hàng cấp quyền sử dụng thẻ cho chi tiêu công vụ.
- **Người giám hộ/đại diện hợp pháp:** người thực hiện quyền theo quy định đối với khách hàng chưa thành niên hoặc người cần đại diện.

Ngân hàng cần lưu riêng danh tính, vai trò, quyền sử dụng, phạm vi ủy quyền, thời hạn và trạng thái của từng người. Người sử dụng thẻ không mặc nhiên là chủ sở hữu số tiền trong tài khoản liên kết; người sở hữu tài khoản cũng không nhất thiết là người trực tiếp thực hiện mọi giao dịch thẻ.

### 1.2. Thẻ (card)

Thẻ là sản phẩm/phương tiện thanh toán được phát hành theo một quan hệ thẻ. Hồ sơ thẻ có thể gồm:

- Mã định danh thẻ nội bộ và số thẻ (PAN) hoặc định danh thay thế.
- Loại thẻ: ghi nợ, tín dụng, trả trước, thẻ doanh nghiệp hoặc loại sản phẩm khác.
- Chủ thẻ chính/phụ hoặc người sử dụng được gán.
- Ngày phát hành, ngày hiệu lực, ngày hết hạn và trạng thái.
- Tài khoản thanh toán, tài khoản thẻ hoặc nguồn tiền được liên kết.
- Hạn mức giao dịch, hạn mức ngày/kỳ và các giới hạn theo kênh.
- Trạng thái phát hành, giao nhận, kích hoạt, khóa, thay thế, gia hạn và đóng.
- Thông tin thẻ vật lý, thẻ ảo, token trên ví số và các thiết bị được phép.

Thẻ vật lý và token số có thể đại diện cho cùng một quan hệ thẻ nhưng có định danh và trạng thái riêng. Khóa token trên một thiết bị không nhất thiết khóa thẻ vật lý; khóa toàn bộ thẻ có thể làm vô hiệu mọi token theo chính sách. Cần phân biệt trạng thái thẻ gốc với trạng thái từng token.

### 1.3. Tài khoản thanh toán (payment account)

Tài khoản thanh toán là tài khoản tiền gửi dùng để nhận, giữ và chi tiền. Với thẻ ghi nợ, tài khoản này thường là nguồn tiền được ghi Nợ khi giao dịch thẻ được hạch toán. Một tài khoản có thể liên kết nhiều thẻ, ví dụ thẻ chính và thẻ phụ hoặc nhiều thẻ của cùng khách hàng.

Thông tin tài khoản cần quản lý gồm:

- Chủ sở hữu tài khoản và người có quyền giao dịch.
- Loại tiền, trạng thái tài khoản và quyền ghi Nợ/ghi Có.
- Số dư sổ cái, số dư khả dụng, khoản giữ và hạn chế sử dụng.
- Số dư tối thiểu, hạn mức thấu chi hoặc hạn mức đặc biệt nếu có.
- Danh sách thẻ/token được liên kết và vai trò của từng liên kết.
- Quy tắc tài khoản mặc định, tài khoản dự phòng hoặc tài khoản được phép chọn khi giao dịch.

Tài khoản có thể vẫn hoạt động khi một thẻ bị khóa; thẻ có thể bị đóng trong khi tài khoản vẫn tiếp tục sử dụng qua quầy, chuyển khoản hoặc kênh khác. Không coi trạng thái tài khoản và trạng thái thẻ là một.

## 2. Phân biệt chủ thẻ, chủ tài khoản và người chịu nghĩa vụ

### 2.1. Ba vai trò có thể thuộc cùng một người hoặc các bên khác nhau

Trong thẻ ghi nợ cá nhân, chủ thẻ, chủ tài khoản và người chịu trách nhiệm về số tiền thường là cùng một người. Tuy nhiên, ở thẻ phụ hoặc thẻ doanh nghiệp, các vai trò có thể tách biệt:

| Vai trò | Câu hỏi nghiệp vụ |
|---|---|
| Chủ tài khoản | Ai sở hữu tiền gửi và có quyền định đoạt theo hợp đồng tài khoản? |
| Chủ thẻ/người sử dụng thẻ | Ai được phép sử dụng phương tiện thẻ? |
| Bên chịu nghĩa vụ thanh toán | Ai phải thanh toán dư nợ/phí hoặc chịu trách nhiệm theo hợp đồng? |
| Người phê duyệt | Ai có quyền cho phép cấp thẻ, thay đổi hạn mức hoặc duyệt chi tiêu? |
| Người nhận sao kê/thông báo | Ai được nhận dữ liệu giao dịch và thông tin nhạy cảm? |

Không mặc định người cầm thẻ có quyền rút toàn bộ tiền trong tài khoản. Phạm vi sử dụng phải theo hợp đồng, ủy quyền, loại thẻ và hạn mức đã cấu hình.

### 2.2. Thẻ ghi nợ cá nhân

Thông thường, cá nhân mở tài khoản thanh toán và yêu cầu phát hành thẻ ghi nợ gắn với tài khoản đó. Chủ thẻ và chủ tài khoản là cùng người. Khi giao dịch được chấp thuận và hạch toán, tiền được giữ/ghi Nợ từ tài khoản liên kết theo quy trình.

Ví dụ khách hàng có tài khoản A số dư sổ cái 20.000.000 VND và thẻ ghi nợ D1 liên kết A. Giao dịch mua hàng 2.000.000 VND có thể làm giảm khả dụng ngay khi ngân hàng đặt giữ, sau đó giảm số dư sổ cái khi bút toán được ghi nhận. Thẻ D1 không phải một tài khoản tiền gửi độc lập; nó là phương tiện sử dụng tiền trong A.

### 2.3. Thẻ phụ trên tài khoản của chủ thẻ chính

Chủ thẻ chính có thể yêu cầu phát hành thẻ phụ cho người thân hoặc người được ủy quyền. Thẻ phụ mang thông tin người sử dụng phụ nhưng có thể trích tiền từ cùng tài khoản hoặc dùng chung hạn mức theo sản phẩm.

Ví dụ tài khoản A đứng tên bà M, thẻ chính C1 cấp cho M và thẻ phụ C2 cấp cho người thân N. Giao dịch bằng C2 có thể làm giảm số dư khả dụng của A. N là người sử dụng được ủy quyền nhưng không vì thế trở thành chủ sở hữu tài khoản A. Ngân hàng phải xác định ai có quyền khóa thẻ phụ, thay đổi hạn mức, xem sao kê và yêu cầu thu hồi.

### 2.4. Thẻ doanh nghiệp

Doanh nghiệp có thể là chủ tài khoản thanh toán hoặc bên chịu nghĩa vụ thẻ; nhân viên là người sử dụng thẻ. Thẻ doanh nghiệp có thể liên kết với tài khoản doanh nghiệp hoặc một tài khoản thanh toán thẻ chuyên biệt. Doanh nghiệp có thể đặt hạn mức theo nhân viên, phòng ban, loại chi tiêu, thời gian hoặc đơn vị tiền.

Người sử dụng thẻ không mặc nhiên có quyền thay đổi tài khoản nguồn, tăng hạn mức hoặc yêu cầu cấp thêm thẻ. Các quyền này thuộc người đại diện/người quản trị được ủy quyền theo hồ sơ doanh nghiệp.

### 2.5. Tài khoản đồng sở hữu

Tài khoản có thể có nhiều chủ sở hữu. Quyền phát hành thẻ và sử dụng tiền phụ thuộc loại tài khoản, thỏa thuận đồng sở hữu và quy tắc chữ ký. Nếu tài khoản yêu cầu nhiều người cùng phê duyệt giao dịch, không được suy ra một người đồng sở hữu có thể tự cấp thẻ phụ hoặc rút tiền không giới hạn.

Hồ sơ phải ghi rõ người nào được cấp thẻ, phạm vi sử dụng và người nào có quyền thay đổi liên kết. Việc một chủ tài khoản yêu cầu khóa thẻ có thể được xử lý theo quy tắc bảo vệ an toàn; việc mở lại hoặc cấp thẻ mới có thể cần xác nhận theo thỏa thuận đồng sở hữu.

## 3. Mô hình quan hệ giữa người, thẻ và tài khoản

### 3.1. Một người có thể có nhiều thẻ

Một khách hàng có thể có thẻ ghi nợ, thẻ tín dụng, thẻ ảo, thẻ phụ hoặc thẻ thay thế. Mỗi thẻ có mã định danh, sản phẩm, trạng thái, hạn mức và liên kết riêng. Không dùng mã khách hàng làm mã thẻ; không dùng số tài khoản làm định danh duy nhất của thẻ.

Khi khách hàng có nhiều thẻ, hệ thống cần xác định thẻ nào được dùng cho giao dịch, trạng thái và hạn mức nào áp dụng, tài khoản nguồn hoặc tài khoản thẻ nào chịu tác động. Việc một khách hàng có nhiều thẻ không có nghĩa mọi thẻ cùng trừ một tài khoản.

### 3.2. Một tài khoản có thể liên kết nhiều thẻ

Một tài khoản thanh toán có thể liên kết thẻ chính, thẻ phụ, thẻ vật lý và token số. Các thẻ có thể cùng dùng một số dư khả dụng, nhưng có hạn mức riêng hoặc hạn mức tổng theo tài khoản.

Ví dụ tài khoản A có 30.000.000 VND khả dụng, liên kết thẻ chính C1 và thẻ phụ C2. C1 thực hiện giao dịch 4.000.000 VND, C2 thực hiện giao dịch 3.000.000 VND gần đồng thời. Tổng hold/ghi Nợ phải được kiểm soát trên cùng tài khoản A; không được chấp nhận cả hai nếu tổng vượt số dư khả dụng và hạn mức được phép.

### 3.3. Một thẻ có thể có nhiều nguồn tiền theo sản phẩm

Một số sản phẩm cho phép khách hàng chọn tài khoản thanh toán trong danh sách tài khoản đủ điều kiện, hoặc thiết lập tài khoản chính và tài khoản dự phòng. Mỗi giao dịch phải lưu rõ nguồn tiền thực tế đã sử dụng. Không giả định tài khoản mặc định luôn là tài khoản bị ghi Nợ nếu khách hàng được phép chọn nguồn khác tại thời điểm giao dịch.

Nếu thẻ cho phép nhiều tài khoản liên kết, cần xác định:

- Tài khoản mặc định khi không có lựa chọn của khách hàng.
- Danh sách tài khoản đủ điều kiện theo loại tiền và loại giao dịch.
- Cách chuyển nguồn khi tài khoản chính không đủ tiền.
- Có cần khách hàng xác nhận khi chuyển sang nguồn dự phòng không.
- Hạn mức và phí áp dụng cho từng nguồn.
- Cách xử lý giao dịch đang chờ khi thay đổi tài khoản mặc định.

Không tự động chuyển sang tài khoản khác nếu điều khoản yêu cầu khách hàng chọn hoặc xác nhận. Nếu có cơ chế dự phòng tự động, phải công bố thứ tự ưu tiên và cách tính số dư.

### 3.4. Quan hệ thay đổi theo thời gian

Liên kết thẻ-tài khoản có ngày bắt đầu và ngày kết thúc hiệu lực. Thẻ có thể được chuyển sang tài khoản khác, tài khoản có thể bị đóng, thẻ có thể hết hạn hoặc người sử dụng có thể mất quyền. Hồ sơ cần giữ lịch sử liên kết trước/sau và xác định liên kết nào có hiệu lực tại thời điểm giao dịch.

Không sửa trực tiếp tài khoản nguồn của một giao dịch đã được ủy quyền/ghi nhận. Nếu liên kết thay đổi sau khi giao dịch phát sinh, giao dịch gốc vẫn phải được đối soát theo nguồn tiền tại thời điểm chấp thuận.

### 3.5. Sơ đồ quan hệ khái niệm

```mermaid
erDiagram
    CUSTOMER ||--o{ CARDHOLDER_ROLE : has
    CARDHOLDER_ROLE ||--o{ CARD : uses
    CUSTOMER ||--o{ PAYMENT_ACCOUNT : owns_or_controls
    CARD ||--o{ CARD_ACCOUNT_LINK : linked_by
    PAYMENT_ACCOUNT ||--o{ CARD_ACCOUNT_LINK : funds
    CARD ||--o{ CARD_TOKEN : represented_by
    CARD ||--o{ CARD_TRANSACTION : initiates
    PAYMENT_ACCOUNT ||--o{ CARD_TRANSACTION : debited_by
```

Sơ đồ thể hiện quan hệ nghiệp vụ có thể có nhiều người sử dụng, nhiều thẻ và nhiều liên kết theo thời gian. Một số sản phẩm tín dụng/trả trước có tài khoản thẻ riêng, nên quan hệ với tài khoản thanh toán sẽ thông qua nghĩa vụ trả nợ hoặc nạp tiền thay vì ghi Nợ trực tiếp mỗi giao dịch.

## 4. Quan hệ theo loại thẻ

### 4.1. Thẻ ghi nợ (debit card)

Thẻ ghi nợ cho phép sử dụng tiền trong tài khoản thanh toán được liên kết, trong phạm vi số dư khả dụng và hạn mức. Giao dịch có thể được ủy quyền bằng cách đặt giữ tiền, sau đó clearing và ghi sổ theo số tiền thực tế.

Các nguyên tắc chính:

- Tài khoản nguồn phải đang hoạt động và cho phép ghi Nợ.
- Số dư khả dụng phải đủ cho số tiền giao dịch, phí và khoản dự phòng nếu có.
- Thẻ phải còn hiệu lực, được kích hoạt và không bị khóa theo phạm vi áp dụng.
- Hạn mức thẻ và hạn mức tài khoản cùng được kiểm tra.
- Giao dịch thẻ phụ có thể dùng chung số dư tài khoản nhưng có hạn mức riêng.
- Nếu tài khoản bị phong tỏa/khóa ghi Nợ, thẻ ghi nợ liên kết có thể không sử dụng được dù thẻ vẫn ở trạng thái hoạt động.

### 4.2. Thẻ tín dụng (credit card)

Thẻ tín dụng sử dụng hạn mức tín dụng do ngân hàng cấp. Giao dịch mua hàng làm tăng dư nợ thẻ hoặc khoản phải trả của chủ thẻ theo quy trình, đồng thời giảm hạn mức tín dụng còn lại. Tài khoản thanh toán thường được dùng để thanh toán dư nợ theo kỳ hoặc trích nợ tự động, chứ không nhất thiết bị ghi Nợ ngay khi mua hàng.

Quan hệ cần phân biệt:

- Chủ thẻ chính là bên chịu nghĩa vụ theo hợp đồng thẻ chính.
- Chủ thẻ phụ được sử dụng hạn mức theo phạm vi được cấp; trách nhiệm thanh toán thường theo hợp đồng với chủ thẻ chính/bên ký hợp đồng.
- Tài khoản thanh toán dùng để trả dư nợ là tài khoản nguồn thanh toán, không phải lúc nào cũng là nguồn tiền trực tiếp của giao dịch mua hàng.
- Hạn mức có thể dùng chung giữa thẻ chính và thẻ phụ hoặc phân bổ riêng theo sản phẩm.

Nếu tài khoản thanh toán bị đóng, thẻ tín dụng có thể vẫn hoạt động nếu còn phương thức thanh toán dư nợ hợp lệ; nhưng lệnh trích nợ tự động từ tài khoản đó phải dừng hoặc chuyển sang nguồn khác theo thỏa thuận. Không đồng nhất khóa tài khoản thanh toán với khóa thẻ tín dụng.

### 4.3. Thẻ trả trước (prepaid card)

Thẻ trả trước sử dụng giá trị đã được nạp vào số dư thẻ hoặc ví/tiểu khoản trả trước. Số dư này có thể được quản lý tách khỏi tài khoản thanh toán thông thường. Tài khoản thanh toán có thể là nguồn nạp tiền, nhưng giao dịch mua hàng sau đó thường giảm số dư trả trước.

Ngân hàng cần xác định ai là chủ thể sở hữu giá trị trả trước, ai được sử dụng thẻ và cách hoàn số dư khi thẻ hết hạn/đóng. Nếu thẻ trả trước được nạp từ tài khoản A, việc khóa thẻ không tự động đóng tài khoản A; việc hoàn giá trị còn lại phải theo điều khoản và kiểm soát danh tính.

### 4.4. Thẻ doanh nghiệp

Thẻ doanh nghiệp có thể là thẻ ghi nợ gắn tài khoản doanh nghiệp hoặc thẻ tín dụng với hạn mức doanh nghiệp. Người sử dụng là nhân viên; chủ thể chịu nghĩa vụ có thể là doanh nghiệp theo hợp đồng. Ngân hàng cần quản lý cả quyền của doanh nghiệp và quyền cá nhân được cấp thẻ.

Doanh nghiệp có thể yêu cầu giới hạn theo loại chi tiêu, ngành hàng, quốc gia, kênh, thời gian và số tiền. Khi nhân viên nghỉ việc hoặc mất quyền đại diện, thẻ phải bị khóa/thu hồi theo quy trình; nghĩa vụ thanh toán đã phát sinh vẫn được xử lý theo hợp đồng và không biến mất khi quyền sử dụng chấm dứt.

### 4.5. Thẻ phụ và thẻ bổ sung

Thẻ phụ thường cấp cho người sử dụng khác nhưng gắn với quan hệ thẻ/tài khoản/hạn mức của chủ thẻ chính. Ngân hàng cần xác định thẻ phụ dùng chung hạn mức, có hạn mức phụ riêng hay cả hai. Nếu hạn mức phụ 10.000.000 VND nhưng hạn mức chung còn 6.000.000 VND, giao dịch không thể vượt hạn mức chung còn lại.

Khi thẻ phụ bị khóa, thẻ chính có thể tiếp tục hoạt động. Khi tài khoản nguồn bị khóa ghi Nợ, mọi thẻ ghi nợ liên kết với tài khoản đó phải tuân theo hạn chế tài khoản; thẻ tín dụng liên kết cùng hồ sơ khách hàng có thể vẫn hoạt động tùy quan hệ tín dụng và chính sách.

## 5. Liên kết thẻ với tài khoản khi phát hành

### 5.1. Điều kiện trước khi tạo liên kết

Trước khi phát hành hoặc liên kết thẻ, ngân hàng kiểm tra:

- Danh tính và vai trò của người được cấp thẻ.
- Quyền sở hữu/quản lý tài khoản hoặc sự ủy quyền hợp lệ.
- Tài khoản đang hoạt động và đủ điều kiện liên kết.
- Loại tiền, loại tài khoản và loại thẻ có tương thích.
- Thỏa thuận sử dụng thẻ, phí, hạn mức và trách nhiệm thanh toán.
- Quyền phê duyệt nếu là tài khoản đồng sở hữu hoặc doanh nghiệp.
- Các hạn chế pháp lý, tuân thủ hoặc bảo vệ khách hàng áp dụng.

Không phát hành thẻ ghi nợ cho một tài khoản chỉ vì người yêu cầu biết số tài khoản. Cần xác minh quyền của người yêu cầu và thẩm quyền trên tài khoản.

### 5.2. Xác định chủ thẻ chính và phụ

Hồ sơ cần xác định chủ thẻ chính, người sử dụng thẻ phụ, quan hệ với chủ tài khoản và bên chịu nghĩa vụ. Nếu người sử dụng thẻ phụ khác chủ tài khoản, phải có sự chấp thuận/ủy quyền phù hợp. Phạm vi ủy quyền nêu rõ loại giao dịch, hạn mức, thời hạn và quyền yêu cầu thay đổi/đóng thẻ.

### 5.3. Chọn tài khoản nguồn

Với thẻ ghi nợ, ngân hàng liên kết tài khoản đủ điều kiện và ghi nhận tài khoản mặc định. Nếu khách hàng có quyền chọn tài khoản tại ATM/POS/ứng dụng, mỗi giao dịch phải ghi nhận lựa chọn thực tế. Nếu có tài khoản dự phòng, quy tắc chuyển nguồn phải rõ ràng và được khách hàng chấp thuận.

Với thẻ tín dụng, cần liên kết tài khoản thanh toán dùng để trích nợ tự động hoặc thanh toán dư nợ. Thay đổi tài khoản trả nợ không làm thay đổi tài khoản tín dụng ghi nhận giao dịch mua hàng. Cần lưu ngày hiệu lực thay đổi để xác định khoản thanh toán kỳ hiện tại đi từ nguồn nào.

### 5.4. Kích hoạt thẻ và hiệu lực liên kết

Thẻ chỉ được phép giao dịch sau khi đáp ứng điều kiện phát hành/kích hoạt theo sản phẩm. Việc tạo liên kết trong hồ sơ không có nghĩa thẻ đã được kích hoạt. Nếu thẻ đã được giao nhưng chưa kích hoạt, giao dịch phải bị từ chối theo chính sách.

Ngân hàng cần lưu thời điểm liên kết có hiệu lực, thời điểm kích hoạt và tài khoản nguồn áp dụng. Nếu khách hàng thay đổi tài khoản trong lúc thẻ chưa kích hoạt, cần xác định thay đổi có được phép và có phải phát hành lại thẻ/hồ sơ không.

## 6. Tác động đến số dư và hạn mức theo từng loại thẻ

### 6.1. Thẻ ghi nợ: giữ tiền và ghi Nợ tài khoản thanh toán

Giả sử tài khoản A có số dư sổ cái 20.000.000 VND, không có hold khác. Thẻ ghi nợ D1 liên kết A thực hiện giao dịch 2.000.000 VND. Khi được cấp phép và đặt giữ:

| Chỉ tiêu | Trước giao dịch | Sau ủy quyền/hold |
|---|---:|---:|
| Số dư sổ cái A | 20.000.000 VND | 20.000.000 VND |
| Hold thẻ | 0 VND | 2.000.000 VND |
| Số dư khả dụng A | 20.000.000 VND | 18.000.000 VND |

Khi giao dịch được clearing và ghi Nợ, số dư sổ cái giảm theo số tiền thực tế. Hold được giải phóng/chuyển hóa; không trừ khả dụng thêm lần nữa. Nếu giao dịch bị đảo/void trước clearing, hold được giải phóng theo mã giao dịch.

### 6.2. Nhiều thẻ ghi nợ cùng dùng một tài khoản

Giả sử tài khoản A có 10.000.000 VND khả dụng; thẻ chính C1 và thẻ phụ C2 cùng liên kết A. C1 phát sinh giao dịch 6.000.000 VND và C2 đồng thời phát sinh giao dịch 5.000.000 VND. Tổng 11.000.000 VND vượt khả dụng. Ngân hàng phải kiểm tra/giữ trên cùng số dư một cách nhất quán; có thể chấp nhận giao dịch đến trước và từ chối giao dịch còn lại hoặc xử lý theo thứ tự ưu tiên đã quy định.

Không kiểm tra độc lập từng thẻ trên cùng số dư ban đầu rồi chấp nhận cả hai. Hạn mức từng thẻ không thay thế kiểm tra số dư tài khoản.

### 6.3. Thẻ tín dụng: giảm hạn mức còn lại, tăng dư nợ

Giả sử thẻ tín dụng có hạn mức 50.000.000 VND, dư nợ hiện tại 10.000.000 VND và không có khoản giữ khác. Hạn mức còn lại là 40.000.000 VND. Giao dịch mua hàng 5.000.000 VND được chấp thuận:

| Chỉ tiêu | Trước giao dịch | Sau ủy quyền |
|---|---:|---:|
| Hạn mức tổng | 50.000.000 VND | 50.000.000 VND |
| Dư nợ đã ghi nhận | 10.000.000 VND | 10.000.000 VND |
| Hold/ủy quyền chưa clearing | 0 VND | 5.000.000 VND |
| Hạn mức khả dụng | 40.000.000 VND | 35.000.000 VND |

Khi clearing, khoản hold chuyển thành dư nợ theo số tiền thực tế. Tài khoản thanh toán dùng để trả dư nợ chưa bị ghi Nợ chỉ vì giao dịch mua hàng được chấp thuận; nó bị ghi Nợ khi khách hàng thanh toán hoặc ngân hàng trích nợ tự động.

### 6.4. Hạn mức dùng chung giữa thẻ chính và phụ

Nếu thẻ chính và thẻ phụ cùng sử dụng một hạn mức tín dụng, mọi giao dịch được ủy quyền phải tiêu thụ hạn mức chung. Có thể có hạn mức con theo thẻ phụ, nhưng tổng sử dụng không vượt hạn mức chính còn lại.

Ví dụ hạn mức chung 40.000.000 VND, thẻ chính được giới hạn 30.000.000 VND và thẻ phụ 10.000.000 VND. Nếu thẻ phụ đã sử dụng 8.000.000 VND, hạn mức con còn 2.000.000 VND; nếu thẻ chính đã sử dụng 25.000.000 VND, hạn mức chung còn 7.000.000 VND. Giao dịch mới phải đáp ứng đồng thời hạn mức con và hạn mức chung.

### 6.5. Thẻ trả trước: giảm số dư thẻ

Nếu thẻ trả trước có số dư 3.000.000 VND và phát sinh giao dịch 500.000 VND, số dư khả dụng của thẻ giảm theo hold; sau clearing giảm theo số tiền thực tế. Tài khoản thanh toán đã dùng để nạp tiền không bị ghi Nợ lần nữa khi thẻ mua hàng.

### 6.6. Phí và giao dịch ngoại tệ

Giao dịch thẻ có thể phát sinh phí rút tiền, phí chuyển đổi ngoại tệ, phí giao dịch quốc tế hoặc phí sản phẩm. Phí phải gắn với đúng thẻ, tài khoản nguồn hoặc tài khoản thẻ theo điều khoản. Với thẻ ghi nợ, phí có thể làm tăng số tiền ghi Nợ tài khoản thanh toán; với thẻ tín dụng, phí có thể làm tăng dư nợ. Không trừ phí hai lần khi giao dịch bị retry hoặc clearing được gửi lại.

Nếu giao dịch bằng ngoại tệ, cần phân biệt số tiền ủy quyền, số tiền clearing, tỷ giá và số tiền quy đổi cuối cùng. Hold có thể được tính theo tỷ giá dự phòng; khi clearing, ngân hàng điều chỉnh theo tỷ giá thực tế và quy tắc sản phẩm. Không mặc định số tiền VND cuối cùng luôn bằng giá trị hold ban đầu.

## 7. Trạng thái thẻ và trạng thái tài khoản độc lập

### 7.1. Trạng thái thẻ

Các trạng thái thường gặp:

| Trạng thái | Ý nghĩa | Quyền giao dịch |
|---|---|---|
| `CREATED` | Hồ sơ thẻ đã được tạo | Chưa được giao dịch |
| `ISSUED` | Thẻ đã phát hành | Theo quy tắc kích hoạt |
| `INACTIVE` | Chưa kích hoạt hoặc tạm chưa sử dụng | Không cho giao dịch cần kích hoạt |
| `ACTIVE` | Thẻ đang hoạt động | Có thể giao dịch nếu các điều kiện khác đạt |
| `TEMP_BLOCKED` | Tạm khóa | Từ chối giao dịch theo phạm vi khóa |
| `HOTLISTED` | Báo mất/đánh cắp hoặc bị đưa vào danh sách chặn | Từ chối giao dịch mới theo chính sách |
| `EXPIRED` | Hết hạn | Không chấp nhận giao dịch mới |
| `REPLACED` | Đã được thay thế bởi thẻ mới | Thẻ cũ không còn sử dụng |
| `CLOSED` | Quan hệ thẻ đã chấm dứt | Không chấp nhận giao dịch mới |

Tên trạng thái thực tế có thể khác. Ngân hàng phải xác định rõ phạm vi khóa: khóa ATM, khóa giao dịch trực tuyến, khóa giao dịch quốc tế, khóa token, khóa thẻ vật lý hoặc khóa toàn bộ.

### 7.2. Trạng thái tài khoản thanh toán

Tài khoản có thể hoạt động, hạn chế ghi Nợ, hạn chế ghi Có, phong tỏa một phần/toàn bộ, tạm ngừng hoặc đóng. Trạng thái tài khoản quyết định có thể sử dụng nguồn tiền hay không, độc lập với trạng thái thẻ.

Ví dụ thẻ D1 đang `ACTIVE` nhưng tài khoản A bị khóa ghi Nợ. Giao dịch mua hàng qua D1 phải bị từ chối vì nguồn tiền không được phép sử dụng. Ngược lại, thẻ D1 bị khóa do khách hàng báo mất nhưng tài khoản A vẫn hoạt động; khách hàng vẫn có thể chuyển khoản qua kênh khác nếu đủ điều kiện.

### 7.3. Ma trận kết hợp

| Thẻ | Tài khoản | Kết quả khái quát |
|---|---|---|
| Active | Active, đủ khả dụng | Có thể giao dịch nếu hạn mức/xác thực đạt |
| Active | Khóa ghi Nợ | Từ chối giao dịch ghi Nợ từ tài khoản đó |
| Active | Đóng | Không sử dụng tài khoản đã đóng làm nguồn; xử lý theo quy tắc liên kết |
| Temporarily blocked | Active | Thẻ bị từ chối; tài khoản vẫn dùng qua kênh khác |
| Expired | Active | Thẻ hết hạn bị từ chối; tài khoản vẫn hoạt động |
| Active | Phong tỏa một phần | Chỉ phần khả dụng còn lại có thể được dùng nếu chính sách cho phép |
| Active | Hạn chế ghi Có | Giao dịch mua hàng ghi Nợ có thể vẫn được phép nếu không ảnh hưởng hạn chế; kiểm tra phạm vi cụ thể |

Với thẻ tín dụng, cần thay tài khoản thanh toán trong ma trận bằng tài khoản thẻ/hạn mức tín dụng để kiểm tra giao dịch mua hàng. Trạng thái tài khoản thanh toán trả nợ được xét khi thanh toán dư nợ hoặc trích nợ tự động.

## 8. Thay đổi liên kết thẻ-tài khoản

### 8.1. Khách hàng yêu cầu đổi tài khoản nguồn

Nếu sản phẩm cho phép đổi tài khoản liên kết, ngân hàng xác minh khách hàng, quyền trên tài khoản mới và điều kiện sản phẩm. Việc đổi có thể áp dụng ngay hoặc từ ngày hiệu lực tương lai. Cần xác định giao dịch đã được ủy quyền trước thời điểm đổi tiếp tục dùng tài khoản cũ hay được chuyển sang tài khoản mới.

Nguyên tắc thông thường là giao dịch đã được chấp thuận phải tiếp tục được xử lý theo nguồn tiền tại thời điểm ủy quyền. Không chuyển hold đang tồn tại sang tài khoản mới hoặc ghi Nợ tài khoản mới nếu khách hàng chưa có chỉ thị hợp lệ và hệ thống không có cơ chế được phê duyệt.

### 8.2. Đổi tài khoản trả nợ thẻ tín dụng

Khách hàng có thể thay tài khoản thanh toán dùng để trích nợ dư nợ thẻ. Ngân hàng phải xác định thay đổi có hiệu lực từ kỳ sao kê nào, lệnh trích nợ đã tạo có bị hủy hay không và tài khoản cũ còn phải thanh toán khoản nào.

Nếu kỳ hiện tại đã tạo lệnh trích nợ từ tài khoản A, việc đổi sang B không tự động chuyển lệnh cũ trừ khi quy trình cho phép và có xác nhận. Tránh việc cả A và B cùng bị ghi Nợ cho một khoản thanh toán dư nợ.

### 8.3. Tài khoản nguồn bị đóng

Khi tài khoản liên kết bị đóng, thẻ ghi nợ phải mất nguồn tiền hợp lệ và bị chặn giao dịch ghi Nợ từ tài khoản đó. Ngân hàng có thể yêu cầu khách hàng liên kết tài khoản khác nếu sản phẩm cho phép; không tự chuyển sang tài khoản khác của cùng khách hàng.

Với thẻ tín dụng, tài khoản thanh toán trả nợ bị đóng không nhất thiết đóng quan hệ thẻ tín dụng. Ngân hàng phải yêu cầu khách hàng đăng ký nguồn thanh toán mới hoặc cung cấp phương thức thanh toán khác, đồng thời tiếp tục quản lý dư nợ đến hạn.

### 8.4. Thẻ bị mất, đánh cắp hoặc nghi ngờ lộ thông tin

Khi khách hàng báo mất thẻ, ngân hàng khóa thẻ và các token liên quan theo chính sách, đồng thời xác định giao dịch nào đã được ủy quyền trước thời điểm khóa. Khóa thẻ ngăn giao dịch mới nhưng không tự hủy giao dịch đã được chấp thuận hoặc giao dịch clearing đến sau.

Nếu thẻ phụ bị mất, cần khóa đúng thẻ phụ; không khóa thẻ chính hoặc tài khoản chung trừ khi rủi ro/phạm vi sự cố yêu cầu. Nếu nghi ngờ thông tin tài khoản bị lộ, ngân hàng có thể cần biện pháp bảo vệ tài khoản riêng.

### 8.5. Thay thẻ do hết hạn/hỏng

Thẻ mới có mã/PAN hoặc ngày hết hạn mới theo quy trình phát hành lại. Cần xác định quan hệ thẻ cũ-thẻ mới, tài khoản liên kết, token, giao dịch định kỳ và dịch vụ lưu thẻ. Việc phát hành thẻ mới không được làm thay đổi chủ sở hữu tài khoản hoặc nghĩa vụ giao dịch cũ.

Giao dịch định kỳ có thể được cập nhật thông tin thẻ qua dịch vụ cập nhật thẻ hoặc yêu cầu khách hàng đăng ký lại tùy sản phẩm. Không mặc định mọi merchant đã lưu thẻ sẽ tự động nhận thông tin mới.

## 9. Giao dịch đang chờ khi thay đổi thẻ hoặc tài khoản

### 9.1. Giao dịch đã ủy quyền trước khi khóa thẻ

Nếu giao dịch đã được chấp thuận trước thời điểm khóa, hold có thể tiếp tục tồn tại và clearing có thể đến sau. Ngân hàng phải xử lý clearing theo giao dịch gốc và quy tắc mạng lưới; không từ chối chỉ vì thẻ đã bị khóa sau thời điểm ủy quyền nếu nghĩa vụ đã phát sinh.

Ví dụ thẻ ghi nợ D1 được chấp thuận mua hàng 1.500.000 VND lúc 10:00, khách hàng báo mất thẻ và khóa lúc 10:05, merchant gửi clearing lúc 18:00. Ngân hàng cần đối chiếu mã ủy quyền, thời điểm khóa, hold và clearing; không tạo một giao dịch mua hàng mới và không tự bỏ qua nghĩa vụ đã được chấp thuận.

### 9.2. Giao dịch offline hoặc giao dịch không có ủy quyền trực tuyến

Một số giao dịch có thể được chấp nhận ngoại tuyến hoặc gửi dữ liệu muộn theo quy tắc mạng lưới/sản phẩm. Khi clearing đến sau khi thẻ đã khóa, ngân hàng xử lý theo loại giao dịch và quy tắc trách nhiệm; không suy ra giao dịch chắc chắn gian lận chỉ vì thời điểm clearing sau thời điểm khóa.

Hồ sơ cần lưu thời điểm khóa, thời điểm giao dịch tại merchant nếu có, thời điểm nhận clearing, phương thức xác thực và mã tham chiếu.

### 9.3. Hold chưa được giải phóng

Khi thẻ bị khóa hoặc tài khoản liên kết bị đóng, các hold chưa clearing cần được theo dõi theo từng mã giao dịch. Hold không tự biến mất khi khóa thẻ. Nếu merchant hủy giao dịch hoặc hold hết hiệu lực theo quy tắc, giải phóng đúng khoản giữ; nếu clearing đến, chuyển hold thành bút toán.

Không giải phóng tất cả hold của tài khoản chỉ vì một thẻ bị thay thế. Tài khoản có thể còn giao dịch từ các thẻ khác hoặc giao dịch không liên quan.

### 9.4. Thay đổi tài khoản khi giao dịch đang chờ

Nếu thẻ ghi nợ đổi tài khoản nguồn trong khi giao dịch cũ đang hold, giao dịch cũ tiếp tục đối chiếu với tài khoản nguồn ban đầu. Giao dịch mới sau ngày hiệu lực sử dụng tài khoản mới. Nếu có điều chỉnh hold/clearing, phải tham chiếu giao dịch gốc.

## 10. Thẻ phụ, hạn mức và quyền quản lý

### 10.1. Quyền của chủ thẻ chính

Theo hợp đồng, chủ thẻ chính có thể yêu cầu cấp, khóa, thay thế hoặc hủy thẻ phụ; đặt hạn mức phụ; xem giao dịch của thẻ phụ; hoặc yêu cầu thay đổi nguồn tiền. Tuy nhiên, quyền xem dữ liệu cá nhân và quyền thao tác phải theo thỏa thuận, luật bảo vệ dữ liệu và vai trò được cấp.

Ngân hàng cần xác định quyền nào thuộc chủ thẻ chính, quyền nào thuộc người sử dụng thẻ phụ và quyền nào chỉ thuộc chủ tài khoản/đại diện pháp lý. Không giả định chủ thẻ chính luôn có quyền trên tài khoản nếu tài khoản đứng tên người khác.

### 10.2. Hạn mức riêng và hạn mức tổng

Hạn mức có thể gồm:

- Hạn mức tổng của tài khoản hoặc quan hệ thẻ.
- Hạn mức tổng tín dụng.
- Hạn mức theo từng thẻ chính/phụ.
- Hạn mức theo ngày, giao dịch, ATM, POS, thương mại điện tử hoặc giao dịch quốc tế.
- Hạn mức theo loại tiền, quốc gia, merchant category hoặc loại giao dịch.

Giao dịch phải đáp ứng đồng thời các giới hạn liên quan. Hạn mức phụ 5.000.000 VND không cho phép sử dụng vượt hạn mức chung còn lại 2.000.000 VND. Ngược lại, hạn mức chung còn nhiều nhưng thẻ phụ đã hết hạn mức riêng thì giao dịch thẻ phụ vẫn bị từ chối.

### 10.3. Thay đổi hạn mức

Thay đổi hạn mức cần được người có quyền yêu cầu và phê duyệt theo sản phẩm. Nếu chủ tài khoản và chủ thẻ khác nhau, phải xác định ai có quyền tăng hạn mức. Thay đổi phải có ngày giờ hiệu lực; giao dịch đã được ủy quyền trước đó không tự động dùng hạn mức mới để tính lại.

### 10.4. Nhân viên doanh nghiệp nghỉ việc hoặc chuyển bộ phận

Khi nhân viên rời doanh nghiệp, quyền sử dụng thẻ có thể bị thu hồi ngay. Doanh nghiệp hoặc người đại diện được ủy quyền thông báo để khóa thẻ, token và các quyền liên quan. Giao dịch đã phát sinh trước thời điểm thu hồi vẫn phải được đối soát và thanh toán theo hợp đồng.

Nếu nhân viên chuyển bộ phận, ngân hàng/doanh nghiệp có thể điều chỉnh hạn mức, nhóm chi tiêu hoặc tài khoản liên kết. Cần lưu người phê duyệt và ngày hiệu lực; không chuyển giao thẻ cho nhân viên khác chỉ bằng cách đổi tên trên hồ sơ.

## 11. Thẻ số, token và quan hệ với thẻ gốc

### 11.1. Token đại diện cho thẻ

Thẻ có thể được thêm vào ví số hoặc thiết bị để tạo token thanh toán. Token có định danh riêng, gắn với thẻ gốc và thiết bị/người dùng theo quy tắc. Giao dịch token thường được xử lý như giao dịch của thẻ gốc về nguồn tiền/hạn mức, nhưng có thể có xác thực và kiểm soát thiết bị riêng.

Ngân hàng phải xác định token thuộc thẻ nào, thiết bị nào, trạng thái token và trạng thái thẻ gốc. Không lưu token như một tài khoản thanh toán độc lập.

### 11.2. Khóa token và khóa thẻ

Khách hàng có thể xóa/khóa token trên một thiết bị mà vẫn sử dụng thẻ vật lý. Nếu thẻ gốc bị khóa toàn bộ, các token liên quan có thể bị vô hiệu theo chính sách. Nếu chỉ một token bị nghi ngờ, ngân hàng có thể khóa token đó mà không ảnh hưởng các token/thẻ khác.

Giao dịch đã được ủy quyền bằng token trước khi khóa vẫn cần được xử lý theo trạng thái và quy tắc clearing. Việc token bị xóa không tự hủy giao dịch đã phát sinh.

### 11.3. Thay thẻ gốc và cập nhật token

Khi thẻ gốc được thay thế do mất/hỏng/hết hạn, token có thể được cập nhật, vô hiệu hoặc yêu cầu khách hàng đăng ký lại. Cần lưu quan hệ giữa thẻ cũ, thẻ mới và token để xử lý giao dịch đến muộn. Không để token cũ tiếp tục được sử dụng trái trạng thái thẻ mới.

## 12. Trạng thái tài khoản và thẻ trong các tình huống đặc biệt

### 12.1. Tài khoản không đủ số dư nhưng thẻ còn hạn mức

Với thẻ ghi nợ, tài khoản không đủ số dư khả dụng thì giao dịch bị từ chối, trừ khi có thấu chi hợp lệ. Với thẻ tín dụng, khả năng giao dịch phụ thuộc hạn mức tín dụng còn lại, không phụ thuộc trực tiếp số dư tài khoản thanh toán dùng để trả nợ. Tuy nhiên, việc không thanh toán dư nợ có thể dẫn tới hạn chế thẻ theo điều khoản.

### 12.2. Tài khoản bị phong tỏa

Nếu tài khoản ghi nợ bị phong tỏa toàn bộ hoặc hạn chế ghi Nợ, thẻ ghi nợ liên kết phải tuân theo phạm vi phong tỏa. Nếu phong tỏa một phần, chỉ số dư khả dụng sau hạn chế có thể được dùng nếu lệnh và chính sách cho phép.

Với thẻ tín dụng, phong tỏa tài khoản tiền gửi trả nợ không tự động đồng nghĩa hạn mức tín dụng bị phong tỏa; ngân hàng đánh giá quan hệ tín dụng và căn cứ pháp lý riêng. Không dùng thẻ tín dụng để né lệnh hạn chế nếu lệnh áp dụng đến quan hệ tín dụng/thẻ.

### 12.3. Tài khoản đóng nhưng thẻ tín dụng còn dư nợ

Đóng tài khoản thanh toán không xóa dư nợ thẻ tín dụng. Ngân hàng cần dừng trích nợ tự động từ tài khoản đã đóng, thông báo phương thức thanh toán thay thế và tiếp tục thu nợ theo hợp đồng. Thẻ tín dụng có thể tiếp tục hoạt động, bị hạn chế hoặc đóng theo quyết định sản phẩm/rủi ro.

### 12.4. Chủ thẻ qua đời hoặc mất năng lực hành vi

Khi nhận thông báo có căn cứ, ngân hàng xử lý thẻ và tài khoản theo quy định về thừa kế/đại diện, hợp đồng và phạm vi quyền. Không tự chuyển quyền sử dụng thẻ sang người thân hoặc người thừa kế. Giao dịch đã phát sinh trước thời điểm khóa/nhận thông báo vẫn phải được đối soát; số dư và nghĩa vụ được xử lý theo thủ tục tương ứng.

### 12.5. Tranh chấp giữa chủ tài khoản và chủ thẻ phụ

Nếu chủ tài khoản phản ánh thẻ phụ sử dụng vượt phạm vi, ngân hàng cần tra cứu hồ sơ cấp thẻ, ủy quyền, hạn mức, xác thực và giao dịch. Việc chủ tài khoản không đồng ý sau giao dịch không tự động làm giao dịch vô hiệu; cần đánh giá theo hợp đồng và quy tắc tranh chấp. Nếu quyền sử dụng đã bị thu hồi trước giao dịch nhưng thẻ chưa bị khóa, cần xác định thời điểm thông báo và trách nhiệm các bên.

## 13. Phân biệt giao dịch thẻ với retry và giao dịch độc lập

### 13.1. Một giao dịch bị gửi lại

Một giao dịch thẻ có thể được gửi lại từ merchant, cổng thanh toán hoặc hệ thống xử lý do timeout. Nếu cùng mã tham chiếu/định danh giao dịch gốc và cùng nội dung, đó là retry hoặc bản tin lặp. Ngân hàng không được giữ tiền, ghi Nợ tài khoản hoặc ghi nhận dư nợ thẻ lần thứ hai.

Khi nhận bản tin lặp, tra cứu giao dịch gốc và trả trạng thái hiện tại. Nếu giao dịch đã được clearing, không ghi sổ thêm; nếu đang hold, không tạo hold mới. Nếu cùng mã nhưng số tiền/loại tiền/merchant thay đổi, báo xung đột và xử lý theo quy tắc mạng lưới.

### 13.2. Hai giao dịch hợp lệ cùng số tiền và merchant

Khách hàng có thể mua hai món hàng cùng giá trị tại cùng merchant hoặc thanh toán hai hóa đơn khác nhau. Hai giao dịch có mã tham chiếu riêng và được xác thực/ủy quyền riêng. Không coi là trùng chỉ vì cùng số tiền, thẻ, merchant và thời điểm gần nhau.

Ví dụ thẻ ghi nợ C1 thực hiện hai lần mua hàng 500.000 VND, mỗi lần có mã giao dịch riêng và khách hàng xác nhận độc lập. Nếu cả hai được chấp thuận, tài khoản nguồn có thể bị giữ/ghi Nợ tổng 1.000.000 VND. Nếu lần thứ hai chỉ là retry cùng mã của lần đầu, chỉ có một lần giữ/ghi Nợ 500.000 VND.

### 13.3. Giao dịch clearing khác số tiền ủy quyền

Một giao dịch có thể có số tiền clearing khác hold ban đầu do tiền boa, tỷ giá, điều chỉnh hoặc quy tắc ngành hàng. Đây không tự động là giao dịch thứ hai. Ngân hàng phải liên kết clearing với ủy quyền gốc, kiểm tra chênh lệch theo quy tắc và giải phóng phần hold dư.

### 13.4. Giao dịch định kỳ merchant

Thanh toán định kỳ hàng tháng cho cùng merchant có thể cùng số tiền nhưng mỗi kỳ là một giao dịch mới. Mã giao dịch và kỳ thanh toán riêng giúp phân biệt kỳ tháng này với retry của kỳ trước. Nếu merchant gửi lại bản tin của kỳ cũ, không tạo giao dịch mới.

## 14. Đối soát và xử lý ngoại lệ

### 14.1. Các dữ liệu cần liên kết

Đối soát quan hệ thẻ-tài khoản cần liên kết:

- Hồ sơ khách hàng/chủ tài khoản và người sử dụng thẻ.
- Hồ sơ thẻ, loại thẻ, trạng thái và ngày hiệu lực.
- Quan hệ thẻ chính/phụ và phạm vi ủy quyền.
- Liên kết tài khoản nguồn/tài khoản trả nợ, ngày bắt đầu/kết thúc hiệu lực.
- Hạn mức tổng, hạn mức thẻ, hạn mức phụ và hạn mức còn lại.
- Token/thiết bị liên quan nếu giao dịch dùng thẻ số.
- Mã ủy quyền, mã clearing, mã merchant, số tiền và loại tiền.
- Hold, bút toán ghi Nợ/Có, phí, tỷ giá và ngày giá trị.
- Lịch sử khóa/mở thẻ, thay đổi tài khoản và phê duyệt.

### 14.2. Tình huống lệch thường gặp

| Tình huống | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Thẻ active nhưng tài khoản bị khóa ghi Nợ | Thẻ hợp lệ, nguồn tiền không hợp lệ | Từ chối giao dịch ghi Nợ; kiểm tra phạm vi hạn chế tài khoản |
| Thẻ bị khóa nhưng clearing đến muộn | Có ủy quyền trước thời điểm khóa | Đối chiếu mã/giờ ủy quyền và clearing; xử lý giao dịch gốc theo quy tắc |
| Hai thẻ cùng dùng tài khoản, tổng hold vượt khả dụng | Nhiều giao dịch đồng thời | Kiểm tra số dư chung nhất quán; không chấp nhận vượt nguồn tiền |
| Thẻ phụ bị ghi Nợ sai tài khoản | Liên kết không đúng hiệu lực | Tra cứu lịch sử liên kết và bút toán; điều chỉnh theo quy trình |
| Đổi tài khoản nhưng giao dịch cũ bị ghi Nợ tài khoản mới | Mốc hiệu lực liên kết sai | Đối chiếu thời điểm ủy quyền; sửa nguồn hạch toán nếu có căn cứ |
| Thẻ tín dụng bị ghi Nợ tài khoản thanh toán ngay khi mua hàng | Nhầm nguồn tín dụng với nguồn trả nợ | Kiểm tra loại sản phẩm và bút toán; điều chỉnh phân loại nếu sai |
| Thẻ phụ dùng vượt hạn mức riêng | Hạn mức tổng còn nhưng hạn mức phụ hết | Từ chối theo giới hạn thẻ phụ |
| Cùng mã giao dịch xuất hiện hai lần | Retry/bản tin lặp | Chỉ một hold/ghi Nợ/dư nợ; phản hồi theo giao dịch gốc |
| Hai mã giao dịch riêng cùng số tiền/merchant | Có thể là hai lần mua độc lập | Đối chiếu xác thực và mã tham chiếu; không tự gộp |
| Token bị khóa nhưng giao dịch clearing đến sau | Ủy quyền trước khi khóa token | Tra cứu thời điểm và trạng thái token; xử lý theo quy tắc |
| Tài khoản trả nợ thẻ tín dụng đóng | Trích nợ tự động thất bại | Dừng lệnh từ tài khoản đóng; thông báo phương thức thanh toán khác |
| Thẻ thay thế nhưng giao dịch định kỳ tiếp tục dùng thẻ cũ | Cập nhật thông tin merchant/token chưa hoàn tất | Kiểm tra dịch vụ cập nhật thẻ và quy tắc giao dịch định kỳ |

### 14.3. Đối soát cuối ngày

Cuối ngày, ngân hàng đối chiếu số giao dịch thẻ theo từng mã ủy quyền/clearing với hold và bút toán trên tài khoản hoặc tài khoản thẻ. Tổng hold còn hiệu lực phải khớp các giao dịch chưa clearing/hết hạn. Tổng ghi Nợ thẻ ghi nợ phải khớp tài khoản nguồn; giao dịch thẻ tín dụng phải khớp dư nợ/hạn mức; thẻ trả trước phải khớp số dư trả trước.

Đối chiếu thêm các thay đổi liên kết có hiệu lực trong ngày: thẻ đổi tài khoản, thẻ phụ bị khóa, tài khoản bị đóng, token bị vô hiệu và thẻ được thay thế. Giao dịch phát sinh trước thay đổi phải được đối chiếu theo liên kết có hiệu lực tại thời điểm ủy quyền.

### 14.4. Giao dịch chưa rõ kết quả

Timeout khi gửi/nhận bản tin thẻ không chứng minh giao dịch thất bại. Tra cứu mã ủy quyền, mã giao dịch, hold và clearing trước khi retry hoặc thông báo khách hàng. Nếu đã ghi Nợ hoặc tăng dư nợ thẻ, không xử lý như giao dịch mới. Nếu chưa rõ giao dịch đã được chấp thuận hay chưa, đưa vào hàng đợi đối soát và cập nhật trạng thái theo bằng chứng.

## 15. Yêu cầu khi tải giao dịch cao

### 15.1. Độ trễ theo từng mốc

Đo riêng:

- Thời gian tra cứu trạng thái thẻ và người sử dụng.
- Thời gian xác định tài khoản nguồn/tài khoản thẻ có hiệu lực.
- Thời gian kiểm tra số dư khả dụng, hold, hạn mức và trạng thái tài khoản.
- Thời gian cấp phép giao dịch và tạo hold.
- Thời gian nhận clearing, ghi sổ và giải phóng hold.
- Thời gian đồng bộ số dư, dư nợ, hạn mức và thông báo khách hàng.
- Thời gian xử lý giao dịch đảo, tranh chấp và giao dịch chưa rõ kết quả.

Chỉ tiêu thông lượng đỉnh, độ trễ p95/p99, tỷ lệ timeout, tỷ lệ giao dịch bị từ chối do thiếu số dư và tuổi hold chưa clearing phải được xác định theo kênh/loại thẻ. Không dùng một ngưỡng chung cho ATM, POS, thương mại điện tử và giao dịch token.

### 15.2. Tính đúng số dư khi nhiều thẻ cùng liên kết

Khi nhiều thẻ hoặc token cùng sử dụng một tài khoản, mọi hold và ghi Nợ phải được tính trên cùng số dư khả dụng. Không để mỗi thẻ thấy toàn bộ số dư ban đầu và cùng tiêu dùng vượt số tiền. Hạn mức riêng của từng thẻ phải được kiểm tra đồng thời với hạn mức tổng/tài khoản.

### 15.3. Tính đúng khi thay đổi liên kết đồng thời giao dịch

Nếu khách hàng đổi tài khoản liên kết đúng lúc giao dịch mới đến, ngân hàng cần xác định thứ tự hiệu lực. Giao dịch đã được chấp thuận trước thời điểm thay đổi dùng nguồn cũ; giao dịch sau thời điểm hiệu lực dùng nguồn mới nếu đủ điều kiện. Không để một giao dịch ghi Nợ cả hai tài khoản hoặc bị chuyển nguồn sau khi đã được chấp thuận.

### 15.4. Chống ghi nhận trùng

Một mã giao dịch/ủy quyền chỉ được tạo một hold và một kết quả hạch toán theo quy tắc. Retry cùng mã không tiêu thụ hạn mức hoặc ghi Nợ lần hai. Hai mã giao dịch độc lập phải được xử lý riêng dù có cùng số tiền, merchant và thẻ. Clearing điều chỉnh số tiền phải liên kết giao dịch gốc, không tạo một giao dịch mua hàng mới nếu chỉ là điều chỉnh hợp lệ.

### 15.5. Đối soát khi có độ trễ hoặc mất phản hồi

Nếu hệ thống cấp phép đã chấp thuận nhưng kênh không nhận phản hồi, tra cứu mã gốc và trạng thái hold. Nếu clearing đến trước khi giao diện đồng bộ, cập nhật trạng thái của giao dịch gốc. Nếu clearing bị gửi lại, không ghi sổ hai lần. Mọi khoản chưa rõ phải có mã giao dịch, số tiền, thẻ, tài khoản nguồn, thời điểm và người phụ trách.

## 16. Hồ sơ và dấu vết kiểm toán

Hồ sơ cần đủ để tái dựng ai được sử dụng thẻ, thẻ đã liên kết với tài khoản nào tại thời điểm giao dịch và giao dịch tác động đến số dư/hạn mức ra sao. Tối thiểu lưu:

| Nhóm dữ liệu | Nội dung |
|---|---|
| Chủ thể | Chủ tài khoản, chủ thẻ chính/phụ, người sử dụng, người đại diện và vai trò |
| Ủy quyền | Căn cứ cấp thẻ, phạm vi sử dụng, thời hạn, người phê duyệt và ngày hiệu lực |
| Thẻ | Mã thẻ nội bộ, loại thẻ, PAN/token được che theo chính sách, ngày phát hành/hết hạn và trạng thái |
| Tài khoản | Mã tài khoản, chủ sở hữu, loại tiền, trạng thái, số dư và quyền ghi Nợ/ghi Có |
| Liên kết | Thẻ-tài khoản, tài khoản trả nợ, nguồn dự phòng, ngày bắt đầu/kết thúc và lịch sử thay đổi |
| Hạn mức | Hạn mức tổng, hạn mức từng thẻ, hạn mức phụ, hạn mức giao dịch/ngày và số đã sử dụng |
| Giao dịch | Mã ủy quyền, mã clearing, merchant, số tiền, loại tiền, kênh, ngày giá trị và trạng thái |
| Hạch toán | Hold, bút toán Nợ/Có, dư nợ thẻ, phí, tỷ giá và số dư trước/sau |
| Token | Mã token, thiết bị, trạng thái, thẻ gốc và thời điểm khóa/mở |
| Thay đổi | Khóa/mở, đổi tài khoản, thay thẻ, đổi hạn mức, người thực hiện và phê duyệt |
| Đối soát | Kết quả clearing/settlement, điều chỉnh, tranh chấp, đảo/hoàn và người xử lý |

Không lưu PAN đầy đủ, mã bảo mật hoặc dữ liệu xác thực nhạy cảm trong hồ sơ nghiệp vụ/log ngoài phạm vi được phép. Lưu định danh đã che/mã nội bộ và kiểm soát quyền truy cập. Khi thay đổi liên kết, giữ lịch sử trước/sau thay vì ghi đè làm mất nguồn tiền tại thời điểm giao dịch.

## 17. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau xác nhận quan hệ chủ thẻ-thẻ-tài khoản được xác định đúng và tác động tài chính phản ánh đúng loại thẻ. Hạn mức, quyền cấp thẻ phụ, phí, trạng thái và thời gian xử lý phải theo sản phẩm/hợp đồng đã phê duyệt.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-CARD-REL-01 | Cá nhân phát hành thẻ ghi nợ trên tài khoản đứng tên mình | Lưu chủ thẻ, chủ tài khoản và liên kết thẻ-tài khoản đúng; giao dịch ghi Nợ đúng tài khoản |
| BANK-CARD-REL-02 | Người yêu cầu không phải chủ tài khoản và không có ủy quyền | Từ chối phát hành/liên kết thẻ ghi nợ |
| BANK-CARD-REL-03 | Chủ tài khoản cấp thẻ phụ cho người sử dụng khác | Lưu chủ thẻ chính, người sử dụng phụ, phạm vi quyền và hạn mức phụ |
| BANK-CARD-REL-04 | Thẻ phụ giao dịch trên tài khoản của chủ thẻ chính | Ghi nhận đúng tài khoản nguồn; không chuyển quyền sở hữu tài khoản cho người sử dụng phụ |
| BANK-CARD-REL-05 | Tài khoản doanh nghiệp cấp thẻ cho nhân viên | Doanh nghiệp/người đại diện có quyền phê duyệt; nhân viên chỉ sử dụng trong phạm vi được cấp |
| BANK-CARD-REL-06 | Tài khoản đồng sở hữu có yêu cầu nhiều chữ ký | Cấp thẻ và thay đổi quyền theo đúng thỏa thuận đồng sở hữu |
| BANK-CARD-REL-07 | Một tài khoản liên kết hai thẻ ghi nợ | Hai thẻ cùng kiểm tra trên số dư chung; không có hai bản số dư độc lập |
| BANK-CARD-REL-08 | Một khách hàng có thẻ ghi nợ và thẻ tín dụng | Giao dịch ghi nợ tài khoản thanh toán và giao dịch tín dụng tác động đúng nguồn tương ứng |
| BANK-CARD-REL-09 | Thẻ ghi nợ mua hàng 2.000.000 VND, tài khoản có 20.000.000 VND | Hold làm khả dụng còn 18.000.000; clearing ghi Nợ đúng một lần và giải phóng hold |
| BANK-CARD-REL-10 | Thẻ tín dụng hạn mức 50.000.000 VND, dư nợ 10.000.000 VND, mua hàng 5.000.000 VND | Hạn mức khả dụng giảm còn 35.000.000 VND trong thời gian hold; tài khoản thanh toán chưa bị ghi Nợ do giao dịch mua hàng |
| BANK-CARD-REL-11 | Thẻ trả trước có số dư 3.000.000 VND, mua hàng 500.000 VND | Hold/ghi Nợ giảm số dư trả trước; không ghi Nợ tài khoản nạp tiền lần hai |
| BANK-CARD-REL-12 | Thẻ chính và thẻ phụ dùng chung hạn mức tín dụng | Tổng giao dịch không vượt hạn mức chung và hạn mức riêng của từng thẻ |
| BANK-CARD-REL-13 | Hạn mức phụ còn nhưng hạn mức chung đã hết | Từ chối giao dịch do không đủ hạn mức chung |
| BANK-CARD-REL-14 | Hạn mức chung còn nhưng hạn mức riêng thẻ phụ đã hết | Từ chối giao dịch thẻ phụ theo hạn mức riêng |
| BANK-CARD-REL-15 | Thẻ active nhưng tài khoản nguồn bị khóa ghi Nợ | Từ chối giao dịch ghi Nợ từ tài khoản bị hạn chế |
| BANK-CARD-REL-16 | Thẻ bị khóa nhưng tài khoản vẫn hoạt động | Từ chối giao dịch thẻ; tài khoản vẫn có thể dùng qua kênh khác nếu đủ điều kiện |
| BANK-CARD-REL-17 | Tài khoản bị phong tỏa một phần | Tính số dư khả dụng sau phong tỏa; không sử dụng phần bị hạn chế |
| BANK-CARD-REL-18 | Khách hàng đổi tài khoản liên kết | Xác thực quyền; lưu ngày hiệu lực và lịch sử liên kết trước/sau |
| BANK-CARD-REL-19 | Giao dịch đã hold trước khi đổi tài khoản nguồn | Giao dịch cũ tiếp tục đối chiếu với tài khoản nguồn tại thời điểm ủy quyền |
| BANK-CARD-REL-20 | Đổi tài khoản trả nợ thẻ tín dụng khi lệnh trích nợ kỳ hiện tại đã tạo | Không ghi Nợ cả tài khoản cũ và mới cho cùng khoản; áp dụng ngày hiệu lực rõ ràng |
| BANK-CARD-REL-21 | Tài khoản ghi nợ liên kết bị đóng | Chặn giao dịch thẻ ghi nợ từ tài khoản đó; không tự chuyển sang tài khoản khác |
| BANK-CARD-REL-22 | Tài khoản thanh toán trả nợ bị đóng nhưng thẻ tín dụng còn dư nợ | Dừng trích nợ từ tài khoản đóng; tiếp tục quản lý dư nợ và thông báo phương thức khác |
| BANK-CARD-REL-23 | Chủ thẻ báo mất thẻ sau khi giao dịch đã được ủy quyền | Khóa thẻ cho giao dịch mới; xử lý clearing của giao dịch gốc theo mã và thời điểm |
| BANK-CARD-REL-24 | Thẻ phụ bị mất | Khóa đúng thẻ phụ/token liên quan; không khóa thẻ chính/tài khoản nếu không có căn cứ |
| BANK-CARD-REL-25 | Token trên một thiết bị bị khóa | Token đó bị vô hiệu; thẻ vật lý/token khác theo trạng thái và chính sách riêng |
| BANK-CARD-REL-26 | Thẻ gốc bị khóa toàn bộ | Các token liên quan được xử lý theo quy tắc; giao dịch đã ủy quyền vẫn được đối soát |
| BANK-CARD-REL-27 | Thẻ mới thay thế thẻ cũ | Lưu quan hệ thẻ cũ-mới, tài khoản liên kết và trạng thái token; thẻ cũ không tiếp tục giao dịch trái phép |
| BANK-CARD-REL-28 | Clearing đến sau khi thẻ bị khóa nhưng có mã ủy quyền trước đó | Liên kết clearing với giao dịch gốc; không tạo giao dịch mới hoặc bỏ qua nghĩa vụ |
| BANK-CARD-REL-29 | Hai thẻ cùng tài khoản đồng thời giao dịch tổng vượt số dư | Không chấp nhận tổng hold/ghi Nợ vượt số dư khả dụng và hạn mức hợp lệ |
| BANK-CARD-REL-30 | Cùng mã giao dịch thẻ được gửi lại do timeout | Trả trạng thái gốc; không hold/ghi Nợ/tăng dư nợ lần hai |
| BANK-CARD-REL-31 | Hai mã giao dịch riêng cùng số tiền và merchant | Xử lý độc lập nếu có hai chỉ thị/ủy quyền hợp lệ; không tự gộp |
| BANK-CARD-REL-32 | Clearing có số tiền khác hold do điều chỉnh hợp lệ | Liên kết với ủy quyền gốc; ghi nhận chênh lệch theo quy tắc và giải phóng hold dư |
| BANK-CARD-REL-33 | Thẻ phụ bị thu hồi quyền sử dụng | Khóa thẻ theo ngày hiệu lực; giao dịch đã phát sinh trước đó tiếp tục được đối soát |
| BANK-CARD-REL-34 | Đối soát cuối ngày quan hệ thẻ-tài khoản | Khớp chủ thể, liên kết hiệu lực, hold, bút toán, dư nợ, hạn mức và clearing |
| BANK-CARD-REL-35 | Tải giao dịch đạt đỉnh đã thống nhất trên nhiều thẻ cùng tài khoản | Đạt p95/p99; không vượt số dư/hạn mức, không ghi nhận trùng và không gán sai tài khoản nguồn |
| BANK-CARD-REL-36 | Tra cứu lịch sử thẻ đã đổi tài khoản hoặc thay thế | Tái dựng được chủ thể, thẻ, nguồn tiền và trạng thái có hiệu lực tại thời điểm từng giao dịch |

### Ví dụ kiểm tra tổng hợp

Chủ tài khoản A có 15.000.000 VND khả dụng. A là chủ thẻ chính của quan hệ thẻ ghi nợ, cấp thẻ phụ cho người sử dụng B. Cả thẻ chính C1 và thẻ phụ C2 cùng liên kết tài khoản A; hạn mức giao dịch mỗi thẻ là 10.000.000 VND, không có hạn mức thấu chi. C1 phát sinh giao dịch 7.000.000 VND và được ngân hàng chấp thuận/đặt hold. Sau đó C2 phát sinh giao dịch độc lập 6.000.000 VND. Ứng dụng của C2 bị timeout và gửi lại cùng mã giao dịch. Trong thời gian đó, A yêu cầu khóa C2 do nghi ngờ mất thẻ. Giả định giao dịch C2 đã được chấp thuận trước khi lệnh khóa có hiệu lực.

Kết quả cần quan sát:

1. C1 và C2 là hai thẻ khác nhau nhưng cùng dùng số dư tài khoản A; B là người sử dụng thẻ phụ, không trở thành chủ sở hữu tài khoản A.
2. Sau khi C1 được giữ 7.000.000 VND, số dư khả dụng còn 8.000.000 VND. C2 có thể được chấp thuận 6.000.000 VND; sau đó khả dụng còn 2.000.000 VND. Tổng hold 13.000.000 VND không vượt 15.000.000 VND.
3. Lần gửi lại C2 cùng mã là retry; không tạo hold thứ hai hoặc ghi Nợ lần hai. Khả dụng vẫn là 2.000.000 VND trong giai đoạn cả hai hold còn hiệu lực.
4. Lệnh khóa C2 ngăn giao dịch mới sau thời điểm có hiệu lực; không tự hủy giao dịch 6.000.000 VND đã được chấp thuận trước đó.
5. Khi clearing của C1 và C2 đến, mỗi giao dịch được ghi Nợ một lần vào tài khoản A theo số tiền thực tế; hold tương ứng được chuyển hóa/giải phóng, không trừ khả dụng hai lần.
6. Nếu C2 bị khóa trước khi giao dịch thứ hai được chấp thuận, giao dịch mới phải bị từ chối; kết quả phụ thuộc thứ tự thời điểm có hiệu lực và bằng chứng ủy quyền.
7. Đối soát cuối ngày thể hiện hai mã giao dịch độc lập, một retry của C2, một tài khoản nguồn A, hai thẻ khác nhau, một lần khóa C2 và hai kết quả clearing riêng.

Khi nghiệm thu, cần kiểm tra hồ sơ chủ tài khoản/chủ thẻ chính/người sử dụng phụ, ủy quyền, liên kết thẻ-tài khoản, hạn mức từng thẻ và hạn mức tài khoản, thời điểm hold, mã giao dịch, retry, thời điểm khóa và bút toán clearing. Chỉ kiểm tra thẻ đang active hay không là chưa đủ để xác định giao dịch được phép ghi Nợ tài khoản nào và ai có quyền sử dụng tiền.
