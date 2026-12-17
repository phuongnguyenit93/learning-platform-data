# Quản lý consumer offset và thời điểm commit

Consumer đã đọc tới cuối một partition chưa có nghĩa dữ liệu đích đã hoàn tất. Một số record có thể còn trong RAM, tác vụ ghi có thể đang chờ commit, hoặc batch đã ghi đúng nhưng tiến trình dừng trước khi lưu tiến độ. Khi khởi động lại, offset quyết định phần nào được giao lại và phần nào ứng dụng sẽ không tự đọc nữa.

Quản lý offset cần gắn mỗi mốc tiến độ với một khẳng định có thể kiểm chứng. Thời điểm commit phải bảo vệ đường phục hồi mà không làm record bị bỏ qua hoặc nhân hiệu ứng. Bài này xây dựng cách lập luận đó cho broker có partition và consumer group, với đích warehouse/lakehouse, xử lý Spark, mô hình dbt và vận hành DataOps.

Các ví dụ là mô hình logic tự chứa. Chúng không khẳng định mọi broker, connector hay engine có cùng API commit, cùng định dạng checkpoint hoặc cùng bảo đảm mặc định.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt vị trí đã fetch, tiến độ xử lý, commit group và tiến độ công bố.
- Giải thích last processed offset, next offset và namespace của vị trí.
- Chọn ranh giới commit phù hợp với dữ liệu bền vững và replay.
- Tính frontier an toàn khi record hoàn tất lệch thứ tự.
- Xử lý commit lỗi, timeout, callback cũ, rebalance và shutdown.
- Thiết kế metric cùng ca nghiệm thu để chứng minh tiến độ không che dữ liệu chưa hoàn tất.

## 2. Offset có ý nghĩa trong một phạm vi cụ thể

### 2.1. Broker position khác danh tính sự kiện

Offset/token nhận diện một vị trí trong phạm vi transport do broker định nghĩa. Event ID nhận diện một sự kiện nghiệp vụ logic qua retry hoặc replay.

Cùng event ID có thể xuất hiện ở hai vị trí nếu producer gửi lại hoặc dữ liệu được chuyển sang topic khác. Ngược lại, một vị trí không được tái sử dụng như cùng một danh tính khi topic/lịch sử đã được tạo lại mà giao thức không bảo đảm điều đó.

Đường phục hồi cần giữ cả vị trí transport và event/entity identity phù hợp. Offset không tự làm mọi side effect idempotent.

### 2.2. Namespace của checkpoint

Một checkpoint thường phải được hiểu cùng:

```text
Broker/cluster hoặc nguồn transport có danh tính ổn định
Topic và generation/identity lịch sử nếu áp dụng
Partition hoặc namespace tương ứng
Consumer group/application scope
Quy ước last/next/token và định dạng serialization
Phiên bản cấu hình/phạm vi xử lý tương thích
Ranh giới được khẳng định: capture, apply hay publication
```

Offset 42 của P0 không tự tương ứng offset 42 của P1. Checkpoint của group audit cũng không tự là checkpoint của group dựng current state.

Không sao chép một số offset giữa môi trường, group hoặc topic rồi coi việc kết nối thành công là bằng chứng dữ liệu tiếp tục đúng.

### 2.3. Last processed và next to process

Trong giao thức giả của bài:

```text
Last completed = 41
Next offset = 42
```

Nghĩa là record tiếp theo cần xử lý nằm ở offset 42. Nếu dùng nhầm last = 41 như next, có thể giao lại 41; nếu dùng next = 42 như last rồi cộng thêm một lần, có thể bỏ 42.

Các offset số liên tiếp chỉ được dùng trong bộ dữ liệu minh họa. Với token khác, không tự cộng 1 hoặc lấy hiệu nếu giao thức không định nghĩa phép đó.

## 3. Tách những loại tiến độ thường bị gộp

| Mốc | Khẳng định có thể đưa ra | Điều chưa tự được chứng minh |
|---|---|---|
| Fetch/read position | Client đã nhận record tới phạm vi nào | Record còn sau khi tiến trình chết |
| Raw durable boundary | Dữ liệu cần replay đã được giữ đủ bền vững | Đích nghiệp vụ đã áp dụng |
| Applied frontier | Phần bắt buộc tới ranh giới đã áp đúng theo hợp đồng | Mọi mô hình và sản phẩm đã sẵn sàng |
| Group committed position | Tiến độ đã được nơi quản lý group xác nhận theo semantics của nó | Tự biết mọi side effect bên ngoài đã thành công |
| Published scope | Consumer nhận một phiên bản đạt điều kiện sản phẩm | Mọi lịch sử đều được giữ hoặc không còn correction muộn |

Định nghĩa của group commit cần được ứng dụng/engine xác lập. Nếu group commit đại diện raw durable, không được dùng nó như applied offset trên dashboard nghiệp vụ.

### 3.1. Vị trí đã fetch có thể tiến rất xa

Client có thể prefetch nhiều record, giao cho task bất đồng bộ hoặc giữ một batch trong bộ nhớ. Read position tăng không tự cho phép commit toàn bộ phạm vi đó.

Giới hạn prefetch/in-flight giúp kiểm soát tài nguyên, nhưng chưa thay ranh giới hoàn tất. Chỉ khi điều kiện được chọn đã có bằng chứng thì record mới được tính vào frontier tương ứng.

### 3.2. Commit không phải một lệnh cho sink

Gửi commit tiến độ cho broker không tự khiến bảng đích commit. Broker thường không biết một lời gọi SQL, ghi lakehouse hoặc API ngoài đã làm gì, trừ khi có giao thức tích hợp bao phủ đúng phạm vi.

Hai lời gọi liên tiếp trong code không tự có atomicity. Thiết kế phải xem khoảng lỗi giữa chúng.

### 3.3. Công bố là một bước khác

Fact/current state đã áp tới một mốc có thể còn chờ dbt, kiểm tra, tổng hợp hoặc cache. Applied offset cao chưa thay điều kiện READY của sản phẩm.

Giữ phạm vi nguồn/commit đủ để các bước sau biết cần xử lý phần nào và công bố phiên bản nào. Không dùng một trường `last_offset` cho tất cả các ý nghĩa nếu các bước có commit riêng.

## 4. Bộ log giả định có sáu record

### 4.1. Dữ kiện

Có topic `orders.events.demo`, partition P0, group `order_state_demo`. Offset 40–45 là các số liên tiếp của giao thức giả. Group bắt đầu với next_offset = 40, nghĩa chưa hoàn tất record nào trong bộ này.

Mỗi record là một event logic độc lập với event ID duy nhất và ảnh after đủ để dựng status, amount, currency của đơn hàng. Version tăng theo từng order. Amount là VND nguyên, không có nhiều currency hoặc transaction liên đơn hàng.

CANCELLED nghĩa đơn không nằm trong tổng ACTIVE; không có dữ kiện về thanh toán hay hoàn tiền. Bảng current ban đầu chưa có A, B, C.

| Offset | Event ID | Order | Version | Loại | Status sau | Amount, VND |
|---:|---|---|---:|---|---|---:|
| 40 | E40 | A | 1 | Created | ACTIVE | 100000 |
| 41 | E41 | B | 1 | Created | ACTIVE | 200000 |
| 42 | E42 | A | 2 | Adjusted | ACTIVE | 120000 |
| 43 | E43 | B | 2 | Cancelled | CANCELLED | 200000 |
| 44 | E44 | C | 1 | Created | ACTIVE | 50000 |
| 45 | E45 | A | 3 | Adjusted | ACTIVE | 130000 |

Trong bài, group commit được thiết kế để khẳng định các record bắt buộc trước next_offset đã được áp theo hợp đồng. Đường capture-commit-sau-raw là một kiến trúc khác được thảo luận riêng, không tự trộn vào quy ước này.

### 4.2. Kỳ vọng sau từng ranh giới

| Record hoàn tất theo thứ tự | Next offset an toàn | Tổng ACTIVE, VND |
|---|---:|---:|
| Chưa có record của bộ | 40 | 0 |
| Đến hết 40 | 41 | 100000 |
| Đến hết 41 | 42 | 300000 |
| Đến hết 42 | 43 | 320000 |
| Đến hết 43 | 44 | 120000 |
| Đến hết 44 | 45 | 170000 |
| Đến hết 45 | 46 | 180000 |

Kết quả cuối: A ACTIVE v3 130000, B CANCELLED v2 200000, C ACTIVE v1 50000. Có ba entity state, hai đơn ACTIVE, tổng 180000 VND.

Các ảnh amount không được cộng thành tổng phát sinh. Phép tổng ở đây chỉ đọc current state ACTIVE sau mỗi ranh giới đã áp.

## 5. Commit trước khi có hiệu ứng bền vững

### 5.1. Lịch lỗi

Xét thời điểm broker mới giao batch 40–42 và ứng dụng chưa áp các record đó. Consumer làm:

```text
Fetch 40, 41, 42 vào RAM
Commit next_offset = 43
Tiến trình dừng trước khi ghi sink đủ bền vững
Khởi động lại từ committed next_offset = 43
```

Theo cách tiếp tục này, batch 40–42 không tự được giao lại. Ở cutoff sau record 42, current state đáng lẽ có A 120000 và B 200000, tổng 320000, nhưng hiệu ứng đó chưa tồn tại.

Record có thể còn retained để khôi phục bằng replay có chủ đích, nhưng ứng dụng không tự đọc lại chỉ vì chúng còn trong broker. “Không tự mất khỏi broker” khác “không bị bỏ qua bởi consumer”.

### 5.2. Khi commit tiếp nhận sớm hơn apply có thể hợp lệ

Một kiến trúc có thể lưu đầy đủ raw bền vững rồi commit capture, trong khi applier theo checkpoint riêng. Khi consumer chết, applier vẫn đọc được raw để tiếp tục.

Điều kiện là raw giữ đủ payload, key, event/transport identity, schema và context cần thiết, cùng retention và quyền đọc phù hợp. Không dùng một buffer RAM hoặc một export thiếu cột làm đường phục hồi để biện minh cho commit.

Trong kiến trúc đó, capture commit 43 chỉ khẳng định đã giữ đủ 40–42 theo hợp đồng raw. Nó không tự khẳng định bảng ACTIVE đã đạt 320000 hoặc sản phẩm đã READY.

## 6. Commit sau khi sink đã ghi

### 6.1. Lịch lỗi đối xứng

Giả sử batch 40–42 đã được sink áp đúng, current state có tổng 320000. Nhưng group còn committed next = 40 vì tiến trình dừng trước commit tiến độ.

```text
Sink đã giữ đủ E40, E41, E42
Committed next_offset vẫn = 40
Khởi động lại → có thể giao lại 40, 41, 42
```

Đọc lại là hành vi có thể dự kiến của thiết kế phục hồi. Điều cần bảo vệ là không tạo thêm hiệu ứng ngoài hợp đồng.

### 6.2. Các lớp chống hiệu ứng lặp

Với bộ này, cần giữ event key và source version/entity key phù hợp. E40 v1 phát lại sau E42 v2 không được hạ A về 100000. Sau E43, E41 v1 phát lại không được làm B ACTIVE trở lại.

Với audit, cùng event ID và nội dung logic không tạo event nghiệp vụ thứ hai. Nếu cùng ID có nội dung mâu thuẫn, phải phát hiện conflict, không tự coi là duplicate vô hại.

Nếu còn gửi thông báo hoặc tác động API ngoài, current state không đổi sau replay chưa chứng minh side effect đó không lặp. Chúng cần identity/giao thức riêng theo phạm vi tác động.

### 6.3. Bằng chứng hoàn tất quan trọng hơn thứ tự gọi hàm

Nếu client timeout khi ghi sink, có thể đích đã commit. Cần query trạng thái/ledger/operation theo cơ chế hỗ trợ hoặc dùng đường apply idempotent đủ mạnh để xử lý kết quả chưa rõ.

Không append lại tùy ý với lập luận “không nhận ACK nên chưa ghi”. Cũng không commit group chỉ vì request đã được gửi; phải có bằng chứng theo ranh giới hoàn tất được chọn.
## 7. Chọn giao thức phối hợp dữ liệu và tiến độ

### 7.1. Apply chịu replay rồi commit group

Một hướng thường được thiết kế là áp dữ liệu bằng đường ghi chịu được replay, xác nhận hiệu ứng đủ bền vững, rồi commit frontier an toàn. Nếu chết giữa hai bước, record được giao lại nhưng không tạo thêm hiệu ứng ngoài hợp đồng.

Idempotency cần được hiện thực theo mức tác động: event ledger, predicate version, operation ID, upsert hoặc một giao thức transaction được hỗ trợ. Chỉ đặt một cột `event_id` không tự tạo tính duy nhất khi hai task ghi đồng thời.

Nếu dùng ledger và dữ liệu trong cùng transaction của sink, phải xác minh đích thực sự hỗ trợ atomicity trong phạm vi đó. Ghi ledger trước còn dữ liệu sau ở hai commit riêng có thể tạo dấu “đã làm” cho hiệu ứng chưa có.

### 7.2. Dữ liệu và cursor cùng commit ở một nơi có thẩm quyền

Một thiết kế khác có thể giữ dữ liệu cùng cursor ứng dụng trong một transaction của đích, nếu nền tảng và giao thức xử lý hỗ trợ. Khi tiếp tục, ứng dụng đọc cursor đó theo quy trình có ownership/fencing phù hợp.

Khi đó cần nói rõ broker group offset có còn là nguồn sự thật hay chỉ là tiến độ vận hành được đồng bộ. Hai cursor không được âm thầm dùng thay nhau khi chúng lệch.

Không suy một database transaction có thể tự commit offset broker ở hệ thống khác. Ranh giới atomic thực tế phải được nêu đúng.

### 7.3. Transaction trong broker có phạm vi riêng

Một nền tảng có thể hỗ trợ giao thức phối hợp đọc, ghi thông điệp và cập nhật tiến độ trong phạm vi broker theo cấu hình/semantics của nó. Điều đó cần được xác minh ở đúng sản phẩm và chế độ sử dụng.

Bảo đảm trong broker không tự bao phủ một warehouse, lakehouse hay lời gọi HTTP ngoài. Khi ra khỏi ranh giới đó, vẫn cần thiết kế commit/replay cho sink liên quan.

### 7.4. Chọn một nguồn sự thật có thể giải thích

Tài liệu vận hành cần nêu cursor nào quyết định khởi động lại, hiệu ứng nào cursor đó bảo vệ và cách giải quyết khi các mốc khác nhau.

Không chọn số offset lớn nhất trong các hệ thống để “an toàn hơn”. Số lớn hơn có thể bỏ phần chưa áp; số nhỏ hơn có thể tạo replay mà sink chưa được thiết kế để chịu.

## 8. Frontier liên tục khi xử lý song song

### 8.1. Hoàn tất lệch thứ tự là tình huống bình thường

Giả sử consumer đã giao 40–45 cho các task. Một số task chờ sink hoặc lỗi tạm thời. Tại một thời điểm:

```text
40: DONE_DURABLE
41: DONE_DURABLE
42: PENDING
43: DONE_DURABLE
44: DONE_DURABLE
45: IN_PROGRESS
```

Theo hợp đồng phải xử lý đủ mọi record bắt buộc, frontier next chỉ được tới 42. Commit next = 45 vì đã thấy offset 44 hoàn tất sẽ bỏ 42 khi khởi động lại.

Hoàn tất được hiểu theo ranh giới đã chọn, không phải task đã trả về sau khi enqueue một request ghi khác.

### 8.2. Theo dõi tập hoàn tất và ranh giới an toàn

Có thể cần một coordinator theo partition giữ trạng thái record/batch đang bay và ranh giới liên tục. Mã giả cho offset liên tiếp của bộ này:

```text
Khi có bằng chứng record x đã hoàn tất đúng:
  đánh dấu x hoàn tất trong phạm vi owner hiện tại
  trong khi record ở frontier_next đã hoàn tất:
    chuyển frontier_next sang vị trí kế tiếp theo giao thức
  chỉ đề xuất commit frontier_next an toàn
```

Trong triển khai có token không liên tiếp, phải dùng semantics của connector/broker. Không chạy vòng cộng số nguyên để suy mọi vị trí ở giữa đều là record thật.

### 8.3. MAX đã hoàn tất không phải frontier

Ở ví dụ trên, MAX completed là 44 nhưng frontier next là 42. Một trường MAX không biểu diễn được phần thiếu.

Nếu sau đó 45 cũng hoàn tất, current state có thể đã là A v3 130000, B CANCELLED v2, C 50000, tổng 180000. Với ảnh đầy đủ và version guard, projection đó có thể đúng trong khi record 42 vẫn pending theo hợp đồng xử lý đầy đủ.

Vì vậy, tổng tiền khớp chưa tự chứng minh mọi record đã được kiểm tra và xử lý. Không dùng phép đối soát một chỉ tiêu để thay evidence của phạm vi tiến độ.

### 8.4. Lag theo committed offset có thể gồm công việc đã làm

Nếu head next là 46 và committed next là 42, khoảng transport cần tiếp tục có bốn record 42–45 trong giao thức giả. Một số record trong đó có thể đã áp nhưng chưa được commit vì 42 chặn frontier.

Số đo này khác số record thực sự chưa tính toán xong. Dashboard nên phân biệt committed lag, in-flight, completed-but-uncommitted và pending theo khả năng quan sát.

Không cộng các số đó tùy ý: chúng có thể là những tập chồng nhau của cùng phạm vi record.

### 8.5. Nhiều partition cần nhiều frontier

P0 và P1 có namespace riêng, nên quản lý frontier và ownership riêng theo scope thích hợp. Một partition hoàn tất không tự cho phép đẩy checkpoint partition khác.

Một sản phẩm kết hợp nhiều partition cần cutoff/vector hoặc điều kiện đầy đủ tương ứng. Không tạo một scalar bằng MAX offset rồi dùng làm cờ hoàn tất toàn topic.

## 9. Commit đồng bộ, bất đồng bộ và tự động

### 9.1. Commit đồng bộ

Một lời gọi đồng bộ có thể chờ kết quả xác nhận theo API. Nó giúp ứng dụng biết yêu cầu commit đã được chấp nhận hay báo lỗi ở ranh giới đó, nhưng có thể thêm thời gian chờ.

Thành công của commit tiến độ không tự xác nhận lại sink. Lỗi/timeout cũng cần được diễn giải theo semantics API, không gộp thành “chắc chắn chưa commit”.

Nếu commit đồng bộ mỗi record, overhead có thể lớn. Nếu commit theo batch hoặc khoảng thời gian, replay window có thể lớn hơn. Cần chọn từ mục tiêu và năng lực thực tế.

### 9.2. Commit bất đồng bộ

Commit bất đồng bộ cho phép tiếp tục công việc trong lúc chờ kết quả. Ứng dụng cần biết đề xuất nào đang bay, đề xuất nào thành công và callback thuộc owner/generation nào.

Không cập nhật metric `committed_next` ngay khi gửi yêu cầu. Có thể giữ `desired_frontier`, `commit_in_flight` và `confirmed_committed` riêng theo cơ chế phù hợp.

Khi callback báo lỗi, không retry mù một snapshot cũ nếu frontier mới đã tiến hoặc ownership đã đổi.

### 9.3. Yêu cầu cũ có thể làm tiến độ sai nếu không được kiểm soát

Xét lịch giả định:

```text
C1 đề xuất next = 43
Sau đó C2 đề xuất next = 46
C2 được xác nhận thành công
C1 thất bại hoặc phản hồi muộn; code retry lại snapshot next = 43
```

Nếu giao thức/client/coordinator không chặn cập nhật cũ, retry 43 có thể làm tiến độ lùi hoặc gây hành vi không mong muốn. Không khẳng định mọi broker đều cho phép lịch đó; đây là rủi ro thiết kế cần kiểm chứng.

Các hướng có thể cân nhắc gồm tuần tự hóa commit đang bay, dùng cơ chế order/generation/revision được hỗ trợ, hoặc khi retry phải đọc trạng thái hiện tại và chỉ đề xuất frontier phù hợp với owner còn hợp lệ.

Một biến local `max_offset` không đủ bảo vệ khi nhiều worker, callback và hệ thống quản lý group cùng tham gia. Cần đúng ranh giới phối hợp thực tế.

### 9.4. Tự động không có một nghĩa duy nhất

Một client có thể tự commit theo nhịp dựa trên vị trí đã giao; một engine có thể tự quản lý checkpoint dựa trên giao thức hoàn tất của nó. Phải biết cơ chế đang dùng bảo vệ điều gì.

Nếu ứng dụng nhận batch rồi đẩy task async và tiếp tục gọi client trong khi sink chưa xong, một cơ chế commit theo vị trí giao có thể vượt hiệu ứng bền vững nếu không được phối hợp.

Không kết luận mọi auto-commit đều sai hoặc mọi engine-managed checkpoint đều đủ cho mọi side effect. Đọc semantics của chế độ thực tế và đối chiếu với ranh giới hoàn tất cần có.

## 10. Tần suất commit và phạm vi replay

### 10.1. Commit ít hơn giảm overhead nhưng tăng khoảng chưa xác nhận

Giả sử xử lý đều r record/giây, commit thành công đều mỗi T giây và bỏ qua độ trễ commit trong một mô hình lý tưởng. Phạm vi record đã làm từ commit gần nhất có thể ở cỡ r × T.

Ví dụ r = 2000 record/giây, T = 5 giây thì có thể có khoảng 10000 record đã xử lý từ mốc xác nhận gần nhất. Khi chết, một phần hoặc toàn bộ phạm vi đó có thể được giao lại theo thiết kế.

Đây không phải upper bound cho mọi triển khai: commit có thể thất bại nhiều lần, request còn bay, tốc độ có thể thay đổi và in-flight còn chưa hoàn tất. Cần giới hạn/quan sát phần chưa xác nhận, không chỉ một timer.

### 10.2. Mô hình overhead độc lập

Xét một ví dụ khác, không phải số đo broker:

```text
Xử lý và ghi bền vững mỗi record tốn 0,0005 giây
Mỗi commit tiến độ đồng bộ tốn thêm 0,01 giây
Một worker nối tiếp, không chồng công việc và không có giới hạn khác
Commit sau mỗi n record đã hoàn tất
```

Năng lực lý tưởng:

```text
n / (n × 0,0005 + 0,01)
```

| n | Năng lực theo mô hình |
|---:|---:|
| 1 | khoảng 95,24 record/giây |
| 100 | khoảng 1666,67 record/giây |
| 1000 | khoảng 1960,78 record/giây |

Batch commit giúp giảm overhead trên mỗi record, nhưng không chứng minh n = 1000 luôn tốt nhất. Replay, latency xác nhận, lỗi, shutdown và giới hạn membership/state phải được tính cùng.

### 10.3. Commit theo count, time hoặc kết hợp

Count threshold phản ứng theo lượng công việc, nhưng tải thấp có thể chờ lâu nếu không có timer. Time threshold tạo nhịp, nhưng số record giữa hai commit có thể tăng mạnh khi tải burst.

Có thể kết hợp ngưỡng record/byte, thời gian và giới hạn in-flight phù hợp. Các ngưỡng cần gắn với chi phí commit, replay budget, khả năng idempotency và mục tiêu phục hồi, không chọn bằng một số mặc định không có căn cứ.

Nếu commit thất bại kéo dài, tiếp tục xử lý vô hạn có thể làm phạm vi replay/state quá lớn. Cần chính sách giảm tốc/tạm dừng hoặc giữ evidence đủ theo thiết kế.

## 11. Rebalance, ownership và shutdown

### 11.1. Partition chuyển owner không tự chuyển mọi request sink

Khi consumer mất partition, một task cũ vẫn có thể đang xử lý hoặc request ghi đang bay. Worker mới có thể bắt đầu từ committed checkpoint trong khi worker cũ chưa biết kết quả cuối.

Dùng drain/cancellation, generation/lease, fencing, idempotency hoặc giao thức commit được hỗ trợ để kiểm soát. Lease hết hạn ở bộ điều phối không tự cản một request SQL/API ngoài nếu đích không kiểm tra điều kiện đó.

Chỉ commit trong phạm vi ownership mà giao thức còn cho phép. Callback của assignment cũ không được tùy tiện cập nhật tiến độ của assignment mới.

### 11.2. Khi nhận thông báo thu hồi phạm vi

Một quy trình logic có thể là:

```text
Dừng cấp công việc mới cho phạm vi bị thu hồi
Đánh dấu ownership đang chuyển, theo giao thức nền tảng
Xác định task nào có kết quả đã biết và frontier an toàn
Drain/hủy theo thời hạn và cơ chế được hỗ trợ
Commit/chuyển state chỉ nếu giao thức và ownership cho phép
Giữ record chưa rõ để đường replay/xác minh xử lý an toàn
```

Không cố commit mọi record đã fetch chỉ để “bàn giao sạch”. Record chưa có hiệu ứng bền vững không trở nên hoàn tất vì worker cần dừng.

### 11.3. Batch dài phải khớp yêu cầu liveness

Nền tảng/client có thể có yêu cầu heartbeat, poll hoặc thời hạn sở hữu riêng. Xử lý batch quá lâu, chặn luồng điều khiển hoặc không phục vụ liveness đúng cách có thể làm ownership bị thay.

Cần kiến trúc và cấu hình theo đúng client/engine, không kéo dài timer tùy ý rồi coi mọi vấn đề rebalance đã được sửa. Backpressure, queue và giới hạn in-flight giúp giữ phần đang bay có thể quản lý được.

### 11.4. Shutdown có giới hạn thời gian

Khi dừng chủ động, ngừng fetch mới, chờ/xử lý phần đang bay trong thời hạn và commit frontier đã xác nhận theo cơ chế phù hợp. Nếu không đủ thời gian, chấp nhận replay phần chưa xác nhận thay vì commit vượt evidence.

Ghi snapshot tiến độ, task chưa rõ và nguyên nhân dừng đủ để điều tra. Sau restart, xác minh đúng scope/checkpoint và đường replay, không chỉ kiểm tra process đã RUNNING.

## 12. Commit lỗi và kết quả chưa rõ

### 12.1. Phân loại lỗi trước khi phản ứng

Một lỗi có thể do network tạm thời, quyền, coordinator/group state, ownership đã đổi, checkpoint không hợp lệ hoặc serialization/configuration. Không dùng cùng vòng retry vô hạn cho mọi loại.

Lỗi từ owner cũ có thể là tín hiệu cần dừng cập nhật phạm vi đó, không phải lý do ghi đè bằng một quyền hoặc cursor mới tự chọn.

### 12.2. Timeout không cho một kết luận nhị phân đơn giản

Commit request timeout có thể chưa được nhận, đã được chấp nhận hoặc còn chưa biết theo semantics giao thức. Cần dùng cơ chế đọc/xác nhận authoritative phù hợp cùng danh tính group/partition/generation.

Đồng thời kiểm tra trạng thái sink khi hiệu ứng cũng chưa rõ. Không chọn một số offset mới chỉ để làm hai dashboard giống nhau.

Nếu không xác định được an toàn, giữ trạng thái chưa rõ và điều tra theo runbook. Không đánh dấu record thành công để vượt qua lỗi quan sát.

### 12.3. Retry phải dùng trạng thái còn hợp lệ

Trước retry, kiểm tra owner, frontier hiện tại, đề xuất commit mới nhất và kết quả đã xác nhận. Snapshot cũ không tự còn đúng khi phản hồi trở lại.

Không retry một next_offset thấp hơn chỉ vì nó thuộc callback thất bại trước đó nếu trạng thái mới đã tiến theo một giao thức hợp lệ. Cũng không tự nhảy lên cao hơn phần đã hoàn tất để tránh replay.
## 13. Reset offset và phục hồi có chủ đích

### 13.1. Reset là thay phạm vi xử lý tiếp theo

Lùi offset có thể giao lại dữ liệu; tiến offset có thể bỏ qua dữ liệu đối với consumer. Cả hai đều là thay đổi semantics, không chỉ là thao tác làm hết lỗi client.

Trước reset cần biết nguồn sự thật của cursor, phạm vi topic/partition/group, ownership, trạng thái sink và dữ liệu còn retained/raw. Nếu engine quản lý checkpoint riêng, reset broker offset đơn lẻ có thể không tác động như dự kiến hoặc làm các state không tương thích.

Không dùng earliest/latest như hai nút thử ngẫu nhiên. Earliest hiện còn giữ chưa chắc là đầu toàn bộ lịch sử; latest có thể bỏ toàn bộ phần chưa xử lý.

### 13.2. Lùi về trước cần chịu được replay cũ

Trong bộ dữ liệu, nếu đích đã ở sau E45 rồi đọc lại 40–45, current state cần vẫn là A v3 130000, B CANCELLED v2 và C v1 50000, tổng 180000.

Nếu ledger/dedup hết hạn hoặc tombstone/version của B đã mất, replay cũ có thể tạo duplicate hoặc làm B sống lại. Chính sách replay cần khớp retention của dữ liệu và state chống lặp.

Audit hoặc side effect ngoài bảng cũng phải được bảo vệ trong khoảng replay. Một bảng current đúng cuối không chứng minh mọi hiệu ứng đã được lặp an toàn.

### 13.3. Khi checkpoint cần một đoạn không còn đọc được

Xác minh vị trí đầu còn truy cập qua đường hỗ trợ và phần cần để tiếp tục. Một lỗi quyền/kết nối không tự là gap; ngược lại, record còn nằm ở đâu đó trên đĩa không tự nghĩa connector có thể đọc lại nó.

Nếu xác nhận thiếu log cần thiết, tìm raw, broker khác, backup/export có đủ phạm vi hoặc lập bootstrap phù hợp. Snapshot hiện tại có thể dựng lại current state nhưng không tự khôi phục mọi event lịch sử đã mất.

Không nhảy latest rồi công bố dữ liệu đầy đủ. Ghi gap, phần bị ảnh hưởng và giới hạn phục hồi theo quyết định của owner.

### 13.4. Restore sink nhưng cursor còn mới

Giả sử sink được đưa về trạng thái sau offset 41, tổng ACTIVE 300000, trong khi committed next vẫn 46. Đọc từ 46 sẽ không tự áp lại 42–45.

Cần một kế hoạch phối hợp snapshot đích, ledger, checkpoint, dữ liệu retained/raw và phạm vi replay. Cursor mới hơn không chứng minh sink restore đã chứa những hiệu ứng đó.

Một snapshot sink không đi cùng metadata idempotency cũng có thể tạo trạng thái khó phục hồi: ledger nói “đã làm” nhưng dữ liệu tương ứng đã bị restore về trước. Phải khôi phục các thành phần theo cùng phạm vi hoặc có phương án đối soát/repair rõ.

### 13.5. Hồ sơ reset/recovery cần đủ để giải thích

Có thể ghi các thông tin sau trong hệ thống vận hành phù hợp:

```text
Lý do và owner của thay đổi
Scope nguồn/topic/partition/group và generation cần thiết
Cursor trước, cursor mục tiêu và quy ước last/next/token
Snapshot/commit đích cùng trạng thái ledger liên quan
Phạm vi dữ liệu sẽ replay hoặc không còn phục hồi được
Cách ngăn writer đang hoạt động xung đột
Phiên bản code/schema/configuration
Kỳ vọng dữ liệu, đối soát và điều kiện công bố lại
```

Dùng công cụ/procedure được hỗ trợ. Không chỉnh file checkpoint hoặc serialization nội bộ chỉ vì một số trông giống offset trên dashboard.

## 14. Metric giúp phân biệt chậm, replay và mất tiến độ

### 14.1. Quan sát từng ranh giới

Tên metric dưới đây là minh họa, cần được định nghĩa theo nền tảng:

| Metric/trạng thái | Câu hỏi trả lời |
|---|---|
| source head đã quan sát, theo partition | Phạm vi đầu vào hiện biết tới đâu? |
| fetched position/in-flight | Đã giao cho ứng dụng bao nhiêu phần chưa hoàn tất? |
| durable raw frontier | Đường capture đã bảo vệ phạm vi nào? |
| applied frontier | Phần liên tục nào được xác nhận áp dụng? |
| desired commit frontier | Ứng dụng đang muốn commit mốc nào? |
| confirmed committed position | Nơi quản lý group đã xác nhận mốc nào? |
| completed-but-uncommitted | Có bao nhiêu công việc đã làm nhưng có thể phải replay? |
| oldest pending age | Record/phạm vi cũ nào đang chặn tiến độ? |
| commit latency/error/timeout | Commit có trở thành nút thắt hoặc chưa rõ kết quả không? |
| rebalance/ownership changes | Ai đang chịu trách nhiệm partition và thay đổi khi nào? |
| duplicate/conflict/redrive | Replay có giữ đúng identity và hiệu ứng không? |
| earliest available/retention headroom | Vị trí cần tiếp tục còn đường đọc lại không? |
| published scope/freshness | Tiến độ đã chuyển thành sản phẩm dùng được tới đâu? |
| metric sample age | Kết luận dựa trên dữ kiện mới đến mức nào? |

Không nhất thiết mọi nền tảng xuất sẵn tất cả các metric. Khi thiếu, cần định nghĩa cách thu thập hoặc giới hạn quan sát; không tự gán một giá trị an toàn.

### 14.2. Group lag không phải toàn bộ độ trễ sản phẩm

Group lag có thể gồm cả record chưa đọc, đang xử lý hoặc đã áp nhưng chưa commit. Nếu commit đại diện capture, lag bằng 0 vẫn có thể còn apply/publish backlog.

Đo độ mới sản phẩm bằng mốc nguồn và công bố có ý nghĩa. Không lấy hiệu offset làm giây, cũng không lấy tuổi event nghiệp vụ cuối làm lag khi nguồn không phát sinh dữ liệu.

### 14.3. Phân biệt replay hợp lệ với tiến độ lùi bất thường

Replay có chủ đích cần có run/scope/lý do và kỳ vọng. Một committed position lùi do callback cũ, reset ngoài quy trình hoặc ghi đè ownership là chuyện khác.

Ghi các sự kiện cấu hình, deployment, reset và restore cạnh biểu đồ. Một lag giảm về 0 sau khi chuyển latest cần được nhìn như thay phạm vi, không tự là catch-up thành công.

### 14.4. Dữ liệu đo cũ không phải offset bằng 0

Nếu exporter hoặc API quan sát lỗi, dashboard cần thể hiện sample age và trạng thái không biết. Không thay missing bằng committed 0 hoặc lag 0 rồi để automation tiếp tục quyết định như có số đo thật.

Giữ event ID chi tiết trong log/trace/raw có kiểm soát thay vì tạo một label metric cho mọi record. Nhãn topic/partition/group cũng cần quản lý số lượng và quyền truy cập phù hợp.

## 15. Runbook khi tiến độ bất thường

### 15.1. Xác định đúng danh tính và scope

Kiểm tra cluster/topic/partition/group, generation và cấu hình hiện tại. Xác nhận cursor đang đọc là broker commit, engine checkpoint hay cursor ứng dụng ở sink.

So sánh timestamp quan sát và sự kiện vận hành gần đó. Không điều chỉnh offset khi còn chưa biết ứng dụng thực sự dùng cursor nào để restart.

### 15.2. Đọc bức tranh tiến độ đầy đủ

Thu thập head, fetched, raw/applied frontier, committed position, task pending và ownership. Với nhiều partition, giữ vector và phạm vi chặn.

Nếu read tiến nhưng apply đứng, điều tra sink/record lỗi/tài nguyên. Nếu apply tiến mà commit đứng, xem commit protocol, lỗi coordinator/ownership, callback và ranh giới liên tục. Nếu committed tiến mà dữ liệu thiếu, xem commit sớm, capture/apply nhầm nghĩa hoặc restore không đồng bộ.

### 15.3. Xác minh hiệu ứng trước khi quyết định replay/advance

Tìm evidence sink theo event/entity/version/operation identity hoặc ledger được hỗ trợ. Một lỗi SELECT do quyền không chứng minh dữ liệu chưa tồn tại.

Nếu hiệu ứng đã có đúng nội dung, không tạo thêm bản sao rồi mới sửa tiến độ. Nếu chưa có, áp từ dữ liệu còn đủ theo đường chịu retry. Nếu chưa rõ, giữ trạng thái chưa rõ và điều tra, không tự commit vượt.

### 15.4. Bảo vệ retention và giới hạn phần đang bay

Khi commit lỗi hoặc pending kéo dài, kiểm tra record cần còn đọc được không, raw có đủ không và phần chưa xác nhận tăng tới đâu.

Giảm/tạm dừng cấp công việc trong giới hạn hỗ trợ nếu cần để giữ state/in-flight có thể quản lý. Backpressure chuyển phần chờ về upstream, nên còn phải theo dõi dung lượng/retention của nơi giữ đó.

Không dọn ledger/raw cần cho recovery chỉ vì offset đọc đã cao. Chính sách dọn phải biết ranh giới và mục đích giữ dữ liệu.

### 15.5. Phục hồi rồi đối soát theo cutoff

Chọn cutoff/vector cụ thể, áp/replay đúng phạm vi và xác minh key/version/delete hoặc trạng thái tương ứng. Với bộ chuẩn, kiểm tra A, B, C và tổng 180000, không chỉ kiểm tra consumer lag bằng 0.

Đồng thời xác minh mọi record bắt buộc đã được xử lý theo hợp đồng; current state khớp không tự xóa pending E42 trong ví dụ song song.

Kiểm tra mô hình downstream và công bố phiên bản đủ. Lưu kết quả phục hồi, giới hạn còn lại và thay đổi cần đưa vào runbook.

## 16. Phối hợp Spark, dbt, lakehouse và DataOps

### 16.1. Spark và checkpoint do engine quản lý

Một engine như Spark có thể quản lý offsets, state và commit metadata trong checkpoint theo connector/chế độ xử lý. Cần xác minh source cursor, engine progress và sink result liên hệ thế nào trong cấu hình thực tế.

Không giả một broker group offset quan sát được là toàn bộ nguồn sự thật của engine. Cũng không gán mọi bảo đảm của engine cho một API ngoài được gọi trong task.

Khi thay nguồn, schema, key hoặc cấu hình state, kiểm tra checkpoint có tương thích không và procedure được hỗ trợ là gì. Đừng sao chép một số offset vào file engine rồi coi reset đã đúng.

### 16.2. Lakehouse và bằng chứng commit đích

Ghi qua engine/giao thức bảng/catalog tương thích. Nếu có operation/transaction metadata hỗ trợ xác minh commit sau timeout, cần hiểu phạm vi và thời hạn giữ bằng chứng đó.

Với bảng current, giữ entity key, version và delete/cancel state theo hợp đồng để replay cũ không ghi đè. Với audit, giữ event key và conflict handling. Snapshot mới nhất của một bảng không tự tạo transaction nhiều bảng hoặc đầy đủ lịch sử nguồn.

Đối với nhiều writer, cần quyền sở hữu phạm vi và commit coordination. Checkpoint riêng của từng job không tự ngăn hai job áp cùng một record vào đích.

### 16.3. dbt dùng phạm vi đã tiếp nhận/áp theo hợp đồng

Các mô hình dbt cần biết input đại diện event history, current state hay aggregate revision. Offset capture đã tiến chưa tự nghĩa input business đã đủ.

Một incremental model cần nhận correction/redrive ở phạm vi cũ, không chỉ các record có timestamp nghiệp vụ mới hơn lần chạy trước. Giữ metadata phạm vi/commit giúp chọn lại phần thay đổi đúng.

Khi consumer replay nhưng current state không đổi, downstream có thể không cần tạo thêm hiệu ứng. Khi replay chạy quy tắc mới, output version và phạm vi công bố cần được quản lý riêng với event ID gốc.

### 16.4. DataOps giữ lịch sử quyết định về state

Quản lý owner, group/checkpoint identity, commit policy, giới hạn in-flight, retention và kế hoạch phục hồi. Reset, restore, chuyển group và đổi source scope cần có dấu vết.

Lineage nối output với event/raw/source positions và phiên bản biến đổi. Khi một commit frontier nhảy lên hoặc lùi, có thể giải thích do xử lý đủ, replay có chủ đích hay thay cấu hình.

Automation có thể thu thập evidence và thực hiện điều chỉnh trong phạm vi đã được phép. Không dùng một quy tắc “lag cao” tự commit latest hoặc bỏ record bắt buộc để làm dashboard xanh.

## 17. Bộ tình huống nghiệm thu

Các ca sau là kế hoạch kiểm tra, không phải kết quả đã chạy. Dùng môi trường và dữ liệu thử có phạm vi rõ, với trạng thái đầu, điểm dừng, kỳ vọng và cách đối soát.

| Ca độc lập | Điều cần chứng minh |
|---|---|
| Dừng sau fetch, trước hiệu ứng | Chưa commit vượt dữ liệu không có đường phục hồi |
| Raw đủ nhưng apply chưa chạy | Capture/apply frontier được phân biệt, có thể replay từ raw |
| Sink commit, group checkpoint cũ | Record giao lại không tạo thêm hiệu ứng ngoài hợp đồng |
| Timeout sink commit | Không tự coi chưa ghi; có đường xác minh/áp lại an toàn |
| Hoàn tất 40, 41, 43, 44 nhưng 42 pending | Frontier next không vượt 42 |
| E45 xong làm tổng current khớp nhưng E42 pending | Không lấy tổng khớp thay bằng chứng đủ mọi record |
| Callback commit cũ tới sau trạng thái mới | Không làm tiến độ lùi/ghi đè ngoài semantics được chọn |
| Commit timeout/lỗi ownership | Retry đúng trạng thái, không dùng snapshot/owner hết hiệu lực |
| Rebalance khi request sink đang bay | Writer cũ/mới không tạo conflict ngoài hợp đồng |
| Shutdown hết thời gian drain | Chỉ commit phần đã xác nhận; phần còn lại được replay an toàn |
| Record lỗi bắt buộc | Pending không bị che bởi quarantine hoặc MAX offset |
| Restore sink nhưng checkpoint mới | Kế hoạch recovery khôi phục phần dữ liệu bị thiếu |
| Offset cần đã hết retention | Phát hiện gap và chuyển recovery, không tự nhảy latest |
| Metric cũ/counter reset | Không diễn tả missing thành lag 0 hoặc tiến độ hợp lệ |

Với bộ chuẩn, sau replay hợp lệ của 40–45, current state cuối vẫn có ba entity, hai đơn ACTIVE, tổng 180000 VND và source version đúng. Audit chuẩn hóa vẫn có sáu event logic duy nhất; raw deliveries có thể tăng theo retry.

Kiểm thử hữu hạn xác nhận tích hợp và cấu hình đã thử. Nó không thay bảo đảm của broker/engine/sink hoặc chứng minh mọi lịch concurrency đều an toàn.

## 18. Bài tập tự kiểm tra

### Bài 1: Last và next

Đã hoàn tất record 40 và 41 theo thứ tự, chưa hoàn tất 42. Last completed và next offset theo quy ước của bài là gì?

Nếu topic P1 cũng có offset 42, có được dùng checkpoint của P0 cho P1 không? Vì sao không tự cộng 1 với mọi loại token thực tế?

### Bài 2: Commit sớm

Consumer fetch 40–42, commit next = 43 rồi chết trước khi áp sink và chưa có raw bền vững. Khi restart từ 43, những record nào bị bỏ qua ở đường tiếp tục mặc định?

Tại cutoff sau record 42, tổng ACTIVE đúng của bộ là bao nhiêu? Việc record vẫn còn ở broker có tự làm chúng được đọc lại không?

### Bài 3: Commit muộn

Sink đã áp đủ 40–42, committed next vẫn 40 rồi tiến trình chết. Những record nào có thể được giao lại và tổng current đúng sau replay là gì?

Nếu tiếp tục tới 45 rồi E41 v1 phát lại, B có được trở lại ACTIVE không? Current state không đổi có đủ chứng minh mọi thông báo ngoài hệ thống không bị gửi lặp không?

### Bài 4: Frontier song song

Trạng thái hoàn tất là 40, 41, 43, 44; 42 pending; 45 đang chạy. Frontier next an toàn là gì? Vì sao MAX completed 44 không đủ?

Nếu 45 hoàn tất và current state đã có tổng 180000, có được commit next = 46 trong khi 42 vẫn chưa xử lý theo hợp đồng không?

### Bài 5: Commit bất đồng bộ

C1 đề xuất next 43, C2 đề xuất next 46, C2 thành công rồi callback C1 thất bại về muộn. Code retry nguyên snapshot 43 mà không kiểm tra owner hoặc frontier hiện tại.

Rủi ro là gì nếu giao thức không chặn cập nhật cũ? Cần quản lý các trạng thái nào để retry đúng? Vì sao gửi yêu cầu không bằng đã xác nhận commit?

### Bài 6: Tần suất commit

Trong mô hình đều 2000 record/giây và commit thành công mỗi 5 giây, phạm vi record đã xử lý từ commit gần nhất ở cỡ bao nhiêu? Vì sao không dùng đó như upper bound cho mọi sự cố?

Trong mô hình overhead độc lập, n = 1000, xử lý mỗi record 0,0005 giây và commit thêm 0,01 giây, năng lực lý tưởng là bao nhiêu?

### Bài 7: Restore và công bố

Sink restore về sau offset 41 nhưng committed next vẫn 46. Nếu đọc từ 46, phần nào không tự được khôi phục?

Cần phối hợp các thành phần nào trước replay/reset? Nếu broker lag về 0 nhưng một model downstream còn chờ correction, sản phẩm đã đủ điều kiện READY chưa?

## 19. Gợi ý tự đối chiếu

**Bài 1:** Last completed = 41, next = 42. P1 có namespace riêng nên không dùng checkpoint P0 thay thế. Offset liên tiếp chỉ là giả định giao thức của bài; token thực tế cần serialization và phép chuyển vị trí do nền tảng định nghĩa, không mặc định là số nguyên có thể cộng.

**Bài 2:** Record 40, 41, 42 không tự được giao lại nếu consumer tiếp tục từ 43. Cutoff sau 42 cần A ACTIVE v2 120000 và B ACTIVE v1 200000, tổng 320000 VND. Còn record ở broker chỉ tạo khả năng replay có chủ đích trong phạm vi retained, không tự thay cursor đã commit.

**Bài 3:** 40–42 có thể giao lại. Tổng current vẫn phải 320000, không append thêm đơn hoặc hạ version. Sau 45, B vẫn CANCELLED v2 dù E41 v1 phát lại; final ACTIVE vẫn A 130000 và C 50000. Current state không đổi chưa chứng minh side effect ngoài bảng không lặp; cần bảo vệ riêng.

**Bài 4:** Frontier next là 42 vì record bắt buộc ở 42 chưa hoàn tất. MAX 44 bỏ qua khoảng thiếu. Nếu 45 xong, projection current có thể đúng nhờ ảnh đầy đủ/version, nhưng hợp đồng xử lý đủ record vẫn còn E42 pending. Không commit 46 chỉ từ tổng khớp; phải xử lý/giải quyết record đó theo hợp đồng rồi mới tiến frontier.

**Bài 5:** Snapshot 43 có thể làm tiến độ lùi hoặc xung đột nếu cơ chế không chặn. Cần phân biệt desired frontier, request đang bay, confirmed committed và ownership/generation, dùng cơ chế tuần tự/order/revision được hỗ trợ. Một request có thể lỗi, timeout hoặc còn chưa rõ nên gửi đi không phải bằng chứng nơi quản lý group đã chấp nhận.

**Bài 6:** Phạm vi ở cỡ `2000 × 5 = 10000 record` trong mô hình lý tưởng. Commit thất bại nhiều lần, tốc độ burst, in-flight và request latency có thể làm khác. Với n = 1000, năng lực mô hình là `1000 / (0,5 + 0,01) ≈ 1960,78 record/giây`; không phải benchmark hoặc khuyến nghị batch mặc định.

**Bài 7:** Record 42–45 đã bị mất hiệu ứng ở sink sau restore sẽ không tự xuất hiện nếu chỉ đọc từ 46. Cần snapshot đích, ledger/idempotency/delete-version state, cursor có thẩm quyền, dữ liệu retained/raw, ownership và phạm vi replay/cutoff tương thích. Lag 0 chưa đủ READY nếu downstream còn chờ correction hoặc điều kiện công bố chưa đạt.

## 20. Ghi nhớ

Offset đã đọc, hiệu ứng đã áp và tiến độ đã commit là những khẳng định khác nhau. Commit chỉ được tiến khi ranh giới mà nó đại diện đã có bằng chứng và đường phục hồi tương ứng.

Thiết kế cho replay sau sink commit, giữ frontier liên tục khi xử lý song song và quản lý callback/ownership theo giao thức thật. Tần suất commit, shutdown, reset và restore đều phải nối với dữ liệu đích cùng điều kiện công bố, không chỉ với một con số trên broker.