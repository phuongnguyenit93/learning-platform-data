# Dòng cache, ánh xạ cache và cách tra cứu thẻ địa chỉ

CPU thường thực hiện phép tính nhanh hơn nhiều so với việc lấy dữ liệu từ RAM. Để giảm thời gian chờ, hệ thống dùng cache: bộ nhớ nhỏ và nhanh giữ các bản sao của những vùng dữ liệu hoặc lệnh có khả năng được truy cập lại. Cache không lưu từng byte một cách tùy ý; nó chuyển dữ liệu theo các khối có kích thước cố định gọi là **cache line** (dòng cache). Khi CPU cần một địa chỉ, phần cứng dùng các bit địa chỉ để chọn vị trí hoặc tập trong cache, so sánh **tag** (thẻ địa chỉ) và xác định hit hay miss.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, bài học này kết nối phân cấp bộ nhớ với CPU, bus, địa chỉ, tính cục bộ và hiệu năng chương trình. Khi hiểu cache line, cách ánh xạ và quy trình tra tag, người học có thể giải thích vì sao truy cập tuần tự thường hiệu quả, vì sao hai địa chỉ khác nhau có thể tranh chấp cùng một set, và vì sao kích thước dữ liệu, stride hoặc cách bố trí biến ảnh hưởng đến số cache miss.

## 1. Cache lưu dữ liệu theo dòng

Cache là bộ nhớ tốc độ cao nằm gần đơn vị thực thi của CPU. Cache thường được tổ chức thành nhiều mức, chẳng hạn L1, L2 và L3. L1 nhỏ và có độ trễ thấp; L2 thường lớn hơn; L3 thường lớn hơn nữa và có thể được chia sẻ giữa nhiều lõi. Cấu trúc cụ thể phụ thuộc bộ xử lý.

Một cache line là đơn vị dữ liệu được chuyển giữa các mức cache và thường giữa cache với bộ nhớ chính. Kích thước thường gặp trên CPU hiện đại là 64 byte, nhưng không nên giả định mọi kiến trúc đều dùng cùng kích thước. Một line chứa nhiều byte liên tiếp trong không gian địa chỉ, bắt đầu tại ranh giới được căn chỉnh theo kích thước line.

Ví dụ, nếu line có 64 byte thì một line có thể chứa các địa chỉ:

```text
Line 0: 0x0000 ... 0x003F  (64 byte)
Line 1: 0x0040 ... 0x007F  (64 byte)
Line 2: 0x0080 ... 0x00BF  (64 byte)
```

Khi CPU đọc byte tại `0x0048`, cache thường nạp cả line `0x0040` đến `0x007F`, chứ không chỉ nạp riêng byte `0x0048`. Nếu chương trình sớm truy cập `0x0049`, byte đó có thể đã nằm trong line được nạp và được phục vụ từ cache.

```mermaid
flowchart LR
    A["Địa chỉ CPU yêu cầu"] --> B["Chọn cache line"]
    B --> C["Tag khớp và valid"]
    C -->|"Hit"| D["Đọc/ghi byte trong line"]
    C -->|"Miss"| E["Lấy line từ mức cache thấp hơn hoặc RAM"]
    E --> F["Cập nhật cache rồi phục vụ yêu cầu"]
```

Cache line tận dụng hai dạng tính cục bộ:

- **Temporal locality (tính cục bộ theo thời gian):** dữ liệu vừa được dùng có khả năng được dùng lại sớm. Cache giữ line để lần truy cập sau không phải lấy lại từ mức chậm hơn.
- **Spatial locality (tính cục bộ theo không gian):** khi một địa chỉ được truy cập, các địa chỉ lân cận có khả năng cũng được truy cập. Nạp cả line giúp phục vụ những truy cập gần nhau.

Mỗi cache entry gắn với một line dữ liệu và metadata tương ứng: tag nhận diện block bộ nhớ, valid bit cho biết entry có hợp lệ hay không, cùng các trạng thái phụ thuộc thiết kế. Cache ghi có thể còn có dirty bit; cache đa lõi có thể theo dõi trạng thái coherence như Modified, Exclusive, Shared hoặc Invalid theo giao thức cụ thể.

## 2. Từ địa chỉ byte đến số block

Để hiểu ánh xạ cache, trước tiên cần chia địa chỉ thành các phần. Giả sử hệ thống dùng địa chỉ theo byte và kích thước cache line là \(B\) byte. Với địa chỉ byte \(A\):

\[
\text{byte offset} = A \bmod B
\]

\[
\text{block number} = \left\lfloor \frac{A}{B} \right\rfloor
\]

Byte offset xác định vị trí byte bên trong line. Block number xác định line bộ nhớ chứa địa chỉ đó.

Nếu \(B=64=2^6\) byte, cần 6 bit thấp của địa chỉ để biểu diễn byte offset. Các bit còn lại tạo thành block number. Với địa chỉ 32 bit, có thể hình dung:

```text
31                                  6 5          0
+------------------------------------+------------+
|            Block number            | Byte offset|
+------------------------------------+------------+
```

Vì kích thước line thường là lũy thừa của 2, phần cứng có thể lấy offset bằng các bit thấp của địa chỉ thay vì thực hiện phép chia tổng quát. Ví dụ, line 64 byte dùng 6 bit offset; line 128 byte dùng 7 bit offset.

## 3. Cache capacity, số line và số set

Ba đại lượng cần phân biệt:

- **Cache capacity \(C\):** tổng dung lượng dữ liệu cache có thể giữ; dung lượng công bố thường không tính các bit metadata như tag, valid và dirty.
- **Line size \(B\):** số byte dữ liệu trong mỗi cache line.
- **Associativity \(W\):** số line trong một set, còn gọi là số way.

Tổng số line trong cache:

\[
L = \frac{C}{B}
\]

Với cache \(W\)-way set associative, số set là:

\[
S = \frac{C}{B\times W}
\]

Ví dụ, cache dữ liệu 32 KiB, line 64 byte, 4-way:

\[
L=\frac{32\times1024}{64}=512\text{ lines}
\]

\[
S=\frac{512}{4}=128\text{ sets}
\]

Mỗi set có 4 way, tức có thể chứa 4 line bộ nhớ khác nhau. Tổng cộng 128 set × 4 way = 512 line.

## 4. Tag, index và offset

Trong mô hình cache set associative phổ biến, địa chỉ được chia thành ba trường:

1. **Offset:** chọn byte bên trong line.
2. **Index (set index):** chọn set cần tra cứu.
3. **Tag:** phân biệt line bộ nhớ nào đang nằm trong set đó.

Với địa chỉ vật lý \(m\) bit, line size \(B=2^b\) byte và \(S=2^s\) set, cách chia bit là:

\[
\text{offset bits}=b=\log_2 B
\]

\[
\text{index bits}=s=\log_2 S
\]

\[
\text{tag bits}=m-b-s
\]

```text
Địa chỉ m bit
+----------------------+-------------+--------------+
|         Tag          |    Index    |    Offset    |
+----------------------+-------------+--------------+
  m - s - b bit           s bit          b bit
```

Index chọn set; các tag của từng way trong set được so sánh với tag của địa chỉ yêu cầu. Nếu có một way hợp lệ có tag khớp, đó là cache hit. Nếu không có way nào khớp, đó là cache miss.

Trong ví dụ cache 32 KiB, line 64 byte, 4-way trên địa chỉ 32 bit:

- \(b=6\) bit offset vì \(64=2^6\).
- \(S=128=2^7\), nên có 7 bit index.
- Tag còn \(32-6-7=19\) bit.

Địa chỉ được chia như sau:

```text
31                         13 12       6 5       0
+----------------------------+-----------+---------+
|          Tag (19)          | Index (7) |Offset(6)|
+----------------------------+-----------+---------+
```

## 5. Tính một ví dụ địa chỉ cụ thể

Giả sử dùng cache 32 KiB, 4-way, line 64 byte và địa chỉ byte 32 bit `0x12345678`. Ta đã biết offset có 6 bit, index có 7 bit và tag có 19 bit.

**Bước 1: tìm byte offset.**

\[
0x12345678 \bmod 64 = 0x38 = 56
\]

Byte được yêu cầu nằm ở vị trí thứ 56 (đếm từ 0) trong line.

**Bước 2: tìm block number.**

\[
\text{block}=0x12345678 >> 6=0x48D159
\]

**Bước 3: tìm set index.**

Có 128 set, nên lấy 7 bit thấp của block number:

\[
\text{index}=0x48D159\ \&\ 0x7F=0x59=89
\]

Địa chỉ này được tra trong set số 89.

**Bước 4: tìm tag.**

Loại bỏ 7 bit index khỏi block number:

\[
\text{tag}=0x48D159 >> 7=0x91A2
\]

Vậy trường địa chỉ của ví dụ là:

| Trường | Giá trị | Ý nghĩa |
|---|---:|---|
| Tag | `0x91A2` | Nhận diện block bộ nhớ |
| Index | `0x59` (89) | Chọn set số 89 |
| Offset | `0x38` (56) | Chọn byte thứ 56 trong line |

Phần cứng dùng index để chọn set 89, so sánh tag yêu cầu `0x91A2` với tag trong bốn way của set, rồi dùng offset `0x38` để chọn byte hoặc vùng dữ liệu cần thiết. Các phép chia trường này là mô hình minh họa cho cache dùng địa chỉ vật lý và cách đánh index đơn giản; bộ xử lý thực tế có thể dùng các kỹ thuật phức tạp hơn để hỗ trợ dịch địa chỉ và tối ưu truy cập.

## 6. Ba kiểu ánh xạ cache

Ánh xạ cache xác định một block bộ nhớ có thể được đặt ở những vị trí nào. Ba kiểu cơ bản là direct mapped, fully associative và set associative.

### Direct mapped

Mỗi block bộ nhớ chỉ có đúng một line cache có thể chứa nó. Nếu cache có \(L\) line, block number \(q\) được ánh xạ đến line:

\[
\text{line index}=q\bmod L
\]

Ưu điểm là phần cứng đơn giản, chỉ cần kiểm tra một tag ở line được chọn. Nhược điểm là các block khác nhau nhưng cùng chỉ số line sẽ thay thế nhau liên tục, dù nhiều line cache khác đang trống.

Ví dụ, cache có 8 line: block 0, 8, 16, 24 đều ánh xạ đến line 0. Nếu chương trình luân phiên truy cập block 0 và block 8, mỗi lần truy cập có thể làm block trước bị đẩy ra và tạo miss.

### Fully associative

Một block có thể nằm ở bất kỳ line nào trong cache. Khi tra cứu, phần cứng phải so sánh tag với tất cả line hợp lệ hoặc dùng cấu trúc tìm kiếm tương đương. Cách này giảm conflict miss do ánh xạ cố định nhưng đòi hỏi phần cứng so sánh và lựa chọn line phức tạp hơn.

Khi cache đầy và cần nạp block mới, hệ thống phải chọn một line để thay thế theo chính sách replacement.

### Set associative

Cache được chia thành các set, mỗi set có \(W\) way. Một block chỉ ánh xạ vào một set xác định nhưng có thể nằm ở bất kỳ way nào trong set đó.

Với block number \(q\) và \(S\) set:

\[
\text{set index}=q\bmod S
\]

Tag nhận diện block trong set đã chọn. Ví dụ cache 4-way có 128 set thì mỗi block ánh xạ đến một set trong 128 set đó và có thể được đặt ở một trong bốn way.

| Kiểu ánh xạ | Vị trí block có thể vào | Đặc điểm |
|---|---|---|
| Direct mapped | Chỉ một line | Đơn giản, ít so sánh tag, dễ có conflict miss |
| Fully associative | Bất kỳ line nào | Linh hoạt, giảm xung đột do vị trí cố định, tra cứu và thay thế phức tạp |
| Set associative | Một trong các way của một set | Cân bằng giữa chi phí phần cứng và khả năng giảm conflict miss |

Trong tên gọi 4-way, 8-way hoặc 16-way, con số cho biết số line có thể nằm trong mỗi set. Direct mapped tương đương 1-way set associative; fully associative có một set chứa toàn bộ line.

## 7. Cách phần cứng tra tag và quyết định hit/miss

Một lần đọc cache có thể được mô tả theo các bước sau:

1. CPU phát sinh địa chỉ cho một lần truy cập lệnh hoặc dữ liệu.
2. Cache tách địa chỉ thành tag, index và offset theo cấu trúc của cache.
3. Index chọn một set. Các tag và valid bit của những way trong set được đọc.
4. Bộ so sánh kiểm tra từng way: valid phải bằng 1 và tag lưu phải bằng tag yêu cầu.
5. Nếu có way khớp, cache báo hit; offset chọn byte hoặc phần dữ liệu cần trả về.
6. Nếu không có way khớp, cache báo miss và yêu cầu dữ liệu từ mức cache thấp hơn hoặc bộ nhớ chính.

Với cache 4-way, phần cứng thường có thể so sánh tag của bốn way song song để giảm độ trễ tra cứu. Nếu nhiều way cùng báo khớp trong một cache thông thường, điều đó cho thấy tình trạng không hợp lệ hoặc một chi tiết triển khai đặc biệt; về nguyên tắc, một địa chỉ block chỉ cần có một bản sao hợp lệ trong set tại một thời điểm theo chính sách của cache đó.

```mermaid
flowchart TD
    A["Địa chỉ CPU"] --> B["Tách Tag / Index / Offset"]
    B --> C["Index chọn set"]
    C --> D["Đọc tag và valid của các way"]
    D --> E{"Có way valid và tag khớp?"}
    E -->|"Có"| F["Cache hit"]
    F --> G["Offset chọn dữ liệu trong line"]
    E -->|"Không"| H["Cache miss"]
    H --> I["Yêu cầu line ở mức dưới"]
    I --> J["Chọn way thay thế nếu cần"]
    J --> K["Nạp line, cập nhật tag/valid"]
    K --> G
```

Cache có thể kiểm tra nhiều mức. Một yêu cầu có thể miss ở L1 nhưng hit ở L2; nếu L2 cũng miss, yêu cầu tiếp tục xuống L3 hoặc RAM. Vì vậy, “cache miss” cần nói rõ đang nói đến mức cache nào. L1 miss không đồng nghĩa phải truy cập RAM.

## 8. Replacement policy: chọn line nào để thay thế?

Khi set đã đầy và cần nạp block mới, cache phải chọn một way để thay thế. Với direct mapped, lựa chọn đã cố định. Với set associative và fully associative, phần cứng dùng replacement policy.

Một số chính sách hoặc ý tưởng thường gặp:

- **LRU (Least Recently Used):** thay line ít được dùng gần đây nhất. LRU chính xác có chi phí trạng thái tăng theo số way; nhiều cache dùng gần-LRU hoặc xấp xỉ.
- **Pseudo-LRU:** lưu ít thông tin hơn để ước lượng way ít được dùng gần đây, thường phù hợp với cache có associativity cao.
- **Random:** chọn way ngẫu nhiên hoặc gần ngẫu nhiên; có thể đơn giản và tránh một số mẫu truy cập gây bệnh lý cho chính sách xác định.
- **FIFO:** thay line được nạp sớm nhất; dễ hiểu nhưng không tận dụng trực tiếp lịch sử truy cập gần đây.

Không phải mọi cache đều dùng cùng một chính sách. Chính sách có thể khác giữa L1, L2 và L3, đồng thời phụ thuộc vi kiến trúc. Replacement policy ảnh hưởng đến hit rate nhưng không thay đổi phép chia tag/index/offset của mô hình cơ bản.

## 9. Write policy: xử lý khi CPU ghi dữ liệu

Cache phải duy trì tính nhất quán giữa dữ liệu CPU ghi và các mức bộ nhớ thấp hơn. Hai quyết định quan trọng là khi nào cập nhật mức dưới và có nạp line vào cache khi ghi miss hay không.

### Write-through và write-back

- **Write-through:** khi ghi hit, cache cập nhật line và đồng thời chuyển cập nhật xuống mức dưới theo cơ chế của hệ thống. Cách này giúp dữ liệu ở mức dưới được cập nhật sớm hơn nhưng có thể tạo nhiều lưu lượng ghi.
- **Write-back:** khi ghi hit, cache cập nhật line và đánh dấu dirty. Dữ liệu được ghi xuống mức dưới khi line bị thay thế hoặc theo cơ chế flush/eviction phù hợp. Cách này giảm lưu lượng ghi lặp lại nhưng cần theo dõi dirty state.

### Write-allocate và no-write-allocate

- **Write-allocate:** khi ghi miss, cache nạp line chứa địa chỉ vào cache rồi thực hiện ghi. Điều này hữu ích nếu chương trình sẽ tiếp tục ghi hoặc đọc những byte khác trong cùng line.
- **No-write-allocate (write-around):** khi ghi miss, dữ liệu được chuyển xuống mức dưới mà không nhất thiết đưa line vào cache. Cách này có thể tránh làm đầy cache bằng dữ liệu chỉ được ghi một lần.

Write-back thường được kết hợp với write-allocate; write-through thường có thể kết hợp với no-write-allocate, nhưng đây là các lựa chọn thiết kế, không phải cặp bắt buộc. Chính sách thực tế phụ thuộc loại cache, kiến trúc và loại truy cập.

## 10. Các loại cache miss

Ba nhóm miss thường dùng để phân tích là mô hình “3C”:

1. **Compulsory miss (cold miss):** lần đầu tiên một block được truy cập, nên cache chưa có bản sao.
2. **Capacity miss:** working set cần dùng lớn hơn khả năng chứa của cache; các block bị đẩy ra rồi phải nạp lại.
3. **Conflict miss:** nhiều block khác nhau ánh xạ vào cùng một set hoặc line, khiến chúng thay thế nhau dù tổng dung lượng cache chưa chắc đã đầy.

Trong hệ đa lõi còn có **coherence miss** hoặc invalidation-related miss: một line bị vô hiệu hóa hoặc phải chuyển trạng thái do lõi khác ghi vào dữ liệu được chia sẻ. Cách phân loại này bổ sung cho 3C truyền thống.

Ví dụ conflict miss: trong cache direct mapped có 8 line, block 0 và block 8 cùng ánh xạ đến line 0. Một vòng lặp luân phiên đọc hai block này có thể miss liên tục. Chuyển sang cache 2-way cho phép cả hai block cùng nằm trong set 0, nếu không có block khác gây thay thế.

## 11. Vì sao kích thước line và cách truy cập quan trọng?

Line lớn hơn khai thác spatial locality tốt hơn khi chương trình truy cập tuần tự. Nhưng line lớn cũng làm giảm số line có thể giữ trong cùng dung lượng cache và có thể kéo theo dữ liệu không được dùng, gây cache pollution hoặc tăng lưu lượng truyền dữ liệu.

Xét hai cách duyệt ma trận theo hàng và theo cột trong ngôn ngữ C. Mảng hai chiều dạng `int a[rows][cols]` được lưu theo hàng (row-major), các phần tử liên tiếp trong một hàng nằm gần nhau trong bộ nhớ.

```c
// Truy cập theo hàng: thường tận dụng cache line tốt
for (size_t i = 0; i < rows; ++i) {
    for (size_t j = 0; j < cols; ++j) {
        sum += a[i][j];
    }
}

// Truy cập theo cột: stride lớn hơn, có thể gây nhiều cache miss
for (size_t j = 0; j < cols; ++j) {
    for (size_t i = 0; i < rows; ++i) {
        sum += a[i][j];
    }
}
```

Trong vòng lặp theo hàng, khi một line được nạp, nhiều phần tử tiếp theo của hàng có thể đã nằm trong line. Trong vòng lặp theo cột, bước nhảy giữa hai lần truy cập liên tiếp là khoảng `cols * sizeof(int)` byte; nếu stride lớn hơn line size, mỗi truy cập có thể chạm vào một line mới và làm giảm hiệu quả cache. Compiler có thể biến đổi vòng lặp hoặc vector hóa, vì vậy muốn đánh giá cần đo trên build cụ thể.

### False sharing

Trong chương trình đa luồng, hai luồng có thể cập nhật hai biến khác nhau nhưng hai biến nằm trên cùng một cache line. Vì coherence hoạt động theo line, việc một lõi ghi vào biến của nó có thể khiến bản sao line ở lõi khác bị invalidated, dù hai luồng không chia sẻ cùng biến logic. Hiện tượng này gọi là **false sharing**.

Một cách giảm false sharing là bố trí dữ liệu để các biến được ghi thường xuyên bởi các luồng khác nhau nằm trên cache line riêng, hoặc gom dữ liệu cục bộ theo worker rồi kết hợp sau. Padding và căn chỉnh có thể hữu ích, nhưng nên dựa vào phép đo và kích thước line của nền tảng, tránh tăng bộ nhớ vô ích.

## 12. Địa chỉ ảo, địa chỉ vật lý và tag

Trong mô hình tính tag/index/offset ở trên, ta giả định các bit được lấy từ địa chỉ dùng để tra cache. Trên CPU thực tế, địa chỉ do chương trình phát sinh thường là địa chỉ ảo. MMU và TLB tham gia dịch địa chỉ ảo sang địa chỉ vật lý; cách cache dùng địa chỉ ảo hay vật lý phụ thuộc kiến trúc và mức cache.

Một số cache L1 dùng thiết kế **virtually indexed, physically tagged (VIPT)**: các bit index có thể được lấy từ phần offset trang của địa chỉ ảo, trong khi tag được kiểm tra bằng địa chỉ vật lý sau hoặc đồng thời với dịch địa chỉ. Thiết kế này cho phép bắt đầu truy cập cache và TLB song song. Điều kiện về kích thước cache, associativity và kích thước trang giúp tránh aliasing trong các thiết kế phù hợp.

Các cache khác có thể được đánh index và tag bằng địa chỉ vật lý hoặc dùng cấu trúc phức tạp hơn. Vì thế, ví dụ chia một địa chỉ 32 bit thành tag/index/offset là mô hình nền tảng để học nguyên lý; không phải mô tả đầy đủ mọi cache L1/L2/L3 trong CPU hiện đại.

## 13. Thực hành quan sát cache line và hiệu năng

Trên Linux, có thể xem thông tin cache mà kernel công bố cho CPU:

```bash
lscpu
```

Thông tin cache thường xuất hiện ở phần cache summary. Có thể kiểm tra chi tiết hơn trong sysfs:

```bash
ls /sys/devices/system/cpu/cpu0/cache/
cat /sys/devices/system/cpu/cpu0/cache/index0/level
cat /sys/devices/system/cpu/cpu0/cache/index0/type
cat /sys/devices/system/cpu/cpu0/cache/index0/size
cat /sys/devices/system/cpu/cpu0/cache/index0/coherency_line_size
cat /sys/devices/system/cpu/cpu0/cache/index0/ways_of_associativity
cat /sys/devices/system/cpu/cpu0/cache/index0/number_of_sets
```

Tên `index0` không bảo đảm luôn là L1 data cache; hãy đọc `level` và `type` của từng index. `coherency_line_size` cung cấp kích thước line được kernel công bố cho cache tương ứng.

Có thể dùng `perf stat` để quan sát một số bộ đếm cache nếu CPU, kernel và quyền truy cập hỗ trợ:

```bash
perf stat -e cache-references,cache-misses ./program
```

Các event tổng quát có thể được ánh xạ khác nhau tùy bộ xử lý. Để nghiên cứu L1/L2/L3 chi tiết, cần xem danh sách PMU event của CPU cụ thể. Không nên so sánh số đếm từ hai kiến trúc khác nhau như thể chúng có định nghĩa hoàn toàn giống nhau.

## 14. Bài tập tính ánh xạ

Giả sử cache có dung lượng 16 KiB, line 64 byte và 2-way set associative. Hãy xác định:

1. Tổng số line trong cache.
2. Số set.
3. Số bit offset và index nếu địa chỉ vật lý là 32 bit.
4. Số bit tag còn lại.
5. Set index và offset của địa chỉ `0x00001234`.

Gợi ý:

\[
L=\frac{16\times1024}{64}=256\text{ lines}
\]

\[
S=\frac{256}{2}=128\text{ sets}
\]

Vì line 64 byte nên offset có 6 bit; 128 set cần 7 bit index; tag còn \(32-6-7=19\) bit. Với địa chỉ `0x00001234`, offset là `0x34` (52), block number là `0x48`, index là `0x48` (72), tag bằng 0 trong ví dụ này. Hãy tự kiểm tra bằng cách dựng lại địa chỉ từ ba trường.

## 15. Kết nối với CPU và phân cấp bộ nhớ

Cache line là đơn vị trao đổi dữ liệu quan trọng giữa các mức cache. Tag, index và offset cho phép phần cứng xác định một địa chỉ có nằm trong cache hay không. Associativity quyết định số vị trí có thể chứa một block trong set; replacement policy quyết định line nào bị thay thế khi set đầy; write policy điều khiển cách cập nhật dữ liệu xuống mức thấp hơn.

Những cơ chế này ảnh hưởng trực tiếp đến hiệu năng CPU. Truy cập có locality tốt giúp tăng hit rate và giảm thời gian chờ RAM. Truy cập stride lớn, working set quá rộng, xung đột ánh xạ hoặc false sharing có thể làm tăng miss và lưu lượng coherence. Khi phân tích một chương trình, hãy kết hợp cấu trúc dữ liệu, thứ tự truy cập, kích thước line và bộ đếm phần cứng để giải thích hành vi thay vì chỉ nhìn vào số lõi hoặc tần số CPU.
