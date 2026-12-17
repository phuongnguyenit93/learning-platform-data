# Phiên bản sản phẩm và thời điểm bắt đầu áp dụng

Một ngân hàng có thể duy trì nhiều phiên bản của cùng một sản phẩm trong suốt vòng đời sản phẩm. Lãi suất tiền gửi, điều kiện rút trước hạn, biên độ lãi vay, hạn mức, phí chuyển tiền hoặc phí quản lý tài khoản có thể thay đổi theo từng thời kỳ. Điều quan trọng là xác định **phiên bản nào ràng buộc một hợp đồng hoặc giao dịch cụ thể, từ thời điểm nào, với nhóm khách hàng nào và theo sự kiện nghiệp vụ nào**.

Ngày công bố biểu phí không nhất thiết là ngày biểu phí bắt đầu có hiệu lực. Ngày ngân hàng ghi sổ một khoản phí cũng không nhất thiết là ngày dùng để chọn mức phí. Một khoản tiền gửi được mở trước ngày thay đổi lãi suất có thể tiếp tục hưởng mức lãi đã thỏa thuận đến đáo hạn, trong khi một khoản tiền gửi mới mở sau ngày hiệu lực phải dùng phiên bản mới. Với một khoản vay lãi suất thả nổi, phần lãi có thể thay đổi tại ngày điều chỉnh đã quy định trong hợp đồng. Với giao dịch chuyển tiền, phí có thể được xác định tại thời điểm ngân hàng chấp nhận lệnh hoặc thời điểm giao dịch được thực hiện, tùy điều khoản của kênh.

Bài này tập trung vào cách quản lý phiên bản sản phẩm và biểu phí theo thời gian, cách chọn phiên bản cho từng hồ sơ và giao dịch, ảnh hưởng đến số dư và bút toán, cùng cách xử lý khi có thay đổi hoặc ngoại lệ.

## 1. Phân biệt sản phẩm, phiên bản, hợp đồng và biểu phí

Bốn đối tượng này có liên hệ nhưng không đồng nhất.

| Đối tượng | Ý nghĩa nghiệp vụ | Ví dụ |
|---|---|---|
| Sản phẩm ngân hàng | Nhóm dịch vụ có mục đích, khách hàng mục tiêu và cấu trúc quyền lợi/nghĩa vụ xác định. | Tài khoản thanh toán cá nhân, tiền gửi có kỳ hạn 3 tháng, khoản vay mua nhà, chuyển tiền nhanh. |
| Phiên bản sản phẩm | Bộ điều kiện sản phẩm áp dụng trong một khoảng thời gian hoặc cho một nhóm hợp đồng xác định. | Tiền gửi 3 tháng phiên bản 2026-01 có lãi suất và điều kiện rút trước hạn riêng. |
| Hợp đồng/hồ sơ sản phẩm của khách hàng | Thỏa thuận hoặc quan hệ sản phẩm cụ thể đã được mở, ký kết hoặc phê duyệt cho khách hàng. | Sổ tiền gửi của khách hàng A, hợp đồng vay của khách hàng B, gói tài khoản của doanh nghiệp C. |
| Phiên bản biểu phí | Bộ quy tắc tính phí và miễn/giảm phí có hiệu lực trong một khoảng thời gian hoặc phạm vi nhất định. | Biểu phí chuyển khoản trong nước qua kênh số, biểu phí quản lý tài khoản doanh nghiệp. |

Một sản phẩm có thể có nhiều phiên bản điều kiện. Một phiên bản sản phẩm có thể tham chiếu một hoặc nhiều phiên bản biểu phí. Ngược lại, một biểu phí có thể được dùng bởi nhiều sản phẩm hoặc kênh nếu phạm vi áp dụng cho phép.

Ví dụ, sản phẩm tài khoản thanh toán có thể giữ nguyên điều kiện số dư tối thiểu nhưng thay đổi phí quản lý tài khoản. Khi đó phiên bản điều kiện tài khoản và phiên bản biểu phí có thể thay đổi độc lập. Nếu ngân hàng gộp chúng thành một mã phiên bản duy nhất, phải bảo đảm việc thay đổi phí không vô tình làm thay đổi các điều kiện khác của hợp đồng.

### 1.1. Phiên bản không phải là một tài khoản mới

Khi ngân hàng phát hành phiên bản mới, các tài khoản và hợp đồng đã tồn tại không tự động trở thành hợp đồng mới. Mỗi hồ sơ khách hàng cần cho biết nó được mở theo phiên bản nào, các điều kiện nào được cố định trong hợp đồng và các điều kiện nào được phép thay đổi theo cơ chế đã thỏa thuận.

Một mã sản phẩm có thể được dùng xuyên suốt nhiều năm, trong khi phiên bản điều kiện và biểu phí thay đổi nhiều lần. Vì vậy, chỉ lưu mã sản phẩm hiện tại là không đủ để giải thích vì sao hai khách hàng cùng dùng một tên sản phẩm nhưng được hưởng lãi suất hoặc chịu phí khác nhau.

### 1.2. Phiên bản sản phẩm và phiên bản biểu phí có thể khác ngày hiệu lực

Ví dụ:

- Phiên bản điều kiện tài khoản thanh toán PAY-2026-01 có hiệu lực từ ngày 01/01/2026.
- Phiên bản biểu phí FEE-2026-03 có hiệu lực từ ngày 01/03/2026.
- Một khách hàng mở tài khoản ngày 15/02/2026 theo điều kiện PAY-2026-01.
- Giao dịch chuyển tiền ngày 10/03/2026 có thể chịu biểu phí FEE-2026-03 nếu hợp đồng và quy tắc kênh quy định phí theo ngày thực hiện giao dịch.

Hồ sơ cần lưu cả phiên bản sản phẩm của tài khoản và phiên bản biểu phí được dùng cho từng lần thu phí. Không được suy ra phiên bản phí từ ngày mở tài khoản nếu điều khoản cho phép biểu phí thay đổi trong quá trình sử dụng.

## 2. Các mốc thời gian của một phiên bản

Khi quản lý phiên bản, cần phân biệt ít nhất các mốc sau:

| Mốc thời gian | Ý nghĩa | Tác động nghiệp vụ |
|---|---|---|
| Ngày phê duyệt | Ngày người có thẩm quyền thông qua nội dung thay đổi. | Cho phép đưa phiên bản vào lịch phát hành theo quy trình. |
| Ngày công bố/thông báo | Ngày ngân hàng công khai hoặc gửi thông báo cho nhóm khách hàng liên quan. | Là bằng chứng về việc thông tin thay đổi đã được truyền đạt theo điều khoản và quy định áp dụng. |
| Ngày bắt đầu hiệu lực | Thời điểm điều kiện mới bắt đầu được dùng cho phạm vi đã xác định. | Là căn cứ chọn phiên bản cho hồ sơ hoặc sự kiện nghiệp vụ. |
| Ngày kết thúc hiệu lực | Thời điểm phiên bản không còn được chọn cho các sự kiện mới thuộc phạm vi đó. | Ngăn giao dịch mới sử dụng phiên bản đã hết hiệu lực, trừ trường hợp được giữ theo hợp đồng. |
| Ngày ghi nhận thay đổi | Thời điểm ngân hàng lưu thay đổi vào hồ sơ quản trị. | Giúp kiểm tra ai đã cập nhật, cập nhật lúc nào và dữ liệu nào đã được biết tại thời điểm đó. |
| Ngày hạch toán | Ngày bút toán được ghi vào sổ kế toán. | Ảnh hưởng báo cáo kế toán và kỳ ghi nhận. |
| Ngày giá trị | Ngày được dùng để tính lãi hoặc xác định giá trị tiền theo quy tắc nghiệp vụ. | Có thể khác ngày hạch toán, tùy loại giao dịch và thỏa thuận. |

**Ngày phê duyệt, ngày công bố và ngày hiệu lực không thể dùng thay cho nhau.** Một biểu phí được phê duyệt ngày 20/02 nhưng chỉ có hiệu lực từ ngày 01/03 không được áp dụng cho giao dịch thuộc thời kỳ trước ngày 01/03, trừ khi có quyết định điều chỉnh hồi tố hợp lệ và quy trình xử lý tác động rõ ràng.

### 2.1. Khoảng hiệu lực phải rõ ràng

Mỗi phiên bản cần có thời điểm bắt đầu và kết thúc hiệu lực. Có thể quy ước khoảng hiệu lực theo dạng:

- Bắt đầu có hiệu lực tại thời điểm valid_from.
- Hết hiệu lực ngay trước thời điểm valid_to.
- Nếu chưa có phiên bản thay thế, valid_to có thể để trống theo quy tắc quản trị.

Ví dụ, phiên bản A có hiệu lực từ 01/01 đến trước 01/04; phiên bản B bắt đầu từ 01/04. Tại đúng thời điểm chuyển ngày theo múi giờ nghiệp vụ đã công bố, chỉ phiên bản B được chọn cho các sự kiện thuộc thời kỳ mới.

Không nên để hai phiên bản cùng có hiệu lực cho cùng một sản phẩm, phân khúc khách hàng, kênh và loại giao dịch nếu không có quy tắc ưu tiên rõ ràng. Cũng không nên để khoảng trống hiệu lực khiến một giao dịch hợp lệ không tìm được điều kiện áp dụng.

### 2.2. Ngày hiệu lực cần gắn với múi giờ và ngày làm việc

Ngân hàng phải xác định thời điểm theo múi giờ nghiệp vụ áp dụng, ngày lịch hay ngày làm việc, và cách xử lý ngày nghỉ. Một biểu phí có hiệu lực “từ ngày 01/04” cần nêu rõ thời điểm chuyển sang ngày mới theo múi giờ nào. Với giao dịch có giờ cắt lệnh, cần làm rõ lệnh nhận trước giờ cắt nhưng được xử lý vào ngày làm việc kế tiếp thuộc ngày nghiệp vụ nào.

Không nên để một bên hiểu thời điểm hiệu lực theo giờ địa phương, bên khác hiểu theo UTC, hoặc một hệ thống dùng ngày tạo lệnh trong khi đơn vị vận hành dùng ngày hạch toán mà không có quy tắc thống nhất.

## 3. Vòng đời phiên bản sản phẩm và biểu phí

Một phiên bản thường đi qua các trạng thái nghiệp vụ sau:

~~~mermaid
stateDiagram-v2
    [*] --> Draft: Soạn điều kiện
    Draft --> Approved: Phê duyệt
    Approved --> Scheduled: Chốt ngày hiệu lực
    Scheduled --> Effective: Đến thời điểm áp dụng
    Effective --> Expired: Hết khoảng hiệu lực
    Approved --> Withdrawn: Hủy trước khi áp dụng
    Scheduled --> Withdrawn: Rút phiên bản trước hiệu lực
    Effective --> Suspended: Tạm dừng theo quyết định
    Suspended --> Effective: Cho phép áp dụng lại
    Expired --> [*]
    Withdrawn --> [*]
~~~

| Trạng thái | Ý nghĩa | Quy tắc sử dụng |
|---|---|---|
| Dự thảo | Nội dung đang được xây dựng hoặc rà soát. | Không được dùng để mở sản phẩm hoặc tính phí. |
| Đã phê duyệt | Điều kiện đã được người có thẩm quyền chấp thuận. | Có thể lên lịch công bố và hiệu lực; chưa mặc nhiên được áp dụng trước ngày hiệu lực. |
| Đã lên lịch | Phiên bản đã có phạm vi và thời điểm bắt đầu xác định. | Chỉ được kích hoạt trong phạm vi và thời điểm đã phê duyệt. |
| Đang hiệu lực | Phiên bản được chọn cho các sự kiện thuộc phạm vi và khoảng thời gian của nó. | Dùng theo quy tắc áp dụng cho hợp đồng mới, hợp đồng hiện hữu hoặc giao dịch mới. |
| Tạm dừng | Phiên bản bị dừng áp dụng theo quyết định có thẩm quyền. | Phải xác định giao dịch đang xử lý và hợp đồng hiện hữu được tiếp tục theo điều khoản nào. |
| Hết hiệu lực | Khoảng hiệu lực đã kết thúc. | Không dùng cho sự kiện mới, nhưng vẫn cần giữ để tra cứu hợp đồng và giao dịch lịch sử. |
| Đã rút/hủy | Phiên bản bị hủy trước hoặc trong quá trình phát hành theo thẩm quyền. | Lưu lý do, người duyệt và cách xử lý hồ sơ đã tạo dựa trên phiên bản đó. |

Một phiên bản đã hết hiệu lực vẫn phải tra cứu được. Ngân hàng cần giữ điều kiện đã áp dụng cho hợp đồng cũ và giao dịch lịch sử để giải thích số tiền lãi, phí, khoản hoàn và khiếu nại. Không được ghi đè nội dung phiên bản cũ bằng giá trị mới rồi làm mất căn cứ tính toán trong quá khứ.

## 4. Nội dung cần quản lý trong từng phiên bản

### 4.1. Phiên bản điều kiện sản phẩm

Tùy loại sản phẩm, bộ điều kiện có thể bao gồm:

| Nhóm điều kiện | Ví dụ trường nghiệp vụ | Ảnh hưởng |
|---|---|---|
| Đối tượng đủ điều kiện | Cá nhân/doanh nghiệp, phân khúc, ngành nghề, tình trạng khách hàng, địa bàn. | Quyết định ai được mở hoặc duy trì sản phẩm. |
| Đồng tiền và số tiền | Đồng tiền, số tiền mở tối thiểu, số dư tối thiểu, giới hạn giao dịch. | Ảnh hưởng số dư được chấp nhận và điều kiện duy trì. |
| Lãi suất và cách tính | Lãi suất cố định/thả nổi, cơ sở tham chiếu, biên độ, kỳ tính lãi, quy tắc làm tròn. | Quyết định tiền lãi phát sinh và số tiền phải trả/thu. |
| Kỳ hạn | Thời hạn, ngày đáo hạn, gia hạn, tự động tái tục. | Xác định thời điểm hoàn trả hoặc chuyển sang kỳ mới. |
| Quyền rút và tất toán | Rút trước hạn, rút từng phần, điều kiện tất toán, phí hoặc lãi suất thay thế. | Ảnh hưởng quyền sử dụng tiền và số tiền thực nhận. |
| Tín dụng và bảo đảm | Hạn mức, mục đích vay, lịch giải ngân, lịch trả nợ, tài sản bảo đảm, điều kiện giải ngân. | Ảnh hưởng dư nợ, hạn mức còn lại và nghĩa vụ trả nợ. |
| Quyền giao dịch | Chủ thể, người đại diện, số lượng chữ ký, quyền phê duyệt. | Xác định giao dịch có được phép thực hiện. |
| Điều kiện duy trì/chấm dứt | Số dư, tần suất giao dịch, trạng thái tài khoản, điều kiện đóng. | Ảnh hưởng phí định kỳ và việc duy trì sản phẩm. |

### 4.2. Phiên bản biểu phí

Một biểu phí cần thể hiện đủ căn cứ tính và điều kiện thu:

| Thành phần | Nội dung phải xác định |
|---|---|
| Phạm vi áp dụng | Sản phẩm, loại giao dịch, phân khúc, kênh, đồng tiền, tuyến ngân hàng hoặc nhóm khách hàng. |
| Bên chịu phí | Người gửi, người nhận, chủ tài khoản, bên vay hoặc bên yêu cầu dịch vụ. |
| Căn cứ tính phí | Mức cố định, tỷ lệ phần trăm, bậc theo số tiền, số lần, số ngày, số tài khoản hoặc số dư bình quân. |
| Mức sàn/trần | Phí tối thiểu, tối đa, mức miễn phí hoặc số lần miễn phí. |
| Miễn/giảm phí | Điều kiện gói tài khoản, khách hàng ưu tiên, chương trình ưu đãi, người thụ hưởng hoặc kênh. |
| Đồng tiền thu phí | Đồng tiền của giao dịch, đồng tiền tài khoản thu phí hoặc đồng tiền quy đổi. |
| Thuế và làm tròn | Cách xác định thuế, cách làm tròn, thứ tự tính phí và thuế. |
| Thời điểm xác định phí | Thời điểm báo giá, tiếp nhận, chấp nhận, thực hiện, hạch toán hoặc kỳ lập hóa đơn theo quy tắc sản phẩm. |
| Thời điểm thu phí | Thu ngay, thu cuối ngày, thu theo kỳ, khấu trừ từ khoản giải ngân hoặc thu khi tất toán. |
| Quy tắc hoàn phí | Điều kiện hoàn toàn bộ/một phần, phí không hoàn, hoàn khi hủy hoặc khi giao dịch bị từ chối. |

Cần phân biệt **thời điểm xác định mức phí** với **thời điểm thu phí**. Ví dụ, phí quản lý tài khoản có thể được xác định cho tháng 3 theo số dư bình quân tháng 3 nhưng được trích nợ vào đầu tháng 4. Phiên bản biểu phí áp dụng cho kỳ tính phí có thể là phiên bản hiệu lực trong tháng 3, không nhất thiết là phiên bản đang hiệu lực vào ngày trích nợ.

## 5. Quy tắc chọn phiên bản cho hợp đồng và giao dịch

Không có một ngày duy nhất phù hợp cho mọi sản phẩm. Ngân hàng cần xác định sự kiện nghiệp vụ làm căn cứ chọn phiên bản.

| Loại nghiệp vụ | Sự kiện thường dùng để chọn phiên bản | Điều cần ghi rõ |
|---|---|---|
| Mở tài khoản thanh toán | Thời điểm hồ sơ mở tài khoản được chấp nhận hoặc thời điểm hợp đồng có hiệu lực. | Điều kiện nào được cố định khi mở; điều kiện nào có thể thay đổi sau đó. |
| Mở tiền gửi có kỳ hạn | Thời điểm khoản tiền gửi được xác lập/ghi nhận theo hợp đồng. | Lãi suất, kỳ hạn và quy tắc rút trước hạn nào áp dụng suốt kỳ. |
| Tái tục tiền gửi | Ngày bắt đầu kỳ hạn mới. | Kỳ mới dùng lãi suất và điều kiện nào; có cần khách hàng xác nhận lại không. |
| Giải ngân khoản vay | Ngày giải ngân hoặc ngày xác lập khoản vay theo hợp đồng. | Điều kiện nào thuộc hợp đồng gốc; điều kiện nào phụ thuộc từng lần giải ngân. |
| Điều chỉnh lãi vay thả nổi | Ngày điều chỉnh lãi suất được quy định trong hợp đồng. | Nguồn lãi tham chiếu, ngày quan sát, biên độ và kỳ áp dụng. |
| Chuyển tiền | Sự kiện chọn theo quy tắc kênh, thường là thời điểm lệnh được chấp nhận hoặc giao dịch được thực hiện. | Cách xử lý lệnh qua giờ cắt, lệnh chờ và phản hồi đến muộn. |
| Phí quản lý tài khoản | Kỳ tính phí hoặc ngày xác định điều kiện thu. | Cách xử lý khi phiên bản thay đổi giữa kỳ. |
| Tất toán khoản vay/tiền gửi | Ngày xác định số tiền tất toán và điều khoản của hợp đồng. | Lãi, phí, phạt và miễn giảm nào áp dụng cho tất toán. |

Một quy tắc chọn phiên bản nên xác định đồng thời: mã sản phẩm, phiên bản hợp đồng hoặc hồ sơ khách hàng, loại sự kiện, ngày nghiệp vụ, kênh, phân khúc, đồng tiền và các điều kiện đủ điều kiện khác. Chỉ dùng ngày hiện tại để chọn phiên bản là chưa đủ nếu giao dịch đang được xử lý cho một ngày giá trị trước đó hoặc cho một hợp đồng đã ký theo điều kiện cũ.

### 5.1. Điều kiện cố định và điều kiện có thể thay đổi

**Điều kiện cố định theo hợp đồng** là điều kiện đã thỏa thuận cho một kỳ hoặc một nghĩa vụ cụ thể, chẳng hạn lãi suất tiền gửi cố định trong kỳ hạn, lãi suất cố định của khoản vay trong giai đoạn đầu, hoặc phí phát hành đã xác nhận cho một dịch vụ.

**Điều kiện có thể thay đổi** là điều kiện mà hợp đồng cho phép cập nhật theo một cơ chế đã nêu, chẳng hạn lãi suất tiền gửi không kỳ hạn, lãi suất vay thả nổi, phí quản lý tài khoản hoặc phí giao dịch theo biểu phí được thông báo và áp dụng theo điều khoản.

Không được mặc định mọi điều kiện đều cố định đến khi đóng tài khoản. Cũng không được mặc định ngân hàng có thể thay đổi mọi điều kiện của hợp đồng hiện hữu chỉ vì đã phát hành phiên bản mới. Cần căn cứ vào hợp đồng, chính sách sản phẩm và yêu cầu pháp lý áp dụng cho từng loại thay đổi.

## 6. Áp dụng phiên bản cho tiền gửi

### 6.1. Tiền gửi có kỳ hạn với lãi suất cố định

Giả sử khách hàng mở khoản tiền gửi 100.000.000 đồng kỳ hạn 3 tháng vào ngày 20/12/2026. Phiên bản TD-2026-A đang có hiệu lực với lãi suất 5,2%/năm và điều kiện rút trước hạn đã nêu trong hợp đồng. Ngân hàng phát hành phiên bản TD-2027-B có hiệu lực từ 01/01/2027 với lãi suất 5,0%/năm.

Nếu hợp đồng quy định lãi suất cố định cho toàn bộ kỳ hạn, khoản tiền gửi mở ngày 20/12 tiếp tục áp dụng 5,2%/năm đến ngày đáo hạn. Phiên bản mới áp dụng cho khoản tiền gửi mới hoặc kỳ tái tục bắt đầu từ ngày 01/01 trở đi theo điều kiện đã thỏa thuận. Không được tính lại lãi của khoản tiền gửi cũ theo 5,0% chỉ vì ngày trả lãi hoặc ngày đáo hạn nằm trong năm 2027.

Nếu khách hàng tự động tái tục vào ngày 20/03/2027, ngân hàng cần áp dụng quy tắc tái tục trong hợp đồng: kỳ hạn mới có thể dùng phiên bản đang hiệu lực tại ngày tái tục, đồng thời phải xét lựa chọn của khách hàng về tái tục gốc, tái tục cả gốc và lãi hoặc chuyển tiền về tài khoản thanh toán.

### 6.2. Rút trước hạn và tất toán

Khi khách hàng rút trước hạn, ngân hàng cần xác định:

- Phiên bản hợp đồng của khoản tiền gửi.
- Quy tắc rút trước hạn đã được chấp thuận khi mở khoản tiền gửi.
- Số tiền rút, phần còn lại nếu cho phép rút từng phần.
- Ngày giá trị dùng để tính lãi đến thời điểm rút.
- Lãi suất thay thế, phí hoặc khoản điều chỉnh theo hợp đồng.
- Khoản tiền thực trả và bút toán tất toán.

Biểu phí mới có hiệu lực trong thời gian khoản tiền gửi tồn tại không tự động thay thế quy tắc rút trước hạn đã cam kết, trừ khi điều khoản hợp đồng cho phép và việc thay đổi đã đáp ứng điều kiện áp dụng.

Ví dụ, khoản tiền gửi có điều khoản rút trước hạn hưởng lãi suất không kỳ hạn tại ngày xác lập hợp đồng. Khi tất toán sớm, ngân hàng phải tính theo điều khoản đó và quy tắc được dẫn chiếu hợp lệ, không tự lấy một mức phạt mới vừa ban hành mà khách hàng chưa bị ràng buộc.

### 6.3. Tiền gửi có lãi suất thay đổi theo thời kỳ

Với sản phẩm có lãi suất thay đổi theo lịch công bố, hồ sơ cần lưu lịch sử mức lãi, ngày bắt đầu áp dụng và số dư chịu lãi trong từng khoảng thời gian. Nếu lãi suất đổi giữa kỳ tính lãi, phải tách kỳ tính thành các đoạn tương ứng.

Ví dụ:

| Khoảng thời gian | Số dư tính lãi | Lãi suất năm | Căn cứ |
|---|---:|---:|---|
| 01/01–15/01 | 50.000.000 đồng | 3,0% | Phiên bản lãi suất A |
| 16/01–31/01 | 50.000.000 đồng | 3,2% | Phiên bản lãi suất B |

Tiền lãi phải được tính theo số ngày thực tế và quy ước cơ sở tính lãi của sản phẩm. Ví dụ minh họa đơn giản theo cơ sở 365 ngày:

\[
Lãi = \sum_i \left(Số\ dư_i \times Lãi\ suất_i \times \frac{Số\ ngày_i}{365}\right)
\]

Quy ước 360/365/366, cách tính ngày đầu/ngày cuối, ngày giá trị và cách làm tròn phải theo điều khoản sản phẩm. Không được lấy một lãi suất duy nhất nhân cho cả kỳ nếu trong kỳ có nhiều mức lãi suất hợp lệ.

## 7. Áp dụng phiên bản cho tín dụng

### 7.1. Khoản vay lãi suất cố định

Khi ký hợp đồng hoặc xác lập khoản vay, ngân hàng cần lưu phiên bản điều kiện đã được duyệt: số tiền, đồng tiền, thời hạn, lãi suất, phí, lịch trả nợ, tài sản bảo đảm, điều kiện giải ngân và quyền tất toán trước hạn.

Nếu khoản vay có lãi suất cố định trong toàn bộ kỳ hạn, phiên bản mới phát hành sau ngày ký không tự động thay đổi lãi suất của khoản vay đang tồn tại. Mọi thay đổi phải có căn cứ trong hợp đồng hoặc phụ lục/thỏa thuận hợp lệ.

### 7.2. Khoản vay có giai đoạn lãi suất ưu đãi và lãi suất thả nổi

Hồ sơ khoản vay cần phân biệt:

- Giai đoạn ưu đãi: mức lãi, thời gian bắt đầu và kết thúc.
- Giai đoạn thả nổi: lãi tham chiếu, biên độ, chu kỳ điều chỉnh, ngày chốt lãi tham chiếu và mức sàn/trần nếu có.
- Ngày điều chỉnh: ngày hợp đồng quy định để bắt đầu áp dụng mức lãi mới.
- Kỳ tính lãi: khoảng thời gian dùng để tính lãi phải trả.
- Thông báo: nội dung, thời điểm và bằng chứng thông báo mức lãi mới theo điều khoản.

Ví dụ, hợp đồng ký ngày 15/12/2026 có lãi suất ưu đãi 7,0%/năm trong 12 tháng, sau đó chuyển sang lãi tham chiếu cộng biên độ 3,0%. Phiên bản sản phẩm phát hành ngày 01/01/2027 thay đổi biên độ áp dụng cho hợp đồng mới thành 3,2%. Nếu hợp đồng hiện hữu đã cố định biên độ 3,0% cho giai đoạn sau ưu đãi, không được tự thay thành 3,2%. Nếu hợp đồng quy định biên độ có thể thay đổi theo cơ chế thông báo, ngân hàng phải thực hiện đúng cơ chế đó.

### 7.3. Giải ngân nhiều lần và phiên bản hạn mức

Với hạn mức tín dụng giải ngân nhiều lần, phải xác định phiên bản nào chi phối hạn mức được phê duyệt và từng lần giải ngân. Ví dụ, hợp đồng hạn mức có hiệu lực trong 12 tháng; khách hàng giải ngân lần đầu trong tháng 1 và lần tiếp theo trong tháng 4. Việc phát hành sản phẩm mới trong tháng 3 không tự động thay đổi hạn mức, mục đích vay, lãi suất hoặc phí của hợp đồng cũ. Các lần giải ngân tiếp theo vẫn phải tuân thủ hợp đồng hiện hữu, trừ khi hợp đồng quy định mỗi lần giải ngân có điều kiện riêng hoặc hai bên đã ký sửa đổi.

Khi điều chỉnh hạn mức, gia hạn hoặc tái cấu trúc, hồ sơ phải ghi rõ đây là sửa đổi hợp đồng hiện hữu hay khoản cấp tín dụng mới. Điều đó quyết định ngày hiệu lực, phiên bản điều kiện, cách tính lãi và các khoản phí liên quan.

## 8. Áp dụng phiên bản biểu phí cho giao dịch

### 8.1. Chọn phí theo sự kiện nghiệp vụ

Một khoản phí có thể được xác định tại thời điểm ngân hàng chấp nhận lệnh, nhưng được thu sau đó. Quy tắc áp dụng phải nêu rõ sự kiện nào khóa mức phí.

Ví dụ, ngân hàng công bố phí chuyển tiền từ 2.000 đồng lên 3.000 đồng, có hiệu lực lúc 00:00 ngày 01/04. Với lệnh được tiếp nhận lúc 23:59 ngày 31/03 nhưng được gửi qua mạng sau 00:00 ngày 01/04, ngân hàng phải áp dụng quy tắc đã công bố cho kênh đó:

- Nếu phí được khóa tại thời điểm ngân hàng chấp nhận lệnh, dùng mức 2.000 đồng.
- Nếu phí được xác định tại thời điểm giao dịch thực hiện, dùng mức 3.000 đồng.
- Nếu kênh báo giá và khách hàng xác nhận phí trước khi gửi lệnh, cần lưu báo giá, thời hạn hiệu lực và bằng chứng khách hàng chấp nhận.

Không được để cùng một loại lệnh trong cùng điều kiện có lúc lấy ngày tạo lệnh, lúc lấy ngày hạch toán, lúc lấy ngày gửi qua mạng mà không có quy tắc nhất quán.

### 8.2. Phí định kỳ và kỳ tính phí

Với phí quản lý tài khoản hàng tháng, cần xác định kỳ tính phí, ngày đánh giá điều kiện miễn phí và ngày thu tiền. Ví dụ:

- Kỳ tính phí: tháng 3.
- Điều kiện miễn phí: số dư bình quân hoặc số lượng giao dịch trong tháng 3.
- Phiên bản biểu phí: phiên bản có hiệu lực theo quy tắc kỳ tính phí.
- Ngày trích nợ: 02/04.
- Số tiền thu: mức phí sau khi xét miễn/giảm và thuế theo quy định.

Nếu biểu phí mới có hiệu lực từ 15/03, ngân hàng phải nêu rõ phí tháng 3 áp dụng theo một mức cho cả tháng, chia theo ngày, hay theo phiên bản tại ngày chốt điều kiện. Cách tính phải được công bố và phù hợp với thỏa thuận sản phẩm. Không tự ý chia tỷ lệ theo ngày nếu biểu phí không quy định như vậy.

### 8.3. Miễn/giảm phí và thứ tự áp dụng

Một giao dịch có thể đồng thời thỏa mãn nhiều điều kiện ưu đãi, chẳng hạn khách hàng thuộc gói tài khoản miễn phí, được hưởng chương trình ưu đãi và thực hiện giao dịch qua kênh số. Ngân hàng cần xác định thứ tự áp dụng:

1. Kiểm tra giao dịch có thuộc phạm vi biểu phí hay không.
2. Xác định khách hàng và tài khoản có đủ điều kiện hưởng gói/ưu đãi tại thời điểm quy định hay không.
3. Áp dụng quy tắc miễn phí hoặc mức giảm có thứ tự ưu tiên đã công bố.
4. Áp dụng mức sàn/trần và quy tắc thuế, làm tròn.
5. Lưu lý do miễn/giảm và phiên bản chính sách tương ứng.

Nếu một khách hàng được miễn phí theo gói tài khoản, không nên vừa ghi nhận doanh thu phí đầy đủ vừa ghi một khoản giảm phí không có căn cứ. Hồ sơ phải thể hiện số phí niêm yết, số giảm, số thực thu và lý do.

### 8.4. Giao dịch bị hủy, từ chối hoặc hoàn trả

Nếu giao dịch bị từ chối sau khi đã thu phí, việc hoàn phí cần theo chính sách của loại giao dịch và điều khoản khách hàng đã chấp nhận. Nếu giao dịch được hoàn trả do ngân hàng nhận từ chối, cần xác định phí ban đầu có được hoàn toàn bộ, hoàn một phần hay không hoàn.

Khi hoàn phí cho giao dịch cũ, phải tham chiếu giao dịch gốc và chính sách hoàn phí gắn với giao dịch đó. Không được lấy biểu phí đang hiệu lực tại ngày hoàn để tính lại khoản phí lịch sử, trừ khi quy định hoàn phí nêu rõ cách làm này.

## 9. Bút toán và ảnh hưởng đến số dư khi đổi phiên bản

Thay đổi phiên bản có thể làm thay đổi số tiền phải thu hoặc phải trả, nhưng bản thân việc phát hành phiên bản mới không tạo bút toán trên tài khoản khách hàng. Bút toán chỉ phát sinh khi có sự kiện nghiệp vụ như mở sản phẩm, tính lãi, thu phí, giải ngân, trả nợ, tất toán hoặc điều chỉnh được phê duyệt.

### 9.1. Thu phí chuyển tiền

Giả sử khách hàng chuyển 500.000 đồng. Phí theo phiên bản cũ là 2.000 đồng, phí theo phiên bản mới là 3.000 đồng. Nếu giao dịch thuộc thời điểm áp dụng phiên bản mới và khách hàng phải trả phí, ngân hàng ghi nhận tổng giảm nghĩa vụ tiền gửi 503.000 đồng.

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Nghĩa vụ tiền gửi khách hàng | 503.000 |  |
| Khoản phải trả thanh toán liên ngân hàng |  | 500.000 |
| Thu nhập phí dịch vụ |  | 3.000 |
| **Tổng** | **503.000** | **503.000** |

Nếu giao dịch thuộc phiên bản cũ, phí là 2.000 đồng và tổng ghi nợ là 502.000 đồng. Nếu khách hàng được miễn phí, không ghi nhận khoản thu phí 3.000 đồng; hồ sơ cần lưu lý do miễn và phiên bản ưu đãi.

Tên tài khoản kế toán và thời điểm ghi nhận doanh thu thực tế phụ thuộc chính sách kế toán của ngân hàng. Bảng trên minh họa quan hệ Nợ/Có, không thay thế hệ thống tài khoản và quy định ghi nhận doanh thu.

### 9.2. Trích phí quản lý tài khoản

Giả sử phí quản lý tài khoản tháng là 20.000 đồng và được thu vào đầu tháng sau. Khi đến kỳ thu, ngân hàng kiểm tra phiên bản biểu phí áp dụng cho kỳ, điều kiện miễn/giảm và số dư tài khoản. Nếu thu thành công, nghĩa vụ tiền gửi khách hàng giảm 20.000 đồng, đối ứng với tài khoản thu nhập phí hoặc khoản phải thu phí theo chính sách kế toán.

Nếu tài khoản không đủ số dư, ngân hàng cần xử lý theo điều khoản: ghi nhận khoản phải thu, chờ thu, miễn phí hoặc xử lý khác. Không được tự biến khoản phí chưa thu thành khoản ghi nợ thành công trên sao kê khách hàng.

### 9.3. Tính và trả lãi tiền gửi

Khi lãi suất thay đổi giữa kỳ, ngân hàng tính riêng từng khoảng thời gian theo lãi suất và số dư tương ứng. Khi ghi nhận lãi phải trả, bút toán thường làm tăng chi phí lãi hoặc khoản phải trả lãi và tăng nghĩa vụ tiền gửi nếu lãi được nhập gốc/tài khoản.

Hồ sơ cần lưu phiên bản lãi suất cho từng khoảng tính lãi, ngày giá trị, số dư chịu lãi, số ngày, cơ sở tính lãi, số tiền lãi trước/sau làm tròn và bút toán ghi nhận. Nếu có điều chỉnh lãi hồi tố hợp lệ, cần có bút toán điều chỉnh riêng và lý do.

### 9.4. Thu nợ và phí liên quan khoản vay

Khi thu nợ, ngân hàng phải phân bổ khoản tiền nhận được theo thứ tự đã thỏa thuận: phí, lãi, gốc hoặc thứ tự khác của sản phẩm. Nếu biểu phí thay đổi, phí tất toán trước hạn hoặc phí trả nợ trước hạn phải được chọn theo điều khoản hợp đồng và sự kiện tất toán, không lấy tùy tiện biểu phí mới nhất.

Một khoản thu nợ cần thể hiện rõ số tiền khách hàng trả, phần phân bổ vào gốc, lãi, phí, thuế nếu có và dư nợ còn lại sau giao dịch. Tổng các cấu phần phải bằng tổng tiền thu, có xét quy tắc làm tròn.

## 10. Thay đổi phiên bản đối với khách hàng hiện hữu

Khi phát hành phiên bản mới, ngân hàng phải phân loại thay đổi trước khi áp dụng:

| Loại thay đổi | Ví dụ | Cách xử lý cần xác định |
|---|---|---|
| Chỉ áp dụng cho hợp đồng mới | Thay đổi lãi suất tiền gửi có kỳ hạn mới mở. | Giữ điều kiện đã ký của hợp đồng hiện hữu; dùng phiên bản mới cho hợp đồng mới. |
| Áp dụng tại kỳ tái tục | Thay đổi lãi suất kỳ tiền gửi tiếp theo. | Chọn phiên bản tại ngày bắt đầu kỳ mới theo thỏa thuận tái tục và thông báo. |
| Thay đổi theo cơ chế hợp đồng | Lãi suất vay thả nổi hoặc phí được điều chỉnh theo điều khoản. | Tính từ ngày điều chỉnh đã quy định, lưu căn cứ, thông báo và cách tính. |
| Thay đổi cần khách hàng chấp thuận | Thay đổi điều kiện trọng yếu của tài khoản hoặc khoản vay. | Thu thập chấp thuận theo quy trình và quy định áp dụng trước khi dùng điều kiện mới. |
| Thay đổi bắt buộc theo yêu cầu pháp lý/quản lý | Cập nhật điều kiện do quy định mới. | Xác định phạm vi, ngày phải tuân thủ, cách thông báo và cách xử lý hợp đồng hiện hữu theo quy định. |
| Dừng sản phẩm | Ngừng mở mới một sản phẩm. | Chặn mở mới từ ngày hiệu lực; xác định quyền lợi, nghĩa vụ và dịch vụ tiếp tục cho hợp đồng đang tồn tại. |

### 10.1. Giữ điều kiện cũ cho hợp đồng hiện hữu

Cách xử lý này thường phù hợp khi hợp đồng đã cố định lãi suất hoặc điều kiện trong một kỳ. Hồ sơ khách hàng tiếp tục tham chiếu phiên bản gốc. Các giao dịch phát sinh trong vòng đời hợp đồng như trả lãi, rút trước hạn hoặc tất toán vẫn phải tính theo điều khoản gắn với hợp đồng đó.

### 10.2. Chuyển sang điều kiện mới theo ngày hoặc kỳ xác định

Một số sản phẩm cho phép thay đổi lãi suất hoặc phí theo chu kỳ. Khi đó phải lưu ngày bắt đầu điều kiện mới, căn cứ điều chỉnh, giá trị cũ/mới và thông báo đã gửi. Nếu thay đổi giữa kỳ, cần xác định có tách kỳ tính lãi/phí hay không.

### 10.3. Chuyển đổi có sự chấp thuận

Nếu thay đổi cần khách hàng đồng ý, hồ sơ phải lưu nội dung đã thông báo, phiên bản đề xuất, thời hạn phản hồi, cách chấp thuận và thời điểm điều kiện mới có hiệu lực. Nếu khách hàng không chấp thuận, ngân hàng phải xử lý theo hợp đồng và quy định áp dụng, ví dụ tiếp tục điều kiện cũ, cho phép chấm dứt hoặc áp dụng phương án khác đã công bố.

### 10.4. Hồi tố và sửa sai

Ngày hiệu lực trong quá khứ chỉ nên được điều chỉnh khi có căn cứ và phê duyệt rõ ràng. Khi sửa một phiên bản đã được dùng để tính lãi hoặc phí, ngân hàng phải xác định toàn bộ hồ sơ và giao dịch bị ảnh hưởng, số tiền chênh lệch, hướng hoàn/thu bổ sung, kỳ kế toán liên quan và thông báo khách hàng nếu cần.

Không được ghi đè phiên bản cũ để làm thay đổi kết quả lịch sử mà không lưu dấu vết. Mọi điều chỉnh phải truy ngược được giá trị trước, giá trị sau, lý do, người phê duyệt và danh sách đối tượng chịu ảnh hưởng.

## 11. Xử lý ngoại lệ khi chọn hoặc áp dụng phiên bản

| Ngoại lệ | Ví dụ | Cách xử lý nghiệp vụ |
|---|---|---|
| Không tìm thấy phiên bản có hiệu lực | Mở tiền gửi vào thời điểm không có phiên bản phù hợp. | Từ chối hoặc tạm dừng mở sản phẩm; chuyển kiểm tra người quản lý sản phẩm, không tự lấy phiên bản gần nhất. |
| Hai phiên bản chồng lấn | Hai biểu phí cùng áp dụng cho một loại chuyển tiền, cùng kênh và phân khúc. | Dừng áp dụng tự động cho phạm vi xung đột; xác định phiên bản đúng và xử lý các giao dịch đã phát sinh theo quyết định được duyệt. |
| Có khoảng trống hiệu lực | Phiên bản cũ kết thúc nhưng phiên bản mới chưa bắt đầu. | Không tự dùng phiên bản đã hết hiệu lực; xử lý theo phương án dự phòng đã phê duyệt hoặc tạm dừng nhận giao dịch. |
| Phiên bản bị rút trước ngày hiệu lực | Biểu phí mới bị hủy sau khi đã thông báo. | Ghi nhận quyết định rút, thông báo đính chính và xác định phiên bản tiếp tục áp dụng. |
| Giao dịch qua giờ cắt | Lệnh nhận trước ngày đổi phí nhưng xử lý sau ngày đổi phí. | Chọn phiên bản theo sự kiện đã quy định cho kênh; lưu thời điểm nhận, chấp nhận, gửi và hạch toán. |
| Giao dịch gửi lại sau timeout | Cùng lệnh được truyền lại khi chưa rõ kết quả. | Dùng mã lệnh gốc, trả trạng thái giao dịch đã có và giữ nguyên phiên bản phí đã khóa theo quy tắc giao dịch. |
| Hai lệnh độc lập cùng lúc | Khách hàng xác nhận hai lệnh riêng biệt cùng tài khoản và cùng số tiền. | Mỗi lệnh chọn phiên bản phí theo quy tắc của chính nó; xử lý như hai nghĩa vụ riêng nếu đủ điều kiện. |
| Hoàn phí sau khi biểu phí đã đổi | Giao dịch tháng trước bị trả lại trong tháng này. | Dùng quy tắc hoàn của giao dịch gốc; liên kết bút toán hoàn với khoản phí ban đầu. |
| Hồ sơ hợp đồng thiếu phiên bản | Không xác định được điều kiện đã thỏa thuận. | Tra cứu bằng chứng hợp đồng và lịch sử phê duyệt; đưa vào tra soát, không áp phiên bản hiện tại theo suy đoán. |
| Cập nhật sai ngày hiệu lực | Phiên bản mới được kích hoạt sớm hơn ngày đã phê duyệt. | Khoanh vùng giao dịch chịu ảnh hưởng, tính lại chênh lệch, lập điều chỉnh và thông báo theo quy trình. |

### 11.1. Giao dịch chưa rõ kết quả khi biểu phí thay đổi

Giả sử khách hàng gửi lệnh chuyển tiền lúc 23:59 ngày 31/03. Ngân hàng ghi nợ tài khoản và gửi lệnh ra mạng, nhưng bị timeout. Đến ngày 01/04, biểu phí mới bắt đầu có hiệu lực. Khách hàng bấm gửi lại lệnh vì chưa thấy kết quả.

Ngân hàng phải tra cứu lệnh gốc bằng mã tham chiếu ban đầu. Nếu đó là cùng một lệnh, ngân hàng không được tạo lần ghi nợ thứ hai hoặc tính lại phí theo biểu phí mới chỉ vì lần truyền lại diễn ra vào ngày 01/04. Phí của giao dịch gốc được xác định theo quy tắc khóa phí đã công bố cho kênh và thời điểm ban đầu. Nếu khách hàng thực sự tạo một lệnh mới độc lập sau ngày hiệu lực, lệnh mới được chọn phiên bản phí theo sự kiện của chính lệnh đó.

### 11.2. Hai lệnh hợp lệ không phải giao dịch trùng

Nếu khách hàng xác nhận hai lệnh độc lập, mỗi lệnh có mã riêng và có bằng chứng chấp thuận riêng, ngân hàng phải xử lý từng lệnh theo số dư, hạn mức và biểu phí áp dụng. Hai lệnh có cùng số tiền, người nhận và thời điểm gần nhau không đủ để kết luận là một lệnh bị gửi lại.

Ví dụ, khách hàng gửi hai khoản thanh toán 400.000 đồng cho cùng người thụ hưởng nhưng thanh toán hai hóa đơn khác nhau. Nếu có hai mã lệnh và hai lần xác nhận hợp lệ, mỗi lệnh có thể chịu một khoản phí riêng theo biểu phí. Không tự gộp thành một lệnh 800.000 đồng để tính phí khác, trừ khi sản phẩm quy định rõ cơ chế gộp.

## 12. Kiểm soát phê duyệt và bằng chứng thay đổi

Thay đổi phiên bản có thể tác động đến thu nhập phí, chi phí lãi, nghĩa vụ với người gửi tiền, lợi ích khách hàng và rủi ro tuân thủ. Hồ sơ phê duyệt cần phản ánh đúng các tác động này.

| Nội dung thay đổi | Bên cần rà soát theo phân công ngân hàng | Bằng chứng cần lưu |
|---|---|---|
| Lãi suất tiền gửi | Đơn vị quản lý nguồn vốn/giá vốn, sản phẩm, tài chính và cấp phê duyệt. | Mức lãi, phạm vi, thời hạn, ngày hiệu lực, quyết định phê duyệt. |
| Lãi suất và phí tín dụng | Đơn vị tín dụng, quản lý rủi ro, tài chính và cấp phê duyệt. | Điều kiện tín dụng, biên độ, lịch điều chỉnh, phí, hồ sơ sửa đổi hợp đồng. |
| Phí thanh toán | Đơn vị thanh toán, sản phẩm, vận hành, tài chính và tuân thủ theo phạm vi. | Phạm vi kênh, tuyến, phí đối tác, mức thu, miễn/giảm, ngày hiệu lực. |
| Phí tài khoản | Đơn vị quản lý tài khoản, sản phẩm, vận hành và tài chính. | Kỳ tính phí, điều kiện miễn phí, mức sàn/trần và cách thu. |
| Thay đổi tác động hợp đồng hiện hữu | Đơn vị pháp chế/tuân thủ và đơn vị quản lý quan hệ khách hàng theo quy định. | Điều khoản cho phép thay đổi, thông báo, chấp thuận và danh sách hợp đồng chịu ảnh hưởng. |

Một thay đổi chỉ được áp dụng khi đủ phê duyệt theo phân quyền và có ngày hiệu lực rõ ràng. Người nhập nội dung, người kiểm tra và người phê duyệt cần được phân biệt theo quy tắc kiểm soát nội bộ. Mọi sửa đổi sau phê duyệt phải tạo dấu vết mới và được duyệt lại nếu thay đổi làm khác nội dung đã thông qua.

## 13. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau xác nhận ngân hàng chọn đúng phiên bản và tính đúng số tiền theo điều kiện đã cam kết. Ngày giờ trong ca kiểm thử phải xác định rõ múi giờ, ngày làm việc và giờ cắt của kênh.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Mở sản phẩm khi chỉ có một phiên bản phù hợp đang hiệu lực. | Hồ sơ khách hàng lưu đúng mã phiên bản, ngày hiệu lực và bộ điều kiện được chấp thuận. |
| AC-02 | Phiên bản mới đã được phê duyệt nhưng ngày hiệu lực ở tương lai. | Giao dịch trước ngày hiệu lực tiếp tục chọn phiên bản đang áp dụng; phiên bản tương lai không được dùng sớm. |
| AC-03 | Hai phiên bản có khoảng hiệu lực chồng lấn trong cùng phạm vi. | Hệ thống nghiệp vụ không tự chọn tùy tiện; phạm vi xung đột bị chặn hoặc xử lý theo quy tắc ưu tiên đã phê duyệt và có dấu vết. |
| AC-04 | Không có phiên bản phù hợp tại ngày nghiệp vụ. | Giao dịch bị chặn hoặc chuyển xử lý ngoại lệ; không tự dùng phiên bản gần nhất đã hết hiệu lực. |
| AC-05 | Tiền gửi kỳ hạn mở trước ngày đổi lãi suất, đáo hạn sau ngày đổi. | Nếu hợp đồng cố định lãi, khoản tiền gửi giữ đúng lãi suất và điều kiện của hợp đồng đến hết kỳ; phiên bản mới chỉ áp dụng theo quy tắc cho khoản mới/tái tục. |
| AC-06 | Tiền gửi tái tục sau ngày hiệu lực phiên bản mới. | Kỳ mới dùng đúng phiên bản tại ngày bắt đầu kỳ mới theo lựa chọn và thỏa thuận tái tục; kỳ cũ được quyết toán theo điều kiện cũ. |
| AC-07 | Lãi suất thay đổi giữa kỳ tính lãi đối với sản phẩm cho phép thay đổi. | Lãi được tách theo từng khoảng hiệu lực, số dư, số ngày và quy ước tính lãi; tổng lãi khớp quy tắc làm tròn. |
| AC-08 | Khoản vay cố định lãi suất có phiên bản sản phẩm mới phát hành sau ngày ký. | Khoản vay hiện hữu giữ điều kiện đã ký; chỉ thay đổi khi có căn cứ hợp đồng và phê duyệt hợp lệ. |
| AC-09 | Khoản vay thả nổi đến ngày điều chỉnh lãi. | Mức lãi mới được tính từ nguồn tham chiếu, biên độ, ngày quan sát và ngày hiệu lực đã thỏa thuận; lưu bằng chứng thông báo. |
| AC-10 | Lệnh chuyển tiền qua thời điểm đổi biểu phí. | Mức phí được chọn theo sự kiện khóa phí đã công bố cho kênh; lưu thời điểm nhận/chấp nhận/thực hiện và phiên bản phí được dùng. |
| AC-11 | Phí định kỳ tính trong tháng nhưng trích nợ đầu tháng sau. | Mức phí được chọn theo kỳ tính phí và quy tắc đã công bố; ngày trích nợ không tự làm thay đổi phiên bản của kỳ trước. |
| AC-12 | Khách hàng đủ điều kiện miễn/giảm phí. | Phí niêm yết, mức giảm, số thực thu, lý do ưu đãi và phiên bản chính sách được lưu; không ghi nhận thu phí sai. |
| AC-13 | Giao dịch bị gửi lại sau timeout khi biểu phí đã đổi. | Cùng mã lệnh và nội dung chỉ có một giao dịch kinh tế, một lần ghi nợ và một lần tính phí theo quy tắc của giao dịch gốc; lần gửi lại trả trạng thái gốc. |
| AC-14 | Hai lệnh độc lập cùng tài khoản, cùng người nhận và cùng số tiền. | Hai lệnh có bằng chứng xác nhận riêng được xử lý độc lập; phí và bút toán theo từng lệnh nếu biểu phí quy định thu theo giao dịch. |
| AC-15 | Hoàn phí cho giao dịch phát sinh theo biểu phí cũ sau khi biểu phí mới đã có hiệu lực. | Khoản hoàn tham chiếu giao dịch và phí gốc, tuân theo chính sách hoàn tại giao dịch gốc; không tính lại bằng mức phí hiện tại nếu không có quy định. |
| AC-16 | Phiên bản cũ đã hết hiệu lực nhưng cần tra soát giao dịch lịch sử. | Có thể truy xuất nguyên trạng điều kiện, ngày hiệu lực, phê duyệt và phép tính đã áp dụng tại thời điểm giao dịch. |
| AC-17 | Điều chỉnh hồi tố được phê duyệt. | Có lý do, người duyệt, giá trị trước/sau, danh sách hợp đồng/giao dịch ảnh hưởng, số tiền điều chỉnh và bút toán/thông báo liên quan. |
| AC-18 | Tải cao với nhiều lệnh tại thời điểm đổi phiên bản. | Mỗi lệnh được gán nhất quán một phiên bản theo thời điểm nghiệp vụ; không có lệnh dùng lẫn hai mức phí, ghi nợ trùng hoặc không truy vết được phiên bản đã áp dụng. |

Một kết quả nghiệm thu cần lưu mã sản phẩm, mã phiên bản, khoảng hiệu lực, mã hợp đồng/tài khoản, sự kiện chọn phiên bản, thời điểm nghiệp vụ, mức lãi/phí, số tiền trước và sau tính toán, bút toán và bằng chứng phê duyệt. Với giao dịch có retry, cần lưu mã lệnh gốc và kết quả tra cứu để chứng minh không phát sinh khoản thu thứ hai.

## 14. Checklist rà soát một thay đổi phiên bản

Trước khi phát hành hoặc xử lý một giao dịch chịu ảnh hưởng bởi phiên bản mới, cần trả lời được:

- Phiên bản thay đổi điều kiện sản phẩm, biểu phí hay cả hai?
- Phạm vi áp dụng là sản phẩm, phân khúc, kênh, đồng tiền và loại giao dịch nào?
- Ai phê duyệt và bằng chứng phê duyệt ở đâu?
- Ngày công bố và ngày bắt đầu hiệu lực có rõ múi giờ, ngày làm việc và giờ cắt không?
- Sự kiện nghiệp vụ nào quyết định phiên bản được chọn?
- Hợp đồng hiện hữu được giữ điều kiện cũ, chuyển đổi theo kỳ hay cần khách hàng chấp thuận?
- Lãi suất, phí, miễn giảm, thuế và làm tròn được tính như thế nào?
- Ngày tính phí/lãi có khác ngày hạch toán hoặc ngày thu tiền không?
- Khi timeout và gửi lại, mã lệnh gốc và phiên bản phí có được giữ không?
- Hai lệnh hợp lệ có được phân biệt và tính phí riêng theo quy tắc không?
- Nếu phiên bản bị rút, chồng lấn hoặc hồi tố, giao dịch đã phát sinh được xử lý thế nào?
- Hồ sơ có đủ dữ liệu để tái lập chính xác số lãi/phí đã tính trong quá khứ không?

Một phiên bản được quản lý tốt phải trả lời được vì sao khách hàng được hưởng một mức lãi, chịu một khoản phí hoặc được miễn phí tại đúng thời điểm phát sinh sự kiện. Khi có thể truy lại hợp đồng, phiên bản, ngày hiệu lực, quy tắc chọn và bút toán, ngân hàng có căn cứ để giải thích số dư và xử lý khiếu nại mà không làm sai lệch lịch sử giao dịch.

