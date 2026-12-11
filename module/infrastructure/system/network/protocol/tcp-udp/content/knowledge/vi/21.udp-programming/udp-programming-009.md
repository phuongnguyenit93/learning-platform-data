# DatagramSocket, DatagramPacket và DatagramChannel trong Java

Java cung cấp hai nhóm API chính để làm việc với UDP: **DatagramSocket/DatagramPacket** trong gói java.net và **DatagramChannel** trong gói java.nio.channels. Cả hai đều gửi và nhận datagram độc lập, giữ ranh giới từng thông điệp và không cần handshake vận chuyển như TCP. Khác biệt chính nằm ở mô hình lập trình: DatagramSocket có API socket blocking quen thuộc; DatagramChannel hỗ trợ ByteBuffer, chế độ non-blocking và tích hợp với Selector để phục vụ nhiều socket trong một event loop.

Một ứng dụng UDP phải tự quyết định cách xử lý mất gói, phản hồi, trùng lặp, sai thứ tự và timeout. Java API cung cấp phương tiện gửi/nhận datagram, nhưng lời gọi send thành công không chứng minh máy nhận đã nhận hoặc xử lý dữ liệu. Bài học này trình bày vòng đời socket, cấu trúc packet, cách bind và trao đổi dữ liệu, cách kết nối một UDP socket với peer, cùng các lỗi thường gặp khi dùng buffer và khi triển khai server.

## 1. Chọn API nào?

| API | Mô hình | Phù hợp khi |
|---|---|---|
| DatagramSocket | Socket UDP truyền thống, thường blocking | Client/server đơn giản, request-response, công cụ nhỏ hoặc một số ít socket |
| DatagramPacket | Vật mang dữ liệu và địa chỉ nguồn/đích cho DatagramSocket | Gói payload, gửi một datagram hoặc nhận một datagram |
| DatagramChannel | Kênh UDP của Java NIO, dùng ByteBuffer | Non-blocking I/O, Selector, event loop hoặc tích hợp với kiến trúc NIO |
| MulticastSocket | Lớp mở rộng DatagramSocket cho IP multicast | Tham gia nhóm multicast và nhận datagram gửi đến nhóm |

DatagramSocket và DatagramChannel đều dựa trên UDP. DatagramChannel không biến UDP thành TCP; nó chỉ cung cấp giao diện I/O khác. Nếu cần một luồng byte có thứ tự và truyền lại tự động, hãy chọn TCP hoặc một giao thức tầng cao có các bảo đảm đó.

## 2. DatagramPacket biểu diễn một datagram

DatagramPacket là đối tượng mô tả dữ liệu gửi hoặc vùng nhớ nhận. Nó chứa:

- Mảng byte chứa payload.
- Offset bắt đầu trong mảng.
- Length của phần dữ liệu cần gửi hoặc sức chứa tối đa khi nhận.
- Địa chỉ IP và port đích khi gửi, hoặc địa chỉ nguồn và port nguồn sau khi nhận.

Một datagram UDP là một đơn vị riêng. Nếu ứng dụng gửi hai DatagramPacket, receiver nhận hai datagram riêng, không phải một luồng byte tự động nối lại như TCP.

### Tạo packet để gửi

~~~java
byte[] payload = "hello".getBytes(StandardCharsets.UTF_8);
InetAddress destination = InetAddress.getByName("127.0.0.1");
int destinationPort = 9000;

DatagramPacket packet = new DatagramPacket(
    payload,
    payload.length,
    destination,
    destinationPort
);
~~~

Địa chỉ và port trong packet xác định nơi gửi datagram. Độ dài packet là số byte thực tế trong payload, không nhất thiết bằng toàn bộ kích thước mảng.

### Nhận packet và đọc địa chỉ nguồn

~~~java
byte[] buffer = new byte[1200];
DatagramPacket packet = new DatagramPacket(buffer, buffer.length);

socket.receive(packet);

int receivedLength = packet.getLength();
InetAddress sourceAddress = packet.getAddress();
int sourcePort = packet.getPort();

String message = new String(
    packet.getData(),
    packet.getOffset(),
    receivedLength,
    StandardCharsets.UTF_8
);
~~~

Sau khi receive hoàn tất, packet chứa payload đã nhận cùng địa chỉ IP và port nguồn. Server thường dùng địa chỉ nguồn này để gửi phản hồi về đúng endpoint vừa gửi request.

### Offset và length

Không nên giả định payload luôn bắt đầu ở vị trí 0 của mảng. Khi xử lý DatagramPacket, dùng getOffset() và getLength() để xác định chính xác vùng byte hợp lệ. Khi gửi, length xác định số byte sẽ được gửi; phần còn lại của mảng không tự động được gửi.

## 3. DatagramSocket: tạo, bind, gửi và nhận

DatagramSocket quản lý một UDP socket. Constructor không tham số thường tạo socket và bind vào một port cục bộ do hệ điều hành chọn. Constructor nhận port hoặc SocketAddress cho phép ứng dụng bind vào endpoint cụ thể.

~~~java
// Bind vào port 9000 trên các địa chỉ IPv4 phù hợp.
DatagramSocket serverSocket = new DatagramSocket(9000);

// Hoặc tạo socket chưa bind rồi chỉ định địa chỉ cục bộ.
DatagramSocket socket = new DatagramSocket(null);
socket.bind(new InetSocketAddress("127.0.0.1", 9001));
~~~

Bind địa chỉ cụ thể giới hạn giao diện nhận. Bind wildcard cho phép nhận trên các giao diện phù hợp theo cấu hình IP và hệ điều hành. Khi triển khai dual-stack, cần kiểm tra riêng hành vi IPv4/IPv6 của môi trường.

### Server UDP tối giản

~~~java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.nio.charset.StandardCharsets;

public class UdpEchoServer {
    public static void main(String[] args) throws Exception {
        byte[] buffer = new byte[1200];

        try (DatagramSocket socket = new DatagramSocket(9000)) {
            System.out.println("UDP server listening on port 9000");

            while (true) {
                DatagramPacket request =
                    new DatagramPacket(buffer, buffer.length);

                socket.receive(request);

                String message = new String(
                    request.getData(),
                    request.getOffset(),
                    request.getLength(),
                    StandardCharsets.UTF_8
                );

                System.out.println(
                    "From " + request.getAddress()
                    + ":" + request.getPort()
                    + " -> " + message
                );

                byte[] responseBytes =
                    ("echo: " + message).getBytes(StandardCharsets.UTF_8);

                DatagramPacket response = new DatagramPacket(
                    responseBytes,
                    responseBytes.length,
                    request.getAddress(),
                    request.getPort()
                );

                socket.send(response);
            }
        }
    }
}
~~~

Server bind port 9000 rồi chờ datagram. Mỗi lần receive lấy một packet, xử lý payload và gửi phản hồi đến IP/port nguồn. Server không gọi listen hoặc accept như TCP. Nhiều client có thể gửi datagram đến cùng socket UDP đang bind.

### Client UDP tối giản

~~~java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.nio.charset.StandardCharsets;

public class UdpEchoClient {
    public static void main(String[] args) throws Exception {
        InetAddress serverAddress = InetAddress.getByName("127.0.0.1");
        byte[] requestBytes = "hello from Java".getBytes(StandardCharsets.UTF_8);

        try (DatagramSocket socket = new DatagramSocket()) {
            socket.setSoTimeout(2000);

            DatagramPacket request = new DatagramPacket(
                requestBytes,
                requestBytes.length,
                serverAddress,
                9000
            );
            socket.send(request);

            byte[] responseBuffer = new byte[1200];
            DatagramPacket response =
                new DatagramPacket(responseBuffer, responseBuffer.length);
            socket.receive(response);

            String reply = new String(
                response.getData(),
                response.getOffset(),
                response.getLength(),
                StandardCharsets.UTF_8
            );
            System.out.println("Server replied: " + reply);
        }
    }
}
~~~

Client dùng port nguồn do hệ điều hành chọn. setSoTimeout(2000) giới hạn thời gian chờ của receive; nếu không có datagram trước hạn, receive ném SocketTimeoutException. Timeout không tự gửi lại request. Nếu cần retry, ứng dụng phải định nghĩa số lần thử, backoff, request ID và cách tránh xử lý trùng.

Ví dụ dùng loopback để kiểm tra trên cùng máy. Khi thử qua mạng, thay địa chỉ server bằng IP hoặc hostname có thể truy cập và bảo đảm firewall cho phép UDP trên port đã chọn.

## 4. Lỗi quan trọng khi tái sử dụng DatagramPacket

Sau khi DatagramSocket.receive(packet) nhận datagram, getLength() phản ánh số byte nhận được. Giá trị length của packet cũng trở thành giới hạn nhận cho lần receive tiếp theo nếu tái sử dụng cùng packet.

Ví dụ buffer có sức chứa 1200 byte nhưng datagram đầu tiên chỉ dài 80 byte. Sau receive, packet có length 80. Nếu dùng lại packet mà không đặt lại length, datagram tiếp theo có thể bị cắt ở 80 byte.

~~~java
byte[] buffer = new byte[1200];
DatagramPacket packet = new DatagramPacket(buffer, buffer.length);

while (true) {
    packet.setLength(buffer.length); // Khôi phục sức chứa trước mỗi lần nhận.
    socket.receive(packet);

    int length = packet.getLength();
    process(packet.getData(), packet.getOffset(), length);
}
~~~

Đây là lỗi phổ biến vì chương trình vẫn chạy nhưng các datagram sau datagram ngắn đầu tiên có thể bị cắt. Nếu không muốn tái sử dụng packet, tạo packet mới với buffer và capacity đúng cho mỗi lần nhận.

### Buffer nhận quá nhỏ

Nếu datagram lớn hơn vùng nhận được cung cấp, phần vượt quá có thể bị cắt bỏ. DatagramPacket không cung cấp một cơ chế portable để lấy lại phần payload đã bị cắt sau lần receive đó. Vì vậy:

- Định nghĩa kích thước datagram tối đa trong giao thức ứng dụng.
- Cấp buffer đủ lớn cho giới hạn đó.
- Kiểm tra getLength() trước khi parse header hoặc payload.
- Từ chối thông điệp có độ dài không hợp lệ.
- Tránh datagram lớn đến mức gây phân mảnh IP trên đường truyền.

Không dùng một buffer lớn tùy tiện để chấp nhận mọi kích thước. Hãy giới hạn payload theo MTU và overhead thực tế của IPv4/IPv6, VPN, tunnel và mạng triển khai.

### Datagram rỗng

UDP cho phép datagram có payload 0 byte. Vì thế, một lần receive trả về packet length bằng 0 không có nghĩa peer đã đóng kết nối như EOF trên TCP. Giao thức ứng dụng phải quyết định datagram rỗng có hợp lệ hay không.

## 5. DatagramSocket connect không phải TCP connect

DatagramSocket có phương thức connect(InetAddress, port) hoặc connect(SocketAddress). Với UDP, connect chỉ gắn peer mặc định vào socket cục bộ:

- send có thể gửi đến peer đã chọn mà không cần chỉ địa chỉ đích trong từng packet.
- receive thường chỉ chấp nhận datagram từ peer đã kết nối; datagram từ nguồn khác bị lọc theo semantics của API.
- Socket có thể gắn với route và lỗi bất đồng bộ liên quan đến peer đó.

~~~java
try (DatagramSocket socket = new DatagramSocket()) {
    InetSocketAddress peer =
        new InetSocketAddress("127.0.0.1", 9000);
    socket.connect(peer);

    byte[] bytes = "hello".getBytes(StandardCharsets.UTF_8);
    DatagramPacket outgoing =
        new DatagramPacket(bytes, bytes.length);
    socket.send(outgoing);

    byte[] buffer = new byte[1200];
    DatagramPacket incoming =
        new DatagramPacket(buffer, buffer.length);
    socket.receive(incoming);
}
~~~

connect trên UDP không gửi SYN, không đợi SYN-ACK và không chứng minh server đang lắng nghe. Nó cũng không thêm ACK, retransmission, thứ tự hay congestion control. Nếu peer không tồn tại, lỗi ICMP có thể được báo bất đồng bộ ở một thao tác I/O sau đó tùy hệ điều hành.

Chỉ dùng UDP connect khi ứng dụng có một peer xác định hoặc muốn giới hạn nguồn datagram được nhận. Nếu socket cần giao tiếp với nhiều peer, dùng send(packet) với địa chỉ đích rõ ràng và receive để lấy nguồn.

## 6. DatagramChannel: UDP với Java NIO

DatagramChannel nằm trong java.nio.channels. Nó gửi và nhận datagram bằng ByteBuffer, hỗ trợ blocking và non-blocking mode, đồng thời có thể đăng ký với Selector.

Các thao tác thường dùng:

- open(): tạo channel.
- bind(SocketAddress): gắn địa chỉ cục bộ.
- send(ByteBuffer, SocketAddress): gửi một datagram đến peer.
- receive(ByteBuffer): nhận một datagram và trả về địa chỉ nguồn.
- connect(SocketAddress): đặt peer mặc định ở phía cục bộ.
- read(ByteBuffer) và write(ByteBuffer): dùng khi channel đã connect.
- configureBlocking(false): chuyển channel sang non-blocking mode.
- close(): giải phóng channel và socket liên quan.

### Ví dụ DatagramChannel blocking

~~~java
import java.net.InetSocketAddress;
import java.net.SocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.DatagramChannel;
import java.nio.charset.StandardCharsets;

public class NioUdpServer {
    public static void main(String[] args) throws Exception {
        try (DatagramChannel channel = DatagramChannel.open()) {
            channel.bind(new InetSocketAddress(9000));

            ByteBuffer buffer = ByteBuffer.allocate(1200);

            while (true) {
                buffer.clear();
                SocketAddress sender = channel.receive(buffer);

                if (sender == null) {
                    continue;
                }

                buffer.flip();
                byte[] received = new byte[buffer.remaining()];
                buffer.get(received);

                String message =
                    new String(received, StandardCharsets.UTF_8);
                System.out.println("From " + sender + ": " + message);

                ByteBuffer reply = ByteBuffer.wrap(
                    ("echo: " + message).getBytes(StandardCharsets.UTF_8)
                );
                channel.send(reply, sender);
            }
        }
    }
}
~~~

Trong blocking mode, receive chờ datagram. Sau khi nhận, ByteBuffer ở chế độ ghi; gọi flip() để chuyển sang chế độ đọc trước khi lấy payload. Sau khi xử lý xong, clear() để tái sử dụng buffer cho datagram kế tiếp.

### Quy tắc position và limit của ByteBuffer

DatagramChannel gửi các byte từ position hiện tại đến limit của source buffer như một datagram. Khi gửi thành công, position được cập nhật theo số byte đã gửi. Khi nhận, dữ liệu được ghi vào vùng từ position đến limit của destination buffer và position tăng theo số byte nhận được.

Trình tự thường gặp:

~~~java
buffer.clear();
SocketAddress sender = channel.receive(buffer);
if (sender != null) {
    buffer.flip();
    // Đọc payload từ position đến limit.
    buffer.clear();
}
~~~

Nếu destination buffer không đủ chỗ cho datagram, phần dữ liệu vượt quá bị loại bỏ. Không nên giả định lần receive kế tiếp sẽ nhận phần còn lại; UDP không chia một datagram thành nhiều lần đọc như TCP stream.

## 7. DatagramChannel connect và send/receive

DatagramChannel cũng hỗ trợ connect(peer). Sau khi connect:

- write(ByteBuffer) gửi datagram đến peer mặc định.
- read(ByteBuffer) nhận datagram từ peer đó.
- send/receive vẫn có thể dùng trước connect để chỉ rõ địa chỉ nguồn/đích.
- Không có handshake TCP hoặc xác nhận peer đang hoạt động.

~~~java
try (DatagramChannel channel = DatagramChannel.open()) {
    channel.connect(new InetSocketAddress("127.0.0.1", 9000));

    ByteBuffer outgoing = ByteBuffer.wrap(
        "request".getBytes(StandardCharsets.UTF_8)
    );
    channel.write(outgoing);

    ByteBuffer incoming = ByteBuffer.allocate(1200);
    int received = channel.read(incoming);

    if (received > 0) {
        incoming.flip();
        // Parse response trong vùng remaining().
    }
}
~~~

Trong blocking mode, read có thể chờ datagram. Trong non-blocking mode, read có thể trả 0 khi chưa có dữ liệu. Giá trị 0 cũng có thể tương ứng datagram rỗng; ứng dụng cần phân biệt ngữ cảnh và giao thức của mình.

## 8. Non-blocking DatagramChannel và Selector

Khi server cần phục vụ nhiều socket hoặc nhiều peer mà không dành một thread blocking cho mỗi socket, có thể dùng DatagramChannel với Selector:

1. Mở DatagramChannel.
2. Bind địa chỉ cục bộ.
3. Chuyển channel sang non-blocking mode.
4. Đăng ký OP_READ với Selector.
5. Khi selector báo socket có thể đọc, nhận datagram cho đến khi không còn datagram sẵn có.

~~~java
import java.net.InetSocketAddress;
import java.net.SocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.DatagramChannel;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.charset.StandardCharsets;
import java.util.Iterator;

public class NioUdpSelectorServer {
    public static void main(String[] args) throws Exception {
        try (Selector selector = Selector.open();
             DatagramChannel channel = DatagramChannel.open()) {

            channel.bind(new InetSocketAddress(9000));
            channel.configureBlocking(false);
            channel.register(selector, SelectionKey.OP_READ);

            ByteBuffer buffer = ByteBuffer.allocate(1200);

            while (true) {
                selector.select();

                Iterator<SelectionKey> iterator =
                    selector.selectedKeys().iterator();

                while (iterator.hasNext()) {
                    SelectionKey key = iterator.next();
                    iterator.remove();

                    if (!key.isValid() || !key.isReadable()) {
                        continue;
                    }

                    DatagramChannel ready =
                        (DatagramChannel) key.channel();

                    while (true) {
                        buffer.clear();
                        SocketAddress sender = ready.receive(buffer);
                        if (sender == null) {
                            break;
                        }

                        buffer.flip();
                        byte[] bytes = new byte[buffer.remaining()];
                        buffer.get(bytes);

                        String message =
                            new String(bytes, StandardCharsets.UTF_8);
                        byte[] response =
                            ("echo: " + message).getBytes(StandardCharsets.UTF_8);

                        ready.send(ByteBuffer.wrap(response), sender);
                    }
                }
            }
        }
    }
}
~~~

Trong non-blocking mode, receive trả null khi hiện không có datagram sẵn có. Vòng lặp đọc đến null giúp xử lý các datagram đang chờ mà không block. Ví dụ trên minh họa mô hình; server production cần xử lý IOException, giới hạn số datagram mỗi lượt, xác thực payload, quản lý backpressure và dừng event loop có kiểm soát.

Nếu send trong non-blocking mode không gửi được ngay, DatagramChannel có thể gửi 0 byte. Ứng dụng có thể cần xếp datagram vào hàng đợi gửi và đăng ký OP_WRITE khi cần; không được bỏ qua dữ liệu mà vẫn đánh dấu đã gửi thành công.

## 9. Timeout và xử lý mất datagram

Với DatagramSocket, setSoTimeout đặt thời gian chờ cho receive:

~~~java
socket.setSoTimeout(1500);
try {
    socket.receive(packet);
} catch (SocketTimeoutException timeout) {
    // Không có datagram đến trước hạn.
}
~~~

Timeout này chỉ giới hạn một lần receive blocking. Nó không tự retransmit datagram, không xác nhận peer đã chết và không áp dụng như deadline tổng cho nhiều bước xử lý.

DatagramChannel không dùng setSoTimeout như DatagramSocket. Ứng dụng NIO thường dùng Selector.select(timeout), deadline theo đồng hồ đơn điệu hoặc timer của event loop để giới hạn thời gian chờ.

Nếu cần reliability ở tầng ứng dụng, thiết kế thông điệp nên có:

- Message ID hoặc sequence number.
- ACK phản hồi để xác nhận theo một định nghĩa rõ ràng.
- Timeout và retry budget.
- Backoff có jitter.
- Cơ chế chống xử lý trùng khi nhận retransmission.
- Hạn sử dụng để bỏ thông điệp đến quá muộn.

Đừng retry vô hạn hoặc gửi lại ngay lập tức. Nhiều client cùng retry có thể tạo bão lưu lượng và làm server quá tải.

## 10. Kích thước datagram, MTU và giới hạn buffer

Java cho phép ứng dụng tạo payload datagram lớn, nhưng kích thước tối đa về mặt API không phải kích thước nên dùng trên mọi mạng. Datagram quá lớn có thể làm IP phân mảnh. Nếu một fragment bị mất, toàn bộ datagram có thể không được giao lên UDP; một số firewall hoặc đường hầm còn chặn fragment.

Quy tắc thực tế:

- Chọn payload phù hợp MTU đường đi, tính cả IP header, UDP header và encapsulation.
- Tránh phụ thuộc vào fragment để truyền dữ liệu quan trọng.
- Nếu dữ liệu lớn, chia thành các message ứng dụng có ID, index và tổng kích thước; đặt giới hạn số mảnh và thời gian ghép.
- Kiểm tra kích thước trước khi parse để tránh cấp phát bộ nhớ không kiểm soát.
- Xử lý datagram bị cắt do buffer nhỏ như một thông điệp không hợp lệ hoặc không đầy đủ.

Không có một kích thước payload tối ưu chung cho mọi mạng. Hãy đo trên mạng thực tế và cân nhắc IPv4/IPv6, VPN, tunnel, Wi-Fi và đường truyền di động.

## 11. Lỗi và bảo mật khi nhận UDP

UDP không có handshake để kiểm tra port đích trước khi gửi. Send thành công ở phía Java chỉ cho biết hệ điều hành chấp nhận thao tác gửi theo API. Datagam vẫn có thể bị mất, bị firewall chặn hoặc đến port không có listener.

Một số lưu ý khi triển khai:

- Kiểm tra địa chỉ nguồn và port, nhưng không coi IP nguồn là danh tính đã xác thực vì UDP source address có thể bị giả mạo.
- Với thông điệp nhạy cảm, dùng xác thực và integrity protection ở tầng ứng dụng hoặc giao thức bảo mật phù hợp như DTLS.
- Giới hạn kích thước packet, tốc độ gửi, số phiên và bộ nhớ cấp phát.
- Tránh phản hồi lớn cho request rất nhỏ từ nguồn chưa xác thực để giảm nguy cơ amplification.
- Không parse trực tiếp các trường độ dài hoặc offset mà chưa kiểm tra bounds.
- Xử lý SocketException và IOException theo trạng thái socket; không nuốt lỗi rồi tiếp tục dùng một socket có thể đã hỏng.

Nếu ứng dụng cần bảo mật, reliability, congestion control và multiplexing, hãy đánh giá giao thức đã được kiểm chứng thay vì tự xây dựng mọi cơ chế trên DatagramSocket.

## 12. Chẩn đoán bằng công cụ mạng và log Java

### Kiểm tra socket đang bind

Trên Linux:

~~~bash
ss -lunp
~~~

Trên Windows PowerShell:

~~~powershell
Get-NetUDPEndpoint
netstat -ano -p udp
~~~

Xác nhận tiến trình Java đang bind đúng địa chỉ và port. Socket bind vào loopback chỉ nhận traffic từ máy cục bộ; socket bind wildcard nhận trên các giao diện phù hợp.

### Bắt datagram

Trên Linux:

~~~bash
sudo tcpdump -nn -i any 'udp port 9000'
~~~

Trong Wireshark, dùng display filter:

~~~text
udp.port == 9000
udp.srcport == 9000
udp.dstport == 9000
~~~

Kiểm tra IP nguồn/đích, port nguồn/đích, UDP length, payload và thời điểm. So sánh capture ở client và server:

- Có packet ở client nhưng không thấy ở server: kiểm tra route, firewall, NAT, interface và điểm capture.
- Có packet ở server nhưng Java không log: kiểm tra bind address, port, socket buffer, thread nhận và lỗi parse.
- Server gửi response nhưng client không nhận: kiểm tra địa chỉ/port đích phản hồi, firewall chiều về và timeout.
- Packet đến nhưng payload bị cắt: kiểm tra kích thước DatagramPacket hoặc ByteBuffer và giới hạn datagram của giao thức.

### Log ứng dụng nên có

- Địa chỉ và port local/remote.
- Message ID hoặc sequence number nếu giao thức có dùng.
- Độ dài datagram và loại message.
- Thời điểm nhận, xử lý và gửi phản hồi.
- Timeout, số lần retry và nguyên nhân bỏ packet.
- Exception class và mã lỗi gốc.

Packet capture cho biết datagram xuất hiện tại điểm quan sát; nó không chứng minh Java đã đọc hoặc xử lý payload. Cần đối chiếu log và metric ứng dụng để xác định packet dừng ở tầng nào.

## 13. Quy trình triển khai một Java UDP service

1. **Chọn API:** DatagramSocket cho luồng blocking đơn giản; DatagramChannel nếu cần NIO, non-blocking hoặc Selector.
2. **Chọn endpoint:** xác định IPv4/IPv6, địa chỉ bind, port và peer; không dùng địa chỉ wildcard làm địa chỉ đích.
3. **Định nghĩa protocol:** message type, version, length, ID, sequence và encoding; quy định rõ byte order.
4. **Giới hạn kích thước:** xác định payload tối đa và cấp buffer phù hợp; tránh fragment IP không cần thiết.
5. **Quản lý packet/buffer:** dùng getOffset/getLength cho DatagramPacket; dùng flip/clear đúng cách cho ByteBuffer; đặt lại packet length khi tái sử dụng.
6. **Quản lý thời gian:** setSoTimeout cho receive blocking hoặc Selector timeout/deadline cho NIO.
7. **Định nghĩa độ tin cậy:** nếu cần, thêm ACK, retry có giới hạn, backoff và chống trùng.
8. **Bảo vệ service:** xác thực nguồn theo giao thức, giới hạn tốc độ, kích thước, phiên và hàng đợi.
9. **Đóng tài nguyên:** dùng try-with-resources hoặc đóng socket/channel khi service dừng.
10. **Kiểm thử lỗi mạng:** mô phỏng mất, trùng, đảo thứ tự, datagram quá lớn, timeout và peer không hoạt động.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| DatagramSocket tạo kết nối giống TCP. | Nó tạo UDP socket; không có TCP handshake hoặc reliable connection. |
| DatagramPacket là một luồng byte. | Nó mô tả một datagram cùng payload và địa chỉ liên quan. |
| DatagramSocket.send trả về nghĩa là server đã nhận. | Nó chỉ cho biết thao tác gửi được hệ điều hành chấp nhận ở phía cục bộ. |
| DatagramSocket.connect gửi SYN đến peer. | UDP connect chỉ đặt peer mặc định và lọc nguồn ở socket cục bộ. |
| Có thể tái sử dụng DatagramPacket mà không cần đặt lại length. | receive cập nhật length; cần setLength(buffer.length) trước lần nhận tiếp theo nếu dùng lại packet. |
| DatagramChannel.receive có thể đọc phần còn lại của datagram ở lần sau. | Một lần receive lấy một datagram; phần vượt quá buffer bị loại bỏ. |
| DatagramChannel non-blocking luôn nhận được packet khi selector báo đọc. | receive có thể trả null nếu không còn datagram sẵn có; event loop cần xử lý đúng. |
| UDP timeout tự động gửi lại dữ liệu. | Timeout chỉ báo hết thời gian chờ; retry phải do ứng dụng định nghĩa. |

## 15. Ghi nhớ

- DatagramSocket là API UDP blocking quen thuộc; DatagramPacket chứa payload, offset, length và địa chỉ nguồn/đích.
- DatagramChannel là API Java NIO cho UDP, dùng ByteBuffer và hỗ trợ non-blocking I/O với Selector.
- UDP giữ ranh giới datagram nhưng không tự bảo đảm giao hàng, thứ tự, chống trùng hay retransmission.
- DatagramSocket.connect và DatagramChannel.connect chỉ cấu hình peer ở phía cục bộ; chúng không thực hiện handshake TCP.
- Khi nhận packet, dùng đúng offset và length. Nếu tái sử dụng DatagramPacket, đặt lại length bằng sức chứa buffer trước mỗi lần receive.
- ByteBuffer cần clear trước khi nhận, flip trước khi đọc và xử lý đúng position/limit.
- Buffer nhỏ hơn datagram có thể làm mất phần payload vượt quá; hãy giới hạn kích thước message theo giao thức và MTU thực tế.
- setSoTimeout giới hạn receive của DatagramSocket; DatagramChannel thường dùng Selector timeout hoặc deadline của ứng dụng.
- Nếu cần ACK, retry, thứ tự hoặc chống trùng, ứng dụng phải định nghĩa message ID, timeout và chính sách xử lý.
- Luôn đóng socket/channel, kiểm tra lỗi I/O và đối chiếu packet capture với log ứng dụng khi chẩn đoán.

### Tự kiểm tra

1. DatagramPacket chứa những thông tin nào ngoài mảng byte payload?
2. Vì sao một UDP server dùng DatagramSocket gọi bind và receive mà không cần listen hoặc accept?
3. DatagramSocket.connect khác TCP connect ở điểm nào?
4. Một packet nhận đầu tiên dài 60 byte. Vì sao phải gọi setLength(buffer.length) trước lần receive tiếp theo nếu tái sử dụng DatagramPacket?
5. DatagramChannel nhận dữ liệu vào ByteBuffer. Vai trò của clear(), flip() và position là gì?
6. Vì sao DatagramChannel non-blocking có thể trả null từ receive dù socket đã từng báo readable?
7. setSoTimeout có tự động retransmit request UDP khi hết hạn không? Nếu cần retry, ứng dụng cần bổ sung gì?
8. Nếu Wireshark thấy datagram đến server nhưng ứng dụng Java không xử lý, hãy nêu các lớp cần kiểm tra.
