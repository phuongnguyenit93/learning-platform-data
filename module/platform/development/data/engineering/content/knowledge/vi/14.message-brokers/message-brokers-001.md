# Mô hình hóa topic, partition, key và nhóm consumer

Một broker giúp producer và consumer trao đổi thông điệp mà không phải cùng hoạt động ở một nhịp. Nhưng đặt mọi dữ liệu vào một topic rồi tăng số consumer chưa chắc tạo được luồng đúng và mở rộng được. Topic xác định một phạm vi hợp đồng; partition tạo miền phân phối và thứ tự; key quyết định những dữ liệu nào được gom cùng tuyến; nhóm consumer xác định cách chia việc và giữ tiến độ.

Bài này dùng mô hình log có partition và consumer group để thiết kế tuyến sự kiện vào warehouse/lakehouse. Các quyết định đó sẽ ảnh hưởng tiếp nhận raw, xử lý streaming bằng Spark, mô hình dbt, đối soát và vận hành DataOps.

Không phải mọi message broker đều có cùng mô hình topic, queue, subscription hoặc nhóm consumer. Những quy tắc dưới đây được nêu theo mô hình học tập cụ thể; khi triển khai phải ánh xạ sang bảo đảm, cấu hình và giao thức của nền tảng thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Xác định ranh giới topic từ ý nghĩa dữ liệu và nhu cầu vận hành.
- Phân biệt topic, partition, routing key, event ID và consumer group.
- Thiết kế key để giữ cùng thực thể trong một miền định tuyến phù hợp.
- Giải thích phạm vi thứ tự và mức song song mà partition cung cấp.
- Lập mô hình tiến độ riêng của từng nhóm, kể cả retry và rebalance.
- Ước lượng nút thắt, phát hiện key skew và thiết kế tiêu chí nghiệm thu trước khi mở luồng.

Tên topic, phép ánh xạ key, offset và số liệu trong bài là giả định minh họa. Chúng không phải cấu hình mặc định hay kết quả benchmark của một sản phẩm cụ thể.

## 2. Mô hình broker đang được sử dụng

### 2.1. Topic là phạm vi log logic

Trong mô hình này, topic là một tên/phạm vi chứa các record theo hợp đồng được công bố. Topic được chia thành nhiều partition; mỗi record được ghi vào đúng một partition của topic.

Topic không tự là một bảng quan hệ, một schema duy nhất cho mọi thời kỳ hoặc một transaction nhiều thực thể. Cần định nghĩa event type, schema, key, retention, quyền truy cập và mục tiêu sử dụng.

### 2.2. Partition là miền thứ tự và phân phối

Mỗi partition có một chuỗi record được broker sắp theo thứ tự ghi của partition đó, cùng vị trí cục bộ theo giao thức. Không giả định có thứ tự toàn cục giữa các partition.

Producer có thể định tuyến theo key hoặc một quy tắc khác được hỗ trợ. Trong bài, cùng key và cùng cấu hình định tuyến được đưa tới cùng partition.

Thứ tự broker ghi không tự là thứ tự nghiệp vụ theo occurred time hoặc entity version. Nếu producer phát version 3 trước version 2, key giống nhau không tự sửa thứ tự phát sai đó.

### 2.3. Consumer group chia việc trong một phạm vi tiến độ

Trong mô hình học tập, các consumer cùng group chia các partition đã đăng ký. Ở trạng thái assignment bình thường, mỗi partition có một consumer active owner trong group. Một consumer có thể sở hữu nhiều partition.

Các group khác nhau có assignment và tiến độ riêng. Một group dựng bảng hiện hành, một group lưu lịch sử và một group phân tích có thể đọc cùng topic nhưng hoàn tất ở những thời điểm khác nhau.

Một record không bị “chia mất” giữa các group chỉ vì group khác đã đọc, nếu nó còn trong retention và group có quyền/phạm vi đọc tương ứng. Nhưng trong cùng group, các thành viên chia việc; không giả định mọi thành viên đều nhận toàn bộ record.

### 2.4. Sơ đồ logic

```text
Producer sự kiện đơn hàng
          |
          v
Topic orders.events.v1
  P0 | P1 | P2 | P3
     |             |
     +-------------+-------------------+
     |                                 |
     v                                 v
Group order_state                 Group event_audit
  Worker W1, W2                     Worker A1, A2
  Tiến độ riêng                     Tiến độ riêng
     |                                 |
     v                                 v
Bảng trạng thái hiện hành          Lịch sử event chuẩn hóa
```

Sơ đồ biểu diễn các subscription logic, không khẳng định broker phải tạo hai bản payload vật lý riêng chỉ vì có hai group.

## 3. Chọn ranh giới topic từ hợp đồng dữ liệu

### 3.1. Bắt đầu từ miền nghiệp vụ và loại dữ liệu

Một topic có thể chứa các sự kiện vòng đời đơn hàng với envelope chung và các event type được định nghĩa: tạo, điều chỉnh, hủy. Một topic khác có thể phục vụ lệnh yêu cầu thực hiện hành động hoặc CDC kỹ thuật từ một nguồn.

Không trộn command “hãy hủy đơn” với event “đơn đã hủy” mà không có cách phân biệt nghĩa. Cũng không coi mọi record CDC là sự kiện nghiệp vụ đã được chuẩn hóa chỉ vì cùng có order_id.

Tên topic cần có quy ước môi trường/miền/mục đích theo tổ chức. Tên rõ giúp định hướng nhưng không thay tài liệu hợp đồng.

### 3.2. Những lý do có thể tách topic

| Khác biệt | Vì sao cần xem xét tách hoặc thiết kế phạm vi riêng |
|---|---|
| Ý nghĩa và chủ sở hữu | Chu kỳ thay đổi và trách nhiệm hỗ trợ khác nhau |
| Quyền truy cập | Consumer không nên phải nhận dữ liệu ngoài phạm vi được phép |
| Retention/replay | Lịch sử cần giữ và mục tiêu phục hồi khác nhau |
| Tải/kích thước thông điệp | Workload lớn có thể ảnh hưởng nhóm nhỏ hoặc mục tiêu độ trễ |
| Hợp đồng/schema | Reader cần biết loại dữ liệu và kế hoạch tiến hóa |
| Mục tiêu vận hành | Độ mới, khả năng gián đoạn và ngân sách tài nguyên khác nhau |

Không phải mỗi khác biệt đều bắt buộc sinh topic mới; nền tảng có thể có cơ chế phân quyền/định tuyến khác. Quyết định cần dựa trên khả năng thực tế và chi phí quản lý.

### 3.3. Tránh tạo topic theo mọi thực thể một cách máy móc

Một topic cho mỗi customer hoặc order có thể làm số topic, metadata, quyền và quy trình vận hành tăng rất lớn. Nếu chỉ cần giữ cùng thực thể trong một tuyến, key và partition có thể là công cụ phù hợp hơn.

Ngược lại, gom toàn tổ chức vào một topic khổng lồ chỉ để giảm số tên có thể trộn quyền, retention và semantics. Ranh giới tốt là ranh giới có thể giải thích, vận hành và phát triển được.

### 3.4. Version topic và version schema

`orders.events.v1` là tên minh họa cho một phiên bản hợp đồng topic. `schema_version` trong từng event có thể diễn tả cấu trúc/ý nghĩa payload cụ thể.

Không bắt buộc mọi field optional mới đều tạo topic mới. Nhưng thay đổi phá hợp đồng, thay key, đổi đơn vị hoặc đổi nghĩa có thể cần kế hoạch cutover/version phù hợp. Phải biết consumer cũ/mới đọc gì và tiến độ được chuyển ra sao.

## 4. Các loại key phải được phân biệt

### 4.1. Event key cho danh tính

Event ID nhận diện một sự kiện logic qua retry/replay. Ví dụ `(source_system, event_id)` là khóa duy nhất trong hợp đồng của bài.

Hai sự kiện khác nhau của cùng đơn hàng có event ID khác nhau. Retry cùng sự kiện giữ ID và nội dung logic theo hợp đồng, dù delivery metadata hoặc offset có thể khác.

Broker position nhận diện một vị trí transport, không tự thay danh tính event nghiệp vụ. Cùng event logic có thể xuất hiện ở nhiều vị trí nếu producer gửi lại theo cơ chế không loại lặp hoặc dữ liệu được replay sang topic khác.

### 4.2. Entity key cho đối tượng nghiệp vụ

Entity key của đơn hàng có thể là:

```text
(source_system, tenant_id, entity_type, entity_id)
```

Nếu chỉ dùng O100 nhưng nhiều tenant cùng có O100, consumer có thể trộn hai thực thể. Không suy mã đơn hàng duy nhất toàn hệ thống khi nguồn chỉ bảo đảm trong tenant.

### 4.3. Routing key cho mục tiêu định tuyến

Nếu cần gom vòng đời một đơn hàng, routing key có thể dựa trên entity key đó. Nếu chọn customer key, nhiều đơn hàng cùng khách sẽ được gom cùng tuyến, có lợi hoặc bất lợi tùy yêu cầu.

Không dùng event ID ngẫu nhiên làm routing key rồi kỳ vọng mọi version của cùng đơn đi cùng partition. Một ID mới mỗi sự kiện có thể phân tán vòng đời thực thể.

Key định tuyến cũng không phải khóa join cho mọi downstream. Mô hình theo customer, order và product có thể cần repartition hoặc cách quản lý state khác nhau.

### 4.4. Serialization là một phần của hợp đồng key

Ví dụ biểu diễn key ghép:

```json
["SHOP_A", "T01", "order", "O100"]
```

Producer phải thống nhất thứ tự thành phần, kiểu, encoding, escape và normalization. Ghép chuỗi không phân cách rõ có thể gây va chạm; thay chữ hoa/thường, bỏ số 0 đầu hoặc trim tùy ý có thể đổi danh tính.

Không đưa thông tin cá nhân không cần thiết vào key chỉ để dễ đọc log. Cần một mã phù hợp với mục tiêu định tuyến và phạm vi truy cập dữ liệu.

### 4.5. Null key cần chính sách rõ

Một số cơ chế có thể định tuyến record không key theo quy tắc riêng. Điều đó không tự phù hợp khi nghiệp vụ yêu cầu thứ tự theo thực thể.

Nếu entity key bắt buộc mà bị thiếu, giữ raw/bằng chứng và xử lý lỗi theo hợp đồng. Không gán key ngẫu nhiên để vượt kiểm tra rồi coi vòng đời thực thể đã được bảo vệ.

## 5. Phạm vi thứ tự và những điều partition không cung cấp

### 5.1. Thứ tự trong log khác thứ tự cuối cùng của hiệu ứng

Record ở offset trước được broker lưu trước record sau trong cùng partition theo mô hình. Nhưng consumer có thể đưa chúng vào task song song và commit sink ngược thứ tự nếu thiết kế không kiểm soát.

Nếu trạng thái thực thể có source version đáng tin cậy, predicate/version có thể giúp ngăn bản cũ ghi đè bản mới. Nếu phép xử lý là delta có phụ thuộc trước-sau, cần cơ chế mạnh hơn để giữ đúng thứ tự áp dụng.

### 5.2. Không có một offset chung cho mọi partition

Offset 2 của P0 không tự cũ hay mới hơn offset 1 của P3 theo trục toàn topic. Mỗi vị trí có namespace riêng.

Tiến độ thường phải được biểu diễn bằng vector theo topic/partition cùng danh tính/generation cần thiết. Lấy MAX các offset rồi nói cả topic đã tới đó có thể che partition chậm.

### 5.3. Một transaction nhiều key cần thiết kế riêng

Nếu giao dịch nguồn chạm hai đơn hàng được đưa sang hai partition, thứ tự từng partition không tự tạo atomicity của giao dịch ở sink hoặc báo cáo.

Có thể cần metadata giao dịch, staging/công bố phiên bản hoặc một cơ chế commit tương ứng. Không gọi partitioning là atomic replication cho nhiều bảng/thực thể nếu chưa có bảo đảm đó.

### 5.4. Nhiều producer cần nguồn thẩm quyền rõ

Hai producer cùng phát thay đổi một order có thể không thống nhất thứ tự dù key giống nhau. Cần biết ai cấp version, cách phát theo lịch sử nguồn và cách giải quyết xung đột.

Timestamp và thứ tự nhận không tự thay quyền quyết định đó. Một bản có effective time cũ hơn vẫn có thể là điều chỉnh mới nhất được nguồn xác nhận.
## 6. Tình huống bốn partition và mười hai event

### 6.1. Hợp đồng dữ liệu giả định

Có một nguồn SHOP_A, tenant T01 và bốn đơn hàng O100–O103. Topic minh họa là `orders.events.v1`, có P0, P1, P2, P3.

Trong riêng tình huống này, quy tắc định tuyến lấy phần số của mã đơn chia dư cho 4. Vì thế O100 vào P0, O101 vào P1, O102 vào P2, O103 vào P3. Đây là quy tắc giả để tính bằng tay, không phải hàm hash của một broker thật.

Mỗi event có event ID duy nhất, entity version tăng theo đơn hàng và ảnh after đủ status, amount, currency cho projection hiện hành. Amount là VND nguyên. CANCELLED nghĩa đơn không được tính trong tổng giá trị đơn ACTIVE; không được diễn giải là đã hoàn tiền.

Không có giao dịch nguyên tử liên đơn hàng, retry, schema change hoặc nhiều currency trong bộ chuẩn. Phạm vi cutoff được yêu cầu là cả mười hai event dưới đây.

### 6.2. Record theo partition

Offset 0, 1, 2 là các số liên tiếp được định nghĩa riêng trong giao thức giả của bộ dữ liệu. Không suy mọi broker/source đều có token hoặc phép tính như vậy.

| Partition | Offset | Event ID | Order | Version | Loại | Trạng thái sau | Amount, VND |
|---|---:|---|---|---:|---|---|---:|
| P0 | 0 | E1 | O100 | 1 | Created | ACTIVE | 100000 |
| P0 | 1 | E5 | O100 | 2 | Adjusted | ACTIVE | 120000 |
| P0 | 2 | E9 | O100 | 3 | Cancelled | CANCELLED | 120000 |
| P1 | 0 | E2 | O101 | 1 | Created | ACTIVE | 200000 |
| P1 | 1 | E6 | O101 | 2 | Adjusted | ACTIVE | 180000 |
| P1 | 2 | E10 | O101 | 3 | Adjusted | ACTIVE | 190000 |
| P2 | 0 | E3 | O102 | 1 | Created | ACTIVE | 50000 |
| P2 | 1 | E7 | O102 | 2 | Adjusted | ACTIVE | 70000 |
| P2 | 2 | E11 | O102 | 3 | Cancelled | CANCELLED | 70000 |
| P3 | 0 | E4 | O103 | 1 | Created | ACTIVE | 90000 |
| P3 | 1 | E8 | O103 | 2 | Adjusted | ACTIVE | 100000 |
| P3 | 2 | E12 | O103 | 3 | Adjusted | ACTIVE | 110000 |

E1, E2, E3, E4 có tên ID gợi thứ tự để tiện đọc, nhưng không khẳng định chúng có một thứ tự broker toàn cục. Consumer của P3 có thể hoàn tất E12 trước consumer P2 hoàn tất E7.

### 6.3. Kết quả đích cần có khi đủ cutoff

| Order | Version cuối | Status | Amount, VND | Có tính vào tổng ACTIVE? |
|---|---:|---|---:|---|
| O100 | 3 | CANCELLED | 120000 | Không |
| O101 | 3 | ACTIVE | 190000 | Có |
| O102 | 3 | CANCELLED | 70000 | Không |
| O103 | 3 | ACTIVE | 110000 | Có |

Kết quả cuối có bốn entity state, hai đơn ACTIVE và tổng 300000 VND. Không cộng amount của mọi ảnh event thành tổng đơn hiện hành.

## 7. Mô hình hóa các consumer group độc lập

### 7.1. Hai mục đích, hai nhóm tiến độ

Group `order_state_v1` dựng current state. Hai worker có assignment minh họa:

```text
W1: P0, P1
W2: P2, P3
```

Group `event_audit_v1` dựng lịch sử event duy nhất, có ba worker:

```text
A1: P0, P1
A2: P2
A3: P3
```

Assignment thực tế do cơ chế nền tảng/cấu hình quyết định; bảng này chỉ nêu một cách phân chia hợp lệ trong mô hình.

Hai group có thể đọc cùng mười hai record với tiến độ khác nhau. W1 và W2 không phải hai bản sao đầy đủ của `order_state_v1`: mỗi worker chỉ nhận phần partition được giao theo mô hình chia việc.

### 7.2. Dùng cùng group cho hai ứng dụng khác nhau có thể chia mất dữ liệu

Nếu một ứng dụng dựng current state và một ứng dụng dựng audit cùng tham gia một group chia partition, mỗi ứng dụng có thể chỉ nhận một phần topic. Không đạt yêu cầu cả hai đều xử lý đầy đủ chỉ bằng việc đặt chung group ID.

Cần group/subscription độc lập khi mục đích là hai đường xử lý nhận cùng phạm vi dữ liệu. Việc cùng group hay khác group phải được quyết định từ semantics, không từ tên server hoặc số pod.

### 7.3. Đổi group ID tạo câu hỏi về điểm bắt đầu

Một group mới có thể chưa có checkpoint. Cần chọn điểm bắt đầu theo quy trình được hỗ trợ: phạm vi retained cần replay, cutoff cụ thể hoặc một cutover đã xác nhận.

Không đổi group ID để “xóa lag” rồi mặc định dữ liệu cũ đã được xử lý. Bắt đầu từ latest có thể bỏ toàn bộ phần trước đó đối với ứng dụng mới.

Cũng không tạo group ID mới mỗi lần deploy nếu mục tiêu là tiếp tục cùng lịch sử xử lý. Tên và vòng đời group phải được quản lý như một phần state của ứng dụng.

### 7.4. Group riêng không tự cô lập mọi tài nguyên

Hai group có checkpoint riêng nhưng có thể dùng chung broker, network, compute hoặc sink. Một backfill đọc nhanh có thể ảnh hưởng luồng live ngay cả khi không chạm checkpoint live.

Nếu hai group cùng ghi một bảng với cùng semantics, còn cần quyền sở hữu phạm vi, idempotency và quy tắc conflict. Group độc lập không tự ngăn duplicate hoặc ghi đè kết quả.

## 8. Biểu diễn tiến độ bằng vector partition

### 8.1. Quy ước next offset của tình huống

Trong phần này, checkpoint dùng `next_offset`: vị trí record tiếp theo cần xử lý. Nếu P0 có next_offset = 3 thì các offset 0, 1, 2 đã hoàn tất theo ranh giới của group.

Đây là quy ước của bài. Nền tảng khác có thể lưu last processed, offset kế tiếp hoặc token có serialization riêng; không chuyển số giữa chúng mà bỏ qua semantics.

Giả sử `order_state_v1` có trạng thái:

```json
{
  "topic": "orders.events.v1",
  "group": "order_state_v1",
  "next_offset": {
    "P0": 3,
    "P1": 2,
    "P2": 1,
    "P3": 3
  }
}
```

Trong tình huống này, checkpoint của group được xác nhận sau khi hiệu ứng current state tương ứng đã hoàn tất. Không có khoảng commit chưa rõ trong snapshot tiến độ đang tính.

### 8.2. Lag theo record của bộ dữ liệu

Head tiếp theo của mỗi partition là 3. Do offset giả liên tiếp và mỗi vị trí ứng với một record, số record còn chờ có thể tính:

| Partition | Head next | Group next | Record còn chờ |
|---|---:|---:|---:|
| P0 | 3 | 3 | 0 |
| P1 | 3 | 2 | 1 |
| P2 | 3 | 1 | 2 |
| P3 | 3 | 3 | 0 |

Tổng còn ba record: E10, E7 và E11. Group đã hoàn tất chín record trong cutoff mười hai record.

Không diễn giải chênh offset thành giây. Với giao thức khác, hiệu token cũng chưa chắc là số record; cần dùng phép đo được nền tảng định nghĩa.

### 8.3. Trạng thái hiện hành chưa phải kết quả cuối

Theo snapshot tiến độ này:

```text
O100: v3 CANCELLED 120000
O101: v2 ACTIVE 180000
O102: v1 ACTIVE 50000
O103: v3 ACTIVE 110000
Tổng ACTIVE hiện được áp = 340000 VND
```

Sau khi E10, E7, E11 được áp đúng, kết quả mới đạt cutoff cuối là 300000 VND với hai đơn ACTIVE.

Một consumer group audit có thể đã có vector `{P0:3, P1:3, P2:3, P3:3}` và đủ mười hai event. Điều đó không làm current state của group kia tự hoàn tất.

### 8.4. MAX offset không xác định độ đầy đủ

MAX của vector current state là 3, nhưng P1 và P2 vẫn chưa đủ cutoff. Cần so từng partition với phạm vi bắt buộc và biết các khoảng pending liên quan.

Ngay trong một partition, nếu task hoàn tất lệch thứ tự, offset lớn nhất đã hoàn tất chưa tự là ranh giới liên tục được phép checkpoint. Phải giải quyết phần chưa hoàn tất trước đó theo hợp đồng.

## 9. Đọc, ghi sink và commit tiến độ

### 9.1. Publisher acknowledgement khác consumer hoàn tất

Một producer nhận xác nhận broker đã chấp nhận record theo cấu hình không có nghĩa mọi consumer đã đọc, sink đã commit hoặc báo cáo đã công bố.

Độ bền của xác nhận còn phụ thuộc cơ chế lưu/replica và cấu hình thực tế. Không coi một ACK chung chung là bằng chứng mọi lỗi hạ tầng đều không thể làm mất record.

Tương tự, consumer đã đọc record vào RAM không tự nghĩa hiệu ứng đích đã bền vững. Cần định nghĩa checkpoint của từng group đang bảo vệ ranh giới nào.

### 9.2. Commit sớm có thể bỏ dữ liệu khi khởi động lại

Nếu group đánh dấu hoàn tất trước khi sink đủ bền vững, tiến trình chết có thể khiến lần chạy sau bắt đầu sau record chưa được áp.

Một kiến trúc khác có thể cho phép commit tiếp nhận sau khi raw đã bền vững, rồi dùng checkpoint apply riêng. Khi đó phải có raw đủ payload, metadata và retention để phục hồi phần chưa apply. Không gọi checkpoint tiếp nhận là bằng chứng bảng nghiệp vụ đã đủ.

### 9.3. Sink commit trước checkpoint tạo khả năng replay

Giả sử P2 đã ghi E7 ở offset 1 vào sink nhưng chết trước khi next_offset tiến từ 1 lên 2. Worker mới có thể đọc lại E7.

Thiết kế cần xác minh/áp lại an toàn theo event ID, source version, operation identity hoặc giao thức transaction phù hợp. Không append một hiệu ứng tài chính hay một bản event audit mới chỉ vì transport giao lại record.

Trong current state, E7 v2 cùng nội dung không được tạo thêm đơn hàng hoặc hạ state mới hơn nếu E11 v3 đã được áp ở một đường phục hồi hợp lệ. Với side effect ngoài bảng, cần ranh giới idempotency riêng.

### 9.4. Poison record và quarantine không tự làm sản phẩm đầy đủ

Nếu record lỗi parse/schema, có thể cần giữ raw/cách ly để sửa và redrive. Việc consumer tiếp nhận tiếp tục hay dừng phụ thuộc thiết kế và hợp đồng dữ liệu.

Một checkpoint capture có thể tiến khi có đường replay đủ, nhưng checkpoint business apply không được tự coi record bắt buộc đã áp thành công. Trạng thái pending phải đi tới điều kiện READY/công bố liên quan.

Không đổi payload lỗi thành giá trị mặc định hoặc bỏ operation để vượt offset mà không có quyết định phạm vi rõ.

## 10. Rebalance và quyền sở hữu partition

### 10.1. Assignment có thể thay đổi

Khi consumer thêm, dừng hoặc mất kết nối, nền tảng có thể phân lại partition theo giao thức của nó. Worker mới cần tiếp tục từ checkpoint đúng group/topic/partition.

Trong ví dụ, nếu W2 dừng, P2 và P3 có thể được giao cho worker còn lại hoặc worker mới. Việc phân lại không tự chuyển dữ liệu sang partition khác; nó thay thành viên chịu trách nhiệm đọc/xử lý.

### 10.2. Công việc cũ đang bay cần được kiểm soát

Một worker mất ownership vẫn có thể còn request sink đang thực thi hoặc chưa biết đã commit. Assignment mới không tự dừng mọi hiệu ứng bên ngoài của worker cũ.

Cần cơ chế phù hợp như hủy/drain, generation/lease, fencing ở phạm vi ghi hoặc giao thức commit và idempotency được hỗ trợ. Một lease hết hạn trong hệ điều phối chưa tự ngăn writer cũ ghi một bảng ngoài nếu bảng không kiểm tra quyền đó.

Không giả “mỗi partition một owner” là bảo đảm duy nhất đủ cho mọi sink. Đó là quy tắc phân công trong mô hình; hiệu ứng đang bay phải được xử lý riêng.

### 10.3. Không lấy local state của máy làm toàn bộ sự thật

Nếu checkpoint hoặc state chỉ nằm ở ổ tạm của một worker đã mất, worker mới có thể không đủ dữ kiện tiếp tục. Dùng cơ chế state/checkpoint được engine hỗ trợ, có độ bền và danh tính đúng.

Kiểm tra khả năng replay, thời gian tải lại state và phần dữ liệu cần còn trong retention. “Tạo lại pod thành công” không tự đáp ứng mục tiêu phục hồi dữ liệu.

## 11. Số partition và số consumer giới hạn song song

### 11.1. Quan hệ trong mô hình chia partition

Với bốn partition của một topic trong group, tối đa bốn consumer có thể đồng thời làm active owner từng partition theo mô hình của bài. Một consumer có thể đọc nhiều partition; thêm consumer thứ năm không tạo thêm partition để chia.

Điều này không khẳng định mọi engine chỉ có một task compute cho mọi trường hợp. Engine có thể xử lý bên trong theo cơ chế riêng, nhưng cần giữ ordering/checkpoint semantics. Phân công đọc partition và song song tính toán là hai lớp phải được phân biệt.

### 11.2. Mô hình năng lực giả định

Xét một kịch bản tải độc lập với mười hai record của bộ chuẩn:

```text
Có 4 partition, mỗi partition chịu được 1000 event/giây
Mỗi consumer worker chịu được 1500 event/giây
Sink chung chịu được 3500 event/giây
Record có chi phí tương đương, tải phân bố cân bằng
Không có giới hạn khác hoặc chi phí rebalance/khởi động trong phép tính
```

Các con số là năng lực giả để lập luận, không phải thông số broker. Một giới hạn lý tưởng của toàn group không vượt năng lực các partition, worker active và sink:

| Consumer trong group | Active owner tối đa | Giới hạn lý tưởng, event/giây | Nút thắt ở mô hình cân bằng |
|---:|---:|---:|---|
| 1 | 1 | 1500 | Worker |
| 2 | 2 | 3000 | Worker |
| 4 | 4 | 3500 | Sink |
| 6 | 4 | 3500 | Sink; consumer thừa không thêm partition |

Đây là upper bound khi assignment/tải cho phép tận dụng các năng lực, không phải bảo đảm đạt đúng con số. Thực tế còn có batch, skew, quota, checkpoint, network và tài nguyên dùng chung.

### 11.3. Không chọn partition count chỉ từ throughput trung bình

Cần xét tải cao điểm, key distribution, thứ tự bắt buộc, số group, chi phí state, rebalance và kế hoạch tăng trưởng. Nhiều partition hơn có thể tăng tiềm năng phân phối nhưng cũng tăng metadata và công việc vận hành theo cơ chế nền tảng.

Không mặc định một lần tăng partition luôn không ảnh hưởng key mapping hoặc consumer state. Phải biết thuật toán, producer và quy trình chuyển đổi đang dùng.
## 12. Key skew và partition nóng

### 12.1. Tổng tải thấp vẫn có thể có backlog

Dùng nhánh tải khác với bốn consumer active và các giới hạn mục 11:

```text
P0 nhận 1800 event/giây, chủ yếu do một key nóng
P1, P2, P3 mỗi partition nhận 500 event/giây
Tổng offered rate = 3300 event/giây
Mỗi partition vẫn chỉ hoàn tất tối đa 1000 event/giây theo mô hình
```

Dù tổng 3300 nhỏ hơn sink 3500, P0 vẫn tăng backlog 800 event/giây. Ba partition còn lại có tài nguyên chưa dùng hết không tự xử lý thay phần của P0 trong mô hình ownership đã nêu.

Trong một phút, riêng P0 thêm 48000 event pending nếu các tốc độ không đổi. Throughput trung bình toàn topic hoặc CPU trung bình có thể che tình trạng này.

### 12.2. Một key nóng không tự được chia bởi việc thêm partition

Nếu tất cả thay đổi của key đó vẫn phải vào một partition để giữ miền thứ tự, tăng số partition không tự tách được key thành nhiều phần xử lý độc lập. Nó có thể giảm va chạm với key khác, nhưng không tự loại giới hạn của chính key nóng.

Không gắn một số ngẫu nhiên vào routing key để phân tán rồi coi thứ tự đã được giữ. Nếu chia nhỏ, phải có thuật toán/semantics hợp nhất và xử lý phiên bản phù hợp.

### 12.3. Chọn key theo phạm vi thứ tự thật sự cần

| Lựa chọn key | Lợi ích có thể có | Đánh đổi phải kiểm tra |
|---|---|---|
| Order key | Gom vòng đời từng đơn | Tổng hợp theo khách có thể cần repartition |
| Customer key | Gom hoạt động một khách | Khách lớn có thể thành hot key; nhiều đơn cùng bị nối vào một tuyến |
| Event ID | Phân tán từng event khi phù hợp | Không gom các version cùng thực thể |
| Một key hằng | Một miền định tuyến chung | Giới hạn song song và nguy cơ tập trung tải |
| Key chia nhỏ có chủ đích | Có thể tăng song song nếu phép xử lý cho phép | Cần hợp nhất, thứ tự và quy tắc conflict được thiết kế |

Không chọn key chỉ vì một field có độ phân tán đẹp. Bảo đảm nghiệp vụ và cách consumer dùng state là điều kiện trước khi tối ưu phân phối.

### 12.4. Theo dõi skew có kiểm soát

Theo dõi rate, byte, lag, oldest pending và thời gian xử lý theo partition. Với key, có thể cần thống kê phân bố/top key ở một hệ thống điều tra phù hợp thay vì tạo metric label cho mọi entity ID.

Phân biệt key có nhiều record với key có ít record nhưng mỗi transaction rất lớn. Số event không đủ mô tả chi phí khi payload hoặc công việc khác nhau.

## 13. Thay đổi partition, key và hợp đồng

### 13.1. Thay số partition có thể đổi đường đi tương lai

Một thuật toán ánh xạ phụ thuộc số partition có thể đưa cùng key sang partition khác sau khi số partition thay đổi. Record cũ vẫn có lịch sử ở vị trí cũ; record mới có thể đi đường khác theo cơ chế nền tảng.

Khi đó consumer có thể quan sát các version của cùng thực thể từ hai miền thứ tự nếu có dữ liệu đang bay hoặc nhiều producer cấu hình khác nhau. Không mặc định tăng partition là thay đổi không ảnh hưởng correctness.

Trong ví dụ giả, nếu đổi phép chia dư từ 4 sang 5 thì O100 có thể vẫn vào một phần cụ thể và các order khác có ánh xạ mới; quan trọng là không lấy quy tắc cũ làm bảo đảm cho mọi key. Hệ thống thật phải dùng thuật toán và lộ trình thay đổi của nó, không áp phép chia của bài.

### 13.2. Thay key là thay hợp đồng định tuyến

Đổi từ customer key sang order key có thể làm tăng phân phối nhưng mất thứ tự chung trước đây của một customer. Một consumer giữ state theo routing key cũ cũng có thể cần dựng lại hoặc chuyển đổi.

Cần xác định thời điểm cutover, producer nào đã đổi, phạm vi dữ liệu đang bay, consumer nào cần thích ứng và cách đối soát. Version cấu hình/contract giúp điều tra một key xuất hiện ở tuyến khác.

### 13.3. Các hướng cutover có thể cân nhắc

Tùy nền tảng và yêu cầu, có thể cần một topic phiên bản mới, cổng chuyển đổi, staging hoặc một giai đoạn drain/cutoff được kiểm chứng. Không có một trình tự duy nhất đúng cho mọi hệ thống.

Nếu dual publish, cùng sự kiện có thể xuất hiện ở hai topic; cần danh tính gốc và quy tắc chống xử lý hai lần ở nơi hợp nhất. Nếu dual consume, cần biết hai nguồn có quan hệ gì và phạm vi nào được công bố.

Không suy “đã thấy dữ liệu ở topic mới” là đủ để dừng topic cũ. Cần bằng chứng bao phủ cutoff, phần pending và consumer đã chuyển đúng.

## 14. Retention, replay và khả năng phục hồi

### 14.1. Tiến độ group không tự giữ record vô hạn

Sự tồn tại của consumer group hoặc checkpoint không tự chứng minh record cần thiết vẫn còn trong broker. Chính sách giữ và hành vi khi consumer chậm phụ thuộc nền tảng/cấu hình.

Theo dõi vị trí đầu còn đọc được, checkpoint cần tiếp tục, tuổi phần pending và dung lượng/retention. Group audit bắt kịp không tự bảo vệ group current state nếu phần cần của nhóm sau đã bị dọn.

Khi broker không còn đủ, raw hoặc đường lưu khác có thể cho phép replay nếu giữ đầy đủ payload, key, event identity, vị trí, schema và metadata cần. Không coi một bản export đã lọc vài cột là đủ cho mọi kiểu phục hồi.

### 14.2. Event history khác một log đã rút gọn trạng thái

Nếu nền tảng có chính sách rút gọn theo key hoặc chỉ giữ ảnh gần nhất, topic đó có thể phù hợp cho một mục đích trạng thái nhất định nhưng không tự giữ đủ lịch sử hành động.

Với các event vòng đời O100 cùng entity routing key, việc chỉ còn ảnh v3 không phục hồi được mọi chi tiết của v1/v2. Một ứng dụng audit cần lịch sử phải có đường giữ phù hợp.

Ngược lại, topic snapshot/current state cần hợp đồng rõ về ảnh đầy đủ, delete/tombstone, completeness và bootstrap. Không dùng nhãn “compact” hay “snapshot” thay cho các bảo đảm đó.

### 14.3. Backfill dùng group riêng vẫn cần phối hợp đích

Một group backfill riêng có thể replay phạm vi retained mà không sửa checkpoint live. Nó vẫn tiêu thụ tài nguyên broker/sink và có thể ghi trùng hoặc ghi đè nếu cùng bảng không có quy tắc phối hợp.

Xác định phạm vi backfill, event identity, source version, phiên bản biến đổi và cách công bố. Nếu đích đã có v3, replay v1 không được làm trạng thái quay lại ACTIVE chỉ vì ingest mới hơn.

### 14.4. Restore sink phải đi cùng trạng thái consumer

Giả sử sink được restore về trước một số event nhưng group checkpoint vẫn ở cuối. Đọc từ checkpoint đó sẽ không tự phát lại phần đã mất ở sink.

Kế hoạch recovery cần phối hợp snapshot đích, ledger/idempotency state, checkpoint, dữ liệu retained/raw và phạm vi replay. Không xóa checkpoint để thử mà không biết ảnh hưởng tới duplicate, delete/version hoặc consumer khác.

Một phương án chỉ được coi là phục hồi đủ khi đối soát dữ liệu và điều kiện công bố đạt yêu cầu, không chỉ khi consumer kết nối lại thành công.

## 15. Bộ quyết định trước khi tạo topic và group

### 15.1. Hợp đồng topic

Cần viết được các nội dung:

```text
Topic này chứa loại khẳng định nào, do nguồn/owner nào cung cấp?
Event ID duy nhất trong phạm vi nào và giữ thế nào qua retry/replay?
Entity key và routing key là gì, serialize theo quy tắc nào?
Có thứ tự nào được bảo đảm và tới ranh giới nào?
Payload là ảnh đầy đủ, patch hay delta; delete có nghĩa gì?
Schema/contract tiến hóa ra sao?
Retention, quyền và mục tiêu độ mới/phục hồi là gì?
```

Một topic có tên rõ mà chưa trả lời được các câu này vẫn có thể làm consumer diễn giải sai.

### 15.2. Hợp đồng consumer group

Với mỗi group, cần nêu:

```text
Mục đích xử lý và output đang sở hữu
Topic/phạm vi được đọc và điểm bắt đầu cho lần triển khai đầu
Checkpoint khẳng định điều gì, dùng last hay next/token nào
Cách xử lý replay, record lỗi và commit chưa rõ
Quy tắc ownership/rebalance và hiệu ứng writer cũ
Năng lực, rate/concurrency budget và nguồn lực dùng chung
Điều kiện dữ liệu READY cùng owner vận hành
```

Không để hai ứng dụng có output khác nhau dùng cùng group chỉ vì chúng thuộc cùng team. Cũng không tạo nhiều group cùng ghi một output mà thiếu lý do và cơ chế phối hợp.

### 15.3. Đặt mục tiêu có thể kiểm chứng

Thay vì “consumer nhanh”, đặt mục tiêu theo một phạm vi: ví dụ một cutoff có đủ các partition bắt buộc, phần pending được xử lý và bảng current có key/version/status đúng.

Trong bộ chuẩn, cutoff là head next 3 cho cả P0–P3 và kết quả current cuối đã nêu. Với nguồn live, cần định nghĩa cutoff/manifest hoặc một cách biểu diễn phạm vi tương ứng, không suy một MAX offset là toàn bộ mốc sản phẩm.

## 16. Phối hợp warehouse/lakehouse, Spark, dbt và DataOps

### 16.1. Landing và raw giữ đường giải thích

Một kiến trúc có thể có group landing đọc broker rồi lưu raw; các bước sau đọc raw theo phạm vi đã giữ. Một kiến trúc khác có thể cho engine streaming đọc broker và ghi đích qua giao thức được hỗ trợ.

Dù chọn hướng nào, cần xác định ai giữ checkpoint, metadata transport được lưu ở đâu và phần nào đủ để replay. Không có raw/cursor song song không rõ trách nhiệm rồi coi hai phần luôn đồng bộ.

Lưu topic/partition/position, event key, entity/routing key, schema, timestamp nguồn và metadata lần tiếp nhận phù hợp. Các trường này giúp phân biệt duplicate delivery, lỗi ánh xạ key và source version đến muộn.

### 16.2. Spark và state của engine

Khi dùng Spark hoặc engine tương tự, xác minh cách connector/engine quản lý subscription, assignment, offset và checkpoint trong chế độ triển khai thực tế.

Checkpoint engine không nhất thiết có cùng format hoặc cách sửa như một group offset quan sát được ở broker. Không lấy số từ dashboard rồi viết vào state file để reset.

Khi tăng song song hoặc thay phạm vi đọc, kiểm tra tương thích state, nguồn và sink. Bảo đảm xử lý của engine cũng không tự bao phủ mọi side effect tùy chỉnh ở bên ngoài.

### 16.3. Lakehouse giữ đúng commit và trạng thái

Ghi qua engine/giao thức bảng/catalog tương thích. Với current state, giữ entity key, source version, trạng thái và evidence cần để ngăn bản cũ ghi đè bản mới hoặc record đã xóa sống lại.

Với event history, bảo vệ event key và xung đột cùng ID, không chỉ dựa vào offset broker như danh tính nghiệp vụ. Cùng sự kiện replay sang topic mới có thể có topic/partition/offset mới.

Nếu nhiều writer hoặc live/backfill dùng chung bảng, phối hợp phạm vi, commit và version. Consumer group riêng không thay cơ chế đó.

### 16.4. dbt bắt đầu từ dữ liệu có hợp đồng tiếp nhận

Mô hình dbt có thể dùng lịch sử event chuẩn hóa hoặc current state đã được áp. Nó cần biết data source đang đủ cutoff nào, có record pending không và input là ảnh hay delta.

Một mô hình incremental chỉ chọn dòng có ingested_at mới nhất có thể nhận replay cũ rồi ghi đè state mới nếu thiếu quy tắc source version. Một mô hình theo timestamp nghiệp vụ lớn hơn lần chạy trước có thể bỏ correction hồi tố.

Đối soát và trạng thái công bố phải nối tới phạm vi tiếp nhận; audit group đã đủ không tự làm mọi mô hình downstream của group current state sẵn sàng.

### 16.5. DataOps và quan sát theo scope

Theo dõi lag, oldest pending, throughput, byte, lỗi, retry, assignment/rebalance và checkpoint theo topic/partition/group. Đặt metric sample age và các thay đổi cấu hình cạnh tiến độ.

Group totals giúp nhìn nhanh nhưng cần drill-down để tìm partition nóng hoặc record chặn. Nếu collector lỗi, không thay lag thiếu bằng 0 rồi coi consumer khỏe.

Quản lý owner, quyền, retention, contract version, key mapping và kế hoạch cutover. Lineage nối output với event/raw/commit cùng cấu hình giúp giải thích một lần reset hoặc replay làm số liệu thay đổi.

## 17. Tình huống nghiệm thu

Các ca sau là thiết kế kiểm tra trên môi trường phù hợp, không phải kết quả đã chạy. Mỗi ca cần trạng thái đầu, lịch thao tác, kỳ vọng và cách đối soát.

| Ca độc lập | Điều cần chứng minh |
|---|---|
| Nhiều event cùng entity key | Định tuyến đúng phạm vi và giữ semantics phiên bản tới sink |
| Hai tenant cùng entity ID | Không trộn key/current state hoặc join nhầm |
| Event ID lặp qua hai vị trí transport | Không tạo thêm event logic hoặc hiệu ứng ngoài hợp đồng |
| Hai ứng dụng cần đầy đủ cùng topic | Group/subscription độc lập nhận đủ phạm vi retained theo thiết kế |
| Nhiều thành viên cùng group | Partition được chia việc như hợp đồng, không giả mọi worker đều thấy tất cả |
| Consumer nhiều hơn partition | Không dự báo throughput tăng chỉ từ số process |
| Một key/partition nóng | Cảnh báo/metric theo partition phát hiện backlog dù tổng tải còn thấp |
| Sink commit rồi chết trước checkpoint | Replay không nhân hiệu ứng và tiến độ được xác minh lại |
| Rebalance khi có request đang bay | Writer cũ/mới không gây conflict ngoài hợp đồng |
| Record bắt buộc bị lỗi | Pending/quarantine không bị che bởi MAX offset hoặc cờ READY |
| Group mới bắt đầu đọc | Điểm khởi đầu được xác nhận, không bỏ lịch sử ngoài dự kiến |
| Đổi key hoặc partition mapping | Cutover bảo toàn phạm vi, state và thứ tự cần thiết |
| Record cần đã hết retention | Phát hiện gap, không tự nhảy latest rồi báo đủ |
| Restore đích nhưng checkpoint còn mới | Recovery replay/đối soát khôi phục phần đã mất đúng cách |

Với bộ chuẩn, nhóm current phải có O100/O102 CANCELLED v3, O101 ACTIVE v3 190000 và O103 ACTIVE v3 110000, tổng ACTIVE 300000 VND. Replay hợp lệ không đổi các khóa, version và giá trị cuối.

Lịch sử audit chuẩn hóa có mười hai event logic duy nhất trong bộ chuẩn. Raw delivery có thể tăng khi thử retry; không buộc raw row count đứng yên để gọi là dedup thành công.

Kiểm thử hữu hạn không chứng minh mọi lịch đồng thời đều an toàn hoặc thay bảo đảm của broker, connector, engine và giao thức ghi đích.

## 18. Bài tập tự kiểm tra

### Bài 1: Phân biệt các khái niệm

Hãy giải thích vai trò của topic, partition, event ID, entity key, routing key và consumer group. Nếu dùng event ID mới cho mỗi thay đổi của O100 làm routing key, điều gì có thể xảy ra với miền thứ tự của vòng đời O100?

Nếu cần current state và audit đều nhận đủ mười hai record, có nên để hai ứng dụng khác mục đích làm hai thành viên của cùng group chia partition không?

### Bài 2: Assignment và song song

Topic có bốn partition. Group có hai consumer, rồi tăng lên sáu consumer. Trong mô hình của bài, có tối đa bao nhiêu consumer làm active owner đồng thời?

Với giới hạn mỗi partition 1000, mỗi worker 1500 và sink 3500, giới hạn lý tưởng cân bằng với hai và sáu consumer là bao nhiêu? Vì sao đây chưa phải bảo đảm throughput thực tế?

### Bài 3: Đọc vector tiến độ

Group current có next vector P0 = 3, P1 = 2, P2 = 1, P3 = 3, head next đều là 3. Còn những event nào chưa áp? Tổng bao nhiêu record? Group đã hoàn tất bao nhiêu record trong cutoff?

MAX vector bằng 3 có đủ nói topic đã xử lý xong không? Hiệu offset ở đây có phải độ trễ giây không?

### Bài 4: Current state chưa đủ cutoff

Từ vector ở bài 3, tính current state mỗi order và tổng ACTIVE đang được áp. Sau khi đủ mười hai event, tổng là bao nhiêu?

Nếu group audit đã đủ, có được công bố current state như đã đủ cutoff chỉ dựa vào audit lag bằng 0 không?

### Bài 5: Crash và rebalance

P2 đã áp E7 offset 1 nhưng checkpoint vẫn next = 1. Worker dừng và partition được giao lại. Record nào có thể được đọc lại? Cần bảo đảm gì ở sink?

Vì sao ownership mới không tự chứng minh mọi request của worker cũ đã ngừng tác động?

### Bài 6: Key nóng

Bốn consumer active, P0 nhận 1800 event/giây, ba partition khác mỗi nơi 500; mỗi partition chịu 1000, sink 3500. Tổng input là bao nhiêu và P0 tăng backlog bao nhiêu mỗi giây/phút?

Tăng số consumer lên tám hoặc thêm partition có tự giải quyết một key vẫn phải ở một miền thứ tự không?

### Bài 7: Thay hợp đồng và replay

Một nhóm đổi key từ customer sang order và tạo topic mới, dual publish cùng event logic trong thời gian cutover. Những identity/metadata nào cần giữ để consumer hợp nhất không xử lý hai lần?

Nếu log cũ không còn retained, có được reset group về latest rồi coi lịch sử đã đủ không? Một topic chỉ giữ ảnh gần nhất theo key có thay mọi yêu cầu audit không?

## 19. Gợi ý tự đối chiếu

**Bài 1:** Topic là phạm vi log/hợp đồng; partition là miền phân phối và thứ tự; event ID nhận diện sự kiện logic; entity key nhận diện đối tượng; routing key quyết định tuyến theo cơ chế đã chọn; group chia việc và giữ tiến độ cho một ứng dụng/phạm vi xử lý. Event ID thay đổi mỗi lần có thể đưa các version cùng order sang partition khác. Hai ứng dụng cần cùng đủ dữ liệu nên có group/subscription độc lập phù hợp, không dùng cùng group chia mất partition.

**Bài 2:** Với hai consumer, tối đa hai consumer active owner và mỗi người có thể sở hữu nhiều partition. Với sáu, tối đa bốn consumer active owner của bốn partition trong mô hình. Giới hạn lý tưởng cân bằng lần lượt 3000 và 3500 event/giây. Assignment, skew, batch, network, state và giới hạn thật có thể làm thấp hơn; các con số là mô hình học tập.

**Bài 3:** Còn E10 ở P1 offset 2, E7 và E11 ở P2 offset 1/2, tổng ba record. Đã hoàn tất chín trong mười hai. MAX = 3 che partition chậm; cần vector và cutoff từng partition. Hiệu offset chỉ là record count do giao thức giả liên tiếp của bài, không phải số giây và không phải phép tính chung cho mọi token.

**Bài 4:** O100 v3 CANCELLED 120000; O101 v2 ACTIVE 180000; O102 v1 ACTIVE 50000; O103 v3 ACTIVE 110000. Tổng ACTIVE hiện áp là 340000 VND. Đủ cutoff thì O101 thành 190000, O102 bị hủy v3, tổng còn 300000. Audit có tiến độ riêng nên không chứng minh current state hoàn tất.

**Bài 5:** E7 có thể được đọc lại từ offset 1. Sink cần nhận diện/áp lại an toàn theo event ID, source version, operation identity hoặc giao thức phù hợp; không nhân hiệu ứng hay hạ trạng thái. Request worker cũ có thể đang bay hoặc đã commit mà chưa biết, nên cần drain/cancel/fencing/commit semantics và idempotency đúng phạm vi, không chỉ assignment mới.

**Bài 6:** Tổng input là 3300 event/giây, thấp hơn sink 3500 nhưng P0 vẫn vượt cap 1000. P0 tăng 800 event/giây, tức 48000 event/phút. Thêm consumer vượt bốn không tạo partition mới; thêm partition không tự chia một key vẫn phải nằm trong một miền thứ tự. Cần xem semantics key, năng lực partition và thiết kế hợp nhất nếu có thể chia hợp lệ.

**Bài 7:** Giữ event ID gốc và namespace nguồn, entity key/version, contract/routing version, topic/partition/position cùng metadata cutover theo thiết kế. Cùng event qua hai topic có thể có vị trí transport khác, nên không chỉ dedup bằng offset. Latest bỏ phần cũ không phục hồi lịch sử; cần raw/backup hoặc bootstrap/đối soát có giới hạn được xác định. Ảnh gần nhất theo key không tự giữ đủ mọi hành động audit hoặc lịch sử đã mất.

## 20. Ghi nhớ

Topic, partition, key và consumer group giải quyết bốn lớp quyết định liên quan nhưng khác nhau: phạm vi dữ liệu, miền phân phối/thứ tự, cách định tuyến và quyền chia việc/tiến độ. Thiết kế phải bắt đầu từ nghĩa sự kiện, phạm vi thực thể và đầu ra cần có.

Giữ rõ thứ tự cục bộ, vector checkpoint, replay, ownership và giới hạn nguồn/sink. Một group nhanh, nhiều worker hoặc MAX offset cao không tự chứng minh sản phẩm dữ liệu đã đúng và đầy đủ.