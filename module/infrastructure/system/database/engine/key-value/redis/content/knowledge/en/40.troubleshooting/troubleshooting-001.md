# Không kết nối được, xác thực lỗi và chứng thư không hợp lệ

Một ứng dụng Java báo `Unable to connect to Redis` chưa cho biết Redis đã nhận được yêu cầu hay chưa. Tên miền có thể không phân giải được, cổng TCP có thể bị chặn, TLS có thể từ chối chứng thư, hoặc Redis đã trả về lỗi đăng nhập. Mỗi tình huống cần một phép kiểm tra khác nhau. Đổi mật khẩu khi TCP chưa mở được chỉ làm thêm biến số; tăng timeout khi chứng thư hết hạn chỉ kéo dài thời gian thất bại.

Bài này xây dựng cách chẩn đoán từ đường đi của kết nối đến danh tính và quyền sử dụng dữ liệu. Phạm vi gồm Redis độc lập, những khác biệt khi dùng Sentinel hoặc Cluster, công cụ dòng lệnh và một ví dụ cấu hình Lettuce trong Java. Các tên miền, tài khoản, đường dẫn chứng thư và ngân sách timeout trong ví dụ đều là dữ liệu minh họa, cần thay theo môi trường thực tế.

## 1. Mục tiêu và mô hình kết nối

Sau bài học, bạn cần có khả năng:

- Xác định lỗi thuộc DNS, TCP, TLS, AUTH, ACL hay kết nối đến các nút được khám phá sau đó.
- Dùng bằng chứng để phân biệt “chưa tới Redis”, “đã tới nhưng chưa đăng nhập” và “đăng nhập được nhưng thiếu quyền”.
- Chẩn đoán lỗi chuỗi chứng thư, tên máy chủ, thời hạn và chứng thư phía client trong JVM.
- Sửa đúng cấu hình kết nối, sau đó xác minh bằng kết nối mới và thao tác phù hợp với ứng dụng.

Một kết nối Redis dùng TLS thường đi qua các bước sau:

~~~mermaid
flowchart LR
    A[Cấu hình hiệu lực] --> B[DNS]
    B --> C[Mở TCP]
    C --> D[Bắt tay TLS và kiểm tra chứng thư]
    D --> E[AUTH hoặc HELLO có AUTH]
    E --> F[Kiểm tra quyền ACL cho lệnh và khóa]
    F --> G[Thao tác ứng dụng]
    G --> H[Khám phá hoặc chuyển hướng đến nút khác]
~~~

Nếu triển khai dùng TCP thuần, bỏ bước TLS. Nếu ứng dụng kết nối đến Sentinel để tìm primary, có một đường kết nối đến Sentinel trước đường kết nối đến Redis chứa dữ liệu. Với Cluster, một seed hoạt động chỉ chứng minh một phần đường đi.

Mô hình này là thứ tự suy luận, không phải yêu cầu mọi client phải gửi các gói tin giống nhau. Một thư viện có thể gộp đăng nhập và thương lượng giao thức trong `HELLO`, thực hiện lệnh khởi tạo, rồi mới coi kết nối là sẵn sàng.

### Bằng chứng nào chứng minh được điều gì?

| Quan sát | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| DNS trả về IP | Máy kiểm tra có kết quả phân giải tên | IP là đích đúng, TCP mở hoặc JVM đang dùng cùng kết quả |
| TCP mở thành công | Một tiến trình hoặc thiết bị đang chấp nhận TCP tại đích | Đó là Redis, TLS hợp lệ hay đăng nhập thành công |
| TLS xác minh thành công | Kênh TLS được thiết lập theo CA và tên đích đã kiểm tra | Redis chấp nhận username/password hoặc cho phép đọc khóa |
| Redis trả `WRONGPASS` | Đã có trao đổi giao thức với đầu cuối Redis tương ứng | Mật khẩu chắc chắn là thành phần sai duy nhất |
| `PING` trả `PONG` với tài khoản ứng dụng | Kết nối đó thực hiện được PING | Được phép GET, HSET, XREADGROUP hay mọi khóa ứng dụng |
| Một thao tác ứng dụng thành công | Đường đi và quyền cho thao tác đó hoạt động tại thời điểm kiểm tra | Mọi shard, replica hoặc lần reconnect sau đều hoạt động |

Không dùng kết quả kiểm tra một tầng làm bằng chứng thay thế cho tầng sau.

## 2. Thu thập cấu hình hiệu lực trước khi thử sửa

Điểm xuất phát là cấu hình mà tiến trình đang chạy thực sự sử dụng. File cấu hình trong repository có thể khác biến môi trường, secret đã mount, tham số khởi động hoặc cấu hình do nền tảng triển khai cung cấp.

Ghi một bản tóm tắt cho sự cố:

~~~text
Thời điểm UTC: 2026-11-29T04:20:00Z
Ứng dụng/instance: checkout-api / instance-03
Môi trường: staging
Endpoint: cache.staging.example.internal
Port: 6379
Topology: standalone qua endpoint do nền tảng cung cấp
TLS: bật
Username ACL: checkout-cache
Secret version: redis-checkout-v12
CA bundle version: internal-ca-2026-02
Java/client: phiên bản thực tế của JVM và Lettuce/Jedis
Lỗi gốc: SSLHandshakeException -> PKIX path building failed
Phạm vi: chỉ instance-03 sau lần triển khai mới
~~~

Bản tóm tắt cần phiên bản hoặc mã nhận diện secret, không cần giá trị mật khẩu. Không ghi URI có mật khẩu, nội dung private key hoặc toàn bộ cấu hình vào log. Khi so sánh hai instance, so sánh endpoint, chế độ TLS, username, phiên bản secret và vị trí truststore trước.

Đọc chuỗi nguyên nhân của exception thay vì chỉ dòng wrapper. Ví dụ, `RedisConnectionFailureException` ở Spring có thể bọc lỗi của Lettuce; bên dưới nữa là `UnknownHostException`, `ConnectException` hoặc `SSLHandshakeException`. Tên lỗi ở tầng ngoài giúp biết nơi gọi thất bại, còn nguyên nhân sâu hơn thường giúp chọn phép kiểm tra tiếp theo.

Một lỗi chỉ xuất hiện sau khi rotate secret cần được đối chiếu với thời điểm tạo kết nối mới. Kết nối cũ có thể vẫn hoạt động trong khi kết nối mới thất bại. Ngược lại, lỗi chỉ có ở một phiên bản image ứng dụng gợi ý khác biệt JVM, CA bundle hoặc cấu hình đóng gói.

## 3. DNS và TCP: kiểm tra từ nơi ứng dụng chạy

### 3.1. Không dùng máy cá nhân để đại diện cho mọi môi trường

Một laptop trong VPN, một container trong cluster và một máy chủ trong subnet riêng có thể dùng DNS, route và chính sách mạng khác nhau. Ưu tiên thực hiện phép kiểm tra từ instance gặp lỗi hoặc một môi trường chẩn đoán có cùng đường mạng. Nếu chỉ kiểm tra được từ nơi khác, ghi rõ giới hạn đó.

Trên Windows có sẵn các cmdlet phù hợp, ví dụ:

~~~powershell
$redisEndpointHost = 'cache.staging.example.internal'
$redisEndpointPort = 6379

Resolve-DnsName -Name $redisEndpointHost
Test-NetConnection -ComputerName $redisEndpointHost -Port $redisEndpointPort -InformationLevel Detailed
~~~

`Resolve-DnsName` thực hiện truy vấn phân giải tên. Kiểm tra IP trả về, loại bản ghi và DNS server đang dùng; một kết quả có IP vẫn cần đối chiếu với endpoint được cấp cho môi trường. Xem [Resolve-DnsName của Microsoft](https://learn.microsoft.com/en-us/powershell/module/dnsclient/resolve-dnsname).

Với phép kiểm tra TCP, đọc `RemoteAddress`, `RemotePort`, `SourceAddress` và `TcpTestSucceeded`. Kết quả ICMP thất bại không tự chứng minh TCP thất bại vì ICMP có thể bị chặn riêng. Xem [Test-NetConnection của Microsoft](https://learn.microsoft.com/en-us/powershell/module/nettcpip/test-netconnection).

Các lệnh trên là ví dụ cho máy Windows; container Linux cần công cụ tương ứng được tổ chức cho phép. Việc cài công cụ lên laptop không làm thay đổi nơi phép kiểm tra thực sự diễn ra.

### 3.2. Đọc triệu chứng theo phạm vi

| Triệu chứng thường gặp | Hướng kiểm tra đầu tiên |
| --- | --- |
| `UnknownHostException` | Tên endpoint, DNS riêng, search domain, resolver của runtime |
| `Connection refused` | Sai cổng, dịch vụ chưa lắng nghe, đích không còn chạy hoặc có thiết bị chủ động từ chối |
| Connect timeout | Route, firewall, security group, network policy, endpoint riêng và đường đi từ nguồn cụ thể |
| Connection reset/EOF ngay sau khi mở | Chế độ TLS không khớp, proxy đóng kết nối, đầu cuối từ chối hoặc server restart |
| Chỉ IPv6 hoặc chỉ IPv4 thất bại | Bản ghi AAAA/A, khả năng định tuyến tương ứng và lựa chọn địa chỉ của client |
| Chỉ lỗi sau failover | Địa chỉ mới, bản ghi DNS, topology cache và đường mạng đến primary mới |

Đây là các hướng suy luận, không phải ánh xạ một lỗi sang đúng một nguyên nhân. `Connection refused` cũng có thể do thiết bị mạng trả tín hiệu từ chối; `Connection reset` có thể xuất hiện ở nhiều tầng. Đối chiếu log hai đầu và thời điểm xảy ra trước khi kết luận.

Đừng mặc định TLS luôn ở cổng `6380` hay TCP thuần luôn ở `6379`. Cổng phụ thuộc cấu hình triển khai. Lấy hostname, port và yêu cầu TLS từ cấu hình dịch vụ của chính môi trường đang gặp lỗi.

### 3.3. Các kiểm tra phía server hoặc nền tảng

Khi có quyền vận hành, kiểm tra tiến trình, cổng lắng nghe, địa chỉ bind và log khởi động. Đối chiếu chính sách mạng với địa chỉ nguồn thực tế. Với dịch vụ quản lý, dùng endpoint và thông tin kết nối do nhà cung cấp cấp, không suy cổng nội bộ từ cổng public.

Nếu Redis trả thông báo liên quan `protected mode`, kết nối đã đi tới giao thức Redis. Đó là từ chối theo cấu hình bảo vệ, cần kiểm tra cách dịch vụ được đặt trong mạng, bind và cơ chế xác thực. Redis mô tả protected mode trong [tài liệu bảo mật](https://redis.io/docs/latest/operate/oss_and_stack/management/security/). Cách khắc phục cần phù hợp mô hình triển khai; không coi tắt bảo vệ hoặc mở cổng ra mọi nguồn là bước thử mặc định.

## 4. TLS: tách kênh mã hóa khỏi đăng nhập Redis

TLS và AUTH giải quyết hai công việc riêng. TLS thiết lập kênh và kiểm tra danh tính theo chứng thư; AUTH xác định người dùng Redis. Một phiên TLS có thể hợp lệ nhưng AUTH thất bại. Một mật khẩu đúng cũng không thể sửa lỗi CA hoặc hostname.

Trước tiên xác nhận cả hai đầu cùng nói TLS. Client gửi TLS vào cổng TCP thuần có thể gặp lỗi như `wrong version number`, đóng kết nối hoặc dữ liệu không đúng định dạng. Client gửi RESP thuần vào cổng TLS cũng có thể bị đóng kết nối. Chuỗi thông báo cụ thể tùy client, proxy và phiên bản.

### 4.1. Kiểm tra TLS bằng công cụ có xác minh

Nếu môi trường có OpenSSL, có thể kiểm tra handshake riêng:

~~~powershell
openssl s_client -connect cache.staging.example.internal:6379 -servername cache.staging.example.internal -CAfile C:\redis-certs\ca-bundle.pem -verify_hostname cache.staging.example.internal -verify_return_error -brief
~~~

Trong ví dụ, `-servername` gửi SNI; `-verify_hostname` yêu cầu kiểm tra tên đích; `-CAfile` cung cấp CA tin cậy. `-verify_return_error` làm lỗi xác minh dẫn đến thất bại thay vì chỉ được in ra rồi tiếp tục. Đọc kết quả xác minh, không chỉ dòng báo đã kết nối. `s_client` là công cụ tương tác, có thể cần đóng bằng Ctrl+C sau khi đã xem handshake. Xem [tài liệu openssl-s_client](https://docs.openssl.org/3.5/man1/openssl-s_client/).

Handshake thành công trong OpenSSL chỉ chứng minh phép kiểm tra đó với CA, hostname và TLS implementation đó. Nó chưa chứng minh JVM dùng cùng tập CA, cùng cài đặt TLS hay cùng địa chỉ đích.

Để kiểm tra Redis qua TLS và nhập mật khẩu theo lời nhắc:

~~~powershell
redis-cli -h cache.staging.example.internal -p 6379 --tls --cacert C:\redis-certs\ca-bundle.pem --user checkout-cache --askpass PING
~~~

Nếu triển khai yêu cầu chứng thư client, bổ sung các tùy chọn theo cấu hình được cấp:

~~~powershell
redis-cli -h cache.staging.example.internal -p 6379 --tls --cacert C:\redis-certs\ca-bundle.pem --cert C:\redis-certs\client.crt --key C:\redis-certs\client.key --user checkout-cache --askpass PING
~~~

`redis-cli` mặc định dùng TCP thuần; `--tls` bật TLS, `--cacert` chỉ định CA, còn `--cert` và `--key` phục vụ chứng thư client. `--askpass` yêu cầu nhập mật khẩu có che ký tự. Kiểm tra phiên bản và `--help` của binary đang dùng nếu thiếu tùy chọn. Không suy rằng mọi phiên bản CLI có chính sách xác minh hostname giống JVM. Xem [Redis CLI](https://redis.io/docs/latest/develop/tools/cli/).

### 4.2. Hiểu đúng các thành phần của chứng thư

| Thành phần | Vai trò khi kết nối |
| --- | --- |
| Chứng thư server | Redis hoặc TLS proxy xuất trình để client kiểm tra danh tính phía server |
| CA tin cậy | Mốc tin cậy mà client dùng để xây dựng và xác minh chuỗi chứng thư |
| Chứng thư trung gian | Nối chứng thư server đến CA gốc; thiếu chuỗi phù hợp có thể làm một runtime thất bại |
| SAN của chứng thư | Danh tính DNS/IP được chứng thư bao phủ để đối chiếu với tên đích |
| Chứng thư và private key của client | Danh tính phía client khi đầu cuối yêu cầu mutual TLS |

Một file CA không phải là private key của client. Đặt CA vào truststore giúp client quyết định tin server nào; nó không tự cung cấp danh tính client cho mTLS. Tương tự, gửi chứng thư client không thay thế username/password Redis trừ khi sản phẩm triển khai có cơ chế ánh xạ cụ thể được cấu hình.

Redis Open Source hỗ trợ TLS từ Redis 6 và khả năng TLS phải có trong bản build. Cấu hình TLS có thể yêu cầu chứng thư client; trong cấu hình TLS gốc của Redis, yêu cầu này được điều khiển bởi `tls-auth-clients`. Hành vi của endpoint quản lý hoặc proxy cần đối chiếu riêng. Xem [TLS của Redis](https://redis.io/docs/latest/operate/oss_and_stack/management/security/encryption/).

### 4.3. Phân loại lỗi chứng thư

| Lỗi hoặc biểu hiện | Cần xác minh | Hướng sửa đúng nguyên nhân |
| --- | --- | --- |
| `PKIX path building failed` / không xây được chuỗi tin cậy | CA có trong cấu hình hiệu lực của JVM không, server có gửi đủ intermediate không | Cấp đúng CA/bundle hoặc sửa chuỗi phía server |
| Không khớp hostname/SAN | Ứng dụng dùng DNS nào, chứng thư bao phủ tên nào | Dùng endpoint đúng hoặc cấp lại chứng thư có danh tính đúng |
| Chứng thư hết hạn | Thời điểm hết hạn của chứng thư server, intermediate và client | Gia hạn, triển khai chuỗi hợp lệ và kiểm tra kết nối mới |
| Chứng thư chưa có hiệu lực | Thời gian hệ thống và `notBefore` | Sửa đồng hồ hoặc lịch cấp/triển khai chứng thư |
| `certificate_required` / `bad_certificate` | Đầu cuối có đòi mTLS, client có gửi đúng cert/key/chain không | Cấp đúng danh tính client và CA phía server |
| Không có protocol/cipher phù hợp | JDK, TLS provider, chính sách thuật toán và cấu hình đầu cuối | Đưa hai đầu về bộ giao thức/thuật toán được hỗ trợ phù hợp |

Bảng này là bản đồ điều tra. Ví dụ, `bad_certificate` cần đọc thêm TLS alert và log phía server; chỉ một tên alert chưa xác định được chứng thư nào sai.

Kết nối bằng IP để bỏ qua DNS có thể làm kiểm tra danh tính thất bại vì chứng thư chỉ có DNS SAN. Dùng IP trực tiếp chỉ để kiểm tra TCP không có nghĩa ứng dụng nên đổi sang IP đó. Khi endpoint có SNI hoặc nhiều dịch vụ dùng chung proxy, việc thay hostname còn có thể thay chứng thư được trả về.

Tắt kiểm tra chứng thư khiến phép thử mất khả năng kiểm chứng danh tính. Nếu mục tiêu là sửa CA, tên đích hoặc thời hạn, kết quả “chạy được khi bỏ xác minh” chỉ khoanh vùng vấn đề; nó chưa phải cấu hình hoàn tất để triển khai.

## 5. JVM kết nối khác CLI ở điểm nào?

### 5.1. CA của hệ điều hành chưa chắc là CA của Java client

CLI có thể dùng OpenSSL cùng CA bundle riêng, còn Lettuce dùng JDK TLS provider hoặc provider khác theo cấu hình. JVM cũng có thể chạy trong image khác máy đang chẩn đoán. Vì vậy, trình duyệt tin chứng thư hoặc `redis-cli` thành công chưa chứng minh Java có đủ trust material.

Khi đọc lỗi Java, xác nhận tiến trình sử dụng JDK nào, truststore/CA nào, file có tồn tại và đọc được trong container không. Nếu cấu hình đường dẫn tương đối, đối chiếu thư mục làm việc của tiến trình. Kiểm tra secret volume và quyền đọc trong đúng runtime thay vì trên máy build.

JSSE cung cấp trust manager, key manager và cơ chế debug. Với JDK TLS provider, có thể bật tạm `-Djavax.net.debug=ssl,handshake` cho một instance chẩn đoán để xem handshake. Giới hạn thời gian bật và nơi lưu log; các mức ghi plaintext/packet hoặc log quá rộng có thể tạo dữ liệu không cần thiết. Xem [JSSE Reference Guide của Oracle](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html).

### 5.2. Ví dụ Lettuce với CA riêng và thông tin đăng nhập

Ví dụ sau tập trung vào việc làm rõ endpoint, TLS, CA và username. Nó dành cho endpoint Redis độc lập; không dùng nguyên xi để thay thế cấu hình Cluster hoặc Sentinel.

~~~java
import io.lettuce.core.ClientOptions;
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.SocketOptions;
import io.lettuce.core.SslOptions;
import io.lettuce.core.api.StatefulRedisConnection;

import java.io.File;
import java.time.Duration;
import java.util.Objects;

public final class RedisConnectionProbe {
    private static String required(String name) {
        return Objects.requireNonNull(
                System.getenv(name), "Missing setting: " + name);
    }

    public static void main(String[] args) {
        String host = required("REDIS_HOST");
        int port = Integer.parseInt(required("REDIS_PORT"));
        String username = required("REDIS_USERNAME");
        String password = required("REDIS_PASSWORD");
        File caBundle = new File(required("REDIS_CA_PEM"));

        RedisURI uri = RedisURI.Builder.redis(host, port)
                .withSsl(true)
                .withAuthentication(username, password.toCharArray())
                .withTimeout(Duration.ofSeconds(2))
                .build();

        SslOptions tls = SslOptions.builder()
                .jdkSslProvider()
                .trustManager(caBundle)
                .handshakeTimeout(Duration.ofSeconds(3))
                .build();

        ClientOptions options = ClientOptions.builder()
                .socketOptions(SocketOptions.builder()
                        .connectTimeout(Duration.ofSeconds(2))
                        .build())
                .sslOptions(tls)
                .build();

        RedisClient client = RedisClient.create(uri);
        client.setOptions(options);
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            String response = connection.sync().ping();
            System.out.println("Redis PING response: " + response);
        } finally {
            client.shutdown();
        }
    }
}
~~~

`withSsl(true)` bật TLS; `withAuthentication` gắn username/password vào cấu hình kết nối mới. Dùng builder giúp tránh lỗi ghép URI khi mật khẩu chứa ký tự đặc biệt. API chi tiết cần khớp dependency đang dùng; xem [RedisURI.Builder](https://javadoc.io/static/io.lettuce/lettuce-core/7.6.0.RELEASE/io/lettuce/core/RedisURI.Builder.html).

`trustManager(File)` trong ví dụ đọc bộ chứng thư X.509 PEM tin cậy. `handshakeTimeout` giới hạn bước TLS. Nếu cần mTLS, cần cấu hình thêm key material của client, ví dụ thông qua `keyManager` hoặc keystore phù hợp; chỉ thêm CA chưa đủ. Xem [SslOptions.Builder](https://javadoc.io/static/io.lettuce/lettuce-core/7.6.0.RELEASE/io/lettuce/core/SslOptions.Builder.html).

Đoạn chương trình tạo và đóng client theo vòng đời của một phép thử ngắn. Trong dịch vụ lâu dài, quản lý client theo vòng đời ứng dụng, dùng secret provider được nền tảng hỗ trợ và tránh tạo client mới cho mỗi request. Không in `uri`, `password` hoặc toàn bộ environment khi lỗi. Các giá trị timeout ở đây minh họa các tầng riêng, cần điều chỉnh theo ngân sách thực tế.

`PING` cũng chịu ACL. Nếu người dùng ứng dụng không được phép chạy PING, chương trình có thể báo `NOPERM` dù đăng nhập đã thành công. Khi đó kiểm tra bằng lệnh đọc mà tài khoản thực sự được cấp quyền trên khóa thăm dò được quy định, hoặc dùng tài khoản chẩn đoán thích hợp. Không mở rộng quyền chỉ để làm một health check tùy tiện thành công.

## 6. AUTH và ACL: đăng nhập được chưa phải được làm mọi việc

### 6.1. Hai dạng AUTH và tài khoản default

Redis hỗ trợ cú pháp `AUTH [username] password`. Khi không truyền username, xác thực áp dụng với người dùng `default`. ACL có username/password từ Redis 6. Đây là lý do một ứng dụng chỉ gửi password có thể thất bại sau khi chuyển sang tài khoản ACL riêng dù người vận hành đã sao chép đúng password của tài khoản đó. Xem [AUTH](https://redis.io/docs/latest/commands/auth/).

Nên cấu hình thư viện xác thực khi tạo kết nối, thay vì gửi AUTH tùy hứng ở một request nghiệp vụ. Pool và reconnect có thể tạo nhiều kết nối; đăng nhập trên một kết nối không làm các kết nối khác được đăng nhập.

### 6.2. Đọc đúng nhóm lỗi

| Phản hồi | Ý nghĩa để chọn bước tiếp theo |
| --- | --- |
| `NOAUTH Authentication required` | Kết nối chưa được xác thực theo yêu cầu đầu cuối; kiểm tra client có gửi thông tin đăng nhập trên kết nối này không |
| `WRONGPASS ...` | AUTH/HELLO không chấp nhận danh tính; kiểm tra username, password, trạng thái user và đúng môi trường |
| `NOPERM ...` | Người dùng không có quyền cho lệnh, khóa hoặc channel đang dùng; cần đối chiếu ACL với thao tác cụ thể |
| Lỗi AUTH nói default chưa có password cấu hình | Cấu hình client và đầu cuối không khớp; xác minh có đang tới đúng môi trường và đúng mô hình xác thực không |

`NOAUTH` và `NOPERM` thuộc những giai đoạn khác nhau; xem [nhóm lỗi kết nối và bảo mật của Redis](https://redis.io/docs/latest/develop/reference/errors/all/redis/). `WRONGPASS` cố ý không phân biệt trong thông báo giữa password sai, user không tồn tại và user bị tắt; xem [WRONGPASS](https://redis.io/docs/latest/develop/reference/errors/common/wrongpass/).

Khi nhận WRONGPASS, đối chiếu lần lượt:

1. Host/port có đúng môi trường chứa tài khoản đó không?
2. Username có được truyền thực sự hay bị bỏ trống để client dùng default?
3. Secret version trên instance có phải bản đang được chấp nhận?
4. Giá trị có bị mất ký tự do shell, URI encoding hoặc template triển khai không?
5. Có vô tình thêm newline khi tạo secret từ file hoặc đọc sai định dạng không?
6. Người dùng có đang bật và được cấu hình phương thức xác thực phù hợp không?

Không tự động `trim()` mật khẩu như một cách sửa chung. Dấu cách có thể là một phần hợp lệ của secret; sửa đường cấp phát hoặc cách đọc sai mới giữ được hợp đồng nhất quán.

### 6.3. Điều tra thiếu quyền bằng thao tác thật

Giả sử ứng dụng cache dùng key `checkout:order:123`. Một tài khoản có thể được phép GET nhưng không được phép SET, hoặc có quyền cho tiền tố khác. Việc PING thành công không nói gì về hai quyền này.

Ghi nhận tên lệnh, loại tài nguyên bị từ chối và tiền tố khóa đã che phần dữ liệu nhạy cảm. Người vận hành có quyền phù hợp có thể dùng `ACL LOG 10` để xem các lần từ chối gần đây. Lệnh này phân biệt lý do như auth, command, key và channel; `RESET` xóa lịch sử nên không phải tham số của phép đọc chẩn đoán. Xem [ACL LOG](https://redis.io/docs/latest/commands/acl-log/).

ACL gồm nhiều chiều quyền: trạng thái user, thông tin xác thực, lệnh và mẫu tài nguyên. Việc bật/tắt user hay đổi quy tắc cũng cần tính đến các kết nối đang tồn tại; chẳng hạn `off` ngăn đăng nhập mới nhưng không tự làm mọi kết nối đã đăng nhập biến mất. Xem [ACL của Redis](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/).

Thay đổi nên cấp đúng lệnh và phạm vi khóa mà nghiệp vụ cần. Nếu client cần lệnh khởi tạo bổ sung, xác minh chính xác lệnh bị từ chối và phiên bản client trước khi điều chỉnh. Cấp toàn bộ quyền có thể làm biểu hiện biến mất nhưng không giải thích được quyền nào thực sự cần.

## 7. Vì sao seed kết nối được nhưng ứng dụng vẫn thất bại?

### Sentinel: có ít nhất hai cuộc hội thoại

Một ứng dụng dùng Sentinel cần hỏi Sentinel primary hiện tại là ai, sau đó kết nối Redis primary. Username/password của Sentinel có thể khác Redis dữ liệu; yêu cầu TLS và CA cũng cần đối chiếu riêng cho từng đường kết nối.

Ví dụ: đăng nhập Sentinel thành công, nó trả về `10.20.3.18:6379`, nhưng container ứng dụng chỉ có route đến endpoint công khai. Lỗi sau đó là đường đi đến Redis dữ liệu, không phải mật khẩu Sentinel. Cần biết exception đang nói về endpoint nào.

Sau failover, xác minh endpoint primary mới từ góc nhìn của client. Không chỉ kiểm tra primary cũ còn đáp ứng TCP. Nếu dùng client được cấu hình cho standalone thay vì Sentinel, việc có danh sách Sentinel trong biến môi trường không tự tạo ra khả năng khám phá topology.

### Cluster: phải tiếp cận được các nút phục vụ slot

Một seed có thể cho phép tải topology, trong khi các node được quảng bá lại có hostname/IP/port mà ứng dụng không tới được. Thao tác trên một khóa thành công rồi khóa khác thất bại là manh mối cần kiểm tra đường đi đến từng shard.

`MOVED` thông báo slot thuộc node khác; client Cluster cần xử lý định tuyến phù hợp. Nếu ứng dụng dùng một client standalone vào node Cluster, lỗi giao thức chuyển hướng có thể bị hiểu nhầm là “Redis không kết nối được”. Xem [các lỗi Cluster của Redis](https://redis.io/docs/latest/develop/reference/errors/common/).

Với TLS, cả tên các node được khám phá cũng phải phù hợp chứng thư. Chỉ bổ sung seed vào SAN không đủ nếu client sau đó kết nối bằng tên khác. Khi mô hình mạng dùng NAT, proxy hoặc endpoint riêng, cần dùng cấu hình được nền tảng hỗ trợ, không thay ngẫu nhiên địa chỉ quảng bá để chữa riêng một client.

Lettuce có thể mở kết nối đến từng node theo nhu cầu; vì thế một số lỗi chỉ xuất hiện khi request đầu tiên được định tuyến tới shard đó. Tài liệu [sử dụng Lettuce trong production](https://redis.io/docs/latest/develop/clients/lettuce/produsage/) mô tả việc mở kết nối theo node và các cân nhắc timeout. Thử nghiệm xác nhận cần bao phủ các đường đi mà workload sử dụng, gồm replica nếu ứng dụng đọc từ replica.

## 8. Timeout, retry và pool có thể che nguyên nhân

Không gom mọi timeout thành “Redis chậm”. Ít nhất cần tách các khoảng chờ sau:

| Khoảng chờ | Câu hỏi chẩn đoán |
| --- | --- |
| Chờ mượn kết nối từ pool | Pool đã cạn vì tải, kết nối không được trả hay tạo kết nối mới thất bại? |
| DNS/connect | Chưa mở được socket hay đang thử nhiều địa chỉ? |
| TLS handshake | Server chưa hoàn tất handshake hay client đang chờ quá giới hạn? |
| Khởi tạo/AUTH/topology | Kết nối có bị từ chối ở một lệnh chuẩn bị không? |
| Chờ phản hồi lệnh | Lệnh đã gửi chưa, client event loop có bị nghẽn, server có nhận không? |

Ví dụ, pool báo không lấy được resource có thể là hậu quả của hàng loạt lần tạo kết nối mới bị lỗi chứng thư. Chỉ tăng số lượng connection sẽ tạo thêm handshake thất bại. Cần đọc nguyên nhân tạo connection và số connection đang hoạt động trước khi điều chỉnh pool.

Lập ngân sách theo deadline của request. Các timeout ở nhiều tầng và retry nối tiếp có thể cộng lại vượt xa thời gian người dùng chờ được. Retry liên tục với password sai hoặc chứng thư hết hạn không tạo cơ hội thành công; nó làm tăng tải và lượng log.

Sau khi một lệnh ghi đã được gửi, timeout không tự chứng minh lệnh chưa chạy. Ví dụ, gửi lại `INCR` có thể tăng thêm lần nữa nếu phản hồi trước bị mất. Chẩn đoán kết nối nên ưu tiên phép đọc hoặc thao tác thăm dò được thiết kế rõ. Khi thực sự cần retry lệnh nghiệp vụ, dùng hợp đồng lũy đẳng phù hợp và tách khỏi việc sửa kết nối.

Khi rotate credentials, xác minh cả kết nối cũ và kết nối mới. Tùy cơ chế credentials provider và thư viện, cần refresh hoặc thay thế tài nguyên theo vòng đời hỗ trợ. Không coi một PONG trên connection sống từ trước rotation là bằng chứng secret mới đúng.

## 9. Quy trình xử lý sự cố có thể lặp lại

Quy trình sau giúp mỗi bước thêm một bằng chứng, thay vì thay nhiều cấu hình cùng lúc.

1. **Chốt phạm vi.** Lỗi tất cả instance hay một instance, liên tục hay sau idle, bắt đầu sau deploy, rotation hoặc failover nào? Ghi thời điểm và endpoint trong lỗi.
2. **Lấy cấu hình hiệu lực.** Đối chiếu topology, host, port, TLS, username, secret version và CA version trong runtime gặp lỗi.
3. **Đọc lỗi gốc.** Chọn tầng đầu tiên thất bại dựa trên exception cause và phản hồi server nếu có.
4. **Kiểm tra DNS rồi TCP.** Làm từ cùng đường mạng với ứng dụng; ghi địa chỉ đích đã thử.
5. **Kiểm tra TLS nếu được yêu cầu.** Xác minh chain, hostname và thời hạn; kiểm tra chứng thư client nếu dùng mTLS.
6. **Kiểm tra AUTH.** Dùng đúng username và secret hiện hành trên kết nối mới, không đưa mật khẩu vào log hoặc URI chia sẻ.
7. **Kiểm tra quyền cho thao tác thật.** Đọc lỗi NOPERM và bằng chứng ACL tương ứng thay vì dựa hoàn toàn vào PING.
8. **Kiểm tra đường đi tiếp theo.** Với Sentinel/Cluster, xác minh node được khám phá, redirect, CA và danh tính trên các node cần dùng.
9. **Sửa một nguyên nhân đã có bằng chứng.** Ví dụ thay CA bundle thiếu trong image, sửa username bị bỏ sót hoặc mở đúng luồng mạng được thiết kế.
10. **Xác nhận bằng kết nối mới.** Kiểm tra thao tác cần thiết và quan sát một khoảng thời gian đủ bao phủ reconnect hoặc đường đi đã từng lỗi.

Tiêu chí kết thúc không chỉ là hết exception ở một lần thử. Cần có giải thích nối được triệu chứng với nguyên nhân, thay đổi cụ thể và phép kiểm tra xác nhận. Nếu chưa kiểm tra được failover hoặc một shard, ghi phần phạm vi còn chưa được xác minh.

Một bản ghi kết quả ngắn có thể như sau:

~~~text
Hiện tượng: instance mới lỗi PKIX, instance cũ bình thường.
Bằng chứng: DNS/TCP đạt; OpenSSL với CA nội bộ đạt;
           JVM trong image mới không nhận được file CA đã cấu hình.
Nguyên nhân: đường mount CA thay đổi nhưng REDIS_CA_PEM vẫn là đường cũ.
Thay đổi: cập nhật đường mount và cấu hình của deployment.
Xác nhận: instance mới mở TLS + AUTH + GET trên khóa thăm dò thành công;
          tạo kết nối mới lần nữa vẫn thành công.
Phạm vi: endpoint standalone staging; chưa suy rộng sang production.
~~~

## 10. Ba tình huống thực tế

### Tình huống A: CLI chạy được, Java báo PKIX

Nhóm vận hành dùng `redis-cli --tls --cacert ...` và nhận PONG, trong khi ứng dụng Java vẫn không kết nối. Điều này không mâu thuẫn: CLI được cung cấp CA trực tiếp, còn image Java đang dùng trust material khác.

Các bước có ích là đối chiếu CA bundle mà CLI đọc với file trong container Java, xem cấu hình SslOptions hoặc truststore hiệu lực, kiểm tra quyền đọc và exception cause. Nếu Java dùng một TLS provider khác JDK, kiểm tra cơ chế trust của provider đó. Sau khi cung cấp đúng CA, tạo connection mới để xác minh. Không đổi password khi chưa có phản hồi AUTH thất bại.

### Tình huống B: sau rotate secret, một số request mới báo WRONGPASS

Pool còn một nhóm connection cũ, nhưng connection mới dùng secret được nạp từ biến môi trường cũ. Những request được gán vào tài nguyên cũ có thể thành công, khiến sự cố có vẻ ngẫu nhiên.

Đối chiếu mốc rotation, tuổi connection và phiên bản secret theo instance. Thử một connection mới với secret được cấp hiện tại. Sửa cách nạp/refresh credentials theo vòng đời client, rồi xác minh các instance đều dùng đúng phiên bản. Nếu cần rollout, quan sát lỗi tạo connection mới trong rollout; chỉ nhìn tỷ lệ thành công tổng có thể bỏ sót nhóm instance chưa cập nhật.

### Tình huống C: PING tốt, GET một số khóa bị timeout sau chuyển sang Cluster

Ứng dụng chạm được seed qua hostname hợp lệ nhưng topology chứa địa chỉ nội bộ của một shard mà subnet ứng dụng không tới được. Các khóa được định tuyến sang shard đó thất bại.

Lấy endpoint thực tế trong exception và topology qua công cụ được cấp quyền, rồi kiểm tra DNS/TCP/TLS từ runtime ứng dụng tới node đó. Đối chiếu kiểu client và endpoint mà nền tảng yêu cầu. Sửa đường mạng hoặc cấu hình kết nối Cluster phù hợp; tăng timeout cho GET không làm một địa chỉ không định tuyến được trở nên tới được.

## 11. Thực hành và câu hỏi tự kiểm tra

Trong môi trường thử nghiệm riêng, chuẩn bị endpoint Redis có cấu hình kiểm soát được và một tài khoản ứng dụng có quyền giới hạn. Không cần tái tạo mọi lỗi bằng cách phá cấu hình dùng chung.

| Bài thực hành | Bằng chứng cần ghi |
| --- | --- |
| Dùng hostname sai | Lỗi xuất hiện ở DNS; chưa có bằng chứng AUTH |
| Dùng cổng không lắng nghe | Kết quả TCP và exception của client |
| Dùng CA không tin cậy với endpoint TLS | TCP có thể đạt, TLS thất bại trước AUTH |
| Dùng username đúng nhưng secret sai | Phản hồi xác thực và cấu hình secret version đang thử |
| Dùng tài khoản chỉ có quyền đọc rồi thử ghi khóa fixture | Phản hồi ACL; phân biệt với lỗi password |
| Rotate secret theo quy trình thử nghiệm | Kết quả connection cũ và connection mới được quan sát riêng |

Với mỗi bài, viết câu kết luận giới hạn theo bằng chứng: “kết nối TLS này bị từ chối vì không xây được chuỗi tin cậy bằng CA cấu hình” chính xác hơn “Redis hỏng”. Khóa fixture, chứng thư và tài khoản thực hành nên có phạm vi riêng, với cách dọn dẹp được định trước.

Tự trả lời các câu hỏi sau:

1. Vì sao TCP mở thành công chưa chứng minh Redis sử dụng được?
2. NOAUTH, WRONGPASS và NOPERM dẫn đến ba bước điều tra khác nhau như thế nào?
3. Khi CLI thành công còn JVM thất bại, bạn cần đối chiếu những thành phần trust nào?
4. Vì sao đổi hostname sang IP có thể làm TLS thất bại dù cổng vẫn mở?
5. Làm thế nào chứng minh secret mới dùng được mà không dựa vào connection cũ?
6. Seed Cluster hoạt động nhưng một nhóm khóa thất bại gợi ý những endpoint nào cần kiểm tra thêm?
7. Một timeout sau lệnh ghi cho phép kết luận gì về việc lệnh đã được thực thi?

Mấu chốt của chẩn đoán là giữ nguyên mối liên hệ giữa bằng chứng và tầng đang kiểm tra. Endpoint đúng, đường mạng đúng, danh tính TLS đúng, tài khoản đúng và quyền đúng phải cùng khớp trên kết nối mà ứng dụng thực sự sử dụng.
