# Thử lại có giới hạn, giãn cách (backoff), độ lệch ngẫu nhiên (jitter)

## 1. Vì sao hệ thống cần thử lại?

Trong hệ thống máy tính, một thao tác có thể thất bại dù yêu cầu và chương trình đều hợp lệ. Máy chủ có thể tạm thời quá tải, kết nối mạng bị ngắt, một gói tin bị mất, dịch vụ phụ thuộc đang khởi động lại hoặc cơ sở dữ liệu chưa sẵn sàng. Những lỗi có khả năng tự biến mất sau một khoảng thời gian được gọi là **lỗi tạm thời** (transient failure).

**Thử lại** (retry) là thực hiện lại một thao tác sau khi lần trước thất bại. Retry có thể tăng khả năng hoàn thành công việc khi lỗi chỉ tồn tại trong thời gian ngắn. Tuy nhiên, nếu gửi lại liên tục, ứng dụng có thể làm dịch vụ đang quá tải phải xử lý thêm yêu cầu, khiến sự cố kéo dài hoặc lan sang các thành phần khác.

Một chính sách retry an toàn cần kết hợp ba yếu tố:

- **Giới hạn** số lần thử và tổng thời gian dành cho thao tác.
- **Backoff**: tăng khoảng chờ giữa các lần thử để giảm áp lực lên dịch vụ.
- **Jitter**: thêm độ ngẫu nhiên vào khoảng chờ để nhiều máy khách không gửi lại cùng lúc.

Retry là một cơ chế phục hồi có điều kiện. Nó không sửa được lỗi logic, dữ liệu sai, quyền truy cập không hợp lệ hoặc một dịch vụ đã ngừng hoạt động lâu dài. Trước khi thử lại, ứng dụng phải biết lỗi nào có thể tạm thời, thao tác có an toàn khi lặp hay không, và thời gian còn lại có đủ để tiếp tục hay không.

Trong Computer Science System Foundations, retry kết nối kiến thức về mạng, timeout, tiến trình, hàng đợi và hệ phân tán với khả năng chịu lỗi. Một yêu cầu có thể đi qua nhiều dịch vụ; cách mỗi tầng xử lý lỗi ảnh hưởng trực tiếp đến độ tin cậy và tải tổng thể của hệ thống.

## 2. Phân biệt lỗi tạm thời và lỗi lâu dài

Không phải mọi lỗi đều nên retry. Một chính sách cơ bản phân loại lỗi theo khả năng lần gọi tiếp theo thành công:

| Nhóm lỗi | Ví dụ | Hướng xử lý thường gặp |
|---|---|---|
| Lỗi tạm thời | Kết nối bị reset, timeout ngắn, máy chủ tạm quá tải | Có thể retry nếu thao tác an toàn và còn thời gian |
| Giới hạn tải | HTTP 429, hàng đợi đầy, dịch vụ yêu cầu giảm tốc | Tôn trọng hướng dẫn như `Retry-After`, giảm tốc hoặc từ chối sớm |
| Lỗi máy chủ có thể phục hồi | HTTP 503 trong lúc bảo trì ngắn | Có thể retry có giới hạn và backoff |
| Lỗi đầu vào | Dữ liệu sai định dạng, thiếu trường bắt buộc | Không retry; sửa dữ liệu hoặc trả lỗi cho bên gọi |
| Lỗi xác thực/phân quyền | Token hết hạn, thông tin đăng nhập sai, không đủ quyền | Không lặp nguyên yêu cầu; cần làm mới thông tin xác thực hoặc thay đổi quyền |
| Tài nguyên/đối tượng không tồn tại | Bản ghi không có, đường dẫn sai | Thường không retry, trừ khi nghiệp vụ cho phép chờ tài nguyên xuất hiện |
| Lỗi cấu hình hoặc tương thích | Sai hostname, sai chứng thư, phiên bản giao thức không tương thích | Sửa cấu hình; retry liên tục thường không giúp ích |

Việc phân loại còn phụ thuộc giao thức và ngữ cảnh. Ví dụ, HTTP 500 có thể là lỗi tạm thời trong một số hệ thống nhưng cũng có thể phản ánh lỗi ứng dụng lặp lại. HTTP 429 thường báo giới hạn tốc độ; HTTP 503 có thể kèm thời gian nên thử lại. Ứng dụng cần dựa trên hợp đồng API, loại thao tác và mã lỗi chi tiết thay vì chỉ nhìn vào một con số trạng thái.

### 2.1. Timeout không cho biết chắc thao tác chưa xảy ra

Timeout có nghĩa là phía gọi không nhận được kết quả trong thời gian chờ. Nó không chứng minh rằng phía nhận chưa thực hiện thao tác.

Ví dụ, một dịch vụ thanh toán nhận yêu cầu, trừ tiền thành công, nhưng phản hồi bị mất trên mạng. Máy khách hết thời gian chờ và không biết giao dịch đã hoàn tất hay chưa. Nếu gửi lại yêu cầu như một giao dịch mới, khách hàng có thể bị trừ tiền hai lần.

Vì vậy, retry sau timeout cần dựa vào tính lặp an toàn (idempotency), khóa định danh yêu cầu hoặc cơ chế tra cứu trạng thái. Không được suy luận “không nhận phản hồi” đồng nghĩa “máy chủ không xử lý”.

## 3. Retry có giới hạn

**Bounded retry** đặt giới hạn rõ ràng cho số lần thử, thời gian chờ và tổng thời gian của một thao tác. Mục tiêu là cho lỗi tạm thời một cơ hội phục hồi, đồng thời bảo vệ tài nguyên và thời gian phản hồi của toàn hệ thống.

### 3.1. Số lần thử và số lần retry

Hai cách đếm thường gặp:

- **Maximum attempts**: tổng số lần gọi, bao gồm lần đầu tiên.
- **Maximum retries**: số lần gọi lại sau lần đầu tiên.

Nếu cấu hình tối đa 4 attempts, hệ thống gọi lần đầu và có thể retry thêm tối đa 3 lần. Nếu cấu hình 4 retries, tổng số lần gọi có thể lên đến 5. Tài liệu cấu hình nên nói rõ cách đếm để tránh tạo tải lớn hơn dự kiến.

Ví dụ chính sách:

~~~text
max_attempts = 4
attempt 1: gọi lần đầu
attempt 2: retry lần 1
attempt 3: retry lần 2
attempt 4: retry lần 3
Sau lần 4 thất bại: dừng
~~~

Giới hạn attempts ngăn vòng lặp vô hạn. Tuy nhiên, chỉ giới hạn số lần thử vẫn chưa đủ: một lần gọi có thể chờ rất lâu, hoặc các lần retry cộng lại vượt quá thời gian mà người dùng sẵn sàng chờ.

### 3.2. Giới hạn tổng thời gian (deadline)

**Deadline** là thời điểm cuối cùng mà thao tác còn được phép tiếp tục. **Timeout mỗi lần gọi** giới hạn thời gian chờ của một attempt; **deadline tổng** giới hạn toàn bộ thao tác gồm các lần gọi và khoảng backoff.

Giả sử một yêu cầu có deadline 2 giây, timeout mỗi lần gọi là 800 ms và có backoff giữa các lần thử. Nếu lần đầu đã dùng 700 ms, ứng dụng chỉ còn 1,3 giây cho mọi retry và khoảng chờ. Không nên bắt đầu một lần gọi mới nếu thời gian còn lại không đủ cho nó có cơ hội hoàn tất.

Khi deadline được truyền qua nhiều dịch vụ, mỗi dịch vụ nên dùng thời gian còn lại thay vì khởi tạo lại một timeout đầy đủ. Nếu mỗi tầng đặt timeout độc lập và quên thời gian đã tiêu thụ ở tầng trước, tổng thời gian có thể vượt xa cam kết của yêu cầu gốc.

Để tính thời lượng trong một tiến trình, nên dùng đồng hồ monotonic (đồng hồ chỉ tiến về phía trước) thay vì đồng hồ lịch có thể bị điều chỉnh. Có thể tính:

~~~text
remaining = deadline_monotonic - now_monotonic
~~~

Nếu `remaining` không còn đủ cho một attempt mới, dừng retry và trả lỗi hoặc chuyển công việc sang cơ chế xử lý khác.

### 3.3. Giới hạn theo ngân sách retry

Giới hạn số lần trên từng yêu cầu không kiểm soát được tổng lượng retry khi hàng nghìn yêu cầu cùng thất bại. **Retry budget** (ngân sách retry) đặt giới hạn tổng thể cho lượng retry trong một khoảng thời gian hoặc theo tỷ lệ so với yêu cầu ban đầu.

Ví dụ, một dịch vụ có thể cho phép số retry chỉ chiếm một tỷ lệ nhỏ trong tổng số yêu cầu gốc. Khi ngân sách cạn, hệ thống từ chối retry mới, trả lỗi sớm hoặc để tầng gọi xử lý. Ngân sách có thể được theo dõi theo tiến trình, máy chủ, dịch vụ hoặc dependency.

Retry budget giúp ngăn một sự cố ở dịch vụ phụ thuộc biến thành lượng tải retry không kiểm soát trên toàn cụm. Ngưỡng cụ thể phải được chọn từ năng lực hệ thống và mục tiêu độ tin cậy.

## 4. Backoff: giãn cách giữa các lần thử

**Backoff** là khoảng chờ trước khi gửi lại yêu cầu. Nếu các lần thử diễn ra sát nhau, máy khách có thể liên tục đẩy thêm tải vào một dịch vụ chưa kịp phục hồi. Tăng khoảng chờ giúp dịch vụ có thời gian xử lý hàng đợi, khởi động lại hoặc giải phóng tài nguyên.

### 4.1. Fixed backoff

**Fixed backoff** dùng một khoảng chờ cố định:

~~~text
delay = 500 ms
~~~

Ví dụ, ứng dụng chờ 500 ms sau mỗi lần thất bại. Cách này đơn giản và dễ dự đoán, nhưng nếu nhiều máy khách cùng gặp lỗi, chúng có thể đồng loạt retry sau đúng 500 ms. Nó cũng không tăng thêm thời gian nghỉ khi sự cố kéo dài.

### 4.2. Linear backoff

**Linear backoff** tăng khoảng chờ theo số lần thử:

~~~text
delay(n) = min(cap, base × n)
~~~

Với `base = 200 ms`, các khoảng chờ trước retry lần lượt là 200 ms, 400 ms, 600 ms, 800 ms cho đến khi đạt cap. Cách này tăng tải chậm và dễ tính, nhưng có thể chưa giảm đủ nhanh số lần thử khi dịch vụ đang quá tải nghiêm trọng.

### 4.3. Exponential backoff

**Exponential backoff** tăng khoảng chờ theo cấp số nhân:

~~~text
window(n) = min(cap, base × 2^(n - 1))
~~~

Trong đó:

- `base` là khoảng chờ ban đầu.
- `n` là số thứ tự của lần retry, bắt đầu từ 1.
- `cap` là giới hạn tối đa của cửa sổ backoff.

Thông thường, `cap` phải lớn hơn hoặc bằng `base` để cửa sổ đầu tiên hợp lệ.

Ví dụ với `base = 200 ms` và `cap = 2 s`:

| Lần retry | Khoảng chờ theo exponential backoff |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1.600 ms |
| 5 | 2.000 ms (đã chạm cap) |
| 6 | 2.000 ms |

Exponential backoff giảm tốc độ retry nhanh khi sự cố tiếp diễn. `cap` ngăn thời gian chờ tăng vô hạn, nhưng khi đã chạm cap, các máy khách có thể tiếp tục retry theo cùng một nhịp. Vì vậy, exponential backoff thường được kết hợp với jitter.

## 5. Jitter: thêm độ lệch ngẫu nhiên

**Jitter** là thành phần ngẫu nhiên được thêm vào thời gian chờ. Mục đích là phân tán các lần retry của nhiều máy khách trên một khoảng thời gian, thay vì để tất cả thức dậy và gửi yêu cầu cùng một thời điểm.

Giả sử 10.000 máy khách cùng gửi yêu cầu lúc 10:00:00 và đều thất bại. Nếu tất cả dùng fixed backoff 1 giây, phần lớn sẽ gửi lại gần 10:00:01. Nếu tiếp tục thất bại, chu kỳ này có thể lặp lại, tạo ra các đợt tải tăng vọt gọi là **thundering herd**.

Khi mỗi máy khách chọn delay ngẫu nhiên trong một cửa sổ, các yêu cầu được trải ra theo thời gian. Dịch vụ có cơ hội xử lý dần thay vì nhận một đợt retry đồng loạt.

### 5.1. Full jitter

Với **full jitter**, trước hết tính cửa sổ exponential backoff rồi chọn ngẫu nhiên từ 0 đến cửa sổ đó:

~~~text
window(n) = min(cap, base × 2^(n - 1))
delay(n)  = random(0, window(n))
~~~

Ví dụ, nếu cửa sổ ở lần retry thứ ba là 800 ms, máy khách có thể chờ bất kỳ khoảng nào từ 0 đến 800 ms. Mỗi máy khách có một giá trị khác nhau, giúp giảm hiện tượng đồng bộ.

Full jitter có thể tạo khoảng chờ rất ngắn, kể cả gần 0. Giới hạn attempts, deadline và retry budget vẫn cần thiết để không biến điều này thành retry liên tục.

### 5.2. Equal jitter

Với **equal jitter**, một nửa cửa sổ được giữ làm khoảng chờ tối thiểu, nửa còn lại được chọn ngẫu nhiên:

~~~text
window(n) = min(cap, base × 2^(n - 1))
delay(n)  = window(n) / 2 + random(0, window(n) / 2)
~~~

Nếu cửa sổ là 800 ms, delay nằm trong khoảng 400–800 ms. Cách này tránh khoảng chờ quá ngắn nhưng vẫn phân tán thời điểm retry.

### 5.3. Decorrelated jitter

Một biến thể khác là **decorrelated jitter**, trong đó khoảng chờ mới phụ thuộc khoảng chờ trước đó:

~~~text
delay(n) = min(cap, random(base, previous_delay × 3))
~~~

Khởi tạo `previous_delay` bằng `base`, sau đó cập nhật nó bằng delay vừa chọn ở mỗi lần retry. Khi `previous_delay × 3` vượt cap, cận trên được giới hạn ở cap. Biến thể này tạo chuỗi khoảng chờ ít đồng bộ và có độ biến thiên khác full jitter.

Các thư viện có thể đặt tên hoặc định nghĩa biến thể jitter hơi khác nhau. Khi cấu hình hệ thống, cần xem công thức thực tế thay vì chỉ dựa vào tên.

### 5.4. So sánh các chiến lược

| Chiến lược | Công thức khái quát | Đặc điểm |
|---|---|---|
| Fixed | `base` | Đơn giản; nhiều máy khách dễ retry cùng nhịp |
| Linear | `min(cap, base × n)` | Tăng đều; mức giãn cách tăng chậm |
| Exponential | `min(cap, base × 2^(n-1))` | Tăng nhanh khi lỗi kéo dài |
| Full jitter | `random(0, exponential_window)` | Phân tán mạnh các lần retry |
| Equal jitter | `window/2 + random(0, window/2)` | Có thời gian chờ tối thiểu và vẫn có ngẫu nhiên |
| Decorrelated jitter | `random(base, min(cap, previous × 3))` | Delay kế tiếp phụ thuộc delay trước |

Trong hệ thống phân tán, exponential backoff có jitter là một lựa chọn phổ biến vì vừa giảm tần suất retry theo thời gian, vừa tránh đồng bộ hóa nhiều máy khách.

## 6. Chọn delay theo deadline và hướng dẫn từ máy chủ

Khoảng backoff được tính toán chỉ là một phần của quyết định. Trước khi ngủ và retry, ứng dụng cần xem:

- Còn bao nhiêu thời gian trước deadline tổng?
- Timeout của attempt tiếp theo là bao nhiêu?
- Máy chủ có trả về hướng dẫn thời gian thử lại không?
- Retry budget còn hay đã cạn?
- Lỗi hiện tại có thuộc nhóm được phép retry không?

### 6.1. Tôn trọng Retry-After

Một số API dùng header HTTP `Retry-After` để gợi ý thời điểm máy khách có thể gửi lại yêu cầu. Giá trị có thể là số giây chờ hoặc một ngày giờ HTTP.

Nếu máy chủ yêu cầu chờ lâu hơn khoảng backoff do máy khách tự tính, ứng dụng thường nên tôn trọng hướng dẫn đó, miễn là vẫn nằm trong deadline và chính sách của ứng dụng. Nếu thời gian chờ vượt deadline, nên dừng và trả kết quả phù hợp thay vì thức dậy muộn để gửi một yêu cầu đã hết hạn.

Không nên để một giá trị `Retry-After` không hợp lệ hoặc quá lớn khiến tiến trình giữ tài nguyên vô hạn. Cần kiểm tra định dạng, giới hạn thời gian và chính sách hủy.

### 6.2. Timeout mỗi attempt

Timeout mỗi lần gọi nên được giới hạn bởi thời gian còn lại:

~~~text
attempt_timeout = min(configured_timeout, remaining_deadline)
~~~

Nếu deadline còn 300 ms nhưng timeout mặc định là 2 giây, lần gọi mới không nên chiếm 2 giây. Khi thời gian còn lại quá nhỏ để hoàn thành công việc có ý nghĩa, hãy dừng retry.

## 7. Retry an toàn: idempotency và xử lý trùng lặp

Một thao tác **idempotent** (có tính lũy đẳng) là thao tác mà thực hiện nhiều lần với cùng đầu vào tạo ra hiệu ứng cuối cùng tương đương thực hiện một lần. Tính chất này rất quan trọng khi retry vì máy khách có thể không biết lần trước đã được xử lý hay chưa.

Ví dụ:

- Đặt giá trị cấu hình thành `enabled = true` thường có tính idempotent.
- Đọc một bản ghi thường không làm thay đổi trạng thái.
- Tăng số dư thêm 100 hoặc tạo một đơn hàng mới thường không idempotent nếu mỗi lần gọi đều tạo hiệu ứng mới.

### 7.1. Idempotency key

Với thao tác tạo tài nguyên hoặc thanh toán, API có thể hỗ trợ **idempotency key** (khóa định danh thao tác). Máy khách tạo một khóa duy nhất cho ý định nghiệp vụ và gửi cùng khóa đó trong mọi lần retry của cùng thao tác.

Máy chủ lưu kết quả hoặc trạng thái gắn với khóa. Khi nhận lại cùng khóa:

- Nếu thao tác đã hoàn tất, máy chủ trả lại kết quả đã lưu.
- Nếu thao tác đang xử lý, máy chủ có thể trả trạng thái đang xử lý hoặc chờ theo hợp đồng API.
- Nếu khóa được dùng với nội dung khác, máy chủ cần từ chối hoặc xử lý theo quy tắc rõ ràng.

Khóa phải được tạo một lần cho một ý định nghiệp vụ và được tái sử dụng qua các lần retry. Nếu mỗi retry tạo khóa mới, máy chủ sẽ xem chúng là những thao tác độc lập và không thể loại bỏ trùng lặp.

### 7.2. Deduplication và giới hạn của exactly-once

Consumer của hàng đợi có thể nhận lại cùng một thông điệp nếu không xác nhận (ack) kịp thời hoặc kết nối bị gián đoạn. Một cách phổ biến là lưu message ID đã xử lý cùng kết quả trong một giao dịch phù hợp, rồi bỏ qua bản gửi lặp.

Trong hệ phân tán, việc bảo đảm một thao tác chỉ có hiệu ứng đúng một lần qua mọi lỗi mạng và mọi thành phần là khó. Nhiều hệ thống cung cấp giao nhận at-least-once và yêu cầu consumer xử lý idempotent hoặc deduplicate. Cần xác định rõ ranh giới của giao dịch và nơi lưu trạng thái deduplication.

Không nên retry một thao tác không idempotent nếu không có cơ chế xác định trạng thái hoặc loại bỏ trùng lặp đáng tin cậy.

## 8. Retry storm và khuếch đại tải

Khi một dịch vụ gặp sự cố, nhiều máy khách có thể đồng thời retry. Những lần gọi bổ sung làm tăng tải đúng vào thời điểm dịch vụ đang yếu nhất. Nếu tải tăng khiến tỷ lệ lỗi cao hơn, máy khách lại retry nhiều hơn. Vòng phản hồi này có thể biến lỗi ngắn thành sự cố kéo dài.

Hiện tượng này thường được gọi là **retry storm**. Một dạng phổ biến là **thundering herd**: nhiều máy khách cùng thức dậy sau một khoảng chờ giống nhau và gửi yêu cầu gần như đồng thời.

### 8.1. Tải bị nhân lên qua nhiều tầng

Giả sử một yêu cầu đi qua ba tầng: ứng dụng, API gateway và dịch vụ nội bộ. Nếu mỗi tầng cho phép tối đa 3 attempts cho cùng một thao tác, số lời gọi đến tầng thấp nhất trong trường hợp xấu có thể lên đến:

~~~text
3 × 3 × 3 = 27 lời gọi
~~~

Ở đây 3 attempts đã bao gồm lần gọi đầu tiên. Nếu mỗi tầng cấu hình 3 retries cộng thêm lần đầu, mỗi tầng có 4 attempts và số lời gọi tối đa có thể lên đến 64. Đây là khuếch đại retry do mỗi tầng không biết tầng khác cũng đang thử lại.

Để tránh nhân tải:

- Chọn một tầng chịu trách nhiệm retry chính cho mỗi thao tác.
- Truyền deadline và ngân sách retry qua các tầng.
- Không retry lại một lỗi đã được tầng dưới xử lý đến hết ngân sách nếu hợp đồng không cho phép.
- Giới hạn số yêu cầu đồng thời và tốc độ gửi tới dependency.

### 8.2. Circuit breaker và bulkhead

**Circuit breaker** là cơ chế ngăn gọi liên tục đến một dependency đang thất bại. Một mô hình phổ biến có ba trạng thái:

- **Closed**: cho phép yêu cầu đi qua và theo dõi kết quả.
- **Open**: tạm thời từ chối lời gọi khi lỗi vượt ngưỡng, giúp dependency có thời gian phục hồi.
- **Half-open**: cho một số ít yêu cầu thử nghiệm; nếu thành công thì đóng mạch, nếu tiếp tục thất bại thì mở lại.

Circuit breaker bổ sung cho retry. Retry xử lý một số lỗi tạm thời riêng lẻ; circuit breaker ngăn một chuỗi lỗi kéo dài tiếp tục tiêu thụ tài nguyên. Khi breaker đang open, retry nhanh thường không có ích.

**Bulkhead** giới hạn tài nguyên dành cho từng dependency hoặc nhóm công việc, ví dụ giới hạn số kết nối hoặc số request đồng thời. Nếu một dependency chậm, bulkhead giúp nó không chiếm hết luồng xử lý, connection pool hoặc worker của toàn dịch vụ.

Rate limiting, load shedding và queue admission control cũng có thể giảm tải. Các cơ chế này cần phối hợp với retry để máy khách không liên tục gửi lại những yêu cầu mà hệ thống đang chủ động từ chối.

## 9. Retry trong xử lý hàng đợi và tác vụ nền

Retry không chỉ xuất hiện trong HTTP request. Consumer của message broker, worker xử lý tác vụ nền và scheduler cũng thường phải thử lại khi dependency tạm thời không sẵn sàng.

Một chính sách cho message có thể gồm:

1. Nhận message và kiểm tra định danh cùng số lần giao.
2. Thực hiện công việc theo cách idempotent hoặc có deduplication.
3. Nếu lỗi tạm thời, đưa message vào hàng đợi retry hoặc lịch giao lại với backoff.
4. Nếu thành công, xác nhận (ack) sau khi hiệu ứng nghiệp vụ đã được lưu bền vững theo hợp đồng.
5. Nếu vượt số lần giao hoặc gặp lỗi không thể phục hồi, chuyển sang dead-letter queue để điều tra.

**Dead-letter queue (DLQ)** lưu những message không thể xử lý sau chính sách đã định. DLQ giúp tách message lỗi kéo dài khỏi luồng chính, tránh một message độc hại hoặc dữ liệu sai chặn toàn bộ hàng đợi.

Không nên đặt một vòng lặp retry rất dài bên trong worker rồi giữ worker chiếm dụng trong lúc ngủ. Hàng đợi retry có độ trễ hoặc scheduler có thể giải phóng worker và giao lại message sau thời gian chờ. Cách làm cụ thể phụ thuộc message broker và yêu cầu thứ tự xử lý.

### 9.1. Ack, retry và hiệu ứng trùng lặp

Nếu consumer thực hiện thay đổi dữ liệu nhưng bị dừng trước khi gửi ack, broker có thể giao lại message. Nếu ack trước khi hiệu ứng được lưu bền vững, message có thể bị mất khỏi luồng dù công việc chưa hoàn tất.

Một quy trình an toàn cần xác định thứ tự giữa commit dữ liệu và ack, đồng thời dùng transaction hoặc idempotency để xử lý trường hợp giao lại. Không nên dựa vào việc “message thường chỉ đến một lần” nếu broker cung cấp at-least-once delivery.

## 10. Thuật toán retry tổng hợp

Một thuật toán retry có thể tổ chức theo thứ tự sau:

1. Tạo deadline tổng và định danh idempotency ổn định cho thao tác.
2. Thực hiện attempt đầu tiên.
3. Nếu thành công, trả kết quả.
4. Nếu lỗi không retryable, trả lỗi ngay.
5. Nếu đã hết attempts, deadline hoặc retry budget, dừng.
6. Tính cửa sổ exponential backoff có cap và chọn delay bằng jitter.
7. Xem hướng dẫn Retry-After nếu có; không gửi sớm hơn thời điểm máy chủ cho phép.
8. Kiểm tra lại deadline, ngủ trong khoảng phù hợp rồi thực hiện attempt tiếp theo.

Pseudocode:

~~~text
deadline = monotonic_now() + total_timeout
idempotency_key = create_once_for_this_operation()

for attempt from 1 to max_attempts:
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        stop with deadline_exceeded

    timeout = min(per_attempt_timeout, remaining)
    result = call_dependency(
        timeout = timeout,
        idempotency_key = idempotency_key
    )

    if result.success:
        return result

    if not is_retryable(result.error):
        return result.error

    if attempt == max_attempts:
        return result.error

    if not retry_budget.consume_one():
        return retry_budget_exhausted

    window = min(cap, base * 2^(attempt - 1))
    delay = random(0, window)  # full jitter

    if result.retry_after exists:
        delay = max(delay, result.retry_after)
        delay = delay + allowed_extra_jitter()

    remaining = deadline - monotonic_now()
    if remaining - delay < minimum_attempt_time:
        return deadline_exceeded

    sleep(delay)
~~~

Đây là thuật toán khái niệm. `minimum_attempt_time` là khoảng thời gian tối thiểu ứng dụng muốn giữ lại cho một lần gọi mới. Trong mã thực tế, cần xử lý lỗi hủy tác vụ, ngoại lệ từ thư viện mạng, chuyển giá trị Retry-After dạng ngày giờ thành khoảng chờ, đồng hồ và retry budget. Không nên nuốt lỗi gốc: kết quả cuối cần giữ thông tin đủ để bên gọi hiểu vì sao thao tác thất bại.

## 11. Ví dụ tính backoff có jitter

Giả sử một client gọi dịch vụ với chính sách:

~~~text
max_attempts = 4
base = 100 ms
cap = 1.600 ms
strategy = full jitter
~~~

Vì có tối đa 4 attempts, sẽ có tối đa 3 khoảng chờ. Cửa sổ và một chuỗi delay ngẫu nhiên minh họa:

| Sau attempt thất bại | Cửa sổ exponential | Delay được chọn |
|---:|---:|---:|
| 1 | 0–100 ms | 60 ms |
| 2 | 0–200 ms | 145 ms |
| 3 | 0–400 ms | 310 ms |

Giả sử thời lượng các lần gọi lần lượt là 120 ms, 200 ms, 80 ms và 100 ms; tổng thời gian xấp xỉ:

~~~text
120 + 60 + 200 + 145 + 80 + 310 + 100
= 1.015 ms
~~~

Attempt thứ tư thành công nên không có khoảng chờ tiếp theo. Ví dụ này chưa tính overhead lập lịch, truyền mạng hoặc xử lý ở máy chủ; hệ thống thực tế cần deadline đủ rộng và đo thời gian thật.

Nếu không có jitter và mọi client đều dùng các cửa sổ 100, 200, 400 ms, chúng có thể tập trung retry ở cùng các mốc. Với full jitter, mỗi client chọn thời điểm khác nhau trong từng cửa sổ, giúp làm phẳng các đợt tải.

## 12. Quan sát và điều chỉnh chính sách retry

Retry phải được quan sát như một phần của hành vi hệ thống. Nếu chỉ đo số yêu cầu thành công cuối cùng, ta có thể bỏ qua việc một yêu cầu phải thử lại nhiều lần và đang tạo tải đáng kể.

Các metric hữu ích:

- Tổng số attempt và tổng số retry theo dịch vụ hoặc dependency.
- Tỷ lệ yêu cầu cần retry và tỷ lệ thành công sau retry.
- Số thao tác hết attempts, hết deadline hoặc hết retry budget.
- Phân phối delay thực tế và thời gian hoàn thành toàn bộ thao tác.
- Số lượng yêu cầu đang chờ, số kết nối đang dùng và độ dài hàng đợi.
- Tỷ lệ lỗi theo loại, mã trạng thái và dependency.
- Số lần circuit breaker chuyển trạng thái hoặc từ chối lời gọi.

Log nên ghi số attempt, loại lỗi, delay được chọn, thời gian còn lại và dependency liên quan. Trace có thể biểu diễn mỗi lần gọi là một span hoặc ghi attempt như sự kiện trong span của thao tác tổng thể. Cần tránh đưa request ID hoặc idempotency key có cardinality cao vào label metric.

Khi điều chỉnh, hãy xem p95/p99 và tải cùng lúc với tỷ lệ thành công. Một chính sách làm tỷ lệ cuối cùng thành công tăng nhẹ nhưng khiến latency và lưu lượng retry tăng gấp nhiều lần có thể gây hại cho toàn hệ thống.

## 13. Những lỗi thiết kế thường gặp

| Cách làm sai | Hệ quả | Cách cải thiện |
|---|---|---|
| Retry vô hạn | Giữ tài nguyên và tạo tải liên tục | Giới hạn attempts, deadline và retry budget |
| Retry mọi loại lỗi | Lặp lại lỗi dữ liệu, quyền hoặc cấu hình | Phân loại lỗi trước khi retry |
| Retry ngay lập tức | Tạo tải dồn dập lên dependency | Dùng backoff có jitter |
| Exponential backoff không có cap | Khoảng chờ tăng không kiểm soát | Đặt cap phù hợp deadline và SLA |
| Nhiều tầng đều retry độc lập | Số lời gọi có thể nhân lên theo tầng | Chọn tầng retry chính và truyền deadline/budget |
| Retry thao tác không idempotent | Tạo giao dịch hoặc hiệu ứng trùng lặp | Dùng idempotency key, deduplication hoặc tra cứu trạng thái |
| Bỏ qua Retry-After | Máy khách gửi lại sớm hơn máy chủ cho phép | Tôn trọng hướng dẫn trong giới hạn deadline |
| Chỉ đặt timeout cho từng attempt | Tổng thời gian có thể vượt thời gian người dùng chờ | Dùng deadline tổng |
| Giữ worker trong lúc chờ retry dài | Cạn worker và giảm thông lượng | Dùng delayed queue hoặc scheduler |
| Không đo retry | Không thấy tải bổ sung và retry storm | Theo dõi retry rate, exhaustion, delay và latency |

## 14. Quy trình chọn chính sách retry

Khi thiết kế retry cho một thao tác, hãy trả lời lần lượt:

1. Lỗi nào có thể tạm thời và lỗi nào phải trả ngay?
2. Thao tác có idempotent không? Nếu không, cơ chế idempotency hoặc deduplication nằm ở đâu?
3. Bao nhiêu attempts là đủ cho mục tiêu nghiệp vụ?
4. Deadline tổng và timeout mỗi attempt là bao nhiêu?
5. Dùng fixed, linear hay exponential backoff? Có cap không?
6. Chọn full, equal hay decorrelated jitter để phân tán tải?
7. Máy chủ có hướng dẫn thời gian retry hoặc giới hạn tốc độ không?
8. Có retry budget, circuit breaker và giới hạn concurrency không?
9. Có nhiều tầng cùng retry không? Tổng số lời gọi xấu nhất là bao nhiêu?
10. Metric, log và trace nào giúp xác định chính sách có hiệu quả?

Chính sách cần được kiểm tra với các tình huống lỗi: timeout trước khi máy chủ nhận yêu cầu, timeout sau khi máy chủ đã commit, lỗi 429/503, dependency mất kết nối dài, nhiều client cùng retry và deadline bị hủy giữa thời gian chờ.

## 15. Tự kiểm tra

1. Vì sao timeout không chứng minh thao tác chưa được thực hiện?
2. Maximum attempts khác maximum retries như thế nào?
3. Exponential backoff có cap giải quyết vấn đề gì?
4. Jitter giúp hạn chế thundering herd ra sao?
5. Full jitter và equal jitter khác nhau thế nào?
6. Vì sao retry budget cần thiết khi nhiều yêu cầu cùng thất bại?
7. Idempotency key phải được dùng như thế nào qua các lần retry?
8. Vì sao nhiều tầng cùng retry có thể khuếch đại tải?
9. Circuit breaker và retry giải quyết những vấn đề khác nhau nào?
10. Trong worker xử lý message, nên phối hợp ack, retry và DLQ ra sao?

**Gợi ý trả lời:** Timeout chỉ cho biết client chưa nhận kết quả; attempts tính cả lần đầu còn retries chỉ tính các lần gọi lại; cap chặn delay tăng vô hạn; jitter phân tán thời điểm retry; full jitter chọn từ 0 đến cửa sổ còn equal jitter giữ một nửa cửa sổ làm mức chờ tối thiểu; retry budget giới hạn tải retry tổng thể; idempotency key được tạo một lần và giữ nguyên cho cùng ý định; nhiều tầng nhân số lần gọi; retry phục hồi lỗi tạm thời còn circuit breaker tạm chặn dependency liên tục thất bại; consumer cần lưu hiệu ứng an toàn trước ack và dùng deduplication/DLQ theo chính sách.

## 16. Kết luận

Retry giúp hệ thống vượt qua một số lỗi tạm thời, nhưng chỉ an toàn khi được giới hạn và phối hợp với cơ chế bảo vệ tải. Maximum attempts, deadline và retry budget kiểm soát thời gian cùng số lần gọi; backoff giảm tốc độ thử lại; jitter phân tán các máy khách để tránh thundering herd. Idempotency và deduplication ngăn hiệu ứng trùng lặp khi kết quả của lần gọi trước không rõ ràng. Khi phối hợp thêm circuit breaker, bulkhead, queue retry và quan sát telemetry, hệ thống có thể phục hồi có kiểm soát mà không biến một lỗi cục bộ thành retry storm.
