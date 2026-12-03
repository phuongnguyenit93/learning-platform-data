# Phân mảnh bên trong, phân mảnh bên ngoài và khả năng gộp vùng trống

Khi chương trình yêu cầu cấp phát bộ nhớ, bộ cấp phát thường phải tìm một vùng phù hợp trong những vùng nó đang quản lý. Kích thước vùng được cấp không phải lúc nào cũng đúng bằng kích thước yêu cầu; đồng thời, sau nhiều lần cấp phát và giải phóng, các vùng trống có thể bị chia thành nhiều mảnh nhỏ. Vì vậy, một hệ thống có thể còn nhiều bộ nhớ trống nhưng vẫn khó đáp ứng một yêu cầu cấp phát lớn.

Hai hiện tượng quan trọng là **phân mảnh bên trong (internal fragmentation)** và **phân mảnh bên ngoài (external fragmentation)**. Khi các block liền kề được giải phóng, allocator có thể **gộp vùng trống (coalescing)** để tạo block lớn hơn. Hiểu các hiện tượng này giúp giải thích vì sao bộ nhớ bị lãng phí, vì sao cấp phát thất bại và cách chọn chiến lược quản lý bộ nhớ phù hợp.

Bài học thuộc chương **Cấp phát bộ nhớ** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các ví dụ mô tả allocator quản lý vùng nhớ trong heap hoặc pool; chi tiết thực tế tùy hệ điều hành, runtime, allocator và loại tài nguyên.

## 1. Cấp phát bộ nhớ luôn có đơn vị quản lý

Ứng dụng có thể yêu cầu một vùng nhớ với kích thước tùy ý, chẳng hạn 13 byte, 70 byte hoặc 1.000 byte. Tuy nhiên, allocator thường quản lý bộ nhớ theo các đơn vị có quy tắc:

- **Block/chunk:** đơn vị allocator cấp hoặc thu hồi cho một yêu cầu.
- **Size class:** nhóm kích thước block mà allocator hỗ trợ.
- **Alignment:** yêu cầu căn chỉnh địa chỉ theo ranh giới nhất định.
- **Metadata:** thông tin allocator cần để biết block nào đang dùng, block nào trống, kích thước và liên kết của chúng.
- **Arena/pool/region:** vùng lớn hơn mà allocator quản lý và chia thành các block nhỏ.

Do alignment, metadata hoặc size class, yêu cầu 13 byte có thể được phục vụ bằng block 16, 24 hoặc 32 byte tùy allocator. Phần chênh lệch có thể là **internal fragmentation**.

Mặt khác, sau chuỗi cấp phát và giải phóng xen kẽ, các block trống có thể nằm rải rác giữa những block còn được sử dụng. Tổng dung lượng trống có thể đủ lớn nhưng không có một block liền mạch đủ lớn. Đây là **external fragmentation**.

## 2. Phân mảnh bên trong (internal fragmentation)

**Phân mảnh bên trong** là phần dung lượng nằm bên trong vùng đã cấp phát nhưng không được yêu cầu sử dụng, do allocator cấp một block lớn hơn nhu cầu hoặc do cách bố trí/alignment/đơn vị cấp phát.

Ví dụ, ứng dụng yêu cầu 13 byte nhưng allocator cấp block 16 byte:

```text
Block được cấp: 16 byte
+-----------------------+
| 13 byte dùng | 3 byte |
+-----------------------+
                ^^^^^^^
             phần dư nội bộ
```

Trong ví dụ đơn giản, 3 byte là phần lãng phí bên trong block. Ứng dụng không thể tùy ý cấp phát phần dư đó cho một yêu cầu độc lập vì allocator đã coi toàn bộ block là thuộc về yêu cầu đầu tiên.

### 2.1. Nguyên nhân thường gặp

- **Alignment:** địa chỉ bắt đầu phải chia hết cho một bội số nhất định; kích thước block có thể được làm tròn để giữ căn chỉnh cho block kế tiếp.
- **Size classes:** allocator gom yêu cầu vào các nhóm kích thước chuẩn để tăng tốc độ tìm và tái sử dụng block.
- **Đơn vị cấp phát cố định:** pool hoặc slab có thể chia vùng thành các slot cùng kích thước, dù đối tượng thực tế nhỏ hơn.
- **Metadata và header:** allocator có thể dành thêm chỗ cho kích thước, trạng thái, checksum hoặc liên kết free list.
- **Làm tròn theo trang hoặc block:** một số cơ chế cấp phát lớn lấy vùng theo page hoặc extent, khiến phần cuối vùng chưa được ứng dụng sử dụng.

Không phải mọi byte metadata đều được tính là internal fragmentation theo cùng một định nghĩa. Khi đo, cần nói rõ đang tính phần dư trong block, header, padding hay tổng overhead của allocator.

### 2.2. Ví dụ tính internal fragmentation

Giả sử allocator dùng size class theo bội số 16 byte và làm tròn yêu cầu lên size class gần nhất:

| Kích thước yêu cầu | Block được cấp | Phần dư nội bộ |
| ---: | ---: | ---: |
| 13 byte | 16 byte | 3 byte |
| 17 byte | 32 byte | 15 byte |
| 31 byte | 32 byte | 1 byte |
| 33 byte | 48 byte | 15 byte |

Với bốn yêu cầu trên:

- Tổng dữ liệu ứng dụng yêu cầu: `13+17+31+33=94` byte.
- Tổng dung lượng block cấp: `16+32+32+48=128` byte.
- Phần dư nội bộ: `128-94=34` byte.

Tỷ lệ phần dư so với dung lượng block được cấp trong ví dụ:

```text
34 / 128 * 100% ≈ 26.6%
```

Đây chỉ là ví dụ với size class giả định. Tỷ lệ thực tế phụ thuộc phân bố kích thước yêu cầu và chiến lược allocator.

### 2.3. Khi nào internal fragmentation tăng?

Internal fragmentation có thể tăng khi:

- Kích thước yêu cầu thường nằm ngay phía trên ranh giới size class.
- Pool dùng slot lớn để chứa nhiều loại đối tượng nhỏ.
- Alignment cao hơn mức dữ liệu thực sự cần.
- Block lớn được giữ cho đối tượng nhỏ trong thời gian dài.
- Allocator dùng đơn vị cấp phát thô để giảm chi phí quản lý.

Internal fragmentation không nhất thiết là lỗi. Cấp phát theo size class có thể giảm chi phí tìm kiếm, metadata và đồng bộ; phần dư là một đánh đổi để tăng tốc độ hoặc đơn giản hóa quản lý.

## 3. Phân mảnh bên ngoài (external fragmentation)

**Phân mảnh bên ngoài** xảy ra khi tổng dung lượng trống đủ đáp ứng một yêu cầu, nhưng dung lượng đó bị chia thành các vùng không liền kề và không thể kết hợp ngay thành một block đủ lớn.

Ví dụ, một vùng heap có 100 đơn vị:

```text
Sau nhiều lần cấp phát:
+----------+------+----------+------+----------+
| Đang dùng| Trống| Đang dùng|Trống | Đang dùng|
|   20     |  10  |    25    |  15  |    30    |
+----------+------+----------+------+----------+

Tổng vùng trống = 10 + 15 = 25
Yêu cầu mới = 20
```

Tổng dung lượng trống là 25, lớn hơn yêu cầu 20. Nhưng block trống lớn nhất chỉ có 15 đơn vị, nên allocator cần một block liền mạch 20 đơn vị sẽ không thể cấp phát từ bố cục hiện tại.

### 3.1. Nguyên nhân thường gặp

- Cấp phát các block có kích thước khác nhau trong cùng vùng.
- Giải phóng các block theo thứ tự khác với thứ tự cấp phát.
- Các block còn sống nằm xen kẽ giữa những block đã giải phóng.
- Các đối tượng có vòng đời rất khác nhau được đặt gần nhau.
- Allocator giữ các vùng trống ở nhiều arena hoặc pool riêng, không thể tự do dùng chung ngay.

External fragmentation thường được nhắc đến với cấp phát vùng nhớ liên tục. Ở cấp độ heap allocator, một yêu cầu block lớn cần tìm được một khoảng địa chỉ ảo liên tục đủ lớn trong arena hoặc extent mà allocator quản lý. Ở cấp độ cấp phát trang vật lý, hệ thống có thể gặp vấn đề tìm các frame liền kề nếu cơ chế yêu cầu trang vật lý liên tục.

### 3.2. Tổng vùng trống không cho biết block lớn nhất

Hai bố cục có thể có cùng tổng dung lượng trống nhưng khả năng cấp phát rất khác:

```text
Bố cục A:
+--------------------+--------------------+
|       Trống 40     |      Đang dùng     |
+--------------------+--------------------+
Block trống lớn nhất = 40

Bố cục B:
+-----+-----+-----+-----+-----+-----+
|Trống|Dùng |Trống|Dùng |Trống|Dùng |
|  10 |  10 |  10 |  10 |  10 |  10 |
+-----+-----+-----+-----+-----+-----+
Tổng vùng trống = 30
Block trống lớn nhất = 10
```

Nếu yêu cầu cần 20 đơn vị liên tục, bố cục A có thể đáp ứng; bố cục B không thể dù tổng vùng trống có thể được cộng thành 30. Khi phân tích external fragmentation, cần quan sát **kích thước block trống lớn nhất**, số lượng block trống và phân bố kích thước, không chỉ tổng byte trống.

## 4. Phân biệt hai loại phân mảnh

| Tiêu chí | Internal fragmentation | External fragmentation |
| --- | --- | --- |
| Vùng lãng phí nằm ở đâu? | Bên trong block đã cấp | Giữa các block đang dùng, dưới dạng nhiều vùng trống rời rạc |
| Nguyên nhân điển hình | Làm tròn kích thước, alignment, size class | Cấp phát/giải phóng xen kẽ làm vùng trống bị chia nhỏ |
| Ví dụ | Yêu cầu 13 byte nhưng nhận block 16 byte | Tổng trống 25 byte nhưng block lớn nhất chỉ 15 byte |
| Cách quan sát | So sánh requested size với allocated size | So sánh tổng free space với largest free block và phân bố block |
| Biện pháp thường dùng | Chọn size class phù hợp, giảm padding, dùng pool đúng kích thước | Coalescing, compaction, chiến lược placement, tách pool theo vòng đời |
| Có thể cùng tồn tại? | Có | Có |

Hai hiện tượng có thể cùng xảy ra trong một allocator. Ví dụ, mỗi block đã cấp có phần dư do làm tròn (internal), trong khi các block đã giải phóng nằm rải rác (external).

## 5. Splitting: chia một block trống lớn

Khi allocator tìm được block trống lớn hơn yêu cầu, nó có thể **split** block đó thành phần được cấp và phần còn lại tiếp tục là block trống.

Ví dụ có block trống 100 byte và yêu cầu cần 36 byte:

```text
Trước:
+--------------------------------------------------+
|                 Free block 100                  |
+--------------------------------------------------+

Sau khi split:
+------------------+-------------------------------+
| Allocated 36     | Free remainder 64             |
+------------------+-------------------------------+
```

Allocator có thể cần dành chỗ cho header/metadata và căn chỉnh, nên phần còn lại không nhất thiết bằng phép trừ đơn giản. Nếu phần dư quá nhỏ để tạo một block hợp lệ, allocator có thể cấp cả block lớn hơn cho yêu cầu; khi đó phần dư trở thành internal fragmentation.

Splitting giúp tái sử dụng block lớn cho yêu cầu nhỏ. Nhưng nếu chia quá nhiều hoặc phần dư quá nhỏ, danh sách free block có thể có nhiều mảnh khó dùng.

## 6. Coalescing: gộp các block trống liền kề

**Coalescing** là thao tác hợp nhất hai hoặc nhiều block trống nằm liền kề trong cùng vùng quản lý thành một block trống lớn hơn.

Ví dụ:

```text
Trước khi gộp:
+------------+------------+------------+
| Free 16    | Free 24    | Allocated  |
+------------+------------+------------+

Sau khi gộp hai block trống liền kề:
+------------------------+------------+
|       Free 40          | Allocated  |
+------------------------+------------+
```

Nếu yêu cầu tiếp theo cần 32 byte, block trống 40 byte có thể được split để phục vụ yêu cầu đó. Coalescing vì thế có thể khôi phục khả năng cấp phát block lớn hơn sau khi các đối tượng liền kề được giải phóng.

```mermaid
flowchart TD
    A["Allocator nhận yêu cầu cấp phát"] --> B{"Có block trống đủ lớn?"}
    B -->|Có, vừa kích thước| C["Đánh dấu block đang dùng"]
    B -->|Có, lớn hơn yêu cầu| D["Split block"]
    D --> E["Cấp phần cần thiết"]
    D --> F["Đưa phần dư vào free list"]
    B -->|Không| G["Tìm vùng khác / xin thêm vùng / báo thất bại"]
    H["Block được giải phóng"] --> I{"Block lân cận có trống và liền kề?"}
    I -->|Có| J["Coalesce các block"]
    I -->|Không| K["Giữ block trống riêng"]
    J --> L["Cập nhật free list"]
    K --> L
```

### 6.1. Điều kiện để gộp

Thông thường, hai block chỉ có thể gộp nếu:

- Chúng nằm liền kề về địa chỉ trong cùng vùng/arena mà allocator quản lý.
- Cả hai đều đã được giải phóng và không còn được cấp cho ứng dụng.
- Metadata cho phép xác định kích thước và trạng thái của block lân cận.
- Không có ranh giới quản lý hoặc loại backing khiến allocator không thể hợp nhất chúng.

Hai block trống nằm ở hai địa chỉ cách nhau bởi một block đang dùng **không thể gộp trực tiếp**. Hai block ở hai arena độc lập cũng có thể không được gộp dù địa chỉ ảo tình cờ liền nhau.

### 6.2. Eager coalescing và deferred coalescing

- **Immediate/eager coalescing:** gộp block trống liền kề ngay khi giải phóng hoặc ngay khi phát hiện có thể gộp. Cách này giúp block trống lớn xuất hiện sớm, nhưng thêm công việc vào đường free.
- **Deferred/lazy coalescing:** trì hoãn gộp; các block nhỏ được giữ trong cache hoặc free list để tái sử dụng nhanh. Khi cần block lớn hoặc khi một đợt bảo trì diễn ra, allocator mới gộp.

Deferred coalescing có thể tăng tốc cấp phát/giải phóng các đối tượng nhỏ thường xuyên được tái sử dụng, nhưng trong thời gian trì hoãn, tổng dung lượng trống có thể bị chia thành nhiều block nhỏ và không đáp ứng yêu cầu lớn.

### 6.3. Coalescing không phải compaction

Coalescing chỉ gộp các block trống **đã liền kề**. Nó không di chuyển các block đang được sử dụng để kéo những khoảng trống ở xa lại gần nhau.

**Compaction** là quá trình di chuyển dữ liệu/đối tượng còn sống để gom vùng trống thành các khoảng lớn hơn. Compaction cần biết và cập nhật mọi tham chiếu tới đối tượng đã di chuyển; nó chỉ khả thi khi runtime hoặc môi trường có cơ chế hỗ trợ an toàn.

## 7. Các chiến lược tìm block và ảnh hưởng tới phân mảnh

Khi cấp phát, allocator cần chọn block trống phù hợp. Một số chiến lược khái niệm:

| Chiến lược | Cách chọn | Ưu điểm có thể có | Rủi ro/đánh đổi |
| --- | --- | --- | --- |
| First fit | Chọn block đầu tiên đủ lớn theo thứ tự tìm | Đơn giản, có thể tìm nhanh | Có thể để lại nhiều mảnh nhỏ ở đầu vùng |
| Next fit | Tiếp tục tìm từ vị trí lần trước | Tránh luôn bắt đầu từ đầu danh sách | Không đảm bảo phân bố phân mảnh tốt |
| Best fit | Chọn block nhỏ nhất nhưng vẫn đủ | Có thể giảm phần dư của lần cấp phát đó | Tốn công tìm kiếm; có thể tạo nhiều mảnh rất nhỏ |
| Worst fit | Chọn block trống lớn nhất | Để lại phần dư lớn hơn sau một lần cấp phát | Có thể phá vỡ block lớn hữu ích và không luôn giảm phân mảnh |
| Segregated free lists | Dùng danh sách riêng theo size class | Tìm block theo nhóm kích thước nhanh | Có thể có phần dư nội bộ hoặc mất cân bằng giữa nhóm |

Không có chiến lược nào loại bỏ mọi phân mảnh. Kết quả phụ thuộc chuỗi yêu cầu, thứ tự giải phóng, phân bố kích thước và cách allocator chia vùng.

## 8. Buddy allocator: chia và gộp theo cấp kích thước

**Buddy system** là một chiến lược quản lý bộ nhớ trong đó vùng được chia thành các block có kích thước theo cấp, thường là lũy thừa của hai. Khi cần block lớn hơn, allocator có thể gộp hai block “buddy” cùng kích thước nếu cả hai đều trống và thỏa điều kiện vị trí.

Ví dụ với vùng 128 đơn vị:

```text
128
├── 64
│   ├── 32
│   │   ├── 16
│   │   └── 16
│   └── 32
└── 64
```

Nếu yêu cầu 20 đơn vị, hệ thống có thể cấp block 32. Nếu một block 16 được giải phóng, nó chỉ có thể gộp với buddy 16 tương ứng nếu buddy cũng trống. Hai block 16 bất kỳ không nhất thiết là buddy của nhau.

### 8.1. Ưu điểm

- Việc xác định buddy và gộp block có thể thực hiện hiệu quả nhờ quy tắc kích thước/vị trí.
- Có thể chia block lớn thành block nhỏ và gộp ngược khi các buddy đều trống.
- Phù hợp với quản lý trang hoặc vùng có kích thước theo cấp.

### 8.2. Đánh đổi

- Làm tròn lên cấp kích thước kế tiếp có thể tạo internal fragmentation.
- Một block trống có thể chưa gộp được nếu buddy tương ứng vẫn đang dùng.
- Kích thước theo lũy thừa hai không phù hợp hoàn hảo với mọi phân bố yêu cầu.

Buddy system cho thấy coalescing cần quy tắc cấu trúc cụ thể; không phải chỉ cần tổng vùng trống đủ là có thể gộp tùy ý.

## 9. Slab và size-class allocator

Với nhiều đối tượng nhỏ có cùng kích thước hoặc cùng loại, allocator có thể dùng **slab** hoặc các pool theo size class:

- Một vùng lớn được chia thành nhiều slot có kích thước cố định.
- Mỗi slot chứa một đối tượng cùng nhóm.
- Khi đối tượng được giải phóng, slot quay lại danh sách trống của nhóm.
- Khi mọi slot trong một slab đều trống, slab có thể được trả về pool cấp cao hơn hoặc hệ điều hành tùy thiết kế.

Mô hình này giảm chi phí tìm block tùy ý và giúp tái sử dụng đối tượng nhanh. Đổi lại, slot có thể lớn hơn kích thước dữ liệu thực tế; một slab chỉ còn vài slot đang dùng có thể vẫn giữ nguyên cả vùng lớn, gây lãng phí ở cấp slab.

Vì slot trong một slab có vị trí cố định, allocator thường không gộp các slot nhỏ thành một object lớn tùy ý. Khi cần block lớn, nó có thể phải xin một vùng khác từ allocator cấp dưới.

## 10. Phân mảnh ở heap và ở cấp trang vật lý

Từ “external fragmentation” có thể được dùng ở nhiều tầng:

### 10.1. Heap allocator

Allocator cần block địa chỉ ảo liên tục đủ lớn trong arena hoặc extent của nó. Các block đã cấp còn sống có thể chia vùng trống thành nhiều mảnh. Coalescing giúp gộp những block trống liền kề.

### 10.2. Cấp phát trang vật lý

Một số yêu cầu hệ thống cần các frame vật lý liền kề, chẳng hạn một số thiết bị hoặc vùng DMA. Dù tổng số frame trống đủ lớn, chúng có thể nằm rải rác và không có dãy liên tục đủ dài.

Hệ điều hành có thể dùng buddy allocator, compaction hoặc cơ chế cấp phát riêng để đáp ứng một số yêu cầu. Tuy nhiên, nhiều truy cập bộ nhớ thông thường dùng địa chỉ ảo và không yêu cầu các trang vật lý phải liền kề.

### 10.3. Phân trang làm thay đổi bài toán nhưng không xóa mọi phân mảnh

Với bộ nhớ ảo phân trang, một vùng địa chỉ ảo liên tục có thể ánh xạ tới các frame vật lý không liền kề. Vì vậy, chương trình thông thường có thể nhận một vùng địa chỉ ảo liên tục mà không cần RAM vật lý liên tục.

Điều đó giảm nhu cầu cấp phát vật lý liên tục cho nhiều trường hợp, nhưng không loại bỏ:

- Internal fragmentation trong trang cuối của vùng hoặc trong block allocator.
- External fragmentation ở heap allocator hoặc ở cấp cấp phát frame vật lý liên tục.
- Overhead do page table, alignment và size class.
- Áp lực bộ nhớ khi working set lớn.

## 11. Vì sao gộp vùng trống đôi khi không diễn ra?

Một chương trình gọi giải phóng bộ nhớ nhưng tổng free space không tăng thành một block lớn hơn có thể do:

- Block bên cạnh vẫn đang được sử dụng.
- Block được giữ trong thread cache hoặc local free list và chưa quay về allocator trung tâm.
- Các vùng thuộc arena/pool khác nhau, không thể gộp trực tiếp.
- Allocator trì hoãn coalescing để tăng tốc tái sử dụng.
- Metadata hoặc cấu trúc quản lý không cho phép hợp nhất vùng đó.
- Trang đã trả về hệ điều hành hoặc vùng mapping có ranh giới riêng.
- Một số block nhỏ là slot trong slab; chúng chỉ được thu hồi theo đơn vị slab khi đủ điều kiện.

Vì vậy, **free theo góc nhìn ứng dụng không nhất thiết đồng nghĩa block đã lập tức trở thành một vùng trống lớn có thể cấp cho yêu cầu bất kỳ**. Cần phân biệt block đã được giải phóng ở allocator, vùng đã trả về allocator cấp trên và trang đã được trả lại cho hệ điều hành.

## 12. Đo và nhận diện phân mảnh

Không có một chỉ số duy nhất mô tả đầy đủ mọi dạng phân mảnh. Một số phép đo hữu ích:

| Chỉ số | Cách hiểu | Giới hạn |
| --- | --- | --- |
| Requested bytes | Tổng dung lượng ứng dụng yêu cầu | Không bao gồm overhead của allocator |
| Allocated bytes | Tổng dung lượng block allocator đã cấp | Cần biết có tính metadata/padding hay không |
| Internal waste | Allocated bytes trừ requested bytes theo định nghĩa đo | Một số allocator không thể quy toàn bộ overhead cho từng object |
| Total free bytes | Tổng dung lượng block trống allocator biết | Không nói block lớn nhất là bao nhiêu |
| Largest free block | Kích thước block trống lớn nhất | Có thể bỏ qua các vùng trống trong arena khác |
| Free block count/distribution | Số lượng và phân bố kích thước block trống | Cần snapshot nhất quán và hiểu cấu trúc allocator |
| Reclaimable bytes | Dung lượng có thể trả lại hoặc thu hồi theo chính sách | Không phải lúc nào cũng được trả ngay cho OS |

Một tỷ lệ tham khảo cho external fragmentation trong một vùng quản lý có thể dùng:

```text
F_ext = 1 - (L / T)
```

Trong đó:

- `T` là tổng dung lượng block trống trong vùng đang xét.
- `L` là kích thước block trống lớn nhất trong cùng vùng.

Nếu toàn bộ free space nằm trong một block, `L = T` và tỷ lệ bằng 0. Nếu free space bị chia thành nhiều mảnh nhỏ, `L` nhỏ so với `T` và tỷ lệ tăng.

Đây chỉ là **một chỉ số gần đúng**, không phải chuẩn chung. Nếu `T = 0`, tỷ lệ không xác định; nếu allocator có nhiều arena hoặc size class, phải tính riêng theo phạm vi phù hợp. Một chỉ số cao cũng không tự chứng minh cấp phát thất bại: yêu cầu nhỏ vẫn có thể được đáp ứng.

### Ví dụ

Giả sử một arena có 64 MB trống, block lớn nhất là 8 MB:

```text
F_ext = 1 - (8 / 64) = 0.875 = 87.5%
```

Tỷ lệ này cho thấy free space bị chia thành nhiều vùng so với block lớn nhất. Nếu ứng dụng cần block liên tục 16 MB trong arena đó, yêu cầu có thể thất bại dù tổng free space là 64 MB.

## 13. Các biện pháp giảm phân mảnh

### 13.1. Giảm internal fragmentation

- Chọn size class phù hợp với phân bố kích thước thực tế.
- Tránh cấp block quá lớn cho đối tượng nhỏ nếu không có lợi ích tái sử dụng rõ ràng.
- Xem xét alignment theo yêu cầu thực, không tăng quá mức.
- Gom các đối tượng cùng kích thước/vòng đời vào pool phù hợp.
- Đo requested size so với allocated size thay vì chỉ đo RSS.

### 13.2. Giảm external fragmentation

- Dùng coalescing khi block liền kề được giải phóng.
- Chọn chiến lược placement phù hợp với workload.
- Tách nhóm đối tượng có vòng đời tương tự để chúng được giải phóng gần nhau.
- Dùng arena/pool riêng cho nhóm kích thước hoặc loại đối tượng phù hợp.
- Hạn chế giữ block nhỏ lẻ trong cache quá lâu nếu đang cần vùng lớn.
- Dùng compaction khi runtime có thể di chuyển đối tượng và cập nhật tham chiếu an toàn.

### 13.3. Quản lý vòng đời có chủ đích

Nếu nhiều đối tượng được tạo cùng lúc và hết hạn cùng lúc, cấp phát chúng trong một arena hoặc region có thể giúp thu hồi cả vùng khi nhóm kết thúc. Cách này tránh việc giải phóng từng block rải rác.

Ví dụ:

- Một request tạo nhiều đối tượng tạm; khi request hoàn tất, toàn bộ request arena được reset.
- Một batch xử lý tạo nhiều record trung gian; khi batch kết thúc, vùng scratch được giải phóng theo nhóm.
- Một worker dùng pool đối tượng có kích thước cố định để tái sử dụng slot.

Các cách này không loại bỏ mọi overhead, nhưng có thể làm vòng đời bộ nhớ dễ dự đoán hơn.

## 14. Ví dụ xuyên suốt: dịch vụ xử lý đơn hàng

Giả sử một dịch vụ tạo nhiều đối tượng cho mỗi yêu cầu: thông tin khách hàng, dòng hàng, kết quả kiểm tra, payload phản hồi và dữ liệu log.

### 14.1. Internal fragmentation

Allocator dùng size class 64 byte. Một đối tượng yêu cầu 49 byte được cấp block 64 byte; 15 byte là phần dư nội bộ. Nếu dịch vụ tạo hàng triệu đối tượng kiểu này, phần dư cộng dồn có thể đáng kể.

### 14.2. External fragmentation

Các request có vòng đời khác nhau. Request A giải phóng nhiều block, request B vẫn giữ một số block xen kẽ. Vùng heap của allocator có thể có nhiều khoảng trống nhỏ nhưng không có block đủ lớn cho buffer mới.

### 14.3. Coalescing và pool

Khi các block trống liền kề được giải phóng, allocator có thể gộp chúng thành block lớn. Với đối tượng cùng kích thước, pool hoặc slab có thể tái sử dụng slot nhanh. Với dữ liệu tạm chỉ sống trong một request, request arena có thể giúp thu hồi cả nhóm cùng lúc.

### 14.4. Cách điều tra

Theo dõi:

- Tỷ lệ requested bytes/allocated bytes để ước lượng phần dư nội bộ.
- Tổng free bytes và largest free block trong arena liên quan.
- Số block trống theo size class.
- Số vùng/arena được giữ bởi từng worker.
- Tần suất coalescing và kích thước block sau gộp.
- RSS và lượng vùng allocator đã giữ so với vùng đã trả cho OS.

Nếu RSS cao nhưng requested bytes thấp, có thể có cache, arena chưa trả lại OS hoặc phân mảnh. Cần xác định phần nào có thể tái sử dụng nội bộ và phần nào có thể thu hồi thật sự; không nên kết luận chỉ từ một con số.

## 15. Những nhầm lẫn thường gặp

**“Tổng free memory đủ thì mọi yêu cầu đều cấp phát được.”** Không đúng khi allocator cần block liên tục và free space bị chia thành nhiều mảnh.

**“Coalescing gộp mọi block trống trong heap.”** Không đúng. Nó chỉ gộp các block liền kề và tương thích trong cùng vùng quản lý.

**“Coalescing và compaction là một.”** Không đúng. Coalescing gộp vùng trống liền kề; compaction di chuyển dữ liệu còn sống để gom vùng trống.

**“Internal fragmentation là do các block trống nằm rải rác.”** Không đúng. Internal fragmentation là phần dư nằm trong block đã cấp; các block trống rời rạc là external fragmentation.

**“Buddy allocator không có phân mảnh.”** Không đúng. Buddy system hỗ trợ chia/gộp có cấu trúc nhưng làm tròn lên cấp kích thước có thể gây internal fragmentation.

**“Giải phóng block là hệ điều hành nhận lại RAM ngay.”** Không nhất thiết. Block có thể chỉ quay về allocator hoặc thread cache; allocator có thể giữ vùng để tái sử dụng.

**“Phân trang loại bỏ hoàn toàn external fragmentation.”** Không đúng. Phân trang giảm yêu cầu RAM vật lý liên tục cho nhiều truy cập thông thường, nhưng heap allocator và một số yêu cầu frame liên tục vẫn có thể phân mảnh.

## 16. Tự kiểm tra

**Câu 1.** Ứng dụng yêu cầu 29 byte nhưng allocator cấp block 32 byte. Có bao nhiêu byte dư nội bộ theo ví dụ đơn giản?

**Trả lời:** 3 byte, nếu không tính thêm header hoặc metadata ngoài block.

**Câu 2.** Một arena có tổng free space 80 MB nhưng block trống lớn nhất 12 MB. Yêu cầu cần block liên tục 20 MB có chắc được đáp ứng không?

**Trả lời:** Không. Tổng free space lớn hơn yêu cầu nhưng block lớn nhất nhỏ hơn 20 MB; cần coalescing, compaction hoặc một vùng khác phù hợp.

**Câu 3.** Hai block trống kích thước 16 MB và 24 MB nằm cách nhau bởi một block đang dùng. Có thể coalesce trực tiếp thành 40 MB không?

**Trả lời:** Không. Chúng không liền kề; block đang dùng ngăn việc gộp trực tiếp.

**Câu 4.** Một allocator trì hoãn coalescing để tái sử dụng block nhỏ nhanh hơn. Đây có phải luôn là lỗi?

**Trả lời:** Không. Đây là đánh đổi hiệu năng. Nhưng khi cần block lớn, allocator có thể phải kích hoạt gộp hoặc có thể gặp khó khăn nếu các block chưa quay về vùng quản lý chung.

**Câu 5.** Vì sao buddy allocator có thể có internal fragmentation?

**Trả lời:** Vì yêu cầu được làm tròn lên cấp block phù hợp, thường theo lũy thừa hai; phần không dùng trong block đã cấp là phần dư nội bộ.

**Câu 6.** Một tiến trình gọi free nhưng RSS không giảm ngay. Có thể giải thích thế nào?

**Trả lời:** Block có thể chỉ quay lại allocator để tái sử dụng; arena, cache hoặc trang vẫn được giữ resident. Việc giải phóng ở cấp ứng dụng không nhất thiết trả ngay trang về hệ điều hành.

**Ghi nhớ:** **Internal fragmentation** là phần dư bên trong block đã cấp; **external fragmentation** là free space bị chia thành các vùng rời rạc khiến thiếu block liên tục đủ lớn. **Splitting** chia block lớn để cấp phát nhỏ; **coalescing** gộp các block trống liền kề; **compaction** di chuyển dữ liệu còn sống để gom vùng trống. Đánh giá đúng cần nhìn cả kích thước yêu cầu, block được cấp, tổng free space, block lớn nhất và vòng đời đối tượng trong runtime của chương trình/phần mềm nói chung.
