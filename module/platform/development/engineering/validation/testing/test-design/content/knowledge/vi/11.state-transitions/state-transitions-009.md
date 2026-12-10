# Xử lý trạng thái lỗi, hủy, hết hạn và khôi phục

Trong **VALIDATION_TESTING_TEST_DESIGN**, kiểm thử chuyển trạng thái cần xem xét cả đường đi bình thường lẫn những tình huống quy trình bị gián đoạn. Một đơn hàng có thể không thanh toán được, người dùng có thể yêu cầu hủy, thời hạn có thể kết thúc hoặc một dịch vụ ngoài có thể lỗi giữa chừng. Nếu mô hình chỉ mô tả luồng thành công, nhóm sẽ bỏ qua các hành vi quan trọng như giải phóng tài nguyên, thử lại, hoàn tác một phần và ngăn sự kiện đến muộn làm thay đổi dữ liệu sai.

Trạng thái lỗi, hủy, hết hạn và khôi phục phải được mô tả bằng quy tắc rõ ràng: sự kiện nào kích hoạt, điều kiện nào cho phép chuyển tiếp, trạng thái nào được ghi nhận, tác động phụ nào xảy ra và hệ thống có thể tiếp tục từ đâu. Bài học này dùng vòng đời đơn hàng làm ví dụ để xây dựng mô hình và thiết kế test cho các đường đi bất thường.

## 1. Phân biệt lỗi, hủy, hết hạn và khôi phục

Các khái niệm này thường xuất hiện gần nhau nhưng thể hiện những nguyên nhân và kết quả khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Lỗi (failure) | Một bước không thể hoàn thành theo kết quả được yêu cầu | Cổng thanh toán từ chối giao dịch |
| Hủy (cancellation) | Quy trình được dừng theo một yêu cầu hoặc chính sách cho phép | Khách hàng hủy đơn khi còn chờ thanh toán |
| Hết hạn (expiration) | Quyền hoặc cơ hội thực hiện hành động kết thúc khi đạt mốc thời gian | Đơn chưa thanh toán trước deadline |
| Khôi phục (recovery) | Hệ thống đưa quy trình từ tình trạng gián đoạn về trạng thái hoạt động hoặc kết thúc hợp lệ | Thử lại bước gửi yêu cầu đến dịch vụ ngoài |
| Bù trừ (compensation) | Thực hiện hành động nghiệp vụ ngược hoặc thay thế để xử lý tác động đã xảy ra | Hoàn tiền sau khi hủy đơn đã thanh toán |

Một lỗi kỹ thuật không nhất thiết đồng nghĩa đối tượng phải chuyển sang trạng thái kết thúc. Nếu lỗi có thể thử lại, hệ thống có thể chuyển sang trạng thái chờ thử lại rồi tiếp tục. Nếu lỗi không thể khắc phục, quy trình có thể đi đến trạng thái thất bại cuối. Nếu một tác động nghiệp vụ đã xảy ra, hệ thống có thể cần bù trừ trước khi kết thúc.

Tương tự, hủy và hết hạn có thể dẫn đến cùng trạng thái kết thúc nhưng có nguyên nhân, tác nhân, thời điểm và chính sách khác nhau. Cần giữ thông tin nguyên nhân nếu nó ảnh hưởng đến đối soát, quyền lợi, thông báo hoặc báo cáo.

## 2. Trạng thái lỗi không phải lúc nào cũng là một trạng thái nghiệp vụ

Không phải mọi lỗi đều cần một trạng thái mới. Hãy xác định lỗi đang mô tả:

- Một **kết quả của lần thử**: ví dụ yêu cầu thanh toán bị từ chối.
- Một **sự cố tạm thời**: ví dụ dịch vụ ngoài timeout và có thể thử lại.
- Một **tình trạng kéo dài của quy trình**: ví dụ đang chờ thử lại hoặc đã thất bại cuối.
- Một **tác động chưa được xác định**: ví dụ hệ thống không nhận được phản hồi nên chưa biết giao dịch ngoài đã thành công hay chưa.

Nếu một lần thử thất bại nhưng đối tượng vẫn ở trạng thái chờ thanh toán, có thể chỉ cần lưu kết quả lần thử và cho phép người dùng thử lại theo chính sách. Nếu quy trình cần tạm dừng để chờ retry, một trạng thái trung gian như RETRY_WAIT có thể phù hợp.

Nên tạo trạng thái riêng khi tình trạng đó:

- Làm thay đổi hành động được phép.
- Có quy tắc chuyển tiếp riêng.
- Cần được quan sát bởi người dùng, vận hành hoặc hệ thống khác.
- Có thời hạn, trách nhiệm xử lý hoặc chính sách phục hồi riêng.

Không tạo trạng thái riêng cho từng thông báo lỗi nếu chúng không làm thay đổi vòng đời hoặc cách xử lý. Có thể lưu mã lỗi và chi tiết lần thử như thuộc tính của đối tượng hoặc bản ghi sự kiện.

## 3. Xác định các trạng thái cần thiết

Một mô hình có thể dùng những nhóm trạng thái sau, tùy quy trình:

| Nhóm trạng thái | Mục đích | Ví dụ |
|---|---|---|
| Đang hoạt động | Quy trình còn có thể tiếp tục | PENDING_PAYMENT, PROCESSING |
| Chờ xử lý lại | Đang chờ điều kiện hoặc lần thử tiếp theo | RETRY_WAIT |
| Chờ bù trừ | Cần hoàn tác hoặc xử lý tác động đã xảy ra | COMPENSATION_PENDING |
| Thất bại kết thúc | Không thể tiếp tục theo luồng hiện tại | FAILED_FINAL |
| Đã hủy | Quy trình kết thúc do yêu cầu hủy được chấp nhận | CANCELLED |
| Hết hạn | Cơ hội tiếp tục đã kết thúc theo deadline | EXPIRED |
| Hoàn tất | Quy trình đạt kết quả cuối mong muốn | COMPLETED |

Không nhất thiết mọi hệ thống đều cần tất cả trạng thái này. Chọn trạng thái theo hành vi, chính sách và điểm quan sát của sản phẩm. Ví dụ, một thao tác tìm kiếm không cần vòng đời hủy/hoàn tiền; một quy trình thanh toán nhiều bước có thể cần trạng thái chờ xác minh hoặc chờ bù trừ.

### Trạng thái kết thúc và trạng thái có thể phục hồi

Trạng thái kết thúc (terminal state) là trạng thái mà luồng thông thường không còn chuyển tiếp tiếp tục. CANCELLED, EXPIRED, FAILED_FINAL và COMPLETED thường có thể là trạng thái kết thúc trong một mô hình đơn giản.

Tuy nhiên, trạng thái kết thúc của một quy trình không có nghĩa dữ liệu không thể thay đổi mãi mãi. Một quy trình khiếu nại, hoàn tiền hoặc mở lại có thể là một vòng đời khác liên kết với đối tượng ban đầu. Hãy mô hình hóa quy trình bổ sung đó thay vì ngầm cho phép một trạng thái kết thúc quay lại mọi trạng thái trước đó.

Các trạng thái như RETRY_WAIT hoặc COMPENSATION_PENDING thường là trạng thái trung gian vì còn hành động tiếp theo.

## 4. Mô hình chuyển trạng thái cho đơn hàng

Giả sử yêu cầu minh họa quy định:

- Đơn được tạo ở trạng thái PENDING_PAYMENT.
- Thanh toán hợp lệ đưa đơn sang PAID.
- Khách hàng có thể hủy khi đơn còn chờ thanh toán và chính sách cho phép.
- Nếu hết thời hạn mà chưa thanh toán, đơn chuyển sang EXPIRED.
- Lỗi tạm thời khi gọi dịch vụ thanh toán có thể được thử lại trong giới hạn.
- Khi vượt giới hạn retry hoặc gặp lỗi không thể thử lại, đơn được ghi nhận FAILED_FINAL theo chính sách.
- Nếu hủy một đơn đã thanh toán được cho phép, quy trình cần hoàn tiền và chỉ kết thúc hủy sau khi bù trừ đạt kết quả theo hợp đồng.

Đây là mô hình minh họa. Quyền hủy sau thanh toán, số lần retry, thời hạn, loại lỗi có thể thử lại và cách xử lý giao dịch chưa rõ kết quả phải được xác nhận trong yêu cầu của sản phẩm.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT
    PENDING_PAYMENT --> PAID: paymentConfirmed [valid]
    PENDING_PAYMENT --> CANCELLED: cancelRequested [cancellationAllowed] / releaseReservation
    PENDING_PAYMENT --> EXPIRED: deadlineReached [unpaid] / releaseReservation
    PENDING_PAYMENT --> RETRY_WAIT: transientPaymentError [retryAllowed] / scheduleRetry
    RETRY_WAIT --> PENDING_PAYMENT: retryDue [attemptsRemain]
    RETRY_WAIT --> FAILED_FINAL: retryLimitReached / recordFailure
    PENDING_PAYMENT --> FAILED_FINAL: permanentPaymentError / recordFailure
    PAID --> FULFILLING: startFulfillment
    FULFILLING --> COMPLETED: fulfillmentSucceeded
    PAID --> COMPENSATION_PENDING: cancelRequested [postPaymentCancellationAllowed] / requestRefund
    COMPENSATION_PENDING --> CANCELLED: refundConfirmed / closeCancellation
    COMPENSATION_PENDING --> COMPENSATION_PENDING: refundTemporarilyFailed / scheduleCompensationRetry
    CANCELLED --> [*]
    EXPIRED --> [*]
    FAILED_FINAL --> [*]
    COMPLETED --> [*]
~~~

Sơ đồ thể hiện các đường đi quan trọng:

- Lỗi tạm thời có thể dẫn đến retry.
- Retry thành công có thể quay lại bước chờ thanh toán để tiếp tục xử lý xác nhận.
- Retry hết giới hạn dẫn đến thất bại kết thúc.
- Hủy và hết hạn giải phóng phần giữ hàng nếu đơn chưa thanh toán.
- Hủy sau thanh toán cần quy trình bù trừ; trạng thái hủy chỉ được xác nhận sau khi hoàn tiền được xác nhận theo mô hình ví dụ.

Không dùng sơ đồ như một nguồn tự suy ra chính sách. Mỗi mũi tên phải có yêu cầu hoặc quyết định nghiệp vụ hỗ trợ.

## 5. Thiết kế chuyển tiếp cho lỗi tạm thời và lỗi vĩnh viễn

Điều kiện quan trọng là phân loại lỗi theo khả năng phục hồi. Một lỗi có thể thử lại không có nghĩa là mọi lỗi đều nên retry.

### Lỗi tạm thời (transient)

Ví dụ có thể gồm:

- Dịch vụ phụ thuộc tạm thời không phản hồi.
- Kết nối bị gián đoạn.
- Hàng đợi hoặc thành phần xử lý đang quá tải.
- Lỗi giới hạn tốc độ có hướng dẫn thử lại.

Nếu yêu cầu cho phép, hệ thống có thể:

1. Ghi nhận lần thử thất bại.
2. Chuyển sang trạng thái chờ retry hoặc xếp lịch thử lại.
3. Chờ khoảng thời gian theo chính sách.
4. Gửi lại với cùng định danh nghiệp vụ hoặc idempotency key phù hợp.
5. Ghi nhận kết quả và tiếp tục, hoặc chuyển sang trạng thái thất bại cuối khi hết giới hạn.

### Lỗi vĩnh viễn (permanent)

Ví dụ có thể gồm:

- Dữ liệu không hợp lệ theo quy tắc nghiệp vụ.
- Tài khoản không có quyền thực hiện.
- Giao dịch bị từ chối với lý do không thể thử lại.
- Đối tượng không còn tồn tại hoặc không ở trạng thái cho phép.

Các lỗi này thường không được retry tự động vì gửi lại cùng yêu cầu không làm điều kiện thay đổi. Hệ thống cần trả kết quả hoặc ghi nhận trạng thái phù hợp theo hợp đồng.

### Bảng quyết định retry

| Loại lỗi | Còn lượt thử? | Hành động |
|---|---|---|
| Tạm thời | Có | Lên lịch retry theo chính sách |
| Tạm thời | Không | Chuyển sang FAILED_FINAL hoặc quy trình xử lý thủ công |
| Vĩnh viễn | Có hoặc không | Không retry tự động; ghi nhận lỗi và kết thúc hoặc chờ hành động được phép |
| Chưa rõ kết quả giao dịch | Không áp dụng trực tiếp | Đối soát trạng thái trước khi gửi lại để tránh tác động trùng |

Điểm cuối rất quan trọng: timeout không chứng minh giao dịch đã thất bại. Nếu yêu cầu đã đến nhà cung cấp nhưng phản hồi bị mất, gửi lại có thể tạo giao dịch thứ hai. Hệ thống cần cơ chế tra cứu, idempotency hoặc đối soát theo hợp đồng trước khi retry.

## 6. Xử lý yêu cầu hủy

Hủy là một yêu cầu nghiệp vụ, không chỉ là đổi nhãn trạng thái. Trước khi chấp nhận hủy, hệ thống cần kiểm tra:

- Ai có quyền yêu cầu hủy?
- Đối tượng đang ở trạng thái nào?
- Chính sách cho phép hủy ở giai đoạn này không?
- Có tài nguyên đang giữ hoặc đã sử dụng không?
- Có giao dịch tài chính hoặc tác động ngoài nào cần bù trừ không?
- Hủy có cần chờ một hệ thống khác xác nhận không?

### Hủy trước khi có tác động không thể đảo ngược

Ví dụ đơn chưa thanh toán và hàng đang được giữ. Nếu hủy hợp lệ, hệ thống có thể:

- Chuyển đơn sang CANCELLED.
- Giải phóng lượng hàng giữ.
- Ngăn xác nhận thanh toán muộn làm đơn quay lại PAID theo luồng thông thường.
- Phát sự kiện hủy nếu hợp đồng yêu cầu.

Các tác động cần xảy ra đúng số lần. Nếu yêu cầu hủy được gửi hai lần, hệ thống không được giải phóng hàng hai lần hoặc tạo hai sự kiện nghiệp vụ ngoài chính sách.

### Hủy sau khi đã phát sinh tác động

Nếu đơn đã thanh toán hoặc đã chuyển cho đơn vị vận chuyển, hủy có thể cần:

- Tạo yêu cầu hoàn tiền.
- Hủy hoặc thu hồi vận đơn.
- Giải phóng hàng nếu hàng chưa được xuất.
- Chờ xác nhận từ dịch vụ ngoài.
- Ghi nhận kết quả bù trừ hoặc đưa vào xử lý thủ công.

Trong trường hợp này, trạng thái CANCELLED có thể chỉ được ghi sau khi các điều kiện bù trừ bắt buộc đạt. Nếu hủy không thể hoàn tất ngay, trạng thái trung gian như CANCELLATION_PENDING hoặc COMPENSATION_PENDING giúp phản ánh đúng tình trạng.

Không được tự giả định mọi giao dịch sau thanh toán đều có thể hoàn tiền hoặc mọi vận đơn đều có thể hủy. Các điều kiện đó phụ thuộc chính sách và nhà cung cấp.

## 7. Xử lý hết hạn và sự kiện đến muộn

Hết hạn xảy ra khi một mốc thời gian hoặc thời hạn được quy định đã đạt. Mô hình cần chỉ rõ:

- Mốc bắt đầu tính thời gian.
- Thời hạn và đơn vị.
- Múi giờ hoặc chuẩn thời gian.
- Deadline có bao gồm chính thời điểm biên không.
- Sự kiện nào được xem là đến đúng hạn.
- Tác động khi hết hạn.

Ví dụ, đơn được tạo lúc 10:00 và có thời hạn thanh toán 15 phút. Cần xác định hệ thống coi xác nhận lúc 10:15:00 là đúng hạn hay đã hết hạn, cũng như thời điểm nào được dùng để so sánh: thời gian giao dịch tại nhà cung cấp, thời gian hệ thống nhận sự kiện hay thời gian xử lý sự kiện.

### Sự kiện đến sau deadline

Một webhook thanh toán có thể đến sau khi đơn đã hết hạn. Có thể tồn tại các chính sách như:

- Từ chối thanh toán muộn và yêu cầu hoàn tiền.
- Đối soát giao dịch rồi khôi phục đơn nếu còn đủ điều kiện.
- Giữ đơn ở trạng thái chờ xử lý thủ công.
- Ghi nhận thanh toán nhưng không tiếp tục thực hiện đơn.

Đây là các lựa chọn nghiệp vụ khác nhau. Test expected result chỉ được chốt sau khi chính sách được xác nhận.

### Kiểm thử quanh deadline

Với thời hạn T, có thể chọn các thời điểm:

- Ngay trước T.
- Chính tại T.
- Ngay sau T.

Giá trị thời gian cụ thể cần tính theo độ chính xác được hệ thống hỗ trợ. Dùng đồng hồ được kiểm soát hoặc cơ chế tiêm thời gian nếu có, tránh phụ thuộc vào chờ thời gian thực khiến test không ổn định.

## 8. Khôi phục sau lỗi và thử lại an toàn

Khôi phục phải giữ được tính nhất quán của đối tượng và các tác động phụ. Một quy trình retry cần xác định:

- Loại lỗi nào được thử lại.
- Số lần thử tối đa.
- Khoảng cách giữa các lần thử và cách tăng thời gian chờ.
- Thời điểm dừng retry.
- Cách nhận biết yêu cầu đã được xử lý trước đó.
- Hành động khi hết lượt thử.
- Cách người vận hành tiếp tục xử lý nếu tự động phục hồi thất bại.

### Backoff và giới hạn retry

Nếu nhiều yêu cầu cùng retry ngay lập tức, hệ thống ngoài có thể tiếp tục quá tải. Chính sách có thể dùng khoảng chờ tăng dần (backoff) và giới hạn số lần thử. Test cần kiểm tra quy tắc thời gian theo cấu hình, nhưng không nên phụ thuộc vào thời gian ngẫu nhiên thực tế nếu hệ thống có jitter. Có thể kiểm tra khoảng giá trị hoặc dùng đồng hồ/nguồn ngẫu nhiên được kiểm soát.

### Idempotency

Một hành động retry cần tránh tạo tác động nghiệp vụ trùng. Nếu hợp đồng hỗ trợ idempotency key:

- Cùng key và cùng yêu cầu phải được xử lý theo chính sách trả kết quả lặp.
- Cùng key nhưng payload khác cần có hành vi được quy định.
- Yêu cầu mới với key mới phải được phân biệt với yêu cầu retry cũ.
- Tác động như trừ tiền, giữ hàng, tạo đơn hoặc gửi thông báo phải đúng số lần.

Test cần gửi lặp cùng yêu cầu, gửi đồng thời và mô phỏng timeout sau khi bên nhận đã xử lý nhưng trước khi bên gửi nhận phản hồi.

### Đối soát khi kết quả chưa rõ

Nếu không biết dịch vụ ngoài đã hoàn thành giao dịch hay chưa, không được coi timeout là bằng chứng thất bại. Quy trình khôi phục nên tra cứu bằng mã tham chiếu, idempotency key hoặc cơ chế đối soát được công bố. Test phải kiểm tra hệ thống không tạo tác động thứ hai trong khi trạng thái giao dịch cũ chưa được xác định.

## 9. Bù trừ khi quy trình đã thực hiện một phần

Trong quy trình nhiều bước, một số tác động có thể đã xảy ra trước khi bước sau thất bại. Rollback kỹ thuật không phải lúc nào cũng khả thi, đặc biệt khi tác động đã gửi đến hệ thống ngoài.

**Bù trừ (compensation)** là một hành động nghiệp vụ nhằm đảo ngược hoặc giảm tác động của bước đã hoàn tất. Ví dụ:

| Tác động đã xảy ra | Hành động bù trừ có thể có |
|---|---|
| Hàng đã được giữ | Giải phóng hàng |
| Thanh toán đã được thu | Tạo yêu cầu hoàn tiền |
| Vận đơn đã được tạo | Yêu cầu hủy/thu hồi vận đơn |
| Quyền truy cập tạm thời đã cấp | Thu hồi quyền |
| Tác vụ đã gửi sang hệ thống ngoài | Gửi yêu cầu hủy hoặc điều chỉnh theo hợp đồng |

Bù trừ không nhất thiết xóa lịch sử cũ. Thường cần giữ lại giao dịch gốc và ghi nhận giao dịch bù trừ để kiểm toán, đối soát và truy vết.

### Kiểm thử bù trừ

Test cần xác minh:

- Bù trừ chỉ được kích hoạt khi điều kiện yêu cầu.
- Bù trừ tham chiếu đúng tác động gốc.
- Không bù trừ hai lần khi sự kiện bị gửi lặp.
- Nếu bù trừ tạm thời thất bại, quy trình giữ trạng thái chờ xử lý phù hợp.
- Khi bù trừ hoàn tất, trạng thái cuối và số dư/tài nguyên phản ánh đúng kết quả.
- Nếu bù trừ không thể hoàn tất tự động, hệ thống ghi nhận để xử lý thủ công và không báo thành công giả.

## 10. Xử lý sự kiện trùng, sai thứ tự và cạnh tranh

Các sự kiện có thể đến lặp hoặc không theo thứ tự phát sinh. Mô hình và test cần xem xét:

- **Sự kiện trùng:** cancelRequested hoặc paymentConfirmed được gửi nhiều lần.
- **Sự kiện sai thứ tự:** paymentConfirmed đến sau EXPIRED, hoặc xác nhận giao hàng đến trước khi ghi nhận gửi hàng.
- **Sự kiện cạnh tranh:** hủy và thanh toán xảy ra gần như đồng thời.
- **Sự kiện đến muộn:** phản hồi của lần thử cũ đến sau khi lần thử mới đã thành công.

Với mỗi trường hợp, hãy xác định quy tắc phân xử. Ví dụ, khi hủy và thanh toán cạnh tranh, kết quả hợp lệ có thể phụ thuộc vào thứ tự commit hoặc mốc xác nhận do hệ thống có thẩm quyền quy định. Không tự chọn “sự kiện đến trước thắng” nếu kiến trúc hoặc nghiệp vụ không quy định như vậy.

Test đồng thời cần kiểm tra:

- Chỉ một kết quả hợp lệ được ghi nhận.
- Không tạo tác động phụ mâu thuẫn, ví dụ vừa hoàn tiền vừa tiếp tục giao hàng.
- Trạng thái cuối nhất quán với giao dịch và tài nguyên liên quan.
- Sự kiện cũ không ghi đè kết quả mới.
- Bằng chứng có correlation ID hoặc mã giao dịch để đối chiếu.

## 11. Thiết kế test case cho các đường đi bất thường

Mỗi test cần xác định trạng thái ban đầu, sự kiện, guard, trạng thái đích, tác động phụ và bằng chứng.

### Ví dụ: lỗi tạm thời rồi retry thành công

~~~text
ID: TC-REC-001
Mục tiêu: Đơn có thể tiếp tục sau lỗi thanh toán tạm thời
Trạng thái ban đầu:
  - Đơn ORD-REC-001 ở PENDING_PAYMENT.
  - Còn lượt retry theo chính sách.
Sự kiện:
  - paymentServiceTimeout.
  - Sau đó retryDue và paymentConfirmed.
Kết quả mong đợi:
  - Lỗi đầu tiên được ghi nhận.
  - Đơn vào RETRY_WAIT hoặc trạng thái tương đương theo mô hình.
  - Retry được thực hiện theo chính sách.
  - Khi xác nhận hợp lệ, đơn chuyển sang PAID.
  - Chỉ có một giao dịch thanh toán được ghi nhận.
Bằng chứng:
  - Trạng thái đơn và lịch sử lần thử.
  - Mã giao dịch qua kênh nghiệp vụ.
  - Sự kiện phát sinh theo hợp đồng.
~~~

### Ví dụ: hết hạn và giải phóng hàng

~~~text
ID: TC-REC-002
Mục tiêu: Đơn chưa thanh toán được hết hạn đúng deadline
Trạng thái ban đầu:
  - Đơn ORD-REC-002 ở PENDING_PAYMENT.
  - Có 2 đơn vị SKU-A đang được giữ cho đơn.
  - Thời gian kiểm thử được kiểm soát tại deadline.
Sự kiện:
  - deadlineReached.
Kết quả mong đợi:
  - Đơn chuyển sang EXPIRED.
  - Hai đơn vị SKU-A được giải phóng đúng một lần.
  - Không tạo giao dịch thanh toán.
  - Xác nhận thanh toán muộn được xử lý theo chính sách sự kiện đến muộn.
Bằng chứng:
  - Trạng thái đơn.
  - Số lượng hàng khả dụng.
  - Lịch sử giao dịch và sự kiện.
~~~

### Ví dụ: hủy sau thanh toán cần bù trừ

~~~text
ID: TC-REC-003
Mục tiêu: Không xác nhận hủy trước khi hoàn tiền đạt điều kiện
Trạng thái ban đầu:
  - Đơn ORD-REC-003 ở PAID.
  - Giao dịch thanh toán PAY-REC-003 đã được ghi nhận.
  - Chính sách cho phép yêu cầu hủy sau thanh toán.
Sự kiện:
  - cancelRequested.
  - refundConfirmed từ dịch vụ thanh toán.
Kết quả mong đợi:
  - Yêu cầu hủy tạo quy trình bù trừ.
  - Trước khi hoàn tiền xác nhận, đơn ở trạng thái chờ bù trừ.
  - Sau khi hoàn tiền xác nhận, đơn chuyển sang CANCELLED.
  - Khoản hoàn tiền tham chiếu đúng giao dịch gốc và chỉ được ghi nhận một lần.
Bằng chứng:
  - Trạng thái đơn và yêu cầu hủy.
  - Giao dịch hoàn tiền.
  - Mã tham chiếu giao dịch gốc và sự kiện xác nhận.
~~~

Các trạng thái và chính sách trong ví dụ là giả định minh họa. Test thực tế cần dùng trạng thái, tên sự kiện, deadline và quy tắc retry đã được phê duyệt.

## 12. Tiêu chí bao phủ cho trạng thái lỗi và khôi phục

Không chỉ đo số trạng thái đã đi qua. Với đường đi bất thường, cần xem nhiều lớp bao phủ:

| Tiêu chí | Điều cần kiểm tra |
|---|---|
| State coverage | Mọi trạng thái lỗi, chờ, hủy, hết hạn và kết thúc quan trọng đã được đạt tới |
| Transition coverage | Mọi chuyển tiếp hợp lệ quan trọng đã được thực hiện |
| Invalid transition coverage | Sự kiện không hợp lệ ở trạng thái hiện tại bị xử lý đúng |
| Guard coverage | Guard đúng và sai đều được kiểm tra |
| Transition-pair coverage | Các cặp chuyển tiếp liên tiếp, nhất là lỗi → retry → thành công/thất bại |
| Recovery path coverage | Có test cho khôi phục thành công, hết retry và bù trừ |
| Side-effect coverage | Tài nguyên, giao dịch và thông báo được tạo, giải phóng hoặc bù trừ đúng số lần |
| Race-condition coverage | Các sự kiện cạnh tranh quan trọng có kết quả nhất quán |

Với mô hình có vòng lặp retry, path coverage toàn phần thường không khả thi vì số đường đi có thể tăng vô hạn. Có thể giới hạn số lần retry, kiểm tra đường đi đại diện, đường đi đạt giới hạn và các chuyển tiếp có rủi ro cao.

## 13. Bằng chứng và khả năng truy vết

Đối với mỗi test, lưu:

- Mã yêu cầu và mã chuyển tiếp liên quan.
- Trạng thái ban đầu và dữ liệu thiết lập.
- Sự kiện cùng payload đã gửi.
- Thời điểm phát sinh, thời điểm nhận và thời điểm xử lý.
- Số lần thử và kết quả từng lần.
- Trạng thái trung gian và trạng thái cuối.
- Tác động phụ, giao dịch gốc và giao dịch bù trừ.
- Correlation ID, mã đơn và mã giao dịch để đối chiếu.

Một test có thể PASS ở trạng thái cuối nhưng vẫn che giấu việc retry quá nhiều hoặc gửi thông báo trùng. Vì vậy, với rủi ro cao, cần quan sát lịch sử sự kiện và tác động phụ chứ không chỉ đọc trạng thái hiện tại.

Khi quy tắc thay đổi, truy vết từ yêu cầu đến chuyển tiếp, test case và bằng chứng để xác định test nào cần cập nhật. Ghi rõ phiên bản chính sách hủy, thời hạn, số lần retry và quy tắc bù trừ đang áp dụng.

## 14. Những lỗi thường gặp khi mô hình hóa và kiểm thử

1. **Coi mọi lỗi là trạng thái kết thúc.** Lỗi tạm thời có thể cần retry hoặc khôi phục.
2. **Coi timeout là thất bại chắc chắn.** Giao dịch ngoài có thể đã hoàn tất nhưng phản hồi bị mất.
3. **Cho retry mọi loại lỗi.** Lỗi nghiệp vụ vĩnh viễn thường không thể khắc phục bằng gửi lại cùng yêu cầu.
4. **Không giới hạn retry.** Quy trình có thể lặp vô hạn hoặc gây tải tăng thêm.
5. **Không kiểm tra idempotency.** Gửi lặp có thể tạo giao dịch, đơn hoặc tác động phụ trùng.
6. **Đánh dấu hủy trước khi bù trừ hoàn tất.** Trạng thái có thể báo kết thúc trong khi tiền hoặc tài nguyên chưa được xử lý.
7. **Bỏ qua sự kiện đến muộn.** Sự kiện cũ có thể ghi đè trạng thái mới hoặc khởi động lại quy trình đã kết thúc.
8. **Không kiểm tra race condition.** Hủy và thanh toán có thể tạo kết quả mâu thuẫn khi chạy đồng thời.
9. **Chỉ kiểm tra trạng thái cuối.** Lịch sử retry, giải phóng tài nguyên và giao dịch bù trừ có thể sai dù trạng thái cuối đúng.
10. **Tự giả định chính sách chưa được đặc tả.** Deadline, quyền hủy và cách xử lý thanh toán muộn cần có nguồn xác nhận.

## 15. Checklist trước khi chốt mô hình và test

- [ ] Đã phân biệt lỗi tạm thời, lỗi vĩnh viễn, hủy và hết hạn.
- [ ] Trạng thái được tạo ra vì có khác biệt về hành vi hoặc trách nhiệm xử lý.
- [ ] Mỗi chuyển tiếp có trạng thái nguồn, sự kiện, guard và trạng thái đích.
- [ ] Đã xác định trạng thái kết thúc và các đường phục hồi.
- [ ] Retry có loại lỗi, giới hạn và lịch thử lại rõ.
- [ ] Timeout và kết quả chưa rõ được đối soát trước khi gửi lại.
- [ ] Hủy xác định quyền, thời điểm và tác động phụ cần xử lý.
- [ ] Bù trừ tham chiếu đúng tác động gốc và có thể retry an toàn.
- [ ] Deadline có mốc bắt đầu, múi giờ, độ chính xác và quy tắc biên.
- [ ] Sự kiện trùng, sai thứ tự, đến muộn và cạnh tranh đã được xem xét.
- [ ] Test kiểm tra trạng thái, dữ liệu, tác dụng phụ và lịch sử sự kiện.
- [ ] Mọi chính sách chưa rõ đã được ghi thành câu hỏi cần xác nhận.

## 16. Bài tập áp dụng

Một quy trình đặt lịch có các quy tắc minh họa:

- Lịch mới ở trạng thái PENDING_CONFIRMATION.
- Người dùng có thể hủy trước khi lịch được xác nhận.
- Nếu không xác nhận trước thời hạn, lịch chuyển sang EXPIRED và khung giờ được giải phóng.
- Dịch vụ gửi xác nhận có thể lỗi tạm thời và được thử lại tối đa theo chính sách.
- Nếu đã xác nhận nhưng người dùng hủy, hệ thống cần kiểm tra chính sách hủy và có thể phải hoàn lại khoản đặt cọc.

Hãy thực hiện:

1. Xác định trạng thái hoạt động, trạng thái chờ, trạng thái kết thúc và trạng thái bù trừ cần thiết.
2. Vẽ state diagram cho luồng thành công, hủy, hết hạn, lỗi gửi xác nhận và retry.
3. Viết guard cho hủy trước xác nhận và hủy sau xác nhận.
4. Xác định cách xử lý khi sự kiện xác nhận đến sau deadline.
5. Viết test cho retry thành công, hết retry, sự kiện trùng, hủy lặp và hủy khi đang chờ hoàn tiền.
6. Chọn bằng chứng để kiểm tra khung giờ được giải phóng và khoản đặt cọc được xử lý đúng một lần.
7. Đánh dấu các quy tắc chưa rõ cần chủ sở hữu nghiệp vụ xác nhận.

**Tiêu chí tự đánh giá:** Mỗi đường đi có trạng thái nguồn, sự kiện, guard và kết quả rõ; retry không tạo tác động trùng; hủy và hết hạn giải phóng tài nguyên theo chính sách; bù trừ được xác minh; sự kiện đến muộn không làm trạng thái mâu thuẫn; test có thể truy vết đến yêu cầu.

Mô hình hóa lỗi, hủy, hết hạn và khôi phục giúp kiểm thử được hành vi của hệ thống khi quy trình không diễn ra theo đường thành công. Khi trạng thái, sự kiện, guard, retry, deadline và bù trừ được quy định rõ, nhóm có thể tạo test cho các đường đi bất thường, xác minh tác động phụ và phát hiện lỗi nhất quán trước khi chúng ảnh hưởng đến người dùng.
