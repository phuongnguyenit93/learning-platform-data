# Kiểm thử failover với replica, Sentinel và Cluster

Failover không chỉ là một replica đổi vai trò thành primary. Đối với ứng dụng Java, thành công còn đòi hỏi client khám phá đúng nơi ghi mới, các thao tác tiếp tục trong thời gian cho phép, dữ liệu được đối soát và những kết quả chưa rõ không tạo tác dụng phụ lặp.

Một Redis replica, một hệ Sentinel và một Redis Cluster có cơ chế khôi phục khác nhau. Vì vậy, không thể dùng cùng một thao tác “dừng Redis rồi đợi PING” để chứng minh mọi mô hình đều sẵn sàng khi có lỗi. Bài học xây dựng phương pháp kiểm thử có kiểm soát, phân biệt mất dữ liệu với mất phản hồi và đo khả năng phục hồi qua chính đường client của ứng dụng.

Các khái niệm và lệnh minh họa phù hợp với Redis 7.2. Khi triển khai bài kiểm thử, cần cố định phiên bản server, client Java, cấu hình replication và các ngưỡng failover thực tế mà dự án phải hỗ trợ.

## 1. Ba topology có ba trách nhiệm khác nhau

| Topology | Cơ chế chính | Điều không tự có |
|---|---|---|
| Primary cùng replica | Sao chép dữ liệu từ primary | Không tự bầu và quảng bá primary mới như Sentinel/Cluster |
| Sentinel | Giám sát Redis, điều phối failover và cung cấp khám phá primary | Không phân mảnh key theo hash slot |
| Redis Cluster | Phân chia slot, định tuyến và failover trong cụm | Không tạo transaction nguyên tử xuyên các slot tùy ý |

Một test replication có thể chứng minh replica nhận dữ liệu và đồng bộ lại sau gián đoạn. Nếu muốn tự động promote khi primary chết, phải kiểm tra hệ điều phối đang được dùng. Không đánh trượt một cấu hình primary–replica đơn giản chỉ vì nó không tự có chức năng bầu chọn chưa được cấu hình.

Ngược lại, việc một replica còn trả lời `PING` không chứng minh hệ thống đã có primary mới hoặc ứng dụng đã ghi được trở lại.

## 2. Viết tiêu chí đạt trước khi gây lỗi

Nên xác định ít nhất bốn nhóm tiêu chí:

| Nhóm | Câu hỏi cần trả lời |
|---|---|
| Vai trò và topology | Primary mới là ai, replica nào theo nó, slot nào thuộc node nào? |
| Khả dụng | Ứng dụng ngừng ghi bao lâu và khi nào trở lại ổn định? |
| Dữ liệu | Những ghi đã có phản hồi và ghi chưa rõ kết quả còn tồn tại ra sao? |
| An toàn ứng dụng | Retry có gây lặp, client có tiếp tục ghi vào node cũ, công việc có bị bỏ quên không? |

Ví dụ một yêu cầu có thể là: khi một primary mất tiến trình, hệ thống phải phục hồi ghi qua client ứng dụng trong ngân sách được định nghĩa, giữ được lớp dữ liệu đã cam kết và không áp dụng lại một operation ID thành hai tác dụng phụ.

Ngân sách thời gian phải dựa trên cấu hình và yêu cầu dịch vụ. Một ngưỡng failover quá ngắn so với thời gian phát hiện lỗi đã cấu hình sẽ làm test luôn thất bại mà không tạo thông tin hữu ích.

Cũng cần nêu rõ RPO, tức mức dữ liệu có thể mất được chấp nhận, và RTO, tức thời gian khôi phục chức năng cần thiết. “Failover thành công” mà không nêu hai chiều này là một tiêu chí quá mơ hồ.

## 3. Topology thử phải có đủ thành phần

### 3.1. Primary–replica

Dùng ít nhất một primary và một replica. Kiểm tra replication trước khi gây lỗi và đường đồng bộ khi replica hoặc liên kết quay lại.

### 3.2. Sentinel

Một topology minh họa có một primary, hai replica và ba Sentinel. Các Sentinel cần có khả năng quan sát và trao đổi đúng như cấu hình; đặt cả ba trong một môi trường lỗi chung không chứng minh khả năng chịu mất môi trường đó.

```mermaid
flowchart LR
    A[Ứng dụng Java với client Sentinel] --> S[Ba Sentinel]
    S --> P[Primary hiện tại]
    S --> R1[Replica 1]
    S --> R2[Replica 2]
    P --> R1
    P --> R2
    A --> P
```

Quorum dùng để thống nhất rằng primary đang ở trạng thái down theo cơ chế Sentinel, còn việc cho phép failover còn liên quan tới đa số Sentinel. Không diễn giải một quorum thấp như khả năng bầu chọn khi chỉ còn một Sentinel bị cô lập.

### 3.3. Cluster

Một topology thường dùng để thử mất một primary có ba primary và replica tương ứng, ví dụ sáu Redis node. Một Cluster chỉ có primary mà không có replica không thể hiện cùng khả năng promote khi một primary mất.

Cần đủ kết nối giữa node, truy cập cluster bus và địa chỉ quảng bá phù hợp. Một container đơn chạy Redis thật không thay thế được topology này.

## 4. Xác minh địa chỉ quảng bá trước khi thử failover

Trong container, có thể xảy ra tình huống client kết nối được seed nhưng không truy cập được địa chỉ mà Sentinel hoặc Cluster trả về.

Các câu hỏi quan trọng:

- Java chạy trong cùng mạng container hay trên host?
- Sentinel trả địa chỉ master mà Java có truy cập được không?
- Cluster quảng bá hostname và port nào cho từng node?
- Port được ánh xạ ngẫu nhiên có được phản ánh đúng trong đường client không?
- Nếu dùng TLS, hostname được quảng bá có phù hợp với chứng chỉ không?

Dùng `getMappedPort` cho một seed không tự sửa toàn bộ endpoint mà Cluster quảng bá. Có thể chọn để tiến trình test chạy trong mạng tương ứng hoặc cấu hình ánh xạ địa chỉ được client hỗ trợ, nhưng phải kiểm tra mọi endpoint liên quan.

Nếu baseline chưa ghi được qua chính client ứng dụng, chưa nên gây lỗi. Nếu không, test failover sẽ bị trộn với một lỗi network setup có sẵn.

## 5. Điều kiện baseline trước mỗi lần gây lỗi

Một lượt thử chỉ nên bắt đầu khi:

1. Vai trò primary/replica đúng dự kiến.
2. Replica cần thiết đã kết nối và nhận được marker baseline.
3. Sentinel nhìn thấy master và các thành phần cần tham gia bầu chọn.
4. Với Cluster, cụm ổn định và các slot cần thiết đã được phục vụ.
5. Ứng dụng ghi và đọc được qua client, serializer và credential thật của đường thử.
6. Không còn một lần resync hoặc failover trước đó chưa hoàn tất.

Các lệnh quan sát có thể dùng:

```redis
ROLE
INFO replication
SENTINEL get-master-addr-by-name commerce-master
SENTINEL master commerce-master
SENTINEL replicas commerce-master
SENTINEL sentinels commerce-master
CLUSTER INFO
CLUSTER NODES
```

Các lệnh Sentinel được gửi tới Sentinel, lệnh Cluster tới node Cluster. Không phải mọi endpoint đều hỗ trợ mọi lệnh trong danh sách.

Một marker được xác minh trên replica theo cách đọc phù hợp là bằng chứng baseline hữu ích. Không chỉ so offset giữa các node mà bỏ qua replication ID và thay đổi vai trò; những con số đó cần được diễn giải trong đúng dòng replication.

## 6. Ghi nhật ký thao tác ngoài Redis đang bị thử lỗi

Để đo dữ liệu, không nên chỉ ghi đè một key `latest` rồi kiểm tra giá trị cuối. Nếu có mất một số ghi trung gian, key cuối còn tồn tại có thể che chúng.

Có thể dùng key riêng cho từng operation:

```text
fo:{run-<id>|p07}:op:<operationId>
```

Value chứa operation ID, số thứ tự của producer và dữ liệu kiểm tra xác định. Mọi lần retry cùng một operation phải giữ ID và nội dung tương ứng theo hợp đồng.

Nhật ký test được giữ ngoài Redis đang chịu lỗi, gồm:

| Trạng thái ghi nhận | Ý nghĩa |
|---|---|
| Thành công có phản hồi | Client đã nhận kết quả thành công của lần gọi |
| Bị từ chối rõ ràng | Có phản hồi không thực hiện theo hợp đồng lệnh đang dùng |
| Chưa rõ kết quả | Timeout, mất kết nối hoặc thiếu phản hồi để kết luận |

Với thao tác một lệnh như `SET` vào key riêng, cách đối soát tương đối rõ. Với script hoặc transaction nhiều lệnh, phải giữ kết quả từng bước và không coi mọi error reply là không có tác động.

Đừng chỉ dùng số thứ tự cao nhất được xác nhận rồi suy ra tất cả số trước đó cũng đã thành công. Nhiều request đồng thời có thể hoàn tất hoặc thất bại không theo thứ tự.

TTL của dữ liệu thử phải đủ dài cho toàn bộ cửa sổ gây lỗi và đối soát, hoặc được bỏ theo thiết kế. Key tự hết hạn trong lúc test không nên bị đếm thành mất dữ liệu do failover.

## 7. Replication bất đồng bộ và giới hạn của WAIT

Primary có thể trả lời thành công trước khi replica đủ điều kiện được promote đã nhận ghi đó. Vì vậy, một ghi đã được primary xác nhận không tự có bảo đảm tồn tại trên mọi primary mới có thể được chọn.

Test có thể chia ghi thành các lớp:

```text
primary-acknowledged
replication-confirmed theo chính sách đã chọn
unknown-outcome
```

Nếu dùng `WAIT`, cần hiểu nó chờ xác nhận replication liên quan tới các ghi trước trên cùng connection. Một `SET` trên connection A rồi `WAIT` trên connection B mượn từ pool không tự kiểm tra cùng phạm vi ghi mà người viết test mong muốn.

Ví dụ giao thức trên một connection được giữ riêng:

```redis
SET fo:{run-example|p07}:op:001 payload-001
WAIT 1 2000
```

Giá trị trả về của WAIT phải được ghi nhận. Nếu không đạt số replica yêu cầu trong thời gian chờ, không được tự ghi thao tác vào nhóm đã đạt replication policy.

WAIT không biến Redis thành một hệ thống nhất quán mạnh và không tự bảo đảm lưu bền trên đĩa. Việc replica nào đã xác nhận, replica nào được promote, cấu hình persistence và cửa sổ sự cố vẫn có ý nghĩa.

Tương tự, `min-replicas-to-write` và giới hạn lag có thể giúp từ chối một số ghi khi thiếu replica phù hợp, nhưng không phải một chứng minh loại bỏ mọi mất dữ liệu hoặc split-brain. Test phải xác minh hành vi thật và khoảng phát hiện theo cấu hình.

## 8. Chọn lỗi theo điều muốn chứng minh

| Loại lỗi | Điều được thử | Điều chưa được chứng minh chỉ từ lỗi đó |
|---|---|---|
| Dừng primary có điều phối | Chuyển vai trò sau một lần dừng đã kiểm soát | Mọi cửa sổ crash đột ngột |
| Kết thúc tiến trình đột ngột | Phản ứng với primary mất ngay | Mọi mô hình mất điện và storage |
| Cắt mạng client tới primary | Khả năng client timeout/reconnect | Sentinel có quan sát primary down không |
| Cắt mạng Sentinel tới primary | Phát hiện và bầu chọn theo tầm nhìn Sentinel | Mọi client có cùng tầm nhìn mạng |
| Cắt liên kết replication | Lag, RPO và quy tắc chấp nhận ghi | Tự động failover nếu primary vẫn được quan sát khỏe |
| Chia mạng nhiều chiều | Quorum, đa số và nguy cơ tầm nhìn khác nhau | Một mô hình lỗi đơn giản có thể thay thế mọi hướng cắt |

Partition cần được mô tả bằng những kết nối nào bị chặn theo từng chiều. Chặn một chiều có thể tạo hành vi khác chặn hai chiều.

Không dùng việc client mất đường tới Redis làm bằng chứng primary đã chết với Sentinel hoặc Cluster. Máy chủ và các bộ giám sát có thể vẫn giao tiếp hoàn toàn bình thường.

Mọi lỗi nên được gây trong một topology thử có quyền kiểm soát, với thời gian tối đa và đường khôi phục. Thay đổi mạng của môi trường dùng chung không phải điều kiện cần để có một bài kiểm thử có giá trị.

## 9. Kịch bản primary–replica: đồng bộ và mất một ghi

Một kịch bản baseline:

1. Ghi marker và xác minh replica đã nhận.
2. Dừng replica hoặc cắt replication.
3. Tiếp tục ghi trên primary theo chính sách được cấu hình.
4. Ghi nhận lệnh nào thành công, bị từ chối hoặc chưa rõ.
5. Khôi phục replica và chờ dữ liệu bắt kịp theo điều kiện quan sát.
6. Xác minh marker mới và vai trò cuối.

Một kịch bản làm lộ giới hạn RPO:

```text
replication bị cắt
primary chấp nhận một ghi mới
primary bị mất trước khi replica nhận ghi đó
replica được promote theo quy trình thử đã xác định
đối soát operation ID trên primary mới
```

Kịch bản này chỉ hợp lệ khi cấu hình cho phép ghi ở cửa sổ đó. Nếu chính sách thiếu replica phải từ chối ghi, cần chờ và xác minh trạng thái từ chối theo ngưỡng lag, thay vì giả định việc cắt mạng có hiệu lực tức thì với mọi quyết định ghi.

Một ghi mất trong kịch bản replication bất đồng bộ có thể là bằng chứng về giới hạn đã biết của cấu hình, không phải lỗi của client. Nếu yêu cầu nghiệp vụ không cho phép mức mất đó, kết quả test cần dẫn tới thay đổi thiết kế hoặc cam kết, không phải xóa assertion.

## 10. Kịch bản Sentinel: đo từ lỗi tới ghi ổn định

Một lượt thử Sentinel có thể theo thứ tự:

1. Xác minh baseline và địa chỉ master từ Sentinel.
2. Chạy workload qua đúng client Sentinel của ứng dụng.
3. Ghi mốc gây lỗi theo đồng hồ đơn điệu của bộ điều phối test.
4. Làm primary cũ mất tiến trình hoặc tạo partition đã mô tả.
5. Quan sát Sentinel phát hiện down và chọn primary mới.
6. Xác minh primary mới có vai trò đúng và client tự tìm được nó.
7. Đợi một chuỗi ghi/đọc thành công ổn định theo tiêu chí.
8. Đối soát dữ liệu đã có phản hồi và dữ liệu chưa rõ.
9. Khôi phục node cũ, kiểm tra nó theo topology hiện tại thay vì tự ý trở lại làm primary cũ.

Không đổi thủ công cấu hình ứng dụng sang địa chỉ replica mới giữa test nếu mục tiêu là kiểm tra khám phá tự động. Làm vậy có thể chứng minh server đã promote nhưng bỏ qua phần client cần được kiểm chứng.

Cũng không chỉ thử bằng một connection mới sau sự cố. Ứng dụng thật có thể giữ connection và pool lâu dài; đường reconnect của những tài nguyên đó phải được thử.

Sau khi node cũ quay lại, cần xác minh vai trò và hướng replication. Không giả định địa chỉ ban đầu phải được khôi phục thành master vì nó từng là primary trước test.

## 11. Kịch bản Cluster: xác định shard bị ảnh hưởng

Trước khi gây lỗi, dùng keyspace thử với các tag được kiểm soát và xác minh slot thực tế:

```redis
CLUSTER KEYSLOT fo:{run-example|p07}:op:001
CLUSTER NODES
```

Các key có cùng hash tag trong ví dụ cùng slot, hữu ích khi muốn kiểm tra đúng một shard. Các tag khác nhau không bảo đảm nằm trên các primary khác nhau; cần kiểm tra phân bố thật.

Một lượt thử có thể gồm:

1. Tạo workload trên slot mục tiêu và một số slot đối chứng.
2. Xác định primary sở hữu slot mục tiêu và replica của nó.
3. Làm primary mục tiêu mất kết nối hoặc mất tiến trình.
4. Quan sát cụm và việc replica được promote khi điều kiện bầu chọn cho phép.
5. Giữ nguyên client Cluster ứng dụng để nó xử lý lỗi và cập nhật topology.
6. Xác minh slot mục tiêu có chủ sở hữu phục vụ được và các ghi mới ổn định.
7. Đối soát dữ liệu theo từng slot hoặc shard cần bảo vệ.
8. Khôi phục node cũ và chờ topology ổn định trước lượt thử khác.

Nếu mất cả primary và replica của cùng shard, kỳ vọng khác với chỉ mất primary. Slot có thể không phục vụ được; cấu hình full coverage và các lựa chọn khi cluster down còn ảnh hưởng phạm vi từ chối lệnh. Test phải ghi cấu hình đó vào điều kiện đầu vào.

Không coi một `PING` tới một node khác là phục hồi cho slot đang lỗi. Chức năng cần kiểm tra là ghi/đọc đúng key qua client Cluster.

## 12. Phân biệt các mốc thời gian phục hồi

Một timeline hữu ích:

```text
tFault        gây lỗi
tDetected     hệ điều phối đã quan sát lỗi theo điều kiện của test
tPromoted     primary mới có vai trò được xác minh
tClient       client ứng dụng thực hiện được thao tác tới topology đúng
tSteady       chuỗi thao tác ổn định đạt tiêu chí
```

Độ gián đoạn ứng dụng thường nên đo tới `tSteady`, không chỉ tới khi một log nói đã promote. Một lần ghi thành công ngắn rồi tiếp tục lỗi chưa chứng minh hệ thống đã bắt kịp.

Có thể yêu cầu một số thao tác liên tiếp thành công trong một cửa sổ, hoặc tỷ lệ lỗi và độ trễ trở lại ngưỡng được chọn. Giá trị cụ thể phải do SLO và tải thử quyết định.

Các khoảng thời gian trong cùng tiến trình Java có thể dùng `System.nanoTime()`. Nếu dùng timestamp log từ nhiều máy để tính các khoảng, cần xem sai lệch đồng hồ; không trừ những timestamp không cùng nền thời gian rồi coi là đo chính xác.

Đường retry của ứng dụng là một phần của thời gian phục hồi. Retry quá thưa làm RTO tăng; retry dồn dập có thể tạo bão connection và làm sự cố nặng thêm. Test cần giữ và ghi lại chính sách retry thật.

## 13. Đối soát dữ liệu sau failover

Sau khi topology ổn định, đọc từ primary đang có thẩm quyền hoặc một đường đọc có ngữ nghĩa được xác định rõ. Không dùng replica có thể còn lag rồi vội kết luận dữ liệu đã mất.

Đối với từng operation ID:

| Nhật ký bên test | Dữ liệu sau khôi phục | Kết luận ban đầu |
|---|---|---|
| Có phản hồi thành công | Đúng payload | Ghi còn tồn tại trong lần quan sát |
| Có phản hồi thành công | Không có | Mất ghi trong phạm vi thử hoặc một nguyên nhân cần điều tra |
| Chưa rõ kết quả | Có | Server đã áp dụng dù client không có kết luận thành công |
| Chưa rõ kết quả | Không có | Không tìm thấy sau khôi phục; không suy ra mọi thời điểm đều chưa từng áp dụng |
| Bị từ chối rõ ràng | Có dữ liệu cùng operation | Kiểm tra các attempt khác, retry ngầm và định nghĩa trạng thái |

Cần phân biệt mất dữ liệu với TTL, cleanup của test khác, ghi đè cùng key hoặc đọc nhầm endpoint. Key riêng từng operation và payload xác định giúp giảm các nhầm lẫn đó.

Nếu workload có `INCR`, thêm vào List hoặc một script không idempotent, chỉ kiểm tra key tồn tại là chưa đủ. Phải đối soát số lần tác dụng phụ đã xảy ra. Một request timeout rồi retry có thể không mất dữ liệu nhưng lại làm tăng hai lần.

## 14. Kết quả chưa rõ cần idempotency và đối soát

Một failover có thể xảy ra tại bất kỳ đoạn nào:

```mermaid
sequenceDiagram
    participant A as Ứng dụng Java
    participant P as Primary cũ
    participant R as Replica hoặc primary mới
    A->>P: Thao tác ghi với operation ID
    P->>P: Áp dụng thay đổi
    P--xA: Phản hồi bị mất
    Note over P,R: Failover và trạng thái replication quyết định dữ liệu còn lại
    A->>R: Tra cứu hoặc retry theo cùng operation ID
    R-->>A: Kết quả theo chính sách idempotency
```

Client timeout không phải bằng chứng lệnh chưa chạy. Test nên kiểm tra ứng dụng không phát một operation ID nghiệp vụ mới chỉ vì retry một request chưa rõ kết quả.

Nếu tác dụng phụ nằm ngoài Redis, một dấu chống lặp trong Redis có thể cũng bị mất hoặc rollback theo lịch sử failover. Cần xem ranh giới nhất quán với hệ thống đích: unique constraint, idempotency key của API hoặc transaction chứa dấu xử lý cùng thay đổi nghiệp vụ thường có vai trò quan trọng.

Với Streams, trạng thái `XADD`, group, pending và `XACK` cũng được replication theo cơ chế Redis. Mất xác nhận gần nhất có thể tạo giao lại; mất dữ liệu nguồn có thể cần replay từ nơi khác. Test consumer phải kiểm tra kết quả nghiệp vụ cuối, không chỉ tổng số message được đọc sau reconnect.

## 15. Chia mạng và nguy cơ tầm nhìn khác nhau

Một bài thử partition có thể tạo ra client còn truy cập primary cũ trong khi Sentinel hoặc phần lớn Cluster nhìn thấy một phía khác. Các thành phần không nhất thiết đồng thời có cùng nhận định về primary đang hợp lệ.

Cần quan sát:

- Client ở mỗi phía có ghi được không?
- Những ghi đó có được giữ sau khi mạng nối lại không?
- Khi nào primary cũ ngừng nhận ghi hoặc được tái cấu hình?
- Cơ chế quorum/đa số có hoạt động theo cấu hình không?
- Ứng dụng có coi một phản hồi từ node cũ là kết quả cuối cùng mà không đối soát không?

Sentinel không tự biến mọi ghi thành nhất quán mạnh. Những cấu hình giới hạn ghi theo replica có thể giảm một số cửa sổ, nhưng không thay thế fencing hoặc các bảo đảm ở hệ thống đích nếu nghiệp vụ cần quyền ghi độc quyền chặt.

Một bài kiểm thử có thể cố ý chứng minh hệ thống từ chối phục vụ trong một partition để bảo vệ cam kết đã chọn. Đừng chỉ chấm điểm bằng số lệnh thành công; có những trường hợp từ chối là hành vi đúng.

## 16. Khung điều phối test trong Java

Một test topology nên tách các vai trò helper:

```text
topology observer  -> đọc role, slot và tình trạng replication
application probe  -> thao tác qua client thật của ứng dụng
fault controller   -> gây và hoàn tác đúng lỗi đã mô tả
operation ledger   -> giữ kết quả từng attempt ngoài Redis đang lỗi
assertion phase    -> đo thời gian, đối soát dữ liệu và bất biến
```

Giả mã cấu trúc:

```java
verifyBaseline();
startApplicationWorkload();

long faultStarted = System.nanoTime();
try (FaultHandle fault = faultController.apply(faultPlan)) {
    awaitTopologyChangeWithin(topologyDeadline);
    awaitStableApplicationWritesWithin(applicationDeadline);

    recordRecoveryDuration(System.nanoTime() - faultStarted);
    reconcileOperationLedger();
} finally {
    stopWorkloadAndCollectOutstandingOutcomes();
    restoreAndVerifyTopology();
}
```

Các helper là abstraction của bộ test, không phải API Redis có sẵn. `FaultHandle.close()` chỉ có thể hoàn tác những lỗi mà fault controller hỗ trợ; với tiến trình bị dừng có thể cần bước khởi động lại riêng. Test phải thực hiện cleanup trong cả trường hợp assertion thất bại.

Dùng điều kiện quan sát có deadline thay vì sleep cố định rồi kiểm tra một lần. Nhưng một vòng poll ghi dữ liệu cũng phải ghi lại các operation ID của nó, vì mỗi lần thử thất bại có thể để lại kết quả chưa rõ.

Sau khi dừng workload, cần thu thập hoặc phân loại mọi future đang bay trước khi đối soát cuối. Bỏ những request chậm khỏi ledger sẽ làm báo cáo mất dữ liệu và độ trễ thiếu chính xác.

## 17. Báo cáo một lượt thử có thể kiểm chứng

Một báo cáo nên có:

| Phần | Nội dung |
|---|---|
| Baseline | Phiên bản, topology, cấu hình quorum/timeout/replication quan trọng |
| Lỗi | Node hoặc liên kết nào, chiều nào, thời điểm và thời gian tồn tại |
| Quan sát server | Role, master/replica hoặc slot owner trước và sau |
| Quan sát client | Timeout, reconnect, redirect, retry và số connection |
| Khả dụng | Thời gian gián đoạn và thời gian tới trạng thái ổn định |
| Dữ liệu | Số ghi có phản hồi, chưa rõ, còn, thiếu và bị lặp |
| Sau phục hồi | Node cũ quay lại, resync và topology cuối |
| Giới hạn | Điều kiện chưa được thử hoặc không có cùng môi trường production |

Không chỉ báo “Sentinel đã bầu master mới”. Nếu ứng dụng vẫn giữ endpoint cũ hoặc một nhóm operation đã mất ngoài cam kết, bài thử chưa đạt tiêu chí đầu cuối.

Cũng không chỉ báo “không mất dữ liệu trong một lần thử” như một bảo đảm tổng quát. Kết quả phụ thuộc cửa sổ lỗi đã tạo, mức lag và tập cấu hình được dùng.

## 18. Các tình huống nên đưa vào ma trận kiểm thử

1. Replica mất kết nối rồi đồng bộ lại mà không đổi primary.
2. Primary mất tiến trình khi replica đã bắt kịp.
3. Primary mất lúc replication có lag hoặc bị cắt theo kế hoạch.
4. Sentinel còn đủ điều kiện bầu chọn và trường hợp không đủ đa số.
5. Client mất đường tới primary nhưng server vẫn được hệ điều phối nhìn thấy khỏe.
6. Partition làm client và hệ điều phối có tầm nhìn khác nhau.
7. Cluster mất một primary có replica phù hợp để promote.
8. Cluster mất cả chủ slot và replica của nó theo cấu hình coverage đã nêu.
9. Node cũ quay lại trong lúc workload tiếp tục.
10. Request ghi mất phản hồi và được retry theo cùng operation ID.
11. Client lâu dài, pool và reader blocking phục hồi theo deadline.
12. TTL, Streams pending hoặc dấu chống lặp có vai trò trong kết quả nghiệp vụ cuối.

Một bài kiểm thử failover đầy đủ phải nối vai trò server, hành vi client, thời gian phục hồi và bằng chứng dữ liệu. Khi phân biệt rõ replication, Sentinel và Cluster, ứng dụng Java có thể được đánh giá theo những cam kết cụ thể thay vì chỉ dựa vào việc một node mới đã trả lời được PING.