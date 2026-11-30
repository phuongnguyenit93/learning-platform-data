# Hàng đợi thông điệp và phân định ranh giới thông điệp

## 1. Vì sao cần hàng đợi thông điệp?

Các tiến trình thường cần trao đổi dữ liệu để phối hợp công việc. Một tiến trình có thể tạo yêu cầu, tiến trình khác xử lý yêu cầu đó rồi trả kết quả. Ví dụ, ứng dụng giao diện gửi công việc in tới dịch vụ in; dịch vụ nền nhận yêu cầu, xếp lịch và điều khiển máy in. Nếu hai tiến trình phải chạy đúng cùng thời điểm và gọi trực tiếp nhau, chúng sẽ phụ thuộc chặt vào vòng đời và trạng thái của nhau.

**Hàng đợi thông điệp (message queue)** là cơ chế giao tiếp cho phép một tiến trình gửi thông điệp vào hàng đợi và tiến trình khác lấy thông điệp ra để xử lý. Hàng đợi đóng vai trò vùng trung gian: bên gửi có thể hoàn tất thao tác gửi trước khi bên nhận xử lý xong, còn bên nhận lấy từng thông điệp khi sẵn sàng.

Một hàng đợi thông điệp thường cung cấp hai thao tác cơ bản:

- **Enqueue / send:** đưa một thông điệp vào cuối hoặc vị trí phù hợp trong hàng đợi theo chính sách của hệ thống.
- **Dequeue / receive:** lấy một thông điệp ra khỏi hàng đợi để xử lý; thao tác này thường loại thông điệp khỏi hàng đợi.

Điểm quan trọng là hàng đợi thông điệp giữ **ranh giới thông điệp**. Mỗi lần gửi tạo một đơn vị dữ liệu riêng; bên nhận lấy một thông điệp theo đơn vị đó. Cơ chế này khác với luồng byte (byte stream), nơi dữ liệu chỉ là chuỗi byte liên tục và ứng dụng phải tự xác định đâu là điểm bắt đầu, kết thúc của từng thông điệp.

Bài học tập trung vào hàng đợi thông điệp trong giao tiếp tiến trình (IPC), cách phân định ranh giới, thứ tự và ưu tiên, giới hạn hàng đợi, đồng bộ producer-consumer, API hệ điều hành và những nguyên tắc thiết kế thông điệp đáng tin cậy.

## 2. Hàng đợi thông điệp hoạt động như thế nào?

### 2.1. Mô hình producer-consumer

Một tiến trình **producer** tạo thông điệp và gửi vào hàng đợi. Một hoặc nhiều tiến trình **consumer** nhận thông điệp rồi xử lý.

    Producer A ----\
                    \
    Producer B ------> [ Message Queue ] ----> Consumer 1
                    /                    ----> Consumer 2
    Producer C ----/

Hàng đợi tách thời điểm tạo công việc khỏi thời điểm xử lý công việc. Producer không cần chờ consumer hoàn thành toàn bộ xử lý mới được tiếp tục, miễn là hàng đợi còn khả năng nhận thêm thông điệp.

Ví dụ, một dịch vụ nhận ảnh có thể đưa yêu cầu tạo thumbnail vào hàng đợi. Các worker lấy từng yêu cầu, tạo ảnh nhỏ rồi lưu kết quả. Nếu lượng yêu cầu tăng đột ngột, hàng đợi hấp thụ một phần tải trong khi worker xử lý dần.

### 2.2. Các bước gửi và nhận

Một vòng đời cơ bản:

1. Producer tạo payload và metadata cần thiết.
2. Producer gọi thao tác gửi; hệ điều hành hoặc message broker kiểm tra quyền và giới hạn hàng đợi.
3. Nếu hàng đợi còn chỗ, thông điệp được thêm vào; nếu đầy, thao tác có thể chặn hoặc trả lỗi tùy chế độ.
4. Consumer chờ hoặc kiểm tra hàng đợi.
5. Khi có thông điệp, consumer nhận một đơn vị dữ liệu cùng thông tin liên quan như độ dài hoặc mức ưu tiên.
6. Consumer xử lý thông điệp rồi có thể ghi kết quả hoặc gửi thông điệp phản hồi.

Trong IPC cục bộ, hàng đợi thường được quản lý bởi kernel. Trong kiến trúc dùng message broker, một dịch vụ trung gian quản lý hàng đợi và có thể cung cấp lưu trữ bền vững, xác nhận nhận, retry hoặc định tuyến. Hai mô hình có cùng ý tưởng giao tiếp bằng thông điệp nhưng khác nhau về phạm vi, độ bền và ngữ nghĩa giao nhận.

### 2.3. Hàng đợi là trung gian, không phải nơi xử lý nghiệp vụ

Việc enqueue thành công thường chỉ cho biết hệ thống đã chấp nhận thông điệp vào hàng đợi. Nó không tự chứng minh consumer đã nhận, xử lý hay lưu kết quả bền vững.

Tương tự, việc consumer dequeue thành công không có nghĩa nghiệp vụ đã hoàn tất. Consumer có thể bị dừng sau khi lấy thông điệp nhưng trước khi ghi kết quả. Vì vậy, các hệ thống cần phân biệt các mốc:

- Thông điệp đã được gửi.
- Thông điệp đã được hàng đợi chấp nhận.
- Consumer đã nhận thông điệp.
- Consumer đã xử lý thành công.
- Kết quả đã được lưu bền vững hoặc được xác nhận cho bên gửi.

Đối với hàng đợi IPC trong kernel, thao tác nhận thường lấy và loại thông điệp khỏi hàng đợi ngay. Nếu consumer chết sau khi nhận, thông điệp không tự động quay lại trừ khi ứng dụng tự thiết kế cơ chế lưu trạng thái hoặc dùng một hệ thống có acknowledgment/redelivery.

## 3. Ranh giới thông điệp và luồng byte

### 3.1. Message-oriented và stream-oriented

Hai kiểu giao tiếp phổ biến:

- **Message-oriented:** dữ liệu được truyền theo từng thông điệp độc lập; thao tác nhận trả về một thông điệp.
- **Stream-oriented:** dữ liệu là luồng byte liên tục; thao tác nhận có thể trả về một phần bất kỳ của luồng hiện có.

Bảng so sánh:

| Đặc điểm | Hàng đợi thông điệp | Luồng byte (pipe/TCP stream) |
|---|---|---|
| Đơn vị dữ liệu | Thông điệp riêng biệt | Chuỗi byte liên tục |
| Ranh giới | Được cơ chế hàng đợi giữ lại | Ứng dụng phải tự định nghĩa framing |
| Thao tác nhận | Lấy một thông điệp | Lấy tối đa số byte yêu cầu đang có |
| Nhiều lần gửi | Mỗi lần gửi tạo một thông điệp | Các lần gửi có thể được đọc gộp hoặc chia nhỏ |
| Kích thước | Thường có giới hạn tối đa mỗi thông điệp | Bị giới hạn bởi buffer, API và tài nguyên; có thể đọc theo từng đoạn |
| Mục tiêu thường gặp | Công việc, sự kiện, lệnh IPC | Truyền dữ liệu liên tục, file, giao tiếp TCP |

Ví dụ, producer gửi hai thông điệp `"START"` và `"STOP"` vào message queue. Consumer nhận lần lượt hai thông điệp riêng. Với TCP, nếu ứng dụng gọi `send()` hai lần với hai chuỗi đó, phía nhận có thể nhận thành `"STARTSTOP"`, `"STA"` rồi `"RTSTOP"`, hoặc một cách phân đoạn khác. TCP bảo toàn thứ tự byte, không bảo toàn ranh giới lần gửi.

### 3.2. Ranh giới được giữ không đồng nghĩa payload tự có cấu trúc

Message queue giữ ranh giới của đơn vị gửi, nhưng không tự hiểu các trường bên trong payload. Nếu một thông điệp chứa JSON, cấu trúc nhị phân hoặc nhiều trường, ứng dụng vẫn cần quy định schema và cách tuần tự hóa (serialization).

Ví dụ, một thông điệp có thể chứa:

```json
{
  "type": "thumbnail.create",
  "message_id": "msg-1024",
  "image_id": "img-42",
  "width": 320,
  "height": 240
}
```

Consumer nhận được một thông điệp nguyên vẹn theo ranh giới hàng đợi, nhưng vẫn phải phân tích payload, kiểm tra kiểu dữ liệu, trường bắt buộc, kích thước và phiên bản schema.

### 3.3. Framing trong stream và message boundary trong queue

Nếu dùng pipe hoặc TCP stream, ứng dụng có thể tạo framing bằng một trong các cách:

- Gắn trường độ dài ở đầu mỗi thông điệp.
- Dùng dấu phân cách và cơ chế escape.
- Dùng định dạng có cấu trúc với trường kết thúc.
- Đóng luồng khi toàn bộ nội dung kết thúc, nếu giao thức chỉ cần một phần dữ liệu.

Với message queue, ranh giới ở cấp queue đã có sẵn, nên consumer biết một lần nhận tương ứng với một message. Tuy nhiên, nếu payload lớn bị chia thành nhiều message, ứng dụng vẫn cần quy tắc ghép các phần, phát hiện phần thiếu và kiểm tra thứ tự.

### 3.4. Pipe có giữ ranh giới thông điệp không?

Pipe và FIFO truyền dữ liệu theo luồng byte. Một lần `write()` không tương đương một thông điệp mà một lần `read()` sẽ nhận lại đúng nguyên vẹn. POSIX có quy tắc `PIPE_BUF`: các lần ghi không vượt quá PIPE_BUF được bảo đảm không bị xen kẽ với dữ liệu từ writer khác trong một số điều kiện, nhưng điều đó không biến pipe thành message queue và không bảo đảm một lần read tương ứng một lần write.

Nếu cần nhiều writer gửi các bản ghi qua pipe, ứng dụng vẫn phải thiết kế framing và xử lý việc đọc thiếu hoặc đọc gộp. Đây là khác biệt quan trọng giữa tính nguyên tử của lần ghi và việc bảo toàn ranh giới thông điệp.

## 4. Thứ tự và ưu tiên của thông điệp

### 4.1. FIFO

Một hàng đợi FIFO (First In, First Out) xử lý thông điệp theo thứ tự chúng được đưa vào hàng đợi: thông điệp đến trước được lấy trước.

FIFO phù hợp với các công việc cần giữ thứ tự tiếp nhận, chẳng hạn xử lý các bước tuần tự của một tác vụ hoặc các bản ghi trong một luồng sự kiện.

Tuy nhiên, khi có nhiều producer đồng thời, “đến trước” thường được xác định theo thứ tự hệ thống thực sự chấp nhận enqueue, không nhất thiết theo thời điểm producer bắt đầu tạo thông điệp. Hai tiến trình có đồng hồ khác nhau không thể dùng timestamp cục bộ để khẳng định thứ tự toàn cục nếu không có cơ chế bổ sung.

### 4.2. Ưu tiên

Một số hàng đợi hỗ trợ mức ưu tiên (priority). Consumer có thể nhận thông điệp ưu tiên cao trước thông điệp ưu tiên thấp, kể cả khi thông điệp ưu tiên cao được gửi sau.

Ví dụ:

| Thông điệp | Thời điểm gửi | Priority |
|---|---:|---:|
| Job A | 10:00:00 | 1 |
| Job B | 10:00:01 | 5 |
| Job C | 10:00:02 | 2 |

Nếu hệ thống ưu tiên số lớn hơn, thứ tự nhận có thể là B, C, A thay vì A, B, C. Quy tắc cụ thể phụ thuộc API. Trong POSIX message queue, mức ưu tiên cao hơn được nhận trước; các thông điệp cùng mức ưu tiên được nhận theo thứ tự FIFO.

### 4.3. Starvation

Nếu thông điệp ưu tiên cao liên tục được gửi, thông điệp ưu tiên thấp có thể chờ rất lâu hoặc không được xử lý. Hiện tượng này gọi là **starvation**.

Một số cách giảm nguy cơ:

- Giới hạn số mức ưu tiên.
- Dành tài nguyên hoặc worker cho nhóm ưu tiên thấp.
- Dùng aging để tăng ưu tiên theo thời gian chờ nếu hệ thống hỗ trợ.
- Theo dõi tuổi thông điệp và cảnh báo khi vượt ngưỡng.
- Thiết kế chính sách ưu tiên theo SLA, tránh đánh dấu mọi việc là ưu tiên cao.

Ưu tiên giúp xử lý công việc quan trọng trước, nhưng cần cân bằng công bằng và độ trễ của các nhóm khác.

### 4.4. Thứ tự giữa nhiều consumer

Nếu nhiều consumer cùng nhận từ một queue, mỗi thông điệp thường chỉ được một consumer lấy. Tuy nhiên, thứ tự bắt đầu xử lý và thứ tự hoàn tất có thể khác nhau. Consumer A có thể nhận message đầu tiên nhưng xử lý lâu; consumer B nhận message tiếp theo và hoàn tất trước.

Vì vậy, FIFO ở tầng queue không tự bảo đảm thứ tự hoàn tất nghiệp vụ. Nếu thứ tự xử lý quan trọng, có thể cần một consumer tuần tự, phân vùng theo khóa, số thứ tự phiên bản hoặc cơ chế tuần tự hóa riêng.

## 5. Giới hạn hàng đợi và backpressure

### 5.1. Vì sao hàng đợi cần giới hạn?

Bộ nhớ là tài nguyên hữu hạn. Nếu producer tạo thông điệp nhanh hơn consumer xử lý trong thời gian dài, hàng đợi sẽ tăng kích thước cho đến khi hệ thống cạn bộ nhớ hoặc từ chối yêu cầu.

Hàng đợi thường giới hạn:

- Số thông điệp tối đa.
- Kích thước tối đa của mỗi thông điệp.
- Tổng lượng dữ liệu hoặc dung lượng bộ nhớ được phép dùng.
- Số producer/consumer hoặc quyền truy cập, tùy cơ chế.

Giới hạn giúp hệ thống có hành vi rõ ràng khi quá tải và tránh một producer chiếm toàn bộ tài nguyên.

### 5.2. Hàng đợi đầy: block hoặc báo lỗi

Khi queue đầy, thao tác send có thể:

- **Blocking:** chờ cho tới khi consumer lấy bớt thông điệp và có chỗ trống.
- **Non-blocking:** trả về ngay với lỗi như `EAGAIN` để producer tự quyết định thử lại, bỏ hoặc ghi nhận thất bại.
- **Timeout-based:** chờ trong thời gian giới hạn rồi trả lỗi nếu vẫn không có chỗ, nếu API hỗ trợ.

Blocking tạo backpressure tự nhiên nhưng có thể làm luồng gửi bị treo lâu. Non-blocking giúp luồng chủ động hơn nhưng cần chính sách retry và giới hạn tốc độ.

### 5.3. Backpressure

**Backpressure** là cách hệ thống làm chậm hoặc giới hạn producer khi consumer không theo kịp. Hàng đợi hữu hạn là một cơ chế backpressure cơ bản: khi queue đầy, producer phải chờ hoặc nhận lỗi.

Một hệ thống xử lý tải tốt có thể kết hợp:

- Giới hạn kích thước queue.
- Giới hạn số thông điệp producer gửi mỗi giây.
- Giới hạn số tác vụ đang chạy đồng thời.
- Từ chối sớm công việc vượt khả năng phục vụ.
- Gộp hoặc loại bỏ sự kiện có thể thay thế, nếu nghiệp vụ cho phép.
- Tăng số consumer khi tài nguyên còn đủ.

Không nên chỉ tăng queue vô hạn để che giấu việc consumer xử lý chậm. Hàng đợi quá lớn làm tăng độ trễ chờ và khiến hệ thống giữ nhiều công việc cũ hơn khả năng xử lý.

### 5.4. Đo sức khỏe hàng đợi

Các chỉ số hữu ích gồm:

| Chỉ số | Ý nghĩa |
|---|---|
| Queue depth | Số thông điệp đang chờ |
| Oldest message age | Tuổi của thông điệp chờ lâu nhất |
| Enqueue rate | Tốc độ producer gửi |
| Dequeue/consume rate | Tốc độ consumer nhận và xử lý |
| Queue full / send failures | Số lần gửi bị chặn hoặc thất bại do đầy |
| Processing latency | Thời gian từ lúc nhận tới lúc xử lý xong |
| Retry / redelivery count | Số lần thử lại hoặc giao lại |

Queue depth thấp chưa chắc queue khỏe nếu consumer bị treo và producer cũng ngừng gửi. Tuổi thông điệp, tốc độ vào/ra và tỷ lệ lỗi giúp đánh giá đầy đủ hơn.

## 6. Đồng bộ giữa producer và consumer

### 6.1. Blocking receive

Consumer có thể gọi thao tác nhận dạng blocking. Nếu queue đang rỗng, consumer ngủ hoặc chờ trong kernel cho đến khi có thông điệp hoặc xảy ra điều kiện kết thúc. Cách này tiết kiệm CPU hơn vòng lặp polling liên tục.

### 6.2. Non-blocking receive

Với chế độ non-blocking, thao tác receive trả về ngay nếu queue rỗng, thường bằng lỗi `EAGAIN` trong POSIX message queue. Consumer có thể kết hợp event loop, chờ sự kiện hoặc lịch kiểm tra. Polling liên tục không có backoff có thể tiêu thụ CPU đáng kể.

### 6.3. Nhiều consumer và cạnh tranh nhận

Khi nhiều consumer chờ cùng một queue, hệ điều hành hoặc broker điều phối để một message không bị hai consumer nhận đồng thời theo ngữ nghĩa queue thông thường. Tuy nhiên, cách đánh thức consumer, tính công bằng và thứ tự được chọn phụ thuộc implementation.

Nếu consumer nhận message rồi bị crash, queue IPC đơn giản thường không biết rằng xử lý nghiệp vụ chưa hoàn tất. Với hệ thống cần giao lại, cần acknowledgment và cơ chế lưu trạng thái hoặc broker hỗ trợ redelivery.

### 6.4. Race condition và đồng bộ payload

Hàng đợi bảo vệ thao tác enqueue/dequeue theo API, nhưng không tự bảo vệ mọi tài nguyên mà payload tham chiếu tới. Ví dụ, message chỉ chứa con trỏ tới vùng nhớ dùng chung; nếu producer giải phóng vùng nhớ trước khi consumer dùng, consumer có thể truy cập vùng nhớ không còn hợp lệ.

Với IPC giữa các tiến trình, không thể gửi con trỏ ảo của tiến trình này rồi mong tiến trình khác dereference cùng địa chỉ. Hai tiến trình có không gian địa chỉ riêng. Payload nên chứa dữ liệu tự mô tả hoặc handle/offset hợp lệ trong một vùng nhớ chia sẻ được thiết lập riêng.

## 7. Các API hàng đợi thông điệp phổ biến

### 7.1. POSIX message queues

POSIX message queue cung cấp API tên như:

- `mq_open()`: mở hoặc tạo hàng đợi.
- `mq_send()`: gửi một thông điệp.
- `mq_receive()`: nhận một thông điệp.
- `mq_getattr()` và `mq_setattr()`: đọc hoặc thay đổi một số thuộc tính.
- `mq_notify()`: đăng ký thông báo khi có thông điệp theo điều kiện của API.
- `mq_close()`: đóng descriptor trong tiến trình.
- `mq_unlink()`: gỡ tên hàng đợi để không còn tiến trình mới mở bằng tên đó; đối tượng được giải phóng khi không còn tham chiếu theo quy tắc hệ thống.

Thông báo của `mq_notify()` trong POSIX có tính chất một lần (one-shot): sau khi thông báo được gửi, đăng ký bị gỡ và ứng dụng cần đăng ký lại nếu muốn nhận thông báo tiếp theo. Cơ chế này được thiết kế để báo khi message đến một queue đang rỗng trong điều kiện không có tiến trình đang bị chặn chờ `mq_receive()`. Nếu consumer đã chờ trực tiếp trên queue, message có thể được giao cho consumer đó thay vì phát notification. Vì vậy, notification không thay thế việc kiểm tra và rút hết message đang chờ. Consumer cần phối hợp đăng ký lại với thao tác drain queue theo trình tự an toàn, thường là đăng ký trước rồi đọc không blocking cho tới khi queue rỗng, để tránh race giữa thời điểm kiểm tra và lúc message mới đến.

Tên POSIX message queue thường bắt đầu bằng dấu `/`, ví dụ `/worker_jobs`. Hàng đợi có quyền truy cập và thuộc tính như số message tối đa, kích thước message tối đa. Trên Linux, hàng đợi POSIX thường được quản lý trong kernel và có thể quan sát qua giao diện hệ thống tương ứng.

POSIX message queue lưu message theo ranh giới; `mq_receive()` lấy một message. Bộ đệm nhận phải đủ lớn theo yêu cầu `mq_msgsize` của queue; nếu nhỏ hơn kích thước tối đa cho phép, thao tác có thể thất bại với `EMSGSIZE`. Message có priority; mức cao được nhận trước, và cùng mức ưu tiên thì FIFO.

### 7.2. Ví dụ POSIX: producer gửi message

Ví dụ sau minh họa một producer tạo queue nếu chưa có và gửi một message. Chương trình thực tế cần xử lý trường hợp queue đã tồn tại, thuộc tính hiện có khác mong muốn và lỗi quyền truy cập.

```c
#include <mqueue.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>

int main(void) {
    struct mq_attr attr = {
        .mq_flags = 0,
        .mq_maxmsg = 10,
        .mq_msgsize = 256,
        .mq_curmsgs = 0
    };

    mqd_t q = mq_open("/worker_jobs",
                      O_CREAT | O_WRONLY,
                      0600,
                      &attr);
    if (q == (mqd_t)-1) {
        perror("mq_open");
        return 1;
    }

    const char message[] = "thumbnail.create:img-42";
    if (mq_send(q, message, sizeof(message), 2) == -1) {
        perror("mq_send");
        mq_close(q);
        return 1;
    }

    mq_close(q);
    return 0;
}
```

Tham số cuối của `mq_send()` là priority. Trong ví dụ, message được gửi với priority 2. `sizeof(message)` bao gồm byte kết thúc chuỗi NUL, nên consumer có thể sử dụng payload như chuỗi C sau khi kiểm tra dữ liệu nhận.

### 7.3. Ví dụ POSIX: consumer nhận message

```c
#include <mqueue.h>
#include <fcntl.h>
#include <stdio.h>
#include <sys/types.h>
#include <stdlib.h>
#include <errno.h>

int main(void) {
    mqd_t q = mq_open("/worker_jobs", O_RDONLY);
    if (q == (mqd_t)-1) {
        perror("mq_open");
        return 1;
    }

    struct mq_attr attr;
    if (mq_getattr(q, &attr) == -1) {
        perror("mq_getattr");
        mq_close(q);
        return 1;
    }

    char *buffer = malloc((size_t)attr.mq_msgsize + 1);
    if (buffer == NULL) {
        perror("malloc");
        mq_close(q);
        return 1;
    }

    unsigned int priority;
    ssize_t n = mq_receive(q, buffer, (size_t)attr.mq_msgsize,
                           &priority);
    if (n == -1) {
        perror("mq_receive");
        free(buffer);
        mq_close(q);
        return 1;
    }

    buffer[n] = '\0';
    printf("priority=%u message=%s\n", priority, buffer);

    free(buffer);
    mq_close(q);
    return 0;
}
```

Ví dụ này nhận một message rồi kết thúc. Trong chương trình worker, consumer thường lặp nhận message, kiểm tra payload, xử lý lỗi và có cơ chế dừng có trật tự. Nếu nhiều consumer cùng mở queue, mỗi message được một consumer nhận theo thao tác dequeue; queue không tự broadcast message tới tất cả consumer.

Trên một số hệ thống Linux cũ, chương trình có thể cần liên kết thêm thư viện realtime bằng tùy chọn `-lrt`; yêu cầu phụ thuộc phiên bản libc và nền tảng.

### 7.4. System V message queues

System V IPC cung cấp các thao tác như:

- `msgget()`: tạo hoặc lấy định danh queue.
- `msgsnd()`: gửi message.
- `msgrcv()`: nhận message theo loại.
- `msgctl()`: truy vấn, thay đổi hoặc xóa queue.

System V message queue có trường kiểu message (`mtype`) để consumer chọn theo loại. Ví dụ, `msgrcv()` có thể nhận message đầu tiên, message có một loại cụ thể hoặc áp dụng quy tắc lựa chọn khác tùy giá trị tham số. Cơ chế này khác với priority của POSIX message queue.

System V queue thường được quản lý bằng identifier do kernel cấp, trong khi POSIX queue dùng tên. Hai API đều giữ ranh giới message nhưng khác về giao diện, quản lý vòng đời và chi tiết ngữ nghĩa.

### 7.5. Hàng đợi thông điệp trong Windows và message broker

Windows có nhiều cơ chế IPC và API riêng, chẳng hạn named pipes, mailslots, RPC và các cơ chế message-oriented khác. Named pipe có thể hoạt động ở byte mode hoặc message mode tùy cấu hình, vì vậy cần xem rõ chế độ được chọn.

Các hệ thống như RabbitMQ, Apache Kafka hoặc dịch vụ queue trên nền tảng đám mây là middleware/broker ở cấp ứng dụng. Chúng có thể bổ sung lưu trữ bền vững, consumer group, acknowledgment, redelivery, dead-letter queue và định tuyến. Những thuộc tính đó không tự động có trong POSIX message queue hoặc mọi IPC queue cục bộ.

## 8. Độ tin cậy và ngữ nghĩa giao nhận

### 8.1. At-most-once, at-least-once và xử lý trùng

Trong hệ thống queue/broker, cần phân biệt các ngữ nghĩa giao nhận:

- **At-most-once:** một message không được giao lại sau một lần giao; có thể mất nếu consumer lỗi sau khi message bị loại khỏi queue.
- **At-least-once:** message được giao lại cho tới khi được xác nhận; consumer có thể nhận trùng và cần xử lý idempotent.
- **Exactly-once:** thường là cam kết trong phạm vi và điều kiện cụ thể của hệ thống, không nên hiểu là mọi tác dụng phụ bên ngoài tự động xảy ra đúng một lần.

Với POSIX message queue cơ bản, thao tác nhận loại message khỏi queue; nó không cung cấp sẵn acknowledgment và redelivery theo kiểu broker. Nếu consumer chết sau `mq_receive()`, ứng dụng cần tự xây dựng cách phục hồi nếu không muốn mất công việc.

### 8.2. Acknowledgment

Trong broker, consumer có thể nhận message nhưng chưa xác nhận. Sau khi xử lý và ghi kết quả thành công, consumer gửi ACK. Nếu consumer chết trước ACK, broker có thể giao lại message.

ACK phải được đặt sau bước xử lý cần bảo đảm. Nếu ACK trước khi lưu kết quả, consumer có thể mất message sau khi xác nhận nhưng trước khi hoàn tất nghiệp vụ. Nếu lưu kết quả xong nhưng ACK bị mất, broker có thể giao lại; vì vậy consumer cần idempotency hoặc deduplication.

### 8.3. Poison message và dead-letter queue

Một **poison message** là message liên tục gây lỗi khi xử lý, ví dụ payload sai schema hoặc dữ liệu khiến worker crash. Nếu retry vô hạn, message đó có thể chiếm tài nguyên và chặn tiến độ.

Broker có thể hỗ trợ giới hạn số lần retry và chuyển message lỗi sang **dead-letter queue (DLQ)** để điều tra. Với queue IPC đơn giản, ứng dụng cần tự ghi nhận lỗi, chuyển message sang nơi lưu lỗi hoặc quyết định bỏ/đưa vào hàng đợi khác.

Không nên tự động bỏ message lỗi nếu dữ liệu có ý nghĩa nghiệp vụ. Cần lưu lý do, message ID, số lần thử và khả năng phát lại sau khi sửa lỗi.

### 8.4. Durability và vòng đời queue

Queue trong kernel như POSIX message queue là cơ chế IPC cục bộ, không nên coi là kho dữ liệu bền vững sau khi máy khởi động lại. `mq_unlink()` gỡ tên queue; đối tượng còn tồn tại trong khi còn descriptor mở theo quy tắc hệ thống, rồi được giải phóng.

Broker có thể ghi message xuống đĩa hoặc nhân bản để tồn tại qua restart, nhưng durability phụ thuộc cấu hình, loại queue, chế độ xác nhận và cam kết của nhà cung cấp. Producer cần biết send success có nghĩa là broker đã nhận trong RAM, ghi log bền vững hay nhân bản tới quorum.

## 9. Thiết kế payload và hợp đồng thông điệp

### 9.1. Message envelope

Một thông điệp nên có phần metadata chung (envelope) và payload nghiệp vụ. Envelope có thể gồm:

| Trường | Mục đích |
|---|---|
| message_id | Định danh duy nhất để theo dõi và khử trùng lặp |
| message_type | Xác định loại sự kiện hoặc lệnh |
| schema_version | Phiên bản cấu trúc payload |
| created_at | Thời điểm tạo, phục vụ quan sát hoặc chính sách hết hạn |
| correlation_id | Liên kết với yêu cầu hoặc nghiệp vụ gốc |
| trace context | Kết nối log và span qua các tiến trình |
| payload | Dữ liệu nghiệp vụ thực tế |

Không phải mọi trường đều bắt buộc cho mọi IPC. Nhưng khi nhiều producer/consumer phát triển độc lập, envelope rõ ràng giúp thay đổi schema và điều tra sự cố dễ hơn.

### 9.2. Schema evolution

Producer và consumer có thể được triển khai ở những thời điểm khác nhau. Nếu producer thêm trường bắt buộc hoặc đổi kiểu dữ liệu mà consumer cũ không hiểu, việc xử lý có thể thất bại.

Một số nguyên tắc tương thích:

- Ưu tiên thêm trường tùy chọn có giá trị mặc định.
- Không tái sử dụng tên trường cũ với ý nghĩa khác.
- Đặt schema version khi cần thay đổi không tương thích.
- Kiểm tra trường bắt buộc và kiểu dữ liệu ở consumer.
- Triển khai consumer có thể đọc phiên bản cũ và mới trong giai đoạn chuyển đổi.
- Giới hạn kích thước payload và kiểm tra dữ liệu trước khi cấp phát.

### 9.3. Message ID và idempotency

Nếu message có thể được gửi lại, consumer nên có cách nhận biết message đã xử lý. Một bảng deduplication có thể lưu message ID cùng kết quả hoặc trạng thái. Việc ghi kết quả nghiệp vụ và ghi nhận message ID cần được phối hợp nguyên tử nếu muốn tránh cửa sổ lỗi giữa hai thao tác.

Idempotency có nghĩa xử lý cùng một yêu cầu logic nhiều lần cho kết quả tương đương với xử lý một lần. Ví dụ, lệnh “đặt trạng thái đơn hàng thành SHIPPED” có thể idempotent hơn lệnh “giảm số lượng tồn kho đi 1”. Với thao tác tăng/giảm, cần message ID và deduplication để tránh áp dụng lặp.

### 9.4. Thời hạn và message hết hạn

Một số message chỉ còn ý nghĩa trong một khoảng thời gian, ví dụ cập nhật trạng thái hiện diện hoặc lệnh điều khiển tạm thời. Hệ thống có thể gắn deadline hoặc TTL (time to live). Consumer cần kiểm tra thời hạn trước khi thực hiện, vì message cũ có thể không còn hợp lệ.

TTL không tự đảm bảo message được xóa đúng thời điểm trên mọi queue. Chính sách hết hạn phụ thuộc API hoặc broker; ứng dụng nên xác định hành vi khi message quá hạn và cách ghi nhận message bị bỏ.

## 10. An toàn và kiểm soát truy cập

Hàng đợi là ranh giới giao tiếp giữa các tiến trình, nên cần kiểm soát ai được gửi, ai được nhận và dữ liệu nào được chấp nhận.

- **Quyền queue:** POSIX queue có quyền truy cập theo cơ chế hệ thống tệp/IPC của nền tảng; chọn mode phù hợp, tránh mở quyền rộng không cần thiết.
- **Xác thực nguồn gửi:** nếu nhiều thành phần có thể gửi vào queue, consumer không nên tin mọi payload như thể đến từ một producer hợp lệ.
- **Kiểm tra payload:** xác thực schema, kích thước, kiểu dữ liệu và các giá trị nằm trong miền cho phép.
- **Giới hạn tài nguyên:** giới hạn số message, kích thước message, số worker và thời gian xử lý để giảm nguy cơ cạn tài nguyên.
- **Bảo vệ dữ liệu nhạy cảm:** tránh gửi mật khẩu, token hoặc dữ liệu cá nhân không cần thiết; kiểm soát quyền đọc queue và log.
- **Theo dõi và kiểm toán:** ghi message ID, loại message, kết quả và số lần thử mà không đưa toàn bộ nội dung nhạy cảm vào log.

Queue không tự tạo ra ranh giới tin cậy. Một tiến trình có quyền ghi queue vẫn có thể gửi dữ liệu sai hoặc độc hại; consumer cần xác thực và kiểm tra đầu vào như khi nhận dữ liệu từ mạng.

## 11. Ví dụ tổng hợp: dịch vụ in dùng hàng đợi

Giả sử nhiều ứng dụng gửi yêu cầu in tới một dịch vụ nền:

1. Ứng dụng tạo message chứa mã công việc, đường dẫn tài liệu, số bản in và tùy chọn giấy.
2. Producer gửi message vào queue `print_jobs`.
3. Dịch vụ in nhận một message, kiểm tra quyền truy cập tài liệu và tính hợp lệ của tùy chọn.
4. Worker gửi công việc tới driver hoặc spooler của máy in.
5. Khi hoàn tất, dịch vụ ghi trạng thái công việc và gửi sự kiện kết quả.
6. Giao diện người dùng truy vấn hoặc nhận thông báo về trạng thái.

Nếu máy in bận, queue tích lũy công việc và cung cấp backpressure khi đầy. Nếu worker dừng sau khi nhận message, queue IPC đơn giản có thể không giao lại; dịch vụ cần lưu trạng thái công việc hoặc dùng broker có acknowledgment nếu yêu cầu phục hồi. Nếu một công việc được gửi lại, message ID giúp tránh in trùng khi thao tác có thể được nhận diện và khử trùng lặp.

Ranh giới message giúp worker nhận từng yêu cầu in độc lập. Schema giúp worker hiểu dữ liệu; priority có thể ưu tiên công việc khẩn cấp; giới hạn queue ngăn hệ thống nhận vô hạn; trạng thái và ACK phân biệt việc nhận message với việc in đã hoàn tất.

## 12. Khi nào nên dùng message queue?

Message queue phù hợp khi:

- Producer và consumer cần hoạt động độc lập về thời gian.
- Công việc có thể được xử lý bất đồng bộ hoặc theo lô.
- Nhiều producer cần gửi công việc tới một nhóm worker.
- Cần giữ ranh giới từng yêu cầu hoặc sự kiện.
- Muốn hấp thụ đột biến tải trong giới hạn tài nguyên.
- Cần tách thành phần gửi khỏi chi tiết xử lý của consumer.

Queue có thể không phù hợp nếu:

- Cần chia sẻ dữ liệu lớn với độ trễ rất thấp; shared memory có thể phù hợp hơn nếu có cơ chế đồng bộ và quản lý vòng đời rõ.
- Cần truyền luồng byte liên tục; pipe hoặc socket stream có thể phù hợp hơn.
- Cần phản hồi đồng bộ ngay cho từng thao tác; RPC có thể đơn giản hơn, dù RPC vẫn có thể dùng queue bên trong.
- Cần broadcast cùng một message tới mọi consumer; queue cạnh tranh thường phân phối mỗi message cho một consumer, nên cần pub/sub hoặc fan-out.
- Cần lưu trữ bền vững lâu dài; một message broker hoặc cơ sở dữ liệu có durability phù hợp hơn queue IPC trong kernel.

Lựa chọn cần dựa trên ranh giới dữ liệu, độ trễ, độ bền, số producer/consumer, chính sách lỗi và mức phức tạp vận hành.

## 13. Những nhầm lẫn thường gặp

**“Một lần send luôn tương ứng một lần receive trên mọi cơ chế IPC.”** Điều này đúng với message queue theo ngữ nghĩa message-oriented, nhưng không đúng với pipe hoặc TCP stream. Stream cần framing ở tầng ứng dụng.

**“Message queue tự bảo đảm consumer xử lý đúng một lần.”** Queue chỉ cung cấp thao tác nhận theo ngữ nghĩa của nó. Nếu consumer lỗi sau khi dequeue, message có thể mất; broker có ACK/redelivery cũng có thể giao trùng.

**“FIFO bảo đảm thứ tự hoàn tất xử lý.”** FIFO chỉ quy định thứ tự lấy message theo chính sách queue. Nhiều consumer xử lý song song có thể hoàn tất theo thứ tự khác.

**“Queue càng lớn càng tốt.”** Queue lớn có thể hấp thụ tải trong thời gian ngắn nhưng cũng làm tăng thời gian chờ, bộ nhớ sử dụng và tuổi công việc. Cần giới hạn và backpressure.

**“Priority cao luôn cải thiện dịch vụ.”** Ưu tiên có thể gây starvation cho message mức thấp nếu không có chính sách công bằng.

**“Gửi con trỏ qua message queue là chia sẻ dữ liệu.”** Con trỏ ảo của tiến trình gửi không có ý nghĩa trực tiếp trong không gian địa chỉ tiến trình nhận. Hãy gửi dữ liệu, offset hoặc handle của vùng chia sẻ được thiết lập hợp lệ.

**“Enqueue thành công nghĩa công việc đã hoàn tất.”** Nó chỉ cho biết message được queue chấp nhận. Consumer còn phải nhận, xử lý và xác nhận kết quả theo hợp đồng ứng dụng.

## 14. Kết nối với nền tảng hệ thống máy tính

Hàng đợi thông điệp kết nối các chủ đề về hệ điều hành, bộ nhớ, mạng và hệ phân tán:

- **Tiến trình và luồng:** producer và consumer là các luồng hoặc tiến trình độc lập, cần phối hợp trạng thái và vòng đời.
- **Hệ điều hành:** kernel quản lý queue IPC, quyền truy cập, chờ, đánh thức và đồng bộ.
- **Bộ nhớ:** payload được sao chép hoặc tham chiếu qua vùng nhớ theo cơ chế cụ thể; giới hạn kích thước và buffer ảnh hưởng hiệu năng.
- **Thiết bị và I/O:** dịch vụ nền có thể nhận message rồi gửi công việc tới driver hoặc thiết bị.
- **Lập trình mạng:** message broker có thể chuyển cùng mô hình producer-consumer qua mạng, nhưng thêm độ trễ, lỗi từng phần và quản lý kết nối.
- **Hệ phân tán:** ACK, retry, idempotency, thứ tự và durability trở thành các vấn đề quan trọng khi producer và consumer nằm trên nhiều nút.
- **Quan sát hệ thống:** message ID, correlation ID và trace context giúp nối sự kiện gửi, nhận, xử lý và kết quả.

Khi thiết kế giao tiếp giữa các tiến trình, hãy xác định dữ liệu được truyền theo byte stream hay theo message; ai sở hữu message sau khi gửi; queue xử lý thứ tự và ưu tiên ra sao; điều gì xảy ra khi queue đầy hoặc consumer lỗi; và ứng dụng cần ACK, deduplication hay lưu bền vững đến mức nào. Trả lời được các câu hỏi đó giúp chọn đúng cơ chế IPC và tránh nhầm lẫn giữa việc gửi thành công với việc công việc đã được xử lý hoàn tất.

