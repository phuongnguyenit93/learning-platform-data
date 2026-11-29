# Đánh giá thiết kế theo độ trễ, độ bền, nhất quán và chi phí

Một thiết kế Redis có thể trả lời rất nhanh khi hệ thống ấm nhưng tạo tải nguồn lớn sau khi restart. Một thiết kế khác giữ thêm replica và persistence nhưng vẫn trả dữ liệu cũ vì đường đọc dùng replica hoặc invalidation chậm. Để lựa chọn, cần đánh giá cùng một hợp đồng nghiệp vụ qua nhiều chiều, thay vì so một con số latency hoặc dung lượng RAM đơn lẻ.

Bài thực hành xây một quy trình đánh giá có thể lặp lại: chốt yêu cầu, dựng các phương án, đo baseline, gây lỗi có kiểm soát, đối soát dữ liệu và tính chi phí. Kết quả cuối là một quyết định thiết kế có bằng chứng, cùng những giới hạn chưa được kiểm chứng.

Các hành vi Redis được thảo luận theo mốc Redis 7.2. Bộ phiên bản server, client Java và framework phải được khóa và ghi trong báo cáo của từng lượt thử.

## 1. Chọn một nghiệp vụ chung cho mọi phương án

Dùng dịch vụ đọc trạng thái đơn hàng:

```text
GET trạng thái đơn hàng theo ID
UPDATE trạng thái với operation ID ổn định
```

Mỗi trạng thái có:

```text
orderId
status
version tăng đơn điệu theo đơn hàng
updatedAt
```

Nguồn sự thật được giữ độc lập với Redis trong phạm vi lỗi Redis của bài. Các phương án có cache phải cùng trả đúng ý nghĩa API, cùng kiểm tra quyền và dùng cùng dữ liệu nguồn.

Không so một phương án chỉ đọc cache với một phương án còn commit nghiệp vụ rồi kết luận cái đầu hiệu quả hơn. Nếu trách nhiệm khác nhau, các con số chưa thể dùng để lựa chọn trực tiếp.

Một fake Map có thể giúp thử logic, nhưng không đủ chứng minh độ bền khi tiến trình chứa Map bị mất. Khi đánh giá durability, cần nguồn lưu phù hợp hoặc phạm vi lỗi được nêu rõ, cùng nhật ký đối soát ngoài Redis đang chịu lỗi.

## 2. Viết hợp đồng và tiêu chí bắt buộc

Một bộ yêu cầu minh họa:

| Chiều | Tiêu chí của bài |
|---|---|
| Độ trễ | p95/p99 ở tải mục tiêu nằm trong ngân sách do nhóm chọn |
| Tính đúng dữ liệu | Không trả trạng thái sai schema hoặc nhầm đơn hàng/tenant |
| Read-your-write | Luồng cần xác nhận cập nhật không đọc version thấp hơn token vừa nhận |
| Độ cũ thông thường | Có giới hạn được định nghĩa và kiểm chứng theo nghiệp vụ |
| Độ bền nghiệp vụ | Lỗi riêng Redis không làm mất cập nhật đã commit vào nguồn sự thật |
| Khôi phục | API trở lại ổn định trong RTO được chọn cho từng loại lỗi |
| Chi phí | Nằm trong ngân sách tài nguyên và vận hành đã định |

Người học phải điền các ngưỡng trước khi chạy thử. Ví dụ p99 100 ms hoặc RTO 30 giây chỉ có nghĩa khi gắn với loại lỗi, tải và phạm vi môi trường; không phải chuẩn chung của Redis.

RPO là mức mất dữ liệu được chấp nhận. RTO là thời gian khôi phục một chức năng xác định. Trong bài, cần tách RPO của entry cache khỏi RPO của dữ liệu đơn hàng ở nguồn.

Không dùng điểm tổng hợp để cho phép vi phạm một bất biến bắt buộc. Một phương án rẻ nhưng mất cập nhật ngoài cam kết phải bị đánh dấu không đạt trước khi so điểm tối ưu.

## 3. Các phương án để so sánh

Có thể chọn ít nhất ba trong các phương án sau:

| Phương án | Cấu trúc | Giả thuyết cần đo |
|---|---|---|
| A | Đọc trực tiếp nguồn sự thật, không Redis cache | Ít lớp hơn nhưng tải nguồn và latency có thể cao |
| B | Cache-aside trên Redis standalone, cache có thể dựng lại | Giảm đọc nguồn, cần chịu cold start và Redis outage |
| C | Cache-aside với replica và Sentinel, có persistence theo cấu hình | Có thể giảm gián đoạn/cache warm-up, tăng tài nguyên và vận hành |
| D | Cache-aside trên Cluster có replica | Có thể phân tán dataset/tải, tăng số node và yêu cầu topology |

Mọi phương án cùng commit cập nhật nghiệp vụ vào nguồn theo hợp đồng. Cache chỉ là tầng đọc của kịch bản này.

Persistence của cache không tự làm dữ liệu đơn hàng bền hơn nếu nguồn sự thật đã giữ nó theo một cam kết khác. Lợi ích có thể nằm ở thời gian nạp lại và tải nguồn sau lỗi. Bài cần đo lợi ích đó, không tự cho điểm durability cao hơn chỉ vì bật AOF.

Tương tự, Cluster không tự là lựa chọn tốt hơn cho một dataset nhỏ hoặc một hot key duy nhất. Phải đo đúng nút thắt.

## 4. Giữ cấu hình so sánh có thể giải thích

Ghi lại cho từng phương án:

- Số node, vai trò, CPU, RAM, disk và giới hạn container.
- Maxmemory, eviction policy, TTL dương/âm và serializer.
- RDB/AOF, replication, Sentinel hoặc Cluster topology.
- Đường đọc primary/replica và cách client khám phá endpoint.
- Timeout, pool, retry, số lệnh đang bay và cơ chế chống stampede.
- Kết nối tới nguồn sự thật, connection pool và giới hạn tải nguồn.
- Payload, keyspace, hash tag và phiên bản ứng dụng.

Có thể thay một yếu tố có chủ đích để thử giả thuyết, nhưng phải ghi nó vào so sánh. Nếu B và C khác cả TTL, source budget, cache loader và payload, không thể gán mọi cải thiện cho việc thêm replica.

Tổng chi phí phải bao gồm tài nguyên nguồn. Một Redis cấu hình rẻ nhưng làm database cần gấp đôi năng lực không nhất thiết là phương án rẻ hơn.

## 5. Xây workload chung

Một profile minh họa, có thể thu nhỏ theo môi trường thử:

```text
100.000 đơn hàng trong dataset
payload trung bình khoảng 2 KiB, có phân bố kích thước lớn hơn ở đuôi
95% lời gọi đọc, 5% cập nhật
một nhóm key nóng nhận tỷ lệ traffic đáng kể
các mức tải tăng dần, chẳng hạn 100 -> 500 -> 1.000 request/giây
```

Các con số là input bài tập, không phải năng lực được khẳng định của hệ thống nào.

Cần có ít nhất:

| Profile | Mục đích |
|---|---|
| Cache ấm | Đo vận hành bình thường |
| Cache lạnh | Đo tải nguồn và thời gian warm-up |
| Hot key | Xem tải tập trung vào một key/shard |
| Payload đuôi lớn | Đo truyền, giải mã, buffer và GC |
| Nhiều ID không tồn tại | Đánh giá negative cache và validation |
| Cập nhật đồng thời với đọc | Đánh giá version và độ cũ |

Dùng cùng seed hoặc tập sự kiện để các lượt thử có đầu vào tương đương. Nếu đổi phân bố key giữa các phương án mà không ghi lại, hit rate và latency có thể khác chỉ vì workload khác.

## 6. Đo độ trễ theo request nghiệp vụ

Mốc đo nên bắt đầu từ lúc request nghiệp vụ được phát tới khi có kết quả cuối mà caller nhận, gồm cả retry theo chính sách.

Cần ghi riêng:

- End-to-end latency.
- Chờ executor/concurrency limit.
- Chờ mượn connection khi có pool.
- Latency command Redis phía client.
- Thời gian tải nguồn.
- Thời gian encode/decode và callback quan trọng.

Dùng đồng hồ đơn điệu cho khoảng thời gian trong một tiến trình. Khi dùng timestamp nhiều máy để so, phải xem sai lệch đồng hồ.

Không chỉ báo latency của request thành công rồi bỏ hết timeout khỏi bảng. Cần cả tỷ lệ lỗi, số timeout và deadline của chúng. Một phương án từ chối phần lớn request có thể có p99 của phần thành công rất thấp nhưng không đáp ứng nghiệp vụ.

Không lấy trung bình p99 của các pod để có p99 toàn dịch vụ. Cần tổng hợp phân bố hoặc histogram theo cơ chế phù hợp, cùng bucket và phạm vi đo.

## 7. Cách phát tải tránh che thời gian chờ

Một client chỉ gửi request mới sau khi request trước hoàn tất tự giảm tải khi hệ thống chậm. Nó hữu ích cho một số test chức năng nhưng chưa thể hiện đầy đủ dòng request đến theo tốc độ đã định.

Bộ phát tải nên biết:

```text
tốc độ yêu cầu được phát
tốc độ được chấp nhận
số đang bay
số bị từ chối hoặc không phát được theo lịch
kết quả và latency từng request
```

Giới hạn số request đang bay để không làm bộ phát tải tự hết bộ nhớ. Khi chạm giới hạn, ghi nhận tình trạng quá tải thay vì âm thầm bỏ mẫu và vẫn báo đạt throughput.

Kiểm tra tài nguyên của chính máy phát tải. Một CPU client đã bão hòa hoặc connection pool sai có thể làm kết quả phản ánh bộ test hơn là thiết kế Redis.

Mỗi profile cần warm-up và cửa sổ đo rõ. Không trộn startup class loading với steady state mà không phân loại.

## 8. Nhật ký operation để đo durability

Mỗi cập nhật dùng operation ID ổn định, giữ nguyên khi retry. Nhật ký ngoài Redis ghi:

```text
operationId
orderId
version/kết quả mong đợi
thời điểm request và phản hồi
thành công có phản hồi, thất bại rõ hoặc chưa rõ kết quả
```

Sau lỗi, đối soát với nguồn sự thật và đường API cần đánh giá.

Phải phân biệt:

| Quan sát | Ý nghĩa |
|---|---|
| Cache entry mất, nguồn còn đúng | Mất cache/warm state, chưa phải mất nghiệp vụ |
| Nguồn đã commit nhưng cache trả version cũ | Lỗi/độ trễ nhất quán tầng đọc |
| Operation có phản hồi thành công nhưng nguồn không còn | Vấn đề durability trong phạm vi cần điều tra |
| Timeout nhưng nguồn đã áp dụng | Kết quả từng chưa rõ, cần chống tác dụng phụ lặp |
| Cùng operation áp dụng hai lần | Lỗi idempotency dù không có mất dữ liệu |

Không dùng số thứ tự lớn nhất được ACK để suy ra mọi số trước đều đã thành công khi workload có concurrency. Cần tập operation cụ thể và kết quả của từng attempt.

Nếu nguồn sự thật cũng bị gây lỗi, phải mở rộng phạm vi durability test tương ứng. Bài cơ sở chỉ nêu cam kết cho lỗi riêng Redis, không tự bảo đảm mọi lỗi database hoặc storage.

## 9. Kiểm tra consistency bằng version, không chỉ bằng value tồn tại

Một response có orderId đúng nhưng status cũ vẫn có thể vi phạm hợp đồng. Mỗi cập nhật cần tạo version đủ để so thứ tự theo đơn hàng.

Hai ca cơ bản:

### Read-your-write

```text
UPDATE order -> nhận version V sau commit
GET order trong luồng cần xác nhận cập nhật
kết quả không được thấp hơn V theo hợp đồng API
```

Nếu cache hoặc replica có version thấp, có thể cần bypass đọc nguồn phù hợp hoặc một cơ chế khác. Không tự coi replica read là có cùng ngữ nghĩa với primary/source read.

### Quan sát độ cũ sau cập nhật

```text
ghi version mới và biết mốc commit
ngừng cập nhật thêm cho entity thử trong cửa sổ quan sát
đọc từ các instance theo lịch có giới hạn
đo tới khi tất cả đường đọc cần thiết thấy version phù hợp
```

Cách cô lập này giúp đo cửa sổ cũ mà không nhầm một cập nhật đồng thời xảy ra sau lúc request bắt đầu.

Trong workload cập nhật liên tục, cần liên hệ response với các version đã commit trước mốc phù hợp. Chỉ so với một GET nguồn chạy muộn hơn có thể gán sai một cập nhật mới cho request đọc đã bắt đầu trước đó.

## 10. Race cache-aside phải có trong đánh giá

Một kịch bản cần chủ động điều phối:

```text
A cache miss, đọc version 1 từ nguồn
B commit version 2 và invalidation cache
A publish version 1 sau invalidation
```

TTL có thể giới hạn một phần thời gian entry cũ tồn tại, nhưng không tự tạo nhất quán tức thời. Một TTL năm giây tính từ lúc publish còn khác với cam kết “mọi cập nhật nguồn được thấy trong năm giây kể từ commit”.

Kết quả đánh giá cần nêu:

- Phiên bản cơ sở có chấp nhận race này không?
- Có đường read-your-write riêng không?
- Có generation/version check hoặc invalidation có thứ tự không?
- Nếu invalidation bị mất sau commit, ai retry và đối soát?

Outbox hoặc một cơ chế ghi ý định bền vững có thể bảo vệ việc phát invalidation, nhưng vẫn cần đánh giá thứ tự và thời gian hội tụ. Không gán điểm consistency chỉ từ việc code có annotation CacheEvict.

## 11. Kế hoạch gây lỗi có phạm vi

| Lỗi | Điều cần đo |
|---|---|
| Dừng Redis cache standalone | API/fallback, source peak load, warm-up |
| Primary failover trong Sentinel | Client chuyển đúng endpoint và thời gian ghi/đọc phục hồi |
| Một shard Cluster failover | Slot bị ảnh hưởng, routing và phạm vi khả dụng |
| Mất đường app tới Redis, nguồn vẫn hoạt động | Deadline, giới hạn fallback và retry |
| Redis từ chối ghi vì bộ nhớ | Cache put/invalidation thất bại và kết quả nghiệp vụ |
| Node cũ quay lại | Vai trò cuối, stale connection và đồng bộ lại |

Mỗi ca cần baseline khỏe, thời điểm bắt đầu, thời gian tối đa và cleanup. Không gây nhiều lỗi chưa phân biệt cùng lúc rồi gán kết luận cho một nguyên nhân.

Một PING tới node còn sống không chứng minh chức năng API đã phục hồi. Ngược lại, API có thể phục vụ bằng fallback trước khi Redis phục hồi đầy đủ. Cần đo RTO của dịch vụ và thời gian Redis/cache warm-up riêng.

## 12. Đánh giá durability của Redis theo vai trò dữ liệu

Trong kịch bản này, Redis giữ cache có thể dựng lại. Do đó:

- RDB/AOF có thể ảnh hưởng tốc độ khởi động lại và lượng dữ liệu ấm giữ được.
- Replication/failover có thể giảm một số dạng gián đoạn.
- Mất cache không tự là mất cập nhật đã commit ở nguồn.
- Stale cache vẫn có thể vi phạm yêu cầu consistency.

Nếu đổi kịch bản để Redis giữ công việc hoặc dữ liệu nguồn, phải viết lại tiêu chí. Replication Redis thông thường là bất đồng bộ; một primary trả lời không tự chứng minh mọi replica đã có ghi đó.

WAIT có thể hỗ trợ một chính sách xác nhận replication trong phạm vi của lệnh và connection, nhưng không tự biến Redis thành một hệ thống nhất quán mạnh hoặc loại mọi mất ghi. Persistence và failover phải được thử theo đúng cấu hình.

Không lấy một lần failover không mất dữ liệu để suy ra RPO bằng không cho mọi cửa sổ lỗi.

## 13. Tính chi phí theo toàn đường phục vụ

Một khung chi phí:

```text
chi phí tổng
    = compute/RAM Redis
      + storage và I/O persistence
      + network/replication
      + phần compute/database nguồn
      + quan sát, backup và vận hành
```

Đơn giá có thể lấy từ dữ liệu nội bộ hoặc điền bằng đơn vị giả định đã ghi rõ. Không dùng một giá nhớ từ trước rồi trình bày như giá hiện tại của một nhà cung cấp.

Các thành phần cần đo:

| Thành phần | Bằng chứng đầu vào |
|---|---|
| Dataset và overhead | Used memory, MEMORY USAGE lấy mẫu, số key và payload |
| Headroom | RSS đỉnh, buffer, fork/copy-on-write và tải đột biến |
| Replica | Số bản sao thực của dataset và tài nguyên mỗi node |
| Storage | RDB/AOF, rewrite và dung lượng dự phòng |
| Network | Byte đọc/ghi, replication và resync |
| Nguồn | QPS, latency, connection/concurrency và mức nâng capacity cần thiết |
| Vận hành | Thời gian triển khai, điều tra, khôi phục và bảo trì dự kiến |

Một primary cùng hai replica giữ khoảng ba bản sao dataset theo topology đó. Một Cluster ba shard, mỗi shard có một replica, không có nghĩa sáu node đều giữ toàn bộ dataset: dữ liệu được chia theo shard rồi có các bản sao tương ứng. Tuy nhiên, overhead và headroom vẫn cần trên từng node.

Sentinel cũng dùng tài nguyên quản lý nhưng không giữ một bản sao dataset giống data node. Không tính chi phí chỉ bằng cách nhân số tiến trình với toàn kích thước dữ liệu.

## 14. Cache hit rate phải được nối với tải nguồn

Hit rate cao có thể giúp nhưng chưa đủ để kết luận tiết kiệm:

- Payload cache rất lớn có thể làm tốn network/CPU.
- Một phần miss có thể cùng stampede lên nguồn.
- Negative cache có thể giảm truy vấn không tồn tại nhưng tạo độ trễ thấy dữ liệu mới.
- Retry có thể làm source attempt cao hơn số miss nghiệp vụ.
- Redis outage có thể chuyển gần toàn bộ tải sang nguồn.

Cần báo source calls/giây, source concurrency và độ trễ nguồn trong steady state, cold start và fault, cùng với cache hit/miss.

Dùng cùng hợp đồng negative caching cho các phương án khi nó không phải biến được chủ động nghiên cứu. Nếu không, một phương án có vẻ tốt hơn có thể chỉ đang bỏ qua nhiều lượt đọc nguồn bằng negative entry lâu hơn.

## 15. Tổ chức bảng số đo

Một mẫu bảng cho mỗi profile:

| Chỉ số | A | B | C | D |
|---|---|---|---|---|
| Offered request/giây | Điền số đo | Điền số đo | Điền số đo | Điền số đo |
| Success theo hợp đồng | | | | |
| p50/p95/p99 đầu cuối | | | | |
| Timeout/error rate | | | | |
| Source attempts/giây | | | | |
| Redis CPU/RSS/network | Không áp dụng nếu không dùng | | | |
| Độ cũ/version vi phạm | | | | |
| RTO dịch vụ | | | | |
| RTO cache/topology | | | | |
| Operation thiếu/lặp sau đối soát | | | | |
| Chi phí theo đơn vị đã chọn | | | | |

Để trống hoặc ghi chưa đo khi chưa có bằng chứng. Không điền 0 cho “không có metric” hoặc “test không chạy”.

Ghi số lượng request, thời gian đo và số lượt lặp. Một vài mẫu ở p99 không đủ để kết luận ổn định về độ trễ đuôi. Các lượt chạy lại nên có điều kiện tương đương, không chỉ chọn lượt đẹp nhất.

## 16. Loại phương án vi phạm trước, rồi tìm đánh đổi tốt

Bước đầu là kiểm tra các tiêu chí bắt buộc. Chỉ những phương án đạt trong phạm vi cần thiết mới được so tối ưu.

Sau đó có thể dùng góc nhìn Pareto: nếu một phương án không tốt hơn ở bất kỳ chiều cần quan tâm nào nhưng tệ hơn ít nhất một chiều, nó không có lợi thế rõ ràng trong tập số đo đó.

Nếu dùng điểm có trọng số, cần:

- Chọn trọng số trước hoặc giải thích lý do thay đổi.
- Chuẩn hóa thang đo để ms và đơn vị chi phí không bị cộng tùy tiện.
- Không cho điểm che vi phạm dữ liệu bắt buộc.
- Giữ bảng số đo gốc để reviewer đánh giá lại.
- Thử xem quyết định có đổi khi trọng số hoặc sai số đo thay đổi một chút không.

Một phương án nhanh hơn vài ms nhưng cần nhiều node và công sức vận hành hơn có thể phù hợp hoặc không tùy yêu cầu. Không có một đáp án “Cluster luôn tốt nhất” hoặc “cache không persistence luôn rẻ nhất” đúng cho mọi workload.

## 17. Ghi quyết định thiết kế có thể review

Bản quyết định cần nêu:

1. Nghiệp vụ và phạm vi lỗi đang cam kết.
2. Các tiêu chí bắt buộc và ngân sách.
3. Những phương án đã thử, cấu hình và workload.
4. Số đo chính cùng kết quả consistency/durability.
5. Phương án chọn và đánh đổi được chấp nhận.
6. Điều kiện làm quyết định cần xem lại.
7. Những phần chưa được kiểm chứng.

Ví dụ một kết luận hợp lệ có thể nói một cache standalone đáp ứng tải hiện tại khi nguồn có đủ fallback và dữ liệu cache dựng lại được, nhưng cần xem lại khi hot key hoặc cold-start source load vượt ngân sách. Kết luận đó phải dựa trên số đo của bài, không phải một lời khuyên áp dụng sẵn.

Một quyết định khác có thể chọn Sentinel vì đo được RTO tốt hơn ở lỗi primary cần hỗ trợ. Lý do không nên chỉ là có nhiều node hơn.

## 18. Các bẫy làm đánh giá sai

| Bẫy | Vì sao sai |
|---|---|
| Chỉ đo cache ấm | Bỏ qua warm-up, expiration và sự cố |
| Chỉ đo PING | Không đại diện cho payload, serializer và đường nguồn |
| Chỉ báo latency request thành công | Che timeout và request bị từ chối |
| Cộng trung bình p99 các pod | Không tạo percentile toàn dịch vụ đúng |
| Đồng nhất cache loss với business loss | Trộn vai trò dữ liệu và nguồn sự thật |
| Tăng replica rồi cho điểm consistency tuyệt đối | Replication bất đồng bộ và đường đọc vẫn có thể stale |
| Không tính database fallback | Bỏ một phần lớn chi phí và rủi ro tải |
| Dùng mock để chứng minh failover | Không có topology, socket và replication thật |
| So cấu hình khác trách nhiệm | Latency/chi phí không cùng mẫu số nghiệp vụ |
| Chạy test không có nhật ký operation | Không đối soát được dữ liệu thiếu hoặc lặp |

Những bẫy này không được sửa chỉ bằng chạy benchmark lâu hơn. Phải sửa câu hỏi, ranh giới đo và cách thu bằng chứng.

## 19. Bài nộp và bảng nghiệm thu

Bài nộp gồm cấu hình các phương án, workload có thể lặp lại, nhật ký operation, bảng kết quả và quyết định thiết kế.

| Tiêu chí | Bằng chứng |
|---|---|
| Cùng hợp đồng | API, nguồn và trách nhiệm dữ liệu được chốt |
| Độ trễ có phạm vi | Histogram/percentile, lỗi và offered load đầy đủ |
| Durability được đối soát | Operation có phản hồi/chưa rõ được kiểm tra ở nguồn và tầng đọc |
| Consistency có tình huống | Read-your-write, stale window và race load/update |
| Lỗi có điều phối | Baseline, fault, deadline, restore và trạng thái cuối |
| Chi phí toàn hệ | Redis, nguồn, storage, network và vận hành |
| Quyết định có điều kiện | Loại vi phạm trước, giữ số đo gốc và nêu giới hạn |
| Khả năng tái hiện | Phiên bản, seed, dataset và cấu hình được ghi |

Bài mở rộng có thể thay đổi một giả định: dataset tăng mười lần, nguồn chậm hơn, một key trở nên rất nóng hoặc yêu cầu độ cũ chặt hơn. Hãy dự đoán phương án nào sẽ đổi vị trí trước khi chạy lại, rồi kiểm tra dự đoán bằng số đo.

Đánh giá thiết kế Redis có giá trị khi nối được tốc độ với trách nhiệm dữ liệu và chi phí thật của đường phục vụ. Một lựa chọn tốt không cần đứng đầu mọi chỉ số; nó cần đáp ứng đúng những cam kết bắt buộc, có bằng chứng cho đánh đổi được chọn và biết rõ khi nào phải xem lại.