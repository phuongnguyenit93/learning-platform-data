# READONLY sau failover và máy khách giữ primary cũ

Sau failover, một node từng nhận ghi có thể trở thành replica. Nếu ứng dụng Java vẫn dùng connection hoặc pool trỏ tới node đó, lệnh ghi có thể bị từ chối với lỗi `READONLY`. TCP vẫn mở, `PING` vẫn thành công và nhiều lệnh đọc vẫn hoạt động, nên một health check đơn giản có thể không phát hiện đường ghi đã sai.

Cách khôi phục là xác định primary hiện tại theo topology được quản lý và đưa đường ghi của client về đúng nơi. Biến replica thành writable hoặc promote tùy tiện một node chỉ để hết lỗi không sửa được vấn đề định tuyến và có thể làm dữ liệu phân kỳ.

Bài học dùng Redis 7.2 làm mốc khái niệm. Ví dụ cấu hình Spring Boot lấy dòng 3.2 với Lettuce; hành vi reconnect, topology refresh và cách bọc ngoại lệ cần được kiểm tra theo phiên bản client đang triển khai.

## 1. Hiểu đúng phản hồi READONLY

Một thông báo thường gặp:

```text
READONLY You can't write against a read only replica.
```

Nội dung chi tiết có thể khác theo phiên bản. Điều quan trọng là mã lỗi cho biết một thao tác ghi đã đi vào node hoặc đường xử lý không cho phép ghi theo vai trò hiện tại.

Các khả năng cần xem xét:

| Tình huống | Vì sao xuất hiện |
|---|---|
| Primary cũ đã thành replica | Client giữ endpoint hoặc socket cũ |
| Dùng nhầm read endpoint | Đường cấu hình chỉ phù hợp cho đọc |
| Kết nối trực tiếp một replica | Client không dùng cơ chế khám phá primary cần thiết |
| Pool mới vẫn lấy địa chỉ cũ | Nguồn cấu hình, DNS hoặc topology cache chưa đúng |
| Nhiều bean/factory khác nhau | Đã sửa một client nhưng service lỗi dùng client khác |
| Truy cập node cụ thể trong Cluster | Bỏ qua hoặc không cập nhật đúng định tuyến theo slot |

Một lỗi ACL thiếu quyền ghi thường là `NOPERM`, không phải cùng một nguyên nhân. Một lỗi timeout cũng không tương đương với READONLY. Cần đọc phản hồi gốc qua các lớp ngoại lệ của client/Spring.

## 2. Timeline khiến connection cũ trở nên sai

```text
Trước failover:
    ứng dụng -> node A, A là primary
    node B là replica của A

Sau failover:
    B được chọn làm primary
    A quay lại hoặc được tái cấu hình thành replica của B
    ứng dụng vẫn dùng connection/pool -> A

Kết quả:
    PING tới A có thể thành công
    GET trên A có thể trả dữ liệu theo đường đọc
    SET trên A bị READONLY
```

Connection biết địa chỉ vật lý mà nó đã nối tới. Vai trò của server ở địa chỉ đó có thể thay đổi trong khi địa chỉ và socket không đổi.

Cơ chế reconnect chỉ giúp khi connection bị lỗi hoặc được làm mới theo chính sách. Nếu A vẫn hoạt động tốt như replica, một client standalone có thể không có lý do mạng để tự chuyển sang B. Nó cũng không tự biết B là primary mới nếu chưa được cấu hình cơ chế topology phù hợp.

Vì vậy, “client có auto-reconnect” không có nghĩa “client tự khám phá mọi primary mới”.

## 3. Xác định node thật sự nhận lệnh

Trước hết khoanh các request hoặc instance còn lỗi:

- Một pod hay toàn bộ ứng dụng?
- Chỉ đường ghi hay cả kết nối đọc?
- Chỉ một pool/factory hay nhiều đường truy cập Redis?
- Lỗi chỉ tồn tại trong khoảng failover hay kéo dài sau khi topology đã ổn định?
- Endpoint ghi có đổi theo cấu hình hoặc DNS không?

Nên ghi thông tin không nhạy cảm như instance ứng dụng, tên pool, loại topology, endpoint thực tế và thời điểm nhận READONLY. Không log password hoặc URI có credential.

Có thể dùng connection name theo ứng dụng và instance để hỗ trợ liên hệ với server. Tên thuộc connection, không nên đổi tùy tiện theo mỗi request trên một connection dùng chung.

Nếu chỉ xem cấu hình host trong YAML, có thể bỏ qua địa chỉ mà connection đang mở thật sự dùng. Cần nối số liệu phía client với quan sát server tương ứng, đặc biệt khi DNS hoặc topology đã thay đổi.

## 4. Kiểm tra vai trò, không chỉ kiểm tra PING

Trên endpoint nghi vấn:

```redis
ROLE
INFO replication
```

Cần xem nó đang là primary hay replica, theo upstream nào và tình trạng liên kết replication. Một số phản hồi hoặc field vẫn dùng từ `master`/`slave` theo giao thức tương thích, dù tài liệu dùng primary/replica.

PING chỉ kiểm tra một đường lệnh cơ bản. Nó không chứng minh connection phù hợp để ghi.

Khi cần liên hệ một connection ứng dụng cụ thể, có thể dùng thông tin client của chính connection đó và công cụ quan sát phía server với quyền phù hợp. Một lệnh ROLE qua connection quản trị tới node B không chứng minh request lỗi vừa đi tới B; nó có thể đã đi tới A.

Kiểm tra vai trò trước mỗi lệnh ghi cũng không tạo bảo đảm tuyệt đối. Server có thể đổi vai trò giữa hai lệnh. Vai trò là bằng chứng chẩn đoán và health, còn từng lệnh vẫn phải xử lý lỗi theo hợp đồng.

## 5. Đối chiếu với nguồn topology có thẩm quyền

### 5.1. Sentinel

Gửi tới Sentinel:

```redis
SENTINEL get-master-addr-by-name commerce-master
SENTINEL master commerce-master
SENTINEL replicas commerce-master
SENTINEL sentinels commerce-master
```

Tên `commerce-master` phải đúng tên master mà Sentinel quản lý. Có thể cần đối chiếu nhiều Sentinel và trạng thái failover, không chỉ tin một kết quả cũ được lưu từ trước.

Sau đó xác minh endpoint được chọn có vai trò phù hợp và truy cập được từ nơi ứng dụng Java chạy.

### 5.2. Cluster

Trên Cluster:

```redis
CLUSTER INFO
CLUSTER NODES
CLUSTER KEYSLOT app:{order:815}:status
```

Cần xác định chủ sở hữu slot của key đang lỗi và topology mà client đang giữ. Tùy đường lệnh và trạng thái cụm, có thể xuất hiện READONLY, MOVED, ASK hoặc lỗi kết nối liên quan.

`cluster_state` khỏe trên một node không chứng minh service đã dùng đúng cluster-aware client hoặc connection của nó đã được điều hướng đúng.

### 5.3. Endpoint được nền tảng quản lý

Nếu dùng một write endpoint do nền tảng cung cấp, cần xem hợp đồng của endpoint đó: nó là proxy, DNS thay đổi theo primary hay một cơ chế khác. Không giả định một tên chứa chữ “redis” tự luôn trỏ đúng nơi ghi.

## 6. Nguyên nhân phổ biến: dùng khám phá một lần rồi giữ địa chỉ tĩnh

Một ứng dụng có thể làm:

```text
lúc startup:
    hỏi Sentinel lấy master address
    tạo standalone pool tới địa chỉ đó

lúc phục vụ:
    chỉ dùng standalone pool
    không còn theo dõi Sentinel
```

Cách này có khám phá ở thời điểm khởi động nhưng không có đầy đủ vòng đời cập nhật topology. Sau failover, pool vẫn mở connection tới master cũ hoặc kết nối lại đúng địa chỉ cũ.

Các biến thể khác:

- Copy IP primary hiện tại vào biến môi trường.
- Dùng hostname của một pod Redis cụ thể thay cho endpoint theo vai trò.
- Load balancer phân phối ghi tới cả primary và replica.
- DNS đã thay nhưng các socket cũ còn mở.
- Chỉ tạo lại connection mà không cập nhật nguồn endpoint.

Đóng socket cũ rồi mở lại cùng địa chỉ replica không sửa được lỗi định tuyến. Cần sửa nguồn xác định primary hoặc sử dụng client có khả năng quản lý topology đúng mô hình.

## 7. Cấu hình Sentinel trong Spring cần đủ hai đường xác thực

Một cấu hình minh họa:

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      username: ${REDIS_DATA_USERNAME}
      password: ${REDIS_DATA_PASSWORD}
      connect-timeout: 2s
      timeout: 1s
      sentinel:
        master: commerce-master
        nodes:
          - sentinel-a.internal:26379
          - sentinel-b.internal:26379
          - sentinel-c.internal:26379
        username: ${REDIS_SENTINEL_USERNAME}
        password: ${REDIS_SENTINEL_PASSWORD}
```

Mẫu thuộc tính lấy Boot 3.2 làm mốc và chưa mô tả toàn bộ TLS của từng môi trường. Credential Sentinel và data node là các phạm vi riêng, không mặc định giống nhau.

Cần kiểm tra:

- Dependency và connection factory thật sự dùng Sentinel.
- Tên master chính xác.
- Sentinel seed truy cập được.
- Địa chỉ data node Sentinel trả về cũng truy cập được.
- User, ACL và certificate phù hợp trên primary mới.
- Không có một bean standalone thủ công làm service bỏ qua cấu hình trên.

Một `StringRedisTemplate` thread-safe dùng factory standalone vẫn là đường standalone. Thread safety không bổ sung khả năng khám phá Sentinel.

Với Jedis, một pool standalone trỏ host/port không có cùng vòng đời với cấu hình Sentinel-aware. Với Lettuce, một RedisClient standalone cũng không tự trở thành connection quản lý master/replica chỉ vì server phía dưới có replica.

## 8. Với Cluster, giữ định tuyến theo slot trong client

Một cấu hình Boot 3.2 minh họa:

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      username: ${REDIS_USERNAME}
      password: ${REDIS_PASSWORD}
      cluster:
        nodes:
          - redis-a.internal:6379
          - redis-b.internal:6379
          - redis-c.internal:6379
        max-redirects: 5
      lettuce:
        cluster:
          refresh:
            adaptive: true
            period: 30s
```

Các node là seed để khám phá topology; chúng không phải tập endpoint mà ứng dụng tự chọn ngẫu nhiên cho mọi lệnh.

Topology refresh giúp client cập nhật thay đổi theo cơ chế hỗ trợ, nhưng phải có địa chỉ quảng bá đúng, quyền truy cập và kết nối mạng phù hợp tới các node liên quan. Thêm refresh không sửa được hostname bên trong container mà ứng dụng bên ngoài không phân giải được.

Tránh một đường code lấy connection trực tiếp tới node cụ thể rồi gửi mọi lệnh ghi qua đó, bỏ qua routing của client Cluster. Nếu có lý do dùng API theo node, quyền sở hữu và điều kiện topology phải được kiểm soát rõ.

Read preference dành cho replica trong những API hỗ trợ thường điều khiển đường đọc theo hợp đồng client, không phải một yêu cầu biến replica thành nơi ghi. Cần xem chính command và connection thực tế, không chỉ thấy một tùy chọn đọc replica rồi kết luận mọi ghi đã được route sai theo cùng cách.

## 9. DNS thay đổi không tự di chuyển socket đang mở

Nếu write endpoint hoạt động bằng thay đổi DNS, có nhiều lớp cần xem:

```text
DNS của nền tảng
    -> bộ phân giải hệ điều hành/JVM/client
    -> địa chỉ khi mở connection
    -> socket được pool giữ lâu
```

Một socket tới IP cũ không tự chuyển sang IP mới khi DNS thay đổi. Reconnect có thể tiếp tục dùng thông tin cache tùy cơ chế phân giải và cấu hình.

Cần xác minh:

- Hostname mà client dùng là đúng write endpoint.
- Địa chỉ thực tế mà connection mới nhận được.
- Hành vi cache DNS của JVM và client.
- Thời gian sống connection và cách loại connection cũ.
- Sự phù hợp giữa timeout/retry với cửa sổ thay đổi endpoint.

Không đặt mọi TTL cache DNS về 0 như một biện pháp chung mà chưa hiểu tải và hợp đồng của hạ tầng. Cũng không ghim IP mới vào code như cách thay thế lâu dài cho cơ chế khám phá đã được thiết kế.

## 10. Pool khỏe về TCP vẫn có thể sai về vai trò

Một connection tới replica có thể qua được test PING lúc mượn. Nó không bị xem là socket hỏng chỉ vì không phù hợp với đường ghi.

Những điểm cần xem trong pool:

- Pool lấy endpoint từ đâu và có cập nhật khi topology đổi không?
- Các connection cũ có được loại hoặc chuyển giao theo cơ chế client không?
- `close()` trên tài nguyên mượn là trả pool hay thật sự hủy connection?
- Có pool/factory khác vẫn được một service giữ lại không?
- Một đợt reconnect có tạo thêm pool/client mà không đóng tài nguyên cũ không?

Chỉ gọi `close()` trên một lease có thể trả nó về pool. Muốn loại tài nguyên sai trạng thái hoặc sai endpoint cần dùng cơ chế phù hợp của client/pool, trong một quy trình cập nhật topology có điều phối.

Không tạo client mới trong mỗi catch READONLY. Nhiều request cùng lỗi có thể tạo bão kết nối và rò rỉ thread. Việc thay tài nguyên cấp ứng dụng nên tập trung, có giới hạn và chỉ công bố tài nguyên mới khi nó dùng đúng nguồn topology.

## 11. Phục hồi đường ghi theo thứ tự có kiểm chứng

Một trình tự xử lý có thể là:

1. Khoanh instance, pool và endpoint đang trả READONLY.
2. Xác minh vai trò endpoint đó và primary hiện tại theo nguồn topology.
3. Kiểm tra client có đúng chế độ Sentinel/Cluster/write endpoint không.
4. Sửa nguồn endpoint hoặc kích hoạt cơ chế cập nhật được client hỗ trợ.
5. Loại đường connection cũ theo vòng đời tài nguyên, giữ các tác vụ đang bay được phân loại.
6. Thử ghi trong namespace probe được phép, có TTL/cleanup rõ ràng.
7. Xác minh lưu lượng nghiệp vụ phục hồi ổn định và không còn retry nóng.
8. Đối soát những thao tác chưa rõ kết quả trong cửa sổ failover.

Một probe ghi có thể dùng key riêng và nội dung không nhạy cảm. Không ghi đè một key sản phẩm thật chỉ để kiểm tra vai trò.

Với Cluster, một probe ở một slot không đại diện cho mọi shard. Cần kiểm tra phạm vi slot bị ảnh hưởng và đường route tương ứng.

Restart một instance có thể tạm làm mới tài nguyên, nhưng chỉ là biện pháp có giới hạn nếu nguyên nhân cấu hình chưa được sửa. Nếu nó lại tạo standalone pool tới địa chỉ cũ, lỗi sẽ quay lại.

## 12. Không dùng READWRITE để sửa vai trò server

Trong Redis Cluster, lệnh `READONLY` và `READWRITE` có ngữ nghĩa đối với chế độ connection và việc đọc/định tuyến theo vai trò. `READWRITE` không promote một replica thành primary và không làm nó được phép nhận mọi ghi nghiệp vụ.

Tương tự, thay cấu hình để replica nhận ghi không làm nó trở thành primary mà Sentinel hoặc Cluster đã chọn. Các ghi cục bộ có thể không nằm trong dòng dữ liệu có thẩm quyền và có nguy cơ bị mất khi replication tiếp tục.

`REPLICAOF NO ONE` là thao tác thay đổi topology, không phải một lệnh chẩn đoán vô hại để hết READONLY. Nếu hệ thống có cơ chế failover được quản lý, một thay đổi promote thủ công cần thuộc quy trình topology đã xác định.

Mục tiêu là đưa client về primary đúng. Replica từ chối ghi có thể đang bảo vệ dữ liệu theo đúng vai trò của nó.

## 13. Retry theo kết quả của từng thao tác

Với một lệnh ghi đơn nhận READONLY rõ ràng từ replica, lệnh đó đã bị từ chối theo vai trò trên đường thực thi ấy. Nhưng cả workflow có thể chứa những bước thành công trước đó hoặc những attempt khác chưa rõ kết quả.

Ví dụ:

```text
attempt 1: ghi tới primary cũ, phản hồi bị mất
failover xảy ra
attempt 2: cùng địa chỉ nay là replica, nhận READONLY
```

Không được suy ra attempt 1 chắc chắn chưa ghi chỉ vì attempt 2 bị READONLY.

Cần phân biệt:

| Tình huống | Phản ứng cần thiết |
|---|---|
| READONLY rõ ràng | Sửa/refresh đường ghi, retry theo hợp đồng và deadline |
| Timeout hoặc mất kết nối | Giữ trạng thái chưa rõ, dùng idempotency hoặc đối soát |
| NOPERM sau chuyển primary | Kiểm tra ACL trên node mới, không coi là cùng lỗi route |
| WRONGPASS/NOAUTH trên node mới | Kiểm tra credential và cấu hình phân phối |
| Pipeline hoặc script có lỗi | Xem từng phản hồi và các tác động trước đó |

Ngay cả việc ghi lại cùng value cũng cần xét cạnh tranh: một lần retry cũ có thể ghi đè một trạng thái mới hơn. Với dữ liệu có phiên bản hoặc tác dụng phụ nhạy cảm, cần operation ID hoặc điều kiện cập nhật thích hợp.

Retry phải có tổng deadline, số lần giới hạn và giãn cách phù hợp. Nếu nguồn topology vẫn trả một endpoint sai hoặc không truy cập được, retry nhanh liên tục chỉ làm tăng tải.

## 14. Đừng để fallback che đường ghi bị hỏng

Một service cache có thể được phép bỏ qua một cache put lỗi và trả dữ liệu nguồn. Điều đó không áp dụng mặc định cho khóa điều phối, dấu idempotency, Stream hoặc trạng thái quan trọng.

Những lỗi dễ xuất hiện:

- Catch mọi Redis exception rồi ghi log mức thấp, để đường ghi hỏng nhiều giờ.
- Đổi cache write lỗi thành cache miss và đẩy tải lớn sang database.
- Coi một yêu cầu đã hoàn tất dù chỉ cập nhật database mà bước chuyển trách nhiệm cần thiết chưa có.
- Ack một thông điệp dù thao tác Redis tiếp theo chưa được thực hiện.
- Retry tác dụng phụ ngoài Redis vì tưởng toàn workflow đã rollback.

Chính sách lỗi cần theo vai trò dữ liệu và giữ metric cho READONLY ngay cả khi API bên ngoài vẫn thành công nhờ fallback.

## 15. Chú ý split-brain và primary cũ chưa bị demote

READONLY là một dấu hiệu hữu ích khi node cũ đã trở thành replica. Nhưng không thấy READONLY cũng không chứng minh client đang ghi vào primary có thẩm quyền.

Trong một partition, client có thể còn truy cập node cũ trong khi Sentinel hoặc phần khác của hệ thống đã chọn hướng phục vụ khác. Một số ghi ở phía cũ có thể bị mất sau khi topology hội tụ.

Do đó, chẩn đoán không chỉ hỏi “node này có trả role master không”, mà còn phải đối chiếu với cơ chế quản lý topology và tình trạng partition. Một node bị cô lập có thể có tầm nhìn khác.

Nếu nghiệp vụ cần quyền thực hiện tác dụng phụ độc quyền chặt, có thể cần fencing hoặc ràng buộc ở hệ thống đích. Việc đổi role hoặc đặt lease một mình không làm một worker cũ đang chạy ngừng ngay tác dụng phụ bên ngoài.

## 16. Kiểm thử đúng connection đã sống qua failover

Một bài test phù hợp nên:

1. Khởi động topology và xác minh baseline.
2. Tạo client/pool theo cấu hình ứng dụng, thực hiện ghi thành công.
3. Giữ tài nguyên đó sống, rồi gây failover trong môi trường test.
4. Cho primary cũ trở lại theo vai trò mới hoặc tạo tình huống connection hướng về node đã demote.
5. Quan sát READONLY, reconnect, refresh và đường ghi được chọn.
6. Xác minh client tự phục hồi trong ngân sách mà không phải thay host thủ công.
7. Đối soát operation ID và công việc đang bay.
8. Kiểm tra node cũ không bị ứng dụng ép nhận ghi trái topology.

Nếu chỉ tạo một client mới sau khi failover đã hoàn tất, test có thể không chạm lỗi pool hoặc connection lâu dài mà production đang gặp.

Các ca bổ sung gồm một pod giữ cấu hình cũ, DNS thay đổi nhưng socket còn mở, credential không đồng bộ ở primary mới và địa chỉ Sentinel trả về không truy cập được từ Java.

Với Cluster, cần có workload trên slot bị failover và slot đối chứng. Không chỉ kiểm tra seed còn trả PING.

## 17. Quan sát phục hồi theo từng đường truy cập

Các metric hữu ích:

- READONLY theo instance, pool và loại thao tác.
- Reconnect, topology refresh và thay đổi endpoint.
- Pool active/idle/wait, số connection mới và số tài nguyên bị loại.
- Tỷ lệ ghi thành công, timeout và kết quả chưa rõ.
- Thời gian từ failover tới chuỗi ghi ổn định.
- Tải fallback và lỗi ACL/xác thực sau chuyển vai trò.

Giữ label có giới hạn, không đưa key hoặc operation ID không giới hạn vào metric. Định danh từng thao tác có thể nằm trong log/trace theo chính sách bảo vệ dữ liệu.

Một đỉnh READONLY ngắn trong cửa sổ failover có thể nằm trong ngân sách đã thiết kế. READONLY kéo dài khi topology đã ổn định thường cần điều tra nguồn endpoint, bean và vòng đời tài nguyên, thay vì chỉ tăng số lần retry.

Health cũng cần theo chức năng. Một connection replica khỏe cho đọc không nhất thiết làm write readiness đạt yêu cầu. Đồng thời, không đưa mọi lỗi phụ thuộc vào liveness để khởi động lại hàng loạt instance mà không sửa được Redis.

## 18. Checklist kết luận sự cố

Một kết luận có thể kiểm chứng cần trả lời:

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Lệnh lỗi đã tới node nào? | Endpoint/connection thực tế liên hệ với request |
| Node đó đang có vai trò gì? | ROLE/replication và thời điểm quan sát |
| Primary đúng là ai? | Sentinel, slot owner hoặc nguồn quản lý endpoint |
| Vì sao client giữ node cũ? | Cấu hình standalone, cache địa chỉ, pool hoặc đường code cụ thể |
| Đã sửa cơ chế nào? | Khám phá topology, endpoint hoặc vòng đời connection |
| Ghi đã phục hồi chưa? | Probe và lưu lượng thật ổn định trong deadline |
| Có kết quả chưa rõ cần đối soát không? | Nhật ký từng attempt và operation ID |
| Có ngăn tái diễn không? | Test tài nguyên lâu dài qua failover và metric phù hợp |

READONLY sau failover thường là điểm giao giữa vai trò server đã thay đổi và trạng thái client chưa theo kịp. Khi xác định đúng node nhận lệnh, sửa cơ chế khám phá và giữ ranh giới retry rõ ràng, ứng dụng Java có thể phục hồi đường ghi mà vẫn tôn trọng topology và trách nhiệm dữ liệu.