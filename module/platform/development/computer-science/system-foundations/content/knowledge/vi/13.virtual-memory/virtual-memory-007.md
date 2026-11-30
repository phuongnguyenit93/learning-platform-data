# Nạp trang theo nhu cầu, phân trang trước và trang dùng chung

Không phải mọi byte của một chương trình đều cần nằm trong RAM ngay khi tiến trình bắt đầu chạy. Một ứng dụng lớn có thể chứa nhiều hàm, thư viện và vùng dữ liệu mà chỉ một phần được sử dụng trong một thời điểm. Nếu hệ điều hành nạp tất cả các trang ngay từ đầu, nó có thể tốn RAM và thời gian đọc dữ liệu mà chương trình chưa chắc cần đến.

**Nạp trang theo nhu cầu (demand paging)** cho phép hệ điều hành chỉ đưa một trang vào RAM khi tiến trình thực sự truy cập đến trang đó. Khi địa chỉ được truy cập nhưng trang chưa hiện diện trong bộ nhớ vật lý, CPU phát sinh **page fault** để kernel xử lý. Kernel xác định trang hợp lệ ở đâu, nạp hoặc tạo nội dung trang, cập nhật bảng trang rồi cho lệnh tiếp tục.

Để giảm độ trễ khi dự đoán được các trang sắp dùng, hệ điều hành hoặc runtime có thể thực hiện **phân trang trước (prepaging)**: đưa một nhóm trang vào RAM trước khi chương trình yêu cầu từng trang. Ngoài ra, nhiều tiến trình có thể cùng ánh xạ một trang vật lý thông qua **trang dùng chung (shared pages)**, ví dụ mã thư viện chỉ đọc hoặc vùng shared memory dùng để trao đổi dữ liệu.

Ba cơ chế giải quyết những vấn đề liên quan nhưng khác nhau:

- Demand paging trì hoãn việc nạp trang cho đến khi cần.
- Prepaging nạp trước các trang được dự đoán sẽ cần, nhằm giảm page fault trong tương lai.
- Shared pages cho phép nhiều ánh xạ ảo tham chiếu cùng một khung trang vật lý, giảm RAM trùng lặp hoặc hỗ trợ giao tiếp giữa tiến trình.

## 1. Trang ảo và trang vật lý

Trong hệ thống bộ nhớ ảo, tiến trình sử dụng địa chỉ ảo. MMU (Memory Management Unit) dịch địa chỉ ảo sang địa chỉ vật lý dựa trên page table do hệ điều hành quản lý.

Không gian địa chỉ của tiến trình được chia thành các **trang ảo (virtual pages)**. RAM được chia thành các **khung trang (page frames)** có kích thước tương ứng. Khi một trang ảo hiện diện trong RAM, page table chứa thông tin để xác định khung trang vật lý tương ứng và các quyền truy cập.

Ví dụ minh họa:

    Không gian địa chỉ ảo của Process A
    +---------------------+
    | Virtual page 0      | ----+
    +---------------------+     |
    | Virtual page 1      | --+ |
    +---------------------+   | |
    | Virtual page 2      |   | |
    +---------------------+   | |
                              | |
                              v v
    RAM                   +-----------+
                          | Frame 4   | <- page 0
                          +-----------+
                          | Frame 7   | <- page 1
                          +-----------+
                          | Frame 9   | <- trang khác
                          +-----------+

Một trang ảo không nhất thiết luôn có một frame tương ứng trong RAM. Nó có thể:

- Chưa được cấp frame vì chưa truy cập.
- Có nội dung trong tệp ánh xạ hoặc vùng lưu trữ hỗ trợ.
- Đã bị đưa ra vùng swap nếu là trang anonymous có thể swap.
- Là trang demand-zero, sẽ được tạo và khởi tạo khi truy cập lần đầu.
- Không hợp lệ theo vùng địa chỉ hoặc quyền truy cập của tiến trình.

Kích thước trang phổ biến trên nhiều hệ thống là 4 KiB, nhưng kiến trúc và hệ điều hành có thể hỗ trợ nhiều kích thước trang khác nhau. Các ví dụ trong bài dùng trang 4 KiB để minh họa, không phải giả định bắt buộc.

### 1.1. Page table entry

Một page table entry (PTE) có thể chứa:

- Địa chỉ frame vật lý hoặc thông tin định vị trang.
- Bit present/valid cho biết ánh xạ có hiện diện trong RAM theo cách biểu diễn của kiến trúc.
- Quyền đọc, ghi và thực thi.
- Bit user/supervisor hoặc quyền đặc quyền.
- Bit accessed/reference và dirty/modified trên những kiến trúc có hỗ trợ.
- Trạng thái bổ sung phục vụ copy-on-write, chia sẻ hoặc quản lý của hệ điều hành.

Chi tiết PTE khác nhau giữa kiến trúc. Khi trang không hiện diện, hệ điều hành có thể dùng metadata ngoài PTE hoặc encoding riêng để xác định cách khôi phục trang.

### 1.2. TLB và page fault là hai việc khác nhau

TLB (Translation Lookaside Buffer) là cache các ánh xạ địa chỉ ảo sang địa chỉ vật lý. Nếu ánh xạ không có trong TLB, CPU có thể tra page table. Một **TLB miss** không tự động là page fault: nếu PTE hợp lệ và trang đang ở RAM, phần cứng có thể nạp ánh xạ vào TLB rồi tiếp tục.

**Page fault** xảy ra khi việc truy cập cần kernel can thiệp, chẳng hạn trang chưa resident, quyền không phù hợp hoặc cần xử lý COW. Page fault có thể hợp lệ và được xử lý thành công; nó không đồng nghĩa chương trình bị lỗi.

## 2. Demand paging là gì?

Demand paging là chính sách chỉ nạp một trang vào RAM khi có truy cập cần đến trang đó. Khi tiến trình được khởi chạy, hệ điều hành có thể thiết lập vùng địa chỉ ảo và metadata ánh xạ mà chưa đọc toàn bộ nội dung tương ứng vào RAM.

Ví dụ, một chương trình có executable lớn với nhiều hàm. Lúc khởi động, loader thiết lập ánh xạ các segment của executable và thư viện. Khi CPU lần đầu thực thi một hàm thuộc trang chưa resident, page fault xảy ra và kernel nạp trang chứa mã lệnh từ file-backed mapping vào RAM.

Demand paging giúp:

- Giảm thời gian khởi động nếu chỉ một phần chương trình được dùng.
- Giảm RAM dành cho các trang chưa truy cập.
- Cho phép chạy chương trình có không gian địa chỉ lớn hơn lượng RAM hiện có.
- Chia sẻ và cache các trang file-backed giữa nhiều tiến trình.

Đổi lại, lần truy cập đầu tiên đến trang có thể chịu độ trễ page fault và, nếu cần đọc storage, độ trễ I/O.

### 2.1. Những loại trang có thể được nạp theo nhu cầu

**Trang file-backed:** nội dung trang lấy từ executable, shared library hoặc file được memory-map. Nếu trang sạch bị loại khỏi RAM, hệ điều hành thường có thể đọc lại từ file gốc.

**Trang anonymous:** trang không có file backing trực tiếp, thường dùng cho heap, stack hoặc vùng nhớ ẩn danh. Khi cần cấp trang lần đầu, hệ điều hành có thể cung cấp trang zero-filled. Nếu trang bị đẩy ra khỏi RAM và cần giữ nội dung, hệ thống có thể dùng swap hoặc cơ chế tương đương.

**Trang demand-zero:** trang được cấp logic nhưng nội dung ban đầu phải là zero. Hệ điều hành có thể trì hoãn cấp frame riêng cho đến lần truy cập đầu tiên; nhiều trang zero có thể cùng tham chiếu một trang zero chỉ đọc trước khi được ghi, tùy triển khai.

### 2.2. Lazy allocation

Lazy allocation trì hoãn cấp phát tài nguyên vật lý đến khi thực sự cần. Ví dụ, ứng dụng yêu cầu vùng heap lớn nhưng chưa chạm đến mọi trang. Kernel có thể ghi nhận vùng địa chỉ đã được cấp phát về mặt logic, nhưng chưa cần gán frame vật lý cho toàn bộ vùng.

Khi chương trình ghi vào một trang chưa có frame, page fault dẫn đến việc cấp frame, khởi tạo nội dung phù hợp và cập nhật ánh xạ. Cách này tránh chiếm RAM cho vùng chưa dùng.

Không nên nhầm việc cấp phát địa chỉ ảo thành việc toàn bộ RAM đã được cấp ngay. Cũng không nên giả định mọi hệ điều hành và allocator đều commit bộ nhớ theo cùng một cách; chính sách overcommit và commit charge khác nhau giữa nền tảng.

## 3. Đường đi của một page fault

Khi CPU truy cập địa chỉ ảo và phát hiện điều kiện cần xử lý, nó chuyển điều khiển vào kernel thông qua exception/trap tương ứng. Kernel kiểm tra địa chỉ, quyền và trạng thái ánh xạ.

Quy trình khái quát:

    Lệnh truy cập địa chỉ ảo
              |
              v
       MMU kiểm tra ánh xạ
              |
       Trang chưa resident
              |
              v
          Page fault
              |
              v
       Kernel xác minh vùng nhớ
          /             \
      Không hợp lệ     Hợp lệ
          |               |
          v               v
      Báo lỗi       Tìm nội dung trang
                      /       \
                 RAM/cache    Storage/zero
                      \       /
                       v     v
                    Cấp frame
                       |
                       v
                 Cập nhật PTE
                       |
                       v
                 Tiếp tục lệnh

Các bước thực tế có thể khác nhau theo loại fault, kiến trúc, filesystem, swap và chính sách bộ nhớ.

### 3.1. Xác minh địa chỉ và quyền

Kernel trước hết xác định địa chỉ truy cập có thuộc một vùng hợp lệ của tiến trình hay không. Sau đó kiểm tra loại truy cập:

- Đọc từ vùng được phép đọc.
- Ghi vào vùng được phép ghi.
- Thực thi lệnh từ vùng được phép thực thi.

Nếu chương trình ghi vào trang chỉ đọc hoặc thực thi vùng không được phép, fault có thể trở thành lỗi bảo vệ thay vì một yêu cầu nạp trang hợp lệ. Trên Unix-like systems, tiến trình thường nhận signal như SIGSEGV hoặc SIGBUS tùy nguyên nhân và ngữ nghĩa nền tảng.

### 3.2. Tìm hoặc tạo nội dung trang

Nếu vùng nhớ hợp lệ nhưng trang chưa resident, kernel xác định nguồn nội dung:

- File-backed page: tìm trong page cache; nếu chưa có, đọc từ file/storage.
- Anonymous page chưa từng dùng: cấp trang zero-filled.
- Anonymous page đã swap out: đọc nội dung từ swap.
- COW page: tạo bản sao riêng khi có ghi, hoặc xử lý theo cơ chế chia sẻ hiện hành.

Nếu không còn frame trống, kernel có thể cần chọn trang khác để thu hồi. Nếu trang bị chọn là dirty và không có bản sao backing phù hợp, hệ thống có thể phải ghi nội dung ra storage trước khi tái sử dụng frame.

### 3.3. Cập nhật ánh xạ và tiếp tục

Sau khi có nội dung trong frame, kernel cập nhật page table entry với địa chỉ frame và quyền phù hợp. Tùy kiến trúc, TLB có thể được cập nhật hoặc lần truy cập tiếp theo sẽ nạp lại ánh xạ.

Lệnh gây fault thường được thực thi lại sau khi xử lý thành công. Từ góc nhìn chương trình, nó tiếp tục như thể dữ liệu đã sẵn sàng, dù độ trễ của lần truy cập đó có thể lớn.

## 4. Minor page fault và major page fault

Hệ điều hành thường phân biệt page fault cần I/O storage với fault có thể xử lý mà không phải đọc trang từ thiết bị lưu trữ.

**Minor page fault (soft fault):** kernel xử lý fault mà không cần đọc dữ liệu trang từ storage. Ví dụ:

- Ánh xạ một trang đã có trong page cache vào không gian địa chỉ tiến trình.
- Cấp trang zero-filled từ RAM.
- Xử lý một số thay đổi ánh xạ hoặc copy-on-write mà dữ liệu cần thiết đã có trong RAM.

**Major page fault (hard fault):** cần thực hiện I/O để lấy nội dung trang từ storage, chẳng hạn đọc trang file-backed chưa có trong page cache hoặc đọc trang anonymous từ swap.

Tên gọi và bộ đếm cụ thể phụ thuộc hệ điều hành. Trên Linux, công cụ có thể hiển thị minor/major faults theo cách đếm của kernel và tiến trình.

### 4.1. Không phải mọi page fault đều chậm như nhau

Một minor fault vẫn cần chuyển sang kernel, kiểm tra metadata, cấp hoặc cập nhật ánh xạ. Nó thường rẻ hơn major fault nhưng không miễn phí.

Major fault có thể chậm hơn nhiều vì phải chờ storage. Tuy nhiên, nếu dữ liệu đã được cache ở tầng thiết bị hoặc I/O hoàn tất nhanh, độ trễ quan sát được có thể thay đổi.

Khi phân tích hiệu năng, không chỉ đếm tổng page fault. Cần xem:

- Bao nhiêu fault là minor và bao nhiêu là major.
- Fault xảy ra trong giai đoạn khởi động hay steady-state.
- Trang được nạp từ executable, file mapping hay swap.
- Thời gian chờ I/O và số lần đọc storage.
- Working set có vượt RAM hoặc bị áp lực reclaim hay không.

## 5. Demand paging và page replacement

Demand paging tiết kiệm RAM bằng cách chỉ nạp trang cần thiết. Nhưng nếu RAM không đủ cho tập trang đang được sử dụng, hệ điều hành phải chọn trang để thu hồi.

Một số chính sách thay thế trang thường được học:

- FIFO: loại trang được nạp vào sớm nhất.
- LRU: loại trang lâu nhất chưa được truy cập, hoặc xấp xỉ LRU.
- Clock/Second Chance: dùng bit tham chiếu để ước lượng trang gần đây được dùng.
- Working-set based: cố gắng giữ các trang thuộc tập làm việc gần đây.

Hệ điều hành hiện đại thường dùng thuật toán và heuristic phức tạp hơn mô hình giáo trình. Các trang sạch có thể bỏ và đọc lại từ file; trang dirty có thể cần ghi ra storage hoặc swap trước khi thu hồi.

### 5.1. Working set

**Working set** là tập các trang mà tiến trình đang cần trong một khoảng thời gian quan sát. Nếu phần lớn working set nằm trong RAM, tiến trình có thể chạy với ít major fault. Nếu working set lớn hơn lượng RAM có thể cấp, hệ thống có thể liên tục thu hồi rồi nạp lại các trang cần thiết.

Khi đó xảy ra **thrashing**: phần lớn thời gian hệ thống dành cho paging/reclaim và chờ I/O, còn công việc hữu ích tiến triển rất ít.

Demand paging không tự giải quyết thrashing. Hệ điều hành cần quản lý mức đa chương trình, reclaim, swap và phân bổ RAM; ứng dụng có thể cần giảm working set hoặc cải thiện locality.

## 6. Phân trang trước (prepaging)

Demand paging chờ đến khi truy cập mới nạp trang. Điều đó giảm việc nạp dữ liệu không cần thiết, nhưng lần đầu chạm vào trang có thể phát sinh page fault. Nếu hệ thống có thông tin cho thấy một nhóm trang sắp được dùng, nó có thể **prepaging**: nạp trước một số trang vào RAM trước khi từng trang được yêu cầu.

Ví dụ, khi một tiến trình khởi động, hệ điều hành hoặc runtime có thể dùng lịch sử truy cập để dự đoán các trang mã và dữ liệu sẽ sớm được dùng. Với file I/O tuần tự, kernel có thể đọc trước các trang tiếp theo vào page cache.

### 6.1. Các cách prepaging

Prepaging có thể dựa trên:

- **Lịch sử lần chạy trước:** lưu mẫu trang được truy cập ở giai đoạn khởi động hoặc tác vụ cụ thể.
- **Tính liền kề:** khi một trang được yêu cầu, nạp thêm một số trang lân cận vì chương trình thường có spatial locality.
- **Thông tin ứng dụng:** ứng dụng hoặc runtime biết trước vùng dữ liệu sắp cần và yêu cầu hệ thống đưa dữ liệu vào trước.
- **Read-ahead của file:** khi đọc tuần tự, hệ điều hành tăng lượng dữ liệu đọc trước vào page cache.
- **Prefetch khi khôi phục tiến trình:** hệ thống có thể nạp trước một phần working set đã biết, tùy môi trường.

Prepaging không nhất thiết có nghĩa nạp toàn bộ executable hoặc toàn bộ vùng địa chỉ. Hệ thống có thể chỉ nạp một tập con được dự đoán.

### 6.2. Demand paging và prepaging

| Tiêu chí | Demand paging | Prepaging |
|---|---|---|
| Thời điểm nạp | Khi có truy cập cần trang | Trước khi có truy cập demand |
| Mục tiêu | Tránh nạp trang chưa dùng | Giảm fault và độ trễ ở lần truy cập sau |
| Dữ liệu không dùng | Thường không tốn frame cho đến khi cần | Có thể chiếm RAM dù dự đoán sai |
| Phụ thuộc dự đoán | Thấp | Cao hơn |
| Chi phí chính | Fault ở thời điểm truy cập | I/O và RAM phát sinh trước |
| Phù hợp | Workload không biết trước mẫu hoặc working set thay đổi | Workload có locality và lịch sử ổn định |

Hai cách không loại trừ nhau. Một hệ điều hành có thể dùng demand paging làm cơ chế cơ bản, đồng thời read-ahead hoặc prepaging một số trang lân cận.

### 6.3. Lợi ích của prepaging

- Giảm số major fault trong giai đoạn workload bắt đầu.
- Che giấu một phần latency storage bằng cách đọc trước khi ứng dụng cần.
- Tận dụng I/O tuần tự và gom nhiều yêu cầu đọc.
- Cải thiện thời gian phản hồi khi dự đoán trang tương lai chính xác.

### 6.4. Chi phí và rủi ro

Prepaging có thể gây:

- **Overfetch:** nạp trang mà chương trình không bao giờ dùng.
- **Cache pollution:** trang dự đoán chiếm chỗ của dữ liệu đang hữu ích.
- **Memory pressure:** nhiều trang được nạp trước làm tăng áp lực RAM.
- **I/O contention:** đọc trước tranh băng thông với I/O quan trọng.
- **Startup cost:** khởi động có thể chậm hơn nếu nạp quá nhiều trước khi thực thi.

Nếu dự đoán sai, hệ thống đã trả chi phí đọc và cấp frame nhưng vẫn phải xử lý page fault cho trang thực sự cần. Vì vậy, prepaging phải cân bằng độ chính xác dự đoán với chi phí của dữ liệu thừa.

### 6.5. Ví dụ read-ahead

Ứng dụng đọc một file lớn theo thứ tự:

    read block 0
        |
        v
    Kernel nhận ra truy cập tuần tự
        |
        v
    Đọc trước block 1, 2, 3, ...
        |
        v
    Ứng dụng yêu cầu block 1
        |
        v
    Dữ liệu có thể đã nằm trong page cache

Đây là ví dụ prepaging/read-ahead ở tầng file cache. Nó không đồng nghĩa CPU hardware prefetch nạp cache line từ DRAM. Mỗi tầng dự đoán một loại đơn vị dữ liệu và có cơ chế riêng.

## 7. Trang dùng chung (shared pages)

Một **shared page** là trang vật lý được ánh xạ vào không gian địa chỉ của nhiều tiến trình. Mỗi tiến trình có thể nhìn thấy trang đó tại địa chỉ ảo khác nhau, nhưng các page table entry có thể cùng trỏ đến một frame vật lý.

Sơ đồ:

    Process A virtual address space       Process B virtual address space
    +--------------------------+          +--------------------------+
    | Private page A1          |          | Private page B1          |
    +--------------------------+          +--------------------------+
    | Shared virtual page      | --+  +--> | Shared virtual page      |
    +--------------------------+   |  |   +--------------------------+
                                   |  |
                                   v  v
                              +-------------+
                              | RAM frame 5 |
                              | Shared data |
                              +-------------+

Địa chỉ ảo của hai tiến trình không cần giống nhau. Điều quan trọng là ánh xạ cuối cùng tham chiếu cùng một frame vật lý và quyền truy cập được thiết lập phù hợp.

### 7.1. Vì sao dùng shared pages?

Shared pages có thể:

- Giảm RAM trùng lặp khi nhiều tiến trình dùng cùng mã thư viện chỉ đọc.
- Chia sẻ file-backed data qua page cache.
- Cho phép tiến trình trao đổi dữ liệu qua shared memory.
- Giảm chi phí sao chép dữ liệu so với truyền nhiều bản sao qua pipe hoặc socket trong một số workload.
- Hỗ trợ cơ chế copy-on-write khi tạo tiến trình hoặc ánh xạ riêng.

Shared page không có nghĩa mọi dữ liệu của hai tiến trình được chia sẻ. Mỗi tiến trình vẫn có các trang riêng cho stack, heap và trạng thái cần cách ly.

## 8. Trang mã thư viện dùng chung

Một chương trình có thể nạp shared library như thư viện C hoặc thư viện đồ họa. Nhiều tiến trình cùng sử dụng một thư viện có thể ánh xạ các trang mã lệnh giống nhau vào cùng frame vật lý.

Mã lệnh thường được ánh xạ read-only và executable. Vì không cần sửa nội dung, nhiều tiến trình có thể cùng đọc một bản mã trong RAM.

Ví dụ:

    Process A ----+
                 |
    Process B ---+----> Shared library code frames
                 |
    Process C ---+

Các trang dữ liệu có thể có quy tắc khác. Dữ liệu mutable của thư viện thường cần vùng riêng theo tiến trình hoặc cơ chế chia sẻ có đồng bộ; không thể giả định mọi segment của thư viện đều dùng chung một frame.

### 8.1. File-backed page và page cache

Khi một file được memory-map hoặc nạp như thư viện, kernel có thể giữ các trang file-backed trong page cache. Nhiều tiến trình ánh xạ cùng phần file có thể cùng sử dụng dữ liệu cache đó thay vì mỗi tiến trình giữ một bản sao riêng.

Nếu trang sạch bị thu hồi, nội dung có thể đọc lại từ file. Nếu là mapping có ghi và dữ liệu đã thay đổi, chính sách ghi lại phụ thuộc loại mapping và filesystem.

### 8.2. Position-independent code

Shared library thường được biên dịch theo cách hỗ trợ nạp ở các địa chỉ ảo khác nhau, chẳng hạn position-independent code (PIC). Nhờ đó, cùng các trang mã có thể được ánh xạ tại vị trí khác nhau trong không gian địa chỉ của từng tiến trình mà không cần sửa nội dung mã dùng chung.

Nếu loader phải sửa một trang mã dùng chung cho riêng một tiến trình, việc chia sẻ trực tiếp có thể không còn phù hợp. Những dữ liệu cần relocation hoặc trạng thái mutable thường được xử lý bằng các trang riêng hoặc cơ chế relocation phù hợp.

## 9. Shared memory để giao tiếp giữa tiến trình

**Shared memory** là cơ chế IPC cho phép hai hoặc nhiều tiến trình cùng truy cập một vùng nhớ vật lý được ánh xạ vào các không gian địa chỉ riêng.

Các bước khái quát:

1. Một tiến trình tạo hoặc mở đối tượng shared memory.
2. Tiến trình ánh xạ đối tượng vào không gian địa chỉ.
3. Tiến trình khác mở cùng đối tượng và ánh xạ nó.
4. Các tiến trình đọc/ghi dữ liệu qua vùng nhớ chung.
5. Các tiến trình dùng cơ chế đồng bộ để phối hợp truy cập.

Ví dụ trên POSIX:

~~~c
int fd = shm_open("/app-shared", O_CREAT | O_RDWR, 0600);
ftruncate(fd, 4096);

void *shared = mmap(
    NULL, 4096,
    PROT_READ | PROT_WRITE,
    MAP_SHARED,
    fd, 0
);
~~~

Đây là đoạn minh họa đã lược bỏ kiểm tra lỗi, quyền sở hữu, unlink và đồng bộ. Tiến trình khác có thể gọi shm_open với cùng tên rồi mmap đối tượng đó. Cần xử lý vòng đời đối tượng và quyền truy cập cẩn thận.

### 9.1. Shared memory không tự đồng bộ

Hai tiến trình cùng ghi một vùng nhớ có thể tạo race condition nếu không có quy tắc phối hợp. Shared memory chỉ cung cấp vùng dữ liệu chung; nó không tự biến các thao tác đọc/ghi thành transaction nguyên tử.

Các cơ chế đồng bộ có thể gồm:

- Process-shared mutex hoặc semaphore.
- Atomic operations phù hợp với memory model và nền tảng.
- Condition variable dùng chung giữa tiến trình nếu được cấu hình hỗ trợ.
- Ring buffer có giao thức producer/consumer rõ ràng.
- Sequence number hoặc protocol để phát hiện dữ liệu đang được cập nhật.

Phải xác định ai sở hữu từng vùng dữ liệu, khi nào dữ liệu được xem là hoàn tất và cách phục hồi nếu một tiến trình chết khi đang giữ khóa.

### 9.2. Shared memory và cache coherence

Trên hệ thống đa lõi có cache coherence, phần cứng phối hợp để các lõi quan sát việc ghi vào cùng cache line theo mô hình nhất quán của kiến trúc. Tuy nhiên, cache coherence không thay thế mutex, atomic hoặc memory ordering của ngôn ngữ.

Một chương trình vẫn có data race nếu các luồng hoặc tiến trình truy cập dữ liệu chung không tuân thủ quy tắc đồng bộ. Cần dùng primitive được hỗ trợ cho liên tiến trình và bảo đảm đối tượng đồng bộ được đặt trong vùng shared memory theo đúng yêu cầu nền tảng.

## 10. MAP_SHARED và MAP_PRIVATE

Trên POSIX, mmap cho phép ánh xạ một file hoặc đối tượng vào không gian địa chỉ tiến trình. Hai cờ thường gặp là MAP_SHARED và MAP_PRIVATE.

### 10.1. MAP_SHARED

Với MAP_SHARED, các thay đổi được thực hiện qua mapping có thể được nhìn thấy bởi những mapping khác của cùng vùng backing theo quy tắc đồng bộ của nền tảng. Đối với file mapping, thay đổi cũng có thể được ghi lại vào file.

Ví dụ:

~~~c
void *p = mmap(
    NULL, length,
    PROT_READ | PROT_WRITE,
    MAP_SHARED,
    fd, 0
);
~~~

Các tiến trình ánh xạ cùng file region với MAP_SHARED có thể quan sát thay đổi của nhau. Tuy nhiên, nếu nhiều tiến trình cập nhật cùng dữ liệu, ứng dụng vẫn cần synchronization để tránh race và bảo đảm thứ tự.

Việc thay đổi đã hiển thị trong RAM không đồng nghĩa nó đã bền vững trên storage. msync với MS_SYNC có thể yêu cầu đồng bộ vùng mapping xuống file theo hợp đồng nền tảng; ứng dụng cần kiểm tra lỗi và xem xét fsync khi cần bảo đảm metadata hoặc durability của file.

### 10.2. MAP_PRIVATE

MAP_PRIVATE tạo mapping có ngữ nghĩa copy-on-write. Các tiến trình có thể ban đầu đọc cùng trang file-backed, nhưng khi một tiến trình ghi vào trang, hệ thống tạo bản riêng cho tiến trình đó. Thay đổi riêng này không được ghi ngược vào file backing và không trở thành dữ liệu chia sẻ qua mapping private khác.

Ví dụ:

~~~c
void *p = mmap(
    NULL, length,
    PROT_READ | PROT_WRITE,
    MAP_PRIVATE,
    fd, 0
);
~~~

Mặc dù PROT_WRITE được cho phép, điều đó không biến mapping thành shared. Lần ghi có thể gây page fault COW để tạo trang riêng.

### 10.3. So sánh

| Tiêu chí | MAP_SHARED | MAP_PRIVATE |
|---|---|---|
| Trang ban đầu | Có thể dùng chung với mapping khác cùng backing | Có thể dùng chung để đọc trước khi ghi |
| Khi ghi | Thay đổi thuộc vùng chia sẻ | Tạo bản riêng theo COW |
| Tiến trình khác thấy thay đổi | Có thể thấy qua shared mapping, theo đồng bộ | Không thấy thay đổi riêng của mapping này |
| Ghi ngược file | Có thể, theo ngữ nghĩa mapping và đồng bộ | Không ghi thay đổi private vào file backing |
| Trường hợp dùng | IPC, cập nhật file mapping có chia sẻ | Mapping file để đọc/sửa riêng, vùng dữ liệu private |

## 11. Copy-on-write khi tạo tiến trình bằng fork

Trên Unix-like systems, fork tạo tiến trình con với không gian địa chỉ ban đầu có nội dung tương tự tiến trình cha. Việc sao chép toàn bộ RAM ngay lập tức sẽ rất tốn kém.

Hệ điều hành thường dùng **copy-on-write (COW)**:

1. Cha và con ban đầu cùng tham chiếu các frame vật lý chứa trang private.
2. Page table của hai tiến trình được thiết lập để theo dõi chia sẻ và ngăn ghi trực tiếp vào trang đang dùng chung.
3. Nếu cả hai chỉ đọc, frame có thể tiếp tục được chia sẻ.
4. Khi một tiến trình ghi, CPU phát page fault do quyền ghi chưa được cho phép.
5. Kernel cấp frame mới, sao chép nội dung trang cũ, cập nhật page table của tiến trình ghi và cho phép ghi trên bản riêng.
6. Frame cũ tiếp tục được tiến trình còn lại tham chiếu.

Sơ đồ:

    Sau fork, trước khi ghi:
       Process Parent PTE ----+
                              +----> Physical frame A
       Process Child PTE -----+

    Child ghi vào trang:
       Process Parent PTE ---------> Physical frame A

       Process Child PTE ----------> Physical frame B (bản sao)

COW giúp fork nhanh hơn vì chỉ các trang thực sự bị ghi mới cần sao chép. Nếu tiến trình con gọi exec ngay sau fork, nhiều trang private có thể chưa bao giờ phải sao chép.

### 11.1. COW khác shared memory

COW và shared memory đều có thể làm nhiều tiến trình tham chiếu cùng frame trong một thời gian, nhưng mục đích và ngữ nghĩa khác nhau:

- COW chia sẻ ban đầu để tiết kiệm sao chép; khi một bên ghi, nó nhận bản riêng.
- Shared memory cho phép các bên nhìn thấy vùng dữ liệu chung và phối hợp đọc/ghi theo giao thức đồng bộ.

Không nên dùng COW như cơ chế IPC để truyền thay đổi sau fork. Nếu cha ghi vào trang COW, con không tự nhìn thấy nội dung mới đó.

### 11.2. COW và shared library

Trang mã thư viện chỉ đọc có thể được chia sẻ lâu dài giữa nhiều tiến trình. Một số trang dữ liệu của thư viện có thể được ánh xạ private và ban đầu dùng chung từ page cache; khi loader hoặc ứng dụng ghi vào vùng private, COW tạo bản riêng.

Nhờ vậy, mã lệnh không thay đổi được chia sẻ, còn trạng thái mutable được tách theo tiến trình.

## 12. Shared pages và quyền bảo vệ

Chia sẻ vật lý không có nghĩa mọi tiến trình có cùng quyền. Mỗi mapping có thể có quyền riêng:

- Read-only: chỉ đọc.
- Read-write: đọc và ghi.
- Execute: cho phép thực thi lệnh.
- No-execute: không cho phép thực thi.

Ví dụ, hai tiến trình có thể cùng ánh xạ một frame mã lệnh với quyền read-execute. Nếu một tiến trình cố ghi, page fault có thể dẫn đến lỗi bảo vệ. Một shared memory region có thể được ánh xạ read-write cho các tiến trình được cấp quyền.

Kernel quản lý tham chiếu đến frame, quyền mapping và vòng đời của đối tượng backing. Khi một tiến trình unmap hoặc thoát, frame chỉ có thể được giải phóng khi không còn mapping hay tham chiếu nào cần nó.

### 12.1. Page reference count

Hệ điều hành thường cần theo dõi một frame còn được tham chiếu bởi bao nhiêu mapping hoặc đối tượng quản lý. Khái niệm reference count giúp tránh giải phóng frame khi tiến trình khác vẫn đang dùng.

Reference count là mô hình khái niệm; kernel thực tế có thể có nhiều loại tham chiếu, pin, mapping và trạng thái page cache. Trang được pin cho DMA hoặc I/O có thể không được reclaim như trang thông thường.

## 13. Demand paging, prepaging và shared pages phối hợp

Ba cơ chế có thể hoạt động cùng nhau:

1. Hai tiến trình mở cùng shared library.
2. Kernel ánh xạ các vùng file-backed vào không gian địa chỉ của cả hai.
3. Khi một tiến trình thực thi trang mã chưa resident, demand paging nạp trang từ storage hoặc page cache.
4. Tiến trình còn lại có thể dùng lại cùng frame vật lý khi ánh xạ tương ứng.
5. Kernel có thể read-ahead các trang kế tiếp nếu mẫu truy cập cho thấy chúng sắp được dùng.
6. Nếu một vùng private bị ghi, COW tạo bản riêng.

Do đó, demand paging quyết định **khi nào** cần đưa trang vào RAM; prepaging quyết định **có nên đưa một số trang vào sớm**; shared pages quyết định **nhiều mapping có thể dùng chung frame vật lý hay không**.

## 14. Ảnh hưởng đến hiệu năng

### 14.1. Thời gian khởi động và working set

Demand paging có thể giảm thời gian khởi động vì chỉ nạp các trang thực sự cần. Tuy nhiên, nếu chương trình ngay lập tức chạm vào nhiều trang, nó có thể phát sinh nhiều page fault ở giai đoạn đầu.

Prepaging có thể giảm các fault đó nếu dự đoán chính xác, nhưng nạp quá nhiều trang có thể tăng thời gian khởi động và RAM sử dụng.

### 14.2. RAM dùng chung

Shared pages giúp giảm tổng RAM cần thiết khi nhiều tiến trình sử dụng cùng thư viện hoặc file-backed data. Ví dụ, mười tiến trình cùng ánh xạ một trang mã thư viện có thể dùng một frame vật lý thay vì mười bản sao độc lập, miễn là trang đó có thể chia sẻ an toàn.

Khi đo bộ nhớ, RSS (Resident Set Size) của từng tiến trình có thể tính cả trang dùng chung mà tiến trình đang ánh xạ. Cộng RSS của nhiều tiến trình có thể đếm trùng các shared pages. PSS (Proportional Set Size) phân bổ phần trang chia sẻ theo tỷ lệ tham chiếu để ước lượng phần RAM tương ứng của mỗi tiến trình.

### 14.3. COW và chi phí ghi

COW tiết kiệm chi phí sao chép nếu phần lớn trang chỉ được đọc. Nếu nhiều trang bị ghi ngay sau khi fork, hệ thống phải cấp frame và sao chép nội dung; lợi ích giảm và có thể phát sinh nhiều page fault.

Một workload tạo nhiều tiến trình rồi sửa hầu hết heap có thể có chi phí COW đáng kể. Cần đo lượng trang bị copy và mức memory pressure, không chỉ đo thời gian fork.

### 14.4. Thrashing và prepaging sai

Nếu prepaging đưa nhiều trang không dùng vào RAM, nó có thể đẩy các trang thuộc working set ra ngoài. Tiến trình sau đó phải nạp lại trang cần thiết, gây thêm I/O và fault. Đây là một con đường dẫn đến tăng paging activity và thrashing.

## 15. Các công cụ quan sát trên Linux

Linux cung cấp một số công cụ và thông tin để quan sát page fault, mapping và bộ nhớ resident.

### 15.1. vmstat

~~~sh
vmstat 1
~~~

Các cột có thể bao gồm:

- si/so: lượng swap-in và swap-out theo khoảng đo.
- r/b: số tiến trình runnable và blocked.
- free/buff/cache: thông tin bộ nhớ theo quy ước công cụ.
- Các cột CPU: user, system, idle, wait.

vmstat giúp quan sát áp lực bộ nhớ và swap theo thời gian, nhưng không chỉ ra đầy đủ tiến trình hay địa chỉ gây page fault.

### 15.2. getrusage và /usr/bin/time

Một số hệ thống có thể báo số minor/major page fault qua getrusage hoặc công cụ time:

~~~sh
/usr/bin/time -v ./memory_app
~~~

Các trường như Minor (reclaiming a frame) page faults và Major (requiring I/O) page faults giúp phân biệt fault không cần storage với fault cần I/O, theo cách công cụ và kernel ghi nhận.

### 15.3. pmap và smaps

~~~sh
pmap -x <PID>
cat /proc/<PID>/smaps
~~~

pmap hiển thị các vùng mapping và số liệu bộ nhớ ở mức tiến trình. smaps cung cấp thông tin chi tiết hơn cho từng vùng như RSS, PSS, shared/private clean/dirty và thông tin page size trên Linux.

Các số liệu có thể thay đổi theo thời điểm đọc; đọc smaps không phải snapshot giao dịch của toàn bộ trạng thái tiến trình.

### 15.4. mincore

Trên Linux/POSIX có thể dùng mincore để hỏi trang của một vùng mapping hiện đang resident hay không, theo ngữ nghĩa và quyền của nền tảng. mincore không bảo đảm trang vẫn resident ngay sau khi trả kết quả; kernel có thể reclaim trang sau đó.

## 16. Quan sát shared pages và mapping trong thực tế

Một bài thực hành có thể tạo hai tiến trình cùng ánh xạ một file:

1. Tạo file có kích thước vài trang.
2. Tiến trình A mmap file với MAP_SHARED và ghi một giá trị.
3. Tiến trình B mmap cùng file region với MAP_SHARED.
4. B đọc giá trị do A ghi sau khi hai bên phối hợp đồng bộ.
5. Thử lại với MAP_PRIVATE và quan sát B không thấy thay đổi private của A.
6. Dùng pmap hoặc smaps để xem mapping và shared/private accounting.

Khi thực hiện, cần có synchronization để tránh đọc trong lúc bên kia đang ghi. Không dùng sleep tùy tiện như một cơ chế đồng bộ đúng đắn.

## 17. Thực hành: demand paging và prepaging

Có thể quan sát demand paging bằng cách tạo một vùng nhớ lớn nhưng chỉ truy cập một phần:

~~~c
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int main(void) {
    size_t size = 256UL * 1024 * 1024;
    unsigned char *data = malloc(size);
    if (data == NULL) {
        perror("malloc");
        return 1;
    }

    printf("Allocated %zu bytes; press Enter to touch pages\n", size);
    getchar();

    long page_size = sysconf(_SC_PAGESIZE);
    for (size_t offset = 0; offset < size; offset += (size_t)page_size) {
        data[offset] = 1;
    }

    printf("Touched one byte per page; press Enter to exit\n");
    getchar();
    free(data);
    return 0;
}
~~~

Chương trình minh họa việc chạm ít nhất một byte trên mỗi trang để buộc hệ thống xử lý trang tương ứng. malloc thành công không nhất thiết có nghĩa toàn bộ 256 MiB đã có frame vật lý ngay. Kết quả còn phụ thuộc allocator, overcommit policy, zero-page optimization và môi trường.

Có thể:

1. Chạy chương trình và dừng ở lần getchar đầu.
2. Quan sát RSS/PSS của tiến trình.
3. Nhấn Enter để chạm mỗi trang.
4. Quan sát page fault và RSS thay đổi.
5. So sánh minor/major faults bằng công cụ phù hợp.

Để thử prepaging, có thể dùng file mapping lớn và đọc tuần tự; quan sát read-ahead và page cache. Không nên kết luận mọi trang đã được nạp trước chỉ từ một lần đọc, vì kernel có thể thay đổi chính sách theo workload.

## 18. Quan sát bộ nhớ trên Windows

Windows cũng dùng demand paging và working set để quản lý trang resident. Một số công cụ:

- Task Manager hiển thị Memory và mức sử dụng của tiến trình.
- Resource Monitor có thể hiển thị hard faults/sec và thông tin bộ nhớ theo tiến trình.
- Performance Monitor có các bộ đếm liên quan đến Page Faults/sec, Pages Input/sec, Working Set và Memory.
- RAMMap của Microsoft Sysinternals giúp phân tích cách RAM được sử dụng, bao gồm file-backed pages, standby list và các loại page.

### 18.1. Working set

Trên Windows, **working set** của tiến trình là tập các trang hiện đang resident và được tính vào working set của tiến trình theo định nghĩa hệ thống. Working set có thể thay đổi khi hệ điều hành trim hoặc bổ sung trang.

Một tiến trình có working set nhỏ không nhất thiết có footprint logic nhỏ; một phần dữ liệu có thể đang ở standby/cache hoặc bị page out. Ngược lại, working set lớn không tự động chứng minh có memory leak.

### 18.2. Hard fault không luôn là lỗi

Trong công cụ Windows, hard fault thường có nghĩa cần đọc trang từ storage để xử lý truy cập. Trang đó có thể đến từ pagefile hoặc file-backed mapping như executable/DLL; nó không nhất thiết là lỗi phần cứng hay lỗi chương trình.

Tương tự, soft fault có thể được xử lý mà không cần đọc trang từ storage, ví dụ trang đã nằm trong RAM nhưng chưa thuộc working set của tiến trình.

## 19. Vòng đời của shared mapping

Một shared mapping cần quản lý cả đối tượng backing và từng ánh xạ của tiến trình.

Với file mapping trên POSIX:

1. Mở file hoặc tạo shared memory object.
2. Đặt kích thước phù hợp nếu cần.
3. Gọi mmap để tạo mapping.
4. Các tiến trình được cấp quyền ánh xạ cùng vùng backing.
5. Đồng bộ truy cập dữ liệu và xử lý lỗi.
6. Gọi munmap khi không còn dùng mapping.
7. Đóng file descriptor.
8. Với POSIX shared memory, dùng shm_unlink khi muốn loại bỏ tên đối tượng sau khi các tiến trình đã mở theo quy trình phù hợp.

Xóa tên đối tượng và giải phóng frame vật lý không nhất thiết xảy ra cùng một thời điểm. Kernel chỉ thu hồi backing khi không còn tham chiếu hoặc mapping cần thiết.

### 19.1. Kích thước và offset của mapping

Với mmap file-backed, offset thường phải thỏa yêu cầu căn chỉnh theo page size. Nếu cần ánh xạ một vùng bắt đầu ở offset không căn trang, ứng dụng có thể ánh xạ từ offset đã làm tròn xuống rồi cộng độ lệch khi truy cập.

Ứng dụng phải bảo đảm file có kích thước phù hợp với vùng mapping. Truy cập ngoài vùng hợp lệ hoặc sau khi file bị truncate có thể gây signal hoặc lỗi phụ thuộc hệ điều hành.

### 19.2. Quyền và bảo mật

Shared memory là vùng dữ liệu có thể được nhiều tiến trình truy cập, nên cần:

- Chọn quyền file/object phù hợp.
- Giới hạn tiến trình được phép mở hoặc ánh xạ.
- Không lưu bí mật trong vùng shared memory rộng hơn phạm vi cần thiết.
- Xác định cách xử lý tiến trình chết giữa lúc cập nhật.
- Khởi tạo dữ liệu và trạng thái đồng bộ trước khi công bố vùng nhớ cho consumer.
- Xem xét dữ liệu còn tồn tại trong RAM sau khi một tiến trình kết thúc hay không.

## 20. Shared pages, page cache và COW trong một ví dụ tích hợp

Giả sử hai tiến trình A và B cùng nạp một thư viện động:

1. Loader thiết lập mapping file-backed cho các segment của thư viện.
2. Khi A thực thi trang mã chưa resident, demand paging đưa trang từ file vào page cache/RAM.
3. B thực thi cùng trang và có thể ánh xạ frame đã resident đó thay vì tạo bản mã riêng.
4. Trang mã được bảo vệ read-execute, nên cả hai cùng đọc và thực thi.
5. Một vùng dữ liệu private có thể ban đầu tham chiếu trang backing chung.
6. Khi B ghi vào trang private, COW tạo frame riêng cho B.
7. A tiếp tục nhìn thấy nội dung của trang cũ.

Mô hình:

    File thư viện
        |
        v
    Page cache / RAM frame
        ^                 ^
        |                 |
    Process A          Process B
    RX code mapping    RX code mapping

    Private data page:
        A ----+----> Frame cũ
              |
        B ----+
              |
              +-- B ghi --> Frame mới riêng cho B

Ví dụ này cho thấy shared pages và COW có thể cùng xuất hiện trong một ứng dụng. Mã lệnh có thể chia sẻ lâu dài, còn dữ liệu mutable được tách khi ghi.

## 21. Khi nào nên dùng từng cơ chế?

| Nhu cầu | Cơ chế thường phù hợp | Lưu ý |
|---|---|---|
| Chương trình lớn, chỉ dùng một phần mã/dữ liệu | Demand paging | Lần chạm đầu có thể phát sinh fault |
| Biết trước nhóm trang sắp được dùng | Prepaging/read-ahead | Dự đoán sai gây I/O thừa và áp lực RAM |
| Nhiều tiến trình chạy cùng thư viện chỉ đọc | Shared file-backed pages | Trang mã cần quyền bảo vệ phù hợp |
| Trao đổi dữ liệu lớn giữa tiến trình | Shared memory | Cần protocol và synchronization |
| Tạo tiến trình con với chi phí thấp | COW sau fork | Ghi nhiều trang sẽ phát sinh copy |
| Ánh xạ file để cập nhật chung | MAP_SHARED | Cần đồng bộ và xử lý durability |
| Đọc file nhưng muốn thay đổi riêng trong RAM | MAP_PRIVATE | Thay đổi không ghi lại file backing |

## 22. Những nhầm lẫn thường gặp

- **Page fault không nhất thiết là lỗi chương trình.** Nó thường là cơ chế bình thường để nạp hoặc thiết lập trang.
- **TLB miss không đồng nghĩa page fault.** TLB miss có thể được xử lý bằng page-table walk khi trang vẫn resident và ánh xạ hợp lệ.
- **Minor page fault không có nghĩa không tốn thời gian.** Kernel vẫn phải xử lý exception và cập nhật trạng thái.
- **Major page fault không nhất thiết là lỗi phần cứng.** Nó thường chỉ việc cần I/O để lấy trang từ storage.
- **Demand paging không nạp toàn bộ vùng nhớ khi khởi động.** Trang được đưa vào RAM khi cần, có thể kết hợp read-ahead.
- **Prepaging không bảo đảm mọi trang nạp trước đều được sử dụng.** Nạp thừa có thể gây cache pollution và memory pressure.
- **Shared virtual address không cần giống nhau giữa các tiến trình.** Các địa chỉ ảo khác nhau có thể ánh xạ cùng frame vật lý.
- **Shared page không nhất thiết chỉ đọc.** Có thể là shared read-write nếu mapping và quyền cho phép.
- **MAP_PRIVATE không chia sẻ các thay đổi ghi.** Nó dùng ngữ nghĩa COW để tạo bản riêng.
- **MAP_SHARED không tự đồng bộ các thao tác đồng thời.** Ứng dụng vẫn cần khóa, atomic hoặc giao thức producer/consumer.
- **COW sau fork không phải shared memory để truyền cập nhật.** Khi một bên ghi, bên đó nhận bản riêng.
- **RSS của nhiều tiến trình không thể cộng trực tiếp để suy ra RAM duy nhất.** Shared pages có thể bị tính lặp; PSS giúp phân bổ theo tỷ lệ.
- **Page cache không giống CPU cache.** Page cache giữ nội dung file ở RAM; CPU cache giữ cache line gần lõi.
- **Prepaging không giống CPU hardware prefetch.** Một bên làm việc với trang ảo/file page; bên kia dự đoán cache line ở cấp vi kiến trúc.
- **Snapshot hoặc shared mapping không thay thế backup.** Chúng có mục đích và phạm vi bảo vệ khác nhau.

## 23. Tự kiểm tra

1. Demand paging là gì và giúp giảm chi phí khởi động như thế nào?
2. Trang file-backed, anonymous và demand-zero khác nhau ở nguồn nội dung nào?
3. Khi nào một truy cập tạo page fault? Kernel xử lý fault hợp lệ qua những bước nào?
4. TLB miss khác page fault như thế nào?
5. Minor và major page fault khác nhau ở nhu cầu I/O ra sao?
6. Working set là gì? Thrashing xảy ra trong điều kiện nào?
7. Prepaging khác demand paging ở thời điểm nạp trang như thế nào?
8. Vì sao prepaging có thể làm tăng hiệu năng nhưng cũng gây overfetch và memory pressure?
9. Shared page cho phép nhiều tiến trình dùng chung frame vật lý như thế nào?
10. Vì sao mã của shared library thường có thể chia sẻ giữa các tiến trình?
11. MAP_SHARED và MAP_PRIVATE khác nhau ra sao khi một tiến trình ghi vào mapping?
12. Vì sao MAP_SHARED vẫn cần synchronization và cơ chế durability?
13. COW sau fork hoạt động thế nào khi cha hoặc con ghi vào trang?
14. COW khác shared memory ở mục đích và ngữ nghĩa nào?
15. RSS và PSS khác nhau như thế nào khi có nhiều shared pages?
16. Vì sao page cache, CPU cache và storage read-ahead là các khái niệm khác nhau?
17. Khi nào nên dùng demand paging, prepaging, shared memory hoặc COW?

Khi trả lời được các câu hỏi này, người học có thể mô tả đường đi của page fault, phân biệt minor/major fault, giải thích cách hệ điều hành dự đoán và nạp trang trước, đồng thời phân tích cách nhiều tiến trình chia sẻ frame vật lý qua file mapping, shared memory và copy-on-write.
