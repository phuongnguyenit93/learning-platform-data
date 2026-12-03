# Danh sách vùng trống, nhóm kích thước và tái sử dụng vùng nhớ

## 1. Bộ cấp phát quản lý vùng nhớ như thế nào?

Khi phần mềm cần lưu dữ liệu phát sinh trong lúc chạy, nó yêu cầu một vùng nhớ có kích thước phù hợp. Khi dữ liệu không còn cần thiết, vùng đó có thể được trả lại để phục vụ yêu cầu sau. Một bộ cấp phát bộ nhớ (memory allocator) phải quản lý những vùng đang được sử dụng, những vùng còn trống, kích thước, căn chỉnh và cách tìm vùng phù hợp cho mỗi yêu cầu.

Nếu mỗi lần cần bộ nhớ hệ thống đều phải tìm một vùng mới từ hệ điều hành hoặc phần cứng, chi phí có thể cao và khó kiểm soát. Vì vậy, allocator thường giữ lại những vùng đã được cấp phát nhưng sau đó được giải phóng để **tái sử dụng**. Những vùng trống có thể được tổ chức thành danh sách, nhóm theo kích thước, pool hoặc cấu trúc quản lý khác.

Bài thuộc chương **Cấp phát bộ nhớ** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Các allocator có thể nằm trong thư viện runtime, hệ điều hành, thành phần ứng dụng, firmware hoặc lớp quản lý bộ nhớ chuyên dụng.

Sau bài này, người học có thể:

- Giải thích free list và cách allocator theo dõi vùng nhớ chưa sử dụng.
- Mô tả việc tách (split) và gộp (coalesce) các khối trống.
- So sánh first-fit, best-fit, next-fit và cách tổ chức theo nhóm kích thước.
- Hiểu size class, slab, pool và buddy allocator.
- Phân biệt tái sử dụng vùng nhớ với yêu cầu cấp thêm bộ nhớ từ hệ điều hành.
- Phân tích internal fragmentation, external fragmentation và chi phí quản lý.
- Nhận diện rủi ro khi tái sử dụng vùng nhớ, gồm stale reference, use-after-free và dữ liệu cũ.

## 2. Vùng nhớ đang dùng và vùng nhớ còn trống

Một allocator thường quản lý một hoặc nhiều vùng bộ nhớ lớn hơn, sau đó chia chúng thành những khối nhỏ để đáp ứng yêu cầu. Mỗi khối có thể đang được cấp cho một đối tượng hoặc đang ở trạng thái tự do.

~~~text
Một vùng quản lý giả định:

+----------+----------+----------+----------+----------+
| Đang dùng|  Trống   | Đang dùng|  Trống   |  Trống   |
|  32 byte |  16 byte |  64 byte |  32 byte |  16 byte |
+----------+----------+----------+----------+----------+

Allocator cần biết:
- Khối nào đang được cấp phát.
- Khối nào có thể được tái sử dụng.
- Kích thước và ranh giới của từng khối.
- Cách tìm khối phù hợp cho yêu cầu tiếp theo.
~~~

Vùng trống có thể nằm liền kề nhau hoặc phân tán. Một yêu cầu cần 40 byte có thể không được đáp ứng dù tổng dung lượng trống lớn hơn 40 byte, nếu không có khối liên tục đủ lớn và allocator không thể gộp các khối phù hợp.

### 2.1. Metadata của allocator

Allocator cần metadata để quản lý các khối. Thông tin này có thể gồm:

- Kích thước khối và trạng thái đang dùng/trống.
- Liên kết tới khối trước hoặc khối kế tiếp trong free list.
- Nhóm kích thước hoặc bin mà khối thuộc về.
- Thông tin căn chỉnh và vùng quản lý.
- Trạng thái kiểm tra, bảo vệ hoặc thống kê.

Metadata có thể được lưu ngay trong vùng nhớ quản lý, trong header đặt trước payload, ở footer, trong bảng riêng hoặc kết hợp nhiều cách. Không phải allocator nào cũng đặt một header cố định trước mỗi đối tượng.

Nếu metadata nằm ngay trong khối đã giải phóng, allocator có thể tận dụng vùng payload cũ để lưu liên kết free list. Điều đó tiết kiệm bộ nhớ phụ, nhưng cũng có nghĩa nội dung cũ của đối tượng không còn được bảo toàn và có thể bị ghi đè ngay khi khối trở thành vùng trống.

## 3. Free list là gì?

**Free list** là cấu trúc ghi nhận những khối bộ nhớ hiện đang trống để allocator có thể tìm và cấp lại khi có yêu cầu mới. Một free list đơn giản có thể là danh sách liên kết, trong đó mỗi phần tử đại diện cho một khối trống.

~~~mermaid
flowchart LR
    H["Head"] --> A["Khối trống A<br/>64 byte"]
    A --> B["Khối trống B<br/>128 byte"]
    B --> C["Khối trống C<br/>32 byte"]
    C --> N["NULL / cuối danh sách"]
~~~

Mỗi khối có thể mang thông tin kích thước và liên kết tới khối kế tiếp. Khi allocator cần cấp một vùng, nó duyệt danh sách để tìm khối đáp ứng yêu cầu. Khi một vùng được giải phóng, allocator đưa khối đó trở lại cấu trúc quản lý vùng trống.

### 3.1. Free list đơn và free list phân loại

Một free list đơn có thể chứa các khối kích thước khác nhau. Cách này dễ hiểu nhưng việc tìm khối phù hợp có thể phải duyệt nhiều phần tử.

Một allocator khác có thể duy trì nhiều danh sách, mỗi danh sách dành cho một dải kích thước. Khi đó, yêu cầu nhỏ có thể tìm trong nhóm khối nhỏ; yêu cầu lớn được chuyển đến nhóm khác. Đây là ý tưởng của **segregated free lists**.

| Cách tổ chức | Đặc điểm | Đánh đổi |
| --- | --- | --- |
| Free list đơn | Một danh sách chứa các khối trống có kích thước khác nhau. | Đơn giản nhưng tìm kiếm có thể tốn thời gian khi danh sách dài. |
| Free list theo kích thước | Nhiều danh sách cho các kích thước hoặc khoảng kích thước khác nhau. | Tìm nhanh hơn trong nhiều trường hợp nhưng cần quản lý nhiều nhóm. |
| Cấu trúc cây/bitmap | Dùng cấu trúc chỉ mục để tìm khối hoặc nhóm phù hợp. | Có thể giảm chi phí tìm kiếm nhưng metadata và thuật toán phức tạp hơn. |

Free list chỉ là một cách tổ chức vùng trống. Allocator có thể kết hợp free list với bitmap, cây cân bằng, bảng kích thước hoặc các cấu trúc riêng.

## 4. Tìm khối phù hợp: first-fit, best-fit và next-fit

Khi có yêu cầu cấp phát kích thước R, allocator cần chọn một khối trống có thể đáp ứng yêu cầu sau khi tính cả alignment và metadata.

### 4.1. First-fit

**First-fit** duyệt danh sách từ đầu và chọn khối trống đầu tiên đủ lớn. Nếu khối lớn hơn yêu cầu, allocator có thể tách phần dư thành khối trống mới.

Ưu điểm là có thể dừng sớm khi tìm thấy khối phù hợp. Nhược điểm là các khối đầu danh sách có thể bị chia nhỏ thường xuyên, tạo nhiều mảnh nhỏ ở một số mẫu tải.

### 4.2. Best-fit

**Best-fit** tìm khối nhỏ nhất vẫn đủ lớn cho yêu cầu. Ý tưởng là giảm phần dư sau khi cấp phát.

Ưu điểm là một số yêu cầu có thể để lại ít phần thừa trong khối đã chọn. Nhược điểm là cần tìm kiếm nhiều hơn nếu không có cấu trúc chỉ mục phù hợp; phần dư nhỏ cũng có thể tạo ra những mảnh khó sử dụng cho yêu cầu sau.

### 4.3. Next-fit

**Next-fit** tương tự first-fit nhưng bắt đầu tìm từ vị trí sau lần cấp phát trước, thay vì luôn bắt đầu đầu danh sách. Khi đến cuối, nó có thể quay lại đầu.

Mục tiêu là phân tán vị trí tìm kiếm và tránh luôn tập trung thao tác ở đầu danh sách. Hiệu quả thực tế phụ thuộc mẫu cấp phát/giải phóng.

### 4.4. Ví dụ so sánh

Giả sử free list theo thứ tự có các khối 40, 100, 60 và 120 byte. Yêu cầu cần 55 byte:

| Chiến lược | Khối được chọn | Phần dư trước khi xét metadata |
| --- | ---: | ---: |
| First-fit | 100 byte | 45 byte |
| Best-fit | 60 byte | 5 byte |
| Next-fit | Phụ thuộc vị trí bắt đầu tìm | Phụ thuộc khối đầu tiên đủ lớn sau vị trí đó |

Trong ví dụ, first-fit bỏ qua khối 40 byte và chọn 100 byte. Best-fit phải xác định khối nhỏ nhất đủ lớn nên chọn 60 byte. Next-fit không thể xác định nếu chưa biết con trỏ tìm kiếm hiện tại.

Không có chiến lược nào luôn tối ưu. Kết quả phụ thuộc phân phối kích thước yêu cầu, thứ tự vòng đời, chi phí tìm kiếm, cách tách/gộp và cách allocator quản lý nhóm.

## 5. Tách khối trống (splitting)

Nếu khối trống lớn hơn yêu cầu, allocator có thể chia nó thành một khối được cấp và phần còn dư tiếp tục là vùng trống.

Ví dụ: khối trống 128 byte, yêu cầu payload 48 byte, metadata/alignment cần tổng cộng 64 byte. Allocator có thể tách:

~~~text
Trước:
+------------------------------------------------+
|                 Khối trống 128 byte            |
+------------------------------------------------+

Sau:
+------------------------+-----------------------+
| Khối cấp phát 64 byte  | Khối trống 64 byte    |
+------------------------+-----------------------+
~~~

Phần dư chỉ có thể trở thành khối độc lập nếu đủ lớn để chứa metadata và đáp ứng alignment tối thiểu. Nếu phần dư quá nhỏ, allocator có thể giữ nó trong khối đã cấp, làm tăng internal fragmentation.

Việc tách khối cần cập nhật metadata và free list một cách nhất quán. Nếu cập nhật sai kích thước hoặc ranh giới, những lần cấp phát/giải phóng sau có thể ghi đè vùng lân cận hoặc làm hỏng cấu trúc quản lý.

## 6. Gộp khối trống liền kề (coalescing)

Khi một khối được giải phóng, nếu khối ngay trước hoặc sau nó cũng đang trống, allocator có thể gộp chúng thành một khối lớn hơn. Quá trình này gọi là **coalescing**.

~~~mermaid
flowchart TD
    A["Hai hoặc nhiều khối trống liền kề"]
    B["Kiểm tra trạng thái khối lân cận"]
    C["Gỡ các khối cũ khỏi free list"]
    D["Gộp ranh giới và cập nhật kích thước"]
    E["Đưa khối lớn vào free list phù hợp"]
    A --> B --> C --> D --> E
~~~

Ví dụ:

~~~text
Trước khi gộp:
+------------+------------+------------+
| Trống 32 B | Trống 48 B | Đang dùng  |
+------------+------------+------------+

Sau khi gộp:
+------------------------+------------+
|       Trống 80 B       | Đang dùng  |
+------------------------+------------+
~~~

Gộp khối giúp tạo ra vùng liên tục lớn hơn, tăng khả năng đáp ứng yêu cầu lớn. Tuy nhiên, allocator phải biết ranh giới và trạng thái các khối lân cận. Có thể dùng boundary tags, bitmap hoặc metadata khác để tìm khối kề.

Không phải allocator nào cũng gộp ngay khi giải phóng. Một số giữ khối trong cache hoặc bin để tái sử dụng nhanh; gộp có thể diễn ra khi chuyển khối sang vùng quản lý khác hoặc khi cần xử lý áp lực bộ nhớ.

## 7. Boundary tags và cách xác định khối lân cận

Một cách tổ chức phổ biến trong allocator dựa trên heap là lưu metadata ở đầu và/hoặc cuối khối. **Boundary tags** giúp allocator xác định kích thước khối và trạng thái khối kề mà không cần quét toàn bộ vùng.

~~~text
+----------+--------------------+----------+
| Header   | Payload / vùng nhớ  | Footer  |
| size,    |                    | size,   |
| flags    |                    | flags   |
+----------+--------------------+----------+
~~~

Footer không bắt buộc phải có trong mọi allocator. Một số thiết kế chỉ dùng header, bitmap hoặc metadata ngoài vùng payload. Ý tưởng chung là allocator cần cách xác định ranh giới khối để tách, gộp và kiểm tra tính nhất quán.

Metadata cũng có thể trở thành mục tiêu của lỗi bộ nhớ. Ghi vượt buffer có thể làm hỏng header hoặc liên kết free list; lần cấp phát tiếp theo mới phát hiện lỗi hoặc làm hỏng thêm cấu trúc. Vì vậy allocator có thể bổ sung canary, kiểm tra nhất quán, mã hóa con trỏ liên kết hoặc vùng bảo vệ tùy môi trường.

## 8. Nhóm kích thước (size classes)

Thay vì tìm một khối có kích thước bất kỳ cho mọi yêu cầu, allocator có thể chia yêu cầu thành các **nhóm kích thước (size classes)**. Mỗi nhóm đại diện cho một kích thước hoặc khoảng kích thước. Yêu cầu được làm tròn lên nhóm phù hợp rồi lấy khối từ danh sách hoặc pool tương ứng.

Ví dụ minh họa:

| Kích thước yêu cầu | Size class được chọn |
| ---: | ---: |
| 9 byte | 16 byte |
| 17 byte | 24 byte |
| 25 byte | 32 byte |
| 49 byte | 64 byte |
| 90 byte | 96 byte |

Các giá trị trên chỉ minh họa một hệ phân lớp giả định; allocator thực tế có thể dùng lớp cách đều, lũy thừa hai, nhóm dày ở kích thước nhỏ hoặc chính sách khác.

### 8.1. Vì sao nhóm kích thước giúp cấp phát nhanh?

Khi một yêu cầu đã được ánh xạ vào size class, allocator có thể lấy ngay một khối từ free list của nhóm đó. Nó không cần so sánh với mọi khối trống có kích thước khác nhau. Nếu một nhóm có sẵn khối, thao tác cấp phát có thể có thời gian gần hằng số trong điều kiện phù hợp.

Các khối được giải phóng cũng có thể quay lại đúng nhóm để được tái sử dụng cho yêu cầu tương tự. Điều này đặc biệt hữu ích khi ứng dụng thường tạo và hủy nhiều đối tượng có kích thước gần giống nhau.

### 8.2. Đánh đổi: internal fragmentation

Làm tròn kích thước khiến khối được cấp có thể lớn hơn payload yêu cầu. Phần dư bên trong khối đã cấp là **internal fragmentation**.

Ví dụ, yêu cầu 49 byte được đưa vào size class 64 byte:

\[
64 - 49 = 15\\ \\text{byte}
\]

15 byte còn lại nằm trong khối đã cấp nhưng không thuộc payload cần dùng. Đổi lại, allocator có thể quản lý và tái sử dụng các khối đồng nhất nhanh hơn.

Size class càng thưa, phần dư tối đa trong một nhóm có thể càng lớn. Size class càng dày, số nhóm và metadata quản lý có thể tăng. Thiết kế cần cân bằng tốc độ, bộ nhớ dư và độ phức tạp.

## 9. Segregated free lists và bins

**Segregated free lists** là cách duy trì nhiều free list, mỗi list dành cho một size class hoặc một dải kích thước. Một số allocator gọi các nhóm này là **bins**.

~~~mermaid
flowchart TD
    R["Yêu cầu cấp phát"]
    M["Tính kích thước cần cấp<br/>bao gồm alignment/metadata"]
    S{"Chọn size class / bin"}
    B1["Bin nhỏ<br/>16-32 byte"]
    B2["Bin vừa<br/>40-128 byte"]
    B3["Bin lớn<br/>trên 128 byte"]
    F["Lấy khối trống hoặc xin thêm vùng"]
    R --> M --> S
    S --> B1
    S --> B2
    S --> B3
    B1 --> F
    B2 --> F
    B3 --> F
~~~

Những nhóm nhỏ thường phục vụ đối tượng nhỏ, tần suất cao; nhóm lớn có thể dùng free list tổng quát hoặc cấu trúc tìm kiếm khác. Allocator có thể giữ nhiều vùng (arena/page/span) cho một size class và cấp từng slot trong vùng đó.

Ưu điểm:

- Tìm khối nhanh trong nhóm phù hợp.
- Tái sử dụng đối tượng cùng kích thước dễ dàng.
- Giảm nhu cầu tìm kiếm và tách khối cho mỗi yêu cầu.
- Có thể cải thiện locality nếu các đối tượng cùng nhóm được bố trí gần nhau.

Đánh đổi:

- Phần dư do làm tròn kích thước.
- Một nhóm có thể hết khối dù nhóm khác còn nhiều bộ nhớ.
- Cần cơ chế cân bằng hoặc lấy thêm vùng từ hệ thống.
- Quản lý nhiều bin và chuyển khối giữa các trạng thái phức tạp hơn.

## 10. Slab allocator và object pool

Một **slab allocator** thường lấy một vùng lớn (page hoặc tập page) rồi chia thành nhiều slot có kích thước cố định để lưu các đối tượng cùng loại hoặc cùng size class. Khi đối tượng được giải phóng, slot có thể được đưa trở lại danh sách slot trống của slab.

~~~text
Một slab dành cho đối tượng cùng lớp:

+------+------+------+------+------+------+
| slot | slot | slot | slot | slot | slot |
+------+------+------+------+------+------+
| dùng | trống| dùng | trống| dùng | trống|
+------+------+------+------+------+------+
~~~

**Object pool** cũng giữ sẵn một tập đối tượng hoặc slot để tái sử dụng, thường phù hợp khi ứng dụng tạo/hủy lặp lại các đối tượng có cấu trúc tương tự. Pool có thể là cơ chế của ứng dụng, runtime hoặc hệ điều hành; không phải mọi pool đều là slab allocator.

Ưu điểm:

- Cấp phát/giải phóng nhanh cho đối tượng có kích thước cố định.
- Giảm chi phí gọi allocator tổng quát thường xuyên.
- Có thể giảm phân mảnh khi các slot đồng nhất.
- Cho phép giới hạn số lượng đối tượng để kiểm soát tài nguyên.

Nhược điểm:

- Slot trống có thể không dùng được cho loại đối tượng khác.
- Nếu pool giữ quá nhiều slot, bộ nhớ bị giữ lại dù tải giảm.
- Cần quản lý vòng đời và trạng thái slot chính xác.
- Một đối tượng được tái sử dụng phải được khởi tạo lại đúng cách trước khi dùng.

### 10.1. Khi pool cạn

Nếu pool có giới hạn và mọi slot đều đang được dùng, hệ thống phải có chính sách:

- Chờ một slot được trả lại.
- Từ chối yêu cầu mới.
- Tăng pool nếu thiết kế cho phép.
- Lấy vùng bổ sung từ allocator tổng quát.
- Áp dụng backpressure hoặc giảm tải.

Không nên tự động tăng pool vô hạn. Giới hạn pool là một cách kiểm soát bộ nhớ, nhưng chỉ hữu ích nếu hệ thống có hành vi rõ ràng khi hết slot.

## 11. Buddy allocator

**Buddy allocator** chia vùng nhớ thành các khối có kích thước theo lũy thừa hai hoặc các bậc cố định. Khi có yêu cầu, allocator chọn khối nhỏ nhất đủ lớn; nếu khối lớn hơn nhiều, nó chia thành hai khối buddy cho đến khi đạt kích thước phù hợp.

Ví dụ với vùng 128 đơn vị:

~~~text
128
 |
 +-- 64 + 64
       |
       +-- 32 + 32
              |
              +-- 16 + 16
~~~

Khi một khối được giải phóng, nếu buddy tương ứng cũng trống và hai khối có thể gộp theo quy tắc, chúng được ghép thành khối lớn hơn. Cấu trúc này giúp tìm và gộp khối có quy tắc, thường hữu ích trong quản lý vùng bộ nhớ cấp hệ thống.

Đánh đổi chính là làm tròn lên kích thước theo bậc. Yêu cầu 33 đơn vị có thể phải nhận khối 64 đơn vị trong một hệ buddy đơn giản, gây internal fragmentation. Có biến thể dùng nhiều cấp hoặc kết hợp với size class để giảm phần dư.

## 12. Tái sử dụng vùng nhớ diễn ra ra sao?

Khi một đối tượng không còn được sử dụng và vùng nhớ được trả lại cho allocator, vùng đó có thể được cấp cho một yêu cầu sau. Về mặt vật lý, nội dung byte cũ có thể vẫn còn; việc giải phóng không nhất thiết xóa dữ liệu.

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant M as Allocator
    participant F as Free list / pool
    A->>M: Yêu cầu vùng nhớ
    M->>F: Tìm khối phù hợp
    F-->>M: Trả slot/khối trống
    M-->>A: Cấp vùng nhớ
    A->>A: Sử dụng dữ liệu
    A->>M: Giải phóng vùng
    M->>F: Đưa khối về nhóm trống
    F-->>M: Khối sẵn sàng tái sử dụng
~~~

Tái sử dụng có thể tránh việc xin thêm bộ nhớ từ OS hoặc phần cứng. Nhưng vùng được giải phóng chỉ có thể tái sử dụng khi allocator đã xác nhận vòng đời đối tượng kết thúc và không còn tham chiếu hợp lệ theo mô hình quản lý.

### 12.1. Dữ liệu cũ có thể còn trong vùng nhớ

Sau khi giải phóng, byte cũ có thể vẫn còn cho đến khi bị ghi đè. Một yêu cầu mới có thể nhận lại đúng vùng đó và nhìn thấy dữ liệu cũ nếu nó không khởi tạo vùng trước khi đọc. Vì vậy:

- Không được đọc nội dung chưa khởi tạo chỉ vì vùng đã được cấp.
- Thành phần quản lý dữ liệu nhạy cảm cần xóa/ghi đè theo chính sách trước khi tái sử dụng hoặc trả vùng cho bên không tin cậy.
- Không nên giả định mọi allocator tự động zero memory.
- Cần phân biệt vùng được cấp phát nhưng chưa khởi tạo với vùng đã được khởi tạo giá trị mặc định.

Một số API hoặc cơ chế hệ điều hành có bảo đảm cấp vùng được zero; bảo đảm đó phụ thuộc API và nguồn vùng nhớ. Không nên suy rộng cho mọi thao tác cấp phát.

## 13. Tái sử dụng và vòng đời đối tượng

Allocator quản lý vùng nhớ ở mức khối; ứng dụng hoặc runtime quản lý ý nghĩa và vòng đời đối tượng nằm trong khối đó. Hai lớp này cần phối hợp.

Ví dụ, một worker tạo đối tượng yêu cầu, xử lý xong rồi trả vùng cho pool. Nếu một thành phần khác vẫn giữ con trỏ đến đối tượng cũ, sau khi slot được cấp cho đối tượng mới, tham chiếu cũ có thể đọc/ghi nhầm dữ liệu của đối tượng mới.

Các lỗi thường gặp:

| Lỗi | Mô tả |
| --- | --- |
| **Use-after-free** | Tiếp tục truy cập vùng sau khi đã giải phóng. |
| **Double free** | Giải phóng cùng vùng nhiều lần khi allocator yêu cầu chỉ trả một lần. |
| **Stale reference** | Tham chiếu cũ vẫn được giữ sau khi vùng đã được tái sử dụng hoặc chuyển vị trí. |
| **Memory leak** | Vùng không còn cần nhưng không được trả lại. |
| **Wrong-size free** | Trả vùng với kích thước hoặc metadata không khớp hợp đồng allocator. |
| **Data exposure** | Dữ liệu nhạy cảm cũ còn lại và bị thành phần mới đọc được. |

Một số allocator có cơ chế phát hiện double free, kiểm tra canary, quarantine hoặc trì hoãn tái sử dụng để hỗ trợ phát hiện lỗi. Những biện pháp này làm tăng độ an toàn trong một số trường hợp nhưng có thể tăng chi phí bộ nhớ và thời gian.

## 14. Fragmentation: bộ nhớ trống nhưng không dùng được hiệu quả

Hai dạng phân mảnh thường được phân biệt:

- **Internal fragmentation:** phần dung lượng nằm trong khối đã cấp nhưng không thuộc payload yêu cầu, thường do làm tròn size class, alignment hoặc metadata.
- **External fragmentation:** vùng trống bị chia thành nhiều khoảng rời rạc; tổng dung lượng trống có thể đủ nhưng không có khối liên tục đủ lớn cho yêu cầu.

Ví dụ external fragmentation:

~~~text
Tổng vùng:
+----------+----------+----------+----------+----------+
| Đang dùng| Trống 16 | Đang dùng| Trống 16 | Đang dùng|
+----------+----------+----------+----------+----------+

Tổng trống = 32 byte
Yêu cầu mới = 24 byte liên tục

Không có khối riêng nào đủ lớn nếu chưa thể gộp.
~~~

Nếu hai khối trống nằm cạnh nhau và allocator có thể coalesce, chúng có thể trở thành khối 32 byte. Nếu bị ngăn cách bởi khối đang dùng, chúng không thể gộp trực tiếp.

### 14.1. Vì sao size class vẫn có thể phân mảnh?

Size class giảm chi phí tìm kiếm và hỗ trợ tái sử dụng nhanh, nhưng mỗi nhóm có thể giữ các trang/arena riêng. Một nhóm có nhiều slot trống trong khi nhóm khác thiếu slot; bộ nhớ trống ở nhóm này không nhất thiết chuyển ngay sang nhóm kia. Đây là sự đánh đổi giữa tốc độ, locality và khả năng sử dụng linh hoạt toàn bộ vùng nhớ.

### 14.2. Một số cách giảm phân mảnh

- Dùng size class phù hợp với phân phối kích thước thực tế.
- Gộp các khối trống liền kề khi phù hợp.
- Dùng pool cho đối tượng có kích thước và vòng đời tương tự.
- Hạn chế mẫu cấp phát/giải phóng gây xen kẽ các khối sống lâu và ngắn hạn.
- Dùng arena/region cho dữ liệu được giải phóng cùng lúc.
- Dùng cấu trúc chunked nếu không bắt buộc một vùng liên tục lớn.
- Theo dõi tỷ lệ payload so với dung lượng allocator đã giữ.

Không có kỹ thuật nào loại bỏ mọi dạng phân mảnh. Cần chọn theo workload và giới hạn của hệ thống.

## 15. Allocator đa luồng và cache cục bộ

Khi nhiều luồng cùng cấp phát/giải phóng, nếu mọi thao tác phải khóa một free list toàn cục, lock contention có thể trở thành nút thắt. Một số allocator dùng **thread-local cache**, per-thread arena hoặc cấu trúc phân vùng để giảm tranh chấp.

### 15.1. Thread-local cache

Mỗi luồng có thể giữ một số khối trống của các size class thường dùng. Khi luồng cần một khối nhỏ, nó lấy từ cache cục bộ; khi giải phóng, khối có thể quay về cache của luồng đó. Điều này giảm số lần phải khóa cấu trúc toàn cục.

Đổi lại, bộ nhớ có thể bị giữ phân tán trong cache của nhiều luồng. Một luồng khác có thể đang cần khối trong khi cache của luồng trước còn nhiều khối trống. Allocator cần chính sách chuyển khối, giới hạn cache hoặc thu hồi định kỳ.

### 15.2. Remote free

Một đối tượng có thể được cấp bởi luồng A nhưng được giải phóng bởi luồng B. Đây là trường hợp **remote free**. Allocator cần xác định vùng thuộc arena/cache nào và chuyển khối về nơi quản lý thích hợp.

Một số thiết kế gửi khối về hàng đợi của luồng sở hữu, một số dùng cấu trúc dùng chung hoặc cơ chế khác. Nếu chuyển giao không được đồng bộ đúng, có thể mất khối, cấp trùng hoặc làm hỏng free list.

### 15.3. Cân bằng giữa tốc độ và bộ nhớ giữ lại

| Cách tổ chức | Lợi ích | Chi phí/đánh đổi |
| --- | --- | --- |
| Một free list toàn cục | Dễ chia sẻ khối trống giữa các luồng. | Có thể tranh chấp khóa khi tải cao. |
| Per-thread cache | Cấp phát nhỏ nhanh, giảm lock contention. | Giữ bộ nhớ phân tán và cần cơ chế cân bằng. |
| Per-thread/per-CPU arena | Giảm tranh chấp trong vùng riêng. | Có thể phân mảnh giữa các arena. |
| Remote-free queue | Chuyển khối về đúng chủ sở hữu mà không khóa trực tiếp cache ở mọi thao tác. | Cần xử lý queue, đồng bộ và thời điểm gom khối. |

## 16. Yêu cầu bộ nhớ từ allocator và hệ điều hành

Một allocator có thể giữ các vùng lớn đã xin từ hệ điều hành hoặc nền tảng rồi tự chia nhỏ để phục vụ ứng dụng. Khi một đối tượng được giải phóng, allocator thường chỉ đánh dấu khối là trống và giữ lại trong heap/pool để tái sử dụng.

Do đó cần phân biệt:

- **Free trong allocator:** khối không còn được ứng dụng sử dụng và có thể cấp lại trong phạm vi allocator.
- **Trả vùng về OS:** allocator thu hồi một vùng lớn và yêu cầu hệ điều hành bỏ ánh xạ/thu hồi tài nguyên theo cơ chế nền tảng.
- **RSS/working set:** lượng bộ nhớ vật lý hoặc bộ nhớ thường trú mà tiến trình đang sử dụng theo cách đo của OS.
- **Virtual address space:** không gian địa chỉ được ánh xạ hoặc dành cho tiến trình; không đồng nhất với RAM đang sử dụng.

Một ứng dụng giải phóng nhiều đối tượng có thể thấy bộ nhớ trống trong allocator tăng nhưng RSS của tiến trình không giảm ngay. Allocator có thể giữ lại các trang để phục vụ yêu cầu sau, hoặc vùng đó không thể trả về OS vì còn đối tượng sống ở cùng trang/arena.

Một số allocator có thể trả lại trang trống khi đạt điều kiện, trim heap hoặc bỏ ánh xạ vùng lớn. Hành vi và thời điểm phụ thuộc OS, allocator, kích thước vùng và cấu hình.

## 17. Cấp phát bộ nhớ trong môi trường nhúng

Thiết bị nhúng thường có RAM giới hạn và yêu cầu thời gian đáp ứng có thể dự đoán. Vì vậy, nhiều hệ thống ưu tiên **fixed-size pool**, slab hoặc allocator có giới hạn thay vì để heap tăng tự do.

| Cách quản lý | Trường hợp phù hợp | Điểm cần chú ý |
| --- | --- | --- |
| Fixed-size pool | Nhiều đối tượng cùng kích thước, số lượng tối đa biết trước. | Pool cạn thì phải có chính sách rõ ràng. |
| Slab/size class | Nhiều loại đối tượng lặp lại theo nhóm kích thước. | Phần dư và bộ nhớ giữ theo nhóm. |
| Buddy allocator | Quản lý khối có kích thước theo bậc, cần tách/gộp có quy tắc. | Internal fragmentation do làm tròn bậc. |
| Heap tổng quát | Dữ liệu có kích thước đa dạng, cần linh hoạt. | Thời gian cấp phát và phân mảnh có thể khó dự đoán. |
| Static allocation | Số lượng và kích thước vùng biết trước khi chạy. | Linh hoạt thấp nhưng có thể dễ phân tích bộ nhớ. |

Trong hệ thống thời gian thực, không chỉ quan tâm tốc độ trung bình mà còn quan tâm **thời gian xấu nhất**. Một allocator có thể nhanh trung bình nhưng thỉnh thoảng phải quét danh sách dài, gộp nhiều khối hoặc xin vùng mới, làm thời gian cấp phát khó dự đoán.

Một số thiết kế nhúng tránh cấp phát động trong đường xử lý thời gian thực; chúng cấp phát trước khi vào giai đoạn vận hành hoặc dùng pool có thời gian thao tác được giới hạn. Quyết định phụ thuộc yêu cầu của thiết bị và khả năng của allocator.

## 18. Chẩn đoán vấn đề cấp phát và tái sử dụng

Khi ứng dụng chậm, hết bộ nhớ hoặc có lỗi dữ liệu sau khi tái sử dụng vùng, cần quan sát:

| Chỉ số/dấu hiệu | Điều có thể phát hiện |
| --- | --- |
| Số lần cấp phát/giải phóng | Tần suất allocator được gọi và vòng đời đối tượng. |
| Phân phối kích thước yêu cầu | Size class nào được dùng nhiều, lớp nào gây dư nhiều. |
| Tỷ lệ payload / reserved bytes | Mức internal fragmentation hoặc dung lượng allocator giữ lại. |
| Số lượng và kích thước free block | Tình trạng phân mảnh ngoài và khả năng đáp ứng yêu cầu lớn. |
| Số lần split/coalesce | Mức hoạt động của cấu trúc khối và chi phí quản lý. |
| Cache hit/miss của allocator | Mức tái sử dụng từ thread-local cache hoặc pool. |
| Lock wait và thời gian cấp phát | Tranh chấp giữa các luồng và độ trễ allocator. |
| RSS, virtual size và heap committed | Phân biệt bộ nhớ allocator giữ với bộ nhớ OS cấp/ánh xạ. |
| Lỗi use-after-free/double free | Vấn đề ownership và vòng đời đối tượng. |

### Một số triệu chứng thường gặp

- **Cấp phát nhỏ nhưng chậm:** free list dài, lock contention, cache allocator không hiệu quả hoặc metadata bị kiểm tra quá nhiều.
- **Bộ nhớ tăng dù đã giải phóng:** allocator giữ vùng để tái sử dụng, có cache cục bộ, fragmentation hoặc còn tham chiếu sống.
- **Yêu cầu lớn thất bại dù tổng free bytes đủ:** external fragmentation hoặc giới hạn vùng liên tục.
- **Một size class giữ quá nhiều bộ nhớ:** phân phối size class không phù hợp hoặc các slot trống không được thu hồi/chuyển nhóm.
- **Dữ liệu cũ xuất hiện trong đối tượng mới:** vùng được tái sử dụng nhưng không khởi tạo/xóa theo yêu cầu.
- **Crash sau khi free:** có thể là use-after-free, double free hoặc metadata allocator bị ghi hỏng từ trước.

## 19. Ví dụ xuyên suốt: allocator xử lý yêu cầu nhỏ

Giả sử ứng dụng thường xuyên tạo các bản ghi có payload khoảng 20 đến 28 byte. Allocator có size class 16, 24, 32 và 48 byte:

1. Ứng dụng yêu cầu 25 byte.
2. Allocator ánh xạ yêu cầu vào size class 32 byte.
3. Nếu bin 32 byte có slot trống, allocator lấy một slot và trả địa chỉ cho ứng dụng.
4. Ứng dụng sử dụng payload 25 byte; phần còn lại trong slot là internal fragmentation theo ví dụ.
5. Khi ứng dụng kết thúc sử dụng và giải phóng, slot trở lại bin 32 byte hoặc cache cục bộ.
6. Một yêu cầu 27 byte sau đó có thể tái sử dụng slot mà không cần xin vùng mới từ OS.
7. Khi một slab có nhiều slot trống, allocator có thể giữ lại hoặc thu hồi slab tùy chính sách.

~~~text
Bin 32 byte:

+--------+--------+--------+--------+
| Slot 1 | Slot 2 | Slot 3 | Slot 4 |
+--------+--------+--------+--------+
|  dùng  | trống  |  dùng  | trống  |
+--------+--------+--------+--------+

Giải phóng Slot 1:
+--------+--------+--------+--------+
| trống  | trống  |  dùng  | trống  |
+--------+--------+--------+--------+

Yêu cầu 27 byte tiếp theo có thể lấy Slot 1.
~~~

Ví dụ minh họa việc tái sử dụng trong một nhóm kích thước. Trong allocator thực tế, slot có thể được lưu trong slab, page hoặc arena; cache của luồng và chính sách thu hồi có thể làm đường đi khác nhau.

## 20. Những nhầm lẫn thường gặp

**“Free list chứa mọi byte chưa dùng trong máy.”** Không. Nó thường quản lý những khối thuộc phạm vi một allocator/heap/arena cụ thể; bộ nhớ OS và các allocator khác có thể được quản lý riêng.

**“Giải phóng một khối đồng nghĩa RAM lập tức trả về hệ điều hành.”** Không. Khối có thể chỉ được đưa về free list hoặc pool để tái sử dụng.

**“Tổng bộ nhớ trống đủ thì mọi yêu cầu đều cấp được.”** Không. Yêu cầu có thể cần một vùng liên tục, đúng alignment hoặc đúng size class; fragmentation và giới hạn địa chỉ vẫn có thể làm thất bại.

**“Best-fit luôn giảm phân mảnh tốt nhất.”** Không. Nó có thể để lại nhiều mảnh nhỏ và tốn thời gian tìm kiếm; kết quả phụ thuộc workload và cách quản lý.

**“Size class không gây lãng phí vì tái sử dụng nhanh.”** Không. Làm tròn kích thước có thể gây internal fragmentation và bộ nhớ giữ lại giữa các nhóm.

**“Vùng đã free thì byte bên trong bằng 0.”** Không. Nội dung cũ có thể còn nguyên hoặc bị allocator ghi metadata; chỉ dùng dữ liệu sau khi đã khởi tạo theo hợp đồng.

**“Pool luôn tốt hơn allocator tổng quát.”** Không. Pool phù hợp với kích thước/vòng đời dự đoán được; nếu thiết kế không phù hợp, pool có thể giữ bộ nhớ không cần thiết hoặc cạn trong khi nơi khác còn trống.

**“Allocator đa luồng chỉ cần một mutex.”** Một mutex có thể bảo vệ tính đúng đắn nhưng gây tranh chấp; allocator hiệu năng cao có thể cần cache cục bộ, arena hoặc cơ chế chuyển khối phù hợp.

## 21. Tình huống tự kiểm tra

**Tình huống A — First-fit.** Free list theo thứ tự có các khối 24, 80, 48 và 128 byte. Yêu cầu 40 byte. First-fit chọn khối nào? **Khối 80 byte**, vì đây là khối đầu tiên đủ lớn.

**Tình huống B — Best-fit.** Với cùng danh sách và yêu cầu 40 byte, best-fit chọn khối nào? **Khối 48 byte**, vì nó là khối nhỏ nhất vẫn đủ lớn.

**Tình huống C — Coalescing.** Hai khối trống 32 và 48 byte nằm liền kề, không có khối đang dùng xen giữa. Nếu allocator hỗ trợ gộp, khối mới có kích thước cơ bản bao nhiêu? **80 byte**, trước khi xét metadata và alignment.

**Tình huống D — Size class.** Yêu cầu 49 byte được làm tròn lên lớp 64 byte. Internal fragmentation theo payload là bao nhiêu? **15 byte.**

**Tình huống E — Pool cạn.** Pool có 100 slot và cả 100 slot đang được giữ. Yêu cầu mới đến. Có thể cấp slot thứ 101 nếu pool cố định không? **Không.** Hệ thống phải chờ, từ chối, dùng nguồn dự phòng hoặc áp dụng chính sách khác đã thiết kế.

**Tình huống F — RSS không giảm.** Ứng dụng giải phóng nhiều đối tượng nhưng RSS không giảm ngay. Có nhất thiết là memory leak? **Không.** Allocator có thể giữ trang trống để tái sử dụng; cần kiểm tra số đối tượng còn sống, heap/arena và bộ nhớ OS.

**Tình huống G — Dữ liệu cũ.** Một slot được giải phóng rồi cấp cho đối tượng mới. Đối tượng mới đọc một trường chưa khởi tạo và thấy dữ liệu cũ. Nguyên nhân có thể là gì? **Allocator tái sử dụng vùng nhưng không bảo đảm zeroing; đối tượng mới phải khởi tạo trường trước khi đọc.**

**Tình huống H — Bộ nhớ phân tán.** Tổng free bytes là 128 byte, nhưng khối trống lớn nhất chỉ 32 byte. Yêu cầu một khối liên tục 64 byte có thể thất bại không? **Có**, nếu allocator không thể gộp hoặc lấy thêm vùng phù hợp.

## 22. Ghi nhớ

**Free list** giúp allocator ghi nhận và tái sử dụng những khối trống. Các thuật toán tìm kiếm như first-fit, best-fit và next-fit chọn khối theo những tiêu chí khác nhau; split và coalescing điều chỉnh kích thước các khối. **Size class, segregated bins, slab và pool** tăng tốc cấp phát lặp lại bằng cách nhóm các khối có kích thước phù hợp, đổi lại có thể tạo internal fragmentation hoặc giữ bộ nhớ trong nhóm riêng.

Khi phân tích một allocator, hãy xác định phạm vi vùng quản lý, cách lưu metadata, cách tìm khối, chính sách tách/gộp, size class, hành vi khi giải phóng và điều kiện trả vùng về hệ điều hành. Đồng thời kiểm tra ownership, lifetime, khởi tạo dữ liệu và đồng bộ giữa các luồng. Các cơ chế này là nền tảng của runtime cho chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
