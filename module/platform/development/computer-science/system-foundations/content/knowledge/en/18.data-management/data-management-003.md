# Chỉ mục B+ tree và tổ chức LSM ở mức hệ thống lưu trữ

## 1. Vì sao hệ thống lưu trữ cần cấu trúc chỉ mục?

Một bảng dữ liệu có thể chứa hàng triệu hoặc hàng tỷ bản ghi. Nếu mỗi truy vấn đều phải đọc lần lượt toàn bộ dữ liệu để tìm một khóa, thời gian xử lý sẽ tăng theo kích thước bảng và tạo nhiều thao tác đọc đĩa. **Chỉ mục** (index) là cấu trúc phụ giúp tìm vị trí dữ liệu nhanh hơn bằng cách tổ chức khóa theo một quy tắc có thể tra cứu.

Ở tầng lưu trữ, hai họ cấu trúc thường gặp là **B+ tree** và **Log-Structured Merge Tree (LSM tree)**. B+ tree duy trì cấu trúc cây cân bằng và cập nhật các trang tại chỗ theo cách có kiểm soát. LSM tổ chức dữ liệu thành các đợt ghi tuần tự, sau đó hợp nhất các tệp đã sắp xếp ở nền. Hai cách tiếp cận tạo ra những đánh đổi khác nhau về độ trễ đọc, thông lượng ghi, khuếch đại ghi và chi phí bảo trì.

Trong chương Hệ quản trị dữ liệu, chủ đề này kết nối chỉ mục với cách hệ thống lưu trữ dùng trang đĩa, bộ đệm, nhật ký ghi, tệp dữ liệu và cơ chế khôi phục. Hiểu B+ tree và LSM giúp giải thích vì sao một truy vấn có thể đọc ít trang, vì sao một lần ghi có thể tạo nhiều lần ghi vật lý, và vì sao compaction có thể ảnh hưởng đến độ trễ của dịch vụ.

## 2. Chỉ mục và thứ tự khóa

Giả sử bảng đơn hàng có các trường:

~~~text
orders(order_id, customer_id, created_at, total)
~~~

Nếu thường xuyên tìm đơn hàng theo `order_id` hoặc tìm các đơn hàng của một khách hàng theo thời gian, hệ quản trị cơ sở dữ liệu có thể xây dựng chỉ mục trên các cột tương ứng. Chỉ mục lưu khóa đã được sắp xếp cùng thông tin giúp tìm bản ghi hoặc vị trí tiếp theo.

Ví dụ, truy vấn:

~~~sql
SELECT *
FROM orders
WHERE customer_id = 42
ORDER BY created_at;
~~~

một chỉ mục trên `(customer_id, created_at)` có thể giúp định vị khoảng khóa của khách hàng 42 và duyệt các khóa theo thứ tự thời gian. Chỉ mục có lợi khi truy vấn dùng điều kiện phù hợp với thứ tự khóa, nhưng nó tiêu tốn dung lượng và cần được cập nhật khi dữ liệu thay đổi.

### 2.1. Chỉ mục không thay thế dữ liệu gốc

Chỉ mục thường là cấu trúc bổ sung. Khi một bản ghi được chèn, sửa hoặc xóa, hệ thống có thể phải cập nhật cả dữ liệu chính lẫn một hoặc nhiều chỉ mục. Một bảng có nhiều chỉ mục có thể làm truy vấn đọc nhanh hơn nhưng khiến thao tác ghi tốn thêm công việc.

Một mục chỉ mục có thể chứa:

- Giá trị khóa được sắp xếp.
- Con trỏ đến trang con hoặc bản ghi.
- Định danh bản ghi, chẳng hạn row ID hoặc khóa chính.
- Thông tin phụ phục vụ lọc, kiểm tra hoặc điều hướng.

Thiết kế cụ thể phụ thuộc hệ quản trị dữ liệu. Một số chỉ mục chứa trực tiếp toàn bộ bản ghi (clustered index hoặc dạng tổ chức dữ liệu theo khóa); một số chỉ mục phụ chứa khóa và con trỏ tới bản ghi ở cấu trúc khác.

## 3. B+ tree là gì?

**B+ tree** là cây tìm kiếm cân bằng nhiều nhánh. Các nút trong (internal nodes) chủ yếu chứa khóa phân tách và con trỏ đến nút con; các bản ghi hoặc con trỏ đến bản ghi được lưu ở các nút lá (leaf nodes). Các nút lá thường được liên kết với nhau theo thứ tự khóa để hỗ trợ quét một khoảng giá trị.

Đặc điểm quan trọng:

- Cây luôn được duy trì cân bằng theo số mức; các nút lá nằm ở cùng độ sâu.
- Một nút chứa nhiều khóa và nhiều con trỏ, nên cây có độ rộng lớn (fanout cao).
- Các khóa phân tách ở nút trong định hướng tìm kiếm; dữ liệu ở lá hỗ trợ tra cứu và duyệt phạm vi.
- Cây được chia thành các trang có kích thước phù hợp với đơn vị I/O của hệ thống lưu trữ.

~~~mermaid
flowchart TD
    R["Nút gốc: 30 | 60"] --> A["Nút trong: < 30"]
    R --> B["Nút trong: 30 đến < 60"]
    R --> C["Nút trong: >= 60"]
    A --> L1["Lá: 5, 12, 18, 24"]
    B --> L2["Lá: 30, 37, 45, 52"]
    C --> L3["Lá: 60, 68, 75, 91"]
    L1 -. "liên kết lá" .-> L2
    L2 -. "liên kết lá" .-> L3
~~~

Sơ đồ chỉ minh họa cách phân vùng khóa. Một B+ tree thực tế có thể có nhiều khóa trong mỗi nút, nhiều tầng hơn và các quy tắc phân chia cụ thể do hệ quản trị lựa chọn.

### 3.1. Vì sao B+ tree có fanout lớn?

Trong hệ thống lưu trữ, một nút thường được lưu trong một trang, ví dụ trang 4 KiB, 8 KiB hoặc 16 KiB. Nếu mỗi khóa và con trỏ chiếm ít byte, một trang có thể chứa hàng chục hoặc hàng trăm mục. Số nhánh lớn làm cây thấp hơn so với cây nhị phân.

Ví dụ, nếu fanout trung bình là 100, ba lần phân nhánh có thể định tuyến đến khoảng một triệu vùng lá theo ước lượng lý tưởng. Số lượng thực tế phụ thuộc kích thước khóa, mức lấp đầy trang, metadata và phân bố dữ liệu.

Độ cao cây tăng chậm khi số bản ghi tăng. Do đó, tra cứu khóa thường cần số lần đọc trang theo số tầng của cây, và các trang gốc hoặc tầng trên thường được giữ trong bộ nhớ đệm.

### 3.2. Nút trong và nút lá

Nút trong lưu các khóa phân tách và con trỏ đến các khoảng khóa. Khi tìm khóa `k`, thuật toán so sánh `k` với các khóa phân tách để chọn nhánh phù hợp, rồi tiếp tục xuống tầng thấp hơn.

Nút lá lưu các khóa ở vùng cuối cây cùng giá trị hoặc con trỏ tới bản ghi. Trong nhiều hệ thống, các lá được nối theo thứ tự khóa. Sau khi tìm được khóa đầu tiên của một khoảng, hệ thống có thể đi qua các lá kế tiếp thay vì quay lại từ gốc cho từng khóa.

Điều này làm B+ tree phù hợp với:

- Tìm kiếm bằng khóa chính xác.
- Tìm kiếm theo khoảng, ví dụ `created_at >= t1 AND created_at < t2`.
- Duyệt dữ liệu theo thứ tự khóa.
- Truy vấn tiền tố hoặc truy vấn theo nhiều cột khi thứ tự khóa phù hợp.

## 4. Tra cứu, chèn và xóa trong B+ tree

### 4.1. Tra cứu một khóa

Để tìm một khóa:

1. Bắt đầu tại nút gốc.
2. So sánh khóa cần tìm với các khóa phân tách.
3. Theo con trỏ đến nút con chứa khoảng khóa tương ứng.
4. Lặp lại cho đến nút lá.
5. Tìm khóa trong nút lá và lấy giá trị hoặc con trỏ bản ghi.

Nếu một nút chưa nằm trong buffer pool hoặc page cache, hệ thống cần đọc trang đó từ tầng lưu trữ. Các nút trên cao thường được truy cập thường xuyên nên có cơ hội được cache tốt.

### 4.2. Chèn khóa và tách nút (split)

Khi chèn khóa mới, hệ thống tìm nút lá thích hợp và thêm mục khóa vào đúng vị trí. Nếu trang còn chỗ, thao tác có thể hoàn tất bằng việc ghi lại trang. Nếu trang đầy, B+ tree cần **tách nút** (split):

1. Phân chia các mục khóa của nút đầy thành hai nút.
2. Cập nhật liên kết lá nếu nút bị tách là lá.
3. Đưa khóa phân tách và con trỏ mới lên nút cha.
4. Nếu nút cha cũng đầy, tiếp tục tách lên trên.
5. Nếu gốc phải tách, tạo một gốc mới và tăng chiều cao cây.

~~~mermaid
flowchart TD
    A["Trang lá đầy"] --> B["Chia mục khóa thành hai trang"]
    B --> C["Cập nhật liên kết giữa các lá"]
    C --> D["Thêm khóa phân tách vào nút cha"]
    D --> E{"Nút cha còn chỗ?"}
    E -->|Có| F["Hoàn tất"]
    E -->|Không| G["Tách nút cha và tiếp tục lên trên"]
    G --> H{"Đã tách đến gốc?"}
    H -->|Không| D
    H -->|Có| I["Tạo gốc mới"]
~~~

Split có thể làm một thao tác ghi phát sinh nhiều lần cập nhật trang. Hệ quản trị cần phối hợp cập nhật cây với cơ chế ghi nhật ký và phục hồi để tránh cấu trúc bị hỏng khi máy mất điện giữa chừng.

### 4.3. Xóa khóa và gộp/redistribute

Khi xóa một khóa, hệ thống xóa mục tương ứng khỏi lá. Nếu nút vẫn đủ mức lấp đầy tối thiểu theo quy tắc cây, không cần thay đổi cấu trúc ở tầng trên. Nếu nút trở nên quá thưa, hệ thống có thể:

- **Redistribute**: mượn hoặc phân phối lại khóa từ nút anh em và cập nhật khóa phân tách ở cha.
- **Merge**: gộp hai nút thành một, xóa con trỏ và khóa phân tách dư ở cha.

Việc gộp có thể lan lên các tầng trên, thậm chí làm giảm chiều cao cây nếu gốc chỉ còn một con trỏ. Một số hệ quản trị chọn trì hoãn hoặc tránh merge thường xuyên vì chi phí cập nhật cấu trúc; chi tiết phụ thuộc cách triển khai.

## 5. B+ tree và thao tác đọc theo khoảng

Một ưu điểm quan trọng của B+ tree là khả năng quét phạm vi. Giả sử chỉ mục được sắp theo `(customer_id, created_at)`. Để tìm đơn hàng của khách hàng 42 trong một ngày:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
  AND created_at >= '2026-11-01'
  AND created_at <  '2026-12-01'
ORDER BY created_at;
~~~

Hệ thống tìm vị trí đầu tiên thỏa điều kiện bằng cách đi từ gốc xuống lá, rồi duyệt liên tiếp các mục trong những lá tiếp theo cho đến khi khóa vượt khỏi khoảng cần lấy. Nếu các lá liên kết theo thứ tự khóa, thao tác này tận dụng truy cập tuần tự.

Thứ tự cột trong chỉ mục ghép rất quan trọng. Chỉ mục `(customer_id, created_at)` thường hỗ trợ tốt truy vấn có điều kiện bằng trên customer_id và khoảng trên created_at. Truy vấn chỉ lọc created_at có thể không tận dụng hiệu quả cùng chỉ mục đó vì khóa được sắp theo customer_id trước.

### 5.1. Clustered và secondary index

Trong một số hệ quản trị:

- **Clustered index** tổ chức bản ghi dữ liệu theo thứ tự của khóa chỉ mục. Mỗi khóa lá có thể chứa bản ghi hoặc dữ liệu hàng.
- **Secondary index** là cấu trúc riêng, lưu khóa phụ cùng khóa chính hoặc vị trí bản ghi để tìm đến dữ liệu gốc.

Nếu truy vấn dùng secondary index nhưng cần nhiều cột không có trong chỉ mục, hệ thống có thể phải thực hiện thêm lượt tra cứu bản ghi (lookup) theo khóa chính. Một chỉ mục bao phủ (covering index) chứa đủ các cột cần thiết có thể tránh lượt đọc bổ sung, nhưng làm chỉ mục lớn hơn và tăng chi phí ghi.

Các thuật ngữ và chi tiết tổ chức clustered index khác nhau giữa các hệ quản trị. Không nên giả định mọi cơ sở dữ liệu đều lưu dữ liệu hàng theo cùng một cách.

## 6. LSM tree là gì?

**Log-Structured Merge Tree (LSM tree)** là họ cấu trúc lưu trữ tối ưu cho khối lượng ghi lớn. Thay vì cập nhật trực tiếp một trang cây ở vị trí ngẫu nhiên cho mỗi lần ghi, hệ thống thường ghi tuần tự vào nhật ký và vùng đệm trong bộ nhớ, sau đó ghi các tập khóa đã sắp xếp thành những tệp bất biến (immutable files) trên thiết bị lưu trữ.

LSM tree không nhất thiết là một cây duy nhất nằm hoàn toàn trong RAM. Nó thường gồm nhiều thành phần:

- **Write-Ahead Log (WAL)**: nhật ký ghi trước để phục hồi dữ liệu khi tiến trình hoặc máy chủ gặp sự cố.
- **Memtable**: cấu trúc có thứ tự trong RAM chứa các cập nhật mới nhất, thường là skip list hoặc cây cân bằng.
- **Immutable memtable**: memtable đã đầy và được đóng băng trong lúc một memtable mới nhận ghi.
- **SSTable** (Sorted String Table): tệp bất biến chứa các mục đã sắp xếp theo khóa.
- **Compaction**: quá trình hợp nhất các SSTable để kiểm soát số lượng tệp, loại bỏ phiên bản cũ và tổ chức dữ liệu theo tầng.

### 6.1. Đường ghi (write path)

Một đường ghi điển hình:

1. Ứng dụng gửi thao tác ghi.
2. Hệ thống ghi bản ghi vào WAL theo chính sách đồng bộ đã cấu hình.
3. Hệ thống cập nhật memtable trong RAM.
4. Khi memtable đạt ngưỡng, nó trở thành immutable memtable; một memtable mới được tạo để tiếp tục nhận ghi.
5. Tiến trình nền sắp xếp và flush immutable memtable thành một SSTable trên thiết bị lưu trữ.
6. Hệ thống có thể xóa phần WAL tương ứng khi dữ liệu đã được lưu bền vững theo quy tắc phục hồi.

~~~mermaid
flowchart TD
    A["Yêu cầu ghi"] --> B["Append vào WAL"]
    B --> C["Cập nhật memtable"]
    C --> D{"Memtable đạt ngưỡng?"}
    D -->|Không| E["Tiếp tục nhận ghi"]
    D -->|Có| F["Đóng băng thành immutable memtable"]
    F --> G["Tạo memtable mới"]
    F --> H["Flush theo thứ tự khóa thành SSTable"]
    H --> I["Cập nhật metadata và trạng thái lưu trữ"]
~~~

Ghi vào WAL thường là ghi tuần tự, còn cập nhật memtable là thao tác trong RAM. Flush tạo tệp SSTable mới theo thứ tự khóa, có thể ghi tuần tự và tận dụng thông lượng của SSD/HDD. Cơ chế này giúp giảm nhiều thao tác ghi ngẫu nhiên nhỏ.

WAL và memtable có vai trò khác nhau: WAL phục vụ khôi phục sau sự cố; memtable phục vụ truy vấn nhanh các cập nhật chưa flush. Một hệ thống có thể chọn mức đồng bộ WAL khác nhau để đánh đổi độ bền dữ liệu và độ trễ. Nếu xác nhận ghi trước khi WAL được lưu bền vững, sự cố mất điện có thể làm mất các cập nhật vừa được xác nhận; hành vi cụ thể phụ thuộc cấu hình durability.

### 6.2. SSTable

**SSTable** là tệp dữ liệu bất biến, trong đó các mục được sắp xếp theo khóa. Vì thứ tự khóa không thay đổi sau khi tệp được tạo, hệ thống có thể xây dựng metadata như:

- Chỉ mục thưa (sparse index) ánh xạ một số khóa mốc đến vị trí trong tệp.
- Bộ lọc Bloom để kiểm tra nhanh một khóa có thể tồn tại trong tệp hay không.
- Metadata về khoảng khóa nhỏ nhất/lớn nhất.
- Checksum, thông tin nén và cấu trúc block.

SSTable thường được chia thành các block để đọc một phần dữ liệu thay vì nạp cả tệp. Các block có thể được nén và cache riêng. Khi tìm một khóa, hệ thống sử dụng metadata để định vị block rồi đọc block chứa khóa cần tìm.

Tệp bất biến giúp giảm nhu cầu sửa tại chỗ và đơn giản hóa một số cơ chế đồng thời. Tuy nhiên, dữ liệu cũ và dữ liệu mới có thể cùng tồn tại trong nhiều SSTable cho đến khi compaction hợp nhất chúng.

## 7. Đường đọc trong LSM

Khi đọc một khóa, hệ thống phải tìm phiên bản mới nhất của khóa đó. Đường đọc thường kiểm tra:

1. Memtable đang nhận ghi.
2. Các immutable memtable chưa flush.
3. Những SSTable có khả năng chứa khóa, theo thứ tự ưu tiên phiên bản hoặc tầng.

Nếu khóa xuất hiện ở nhiều nơi, hệ thống chọn phiên bản mới nhất theo sequence number hoặc timestamp logic mà triển khai sử dụng. Một tombstone mới hơn có thể cho biết khóa đã bị xóa, vì vậy hệ thống không được trả về bản ghi cũ nằm trong SSTable khác.

~~~mermaid
flowchart TD
    A["Đọc khóa k"] --> B{"Có trong memtable?"}
    B -->|Có| C["Trả phiên bản mới nhất"]
    B -->|Không| D["Kiểm tra immutable memtable"]
    D --> E{"Có kết quả?"}
    E -->|Có| C
    E -->|Không| F["Xác định SSTable có thể chứa k"]
    F --> G["Dùng Bloom filter và chỉ mục"]
    G --> H["Đọc block cần thiết"]
    H --> I{"Có phiên bản phù hợp?"}
    I -->|Có| C
    I -->|Không| J["Trả không tìm thấy"]
~~~

Nếu một khóa không nằm trong memtable, hệ thống có thể cần kiểm tra nhiều SSTable. Số lượng tệp và cách chúng được tổ chức ảnh hưởng trực tiếp đến độ trễ đọc. Cache, Bloom filter và compaction giúp giảm số lần đọc đĩa cần thiết.

### 7.1. Bloom filter

**Bloom filter** là cấu trúc xác suất dùng để kiểm tra một phần tử có thể thuộc một tập hợp hay chắc chắn không thuộc tập hợp. Với một khóa:

- Nếu Bloom filter trả lời **không có**, hệ thống có thể bỏ qua SSTable đó.
- Nếu Bloom filter trả lời **có thể có**, hệ thống vẫn phải kiểm tra chỉ mục và dữ liệu trong SSTable.

Bloom filter có thể tạo **false positive** (báo có dù khóa không tồn tại), nhưng không được tạo false negative nếu được xây dựng và sử dụng đúng. Vì vậy, nó giúp tránh một số lần đọc vô ích nhưng không thay thế bước xác minh dữ liệu thực tế.

Kích thước filter và số hàm băm ảnh hưởng đến tỷ lệ false positive cùng bộ nhớ sử dụng. Cấu hình filter là một đánh đổi giữa RAM, dung lượng metadata và số lần đọc SSTable.

### 7.2. Đọc theo khoảng trong LSM

SSTable có thứ tự khóa nên có thể quét phạm vi bằng cách định vị block đầu tiên rồi đọc tuần tự các block tiếp theo. Tuy nhiên, dữ liệu có thể nằm trong nhiều SSTable và nhiều phiên bản khóa có thể chồng lấn. Hệ thống cần hợp nhất các luồng đã sắp xếp, chọn phiên bản mới nhất và bỏ các tombstone phù hợp.

Vì vậy, truy vấn theo khoảng trong LSM có thể phải đọc và hợp nhất dữ liệu từ nhiều tệp. Chi phí phụ thuộc chiến lược compaction, số tầng, mức chồng lấn khóa và cache.

## 8. Compaction: hợp nhất các tệp đã sắp xếp

**Compaction** là quá trình nền đọc một hoặc nhiều SSTable, hợp nhất các mục theo thứ tự khóa và ghi ra SSTable mới theo chiến lược của hệ thống. Sau khi tệp mới được công bố an toàn, các tệp đầu vào có thể được thu hồi.

Compaction giúp:

- Giảm số tệp mà đường đọc phải kiểm tra.
- Gộp các phiên bản của cùng một khóa.
- Loại bỏ phiên bản cũ đã bị ghi đè khi không còn cần cho snapshot.
- Loại bỏ tombstone khi chắc chắn không còn dữ liệu cũ cần che.
- Tổ chức dữ liệu vào các tầng có quy tắc về kích thước hoặc phạm vi khóa.

Compaction tiêu tốn CPU, RAM, băng thông lưu trữ và I/O. Nó có thể đọc lại và ghi lại nhiều byte mà ứng dụng chỉ ghi một lần. Nếu tốc độ ghi đầu vào vượt khả năng compaction trong thời gian dài, hệ thống có thể tích tụ nhiều tệp, làm tăng độ trễ đọc hoặc phải giới hạn tốc độ ghi.

### 8.1. Leveled compaction

Trong chiến lược **leveled compaction**, SSTable được tổ chức theo các tầng. Một tầng thường có giới hạn tổng dung lượng; khi vượt ngưỡng, các tệp được chọn để hợp nhất xuống tầng tiếp theo. Ở nhiều thiết kế leveled phổ biến, các tệp trong một tầng từ L1 trở đi có các khoảng khóa không chồng lấn, giúp định vị tệp cần đọc hiệu quả hơn. Tầng L0 thường có thể chứa các tệp chồng lấn do được flush từ nhiều memtable độc lập.

Ưu điểm:

- Số tệp và phạm vi cần kiểm tra cho một khóa có thể được kiểm soát tốt.
- Đọc khóa chính xác thường ổn định hơn khi compaction theo tầng đã hoàn tất.

Đánh đổi:

- Một số dữ liệu có thể được đọc và ghi lại nhiều lần khi di chuyển qua các tầng.
- Write amplification có thể cao.
- Compaction có thể tạo tải I/O đáng kể và gây cạnh tranh với yêu cầu của ứng dụng.

### 8.2. Tiered / size-tiered compaction

Trong chiến lược **tiered** (còn gọi size-tiered trong một số hệ thống), nhiều tệp có kích thước tương tự được gom thành nhóm và hợp nhất khi đạt ngưỡng. Các tệp ở cùng tầng có thể chồng lấn phạm vi khóa.

Ưu điểm:

- Thường giảm số lần ghi lại dữ liệu so với leveled trong một số workload.
- Phù hợp với môi trường ưu tiên thông lượng ghi và có thể chấp nhận nhiều tệp chồng lấn hơn.

Đánh đổi:

- Một khóa có thể cần được kiểm tra ở nhiều tệp hơn.
- Read amplification và không gian tạm thời có thể tăng.
- Compaction lớn có thể tạo đợt I/O đáng kể.

Không có một chiến lược compaction tối ưu cho mọi workload. Hệ thống có thể cung cấp nhiều chính sách, giới hạn tốc độ hoặc điều chỉnh theo tầng.

## 9. Xóa dữ liệu trong LSM: tombstone

SSTable là tệp bất biến nên một thao tác xóa thường không sửa trực tiếp mọi tệp đang chứa khóa. Thay vào đó, hệ thống ghi một **tombstone** (dấu xóa) mới hơn để đánh dấu khóa đã bị xóa.

Khi đọc khóa, hệ thống so sánh phiên bản và tombstone. Nếu tombstone mới nhất, kết quả là khóa không tồn tại, dù một SSTable cũ vẫn còn bản ghi. Trong compaction, tombstone có thể được loại bỏ khi hệ thống bảo đảm không còn phiên bản cũ hoặc snapshot cần nó để trả kết quả đúng.

Việc xóa tombstone quá sớm có thể khiến dữ liệu cũ xuất hiện trở lại nếu một SSTable cũ chưa được hợp nhất hoặc một bản sao cũ được khôi phục. Vì vậy, điều kiện thu hồi tombstone phải xét đến các tầng, snapshot, replica và quy tắc nhất quán của hệ thống.

## 10. Khuếch đại đọc, ghi và không gian

Khi so sánh B+ tree và LSM, cần nhìn vào ba loại khuếch đại:

- **Read amplification**: một truy vấn logic phải đọc bao nhiêu trang, block hoặc tệp vật lý.
- **Write amplification**: một lượng byte ứng dụng ghi gây ra bao nhiêu byte ghi vật lý ở thiết bị lưu trữ.
- **Space amplification**: dữ liệu vật lý chiếm nhiều hơn dữ liệu logic bao nhiêu do phiên bản cũ, metadata, phân mảnh hoặc không gian tạm trong compaction.

Các chỉ số này phụ thuộc workload và cách triển khai. Chúng không phải hằng số cố định của từng cấu trúc.

### 10.1. Read amplification

Trong B+ tree, một lần tra cứu thường đi qua một số tầng nút; nếu các tầng trên được cache, số lần đọc đĩa có thể thấp. Truy vấn phạm vi tiếp tục duyệt các lá theo thứ tự.

Trong LSM, một lần đọc có thể kiểm tra memtable và nhiều SSTable. Bloom filter, chỉ mục thưa và compaction làm giảm số tệp/block cần đọc. Nếu có nhiều tệp chồng lấn, read amplification có thể tăng.

### 10.2. Write amplification

Trong B+ tree, ghi một khóa có thể sửa trang lá và đôi khi sửa các trang cha khi split/merge. Do cập nhật trang có thể là ghi ngẫu nhiên, chi phí phụ thuộc kích thước trang, cache, WAL, cơ chế checkpoint và độ bền.

Trong LSM, dữ liệu được ghi vào WAL, memtable rồi flush thành SSTable; sau đó compaction có thể đọc và ghi lại dữ liệu ở nhiều tầng. Cách ghi tuần tự giúp tăng thông lượng, nhưng compaction làm tổng byte ghi vật lý lớn hơn byte ứng dụng gửi.

### 10.3. Space amplification

B+ tree có thể có khoảng trống trong trang do mức lấp đầy và phân mảnh; trang được cấp phát nhưng chưa sử dụng hết vẫn chiếm dung lượng.

LSM có thể đồng thời giữ nhiều phiên bản của cùng một khóa, tombstone và tệp đầu vào/đầu ra trong lúc compaction. Khi compaction hoàn tất và các snapshot không còn cần dữ liệu cũ, phần dư thừa có thể được thu hồi.

## 11. So sánh B+ tree và LSM

| Tiêu chí | B+ tree | LSM tree |
|---|---|---|
| Mô hình ghi | Cập nhật trang tại chỗ, có WAL và buffer/cache | Ghi WAL, cập nhật memtable, flush SSTable và compaction |
| Đặc tính I/O | Có thể phát sinh ghi trang ngẫu nhiên | Thường ưu tiên ghi tuần tự theo đợt |
| Đọc khóa chính xác | Đi theo các tầng cây đến lá | Kiểm tra memtable và các SSTable có khả năng chứa khóa |
| Đọc theo khoảng | Tốt nhờ lá có thứ tự và liên kết | Có thể cần hợp nhất nhiều luồng SSTable |
| Ghi tải lớn | Chi phí split và ghi trang có thể đáng kể | Thường có thông lượng ghi cao, đổi lại compaction |
| Read amplification | Thường gắn với độ cao cây và lookup phụ | Có thể tăng theo số SSTable và tầng |
| Write amplification | Phụ thuộc cập nhật trang, WAL và split | Phụ thuộc chiến lược compaction và số tầng |
| Không gian tạm | Khoảng trống trang và cấu trúc chỉ mục | Phiên bản cũ, tombstone và tệp compaction |
| Workload thường phù hợp | Đọc nhiều, truy vấn phạm vi và cập nhật trực tiếp | Ghi nhiều, dữ liệu lớn, chấp nhận compaction nền |

Không nên kết luận LSM luôn nhanh hơn khi ghi hoặc B+ tree luôn nhanh hơn khi đọc. Kết quả phụ thuộc tỷ lệ đọc/ghi, kích thước bản ghi, phân bố khóa, độ rộng truy vấn, phần cứng, cache và tham số vận hành.

## 12. Độ bền dữ liệu và khôi phục sau sự cố

Cả B+ tree và LSM đều cần cơ chế bảo đảm cấu trúc lưu trữ có thể phục hồi sau khi tiến trình dừng đột ngột hoặc máy bị mất điện. Một cơ chế phổ biến là **Write-Ahead Logging (WAL)**: ghi mô tả thay đổi vào nhật ký trước khi ghi trang dữ liệu tương ứng vào vị trí chính.

### 12.1. WAL với B+ tree

Trong hệ thống dùng B+ tree, một thao tác cập nhật có thể làm thay đổi trang lá, trang cha hoặc nhiều trang khi split. WAL lưu đủ thông tin để hệ thống có thể redo các thay đổi đã được commit hoặc undo các thay đổi chưa commit theo giao thức phục hồi của hệ quản trị.

Nguyên tắc write-ahead yêu cầu bản ghi log liên quan phải được lưu bền vững trước khi trang dữ liệu bị ghi ra thiết bị theo thứ tự cần thiết. Khi khởi động lại, hệ thống đọc checkpoint và WAL để đưa các trang về trạng thái nhất quán.

### 12.2. WAL với LSM

Trong LSM, WAL ghi các cập nhật trước hoặc cùng lúc với việc cập nhật memtable. Nếu máy dừng trước khi memtable được flush thành SSTable, hệ thống có thể phát lại WAL để khôi phục các cập nhật đã được xác nhận. Sau khi flush hoàn tất và metadata được công bố an toàn, các đoạn WAL cũ có thể được thu hồi theo quy tắc checkpoint.

SSTable bất biến giúp quá trình công bố tệp mới dễ quản lý hơn, nhưng vẫn cần metadata và quy trình đổi phiên bản nguyên tử để tránh tham chiếu đến tệp chưa hoàn chỉnh hoặc xóa tệp vẫn còn được sử dụng.

WAL không tự động có nghĩa mọi lần ghi đều đã bền vững. Hệ thống cần quy định rõ thời điểm flush log, dùng fsync hoặc cơ chế tương đương, nhóm commit (group commit) và mức durability được cam kết với ứng dụng.

## 13. Đồng thời, snapshot và phiên bản dữ liệu

Nhiều truy vấn và cập nhật có thể chạy đồng thời. Hệ thống phải bảo đảm thao tác đọc không nhìn thấy cấu trúc đang được sửa dở và các giao dịch tuân thủ mức cô lập đã cam kết.

Ở B+ tree, hệ thống có thể dùng latch hoặc khóa ngắn hạn để bảo vệ cấu trúc trang trong lúc đọc, ghi hoặc split. Khóa giao dịch (transaction lock) lại phục vụ quy tắc cô lập dữ liệu ở mức giao dịch; hai loại khóa giải quyết những vấn đề khác nhau. Một số triển khai dùng kỹ thuật latch coupling hoặc crabbing để đi xuống cây và giữ các nút cần thiết an toàn trong lúc thay đổi.

Ở LSM, SSTable bất biến thuận lợi cho snapshot vì một truy vấn có thể tiếp tục tham chiếu đến tập tệp và phiên bản metadata ổn định trong suốt thời gian đọc. Memtable và các SSTable có thể chứa nhiều phiên bản của cùng một khóa. Sequence number hoặc timestamp logic giúp xác định phiên bản nào nhìn thấy được trong snapshot.

Một hệ thống có MVCC (Multi-Version Concurrency Control) có thể giữ nhiều phiên bản bản ghi để các giao dịch đọc theo snapshot nhìn thấy trạng thái nhất quán. Compaction chỉ được loại bỏ phiên bản cũ khi không còn snapshot hoặc giao dịch nào cần chúng. Cơ chế cụ thể khác nhau giữa các hệ quản trị và không phải mọi LSM đều triển khai MVCC theo cùng một cách.

### 13.1. Tính nhất quán khi compaction

Compaction thường chạy nền đồng thời với truy vấn và ghi mới. Khi tạo SSTable đầu ra, hệ thống phải bảo đảm:

- Tệp đầu ra hoàn chỉnh và checksum hợp lệ trước khi được công bố.
- Metadata phiên bản mới tham chiếu đúng tập tệp đầu ra.
- Tệp đầu vào chỉ được thu hồi khi không còn reader hoặc snapshot tham chiếu.
- Các phiên bản khóa và tombstone cần thiết vẫn được giữ lại.

Những quy tắc này cho phép reader đang chạy tiếp tục dùng phiên bản cũ trong khi reader mới nhìn thấy tập tệp mới, mà không bị mất dữ liệu hoặc đọc trùng không đúng quy tắc.

## 14. Chọn cấu trúc theo workload

Không có một cấu trúc chỉ mục tối ưu cho mọi ứng dụng. Việc chọn B+ tree hay LSM nên bắt đầu từ đặc điểm truy cập:

| Đặc điểm workload | Cân nhắc |
|---|---|
| Nhiều truy vấn khóa chính xác và cập nhật tại chỗ | B+ tree có thể phù hợp nhờ đường đọc trực tiếp và số tầng ổn định |
| Nhiều truy vấn phạm vi theo thứ tự khóa | B+ tree thường thuận lợi nhờ các lá liên kết |
| Lưu lượng ghi lớn, chấp nhận xử lý nền | LSM có thể tận dụng ghi theo đợt và flush tuần tự |
| Đọc khóa chính xác rất nhạy với độ trễ | Cần đánh giá số SSTable phải kiểm tra, Bloom filter và compaction nếu dùng LSM |
| Dữ liệu được cập nhật thường xuyên trên các khóa rải rác | Cần đo chi phí ghi ngẫu nhiên và write amplification của từng lựa chọn |
| Dữ liệu có nhiều snapshot hoặc phiên bản dài hạn | Cần đánh giá chi phí giữ phiên bản cũ và điều kiện thu hồi |

Một số hệ thống cung cấp cả hai loại cấu trúc cho các mục đích khác nhau. Ví dụ, cơ sở dữ liệu quan hệ thường dùng B+ tree cho chỉ mục bảng, trong khi một số kho khóa-giá trị và hệ thống lưu trữ phân tán dùng thiết kế LSM. Đây là xu hướng phổ biến chứ không phải quy tắc tuyệt đối.

### 14.1. Những gì cần đo khi đánh giá

Để đánh giá thực tế, nên dùng workload đại diện và theo dõi ít nhất:

- Throughput đọc/ghi (operations per second).
- Phân vị độ trễ p50, p95 và p99.
- Số lần đọc trang hoặc block từ thiết bị.
- Tỷ lệ cache hit của buffer pool hoặc page cache; cần phân biệt cache của hệ lưu trữ với cache CPU.
- Số SSTable, số lần Bloom filter kiểm tra, số block đọc và kích thước compaction.
- Byte ứng dụng ghi so với byte thiết bị thực sự ghi.
- Dung lượng dữ liệu sống so với tổng dung lượng tệp đang chiếm chỗ.
- Mức sử dụng CPU, RAM, IOPS và băng thông thiết bị lưu trữ.

Khi đo LSM, cần quan sát compaction debt (khối lượng công việc compaction còn tồn đọng), số tệp ở tầng thấp và các đợt write stall. Khi đo B+ tree, cần quan sát page split, mức lấp đầy trang, cache hit, số lượt lookup phụ và mức độ phân mảnh.

Không nên chỉ dùng một phép benchmark tuần tự hoặc dữ liệu nhỏ nằm hoàn toàn trong RAM để kết luận hiệu năng. Kích thước dữ liệu, phân bố khóa, tỷ lệ đọc/ghi, độ rộng truy vấn, tính đồng thời và trạng thái cache đều ảnh hưởng đến kết quả.

## 15. Ví dụ tổng hợp: lưu trữ sự kiện theo khóa

Giả sử một dịch vụ ghi hàng trăm nghìn sự kiện mỗi giây. Mỗi sự kiện có khóa `event_id`, thời gian và nội dung. Ứng dụng chủ yếu thêm dữ liệu mới, thỉnh thoảng tìm một sự kiện theo ID và quét sự kiện theo khoảng thời gian.

Với LSM, mỗi lần ghi được append vào WAL và cập nhật memtable. Khi memtable đầy, hệ thống flush các sự kiện đã sắp xếp thành SSTable. Bloom filter giúp bỏ qua các SSTable chắc chắn không có `event_id`; chỉ mục thưa định vị block để đọc. Compaction hợp nhất các tệp và tổ chức dữ liệu theo tầng. Cách này có thể phù hợp với thông lượng ghi cao, nhưng cần theo dõi compaction để tránh backlog làm tăng độ trễ.

Với B+ tree, chỉ mục theo `event_id` giữ thứ tự khóa và định vị trực tiếp bản ghi ở lá. Chỉ mục ghép theo `(event_time, event_id)` có thể hỗ trợ quét khoảng thời gian. Tuy nhiên, các lần chèn vào nhiều vị trí khóa có thể làm phát sinh ghi trang và split; hiệu quả phụ thuộc cache, phân bố khóa và thiết kế chỉ mục.

Nếu truy vấn theo thời gian là trọng tâm, có thể cần phân vùng dữ liệu theo thời gian hoặc chọn khóa sắp xếp phù hợp. Nếu truy vấn chủ yếu theo ID ngẫu nhiên, cần đo chi phí lookup. Một quyết định đúng phải dựa vào workload thật thay vì chỉ dựa vào tên cấu trúc.

## 16. Những nhầm lẫn thường gặp

| Nhận định | Cách hiểu chính xác |
|---|---|
| B+ tree chỉ có hai con như cây nhị phân | Mỗi nút B+ tree có thể có nhiều con trỏ; fanout lớn giúp giảm chiều cao cây |
| Mọi bản ghi nằm trong nút trong | Nút trong chủ yếu định tuyến; dữ liệu hoặc con trỏ bản ghi nằm ở lá theo thiết kế B+ tree |
| Chèn B+ tree luôn chỉ sửa một trang | Trang đầy có thể split và cập nhật lan lên các nút cha |
| LSM chỉ là một cây nằm trong RAM | LSM thường phối hợp WAL, memtable và nhiều SSTable trên lưu trữ |
| SSTable được cập nhật tại chỗ | SSTable thường bất biến; thay đổi mới được ghi vào memtable rồi flush thành tệp mới |
| Bloom filter xác nhận chắc chắn khóa tồn tại | Bloom filter chỉ có thể nói “có thể có”; kết quả dương tính cần kiểm tra dữ liệu |
| Xóa trong LSM lập tức xóa mọi bản sao | Hệ thống thường ghi tombstone rồi loại bỏ dữ liệu cũ trong compaction khi an toàn |
| Ghi tuần tự nghĩa là không có write amplification | Compaction có thể đọc và ghi lại dữ liệu nhiều lần |
| Leveled compaction luôn tốt hơn tiered | Leveled thường cải thiện khả năng đọc nhưng có thể tăng ghi lại; tiered thường giảm ghi lại nhưng có thể tăng số tệp cần đọc |
| Chỉ cần benchmark throughput | Cần xem cả latency percentile, amplification, dung lượng, compaction và độ bền |

## 17. Tự kiểm tra

1. B+ tree khác cây tìm kiếm nhị phân ở fanout và cách tổ chức nút lá như thế nào?
2. Vì sao các nút lá của B+ tree thường được liên kết với nhau?
3. Điều gì xảy ra khi một trang lá đầy trong lúc chèn khóa?
4. WAL, memtable và SSTable có vai trò khác nhau như thế nào trong LSM?
5. Vì sao LSM cần compaction?
6. Bloom filter có thể tạo false positive hay false negative? Điều đó ảnh hưởng đến đường đọc ra sao?
7. Tombstone giúp biểu diễn thao tác xóa như thế nào?
8. Read amplification, write amplification và space amplification mô tả ba chi phí nào?
9. Leveled compaction và tiered compaction đánh đổi điều gì?
10. Những chỉ số nào cần theo dõi khi đánh giá LSM dưới tải ghi lớn?

**Gợi ý trả lời:** B+ tree có nhiều nhánh trên mỗi nút và lưu dữ liệu ở lá; liên kết lá hỗ trợ quét phạm vi; trang đầy dẫn đến split và có thể cập nhật nút cha; WAL phục hồi, memtable giữ cập nhật mới trong RAM, SSTable lưu các mục đã sắp xếp bất biến; compaction giảm số tệp và hợp nhất phiên bản; Bloom filter có false positive nhưng không false negative nếu dùng đúng; tombstone đánh dấu xóa để che bản ghi cũ; ba amplification lần lượt là chi phí đọc, ghi và dung lượng vật lý; leveled giảm phạm vi đọc nhưng có thể ghi lại nhiều, tiered thường giảm ghi lại nhưng tăng số tệp chồng lấn; cần đo throughput, p95/p99, compaction backlog, SSTable, I/O và byte ghi vật lý.

## 18. Kết luận

B+ tree và LSM là hai cách tổ chức chỉ mục và dữ liệu lưu trữ với những đặc tính khác nhau. B+ tree duy trì cây cân bằng nhiều nhánh, hỗ trợ tra cứu và quét phạm vi bằng các trang lá có thứ tự. LSM gom cập nhật vào WAL và memtable, flush thành SSTable bất biến rồi dùng compaction để hợp nhất các phiên bản. B+ tree thường tạo đường đọc trực tiếp và có thể phát sinh ghi trang ngẫu nhiên; LSM tận dụng ghi theo đợt nhưng phải quản lý read amplification, write amplification và compaction. Hiểu cấu trúc, đường đọc/ghi và workload giúp chọn giải pháp phù hợp cũng như chẩn đoán hiệu năng của hệ thống lưu trữ.
