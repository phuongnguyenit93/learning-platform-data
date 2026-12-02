# Lỗi tạm thời, phục hồi, thử lại có giới hạn và tránh khuếch đại tải

Một dịch vụ đôi khi thất bại ở lần gọi đầu tiên nhưng có thể hoạt động bình thường ngay sau đó: kết nối mạng chập chờn, máy chủ đang khởi động lại, hàng đợi tạm đầy hoặc cơ sở dữ liệu vừa chuyển sang nút dự phòng. Trong các trường hợp ấy, **thử lại (retry)** có thể cải thiện xác suất hoàn thành công việc. Tuy nhiên, nếu hàng nghìn khách hàng cùng thử lại khi máy chủ đang quá tải, lượng yêu cầu bổ sung có thể làm sự cố kéo dài hoặc lan sang dịch vụ khác.

Bài học này thuộc chương **Hiệu năng và tin cậy** trong nền tảng **COMPUTER_SCIENCE_FUNDAMENTALS**. Nó kết nối các kiến thức về thuật toán, hệ điều hành, mạng, cơ sở dữ liệu và cách chương trình thực thi: từ việc phân loại lỗi, quản lý thời gian và tài nguyên, đến thiết kế một chính sách phục hồi giữ được cả tính đúng đắn lẫn độ ổn định của toàn hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt lỗi tạm thời với lỗi kéo dài, lỗi vĩnh viễn và trường hợp chưa biết kết quả của thao tác.
2. Giải thích tại sao timeout, retry, backoff và jitter phải được thiết kế cùng nhau.
3. Đặt giới hạn cho số lần thử, tổng thời gian và lượng tài nguyên tiêu thụ.
4. Nhận biết nguy cơ thực hiện trùng thao tác ghi, đặc biệt khi yêu cầu đầu tiên đã thành công nhưng phản hồi bị mất.
5. Tính gần đúng mức tải tăng thêm do retry và giải thích vòng lặp quá tải tự khuếch đại.
6. Kết hợp retry với cơ chế phục hồi, giới hạn đồng thời, ngắt mạch và giám sát.

## 2. Hiểu đúng bản chất lỗi tạm thời

**Lỗi tạm thời (transient failure)** là sự cố mà nguyên nhân có thể biến mất trong một khoảng thời gian ngắn, nên cùng một yêu cầu có khả năng thành công ở lần thực hiện sau. Ví dụ:

- Gói tin hoặc kết nối TCP bị gián đoạn trong thời gian ngắn.
- Dịch vụ trả HTTP 503 khi đang khởi động lại hoặc tạm thời thiếu năng lực xử lý.
- Hệ thống trả HTTP 429 do giới hạn tốc độ; yêu cầu có thể thành công sau khoảng chờ do máy chủ quy định.
- Giao dịch cơ sở dữ liệu gặp deadlock và bị hủy; trong một số điều kiện, thực hiện lại **toàn bộ giao dịch** có thể thành công.
- Nút chính của cơ sở dữ liệu gặp sự cố, nút dự phòng đang tiếp quản.

Ngược lại, dữ liệu đầu vào sai, tài khoản thiếu quyền, truy vấn không hợp lệ hoặc lỗi lập trình lặp lại với cùng điều kiện thường **không** được khắc phục bằng việc gửi lại ngay yêu cầu đó.

| Tình huống | Nhận định ban đầu | Hướng xử lý hợp lý |
|---|---|---|
| Mất kết nối, timeout ở thao tác đọc | Có thể tạm thời; chưa biết chắc máy chủ đã xử lý hay chưa | Có thể retry nếu thao tác an toàn và còn ngân sách |
| HTTP 408, 502, 503, 504 | Thường có khả năng phục hồi, phụ thuộc hợp đồng API | Retry có giới hạn và chờ giãn cách |
| HTTP 429 | Máy chủ đang chủ động hạn chế lưu lượng | Tôn trọng Retry-After, hạn chế tốc độ gửi yêu cầu |
| HTTP 400, 401, 403 | Đầu vào hoặc quyền truy cập chưa hợp lệ | Sửa nguyên nhân; không retry mù quáng |
| HTTP 404 | Tài nguyên không có theo trạng thái hiện tại | Thường dừng; chỉ chờ/thử lại nếu API có quy ước đồng bộ bất đồng bộ rõ ràng |
| HTTP 409 | Xung đột trạng thái hoặc phiên bản | Đọc lại trạng thái, giải quyết xung đột theo nghiệp vụ |
| HTTP 500 | Có thể là lỗi máy chủ kéo dài hoặc tạm thời | Chỉ retry khi hợp đồng và quan sát thực tế cho thấy phù hợp |
| Timeout khi tạo đơn hàng hoặc thanh toán | **Không biết thao tác đã hoàn tất hay chưa** | Tra cứu kết quả hoặc dùng khóa chống trùng trước khi thử lại |

Mã trạng thái HTTP chỉ là tín hiệu. Cùng một mã có thể mang ý nghĩa khác nhau giữa các API; chính sách retry phải dựa vào **ngữ nghĩa thao tác và hợp đồng của dịch vụ**.

### Timeout không đồng nghĩa với thất bại nghiệp vụ

Giả sử ứng dụng gửi yêu cầu tạo đơn hàng:

1. Máy chủ nhận yêu cầu và ghi đơn hàng thành công vào cơ sở dữ liệu.
2. Phản hồi trên đường về bị mất.
3. Ứng dụng hết thời gian chờ và nhìn thấy timeout.

Từ phía ứng dụng, kết quả là **không xác định**. Nếu gửi lại một yêu cầu tạo đơn mới mà không có cơ chế chống trùng, hệ thống có thể tạo hai đơn. Đây là nguyên nhân retry phải được thiết kế cùng với **tính lũy đẳng (idempotency)** và cách xác nhận kết quả.

## 3. Phục hồi không chỉ là gửi lại yêu cầu

**Phục hồi (recovery)** là đưa tác vụ hoặc dịch vụ trở lại trạng thái hoạt động hợp lệ sau sự cố. Retry chỉ là một kỹ thuật trong số đó:

- **Khôi phục kết nối:** tạo kết nối mới sau khi kết nối cũ bị hỏng, nhưng tránh tạo vô hạn.
- **Chuyển sang bản sao dự phòng:** chỉ thực hiện khi phát hiện lỗi và có cơ chế xác định nút phục vụ hợp lệ.
- **Làm lại giao dịch:** nếu cơ sở dữ liệu hủy một giao dịch do xung đột tạm thời, cần chạy lại giao dịch từ đầu; không chỉ gửi lại một câu lệnh đã phụ thuộc vào trạng thái cũ.
- **Tiếp tục từ checkpoint:** công việc dài lưu tiến độ để có thể khởi động lại từ bước đã xác nhận an toàn.
- **Phục vụ kết quả dự phòng:** đọc dữ liệu đệm còn chấp nhận được, hoặc tạm tắt chức năng phụ khi một phụ thuộc gặp lỗi.
- **Trả lỗi rõ ràng:** khi không thể phục hồi trong ngân sách, kết thúc sớm, giải phóng tài nguyên và cho bên gọi cơ hội xử lý.

Ví dụ: thao tác xem danh mục sản phẩm có thể dùng dữ liệu cache cũ trong thời gian ngắn khi nguồn chính tạm lỗi, nếu yêu cầu nghiệp vụ cho phép. Đối với số dư tài khoản, việc hiển thị dữ liệu cũ như dữ liệu hiện tại có thể gây hiểu nhầm nghiêm trọng; cách phục hồi phải tuân theo tính nhất quán và độ mới được yêu cầu.

## 4. Thiết kế chính sách retry có giới hạn

Một retry an toàn cần trả lời ít nhất năm câu hỏi: **khi nào được retry, retry tối đa bao nhiêu lần, chờ bao lâu, còn bao nhiêu thời gian, và thao tác có thể bị thực hiện trùng hay không?**

### 4.1. Chỉ retry lỗi có khả năng phục hồi

Trước khi thử lại, phân loại kết quả thành:

- **Thành công:** trả ngay kết quả, không thử thêm.
- **Không nên thử lại:** trả lỗi cho bên gọi, chẳng hạn dữ liệu sai hoặc thiếu quyền.
- **Có thể thử lại:** lỗi mạng ngắn hạn hoặc trạng thái retryable đã được API quy định.
- **Chưa rõ kết quả:** cần xem xét idempotency, tra cứu trạng thái hoặc cơ chế đối soát.

Đối với yêu cầu ghi, phân loại lỗi thôi chưa đủ: phải chứng minh rằng thực hiện lại không gây tác dụng phụ sai.

### 4.2. Giới hạn số lần và ngân sách thời gian

Phân biệt **số lần thử tối đa (max attempts)** với **số lần retry**: tối đa ba lần thử nghĩa là một lần đầu cộng nhiều nhất hai lần retry.

Sử dụng đồng thời:

| Giới hạn | Mục đích | Ví dụ minh họa |
|---|---|---|
| Số lần thử | Tránh vòng lặp vô hạn | Tối đa 3 attempts |
| Timeout cho từng lần thử | Ngăn một lần gọi treo quá lâu | 350 ms/lần |
| Deadline toàn tác vụ | Không kéo dài quá khả năng chờ của người dùng | 1,2 giây tổng cộng |
| Thời gian chờ giữa các lần | Cho phụ thuộc thời gian phục hồi | Backoff có jitter |
| Ngân sách retry của dịch vụ | Ngăn lưu lượng retry chiếm hết tài nguyên | Chỉ cho phép một phần lưu lượng là retry |

Các số trên chỉ là ví dụ. Cần lựa chọn dựa trên độ trễ quan sát được, mục tiêu thời gian phản hồi, hợp đồng API và chi phí từng thao tác.

**Deadline** là thời điểm kết thúc tuyệt đối của toàn bộ tác vụ. Nếu người dùng chỉ chờ được 1,2 giây, việc thực hiện ba lần gọi 1 giây rồi chờ thêm giữa các lần sẽ không phù hợp. Trước mỗi lần gọi phải tính thời gian còn lại; khi không đủ thời gian cho lần tiếp theo thì dừng. Khi yêu cầu cha đã hủy, các yêu cầu con cũng nên được hủy để tránh tiếp tục chiếm tài nguyên vô ích.

### 4.3. Exponential backoff và jitter

Nếu các lần retry diễn ra liên tiếp không nghỉ, chúng có thể đánh vào dịch vụ đúng lúc dịch vụ còn yếu. **Exponential backoff** tăng thời gian chờ dự kiến giữa các lần, ví dụ lấy mốc 100 ms rồi nhân đôi sau mỗi lần thất bại, với trần 2.000 ms.

Một công thức thông dụng cho thời gian chờ tối đa trước retry thứ k là:

\[
B_k = \min(B_{\max},\ B_0 \times 2^{k-1}),\qquad k=1,2,\ldots
\]

Với **full jitter**, thời gian chờ thực tế được chọn ngẫu nhiên đều:

\[
W_k \sim U(0,B_k)
\]

Nhờ jitter, các máy khách bị lỗi cùng lúc ít có khả năng thử lại đồng loạt ở một thời điểm. Ví dụ với mốc 100 ms và trần 2 giây, ba lần chờ đầu có khoảng lần lượt là 0–100 ms, 0–200 ms và 0–400 ms. Backoff không đảm bảo một dịch vụ sẽ phục hồi, nhưng giúp phân tán tải và tạo khoảng nghỉ.

Khi dịch vụ trả **Retry-After** (thường gặp với 429 hoặc 503), máy khách phải diễn giải khoảng đợi theo hợp đồng HTTP/API, không gửi lại sớm hơn chỉ dẫn hợp lệ nếu còn muốn retry. Giá trị này có thể là số giây hoặc ngày giờ HTTP; nếu thời gian đợi vượt deadline, nên kết thúc hoặc lên lịch lại ở cấp tác vụ phù hợp. Không để một header không hợp lệ hoặc quá lớn tạo ra thời gian chờ không kiểm soát.

### 4.4. Quy trình ra quyết định

~~~mermaid
flowchart TD
    A["Gửi yêu cầu với timeout"] --> B{"Kết quả?"}
    B -->|Thành công| C["Trả kết quả"]
    B -->|Lỗi không retryable| D["Trả lỗi hoặc xử lý nghiệp vụ"]
    B -->|Có thể retry| E{"Thao tác retry có an toàn?"}
    E -->|Không| F["Tra cứu trạng thái / đối soát"]
    E -->|Có| G{"Còn attempts và deadline?"}
    G -->|Không| H["Dừng, giải phóng tài nguyên"]
    G -->|Có| I["Chờ backoff + jitter / Retry-After"]
    I --> A
~~~

Trong thực tế, điều kiện «an toàn» phải xét cả idempotency, tác động lên cơ sở dữ liệu và trạng thái yêu cầu đầu tiên.

### 4.5. Mã giả gần với Python: retry một thao tác đọc

Ví dụ dưới minh họa một hàm gọi **GET** bất đồng bộ. Hàm được truyền vào là một coroutine đọc dữ liệu; nó trả kết quả khi thành công, ném **TemporaryFailure** khi gặp trạng thái HTTP được phép retry, hoặc ném lỗi khác cho các lỗi cần dừng ngay. Đây là mẫu thuật toán để học các giới hạn, chưa bao gồm xử lý Retry-After, logging và ngắt mạch của một thư viện production.

~~~python
import asyncio
import random
import time


class TemporaryFailure(Exception):
    pass


async def get_with_retry(fetch_get, max_attempts=3, budget_seconds=1.2):
    if max_attempts < 1 or budget_seconds <= 0:
        raise ValueError("Ngân sách retry không hợp lệ")

    deadline = time.monotonic() + budget_seconds
    last_error = None

    for attempt in range(1, max_attempts + 1):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break

        try:
            # Giới hạn từng lần thử và không vượt thời gian còn lại.
            return await asyncio.wait_for(
                fetch_get(), timeout=min(0.35, remaining)
            )
        except (TemporaryFailure, TimeoutError, ConnectionError) as exc:
            last_error = exc

        if attempt == max_attempts:
            break

        # Full jitter; attempt=1 ứng với chờ tối đa 100 ms.
        max_delay = min(0.8, 0.1 * (2 ** (attempt - 1)))
        delay = random.uniform(0, max_delay)
        if delay >= deadline - time.monotonic():
            break

        await asyncio.sleep(delay)

    raise TimeoutError("Đã hết giới hạn thử lại hoặc deadline") from last_error
~~~

Điểm đáng chú ý:

- Chỉ ngoại lệ được phân loại tạm thời mới bị bắt để retry. Lỗi nghiệp vụ hoặc lỗi lập trình khác được trả về ngay.
- Đồng hồ đơn điệu (monotonic) giúp tính khoảng thời gian không bị ảnh hưởng bởi thay đổi giờ hệ thống.
- Số attempts và deadline đều hữu hạn; thời gian chờ luôn được kiểm tra so với thời gian còn lại.
- Trong hệ thống thực, hủy tác vụ phía máy khách không đảm bảo máy chủ chưa thực hiện thao tác. Vì thế mẫu chỉ dành cho GET hoặc thao tác có ngữ nghĩa retry an toàn.
- Khi tích hợp HTTP thật, cần chuyển các mã được hợp đồng cho phép thành TemporaryFailure; đồng thời tôn trọng Retry-After và chính sách hủy của thư viện mạng.

## 5. Tính lũy đẳng và vấn đề thực hiện trùng

Một phép toán **lũy đẳng** khi áp dụng nhiều lần cho cùng trạng thái đầu vào có hiệu ứng cuối tương đương một lần. Ví dụ, đặt trạng thái một cờ thành «đã đọc» có thể lũy đẳng; tăng bộ đếm thêm một đơn vị thường không lũy đẳng. HTTP GET được thiết kế là phương thức an toàn để đọc, PUT thường mang ngữ nghĩa lũy đẳng nếu triển khai đúng, còn POST có thể tạo tài nguyên hoặc phát sinh thanh toán mỗi lần gọi.

Không nên dựa hoàn toàn vào tên phương thức HTTP: một API GET nhưng âm thầm sửa dữ liệu là thiết kế có tác dụng phụ; một POST có khóa idempotency có thể hỗ trợ retry an toàn theo hợp đồng.

**Khóa idempotency** là một mã định danh ổn định cho cùng một thao tác nghiệp vụ, thường do máy khách tạo và gửi lại không đổi trong tất cả attempts. Máy chủ lưu trạng thái/đáp án của mã này để tránh thực hiện tác động nhiều lần.

Ví dụ luồng thanh toán:

1. Ứng dụng tạo khóa idempotency cho **một ý định thanh toán**.
2. Gửi POST thanh toán kèm khóa; máy chủ xử lý và lưu kết quả ràng buộc với khóa.
3. Ứng dụng gặp timeout; không biết giao dịch đầu tiên đã xong chưa.
4. Ứng dụng tra cứu trạng thái theo mã giao dịch hoặc gửi lại với **chính khóa cũ** nếu API hỗ trợ.
5. Máy chủ trả kết quả đã xử lý hoặc trạng thái đang xử lý, không khởi tạo giao dịch thanh toán thứ hai.

Thiết kế phía máy chủ phải giải quyết cả yêu cầu **đồng thời** mang cùng khóa, lưu kết quả một cách nguyên tử với tác động nghiệp vụ khi có thể, quy định thời gian lưu khóa và ngữ nghĩa khi payload khác nhau nhưng dùng chung khóa. Chỉ lưu khóa trong bộ nhớ một tiến trình có thể không đủ nếu nhiều bản sao dịch vụ cùng xử lý.

Đối với hàng đợi thông điệp, cơ chế giao ít nhất một lần (at-least-once delivery) có thể gửi một thông điệp nhiều lần. Consumer thường cần ghi nhận mã sự kiện đã xử lý, dùng ràng buộc duy nhất trong cơ sở dữ liệu hoặc tạo thao tác lũy đẳng. Không được tự mặc định «exactly once» chỉ vì phía gửi có retry.

## 6. Retry khuếch đại tải như thế nào?

### 6.1. Tải phát sinh ngay cả khi retry có ích

Giả sử một dịch vụ nhận **10.000 yêu cầu gốc mỗi giây**, mỗi attempt có xác suất lỗi tạm thời p = 0,2 và các lần thử độc lập với nhau. Cho phép nhiều nhất **3 attempts** (một lần đầu, hai lần retry).

Xác suất thành công trong tối đa 3 lần thử:

\[
P(\text{thành công})=1-p^3=1-0{,}2^3=99{,}2\%.
\]

Số attempts kỳ vọng trên mỗi yêu cầu gốc:

\[
E[A]=1+p+p^2=1+0{,}2+0{,}04=1{,}24.
\]

Vì vậy, tải kỳ vọng hướng đến dịch vụ phụ thuộc tăng từ 10.000 lên khoảng **12.400 attempts/giây**. Tỷ lệ thành công của người dùng tốt hơn nhưng dịch vụ phải xử lý thêm 24% lượt gọi. Nếu nó chỉ đủ sức xử lý 12.000 attempts/giây, retry có thể đẩy hệ thống vào quá tải.

Trường hợp xấu hơn, khi **mọi attempt đều thất bại**, mỗi yêu cầu gốc có thể tạo đủ 3 attempts: 10.000 yêu cầu gốc/giây tạo tới **30.000 attempts/giây** trong thời gian chính sách retry còn hoạt động. Đây là hệ số khuếch đại tải bằng 3. Con số này minh họa áp lực trung bình theo cửa sổ đủ dài; thời điểm tức thời còn phụ thuộc jitter, hàng đợi và các yêu cầu tồn đọng.

Với tối đa r lần retry, tức n = r + 1 attempts, khi mỗi attempt có xác suất lỗi độc lập p không đổi:

\[
P(\text{thành công})=1-p^n,\qquad
E[A]=\sum_{i=0}^{n-1}p^i.
\]

Các công thức là **mô hình lý tưởng**. Trong sự cố thực, các lỗi thường có tương quan: máy chủ quá tải sẽ khiến attempts tiếp theo cũng dễ thất bại hơn. Khi đó, công thức độc lập có thể đánh giá quá lạc quan lợi ích retry.

### 6.2. Vòng xoáy quá tải

~~~text
Năng lực xử lý giảm / lỗi tăng
             ↓
Nhiều yêu cầu bị timeout
             ↓
Máy khách tạo thêm retries
             ↓
CPU, kết nối, hàng đợi, DB chịu tải cao hơn
             ↓
Thời gian phản hồi tăng → thêm timeout
             ↺
~~~

Đây là **vòng phản hồi dương**: hành động cứu một yêu cầu riêng lẻ làm xác suất hỏng của các yêu cầu khác tăng lên. Retry vô hạn, retry quá sớm và timeout quá thấp đều khiến vòng xoáy mạnh hơn.

### 6.3. Retry ở nhiều tầng nhân với nhau

Giả sử dịch vụ A gọi B, B gọi C. Nếu **cả A và B đều được thử tối đa 3 attempts**, một yêu cầu từ A có thể dẫn đến **9 lời gọi C** trong trường hợp thất bại liên tiếp. Nếu thêm một tầng cũng retry ba lần, một yêu cầu gốc có thể gây **27 attempts** ở tầng sâu nhất.

Vì vậy, cần xác định **tầng sở hữu quyền retry** và truyền deadline xuyên suốt chuỗi lời gọi. Tầng có đủ ngữ cảnh về nghiệp vụ, tác động trùng và thời gian còn lại thường là nơi phù hợp để quyết định. Các tầng thấp có thể báo lỗi có cấu trúc để tầng sở hữu đưa ra lựa chọn. Tránh việc các thư viện HTTP, proxy, service mesh và mã ứng dụng âm thầm retry chồng lên nhau mà không có giới hạn chung.

## 7. Các cơ chế hỗ trợ tránh khuếch đại tải

Retry có giới hạn là cần thiết nhưng chưa đủ khi hệ thống đang chịu lỗi diện rộng.

| Cơ chế | Cách hoạt động | Lợi ích và lưu ý |
|---|---|---|
| Backoff + jitter | Giãn và phân tán các lần thử | Giảm retry đồng loạt, không tự tạo thêm năng lực xử lý |
| Retry budget | Chặn số attempts bổ sung theo cửa sổ thời gian hoặc token | Không để lưu lượng phục hồi lấn át yêu cầu mới |
| Rate limiting | Khống chế số lượt gọi mỗi đơn vị thời gian | Bảo vệ phụ thuộc; 429 thường là tín hiệu cần giảm tốc |
| Concurrency limit / bulkhead | Giới hạn số tác vụ đồng thời, tách tài nguyên giữa nhóm yêu cầu | Tránh một phụ thuộc lỗi chiếm hết luồng, kết nối và bộ nhớ |
| Circuit breaker | Tạm ngừng gửi yêu cầu khi lỗi vượt ngưỡng; thử thăm dò khi phục hồi | Giúp phụ thuộc có thời gian hồi phục, cần tránh đóng/mở quá nhạy |
| Load shedding | Từ chối sớm một phần tải khi hệ thống đã bão hòa | Giữ chất lượng cho phần yêu cầu còn phục vụ được |
| Cache / fallback | Cung cấp kết quả thay thế hoặc giảm chức năng có kiểm soát | Phải phù hợp yêu cầu về độ mới và tính đúng đắn |
| Queue có giới hạn | Tách tốc độ nhận việc khỏi tốc độ xử lý | Phải có sức chứa, hạn chờ và cơ chế xử lý trùng; không tích lũy vô hạn |

**Circuit breaker** thường có ba trạng thái:

- **Closed:** cho phép gọi bình thường và ghi nhận lỗi.
- **Open:** tạm từ chối lời gọi đến phụ thuộc lỗi, thường trả lỗi sớm hoặc sử dụng fallback.
- **Half-open:** cho phép một lượng nhỏ lời gọi thăm dò; nếu thành công ổn định thì đóng lại, nếu tiếp tục lỗi thì mở lại.

Circuit breaker không thay thế timeout, giới hạn đồng thời hay kiểm tra idempotency. Nếu hàng chục máy khách cùng chuyển về half-open một lúc, lượng lời gọi thăm dò vẫn có thể tăng đột biến; cần giới hạn và phân tán lượt thăm dò.

**Retry budget** có thể được thực hiện bằng bộ đếm hoặc token bucket: mỗi retry tiêu tốn một token, và token được cấp theo chính sách phụ thuộc vào số yêu cầu gốc hoặc năng lực hệ thống. Khi hết token, yêu cầu kết thúc theo chính sách lỗi thay vì tạo thêm tải. Với API có Retry-After, giới hạn phía máy khách phải tôn trọng tín hiệu giảm tốc này.

## 8. Tình huống thiết kế: dịch vụ đặt hàng

Một ứng dụng bán hàng có ba thao tác:

| Thao tác | Rủi ro | Chiến lược phù hợp |
|---|---|---|
| Đọc danh sách sản phẩm | Timeout hoặc 503 tạm thời | GET có timeout, retry giới hạn; cache dữ liệu nếu độ mới cho phép |
| Giữ chỗ tồn kho | Yêu cầu đầu đã được ghi nhưng phản hồi mất | Dùng mã giữ chỗ/khóa idempotency, kiểm tra trạng thái; giới hạn thời gian giữ chỗ |
| Thu tiền | Retry gây trừ tiền nhiều lần | Dùng khóa idempotency do cổng thanh toán hỗ trợ, tra cứu/đối soát; không tự động POST lại với khóa mới |

Giả sử bước đọc danh sách mất 200 ms ở lần đầu, tiếp đó nhận 503 và máy chủ yêu cầu đợi 600 ms. Nếu người dùng chỉ còn 300 ms trong deadline tổng, việc cố retry sau 600 ms sẽ vô ích cho yêu cầu hiện tại. Ứng dụng nên trả fallback hợp lệ hoặc báo lỗi rõ ràng, đồng thời ghi nhận việc hết ngân sách.

Nếu hệ thống trả 429, tăng số kết nối song song để «đẩy nhanh» sẽ làm sai mục đích giới hạn tốc độ. Cần giảm tốc độ phía khách, xét hàng đợi có kiểm soát nếu đây là công việc nền, và ưu tiên yêu cầu quan trọng theo chính sách công bằng.

## 9. Quan sát và kiểm thử chính sách phục hồi

Không thể kết luận retry có ích chỉ bằng việc thấy tỷ lệ lỗi cuối cùng giảm. Cần đo cả **giá phải trả để đạt kết quả ấy**:

- **Original request rate:** số yêu cầu nghiệp vụ gốc; tách riêng khỏi các attempts.
- **Attempts per original / retry rate:** số lượt gọi trung bình và tỷ lệ yêu cầu phải thử lại.
- **Success after retry:** tỷ lệ yêu cầu chỉ thành công nhờ retry, so với tổng số yêu cầu.
- **Retry exhausted / deadline exceeded:** số yêu cầu thất bại sau khi hết giới hạn.
- **Latency p50, p95, p99:** độ trễ đầu cuối, đặc biệt phân vị đuôi bị kéo dài do các lần chờ.
- **Saturation:** CPU, số kết nối đang dùng, số tác vụ đồng thời, chiều dài hàng đợi, tỷ lệ 429/503 tại phụ thuộc.
- **Duplicate effect / idempotency conflict:** phát hiện tác động nghiệp vụ bị lặp hoặc khóa trùng với payload khác.

Khi ghi log và trace, dùng một mã tương quan chung cho yêu cầu gốc và ghi thêm số thứ tự attempt. Nhờ đó có thể lần theo một yêu cầu tạo bao nhiêu lời gọi ở tầng sâu mà không đếm tất cả attempts thành người dùng mới.

Những tình huống nên được kiểm thử có chủ đích:

| Kịch bản tiêm lỗi | Kết quả mong đợi |
|---|---|
| GET lỗi mạng một lần, sau đó thành công | Thành công ở attempt sau; tổng attempts không vượt giới hạn |
| GET luôn trả 503 | Dừng khi hết attempts hoặc deadline; không chạy vô hạn |
| Dịch vụ trả 429 với Retry-After vượt deadline | Không retry quá sớm; trả trạng thái phù hợp hoặc lên lịch lại công việc nền |
| Phản hồi tạo đơn hàng bị mất sau khi DB đã commit | Không tạo đơn hàng thứ hai khi cùng khóa idempotency |
| Nhiều máy khách cùng gặp 503 | Retry được phân tán bởi jitter và nằm trong retry budget |
| A và B cùng có retry | Tổng số lời gọi tầng C không vượt ngân sách thiết kế |
| Người dùng hủy tác vụ | Không tiếp tục tạo các attempts không còn cần thiết |
| Dịch vụ phụ thuộc duy trì quá tải | Circuit breaker/giới hạn đồng thời/load shedding bảo vệ tài nguyên |

Đối với phép đo hiệu năng, cần so sánh cả khi **có retry** và **không retry**, ở tải thấp, tải gần bão hòa và khi phụ thuộc mất hoàn toàn. Chính sách mang lại lợi ích ở tải bình thường có thể gây hại khi tất cả attempts cùng thất bại.

## 10. Bài tập vận dụng

**Bài 1 — Tính tải.** Một API nhận 2.000 yêu cầu gốc/giây, xác suất lỗi ở mỗi attempt là 10%, độc lập và không đổi. Mỗi yêu cầu được thử tối đa 3 lần. Hãy tính tỷ lệ thành công và số attempts/giây kỳ vọng.

**Đáp án:** Tỷ lệ thành công là 1 − 0,1³ = **99,9%**; số attempts trung bình là 1 + 0,1 + 0,01 = 1,11; tải kỳ vọng bằng 2.000 × 1,11 = **2.220 attempts/giây**. Điều kiện độc lập hiếm khi đúng hoàn toàn khi quá tải.

**Bài 2 — Chọn cơ chế.** Một nhóm 500 tiến trình cùng thử lại chính xác sau 1 giây khi gặp 503. Cách giảm đỉnh lưu lượng là gì?

**Gợi ý đáp án:** Thêm jitter để thời điểm retry phân tán, tuân thủ Retry-After nếu có, giới hạn retry budget và số lời gọi đồng thời. Nếu phụ thuộc đang quá tải kéo dài, cân nhắc circuit breaker và từ chối sớm.

**Bài 3 — Phân biệt lỗi.** Khách hàng bấm thanh toán, phía máy khách timeout nhưng hệ thống thanh toán đã ghi giao dịch. Có nên gửi một POST mới với mã thanh toán mới?

**Đáp án:** Không. Trước hết tra cứu/đối soát kết quả hoặc thử lại bằng cùng khóa idempotency theo hợp đồng của cổng thanh toán. Mã mới có thể biểu thị một ý định thanh toán mới và gây trừ tiền lần nữa.

**Bài 4 — Lập ngân sách.** Một yêu cầu chỉ còn 150 ms trong deadline, trong khi máy chủ yêu cầu Retry-After 800 ms. Hãy quyết định cách xử lý.

**Đáp án:** Không tiếp tục retry trong yêu cầu hiện tại vì không đủ ngân sách; trả kết quả dự phòng được phép hoặc lỗi rõ ràng. Nếu nghiệp vụ cho phép xử lý bất đồng bộ, có thể lập lịch lại một công việc nền độc lập với yêu cầu đã kết thúc.

## 11. Ghi nhớ khi thiết kế hệ thống

Retry giúp hệ thống **chịu lỗi tạm thời** tốt hơn khi xác suất phục hồi đủ cao, thao tác có thể thực hiện lại an toàn và giới hạn được chi phí. Trước khi thêm một vòng retry, hãy xác định bản chất lỗi, tính đúng đắn khi thực hiện trùng, deadline đầu cuối và lượng tải tạo thêm. Với dịch vụ đang quá tải, giảm áp lực bằng backoff, jitter, retry budget, giới hạn đồng thời và từ chối sớm thường là điều kiện để cơ chế phục hồi thực sự có tác dụng.
