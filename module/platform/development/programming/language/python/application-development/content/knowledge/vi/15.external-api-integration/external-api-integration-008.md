# Phân biệt mở mạch với retry, phối hợp ngân sách thử lại cùng deadline để tránh khuếch đại lưu lượng khi dịch vụ ngoài lỗi

> **Trọng tâm bài học:** Phân biệt retry của một thao tác với circuit breaker bảo vệ phụ thuộc qua nhiều thao tác. **Nguyên tắc cốt lõi:** Chỉ gửi lại khi thao tác an toàn để phát lại, mạch cho phép, còn token và còn đủ deadline cho cả chờ lẫn lần gọi tiếp theo.

## Mục tiêu học tập

- Phân biệt một thao tác logic, một lần thử vật lý và hành vi chặn tại chỗ khi mạch mở.
- Tính trần số lần gửi khi retry nhiều tầng và khi áp dụng ngân sách dùng chung.
- Thiết kế thứ tự kiểm tra deadline, quyền đi qua mạch, token retry và timeout từng lần.
- Phân loại lỗi có thể thử lại, lỗi tính vào breaker và tình huống kết quả ghi không rõ.
- Kiểm chứng số lần gửi, thời gian, token và chuyển trạng thái bằng transport cùng đồng hồ giả.

Một ứng dụng Python có thể gọi API bên ngoài từ lệnh CLI, một request web hoặc một tác vụ nền. Khi API chậm hoặc lỗi, gửi lại ngay không phải lúc nào cũng giúp người dùng. Nếu mọi request đều thử thêm vài lần, chính cơ chế phục hồi sẽ làm dịch vụ đang yếu nhận nhiều tải hơn.

Bài này xây dựng cách phối hợp ba giới hạn: **deadline của thao tác**, **ngân sách thử lại** và **circuit breaker**. Các ví dụ chỉ dùng phản hồi giả lập trong bộ nhớ, không gọi mạng, không truy cập dữ liệu thật.

## 1. Retry và mở mạch giải quyết hai câu hỏi khác nhau

**Retry** hỏi: “Lỗi vừa xảy ra có đủ tạm thời để thử lại thao tác này không?”. **Circuit breaker** hỏi: “Với tình trạng hiện tại của phụ thuộc này, có nên gửi thêm một lần gọi nào nữa không?”. **Mở mạch** là trạng thái circuit breaker chủ động từ chối gọi ra ngoài trong một khoảng thời gian, không phải hành vi gửi lại.

| Đặc điểm | Retry | Circuit breaker |
| --- | --- | --- |
| Phạm vi quyết định | Một thao tác logic đang cần kết quả | Sức khỏe của một phụ thuộc hoặc nhóm thao tác được phân vùng |
| Hành động chính | Gửi thêm lần gọi vật lý sau một lỗi đủ điều kiện | Cho qua, chặn hoặc cho một số ít phép thăm dò |
| Trạng thái | Thường nằm trong vòng đời thao tác | Cần tồn tại qua nhiều thao tác để tích lũy tín hiệu lỗi |
| Khi dịch vụ hỏng kéo dài | Nếu cấu hình sai sẽ nhân tải | Chặn sớm để giảm tải và tránh giữ tài nguyên chờ |
| Điều không bảo đảm | Không bảo đảm lần sau thành công hoặc không có tác dụng phụ | Không giới hạn mọi lưu lượng khi mạch đang đóng, không thay timeout |

Một **thao tác logic** là yêu cầu mà ứng dụng muốn hoàn thành, chẳng hạn đọc trạng thái một đơn hàng. Mỗi lần gửi HTTP là một **lần thử vật lý**. Thành công ở lần thử thứ ba vẫn chỉ hoàn thành một thao tác logic nhưng đã tạo ba lần gọi ra ngoài.

Ví dụ, 200 thao tác mỗi giây, mỗi thao tác tối đa ba lần thử, có thể tạo tới 600 lần gọi mỗi giây nếu mọi lần đều thất bại. Nếu cả tầng dịch vụ lẫn SDK bên dưới đều tự thử tối đa ba lần, một thao tác có thể tạo tới `3 × 3 = 9` lần gọi. Trong trường hợp mọi nhánh đều đi hết giới hạn, tải ra ngoài có thể đạt 1.800 lần gọi mỗi giây. Đây là trần đếm số lần, không phải dự báo thông lượng thực tế vì timeout, backoff và giới hạn đồng thời còn ảnh hưởng tốc độ.

**Nguyên tắc đầu tiên:** chọn một nơi chịu trách nhiệm retry cho một đường gọi. Nếu buộc phải có nhiều tầng, phải biết tổng số lần thử vật lý và truyền ngân sách còn lại; không để các tầng tự nhân số lần thử mà không biết nhau.

## 2. Ba trạng thái của circuit breaker

```mermaid
flowchart TD
    C["CLOSED: cho phép gọi và ghi nhận kết quả"] --> F{"Đã đủ tín hiệu lỗi phụ thuộc?"}
    F -->|Chưa| C
    F -->|Đủ| O["OPEN: từ chối tại chỗ"]
    O --> W{"Đã hết thời gian nghỉ?"}
    W -->|Chưa| O
    W -->|Rồi| H["HALF_OPEN: cấp phép thăm dò giới hạn"]
    H --> R{"Thăm dò đạt yêu cầu?"}
    R -->|Có| C
    R -->|Không| O
```

Sơ đồ mô tả vòng đời mạch, không phải vòng lặp retry: chuyển về CLOSED chỉ cho phép các lần gọi đủ điều kiện tiếp theo, không tự tạo thêm một lần gửi. Các quyết định thời gian và token vẫn áp dụng độc lập.

- **CLOSED, mạch đóng:** cho phép gọi bình thường và ghi nhận kết quả. “Đóng” ở đây nghĩa là đường gọi thông, không phải chặn request.
- **OPEN, mạch mở:** từ chối tại chỗ. Không mở kết nối, không xếp thêm một retry chỉ để chờ mạch đóng.
- **HALF_OPEN, nửa mở:** cho một lượng nhỏ lần thăm dò qua. Kết quả thăm dò quyết định đóng mạch hoặc mở lại.

Cách xác định “đủ tín hiệu lỗi” có thể là số lỗi liên tiếp hoặc tỷ lệ lỗi trong một cửa sổ trượt. Với tỷ lệ lỗi, cần số mẫu tối thiểu và quy định mẫu hết hạn; một lỗi trên một mẫu không nên tự động được diễn giải như bằng chứng mạnh về toàn bộ dịch vụ. Khi tải thấp, không có đủ mẫu không đồng nghĩa đã khỏe trở lại.

Ở trạng thái nửa mở, giới hạn số thăm dò phải được cấp phát nguyên tử trong phạm vi chia sẻ trạng thái. Nếu mọi coroutine cùng thấy thời gian nghỉ đã hết và đều tự nhận mình là phép thăm dò, dịch vụ ngoài sẽ gặp một đợt dồn tải mới. Thăm dò cũng phải có timeout, nằm trong deadline của thao tác và đi qua giới hạn đồng thời. Không giữ một request người dùng chờ hết thời gian mở mạch chỉ để được thăm dò.

### Chọn ranh giới mạch

Thông thường có thể phân vùng theo nhà cung cấp và nhóm endpoint có cùng đặc tính lỗi. Không gom một API thanh toán quan trọng và một API gợi ý độc lập vào cùng một mạch chỉ vì cùng hostname. Ngược lại, không tạo một mạch mới cho từng request hoặc từng ID tùy ý vì như vậy vừa mất lịch sử lỗi vừa làm số trạng thái tăng không kiểm soát.

Mạch trong một worker ASGI chỉ bảo vệ worker đó. Nếu có nhiều process, container hoặc máy, mỗi mạch độc lập có thể cùng thăm dò. Cần tính tổng mức thăm dò của toàn cụm hoặc dùng cơ chế phối hợp phù hợp; một biến Python không tự trở thành trạng thái dùng chung.

## 3. Phân loại lỗi trước khi thử lại và trước khi đếm lỗi mạch

Hai quyết định sau không nhất thiết dùng cùng một bộ phân loại:

1. Lỗi này có thể được thử lại an toàn với thao tác hiện tại không?
2. Lỗi này có phản ánh phụ thuộc đang mất khả năng phục vụ để tính vào mạch không?

| Tình huống | Quyết định cần cân nhắc |
| --- | --- |
| Lỗi kết nối tạm thời, một số phản hồi 502/503/504 | Có thể retry nếu thao tác an toàn, còn thời gian và còn ngân sách; thường là tín hiệu cho breaker |
| Timeout sau khi gửi yêu cầu ghi | Không suy ra thao tác chưa thực hiện; chỉ thử lại khi có giao thức chống trùng lặp hoặc cách xác minh kết quả |
| 400 do dữ liệu sai, 401/403 do quyền truy cập | Không lặp lại nguyên yêu cầu để mong tự hết lỗi; thường không nên tính như lỗi sẵn sàng của dịch vụ |
| 429 do hạn mức | Tôn trọng chính sách hạn mức và thời gian chờ; cân nhắc phân vùng theo tài khoản hoặc quota thay vì mở mạch toàn nhà cung cấp |
| Mạch đang mở, hàng đợi cục bộ đầy, người gọi hủy | Không gửi retry như thể vừa nhận một lỗi tạm thời từ bên ngoài; không ghi nhận thành một lần lỗi mạng mới |

Đây là khung phân loại, không phải cam kết rằng mọi API đều sử dụng mã trạng thái giống nhau. Cần đối chiếu hợp đồng của API và ý nghĩa nghiệp vụ của từng thao tác.

Với yêu cầu ghi, một **idempotency key** chỉ hữu ích khi nhà cung cấp thực sự hỗ trợ và quy định rõ thời hạn, phạm vi chống trùng, cách xử lý cùng khóa khác payload. Giữ cùng khóa và cùng nội dung cho các lần thử của cùng thao tác. Tự thêm một header tùy ý không tạo ra tính idempotent.

Ngoài tác dụng phụ, request body phải có khả năng phát lại. Một luồng tải tệp đã bị đọc hết không tự quay về đầu ở lần gửi sau. Không retry mù cả thao tác thanh toán hay tải dữ liệu chỉ vì đã có vòng lặp retry cho một lệnh đọc.

## 4. Deadline là ngân sách thời gian của toàn thao tác

Timeout cho một lần gọi và deadline của thao tác không giống nhau. Nếu đặt timeout 800 ms cho mỗi lần rồi thử ba lần, tổng thời gian còn có cả backoff, chờ kết nối, chờ semaphore và xử lý phản hồi. Nó không còn là thao tác giới hạn 800 ms.

Trong một process, dùng đồng hồ đơn điệu, chẳng hạn `time.monotonic()` hoặc `loop.time()`, để tính thời lượng. Đặt deadline một lần ở điểm bắt đầu thao tác:

```text
D = thời_điểm_bắt_đầu + ngân_sách_toàn_thao_tác
còn_lại = D - hiện_tại
khả_dụng_cho_IO = còn_lại - dự_phòng_trả_kết_quả
```

Trước mỗi lần thử:

```text
timeout_lần_này = min(timeout_tối_đa_một_lần, khả_dụng_cho_IO)
```

Không bắt đầu nếu phần thời gian này thấp hơn mức tối thiểu có ích cho một lần thử. Trước khi backoff, kiểm tra:

```text
thời_gian_chờ + thời_gian_tối_thiểu_một_lần_thử + dự_phòng
    <= D - hiện_tại
```

Sau khi chờ phải kiểm tra lại vì scheduler có thể đánh thức muộn hoặc request đã bị hủy. Không cấp lại toàn bộ ngân sách ban đầu ở mỗi vòng lặp hay khi gọi một hàm con.

Ví dụ thao tác còn 180 ms, cần giữ 50 ms để tạo phản hồi và cần ít nhất 80 ms cho một lần gọi. Nếu backoff đã là 70 ms thì cần `70 + 80 + 50 = 200 ms`. Hãy dừng ngay thay vì ngủ 70 ms rồi mới nhận ra không còn đủ thời gian.

### Những khoảng chờ dễ bị bỏ sót

- Chờ lấy kết nối từ pool và chờ được phép đi qua giới hạn đồng thời.
- DNS, kết nối, TLS, gửi body, đọc phản hồi và phân tích dữ liệu.
- Backoff, chờ theo `Retry-After` và thời gian lập lịch.
- Công việc ở các tầng trung gian hoặc API khác trong cùng request.

Một tùy chọn tên `timeout` của HTTP client có thể chỉ giới hạn từng giai đoạn hoặc khoảng không có dữ liệu, không nhất thiết là tổng thời gian của toàn bộ lần gọi. Cấu hình đúng các giai đoạn theo thư viện đang dùng và bổ sung ràng buộc tổng khi cần. Hủy ở phía ứng dụng cũng không chứng minh máy chủ ngoài đã hủy công việc.

Giá trị tuyệt đối của đồng hồ đơn điệu chỉ có nghĩa trong miền đồng hồ tương ứng. Không truyền thẳng `time.monotonic()` của máy A như một timestamp cho máy B. Qua ranh giới dịch vụ, dùng quy ước truyền ngân sách thời gian còn lại hoặc deadline đã thống nhất, xử lý độ trễ và sai lệch đồng hồ, rồi dựng giới hạn cục bộ một cách bảo thủ.

## 5. Ngân sách retry phải có cả giới hạn riêng và giới hạn chung

### Giới hạn trên mỗi thao tác

Quy định rõ `max_attempts` bao gồm lần đầu. `max_attempts = 3` nghĩa là tối đa một lần đầu và hai lần thử lại. Tránh một cấu hình tên `retries = 3` bị hiểu ở nơi này là ba lần tổng cộng, nơi khác là ba lần bổ sung.

Giới hạn riêng không đủ bảo vệ dịch vụ khi có nhiều thao tác cùng lỗi. Với 10.000 thao tác, cho mỗi thao tác thử lại hai lần vẫn có thể tạo 20.000 lần gọi bổ sung.

### Ngân sách dùng chung cho phụ thuộc

Có thể dùng một bucket hữu hạn, trong đó **chỉ các lần thử lại** tiêu tốn token. Lần đầu được kiểm soát bằng cơ chế hạn tốc và giới hạn đồng thời riêng. Bucket phải sống qua nhiều thao tác, không được tạo lại đầy token bên trong mỗi request.

Một chính sách minh họa cấp tối đa một lượng token ban đầu `B₀`, sau đó bổ sung theo tỷ lệ `r` của số thao tác logic gốc hợp lệ `L`. Nếu không có nguồn cấp token khác:

```text
số retry R <= B₀ + r × L
số lần gửi vật lý A <= L + B₀ + r × L
```

Ví dụ `L = 1.000`, `r = 0,1`, `B₀ = 20` thì có tối đa 120 retry và 1.120 lần gửi, nếu mọi thao tác đều có lần đầu. Bucket hữu hạn có thể khiến số retry thực tế ít hơn trần này. Không dùng chính số lần retry làm nguồn cấp token mới vì sẽ tạo vòng tự nuôi tải.

Đây là chính sách minh họa, không phải tỷ lệ khuyến nghị cho mọi hệ thống. Một bucket nạp theo thời gian cũng có thể phù hợp, nhưng phải đặt tốc độ và dung lượng theo năng lực phụ thuộc. Khi có nhiều worker, tổng burst ban đầu có thể thành `số_worker × B₀`; cần tính trên toàn cụm, không chỉ một process.

Ngân sách dùng chung còn cần công bằng: một tenant lỗi liên tục không nên hút hết khả năng phục hồi của tenant khác. Có thể kết hợp trần chung với hạn mức riêng theo nhóm ổn định, tránh khóa có độ phân mảnh vô hạn.

### Khi hết ngân sách thì dừng, không xếp hàng vô hạn

Hết token retry thường có nghĩa trả lỗi có kiểm soát hoặc dùng fallback đã được chấp nhận, không phải chờ token vô hạn trong request. Một tác vụ nền được xếp lịch lại cũng là tải thử lại về mặt hệ thống: cần tính số lần, tuổi tác vụ và hạn mức riêng, tránh chuyển một vòng lặp nóng từ HTTP sang hàng đợi.

## 6. Backoff, jitter và `Retry-After`

Backoff tăng khoảng nghỉ giữa các lần thử, chẳng hạn tăng theo cấp số nhân rồi chặn ở một trần. **Jitter** làm lệch thời điểm thử lại giữa các client để giảm khả năng tất cả cùng thức dậy. Một cách đơn giản là lấy ngẫu nhiên đều trong khoảng từ 0 đến trần backoff của lần đó.

Backoff chỉ dàn tải theo thời gian, không giới hạn tổng số lần gửi. Jitter cũng không thay thế ngân sách retry, circuit breaker hoặc giới hạn đồng thời.

Nếu API cung cấp `Retry-After` hợp lệ và hợp đồng yêu cầu tôn trọng nó, coi thời gian này là thời gian chờ tối thiểu. Sau khi chuyển nó về một khoảng thời gian cục bộ không âm, có thể dùng:

```text
chờ = max(backoff_có_jitter, Retry-After)
```

Nếu khoảng chờ không vừa deadline thì bỏ lần thử lại, không rút ngắn lời yêu cầu chờ của dịch vụ chỉ để vừa deadline. Giá trị HTTP dạng ngày cần xử lý theo đồng hồ lịch rồi chuyển thành thời lượng; mọi phép đo ngân sách tiếp theo vẫn nên dựa trên đồng hồ đơn điệu. Không tạo hàng nghìn tác vụ ngủ dài khi máy chủ yêu cầu chờ lâu.

## 7. Thứ tự phối hợp cho một đường gọi

Một luồng quyết định hữu ích là:

1. Xác định thao tác có được phép phát lại hay không và thiết lập deadline từ đầu.
2. Kiểm tra deadline trước mỗi lần thử; khi có chờ pool hoặc semaphore cũng phải giới hạn thời gian chờ.
3. Xin phép circuit breaker. Mạch mở thì kết thúc tại chỗ.
4. Nếu đây là retry, lấy token từ ngân sách dùng chung. Không có token thì không gửi.
5. Thực hiện đúng một lần gọi vật lý với timeout nằm trong phần ngân sách còn lại.
6. Ghi nhận kết quả đủ điều kiện vào breaker, phân loại có thể thử lại và giữ nguyên nguyên nhân gốc.
7. Nếu còn số lần thử, mạch chưa mở và còn thời gian cho khoảng chờ lẫn lần thử tiếp theo, backoff rồi quay lại bước 2.

Trong triển khai đồng thời, “xin phép mạch” có thể trả về một vé thăm dò. Nếu sau đó không lấy được token, hết deadline hoặc bị hủy trước khi gửi, phải trả vé mà không ghi nhận một lỗi dịch vụ giả. Các quyền cho phép gửi và token cần có ngữ nghĩa cấp phát, hoàn trả rõ ràng. Không giữ semaphore trong suốt thời gian backoff vì sẽ chiếm chỗ của các thao tác hữu ích khác.

Ở đây breaker quan sát từng lần thử vật lý đủ điều kiện. Nếu chỉ báo một lỗi sau khi đã retry hết, mạch có thể bỏ sót một lượng lớn lần gửi thất bại. Có thư viện chọn quan sát thao tác logic; khi dùng cách đó phải hiểu tác động đến ngưỡng và đo riêng số lần gửi vật lý, không trộn hai loại mẫu.

## 8. Ví dụ hoàn chỉnh: mô phỏng Python không có kết nối mạng

Ví dụ sau chỉ dành cho một thao tác đọc an toàn. Nó dùng đồng hồ giả, transport theo kịch bản và bucket token không tự nạp lại. Đây là **mô hình tuần tự để thấy thứ tự quyết định**, không phải circuit breaker có thể mang nguyên xi vào ứng dụng nhiều thread hoặc coroutine.

**Kịch bản đầu-cuối:** Một lệnh CLI cần đọc trạng thái đơn hàng từ nhà cung cấp giả lập. Ca A có deadline tuyệt đối 650 ms tính từ đồng hồ giả ở 0, một token retry và chuỗi phản hồi `503 sau 100 ms → 200 sau 100 ms`; đầu ra cần là phản hồi 200 sau đúng hai lần gửi, không gia hạn deadline. Ghép khối định nghĩa bên dưới và các ca A–C theo thứ tự thành một tệp Python; mọi đầu vào đều nằm trong bộ nhớ, đầu ra được xác nhận bằng `assert`, không cần SDK, khóa bí mật hay mạng.

- Breaker mở sau hai lỗi phụ thuộc liên tiếp đủ điều kiện; một phản hồi 2xx đặt lại bộ đếm.
- Mô hình chỉ tính timeout giả và 502/503/504 là lỗi phụ thuộc. Các phản hồi khác kết thúc ngay; chúng không được ghi nhận là thành công hay thất bại của mạch.
- Sau thời gian nghỉ, trạng thái nửa mở cho phép một lần gọi trong luồng tuần tự. Không có cơ chế cấp vé thăm dò đồng thời.
- Đơn vị thời gian là **mili giây**, dùng số nguyên để dễ tự đối chiếu. Trong mã thật cần thống nhất đơn vị với HTTP client.
- Hàm jitter được tiêm vào; ví dụ dùng nửa trần để có kết quả xác định, không phải jitter ngẫu nhiên cho production.

```python
from collections import deque
from dataclasses import dataclass


class CallTimeout(Exception):
    pass


class CircuitOpen(Exception):
    pass


class DeadlineExceeded(Exception):
    pass


class RetryBudgetExhausted(Exception):
    pass


class AttemptsExhausted(Exception):
    pass


class ResponseError(Exception):
    pass


@dataclass
class FakeClock:
    now_ms: int = 0

    def sleep(self, delay_ms):
        assert delay_ms >= 0
        self.now_ms += delay_ms


@dataclass(frozen=True)
class Step:
    elapsed_ms: int
    status: int
    retry_after_ms: int = 0


class MockTransport:
    def __init__(self, clock, steps):
        self.clock = clock
        self.steps = deque(steps)
        self.sent = 0

    def read_once(self, timeout_ms):
        step = self.steps.popleft()
        self.sent += 1
        self.clock.sleep(min(step.elapsed_ms, timeout_ms))
        if step.elapsed_ms > timeout_ms:
            raise CallTimeout("Lần gọi giả vượt timeout")
        return step


@dataclass
class RetryBudget:
    tokens: int

    def take(self):
        if self.tokens <= 0:
            return False
        self.tokens -= 1
        return True


@dataclass
class SequentialCircuit:
    threshold: int = 2
    cooldown_ms: int = 3000
    state: str = "CLOSED"
    failures: int = 0
    open_until_ms: int = 0

    def before_attempt(self, now_ms):
        if self.state == "OPEN":
            if now_ms < self.open_until_ms:
                raise CircuitOpen("Chặn tại chỗ, không gửi ra ngoài")
            self.state = "HALF_OPEN"

    def success(self):
        self.state = "CLOSED"
        self.failures = 0

    def failure(self, now_ms):
        self.failures += 1
        if self.state == "HALF_OPEN" or self.failures >= self.threshold:
            self.state = "OPEN"
            self.open_until_ms = now_ms + self.cooldown_ms


def read_with_policy(
    clock,
    transport,
    circuit,
    retry_budget,
    deadline_ms,
    *,
    max_attempts=3,
    per_attempt_ms=200,
    reserve_ms=50,
    min_attempt_ms=50,
    jitter=lambda cap_ms: cap_ms // 2,
):
    if max_attempts < 1 or per_attempt_ms < min_attempt_ms:
        raise ValueError("Cấu hình số lần thử hoặc timeout không hợp lệ")
    if min_attempt_ms <= 0 or reserve_ms < 0:
        raise ValueError("Cấu hình thời gian không hợp lệ")

    for attempt in range(1, max_attempts + 1):
        available = deadline_ms - clock.now_ms - reserve_ms
        timeout_ms = min(per_attempt_ms, available)
        if timeout_ms < min_attempt_ms:
            raise DeadlineExceeded("Không đủ thời gian cho một lần gọi")

        circuit.before_attempt(clock.now_ms)
        if attempt > 1 and not retry_budget.take():
            raise RetryBudgetExhausted("Không gửi retry khi hết token")

        retry_after_ms = 0
        try:
            response = transport.read_once(timeout_ms)
        except CallTimeout as exc:
            circuit.failure(clock.now_ms)
            last_error = exc
        else:
            if 200 <= response.status < 300:
                circuit.success()
                return response
            if response.status not in {502, 503, 504}:
                raise ResponseError(f"Không thử lại HTTP {response.status}")
            circuit.failure(clock.now_ms)
            retry_after_ms = max(0, response.retry_after_ms)
            last_error = ResponseError(f"HTTP {response.status}")

        if circuit.state == "OPEN":
            raise CircuitOpen("Lỗi vừa xảy ra đã mở mạch") from last_error
        if attempt == max_attempts:
            raise AttemptsExhausted("Đã hết số lần thử") from last_error

        cap_ms = min(200, 50 * 2 ** (attempt - 1))
        jitter_ms = jitter(cap_ms)
        if not 0 <= jitter_ms <= cap_ms:
            raise ValueError("Jitter phải nằm trong khoảng đã quy định")
        delay_ms = max(jitter_ms, retry_after_ms)
        remaining = deadline_ms - clock.now_ms - reserve_ms
        if delay_ms + min_attempt_ms > remaining:
            raise DeadlineExceeded("Không đủ thời gian để chờ và thử tiếp") from last_error
        clock.sleep(delay_ms)
```

Vòng lặp không bắt `Exception` chung để retry mọi thứ. Lỗi lập trình, dữ liệu kịch bản giả không đủ hoặc một phản hồi không thuộc nhóm thử lại sẽ thoát ra thay vì âm thầm phát thêm lần gọi.

Mạch và ngân sách được truyền vào từ bên ngoài hàm. Trong ứng dụng thật, chúng thường là các đối tượng có vòng đời theo ứng dụng/phụ thuộc, không được tạo mới bên trong mỗi lần gọi hàm. Mô phỏng không có IO ngoài lệnh giả nên timeout tổng của `read_once` được thực thi đúng bằng đồng hồ giả. Không suy ra rằng timeout của một HTTP client bất kỳ cũng có ngữ nghĩa tổng như vậy.

### Ca A: Một lỗi tạm thời rồi thành công

```python
clock = FakeClock()
transport = MockTransport(clock, [Step(100, 503), Step(100, 200)])
circuit = SequentialCircuit()
budget = RetryBudget(tokens=1)

result = read_with_policy(
    clock, transport, circuit, budget, deadline_ms=650
)

assert result.status == 200
assert transport.sent == 2
assert budget.tokens == 0
assert clock.now_ms == 225  # 100 ms + 25 ms chờ + 100 ms
assert circuit.state == "CLOSED"
```

Lần đầu không tiêu token retry. Lần thứ hai dùng một token. Deadline không bị đặt lại; ứng dụng còn 425 ms tính đến deadline sau khi có kết quả, trong đó đã dự kiến giữ ít nhất 50 ms cho phần trả kết quả.

### Ca B: Mạch mở trước khi hết giới hạn ba lần

```python
clock = FakeClock()
transport = MockTransport(
    clock, [Step(100, 503), Step(100, 503), Step(100, 200)]
)
circuit = SequentialCircuit()
budget = RetryBudget(tokens=5)

try:
    read_with_policy(clock, transport, circuit, budget, deadline_ms=1000)
except CircuitOpen:
    pass
else:
    raise AssertionError("Lẽ ra phải mở mạch")

assert transport.sent == 2
assert len(transport.steps) == 1  # Kết quả 200 giả chưa từng được gửi lấy
assert circuit.state == "OPEN"
assert budget.tokens == 4

try:
    read_with_policy(
        clock, transport, circuit, budget,
        deadline_ms=clock.now_ms + 1000,
    )
except CircuitOpen:
    pass
else:
    raise AssertionError("Mạch mở phải chặn lần gọi mới")

assert transport.sent == 2
assert budget.tokens == 4
```

Giới hạn ba lần không bắt buộc phải dùng hết. Lần gọi mới vẫn bị chặn dù nó có deadline mới và token còn nhiều. Thời gian nghỉ của breaker không được biến thành một khoảng ngủ trong request này.

### Ca C: Còn số lần và token nhưng không còn đủ deadline

```python
clock = FakeClock()
transport = MockTransport(clock, [Step(180, 503), Step(10, 200)])
circuit = SequentialCircuit()
budget = RetryBudget(tokens=5)

try:
    read_with_policy(clock, transport, circuit, budget, deadline_ms=250)
except DeadlineExceeded:
    pass
else:
    raise AssertionError("Không đủ ngân sách cho retry")

assert transport.sent == 1
assert clock.now_ms == 180  # Không ngủ thêm 25 ms một cách vô ích
assert budget.tokens == 5
assert circuit.state == "CLOSED"
```

Sau lỗi đầu tiên, còn `250 - 180 - 50 = 20 ms` cho cả chờ lẫn IO. Chỉ riêng backoff xác định đã là 25 ms, chưa tính tối thiểu 50 ms cho lần gọi. Vòng lặp dừng mà không chờ, không tiêu token và không nhận thêm lỗi giả cho breaker.

### Phân tích lựa chọn thiết kế

1. **Tiêm đồng hồ, transport và jitter:** kiểm tra được thời điểm dừng chính xác mà không ngủ thật hay gây tải lên nhà cung cấp. Jitter xác định chỉ phục vụ fixture; triển khai thật cần phân tán thời điểm giữa các client.
2. **Truyền mạch và bucket từ ngoài vào:** giữ được lịch sử lỗi và số token qua nhiều thao tác. Tạo lại chúng trong mỗi request sẽ vô hiệu hóa cả hai lớp bảo vệ.
3. **Đo lần gửi tại transport:** `sent` chỉ tăng khi thực sự gọi mock. Ca B chứng minh lần bị mạch chặn không phải lỗi mạng mới, còn ca C chứng minh hết deadline không tiêu token của một retry chưa gửi.
4. **Chừa thời gian trả kết quả, không ép dùng hết số lần:** ca A hoàn thành, ca B dừng vì mạch mở, ca C dừng vì thời gian. Ba đầu ra này đều đúng dù `max_attempts` chưa chắc đã dùng hết.

**Giới hạn và ngoại lệ:** Ca C là nhánh thiếu thời gian dù vẫn còn token. Với bucket rỗng sau lỗi đầu, mô hình có thể chờ backoff rồi mới phát hiện hết token ở đầu vòng kế tiếp; nó không gửi thêm nhưng chưa tối ưu thời gian dừng. Với yêu cầu ghi không có bảo đảm chống trùng, không áp dụng vòng retry đọc này. Cấp vé thăm dò nguyên tử, hủy, pool và phối hợp nhiều worker là trách nhiệm bổ sung của bản triển khai thật, không được ngầm coi các fixture tuần tự là đã kiểm thử đồng thời.

## 9. Khi đưa vào ứng dụng Python thực tế

### Đồng bộ và bất đồng bộ

Trong ứng dụng đồng bộ, HTTP call và chờ đều phải có giới hạn. Trong ứng dụng ASGI, dùng client bất đồng bộ và cơ chế chờ bất đồng bộ; không gọi `time.sleep()` trên event loop. Với CLI, người dùng ngắt lệnh thì dừng việc chờ/thử lại. Với request web bị hủy, truyền tín hiệu hủy xuống các tác vụ con thay vì tiếp tục retry ở nền ngoài ý muốn.

Tín hiệu hủy không phải bằng chứng phụ thuộc đang hỏng. Không bắt rồi nuốt hủy để chạy vòng lặp tiếp. Việc gọi đã gửi có thể vẫn hoàn thành ở máy chủ ngoài, vì vậy đường ghi vẫn cần giao thức chống trùng ngay cả khi client hỗ trợ hủy.

### Giới hạn đồng thời, hàng đợi và fallback

Circuit breaker không chặn được mọi tác hại của một dịch vụ chậm: trước khi đủ mẫu lỗi để mở, rất nhiều lời gọi có thể đã nằm chờ. Kết hợp nó với giới hạn số lần gọi đang chạy và hàng đợi hữu hạn. Thời gian chờ được cấp chỗ cũng nằm trong deadline.

Fallback cần có ý nghĩa nghiệp vụ rõ: dữ liệu cache được phép cũ bao lâu, có phải đánh dấu là dữ liệu cũ, hoặc nên trả lỗi tạm thời để người gọi quyết định. Không biến lỗi thanh toán thành kết quả “thành công” chỉ để che sự cố. Một nhà cung cấp dự phòng cũng có thể bị quá tải nếu mọi request lỗi đều dồn sang đó; áp dụng ngân sách và giới hạn riêng cho đường dự phòng.

### Theo dõi tín hiệu nào?

Tách ít nhất các số đo sau theo phụ thuộc và nhóm thao tác ổn định:

- Số thao tác logic, số lần gửi vật lý, số retry và số thao tác được cứu thành công nhờ retry.
- Thời gian toàn thao tác và thời gian từng lần gọi; tách thời gian backoff, chờ chỗ và IO khi có thể.
- Số lần bị chặn bởi breaker, số lần hết deadline, hết token, hết số lần thử và bị hủy.
- Thay đổi trạng thái mạch, lượng thăm dò và kết quả thăm dò.

Tỷ số `số lần gửi vật lý / số thao tác logic` giúp phát hiện khuếch đại, nhưng phải thống nhất mẫu số và khoảng đo. Khi nhiều thao tác bị chặn trước khi gửi, tỷ số có thể nhỏ hơn 1. Không cộng các lần chặn cục bộ vào số lần gửi ra mạng hoặc số lỗi phản hồi từ nhà cung cấp.

Ghi log có mã tương quan, số thứ tự lần thử và lý do dừng, nhưng không ghi token xác thực hay payload nhạy cảm. Giữ nguyên nguyên nhân lỗi cuối cùng cùng lý do chính sách dừng để phân biệt “API liên tục trả 503” với “ứng dụng không còn đủ deadline để thử thêm”. Tránh dùng ID request hay ID khách hàng làm nhãn metric gây bùng nổ số chuỗi thời gian.

## 10. Ma trận kiểm thử thiết kế

Thử bằng transport giả và đồng hồ giả trước khi đưa chính sách vào đường gọi thật:

| Tình huống giả lập | Điều phải xác nhận |
| --- | --- |
| Một lỗi tạm thời rồi thành công | Đúng số lần gửi, tiêu đúng token, deadline không được gia hạn |
| Mạch mở trước khi gửi | Không có kết nối mới, không tiêu token retry, không tăng số lỗi mạng |
| Lỗi liên tiếp đủ ngưỡng | Mạch mở, không cố dùng hết `max_attempts` |
| Hết thời gian nghỉ | Chỉ lượng thăm dò cho phép được gửi; thành công hoặc lỗi đổi trạng thái đúng |
| Nhiều người gọi cùng bước vào nửa mở | Số thăm dò đang chạy không vượt giới hạn đã đặt |
| Bucket rỗng | Lần đầu vẫn chịu các giới hạn khác; không có lần gửi retry khi không có token |
| Backoff hoặc `Retry-After` quá dài | Dừng trước khi chờ nếu không còn đủ ngân sách cho lần thử tiếp theo |
| Hết deadline trong lúc chờ pool hoặc semaphore | Không gửi muộn sau khi đã hết thời gian |
| Hủy thao tác | Không tiếp tục vòng retry, trả lại quyền thăm dò nếu chưa gửi, không ghi lỗi dịch vụ giả |
| Yêu cầu ghi có kết quả không rõ | Không phát lại khi chưa có bảo đảm chống trùng hoặc quy trình đối soát |
| SDK có retry ngầm | Tổng số lần gửi vật lý vẫn nằm trong trần đã thiết kế |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Mỗi lần bị `CircuitOpen` lại chờ rồi gửi tiếp trong cùng request | Nhầm mở mạch với một lỗi cần retry; giữ tài nguyên và dồn tải khi hết thời gian nghỉ | Kết thúc tại chỗ hoặc dùng fallback được chấp thuận; để cơ chế thăm dò giới hạn quyết định phục hồi, không ngủ hết cooldown trong request |
| Dịch vụ và SDK đều đặt ba lần thử nhưng chỉ đo ba lần ở tầng trên | Retry lồng nhau có thể tạo chín lần gửi; metric thao tác logic che mất khuếch đại | Chọn một tầng retry, tắt retry ngầm ở tầng khác nếu có thể; đếm lần gửi tại transport và kiểm chứng trần vật lý |
| Tạo `RetryBudget(tokens=20)` và breaker mới trong mỗi request | Mọi request lại có đầy token và mất lịch sử lỗi, nên không có giới hạn chung thực sự | Quản lý vòng đời theo phụ thuộc trong ứng dụng; cấp token nguyên tử và tính tổng burst qua các process |
| Đặt lại deadline ở đầu mỗi vòng hoặc chỉ đặt timeout đọc | Backoff, chờ pool và nhiều lần gọi vượt thời gian thao tác mà người dùng chấp nhận | Tạo deadline một lần, trừ mọi khoảng chờ và phần dự phòng; kiểm tra lại ngay trước khi gửi |
| Retry mọi exception và mọi phản hồi 4xx | Lỗi lập trình hoặc dữ liệu sai không tự hết; kết quả ghi chưa rõ có thể bị thực hiện trùng | Tách bộ phân loại retry và breaker; cho lỗi không hợp lệ thoát, chỉ phát lại ghi theo hợp đồng chống trùng đã xác minh |
| Thấy `Retry-After` dài thì cắt xuống cho vừa deadline | Gửi sớm hơn thời gian dịch vụ yêu cầu sẽ làm sự cố hạn mức nặng thêm | Dùng khoảng chờ tối thiểu hợp lệ; nếu chờ cộng lần thử tối thiểu không vừa deadline thì dừng trước khi ngủ |
| Mọi coroutine đều thăm dò khi hết cooldown | Kiểm tra trạng thái và cấp quyền không nguyên tử gây một đợt gọi đồng loạt | Cấp số vé HALF_OPEN hữu hạn bằng cơ chế đồng bộ; trả vé khi hủy trước gửi và không ghi thêm lỗi phụ thuộc giả |

## Bài thực hành

1. **Đếm khuếch đại tải:** Có 120 thao tác đọc logic trong một đợt giả lập. Tầng dịch vụ và SDK đều tối đa ba lần thử, bao gồm lần đầu; mọi lần đều lỗi, chưa áp dụng breaker và bỏ qua giới hạn thời gian để tính trần đếm. Tính số lần gửi vật lý tối đa. Sau đó tắt retry SDK, dùng `B₀ = 6`, `r = 0,1`, bucket đủ dung lượng giữ token được cấp và mỗi thao tác vẫn tối đa ba lần. Tính trần retry, trần gửi mới và giải thích vì sao đây không phải dự báo thông lượng.
2. **Dừng vì token hay deadline:** Dùng mô hình tuần tự với đồng hồ ở 0, deadline 650 ms, dự phòng 50 ms, lần thử tối thiểu 50 ms, timeout một lần 200 ms, tối đa ba lần và ngưỡng mạch hai lỗi. Phản hồi đầu là 503 sau 100 ms, phản hồi tiếp theo trong fixture là 200 sau 100 ms, jitter lần đầu 25 ms. Xét riêng (a) bucket 0 token, không có `Retry-After`; (b) bucket 1 token, phản hồi đầu có `retry_after_ms=600`. Với mỗi nhánh, nêu lỗi dừng, số lần gửi, thời gian dừng và token còn lại theo đúng mã mẫu.
3. **Biên mở lại và thăm dò:** Khởi tạo `SequentialCircuit(state="OPEN", failures=2, open_until_ms=300, cooldown_ms=3000)`, đồng hồ 299 ms, bucket 1 token, transport có `Step(40, 200)`. Gọi với deadline bằng thời điểm bắt đầu cộng 650 ms và giữ các cấu hình khác ở mặc định. Nêu kết quả ngay tại 299 ms, rồi đặt đồng hồ 300 ms và gọi mới. Lặp lại nhánh tại 300 ms trên bộ fixture độc lập, thay phản hồi bằng `Step(40, 503)`. Yêu cầu bảng số lần gửi, thời điểm kết thúc, trạng thái, `open_until_ms` khi mạch mở và token sau từng nhánh.
4. **Thiết kế bảo vệ toàn cụm:** Một hệ thống giả lập có bốn worker; mỗi worker được cấp ban đầu năm token, và toàn cụm chỉ được cấp thêm `r = 0,1` token cho mỗi thao tác logic gốc hợp lệ. Một đợt có 1.000 thao tác đọc, mỗi thao tác tối đa ba lần, nguồn giả luôn trả 503; không có nguồn nạp khác. Tính trần retry và lần gửi toàn cụm. Đề xuất nơi sở hữu retry, cách phối hợp token và vé thăm dò, cùng ba tiêu chí nghiệm thu bằng mock để không vượt trần, không gửi quá deadline, không tạo bão thăm dò. Không gửi tải tới nhà cung cấp thật.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. Khi hai tầng đều dùng hết ba lần, có tối đa `120 × 3 × 3 = 1.080` lần gửi. Khi chỉ còn một tầng retry, `R <= 6 + 0,1 × 120 = 18`, nên `A <= 120 + 18 = 138` nếu mọi thao tác có lần đầu. Trần riêng cho phép tối đa 240 retry nhưng trần chung 18 chặt hơn. Đây là trần đếm; tốc độ thực tế còn chịu backoff, timeout, breaker và giới hạn đồng thời.
2. (a) Lần đầu vẫn gửi và lỗi sau 100 ms. Mã chờ 25 ms rồi kiểm tra token trước lần thử thứ hai, nên trả `RetryBudgetExhausted` tại 125 ms, chỉ gửi một lần và còn 0 token. Kiểm tra token sớm hơn có thể tiết kiệm khoảng ngủ này, nhưng khi đồng thời vẫn phải cấp token nguyên tử khi chấp nhận retry. (b) Sau lần đầu còn `650 - 100 - 50 = 500 ms` cho chờ và IO; cần `600 + 50 = 650 ms`, nên trả `DeadlineExceeded` ngay tại 100 ms, gửi một lần và còn 1 token. Không rút ngắn thời gian chờ của dịch vụ để cố gửi.
3. Bảng kết quả; số lần gửi là tổng trên fixture của nhánh tương ứng:

   | Nhánh | Kết quả | Số lần gửi | Kết thúc | Trạng thái | `open_until_ms` khi OPEN | Token còn |
   | --- | --- | --- | --- | --- | --- | --- |
   | Gọi tại 299 ms | `CircuitOpen` | 0 | 299 ms | OPEN | 300 | 1 |
   | Gọi mới tại 300 ms, nhận 200 | Trả phản hồi 200 | 1 | 340 ms | CLOSED | Không áp dụng | 1 |
   | Fixture lỗi độc lập tại 300 ms | `CircuitOpen` | 1 | 340 ms | OPEN | 3340 | 1 |

   Thăm dò thành công đặt `failures=0`; giá trị `open_until_ms` cũ không còn dùng để chặn khi CLOSED. Thăm dò lỗi mở lại ngay đến `340 + 3000 = 3340 ms`, không bắt buộc dùng hết ba lần thử. Không nhánh nào tiêu token vì mỗi lần gửi ở đây là lần đầu của thao tác mới.
4. Tổng burst là `4 × 5 = 20`, nên `R <= 20 + 0,1 × 1000 = 120`, `A <= 1120` nếu mỗi thao tác có lần đầu. Breaker có thể làm số gửi thấp hơn; trần không phải số gửi chắc chắn. Chỉ tầng gọi phụ thuộc sở hữu retry; SDK không retry độc lập. Có thể cấp token tại bộ điều phối nguyên tử hoặc chia hạn mức hữu hạn cho worker, nhưng chỉ cấp theo thao tác gốc đúng một lần và không cộng thêm nguồn nạp ngoài đề. Vé HALF_OPEN cũng phải có giới hạn toàn cụm hoặc phân bổ tổng rõ ràng. Ba tiêu chí: mock đếm không quá 120 retry/1.120 lần gửi; khi không đủ thời gian cho chờ và lần thử tối thiểu thì không ngủ/gửi tiếp; khi nhiều người gọi cùng hết cooldown, số thăm dò đang chạy không vượt số vé được cấu hình và hủy trước gửi hoàn trả vé, không tính lỗi mạng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mạch đang CLOSED không bảo đảm dịch vụ ngoài không bị quá tải?
2. Một phản hồi 400 do payload sai có nhất thiết phải vừa retry vừa làm tăng bộ đếm lỗi mạch không?
3. Jitter thay thế được ngân sách retry không? Vì sao?
4. Vì sao timeout của yêu cầu ghi không chứng minh rằng có thể gửi lại an toàn?
5. Có thể truyền trực tiếp giá trị tuyệt đối của `time.monotonic()` giữa hai máy để làm deadline không?
6. Khi nhiều thao tác bị mạch chặn, tỷ số lần gửi vật lý trên thao tác logic nhỏ hơn 1 có phải lỗi đo không? Cần tách số đo nào?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. CLOSED cho phép gửi và cần tín hiệu lỗi để chuyển trạng thái, nên nhiều lời gọi có thể đã chạy trước khi đủ mẫu. Cần thêm hạn tốc, giới hạn đồng thời và hàng đợi hữu hạn; breaker không giới hạn mọi lưu lượng bình thường.
2. Không. Payload sai thường không được sửa bằng việc gửi lại nguyên yêu cầu, cũng không phản ánh mất khả năng phục vụ của phụ thuộc. Hai quyết định retry và ghi lỗi mạch cần được phân loại riêng theo hợp đồng API.
3. Không. Jitter chỉ phân tán thời điểm gửi; nếu mọi thao tác vẫn có nhiều lần thử thì tổng lượng gửi vẫn lớn. Token chung mới đặt trần retry theo chính sách cấp phát đã chọn.
4. Máy chủ có thể đã thực hiện thao tác nhưng phản hồi về trễ hoặc thất lạc. Cần chống trùng do nhà cung cấp hỗ trợ hoặc quy trình xác minh kết quả; hủy client không hoàn tác tác dụng phụ ở máy chủ.
5. Không, các miền đồng hồ đơn điệu không có mốc gốc chung được bảo đảm. Truyền ngân sách còn lại hoặc quy ước deadline liên dịch vụ đã thống nhất rồi dựng giới hạn cục bộ bảo thủ, có tính độ trễ và sai lệch phù hợp.
6. Không nhất thiết: thao tác bị chặn vẫn nằm trong mẫu số nhưng không tạo lần gửi. Tách thao tác logic, gửi vật lý, retry, chặn cục bộ và lỗi phản hồi phụ thuộc; không tính một lần chặn thành lỗi mạng mới.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định một tầng chịu trách nhiệm retry; kiểm chứng SDK không tự nhân số lần gửi ngoài trần.
- [ ] Ghi rõ `max_attempts` bao gồm lần đầu và xác nhận bằng số đếm tại transport giả.
- [ ] Chỉ retry thao tác an toàn để phát lại; kiểm tra hợp đồng chống trùng và khả năng phát lại body nếu là yêu cầu ghi.
- [ ] Deadline được tạo một lần; timeout, chờ pool, semaphore, backoff và phần dự phòng đều nằm trong ngân sách đó.
- [ ] Chặn lần thử mới khi không còn đủ thời gian tối thiểu và kiểm tra lại sau mỗi lần chờ.
- [ ] Bucket sống qua nhiều thao tác, cấp phát nguyên tử và có trần tổng qua mọi worker; retry không tự cấp token mới.
- [ ] Mạch mở không gửi, không tiêu token retry và không làm tăng lỗi phản hồi phụ thuộc trong số đo.
- [ ] HALF_OPEN giới hạn số thăm dò đồng thời; hủy trước gửi hoàn trả vé mà không ghi lỗi phụ thuộc giả.
- [ ] `Retry-After` hợp lệ được giữ như thời gian chờ tối thiểu; không vừa deadline thì dừng trước khi ngủ.
- [ ] Fixture bao phủ thành công sau retry, mở mạch, hết token, thiếu deadline, thăm dò thành công/lỗi và phản hồi không retry.
- [ ] Tín hiệu hủy dừng vòng retry; không giữ semaphore khi backoff và không nuốt lỗi lập trình bằng `except Exception` để gửi lại.
- [ ] Metric tách logic/vật lý/chặn/thăm dò, log giữ lý do dừng và nguyên nhân gốc nhưng không chứa bí mật hay nhãn ID vô hạn.

## Tổng kết

**Retry chỉ có ích khi thao tác được phép phát lại và còn đủ ngân sách; mở mạch có ích khi cần ngừng gửi để bảo vệ phụ thuộc và ứng dụng.** Deadline giới hạn thời gian, token giới hạn tải thử lại, breaker phản ứng theo sức khỏe dịch vụ. Không cơ chế nào thay thế hoàn toàn hai cơ chế còn lại.

## Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): Tra mục 9.2.2 về tính idempotent và mục 10.2.3 về `Retry-After` để phân biệt an toàn phát lại với thời gian được phép chờ.
- [AWS Builders' Library — Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/): Tra khuếch đại do retry nhiều tầng, ngân sách token, timeout, backoff và phân tán thời điểm retry.
- [Microsoft Azure Architecture Center — Circuit Breaker pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker): Tra trạng thái CLOSED, OPEN, HALF_OPEN và cách phối hợp circuit breaker với retry thay vì coi chúng là một cơ chế.
- [Python — time.monotonic](https://docs.python.org/3/library/time.html#time.monotonic): Tra đặc tính đồng hồ đơn điệu và ý nghĩa mốc tham chiếu để tính thời lượng cục bộ.
