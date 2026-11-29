# Kiểm tra ACL, TLS và quyền ứng dụng

Một kết nối Redis trả lời `PING` chưa chứng minh ứng dụng có quyền đúng, dùng TLS đúng hoặc bị ngăn truy cập dữ liệu ngoài phạm vi. Một tài khoản quá rộng có thể làm mọi test nghiệp vụ xanh trong khi cấu hình triển khai vi phạm mục tiêu phân quyền.

Bộ kiểm thử cần chứng minh đồng thời hai điều: thao tác hợp lệ của ứng dụng hoạt động và thao tác ngoài hợp đồng bị từ chối. Cần tách TLS, xác thực và ACL để biết lỗi xảy ra ở lớp nào, đồng thời không vô tình dùng tài khoản quản trị cho phần thao tác cần kiểm tra.

Bài học lấy Redis 7.2 làm mốc ngữ nghĩa ACL/TLS. Ví dụ cấu hình ứng dụng dùng Spring Boot 3.2 và Lettuce; tên thuộc tính hoặc khả năng tích hợp TLS cần được đối chiếu nếu dùng dòng thư viện khác.

## 1. Ba lớp bảo vệ có câu hỏi khác nhau

| Lớp | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| TLS | Đường truyền có được bảo vệ và đầu cuối có được xác minh không? | Chứng chỉ server sai hostname làm kết nối thất bại |
| Xác thực | Client đang dùng danh tính nào? | Sai username/password không tạo phiên ứng dụng hợp lệ |
| ACL | Danh tính đó được gọi lệnh và chạm dữ liệu nào? | GET key cho phép thành công, GET key cấm bị từ chối |

TLS thành công không tự có nghĩa Redis đã xác thực đúng ACL user. Tài khoản có credential đúng cũng không tự có quyền mọi lệnh.

Với mutual TLS, server còn yêu cầu và xác minh chứng chỉ client. Điều đó không mặc nhiên ánh xạ subject của certificate thành Redis ACL username; username/password và policy Redis vẫn cần được cấu hình theo thiết kế.

Một test nên kiểm tra cả kết quả lẫn nguyên nhân phù hợp. Lỗi TLS trước khi gửi lệnh không phải một lần ACL từ chối thành công.

## 2. Xác định danh tính và hợp đồng của từng thành phần

Giả sử có ba nhóm tác vụ:

| Danh tính thử | Công việc | Phạm vi mong muốn |
|---|---|---|
| `app-reader` | Đọc cache sản phẩm | Đọc một namespace, không ghi hoặc quản trị |
| `app-writer` | Cập nhật cache sản phẩm | Một tập lệnh đọc/ghi trong namespace |
| `app-publisher` | Phát thông báo | Publish vào channel được chọn |

Tài khoản quản trị fixture là một danh tính khác, chỉ dùng để dựng môi trường và kiểm tra trạng thái cần thiết. Nó không được âm thầm thay thế các tài khoản trên khi một lệnh bị từ chối.

Hợp đồng cần bao gồm những lệnh client sử dụng khi kết nối, không chỉ lệnh nghiệp vụ. Tùy client và cấu hình, có thể có HELLO, PING, đặt connection name, thông tin client hoặc SELECT. Cần quan sát và cho phép đúng những gì đường triển khai cần, thay vì cấp `+@all` để làm mất lỗi startup.

Nếu ứng dụng có Sentinel, credential truy cập Sentinel và credential truy cập data node có thể là hai phạm vi riêng. Một test chỉ xác thực được Sentinel chưa chứng minh đã xác thực được primary mới sau failover.

## 3. Môi trường kiểm thử phải có TLS và ACL thật

Mock ném một exception `NOPERM` có thể kiểm tra cách ứng dụng phản ứng, nhưng không chứng minh ACL thật từ chối lệnh. Tương tự, mock connection thành công không kiểm tra certificate chain hoặc hostname.

Môi trường thử cần có:

- Redis build hỗ trợ TLS và cấu hình TLS được bật đúng.
- Server certificate, private key và CA thử có quan hệ tin cậy xác định.
- Certificate client nếu yêu cầu mutual TLS.
- ACL user và policy thực tế của ca kiểm thử.
- Client Java dùng đúng cơ chế TLS, credential và connection factory cần kiểm chứng.
- Một đường quản trị riêng để dựng fixture và readback trong môi trường test.

Ví dụ cấu hình server thử yêu cầu mutual TLS:

```conf
port 0
tls-port 6379
tls-cert-file /tls/server.crt
tls-key-file /tls/server.key
tls-ca-cert-file /tls/ca.crt
tls-auth-clients yes
aclfile /conf/users.acl
```

Các đường dẫn là ví dụ trong môi trường fixture. `port 0` tắt cổng plaintext; TLS dùng cổng đã chỉ định. Server certificate cần Subject Alternative Name phù hợp với hostname client thật sự dùng.

Nếu thiết kế chỉ xác minh server bằng TLS mà không yêu cầu client certificate, cấu hình `tls-auth-clients` cần thể hiện lựa chọn đó. Không để test chạy ở một chế độ khác rồi kết luận đã kiểm tra mutual TLS.

## 4. Tạo policy thử có phạm vi rõ

Một key fixture có thể là:

```text
app:{acl-fixture}:catalog:815
```

Key cấm để đối chứng:

```text
private:{acl-fixture}:catalog:815
```

Chúng có cùng hash tag, hữu ích khi sau này thử một lệnh nhiều khóa trên Cluster mà không để CROSSSLOT che mất câu hỏi về ACL.

Ví dụ lệnh ACL trong một server test được sở hữu riêng:

```redis
ACL SETUSER app-reader reset on >TEST_ONLY_READER_PASSWORD ~app:{acl-fixture}:catalog:* -@all +ping +get +mget +exists +pttl
ACL SETUSER app-writer reset on >TEST_ONLY_WRITER_PASSWORD ~app:{acl-fixture}:catalog:* -@all +ping +get +set +del +pttl
ACL SETUSER app-publisher reset on >TEST_ONLY_PUBLISHER_PASSWORD &app:events:* -@all +ping +publish
```

Password viết hoa chỉ là placeholder cho fixture, không phải credential dùng cho triển khai. Các ví dụ là cú pháp lệnh Redis; nếu đưa vào shell hoặc công cụ khác, các ký tự `>`, `~`, `*` và `&` cần được truyền đúng như dữ liệu, không để shell diễn giải thành thao tác khác.

`reset` giúp ca test không vô tình giữ quyền từ một lần cấu hình user trước đó. `ACL SETUSER` có thể sửa policy đang có theo từng rule; một lệnh thêm quyền không mặc nhiên loại mọi quyền cũ.

Các rule trên mô tả lệnh nghiệp vụ tối thiểu của ví dụ. Nếu client thật cần thêm lệnh handshake hoặc một subcommand cụ thể, bổ sung đúng quyền đó và kiểm thử. Không mặc định mở toàn bộ nhóm lệnh client hoặc toàn bộ category để né một lỗi chưa hiểu.

## 5. Đừng để default user làm test xác thực sai

Nếu default user còn được phép truy cập không cần password, một connection không gửi credential vẫn có thể thực hiện một số lệnh. Một test “không có password vẫn kết nối được” lúc đó chưa kiểm tra điều mà người viết nghĩ.

Fixture cần xác định rõ trạng thái default user và đường quản trị trước khi kiểm tra anonymous access. Nếu mục tiêu là từ chối truy cập không xác thực, hãy xác minh điều đó trên một connection mới không có credential ứng dụng.

Không thay đổi default user tùy tiện trên server dùng chung. Các thay đổi này thuộc cấu hình của môi trường test riêng, có đường quản trị và cleanup rõ ràng.

Test nên phân biệt:

```text
Không gửi credential
Username không tồn tại
Password sai cho username đúng
User bị tắt theo policy
Credential đúng nhưng lệnh bị cấm
```

Không yêu cầu mọi trường hợp trả cùng một chuỗi lỗi nguyên văn. Cần xác minh không có truy cập trái hợp đồng và ứng dụng phân loại lỗi xác thực khác lỗi quyền.

## 6. Ma trận TLS dương tính và âm tính

| Trường hợp | Kỳ vọng |
|---|---|
| CA đúng, hostname đúng, credential đúng | Thao tác được cấp quyền hoạt động |
| CA không tin cậy | Không tạo được đường kết nối tin cậy để thực hiện lệnh |
| Certificate server sai hostname | Bị từ chối khi xác minh hostname đang bật đúng |
| Certificate server hết hạn hoặc chưa có hiệu lực | Thất bại theo validation certificate |
| Không gửi client certificate khi server yêu cầu | Không thực hiện được lệnh qua phiên hợp lệ |
| Client certificate do CA không được server tin cấp | Bị từ chối theo xác minh phía server |
| Client plaintext nói chuyện với cổng TLS | Không thực hiện được giao thức Redis plaintext như đường hợp lệ |
| Kết nối vào cổng plaintext khi nó đã tắt | Không có đường plaintext dự kiến để truy cập |

TLS handshake có thể được thực hiện muộn; lỗi có thể xuất hiện ở lúc connect hoặc ở thao tác đầu tiên theo API client. Assertion nên bao trùm cả việc thiết lập và thực hiện một probe có giới hạn thời gian.

Không sửa test hostname sai bằng cách tắt peer verification. Một ca âm tính với hostname sai là bằng chứng quan trọng rằng client đang thật sự xác minh đầu cuối, thay vì chỉ mã hóa tới bất kỳ server nào.

Certificate fixture cần tên, thời hạn và CA được kiểm soát. Không để toàn bộ suite bất ngờ thất bại vì một certificate mẫu đã hết hạn mà không có thông tin chẩn đoán.

## 7. Cấu hình Java phải đi qua đường triển khai thật

Một mẫu cấu hình Spring Boot dùng PEM SSL bundle:

```yaml
spring:
  ssl:
    bundle:
      pem:
        redis-client:
          truststore:
            certificate: file:/tls/ca.crt
          keystore:
            certificate: file:/tls/client.crt
            private-key: file:/tls/client.key
  data:
    redis:
      client-type: lettuce
      host: redis.test.local
      port: 6379
      username: app-reader
      password: ${REDIS_APP_TEST_PASSWORD}
      connect-timeout: 2s
      timeout: 1s
      ssl:
        enabled: true
        bundle: redis-client
```

Ví dụ giả định hostname có thể phân giải từ nơi Java chạy và certificate server có SAN tương ứng. Private key fixture và password phải được cấp bằng cơ chế test phù hợp, không in vào log.

Nếu client chạy trên host còn Redis trong container, hostname/port quảng bá và ánh xạ mạng phải phù hợp. Một cổng ngẫu nhiên được Testcontainers cấp không tự làm tên trong certificate đúng với địa chỉ client đang dùng.

Ca test nên khởi động application context với đúng factory/template cần kiểm tra, rồi gọi service hoặc adapter thật. Một connection thủ công có cấu hình đúng không chứng minh bean trong ứng dụng cũng dùng cùng trust store và credential.

## 8. Kiểm tra quyền lệnh và quyền key riêng rẽ

Với `app-reader`, các ca có ích gồm:

| Thao tác | Kỳ vọng |
|---|---|
| GET key `app:{acl-fixture}:catalog:815` đã có | Thành công và đúng value |
| GET key trong namespace cho phép nhưng chưa có | Cache miss bình thường |
| GET key `private:{acl-fixture}:catalog:815` | Bị từ chối |
| GET key cấm chưa tồn tại | Vẫn bị từ chối, không coi là cache miss |
| SET vào key được phép đọc | Bị từ chối vì user không có quyền SET |
| FLUSHALL, CONFIG hoặc thay ACL | Không có quyền quản trị ngoài hợp đồng |

Với `app-writer`, cần xác minh SET/GET/DEL trong namespace được phép và các thao tác tương tự ngoài namespace bị từ chối.

Đừng chỉ thử lệnh không được cấp như FLUSHALL. Ca GET key cấm chứng minh giới hạn key đang được áp dụng ngay cả khi bản thân lệnh GET được cho phép.

Cũng đừng chỉ thử key cấm. Ca SET trong key được đọc chứng minh giới hạn lệnh, không chỉ giới hạn tên key.

Sau một thao tác ghi bị từ chối, dùng observer quản trị fixture để xác minh dữ liệu không bị thay đổi theo hợp đồng ca test. Không cấp thêm quyền cho tài khoản đang thử chỉ để nó tự đọc một key bị cấm rồi làm mất mục tiêu phân quyền.

## 9. Lệnh nhiều khóa cần kiểm tra toàn bộ key

Một request:

```redis
MGET app:{acl-fixture}:catalog:815 private:{acl-fixture}:catalog:815
```

chứa cả key cho phép và key cấm. Khi policy không cho truy cập toàn bộ key theo yêu cầu của lệnh, không nên có kết quả thành công làm lộ một phần dữ liệu ngoài quyền.

Với lệnh ghi nhiều khóa phù hợp, test cũng phải kiểm tra không có thay đổi trái hợp đồng sau khi ACL từ chối. Key fixture và cấu hình cần tránh một lỗi khác, như CROSSSLOT hoặc WRONGTYPE, trở thành lý do thực sự của test đỏ.

Điều này không đồng nghĩa pipeline là một lệnh nhiều khóa nguyên tử. Một pipeline gồm một lệnh được phép và một lệnh bị cấm có thể có kết quả riêng: lệnh được phép đã thực hiện, lệnh cấm báo lỗi. Test wrapper phải đọc và xử lý từng phản hồi, không giả định ACL lỗi ở một phần tử rollback toàn batch.

## 10. Key pattern không phải bộ lọc mọi dữ liệu nhìn thấy

Pattern `~app:*` giới hạn truy cập key theo các lệnh và rule tương ứng. Nó không tự là một bộ lọc kết quả tổng quát cho mọi lệnh quan sát server.

Nếu cấp quyền các lệnh như SCAN, KEYS, MONITOR hoặc lệnh quản trị rộng, cần xem chúng có thể tiết lộ tên key hoặc hoạt động ngoài ý định không. Đừng giả định `SCAN MATCH app:*` trong code là một ranh giới bảo mật do server bắt buộc; caller có thể gửi tham số khác nếu tài khoản cho phép.

Database số cũng không tự tạo tài khoản riêng cho từng database. Phân quyền phải dựa trên cơ chế Redis hỗ trợ và cách ứng dụng dùng key, không dựa vào giả định rằng database 1 là một vùng bảo mật độc lập.

ACL key-level còn không tự làm phân quyền theo từng field JSON hoặc từng field Hash theo mọi nhu cầu nghiệp vụ. Nếu nhiều người dùng cuối chia sẻ cùng tài khoản Redis, việc người nào được thấy field nào vẫn cần một thiết kế ở tầng ứng dụng hoặc mô hình dữ liệu thích hợp.

## 11. Channel Pub/Sub có phạm vi quyền riêng

Key pattern và channel pattern là hai phạm vi khác nhau. Một user đọc key `app:*` không tự có quyền publish hoặc subscribe channel tương tự.

Với publisher ở fixture:

```redis
PUBLISH app:events:orders test-message
```

cần thành công theo quyền đã cấp, còn:

```redis
PUBLISH private:events:orders test-message
```

cần bị từ chối.

Nếu có subscriber, tạo user và policy subscriber riêng, rồi kiểm tra SUBSCRIBE/UNSUBSCRIBE cùng những lệnh client thật sự cần. Pattern subscription có quy tắc so khớp quyền cần được thử cụ thể; không suy ra một rule cho channel trực tiếp tự cho phép mọi biến thể PSUBSCRIBE mà ứng dụng có thể gửi.

Số subscriber nhận được bằng không không phải một lỗi ACL của PUBLISH. Đó là kết quả nghiệp vụ của việc không có người nhận ở thời điểm đó. Cần phân biệt error reply với giá trị trả về hợp lệ.

## 12. Lua và transaction không vượt qua ACL

Có quyền gọi EVAL hoặc EXEC không có nghĩa mọi lệnh con hoặc mọi key đều được phép.

Các ca nên thử gồm:

- Script chỉ đọc key được phép theo hợp đồng.
- Script cố đọc key cấm đã khai báo trong KEYS.
- Script gọi một lệnh mà user không có quyền.
- Transaction queue một lệnh bị cấm.
- Transaction hoặc pipeline có hỗn hợp thao tác được phép và bị cấm.

Dùng script nhỏ với thứ tự đã biết. Nếu muốn kiểm tra “từ chối trước khi có ghi”, đặt lệnh cần kiểm tra ở đầu hoặc chọn script chỉ có một thay đổi. Nếu một script đã ghi rồi mới gặp lỗi, Redis không có rollback tổng quát để tự hoàn tác mọi ghi trước đó.

Assertion cần kiểm tra trạng thái cuối qua observer phù hợp, không chỉ có exception. Chi tiết lỗi ở queue, EXEC hoặc runtime của script cũng cần được phân biệt theo server và client đang thử.

Không cấp toàn bộ category scripting/transaction cho ứng dụng chỉ để một test đơn lẻ qua được. Cần biết các thao tác thật sự cần và khả năng rộng thêm khi dùng những quyền đó.

## 13. Kiểm tra framework có lệnh phụ trợ cần quyền

Một service nhìn như chỉ `save(entity)` có thể tạo nhiều thao tác Redis:

| Tính năng | Những nhóm thao tác có thể phát sinh |
|---|---|
| Repository | Hash, Set chỉ mục, metadata, expiration và notification |
| Spring Cache | Đọc/ghi entry, TTL, xóa key và clear theo writer |
| Streams | Đọc group, pending, claim, xác nhận và DLQ |
| Cluster | Khám phá topology và redirect theo client |
| Health check | Probe như PING hoặc thao tác kiểm tra được cấu hình |

Bộ test cần đi qua chính đường đó để phát hiện quyền còn thiếu. Một test GET/SET trực tiếp chưa chứng minh Repository cập nhật index hoặc consumer phục hồi pending được phép.

Nếu adapter muốn thay cấu hình notification bằng lệnh CONFIG nhưng môi trường quản lý không cho phép, cần dùng cách cấu hình phù hợp với dịch vụ và kiểm thử listener thật. Cấp quyền quản trị rộng không phải giải pháp mặc định cho một yêu cầu ứng dụng giới hạn.

Ngược lại, nếu một feature không được phép dùng trong triển khai, test nên làm rõ giới hạn đó thay vì làm mọi user có quyền giống admin.

## 14. Credential rotation và connection đang mở

Đổi password không đồng nghĩa mọi connection đã xác thực bị ngắt ngay. Một pool có thể tiếp tục dùng các phiên cũ, trong khi connection mới xác thực bằng secret mới.

Cần thử hai đường riêng:

```text
connection đã mở trước thay đổi
connection mới được tạo sau thay đổi
```

Các ca có ích:

1. Password cũ không xác thực được trên connection mới sau khi bị thu hồi theo policy.
2. Password mới hoạt động trên connection mới.
3. Ứng dụng có thể chuyển tài nguyên kết nối sang secret mới theo quy trình triển khai.
4. Nếu yêu cầu thu hồi phiên ngay, cơ chế quản trị được chọn thực sự chấm dứt các phiên cũ.
5. Không tạo bão reconnect hoặc giữ thread/client cũ không giới hạn.

Thay quyền lệnh của user cũng cần được kiểm tra với connection đã xác thực: đừng nhầm việc phiên còn tồn tại với việc nó mãi giữ nguyên mọi quyền cũ.

Tương tự, xoay certificate cần kiểm tra connection mới thực hiện handshake với bộ tin cậy và certificate mới. Một TLS session đang mở không tự thực hiện lại toàn bộ handshake chỉ vì file certificate đã thay đổi.

## 15. Sentinel, replica và Cluster phải có policy nhất quán

Không giả định ACL và certificate được triển khai tới mọi node chỉ vì dữ liệu Redis đang replication. Chính sách quyền và secret cần được quản lý trên các endpoint liên quan theo cơ chế cấu hình của hệ thống.

Khi failover:

- User ứng dụng có tồn tại với policy đúng trên primary mới không?
- Credential có hợp lệ ở node mới không?
- Certificate node mới có được client tin và có hostname phù hợp không?
- Client có đang dùng đúng credential cho Sentinel và data node không?
- Quyền khám phá topology của client có đủ theo cấu hình không?

Với Cluster, cần thử key đi tới nhiều primary, không chỉ một seed. Một node cấu hình rộng hơn các node khác có thể tạo lỗ hổng hoặc làm test thành công tùy slot một cách khó hiểu.

Cũng cần kiểm tra replica nếu ứng dụng đọc replica. Quyền đọc, TLS và credential của đường đó phải thuộc cùng hợp đồng đã định, còn độ trễ replication là một vấn đề riêng với lỗi phân quyền.

## 16. Ghi bằng chứng mà không làm lộ secret

Mỗi ca test nên ghi được:

| Bằng chứng | Nội dung phù hợp |
|---|---|
| Danh tính | Username thử, không ghi password |
| Đường kết nối | Loại topology, endpoint cần thiết, TLS có bật không |
| Certificate fixture | Tên fixture, CA và thời hạn đã biết, không ghi private key |
| Thao tác | Lệnh, namespace và loại quyền được thử |
| Kết quả | Thành công, lỗi TLS, lỗi xác thực, lỗi ACL hoặc lỗi khác |
| Readback | Trạng thái trước/sau cho thao tác có khả năng ghi |
| Phiên bản | Redis, client và dòng cấu hình Spring liên quan |

ACL LOG có thể hỗ trợ điều tra các lần bị từ chối trong môi trường thử. Nó là tín hiệu bổ sung, không thay thế assertion của client và readback. Nội dung có thể chứa username, key hoặc channel nên cần được xử lý theo mức nhạy cảm phù hợp.

Không in URI đầy đủ nếu nó chứa credential. Không đặt password trong command line hoặc exception tự tạo khi có cách cấp secret phù hợp hơn. Một bài kiểm thử bảo mật không nên tự tạo một đường rò rỉ secret qua log CI.

## 17. Tránh test âm tính thành công vì sai nguyên nhân

Một test “app-reader không đọc được private key” có thể xanh vì:

```text
certificate sai
password sai
endpoint không tồn tại
key dùng sai cấu trúc
thật sự bị ACL từ chối
```

Chỉ trường hợp cuối chứng minh rule key mà test đang nhắm tới.

Trình tự tốt là xác minh một thao tác hợp lệ qua cùng danh tính và đường kết nối trước, rồi thực hiện thao tác bị cấm và kiểm tra loại lỗi phù hợp. Các ca cố ý làm TLS hoặc password sai là những test khác, với mục tiêu riêng.

Tương tự, một test cấm SET có thể thất bại vì value không serialize được trước khi tới Redis. Cần dùng payload hợp lệ và cùng đường serialize đã kiểm tra để lỗi ACL thật sự là nguyên nhân.

Không để test bắt mọi `Exception` rồi coi là đạt yêu cầu từ chối. Lỗi hạ tầng hoặc lỗi code cũng sẽ làm ca đó xanh giả.

## 18. Ma trận kiểm chứng trước triển khai

Một tập ca có thể gồm:

1. TLS hợp lệ, hostname hợp lệ và thao tác ứng dụng được phép.
2. CA sai, hostname sai, certificate hết hạn và thiếu client certificate theo chế độ đã chọn.
3. Anonymous, username sai, password sai và user không được phép hoạt động.
4. GET key cho phép, GET key cấm và GET key cấm chưa tồn tại.
5. Lệnh ghi bị cấm trên key được phép đọc.
6. Lệnh quản trị không thuộc hợp đồng ứng dụng bị từ chối.
7. Lệnh nhiều khóa có một key ngoài quyền.
8. Channel publish/subscribe được phép và channel bị cấm.
9. Lua, transaction và pipeline được kiểm tra theo từng lệnh và trạng thái sau lỗi.
10. Repository, Cache, Streams hoặc tính năng framework thật có đủ đúng quyền.
11. Credential/certificate rotation với cả connection cũ và mới.
12. Failover hoặc định tuyến Cluster đi tới node có cùng policy và đường TLS hợp lệ.
13. Log và báo cáo không làm lộ secret.

Kiểm thử ACL/TLS có giá trị khi chứng minh được cả khả năng phục vụ hợp lệ lẫn ranh giới bị từ chối. Khi tách đúng lớp lỗi, dùng danh tính ứng dụng thật và đối soát tác động sau mỗi thao tác, nhóm phát triển có thể biết cấu hình quyền đang bảo vệ điều gì thay vì chỉ biết Redis đã kết nối được.