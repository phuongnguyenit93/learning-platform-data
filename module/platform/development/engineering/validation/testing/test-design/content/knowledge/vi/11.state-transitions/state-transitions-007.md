# Kiểm tra chuỗi chuyển tiếp và ảnh hưởng của lịch sử

Một đối tượng có thể đang ở cùng một trạng thái hiện tại nhưng cần được xử lý khác nhau tùy những gì đã xảy ra trước đó. Đơn hàng ở trạng thái `Thanh toán thất bại` sau lần thử đầu tiên có thể được phép thử lại; một đơn hàng cũng ở trạng thái đó nhưng đã dùng hết số lần thử thì phải bị từ chối. Nếu chỉ kiểm tra trạng thái hiện tại, người kiểm thử sẽ không phát hiện được sự khác biệt do lịch sử tạo ra.

Kiểm thử chuyển trạng thái vì vậy cần xem xét cả chuỗi sự kiện và lịch sử của đối tượng. Chuỗi cho biết đối tượng đã đi qua những bước nào, theo thứ tự nào; lịch sử có thể chứa số lần thử, thời điểm, người thực hiện, kết quả trước đó hoặc các sự kiện đã được xử lý. Những thông tin này có thể ảnh hưởng đến quyền thực hiện hành động tiếp theo, điều kiện chuyển đổi và kết quả nghiệp vụ.

Trong **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là chuyển quy tắc nghiệp vụ thành test case có tiền điều kiện, chuỗi sự kiện, kết quả kỳ vọng và khả năng truy vết. Bài viết này tập trung vào cách mô hình hóa lịch sử, chọn chuỗi chuyển tiếp đại diện và kiểm tra các lỗi chỉ xuất hiện sau nhiều bước.

## 1. Vì sao phải kiểm tra chuỗi chuyển tiếp?

Một test đơn lẻ thường xác nhận một chuyển đổi từ trạng thái nguồn sang trạng thái đích. Nhưng nhiều quy tắc chỉ có thể được xác minh khi thực hiện nhiều chuyển đổi liên tiếp. Ví dụ:

- Một hồ sơ bị từ chối có thể được gửi lại sau khi bổ sung thông tin, nhưng số lần gửi lại bị giới hạn.
- Một tài khoản vừa đổi mật khẩu có thể phải chờ một khoảng thời gian trước khi được đổi lại.
- Một yêu cầu đã được duyệt rồi thu hồi có thể cần người có thẩm quyền cao hơn nếu được gửi lại.
- Một đơn hàng đã thanh toán không được ghi nhận thanh toán lần thứ hai dù callback đến lặp.
- Một phiếu hỗ trợ được mở lại nhiều lần có thể cần chuyển sang quy trình xử lý khác.

Trong các trường hợp này, trạng thái hiện tại chưa đủ để quyết định hành vi. Hệ thống còn cần biết một hoặc nhiều sự kiện trước đó, số lần thao tác, khoảng thời gian đã trôi qua hoặc quan hệ giữa các sự kiện.

### 1.1. Trạng thái hiện tại và lịch sử là hai nguồn thông tin khác nhau

Trạng thái hiện tại mô tả đối tượng đang ở đâu trong vòng đời. Lịch sử mô tả đối tượng đã đến đó bằng cách nào và những sự kiện nào đã xảy ra. Hai đối tượng có cùng trạng thái hiện tại nhưng lịch sử khác nhau có thể có quyền hoặc kết quả xử lý khác nhau.

| Đơn hàng | Trạng thái hiện tại | Lịch sử | Hành động tiếp theo |
|---|---|---|---|
| ORD-A | Thanh toán thất bại | Mới thất bại lần đầu, chưa thử lại | Có thể thử lại |
| ORD-B | Thanh toán thất bại | Đã thử lại đủ số lần cho phép | Không được thử lại |
| ORD-C | Thanh toán thất bại | Lần thử gần nhất đã quá thời hạn cho phép | Không được thử lại |

Nếu chỉ lưu và kiểm tra `status = PAYMENT_FAILED`, hệ thống không thể phân biệt ba trường hợp trên. Quy tắc nghiệp vụ cần thêm dữ liệu lịch sử như `retryCount`, `lastAttemptAt` hoặc các sự kiện thanh toán đã ghi nhận.

### 1.2. Một chuỗi sự kiện không phải là danh sách trạng thái tùy ý

Chuỗi chuyển tiếp là một dãy sự kiện được xử lý theo thứ tự trên một đối tượng. Mỗi sự kiện được đánh giá trong ngữ cảnh trạng thái và lịch sử tại thời điểm đó. Ví dụ, `Submit → PaymentFailed → Retry → PaymentSucceeded` mô tả một đường đi có ý nghĩa. Đảo thứ tự thành `PaymentSucceeded → Submit` có thể là chuỗi không hợp lệ.

Khi viết test, hãy ghi cả trạng thái đầu, các sự kiện theo thứ tự, điều kiện của từng bước và trạng thái/kết quả sau từng bước. Chỉ ghi trạng thái đầu và trạng thái cuối có thể che khuất lỗi xảy ra ở giữa chuỗi.

## 2. Mô hình hóa lịch sử ảnh hưởng đến quy tắc

Lịch sử chỉ cần được mô hình hóa ở mức đủ để diễn đạt quy tắc nghiệp vụ. Có hệ thống lưu toàn bộ sự kiện; có hệ thống lưu trạng thái hiện tại cùng một số bộ đếm hoặc mốc thời gian; có hệ thống kết hợp cả hai.

### 2.1. Những loại thông tin lịch sử thường gặp

| Thông tin | Ví dụ | Quy tắc có thể phụ thuộc |
|---|---|---|
| Số lần thực hiện | `retryCount = 2` | Giới hạn số lần thử lại hoặc gửi lại |
| Thời điểm sự kiện | `lastAttemptAt` | Khoảng chờ, thời hạn, thời gian khóa |
| Trạng thái trước đó | `previousStatus = REJECTED` | Quy trình khôi phục hoặc yêu cầu phê duyệt bổ sung |
| Actor đã thực hiện | Người tạo, người duyệt, người thu hồi | Tách biệt nhiệm vụ, không tự phê duyệt |
| Kết quả trước đó | Thành công, thất bại, bị từ chối | Chọn bước tiếp theo hoặc nhánh xử lý |
| Sự kiện đã xử lý | Mã callback hoặc idempotency key | Ngăn xử lý lặp và tác động hai lần |
| Phiên bản đối tượng | `version = 7` | Phát hiện cập nhật cũ hoặc xung đột đồng thời |
| Lý do và bằng chứng | Mã lý do từ chối, tài liệu bổ sung | Quy định điều kiện gửi lại hoặc kiểm tra tuân thủ |

Không phải mọi trường lịch sử đều cần lưu trên đối tượng. Có thể lưu sự kiện trong bảng riêng, nhật ký miền nghiệp vụ hoặc hệ thống audit. Điều quan trọng là dữ liệu dùng để quyết định transition phải có nguồn đáng tin cậy, được cập nhật nhất quán và có thể truy xuất khi kiểm thử.

### 2.2. Lịch sử có thể được biểu diễn bằng bộ đếm hoặc sự kiện

Với quy tắc “được thử lại tối đa hai lần”, hệ thống có thể lưu `retryCount`. Cách này đơn giản và hiệu quả cho việc kiểm tra điều kiện. Tuy nhiên, bộ đếm không cho biết cụ thể mỗi lần thử xảy ra lúc nào, ai yêu cầu hoặc kết quả nào được nhận. Nếu quy tắc yêu cầu giới hạn theo khoảng thời gian, điều tra giao dịch hoặc báo cáo kiểm toán, cần lưu thêm lịch sử sự kiện.

Một bản ghi sự kiện thường có các trường như:

- Định danh đối tượng và định danh sự kiện.
- Loại sự kiện và phiên bản schema.
- Thời điểm nghiệp vụ xảy ra và thời điểm hệ thống tiếp nhận.
- Actor hoặc hệ thống phát sinh sự kiện.
- Dữ liệu cần thiết để diễn giải kết quả, như mã giao dịch và kết quả xác thực.
- Mã tương quan (correlation ID), mã yêu cầu hoặc khóa chống lặp.

Một số kiến trúc dùng event sourcing: trạng thái hiện tại được tái dựng bằng cách áp dụng lần lượt các sự kiện đã lưu. Các hệ thống khác dùng mô hình trạng thái hiện tại làm nguồn chính và lưu audit log để ghi dấu vết. Khi thiết kế test, cần hiểu kiến trúc thực tế để biết nguồn nào quyết định trạng thái và nguồn nào chỉ phục vụ điều tra.

### 2.3. Phân biệt lịch sử nghiệp vụ với audit log

Lịch sử nghiệp vụ chứa dữ liệu mà quy tắc xử lý có thể cần dùng, ví dụ số lần thử thanh toán hoặc thời điểm lần gửi gần nhất. Audit log ghi lại ai đã làm gì, khi nào, trên đối tượng nào và kết quả ra sao để phục vụ truy vết. Hai loại dữ liệu có thể dùng chung hạ tầng nhưng mục đích khác nhau.

Không nên giả định rằng một dòng log hiển thị trên giao diện đã đủ để làm căn cứ cho quyết định nghiệp vụ. Audit log có thể bị trì hoãn, lưu trữ ở hệ thống khác hoặc có chính sách lưu giữ riêng. Nếu transition phụ thuộc lịch sử, hãy xác định nguồn dữ liệu chính thức, tính nhất quán, thời điểm cập nhật và cách xử lý khi dữ liệu lịch sử bị thiếu.

## 3. Mô hình chuyển tiếp có xét lịch sử

Máy trạng thái đơn giản xác định transition dựa trên trạng thái hiện tại và sự kiện. Khi lịch sử ảnh hưởng đến quyết định, có thể mở rộng mô hình bằng các biến ngữ cảnh như bộ đếm, mốc thời gian hoặc cờ đã xử lý. Đây thường được gọi là máy trạng thái mở rộng (extended state machine).

Ví dụ quy tắc thanh toán minh họa:

- Đơn bắt đầu ở `Nháp` với `retryCount = 0`.
- Khi gửi đơn hợp lệ, chuyển sang `Chờ thanh toán`.
- Khi thanh toán thất bại, chuyển sang `Thanh toán thất bại`.
- Từ `Thanh toán thất bại`, người dùng được thử lại tối đa hai lần trong vòng 30 phút kể từ lần thất bại gần nhất.
- Mỗi lần thử lại được chấp nhận làm tăng `retryCount` một đơn vị và tạo yêu cầu thanh toán mới.
- Khi `retryCount = 2`, yêu cầu thử lại tiếp theo bị từ chối.
- Callback thành công hợp lệ chỉ được ghi nhận một lần cho một giao dịch.

Mô hình có thể biểu diễn khái quát như sau:

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PendingPayment: Submit [valid]
    PendingPayment --> PaymentFailed: PaymentFailed
    PaymentFailed --> PendingPayment: Retry [retryCount < 2 and within 30m]
    PaymentFailed --> PaymentFailed: Retry [retryCount >= 2 or expired] / reject
    PendingPayment --> Paid: PaymentSucceeded [verified and not processed]
    Paid --> Paid: DuplicatePaymentSucceeded / no-op
```

Ở đây, cùng trạng thái `PaymentFailed` có thể cho phép hoặc từ chối `Retry` tùy `retryCount` và thời gian. Vì vậy, chỉ kiểm tra transition `PaymentFailed → PendingPayment` một lần chưa đủ; cần kiểm tra các giá trị lịch sử ở hai phía của điều kiện guard.

### 3.1. Đặc tả guard phụ thuộc lịch sử

Một guard nên được viết thành điều kiện có thể xác minh. Ví dụ:

`retryAllowed = (retryCount < 2) AND (currentTime <= lastFailureAt + 30 minutes)`

Khi điều kiện đúng, transition được phép và hệ thống cập nhật bộ đếm cùng lịch sử. Khi điều kiện sai, trạng thái và số lần thử không được thay đổi, đồng thời không được tạo yêu cầu thanh toán mới.

Hãy làm rõ các chi tiết có thể gây hiểu nhầm:

- `retryCount` đếm số lần thử lại hay tổng số lần thanh toán, tính từ thời điểm nào?
- Thời hạn 30 phút tính từ lần thất bại gần nhất, lần đầu thất bại hay lúc đơn được tạo?
- Tại đúng thời điểm hết hạn, yêu cầu còn được chấp nhận không?
- Bộ đếm tăng khi người dùng nhấn nút, khi hệ thống chấp nhận yêu cầu hay khi cổng thanh toán thực sự nhận giao dịch?
- Nếu yêu cầu timeout nhưng cổng thanh toán đã nhận, lần thử tiếp theo được xử lý thế nào?

Những câu hỏi này cần được trả lời trong yêu cầu trước khi cố định expected result. Nếu không, test có thể chạy đúng nhưng kiểm tra một cách diễn giải sai.

## 4. Các mức bao phủ chuỗi chuyển tiếp

Không gian chuỗi có thể rất lớn, đặc biệt khi quy trình có vòng lặp như thử lại, mở lại hoặc bổ sung hồ sơ. Không phải lúc nào cũng có thể kiểm tra mọi chuỗi. Hãy chọn tiêu chí bao phủ phù hợp và giới hạn độ dài đường đi dựa trên rủi ro.

| Tiêu chí | Ý nghĩa | Ví dụ |
|---|---|---|
| State coverage | Mỗi trạng thái được đi tới ít nhất một lần | Tạo được `Nháp`, `Chờ thanh toán`, `Thanh toán thất bại`, `Đã thanh toán` |
| Transition coverage | Mỗi transition được phép được thực hiện ít nhất một lần | Kiểm tra cả gửi đơn, thất bại, thử lại và thanh toán thành công |
| Transition-pair coverage | Mỗi cặp transition liên tiếp được kiểm tra | Thất bại → thử lại; thử lại → thất bại; thử lại → thành công |
| Bounded path coverage | Các đường đi quan trọng có độ dài giới hạn được kiểm tra | Chuỗi tối đa 3 lần thử hoặc 4 bước phê duyệt |
| Loop coverage | Vòng lặp được kiểm tra ở số lần lặp đại diện | 0 lần, 1 lần, số lần tối đa và vượt tối đa |
| History/guard coverage | Các lớp điều kiện lịch sử đúng và sai được kiểm tra | `retryCount` dưới giới hạn, bằng giới hạn; trước và sau timeout |
| Event-order coverage | Các thứ tự sự kiện có rủi ro được kiểm tra | Callback thành công đến trước hoặc sau callback thất bại |

State coverage không bảo đảm transition coverage. Transition coverage cũng không bảo đảm mọi cặp transition hoặc chuỗi dài hơn. Khi có vòng lặp, path coverage đầy đủ có thể không hữu hạn; do đó cần dùng bounded path, loop boundary và các chuỗi đại diện.

### 4.1. Chọn độ dài chuỗi theo rủi ro

Một cách thực tế là kiểm tra:

- Chuỗi ngắn nhất để đi tới từng trạng thái.
- Mỗi transition quan trọng và các transition liên tiếp có thể gây lỗi.
- Vòng lặp ở mức không lặp, lặp một lần, đạt giới hạn và vượt giới hạn.
- Chuỗi có nhánh phục hồi, hủy, gửi lại hoặc hoàn tác.
- Chuỗi mà một sự kiện đến muộn có thể làm thay đổi trạng thái đã tiến triển.

Ví dụ, nếu chính sách cho phép hai lần thử lại, cần kiểm tra trạng thái sau lần thử lại thứ nhất, sau lần thứ hai và khi gửi yêu cầu thứ ba. Chỉ kiểm tra một lần thử lại sẽ không phát hiện lỗi điều kiện `retryCount < 2` bị viết nhầm thành `retryCount <= 2`.

## 5. Kiểm tra ảnh hưởng của lịch sử

Để xác minh một quy tắc thực sự phụ thuộc lịch sử, hãy giữ trạng thái hiện tại giống nhau nhưng chuẩn bị hai lịch sử khác nhau. Sau đó gửi cùng một sự kiện và so sánh kết quả. Đây là cách hiệu quả để phát hiện việc hệ thống chỉ nhìn vào trạng thái hiện tại.

Ví dụ:

| Test | Trạng thái hiện tại | Lịch sử đã chuẩn bị | Sự kiện | Kết quả kỳ vọng |
|---|---|---|---|---|
| HIST-01 | Thanh toán thất bại | `retryCount = 0`, còn thời hạn | Retry | Chấp nhận, tăng bộ đếm và tạo yêu cầu mới |
| HIST-02 | Thanh toán thất bại | `retryCount = 2`, còn thời hạn | Retry | Từ chối, giữ nguyên trạng thái và bộ đếm |
| HIST-03 | Thanh toán thất bại | `retryCount = 0`, đã quá 30 phút | Retry | Từ chối theo giới hạn thời gian |

Ba test này có cùng trạng thái hiện tại nhưng kết quả khác nhau do lịch sử. Chúng kiểm tra trực tiếp rằng guard sử dụng đúng dữ liệu lịch sử.

### 5.1. Kiểm tra ranh giới của bộ đếm và thời gian

Nếu quy tắc có giới hạn `maxRetries = 2`, hãy kiểm tra các giá trị `0`, `1`, `2` và `3` trong những điều kiện có thể đạt được. Nếu thời hạn là 30 phút, kiểm tra ngay trước thời hạn, đúng thời điểm và ngay sau thời hạn. Cần cố định múi giờ và nguồn đồng hồ trong môi trường test để kết quả có thể tái lập.

Không nên chỉ thay trực tiếp bộ đếm trong cơ sở dữ liệu nếu điều đó bỏ qua các bất biến của hệ thống. Khi có thể, hãy tạo lịch sử qua các sự kiện thật của quy trình. Nếu phải seed dữ liệu để đạt một lịch sử dài, hãy xác minh rằng trạng thái, bộ đếm và event log nhất quán với nhau.

### 5.2. Kiểm tra lịch sử của actor

Một số quy tắc phụ thuộc ai đã thực hiện bước trước. Ví dụ, người tạo yêu cầu không được tự duyệt; một người đã từ chối hồ sơ không được là người phê duyệt cuối cùng; người thay thế chỉ có quyền trong thời gian được ủy quyền. Test cần giữ cùng trạng thái và dữ liệu hồ sơ nhưng thay đổi actor trong lịch sử để xác minh quyết định truy cập.

### 5.3. Kiểm tra sự kiện lặp và tính idempotent

Một sự kiện có thể được gửi nhiều lần do timeout, retry ở tầng mạng hoặc callback từ hệ thống ngoài. Nếu cùng một sự kiện đã được xử lý, việc nhận lại phải có hành vi được quy định: bỏ qua, trả lại kết quả cũ hoặc ghi nhận lần gửi lặp mà không thực hiện tác động nghiệp vụ lần nữa.

Test cần kiểm tra cả trạng thái và tác động phụ: số giao dịch, số lần trừ tiền, số thông báo, số bản ghi lịch sử và số lần phát hành tài nguyên. Một trạng thái cuối không đổi chưa đủ chứng minh idempotency nếu side effect vẫn bị thực hiện hai lần.

### 5.4. Kiểm tra sự kiện đến muộn hoặc sai thứ tự

Giả sử callback `PaymentSucceeded` được xử lý trước, sau đó callback `PaymentFailed` cũ mới đến. Sự kiện cũ không được tự động làm đơn đã thanh toán quay về trạng thái thất bại. Tương tự, callback thành công đến sau khi đơn đã hủy cần được xử lý theo chính sách giao dịch đến muộn, có thể là đối soát hoặc hoàn tiền, thay vì ghi đè trạng thái một cách tùy tiện.

Để kiểm thử, hãy chuẩn bị mã giao dịch, phiên bản hoặc dấu thời gian sự kiện rõ ràng. Gửi sự kiện theo thứ tự được chọn và xác minh hệ thống so sánh đúng định danh, phiên bản hoặc thứ tự nghiệp vụ. Không dùng thời gian máy nhận sự kiện làm bằng chứng duy nhất về thứ tự nếu hệ thống tích hợp có thể gửi chậm.

## 6. Lịch sử, phục hồi và hoàn tác

Nhiều quy trình có các bước phục hồi sau khi thất bại. Hành động khôi phục có thể tạo một đường đi mới, nhưng không nhất thiết xóa lịch sử cũ. Ví dụ, hồ sơ bị từ chối rồi gửi lại có thể giữ nguyên lần từ chối trước để kiểm toán, đồng thời bắt đầu một vòng phê duyệt mới.

Khi thiết kế test, hãy xác định:

- Lịch sử cũ có được giữ lại hay không.
- Lần xử lý mới có định danh hoặc phiên bản riêng không.
- Bộ đếm được đặt lại hay tiếp tục cộng dồn sau khi phục hồi.
- Những hành động đã thực hiện có thể hoàn tác hay cần một hành động bù trừ (compensation).
- Quyền và guard của vòng xử lý mới có thay đổi không.
- Báo cáo và audit log có phân biệt lần xử lý trước với lần xử lý mới không.

Ví dụ, khi đơn đã thanh toán được hoàn tiền, hệ thống không nên xóa giao dịch thanh toán gốc. Thay vào đó, nó ghi thêm giao dịch hoàn tiền và liên kết hai giao dịch. Trạng thái hiện tại có thể là `Đã hoàn tiền`, nhưng lịch sử phải thể hiện cả thanh toán ban đầu lẫn hoàn tiền. Test cần xác minh số tiền ròng, số giao dịch, liên kết và việc không thể hoàn tiền lần thứ hai vượt quá số tiền được phép.

## 7. Ví dụ thiết kế test theo chuỗi

Giả sử quy tắc thanh toán ở phần 3 được áp dụng: tối đa hai lần thử lại trong vòng 30 phút kể từ lần thất bại gần nhất; callback thành công phải được xác thực và chỉ xử lý một lần. Bảng sau minh họa các chuỗi quan trọng:

| Test ID | Chuỗi sự kiện | Lịch sử / điều kiện | Kết quả kỳ vọng |
|---|---|---|---|
| SEQ-01 | Tạo đơn → Gửi → Thanh toán thành công | Chưa có lần thử lại | Đơn chuyển từ Nháp sang Chờ thanh toán rồi Đã thanh toán |
| SEQ-02 | Tạo đơn → Gửi → Thất bại → Thử lại → Thành công | `retryCount` ban đầu bằng 0 | Thử lại được chấp nhận; bộ đếm tăng 1; thanh toán thành công được ghi nhận |
| SEQ-03 | Gửi → Thất bại → Thử lại → Thất bại → Thử lại → Thất bại → Thử lại lần 3 | Đã dùng đủ hai lần thử lại | Đơn ở Thanh toán thất bại; lần thử lại thứ ba bị từ chối |
| SEQ-04 | Gửi → Thất bại → Chờ quá 30 phút → Thử lại | Bộ đếm vẫn dưới giới hạn | Thử lại bị từ chối do hết thời hạn |
| SEQ-05 | Gửi → Thất bại → Thử lại → Callback thành công lặp | Cùng mã sự kiện/giao dịch | Chỉ một giao dịch và một bộ side effect được ghi nhận |
| SEQ-06 | Gửi → Thành công → Callback thất bại cũ đến muộn | Sự kiện thất bại có phiên bản cũ hơn | Đơn vẫn Đã thanh toán; sự kiện cũ được bỏ qua hoặc xử lý theo chính sách |
| SEQ-07 | Gửi → Hủy → Callback thành công đến muộn | Đơn đã hủy trước khi callback tới | Không tự ghi đè trạng thái; xử lý đối soát theo quy tắc đã xác nhận |
| SEQ-08 | Gửi → Thất bại → Thử lại đúng thời điểm hết hạn | Guard thời gian ở ranh giới 30 phút | Kết quả đúng với quy tắc bao gồm hoặc loại trừ thời điểm biên |
| SEQ-09 | Gửi → Thất bại → Thử lại đồng thời hai yêu cầu | Chỉ còn một lượt thử lại | Chỉ một yêu cầu được chấp nhận; bộ đếm và giao dịch không tăng hai lần |
| SEQ-10 | Gửi → Thất bại → Thử lại → Thất bại → Thử lại → Thất bại → Phục hồi theo kênh hỗ trợ | Lịch sử có hai lần thử lại | Quy trình hỗ trợ không xóa lịch sử cũ; hành động mới có dấu vết riêng |

Các test này kiểm tra cả đường đi thông thường, giới hạn vòng lặp, thời hạn, sự kiện lặp, sự kiện sai thứ tự và đồng thời. Trong test thực tế, cần ghi timestamp cụ thể, múi giờ, mã giao dịch, trạng thái sau từng sự kiện và các hiệu ứng cần đếm. Các quy tắc trong ví dụ phải được thay bằng chính sách được phê duyệt của sản phẩm.

## 8. Chuẩn bị dữ liệu và thực thi test chuỗi

Test chuỗi dễ trở nên không ổn định nếu phụ thuộc vào đồng hồ thật, dịch vụ bên ngoài hoặc dữ liệu còn sót từ lần chạy trước. Hãy thiết kế cách chuẩn bị và dọn dẹp có kiểm soát:

1. **Tạo đối tượng riêng cho từng test:** dùng mã định danh mới hoặc fixture cô lập để tránh lịch sử từ test khác làm thay đổi kết quả.
2. **Ghi rõ lịch sử ban đầu:** mô tả các sự kiện đã xảy ra, bộ đếm, thời điểm và trạng thái hiện tại.
3. **Kiểm soát thời gian:** dùng clock giả lập hoặc thời gian cố định khi kiểm tra timeout, hạn chót và thời gian chờ.
4. **Kiểm soát hệ thống ngoài:** dùng stub hoặc sandbox có thể trả callback thành công, thất bại, lặp và đến trễ theo kịch bản.
5. **Xác minh sau từng bước:** kiểm tra trạng thái, lịch sử, bộ đếm và side effect sau mỗi sự kiện, giúp xác định chính xác bước gây lỗi.
6. **Dọn dữ liệu an toàn:** đóng hoặc xóa fixture theo chính sách môi trường; không để sự kiện nền tiếp tục tác động lên test kế tiếp.
7. **Lưu bằng chứng:** ghi mã đối tượng, event ID, correlation ID, timestamp và kết quả để có thể tái lập.

Nếu cần seed một trạng thái lịch sử phức tạp, hãy dùng fixture được hỗ trợ hoặc API quản trị dành cho test. Tránh cập nhật trực tiếp một cột trạng thái mà không cập nhật các bộ đếm và sự kiện liên quan, vì dữ liệu không nhất quán có thể tạo kết quả giả.

## 9. Truy vết và đánh giá độ bao phủ chuỗi

Mỗi test chuỗi cần liên kết được với quy tắc hoặc transition mà nó xác minh. Ngoài các trường thông thường của test case, hãy ghi thêm:

| Trường | Nội dung |
|---|---|
| History fixture | Lịch sử ban đầu, bộ đếm, actor và mốc thời gian |
| Event sequence | Danh sách sự kiện theo thứ tự và dữ liệu đi kèm |
| Checkpoint | Trạng thái, lịch sử và side effect cần kiểm tra sau từng bước |
| History guard | Điều kiện dựa trên số lần, thời gian, actor hoặc kết quả trước |
| Expected path | Các transition dự kiến theo thứ tự |
| Idempotency / ordering | Khóa chống lặp, phiên bản hoặc quy tắc xử lý sự kiện cũ |
| Evidence | Event log, audit log, dữ liệu lưu, giao dịch và correlation ID |

Khi báo cáo, không chỉ ghi “đã kiểm tra chuyển trạng thái”. Hãy nêu rõ đã đạt state coverage, transition coverage, transition-pair coverage, bounded path hay loop boundary nào. Với quy tắc phụ thuộc lịch sử, ghi các lớp điều kiện đã thử, ví dụ `retryCount = 0`, `retryCount = max`, `retryCount > max`, thời điểm trước/đúng/sau hạn và actor khác nhau.

Một test có thể đi qua nhiều transition, nhưng vẫn chỉ đóng góp cho những cặp hoặc đường đi thực sự xuất hiện trong chuỗi. Nếu có nhiều nhánh hoặc vòng lặp, hãy duy trì ma trận liên kết giữa yêu cầu, transition, chuỗi test và bằng chứng thực thi.

## 10. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra trạng thái hiện tại | Bỏ sót quy tắc phụ thuộc số lần, thời gian hoặc actor trước đó | Chuẩn bị nhiều lịch sử khác nhau cho cùng trạng thái |
| Chỉ kiểm tra một lần lặp | Không phát hiện lỗi ở giới hạn tối đa hoặc vượt giới hạn | Kiểm tra 0, 1, max và max + 1 lần lặp |
| Không ghi trạng thái sau từng bước | Khó tìm transition nào gây lỗi trong chuỗi dài | Đặt checkpoint sau các sự kiện quan trọng |
| Dùng đồng hồ thật trong test timeout | Test phụ thuộc thời điểm chạy và dễ chập chờn | Cố định hoặc giả lập clock |
| Chỉ kiểm tra trạng thái sau callback lặp | Side effect có thể vẫn xảy ra hai lần | Đếm giao dịch, thông báo và các tác động phụ |
| Cho sự kiện cũ ghi đè trạng thái mới | Quy trình bị lùi hoặc dữ liệu mâu thuẫn | Kiểm tra event version, sequence hoặc quy tắc thứ tự |
| Seed trạng thái mà bỏ qua lịch sử liên quan | Fixture không nhất quán, kết quả test sai lệch | Tạo lịch sử qua luồng nghiệp vụ hoặc seed đồng bộ mọi dữ liệu |
| Xóa lịch sử khi phục hồi | Mất dấu vết và phá vỡ quy tắc kiểm toán | Giữ lịch sử cũ, tạo phiên xử lý mới hoặc sự kiện bù trừ |
| Cố bao phủ mọi chuỗi không giới hạn | Số test tăng vô hạn khi có vòng lặp | Dùng transition-pair, bounded path, loop boundary và ưu tiên rủi ro |

## 11. Quy trình thiết kế test chuỗi chuyển tiếp

1. **Xác định quy trình và trạng thái:** lập danh sách trạng thái, sự kiện, transition hợp lệ và transition bị cấm.
2. **Tìm quy tắc phụ thuộc lịch sử:** xác định bộ đếm, thời điểm, actor, kết quả trước, sự kiện đã xử lý hoặc phiên bản có ảnh hưởng đến quyết định.
3. **Đặc tả guard và bất biến:** viết điều kiện cho phép/từ chối, hành động phụ và điều phải luôn đúng sau từng bước.
4. **Chọn chuỗi đại diện:** bao phủ đường đi thông thường, nhánh thất bại, phục hồi, vòng lặp, giới hạn và sự kiện đến muộn.
5. **Giữ cùng trạng thái, thay đổi lịch sử:** tạo các fixture khác nhau để chứng minh lịch sử thực sự ảnh hưởng đến kết quả.
6. **Kiểm tra ranh giới lịch sử:** thử trước, tại và sau giới hạn số lần hoặc thời gian; thử actor và kết quả trước khác nhau.
7. **Kiểm tra tính nhất quán và đồng thời:** gửi lặp, sai thứ tự hoặc đồng thời; xác minh idempotency, phiên bản và side effect.
8. **Chuẩn bị môi trường tái lập:** kiểm soát clock, dịch vụ ngoài, fixture, event ID và dữ liệu dọn dẹp.
9. **Truy vết và báo cáo:** liên kết chuỗi với yêu cầu, transition, guard, tiêu chí bao phủ và bằng chứng.

Trước khi hoàn tất, hãy kiểm tra:

- Có quy tắc nào phụ thuộc vào việc một sự kiện đã từng xảy ra hay chưa?
- Cùng một trạng thái hiện tại nhưng lịch sử khác nhau có thể dẫn đến kết quả khác nhau không?
- Bộ đếm, mốc thời gian và actor được cập nhật đúng thời điểm và nhất quán không?
- Đã thử vòng lặp ở mức 0, 1, tối đa và vượt tối đa chưa?
- Đã kiểm tra sự kiện lặp, đến muộn, sai thứ tự và đồng thời chưa?
- Có xác minh trạng thái, lịch sử và side effect sau từng bước không?
- Fixture có thể tái lập và không phụ thuộc dữ liệu của test khác không?
- Độ bao phủ chuỗi và các giới hạn còn lại đã được báo cáo rõ chưa?

## 12. Kết luận

Kiểm tra chuỗi chuyển tiếp giúp xác minh cách đối tượng đi qua nhiều bước, còn kiểm tra ảnh hưởng của lịch sử giúp xác minh những gì đã xảy ra trước đó có được dùng đúng khi quyết định hành động tiếp theo hay không. Cùng một trạng thái hiện tại có thể cần kết quả khác nhau khi số lần thử, thời hạn, actor hoặc kết quả trước đó khác nhau.

Hãy mô hình hóa các dữ liệu lịch sử có ý nghĩa, đặc tả guard và bất biến rõ ràng, chọn chuỗi theo transition-pair, bounded path và loop boundary, đồng thời kiểm tra sự kiện lặp, đến muộn và đồng thời. Khi test ghi rõ lịch sử ban đầu, thứ tự sự kiện, checkpoint và bằng chứng, nhóm có thể phát hiện lỗi chỉ xuất hiện sau nhiều bước và truy nguyên chính xác nguyên nhân.
