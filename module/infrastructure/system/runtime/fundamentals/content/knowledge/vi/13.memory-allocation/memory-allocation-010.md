# Đánh đổi giữa tốc độ cấp phát, mức sử dụng và khả năng trả nhớ

Một dịch vụ có thể cấp phát hàng triệu đối tượng nhỏ trong thời gian ngắn, nhưng sau khi xử lý xong, lượng RAM mà hệ điều hành ghi nhận vẫn không giảm. Một bộ cấp phát khác có thể trả bớt trang nhớ về hệ điều hành, nhưng mỗi lần cấp phát lại tốn thêm thời gian. Hiện tượng này phản ánh ba mục tiêu thường phải cân bằng trong quản lý bộ nhớ: **tốc độ cấp phát/giải phóng**, **hiệu quả sử dụng bộ nhớ** và **khả năng trả bộ nhớ không còn cần thiết về cho hệ thống**.

Bài thuộc chương **Cấp phát bộ nhớ** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là các cơ chế hỗ trợ chương trình và phần mềm nói chung khi thực thi, không thuộc riêng một ngôn ngữ. Vì vậy, bài xem xét cả allocator ở tầng thư viện/runtime, vùng heap của tiến trình và cách hệ điều hành quản lý trang nhớ. Các chiến lược có thể xuất hiện trong chương trình native, runtime quản lý đối tượng, dịch vụ nền hoặc hệ thống xử lý dữ liệu.

Sau bài học, bạn có thể:

- Phân biệt cấp phát ở tầng ứng dụng, allocator và hệ điều hành.
- Giải thích vì sao đường cấp phát nhanh thường giữ lại vùng nhớ để tái sử dụng.
- Nhận diện phân mảnh nội bộ, phân mảnh bên ngoài, overhead metadata và bộ nhớ giữ lại.
- So sánh arena, pool, size class, thread-local cache và cấp phát trực tiếp từ hệ điều hành.
- Hiểu vì sao giải phóng một đối tượng không đồng nghĩa RAM của tiến trình giảm ngay.
- Đánh giá các chiến lược theo tốc độ, footprint, locality, mức đồng thời và khả năng trả nhớ.
- Đo và lựa chọn chính sách cấp phát dựa trên vòng đời dữ liệu và workload thực tế.

## 1. Ba mục tiêu thường cạnh tranh

Khi một chương trình yêu cầu bộ nhớ, hệ thống phải tìm một vùng phù hợp, quản lý metadata, bảo đảm căn chỉnh và quyền truy cập, rồi cung cấp địa chỉ cho bên gọi. Khi vùng đó không còn cần thiết, allocator phải ghi nhận nó có thể được tái sử dụng hoặc trả về tầng thấp hơn.

Ba mục tiêu chính:

1. **Tốc độ (allocation/deallocation latency):** cấp phát và giải phóng nhanh, ít khóa, ít thao tác hệ thống, ít chi phí quản lý.
2. **Mức sử dụng bộ nhớ (memory efficiency):** giảm vùng trống không dùng được, giảm overhead, hạn chế phân mảnh và giữ footprint phù hợp.
3. **Khả năng trả nhớ (memory reclamation/return):** thu hồi vùng không còn cần, giảm lượng bộ nhớ allocator giữ và có thể trả trang về hệ điều hành để tiến trình khác sử dụng.

Các mục tiêu có thể xung đột. Một allocator giữ lại các block đã giải phóng trong cache có thể cấp phát lại rất nhanh, nhưng RSS của tiến trình không giảm. Một allocator chủ động trả trang về hệ điều hành có thể giảm footprint, nhưng phải thực hiện thêm công việc khi cần cấp phát lại.

| Mục tiêu | Cách tối ưu thường gặp | Đánh đổi có thể xuất hiện |
|---|---|---|
| Tốc độ | Free list, pool, arena, thread-local cache, tái sử dụng block | Giữ lại vùng trống, tăng fragmentation hoặc footprint |
| Hiệu quả bộ nhớ | Size class phù hợp, coalescing, chọn vùng theo kích thước, kiểm soát lifetime | Tìm vùng phù hợp và hợp nhất block có thể tốn thời gian |
| Trả nhớ về OS | Trim, decommit, unmap, madvise hoặc giảm arena | Tốn chi phí hệ thống, có thể làm lần cấp phát sau chậm hơn |

Không có một allocator tối ưu cho mọi workload. Một ứng dụng xử lý nhiều đối tượng nhỏ tồn tại ngắn có thể cần chiến lược khác với ứng dụng giữ vài vùng dữ liệu lớn trong nhiều giờ.

## 2. Ba tầng của một yêu cầu cấp phát

Khi ứng dụng yêu cầu một vùng nhớ, thao tác có thể đi qua nhiều tầng:

```mermaid
flowchart TD
    A["Ứng dụng yêu cầu vùng nhớ"] --> B["Allocator / runtime"]
    B --> C{"Có block phù hợp trong vùng đang quản lý?"}
    C -- "Có" --> D["Cấp block từ free list / arena / pool"]
    C -- "Không" --> E["Mở rộng heap hoặc yêu cầu vùng mới"]
    E --> F["API bộ nhớ của hệ điều hành"]
    F --> G["Mapping / commit / trang nhớ theo nền tảng"]
    G --> B
    D --> H["Ứng dụng sử dụng địa chỉ"]
```

### 2.1. Tầng ứng dụng

Ứng dụng yêu cầu bộ nhớ để chứa dữ liệu có ý nghĩa đối với công việc: một bản ghi, bộ đệm mạng, ảnh đã giải mã, cấu trúc chỉ mục hoặc đối tượng nghiệp vụ. Tầng này quyết định:

- Kích thước cần dùng.
- Thời gian sống dự kiến.
- Ai sở hữu vùng nhớ và ai được phép giải phóng.
- Dữ liệu có cần khởi tạo hoặc xóa trước khi tái sử dụng không.
- Có thể gom nhiều yêu cầu nhỏ thành một lô hay không.

### 2.2. Tầng allocator/runtime

Allocator nhận yêu cầu từ ứng dụng và quản lý các vùng lớn hơn do hệ điều hành cung cấp. Nó có thể chia vùng lớn thành block nhỏ, lưu free list, quản lý size class, cache theo luồng hoặc pool riêng.

Một yêu cầu cấp phát nhỏ có thể chỉ cần lấy block từ free list mà không gọi kernel. Ngược lại, khi không còn block phù hợp, allocator có thể phải mở rộng heap, ánh xạ thêm vùng hoặc xin thêm trang từ hệ điều hành.

### 2.3. Tầng hệ điều hành

Hệ điều hành quản lý không gian địa chỉ, mapping, trang vật lý, quyền truy cập và backing theo cơ chế nền tảng. Việc cấp phát ở tầng allocator không nhất thiết tương ứng một lần gọi hệ điều hành; nhiều đối tượng có thể dùng chung một arena hoặc trang.

Vì vậy, cần phân biệt:

- **Object/heap in-use:** dữ liệu ứng dụng còn sử dụng.
- **Allocator-reserved/held:** vùng allocator giữ để cấp phát lại.
- **Committed/mapped:** tài nguyên hoặc vùng địa chỉ được hệ điều hành quản lý theo hợp đồng của nó.
- **Resident:** trang hiện đang có mặt trong RAM.

Các chỉ số này không thể thay thế cho nhau.

## 3. Đường cấp phát nhanh và đường cấp phát chậm

Nhiều allocator thiết kế một **fast path** cho trường hợp phổ biến và một **slow path** khi không còn vùng phù hợp hoặc cần thao tác bổ sung.

### 3.1. Fast path

Một đường cấp phát nhanh có thể:

1. Xác định size class phù hợp với kích thước yêu cầu.
2. Kiểm tra cache cục bộ của luồng hoặc free list.
3. Lấy một block có sẵn.
4. Cập nhật metadata tối thiểu.
5. Trả địa chỉ cho ứng dụng.

Nếu block đã được chuẩn bị trước, thao tác có thể tránh khóa toàn cục và không cần yêu cầu thêm bộ nhớ từ hệ điều hành.

### 3.2. Slow path

Nếu không có block phù hợp, allocator có thể:

- Lấy khóa hoặc phối hợp với allocator khác.
- Tìm vùng trống trong arena.
- Hợp nhất các block liền kề đã giải phóng.
- Xin thêm vùng địa chỉ hoặc trang từ hệ điều hành.
- Cập nhật cấu trúc metadata lớn hơn.
- Khởi tạo/zero-fill hoặc thiết lập quyền nếu cần.
- Xử lý áp lực bộ nhớ hoặc thất bại cấp phát.

Slow path thường ít xảy ra hơn nhưng có thể tạo ra đuôi độ trễ dài. Khi đo performance, không nên chỉ đo trung bình; cần quan sát p95/p99 và tỷ lệ yêu cầu đi qua slow path.

### 3.3. Vì sao cấp phát có thể rất nhanh?

Nếu allocator đã có sẵn một block đúng kích thước, cấp phát đôi khi chỉ là lấy một phần tử khỏi danh sách và cập nhật con trỏ. Chi phí đó thấp hơn nhiều so với việc tìm vùng mới, yêu cầu hệ điều hành hoặc đọc dữ liệu từ storage.

Tuy nhiên, tốc độ nhanh này thường dựa vào việc allocator **đã giữ vùng nhớ được cấp từ trước**. Do đó, nhìn thấy ứng dụng giải phóng nhiều đối tượng nhưng RSS không giảm ngay có thể là hành vi bình thường.

## 4. Các chiến lược cấp phát phổ biến

Allocator có thể kết hợp nhiều chiến lược. Những tên dưới đây mô tả họ kỹ thuật, không phải một danh sách bắt buộc mà mọi runtime đều phải triển khai.

### 4.1. Bump-pointer allocation

Một arena có thể duy trì con trỏ tới vị trí trống tiếp theo. Khi có yêu cầu, allocator căn chỉnh con trỏ, trả vùng tại vị trí đó rồi tăng con trỏ lên.

```text
Arena:
| đã dùng | đã dùng | đã dùng | vùng trống................|
                                  ^
                                  next_free

Yêu cầu mới:
    cấp tại next_free
    next_free = next_free + aligned_size
```

Ưu điểm:

- Cấp phát rất nhanh, ít metadata cho từng lần.
- Dữ liệu thường được đặt gần nhau, có locality tốt.
- Phù hợp khi nhiều vùng có vòng đời tương tự và được giải phóng cùng lúc.

Giới hạn:

- Thường không thuận tiện để giải phóng tùy ý từng block.
- Nếu đối tượng sống lâu xen giữa nhiều đối tượng ngắn hạn, khó thu hồi phần trống ở giữa.
- Có thể giữ cả arena chỉ vì một số đối tượng vẫn còn sống.

### 4.2. Free list

Free list lưu các block đã giải phóng để tái sử dụng. Khi cấp phát, allocator lấy block phù hợp; khi giải phóng, nó đưa block trở lại danh sách.

Ưu điểm là có thể tái sử dụng block nhanh. Nhưng nếu kích thước yêu cầu khác nhau, allocator cần chiến lược tìm block, chia block và hợp nhất block; nếu không, có thể xuất hiện phân mảnh.

### 4.3. Segregated size classes

Allocator chia block theo các nhóm kích thước. Ví dụ, một yêu cầu 20 byte có thể được cấp từ nhóm 24 hoặc 32 byte tùy chính sách. Khi giải phóng, block quay về nhóm tương ứng.

| Size class minh họa | Yêu cầu có thể được xếp vào |
|---:|---|
| 16 byte | 1–16 byte |
| 32 byte | 17–32 byte |
| 64 byte | 33–64 byte |
| 128 byte | 65–128 byte |

Ưu điểm:

- Tìm block nhanh.
- Dễ tổ chức cache theo nhóm kích thước.
- Giảm nhu cầu tìm một block tùy ý cho mọi kích thước.

Đánh đổi: yêu cầu nhỏ hơn block có thể làm lãng phí phần dư; các nhóm kích thước và cách phân phối cần phù hợp với workload.

### 4.4. Buddy allocator

Buddy system chia vùng nhớ thành các block theo kích thước dạng lũy thừa hoặc các lớp kích thước liên quan. Khi giải phóng, hai block buddy liền kề có thể được hợp nhất nếu cả hai đều trống.

Cơ chế này giúp việc chia/hợp nhất có cấu trúc và giảm một số dạng phân mảnh bên ngoài. Tuy nhiên, yêu cầu có kích thước nằm giữa hai lớp có thể phải nhận block lớn hơn đáng kể, tạo phân mảnh nội bộ.

### 4.5. Slab/pool cho đối tượng cùng loại

Pool hoặc slab có thể dành sẵn các block cho một loại đối tượng có kích thước và cấu trúc tương tự. Khi ứng dụng cần đối tượng, allocator lấy một slot trống; khi không cần nữa, slot được trả về pool.

Ưu điểm:

- Cấp phát và giải phóng nhanh.
- Metadata có thể được tối ưu theo loại đối tượng.
- Locality tốt khi các đối tượng cùng loại được bố trí gần nhau.

Đánh đổi:

- Pool có thể giữ nhiều slot trống.
- Nếu kích thước hoặc lifetime thay đổi, pool có thể kém hiệu quả.
- Phải reset trạng thái và xử lý tham chiếu cũ trước khi tái sử dụng slot.

## 5. Phân mảnh bộ nhớ và overhead

Một allocator có thể giữ nhiều byte hơn kích thước dữ liệu ứng dụng thực sự cần. Phần chênh lệch đến từ căn chỉnh, metadata, block chưa dùng hết hoặc vùng trống không thể ghép thành block phù hợp.

### 5.1. Phân mảnh nội bộ

**Internal fragmentation** xảy ra khi block được cấp lớn hơn yêu cầu thực tế. Ví dụ ứng dụng cần 33 byte nhưng size class gần nhất là 48 byte; 15 byte chênh lệch không được ứng dụng dùng nhưng vẫn nằm trong block đã cấp.

Các nguồn thường gặp:

- Size class có khoảng cách lớn.
- Căn chỉnh địa chỉ theo yêu cầu CPU/ABI.
- Header hoặc metadata nằm trong block.
- Pool có slot lớn hơn dữ liệu thực tế.

### 5.2. Phân mảnh bên ngoài

**External fragmentation** xảy ra khi tổng vùng trống có thể đủ lớn nhưng bị chia thành nhiều mảnh rời rạc, không đáp ứng yêu cầu cần một block liên tục.

Ví dụ:

```text
| used | free 8 KB | used | free 12 KB | used | free 10 KB |

Tổng free = 30 KB
Yêu cầu một block liên tục 24 KB → có thể thất bại
```

Hợp nhất các block liền kề, chọn allocator phù hợp hoặc gom nhóm theo lifetime có thể giảm vấn đề này. Nhưng không phải mọi allocator đều có thể di chuyển đối tượng đang được ứng dụng tham chiếu để nén heap.

### 5.3. Metadata và căn chỉnh

Allocator cần lưu thông tin để biết block nào đang dùng, kích thước, nhóm, vùng sở hữu hoặc trạng thái. Metadata có thể nằm ngay trước block, trong bảng riêng hoặc được mã hóa theo cấu trúc khác.

Chi phí metadata thường nhỏ trên từng block nhưng có thể đáng kể khi tạo rất nhiều đối tượng nhỏ. Căn chỉnh cũng có thể làm tăng kích thước thực tế so với yêu cầu.

### 5.4. Bộ nhớ giữ lại không nhất thiết là rò rỉ

Sau khi ứng dụng giải phóng một đối tượng, allocator có thể giữ block trong free list hoặc arena để tái sử dụng. Nếu vùng đó vẫn thuộc allocator, RSS có thể không giảm.

Điều này khác với **memory leak**, khi ứng dụng vẫn giữ tham chiếu hoặc allocator không thể nhận biết vùng đã không còn được sử dụng. Cần đo lượng dữ liệu còn sống, lượng vùng allocator giữ và lượng trang resident trước khi kết luận.

## 6. Arena, pool và quản lý theo vòng đời

Một cách giảm chi phí quản lý là tổ chức bộ nhớ theo **nhóm lifetime** thay vì chỉ theo kích thước.

### 6.1. Arena allocation

Arena dành một vùng lớn cho một pha công việc. Các đối tượng được cấp phát từ arena; khi pha kết thúc, toàn bộ arena có thể được reset hoặc giải phóng cùng lúc.

Ví dụ:

```text
Nhận yêu cầu
    └── tạo arena riêng
          ├── dữ liệu parse
          ├── cấu trúc trung gian
          └── dữ liệu kiểm tra
    xử lý xong yêu cầu
    └── reset/giải phóng arena
```

Arena phù hợp khi nhiều đối tượng được tạo gần nhau và kết thúc gần nhau. Nó giảm overhead giải phóng từng đối tượng và giúp locality.

Không phù hợp khi một vài đối tượng sống lâu hơn phần còn lại nhưng buộc arena phải được giữ lại. Một đối tượng nhỏ còn sống có thể giữ cả vùng arena lớn.

### 6.2. Object pool

Pool giữ sẵn các đối tượng hoặc slot có thể tái sử dụng. Nó hữu ích khi:

- Kích thước đối tượng tương đối cố định.
- Tần suất tạo/hủy cao.
- Chi phí khởi tạo đối tượng lớn.
- Cần giới hạn số đối tượng đồng thời.

Nhưng pool cũng có chi phí:

- Bộ nhớ được giữ ngay cả khi tải giảm.
- Cần reset mọi trường trạng thái trước khi tái sử dụng.
- Dữ liệu nhạy cảm có thể còn sót nếu không xóa theo chính sách.
- Pool quá nhỏ làm công việc phải chờ; pool quá lớn làm tăng footprint.

### 6.3. Nhóm theo lifetime

Nếu các đối tượng có thời gian sống tương tự được đặt cùng vùng, allocator dễ thu hồi cả vùng khi chúng cùng hết hạn. Nếu đối tượng ngắn hạn và dài hạn xen lẫn, vùng nhớ có thể bị giữ lâu vì chỉ một số đối tượng còn sống.

Vì vậy, **lifetime pattern** đôi khi quan trọng hơn kích thước đối tượng khi thiết kế arena hoặc pool.

## 7. Cache theo luồng và cấp phát đồng thời

Trong ứng dụng đa luồng, nhiều luồng có thể yêu cầu cấp phát cùng lúc. Nếu mọi thao tác đều đi qua một khóa toàn cục, allocator có thể trở thành điểm tranh chấp.

### 7.1. Thread-local cache

Allocator có thể giữ một số block trống trong cache riêng của từng luồng. Khi luồng đó cấp phát, nó lấy block cục bộ mà không cần khóa chung trong đường thường gặp.

Ưu điểm:

- Giảm contention.
- Cải thiện độ trễ cấp phát phổ biến.
- Có thể tăng locality vì luồng thường tái sử dụng vùng nó vừa dùng.

Đánh đổi:

- Một luồng có thể giữ nhiều block mà luồng khác đang cần.
- Tổng vùng giữ lại có thể tăng theo số luồng.
- Block được giải phóng từ luồng A nhưng cấp phát bởi luồng B cần cơ chế chuyển giao/remote free.
- Khi tải giảm, cache cục bộ có thể không tự co lại ngay.

### 7.2. Remote free

Một luồng có thể cấp phát đối tượng nhưng luồng khác mới là bên giải phóng. Allocator cần quyết định block quay về cache của luồng nào, arena nào hoặc hàng đợi trung gian nào.

Thiết kế không phù hợp có thể tạo hàng đợi remote free lớn, trì hoãn tái sử dụng hoặc tăng chi phí đồng bộ. Do đó, workload có phân phối quyền sở hữu khác với vòng đời tạo/hủy cần được đo riêng.

### 7.3. False sharing và locality

Hai luồng cập nhật các dữ liệu độc lập nhưng nằm trên cùng cache line có thể gây **false sharing**: phần cứng phải phối hợp quyền sở hữu cache line dù hai luồng không thật sự chia sẻ biến logic.

Allocator có thể ảnh hưởng bố trí dữ liệu và căn chỉnh, nên chiến lược cấp phát có thể tác động tới hiệu năng cache CPU. Tuy nhiên, tăng padding hoặc tách vùng cũng làm tăng footprint. Cần profiler và đo workload thực tế trước khi thay đổi bố trí.

## 8. Vì sao free không làm RAM giảm ngay?

Một lời gọi giải phóng thường chỉ thông báo cho allocator rằng block không còn được ứng dụng sử dụng. Allocator có thể giữ block để tái cấp phát. Để trả trang về hệ điều hành, cần nhiều điều kiện hơn.

### 8.1. Các bước thu hồi ở nhiều tầng

```mermaid
flowchart TD
    A["Ứng dụng không còn dùng đối tượng"] --> B["Free / trả object cho allocator"]
    B --> C["Block trở thành reusable trong arena/pool"]
    C --> D{"Có thể thu hồi một vùng trang hoàn chỉnh?"}
    D -- "Chưa" --> E["Giữ lại để cấp phát nhanh sau"]
    D -- "Có" --> F["Allocator trim/decommit/unmap hoặc báo OS"]
    F --> G["OS có thể reclaim hoặc dùng lại trang"]
```

Một block nhỏ được free có thể nằm giữa các block còn sống. Allocator không thể trả toàn bộ trang chứa nó về OS nếu trang vẫn còn dữ liệu đang sử dụng hoặc không đáp ứng điều kiện thu hồi.

### 8.2. Trang trống nhưng allocator vẫn giữ

Ngay cả khi một vùng đã trống hoàn toàn, allocator có thể giữ nó trong arena hoặc cache vì dự đoán sắp có yêu cầu mới. Điều này giúp lần cấp phát sau nhanh hơn và tránh lặp lại thao tác hệ điều hành.

Chính sách giữ lại có thể dựa trên:

- Kích thước vùng.
- Tần suất cấp phát gần đây.
- Số luồng và mức đồng thời.
- Mức áp lực bộ nhớ.
- Ngưỡng trim hoặc thời gian không sử dụng.
- Cấu trúc heap và khả năng hợp nhất vùng.

### 8.3. RSS và committed memory có thể khác nhau

Trả trang khỏi working set không nhất thiết giống decommit hoặc unmap. Một trang có thể không còn resident nhưng mapping/commit vẫn tồn tại. Ngược lại, một số allocator có thể trả bớt mapping hoặc decommit vùng, làm các chỉ số khác thay đổi.

Khi đọc số liệu, phải biết công cụ đang đo RSS, working set, private bytes, commit charge, virtual size hay heap in-use.

## 9. Các cách trả bộ nhớ về hệ điều hành

Tên gọi và semantics phụ thuộc hệ điều hành, allocator và loại mapping. Những kỹ thuật sau mô tả các họ cơ chế thường gặp.

### 9.1. Trim hoặc release vùng cuối heap

Nếu phần trống nằm ở cuối vùng heap mà allocator có thể co lại, allocator có thể yêu cầu hệ điều hành giảm kích thước vùng heap hoặc trả phần đuôi. Đây là trường hợp thuận lợi vì vùng có thể được thu hồi liên tục.

Nếu vùng trống nằm xen giữa các vùng đang dùng, việc co heap đơn giản thường không thể trả phần đó.

### 9.2. Decommit

Một số hệ điều hành cho phép bỏ cam kết tài nguyên của một phần vùng địa chỉ nhưng vẫn giữ reservation. Khi cần, allocator có thể commit lại vùng đó. Điều này giúp giảm cam kết nhưng vẫn giữ bố cục địa chỉ.

Decommit không nhất thiết đồng nghĩa unmap toàn bộ vùng hoặc trả mọi cấu trúc quản lý.

### 9.3. Unmap/release

Allocator có thể bỏ mapping và trả vùng địa chỉ về hệ điều hành nếu toàn bộ mapping có thể được giải phóng. Khi đó, lần cấp phát sau có thể phải tạo mapping mới.

### 9.4. Thông báo vùng không còn cần

Một số API cho phép ứng dụng hoặc allocator thông báo rằng một vùng mapping không cần giữ nội dung hiện tại, để hệ điều hành có thể reclaim hoặc loại bỏ trang theo semantics của API. Cách xử lý khác nhau: có API có thể bỏ trang resident nhưng giữ mapping; có API cho phép discard nội dung và cần khởi tạo lại trước khi dùng.

Không nên dùng một API như thể nó có cùng hành vi trên mọi hệ điều hành. Cần xác định rõ:

- Mapping có còn tồn tại không?
- Nội dung có được giữ hay bị discard?
- Trang có thể được nạp lại từ tệp không?
- Vùng có cần commit lại không?
- Địa chỉ ảo có còn được giữ không?

## 10. Chiến lược giữ lại hay trả bớt bộ nhớ

Allocator phải quyết định khi nào giữ vùng trống để tái sử dụng và khi nào trả về hệ điều hành. Đây là một bài toán chính sách.

| Chiến lược | Lợi ích | Chi phí/rủi ro |
|---|---|---|
| Giữ lại block trống trong free list | Tái cấp phát nhanh | Footprint có thể duy trì cao |
| Giữ arena theo luồng | Giảm contention | Tổng bộ nhớ giữ có thể tăng theo số luồng |
| Trim thường xuyên | Giảm vùng allocator giữ lại | Tăng syscall/commit lại/page fault về sau |
| Chỉ trim khi áp lực bộ nhớ | Giữ tốc độ bình thường, giảm khi cần | Cần nhận biết pressure và chính sách hợp lý |
| Giải phóng arena theo pha | Thu hồi nhanh cả nhóm đối tượng | Không phù hợp nếu còn đối tượng sống lâu |
| Giữ pool cố định | Độ trễ ổn định, giới hạn số đối tượng | Dùng bộ nhớ ngay cả khi tải thấp |

### 10.1. Hysteresis

Nếu allocator trim ngay khi có một lượng nhỏ bộ nhớ trống rồi lại xin thêm ngay sau đó, hệ thống có thể dao động liên tục giữa trả và xin bộ nhớ. Điều này làm tăng chi phí và tạo độ trễ.

Một chính sách có thể dùng **hysteresis**: chỉ trim khi vùng trống vượt ngưỡng đủ lớn hoặc áp lực bộ nhớ đạt điều kiện; sau khi trim, giữ một mức dự trữ để tránh xin lại ngay. Cách này cân bằng giữa footprint và tốc độ.

### 10.2. Memory pressure

Một allocator có thể phản ứng khác nhau tùy áp lực bộ nhớ:

- Khi RAM dồi dào và workload ổn định, giữ cache để cấp phát nhanh.
- Khi tải giảm, giảm dần cache hoặc trim các vùng ít dùng.
- Khi hệ thống báo áp lực, chủ động trả bớt trang hoặc giảm pool.
- Khi cấp phát thất bại, chuyển sang đường xử lý lỗi, giảm tải hoặc từ chối công việc.

Không phải allocator nào cũng tự nhận được tín hiệu memory pressure. Có trường hợp ứng dụng hoặc bộ quản lý hạ tầng phải phối hợp.

## 11. Locality và tác động lên hiệu năng

Tốc độ cấp phát không chỉ là thời gian gọi allocator. Bố trí dữ liệu ảnh hưởng tới cache CPU, TLB, page fault và số lần truy cập bộ nhớ.

### 11.1. Spatial locality

**Spatial locality** là xu hướng truy cập các địa chỉ gần nhau. Nếu các đối tượng thường được sử dụng cùng nhau nằm gần nhau, CPU có thể tận dụng cache line và giảm truy cập bộ nhớ chậm.

Arena hoặc slab có thể giúp gom các đối tượng liên quan. Nhưng nếu gom các đối tượng không có cùng lifetime, vùng nhớ có thể khó thu hồi.

### 11.2. Temporal locality

**Temporal locality** là xu hướng một dữ liệu được truy cập lại trong khoảng thời gian gần. Pool hoặc thread-local cache có thể giúp tái sử dụng dữ liệu/vùng nhớ gần với nơi vừa dùng.

Tuy nhiên, giữ quá nhiều block chỉ vì dự đoán tái sử dụng có thể làm tăng footprint và giảm khả năng cấp cho workload khác.

### 11.3. TLB và page locality

Khi chương trình truy cập nhiều vùng địa chỉ phân tán, TLB có thể phải thay thế entry thường xuyên hơn. Cấu trúc dữ liệu và cách allocator đặt trang có thể ảnh hưởng tới locality của truy cập.

Huge pages hoặc các kỹ thuật bố trí đặc biệt có thể cải thiện một số workload, nhưng có thể làm tăng phân mảnh, chi phí cấp phát hoặc giảm tính linh hoạt. Không nên chọn chỉ vì một chỉ số microbenchmark.

## 12. Căn chỉnh, zeroing và an toàn khi tái sử dụng

Allocator không chỉ cấp đúng số byte; nó còn phải đáp ứng căn chỉnh và các yêu cầu bảo vệ dữ liệu.

### 12.1. Alignment

Một số kiểu dữ liệu hoặc thao tác phần cứng cần địa chỉ căn chỉnh theo ranh giới nhất định. Allocator có thể làm tròn kích thước hoặc địa chỉ theo alignment phù hợp. Phần padding tạo thêm internal fragmentation nhưng giúp truy cập đúng và hiệu quả theo ABI/CPU.

### 12.2. Zero-initialization

Một số API hoặc kiểu cấp phát bảo đảm vùng nhớ mới có giá trị ban đầu bằng 0; một số API chỉ trả vùng chưa khởi tạo theo hợp đồng. Việc zero-fill có chi phí CPU và có thể khiến trang trở thành resident khi chạm vào.

Không được giả định mọi allocator đều xóa dữ liệu cũ trước khi tái sử dụng block. Nếu dữ liệu nhạy cảm được lưu trong vùng nhớ, ứng dụng hoặc allocator cần chính sách xóa phù hợp trước khi trả vùng cho một bên không tin cậy.

### 12.3. Use-after-free và stale reference

Khi block được giải phóng và tái sử dụng, một tham chiếu cũ còn sót lại có thể truy cập dữ liệu mới của đối tượng khác. Đây là lỗi **use-after-free**. Pool tái sử dụng nhanh có thể làm lỗi này khó tái hiện vì địa chỉ vẫn hợp lệ nhưng nội dung đã thuộc đối tượng khác.

Các cơ chế như generation counter, handle gián tiếp, poisoning/debug allocator hoặc kiểm tra ownership có thể hỗ trợ phát hiện lỗi, tùy kiến trúc.

## 13. Bộ thu gom rác và quản lý bộ nhớ tự động

Một số runtime có bộ thu gom rác (*garbage collector*), một số dùng tham chiếu đếm hoặc cơ chế quản lý khác, và nhiều chương trình dùng cấp phát/giải phóng tường minh. Dù cách xác định vùng không còn cần khác nhau, **thu hồi đối tượng ở tầng runtime** vẫn cần được phân biệt với **trả trang về hệ điều hành**.

### 13.1. Thu hồi đối tượng không nhất thiết trả trang

Bộ thu gom rác có thể xác định một nhóm đối tượng không còn được tham chiếu và đánh dấu vùng chứa chúng là có thể tái sử dụng. Nhưng allocator/GC heap có thể giữ các trang đó để cấp phát đối tượng mới. Vì vậy:

- Số đối tượng sống giảm.
- Dung lượng heap có thể tái sử dụng tăng.
- RSS có thể chưa giảm.

Đây không nhất thiết là lỗi. Nếu workload tiếp tục tạo đối tượng tương tự, giữ vùng nhớ có thể cải thiện hiệu năng.

### 13.2. Thu gom đồng thời và compact

Một số GC có thể thu gom đồng thời với luồng ứng dụng hoặc di chuyển đối tượng để giảm phân mảnh. Các cơ chế này có chi phí đồng bộ, metadata và cập nhật tham chiếu. Safepoint hoặc barrier có thể được dùng theo thiết kế runtime, nhưng không phải GC nào cũng triển khai cùng cách.

### 13.3. Giải phóng về OS là một quyết định khác

Sau khi heap có vùng trống, runtime cần quyết định có giữ lại, decommit, unmap hoặc thông báo hệ điều hành có thể reclaim hay không. Việc trả trang có thể làm lần cấp phát sau chậm hơn vì phải xin hoặc làm resident lại.

Do đó, khi thấy heap đã thu gom nhưng process RSS không giảm, cần kiểm tra chính sách heap/GC và chỉ số hệ điều hành thay vì kết luận ngay GC không hoạt động.

## 14. Đo lường: không chỉ benchmark một lệnh malloc/free

Một benchmark chỉ lặp lại cấp phát và giải phóng cùng kích thước có thể phản ánh fast path của allocator, nhưng không đại diện cho workload thật.

### 14.1. Các chỉ số cần đo

| Chỉ số | Câu hỏi |
|---|---|
| Allocation latency p50/p95/p99 | Cấp phát nhanh đến mức nào và đuôi chậm ra sao? |
| Deallocation latency | Giải phóng tốn bao nhiêu thời gian? |
| Throughput | Có bao nhiêu thao tác cấp phát/giải phóng mỗi giây? |
| Peak live bytes | Dữ liệu thực sự còn sống đạt đỉnh bao nhiêu? |
| Allocator-held/reserved bytes | Allocator giữ bao nhiêu vùng để tái sử dụng? |
| RSS/working set | Tiến trình đang chiếm bao nhiêu trang resident theo công cụ? |
| Commit/private bytes | Hệ điều hành ghi nhận cam kết hoặc bộ nhớ riêng thế nào? |
| Fragmentation ratio | Bao nhiêu vùng/byte không dùng được do bố trí và kích thước? |
| System calls/page faults | Đường cấp phát có thường xuyên chạm OS hoặc gây fault không? |
| Lock contention | Các luồng có tranh chấp allocator không? |

Tên và cách tính chỉ số phụ thuộc allocator và hệ điều hành. Cần ghi rõ định nghĩa khi so sánh.

### 14.2. Workload cần kiểm thử

- Nhiều đối tượng nhỏ, lifetime ngắn.
- Ít vùng lớn, lifetime dài.
- Kích thước hỗn hợp và phân phối ngẫu nhiên.
- Đối tượng ngắn/dài xen kẽ.
- Cấp phát và giải phóng từ nhiều luồng.
- Một luồng cấp phát, luồng khác giải phóng.
- Tải tăng đột ngột rồi giảm về thấp.
- Chu kỳ warm-up, steady state và memory pressure.

### 14.3. Đo cả giai đoạn sau khi giải phóng

Sau khi free một lượng lớn đối tượng, theo dõi theo thời gian:

1. Heap in-use giảm khi nào?
2. Allocator-held bytes có giảm không?
3. RSS/working set có giảm không?
4. Commit hoặc virtual size có thay đổi không?
5. Khi tải quay lại, độ trễ cấp phát tăng bao nhiêu?

Một allocator có thể giữ RSS cao nhưng cho lần cấp phát tiếp theo rất nhanh. Một allocator khác có thể trả RSS nhanh nhưng cần chi phí đáng kể khi workload quay lại. Cần đánh giá cả hai pha.

## 15. Ví dụ tính toán: pool nhanh nhưng giữ nhiều bộ nhớ

Giả sử một dịch vụ xử lý các đối tượng có kích thước yêu cầu trung bình 700 byte. Pool cấp slot 1 KiB để đơn giản hóa quản lý. Trong thời điểm cao tải, có 100.000 slot được tạo; sau đó chỉ 10.000 slot còn đang dùng.

| Thành phần | Dung lượng |
|---|---:|
| Kích thước slot | 1 KiB |
| Số slot được giữ | 100.000 |
| Số slot đang dùng | 10.000 |
| Dữ liệu yêu cầu trung bình mỗi slot đang dùng | 700 byte |
| Tổng dung lượng pool giữ | Xấp xỉ 100 MiB |
| Số slot trống có thể tái sử dụng | 90.000 |

Ở thời điểm tải thấp:

- Dữ liệu ứng dụng đang dùng chỉ chiếm khoảng 7 MiB theo phép tính trung bình.
- Pool vẫn giữ xấp xỉ 100 MiB slot.
- 90 MiB còn lại là khả năng tái sử dụng, không phải 90 MiB dữ liệu nghiệp vụ còn sống.
- RSS có thể không giảm tương ứng vì pool vẫn giữ vùng nhớ; số đo thực tế còn phụ thuộc trang nào resident và metadata.

### 15.1. Giữ pool hay co pool?

Nếu tải tăng trở lại sau vài giây, giữ pool có thể tránh chi phí tạo slot và page fault. Nếu tải thấp kéo dài nhiều giờ, co pool có thể trả bớt bộ nhớ cho hệ thống.

Một chính sách có thể:

- Giữ mức pool tối thiểu để đáp ứng tải nền.
- Chỉ giữ số slot cao hơn trong một khoảng thời gian ngắn sau peak.
- Co dần khi tải thấp kéo dài.
- Tăng lại có giới hạn khi tải quay lại.
- Theo dõi p99 và memory pressure để điều chỉnh ngưỡng.

Các ngưỡng cần được đo và cấu hình theo workload, không suy ra từ ví dụ.

## 16. Chọn chiến lược theo loại workload

| Đặc điểm workload | Chiến lược có thể phù hợp | Lý do/đánh đổi |
|---|---|---|
| Nhiều đối tượng nhỏ, sống ngắn theo một yêu cầu | Arena hoặc region allocation | Cấp nhanh, giải phóng cả pha; cần lifetime đồng nhất |
| Nhiều đối tượng cùng loại, tạo/hủy thường xuyên | Pool/slab | Tái sử dụng slot nhanh; có thể giữ footprint khi tải giảm |
| Nhiều luồng cấp phát độc lập | Thread-local cache hoặc allocator phân vùng | Giảm contention; có thể tăng bộ nhớ giữ lại |
| Vùng dữ liệu lớn, lifetime riêng | Mapping/cấp phát lớn riêng | Dễ quản lý và trả nguyên vùng; chi phí OS có thể cao hơn |
| Tải thay đổi mạnh | Cache có ngưỡng trim/hysteresis | Cân bằng tốc độ khi peak và footprint khi idle |
| Bộ nhớ rất hạn chế | Pool giới hạn, backpressure, reclaim chủ động | Kiểm soát peak; có thể phải từ chối/chờ công việc |
| Dữ liệu cần locality cao | Arena/struct-of-arrays hoặc bố trí theo truy cập | Có thể cải thiện cache; cần đánh giá fragmentation và lifetime |
| Độ trễ p99 quan trọng | Preallocate, pool, tránh slow path trên đường yêu cầu | Dùng thêm bộ nhớ để giảm biến động độ trễ |

Không nên chọn allocator chỉ dựa trên benchmark tổng quát. Cấu trúc dữ liệu, lifetime, phân phối kích thước, mức đồng thời và chính sách bộ nhớ của nền tảng có thể làm kết quả thay đổi đáng kể.

## 17. Chẩn đoán các triệu chứng thường gặp

| Triệu chứng | Khả năng | Cách kiểm tra |
|---|---|---|
| Free nhiều nhưng RSS không giảm | Allocator giữ block/arena; trang chưa đủ điều kiện trả về OS | So sánh heap in-use, allocator-held bytes, RSS và mapping |
| Cấp phát nhanh lúc đầu, chậm khi tải tăng | Fast path hết block; slow path, mở rộng heap hoặc contention | Đo latency theo phân vị, số lần xin OS, lock contention |
| RSS tăng sau peak rồi giữ cao | Pool/cache giữ vùng trống; fragmentation; dữ liệu vẫn sống | Xem live bytes, cache size, arena và chính sách trim |
| RAM tăng liên tục qua nhiều chu kỳ | Leak, cache không giới hạn, pool không co hoặc lifetime không phù hợp | Theo dõi live object, retained bytes và heap snapshot |
| Nhiều luồng làm allocator chậm | Khóa chung, remote free hoặc phân vùng kém | Profile allocator contention và luồng cấp phát/giải phóng |
| Một yêu cầu nhỏ làm cấp phát lớn | Size class, alignment hoặc pool slot quá lớn | Kiểm tra phân phối size và internal fragmentation |
| Bộ nhớ trống tổng đủ nhưng không cấp block lớn | External fragmentation hoặc thiếu dải địa chỉ liên tục | Xem layout heap/arena và khả năng coalescing |
| Sau trim, lần chạy tiếp theo chậm | Phải xin mapping/commit hoặc làm resident lại | Đo page fault, system calls và first-touch latency |
| Container bị OOM dù host còn RAM | Memory limit của container/cgroup | Xem memory.current, limit và event theo nền tảng |

### 17.1. Phân biệt leak, cache và retention có chủ đích

Ba tình huống có thể trông giống nhau trên RSS:

- **Leak:** bộ nhớ không còn cần nhưng ứng dụng vẫn giữ tham chiếu hoặc allocator không thể thu hồi do lỗi quản lý.
- **Cache/pool:** bộ nhớ được giữ có chủ đích để tái sử dụng và có chính sách giới hạn/eviction.
- **Allocator retention:** đối tượng đã free nhưng allocator giữ vùng để phục vụ yêu cầu sau.

Muốn phân biệt, cần biết vùng nào còn live, vùng nào reusable và vùng nào có thể trả về OS. RSS một mình không trả lời được.

## 18. Các ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Free một object thì RAM phải giảm ngay.” | Block có thể chỉ được trả về allocator và giữ để tái sử dụng. |
| “Allocator giữ RAM nghĩa là memory leak.” | Có thể là retention/cache có chủ đích; cần kiểm tra live bytes và chính sách. |
| “Cấp phát nhanh nhất luôn là tốt nhất.” | Fast path có thể tăng footprint, fragmentation và chi phí khi tải giảm. |
| “Pool luôn tiết kiệm bộ nhớ.” | Pool giảm overhead tạo/hủy nhưng có thể giữ nhiều slot trống. |
| “Arena có thể giải phóng từng object tùy ý.” | Arena thường phù hợp giải phóng theo vùng/pha; free riêng lẻ có thể không thu hồi được vùng. |
| “RSS bằng tổng dữ liệu ứng dụng còn sống.” | RSS còn gồm mapping, cache, stack, thư viện và trang chia sẻ theo cách tính công cụ. |
| “Trim càng thường xuyên càng tốt.” | Trim liên tục có thể làm lần cấp phát tiếp theo chậm và gây dao động. |
| “Thread-local cache chỉ có lợi.” | Nó giảm contention nhưng có thể giữ bộ nhớ riêng ở nhiều luồng. |
| “GC thu gom xong thì OS phải nhận lại trang ngay.” | Heap có thể giữ trang để tái sử dụng; thu hồi object khác trả trang về OS. |
| “Một allocator tốt cho mọi workload.” | Kết quả phụ thuộc size, lifetime, concurrency, locality và memory pressure. |

## 19. Ghi nhớ và áp dụng

Khi đánh giá allocator hoặc một hiện tượng bộ nhớ không giảm sau giải phóng, hãy đặt năm câu hỏi:

1. **Dữ liệu nào còn sống?** Phân biệt object live với block đã free.
2. **Ai đang giữ vùng nhớ?** Ứng dụng, allocator, pool, runtime hay hệ điều hành?
3. **Có thể tái sử dụng ngay không?** Block có đúng size class, arena và luồng phù hợp không?
4. **Có thể trả trang về OS không?** Trang có hoàn toàn trống, mapping có thể trim/decommit/unmap và chính sách có cho phép không?
5. **Đánh đổi nào phù hợp workload?** Độ trễ p99, footprint, locality, contention và khả năng co sau peak quan trọng đến mức nào?

**Tốc độ cấp phát** thường được cải thiện bằng cách tái sử dụng block, pool, arena và cache. **Hiệu quả sử dụng bộ nhớ** phụ thuộc kích thước block, lifetime, metadata và phân mảnh. **Khả năng trả nhớ** phụ thuộc việc vùng có thể thu hồi ở tầng allocator và hệ điều hành, không chỉ việc ứng dụng đã gọi free.

Trong **RUNTIME_FUNDAMENTALS**, cần nhìn cấp phát như một chuỗi quản lý qua nhiều tầng: ứng dụng quyết định lifetime, allocator tổ chức và tái sử dụng block, còn hệ điều hành quản lý mapping và trang vật lý. Hiểu đúng các tầng này giúp cân bằng tốc độ, footprint và khả năng trả bộ nhớ theo workload thực tế, độc lập với ngôn ngữ lập trình.
