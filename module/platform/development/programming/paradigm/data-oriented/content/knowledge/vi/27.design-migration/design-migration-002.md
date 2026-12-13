# Chọn một đường xử lý có thể đo để chuyển đổi trước

Khi một ứng dụng đã phát triển nhiều năm theo hướng đối tượng, đề xuất “chuyển sang Data-Oriented Programming (DOP)” rất dễ bị hiểu thành việc viết lại toàn bộ mô hình domain, thay tất cả object bằng mảng, hoặc chuyển mọi hệ thống sang ECS. Cách làm đó tạo rủi ro lớn: phạm vi quá rộng, hành vi cũ khó đối chiếu, chi phí chuyển đổi tăng và không rõ phần nào thực sự cải thiện hiệu năng.

Một điểm bắt đầu tốt hơn là **chọn một đường xử lý cụ thể, có ranh giới dữ liệu rõ, có phép đo trước và sau, và có thể quay về cách cũ nếu không đạt mục tiêu**. Đó có thể là một batch tổng hợp số liệu, một vòng cập nhật trạng thái, bước lọc sự kiện, phép biến đổi dữ liệu hoặc một truy vấn có cấu trúc rõ. Thay vì cam kết “tái kiến trúc thành DOP”, ta cam kết một thay đổi nhỏ có **giả thuyết, hợp đồng, baseline, phép kiểm chứng và tiêu chí dừng**.

Bài thuộc chương **Chuyển đổi thiết kế** của module `DATA_ORIENTED_PROGRAMMING`. Phạm vi module là tư duy lấy dữ liệu làm trung tâm: biểu diễn rõ hợp đồng, giảm trạng thái biến đổi, tách xử lý khỏi mô hình dữ liệu; đồng thời nghiên cứu bố trí bộ nhớ, tính cục bộ, ECS, batch và SIMD để cân bằng tính dễ hiểu với hiệu năng. Khi chuyển đổi thiết kế, nguyên tắc ấy dẫn tới một câu hỏi thực dụng: **đường xử lý nào đủ quan trọng, đủ cô lập và đủ đo được để thực hiện thử nghiệm đầu tiên?**

Sau bài học, bạn có thể:

1. Phân biệt một **đường xử lý (processing path)** với một lớp, một bảng dữ liệu hoặc toàn bộ hệ thống.
2. Lập danh sách và chấm điểm các ứng viên theo tác động, khả năng đo, mức cô lập, rủi ro và khả năng rollback.
3. Xác định hợp đồng input/output, tính bất biến, trạng thái thiếu, ordering và side effects trước khi viết bản DOP.
4. Đo baseline trên workload đại diện, kể cả phân bố lệch và chi phí chuyển đổi layout.
5. Thử hai implementation Java 17: xử lý `List<Reading>` theo hàng và xử lý batch primitive theo cột, rồi so kết quả.
6. Thiết kế rollout theo **shadow → canary → mở rộng → loại bỏ bản cũ**, với tiêu chí Go/No-Go rõ.
7. Đánh giá hiệu năng **đầu cuối**, không chỉ tốc độ vòng lặp nóng.

## 1. Đường xử lý là gì và vì sao nên chọn một đường trước?

Trong bài này, **đường xử lý** là chuỗi các bước biến đổi một tập input xác định thành một output hoặc side effect xác định:

```text
Input → Validate/Decode → Transform/Filter/Aggregate → Output/Publish
```

Ví dụ, hệ thống telemetry có thể có nhiều đường xử lý:

| Đường xử lý | Input | Output | Tần suất | Đặc trưng |
| --- | --- | --- | --- | --- |
| Tính thống kê cảm biến mỗi phút | Các phép đo trong một phút | Tổng, đếm thiếu, đếm cảnh báo | Theo batch | Có thể tách thành hàm thuần, dễ kiểm tra. |
| Gửi cảnh báo tới khách hàng | Các cảnh báo cần phát | Email/push event | Sự kiện thời gian thực | Side effect, thứ tự, retry và idempotency phức tạp. |
| Lấy cấu hình thiết bị | ID thiết bị | Cấu hình | Theo request | Có thể bị giới hạn bởi DB/network hơn là layout JVM. |
| Rebuild index lịch sử | Hàng triệu sự kiện | Index tra cứu mới | Theo job | Throughput lớn nhưng có state và checkpoint. |
| Cập nhật ECS mỗi frame | Component positions/velocities | State mới | 30–120 lần/giây tùy ứng dụng | Vòng lặp nóng, nhưng yêu cầu ownership và entity mapping. |

**Chọn một đường xử lý** không có nghĩa chỉ sửa một method. Nó có nghĩa xác định một **đơn vị nghiệp vụ có đầu vào, đầu ra, phụ thuộc và phép đo**. Có thể phải tạo adapter ở ranh giới và sửa vài class; nhưng không nên kéo toàn bộ domain model sang thiết kế mới khi không cần.

### 1.1. Vertical slice, không phải “đổi tất cả lớp trong package”

Một *vertical slice* đủ nhỏ có thể là:

```mermaid
flowchart LR
    A["Đầu vào đã kiểm tra"] --> B["Adapter: rows → columns"]
    B --> C["Kernel DOP: xử lý theo lô"]
    C --> D["Kết quả domain bất biến"]
    D --> E["Output adapter hiện tại"]
    A --> F["Đường xử lý cũ"]
    F --> D
```

Ở giai đoạn đầu, **đường cũ vẫn tồn tại** để so sánh và rollback. Hai đường có thể dùng chung validator và bộ ghi output; chỉ thay phần biến đổi dự kiến mang lại lợi ích. Cách này làm rõ liệu khác biệt đến từ **kernel**, **packing dữ liệu**, hay **giao tiếp với hệ thống bên ngoài**.

### 1.2. Dấu hiệu ứng viên tốt

Một đường xử lý thử nghiệm tốt thường có:

- **Giá trị kinh doanh hoặc vận hành rõ:** tốn nhiều CPU/GC, đẩy cao p95/p99, tăng chi phí batch hoặc chặn throughput.
- **Khối lượng đáng kể và lặp lại:** cùng phép biến đổi được thực hiện đủ nhiều để cải thiện có tác động.
- **Input và output có thể chụp lại:** không phải tái tạo mơ hồ từ trạng thái mutable ở nhiều nơi.
- **Một người/nhóm có quyền sở hữu:** dễ review hợp đồng và giám sát.
- **Phép biến đổi phần lớn xác định:** ít I/O trực tiếp, ít phụ thuộc thời gian hiện tại và random global.
- **Có cách đối chiếu ngữ nghĩa:** kiểm tra từng bản ghi hoặc summary, không chỉ thời gian chạy.
- **Có cách tắt:** feature flag, routing hoặc revert có thể khôi phục đường cũ.

Một đường tính toán lớn nhưng không đo được, chứa nhiều side effects hoặc không có dữ liệu kiểm thử đáng tin có thể **chưa phải ứng viên tốt nhất**, dù nó trông “nóng” trong profiler.

## 2. Bắt đầu từ bằng chứng nút thắt, không từ sở thích kiến trúc

**DOP không mặc định nhanh hơn OOP trên mọi workload**. Nếu hệ thống đang chậm vì gọi DB 100 lần cho mỗi request, sửa object layout có thể không tạo khác biệt đáng kể. Nếu hệ thống đã chủ yếu chờ network, SIMD không tự giải quyết thời gian đợi.

Trước khi chọn đường xử lý, lập một bản đồ quan sát:

| Nhóm chỉ số | Cần đo gì? | Quyết định có thể rút ra |
| --- | --- | --- |
| Latency | p50/p95/p99 của request và thời gian từng stage | Stage nào ảnh hưởng trải nghiệm người dùng. |
| CPU | CPU samples, cycles, instructions, branch behavior nếu có | Kernel có thật sự chiếm CPU đáng kể không. |
| Allocation/GC | Byte/op, object/op, GC pause/CPU | Việc đổi representation có thể giảm áp lực heap hay không. |
| Memory | Peak heap, resident memory, working set | SoA và buffer phụ có làm tăng peak quá mức không. |
| Cache/I/O | Cache/TLB misses, disk reads, network calls | Mẫu truy cập hay I/O mới là bottleneck. |
| Throughput | Records/s, batches/s, requests/s | Hiệu quả trên cùng số lượng công việc. |
| Tính đúng | Mismatch count, error rate, thứ tự và giá trị đầu ra | Phiên bản mới còn đáp ứng hợp đồng không. |

Đối với JVM, JFR, async-profiler và metrics ứng dụng thường hữu ích để khoanh vùng; JMH có thể hỗ trợ kiểm chứng kernel riêng sau đó. Không cần chạy mọi profiler cùng lúc vì chính profiler cũng có overhead. Sử dụng số đo phù hợp với câu hỏi.

### 2.1. Ví dụ về giả thuyết đủ cụ thể

**Giả thuyết yếu:** “Viết lại thành SoA sẽ chạy nhanh hơn.”

**Giả thuyết kiểm chứng được:**

> Trong job tổng hợp 500.000 phép đo mỗi phút, cấp phát nhiều `Reading` object và boxing `Integer` làm tăng GC. Nếu dữ liệu được đóng gói thành batch primitive có validity mask và tái sử dụng trong ba bước tổng hợp, throughput end-to-end có thể tăng ít nhất 15% mà không đổi số cảnh báo, tổng giá trị hoặc độ trễ p95. Peak memory không tăng quá 10% và không phát sinh mismatch.

Ở đây, 15%/10% là **tiêu chí ví dụ do nhóm đặt**, không phải hiệu quả mặc định của DOP. Số liệu thực và ngưỡng phải do workload, SLO và chi phí triển khai quyết định.

### 2.2. Dùng Amdahl để tránh kỳ vọng quá mức

Nếu phần kernel dự kiến thay chỉ chiếm tỉ lệ `p` trong thời gian đầu cuối, và bản mới làm kernel nhanh `s` lần, speedup lý tưởng (bỏ qua overhead thêm) là:

\[
S_{\mathrm{total}}=\frac{1}{(1-p)+p/s}.
\]

Ví dụ, kernel chiếm **20%** thời gian; dù làm nó nhanh **2 lần**, speedup tổng chỉ là:

\[
\frac{1}{0.8+0.2/2}=\frac{1}{0.9}\approx1.11.
\]

Tức là tốc độ cải thiện khoảng **11%**, tương đương **thời gian tổng giảm 10%** trong mô hình lý tưởng. Nếu thêm chi phí packing hoặc tạo output, hiệu quả có thể nhỏ hơn hoặc âm. Vì vậy, **đo tỷ trọng công việc trước khi viết lại** giúp tránh đầu tư lớn vào một phần không phải nút thắt.

## 3. Chọn ứng viên bằng ma trận tác động và rủi ro

Có thể chấm mỗi đường xử lý theo một bảng đơn giản. Điểm từ 1 đến 5 là **đánh giá thảo luận của nhóm**, không thay thế profiler hay bằng chứng tính đúng.

| Tiêu chí | Điểm 1 | Điểm 5 | Tầm quan trọng gợi ý |
| --- | --- | --- | ---: |
| Tác động tiềm năng | Tần suất thấp, không nằm trên critical path | Tải lớn, chiếm CPU/GC hoặc latency rõ | 30% |
| Khả năng đo và tái lập | Không có trace, không biết output đúng | Có sample, oracle và baseline ổn định | 25% |
| Cô lập xử lý | Nhiều side effects không tách được | Có ranh giới input/output rõ | 20% |
| An toàn/rollback | Khó chạy song song, khó trở lại bản cũ | Có flag, snapshot, shadow và canary | 15% |
| Khả năng thực hiện nhỏ | Phải đổi schema toàn hệ thống | Một batch/job/system độc lập | 10% |

Với `score_i` thuộc `[1,5]` và trọng số `w_i` cộng lại thành 1:

\[
\operatorname{priority}(path)=\sum_i w_i\,score_i.
\]

Nếu một tiêu chí an toàn bắt buộc **không đạt**, ứng viên vẫn có thể bị loại dù tổng điểm cao. Đây là một ma trận ưu tiên thảo luận, **không phải công thức chứng minh quyết định kiến trúc**.

### 3.1. Ví dụ chấm ba đường xử lý

**Lưu ý:** Điểm dưới đây chỉ là ví dụ giả định, không phải số đo của hệ thống thực.

| Ứng viên | Tác động (30%) | Đo được (25%) | Cô lập (20%) | Rollback (15%) | Phạm vi nhỏ (10%) | Tổng |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Tổng hợp telemetry mỗi phút | 4 | 5 | 5 | 5 | 4 | **4,60** |
| Gửi push notification | 3 | 3 | 1 | 1 | 2 | **2,20** |
| Tạo báo cáo cuối tháng | 3 | 4 | 4 | 4 | 3 | **3,60** |

Ở ví dụ này, **tổng hợp telemetry mỗi phút** là ứng viên thử đầu: có dữ liệu theo lô, output kiểm được và đủ độc lập để chạy hai implementation. Gửi push notification chứa side effects và retry nên không phù hợp để bắt đầu nếu chưa tách phần tính toán ra khỏi phần gửi.

### 3.2. Những ứng viên nên trì hoãn

- Một đường xử lý chưa biết input có thể chứa những biến thể dữ liệu nào.
- Tác vụ chủ yếu chờ remote I/O, trong khi đề xuất chỉ thay loop CPU.
- Một mutation toàn cục có thứ tự nghiệp vụ phức tạp, không có cách replay.
- Một API không thể trả kết quả của bản cũ khi cần rollback.
- Một hệ thống thiếu chủ sở hữu và chưa có logging về mismatch.
- Một phép biến đổi mà kết quả “đúng” không được định nghĩa (ví dụ thứ tự không rõ, rounding không rõ).

**Trì hoãn** không có nghĩa vĩnh viễn từ chối chuyển đổi. Trước hết hãy làm rõ hợp đồng, chuẩn bị bộ dữ liệu tham chiếu hoặc tách side effects để đường đó có thể đo và kiểm thử.

## 4. Viết hợp đồng xử lý trước khi tối ưu representation

Trước khi chuyển một đường xử lý, viết một **contract card** gồm:

| Phần | Nội dung cần quyết định |
| --- | --- |
| Input | Kiểu, số lượng, đơn vị, ranh giới batch, trạng thái thiếu. |
| Ý nghĩa | Mỗi trường đại diện điều gì; `null`, 0, âm và giá trị biên ra sao. |
| Output | Giá trị, thứ tự, multiplicity, rounding và serialization. |
| Error | Input sai bị từ chối, bỏ qua hay đưa vào dead-letter? |
| Thời gian | Dùng clock nào, timestamp nào; thứ tự các sự kiện có quan trọng không. |
| State | Phần nào đọc/ghi, ai sở hữu, snapshot có bất biến hay không. |
| Side effect | DB write, publish event, email; có retry và idempotency không. |
| Tương đương | So khớp chính xác, theo tolerance, theo ID hay theo đa tập? |
| Đo | Records/s, CPU, memory, GC, latency, error/mismatch, setup cost. |
| Rollback | Có thể route về bản cũ ở điểm nào mà không mất sự kiện? |

### 4.1. Phân biệt đúng giá trị và đúng danh tính

Nếu hai implementation đều trả tổng bằng 100 nhưng gán cảnh báo cho hai cảm biến khác nhau, chúng **không tương đương**. Với output theo từng hàng, cần so theo stable ID và thời điểm, không chỉ số lượng/tổng.

Nếu input được chuyển từ AoS sang SoA, mọi cột phải giữ **cùng ánh xạ hàng**. Một phép reorder các `values[]` mà quên `sensorId[]` có thể làm vòng lặp nhanh nhưng tính sai.

### 4.2. Khác biệt có chủ ý phải được ghi thành thay đổi hợp đồng

Giả sử bản cũ coi `null` là không có phép đo, bản mới coi `null` là 0. Dù bản mới đơn giản và nhanh hơn, đó là **thay đổi nghiệp vụ**, không phải refactor không đổi hành vi.

Tương tự, nếu bản cũ xử lý cảnh báo khi giá trị `>= threshold`, bản mới chỉ cảnh báo khi `> threshold`, phép đo khác nhau tại ranh giới. Phải sửa hợp đồng có version, cập nhật test và rollout như một **thay đổi tính năng**, không trộn lẫn với thí nghiệm DOP.

### 4.3. Thuần hóa phần kernel trước khi chuyển đổi

Đối với đường chứa I/O:

```text
Đọc dữ liệu → Validate → Compute → Ghi DB → Publish
```

Có thể tách phần `Compute` thành hàm không ghi DB, không gửi event, không lấy giờ hệ thống hoặc random global. Hai bản cũ/mới nhận cùng input snapshot; chỉ **một kết quả được phép tạo side effects**.

Nếu cần giá trị “thời điểm hiện tại”, truyền `Instant now` như input đã chụp thay vì gọi `Instant.now()` riêng trong mỗi implementation. Nếu cần random, truyền seed/chuỗi random hoặc chính input đã sinh. Điều này giúp phép so tương đương công bằng và tái lập được.

## 5. Thiết lập baseline: không tối ưu trước khi có số gốc

Baseline tối thiểu gồm **hai bộ thông tin**:

1. **Tính đúng hiện tại:** input nào cho output nào, hành vi với `null`, trùng ID, overflow, lỗi dữ liệu và ordering.
2. **Hiệu năng hiện tại:** throughput, latency, CPU/GC, bộ nhớ, số lượng và phân bố input trong điều kiện đại diện.

### 5.1. Đo ở nhiều lớp

| Lớp | Tác dụng | Không nên kết luận |
| --- | --- | --- |
| Kernel microbenchmark (JMH) | Xem chi phí vòng lặp/tính toán, có warmup/fork. | Rằng request đầu cuối sẽ nhanh tương ứng. |
| Batch/function benchmark | Tính packing, allocation, validation, output. | Rằng DB/network không còn bottleneck. |
| Shadow trên dữ liệu thật | So correctness, quan sát CPU/memory bổ sung. | Rằng hai đường đều chạy như nhau dưới tải riêng lẻ; shadow có overhead. |
| Canary/integration | Đo p95/p99, throughput, GC, error rate dưới route thật. | Rằng có thể tăng 100% traffic khi mới đo trên 1%. |

### 5.2. Đừng dùng một dataset “đẹp” duy nhất

Đường telemetry nên có ít nhất:

- Batch nhỏ, vừa, lớn; batch rỗng và một bản ghi.
- `missing` bằng 0%, 10%, 50% hoặc tỷ lệ thực.
- Giá trị âm, 0, đúng ngưỡng và trên ngưỡng.
- Dữ liệu được nhóm theo sensor, xáo trộn, có hot sensors/long tail.
- Working set vừa cache và vượt cache.
- Dữ liệu theo thời điểm cao điểm, không chỉ trung bình hàng ngày.

Nếu sản phẩm thực có 95% truy vấn tập trung vào 1% cảm biến, benchmark uniform không mô tả đầy đủ cache locality. **Ghi seed, cách sinh, histogram và số key duy nhất** để tránh trộn sự khác biệt phân bố với sự khác biệt thiết kế.

### 5.3. Thu thập đủ để tái hiện mà vẫn an toàn

Ưu tiên bản ghi tổng hợp theo phân bố thực hoặc trace đã được làm sạch dữ liệu nhạy cảm theo chính sách. Không sao chép tự do thông tin khách hàng sang benchmark. Nếu cần dùng dữ liệu sản xuất, thực hiện trong môi trường được phép, với kiểm soát truy cập và retention rõ ràng.

Không tạo bộ dữ liệu chỉ gồm một vài số giống nhau: JIT/cache/branch prediction có thể tối ưu rất thuận lợi, dẫn tới kết luận sai về workload nhiều biến thể.

## 6. Ca thực hành: chuyển riêng đường tổng hợp telemetry

Giả sử ứng dụng đã dùng Java 17 với một danh sách object:

```java
record Reading(long sensorId, long timestampMillis, Integer value) {}
```

Mỗi phút có một batch gồm các phép đo đã được decode và validate ở ranh giới nhập. Job tính bốn giá trị:

1. `validCount`: số phép đo có `value != null`.
2. `missingCount`: số phép đo có `value == null`.
3. `alertCount`: số phép đo hợp lệ có `value >= threshold`.
4. `sum`: tổng các giá trị hợp lệ, dùng `long` và **từ chối overflow**.

Chúng ta **không** thay API nhận batch, database, serializer hoặc hệ thống phát cảnh báo. Chỉ thay bước `List<Reading> → Summary` bằng một đường tính qua mảng primitive có validity mask. Đây là đường xử lý **không gây side effect**, nên dễ so sánh mà không phát cảnh báo hai lần.

### 6.1. Contract card

| Thuộc tính | Quy tắc của ví dụ |
| --- | --- |
| Input | `List<Reading>` đã qua boundary validation, không có phần tử `Reading` bằng `null`. |
| Identity | `sensorId` và `timestampMillis` được giữ khi pack; ví dụ không buộc ID duy nhất vì một cảm biến có thể đo nhiều lần. |
| Missing | `Reading.value() == null` là thiếu; không tính vào `sum` hoặc `alertCount`. |
| Zero | Giá trị 0 là dữ liệu hợp lệ và được tính vào `validCount`. |
| Alert | Giá trị **lớn hơn hoặc bằng** `threshold` được tính là cảnh báo. |
| Sum | Cộng vào `long` bằng `Math.addExact`; nếu tràn thì báo lỗi, không wrap. |
| Output | Một `Summary` bất biến, cùng kiểu và cùng ý nghĩa cho cả hai implementation. |
| Ordering | Tổng hợp giao hoán theo phép cộng nguyên **khi không tràn**; thứ tự input không quyết định summary. Bản pack vẫn giữ thứ tự hàng. |
| Side effect | Không ghi DB, không gửi event trong hai hàm summarize. |
| Rollback | Router có thể chọn bản cũ cho toàn batch mà không thay format output. |

**Điểm quan trọng:** DOP không tự động bắt buộc phải đổi domain value types hoặc biến toàn bộ application thành cột. `Summary` vẫn là record đơn giản, còn các adapter vẫn có thể dùng object; chỉ **vùng xử lý được đo** dùng `int[]` và `boolean[]`.

### 6.2. Bố trí trước/sau

```mermaid
flowchart TD
    I["Input: List<Reading>"] --> OLD["Old kernel: for Reading row"]
    I --> P["Adapter: pack rows"]
    P --> B["Batch: ids[], times[], values[], present[]"]
    B --> NEW["New kernel: for i = 0..size-1"]
    OLD --> S["Summary(valid, missing, alerts, sum)"]
    NEW --> S
```

Với cách mới, vòng tính chỉ cần `values[]` và `present[]`; các cột `sensorId[]` và `timestampMillis[]` vẫn được giữ để đảm bảo identity khi cần debug hoặc các bước khác của batch. Lợi ích tiềm năng đến từ truy cập primitive liên tục, giảm dereference/boxing và tái sử dụng layout trong nhiều pass.

Đổi lại, bước `pack` phải duyệt object nguồn, cấp phát mảng và sao chép dữ liệu. Nếu chỉ tính một summary duy nhất, chi phí này có thể lớn hơn lợi ích của kernel; nếu cùng batch được dùng ở nhiều bước kế tiếp, chi phí có thể được amortize.

## 7. Ví dụ Java 17 độc lập: baseline và SoA cho cùng hợp đồng

Đặt tệp minh họa dưới package `edu.dop.migration`:

```text
src/main/java/edu/dop/migration/MigrationSliceDemo.java
```

Code dưới đây chạy bằng Java 17, không cần thư viện ngoài. Đây là **bản minh họa tính đúng**; nó chưa tự chứng minh hiệu năng mới cao hơn.

```java
package edu.dop.migration;

import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class MigrationSliceDemo {
    private MigrationSliceDemo() {}

    public record Reading(
        long sensorId,
        long timestampMillis,
        Integer value
    ) {}

    public record Summary(
        long validCount,
        long missingCount,
        long alertCount,
        long sum
    ) {}

    // Đường cũ: duyệt theo hàng (Array of Structures ở mức object).
    public static Summary summarizeRows(
            List<Reading> rows, int threshold) {
        Objects.requireNonNull(rows, "rows");
        long valid = 0L;
        long missing = 0L;
        long alerts = 0L;
        long sum = 0L;

        for (Reading row : rows) {
            Objects.requireNonNull(row, "row");
            Integer reading = row.value();
            if (reading == null) {
                missing++;
                continue;
            }
            valid++;
            sum = Math.addExact(sum, reading.longValue());
            if (reading >= threshold) {
                alerts++;
            }
        }
        return new Summary(valid, missing, alerts, sum);
    }

    // Batch thuộc sở hữu riêng của đường xử lý mới.
    public static final class Batch {
        private final long[] sensorIds;
        private final long[] timestamps;
        private final int[] values;
        private final boolean[] present;

        private Batch(int count) {
            sensorIds = new long[count];
            timestamps = new long[count];
            values = new int[count];
            present = new boolean[count];
        }

        public static Batch fromRows(List<Reading> rows) {
            Objects.requireNonNull(rows, "rows");
            Batch result = new Batch(rows.size());
            for (int i = 0; i < rows.size(); i++) {
                Reading row = Objects.requireNonNull(
                    rows.get(i), "row");
                result.sensorIds[i] = row.sensorId();
                result.timestamps[i] = row.timestampMillis();
                Integer reading = row.value();
                result.present[i] = reading != null;
                result.values[i] = reading == null ? 0 : reading;
            }
            return result;
        }

        public int size() {
            return values.length;
        }

        // Dùng cho correctness tests; không để lộ mảng mutable.
        public List<Reading> snapshotRows() {
            List<Reading> result = new ArrayList<>(size());
            for (int i = 0; i < size(); i++) {
                result.add(new Reading(
                    sensorIds[i],
                    timestamps[i],
                    present[i] ? values[i] : null));
            }
            return List.copyOf(result);
        }
    }

    // Đường mới: kernel tính trên cột primitive.
    public static Summary summarizeColumns(
            Batch batch, int threshold) {
        Objects.requireNonNull(batch, "batch");
        long valid = 0L;
        long missing = 0L;
        long alerts = 0L;
        long sum = 0L;

        for (int i = 0; i < batch.size(); i++) {
            if (!batch.present[i]) {
                missing++;
                continue;
            }
            int reading = batch.values[i];
            valid++;
            sum = Math.addExact(sum, (long) reading);
            if (reading >= threshold) {
                alerts++;
            }
        }
        return new Summary(valid, missing, alerts, sum);
    }

    public static Summary summarizeWithPacking(
            List<Reading> rows, int threshold) {
        Batch batch = Batch.fromRows(rows);
        return summarizeColumns(batch, threshold);
    }

    public static void main(String[] args) {
        List<Reading> rows = List.of(
            new Reading(1, 100, 65),
            new Reading(2, 101, null),
            new Reading(3, 102, 0),
            new Reading(4, 103, 70),
            new Reading(5, 104, -10),
            new Reading(6, 105, 71)
        );
        final int threshold = 70;

        Summary expected = new Summary(5, 1, 2, 196);
        Batch packed = Batch.fromRows(rows);
        Summary oldResult = summarizeRows(rows, threshold);
        Summary newResult = summarizeColumns(packed, threshold);
        Summary endToEnd = summarizeWithPacking(rows, threshold);

        // Kiểm tra cả dữ liệu gốc và summary.
        if (!rows.equals(packed.snapshotRows())) {
            throw new AssertionError("Pack làm lệch id/time/value");
        }
        if (!expected.equals(oldResult) ||
            !expected.equals(newResult) ||
            !expected.equals(endToEnd)) {
            throw new AssertionError("Hai đường xử lý không tương đương");
        }

        System.out.println(oldResult);
        // Summary[validCount=5, missingCount=1,
        //         alertCount=2, sum=196]
    }
}
```

### 7.1. Ba điều quan trọng trong ví dụ

**Một hợp đồng, hai thuật toán.** Cả hai dùng cùng điều kiện `reading >= threshold`, cùng cách loại `null` và cùng phép `Math.addExact`. Không đổi tiêu chí cảnh báo hoặc cách xử lý overflow chỉ để bản mới chạy nhanh hơn.

**Packing là một bước riêng có chi phí.** `Batch.fromRows` dựng bốn mảng và chuyển `Integer?` thành `int` + validity. Chỉ đo `summarizeColumns(packed)` là đo phần kernel sau khi đã có dữ liệu theo cột; không được gọi đó là thời gian từ input object tới output.

**Không lộ mảng cho caller.** Các mảng private, chỉ `snapshotRows()` có thể tạo ra danh sách record mới để kiểm tra identity. Khi sau này thêm sort/filter/compact, chúng phải áp dụng cùng phép biến đổi cho `sensorIds[]`, `timestamps[]`, `values[]` và `present[]`.

### 7.2. Những gì ví dụ chưa giải quyết

- Input được xem là **đã validate ở boundary**. Lớp không kiểm tra ý nghĩa timestamp hay sensorId; nếu muốn đường cũ/mới đều từ chối ID âm, hãy đặt validation chung trước khi route.
- `List<Reading>` được coi là snapshot không bị sửa giữa khi đo. Nếu input thay đổi đồng thời, tính tương đương không được bảo đảm.
- Batch chỉ có một lượt tổng hợp; lợi ích của pack chỉ rõ khi có phép đo và có thể reuse qua nhiều lượt.
- Không phát cảnh báo hoặc ghi DB trong hàm; nếu logic thật cần phát event theo từng sensor, phải kiểm tra toàn bộ `(sensorId, timestamp, event)` và idempotency.
- `Integer` có thể tốn boxing/object footprint; nhưng JIT có thể tối ưu từng đường khác nhau. Không khẳng định code cột luôn nhanh hơn.
- Dùng `long` giảm nguy cơ overflow so với `int`, nhưng `Math.addExact` vẫn cần để giữ hợp đồng từ chối tràn.

### 7.3. Những phép thử tính đúng tối thiểu

| Input | Output/cách xử lý kỳ vọng |
| --- | --- |
| Batch rỗng | `Summary(0,0,0,0)`. |
| Một phần tử `value = null` | `valid=0, missing=1, alerts=0, sum=0`. |
| Một phần tử `value = 0` | `valid=1, missing=0, sum=0`; alert tùy threshold. |
| `value == threshold` | Có cảnh báo vì `>=`. |
| Giá trị âm | Được cộng vào tổng, không tự xem là thiếu. |
| Các record có timestamp lộn xộn | Summary không phụ thuộc thứ tự nếu hợp đồng như trên. |
| Hai record cùng sensorId | Vẫn là hai phép đo; không tự deduplicate. |
| Nhiều phần tử cực đại | Nếu tổng vượt `long`, phải ném `ArithmeticException` thay vì wrap. |
| Row bị `null` ở giữa list | Cả đường cũ và pack đều từ chối bằng `NullPointerException`. |

**Lưu ý về overflow:** với `int` values và một Java list có kích thước tối đa theo `int`, tổng một batch minh họa thực tế không thể đạt tới giới hạn `long` chỉ bằng vài phần tử. Nếu sau này aggregator cộng dồn nhiều batch trong một state `long`, việc kiểm tra overflow mới đặc biệt quan trọng. Không tạo test kỳ vọng overflow bất khả thi trong fixture này; thay bằng test cho accumulator nhiều batch hoặc mở rộng miền giá trị khi cần.

## 8. JMH: đo kernel riêng và chi phí end-to-end

Một lỗi đo đạc phổ biến khi chuyển sang DOP:

```text
Old:  List<Reading> → summarizeRows()              [đã tính tất cả]
New:  int[] đã tồn tại → summarizeColumns()         [bỏ qua chi phí pack]
```

Đây **không phải** phép so cùng input boundary. Nó có ích để xem năng lực của kernel mới, nhưng chưa chứng minh một lần xử lý từ `List<Reading>` sẽ nhanh hơn. Muốn chọn đường xử lý đầu tiên, hãy đo ít nhất ba trường hợp:

| Phép đo | Đơn vị công việc | Diễn giải |
| --- | --- | --- |
| **Baseline rows** | Một batch từ `List<Reading>` | Thời gian đường cũ. |
| **Columns prepacked** | Một batch `Batch` đã dựng sẵn | Tiềm năng kernel trên dữ liệu cột; setup được amortize hoặc chưa tính. |
| **Columns including pack** | Một batch từ `List<Reading>` | Thời gian pack + tính; có thể so gần hơn với baseline. |

Chỉ khi ứng dụng thật nhận đầu vào sẵn ở dạng cột hoặc **tái sử dụng batch nhiều lần**, phép đo prepacked mới có thể trở thành một proxy hợp lý cho chi phí vận hành.

### 8.1. Mã JMH minh họa

Tạo tệp minh họa `MigrationSliceBenchmark.java` dưới cùng package `edu.dop.migration`, trong source set benchmark của dự án đã cấu hình **JMH core và annotation processor**:

```java
package edu.dop.migration;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.*;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(2)
public class MigrationSliceBenchmark {
    private static final int THRESHOLD = 70;

    @State(Scope.Thread)
    public static class Data {
        @Param({"1024", "65536"})
        public int size;

        @Param({"0", "10", "40"})
        public int missingPercent;

        List<MigrationSliceDemo.Reading> rows;
        MigrationSliceDemo.Batch packed;

        @Setup(Level.Trial)
        public void setup() {
            long seed = 0x5EED_2026L +
                ((long) size * 31) + missingPercent;
            Random random = new Random(seed);
            List<MigrationSliceDemo.Reading> buffer =
                new ArrayList<>(size);

            for (int i = 0; i < size; i++) {
                // Trùng sensor ID có chủ ý: cùng cảm biến có nhiều đọc.
                long sensorId = 1L + random.nextInt(1024);
                long time = 1_700_000_000_000L + i;
                Integer value = random.nextInt(100) < missingPercent
                    ? null
                    : random.nextInt(201) - 100;
                buffer.add(new MigrationSliceDemo.Reading(
                    sensorId, time, value));
            }
            rows = List.copyOf(buffer);
            packed = MigrationSliceDemo.Batch.fromRows(rows);

            // Setup chỉ chạy sau khi xác minh parity.
            if (!rows.equals(packed.snapshotRows())) {
                throw new AssertionError("Pack làm lệch các cột");
            }
            var expected = MigrationSliceDemo.summarizeRows(
                rows, THRESHOLD);
            var actual = MigrationSliceDemo.summarizeColumns(
                packed, THRESHOLD);
            if (!expected.equals(actual)) {
                throw new AssertionError("Sai semantics khi chuyển");
            }
        }
    }

    @Benchmark
    public MigrationSliceDemo.Summary baselineRows(Data data) {
        return MigrationSliceDemo.summarizeRows(
            data.rows, THRESHOLD);
    }

    @Benchmark
    public MigrationSliceDemo.Summary columnsPrepacked(Data data) {
        return MigrationSliceDemo.summarizeColumns(
            data.packed, THRESHOLD);
    }

    @Benchmark
    public MigrationSliceDemo.Summary columnsIncludingPack(Data data) {
        return MigrationSliceDemo.summarizeWithPacking(
            data.rows, THRESHOLD);
    }
}
```

### 8.2. Cách chạy và cách ghi nhận

JMH không thuộc Java SE. Dự án cần cấu hình đúng JMH dependencies, generator và executable jar; lệnh dưới chỉ áp dụng **sau khi đã build JMH jar thành công**:

```bash
java -jar target/benchmarks.jar MigrationSliceBenchmark \
  -f 2 -wi 5 -i 8 -t 1 \
  -rf json -rff migration-results.json
```

Đối với Windows PowerShell, chạy một dòng:

```powershell
java -jar target/benchmarks.jar MigrationSliceBenchmark -f 2 -wi 5 -i 8 -t 1 -rf json -rff migration-results.json
```

Giải thích:

- `@State(Scope.Thread)`: mỗi benchmark thread có input riêng, không đo contention shared state.
- `@Setup(Level.Trial)`: dựng dữ liệu trước khi đo, với seed quyết định được.
- `@Param`: tạo các cấu hình kích thước và tỷ lệ thiếu khác nhau.
- `@Benchmark`: mỗi invocation xử lý **một batch**, nên `us/op` trong ví dụ là **microsecond/batch**, không phải microsecond/row.
- `@Fork(2)`: đo trong nhiều JVM fork; warmup và measurement được cấu hình riêng.
- `-rf json`: lưu kết quả cho việc phân tích thay vì chỉ nhìn một con số trên terminal.

**Không được dùng kết quả của `columnsPrepacked` để nói pipeline mới nhanh hơn end-to-end**. Nếu input thực sự là object mỗi lần, so `baselineRows` với `columnsIncludingPack`, sau đó dùng kết quả prepacked để tính điểm hòa vốn khi tái sử dụng batch.

### 8.3. Đọc số đo mà không đánh đồng thành công

Giả sử trên cùng một workload và máy (các con số sau **hoàn toàn minh họa**, không phải kết quả JMH đã chạy):

| Đường đo | Thời gian (µs/batch, giả định) |
| --- | ---: |
| Baseline rows | 800 |
| Columns prepacked | 300 |
| Columns including pack | 1.500 |

Kernel mới nhanh hơn theo phép đo riêng, nhưng một lần pack + tính mất 1.500 µs thay vì 800 µs. Nếu phải pack **mỗi batch rồi chỉ dùng một lần**, phiên bản mới **chậm hơn**. Đây là kết quả hoàn toàn hợp lệ của thí nghiệm, không có nghĩa DOP “sai”; nó có nghĩa **slice này chưa đáng chuyển theo cách đề xuất**.

### 8.4. Đo cả allocation, memory và công việc khác

Để giải thích nguyên nhân:

- Dùng JMH GC profiler khi phù hợp để xem allocation/op; `Summary` được tạo trong cả hai đường, còn đường pack tạo thêm arrays.
- Đo peak heap và thời gian GC trong batch/integration test.
- Kiểm tra số pass thực tế trên cùng batch; ứng dụng có thật sự giữ mảng và tái sử dụng được không?
- Nếu input lấy từ database theo cột, có thể tránh dựng object ở upstream; đó là **thay đổi end-to-end representation** cần đo riêng và đòi hỏi kiểm chứng schema/ownership.
- Nếu kết quả cuối là sự kiện theo từng sensor, thêm chi phí tạo event và ordering vào phép đo đường thật.

JMH đo steady-state JVM trong điều kiện mô phỏng; latency p95/p99 của request phải được quan sát qua load test hoặc canary ở **đường ứng dụng**.

## 9. Điểm hòa vốn khi packing có thể tái sử dụng

Nếu cùng một batch được xử lý qua `k` pass tương đương, ta có mô hình:

\[
T_{\mathrm{old}}(k) = kT_{\mathrm{row}},
\qquad
T_{\mathrm{new}}(k) = T_{\mathrm{pack}} + kT_{\mathrm{column}}.
\]

Với `T_row > T_column`, đường cột mới nhanh hơn khi:

\[
k > \frac{T_{\mathrm{pack}}}
             {T_{\mathrm{row}}-T_{\mathrm{column}}}.
\]

Ví dụ giả định:

- `T_pack = 1,2 ms`.
- `T_row = 0,8 ms/pass`.
- `T_column = 0,3 ms/pass`.

Điểm hòa vốn:

\[
k > \frac{1.2}{0.8-0.3} = 2.4,
\]

nghĩa là nếu có **ít nhất 3 pass** phù hợp trên cùng batch, thiết kế mới có thể thắng trong mô hình này.

### 9.1. Những giả định phải nói rõ

Mô hình trên giả định:

1. Mỗi pass xử lý công việc tương đương về ngữ nghĩa và cùng số hàng.
2. `T_pack` trả một lần cho batch, không phải một lần cho mỗi pass.
3. Không có chuyển ngược từ cột về row giữa các pass.
4. Thời gian mỗi pass ổn định khi chạy nhiều pass; thực tế cache/JIT có thể đổi.
5. Không tính chênh lệch memory peak, synchronization, output serialization và I/O.

Nếu mỗi pass là loại thuật toán khác, thay `kT_row` bằng tổng chi phí từng pass:

\[
T_{\mathrm{old}}=\sum_{j=1}^{k}T_{\mathrm{row},j},
\quad
T_{\mathrm{new}}=
T_{\mathrm{pack}}+\sum_{j=1}^{k}T_{\mathrm{column},j}
 +T_{\mathrm{unpack}}.
\]

**Tốc độ là một điều kiện, không phải điều kiện duy nhất.** Nếu phải giữ cả hai representation đồng thời và peak heap vượt giới hạn container, tối ưu CPU chưa chắc đáng triển khai.

### 9.2. Lợi ích khi chuyển luôn ranh giới lưu trữ

Nếu pipeline đọc dữ liệu từ nguồn columnar có sẵn, `T_pack` có thể giảm hoặc biến mất. Nhưng sửa ranh giới ingest là bước **phạm vi lớn hơn**: codec, schema, transaction, missing-value mask, ownership và tương thích consumer có thể thay đổi.

Không đưa tất cả vào thử nghiệm đầu tiên nếu chỉ muốn kiểm chứng giả thuyết kernel. Hãy ghi rõ hai cấp đề xuất:

1. **Thử nhỏ:** giữ input/output hiện tại, đo pack + kernel.
2. **Thử mở rộng:** chỉ sau khi có bằng chứng, cân nhắc nhận batch cột ngay tại boundary hoặc giữ batch qua nhiều bước.

Việc chia cấp giúp ngăn một thí nghiệm hiệu năng nhỏ biến thành rewrite toàn hệ thống.

## 10. Lộ trình chuyển đổi: từ thử nghiệm đến production

Một rollout an toàn nên có **điểm kiểm soát và khả năng dừng** ở từng pha. Không chuyển một đường xử lý chỉ vì microbenchmark cột nhanh hơn.

### Pha A — Quan sát và khóa hợp đồng

- Chọn đường xử lý qua profiler và ma trận ưu tiên.
- Xác định input/output, missing, ordering, threshold, overflow, exceptions và state ownership.
- Ghi baseline production trong khoảng thời gian đại diện.
- Chụp/ẩn danh các bộ input kiểm thử và golden outputs được phép lưu.
- Quy định ngưỡng thành công về correctness, latency, throughput, CPU, GC, memory.

**Điều kiện sang pha B:** có thể tính lại kết quả cũ trên một input snapshot hoặc xây được oracle đủ tin cậy.

### Pha B — Prototype cô lập

- Viết adapter và kernel mới như ví dụ Java.
- Chạy unit tests, property-based tests, adversarial cases và differential tests so với bản cũ.
- Đo JMH ba đường: baseline, prepacked và end-to-end packing.
- Cập nhật giả thuyết nếu phần cải thiện chủ yếu xuất hiện sau khi bỏ tính chi phí pack.

**Điều kiện sang pha C:** kết quả tương đương trên miền input được hỗ trợ; không có dữ liệu lỗi bị lặng lẽ sửa ý nghĩa; ít nhất một kịch bản workload có lợi ích có ý nghĩa.

### Pha C — Shadow execution (đường đọc, không side effect)

```mermaid
flowchart TD
    I["Cùng input snapshot"] --> OLD["Old path: authoritative"]
    I --> NEW["New path: shadow compute"]
    OLD --> COM["So kết quả theo contract"]
    NEW --> COM
    OLD --> P["Chỉ old output được publish/commit"]
    COM --> M["Metrics mismatch/latency/allocations"]
```

- Hai đường cùng nhận **đúng snapshot**, không có mutation từ đường này ảnh hưởng đường kia.
- **Chỉ một đường** được ghi DB, gửi cảnh báo, trừ khi cơ chế deduplicate/transaction đã thiết kế cho dual-write.
- So kết quả bằng domain equivalence, không chỉ text JSON hoặc tổng số bản ghi.
- Giới hạn sampling/budget của shadow vì chạy hai đường tăng CPU, allocation và memory.
- Nếu mismatch, lưu input ID/trace được phép lưu và nguyên nhân để tái lập; không làm lộ dữ liệu nhạy cảm.

**Điều kiện sang pha D:** tỷ lệ mismatch chấp nhận được theo hợp đồng (với refactor chính xác có thể yêu cầu bằng 0); overhead shadow nằm trong ngân sách thử nghiệm; không gây side effects trùng.

### Pha D — Canary theo feature flag

- Route một tỷ lệ traffic nhỏ, hoặc một cohort ổn định theo customer/device ID, tới bản mới.
- Đo cùng SLO: latency p95/p99, error rate, CPU/GC, memory peak, throughput.
- Giữ baseline/counterfactual đủ gần theo thời gian và workload, tránh so các cohort có độ khó khác nhau rồi kết luận về code.
- Có kill switch để route lại bản cũ ở **điểm an toàn**, không giữa transaction đang ghi.
- Không tăng traffic chỉ vì một phiên đo thuận lợi; kiểm tra giờ cao điểm, khóa nóng, dữ liệu thiếu và batch lớn.

**Điều kiện mở rộng:** đã đạt tiêu chí correctness và performance trong khoảng quan sát được định trước, hệ thống có nguồn lực xử lý tải tăng và rollback đã được diễn tập.

### Pha E — Mở rộng, loại bỏ bản cũ có kiểm soát

- Tăng dần tỷ lệ theo những mốc có thể quan sát và rollback, không mặc định “1% tốt thì 100% tốt”.
- Theo dõi giảm khả năng đáp ứng do memory bandwidth, GC, thread contention hoặc dữ liệu lệch ở quy mô lớn.
- Giữ feature flag/đường cũ trong một khoảng ổn định phù hợp với SLO và yêu cầu vận hành.
- Chỉ xóa implementation cũ khi phạm vi tương thích/rollback đã rõ và nhóm chủ sở hữu chấp thuận.

Trong trường hợp cần tiến hóa schema hoặc lưu trữ lâu dài, “quay về code cũ” không tự động khôi phục dữ liệu đã ghi bằng format mới. Khi đó phải có kế hoạch migration/reverse adapter/backup riêng trước khi cutover.

## 11. Tính tương đương: kiểm chứng cái gì trước khi tối ưu?

Khi chuyển thiết kế, bộ test thường quan trọng hơn số dòng code mới. Một phép thử được gọi là **differential test** khi cùng input được đưa qua hai implementation, rồi output được so theo hợp đồng đã xác định.

### 11.1. Ma trận tương đương cho một đường xử lý

| Tình huống | Bản cũ và mới phải nhất quán về |
| --- | --- |
| Batch rỗng / một hàng | Giá trị mặc định, số lượng và không có truy cập ngoài mảng. |
| `null`, 0, giá trị âm | Không biến missing thành zero, không đổi miền giá trị. |
| Giá trị đúng ngưỡng | Quy tắc `>=` hoặc `>` thống nhất. |
| Nhiều bản ghi cùng ID | Có deduplicate hay không; tần suất/cặp hàng không bị mất. |
| Timestamp lộn xộn | Output có cần giữ thứ tự/độ ổn định hay chỉ aggregate? |
| Overflow hoặc dữ liệu sai | Cùng chính sách từ chối, sửa hay bỏ qua, không fail âm thầm. |
| Input lớn, memory thấp | Có trả kết quả đúng hoặc lỗi kiểm soát; không công bố kết quả nửa chừng. |
| Concurrent update | Cả hai nhận cùng snapshot hoặc isolation contract. |
| Retry/timeout | Không tạo thêm side effect ngoài idempotency contract. |

### 11.2. So sánh output: chọn mức độ chính xác phù hợp

**Số nguyên và enum:** nếu nghiệp vụ yêu cầu chính xác, so bằng nhau từng trường. Với `Summary` minh họa, `record.equals` là phép so hợp lý.

**Dữ liệu thực với floating point:** phép tổng có thể đổi kết quả bit-level khi đổi thứ tự cộng, vectorization hoặc parallel reduction. Không tự cho phép tolerance chỉ để test qua; cần hợp đồng sai số, cách xử lý `NaN`/`Infinity`, ngưỡng phát cảnh báo và các quyết định nghiệp vụ dựa trên số thực. Số dùng cho tiền có thể cần decimal exact thay vì `double`.

**Output theo hàng:** so theo stable ID và thứ tự nếu thứ tự là yêu cầu. So bằng `Set` có thể làm mất duplicate; cần đối chiếu **đa tập** hoặc khóa đơn nhất của từng bản ghi.

**Side effects:** so danh sách ý định `Command/Event` (đã chuẩn hóa) trước khi gửi, gồm event ID, thứ tự, target, payload và tính idempotency. Không “thử gửi thật hai lần” để chứng minh hai implementation tương đương.

### 11.3. Metamorphic tests

Khi không thể biết trước mọi kết quả, có thể dùng thuộc tính:

- Với summary nguyên không overflow, tách input thành hai batch `A` và `B` rồi gộp các count/sum phải cho kết quả giống xử lý `A∪B` khi cùng threshold.
- Hoán vị thứ tự hàng không làm đổi summary nếu phép tính và contract không phụ thuộc thứ tự.
- Pack rồi dựng lại `snapshotRows()` phải giữ nguyên **từng ID, timestamp, giá trị và trạng thái thiếu**.
- Một batch trống không sinh cảnh báo hoặc phép đo hợp lệ.
- Chạy lại cùng input bất biến phải cho cùng output.

Kiểm tra các thuộc tính **sau mỗi thay đổi layout**, đặc biệt khi thêm sorting/compaction, validity bitmap, indexing hoặc SIMD.

### 11.4. Dùng dữ liệu đối kháng để tìm lỗi “nhanh mà sai”

Các tình huống đáng thêm:

- 100% giá trị `null`, 100% giá trị 0, 100% giá trị đúng threshold.
- Một cảm biến có nhiều phép đo, ID không liên tiếp hoặc ID cực lớn.
- Batch bị đảo thứ tự; timestamp trùng nhau.
- Hàng có giá trị cực trị `Integer.MIN_VALUE`/`MAX_VALUE`.
- Batch rỗng, batch quá lớn so với heap budget, nhiều batch liên tiếp.
- Dữ liệu đọc từ nguồn cũ có field thiếu khác với `null` rõ ràng.

Không chỉ so tổng: có thể có hai bản ghi sai bù trừ làm tổng vẫn bằng nhau. Kiểm tra identity và số đếm theo nhóm khi output yêu cầu phân biệt từng hàng.

## 12. Tính đo được và tính có thể quay lui là tiêu chí thiết kế

Một slice được xem là “có thể đo” khi team biết **đơn vị công việc, nơi đặt đồng hồ, metric nào có thể thay đổi và điều gì là thành công**.

### 12.1. Quan sát đầu cuối bằng một trace chung

Ví dụ instrumentation của một batch:

```text
batchId:         ID dùng để liên kết log/metric, không chứa dữ liệu bí mật
schemaVersion:   phiên bản input
rowCount:        số phép đo
missingRatio:    tỷ lệ value thiếu
threshold:       ngưỡng cảnh báo của phép tính
implementation:  OLD / NEW / SHADOW
readMs:          thời gian nạp dữ liệu
packMs:          thời gian dựng cột (nếu có)
computeMs:       thời gian kernel
publishMs:       thời gian output side effect
totalMs:         đầu cuối; không đơn giản lấy mọi ms cộng nếu pipeline chồng lấp
allocBytes:      nếu đo được đáng tin
mismatch:        có/không và loại khác biệt
```

Nên giữ metric cardinality ở mức có thể vận hành: tránh dùng raw `sensorId` hay `batchId` làm label của hệ thống time-series nếu số giá trị quá lớn. ID dùng trong trace/log có sampling và kiểm soát quyền truy cập; metric tổng hợp nên dùng nhóm như loại workload, phiên bản và kích thước batch.

### 12.2. Tiêu chí Go/No-Go ví dụ

Trước khi viết bản mới, team có thể đặt một hợp đồng thử nghiệm:

| Tiêu chí | Ngưỡng ví dụ | Nếu không đạt |
| --- | --- | --- |
| Semantic parity | **0 mismatch** trên các trường cần tương đương chính xác | Block rollout, điều tra input và contract. |
| p95 latency của slice | Không xấu hơn baseline quá 5%, mục tiêu cải thiện rõ | Dừng canary nếu vi phạm SLO. |
| Throughput hoặc CPU | Giảm tối thiểu 10% CPU/record trên workload đại diện | Cân nhắc không chuyển nếu chi phí bảo trì lớn. |
| Peak memory | Không tăng quá 10% trên bộ dữ liệu và giới hạn đã thống nhất | Tối ưu/giảm buffer hoặc rollback. |
| GC | Không tạo hồi quy đáng kể về pause/CPU | Điều tra lifetime/allocations. |
| Operational risk | Rollback đã diễn tập; có owner/on-call | Không mở rộng traffic. |

Đây là **các ngưỡng giả định phục vụ ví dụ**, không phải chuẩn chung. Với đường xử lý an toàn-critical hoặc tài chính, điều kiện tính đúng có thể nghiêm ngặt hơn; với job offline, throughput và chi phí có thể quan trọng hơn p99 của API.

### 12.3. Quyết định No-Go cũng là một kết quả có giá trị

Kết luận sau thí nghiệm có thể là:

- **Go:** đáp ứng parity, có lợi ích end-to-end và rollback rõ.
- **Revise:** kernel tốt nhưng packing đắt; thử tái sử dụng batch hoặc tối ưu ingest trong thí nghiệm riêng.
- **No-Go:** không cải thiện đường thực, memory quá cao hoặc semantics khó bảo toàn.
- **Defer:** thiếu dữ liệu đo, không có baseline đáng tin hoặc phụ thuộc schema chưa giải quyết.

**Không nên viết tiếp một rewrite chỉ vì đã đầu tư thời gian.** Bản thử nghiệm được chọn đúng phải cho phép biết khi nào nên dừng.

## 13. Chọn layout và kỹ thuật DOP theo phép đo, không theo trào lưu

Chuyển đổi thiết kế có thể dừng ở việc tách hàm thuần và chuẩn hóa input. Không phải mọi slice đều cần SoA, ECS, SIMD hoặc hệ thống batch phức tạp.

| Hiện tượng đã đo | Thử nghiệm phù hợp | Nguy cơ cần kiểm chứng |
| --- | --- | --- |
| Tạo nhiều object tạm và boxing | Giảm allocation, dùng primitive batch ở vòng nóng | Chi phí pack/unpack và mất trạng thái `null`. |
| Quét lặp một vài field của rất nhiều row | SoA hoặc projection chỉ giữ trường cần | Di chuyển nhiều cột sai chỉ mục; peak memory. |
| Vòng lặp độc lập trên primitive arrays | Loop đơn giản, batch và JIT/SIMD khi có lợi | Nhánh, aliasing, FP order và bounds checks. |
| Entity/component có vòng đời riêng | ECS/archetype có identity/generation rõ | Slot reuse, structural changes và command ordering. |
| Cùng batch dùng trong nhiều pass | Pack một lần và reuse immutable hoặc owned buffer | Mutable aliasing, buffer lifetime và thread safety. |
| Tra cứu ngẫu nhiên theo ID | Dense index, primitive map hoặc hash index phù hợp | Skew, hash collisions, memory/cache misses. |
| Hầu hết thời gian chờ DB/network | Giảm roundtrip, batch I/O, cải thiện query | Rewrite layout JVM có thể ít tác động. |

### 13.1. Không ép DOP thành “không dùng object”

Một thiết kế cân bằng có thể dùng:

- **Object/record bất biến** ở boundary để dễ biểu diễn và validate hợp đồng.
- **Primitive arrays** trong kernel lặp nhiều lần để khai thác locality.
- **Domain value** có tên kiểu rõ ở đầu ra, giúp giảm nhầm lẫn đơn vị.
- **Adapter nhỏ** chuyển representation tại những điểm đã được đo.

Tách **cách biểu diễn dữ liệu** khỏi **quy tắc xử lý** thường mang lại lợi ích về testability ngay cả khi hiệu năng không đổi. Hệ thống không cần chuyển mọi object sang struct/array để được xem là áp dụng tư duy DOP.

### 13.2. Tránh đánh đồng SIMD với kết quả benchmark

Một vòng SoA đơn giản có thể tạo điều kiện cho JIT vector hóa, nhưng không bảo đảm Java HotSpot sẽ dùng SIMD. Nếu có `Math.addExact`, nhánh xử lý missing hoặc dependency giữa các lượt tính tổng, JIT có thể không vector hóa theo cách mong đợi.

Nếu muốn nghiên cứu SIMD, tạo **thí nghiệm riêng** với kernel có hợp đồng đầy đủ và dùng JMH/profile/mã máy để xác minh. Đừng tuyên bố code mới “nhanh nhờ SIMD” chỉ vì cấu trúc là `int[]`.

### 13.3. Ownership quan trọng như layout

Nếu nhiều thread cùng đọc/ghi các cột:

- Xác định single-writer ownership, lock hoặc immutable snapshot.
- Không thay mảng `ids[]` xong mới thay `values[]` trong khi reader có thể quan sát.
- Không tái sử dụng buffer còn được reader khác giữ.
- Khi có nhiều batch, xác định vòng đời bộ nhớ và điểm đồng bộ.

Unit test tính đúng một luồng không chứng minh thiết kế thread-safe. Một tối ưu giảm allocation bằng buffer pool có thể tạo race hoặc dữ liệu cũ “rò” sang batch mới nếu ownership không rõ.

## 14. Những anti-pattern khi chọn đường chuyển đổi đầu tiên

| Sai lầm | Vì sao rủi ro | Cách khắc phục |
| --- | --- | --- |
| “Viết lại cả module vì DOP hiện đại hơn” | Không cô lập được nguyên nhân, rollback khó | Chọn một vertical slice có input/output rõ. |
| Chọn code dài nhất thay vì hot path | Phần được sửa có thể không chiếm thời gian đáng kể | Profile và xem tỷ trọng end-to-end. |
| Dùng một benchmark tốt nhất làm tiêu chí | Có thể khác workload thật hoặc chỉ là nhiễu | Đo nhiều input, forks và phân bố. |
| So đường cũ object với kernel mới đã prepacked | Bỏ chi phí conversion | Có phép đo including pack và end-to-end. |
| Chuyển `null` thành 0 | Mất thông tin thiếu | Validity mask và test input biên. |
| Thay `>=` bằng `>` để bớt nhánh | Sai hành vi tại threshold | Golden test và domain contract. |
| Quên ID khi sort các mảng SoA | Tính cảnh báo cho nhầm entity | Test toàn bộ bản ghi và permutation chung. |
| Ghi DB hoặc gửi email cả old lẫn shadow | Side effect trùng | Chỉ một đường authoritative publish; shadow compute-only. |
| So shadow trên hai snapshot khác nhau | Mismatch giả, không phân biệt được logic | Capture input một lần, immutable snapshot. |
| Không đặt ngưỡng rollback trước canary | Khi hồi quy khó quyết định dừng | Định nghĩa guardrails và kill switch trước. |
| Đo 1% traffic rồi mặc định hiệu quả ở 100% | GC, bandwidth, contention và phân bố đổi | Mở rộng có kiểm soát với metrics. |
| Giảm CPU nhưng tăng peak heap vượt giới hạn | OOM hoặc tăng GC | Đo CPU + memory + GC + latency. |
| Dùng p99 của JMH thay p99 ứng dụng | Microbenchmark không mô phỏng I/O/tải thực | Đo p99 trên request end-to-end. |
| Thiết kế mới phụ thuộc thứ tự nhưng gom nhóm tùy tiện | Đảo thứ tự event, sai side effect | Chỉ reorder khi contract cho phép. |
| Xóa code cũ ngay sau prototype | Không còn fallback khi có long-tail bug | Giữ đường cũ trong cửa sổ rollback. |
| Coi No-Go là thất bại của team | Dễ tiếp tục đầu tư vào tối ưu không có lợi ích | Xem quyết định dựa trên bằng chứng là kết quả tốt. |

## 15. Checklist giao một đề xuất migration có thể đo

```text
Tên đường xử lý và một owner chịu trách nhiệm:
Input/output/side effects và vị trí boundary:
Mục tiêu đo: CPU, throughput, p95/p99, GC, memory:
Profiler chứng minh path hiện tại đáng tối ưu:
Tỉ lệ thời gian path trong end-to-end và Amdahl estimate:
Các ứng viên khác và lý do chọn path đầu tiên:
Giá trị, đơn vị, null/missing, rounding, ordering:
Validation/errors và behavior với input xấu:
State ownership, concurrency và snapshot boundaries:
Golden input/output, oracle và trace cho debug:
Dataset: size, skew, variants, hot/cold và missing:
Baseline metrics và phiên bản JDK/JVM/hardware:
Thử nghiệm kernel, including pack, end-to-end:
Chi phí cấp phát, copy, sort, index và serialize:
Có reuse batch không và điểm hòa vốn là bao nhiêu:
SoA validity/ID/metadata có giữ row alignment không:
Feature flag, routing, shadow mode, deduplication:
Canary guardrails, metrics mismatch và exit conditions:
Rollback có an toàn với data format/side effects không:
Kết quả Go/Revise/No-Go/Defer và bằng chứng kèm theo:
Ngày/điều kiện phải đo lại khi workload thay đổi:
```

## 16. Bài tập thực hành: chọn slice đầu tiên trong hệ thống đơn hàng

Một ứng dụng Java phục vụ 120.000 đơn hàng mỗi giờ có ba ứng viên:

**A.** Xử lý giảm giá theo batch: mỗi lần đọc 50.000 `OrderLine`, tính số tiền ưu đãi và bảng tổng hợp. Profiler cho thấy loop này chiếm 35% CPU trong job, có thể replay từ snapshot; có 5% dòng thiếu mã giảm giá.

**B.** Gửi thông báo thanh toán qua email: chạy ít hơn nhưng có retry, idempotency và provider bên ngoài; hiện không có cơ chế shadow an toàn.

**C.** Lấy hồ sơ khách hàng: latency p95 cao nhưng 80% thời gian ở các truy vấn network/database, còn việc tính trên JVM rất ngắn.

### 16.1. Yêu cầu

1. Lập ma trận chấm ba ứng viên theo tác động, đo được, cô lập, rollback và phạm vi. Không mặc định ứng viên có CPU lớn nhất luôn phải chọn nếu rủi ro quá cao.
2. Chọn ứng viên đầu tiên và viết contract card: input, output, currency/rounding, missing code, thứ tự, lỗi, side effects.
3. Đề xuất prototype giữ API hiện tại nhưng chuyển riêng lõi tính ưu đãi sang representation dữ liệu rõ và batch. Nêu cột nào là primitive, cột nào cần validity/ID mapping.
4. Thiết kế golden tests với đơn giá bằng 0, discount bằng 0, discount thiếu, dòng trùng `orderId`, giá trị biên và rounding; không dùng `double` nếu cần tiền chính xác.
5. Dùng profiler và JMH để so baseline, kernel prepacked và including pack; chỉ rõ lần nào tính chuyển đổi layout và lần nào không.
6. Với `p=0,35` và kernel mới nhanh gấp đôi, tính speedup lý tưởng theo Amdahl **trước khi thêm packing**. Giải thích vì sao kết quả cuối có thể thấp hơn.
7. Nếu việc pack tốn 1,2 ms/batch, mỗi pass cũ tốn 0,8 ms và pass mới tốn 0,3 ms, tính số pass tối thiểu cần reuse để đường mới nhanh hơn theo mô hình.
8. Thiết kế shadow không gửi hóa đơn hoặc email hai lần, có metric mismatch và khả năng tái lập.
9. Đề xuất guardrails canary về correctness, CPU/record, p95/p99, GC và peak heap; nêu điều kiện rollback.
10. Giả sử số liệu cho thấy kernel nhanh 2 lần nhưng including pack chậm hơn 20%. Quyết định Go/Revise/No-Go là gì và bạn cần bằng chứng nào trước khi tiếp tục?

### 16.2. Gợi ý phân tích

**Ứng viên A** có thể phù hợp nhất vì loop chiếm CPU đáng kể, xử lý theo batch và có khả năng replay. Ứng viên B cần tách side effect trước; ứng viên C nên bắt đầu từ đo/tối ưu DB/network hơn là đổi object layout.

Với `p=0,35` và `s=2`:

\[
S_{\mathrm{total}}=
\frac{1}{0.65+0.35/2}
=\frac{1}{0.825}\approx1.212.
\]

Đây là speedup lý tưởng khoảng **21,2%**, tương đương giảm thời gian đầu cuối khoảng **17,5%**, khi các phần còn lại không đổi và chưa tính packing. Kết quả thực có thể kém hơn.

Với số giả định ở câu 7, `k > 1,2/(0,8-0,3)=2,4`, nên cần **ít nhất ba pass** mới vượt qua điểm hòa vốn. Nếu ứng dụng chỉ chạy một pass, đây là lý do hợp lý để **Revise** (thử tái sử dụng batch hoặc chuyển representation tại upstream trong một đề xuất riêng) hoặc **No-Go** cho migration hiện tại.

**Kết luận:** Bước chuyển đổi thiết kế đầu tiên nên là **một đường xử lý có tác động đo được, hợp đồng rõ, phạm vi nhỏ và đường quay lui an toàn** — không phải một cuộc viết lại toàn hệ thống. Hãy chọn ứng viên qua profiler và ma trận rủi ro, giữ input/output tương đương, đo cả conversion và xử lý đầu cuối, kiểm thử bằng oracle trước khi canary, rồi chấp nhận kết quả Go, Revise hoặc No-Go theo bằng chứng. Khi làm như vậy, Data-Oriented Programming trở thành một phương pháp tiến hóa hệ thống có kiểm soát; layout, locality, ECS, batch và SIMD chỉ được áp dụng khi phù hợp với dữ liệu và có lợi ích thực tế.
