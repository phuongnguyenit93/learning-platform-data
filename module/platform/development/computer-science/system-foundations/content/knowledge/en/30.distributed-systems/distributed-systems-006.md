# Phân vùng dữ liệu, định tuyến yêu cầu và phân bố khóa

Khi dữ liệu lớn hơn khả năng lưu trữ hoặc xử lý của một máy, hệ thống có thể chia dữ liệu thành nhiều phần và đặt chúng trên nhiều node. Cách chia đó được gọi là **partitioning**; khi các phần được phân bố qua nhiều máy chủ để mở rộng ngang, người ta thường gọi là **sharding**. Sau khi chia, hệ thống phải xác định mỗi bản ghi thuộc partition nào, request cần chuyển tới node nào và làm thế nào để phân bố tải không bị lệch.

Ba câu hỏi gắn chặt với nhau:

- **Phân vùng dữ liệu:** khóa nào quyết định bản ghi thuộc partition nào?
- **Định tuyến yêu cầu:** thành phần nào biết partition owner và gửi thao tác tới đúng node?
- **Phân bố khóa:** các khóa có được trải đều về dung lượng, số lượng bản ghi và tải truy cập hay không?

Bài này thuộc chương **Nền tảng phân tán** trong lộ trình nền tảng hệ thống máy tính. Người học sẽ phân biệt partitioning với replication, lựa chọn shard key, so sánh range/hash/list partitioning, hiểu consistent hashing và virtual nodes, phân tích hotspot và data skew, rồi theo dõi quy trình định tuyến, di chuyển partition và xử lý truy vấn liên shard.

## 1. Vì sao cần phân vùng dữ liệu?

Một máy chủ đơn lẻ có giới hạn về CPU, RAM, dung lượng đĩa, IOPS và băng thông mạng. Khi dữ liệu hoặc lưu lượng vượt quá khả năng của máy đó, hệ thống có thể mở rộng theo hai hướng:

- **Vertical scaling:** tăng tài nguyên cho một máy, ví dụ thêm CPU, RAM hoặc SSD nhanh hơn.
- **Horizontal scaling:** thêm nhiều node và chia dữ liệu/công việc giữa các node.

Phân vùng dữ liệu là một kỹ thuật quan trọng của mở rộng ngang. Thay vì một database giữ toàn bộ bản ghi, mỗi node quản lý một tập con:

~~~mermaid
flowchart TB
    APP["Ứng dụng"] --> ROUTER["Router / partition map"]
    ROUTER --> N1["Node A<br/>Partition 0"]
    ROUTER --> N2["Node B<br/>Partition 1"]
    ROUTER --> N3["Node C<br/>Partition 2"]
    N1 --> D1["Một phần dữ liệu"]
    N2 --> D2["Một phần dữ liệu"]
    N3 --> D3["Một phần dữ liệu"]
~~~

Nếu phân bố hợp lý, nhiều node có thể xử lý request song song, lưu trữ tổng dung lượng lớn hơn và giới hạn phạm vi một số thao tác. Nhưng phân vùng cũng làm tăng độ phức tạp: request có thể cần nhiều node, dữ liệu có thể mất cân bằng, node có thể thay đổi owner và transaction xuyên partition khó hơn.

## 2. Partitioning và sharding

**Partitioning** là chia một tập dữ liệu thành các phần theo một quy tắc. Partition có thể nằm trên cùng một máy hoặc trên nhiều máy.

**Sharding** thường chỉ cách phân vùng theo chiều ngang trên nhiều node lưu trữ/compute. Mỗi shard giữ một phần các bản ghi của cùng một logical dataset.

Ví dụ bảng orders có 900 triệu hàng:

- Partitioning theo tháng có thể tạo các partition orders_2026_01, orders_2026_02...
- Sharding theo customer_id có thể phân bố khách hàng và đơn hàng của họ tới nhiều database node.
- Hệ thống cũng có thể partition theo tháng trước, sau đó phân bố mỗi partition tháng qua nhiều shard.

Không phải mọi partition đều là một máy chủ. Trong database đơn máy, partition có thể chỉ là một cấu trúc vật lý bên trong cùng database. Ngược lại, shard thường gắn với một đơn vị triển khai phân tán có owner, endpoint và vòng đời riêng.

## 3. Partitioning khác replication

Hai kỹ thuật này giải quyết vấn đề khác nhau:

- **Partitioning:** chia tập dữ liệu thành các tập con khác nhau; mỗi partition giữ một phần dữ liệu logic.
- **Replication:** duy trì nhiều bản sao của cùng dữ liệu trên các node để tăng khả năng chịu lỗi hoặc phục vụ đọc.

~~~mermaid
flowchart TB
    DATA["Tập dữ liệu D"]
    DATA --> PART["Partitioning"]
    PART --> P0["P0: D0"]
    PART --> P1["P1: D1"]
    P0 --> REPL0["Replica P0"]
    P1 --> REPL1["Replica P1"]
~~~

Trong sơ đồ, D0 và D1 là các phần khác nhau của tập dữ liệu; mỗi phần có thể có replica. Một hệ thống phân tán thường kết hợp cả partitioning và replication: partitioning mở rộng dung lượng/throughput, replication tăng khả năng sẵn sàng hoặc năng lực đọc.

Không nên gọi mọi replica là shard khác. Hai replica của cùng partition chứa cùng logical data, còn hai partition khác nhau chứa các phần khác nhau của dataset.

## 4. Chọn partition key hay shard key

**Partition key** là thuộc tính hoặc tổ hợp thuộc tính được dùng để xác định partition của một bản ghi. Trong hệ thống sharded, thuật ngữ **shard key** thường được dùng cho khóa quyết định shard chứa bản ghi.

Một shard key tốt nên đáp ứng nhiều tiêu chí:

1. **Cardinality đủ cao:** có nhiều giá trị khác nhau để phân tán dữ liệu.
2. **Phân bố tương đối đều:** tránh một số giá trị chiếm phần lớn dữ liệu.
3. **Phân bố truy cập phù hợp:** không dồn phần lớn request vào một shard.
4. **Hỗ trợ query phổ biến:** các thao tác thường dùng có thể định tuyến tới ít shard.
5. **Ổn định:** tránh thay đổi khóa quá thường xuyên khiến phải di chuyển dữ liệu.
6. **Có sẵn trong request:** router có thể xác định shard mà không cần truy vấn toàn cụm.

Không có shard key tốt cho mọi workload. Chọn khóa theo số lượng bản ghi nhưng bỏ qua tần suất truy cập vẫn có thể tạo hotspot.

## 5. Ví dụ chọn shard key cho hệ thống đơn hàng

Giả sử hệ thống có bảng orders với các trường:

| Trường | Ý nghĩa |
|---|---|
| order_id | Mã đơn hàng |
| customer_id | Mã khách hàng |
| created_at | Thời điểm tạo |
| region | Khu vực kinh doanh |
| status | Trạng thái đơn |
| total_amount | Tổng tiền |

Các lựa chọn:

- **order_id:** cardinality cao và thường phân bố đều nếu được sinh ngẫu nhiên, nhưng truy vấn lịch sử của một khách hàng có thể phải đi nhiều shard.
- **customer_id:** gom đơn của một khách hàng về cùng shard, phù hợp truy vấn theo khách hàng; khách hàng rất lớn có thể tạo hotspot.
- **created_at:** hỗ trợ truy vấn theo thời gian và xóa dữ liệu cũ, nhưng dữ liệu mới liên tục có thể dồn vào partition cuối.
- **region:** hỗ trợ locality theo khu vực, nhưng số region ít và phân bố tải có thể rất lệch.

Nếu workload chủ yếu hiển thị lịch sử đơn hàng của một khách hàng, customer_id có thể là lựa chọn hợp lý. Nếu workload chủ yếu tra cứu từng order_id ngẫu nhiên, order_id có thể phù hợp hơn. Nếu cần cả hai, hệ thống có thể dùng secondary index phân tán hoặc bản sao đọc được tổ chức theo access pattern khác; chi phí đồng bộ và nhất quán sẽ tăng.

## 6. Horizontal và vertical partitioning

Có hai cách chia dữ liệu thường được nhắc:

- **Horizontal partitioning (row partitioning):** chia các hàng của cùng một bảng thành nhiều nhóm. Mỗi nhóm có cùng schema nhưng chứa bản ghi khác nhau.
- **Vertical partitioning (column partitioning):** chia các cột thành các nhóm, thường giữ khóa định danh để liên kết lại.

~~~mermaid
flowchart TB
    TABLE["Bảng Customers: id, name, email, profile, avatar"]
    TABLE --> H["Horizontal: chia theo hàng"]
    H --> H1["Rows 1-1000"]
    H --> H2["Rows 1001-2000"]
    TABLE --> V["Vertical: chia theo cột"]
    V --> V1["id, name, email"]
    V --> V2["id, profile, avatar"]
~~~

Horizontal partitioning thường là cơ sở của sharding. Vertical partitioning hữu ích khi một nhóm cột ít được truy cập hoặc có kích thước lớn, nhưng truy vấn cần kết hợp hai nhóm sẽ phải join.

## 7. Range partitioning

**Range partitioning** chia dữ liệu theo các khoảng của partition key. Ví dụ orders được chia theo created_at:

| Partition | Khoảng khóa |
|---|---|
| orders_2026_q1 | 2026-01-01 đến trước 2026-04-01 |
| orders_2026_q2 | 2026-04-01 đến trước 2026-07-01 |
| orders_2026_q3 | 2026-07-01 đến trước 2026-10-01 |
| orders_2026_q4 | 2026-10-01 đến trước 2027-01-01 |

Ưu điểm:

- Query theo khoảng có thể chỉ đọc các partition liên quan (partition pruning).
- Dữ liệu cũ có thể archive hoặc drop theo partition.
- Các giá trị có thứ tự tự nhiên như ngày, số thứ tự hoặc vùng địa lý dễ chia range.

Hạn chế:

- Dữ liệu mới thường tập trung ở range mới nhất.
- Một range có thể lớn hơn nhiều range khác nếu phân bố dữ liệu lệch.
- Range split/merge và di chuyển dữ liệu cần quản lý ranh giới cẩn thận.

Range partitioning phù hợp với dữ liệu thời gian, log, event và workload thường truy vấn theo khoảng. Cần thiết kế partition tương lai trước khi dữ liệu tới, tránh để insert thất bại vì không có partition phù hợp.

## 8. Hash partitioning

**Hash partitioning** áp dụng hàm hash lên partition key rồi ánh xạ kết quả tới một partition:

\[
partition = h(key)\bmod N
\]

Trong đó \(h\) là hàm hash và \(N\) là số partition. Nếu hash phân bố tốt và key không bị skew, dữ liệu có thể được trải đều hơn so với range.

~~~mermaid
flowchart LR
    K1["customer_id = 101"] --> HASH["Hash(key)"]
    K2["customer_id = 202"] --> HASH
    K3["customer_id = 303"] --> HASH
    HASH --> MOD["Ánh xạ partition"]
    MOD --> P0["Partition 0"]
    MOD --> P1["Partition 1"]
    MOD --> P2["Partition 2"]
~~~

Ưu điểm:

- Phân tán các giá trị key tương đối đều nếu hash tốt.
- Giảm xu hướng dồn dữ liệu vào một khoảng mới nhất.
- Phù hợp truy vấn equality theo partition key.

Hạn chế:

- Query range trên key thường phải truy cập nhiều partition.
- Hash partitioning không tự bảo đảm cân bằng tải nếu một số key có tần suất truy cập cao.
- Thay đổi N trong phép modulo đơn giản có thể làm phần lớn key đổi partition.

Hash partitioning phù hợp khi query chủ yếu tra cứu theo equality key và cần phân bố dữ liệu tương đối đều.

## 9. List partitioning

**List partitioning** ánh xạ một tập giá trị được liệt kê rõ vào từng partition. Ví dụ:

| Partition | Giá trị region |
|---|---|
| region_north | NORTH |
| region_central | CENTRAL |
| region_south | SOUTH |
| region_other | Các vùng còn lại |

Ưu điểm:

- Dễ ánh xạ theo miền nghiệp vụ đã biết.
- Có thể đặt dữ liệu gần nơi sử dụng hoặc áp dụng chính sách riêng theo vùng.
- Hỗ trợ query có điều kiện bằng giá trị trong danh sách.

Hạn chế:

- Số lượng giá trị có thể tăng theo thời gian.
- Phân bố giữa các vùng có thể không đều.
- Một giá trị lớn hoặc phổ biến có thể tạo hotspot riêng.

List partitioning hữu ích khi miền giá trị hữu hạn và có ý nghĩa nghiệp vụ như quốc gia, tenant tier hoặc loại sản phẩm. Nếu danh sách thay đổi liên tục, cần quy trình quản lý partition mới và giá trị chưa được khai báo.

## 10. Composite key và partition nhiều cấp

Một partition key có thể gồm nhiều thuộc tính. Ví dụ:

\[
key=(tenant\_id, created\_month)
\]

Hệ thống có thể chia theo tenant trước, rồi chia dữ liệu của tenant theo tháng. Cách này hỗ trợ locality của tenant và quản lý vòng đời dữ liệu theo thời gian.

Ví dụ cấu trúc hai cấp:

~~~mermaid
flowchart TD
    ROOT["Orders"]
    ROOT --> T1["Tenant A"]
    ROOT --> T2["Tenant B"]
    T1 --> A1["2026-01"]
    T1 --> A2["2026-02"]
    T2 --> B1["2026-01"]
    T2 --> B2["2026-02"]
~~~

Composite key có thể cải thiện routing và query locality, nhưng thứ tự thuộc tính quan trọng. Nếu hệ thống chỉ có tenant_id trong request mà không có tháng, router có thể định tuyến tới tenant shard trước rồi database chọn partition con; nếu dữ liệu tenant trải qua nhiều shard, truy vấn có thể phải scatter-gather.

## 11. Vì sao key phân bố đều vẫn có thể tạo hotspot?

Phân bố số lượng key đều không đồng nghĩa tải truy cập đều. Có ít nhất ba loại skew:

- **Storage skew:** một partition chứa nhiều byte hoặc nhiều bản ghi hơn các partition khác.
- **Request skew:** một partition nhận nhiều request hơn các partition khác.
- **Compute skew:** một số partition cần nhiều CPU hoặc I/O hơn do truy vấn phức tạp hoặc dữ liệu lớn.

Ví dụ hash phân bố 1 triệu khách hàng đều qua 16 shard, nhưng một khách hàng nổi tiếng chiếm 30% tổng request. Mọi request cho khách hàng đó vẫn đi tới một shard vì cùng customer_id.

~~~mermaid
flowchart LR
    USERS["Nhiều key khác nhau"] --> HASH["Hash phân bố đều"]
    HASH --> SHARDS["16 shard có dung lượng gần nhau"]
    HOT["Một key rất nóng"] --> ONE["Một shard nhận phần lớn request"]
    SHARDS --> LOAD["Tải thực tế có thể lệch"]
    ONE --> LOAD
~~~

Một key duy nhất có thể trở thành hotspot dù thuật toán hash hoàn hảo. Khi đó cần xem lại access pattern, chia nhỏ logical entity, cache, read replica hoặc tách luồng ghi.

## 12. Chọn shard key theo access pattern

Hãy bắt đầu bằng danh sách query quan trọng:

| Query | Khóa hữu ích | Routing có thể đạt |
|---|---|---|
| Lấy đơn hàng theo order_id | order_id | Một shard nếu order_id là shard key |
| Lịch sử đơn của customer | customer_id | Một shard nếu customer_id là shard key |
| Đơn hàng trong một khoảng ngày | created_at | Một hoặc vài range partition nếu chia theo thời gian |
| Tổng doanh thu toàn hệ thống | Không có một shard key đơn lẻ | Thường cần aggregate nhiều shard hoặc bảng tổng hợp |
| Tra cứu theo email | email hoặc secondary index | Có thể cần index phân tán hoặc tra cứu nhiều shard |

Một hệ thống có thể duy trì nhiều access path, nhưng mỗi secondary index phân tán đều có chi phí cập nhật, consistency và phục hồi. Không nên chọn shard key chỉ vì một query; cần cân bằng read, write, storage, transaction và vận hành.

## 13. Định tuyến yêu cầu (request routing)

Sau khi biết shard key, router cần xác định node sở hữu partition. Các thành phần thường gặp:

- **Client-side routing:** thư viện client giữ partition map và gửi request trực tiếp tới shard.
- **Proxy/router tier:** client gửi tới một endpoint chung; router tra cứu map và forward request.
- **Coordinator:** một node điều phối query hoặc transaction qua nhiều shard.
- **Directory/catalog service:** lưu mapping giữa key/range/partition và owner.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant R as Router
    participant M as Metadata
    participant S as Shard
    C->>R: Request với shard key
    R->>M: Tra partition map
    M-->>R: Partition P thuộc shard S
    R->>S: Forward request
    S-->>R: Kết quả
    R-->>C: Response
~~~

Router có thể cache partition map để giảm độ trễ, nhưng map có thể cũ sau khi rebalance. Hệ thống cần phiên bản metadata, cơ chế refresh, redirect hoặc retry có giới hạn để xử lý stale routing.

## 14. Directory-based routing

Trong **directory-based routing**, một bảng metadata ánh xạ partition hoặc key range tới shard owner:

| Partition ID | Key range / rule | Owner |
|---|---|---|
| P0 | customer_id range A | shard-1 |
| P1 | customer_id range B | shard-2 |
| P2 | customer_id range C | shard-3 |

Router tra cứu partition ID rồi lấy endpoint của owner. Metadata có thể được lưu trong control plane hoặc một dịch vụ cấu hình nhất quán.

Ưu điểm:

- Dễ di chuyển partition mà không phải thay đổi hàm hash của mọi client.
- Có thể gán partition theo dung lượng hoặc vị trí địa lý.
- Hỗ trợ partition split/merge và mapping không đồng đều.

Hạn chế:

- Metadata service cần sẵn sàng và nhất quán.
- Router phải xử lý cache cũ.
- Bảng mapping có thể lớn nếu quản lý từng key thay vì từng range/partition.

## 15. Deterministic routing bằng hash modulo

Một cách đơn giản là tính:

\[
shard=h(key)\bmod N.
\]

Ví dụ:

~~~python
def shard_for(key: str, shard_count: int) -> int:
    value = stable_hash(key)
    return value % shard_count
~~~

Hàm stable_hash phải cho kết quả giống nhau trên các client và phiên bản triển khai. Không dùng hash ngẫu nhiên theo process runtime nếu kết quả thay đổi giữa các lần chạy.

Nhược điểm lớn của modulo là khi số shard N thay đổi, hầu hết key có thể được ánh xạ sang shard khác. Ví dụ chuyển từ 8 shard lên 9 shard làm nhiều key đổi owner, gây lượng dữ liệu cần di chuyển lớn và làm routing cache mất hiệu lực.

Modulo routing phù hợp với cụm có số node cố định hoặc workload đơn giản, nhưng cần có kế hoạch rõ ràng cho resharding.

## 16. Consistent hashing

**Consistent hashing** ánh xạ cả node và key lên một không gian hash vòng. Mỗi node có một hoặc nhiều token trên vòng; key được đặt tại vị trí hash của nó và thuộc node tiếp theo theo chiều quy ước trên vòng.

Khi thêm hoặc bỏ một node, chỉ các key thuộc vùng token bị ảnh hưởng cần chuyển owner, thay vì gần như toàn bộ key như modulo N đơn giản.

~~~mermaid
flowchart LR
    RING["Không gian hash vòng 0 ... 2^m-1"]
    N1["Node A token 20"]
    N2["Node B token 90"]
    N3["Node C token 160"]
    K1["Key X = 35"]
    K2["Key Y = 120"]
    K3["Key Z = 200"]
    K1 --> N2
    K2 --> N3
    K3 --> N1
~~~

Sơ đồ giản lược: key được gán cho token node kế tiếp theo chiều đi trên vòng, có wrap-around từ cuối về đầu. Các hệ thống thực tế có thể dùng token range, nhiều replica owner hoặc metadata directory để quản lý placement.

Consistent hashing giảm lượng key phải chuyển khi membership thay đổi, nhưng không tự bảo đảm mọi node có dung lượng và tải bằng nhau. Nếu node có ít token hoặc key distribution lệch, một node vẫn có thể nhận vùng lớn hơn.

## 17. Virtual nodes (vnodes)

Thay vì đặt mỗi physical node tại một token duy nhất, consistent hashing có thể tạo nhiều **virtual nodes (vnodes)** cho mỗi máy. Mỗi vnode đại diện một vị trí hoặc range trên vòng; một physical node sở hữu nhiều vnode.

~~~mermaid
flowchart TB
    RING["Hash ring với nhiều token"]
    RING --> A["Node A: vnode A1, A2, A3"]
    RING --> B["Node B: vnode B1, B2, B3"]
    RING --> C["Node C: vnode C1, C2, C3"]
~~~

Lợi ích:

- Phân tán nhiều range nhỏ trên vòng.
- Khi thêm node, có thể chuyển một số vnode từ node cũ sang node mới.
- Hỗ trợ node có capacity khác nhau bằng số vnode hoặc trọng số khác nhau.
- Giảm biến động dung lượng trên mỗi node so với chỉ một token/node.

Chi phí:

- Metadata và số range cần quản lý tăng.
- Rebalance có nhiều đơn vị nhỏ hơn.
- Vnode không tự cân bằng request skew do một key quá nóng.

## 18. Rebalancing và di chuyển partition

Khi thêm node, xóa node hoặc dung lượng giữa các node thay đổi, hệ thống cần **rebalance** để phân phối lại partition. Các bước khái quát:

1. Tính placement mới cho một số partition.
2. Chọn partition cần di chuyển.
3. Copy snapshot dữ liệu sang node đích.
4. Đồng bộ các thay đổi phát sinh trong lúc copy.
5. Fence hoặc tạm dừng ghi ở owner cũ, rồi đồng bộ nốt các thay đổi cuối.
6. Chuyển owner và epoch trong metadata theo một thao tác cutover có kiểm soát.
7. Router cập nhật partition map; request dùng map cũ phải được từ chối hoặc redirect.
8. Dọn bản cũ sau khi request đang bay đã kết thúc và không còn writer hợp lệ.

~~~mermaid
flowchart TD
    PLAN["Lập kế hoạch di chuyển"] --> COPY["Copy snapshot sang node mới"]
    COPY --> CATCHUP["Catch up writes / log"]
    CATCHUP --> FENCE["Fence hoặc khóa owner cũ"]
    FENCE --> SWITCH["Chuyển owner trong metadata"]
    SWITCH --> ROUTE["Router refresh partition map"]
    ROUTE --> CLEAN["Dọn bản cũ sau thời gian an toàn"]
~~~

Trong lúc di chuyển, cần xử lý request đang bay, retry và ghi đồng thời. Chỉ đổi metadata mà không đồng bộ dữ liệu có thể làm mất update; cho phép cả owner cũ và mới ghi không kiểm soát có thể tạo split-brain.

## 19. Epoch, fencing token và stale routing

Partition owner có thể được gắn với một **epoch** hoặc generation tăng dần. Mỗi lần chuyển owner, control plane tăng epoch. Request ghi mang epoch hiện tại; node từ chối ghi nếu request dùng epoch cũ.

Ví dụ:

| Thời điểm | Owner | Epoch |
|---|---|---:|
| Trước rebalance | shard-A | 41 |
| Sau cutover | shard-B | 42 |

Nếu router cũ vẫn gửi write tới shard-A với epoch 41, shard-A có thể từ chối vì không còn là owner. Router refresh metadata rồi thử lại tới shard-B. Fencing token giúp ngăn owner cũ tiếp tục ghi sau khi quyền sở hữu đã chuyển.

Epoch chỉ có tác dụng nếu mọi đường ghi liên quan đều kiểm tra token và nguồn cấp epoch có tính nhất quán phù hợp. Nếu một node cũ có thể tự nhận epoch cao hơn hoặc bỏ qua kiểm tra, fencing không bảo vệ được dữ liệu.

## 20. Hot key và chiến lược giảm hotspot

Khi một key nhận lượng truy cập vượt trội, mọi request cho key đó có thể tập trung vào một shard. Các cách giảm tải tùy loại thao tác:

- **Cache read:** giữ bản sao đọc gần ứng dụng hoặc ở cache phân tán.
- **Read replicas:** phân tán đọc cho cùng partition nếu consistency model cho phép.
- **Key salting:** thêm suffix/bucket vào key để chia tải ghi; cần fan-out hoặc merge khi đọc lại toàn bộ logical key.
- **Time bucketing:** chia dữ liệu theo thời gian để một key nóng không tích lũy vô hạn trong một partition.
- **Tách thực thể lớn:** chia một logical entity thành các bucket con nếu nghiệp vụ cho phép.
- **Queue và rate limit:** làm phẳng burst và giới hạn tốc độ tới một shard.

Ví dụ key salting:

~~~text
original key: campaign-2026

campaign-2026#0
campaign-2026#1
campaign-2026#2
campaign-2026#3
~~~

Các bucket có thể phân bố trên nhiều shard. Khi cần tổng hợp lượt xem, ứng dụng cộng số liệu từ các bucket. Cách này đổi một thao tác ghi tập trung thành nhiều ghi phân tán và một thao tác đọc tổng hợp; cần cân nhắc tính chính xác và độ trễ của aggregate.

Bucket có thể được chọn từ hash của event ID hoặc phân phối qua bộ đếm/round-robin. Nếu mọi lần ghi vẫn chọn cùng một bucket, salting không giảm hotspot. Với số liệu đếm, có thể dùng bộ đếm phân mảnh rồi tổng hợp; với dữ liệu cần thứ tự hoặc cập nhật số dư, phải bảo toàn invariant nghiệp vụ khi hợp nhất.

Không thể chia mọi key nóng tùy ý. Ví dụ số dư một tài khoản có yêu cầu tuần tự hóa ghi; chia thành nhiều bucket có thể làm thay đổi semantics và cần quy trình hợp nhất cẩn thận.

## 21. Scatter-gather và truy vấn nhiều shard

Nếu query không chứa shard key hoặc yêu cầu tổng hợp toàn cục, router có thể phải gửi truy vấn tới nhiều shard (**scatter**) rồi kết hợp kết quả (**gather**).

~~~mermaid
flowchart TB
    Q["Query không có shard key"] --> R["Coordinator"]
    R --> S1["Shard 1"]
    R --> S2["Shard 2"]
    R --> S3["Shard 3"]
    S1 --> G["Gather / merge"]
    S2 --> G
    S3 --> G
    G --> RES["Kết quả tổng hợp"]
~~~

Scatter-gather có thể làm tăng:

- Số network round trip.
- CPU và I/O trên nhiều shard.
- Độ trễ tổng thể, thường bị chi phối bởi shard phản hồi chậm nhất.
- Bộ nhớ cần để merge, sort hoặc aggregate.
- Rủi ro kết quả không cùng một snapshot nếu không có cơ chế snapshot phân tán.

Query planner có thể tối ưu bằng partition pruning, predicate pushdown, partial aggregation và giới hạn số shard. Thiết kế schema và index nên ưu tiên query phổ biến có thể định tuyến tới một shard hoặc một nhóm nhỏ shard.

## 22. Transaction xuyên shard

Một transaction chỉ cập nhật dữ liệu trong một shard thường đơn giản hơn transaction cập nhật nhiều shard. Khi phải cập nhật nhiều shard, hệ thống cần phối hợp commit và xử lý lỗi một phần.

Các hướng thường gặp:

- **Two-phase commit (2PC):** coordinator yêu cầu các participant prepare, rồi quyết định commit hoặc abort. Nó cung cấp atomic commit trong phạm vi giả định và triển khai phù hợp, nhưng coordinator hoặc participant có thể phải chờ khi lỗi.
- **Saga:** chia quy trình thành các transaction cục bộ và hành động bù (compensation) nếu bước sau thất bại. Saga không phải rollback vật lý toàn cục; hành động bù là nghiệp vụ mới.
- **Thiết kế locality:** đặt dữ liệu thường được cập nhật cùng nhau vào cùng shard để giảm cross-shard transaction.

Ví dụ chuyển tiền giữa hai tài khoản ở hai shard có thể cần 2PC hoặc một giao thức nghiệp vụ có trạng thái trung gian và đối soát. Không nên giả định hai lệnh UPDATE gửi tới hai shard độc lập sẽ cùng commit nguyên tử.

## 23. Replication, consistency và partition placement

Sau khi một partition được gán cho shard owner, hệ thống có thể giữ các replica của partition đó. Replica có thể phục vụ đọc hoặc tiếp quản khi primary lỗi.

Các câu hỏi cần xác định:

- Replica đồng bộ hay bất đồng bộ?
- Read có được phục vụ từ replica trễ không?
- Write được xác nhận sau khi primary ghi hay sau khi đủ replica xác nhận?
- Khi failover, node mới xác định commit point như thế nào?
- Router phát hiện owner mới bằng cơ chế nào?

Partition placement quyết định dữ liệu thuộc nhóm node nào; replication quyết định bản sao của partition được đặt ở đâu. Hai quyết định phối hợp nhưng không thay thế nhau.

## 24. Partition pruning và quản lý vòng đời dữ liệu

Trong database hỗ trợ partitioning nội bộ, optimizer có thể loại bỏ partition không liên quan tới điều kiện truy vấn. Ví dụ query theo created_at chỉ đọc các partition tháng tương ứng thay vì quét mọi dữ liệu.

Ví dụ SQL minh họa range partitioning theo tháng trong PostgreSQL:

~~~sql
CREATE TABLE orders (
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    created_at DATE NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
) PARTITION BY RANGE (created_at);

CREATE TABLE orders_2026_01
    PARTITION OF orders
    FOR VALUES FROM ('2026-01-01') TO ('2026-02-01');

CREATE TABLE orders_2026_02
    PARTITION OF orders
    FOR VALUES FROM ('2026-02-01') TO ('2026-03-01');

SELECT order_id, total_amount
FROM orders
WHERE created_at >= DATE '2026-02-01'
  AND created_at <  DATE '2026-03-01';
~~~

Đây là partitioning trong một PostgreSQL database, không tự tạo shard trên nhiều máy. Muốn phân tán qua nhiều node cần lớp sharding hoặc hệ quản trị phân tán có cơ chế placement và routing riêng.

Partitioning theo thời gian cũng hỗ trợ retention: detach/archive/drop partition cũ có thể rẻ hơn xóa từng hàng, tùy hệ quản trị và yêu cầu lưu trữ. Cần kiểm tra foreign key, index, backup và replication trước khi xóa partition.

## 25. Ví dụ router đơn giản và các giới hạn

Một router đơn giản có thể nhận shard key, tính partition rồi tra bảng owner:

~~~python
def route_request(customer_id, partition_map):
    partition_id = stable_hash(customer_id) % partition_map.partition_count
    owner = partition_map.owner_of(partition_id)
    return send_to(owner, customer_id)
~~~

Đoạn mã chỉ minh họa các bước logic. Trong hệ thống thật:

- stable_hash phải thống nhất giữa mọi client và ngôn ngữ.
- partition_map cần version và cơ chế refresh.
- Hash modulo không thuận tiện khi số partition thay đổi.
- send_to cần timeout, retry có giới hạn và idempotency khi request có thể đã tạo hiệu ứng.
- Owner có thể đang chuyển trạng thái hoặc không sẵn sàng.
- Authorization và tenant isolation phải được kiểm tra độc lập với routing.

Không để client tự tin tưởng một partition ID do người dùng gửi lên. Server phải xác thực tenant/key và xác định owner theo metadata đáng tin cậy.

## 26. Các kiểu lỗi trong định tuyến và phân vùng

| Lỗi | Nguyên nhân | Cách xử lý thường cân nhắc |
|---|---|---|
| Stale partition map | Router giữ metadata cũ | Version map, redirect, refresh và retry có giới hạn |
| Hot shard | Key hoặc request skew | Cache, salting, split key, rate limit, thêm capacity |
| Uneven storage | Range hoặc tenant có kích thước lệch | Split/merge range, di chuyển partition |
| Node unavailable | Node owner lỗi hoặc mất kết nối | Replica failover, queue/retry, circuit breaker |
| Duplicate write | Client retry sau timeout không rõ kết quả | Idempotency key, deduplication |
| Split-brain owner | Owner cũ và mới cùng nhận write | Epoch, fencing token, consensus/control plane |
| Cross-shard timeout | Một participant chậm | Deadline, partial result policy, retry/transaction recovery |
| Metadata outage | Router không lấy được partition map | Cache có kiểm soát, control plane HA, fail-safe policy |

Không nên retry vô hạn khi router gặp stale owner hoặc shard unavailable. Retry cần backoff, jitter, deadline và giới hạn ngân sách để không khuếch đại sự cố.

## 27. Quy trình thiết kế partitioning

Một quy trình thực tế:

1. **Đo workload:** dung lượng, số bản ghi, read/write rate, kích thước key, tần suất truy cập và query pattern.
2. **Xác định invariant:** dữ liệu nào phải được cập nhật cùng nhau hoặc cần transaction nguyên tử?
3. **Chọn partition key:** xét cardinality, skew, locality và khả năng định tuyến.
4. **Chọn chiến lược:** range, hash, list hoặc composite/hierarchical.
5. **Ước lượng số partition:** tính cả tăng trưởng, dung lượng node và giới hạn vận hành.
6. **Thiết kế router:** client-side, proxy, coordinator hoặc directory service.
7. **Thiết kế metadata:** version, owner, epoch và cache invalidation.
8. **Thiết kế rebalance:** snapshot copy, catch-up log, cutover, fencing và cleanup.
9. **Kiểm tra query đa shard:** scatter-gather, aggregate, join và transaction.
10. **Đo skew:** theo dõi storage, request, compute và hot key riêng biệt.
11. **Diễn tập lỗi:** node down, stale map, network partition, retry và chuyển owner.
12. **Theo dõi sau triển khai:** latency theo shard, throughput, queue, disk, CPU, replication lag và số lần route retry.

## 28. Quan sát phân bố và routing trong vận hành

Các chỉ số hữu ích:

- Số bản ghi và dung lượng byte trên mỗi partition/shard.
- Read/write requests mỗi giây theo shard.
- CPU, memory, disk IOPS và network throughput theo node.
- p50/p95/p99 latency theo partition key hoặc route.
- Số request scatter-gather và số shard tham gia mỗi query.
- Queue depth, replication lag và transaction abort.
- Số partition đang di chuyển, tốc độ copy và thời gian catch-up.
- Tỷ lệ request bị redirect do stale metadata.
- Top key theo tần suất đọc/ghi và kích thước dữ liệu.

Không chỉ nhìn trung bình toàn cụm. Một cluster có CPU trung bình 35% vẫn có thể có một shard đạt 100% CPU và trở thành bottleneck. Dashboard cần hiển thị phân vị và top shard/key.

## 29. Những nhầm lẫn thường gặp

1. **Đồng nhất partitioning với replication:** partition giữ các phần khác nhau; replica giữ bản sao cùng phần dữ liệu.
2. **Cho rằng partitioning luôn đồng nghĩa sharding:** partition có thể nằm trên cùng một máy; sharding thường phân tán qua nhiều node.
3. **Cho rằng hash partitioning bảo đảm tải đều:** hash có thể cân bằng số key nhưng không cân bằng tần suất truy cập.
4. **Cho rằng range partitioning luôn tốt cho query:** query không có range predicate phù hợp có thể phải quét nhiều partition.
5. **Cho rằng shard key chỉ ảnh hưởng lưu trữ:** nó còn quyết định routing, locality, transaction và hotspot.
6. **Cho rằng hash modulo dễ mở rộng số node:** thay đổi N có thể làm phần lớn key đổi shard.
7. **Cho rằng consistent hashing tự cân bằng mọi thứ:** nó giảm phạm vi remap khi membership đổi, nhưng vẫn cần token/vnode và theo dõi skew.
8. **Cho rằng một key nóng có thể được giải quyết chỉ bằng thêm node:** mọi request của cùng key vẫn có thể về cùng owner.
9. **Cho rằng router cache map không cần version:** metadata cũ có thể gửi write tới owner đã mất quyền.
10. **Cho rằng rebalance chỉ là copy file:** cần đồng bộ write mới, fencing, cutover và cleanup.
11. **Cho rằng scatter-gather có chi phí bằng một query đơn shard:** độ trễ và tài nguyên phụ thuộc số shard tham gia và shard chậm nhất.
12. **Cho rằng transaction nhiều shard tự động nguyên tử:** cần 2PC, saga hoặc thiết kế nghiệp vụ phù hợp.
13. **Cho rằng partitioning PostgreSQL tạo database cluster:** table partitioning nội bộ không tự phân tán dữ liệu qua nhiều máy.
14. **Cho rằng số lượng key đều đồng nghĩa dung lượng và compute đều:** cần đo storage skew, request skew và compute skew riêng.

## 30. Ghi nhớ

Partitioning chia dataset thành các phần; sharding phân bố các phần đó qua nhiều node. Partition key quyết định dữ liệu nằm ở đâu và thường cũng quyết định request được định tuyến thế nào. Range phù hợp dữ liệu có thứ tự và query theo khoảng; hash giúp phân tán key; list ánh xạ miền giá trị hữu hạn; composite key có thể tạo partition nhiều cấp.

Router dùng client-side map, proxy, coordinator hoặc directory service để tìm owner. Hash modulo đơn giản nhưng thay đổi số shard có thể remap nhiều key; consistent hashing cùng virtual nodes giảm phạm vi di chuyển khi membership đổi. Tuy nhiên, không thuật toán nào tự loại bỏ hot key hoặc request skew. Rebalancing cần copy, catch-up, fencing, chuyển owner và cập nhật routing có kiểm soát.

Query không chứa shard key có thể cần scatter-gather; transaction nhiều shard cần cơ chế phối hợp như 2PC hoặc saga. Partitioning khác replication, và table partitioning trên một database không tự tạo sharding phân tán. **Hãy chọn partition key từ workload và invariant nghiệp vụ, sau đó thiết kế routing, rebalance và quan sát skew như các phần của cùng một hệ thống.**
