# Mô hình trạng thái, sự kiện, guard và chuyển tiếp

Trong **VALIDATION_TESTING_TEST_DESIGN**, mô hình hóa hành vi giúp biến quy tắc nghiệp vụ thành một cấu trúc có thể phân tích và kiểm thử. Nhiều chức năng không chỉ nhận một đầu vào rồi trả về một kết quả; kết quả còn phụ thuộc vào trạng thái hiện tại, sự kiện vừa xảy ra và các điều kiện phải thỏa mãn. Ví dụ, một đơn hàng có thể được thanh toán khi đang chờ thanh toán, nhưng không thể chuyển sang trạng thái đã giao trước khi được xử lý và vận chuyển.

Mô hình trạng thái mô tả hệ thống có thể ở những trạng thái nào và điều gì làm hệ thống chuyển từ trạng thái này sang trạng thái khác. Khi xác định rõ trạng thái, sự kiện, guard và hành động của từng chuyển tiếp, nhóm có thể tìm ra đường đi hợp lệ, tình huống bị từ chối, các trường hợp biên và những rủi ro do sự kiện đến trùng hoặc sai thứ tự. Mô hình cũng tạo cơ sở để truy vết từ yêu cầu đến test case và đánh giá độ bao phủ hành vi.

## 1. Bốn thành phần cốt lõi

Một mô hình trạng thái cơ bản có bốn thành phần liên quan:

| Thành phần | Ý nghĩa | Câu hỏi khi phân tích |
|---|---|---|
| Trạng thái (state) | Tình trạng có ý nghĩa của đối tượng hoặc quy trình tại một thời điểm | Đối tượng đang ở giai đoạn nào? |
| Sự kiện (event) | Điều xảy ra hoặc yêu cầu được gửi, có thể kích hoạt xử lý | Điều gì khiến hệ thống xem xét thay đổi trạng thái? |
| Guard | Điều kiện logic phải đúng để một chuyển tiếp được phép xảy ra | Với sự kiện này, điều kiện nào phải được thỏa mãn? |
| Chuyển tiếp (transition) | Quy tắc đi từ trạng thái nguồn sang trạng thái đích khi sự kiện và guard phù hợp | Hệ thống chuyển sang đâu và thực hiện hành động nào? |

Có thể biểu diễn một chuyển tiếp bằng cấu trúc:

~~~text
(Trạng thái nguồn, Sự kiện, Guard)
    -> (Trạng thái đích, Hành động)
~~~

Ví dụ: khi đơn hàng đang ở trạng thái **PENDING_PAYMENT**, sự kiện **paymentConfirmed** chỉ đưa đơn sang **PAID** nếu số tiền thanh toán khớp tổng tiền đơn và giao dịch thuộc đúng đơn hàng. Hành động đi kèm có thể ghi nhận giao dịch đã xác nhận và phát sự kiện nghiệp vụ theo hợp đồng.

### Trạng thái

Trạng thái mô tả một tình trạng ổn định, có ý nghĩa đối với quy tắc nghiệp vụ. Một trạng thái tốt thường có các đặc điểm:

- Có thể phân biệt với những trạng thái khác bằng quy tắc hoặc hành vi.
- Xác định được điều gì được phép và không được phép thực hiện.
- Có thể quan sát hoặc suy ra qua một giao diện, hợp đồng hay dữ liệu được công bố.
- Có điều kiện đi vào, duy trì hoặc rời khỏi trạng thái nếu nghiệp vụ cần quy định.

Ví dụ, **PENDING_PAYMENT** và **PAID** là hai trạng thái khác nhau vì chúng cho phép các hành động khác nhau. Trong trạng thái chờ thanh toán, hệ thống có thể chấp nhận xác nhận thanh toán hoặc hủy theo chính sách. Khi đã thanh toán, hệ thống có thể cho phép bắt đầu xử lý đơn và phải ngăn việc ghi nhận một khoản thanh toán thành công thứ hai như một giao dịch mới ngoài ý muốn.

Đừng tạo trạng thái chỉ để phản ánh từng thao tác kỹ thuật nếu chúng không tạo ra khác biệt về quy tắc hoặc hành vi. Ngược lại, nếu hai tình trạng có quyền, nghĩa vụ hoặc cách xử lý khác nhau, gộp chúng vào một trạng thái có thể làm mất điều kiện kiểm thử quan trọng.

### Sự kiện

Sự kiện là tín hiệu khiến mô hình xem xét một chuyển tiếp. Sự kiện thường có tên thể hiện điều đã xảy ra hoặc hành động được yêu cầu, chẳng hạn **submitOrder**, **paymentConfirmed**, **cancelRequested**, **paymentDeadlineReached** hoặc **deliveryConfirmed**. Sự kiện có thể mang dữ liệu như mã đơn, mã giao dịch, số tiền, thời điểm và nguồn phát.

Trong hệ thống phân tán, cần phân biệt:

- **Command (lệnh):** yêu cầu một tác nhân gửi đến hệ thống để đề nghị thực hiện điều gì đó, ví dụ yêu cầu hủy đơn.
- **Event (sự kiện):** thông tin rằng một việc đã xảy ra, ví dụ đơn hàng đã được hủy hoặc thanh toán đã được xác nhận.

Một số mô hình đơn giản gọi chung đầu vào kích hoạt chuyển tiếp là sự kiện. Tuy vậy, phân biệt lệnh và sự kiện sẽ giúp làm rõ ai có quyền yêu cầu hành động, ai chịu trách nhiệm xác nhận kết quả và hệ thống nào phát thông tin sau khi hành động hoàn tất.

Sự kiện cần có dữ liệu đủ để kiểm tra quy tắc liên quan. Ví dụ, sự kiện thanh toán được xác nhận có thể mang mã giao dịch, mã đơn, số tiền, loại tiền và kết quả xác thực. Test phải kiểm tra cả nội dung sự kiện và cách hệ thống xử lý khi thiếu trường, sai định dạng hoặc dữ liệu không khớp.

### Guard

Guard là biểu thức logic quyết định một chuyển tiếp có được phép thực hiện hay không. Guard được đánh giá trong ngữ cảnh của trạng thái hiện tại, sự kiện và dữ liệu nghiệp vụ.

Ví dụ:

~~~text
event = paymentConfirmed
guard = orderIdMatches
        AND amountMatches
        AND currencyMatches
        AND paymentIsAuthentic
~~~

Guard nên biểu đạt điều kiện nghiệp vụ rõ ràng và có thể kiểm tra. Nếu guard sai, chuyển tiếp tương ứng không được thực hiện. Hệ thống cần có chính sách xác định cho sự kiện không hợp lệ: từ chối với lỗi phù hợp, bỏ qua, ghi nhận để điều tra, đưa vào hàng chờ xử lý hoặc thực hiện quy trình bù trừ. Chính sách cụ thể phải lấy từ yêu cầu và hợp đồng; không tự suy ra rằng mọi sự kiện bị chặn đều phải trả cùng một mã lỗi.

Nên giữ guard không có tác dụng phụ. Việc đánh giá điều kiện không nên tự trừ tồn kho, gửi thông báo hoặc ghi nhận thanh toán, vì điều đó làm kết quả khó dự đoán khi guard được đánh giá lại. Các thay đổi dữ liệu nên thuộc về hành động của chuyển tiếp đã được chấp nhận.

### Chuyển tiếp và hành động

Chuyển tiếp xác định trạng thái nguồn, sự kiện kích hoạt, guard, trạng thái đích và hành động liên quan. Hành động có thể cập nhật dữ liệu nghiệp vụ, gửi thông báo, tạo tác vụ hoặc phát sự kiện tiếp theo.

Một mô hình chi tiết có thể phân biệt:

- **Hành động khi vào trạng thái (entry action):** chạy khi đối tượng đi vào một trạng thái.
- **Hành động khi rời trạng thái (exit action):** chạy khi đối tượng rời trạng thái.
- **Hành động trên chuyển tiếp:** chạy khi một chuyển tiếp cụ thể được chấp nhận.
- **Chuyển tiếp nội bộ (internal transition):** xử lý sự kiện mà vẫn giữ nguyên trạng thái, nếu mô hình và nghiệp vụ cho phép.

Với mỗi hành động, hãy xác định kết quả quan sát được và cách xử lý khi hành động thất bại. Ví dụ, nếu chuyển đơn sang trạng thái **EXPIRED** phải giải phóng lượng hàng đã giữ, test cần xác minh cả trạng thái mới và lượng hàng khả dụng được cập nhật đúng. Nếu chỉ kiểm tra nhãn trạng thái, test có thể bỏ sót lỗi tác động phụ.

## 2. Xây dựng mô hình từ quy tắc nghiệp vụ

Có thể xây dựng mô hình theo trình tự sau:

1. **Chọn đối tượng và phạm vi.** Xác định mô hình áp dụng cho một đơn hàng, tài khoản, yêu cầu hỗ trợ hay toàn bộ quy trình. Tránh trộn trạng thái của nhiều đối tượng nếu chúng có vòng đời khác nhau.
2. **Thu thập trạng thái có ý nghĩa.** Tìm các giai đoạn nghiệp vụ và xác định quyền, hành động hoặc nghĩa vụ khác nhau ở mỗi giai đoạn.
3. **Liệt kê sự kiện.** Ghi lại hành động của người dùng, phản hồi từ dịch vụ khác, mốc thời gian và sự kiện vận hành.
4. **Xác định chuyển tiếp.** Với từng cặp trạng thái và sự kiện, ghi rõ trạng thái đích nếu chuyển tiếp được chấp nhận.
5. **Viết guard.** Chuyển các cụm như “nếu”, “chỉ khi”, “trước thời hạn”, “đã xác thực” thành điều kiện logic có thể kiểm tra.
6. **Ghi hành động và tác động phụ.** Xác định dữ liệu thay đổi, thông báo, sự kiện phát ra và tài nguyên cần giải phóng.
7. **Xác định trường hợp không hợp lệ.** Xem xét sự kiện đến sai trạng thái, guard sai, sự kiện lặp, sự kiện đến muộn hoặc dữ liệu không đầy đủ.
8. **Xác nhận với chủ sở hữu nghiệp vụ.** Làm rõ các quy tắc còn mơ hồ trước khi dùng mô hình làm oracle cho kiểm thử.

Một mô hình cần có trạng thái bắt đầu và chỉ rõ trạng thái kết thúc nếu vòng đời có điểm kết thúc. Trạng thái kết thúc không nhất thiết có nghĩa dữ liệu bị xóa; nó có thể chỉ có nghĩa quy trình đã hoàn tất và không còn chấp nhận các chuyển tiếp thông thường.

### Ví dụ: vòng đời đơn hàng

Giả sử yêu cầu minh họa quy định:

- Khách hàng gửi đơn hợp lệ thì đơn chuyển sang chờ thanh toán và hệ thống giữ hàng.
- Khi nhận xác nhận thanh toán hợp lệ cho đúng đơn và đúng số tiền, đơn chuyển sang đã thanh toán.
- Đơn đã thanh toán có thể chuyển sang xử lý, sau đó được giao cho đơn vị vận chuyển và cuối cùng được xác nhận đã giao.
- Đơn đang chờ thanh toán có thể bị hủy hoặc hết hạn; khi đó lượng hàng đã giữ được giải phóng.
- Sự kiện thanh toán đến sau khi đơn hết hạn cần được xử lý theo một chính sách riêng đã thống nhất.

Đây là mô hình minh họa để thực hành. Tên trạng thái, chính sách hủy, thời hạn thanh toán và cách xử lý thanh toán đến muộn phải được xác nhận theo yêu cầu thực tế của từng sản phẩm.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: submitOrder [authorized and cartValid and stockAvailable] / reserveStock
    PENDING_PAYMENT --> PAID: paymentConfirmed [orderMatches and amountMatches and paymentAuthentic] / recordPayment
    PENDING_PAYMENT --> CANCELLED: cancelRequested [cancellationAllowed] / releaseStock
    PENDING_PAYMENT --> EXPIRED: paymentDeadlineReached / releaseStock
    PAID --> FULFILLING: startFulfillment / allocateItems
    FULFILLING --> SHIPPED: dispatch / createShipment
    SHIPPED --> DELIVERED: deliveryConfirmed / closeOrder
    CANCELLED --> [*]
    EXPIRED --> [*]
    DELIVERED --> [*]
~~~

Từ mô hình, nhóm có thể đọc được một số quy tắc:

- Không có chuyển tiếp trực tiếp từ **DRAFT** sang **SHIPPED**.
- **paymentConfirmed** chỉ có thể đưa đơn từ **PENDING_PAYMENT** sang **PAID** khi các guard liên quan đều đúng.
- Khi đơn đã **EXPIRED**, sự kiện thanh toán đến muộn không thể được xử lý như một xác nhận thanh toán bình thường.
- Hành động giải phóng hàng cần được kiểm tra khi đơn bị hủy hoặc hết hạn.
- Đơn đã **DELIVERED** là trạng thái kết thúc trong mô hình minh họa; các yêu cầu đổi trả hoặc hoàn tiền sẽ cần một quy trình hoặc mô hình bổ sung.

Sơ đồ không thay thế bảng quy tắc chi tiết. Với mỗi chuyển tiếp, tài liệu nên ghi rõ dữ liệu sự kiện, biểu thức guard, hành động, kết quả quan sát và cách xử lý khi điều kiện không thỏa mãn.

## 3. Biểu diễn mô hình bằng bảng chuyển tiếp

Sơ đồ trạng thái giúp nhìn tổng thể đường đi. Bảng chuyển tiếp hữu ích khi rà soát đầy đủ từng tổ hợp trạng thái và sự kiện:

| Trạng thái hiện tại | Sự kiện | Guard | Trạng thái tiếp theo | Hành động chính |
|---|---|---|---|---|
| DRAFT | submitOrder | Người dùng có quyền, giỏ hàng hợp lệ, còn hàng | PENDING_PAYMENT | Giữ hàng, tạo yêu cầu thanh toán |
| PENDING_PAYMENT | paymentConfirmed | Đúng đơn, đúng số tiền và giao dịch hợp lệ | PAID | Ghi nhận thanh toán |
| PENDING_PAYMENT | cancelRequested | Yêu cầu hủy hợp lệ | CANCELLED | Giải phóng hàng |
| PENDING_PAYMENT | paymentDeadlineReached | Đã đến hạn và chưa thanh toán | EXPIRED | Giải phóng hàng |
| PAID | startFulfillment | Đơn đủ điều kiện xử lý | FULFILLING | Phân bổ hàng |
| FULFILLING | dispatch | Thông tin vận chuyển hợp lệ | SHIPPED | Tạo thông tin giao hàng |
| SHIPPED | deliveryConfirmed | Xác nhận giao hàng hợp lệ | DELIVERED | Hoàn tất đơn |

Bảng này chỉ liệt kê các chuyển tiếp hợp lệ trong ví dụ. Khi phân tích đầy đủ, hãy lập thêm danh sách sự kiện không được chấp nhận ở từng trạng thái và chính sách phản hồi tương ứng. Nếu một trạng thái nhận cùng một sự kiện nhưng có nhiều chuyển tiếp, cần xác định các guard có loại trừ lẫn nhau hay không. Nếu hai guard cùng đúng, mô hình có thể trở nên không xác định vì không rõ chuyển tiếp nào được chọn.

Để mô hình dễ kiểm thử, cần trả lời các câu hỏi:

- Mỗi trạng thái có ít nhất một đường đi vào và đường đi ra phù hợp không?
- Có trạng thái nào không thể đạt tới hoặc không thể rời khỏi mà không có chủ đích không?
- Có chuyển tiếp nào thiếu guard, hành động hoặc kết quả quan sát cần thiết không?
- Có hai chuyển tiếp cùng nhận một sự kiện và cùng thỏa guard không?
- Có sự kiện nào bị bỏ quên, đặc biệt là timeout, hủy, thử lại và phản hồi lỗi từ hệ thống ngoài không?
- Các trạng thái kết thúc có thực sự ngăn những chuyển tiếp không được phép không?

## 4. Từ mô hình trạng thái đến chiến lược kiểm thử

Mô hình cho biết không gian hành vi; kỹ thuật bao phủ cho biết nhóm đã kiểm tra phần nào của không gian đó. Không có một mức bao phủ duy nhất phù hợp cho mọi rủi ro. Hãy chọn tiêu chí theo mức độ ảnh hưởng, độ phức tạp và khả năng xảy ra lỗi.

### Bao phủ trạng thái

**State coverage** yêu cầu test đi qua từng trạng thái cần kiểm tra ít nhất một lần. Tiêu chí này phát hiện trạng thái không thể đạt tới hoặc phần xử lý khi vào trạng thái bị lỗi. Tuy nhiên, chỉ bao phủ trạng thái không chứng minh mọi cách chuyển trạng thái đều đúng.

Ví dụ, một test có thể đi qua **DRAFT**, **PENDING_PAYMENT**, **PAID**, **FULFILLING**, **SHIPPED** và **DELIVERED**, nhưng vẫn chưa kiểm tra đường hủy hoặc hết hạn.

### Bao phủ chuyển tiếp

**Transition coverage** yêu cầu thực hiện từng chuyển tiếp hợp lệ ít nhất một lần. Đây là tiêu chí hữu ích để kiểm tra sự kiện, guard, hành động và trạng thái đích.

Với ví dụ đơn hàng, cần có test cho gửi đơn, xác nhận thanh toán, hủy, hết hạn, bắt đầu xử lý, giao hàng cho đơn vị vận chuyển và xác nhận đã giao. Các chuyển tiếp bị cấm cũng cần có test riêng khi rủi ro đủ cao.

### Bao phủ cặp chuyển tiếp và đường đi

**Transition-pair coverage** kiểm tra các cặp chuyển tiếp liên tiếp. Tiêu chí này có thể phát hiện lỗi chỉ xuất hiện sau một chuỗi hành động, chẳng hạn đơn được thanh toán rồi mới được phép bắt đầu xử lý.

**Path coverage** kiểm tra các đường đi qua mô hình. Nếu mô hình có vòng lặp hoặc số lượng đường đi rất lớn, kiểm tra tất cả đường đi thường không khả thi. Có thể giới hạn độ dài đường đi, chọn đường đi đại diện hoặc ưu tiên các đường có rủi ro cao.

### Bao phủ guard và điều kiện

Mỗi guard cần được kiểm tra cả khi đúng và khi sai. Với guard gồm nhiều điều kiện, cần thiết kế dữ liệu để chứng minh từng điều kiện có ảnh hưởng đến quyết định.

Ví dụ guard thanh toán gồm:

- Mã đơn khớp.
- Số tiền khớp.
- Loại tiền khớp.
- Giao dịch đã được xác thực.

Hãy tạo trường hợp tất cả điều kiện đúng để chuyển tiếp thành công, sau đó lần lượt làm sai từng điều kiện để xác nhận chuyển tiếp bị chặn. Với guard phức tạp và rủi ro cao, có thể áp dụng decision coverage hoặc modified condition/decision coverage (MC/DC) để chứng minh từng điều kiện độc lập có thể làm thay đổi kết quả quyết định.

### Bao phủ sự kiện không hợp lệ

Mô hình cần được kiểm tra khi nhận sự kiện:

- Không hợp lệ ở trạng thái hiện tại, ví dụ yêu cầu giao hàng khi đơn còn ở **DRAFT**.
- Có payload thiếu trường bắt buộc hoặc sai kiểu dữ liệu.
- Lặp lại do bên gửi thử lại sau timeout.
- Đến trễ hoặc sai thứ tự, ví dụ xác nhận thanh toán đến sau khi đơn hết hạn.
- Có mã định danh hoặc dữ liệu tham chiếu không khớp đối tượng.

Đối với mỗi trường hợp, expected result phải nêu rõ trạng thái có giữ nguyên không, tác động phụ có được thực hiện không, phản hồi nào được trả về và sự kiện có được ghi nhận để xử lý tiếp hay không.

## 5. Thiết kế test case từ một chuyển tiếp

Một test case dựa trên mô hình nên chứa ít nhất:

| Trường | Nội dung |
|---|---|
| Test ID | Mã duy nhất của test case |
| Yêu cầu / chuyển tiếp | Mã yêu cầu và quy tắc mô hình liên quan |
| Trạng thái ban đầu | Trạng thái đối tượng trước khi gửi sự kiện |
| Dữ liệu chuẩn bị | Đối tượng, quyền, dữ liệu nghiệp vụ và thời gian cần thiết |
| Sự kiện | Tên sự kiện và payload |
| Guard | Giá trị điều kiện được thiết lập trong test |
| Kết quả kỳ vọng | Trạng thái mới hoặc trạng thái được giữ nguyên |
| Hành động và tác động phụ | Dữ liệu, thông báo, sự kiện hoặc tài nguyên phải thay đổi |
| Bằng chứng | API, giao diện, sự kiện, nhật ký nghiệp vụ hoặc kênh quan sát được hỗ trợ |

Ví dụ test chuyển đơn từ chờ thanh toán sang đã thanh toán:

~~~text
ID: TC-SM-004
Mục tiêu: Chỉ chấp nhận xác nhận thanh toán khớp với đơn hàng
Chuyển tiếp: PENDING_PAYMENT -> PAID
Trạng thái ban đầu:
  - Đơn hàng ORD-100 đang ở PENDING_PAYMENT.
  - Tổng tiền đơn hàng là 500000 VND.
Dữ liệu sự kiện:
  - event: paymentConfirmed
  - orderId: ORD-100
  - amount: 500000
  - currency: VND
  - payment authentication: hợp lệ
Thực hiện:
  - Gửi sự kiện xác nhận thanh toán cho ORD-100.
Kết quả kỳ vọng:
  - Đơn hàng chuyển sang PAID.
  - Giao dịch được liên kết với đúng ORD-100.
  - Hành động ghi nhận thanh toán chỉ được thực hiện một lần
    theo chính sách xử lý trùng đã công bố.
Bằng chứng:
  - Trạng thái đơn qua API hoặc giao diện tra cứu được hỗ trợ.
  - Thông tin giao dịch qua kênh nghiệp vụ được công bố.
  - Sự kiện tiếp theo nếu hợp đồng quy định phải phát.
~~~

Từ test thành công này, tạo các biến thể guard âm: sai mã đơn, sai số tiền, sai loại tiền và giao dịch không hợp lệ. Mỗi biến thể nên thay đổi một điều kiện tại một thời điểm để xác định chính xác guard nào ngăn chuyển tiếp. Expected result cần theo hợp đồng lỗi và chính sách xử lý giao dịch của hệ thống.

Một test khác kiểm tra sự kiện đến sai trạng thái:

~~~text
ID: TC-SM-009
Mục tiêu: Không cho giao đơn khi đơn chưa được xử lý
Trạng thái ban đầu:
  - Đơn hàng ORD-101 đang ở PENDING_PAYMENT.
Sự kiện:
  - dispatch
Thực hiện:
  - Gửi yêu cầu dispatch cho ORD-101.
Kết quả kỳ vọng:
  - Không chuyển đơn sang SHIPPED.
  - Không tạo thông tin vận chuyển.
  - Hệ thống phản hồi hoặc ghi nhận sự kiện theo chính sách
    cho sự kiện không hợp lệ đã thống nhất.
Bằng chứng:
  - Trạng thái đơn.
  - Kết quả tra cứu thông tin vận chuyển.
  - Phản hồi hoặc bản ghi nghiệp vụ được công bố.
~~~

## 6. Kiểm thử các tình huống thời gian và hệ thống phân tán

Mô hình trạng thái đặc biệt hữu ích khi quy trình có timeout, thử lại hoặc sự kiện từ nhiều hệ thống.

**Timeout:** Xác định mốc bắt đầu tính thời gian, thời hạn, múi giờ và cách xử lý khi sự kiện đến đúng thời điểm ranh giới. Test nên kiểm tra ngay trước hạn, tại hạn và ngay sau hạn nếu quy tắc thời gian yêu cầu phân biệt các trường hợp này. Đồng hồ kiểm thử cần được kiểm soát hoặc tiêm vào hệ thống nếu có hỗ trợ để tránh test phụ thuộc vào thời gian thực không ổn định.

**Sự kiện trùng:** Một hệ thống ngoài có thể gửi lại cùng sự kiện khi không nhận được phản hồi. Nếu yêu cầu quy định xử lý idempotent, gửi cùng mã sự kiện nhiều lần không được tạo ra nhiều khoản thanh toán, nhiều đơn vận chuyển hoặc nhiều lần trừ hàng. Kiểm tra cả trạng thái cuối và số lần tác động phụ xảy ra.

**Sự kiện sai thứ tự:** Mạng hoặc hàng đợi có thể khiến thông báo đến không theo thứ tự phát sinh. Ví dụ, thông báo giao hàng đến trước khi hệ thống ghi nhận dispatch. Cần xác định hệ thống từ chối, lưu chờ, thử lại hay xử lý bù. Không chọn một chính sách nếu yêu cầu chưa nêu rõ.

**Cạnh tranh đồng thời:** Hai sự kiện có thể cùng cố gắng thay đổi một đối tượng, chẳng hạn hủy đơn và xác nhận thanh toán xảy ra gần như đồng thời. Mô hình cần quy định kết quả hợp lệ, thứ tự ưu tiên hoặc quy tắc phân xử. Test cần xác minh chỉ một kết quả nhất quán được ghi nhận và không tạo tác động phụ mâu thuẫn.

**Thất bại giữa chuyển tiếp:** Trạng thái có thể đã được cập nhật nhưng hành động phát thông báo thất bại, hoặc hành động cập nhật dữ liệu thành công một phần. Hãy xác định ranh giới giao dịch, cơ chế thử lại và quy tắc bù trừ. Test nên kiểm tra khả năng khôi phục và tính nhất quán theo cam kết của hệ thống.

## 7. Những lỗi thường gặp khi mô hình hóa

1. **Trộn trạng thái với sự kiện.** “Đã thanh toán” là trạng thái; “nhận xác nhận thanh toán” là sự kiện. Dùng lẫn hai khái niệm khiến mô hình khó diễn giải và khó thiết kế test.
2. **Định nghĩa trạng thái quá mơ hồ.** Nếu không chỉ ra quyền hoặc hành vi khác biệt, nhóm khó xác định trạng thái đó cần được kiểm tra như thế nào.
3. **Thiếu guard hoặc viết guard không kiểm chứng được.** Các cụm như “hợp lệ” cần được phân rã thành điều kiện cụ thể và nguồn dữ liệu xác minh.
4. **Guard chồng lấn.** Nhiều chuyển tiếp cùng thỏa mãn một sự kiện có thể tạo kết quả không xác định. Hãy làm rõ tính loại trừ hoặc thứ tự ưu tiên.
5. **Bỏ qua sự kiện không hợp lệ.** Chỉ kiểm tra đường đi thành công không chứng minh hệ thống bảo vệ được trạng thái khỏi hành động sai thứ tự.
6. **Chỉ xác minh trạng thái cuối.** Trạng thái đúng nhưng thông báo gửi trùng, hàng bị trừ hai lần hoặc giao dịch không được liên kết vẫn là lỗi.
7. **Dùng đường đi quá dài cho mọi test.** Một test lớn đi qua nhiều trạng thái có thể khó chẩn đoán khi thất bại. Hãy kết hợp test đường đi ngắn, tập trung vào một chuyển tiếp với một số test luồng xuyên suốt.
8. **Bỏ qua yêu cầu chưa rõ.** Thời hạn, xử lý thanh toán đến muộn và tranh chấp giữa các sự kiện cần được xác nhận trước khi biến thành expected result.

## 8. Truy vết và quản lý thay đổi mô hình

Mỗi trạng thái và chuyển tiếp quan trọng nên liên kết đến một hoặc nhiều yêu cầu. Mỗi test case cũng cần chỉ rõ nó xác minh trạng thái, guard, sự kiện hay hành động nào.

| Mã yêu cầu minh họa | Quy tắc hành vi | Phần mô hình | Test case minh họa |
|---|---|---|---|
| REQ-STATE-01 | Đơn hợp lệ được chuyển sang chờ thanh toán | DRAFT → PENDING_PAYMENT | TC-SM-001 |
| REQ-STATE-02 | Thanh toán hợp lệ đưa đơn sang đã thanh toán | Guard paymentConfirmed | TC-SM-004 |
| REQ-STATE-03 | Đơn chờ thanh toán có thể hết hạn và giải phóng hàng | PENDING_PAYMENT → EXPIRED | TC-SM-006 |
| REQ-STATE-04 | Không giao đơn trước khi xử lý | Chuyển tiếp dispatch | TC-SM-009 |

Các mã trên chỉ là ví dụ về cách truy vết, không phải mã yêu cầu có sẵn của một sản phẩm.

Khi quy tắc nghiệp vụ thay đổi, cập nhật mô hình trước hoặc đồng thời với test case liên quan. Sau đó rà soát:

- Trạng thái mới hoặc bị loại bỏ có làm thay đổi các đường đi hiện tại không?
- Guard được thêm hoặc sửa có yêu cầu thêm test đúng/sai cho từng điều kiện không?
- Hành động mới có tác động phụ cần bằng chứng bổ sung không?
- Sự kiện mới có thể đến ở trạng thái nào và có xung đột với sự kiện cũ không?
- Test case nào đã lỗi thời hoặc không còn truy vết được đến yêu cầu?

Một mô hình được quản lý cùng phiên bản với yêu cầu và test giúp nhóm đánh giá tác động thay đổi có hệ thống, đồng thời giữ cho kết quả kiểm thử có thể giải thích và tái hiện.

## 9. Danh sách rà soát trước khi dùng mô hình để kiểm thử

- [ ] Đã xác định đối tượng và phạm vi của máy trạng thái.
- [ ] Trạng thái bắt đầu, trạng thái kết thúc và ý nghĩa từng trạng thái đã rõ.
- [ ] Sự kiện có tên, nguồn phát và payload cần thiết.
- [ ] Mỗi chuyển tiếp có trạng thái nguồn, guard, trạng thái đích và hành động.
- [ ] Guard có thể đánh giá bằng dữ liệu xác định và không tạo tác dụng phụ.
- [ ] Đã quy định cách xử lý sự kiện không hợp lệ, trùng, muộn và sai thứ tự.
- [ ] Các hành động có tác động phụ quan trọng đều có điểm quan sát.
- [ ] Tiêu chí bao phủ trạng thái, chuyển tiếp, cặp chuyển tiếp và guard phù hợp với rủi ro.
- [ ] Test case có trạng thái ban đầu, sự kiện, payload, kết quả kỳ vọng và bằng chứng.
- [ ] Các quy tắc còn mơ hồ đã được đưa ra xác nhận trước khi chốt expected result.

## 10. Bài tập áp dụng

Một hệ thống xử lý yêu cầu hỗ trợ có các quy tắc minh họa:

- Người dùng gửi yêu cầu mới thì yêu cầu ở trạng thái **OPEN**.
- Nhân viên nhận xử lý thì yêu cầu chuyển sang **IN_PROGRESS**.
- Nhân viên có thể đánh dấu **RESOLVED** khi đã cung cấp giải pháp.
- Người dùng xác nhận giải pháp thì yêu cầu chuyển sang **CLOSED**.
- Nếu người dùng phản hồi rằng vấn đề chưa được giải quyết, yêu cầu quay lại **IN_PROGRESS**.

Hãy thực hiện:

1. Vẽ sơ đồ trạng thái với sự kiện kích hoạt từng chuyển tiếp.
2. Xác định guard cần có, ví dụ nhân viên có quyền xử lý yêu cầu và người xác nhận là chủ yêu cầu.
3. Lập bảng chuyển tiếp, bao gồm hành động bị từ chối như đóng yêu cầu khi chưa được giải quyết.
4. Viết test cho mỗi trạng thái và chuyển tiếp hợp lệ.
5. Viết test cho guard đúng, guard sai, sự kiện lặp và phản hồi đến sau khi yêu cầu đã đóng.
6. Chọn tiêu chí bao phủ phù hợp và liên kết từng test với quy tắc nghiệp vụ.

**Tiêu chí tự đánh giá:** Người khác có thể đọc mô hình và xác định được trạng thái hiện tại, sự kiện, điều kiện chuyển tiếp và kết quả dự kiến. Mỗi test có thể tái hiện bằng dữ liệu xác định, kiểm tra cả trạng thái lẫn tác động phụ, và chỉ dựa vào các quy tắc đã được xác nhận.

Mô hình trạng thái giúp nhóm nhìn thấy hành vi như một tập hợp trạng thái và chuyển tiếp có quy tắc. Khi sự kiện, guard, hành động và chính sách xử lý trường hợp bất thường được mô tả rõ, mô hình trở thành cơ sở có thể truy vết để tạo test case, chọn mức bao phủ và phát hiện lỗ hổng trong yêu cầu trước khi chúng xuất hiện trong sản phẩm.
