# OOM, không có khóa đủ điều kiện thu hồi và tăng RAM

Redis có thể từ chối một lệnh ghi vì vượt giới hạn `maxmemory` dù máy chủ vẫn đang chạy và còn trả lời lệnh đọc. Nó cũng có thể bị hệ điều hành hoặc container chấm dứt vì dùng quá giới hạn bộ nhớ thực. Hai sự cố cùng được gọi là OOM nhưng có nguyên nhân, dấu hiệu và cách khôi phục khác nhau.

Một trường hợp thường gặp là chọn chính sách thu hồi chỉ áp dụng cho key có TTL, trong khi phần lớn dữ liệu lại không có TTL. Redis đã chạm giới hạn nhưng không có đủ dữ liệu hợp lệ để thu hồi. Tăng RAM có thể cần thiết, nhưng chỉ hữu ích khi đặt đúng giới hạn, chừa dung lượng cho overhead và giải quyết được tốc độ tăng dữ liệu.

Bài học dùng Redis 7.2 làm mốc khái niệm và tên chính sách. Khi chẩn đoán một hệ cụ thể, cần xem phiên bản, vai trò node, cấu hình persistence, replication và giới hạn tài nguyên thực tế.

## 1. Phân biệt Redis OOM với OOM của hệ điều hành

| Hiện tượng | Dấu hiệu thường gặp | Điều cần kiểm tra |
|---|---|---|
| Redis từ chối theo maxmemory | Error reply OOM, một số lệnh khác vẫn chạy | Maxmemory, eviction policy, dữ liệu đủ điều kiện thu hồi |
| Redis bị OS/container chấm dứt | Tiến trình mất, client mất kết nối, nền tảng ghi nhận OOM kill | RSS, memory limit, áp lực host/container và các đỉnh bộ nhớ |
| Cấp phát hoặc fork thất bại | Log lỗi cấp phát, lỗi persistence hoặc không tạo được tiến trình nền | Bộ nhớ khả dụng, cấu hình hệ thống và tải tại thời điểm đó |

Một error reply có thể có dạng:

```text
OOM command not allowed when used memory > 'maxmemory'.
```

Nó không tự chứng minh host đã hết RAM. Đây có thể là Redis chủ động từ chối thao tác theo giới hạn được cấu hình.

Ngược lại, khi kernel chấm dứt Redis, ứng dụng thường thấy lỗi socket hoặc timeout thay vì nhận một error reply OOM hoàn chỉnh. Mã thoát như 137 là một tín hiệu cần điều tra, không tự là bằng chứng duy nhất về OOM; cần đối chiếu trạng thái container, sự kiện memory và log kernel/nền tảng.

Không tăng command timeout để sửa một lệnh bị Redis từ chối rõ ràng vì bộ nhớ. Timeout dài hơn không tạo thêm key có thể thu hồi hoặc thêm RAM.

## 2. Maxmemory không phải giới hạn RSS cứng của tiến trình

`maxmemory` là giới hạn được Redis dùng trong quyết định quản lý bộ nhớ và eviction theo cơ chế của server. Nó không có nghĩa RSS của tiến trình luôn nhỏ hơn đúng con số đó.

Các phần cần phân biệt:

| Khái niệm | Ý nghĩa |
|---|---|
| `used_memory` | Bộ nhớ Redis báo đã cấp phát theo cách theo dõi của nó |
| `used_memory_rss` | Bộ nhớ resident mà hệ điều hành quan sát cho tiến trình |
| Dataset và overhead | Byte dữ liệu cùng cấu trúc quản lý, không chỉ payload |
| Bộ đệm | Client, replication, AOF và những cấu trúc liên quan |
| Fragmentation/allocator | Chênh lệch giữa byte sử dụng và các trang được allocator giữ |
| Copy-on-write | Bộ nhớ bổ sung khi có tiến trình nền và các trang bị sửa |

Một số vùng bộ nhớ như những buffer liên quan tới replication/AOF được xử lý đặc biệt khi Redis xét eviction. `mem_not_counted_for_evict` giúp quan sát phần không được tính theo cách đó, tránh một vòng lặp thu hồi lại tạo thêm dữ liệu replication.

Vì vậy, không chỉ nhìn `used_memory / maxmemory` rồi suy ra container chắc chắn còn đủ dung lượng. RSS, các tiến trình nền và phần bộ nhớ được tính vào giới hạn container đều có vai trò.

Nếu `maxmemory` bằng 0 theo cấu hình không giới hạn của server, điều đó không làm bộ nhớ vật lý trở thành vô hạn. Redis vẫn chịu giới hạn host, cgroup và khả năng cấp phát thực tế.

## 3. Thu thập ảnh chụp chẩn đoán có phạm vi

Một tập lệnh quan sát ban đầu:

```redis
INFO memory
INFO stats
INFO errorstats
INFO keyspace
MEMORY STATS
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

Các lệnh cần quyền phù hợp. Trên dịch vụ được quản lý, một số thông tin cấu hình có thể phải xem qua hệ thống quản lý thay vì cấp thêm quyền quản trị cho ứng dụng.

Những dữ liệu đáng chú ý:

- `used_memory`, `used_memory_rss`, `used_memory_peak`.
- `used_memory_dataset` và `used_memory_overhead` khi được cung cấp.
- `maxmemory` và chính sách đang có hiệu lực.
- `mem_not_counted_for_evict` và thông tin allocator.
- `mem_fragmentation_ratio`, đồng thời xem cả chênh lệch byte tuyệt đối.
- Số key và số key có TTL theo từng database.
- Tốc độ tăng `evicted_keys`, `expired_keys` và lỗi OOM.
- Các chỉ số client buffer, replication, persistence và lazy free liên quan.

Nhiều counter là tích lũy từ lúc server chạy. Cần lấy chênh lệch trong cửa sổ thời gian thay vì xem một giá trị lớn rồi kết luận sự cố đang tăng ngay lúc này.

Cũng cần ghi vai trò primary/replica và node cụ thể. Bộ nhớ nhàn ở node khác không tự giải quyết một node đang chạm giới hạn.

## 4. Chính sách nào được phép thu hồi key nào?

| Nhóm chính sách | Tập key được xem xét | Hệ quả chính |
|---|---|---|
| `noeviction` | Không chủ động loại key để tạo chỗ theo policy này | Lệnh cần thêm bộ nhớ có thể bị từ chối |
| `allkeys-lru`, `allkeys-lfu`, `allkeys-random` | Key trong tập dữ liệu theo chính sách | Key không có TTL cũng có thể bị loại |
| `volatile-lru`, `volatile-lfu`, `volatile-random` | Chỉ key có expiration phù hợp | Không có đủ key TTL thì có thể không tạo đủ chỗ |
| `volatile-ttl` | Key có expiration, ưu tiên thời hạn theo cơ chế policy | Có TTL không đồng nghĩa được bảo vệ tới đúng ngày hết hạn |

LRU/LFU trong Redis dùng các cơ chế xấp xỉ để lựa chọn, không phải lời hứa luôn chọn đúng key ít dùng nhất theo một thứ tự tuyệt đối.

TTL quyết định thời điểm một key không còn hợp lệ theo expiration. Eviction là việc Redis có thể loại key sớm hơn để giải phóng bộ nhớ theo policy. Một cache entry có TTL một giờ vẫn có thể bị eviction trước một giờ nếu nó thuộc tập được phép thu hồi.

Đơn vị thu hồi là key. Nếu một Hash hoặc Sorted Set rất lớn có TTL và bị chọn, cả cấu trúc đó có thể biến mất. Eviction không chỉ bỏ một field hoặc một member mà ứng dụng muốn giữ riêng.

## 5. “Không có khóa đủ điều kiện thu hồi” xảy ra thế nào?

Giả sử:

```text
maxmemory = giới hạn đã chọn
policy = volatile-lru
phần lớn dữ liệu = key không có TTL
một lượng nhỏ cache = key có TTL
```

Khi bộ nhớ đầy, Redis chỉ có thể xem xét tập key TTL theo policy. Các key không TTL dù lớn hoặc ít dùng vẫn nằm ngoài tập ứng viên.

Hai tình huống có thể xảy ra:

1. Hoàn toàn không có key đủ điều kiện.
2. Có key đủ điều kiện nhưng lượng bộ nhớ có thể giải phóng không đủ cho áp lực hiện tại.

Cả hai có thể dẫn tới lệnh ghi bị OOM. Thông báo lỗi chung không luôn chỉ ra chính xác tập ứng viên; cần kết hợp policy với số liệu TTL, phân bố dung lượng và workload.

Một tỷ lệ như “90% số key có TTL” cũng chưa chứng minh đủ khả năng thu hồi. 10% key không TTL có thể chiếm gần hết bộ nhớ, trong khi phần có TTL là những value rất nhỏ.

Không chỉ đếm key. Cần hiểu byte đang nằm ở đâu và dữ liệu nào được phép biến mất theo nghiệp vụ.

## 6. TTL bị mất có thể là nguyên nhân của cạn ứng viên

Một ứng dụng có thể ban đầu ghi cache với TTL nhưng một đường cập nhật khác dùng lệnh ghi làm thay đổi thời hạn ngoài dự định. Kết quả là các key tích lũy không TTL và không còn thuộc tập ứng viên volatile.

Những điều cần kiểm tra trong Java:

- Mọi đường tạo cache có đặt TTL theo hợp đồng không?
- Đường cập nhật có giữ TTL hay đặt lại có chủ đích không?
- Cache manager, template và script có cùng quy tắc thời hạn không?
- Migration có chuyển `PTTL = -1` hoặc `-2` sai ý nghĩa không?
- Một kiểu dữ liệu mới có được ghi qua đường không dùng TTL không?

Các lệnh trên một key được phép kiểm tra:

```redis
TYPE cache:product:815
PTTL cache:product:815
MEMORY USAGE cache:product:815 SAMPLES 5
```

`PTTL = -1` là key không có TTL; `-2` là không tồn tại ở lúc kiểm tra. Không coi hai trường hợp này như nhau.

Thêm TTL hàng loạt vào mọi key chỉ để có ứng viên có thể xóa mất dữ liệu quan trọng. Cần sửa đúng đường ghi và áp dụng thời hạn theo từng vai trò dữ liệu.

## 7. Tìm nơi giữ bộ nhớ mà không làm server quá tải thêm

Có thể lấy mẫu trong namespace nghi vấn bằng SCAN, rồi xem TYPE, kích thước và MEMORY USAGE trên một tập key có giới hạn.

```redis
SCAN 0 MATCH cache:* COUNT 100
```

COUNT là gợi ý cho quá trình quét, không phải giới hạn cứng luôn trả đúng 100 key. MATCH không tạo một index để bỏ qua mọi dữ liệu ngoài prefix một cách miễn phí. Không chạy nhiều vòng quét toàn bộ song song khi server đang chịu áp lực.

`MEMORY USAGE` với sampling cho cấu trúc lồng nhau là một ước lượng theo cách đo của Redis; kiểm tra toàn bộ một cấu trúc rất lớn có thể tốn chi phí. Cần cân bằng độ chính xác với tải chẩn đoán.

Khi điều tra key lớn, phân biệt:

- Nhiều phần tử nhưng mỗi phần tử nhỏ.
- Ít phần tử nhưng payload lớn.
- Nhiều key nhỏ với overhead tổng cao.
- Một vài key rất lớn làm lệch phân bố shard.

Các công cụ thống kê số phần tử lớn không luôn chỉ ra key chiếm nhiều byte nhất. Đừng chọn xóa dựa vào một bảng “big key” mà chưa hiểu cách công cụ đo.

## 8. Bộ nhớ có thể nằm ngoài payload nghiệp vụ

Nếu dataset không tăng tương ứng với used memory hoặc RSS, cần xem các phần khác.

### 8.1. Client và phản hồi lớn

Client chậm nhận dữ liệu có thể giữ output buffer. Một lệnh trả rất nhiều dữ liệu, Pub/Sub hoặc quá nhiều request đang bay cũng làm bộ đệm tăng.

Số liệu client hoặc CLIENT LIST trong phạm vi điều tra có thể giúp xem các trường như `qbuf`, `omem` và tình trạng connection. Trên server có nhiều client, đầu ra có thể lớn và chứa thông tin vận hành cần được bảo vệ.

Cần sửa tốc độ đọc, giới hạn batch, in-flight và chính sách buffer phù hợp. Tăng maxmemory không sửa một consumer liên tục nhận chậm hơn producer.

### 8.2. Replication và persistence

Replica chậm, backlog và AOF buffer có thể tạo áp lực. RDB snapshot hoặc AOF rewrite còn có chi phí tiến trình nền và copy-on-write khi trang bộ nhớ bị sửa.

Fork không nhất thiết sao chép toàn dataset ngay lập tức. Bộ nhớ bổ sung phụ thuộc vào các trang bị thay đổi, tốc độ ghi và thời gian tiến trình nền chạy. Vì vậy, cần đo đỉnh trong điều kiện gần tải thực, không dùng một hệ số cố định cho mọi trường hợp.

### 8.3. Fragmentation và allocator

RSS cao hơn used memory không tự chứng minh rò rỉ dataset. Allocator có thể giữ các trang đã cấp phát hoặc không trả ngay về hệ điều hành.

Tỷ lệ fragmentation lớn trên dataset rất nhỏ cũng có thể gây hiểu nhầm. Xem cả byte tuyệt đối, xu hướng và các chỉ số allocator trước khi kết luận.

Các cơ chế như active defragmentation hoặc purge phụ thuộc allocator, cấu hình và có chi phí. Chúng không thay thế việc giảm dataset thực sự quá lớn và không nên được bật như một phản xạ chung cho mọi OOM.

## 9. Vì sao DEL xong mà RSS chưa giảm ngay?

Xóa key có thể giảm bộ nhớ logical mà Redis dùng cho dữ liệu, nhưng hệ điều hành không nhất thiết quan sát RSS giảm cùng một lượng ngay sau đó.

Một số lý do:

- Allocator giữ trang để tái sử dụng.
- Có phân mảnh nên trang chưa thể trả lại.
- Dữ liệu đang được giải phóng bất đồng bộ.
- Client hoặc replication buffer vẫn còn áp lực.
- Tiến trình nền và copy-on-write chưa kết thúc.

`UNLINK` có thể tách key khỏi keyspace nhanh rồi giải phóng phần dữ liệu ở nền theo cơ chế lazy free. Điều đó giúp tránh một số độ trễ xóa cấu trúc lớn, nhưng không phải lời hứa mọi byte được trả ngay lập tức.

`DEL` trên cấu trúc lớn có thể giữ server bận trong quá trình giải phóng. Cần chọn cách dọn và tốc độ phù hợp, cùng quyền sở hữu key rõ ràng.

Không dùng RSS chưa giảm ngay làm lý do xóa thêm dữ liệu quan trọng liên tục. Quan sát cả used memory, công việc lazy free và áp lực thực tế của container.

## 10. Chọn biện pháp theo loại dữ liệu

| Loại dữ liệu | Hướng xử lý cần cân nhắc |
|---|---|
| Cache có nguồn sự thật | TTL, eviction phù hợp, giảm payload và chống cache stampede |
| Session | Thời hạn nghiệp vụ, phạm vi mất session có thể chấp nhận |
| Lock hoặc dấu idempotency | Không để eviction làm mất giả định an toàn mà không được thiết kế |
| Streams và công việc chưa hoàn tất | Retention, backlog, consumer và nguồn replay |
| Dữ liệu nguồn không có bản sao | Dung lượng, lưu bền và giới hạn ghi; không xóa như cache |

Chuyển từ volatile sang allkeys có thể giúp Redis tìm thêm ứng viên, nhưng cũng có thể làm mất lock, dấu chống lặp, Stream hoặc dữ liệu nghiệp vụ. Không áp dụng chỉ vì lệnh ghi cần hết OOM.

Nếu dùng chung Redis cho cache và dữ liệu có trách nhiệm khác, một policy toàn instance có thể không đáp ứng được cả hai. Tách instance hoặc mô hình lưu trữ có thể giúp mỗi nhóm có dung lượng và chính sách phù hợp.

Một TTL trên Stream xóa toàn khóa và trạng thái liên quan khi hết hạn. Nó không thay thế retention theo bản ghi được thiết kế theo nhu cầu phục hồi.

## 11. Xử lý trước mắt khi lệnh ghi đang bị từ chối

Một trình tự có thể là:

1. Xác định đây là Redis OOM hay tiến trình đã bị OS chấm dứt.
2. Ghi nhận policy, giới hạn và các phần bộ nhớ lớn.
3. Giảm nguồn tăng không cần thiết: batch quá lớn, lệnh bulk, retry nóng hoặc producer vượt năng lực.
4. Chỉ dọn dữ liệu thuộc phạm vi được phép và có thể phục hồi.
5. Nếu có dung lượng thực và quyết định phù hợp, điều chỉnh giới hạn/capacity theo cấu hình được quản lý.
6. Quan sát lỗi ghi, bộ nhớ và tải nguồn thay thế sau can thiệp.

Với `noeviction`, việc ghi bị từ chối có thể là hành vi đúng để tránh tự loại dữ liệu quan trọng. Ứng dụng phải giữ được ý định ghi hoặc trả lỗi theo hợp đồng, không coi mọi cache/data write đều đã thành công.

Không retry cùng một lệnh OOM liên tục mà không có khả năng tạo chỗ. Nó chỉ tăng tải mạng, log và hàng đợi client. Backoff, giới hạn tổng thời gian và giảm tốc độ nhận việc cần được đặt ở tầng ứng dụng.

## 12. Tác động tới ứng dụng Java

Một OOM reply cần được phân biệt với timeout chưa rõ kết quả. Tuy nhiên, với pipeline, transaction hoặc script, vẫn phải xem từng lệnh và các tác động trước đó; không suy ra cả workflow chưa thay đổi chỉ vì có một lỗi OOM.

Các vấn đề thường gặp:

- Cache put thất bại nhưng code vẫn ghi metric như cache đã được làm mới.
- Database đã commit nhưng cập nhật cache thất bại, caller retry làm lặp nghiệp vụ.
- Fallback dồn toàn bộ request sang database và gây quá tải tiếp.
- Hàng đợi future hoặc retry trong JVM tăng vì Redis từ chối ghi.
- Producer bỏ mất một sự kiện vì không giữ outbox hoặc nguồn retry bền vững.

Với cache tùy chọn, có thể có chính sách bỏ qua lỗi ghi cache và trả kết quả nguồn, kèm metric và giới hạn tải. Với dữ liệu công việc hoặc trạng thái quan trọng, cần giữ trách nhiệm phục hồi; không dùng cùng chính sách “cache lỗi thì bỏ qua” cho mọi thao tác Redis.

Số liệu bộ nhớ của JVM và Redis là hai phạm vi khác nhau. Nếu chúng cùng bị tính vào một giới hạn nền tảng, cả hai đều phải nằm trong ngân sách; tăng heap ứng dụng có thể làm phần còn lại ít dung lượng hơn.

## 13. Tăng RAM và tăng maxmemory là hai thay đổi khác nhau

| Thay đổi | Điều nó làm | Điều nó không tự làm |
|---|---|---|
| Tăng RAM/limit nền tảng | Tăng dung lượng có thể sử dụng theo môi trường | Không tự thay maxmemory đang cấu hình |
| Tăng maxmemory | Cho Redis dùng thêm theo giới hạn policy | Không tạo thêm bộ nhớ vật lý |
| Đổi eviction policy | Đổi tập và cách chọn key được thu hồi | Không giảm tải hoặc bảo đảm dữ liệu nào cũng an toàn |
| Thêm replica | Thêm bản sao và khả năng đọc/failover theo thiết kế | Không chia nhỏ dataset của primary |
| Thêm shard | Có thể phân tán dataset nếu key/slot được phân bố lại | Không tự sửa key nóng hoặc tag gom toàn dữ liệu |

Một máy được tăng RAM mà Redis vẫn giữ maxmemory cũ có thể tiếp tục trả cùng lỗi OOM theo policy. Ngược lại, tăng maxmemory sát giới hạn container có thể chuyển sự cố từ một error reply có kiểm soát thành tiến trình bị OOM kill.

Trong môi trường container, resource request ảnh hưởng cách bố trí tài nguyên còn memory limit tạo một giới hạn khác. Cần hiểu cơ chế nền tảng thật, không chỉ thay một trường trong manifest và xem đó là dung lượng đã được bảo đảm.

Các thay đổi runtime cũng cần phản ánh vào cấu hình bền vững hoặc desired state của hệ quản lý. Nếu chỉ đổi một giá trị tạm rồi restart đưa cấu hình cũ trở lại, sự cố sẽ tái diễn.

## 14. Tính headroom bằng đỉnh quan sát được

Một khung ước lượng:

```text
limit cần có
    >= RSS đỉnh trong workload bình thường
       + phần tăng khi có fork/copy-on-write hoặc tải đột biến
       + bộ nhớ khác được tính cùng phạm vi
       + dự phòng đã chọn
```

Không cộng trùng một buffer đã nằm trong RSS đo được. Cần biết số đo nào là hiện tại, số nào là phần tăng dự kiến và phạm vi nào bị limit tính tới.

Ví dụ minh họa:

```text
container limit: 8 GiB
maxmemory: 6 GiB
RSS trong tải thường: 6,7 GiB
phần tăng quan sát khi rewrite và ghi mạnh: 1,5 GiB
```

Chỉ hai phần RSS và tăng thêm đã có thể vượt 8 GiB, chưa có dự phòng cho tình huống khác. Việc maxmemory nhỏ hơn limit hai GiB không tự chứng minh đủ an toàn.

Không có tỷ lệ maxmemory/RAM đúng cho mọi Redis. Payload, allocator, tốc độ ghi, client buffer, replication và persistence làm nhu cầu headroom thay đổi.

Khi tăng capacity, cần đo lại cả primary và replica. Replica có hành vi áp dụng maxmemory theo vai trò/cấu hình và còn có nhu cầu đồng bộ; không chỉ đặt cùng một con số rồi bỏ qua mức dùng thực tế.

## 15. Cluster đầy ở một node không phải hết RAM toàn cụm

Một primary có thể đầy trong khi node khác còn nhiều dung lượng. Nguyên nhân có thể là:

- Slot phân bố không cân theo số byte.
- Một số key rất lớn nằm trên cùng node.
- Hash tag gom nhiều dữ liệu vào một slot.
- Một partition hoặc tenant tăng nhanh hơn phần còn lại.
- Workload và buffer không đều giữa các node.

`maxmemory` được áp dụng theo node, không phải một bể RAM chung mà mọi shard tự lấy phần trống của nhau. Thêm node nhưng không chuyển dữ liệu hoặc không thay mô hình tag có thể không giảm áp lực nơi đang đầy.

Reshard hoặc migration cũng có thể cần headroom và tạo thêm tải. Phải chuẩn bị dung lượng đích, giới hạn tốc độ và quan sát trong quá trình chuyển, thay vì chờ node đã sát mức OOM rồi mới di chuyển một khối dữ liệu rất lớn.

## 16. Chẩn đoán khi Redis bị OOM kill

Nếu tiến trình đã mất, cần thu thập bằng chứng từ nền tảng:

- Lý do dừng container hoặc sự kiện kernel/cgroup.
- Memory usage và limit gần thời điểm dừng.
- RSS, buffer, persistence job và tốc độ ghi trước sự cố.
- Những tiến trình khác dùng cùng ngân sách.
- Đợt rollout, resync, rewrite hoặc bulk load trùng thời điểm.

Một tiến trình được restart và trở lại mức bộ nhớ thấp không chứng minh nguyên nhân đã hết. Dataset nạp lại, backlog và pattern ghi có thể đưa nó tới cùng đỉnh một lần nữa.

Khôi phục còn phải xem persistence và replication. Nếu Redis giữ cache, việc nạp lại có thể tạo cache stampede. Nếu giữ dữ liệu công việc, cần đối soát nguồn replay và kết quả đã xử lý. OOM kill không chỉ là một bài toán chỉnh RAM, mà còn là một sự kiện khôi phục dữ liệu và tải ứng dụng.

## 17. Xác minh sau khi can thiệp

Không chỉ kiểm tra một lệnh SET thành công. Cần theo dõi trong một cửa sổ đủ chứa những biến động liên quan:

| Tiêu chí | Bằng chứng |
|---|---|
| Lệnh ghi phục hồi | Tỷ lệ OOM giảm theo cửa sổ, không bị che bởi fallback |
| Có đủ ứng viên hợp lệ | Policy và TTL/byte phù hợp với thiết kế |
| Bộ nhớ ổn định | Used memory, RSS và tốc độ tăng nằm trong ngân sách |
| Persistence/replication vẫn khỏe | Không xuất hiện đỉnh hoặc lỗi mới khi công việc nền chạy |
| Dữ liệu còn đúng | Không mất key quan trọng vì đổi policy hoặc cleanup |
| Downstream chịu được | Cache miss và tải database không vượt năng lực |
| Cấu hình bền vững | Restart/rollout không trả về giới hạn sai trước đó |

Trong một môi trường test riêng, có thể tái hiện maxmemory nhỏ với policy volatile và dữ liệu không TTL để xác minh ứng dụng xử lý OOM đúng. Loader cần giới hạn số byte, số thao tác và deadline; không dùng một vòng ghi vô hạn trên môi trường dùng chung.

Một bài thử khác có thể kiểm tra mọi đường cache write giữ TTL đúng, hoặc kiểm tra áp lực khi AOF rewrite diễn ra cùng tải ghi. Đây là những bằng chứng cho nguyên nhân cụ thể, hữu ích hơn một lần tăng RAM rồi chờ xem sự cố có quay lại không.

## 18. Quy trình quyết định ngắn

Khi gặp OOM:

1. Xác định lỗi do maxmemory hay do giới hạn bộ nhớ thực.
2. Xem role, node, policy và những phần bộ nhớ đang tăng.
3. Nếu policy volatile, xác minh số byte có thể thu hồi và đường TTL bị thiếu.
4. Nếu dataset vượt dung lượng, chọn retention, payload, phân tách hoặc capacity phù hợp.
5. Nếu RSS/buffer/fork là vấn đề, xử lý đúng phần gây đỉnh và giữ headroom.
6. Nếu tăng RAM hoặc maxmemory, thay cả những giới hạn cần thiết theo cấu hình được quản lý.
7. Xác minh lệnh, dữ liệu, tải nguồn thay thế và chu kỳ vận hành sau thay đổi.

Giải quyết OOM tốt bắt đầu bằng việc xác định bộ nhớ nào đang đầy và dữ liệu nào được phép thu hồi. Khi hiểu rõ policy, TTL, RSS và headroom, tăng RAM trở thành một quyết định dung lượng có bằng chứng thay vì một cách tạm che tốc độ tăng hoặc sai lệch mô hình dữ liệu.