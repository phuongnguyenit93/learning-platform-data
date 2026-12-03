# Địa chỉ ảo, lượng bộ nhớ thường trú và bộ nhớ hoán đổi

Một tiến trình có thể nhìn thấy một không gian địa chỉ rất lớn, trong khi chỉ một phần các trang của nó đang nằm trong RAM tại một thời điểm. Một số trang chưa được đưa vào bộ nhớ vật lý; một số trang đã dùng có thể được ghi ra vùng lưu trữ hoán đổi; và một số trang có thể được loại khỏi RAM vì có thể đọc lại từ tệp gốc. Vì vậy, **kích thước không gian địa chỉ ảo**, **lượng bộ nhớ thường trú** và **bộ nhớ hoán đổi** mô tả những khía cạnh khác nhau của việc sử dụng bộ nhớ.

Bài học thuộc chương **Bố trí bộ nhớ** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Mục tiêu là hiểu hệ điều hành và môi trường thực thi quản lý các trang bộ nhớ như thế nào, vì sao một tiến trình có thể có virtual size lớn hơn RAM đang dùng, và điều gì xảy ra khi hệ thống chịu áp lực bộ nhớ.

## 1. Ba đại lượng không thể dùng thay thế nhau

### 1.1. Không gian địa chỉ ảo (virtual address space)

**Không gian địa chỉ ảo** là phạm vi địa chỉ mà một tiến trình hoặc ngữ cảnh thực thi có thể tham chiếu. Trong hệ thống có bộ nhớ ảo, các vùng địa chỉ có thể dành cho mã, dữ liệu, heap, stack, thư viện, tệp ánh xạ và các vùng dự trữ khác.

Virtual size thường mô tả tổng phạm vi địa chỉ ảo đã được ánh xạ hoặc đặt trước theo định nghĩa của công cụ đo. Một vùng địa chỉ có thể tồn tại mà chưa có trang RAM vật lý tương ứng; nó cũng có thể là vùng dự trữ, vùng ánh xạ tệp hoặc vùng có quyền truy cập hạn chế.

**Virtual size không phải lượng RAM mà tiến trình đang chiếm.** Đặt trước một vùng địa chỉ ảo lớn không đồng nghĩa hệ điều hành đã cấp toàn bộ dung lượng đó thành RAM thường trú.

### 1.2. Bộ nhớ thường trú (resident memory)

**Resident memory** là phần bộ nhớ của tiến trình hiện đang có các trang được giữ trong RAM vật lý. Một số công cụ báo lượng này dưới tên **Resident Set Size (RSS)** hoặc một chỉ số working set.

Resident memory có thể gồm:

- Trang mã và dữ liệu riêng của tiến trình.
- Trang heap/stack đang được sử dụng.
- Trang của thư viện dùng chung.
- Trang tệp được ánh xạ và đang resident.
- Các trang khác được hệ thống ánh xạ vào không gian tiến trình.

RSS có thể tính cả trang dùng chung. Vì vậy, cộng RSS của nhiều tiến trình có thể đếm cùng một trang vật lý nhiều lần.

### 1.3. Bộ nhớ hoán đổi (swap / pagefile)

**Swap** là vùng lưu trữ được hệ điều hành dùng để giữ một số trang bộ nhớ khi chúng không nằm trong RAM. Trên một số hệ điều hành, vùng này là phân vùng hoặc tệp swap; trên hệ điều hành khác, thuật ngữ thường gặp là pagefile hoặc paging file.

Swap thường được dùng để hỗ trợ các trang bộ nhớ riêng không thể đơn giản loại bỏ, chẳng hạn một số trang anonymous đã thay đổi. Khi cần truy cập lại trang đã được đưa ra lưu trữ, hệ điều hành có thể phải đọc trang trở lại RAM.

**Swap không phải RAM thứ hai có tốc độ tương đương RAM.** Thiết bị lưu trữ thường có độ trễ cao hơn nhiều so với RAM; truy cập lặp lại vào các trang phải swap-in có thể làm hiệu năng giảm mạnh.

### 1.4. Bảng phân biệt nhanh

| Đại lượng | Mô tả điều gì? | Có phải RAM vật lý đang dùng? |
| --- | --- | --- |
| Virtual size | Phạm vi địa chỉ ảo được dùng/đặt trước theo công cụ | Không nhất thiết |
| RSS | Các trang resident được tính cho tiến trình | Có, nhưng có thể gồm trang chia sẻ |
| PSS | Trang chia sẻ được phân bổ theo tỷ lệ cho tiến trình, trên hệ thống có hỗ trợ | Có, cách tính nhằm tránh đếm trùng toàn bộ trang chia sẻ |
| Working set | Tập trang resident theo định nghĩa và khoảng đo của OS | Thường có, nhưng ngữ nghĩa cụ thể tùy hệ điều hành |
| Swap usage | Lượng nội dung trang đang được giữ trong vùng hoán đổi | Không; nằm trên vùng lưu trữ hoán đổi |
| Commit charge | Lượng bộ nhớ mà hệ thống đã cam kết đáp ứng theo quy tắc của OS | Không đồng nghĩa lượng RAM resident |

## 2. Một vùng địa chỉ ảo có thể ở nhiều trạng thái

Không phải mọi vùng địa chỉ ảo đều có cùng cách quản lý. Ví dụ:

- **Reserved:** địa chỉ được dành chỗ để dùng sau, nhưng chưa nhất thiết có backing store hoặc trang vật lý.
- **Committed/allocated:** hệ thống đã chấp nhận một mức cam kết cấp phát theo chính sách của nó; trang vẫn có thể chưa resident.
- **Resident:** nội dung trang đang có trong RAM.
- **Swapped/pagefile-backed:** nội dung trang được giữ trong vùng hoán đổi khi không resident.
- **File-backed but not resident:** trang có thể được đọc lại từ tệp hoặc nguồn backing khi được truy cập.
- **Unmapped/invalid:** địa chỉ không có ánh xạ hợp lệ trong ngữ cảnh hiện tại.

Tên gọi và sự phân biệt reserved/committed khác nhau giữa hệ điều hành. Đừng giả định mọi hệ thống có đúng cùng tập trạng thái hoặc cùng API.

Sơ đồ khái niệm:

```mermaid
flowchart TD
    A["Vùng địa chỉ ảo của tiến trình"] --> B{"Trang đã được truy cập / có backing?"}
    B -->|"Chưa cấp hoặc chưa chạm"| C["Reserved / chưa resident"]
    B -->|"Có"| D{"Trang hiện ở đâu?"}
    D -->|"RAM"| E["Resident page"]
    D -->|"Vùng swap/pagefile"| F["Swapped page"]
    D -->|"Tệp backing"| G["File-backed, có thể đọc lại"]
    E -->|"Bị thu hồi theo chính sách"| H["Reclaim / writeback / swap-out"]
    H --> F
    H --> G
    F -->|"Truy cập lại"| I["Swap-in vào RAM"]
    G -->|"Truy cập lại"| J["Đọc/nạp trang từ tệp"]
    I --> E
    J --> E
```

Sơ đồ mô tả những đường đi thường gặp, không phải mọi trang đều đi qua tất cả trạng thái. Trang mã sạch từ executable có thể được đọc lại từ tệp; trang anonymous đã thay đổi có thể cần swap; trang chưa từng được chạm có thể chưa cần RAM.

## 3. Trang anonymous và trang file-backed

Để hiểu swap, cần phân biệt nguồn backing của trang.

### 3.1. Anonymous memory

**Anonymous memory** là vùng bộ nhớ không có một tệp thông thường làm nguồn nội dung trực tiếp. Ví dụ gồm heap, stack và một số vùng cấp phát riêng.

Khi một trang anonymous được tạo, hệ điều hành có thể cấp trang RAM khi tiến trình thực sự truy cập. Nếu trang đã thay đổi và sau đó bị thu hồi khỏi RAM, hệ thống có thể cần lưu nội dung vào swap/pagefile để khôi phục chính xác khi tiến trình truy cập lại.

### 3.2. File-backed memory

**File-backed memory** là trang có nội dung gắn với tệp hoặc đối tượng backing khác. Ví dụ:

- Trang mã của executable hoặc thư viện.
- Tệp được memory-map.
- Dữ liệu tệp được hệ điều hành giữ trong page cache.

Nếu trang file-backed sạch và có thể đọc lại từ nguồn backing, hệ điều hành thường có thể loại trang khỏi RAM mà không cần ghi nội dung sang swap. Khi cần, trang được đọc lại từ tệp.

Nếu trang file-backed đã bị thay đổi theo chế độ mapping cho phép ghi, hệ thống có thể cần writeback về tệp trước khi thu hồi. Chi tiết phụ thuộc chế độ ánh xạ và hệ thống tệp.

| Loại trang | Ví dụ | Khi bị thu hồi khỏi RAM |
| --- | --- | --- |
| Anonymous | Heap, stack, buffer riêng | Có thể ghi nội dung sang swap/pagefile |
| File-backed sạch | Trang mã thư viện, trang tệp chưa sửa | Có thể loại bỏ và đọc lại từ tệp |
| File-backed đã sửa | Trang mapping có thay đổi | Có thể cần writeback trước khi thu hồi |
| Shared memory | Vùng trao đổi giữa tiến trình | Phụ thuộc loại backing và cơ chế chia sẻ |

Không nên kết luận mọi trang bị đẩy khỏi RAM đều nằm trong swap. Một phần có thể được loại bỏ vì có thể dựng lại từ tệp hoặc nguồn dữ liệu khác.

## 4. RSS, PSS và working set

### 4.1. RSS

**Resident Set Size** là lượng trang resident được quy cho một tiến trình theo cách đo của hệ điều hành/công cụ. RSS hữu ích để theo dõi mức bộ nhớ vật lý mà tiến trình đang giữ trong góc nhìn riêng của nó.

Hạn chế quan trọng: nếu hai tiến trình cùng ánh xạ một trang thư viện dùng chung, RSS của mỗi tiến trình có thể đều tính trang đó. Khi cộng RSS, tổng có thể lớn hơn lượng RAM thực tế được các trang đó chiếm.

### 4.2. PSS

**Proportional Set Size (PSS)** là chỉ số được một số hệ thống cung cấp, phân bổ phần trang dùng chung theo tỷ lệ giữa các tiến trình đang chia sẻ. Ví dụ, nếu một trang vật lý được bốn tiến trình chia sẻ, mỗi tiến trình có thể được tính một phần tư trang đó trong PSS.

PSS giúp ước lượng phần bộ nhớ resident được phân bổ công bằng hơn khi có nhiều trang chia sẻ. Không phải mọi hệ điều hành hoặc công cụ đều cung cấp chỉ số này.

### 4.3. Working set

**Working set** thường chỉ tập trang đang resident và được quy cho tiến trình theo một định nghĩa/cửa sổ đo cụ thể của hệ điều hành. Trên một số nền tảng, working set là chỉ số có thể quan sát trực tiếp; trên nền tảng khác, thuật ngữ có thể được dùng trong phân tích bộ nhớ theo mô hình khác.

Working set thay đổi theo workload. Khi chương trình chuyển sang xử lý một tập dữ liệu mới, working set có thể tăng; khi vùng dữ liệu cũ không còn được truy cập, một phần trang có thể được thu hồi.

### 4.4. Ví dụ về đếm trùng trang chia sẻ

Giả sử:

- Tiến trình A có 100 MB trang riêng resident và chia sẻ 40 MB trang với B.
- Tiến trình B có 60 MB trang riêng resident và cùng chia sẻ 40 MB đó với A.

Nếu RSS tính toàn bộ trang chia sẻ cho từng tiến trình:

| Chỉ số | Tiến trình A | Tiến trình B | Tổng cộng |
| --- | ---: | ---: | ---: |
| Trang riêng | 100 MB | 60 MB | 160 MB |
| Trang chia sẻ được tính vào RSS | 40 MB | 40 MB | 80 MB |
| RSS | 140 MB | 100 MB | 240 MB |

Nhưng lượng trang vật lý thực tế của nhóm là **100 + 60 + 40 = 200 MB**, không phải 240 MB. Nếu hai tiến trình chia sẻ ngang nhau, PSS có thể phân bổ 20 MB cho mỗi bên:

| Chỉ số | Tiến trình A | Tiến trình B | Tổng cộng |
| --- | ---: | ---: | ---: |
| Trang riêng | 100 MB | 60 MB | 160 MB |
| Phần trang chia sẻ theo tỷ lệ | 20 MB | 20 MB | 40 MB |
| PSS | 120 MB | 80 MB | 200 MB |

Đây là ví dụ đơn giản với một nhóm hai tiến trình; thực tế có thể có nhiều tiến trình, nhiều mapping và các chính sách tính khác nhau.

## 5. Swap/pagefile hoạt động như thế nào?

Khi hệ thống cần RAM cho công việc khác, kernel có thể chọn những trang ít có khả năng được truy cập sớm để thu hồi. Với trang anonymous cần giữ nội dung, hệ thống có thể ghi dữ liệu ra vùng swap/pagefile. Khi tiến trình truy cập lại, trang cần được đưa về RAM.

### 5.1. Swap-out

Quá trình khái quát:

1. Hệ thống phát hiện áp lực bộ nhớ hoặc có nhu cầu thu hồi RAM.
2. Kernel chọn trang có thể thu hồi theo chính sách.
3. Nếu trang có nội dung cần bảo toàn và không có backing file phù hợp, kernel ghi nội dung ra vùng swap/pagefile.
4. Kernel cập nhật trạng thái ánh xạ và quản lý frame RAM.
5. Frame vật lý có thể được sử dụng cho trang hoặc công việc khác.

### 5.2. Swap-in

Khi chương trình truy cập trang đã bị swap-out:

1. CPU phát sinh page fault vì trang không resident.
2. Kernel xác định trang cần lấy từ swap/pagefile.
3. Kernel tìm hoặc cấp frame vật lý.
4. Nội dung được đọc trở lại RAM.
5. Bảng trang và trạng thái liên quan được cập nhật.
6. Lệnh gây fault được tiếp tục theo cơ chế của hệ thống.

Sơ đồ:

```mermaid
sequenceDiagram
    participant P as Tiến trình
    participant MM as Bộ quản lý bộ nhớ
    participant R as RAM
    participant S as Swap / pagefile
    P->>R: Truy cập trang resident
    MM->>MM: Chọn trang cần thu hồi
    MM->>S: Ghi nội dung trang anonymous ra swap
    MM->>R: Thu hồi frame
    Note over P,S: Sau đó tiến trình truy cập lại trang
    P->>MM: Truy cập virtual address
    MM->>S: Đọc trang đã swap
    S-->>R: Nạp nội dung vào frame
    MM-->>P: Cập nhật ánh xạ và tiếp tục
```

Đây là luồng khái quát. Hệ điều hành có thể dùng nhiều thuật toán, nén bộ nhớ, page cache hoặc cơ chế ghi/đọc nền; không phải mọi trang đều được swap-out ngay khi có áp lực.

## 6. Page reclaim: thu hồi RAM không nhất thiết phải swap

**Page reclaim** là nhóm cơ chế hệ điều hành dùng để lấy lại frame RAM từ những trang có thể thu hồi. Swap chỉ là một trong các khả năng.

Các nguồn RAM có thể thu hồi:

- Trang file-backed sạch có thể bị loại khỏi RAM vì có thể đọc lại từ tệp.
- Trang file-backed đã sửa có thể được ghi trả về tệp trước khi loại.
- Một số trang anonymous có thể được ghi sang swap/pagefile.
- Cache có thể bị giảm hoặc loại bỏ theo chính sách.
- Trang không còn được tham chiếu có thể được thu hồi khi đủ điều kiện.

Điều này giải thích vì sao hệ thống có thể có nhiều RAM được dùng cho page cache nhưng vẫn còn khả năng cấp phát cho ứng dụng: cache sạch thường có thể được thu hồi khi cần. **RAM đang được sử dụng không đồng nghĩa toàn bộ RAM đã bị ứng dụng chiếm giữ không thể giải phóng.**

### 6.1. Clean page và dirty page

- **Clean page:** nội dung trong RAM khớp với backing store hoặc nguồn có thể dựng lại. Trang có thể được loại khỏi RAM mà không cần ghi nội dung mới.
- **Dirty page:** trang đã bị thay đổi so với backing store. Trước khi thu hồi, hệ thống có thể cần writeback về tệp hoặc ghi sang swap tùy loại trang.

Không phải mọi trang dirty đều đi vào swap. Một trang file-backed dirty thường được ghi trả về tệp; một trang anonymous dirty có thể cần swap/pagefile nếu hệ thống muốn thu hồi RAM mà vẫn giữ nội dung.

## 7. Áp lực bộ nhớ và điều gì xảy ra khi RAM thiếu

**Memory pressure** xuất hiện khi nhu cầu giữ trang resident tăng cao so với lượng RAM khả dụng và khả năng thu hồi. Hệ điều hành có thể phản ứng bằng cách:

- Thu hồi page cache và các trang file-backed sạch.
- Ghi các trang anonymous ít hoạt động sang swap/pagefile.
- Nén một số trang trong RAM nếu nền tảng hỗ trợ.
- Làm chậm cấp phát hoặc chờ tài nguyên.
- Từ chối cấp phát hoặc kết thúc tiến trình theo chính sách khi không thể đáp ứng.

### 7.1. Commit và overcommit

Một số hệ điều hành phân biệt **virtual allocation** với **commitment** — mức bộ nhớ mà hệ thống đã cam kết có khả năng đáp ứng theo chính sách của nó.

Ví dụ, một tiến trình có thể đặt trước vùng địa chỉ ảo rất lớn mà chưa chạm vào các trang. Hệ điều hành có thể cho phép việc đặt trước vì chưa phải toàn bộ vùng đó cần RAM hoặc backing ngay lập tức.

**Overcommit** là chính sách cho phép tổng yêu cầu/cam kết ảo vượt một số giới hạn tài nguyên vật lý hoặc backing hiện có, dựa trên giả định không phải mọi vùng đều được sử dụng cùng lúc. Nếu giả định không đúng, hệ thống có thể gặp áp lực lớn và phải từ chối cấp phát hoặc kích hoạt cơ chế xử lý thiếu bộ nhớ.

Các khái niệm reserve, commit, commit limit và overcommit khác nhau giữa hệ điều hành. Không nên dùng một con số virtual size để suy ra chính xác lượng bộ nhớ hệ thống đã cam kết.

### 7.2. Thrashing

**Thrashing** xảy ra khi hệ thống dành quá nhiều thời gian thu hồi, ghi trang ra lưu trữ và nạp trang trở lại, trong khi công việc hữu ích tiến triển rất ít.

Một chu kỳ điển hình:

1. Tập trang đang hoạt động vượt khả năng giữ trong RAM.
2. Hệ điều hành thu hồi một số trang để cấp frame cho trang khác.
3. Chương trình sớm truy cập lại những trang vừa bị thu hồi.
4. Hệ thống phải nạp chúng trở lại, có thể lại đẩy trang khác ra.
5. I/O paging tăng, độ trễ tăng và throughput giảm.

Thrashing có thể làm CPU không bận tính toán nhiều nhưng ứng dụng vẫn rất chậm vì thường xuyên chờ I/O bộ nhớ.

### 7.3. Hết bộ nhớ và OOM

Khi không thể đáp ứng yêu cầu bộ nhớ, hệ điều hành có thể:

- Trả lỗi cấp phát cho ứng dụng.
- Từ chối commit hoặc ánh xạ mới.
- Kích hoạt cơ chế chọn tiến trình để kết thúc, ví dụ một OOM killer trên một số hệ thống.
- Giới hạn hoặc kết thúc tiến trình vượt quota/cgroup/job limit.

Hành vi chính xác tùy OS và cấu hình. **Không phải cứ swap đầy là toàn bộ máy lập tức dừng**, và cũng không phải mọi lỗi cấp phát đều do swap cạn. Có thể còn nguyên nhân như giới hạn tiến trình, phân mảnh vùng địa chỉ, quota container hoặc giới hạn allocator.

## 8. Đọc số liệu bộ nhớ đúng cách

Khi quan sát tiến trình hoặc máy chủ, cần biết công cụ đang báo đại lượng nào.

| Chỉ số | Ý nghĩa thường gặp | Cảnh báo khi diễn giải |
| --- | --- | --- |
| Virtual size / VSize | Tổng vùng địa chỉ ảo theo định nghĩa công cụ | Có thể gồm vùng reserve, mapping và trang chưa resident |
| RSS / resident set | Trang resident được tính cho tiến trình | Có thể đếm trùng trang chia sẻ khi cộng nhiều tiến trình |
| PSS | Phân bổ tỷ lệ trang chia sẻ | Không phải nền tảng nào cũng có; cách tính cần xem tài liệu |
| Private dirty | Trang riêng đã thay đổi | Có thể khó thu hồi nếu chưa có backing phù hợp |
| Shared clean | Trang sạch đang được chia sẻ | Có thể được nhiều tiến trình dùng chung và dễ thu hồi hơn |
| Swap usage | Lượng trang của tiến trình đang được giữ trong swap/pagefile theo công cụ | Không cho biết toàn bộ áp lực RAM hoặc tần suất swap-in/out |
| Page faults | Số lần truy cập cần xử lý fault | Cần phân biệt minor/major hoặc loại fault theo OS |
| Commit charge | Mức bộ nhớ đã cam kết theo chính sách hệ thống | Không tương đương RSS hay RAM đang resident |

### 8.1. Minor và major page fault

Trên một số hệ thống, page fault được phân loại:

- **Minor/soft fault:** cần xử lý ánh xạ hoặc trạng thái nhưng không phải đọc dữ liệu từ thiết bị lưu trữ, ví dụ trang đã có sẵn trong RAM nhưng chưa được ánh xạ vào tiến trình theo cách cần thiết.
- **Major/hard fault:** cần thao tác I/O để lấy dữ liệu từ lưu trữ, chẳng hạn đọc trang từ tệp hoặc swap.

Tên gọi và cách đếm khác nhau giữa nền tảng/công cụ. Một major fault không nhất thiết là lỗi chương trình; nó có thể là hoạt động paging bình thường. Nhưng số major fault cao và liên tục có thể làm tăng độ trễ.

### 8.2. Swap usage không nói hết hiệu năng

Một máy có swap usage khác 0 không nhất thiết đang gặp vấn đề. Một số trang ít dùng có thể đã được đưa ra swap từ trước và không bị truy cập lại. Ngược lại, máy chưa dùng swap nhưng RAM gần cạn và liên tục thu hồi cache cũng có thể chịu memory pressure.

Để đánh giá, cần xem đồng thời:

- RAM khả dụng và xu hướng resident.
- Tốc độ swap-in/swap-out hoặc paging I/O.
- Major page fault và thời gian chờ I/O.
- Working set của tiến trình và loại workload.
- Hàng đợi, độ trễ và throughput của ứng dụng.
- Giới hạn bộ nhớ của máy ảo/container/job.

## 9. Ví dụ số: virtual size lớn nhưng RSS nhỏ hơn

Giả sử một tiến trình có các vùng sau (số liệu minh họa):

| Vùng | Kích thước địa chỉ ảo | Trang resident | Trang đang swap hoặc có thể đọc lại |
| --- | ---: | ---: | ---: |
| Executable và thư viện | 500 MB | 180 MB | Phần còn lại có thể chưa được nạp hoặc đọc lại từ tệp |
| Heap anonymous | 1.200 MB | 350 MB | 100 MB đang được giữ trong swap |
| Stack và dữ liệu riêng khác | 300 MB | 120 MB | Phần chưa chạm hoặc đã thu hồi |
| Mapping tệp | 2.000 MB | 150 MB | Phần lớn chưa resident; có thể đọc lại từ tệp |
| **Tổng** | **4.000 MB** | **800 MB** | **100 MB swap** |

Trong ví dụ:

- Virtual size là 4.000 MB theo phạm vi vùng địa chỉ được liệt kê.
- RSS xấp xỉ 800 MB theo giả định các trang được tính cho tiến trình.
- Swap usage là 100 MB.
- Không thể cộng 4.000 + 800 + 100 MB để gọi đó là tổng bộ nhớ vật lý mà tiến trình đang dùng; các đại lượng mô tả các trạng thái khác nhau.

Nếu tiến trình truy cập một trang heap đang swap, hệ điều hành cần đưa trang đó trở lại RAM. RSS có thể tăng sau khi swap-in. Nếu truy cập một trang mapping tệp chưa resident, hệ thống có thể đọc trang từ tệp thay vì swap.

## 10. Điều gì xảy ra khi một tiến trình ít được sử dụng?

Giả sử máy đang chạy nhiều ứng dụng nhưng một tiến trình không được truy cập trong thời gian dài. Hệ điều hành có thể thu hồi một phần trang của tiến trình đó để dành RAM cho tiến trình hoạt động hơn.

Khi người dùng quay lại:

1. Một số trang vẫn resident và truy cập nhanh.
2. Trang file-backed có thể được đọc lại từ tệp.
3. Trang anonymous đã swap có thể phải đọc từ swap/pagefile.
4. Trang chưa từng được cấp hoặc chưa chạm có thể được cấp khi truy cập lần đầu.
5. Một số trang có thể lại bị thu hồi nếu áp lực bộ nhớ tiếp tục cao.

Đó là lý do ứng dụng vừa được chuyển về foreground có thể phản hồi chậm trong một khoảng thời gian: working set cần được nạp lại. Hiện tượng này khác với việc chương trình phải khởi động lại hoàn toàn.

## 11. Cách giảm áp lực bộ nhớ trong phần mềm

Một runtime hoặc ứng dụng có thể giảm áp lực bộ nhớ bằng cách:

- Giới hạn cache và hàng đợi thay vì giữ dữ liệu vô hạn.
- Giải phóng buffer, mapping và handle khi không còn cần.
- Đọc dữ liệu theo luồng hoặc theo lô nhỏ thay vì nạp toàn bộ tệp lớn.
- Chỉ chạm hoặc khởi tạo vùng dữ liệu khi cần.
- Giảm số bản sao của payload; dùng shared memory hoặc zero-copy khi lợi ích đủ lớn và giao thức an toàn.
- Giới hạn số tác vụ đồng thời để không tạo quá nhiều working set cùng lúc.
- Dùng cấu trúc dữ liệu có locality tốt để giảm số trang hoạt động.
- Theo dõi bộ nhớ riêng và bộ nhớ chia sẻ, không chỉ một chỉ số RSS.
- Đặt giới hạn hợp lý cho container, worker hoặc tiến trình và kiểm thử khi gần giới hạn.

Tối ưu bộ nhớ cần giữ cân bằng. Cache quá nhỏ có thể làm tăng I/O; cache quá lớn có thể đẩy trang hữu ích khác ra khỏi RAM. Giải phóng dữ liệu quá sớm có thể làm tăng cấp phát và tính toán lại. Nên đo theo workload thực tế.

## 12. Chẩn đoán sự cố liên quan đến virtual memory và swap

| Triệu chứng | Khả năng cần kiểm tra | Câu hỏi chẩn đoán |
| --- | --- | --- |
| Virtual size tăng nhưng RSS gần như không đổi | Vùng reserve, mapping lớn, lazy allocation | Có bao nhiêu trang thực sự được chạm? Vùng nào chỉ đặt trước? |
| RSS tăng liên tục | Heap, cache, mapping, rò rỉ tài nguyên | Trang riêng hay trang chia sẻ tăng? Có dữ liệu được giữ có chủ đích? |
| Swap usage cao nhưng máy vẫn phản hồi tốt | Trang ít dùng đã được swap-out từ trước | Có swap-in/out hiện tại không? Workload có truy cập lại các trang đó không? |
| Swap-in/out tăng mạnh | Working set vượt RAM hoặc workload thay đổi liên tục | Có thrashing? Có tiến trình nào làm tăng working set? |
| Major page fault tăng | Nạp trang từ tệp hoặc swap | Fault đến từ file-backed hay anonymous? Độ trễ I/O bao nhiêu? |
| Cấp phát thất bại dù còn RAM | Commit limit, quota, không gian ảo, phân mảnh hoặc allocator | Lỗi xảy ra ở lớp nào? Tiến trình/container có giới hạn riêng không? |
| Một ứng dụng chậm sau thời gian idle | Working set đã bị thu hồi | Có nhiều trang cần swap-in hoặc đọc lại từ tệp không? |
| OOM kill hoặc process termination | Memory pressure, giới hạn cgroup/job, commit | Tiến trình nào vượt giới hạn? Bộ nhớ tăng do đâu? |

### Quy trình phân tích

1. **Ghi rõ chỉ số và công cụ:** virtual size, RSS, PSS, working set, swap, commit hay page fault.
2. **Quan sát xu hướng theo thời gian:** một ảnh chụp đơn lẻ không cho biết trang đang được swap liên tục hay chỉ nằm yên trong swap.
3. **Tách trang riêng và chia sẻ:** kiểm tra shared mapping, thư viện và PSS nếu có.
4. **Xác định nguồn backing:** anonymous, file-backed, shared memory hoặc vùng đặc thù.
5. **Đối chiếu với workload:** số request, kích thước dữ liệu, số worker, cache, queue và thời điểm ứng dụng trở lại hoạt động.
6. **Kiểm tra giới hạn:** RAM máy, swap/pagefile, commit limit, container quota và giới hạn tiến trình.
7. **Tìm nguyên nhân gốc:** allocation tăng, cache không giới hạn, dữ liệu bị giữ, working set quá lớn hay workload vượt khả năng máy.

Không nên kết luận “rò rỉ bộ nhớ” chỉ vì RSS tăng; tăng có thể do cache, warm-up hoặc working set mở rộng. Cần xem liệu bộ nhớ có tiếp tục tăng không kiểm soát, có thể thu hồi không và có tương quan với tải hay không.

## 13. Những trường hợp không có swap

Không phải hệ thống nào cũng có swap/pagefile:

- Một số máy chủ hoặc container được cấu hình không cho swap.
- Thiết bị nhúng có thể chỉ có RAM và flash với chính sách bộ nhớ cố định.
- Hệ thống thời gian thực có thể tránh paging để giữ độ trễ dự đoán được.
- Một số môi trường có thể dùng nén bộ nhớ hoặc cơ chế thu hồi khác.

Khi không có swap, hệ thống vẫn có thể thu hồi trang file-backed sạch, giảm cache, từ chối cấp phát hoặc kết thúc tiến trình khi thiếu RAM. Không có swap không có nghĩa mọi vùng virtual memory đều phải resident; các trang chưa chạm vẫn có thể chưa được cấp frame.

Trong hệ thống thời gian thực, việc một trang bị đưa ra lưu trữ rồi phải đọc lại có thể gây độ trễ không phù hợp. Vì vậy, phần mềm có yêu cầu thời gian nghiêm ngặt thường cần thiết kế bộ nhớ và chính sách khóa trang/giới hạn cấp phát theo khả năng nền tảng.

## 14. Những nhầm lẫn thường gặp

**“Virtual size là lượng RAM tiến trình đang dùng.”** Không đúng. Virtual size mô tả vùng địa chỉ; nhiều trang có thể chưa resident hoặc chỉ được reserve.

**“RSS là toàn bộ bộ nhớ riêng của tiến trình.”** Không đúng. RSS thường có thể tính cả trang chia sẻ; PSS hoặc chỉ số riêng có thể phù hợp hơn khi phân bổ chi phí.

**“Swap usage cao luôn có nghĩa máy đang chậm.”** Không nhất thiết. Trang ít dùng có thể nằm trong swap mà không tạo I/O liên tục. Cần xem swap-in/out và độ trễ thực tế.

**“Mọi trang bị loại khỏi RAM đều được ghi vào swap.”** Không đúng. Trang file-backed sạch có thể được đọc lại từ tệp; cache có thể bị loại bỏ.

**“Page fault là lỗi chương trình.”** Không đúng. Fault có thể là cơ chế bình thường để nạp trang, thực hiện COW hoặc xử lý memory mapping.

**“Còn RAM trống thì cấp phát chắc chắn thành công.”** Không đúng. Còn phải xét không gian địa chỉ, commit policy, quota, quyền, phân mảnh và giới hạn allocator.

**“Không có swap thì không thể có virtual memory.”** Không đúng. Virtual memory và swap là hai khái niệm riêng; hệ thống có thể dùng ánh xạ ảo mà không có vùng hoán đổi.

## 15. Tự kiểm tra

**Câu 1.** Một tiến trình có virtual size 8 GB nhưng RSS 900 MB. Có mâu thuẫn không?

**Trả lời:** Không. Vùng địa chỉ ảo có thể lớn hơn nhiều so với số trang hiện đang resident; một số vùng có thể chưa được chạm, được reserve hoặc file-backed.

**Câu 2.** RSS của hai tiến trình đều tính cùng một trang thư viện 20 MB. Cộng hai RSS có thể tính trang đó bao nhiêu lần?

**Trả lời:** Có thể hai lần. Trang vật lý chỉ tồn tại một bản dùng chung nhưng RSS của mỗi tiến trình có thể đều tính toàn bộ trang.

**Câu 3.** Một trang mã thư viện sạch bị thu hồi khỏi RAM. Hệ điều hành có nhất thiết phải ghi nó vào swap không?

**Trả lời:** Không. Nếu có thể đọc lại từ tệp thư viện, hệ thống có thể loại trang và nạp lại khi cần.

**Câu 4.** Một trang heap anonymous đã thay đổi bị swap-out. Khi chương trình truy cập lại, điều gì có thể xảy ra?

**Trả lời:** Page fault có thể khiến kernel đọc trang từ swap/pagefile vào frame RAM, cập nhật ánh xạ rồi tiếp tục lệnh truy cập.

**Câu 5.** Máy có swap usage 2 GB nhưng swap-in/out hiện tại gần bằng không. Có thể kết luận máy đang thrashing không?

**Trả lời:** Không. Lượng swap đang chiếm chỗ không nói lên tốc độ paging hiện tại. Thrashing cần xem hoạt động paging liên tục và tác động tới tiến triển ứng dụng.

**Câu 6.** Một máy không cấu hình swap có còn dùng bộ nhớ ảo không?

**Trả lời:** Có thể. Hệ thống vẫn có thể ánh xạ địa chỉ ảo, phân trang, dùng file-backed mapping và thu hồi trang sạch mà không cần swap.

**Ghi nhớ:** **Virtual size** cho biết phạm vi địa chỉ; **resident memory** cho biết các trang đang nằm trong RAM; **swap/pagefile** giữ một số trang đã được đưa khỏi RAM để có thể khôi phục. Muốn hiểu áp lực bộ nhớ, cần phân biệt trang anonymous với file-backed, RSS với PSS, swap usage với tốc độ paging và working set với vùng địa chỉ đã đặt trước. Các đại lượng này giúp phân tích đúng hiệu năng và hành vi bộ nhớ trong runtime của chương trình/phần mềm nói chung.
