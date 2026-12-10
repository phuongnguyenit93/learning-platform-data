# Phân tích điều kiện trước, điều kiện sau và bất biến

## Mục tiêu và phạm vi

Trong thiết kế kiểm thử, yêu cầu nghiệp vụ cần được diễn đạt thành những điều kiện có thể kiểm chứng. Ba khái niệm **điều kiện trước (precondition)**, **điều kiện sau (postcondition)** và **bất biến (invariant)** giúp xác định trạng thái nào cho phép một thao tác bắt đầu, kết quả nào phải được bảo đảm sau thao tác và thuộc tính nào phải luôn đúng trong suốt vòng đời của dữ liệu hoặc quy trình.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, phân tích ba khái niệm này là bước chuyển tiếp từ yêu cầu và quy tắc nghiệp vụ sang test case có đầu vào, kết quả mong đợi và liên kết truy vết. Việc phân tích rõ ràng giúp nhóm phát hiện yêu cầu thiếu điều kiện, mâu thuẫn giữa các quy tắc và các trường hợp lỗi dễ bị bỏ sót.

Sau bài học, người học có thể:

- Phân biệt điều kiện trước, điều kiện sau và bất biến.
- Xác định các điều kiện gắn với tác nhân, dữ liệu, trạng thái và môi trường.
- Viết hợp đồng cho một thao tác với kết quả thành công và trường hợp thất bại.
- Chuyển các điều kiện thành test case có dữ liệu, bước thực hiện và kết quả mong đợi.
- Dùng bất biến để kiểm tra tính nhất quán qua nhiều thao tác và chuyển trạng thái.
- Liên kết điều kiện với yêu cầu, rủi ro và bằng chứng kiểm thử.

## 1. Ba khái niệm nền tảng

### 1.1. Điều kiện trước (precondition)

Điều kiện trước là những điều phải đúng **trước khi một thao tác được thực hiện** để thao tác đó có thể chạy theo hợp đồng đã xác định. Điều kiện trước có thể liên quan đến:

- **Tác nhân và quyền:** người dùng đã đăng nhập, tài khoản đang hoạt động và có quyền thực hiện hành động.
- **Dữ liệu đầu vào:** trường bắt buộc có giá trị, kiểu dữ liệu và định dạng hợp lệ, số lượng nằm trong miền cho phép.
- **Trạng thái hiện tại:** đơn hàng đang chờ thanh toán, hồ sơ chưa bị khóa hoặc tài nguyên chưa được đặt chỗ.
- **Điều kiện nghiệp vụ:** hạn mức còn đủ, sản phẩm đang được bán, mã khuyến mãi còn hiệu lực.
- **Môi trường và phụ thuộc:** dịch vụ cần thiết sẵn sàng, cấu hình phù hợp hoặc phiên làm việc chưa hết hạn.

Ví dụ, thao tác “đặt hàng” có thể yêu cầu người dùng đã xác thực, giỏ hàng có ít nhất một sản phẩm, từng sản phẩm còn đủ tồn kho và địa chỉ giao hàng nằm trong vùng phục vụ.

Điều kiện trước cần được viết đủ cụ thể để người khác xác định được cách tạo dữ liệu thỏa mãn hoặc vi phạm điều kiện. Câu “người dùng hợp lệ” quá mơ hồ nếu chưa định nghĩa tài khoản hợp lệ là gì. Có thể tách thành: tài khoản tồn tại, đã xác thực, chưa bị khóa và có quyền tạo đơn hàng.

Điều kiện trước cũng xác định ranh giới trách nhiệm. Nếu một thao tác chỉ được gọi khi điều kiện trước đã đúng, hợp đồng có thể không cam kết kết quả nghiệp vụ khi điều kiện đó sai. Tuy nhiên, trong sản phẩm thực tế, yêu cầu thường cần quy định rõ hệ thống phải từ chối, trả mã lỗi nào và có được thay đổi dữ liệu hay không khi nhận đầu vào không hợp lệ. Đây là một phần quan trọng của thiết kế kiểm thử âm tính.

### 1.2. Điều kiện sau (postcondition)

Điều kiện sau là những điều phải đúng **sau khi thao tác hoàn tất**, với giả định điều kiện trước đã được đáp ứng và thao tác thực hiện theo hợp đồng. Điều kiện sau mô tả kết quả quan sát được, chẳng hạn:

- Giá trị trả về hoặc phản hồi API.
- Trạng thái mới của đối tượng.
- Dữ liệu được tạo, cập nhật hoặc giữ nguyên.
- Tác động lên tài nguyên liên quan.
- Sự kiện hoặc thông báo được phát ra.
- Các bảo đảm về tính nhất quán và tính duy nhất.

Ví dụ, khi đặt hàng thành công:

- Hệ thống trả về mã đơn hàng duy nhất.
- Đơn hàng được tạo với trạng thái **PENDING_PAYMENT**.
- Các dòng hàng lưu đúng sản phẩm, số lượng và đơn giá tại thời điểm đặt.
- Tổng tiền được tính theo quy tắc đã công bố.
- Số lượng hàng cần giao được giữ chỗ theo chính sách tồn kho.

Điều kiện sau nên mô tả kết quả có thể xác minh. “Đơn hàng được tạo thành công” chưa đủ chi tiết nếu không nêu trạng thái, mã định danh, tổng tiền và tác động tồn kho mong đợi.

Một thao tác có thể có **điều kiện sau khi thành công** và **điều kiện sau khi thất bại**. Ví dụ, nếu giỏ hàng không hợp lệ, hệ thống trả lỗi phù hợp, không tạo đơn và không giữ chỗ hàng. Điều kiện thất bại cần được ghi rõ trong yêu cầu vì không phải mọi lỗi đều có cùng tác động: một lỗi xác thực có thể không thay đổi dữ liệu, trong khi một yêu cầu bị gián đoạn sau khi đã ghi nhận giao dịch có thể cần cơ chế bù trừ hoặc tra cứu trạng thái.

Với thao tác bất đồng bộ, cần phân biệt kết quả tức thời và kết quả cuối cùng. API có thể trả về mã yêu cầu cùng trạng thái **PROCESSING**; điều kiện sau tức thời là yêu cầu đã được tiếp nhận, còn kết quả thanh toán cuối cùng chỉ được xác định sau khi nhận phản hồi từ cổng thanh toán hoặc xử lý sự kiện. Không nên yêu cầu trạng thái cuối cùng xuất hiện ngay nếu kiến trúc quy định xử lý bất đồng bộ.

### 1.3. Bất biến (invariant)

Bất biến là thuộc tính phải luôn đúng đối với mọi trạng thái hợp lệ của một đối tượng hoặc miền nghiệp vụ. Bất biến không chỉ gắn với một thao tác cụ thể; nó cần được duy trì khi các thao tác hợp lệ làm thay đổi trạng thái.

Ví dụ trong quản lý đơn hàng và tồn kho:

- Số lượng trên mỗi dòng đơn hàng phải là số nguyên dương.
- Tổng tiền không âm và bằng kết quả tính theo công thức nghiệp vụ.
- Số lượng tồn kho khả dụng không được âm.
- Mỗi đơn hàng có một mã định danh duy nhất.
- Trạng thái đơn hàng phải thuộc tập trạng thái được cho phép.
- Giao dịch thanh toán thành công phải tham chiếu đúng đơn hàng và số tiền của giao dịch đó.

Bất biến giúp phát hiện lỗi không chỉ ở đầu ra của một API mà còn ở dữ liệu sau một chuỗi thao tác. Ví dụ, thao tác hủy đơn có thể trả về thành công nhưng lại không giải phóng số lượng hàng đã giữ chỗ. Một test case chỉ kiểm tra phản hồi có thể bỏ sót lỗi; kiểm tra bất biến tồn kho sau khi hủy sẽ phát hiện vấn đề.

Bất biến cần được xác định ở đúng phạm vi. Một thuộc tính có thể là bất biến của từng dòng đơn hàng, của một đơn hàng, của toàn bộ kho hoặc của một quy trình thanh toán. Với hệ thống có giao dịch, cần xác định bất biến phải đúng ở mọi thời điểm hay tại mọi trạng thái đã được commit và quan sát từ bên ngoài. Hệ thống có thể có trạng thái trung gian nội bộ trong lúc giao dịch đang thực hiện, nhưng không được để trạng thái trung gian không hợp lệ bị công bố hoặc lưu bền vững trái với hợp đồng.

## 2. Mối quan hệ giữa điều kiện trước, điều kiện sau và bất biến

Ba khái niệm có liên quan nhưng trả lời các câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Thời điểm / phạm vi |
|---|---|---|
| Điều kiện trước | Điều gì phải đúng để bắt đầu thao tác? | Ngay trước thao tác. |
| Điều kiện sau | Điều gì phải đúng khi thao tác kết thúc? | Sau thao tác thành công hoặc thất bại theo hợp đồng. |
| Bất biến | Thuộc tính nào phải luôn đúng trong mọi trạng thái hợp lệ? | Xuyên suốt vòng đời đối tượng hoặc miền nghiệp vụ. |

Có thể biểu diễn hợp đồng của một thao tác bằng bộ ba Hoare:

\[
\{P\}\; Operation \;\{Q\}
\]

Trong đó P là điều kiện trước, Operation là thao tác và Q là điều kiện sau. Khi xét bất biến I, ta cần bảo đảm trạng thái ban đầu thỏa mãn I và sau mỗi thao tác hợp lệ, trạng thái mới vẫn thỏa mãn I. Có thể hình dung yêu cầu như sau:

\[
P \land I \quad\xrightarrow{\ Operation\ }\quad Q \land I
\]

Biểu thức này là cách mô hình hóa hợp đồng; nó không thay thế việc định nghĩa chi tiết lỗi, giao dịch, xử lý đồng thời hay kết quả bất đồng bộ. Trong thực tế, một thao tác có thể có nhiều điều kiện trước, nhiều kết quả sau và các điều kiện sau riêng cho từng nhánh.

Ví dụ thao tác “thanh toán đơn hàng”:

- **Điều kiện trước:** đơn hàng tồn tại, thuộc về người dùng hiện tại, đang ở trạng thái cho phép thanh toán, số tiền phải trả đã được xác định và phương thức thanh toán được hỗ trợ.
- **Điều kiện sau khi thành công:** có giao dịch thanh toán thành công liên kết với đúng đơn hàng; số tiền và đơn vị tiền tệ khớp; trạng thái đơn hàng được cập nhật theo quy trình.
- **Bất biến:** một giao dịch không được ghi nhận cho hai đơn hàng khác nhau; số tiền giao dịch không âm; mã giao dịch của nhà cung cấp được xử lý theo quy tắc duy nhất đã xác định.

Nếu điều kiện trước không đạt, thao tác phải theo nhánh từ chối đã được đặc tả. Nếu thanh toán thất bại, hệ thống cần giữ trạng thái và dữ liệu theo quy tắc lỗi. Nếu nhận cùng một thông báo thanh toán nhiều lần, bất biến về tính duy nhất và quy tắc chống xử lý lặp phải tiếp tục được duy trì.

## 3. Quy trình phân tích yêu cầu thành điều kiện

Nên phân tích theo từng thao tác hoặc sự kiện nghiệp vụ, thay vì chỉ đọc yêu cầu như một đoạn mô tả chung.

### Bước 1: Xác định tác nhân, mục tiêu và đối tượng

Làm rõ ai thực hiện hành động, hành động tác động lên đối tượng nào và kết quả nghiệp vụ cần đạt là gì.

Ví dụ:

- Tác nhân: khách hàng đã đăng nhập.
- Hành động: tạo đơn hàng từ giỏ hàng.
- Đối tượng: giỏ hàng, đơn hàng, sản phẩm, tồn kho và địa chỉ giao hàng.
- Mục tiêu: ghi nhận đơn hàng hợp lệ và giữ chỗ số lượng cần giao.

Nếu có nhiều tác nhân như khách hàng, nhân viên vận hành và hệ thống thanh toán, cần phân biệt quyền và trách nhiệm của từng bên.

### Bước 2: Xác định trạng thái ban đầu và điều kiện trước

Đặt câu hỏi: trước khi thao tác bắt đầu, điều gì phải đúng? Kiểm tra theo từng nhóm:

1. Tài khoản và quyền truy cập.
2. Dữ liệu bắt buộc và định dạng.
3. Trạng thái hiện tại của đối tượng.
4. Quy tắc nghiệp vụ và hạn mức.
5. Điều kiện từ hệ thống phụ thuộc.
6. Điều kiện về thời gian, phiên làm việc hoặc cấu hình.

Không gộp các điều kiện độc lập thành một câu chung. Việc tách điều kiện giúp thiết kế test case cho từng lớp hợp lệ và không hợp lệ, cũng như các tổ hợp có rủi ro.

### Bước 3: Xác định kết quả sau thao tác

Với mỗi nhánh thành công, thất bại và ngoại lệ, hãy hỏi:

- Phản hồi trả về là gì?
- Đối tượng chuyển sang trạng thái nào?
- Dữ liệu nào được tạo, cập nhật hoặc giữ nguyên?
- Tài nguyên liên quan thay đổi ra sao?
- Có sự kiện, thông báo hoặc tác động ngoài hệ thống không?
- Kết quả xuất hiện ngay hay sau xử lý bất đồng bộ?

Định nghĩa rõ điều kiện sau cho cả nhánh lỗi. Đặc biệt, xác định thao tác có tính nguyên tử hay không: nếu một bước trong quy trình thất bại, các thay đổi trước đó có phải được hoàn tác hay không.

### Bước 4: Tìm các bất biến

Xem xét dữ liệu và trạng thái sau nhiều thao tác khác nhau. Có thể dùng các câu hỏi:

- Giá trị nào không bao giờ được âm hoặc rỗng?
- Quan hệ nào giữa các trường phải luôn được giữ?
- Một định danh có được phép xuất hiện nhiều lần không?
- Trạng thái nào được phép chuyển sang trạng thái nào?
- Hai hệ thống phải thống nhất những dữ liệu nào?
- Điều gì phải đúng khi thao tác được gửi lặp hoặc thực hiện đồng thời?

Bất biến thường xuất hiện trong quy tắc dữ liệu, mô hình miền nghiệp vụ, ràng buộc cơ sở dữ liệu, hợp đồng API và quy định vận hành. Cần xác định nguồn có thẩm quyền khi các mô tả không thống nhất.

### Bước 5: Làm rõ trường hợp vi phạm và ngoại lệ

Không chỉ kiểm tra khi tất cả điều kiện đều đúng. Hãy phân tích:

- Một điều kiện không đạt.
- Nhiều điều kiện cùng không đạt.
- Dữ liệu thay đổi giữa lúc kiểm tra và lúc ghi nhận.
- Sự kiện đến trễ, lặp hoặc sai thứ tự.
- Dịch vụ phụ thuộc mất kết nối hoặc phản hồi chậm.
- Thao tác bị gửi đồng thời.
- Người dùng thử thực hiện hành động khi đối tượng đã chuyển trạng thái.

Với mỗi trường hợp, xác định kết quả mong đợi, mã lỗi hoặc thông báo, trạng thái cuối cùng và tác động phụ được phép.

### Bước 6: Chuyển thành điều kiện kiểm thử và liên kết truy vết

Mỗi điều kiện nên gắn với một mã yêu cầu hoặc quy tắc. Từ đó tạo test condition, test case và bằng chứng tương ứng. Khi một điều kiện thay đổi, liên kết truy vết giúp xác định các trường hợp cần cập nhật hoặc thực thi lại.

## 4. Ví dụ phân tích: tạo đơn hàng từ giỏ hàng

Giả sử hệ thống thương mại điện tử có quy tắc minh họa sau:

- Chỉ khách hàng đã đăng nhập và có tài khoản đang hoạt động mới được tạo đơn.
- Giỏ hàng phải có ít nhất một dòng hàng.
- Số lượng của mỗi dòng là số nguyên dương và không vượt quá số lượng có thể giữ chỗ.
- Địa chỉ giao hàng phải nằm trong vùng phục vụ.
- Giá bán được lấy từ dữ liệu có thẩm quyền phía máy chủ tại thời điểm tạo đơn.
- Khi tạo đơn thành công, hệ thống tạo đơn ở trạng thái **PENDING_PAYMENT** và giữ chỗ hàng một cách nhất quán.
- Tổng tiền được tính theo công thức: tiền hàng trừ giảm giá, cộng phí vận chuyển và thuế theo chính sách.

Các quy tắc này là giả định cho ví dụ học tập; dự án thực tế cần thay bằng chính sách và mã yêu cầu đã được phê duyệt.

### 4.1. Điều kiện trước

| ID | Điều kiện trước | Cách xác minh |
|---|---|---|
| P-01 | Người dùng đã xác thực. | Phiên hoặc token hợp lệ. |
| P-02 | Tài khoản đang hoạt động và có quyền tạo đơn. | Trạng thái tài khoản và quyền hiện tại. |
| P-03 | Giỏ hàng có ít nhất một dòng hàng. | Số dòng hàng lớn hơn hoặc bằng một. |
| P-04 | Mỗi sản phẩm còn được phép bán và số lượng yêu cầu là số nguyên dương. | Trạng thái sản phẩm và dữ liệu số lượng. |
| P-05 | Tồn kho có thể giữ chỗ đủ cho số lượng yêu cầu tại thời điểm ghi nhận. | Kiểm tra tồn kho theo cơ chế đồng bộ hoặc khóa phù hợp. |
| P-06 | Địa chỉ giao hàng hợp lệ và thuộc vùng phục vụ. | Kiểm tra cấu trúc địa chỉ và vùng giao hàng. |

Điều kiện P-05 cần được bảo đảm tại thời điểm cập nhật tồn kho, không chỉ ở thời điểm người dùng mở giỏ hàng. Nếu hai khách hàng cùng đặt sản phẩm cuối cùng, một lần kiểm tra tồn kho trước đó có thể trở nên lỗi thời. Do đó, thao tác giữ chỗ cần xử lý đồng thời theo cơ chế phù hợp và bảo vệ bất biến tồn kho.

### 4.2. Điều kiện sau

| ID | Điều kiện sau khi tạo đơn thành công | Cách xác minh |
|---|---|---|
| Q-01 | Một đơn hàng mới có mã định danh duy nhất được tạo. | Phản hồi và bản ghi đơn hàng. |
| Q-02 | Trạng thái ban đầu của đơn hàng là **PENDING_PAYMENT**. | Trạng thái lưu trữ và phản hồi. |
| Q-03 | Các dòng hàng lưu đúng sản phẩm, số lượng và đơn giá được máy chủ xác nhận. | Đối chiếu chi tiết đơn hàng với dữ liệu nguồn tại thời điểm đặt. |
| Q-04 | Tổng tiền khớp công thức và quy tắc làm tròn đã quy định. | Tính độc lập từ các thành phần tiền. |
| Q-05 | Số lượng cần giao được giữ chỗ đúng một lần theo chính sách tồn kho. | Đối chiếu số lượng giữ chỗ trước và sau thao tác. |

Điều kiện sau khi thất bại cần được quy định riêng. Ví dụ, nếu giỏ hàng không có dòng hàng, hệ thống trả lỗi xác thực, không tạo đơn và không thay đổi số lượng giữ chỗ. Nếu lỗi xảy ra khi ghi nhận đơn sau khi đã giữ chỗ, yêu cầu cần xác định việc hoàn tác hoặc bù trừ để tránh giữ hàng mà không có đơn hợp lệ.

### 4.3. Bất biến

| ID | Bất biến | Ý nghĩa kiểm thử |
|---|---|---|
| I-01 | Số lượng mỗi dòng đơn hàng là số nguyên dương. | Không có dòng hàng với số lượng 0, âm hoặc phân số. |
| I-02 | Tổng tiền đơn hàng không âm và khớp công thức đã thống nhất. | Không có sai lệch giữa chi tiết và tổng tiền. |
| I-03 | Tồn kho khả dụng không âm. | Không giữ chỗ vượt số lượng có thể cung cấp. |
| I-04 | Mỗi mã đơn hàng tham chiếu đến đúng một đơn hàng. | Không tạo hai đơn khác nhau có cùng mã định danh. |
| I-05 | Trạng thái đơn hàng thuộc tập trạng thái hợp lệ và chỉ chuyển theo các quy tắc được phép. | Không xuất hiện trạng thái lạ hoặc chuyển trạng thái trái quy trình. |
| I-06 | Giao dịch thanh toán thành công tham chiếu đúng đơn hàng và số tiền phải thanh toán. | Không ghi nhận thanh toán nhầm đơn hoặc sai số tiền. |
| I-07 | Trong phạm vi khóa idempotency đã quy định, gửi lại cùng một yêu cầu không tạo thêm đơn hoặc tác động giữ chỗ trùng. | Đối chiếu số đơn và số lượng giữ chỗ sau các lần gửi lặp. |

Với I-03, nhóm cần định nghĩa rõ cách tính tồn kho. Nếu on_hand là số lượng thực có và reserved là số lượng đã giữ chỗ, một biểu thức kiểm tra có thể là:

\[
available = on\_hand - reserved \geq 0
\]

Nếu hệ thống có thêm hàng đang vận chuyển, hàng lỗi hoặc nhiều kho, công thức phải phản ánh chính sách phân bổ thực tế. Không tự suy ra công thức từ tên trường dữ liệu.

Với I-02, cần làm rõ thứ tự tính giảm giá, thuế, phí vận chuyển và quy tắc làm tròn. Ví dụ:

\[
total = subtotal - discount + shippingFee + tax
\]

Công thức chỉ đúng nếu chính sách nghiệp vụ quy định các thành phần này theo đúng thứ tự và cách tính. Test case phải dùng quy tắc được phê duyệt làm nguồn chuẩn.

## 5. Chuyển điều kiện thành test case

Sau khi có P, Q và I, hãy xây dựng các test case theo ba hướng:

1. **Kiểm tra điều kiện trước:** tạo trạng thái và dữ liệu thỏa mãn hoặc vi phạm từng điều kiện.
2. **Kiểm tra điều kiện sau:** thực hiện thao tác hợp lệ rồi xác minh phản hồi, dữ liệu và tác động.
3. **Kiểm tra bất biến:** xác minh thuộc tính vẫn đúng trước và sau một hoặc nhiều thao tác, kể cả khi có lỗi, lặp hoặc đồng thời.

Ví dụ test case:

| Test case ID | Mục tiêu / dữ liệu | Kết quả mong đợi |
|---|---|---|
| TC-ORD-001 | Tài khoản hoạt động, giỏ hàng có một sản phẩm, tồn kho đủ, địa chỉ hợp lệ. | Đơn hàng được tạo; trạng thái **PENDING_PAYMENT**; chi tiết và tổng tiền chính xác. |
| TC-ORD-002 | Người dùng chưa xác thực gửi yêu cầu tạo đơn. | Yêu cầu bị từ chối theo hợp đồng xác thực; không tạo đơn và không giữ chỗ hàng. |
| TC-ORD-003 | Giỏ hàng rỗng. | Trả lỗi nghiệp vụ phù hợp; không tạo đơn; tồn kho giữ chỗ không thay đổi. |
| TC-ORD-004 | Số lượng yêu cầu bằng đúng số lượng có thể giữ chỗ. | Tạo đơn thành công; số lượng được giữ chỗ đúng bằng yêu cầu; tồn kho khả dụng không âm. |
| TC-ORD-005 | Số lượng yêu cầu lớn hơn tồn kho có thể giữ chỗ một đơn vị. | Từ chối theo quy tắc tồn kho; không tạo đơn hợp lệ và không giữ chỗ một phần trái hợp đồng. |
| TC-ORD-006 | Máy khách gửi đơn giá thấp hơn giá máy chủ. | Máy chủ dùng giá có thẩm quyền; tổng tiền và chi tiết đơn không bị thao túng theo dữ liệu máy khách. |
| TC-ORD-007 | Gửi lại cùng yêu cầu tạo đơn với cùng khóa idempotency. | Hệ thống tuân theo hợp đồng chống lặp: không tạo đơn trùng và không giữ chỗ hai lần. |
| TC-ORD-008 | Hai khách hàng đồng thời đặt sản phẩm cuối cùng. | Tối đa một yêu cầu giữ chỗ thành công; tồn kho khả dụng không âm; kết quả của yêu cầu còn lại theo chính sách từ chối hoặc chờ. |
| TC-ORD-009 | Một bước ghi nhận đơn thất bại sau khi bắt đầu giữ chỗ. | Hệ thống hoàn tác hoặc bù trừ theo hợp đồng; không để lại lượng hàng bị giữ chỗ không có đơn hợp lệ. |

Các kết quả trong bảng là ví dụ. Nếu hệ thống cho phép giữ chỗ tạm thời trước khi tạo đơn hoàn chỉnh, hoặc có quy trình bù trừ bất đồng bộ, cần điều chỉnh kết quả mong đợi theo thiết kế đã được phê duyệt. Test case phải kiểm tra trạng thái cuối cùng và thời hạn hoàn tất của quy trình đó.

### 5.1. Kết hợp kỹ thuật thiết kế

Các điều kiện trước, điều kiện sau và bất biến có thể kết hợp với nhiều kỹ thuật:

- **Phân lớp tương đương:** chia tài khoản thành lớp hoạt động, bị khóa, chưa xác thực; chia số lượng thành hợp lệ, bằng 0, âm, sai kiểu.
- **Phân tích giá trị biên:** kiểm tra số lượng bằng 1, bằng số lượng tồn kho khả dụng, và vượt giới hạn một đơn vị; kiểm tra ngưỡng tối đa nếu có.
- **Bảng quyết định:** kết hợp trạng thái tài khoản, tồn kho, địa chỉ và quyền để xác định chấp nhận hay từ chối thao tác.
- **Kiểm thử chuyển trạng thái:** kiểm tra đơn hàng từ **PENDING_PAYMENT** sang trạng thái được phép; xác minh sự kiện không hợp lệ không làm phá vỡ bất biến.
- **Kiểm thử theo ca sử dụng:** chạy luồng đặt hàng thành công, hủy đơn, thanh toán thất bại và thử lại.
- **Kiểm thử hộp trắng:** bổ sung bao phủ nhánh xử lý khi xác thực, giữ chỗ, ghi đơn và hoàn tác.
- **Kiểm thử thăm dò và dự đoán lỗi:** thử gửi yêu cầu lặp, mất kết nối, thay đổi tồn kho giữa hai lần kiểm tra hoặc gửi dữ liệu thiếu.

Không cần dùng mọi kỹ thuật cho mọi điều kiện. Chọn kỹ thuật dựa trên bản chất quy tắc, mức rủi ro và khả năng phát hiện lỗi.

## 6. Kiểm thử bất biến qua chuỗi thao tác

Một bất biến thường chỉ bộc lộ lỗi khi đối tượng trải qua nhiều thay đổi. Vì vậy, cần kiểm tra chuỗi thao tác thay vì chỉ kiểm tra một API độc lập.

Ví dụ chuỗi vòng đời đơn hàng:

| Bước | Thao tác | Kiểm tra sau thao tác |
|---|---|---|
| 1 | Tạo đơn thành công. | Có đơn hợp lệ; số lượng được giữ chỗ; tổng tiền đúng. |
| 2 | Thanh toán thất bại. | Trạng thái và số lượng giữ chỗ theo đúng chính sách thử lại hoặc hết hạn. |
| 3 | Thử thanh toán lại. | Không tạo giao dịch trùng; số tiền vẫn khớp đơn hàng. |
| 4 | Hủy đơn hợp lệ. | Đơn chuyển sang trạng thái cho phép; số lượng giữ chỗ được giải phóng đúng một lần. |
| 5 | Gửi lại sự kiện hủy hoặc thanh toán cũ. | Xử lý lặp theo hợp đồng; không làm tồn kho âm hoặc tạo thay đổi trùng. |

Các câu hỏi kiểm thử cần được trả lời:

- Bất biến có đúng trước khi bắt đầu không?
- Mỗi thao tác hợp lệ có bảo toàn bất biến không?
- Khi thao tác thất bại, dữ liệu có trở về trạng thái hợp lệ không?
- Khi gửi lại một sự kiện, hệ thống có tạo tác động lặp không?
- Khi có thao tác đồng thời, kết quả cuối cùng có còn thỏa mãn bất biến không?
- Khi một dịch vụ phụ thuộc phục hồi, dữ liệu có được đồng bộ theo quy tắc không?

Với bất biến liên quan đến nhiều hệ thống, cần xác định mô hình nhất quán. Có hệ thống bảo đảm cập nhật nguyên tử trong một giao dịch; có hệ thống dùng sự kiện và chấp nhận nhất quán cuối cùng trong một khoảng thời gian. Khi đó, yêu cầu phải nêu trạng thái trung gian nào được phép, điều kiện hoàn tất và giới hạn thời gian hội tụ. Test case cần kiểm tra cả trạng thái cuối cùng lẫn thời hạn đã cam kết.

## 7. Viết điều kiện rõ ràng và có thể truy vết

Một điều kiện tốt nên có mã, phạm vi, nguồn yêu cầu và cách xác minh. Có thể dùng cấu trúc:

| Trường | Nội dung |
|---|---|
| Condition ID | Mã duy nhất, ví dụ P-ORD-01, Q-ORD-02 hoặc I-INV-03. |
| Loại | Điều kiện trước, điều kiện sau hoặc bất biến. |
| Mô tả | Một phát biểu rõ ràng, có thể xác định đúng hoặc sai. |
| Phạm vi | Tác nhân, đối tượng, thao tác hoặc miền dữ liệu áp dụng. |
| Nguồn | Requirement ID, quy tắc nghiệp vụ hoặc tiêu chí chấp nhận. |
| Cách xác minh | Trường dữ liệu, phản hồi, trạng thái, sự kiện hoặc phép tính cần kiểm tra. |
| Trường hợp vi phạm | Dữ liệu hoặc trạng thái khiến điều kiện không đạt. |
| Test case liên quan | Các test case xác minh điều kiện. |
| Rủi ro | Hậu quả nếu điều kiện bị vi phạm. |

Ví dụ ma trận truy vết:

| Yêu cầu | Điều kiện | Test case minh họa |
|---|---|---|
| REQ-ORD-01: Chỉ tài khoản hoạt động được tạo đơn | P-01, P-02 | TC-ORD-001, TC-ORD-002 |
| REQ-ORD-02: Giỏ hàng phải có sản phẩm | P-03 | TC-ORD-001, TC-ORD-003 |
| REQ-INV-01: Không giữ chỗ vượt tồn kho | P-05, I-03 | TC-ORD-004, TC-ORD-005, TC-ORD-008 |
| REQ-ORD-03: Đơn mới có trạng thái chờ thanh toán | Q-01, Q-02, I-05 | TC-ORD-001 |
| REQ-ORD-04: Tổng tiền tuân theo công thức | Q-03, Q-04, I-02 | TC-ORD-001, TC-ORD-006 |
| REQ-ORD-05: Gửi yêu cầu lặp không tạo tác động trùng | I-07 | TC-ORD-007, TC-ORD-009 |

Một yêu cầu có thể liên kết với nhiều điều kiện và một điều kiện có thể được kiểm tra bởi nhiều test case. Ma trận truy vết hai chiều giúp phát hiện:

- Yêu cầu chưa có điều kiện kiểm thử.
- Điều kiện chưa có test case.
- Test case không liên kết với yêu cầu hoặc rủi ro rõ ràng.
- Bất biến chưa được kiểm tra sau các thao tác có khả năng làm thay đổi nó.

Khi yêu cầu thay đổi, cần xem lại cả điều kiện và test case liên quan. Không chỉ sửa dữ liệu đầu vào; kết quả mong đợi, điều kiện thất bại và các bất biến có thể cũng thay đổi.

## 8. Ưu tiên kiểm thử theo rủi ro

Không phải mọi điều kiện đều có tác động như nhau. Nên ưu tiên các điều kiện mà nếu bị vi phạm có thể gây thiệt hại lớn hoặc ảnh hưởng đến nhiều quy trình.

| Nhóm điều kiện | Rủi ro điển hình | Hướng ưu tiên |
|---|---|---|
| Quyền và xác thực | Người không có quyền tạo hoặc thay đổi dữ liệu. | Kiểm tra sớm các vai trò hợp lệ, không hợp lệ và quyền trên từng đối tượng. |
| Tồn kho và tài nguyên | Giữ chỗ vượt mức, cấp phát trùng hoặc mất dữ liệu. | Kiểm tra biên, đồng thời và các tình huống lỗi giữa quy trình. |
| Số tiền và thanh toán | Thu sai tiền, thanh toán nhầm hoặc ghi nhận trùng. | Kiểm tra công thức, đơn vị tiền tệ, làm tròn, idempotency và đối soát. |
| Trạng thái nghiệp vụ | Chuyển trạng thái trái phép hoặc bỏ qua bước bắt buộc. | Kiểm tra chuyển trạng thái hợp lệ, không hợp lệ và sự kiện đến trễ. |
| Nội dung ít ảnh hưởng | Sai lệch hiển thị hoặc thông tin phụ. | Kiểm tra theo phạm vi và tác động đã đánh giá. |

Có thể xếp hạng rủi ro dựa trên khả năng xảy ra và mức độ tác động theo thang điểm thống nhất. Điểm số giúp sắp xếp thứ tự thực hiện, nhưng cần kết hợp lịch sử lỗi, độ phức tạp, thay đổi gần đây và phụ thuộc hệ thống.

Bất biến về số tiền, tồn kho, quyền truy cập và tính duy nhất thường có tác động rộng. Một lỗi ở các thuộc tính này có thể ảnh hưởng đến nhiều thao tác và bản ghi. Vì vậy, nên kiểm tra chúng ở các điểm chuyển trạng thái quan trọng và sau các luồng lỗi hoặc thử lại.

## 9. Những lỗi phân tích thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Viết điều kiện trước chung chung như “dữ liệu hợp lệ”. | Không xác định được dữ liệu cần chuẩn bị và trường hợp cần từ chối. | Tách kiểu, miền giá trị, trạng thái và quy tắc nghiệp vụ. |
| Chỉ mô tả điều kiện sau thành công. | Bỏ sót tác động khi thất bại hoặc gián đoạn. | Đặc tả kết quả cho nhánh thành công, từ chối và lỗi giữa quy trình. |
| Nhầm điều kiện trước với bất biến. | Chỉ kiểm tra trạng thái ban đầu, bỏ sót lỗi phát sinh sau nhiều thao tác. | Gắn bất biến với mọi trạng thái hợp lệ và kiểm tra sau các thao tác liên quan. |
| Mô tả bất biến không có phạm vi. | Không biết kiểm tra trên một bản ghi, một giao dịch hay toàn hệ thống. | Ghi rõ đối tượng, thời điểm quan sát và phạm vi nhất quán. |
| Kiểm tra phản hồi API nhưng không kiểm tra dữ liệu. | Bỏ sót trường hợp trả thành công nhưng ghi nhận sai hoặc thiếu tác động. | Xác minh cả phản hồi, dữ liệu bền vững và sự kiện liên quan. |
| Giả định các thao tác luôn chạy tuần tự. | Bỏ qua lỗi tranh chấp dữ liệu và gửi yêu cầu đồng thời. | Thiết kế test đồng thời cho tài nguyên giới hạn và cập nhật quan trọng. |
| Không xác định kết quả của xử lý bất đồng bộ. | Test thất bại do kiểm tra trạng thái cuối quá sớm hoặc không phát hiện quy trình bị treo. | Đặc tả trạng thái tức thời, trạng thái cuối và thời hạn hoàn tất. |
| Không liên kết điều kiện với yêu cầu. | Khó đánh giá tác động khi quy tắc nghiệp vụ thay đổi. | Dùng mã điều kiện và ma trận truy vết hai chiều. |

## 10. Danh sách rà soát trước khi tạo test case

Trước khi chuyển phân tích thành test case, hãy xác nhận:

- [ ] Đã xác định tác nhân, đối tượng và thao tác.
- [ ] Mỗi điều kiện trước có thể kiểm tra được và có dữ liệu để thỏa mãn hoặc vi phạm.
- [ ] Kết quả sau thành công mô tả rõ phản hồi, trạng thái và tác động dữ liệu.
- [ ] Nhánh từ chối và thất bại có kết quả mong đợi cụ thể.
- [ ] Bất biến có phạm vi và thời điểm áp dụng rõ ràng.
- [ ] Đã xem xét giá trị biên, tổ hợp điều kiện và chuyển trạng thái.
- [ ] Đã phân tích thao tác lặp, sự kiện sai thứ tự và xử lý đồng thời khi có rủi ro.
- [ ] Đã xác định kết quả tức thời và cuối cùng cho quy trình bất đồng bộ.
- [ ] Mỗi điều kiện liên kết được với yêu cầu hoặc quy tắc nguồn.
- [ ] Mỗi điều kiện quan trọng có test case và bằng chứng xác minh phù hợp.

## Kết luận

Điều kiện trước xác định trạng thái cần có để bắt đầu một thao tác; điều kiện sau xác định kết quả phải đạt khi thao tác kết thúc; bất biến xác định thuộc tính phải được bảo toàn trong mọi trạng thái hợp lệ. Phân tích riêng từng khái niệm giúp làm rõ hợp đồng của thao tác, nhánh lỗi và quan hệ giữa dữ liệu.

Khi các điều kiện được viết cụ thể, gắn mã truy vết và chuyển thành test case với đầu vào cùng kết quả mong đợi có thể xác minh, nhóm kiểm thử có thể phát hiện lỗi ở cả một thao tác riêng lẻ lẫn chuỗi thay đổi dài. Kiểm tra bất biến sau các luồng thành công, thất bại, thử lại và đồng thời giúp tăng độ tin cậy của bằng chứng kiểm thử.

