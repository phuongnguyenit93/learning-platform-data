# Thanh ghi, bộ nhớ đệm nhiều cấp và bộ nhớ chính

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Mô tả đường đi của dữ liệu qua **thanh ghi CPU (registers)**, **cache L1/L2/L3** và **bộ nhớ chính (RAM/DRAM)** khi một chương trình đọc và ghi dữ liệu.
2. Giải thích vì sao **độ trễ truy cập (latency)**, **băng thông (bandwidth)**, **cache hit/miss**, **cache line** và **tính cục bộ (locality)** ảnh hưởng đến hiệu năng, ngay cả khi hai thuật toán có cùng độ phức tạp Big-O.
3. Phân biệt **địa chỉ ảo, trang bộ nhớ và TLB** với cache dữ liệu, đồng thời hiểu các khái niệm **cache coherence, false sharing, NUMA** ở mức thiết kế.
4. Liên hệ mẫu truy cập tuần tự, nhảy bước (*stride*), ngẫu nhiên và lần theo con trỏ với lựa chọn **mảng, đối tượng, AoS, SoA và typed array**.
5. Tổ chức phép xử lý theo **batch**, giảm số lượt quét/cấp phát, cân nhắc **SIMD và ECS** mà vẫn bảo vệ hợp đồng, độ chính xác và quyền sở hữu dữ liệu.
6. Viết các ví dụ TypeScript minh họa vùng dữ liệu liên tục, phép cập nhật có kiểm soát, hai thứ tự duyệt ma trận và thí nghiệm benchmark.
7. Đưa ra giả thuyết có thể đo bằng profiler/benchmark trước khi tối ưu; không tự nhận một bố cục bộ nhớ là nhanh nhất trên mọi CPU, runtime và workload.

---

## 1. Cùng một thuật toán \(O(N)\) nhưng tại sao tốc độ khác nhau?

Giả sử bạn cần tính tổng một triệu giá trị. Hai cách biểu diễn dữ liệu:

- Một dãy số liên tiếp trong vùng bộ nhớ có kiểu, được đọc theo thứ tự.
- Một triệu object riêng biệt, mỗi object chứa một số và tham chiếu tới object kế tiếp.

Cả hai cùng cần đọc \(N\) giá trị, vì vậy đều có độ phức tạp **\(O(N)\)**. Tuy nhiên thời gian thực tế có thể khác nhau vì CPU phải **lấy dữ liệu từ đâu**, có cần đợi dữ liệu đến không, và dữ liệu sắp tới có nằm gần dữ liệu vừa đọc không.

Một phép cộng đơn giản có thể thực hiện rất nhanh khi toán hạng đã sẵn sàng trong thanh ghi. Nhưng nếu toán hạng chưa có trong cache, bộ xử lý phải chờ những tầng bộ nhớ xa hơn. Trong một vòng lặp lớn, **thời gian chờ dữ liệu** có thể lấn át thời gian làm phép cộng.

Đó là lý do Data-Oriented Programming (DOP) và Data-Oriented Design (DOD) thường quan tâm:

- Dữ liệu nào thật sự cần cho phép xử lý?
- Nó nằm trong cấu trúc gì và được duyệt theo thứ tự nào?
- Có cần đi qua nhiều object/tham chiếu không?
- Một vòng lặp đang dùng lại dữ liệu vừa nạp hay luôn đòi dữ liệu mới?
- Có đang tạo nhiều bản sao hoặc object tạm không?
- Có thể xử lý theo lô để giảm overhead mà vẫn giữ đúng nghiệp vụ không?

**Điểm xuất phát không phải “chọn SoA hay ECS”.** Hãy đo hoặc xác định nút thắt trước, rồi chọn cấu trúc phù hợp với đường truy cập nóng.

## 2. Bức tranh tổng thể: các tầng lưu trữ ở gần và xa CPU

Một mô hình đơn giản của hệ thống máy tính hiện đại:

```mermaid
flowchart TD
    I["Lệnh CPU và các đơn vị thực thi"] <--> R["Thanh ghi CPU<br/>Giá trị đang được thao tác"]
    R <--> L1["Cache L1<br/>Rất gần lõi"]
    L1 <--> L2["Cache L2<br/>Dung lượng thường lớn hơn L1"]
    L2 <--> L3["Cache L3 / LLC nếu có<br/>Có thể chia sẻ giữa nhiều lõi"]
    L3 <--> M["Bộ nhớ chính RAM / DRAM"]
    M <--> S["SSD / hệ thống lưu trữ<br/>Không thuộc đường cache CPU thông thường"]
```

**Sơ đồ là mô hình khái niệm**, không phải mô tả vật lý bắt buộc. Trên CPU thực tế:

- L1 thường được chia thành cache lệnh và cache dữ liệu.
- L1/L2 thường gắn với lõi hoặc cụm lõi; L3/LLC có thể được chia sẻ hoặc phân vùng.
- Một số CPU không có L3, có nhiều tầng khác, hoặc dùng cấu trúc cache không tuân theo một đường tuyến tính đơn giản.
- Bộ điều khiển bộ nhớ, bộ tiền nạp, mạng liên kết giữa lõi và các tầng TLB có thể tác động đáng kể đến hiệu năng.
- Dữ liệu có thể được lấy từ cache của lõi khác tùy hệ thống coherence, không phải mọi cache miss đều đi thẳng xuống DRAM.

Tuy có ngoại lệ, các nguyên tắc chung là:

1. **Tầng gần CPU** có dung lượng nhỏ hơn, độ trễ thường thấp hơn và được tối ưu cho những lần sử dụng gần nhau.
2. **Tầng xa** chứa được nhiều dữ liệu hơn nhưng thường đắt hơn về thời gian truy cập.
3. Chương trình chạy tốt khi nó **tận dụng giá trị đã được đưa lên tầng gần**, giảm những lần phải đợi tầng xa.

### 2.1. So sánh định tính

| Tầng | Dữ liệu điển hình | Quy mô/đặc tính | Lưu ý |
|---|---|---|---|
| **Thanh ghi** | Toán hạng, biến tạm, địa chỉ, kết quả SIMD | Rất ít, gắn với lõi và ngữ cảnh thực thi | Compiler/CPU quyết định phân bổ, có thể bị spill |
| **L1 cache** | Lệnh/dữ liệu vừa được dùng | Nhỏ, độ trễ rất thấp | Thường có L1D và L1I riêng |
| **L2 cache** | Tập dữ liệu đang làm việc lớn hơn | Lớn hơn L1 trên nhiều CPU, độ trễ thường cao hơn | Tổ chức cụ thể tùy CPU |
| **L3/LLC** | Dữ liệu tái sử dụng giữa các lõi hoặc tập lớn hơn | Có thể chia sẻ; không phải CPU nào cũng có | Chính sách chia sẻ, inclusive/exclusive khác nhau |
| **DRAM** | Heap, stack, dữ liệu ứng dụng, trang bộ nhớ | Dung lượng lớn, độ trễ cao hơn cache | Chịu giới hạn băng thông và cách đặt trang |
| **SSD** | File, database, dữ liệu bền vững | Dung lượng lớn, khác bản chất RAM | Không phải một “cache level” của CPU |

**Không gắn cố định một con số nanosecond cho mọi tầng.** Độ trễ thay đổi theo kiến trúc, tần số, trạng thái công suất, truy cập tuần tự/ngẫu nhiên, tranh chấp, số lõi và cách đo. Khi cần tối ưu cụ thể, dùng tài liệu CPU và số liệu trên máy triển khai.

### 2.2. Phân biệt cache CPU và cache ứng dụng

Hai khái niệm “cache” thường bị trộn lẫn:

- **Cache CPU:** phần cứng giữ các bản sao dữ liệu/lệnh gần CPU; chương trình thường không chỉ định trực tiếp từng cache line nằm ở đâu.
- **Cache ứng dụng:** `Map`, Redis hoặc dữ liệu lưu trong RAM nhằm tránh truy vấn lại nguồn ngoài; ứng dụng thiết kế thời hạn, chính sách làm mới và quyền truy cập.

Một `Map` dùng làm cache sản phẩm **vẫn phải được CPU đọc qua các tầng bộ nhớ phần cứng**. Giảm số lần gọi database bằng application cache không có nghĩa mọi lần đọc `Map` đều là cache hit của L1.

## 3. Thanh ghi: nơi phép tính sử dụng toán hạng

**Thanh ghi (register)** là vùng lưu trữ rất nhỏ, tốc độ truy cập cao, gắn với các đơn vị thực thi của CPU. Những lệnh số học thường sử dụng toán hạng trong thanh ghi, sau đó kết quả có thể được giữ lại hoặc ghi ra bộ nhớ.

Ví dụ mã giả gần với kiến trúc load/store:

```text
load  r1, [address_x]    ; đọc x từ bộ nhớ vào thanh ghi r1
load  r2, [address_vx]   ; đọc vx vào r2
mul   r3, r2, dt        ; nhân vận tốc với khoảng thời gian
add   r1, r1, r3        ; tính vị trí mới
store [address_x], r1   ; ghi kết quả trở lại bộ nhớ
```

Đây **không phải cú pháp assembly của một ISA cụ thể**. Nhiều kiến trúc còn có lệnh vector, lệnh kết hợp nhân-cộng (*FMA*) và những cách tổ chức thao tác phức tạp hơn. Mục đích chỉ là minh họa **dữ liệu phải được đưa tới đơn vị tính**.

### 3.1. Thanh ghi không phải biến cục bộ trong mã nguồn

```typescript
function nextPosition(x: number, velocity: number, dt: number): number {
  return x + velocity * dt;
}
```

Việc `x` và `velocity` là tham số **không chứng minh** chúng chắc chắn nằm trong thanh ghi tại mọi thời điểm. Compiler/JIT và CPU có thể:

- Giữ giá trị trong thanh ghi qua nhiều lệnh.
- Nạp lại giá trị từ cache nếu cần.
- Tính và lưu tạm ở dạng khác sau khi tối ưu.
- Không giữ được tất cả giá trị nếu **áp lực thanh ghi (register pressure)** quá cao.

Khi số giá trị sống đồng thời vượt khả năng sử dụng thanh ghi, compiler có thể **spill** một phần giá trị sang vùng nhớ (thường ở stack frame hoặc vùng tương đương), tạo thêm load/store. Do đó “tách một vòng lặp thành một biểu thức dài với hàng chục biến” không tự động nhanh hơn.

### 3.2. Thanh ghi vô hướng và thanh ghi vector

Các CPU có thể có:

- **Thanh ghi vô hướng:** chứa các giá trị nguyên, địa chỉ hoặc số thực tùy ISA.
- **Thanh ghi vector/SIMD:** giữ nhiều phần tử để áp dụng cùng phép toán trên một nhóm phần tử.

SIMD là lựa chọn đáng xét khi thuật toán thực hiện **cùng một phép tính trên nhiều dữ liệu độc lập**. Nhưng cần dữ liệu phù hợp, loại số đúng và hỗ trợ compiler/runtime. Tăng số phần tử trong một thanh ghi không giải quyết được vấn đề nếu dữ liệu còn phải chờ DRAM hoặc thuật toán phụ thuộc tuần tự giữa các phần tử.

### 3.3. Không giả định phép biến đổi thuần là “miễn phí”

Việc tách hàm nhỏ trong DOP giúp biểu diễn hợp đồng rõ và dễ kiểm thử. Compiler có thể inline các hàm đơn giản, nhưng không có bảo đảm mọi lời gọi đều bị loại bỏ overhead. Đo đường chạy thực tế; ưu tiên thiết kế đúng trước, tối ưu sau nếu profiler chứng minh overhead đáng kể.

## 4. Cache L1, L2 và L3: tập dữ liệu đang được dùng

**Cache của CPU** lưu bản sao dữ liệu hoặc lệnh từ các tầng bên dưới. Khi chương trình yêu cầu một địa chỉ, phần cứng tìm cách phục vụ từ một cache thích hợp. Nếu dữ liệu đã có trong cache tại thời điểm tra, đó là **cache hit**; nếu không có và cần lấy từ nơi khác, đó là **cache miss**.

### 4.1. Cache hit và miss

Một đường đi đơn giản:

```mermaid
flowchart TD
    A["CPU cần dữ liệu tại địa chỉ X"] --> B{"Dữ liệu đã có<br/>ở cache gần?"}
    B -->|Hit| C["Trả dữ liệu cho lệnh đọc"]
    B -->|Miss| D["Tìm ở cache khác / DRAM"]
    D --> E["Mang khối dữ liệu về<br/>theo chính sách phần cứng"]
    E --> C
```

Mô hình này bỏ qua nhiều chi tiết như TLB, cache coherence, out-of-order execution, hardware prefetch và khả năng thực hiện nhiều yêu cầu bộ nhớ cùng lúc. Trong thực tế, một miss có thể chồng lấp với công việc khác; **không thể nhân số miss với một latency cố định** rồi xem đó là toàn bộ thời gian chạy.

### 4.2. Vì sao phải có nhiều tầng?

Không thể vừa làm một kho dữ liệu rất lớn, rất gần lõi, vừa giữ độ trễ cực thấp với chi phí phần cứng hợp lý. Kiến trúc nhiều tầng cân bằng:

- **L1:** ưu tiên thời gian truy cập thấp cho tập dữ liệu và lệnh nóng.
- **L2:** chứa tập làm việc lớn hơn, giảm số lần đi tới tầng xa.
- **L3/LLC:** có thể giữ dữ liệu chung hoặc dữ liệu cần tái sử dụng giữa nhiều lõi.
- **DRAM:** chứa phần lớn bộ nhớ làm việc của ứng dụng.

Không nên mặc định L3 luôn dùng chung cho **toàn bộ socket**, hoặc dữ liệu trong L1 nhất thiết cũng có mặt ở L2/L3. Thiết kế cache inclusive, exclusive và non-inclusive thay đổi theo vi kiến trúc.

### 4.3. Cache line: phần cứng thường lấy theo khối

Nhiều CPU thông dụng sử dụng **cache line 64 byte**, nhưng kích thước này **không phải quy tắc phổ quát**. Ta dùng 64 byte làm ví dụ có điều kiện.

Nếu một vòng lặp dùng `Float32Array` (mỗi phần tử 4 byte), thì **một vùng 64 byte liên tục chứa 16 giá trị float32**:

\[
64\ \text{byte} \div 4\ \text{byte/phần tử} = 16\ \text{phần tử}
\]

Khi CPU nạp khối có giá trị `x[0]`, những phần tử ở gần địa chỉ đó có thể cùng nằm trong cache line được đưa vào. Nếu vòng lặp đọc `x[1]`, `x[2]`..., dữ liệu rất có thể đã ở tầng gần, tùy cache state và alignment.

Nếu chỉ đọc `x[0]` rồi nhảy tới một giá trị cách 64 byte, mỗi yêu cầu có thể dùng rất ít dữ liệu từ một cache line. Đây là một dấu hiệu **spatial locality kém** khi dữ liệu không còn sẵn trong cache.

### 4.4. Vị trí trong cache và chuyện bị đẩy ra ngoài

Cache có dung lượng hữu hạn. Khi một tập dữ liệu lớn được quét, những cache line cũ có thể bị thay thế. Đặc biệt:

- **Capacity miss:** tập dữ liệu cần sử dụng lớn hơn khả năng giữ hữu ích của cache.
- **Conflict miss:** nhiều địa chỉ cạnh tranh cùng những vị trí của cache do cách ánh xạ.
- **Compulsory/cold miss:** lần đầu truy cập một dữ liệu chưa có trong cache.

Ba nhóm trên là **mô hình phân tích**, không phải bộ đo phần cứng bắt buộc phải cho ra ba bộ đếm tách biệt. Một profiler thường cho biết cache misses, stalls hoặc các counter liên quan; suy ra nguyên nhân phải kết hợp với workload.

Khả năng một cache line được giữ hay thay thế còn tùy số đường (*associativity*), chính sách replacement và kiến trúc cụ thể. Không cần mô phỏng chính xác thuật toán thay thế cache để quyết định một vòng lặp nên duyệt tuần tự hay ngẫu nhiên.

### 4.5. Đọc và ghi vào cache

Cache không chỉ phục vụ đọc. Lệnh ghi có thể cập nhật cache line, làm nó trở thành **dirty** rồi ghi lại xuống tầng dưới theo chính sách **write-back**, hoặc thực hiện cơ chế khác như write-through. Việc ghi trên vùng chưa có cache line có thể gây **write-allocate** tùy thiết kế và kiểu truy cập.

Vì vậy không nên ước lượng lưu lượng DRAM bằng cách đếm đơn giản “một phép ghi = đúng một lần truyền số byte của phần tử”. Cache-line granularity, coherence, write allocation, eviction và streaming store có thể làm lưu lượng thực khác với số byte đọc/ghi ở cấp chương trình.

## 5. Bộ nhớ chính (RAM/DRAM): lớn nhưng không miễn phí

**DRAM** giữ phần lớn dữ liệu ứng dụng đang hoạt động: object, mảng, stack của luồng, heap của runtime, buffer và các trang bộ nhớ đã ánh xạ. RAM nhanh hơn đáng kể so với ổ lưu trữ trong nhiều bài toán, nhưng **chậm hơn rất nhiều so với việc dùng dữ liệu đã có ở thanh ghi hoặc cache gần**.

Hai giới hạn quan trọng:

- **Latency:** thời gian một yêu cầu phụ thuộc phải chờ dữ liệu, đặc biệt khi không có công việc độc lập để che giấu độ trễ.
- **Bandwidth:** số byte có thể được chuyển trong một đơn vị thời gian khi nhiều yêu cầu được phát và phục vụ liên tục.

### 5.1. Latency khác bandwidth

Hãy tưởng tượng một đường vận chuyển:

- **Latency** là thời gian một chiếc xe đi từ điểm A đến B.
- **Bandwidth** là lượng hàng có thể chuyển trên tuyến đường mỗi giây khi có nhiều xe.

Một đường có thể có băng thông cao nhưng một yêu cầu đơn lẻ vẫn chậm. Ngược lại, một tầng cache rất nhanh với truy cập nhỏ có thể không đủ dung lượng để giữ cả tập dữ liệu lớn.

Ví dụ:

- Duyệt một mảng lớn tuần tự có thể tận dụng nhiều yêu cầu nhớ cùng lúc và prefetch, nên bị giới hạn bởi **băng thông bộ nhớ**.
- Duyệt một linked list mà địa chỉ node tiếp theo chỉ biết sau khi đọc node hiện tại tạo **chuỗi phụ thuộc tải dữ liệu**, dễ bị giới hạn bởi **latency**.
- Một thuật toán tính rất nhiều phép toán trên dữ liệu đã sẵn sàng có thể bị giới hạn bởi **năng lực tính toán**, không phải DRAM.

Không nên gọi mọi chương trình chậm trên dữ liệu lớn là “memory-bound” mà không kiểm tra.

### 5.2. Bộ nhớ ảo, trang bộ nhớ và TLB

Ứng dụng thường làm việc với **địa chỉ ảo (virtual address)**. Hệ điều hành và phần cứng quản lý ánh xạ từ không gian địa chỉ ảo sang các trang vật lý có thể sử dụng.

**TLB (Translation Lookaside Buffer)** giữ cache các thông tin dịch địa chỉ ảo → vật lý. Nó **không phải cache dữ liệu ứng dụng**, dù tác động tới hiệu năng truy cập nhớ.

```mermaid
flowchart LR
    V["Địa chỉ ảo do chương trình sử dụng"] --> T["Dịch địa chỉ<br/>TLB / bảng trang"]
    T --> P["Địa chỉ vật lý<br/>hoặc thông tin ánh xạ"]
    P --> C["Hệ thống cache dữ liệu"]
    C --> M["RAM khi cần"]
```

Sơ đồ chỉ minh họa phụ thuộc logic; thứ tự xử lý vật lý có thể chồng lấp, và cách dùng địa chỉ ảo/vật lý trong các tầng cache khác nhau theo CPU.

Khi truy cập trải rộng qua nhiều trang, **TLB miss** và page-table walk có thể tạo thêm công việc. Trang có kích thước cơ bản khác nhau theo hệ điều hành/kiến trúc; các cơ chế trang lớn (*huge pages/large pages*) đôi khi giảm chi phí dịch địa chỉ, nhưng cũng có đánh đổi bộ nhớ, phân mảnh và cấu hình vận hành.

### 5.3. Page fault không đồng nghĩa cache miss

- **Cache miss:** một cache dữ liệu không có line đang cần; có thể lấy từ cache khác hoặc RAM.
- **TLB miss:** thiếu bản dịch địa chỉ trong TLB; cần tra cứu thông tin dịch địa chỉ.
- **Page fault:** cơ chế quản lý bộ nhớ ảo cần hệ điều hành xử lý tình huống liên quan đến trang; có page fault nhỏ và các trường hợp tốn I/O tùy hệ thống.

Đừng xem mọi lần cache miss là đọc SSD. Phần lớn dữ liệu RAM được cache CPU đưa lên mà không liên quan tới ổ đĩa.

### 5.4. Stack và heap không phải hai cấp của cache

Trong lập trình, **stack** thường gắn với lưu trữ khung lời gọi và các giá trị cục bộ theo cơ chế runtime; **heap** dùng cho đối tượng có vòng đời linh hoạt. Nhưng stack và heap đều là **vùng bộ nhớ được ánh xạ** và đều có thể được đưa vào các cache phần cứng.

Không nên nói “stack nhanh vì nằm trong L1, heap chậm vì nằm trong DRAM” như một quy luật. Sự khác nhau quan trọng hơn thường là **vòng đời, cách cấp phát, tính liên tục, aliasing, số lần truy cập và khả năng tối ưu compiler**.

## 6. Tính cục bộ: cách tận dụng cache tốt hơn

**Locality** mô tả khả năng dữ liệu đang dùng có liên quan tới dữ liệu sẽ dùng ngay sau đó.

### 6.1. Spatial locality: gần nhau trong không gian địa chỉ

Một vòng lặp đọc liên tiếp:

```typescript
function sumSequential(values: Float64Array): number {
  let sum = 0;
  for (let i = 0; i < values.length; i++) {
    sum += values[i];
  }
  return sum;
}
```

có mẫu truy cập tuần tự dễ dự đoán. Nếu dữ liệu đủ lớn để phần lớn nằm ngoài cache, đọc liên tiếp thường tận dụng cache line tốt hơn kiểu nhảy tới các vị trí xa nhau.

Đối lập với nó:

```typescript
function sumWithStride(
  values: Float64Array,
  stride: number
): number {
  if (!Number.isSafeInteger(stride) || stride <= 0) {
    throw new Error("stride phải là số nguyên dương");
  }

  let sum = 0;
  for (let i = 0; i < values.length; i += stride) {
    sum += values[i];
  }
  return sum;
}
```

Nếu `stride = 8` với `Float64Array`, các lần đọc cách nhau **64 byte**. Trong mô hình cache line 64 byte, mỗi lần có thể chạm một cache line khác. Tuy nhiên **hai hàm trên không tính cùng tổng khi stride > 1**; đây là minh họa về mẫu truy cập, không phải phép so sánh thuật toán có cùng kết quả.

Muốn benchmark công bằng cùng một tập số, cần thay đổi thứ tự truy cập nhưng vẫn duyệt **đầy đủ cùng các chỉ số** và giữ tính đúng/precision phù hợp.

### 6.2. Temporal locality: dùng lại dữ liệu trong thời gian ngắn

Ví dụ một bộ lọc phải áp dụng 10 quy tắc lên cùng 100 phần tử. Nếu duyệt 100 phần tử và áp dụng nhiều quy tắc khi dữ liệu còn nóng, đôi khi ít phải tải lại hơn so với mỗi quy tắc quét một tập dữ liệu lớn từ đầu.

Nhưng không được tùy ý đảo thứ tự nếu quy tắc có phụ thuộc hoặc gây tác động phụ. Tối ưu locality chỉ hợp lệ khi **kết quả nghiệp vụ được bảo toàn**.

### 6.3. Working set: tập dữ liệu đang hoạt động

**Working set** là phần dữ liệu chương trình đang sử dụng trong một khoảng xử lý. Nếu working set phù hợp với cache gần, nhiều lần truy cập có thể nhanh; nếu lớn hơn đáng kể, cache phải liên tục đưa dữ liệu vào/ra.

Một cách tổ chức hữu ích là xử lý **theo chunk/batch**, sao cho dữ liệu cho mỗi bước có thể tái sử dụng trước khi chuyển sang chunk tiếp theo. Kích thước chunk tốt nhất phụ thuộc số trường, số luồng, cache topology và bộ nhớ tạm; không có con số chuẩn cho mọi chương trình.

### 6.4. Pointer chasing: lần theo tham chiếu

Một danh sách liên kết điển hình:

```text
Node A ---> Node B ---> Node C ---> Node D
   |           |           |
  ở X         ở Y         ở Z   (không bảo đảm kề nhau)
```

Muốn biết địa chỉ Node B phải đọc Node A; muốn biết Node C phải đọc Node B. Các load **phụ thuộc tuần tự** và node có thể nằm rải rác. CPU có thể khó tiền nạp hiệu quả như khi duyệt mảng liên tục.

Đây là lý do một `Array` có thể duyệt nhanh hơn linked list dù cả hai cùng \(O(N)\). Tuy vậy, nếu bài toán phải chèn/xóa thường xuyên tại node có handle sẵn, danh sách vẫn có thể phù hợp. Phải đo **toàn bộ chuỗi thao tác**, không chỉ một phép duyệt.

## 7. Đọc đúng trường cần thiết: AoS, SoA và hot/cold data

Một thiết kế có cấu trúc theo bản ghi (**Array of Structures – AoS**) thuận tiện cho thao tác trên từng thực thể. Bố cục theo thuộc tính (**Structure of Arrays – SoA**) thuận tiện khi quét một vài trường trên rất nhiều thực thể.

### 7.1. AoS trong một mô hình hạt

```typescript
type Particle = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

const particles: ReadonlyArray<Particle> = [
  { x: 1, y: 2, vx: 0.1, vy: 0.2 },
  { x: 3, y: 4, vx: 0.3, vy: 0.4 }
];
```

Ta có thể đọc `particle.x`, `particle.vx` trên một record dễ hiểu. Nhưng với `ReadonlyArray<Particle>` trong TypeScript/JavaScript, các phần tử là **object do runtime quản lý**, không có bảo đảm bố cục vật lý là chuỗi các struct C 16 byte liên tục.

### 7.2. SoA với typed array

```typescript
type ParticleColumns = Readonly<{
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

const columns: ParticleColumns = {
  x: new Float64Array([1, 3]),
  y: new Float64Array([2, 4]),
  vx: new Float64Array([0.1, 0.3]),
  vy: new Float64Array([0.2, 0.4])
};
```

`Float64Array` dùng 8 byte cho mỗi giá trị số. Mỗi cột có vùng lưu trữ phần tử liên tục theo hợp đồng typed array; CPU có thể duyệt hai cột `x` và `vx` mà không cần nạp các giá trị `y`, `vy` vào cùng đường truy cập của ứng dụng.

Đây là lợi thế **khi phép xử lý chỉ cần ít thuộc tính**. Nếu thường xuyên cần tất cả thuộc tính của một particle, AoS hoặc một bố cục nhóm/chunk có thể tốt hơn. Dữ liệu SoA còn phải bảo đảm **mọi cột có cùng số phần tử và cùng quy ước index**.

### 7.3. Phép tính ước lượng kích thước

Với \(N = 1.000.000\) particle và bốn trường `x`, `y`, `vx`, `vy`:

- Nếu mỗi trường dùng **float32, 4 byte**, tổng payload số là \(1.000.000\times4\times4=16.000.000\) byte, khoảng **16 MB theo hệ thập phân**.
- Nếu mỗi trường dùng **float64, 8 byte**, tổng payload số là \(1.000.000\times4\times8=32.000.000\) byte, khoảng **32 MB theo hệ thập phân**.
- Nếu dùng một triệu object JavaScript, ngoài payload số có thể có overhead object, con trỏ/tham chiếu, quản lý heap và bố cục do engine quyết định; không thể giả định kích thước chỉ bằng 16 hoặc 32 MB.

Dùng `Float32Array` giúp giảm số byte so với `Float64Array`, nhưng cũng thay đổi **độ chính xác và phép làm tròn**. Không thể xem hai cách biểu diễn luôn cho kết quả số học giống hệt.

### 7.4. Tách dữ liệu nóng và dữ liệu lạnh

Giả sử một bản ghi entity có:

- `x`, `vx` được dùng mỗi frame.
- `displayName`, `description`, `imageUrl` chỉ dùng khi mở UI.
- `auditTrail` chỉ được xem khi tra cứu lịch sử.

Để các trường ít dùng đi cùng đường quét hàng triệu thực thể có thể làm tăng dữ liệu không cần thiết. Một cách tổ chức là giữ **hot data** cho vòng lặp tính toán và **cold data** trong cấu trúc riêng, tra bằng ID khi cần.

```text
Hot:
entityId[] | x[] | vx[]

Cold:
Map<entityId, { displayName, description, imageUrl }>
```

Như vậy, phép tính chỉ đọc dữ liệu cần thiết. Nhưng bạn phải đảm bảo **ID khớp, vòng đời entity được quản lý và thao tác xóa không để tham chiếu mồ côi**. Tách cột không tự tạo toàn vẹn dữ liệu.

## 8. Thực hành TypeScript: cập nhật mảng số có hợp đồng rõ

Đây là một ví dụ về phép biến đổi lặp, với hai cách công bố kết quả: **cập nhật tại chỗ trong vùng sở hữu riêng** và **tạo snapshot đầu ra mới**.

### 8.1. Biểu diễn dữ liệu và kiểm tra hợp đồng

```typescript
type ParticleFrame = Readonly<{
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

function validateFrame(frame: ParticleFrame, dt: number): void {
  const count = frame.x.length;

  if (
    frame.y.length !== count ||
    frame.vx.length !== count ||
    frame.vy.length !== count
  ) {
    throw new Error("Các cột particle phải có cùng chiều dài");
  }

  if (!Number.isFinite(dt) || dt < 0) {
    throw new Error("dt phải hữu hạn và không âm");
  }
}
```

**Giả định:** các cột đã chứa số hữu hạn thuộc miền tính toán hợp lệ. Nếu nhận dữ liệu thô từ network/file, cần kiểm tra các giá trị ở biên trước khi tính. `Readonly` trên wrapper **không ngăn** việc viết phần tử của `Float64Array`.

### 8.2. Cập nhật tại chỗ khi có quyền sở hữu độc quyền

```typescript
function advanceOwnedFrame(
  frame: ParticleFrame,
  dt: number
): void {
  validateFrame(frame, dt);

  for (let i = 0; i < frame.x.length; i++) {
    frame.x[i] += frame.vx[i] * dt;
    frame.y[i] += frame.vy[i] * dt;
  }
}

const owned: ParticleFrame = {
  x: new Float64Array([1, 3]),
  y: new Float64Array([2, 4]),
  vx: new Float64Array([0.1, 0.3]),
  vy: new Float64Array([0.2, 0.4])
};

advanceOwnedFrame(owned, 10);
console.log(Array.from(owned.x)); // [2, 6]
console.log(Array.from(owned.y)); // [4, 8]
```

Hàm này **có tác động phụ lên các buffer**; nó chỉ phù hợp nếu vùng nhớ có quyền sở hữu rõ và không có reader nào kỳ vọng các buffer vẫn bất biến.

Trong thực tế, các phép toán dấu phẩy động có sai số biểu diễn. Ví dụ trên chọn các số đơn giản để dễ đọc, nhưng khi kiểm thử khoa học có thể cần so sánh bằng sai số chấp nhận được, không chỉ dùng so sánh bằng tuyệt đối.

### 8.3. Tạo một kết quả mới, giữ snapshot đầu vào

```typescript
function advanceImmutableFrame(
  frame: ParticleFrame,
  dt: number
): ParticleFrame {
  validateFrame(frame, dt);

  const nextX = new Float64Array(frame.x.length);
  const nextY = new Float64Array(frame.y.length);

  for (let i = 0; i < frame.x.length; i++) {
    nextX[i] = frame.x[i] + frame.vx[i] * dt;
    nextY[i] = frame.y[i] + frame.vy[i] * dt;
  }

  return {
    x: nextX,
    y: nextY,
    vx: frame.vx,
    vy: frame.vy
  };
}
```

Hàm này tạo hai buffer vị trí mới, **không ghi vào `frame.x` hoặc `frame.y`**. Các buffer vận tốc được **chia sẻ** giữa hai frame. Tính bất biến của snapshot phụ thuộc vào việc không có ai ghi vào những buffer chia sẻ đó.

Nếu môi trường có nhiều reader giữ frame cũ, một lựa chọn là double buffering hoặc reference/ownership protocol. **Không được tái sử dụng buffer cũ để ghi** khi reader vẫn còn cần nội dung trước đó.

### 8.4. Tại sao hai cách có thể khác về hiệu năng?

- **In-place:** không cấp phát hai mảng vị trí mới; giảm allocation nhưng có mutation.
- **Tạo snapshot:** dễ có dữ liệu trước/sau độc lập, đổi lại cần cấp phát và ghi vùng mới.
- Cả hai cùng duyệt dữ liệu theo index và đọc các cột liên tục.
- Băng thông đọc/ghi, cache behavior, GC và yêu cầu giữ phiên bản cũ có thể quyết định cách phù hợp.

Đừng tự động chọn mutation chỉ vì nhanh, hoặc copy-on-write chỉ vì “an toàn”. Với dữ liệu tài chính, quyền truy cập hoặc hệ thống song song, **ngữ nghĩa phiên bản và quyền sở hữu** có thể quan trọng hơn vài phần trăm throughput.

## 9. Thứ tự duyệt ma trận: cùng Big-O, mẫu truy cập khác

Với một ma trận đã làm phẳng thành mảng một chiều theo **row-major order**:

\[
\operatorname{offset}(r,c)=r\times C+c
\]

Trong đó \(C\) là số cột, \(r\) là dòng và \(c\) là cột. Các phần tử cùng dòng nằm cạnh nhau; các phần tử cùng cột cách nhau \(C\) vị trí.

### 9.1. Duyệt theo dòng

```typescript
function sumRowMajor(
  data: Float64Array,
  rows: number,
  cols: number
): number {
  if (
    !Number.isSafeInteger(rows) ||
    !Number.isSafeInteger(cols) ||
    rows < 0 ||
    cols < 0 ||
    rows * cols !== data.length
  ) {
    throw new Error("Kích thước ma trận không hợp lệ");
  }

  let sum = 0;
  for (let r = 0; r < rows; r++) {
    const base = r * cols;
    for (let c = 0; c < cols; c++) {
      sum += data[base + c];
    }
  }

  return sum;
}
```

Các vị trí được đọc: `0, 1, 2, ..., C-1, C, ...`. Đây là cách duyệt **tuần tự theo địa chỉ**, thường phù hợp với spatial locality.

### 9.2. Duyệt theo cột

```typescript
function sumColumnFirst(
  data: Float64Array,
  rows: number,
  cols: number
): number {
  if (
    !Number.isSafeInteger(rows) ||
    !Number.isSafeInteger(cols) ||
    rows < 0 ||
    cols < 0 ||
    rows * cols !== data.length
  ) {
    throw new Error("Kích thước ma trận không hợp lệ");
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

Hai cách đều đọc đủ các phần tử trong một lần duyệt, nhưng cách thứ hai có các bước nhảy `cols` giá trị. Nếu `cols` lớn và dữ liệu không còn sẵn trong cache, việc dùng cache line có thể kém hơn.

**Không giả định hai tổng số thực luôn bằng nhau đến bit cuối.** Phép cộng floating-point không kết hợp tuyệt đối: thay đổi thứ tự cộng có thể tạo sai khác làm tròn. Nếu nghiệp vụ cần tính xác định hoặc chính xác (ví dụ tiền), phải chọn biểu diễn/thuật toán tổng hợp thích hợp trước khi đổi thứ tự.

### 9.3. Ví dụ kiểm tra

```typescript
const matrix = new Float64Array([
  1, 2, 3,
  4, 5, 6
]);

console.log(sumRowMajor(matrix, 2, 3));    // 21
console.log(sumColumnFirst(matrix, 2, 3)); // 21
```

Kết quả trùng nhau với dữ liệu nhỏ này. Với ma trận lớn, cần benchmark cả **thời gian và tính đúng số học**, không chỉ một đầu ra.

## 10. Cache line và phép tính định lượng

Giả sử CPU có cache line **64 byte** và một bộ số sử dụng `Float64Array` (**8 byte/phần tử**). Một cache line có thể chứa:

\[
64/8=8\ \text{phần tử float64}
\]

Nếu chương trình dùng tất cả tám phần tử theo thứ tự, về mặt ý tưởng nó tận dụng phần lớn dữ liệu vừa được mang vào. Nếu chương trình chỉ dùng một phần tử rồi nhảy sang một cache line khác, nhiều byte được đưa lên có thể không dùng đến trước khi line bị đẩy ra.

### 10.1. Ví dụ đi qua mỗi 64 byte

```text
Cache line 0: [a0][a1][a2][a3][a4][a5][a6][a7]
Cache line 1: [b0][b1][b2][b3][b4][b5][b6][b7]
Cache line 2: [c0][c1][c2][c3][c4][c5][c6][c7]

Truy cập tuần tự:
a0 a1 a2 ... a7 b0 b1 ... b7 c0 ...

Truy cập stride 8 phần tử float64:
a0 b0 c0 ...
```

Với stride 8, ta **có thể chỉ sử dụng 8/64 byte = 12,5%** payload của mỗi line được tải trong lần quét, nếu các line thực sự được nạp mới và những phần tử khác không được dùng. Đây là **ước lượng về tận dụng cache line trong mô hình**, không phải tỷ lệ cache miss đo được. Hardware prefetch, cache state và các luồng truy cập khác có thể thay đổi kết quả.

### 10.2. Ví dụ tính lưu lượng tối thiểu theo thao tác logic

Một triệu phần tử với hai cột `x` và `vx` dạng float32, mỗi cột \(4\) MB thập phân. Một bước tính:

```text
x[i] = x[i] + vx[i] * dt
```

Nếu xét **lượng dữ liệu ở mức phần tử**:

- Đọc `x`: khoảng 4 MB.
- Đọc `vx`: khoảng 4 MB.
- Ghi `x`: khoảng 4 MB.

Tổng là **khoảng 12 MB thao tác dữ liệu logic** cho một lượt, không kể metadata và các trường khác. Lưu lượng thực giữa cache và DRAM có thể **ít hoặc nhiều hơn** mô hình này tùy dữ liệu còn ở cache, write-allocate, dirty eviction và tối ưu phần cứng.

Nếu ta giả định đường đọc/ghi vào DRAM bị giới hạn ở mức **40 GB/s** và toàn bộ 12 MB đều thực sự đi qua đường đó, một **cận dưới lý tưởng** cho phần truyền là:

\[
12\times10^6/(40\times10^9)
=0{,}0003\ \text{giây}
=0{,}3\ \text{ms}
\]

Đây **không phải dự đoán runtime hay benchmark**. Nó bỏ qua latency, tính toán, truy cập nhiều tầng cache, giao thức ghi, contention, phân bố request và khả năng đạt băng thông đỉnh. Mục đích là chỉ ra **băng thông đặt ra giới hạn** khi khối lượng dữ liệu cần truyền lớn.

## 11. Arithmetic intensity và trực giác Roofline

**Arithmetic intensity** mô tả lượng phép tính thực hiện trên một byte dữ liệu cần chuyển giữa một tầng bộ nhớ đang xét và bộ xử lý:

\[
I = \frac{\text{số phép toán}}{\text{số byte dữ liệu truyền}}
\]

Trong một mô hình đơn giản, hiệu năng có thể bị giới hạn bởi:

\[
P \le \min(P_{\text{compute}},\ B_{\text{memory}}\times I)
\]

Trong đó \(P_{\text{compute}}\) là khả năng tính toán đỉnh, \(B_{\text{memory}}\) là băng thông có thể sử dụng và \(I\) là arithmetic intensity theo cùng định nghĩa đơn vị. Đây là **trực giác của mô hình Roofline**, không phải công thức dự đoán chính xác mọi ngôn ngữ, CPU và ứng dụng.

### 11.1. Khi nào memory-bound?

Một vòng lặp chỉ thực hiện một phép cộng cho mỗi giá trị mới đọc từ DRAM thường có **ít phép tính trên mỗi byte**, dễ bị giới hạn bởi tốc độ mang dữ liệu tới CPU. Nỗ lực tối ưu câu lệnh cộng có thể không tạo ra khác biệt lớn.

Ngược lại, một phép nhân ma trận được tổ chức để tái sử dụng khối dữ liệu nhiều lần có thể thực hiện nhiều phép toán trên cùng byte đã nạp, tăng arithmetic intensity. Khi đó vectorization và năng lực tính toán có thể trở nên quan trọng hơn.

### 11.2. Khi nào latency-bound?

Một chuỗi xử lý phải lấy node kế tiếp từ con trỏ trong node hiện tại có **phụ thuộc dữ liệu**: không thể biết địa chỉ tiếp theo trước khi đọc xong node hiện tại. Dù tổng số byte thấp, nhiều cache miss nối tiếp có thể khiến chương trình **chờ latency**.

Vì vậy có ít nhất ba câu hỏi khác nhau:

1. **Compute-bound?** CPU bận thực hiện phép tính cần thiết.
2. **Bandwidth-bound?** CPU cần quá nhiều byte trong một giây.
3. **Latency-bound?** CPU không thể phát đủ yêu cầu bộ nhớ độc lập để che giấu thời gian chờ.

Trong ứng dụng web, còn có **database-bound, network-bound, lock-bound** và nhiều loại bottleneck khác. Không nên suy ra “CPU cache là vấn đề” chỉ từ tổng latency request cao.

## 12. Prefetch, nhảy bước và truy cập ngẫu nhiên

**Hardware prefetcher** cố dự đoán địa chỉ sắp được đọc và mang dữ liệu tới cache trước khi lệnh thực sự cần. Những vòng lặp tuần tự hoặc có mẫu stride ổn định thường thuận lợi hơn đường truy cập khó dự đoán.

Tuy nhiên:

- Prefetcher không bảo đảm phát hiện mọi mẫu.
- Prefetch quá mức cũng có thể tốn băng thông hoặc làm thay đổi cache state.
- Một phép truy cập ngẫu nhiên vào working set nhỏ vẫn có thể hit cache tốt.
- Một vòng lặp tuần tự trên dữ liệu cực lớn có thể vẫn chịu giới hạn băng thông.

### 12.1. Đọc ngẫu nhiên qua index

```typescript
function sumByIndex(
  values: Float64Array,
  indices: Uint32Array
): number {
  let sum = 0;

  for (let i = 0; i < indices.length; i++) {
    const index = indices[i];
    if (index >= values.length) {
      throw new RangeError("Index vượt độ dài dữ liệu");
    }
    sum += values[index];
  }

  return sum;
}
```

Ở đây `indices` có thể chứa các vị trí không theo thứ tự, tạo mẫu **gather**. Hàm không sai; nhiều ứng dụng cần nó để xử lý chỉ mục, graph hoặc liên kết. Nhưng nếu một algorithm có thể duyệt tuần tự mà không đổi ý nghĩa, nên kiểm tra xem nó có giảm những cache miss phụ thuộc hay không.

### 12.2. Tối ưu phải giữ đúng thứ tự khi thứ tự có ý nghĩa

Không nên tự sắp xếp `indices` trước khi xử lý nếu:

- Kết quả phụ thuộc thứ tự cập nhật.
- Phép toán số thực có yêu cầu bitwise reproducibility.
- Có quy tắc như “first match wins”.
- Có tác động tới trạng thái bên ngoài hoặc những phép cộng không giao hoán.

Một chiến lược có thể là sắp xếp theo khóa **chỉ khi** phép toán được chứng minh độc lập/giao hoán theo hợp đồng; hoặc xử lý riêng đường đọc và đường công bố kết quả.

## 13. Đồng thời: cache coherence, false sharing và NUMA

Khi nhiều lõi cùng xử lý dữ liệu, mỗi lõi có thể có cache riêng. Phần cứng cần một cơ chế **cache coherence** để duy trì những bảo đảm nhất quán ở mức bộ nhớ theo mô hình của hệ thống.

### 13.1. Cache coherence không đồng nghĩa data race đã được giải quyết

Nếu hai luồng cùng sửa một biến mà không có đồng bộ cần thiết, chương trình có thể xảy ra **data race** hoặc kết quả không xác định theo mô hình ngôn ngữ. Coherence giúp phần cứng phối hợp dữ liệu trong cache, nhưng **không biến một phép đọc–sửa–ghi nhiều bước thành giao dịch nguyên tử**.

Ví dụ tăng bộ đếm có thể gồm:

```text
read counter
add 1
write counter
```

Hai luồng cùng tăng có thể đọc cùng giá trị rồi ghi đè kết quả của nhau nếu không dùng atomic, lock hoặc cơ chế sở hữu dữ liệu phù hợp.

### 13.2. False sharing: khác biến nhưng chung cache line

**False sharing** xảy ra khi những lõi khác nhau liên tục ghi các biến **khác nhau về logic nhưng cùng nằm trên một cache line**. Việc chuyển quyền sở hữu/coherence của line có thể tạo traffic và làm giảm hiệu năng, dù các luồng không cố ghi cùng một biến.

```text
Một cache line (mô hình 64 byte):
| counter A | counter B | ... padding ... |

Core 0 chỉ ghi counter A
Core 1 chỉ ghi counter B
        -> vẫn có thể tranh chấp cache line vật lý
```

Cách khắc phục có thể là:

- Chia dữ liệu theo **chunk**, mỗi worker sở hữu một vùng.
- Dùng **local counters** rồi tổng hợp sau.
- Căn chỉnh hoặc padding các vùng ghi nóng nếu đo được false sharing.
- Tránh để nhiều worker ghi xen kẽ các vị trí gần nhau khi có thể phân vùng.

**Padding không miễn phí**: nó tăng sử dụng bộ nhớ và có thể giảm locality của phép đọc. Chỉ áp dụng khi đã xác nhận false sharing là vấn đề. Trên JS/TypeScript, bố cục object thường do runtime quyết định; không tự giả định có thể kiểm soát alignment chỉ bằng thứ tự thuộc tính.

### 13.3. NUMA: bộ nhớ gần và xa giữa các miền phần cứng

Trên một số máy nhiều socket hoặc nhiều miền CPU/memory, thời gian truy cập RAM còn tùy **NUMA (Non-Uniform Memory Access)**: lõi đang chạy có thể đọc một vùng RAM “gần” hoặc “xa” về đường liên kết.

Điều này ảnh hưởng đặc biệt đến:

- Workload lớn vượt cache.
- Nhiều worker đọc/ghi vùng nhớ lớn.
- Phân bổ dữ liệu ở một NUMA node nhưng thực thi trên node khác.
- Băng thông tổng khi nhiều socket cùng hoạt động.

Nhưng **không nên bắt đầu tối ưu bằng pin thread hoặc NUMA affinity** cho một service nhỏ. Đây là mức tinh chỉnh sau khi đã thấy bottleneck và hiểu topology máy. Hệ điều hành, scheduler và runtime có thể đã cung cấp chính sách mặc định đủ tốt.

## 14. JavaScript/JVM và lớp trừu tượng của runtime

Ví dụ trong bài dùng TypeScript, nhưng **máy thực thi TypeScript là JavaScript runtime** (hoặc môi trường chuyển mã phù hợp). Chuyển từ ngôn ngữ bậc cao xuống lệnh máy đi qua nhiều lớp tối ưu và quản lý bộ nhớ.

### 14.1. Điều không nên giả định khi nhìn code

- `const value = 5` không có nghĩa value chắc chắn nằm trong một thanh ghi.
- `Array<number>` không đảm bảo layout vật lý giống `double[]` trong C.
- Một `Map` không đồng nghĩa đúng một kiểu hash table cụ thể do ta tự chọn.
- `Readonly<T>` không đóng băng object hoặc buffer ở runtime.
- `Object.freeze` mặc định chỉ đóng băng object được gọi ở cấp đó, không tự làm bất biến mọi object con.
- Một hàm thuần trong mã nguồn không đảm bảo tự động được inline hoặc vectorize.
- Một object Java có thể di chuyển trong heap do garbage collector; mô hình bộ nhớ của JVM cũng khác với C/C++ và JavaScript.

### 14.2. Allocation, GC và cache

Tạo nhiều object tạm trong một vòng lặp có thể khiến runtime cần:

1. Cấp phát object.
2. Quản lý metadata và tham chiếu.
3. Đọc object rải rác qua các tầng cache.
4. Thu hồi khi object không còn sống, có thể tạo GC work/pause tùy runtime.

Không phải mọi cấp phát object đều đắt và không phải mọi lần GC đều gây pause lớn. Runtime hiện đại có nhiều tối ưu như escape analysis, scalar replacement, generational GC hoặc compacting GC tùy nền tảng. Cần dùng profiler phù hợp để xác định **allocation rate, retained size, heap và GC impact** trên đường xử lý.

### 14.3. Typed array giúp điều gì?

`Float64Array`, `Float32Array`, `Int32Array` và những loại typed array khác có **kiểu phần tử và byte width cố định**, lưu dữ liệu số trong vùng buffer có định dạng rõ. Chúng hữu ích khi:

- Giao tiếp với API nhị phân hoặc GPU.
- Cần quét số lượng lớn theo thứ tự.
- Muốn kiểm soát lượng payload số.
- Muốn tránh tạo một object riêng cho từng giá trị số.

Tuy nhiên typed array không tự giải quyết:

- Tính đúng miền số/đơn vị tiền.
- Concurrent ownership hoặc data race khi dùng shared buffer.
- Cache locality nếu index nhảy ngẫu nhiên.
- Băng thông nếu workload đòi đọc hàng trăm gigabyte mỗi giây.
- Chênh lệch giữa benchmark micro và latency người dùng.

## 15. Liên hệ với ECS, batch và SIMD

Các kỹ thuật trong Data-Oriented Design trở nên có ý nghĩa khi hiểu đường đi dữ liệu qua CPU và bộ nhớ.

### 15.1. ECS và archetype/chunk

Trong **Entity–Component–System (ECS)**:

- Entity thường được nhận diện bằng ID/handle.
- Component chứa dữ liệu, ví dụ `Position` và `Velocity`.
- System chạy qua nhóm entity có các component cần thiết.

Một system cập nhật vị trí cần **Position + Velocity**, không nhất thiết cần `Inventory`, `DisplayName` hay `AudioState`. Nếu dữ liệu được nhóm theo archetype/chunk phù hợp, vòng lặp có thể truy cập những cột liên quan trong vùng tương đối liên tục.

**ECS không mặc định nhanh**: chi phí phân nhóm, chuyển archetype, truy cập component ngẫu nhiên, quản lý entity handle và thay đổi cấu trúc đều ảnh hưởng hiệu năng. Nếu hệ thống chỉ xử lý vài đơn hàng CRUD, ECS thường tạo thêm phức tạp không cần thiết.

### 15.2. Batch processing và reuse

Batch có thể:

- Dùng lại một catalog snapshot cho nhiều dòng dữ liệu.
- Hạn chế số lời gọi I/O so với thực hiện từng phần tử.
- Tạo một vùng dữ liệu liên tục để xử lý.
- Giảm chi phí điều phối mỗi phần tử.
- Làm lộ các cơ hội vectorization và prefetch.

Nhưng batch lớn có thể tăng **queue wait**, **peak memory**, latency của công việc đầu tiên và phạm vi lỗi/retry. Với API tương tác, một batch nhỏ vừa đủ thường hợp lý hơn gom vô hạn để đạt throughput cực đại.

### 15.3. SIMD cần điều kiện phù hợp

Giả sử cần nhân mỗi phần tử của một cột vận tốc với `dt`. Về ý tưởng, SIMD có thể thực hiện nhiều phép nhân trên một lệnh vector nếu phần cứng/compiler hỗ trợ.

Rào cản thường gặp:

- Dữ liệu không nằm liên tục hoặc cần nhiều gather ngẫu nhiên.
- Phép tính có nhánh phức tạp khác nhau trên mỗi phần tử.
- Có phụ thuộc dữ liệu giữa các vòng lặp.
- Kiểu số/precision không phù hợp.
- Chi phí chuyển đổi bố cục lớn hơn lợi ích vector hóa.
- Compiler hoặc runtime không chọn đường vector phù hợp.

**SIMD tăng năng lực xử lý dữ liệu đã sẵn sàng**, không thay thế tối ưu algorithm, locality hay bandwidth. Muốn kết luận có vectorization, cần nhìn benchmark/profiler/đường mã được sinh phù hợp với môi trường.

### 15.4. Copy-on-write và dữ liệu nóng

Nếu mỗi frame của mô phỏng phải tạo bản sao toàn bộ vị trí trước khi sửa một phần nhỏ, lượng copy và allocation có thể là bottleneck. Có thể cân nhắc:

- Mutable buffer **thuộc sở hữu một worker** trong giai đoạn tính toán.
- **Double buffering** để giữ snapshot trước/sau.
- Copy-on-write theo **chunk**, thay vì copy toàn bộ mảng.
- Structural sharing nếu dữ liệu thiên về truy cập entity/cấu trúc bền vững.

Nhưng nếu reader vẫn giữ buffer cũ, **không được tái sử dụng buffer đó để ghi** cho tới khi vòng đời/ownership đã cho phép. Đổi hiệu năng lấy aliasing sai có thể làm hệ thống không xác định.

## 16. Đo lường: chứng minh giả thuyết thay vì tối ưu theo trực giác

Một mô hình phần cứng hữu ích khi dẫn tới câu hỏi có thể đo.

### 16.1. Thứ tự chẩn đoán

1. **Xác định workload:** \(N\), tần suất đọc/ghi, kiểu dữ liệu, mức đồng thời và kích thước working set.
2. **Đo latency đầu cuối:** với API, xem time breakdown để biết CPU có thật là nút thắt không.
3. **Profiling CPU:** các hàm nào dùng nhiều thời gian; có memory stalls, branch misses hay không?
4. **Profiling bộ nhớ:** allocation rate, heap/RSS, object sống lâu, GC pause và bộ nhớ tạm.
5. **Xác định mẫu truy cập:** sequential, strided, random, pointer chasing hay quét nhiều cột không dùng?
6. **Đưa ra một giả thuyết:** ví dụ “đổi một object array thành hai typed array sẽ giảm bytes đọc và số object trong vòng tính”.
7. **Tạo một biến thể nhỏ:** giữ nguyên đầu ra, thử với cùng dữ liệu.
8. **Đo lại:** throughput, latency, memory và tính đúng.
9. **Chọn theo mục tiêu thật:** không hy sinh độ chính xác, quyền truy cập hoặc tính nhất quán cho một benchmark nhỏ.

### 16.2. Cần quan sát những chỉ số nào?

| Dấu hiệu | Chỉ số cần xem | Giả thuyết có thể kiểm tra |
|---|---|---|
| CPU bận nhiều nhưng IPC thấp | CPU cycles, instructions, IPC, stall counters | Có thể chờ dữ liệu hoặc nhánh |
| Duyệt object graph chậm | Cache miss, memory stall, allocation | Pointer chasing/working set lớn |
| Duyệt mảng lớn chậm | Memory bandwidth, cache misses, throughput | Giới hạn băng thông hoặc layout |
| Mỗi lần batch lớn làm latency tăng | p95/p99, queue wait, peak RAM | Batch size quá lớn hoặc backlog |
| Nhiều object ngắn hạn | Allocation rate, GC, heap | Tạo mảng/object tạm không cần thiết |
| Nhiều worker ghi rất chậm | Coherence traffic, cache-line contention | False sharing hoặc tranh chấp lock |
| Tăng data size đột ngột chậm | Working set, LLC misses, TLB behavior | Vượt cache/TLB coverage |
| API chậm nhưng CPU rảnh | Distributed tracing, DB/network latency | Không phải bottleneck cache CPU |

Không phải môi trường nào cũng cung cấp đầy đủ counter. Trình duyệt, máy ảo và container có thể hạn chế độ tin cậy/khả năng truy cập. Khi không có counter, dùng benchmark được kiểm soát và chỉ đưa ra kết luận **phù hợp với bằng chứng**.

### 16.3. Khung benchmark TypeScript minh họa

```typescript
type BenchResult = Readonly<{
  elapsedMs: number;
  checksum: number;
}>;

function benchmarkSum(
  values: Float64Array,
  repetitions: number
): BenchResult {
  if (!Number.isSafeInteger(repetitions) || repetitions <= 0) {
    throw new Error("repetitions phải là số nguyên dương");
  }

  let checksum = 0;
  const started = performance.now();

  for (let round = 0; round < repetitions; round++) {
    checksum += sumSequential(values);
  }

  const elapsedMs = performance.now() - started;

  return { elapsedMs, checksum };
}

// Minh họa cách gọi; không kèm số đo thực nghiệm.
const data = Float64Array.from(
  { length: 100_000 },
  (_, i) => i % 101
);

const measurement = benchmarkSum(data, 10);
console.log(measurement);
```

**Đây là khung thí nghiệm, không phải phép đo được thực hiện trong bài.** Nó chưa tự bảo đảm benchmark chuẩn vì JIT, garbage collection, tần số CPU, nhiệt độ, background tasks và compiler optimization có thể ảnh hưởng.

Để đo tốt hơn:

- Warm-up các đường mã trước khi ghi kết quả.
- Chạy nhiều lượt độc lập và báo phân bố/trung vị thay vì một giá trị duy nhất.
- Kiểm tra checksum và kết quả tính đúng giữa các phiên bản.
- Dùng dữ liệu đại diện, kể cả tập nhỏ nằm trong cache và tập lớn vượt cache.
- Thay đổi kích thước, stride, thứ tự truy cập và tỷ lệ đọc/ghi có kiểm soát.
- Khi so sánh, không để một cách làm có thêm bước chuẩn bị mà cách kia bị bỏ qua chi phí cần thiết cho use case.
- Trong trình duyệt, `performance.now()` và timer resolution có thể bị hạn chế; benchmark rất ngắn không ổn định.
- Không so thời gian của một chức năng bị database chặn với microbenchmark chỉ đo vòng lặp.

### 16.4. Một checklist benchmark công bằng

Giả sử muốn so sánh AoS và SoA trong mô phỏng:

| Hạng mục | Cần giữ giống nhau |
|---|---|
| Số phần tử | Cùng \(N\) và cùng phân bố dữ liệu |
| Phép toán | Cùng phép tính và quy tắc số học |
| Độ chính xác | So cùng Float64 hoặc nêu rõ Float32 khác hợp đồng |
| Bộ nhớ | Đo cả bộ nhớ dữ liệu và overhead chuyển đổi |
| Cách truy cập | Cùng thứ tự kết quả, không bỏ phần tử |
| Warm-up | Cùng chính sách warm-up cho JIT |
| Tải | Cùng số vòng lặp, mức đồng thời, môi trường |
| Kết quả | Kiểm tra correctness trước khi so tốc độ |
| Phân bố | Lặp đủ lần; xem biến thiên |
| Tác động toàn hệ thống | Đo latency API/frame và peak RAM, không chỉ thời gian một hàm |

Nếu SoA chỉ nhanh khi **bỏ qua chi phí chuyển đổi từ object vào cột**, nhưng use case thực luôn phải chuyển đổi ở mỗi request, benchmark như vậy chưa đủ để đưa ra quyết định.

## 17. Một kịch bản thiết kế tổng hợp

Giả sử hệ thống phân tích vị trí của một triệu đối tượng mô phỏng ở mỗi frame. Mỗi đối tượng có:

- `positionX`, `positionY`.
- `velocityX`, `velocityY`.
- `displayName` và `metadata` phục vụ UI, ít dùng trong vòng lặp.
- Yêu cầu cho phép một thành phần khác đọc snapshot vị trí frame trước.

### 17.1. Phiên bản dễ viết ban đầu

Dùng một mảng object và cập nhật bằng cách tạo mảng object mới ở mỗi frame:

```typescript
type Actor = Readonly<{
  id: string;
  x: number;
  y: number;
  vx: number;
  vy: number;
  displayName: string;
}>;

function stepActors(
  actors: ReadonlyArray<Actor>,
  dt: number
): ReadonlyArray<Actor> {
  return actors.map(actor => ({
    ...actor,
    x: actor.x + actor.vx * dt,
    y: actor.y + actor.vy * dt
  }));
}
```

Ưu điểm: rõ nghĩa, đơn giản, đầu vào không bị sửa theo hợp đồng. Hạn chế tiềm năng: tạo object và array mới nhiều lần; vòng tính đọc qua nhiều object và mang theo các trường không dùng.

**Không có lý do bắt buộc phải thay đổi** nếu workload nhỏ và profiler không chỉ ra bottleneck.

### 17.2. Giả thuyết tối ưu có cơ sở phần cứng

Nếu profiler cho thấy:

- Vòng tính chiếm phần lớn CPU của frame.
- Allocation và GC tăng theo số object.
- Memory stalls/cache misses cao khi quét object.
- Mỗi phép tính chỉ cần `x, y, vx, vy`.

Ta có thể thử:

1. Chuyển bốn trường số sang **typed array** tách cột.
2. Chuyển tên và metadata sang vùng lạnh tra bằng ID.
3. Duyệt theo index, không lần theo object pointer cho mỗi thành phần số.
4. Dùng double buffering hoặc snapshot riêng nếu reader cần frame trước.
5. Kiểm tra lại kết quả với cùng precision và cùng bước thời gian.
6. Benchmark cả quá trình chuyển đổi ban đầu, cập nhật frame, công bố snapshot và giải phóng buffer.

### 17.3. Các lỗi có thể xuất hiện khi tối ưu

- **Sai ID/index:** x của entity A nhưng vx của entity B.
- **Sai vòng đời:** entity bị xóa nhưng slot còn được dùng lại bởi handle cũ.
- **Sai precision:** chuyển Float64 sang Float32 làm thay đổi kết quả mô phỏng.
- **Sai snapshot:** reader cũ vẫn giữ buffer mà writer đã ghi đè.
- **Sai đồng thời:** hai worker cùng sửa một cột mà không có phân vùng/đồng bộ.
- **Sai ngữ nghĩa:** tự thay đổi thứ tự xử lý trong một thuật toán có phụ thuộc.

Data-oriented không có nghĩa bỏ qua hợp đồng. **Tách dữ liệu khỏi phép xử lý** giúp nhận biết rõ **ai được phép ghi vào vùng nào, khi nào và dưới điều kiện gì**.

### 17.4. Khi nào không nên tối ưu bằng SoA?

Nếu mục tiêu là một API lấy đơn hàng gồm năm dòng, nhưng 95% thời gian chờ nằm ở database, thay DTO bằng cột số và thêm ECS sẽ làm kiến trúc phức tạp hơn mà ít tác động tới end-to-end latency.

Một thay đổi như **index đúng query, giảm round-trip hoặc chỉ đọc trường cần thiết (projection)** có thể có tác động lớn hơn. Mô hình thanh ghi/cache là một công cụ phân tích, không phải yêu cầu mọi service phải được tổ chức như game engine.

## 18. Những hiểu lầm thường gặp

| Hiểu lầm | Điều cần hiểu đúng |
|---|---|
| “L1, L2, L3 là các ngăn mọi CPU đều giống nhau.” | Topology, kích thước, chia sẻ và chính sách cache phụ thuộc CPU. |
| “Một biến local chắc chắn nằm trong register.” | Compiler/JIT phân bổ; register pressure có thể gây spill. |
| “Một cache miss luôn đọc SSD.” | Cache miss thường được phục vụ từ cache khác hoặc RAM; page fault là chuyện khác. |
| “RAM chậm vì chỉ có latency; bandwidth không quan trọng.” | Duyệt stream lớn thường bị giới hạn bởi băng thông. |
| “O(N) giống nhau nên nhanh như nhau.” | Hằng số, cache lines, pointer chasing, allocation và runtime khác nhau. |
| “Mảng JS giống mảng struct C.” | Object/array layout do engine quyết định; typed array có cấu trúc số rõ hơn. |
| “SoA luôn nhanh hơn AoS.” | Phụ thuộc trường được truy cập, chuyển đổi, kích thước và compiler. |
| “Dùng SIMD sẽ bỏ được cache miss.” | SIMD không thay thế quá trình mang dữ liệu từ bộ nhớ. |
| “`Readonly` bảo đảm buffer không bị ghi.” | TypeScript không đóng băng `Float64Array` ở runtime. |
| “Đổi thứ tự vòng lặp không thể thay kết quả.” | Floating-point và tác động phụ có thể làm khác kết quả. |
| “Cache coherence giải quyết mọi data race.” | Coherence không thay thế atomic, lock hoặc mô hình ownership. |
| “Chèn padding chống false sharing luôn tốt.” | Padding tốn bộ nhớ; chỉ làm khi profiler chỉ ra lợi ích. |
| “Heap luôn nằm trong RAM và stack luôn nằm trong L1.” | Stack/heap là cách quản lý vùng nhớ, không phải cache level. |
| “Một benchmark chạy một lần đủ để chứng minh tối ưu.” | Cần kiểm soát môi trường, warm-up, lặp và kiểm tra correctness. |
| “Data-oriented bắt buộc phải dùng ECS hoặc SoA.” | DOP trước hết làm rõ hợp đồng dữ liệu và phép xử lý; kỹ thuật bố cục phải phù hợp workload. |

## 19. Bài tập tự luyện

### Bài 1 — đặt dữ liệu vào đúng tầng

Cho danh sách: thanh ghi CPU, L1 cache, L2 cache, L3/LLC, RAM, SSD.

**Yêu cầu:** giải thích vai trò từng tầng và nêu ít nhất hai ngoại lệ khiến sơ đồ phân tầng đơn giản không mô tả chính xác mọi CPU.

**Gợi ý:** L3 có thể không tồn tại hoặc không chia sẻ trên mọi lõi; cache có chính sách inclusive/exclusive khác nhau; dữ liệu còn có thể được lấy qua cache coherence hoặc ảnh hưởng TLB.

### Bài 2 — tính số phần tử một cache line

Giả định cache line 64 byte. Một dãy dùng kiểu float32 (4 byte) và một dãy dùng float64 (8 byte).

**Yêu cầu:** mỗi cache line chứa bao nhiêu phần tử, giả sử line đầy dữ liệu loại tương ứng và bỏ qua alignment?

**Gợi ý:** lần lượt 16 và 8 phần tử. Hãy giải thích vì sao con số này **không bảo đảm mọi lần đọc đều là cache hit**.

### Bài 3 — phân biệt latency và bandwidth

Hai workload:

- A: duyệt một triệu float32 liên tục để lấy tổng.
- B: lần theo một triệu node bằng tham chiếu next, địa chỉ node tiếp theo chỉ biết sau khi đọc node trước.

**Yêu cầu:** workload nào dễ tận dụng memory-level parallelism/prefetch hơn? Workload nào dễ bị giới hạn bởi chuỗi latency phụ thuộc?

**Gợi ý:** A thường thuận tiện cho prefetch và throughput; B có phụ thuộc địa chỉ tuần tự. Nhưng phải đo trên phần cứng, kích thước cache và phân bố node thực.

### Bài 4 — tính kích thước dữ liệu particle

Có hai triệu particle, mỗi particle có `x, y, vx, vy`.

**Yêu cầu:** tính payload số theo MB thập phân nếu dùng bốn cột float32 và bốn cột float64. Tại sao không thể dùng con số đó làm ước lượng chính xác cho một mảng hai triệu object JS?

**Gợi ý:** float32: \(2.000.000\times4\times4 = 32\) MB; float64: \(2.000.000\times4\times8 = 64\) MB. Object JS có overhead và cách bố trí khác.

### Bài 5 — thứ tự duyệt ma trận

Một ma trận 10.000 × 1.000 phần tử float64 được lưu row-major.

**Yêu cầu:** phân tích địa chỉ truy cập của `sumRowMajor` và `sumColumnFirst`. Cách nào thuận lợi hơn cho spatial locality? Có thể đổi thứ tự cộng với dữ liệu floating-point mà vẫn bảo đảm từng bit kết quả giống nhau không?

**Gợi ý:** theo dòng đọc liên tiếp; theo cột có stride bằng số cột. Floating-point không có tính kết hợp tuyệt đối, nên cần kiểm tra precision và yêu cầu tái hiện.

### Bài 6 — thanh ghi và spill

Một hàm xử lý giữ nhiều vector tạm cùng lúc. Sau khi tối ưu bằng cách inline quá nhiều phép toán, profiler cho thấy thêm load/store và tốc độ giảm.

**Yêu cầu:** đưa ra giả thuyết về register pressure và spill. Nêu cách kiểm chứng thay vì chỉ suy đoán từ số dòng mã nguồn.

**Gợi ý:** kiểm tra mã máy/IR hoặc profiler phù hợp, số lần load/store, occupancy/throughput và kết quả benchmark. Không suy ra số thanh ghi dùng chỉ từ số biến nguồn.

### Bài 7 — false sharing

Hai worker tính tổng ở hai vùng dữ liệu độc lập nhưng liên tục cập nhật hai counter đặt gần nhau trong một vùng nhớ chia sẻ.

**Yêu cầu:** vì sao vẫn có thể tranh chấp? Đề xuất một cách giảm tranh chấp và một chi phí phát sinh.

**Gợi ý:** cache line có thể chung dù hai biến logic khác nhau. Dùng local counter rồi reduce hoặc căn chỉnh/padding; chi phí có thể là thêm bộ nhớ hoặc bước tổng hợp.

### Bài 8 — đọc đúng trường cần thiết

Một bảng sự kiện có 40 trường nhưng thống kê chỉ cần `timestamp` và `amount`, gồm 50 triệu dòng.

**Yêu cầu:** trước khi thay code bằng SIMD, hãy đề xuất ít nhất ba cách giảm dữ liệu phải đọc hoặc số lần quét.

**Gợi ý:** query projection, xử lý theo lô/streaming, bố trí cột phù hợp, chỉ mục/thời gian lọc, loop fusion khi đúng ngữ nghĩa.

### Bài 9 — ước lượng băng thông lý tưởng

Với ví dụ một triệu `x` và `vx` float32, một lượt cập nhật có khoảng 12 MB thao tác dữ liệu logic. Giả sử toàn bộ đi qua một đường băng thông đạt 60 GB/s.

**Yêu cầu:** tính thời gian truyền lý tưởng theo hệ thập phân và giải thích vì sao thời gian chạy thực có thể khác.

**Gợi ý:** \(12\times10^6/(60\times10^9)=0{,}0002\) giây = **0,2 ms**. Cache hits, write allocation, computation, scheduling, contention và băng thông thực đều tác động.

### Bài 10 — chọn cấu trúc theo use case

Bạn có hai tính năng:

- API kiểm tra trạng thái một đơn hàng và đọc 5 dòng liên quan.
- Engine mô phỏng quét 5 triệu entity mỗi frame để cập nhật `Position` từ `Velocity`.

**Yêu cầu:** giải thích vì sao không nên áp dụng cùng một lựa chọn bố cục dữ liệu cho cả hai. Đề xuất số liệu cần đo và một thay đổi thí nghiệm nhỏ cho từng tính năng.

**Gợi ý:** API có thể bị giới hạn bởi database/network, cần index/projection và kiểm tra nhất quán. Engine có thể bị giới hạn bởi bộ nhớ/cache/băng thông, phù hợp thử SoA/typed array/chunk và đo frame time, GC, correctness.

## 20. Quy trình ra quyết định dựa trên mô hình phần cứng

1. **Định nghĩa công việc và hợp đồng:** xử lý phần tử nào, đọc trường nào, ghi trường nào, yêu cầu đúng và precision ra sao?
2. **Xác định mục tiêu:** latency, throughput, peak memory, deadline hoặc số frame/giây.
3. **Đo trước:** tracing, profiling CPU/bộ nhớ, allocation và thống kê query để biết có thật là memory-bound hay không.
4. **Vẽ đường đi dữ liệu:** object graph, array, Map, typed array, dữ liệu nóng/lạnh và kích thước working set.
5. **Phân biệt giới hạn:** compute, bandwidth, dependent-load latency, TLB, GC, lock, I/O hay network.
6. **Đưa ra một giả thuyết:** giảm trường đọc, đổi thứ tự duyệt, chunking, batch, typed array hoặc tách hot/cold.
7. **Thay đổi nhỏ nhất:** giữ API/hợp đồng, kiểm thử aliasing, tràn số, độ chính xác và đồng thời.
8. **Benchmark cùng workload:** đo thời gian, phân bố, bytes/cấp phát, peak memory, checksum và độ đúng.
9. **Kiểm tra tác động ngoài đường nóng:** chi phí chuyển đổi bố cục, build index, copy snapshot và serialize.
10. **Ghi nhận kết quả:** chỉ giữ tối ưu nếu cải thiện mục tiêu thực tế và không làm chi phí bảo trì vượt lợi ích.

## 21. Ghi nhớ

- **Thanh ghi** chứa những toán hạng gần đơn vị tính; compiler/JIT và register pressure quyết định cách dữ liệu được giữ và có phải spill hay không.
- **Cache L1/L2/L3** giúp giảm độ trễ truy cập bằng cách giữ dữ liệu/lệnh được dùng gần đây; kiến trúc cache thay đổi theo CPU.
- **DRAM** lớn hơn nhưng có độ trễ và giới hạn băng thông; *latency-bound* và *bandwidth-bound* là hai vấn đề khác nhau.
- **Cache line và locality** giải thích vì sao truy cập tuần tự, dùng lại dữ liệu và giảm pointer chasing có thể hiệu quả hơn quét ngẫu nhiên.
- **TLB, page và cache** không đồng nghĩa; stack/heap cũng không phải hai cấp riêng của hệ cache CPU.
- **AoS/SoA, typed array, ECS, batch và SIMD** là những kỹ thuật phục vụ mẫu truy cập phù hợp; không có lựa chọn nhanh nhất cho mọi workload.
- **Tính bất biến và quyền sở hữu** vẫn phải được bảo vệ khi tối ưu bộ nhớ, dùng double buffer hoặc xử lý song song.
- **Benchmark phải kiểm tra tính đúng** và bao gồm chi phí thực tế: dựng index, chuyển đổi bố cục, GC, bộ nhớ đỉnh và latency đầu cuối.

Khi nhìn một phép biến đổi data-oriented, hãy tự hỏi: **“CPU có thể dùng ngay dữ liệu cần thiết hay phải chờ lấy nó qua những tầng bộ nhớ nào?”** Câu hỏi đó giúp biến các khái niệm thanh ghi, cache và RAM thành quyết định thiết kế cụ thể: đọc đúng trường, tổ chức dữ liệu theo mẫu truy cập, chia lô hợp lý và dùng phép đo để chứng minh tối ưu mà không đánh đổi tính đúng.
