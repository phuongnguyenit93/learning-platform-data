# Đọc đủ khung, xử lý nhiều khung và khung chưa hoàn chỉnh

TCP cung cấp một luồng byte có thứ tự, không cung cấp ranh giới message. Một lần gọi send() ở bên gửi không tương ứng bắt buộc với một lần recv() ở bên nhận. Dữ liệu của một message có thể bị chia qua nhiều lần đọc; ngược lại, một lần đọc có thể chứa nhiều message nối tiếp nhau. Ứng dụng phải định nghĩa framing và duy trì trạng thái parser để biết khi nào đã nhận đủ một khung (frame).

Ví dụ, client gửi hai message liên tiếp là HELLO và WORLD. Server có thể nhận cả mười byte trong một lần recv(), nhận hai lần năm byte, hoặc nhận theo nhiều mảnh với kích thước bất kỳ. Nếu một header dài bốn byte chỉ đến được hai byte, server phải giữ hai byte đó và chờ phần còn lại. Nếu payload đã đến đủ nhưng phía sau còn một frame khác, parser phải tiếp tục xử lý frame tiếp theo từ cùng buffer.

Bài học này tập trung vào cách thiết kế định dạng khung, đọc đủ header và payload, xử lý nhiều frame trong một buffer, giữ lại frame chưa hoàn chỉnh, phát hiện EOF giữa frame, kiểm soát kích thước và triển khai parser cho cả socket blocking lẫn non-blocking.

## 1. Vì sao TCP cần framing?

TCP đánh số byte trong luồng và đảm bảo byte được giao theo thứ tự nếu kết nối hoạt động bình thường. TCP không biết ứng dụng đang gửi một lệnh, một JSON document, một bản ghi hay một tệp. Nó chỉ chuyển byte.

Giả sử ứng dụng gửi:

~~~text
send("HELLO")
send("WORLD")
~~~

Receiver có thể quan sát một trong các cách sau:

~~~text
recv() lần 1: "HELLOWORLD"
~~~

~~~text
recv() lần 1: "HELLO"
recv() lần 2: "WORLD"
~~~

~~~text
recv() lần 1: "HE"
recv() lần 2: "LLOWOR"
recv() lần 3: "LD"
~~~

Các kết quả này đều hợp lệ. Ranh giới giữa các lần send() không được bảo toàn trong TCP stream. Một TCP segment cũng không phải là một message ứng dụng: segment có thể được chia, gộp hoặc tái truyền mà ứng dụng không nhìn thấy ranh giới đó.

Nếu ứng dụng gọi recv(fd, buffer, 1024, 0), lời gọi có thể trả về bất kỳ số byte dương nào đang có sẵn, tối đa 1024 byte. Nó không chờ cho đủ 1024 byte và cũng không tự biết một message đã hoàn chỉnh.

**Framing** là quy tắc của tầng ứng dụng để xác định điểm bắt đầu và kết thúc của từng message trong luồng byte. Parser đọc byte, nhận diện frame hoàn chỉnh, chuyển frame cho logic ứng dụng và giữ lại phần byte chưa đủ để tạo frame tiếp theo.

## 2. Ba kiểu framing phổ biến

Có ba cách cơ bản để phân định ranh giới message:

| Kiểu framing | Cách xác định kết thúc | Phù hợp khi |
|---|---|---|
| Độ dài cố định | Mỗi frame có số byte đã biết | Bản ghi đơn giản, cấu trúc cố định |
| Delimiter | Một chuỗi byte đánh dấu kết thúc | Dòng văn bản, giao thức dòng |
| Length-prefix | Header khai báo số byte của payload | Message nhị phân hoặc có kích thước thay đổi |

Không có kiểu nào tốt nhất cho mọi ứng dụng. Cần chọn theo loại dữ liệu, khả năng tương thích, giới hạn kích thước và cách xử lý lỗi.

### Khung có độ dài cố định

Nếu mỗi record luôn dài 16 byte, parser có thể phát một frame sau mỗi 16 byte. Cách này đơn giản và không cần header độ dài.

~~~text
Frame 1: [ 16 bytes ]
Frame 2: [ 16 bytes ]
Frame 3: [ 16 bytes ]
~~~

Nhược điểm là không linh hoạt khi payload có độ dài thay đổi. Nếu thêm trường mới hoặc thay đổi cấu trúc, hai đầu phải phối hợp phiên bản.

### Khung kết thúc bằng delimiter

Với giao thức dòng, ký tự newline có thể đánh dấu cuối message:

~~~text
LOGIN alice\n
PING\n
QUIT\n
~~~

Parser tích lũy byte cho đến khi thấy delimiter. Nếu payload có thể chứa newline, giao thức cần quy tắc escaping, quoting hoặc encoding để phân biệt newline dữ liệu với newline kết thúc frame.

### Khung có length-prefix

Một header cố định khai báo độ dài payload:

~~~text
+----------------------+----------------------+
| Length (4 bytes)     | Payload (Length bytes)|
+----------------------+----------------------+
~~~

Ví dụ, Length = 5 nghĩa là sau header có năm byte payload. Parser trước tiên phải nhận đủ bốn byte header, giải mã độ dài, kiểm tra giới hạn, rồi mới chờ đủ payload.

Length-prefix phù hợp với message nhị phân có kích thước thay đổi. Header phải có quy tắc rõ ràng về byte order, độ rộng trường, độ dài tính payload hay toàn frame, và cách xử lý phiên bản.

## 3. Đọc đủ một frame không có nghĩa gọi recv() đúng một lần

Với TCP blocking socket, một helper có thể lặp recv() cho đến khi lấy đủ số byte yêu cầu. Ví dụ:

~~~c
#include <errno.h>
#include <stddef.h>
#include <sys/types.h>
#include <sys/socket.h>

/*
 * Trả về:
 *   1  nếu đã đọc đủ length byte
 *   0  nếu peer đóng có trật tự trước khi đủ dữ liệu
 *  -1  nếu có lỗi hệ thống
 */
int recv_exact(int fd, void *buffer, size_t length) {
    unsigned char *p = buffer;
    size_t received = 0;

    while (received < length) {
        ssize_t n = recv(fd, p + received, length - received, 0);

        if (n > 0) {
            received += (size_t)n;
            continue;
        }

        if (n == 0) {
            return 0; /* EOF trước khi đủ length byte */
        }

        if (errno == EINTR) {
            continue;
        }

        return -1;
    }

    return 1;
}
~~~

Helper này minh họa cách đọc đủ byte trên blocking socket. Trong chương trình thật, cần xử lý riêng timeout, hủy thao tác và lỗi khác. Nếu socket non-blocking, EAGAIN/EWOULDBLOCK không phải lỗi kết nối; parser phải lưu tiến độ rồi chờ sự kiện đọc tiếp theo.

Đọc đủ header và payload thường là hai bước:

1. Đọc đủ header.
2. Kiểm tra length trong header.
3. Đọc đủ payload theo length đã xác nhận.

Không được cấp phát payload theo một length chưa kiểm tra. Header có thể bị hỏng, peer có thể gửi length cực lớn hoặc client độc hại có thể cố làm server giữ bộ nhớ quá mức.

## 4. Ví dụ length-prefix bốn byte

Giả sử giao thức dùng header unsigned 32-bit theo network byte order. Trường này chỉ biểu diễn số byte payload, không bao gồm chính bốn byte header.

~~~text
Byte 0       Byte 1       Byte 2       Byte 3
+------------+------------+------------+------------+
|             Payload length (uint32)               |
+------------+------------+------------+------------+
|                 Payload bytes ...                 |
~~~

Ví dụ payload dài 5 byte:

~~~text
Length = 5
Payload = HELLO

Wire bytes:
00 00 00 05 48 45 4C 4C 4F
~~~

Khi nhận, chuyển trường từ network byte order sang host byte order:

~~~c
#include <stdint.h>
#include <arpa/inet.h>

uint32_t network_length;
uint32_t payload_length = ntohl(network_length);
~~~

Không ép con trỏ byte bất kỳ thành uint32_t rồi dereference nếu chưa bảo đảm căn chỉnh và cách biểu diễn phù hợp. Cách an toàn là memcpy bốn byte vào biến uint32_t rồi gọi ntohl().

~~~c
uint32_t network_length;
memcpy(&network_length, header, sizeof(network_length));
uint32_t payload_length = ntohl(network_length);
~~~

Nếu giao thức dùng signed integer, varint hoặc header có version/type, parser phải áp dụng đúng đặc tả đó. Không nên tự suy ra length từ cách byte tình cờ xuất hiện trong payload.

## 5. Đọc một frame length-prefix trên blocking socket

Ví dụ dưới đây giả định header dài bốn byte, length tính payload, và payload tối đa 1 MiB. Helper recv_exact() được định nghĩa ở phần trước.

~~~c
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <arpa/inet.h>

#define MAX_PAYLOAD (1024u * 1024u)

int receive_one_frame(int fd) {
    unsigned char header[4];
    int rc = recv_exact(fd, header, sizeof(header));

    if (rc == 0) {
        /* EOF trước khi nhận header: đóng kết nối bình thường nếu chưa có frame dang dở. */
        return 0;
    }
    if (rc < 0) {
        return -1;
    }

    uint32_t network_length;
    memcpy(&network_length, header, sizeof(network_length));
    uint32_t length = ntohl(network_length);

    if (length > MAX_PAYLOAD) {
        /* Header không hợp lệ hoặc peer vượt giới hạn giao thức. */
        return -2;
    }

    unsigned char *payload = malloc(length == 0 ? 1 : length);
    if (payload == NULL) {
        return -1;
    }

    rc = recv_exact(fd, payload, length);
    if (rc <= 0) {
        free(payload);
        /* EOF ở đây là EOF giữa frame: frame không hoàn chỉnh. */
        return rc == 0 ? -3 : -1;
    }

    process_payload(payload, length);
    free(payload);
    return 1;
}
~~~

Đây là đoạn mã minh họa; process_payload() là hàm của ứng dụng và cần được định nghĩa riêng. Với payload dài 0 byte, không có byte payload nào cần đọc; chương trình vẫn có thể chuyển một frame rỗng hợp lệ cho tầng ứng dụng.

Một chi tiết quan trọng: EOF trước byte đầu tiên của header có thể là đóng kết nối sau khi mọi frame trước đó đã hoàn tất. Nhưng EOF sau khi đã nhận một phần header hoặc payload là **EOF giữa frame**, tức stream kết thúc không đúng cấu trúc giao thức. Hai trường hợp cần được ghi nhận khác nhau.

## 6. Một lần recv() có thể chứa nhiều frame

Parser không được dừng sau khi lấy được một frame nếu buffer hiện tại còn byte. Ví dụ ba frame được nối liền trong stream:

~~~text
+---------+---------+---------+
| Frame A | Frame B | Frame C |
+---------+---------+---------+
~~~

Một lần recv() có thể trả toàn bộ ba frame. Parser cần:

1. Kiểm tra buffer có đủ header của frame hiện tại chưa.
2. Đọc length và xác thực.
3. Kiểm tra buffer có đủ toàn bộ payload chưa.
4. Nếu đủ, phát frame cho ứng dụng và dịch vị trí đọc qua frame đó.
5. Lặp lại từ frame tiếp theo khi buffer còn byte.
6. Nếu thiếu header hoặc payload, giữ nguyên byte còn lại và chờ thêm dữ liệu.

~~~mermaid
flowchart TD
    A["Byte mới được thêm vào buffer"] --> B{"Đủ header?"}
    B -->|Chưa| H["Giữ buffer, chờ recv tiếp"]
    B -->|Đủ| C["Đọc length và kiểm tra giới hạn"]
    C --> D{"Đủ header + payload?"}
    D -->|Chưa| H
    D -->|Đủ| E["Tách một frame hoàn chỉnh"]
    E --> F["Chuyển frame cho ứng dụng"]
    F --> G{"Buffer còn byte?"}
    G -->|Có| B
    G -->|Không| I["Chờ dữ liệu tiếp theo"]
~~~

Nếu parser chỉ xử lý một frame rồi xóa toàn bộ buffer, các frame B và C trong ví dụ sẽ bị mất. Nếu parser giả định buffer luôn kết thúc đúng ranh giới frame, frame bị chia qua hai lần recv() sẽ bị báo lỗi sai.

## 7. Buffer tích lũy và vị trí đọc

Một parser stream thường cần một vùng buffer cùng hai vị trí:

- **read_offset:** vị trí byte đầu tiên chưa được tiêu thụ.
- **write_offset:** vị trí ngay sau byte cuối cùng đã nhận.

Số byte đang có là write_offset - read_offset. Khi parse thành công một frame, tăng read_offset theo tổng độ dài header và payload. Khi buffer đã tiêu thụ hết, có thể đặt cả hai offset về 0. Nếu phần chưa đọc nằm gần cuối vùng nhớ, có thể compact dữ liệu về đầu hoặc dùng ring buffer.

~~~text
Buffer trước khi parse:
0                   read_offset              write_offset
|-----------------------|------------------------|
| bytes đã tiêu thụ     | byte còn chờ parse     |
|-----------------------|------------------------|

Sau khi lấy một frame:
0                              read_offset       write_offset
|----------------------------------|----------------|
| frame đã tiêu thụ                | byte còn lại   |
|----------------------------------|----------------|
~~~

Không cần copy payload nhiều lần nếu parser có thể chuyển quyền sở hữu vùng nhớ hoặc dùng slice an toàn. Tuy nhiên, nếu ứng dụng giữ tham chiếu đến buffer sau khi parser compact hoặc ghi thêm dữ liệu, nội dung slice có thể bị ghi đè. Quyền sở hữu bộ nhớ cần được xác định rõ.

Với ring buffer, dữ liệu của một header hoặc payload có thể chạy qua cuối mảng rồi quay về đầu. Parser phải hỗ trợ đọc hai đoạn hoặc copy header nhỏ vào vùng tạm trước khi giải mã.

## 8. Xử lý header chưa hoàn chỉnh

Header cũng có thể bị chia. Với header bốn byte, receiver có thể nhận:

~~~text
recv #1: 00 00
recv #2: 00 05 48 45
recv #3: 4C 4C 4F
~~~

Sau lần đầu, parser chỉ có hai byte header và chưa thể biết length. Sau lần hai, parser đã có đủ bốn byte header và hai byte payload. Sau lần ba, payload đủ năm byte.

Parser phải giữ header qua các lần đọc, không được reset state chỉ vì một recv() kết thúc. Việc thiếu byte hiện tại là trạng thái bình thường của stream, không phải lỗi giao thức.

Một state machine đơn giản:

| Trạng thái | Điều kiện | Hành động |
|---|---|---|
| NEED_HEADER | Chưa đủ 4 byte | Chờ thêm byte |
| NEED_HEADER | Đủ 4 byte | Giải mã length, kiểm tra giới hạn |
| NEED_PAYLOAD | Chưa đủ length byte | Chờ thêm byte |
| NEED_PAYLOAD | Đủ length byte | Phát frame, chuyển về NEED_HEADER |
| ERROR | Length không hợp lệ hoặc EOF giữa frame | Đóng/reset kết nối theo chính sách |

## 9. Xử lý nhiều frame và frame dở trong cùng buffer

Giả sử buffer hiện có:

~~~text
[Frame A hoàn chỉnh][Frame B hoàn chỉnh][một phần header của Frame C]
~~~

Parser cần phát A và B, rồi giữ lại phần header của C. Lần recv() tiếp theo có thể bổ sung phần còn lại của header C và payload C. Không được coi việc buffer kết thúc giữa header là lỗi nếu kết nối vẫn mở.

Tương tự:

~~~text
[Frame A hoàn chỉnh][header C hoàn chỉnh][một phần payload C]
~~~

Parser phát A, đọc length của C, xác nhận payload chưa đủ rồi giữ header và phần payload hiện có. Khi dữ liệu mới đến, tiếp tục từ đúng offset.

Một nguyên tắc hữu ích: **parser chỉ tiêu thụ byte khi đã xác định được một đơn vị hoàn chỉnh hoặc khi đặc tả cho phép loại bỏ byte đó**. Byte thuộc frame chưa hoàn chỉnh phải được giữ lại.

## 10. Parser incremental cho non-blocking socket

Với non-blocking socket, không thể gọi recv_exact() rồi chờ trong một vòng lặp. Nếu chưa có đủ dữ liệu, recv() trả EAGAIN/EWOULDBLOCK. Event loop sẽ thông báo socket readable khi có thêm dữ liệu.

Parser incremental duy trì state giữa các lần callback:

~~~text
state:
    buffer
    read_offset
    write_offset
    expected_payload_length (chưa biết nếu header chưa đủ)

on_readable(socket):
    lặp:
        n = recv(socket, vùng trống trong buffer)
        nếu n > 0:
            write_offset += n
            parse_available_frames()
            tiếp tục đọc
        nếu n == 0:
            nếu còn byte chưa parse:
                báo EOF giữa frame
            nếu không:
                báo peer đóng chiều gửi
            kết thúc
        nếu errno == EINTR:
            thử lại
        nếu errno == EAGAIN hoặc EWOULDBLOCK:
            kết thúc callback và chờ sự kiện tiếp
        nếu lỗi khác:
            đóng hoặc xử lý kết nối theo chính sách

parse_available_frames():
    trong khi còn byte:
        nếu chưa đủ header:
            dừng, giữ byte
        length = decode_header()
        nếu length vượt giới hạn:
            báo lỗi giao thức
        nếu chưa đủ header + payload:
            dừng, giữ byte
        phát một frame
        tăng read_offset qua frame
    compact hoặc xoay ring buffer nếu cần
~~~

Trong edge-triggered epoll, đọc đến EAGAIN thường là cần thiết để không bỏ lỡ dữ liệu đã có trong socket. Tuy nhiên, ứng dụng phải giới hạn lượng CPU và bộ nhớ mỗi connection để một client gửi liên tục không chiếm hết event loop. Có thể dùng budget byte/frame mỗi vòng và lên lịch xử lý tiếp nếu vẫn còn dữ liệu trong buffer ứng dụng.

## 11. Giới hạn độ dài là yêu cầu an toàn

Length-prefix cho phép parser biết cần bao nhiêu byte, nhưng cũng tạo bề mặt tấn công nếu không giới hạn. Peer có thể gửi header khai báo payload hàng gigabyte rồi không gửi phần còn lại, khiến server giữ socket và bộ nhớ trong thời gian dài.

Các biện pháp cần có:

- Đặt MAX_FRAME_SIZE rõ ràng theo giao thức.
- Từ chối length vượt giới hạn trước khi cấp phát.
- Đặt timeout cho thời gian hoàn thành header và payload.
- Giới hạn tổng bộ nhớ đang giữ cho mỗi kết nối và toàn server.
- Giới hạn số frame chưa xử lý trong hàng đợi ứng dụng.
- Áp dụng backpressure khi worker xử lý chậm.
- Đóng kết nối khi frame sai định dạng hoặc vi phạm chính sách.

Nếu giao thức có nhiều loại frame, mỗi loại có thể có giới hạn riêng. Ví dụ frame điều khiển có thể tối đa 4 KiB, còn frame dữ liệu lớn có thể tối đa 1 MiB. Không nên dùng một giới hạn quá lớn chỉ để hỗ trợ một trường hợp hiếm.

## 12. EOF ở ranh giới frame và EOF giữa frame

TCP FIN đóng chiều gửi một cách có trật tự. Khi toàn bộ byte đã nhận được đọc hết, recv() trả 0. Parser phải xem vị trí hiện tại:

- **EOF ở ranh giới frame:** không còn byte dang dở; peer đã kết thúc luồng gửi hợp lệ.
- **EOF giữa header:** đã nhận một phần header nhưng chưa đủ để xác định frame.
- **EOF giữa payload:** đã đọc header và một phần payload nhưng chưa đủ length.

Ví dụ:

~~~text
Hợp lệ:
[Frame A][Frame B] FIN

Không hoàn chỉnh:
[Frame A][00 00] FIN

Không hoàn chỉnh:
[Length = 100][50 byte payload] FIN
~~~

Nếu giao thức yêu cầu peer gửi đủ frame trước khi đóng, EOF giữa header hoặc payload là lỗi framing. Ứng dụng không nên tự thêm byte 0 hoặc phát phần payload thiếu như một frame hoàn chỉnh.

Với một số giao thức, đóng chiều gửi có thể là tín hiệu kết thúc message cuối cùng, nhưng quy tắc đó phải được định nghĩa rõ. Không nên dựa vào FIN như delimiter ngầm nếu giao thức cần hỗ trợ nhiều message hoặc kết nối được tái sử dụng.

## 13. Delimiter framing và delimiter bị chia qua nhiều lần đọc

Với framing dòng, delimiter cũng có thể bị chia giữa các lần recv(). Ví dụ delimiter CRLF:

~~~text
recv #1: "HELLO\r"
recv #2: "\nWORLD\r\n"
~~~

Parser phải giữ byte CR cuối của lần đầu để nhận ra delimiter CRLF sau khi byte LF đến. Tương tự, delimiter nhiều byte như 0x1E 0x1F có thể xuất hiện qua ranh giới buffer.

Nếu payload có thể chứa delimiter, giao thức cần escaping hoặc length-prefix. Nếu không, parser có thể kết thúc frame quá sớm và phần còn lại bị hiểu thành frame mới.

Với delimiter đơn byte, thuật toán tìm kiếm tuyến tính thường đủ tốt. Với delimiter dài hoặc dữ liệu lớn, có thể dùng thuật toán tìm chuỗi như KMP hoặc giữ lại số byte cuối tối đa bằng delimiter length trừ một để kiểm tra tiếp ở lần đọc sau.

## 14. Vì sao không nên dùng timeout im lặng làm framing?

Một số giao thức cũ coi khoảng im lặng giữa hai lần gửi là ranh giới message. Cách này dễ sai trên TCP:

- TCP có thể chia một message thành nhiều segment cách nhau do congestion control hoặc retransmission.
- Network delay có thể tạo khoảng dừng lớn giữa các byte.
- Nagle, delayed ACK và scheduling có thể thay đổi thời điểm packet đến.
- Hai message có thể được gửi sát nhau và không có khoảng im lặng phân biệt.

Timeout vẫn hữu ích để phát hiện một frame bị treo quá lâu hoặc peer ngừng gửi. Nhưng timeout nên là chính sách lỗi/đóng kết nối, không phải quy tắc duy nhất để xác định message boundary, trừ khi giao thức được thiết kế rõ ràng cho mô hình đó.

## 15. Partial send cũng cần được xử lý

Framing chỉ đúng nếu bên gửi tạo ra stream byte đúng định dạng. send() trên TCP có thể chấp nhận ít byte hơn yêu cầu. Nếu ứng dụng bỏ phần chưa gửi rồi chuyển sang frame kế tiếp, stream sẽ bị hỏng.

Một helper gửi đủ byte trên blocking socket:

~~~c
int send_all(int fd, const void *buffer, size_t length) {
    const unsigned char *p = buffer;
    size_t sent = 0;

    while (sent < length) {
        ssize_t n = send(fd, p + sent, length - sent, 0);

        if (n > 0) {
            sent += (size_t)n;
            continue;
        }

        if (n == -1 && errno == EINTR) {
            continue;
        }

        return -1;
    }

    return 0;
}
~~~

Trên non-blocking socket, khi send() trả EAGAIN, ứng dụng phải giữ phần byte chưa gửi trong output queue và chờ writable event. Không được gửi frame tiếp theo trước phần còn lại của frame hiện tại nếu hai frame thuộc cùng một stream và giao thức yêu cầu thứ tự.

Nếu nhiều thread cùng gọi send() trên một TCP socket, byte từ các lời gọi có thể xen kẽ tùy cách đồng bộ và hệ điều hành. Muốn giữ framing, nên có một writer duy nhất hoặc khóa/queue bảo đảm mỗi frame được đưa vào stream theo thứ tự nguyên vẹn ở tầng ứng dụng.

## 16. Nhiều frame đang chờ và backpressure

Một client có thể gửi frame nhanh hơn tốc độ server xử lý. Parser có thể đọc nhiều frame hoàn chỉnh, nhưng nếu chuyển tất cả vào queue không giới hạn, bộ nhớ sẽ tăng không ngừng.

Thiết kế nên giới hạn:

- Số frame chờ xử lý trên mỗi connection.
- Tổng byte trong input buffer.
- Tổng byte trong application work queue.
- Số request đang chạy đồng thời.
- Thời gian một frame được phép nằm chờ.

Khi queue đạt ngưỡng, server có thể tạm ngừng đọc socket để TCP receive window giảm và tạo backpressure về sender. Nếu tiếp tục đọc mọi byte rồi chỉ xếp vào queue không giới hạn, backpressure của TCP không còn bảo vệ bộ nhớ ứng dụng.

Với giao thức có multiplexing nhiều request trên cùng kết nối, cần thêm request ID và quy tắc tương quan response. TCP bảo đảm thứ tự byte, nhưng ứng dụng có thể xử lý request song song và trả response theo thứ tự khác nếu giao thức cho phép. Nếu giao thức yêu cầu response theo thứ tự gửi, cần giữ hàng đợi phát response tương ứng.

## 17. Versioning và loại frame

Một header thực tế thường chứa thêm trường version, type hoặc flags:

~~~text
+---------+---------+----------------------+------------------+
| Version | Type    | Payload length       | Payload          |
| 1 byte  | 1 byte  | 4 bytes               | N bytes          |
+---------+---------+----------------------+------------------+
~~~

Ví dụ:

- Version cho biết phiên bản định dạng.
- Type xác định payload là request, response, ping hoặc control frame.
- Flags biểu diễn tùy chọn như compression hoặc checksum ứng dụng.
- Length cho biết kích thước payload.

Parser phải xác thực version và type trước khi chuyển payload cho handler. Type không hợp lệ có thể là lỗi giao thức. Không nên bỏ qua một type lạ trừ khi đặc tả quy định rõ cách tương thích tiến/lùi.

Nếu hỗ trợ compression, giới hạn cần áp dụng cả kích thước nén và kích thước sau giải nén để tránh dữ liệu nở quá lớn. Nếu có checksum ở tầng ứng dụng, cần định nghĩa rõ checksum bao gồm header, payload hay cả hai.

## 18. Kiểm thử parser bằng các kiểu chia byte

Parser cần được kiểm thử độc lập với cách TCP tình cờ chia dữ liệu. Một test có thể cung cấp cùng một chuỗi byte theo nhiều cách khác nhau:

1. Toàn bộ stream trong một chunk.
2. Mỗi byte một chunk.
3. Header chia đôi.
4. Payload chia thành nhiều chunk.
5. Hai hoặc nhiều frame trong cùng chunk.
6. Một frame hoàn chỉnh cộng với một phần header frame tiếp theo.
7. Một frame hoàn chỉnh cộng với một phần payload frame tiếp theo.
8. EOF ở ranh giới frame.
9. EOF giữa header.
10. EOF giữa payload.

Ví dụ stream:

~~~text
Frame A: 00 00 00 03 41 42 43
Frame B: 00 00 00 02 58 59

Combined:
00 00 00 03 41 42 43 00 00 00 02 58 59
~~~

Các cách phân đoạn cần cho cùng kết quả logic:

~~~text
Test 1: [toàn bộ 13 byte]
Test 2: [1 byte] [1 byte] ... [1 byte]
Test 3: [00 00] [00 03 41] [42 43 00 00 00 02] [58 59]
Test 4: [Frame A + 2 byte đầu của Frame B] [phần còn lại của Frame B]
~~~

Mọi cách phân đoạn hợp lệ phải phát đúng hai payload ABC và XY theo thứ tự. Parser không được phát frame sớm, làm mất byte hoặc phát một frame hai lần.

## 19. Chẩn đoán lỗi framing

Khi hai đầu kết nối TCP giao tiếp được nhưng ứng dụng báo message thiếu hoặc sai định dạng, cần kiểm tra:

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| Parser chờ mãi payload | Length khai báo quá lớn, sender chưa gửi đủ hoặc frame bị cắt | Log header, length, byte đã nhận và deadline |
| Hai message bị gộp thành một | Ứng dụng giả định một recv() bằng một message | Kiểm tra parser và framing |
| Một message bị tách thành nhiều phần | Ứng dụng giả định recv() trả đủ frame | Kiểm tra partial-read handling |
| Mất frame tiếp theo | Parser xóa toàn bộ buffer sau khi xử lý một frame | Kiểm tra read_offset và phần byte dư |
| Frame bị lệch sau một message | Length tính sai, byte order sai hoặc parser tiêu thụ sai số byte | Dump byte header và đối chiếu wire format |
| Kết nối đóng khi parser đang chờ | Peer đóng giữa frame hoặc ứng dụng timeout | Kiểm tra EOF, FIN, RST và log sender |
| Bộ nhớ tăng theo thời gian | Buffer/queue không giới hạn hoặc peer khai báo length lớn | Theo dõi occupancy và áp dụng giới hạn |

Packet capture giúp thấy byte stream và TCP segment, nhưng Wireshark có thể hiển thị reassembled TCP stream theo cách dễ đọc hơn. Khi phân tích, cần phân biệt ranh giới segment với ranh giới frame ứng dụng. Không nên kết luận parser sai chỉ vì một frame trải qua nhiều segment.

## 20. Những hiểu lầm thường gặp

- **Một lần send() luôn tạo một lần recv():** không đúng. TCP không bảo toàn ranh giới lời gọi.
- **Một TCP segment là một frame ứng dụng:** không đúng. Segment là đơn vị của TCP; frame do giao thức ứng dụng định nghĩa.
- **recv() chờ đủ số byte yêu cầu:** không đúng. Nó có thể trả dữ liệu hiện có ít hơn độ dài buffer.
- **Buffer kết thúc giữa frame là lỗi ngay:** không đúng khi kết nối vẫn mở. Parser phải giữ byte và chờ tiếp.
- **Một recv() chứa nhiều frame thì chỉ cần xử lý frame đầu:** không đúng. Phải tiếp tục parse byte dư trong buffer.
- **EOF lúc nào cũng là đóng bình thường:** không đúng. EOF giữa header hoặc payload là frame không hoàn chỉnh nếu giao thức yêu cầu đủ frame.
- **Length-prefix an toàn vì length do peer gửi:** không đúng. Phải xác thực length và giới hạn cấp phát.
- **Timeout có thể thay thế framing:** không đáng tin cậy vì độ trễ mạng và lịch gửi thay đổi.
- **TCP ACK chứng minh ứng dụng đã xử lý frame:** không đúng. ACK chỉ xác nhận byte ở tầng TCP; ứng dụng cần response nghiệp vụ nếu cần.
- **Non-blocking socket không cần buffer parser:** không đúng. Parser phải giữ trạng thái giữa các callback và lần recv().

## 21. Ghi nhớ

- TCP là byte stream; ranh giới send(), recv() và TCP segment không phải ranh giới message.
- Framing xác định điểm bắt đầu/kết thúc của frame bằng độ dài cố định, delimiter hoặc length-prefix.
- Với length-prefix, đọc đủ header trước, giải mã length theo byte order đã định nghĩa, kiểm tra giới hạn rồi mới đọc payload.
- Một lần recv() có thể chứa nhiều frame; parser phải lặp cho đến khi buffer không còn frame hoàn chỉnh.
- Một frame có thể trải qua nhiều lần recv(); giữ byte header/payload chưa đủ và tiếp tục ở lần đọc sau.
- Parser incremental cần trạng thái, read/write offset và buffer được giới hạn.
- EOF ở ranh giới frame có thể là đóng bình thường; EOF giữa header/payload là frame không hoàn chỉnh.
- Partial send cũng phải được xử lý; không bỏ phần byte chưa gửi và không để nhiều writer làm xen kẽ frame.
- Backpressure và giới hạn queue bảo vệ bộ nhớ khi sender gửi nhanh hơn tốc độ xử lý.
- Kiểm thử parser bằng nhiều cách chia chunk để chứng minh kết quả không phụ thuộc cách TCP phân đoạn.
- Packet capture cho biết TCP segment; cần tái lắp stream để đối chiếu với frame ứng dụng.

Khi triển khai giao thức trên TCP, hãy định nghĩa framing trước khi viết logic message. Parser phải đọc đủ header và payload, phát tất cả frame hoàn chỉnh đang có, giữ phần frame dở cho lần đọc tiếp theo và phân biệt EOF hợp lệ với EOF giữa frame. Những quy tắc này giúp ứng dụng xử lý đúng dù TCP chia hoặc gộp byte theo bất kỳ cách nào.
