# SO_LINGER và ảnh hưởng tới close

Khi ứng dụng đóng một TCP socket, hệ điều hành phải quyết định cách xử lý dữ liệu vẫn còn trong hàng đợi gửi và cách kết thúc kết nối. Tùy chọn socket **SO_LINGER** cho phép ứng dụng điều chỉnh hành vi chờ của thao tác đóng. Với linger tắt, `close()` thường trả về nhanh và TCP tiếp tục xử lý việc gửi dữ liệu, FIN ở nền. Với linger bật và thời gian dương, `close()` có thể chờ dữ liệu được TCP phía bên kia xác nhận trong một khoảng thời gian giới hạn. Với linger bật và thời gian bằng 0, nhiều hệ điều hành thực hiện đóng kiểu abortive: bỏ dữ liệu chưa gửi và gửi RST thay vì kết thúc có trật tự bằng FIN.

Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**, tập trung vào TCP socket, FIN/RST, ACK, retransmission và chẩn đoán packet capture. Hiểu SO_LINGER giúp chọn cách đóng phù hợp và tránh nhầm lẫn giữa việc hệ điều hành đã nhận lệnh `close()` với việc ứng dụng peer đã xử lý dữ liệu.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vai trò của tùy chọn `SO_LINGER` và cấu trúc `linger`.
- Phân biệt linger mặc định/tắt, linger dương và linger bằng 0.
- Mô tả graceful close dùng FIN và abortive close dùng RST.
- Giải thích quan hệ giữa `close()`, `shutdown()`, hàng đợi gửi, ACK và thời gian chờ.
- Nhận biết điều gì được bảo đảm ở tầng TCP và điều gì cần xác nhận ở tầng ứng dụng.
- Viết ví dụ cấu hình `SO_LINGER` và kiểm tra kết quả trên hệ điều hành mục tiêu.
- Phân tích FIN, RST, retransmission và trạng thái socket bằng Wireshark, tcpdump và công cụ hệ điều hành.

## 1. Điều gì xảy ra khi ứng dụng gọi close()?

TCP là giao thức song công. Mỗi đầu có thể gửi và nhận dữ liệu độc lập. Khi ứng dụng gọi `close()` trên một socket TCP, nó yêu cầu hệ điều hành giải phóng socket và kết thúc việc sử dụng kết nối theo ngữ nghĩa của nền tảng.

Ở thời điểm gọi `close()`, có thể vẫn còn dữ liệu trong hàng đợi gửi của kernel. Những byte này đã được ứng dụng ghi vào socket nhưng chưa chắc đã được peer TCP xác nhận. Cách hệ điều hành xử lý chúng phụ thuộc vào cấu hình linger và trạng thái kết nối.

Với cách đóng có trật tự:

1. TCP xử lý dữ liệu đã được xếp hàng gửi theo thứ tự.
2. Khi chiều gửi hoàn tất, TCP phát FIN để báo không còn byte nào được gửi tiếp.
3. Peer xác nhận FIN bằng ACK.
4. Peer có thể tiếp tục gửi dữ liệu ở chiều ngược lại trước khi tự gửi FIN.
5. Hai đầu hoàn tất quy trình đóng TCP theo các trạng thái FIN-WAIT, CLOSE-WAIT, LAST-ACK và TIME-WAIT.

FIN tiêu thụ một số thứ tự TCP. Khi peer nhận FIN, nó đọc được các byte đã đến trước FIN rồi sau đó nhận EOF ở chiều dữ liệu đó. FIN là tín hiệu kết thúc có trật tự; nó không tương đương với việc hủy kết nối ngay lập tức.

Tuy nhiên, `close()` không mặc định đợi ứng dụng bên kia đọc dữ liệu. ACK TCP chỉ xác nhận dữ liệu đã đến ngăn xếp TCP phía nhận, không chứng minh tiến trình peer đã lấy dữ liệu khỏi bộ đệm hoặc xử lý nghiệp vụ xong.

## 2. SO_LINGER là gì?

`SO_LINGER` là tùy chọn ở mức socket, thường được cấu hình bằng `setsockopt()` với mức `SOL_SOCKET`. Nó điều khiển hành vi chờ của thao tác đóng khi socket còn dữ liệu đang chờ gửi.

Trong API socket kiểu BSD/POSIX, tùy chọn này dùng cấu trúc `struct linger`:

~~~c
struct linger {
    int l_onoff;   /* bật hoặc tắt linger */
    int l_linger;  /* thời gian chờ */
};
~~~

- `l_onoff = 0`: tắt linger. Giá trị `l_linger` không được dùng.
- `l_onoff != 0` và `l_linger > 0`: bật linger với thời gian chờ dương.
- `l_onoff != 0` và `l_linger = 0`: bật linger với thời gian chờ bằng 0; thường yêu cầu đóng abortive.

Đơn vị thời gian thường là giây trong các API phổ biến, nhưng kiểu dữ liệu và một số chi tiết phụ thuộc nền tảng. Luôn kiểm tra tài liệu của hệ điều hành đang triển khai.

### Cấu hình bằng setsockopt()

Ví dụ C trên hệ thống có API socket kiểu POSIX:

~~~c
#include <sys/socket.h>
#include <unistd.h>
#include <stdio.h>

struct linger opt;
opt.l_onoff = 1;
opt.l_linger = 5;  /* chờ tối đa khoảng 5 giây */

if (setsockopt(fd, SOL_SOCKET, SO_LINGER,
               &opt, sizeof(opt)) == -1) {
    perror("setsockopt SO_LINGER");
}

/* Hành vi close phụ thuộc cấu hình linger và nền tảng */
if (close(fd) == -1) {
    perror("close");
}
~~~

Để yêu cầu đóng abortive trên các nền tảng hỗ trợ ngữ nghĩa thông dụng này, đặt `l_onoff = 1` và `l_linger = 0`. Để dùng hành vi mặc định, đặt `l_onoff = 0` hoặc không cấu hình tùy chọn nếu mặc định của hệ thống phù hợp.

Cần kiểm tra mã trả về của `setsockopt()`. Nếu tùy chọn không được hỗ trợ hoặc giá trị không hợp lệ, hệ điều hành có thể trả lỗi. Không nên giả định cấu hình đã có hiệu lực chỉ vì chương trình tiếp tục chạy.

## 3. Ba cách cấu hình và kết quả thường gặp

| Cấu hình | Hành vi close thường gặp | Hệ quả ở TCP |
|---|---|---|
| Linger tắt (`l_onoff = 0`) | `close()` trả về nhanh; kernel tiếp tục xử lý dữ liệu đã xếp hàng | Đóng có trật tự, FIN được gửi sau dữ liệu theo thứ tự |
| Linger bật, thời gian dương (`l_onoff = 1`, `l_linger > 0`) | `close()` có thể chờ đến khi dữ liệu được xác nhận hoặc hết thời gian | Thường cố gắng đóng có trật tự; timeout có thể dẫn đến mất dữ liệu còn lại hoặc kết thúc cưỡng bức tùy nền tảng |
| Linger bật, thời gian bằng 0 (`l_onoff = 1`, `l_linger = 0`) | `close()` thường không chờ hàng đợi gửi | Đóng abortive; dữ liệu chưa gửi bị bỏ và peer thường nhận RST |

Các dòng trên mô tả ngữ nghĩa phổ biến, không phải cam kết giống hệt nhau trên mọi hệ điều hành. Chi tiết về thời gian chờ, lỗi trả về, socket nonblocking và cách xử lý dữ liệu còn lại cần được kiểm tra trong tài liệu nền tảng.

## 4. Linger tắt: close trả về nhanh, TCP tiếp tục đóng có trật tự

Đây là hành vi mặc định thường gặp của socket TCP. Khi linger tắt, `close()` không đợi cho đến khi mọi byte đã gửi được peer xác nhận. Kernel tiếp tục xử lý dữ liệu đã xếp hàng, thực hiện truyền lại nếu cần và gửi FIN theo thứ tự sau dữ liệu.

Ví dụ:

1. Ứng dụng gọi `send()` để ghi một lượng dữ liệu vào socket.
2. `send()` trả về sau khi một phần hoặc toàn bộ dữ liệu được nhận vào bộ đệm gửi của kernel.
3. Ứng dụng gọi `close()`.
4. `close()` có thể trả về ngay.
5. TCP trong kernel tiếp tục gửi dữ liệu, xử lý ACK/retransmission và kết thúc chiều gửi bằng FIN khi thích hợp.

Do đó, việc `close()` trả về thành công không chứng minh peer đã nhận toàn bộ dữ liệu. Nó chỉ cho biết thao tác đóng ở phía cục bộ đã được xử lý theo ngữ nghĩa API.

Linger tắt phù hợp với nhiều ứng dụng thông thường vì không giữ luồng ứng dụng chờ mạng hoàn tất. Tuy nhiên, nếu ứng dụng cần biết peer đã nhận và xử lý một yêu cầu quan trọng, hãy thiết kế thông điệp ACK ở tầng ứng dụng trước khi đóng socket.

## 5. Linger dương: chờ có giới hạn

Khi bật SO_LINGER với thời gian dương, thao tác đóng có thể chờ dữ liệu đã xếp hàng được gửi và xác nhận bởi TCP phía bên kia. Nếu toàn bộ dữ liệu được xác nhận trước khi hết thời gian, thao tác đóng có thể hoàn tất sớm hơn giới hạn.

Ví dụ cấu hình thời gian chờ 5 giây:

~~~c
struct linger opt;
opt.l_onoff = 1;
opt.l_linger = 5;

setsockopt(fd, SOL_SOCKET, SO_LINGER,
           &opt, sizeof(opt));

close(fd);
~~~

Thời gian này là giới hạn chờ cho hành vi linger khi đóng socket. Nó không phải timeout chung cho `connect()`, `send()` hoặc `recv()`, cũng không phải bộ định thời retransmission của TCP.

### Nếu hết thời gian chờ thì sao?

Nếu peer hoặc đường truyền không xác nhận dữ liệu trước khi hết thời gian, `close()` có thể kết thúc mà dữ liệu còn lại chưa được xác nhận. Hệ điều hành có thể bỏ phần dữ liệu còn chờ hoặc kết thúc kết nối theo cách cưỡng bức. Chi tiết về việc gửi RST, giá trị lỗi và trạng thái socket sau timeout khác nhau giữa các nền tảng.

Vì vậy, linger dương không phải bảo đảm tuyệt đối rằng mọi byte sẽ đến peer. Nó chỉ giới hạn thời gian mà thao tác đóng chờ theo cơ chế của hệ điều hành.

### Tác động đến luồng xử lý ứng dụng

Nếu `close()` chờ mạng, thread gọi có thể bị chặn trong khoảng thời gian đó. Một server xử lý nhiều kết nối không nên vô tình để hàng loạt worker hoặc event loop chờ linger lâu, vì điều này có thể làm giảm khả năng phục vụ các kết nối khác.

Hãy chọn thời gian chờ dựa trên yêu cầu ứng dụng và ngân sách thời gian đóng. Nếu cần đóng không chặn, có thể dùng mô hình I/O bất đồng bộ hoặc để kernel tiếp tục xử lý sau khi ứng dụng đóng descriptor theo ngữ nghĩa nền tảng.

## 6. Linger bằng 0: abortive close và RST

Khi bật linger với `l_linger = 0`, nhiều hệ điều hành thực hiện **abortive close**. Thay vì chờ dữ liệu đang xếp hàng được gửi và hoàn tất quy trình FIN/ACK, TCP hủy phần dữ liệu chưa được chuyển giao và gửi RST để reset kết nối.

Ví dụ:

~~~c
struct linger opt;
opt.l_onoff = 1;
opt.l_linger = 0;

setsockopt(fd, SOL_SOCKET, SO_LINGER,
           &opt, sizeof(opt));

close(fd);
~~~

Tác động thường gặp:

- Dữ liệu còn trong hàng đợi gửi có thể bị loại bỏ.
- Kết nối kết thúc bằng RST thay vì quy trình FIN/ACK có trật tự.
- Peer có thể nhận lỗi reset, chẳng hạn `ECONNRESET` trên nhiều hệ thống POSIX hoặc lỗi tương ứng của Winsock.
- Dữ liệu chưa được ứng dụng peer đọc có thể bị mất khi kết nối bị reset.
- Ứng dụng không nên xem abortive close là cách gửi nhanh một FIN.

RST là tín hiệu reset kết nối. Nó không chờ peer xác nhận FIN và không tạo quá trình half-close. Peer thường nhận thấy kết nối bị reset khi thao tác đọc/ghi tiếp theo hoặc qua cơ chế báo lỗi của hệ điều hành.

### Khi nào abortive close có thể phù hợp?

Abortive close có thể hữu ích khi ứng dụng cần hủy phiên ngay lập tức, ví dụ một phiên không còn hợp lệ và dữ liệu đang chờ không được phép gửi tiếp. Nhưng đây là quyết định có hệ quả đối với peer. Dùng RST để thay thế graceful close trong một giao thức cần trao đổi hoàn tất có thể khiến peer mất phản hồi hoặc ghi nhận lỗi ngoài dự kiến.

Không nên bật linger bằng 0 chỉ để tránh TIME-WAIT hoặc làm `close()` trả về nhanh. TIME-WAIT là một phần bình thường của TCP; reset kết nối có thể làm mất dữ liệu và khiến ứng dụng peer xử lý lỗi.

## 7. Phân biệt FIN và RST

| Đặc điểm | FIN — đóng có trật tự | RST — reset |
|---|---|---|
| Ý nghĩa | Không gửi thêm dữ liệu theo một chiều | Hủy hoặc từ chối trạng thái kết nối |
| Dữ liệu đã xếp hàng | TCP xử lý theo thứ tự trước FIN nếu đóng graceful | Dữ liệu chưa được chuyển giao có thể bị bỏ |
| Phản hồi peer | Peer ACK FIN, có thể tiếp tục gửi chiều ngược lại | Peer nhận lỗi reset, không thực hiện handshake đóng FIN thông thường |
| Trạng thái | Có thể đi qua FIN-WAIT, CLOSE-WAIT, LAST-ACK, TIME-WAIT | Kết nối bị reset theo xử lý của TCP |
| Dùng với SO_LINGER | Mặc định hoặc linger dương thường hướng tới graceful close | Linger bật bằng 0 thường yêu cầu abortive close |

Ví dụ, nếu một client gửi yêu cầu HTTP rồi đóng bình thường, server có thể đọc hết dữ liệu đến FIN và gửi phản hồi ở chiều ngược lại. Nếu client abortive close ngay sau khi gửi yêu cầu, server có thể nhận reset thay vì một kết thúc có trật tự; dữ liệu hoặc phản hồi đang truyền có thể bị ảnh hưởng.

Cũng cần nhớ rằng FIN là kết thúc một chiều. Khi nhận FIN, peer vẫn có thể gửi dữ liệu theo chiều còn lại. RST hủy trạng thái kết nối, không cung cấp hành vi half-close như FIN.

## 8. close() và shutdown() khác nhau thế nào?

`close()` và `shutdown()` có mục đích khác nhau:

- `close()` giải phóng một descriptor hoặc socket handle theo quy tắc của hệ điều hành. Khi tham chiếu cuối cùng đến socket được đóng, TCP thực hiện quy trình kết thúc phù hợp với trạng thái và tùy chọn socket.
- `shutdown()` tắt một hoặc cả hai chiều truyền của socket, nhưng không nhất thiết giải phóng descriptor. Ứng dụng vẫn có thể đọc dữ liệu ở chiều còn lại sau khi chỉ shutdown chiều gửi.

Các chế độ shutdown thường gặp trong API POSIX:

| Lệnh | Ý nghĩa |
|---|---|
| `shutdown(fd, SHUT_RD)` | Không nhận thêm dữ liệu qua socket |
| `shutdown(fd, SHUT_WR)` | Không gửi thêm dữ liệu; TCP có thể gửi FIN sau dữ liệu đã xếp hàng |
| `shutdown(fd, SHUT_RDWR)` | Tắt cả chiều gửi và chiều nhận |

Một quy trình half-close có trật tự có thể như sau:

1. Client gửi xong yêu cầu.
2. Client gọi `shutdown(fd, SHUT_WR)` để thông báo không gửi thêm dữ liệu.
3. Server nhận EOF ở chiều client → server, xử lý yêu cầu và gửi phản hồi.
4. Client vẫn đọc phản hồi cho đến EOF.
5. Hai bên đóng socket theo giao thức ứng dụng.

SO_LINGER chủ yếu được quan sát qua hành vi đóng socket; một số tài liệu nền tảng mô tả tác động chờ của linger cả với `shutdown()`. Không nên suy rộng rằng mọi hệ điều hành xử lý hai API giống nhau. Hãy đọc tài liệu của nền tảng và thử nghiệm đúng kiểu socket đang dùng.

### Dữ liệu chưa đọc ở chiều nhận

Nếu ứng dụng đóng socket trong khi còn dữ liệu nhận chưa được đọc, một số ngăn xếp TCP có thể reset kết nối thay vì thực hiện đóng graceful như ứng dụng mong đợi. Chi tiết phụ thuộc hệ điều hành và trạng thái socket. Nếu cần đóng có trật tự, ứng dụng nên đọc hết dữ liệu cần thiết, dùng half-close khi phù hợp và tuân theo quy ước kết thúc của giao thức ứng dụng.

## 9. SO_LINGER không phải bảo đảm giao hàng ở tầng ứng dụng

Cần phân biệt ba mốc:

1. **Ứng dụng ghi dữ liệu thành công:** dữ liệu được API gửi nhận vào bộ đệm cục bộ; không có nghĩa dữ liệu đã ra mạng.
2. **TCP phía peer ACK dữ liệu:** ngăn xếp TCP phía nhận đã xác nhận byte; không có nghĩa tiến trình peer đã đọc hoặc xử lý byte.
3. **Ứng dụng peer xác nhận nghiệp vụ:** tiến trình peer đã nhận và xử lý thông điệp theo giao thức ứng dụng.

SO_LINGER điều khiển cách thao tác đóng chờ dữ liệu ở tầng socket/TCP. Nó không tạo xác nhận nghiệp vụ ở mốc thứ ba.

Ví dụ, một client gửi lệnh thanh toán rồi gọi `close()`. Kể cả khi linger dương chờ TCP ACK thành công, client vẫn chưa biết server đã ghi giao dịch vào cơ sở dữ liệu hay chưa. Để biết kết quả nghiệp vụ, giao thức ứng dụng phải có phản hồi xác nhận rõ ràng và có thể cần mã giao dịch để xử lý retry an toàn.

Không nên dùng SO_LINGER thay cho:
- ACK hoặc response ở tầng ứng dụng.
- Cơ chế retry có idempotency.
- Timeout của request/response.
- Xử lý lỗi và trạng thái giao dịch.

## 10. Phân biệt SO_LINGER với các timeout khác

| Tùy chọn/cơ chế | Điều khiển điều gì? | Không có nghĩa là |
|---|---|---|
| `SO_LINGER` | Hành vi chờ khi đóng socket có dữ liệu đang chờ gửi | Timeout cho mọi thao tác I/O hoặc xác nhận nghiệp vụ |
| `SO_SNDTIMEO` | Thời gian chờ của thao tác gửi bị chặn trên một số API | Thời gian chờ peer xác nhận toàn bộ dữ liệu lúc close |
| `SO_RCVTIMEO` | Thời gian chờ của thao tác nhận bị chặn | Thời gian tồn tại của kết nối |
| TCP retransmission timeout | Khi nào TCP truyền lại segment chưa được xác nhận | Thời hạn close do ứng dụng chọn |
| TCP keepalive | Phát hiện một peer có thể không còn phản hồi qua các probe | Bảo đảm dữ liệu ứng dụng đã được xử lý |
| Timeout tầng ứng dụng | Giới hạn thời gian chờ response hoặc hoàn tất nghiệp vụ | Cơ chế đóng socket ở tầng TCP |

Nếu ứng dụng cần giới hạn thời gian chờ response, hãy đặt timeout ở thao tác nhận hoặc tầng request/response. Nếu cần giới hạn thời gian `close()` chờ dữ liệu TCP, hãy hiểu và kiểm thử `SO_LINGER` trên hệ điều hành mục tiêu.

## 11. Khác biệt nền tảng và điều cần kiểm thử

Ngữ nghĩa tổng quát của SO_LINGER khá phổ biến, nhưng chi tiết triển khai không hoàn toàn đồng nhất.

### Linux và các hệ thống kiểu POSIX

Trên Linux, `struct linger` thường dùng hai trường số nguyên và `l_linger` được tính bằng giây. Tài liệu socket mô tả linger bật sẽ làm thao tác đóng chờ dữ liệu trong hàng đợi được gửi hoặc đến khi hết thời gian. Linger bằng 0 thường tạo abortive close và RST.

Cách xử lý khi timeout hết hạn, socket nonblocking, lỗi trả về và tương tác với `shutdown()` cần được xác nhận trên phiên bản kernel/thư viện đang chạy. Đừng dựa vào một phép đo trên Linux để suy ra hành vi của Windows hoặc macOS.

### Windows Winsock

Winsock dùng `SO_LINGER` với cấu trúc `linger` và thao tác `closesocket()`. Linger dương có thể làm thao tác đóng chờ trong socket blocking; trên socket nonblocking, việc đóng với linger dương có thể trả `WSAEWOULDBLOCK` theo quy tắc Winsock. Linger bằng 0 thường yêu cầu abortive close.

Ứng dụng Windows nên kiểm tra `closesocket()` và `WSAGetLastError()`, đặc biệt khi dùng socket nonblocking. Không nên giả định kết quả trả về và trạng thái handle giống hệt `close()` trên POSIX.

### BSD và macOS

Các hệ thống BSD/macOS cũng cung cấp SO_LINGER, nhưng thời gian chờ, chi tiết đóng và các tùy chọn TCP bổ sung có thể khác nhau. Kiểm tra man page và thử nghiệm trên phiên bản hệ điều hành đích là cần thiết.

### Checklist kiểm thử

Khi triển khai một ứng dụng cần kiểm soát close, hãy thử các trường hợp:

- Không cấu hình SO_LINGER và đóng khi hàng đợi gửi rỗng.
- Đóng ngay sau khi gửi lượng dữ liệu nhỏ.
- Đóng sau khi gửi lượng dữ liệu lớn hơn khả năng tức thời của đường truyền.
- Bật linger dương và để peer ACK bình thường.
- Bật linger dương nhưng làm peer ngừng đọc hoặc làm đường truyền mất gói.
- Bật linger bằng 0 và quan sát peer nhận RST.
- Gọi `shutdown(SHUT_WR)`, đọc phản hồi đến EOF rồi mới `close()`.
- Kiểm tra cả socket blocking và nonblocking nếu ứng dụng hỗ trợ chúng.

Ghi lại thời gian gọi close, giá trị trả về, lỗi hệ điều hành, trạng thái socket và các gói FIN/RST. Kiểm thử trên đúng nền tảng phát hành.

## 12. Quan sát bằng Wireshark, tcpdump và công cụ hệ điều hành

### Wireshark

Các display filter hữu ích:

- `tcp.flags.fin == 1` — tìm segment FIN.
- `tcp.flags.reset == 1` — tìm segment RST.
- `tcp.flags.ack == 1` — tìm segment có ACK.
- `tcp.analysis.retransmission` — tìm segment được phân tích là truyền lại.
- `tcp.stream == 0` — giới hạn vào một TCP stream cụ thể.

Một lần graceful close thường có FIN/ACK theo hai chiều. Abortive close thường thể hiện RST. Khi linger dương hết hạn, hãy xem kết nối có hoàn tất FIN/ACK hay bị kết thúc bằng RST, đồng thời so sánh với kết quả trả về của API.

### tcpdump

Có thể lưu lưu lượng TCP của một máy chủ để phân tích:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w linger-test.pcap 'host 192.0.2.10 and tcp'
~~~

Địa chỉ `192.0.2.10` thuộc dải dành cho tài liệu; thay bằng địa chỉ của máy thử nghiệm trong môi trường được phép. Mở file capture trong Wireshark và theo dõi:

- FIN có được gửi sau dữ liệu đã xếp hàng không.
- FIN có được ACK không.
- Có RST xuất hiện khi đóng abortive hoặc timeout không.
- Segment nào được truyền lại trước khi kết nối kết thúc.
- Thời gian từ lúc ứng dụng gọi close đến FIN/RST và lúc API trả về.

### Trạng thái socket

Trên Linux, `ss -tanp` có thể hiển thị trạng thái TCP và tiến trình sở hữu socket. Trên Windows, `netstat -ano` cho biết endpoint, trạng thái và PID. Những công cụ này giúp đối chiếu packet capture với trạng thái ở kernel, nhưng trạng thái có thể biến mất nhanh sau khi đóng.

Nếu close bị chặn do linger dương, ghi lại thời gian bắt đầu/kết thúc của lời gọi và so sánh với gói ACK hoặc RST. Không nên chỉ nhìn thời gian của close mà kết luận peer đã xử lý dữ liệu.

## 13. Những nhầm lẫn thường gặp

- **“close() thành công nghĩa là peer đã đọc dữ liệu.”** Sai. TCP ACK chỉ xác nhận dữ liệu đến ngăn xếp TCP peer; ứng dụng có thể chưa đọc.
- **“Linger tắt nghĩa là TCP bỏ dữ liệu đang chờ.”** Sai. Thông thường kernel tiếp tục gửi dữ liệu và đóng có trật tự sau đó.
- **“Linger dương bảo đảm tất cả dữ liệu được giao.”** Sai. Nó chỉ chờ có giới hạn; timeout hoặc lỗi mạng có thể khiến dữ liệu còn lại không được xác nhận.
- **“Linger bằng 0 chỉ làm close nhanh hơn.”** Sai. Nó thường tạo abortive close, bỏ dữ liệu chưa gửi và gửi RST.
- **“SO_LINGER là timeout của send().”** Sai. Nó điều khiển hành vi đóng; timeout gửi/nhận có cơ chế riêng.
- **“shutdown(SHUT_WR) giống close().”** Sai. Shutdown đóng một chiều truyền nhưng giữ socket để tiếp tục dùng chiều còn lại; close giải phóng descriptor/handle.
- **“RST tương đương FIN.”** Sai. FIN là đóng có trật tự; RST reset kết nối.
- **“SO_LINGER có hành vi giống nhau trên mọi hệ điều hành.”** Sai. Thời gian chờ, socket nonblocking và kết quả lỗi phụ thuộc nền tảng.

## 14. Tự kiểm tra

**Câu 1:** Khi `l_onoff = 0`, `close()` thường xử lý dữ liệu đã xếp hàng như thế nào?

**Trả lời:** Linger bị tắt nên close thường trả về nhanh. Kernel tiếp tục xử lý dữ liệu đã xếp hàng và thực hiện đóng TCP có trật tự theo khả năng của kết nối.

**Câu 2:** Khi bật SO_LINGER với `l_linger = 0`, peer thường quan sát thấy gì?

**Trả lời:** Abortive close thường bỏ dữ liệu chưa gửi và gửi RST. Peer có thể nhận lỗi reset thay vì EOF từ FIN.

**Câu 3:** Linger dương có bảo đảm ứng dụng peer đã xử lý thông điệp không?

**Trả lời:** Không. Nó có thể chờ TCP ACK từ ngăn xếp peer, nhưng ACK không chứng minh tiến trình ứng dụng đã đọc hoặc xử lý dữ liệu.

**Câu 4:** Vì sao `shutdown(SHUT_WR)` hữu ích trong giao thức request/response?

**Trả lời:** Client có thể báo không gửi thêm dữ liệu bằng FIN nhưng vẫn giữ chiều nhận để đọc phản hồi từ server cho đến EOF.

**Câu 5:** Nếu close chờ đến hết linger timeout rồi trả về, có thể kết luận mọi dữ liệu đã được gửi không?

**Trả lời:** Không. Timeout chỉ giới hạn thời gian chờ. Dữ liệu chưa được xác nhận có thể bị bỏ hoặc kết nối bị kết thúc theo cách triển khai.

**Câu 6:** Muốn biết server đã ghi một giao dịch thành công, SO_LINGER có đủ không?

**Trả lời:** Không. Cần phản hồi xác nhận ở tầng ứng dụng, gắn với định danh giao dịch và quy tắc retry phù hợp.

## Ghi nhớ

SO_LINGER điều khiển cách thao tác đóng chờ dữ liệu đang xếp hàng. Linger tắt thường cho phép close trả về nhanh trong khi kernel tiếp tục graceful close bằng FIN. Linger dương có thể chờ TCP ACK trong thời gian giới hạn; hết thời gian không bảo đảm dữ liệu đã đến. Linger bằng 0 thường thực hiện abortive close bằng RST và có thể làm mất dữ liệu chưa chuyển giao. `shutdown()` cho phép đóng riêng một chiều, còn `close()` giải phóng socket. Hãy kiểm thử ngữ nghĩa trên từng nền tảng và dùng xác nhận tầng ứng dụng khi cần biết peer đã xử lý dữ liệu.

