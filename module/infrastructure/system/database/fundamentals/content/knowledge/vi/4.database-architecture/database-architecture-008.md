# Một nút và nhiều nút: giới thiệu sao chép, phân mảnh và các đánh đổi

Một cơ sở dữ liệu hoạt động tốt trên máy đơn có thể gặp giới hạn khi số người dùng, lượng dữ liệu hoặc yêu cầu sẵn sàng tăng lên. Có hai hướng kiến trúc quan trọng cần phân biệt: **sao chép (replication)** tạo các bản sao của dữ liệu trên nhiều nút, còn **phân mảnh (sharding)** chia dữ liệu thành các phần để nhiều nút cùng lưu giữ và xử lý. Chúng giải quyết những vấn đề khác nhau và thường được kết hợp trong hệ thống phân tán.

Bài này thuộc chương **Kiến trúc cơ sở dữ liệu** của **DATABASE_FUNDAMENTALS**. Người học cần hiểu những lựa chọn kiến trúc nền tảng của hệ quản trị cơ sở dữ liệu (DBMS), từ mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn cho đến truy vấn SQL, giao dịch, truy cập đồng thời, chỉ mục, kết nối và vận hành kho dữ liệu. Trọng tâm ở đây là quyết định **khi nào nên dùng một nút, khi nào cần nhiều nút, và cái giá phải trả về tính nhất quán, độ trễ, khả năng phục hồi và vận hành**.

Chúng ta dùng ví dụ một ứng dụng bán hàng có ba loại dữ liệu:

- `customers`: tài khoản khách hàng, địa chỉ liên hệ.
- `orders` và `order_items`: đơn hàng và các dòng sản phẩm đã mua.
- `inventory`: số lượng còn lại của từng sản phẩm.

Ứng dụng cần lưu đơn chính xác, không bán quá tồn kho, xem lịch sử đơn nhanh và vẫn phục vụ được khi một máy gặp sự cố. Những yêu cầu này cho thấy **hiệu năng** và **tính đúng đắn** phải được cân nhắc đồng thời.

## 1. Một nút và nhiều nút khác nhau ở đâu?

**Nút (node)** trong ngữ cảnh này là một thành phần chạy DBMS, thường được gắn với một máy ảo, máy vật lý hoặc môi trường chạy có tài nguyên và miền lỗi xác định. “Một nút” không có nghĩa ứng dụng cũng chỉ chạy trên một máy: nhiều ứng dụng có thể kết nối tới cùng một máy chủ cơ sở dữ liệu. Ngược lại, “nhiều nút” có thể là nhiều tiến trình hoặc máy cùng phục vụ một hệ dữ liệu, nhưng **chỉ thực sự tăng khả năng chịu lỗi khi chúng không cùng phụ thuộc vào một điểm lỗi chung**.

Một kiến trúc DBMS một nút điển hình:

```mermaid
flowchart LR
    U["Người dùng"] --> A["Ứng dụng/API"]
    A --> D["DBMS trên một nút<br/>Dữ liệu + chỉ mục + transaction log"]
    D --> S["Lưu trữ"]
    D -. "Sao lưu theo lịch" .-> B["Kho bản sao lưu"]
```

Ở đây, DBMS trên một nút nhận các thao tác đọc/ghi, kiểm tra khóa và ràng buộc, điều phối transaction, duy trì chỉ mục và bảo đảm độ bền theo cơ chế của nó. Ứng dụng có thể mở nhiều kết nối, nhưng việc xử lý dữ liệu thường tập trung tại một máy chủ DBMS.

### Điểm mạnh của kiến trúc một nút

- **Dễ hiểu và triển khai:** có ít thành phần mạng, ít trạng thái phân tán, đường truy vấn và log tập trung hơn.
- **Giao dịch thuận lợi:** DBMS quan hệ thường cung cấp ACID, khóa, ràng buộc khóa ngoại và truy vấn `JOIN` trong phạm vi một hệ quản trị.
- **Truy vấn linh hoạt:** có thể tối ưu bằng chỉ mục, kế hoạch thực thi và cải tiến lược đồ trước khi phải phân phối dữ liệu.
- **Vận hành đơn giản hơn:** sao lưu, giám sát, nâng cấp và kiểm tra hiệu năng thường có ít trường hợp lỗi hơn.

### Giới hạn cần nhận diện

- **Giới hạn tài nguyên:** CPU, RAM, tốc độ I/O, băng thông và dung lượng lưu trữ hữu hạn.
- **Điểm lỗi đơn:** nếu máy, ổ đĩa, hệ điều hành hoặc DBMS dừng, dịch vụ dữ liệu có thể bị gián đoạn cho đến khi phục hồi.
- **Bảo trì gây gián đoạn:** nâng cấp hay thao tác lớn có thể cần dừng dịch vụ nếu chưa có cơ chế chuyển đổi dự phòng.
- **Tranh chấp tài nguyên:** đọc phân tích nặng, ghi giao dịch và bảo trì chỉ mục có thể làm ảnh hưởng lẫn nhau.

Một nút vẫn có thể là lựa chọn **đúng và đủ** cho nhiều ứng dụng. Trước khi tăng số nút, nên đo truy vấn chậm, sửa chỉ mục và lược đồ, quản lý connection pool, cải thiện cache, kiểm tra cấu hình, tối ưu dung lượng và xác định điểm nghẽn thực. Nhiều nút không tự động sửa được câu SQL kém hoặc khóa nghiệp vụ thiết kế sai.

## 2. Mở rộng dọc và mở rộng ngang

| Cách mở rộng | Thao tác | Có thể giúp gì? | Giới hạn/đánh đổi |
| --- | --- | --- | --- |
| **Mở rộng dọc (scale up)** | Tăng CPU, RAM, IOPS, dung lượng hoặc dùng máy mạnh hơn | Tăng năng lực nút hiện tại mà ít thay đổi ứng dụng | Giá tài nguyên tăng; vẫn có giới hạn phần cứng và điểm lỗi đơn nếu chỉ một nút |
| **Mở rộng ngang đọc** | Thêm các replica có thể phục vụ truy vấn đọc | Giảm tải đọc trên nút ghi chính ở những truy vấn cho phép trễ | Lag giữa các bản sao; truy vấn ghi thường vẫn về nút có quyền ghi |
| **Mở rộng ngang dữ liệu/ghi** | Chia dữ liệu thành shard trên nhiều nút hoặc nhóm nút | Phân phối lưu trữ và khối lượng ghi/đọc theo khóa | Routing, truy vấn xuyên shard, thay đổi phân bố và giao dịch phức tạp hơn |
| **Tách OLTP và OLAP** | Chuyển báo cáo nặng sang pipeline và kho dữ liệu phân tích | Tránh tranh tài nguyên với giao dịch, tối ưu tổng hợp lịch sử | Chi phí đồng bộ, xử lý chất lượng dữ liệu và độ trễ của báo cáo |

Không phải tăng số máy là mở rộng cùng một chiều. **Sao chép toàn bộ dữ liệu lên ba nút không làm tổng dữ liệu khác nhau được chia ba**: mỗi nút vẫn có thể phải giữ gần như cùng một tập dữ liệu. Ngược lại, **chia dữ liệu lên ba shard không tự bảo đảm dự phòng**: nếu một shard chỉ có một bản, mất nút chứa shard đó vẫn mất khả năng truy cập phần dữ liệu tương ứng.

## 3. Replication: giữ nhiều bản sao của cùng dữ liệu

**Sao chép (replication)** là duy trì nhiều bản sao dữ liệu ở các nút. Các bản sao có thể giúp tăng tính sẵn sàng, khôi phục nhanh hơn khi một nút dừng và, trong một số kiến trúc, chia tải đọc.

Ví dụ mô hình **primary–replica** (cũng gọi leader–follower trong nhiều hệ):

```mermaid
flowchart LR
    A["Ứng dụng"] -- "Ghi" --> P["Primary<br/>nhận ghi"]
    A -. "Đọc cho phép trễ" .-> R1["Read replica 1"]
    A -. "Đọc cho phép trễ" .-> R2["Read replica 2"]
    P -- "Truyền thay đổi" --> R1
    P -- "Truyền thay đổi" --> R2
```

Trong mô hình này, primary thường nhận thao tác ghi và gửi các thay đổi tới replica. Replica có thể phục vụ một số truy vấn đọc nếu công nghệ và cấu hình cho phép. Khi primary dừng, **failover** có thể chọn/promote replica phù hợp thành primary mới, nhưng cần cơ chế ngăn hai primary cùng nhận ghi trái phép.

### Replication không đồng nghĩa backup

| Replication | Backup |
| --- | --- |
| Giữ bản sao hoạt động, thường cập nhật gần với nguồn | Lưu điểm phục hồi tại một hoặc nhiều thời điểm |
| Có thể hỗ trợ truy cập liên tục và failover | Hỗ trợ khôi phục sau xóa nhầm, hỏng dữ liệu, ransomware hoặc lỗi logic |
| Lệnh `DELETE` sai có thể được sao chép sang replica | Backup đủ cũ và còn nguyên có thể khôi phục bản ghi trước khi xóa |
| Cần theo dõi lag, đồng bộ, replica và chuyển vai trò | Cần chính sách lưu giữ, kiểm tra tính toàn vẹn và diễn tập restore |

Muốn bảo vệ dữ liệu quan trọng, thường cần **cả replication và backup**, với vị trí lưu trữ và miền lỗi được tính toán.

### 3.1. Sao chép đồng bộ và bất đồng bộ

**Replication đồng bộ (synchronous)** thường yêu cầu một hoặc nhiều replica đạt điều kiện xác nhận nào đó **trước khi** primary báo giao dịch ghi thành công. Điều kiện đó có thể là đã nhận, đã ghi log bền vững hoặc đã áp dụng bản ghi, tùy DBMS và cấu hình. Vì vậy, không nên mặc định từ “đồng bộ” nghĩa là mọi replica đã cho kết quả đọc mới giống nhau vào đúng thời điểm phản hồi.

**Replication bất đồng bộ (asynchronous)** cho phép primary báo ghi thành công trước khi replica bắt kịp. Đổi lại, nếu primary hỏng trong khoảng trễ đồng bộ, bản sao được nâng lên có thể **chưa chứa các ghi đã được ứng dụng nhận là thành công**.

| Tiêu chí | Đồng bộ | Bất đồng bộ |
| --- | --- | --- |
| Đường ghi | Có thể phải chờ xác nhận từ replica | Thường không chờ replica bắt kịp |
| Độ trễ ghi | Tăng khi replica/mạng chậm | Thường thấp hơn trên đường ghi chính |
| Rủi ro mất ghi đã xác nhận khi primary chết | Có thể giảm theo mức đồng bộ và failover được cấu hình | Có thể mất những thay đổi chưa tới replica được chọn |
| Khả năng tiếp tục ghi nếu replica mất liên lạc | Có thể bị ảnh hưởng nếu không đủ replica đáp ứng yêu cầu | Primary thường tiếp tục ghi nếu còn đủ điều kiện cục bộ |
| Gánh nặng vận hành | Theo dõi quorum, timeout, chuyển đổi vai trò | Theo dõi lag và giới hạn mất dữ liệu có thể chấp nhận |

Một hệ thống có thể dùng **kiểu phối hợp hỗn hợp**, ví dụ yêu cầu một replica xác nhận đồng bộ và sao chép bất đồng bộ sang replica khác ở xa. Phải xem quy tắc **commit acknowledgment** cụ thể của sản phẩm, không chỉ nhìn nhãn “sync/async”.

### 3.2. Replication lag và đọc dữ liệu cũ

Tình huống thường gặp:

1. Khách tạo đơn `order-101` trên primary và nhận phản hồi thành công.
2. Giao diện lập tức gọi API xem đơn, nhưng API đọc từ replica chậm vài giây.
3. Replica chưa áp dụng bản ghi mới, nên API trả về “không tìm thấy”.

Đây là ví dụ thiếu **read-your-writes consistency** khi đọc từ replica. Một số cách xử lý:

- Đọc trạng thái ngay sau khi ghi từ primary hoặc một nguồn có bảo đảm nhất quán phù hợp.
- Duy trì phiên/định tuyến để các lần đọc liên quan đi tới nút đã thấy ghi.
- Chờ replica đạt vị trí log/phiên bản dữ liệu cần thiết trước khi trả kết quả nếu DBMS hỗ trợ.
- Chấp nhận đọc trễ có thông báo rõ cho các giao diện không yêu cầu thời gian thực, như thống kê xu hướng.

Đừng coi `SELECT` trả về kết quả là bằng chứng chắc chắn dữ liệu mới nhất đã xuất hiện trên mọi replica. Độ mới của bản ghi phụ thuộc thiết kế replication và định tuyến đọc.

### 3.3. Các dạng topology khác

- **Một leader, nhiều follower:** đường ghi đơn giản hơn; hợp với nhiều hệ giao dịch. Điểm nóng ghi còn tập trung ở leader.
- **Nhiều leader (multi-leader):** nhiều vùng/nút có thể nhận ghi, đôi khi cải thiện độ trễ ghi theo địa lý nhưng đòi hỏi giải quyết ghi xung đột và thứ tự thay đổi.
- **Không leader (leaderless hoặc quorum-oriented):** nhiều replica có thể tham gia đọc/ghi và đối chiếu phiên bản; khả năng nhất quán tùy cơ chế của DBMS, quorum, sửa chữa và xử lý xung đột.

Không phải DBMS nào cũng hỗ trợ các topology trên hoặc hỗ trợ như nhau. “Multi-leader” không tự động giải quyết cập nhật đồng thời một dòng ở hai nơi; “leaderless” không có nghĩa bất cứ hai thao tác nào cũng được sắp thành một trật tự toàn cục.

## 4. Failover: khi nút đang ghi gặp sự cố

Một quá trình failover có thể gồm:

1. **Phát hiện lỗi** bằng health check và bằng chứng phù hợp; tránh kết luận sai khi chỉ do mạng chậm.
2. **Đảm bảo chỉ có một bên được quyền ghi** theo cơ chế bầu chọn/điều phối và *fencing* (vô hiệu hóa quyền ghi của primary cũ).
3. **Chọn replica đủ điều kiện** dựa trên trạng thái, mức đồng bộ và chính sách mất dữ liệu.
4. **Chuyển định tuyến kết nối** của ứng dụng qua primary mới.
5. **Phục hồi và tái đồng bộ** primary cũ trước khi cho nó tham gia lại.

Nếu primary cũ còn chạy nhưng bị cô lập mạng, đồng thời replica khác được thăng cấp mà cả hai vẫn nhận ghi, xảy ra nguy cơ **split-brain**. Hậu quả là các lịch sử ghi có thể rẽ nhánh và khó hòa giải. Các hệ có bầu leader và quorum thường thiết kế quy tắc ngăn split-brain, nhưng cấu hình, hạ tầng, fencing và cơ chế failover vẫn rất quan trọng.

**Thời gian phát hiện và chuyển đổi** thường tạo khoảng gián đoạn; tăng số replica không bảo đảm ứng dụng “không bao giờ lỗi”. Ứng dụng phải chuẩn bị cho kết nối bị ngắt, transaction chưa rõ kết quả commit, timeout và retry có kiểm soát.

### RPO và RTO: hai câu hỏi khác nhau

- **RPO (Recovery Point Objective):** tối đa có thể chấp nhận mất bao nhiêu dữ liệu khi xảy ra sự cố, tính theo khoảng thời gian. RPO mục tiêu 5 phút nghĩa là thiết kế nhằm tránh mất dữ liệu mới hơn mức đó trong những kịch bản đã xác định; nó không tự động được bảo đảm chỉ vì có replica.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để đưa dịch vụ trở lại mức vận hành được chấp nhận.

Ví dụ: một website thông tin có thể chịu mất vài phút thống kê truy cập, nhưng hệ thống thanh toán cần yêu cầu chặt hơn cho giao dịch đã xác nhận. RPO, RTO phải đi kèm kịch bản lỗi và phép thử phục hồi; không nên trộn **mục tiêu** với **thời gian đo được**.

## 5. Sharding: chia dữ liệu giữa nhiều phần

**Phân mảnh (sharding)** là chia một tập dữ liệu thành nhiều **shard**, thường theo hàng/bản ghi (horizontal sharding), để các shard được lưu hoặc xử lý trên các nút/nhóm nút khác nhau. Mỗi shard chỉ giữ một tập con có chủ đích của tổng dữ liệu.

Giả sử có hàng triệu đơn hàng. Ta phân phối các đơn dựa vào `customer_id`:

```mermaid
flowchart TD
    A["Ứng dụng"] --> R["Router / shard directory"]
    R --> S1["Shard A<br/>nhóm khách 1"]
    R --> S2["Shard B<br/>nhóm khách 2"]
    R --> S3["Shard C<br/>nhóm khách 3"]
    S1 --> D1["Orders + order_items"]
    S2 --> D2["Orders + order_items"]
    S3 --> D3["Orders + order_items"]
```

Ở ví dụ này, một khách hàng có thể được định tuyến tới một shard phụ trách các đơn của họ, giúp truy vấn lịch sử theo khách chỉ cần đến shard phù hợp. Tuy nhiên, khi báo cáo “doanh thu toàn hệ thống theo ngày”, ứng dụng có thể phải tổng hợp qua nhiều shard hoặc dùng kho dữ liệu phân tích.

### 5.1. Phân biệt shard và partition

Các từ này đôi khi được dùng thay thế, nhưng nên làm rõ:

- **Partition** là phần dữ liệu được chia theo một quy tắc, ví dụ các tháng trong một bảng partitioned trên **cùng một DBMS/nút**. Việc partition trong DBMS không mặc định có nghĩa dữ liệu đã nằm trên nhiều máy.
- **Shard** thường nhấn mạnh việc phân phối tập con dữ liệu qua các **nút hoặc nhóm nút độc lập về lưu trữ/khả năng xử lý**.
- **Replica** là **bản sao** của một tập dữ liệu hoặc shard, không phải một tập con khác vì mục tiêu chia tải lưu trữ.

Một hệ phân tán có thể tự quản lý hàng trăm partition nội bộ và đặt chúng lên các node. Ở tầng ứng dụng, khái niệm shard được xác định theo lược đồ định tuyến mà ứng dụng/DBMS dùng. Mối quan hệ chính xác giữa shard, partition, tablet, chunk hoặc range tùy sản phẩm.

### 5.2. Chọn khóa shard

**Shard key** là thông tin dùng để quyết định dữ liệu thuộc shard nào. Một số chiến lược:

| Chiến lược | Ví dụ | Điểm mạnh | Rủi ro |
| --- | --- | --- | --- |
| **Theo khoảng (range)** | `customer_id` 1–100.000 ở A, 100.001–200.000 ở B | Đọc một dải khóa liền nhau thuận lợi | Khóa tăng dần dễ tạo shard nóng ở khoảng cuối; phân bố không đều |
| **Băm (hash)** | Băm `customer_id`, ánh xạ giá trị sang bucket và shard | Có thể trải đều dữ liệu nếu khóa đủ đa dạng | Truy vấn dải trên khóa gốc khó tối ưu; thay đổi số shard phải xử lý ánh xạ |
| **Theo danh sách/địa lý/tenant** | Mỗi nhóm tenant hoặc vùng thuộc một shard | Hữu ích khi có yêu cầu cô lập, pháp lý, vận hành | Một tenant/vùng quá lớn sẽ thành shard nóng |
| **Theo thời gian** | Dữ liệu tháng 1 ở shard A, tháng 2 ở B | Hợp dữ liệu sự kiện và chính sách lưu giữ | Ghi hiện tại có thể tập trung vào shard mới nhất |

Khóa shard tốt thường **có sẵn trong các truy vấn quan trọng, phân bố tải hợp lý và giúp giữ các bản ghi cần transaction cùng shard**. Nếu truy vấn không cung cấp khóa shard, hệ thống có thể phải thực hiện *scatter–gather*: gửi yêu cầu đến nhiều shard rồi hợp nhất kết quả.

Ví dụ, nếu shard theo `customer_id`, câu “lấy đơn của khách 42” có đường đi rõ; câu “lấy tất cả đơn chứa sản phẩm 99 ở mọi khách” không có đường đi rõ nếu không có chỉ mục/phép tổng hợp phân tán riêng.

### 5.3. Cách định tuyến dữ liệu

Một phương án đơn giản cho thí nghiệm là:

```text
shard_id = hash(customer_id) % số_shard
```

Nhưng cách này có một điểm yếu: đổi `số_shard` từ 4 sang 5 sẽ làm **nhiều khóa chuyển shard**, gây tốn chi phí chuyển dữ liệu. Một hệ thống thực tế thường dùng **virtual buckets**, **consistent hashing** hoặc **shard directory** để kiểm soát sự di chuyển.

Ví dụ dùng virtual bucket:

```text
customer_id
  → stable_hash(customer_id)
  → virtual_bucket (ví dụ 1 trong 256 bucket)
  → shard_directory[bucket]
  → shard vật lý được chỉ định

Ứng dụng cần tra cứu đường đi có hiệu lực hiện tại;
khi di chuyển bucket, phải xử lý dữ liệu và ghi đồng thời an toàn.
```

Không có chiến lược nào miễn phí. Thêm shard thường đòi hỏi **rebalance/resharding**, theo dõi dữ liệu đã chuyển, kiểm tra truy vấn trong giai đoạn di chuyển và xử lý thay đổi định tuyến của client.

### 5.4. Hot shard và skew

Giả sử 90% doanh thu đến từ một khách hàng doanh nghiệp lớn, và toàn bộ đơn của khách đó cùng nằm một shard theo `customer_id`. Dù tổng dữ liệu được trải đều qua nhiều shard, shard phục vụ khách hàng này vẫn có thể quá tải.

**Phân bố số hàng đều không đồng nghĩa phân bố lưu lượng đều.** Cần quan sát cả lượt đọc/ghi, số kết nối, CPU, độ trễ, dung lượng, khóa và độ lớn giao dịch theo shard. Đôi khi phải chia một tenant lớn thành nhiều phần hoặc dùng chiến lược lưu trữ riêng, nhưng điều này làm thay đổi cách đọc và bảo đảm giao dịch của tenant đó.

## 6. Kết hợp sharding và replication

Kiến trúc nhiều nút thực tế thường cần **cả phân mảnh và sao chép**: mỗi shard có một hoặc nhiều replica để giảm rủi ro mất truy cập khi nút lỗi.

```mermaid
flowchart TD
    APP["Ứng dụng"] --> ROUTER["Bộ định tuyến theo shard key"]
    ROUTER --> A["Shard A"]
    ROUTER --> B["Shard B"]
    A --> AP["A: primary"]
    A --> AR["A: replica"]
    B --> BP["B: primary"]
    B --> BR["B: replica"]
    AP -- "Sao chép A" --> AR
    BP -- "Sao chép B" --> BR
```

Nhìn vào sơ đồ:

- Shard A và B chứa **những tập dữ liệu khác nhau**.
- Primary và replica của shard A chứa **các bản sao của tập A**.
- Tương tự với shard B; một số sản phẩm không dùng khái niệm primary cho mọi shard, nhưng vẫn có placement/replication.
- Chuyển failover trên shard A không nhất thiết làm shard B ngừng; tuy nhiên, router hay dịch vụ điều phối chung vẫn có thể là điểm lỗi nếu chưa thiết kế dự phòng.

**Ví dụ số lượng bản sao:** có 4 shard logic, mỗi shard lưu 3 replica, vậy có **12 bản đặt dữ liệu (shard copies)**. Không nhất thiết cần 12 máy riêng: một nút vật lý có thể lưu nhiều shard replica tùy kiến trúc và ràng buộc placement. Để chịu lỗi máy, các replica của **cùng shard** cần được đặt trên những miền lỗi thích hợp.

Nếu tổng dữ liệu logic ước tính 600 GB và mỗi shard có 3 bản đầy đủ, riêng phần bản sao của dữ liệu có thể vào khoảng **1,8 TB trước khi tính chỉ mục, log, metadata, overhead và cách nén**. Replication tăng dung lượng lưu thực tế. Sharding có thể giảm lượng dữ liệu logic **mỗi nhóm shard** phải giữ, nhưng không làm biến mất chi phí số bản sao.

## 7. Nhất quán dữ liệu: cùng một sự thật nhưng nhiều bản quan sát

Khi chỉ có một nút, hai truy vấn vẫn có thể thấy các trạng thái khác nhau vì isolation level và giao dịch đồng thời. Khi dữ liệu được sao chép hoặc phân mảnh, còn có thêm độ trễ mạng, thứ tự cập nhật và phạm vi phối hợp giữa các nút.

Cần phân biệt:

- **ACID transaction:** tính nguyên tử, nhất quán đối với các quy tắc đã định nghĩa, cô lập và bền vững của một giao dịch.
- **Replication consistency:** những bản sao và client khác nhau nhìn thấy giá trị cập nhật như thế nào, vào thời điểm nào.
- **Isolation level:** mức độ các giao dịch đồng thời ảnh hưởng tới quan sát và kết quả của nhau.
- **Application consistency:** các quy tắc nghiệp vụ như “một đơn đã thanh toán phải có khoản thu tương ứng” hoặc “không bán âm tồn kho”.

Một hệ có replication mạnh vẫn có thể cho ứng dụng **ghi sai nghiệp vụ** nếu không thực thi ràng buộc đúng; ngược lại, một hệ eventual consistency vẫn có thể phù hợp khi độ trễ đồng bộ và khả năng sửa sai được chấp nhận.

### 7.1. Một số mô hình quan sát thường gặp

| Khái niệm | Ý nghĩa thực dụng | Ví dụ |
| --- | --- | --- |
| **Strong/linearizable consistency** | Các thao tác phù hợp bảo đảm quan sát như có một thứ tự tại những thời điểm hợp lệ, theo mô hình được hệ cung cấp | Sau khi ghi đã hoàn tất, các lần đọc linearizable sau đó thấy cập nhật hoặc cập nhật mới hơn |
| **Eventual consistency** | Khi ngừng cập nhật và các điều kiện hoạt động được thỏa, các replica cuối cùng hội tụ | Feed sự kiện có thể chậm vài giây so với nguồn |
| **Read-your-writes** | Một phiên có thể đọc lại điều nó vừa ghi | Vừa đổi địa chỉ giao hàng rồi mở trang địa chỉ sẽ thấy giá trị mới |
| **Causal consistency** | Những thao tác có quan hệ nhân quả được quan sát theo thứ tự hợp lý | Bản trả lời không nên xuất hiện trước sự kiện mà nó phản hồi theo ngữ cảnh nhân quả được bảo đảm |
| **Snapshot consistency** | Đọc các bản ghi từ một ảnh chụp nhất quán theo cơ chế được cung cấp | Một báo cáo không ghép một phần dữ liệu trước và một phần sau của cùng tập thay đổi nếu dùng snapshot phù hợp |

Tên mức nhất quán và cách hiện thực **khác nhau giữa DBMS**. Không nên lấy khả năng đọc `QUORUM` ở một sản phẩm rồi mặc định nó cung cấp transaction đa hàng hoặc tuyến tính hóa mọi thao tác.

### 7.2. Quorum là ý tưởng gì?

Trong một số hệ replication, giả sử có `N` replica cho một đối tượng, ghi yêu cầu `W` phản hồi, đọc hỏi `R` replica. Điều kiện **`R + W > N`** tạo sự **giao nhau về tập replica** giữa những lần đọc và ghi đạt quorum, dưới giả thiết mô hình replica/quorum phù hợp.

Ví dụ `N = 3, W = 2, R = 2`: các tập gồm hai replica luôn có ít nhất một replica chung. Nhưng **sự giao nhau một mình không đủ bảo đảm linearizability**. Để suy ra điều gì được nhìn thấy, còn phải biết DBMS chọn phiên bản mới thế nào, xử lý ghi đồng thời ra sao, có sloppy quorum, conflict resolution, repair hay lỗi mạng nào, và quy tắc xác nhận dữ liệu. Dùng công thức như công cụ **lập luận ban đầu**, không như cam kết độc lập khỏi sản phẩm.

## 8. Giao dịch khi dữ liệu nằm trên nhiều shard

Trong DBMS quan hệ đơn nút, một transaction thường có thể cập nhật nhiều bảng:

```sql
BEGIN;

UPDATE inventory
SET quantity_available = quantity_available - 1
WHERE product_id = 101
  AND quantity_available >= 1;

-- Ứng dụng kiểm tra UPDATE đã ảnh hưởng đúng 1 hàng.
-- Sau đó mới ghi orders/order_items trong cùng transaction.

COMMIT;
```

Đây chỉ là **khung minh họa**. Trong hệ thống thật, nếu `UPDATE` không ảnh hưởng hàng nào hoặc thao tác tạo đơn lỗi thì cần **ROLLBACK**; không được gọi `COMMIT` vô điều kiện. Giá trị khách, đơn và dòng hàng phải được kiểm tra và ghi đầy đủ theo nghiệp vụ.

Khi `orders` được shard theo `customer_id` nhưng `inventory` được shard theo `product_id`, một thao tác đặt hàng có thể chạm **hai shard khác nhau**. Transaction cục bộ ở shard đơn **không tự bao trùm** cập nhật ở shard tồn kho.

Một số hệ hỗ trợ **distributed transaction**, có thể dùng điều phối đồng thuận, commit phân tán hoặc các cơ chế khác. Ví dụ mô hình **two-phase commit (2PC)** có giai đoạn chuẩn bị rồi giai đoạn quyết định commit/abort giữa các thành viên, nhưng có chi phí mạng, phối hợp và những tình huống chờ khi lỗi. Không phải mọi DBMS dùng 2PC, và 2PC tự nó không giải quyết toàn bộ vấn đề tính sẵn sàng, điều phối leader hay phục hồi.

Nếu không dùng giao dịch ACID xuyên shard, một phương án nghiệp vụ là **saga**, tức chia thành các giao dịch cục bộ và có bước bù trừ khi chuỗi thao tác không hoàn tất.

Ví dụ khung quy trình đặt hàng:

```mermaid
flowchart TD
    A["Nhận yêu cầu với request_id duy nhất"] --> B["Ghi yêu cầu đặt hàng PENDING"]
    B --> C["Yêu cầu giữ hàng tại dịch vụ tồn kho"]
    C --> D{"Giữ hàng thành công?"}
    D -- "Có" --> E["Xác nhận đơn và bước tiếp theo"]
    D -- "Không" --> F["Đánh dấu không thành công"]
    E --> G["Hoàn tất sau các điều kiện nghiệp vụ"]
    F --> H["Trả lý do và cho phép thử lại hợp lệ"]
```

Sơ đồ này **chưa mô tả đủ bài toán thanh toán thực tế**, mà cho thấy một cách phân rã trách nhiệm: cần có định danh yêu cầu để chống ghi trùng, trạng thái trung gian, timeout và cơ chế hoàn tác/giải phóng giữ hàng khi các bước sau thất bại.

Các kỹ thuật thường cần khi phối hợp nhiều shard/dịch vụ:

- **Idempotency:** yêu cầu cùng `request_id` được xử lý lặp lại mà không nhân đôi kết quả kinh doanh.
- **Outbox pattern:** ghi trạng thái nghiệp vụ và sự kiện dự kiến gửi đi trong cùng giao dịch cục bộ; sau đó một tiến trình xuất sự kiện có retry. Phía nhận vẫn cần chống xử lý trùng.
- **Compensation:** hành động nghiệp vụ để bù lại một bước trước đó, ví dụ giải phóng hàng giữ. Đây không nhất thiết là rollback vật lý tức thời của toàn bộ chuỗi.
- **Deadline/timeout và trạng thái rõ ràng:** tránh giữ tài nguyên vô thời hạn khi một thành phần không phản hồi.
- **Reconciliation:** kiểm tra định kỳ các đơn treo hoặc trạng thái giữa nhiều hệ không khớp, từ đó xử lý an toàn.

Nếu nghiệp vụ yêu cầu những bất biến mạnh giữa dữ liệu ở nhiều shard, cần đánh giá **liệu có nên đặt chúng cùng shard**, dùng DBMS có transaction phân tán phù hợp, hay thay đổi ranh giới nghiệp vụ. Chuyển từ một DBMS một nút sang nhiều shard mà vẫn giả định mọi ràng buộc khóa ngoại và unique key tự động có hiệu lực toàn cục là một lỗi thiết kế phổ biến.

## 9. Khóa, chỉ mục và truy vấn thay đổi khi sharding

Một thiết kế bảng quan hệ ban đầu:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE INDEX idx_orders_customer_created
    ON orders (customer_id, created_at DESC);
```

Trên **một nút**, truy vấn sau có thể dùng chỉ mục để tìm lịch sử đơn:

```sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC
LIMIT 20;
```

Sau khi shard theo `customer_id`, ứng dụng cần biết **đường đi đến shard của khách 42**. Chỉ mục `(customer_id, created_at)` tại từng shard có thể hỗ trợ tìm trong shard đó, nhưng **không tự định tuyến truy vấn tới shard đúng**. Routing là thành phần bổ sung, có thể do DBMS phân tán thực hiện hoặc ứng dụng đảm nhiệm.

Các vấn đề thiết kế dữ liệu trở nên rõ hơn:

| Chủ đề | Khi dùng một DBMS/nút | Khi dữ liệu chia nhiều shard |
| --- | --- | --- |
| **Primary key** | DBMS thường kiểm tra duy nhất trong toàn bảng do nó quản lý | Phải xác định tính duy nhất có được bảo đảm **toàn cục** hay chỉ trong shard; khóa dạng `(shard_key, local_id)` hoặc ID toàn cục là những hướng thiết kế |
| **Unique constraint** | Ví dụ email duy nhất dễ khai báo trên bảng quan hệ | Email có thể nằm trên nhiều shard; cần định tuyến, chỉ mục toàn cục hoặc cơ chế điều phối |
| **Foreign key** | FK giữa các bảng cùng DBMS thường có thể được kiểm tra trực tiếp | FK xuyên shard có thể không được hỗ trợ hoặc có chi phí đáng kể; cần xác minh khả năng thực tế |
| **JOIN** | DBMS tối ưu join trên dữ liệu có thể truy cập cục bộ | Join giữa các shard có thể truyền dữ liệu qua mạng hoặc cần tiền tổng hợp/read model |
| **ORDER BY + LIMIT** | Thường có một kế hoạch truy vấn trên toàn bảng | Top-20 toàn hệ thống có thể cần lấy kết quả từ nhiều shard, hợp nhất và sắp xếp toàn cục |
| **Giao dịch** | Transaction có thể bao nhiều bảng trong một phạm vi quản lý | Transaction qua nhiều shard cần tính năng phân tán hoặc thiết kế phối hợp khác |

Đừng cho rằng tăng shard sẽ luôn giảm thời gian trả mọi truy vấn. Nếu một câu hỏi phải hỏi 20 shard, **độ trễ cuối cùng có thể phụ thuộc shard chậm nhất** cộng chi phí mạng và hợp nhất. Những truy vấn tổng hợp toàn cục thường phù hợp hơn với pipeline hoặc kho dữ liệu phân tích có tổ chức cho OLAP.

## 10. CAP: hiểu đúng giới hạn khi mạng có phân vùng

Trong hệ phân tán, **network partition** xảy ra khi một số nút không thể liên lạc với các nút khác dù chúng có thể vẫn đang hoạt động. CAP nhắc rằng trong mô hình có partition, hệ thống không thể đồng thời bảo đảm cả:

- **Consistency (C theo CAP):** tính nhất quán theo nghĩa một bản ghi/đọc có hành vi tương đương một bản duy nhất (*linearizability*), không đơn giản là “dữ liệu hợp lệ theo ràng buộc SQL”.
- **Availability (A theo CAP):** các yêu cầu tới nút còn hoạt động đều nhận phản hồi hợp lệ theo định nghĩa của mô hình; không phải chỉ số uptime 99,9% trong báo cáo vận hành.
- **Partition tolerance (P):** phải xử lý tình huống mạng bị chia cắt.

Vì mạng thực tế **có thể** phân vùng, khi partition xảy ra, một hệ muốn giữ linearizability cho một đối tượng có thể phải từ chối/trì hoãn một số yêu cầu ở phía không đủ điều kiện; hệ ưu tiên tiếp tục phản hồi có thể chấp nhận giá trị cũ hoặc cần hòa giải cập nhật sau đó.

Cách nói “chọn bất kỳ hai trong ba yếu tố” dễ gây hiểu sai: không phải kiến trúc sư chỉ bật một công tắc cố định CP/AP và toàn hệ có đúng hai tính chất trong mọi tình huống. Khi mạng bình thường, các hệ còn khác nhau về **độ trễ so với mức nhất quán** (một cách nhìn liên quan tới PACELC), hiệu năng, cách phục hồi và bảo đảm theo từng loại thao tác. Hãy phân tích **kịch bản lỗi, loại thao tác, cấu hình và hành vi cụ thể của DBMS**.

## 11. Đánh đổi chính khi chuyển từ một nút sang nhiều nút

| Tiêu chí | Một nút | Replication trên nhiều nút | Sharding trên nhiều nút |
| --- | --- | --- | --- |
| **Dung lượng dữ liệu logic có thể phân phối** | Bị giới hạn bởi năng lực nút | Bản sao thường chứa cùng dữ liệu nên không tự chia dung lượng logic | Có thể chia các tập dữ liệu khác nhau theo shard |
| **Tải đọc** | Tập trung tại một nút | Có thể chia sang read replica với điều kiện về độ mới | Có thể chia theo khóa; đọc toàn cục có thể phải fan-out |
| **Tải ghi** | Một đường ghi chính | Primary–replica thường chưa chia tải ghi primary | Có thể phân phối ghi giữa shard nếu khóa phân bố tốt |
| **Tính sẵn sàng** | Phụ thuộc nút và phương án phục hồi | Có thể failover nếu kiến trúc và vận hành đúng | Chỉ tăng chịu lỗi nếu từng shard có đủ replica và không có điểm lỗi chung |
| **Nhất quán** | Chủ yếu do transaction/isolation cục bộ | Thêm vấn đề lag, thứ tự và xác nhận trên replica | Thêm giao dịch, ràng buộc và đồng bộ xuyên shard |
| **Truy vấn** | Join và tổng hợp thường đơn giản hơn | Đọc từ replica có thể dùng SQL tương tự nhưng kết quả có độ trễ | Truy vấn toàn cục, join và sắp xếp có thể tốn mạng |
| **Chi phí** | Ít hạ tầng hơn ban đầu | Tốn thêm máy, mạng và lưu trữ bản sao | Thêm router, metadata, rebalance, observability và có thể replica |
| **Vận hành** | Backup/restore, nâng cấp, giám sát tương đối tập trung | Phải quản lý failover, độ trễ replication và split-brain | Phải quản lý vị trí shard, shard nóng, di chuyển dữ liệu và sự cố cục bộ |

Đây là xu hướng chung, không phải phép phân loại cứng. Một DBMS phân tán có thể cung cấp SQL, giao dịch và tự động cân bằng shard; chi phí và bảo đảm của các chức năng đó vẫn cần kiểm nghiệm. Ngược lại, một DBMS quan hệ truyền thống có thể dùng table partition, read replica và công cụ phân mảnh do hệ sinh thái cung cấp.

## 12. Vận hành nhiều nút: điều gì cần bổ sung?

Nhiều nút đồng nghĩa có thêm những đường lỗi **không xảy ra theo cùng cách trên một nút**: nút chết, mạng chậm, kết nối chập chờn, đồng hồ máy lệch, replica lag, thao tác failover bị gián đoạn, shard di chuyển chưa xong hoặc cập nhật metadata chưa kịp tới client.

### 12.1. Quan sát các tín hiệu quan trọng

- **Truy vấn:** QPS/TPS, p50/p95/p99 latency, truy vấn chậm, lỗi, timeout, số kết nối và tình trạng connection pool.
- **Replication:** độ trễ theo thời gian hoặc vị trí log, node/replica lạc hậu, tốc độ áp dụng thay đổi, trạng thái leader và lịch sử failover.
- **Sharding:** kích thước và số hàng theo shard, shard nóng nhất, độ lệch phân phối ghi/đọc, tốc độ rebalance và số truy vấn phải fan-out.
- **Tài nguyên và độ bền:** CPU, RAM, I/O, dung lượng, transaction log, tốc độ backup và kết quả restore thử.
- **Nghiệp vụ:** số đơn `PENDING` quá hạn, trừ tồn không thành công, giao dịch phải retry và chênh lệch giữa các hệ.

Chỉ báo tổng trung bình dễ che mất **một shard nóng hoặc một replica tụt hậu**. Nên quan sát phân vị độ trễ và các giá trị cực trị theo nút/shard bên cạnh số liệu toàn cụm.

### 12.2. Kết nối và retry khi failover

Driver hoặc connection pool có thể đang kết nối tới nút cũ. Khi topology thay đổi, ứng dụng cần cơ chế khám phá endpoint/leader mới, đóng kết nối lỗi và thử lại theo chính sách an toàn.

Đặc biệt, một yêu cầu ghi có thể đã commit trên DBMS nhưng **phản hồi về ứng dụng bị mất**. Khi đó client không biết chắc lần ghi thành công hay chưa. Tự động gửi lại một lệnh “trừ tiền”, “tạo đơn” hoặc “cộng điểm” mà không có **idempotency key** có thể làm nghiệp vụ thực hiện hai lần. Thiết kế đúng phải xác định cách tra cứu kết quả lần thử trước và chống nhân đôi, thay vì mặc định timeout là rollback.

### 12.3. Phục hồi và diễn tập

Một kế hoạch vận hành tối thiểu cần trả lời:

1. Điều gì xảy ra nếu một replica hoặc một shard-node chết?
2. Nguồn nào quyết định primary/leader mới và làm sao tránh split-brain?
3. Nếu toàn bộ cụm hoặc vùng triển khai mất, dữ liệu và backup ở đâu?
4. RPO/RTO mục tiêu là bao nhiêu cho từng loại dữ liệu?
5. Đã **thử restore thực tế** và kiểm tra tính đúng đắn của dữ liệu sau restore chưa?
6. Có kế hoạch rolling upgrade, thay đổi schema, rebalancing và rollback khi triển khai lỗi không?

Một số hệ hỗ trợ backup phân tán với điểm nhất quán trên nhiều shard; một số yêu cầu phối hợp snapshot/log riêng. Sao lưu từng nút ở các thời điểm ngẫu nhiên **không mặc nhiên tạo ra một ảnh chụp toàn cục nhất quán** của các giao dịch xuyên shard. Cần dùng cơ chế backup phù hợp với DBMS và mục tiêu phục hồi.

## 13. Lộ trình ra quyết định: chưa cần sharding ngay

Khi thiết kế kiến trúc dữ liệu, hãy đi từ yêu cầu và đo đạc:

**Bước 1 – Khẳng định bất biến và mẫu truy cập.** Đơn hàng, tồn kho, thanh toán cần bảo đảm gì? Các màn hình truy vấn theo khách, sản phẩm, thời gian hay toàn hệ? Những thao tác nào phải cùng transaction?

**Bước 2 – Đo một nút.** Với dữ liệu thử có kích thước hợp lý, đo throughput, p95/p99 latency, CPU, RAM, I/O, khóa, chỉ mục và truy vấn chậm. Tối ưu lược đồ, query plan, pool, cấu hình, phân trang và cache khi có bằng chứng.

**Bước 3 – Xử lý tính sẵn sàng.** Nếu một nút dừng là không chấp nhận được, xem xét replication, failover và backup/restore. Đặt mục tiêu RPO/RTO, kiểm tra replication lag và diễn tập chuyển đổi.

**Bước 4 – Giảm tải đọc hoặc tải phân tích.** Khi đọc chiếm nhiều tài nguyên, cân nhắc read replica hoặc cache nếu nghiệp vụ cho phép độ trễ; cân nhắc kho dữ liệu/OLAP cho tổng hợp lịch sử nặng.

**Bước 5 – Đánh giá giới hạn ghi/lưu trữ và phân phối.** Nếu một nút đã tối ưu vẫn không đáp ứng, xác định shard key, các query route về một shard và những giao dịch xuyên shard; dự báo hot shard và chi phí rebalance. Chỉ chọn sharding khi giá trị giải quyết giới hạn lớn hơn độ phức tạp mới.

**Bước 6 – Kiểm thử lỗi trước khi vận hành.** Mô phỏng đứt mạng, mất primary, replica lag, mất kết nối sau commit, shard không sẵn sàng, restore từ backup và chuyển shard dưới tải.

### Bảng chọn hướng kiến trúc theo yêu cầu

| Nhu cầu nổi bật | Hướng xem xét ban đầu | Câu hỏi kiểm tra |
| --- | --- | --- |
| Ứng dụng nhỏ/vừa, nhiều giao dịch quan hệ | DBMS quan hệ một nút có backup; nâng cấp tài nguyên và tối ưu truy vấn | Đã có bằng chứng một nút không đủ chưa? |
| Cần khôi phục nhanh khi máy DB chính hỏng | Replication + failover + backup | Thử mất primary cho thấy RPO/RTO thực tế bao nhiêu? |
| Nhiều truy vấn đọc, chấp nhận dữ liệu chậm | Read replica và/hoặc cache | Giao diện nào bắt buộc read-your-writes? |
| Ghi/dữ liệu quá lớn cho một nhóm tài nguyên | Sharding/phân vùng phân tán theo khóa | Khóa có cân bằng tải và giữ giao dịch liên quan cùng shard không? |
| Truy vấn báo cáo toàn hệ rất nặng | ETL/ELT, mô hình OLAP và kho dữ liệu | Độ trễ nạp dữ liệu cho báo cáo chấp nhận được là bao nhiêu? |
| Dữ liệu có nhiều nhóm độc lập về khách/tenant | Phân chia theo tenant với cân bằng tải | Tenant lớn nhất có vượt quá khả năng một shard không? |
| Nhiều vùng địa lý, độ trễ mạng cao | Replication đa vùng hoặc kiến trúc phân tán phù hợp | Ghi xung đột, yêu cầu pháp lý và thứ tự cập nhật cần bảo đảm gì? |

Không có đáp án “một nút luôn lỗi thời” hoặc “nhiều nút luôn tốt”. Việc chọn DBMS quan hệ, NoSQL hoặc nền tảng phân tán phụ thuộc **dữ liệu, tính nhất quán, các câu truy vấn, chi phí, kỹ năng vận hành và khả năng kiểm chứng lỗi**.

## 14. Bài thực hành: thiết kế cho hệ thống đơn hàng

**Bối cảnh minh họa:** cửa hàng có 800.000 khách hàng, mỗi tháng phát sinh 2.000.000 đơn. Mỗi đơn và thông tin liên quan có kích thước logic trung bình 2 KB, chưa tính chỉ mục, log hay bản sao. Phần lớn truy vấn xem lịch sử theo khách; trang quản trị cần báo cáo doanh thu toàn hệ thống. Yêu cầu: một máy ngừng hoạt động không được khiến toàn bộ hệ thống dừng quá lâu. Khi sản phẩm chỉ còn một món, hai người đặt đồng thời không được cùng chiếm thành công món cuối cùng.

### 14.1. Ước lượng dung lượng trước khi chọn kiến trúc

Dữ liệu đơn phát sinh trong một tháng, chỉ tính kích thước logic giả định:

```text
2.000.000 đơn/tháng × 2 KB/đơn = 4.000.000 KB/tháng
                               ≈ 4 GB/tháng (đơn vị thập phân)

12 tháng ≈ 48 GB dữ liệu đơn logic
```

Nếu duy trì ba bản sao đầy đủ của phần dữ liệu này, dung lượng dành riêng cho các bản sao có thể vào khoảng **144 GB sau 12 tháng**, trước chỉ mục, log, metadata, phần trống, nén và dữ liệu khách/sản phẩm. Đây **không phải** dự toán dung lượng triển khai cuối cùng. Phải đo kích thước thực tế và tốc độ tăng trưởng thay vì chỉ dựa vào dung lượng thô.

Chỉ từ mức phát sinh khoảng 48 GB/năm **chưa thể kết luận phải sharding**: mức ghi theo giây và giờ cao điểm, truy vấn, độ trễ, I/O, khóa và chính sách lưu giữ mới quyết định nút hiện tại có chịu nổi không.

### 14.2. Đề xuất khởi đầu và các bước mở rộng

**Giai đoạn khởi đầu:** dùng DBMS quan hệ có transaction và ràng buộc phù hợp cho `orders`, `order_items`, `inventory`. Đặt chỉ mục theo `(customer_id, created_at)` để đọc lịch sử, kiểm tra truy vấn tính tổng tiền và cơ chế cập nhật tồn có điều kiện. Có backup được kiểm tra restore.

**Khi cần HA:** bổ sung replica và failover theo khả năng DBMS, chọn đồng bộ/bất đồng bộ theo mục tiêu mất dữ liệu và độ trễ, điều chỉnh kết nối ứng dụng khi chuyển primary. Những giao diện cần thấy đơn mới ngay sau khi tạo đọc từ nguồn có bảo đảm phù hợp.

**Khi đọc phân tích nặng:** đưa báo cáo doanh thu sang mô hình OLAP hoặc kho dữ liệu qua pipeline được quản lý; chấp nhận và công bố độ trễ làm mới số liệu.

**Chỉ khi năng lực một nhóm nút không đủ:** khảo sát shard theo `customer_id` cho lịch sử đơn, nhưng phải giải quyết bài toán `inventory` theo `product_id`, giao dịch xuyên shard, khóa duy nhất, thanh toán và các truy vấn quản trị. Có thể chọn sản phẩm DBMS phân tán có hỗ trợ transaction mạnh hoặc điều chỉnh ranh giới dịch vụ và quy trình giữ hàng.

### 14.3. Câu hỏi kiểm tra

1. Phân biệt rõ 3 bản sao của cùng bảng và 3 shard chứa các phần dữ liệu khác nhau. Khi nào hai chiến lược kết hợp?
2. Tại sao read replica có thể trả về “không tìm thấy” ngay sau khi khách tạo đơn thành công?
3. Nếu shard theo `customer_id`, truy vấn nào có thể route vào một shard, truy vấn nào phải phân tán? Muốn tìm đơn theo `product_id` cần thiết kế thêm gì?
4. Điều gì xảy ra nếu primary cũ vẫn nhận ghi trong lúc replica mới được thăng cấp? Biện pháp ngăn chặn?
5. Tại sao `R + W > N` không đủ để khẳng định mọi hệ quorum đều cung cấp linearizability?
6. Khi đặt hàng cần giảm `inventory` trên shard khác với `orders`, những lựa chọn nào bảo vệ bất biến không bán âm tồn kho?
7. Replication giúp phục hồi khi node chết, nhưng tại sao vẫn phải có backup và diễn tập restore?
8. Nên quan sát những chỉ số nào để có bằng chứng triển khai sharding thay vì tiếp tục tối ưu một nút?

**Tiêu chí tự đánh giá:** một thiết kế đạt yêu cầu khi người học có thể vẽ đường ghi/đọc, xác định phạm vi dữ liệu trên từng nút, mô tả hành vi khi một nút hoặc đường mạng lỗi, nêu rõ mức nhất quán và RPO/RTO mong muốn, đồng thời đưa ra phép đo cho giả định rằng kiến trúc mới thực sự giải quyết điểm nghẽn.

## 15. Tổng kết

**Một nút** giảm độ phức tạp và thường đủ tốt khi mô hình dữ liệu, chỉ mục và transaction được thiết kế đúng. **Replication** bổ sung bản sao nhằm tăng khả năng chịu lỗi hoặc chia tải đọc, nhưng đi kèm lag, failover và quyết định về tính nhất quán. **Sharding** phân phối các tập con dữ liệu, có thể mở rộng dung lượng và tải ghi theo khóa, nhưng đòi hỏi routing, kiểm soát shard nóng, quản lý ràng buộc và giao dịch xuyên shard. Kết hợp cả hai có thể đáp ứng tải lớn và yêu cầu sẵn sàng, đồng thời làm vận hành phức tạp hơn.

Trước mỗi quyết định, hãy trả lời bốn câu hỏi: **dữ liệu phải đúng như thế nào, truy vấn truy cập dữ liệu theo khóa gì, khi một nút hoặc mạng lỗi thì hệ thống cần làm gì, và bằng chứng nào chứng minh lựa chọn này đáng chi phí?** Các câu trả lời đó quan trọng hơn số lượng máy chủ được vẽ trong sơ đồ.
