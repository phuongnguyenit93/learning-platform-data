# Cache hit, cache miss và các nguyên nhân bỏ lỡ bộ nhớ đệm

Khi CPU cần đọc một lệnh hoặc dữ liệu, nó kiểm tra cache trước khi phải truy cập mức bộ nhớ chậm hơn. Nếu bản sao cần thiết đã có trong cache và hợp lệ, đó là **cache hit**. Nếu không tìm thấy, đó là **cache miss**; hệ thống phải lấy dữ liệu từ mức cache thấp hơn hoặc RAM, rồi có thể đưa một cache line mới vào cache. Tốc độ của chương trình phụ thuộc vào tần suất hit, chi phí của mỗi miss và khả năng che giấu độ trễ trong lúc CPU tiếp tục thực hiện công việc khác.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, bài học này nối phân cấp bộ nhớ với hiệu năng CPU và hành vi của chương trình. Ta sẽ định lượng hit rate, miss rate và miss penalty; tính thời gian truy cập trung bình (AMAT); phân biệt các nguyên nhân compulsory, capacity, conflict và coherence miss; rồi xem cách locality, bố trí dữ liệu, prefetching và phép đo phần cứng ảnh hưởng đến kết quả.

## 1. Cache hit và cache miss là gì?

Cache lưu các bản sao của những cache line được lấy từ mức bộ nhớ thấp hơn. Khi CPU phát sinh một lần truy cập, cache kiểm tra xem line chứa địa chỉ đó có đang hiện diện và hợp lệ hay không.

- **Cache hit:** line cần thiết được tìm thấy ở cache đang kiểm tra. Cache trả dữ liệu mà không cần lấy line từ mức thấp hơn.
- **Cache miss:** line không có trong cache đang kiểm tra hoặc bản sao hiện tại không hợp lệ. Cache phải xử lý miss bằng cách yêu cầu dữ liệu từ mức thấp hơn.
- **Miss penalty:** thời gian phụ trội để xử lý miss, gồm việc truy cập mức thấp hơn, truyền line, xử lý thay thế và các chi phí liên quan.

Một hit ở L2 vẫn có thể là miss ở L1. Vì vậy, khi nói cache hit/miss cần nêu rõ đang xét L1, L2, L3 hay toàn bộ hệ thống cache.

```mermaid
flowchart TD
    A["CPU yêu cầu địa chỉ"] --> B["Kiểm tra L1"]
    B --> C{"L1 hit?"}
    C -->|"Có"| D["Trả dữ liệu từ L1"]
    C -->|"Không"| E["Kiểm tra L2"]
    E --> F{"L2 hit?"}
    F -->|"Có"| G["Lấy line từ L2 và cập nhật L1"]
    F -->|"Không"| H["Kiểm tra L3 hoặc RAM"]
    H --> I["Lấy line từ mức thấp hơn"]
    I --> J["Cập nhật các mức cache theo chính sách"]
    G --> K["Cung cấp dữ liệu cho CPU"]
    J --> K
```

Sơ đồ là luồng khái quát. Bộ xử lý thực tế có thể kiểm tra một số cấu trúc song song, xử lý nhiều miss đồng thời hoặc chuyển dữ liệu giữa các mức theo chính sách riêng. Không phải mọi CPU đều có L3, và cache có thể được chia thành cache lệnh, cache dữ liệu hoặc cache thống nhất.

### Ví dụ đơn giản

Giả sử một chương trình đọc `array[0]`, sau đó đọc `array[1]`. Nếu hai phần tử nằm trong cùng cache line, lần đọc đầu có thể tạo miss và nạp cả line; lần đọc thứ hai có thể là hit. Khi chương trình đọc lại `array[0]` sau đó, line vẫn còn trong cache thì lần đọc này cũng hit.

Kết quả phụ thuộc line có bị thay thế hoặc vô hiệu hóa giữa các lần truy cập hay không. Cache hit không phải thuộc tính cố định của một biến; nó phụ thuộc lịch sử truy cập, trạng thái cache, các lõi khác và thời điểm truy cập.

## 2. Hit rate, miss rate và miss count

Giả sử một cache nhận \(N\) lần truy cập trong một khoảng đo. Trong đó có \(H\) lần hit và \(M\) lần miss:

\[
N = H + M
\]

**Hit rate** là tỷ lệ truy cập được phục vụ từ cache:

\[
Hit\ Rate = \frac{H}{N}
\]

**Miss rate** là tỷ lệ truy cập không tìm thấy line ở cache đang xét:

\[
Miss\ Rate = \frac{M}{N} = 1 - Hit\ Rate
\]

Ví dụ, một chương trình thực hiện 1.000.000 lần truy cập dữ liệu ở một cache. Nếu có 920.000 hit và 80.000 miss:

\[
Hit\ Rate = \frac{920.000}{1.000.000}=92\%
\]

\[
Miss\ Rate = \frac{80.000}{1.000.000}=8\%
\]

Hit rate cao thường là dấu hiệu tốt, nhưng chưa đủ để kết luận chương trình nhanh. Một miss có thể tốn vài chu kỳ nếu được phục vụ từ L2, hoặc hàng chục đến hàng trăm chu kỳ nếu phải chờ DRAM. Cần xem cả miss penalty và số miss thực tế.

### Local miss rate và global miss rate

Với nhiều mức cache, cần phân biệt:

- **Local miss rate của L2:** số miss tại L2 chia cho số lần L2 nhận yêu cầu. L2 chỉ nhận những yêu cầu đã miss ở L1 trong mô hình tuần tự đơn giản.
- **Global miss rate của L2:** số yêu cầu ban đầu từ CPU đi đến DRAM do miss ở L2, chia cho tổng số yêu cầu ban đầu của CPU.

Mô tả global miss rate ở đây giả sử hệ thống chỉ có hai mức cache trước RAM. Nếu có L3, một L2 miss có thể được L3 phục vụ; khi đó cần tiếp tục nhân với local miss rate của L3 để tính tỷ lệ yêu cầu đến RAM.

Nếu L1 có miss rate 5% và L2 có local miss rate 20%, global miss rate đến sau L2 là:

\[
0.05 \times 0.20 = 0.01 = 1\%
\]

Điều đó có nghĩa khoảng 1% tổng số lần truy cập ban đầu phải đi tiếp qua L2 xuống mức thấp hơn trong mô hình này. Nếu nhầm local miss rate với global miss rate, ta sẽ tính sai lưu lượng và thời gian truy cập.

## 3. Hit time, miss penalty và AMAT

Ba đại lượng quan trọng khi phân tích cache:

- **Hit time:** thời gian cần để kiểm tra cache và trả dữ liệu khi hit.
- **Miss rate:** xác suất hoặc tỷ lệ truy cập miss ở mức cache đang xét.
- **Miss penalty:** thời gian phụ trội khi xảy ra miss, tính từ lúc phát hiện miss đến khi dữ liệu cần thiết sẵn sàng theo cách định nghĩa phép đo.

Thời gian truy cập bộ nhớ trung bình (Average Memory Access Time, AMAT) của một cache đơn giản được ước lượng bằng:

\[
AMAT = Hit\ Time + Miss\ Rate \times Miss\ Penalty
\]

Ví dụ, giả sử L1 có hit time 1 chu kỳ, miss rate 5%, và mỗi miss cần thêm 40 chu kỳ để lấy dữ liệu từ mức dưới:

\[
AMAT = 1 + 0.05\times40 = 3\text{ chu kỳ}
\]

Trung bình mỗi lần truy cập mất 3 chu kỳ theo mô hình này. Hit vẫn mất 1 chu kỳ; 5% số lần truy cập phải chịu thêm chi phí miss.

### AMAT với nhiều mức cache

Với L1, L2 và bộ nhớ chính, nếu dùng local miss rate cho từng mức:

\[
AMAT = T_{L1} + MR_{L1}\times(T_{L2} + MR_{L2}\times P_{Mem})
\]

Trong đó:

- \(T_{L1}\): thời gian kiểm tra L1 và trả dữ liệu khi hit.
- \(MR_{L1}\): local miss rate của L1 trên các yêu cầu CPU.
- \(T_{L2}\): thời gian tra L2 đối với yêu cầu được chuyển xuống L2.
- \(MR_{L2}\): local miss rate của L2 trên các yêu cầu L2 nhận.
- \(P_{Mem}\): thời gian truy cập bộ nhớ chính khi L2 cũng miss, tính theo mô hình đã chọn.

Ví dụ, giả sử:

- L1 hit time = 1 chu kỳ.
- L1 local miss rate = 5%.
- L2 hit time = 8 chu kỳ.
- L2 local miss rate = 20%.
- Chi phí lấy dữ liệu từ RAM sau L2 miss = 100 chu kỳ.

Khi đó:

\[
AMAT = 1 + 0.05\times(8 + 0.20\times100)
\]

\[
AMAT = 1 + 0.05\times28 = 2.4\text{ chu kỳ}
\]

Mặc dù L1 có 5% miss, chỉ khoảng 1% yêu cầu ban đầu đi đến RAM. L2 hấp thụ phần lớn các L1 miss và làm giảm đáng kể chi phí trung bình.

AMAT là mô hình hữu ích để so sánh thiết kế hoặc hiểu ảnh hưởng của miss rate. Nó không phải lúc nào cũng bằng thời gian CPU thực tế bị dừng: CPU hiện đại có thể thực hiện out-of-order, chồng lấp nhiều lần truy cập độc lập và tiếp tục làm việc trong khi một miss đang chờ. Với chương trình thực tế, cần xem thêm stall cycles, memory-level parallelism và hành vi của pipeline.

## 4. Một cache miss được xử lý như thế nào?

Khi một lần truy cập miss, cache controller hoặc logic bộ nhớ thực hiện một chuỗi bước khái quát:

1. Phát hiện không có way hợp lệ với tag phù hợp trong set được chọn.
2. Chọn một way để nạp line mới. Nếu set còn chỗ trống, có thể dùng way chưa hợp lệ; nếu đã đầy, cần thay thế một line.
3. Nếu line bị thay thế đang ở trạng thái dirty, dữ liệu đã sửa phải được ghi xuống mức thấp hơn theo write-back policy.
4. Gửi yêu cầu lấy line chứa địa chỉ cần truy cập từ L2, L3 hoặc RAM.
5. Nhận dữ liệu, cập nhật tag và trạng thái hợp lệ của line mới.
6. Cung cấp byte hoặc word cần thiết cho lệnh đang chờ.

Nếu miss xảy ra ở L1 nhưng hit ở L2, dữ liệu thường được chuyển từ L2 lên L1. Nếu tất cả mức cache đều miss, yêu cầu mới cần đến bộ nhớ chính. Việc chuyển line và cập nhật metadata tạo ra miss penalty.

Một miss không nhất thiết khiến toàn bộ CPU dừng. Nếu có lệnh độc lập và dữ liệu khác sẵn sàng, CPU có thể tiếp tục thực hiện. Tuy nhiên, khi lệnh phụ thuộc vào dữ liệu đang chờ hoặc có quá nhiều miss đồng thời, pipeline có thể phải stall.

## 5. Bốn nguyên nhân miss cơ bản: mô hình 3C và coherence

Ba nhóm truyền thống thường gọi là **3C**: compulsory, capacity và conflict miss. Trong hệ đa lõi, coherence miss là nhóm bổ sung quan trọng; không phải tài liệu nào cũng xếp nó vào mô hình 3C cổ điển.

### Compulsory miss — miss bắt buộc/lần đầu

Compulsory miss xảy ra khi một block được truy cập lần đầu trong phạm vi lịch sử hoặc phép đo đang xét. Cache chưa có line đó nên phải nạp dữ liệu.

Ví dụ, chương trình lần đầu đọc một mảng lớn vừa được tạo. Những cache line chưa từng được truy cập sẽ gây cold miss khi lần đầu được chạm tới.

Đặc điểm:

- Có thể xảy ra ngay cả khi cache rất lớn và không có xung đột.
- Tăng khi chương trình lần đầu duyệt một tập dữ liệu mới.
- Prefetching có thể nạp line trước lần truy cập demand và giảm số demand miss quan sát được, nhưng dữ liệu vẫn phải được đưa vào cache.
- Không thể loại bỏ mọi chi phí khởi tạo dữ liệu chỉ bằng cách tăng dung lượng cache.

### Capacity miss — miss do dung lượng không đủ

Capacity miss xảy ra khi working set cần dùng trong khoảng thời gian có tái sử dụng lớn hơn khả năng chứa hữu hiệu của cache. Một line bị đẩy ra để nhường chỗ cho line khác; khi chương trình quay lại cần line cũ, nó phải nạp lại.

Ví dụ, chương trình lặp qua một tập dữ liệu 4 MiB nhưng cache L2 chỉ có dung lượng dữ liệu 1 MiB. Nếu mẫu truy cập cần giữ đồng thời nhiều line vượt quá dung lượng, các line có thể bị thay thế trước khi được dùng lại.

Cách giảm:

- Giảm working set hoặc chỉ giữ dữ liệu cần thiết trong mỗi giai đoạn.
- Chia bài toán thành tile/block để dữ liệu được tái sử dụng khi còn trong cache.
- Tái cấu trúc thuật toán để dùng lại dữ liệu gần nhau về thời gian.
- Tăng dung lượng cache có thể giúp, nhưng thường không phải lựa chọn mà lập trình viên trực tiếp điều khiển.

### Conflict miss — miss do xung đột ánh xạ

Conflict miss xảy ra khi nhiều block khác nhau ánh xạ vào cùng một set hoặc line và liên tục thay thế nhau, dù tổng dung lượng dữ liệu cần dùng có thể nhỏ hơn dung lượng cache.

Ví dụ, cache direct mapped có 64 line. Block 5, 69 và 133 đều ánh xạ vào line 5 vì số block modulo 64 đều bằng 5. Nếu chương trình luân phiên truy cập các block này, mỗi lần nạp một block có thể đẩy block trước ra.

Cách giảm:

- Tăng associativity trong thiết kế cache có thể giảm xung đột.
- Thay đổi cách bố trí dữ liệu hoặc padding để các vùng thường truy cập cùng lúc không liên tục ánh xạ vào cùng set.
- Chọn stride và kích thước tile phù hợp với cấu trúc cache.
- Đo lại trên phần cứng đích vì hash/indexing thực tế có thể phức tạp hơn phép modulo đơn giản.

### Coherence miss — miss do duy trì nhất quán giữa các lõi

Trong hệ đa lõi, mỗi lõi có thể giữ bản sao một cache line. Nếu một lõi ghi vào line được chia sẻ, giao thức cache coherence phải bảo đảm các bản sao khác không tiếp tục cung cấp dữ liệu cũ. Những bản sao ở lõi khác có thể bị invalidated; lần truy cập sau của lõi đó có thể miss và phải lấy lại line.

Ví dụ, lõi 0 và lõi 1 cùng đọc một biến đếm. Sau đó lõi 0 ghi biến; bản sao line ở lõi 1 có thể bị vô hiệu hóa. Khi lõi 1 đọc lại, nó phải lấy line mới hoặc nhận quyền sở hữu theo giao thức coherence.

Coherence miss khác conflict miss: nguyên nhân trực tiếp là hoạt động chia sẻ và cập nhật dữ liệu giữa các lõi, không phải chỉ do nhiều block ánh xạ vào cùng set.

## 6. Conflict miss và false sharing

False sharing là một nguyên nhân gây lưu lượng coherence và có thể dẫn đến miss/invalidation dù các luồng không truy cập cùng biến logic. Hai biến độc lập có thể nằm trong cùng cache line; khi một lõi ghi biến của nó, line ở lõi khác bị invalidated.

Ví dụ minh họa:

```c
struct Counters {
    int worker_a;
    int worker_b;
};

// Worker A cập nhật worker_a trên lõi 0.
// Worker B cập nhật worker_b trên lõi 1.
```

Nếu hai trường nằm trong cùng cache line, các lần ghi có thể khiến line liên tục chuyển quyền sở hữu giữa hai lõi. Chương trình không có data race nếu mỗi worker chỉ ghi biến riêng, nhưng hiệu năng vẫn giảm do false sharing.

Có thể giảm bằng cách:

- Gom bộ đếm vào vùng cục bộ riêng cho từng worker rồi kết hợp cuối cùng.
- Căn chỉnh hoặc padding các cấu trúc để trường ghi thường xuyên của worker khác nhau nằm trên line khác nhau.
- Giảm tần suất cập nhật dữ liệu dùng chung.

Padding làm tăng dung lượng bộ nhớ và không phải lúc nào cũng cần. Nên đo trước và sau khi thay đổi bố trí dữ liệu.

## 7. Locality quyết định khả năng cache hit

Cache tận dụng hai dạng locality:

- **Temporal locality:** dữ liệu vừa được dùng có khả năng được dùng lại sớm.
- **Spatial locality:** dữ liệu gần địa chỉ vừa truy cập có khả năng được dùng tiếp.

Một vòng lặp đọc mảng theo thứ tự thường có spatial locality tốt. Một thuật toán liên tục đọc lại một tập nhỏ dữ liệu có temporal locality tốt. Ngược lại, truy cập ngẫu nhiên trên một tập dữ liệu lớn có thể gây nhiều miss vì line được nạp nhưng ít byte trong line được dùng và khả năng tái sử dụng thấp.

### Duyệt ma trận theo hàng và theo cột

Trong C, mảng hai chiều được lưu theo thứ tự row-major: các phần tử của một hàng nằm liên tiếp trong bộ nhớ.

```c
// Thường có locality tốt hơn trong C: đi theo hàng
for (size_t i = 0; i < rows; ++i) {
    for (size_t j = 0; j < cols; ++j) {
        sum += matrix[i][j];
    }
}

// Stride lớn hơn: đi theo cột
for (size_t j = 0; j < cols; ++j) {
    for (size_t i = 0; i < rows; ++i) {
        sum += matrix[i][j];
    }
}
```

Ở vòng lặp theo hàng, những phần tử liên tiếp có khả năng cùng nằm trong một vài cache line. Ở vòng lặp theo cột, khoảng cách giữa hai phần tử liên tiếp là khoảng `cols * sizeof(element)` byte; nếu stride lớn, mỗi lần đọc có thể chạm line khác. Vì vậy, cùng một lượng phép cộng có thể tạo số cache miss khác nhau đáng kể.

Kết quả còn phụ thuộc kích thước ma trận, line size, cache capacity, compiler và cách cấp phát. Với dữ liệu rất nhỏ nằm trọn trong cache, khác biệt có thể ít rõ rệt. Với dữ liệu lớn hơn, locality thường có ảnh hưởng lớn.

### Working set và reuse distance

**Working set** là tập dữ liệu mà chương trình cần truy cập trong một khoảng thời gian hoặc một pha xử lý. Nếu working set của pha đó vừa với cache và có locality tốt, nhiều lần truy cập có thể hit.

Reuse distance (khoảng cách tái sử dụng) có thể hiểu là số block khác nhau được truy cập giữa hai lần sử dụng một block. Nếu dữ liệu khác chen vào vượt quá khả năng giữ hữu hiệu của cache hoặc set tương ứng, line cũ có thể đã bị thay thế trước khi được dùng lại. Khái niệm này giúp giải thích vì sao một chương trình có tập dữ liệu tổng thể lớn vẫn có thể chạy tốt nếu mỗi pha chỉ làm việc trên một tile nhỏ.

## 8. Write miss và chính sách ghi

Cache miss có thể xảy ra khi đọc hoặc ghi. Với một store miss, cache cần quyết định có nạp line vào cache hay ghi thẳng xuống mức thấp hơn.

- **Write-allocate:** nạp line chứa địa chỉ vào cache rồi thực hiện ghi. Cách này phù hợp nếu chương trình có khả năng đọc hoặc ghi tiếp những byte khác trong line.
- **No-write-allocate / write-around:** không đưa line vào cache khi store miss; ghi được chuyển xuống mức thấp hơn theo thiết kế.

Chính sách cập nhật dữ liệu xuống mức thấp hơn cũng quan trọng:

- **Write-through:** ghi ở cache đồng thời chuyển cập nhật xuống mức dưới theo cơ chế của hệ thống.
- **Write-back:** ghi ở cache và đánh dấu line dirty; ghi xuống mức dưới khi line bị thay thế hoặc khi cần đồng bộ theo chính sách.

Write-allocate và write-back thường được kết hợp, cũng như write-through và no-write-allocate thường đi cùng nhau, nhưng không phải quy tắc bắt buộc. Chi tiết phụ thuộc kiến trúc và loại cache.

Một store miss có thể tạo nhiều chi phí hơn một load miss nếu cần lấy quyền sở hữu line, invalidation các bản sao ở lõi khác hoặc ghi lại line dirty. Vì vậy, phân tích hiệu năng đa lõi cần xem cả read miss, write miss và lưu lượng coherence.

## 9. Prefetching: lấy dữ liệu trước khi CPU yêu cầu

Prefetching dự đoán dữ liệu sẽ được truy cập và đưa cache line vào cache trước khi lệnh demand cần nó. Prefetcher phần cứng có thể phát hiện mẫu truy cập tuần tự hoặc stride; một số kiến trúc và compiler cũng hỗ trợ gợi ý prefetch bằng phần mềm.

Prefetch có thể giảm độ trễ quan sát được khi dự đoán đúng và dữ liệu đến đủ sớm. Tuy nhiên, prefetch không miễn phí:

- **Accuracy:** tỷ lệ dữ liệu được prefetch mà sau đó thực sự được dùng.
- **Timeliness:** dữ liệu đến trước khi demand cần; quá sớm có thể bị thay thế trước khi dùng, quá muộn không che được độ trễ.
- **Coverage:** tỷ lệ demand miss được prefetch xử lý thành công.
- **Pollution:** dữ liệu không cần thiết chiếm cache line và đẩy dữ liệu hữu ích ra ngoài.
- **Bandwidth:** yêu cầu prefetch dùng băng thông cache và bộ nhớ, có thể cạnh tranh với truy cập demand.

Prefetch tốt có thể biến một demand miss thành hit hoặc làm CPU ít phải chờ hơn. Prefetch sai có thể làm tăng miss khác và khiến chương trình chậm hơn. Không nên thêm prefetch chỉ dựa trên giả định; cần benchmark và bộ đếm phù hợp.

## 10. Cache miss không giống TLB miss hay page fault

Ba hiện tượng này liên quan đến truy cập bộ nhớ nhưng xảy ra ở các cấu trúc khác nhau:

| Hiện tượng | Điều không tìm thấy | Cách xử lý điển hình |
|---|---|---|
| Cache miss | Cache line chứa dữ liệu/lệnh | Lấy line từ mức cache thấp hơn hoặc RAM |
| TLB miss | Ánh xạ địa chỉ ảo sang địa chỉ vật lý trong TLB | Page-table walk để tìm bản dịch; có thể vẫn thành công nếu trang đang ở RAM |
| Page fault | Điều kiện ánh xạ hoặc quyền trang không thể đáp ứng ngay bằng page-table entry hiện tại | Trap vào kernel; có thể nạp trang từ storage, cấp trang mới hoặc báo lỗi truy cập |

TLB miss không nhất thiết dẫn đến page fault. Page-table walk có thể tìm thấy mapping hợp lệ. Cache miss cũng không nhất thiết dẫn đến page fault: dữ liệu có thể đã ở RAM nhưng chưa có trong cache. Page fault là sự kiện ở cơ chế bộ nhớ ảo và thường cần kernel xử lý; cache miss thông thường được phần cứng xử lý tự động.

Khi đo hiệu năng, cần xác định bộ đếm đang nói về cache miss, TLB miss hay page fault. Không nên dùng một loại sự kiện để kết luận về loại còn lại.

## 11. Vì sao hit rate cao chưa chắc có thời gian chạy thấp?

Giả sử hai chương trình có cùng một triệu lần truy cập:

| Chương trình | Hit rate | Miss rate | Miss penalty giả định | AMAT giả định |
|---|---:|---:|---:|---:|
| A | 99% | 1% | 200 chu kỳ | \(1 + 0.01\times200 = 3\) chu kỳ |
| B | 95% | 5% | 20 chu kỳ | \(1 + 0.05\times20 = 2\) chu kỳ |

Trong ví dụ đơn giản, chương trình B có hit rate thấp hơn nhưng AMAT thấp hơn vì miss penalty nhỏ hơn. Điều này có thể xảy ra khi phần lớn miss của B được phục vụ từ L2 nhanh, còn miss của A phải đi đến RAM.

Ngược lại, hit rate cao có thể vẫn tạo nhiều thời gian chờ nếu tổng số truy cập rất lớn hoặc miss penalty cao. Ngoài ra, CPU có thể chồng lấp các miss độc lập nên số miss không chuyển trực tiếp thành số chu kỳ stall.

Để đánh giá, nên xem đồng thời:

- Số lần truy cập và số miss tuyệt đối.
- Hit rate/miss rate tại từng mức cache.
- Miss penalty hoặc phân phối độ trễ truy cập.
- Stall cycles và IPC (instructions per cycle).
- Băng thông bộ nhớ, số miss đang chờ và khả năng chồng lấp truy cập.
- Tính đúng đắn của benchmark và tải nền của hệ thống.

## 12. Đo cache hit/miss trên Linux

Trước tiên, xem cấu hình CPU và cache được kernel công bố:

```bash
lscpu
```

Trên Linux, sysfs cung cấp thông tin chi tiết theo từng cache index:

```bash
ls /sys/devices/system/cpu/cpu0/cache/
cat /sys/devices/system/cpu/cpu0/cache/index0/level
cat /sys/devices/system/cpu/cpu0/cache/index0/type
cat /sys/devices/system/cpu/cpu0/cache/index0/size
cat /sys/devices/system/cpu/cpu0/cache/index0/coherency_line_size
cat /sys/devices/system/cpu/cpu0/cache/index0/ways_of_associativity
cat /sys/devices/system/cpu/cpu0/cache/index0/number_of_sets
```

Không nên giả định `index0` luôn là L1 data cache; hãy đọc `level` và `type` cho từng index. Kích thước line và associativity giúp diễn giải các mẫu truy cập, nhưng không trực tiếp cho biết hit rate của một chương trình.

### Dùng perf

`perf stat` có thể đo các sự kiện phần cứng tổng quát:

```bash
perf stat -e cycles,instructions,cache-references,cache-misses ./program
```

Tùy CPU và kernel, các event tổng quát có thể được ánh xạ tới bộ đếm phần cứng khác nhau. Để xem các event được hỗ trợ:

```bash
perf list
```

Một số CPU cung cấp event riêng cho L1 data cache, L1 instruction cache, LLC, TLB hoặc stall. Hãy xem tài liệu PMU của đúng dòng CPU trước khi diễn giải. `cache-misses` tổng quát không nhất thiết bằng tổng miss ở mọi mức cache và không luôn cho biết chính xác số lần truy cập DRAM.

Có thể tính tỷ lệ miss gần đúng từ các bộ đếm tương thích:

\[
Miss\ Rate \approx \frac{cache\text{-}misses}{cache\text{-}references}
\]

Chỉ dùng tỷ lệ này khi hai event có cùng phạm vi đếm và định nghĩa tương thích trên CPU đang đo. Nếu event đếm ở những phạm vi khác nhau, phép chia có thể gây hiểu nhầm.

### MPKI

Một chỉ số khác là MPKI (Misses Per Kilo Instructions):

\[
MPKI = \frac{Cache\ Misses}{Instructions}\times1000
\]

MPKI chuẩn hóa số miss theo số lệnh đã thực thi. Nó hữu ích khi so sánh các phiên bản chương trình có số lệnh khác nhau, nhưng vẫn cần xác định rõ loại cache miss và bộ đếm được dùng.

## 13. Thực hành: so sánh truy cập tuần tự và truy cập theo stride

Ta có thể tạo một benchmark nhỏ để quan sát ảnh hưởng của locality. Ví dụ dưới đây là khung chương trình C; hãy build với cùng compiler và cờ tối ưu hóa, chạy nhiều lần và xác nhận kết quả được sử dụng để compiler không loại bỏ phép tính.

```c
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
    const size_t count = 1u << 24;
    uint64_t *data = aligned_alloc(64, count * sizeof(*data));
    if (data == NULL) return 1;

    for (size_t i = 0; i < count; ++i) data[i] = i;

    size_t stride = (argc > 1) ? (size_t)strtoull(argv[1], NULL, 10) : 1;
    if (stride == 0 || stride >= count || (stride & 1u) == 0) {
        fputs("stride must be an odd number smaller than count", stderr);
        fputc(10, stderr);
        free(data);
        return 2;
    }

    uint64_t sum = 0;
    for (size_t pass = 0; pass < 4; ++pass) {
        size_t index = 0;
        for (size_t n = 0; n < count; ++n) {
            sum += data[index];
            index = (index + stride) & (count - 1);
        }
    }

    printf("stride=%zu sum=%llu", stride, (unsigned long long)sum);
    fputc(10, stdout);
    free(data);
    return 0;
}
```

Build và chạy với stride khác nhau:

```bash
gcc -std=c11 -O2 -Wall -Wextra cache_walk.c -o cache_walk
./cache_walk 1
./cache_walk 1021
perf stat -e cycles,instructions,cache-references,cache-misses ./cache_walk 1
perf stat -e cycles,instructions,cache-references,cache-misses ./cache_walk 1021
```

Mảng được căn chỉnh theo 64 byte trong ví dụ, nhưng kích thước line thực tế cần kiểm tra trên máy đang chạy. `stride=1` truy cập tuần tự; `stride=1021` truy cập theo bước nhảy lớn. Vì `count` là lũy thừa của 2 và stride là số lẻ, phép cộng chỉ số với mặt nạ `count - 1` sẽ đi qua toàn bộ phần tử đúng một lần trong mỗi lượt. Hai lần chạy vì vậy đọc cùng số phần tử; khác biệt chủ yếu nằm ở thứ tự truy cập và khả năng tận dụng line/prefetch. Mảng 128 MiB thường lớn hơn cache cuối của CPU phổ thông, nhưng cần kiểm tra cấu hình thực tế. So sánh thời gian, số miss trên mỗi lệnh và số miss trên mỗi phần tử, đồng thời chạy lặp lại để giảm nhiễu.

`perf stat` đo toàn bộ tiến trình, bao gồm cả vòng khởi tạo mảng. Vì hai lần chạy có cùng bước khởi tạo, phép so sánh vẫn hữu ích, nhưng bộ đếm không chỉ phản ánh vòng truy cập chính. Nếu cần số liệu riêng cho vòng lặp, hãy dùng benchmark harness hoặc cơ chế điều khiển bộ đếm phù hợp trên hệ thống đo.

Trên một số môi trường C11, `aligned_alloc` yêu cầu kích thước cấp phát là bội số của alignment. Với kích thước ở ví dụ này, số byte là bội số của 64. Nếu compiler hoặc thư viện C không hỗ trợ hàm này, có thể thay bằng cơ chế cấp phát phù hợp của nền tảng.

## 14. Các cách giảm miss trong chương trình

Không phải mọi miss đều có thể loại bỏ. Mục tiêu là giảm miss tốn kém mà không làm tăng chi phí ở nơi khác.

1. **Tăng temporal locality:** tái sử dụng dữ liệu trước khi line bị thay thế; tránh đọc lại dữ liệu từ bộ nhớ chính khi có thể giữ nó trong cache.
2. **Tăng spatial locality:** truy cập phần tử liền kề theo thứ tự phù hợp với cách dữ liệu được lưu.
3. **Blocking/tiling:** chia ma trận hoặc tập dữ liệu lớn thành các tile vừa với cache để tăng tái sử dụng trong từng pha.
4. **Giảm working set:** loại bỏ bản sao dữ liệu không cần thiết, dùng cấu trúc gọn hơn và giải phóng vùng không còn dùng.
5. **Giảm conflict:** điều chỉnh stride, padding hoặc bố trí cấu trúc khi có bằng chứng nhiều block tranh chấp cùng set.
6. **Giảm false sharing:** tách dữ liệu ghi thường xuyên giữa các worker hoặc dùng bộ đệm cục bộ.
7. **Dùng prefetch có kiểm chứng:** chỉ prefetch khi mẫu truy cập dự đoán được và dữ liệu đến đúng thời điểm.
8. **Chọn thuật toán phù hợp:** đôi khi thay đổi thuật toán tạo locality tốt hơn đem lại lợi ích lớn hơn việc tinh chỉnh một vài lệnh.

Tối ưu cache phải giữ tính đúng đắn. Một thay đổi làm giảm miss nhưng tăng số lệnh, tăng bộ nhớ hoặc tạo tranh chấp mới có thể khiến chương trình chậm hơn. Luôn đo trên workload đại diện và kiểm tra kết quả đầu ra.

## 15. Checklist phân tích cache miss

Khi một chương trình chậm do truy cập bộ nhớ, hãy trả lời:

- [ ] Đang đo cache nào: L1 instruction, L1 data, L2 hay LLC?
- [ ] Hit rate và miss rate được tính trên loại truy cập nào?
- [ ] Miss ở L1 có được L2/L3 phục vụ hay phải đến RAM?
- [ ] Miss penalty và stall cycles lớn đến mức nào?
- [ ] Working set của pha xử lý có vừa cache không?
- [ ] Mẫu truy cập có temporal locality và spatial locality tốt không?
- [ ] Có compulsory, capacity, conflict hay coherence miss đáng kể?
- [ ] Có false sharing hoặc tranh chấp cache line giữa các lõi không?
- [ ] Prefetch có chính xác, đúng thời điểm và không gây pollution không?
- [ ] Có nhầm cache miss với TLB miss hoặc page fault không?
- [ ] Bộ đếm PMU có đúng phạm vi và được hỗ trợ trên CPU này không?
- [ ] Benchmark có cùng khối lượng công việc, cùng cấu hình và lặp lại được không?

## 16. Kết nối với phân cấp bộ nhớ và hiệu năng CPU

Cache hit cho phép CPU lấy dữ liệu từ một mức bộ nhớ gần và nhanh. Cache miss yêu cầu hệ thống lấy line từ mức thấp hơn, có thể làm tăng độ trễ và stall. Hit rate, miss rate và miss penalty cùng quyết định AMAT trong mô hình cơ bản; nhiều mức cache giúp một miss ở L1 vẫn có cơ hội được phục vụ nhanh ở L2 hoặc L3.

Các nguyên nhân miss phản ánh những giới hạn khác nhau: compulsory miss xuất hiện khi dữ liệu được chạm lần đầu; capacity miss đến từ working set vượt dung lượng hữu hiệu; conflict miss do các block tranh chấp vị trí ánh xạ; coherence miss phát sinh khi các lõi cập nhật dữ liệu chia sẻ. Locality, blocking, bố trí dữ liệu và prefetching có thể cải thiện hành vi cache, nhưng cần được đánh giá bằng bộ đếm và benchmark đúng phạm vi.

Khi giải thích hiệu năng, đừng dừng ở câu “cache miss nhiều”. Hãy xác định **miss xảy ra ở mức nào, được phục vụ từ đâu, nguyên nhân thuộc nhóm nào và bao nhiêu thời gian CPU thực sự phải chờ**. Bốn câu hỏi đó nối được cấu trúc cache với hành vi chương trình và kết quả đo trên hệ thống thật.
