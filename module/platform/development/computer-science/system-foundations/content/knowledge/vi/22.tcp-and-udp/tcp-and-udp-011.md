# Giữ kết nối, kết nối chết và phân biệt TCP keepalive với nhịp tim ứng dụng

Một kết nối TCP có thể đang ở trạng thái `ESTABLISHED` dù máy bên kia đã tắt nguồn, tiến trình đã treo hoặc đường truyền đã bị đứt. Nếu không có dữ liệu được trao đổi, hai đầu có thể không phát hiện ra sự cố trong một khoảng thời gian đáng kể. Với ứng dụng duy trì kết nối lâu dài như chat, dịch vụ streaming, kết nối cơ sở dữ liệu hay giao tiếp giữa các dịch vụ, việc phát hiện kết nối không còn hoạt động ảnh hưởng trực tiếp đến độ tin cậy và khả năng phục hồi.

Bài học này thuộc module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, nơi người học kết nối kiến thức mạng, hệ điều hành và cơ chế thực thi để giải thích vấn đề hiệu năng, đồng bộ và độ tin cậy. Ta sẽ tìm hiểu trạng thái kết nối TCP, cơ chế TCP keepalive ở tầng vận chuyển, nhịp tim ứng dụng (*application heartbeat*), giới hạn của từng cơ chế và cách thiết kế thời gian kiểm tra phù hợp.

Sau bài học, người học có thể:

- Giải thích vì sao kết nối TCP có thể ở trạng thái nửa mở (*half-open*) sau khi một đầu gặp sự cố.
- Phân biệt TCP keepalive, TCP ACK, application heartbeat và timeout của một yêu cầu.
- Mô tả cách bật và cấu hình TCP keepalive ở mức socket.
- Giải thích vì sao TCP keepalive không chứng minh tiến trình ứng dụng ở đầu kia vẫn xử lý được yêu cầu.
- Thiết kế nhịp tim ứng dụng có chu kỳ, thời hạn phản hồi và chính sách xử lý khi bỏ lỡ.
- Lựa chọn cơ chế phù hợp cho TCP, UDP và các kết nối đi qua NAT hoặc thiết bị trung gian.

## 1. Vì sao một kết nối có thể chết mà chưa được phát hiện?

TCP cung cấp một luồng byte tin cậy, có thứ tự giữa hai đầu kết nối. Hai bên thiết lập kết nối bằng bắt tay ba bước, sau đó trao đổi dữ liệu và đóng kết nối theo các quy tắc của TCP. Tuy nhiên, TCP không có một tín hiệu định kỳ bắt buộc để hai bên liên tục xác nhận rằng ứng dụng ở đầu kia vẫn khỏe mạnh.

Khi một bên đóng kết nối bình thường, nó có thể gửi `FIN`. Khi kết nối bị hủy đột ngột, bên kia có thể nhận `RST` hoặc một lỗi mạng. Nhưng nếu máy đối diện mất điện, kernel bị treo, cáp mạng bị rút hoặc đường truyền bị phân vùng mà không có gói đóng kết nối tới nơi, đầu còn lại có thể không nhận được thông báo nào.

Tình huống này thường được gọi là **kết nối nửa mở** (*half-open connection*): một đầu vẫn giữ trạng thái kết nối và tin rằng kết nối còn tồn tại, trong khi đầu kia không còn có thể tiếp tục trao đổi theo cách ứng dụng mong đợi. Trạng thái này có thể kéo dài cho đến khi một thao tác gửi/nhận kích hoạt phát hiện lỗi, bộ định thời TCP hết hạn hoặc một cơ chế kiểm tra khác phát hiện sự cố.

Các nguyên nhân thường gặp:

- Máy chủ hoặc máy khách tắt nguồn hay khởi động lại đột ngột.
- Tiến trình bị dừng, treo hoặc bị hệ điều hành kết thúc.
- Mất kết nối Wi-Fi, chuyển mạng, đứt cáp hoặc thay đổi tuyến mạng.
- NAT, firewall hoặc load balancer loại bỏ trạng thái của kết nối nhàn rỗi.
- Một đầu vẫn hoạt động ở tầng TCP nhưng ứng dụng không còn xử lý được công việc.

Khi một ứng dụng gửi dữ liệu, TCP có thể phát hiện lỗi thông qua việc không nhận ACK và thử truyền lại. Nhưng nếu kết nối đang nhàn rỗi, không có dữ liệu cần xác nhận thì cơ chế truyền lại dữ liệu không nhất thiết giúp phát hiện sự cố ngay. Đây là lý do có các cơ chế kiểm tra kết nối nhàn rỗi.

### FIN, RST và im lặng do mất đường truyền

| Tình huống | Dấu hiệu ở TCP | Ý nghĩa ở ứng dụng |
|---|---|---|
| Đóng có trật tự | Nhận `FIN`; thao tác đọc sau khi dữ liệu đã nhận hết có thể trả về EOF (`recv` trả 0 byte). | Đầu kia đã đóng chiều gửi. TCP hỗ trợ đóng một nửa, nên chiều gửi còn lại có thể vẫn tồn tại cho đến khi được đóng hoặc reset. |
| Kết nối bị reset | Nhận `RST` hoặc lỗi reset tương ứng. | Kết nối bị hủy đột ngột; dữ liệu chưa được ứng dụng xử lý có thể bị mất. |
| Đầu kia biến mất, không có gói báo lỗi | Không có FIN/RST; trạng thái cục bộ có thể vẫn là `ESTABLISHED`. | Ứng dụng có thể tiếp tục tin rằng kết nối còn sống cho đến khi có timeout hoặc kiểm tra chủ động. |

Vì vậy, “socket vẫn mở” và “dịch vụ vẫn sẵn sàng xử lý yêu cầu” là hai nhận định khác nhau.

## 2. TCP keepalive hoạt động như thế nào?

**TCP keepalive** là cơ chế ở tầng TCP cho phép hệ điều hành kiểm tra một kết nối đã nhàn rỗi trong một khoảng thời gian. Khi được bật trên socket, TCP có thể gửi các gói thăm dò (*keepalive probes*) sau khi kết nối không có hoạt động trong thời gian cấu hình. Nếu đầu kia phản hồi đúng, kết nối được xem là còn có thể liên lạc ở tầng TCP. Nếu nhiều lần thăm dò không nhận được phản hồi, TCP có thể báo lỗi cho ứng dụng và chuyển kết nối sang trạng thái đóng hoặc thất bại.

Luồng khái quát:

```text
Ứng dụng A                                      TCP của B
    |                                               |
    |       Kết nối TCP nhàn rỗi                    |
    |                                               |
    |---- TCP keepalive probe --------------------->|
    |<--- TCP ACK / phản hồi probe -----------------|
    |                                               |
    |       Kết nối tiếp tục được giữ               |
    |                                               |
    |---- Probe (nếu vẫn nhàn rỗi) ---------------->|
    |<--- Không có phản hồi                         |
    |---- Thử lại theo cấu hình ------------------->|
    |                                               |
    |       Hết số lần thử / timeout                |
    |<--- TCP báo lỗi cho socket                    |
```

Gói thăm dò keepalive là hoạt động của TCP, thường không mang nội dung nghiệp vụ của ứng dụng. Khi TCP ở đầu bên kia còn hoạt động và nhận được probe, kernel có thể trả lời dù tiến trình ứng dụng không đọc dữ liệu hoặc đã bị treo. Do đó, TCP keepalive kiểm tra khả năng phản hồi của đầu cuối TCP qua đường truyền, không kiểm tra đầy đủ sức khỏe của dịch vụ.

TCP keepalive thường không được bật mặc định cho mọi socket. Ứng dụng phải bật tùy chọn socket, và các tham số thời gian cụ thể phụ thuộc hệ điều hành. Nhiều hệ thống có khoảng nhàn rỗi mặc định khá dài, có thể lên đến hàng giờ; vì vậy nếu ứng dụng cần phát hiện lỗi trong vài chục giây, phải kiểm tra và cấu hình rõ ràng thay vì giả định keepalive mặc định đáp ứng yêu cầu.

### Các tham số thường gặp

Tên và đơn vị tùy nền tảng, nhưng nhiều hệ điều hành cung cấp các khái niệm tương tự:

| Tham số | Ý nghĩa |
|---|---|
| Bật keepalive (`SO_KEEPALIVE`) | Cho phép TCP thực hiện thăm dò keepalive trên socket. |
| Thời gian nhàn rỗi (`TCP_KEEPIDLE` hoặc tên tương đương) | Khoảng thời gian không hoạt động trước khi gửi probe đầu tiên. |
| Khoảng cách probe (`TCP_KEEPINTVL`) | Thời gian chờ giữa các lần thăm dò khi chưa nhận phản hồi. |
| Số probe tối đa (`TCP_KEEPCNT`) | Số lần thăm dò không được phản hồi trước khi TCP báo kết nối thất bại. |

Có thể ước lượng thời gian phát hiện sự cố theo công thức gần đúng:

\[
T_{detect} \approx T_{idle} + N \times T_{interval}
\]

Trong đó `T_idle` là thời gian nhàn rỗi trước probe đầu tiên, `T_interval` là khoảng cách giữa probe và `N` là số probe không được phản hồi. Đây chỉ là ước lượng để lập kế hoạch; thời điểm chính xác phụ thuộc cách hệ điều hành đếm probe, bộ định thời và trạng thái TCP.

Ví dụ, nếu cấu hình thời gian nhàn rỗi 60 giây, khoảng cách probe 10 giây và số probe tối đa 5, thời gian phát hiện có thể vào khoảng 110 giây. Con số này không phải cam kết thời gian giống nhau trên mọi hệ điều hành.

### Ví dụ bật TCP keepalive trên Linux

Đoạn mã C sau minh họa cách bật keepalive và cấu hình một số tham số thường có trên Linux:

```c
#include <stdio.h>
#include <stdlib.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <netinet/tcp.h>

int enable_keepalive(int fd) {
    int enabled = 1;
    int idle_seconds = 60;
    int interval_seconds = 10;
    int probe_count = 5;

    if (setsockopt(fd, SOL_SOCKET, SO_KEEPALIVE,
                   &enabled, sizeof(enabled)) == -1) {
        perror("SO_KEEPALIVE");
        return -1;
    }

    if (setsockopt(fd, IPPROTO_TCP, TCP_KEEPIDLE,
                   &idle_seconds, sizeof(idle_seconds)) == -1) {
        perror("TCP_KEEPIDLE");
        return -1;
    }

    if (setsockopt(fd, IPPROTO_TCP, TCP_KEEPINTVL,
                   &interval_seconds, sizeof(interval_seconds)) == -1) {
        perror("TCP_KEEPINTVL");
        return -1;
    }

    if (setsockopt(fd, IPPROTO_TCP, TCP_KEEPCNT,
                   &probe_count, sizeof(probe_count)) == -1) {
        perror("TCP_KEEPCNT");
        return -1;
    }

    return 0;
}
```

Đây là ví dụ phụ thuộc Linux và các header có hỗ trợ những tùy chọn trên. Các hệ điều hành khác có thể dùng tên tùy chọn, đơn vị hoặc API khác; trên Windows, chẳng hạn, cấu hình thời gian keepalive có thể được thực hiện qua `SIO_KEEPALIVE_VALS`. Ứng dụng cần kiểm tra lỗi từ `setsockopt` và tài liệu nền tảng đích. Bật `SO_KEEPALIVE` mà không cấu hình các tham số riêng có thể khiến ứng dụng dùng các giá trị mặc định của hệ điều hành.

## 3. Giới hạn của TCP keepalive

TCP keepalive hữu ích để phát hiện một số kết nối TCP nhàn rỗi đã mất khả năng phản hồi. Tuy nhiên, nó không phải phép kiểm tra sức khỏe toàn diện.

**Kernel có thể phản hồi khi ứng dụng đã treo.** Nếu máy đối diện vẫn chạy kernel TCP nhưng tiến trình dịch vụ bị deadlock, hết worker hoặc không xử lý thông điệp, kernel vẫn có thể ACK probe. Phía gửi kết luận kết nối TCP còn hoạt động dù dịch vụ không phục vụ được yêu cầu.

**Không xác nhận một yêu cầu nghiệp vụ đã hoàn tất.** TCP ACK xác nhận dữ liệu đã được TCP ở đầu nhận tiếp nhận theo quy tắc giao thức. ACK không chứng minh ứng dụng đã đọc, phân tích, lưu vào cơ sở dữ liệu hoặc thực hiện giao dịch. Muốn biết yêu cầu đã được xử lý, giao thức ứng dụng cần phản hồi ở mức nghiệp vụ.

**Chỉ kiểm tra khi kết nối đủ nhàn rỗi.** Khi ứng dụng liên tục trao đổi dữ liệu, TCP keepalive thường không gửi probe theo chu kỳ như một heartbeat độc lập. Một kết nối bận vẫn có thể gặp vấn đề về độ trễ hoặc ứng dụng không phản hồi đúng hạn mà keepalive không phát hiện theo cách mong muốn.

**Thời gian mặc định có thể quá dài.** Giá trị mặc định thường được chọn cho mục tiêu chung của hệ điều hành, không nhất thiết phù hợp với yêu cầu phát hiện lỗi của một dịch vụ cụ thể.

**Thiết bị trung gian có chính sách riêng.** NAT, firewall và load balancer có thể hết hạn trạng thái kết nối nhàn rỗi. Một số thiết bị nhận diện và làm mới trạng thái khi thấy gói keepalive; thiết bị khác có thể lọc hoặc xử lý khác. Không nên giả định mọi loại probe đều giữ được mọi trạng thái NAT.

**Không loại bỏ được mọi lỗi mạng tạm thời.** Một probe bị mất đơn lẻ không chứng minh đầu kia đã chết. TCP thường thử lại theo cấu hình, nhưng nếu đặt ngưỡng quá ngắn, ứng dụng có thể kết luận nhầm khi mạng chỉ bị nghẽn hoặc mất gói tạm thời.

TCP keepalive vì thế phù hợp như một lớp phát hiện kết nối TCP nhàn rỗi, thường bổ sung cho timeout và heartbeat ở tầng ứng dụng.

## 4. Nhịp tim ứng dụng (application heartbeat)

**Application heartbeat** là thông điệp do giao thức hoặc ứng dụng định nghĩa, được gửi định kỳ giữa hai đầu để xác nhận đầu kia vẫn nhận và xử lý được thông điệp ở tầng ứng dụng. Ví dụ, một bên gửi `PING` và bên kia trả `PONG` kèm mã định danh hoặc dấu thời gian.

```text
Ứng dụng A                                      Ứng dụng B
    |                                               |
    |---------------- PING(id=41) ----------------->|
    |<--------------- PONG(id=41) ------------------|
    |                                               |
    |---------------- PING(id=42) ----------------->|
    |<--------------- PONG(id=42) ------------------|
    |                                               |
    |       Không nhận PONG trong thời hạn          |
    |       Ghi nhận heartbeat timeout              |
```

Vì thông điệp phải được xử lý bởi phần mềm ở đầu kia, heartbeat có thể kiểm tra nhiều hơn khả năng phản hồi của TCP. Nó có thể cho biết tiến trình còn chạy, event loop còn xử lý thông điệp hoặc một thành phần điều phối còn hoạt động. Phạm vi xác nhận tùy cách triển khai: nếu `PONG` được trả bởi một thread chuyên dụng tách khỏi worker xử lý nghiệp vụ, nó chưa chứng minh worker hoặc cơ sở dữ liệu đang khỏe mạnh.

### Thiết kế thông điệp heartbeat

Một giao thức heartbeat nên xác định rõ:

- **Loại thông điệp:** ví dụ `PING` và `PONG`, hoặc một thông điệp health-check tương đương.
- **Mã định danh:** gắn `PONG` với `PING` tương ứng để tránh nhầm phản hồi cũ hoặc phản hồi trễ.
- **Chu kỳ gửi:** khoảng thời gian giữa các lần gửi khi không có hoạt động phù hợp.
- **Thời hạn phản hồi:** thời gian tối đa chờ một phản hồi cho một lần kiểm tra.
- **Ngưỡng bỏ lỡ:** số lần timeout liên tiếp trước khi đánh dấu kết nối không khỏe.
- **Hành động khi lỗi:** đóng socket, thử kết nối lại, chuyển sang node khác hoặc báo trạng thái cho tầng quản lý.

Ví dụ định dạng thông điệp dạng JSON có thể là:

```json
{"type":"PING","id":42,"sent_at":1730000000}
{"type":"PONG","id":42,"sent_at":1730000000}
```

Định dạng thực tế phụ thuộc giao thức. Với TCP, ứng dụng cần tự định nghĩa framing để xác định ranh giới thông điệp vì TCP chỉ cung cấp luồng byte, không bảo toàn ranh giới của từng lần `send` hoặc `recv`.

### Chọn chu kỳ và timeout

Giả sử ứng dụng gửi heartbeat mỗi `P` giây, chờ phản hồi tối đa `D` giây và đánh dấu lỗi sau `M` lần liên tiếp không nhận được phản hồi đúng hạn. Thời gian phát hiện gần đúng có thể là:

\[
T_{detect} \approx M \times P + D
\]

Ví dụ, với chu kỳ 10 giây, thời hạn phản hồi 3 giây và ngưỡng 3 lần bỏ lỡ, ứng dụng có thể phát hiện lỗi sau khoảng 33 giây kể từ phản hồi thành công cuối cùng, tùy cách lập lịch các lần gửi và timeout. Hệ thống thực tế cần tính đến độ trễ mạng, jitter, thời gian lập lịch của hệ điều hành, tạm dừng tiến trình và thời gian xử lý của ứng dụng.

Nếu đặt `P` hoặc `D` quá nhỏ, một đợt nghẽn mạng ngắn hoặc CPU bị quá tải có thể tạo cảnh báo giả và làm nhiều client đồng loạt ngắt kết nối. Nếu đặt quá lớn, hệ thống mất nhiều thời gian mới phát hiện node không còn phản hồi. Chu kỳ cần cân bằng giữa tốc độ phát hiện, lưu lượng bổ sung và khả năng chịu dao động.

Nên dùng đồng hồ đơn điệu (*monotonic clock*) để đo khoảng thời gian timeout trong cùng một tiến trình. Đồng hồ lịch có thể bị điều chỉnh bởi đồng bộ thời gian hoặc người quản trị, làm phép đo thời lượng bị nhảy. Nếu heartbeat mang dấu thời gian giữa hai máy, không nên giả định đồng hồ hai máy đồng bộ tuyệt đối; mã định danh và thời gian đo cục bộ thường đáng tin cậy hơn cho việc xác định timeout.

### Heartbeat không đồng nghĩa với health check toàn hệ thống

Heartbeat thường trả lời câu hỏi “thành phần này còn phản hồi không?”. Health check có thể cần trả lời thêm “thành phần này có đủ khả năng nhận công việc mới không?”. Hai câu hỏi không giống nhau.

Ví dụ, một dịch vụ có thể trả `PONG` vì event loop vẫn chạy, nhưng pool kết nối cơ sở dữ liệu đã cạn. Nếu load balancer dùng heartbeat đó để quyết định định tuyến lưu lượng, nó có thể tiếp tục gửi yêu cầu đến một dịch vụ đang không thể hoàn thành công việc. Thiết kế tốt có thể tách:

- **Liveness:** tiến trình hoặc thành phần có còn sống và có thể tiếp tục chạy không?
- **Readiness:** thành phần đã sẵn sàng nhận yêu cầu mới chưa?
- **Dependency health:** các phụ thuộc quan trọng như database, queue hoặc dịch vụ khác có đáp ứng không?

Không nên đưa mọi kiểm tra phụ thuộc vào heartbeat tần suất cao nếu chúng tốn chi phí. Có thể dùng thông điệp liveness nhẹ, còn readiness/dependency health được kiểm tra theo chính sách riêng.

## 5. TCP keepalive và application heartbeat khác nhau thế nào?

Hai cơ chế có thể cùng tồn tại trên một kết nối TCP nhưng phục vụ những mục tiêu khác nhau.

| Tiêu chí | TCP keepalive | Application heartbeat |
|---|---|---|
| Tầng hoạt động | TCP/kernel, tầng vận chuyển. | Giao thức ứng dụng. |
| Nội dung | Probe TCP, thường không chứa thông tin nghiệp vụ. | Thông điệp như `PING`/`PONG` do ứng dụng định nghĩa. |
| Bên phản hồi | TCP stack ở đầu kia có thể phản hồi. | Tiến trình hoặc thành phần ứng dụng xử lý thông điệp. |
| Xác nhận chính | Đầu cuối TCP còn có thể phản hồi qua đường truyền. | Thành phần ứng dụng có thể nhận và xử lý heartbeat theo giao thức. |
| Phát hiện ứng dụng bị treo | Không đáng tin cậy; kernel vẫn có thể ACK. | Có thể phát hiện nếu heartbeat đi qua đúng thành phần đang cần kiểm tra. |
| Hoạt động khi kết nối bận | Thường chỉ thăm dò khi kết nối nhàn rỗi đủ lâu. | Có thể chạy định kỳ hoặc được thay thế bởi lưu lượng ứng dụng gần đây tùy thiết kế. |
| Cấu hình | Tùy chọn socket và tham số hệ điều hành. | Chu kỳ, timeout, định dạng và ngưỡng do ứng dụng/protocol quy định. |
| Khả năng tương tác với NAT | Tùy thiết bị trung gian và cách nó xử lý probe. | Thông điệp dữ liệu thường làm mới trạng thái lưu lượng, nhưng cũng tùy chính sách trung gian. |
| Phạm vi sử dụng | TCP. | Có thể dùng trên TCP, UDP hoặc một giao thức khác. |

Một TCP ACK cho biết dữ liệu đã được TCP nhận ở đầu bên kia; nó không xác nhận ứng dụng đã xử lý dữ liệu. Một `PONG` do ứng dụng trả lời cho một `PING` cụ thể chứng minh thêm rằng đường xử lý ứng dụng đã hoạt động đến điểm trả lời đó. Tuy nhiên, nó vẫn không tự chứng minh một giao dịch nghiệp vụ hoặc tất cả phụ thuộc của dịch vụ đều thành công.

## 6. Kết nối UDP và heartbeat

UDP là giao thức không kết nối ở tầng vận chuyển. Nó không thiết lập trạng thái kết nối TCP, không có bắt tay, không có ACK vận chuyển mặc định và không có TCP keepalive. Một ứng dụng có thể gọi `connect()` trên socket UDP để gắn địa chỉ peer mặc định và lọc nguồn nhận, nhưng thao tác này không tạo một kết nối tin cậy hay xác nhận đầu kia còn sống.

Nếu ứng dụng dùng UDP và cần biết peer còn phản hồi, nó phải tự thiết kế cơ chế ở tầng ứng dụng, chẳng hạn gửi datagram `PING` và chờ `PONG`. Giao thức phải xử lý mất gói, gói trùng, gói đến sai thứ tự và phản hồi trễ. Mã định danh, thời hạn và giới hạn số lần thử giúp tránh xem một phản hồi cũ là bằng chứng cho lần kiểm tra mới.

Heartbeat trên UDP cũng không đảm bảo dữ liệu nghiệp vụ được giao. Nếu cần độ tin cậy cho từng thông điệp, ứng dụng phải định nghĩa xác nhận, truyền lại, chống trùng lặp và xử lý thứ tự phù hợp với yêu cầu của nó.

## 7. Kết hợp keepalive, heartbeat và timeout

Một dịch vụ thường cần nhiều lớp timeout vì mỗi lớp phát hiện một loại vấn đề khác nhau:

| Cơ chế | Câu hỏi cần trả lời | Ví dụ xử lý |
|---|---|---|
| TCP keepalive | Kết nối TCP nhàn rỗi còn phản hồi ở tầng TCP không? | Đánh dấu socket thất bại sau nhiều probe không được phản hồi. |
| Application heartbeat | Thành phần ứng dụng ở đầu kia còn xử lý được thông điệp kiểm tra không? | Đánh dấu peer không khỏe sau nhiều `PING` không có `PONG`. |
| Request timeout | Một thao tác cụ thể có hoàn thành trong thời hạn không? | Hủy hoặc báo timeout cho yêu cầu truy vấn quá lâu. |
| Idle timeout | Kết nối không có lưu lượng trong bao lâu thì bị đóng? | Đóng socket lâu không sử dụng để giải phóng tài nguyên. |
| Overall deadline | Toàn bộ chuỗi công việc phải hoàn thành trước thời điểm nào? | Truyền deadline qua các dịch vụ để giới hạn thời gian xử lý tổng thể. |

Các timeout này không thay thế lẫn nhau. Một heartbeat thành công không có nghĩa yêu cầu tiếp theo sẽ hoàn tất đúng hạn. Ngược lại, một request timeout có thể do dịch vụ chậm mà kết nối TCP vẫn hoạt động bình thường.

### Thiết kế kết nối lâu dài

Với một kết nối TCP lâu dài, có thể cân nhắc các bước sau:

1. Bật TCP keepalive nếu muốn hệ điều hành kiểm tra các kết nối TCP nhàn rỗi.
2. Chọn thời gian nhàn rỗi, khoảng cách probe và số lần thử phù hợp với thời hạn phát hiện sự cố của hệ thống.
3. Thiết kế application heartbeat nếu cần xác nhận tiến trình hoặc thành phần xử lý giao thức còn phản hồi.
4. Đặt timeout riêng cho từng yêu cầu và deadline cho toàn bộ công việc.
5. Khi phát hiện peer không phản hồi, chuyển kết nối sang trạng thái nghi ngờ hoặc thất bại theo chính sách; dừng gửi yêu cầu mới trên kết nối đã bị coi là hỏng.
6. Thử kết nối lại với exponential backoff và jitter để tránh nhiều client đồng loạt kết nối lại cùng lúc.
7. Sau khi kết nối lại, xác thực và khôi phục phiên theo giao thức; không giả định trạng thái ứng dụng hoặc giao dịch trước đó đã được đồng bộ.

Một mô hình trạng thái đơn giản:

```text
             Kết nối thành công
                     |
                     v
                  HEALTHY
                     |
           Bỏ lỡ heartbeat / timeout
                     |
                     v
                 SUSPECT
                  /     \
       Có phản hồi       Vượt ngưỡng lỗi
             |                |
             v                v
          HEALTHY          FAILED
                              |
                       Reconnect backoff
                              |
                              v
                         CONNECTING
                         /        \
                    Thành công   Thất bại
                       |            |
                       v            v
                    HEALTHY     Thử lại
```

Trạng thái `SUSPECT` giúp hệ thống không vội kết luận peer đã chết sau một lần mất gói. Với các hệ thống cần độ sẵn sàng cao, có thể kết hợp bộ phát hiện lỗi với cơ chế loại node khỏi load balancing, nhưng cần chính sách phục hồi để tránh dao động liên tục giữa khỏe và lỗi.

### Tránh reconnect storm

Nếu hàng nghìn client cùng phát hiện một máy chủ mất kết nối và lập tức kết nối lại, máy chủ vừa phục hồi có thể bị quá tải bởi lượng handshake và xác thực đồng thời. Exponential backoff làm khoảng chờ tăng dần sau mỗi lần thất bại; jitter thêm độ lệch ngẫu nhiên để các client không lặp lại cùng lịch.

Ví dụ, thời gian chờ có thể tăng theo các mức 1, 2, 4, 8 giây, có giới hạn tối đa và thêm jitter. Cần reset backoff sau khi kết nối ổn định trong một khoảng thời gian, thay vì reset ngay khi handshake vừa thành công.

## 8. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| “Socket ở trạng thái `ESTABLISHED` nghĩa là peer chắc chắn còn sống.” | Trạng thái cục bộ có thể chưa được cập nhật khi peer hoặc đường truyền biến mất im lặng. |
| “TCP keepalive xác nhận ứng dụng ở đầu kia vẫn khỏe.” | Kernel TCP có thể trả lời probe dù tiến trình ứng dụng bị treo hoặc không xử lý nghiệp vụ. |
| “TCP ACK nghĩa là ứng dụng đã xử lý yêu cầu.” | ACK xác nhận ở tầng TCP, không xác nhận logic ứng dụng, lưu dữ liệu hay hoàn tất giao dịch. |
| “Bật `SO_KEEPALIVE` là phát hiện lỗi trong vài giây.” | Thời gian phụ thuộc các tham số hệ điều hành; mặc định có thể rất dài. |
| “Heartbeat một lần không có phản hồi nghĩa là peer đã chết.” | Gói có thể bị mất hoặc trễ. Nên dùng deadline, ngưỡng bỏ lỡ và trạng thái nghi ngờ. |
| “UDP `connect()` tạo kết nối như TCP.” | Với UDP, `connect()` chủ yếu gắn peer mặc định cho socket; không có bắt tay hay bảo đảm peer đang hoạt động. |
| “Heartbeat thành công nghĩa là mọi dependency đều khỏe.” | Nó chỉ xác nhận đường xử lý mà thông điệp heartbeat đi qua. Kiểm tra readiness và dependency cần được thiết kế riêng. |
| “TCP keepalive và application heartbeat là hai lựa chọn loại trừ nhau.” | Chúng hoạt động ở các tầng khác nhau và có thể bổ sung cho nhau. |

## 9. Tự kiểm tra

**Câu 1.** Một máy chủ đã tắt nguồn đột ngột nhưng máy khách vẫn thấy socket ở trạng thái `ESTABLISHED`. Vì sao điều này có thể xảy ra?

**Gợi ý:** Máy khách chưa nhận FIN, RST hoặc lỗi mạng; khi không có dữ liệu trao đổi, nó có thể chưa có sự kiện để phát hiện đầu kia đã biến mất.

**Câu 2.** TCP keepalive nhận được phản hồi từ peer. Điều đó chứng minh điều gì và chưa chứng minh điều gì?

**Gợi ý:** Nó cho thấy TCP stack ở đầu kia còn phản hồi qua đường truyền. Nó chưa chứng minh tiến trình ứng dụng đang xử lý yêu cầu hoặc các phụ thuộc nghiệp vụ đều khỏe.

**Câu 3.** Vì sao application heartbeat có thể phát hiện một tiến trình bị treo mà TCP keepalive không phát hiện?

**Gợi ý:** Heartbeat cần tiến trình hoặc thành phần ứng dụng xử lý thông điệp và trả lời; kernel có thể tự ACK TCP keepalive mà không cần ứng dụng chạy.

**Câu 4.** Một dịch vụ gửi heartbeat mỗi 10 giây, timeout 3 giây và đánh dấu lỗi sau 3 lần bỏ lỡ. Thời gian phát hiện gần đúng là bao lâu?

**Gợi ý:** Theo mô hình đơn giản, khoảng `3 × 10 + 3 = 33 giây` kể từ phản hồi thành công cuối cùng; thực tế phụ thuộc lịch gửi, timeout và jitter.

**Câu 5.** Tại sao một dịch vụ vẫn trả lời heartbeat nhưng có thể không nên nhận yêu cầu mới?

**Gợi ý:** Thành phần trả heartbeat có thể còn hoạt động trong khi worker, database connection pool hoặc dependency quan trọng đã quá tải hay không sẵn sàng. Liveness và readiness là hai kiểm tra khác nhau.

**Câu 6.** Có thể dùng TCP keepalive cho một socket UDP không?

**Gợi ý:** Không. TCP keepalive thuộc TCP; ứng dụng UDP cần tự định nghĩa heartbeat và chính sách timeout nếu cần kiểm tra peer.

## Kết luận

TCP keepalive giúp hệ điều hành phát hiện một số kết nối TCP nhàn rỗi không còn phản hồi, nhưng chỉ kiểm tra khả năng phản hồi của TCP stack ở đầu kia. Application heartbeat gửi thông điệp qua giao thức ứng dụng để xác nhận thành phần xử lý còn hoạt động đến điểm trả lời; nó cũng cần chu kỳ, timeout và ngưỡng bỏ lỡ được lựa chọn cẩn thận. TCP ACK, heartbeat và timeout của yêu cầu cung cấp các mức xác nhận khác nhau. Khi xây dựng dịch vụ duy trì kết nối lâu dài, hãy kết hợp các cơ chế theo mục tiêu cần kiểm tra, tính đến NAT và độ trễ mạng, đồng thời thiết kế reconnect có backoff để hệ thống phục hồi ổn định.
