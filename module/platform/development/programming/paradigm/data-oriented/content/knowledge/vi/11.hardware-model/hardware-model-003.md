# Dòng bộ nhớ đệm và đơn vị trao đổi dữ liệu với bộ nhớ

> **Chương:** Mô hình phần cứng  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Trọng tâm:** Hiểu vì sao CPU yêu cầu một vài byte nhưng hệ thống cache thường nạp, ghi lại và duy trì nhất quán theo những khối dữ liệu lớn hơn; từ đó thiết kế bố trí dữ liệu và vòng lặp phù hợp với bộ nhớ thực tế.

Hãy hình dung một chương trình đọc đúng **4 byte** để lấy số thực `positionX` của một thực thể. Khi dữ liệu chưa có trong bộ nhớ đệm gần CPU, phần cứng có thể phải đưa **cả một dòng bộ nhớ đệm (cache line)** chứa 4 byte đó vào cache. Nếu những byte còn lại không được dùng, phần lớn dữ liệu được chuyển đến chỉ để phục vụ một yêu cầu nhỏ. Ngược lại, nếu chương trình đọc liên tiếp nhiều số trong cùng dòng, một lần nạp có thể phục vụ nhiều phép tính.

Đây là một trong những lý do quan trọng khiến hai thuật toán có độ phức tạp \(O(n)\) giống nhau nhưng chạy với tốc độ rất khác nhau. **Số phép toán không đủ để dự đoán hiệu năng**; chương trình còn phải trả chi phí đưa dữ liệu đến nơi thực thi.

Trong **Data-Oriented Programming (DOP)**, ta biểu diễn dữ liệu và hợp đồng rõ ràng, tách xử lý khỏi mô hình dữ liệu và hạn chế trạng thái biến đổi khó kiểm soát. Khi cần tối ưu, **Data-Oriented Design (DOD)** giúp chọn layout như Structure of Arrays (SoA), xử lý theo lô và SIMD để cải thiện tính cục bộ. Bài học này xây nền tảng phần cứng cho những quyết định đó: **cache line là gì, dữ liệu thực sự được trao đổi theo đơn vị nào, và việc truy cập những byte “nằm cạnh nhau” có ý nghĩa ra sao**.

> **Giới hạn phạm vi:** Ví dụ thường lấy dòng cache 64 byte để tính toán, vì đây là kích thước phổ biến trên nhiều CPU hiện đại. **Không có quy tắc rằng mọi CPU, mọi cấp cache hoặc mọi cơ chế truyền dữ liệu đều dùng chính xác 64 byte.** Kích thước thực, cấu trúc cache, phân cấp bộ nhớ và chính sách ghi phụ thuộc kiến trúc và vi kiến trúc.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa **byte/word mà lệnh CPU truy cập**, **cache line**, **đơn vị truyền ở các cấp cache/bộ nhớ**, và **trang bộ nhớ**.
2. Mô tả tình huống **cache hit**, **cache miss**, **line fill**, **write-back** và tác dụng của **write allocate** mà không đánh đồng mọi lần đọc byte với một lần đọc DRAM.
3. Tính số cache line một vùng dữ liệu có thể chạm tới, phần trăm byte hữu ích và chi phí truy cập có **stride**.
4. Nhận diện lợi ích của **spatial locality**, **temporal locality**, quét tuần tự và xử lý theo lô; hiểu giới hạn của hardware prefetch.
5. Phân biệt các nguyên nhân cache miss và lý giải vì sao một layout có thể tạo **cache pollution** hoặc xung đột tập cache.
6. Giải thích **false sharing** khi nhiều luồng ghi vào những biến khác nhau nhưng nằm chung một cache line.
7. Thiết kế ví dụ AoS/SoA, row-major/column-major và chunk processing, đồng thời phân biệt lời giải thích mô hình với kết quả cần benchmark.
8. Đề xuất phép đo có kiểm soát về cache miss, băng thông hữu ích, độ trễ và throughput thay vì suy ra hiệu năng chỉ từ cú pháp.

## 2. Một thao tác đọc nhỏ đi qua những tầng nào?

CPU thực thi lệnh có thể yêu cầu nạp một giá trị `float32` 4 byte. Nếu giá trị đã có trong cache gần lõi xử lý, việc nạp thường hoàn tất mà không phải truy cập DRAM. Nếu chưa có, yêu cầu có thể đi qua các cấp cache khác hoặc bộ nhớ ngoài.

Mô hình khái niệm:

```mermaid
flowchart TD
    A["Lệnh CPU cần 4 byte"] --> B{"Dòng chứa địa chỉ đã ở L1?"}
    B -->|Có| C["Lấy 4 byte cần thiết từ dữ liệu trong L1"]
    B -->|Không| D["Tra cấp cache tiếp theo / cơ chế liên kết cache"]
    D --> E{"Tìm thấy dòng?"}
    E -->|Có| F["Chuyển hoặc cung cấp phần cần thiết theo chính sách"]
    E -->|Không| G["Yêu cầu tới hệ thống bộ nhớ ngoài"]
    G --> H["Đưa dữ liệu vào các buffer/cache theo thiết kế"]
    F --> H
    H --> I["Hoàn thành lệnh đọc"]
    C --> I
```

Các tên **L1, L2, L3/LLC (last-level cache)** mô tả những mức cache thường gặp, nhưng không phải hệ thống nào cũng có đúng ba mức hoặc cùng quan hệ bao hàm giữa các mức. Bộ đệm, các nguồn dữ liệu giữa các lõi CPU và đường truyền liên kết bộ nhớ còn làm hành trình phức tạp hơn sơ đồ.

Điểm cần ghi nhớ:

- Lệnh **yêu cầu giá trị có kích thước cụ thể**: 1, 2, 4, 8, 16 byte hoặc dạng vector tùy ISA.
- Cache quản lý dữ liệu theo **các dòng chứa nhiều byte**, thay vì nhất thiết quản lý từng byte một.
- Một **cache miss** có thể khiến dòng được nạp vào cache; dữ liệu sau đó có thể phục vụ nhiều lệnh truy cập lân cận.
- Không phải mọi lần đọc 4 byte đều tạo một lần truyền 64 byte từ DRAM: dữ liệu có thể đã ở cache khác, có thể được nạp trước, hoặc đường truyền nội bộ có granularity riêng.
- Độ trễ của một phép truy cập và băng thông khi truyền hàng loạt là **hai đại lượng khác nhau**. Nhiều yêu cầu độc lập hoặc prefetch có thể che bớt độ trễ, nhưng không làm byte không cần thiết trở thành miễn phí.

## 3. Cache line là gì?

**Cache line** là một khối địa chỉ liên tiếp được dùng như đơn vị tổ chức cơ bản của nhiều bộ nhớ đệm CPU. Với giả định dòng 64 byte:

```text
Các địa chỉ byte:
... 0x1000                                               0x103F
    |---------------------------------------------------------|
                  Cache line 64 byte

    +----+----+----+----+----+----+----+----+----+----+ ...
    | 4B | 4B | 4B | 4B | 4B | 4B | 4B | 4B | 4B | 4B |
    +----+----+----+----+----+----+----+----+----+----+ ...
      16 giá trị float32 có thể nằm trong 64 byte
```

Nếu một mảng `Float32Array` có phần tử 4 byte và một dòng cache hoàn toàn chứa các phần tử của mảng, dòng đó có thể chứa **16 giá trị**. Khi vòng lặp đọc liên tiếp 16 giá trị, một line được nạp có thể phục vụ nhiều lượt đọc.

Tuy nhiên:

- **Địa chỉ bắt đầu mảng không nhất thiết trùng ranh giới 64 byte.** Một đoạn 16 giá trị có thể trải qua hai dòng nếu bắt đầu giữa dòng.
- Có thể có dữ liệu hoặc metadata khác cạnh vùng chứa mảng.
- Cache có thể quản lý coherence theo kích thước dòng trong khi việc truyền giữa một số cấp cache sử dụng các sector/burst hoặc đơn vị chi tiết khác.
- `float32` có kích thước 4 byte trong typed array, nhưng object JavaScript thông thường không nhất thiết có bố trí như một dãy `float32` liền nhau.

### 3.1. Line khác với số byte một lệnh cần

Ví dụ:

```text
Lệnh đọc:       cần 4 byte tại địa chỉ A
Dòng chứa A:   64 byte (giả định)
Kết quả lệnh:   4 byte được đưa đến thanh ghi / đường dữ liệu của lệnh
```

CPU không “tự ý thay lệnh đọc 4 byte thành phép toán trên 64 byte”. Nó vẫn trả giá trị theo loại và kích thước lệnh. **Việc quản lý và cấp dữ liệu cho cache** có thể diễn ra theo khối lớn hơn kích thước toán hạng.

### 3.2. Đường biên của cache line

Với kích thước dòng \(L\), một địa chỉ byte \(a\) thuộc dòng có chỉ số:

\[
\operatorname{lineIndex}(a)=\left\lfloor\frac{a}{L}\right\rfloor
\]

Địa chỉ bắt đầu của dòng ấy:

\[
\operatorname{lineStart}(a)=
\left\lfloor\frac{a}{L}\right\rfloor L
\]

Ví dụ với \(L=64\):

| Địa chỉ byte | Dòng chứa byte đó | Offset trong dòng |
| ---: | --- | ---: |
| 0 | 0–63 | 0 |
| 4 | 0–63 | 4 |
| 60 | 0–63 | 60 |
| 63 | 0–63 | 63 |
| 64 | 64–127 | 0 |
| 130 | 128–191 | 2 |

Trong bảng, địa chỉ được tính từ một hệ tọa độ địa chỉ có gốc 0 để minh họa. Cache thực còn cần ánh xạ địa chỉ vật lý/ảo, set và tag.

## 4. Một giá trị có thể nằm trên hai dòng

Giả sử lệnh cần đọc một giá trị 8 byte, bắt đầu ở offset 60 của một dòng 64 byte.

```text
Cache line A: byte 0 .................................... 63
                                                   [60 61 62 63]
Cache line B: byte 64 .................................. 127
              [64 65 66 67]

Một giá trị 8 byte bắt đầu ở byte 60:
  4 byte cuối thuộc dòng A
  4 byte đầu thuộc dòng B
```

Giá trị **cắt qua ranh giới dòng** (*split-line access*). Tùy CPU, trạng thái cache và loại lệnh, truy cập có thể đòi hỏi dữ liệu từ hai dòng và có chi phí khác với giá trị nằm hoàn toàn trong một dòng.

Với đoạn dài \(S\) byte bắt đầu tại địa chỉ \(a\), trong mô hình dòng liên tiếp cố định, số dòng chạm tới là:

\[
N_{\mathrm{lines}}
=
\left\lfloor\frac{a+S-1}{L}\right\rfloor
-
\left\lfloor\frac{a}{L}\right\rfloor
+1
\]

với \(S>0\). Nếu \(S=0\), số dòng chạm tới bằng 0.

### 4.1. Căn chỉnh (alignment) liên quan nhưng không đồng nghĩa

**Alignment** thường có nghĩa địa chỉ bắt đầu của một giá trị/chunk là bội số của một kích thước quy định, ví dụ 4, 8, 16, 32 hoặc 64 byte.

- Địa chỉ chia hết cho 8 là **căn chỉnh 8 byte**.
- Địa chỉ chia hết cho 64 là **căn chỉnh 64 byte**.
- Căn chỉnh theo kiểu dữ liệu 8 byte **không nhất thiết** là căn chỉnh theo cache line 64 byte.

Với một vùng dữ liệu 64 byte:

- Nếu bắt đầu đúng ranh giới dòng 64 byte, nó có thể nằm trong **một dòng**.
- Nếu bắt đầu ở offset 4, nó trải qua **hai dòng**.

Tối ưu căn chỉnh có thể có lợi cho một số workload và lệnh vector, nhưng cũng có thể gây khoảng đệm và tốn RAM. Không nên căn chỉnh mọi object tới 64 byte chỉ để “dùng cache nhanh hơn”.

### 4.2. Typed array có đảm bảo căn chỉnh cache line không?

`Float64Array` yêu cầu offset của view thỏa điều kiện bội số 8 byte theo loại phần tử; điều đó **không đảm bảo buffer bắt đầu ở ranh giới dòng cache 64 byte**. Không suy ra địa chỉ vật lý của buffer chỉ từ `byteOffset` trong JavaScript.

`DataView` hỗ trợ đọc các giá trị số từ những offset byte tùy ý theo API của nó; có thể minh họa dữ liệu không căn chỉnh về **định dạng trong buffer**, nhưng không cho phép đo trực tiếp vị trí thật so với ranh giới cache line của CPU từ mã JavaScript thuần.

## 5. Đơn vị trao đổi dữ liệu: byte, line, burst và page

“Đơn vị trao đổi với bộ nhớ” là một cụm dễ gây hiểu nhầm vì **mỗi tầng có granularity khác nhau**.

| Đơn vị | Ý nghĩa điển hình | Không nên hiểu thành |
| --- | --- | --- |
| **Byte / phần tử** | Giá trị mà chương trình muốn đọc/ghi | Mỗi byte luôn đi riêng đến DRAM |
| **Toán hạng lệnh** | Load/store scalar hoặc vector có kích thước xác định | Kích thước toán hạng bằng kích thước cache line |
| **Cache line** | Khối dùng để nhận diện, nạp, thay thế và thường là granularity coherence | Mọi kết nối đều truyền nguyên dòng trong một chu kỳ |
| **Sector / transfer beat / burst** | Đơn vị trao đổi ở một đường truyền hoặc thiết bị cụ thể | Luôn bằng cache line trên mọi máy |
| **Page** | Đơn vị ánh xạ bộ nhớ ảo–vật lý, thường tính bằng KiB hoặc lớn hơn | Đơn vị nạp một cache miss thông thường |
| **Allocation block** | Kích thước do allocator cấp phát | Trùng với line hoặc page trong mọi trường hợp |

Ví dụ một hệ thống có page 4 KiB và line 64 byte, thì một page có thể trải qua 64 dòng. Đây là phép chia theo mô hình; **page 4 KiB không phải kích thước phổ quát** vì hệ điều hành/kiến trúc có thể hỗ trợ nhiều cỡ trang.

### 5.1. Cache line và DRAM burst không phải một khái niệm

Bộ điều khiển bộ nhớ, DRAM, bus nội bộ và interconnect có cơ chế truyền theo burst, beat hoặc sector. Một CPU có thể tổ chức cache theo dòng 64 byte nhưng trao đổi dữ liệu trên một đường truyền theo nhiều đơn vị nhỏ hơn, hoặc đáp ứng yêu cầu bằng dữ liệu từ cache của lõi khác.

Vì vậy, phát biểu có trách nhiệm là:

> Khi xảy ra một miss và hệ thống cần có dòng dữ liệu, hoạt động nạp cache thường liên quan đến **một đơn vị tổ chức lớn hơn byte đang được yêu cầu**; kích thước và số lần truyền vật lý thực tế phụ thuộc kiến trúc.

Không nên phát biểu “mỗi lần đọc 4 byte đều đọc đúng 64 byte trực tiếp từ RAM”, cũng không nên suy ra “mỗi cache miss tạo đúng một transaction DRAM”.

### 5.2. Cache line và trang bộ nhớ

**TLB (Translation Lookaside Buffer)** lưu cache các bản dịch địa chỉ ảo sang vật lý. Nếu nhiều truy cập rải trên nhiều page, chương trình còn có thể chịu chi phí thiếu TLB (*TLB miss*), kể cả khi nhìn ở mức cache line hai tình huống có số byte tương tự.

Hai điểm tối ưu khác nhau:

- **Cache locality:** gom những byte dữ liệu được dùng gần nhau để tận dụng line.
- **TLB locality:** gom truy cập trong ít page hoặc có kế hoạch bố trí/large pages phù hợp.

Bố trí dữ liệu tốt thường cải thiện cả hai, nhưng không hoàn toàn đồng nghĩa. Sử dụng huge pages có đánh đổi về quản lý bộ nhớ, phân mảnh và quyền triển khai; không mặc định đây là bước cần thiết khi thấy chương trình chậm.

## 6. Cache hit, cache miss và line fill

### 6.1. Cache hit

Khi dòng chứa địa chỉ cần đọc đã có trong cache phù hợp và trạng thái cho phép sử dụng, CPU có thể lấy dữ liệu từ cache thay vì truy cập tiếp các cấp chậm hơn. Thường L1 có độ trễ nhỏ hơn cấp cache xa và DRAM, nhưng **không có một số chu kỳ cố định đúng cho mọi CPU và mọi lệnh**.

### 6.2. Cache miss

Một số nguyên nhân phổ biến của miss:

- Dòng chưa từng được nạp vào cache trong khoảng hoạt động cần xét.
- Dòng từng có nhưng bị đẩy ra để nhường chỗ cho dữ liệu khác.
- Nhiều địa chỉ cạnh tranh ở những set nhất định của cache.
- Dòng không còn ở trạng thái coherence phù hợp cho thao tác hiện tại.

Sau miss, hệ thống có thể kích hoạt **line fill**, tức lấy dữ liệu cần thiết vào cache/buffer theo cấu trúc cache. Phần cứng có thể đồng thời thực hiện nhiều yêu cầu, nạp trước hoặc cung cấp phần dữ liệu quan trọng trước theo thiết kế.

### 6.3. Ba mô hình miss cổ điển

| Loại | Mô tả khái niệm | Ví dụ |
| --- | --- | --- |
| **Compulsory / cold miss** | Lần đầu chạm tới một dòng trong cửa sổ quan sát | Quét một mảng hoàn toàn mới |
| **Capacity miss** | Working set lớn hơn khả năng giữ hữu ích của cache | Hai mảng lớn thay phiên dùng khiến dữ liệu cũ bị đẩy ra |
| **Conflict miss** | Các dòng cạnh tranh vị trí ánh xạ trong những set của cache | Một stride nhất định thường xuyên chạm các địa chỉ cùng set |

Đây là **mô hình lý giải**, không phải ba bộ đếm phần cứng luôn đo được riêng, chính xác. Cache hiện đại có replacement, prefetch, coherence và nhiều đặc điểm khác; phân loại thực tế phức tạp hơn.

## 7. Tính cục bộ không gian: tận dụng những byte ở cạnh nhau

**Spatial locality** nghĩa là sau khi đọc một vị trí, chương trình có khả năng sớm dùng những vị trí lân cận.

Giả sử một dãy 1.024 giá trị `float32` liên tiếp: payload 4.096 byte. Nếu dòng 64 byte và vùng bắt đầu đúng ranh giới dòng, dữ liệu trải trên:

\[
4096 / 64 = 64\text{ dòng}
\]

Vòng lặp đọc từng phần tử theo thứ tự:

```typescript
function sumSequential(values: Float32Array): number {
  let sum = 0;

  for (let i = 0; i < values.length; i++) {
    sum += values[i];
  }

  return sum;
}
```

Mỗi lần đọc yêu cầu 4 byte theo lệnh, nhưng các lần đọc lân cận có khả năng tận dụng dữ liệu nằm cùng dòng đã được nạp.

**Điều không được suy ra:** vòng lặp sẽ tạo đúng 64 cache miss, đúng 64 lần đọc DRAM và không có hoạt động nào khác. Số miss còn phụ thuộc alignment, cache ban đầu, mức cache, prefetch và các truy cập khác. Phép tính 64 chỉ là **số dòng tối thiểu chứa payload** trong giả định căn chỉnh cụ thể.

### 7.1. Stride: bước nhảy giữa các lần đọc

Nếu thay vòng lặp bằng:

```typescript
function sumStride16(values: Float32Array): number {
  let sum = 0;

  for (let i = 0; i < values.length; i += 16) {
    sum += values[i];
  }

  return sum;
}
```

Mỗi bước nhảy 16 phần tử `float32`, tức **64 byte**. Với giả định vùng dữ liệu căn chỉnh 64 byte, mỗi lần đọc giá trị 4 byte tiếp theo sẽ chạm tới một dòng mới, bỏ qua 60 byte còn lại trong dòng.

Trong mô hình đơn giản, tỷ lệ byte giá trị được sử dụng trên byte payload cache-line được chạm là:

\[
u = \frac{4}{64} = 6{,}25\%
\]

Ta có thể nói **độ khuếch đại dữ liệu cần đưa vào cache** lên tới khoảng \(64/4 = 16\) lần so với byte thực sự được dùng, nếu mỗi dòng phải được nạp và không được tái sử dụng cho việc khác.

**Quan trọng:** `sumStride16` thực hiện ít phép cộng hơn `sumSequential`. Không được so thời gian hai hàm rồi kết luận một hàm chậm/nhanh “trên cùng công việc”; chúng **đọc các tập phần tử khác nhau**. Muốn so hiệu suất xử lý cùng bài toán, cần bảo đảm kết quả và số phần tử thực sự cần dùng được giữ tương đương.

### 7.2. Stride không phải lúc nào cũng xấu như nhau

Hardware prefetch có thể nhận ra một số mẫu truy cập stride đều và yêu cầu dữ liệu trước. Nhưng prefetch không tạo ra dữ liệu miễn phí: nếu phần lớn byte không được sử dụng, chương trình vẫn có thể tốn băng thông và cache capacity. Đồng thời, một số CPU/kiểu truy cập không được prefetch hiệu quả.

Stride cũng tương tác với cách ánh xạ cache set và trang bộ nhớ. Một stride rất lớn có thể gặp cả **cache miss** và **TLB miss**.

## 8. Tính cục bộ thời gian: dùng lại khi dữ liệu còn ở cache

**Temporal locality** nghĩa là dữ liệu đã dùng gần đây có khả năng được dùng lại trong khoảng thời gian đủ ngắn để vẫn còn ở cache.

Ví dụ:

```text
Phương án A:
  Duyệt mảng positions
  Duyệt mảng velocities
  Duyệt mảng positions lần nữa sau rất nhiều công việc khác

Phương án B:
  Trong một chunk:
    đọc positions của chunk
    đọc velocities của chunk
    cập nhật và dùng lại positions của chunk
  Chuyển sang chunk kế
```

Nếu một chunk đủ nhỏ để các dữ liệu cần thiết có thể tồn tại cùng lúc trong cấp cache mục tiêu, việc xử lý theo chunk có thể tăng khả năng tái sử dụng.

Tuy nhiên, khái niệm **“vừa cache”** không đơn giản là tổng byte nhỏ hơn kích thước L1/L2 ghi trong thông số CPU. Cần tính thêm:

- Cache dùng chung hay riêng giữa các lõi.
- Associativity và ánh xạ set.
- Dữ liệu khác mà chương trình/runtime cũng sử dụng.
- Buffer đầu vào, đầu ra và dữ liệu tạm.
- Cách vòng lặp truy cập từng cột.
- Replacement và prefetch.

### 8.1. Working set

**Working set** là tập dữ liệu chương trình thực sự cần dùng trong một khoảng xử lý. Nếu working set thường xuyên lớn hơn cache hữu ích và ít tái sử dụng, chương trình có thể chịu nhiều lần thay thế dòng.

Một bài toán có 100 MB dữ liệu nhưng mỗi bước chỉ xử lý một chunk 64 KiB có thể tận dụng cache tốt hơn bài toán chỉ có 1 MB nhưng liên tục truy cập ngẫu nhiên và cạnh tranh set. **Tổng dung lượng dữ liệu không phải thước đo locality duy nhất.**

## 9. Ví dụ hàng–cột: cùng dữ liệu, khác thứ tự truy cập

Mảng hai chiều có thể được lưu trong buffer một chiều theo thứ tự hàng (*row-major*). Với \(R\) hàng và \(C\) cột:

\[
\operatorname{index}(r,c)=rC+c
\]

Với `Float64Array`, mỗi phần tử chiếm 8 byte. Duyệt theo hàng thường truy cập chỉ số liên tiếp:

```typescript
function sumRowMajor(
  data: Float64Array,
  rows: number,
  cols: number
): number {
  if (data.length !== rows * cols) {
    throw new Error("Kích thước ma trận không khớp");
  }

  let sum = 0;
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      sum += data[r * cols + c];
    }
  }
  return sum;
}
```

Đổi vị trí hai vòng lặp:

```typescript
function sumColumnOrder(
  data: Float64Array,
  rows: number,
  cols: number
): number {
  if (data.length !== rows * cols) {
    throw new Error("Kích thước ma trận không khớp");
  }

  let sum = 0;
  for (let c = 0; c < cols; c++) {
    for (let r = 0; r < rows; r++) {
      sum += data[r * cols + c];
    }
  }
  return sum;
}
```

Vòng lặp thứ hai thường nhảy một bước `cols × 8` byte khi tăng `r`, nên có thể tận dụng spatial locality kém hơn nếu số cột lớn.

### 9.1. Cùng tập giá trị nhưng chưa chắc cùng tổng số thực bit-for-bit

Hai hàm đọc cùng các phần tử, nhưng **thứ tự cộng khác nhau**. Số thực nhị phân có sai số làm tròn, nên tổng có thể không giống nhau tuyệt đối.

Với benchmark cần so **cùng công việc**, hãy kiểm tra kết quả trong sai số được định nghĩa, hoặc sử dụng một phép toán/kiểu số có quy tắc kết hợp phù hợp. Không được sửa thứ tự rồi tuyên bố hai hàm tương đương tuyệt đối về số học chỉ vì cùng duyệt mọi ô.

### 9.2. Đổi thứ tự vòng lặp không phải lúc nào cũng được phép

Nếu thuật toán có phụ thuộc dữ liệu, chẳng hạn cập nhật ô `(r,c)` dựa vào kết quả **mới ghi** ở ô trước, đổi thứ tự có thể thay đổi ngữ nghĩa. Tối ưu locality chỉ hợp lệ khi chứng minh được bất biến và phụ thuộc của phép tính.

## 10. AoS và SoA nhìn từ một cache line

Giả sử mỗi hạt có bốn trường `x`, `y`, `vx`, `vy`, đều là `float32`, mỗi trường 4 byte. Trong một biểu diễn nhị phân đóng gói kiểu **Array of Structures (AoS)**, mỗi hạt gồm 16 byte:

```text
AoS, mỗi Particle = 16 byte:

Cache line 64 byte:
[x0 y0 vx0 vy0][x1 y1 vx1 vy1][x2 y2 vx2 vy2][x3 y3 vx3 vy3]
```

Nếu tác vụ chỉ tính tổng `x`, nó có thể sử dụng 4 byte `x` trong mỗi 16 byte của particle; các trường khác được nạp cùng dòng nhưng không phục vụ phép tính này. Tỷ lệ byte hữu ích theo mô hình lý tưởng khoảng 25%, nếu chỉ xét chính những giá trị được đọc trong tác vụ đó.

Với **Structure of Arrays (SoA)**:

```text
posX: [x0 x1 x2 x3 x4 x5 ...]
posY: [y0 y1 y2 y3 y4 y5 ...]
velX: [vx0 vx1 vx2 vx3 vx4 ...]
velY: [vy0 vy1 vy2 vy3 vy4 ...]

Một cache line trong posX có thể chứa:
[x0 x1 x2 x3 x4 x5 x6 x7 x8 x9 x10 x11 x12 x13 x14 x15]
```

Nếu vòng lặp chỉ đọc `x`, SoA có thể dùng phần lớn byte được nạp. Nếu vòng lặp cập nhật cả `x` và `y` dựa vào `vx`, `vy`, các mảng có thể được quét liên tiếp.

### 10.1. Code minh họa

```typescript
type ParticleColumns = Readonly<{
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
}>;

function advanceSoA(
  data: ParticleColumns,
  dt: number
): void {
  const n = data.x.length;

  if (
    data.y.length !== n ||
    data.vx.length !== n ||
    data.vy.length !== n ||
    !Number.isFinite(dt)
  ) {
    throw new Error("Dữ liệu không hợp lệ");
  }

  for (let i = 0; i < n; i++) {
    data.x[i] += data.vx[i] * dt;
    data.y[i] += data.vy[i] * dt;
  }
}
```

Mã giả định mọi phần tử tọa độ/vận tốc đã được kiểm tra là giá trị phù hợp với miền ứng dụng. Khi dùng `Float32Array`, phép tính có thể bị làm tròn khi ghi về float32 và có thể sinh vô cực nếu giá trị vượt phạm vi. Các bất biến số học cần được kiểm tra riêng khi có yêu cầu.

**Lưu ý:** `Readonly<ParticleColumns>` chỉ ngăn gán lại thuộc tính object ở cấp kiểu TypeScript; typed array bên trong vẫn có thể thay đổi. Hàm trên **cố ý ghi** vào `x` và `y` nên cần một vùng làm việc có quyền sở hữu rõ, tránh hai tác vụ cùng sửa buffer.

### 10.2. AoS vẫn có thể tốt hơn khi nào?

Nếu tác vụ thường xuyên xử lý **toàn bộ trường của từng hạt** một lần rồi chuyển sang hạt kế, AoS đóng gói có thể có locality tốt. SoA tạo nhiều luồng truy cập song song; lợi ích phụ thuộc bộ đệm, trình biên dịch, mức vector hóa và số cột được dùng.

Đặc biệt trong JavaScript, `Array<{x,y,vx,vy}>` không tương đương với AoS nhị phân 16 byte: mỗi phần tử có thể là object được cấp phát riêng. Muốn so AoS/SoA ở mức bộ nhớ, hãy dùng **các biểu diễn có layout được xác định rõ**, chẳng hạn `ArrayBuffer`/`DataView`/typed arrays hoặc một ngôn ngữ cho phép kiểm soát struct layout.

## 11. Băng thông hữu ích và băng thông dữ liệu được chuyển

Một ứng dụng cần tính trên \(N\) số `float32`, mỗi số 4 byte. **Số byte hữu ích** của một lượt đọc là:

\[
B_{\text{useful}}=4N
\]

Nếu bố trí khiến mỗi số hữu ích nằm trong một dòng cache khác nhau và không dùng thêm dữ liệu trong các dòng ấy, mô hình nạp line 64 byte cho:

\[
B_{\text{line}} \approx 64N
\]

Tỷ lệ hữu ích:

\[
\eta=\frac{B_{\text{useful}}}{B_{\text{line}}}
=\frac{4}{64}=6{,}25\%.
\]

Ta gọi phần dữ liệu được nạp vượt nhu cầu thực **read amplification** trong phạm vi mô hình.

### 11.1. Một ví dụ với một triệu giá trị

Giả sử cần đọc 1.000.000 giá trị `float32`:

- Payload giá trị hữu ích: \(1\,000\,000\times4=4\,000\,000\) byte, khoảng **4 MB** theo hệ thập phân.
- Truy cập tuần tự, vùng căn chỉnh và mỗi line được dùng nhiều phần tử: số byte dòng cần chứa dữ liệu gần **4 MB**.
- Truy cập một giá trị trên mỗi line riêng biệt: tổng lượng dòng có thể phải nạp gần **64 MB** nếu mọi line chưa có sẵn trong cache và không tái sử dụng.

Với băng thông truyền hữu hiệu giả định \(W\) byte/giây, giới hạn dưới rất thô do truyền dữ liệu là:

\[
T_{\text{transfer}}\gtrsim \frac{B_{\text{line}}}{W}
\]

Công thức chỉ hữu ích khi workload thực sự **bị giới hạn bởi băng thông** và \(B_{\text{line}}\) đại diện đúng lưu lượng ở tầng đang đo. Nếu chương trình bị giới hạn bởi độ trễ, phép nhân, nhánh, TLB hoặc đồng bộ, chia byte cho băng thông đỉnh sẽ dự đoán sai thời gian.

### 11.2. Đừng tính byte hai lần một cách tùy tiện

Một cache miss L1 không đồng nghĩa một lần đọc DRAM. Nếu dòng đã ở L2, dữ liệu có thể được cung cấp từ L2. Nếu dòng được chia sẻ bởi các lõi, đường truyền giữa cache có thể tham gia. Vì thế khi tính **băng thông DRAM**, không được lấy số L1 miss nhân 64 rồi coi đó là byte DRAM thực tế.

Cần chọn chỉ số phù hợp với câu hỏi:

- **L1 miss:** dữ liệu không ở L1 tại thời điểm cần.
- **LLC miss:** dữ liệu không được tìm thấy ở cấp cache cuối tương ứng theo bộ đếm.
- **Memory controller bytes:** lưu lượng thực tới DRAM theo công cụ/hệ thống.
- **Application useful bytes:** số byte giá trị mà thuật toán thực sự cần.

Những chỉ số này có thể khác nhau nhiều.

## 12. Ghi dữ liệu: store, write allocate và write-back

Đọc và ghi không có cùng cơ chế tối ưu. Một lệnh `store` ghi một vài byte vào địa chỉ có thể tương tác với dòng cache đang ở trạng thái sở hữu khác nhau.

### 12.1. Write hit

Nếu dòng đã có trong cache với trạng thái phù hợp cho ghi, CPU có thể sửa phần cần thiết ở cache. Với **write-back cache**, dòng được đánh dấu *dirty* và chỉ được ghi về cấp dưới khi chính sách yêu cầu, chẳng hạn lúc thay thế hoặc đồng bộ thích hợp.

Với **write-through**, cập nhật được chuyển xuống cấp dưới theo chính sách tương ứng. Nhiều CPU hiện đại dùng các dạng write-back ở những cấp phù hợp, nhưng không phải mọi vùng nhớ và thiết bị đều có chính sách giống nhau.

### 12.2. Write miss và Read For Ownership (RFO)

Trên nhiều hệ thống cache theo chính sách **write allocate**, một store tới dòng chưa có với quyền ghi có thể khiến CPU yêu cầu quyền sở hữu dòng, thường gọi là **Read For Ownership (RFO)**. Dữ liệu dòng được đưa vào hệ thống cache rồi sửa các byte cần thiết.

Mô hình:

```text
CPU muốn ghi 4 byte vào một dòng chưa sẵn sàng cho ghi
  └─ yêu cầu quyền sở hữu của dòng
      └─ có thể phải lấy dữ liệu dòng / chuyển trạng thái coherence
          └─ sửa 4 byte trong dòng
              └─ về sau có thể ghi trả dòng dirty
```

Như vậy, một tác vụ tưởng chỉ **ghi** có thể phát sinh cả lưu lượng **đọc để nhận quyền ghi**, rồi lưu lượng **ghi trả**. Đây là một nguồn **write amplification** thường bị bỏ qua khi ước lượng băng thông.

Không nên suy ra mọi store đều tạo RFO: dòng có thể đã ở cache với quyền ghi; store buffer, write combining, non-temporal stores hoặc chính sách bộ nhớ khác có thể thay đổi đường đi.

### 12.3. Non-temporal stores và streaming writes

Một số ISA/compiler cung cấp cơ chế **non-temporal stores** hoặc các dạng ghi luồng để hạn chế làm ô nhiễm cache khi ghi nhiều dữ liệu ít được đọc lại ngay. Có thể giảm chi phí trong những workload lớn, nhưng phụ thuộc căn chỉnh, kích thước, đường truyền và việc dữ liệu có được đọc lại sớm không.

Đây là công cụ tối ưu ở mức thấp: không nên mặc định mọi vòng lặp ghi lớn đều cần non-temporal store. Trong JavaScript/TypeScript thuần, người viết code thường không kiểm soát trực tiếp việc phát ra loại lệnh này.

## 13. Cache coherence: cùng dòng, nhiều lõi

Khi nhiều lõi CPU có cache riêng nhưng cùng truy cập bộ nhớ chia sẻ, phần cứng cần duy trì **nhất quán cache** theo mô hình của kiến trúc.

Các giao thức như các biến thể **MESI/MOESI** dùng trạng thái để theo dõi dòng có thể được chia sẻ, sở hữu để ghi, đã sửa hay cần vô hiệu hóa ở cache khác. Ý nghĩa chi tiết của từng trạng thái và cơ chế chuyển dữ liệu khác nhau theo triển khai.

Một nguyên tắc thường gặp là: để một lõi sửa dòng cache có thể bị chia sẻ, nó cần quyền ghi phù hợp, và những bản sao không còn hợp lệ ở lõi khác phải được xử lý.

**Granularity coherence thường là cache line hoặc đơn vị tương ứng do kiến trúc định nghĩa, không nhất thiết là đúng biến mà lập trình viên đặt tên.**

### 13.1. True sharing và false sharing

**True sharing:** hai luồng thực sự đọc/ghi cùng một giá trị hoặc cùng dữ liệu có phụ thuộc. Ví dụ cả hai cùng tăng `counter`. Cần đồng bộ và quản lý xung đột đúng.

**False sharing:** hai luồng sửa **hai biến khác nhau**, nhưng các biến nằm trong **cùng đơn vị coherence**. Về logic, chúng không chia sẻ biến; về phần cứng, cả hai lại tranh quyền ghi lên cùng dòng.

Ví dụ minh họa với dòng 64 byte:

```text
Một cache line:
+-------------------------------+-------------------------------+
| counterA (8 byte)             | counterB (8 byte)             |
+-------------------------------+-------------------------------+
| ........... những byte khác cùng dòng cache ............. |
+---------------------------------------------------------------+

Core 0: lặp ghi counterA
Core 1: lặp ghi counterB

Hai biến khác nhau, nhưng quyền ghi dòng có thể phải luân chuyển.
```

False sharing có thể khiến dòng bị chuyển trạng thái/invalidate nhiều lần, gây traffic coherence và làm throughput giảm.

### 13.2. Atomic không loại bỏ false sharing

`Atomics.add` hoặc `std::atomic` giải quyết những yêu cầu nguyên tử của phép cập nhật theo mô hình ngôn ngữ, nhưng **không bảo đảm hai atomic khác nhau nằm trên hai cache line**.

Hai bộ đếm độc lập đều được cập nhật bằng atomic có thể vẫn tranh cùng dòng nếu được bố trí sát nhau. Ngược lại, đặt hai biến ở hai dòng khác nhau không tự làm an toàn việc cả hai cùng sửa **một biến**.

### 13.3. Padding và căn chỉnh cho dữ liệu ghi độc lập

Trong C++ có thể minh họa căn chỉnh:

```cpp
#include <atomic>
#include <cstddef>
#include <cstdint>

struct alignas(64) CounterSlot {
    std::atomic<std::uint64_t> value{0};
};

static_assert(alignof(CounterSlot) >= 64);
static_assert(sizeof(CounterSlot) % 64 == 0);
```

Với ABI phù hợp, mảng `CounterSlot` được căn chỉnh theo 64 byte, các slot kế tiếp có khoảng cách là bội số 64 byte. Điều này **có thể giảm false sharing** giữa các counter nếu granularity coherence là 64 byte và quyền ghi được phân tách như dự kiến.

Nhưng đây không phải công thức phổ quát:

- Cỡ dòng/coherence có thể khác 64 byte.
- Padding làm **tăng kích thước working set** và có thể giảm locality đọc.
- Hai bộ đếm vốn ít được ghi hoặc luôn được cập nhật bởi cùng một lõi không nhất thiết cần tách line.
- Một kiểu dữ liệu có nhiều trường hoặc bố trí khác có thể cần phân tích lại.

Chỉ dùng padding khi có bằng chứng về false sharing hoặc workload khiến rủi ro ấy đủ lớn.

## 14. Ví dụ JavaScript với SharedArrayBuffer và giới hạn mô hình

Trong môi trường cho phép `SharedArrayBuffer`, nhiều worker có thể chia sẻ vùng nhớ và dùng `Atomics`. Ví dụ thiết lập hai bộ đếm:

```javascript
const shared = new SharedArrayBuffer(256);
const counters = new Int32Array(shared);

// Hai vị trí gần nhau (4 byte mỗi phần tử):
const nearA = 0;
const nearB = 1;

// Hai vị trí cách nhau 64 byte trong view:
const farA = 0;
const farB = 16;

// Trong các worker tương ứng có thể dùng:
Atomics.add(counters, nearA, 1);
Atomics.add(counters, nearB, 1);
```

Đây chỉ là mã **minh họa vị trí tương đối trong buffer**, không phải benchmark hoàn chỉnh và không có kết luận về hiệu năng. Chỉ số `0` và `16` cách nhau 64 byte, nhưng địa chỉ bắt đầu buffer có thể không được chứng minh là căn chỉnh 64 byte từ API JavaScript. Hai vị trí cách 64 byte chắc chắn không nằm chung **một** dòng 64 byte trong mô hình địa chỉ tuyến tính, dù chúng vẫn có thể chịu các dạng xung đột tài nguyên khác.

Để đo false sharing thực sự cần:

1. Worker riêng, không để hai phép tăng chạy tuần tự trong cùng một worker.
2. Xác nhận các worker thực sự chạy trên những lõi/CPU có cấu trúc cache liên quan.
3. Đồng bộ điểm bắt đầu và số lần cập nhật.
4. Đo thời gian nhiều lượt, tách chi phí khởi động worker khỏi vòng lặp.
5. So với đối chứng phù hợp và kiểm tra tất cả giá trị bộ đếm cuối cùng.
6. Không suy ra false sharing duy nhất từ một chênh lệch thời gian vì scheduler/JIT/Atomics cũng ảnh hưởng.

Cơ chế `SharedArrayBuffer` còn phụ thuộc cấu hình môi trường và yêu cầu bảo mật của nền tảng, đặc biệt trên web. Không nên sử dụng chỉ để tạo ví dụ benchmark nếu môi trường sản phẩm không cần shared memory.

## 15. Cache pollution và thời gian sống của dữ liệu

**Cache pollution** xuất hiện khi đưa vào cache những dòng có ít khả năng được dùng lại, khiến những dữ liệu quan trọng bị thay thế.

Ví dụ một thuật toán duyệt bảng lớn một lần có thể làm giảm tỷ lệ hit của cấu trúc nhỏ được dùng đi dùng lại. Trong hệ thống có nhiều loại dữ liệu, việc phối hợp lịch thực thi các bước có thể quan trọng không kém layout riêng của từng cấu trúc.

Một cách tư duy:

```text
Working set A: lookup table 64 KiB, được đọc lại rất thường xuyên
Working set B: buffer xuất báo cáo 200 MiB, ghi một lần rồi bỏ

Nếu B làm thay thế A trong các cấp cache hữu ích,
bước truy vấn sau đó có thể chịu nhiều cache miss hơn.
```

Giải pháp có thể là chia batch, hạn chế dữ liệu không cần thiết đưa qua các cấp cache, hoặc trong một số nền tảng dùng cơ chế streaming/non-temporal phù hợp. Nhưng **tối ưu cache pollution phải dựa trên thứ tự truy cập và phép đo**, không chỉ dựa vào kích thước danh sách.

## 16. Cache set, associativity và conflict miss

Một cache không nhất thiết cho phép mọi dòng bộ nhớ đặt ở mọi vị trí. Nhiều thiết kế phân cache thành **set** và mỗi set có một số **way** nhất định.

Ví dụ khái niệm:

```text
Cache gồm nhiều set:
  Set 0: Way 0 | Way 1 | ... | Way W-1
  Set 1: Way 0 | Way 1 | ... | Way W-1
  ...
```

Một địa chỉ sẽ ánh xạ đến set theo cơ chế của cache. Nếu nhiều dòng đang cần dùng cùng ánh xạ đến một set nhưng vượt số way hữu dụng, chúng có thể liên tục đẩy nhau ra dù tổng dung lượng dữ liệu nhỏ hơn kích thước cache danh nghĩa.

**Conflict miss** giải thích vì sao một stride hoặc hai mảng có địa chỉ đặc biệt đôi khi hoạt động kém bất ngờ.

Tuy nhiên, mapping set ở CPU hiện đại có thể dùng hashing hoặc các cơ chế phức tạp; không nên đoán công thức set index đơn giản cho một chip cụ thể nếu chưa xác minh kiến trúc. Trong thực tế thường nên:

- Đo nhiều kích thước và stride, không chỉ một con số.
- Tránh thiết kế vòng lặp dựa trên “mánh” địa chỉ nếu chưa có bằng chứng.
- Dùng layout/chunking thuận lợi cho locality nói chung trước khi tối ưu theo cache set.

## 17. Hardware prefetch: tối ưu tự động nhưng có giới hạn

CPU có thể dự đoán mẫu truy cập và nạp dữ liệu trước khi lệnh cần tới, giảm thời gian chờ đối với một số chuỗi truy cập tuần tự hoặc stride đều.

Ví dụ:

```text
Địa chỉ truy cập:
A, A+64, A+128, A+192, ...

Một số prefetcher có thể nhận ra stride đều và yêu cầu các dòng tiếp theo.
```

Nhưng hardware prefetch:

- Không chắc dự đoán được địa chỉ phụ thuộc vào kết quả lookup trước đó (*pointer chasing*).
- Có thể không theo kịp nếu nhiều luồng truy cập tranh băng thông hoặc quá nhiều dòng đang chờ.
- Không loại bỏ byte thừa được truyền khi các dòng nạp chỉ dùng vài byte.
- Có thể dùng cache/băng thông cho dữ liệu đoán sai.
- Hoạt động khác nhau trên các CPU và kiểu truy cập.

Vì vậy, lập trình viên nên ưu tiên **bố trí dữ liệu dễ duyệt tuần tự và giảm truy cập gián tiếp**, thay vì dựa vào việc prefetcher sẽ sửa mọi vấn đề.

### 17.1. Memory-level parallelism và latency hiding

Một CPU có thể có nhiều yêu cầu nhớ đang chờ đồng thời; nếu vòng lặp có các địa chỉ độc lập, phần cứng có thể chồng thời gian xử lý các yêu cầu. Ngược lại, chuỗi pointer chasing kiểu:

```text
node = load(head)
node = load(node.next)
node = load(node.next)
...
```

có sự phụ thuộc: chưa biết địa chỉ node kế tiếp trước khi đọc node hiện tại. Điều này khó che độ trễ hơn một chuỗi đọc địa chỉ được tính độc lập.

Vì thế, **hai cấu trúc cùng đọc số byte như nhau có thể khác latency rất lớn** vì mức song song của yêu cầu nhớ, không chỉ vì cache line utilisation.

## 18. Chia khối (blocking/tiling) để dùng lại line

Một kỹ thuật thường gặp trong xử lý ma trận là **blocking** hoặc **tiling**: chia dữ liệu thành khối vừa khả năng tái sử dụng ở cache, xử lý xong khối này rồi chuyển sang khối khác.

Ví dụ ý tưởng:

```text
Ma trận lớn:
+------+------+------+
|Tile A|Tile B|Tile C|
+------+------+------+
|Tile D|Tile E|Tile F|
+------+------+------+
|Tile G|Tile H|Tile I|
+------+------+------+

Thay vì quét các vùng xa nhau rất nhiều lần:
  xử lý phần dữ liệu cần thiết trong một tile,
  tái sử dụng các dòng còn ở cache,
  rồi mới chuyển tile.
```

Tiling có ích đặc biệt khi thuật toán sử dụng nhiều lần các giá trị trong một vùng, như nhân ma trận, stencil hoặc bộ lọc ảnh. Nếu chỉ đọc mỗi phần tử đúng một lần trong một luồng tuần tự, chia tile có thể không tạo lợi ích đáng kể.

### 18.1. Ước lượng working set cho tile

Ví dụ một bước tính cần cùng lúc ba vùng số thực `float32`, mỗi vùng `T` phần tử. Payload chung là:

\[
B_{\mathrm{tile}} \approx 3 \times T \times 4 = 12T\text{ byte}
\]

Nếu muốn payload chiếm tối đa khoảng 24 KiB theo ngân sách do ta đặt ra, thì:

\[
T \le \frac{24\times1024}{12}=2048.
\]

Đây là **ước lượng điểm bắt đầu**, không phải kết luận tile 2.048 phần tử tối ưu. Cache có thể cần chỗ cho stack, metadata, bảng tra, working set của tác vụ khác; associativity và compiler cũng ảnh hưởng.

### 18.2. Code chunk processing

```typescript
function advanceInChunks(
  positions: Float32Array,
  velocities: Float32Array,
  dt: number,
  chunkSize: number
): void {
  if (
    positions.length !== velocities.length ||
    !Number.isFinite(dt) ||
    !Number.isSafeInteger(chunkSize) ||
    chunkSize < 1
  ) {
    throw new Error("Tham số không hợp lệ");
  }

  for (let start = 0; start < positions.length; start += chunkSize) {
    const end = Math.min(start + chunkSize, positions.length);

    for (let i = start; i < end; i++) {
      positions[i] += velocities[i] * dt;
    }
  }
}
```

Đối với vòng lặp đơn giản chỉ đọc hai mảng và ghi một mảng như trên, bản **không chia chunk** có thể nhanh tương đương hoặc nhanh hơn do ít overhead vòng lặp. Ví dụ minh họa cơ chế chia vùng; không khẳng định tiling luôn có lợi. Lợi ích thường rõ hơn khi mỗi chunk được **dùng lại qua nhiều phép tính**, hoặc cần partition để phân quyền ghi giữa các worker.

## 19. Khi tính cục bộ gặp ECS, sparse set và cấu trúc dữ liệu lớn

Trong Entity–Component–System (ECS), các component cùng loại có thể nằm trong mảng dày đặc để system quét nhanh. Nhưng một system thường cần **nhiều component**.

Ví dụ:

```text
Position IDs: [E-1, E-2, E-5, E-8]
Velocity IDs: [E-2, E-5]

Position values: [p1, p2, p5, p8]
Velocity values: [v2, v5]
```

Không được ghép `Position[i]` với `Velocity[i]` chỉ vì đều có chỉ số `i`. Phải join theo ID hoặc có một layout/chunk bảo đảm rằng các cột ở cùng vị trí thuộc cùng entity.

Về locality:

- **Sparse set:** có vùng dense thuận lợi cho quét một loại component; truy cập component khác có thể cần tra chỉ mục theo ID và gây truy cập gián tiếp.
- **Archetype/chunk:** nhóm entity có cùng bộ component; một system thường đọc đúng những cột cần thiết trong chunk. Có thể tăng locality khi workload ổn định.
- **Thay đổi cấu trúc thường xuyên:** thêm/xóa component có thể cần di chuyển entity giữa nhóm hoặc cập nhật chỉ mục. Cần tính cả chi phí ấy.
- **SIMD:** dễ tận dụng hơn khi dữ liệu số cùng loại có layout và luồng truy cập phù hợp; chỉ có dense array không bảo đảm chương trình tự vector hóa.

Định danh và quyền sở hữu dữ liệu vẫn phải đúng trước khi tối ưu. Khi một system xóa entity bằng swap-and-pop, vị trí dense của một entity khác có thể đổi; cache line không có trách nhiệm giữ đúng business ID hoặc handle.

## 20. Khi nào cần ưu tiên giảm byte, khi nào cần giảm truy cập gián tiếp?

Có ít nhất ba nút thắt khác nhau:

1. **Bandwidth-bound:** chương trình cần truyền rất nhiều byte, CPU có thể xử lý nhanh hơn tốc độ dữ liệu tới. Giảm byte tải, chọn SoA hoặc nén dữ liệu thích hợp có thể hữu ích.
2. **Latency-bound:** số lượng truy cập phụ thuộc chuỗi hoặc miss khó chồng lấp khiến CPU đợi. Giảm pointer chasing và thiết kế index/layout gần nhau có thể hữu ích.
3. **Compute-bound:** phép toán, nhánh hoặc chuyển đổi kiểu chiếm phần lớn thời gian. Tối ưu cache có thể cho ít lợi ích hơn cải tiến thuật toán và vector hóa phù hợp.

Một workload còn có thể chuyển nút thắt theo kích thước dữ liệu hoặc CPU sử dụng.

Ví dụ:

| Workload | Khả năng đáng chú ý | Hướng thử |
| --- | --- | --- |
| Đọc tuần tự hàng trăm MB số | Băng thông/cache capacity | SoA, giảm trường không dùng, batch, compression khi hợp lý |
| Duyệt linked list ngẫu nhiên | Độ trễ và pointer chasing | Index/packed vector, giảm số hop |
| Nhiều worker cập nhật bộ đếm sát nhau | Coherence / false sharing | Phân vùng, counter cục bộ, padding khi đo thấy cần |
| Nhân ma trận | Tái sử dụng dữ liệu và compute | Tiling, thứ tự loop, SIMD/BLAS theo nền tảng |
| Duyệt entity thưa | Quét slot trống hoặc lookup chéo | Packed active set, sparse index/chunk |
| Quét bảng một lần rồi bỏ | Cache pollution | Streaming access, sắp lịch, chunking nếu có tái sử dụng |

## 21. Phương pháp đo: chứng minh thay vì phỏng đoán

Một bài thử hiệu năng có thể gây hiểu lầm nếu so hai hàm làm **khối lượng công việc khác nhau** hoặc compiler/runtime loại bỏ kết quả tính toán.

Quy trình thực dụng:

1. **Xác định một tác vụ thực:** ví dụ cộng một triệu số, cập nhật vị trí hoặc đọc một trường từ mọi bản ghi.
2. **Tạo các cách biểu diễn giữ cùng ngữ nghĩa:** AoS đóng gói và SoA, hoặc hai thứ tự duyệt cùng ma trận.
3. **Giữ cùng dữ liệu và xác nhận kết quả:** phân biệt lỗi layout với sai khác số thực do đổi thứ tự tính.
4. **Warm-up và chạy nhiều lượt:** JIT và memory allocator có thể làm lệch lượt đầu.
5. **Thay đổi kích thước tập dữ liệu:** nhỏ vừa cache, gần ngưỡng cache, lớn hơn LLC và lớn hơn RAM hữu ích của bài thử (trong phạm vi an toàn).
6. **Đo cả bộ nhớ và CPU:** thời gian, throughput, allocation/GC, counters phần cứng khi sẵn có.
7. **Kiểm soát môi trường:** CPU scaling, core affinity nếu có điều kiện, tác vụ nền, trạng thái nhiệt, số luồng và cách cấp phát.
8. **Lặp trên workload đại diện:** đọc, ghi, join, thêm/xóa, dữ liệu có mật độ thực tế.
9. **Giải thích kết quả trong phạm vi bằng chứng:** số miss giảm không tự chứng minh toàn bộ ứng dụng nhanh hơn.

### 21.1. Mẫu benchmark minh họa trong JavaScript

```typescript
function timeRun(
  label: string,
  run: () => number,
  repetitions: number
): void {
  if (!Number.isSafeInteger(repetitions) || repetitions < 1) {
    throw new Error("repetitions không hợp lệ");
  }

  // Khởi động đường code trước khi đo.
  let checksum = run();
  checksum += run();

  const start = performance.now();
  for (let i = 0; i < repetitions; i++) {
    checksum += run();
  }
  const elapsed = performance.now() - start;

  console.log({
    label,
    milliseconds: elapsed,
    checksum,
  });
}

const cols = 1024;
const rows = 1024;
const matrix = new Float64Array(rows * cols);

for (let i = 0; i < matrix.length; i++) {
  matrix[i] = (i % 127) / 127;
}

timeRun(
  "row-order",
  () => sumRowMajor(matrix, rows, cols),
  20
);

timeRun(
  "column-order",
  () => sumColumnOrder(matrix, rows, cols),
  20
);
```

Mã sử dụng `performance.now()` trong môi trường JavaScript có hỗ trợ API này. Đây **không phải benchmark chuẩn hóa**: hai lần warm-up thường chưa đủ, cần nhiều mẫu phân bố, kiểm soát nhiễu và xác nhận checksum trong sai số. Kết quả phụ thuộc máy, runtime, JIT và cách đặt dữ liệu.

Quan trọng hơn, benchmark này chỉ đo **thời gian quan sát được**; nó **không trực tiếp đo số dòng cache hoặc byte DRAM đã truyền**. Để kết luận một thay đổi có giảm miss/băng thông hay không, nên kết hợp công cụ profiling/hardware counters phù hợp với hệ điều hành và CPU.

### 21.2. Bảng đo mong muốn

| Chỉ số | Ý nghĩa | Điểm cần kiểm tra |
| --- | --- | --- |
| Thời gian mỗi lượt | Hiệu năng tác vụ thực | P50/P95, nhiễu và số lần chạy |
| Throughput | Phần tử hoặc byte hữu ích/giây | Công việc có tương đương giữa các phiên bản? |
| L1/LLC misses | Dữ liệu thiếu ở mức cache được đo | Tên/scope của counter tùy CPU |
| DRAM read/write bytes | Lưu lượng ở memory controller | Không suy từ L1 miss × 64 |
| Instructions/cycles | Chi phí thực thi | IPC bị ảnh hưởng cả nhánh và phụ thuộc |
| Cache-to-cache transfers | Gợi ý lưu lượng coherence | False sharing cần bằng chứng bổ sung |
| Memory allocation và GC | Chi phí runtime | Layout object khác typed array |
| Cache/TLB miss khi thay kích thước | Ảnh hưởng working set và pages | Không gộp hai loại miss làm một |

## 22. Các ngộ nhận phổ biến

**“CPU chỉ đọc đúng 4 byte nên truy cập một `float32` rất rẻ.”** CPU có thể cần nạp dòng lớn hơn khi cache miss; phải xét locality và các cấp cache.

**“Mọi lần đọc 4 byte đều tạo một lần đọc 64 byte từ DRAM.”** Sai. Cache hit, prefetch, tầng cache khác, cache-to-cache transfer và đường truyền nội bộ đều có thể tham gia; 64 byte cũng không phải kích thước phổ quát.

**“Cache line và page giống nhau.”** Không. Cache line thường nhỏ hơn nhiều và có mục đích khác page/TLB.

**“Căn chỉnh theo 8 byte nghĩa là căn chỉnh theo cache line.”** Không. Hai điều kiện có kích thước khác nhau.

**“Cache miss bằng đúng số lần DRAM access.”** Không. Miss ở một cấp cache có thể được phục vụ bởi cấp cache thấp hơn.

**“AoS luôn chậm hơn SoA.”** Không. Phụ thuộc số trường dùng mỗi tác vụ, bố trí thật của ngôn ngữ, kiểu truy cập và CPU.

**“`Float32Array` luôn nằm đúng ranh giới 64 byte.”** API không bảo đảm căn chỉnh 64 byte chỉ từ kiểu phần tử.

**“Duyệt tuần tự thì không có miss.”** Quét một mảng lớn lần đầu vẫn có thể có cold miss; dữ liệu vượt cache hoặc cạnh tranh set vẫn có miss. Tuần tự chủ yếu tăng khả năng **dùng hữu ích những byte được nạp** và giúp prefetch.

**“Một vòng lặp có ít lệnh hơn sẽ luôn nhanh hơn.”** Nếu mỗi lệnh chạm một dòng khác nhau hoặc có chuỗi phụ thuộc bộ nhớ, thời gian chờ có thể lớn hơn chi phí tính toán.

**“Chỉ ghi nên không có lưu lượng đọc.”** Với write-allocate/RFO và những trạng thái coherence nhất định, một số ghi có thể cần lấy quyền sở hữu/dữ liệu dòng trước.

**“Dùng atomic là hết false sharing.”** Atomic không tự đặt các biến trên những cache line khác nhau. Nó giải quyết một vấn đề đồng bộ khác.

**“Padding 64 byte luôn tối ưu.”** Không. Padding có thể tăng working set, giảm locality và kích thước coherence thực tế có thể khác.

**“Cache line làm chương trình đúng hay sai.”** Cache line ảnh hưởng hiệu năng và coherence, nhưng không tự bảo vệ định danh, bất biến dữ liệu hay transaction. Tính đúng đắn vẫn là trách nhiệm của hợp đồng dữ liệu và đồng bộ.

## 23. Bài tập thực hành

### Bài tập 1: Tính số giá trị trên một dòng

Giả sử cache line 64 byte.

**Yêu cầu:** Một dòng có thể chứa bao nhiêu giá trị `float32` 4 byte, `float64` 8 byte và bản ghi nhị phân cố định 16 byte, nếu chúng nằm hoàn toàn trong dòng và được đóng gói liên tiếp?

**Gợi ý:** Lần lượt 16, 8 và 4 giá trị. Đây là số lý thuyết khi vùng bắt đầu phù hợp; một bản ghi có thể cắt qua ranh giới dòng.

### Bài tập 2: Giá trị cắt qua hai dòng

Với cache line 64 byte, một giá trị 8 byte bắt đầu ở địa chỉ 124.

**Yêu cầu:** Nó nằm trên mấy dòng? Xác định khoảng địa chỉ của những dòng ấy.

**Gợi ý:** Giá trị trải từ 124 đến 131; chạm dòng 64–127 và 128–191.

### Bài tập 3: Ước lượng read amplification

Một tác vụ cần một số `float32` 4 byte từ mỗi bản ghi 64 byte, các bản ghi liên tiếp và mỗi dòng chỉ chứa đúng một bản ghi.

**Yêu cầu:** Tính tỷ lệ byte hữu ích nếu mỗi bản ghi thực sự khiến một dòng 64 byte phải được nạp và các trường còn lại không được dùng.

**Gợi ý:** \(4/64=6{,}25\%\). Kết quả là tỷ lệ payload mô hình, không phải số DRAM đo được khi dữ liệu đã có trong cache.

### Bài tập 4: Phân tích loop order

Một ma trận `Float64Array` được lưu row-major, có 4096 hàng và 512 cột.

**Yêu cầu:** So sánh bước nhảy byte khi duyệt `row` trong vòng ngoài và `column` trong vòng trong, với trường hợp đảo ngược hai vòng.

**Gợi ý:** Trong thứ tự theo hàng, mỗi bước cột nhảy 8 byte. Với thứ tự theo cột, mỗi bước hàng nhảy \(512 \times 8 = 4096\) byte. Phân tích thêm TLB/page khi số bước lớn.

### Bài tập 5: Phân biệt cache line và page

Một hệ thống giả định dùng cache line 64 byte và page 4 KiB.

**Yêu cầu:** Một page chứa bao nhiêu line? Nếu một chương trình truy cập đúng một byte trong mỗi page, tại sao nó có thể gặp cả cache miss và TLB pressure?

**Gợi ý:** \(4096/64=64\) line/page. Chương trình dùng rất ít byte của mỗi page, đồng thời trải truy cập trên nhiều bản dịch địa chỉ.

### Bài tập 6: Nhận diện false sharing

Hai worker mỗi worker cập nhật một bộ đếm 8 byte của riêng mình. Hai bộ đếm nằm trong cùng một dòng cache 64 byte.

**Yêu cầu:** Giải thích vì sao có thể phát sinh lưu lượng coherence dù hai biến độc lập. Chọn hai giải pháp để cân nhắc và nêu đánh đổi.

**Gợi ý:** Tách theo dòng/padding hoặc gom bộ đếm cục bộ rồi gộp theo đợt; đổi lại là dùng thêm RAM hoặc cần bước gộp/tính nhất quán.

### Bài tập 7: Thiết kế bố trí dữ liệu cho ECS

Một `MovementSystem` chỉ đọc `positionX` và `velocityX` của 300.000 entity trong mỗi frame, còn hệ thống giao diện thi thoảng cần đọc đầy đủ mọi trường của một entity.

**Yêu cầu:** Đề xuất AoS, SoA hoặc layout lai. Nêu cách join theo ID và chính sách giữ cấu trúc đúng khi xóa entity.

**Gợi ý:** SoA cho các cột nóng có thể giảm byte không sử dụng. Tra cứu một entity nên dựa vào handle/ID chứ không dùng vị trí dense không ổn định. Việc xóa cần cập nhật tất cả cột và chỉ mục.

### Bài tập 8: Tối ưu không được đổi kết quả

Bạn được giao tối ưu hàm duyệt ma trận bằng cách đổi thứ tự vòng lặp.

**Yêu cầu:** Viết kiểm thử để xác nhận kết quả hợp lệ, nêu trường hợp đổi thứ tự bị cấm do phụ thuộc dữ liệu, và xác định tiêu chí chấp nhận sai khác số thực nếu có.

**Gợi ý:** Kiểm tra nhiều ma trận, giá trị biên và thuật toán có cập nhật tại chỗ. Phép cộng số thực không kết hợp tuyệt đối nên dùng tiêu chí sai số phù hợp miền bài toán.

### Bài tập 9: Thiết kế một microbenchmark có đối chứng

Bạn muốn biết việc tách hai bộ đếm giữa hai cache line có cải thiện hiệu năng không.

**Yêu cầu:** Mô tả cấu hình đối chứng, cách tách chi phí worker startup, cách xác nhận số lần cập nhật, số lượt đo và những yếu tố không thể kết luận chỉ từ elapsed time.

**Gợi ý:** Hai worker thực sự chạy song song, cùng số vòng và cùng cơ chế atomic; thay đúng layout, giữ các yếu tố còn lại tương đương. Dùng profiler/coherence counters khi có điều kiện.

### Bài tập 10: Bài toán chunking

Một bước tính cần hai mảng nguồn và một mảng kết quả, mỗi mảng `float32`. Muốn payload của ba chunk cùng lúc không quá 48 KiB.

**Yêu cầu:** Tính số phần tử tối đa mỗi chunk theo mô hình payload và giải thích vì sao đây không phải kích thước tile tối ưu chắc chắn.

**Gợi ý:** \(3 \times 4 \times T \le 48 \times 1024\), nên \(T \le 4096\). Working set còn dữ liệu tạm, cache conflict, các bước tính khác và overhead.

## 24. Checklist khi chọn layout theo cache line

- **Dữ liệu cần dùng:** vòng lặp thực sự đọc/ghi những trường nào, bao nhiêu byte cho mỗi phần tử?
- **Bố trí vật lý:** có biết layout thật không, hay chỉ suy từ object/type ở mức ngôn ngữ?
- **Granularity:** lệnh đọc/ghi mấy byte, line cache bao nhiêu, page có kích thước gì?
- **Spatial locality:** sau một lần đọc, các byte lân cận có được dùng sớm không?
- **Temporal locality:** dữ liệu có được dùng lại trước khi bị đẩy khỏi cache không?
- **Stride và alignment:** có cắt qua line, nhảy xa, hoặc gây xung đột set thường xuyên không?
- **Đường ghi:** có write allocate/RFO, write-back hoặc yêu cầu coherence đáng chú ý không?
- **Đồng thời:** các vùng ghi của hai worker có chồng nhau hoặc false sharing không?
- **Working set:** layout và tile có phù hợp bộ nhớ đệm hữu ích của thao tác không?
- **Tính đúng đắn:** việc đổi layout/thứ tự xử lý có giữ ID, đơn vị, thứ tự nghiệp vụ và kết quả không?
- **Số liệu:** đã đo elapsed time, throughput, cache/TLB events hoặc memory traffic khi có công cụ phù hợp?
- **Khả năng thay thế:** có tách hợp đồng nghiệp vụ khỏi bố trí nội bộ để có thể điều chỉnh theo phần cứng không?

## 25. Ghi nhớ

**Cache line là một đơn vị tổ chức và di chuyển dữ liệu quan trọng của nhiều bộ nhớ đệm CPU; nó lớn hơn nhiều giá trị mà một lệnh đơn lẻ cần đọc hoặc ghi.** Khi dòng chưa có ở cấp cache thích hợp, nạp dòng thường phục vụ cả vùng địa chỉ lân cận. Nếu chương trình dùng lại các byte lân cận, chi phí được chia cho nhiều phép tính; nếu chương trình chỉ dùng vài byte rồi bỏ, việc bố trí có thể lãng phí cache và băng thông.

Ba ý chính cần mang sang các bài về locality, SoA, ECS và SIMD:

1. **Dùng dữ liệu cạnh nhau có chủ đích:** ưu tiên quét tuần tự/chunk cho các trường nóng, cân nhắc AoS/SoA theo thao tác chứ không theo thói quen.
2. **Phân biệt cấp độ và đơn vị:** 4 byte của lệnh, 64 byte giả định của cache line, burst truyền dữ liệu và page/TLB là những tầng khác nhau; một miss ở L1 không tự bằng một lượt đọc DRAM.
3. **Đo trong workload thật:** cache hit, bandwidth, latency, prefetch, false sharing và tính toán có thể là những nút thắt khác nhau.

Dữ liệu cần được biểu diễn rõ hợp đồng và giữ quyền sở hữu khi thay đổi; cách bố trí vật lý có thể tối ưu độc lập. Đó chính là tinh thần **DATA_ORIENTED_PROGRAMMING**: dùng mô hình phần cứng để hướng dẫn cách đặt và xử lý dữ liệu, nhưng luôn giữ tính đúng đắn, khả năng suy luận và kết quả đo thực tế làm tiêu chuẩn.

