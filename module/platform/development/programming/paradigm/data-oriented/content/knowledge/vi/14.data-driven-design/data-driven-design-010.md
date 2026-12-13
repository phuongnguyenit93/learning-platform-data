# Tránh tối ưu sớm khi chưa xác định nút thắt và mục tiêu

Một nhóm phát triển muốn tăng tốc API báo cáo đơn hàng. Có người đề xuất thay mọi object bằng mảng nguyên thủy, người khác đề xuất viết lại bằng ECS, thêm SIMD hoặc chuyển toàn bộ dữ liệu sang Structure of Arrays (SoA). Những ý tưởng này có thể hữu ích, nhưng **chưa có mục tiêu đo được và chưa biết đoạn nào thực sự làm hệ thống chậm**. Nếu 70% thời gian của request đang chờ database, việc tăng gấp đôi tốc độ vòng lặp tính tổng hiếm khi giải quyết được vấn đề chính.

Trong **Data-Oriented Programming (DOP)**, “lấy dữ liệu làm trung tâm” không có nghĩa là tối ưu từng byte ngay từ đầu. Ta ưu tiên **hợp đồng dữ liệu rõ ràng, trạng thái biến đổi được kiểm soát, phép xử lý tách khỏi mô hình lưu trữ**, rồi sử dụng quan sát thực tế để quyết định cần cải thiện bố trí bộ nhớ, tính cục bộ, xử lý batch, ECS hoặc SIMD ở đâu. Thiết kế theo dữ liệu bắt đầu bằng câu hỏi **dữ liệu và workload thực sự yêu cầu điều gì**, không phải công nghệ nào đang hấp dẫn.

Bài thuộc chương **Thiết kế theo dữ liệu** của module `DATA_ORIENTED_PROGRAMMING`. Mục tiêu là tạo một quy trình ra quyết định có thể kiểm chứng: xác định thành công, dựng baseline, tìm bottleneck, đề xuất giả thuyết, thay đổi có kiểm soát, đo lại và giữ hoặc hoàn tác tối ưu.

Sau bài học, bạn sẽ có thể:

1. Phân biệt **tối ưu sớm** với thiết kế đúng hợp đồng và tạo khả năng đo đạc từ đầu.
2. Chuyển một yêu cầu mơ hồ như “nhanh hơn” thành **SLO, throughput, latency, giới hạn tài nguyên và ràng buộc tính đúng**.
3. Chọn công cụ đo phù hợp: tracing, metrics, profiling, database plan, allocation profiler và JMH.
4. Dùng định luật Amdahl để ước lượng mức cải thiện tối đa từ một đoạn chương trình.
5. Thực hiện phép thử có đối chứng cho hai cách tra cứu dữ liệu bằng Java 17.
6. Ra quyết định về SoA, ECS, batch, SIMD hoặc thay đổi thuật toán dựa trên bằng chứng, chứ không dựa trên trực giác đơn lẻ.

## 1. “Tối ưu sớm” thực chất là gì?

**Tối ưu sớm** (*premature optimization*) là đưa ra một thay đổi nhằm tăng hiệu năng **trước khi hiểu đầy đủ mục tiêu, tải thực tế hoặc nguyên nhân giới hạn**, khiến chi phí và độ phức tạp có thể lớn hơn lợi ích. Nó khác với việc thiết kế tốt ngay từ đầu.

Ví dụ:

- **Thiết kế cần thiết:** định nghĩa `quantity` là số nguyên dương, giá tiền lưu theo VND, đơn hàng không chứa SKU không tồn tại; xác thực dữ liệu ở biên và kiểm soát overflow.
- **Thiết kế có khả năng mở rộng:** tách hàm tính tổng khỏi lớp truy cập database để có thể benchmark và thay chiến lược tra cứu mà không đổi nghiệp vụ.
- **Tối ưu sớm:** viết SIMD native cho vòng tính trước khi biết API đang tốn 80% thời gian gọi dịch vụ ngoài.
- **Tối ưu có căn cứ:** profiler cho thấy một phép tìm sản phẩm tuyến tính được gọi hàng triệu lần trong batch; thử thay nó bằng bảng tra cứu một lần và đo toàn pipeline.

Quy tắc không phải “đừng tối ưu”, mà là **đừng tối ưu một giả định chưa được kiểm chứng**. Các quyết định không thể đảo ngược hoặc làm dữ liệu phức tạp hơn càng cần bằng chứng mạnh.

### 1.1. Ba câu hỏi phải trả lời trước khi thay mã

1. **Mục tiêu:** kết quả nào cần cải thiện, đến mức nào, trong điều kiện nào?
2. **Bottleneck:** phần nào đang chi phối thời gian, tài nguyên hoặc chi phí khi chạy workload đại diện?
3. **Đánh đổi:** nếu tối ưu thành công, tính đúng, bộ nhớ, GC, độ phức tạp, an toàn đồng thời và khả năng bảo trì thay đổi thế nào?

Nếu thiếu một trong ba câu hỏi, bạn có thể chỉ đang **chuyển chi phí từ nơi này sang nơi khác**: vòng tính nhanh hơn nhưng tiền xử lý, serialization hoặc peak heap tăng; request trung bình nhanh hơn nhưng p99 tệ hơn.

### 1.2. Tránh tối ưu sớm không có nghĩa chấp nhận thiết kế tệ

Có những nguyên tắc nên áp dụng từ đầu dù chưa profiler: giới hạn kích thước batch, tránh truy vấn database mỗi dòng khi đã rõ đó là N+1, bảo vệ khóa tham chiếu, quản lý vòng đời buffer và không dùng kiểu số gây sai tiền. Đó là **bảo đảm tính đúng, năng lực vận hành và cấu trúc dễ thay đổi**, không phải chỉnh từng cache line vì đoán trước.

Trong Data-Oriented Design, cấu trúc dữ liệu vẫn nên phản ánh **các phép truy cập đã biết**. Nhưng hãy phân biệt “có đủ hiểu biết để thiết kế đường dữ liệu” với “đã chứng minh cần bố trí cực đoan”. Có thể bắt đầu bằng record hoặc collection dễ hiểu, sau đó cô lập đường nóng để chuyển sang mảng nguyên thủy khi có lý do.

## 2. Thế nào là một mục tiêu hiệu năng tốt?

“Chạy nhanh”, “ít RAM” hoặc “tối ưu tối đa” không đủ để đưa ra quyết định. Một mục tiêu có ích phải gắn với **đơn vị công việc**, mức tải, phân bố dữ liệu và **ngưỡng chấp nhận**.

Ví dụ một API tạo báo cáo:

| Thành phần mục tiêu | Định nghĩa minh họa |
| --- | --- |
| Chức năng | Tính đúng tổng VND theo các dòng đơn hợp lệ, không bỏ/trùng đơn. |
| Tải | 500 request/giây; danh mục 5.000 SKU; báo cáo 20.000 dòng/request; phân bố SKU thực tế. |
| Độ trễ | p95 `≤ 250 ms`, p99 `≤ 600 ms`, đo ở ranh giới API trong cửa sổ đánh giá xác định. |
| Thông lượng | Duy trì mục tiêu tải mà tỉ lệ lỗi không tăng. |
| Tài nguyên | Không vượt ngân sách heap/CPU, có headroom để hấp thụ burst. |
| Tính đúng | Cùng tổng tiền, cùng trường lỗi và chính sách tra cứu giữa bản cũ và mới. |
| Tác động nghiệp vụ | Báo cáo phục vụ đúng hạn, không làm chậm các request quan trọng khác. |

Các số trên **chỉ là giả định để học cách đặt mục tiêu**, không phải số đo hay SLO do hệ thống bên ngoài công bố.

### 2.1. Throughput, latency và concurrency không phải một

- **Throughput:** số request, bản ghi hoặc tác vụ hoàn thành trong một giây; phải nói rõ “hoàn thành” nghĩa là gì.
- **Latency:** thời gian một request đi từ đầu đến cuối; thường cần xem phân vị p50/p95/p99, không chỉ trung bình.
- **Concurrency:** số công việc đang đồng thời chạy hoặc chờ. Nhiều request cùng chờ I/O cũng làm tăng concurrency mà không nhất thiết tăng throughput.
- **Resource utilization:** CPU, heap, GC, database connection, băng thông mạng hoặc storage IOPS đang được sử dụng đến đâu.
- **Cost per unit:** chi phí để xử lý một đơn vị nghiệp vụ đúng, chẳng hạn đồng tiền/triệu dòng hoặc CPU-ms/request.

Theo **Little's law** trong hệ thống ổn định ở trạng thái trung bình, có thể liên hệ `L = λW`, với `L` là số yêu cầu trung bình trong hệ thống, `λ` là tốc độ đến/hoàn thành trung bình và `W` là thời gian trung bình trong hệ thống. Đây không phải phương trình tính p95/p99 trực tiếp; áp dụng phải xét ranh giới hệ thống, trạng thái ổn định và tải tương ứng.

Khi hệ thống gần bão hòa, **thời gian chờ trong hàng đợi** có thể tăng mạnh. Một tối ưu vòng lặp 10% ở nơi ít được gọi không nhất thiết giảm p99 nếu tài nguyên chung vẫn đang nghẽn.

### 2.2. Chọn SLI/SLO và các “guardrail”

**SLI** là đại lượng dùng để quan sát, như độ trễ end-to-end của request thành công. **SLO** là mục tiêu giá trị của SLI, như ít nhất 95% request dưới 250 ms trong một khoảng đánh giá.

Tối ưu cần có các **guardrail** không được phá:

- Kết quả nghiệp vụ chính xác; phân biệt `null` với `0`, kiểm tra overflow và tham chiếu dữ liệu.
- Tỉ lệ lỗi, timeout hoặc retry không tăng.
- p99 không bị ảnh hưởng nghiêm trọng khi p50 cải thiện.
- Peak heap, GC pauses, băng thông mạng và số kết nối không vượt giới hạn.
- Truy vết, kiểm toán và khả năng rollback không bị mất.

Tối ưu một con số mà phá những ràng buộc còn lại **không phải thành công của hệ thống**.

## 3. Tìm bottleneck trên toàn đường đi dữ liệu

Trong một ứng dụng dữ liệu, thời gian không chỉ nằm ở vòng lặp Java. Một request có thể đi qua truy vấn, giải mã, join dữ liệu, tính toán, serialize và truyền kết quả.

```mermaid
flowchart LR
    A["Request / validation"] --> B["DB / service I/O"]
    B --> C["Decode và tạo snapshot"]
    C --> D["Join / lookup"]
    D --> E["Lõi biến đổi / tính toán"]
    E --> F["Serialize / network"]
    F --> G["Response"]
    H["Queue, scheduler, locks, GC"] -. "có thể ảnh hưởng nhiều bước" .-> D
```

**Bottleneck** là yếu tố đang giới hạn mục tiêu hiện tại trong điều kiện đo cụ thể. Nó có thể dịch chuyển khi tải, dữ liệu hoặc thiết kế thay đổi.

### 3.1. Ví dụ một trace minh họa

Giả sử một trace của **một request đơn lẻ** kéo dài 310 ms:

| Thành phần quan sát trong trace | Thời gian minh họa |
| --- | ---: |
| Chờ hàng đợi trước khi xử lý | 45 ms |
| Truy vấn/chờ database | 205 ms |
| Decode và chuẩn hóa | 15 ms |
| Join và tính tổng | 25 ms |
| Serialize và gửi đáp ứng | 20 ms |
| **Tổng của trace minh họa** | **310 ms** |

Không được cộng **p95 của từng thành phần** rồi gọi là p95 của cả request: các phân vị có thể đến từ **những request khác nhau**. Bảng trên là cách phân tích **một trace**, dùng để định hướng tiếp các phép đo theo phân bố tổng thể.

Nếu thời gian join và tính tổng chỉ 25/310 ms ở trace này, giảm gấp đôi riêng công đoạn đó chỉ tiết kiệm tối đa khoảng 12,5 ms **cho request tương tự**, giả sử các thành phần khác giữ nguyên. Muốn kết luận về p95 phải đo trên nhiều request và tải đại diện.

### 3.2. Đừng lẫn “đoạn dùng nhiều CPU” với “nguyên nhân request chậm”

Một profiler CPU có thể cho thấy 70% **thời gian CPU on-CPU** nằm trong serialization; nhưng request vẫn chờ database hàng trăm mili giây mà CPU profiler không ghi là thời gian CPU. Ngược lại, trace I/O có thể tốt nhưng nhiều request chờ lock hoặc GC.

Hãy chọn quan sát theo loại câu hỏi:

| Câu hỏi | Cách quan sát phù hợp | Không tự trả lời được |
| --- | --- | --- |
| Request chậm ở bước nào? | Distributed tracing, timing theo giai đoạn, queue metrics | CPU instruction nào là nguyên nhân gốc. |
| CPU đang nóng ở hàm nào? | Sampling CPU profiler, JFR hoặc profiler phù hợp | Thời gian bị block hoặc I/O chờ nếu chỉ lấy mẫu on-CPU. |
| Mất thời gian vì object/GC? | Allocation profiling, heap/JFR, GC logs | Cache miss rate chính xác. |
| Database đang nghẽn? | Slow query, execution plan, buffer/cache, wait events | JVM xử lý mảng có hiệu quả không. |
| Cache/TLB có vấn đề? | Performance counters phù hợp CPU/OS | Tự chứng minh được quan hệ nhân quả hay tính đúng đầu ra. |
| Một vòng lặp thay đổi có nhanh hơn không? | Microbenchmark JMH | Mục tiêu p95 end-to-end đã đạt chưa. |

### 3.3. Tải thực tế có thể đổi vị trí nút thắt

- Ở tải thấp, request có thể bị giới hạn bởi độ trễ truy vấn đơn lẻ.
- Ở tải cao, connection pool, queue, GC hoặc băng thông có thể bão hòa.
- Với danh mục nhỏ, tìm kiếm tuyến tính có thể chấp nhận được; khi sản phẩm và số dòng tăng, độ phức tạp thuật toán mới là vấn đề.
- Với batch lớn, heap và tính cục bộ có thể chi phối; batch nhỏ lại bị chi phí khởi tạo/gọi hàm chi phối.

Không có một “nút thắt của ứng dụng” bất biến cho mọi quy mô. **Ghi lại workload khi kết luận.**

## 4. Định luật Amdahl: một tối ưu có trần lợi ích

Định luật Amdahl giúp ước lượng **tăng tốc tối đa của toàn công việc** khi chỉ một phần được cải thiện:

\[
S_{\text{total}}=\frac{1}{(1-p)+p/s}
\]

Trong đó:

- `p` là **tỉ trọng thời gian baseline** dành cho phần sẽ tối ưu (trong một mô hình công việc cố định).
- `s` là hệ số tăng tốc riêng phần đó, ví dụ `s=4` nghĩa là phần đó chạy nhanh gấp bốn.
- `S_total` là hệ số tăng tốc toàn bộ công việc theo mô hình.

**Ví dụ 1.** Nếu vòng lặp tính toán chiếm `p=0,20` và ta làm nó nhanh gấp `s=4`:

\[
S_{\text{total}}=\frac{1}{0{,}8+0{,}2/4}
=\frac{1}{0{,}85}\approx1{,}176.
\]

Toàn công việc chỉ nhanh hơn khoảng **1,18 lần**, tương đương thời gian giảm khoảng **15%**, dù đoạn đã tối ưu nhanh gấp bốn.

**Ví dụ 2.** Nếu phép join/tra cứu chiếm `p=0,70` và được làm nhanh gấp đôi:

\[
S_{\text{total}}=\frac{1}{0{,}3+0{,}7/2}
=\frac{1}{0{,}65}\approx1{,}538.
\]

Trường hợp này có cơ hội cải thiện lớn hơn vì tập trung đúng phần đang chi phối thời gian.

| Phần thời gian baseline `p` | Tăng tốc riêng phần `s` | Tăng tốc tổng theo mô hình |
| ---: | ---: | ---: |
| 10% | 2× | ≈ 1,05× |
| 20% | 4× | ≈ 1,18× |
| 50% | 2× | ≈ 1,33× |
| 70% | 2× | ≈ 1,54× |
| 90% | 10× | ≈ 5,26× |

### 4.1. Giới hạn của ước lượng Amdahl

Đây là một **mô hình về thời gian tổng cho workload cố định**, không trực tiếp dự đoán p99, mức bão hòa queue, CPU frequency, GC hoặc tốc độ của hệ thống phân tán. Nếu tối ưu làm thay đổi workload, sinh thêm cấp phát, tăng contention hoặc khiến nút thắt chuyển sang I/O, con số thực tế có thể rất khác.

Sử dụng Amdahl để **lọc các ý tưởng lợi ích tiềm năng nhỏ**, không thay benchmark. Nếu một đoạn chỉ chiếm 1% thời gian, viết lại bằng SIMD với chi phí bảo trì cao thường khó hợp lý trừ khi có yêu cầu đặc biệt về tổng chi phí tài nguyên hoặc đường đi thời gian thực.

## 5. Thiết kế thí nghiệm có đối chứng

Sau khi có baseline, chuyển nhận định thành một giả thuyết **có thể bác bỏ**.

**Giả thuyết mơ hồ:** “Mảng nguyên thủy chắc chắn nhanh hơn vì locality.”

**Giả thuyết kiểm chứng được:** “Trong batch 100.000 dòng, có danh mục 10.000 SKU và báo cáo chỉ cần tra giá theo `sku`, xây một chỉ mục `sku → price` trước khi tính sẽ giảm thời gian tính tổng so với quét toàn bộ danh mục cho mỗi dòng; nếu tính cả chi phí xây chỉ mục, biến thể vẫn đạt mục tiêu throughput trên workload thực tế.”

Một thí nghiệm rõ ràng cần có:

1. **Biến độc lập:** chỉ thay chiến lược tra cứu, hoặc chỉ thay bố trí, hoặc chỉ thay thứ tự đọc.
2. **Biến phụ thuộc:** thời gian, throughput, allocation, GC, cache/TLB, tổng chi phí.
3. **Các yếu tố kiểm soát:** cùng bản dữ liệu, cùng số dòng, cùng kiểu tiền, cùng cách kiểm tra và cùng JVM.
4. **Tính đúng:** kiểm thử rằng hai cách cho cùng kết quả, lỗi và ranh giới trạng thái.
5. **Tiêu chí chấp nhận:** cải thiện đủ lớn trên mục tiêu end-to-end, trong sai số đo và không vi phạm guardrail.
6. **Tiêu chí bác bỏ:** lợi ích biến mất khi tính cả chuẩn bị/chuyển đổi, hoặc kết quả khác vì lỗi.

Đừng cùng lúc chuyển từ `List<Order>` sang SoA, thay thuật toán O(N²) thành O(N), đổi số luồng và nâng JDK rồi khẳng định rằng **SoA** là nguyên nhân của toàn bộ cải thiện. Hãy tách biến thể hoặc thiết kế phép thử nhiều yếu tố có phân tích phù hợp.

## 6. Case study Java 17: sửa cách tra cứu trước khi viết SIMD

Một công đoạn báo cáo nhận danh mục sản phẩm và các dòng đơn hàng. Mỗi `Line` có khóa `sku`, số lượng và mã đơn. Yêu cầu là tính **tổng tiền VND**, không thay đổi dữ liệu đầu vào.

Có hai chiến lược:

- **Quét tuyến tính:** với mỗi dòng đơn, quét `List<Product>` đến khi tìm thấy SKU.
- **Dùng chỉ mục:** xây `Map<String, Long>` một lần, rồi tra theo SKU cho mỗi dòng.

Nếu danh mục có `P` sản phẩm và có `L` dòng đơn, quét tuyến tính tốn tối đa **O(L×P)** phép so sánh SKU; xây bảng băm tốn trung bình **O(P)**, tra cứu tốn trung bình **O(L)** khi hashing phân bố tốt. Ký hiệu Big-O không tự xác định cấu hình nào nhanh hơn với batch nhỏ: xây chỉ mục tốn bộ nhớ, hashing và công sức chuẩn bị.

### 6.1. Hợp đồng và ranh giới công việc

Trước khi đo, thống nhất:

- `sku` là khóa sản phẩm ổn định và **duy nhất** trong danh mục; chuỗi ID không rỗng.
- `quantity` là số nguyên dương; `priceVnd` là số nguyên `long` không âm.
- Không silently bỏ dòng có SKU không tồn tại: cả hai thuật toán phải báo lỗi.
- Tổng được tính bằng `Math.multiplyExact` và `Math.addExact` để phát hiện tràn `long`.
- Không sửa danh mục hoặc dòng đơn từ bên ngoài khi đang lấy snapshot; `Product` và `Line` là record bất biến.
- Giá dùng để tính là giá đã chọn cho **cùng một snapshot nghiệp vụ**; nếu báo cáo cần giá lịch sử, phải lưu giá tại thời điểm giao dịch hoặc phiên bản bảng giá, không ngầm tra giá hiện tại.
- Phần tạo dữ liệu, validation, xây chỉ mục và tính tổng có thể đo **riêng**; khi đánh giá end-to-end phải cộng đủ các công đoạn thực tế.

### 6.2. Mã Java 17 chạy độc lập

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class OrdersTotalExperiment {
    record Product(String sku, long priceVnd) {}
    record Line(String orderId, String sku, int quantity) {}
    record Prepared(List<Product> products, List<Line> lines) {}

    static boolean validId(String value) {
        return value != null && !value.isBlank();
    }

    static Prepared prepare(List<Product> sourceProducts,
                            List<Line> sourceLines) {
        Objects.requireNonNull(sourceProducts, "products");
        Objects.requireNonNull(sourceLines, "lines");
        // Record và String bất biến; danh sách được snapshot trước khi xử lý.
        List<Product> products = List.copyOf(sourceProducts);
        List<Line> lines = List.copyOf(sourceLines);

        Set<String> seen = new HashSet<>();
        for (Product product : products) {
            if (!validId(product.sku()) || product.priceVnd() < 0) {
                throw new IllegalArgumentException("Sản phẩm không hợp lệ");
            }
            if (!seen.add(product.sku())) {
                throw new IllegalArgumentException(
                    "SKU bị trùng: " + product.sku());
            }
        }
        for (Line line : lines) {
            if (!validId(line.orderId()) || !validId(line.sku()) ||
                line.quantity() <= 0) {
                throw new IllegalArgumentException("Dòng hàng không hợp lệ");
            }
        }
        return new Prepared(products, lines);
    }

    static Map<String, Long> indexCatalog(List<Product> products) {
        Map<String, Long> index = new HashMap<>();
        for (Product product : products) {
            Long previous = index.putIfAbsent(
                product.sku(), product.priceVnd());
            if (previous != null) {
                throw new IllegalArgumentException(
                    "SKU bị trùng: " + product.sku());
            }
        }
        return Map.copyOf(index);
    }

    static long totalByScan(Prepared input) {
        long total = 0L;
        for (Line line : input.lines()) {
            Long price = null;
            for (Product product : input.products()) {
                if (product.sku().equals(line.sku())) {
                    price = product.priceVnd();
                    break; // Danh mục đã được kiểm tra không trùng SKU.
                }
            }
            if (price == null) {
                throw new IllegalArgumentException(
                    "SKU không tồn tại: " + line.sku());
            }
            total = Math.addExact(total,
                Math.multiplyExact((long) line.quantity(), price));
        }
        return total;
    }

    static long totalByIndex(Prepared input,
                             Map<String, Long> prices) {
        long total = 0L;
        for (Line line : input.lines()) {
            Long price = prices.get(line.sku());
            if (price == null) {
                throw new IllegalArgumentException(
                    "SKU không tồn tại: " + line.sku());
            }
            total = Math.addExact(total,
                Math.multiplyExact((long) line.quantity(), price));
        }
        return total;
    }

    public static void main(String[] args) {
        Prepared input = prepare(
            List.of(
                new Product("BUT", 5_000L),
                new Product("SACH", 40_000L),
                new Product("VO", 12_000L)
            ),
            List.of(
                new Line("DH-01", "BUT", 2),
                new Line("DH-01", "SACH", 2),
                new Line("DH-02", "VO", 3)
            ));

        Map<String, Long> prices = indexCatalog(input.products());
        long scan = totalByScan(input);
        long indexed = totalByIndex(input, prices);

        // 2*5000 + 2*40000 + 3*12000 = 126000 VND.
        if (scan != 126_000L || scan != indexed) {
            throw new AssertionError("Hai cách tính không tương đương");
        }
        System.out.println(indexed); // 126000.
    }
}
```

### 6.3. Điều gì thực sự được tối ưu?

Thuật toán dùng `Map` cải thiện **độ phức tạp tra cứu** khi `L` và `P` đủ lớn. Nó không cần SIMD, không yêu cầu thay mọi object bằng mảng và không nhất thiết tác động nhiều đến cache line. Với dữ liệu lớn, một `HashMap` còn có chi phí phân bổ nút/bucket và truy cập bộ nhớ ngẫu nhiên; chính vì vậy **phải đo**, không suy từ Big-O rằng nó thắng với mọi `P`.

Lưu ý `prepare` dùng `List.copyOf`: sao chép container thành snapshot đọc-only, không chụp sâu mọi object có thể mutable. Trong ví dụ, `Product`/`Line` là record chỉ chứa `String` và các kiểu nguyên thủy, nên dữ liệu thành phần mang tính bất biến; với input từ JSON/bên thứ ba, cần validate cả hình dạng trước khi gọi. Cách này cũng **không phải transaction với database**: nếu nhiều tác vụ cùng thay bảng giá khi chạy, tầng điều phối phải chọn một snapshot phiên bản nhất quán.

Đối với báo cáo chạy lặp lại trên cùng danh mục, chỉ mục có thể được xây một lần và dùng lại. Nếu mỗi request chỉ tra đúng một SKU và danh mục có ba sản phẩm, thời gian xây `Map` có thể tốn hơn một lần quét. **Hãy đo vòng đời của chỉ mục** cùng các lần tra cứu thực tế.

## 7. Benchmark không tách rời hợp đồng và chi phí chuẩn bị

Một đoạn `System.nanoTime()` chạy một lần không đủ tin cậy trên JVM: JIT warmup, GC, CPU frequency, cache nóng/lạnh và tối ưu bỏ phép tính có thể làm sai lệch kết quả. Dùng **JMH** để đo một công đoạn nóng, nhưng không dùng microbenchmark thay cho phép đo end-to-end.

### 7.1. Khung JMH cho hai chiến lược tra cứu

Mã bên dưới là một **benchmark riêng**, dự kiến đặt trong cùng package với `OrdersTotalExperiment` và có dependency JMH (thư viện không nằm sẵn trong JDK). Nó dùng đúng các phương thức của ví dụ trên:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MILLISECONDS)
@Warmup(iterations = 4)
@Measurement(iterations = 6)
@Fork(2)
public class CatalogLookupBench {
    @Param({"64", "2048"})
    public int productCount;

    @Param({"100", "2000"})
    public int lineCount;

    private OrdersTotalExperiment.Prepared input;
    private Map<String, Long> index;

    @Setup(Level.Trial)
    public void prepareData() {
        List<OrdersTotalExperiment.Product> products =
            new ArrayList<>(productCount);
        List<OrdersTotalExperiment.Line> lines =
            new ArrayList<>(lineCount);

        for (int i = 0; i < productCount; i++) {
            products.add(new OrdersTotalExperiment.Product(
                "SKU-" + i, 1_000L + i));
        }
        for (int i = 0; i < lineCount; i++) {
            lines.add(new OrdersTotalExperiment.Line(
                "DH-" + (i / 10), "SKU-" + (i % productCount), 1));
        }
        input = OrdersTotalExperiment.prepare(products, lines);
        index = OrdersTotalExperiment.indexCatalog(input.products());

        if (OrdersTotalExperiment.totalByScan(input) !=
            OrdersTotalExperiment.totalByIndex(input, index)) {
            throw new AssertionError("Baseline và biến thể khác nhau");
        }
    }

    @Benchmark
    public long linearLookup() {
        return OrdersTotalExperiment.totalByScan(input);
    }

    @Benchmark
    public long indexedLookup() {
        return OrdersTotalExperiment.totalByIndex(input, index);
    }
}
```

Ở đây:

- Cùng `input` và cùng phép nhân/cộng `Math.*Exact`, chỉ thay cách lấy giá.
- `productCount`, `lineCount` được kiểm tra ở vài quy mô để quan sát điểm hòa vốn.
- `@Setup(Level.Trial)` tạo catalog và chỉ mục ngoài vùng `@Benchmark`; vì vậy đây là phép đo **tra cứu khi chỉ mục đã tồn tại**, **không** phải tổng chi phí xây chỉ mục mỗi request.
- JMH tiêu thụ giá trị trả về của benchmark; kiểm thử ở `prepareData` giữ đầu ra tương đương.
- Dãy SKU ở ví dụ có phân bố lặp theo chu kỳ rất đều. Workload sản xuất có thể thiên lệch (một vài SKU cực phổ biến), cần benchmark **thêm phân bố đại diện**, chứ không suy kết quả từ dataset nhân tạo này.

### 7.2. Đo cả chi phí end-to-end

Ngoài microbenchmark trên, thực hiện phép đo luồng đầy đủ:

```text
Thời gian baseline:
  đọc dữ liệu + chuẩn hóa + quét catalog cho từng dòng
  + tính tổng + xuất đáp ứng

Thời gian biến thể:
  đọc dữ liệu + chuẩn hóa + xây/cập nhật chỉ mục khi cần
  + lookup bằng chỉ mục + tính tổng + xuất đáp ứng
```

Nếu catalog được cập nhật liên tục, **chi phí duy trì chỉ mục và tính nhất quán phiên bản** cũng thuộc workload. Nếu bảng sản phẩm chỉ được tải một lần mỗi giờ, chi phí xây chỉ mục có thể được khấu hao qua nhiều báo cáo. Nếu mỗi request có danh mục mới và chỉ 10 dòng, lợi ích có thể biến mất.

Đo thêm allocation/GC, peak heap, error rate và độ trễ p95/p99 của API, không chỉ số mili giây của vòng tính.

## 8. Khi nào bố trí bộ nhớ và tính cục bộ mới là nút thắt?

Sau khi giảm các chi phí thuật toán và I/O rõ ràng, có thể phát hiện một vòng quét số học lớn thực sự chi phối CPU và bộ nhớ. Đây là lúc cân nhắc **AoS/SoA, cache locality, prefetch, ECS, batch, SIMD**.

### 8.1. AoS và SoA: tối ưu theo thao tác thật sự

Giả sử mô phỏng có vị trí và vận tốc:

```java
record Particle(float x, float y, float vx, float vy) {}

// AoS ở mức mô hình logic trên Java 17:
Particle[] objects = new Particle[1_000_000];

// SoA với dữ liệu primitive nằm trong các cột riêng:
float[] x = new float[1_000_000];
float[] y = new float[1_000_000];
float[] vx = new float[1_000_000];
float[] vy = new float[1_000_000];

for (int i = 0; i < x.length; i++) {
    x[i] += vx[i] * 0.016f;
    y[i] += vy[i] * 0.016f;
}
```

Với Java 17 thông thường, `Particle[]` là mảng **tham chiếu tới object `Particle`**, không phải một vùng struct inline. SoA cho phép vòng lặp đọc các cột primitive liên tục và có thể tăng locality. Nhưng kết luận “nhanh hơn” vẫn tùy CPU/JDK, cache, phép toán, branch, số lần chuyển đổi và cách cấp phát.

Nếu chỉ chạy vòng mô phỏng một lần rồi xuất dữ liệu dưới dạng object, **chi phí dựng SoA và chuyển ngược** có thể lớn hơn phần được tiết kiệm. Nếu cần chạy hàng nghìn vòng trên cùng dữ liệu, lợi ích được khấu hao tốt hơn.

### 8.2. ECS là cách tổ chức truy cập, không phải giấy chứng nhận hiệu năng

Trong Entity Component System (ECS), một system có thể duyệt dày đặc những entity sở hữu `Position` và `Velocity`. Các engine dùng archetype/chunk có thể giúp system truy cập những component cần thiết gần nhau.

Nhưng cần đo:

- Entity có thường xuyên đổi archetype, gây sao chép component hoặc cập nhật chỉ số không?
- System có phải tìm ngẫu nhiên component của entity khác bằng khóa ID không?
- Hai system đọc/ghi cùng dữ liệu có contention hoặc chờ lịch chạy không?
- Chi phí tạo/destroy entity và quản lý generation handle là bao nhiêu?
- Có giữ đúng quan hệ component theo entity sau swap-remove hoặc compact không?

Nếu không biết đường truy cập của system và chưa có bằng chứng memory stalls, **chuyển toàn ứng dụng sang ECS có thể chỉ tăng độ phức tạp**.

### 8.3. Batch và SIMD: đừng chữa bệnh bằng sai thuốc

**Batch** có thể giảm overhead I/O, số lần gọi hàm/hệ thống hoặc chi phí điều phối; đồng thời cho phép chuẩn hóa dữ liệu rồi tính liên tục. Nhưng batch quá lớn có thể tăng peak heap, latency và thời gian chờ công bố kết quả.

**SIMD** có thể tăng số phần tử số học xử lý trên mỗi nhóm lệnh, nhưng chỉ hữu ích khi vòng tính phù hợp, dữ liệu được bố trí tốt và **giới hạn thực sự nằm ở năng lực tính toán/vòng lặp**. Nếu request vẫn chờ database, vectorization không giúp nhiều. Nếu bộ nhớ đã bão hòa băng thông, vector hóa có thể không tăng throughput như mong đợi.

Không đổi tiền `long` theo VND sang `float` chỉ để dễ SIMD: như vậy có thể phá chính xác nghiệp vụ. Những phép tổng, giảm trừ hay làm tròn cần giữ hợp đồng giống nhau trước và sau khi đổi chiến lược tính.

### 8.4. Chọn mức can thiệp theo chi phí và khả năng đảo ngược

| Phát hiện thực tế | Giả thuyết nên thử đầu tiên | Chưa nên làm vội |
| --- | --- | --- |
| DB queries nhiều, dấu hiệu N+1 | Batch fetch, join/plan/index DB có căn cứ | Thay tất cả object Java bằng SoA. |
| Tra cứu tuyến tính lặp lại rất nhiều | Xây index `Map` một lần, đo điểm hòa vốn | Viết SIMD cho phép so sánh `String`. |
| Tạo quá nhiều wrapper `Integer` | Giữ primitive trong đoạn xử lý nóng | Viết lại toàn bộ API để không dùng collection. |
| Cache/TLB miss và pointer chasing chi phối | Thử mảng primitive, SoA hoặc chunk, đo lại | Đổi mọi mô hình nghiệp vụ sang ECS. |
| Lock contention/false sharing | Shard dữ liệu, giảm shared mutation, xem `LongAdder` nếu phù hợp | Chèn padding thủ công không đo. |
| Băng thông đã bão hòa | Giảm bytes/element, tăng reuse, giảm copy | Prefetch thêm vô hạn. |
| CPU arithmetic thực sự chi phối | Thử thay thuật toán/vòng tính, SIMD khi phù hợp | Làm phức tạp hệ thống phân tán không liên quan. |

## 9. Đo đúng trên JVM và hệ thống thật

### 9.1. Mỗi công cụ trả lời một câu hỏi khác nhau

- **Metrics + tracing:** xem phân bố request, queue, I/O, lỗi, latency end-to-end và các span có ý nghĩa.
- **JFR và GC logs:** phát hiện allocation, safepoint, GC pauses, thread state và một số hiện tượng runtime, tùy cấu hình.
- **CPU profiler:** xem những phương thức và stack đang tiêu thụ CPU trên một workload cụ thể.
- **Allocation/heap profiler:** xem số object, đường cấp phát và bộ nhớ giữ lại.
- **Execution plan của database:** biết query scan/index/join, số dòng thực/ước lượng và wait liên quan.
- **JMH:** đo phép tính nhỏ trong điều kiện JVM được kiểm soát; tránh dùng thay một bài load test.
- **Hardware counters:** quan sát L1/L2/LLC, TLB, bandwidth, branch và memory stalls **nếu CPU/OS hỗ trợ**, nhưng event và ý nghĩa không hoàn toàn di động.

Không được gọi `cache-misses / instructions` là cache miss rate theo truy cập cache: đó là một đại lượng theo lệnh, gần với **MPKI** nếu nhân `1000`. Miss rate phải dùng **cùng loại sự kiện và phạm vi** ở tử số, mẫu số. Một counter generic `cache-misses` không mặc định chính là L1D misses ở mọi CPU.

### 9.2. Khi đo JVM, luôn ghi điều kiện

```text
CPU / RAM / kiến trúc / hệ điều hành:
JDK version / JVM build / GC / heap flags:
Số thread, kích thước pool, concurrency thực tế:
Kích thước dữ liệu và phân bố khóa:
Trạng thái dữ liệu (cache nóng/lạnh, phần trăm thiếu):
Warmup, iteration, fork hoặc lịch load test:
Phương thức đo thời gian và ranh giới công việc:
Số đo p50/p95/p99, throughput, lỗi và chi phí:
Allocation, GC, CPU và bandwidth:
Các counter chỉ rõ tên event, không suy đoán cấp cache:
Kiểm thử tính đúng trước/sau:
```

Một phép đo tốt cần **tái lập được** với cùng dữ liệu và phiên bản. Không trích một lần đo trên laptop thành kết luận vĩnh viễn cho máy chủ sản xuất.

### 9.3. Diễn giải kết quả có bất định

Không chọn biến thể chỉ vì nó hơn baseline 1% trong một lần chạy. Chạy nhiều lần/fork, ghi độ phân tán và xác định **mức cải thiện nhỏ nhất có ý nghĩa thực tế**. Ngay cả kết quả có ý nghĩa thống kê cũng phải đủ lớn để bù chi phí bảo trì, rủi ro lỗi và ngân sách tài nguyên.

Ngoài ra, **tương quan không tự chứng minh nhân quả**: thấy cache miss giảm cùng thời gian giảm là một gợi ý mạnh, nhưng một thay đổi có thể đồng thời làm giảm số lệnh hoặc cấp phát. Muốn quy nguyên nhân, cần đối chứng bổ sung hoặc phân tích counter/profiler.

## 10. Thiết kế DOP giúp trì hoãn tối ưu mà không khóa đường phát triển

Tách dữ liệu và xử lý là cách **giảm chi phí thay đổi biểu diễn**, chứ không phải lý do đẩy mọi dữ liệu vào mảng từ đầu.

### 10.1. Ba ranh giới nên làm rõ

1. **Ranh giới vào:** nhận JSON/DB/event, xác thực kiểu, khóa, giá trị thiếu, đơn vị và phiên bản; tạo snapshot hoặc vùng sở hữu rõ.
2. **Lõi xử lý:** hàm nhận dữ liệu có hợp đồng rõ và trả kết quả, hạn chế I/O và mutation chia sẻ để dễ kiểm thử/benchmark.
3. **Ranh giới ra:** serialize hoặc công bố kết quả, kiểm soát transaction/idempotency, thông tin lỗi và khả năng quan sát.

```mermaid
flowchart LR
    A["Input / adapters"] --> B["Validate và snapshot"]
    B --> C["Pure-ish domain processing"]
    C --> D["Output / commit"]
    P["Profile / benchmark"] -. "đo bottleneck" .-> C
    O["Counters + traces"] -. "quan sát end-to-end" .-> A
    O -.-> D
```

“Pure-ish” ở đây nghĩa là **tách tác dụng phụ hạ tầng**, giữ quyền sở hữu dữ liệu rõ; bên trong một vòng nóng có thể dùng buffer mutable thuộc quyền sở hữu độc quyền để tránh cấp phát. Không phải mọi thao tác DOP bắt buộc sao chép toàn bộ mảng ở mỗi bước.

### 10.2. Giữ API ổn định, thay chiến lược bên trong

Một hợp đồng đơn giản có thể nói: “Cho danh mục và các dòng đã xác thực, trả tổng tiền hoặc lỗi”. Chiến lược có thể lần lượt là `List`, `Map`, bảng theo cột hoặc một index tái sử dụng.

Nếu tầng gọi chỉ phụ thuộc **ngữ nghĩa**, ta có thể thay implementation mà không làm lan truyền quyết định tối ưu khắp chương trình. Điều này giúp giữ một baseline đơn giản phục vụ kiểm thử đối chiếu, đồng thời thực nghiệm biến thể mới.

**Tránh overengineering:** đừng viết một framework chiến lược trừu tượng phức tạp chỉ vì *có thể một ngày nào đó* cần SIMD. Chỉ tạo seam hoặc interface khi đó là ranh giới nghiệp vụ/công nghệ thật và việc đo/thay thế có lợi.

### 10.3. Snapshot và mutation có kiểm soát

Snapshot bất biến hoặc read-only giúp đo lặp lại mà không bị luồng khác sửa. Tuy nhiên, chuyển mọi biến đổi sang copy toàn bộ `N` phần tử cũng có chi phí O(N) và allocation riêng. Với batch lớn, một **buffer mutable độc quyền** trong một stage có thể vừa dễ hiểu vừa nhanh.

Vấn đề cần giải không phải “mutable hay immutable tuyệt đối”, mà là **ai được phép sửa, vào thời điểm nào, và khi nào trạng thái mới được công bố**. Nếu nhiều stage cùng ghi một mảng hoặc SoA bị thay riêng từng cột, phép tính có thể nhanh nhưng đầu ra sai.

## 11. Dừng, giữ hoặc rollback một tối ưu bằng tiêu chí nào?

Trước khi viết mã, có thể ghi một quyết định nhỏ:

| Tiêu chí | Câu hỏi xác minh |
| --- | --- |
| Mục tiêu | Có đạt SLO/throughput/CPU-budget đã định dưới tải đại diện không? |
| Tính đúng | Mọi bất biến, số lượng dòng, giá trị thiếu, overflow, khóa và lỗi vẫn giống hợp đồng không? |
| Hiệu năng | Cải thiện có vượt nhiễu đo và ngưỡng có ý nghĩa không? |
| Chi phí bổ sung | Có tăng heap, GC, IO, cache pressure hay thời gian build index không? |
| Độ phức tạp | Code có khó đọc/debug/kiểm thử hơn, phụ thuộc JVM cụ thể không? |
| Khả năng vận hành | Có dashboard, feature flag/cấu hình, cảnh báo và đường quay lui không? |
| Độ bền | Có cần benchmark lại sau khi đổi workload, JDK hoặc phần cứng không? |

Nếu tối ưu chỉ cải thiện microbenchmark nhưng làm p95 thực tế xấu hơn, hãy **rollback** hoặc giữ sau một flag cho nghiên cứu tiếp. Không biến một kết quả đo địa phương thành lựa chọn kiến trúc dài hạn.

### 11.1. Một quyết định mẫu

```text
Mục tiêu: p95 report API <= 250 ms ở 500 req/s.
Baseline: p95 340 ms; nhiều trace có thời gian DB wait lớn.
Giả thuyết H1: giảm N+1 queries giảm p95 nhiều hơn chỉnh vòng tính.
Thử nghiệm H1: batch fetch; cùng dữ liệu/quy tắc, đo p95 và lỗi.
Giả thuyết H2: nếu CPU lookup còn nóng, dùng Map tái sử dụng.
Guardrail: tổng VND và lỗi tham chiếu không đổi, heap/GC trong ngưỡng.
Quyết định: ưu tiên H1; chỉ làm H2 nếu profiler còn xác nhận.
Rollback: giữ đường xử lý baseline và tiêu chí bật/tắt rõ.
```

Các giá trị trên chỉ là **kịch bản minh họa**, không khẳng định một hệ thống thật đã đạt kết quả nào.

## 12. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Thấy code chậm rồi chuyển toàn bộ sang SoA | Tăng công sửa và nguy cơ lỗi chỉ số, chưa giải quyết DB wait | Đo trace, CPU, heap trước; tối ưu đường nóng. |
| Dựa vào Big-O rồi khẳng định Map luôn nhanh hơn | Bỏ chi phí hash/build index và kích thước nhỏ | Đo điểm hòa vốn và tần suất tái sử dụng. |
| Lấy p95 từng span cộng thành p95 request | Tổng hợp phân vị sai về thống kê | Quan sát trace của từng request và phân vị end-to-end. |
| Tập trung p50 bỏ p99 và error rate | Tail latency/timeout có thể xấu đi | Đặt guardrail p95/p99 và lỗi. |
| So sánh baseline có validation với bản tối ưu bỏ validation | Benchmark không tương đương, nguy cơ tính sai | Giữ hợp đồng và tách chi phí validation theo mục đích đo. |
| Benchmark chỉ 1 lần `nanoTime` | Warmup/JIT/GC nhiễu | JMH và nhiều lần chạy; kiểm thử end-to-end riêng. |
| Đổi nhiều yếu tố cùng lúc | Không biết thay đổi nào đem lại lợi ích | Thử một biến hoặc thiết kế thí nghiệm đa yếu tố. |
| Tối ưu vòng CPU khi DB/I/O chi phối | Toàn request cải thiện rất ít | Dùng Amdahl để xét trần lợi ích. |
| Bỏ thời gian chuyển AoS ↔ SoA | End-to-end có thể chậm hơn | Đo allocation, copy và peak heap. |
| “Cứ dùng ECS/SIMD là nhanh” | Không tính data access, scheduler và bandwidth | Profile workload thật, đo CPU/JVM đích. |
| Tính tổng tiền qua `float` cho tiện vector | Có thể mất chính xác nghiệp vụ | Giữ đơn vị tiền và kiểm soát overflow. |
| Coi pass unit test là bằng chứng hiệu năng | Chưa biết throughput/latency dưới tải | Load test và benchmark riêng. |
| Coi cache miss thấp là thành công | Thuật toán có thể nhiều lệnh hơn hoặc dữ liệu đã ở cache | Đo thời gian, MPKI/bandwidth/stalls khi phù hợp. |
| Không có đường rollback | Tối ưu gây sự cố khó quay lại | Giữ baseline/flag và cách so sánh kết quả. |

## 13. Checklist quyết định trước mỗi tối ưu

```text
Vấn đề nghiệp vụ và SLO/guardrail cụ thể:
Workload đại diện: dữ liệu, kích thước, phân bố, concurrency:
Baseline end-to-end và bằng chứng điểm nóng:
Giới hạn chính: I/O, query plan, CPU, cache, GC, lock, bandwidth:
Phần thời gian có thể tác động và trần lợi ích Amdahl:
Giả thuyết có thể bác bỏ bằng số liệu nào:
Biến chủ đích và các yếu tố phải giữ nguyên:
Hợp đồng giá trị, ID, thứ tự, null, tiền và overflow:
Có bao nhiêu lần chạy để giảm nhiễu đo:
Có đo chi phí chuẩn bị, copy, lập index, phân bổ và GC không:
Metrics/counter có cùng ranh giới và mẫu số đúng không:
SoA/ECS/batch/SIMD có thực sự phù hợp với đường truy cập không:
Đầu ra baseline và variant có tương đương không:
Chi phí bảo trì, độ phức tạp, memory budget có chấp nhận được:
Tiêu chí giữ, dừng, rollback và thời điểm phải đo lại:
```

**Bài tập thực hành.** Một ứng dụng quản lý kho tạo báo cáo cuối ngày từ **2 triệu dòng giao dịch** và **30.000 SKU**. Hiện tại p95 là **1,8 giây**, mục tiêu **dưới 1 giây**, tỉ lệ lỗi không quá **0,1%** và hệ thống chỉ còn 512 MiB headroom heap lúc tải đỉnh. Các con số này là dữ liệu giả định của bài tập.

1. Liệt kê SLI/SLO, guardrail về tính đúng, ngân sách tài nguyên và điều kiện tải cần cố định.
2. Đề xuất sơ đồ tracing tách thời gian chờ database, decode, lookup, tổng hợp, serialize, GC/queue.
3. Nếu profiler cho biết 15% thời gian trên một workload cố định thuộc phép tìm SKU, dùng Amdahl để ước lượng cải thiện tối đa khi tối ưu nó nhanh gấp 4. Giải thích vì sao con số không dự đoán trực tiếp p95.
4. Thiết kế hai phép thử: (a) quét danh mục vs `Map` có tính cả xây chỉ mục; (b) AoS vs SoA cho một phép cộng số lượng đã xác thực. Giữ đúng giá trị, thứ tự và tập dòng ở cả hai.
5. Viết test cho SKU không tồn tại, SKU bị trùng, `quantity = 0` không hợp lệ theo hợp đồng giả định, `priceVnd = 0` hợp lệ và overflow khi nhân/cộng.
6. Lập kế hoạch JMH cho vòng lookup và load test cho API, chỉ rõ phép đo nào *không* chứng minh được mục tiêu p95.
7. Đề xuất thứ tự ưu tiên các thay đổi nếu database wait vẫn chiếm hơn một nửa latency. Giải thích khi nào nên dừng lại, triển khai hoặc rollback.

**Kết luận:** Tránh tối ưu sớm không phải từ chối hiệu năng, mà là **tối ưu có mục tiêu và bằng chứng**. Một chương trình DOP tốt giữ hợp đồng dữ liệu, quyền sở hữu và ranh giới xử lý minh bạch để có thể thay chiến lược khi cần. Hãy bắt đầu từ **SLO và workload**, đo baseline, tìm bottleneck, ước lượng trần lợi ích, thử nghiệm có đối chứng, xác nhận tính đúng rồi đo lại toàn pipeline. Chỉ khi dữ liệu chỉ ra vấn đề về bố trí bộ nhớ, tính cục bộ, ECS, batch hoặc SIMD mới nên chi thêm độ phức tạp cho những kỹ thuật đó.
