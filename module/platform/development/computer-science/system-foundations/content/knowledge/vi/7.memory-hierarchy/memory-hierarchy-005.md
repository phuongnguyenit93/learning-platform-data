# Chính sách thay thế, ghi xuyên, ghi trả và cấp phát khi ghi

Cache giữ các bản sao dữ liệu gần CPU để giảm thời gian truy cập trung bình. Vì dung lượng cache hữu hạn, hệ thống phải quyết định **giữ cache line nào và loại line nào khi cần chỗ trống**. Khi CPU ghi dữ liệu, cache còn phải quyết định **khi nào cập nhật tầng bộ nhớ thấp hơn** và **có đưa line mới vào cache khi ghi miss hay không**.

Ba nhóm chính sách thường được nhắc cùng nhau nhưng giải quyết ba câu hỏi khác nhau:

- **Chính sách thay thế (replacement policy):** khi một set đã đầy và cần nạp line mới, chọn line nào làm nạn nhân (*victim*)?
- **Chính sách ghi (write policy):** khi CPU ghi vào một line đang có trong cache, cập nhật tầng thấp hơn ngay hay trì hoãn?
- **Chính sách cấp phát khi ghi (write-miss allocation policy):** nếu ghi vào địa chỉ chưa có trong cache, có nạp line đó vào cache hay ghi thẳng xuống tầng thấp hơn?

Bài này thuộc chương **Phân cấp bộ nhớ** trong lộ trình nền tảng hệ thống máy tính. Người học sẽ hiểu các chính sách LRU, FIFO, LFU và những biến thể phần cứng; phân biệt write-through với write-back; phân biệt write-allocate với no-write-allocate; theo dõi dirty bit và chi phí eviction; rồi lựa chọn chính sách phù hợp với workload.

## 1. Vì sao cache cần chính sách?

Cache lưu dữ liệu theo **cache line**, không chỉ từng byte riêng lẻ. Khi CPU truy cập một địa chỉ, bộ điều khiển cache xác định line chứa địa chỉ đó. Nếu line có trong cache thì xảy ra hit; nếu không có thì xảy ra miss và hệ thống cần lấy dữ liệu từ tầng thấp hơn.

Trong cache set-associative, mỗi địa chỉ ánh xạ tới một set và có thể nằm ở một trong nhiều way của set đó. Nếu set còn way trống, line mới có thể được đặt vào way trống. Nếu tất cả way đã được sử dụng, cache phải chọn một line để thay thế.

~~~mermaid
flowchart TD
    A["CPU yêu cầu địa chỉ"] --> B{"Cache hit?"}
    B -->|"Có"| C["Đọc hoặc ghi line hiện có"]
    B -->|"Không"| D["Cache miss"]
    D --> E{"Set còn way trống?"}
    E -->|"Có"| F["Nạp line vào way trống"]
    E -->|"Không"| G["Chọn victim theo replacement policy"]
    G --> H["Xử lý victim: bỏ hoặc ghi trả nếu dirty"]
    H --> F
~~~

**Replacement policy** quyết định lựa chọn victim trong set. **Write policy** quyết định cách một lần ghi được lan xuống tầng dưới. **Write allocation** quyết định hành vi khi ghi miss. Ba quyết định này có liên quan đến cùng một lần truy cập nhưng không thể dùng thay thế tên gọi cho nhau.

## 2. Ánh xạ cache và phạm vi lựa chọn victim

Trước khi nói về thay thế, cần phân biệt ba kiểu tổ chức cache:

- **Direct-mapped:** mỗi block bộ nhớ chỉ ánh xạ vào đúng một line cache. Khi địa chỉ mới ánh xạ tới line đang có dữ liệu, line cũ bị thay thế theo vị trí cố định; không có lựa chọn giữa nhiều way.
- **Set-associative:** mỗi block ánh xạ tới một set và có thể nằm trong một trong \(N\) way của set. Khi set đầy, replacement policy chọn một way.
- **Fully associative:** block có thể nằm ở bất kỳ line nào trong cache. Khi cache đầy, policy chọn một line trên toàn cache.

~~~mermaid
flowchart LR
    subgraph DM["Direct-mapped"]
        D0["Set 0: 1 way"]
        D1["Set 1: 1 way"]
    end
    subgraph SA["4-way set-associative"]
        S0["Set 0: way 0, 1, 2, 3"]
        S1["Set 1: way 0, 1, 2, 3"]
    end
    subgraph FA["Fully associative"]
        F["Một tập line có thể chứa mọi block"]
    end
~~~

Replacement policy chủ yếu có ý nghĩa khi có nhiều ứng viên trong cùng một set hoặc trong cache fully associative. Với direct-mapped, vị trí victim đã được quyết định bởi ánh xạ địa chỉ.

Một địa chỉ thường được chia thành các trường:

\[
\text{Address}=\text{Tag}\;|\;\text{Set index}\;|\;\text{Block offset}.
\]

Tag xác định block bộ nhớ; set index chọn set; block offset chọn byte bên trong cache line. Khi một line được nạp, cache lưu tag cùng các bit trạng thái như valid và dirty.

## 3. Chính sách thay thế là gì?

Khi set đầy, cache cần chọn line nào có khả năng ít được dùng trong tương lai để nhường chỗ cho line mới. Phần cứng không biết chính xác tương lai, vì vậy replacement policy dùng lịch sử truy cập hoặc một quy tắc xấp xỉ.

Một số chính sách thường gặp:

- **LRU (Least Recently Used):** thay line lâu nhất chưa được truy cập.
- **FIFO (First In, First Out):** thay line đã được đưa vào cache sớm nhất.
- **LFU (Least Frequently Used):** thay line có số lần truy cập thấp nhất trong cửa sổ hoặc từ lúc bắt đầu theo dõi.
- **Random:** chọn một way ngẫu nhiên.
- **Pseudo-LRU (PLRU):** dùng một lượng bit trạng thái nhỏ để xấp xỉ LRU.
- **RRIP (Re-Reference Interval Prediction):** dự đoán khoảng cách tới lần tái sử dụng tiếp theo để tránh giữ quá lâu các line chỉ được quét một lần.

Các thuật toán có thể khác nhau về metadata, độ phức tạp, năng lượng và khả năng thích ứng. Không có policy tốt nhất cho mọi workload.

## 4. LRU — thay line ít được dùng gần đây nhất

LRU dựa trên giả định **temporal locality**: dữ liệu vừa được truy cập có khả năng được truy cập lại sớm. Khi cần thay thế, line có thời điểm truy cập gần nhất xa nhất sẽ bị loại.

Ví dụ một set có 3 way, ban đầu rỗng. Xét chuỗi truy cập A, B, C, A, D:

| Bước | Truy cập | Kết quả | Thứ tự từ MRU tới LRU sau bước |
|---:|---|---|---|
| 1 | A | Miss, nạp A | A |
| 2 | B | Miss, nạp B | B, A |
| 3 | C | Miss, nạp C | C, B, A |
| 4 | A | Hit, đưa A lên đầu | A, C, B |
| 5 | D | Miss, thay B | D, A, C |

Ở bước 4, A được dùng lại nên trở thành MRU (*Most Recently Used*). Khi D tới, B là line ít được dùng gần đây nhất nên bị thay thế.

~~~mermaid
flowchart LR
    A1["A, B, C"] --> A2["Truy cập A"]
    A2 --> A3["Thứ tự: A, C, B"]
    A3 --> A4["Truy cập D"]
    A4 --> A5["Evict B"]
    A5 --> A6["Còn D, A, C"]
~~~

LRU hữu ích khi workload có tính cục bộ theo thời gian. Tuy nhiên, một vòng quét tuần tự qua vùng dữ liệu lớn hơn cache có thể đẩy các line hữu ích ra ngoài dù chúng sẽ được dùng lại sau đó. Đây là hiện tượng *scan pollution*.

## 5. FIFO — thay line được nạp sớm nhất

FIFO không quan tâm line nào vừa được truy cập. Nó chỉ theo dõi thứ tự nạp vào cache. Line vào trước sẽ bị thay trước khi cần chỗ trống, kể cả khi line đó vừa được truy cập gần đây.

Với cùng chuỗi A, B, C, A, D trong set 3 way:

| Bước | Truy cập | Kết quả | Thứ tự tuổi nạp từ cũ tới mới |
|---:|---|---|---|
| 1 | A | Miss | A |
| 2 | B | Miss | A, B |
| 3 | C | Miss | A, B, C |
| 4 | A | Hit, thứ tự FIFO không đổi | A, B, C |
| 5 | D | Miss, thay A | B, C, D |

Ở bước 5, FIFO loại A dù A vừa được truy cập ở bước 4. Đây là điểm khác biệt với LRU.

FIFO đơn giản, dễ triển khai, nhưng không phản ánh tần suất hay độ gần đây của truy cập. Trong một số chuỗi tham chiếu, tăng số frame có thể làm số page fault tăng; hiện tượng này được gọi là **Belady's anomaly** trong một số mô hình thay trang FIFO.

## 6. LFU, Random và các policy xấp xỉ

**LFU** ưu tiên giữ line có tần suất truy cập cao. Nếu một line từng rất nóng nhưng workload đã đổi, bộ đếm tích lũy có thể khiến line đó được giữ quá lâu. Các triển khai có thể dùng aging hoặc cửa sổ đếm để giảm ảnh hưởng lịch sử cũ.

**Random** chọn victim ngẫu nhiên trong các way hợp lệ. Dù có vẻ đơn giản, random có thể hoạt động khá tốt trong một số workload và tránh một số mẫu xung đột lặp lại. Nó cũng cần ít trạng thái theo dõi lịch sử hơn LRU chính xác.

**Pseudo-LRU** xấp xỉ thứ tự gần đây bằng cây bit hoặc metadata nhỏ. LRU chính xác trong một set có nhiều way có thể tốn chi phí cập nhật trạng thái ở mỗi hit; PLRU giảm chi phí nhưng đôi lúc chọn victim khác với LRU thật.

**RRIP** gán một giá trị dự đoán tái sử dụng cho mỗi line. Line được dự đoán còn lâu mới dùng lại có thể được chọn làm victim. Một số biến thể RRIP hữu ích khi workload quét nhiều dữ liệu một lần và làm ô nhiễm cache.

Các CPU thương mại thường dùng chính sách riêng hoặc biến thể được tối ưu theo kích thước cache, số way, loại cache và mục tiêu năng lượng. Phần mềm thông thường không thể giả định L1, L2 hay LLC đang dùng đúng LRU.

## 7. So sánh các replacement policy

| Policy | Thông tin theo dõi | Ưu điểm | Hạn chế |
|---|---|---|---|
| LRU | Thứ tự truy cập gần đây | Tận dụng temporal locality | Metadata và cập nhật có thể tốn kém; dễ bị scan pollution |
| FIFO | Thứ tự nạp | Đơn giản, ít trạng thái | Không biết line vừa được dùng lại |
| LFU | Số lần truy cập | Giữ dữ liệu có tần suất cao | Lịch sử cũ có thể chi phối; cần aging |
| Random | Bộ chọn ngẫu nhiên | Đơn giản, tránh một số mẫu xấu | Không tận dụng trực tiếp locality |
| Pseudo-LRU | Một số bit xấp xỉ | Chi phí thấp hơn LRU chính xác | Có thể chọn victim không phải LRU thật |
| RRIP | Mức dự đoán tái sử dụng | Có thể chống scan pollution | Phức tạp hơn và cần hiệu chỉnh |

Không nên chọn policy chỉ từ tên gọi. Cần xét access pattern, kích thước working set, associativity, tỷ lệ hit/miss, chi phí miss và việc cache có được chia sẻ giữa các lõi hay không.

## 8. Chính sách ghi: write-through và write-back

Khi CPU ghi vào một địa chỉ đang có trong cache, cache phải xác định khi nào cập nhật dữ liệu ở tầng thấp hơn.

Hai chính sách cơ bản:

- **Write-through (ghi xuyên):** mỗi lần ghi vào cache đồng thời được chuyển xuống tầng thấp hơn theo thứ tự và cơ chế của hệ thống.
- **Write-back (ghi trả):** cập nhật line trong cache trước; chỉ ghi dữ liệu đã thay đổi xuống tầng thấp hơn khi line bị thay thế hoặc có thao tác đồng bộ/ghi trả phù hợp.

Trong mô hình nhiều tầng, “tầng thấp hơn” có thể là cache L2/L3 hoặc bộ điều khiển bộ nhớ, không nhất thiết là DRAM ngay lập tức.

## 9. Write-through — cập nhật tầng dưới ngay khi ghi

Với write-through, khi CPU ghi vào một line có trong cache:

1. Cache cập nhật byte hoặc word tương ứng trong line.
2. Ghi được gửi tới tầng thấp hơn.
3. Hệ thống có thể dùng write buffer để CPU không phải chờ mọi giao dịch ghi hoàn tất ngay lập tức.

~~~mermaid
sequenceDiagram
    participant CPU
    participant C as Cache
    participant L as Tầng bộ nhớ thấp hơn
    CPU->>C: Store dữ liệu mới
    C->>C: Cập nhật cache line
    C->>L: Chuyển ghi xuống tầng dưới
    L-->>C: Chấp nhận ghi / hoàn tất theo giao thức
    C-->>CPU: Store được hoàn tất theo quy tắc kiến trúc
~~~

Ưu điểm:

- Tầng dưới được cập nhật thường xuyên hơn, giảm khả năng chứa một bản sao cũ khi line bị loại khỏi cache.
- Eviction một line sạch thường không cần ghi trả dữ liệu cũ.
- Một số thiết kế dễ quản lý hơn vì không cần dirty bit cho mục đích ghi trả của cache đó.

Hạn chế:

- Nhiều thao tác ghi nhỏ có thể tạo lưu lượng lớn xuống tầng thấp hơn.
- Store có thể bị giới hạn bởi năng lực write buffer hoặc băng thông tầng dưới.
- Nếu cùng line được ghi nhiều lần liên tiếp, nhiều lần ghi xuống dưới có thể lặp lại công việc.

Write-through không có nghĩa dữ liệu đã được ghi bền vững xuống SSD hoặc thiết bị lưu trữ. Nó chỉ nói về việc cập nhật tầng bộ nhớ thấp hơn trong hierarchy cache; tính bền vững cần cơ chế riêng.

## 10. Write-back — trì hoãn ghi xuống tầng dưới

Với write-back, CPU cập nhật line trong cache. Cache đánh dấu line đó là **dirty** vì nội dung hiện tại khác với bản sao ở tầng thấp hơn. Khi line bị thay thế, cache ghi cả line dirty xuống tầng dưới trước hoặc trong quá trình hoàn tất eviction.

~~~mermaid
flowchart TD
    STORE["CPU ghi vào cache hit"] --> UPDATE["Cập nhật dữ liệu trong line"]
    UPDATE --> DIRTY["Đặt dirty bit = 1"]
    DIRTY --> KEEP["Line tiếp tục ở cache"]
    KEEP --> EVICT{"Line bị thay thế?"}
    EVICT -->|"Chưa"| KEEP
    EVICT -->|"Rồi"| CHECK{"Dirty bit = 1?"}
    CHECK -->|"Có"| WRITEBACK["Ghi line xuống tầng thấp hơn"]
    CHECK -->|"Không"| DISCARD["Có thể loại line"]
    WRITEBACK --> REUSE["Way được dùng cho line mới"]
    DISCARD --> REUSE
~~~

**Dirty bit** là trạng thái theo cache line. Nếu line chưa từng bị ghi kể từ lần nạp hoặc lần ghi trả gần nhất, nó có thể là clean. Khi line dirty bị eviction, dữ liệu mới phải được chuyển xuống tầng thấp hơn để không mất cập nhật.

Ưu điểm:

- Nhiều lần ghi lên cùng line có thể được gộp thành một lần ghi trả.
- Giảm lưu lượng ghi xuống tầng dưới nếu dữ liệu được ghi lặp lại trước khi eviction.
- CPU có thể tiếp tục làm việc trong khi write buffer xử lý các line cần ghi trả, nếu tài nguyên cho phép.

Hạn chế:

- Eviction line dirty có thể tốn thêm thời gian và băng thông.
- Tầng dưới có thể giữ dữ liệu cũ cho tới khi line được ghi trả.
- Cần theo dõi dirty state, xử lý writeback buffer và phối hợp với coherence.
- Việc ghi trả có thể dồn thành burst khi nhiều line dirty bị thay thế.

## 11. Dirty eviction và write buffer

Khi cache chọn một line làm victim:

- Nếu line **clean**, cache có thể loại nó mà không cần ghi dữ liệu trở lại tầng dưới.
- Nếu line **dirty**, cache phải chuyển dữ liệu mới xuống tầng dưới trước khi tái sử dụng nơi chứa line đó, hoặc đưa dữ liệu vào một writeback buffer để giao dịch tiếp tục bất đồng bộ.

Writeback buffer giúp tách thời điểm chọn victim khỏi thời điểm ghi dữ liệu hoàn tất. Tuy nhiên, nếu buffer đầy hoặc tầng dưới quá chậm, CPU có thể phải chờ và eviction trở thành một phần của critical path.

Write buffer cũng xuất hiện trong write-through để giữ các store đang chờ được chuyển xuống dưới. Tên gọi và chức năng cụ thể khác nhau theo kiến trúc; không nên giả định mọi CPU có cùng cấu trúc buffer.

## 12. Write-allocate và no-write-allocate

Write-through/write-back mô tả **cách xử lý lần ghi lên cache và cập nhật tầng dưới**. Một câu hỏi khác xuất hiện khi CPU ghi vào địa chỉ chưa có trong cache: có đưa line đó vào cache không?

- **Write-allocate (cấp phát khi ghi miss):** khi write miss, cache nạp line chứa địa chỉ vào cache, rồi thực hiện ghi trên line đó. Nếu set đầy, replacement policy có thể phải chọn victim.
- **No-write-allocate (không cấp phát khi ghi miss, còn gọi write-around):** khi write miss, ghi được chuyển xuống tầng thấp hơn mà không đưa line mới vào cache.

~~~mermaid
flowchart TD
    MISS["CPU ghi vào địa chỉ không có trong cache"] --> POLICY{"Write-miss policy"}
    POLICY -->|"Write-allocate"| FETCH["Nạp cache line từ tầng dưới"]
    FETCH --> UPDATE["Cập nhật phần dữ liệu cần ghi"]
    UPDATE --> CACHE["Line ở lại cache"]
    POLICY -->|"No-write-allocate"| BYPASS["Ghi trực tiếp xuống tầng thấp hơn"]
    BYPASS --> LOWER["Không nạp line mới vào cache"]
~~~

Write-allocate hữu ích nếu dữ liệu vừa ghi sẽ được đọc hoặc ghi lại sớm, vì lần truy cập sau có thể hit. No-write-allocate hữu ích khi chương trình ghi một vùng dữ liệu lớn theo kiểu streaming và ít có khả năng tái sử dụng line vừa ghi; bỏ qua cache giúp tránh đẩy dữ liệu hữu ích ra khỏi cache.

Write-allocate không có nghĩa chỉ ghi đúng một byte xuống cache. Cache thường nạp cả line; sau đó cập nhật phần byte/word theo store. Điều này có thể gây read-for-ownership hoặc giao dịch lấy line độc quyền trong hệ thống coherent nhiều lõi.

## 13. Kết hợp write policy và write-miss policy

Write policy và write-miss allocation là hai trục độc lập. Có thể kết hợp như sau:

| Chính sách khi ghi hit | Chính sách khi ghi miss | Hành vi khái quát | Trường hợp thường cân nhắc |
|---|---|---|---|
| Write-through | Write-allocate | Nạp line, cập nhật cache và chuyển ghi xuống dưới | Khi muốn cache line sau lần ghi và tầng dưới được cập nhật thường xuyên |
| Write-through | No-write-allocate | Ghi miss đi xuống dưới, không đưa line vào cache; hit thì ghi cả cache và tầng dưới | Streaming write ít tái sử dụng |
| Write-back | Write-allocate | Nạp line, sửa trong cache và đánh dấu dirty | Phổ biến ở nhiều cache CPU cho dữ liệu có khả năng tái sử dụng |
| Write-back | No-write-allocate | Ghi miss bỏ qua cache; hit vẫn cập nhật cache và đánh dấu dirty | Khi muốn giữ cache cho dữ liệu nóng, tránh allocate line ghi một lần |

Trong nhiều tài liệu, write-back thường đi cùng write-allocate và write-through thường đi cùng no-write-allocate. Đây là các cặp thường gặp, không phải định luật bắt buộc. Kiến trúc, loại cache và chính sách thiết bị quyết định tổ hợp thực tế.

## 14. Ví dụ so sánh một chuỗi ghi

Giả sử cache line chưa có trong cache, CPU ghi giá trị mới vào địa chỉ X, rồi ngay sau đó đọc lại X.

### Trường hợp A — Write-allocate

1. Ghi X gây write miss.
2. Cache nạp line chứa X từ tầng dưới.
3. Cache cập nhật X trong line.
4. Lần đọc X tiếp theo có thể cache hit nếu line chưa bị thay thế hoặc invalidated.

### Trường hợp B — No-write-allocate

1. Ghi X gây write miss.
2. Cache không nạp line chứa X.
3. Ghi được chuyển xuống tầng thấp hơn.
4. Lần đọc X sau đó vẫn có thể cache miss vì line chưa được cấp phát vào cache.

| Truy cập | Write-allocate | No-write-allocate |
|---|---|---|
| Store X khi miss | Nạp line rồi ghi | Ghi xuống tầng dưới, không nạp line |
| Load X ngay sau đó | Có thể hit | Thường miss và phải nạp line |
| Tác động lên cache line khác | Có thể phải eviction | Tránh eviction do lần ghi miss này |

Nếu workload ghi một lần rồi đọc lại nhiều lần, write-allocate có thể có lợi. Nếu workload ghi tuần tự một vùng rất lớn nhưng không đọc lại, no-write-allocate có thể tránh làm ô nhiễm cache. Cần xét liệu phần cứng có write combining, non-temporal store hoặc cơ chế streaming riêng hay không.

## 15. Ví dụ trace: write-back, write-allocate và dirty eviction

Giả sử một set có hai way, cache dùng write-back + write-allocate và replacement policy là LRU. Ban đầu set rỗng. Các line A, B, C ánh xạ vào cùng set:

| Bước | Thao tác | Kết quả | Nội dung set sau thao tác |
|---:|---|---|---|
| 1 | Load A | Read miss, nạp A clean | A(clean) |
| 2 | Load B | Read miss, nạp B clean | A(clean), B(clean) |
| 3 | Store A | Hit, cập nhật A và đặt dirty | A(dirty), B(clean) |
| 4 | Load C | Miss, set đầy; B là LRU nên bị thay | A(dirty), C(clean) |
| 5 | Store C | Hit, C trở thành dirty | A(dirty), C(dirty) |
| 6 | Load B | Miss, A là LRU nên bị thay và phải ghi trả | B(clean), C(dirty) |

Ở bước 4, B là victim nhưng không cần ghi trả vì B clean. Ở bước 6, A là victim và cache phải ghi dữ liệu A đã sửa xuống tầng thấp hơn. Ví dụ này minh họa hai quyết định độc lập: LRU chọn line cần thay, còn dirty state quyết định có cần writeback hay không.

## 16. Cache coherence và các lõi CPU

Trên hệ thống nhiều lõi, mỗi lõi có thể có cache riêng. Một line có thể được cache ở nhiều lõi; khi một lõi ghi, các bản sao ở lõi khác phải được phối hợp để tránh đọc dữ liệu cũ theo mô hình nhất quán mà hệ thống hỗ trợ.

Các giao thức coherence như MESI dùng trạng thái line để điều phối chia sẻ, độc quyền, sửa đổi và invalidation. Một store có thể yêu cầu quyền sở hữu line; cache khác có thể phải invalidated hoặc cập nhật theo giao thức.

Write-back không có nghĩa các lõi khác được phép dùng bản sao cũ vô thời hạn. Coherence protocol đảm bảo các giao dịch cần thiết để duy trì tính nhất quán giữa các cache theo mô hình kiến trúc. Khi một line dirty được chuyển quyền hoặc bị eviction, dữ liệu mới có thể được cung cấp cho cache khác hoặc ghi xuống tầng thấp hơn tùy giao thức.

Replacement, write policy và coherence phối hợp với nhau nhưng là các cơ chế khác nhau:

- Replacement quyết định line nào rời cache khi cần chỗ.
- Write-back/write-through quyết định cách cập nhật tầng thấp hơn.
- Coherence quyết định cách các bản sao line giữa các lõi được đồng bộ.

## 17. Tác động tới hiệu năng

Các policy ảnh hưởng đến nhiều chỉ số:

- **Miss rate:** tỷ lệ truy cập không tìm thấy line ở cache.
- **Miss penalty:** chi phí xử lý một miss, gồm lấy line, chọn victim và có thể ghi trả victim dirty.
- **Write traffic:** lượng dữ liệu ghi xuống tầng thấp hơn.
- **Eviction rate:** số line bị thay thế trong một đơn vị thời gian.
- **Writeback rate:** số line dirty được ghi trả.
- **Memory bandwidth:** băng thông đọc/ghi sử dụng ở các tầng dưới.
- **Average memory access time (AMAT):** thời gian truy cập trung bình, có xét hit time và miss penalty.

Một mô hình đơn giản cho cache một tầng:

\[
AMAT=HitTime+MissRate\times MissPenalty.
\]

Nếu miss dẫn tới dirty eviction, miss penalty có thể tăng vì phải ghi trả line cũ ngoài việc nạp line mới. Write buffer có thể che giấu một phần chi phí, nhưng không loại bỏ lượng dữ liệu phải chuyển xuống dưới.

Write-through có thể làm tăng write traffic khi cùng một line được ghi nhiều lần. Write-back có thể gộp nhiều lần ghi vào cùng line, nhưng tạo writeback burst khi nhiều line dirty bị eviction. Không policy nào luôn tối ưu nếu không biết mẫu truy cập.

## 18. Khi nào nên chọn policy nào?

Các nguyên tắc định hướng:

- **LRU hoặc pseudo-LRU:** phù hợp khi temporal locality có ý nghĩa và cache có thể giữ tập dữ liệu nóng.
- **RRIP hoặc policy chống scan:** đáng cân nhắc khi workload có nhiều lần quét dữ liệu lớn một lần và gây scan pollution.
- **Write-back:** thường có lợi khi cùng line được ghi nhiều lần hoặc cần giảm lưu lượng ghi xuống tầng thấp hơn.
- **Write-through:** có thể phù hợp khi muốn tầng dưới nhận cập nhật thường xuyên và workload không tạo quá nhiều write traffic.
- **Write-allocate:** phù hợp khi line vừa ghi có khả năng được đọc hoặc ghi lại sớm.
- **No-write-allocate:** phù hợp với write stream ít tái sử dụng và cần tránh đẩy line nóng ra khỏi cache.

Trong phần mềm, người lập trình thường không trực tiếp chọn replacement policy cho cache CPU. Nhưng họ có thể thay đổi access pattern, blocking/tiling, cấu trúc dữ liệu, thứ tự duyệt và cách ghi để tăng locality. Một số ISA có non-temporal store hoặc streaming instruction để gợi ý bỏ qua một số tầng cache; cách dùng cần dựa trên kiến trúc và đo đạc.

## 19. Đo và quan sát hành vi cache

Trên Linux, có thể bắt đầu với:

~~~bash
lscpu -C
perf list | grep -i cache
perf stat -e cycles,instructions,cache-references,cache-misses ./program
~~~

Các bộ đếm tổng quát có thể không chỉ ra chính xác writeback hay victim policy. Muốn phân tích sâu hơn, cần sự kiện phần cứng cụ thể, profiler của nhà sản xuất hoặc công cụ mô phỏng cache. Tên sự kiện và quyền truy cập khác nhau giữa CPU.

Để so sánh hai cách ghi, hãy giữ cùng dữ liệu, cùng số thao tác và cùng kích thước working set. Ghi riêng:

- Throughput ghi và thời gian hoàn tất.
- Cache miss và số chu kỳ.
- Lượng dữ liệu ghi xuống tầng thấp hơn nếu công cụ hỗ trợ.
- Tỷ lệ line được đọc lại sau khi ghi.
- Mức độ cạnh tranh với workload khác.

Không suy ra write-through hay write-back chỉ từ một giá trị cache-misses tổng quát. Cần biết cấu trúc cache, kiến trúc CPU và sự kiện đang đếm.

## 20. Những nhầm lẫn thường gặp

1. **Đồng nhất replacement policy với write policy:** một policy chọn victim; policy kia quyết định cách cập nhật dữ liệu khi ghi.
2. **Đồng nhất write-allocate với write-back:** write-allocate nói về write miss; write-back nói về thời điểm ghi xuống tầng dưới.
3. **Cho rằng LRU luôn chọn line ít truy cập nhất:** LRU chọn line lâu nhất chưa được dùng, không đếm tổng tần suất.
4. **Cho rằng FIFO quan tâm lần truy cập gần nhất:** FIFO chỉ quan tâm thứ tự nạp vào.
5. **Cho rằng mọi CPU dùng LRU chính xác:** phần cứng thường dùng xấp xỉ hoặc policy riêng.
6. **Cho rằng write-through bảo đảm dữ liệu xuống SSD:** write-through chỉ mô tả cập nhật tầng thấp hơn trong hierarchy cache.
7. **Cho rằng dirty eviction luôn ghi thẳng tới DRAM:** line có thể được ghi tới tầng cache thấp hơn hoặc writeback buffer.
8. **Cho rằng no-write-allocate có nghĩa bỏ qua cache cho mọi lần ghi:** nó áp dụng cho write miss; write hit vẫn cập nhật line đang có.
9. **Cho rằng write-allocate luôn tốt hơn:** streaming write ít tái sử dụng có thể gây cache pollution.
10. **Cho rằng write-back làm các lõi khác thấy dữ liệu cũ:** coherence protocol xử lý các bản sao giữa cache theo mô hình kiến trúc.
11. **Cho rằng cache flush đồng nghĩa dữ liệu bền vững:** cần phân biệt ghi trả cache, memory ordering và cơ chế persistence của thiết bị lưu trữ.

## 21. Ghi nhớ

Replacement policy quyết định victim khi cần chỗ trong set đầy. LRU dùng độ gần đây, FIFO dùng thứ tự nạp, LFU dùng tần suất, Random chọn ngẫu nhiên; phần cứng có thể dùng pseudo-LRU hoặc RRIP để giảm chi phí và chống scan pollution.

Write-through chuyển các lần ghi xuống tầng thấp hơn thường xuyên; write-back cập nhật cache và đánh dấu dirty, rồi ghi trả line khi cần. Write-allocate nạp line khi write miss; no-write-allocate ghi xuống tầng dưới mà không đưa line mới vào cache. Đây là hai trục chính sách độc lập và có thể kết hợp theo workload.

Khi đánh giá hiệu năng, hãy xét hit/miss rate, miss penalty, dirty eviction, write traffic, locality và cache coherence. **Không có một chính sách tốt nhất cho mọi chương trình; lựa chọn phù hợp phụ thuộc vào việc dữ liệu có được tái sử dụng, cách ghi diễn ra và chi phí của các tầng bộ nhớ thấp hơn.**
