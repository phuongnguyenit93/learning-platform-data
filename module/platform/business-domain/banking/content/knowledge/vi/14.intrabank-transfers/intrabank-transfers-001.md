# Chuyển giữa hai tài khoản trong cùng ngân hàng

Chuyển tiền nội bộ là nghiệp vụ dịch chuyển giá trị giữa tài khoản nguồn và tài khoản đích cùng thuộc một ngân hàng. Với hai tài khoản tiền gửi cùng loại tiền, ngân hàng thường ghi Nợ nghĩa vụ tiền gửi phải trả ở tài khoản nguồn và ghi Có nghĩa vụ tiền gửi phải trả ở tài khoản đích. Giao dịch không cần quyết toán qua một ngân hàng bên ngoài, nhưng vẫn phải kiểm tra quyền ghi nợ/ghi có, số dư khả dụng, hạn mức, phê duyệt, trạng thái tài khoản và tính đúng của hai bút toán.

Điểm quan trọng là một lệnh chuyển chỉ được làm giảm tài khoản nguồn và tăng tài khoản đích đúng một lần. Nếu phản hồi bị timeout, ngân hàng phải tra cứu lệnh gốc trước khi thử lại. Một lệnh được gửi lại cùng mã là một giao dịch; hai lệnh có mã riêng và được khách hàng lập độc lập là hai giao dịch hợp lệ, dù cùng tài khoản nguồn, tài khoản đích và số tiền.

Bài này tập trung vào chuyển tiền giữa hai tài khoản trong cùng ngân hàng, gồm tài khoản của cùng một khách hàng hoặc hai khách hàng khác nhau, chuyển cùng chi nhánh hoặc khác chi nhánh, chuyển theo lệnh tức thời và lệnh định kỳ. Chuyển ngoại tệ, thanh toán dư nợ, tài khoản đồng sở hữu và tài khoản bị hạn chế có thể có quy tắc riêng theo sản phẩm. Các bút toán dưới đây là mô hình nghiệp vụ khái niệm; tài khoản kế toán, phí, thuế, hạn mức và thời điểm hiệu lực phải theo quy định, hợp đồng và chính sách ngân hàng.

## 1. Phạm vi và bản chất giao dịch

### 1.1. Khi nào là chuyển tiền nội bộ

Một giao dịch thuộc phạm vi chuyển tiền nội bộ khi tài khoản nguồn và tài khoản đích đều được mở tại cùng ngân hàng và giao dịch được xử lý trong sổ cái của ngân hàng đó. Hai tài khoản có thể thuộc:

- Cùng một khách hàng, ví dụ chuyển từ tài khoản thanh toán sang tài khoản tiết kiệm không kỳ hạn khác.
- Hai khách hàng khác nhau, ví dụ chuyển tiền từ tài khoản của A sang tài khoản của B.
- Hai chi nhánh khác nhau nhưng cùng một ngân hàng, nếu cả hai tài khoản được quản lý trong cùng phạm vi pháp nhân ngân hàng.
- Hai phân hệ sản phẩm khác nhau, ví dụ từ tài khoản thanh toán sang tài khoản thẻ hoặc khoản vay, nếu sản phẩm cho phép và có quy tắc phân bổ riêng.

Chuyển tiền nội bộ thường không tạo nghĩa vụ thanh toán với ngân hàng khác. Tuy vậy, nếu ngân hàng vận hành nhiều hệ thống sổ phụ hoặc nhiều đơn vị hạch toán, có thể cần bút toán điều chuyển nội bộ hoặc tài khoản trung gian để kiểm soát. Cách tổ chức đó không làm thay đổi nguyên tắc: khách hàng không được ghi nợ hai lần hoặc ghi có hai lần cho cùng một lệnh.

### 1.2. Phân biệt chuyển nội bộ với chuyển liên ngân hàng

| Nội dung | Chuyển nội bộ | Chuyển liên ngân hàng |
|---|---|---|
| Tài khoản đích | Tại cùng ngân hàng | Tại ngân hàng khác |
| Xử lý giá trị | Ghi sổ trong ngân hàng | Gửi qua hệ thống thanh toán/kênh liên ngân hàng và quyết toán theo quy tắc |
| Bên chịu trách nhiệm ghi có | Ngân hàng quản lý cả nguồn và đích | Ngân hàng thụ hưởng ghi có sau khi nhận giá trị và đủ điều kiện |
| Trạng thái hoàn tất | Hai phía ghi sổ và xác nhận trạng thái nội bộ | Phụ thuộc phản hồi, quyết toán và xác nhận từ các bên/kênh |
| Đối soát | Sổ tài khoản nguồn, đích, sổ cái và nhật ký nội bộ | Thêm dữ liệu clearing/settlement và đối chiếu ngân hàng đối tác |

Không dùng thông báo “đã gửi” để kết luận chuyển nội bộ đã hoàn tất. Lệnh có thể mới được tiếp nhận, đang chờ phê duyệt, đang giữ tiền hoặc đang ghi sổ. Chỉ trạng thái cuối theo quy trình mới xác nhận tiền đã dịch chuyển.

### 1.3. Chuyển giữa hai tài khoản cùng khách hàng vẫn là giao dịch có kiểm soát

Khi tài khoản nguồn và đích cùng thuộc một khách hàng, ngân hàng vẫn phải kiểm tra tài khoản có cho phép giao dịch đó không. Ví dụ tài khoản nguồn là tài khoản thanh toán đang hoạt động nhưng tài khoản đích là tiền gửi có kỳ hạn không cho phép nộp thêm; hoặc tài khoản đích bị phong tỏa/đóng. Không mặc định chủ tài khoản giống nhau thì có thể chuyển tiền trong mọi trường hợp.

Nếu khách hàng chuyển từ tài khoản thanh toán sang một tài khoản tiền gửi khác của chính mình, cần xác định sản phẩm đích có phải mở khoản tiền gửi mới, có kỳ hạn, lãi suất và ngày giá trị riêng hay chỉ là chuyển giữa hai tài khoản thanh toán. Mỗi sản phẩm có cách ghi nhận và tính lãi khác nhau.

## 2. Dữ liệu của lệnh chuyển tiền

### 2.1. Thông tin tối thiểu

Một lệnh chuyển nội bộ cần có dữ liệu đủ để nhận diện chỉ thị và thực hiện đúng hai phía:

- Mã yêu cầu/lệnh duy nhất và mã tham chiếu xuyên suốt các lần gửi lại.
- Tài khoản nguồn, chủ tài khoản nguồn và thông tin người lập lệnh.
- Tài khoản đích, tên chủ tài khoản đích và thông tin nhận diện cần thiết.
- Số tiền, loại tiền, nội dung chuyển và mục đích nếu sản phẩm yêu cầu.
- Kênh khởi tạo, thời điểm lập, thời điểm tiếp nhận và ngày giá trị dự kiến.
- Loại lệnh: tức thời, hẹn ngày, định kỳ hoặc theo lô.
- Phí, thuế (nếu có), bên chịu phí và cách thu.
- Kết quả xác thực, trạng thái phê duyệt, hạn mức được kiểm tra và trạng thái tài khoản.
- Trạng thái xử lý, mã bút toán ghi Nợ/Có và lịch sử phản hồi.

Không chỉ dùng tên người nhận để xác định tài khoản đích. Tài khoản hoặc định danh nhận tiền phải được kiểm tra theo dữ liệu chính thức. Nếu số tài khoản không tồn tại, đã đóng hoặc không được phép nhận loại tiền đó, lệnh phải bị từ chối hoặc chuyển xử lý ngoại lệ.

### 2.2. Kiểm tra tài khoản nguồn

Ngân hàng cần xác định tài khoản nguồn:

- Tồn tại, đang hoạt động và thuộc đúng khách hàng đã xác thực.
- Được phép ghi nợ cho loại giao dịch và kênh đang sử dụng.
- Không bị khóa ghi nợ, phong tỏa toàn bộ hoặc hạn chế vượt quá số tiền có thể sử dụng.
- Có đủ số dư khả dụng hoặc hạn mức thấu chi còn hiệu lực.
- Đáp ứng số dư tối thiểu sau chuyển nếu sản phẩm yêu cầu.
- Không vượt hạn mức giao dịch đơn lẻ, hạn mức ngày, hạn mức kênh hoặc hạn mức người dùng.
- Không có trạng thái cần xác minh/phê duyệt bổ sung trước khi thực hiện.

Số dư sổ cái không phải lúc nào cũng là số tiền có thể chuyển. Phải trừ các khoản giữ, lệnh đang chờ, khoản phong tỏa và các hạn chế khác; chỉ cộng phần thấu chi nếu được cấp và còn hiệu lực.

### 2.3. Kiểm tra tài khoản đích

Ngân hàng kiểm tra tài khoản đích có thể nhận tiền hay không, bao gồm:

- Tài khoản tồn tại, đúng ngân hàng và đúng loại tiền.
- Tài khoản còn hiệu lực và được phép ghi có.
- Tài khoản không bị đóng hoặc hạn chế nhận tiền.
- Tên/chủ tài khoản và thông tin hiển thị cho người chuyển phù hợp dữ liệu ngân hàng.
- Loại tài khoản có cho phép nhận từ nguồn và kênh này không.
- Nếu là khoản vay/thẻ/tài khoản chuyên biệt, có quy tắc phân bổ số tiền riêng.

Tài khoản đích bị khóa ghi nợ nhưng vẫn được phép ghi có có thể nhận tiền theo chính sách. Tài khoản bị chặn cả ghi có và ghi nợ phải được xử lý theo phạm vi hạn chế. Không dùng một cờ “tài khoản bị khóa” để suy luận tất cả quyền giao dịch giống nhau.

### 2.4. Xác nhận người thụ hưởng

Trước khi xác nhận lệnh, ngân hàng có thể hiển thị tên người nhận và một phần thông tin tài khoản để khách hàng kiểm tra. Việc hiển thị phải bảo vệ dữ liệu cá nhân và không tiết lộ quá mức. Khách hàng xác nhận người nhận theo phương thức xác thực phù hợp.

Nếu khách hàng nhập sai số tài khoản nhưng tài khoản đó vẫn tồn tại và được phép nhận, ngân hàng có thể không phát hiện được sai sót ý định. Cần lưu bằng chứng khách hàng đã xác nhận thông tin nhận tiền; việc thu hồi sau khi ghi có phụ thuộc quy định, hợp đồng, sự đồng ý của người nhận và quy trình tra soát. Không tự động ghi nợ tài khoản đích chỉ vì người chuyển báo chuyển nhầm.

## 3. Xác thực, quyền phê duyệt và hạn mức

### 3.1. Xác thực người lập lệnh

Ngân hàng phải xác thực người thực hiện theo kênh: thông tin đăng nhập, thiết bị, phương thức xác thực giao dịch và các yếu tố tăng cường khi cần. Đăng nhập thành công không đồng nghĩa lệnh chuyển tiền đã được xác thực. Phải lưu phương thức, thời điểm, mã tham chiếu và kết quả xác thực gắn với đúng lệnh.

Nếu khách hàng đổi tài khoản nguồn, tài khoản đích hoặc số tiền sau khi xác thực, cần đánh giá có phải xác thực lại hay không. Không dùng một mã xác thực cho nội dung lệnh đã thay đổi ngoài phạm vi được phép.

### 3.2. Hạn mức giao dịch

Lệnh chuyển phải đáp ứng đồng thời các loại hạn mức áp dụng:

- Hạn mức mỗi giao dịch.
- Hạn mức tổng trong ngày hoặc kỳ.
- Hạn mức theo kênh (quầy, ngân hàng số, API doanh nghiệp, lệnh theo lô).
- Hạn mức theo người dùng hoặc vai trò.
- Hạn mức theo người thụ hưởng mới, quốc gia hoặc loại giao dịch nếu có.
- Hạn mức thấu chi/tín dụng của tài khoản nguồn.

Một lệnh đủ số dư nhưng vượt hạn mức ngày vẫn phải bị từ chối hoặc chuyển phê duyệt nếu chính sách cho phép. Ngược lại, lệnh nằm trong hạn mức nhưng không đủ số dư khả dụng cũng không được thực hiện.

### 3.3. Tài khoản doanh nghiệp và cơ chế maker-checker

Tài khoản doanh nghiệp có thể yêu cầu một người lập lệnh và một hoặc nhiều người duyệt. Quyền phụ thuộc vai trò, hạn mức, nhóm người thụ hưởng, loại tiền và loại giao dịch. Cần xác định:

- Người lập có quyền tạo lệnh trên tài khoản nguồn không?
- Lệnh có cần một hay nhiều cấp phê duyệt?
- Người duyệt có độc lập với người lập theo chính sách không?
- Tổng số tiền trong lệnh đơn/lô có nằm trong quyền phê duyệt không?
- Nội dung nào làm mất hiệu lực phê duyệt cũ, ví dụ đổi người nhận hoặc tăng số tiền?
- Khoản giữ được đặt khi tạo lệnh, sau khi đủ phê duyệt hay khi gửi ghi sổ?

Lệnh chưa đủ phê duyệt không được ghi nợ. Nếu ngân hàng đặt giữ trước khi đủ phê duyệt, phải quy định thời hạn giữ và giải phóng khi lệnh hết hạn/bị từ chối. Nếu chỉ giữ sau khi đủ phê duyệt, việc kiểm tra và giữ phải đủ chặt để nhiều lệnh không cùng sử dụng một số dư.

### 3.4. Kiểm tra AML, gian lận và mục đích

Chuyển nội bộ không qua ngân hàng khác nhưng vẫn có thể thuộc phạm vi giám sát AML, chống gian lận và kiểm soát giao dịch bất thường. Ngân hàng cần đánh giá tần suất, số tiền, quan hệ giữa các tài khoản, hành vi thiết bị và dấu hiệu chia nhỏ giao dịch theo chính sách. Một cảnh báo cần xác minh không tự động chứng minh vi phạm; biện pháp trì hoãn, từ chối hoặc hạn chế phải theo căn cứ và thẩm quyền.

Nếu giao dịch cần kiểm tra chuyên trách, lệnh ở trạng thái chờ kiểm soát và chưa được ghi sổ cho đến khi có quyết định. Không thông báo thông tin nội bộ hoặc dữ liệu bị hạn chế tiết lộ.

## 4. Vòng đời lệnh chuyển tiền nội bộ

### 4.1. Các trạng thái nghiệp vụ

Tên trạng thái có thể khác theo hệ thống, nhưng cần phân biệt tối thiểu:

| Trạng thái | Ý nghĩa | Tác động số dư |
|---|---|---|
| `CREATED` | Lệnh được tạo, chưa kiểm tra xong | Chưa thay đổi số dư |
| `VALIDATED` | Tài khoản, số tiền và dữ liệu cơ bản hợp lệ | Chưa ghi sổ; có thể chưa giữ tiền |
| `PENDING_APPROVAL` | Chờ người có thẩm quyền duyệt | Chưa ghi nợ; khoản giữ chỉ phát sinh nếu chính sách quy định |
| `RESERVED` | Đã giữ số tiền cho lệnh | Số dư khả dụng giảm; số dư sổ cái thường chưa đổi |
| `POSTING` | Đang ghi nhận hai phía | Chưa công bố hoàn tất cho đến khi kết quả ghi sổ được xác nhận |
| `COMPLETED` | Ghi Nợ nguồn và ghi Có đích đã hoàn tất | Số dư hai tài khoản thay đổi đúng số tiền |
| `REJECTED` | Lệnh bị từ chối trước khi hoàn tất | Không có tác động cuối cùng; hold được giải phóng nếu đã đặt |
| `EXPIRED` | Lệnh hết hiệu lực trước khi thực hiện | Không ghi sổ; giải phóng khoản giữ nếu có |
| `REVERSAL_PENDING` | Đang xử lý đảo/hoàn một giao dịch đã ghi sổ | Giao dịch gốc vẫn tồn tại; chờ bút toán đối ứng |
| `REVERSED` | Bút toán đảo đã hoàn tất | Có bút toán đối ứng liên kết giao dịch gốc |

Không dùng trạng thái `COMPLETED` khi mới tiếp nhận lệnh hoặc mới trừ tài khoản nguồn. Giao dịch nội bộ chỉ hoàn tất khi cả hai phía được ghi nhận theo cùng kết quả nghiệp vụ.

### 4.2. Tiếp nhận và kiểm tra lệnh

Ngân hàng tiếp nhận lệnh từ ứng dụng, quầy, API hoặc kênh doanh nghiệp. Hệ thống kiểm tra mã yêu cầu, thông tin tài khoản, số tiền, loại tiền, quyền của người lập và trạng thái lệnh đã tồn tại. Nếu cùng mã đã được xử lý, trả lại trạng thái của bản ghi gốc; không tạo bản ghi mới.

Sau kiểm tra cơ bản, ngân hàng xác minh tài khoản nguồn/đích, hạn mức, số dư khả dụng, quyền giao dịch, cảnh báo và yêu cầu phê duyệt. Kết quả kiểm tra phải gắn với thời điểm và dữ liệu đã kiểm tra, vì trạng thái tài khoản hoặc số dư có thể thay đổi trước khi ghi sổ.

### 4.3. Phê duyệt và giữ tiền

Nếu lệnh cần phê duyệt, hệ thống chuyển tới đúng người/nhóm có quyền. Sau khi đủ phê duyệt, ngân hàng kiểm tra lại điều kiện có thể thay đổi như số dư, hạn mức, trạng thái tài khoản và quyền nhận tiền.

Tùy sản phẩm, ngân hàng có thể giữ tiền khi lệnh được chấp nhận, khi đủ phê duyệt hoặc ngay trước khi ghi sổ. Khi giữ 5.000.000 VND trên tài khoản có số dư sổ cái 20.000.000 VND, số dư khả dụng giảm còn 15.000.000 VND (giả định không có khoản hạn chế khác). Số dư sổ cái vẫn 20.000.000 VND cho đến khi ghi Nợ.

Không giữ tiền hai lần khi lệnh được gửi lại. Nếu lệnh bị từ chối hoặc hết hạn, phải giải phóng khoản giữ theo đúng mã lệnh và số tiền đã giữ.

### 4.4. Ghi sổ hai phía

Với hai tài khoản tiền gửi cùng loại tiền, bút toán khái niệm:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng A (tài khoản nguồn) | 5.000.000 VND | |
| Tiền gửi phải trả khách hàng B (tài khoản đích) | | 5.000.000 VND |

Số dư tiền gửi của A giảm 5.000.000 VND; số dư tiền gửi của B tăng 5.000.000 VND. Tổng nghĩa vụ tiền gửi của ngân hàng không đổi nếu không có phí, thuế, tỷ giá hoặc điều chỉnh khác. Bút toán phải cân bằng và gắn cùng mã giao dịch.

Nếu hai tài khoản nằm ở các phân hệ khác nhau, có thể có tài khoản trung gian hoặc bút toán nội bộ bổ sung. Tuy nhiên, hệ thống phải bảo đảm kết quả cuối cùng không để tài khoản nguồn bị ghi Nợ mà tài khoản đích không được ghi Có, hoặc ghi Có đích hai lần.

### 4.5. Cập nhật số dư và thông báo

Sau khi ghi sổ hoàn tất, ngân hàng cập nhật số dư sổ cái, số dư khả dụng, hạn mức đã sử dụng và lịch sử giao dịch của cả hai tài khoản. Thông báo cho người gửi/người nhận phải phản ánh đúng trạng thái. Nếu một phía chưa đồng bộ hiển thị nhưng sổ cái đã ghi nhận, không được xử lý như giao dịch mới; phải đồng bộ trạng thái và đối soát theo mã gốc.

## 5. Tính số tiền có thể chuyển và ảnh hưởng số dư

### 5.1. Công thức số dư khả dụng nguồn

Có thể mô tả khái quát:

```text
Số dư khả dụng nguồn
  = Số dư sổ cái
  - Khoản giữ giao dịch đang hiệu lực
  - Khoản phong tỏa/hạn chế sử dụng
  - Số dư tối thiểu phải duy trì
  + Hạn mức thấu chi còn được phép sử dụng (nếu có)
```

Đây là mô hình khái niệm. Cần tránh trừ hai lần khoản giữ đã được chuyển thành bút toán ghi Nợ; chỉ cộng thấu chi nếu hạn mức còn hiệu lực và giao dịch thuộc phạm vi được phép. Nếu số dư khả dụng thấp hơn số tiền chuyển cộng phí phải thu, lệnh phải bị từ chối hoặc xử lý theo cơ chế được công bố.

### 5.2. Ví dụ chuyển thành công không phí

Tài khoản A có số dư sổ cái 20.000.000 VND, không có khoản giữ hoặc hạn chế. A chuyển 5.000.000 VND sang tài khoản B trong cùng ngân hàng.

| Chỉ tiêu | Tài khoản A | Tài khoản B |
|---|---:|---:|
| Số dư trước chuyển | 20.000.000 VND | 3.000.000 VND |
| Biến động | -5.000.000 VND | +5.000.000 VND |
| Số dư sau chuyển | 15.000.000 VND | 8.000.000 VND |

Tổng số dư hai tài khoản trước và sau đều là 23.000.000 VND. Nếu không có phí hoặc điều chỉnh, tổng nghĩa vụ tiền gửi của ngân hàng không đổi.

### 5.3. Ví dụ lệnh đang giữ tiền

Tài khoản A có số dư sổ cái 20.000.000 VND. Lệnh chuyển 5.000.000 VND đã được chấp nhận và đặt giữ nhưng chưa ghi sổ:

| Chỉ tiêu | Trước giữ | Sau giữ, trước ghi sổ |
|---|---:|---:|
| Số dư sổ cái | 20.000.000 VND | 20.000.000 VND |
| Khoản giữ cho lệnh | 0 VND | 5.000.000 VND |
| Số dư khả dụng | 20.000.000 VND | 15.000.000 VND |

Khi ghi sổ thành công, số dư sổ cái giảm còn 15.000.000 VND và khoản giữ của lệnh được giải phóng/chuyển hóa. Số dư khả dụng vẫn là 15.000.000 VND. Nếu vừa ghi Nợ 5.000.000 VND vừa giữ nguyên khoản giữ 5.000.000 VND, khả dụng sẽ bị giảm sai xuống 10.000.000 VND.

### 5.4. Phí chuyển tiền

Nếu sản phẩm có phí, phải xác định bên chịu phí, thời điểm thu, biểu phí và thuế liên quan. Ví dụ A chuyển 5.000.000 VND, phí 5.000 VND thu riêng từ A:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi A | 5.005.000 VND | |
| Tiền gửi B | | 5.000.000 VND |
| Thu nhập phí/thuế phải nộp theo quy trình | | 5.000 VND |

Số dư A giảm tổng cộng 5.005.000 VND; B tăng 5.000.000 VND. Nếu phí được thu từ người nhận hoặc được miễn, bút toán và số tiền thay đổi tương ứng. Không trừ phí khỏi số tiền người nhận khi lệnh ghi rõ người nhận phải nhận đủ, trừ khi biểu phí/thỏa thuận cho phép.

### 5.5. Chuyển giữa hai loại tiền khác nhau

Nếu tài khoản nguồn và đích khác loại tiền, đây là giao dịch có chuyển đổi ngoại tệ. Phải xác định tỷ giá, nguồn tỷ giá, thời điểm chốt, phí/spread, số tiền quy đổi, cách làm tròn và điều kiện hủy báo giá. Không áp dụng bút toán chuyển ngang cùng một số tiền giữa hai loại tiền.

Ví dụ A chuyển VND sang tài khoản USD của B. Ngân hàng ghi giảm VND theo số tiền nguồn và ghi tăng USD theo số tiền quy đổi; phần chênh lệch tỷ giá/phí được hạch toán theo quy trình kinh doanh ngoại hối. Khách hàng phải được thông báo tỷ giá và số tiền nhận trước khi xác nhận. Nếu báo giá hết hạn, phải lấy báo giá mới và yêu cầu xác nhận lại khi điều khoản yêu cầu.

## 6. Quy tắc đặc thù theo trạng thái tài khoản

### 6.1. Tài khoản nguồn bị hạn chế

Nếu tài khoản nguồn bị khóa ghi nợ, phong tỏa hoặc hạn chế giao dịch, ngân hàng phải xác định phạm vi. Lệnh chuyển có thể bị từ chối toàn bộ, bị chặn một phần hoặc cần phê duyệt theo căn cứ. Không được bỏ qua hạn chế vì người lập lệnh là chủ tài khoản.

Nếu chỉ một số tiền bị phong tỏa, phần khả dụng còn lại có thể được dùng nếu pháp luật, lệnh và chính sách cho phép. Hệ thống phải tính số tiền có thể chuyển sau khi trừ đúng các khoản hạn chế và không dùng cùng một phần tiền vừa để bảo đảm lệnh phong tỏa vừa để chuyển đi.

### 6.2. Tài khoản đích bị hạn chế nhận tiền

Nếu tài khoản đích đóng hoặc bị chặn ghi có, ngân hàng phải từ chối lệnh trước khi ghi sổ nếu có thể. Nếu lệnh đã ghi Nợ nguồn nhưng ghi Có đích thất bại, ngân hàng phải đưa giao dịch vào xử lý ngoại lệ và hoàn lại nguồn theo cơ chế bút toán đối ứng, không để tiền biến mất ở trạng thái trung gian.

Nếu tài khoản đích chỉ bị khóa ghi nợ nhưng được phép nhận tiền, có thể ghi có theo chính sách. Số dư sổ cái tăng nhưng khả năng sử dụng phụ thuộc hạn chế. Cần phân biệt quyền nhận tiền và quyền sử dụng tiền.

### 6.3. Tài khoản nguồn hoặc đích đã đóng

Tài khoản nguồn đã đóng không được dùng để khởi tạo lệnh mới. Nếu lệnh đã được chấp nhận trước khi đóng nhưng chưa ghi sổ, phải áp dụng quy tắc xử lý lệnh đang tồn tại và mốc đóng có hiệu lực. Tài khoản đích đã đóng không được ghi có như tài khoản hoạt động; giao dịch cần bị từ chối hoặc xử lý qua tài khoản chờ/trả lại theo quy trình.

Không tự mở lại tài khoản hoặc chuyển tiền sang tài khoản khác của cùng khách hàng chỉ vì tài khoản đích đóng. Mọi thay đổi người nhận phải có chỉ thị hợp lệ và xác thực lại.

### 6.4. Tài khoản đồng sở hữu và người được ủy quyền

Với tài khoản đồng sở hữu, cần áp dụng quy tắc chữ ký và quyền định đoạt đã đăng ký. Một người đồng sở hữu không mặc nhiên có quyền chuyển toàn bộ số dư nếu điều khoản yêu cầu đồng ý của nhiều người. Với người được ủy quyền, phạm vi ủy quyền phải bao gồm quyền lập/phê duyệt chuyển tiền và còn hiệu lực.

Tài khoản đích đồng sở hữu có thể nhận tiền nhưng quyền rút/sử dụng sau đó phụ thuộc thỏa thuận. Ngân hàng cần xác định người thụ hưởng theo tài khoản, không chỉ theo một cá nhân được ghi trong nội dung chuyển tiền.

### 6.5. Chuyển tiền sang khoản vay hoặc thẻ tín dụng

Nếu đích là tài khoản thu nợ hoặc tài khoản thẻ, giao dịch có thể được xử lý như thanh toán nghĩa vụ thay vì tăng số dư tiền gửi. Ngân hàng phải xác định số tiền được phân bổ vào gốc, lãi, phí, phạt và khoản đến hạn theo hợp đồng và thứ tự thu nợ. Số tiền chuyển vào không nhất thiết làm giảm gốc vay ngay nếu còn phí/lãi đến hạn hoặc khoản đang chờ phân bổ.

Nếu khách hàng chuyển dư, phần dư có thể được xử lý theo quy tắc sản phẩm: giữ trên tài khoản thanh toán, ghi nhận số dư có trên thẻ hoặc hoàn lại. Không tự ghi Có tiền gửi khách hàng như một tài khoản thanh toán nếu đích là tài khoản khoản vay.

## 7. Lệnh hẹn ngày và lệnh chuyển định kỳ

### 7.1. Lệnh hẹn ngày

Lệnh hẹn ngày được khách hàng tạo trước nhưng chỉ thực hiện vào ngày có hiệu lực trong tương lai. Việc tạo lệnh không mặc nhiên làm giảm số dư. Ngân hàng cần quy định có giữ tiền ngay khi lập lệnh hay chỉ kiểm tra/giữ tại ngày thực hiện.

Nếu giữ tiền từ ngày lập, phải thông báo số tiền bị giữ, thời hạn và điều kiện giải phóng. Nếu không giữ trước, đến ngày thực hiện phải kiểm tra lại số dư, hạn mức, trạng thái nguồn/đích và quyền phê duyệt. Nếu không đủ điều kiện, lệnh bị từ chối hoặc chờ theo quy tắc đã công bố.

### 7.2. Lệnh định kỳ

Lệnh định kỳ là chỉ thị lặp theo lịch, ví dụ chuyển 2.000.000 VND mỗi tháng từ tài khoản lương sang tài khoản tiết kiệm. Mỗi lần thực hiện là một lần phát sinh giao dịch riêng, có mã giao dịch và ngày giá trị riêng, nhưng phải liên kết với chỉ thị định kỳ gốc.

Nếu một kỳ bị từ chối do không đủ số dư, không tự động ghi nợ vào kỳ sau hai lần nếu chính sách không quy định. Nếu ngân hàng thử lại theo lịch, cần lưu số lần thử và mã lần thực hiện. Khách hàng phải có thể sửa/hủy chỉ thị định kỳ theo quy trình; sửa số tiền hoặc tài khoản đích có thể cần xác thực/phê duyệt lại.

### 7.3. Đến ngày thực hiện phải kiểm tra lại

Trước khi chạy lệnh hẹn ngày/định kỳ, ngân hàng cần xác minh:

- Chỉ thị còn hiệu lực, chưa bị hủy hoặc hết hạn.
- Tài khoản nguồn và đích còn hoạt động, đủ quyền ghi nợ/ghi có.
- Số dư khả dụng và hạn mức đủ cho số tiền cộng phí.
- Người lập/người duyệt và điều kiện phê duyệt còn hợp lệ.
- Không có phong tỏa hoặc cảnh báo mới ngăn giao dịch.
- Tỷ giá/báo giá còn hiệu lực nếu có chuyển đổi tiền tệ.

Không dùng kết quả kiểm tra tại ngày lập lệnh làm căn cứ duy nhất cho giao dịch ở ngày tương lai.

## 8. Từ chối, hủy, đảo và hoàn tiền

### 8.1. Từ chối trước ghi sổ

Nếu phát hiện tài khoản không hợp lệ, thiếu số dư, vượt hạn mức, thiếu phê duyệt hoặc vi phạm điều kiện sản phẩm trước khi ghi sổ, ngân hàng từ chối lệnh. Nếu đã đặt giữ tiền, phải giải phóng khoản giữ. Số dư sổ cái của hai tài khoản không thay đổi.

Thông báo từ chối cần có mã lý do phù hợp, thời điểm và mã lệnh để khách hàng tra cứu. Không tiết lộ chi tiết kiểm soát nội bộ bị hạn chế.

### 8.2. Hủy lệnh khi chưa ghi sổ

Khách hàng có thể yêu cầu hủy khi lệnh còn ở trạng thái có thể hủy, ví dụ đang chờ phê duyệt hoặc đang giữ tiền nhưng chưa vào giai đoạn ghi sổ không thể dừng. Ngân hàng phải xác định trạng thái thực tế trước khi chấp nhận hủy.

Nếu lệnh đã `COMPLETED`, không thể chỉ đổi trạng thái thành `CANCELLED` và xóa tác động số dư. Cần thực hiện giao dịch đảo/hoàn riêng theo căn cứ và quy trình.

### 8.3. Đảo giao dịch đã ghi sổ

Đảo là một giao dịch mới có bút toán ngược, liên kết với giao dịch gốc. Ví dụ lệnh gốc ghi Nợ A 5.000.000 VND và ghi Có B 5.000.000 VND; bút toán đảo ghi Nợ B 5.000.000 VND và ghi Có A 5.000.000 VND, nếu có căn cứ và đủ điều kiện thu hồi.

Nếu B đã rút hoặc chuyển tiếp số tiền, tài khoản B có thể không còn đủ số dư để đảo. Ngân hàng phải áp dụng quy trình tra soát/thu hồi, xác minh quyền, thỏa thuận và căn cứ pháp lý; không tự ghi nợ tài khoản B chỉ vì A báo chuyển nhầm. Trạng thái gốc vẫn phải được giữ để kiểm toán.

### 8.4. Chuyển nhầm người nhận

Khi khách hàng báo chuyển nhầm, ngân hàng tra cứu lệnh, xác định đã hoàn tất chưa và liên hệ/tra soát theo quy trình. Nếu lệnh chưa ghi sổ, có thể hủy và giải phóng tiền. Nếu đã ghi có đúng tài khoản mà khách hàng đã xác nhận, việc hoàn trả thường cần sự đồng ý của người nhận hoặc căn cứ pháp lý khác. Ngân hàng không được tùy tiện rút tiền khỏi tài khoản người nhận.

### 8.5. Giao dịch ghi Nợ nguồn nhưng ghi Có đích lỗi

Đây là ngoại lệ nghiêm trọng. Hệ thống phải xác định bút toán nào đã được ghi nhận, giao dịch có được commit hoàn tất hay chưa và tài khoản trung gian nào đang giữ nghĩa vụ. Nếu không thể hoàn tất cả hai phía, ngân hàng phải thực hiện bút toán bù/đảo theo quy trình để bảo đảm không mất tiền và không tạo tiền hai lần.

Không yêu cầu khách hàng lập lệnh mới để bù cho giao dịch lỗi khi trạng thái lệnh gốc chưa rõ. Trước hết phải tra cứu và xử lý chính mã giao dịch gốc.

## 9. Phân biệt retry cùng lệnh với hai lệnh độc lập

### 9.1. Một lệnh được gửi lại

Ứng dụng hoặc kênh doanh nghiệp có thể gửi lại cùng yêu cầu khi không nhận được phản hồi. Nếu cùng mã yêu cầu ổn định và cùng nội dung, đó là một giao dịch. Ngân hàng tra cứu bản ghi gốc và trả lại trạng thái hiện tại.

Retry không được:

- Tạo thêm một khoản giữ tiền.
- Ghi Nợ tài khoản nguồn lần thứ hai.
- Ghi Có tài khoản đích lần thứ hai.
- Thu phí thêm lần nữa.
- Tiêu thụ hạn mức giao dịch thêm lần nữa.
- Tạo thông báo hoàn tất thứ hai làm khách hàng hiểu là có hai khoản chuyển.

Nếu cùng mã nhưng tài khoản nguồn, tài khoản đích, số tiền hoặc loại tiền khác, ngân hàng phải báo xung đột dữ liệu và tra soát. Không âm thầm cập nhật lệnh gốc bằng dữ liệu mới.

### 9.2. Hai lệnh hợp lệ độc lập

Hai lệnh có mã khác nhau và được khách hàng lập/phê duyệt độc lập phải được xử lý riêng. Ví dụ A có 10.000.000 VND khả dụng và lập hai lệnh riêng, mỗi lệnh 4.000.000 VND, cùng chuyển tới B. Nếu cả hai lệnh đều hợp lệ, được xác thực và nằm trong hạn mức, ngân hàng có thể chấp nhận cả hai. Tổng số tiền bị giữ là 8.000.000 VND; khả dụng còn 2.000.000 VND trước khi ghi sổ.

Không tự động coi hai lệnh là trùng chỉ vì cùng nguồn, đích, số tiền và thời điểm gần nhau. Nếu khách hàng không chủ ý lập lệnh thứ hai, xử lý theo quy trình khiếu nại và bằng chứng xác thực; không xóa giao dịch độc lập khỏi lịch sử.

### 9.3. Bảng phân biệt

| Tình huống | Cách nhận diện | Kết quả nghiệp vụ |
|---|---|---|
| Cùng mã, cùng nội dung, gửi lại sau timeout | Một chỉ thị đã có hồ sơ | Trả trạng thái gốc; chỉ một lần giữ, ghi Nợ, ghi Có và thu phí |
| Cùng mã nhưng số tiền hoặc người nhận thay đổi | Xung đột dữ liệu | Không tạo lệnh mới; yêu cầu xác minh/cấp mã mới theo quy trình |
| Hai mã khác nhau, hai chỉ thị độc lập | Hai lệnh riêng | Kiểm tra số dư/hạn mức cho cả hai; có thể ghi nhận cả hai nếu đủ điều kiện |
| Hai lệnh độc lập đồng thời cạnh tranh số dư | Hai mã riêng nhưng cùng sử dụng một nguồn | Phân bổ/giữ nhất quán; tổng không vượt khả dụng và hạn mức |
| Không rõ lệnh cũ đã ghi sổ chưa | Timeout hoặc phản hồi mất | Tra cứu trạng thái và bút toán trước khi retry; không ghi Nợ lần nữa |

### 9.4. Lệnh định kỳ và mã lần thực hiện

Chỉ thị định kỳ gốc có thể tạo nhiều lần chuyển trong các kỳ khác nhau. Mỗi kỳ phải có mã thực hiện riêng, đồng thời lưu mã chỉ thị định kỳ và kỳ thanh toán. Gửi lại cùng mã của một kỳ là retry; kỳ tháng sau có mã mới là một giao dịch độc lập, dù số tiền và tài khoản giống hệt.

## 10. Xử lý nhiều lệnh đồng thời trên một tài khoản nguồn

### 10.1. Không để nhiều lệnh cùng dùng một số dư

Giả sử A có 7.000.000 VND khả dụng. Hai lệnh độc lập cùng được gửi gần như đồng thời, mỗi lệnh 5.000.000 VND. Nếu cả hai cùng kiểm tra số dư trước khi lệnh nào đặt giữ, hệ thống có thể chấp nhận cả hai và làm tổng số tiền cam kết vượt 7.000.000 VND.

Ngân hàng phải bảo đảm việc kiểm tra số dư, kiểm tra hạn mức và giữ tiền được thực hiện nhất quán trên tài khoản. Có thể chấp nhận một lệnh 5.000.000 VND và từ chối lệnh còn lại do chỉ còn 2.000.000 VND. Thứ tự chấp nhận phải theo quy tắc công bố như thứ tự tiếp nhận hoặc mức ưu tiên sản phẩm; không được tùy tiện chọn lệnh sau.

### 10.2. Lệnh cùng khách hàng nhưng khác tài khoản nguồn

Nếu khách hàng có hai tài khoản nguồn riêng, số dư khả dụng và hạn mức phải được kiểm tra theo từng tài khoản và theo hạn mức tổng của khách hàng nếu chính sách quy định. Không lấy số dư ở tài khoản thứ hai để bù cho tài khoản thứ nhất nếu không có thấu chi/chuyển nguồn hợp lệ.

### 10.3. Lệnh theo lô

Với lệnh chuyển theo lô của doanh nghiệp, phải xác định cơ chế xử lý toàn bộ lô hay từng dòng. Nếu lô có 100 giao dịch và một dòng không hợp lệ, chính sách có thể cho phép các dòng hợp lệ tiếp tục hoặc yêu cầu từ chối cả lô. Kết quả phải thể hiện rõ dòng nào được ghi sổ, dòng nào bị từ chối, tổng số tiền đã ghi Nợ/Có, phí và số dư còn lại.

Không để giao diện hiển thị “lô thành công” khi chỉ một phần dòng đã hoàn tất mà không nêu số lượng và tổng giá trị thành công/thất bại.

## 11. Chuyển đổi ngoại tệ và sản phẩm đích đặc biệt

### 11.1. Chuyển giữa hai tài khoản khác loại tiền

Giao dịch cần có báo giá/tỷ giá, thời hạn hiệu lực, số tiền nguồn, số tiền đích, phí và cách làm tròn. Khách hàng xác nhận số tiền nhận trước khi lệnh được thực hiện. Nếu tỷ giá thay đổi hoặc báo giá hết hạn, ngân hàng lấy báo giá mới và yêu cầu xác nhận lại theo chính sách.

Đối soát cần kiểm tra cả hai chân tiền tệ và chênh lệch tỷ giá. Không so sánh số tiền VND và USD như cùng một đơn vị để kết luận bút toán cân bằng; phải dùng tài khoản ngoại tệ, tài khoản đối ứng và quy tắc quy đổi kế toán.

### 11.2. Chuyển vào tài khoản tiết kiệm

Nếu tài khoản đích là tiền gửi tiết kiệm không kỳ hạn hoặc khoản tiền gửi mới, ngân hàng phải xác định ngày giá trị, lãi suất, điều kiện nộp thêm và việc có tạo hợp đồng/chứng chỉ mới không. Ngày bắt đầu hưởng lãi không nhất thiết là thời điểm lệnh được tạo; phải theo ngày giá trị và điều khoản sản phẩm.

### 11.3. Chuyển để trả nợ hoặc thanh toán thẻ

Khi đích là khoản vay hoặc thẻ tín dụng, số tiền được phân bổ theo thứ tự thu nợ và quy tắc sản phẩm. Ví dụ số tiền có thể được phân bổ vào phí đến hạn, lãi, gốc hoặc khoản quá hạn theo hợp đồng. Kết quả phải cho khách hàng biết số tiền đã thanh toán, dư nợ còn lại, phần chưa phân bổ và ngày giá trị.

Nếu tài khoản đích chỉ là tài khoản trung gian thu nợ, không được báo khách hàng rằng dư nợ đã giảm hoàn tất cho đến khi phân bổ thành công.

## 12. Đối soát cuối ngày và xử lý giao dịch chưa rõ kết quả

### 12.1. Các nguồn cần đối chiếu

Đối soát chuyển nội bộ cần liên kết:

- Nhật ký lệnh từ kênh khởi tạo.
- Bản ghi giao dịch trong hệ thống ngân hàng lõi.
- Bút toán Nợ tài khoản nguồn và Có tài khoản đích.
- Bản ghi hold/reservation và trạng thái giải phóng.
- Sổ cái tổng hợp và sổ phụ tiền gửi.
- Sổ phí/thuế và sổ tỷ giá nếu có.
- Lịch sử xác thực, phê duyệt và thông báo.

Mỗi nguồn có thể cập nhật ở thời điểm khác nhau. Mã giao dịch gốc phải giúp tra cứu xuyên suốt, kể cả khi phản hồi tới ứng dụng bị mất.

### 12.2. Các tình huống lệch

| Tình huống | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Đã ghi Nợ nguồn, chưa ghi Có đích | Nguồn giảm nhưng đích chưa tăng | Tra cứu bút toán và trạng thái commit; hoàn tất chân Có hoặc đảo chân Nợ theo quy trình |
| Đã ghi Có đích, chưa ghi Nợ nguồn | Đích tăng nhưng nguồn chưa giảm | Khóa xử lý tiếp theo, kiểm tra bút toán; ghi Nợ/đảo Có theo quyết định được duyệt để tránh tạo tiền |
| Cả hai bút toán đã ghi nhưng phản hồi timeout | Sổ cái đúng, kênh hiển thị pending | Gửi lại phản hồi theo cùng mã; không thực hiện giao dịch lần hai |
| Có hold nhưng lệnh bị từ chối | Khả dụng giảm dù lệnh không thành công | Giải phóng hold đúng mã và đối chiếu số dư khả dụng |
| Đã ghi sổ nhưng hold còn nguyên | Khả dụng giảm hai lần | Giải phóng/chuyển hóa hold theo bút toán gốc |
| Lệnh cùng mã xuất hiện nhiều lần | Có thể retry hoặc ghi nhận lặp | Chỉ giữ một giao dịch; đối chiếu một lần Nợ/Có |
| Hai mã khác nhau cùng số tiền | Có thể là hai lệnh hợp lệ | Kiểm tra từng chỉ thị; không tự động loại một lệnh |
| Phí bị thu hai lần | Hai bút toán phí cùng tham chiếu | Xác định khoản phí hợp lệ; điều chỉnh khoản trùng có phê duyệt |
| Tài khoản đích bị đóng giữa lúc kiểm tra và ghi sổ | Trạng thái thay đổi trước commit | Áp dụng mốc hiệu lực và kiểm tra lại; không ghi Có vào tài khoản không đủ điều kiện |

### 12.3. Xử lý timeout

Timeout chỉ cho biết kênh chưa nhận được phản hồi trong thời gian chờ; không chứng minh lệnh thất bại. Ngân hàng phải tra cứu theo mã lệnh trong hệ thống giao dịch và sổ cái trước khi cho phép gửi lại.

- Nếu lệnh đã `COMPLETED`, trả trạng thái hoàn tất và mã tham chiếu; không ghi sổ lại.
- Nếu lệnh đang `PENDING_APPROVAL` hoặc `RESERVED`, trả đúng trạng thái; không tạo thêm hold.
- Nếu lệnh chưa được tiếp nhận và chưa có bản ghi, cho phép gửi lại theo cơ chế mã yêu cầu ổn định.
- Nếu trạng thái ghi sổ chưa rõ, đưa vào hàng đợi tra soát; không tạo lệnh mới để thay thế.

### 12.4. Đối soát cuối ngày

Cuối ngày, tổng giá trị chuyển nội bộ đã hoàn tất phải khớp giữa tổng ghi Nợ nguồn và tổng ghi Có đích, có điều chỉnh phí/tỷ giá/tài khoản trung gian theo đúng bản chất. Các lệnh pending phải được phân loại theo trạng thái và chuyển tiếp sang ngày sau, không tự đóng vì hết ngày.

Báo cáo tối thiểu gồm số lượng và giá trị lệnh tiếp nhận, chờ phê duyệt, đã giữ tiền, đang ghi sổ, hoàn tất, từ chối, hết hạn, đảo/hoàn và chưa rõ kết quả. Mỗi khoản ngoại lệ cần có mã giao dịch, tài khoản nguồn/đích, số tiền, tuổi khoản, lý do, người phụ trách và hành động kế tiếp.

## 13. Yêu cầu khi tải giao dịch cao

### 13.1. Độ trễ theo từng mốc

Không đo duy nhất thời gian từ lúc khách hàng bấm chuyển đến lúc màn hình báo thành công. Cần đo riêng:

- Thời gian tiếp nhận và xác thực lệnh.
- Thời gian tra cứu tài khoản nguồn/đích và trạng thái hạn chế.
- Thời gian kiểm tra số dư khả dụng, hạn mức và quyền phê duyệt.
- Thời gian đặt giữ tiền và phản ánh khả dụng.
- Thời gian ghi Nợ/Có và đồng bộ số dư hai tài khoản.
- Thời gian gửi phản hồi và cập nhật lịch sử trên kênh.
- Thời gian tra soát, đảo/hoàn và đóng ngoại lệ.

Chỉ tiêu thông lượng đỉnh, độ trễ p95/p99, tỷ lệ timeout và tuổi giao dịch chưa rõ kết quả phải được xác định theo kênh, loại tài khoản và quy mô giao dịch. Không tự đặt một ngưỡng chung khi chưa có cam kết sản phẩm được phê duyệt.

### 13.2. Tính đúng của số dư khi nhiều lệnh đồng thời

Khi nhiều lệnh cùng sử dụng một tài khoản nguồn, tổng tiền giữ và ghi Nợ của các lệnh đã chấp nhận không được vượt số dư khả dụng cộng hạn mức được phép. Việc kiểm tra và giữ phải được xử lý nhất quán trên tài khoản. Khi hold chuyển thành bút toán, không giảm khả dụng hai lần.

Nếu tài khoản nguồn có 10.000.000 VND khả dụng và đồng thời nhận ba lệnh độc lập 4.000.000 VND, hệ thống không được chấp nhận cả ba dựa trên cùng số dư ban đầu. Có thể chấp nhận hai lệnh đầu theo thứ tự đã xác định, tổng giữ 8.000.000 VND và từ chối lệnh thứ ba vì chỉ còn 2.000.000 VND.

### 13.3. Chống ghi Nợ/Có trùng

Một mã lệnh chỉ được tạo một giao dịch chuyển, một lần giữ tiền, một lần ghi Nợ nguồn, một lần ghi Có đích và một lần thu phí theo quy tắc. Hai mã lệnh độc lập phải được xử lý riêng. Việc chống trùng cần được bảo đảm tại điểm ghi nhận giao dịch và bút toán, không chỉ tại màn hình hoặc kênh nhận yêu cầu.

### 13.4. Đồng bộ trạng thái và đối soát

Nếu sổ cái đã ghi Nợ/Có nhưng ứng dụng chưa nhận phản hồi, trạng thái nghiệp vụ vẫn phải được tra cứu theo mã gốc. Retry chỉ cập nhật phản hồi. Nếu một chân bút toán chưa hoàn tất, giao dịch phải nằm trong hàng đợi ngoại lệ có kiểm soát, có thời hạn và người chịu trách nhiệm.

Tải cao không được làm mất lịch sử phê duyệt, làm trôi ngày giá trị, nhân đôi phí hoặc để số dư nguồn/đích không cân bằng. Hệ thống cần cảnh báo khi số lượng/giá trị lệnh `POSTING` hoặc chưa rõ kết quả vượt ngưỡng đã duyệt.

## 14. Hồ sơ và dấu vết kiểm toán

Mỗi lệnh chuyển tiền nội bộ phải có hồ sơ đủ để tái dựng chỉ thị, quyền thực hiện, tác động số dư và kết quả hai phía. Tối thiểu lưu:

| Nhóm dữ liệu | Nội dung |
|---|---|
| Lệnh | Mã yêu cầu, mã giao dịch nội bộ, mã tham chiếu, loại lệnh và kênh khởi tạo |
| Tài khoản | Tài khoản nguồn/đích, chủ tài khoản, loại tài khoản, loại tiền và trạng thái tại thời điểm xử lý |
| Chỉ thị | Số tiền, nội dung, mục đích, ngày giá trị, lịch hẹn/định kỳ và thông tin người nhận |
| Xác thực | Người lập, phương thức xác thực, thiết bị/kênh, thời điểm và kết quả |
| Phê duyệt | Người duyệt, cấp duyệt, hạn mức, thời điểm, nội dung được duyệt và lịch sử thay đổi |
| Số dư | Ledger/available trước và sau, khoản giữ, hạn mức sử dụng và hạn chế liên quan |
| Tài chính | Bút toán Nợ/Có, phí, thuế, tỷ giá, số tiền quy đổi và tài khoản trung gian nếu có |
| Trạng thái | Các mốc tiếp nhận, kiểm tra, giữ, ghi sổ, hoàn tất, từ chối, đảo/hoàn và phản hồi |
| Lịch sử | Các lần retry, xung đột dữ liệu, thay đổi, tra soát, người xử lý và quyết định |

Không ghi đè giao dịch gốc khi có đảo/hoàn. Bút toán đảo phải có mã riêng và liên kết giao dịch gốc. Nếu lệnh bị sửa trước khi ghi sổ, phải lưu nội dung trước/sau và xác thực/phê duyệt lại khi cần.

## 15. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận chuyển tiền nội bộ xử lý đúng hai tài khoản, số dư, hạn mức, phê duyệt và trạng thái. Hạn mức, phí, thời gian xử lý và quyền nhận tiền phải được cấu hình theo sản phẩm/kênh đã phê duyệt.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-IBT-01 | Chuyển 5.000.000 VND giữa hai tài khoản tiền gửi cùng ngân hàng, không phí | Ghi Nợ nguồn 5.000.000 và ghi Có đích 5.000.000; tổng hai số dư không đổi |
| BANK-IBT-02 | Tài khoản nguồn không tồn tại hoặc không thuộc người lập lệnh | Từ chối; không giữ tiền và không ghi sổ |
| BANK-IBT-03 | Tài khoản nguồn bị khóa ghi nợ | Từ chối/chuyển kiểm tra theo phạm vi khóa; không ghi Nợ trái phép |
| BANK-IBT-04 | Tài khoản đích đã đóng hoặc bị chặn ghi có | Không ghi Có đích; từ chối trước ghi sổ hoặc đưa vào xử lý ngoại lệ có kiểm soát |
| BANK-IBT-05 | Tài khoản đích chỉ bị hạn chế ghi nợ nhưng được phép nhận | Ghi Có nếu chính sách cho phép; khả năng sử dụng tiền phản ánh đúng hạn chế |
| BANK-IBT-06 | Số dư sổ cái đủ nhưng số dư khả dụng không đủ do hold/phong tỏa | Từ chối hoặc yêu cầu nguồn hợp lệ khác; không dùng phần đã bị hạn chế |
| BANK-IBT-07 | Lệnh nằm trong số dư nhưng vượt hạn mức ngày | Từ chối/chuyển phê duyệt theo chính sách; không ghi sổ khi chưa được duyệt |
| BANK-IBT-08 | Lệnh doanh nghiệp chưa đủ cấp phê duyệt | Giữ trạng thái chờ; không ghi Nợ nguồn hoặc ghi Có đích |
| BANK-IBT-09 | Lệnh được phê duyệt và đặt giữ 5.000.000 VND trên số dư 20.000.000 VND | Số dư sổ cái giữ nguyên; khả dụng giảm còn 15.000.000 VND |
| BANK-IBT-10 | Lệnh giữ tiền được ghi sổ thành công | Ghi Nợ nguồn và Có đích; giải phóng/chuyển hóa hold; khả dụng không bị trừ hai lần |
| BANK-IBT-11 | Lệnh bị từ chối sau khi đã đặt hold | Giải phóng đúng hold; sổ cái hai tài khoản không đổi |
| BANK-IBT-12 | Chuyển có phí 5.000 VND do người gửi chịu | Nguồn giảm 5.005.000, đích tăng 5.000.000, phí ghi nhận 5.000 theo biểu phí |
| BANK-IBT-13 | Chuyển cùng khách hàng giữa hai tài khoản khác nhau | Kiểm tra quyền và sản phẩm đích; ghi giảm nguồn và tăng đích đúng một lần |
| BANK-IBT-14 | Tài khoản nguồn và đích thực chất là cùng một tài khoản | Xử lý theo chính sách (từ chối/no-op); không tạo biến động số dư giả |
| BANK-IBT-15 | Chuyển giữa hai chi nhánh cùng ngân hàng | Xử lý như chuyển nội bộ; đối chiếu hai tài khoản và sổ cái, không tạo thanh toán liên ngân hàng |
| BANK-IBT-16 | Chuyển khác loại tiền có báo giá còn hiệu lực | Hiển thị tỷ giá, số tiền nguồn/đích, phí và ghi nhận đúng hai chân tiền tệ |
| BANK-IBT-17 | Báo giá ngoại tệ hết hạn trước xác nhận | Lấy báo giá mới và yêu cầu xác nhận lại theo chính sách; không dùng tỷ giá hết hạn |
| BANK-IBT-18 | Lệnh hẹn ngày đến ngày thực hiện | Kiểm tra lại trạng thái tài khoản, số dư, hạn mức và phê duyệt tại ngày thực hiện |
| BANK-IBT-19 | Lệnh định kỳ phát sinh một kỳ mới | Tạo mã giao dịch riêng cho kỳ; liên kết chỉ thị định kỳ gốc |
| BANK-IBT-20 | Cùng mã lệnh được gửi lại sau timeout | Trả trạng thái giao dịch gốc; không tạo hold, ghi Nợ, ghi Có hoặc phí lần hai |
| BANK-IBT-21 | Cùng mã lệnh nhưng số tiền/tài khoản đích thay đổi | Báo xung đột; không ghi đè lệnh gốc hoặc thực hiện dữ liệu mới |
| BANK-IBT-22 | Hai lệnh độc lập có hai mã khác nhau, mỗi lệnh 4.000.000 VND, nguồn khả dụng 10.000.000 VND | Có thể chấp nhận cả hai; tổng giữ/ghi Nợ 8.000.000 và khả dụng còn 2.000.000 VND |
| BANK-IBT-23 | Hai lệnh độc lập đồng thời cạnh tranh số dư không đủ | Tổng tiền giữ và ghi Nợ không vượt khả dụng cộng hạn mức được phép |
| BANK-IBT-24 | Ghi Nợ nguồn thành công nhưng ghi Có đích chưa hoàn tất | Chuyển ngoại lệ, truy vết bút toán và hoàn tất chân Có hoặc đảo theo phê duyệt; không mất tiền |
| BANK-IBT-25 | Ghi Có đích đã hoàn tất nhưng phản hồi tới ứng dụng timeout | Tra cứu trạng thái gốc và gửi lại phản hồi; không ghi Có lần hai |
| BANK-IBT-26 | Khách hàng yêu cầu hủy lệnh đang chờ phê duyệt | Hủy theo quyền; không phát sinh bút toán và giải phóng hold nếu có |
| BANK-IBT-27 | Khách hàng yêu cầu hủy sau khi lệnh đã hoàn tất | Không xóa giao dịch; xử lý đảo/hoàn riêng theo căn cứ và quyền thu hồi |
| BANK-IBT-28 | Khách hàng báo chuyển nhầm sau khi đích đã nhận tiền | Tra soát; không tự động ghi Nợ tài khoản đích nếu chưa có căn cứ |
| BANK-IBT-29 | Chuyển vào tài khoản vay/thẻ | Phân bổ vào gốc/lãi/phí theo quy tắc sản phẩm; không báo tăng tiền gửi nếu đích không phải tài khoản tiền gửi |
| BANK-IBT-30 | Đối soát cuối ngày các lệnh hoàn tất | Tổng ghi Nợ nguồn khớp tổng ghi Có đích sau khi loại trừ phí/tỷ giá và tài khoản đối ứng theo quy tắc |
| BANK-IBT-31 | Giao dịch pending hoặc chưa rõ kết quả khi đóng ngày | Chuyển trạng thái, mã tham chiếu, số tiền, tuổi khoản và người phụ trách sang ngày sau |
| BANK-IBT-32 | Tải giao dịch đạt đỉnh đã thống nhất | Đạt p95/p99 theo từng mốc; không sai số dư, ghi trùng hoặc mất giao dịch |
| BANK-IBT-33 | Tra cứu lịch sử một lệnh đã đảo | Hiển thị giao dịch gốc, bút toán đảo, lý do, người duyệt và số dư trước/sau |
| BANK-IBT-34 | Tài khoản đích bị đóng sau kiểm tra nhưng trước ghi sổ | Kiểm tra lại trạng thái theo mốc hiệu lực; không ghi Có trái quyền |

### Ví dụ kiểm tra tổng hợp

Tài khoản A có 10.000.000 VND khả dụng, không có khoản giữ và không có thấu chi. A tạo hai lệnh chuyển nội bộ độc lập tới tài khoản B, mỗi lệnh 4.000.000 VND, với hai mã lệnh khác nhau. Sau khi ngân hàng chấp nhận lệnh thứ nhất, ứng dụng không nhận được phản hồi và gửi lại cùng mã lệnh đó. Lệnh thứ hai được khách hàng xác nhận độc lập. Giả định cả hai lệnh đều hợp lệ, không phí, tài khoản B được phép nhận và hạn mức cho phép.

Kết quả cần quan sát:

1. Lần gửi đầu và lần retry của lệnh thứ nhất được nhận diện là cùng một giao dịch; chỉ giữ 4.000.000 VND một lần.
2. Lệnh thứ hai có mã khác và chỉ thị độc lập; ngân hàng kiểm tra riêng và giữ thêm 4.000.000 VND.
3. Tổng số tiền giữ là 8.000.000 VND; số dư sổ cái A vẫn 10.000.000 VND trong giai đoạn giữ, số dư khả dụng còn 2.000.000 VND.
4. Khi cả hai lệnh ghi sổ thành công, A giảm còn 2.000.000 VND và B tăng tổng cộng 8.000.000 VND. Mỗi lệnh có một bút toán Nợ/Có riêng.
5. Nếu phản hồi của lệnh thứ nhất tiếp tục timeout sau khi đã ghi sổ, ngân hàng chỉ trả lại trạng thái hoàn tất theo mã gốc; không ghi Nợ A hoặc ghi Có B lần thứ hai.
6. Nếu lệnh thứ hai bị từ chối trước ghi sổ, chỉ giải phóng khoản giữ 4.000.000 VND của lệnh thứ hai; lệnh thứ nhất vẫn được xử lý độc lập.
7. Đối soát cuối ngày thể hiện hai mã lệnh độc lập, một lần retry của lệnh thứ nhất, tổng số tiền đã chuyển thực tế và số dư cuối cùng của cả A và B.

Khi nghiệm thu, phải đối chiếu chỉ thị và xác thực của khách hàng, hai mã lệnh, khoản giữ, bút toán Nợ/Có, số dư sổ cái/khả dụng, hạn mức, phí và phản hồi trên kênh. Chỉ nhìn thấy một thông báo “chuyển thành công” trên ứng dụng không đủ để chứng minh cả hai tài khoản đã được ghi sổ đúng.
