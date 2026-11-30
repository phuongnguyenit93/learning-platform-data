# BindException và địa chỉ hoặc cổng không khả dụng

Khi Netty khởi động một TCP server, lời gọi `ServerBootstrap.bind(...)` yêu cầu hệ điều hành gắn socket lắng nghe vào một địa chỉ IP và cổng cụ thể. Nếu hệ điều hành không thể thực hiện yêu cầu đó, `ChannelFuture` của thao tác bind sẽ thất bại. Nguyên nhân thường gặp là cổng đã có tiến trình khác sử dụng, địa chỉ IP không thuộc máy hiện tại, ứng dụng không có quyền bind hoặc cấu hình mạng của môi trường chạy không khớp với địa chỉ được chọn.

`java.net.BindException` là một dạng `SocketException`. Thông báo của nó phụ thuộc hệ điều hành và có thể được bọc trong exception khác khi Netty báo lỗi. Vì vậy, khi xử lý sự cố, cần xem cả địa chỉ bind, cổng, trạng thái `ChannelFuture` và exception gốc.

Với UDP, Netty cũng bind một địa chỉ cục bộ, thường qua `Bootstrap` và `NioDatagramChannel`. Các nguyên nhân như cổng bị chiếm, IP không tồn tại hoặc thiếu quyền vẫn có thể xảy ra. Tuy nhiên, UDP không có trạng thái TCP `LISTEN`; khi kiểm tra hệ điều hành, cần tìm socket UDP thay vì chỉ lọc các socket TCP đang lắng nghe.

## Hiểu đúng lỗi bind

Bind là bước tạo socket lắng nghe tại một địa chỉ cục bộ. Nó diễn ra trước khi server nhận kết nối từ client. Một lỗi bind thường xuất hiện ngay lúc khởi động hoặc lúc ứng dụng tạo thêm listener.

| Thông báo thường gặp | Nguyên nhân có thể có | Hướng kiểm tra |
|---|---|---|
| `Address already in use` | Một socket khác đang chiếm tổ hợp địa chỉ và cổng; ứng dụng có thể đã khởi tạo listener hai lần | Tìm tiến trình đang LISTEN và kiểm tra vòng đời server |
| `Cannot assign requested address` | Địa chỉ IP cấu hình không được gán cho interface trong network namespace hiện tại | Kiểm tra IP của máy, container hoặc pod; xác nhận địa chỉ bind |
| `Permission denied` hoặc `Operation not permitted` | Tài khoản chạy ứng dụng không có quyền bind cổng hoặc bị giới hạn bởi chính sách hệ điều hành | Kiểm tra quyền, capability và chính sách mạng |
| `Address family not supported` hoặc lỗi tương tự | Địa chỉ IPv4/IPv6 không tương thích với socket hoặc cấu hình hệ thống | Kiểm tra họ địa chỉ và cấu hình IPv4/IPv6 |

Các chuỗi trên chỉ là gợi ý chẩn đoán. Cùng một nguyên nhân có thể tạo thông báo khác nhau giữa Windows, Linux, macOS và các phiên bản hệ điều hành. Hãy dựa vào exception gốc cùng trạng thái socket để kết luận.

Không nhầm lỗi bind của server với lỗi kết nối outbound. `bind()` thiết lập địa chỉ cục bộ cho socket; `connect()` yêu cầu kết nối tới máy từ xa. Nếu stack trace cho thấy lỗi phát sinh khi client gọi `connect`, cần kiểm tra đường mạng, địa chỉ đích và việc cấp phát cổng nguồn thay vì chỉ tìm listener của server.

## Xác định chính xác địa chỉ mà Netty đang bind

Một địa chỉ socket gồm địa chỉ IP và cổng. Hai tiến trình thường không thể cùng lắng nghe trên cùng một tổ hợp địa chỉ và cổng trong cùng network namespace, trừ khi hệ điều hành và cách cấu hình socket cho phép một chế độ chia sẻ cụ thể.

Các dạng địa chỉ dưới đây có ý nghĩa khác nhau:

| Địa chỉ | Ý nghĩa |
|---|---|
| `127.0.0.1` | Chỉ lắng nghe trên loopback IPv4; máy khác không thể kết nối trực tiếp qua interface mạng |
| `0.0.0.0` | Lắng nghe trên mọi interface IPv4 khả dụng |
| `::1` | Chỉ lắng nghe trên loopback IPv6 |
| `::` | Địa chỉ wildcard IPv6; khả năng nhận cả IPv4 phụ thuộc cấu hình hệ điều hành và socket |
| `192.0.2.10` | Lắng nghe trên đúng địa chỉ IPv4 đó; địa chỉ phải thực sự được gán cho interface phù hợp |

Ví dụ, ứng dụng chạy trong container thường cần bind vào `0.0.0.0` bên trong container để có thể nhận lưu lượng được chuyển tiếp từ cổng host. Bind vào `127.0.0.1` bên trong container chỉ mở listener trên loopback của container. Ngược lại, nếu ứng dụng chỉ phục vụ tiến trình cùng máy, bind vào loopback có thể là lựa chọn phù hợp và giới hạn bề mặt truy cập.

Đừng giả định `localhost` luôn là IPv4. Tên này có thể phân giải thành `127.0.0.1`, `::1` hoặc nhiều địa chỉ tùy cấu hình. Nếu cần một interface cụ thể, hãy cấu hình địa chỉ IP đã xác nhận trên môi trường chạy. Không bind vào IP public hoặc IP của máy khác nếu IP đó không được gán cho interface cục bộ.

## Đọc kết quả bind trong Netty

`ServerBootstrap.bind(...)` trả về `ChannelFuture`, vì thao tác bind là bất đồng bộ. Khi thành công, channel đã có địa chỉ cục bộ và sẵn sàng nhận kết nối. Khi thất bại, `cause()` chứa lỗi cần ghi log và xử lý.

```java
InetSocketAddress bindAddress =
        new InetSocketAddress("0.0.0.0", 8080);

ChannelFuture bindFuture = bootstrap.bind(bindAddress);
bindFuture.addListener((ChannelFutureListener) future -> {
    if (future.isSuccess()) {
        log.info("Netty server listening at {}",
                future.channel().localAddress());
    } else {
        log.error("Cannot bind Netty server to {}",
                bindAddress, future.cause());
    }
});

// Chỉ chờ đồng bộ trên thread khởi động, không chờ bên trong EventLoop.
bindFuture.sync();
```

Trong ví dụ, listener ghi lại kết quả khi thao tác hoàn tất. `sync()` giúp thread khởi động chờ bind xong và ném lỗi nếu future thất bại. Không gọi `sync()` hoặc một thao tác chờ tương tự từ chính EventLoop đang phải xử lý future; chặn EventLoop có thể làm pipeline ngừng tiến triển và gây deadlock.

Khi ghi log, nên giữ exception đầy đủ thay vì chỉ ghi `getMessage()`. Nếu framework khởi động bọc `BindException` trong `ChannelException` hoặc exception khác, stack trace và chuỗi `cause` giúp xác định lỗi gốc. Đồng thời ghi lại địa chỉ bind sau khi chuẩn hóa, cổng cấu hình, môi trường chạy và tên instance để phân biệt nhiều listener.

## Quy trình chẩn đoán

### 1. Xác nhận cổng đang được sử dụng

Trước hết, lấy đúng cổng từ cấu hình thực tế của tiến trình. Sau đó tìm socket đang ở trạng thái LISTEN trên máy hoặc network namespace chạy Netty.

Trên Windows PowerShell:

```powershell
Get-NetTCPConnection -LocalPort 8080 -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess

Get-Process -Id <PID>
```

Với UDP trên Windows, dùng:

```powershell
Get-NetUDPEndpoint -LocalPort 9000 |
    Select-Object LocalAddress, LocalPort, OwningProcess
```

Nếu cần kiểm tra bằng `netstat`, có thể dùng:

```powershell
netstat -ano | findstr :8080
```

Trên Linux:

```bash
sudo ss -ltnp 'sport = :8080'
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
```

Với UDP trên Linux:

```bash
sudo ss -lunp 'sport = :9000'
sudo lsof -nP -iUDP:9000
```

Các lệnh này giúp xác định tiến trình sở hữu socket và địa chỉ mà nó đang lắng nghe. Hãy kiểm tra cả địa chỉ cụ thể lẫn wildcard. Một listener trên `0.0.0.0:8080` có thể chiếm cổng cho mọi interface IPv4, nên một listener khác trên `127.0.0.1:8080` thường cũng không thể bind độc lập trên cùng namespace.

Nếu tìm thấy tiến trình khác, xác định nó có phải instance cũ của chính ứng dụng, một service khác hay tiến trình do môi trường triển khai quản lý. Chỉ dừng tiến trình sau khi xác nhận chủ sở hữu và ảnh hưởng của thao tác; không kết thúc tiến trình chỉ dựa vào số PID xuất hiện trong kết quả.

### 2. Kiểm tra ứng dụng có bind nhiều lần hay không

Lỗi `Address already in use` có thể xuất hiện dù không có ứng dụng bên ngoài nào chiếm cổng. Một số lỗi vòng đời thường gặp là:

- Hàm khởi tạo server được gọi hai lần trong cùng tiến trình.
- Nhiều bean hoặc module cùng tạo `ServerBootstrap` và dùng chung một cổng cấu hình.
- Cơ chế retry tạo listener mới trong khi channel của lần trước vẫn mở.
- Bài kiểm thử hoặc hot reload khởi động instance mới trước khi instance cũ đóng listener.
- Nhiều replica chạy trực tiếp trên cùng network namespace và cùng bind một địa chỉ, cổng.

Kiểm tra nơi gọi hàm khởi động, nơi lưu `Channel` đang lắng nghe và thứ tự shutdown. Một server nên có một chủ sở hữu vòng đời rõ ràng. Khi cần khởi động lại, đóng channel cũ và chờ `closeFuture()` hoặc future đóng hoàn tất trước khi tạo listener thay thế.

### 3. Xác minh địa chỉ IP tồn tại trong môi trường chạy

Nếu thông báo gần với `Cannot assign requested address`, so sánh địa chỉ cấu hình với interface thực tế. Kiểm tra bên trong đúng môi trường của tiến trình: máy chủ, container hoặc pod. Địa chỉ có trên host chưa chắc có trong network namespace của container.

Trên Linux có thể xem interface bằng:

```bash
ip address
```

Nếu ứng dụng cần nhận kết nối qua nhiều interface IPv4, cân nhắc bind vào `0.0.0.0`. Nếu chỉ cần một interface, bind vào IP cụ thể đã xác minh. Với IPv6, kiểm tra địa chỉ `::` hoặc địa chỉ cụ thể có được hỗ trợ và có chính sách dual-stack phù hợp hay không.

Trong môi trường container, phân biệt cổng bên trong container với cổng được publish trên host. Hai ứng dụng trong hai container khác nhau có thể cùng dùng một cổng nội bộ, nhưng hai container thường không thể publish cùng một cổng host trên cùng địa chỉ host. Cần kiểm tra cả cấu hình bind của ứng dụng lẫn cấu hình ánh xạ cổng của runtime.

### 4. Kiểm tra quyền bind cổng

Trên nhiều hệ thống Unix, các cổng thấp hơn `1024` bị giới hạn cho tiến trình có quyền phù hợp, chẳng hạn quyền quản trị hoặc capability `CAP_NET_BIND_SERVICE`. Một ứng dụng chạy bằng tài khoản thường có thể bind cổng cao nhưng thất bại khi bind cổng thấp.

Ưu tiên chạy ứng dụng với quyền tối thiểu cần thiết. Một cách triển khai phổ biến là để Netty bind vào cổng cao trong container hoặc tiến trình ứng dụng, sau đó dùng reverse proxy, load balancer hoặc cơ chế chuyển tiếp cổng để cung cấp cổng bên ngoài theo yêu cầu. Nếu môi trường bắt buộc bind trực tiếp cổng thấp, cấu hình capability phù hợp và xác minh quyền tại runtime thay vì mặc định chạy toàn bộ ứng dụng bằng quyền root.

### 5. Kiểm tra cấu hình IPv4, IPv6 và network namespace

Một hostname có thể phân giải thành địa chỉ thuộc họ IPv4 hoặc IPv6. Socket và môi trường chạy có thể không hỗ trợ họ địa chỉ đó theo cách ứng dụng mong đợi. Hãy ghi lại địa chỉ số sau khi phân giải, xác nhận interface tương ứng và thử bind bằng địa chỉ cụ thể để cô lập vấn đề.

Đối với server chỉ cần IPv4, dùng địa chỉ IPv4 rõ ràng như `0.0.0.0` hoặc IP interface đã xác minh. Đối với server IPv6, xác nhận hệ điều hành cho phép bind IPv6 và xác định socket wildcard IPv6 có nhận IPv4 hay không. Không dùng giả định dual-stack làm cấu hình triển khai mặc định vì hành vi phụ thuộc hệ thống.

## Chọn cổng và xử lý xung đột đúng cách

### Dùng cổng `0` khi cổng cần được hệ điều hành cấp tự động

Nếu ứng dụng hoặc bài kiểm thử không yêu cầu một cổng cố định, truyền cổng `0` để hệ điều hành chọn một cổng khả dụng. Sau khi bind thành công, đọc cổng thực tế từ `Channel.localAddress()`.

```java
ChannelFuture bindFuture = bootstrap
        .bind(new InetSocketAddress("127.0.0.1", 0))
        .sync();

InetSocketAddress actualAddress =
        (InetSocketAddress) bindFuture.channel().localAddress();

int actualPort = actualAddress.getPort();
log.info("Test server is listening on port {}", actualPort);
```

Cách này hữu ích cho kiểm thử tích hợp và nhiều instance chạy song song. Client hoặc thành phần phụ thuộc phải nhận cổng thực tế từ channel sau khi bind, thay vì tiếp tục dùng cổng `0`.

### Không dùng tùy chọn reuse như một cách chữa mọi lỗi

`SO_REUSEADDR` và `SO_REUSEPORT` có ngữ nghĩa phụ thuộc hệ điều hành và loại socket. `SO_REUSEADDR` có thể hỗ trợ một số tình huống khởi động lại, nhưng không bảo đảm cho phép hai server cùng chiếm một listener đang hoạt động. `SO_REUSEPORT` có thể cho phép nhiều socket cùng bind một địa chỉ và cổng trên hệ điều hành hỗ trợ, thường phục vụ thiết kế phân phối kết nối có chủ đích.

Chỉ bật các tùy chọn này khi kiến trúc cần hành vi chia sẻ cổng và đã xác minh trên hệ điều hành triển khai. Chúng không thay thế việc tìm tiến trình đang giữ socket, đóng channel đúng cách hoặc sửa lỗi khởi tạo trùng. Cấu hình reuse không phù hợp còn có thể khiến lưu lượng được phân phối ngoài dự kiến.

## Đóng server đúng thứ tự

Khi ứng dụng dừng hoặc thay thế listener, đóng server channel trước rồi mới giải phóng các `EventLoopGroup`. Nếu cần khởi động lại ngay trên cùng cổng, hãy chờ thao tác đóng hoàn tất trước khi bind lại.

```java
Channel serverChannel = bindFuture.channel();

// Khi ứng dụng nhận tín hiệu shutdown:
serverChannel.close().sync();
bossGroup.shutdownGracefully().sync();
workerGroup.shutdownGracefully().sync();
```

Đoạn mã trên minh họa thứ tự vòng đời; trong ứng dụng thực tế, đặt việc đóng tài nguyên trong `finally` hoặc cơ chế quản lý lifecycle của framework để vẫn giải phóng tài nguyên khi khởi động hoặc xử lý lỗi. Không gọi các phương thức chờ này từ EventLoop. Nếu framework đã quản lý `EventLoopGroup`, để đúng thành phần sở hữu thực hiện shutdown và tránh đóng group nhiều lần.

## Ví dụ xử lý theo từng tình huống

**Hai instance cùng cấu hình cổng 8080:** xác định chúng có thực sự cần chạy trên cùng host và namespace hay không. Nếu cần chạy song song, cấp cổng khác nhau, bind trên các IP riêng biệt khi kiến trúc hỗ trợ, hoặc đặt các instance sau một thành phần điều phối kết nối. Không bật `SO_REUSEPORT` chỉ để che lỗi cấu hình.

**Ứng dụng chạy được trên máy phát triển nhưng lỗi trong container:** kiểm tra IP cấu hình có thuộc container hay chỉ thuộc host. Nếu cần nhận lưu lượng được publish vào container, bind trên interface phù hợp bên trong container, thường là `0.0.0.0`, và xác nhận cổng host chưa bị tiến trình khác chiếm.

**Ứng dụng lỗi sau khi thay đổi cấu hình IP:** kiểm tra IP mới có được gán cho interface trước thời điểm Netty bind hay chưa. Nếu địa chỉ được cấp động, chỉ khởi động listener sau khi mạng sẵn sàng hoặc bind vào wildcard nếu chính sách triển khai cho phép.

**Bài kiểm thử thỉnh thoảng thất bại vì cổng đã dùng:** tránh hard-code một cổng dùng chung giữa các bài kiểm thử chạy song song. Bind cổng `0`, lấy cổng thực tế từ channel và bảo đảm mỗi bài kiểm thử đóng channel cùng `EventLoopGroup` mà nó sở hữu.

## Checklist khi xử lý BindException

1. Lấy đầy đủ stack trace và xác định lời gọi gây lỗi là `bind()` hay `connect()`.
2. Ghi lại IP, cổng và network namespace mà Netty đang sử dụng.
3. Kiểm tra socket LISTEN và xác định tiến trình đang sở hữu cổng.
4. Kiểm tra ứng dụng có khởi tạo listener trùng hoặc retry trước khi listener cũ đóng hay không.
5. Xác minh IP thuộc interface hiện tại và đúng họ địa chỉ IPv4/IPv6.
6. Kiểm tra quyền của tài khoản chạy ứng dụng nếu bind cổng bị giới hạn.
7. Chỉ cân nhắc `SO_REUSEADDR` hoặc `SO_REUSEPORT` khi đã hiểu ngữ nghĩa trên hệ điều hành đích.
8. Sau khi sửa, xác nhận `ChannelFuture` thành công và ghi lại `channel.localAddress()` để chứng minh listener đã bind đúng địa chỉ.

Khi hoàn tất chẩn đoán, cần có bằng chứng cụ thể: địa chỉ và cổng dự kiến, tiến trình sở hữu socket trước khi sửa, thay đổi cấu hình hoặc vòng đời đã thực hiện, cùng địa chỉ thực tế của channel sau khi bind thành công. Những thông tin này giúp phân biệt lỗi cổng bị chiếm với lỗi địa chỉ, quyền hoặc cấu hình mạng và giúp sự cố có thể tái hiện trong môi trường tương tự.
