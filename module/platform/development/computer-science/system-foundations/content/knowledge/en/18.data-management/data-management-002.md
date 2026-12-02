# Trang dữ liệu, bản ghi, bộ đệm và đường đi của thao tác đọc, ghi

## 1. Vì sao hệ quản trị dữ liệu cần trang và bộ đệm?

Một câu lệnh truy vấn thường diễn đạt dữ liệu theo bảng, hàng và cột. Tuy nhiên, thiết bị lưu trữ không đọc một hàng SQL theo cách ứng dụng nhìn thấy. SSD và ổ đĩa trao đổi dữ liệu theo đơn vị khối; hệ điều hành và hệ quản trị cơ sở dữ liệu (DBMS) tổ chức các khối đó thành những cấu trúc phù hợp để tìm kiếm, cập nhật và bảo vệ dữ liệu.

DBMS thường dùng **trang dữ liệu (page)** làm đơn vị quản lý và trao đổi dữ liệu với tầng lưu trữ. Một trang có thể chứa nhiều **bản ghi (record)**, siêu dữ liệu của trang và cấu trúc giúp tìm vị trí từng bản ghi. Khi cần đọc hoặc sửa dữ liệu, DBMS nạp trang vào vùng nhớ đệm, thao tác trên bản sao trong RAM rồi quyết định khi nào ghi trang đã thay đổi trở lại thiết bị.

Có thể hình dung đường đi cơ bản:

    Ứng dụng / câu lệnh SQL
              |
              v
       Bộ thực thi truy vấn
              |
              v
       Bộ quản lý lưu trữ
              |
              v
       Buffer pool trong RAM
              |
              | cache miss / ghi trang
              v
       Tệp dữ liệu và tầng lưu trữ
              |
              v
       Hệ điều hành / thiết bị lưu trữ

Trang, bản ghi và bộ đệm là ba khái niệm bổ trợ nhau:

- Trang là đơn vị tổ chức và truyền dữ liệu giữa bộ nhớ và lưu trữ.
- Bản ghi là đơn vị biểu diễn một thực thể hoặc một hàng dữ liệu trong trang.
- Bộ đệm giữ các trang đang được sử dụng trong RAM để giảm số lần truy cập thiết bị.

Bài học này giải thích cấu trúc trang, cách bản ghi được đặt trong trang, cách buffer pool phục vụ đọc và ghi, cũng như vai trò của nhật ký ghi trước (WAL) trong việc bảo đảm độ bền của giao dịch.

## 2. Trang dữ liệu: đơn vị tổ chức lưu trữ

### 2.1. Trang là gì?

**Trang dữ liệu** là một vùng dữ liệu có kích thước xác định do DBMS sử dụng làm đơn vị quản lý lưu trữ. Kích thước trang phụ thuộc hệ quản trị và cấu hình; các hệ thống có thể dùng những kích thước như 4 KiB, 8 KiB, 16 KiB hoặc giá trị khác. Không nên giả định mọi DBMS đều dùng cùng một kích thước.

Một tệp dữ liệu có thể được chia thành các trang được đánh số. DBMS dùng định danh trang (page ID) hoặc cặp thông tin như tệp và số trang để tìm đúng trang. Nếu trang có kích thước cố định, vị trí tương đối của trang trong tệp có thể được tính từ số trang và kích thước trang, nhưng cách ánh xạ thực tế còn phụ thuộc định dạng tệp và kiến trúc lưu trữ.

Ví dụ, một bảng có hàng triệu bản ghi có thể được lưu trong nhiều trang. Khi truy vấn cần một số hàng, DBMS chỉ cần nạp các trang có liên quan thay vì đọc toàn bộ bảng vào RAM.

### 2.2. Vì sao dùng trang thay vì đọc từng bản ghi?

Trang tạo ra một đơn vị làm việc hiệu quả cho nhiều tầng:

- Thiết bị lưu trữ và hệ điều hành thường xử lý dữ liệu theo khối hoặc vùng dữ liệu; đọc theo trang giúp gom nhiều bản ghi vào một lần truy cập.
- DBMS có thể quản lý bộ nhớ đệm, khóa và trạng thái bẩn ở cấp trang.
- Các cấu trúc chỉ mục như B-tree có thể tổ chức nút thành trang, giúp tìm kiếm qua một số ít lần đọc trang.
- Việc ghi một trang đã thay đổi có thể được lên lịch và phối hợp với nhật ký giao dịch.

Đọc cả trang có thể mang theo một số bản ghi chưa cần dùng ngay. Đó là đánh đổi giữa chi phí truy cập thiết bị và lượng dữ liệu thực sự cần thiết. Nếu truy vấn đọc tuần tự nhiều hàng, việc đọc trước (read-ahead) có thể hữu ích; nếu truy vấn chỉ cần một bản ghi ngẫu nhiên, nạp cả trang vẫn có thể là chi phí chấp nhận được.

### 2.3. Cấu trúc khái quát của một trang

Nhiều DBMS dùng cấu trúc trang dạng slotted page để quản lý bản ghi có độ dài khác nhau. Một trang kiểu này thường có:

- **Page header:** thông tin như định danh trang, loại trang, trạng thái, vị trí vùng trống và một số siêu dữ liệu quản lý.
- **Slot directory:** danh sách mục chỉ tới vị trí hoặc mô tả của từng bản ghi trong trang.
- **Record area:** vùng chứa nội dung bản ghi.
- **Free space:** vùng chưa sử dụng, dành cho bản ghi mới hoặc thay đổi kích thước bản ghi.

Sơ đồ đơn giản, không thể hiện tỷ lệ thực:

    +------------------------------------+
    | Page header                        |
    +------------------------------------+
    | Slot 1 | Slot 2 | Slot 3 | ...      |
    | (offset / metadata của bản ghi)    |
    +------------------------------------+
    |                                    |
    |          Vùng trống                |
    |                                    |
    +------------------------------------+
    | Record C                           |
    +------------------------------------+
    | Record B                           |
    +------------------------------------+
    | Record A                           |
    +------------------------------------+

Slot directory cho phép DBMS di chuyển bản ghi trong vùng dữ liệu khi cần tổ chức lại trang mà không nhất thiết phải thay đổi mọi tham chiếu logic tới slot. Cách bố trí cụ thể khác nhau giữa các DBMS; sơ đồ chỉ mô tả một mẫu phổ biến.

Khi bản ghi bị xóa hoặc cập nhật, DBMS có thể đánh dấu slot không còn hợp lệ, để lại vùng trống hoặc tái tổ chức trang. Vì vậy, kích thước vùng trống và số slot không luôn phản ánh trực tiếp số hàng đang nhìn thấy trong kết quả truy vấn.

### 2.4. Định danh trang và vị trí bản ghi

DBMS cần định vị trang và bản ghi. Một định danh vật lý có thể bao gồm:

- Định danh tệp hoặc quan hệ.
- Số trang trong tệp.
- Slot của bản ghi bên trong trang.

Tổ hợp tệp, trang và slot thường được gọi là định danh hàng vật lý hoặc RID trong một số hệ thống. Khóa chính lại là định danh logic do lược đồ dữ liệu quy định. Hai loại định danh có mục đích khác nhau: khóa chính biểu diễn danh tính nghiệp vụ của hàng, còn RID giúp DBMS tìm vị trí vật lý hiện tại của hàng.

Sau khi dồn trang, di chuyển bản ghi hoặc tái tổ chức bảng, vị trí vật lý có thể thay đổi. Ứng dụng nên dựa vào khóa và giao diện truy vấn được DBMS cung cấp, không tự lưu địa chỉ vật lý của bản ghi như một định danh lâu dài.

## 3. Bản ghi: cách một hàng được biểu diễn

### 3.1. Bản ghi và trường dữ liệu

**Bản ghi (record)** là đơn vị dữ liệu biểu diễn một hàng hoặc một mục trong cấu trúc lưu trữ. Bản ghi thường gồm các trường (field), tương ứng với các thuộc tính như mã khách hàng, tên, ngày tạo hoặc số dư.

Ví dụ, một bảng tài khoản có thể chứa hàng:

| account_id | owner | balance | active |
|---|---|---:|---|
| 1042 | An | 2500000 | true |

Trong lưu trữ, hàng không nhất thiết được giữ dưới dạng văn bản có dấu phân cách. DBMS có thể dùng biểu diễn nhị phân với kiểu dữ liệu, độ dài, bit trạng thái và siêu dữ liệu. Một giá trị số nguyên có thể được lưu dưới dạng một số byte; chuỗi có thể kèm độ dài; giá trị NULL cần được phân biệt với chuỗi rỗng hoặc số 0.

### 3.2. Bản ghi độ dài cố định và biến đổi

**Bản ghi độ dài cố định** có các trường với kích thước đã biết. Việc tính vị trí trường có thể đơn giản hơn, nhưng có thể lãng phí không gian nếu trường thường chứa giá trị ngắn.

**Bản ghi độ dài biến đổi** cho phép trường như chuỗi hoặc dữ liệu nhị phân có kích thước thay đổi. DBMS cần lưu thông tin độ dài hoặc offset để tìm trường. Trang dạng slotted page hỗ trợ việc đặt các bản ghi có kích thước khác nhau trong cùng trang.

Một số DBMS lưu giá trị lớn ngoài trang chính (overflow hoặc large object storage) rồi giữ tham chiếu trong bản ghi. Cách này giúp trang chính không phải chứa toàn bộ nội dung lớn, nhưng truy vấn cần lấy trường đó có thể phát sinh thêm lần đọc.

### 3.3. NULL, padding và siêu dữ liệu

Một bản ghi có thể chứa bitmap NULL để đánh dấu trường nào không có giá trị. NULL không đồng nghĩa với 0, false hoặc chuỗi rỗng; nó thể hiện trạng thái thiếu hoặc không xác định theo ngữ nghĩa của DBMS và SQL.

DBMS cũng có thể dùng padding để căn chỉnh dữ liệu, cờ trạng thái hàng, phiên bản bản ghi hoặc thông tin phục vụ MVCC. Các chi tiết này ảnh hưởng đến kích thước hàng và số bản ghi có thể chứa trong một trang.

### 3.4. Hàng logic và bản ghi vật lý

Một hàng mà ứng dụng nhìn thấy có thể được biểu diễn qua nhiều thành phần vật lý: phần dữ liệu chính, trường lớn nằm ngoài trang, chỉ mục tham chiếu tới hàng và thông tin phiên bản. Ngược lại, một trang có thể chứa nhiều hàng.

Vì thế, số hàng trong kết quả SQL không cho biết chính xác số trang phải đọc. Một truy vấn có thể đọc trang chỉ mục, trang dữ liệu và trang chứa giá trị lớn; bộ đệm có thể đã giữ sẵn một số trang trong RAM nên không cần truy cập thiết bị cho mọi lần đọc.

## 4. Buffer pool: bộ đệm trang trong bộ nhớ

### 4.1. Buffer pool là gì?

**Buffer pool** là vùng RAM do DBMS quản lý để giữ các trang dữ liệu và trang chỉ mục đang được sử dụng. Khi bộ thực thi cần một trang, bộ quản lý lưu trữ tìm trang trong buffer pool. Nếu trang đã có sẵn, DBMS có thể dùng ngay bản sao trong RAM; nếu chưa có, DBMS phải đọc trang từ tầng lưu trữ vào một frame trong buffer pool.

Một **buffer frame** là chỗ chứa một trang trong bộ đệm. DBMS thường duy trì cấu trúc tra cứu để ánh xạ page ID sang frame tương ứng. Khi không còn frame trống, DBMS cần chọn trang có thể thay thế để nạp trang khác.

Buffer pool giúp giảm độ trễ vì truy cập RAM thường nhanh hơn truy cập SSD hoặc ổ đĩa. Nó cũng cho phép nhiều truy vấn dùng chung các trang nóng như trang gốc của chỉ mục hoặc trang chứa dữ liệu thường xuyên được truy cập.

### 4.2. Cache hit và cache miss

- **Buffer hit:** trang cần dùng đã có trong buffer pool. DBMS tránh được lần đọc từ tầng lưu trữ.
- **Buffer miss:** trang chưa có trong buffer pool. DBMS cần chọn frame, đọc trang vào bộ đệm và cập nhật cấu trúc quản lý.
- **Dirty page:** trang trong buffer pool đã bị sửa đổi so với bản lưu trên thiết bị.
- **Clean page:** trang trong bộ đệm chưa có thay đổi cần ghi lại.

Tỷ lệ hit cao thường có lợi, nhưng không phải chỉ số duy nhất để đánh giá hiệu năng. Một workload quét bảng lớn có thể làm giảm hit ratio; một truy vấn vẫn có thể nhanh nếu dữ liệu được đọc tuần tự hiệu quả. Cần xem cả độ trễ, số lần đọc vật lý, kích thước dữ liệu, loại truy vấn và mức cạnh tranh.

### 4.3. Pin count, latch và quản lý frame

Khi một truy vấn đang sử dụng frame, DBMS cần tránh việc bộ thay thế thu hồi frame đó. Một cơ chế phổ biến là **pin count**: tiến trình tăng bộ đếm khi bắt đầu sử dụng trang và giảm bộ đếm khi hoàn tất. Trang đang được pin không được chọn để thay thế theo quy tắc thông thường.

DBMS còn dùng **latch** hoặc khóa ngắn hạn để bảo vệ cấu trúc trong bộ nhớ, ví dụ slot directory hoặc danh sách frame, khỏi bị nhiều luồng sửa đồng thời. Latch thường bảo vệ tính nhất quán cấu trúc ở thời gian ngắn.

Không nên nhầm latch với **transaction lock**. Transaction lock thường quản lý xung đột logic giữa các giao dịch trên hàng, trang hoặc đối tượng dữ liệu; nó có thể được giữ lâu hơn và tham gia vào cơ chế cô lập giao dịch. Latch bảo vệ cấu trúc bộ nhớ trong khi thao tác diễn ra. Một hệ thống có thể cần cả hai loại.

### 4.4. Chính sách thay thế trang

Khi buffer pool đầy, DBMS chọn frame để giải phóng. Một số chính sách hoặc chiến lược thường gặp:

- **LRU (Least Recently Used):** ưu tiên thay thế trang ít được sử dụng gần đây.
- **Clock / Second Chance:** dùng bit tham chiếu và vòng quét để xấp xỉ LRU với chi phí thấp.
- **Phân vùng hoặc nhiều danh sách:** tách vùng cho các nhóm workload hoặc dùng thông tin tần suất, tuổi trang và trạng thái truy cập.

LRU thuần có thể không phù hợp với truy vấn quét bảng lớn: một lượt quét có thể đẩy các trang nóng ra khỏi bộ đệm. DBMS có thể dùng chiến lược chống ô nhiễm cache hoặc phân vùng buffer để hạn chế hiện tượng đó.

### 4.5. Trang bẩn và ghi nền

Khi truy vấn cập nhật bản ghi, trang tương ứng trong buffer pool trở thành dirty page. DBMS không nhất thiết ghi ngay trang đó xuống thiết bị. Một tiến trình nền có thể ghi trang bẩn theo lô, trong checkpoint hoặc khi cần giải phóng frame.

Việc trì hoãn ghi giúp gom nhiều thay đổi, giảm số lần ghi nhỏ và cho phép giao dịch tiếp tục nhanh hơn. Nhưng DBMS phải có cơ chế phục hồi để bảo đảm một thay đổi đã được xác nhận commit không bị mất khi mất điện hoặc tiến trình bị dừng đột ngột.

## 5. Đường đi của thao tác đọc

Một truy vấn đọc có thể dùng chỉ mục hoặc quét bảng. Dù kế hoạch thực thi khác nhau, dữ liệu cuối cùng thường được lấy từ các trang qua buffer pool.

### 5.1. Đọc bằng chỉ mục

Giả sử bảng tài khoản có chỉ mục B-tree trên account_id và ứng dụng thực hiện:

    SELECT owner, balance
    FROM accounts
    WHERE account_id = 1042;

Một đường đi điển hình:

1. Bộ tối ưu hóa chọn kế hoạch dùng chỉ mục nếu chi phí ước tính phù hợp.
2. Bộ thực thi yêu cầu trang gốc của B-tree.
3. Buffer manager tìm page ID trong buffer pool. Nếu hit, trang được dùng ngay; nếu miss, trang được đọc vào frame.
4. DBMS đi qua các trang nhánh cho tới trang lá chứa khóa 1042 hoặc vùng khóa phù hợp.
5. Trang lá cung cấp tham chiếu tới hàng hoặc chứa dữ liệu hàng tùy kiểu chỉ mục.
6. Nếu cần trang dữ liệu riêng, DBMS yêu cầu trang đó qua buffer manager.
7. DBMS kiểm tra phiên bản hàng phù hợp với snapshot của giao dịch, lấy các cột owner và balance rồi trả kết quả.

Sơ đồ khái quát:

    Truy vấn theo account_id
              |
              v
        Trang gốc B-tree
              |
              v
        Trang nhánh
              |
              v
        Trang lá / RID
              |
              v
        Trang dữ liệu
              |
              v
       Kiểm tra phiên bản
              |
              v
          Kết quả hàng

Một chỉ mục có thể là covering index nếu chứa đủ cột cần thiết cho truy vấn, giúp tránh đọc trang dữ liệu riêng trong một số trường hợp. Tuy nhiên, điều này phụ thuộc cấu trúc chỉ mục và điều kiện truy vấn.

### 5.2. Đọc tuần tự hoặc quét bảng

Nếu truy vấn cần phần lớn hàng trong bảng, DBMS có thể chọn quét tuần tự. Bộ quản lý lưu trữ đọc lần lượt các trang của vùng dữ liệu, thường tận dụng read-ahead để yêu cầu các trang tiếp theo trước khi truy vấn cần đến.

Quét tuần tự có thể hiệu quả hơn việc tra chỉ mục rồi nhảy tới nhiều trang rời rạc. Kế hoạch tối ưu phụ thuộc số hàng cần đọc, mức phân tán dữ liệu, độ chọn lọc của điều kiện và chi phí I/O ước tính.

### 5.3. Cache hit và cache miss trong một lần đọc

Giả sử trang lá của B-tree đã có trong buffer pool nhưng trang dữ liệu chưa có:

- Lần tìm trang lá là buffer hit.
- Lần lấy trang dữ liệu là buffer miss.
- DBMS yêu cầu đọc trang dữ liệu từ tầng lưu trữ, nạp vào frame rồi trả tham chiếu cho bộ thực thi.
- Lần truy vấn sau truy cập cùng trang có thể trở thành hit nếu trang vẫn còn trong buffer pool.

Một buffer miss không luôn đồng nghĩa thiết bị vật lý phải đọc dữ liệu. Hệ điều hành có thể giữ dữ liệu trong page cache, hoặc thiết bị có cache riêng. Từ góc nhìn DBMS, nó vẫn cần yêu cầu đọc vào buffer pool, nhưng tầng dưới có thể phục vụ nhanh hơn một lần đọc thiết bị thực sự.

## 6. Đường đi của thao tác ghi

Thao tác ghi phức tạp hơn đọc vì DBMS phải duy trì tính nhất quán, xử lý đồng thời và bảo đảm độ bền khi giao dịch commit.

Xét câu lệnh:

    UPDATE accounts
    SET balance = balance - 500000
    WHERE account_id = 1042;

Một đường đi khái quát:

1. DBMS xác định trang chỉ mục và trang dữ liệu cần truy cập.
2. Các trang được tìm hoặc nạp vào buffer pool.
3. DBMS kiểm tra quyền, điều kiện, xung đột khóa và phiên bản dữ liệu phù hợp.
4. Bộ thực thi tính giá trị mới và cập nhật bản ghi trong trang ở buffer pool.
5. Trang được đánh dấu dirty; thay đổi chưa nhất thiết được ghi ngay vào tệp dữ liệu.
6. DBMS ghi thông tin cần thiết vào write-ahead log (WAL).
7. Khi giao dịch commit, DBMS bảo đảm bản ghi log cần thiết, gồm thông tin commit, đã được ghi bền vững theo cấu hình trước khi xác nhận thành công.
8. Trang dữ liệu có thể được ghi xuống thiết bị sau đó, chẳng hạn trong tiến trình ghi nền hoặc checkpoint.

### 6.1. Write-ahead logging (WAL)

**WAL** là cơ chế ghi nhật ký trước khi ghi trang dữ liệu tương ứng. Nguyên tắc cơ bản là thông tin log cần thiết để phục hồi một thay đổi phải được lưu bền vững trước khi trang dữ liệu chứa thay đổi đó được phép ghi xuống nơi lưu trữ bền vững.

Nhật ký có thể chứa thông tin đủ để redo thay đổi, undo thay đổi hoặc kết hợp cả hai, tùy kiến trúc DBMS. Log thường được ghi tuần tự vào vùng lưu trữ dành cho nhật ký, giúp giảm chi phí so với việc ghi ngẫu nhiên nhiều trang dữ liệu.

Sơ đồ:

    Giao dịch cập nhật hàng
              |
              v
      Sửa trang trong RAM
              |
              +----------------------+
              |                      |
              v                      v
       Tạo WAL record          Trang trở thành dirty
              |
              v
       Ghi / flush WAL
              |
              v
      Ghi nhận COMMIT bền vững
              |
              v
       Trả kết quả thành công
                                     |
                                     v
                             Ghi trang dữ liệu
                              sau đó / checkpoint

Sơ đồ mô tả nguyên tắc phổ biến. Chi tiết commit, nhóm flush, loại log record và thứ tự ghi cụ thể phụ thuộc DBMS, chế độ đồng bộ và cấu hình lưu trữ.

### 6.2. Vì sao WAL quan trọng?

Giả sử giao dịch đã được xác nhận thành công nhưng trang dữ liệu còn nằm trong RAM. Nếu máy bị mất điện, nội dung trang bẩn có thể biến mất. Khi khởi động lại, DBMS đọc WAL để xác định giao dịch nào đã commit và áp dụng lại các thay đổi cần thiết.

Nếu trang dữ liệu được ghi xuống trước khi log tương ứng bền vững, hệ thống có thể rơi vào trạng thái dữ liệu đã thay đổi nhưng không có đủ thông tin nhật ký để phục hồi nhất quán. Quy tắc WAL ngăn thứ tự nguy hiểm này.

### 6.3. Commit, group commit và độ bền

Khi giao dịch commit, DBMS thường cần flush log tới vị trí log sequence number (LSN) liên quan trước khi trả xác nhận thành công, theo mức bảo đảm được cấu hình. Một số hệ thống hỗ trợ **group commit**: gom nhiều giao dịch vào cùng một lần flush để giảm số lần đồng bộ thiết bị.

Độ bền thực tế còn phụ thuộc tầng lưu trữ có thực sự bảo đảm dữ liệu đã được ghi bền vững hay không. DBMS có thể dùng fsync, FUA hoặc lệnh flush tương đương qua hệ điều hành và thiết bị. Bộ điều khiển lưu trữ có cache không được bảo vệ khi mất điện có thể làm suy yếu giả định bền vững nếu báo hoàn tất trước khi dữ liệu được bảo vệ an toàn.

Vì vậy, cấu hình durability cần phù hợp với đặc tính thiết bị, bộ điều khiển, hệ thống tệp và chính sách sao lưu.

### 6.4. Checkpoint và ghi trang bẩn

**Checkpoint** là quá trình DBMS ghi nhận một mốc phục hồi và thường phối hợp ghi các trang bẩn xuống lưu trữ để giới hạn lượng công việc phải xử lý khi khôi phục. Checkpoint không nhất thiết ghi mọi trang trong một khoảnh khắc; nhiều hệ thống thực hiện theo từng đợt để giảm ảnh hưởng đến truy vấn đang chạy.

Các tiến trình background writer hoặc page cleaner có thể ghi trang bẩn trước khi checkpoint. DBMS cần theo dõi LSN của trang và WAL để bảo đảm quy tắc ghi trước vẫn được giữ.

## 7. Đồng thời: nhiều giao dịch dùng chung trang

Nhiều giao dịch có thể đọc hoặc sửa cùng một trang. DBMS phải bảo vệ cấu trúc trang khỏi bị hỏng và bảo đảm các giao dịch nhìn thấy dữ liệu theo mức cô lập đã chọn.

### 7.1. Latch bảo vệ cấu trúc trang

Khi một luồng tìm slot hoặc sửa nội dung trang trong buffer pool, DBMS có thể dùng latch để ngăn luồng khác đồng thời sửa cấu trúc theo cách gây hỏng dữ liệu. Latch thường được giữ trong khoảng ngắn quanh thao tác trên cấu trúc bộ nhớ.

### 7.2. Transaction lock bảo vệ xung đột dữ liệu

Transaction lock điều phối xung đột logic giữa giao dịch. Ví dụ, hai giao dịch cùng cập nhật số dư một tài khoản có thể cần khóa hàng hoặc khóa phạm vi để tránh mất cập nhật hoặc vi phạm ràng buộc. Chính sách khóa phụ thuộc mô hình cô lập và DBMS.

Một giao dịch có thể giữ khóa logic trong thời gian dài hơn latch. Vì vậy, không nên dùng hai thuật ngữ thay thế cho nhau.

### 7.3. MVCC và phiên bản bản ghi

Một số DBMS dùng **Multi-Version Concurrency Control (MVCC)** để giữ nhiều phiên bản của một hàng. Giao dịch đọc có thể thấy phiên bản phù hợp với snapshot của nó trong khi giao dịch khác đang tạo phiên bản mới.

MVCC giảm một số xung đột đọc/ghi, nhưng DBMS cần quản lý phiên bản cũ, thời điểm có thể thu hồi và không gian lưu trữ liên quan. Tùy DBMS, thông tin phiên bản có thể nằm trong trang dữ liệu, vùng undo hoặc cấu trúc riêng.

## 8. Buffer pool và cache của hệ điều hành

DBMS chạy trên hệ điều hành, nên dữ liệu có thể đi qua nhiều tầng bộ đệm:

1. Buffer pool của DBMS giữ trang theo định dạng nội bộ.
2. Page cache của hệ điều hành có thể giữ các trang của tệp.
3. Thiết bị lưu trữ có thể có cache nội bộ.

Nếu DBMS dùng I/O đệm thông thường, cùng dữ liệu có thể được giữ trong buffer pool và page cache, tạo ra nhiều bản sao trong RAM. Một số DBMS hỗ trợ direct I/O hoặc cơ chế khác để kiểm soát việc dùng page cache; lựa chọn này phụ thuộc nền tảng và yêu cầu đồng bộ.

Hai tầng cache có chính sách và mục tiêu khác nhau. DBMS hiểu page ID, trạng thái giao dịch, dirty page và WAL; hệ điều hành quản lý cache tệp và bộ nhớ ở cấp hệ thống. Tối ưu một tầng mà không hiểu tầng kia có thể dẫn đến dùng RAM không hiệu quả hoặc độ trễ khó giải thích.

Cũng cần phân biệt buffer pool với CPU cache. CPU cache giữ các dòng cache chứa dữ liệu và lệnh mà CPU truy cập gần đây; buffer pool giữ các trang dữ liệu DBMS ở cấp phần mềm. Chúng hoạt động ở các tầng khác nhau và có đơn vị quản lý khác nhau.

## 9. Các yếu tố ảnh hưởng hiệu năng đọc và ghi

| Yếu tố | Ảnh hưởng | Dấu hiệu cần xem xét |
|---|---|---|
| Kích thước trang | Trang lớn chứa nhiều dữ liệu hơn nhưng có thể đọc dư nhiều byte | Số trang đọc, độ chọn lọc truy vấn, lượng dữ liệu mỗi hàng |
| Buffer hit ratio | Hit nhiều thường giảm I/O từ DBMS xuống tầng lưu trữ | Buffer hit/miss, working set, áp lực RAM |
| Chỉ mục | Giảm số trang phải tìm khi điều kiện chọn lọc phù hợp | Kế hoạch truy vấn, số lần đọc trang chỉ mục và trang dữ liệu |
| Quét tuần tự | Có thể hiệu quả khi cần phần lớn bảng | Read-ahead, thông lượng, số trang được quét |
| Dirty page và WAL | Ghi log đồng bộ có thể tạo độ trễ commit; ghi trang nền ảnh hưởng I/O | WAL flush latency, checkpoint, tốc độ ghi nền |
| Cạnh tranh latch/lock | Nhiều luồng cùng dùng một trang hoặc hàng có thể phải chờ | Thời gian chờ latch, lock wait, deadlock |
| Tầng lưu trữ | Độ trễ và khả năng flush ảnh hưởng cả đọc lẫn durability | IOPS, throughput, latency, hàng đợi thiết bị |

Một buffer hit ratio cao không tự động chứng minh truy vấn tối ưu. Nếu truy vấn quét quá nhiều trang trong RAM, CPU vẫn có thể tiêu tốn đáng kể. Ngược lại, một truy vấn có một số buffer miss nhưng đọc tuần tự trên SSD nhanh vẫn có thể đáp ứng tốt.

Khi điều tra vấn đề, nên kết hợp số trang được yêu cầu, số lần đọc vật lý, thời gian chờ I/O, độ trễ WAL, số lần latch/lock wait và kế hoạch truy vấn. Không nên tối ưu chỉ dựa trên một chỉ số riêng lẻ.

## 10. Những nhầm lẫn thường gặp

**“Một hàng dữ liệu chính là một trang.”** Thông thường một trang chứa nhiều bản ghi; một bản ghi lớn cũng có thể tham chiếu tới dữ liệu nằm ở trang khác.

**“Đọc một bản ghi chỉ cần đọc đúng số byte của bản ghi.”** DBMS thường nạp cả trang chứa bản ghi vào buffer pool. Truy vấn còn có thể phải đọc trang chỉ mục hoặc trang chứa dữ liệu ngoài trang.

**“Buffer pool và page cache là một.”** Buffer pool do DBMS quản lý theo trang nội bộ; page cache do hệ điều hành quản lý theo tệp và trang bộ nhớ. Chúng có thể cùng tồn tại.

**“Sửa trang trong RAM nghĩa là dữ liệu đã được lưu bền vững.”** Chưa chắc. Trang có thể vẫn là dirty page trong buffer pool. DBMS cần WAL và quy trình flush phù hợp để bảo vệ giao dịch đã commit.

**“Commit thành công có nghĩa mọi trang dữ liệu đã được ghi ngay.”** Nhiều DBMS chỉ cần log liên quan được lưu bền vững theo cấu hình; trang dữ liệu có thể được ghi sau. WAL giúp phục hồi thay đổi khi xảy ra sự cố.

**“WAL và bản sao lưu có thể thay thế nhau.”** WAL phục vụ phục hồi giao dịch và khôi phục tới mốc phù hợp; bản sao lưu cung cấp bản dữ liệu để khôi phục khi tệp bị mất hoặc hỏng. Hệ thống bền vững thường cần cả hai.

**“Latch và transaction lock là cùng một thứ.”** Latch bảo vệ cấu trúc bộ nhớ trong thời gian ngắn; transaction lock điều phối xung đột logic giữa giao dịch.

## 11. Kết nối với nền tảng hệ thống máy tính

Đường đi của dữ liệu trong DBMS cho thấy nhiều kiến thức nền tảng phối hợp:

- **Biểu diễn nhị phân:** trường dữ liệu, độ dài, bit NULL và siêu dữ liệu được lưu dưới dạng byte.
- **CPU và bộ nhớ:** CPU xử lý bản ghi trong RAM; cache CPU và buffer pool giảm các loại độ trễ ở các tầng khác nhau.
- **Hệ điều hành:** DBMS dùng tệp, system call, bộ nhớ ảo, I/O và cơ chế đồng bộ của hệ điều hành.
- **Lưu trữ:** trang dữ liệu và WAL được ghi xuống thiết bị qua hệ thống tệp hoặc giao diện lưu trữ.
- **Mạng:** truy vấn từ ứng dụng từ xa đi qua socket và giao thức trước khi DBMS thực hiện thao tác lưu trữ.
- **Đồng bộ và hệ phân tán:** nhiều giao dịch, nhiều tiến trình hoặc nhiều nút cần phối hợp trạng thái, khóa, log và phục hồi.
- **Ảo hóa và container:** giới hạn RAM, I/O và CPU của môi trường chạy có thể tác động tới kích thước buffer pool và độ trễ flush.

Khi một truy vấn chậm, hãy lần theo đường đi: kế hoạch có chọn đúng chỉ mục không; trang đã nằm trong buffer pool chưa; có phải chờ đọc thiết bị không; có tranh chấp latch hoặc lock không; thao tác ghi có chờ WAL flush hay checkpoint không? Khi một giao dịch bị mất sau sự cố, hãy kiểm tra mối quan hệ giữa log đã bền vững, trang dữ liệu và quy trình recovery.

Hiểu trang, bản ghi và bộ đệm giúp kết nối câu lệnh SQL ở mức logic với các thao tác RAM, I/O và lưu trữ thực tế, từ đó giải thích được cả hiệu năng lẫn độ tin cậy của hệ quản trị dữ liệu.

