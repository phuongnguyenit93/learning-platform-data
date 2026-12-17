# Dòng tiền đi qua ngân hàng, trung gian và ngân hàng đối tác

Một lệnh chuyển tiền liên ngân hàng đi qua nhiều bước nghiệp vụ: khách hàng lập lệnh, ngân hàng gửi kiểm tra hồ sơ và khả năng chi trả, một hoặc nhiều tổ chức trung gian định tuyến hoặc bù trừ, các ngân hàng thực hiện thanh toán giữa thành viên, rồi ngân hàng nhận ghi có cho người thụ hưởng. Các bước này có thể diễn ra gần như tức thời hoặc qua nhiều phiên xử lý tùy kênh thanh toán.

Khi phân tích một giao dịch, cần phân biệt rõ **lệnh thanh toán**, **biến động số dư tài khoản khách hàng**, **bù trừ giữa các ngân hàng**, **thanh toán liên ngân hàng** và **ghi có cho người thụ hưởng**. Một thông báo đã được tiếp nhận không nhất thiết có nghĩa tiền đã đến tài khoản đích. Ngược lại, một giao dịch đã ghi nợ khách hàng nhưng chưa nhận được phản hồi cuối cùng cũng không thể mặc định là thất bại.

Bài này đi theo vòng đời của dòng tiền, từ hồ sơ và nguồn tiền tại ngân hàng gửi đến ghi sổ, xử lý ngoại lệ và đối soát cuối ngày.

## 1. Phân biệt lệnh, ghi sổ, bù trừ và thanh toán

Các khái niệm sau liên quan với nhau nhưng đại diện cho những sự kiện khác nhau.

| Khái niệm | Ý nghĩa nghiệp vụ | Bằng chứng thường dùng |
|---|---|---|
| Lệnh thanh toán | Yêu cầu có thẩm quyền của khách hàng hoặc người được ủy quyền, chỉ định tài khoản nguồn, người nhận, số tiền và các điều kiện liên quan. | Mã lệnh, thời điểm tạo, kênh, dữ liệu người nhận, bằng chứng xác thực và phê duyệt. |
| Ghi nợ tài khoản nguồn | Ngân hàng ghi nhận giảm nghĩa vụ tiền gửi phải trả cho khách hàng. Tùy kênh, ngân hàng có thể giữ tiền trước rồi mới ghi nợ chính thức. | Bút toán sổ cái, mã giao dịch, số dư trước và sau, ngày hạch toán. |
| Định tuyến | Chọn mạng thanh toán, ngân hàng đối tác hoặc ngân hàng đại lý để chuyển thông điệp và xử lý giao dịch. | Mã tuyến, mã thành viên, mã tham chiếu của mạng. |
| Bù trừ (clearing) | Đối chiếu và xác định nghĩa vụ phải thu, phải trả giữa các thành viên. Một hệ thống có thể bù trừ từng giao dịch hoặc tổng hợp theo phiên. | Báo cáo bù trừ, danh sách giao dịch, vị thế phải thu/phải trả. |
| Thanh toán liên ngân hàng (settlement) | Hoàn tất nghĩa vụ tiền giữa các ngân hàng thông qua tài khoản thanh toán hoặc cơ chế thanh toán được quy định. | Sao kê tài khoản thanh toán, xác nhận quyết toán, mã phiên thanh toán. |
| Ghi có người thụ hưởng | Ngân hàng nhận ghi tăng nghĩa vụ tiền gửi đối với tài khoản người nhận. | Bút toán ghi có, mã giao dịch nhận, thông báo hoặc sao kê người thụ hưởng. |

Một trung gian có thể chỉ chuyển tiếp thông điệp, có thể vận hành cơ chế bù trừ, hoặc có thể tham gia thanh toán. Không được mặc định mọi trung gian đều nắm giữ tiền của khách hàng. Cũng không được xem trạng thái “đã nhận lệnh” của mạng thanh toán là bằng chứng duy nhất cho việc người thụ hưởng đã được ghi có.

Trong hồ sơ nghiệp vụ, nên lưu riêng các mốc: ngân hàng gửi chấp nhận lệnh, ngân hàng gửi ghi nợ hoặc giữ tiền, mạng tiếp nhận, giao dịch được bù trừ, nghĩa vụ được thanh toán, ngân hàng nhận ghi có và kết quả cuối cùng được thông báo. Các mốc này giúp giải thích vì sao số dư khách hàng đã thay đổi trong khi giao dịch liên ngân hàng vẫn đang chờ xử lý.

## 2. Hồ sơ quyết định giao dịch có được phép và có thể thực hiện hay không

Dòng tiền chỉ được đi tiếp khi ngân hàng xác định đúng chủ thể, tài khoản, quyền giao dịch, nguồn tiền và điều kiện sản phẩm. Các hồ sơ quan trọng gồm:

| Hồ sơ | Thông tin cần kiểm tra | Tác động đến giao dịch |
|---|---|---|
| Hồ sơ khách hàng | Chủ thể, trạng thái định danh, phân khúc, tình trạng hoạt động, hạn chế hoặc cảnh báo áp dụng. | Xác định khách hàng có được sử dụng dịch vụ và có cần kiểm tra bổ sung hay không. |
| Hồ sơ tài khoản | Chủ tài khoản, đồng chủ tài khoản nếu có, loại tài khoản, đồng tiền, trạng thái, quyền ghi nợ/ghi có, phong tỏa và tài khoản liên kết. | Xác định tài khoản nguồn hoặc đích có hợp lệ cho loại giao dịch này hay không. |
| Điều khoản sản phẩm | Số dư tối thiểu, phí, lãi, hạn mức thấu chi, kỳ hạn tiền gửi, điều kiện rút trước hạn và các giới hạn sản phẩm. | Xác định cách tính số dư khả dụng, phí và quyền sử dụng tiền. |
| Hồ sơ người đại diện và chữ ký | Người được ủy quyền, phạm vi ủy quyền, thời hạn, số lượng chữ ký bắt buộc và quy tắc đồng phê duyệt. | Xác định lệnh có đủ thẩm quyền hay phải chờ người khác phê duyệt. |
| Hồ sơ hạn mức | Hạn mức mỗi giao dịch, hạn mức ngày, hạn mức theo kênh, người thụ hưởng, loại giao dịch và hạn mức tín dụng liên quan. | Quyết định giao dịch được chấp nhận, cần phê duyệt thêm hay bị từ chối. |
| Hồ sơ lệnh thanh toán | Mã lệnh duy nhất, tài khoản nguồn, ngân hàng và tài khoản nhận, số tiền, đồng tiền, nội dung, phí, thời điểm và mã tham chiếu đầu-cuối. | Là căn cứ xuyên suốt để truy vết, chống ghi nợ trùng và đối soát. |
| Hồ sơ bút toán | Mã giao dịch, tài khoản kế toán, bên Nợ/Có, số tiền, đồng tiền, ngày giá trị, ngày hạch toán và liên kết đảo bút toán. | Chứng minh số dư đã biến động như thế nào. |
| Hồ sơ trung gian và thanh toán | Mã mạng, mã ngân hàng thành viên, mã phiên, trạng thái bù trừ, số tiền thanh toán và phí bị khấu trừ. | Đối chiếu kết quả của ngân hàng với tổ chức trung gian và ngân hàng đối tác. |

Kiểm tra thẩm quyền phải xét cả người ra lệnh lẫn tài khoản được sử dụng. Ví dụ, một nhân viên doanh nghiệp có thể được quyền lập lệnh nhưng chỉ giám đốc hoặc hai người đồng ký mới được quyền phê duyệt. Lệnh đã được nhập đủ thông tin vẫn chưa phải là lệnh được phép thực hiện nếu thiếu chữ ký theo hồ sơ ủy quyền.

Các kiểm tra tuân thủ, phòng chống gian lận, cấm vận hoặc quy định pháp luật được áp dụng theo khách hàng, sản phẩm, kênh và tuyến thanh toán. Kết quả kiểm tra có thể khiến giao dịch bị từ chối, tạm giữ để xác minh hoặc yêu cầu phê duyệt theo chính sách. Không nên gom các kết quả này thành một trạng thái “lỗi hệ thống”, vì mỗi trường hợp có cách xử lý và bằng chứng khác nhau.

## 3. Nguồn tiền, số dư và hạn mức trước khi chuyển

### 3.1. Phân biệt số dư sổ cái và số dư khả dụng

**Số dư sổ cái** phản ánh các bút toán đã được ghi nhận trên tài khoản. **Số dư khả dụng** phản ánh số tiền khách hàng có thể sử dụng tại thời điểm kiểm tra, sau khi tính các khoản giữ chỗ, phong tỏa và hạn mức được phép sử dụng.

Một cách biểu diễn khái quát là:

Số dư khả dụng = Số dư sổ cái - Tiền đang giữ chỗ - Tiền bị phong tỏa - Các khoản ghi nợ đã cam kết chưa nằm trong khoản giữ chỗ + Hạn mức thấu chi được phép sử dụng.

Chỉ trừ riêng khoản ghi nợ cam kết nếu khoản đó chưa được tính trong tiền giữ chỗ hoặc tiền phong tỏa; nếu không, cùng một nghĩa vụ sẽ bị trừ hai lần.

Công thức thực tế phụ thuộc sản phẩm và chính sách của ngân hàng. Một khoản tiền vào đang chờ xác nhận có thể chưa được tính vào số dư khả dụng. Một khoản tiền gửi có kỳ hạn đang bị cầm cố cũng không thể được xem là tiền tự do để chuyển đi, dù vẫn hiển thị trong tổng tài sản hoặc số dư của khách hàng.

Khi ngân hàng giữ chỗ tiền cho lệnh chuyển, số dư khả dụng giảm nhưng số dư sổ cái có thể chưa đổi. Khi lệnh được hạch toán ghi nợ, số dư sổ cái mới giảm. Hồ sơ phải phân biệt hai thời điểm này để tránh giải thích nhầm rằng tiền đã bị trừ chính thức khi mới chỉ bị giữ chỗ.

### 3.2. Tiền gửi và tiền gửi có kỳ hạn

Khi mở tài khoản, ngân hàng xác định chủ tài khoản, đồng tiền, loại sản phẩm, điều kiện ghi nợ/ghi có, phí, lãi và các hạn chế. Những điều kiện này tiếp tục chi phối các giao dịch sau đó.

Ví dụ về bút toán minh họa:

| Nghiệp vụ | Bên Nợ | Bên Có | Ý nghĩa |
|---|---|---|---|
| Khách hàng nộp tiền mặt vào tài khoản thanh toán | Tiền mặt tại quỹ hoặc tài sản nhận tiền | Nghĩa vụ tiền gửi phải trả khách hàng | Ngân hàng nhận tiền và tăng nghĩa vụ tiền gửi. |
| Đáo hạn tiền gửi có kỳ hạn sang tài khoản thanh toán | Nghĩa vụ tiền gửi có kỳ hạn | Nghĩa vụ tiền gửi thanh toán | Tiền chuyển từ sản phẩm bị ràng buộc kỳ hạn sang tài khoản có thể sử dụng theo điều kiện mới. |
| Trả lãi tiền gửi vào tài khoản | Chi phí lãi hoặc khoản phải trả lãi | Nghĩa vụ tiền gửi khách hàng | Số dư khách hàng tăng theo điều kiện hợp đồng. |

Nếu tiền gửi có kỳ hạn chưa đến ngày đáo hạn, lệnh rút hoặc chuyển tiền phải tuân theo quy tắc rút trước hạn, quyền tất toán, mức lãi áp dụng và phí/phạt nếu có. Nếu khoản tiền gửi đang được cầm cố bảo đảm khoản vay, ngân hàng phải kiểm tra tình trạng bảo đảm trước khi cho phép rút hoặc giải tỏa.

### 3.3. Tín dụng và hạn mức

Hạn mức tín dụng được quản lý theo hợp đồng và sản phẩm. Với một hạn mức có thể giải ngân nhiều lần, phần còn có thể sử dụng thường phụ thuộc hạn mức được duyệt, dư nợ đã sử dụng, khoản giải ngân đã cam kết và các điều kiện bảo đảm. Cách tính chính xác phải theo hợp đồng tín dụng; không nên đồng nhất hạn mức tín dụng với số dư tiền gửi.

Ví dụ bút toán minh họa:

| Nghiệp vụ | Bên Nợ | Bên Có | Tác động |
|---|---|---|---|
| Giải ngân khoản vay vào tài khoản khách hàng | Khoản cho vay phải thu | Nghĩa vụ tiền gửi khách hàng | Dư nợ cho vay tăng, số dư tiền gửi tăng. |
| Thu nợ gốc từ tài khoản thanh toán | Nghĩa vụ tiền gửi khách hàng | Khoản cho vay phải thu | Số dư tiền gửi giảm, dư nợ gốc giảm. |
| Thu lãi và phí | Nghĩa vụ tiền gửi khách hàng | Khoản phải thu lãi/thu nhập lãi và khoản phải thu phí/thu nhập phí | Số dư tiền gửi giảm theo số tiền thực thu. |

Nếu khách hàng dùng tiền vay để chuyển cho đối tác, ngân hàng phải kiểm tra điều kiện giải ngân và mục đích sử dụng vốn theo hợp đồng trước khi cho phép dòng tiền đi tiếp. Việc tài khoản có đủ số dư không tự động thay thế yêu cầu kiểm soát khoản vay hoặc hạn mức.

## 4. Vòng đời một lệnh chuyển tiền liên ngân hàng

Luồng sau mô tả một giao dịch thông thường. Tên trạng thái và thứ tự chi tiết có thể khác theo mạng thanh toán, đồng tiền và thỏa thuận giữa các thành viên.

~~~mermaid
sequenceDiagram
    participant KH as Khách hàng gửi
    participant A as Ngân hàng A
    participant TG as Trung gian / mạng thanh toán
    participant HT as Hệ thống thanh toán
    participant B as Ngân hàng B
    participant NG as Người thụ hưởng

    KH->>A: Lập lệnh và xác thực
    A->>A: Kiểm tra hồ sơ, thẩm quyền, hạn mức, số dư
    A->>A: Giữ chỗ hoặc ghi nợ theo quy tắc kênh
    A->>TG: Gửi thông điệp thanh toán
    TG->>B: Định tuyến và chuyển lệnh
    TG->>HT: Chuyển nghĩa vụ bù trừ / thanh toán
    HT-->>A: Kết quả thanh toán vị thế
    HT-->>B: Kết quả thanh toán vị thế
    B->>B: Kiểm tra tài khoản nhận và ghi có
    B->>NG: Thông báo tiền vào
    B-->>TG: Phản hồi kết quả xử lý
    TG-->>A: Chuyển trạng thái hoặc báo cáo
    A-->>KH: Cập nhật kết quả giao dịch
~~~

Sơ đồ là mô hình khái quát. Trong một số mạng, trung gian và hệ thống thanh toán là cùng một tổ chức; trong một số tuyến, ngân hàng đại lý đảm nhiệm một phần việc định tuyến và thanh toán. Thứ tự bù trừ, thanh toán và ghi có cũng phụ thuộc quy tắc của từng mạng.

### Bước 1: Khách hàng lập lệnh

Lệnh phải chỉ rõ tối thiểu tài khoản nguồn, người thụ hưởng, ngân hàng nhận, số tiền, đồng tiền và nội dung hoặc mục đích theo yêu cầu của kênh. Ngân hàng lưu mã lệnh duy nhất, thời điểm nhận, kênh khởi tạo, dữ liệu xác thực và các bước phê duyệt.

Nếu lệnh do doanh nghiệp tạo, hồ sơ phải cho biết người lập, người duyệt, số lượng chữ ký và trạng thái phê duyệt. Nếu lệnh được tạo qua ứng dụng, bằng chứng xác thực phải gắn với chính lệnh và nội dung mà khách hàng đã xác nhận.

### Bước 2: Ngân hàng A kiểm tra điều kiện

Ngân hàng gửi kiểm tra:

- Khách hàng và tài khoản nguồn đang ở trạng thái cho phép giao dịch.
- Người lập và người duyệt có đủ thẩm quyền.
- Tài khoản được phép ghi nợ cho loại giao dịch và đồng tiền này.
- Số dư khả dụng đủ cho tiền chuyển và phí mà người gửi phải chịu.
- Hạn mức mỗi giao dịch, hạn mức tích lũy trong ngày, hạn mức kênh và hạn mức người thụ hưởng còn hiệu lực.
- Dữ liệu ngân hàng nhận và tài khoản thụ hưởng đúng định dạng, đủ trường bắt buộc.
- Các kiểm tra tuân thủ và rủi ro theo chính sách đã hoàn tất hoặc có quyết định xử lý.

Kết quả có thể là chấp nhận, từ chối, hoặc chờ phê duyệt/xác minh. Nếu thiếu thẩm quyền hoặc vượt hạn mức, ngân hàng phải chỉ rõ điều kiện chưa đạt để người dùng biết cần bổ sung phê duyệt hay không thể tiếp tục.

### Bước 3: Giữ chỗ hoặc ghi nợ

Ngân hàng áp dụng quy tắc theo kênh:

- **Giữ chỗ trước:** số dư khả dụng giảm ngay để ngăn khách hàng sử dụng cùng một khoản tiền cho lệnh khác. Số dư sổ cái chỉ thay đổi khi ngân hàng ghi bút toán chính thức.
- **Ghi nợ khi chấp nhận:** ngân hàng ghi nợ tài khoản khách hàng và ghi nhận khoản phải trả thanh toán hoặc tài khoản trung gian tương ứng.
- **Ghi nợ sau khi có kết quả:** chỉ áp dụng nếu quy tắc sản phẩm/kênh cho phép và ngân hàng có cơ chế bảo đảm tiền không bị sử dụng vượt quá khả năng chi trả.

Dù chọn cách nào, ngân hàng phải xác định rõ thời điểm tiền bị khóa, thời điểm ghi nợ chính thức, điều kiện giải tỏa và cách xử lý nếu không nhận được phản hồi. Không được để một lệnh đang chờ khiến cùng một khoản tiền được chi tiêu cho lệnh khác.

### Bước 4: Định tuyến và bù trừ

Ngân hàng gửi thông điệp đến mạng hoặc trung gian theo tuyến phù hợp. Thông điệp cần giữ được mã tham chiếu để các bên có thể truy vết cùng một giao dịch. Trung gian có thể kiểm tra cấu trúc, tư cách thành viên, tuyến, thời hạn nhận lệnh và điều kiện nghiệp vụ của mạng.

Tùy cơ chế:

- Bù trừ từng giao dịch xác định nghĩa vụ tương ứng với từng lệnh.
- Bù trừ ròng tổng hợp các khoản phải thu và phải trả trong một phiên, rồi xác định vị thế ròng của mỗi thành viên.
- Tuyến qua ngân hàng đại lý có thể cần ghi nhận tài khoản nostro/vostro, phí đại lý, ngày giá trị và các khoản chuyển đổi ngoại tệ.

Báo cáo bù trừ cần được liên kết với lệnh gốc. Tổng số tiền của báo cáo phải giải thích được từ các giao dịch thành phần và các khoản điều chỉnh được phép.

### Bước 5: Thanh toán giữa các ngân hàng

Thanh toán liên ngân hàng hoàn tất nghĩa vụ giữa các thành viên thông qua tài khoản thanh toán hoặc cơ chế do hệ thống quy định. Với thanh toán gộp, từng giao dịch hoặc từng lệnh thanh toán được xử lý riêng theo quy tắc của hệ thống. Với thanh toán ròng, hệ thống xác định vị thế ròng cho một phiên trước khi quyết toán.

Cần phân biệt trạng thái của từng lệnh với trạng thái của phiên thanh toán. Một lệnh có thể đã được chấp nhận và bù trừ nhưng phiên thanh toán còn chờ. Ngân hàng không nên thông báo “đã hoàn tất” cho khách hàng nếu quy tắc của kênh yêu cầu phải có bằng chứng thanh toán hoặc ghi có ở bước sau.

### Bước 6: Ngân hàng B ghi có người thụ hưởng

Ngân hàng nhận kiểm tra tài khoản thụ hưởng có tồn tại, đang hoạt động và có thể nhận tiền hay không; đồng thời áp dụng các kiểm tra tuân thủ và quy tắc ghi có của mình. Nếu hợp lệ, ngân hàng B ghi có tài khoản người thụ hưởng và phát sinh nghĩa vụ tiền gửi tương ứng.

Nếu tài khoản đóng, sai thông tin, bị hạn chế hoặc không thể nhận tiền, ngân hàng B có thể từ chối hoặc trả lại giao dịch theo quy tắc mạng. Việc đã thanh toán giữa hai ngân hàng không có nghĩa ngân hàng B bắt buộc phải ghi có một tài khoản không đủ điều kiện; khi đó phải xử lý hoàn trả hoặc điều chỉnh theo quy trình của tuyến thanh toán.

### Bước 7: Trả kết quả cho khách hàng

Ngân hàng A cập nhật trạng thái dựa trên bằng chứng nhận được. Nội dung thông báo cần thể hiện đúng mức độ hoàn tất: đã tiếp nhận, đang xử lý, đã thanh toán, đã ghi có, bị từ chối hoặc đang tra soát. Không dùng một thông báo chung như “thành công” cho mọi mốc trung gian.

## 5. Vai trò của trung gian và ngân hàng đối tác

Tên gọi “trung gian” có thể bao gồm nhiều vai trò. Khi phân tích một tuyến thanh toán, cần xác định tổ chức đó thực hiện chức năng nào.

| Thành phần | Chức năng chính | Câu hỏi nghiệp vụ cần trả lời |
|---|---|---|
| Mạng chuyển mạch/thanh toán | Tiếp nhận, kiểm tra định dạng và định tuyến thông điệp giữa các thành viên. | Mã tham chiếu nào được giữ xuyên suốt? Khi nào mạng xác nhận đã nhận lệnh? |
| Tổ chức bù trừ | Tổng hợp, đối chiếu và xác định nghĩa vụ phải thu/phải trả. | Bù trừ theo giao dịch hay theo phiên? Khi nào báo cáo bù trừ được chốt? |
| Hệ thống thanh toán | Chuyển hoặc quyết toán nghĩa vụ giữa các thành viên. | Bằng chứng nào xác định nghĩa vụ đã được thanh toán? Ngày giá trị là ngày nào? |
| Ngân hàng đại lý | Cung cấp tài khoản và dịch vụ thanh toán cho ngân hàng không có kết nối trực tiếp trên tuyến đó. | Tài khoản nostro/vostro nào được sử dụng? Phí, số dư và thời hạn xử lý ra sao? |
| Ngân hàng đối tác/ngân hàng nhận | Tiếp nhận giao dịch và ghi có cho khách hàng của mình. | Khi nào tài khoản người nhận được ghi có? Trường hợp nào bị từ chối hoặc trả lại? |

Trong thanh toán qua ngân hàng đại lý, ngân hàng gửi có thể phải duy trì số dư trên tài khoản nostro tại ngân hàng đại lý. Sao kê tài khoản này là một nguồn bằng chứng quan trọng cho việc tiền đã được chuyển qua tuyến đại lý. Cần phân biệt số dư nostro của ngân hàng với số dư tiền gửi của khách hàng: hai loại số dư thuộc hai quan hệ kế toán khác nhau.

Với giao dịch khác đồng tiền, hồ sơ cần lưu đồng tiền nguồn, đồng tiền đích, tỷ giá được áp dụng, thời điểm chốt tỷ giá, số tiền quy đổi, quy tắc làm tròn và phí. Không được đối chiếu hai số tiền khác đồng tiền như thể chúng có cùng giá trị danh nghĩa. Nếu phí bị khấu trừ trên đường đi, phải chỉ ra bên thu phí, số phí và số tiền thực tế ngân hàng nhận ghi có.

## 6. Bút toán và biến động số dư trong một giao dịch mẫu

Giả sử khách hàng tại ngân hàng A chuyển 1.000.000 đồng sang ngân hàng B và chịu thêm phí chuyển tiền 5.000 đồng. Ví dụ dưới đây giả định phí được thu riêng tại ngân hàng A, giao dịch bằng cùng một đồng tiền và không có phí khác trên tuyến. Đây là cách minh họa logic kế toán; tên tài khoản sổ cái thực tế phụ thuộc hệ thống tài khoản của từng ngân hàng.

### 6.1. Ngân hàng A ghi nợ khách hàng

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Nghĩa vụ tiền gửi khách hàng gửi | 1.005.000 |  |
| Khoản phải trả thanh toán liên ngân hàng |  | 1.000.000 |
| Thu nhập phí dịch vụ |  | 5.000 |
| **Tổng** | **1.005.000** | **1.005.000** |

Nghĩa vụ tiền gửi phải trả khách hàng giảm 1.005.000 đồng. Trong đó, 1.000.000 đồng là tiền chuyển đi và 5.000 đồng là phí. Khoản phải trả thanh toán liên ngân hàng tăng 1.000.000 đồng cho đến khi nghĩa vụ được thanh toán.

Nếu ngân hàng giữ chỗ trước, việc giữ chỗ làm giảm số dư khả dụng nhưng chưa nhất thiết tạo các bút toán trên. Khi chuyển từ giữ chỗ sang ghi nợ, hệ thống phải tiêu thụ đúng khoản giữ chỗ của lệnh đó để không giảm số dư hai lần.

### 6.2. Ngân hàng A thanh toán nghĩa vụ

Khi có bằng chứng thanh toán 1.000.000 đồng qua hệ thống thanh toán:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Khoản phải trả thanh toán liên ngân hàng | 1.000.000 |  |
| Tài sản tại tài khoản thanh toán |  | 1.000.000 |

Khoản phải trả liên ngân hàng giảm. Tài sản tại tài khoản thanh toán của ngân hàng A cũng giảm tương ứng. Nếu thanh toán ròng theo phiên, bút toán có thể phản ánh vị thế ròng của ngân hàng; dữ liệu chi tiết vẫn phải liên kết được với các lệnh cấu thành vị thế đó.

### 6.3. Ngân hàng B nhận tiền và ghi có

Khi ngân hàng B nhận được tiền thanh toán và giao dịch đủ điều kiện ghi có:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Tài sản tại tài khoản thanh toán | 1.000.000 |  |
| Nghĩa vụ tiền gửi người thụ hưởng |  | 1.000.000 |

Số dư tiền gửi của người thụ hưởng tăng 1.000.000 đồng. Nếu ngân hàng B khấu trừ phí từ người nhận, phần phí phải có bút toán riêng và số tiền thực ghi có phải khớp với điều khoản phí của tuyến thanh toán.

### 6.4. Chuyển tiền nội bộ khác với chuyển tiền liên ngân hàng

Nếu cả hai tài khoản đều ở ngân hàng A, ngân hàng có thể ghi giảm nghĩa vụ tiền gửi của người gửi và ghi tăng nghĩa vụ tiền gửi của người nhận trong cùng sổ cái:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Nghĩa vụ tiền gửi người gửi | Số tiền chuyển |  |
| Nghĩa vụ tiền gửi người nhận |  | Số tiền chuyển |

Giao dịch nội bộ không cần bù trừ và thanh toán với ngân hàng khác. Tuy vậy, vẫn phải kiểm tra quyền giao dịch, số dư khả dụng, hạn mức và chống ghi nhận trùng. Việc cùng ngân hàng không làm mất yêu cầu truy vết và đối soát.

## 7. Phân biệt gửi lại một lệnh với hai lệnh hợp lệ

Đây là quy tắc cốt lõi để bảo vệ số dư khách hàng.

**Gửi lại một lệnh** xảy ra khi cùng một yêu cầu nghiệp vụ được gửi nhiều lần do người dùng bấm lại, ứng dụng thử lại sau timeout hoặc mạng truyền lại thông điệp. Các lần gửi phải được nhận diện là cùng một lệnh và chỉ tạo một giao dịch kinh tế.

**Hai lệnh hợp lệ** xảy ra khi khách hàng thực sự xác nhận hai yêu cầu độc lập. Dù cùng tài khoản nguồn, cùng người thụ hưởng, cùng số tiền và gần nhau về thời gian, hai lệnh vẫn có thể là hai giao dịch hợp lệ và được ghi nợ hai lần nếu từng lệnh đều được phép.

| Tình huống | Dấu hiệu nghiệp vụ | Cách xử lý đúng |
|---|---|---|
| Gửi lại cùng lệnh | Cùng mã lệnh hoặc khóa chống lặp, cùng nội dung nghiệp vụ và cùng bằng chứng xác nhận ban đầu. | Trả lại mã giao dịch và trạng thái của lệnh đã có; không tạo bút toán ghi nợ hoặc thông điệp thanh toán thứ hai. |
| Dùng lại mã lệnh nhưng đổi số tiền/người nhận | Khóa định danh trùng nhưng nội dung lệnh không còn khớp. | Từ chối với lỗi xung đột dữ liệu; yêu cầu tạo lệnh mới sau khi khách hàng xác nhận lại. |
| Hai lệnh riêng biệt | Hai mã lệnh khác nhau, có hai lần xác nhận/ủy quyền độc lập và mỗi lệnh đáp ứng quy tắc nghiệp vụ. | Xử lý từng lệnh; mỗi lệnh có trạng thái, bút toán và mã truy vết riêng. |
| Timeout sau khi ngân hàng đã ghi nợ nhưng chưa trả phản hồi | Ngân hàng có thể đã gửi lệnh ra ngoài nhưng ứng dụng chưa nhận được kết quả. | Giữ trạng thái chưa rõ kết quả, tra cứu bằng mã lệnh ban đầu và đối soát; không tự tạo mã mới để gửi lại cùng khoản thanh toán. |

Để nhận diện một lần gửi lại, hồ sơ lệnh cần có khóa định danh ổn định do kênh hoặc bên khởi tạo cung cấp. Khóa này phải được giữ nguyên qua các lần thử lại của cùng một yêu cầu. Phạm vi duy nhất của khóa cần được xác định, chẳng hạn theo khách hàng/kênh hoặc theo đơn vị khởi tạo. Ngân hàng lưu dấu vết nội dung lệnh gắn với khóa để phát hiện trường hợp cùng khóa nhưng thay đổi tài khoản, số tiền hoặc đồng tiền.

Nếu cùng khóa và cùng nội dung được gửi lại, hệ thống trả về kết quả hiện tại của giao dịch gốc. Nếu cùng khóa nhưng khác nội dung, hệ thống báo xung đột và không ghi nợ. Không nên dùng riêng tổ hợp tài khoản nguồn, người nhận, số tiền và thời gian gần nhau để tự động kết luận là trùng, vì khách hàng có thể hợp lệ khi thanh toán hai hóa đơn cùng giá trị cho cùng một người nhận.

Ví dụ về hai lệnh riêng biệt: tài khoản có số dư khả dụng 2.000.000 đồng, khách hàng xác nhận hai lệnh khác mã, mỗi lệnh 700.000 đồng. Nếu cả hai lệnh đều đáp ứng hạn mức và điều kiện khác, ngân hàng có thể ghi nợ tổng cộng 1.400.000 đồng. Ngược lại, nếu số dư khả dụng chỉ là 1.000.000 đồng và không có thấu chi, hai lệnh 700.000 đồng đến đồng thời phải được kiểm tra trên số dư đã cập nhật một cách nhất quán: chỉ một lệnh được phép giữ chỗ/ghi nợ, lệnh còn lại phải bị từ chối hoặc chờ theo quy tắc sản phẩm. Không được để cả hai cùng nhìn thấy số dư cũ 1.000.000 đồng rồi cùng được chấp nhận.

## 8. Trạng thái giao dịch và xử lý ngoại lệ

Tên trạng thái có thể khác nhau giữa các ngân hàng, nhưng nghiệp vụ cần phân biệt ít nhất các mốc sau:

| Trạng thái khái niệm | Ý nghĩa | Tác động số dư và hành động tiếp theo |
|---|---|---|
| Đã tiếp nhận | Ngân hàng đã nhận được yêu cầu. | Chưa khẳng định lệnh hợp lệ hoặc tiền đã bị ghi nợ. |
| Đã xác thực/được duyệt | Khách hàng và người phê duyệt đã đáp ứng yêu cầu xác thực, thẩm quyền. | Có thể tiếp tục kiểm tra số dư và hạn mức. |
| Đã giữ chỗ | Tiền được dành riêng cho lệnh. | Số dư khả dụng giảm; số dư sổ cái có thể chưa đổi. |
| Đã ghi nợ | Bút toán ghi nợ tài khoản khách hàng đã được ghi nhận. | Số dư sổ cái giảm; cần theo dõi nghĩa vụ thanh toán tiếp theo. |
| Đã gửi/được mạng tiếp nhận | Thông điệp đã được gửi hoặc mạng xác nhận nhận lệnh. | Chưa đủ để kết luận người thụ hưởng đã được ghi có. |
| Đã bù trừ | Nghĩa vụ giữa các thành viên đã được xác định theo quy tắc mạng. | Có thể vẫn chờ thanh toán. |
| Đã thanh toán | Nghĩa vụ thanh toán liên ngân hàng đã hoàn tất theo bằng chứng của hệ thống. | Cần xác định ngân hàng nhận đã ghi có hay còn bước xử lý. |
| Đã ghi có người thụ hưởng | Ngân hàng nhận xác nhận ghi có tài khoản đích. | Có thể thông báo hoàn tất theo quy tắc kênh. |
| Bị từ chối | Giao dịch không được tiếp tục. | Nếu mới giữ chỗ thì giải tỏa; nếu đã ghi nợ thì phải có bút toán hoàn/đảo phù hợp. |
| Đang tra soát/chưa rõ kết quả | Chưa có bằng chứng đủ để xác định thành công hay thất bại. | Giữ nguyên dấu vết và xử lý theo quy trình tra soát; không tự ghi nợ lần nữa. |
| Đã trả lại/đã hoàn | Tiền được trả về sau khi giao dịch bị từ chối hoặc không thể hoàn tất. | Ghi nhận bút toán hoàn trả liên kết với giao dịch gốc; xử lý phí theo quy tắc. |

### 8.1. Bị từ chối trước khi ghi nợ

Nếu ngân hàng từ chối do tài khoản không hợp lệ, thiếu thẩm quyền, vượt hạn mức hoặc không đủ số dư trước khi ghi nợ, không được tạo bút toán ghi nợ khách hàng. Hồ sơ phải lưu mã lý do và thời điểm từ chối. Nếu có giữ chỗ tạm thời, khoản giữ chỗ phải được giải tỏa đúng một lần.

### 8.2. Đã giữ chỗ nhưng không thể gửi lệnh

Nếu lệnh bị lỗi trước khi được gửi ra mạng và đã có giữ chỗ, ngân hàng giải tỏa khoản giữ chỗ sau khi xác định lệnh không thể tiếp tục. Việc giải tỏa phải tham chiếu đúng mã lệnh để không ảnh hưởng khoản giữ chỗ của giao dịch khác.

### 8.3. Đã ghi nợ nhưng mạng hoặc ngân hàng nhận từ chối

Nếu tiền đã được ghi nợ, ngân hàng phải xử lý bút toán hoàn hoặc đảo theo quy tắc kế toán và thanh toán. Bút toán đảo cần liên kết với bút toán gốc, nêu lý do, thời điểm, người/hệ thống thực hiện và trạng thái hoàn tiền. Không xóa bút toán gốc để làm cho lịch sử trông như giao dịch chưa từng xảy ra.

### 8.4. Timeout sau khi gửi lệnh

Timeout chỉ cho biết ngân hàng chưa nhận được phản hồi trong thời gian chờ; nó không chứng minh bên nhận chưa xử lý. Trạng thái phải là chưa rõ kết quả hoặc đang tra soát cho đến khi có bằng chứng.

Quy trình phù hợp:

1. Giữ nguyên mã lệnh và mã tham chiếu đầu-cuối đã gửi.
2. Tra cứu trạng thái tại mạng trung gian hoặc ngân hàng đối tác bằng mã tham chiếu gốc.
3. Đối chiếu báo cáo bù trừ, xác nhận thanh toán và sao kê tài khoản thanh toán.
4. Nếu có bằng chứng ghi có, cập nhật thành công và trả kết quả cho khách hàng.
5. Nếu có bằng chứng từ chối/trả lại, thực hiện hoàn hoặc giải tỏa theo trạng thái hạch toán thực tế.
6. Nếu chưa có kết luận, tiếp tục treo trạng thái tra soát với người phụ trách và thời hạn xử lý; không tạo lệnh mới để “thử lại” cùng khoản tiền.

### 8.5. Đã thanh toán nhưng ngân hàng nhận chưa ghi có

Đây là ngoại lệ khác với việc ngân hàng gửi chưa thanh toán. Cần xác minh ngân hàng nhận đã nhận được vị thế thanh toán chưa, giao dịch đang chờ kiểm tra tài khoản đích hay đã bị từ chối. Nếu bị từ chối sau thanh toán, việc trả tiền có thể cần một giao dịch hoàn trả riêng. Không được tự động coi tiền đã quay lại ngân hàng gửi chỉ vì ngân hàng nhận không ghi có.

## 9. Đối soát giao dịch và khóa sổ cuối ngày

Đối soát cuối ngày cần chứng minh rằng giao dịch trên sổ nội bộ khớp với dữ liệu của mạng trung gian và biến động tiền trên tài khoản thanh toán của ngân hàng. Tùy tuyến, ngân hàng còn cần xác nhận từ ngân hàng đại lý hoặc ngân hàng đối tác.

### 9.1. Các nguồn dữ liệu cần đối chiếu

| Nguồn | Dữ liệu chính | Dùng để xác minh |
|---|---|---|
| Sổ giao dịch và sổ cái ngân hàng gửi | Mã lệnh, mã giao dịch, bút toán, tài khoản nguồn, số tiền, phí, ngày hạch toán. | Khách hàng đã bị giữ tiền/ghi nợ bao nhiêu và khoản phải trả thanh toán còn lại là bao nhiêu. |
| Báo cáo mạng hoặc tổ chức bù trừ | Mã tham chiếu, trạng thái nhận lệnh, giao dịch được chấp nhận/từ chối, vị thế gộp/ròng, phí. | Lệnh nào đã được mạng tiếp nhận, bù trừ hoặc đưa vào phiên thanh toán. |
| Sao kê hệ thống thanh toán hoặc ngân hàng đại lý | Biến động tài khoản thanh toán, mã phiên, ngày giá trị, số tiền ghi Nợ/Có. | Nghĩa vụ tiền giữa các ngân hàng đã được thanh toán hay chưa. |
| Báo cáo từ ngân hàng nhận | Trạng thái ghi có, từ chối, trả lại hoặc giao dịch đang chờ xử lý. | Người thụ hưởng đã nhận tiền hay giao dịch cần tra soát. |

### 9.2. Khóa đối soát

Ưu tiên ghép theo mã tham chiếu đầu-cuối và mã giao dịch của từng bên. Sau đó kiểm tra thêm ngân hàng gửi/nhận, tài khoản hoặc mã định danh người thụ hưởng theo quyền truy cập, số tiền, đồng tiền, ngày giá trị, trạng thái và phí.

Không nên ghép giao dịch chỉ dựa vào số tiền và thời gian gần nhau. Nhiều khách hàng có thể chuyển cùng số tiền trong cùng một khoảng thời gian. Ghép sai có thể làm che khuất một giao dịch mất dấu hoặc tạo ra kết luận đã thanh toán nhầm.

### 9.3. Các trường hợp lệch cần phân loại

| Trường hợp | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Có bút toán ghi nợ nhưng không có giao dịch trên báo cáo mạng | Sổ nội bộ có giao dịch, báo cáo trung gian không có mã tham chiếu tương ứng. | Kiểm tra giao dịch có thực sự được gửi hay bị lỗi trước khi gửi; giữ trạng thái tra soát và xử lý giải tỏa/hoàn theo bằng chứng. |
| Mạng có giao dịch nhưng sổ nội bộ không có | Báo cáo trung gian có mã lệnh, sổ giao dịch không tìm thấy bản ghi tương ứng. | Kiểm tra tiếp nhận lặp, lỗi ghi sổ hoặc sai liên kết mã; không tạo bút toán thủ công nếu chưa xác minh chủ thể và nghĩa vụ. |
| Đã ghi nợ nhưng chưa có bằng chứng thanh toán | Khoản phải trả liên ngân hàng còn treo sau phiên. | Kiểm tra phiên bù trừ, thời hạn thanh toán và phản hồi của hệ thống; chuyển tra soát nếu quá hạn. |
| Đã thanh toán nhưng chưa có xác nhận ghi có | Tài khoản thanh toán đã biến động, ngân hàng nhận chưa xác nhận người thụ hưởng. | Tra cứu ngân hàng nhận; phân biệt chậm ghi có với từ chối hoặc trả lại. |
| Lệch số tiền hoặc đồng tiền | Báo cáo có số tiền khác sổ nội bộ, hoặc có chuyển đổi ngoại tệ/phí. | Kiểm tra tỷ giá, phí, làm tròn, số tiền gộp/ròng và quy tắc khấu trừ. |
| Giao dịch xuất hiện nhiều lần | Nhiều bản ghi có cùng khóa hoặc cùng mã tham chiếu. | Phân biệt bản truyền lại với các lệnh độc lập; kiểm tra số bút toán và số lần thanh toán thực tế. |
| Có giao dịch trả lại sau ngày giao dịch | Báo cáo ngày sau xuất hiện khoản hoàn hoặc điều chỉnh. | Liên kết với giao dịch gốc, ghi nhận ngày giá trị và bút toán hoàn theo quy tắc. |

Cuối ngày, mỗi giao dịch phải được phân vào một nhóm có thể giải thích: hoàn tất và khớp; bị từ chối/hoàn và khớp; đang chờ trong thời hạn; hoặc ngoại lệ cần tra soát. Báo cáo khóa sổ phải nêu số lượng, tổng tiền theo đồng tiền và trạng thái, số dư các tài khoản chờ thanh toán, giao dịch quá hạn và người/đơn vị chịu trách nhiệm xử lý.

Đối soát không đồng nghĩa tự động sửa số liệu cho khớp. Mọi bút toán điều chỉnh phải có căn cứ, người có thẩm quyền, lý do và liên kết đến giao dịch gốc hoặc phiên thanh toán liên quan.

## 10. Yêu cầu nghiệp vụ khi tải giao dịch cao

Tải cao làm tăng khả năng nhiều lệnh cùng kiểm tra một số dư, phản hồi từ trung gian đến chậm, hoặc giao dịch đã được xử lý ở một bên nhưng chưa kịp cập nhật ở bên còn lại. Yêu cầu nghiệp vụ cần bảo vệ ba điều: khách hàng nhận phản hồi trong thời gian cam kết, số dư luôn phản ánh đúng các cam kết tiền, và giao dịch chưa rõ kết quả có thể được truy vết đến khi kết luận.

### 10.1. Độ trễ phải gắn với từng mốc

Không dùng một con số thời gian chung cho mọi loại chuyển tiền. Ngân hàng cần xác định mục tiêu độ trễ theo từng kênh và tuyến, chẳng hạn:

- Thời gian nhận và xác thực lệnh.
- Thời gian kiểm tra hồ sơ, thẩm quyền, hạn mức và số dư.
- Thời gian phản hồi tiếp nhận từ mạng trung gian.
- Thời gian hoàn tất thanh toán theo lịch của tuyến.
- Thời gian ngân hàng nhận ghi có và trả xác nhận.

Có thể đo theo phân vị P95/P99, tỷ lệ giao dịch hoàn tất trong SLA, tỷ lệ timeout và tuổi của giao dịch đang chờ. SLA phải phân biệt phản hồi “đã tiếp nhận” với kết quả cuối cùng “đã thanh toán/đã ghi có”. Nếu mạng thanh toán có giờ cắt lệnh hoặc phiên xử lý, thông báo cho khách hàng phải phản ánh đúng lịch đó.

### 10.2. Số dư phải đúng khi nhiều lệnh đến đồng thời

Việc kiểm tra số dư, giữ chỗ và ghi nợ phải tạo ra kết quả nhất quán trên cùng tài khoản. Với ví dụ tài khoản có 1.000.000 đồng khả dụng và hai lệnh riêng biệt, mỗi lệnh 700.000 đồng đến gần như đồng thời, ngân hàng chỉ được chấp nhận tổng số lệnh không vượt quá số tiền khả dụng cộng hạn mức được phép. Không được để hai tiến trình cùng đọc số dư cũ rồi cùng chấp nhận.

Với một lệnh bị gửi lại, ngân hàng phải trả trạng thái của giao dịch gốc và không tạo lần ghi nợ thứ hai. Với hai lệnh độc lập, ngân hàng đánh giá cả hai theo thứ tự và quy tắc phân bổ được xác định, đồng thời lưu dấu vết lệnh nào được chấp nhận và lệnh nào bị từ chối.

### 10.3. Tính đúng của bút toán

Các điều kiện nghiệp vụ cần được bảo đảm:

- Tổng bên Nợ bằng tổng bên Có trong từng bút toán hoặc nhóm bút toán theo quy tắc kế toán, tách theo đồng tiền phù hợp.
- Một lệnh không tạo hai lần ghi nợ khách hàng hoặc hai lần gửi thanh toán do retry.
- Khoản giữ chỗ được giải tỏa hoặc chuyển thành ghi nợ đúng một lần.
- Số dư khả dụng không âm nếu tài khoản không có quyền thấu chi tương ứng.
- Mọi bút toán hoàn/đảo tham chiếu được giao dịch gốc và không xóa dấu vết lịch sử.
- Tổng nghĩa vụ thanh toán theo giao dịch phải giải thích được từ báo cáo bù trừ và biến động tài khoản thanh toán, có xét phí và quy tắc ròng/gộp.

### 10.4. Khi phản hồi đến chậm hoặc không rõ kết quả

Ngân hàng cần cho phép tra cứu theo mã lệnh gốc, giữ nguyên trạng thái chưa rõ kết quả và quản lý thời gian chờ theo tuyến. Khi có phản hồi đến muộn, hệ thống phải gắn phản hồi với đúng giao dịch đang chờ, tránh tạo giao dịch mới. Nếu kết quả đến sau khi khách hàng đã được thông báo đang tra soát, ngân hàng cập nhật trạng thái và thông báo theo quy trình.

Khi mạng trung gian tạm ngừng hoặc quá tải, ngân hàng cần có quy tắc ngừng nhận, xếp hàng, từ chối sớm hoặc tiếp nhận có điều kiện. Khách hàng phải được thông báo liệu lệnh đã được tiếp nhận chính thức hay chưa. Nếu đã tiếp nhận và giữ tiền, việc gửi lại phải dùng mã lệnh gốc; nếu chưa tiếp nhận, khách hàng chỉ tạo lệnh mới sau khi nhận được kết quả xác nhận từ kênh.

## 11. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây giúp xác nhận giao dịch đúng từ hồ sơ đến số dư và đối soát. Mốc thời gian cụ thể phải được cấu hình theo SLA của từng sản phẩm và mạng thanh toán.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Khách hàng có đủ thẩm quyền, tài khoản hợp lệ, số dư và hạn mức đủ; chuyển tiền liên ngân hàng thành công. | Có một mã lệnh, một giao dịch ghi nợ, một bộ bút toán cân bằng; báo cáo mạng và bằng chứng thanh toán khớp; ngân hàng nhận xác nhận ghi có theo quy tắc tuyến. |
| AC-02 | Lệnh thiếu phê duyệt hoặc vượt hạn mức. | Lệnh không được gửi đi hoặc không được ghi nợ theo chính sách; lưu lý do từ chối; nếu đã giữ chỗ thì giải tỏa đúng một lần. |
| AC-03 | Cùng một lệnh được gửi lại nhiều lần với cùng khóa và cùng nội dung. | Chỉ có một giao dịch kinh tế, một lần ghi nợ và một nghĩa vụ thanh toán theo quy tắc của tuyến; các lần gửi lại nhận cùng mã giao dịch/trạng thái hiện tại. |
| AC-04 | Cùng khóa chống lặp nhưng số tiền hoặc người thụ hưởng thay đổi. | Bị từ chối do xung đột; không ghi nợ và không gửi thông điệp thanh toán mới. |
| AC-05 | Hai lệnh độc lập có mã riêng, được khách hàng xác nhận riêng và cùng đủ điều kiện. | Cả hai được xử lý như hai giao dịch; mỗi lệnh có mã và bút toán riêng. Không tự gộp chỉ vì cùng tài khoản, người nhận hoặc số tiền. |
| AC-06 | Hai lệnh độc lập đến đồng thời nhưng tổng tiền vượt số dư khả dụng và hạn mức được phép. | Kết quả chấp nhận/từ chối tuân theo quy tắc xử lý đã công bố; tổng tiền giữ chỗ và ghi nợ không vượt khả năng chi trả. |
| AC-07 | Timeout sau khi ngân hàng đã gửi lệnh và ghi nợ khách hàng. | Giao dịch chuyển sang trạng thái chưa rõ kết quả/tra soát; tra cứu bằng mã gốc; không tạo lần ghi nợ hoặc lệnh thanh toán thứ hai. |
| AC-08 | Trung gian hoặc ngân hàng nhận từ chối sau khi tài khoản nguồn đã bị ghi nợ. | Có bằng chứng từ chối; tạo bút toán hoàn/đảo liên kết giao dịch gốc; số dư được khôi phục đúng theo số tiền phải hoàn và quy tắc phí. |
| AC-09 | Giao dịch đã thanh toán nhưng ngân hàng nhận chưa xác nhận ghi có. | Phân loại riêng trạng thái thanh toán và trạng thái ghi có; tạo tra soát đến ngân hàng nhận; không báo khách hàng đã nhận tiền nếu chưa có bằng chứng theo quy tắc kênh. |
| AC-10 | Đối soát cuối ngày giữa sổ nội bộ, báo cáo trung gian và sao kê tài khoản thanh toán. | Giao dịch khớp được theo mã tham chiếu, số tiền, đồng tiền, ngày giá trị và trạng thái; các khoản lệch được phân loại, có người xử lý và không bị tự động xóa/ghép tùy tiện. |
| AC-11 | Giao dịch khác đồng tiền hoặc có phí trung gian. | Lưu đủ số tiền nguồn/đích, tỷ giá, thời điểm áp dụng, phí và số tiền thực nhận; các bút toán và báo cáo đối soát giải thích được chênh lệch. |
| AC-12 | Tải cao theo mức kiểm thử đã thống nhất. | Độ trễ P95/P99 và tỷ lệ hoàn tất đạt SLA của từng tuyến; không phát sinh ghi nợ trùng, số dư sai, bút toán mất cân bằng hoặc giao dịch không thể tra cứu. |

Một kịch bản nghiệm thu nên lưu lại mã lệnh, mã giao dịch, mã tham chiếu mạng, số dư trước/sau, các khoản giữ chỗ, bút toán, trạng thái từng bên và kết quả đối soát. Khi có sai lệch, các dữ liệu này phải đủ để xác định sai lệch xuất hiện ở bước nào: kiểm tra nguồn tiền, ghi sổ, định tuyến, bù trừ, thanh toán hay ghi có.

## 12. Checklist rà soát một luồng chuyển tiền

Trước khi kết luận một luồng đã được mô tả đầy đủ, hãy kiểm tra các câu hỏi nghiệp vụ sau:

- Ai là chủ tài khoản nguồn, ai có quyền lập lệnh và ai phải phê duyệt?
- Tài khoản nguồn có được phép ghi nợ và số dư khả dụng được tính thế nào?
- Hạn mức nào áp dụng: mỗi lệnh, trong ngày, theo kênh, người nhận hay hạn mức tín dụng?
- Lệnh được giữ chỗ hay ghi nợ ở mốc nào? Điều kiện giải tỏa là gì?
- Khóa nào nhận diện một lần gửi lại của cùng lệnh? Hai lệnh độc lập được phân biệt ra sao?
- Trung gian đang định tuyến, bù trừ, thanh toán hay cung cấp tài khoản đại lý?
- Bằng chứng nào xác nhận ngân hàng gửi đã thanh toán và ngân hàng nhận đã ghi có?
- Nếu timeout, từ chối, trả lại hoặc lệch phí, số dư và bút toán được xử lý thế nào?
- Cuối ngày, sổ nội bộ khớp với báo cáo trung gian và sao kê thanh toán bằng khóa nào?
- Khi tải cao, SLA cho từng mốc là bao nhiêu và làm sao chứng minh không ghi nợ trùng hoặc chi vượt số dư?

Khi trả lời được các câu hỏi này bằng hồ sơ, trạng thái, bút toán và bằng chứng đối soát, ngân hàng có thể giải thích được tiền đang ở đâu, nghĩa vụ nào đã hoàn tất, số dư khách hàng thay đổi vì lý do gì và giao dịch nào vẫn cần tra soát.

