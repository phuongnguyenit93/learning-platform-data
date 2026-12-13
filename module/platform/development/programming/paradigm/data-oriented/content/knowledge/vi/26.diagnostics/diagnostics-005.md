# Đo lượng dữ liệu quét so với lượng dữ liệu thực sự sử dụng

Một truy vấn trả về 20 bản ghi, nhưng để làm được điều đó, hệ thống có thể đã đọc hàng gigabyte từ đĩa, giải nén nhiều cột không cần thiết, đưa các cache line chứa dữ liệu lạnh vào CPU và tạo hàng triệu object tạm. Một vòng lặp xử lý `Position` và `Velocity` cũng có thể chạm những object lớn chứa hình ảnh, metadata và component mà phép tính chuyển động không sử dụng. **Số bản ghi trả về ít không chứng minh hệ xử lý ít dữ liệu.**

Trong **Data-Oriented Programming (DOP)**, câu hỏi chẩn đoán quan trọng là:

> **Trong từng tầng của đường đi dữ liệu, có bao nhiêu byte/phần tử thực sự được quét, tải, giải mã hoặc chuyển đi; và bao nhiêu byte/phần tử trong số đó cần thiết cho kết quả đúng?**

Chủ đề này thuộc chương **Chẩn đoán** của module **DATA_ORIENTED_PROGRAMMING**. Module đặt dữ liệu và hợp đồng lên trước, giảm trạng thái biến đổi không kiểm soát, tách xử lý khỏi biểu diễn, rồi đánh giá tác động của **bố trí bộ nhớ, locality, ECS, xử lý theo lô và SIMD**. Khi đo lượng dữ liệu quét, mục tiêu không phải chỉ vẽ một biểu đồ “ít byte hơn”, mà là tìm ra **tầng đang làm việc thừa**, kiểm tra khả năng thay đổi an toàn và chứng minh lợi ích qua chỉ số/benchmark có cùng ngữ nghĩa.

**Luận điểm cốt lõi:** “byte đã quét” không có một nghĩa duy nhất. Byte yêu cầu ở API, byte của cột logic, byte giải nén, byte nạp theo cache line, byte truyền từ DRAM và byte thực đọc từ SSD là **những đại lượng khác nhau**. Một phép chia sai tầng có thể tạo ra tỷ lệ khuếch đại vô nghĩa.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **rows examined, rows retained, columns projected, logical bytes touched, physical I/O, cache-line traffic, DRAM traffic và bytes returned**.
2. Định nghĩa một tỷ lệ **read/scan amplification** có tử số, mẫu số, phạm vi và đơn vị rõ ràng.
3. Tính gần đúng lượng dữ liệu phải xét và lượng dữ liệu kết quả cần bằng **số hàng, độ rộng hàng, selectivity và số cột**.
4. Nhận diện **AoS quét trường lạnh**, truy cập thưa, SoA, columnar scan và ECS archetype/chunk dưới góc nhìn byte traffic.
5. Thiết kế **predicate-first filtering**, column projection, late materialization và batch execution mà không làm sai nghiệp vụ.
6. Viết ví dụ TypeScript/Node.js so một pipeline materialize rộng với pipeline đọc có điều kiện, có **counter logic** và kiểm tra kết quả.
7. Biết những con số nào có thể đo bằng application counters và những con số nào cần **query plan, profiler hoặc hardware counters**.
8. Giải thích tác động của cache line, cache hit, prefetch, compression, index scan, memory mapping và network.
9. Tránh cộng trùng byte ở các tầng, suy RSS từ logical payload hoặc coi một cache miss bằng một phép đọc đĩa.
10. Xây một quy trình chẩn đoán đo–giả thuyết–thay đổi–đo lại có thể tái lập.

## 2. Một câu chuyện: báo cáo nhỏ, đường đi dữ liệu lớn

Giả sử cần lấy tổng tiền của đơn hàng **đã thanh toán trong một tenant và khoảng thời gian**, theo khách hàng. Mỗi bản ghi chứa:

| Trường | Nội dung | Cần cho phép tính minh họa? |
| --- | --- | --- |
| `tenant_id` | Phạm vi được phép truy cập | Có, dùng để lọc và phân quyền. |
| `status` | Paid, pending, cancelled | Có, dùng để lọc. |
| `created_at` | Thời điểm tạo | Có, dùng để lọc. |
| `customer_id` | Khóa nhóm | Có, dùng để group. |
| `amount_cents` | Số tiền dạng nguyên theo đơn vị nhỏ nhất | Có, dùng để SUM. |
| `memo` | Ghi chú dài | Không. |
| `shipping_address` | Địa chỉ giao hàng | Không. |
| `metadata_json` | Metadata đa dạng | Không. |
| `document_blob` | Tài liệu đính kèm | Không. |

Nếu ứng dụng lấy `SELECT *`, chuyển từng hàng thành object đầy đủ và cuối cùng chỉ dùng customer ID và amount, lượng dữ liệu ở mạng/heap có thể lớn hơn rất nhiều so với payload dùng cho phép tổng.

Nhưng **không thể kết luận rằng DB chắc chắn đã đọc mọi byte của BLOB trên đĩa**. Một row store có thể dùng giá trị ngoài hàng; một index có thể đáp ứng một phần truy vấn; cache/column-store có chiến lược khác. Vì vậy hãy bắt đầu từ câu hỏi **“đo ở đâu?”**.

## 3. Bản đồ các tầng dữ liệu: cùng một query, nhiều số đo

~~~mermaid
flowchart TD
    A["SSD / object store: physical bytes read"] --> B["Page cache / buffer pool"]
    B --> C["Decompression, decoding, column scan"]
    C --> D["Predicate + projection + join"]
    D --> E["Row/column batches trong runtime"]
    E --> F["CPU caches / DRAM traffic"]
    D --> G["Aggregate và result rows"]
    G --> H["Encode / network bytes"]
    H --> I["Application decode và kết quả sử dụng"]
~~~

Mỗi cạnh có thể có **đơn vị, số lần đi qua, nén, cache, reuse và copy** khác nhau. Không tồn tại phép tính tổng quát kiểu “tổng byte quét = disk bytes + DRAM bytes + network bytes” khi các tầng đang mô tả **cùng một dữ liệu được đi qua nhiều lần**.

| Tầng đo | Metric minh họa | Nó **không** có nghĩa là |
| --- | --- | --- |
| Logic truy vấn | Rows examined / rows emitted | Số page vật lý được đọc. |
| Projection | Số cột/byte payload cần dùng | CPU đã fetch đúng bằng số byte đó. |
| Database buffers | Pages/blocks hit hoặc read | Mọi hit đều đọc SSD, hoặc mọi read đều là disk vật lý. |
| File/storage | Compressed bytes đọc/giải nén | Số byte dữ liệu sau giải nén. |
| JVM/V8 ứng dụng | Objects/bytes allocated, heap retained | Số byte đi qua DRAM bus. |
| CPU cache | Cache lines, misses, refills (tùy counter) | Những byte chắc chắn đều hữu ích với phép tính. |
| Memory controller | DRAM read/write traffic (nếu đo được) | Số byte file đọc từ đĩa. |
| Network | Bytes sent/received | Byte xử lý trong CPU hay byte lưu đĩa. |
| Result | Bytes returned / rows produced | Toàn bộ công việc cần làm để tạo result. |

**Quy tắc báo cáo:** luôn ghi **tên metric + tầng + đơn vị + phương pháp đo + scope thời gian**. Ví dụ: “Ứng dụng materialize khoảng 120 MB payload trung gian mỗi request, theo schema”, khác xa “CPU đã đọc 120 MB từ DRAM”.

## 4. “Dữ liệu thực sự sử dụng” là gì?

Không có một cách đếm duy nhất nếu chưa nêu mục tiêu:

1. **Result payload:** các giá trị xuất hiện trong kết quả cuối.
2. **Computation payload:** giá trị thật sự cần để tính đúng kết quả, gồm cả giá trị phục vụ predicate và join.
3. **Selected-row payload:** các cột đầu ra cho những hàng qua điều kiện.
4. **Validation/security payload:** ID, tenant, schema/version hoặc checksum cần để bảo vệ hợp đồng, dù không xuất hiện trong output.
5. **Operational payload:** metadata cần để khôi phục, kiểm toán, giao dịch hoặc tính nhất quán.

Ví dụ tính tổng từ các đơn paid:

- `status` của hàng bị loại **vẫn cần** để quyết định loại hàng.
- `tenant_id` có thể **bắt buộc** vì chính sách phân quyền.
- `amount_cents` của hàng pending thường không cần cho phép SUM paid.
- `memo` không cần tính tổng, nhưng **có thể cần** cho một phép validation riêng nếu đó là yêu cầu đã công bố.

Vì vậy, “không nằm trong kết quả” **không đồng nghĩa** “được phép bỏ khỏi toàn bộ pipeline”. Muốn đo công việc thừa, cần đánh dấu **đâu là việc bắt buộc theo hợp đồng** và **đâu là dữ liệu tình cờ được mang theo vì layout/implementation**.

### Quy tắc ghi định nghĩa bên cạnh số liệu

Ví dụ:

> `Result-driving payload = 16 × số bản ghi đủ điều kiện`, gồm hai trường `x` và `vx`, không bao gồm các byte `status` cần đọc để lọc. Đây là **chỉ số phân tích logic**, không phải số byte từ DRAM.

Khi phép tính chỉ trả một số tổng 8 byte, lấy “8 byte output” làm mẫu số cho toàn bộ quá trình quét hàng triệu bản ghi sẽ cho một tỷ lệ rất lớn nhưng **không giúp phân biệt phần quét bắt buộc với phần quét thừa**. Cần chọn mẫu số khớp câu hỏi kỹ thuật.

## 5. Những tỷ lệ có ích khi diễn giải đúng

Đặt:

- `B_scan`: số byte theo **một tầng đo đã xác định**, chẳng hạn logical column bytes đọc.
- `B_needed`: byte payload **bắt buộc theo định nghĩa cụ thể**.
- `R_scan`: số hàng được xét.
- `R_keep`: số hàng sau lọc.
- `B_output`: byte kết quả cuối được encode.

Một **tỷ lệ khuếch đại đọc/quét** có thể định nghĩa:

\[
A_{\text{scan}}=\frac{B_{\text{scan}}}{B_{\text{needed}}}.
\]

Đồng thời **hiệu suất sử dụng payload**:

\[
U_{\text{payload}}=\frac{B_{\text{needed}}}{B_{\text{scan}}}.
\]

**Chỉ dùng hai tỷ lệ khi tử/mẫu đếm dữ liệu có quan hệ hợp lý** (chẳng hạn cùng tầng logical byte và cùng phạm vi). Nếu mẫu số bằng 0, ratio **không xác định** — đừng tự ghi “0% hiệu quả” hay “∞×” mà không nêu lý do.

Một metric riêng cho chọn hàng:

\[
s=\frac{R_{\text{keep}}}{R_{\text{scan}}}
\]

gọi là **selectivity** theo quy ước tỷ lệ hàng được giữ (một số tài liệu khác dùng từ selectivity với diễn giải ngược; luôn ghi định nghĩa).

**Lưu ý:** `A_scan=10×` không có nghĩa “tối ưu sẽ nhanh lên đúng 10×”. I/O có compression, page granularity, vectorization, cache reuse, CPU overhead, parallelism và phép tổng hợp; chỉ một phần byte giảm có thể nằm trên critical path.

## 6. Ví dụ số học: 5 triệu hàng và các cột lạnh

Giả sử **mô hình giả định**, không phải dữ liệu đo từ một DBMS:

- `N = 5.000.000` hàng.
- Kích thước một bản ghi logic đầy đủ `W_full = 240` byte/hàng.
- Có `W_pred = 16` byte/hàng của các trường cần cho predicate.
- Có `W_value = 16` byte/hàng của các trường chỉ dùng sau khi lọc.
- Selectivity `s = 8%`, tức `R_keep = 400.000` hàng.

Nếu luôn materialize cả bản ghi đầy đủ:

\[
B_{\text{wide}}=N\times W_{\text{full}}
=5{,}000{,}000\times240
=1{,}200{,}000{,}000\ \text{byte}.
\]

Nếu một engine thực sự có thể quét **chỉ predicate fields** cho mọi hàng rồi chỉ đọc value fields cho hàng đã chọn, payload logic tối thiểu theo mô hình:

\[
B_{\text{narrow}}
=N W_{\text{pred}}+sN W_{\text{value}}
=5{,}000{,}000\times16+400{,}000\times16
=86{,}400{,}000\ \text{byte}.
\]

Tỷ lệ theo hai giả định:

\[
\frac{B_{\text{wide}}}{B_{\text{narrow}}}
\approx13.89.
\]

Con số **13,89× là tỷ lệ logical payload trong mô hình**, **không phải tăng tốc đo được**, cũng không là số byte vật lý chắc chắn đọc từ SSD. Với row store hoặc trường dữ liệu ngoài hàng, hành vi đọc khác; với columnar format có compression, byte lưu trên đĩa và byte giải nén cũng khác.

### Đếm cả phần cần thiết cho predicate

Không nên chỉ lấy `400.000 × 16` làm mọi “byte cần thiết”: 400.000 hàng đã chọn **không thể được xác định** nếu hệ không đánh giá predicate của những hàng bị loại theo một cách nào đó (index, metadata, scan hoặc filter). Trong mô hình narrow, `N×W_pred` **vẫn là công việc cần thiết** theo chiến lược quét đã chọn.

## 7. AoS: stride, trường lạnh và locality

Giả sử dữ liệu runtime dạng Array of Structures:

~~~cpp
struct Entity {
    double x;
    double y;
    double vx;
    double vy;
    unsigned char health;
    // Một số metadata và trường khác...
};

for (const Entity& e : entities) {
    sum += e.x + e.vx * dt;
}
~~~

Đoạn này **chỉ tham chiếu** `x` và `vx` trong source. Nếu mỗi struct có kích thước/stride lớn, các trường cần thiết có thể nằm rải rác trong các cache lines khác nhau.

Trong Structure of Arrays:

~~~cpp
struct World {
    std::vector<double> x;
    std::vector<double> vx;
    // Những cột khác được lưu riêng.
};

for (std::size_t i = 0; i < world.x.size(); ++i) {
    sum += world.x[i] + world.vx[i] * dt;
}
~~~

Hai cột được quét tuần tự, có thể tận dụng **spatial locality** tốt hơn khi kernel chỉ cần hai trong nhiều trường.

### Không được nói “AoS chắc chắn đọc mọi byte struct”

CPU thường tải **cache lines** theo granularity phần cứng/cache hierarchy, không có quy tắc bắt buộc phải đọc mọi trường chỉ vì chúng nằm cùng struct. Compiler có thể chỉ phát lệnh load hai trường, nhưng **lệnh tải có thể kéo theo các byte lân cận trong cùng cache line**.

Với object graph trong JVM/JavaScript, mỗi object còn có header, references, vị trí heap và GC metadata tùy runtime. Không thể lấy `sizeof` kiểu dữ liệu trong C++ áp thẳng sang chi phí một JavaScript object.

## 8. Một ví dụ cache line: lấy ví dụ 64 byte, không xem là bất biến

Nhiều hệ hiện đại có cache line thường gặp cỡ **64 byte**, nhưng **không phải mọi CPU/cache đều giống nhau**. Giả sử để tính toán minh họa:

- Mỗi record AoS có stride 64 byte, được căn chỉnh phù hợp.
- Kernel chỉ dùng một trường `x` 8 byte ở mỗi record.
- Các record được quét tuần tự, không dùng trường còn lại.

Khi phải nạp 64 byte chứa `x`, chỉ 8 byte là **payload tính toán trực tiếp**:

\[
U_{\text{line,payload}}=\frac{8}{64}=12.5\%.
\]

Với một cột `double[]` dày đặc, một cache line 64 byte có thể chứa **8 giá trị `double`**. Nếu tất cả được sử dụng, tỷ lệ payload trên cache line có thể gần 100% trong mô hình lý tưởng.

**Cần thêm điều kiện:** cache hits, cách prefetch, alignment, số lệnh load, reuse, mức nén trong cache (nếu có), cache line đã ở cấp nào và cạnh tranh luồng. Tỷ lệ 12,5% **không có nghĩa thực tế CPU đọc từ DRAM đúng 8× nhiều hơn** trong mọi trường hợp. Nếu dữ liệu đã nóng trong cache, số byte DRAM có thể khác nhiều.

### Trường hợp đảo chiều

Nếu mỗi phép xử lý cần **mọi field của một entity** ngay cạnh nhau, AoS có thể mang dữ liệu tốt hơn: một số cache line chứa trọn các trường cần, không phải nhảy qua nhiều cột. Mấu chốt là **mẫu truy cập**, không phải tên AoS/SoA.

## 9. Ba cách nói về một lần đọc bộ nhớ

| Cách nói | Diễn giải đúng |
| --- | --- |
| “Load 8 byte `x`” | Lệnh/đường truy cập logic yêu cầu một giá trị 8 byte. |
| “Fill một cache line” | Một cấp cache có thể phải nhận một line có granularity khác 8 byte. |
| “Đọc từ DRAM” | Dữ liệu đi tới/về memory controller; có thể được cache/hardware prefetch ảnh hưởng. |

Đếm số phép truy cập `x[i]` trong code **không cho biết ngay cache misses**. Đếm cache misses **không cho biết ngay byte SSD**. Và `perf stat` hoặc profiler chỉ là **một phương tiện đo với định nghĩa sự kiện và giới hạn riêng**.

### Một dữ liệu có thể được đọc nhiều lần nhưng chỉ tải RAM một lần

Nếu mảng nằm trong cache:

~~~text
iteration 1: đọc x[i] và mang cache lines vào cache
iteration 2: đọc lại x[i], có thể cache hit
iteration 3: đọc lại x[i], có thể cache hit
~~~

Logical reads có thể tăng theo mỗi vòng, trong khi DRAM traffic không tăng cùng tỷ lệ. Vì vậy không chia `N × 8 × số vòng` cho hardware DRAM bytes rồi kết luận một trong hai counter “sai”. **Chúng đo hai thứ khác nhau.**

## 10. Predicate trước, value sau: không đọc cột đắt một cách vô ích

Trong một pipeline quét các cột primitive:

~~~text
status[]       ─┐
                ├─> tạo điều kiện đủ
positionX[]   ─┘
                       |
                       v
             chỉ những hàng đạt điều kiện
                       |
                       v
                đọc velocityX[]
                       |
                       v
                 cộng vào kết quả
~~~

Nếu thuật toán đọc `velocityX[i]` cho mọi hàng rồi mới biết `status[i]` là pending, đó là một cơ hội loại bỏ **logical read không cần thiết** (miễn không có side effect/validation bắt buộc liên quan).

### Hai phiên bản logic

~~~typescript
// A: chuẩn bị cả ba giá trị trước predicate.
const s = statuses[i];
const p = positions[i];
const v = velocities[i];
if (s === 1 && p >= threshold) {
  sum += p + v * dt;
}

// B: chỉ đọc velocity khi hàng đã đạt điều kiện.
if (statuses[i] !== 1) continue;
const p = positions[i];
if (p < threshold) continue;
sum += p + velocities[i] * dt;
~~~

**Không suy kết quả mã máy chỉ từ cấu trúc source:** compiler/JIT có thể tự hoãn hoặc bỏ load `v` của A do `v` không có tác dụng ở hàng bị loại. Để chứng minh **traffic vật lý giảm**, phải đo bằng công cụ thích hợp, chứ không chỉ đếm các dòng load trong source.

### Lọc sớm có thể là không hợp lệ

- Nếu đọc `velocity` có nghĩa vụ validation độc lập cho **mọi hàng**, bỏ đọc là thay đổi hành vi lỗi.
- Nếu predicate có side effect, đổi số lần/thứ tự đánh giá có thể thay semantics.
- Nếu thay `LEFT JOIN`, `HAVING`, `LIMIT` hoặc window query một cách tùy ý, kết quả có thể đổi.
- Nếu lọc tenant diễn ra quá muộn, dữ liệu không được phép xem có thể đã bị chuyển khỏi ranh giới bảo mật.

**Chỉ loại byte khi byte đó thật sự không cần cho hợp đồng và ranh giới an toàn.**

## 11. Chiếu cột và lọc sớm trong SQL

Một truy vấn tốn dữ liệu không cần:

~~~sql
-- Dễ đưa quá nhiều field lên ứng dụng.
SELECT *
FROM orders
WHERE tenant_id = $1
  AND status = 'paid'
  AND created_at >= $2;
~~~

Nếu chương trình chỉ cần nhóm theo customer và tính tổng, có thể để DB tổng hợp:

~~~sql
-- Tham số $1/$2 được bind qua driver, không ghép raw SQL.
SELECT customer_id,
       COUNT(*) AS paid_orders,
       SUM(amount_cents) AS total_cents
FROM orders
WHERE tenant_id = $1
  AND status = 'paid'
  AND created_at >= $2
GROUP BY customer_id;
~~~

Ứng dụng nhận **số nhóm** thay vì mọi hàng đủ điều kiện, có thể giảm network bytes rất nhiều. Tuy vậy SQL engine vẫn có thể cần quét nhiều hàng để tính tổng. **Ít byte trả về không chứng minh DB đọc ít disk hoặc ít CPU bytes**.

### Bỏ cột khác với bỏ hàng

**Projection/column pruning:** không đưa `memo`, `metadata` hoặc BLOB vào một operator khi không cần.

**Predicate pushdown:** lọc tenant/status/time ở tầng có thể áp sớm một cách đúng.

**Aggregation pushdown:** cộng theo nhóm ở nguồn thay vì chuyển từng hàng cho client.

Mỗi kỹ thuật giảm **một loại traffic khác nhau**. Cần quan sát số rows, bytes read và bytes returned ở các tầng tương ứng.

## 12. Row store, column store và index ảnh hưởng khác nhau

| Tổ chức | Có thể giúp điều gì? | Cần đo gì? |
| --- | --- | --- |
| Row-oriented table | Truy cập đủ field của vài hàng, lookup theo khóa. | Page reads/hits, heap fetches, network bytes. |
| Columnar format | Đọc vài cột của nhiều hàng, nén dữ liệu đồng nhất. | Column chunks read, compressed/decompressed bytes. |
| Covering/index-only access | Lấy những trường query cần từ index trong điều kiện phù hợp. | Index pages, heap fetches, plan thực tế. |
| Partitioned data | Bỏ vùng dữ liệu không thể khớp predicate. | Partitions/files/row groups skipped. |
| Memory-mapped file | Truy cập qua page mapping, có lazy fault/page cache. | Page faults, resident set, I/O thực. |
| In-memory SoA | Quét các cột primitive liền nhau. | CPU cache/memory traffic, cycles, allocations. |

Một `SELECT customer_id` trên row store **không có nghĩa database chỉ đọc đúng byte của một cột từ SSD**: page chứa nhiều dữ liệu, index có thể giúp hoặc không. Ngược lại một column store có thể chỉ đọc column chunks nhưng **phải giải nén một block** dù chỉ sử dụng vài hàng.

### Index scan không luôn nhanh hơn sequential scan

Với predicate chọn 95% rows, quét tuần tự có thể hiệu quả hơn dùng index rồi truy cập rất nhiều heap pages rời rạc. Một index làm giảm **số hàng cần tìm** trong vài workload nhưng có thể tăng **random I/O, CPU, memory footprint và write amplification** trong workload khác.

**Không kết luận “ít rows returned → nên dùng index”.** Cần phân bố dữ liệu, plan, page-level I/O và thời gian thực.

## 13. Row group và predicate pushdown của file phân tích

Với các định dạng columnar có metadata per-row-group:

~~~text
File 1
  Row group A: created_at min=Jan 01, max=Jan 31
  Row group B: created_at min=Feb 01, max=Feb 28
  Row group C: created_at min=Mar 01, max=Mar 31

Query: created_at thuộc tháng 3
  -> có thể bỏ A và B nếu metadata đủ chính xác
  -> đọc cột cần của C
~~~

Những điều kiện cần kiểm tra:

1. Min/max/statistics có mặt và được áp dụng đúng kiểu dữ liệu/timezone?
2. Predicate có biểu diễn được như một khoảng mà engine hiểu không?
3. Có false positives khiến vẫn phải đọc một số row group?
4. Compression, encoding và bloom filters ảnh hưởng khả năng skip như thế nào?
5. Row groups lớn hay nhỏ có làm thay đổi overhead metadata và mức độ pruning?

**“Đã bỏ 9/10 row groups” không đồng nghĩa bỏ đúng 90% byte** vì row groups có thể khác kích thước, cột và tỷ lệ nén. Hãy báo cả **số nhóm được bỏ qua và số byte thực đọc** khi công cụ cung cấp.

## 14. Selection vector, bitmap và dữ liệu chỉ thực sự được mang tiếp

Một engine xử lý theo batch có thể lưu **chỉ mục các hàng phù hợp** thay vì tạo bản sao đầy đủ cho từng hàng:

~~~text
status:          [1, 0, 1, 1, 0, 1, 0, 1]
x:              [8, 2, 5, 9, 1, 4, 7, 6]
predicate:       status=1 AND x>=6
selection idx:  [0, 3, 7]
~~~

Giả sử `vx[]` là cột chỉ cần sau lọc. Engine có thể xử lý chỉ `vx[0]`, `vx[3]` và `vx[7]` theo selection vector.

| Biểu diễn tập chọn | Số byte payload minh họa | Đánh đổi |
| --- | --- | --- |
| `Uint32Array` chứa K chỉ mục | `4K` byte, chưa tính capacity/metadata. | Tốt khi ít hàng qua lọc; có truy cập gather theo vị trí. |
| Bitmap N bit | Xấp xỉ `N/8` byte payload, cộng alignment/metadata. | Dễ kết hợp mask; vẫn phải tìm vị trí set bit. |
| Dải liên tiếp `[begin,end)` | Cặp chỉ số cho một vùng. | Hiệu quả nếu dữ liệu đã nhóm; khó biểu diễn hàng rời rạc. |
| Gộp filter+aggregate trực tiếp | Có thể không cần selection buffer. | Không phù hợp nếu nhiều operator tiếp theo cần dùng lại cùng selection. |

### Tối ưu không tạo thêm một buffer lớn hơn lợi ích

Nếu `N=1.000.000` và chỉ 10 hàng qua lọc, tạo một `Uint32Array(1_000_000)` rồi trả `subarray(0,10)` có thể giữ sống **backing buffer 4 MB** dù view chỉ gồm 10 phần tử. View chia sẻ buffer, không copy.

Lựa chọn khác là selection buffer kích thước batch (ví dụ 4.096 chỉ mục), reuse qua từng batch; hoặc aggregate ngay khi một hàng đạt predicate nếu không cần nhớ selection.

**Logical saved bytes không tự động bằng reduced peak memory.** Cần tính **lifetime, capacity, retained backing buffers** và overhead dữ liệu điều khiển.

## 15. Đặt hợp đồng cho ví dụ Node.js: quét status, x và vx

Ví dụ có ba cột:

- `status: Uint8Array`, mỗi phần tử một byte, mã `1` là active, `0` là inactive.
- `x: Float64Array`, mỗi phần tử tám byte, tọa độ.
- `vx: Float64Array`, mỗi phần tử tám byte, vận tốc.

Ta muốn tính:

\[
S=\sum_{\substack{i:\ status_i=1\\x_i\ge q}}
(x_i+v_{x,i}\Delta t),
\]

đồng thời đếm số hàng được chọn. `q` là ngưỡng vị trí. Hai đường xử lý:

1. **Eager materialization:** tạo object cho **mọi** hàng gồm cả ID, status, x và vx; rồi lọc và tính tổng.
2. **Conditional streaming scan:** đọc status trước, đọc x nếu active, chỉ đọc vx nếu vượt ngưỡng; aggregate trực tiếp.

Để đo, ta tách **mô hình byte đọc logic** ra khỏi đồng hồ thời gian. Trong mô hình:

| Trường | Payload/phần tử |
| --- | ---: |
| ID `Uint32`, chỉ dùng trong bản materialize rộng | 4 byte |
| Status `Uint8` | 1 byte |
| `x`, `Float64` | 8 byte |
| `vx`, `Float64` | 8 byte |

Do đó, bản eager materialize **21 byte payload/row** trong mô hình, còn bản conditional:

\[
B_{\text{conditional}}=N\times1+
N_{\text{active}}\times8+
N_{\text{selected}}\times8.
\]

Payload của hai giá trị được dùng trực tiếp cho phép tính trên mỗi hàng chọn:

\[
B_{\text{result-driving}}=N_{\text{selected}}\times(8+8).
\]

**Cực kỳ quan trọng:** đây là **logical payload/accounting**. Nó không đo object overhead, số cache line, truy cập DRAM, disk hay phép load bị JIT hoãn/loại. Đếm `x` trong `B_result-driving` là cách báo cáo **byte của giá trị tham gia phép tính**, dù phép load của `x` đã xảy ra trước khi quyết định toàn bộ predicate.

## 16. Node.js: tạo input xác định và kiểm tra hợp đồng

Các đoạn `javascript` trong mục 16–20 có thể ghép theo thứ tự thành file `scan-diagnostics.mjs` rồi chạy bằng `node scan-diagnostics.mjs` trong Node.js hiện đại.

~~~javascript
import { performance } from "node:perf_hooks";

const N = 240_000;
const DT = 0.125;
const THRESHOLD = 40;

let seed = 0x31415927;
function nextU32() {
  seed ^= seed << 13;
  seed ^= seed >>> 17;
  seed ^= seed << 5;
  return seed >>> 0;
}

const columns = {
  id: new Uint32Array(N),
  status: new Uint8Array(N),
  x: new Float64Array(N),
  vx: new Float64Array(N)
};

for (let i = 0; i < N; i++) {
  columns.id[i] = i + 1;
  // Mỗi 10 giá trị ngẫu nhiên thường khoảng 2 active;
  // không bảo đảm phân bố chính xác 20% ở tập mẫu này.
  columns.status[i] = nextU32() % 10 < 2 ? 1 : 0;
  columns.x[i] = ((nextU32() % 2001) - 1000) / 4;
  columns.vx[i] = ((nextU32() % 201) - 100) / 8;
}

function validateColumns(c) {
  const n = c.id.length;
  if (!(c.id instanceof Uint32Array) ||
      !(c.status instanceof Uint8Array) ||
      !(c.x instanceof Float64Array) ||
      !(c.vx instanceof Float64Array) ||
      c.status.length !== n ||
      c.x.length !== n ||
      c.vx.length !== n) {
    throw new Error("Các cột thiếu hoặc lệch số phần tử");
  }
  for (let i = 0; i < n; i++) {
    if (c.id[i] !== i + 1 ||
        (c.status[i] !== 0 && c.status[i] !== 1) ||
        !Number.isFinite(c.x[i]) ||
        !Number.isFinite(c.vx[i])) {
      throw new Error("Input không thỏa hợp đồng ví dụ");
    }
  }
}

validateColumns(columns); // Chỉ kiểm tra một lần trước timing.
~~~

**Giới hạn cần nói rõ:**

- PRNG xác định phục vụ tạo dữ liệu benchmark, không dùng cho bảo mật.
- ID là `i+1` chỉ **trong bộ dữ liệu kiểm thử bất biến**; trong hệ ECS có swap-remove, không được coi row index là persistent ID.
- Bộ dữ liệu hợp lệ được **kiểm tra trước khi đo**; bản conditional được phép không đọc ID vì hợp đồng tính tổng của ví dụ không dùng ID sau khi nguồn đã được xác thực.
- Một hệ nhận dữ liệu không tin cậy phải enforce length, valid IDs và kiểu số **ở ranh giới đầu vào**; không được bỏ validation chỉ vì muốn giảm byte trong kernel.
- `Uint32Array` dùng ID cho N nhỏ; không đại diện cho mọi kiểu ID trên hệ thực.

## 17. Node.js: pipeline eager materialize rồi mới lọc

~~~javascript
function queryEager(c, threshold, dt) {
  const n = c.id.length;
  const materialized = new Array(n);

  // Cố ý dựng một object đầy đủ cho từng row.
  for (let i = 0; i < n; i++) {
    materialized[i] = {
      id: c.id[i],
      status: c.status[i],
      x: c.x[i],
      vx: c.vx[i]
    };
  }

  let sum = 0;
  let count = 0;
  for (const row of materialized) {
    if (row.status !== 1 || row.x < threshold) continue;
    sum += row.x + row.vx * dt;
    count++;
  }
  return { sum, count };
}
~~~

Việc tạo `materialized[]` đảm bảo ở **mức biểu diễn logic của thuật toán** rằng các trường của mỗi hàng đều được đưa vào object, dù sau đó nhiều hàng bị loại.

Chi phí nằm ở:

- Đọc các cột để tạo các object.
- Cấp phát mảng tham chiếu và object (tùy JIT có thể có tối ưu).
- Áp predicate lần thứ hai lên các object đã tạo.
- Giữ các intermediate objects sống cho đến khi aggregate xong.

**Đừng gọi `21N` là heap usage thực**: ngoài payload có array elements, object headers/field representations và allocator; V8 còn có thể tối ưu hoặc thay đổi cấu trúc. Dùng heap profiler/allocations để đo, không dự báo bằng số byte của typed array.

## 18. Node.js: conditional scan và gộp bước xử lý

~~~javascript
function queryConditional(c, threshold, dt) {
  let sum = 0;
  let count = 0;

  for (let i = 0; i < c.status.length; i++) {
    if (c.status[i] !== 1) continue;

    const pos = c.x[i];
    if (pos < threshold) continue;

    sum += pos + c.vx[i] * dt;
    count++;
  }
  return { sum, count };
}

function queryReference(c, threshold, dt) {
  // Độc lập về cách duyệt so với cách materialize rộng.
  // Mục tiêu oracle: đúng semantics, không nhằm tối ưu.
  const chosen = [];
  for (let i = 0; i < c.id.length; i++) {
    const status = c.status[i];
    const pos = c.x[i];
    const vel = c.vx[i];
    if (status === 1 && pos >= threshold) {
      chosen.push([c.id[i], pos + vel * dt]);
    }
  }
  return {
    count: chosen.length,
    sum: chosen.reduce((total, row) => total + row[1], 0)
  };
}

function assertSame(a, b) {
  if (a.count !== b.count ||
      !Number.isFinite(a.sum) ||
      !Number.isFinite(b.sum) ||
      Math.abs(a.sum - b.sum) >
        1e-12 * Math.max(1, Math.abs(a.sum), Math.abs(b.sum))) {
    throw new Error("Sai số hoặc tập hàng không tương đương");
  }
}

const expected = queryReference(columns, THRESHOLD, DT);
assertSame(expected, queryEager(columns, THRESHOLD, DT));
assertSame(expected, queryConditional(columns, THRESHOLD, DT));
~~~

Với ví dụ này, cả hai pipeline duyệt các hàng đạt predicate **theo cùng thứ tự** và dùng cùng biểu thức binary64, nên sai số giữa chúng thường nhỏ. Dung sai trong `assertSame` chỉ là kiểm tra số học cho bài tập, **không phải hợp đồng sai số phù hợp mọi ứng dụng**.

### Vì sao reference chưa đủ cho mọi dạng lỗi?

Một phép tổng có thể giữ nguyên khi tráo giá trị vận tốc giữa các ID:

\[
\sum_i(x_i+v_i\Delta t)
=\sum_i x_i+\Delta t\sum_i v_i.
\]

Do đó, nếu benchmark chuyển từ quét tổng sang **cập nhật trạng thái từng entity**, cần thêm property test đối chiếu **output theo persistent ID**. Chống DCE và đo byte không tự chứng minh đúng mapping.

## 19. Node.js: bộ đếm logic tách khỏi timed region

Để biết **bao nhiêu hàng đã qua từng predicate**, ta có thể đếm ở một lượt riêng. Việc thêm counter bên trong kernel nóng có thể ảnh hưởng JIT, register pressure, branch và thời gian; nên tách phần **chẩn đoán logic** khỏi phép đo latency cho thí nghiệm này.

~~~javascript
function logicalAccounting(c, threshold) {
  const n = c.id.length;
  let active = 0;
  let selected = 0;

  for (let i = 0; i < n; i++) {
    if (c.status[i] !== 1) continue;
    active++;
    if (c.x[i] >= threshold) selected++;
  }

  const eagerPayloadBytes = n * (4 + 1 + 8 + 8);
  const conditionalPayloadBytes =
    n * 1 + active * 8 + selected * 8;
  const selectedValueBytes = selected * (8 + 8);

  return {
    rowsExamined: n,
    rowsActive: active,
    rowsSelected: selected,
    selectivity: n === 0 ? null : selected / n,
    eagerPayloadBytes,
    conditionalPayloadBytes,
    selectedValueBytes,
    modeledReadReduction:
      conditionalPayloadBytes === 0 ? null :
      eagerPayloadBytes / conditionalPayloadBytes,
    // Có thể vượt 1 về ratio theo cách định nghĩa khác;
    // đây chỉ so selected payload với toàn bộ payload.
    selectedPayloadFraction:
      eagerPayloadBytes === 0 ? null :
      selectedValueBytes / eagerPayloadBytes
  };
}

const logical = logicalAccounting(columns, THRESHOLD);
console.log("Logical accounting:", logical);
~~~

**Đọc bảng kết quả đúng:**

- `rowsExamined`: số hàng được xem status, không nhất thiết là rows từ disk.
- `rowsActive`: số hàng qua predicate status.
- `rowsSelected`: số hàng qua cả status và x threshold.
- `eagerPayloadBytes`: byte theo schema từ cột tạo object rộng.
- `conditionalPayloadBytes`: byte theo **kế hoạch load logic** của vòng conditional.
- `selectedValueBytes`: payload x/vx của hàng có đóng góp vào kết quả.
- `modeledReadReduction`: ratio giữa hai mô hình **logical payload**, không phải speedup.

Một CPU cache line có thể chứa nhiều phần tử, và JIT có thể dời load. Vì vậy **không đặt tên các trường này là `actualDRAMBytes` hoặc `ssdBytesRead`**.

### Một sai số dễ mắc khi cộng payload

`selectedValueBytes` **đã gồm x của các hàng selected** trong `conditionalPayloadBytes`; không được tính:

~~~text
wrongTotal = conditionalPayloadBytes + selectedValueBytes
~~~

để diễn giải “tổng byte đọc”. Bạn đã đếm lại các giá trị `x/vx` dùng cho output. Hãy coi `selectedValueBytes` là **một lát cắt của logical payload** để tính tỷ lệ, không là một lớp lưu lượng mới.

## 20. Node.js: thời gian đo không dùng counters ở từng vòng nóng

~~~javascript
function median(values) {
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.floor(sorted.length / 2)];
}

const WARMUP = 6;
const REPEATS = 4;
const ROUNDS = 7;
let sink = 0;

function sample(fn) {
  const start = performance.now();
  for (let i = 0; i < REPEATS; i++) {
    const value = fn(columns, THRESHOLD, DT);
    sink += value.sum + value.count * 1e-9;
  }
  return (performance.now() - start) / REPEATS;
}

// Warm-up cả hai kernel, không đo những lần đầu.
for (let i = 0; i < WARMUP; i++) {
  assertSame(expected, queryEager(columns, THRESHOLD, DT));
  assertSame(expected, queryConditional(columns, THRESHOLD, DT));
}

const eagerSamples = [];
const conditionalSamples = [];
for (let round = 0; round < ROUNDS; round++) {
  if (round % 2 === 0) {
    eagerSamples.push(sample(queryEager));
    conditionalSamples.push(sample(queryConditional));
  } else {
    conditionalSamples.push(sample(queryConditional));
    eagerSamples.push(sample(queryEager));
  }
}

assertSame(expected, queryEager(columns, THRESHOLD, DT));
assertSame(expected, queryConditional(columns, THRESHOLD, DT));

console.log("Eager median ms/query:",
            median(eagerSamples));
console.log("Conditional median ms/query:",
            median(conditionalSamples));
console.log("Eager all samples:", eagerSamples);
console.log("Conditional all samples:", conditionalSamples);
console.log("Sink:", sink);
~~~

**Câu lệnh chạy:**

~~~bash
node scan-diagnostics.mjs
~~~

**Thí nghiệm này so hai pipeline từ cột vào đến reduction**, không chỉ khác nhau ở số logical field reads:

- Bản eager **materialize object array**, còn bản conditional không làm.
- Khác biệt thời gian có thể đến từ object allocations, GC, JIT, số vòng duyệt, cache và những phép tính khác.
- `logicalAccounting` là **mô hình**, không phải bộ đếm hardware; thời gian đo là **quan sát runtime**. Hai con số cần được xem cạnh nhau để hình thành giả thuyết.
- Sink được đọc/in sau timing và kết quả được kiểm tra ngoài vùng đo. Nó giảm nguy cơ kết quả bị bỏ, **không cấm JIT tối ưu phép tính hợp lệ**.
- Đảo thứ tự đo giảm một nguồn thiên lệch; warm-up trong một tiến trình không bảo đảm kết quả ổn định trên các process và trạng thái nhiệt.
- Một kết quả nhanh hơn từ ví dụ **không thể suy ra SoA luôn thắng AoS**, vì cả hai đọc các typed arrays nguồn; bản eager chỉ thêm một bước dựng object rộng.

### Muốn cô lập các hiệu ứng thì làm thế nào?

Làm thêm ít nhất ba biến thể:

1. **Cùng SoA, khác thứ tự load**: quét có điều kiện so với load tất cả value, nhưng đo thực bằng profiler vì compiler có thể tự sink load.
2. **AoS đã có sẵn vs SoA đã có sẵn**: không tính conversion, hai kernel cùng phép tính.
3. **End-to-end**: dữ liệu nguồn thật → parse/validate → layout → kernel → encode/commit.

Chỉ so ratio lý thuyết trong `logicalAccounting` với thời gian của hai pipeline **không đủ để quy kết nguyên nhân**.

## 21. Có cần đếm byte trong vòng nóng không?

Có trường hợp cần instrumentation trực tiếp để xác minh những quyết định logic khó suy từ một scan tĩnh, ví dụ:

- Số row groups thực sự được bỏ.
- Số record qua từng stage.
- Số byte nén và giải nén của từng block.
- Số buffer cấp phát/được tái sử dụng.
- Số batch phải spill sang disk.

Nhưng **cách đặt counter ảnh hưởng kết quả**:

~~~typescript
for (const row of input) {
  diagnostics.rowsExamined++;
  diagnostics.bytesModeled += logicalRowWidth(row);
  // Điều kiện nghiệp vụ...
}
~~~

Đếm trong từng hàng có thể thêm writes, branches và cache traffic vào vòng nóng. Các lựa chọn:

1. Đếm **theo batch** (số hàng, kích thước đã biết, tổng length/bytes).
2. Dùng các **counter sẵn có ở engine/DBMS**.
3. Chạy một **diagnostic build** riêng và báo overhead.
4. Dùng **sampling** nếu counter quá đắt, đồng thời nêu sai số.
5. Chỉ instrument lần profiling, rồi xác nhận timing không instrument.

**Phải phân biệt data counter quan sát trực tiếp và ước tính có công thức.** Nếu `bytesModeled = rows × assumedWidth` thì nó vẫn là modeled bytes, dù counter được cập nhật trong runtime.

## 22. PostgreSQL: đọc plan để biết hàng và page được xử lý

Với PostgreSQL, một phép quan sát phổ biến là:

~~~sql
-- Minh họa: EXPLAIN ANALYZE thực sự chạy query.
EXPLAIN (ANALYZE, BUFFERS)
SELECT customer_id,
       COUNT(*) AS paid_orders,
       SUM(amount_cents) AS total_cents
FROM orders
WHERE tenant_id = 42
  AND status = 'paid'
  AND created_at >= TIMESTAMPTZ '2026-11-01T00:00:00Z'
GROUP BY customer_id;
~~~

**Chú ý:** `EXPLAIN (ANALYZE)` **thực thi** truy vấn. Trên production, cần quyền, ngân sách tải và môi trường phù hợp. Đừng vô ý chạy nó với câu ghi dữ liệu hoặc query cực lớn.

Các giá trị nên xem:

| Plan/metric | Câu hỏi |
| --- | --- |
| `actual rows` mỗi node | Bao nhiêu hàng thực đi qua operator? |
| `Rows Removed by Filter` | Đã đọc/xét nhưng bị loại bao nhiêu hàng? |
| `Seq Scan` / `Index Scan` / `Bitmap Heap Scan` | Engine chọn đường truy cập nào? |
| `Index Only Scan` / `Heap Fetches` | Có thật tránh truy cập heap trong điều kiện hiện tại không? |
| `Buffers: shared hit/read` | Node đã chạm bao nhiêu block ở buffer/cache paths tương ứng? |
| `temp read/written` nếu có | Sort/hash aggregate có spill ra temporary storage không? |
| Sort/Aggregate memory | Group cardinality có khiến dùng nhiều memory? |
| Estimated vs actual rows | Statistics/selectivity có sai lệch lớn không? |
| Execution time | Thời gian query trên môi trường đo, không phải chỉ byte count. |

**Không lấy `shared hit + read` rồi nhân 8 KiB và gọi là “SSD bytes”**. Buffer hit là block đã có trong cache PostgreSQL; read cũng có thể được đáp ứng qua OS page cache, và có thể có nhiều lần chạm cùng page. Kích thước block phụ thuộc cấu hình build/DBMS, phải được xác nhận chứ không gán cho mọi hệ.

Trong PostgreSQL, phần `Buffers` hiển thị số block theo các loại hoạt động mà kế hoạch ghi nhận; cách cộng/bao gồm metrics giữa các node và option còn có ngữ nghĩa riêng. **Không cộng tất cả node một cách máy móc để báo physical read duy nhất**.

### Kiểm tra projection thật sự giúp tầng nào

So kế hoạch và số liệu của:

~~~sql
SELECT *
FROM orders
WHERE tenant_id = 42 AND status = 'paid';
~~~

với:

~~~sql
SELECT customer_id, amount_cents
FROM orders
WHERE tenant_id = 42 AND status = 'paid';
~~~

Ghi network result size, planning/execution time và page/heap access. Nếu cả hai quét cùng page trong row store, **disk/page reads có thể ít thay đổi** dù network bytes và object decode giảm. Đó là một kết quả hợp lý, không phải projection “vô tác dụng”.

## 23. Columnar engine: bytes scanned và bytes returned không nhất thiết đồng nghĩa

Một hệ phân tích columnar có thể báo:

- Bytes scanned/billed (theo định nghĩa của dịch vụ).
- Physical storage bytes read (có thể sau nén).
- Logical/uncompressed bytes processed.
- Bytes shuffled giữa worker.
- Rows output.
- Slot-ms/CPU time hoặc memory spill.

Không được giả định các metric này đồng nhất. Ví dụ dịch vụ có thể tính phí theo **logical bytes của cột được đọc**, trong khi truy cập vật lý dùng **compressed blocks** và cache. Giá trị “bytes billed” có thể **khác số byte thực đi từ SSD/đám mây**.

### Một ví dụ phân biệt cột và hàng

~~~text
10 triệu rows × 20 cột
Query chỉ cần:
  WHERE status = 1
  SELECT customer_id, amount
~~~

Column pruning có thể tránh giải mã 17 cột không cần, nhưng predicate vẫn cần status và các cột khác để bảo vệ contract. Nếu column chunk được nén tốt, bytes on disk có thể nhỏ hơn nhiều so với dữ liệu sau decode. Nếu có phép join nhiều-nhiều, intermediate rows lại có thể tăng mạnh **sau khi** scan đã giảm.

**Luôn quan sát cả đầu vào và các operator trung gian**, không chỉ số byte quét ban đầu.

## 24. Linux performance counters và phần cứng: hiểu ý nghĩa sự kiện

Để điều tra hiệu năng CPU/memory, các công cụ như Linux `perf`, profiler của JVM, bộ công cụ phần cứng của nhà sản xuất hoặc sampling profilers có thể hữu ích.

Ví dụ **minh họa câu lệnh, không phải lời cam kết chạy được trên mọi máy**:

~~~bash
# Chạy ở môi trường Linux có quyền truy cập perf_events.
perf stat -e cycles,instructions,cache-references,cache-misses \
  -- ./your-benchmark
~~~

Những counter này:

- Phụ thuộc **kiến trúc, kernel, hypervisor, quyền truy cập và mapping sự kiện**.
- `cache-misses` là metric tổng quát, **không tự đồng nghĩa số DRAM reads**.
- Event count có thể bị multiplexed/scaled, bị nhiễu bởi các thread hoặc process khác.
- Phải xem event cụ thể, user/kernel mode, scope process/thread và hỗ trợ PMU.

Muốn ước lượng **DRAM bandwidth/traffic**, thường cần **memory-controller counters hoặc công cụ chuyên biệt** mà phần cứng hỗ trợ; không suy số DRAM bytes từ `cache-misses×64` một cách tổng quát.

### Vì sao `cache-misses × cacheLineSize` không luôn là DRAM bytes?

- Miss ở một cấp cache có thể hit ở cấp cache tiếp theo.
- Hardware prefetch có thể nạp dữ liệu không tính theo cách ta mong đợi.
- Writeback, write-allocate và store traffic có quy tắc khác reads.
- Một số cache line có thể đã ở cache của lõi khác.
- Cấu trúc bộ nhớ và kiến trúc CPU có các tầng/định nghĩa sự kiện khác nhau.

**Metric PMU là quan sát vi kiến trúc cụ thể**, không là công thức phổ quát áp cho mọi máy.

## 25. JVM/V8: đừng nhầm allocated bytes với bytes read

Một Java loop tạo object tạm có thể tăng allocation rate; một SoA loop đọc typed arrays nhiều lần có thể **ít allocation** nhưng **vẫn tạo memory bandwidth traffic**.

| Chỉ số | Điều nó nói | Điều nó không chứng minh |
| --- | --- | --- |
| Allocated bytes | Số byte cấp phát mới theo định nghĩa profiler. | Số byte CPU đọc từ RAM. |
| Heap used | Kích thước đối tượng nằm trong vùng heap đang dùng. | Mọi byte đều được kernel đọc. |
| Retained size | Dữ liệu còn sống do đường tham chiếu cụ thể giữ. | Lưu lượng memory bus của vòng lặp. |
| RSS | Memory resident của process theo định nghĩa OS. | Số byte heap JavaScript/Java thuần. |
| External/array buffers | Các vùng memory ngoài heap managed hoặc thuộc buffer API. | Mọi vùng đang được touch trong query hiện tại. |
| GC pause | Thời gian thu hồi bộ nhớ. | Chỉ phát sinh vì “scan nhiều cột”. |

Trong Node.js, `process.memoryUsage()` có các trường như `rss`, `heapUsed`, `external` và `arrayBuffers` (tùy phiên bản/runtime). **Không cộng máy móc `external + arrayBuffers`** vì array buffers có thể đã được tính trong external; còn RSS bao gồm nhiều loại resident memory.

Nếu muốn biết **peak memory**, đo theo timeline/sampling hoặc profiler; `memoryUsage()` tại cuối query **không bảo đảm đã ghi nhận đỉnh** trong khi object trung gian còn sống.

## 26. ECS: quét chunk nào, cột nào và entity nào?

Trong Entity–Component–System (ECS), một system chuyển động chỉ cần:

~~~text
Position { x, y }
Velocity { vx, vy }
~~~

Nhưng world còn có:

~~~text
Health, Inventory, Sprite, Name, AIState,
AudioSource, NetworkReplica, ...
~~~

Một ECS tổ chức theo archetype có thể đặt những entity cùng tập component vào chunk. System truy vấn những archetype **có cả Position và Velocity**; sau đó chỉ truy cập các cột liên quan.

~~~mermaid
flowchart LR
    A["World nhiều archetype"] --> B{"Có Position + Velocity?"}
    B -->|Không| C["Bỏ archetype/chunk"]
    B -->|Có| D["Lấy cột Position, Velocity"]
    D --> E["Lọc trạng thái/từng entity nếu cần"]
    E --> F["Kernel chuyển động theo batch"]
~~~

### Các counter hợp lý

| Counter | Ý nghĩa |
| --- | --- |
| `archetypesChecked` | Số archetype xem xét khi tạo/đọc query plan. |
| `matchingArchetypes` | Số archetype phù hợp component signature. |
| `chunksVisited` | Số chunk thực sự đi qua. |
| `entitiesExamined` | Entity phải đánh giá predicate ở mức hàng. |
| `entitiesUpdated` | Entity thật sự được cập nhật. |
| `componentsAccessed` | Những cột/component cần cho kernel. |
| `componentPayloadBytes` | Tính theo kiểu và số phần tử được truy cập ở mức logic. |

**Không gộp tất cả thành “ECS scanned bytes”**. Quét archetype metadata, quét entity rows và đưa cache lines vào CPU là ba công việc khác nhau.

### Chi phí không xuất hiện trong một vòng quét nóng

Nếu hệ duy trì một nhóm `ActiveMovement` để không lọc `isActive` mỗi frame, cần đo thêm:

- Chi phí thêm/bớt component khi active thay đổi.
- Entity migration giữa archetypes/chunks.
- Cập nhật persistent ID → runtime handle → row.
- Fragmentation, compaction, số vùng bộ nhớ nhỏ.
- Cache query kế hoạch bị vô hiệu hóa khi cấu trúc world đổi.

Một hệ có `entitiesExamined/entitiesUpdated` gần 1 có thể vẫn chậm nếu việc duy trì nhóm active **đắt hơn nhánh lọc đã bỏ**.

## 27. ECS: một ví dụ đo tỷ lệ “quét tất cả” và “chỉ quét nhóm phù hợp”

Giả sử:

- World có 1.000.000 entity.
- 250.000 entity có `Position+Velocity`.
- Trong đó 100.000 entity đang active.
- Mỗi entity active cần đọc `x/y/vx/vy`: bốn số `float32`, tức 16 byte payload.

Nếu một thuật toán quét **mọi entity với một record logic rộng 128 byte**, mô hình payload:

\[
B_{\text{naive}}=1{,}000{,}000\times128
=128{,}000{,}000\text{ byte}.
\]

Nếu ECS chỉ duyệt 250.000 entity có component phù hợp, cần xét tối thiểu state active và có thể đọc bốn giá trị của các entity active. Trong một thiết kế cột minh họa:

\[
B_{\text{specialized}}
=250{,}000\times1+100{,}000\times16
=1{,}850{,}000\text{ byte},
\]

với **1 byte active flag cho mỗi entity phù hợp** và chỉ đọc bốn cột sau khi lọc, bỏ qua mọi metadata/chunk overhead. Đây là **mô hình lý tưởng** về payload, không là byte traffic thực.

### Tại sao không công bố “69× nhanh hơn”?

\[
\frac{128{,}000{,}000}{1{,}850{,}000}\approx69.19
\]

là tỷ lệ của **hai giả định byte accounting khác nhau**. Nó **không** chứng minh CPU nhanh hơn 69 lần. Một bên có thể không thật sự đọc mọi byte record, cache lines có granularity riêng, và bên ECS còn có query/migration/batch overhead. Benchmark end-to-end cùng semantics mới cho biết lợi ích.

Để đo đúng:

1. Đếm entity hợp lệ và được cập nhật.
2. So kết quả `Position` theo persistent ID.
3. Profile cache/DRAM/CPU của kernel.
4. Đo thêm chi phí duy trì archetypes/index và chuyển component.
5. Thử tỷ lệ active thay đổi theo thời gian.

## 28. SIMD: giảm byte lãng phí hay chỉ xử lý byte nhanh hơn?

SIMD có thể áp nhiều phép toán trên nhiều phần tử song song. Nó **không bắt buộc làm giảm tổng byte đọc**: một phép cộng `Float32Array` dùng SIMD vẫn có thể phải đọc từng giá trị đầu vào và ghi từng giá trị đầu ra.

Những trường hợp SIMD giúp giảm byte lãng phí:

- Layout SoA làm nhiều giá trị **cần thiết** nằm cạnh nhau trong cache line.
- Mask/selection tránh vật chất hóa object per-element.
- Kernel xử lý batch mà không cần unpack/repack trung gian.

Những trường hợp SIMD **không** giảm byte:

- Cùng dữ liệu đã được lưu liên tiếp, chỉ thực hiện phép tính bằng lệnh vector thay scalar.
- Kernel vẫn đọc mọi giá trị và ghi mọi output theo hợp đồng.
- Giá trị được nạp từ cache nhiều lần; giảm cycles nhưng không thay DRAM traffic rõ ràng.

### Tail và mask

Nếu một vòng xử lý từng nhóm 8 phần tử mà N không chia hết cho 8, phần cuối cần xử lý đúng bằng scalar/tail mask. Đo `N=7,8,9,15,16,17` có thể phát hiện overhead/tình huống bỏ sót.

Không diễn giải một **load vector rộng** thành 100% byte hữu ích nếu mask chỉ chọn một lane; cũng không coi “vector rộng hơn” là bandwidth efficiency cao hơn. Cần biết **lane utilization, memory accesses và kết quả được giữ**.

## 29. Đừng quên ghi dữ liệu: write traffic cũng có khuếch đại

Chủ đề “quét so với sử dụng” thường tập trung reads, nhưng một hệ cập nhật nhiều field có thể bị chi phối bởi writes.

Ví dụ:

~~~cpp
for (std::size_t i = 0; i < n; ++i) {
    x[i] += vx[i] * dt;
}
~~~

Kernel đọc `x` và `vx`, rồi ghi `x`. Payload logic:

- 8 byte `x` đọc.
- 8 byte `vx` đọc.
- 8 byte `x` ghi.

Đó là **24 byte payload accesses/phần tử** theo source-level model, nhưng **không phải 24 byte DRAM/phần tử**. CPU có cache và write policies; một store miss có thể kích hoạt **read-for-ownership/write-allocate**, và dirty lines có thể được ghi trả sau. Tùy workload, số byte DRAM có thể khác mô hình.

### False sharing: đúng dữ liệu nhưng nhiều coherence traffic

Hai worker có thể ghi **hai biến khác nhau** nhưng cùng cache line. Cache-coherence protocol có thể di chuyển ownership của line giữa các lõi, gây traffic không đóng góp vào dữ liệu hữu ích của worker kia.

~~~text
Một cache line:
  counterWorkerA | counterWorkerB
          A ghi       B ghi

Hai worker sửa hai biến logic độc lập,
nhưng line ownership có thể đổi qua lại.
~~~

**False sharing không nhất thiết là data race**, và không thể kết luận chỉ bằng số biến. Để chẩn đoán, cần workload đa luồng thực, memory layout, counters/profiler phù hợp và benchmark thử padding/chia vùng — giữ nguyên semantics.

## 30. Nén dữ liệu: ít byte từ storage vẫn có nhiều byte decode

Một file cột có:

~~~text
Compressed bytes on disk: 40 MB
Decompressed logical payload: 200 MB
Result bytes: 8 MB
~~~

Nếu query phải giải nén một block lớn rồi chỉ dùng một phần:

- Disk/network bytes có thể **nhỏ**, vì nén tốt.
- CPU/decompression memory writes có thể **lớn**, vì khôi phục cả block.
- Cache traffic có thể vẫn lớn dù dữ liệu cuối nhỏ.

**Đừng coi 200/40=5× là scan amplification thừa.** Đó có thể là **compression ratio** (dữ liệu giải nén so với nén). Để tìm “byte thừa”, cần xác định trong 200 MB đó có bao nhiêu cột/row thực sự cần và có cơ chế skip giải nén block hay không.

### Ba con số nên báo cáo

1. **Compressed bytes fetched** từ source.
2. **Decompressed/decoded bytes produced** ở runtime.
3. **Projected/selected bytes consumed** bởi operator tiếp theo.

Nếu có 40 MB fetched, 200 MB decoded và 8 MB selected, một tối ưu **late materialization** có thể giảm decoded bytes dù compressed fetch giữ nguyên. Điều này có thể giảm CPU và peak memory ngay cả khi disk throughput không thay đổi.

## 31. Network: giảm result bytes chưa đủ nếu server còn scan lớn

Một dịch vụ trả về 20 khách hàng:

~~~text
Database:
  Scan 10 triệu đơn
  Aggregate thành 20 nhóm

Network:
  Gửi 20 nhóm × vài trường
~~~

Network bytes có thể rất nhỏ nhưng DB vẫn dùng nhiều CPU/I/O. Một phiên bản khác kéo toàn bộ 10 triệu đơn về ứng dụng rồi aggregate ở client làm network bytes và object allocations lớn hơn.

### Hai lựa chọn, hai nơi tốn tài nguyên

| Chiến lược | Chỗ giảm traffic | Chỗ có thể còn đắt |
| --- | --- | --- |
| Aggregate tại DB | Network và app-side decode. | DB scan, grouping, sort/spill. |
| Đẩy filter/projection vào storage | Có thể giảm rows/cột trước network và operator nặng. | Storage engine vẫn có thể cần pages/index. |
| Đưa hết rows về app | Không bảo đảm giảm gì; có thể hữu ích khi app có thuật toán đặc biệt. | Network, serialization, heap, GC. |

Không được chỉ xem **response payload = 2 KB** rồi kết luận query nhẹ. Cần quan sát **operator scan bytes, cardinality nhóm, spill, latency và nguồn nghẽn**.

### Retry và paging có thể làm byte đi nhiều lần

Một API trả 100 rows mỗi trang có thể làm backend chạy lại cùng một scan lớn ở từng trang nếu không có kế hoạch paging/cursor thích hợp. Tổng byte quét qua **cả phiên người dùng** có thể lớn hơn nhiều so với một request. Khi chẩn đoán, chọn scope:

- Per request.
- Per page.
- Per session.
- Per workflow hoàn chỉnh.

**Không so bytes/request giữa hai giải pháp nếu một bên cần 100 requests để đạt cùng kết quả.**

## 32. Disk I/O, page cache và “đã đọc từ đâu?”

File I/O thường đi qua nhiều lớp:

~~~text
Application read()
    |
    v
OS page cache (hit / miss)
    |
    v
Filesystem + block layer
    |
    v
SSD/HDD hoặc network filesystem
~~~

Nếu `read()` trả 1 MB dữ liệu, **không nhất thiết SSD đã đọc 1 MB** trong lần gọi đó: byte có thể nằm trong OS page cache. Nếu ứng dụng chỉ đọc 8 byte từ một file được memory map, OS có thể fault/map một page; độ lớn phụ thuộc nền tảng.

### Page-level read amplification

Giả sử cần 100 byte rải ở 10 page khác nhau, page size minh họa 4 KiB. Nếu 10 page phải được nạp đầy đủ, physical page payload có thể là:

\[
10\times4096=40{,}960\text{ byte}.
\]

Tỷ lệ so với 100 byte ứng dụng cần là 409,6×, **trong mô hình page nạp một lần**. Nhưng nó không cho biết tổng byte SSD thực tế trong mọi filesystem/cache và không khẳng định đây là công việc thừa có thể tránh hoàn toàn: granularity page là một ràng buộc hệ thống.

**Điểm phân tích:** dữ liệu nhỏ nhưng rải rác trên nhiều page có thể tốn I/O và page faults hơn dữ liệu lớn nhưng liên tiếp. Cần đo locality, pages touched, reuse và cấu trúc index.

## 33. Arithmetic intensity và vị trí bottleneck

Một kernel quét dữ liệu có thể bị giới hạn bởi:

- **Compute throughput:** CPU phải thực hiện nhiều phép toán.
- **Memory bandwidth:** phải chuyển nhiều byte so với số phép toán.
- **Latency:** truy cập ngẫu nhiên, phụ thuộc chuỗi pointer hoặc thiếu memory-level parallelism.

**Arithmetic intensity** thường được mô tả là số phép toán trên mỗi byte traffic ở một tầng phù hợp:

\[
I=\frac{\text{floating-point operations}}
{\text{bytes transferred at chosen memory level}}.
\]

Trong một mô hình **roofline** đơn giản:

\[
P\ \le\
\min\left(P_{\text{peak}},\ I\times B_{\text{bandwidth}}\right).
\]

Trong đó:

- `P` là throughput phép tính thực đạt được.
- `P_peak` là giới hạn compute tương ứng.
- `I` là arithmetic intensity theo **cách đo byte nhất quán**.
- `B_bandwidth` là băng thông tương ứng cùng tầng.

**Không đặt bytes returned của API vào mẫu số rồi dùng DRAM bandwidth ở vế phải.** Đây là hai tầng khác nhau, làm mô hình mất ý nghĩa.

### Tại sao giảm logical scan không luôn giảm latency?

Nếu kernel đã **compute-bound**, giảm một ít byte có thể ít tác động. Nếu kernel **memory-bound**, column pruning/SoA có thể tạo lợi ích lớn. Nếu bottleneck là **pointer-chasing latency**, giảm số byte tổng chưa chắc giải quyết chain of dependencies.

Một phép đo tốt kết hợp **bytes, cycles, bandwidth, allocations và thời gian**, thay vì chỉ dựa một ratio.

## 34. Mô hình thời gian để phân biệt các nguyên nhân

Một mô hình xấp xỉ:

\[
T_{\text{total}}
=T_{\text{scan}}+T_{\text{filter}}+T_{\text{decode}}
+T_{\text{aggregate}}+T_{\text{serialize}}+T_{\text{sync}}.
\]

Mô hình cộng này **chỉ mang tính khái niệm**: hệ pipeline thực có thể chồng lấp CPU và I/O, nên các giai đoạn không nhất thiết cộng tuyến tính như một thực thi tuần tự.

Với kernel giới hạn băng thông:

\[
T_{\text{memory}}
\gtrsim\frac{B_{\text{traffic}}}
{BW_{\text{effective}}},
\]

với `B_traffic` là byte thật đi qua tầng đang giới hạn và `BW_effective` là throughput bền vững tại tầng đó. Dấu `\gtrsim` là gợi ý một **cận dưới gần đúng** trong mô hình đơn giản; không đủ tính toàn bộ latency.

### Chi phí khởi tạo của tối ưu

Nếu ta phải chuyển dữ liệu sang layout cột mỗi lần chạy:

\[
T_{\text{new}}=
T_{\text{convert}}+T_{\text{kernel,new}}.
\]

So với:

\[
T_{\text{old}}=T_{\text{kernel,old}}.
\]

Chỉ đáng chuyển trong phạm vi đó khi:

\[
T_{\text{convert}}+T_{\text{kernel,new}}
<T_{\text{kernel,old}}
\]

với điều kiện tính đúng, latency và ngân sách memory đều được đáp ứng. Nếu cùng layout mới được tái sử dụng `K` lần:

\[
T_{\text{new per use}}
=\frac{T_{\text{convert}}}{K}
+T_{\text{kernel,new}}.
\]

**K là số lần tái sử dụng thật**. Nếu dữ liệu bị mutate khiến SoA phải rebuild liên tục, không được chọn K lớn theo kỳ vọng không có bằng chứng.

## 35. Quy trình chẩn đoán có thể lặp lại

Một quy trình tốt không bắt đầu bằng việc đổi tất cả dữ liệu sang SoA. Nó bắt đầu bằng **một điểm nghẽn có thể đo** và một giả thuyết có thể kiểm tra.

~~~mermaid
flowchart TD
    A["Chọn workload và hợp đồng kết quả"] --> B["Đo baseline end-to-end"]
    B --> C["Gắn counters theo đúng tầng"]
    C --> D["Phân tích rows, columns và bytes"]
    D --> E{"Giả thuyết traffic thừa?"}
    E -->|Chưa đủ bằng chứng| F["Bổ sung profile/tracing"]
    F --> D
    E -->|Có| G["Đổi đúng một yếu tố"]
    G --> H["Test semantic equivalence"]
    H --> I["Đo lại cùng workload"]
    I --> J["So thời gian, bytes, CPU, RSS"]
    J --> K["Quyết định giữ, điều chỉnh hoặc rollback"]
~~~

### Bước 1 — Khóa hợp đồng

Ghi rõ:

- Tập hàng/ID nào phải được xử lý.
- Predicate nào được áp, quyền truy cập nào được bảo vệ.
- Trường nào tham gia phép tính, trường nào cần validation.
- Kết quả có thứ tự hay là một tập theo ID.
- Kiểu số, đơn vị và độ chính xác.
- Có side effects, audit, transaction hay không.

Không được “tăng hiệu suất sử dụng byte” bằng cách **bỏ validation bắt buộc** hoặc loại những hàng có ý nghĩa.

### Bước 2 — Đo baseline ở đường đi đầy đủ

Đo cả thời gian và các tầng:

- Workload ID / query ID / batch ID, thời gian cửa sổ.
- Rows examined, rows retained, output rows.
- Cột dữ liệu và byte payload cần cho predicate/value.
- Actual bytes read/decoded/returned nếu engine cung cấp.
- CPU cycles, I/O, allocations, peak RSS và GC khi liên quan.
- Latency p50/p95/p99 và throughput theo tải phù hợp.

### Bước 3 — Đặt giả thuyết cụ thể

Ví dụ:

> “Trong query này, hơn 80% decoded payload là metadata không xuất hiện trong phép tính. Nếu projection được đưa xuống scanner, decoded bytes và allocations sẽ giảm mà kết quả không đổi; thời gian end-to-end có thể giảm nếu decode đang nằm trên critical path.”

Giả thuyết này có **điều kiện bác bỏ**:

- Byte counters không giảm như kỳ vọng.
- Thời gian không giảm vì bottleneck khác.
- Kết quả semantic mismatch.
- Peak memory hoặc chi phí index tăng vượt ngân sách.

### Bước 4 — Thay đúng một yếu tố

Các ví dụ thay đổi đơn:

- `SELECT *` → projection.
- Late materialize một cột text lớn.
- Group-by tại DB thay vì chuyển rows sang app.
- Quét hai cột SoA thay vì array of wide records.
- Duyệt only-matching ECS archetypes.
- Gộp `filter` và `aggregate` mà không tạo mảng trung gian.

Đổi quá nhiều thứ cùng lúc gây khó **quy trách nhiệm** khi số liệu thay đổi.

### Bước 5 — Kiểm tra và đo lại

Sử dụng cùng snapshot/dataset hoặc cùng phương pháp lấy mẫu có kiểm soát; chạy:

1. Unit và property tests so kết quả theo ID.
2. Baseline và candidate với cùng cấu hình môi trường.
3. Nhiều lượt đo/fork/process, ghi biến thiên.
4. Counter theo đúng tầng, không tổng hợp mơ hồ.
5. End-to-end latency/throughput và memory peak.

Kết quả cuối phải trả lời **cả “có giảm byte thừa không?” và “có cải thiện sản phẩm không?”**.

## 36. Ma trận thực nghiệm: chọn nhiều phân bố dữ liệu

Độ hữu ích của projection và lọc sớm phụ thuộc vào **selectivity, độ rộng hàng, số cột được dùng, kích thước batch và tính cục bộ**.

| Biến | Các trường hợp nên thử | Vì sao quan trọng? |
| --- | --- | --- |
| `N` số hàng | 0, 1, 4K, 64K, 1M, nhiều triệu nếu tài nguyên cho phép. | Loop overhead, cache resident, DRAM bound. |
| Tỷ lệ chọn | 0%, 1%, 10%, 50%, 90%, 100%. | Số value rows phải đọc; chi phí branch/mask. |
| Độ rộng record | 24, 64, 256, 1024 byte, có/không BLOB. | Khả năng tránh trường lạnh. |
| Cột cần | 1, 2, 8, gần như tất cả. | Khi nào SoA/projection thực sự giúp. |
| Mức phân tán | Hàng được chọn liên tiếp hay rời rạc. | Sequential vs random/gather, page/line utilization. |
| Distribution | Đồng đều, hot key, skew mạnh. | Group cardinality, cache, branch. |
| Loại nguồn | Đã có trong RAM, disk, file nén, network. | Tầng bottleneck khác nhau. |
| Concurrency | 1 worker, nhiều worker, contention. | Coherence, ownership, merge/copy. |
| Batch | 1, 31, 32, 33, 4096 và quanh boundary. | Setup/tail, selection buffer. |
| Reuse | Một lần quét hay lặp nhiều frame. | Khấu hao convert, cache residency. |

Một case có **0% selected** có thể giảm value loads rất mạnh nhưng vẫn phải đánh giá predicate hoặc index. Một case **100% selected** có thể khiến mask/selection vector thành overhead không đem lại lợi ích. Cần cả hai để hiểu ngưỡng chuyển chiến lược.

### Tránh benchmark sai nghĩa

- Không so ứng dụng AoS thực hiện validation/commit với SoA bỏ các bước đó.
- Không cho candidate dùng float32 trong khi baseline dùng float64 mà không định nghĩa sai số.
- Không thay input trong một bên bằng dữ liệu toàn số 0.
- Không đo một vòng lặp có kết quả bị JIT/compiler loại bỏ.
- Không lấy một lần chạy nhanh nhất làm bằng chứng.
- Không thêm logging per-element vào phiên bản có counters rồi lấy thời gian đó so với bản không instrument.

## 37. Một mẫu báo cáo chẩn đoán byte

Mẫu dưới đây **chỉ là biểu mẫu đề xuất**, không phải dữ liệu đã đo:

~~~text
Workload:
  Tính tổng PositionX + VelocityX*dt trên entity active.
  Cùng snapshot, cùng kiểu số và cùng output semantics.

Input:
  N = ...
  active rows = ...
  selected rows = ...
  stride/cột và type = ...

Logic:
  eager logical payload modeled = ... bytes
  conditional logical payload modeled = ... bytes
  selected value payload = ... bytes
  ratio = ... (định nghĩa rõ tử/mẫu)

Engine (nếu có):
  scanned rows / emitted rows = ... / ...
  blocks read/hit = ... / ...
  decoded bytes = ...
  result bytes = ...
  spill bytes = ...

CPU (nếu có):
  cycles/instructions = ...
  cache/DRAM traffic theo event được hỗ trợ = ...

Runtime:
  allocated bytes/request = ...
  peak RSS = ...
  GC time = ...

Latency:
  p50, p95, p99, throughput; N lần đo và độ biến thiên.

Correctness:
  golden + semantic equality theo ID = PASS/FAIL.

Kết luận:
  Byte giảm tại tầng nào?
  End-to-end có tốt hơn không?
  Cost của conversion/index/migration có đáng không?
~~~

### Một kết luận đúng mẫu

> “Trên workload A, phiên bản chiếu cột làm giảm logical decoded payload và allocations so với baseline; số block read của DB không thay đổi đáng kể do truy cập page theo hàng. End-to-end latency giảm trong điều kiện đã đo. Chúng tôi chưa khẳng định DRAM traffic giảm vì không có PMU counters phù hợp.”

Đây là cách kết luận **có phạm vi và bằng chứng**, tránh tuyên bố một tỷ lệ “10× ít byte” như thể nó là “10× nhanh hơn CPU”.

## 38. Những sai lầm chẩn đoán thường gặp

| Sai lầm | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Gọi `N×sizeof(record)` là byte SSD đọc. | Storage có page, compression, cache và index. | Ghi “modeled logical payload”; đo physical I/O riêng. |
| Gọi số lệnh load 8 byte là số cache-line reads. | Granularity cache khác lệnh load. | Dùng PMU/profiler với định nghĩa event. |
| Gọi mọi cache miss là DRAM miss. | Có các tầng cache và prefetch. | Chọn event đúng level; kiểm tra hardware docs. |
| Cộng DB buffer hits, disk bytes và network bytes. | Đếm nhiều lần cùng dữ liệu ở những tầng. | Báo từng metric riêng theo flow. |
| Chia bytes scanned cho result payload 8 byte rồi gọi phần dư vô ích. | Predicate/aggregation cần xét nhiều dữ liệu. | Dùng computation payload và định nghĩa phạm vi. |
| Đếm `SELECT *` là “đọc mọi byte BLOB” mặc định. | Giá trị có thể lưu ngoài hàng/lazy access. | Đo actual plan/result/LOB access. |
| Coi `column pruning` luôn giảm disk I/O. | Row store có thể phải đọc cùng page. | Phân biệt disk, decoded, network. |
| Coi `SoA` luôn tăng cache efficiency. | Kernel có thể cần hầu hết field hoặc truy cập gather. | So working set và actual access pattern. |
| Đếm `subarray` nhỏ như allocation nhỏ. | View có thể giữ backing buffer lớn. | Xem retained memory và lifetime. |
| Chỉ đo cuối hàm mà gọi là peak RAM. | Buffer tạm đã được thu hồi. | Heap timeline/high-water profiler. |
| `cache-misses×64` là DRAM bytes chính xác. | Event/architecture không bảo đảm. | Dùng counters hỗ trợ tầng mong muốn. |
| Chỉ nhìn rows returned. | DB có thể quét triệu rows và group. | Xem rows examined và plan operators. |
| Lọc trước nhưng làm đổi `LEFT JOIN`/`HAVING`/`LIMIT`. | Thay semantics, không phải tối ưu hợp lệ. | Test semantic equivalence, kiểm tra luật đại số. |
| Giảm read bytes bằng cách bỏ validation tenant. | Phá bảo mật/contract. | Giữ kiểm tra tại ranh giới có thẩm quyền. |
| Thay exact sum bằng approximate không công bố. | Thay chất lượng output. | Chỉ dùng approximation khi hợp đồng cho phép. |
| Dùng byte ratio làm speedup. | CPU, I/O, overhead và concurrency không tuyến tính. | Đo thời gian và profiler riêng. |
| Benchmark DCE khiến candidate “siêu nhanh”. | Code bị bỏ vì output không dùng. | Consume/verify output đúng granularity. |
| Chỉ đo microbenchmark kernel. | Bỏ chi phí convert, allocate, GC, sync. | End-to-end + kernel-only. |

## 39. Bài tập vận dụng

### Bài tập 1 — Phân biệt các loại byte

Một ứng dụng đọc tệp nén 20 MB, giải nén thành 100 MB dữ liệu cột, dùng 8 MB để tính toán rồi xuất 100 byte kết quả.

**Yêu cầu:** Hãy gọi đúng tên bốn lượng byte, không cộng chúng thành một tổng “scanned”.

**Định hướng:** Compressed fetched = 20 MB; decoded/uncompressed payload = 100 MB; selected computation payload = 8 MB theo định nghĩa bài toán; result payload = 100 byte. Muốn biết thừa bao nhiêu, cần xác định giải nén cả block có bắt buộc hay không.

### Bài tập 2 — Payload AoS và SoA

Một record rộng 128 byte; kernel chỉ cần hai số `double` 8 byte. Có 1 triệu record. Trong mô hình **full-record materialization** và **hai cột dense**, logical payload lần lượt là bao nhiêu?

**Đáp án:** `128×1.000.000 = 128.000.000` byte và `16×1.000.000 = 16.000.000` byte; tỷ lệ 8×. **Không được gọi là speedup hoặc byte DRAM đo thực**.

### Bài tập 3 — Chọn hàng theo hai predicate

`N=2.000.000`; mỗi hàng đọc status 1 byte. Có 100.000 active, trong đó 20.000 đạt ngưỡng x. Đọc x/vx kiểu double 8 byte theo pipeline conditional. Tính byte payload logic.

**Đáp án:**

\[
B=2{,}000{,}000\times1
+100{,}000\times8+20{,}000\times8
=2{,}960{,}000\text{ byte}.
\]

Nếu materialize ID+status+x+vx cho mọi hàng, payload `N×21=42.000.000` byte. Tỷ lệ mô hình khoảng `42/2.96≈14.19×`, không có nghĩa latency giảm cùng tỷ lệ.

### Bài tập 4 — Có còn cần đọc status của hàng bị loại?

Một phép SUM chỉ tính đơn paid. Kết quả chỉ chứa một `double`. Có thể nói “chỉ cần đọc 8 byte” không?

**Đáp án:** Không. Để biết những đơn nào paid, phải áp điều kiện status theo một chiến lược (quét, index, metadata...). Result bytes khác computation/scan bytes.

### Bài tập 5 — Cache line 64 byte

Giả sử cache line 64 byte; mỗi line trong AoS mang một giá trị x 8 byte được dùng, các byte khác không cần cho kernel. Tính tỷ lệ hữu ích theo cache line.

**Đáp án:** `8/64=12,5%` trong mô hình. Không suy tổng DRAM traffic từ tỷ lệ này nếu chưa biết cache reuse/prefetch và vị trí dữ liệu.

### Bài tập 6 — Một cột nhưng cùng số page

Hai SQL query trên row store: `SELECT *` và `SELECT amount_cents`; cả hai dùng cùng filter và scan cùng lượng page từ storage, nhưng query thứ hai trả ít byte hơn qua mạng.

**Câu hỏi:** Có phải projection vô ích không?

**Đáp án:** Không. Projection có thể giảm network, serialization, client memory/GC dù disk page reads không đổi. Phải đo từng tầng.

### Bài tập 7 — Hit và read trong PostgreSQL

Plan báo nhiều `shared hit` và ít `shared read`. Có thể kết luận hầu hết dữ liệu đã được đọc từ SSD ngay trong query này không?

**Đáp án:** Không. `shared hit` là block đã có trong shared buffers; `read` không nhất thiết tương đương SSD vật lý vì OS page cache và hệ lưu trữ. Cần hiểu định nghĩa metric.

### Bài tập 8 — Index scan vs table scan

Một predicate trả 95% hàng của bảng nhỏ. Lập chỉ mục sẽ chắc chắn giúp giảm I/O và latency chứ?

**Đáp án:** Không. Index traversal và truy cập nhiều page rải rác có thể đắt hơn sequential scan. Đo plan và môi trường đại diện.

### Bài tập 9 — Selection buffer giữ RAM

Một engine tạo `Uint32Array(1_000_000)`, chỉ 10 hàng đạt filter và trả `subarray(0,10)`. Vì sao RAM có thể vẫn giữ một buffer lớn?

**Đáp án:** `subarray` là view chia sẻ backing buffer. Giữ view có thể giữ cả buffer dài một triệu phần tử; dùng batch-sized buffer/copy nhỏ nếu cần giữ lâu.

### Bài tập 10 — ECS: cập nhật active component

ECS có 500.000 entity, chỉ 20.000 active. Chuyển active entity sang archetype riêng có thể giúp quét ít hàng, nhưng 10.000 entity đổi active mỗi frame. Bạn cần đo những gì?

**Định hướng:** Rows/chunks skipped; bytes logic/physical; migration count, bytes copied, index updates, cache misses, frame latency và kết quả đúng theo ID. Không chỉ dùng `20.000/500.000` để kết luận.

### Bài tập 11 — SIMD làm nhanh nhưng bytes không đổi

Hai kernel scalar và SIMD cùng đọc và ghi mọi phần tử của ba cột primitive. SIMD chạy nhanh hơn; điều đó có chứng minh bytes scanned giảm không?

**Đáp án:** Không. SIMD có thể tăng compute throughput với byte traffic tương tự. Đo byte counters riêng; xem code vector hóa nếu cần chứng minh cơ chế.

### Bài tập 12 — Count của nhiều tầng

Ứng dụng báo `500 MB logical payload`, profiler báo `3 GB cache-level accesses` và storage báo `80 MB physical reads`. Có mâu thuẫn không?

**Đáp án:** Không nhất thiết. Cùng dữ liệu có thể được truy cập nhiều lần ở cache, storage có nén hoặc cache hit. Cần đặt đúng scope và ý nghĩa event.

### Bài tập 13 — Tính chi phí conversion

Kernel cũ chạy 12 ms. Kernel SoA chạy 4 ms nhưng chuyển layout tốn 9 ms mỗi lần. Với một lần sử dụng thì lựa chọn nào nhanh hơn? Với K=3 lần tái sử dụng cùng layout, tổng thời gian nào nhỏ hơn (bỏ qua các khoản khác)?

**Đáp án:** Một lần: SoA 13 ms, chậm hơn 12 ms. Ba lần: SoA 9+3×4=21 ms, cũ 3×12=36 ms; SoA nhanh hơn trên phạm vi này nếu dữ liệu đủ ổn định để reuse và conversion chỉ làm một lần.

### Bài tập 14 — BLOB ngoài hàng

Một bảng có `document_blob` lớn; truy vấn chỉ đọc `status` và `amount`. Vì sao không thể mặc định tính `sizeof(blob)×rows` thành bytes từ disk?

**Định hướng:** BLOB có thể nằm ngoài hàng, được lazy fetch hoặc không được materialize; cần plan và I/O counters theo hệ lưu trữ thực.

### Bài tập 15 — Validation không thuộc output

Một báo cáo tổng hợp theo tenant, nhưng phiên bản tối ưu bỏ kiểm tra tenant vì không xuất `tenant_id`. Byte giảm; đây có phải tối ưu hợp lệ?

**Đáp án:** Không nếu tenant là ràng buộc phân quyền/đầu vào. Dữ liệu bắt buộc cho security vẫn là computation/validation payload dù không xuất trong result.

### Bài tập 16 — Result payload và aggregation

Một query trả tám byte tổng của 10 triệu rows. Tỷ số “bytes scan / 8” rất lớn. Bạn có thể suy từ đó phần lớn scan là vô ích không?

**Đáp án:** Không. Phép tổng thường cần xem nhiều giá trị; số byte kết quả không thể làm mẫu số cho mọi mục tiêu tối ưu. Hãy phân biệt predicate/key/value bytes bắt buộc và field lạnh bị đọc thừa.

### Bài tập 17 — False sharing

Hai worker cập nhật hai bộ đếm khác nhau nhưng nằm cùng cache line. Không có lỗi logic. Vì sao latency vẫn có thể tăng?

**Định hướng:** Coherence/line ownership có thể di chuyển giữa các CPU, gây traffic bổ sung. Thử bố trí tách line và đo counters/latency trong workload đa luồng thật.

### Bài tập 18 — Benchmark end-to-end

Một microbenchmark cho thấy SoA kernel giảm 30% thời gian, nhưng throughput dịch vụ không đổi. Những nguyên nhân nào đáng kiểm tra?

**Định hướng:** Tỷ trọng kernel nhỏ, serialize/copy/convert, GC, I/O, contention hoặc phần khác trên critical path. Đo end-to-end, allocations, queueing, memory peak và dùng Amdahl để đánh giá.

### Bài tập 19 — Bài tập thực nghiệm Node.js

Chạy `scan-diagnostics.mjs` với:

1. Thay tỷ lệ active từ khoảng 20% thành 100%.
2. Thay `THRESHOLD` để chọn gần 0%, 50%, 100% trong nhóm active.
3. Thay N từ vài nghìn sang hàng trăm nghìn, khi tài nguyên cho phép.
4. Ghi `rowsActive`, `rowsSelected`, `eagerPayloadBytes`, `conditionalPayloadBytes` và thời gian trung vị cho mỗi trường hợp.

**Câu hỏi:** Quan hệ giữa ratio logical bytes và ratio thời gian có tuyến tính không? Vì sao?

**Định hướng:** Không bắt buộc. Object allocations, GC, branch prediction, JIT, cache, overhead call và memory bandwidth không thay đổi tuyến tính theo byte payload mô hình.

### Bài tập 20 — Lập kế hoạch chẩn đoán sản xuất

Một dịch vụ có p95 chậm, `SELECT *`, 2 triệu rows examined và chỉ 100 rows returned. Hãy đề xuất quy trình đo trước khi sửa.

**Định hướng:** Xác định query/contract/tenant; lấy plan, rows examined/filtered, bytes response, network, buffer hits/reads, decoded/allocated bytes, spill và latency; tạo giả thuyết projection/filter/index; so kết quả và đo lại. Không tự khẳng định bottleneck chỉ từ 100 rows returned.

## 40. Checklist: đã đo dữ liệu quét và dữ liệu thực sự sử dụng đúng chưa?

1. **Đã xác định workload và scope chưa?** Per query, frame, batch, request hay cả session?
2. **“Scanned” nghĩa là gì?** Rows examined, logical column bytes, decoded bytes, cache, DRAM, disk hay network?
3. **“Used” nghĩa là gì?** Result payload, value payload, predicate/key data hay dữ liệu phải kiểm tra theo hợp đồng?
4. **Có đếm phần bắt buộc cho security/validation không?** Tenant, schema, ID, checksum và quan hệ có được bảo vệ?
5. **Tử và mẫu cùng tầng không?** Không chia bytes returned cho DRAM traffic rồi gọi là cache utilization.
6. **Có xử lý mẫu số bằng 0 không?** Không báo ratio vô nghĩa cho tập rỗng.
7. **Đã đo N, active, selected, U distinct keys chưa?** Cardinality trung gian có được ghi?
8. **Có phân biệt projection và predicate không?** Loại cột khác loại hàng; có thể cần cả hai.
9. **Actual physical plan đã được xem chưa?** Index, seq scan, partition pruning, row group skipping, spill?
10. **Có tính compression/decompression không?** Compressed bytes khác uncompressed/decoded.
11. **Có tính page/cache-line granularity không?** Logical 8-byte load khác DRAM/cache traffic.
12. **Có phân biệt allocated, retained, RSS và memory bandwidth không?** Không cộng metric chồng lấp.
13. **Có tính writes và coherence không?** Read-for-ownership, dirty lines, false sharing khi phù hợp?
14. **Đã đo lifetime của buffer chưa?** Selection views, backing arrays và output queue có bị giữ dài hơn cần?
15. **Đã xét AoS/SoA/ECS đúng access pattern chưa?** Hệ có đọc ít cột hay cần đầy đủ record?
16. **Có benchmark nhiều kích thước/selectivity không?** 0%, 100%, quanh chunk tail, cache regimes?
17. **Instrumentation có làm méo timing không?** Có tách counting pass và measured pass khi cần?
18. **Đã chứng minh semantics đúng chưa?** Cùng ID, output, precision, ordering và side effects?
19. **Có đo kernel-only và end-to-end không?** Conversion, GC, I/O và commit có được tính đúng?
20. **Kết luận giới hạn ở những gì thực sự đo chưa?** Không đổi byte ratio thành speedup nếu thiếu timing.

## 41. Tổng kết

- **“Đã quét” có nhiều tầng:** logical field loads, decoded bytes, cache-line traffic, DRAM transactions, disk reads và network bytes khác nhau. Không cộng hoặc chia chéo các chỉ số đó khi chưa nêu rõ định nghĩa.
- **“Thực sự sử dụng” phải theo hợp đồng:** dữ liệu phục vụ predicate, ID, validation và bảo mật cũng có thể bắt buộc dù không xuất trong result. Result payload nhỏ không chứng minh scan thừa.
- **AoS/SoA, row/column store và ECS** thay đổi cách dữ liệu được bố trí và truy cập. Đọc ít trường trong object lớn có thể lãng phí cache lines, nhưng không được mặc định CPU hoặc SSD đọc mọi byte của record.
- **Projection, predicate pushdown, late materialization và batch fusion** có thể giảm byte payload/logical work; lợi ích phụ thuộc storage engine, cache, tỷ lệ chọn và chi phí vật chất hóa.
- **Đo đúng tầng bằng đúng công cụ:** application counters cho hàng/stage logic, query plan cho DB, profiler/PMU cho CPU-memory, I/O counters cho storage và network metrics cho payload truyền.
- **Một chỉ số đơn lẻ không đủ:** kết hợp rows examined/selected, decoded bytes, allocations/peak memory, cycles/bandwidth, spill và latency end-to-end.
- **Byte giảm không bảo đảm thời gian giảm tương ứng:** compression, cache reuse, JIT, branches, index, conversion và synchronization có thể chi phối hiệu năng.
- **Luôn kiểm tra tính đúng:** không bỏ validation/tenant checks, không làm sai quan hệ ID, không biến phép toán chính xác thành approximate không được công bố.
- **Quy trình đáng tin cậy:** đo baseline → xác định byte thừa ở một tầng → đổi một yếu tố → test semantic equivalence → đo lại cả tầng bị tác động và toàn ứng dụng.

**Câu hỏi chốt:** Khi một truy vấn hoặc vòng lặp có kết quả rất nhỏ nhưng xử lý hàng triệu phần tử, bạn có thể chỉ rõ **byte nào là bắt buộc theo hợp đồng, byte nào do layout/plan buộc mang theo, số liệu được đo ở tầng nào, cách thay đổi để tránh byte thừa và bằng chứng rằng kết quả lẫn hiệu năng end-to-end đều được cải thiện** hay không?



