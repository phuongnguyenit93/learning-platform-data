# Kiểm tra probe và đóng mạch khi dependency hồi phục

## Mục tiêu

Circuit breaker giúp bảo vệ dịch vụ khi một dependency chậm hoặc không khả dụng. Khi lỗi vượt ngưỡng, breaker mở mạch để ngăn request tiếp tục dồn vào dependency; sau một khoảng chờ, cơ chế chuyển sang half-open và cho phép một số lời gọi thử nghiệm. Nếu dependency đã phục hồi ổn định, breaker có thể đóng lại để luồng gọi bình thường tiếp tục.

Chuyển từ open sang half-open rồi closed là một quyết định có rủi ro. Một probe thành công đơn lẻ chưa chắc chứng minh dependency đã khỏe. Dependency có thể chỉ vừa khởi động, chỉ một replica hoạt động, connection pool còn lỗi, dữ liệu chưa đồng bộ hoặc tải thực tế vẫn vượt năng lực. Nếu đóng mạch quá sớm, lưu lượng lớn có thể quay lại và làm dependency sụp đổ lần nữa. Nếu đóng quá muộn, hệ thống tiếp tục từ chối request hoặc dùng fallback dù dependency đã sẵn sàng.

Bài học này thuộc chương **Cô lập và ngắt mạch** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung tập trung vào cách kiểm tra probe, trạng thái half-open và điều kiện đóng mạch khi dependency hồi phục. Người học sẽ biết cách thiết kế tín hiệu probe, đặt ngưỡng thành công/thất bại, kiểm soát lưu lượng thử, kiểm tra phục hồi một phần và dao động, đồng thời thu thập bằng chứng cho thấy breaker chỉ đóng khi dependency thực sự đáp ứng yêu cầu.

## 1. Hiểu vòng đời của circuit breaker

Circuit breaker thường có ba trạng thái chính:

- **Closed:** lời gọi được chuyển tới dependency theo chính sách bình thường. Breaker theo dõi kết quả và chuyển sang open khi điều kiện lỗi đạt ngưỡng.
- **Open:** lời gọi mới bị chặn, từ chối nhanh hoặc chuyển sang fallback theo thiết kế. Breaker không tiếp tục tạo tải lên dependency đang lỗi.
- **Half-open:** sau thời gian chờ, breaker cho phép một lượng nhỏ lời gọi thử. Kết quả của các lời gọi này quyết định đóng lại hay mở lại mạch.

~~~text
                 lỗi vượt ngưỡng
        +--------------------------------+
        |                                v
     CLOSED --------------------------> OPEN
        ^                                |
        |                                | hết thời gian chờ
        |                                v
        +---------------------------- HALF-OPEN
             đủ probe thành công          |
                                          | probe thất bại
                                          +-------> OPEN
~~~

Sơ đồ là mô hình phổ biến. Tên trạng thái, cách đếm lỗi, số probe và cách reset timer có thể khác nhau giữa thư viện hoặc cách triển khai. Khi kiểm thử, cần ghi đúng semantics của breaker đang dùng thay vì giả định mọi implementation giống nhau.

### Vì sao cần half-open?

Nếu breaker chuyển thẳng từ open sang closed khi timer hết, toàn bộ lưu lượng có thể quay lại cùng lúc trong khi dependency chỉ vừa bắt đầu phục hồi. Half-open tạo một bước kiểm tra có giới hạn:

1. Chờ dependency có thời gian khôi phục.
2. Cho phép một số request thử.
3. Đo kết quả và latency.
4. Chỉ khôi phục lưu lượng bình thường khi bằng chứng đủ tốt.
5. Mở lại nếu probe thất bại hoặc dependency chưa ổn định.

Half-open là cơ chế thăm dò có kiểm soát, không phải một trạng thái khỏe mạnh được bảo đảm. Kết quả probe cần được diễn giải cùng tình trạng dependency và mục tiêu nghiệp vụ.

## 2. Phân biệt probe sức khỏe với probe half-open

Từ probe có thể chỉ nhiều loại kiểm tra. Cần phân biệt mục tiêu để không dùng một tín hiệu cho kết luận vượt quá phạm vi.

| Loại probe | Mục đích | Ví dụ | Điều chưa chứng minh |
|---|---|---|---|
| Liveness | Xác định tiến trình còn sống | Process trả lời kiểm tra nội bộ | Dependency có thể vẫn lỗi |
| Readiness | Xác định instance có thể nhận traffic | App đã khởi tạo và sẵn sàng phục vụ | Mọi dependency đều khỏe |
| Dependency health check | Kiểm tra một dependency cụ thể | Query nhẹ hoặc API health endpoint | Luồng nghiệp vụ đầy đủ có thể vẫn lỗi |
| Synthetic transaction | Thực hiện hành trình thử có kiểm soát | Tạo và đọc lại bản ghi thử | Không tự động đại diện cho mọi loại tải |
| Half-open probe | Thử khả năng phục vụ sau trạng thái open | Một số lời gọi được breaker cho phép | Một probe thành công chưa chứng minh ổn định dài hạn |

Liveness và readiness thường phục vụ điều phối instance; half-open probe phục vụ quyết định của breaker. Có thể dùng chung nguồn tín hiệu nếu semantics rõ ràng, nhưng không nên mặc định rằng một health endpoint trả 200 đồng nghĩa dependency đã sẵn sàng nhận tải bình thường.

### Probe phải kiểm tra đúng dependency

Nếu breaker bảo vệ lời gọi tới dịch vụ thanh toán, probe nên xác minh khả năng mà lời gọi đó cần: kết nối, xác thực, endpoint phù hợp và phản hồi có cấu trúc hợp lệ. Một phép ping tới host hoặc TCP connect chỉ chứng minh một phần đường mạng.

Nếu nghiệp vụ cần ghi dữ liệu, một probe chỉ đọc có thể không phát hiện lỗi quyền ghi, transaction log, quota hoặc replica promotion. Tuy nhiên, probe ghi cũng có thể tạo tác dụng phụ. Cần dùng endpoint kiểm tra an toàn hoặc giao dịch tổng hợp có định danh riêng, idempotent và có quy trình dọn dẹp.

## 3. Xác định điều kiện để probe được xem là thành công

Probe success không chỉ là nhận được response. Tiêu chí phải phản ánh điều mà dependency cần bảo đảm cho caller.

Một probe có thể được xem là thành công khi:

- Kết nối tới đúng endpoint hoặc instance dự kiến.
- Xác thực và quyền truy cập đáp ứng yêu cầu.
- Response có status và schema hợp lệ.
- Kết quả đáp ứng điều kiện nghiệp vụ tối thiểu.
- Latency nằm trong ngân sách đã đặt.
- Không có lỗi dữ liệu hoặc invariant violation.
- Tín hiệu được lấy mới, không phải kết quả cache cũ.
- Request được thực hiện qua đường đi tương đương với lời gọi thực tế cần bảo vệ.

### Phân loại kết quả probe

| Kết quả | Diễn giải | Tác động tới breaker |
|---|---|---|
| Success | Dependency đáp ứng đủ điều kiện | Có thể tăng bộ đếm thành công half-open |
| Failure | Lỗi kết nối, timeout, response lỗi hoặc sai kết quả | Mở lại breaker theo chính sách |
| Slow success | Kết quả hợp lệ nhưng vượt ngân sách latency | Có thể tính là failure hoặc degraded tùy SLO |
| Unknown | Probe không chạy được hoặc dữ liệu quan sát không đủ | Không nên tự coi là success |
| Skipped | Probe bị bỏ qua do giới hạn hoặc điều kiện an toàn | Không tăng số probe thành công |

Quy tắc cho slow success phải được định nghĩa trước. Nếu caller cần phản hồi trong 300 ms nhưng probe mất 5 giây mới trả kết quả hợp lệ, dependency chưa phục hồi theo yêu cầu của caller. Tương tự, một response 200 chứa dữ liệu lỗi không phải success.

### Tránh probe dựa vào cache

Nếu health endpoint trả trạng thái đã cache từ trước, breaker có thể đóng dựa trên dữ liệu stale. Ghi rõ:
- Probe có gọi dependency thật hay chỉ đọc trạng thái nội bộ?
- Kết quả có timestamp hoặc version không?
- Cache có TTL bao lâu?
- Có thể kiểm tra freshness không?
- Probe có bị load balancer chuyển sang một replica khỏe trong khi các replica khác vẫn lỗi không?

Với dependency có nhiều node, cần xác định mục tiêu là kiểm tra một endpoint đại diện, từng node, hay khả năng phục vụ tổng thể. Không nên đóng breaker toàn cục chỉ vì một replica trả lời tốt nếu caller có thể tiếp tục được route tới replica lỗi.

## 4. Thiết kế probe có giới hạn và an toàn

Probe cũng tạo tải. Nếu nhiều instance cùng mở half-open và phát probe đồng thời, chính hoạt động kiểm tra có thể làm dependency vừa phục hồi quá tải.

Các giới hạn cần định nghĩa:

- Số probe tối đa trong mỗi lần half-open.
- Concurrency tối đa của probe.
- Tần suất và khoảng cách giữa các probe.
- Timeout và deadline riêng.
- Tỷ lệ probe so với traffic thật.
- Số instance hoặc breaker được phép thăm dò đồng thời.
- Cách xử lý probe bị treo hoặc không có kết quả.
- Điều kiện hủy probe khi breaker bị mở lại hoặc experiment kết thúc.

### Probe budget

Probe budget là giới hạn tài nguyên dành cho kiểm tra phục hồi. Có thể đặt theo số request, concurrency, tốc độ hoặc tỷ lệ tải. Ví dụ, chỉ cho phép tối đa 2 probe đồng thời cho một breaker và không tạo thêm probe khi hai probe trước chưa có kết quả.

Các giá trị cụ thể phải dựa trên năng lực dependency và mức độ an toàn của phép thử. Không dùng một cấu hình cố định cho mọi dependency.

### Tránh thundering herd

Nếu nhiều instance cùng có open timer giống nhau, chúng có thể chuyển sang half-open cùng lúc. Điều này tạo một đợt probe đồng bộ và có thể biến thành traffic burst.

Có thể giảm rủi ro bằng:
- Jitter cho thời gian chờ hoặc lịch probe.
- Giới hạn số breaker được half-open đồng thời.
- Phân phối probe theo nhóm instance.
- Dùng một bộ điều phối thăm dò có kiểm soát khi kiến trúc phù hợp.
- Tăng traffic dần sau khi breaker đóng thay vì chuyển toàn bộ tải tức thời.

Nếu breaker có state cục bộ trên từng instance, cần kiểm tra sự khác nhau giữa các instance. Một instance có thể closed trong khi instance khác vẫn open. Dashboard và test report phải thể hiện phạm vi state, tránh báo “breaker đã đóng” khi chỉ một node đóng.

## 5. Định nghĩa ngưỡng đóng mạch

Điều kiện đóng mạch nên dựa trên số lượng và chất lượng probe, không chỉ một kết quả thành công.

Các cách thường dùng:

- **Consecutive successes:** cần N probe thành công liên tiếp.
- **Success ratio:** tỷ lệ probe thành công trong một cửa sổ phải đạt ngưỡng.
- **Minimum sample count:** phải có đủ số mẫu trước khi đánh giá tỷ lệ.
- **Latency threshold:** latency của probe phải nằm trong ngân sách.
- **Stability window:** điều kiện tốt phải duy trì đủ thời gian.
- **Functional validation:** kiểm tra kết quả nghiệp vụ hoặc dữ liệu phải hợp lệ.

### Ví dụ ngưỡng

Giả sử breaker cần ít nhất 5 probe có kết quả, trong đó 4 hoặc 5 probe thành công, không có timeout và p95 latency dưới 400 ms. Sau khi đạt điều kiện, hệ thống có thể đóng mạch và tăng traffic theo từng bước.

Đây chỉ là ví dụ minh họa. Một dependency ghi dữ liệu tài chính có thể yêu cầu tất cả probe thành công và đối soát kết quả; một dependency gợi ý sản phẩm có thể chấp nhận tỷ lệ thành công thấp hơn nếu fallback vẫn đáp ứng nghiệp vụ.

### Không đánh giá tỷ lệ khi mẫu quá ít

Nếu chỉ có một probe thành công, success ratio là 100%, nhưng dữ liệu không đủ để kết luận độ ổn định. Cần minimum sample count hoặc số lần thành công liên tiếp được xác định trước.

Cũng cần tránh đặt số probe quá lớn khiến dependency đã phục hồi nhưng breaker tiếp tục open lâu không cần thiết. Ngưỡng phải cân bằng giữa độ tin cậy của bằng chứng và thời gian khôi phục dịch vụ.

## 6. Xác minh phục hồi một phần và nhiều replica

Dependency có thể phục hồi không đồng đều. Một node hoạt động trong khi node khác vẫn lỗi; một vùng nhận được traffic nhưng vùng khác chưa đồng bộ; endpoint health trả tốt nhưng đường ghi vẫn bị lỗi.

### Những tình huống phục hồi một phần

- Chỉ một replica đã sẵn sàng.
- Read path hoạt động nhưng write path lỗi.
- Kết nối mới thành công nhưng connection pool cũ còn stale connection.
- API health endpoint hoạt động nhưng một operation quan trọng timeout.
- Database đã có primary mới nhưng replica lag còn vượt giới hạn.
- DNS đã cập nhật ở một resolver nhưng client khác còn cache endpoint cũ.
- Dependency đáp ứng tải thấp nhưng không đủ capacity cho traffic bình thường.

### Chọn phạm vi breaker

Breaker có thể được đặt theo:
- Dependency endpoint.
- Operation hoặc route.
- Tenant hoặc nhóm khách hàng.
- Region/zone.
- Instance hoặc connection pool.
- Loại request hoặc class of service.

Nếu một operation lỗi nhưng operation khác vẫn khỏe, breaker quá rộng có thể chặn toàn bộ dependency không cần thiết. Nếu breaker quá hẹp, nhiều lời gọi có thể tiếp tục đẩy tải vào cùng một dependency đang lỗi. Cần ghi rõ key và phạm vi state.

### Kiểm tra từng node hay kiểm tra đường đi thực tế?

Nếu caller gọi qua load balancer, probe qua cùng load balancer có thể chỉ xác minh rằng ít nhất một backend khỏe. Điều đó có thể phù hợp nếu load balancer loại backend lỗi chính xác. Nhưng nếu routing có thể đưa request thật tới backend lỗi, cần kiểm tra phân phối và hành vi failover.

Một số bài test nên xác minh:
- Từng backend có trạng thái đúng.
- Load balancer chỉ route tới backend đủ điều kiện.
- Probe và request thật đi qua cùng policy hoặc khác biệt được giải thích.
- Breaker đóng theo đúng phạm vi, không che lỗi cục bộ còn tồn tại.

## 7. Kiểm tra dependency hồi phục nhưng vẫn chậm hoặc quá tải

Dependency có thể trả lời lại nhưng chưa đủ capacity. Nếu breaker đóng ngay sau vài probe nhẹ, traffic thật có thể làm latency và error tăng trở lại.

### Tín hiệu cần quan sát

- Success/error ratio.
- p95/p99 latency.
- Timeout và connection reset.
- CPU, memory, thread và connection pool.
- Queue depth và oldest message age.
- Database lock wait, replication lag hoặc broker lag.
- Rate limit và throttling từ nhà cung cấp.
- Tốc độ hoàn tất giao dịch so với tốc độ nhận.

Probe nên có mức tải nhỏ và có giới hạn, nhưng tiêu chí đóng cần xem xét năng lực nhận traffic dự kiến. Có thể dùng gradual ramp-up: đóng mạch cho một tỷ lệ nhỏ traffic, theo dõi SLI, sau đó tăng dần.

### Phục hồi theo giai đoạn

Một chiến lược có thể gồm:

1. Probe nhẹ xác nhận dependency phản hồi.
2. Probe chức năng xác nhận operation quan trọng.
3. Cho phép một lượng nhỏ traffic thật hoặc canary.
4. Theo dõi latency, error ratio và saturation.
5. Tăng traffic theo các bước đã định.
6. Đóng hoàn toàn hoặc mở lại nếu SLI suy giảm.

Không phải hệ thống nào cũng hỗ trợ mở traffic theo tỷ lệ. Nếu breaker chỉ có closed/open, cần đặt giới hạn ở load balancer, concurrency limiter hoặc lớp admission control khác.

## 8. Kiểm tra circuit breaker khi dependency dao động

Một dependency có thể lên xuống liên tục: probe thành công rồi timeout, latency vượt ngưỡng rồi giảm, hoặc một replica luân phiên trả lỗi. Đây là tình huống dễ tạo flapping.

### Kịch bản dao động

- Thành công/thất bại xen kẽ.
- Một số probe nhanh, một số probe rất chậm.
- Dependency phục hồi trong vài giây rồi lại mất kết nối.
- DNS thay đổi qua lại giữa endpoint cũ và mới.
- Một replica lỗi trong khi replica khác khỏe.
- Rate limit được gỡ rồi tái kích hoạt khi traffic tăng.

### Hành vi mong đợi

- Breaker không đóng chỉ vì một probe tốt trong chuỗi kết quả không ổn định.
- Failure threshold và success threshold được áp dụng đúng.
- Open duration hoặc backoff không reset sai cách.
- Probe không tạo burst đồng bộ.
- Alert phản ánh trạng thái breaker và tác động người dùng.
- Sau khi dependency ổn định, breaker có thể phục hồi mà không cần thao tác thủ công ngoài thiết kế.

Có thể dùng hysteresis: ngưỡng mở và ngưỡng đóng khác nhau. Ví dụ, chỉ cần tỷ lệ lỗi vượt ngưỡng A để mở, nhưng phải có số probe thành công liên tiếp hoặc success ratio cao hơn ngưỡng B để đóng. Mục đích là giảm dao động; các ngưỡng cần dựa trên hành vi đo được.

## 9. Kiểm tra timeout, retry và kết quả probe không rõ

Probe có thể timeout sau khi dependency đã thực hiện một phần thao tác. Nếu probe có side effect, việc retry không an toàn có thể tạo bản ghi hoặc tác dụng phụ trùng.

### Nguyên tắc an toàn

- Ưu tiên endpoint kiểm tra không có side effect.
- Nếu cần ghi, dùng dữ liệu tổng hợp có ID riêng và idempotency key.
- Đặt deadline tổng và timeout rõ cho từng bước.
- Không retry vô hạn khi breaker đang half-open.
- Hủy hoặc bỏ kết quả probe cũ khi state đã thay đổi.
- Phân biệt timeout, connection failure, application error và response invalid.
- Đối soát kết quả nếu không biết thao tác đã commit hay chưa.

### Kết quả đến muộn

Một probe được khởi chạy trong half-open có thể trả kết quả sau khi breaker đã mở lại hoặc chuyển sang một generation/state khác. Nếu kết quả cũ được áp dụng không đúng, breaker có thể đóng nhầm.

Cần kiểm tra:
- Mỗi probe có correlation ID và state generation/version.
- Kết quả chỉ cập nhật đúng lần half-open đã tạo nó.
- Probe bị cancel hoặc stale không được tính vào success threshold.
- Kết quả trùng không làm tăng bộ đếm thành công nhiều lần.
- Timer và callback không thay đổi state sau khi experiment đã kết thúc.

## 10. Phân biệt health probe và business probe

Health probe nhẹ có thể kiểm tra tiến trình, kết nối hoặc dependency endpoint. Business probe xác minh một thao tác gần với nhu cầu của caller hơn. Mỗi loại có chi phí và rủi ro riêng.

| Tiêu chí | Health probe | Business probe |
|---|---|---|
| Chi phí | Thấp | Có thể cao hơn |
| Tác dụng phụ | Thường không có | Có thể có ghi dữ liệu |
| Phạm vi | Một thành phần hoặc dependency | Một hành trình hoặc operation |
| Khả năng đại diện | Hạn chế | Gần nghiệp vụ hơn |
| Tần suất | Có thể thường xuyên | Nên giới hạn và thiết kế an toàn |
| Rủi ro | Báo khỏe giả nếu quá nông | Tạo tải hoặc dữ liệu thử nếu không kiểm soát |

Có thể kết hợp hai lớp: health probe để phát hiện nhanh, business probe để xác minh khả năng thực hiện operation quan trọng trước khi đóng mạch. Không nên biến mỗi lần half-open thành một giao dịch nghiệp vụ tốn kém nếu dependency vừa phục hồi và chưa có capacity.

## 11. Thiết kế ma trận kiểm thử probe và đóng mạch

Mỗi test case cần có giả thuyết, trạng thái ban đầu, cách tạo fault, tín hiệu probe, điều kiện đóng/mở và bằng chứng.

| Trường hợp | Điều kiện dependency | Kết quả mong đợi |
|---|---|---|
| Dependency vẫn down | Probe timeout hoặc connection refused | Breaker giữ open hoặc mở lại |
| Dependency phản hồi health nhưng operation lỗi | Health probe thành công, business operation thất bại | Không đóng nếu operation là điều kiện bắt buộc |
| Phục hồi ổn định | Đủ probe thành công và latency đạt | Half-open chuyển closed |
| Phục hồi một phần | Chỉ một replica hoặc read path khỏe | Chỉ đóng phạm vi đã xác minh; phần lỗi tiếp tục được bảo vệ |
| Phục hồi chậm | Probe thành công nhưng vượt latency budget | Không tính là healthy nếu vượt tiêu chí |
| Dao động | Success/failure xen kẽ | Không flapping; threshold áp dụng đúng |
| Probe timeout | Không có kết quả trước deadline | Không tính success; breaker theo chính sách failure |
| Kết quả probe đến muộn | Probe trả sau khi state đã đổi | Bỏ qua kết quả stale |
| Probe storm | Nhiều instance cùng half-open | Concurrency và tốc độ probe bị giới hạn |
| Connection pool stale | Endpoint mới khỏe nhưng pool còn connection cũ | Cleanup/reconnect trước khi đóng hoàn toàn |
| Dependency quá tải | Probe nhẹ thành công, tải tăng gây lỗi | Ramp-up có kiểm soát; mở lại nếu SLI suy giảm |
| Không có telemetry | Probe hoặc metric không cập nhật | Không tự kết luận healthy; báo observability failure |

### Kịch bản mẫu

**ID:** CB-RECOVERY-01

**Mục tiêu:** xác minh breaker chỉ đóng khi dependency thanh toán hồi phục đủ ổn định.

**Tiền điều kiện:**
- Breaker đang closed và đã có baseline.
- Dependency test có thể được làm chậm hoặc từ chối kết nối.
- Probe có timeout, correlation ID và giới hạn concurrency.
- Alert và metric của breaker được thu thập.

**Thực hiện:**
1. Tạo fault để dependency vượt failure threshold.
2. Xác minh breaker chuyển open và caller được từ chối nhanh hoặc dùng fallback.
3. Giữ dependency lỗi qua ít nhất một chu kỳ open.
4. Khôi phục endpoint nhưng giữ operation nghiệp vụ ở trạng thái lỗi.
5. Xác minh probe không đóng breaker chỉ vì health endpoint trả thành công.
6. Khôi phục operation và cho phép half-open probe.
7. Trả một chuỗi kết quả thành công đủ ngưỡng.
8. Xác minh breaker chuyển closed và traffic tăng theo chính sách.
9. Tạo một đợt latency/error khi ramp-up để kiểm tra breaker có mở lại đúng không.
10. Gỡ fault, đối soát giao dịch thử và xác minh trạng thái cuối.

**Tiêu chí đạt:**
- Breaker không đóng khi dependency chưa đáp ứng operation cần bảo vệ.
- Probe có giới hạn, không tạo tải vượt ngân sách.
- Kết quả stale hoặc timeout không bị tính là success.
- Chuyển half-open/closed/open đúng threshold.
- SLI và latency của caller đáp ứng tiêu chí trong giai đoạn ramp-up.
- Không có tác dụng phụ trùng hoặc giao dịch unresolved.
- Bằng chứng đủ để dựng timeline.

## 12. Chỉ số cần theo dõi trong quá trình phục hồi

Cần quan sát cả breaker, probe, dependency và caller.

### Breaker metrics

- Số breaker theo trạng thái closed/open/half-open.
- Số lần chuyển trạng thái.
- Thời lượng ở từng trạng thái.
- Failure count và success count.
- Số request bị short-circuit.
- Số request fallback.
- Số probe được phép, thành công, thất bại, timeout hoặc bị bỏ qua.
- Thời gian từ open tới half-open và từ half-open tới closed.
- Số lần mở lại sau khi vừa đóng.

### Probe metrics

- Probe latency p50/p95/p99.
- Probe success ratio.
- Probe timeout và error reason.
- Số probe đang chạy.
- Probe rate theo instance và dependency.
- Kết quả stale hoặc bị hủy.
- Tỷ lệ probe health thành công nhưng business validation thất bại.

### Dependency và caller metrics

- Dependency success/error ratio và latency.
- Connection pool active/idle/pending.
- Retry rate và circuit breaker fallback rate.
- Caller request success ratio, p95/p99 và timeout.
- Queue age/backlog nếu dependency phục vụ xử lý nền.
- Data consistency và transaction reconciliation.
- CPU, memory, thread, saturation và rate limit.

Không dùng metric breaker closed như bằng chứng duy nhất rằng dịch vụ khỏe. Breaker có thể closed nhưng dependency vẫn chậm hoặc caller vẫn thất bại do nguyên nhân khác. Cần đối chiếu với SLI ở cấp caller.

## 13. Đo thời gian phục hồi và liên hệ với SLI/SLO, RTO/RPO

Thời điểm dependency trả lời probe đầu tiên không nhất thiết là thời điểm dịch vụ đã phục hồi. Cần tách các mốc:

- T0: dependency bắt đầu lỗi.
- T1: breaker chuyển open.
- T2: dependency bắt đầu có dấu hiệu phục hồi.
- T3: probe đầu tiên thành công.
- T4: đủ điều kiện half-open thành công.
- T5: breaker chuyển closed.
- T6: traffic bình thường được khôi phục.
- T7: SLI của caller trở lại mục tiêu.
- T8: backlog và dữ liệu được đối soát xong.

Có thể đo:
- Thời gian phát hiện lỗi: T1 - T0.
- Thời gian tới probe thành công đầu tiên: T3 - T2.
- Thời gian breaker đóng: T5 - T0.
- Thời gian caller phục hồi: T7 - T0.
- Thời gian hoàn tất xử lý tồn đọng: T8 - T0.

Các mốc cần được định nghĩa nhất quán. Không báo cáo thời gian phục hồi bằng T3 nếu mục tiêu nghiệp vụ yêu cầu caller phải hoàn tất request thành công.

### Liên hệ SLI/SLO

SLI có thể gồm success ratio, latency, task completion và journey success. Breaker đóng chỉ là một sự kiện điều khiển; mục tiêu cuối là caller đáp ứng SLO.

Nếu breaker đóng nhưng p99 latency vượt ngưỡng hoặc error ratio tăng lại, quá trình phục hồi chưa đạt. Có thể cần mở lại, giảm traffic hoặc tiếp tục fallback.

### Liên hệ RTO/RPO

RTO đo thời gian khôi phục chức năng đã định; RPO đo lượng dữ liệu tối đa có thể mất. Circuit breaker có thể giúp giảm lan truyền lỗi và hỗ trợ RTO, nhưng không tự bảo đảm dữ liệu được phục hồi.

Với dependency có ghi dữ liệu, cần đối soát giao dịch đã xác nhận trong thời gian breaker open và half-open. Probe thành công không chứng minh các transaction trước đó đã được xử lý hoặc không bị trùng. RPO phải được xác minh bằng dữ liệu và mốc commit, không chỉ bằng trạng thái breaker.

## 14. Kiểm tra alert và vận hành khi breaker phục hồi

Người vận hành cần biết breaker đang open, half-open hay closed, dependency nào bị ảnh hưởng và caller nào đang suy giảm.

Cảnh báo nên phân biệt:
- Breaker open kéo dài.
- Half-open liên tục thất bại.
- Breaker vừa đóng nhưng caller SLI tiếp tục xấu.
- Probe timeout hoặc no-data.
- Probe rate vượt giới hạn.
- Nhiều instance có state khác nhau.
- Dependency đã healthy nhưng connection pool hoặc queue chưa phục hồi.

Notification cần có service/dependency, phạm vi, trạng thái breaker, thời gian ở trạng thái hiện tại, probe success/failure gần nhất, SLI caller và runbook.

Không nên cảnh báo Critical chỉ vì breaker mở trong một khoảng ngắn nếu fallback đang đáp ứng SLO. Severity cần dựa trên tác động thực tế và thời gian suy giảm.

### Runbook xác minh

Khi nhận cảnh báo phục hồi:
1. Xác định breaker instance và dependency scope.
2. Xem state transition và probe history.
3. Kiểm tra health endpoint cùng operation nghiệp vụ.
4. Kiểm tra latency, error ratio và saturation phía dependency.
5. Kiểm tra connection pool, retry và queue.
6. Xác minh caller SLI và fallback.
7. Nếu cần, giữ traffic ở mức giới hạn hoặc mở lại theo chính sách.
8. Đối soát dữ liệu trước khi đóng incident.

## 15. Những sai lầm thường gặp

**Đóng mạch sau một probe thành công.** Một mẫu không đủ đại diện cho phục hồi ổn định. Dùng minimum sample, success threshold và latency budget.

**Dùng liveness làm dependency health.** Process còn sống không chứng minh dependency hoạt động. Probe đúng capability cần bảo vệ.

**Probe chỉ kiểm tra TCP.** Kết nối mạng thành công không chứng minh xác thực, query hoặc operation nghiệp vụ thành công.

**Probe tạo quá nhiều tải.** Nhiều instance half-open đồng thời có thể gây probe storm. Giới hạn concurrency, rate và dùng jitter.

**Không kiểm tra phục hồi một phần.** Một replica khỏe có thể che lỗi ở các replica khác. Xác định rõ phạm vi breaker và routing.

**Không xét latency.** Response hợp lệ nhưng quá chậm vẫn có thể vi phạm deadline caller. Đánh giá latency cùng success.

**Áp dụng kết quả probe cũ.** Probe trả muộn có thể đóng nhầm circuit. Gắn correlation ID và state generation.

**Đóng mạch rồi mở toàn bộ traffic ngay.** Dependency có thể chưa đủ capacity. Dùng gradual ramp-up hoặc admission control nếu kiến trúc hỗ trợ.

**Không kiểm tra pool và queue sau phục hồi.** Endpoint đã khỏe nhưng connection stale hoặc backlog lớn vẫn có thể làm caller lỗi. Xác minh các lớp phụ thuộc.

**Coi breaker closed là SLO đạt.** Breaker state không thay thế SLI caller. Đo kết quả nghiệp vụ.

**Không đối soát dữ liệu.** Request bị short-circuit hoặc timeout có thể có kết quả không rõ. Kiểm tra idempotency và transaction state.

## 16. Checklist kiểm tra probe và đóng mạch

- [ ] Xác định dependency, operation và phạm vi breaker.
- [ ] Phân biệt liveness, readiness, dependency health, synthetic transaction và half-open probe.
- [ ] Probe kiểm tra đúng capability cần bảo vệ.
- [ ] Response schema, status, freshness và latency được xác minh.
- [ ] Kết quả success, failure, slow, unknown và skipped được định nghĩa.
- [ ] Có timeout, deadline, concurrency limit và probe budget.
- [ ] Có biện pháp tránh probe storm và đồng bộ half-open.
- [ ] Điều kiện đóng có minimum sample và success threshold.
- [ ] Phục hồi một phần và nhiều replica được kiểm tra.
- [ ] Dependency chậm, quá tải, dao động và timeout được thử.
- [ ] Probe stale hoặc trả muộn không làm thay đổi state sai.
- [ ] Traffic sau khi đóng được tăng theo chính sách an toàn.
- [ ] Breaker có thể mở lại nếu SLI suy giảm.
- [ ] Caller SLI, dependency metrics, queue và dữ liệu được đối chiếu.
- [ ] RTO/RPO được đo theo chức năng và dữ liệu, không theo breaker state đơn thuần.
- [ ] Alert, routing, runbook và timeline có đủ bằng chứng.
- [ ] Cleanup fault và đối soát giao dịch hoàn tất sau thí nghiệm.

Kiểm tra probe và đóng mạch khi dependency hồi phục giúp bảo đảm hệ thống chỉ khôi phục lưu lượng khi có đủ bằng chứng về khả năng phục vụ. Khi probe đúng capability, có giới hạn, xét cả latency và tính đúng đắn, đồng thời kiểm tra half-open, phục hồi một phần và ramp-up, circuit breaker có thể bảo vệ caller trong lúc dependency hồi phục mà không đóng quá sớm hoặc giữ mạch mở quá lâu.
