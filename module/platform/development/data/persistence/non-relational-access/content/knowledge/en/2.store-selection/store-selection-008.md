# Xây dựng tiêu chí đo thử trước khi quyết định giải pháp

## 1. Đo thử là một phần của quyết định kiến trúc

Trong dự án Java cần truy cập các kho NoSQL, nhóm phát triển có thể đưa ra nhận định như “Redis nhanh”, “Cassandra chịu ghi tốt”, “MongoDB linh hoạt” hoặc “Neo4j phù hợp với quan hệ”. Các nhận định này chỉ giúp **lập danh sách ứng viên**. Chúng chưa chứng minh rằng ứng viên nào đáp ứng được hành vi của ứng dụng khi dữ liệu tăng, nhiều người dùng truy cập đồng thời hoặc một nút lưu trữ gặp sự cố.

Đối với module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, chúng ta học cách lựa chọn driver và thiết kế đọc/ghi với các mô hình document, key-value, wide-column, graph; đồng thời xem xét chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Vì vậy, việc **xây dựng tiêu chí đo thử trước khi quyết định giải pháp** phải trả lời được ba câu hỏi:

1. **Đúng hay không?** Giải pháp có giữ được các bất biến nghiệp vụ, mức nhất quán, bảo mật và yêu cầu khôi phục đã cam kết?
2. **Đủ tốt hay không?** Ở tải và kích thước dữ liệu dự kiến, độ trễ, thông lượng, tỷ lệ lỗi, dung lượng và chi phí có nằm trong giới hạn cho phép?
3. **Chứng minh bằng cách nào?** Thí nghiệm nào có dữ liệu, điều kiện, phép đo và quy tắc đạt/trượt đủ rõ để người khác chạy lại?

Mục tiêu của đo thử không phải tìm “cơ sở dữ liệu nhanh nhất” nói chung, mà là **loại những lựa chọn không đáp ứng ràng buộc** và thu thập bằng chứng để so sánh những lựa chọn còn lại.

> **Nguyên tắc:** Viết ngưỡng chấp nhận và phương pháp đo **trước khi** nhìn kết quả benchmark. Nếu đặt lại ngưỡng sau khi đã thấy số liệu, ta rất dễ hợp thức hóa sản phẩm mình thích.

## 2. Bắt đầu từ hợp đồng nghiệp vụ, không bắt đầu từ benchmark

Xét hệ thống theo dõi vận chuyển viết bằng Java. Ứng dụng cần:

- Tra cứu trạng thái của một kiện hàng theo `shipmentId`.
- Liệt kê sự kiện quét hàng trong một kho theo `warehouseId` và khoảng thời gian.
- Ghi trạng thái mới từ thiết bị quét; một sự kiện có thể được gửi lại khi mạng không ổn định.
- Tìm các tuyến kết nối từ kho A đến kho B, có thể phải đi qua nhiều trạm.
- Giữ được lịch sử đã xác nhận và cho phép khôi phục dịch vụ sau sự cố.

Đừng biến yêu cầu này thành mệnh đề “phải triển khai MongoDB, Redis, Cassandra và Neo4j”. Trước tiên, chuyển thành **các thao tác và điều kiện quan sát được**:

| Mã thử | Tác vụ nghiệp vụ | Đầu vào → kết quả | Đặc điểm cần đo |
| --- | --- | --- | --- |
| R1 | Xem một kiện hàng | `shipmentId` → trạng thái, thời điểm cập nhật, thông tin tóm tắt | Đọc theo khóa, độ mới, khóa phổ biến |
| R2 | Xem lịch sử quét của kho | `warehouseId`, mốc thời gian, con trỏ → 50 sự kiện mới nhất | Bộ lọc, thứ tự, phân trang, phân vùng lớn |
| W1 | Ghi sự kiện quét | `eventId`, `shipmentId`, thời điểm, trạng thái → kết quả xác nhận | Lượng ghi, ghi trùng, retry, độ bền |
| W2 | Chuyển trạng thái kiện hàng | Trạng thái hiện tại + thay đổi hợp lệ → trạng thái mới | Ghi đồng thời, điều kiện cập nhật, bất biến |
| G1 | Tìm tuyến vận chuyển | Kho xuất phát, kho đích, ràng buộc tuyến → danh sách đường đi | Số bước duyệt, độ phân nhánh, giới hạn kết quả |

Ví dụ: với **W1**, việc đẩy sự kiện từ thiết bị có thể dùng ngữ nghĩa gửi *ít nhất một lần* (*at-least-once*). Do đó, **cùng một `eventId` không được tạo hai sự kiện nghiệp vụ**, kể cả khi yêu cầu đầu đã ghi thành công nhưng phản hồi bị mất. Đây là bài kiểm thử tính đúng đắn, không phải chỉ số tốc độ.

Với **R2**, câu “xem sự kiện theo kho” cần nói rõ khoảng ngày, sắp xếp giảm dần theo thời gian, khóa phân trang ổn định và quyền truy cập. Nếu không, các ứng viên có thể được đánh giá bằng những truy vấn khác nhau và kết quả sẽ thiếu giá trị so sánh.

## 3. Tách điều kiện bắt buộc khỏi mục tiêu tối ưu

Hai loại tiêu chí cần được công bố ngay trong kế hoạch:

- **Điều kiện bắt buộc (hard gate):** Sai một điều kiện là giải pháp chưa đủ điều kiện đưa vào vận hành, dù điểm benchmark cao. Ví dụ: không được mất sự kiện đã xác nhận trong phạm vi cam kết, không tạo sự kiện trùng, không rò dữ liệu giữa các khách hàng.
- **Mục tiêu hiệu năng và vận hành:** Có thể so sánh giữa các ứng viên sau khi đã vượt điều kiện bắt buộc, chẳng hạn độ trễ, chi phí, công sức vận hành và khả năng tăng tải.

Cần phân biệt **SLO** (mục tiêu chất lượng dịch vụ do nhóm đặt ra), **SLA** (cam kết dịch vụ với bên sử dụng, nếu có) và **ngưỡng đo thử** (điều kiện cụ thể trong một bài thí nghiệm). Một kết quả đạt SLO ở môi trường thử nghiệm không tự động chứng minh hệ thống đạt SLA trong mọi tình huống thực tế.

### 3.1. Ví dụ bộ tiêu chí cho một hệ thống giả định

Bảng dưới chỉ chứa **giá trị minh họa để thực hành thiết kế**, hoàn toàn không phải hiệu năng được bảo đảm của MongoDB, Redis, Cassandra hay Neo4j.

| Tiêu chí | Phạm vi và ngưỡng minh họa | Cách đo hoặc xác minh | Loại |
| --- | --- | --- | --- |
| Tính đúng đắn W1 | Cùng `eventId` xử lý lặp không tạo thêm sự kiện nghiệp vụ | Gửi lại sau timeout, kiểm tra dữ liệu lưu | Bắt buộc |
| Bất biến W2 | Không chấp nhận hai chuyển trạng thái xung đột | Chạy nhiều client cập nhật đồng thời, đối chiếu trạng thái cuối | Bắt buộc |
| Độ mới R1 | Sau khi W2 được xác nhận, lần đọc có yêu cầu nhất quán phải thấy phiên bản đã cam kết | Đo chuỗi write → read theo cấu hình nhất quán đã chọn | Bắt buộc |
| Tốc độ R1 | `p95 ≤ 80 ms`, `p99 ≤ 200 ms` ở 1.500 yêu cầu/giây | Đo đầu cuối trên tuyến Java → kho dữ liệu tại tải mục tiêu | Tối ưu |
| Tốc độ R2 | `p95 ≤ 150 ms` ở quy mô dữ liệu mục tiêu | Đo truy vấn có chỉ mục/khóa phân vùng và phân trang thật | Tối ưu |
| Tỷ lệ lỗi | Ít hơn 0,1% yêu cầu không hoàn thành trong phép thử ổn định | Phân biệt timeout, phản hồi sai, từ chối và lỗi client | Tối ưu |
| Phục hồi | Sau lỗi nút, dữ liệu đã xác nhận đáp ứng RPO đã chốt; dịch vụ trở lại trong RTO | Thử khôi phục theo kịch bản sự cố và kiểm đếm dữ liệu | Bắt buộc |
| Giới hạn chi phí | Không vượt ngân sách hàng tháng với dự phòng dung lượng | Tính tài nguyên, sao lưu, mạng, giấy phép và nhân công | Tối ưu |

Ngưỡng trên sẽ vô nghĩa nếu thiếu **điều kiện tải**. Phải ghi “p95 ≤ 80 ms tại 1.500 yêu cầu/giây trên tập dữ liệu X và cấu hình Y”, thay vì chỉ ghi “đọc dưới 80 ms”.

**RPO** (*Recovery Point Objective*) là lượng dữ liệu tối đa có thể mất theo mục tiêu phục hồi, thường biểu diễn bằng thời gian; **RTO** (*Recovery Time Objective*) là thời gian tối đa để khôi phục dịch vụ theo mục tiêu đã đặt. Cần mô tả rõ loại sự cố đang xét. Không được tự suy rằng “có replication” nghĩa là RPO bằng không.

### 3.2. Đọc đúng các chỉ số

- **Throughput:** số thao tác *hoàn thành* mỗi giây, đồng thời báo số thao tác được phát sinh và số bị từ chối. Số yêu cầu gửi đi cao không chứng minh hệ thống xử lý được tương đương.
- **Latency:** thời gian từ khi gửi thao tác đến lúc nhận được kết quả theo điểm đo đã định; công bố `p50`, `p95`, `p99` và thời gian timeout. Nếu đã retry, phải báo cả độ trễ đầu cuối bao gồm các lần thử.
- **Error rate:** nêu mẫu số và cách phân loại. Trả dữ liệu sai, thiếu hoặc cũ quá ngưỡng là lỗi về tính đúng đắn, có thể không hiện ra dưới dạng HTTP 5xx.
- **Resource usage:** CPU, bộ nhớ, I/O, dung lượng đĩa, mạng, số kết nối, bộ nhớ đệm, số thao tác nền và vùng dự phòng còn lại.
- **Staleness:** thời gian hoặc số phiên bản chênh lệch giữa ghi đã được xác nhận và giá trị đọc được, đo theo kịch bản nhất quán đã yêu cầu.
- **Cost per useful operation:** tổng chi phí cho một lượng thao tác thành công ở ngưỡng độ trễ và độ bền đã chấp nhận; tránh chỉ nhìn chi phí mỗi máy chủ.

Phân vị `p99` biểu thị giá trị mà khoảng 99% mẫu quan sát không vượt quá, trong tập mẫu được đo. Không suy nó từ trung bình hoặc cộng các `p99` của nhiều dịch vụ để ra `p99` đầu cuối. Đặt ngưỡng cho các tuyến truy cập quan trọng riêng biệt, thay vì gộp tất cả thao tác vào một phân vị chung.

## 4. Thiết kế dữ liệu thử nghiệm giống các điểm khó của sản xuất

Benchmark trên vài nghìn bản ghi ngẫu nhiên thường không phát hiện vấn đề về chỉ mục, phân vùng nóng, document lớn, quan hệ dày hoặc compaction. Trước khi chạy, cần khai báo ít nhất:

1. **Quy mô hiện tại và dự báo:** số kiện hàng, sự kiện, kho, tuyến, số bản ghi/ngày, thời gian lưu và tăng trưởng 12–24 tháng.
2. **Phân bố kích thước:** payload nhỏ/trung bình/lớn, trường tùy chọn, lịch sử rất dài, số cạnh trung bình và cực đại của nút đồ thị.
3. **Độ lệch truy cập:** đa số mã được đọc ít, nhưng một số mã vận đơn hoặc kho có tần suất rất cao (*hot keys/partitions*).
4. **Độ tương quan:** sự kiện đến cùng một kho theo ca, dữ liệu mới được đọc nhiều hơn dữ liệu cũ, trạng thái thay đổi trong thời gian ngắn.
5. **Tỷ lệ tải hỗn hợp:** ví dụ R1 55%, R2 20%, W1 20%, W2 4%, G1 1%; đây là số minh họa và phải thay bằng dữ liệu vận hành.
6. **Vòng đời dữ liệu:** tạo, cập nhật, phân trang, hết hạn, xóa, lưu trữ lạnh, nạp lại và khôi phục.

Giả sử hệ thống nhận **5 triệu sự kiện/ngày**, mỗi sự kiện có kích thước trung bình **800 byte**. Phần payload thô xấp xỉ:

```text
5.000.000 × 800 B ≈ 4 GB/ngày (hệ thập phân)
90 ngày dữ liệu thô ≈ 360 GB
```

Đây chỉ là phép tính *payload thô*. Dung lượng thực tế còn chịu ảnh hưởng của chỉ mục, metadata, encoding, nén, replica, tombstone, log, snapshot, backup và hệ số dự phòng. Không dùng 360 GB làm kích cỡ đĩa cần mua.

**Quan trọng với từng mô hình:**

| Ứng viên | Dữ liệu khó cần tạo trong benchmark | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| Document / MongoDB | Document lớn, trường không đồng nhất, nhiều bộ lọc và sắp xếp, chỉ mục ghép | Kết quả trên dữ liệu nhỏ có thể che chi phí cập nhật chỉ mục và truy vấn quét |
| Key-value / Redis | Tập khóa nóng, khóa có TTL, eviction dưới áp lực bộ nhớ, dữ liệu sau restart | Tỷ lệ cache hit giả tạo và cấu hình lưu bền không đúng yêu cầu |
| Wide-column / Cassandra | Phân vùng có kích thước rất lệch, nhiều bản ghi theo thời gian, xóa/TTL, tombstone | Độ trễ tốt trên partition nhỏ nhưng giảm mạnh khi quét partition nóng/lớn |
| Graph / Neo4j | Nút bậc cao, đường đi dài, quan hệ có thuộc tính, truy vấn nhiều bước | Thời gian duyệt tăng khi số cạnh cần mở rộng vượt dự kiến |

Nếu ứng viên dùng **cấu trúc dữ liệu khác nhau**, hãy đảm bảo cả hai cùng trả lời một câu hỏi nghiệp vụ và có cùng cam kết dữ liệu. Không nhất thiết ép cùng schema vật lý vì như vậy có thể làm một mô hình bị đánh giá sai thế mạnh.

## 5. Viết ma trận phép thử trước khi chạy

Một phép thử có thể được mô tả bằng bộ thông số:

```text
test_id
  = nghiệp vụ + loại thao tác + dữ liệu đầu vào
  + quy mô & phân bố dữ liệu
  + tỷ lệ đọc/ghi và số client đồng thời
  + mức nhất quán/độ bền đã cấu hình
  + điều kiện bình thường hoặc sự cố
  + chỉ số cần đo + quy tắc đạt/trượt
```

Ví dụ ma trận cho hệ thống vận chuyển:

| Thử nghiệm | Điều kiện | Bằng chứng mong đợi |
| --- | --- | --- |
| T1 — R1 ổn định | Dữ liệu được nạp đủ; 1.500 req/s trong giai đoạn ổn định | Đạt `p95`, `p99`, lỗi và mức CPU/đĩa yêu cầu |
| T2 — R2 dữ liệu lệch | Kho rất bận, lịch sử 90 ngày, truy vấn trang đầu và trang sâu | Không quét ngoài dự kiến, phân trang đúng, không vượt ngưỡng |
| T3 — W1 gửi trùng | 50 client gửi cùng `eventId`, có timeout và retry | Chỉ một sự kiện nghiệp vụ; kết quả retry được xác định rõ |
| T4 — W2 ghi cạnh tranh | Nhiều yêu cầu đổi cùng kiện từ một phiên bản ban đầu | Bất biến giữ nguyên; xung đột có kết quả có kiểm soát |
| T5 — lỗi nút | Ngắt một thành viên theo kịch bản được phép; tiếp tục tải | Ghi nhận lỗi, hành vi phục hồi, RPO/RTO và dữ liệu sau phục hồi |
| T6 — tăng tải | Tăng lần lượt 50%, 100%, 150%, 200% tải mục tiêu | Xác định điểm bão hòa và cách độ trễ/lỗi tăng |
| T7 — chạy dài | Tải hỗn hợp kéo dài đủ để xuất hiện công việc nền | Không suy giảm mất kiểm soát vì compaction, GC, TTL hoặc tích lũy hàng đợi |
| T8 — truy vấn đồ thị | G1 với nút ít cạnh và nút nhiều cạnh; giới hạn độ sâu | Đường đi đúng; lượng cạnh duyệt và độ trễ trong ngân sách |

Tách **trường hợp phổ biến**, **trường hợp cực trị có thể xảy ra** và **trường hợp sự cố**. Mỗi nhóm được đo và đánh giá riêng; không dùng số trung bình của tất cả nhóm để che trường hợp xấu.

## 6. Quy trình đo thử có thể chạy lại

### Bước 1 — Khóa giả thuyết và điều kiện chấp nhận

Ví dụ:

> “Với 90 ngày dữ liệu, workload R2 có thể trả 50 sự kiện mới nhất theo `warehouseId` và khoảng ngày, phân trang đúng, `p95 ≤ 150 ms` tại tải dự kiến, ngay cả khi 10% kho tạo 70% lượng sự kiện.”

Ghi ngưỡng và giả định, người chịu trách nhiệm, phiên bản dự kiến của cơ sở dữ liệu, driver Java, phương pháp xác nhận dữ liệu và điều kiện dừng thử nghiệm.

### Bước 2 — Chuẩn hóa môi trường và mức bảo đảm

Ghi đầy đủ:

- Phiên bản Java/JDK, runtime, driver, framework, hệ điều hành, số vCPU, RAM, loại đĩa, mạng, vùng triển khai và số nút.
- Kích thước connection pool, số luồng, chính sách retry/timeout, batching, giới hạn concurrency và tracing.
- Replica, read/write concern hoặc consistency level, cơ chế transaction, persistence, backup và cấu hình mã hóa.
- Schema, partition key, index, TTL, định nghĩa truy vấn và số liệu cardinality.
- Cách sinh tải: máy phát tải riêng hay chung tài nguyên với kho, vùng mạng đi qua, vị trí bắt đầu/kết thúc đo thời gian.

Không so sánh MongoDB với cấu hình bảo vệ ghi nghiêm ngặt cùng Redis được cấu hình chỉ giữ dữ liệu trong RAM rồi kết luận ứng viên nào “nhanh hơn” cho dữ liệu bắt buộc phải bền. Nếu các hệ có mức bảo đảm khác nhau, phải nêu rõ đó là **những phương án kiến trúc khác nhau**, đồng thời kiểm chứng phương án nào đạt hợp đồng nghiệp vụ.

### Bước 3 — Nạp dữ liệu đầy đủ và làm ấm

Nạp dữ liệu trước khi chạy tải ổn định. Sau đó thực hiện giai đoạn warm-up để JVM JIT, driver pool, các cache và kế hoạch truy vấn đạt trạng thái phù hợp. Nếu hệ thống thực tế thường xuyên gặp cache lạnh hoặc khởi động mới, thiết kế **bài thử cold start riêng**, không loại bỏ hành vi đó bằng warm-up.

Phân biệt số liệu khi dữ liệu mới nạp, khi cache nóng và sau thời gian chạy dài. Thứ tự chạy thử các ứng viên phải được kiểm soát để giảm tác động từ điều kiện môi trường.

### Bước 4 — Phát tải theo kế hoạch, tránh sai lệch phương pháp đo

Sử dụng tốc độ đến (*arrival rate*) khi muốn mô phỏng người dùng/thiết bị tạo yêu cầu theo nhịp độc lập với tốc độ trả lời. Mô hình client luôn đợi phản hồi rồi mới gửi yêu cầu tiếp có thể làm **giảm tải phát sinh lúc hệ thống chậm**; khi đó báo cáo latency có nguy cơ bỏ qua những khoảng chờ quan trọng (*coordinated omission*).

Phải kiểm tra **máy phát tải không bão hòa** trước hệ thống được thử. Theo dõi độ trễ ở client và server; ghi cả yêu cầu xếp hàng, timeout, retry, kết quả sai và tải đạt được.

Một lịch trình minh họa:

1. Nạp dữ liệu, xác nhận số lượng và phân bố.
2. Warm-up trong khoảng thời gian xác định; không dùng số warm-up để tuyên bố đạt SLO.
3. Chạy tải ổn định đến khi đạt lượng mẫu và khoảng thời gian đã đặt.
4. Tăng tải theo bậc để tìm điểm bão hòa.
5. Chạy dài đủ để quan sát tác vụ nền và biến động tài nguyên.
6. Chèn lỗi đã định trước, ghi kết quả khi lỗi và sau phục hồi.
7. Đối chiếu dữ liệu và tổng hợp số liệu theo cùng một biểu mẫu.

### Bước 5 — Lặp lại và lưu bằng chứng

Chạy nhiều lần trong điều kiện tương đương, báo sự dao động thay vì chỉ chọn “lần đẹp nhất”. Lưu:

- Mã phiên bản của ứng dụng và chương trình phát tải.
- Cấu hình cơ sở dữ liệu/driver, truy vấn/index và seed dữ liệu.
- Thời gian thí nghiệm, điểm đo, biểu đồ thông lượng, độ trễ, lỗi, CPU, RAM, I/O, số kết nối.
- Log sự cố, thao tác chèn lỗi, thời điểm phát hiện, thời điểm phục hồi và số lượng đối tượng sai/lặp/mất.
- Kết quả kiểm tra đúng đắn độc lập với báo cáo tốc độ.

Kết quả cần đủ thông tin để một kỹ sư khác hiểu **điều gì đã được đo**, không chỉ đọc một ảnh dashboard.

## 7. Đo đúng đắn, nhất quán và khả năng chịu lỗi

Benchmark hiệu năng không thay cho kiểm thử tính đúng đắn. Với ứng dụng truy cập NoSQL qua Java, tối thiểu cần các nhóm phép thử sau.

### 7.1. Ghi đồng thời và thao tác có điều kiện

Tạo nhiều client đọc cùng một trạng thái và cùng gửi cập nhật xung đột. Kiểm tra kết quả sau cùng bằng truy vấn độc lập. Với một luồng trạng thái vận chuyển, có thể yêu cầu trạng thái chỉ tiến theo một quy tắc chuyển hợp lệ. Nếu cài đặt dùng so sánh phiên bản (*optimistic concurrency*), hãy bảo đảm chỉ một cập nhật có thể thành công cho phiên bản cũ, các cập nhật còn lại bị từ chối hoặc xử lý lại theo quy tắc.

**Không suy tính nguyên tử từ việc gọi một API Java.** Phải biết phạm vi nguyên tử của thao tác bên dưới: một giá trị, một document, một tập bản ghi, một transaction hoặc quy trình qua nhiều dịch vụ.

### 7.2. Timeout, retry và idempotency

Mô phỏng trường hợp server đã ghi nhưng client mất phản hồi. Client retry cùng `idempotencyKey` hoặc `eventId`. Đối chiếu xem có bao nhiêu hiệu ứng nghiệp vụ được tạo. “Driver hỗ trợ retry” không đồng nghĩa thao tác nghiệp vụ tự nhiên không bị lặp; thiết kế khóa duy nhất, cập nhật có điều kiện hoặc lưu dấu yêu cầu vẫn có thể cần thiết.

Nên ghi riêng ba kết quả: **đã hoàn thành**, **đã thất bại chắc chắn**, **không xác định được sau timeout**. Với kết quả cuối, ứng dụng cần cơ chế kiểm tra trước khi tự động thực hiện lại tác vụ có tác dụng phụ.

### 7.3. Nhất quán nhìn từ người dùng

Kiểm tra những hành vi được hợp đồng yêu cầu:

- **Read-your-writes:** sau khi nhận xác nhận cập nhật, phiên đọc tiếp theo có nhìn thấy giá trị mới không?
- **Monotonic reads:** một người dùng có nhìn thấy phiên bản cũ hơn sau khi đã thấy phiên bản mới không?
- **Đọc trong lỗi mạng:** hệ thống trả dữ liệu cũ, từ chối đọc hay chờ đủ replica? Kịch bản nào được nghiệp vụ cho phép?
- **Giao dịch nhiều thực thể:** các thay đổi ràng buộc với nhau có cùng thành công hoặc thất bại theo cam kết không?

Hãy kiểm tra với **cấu hình và đường đi ứng dụng thật**. “Quorum”, “strong consistency” hoặc “transaction” là tên cơ chế; tính chất thực tế phụ thuộc mức nhất quán, số replica, phạm vi thao tác và giả thiết lỗi. Ví dụ, chọn consistency level `QUORUM` của Cassandra không tự nó biến mọi phép đọc/ghi phức hợp thành giao dịch tuyến tính hóa; cập nhật có điều kiện cần được thiết kế riêng.

### 7.4. Sự cố và phục hồi

Thử ngắt kết nối client, làm chậm replica, khởi động lại nút, lỗi thiết bị lưu trữ theo khả năng môi trường thử nghiệm và khôi phục từ backup. Phải đo ở ba giai đoạn: **trước lỗi**, **trong lỗi**, **sau khôi phục**.

Đo RTO từ thời điểm theo định nghĩa được chốt; tính RPO bằng cách đối chiếu dữ liệu đã được xác nhận trước sự cố với dữ liệu phục hồi. Không thay thế phép kiểm bằng việc nhìn thấy cụm chuyển sang trạng thái “healthy”.

## 8. Ghi nhận số liệu tại ranh giới ứng dụng Java

Trong ứng dụng thực tế, có thể dùng thư viện quan sát như Micrometer và OpenTelemetry để tách metric và trace cho các đường R1, R2, W1, W2, G1. Dù chọn công cụ nào, các phép đo phải phân loại cùng một hợp đồng nghiệp vụ.

Ví dụ Java 17 dưới đây minh họa **cách bao một thao tác đọc đã có implementation** để đo thời gian và phân loại kết quả. Nó chưa phải công cụ benchmark hoàn chỉnh:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.TimeUnit;

record Shipment(String id, String state) {}

interface ShipmentReader {
    Optional<Shipment> findById(String shipmentId);
}

record ReadSample(long elapsedNanos, boolean success, String outcome) {}

class ReadProbe {
    static ReadSample measure(ShipmentReader reader, String knownShipmentId) {
        long started = System.nanoTime();

        try {
            Optional<Shipment> result = reader.findById(knownShipmentId);
            long elapsed = System.nanoTime() - started;
            return new ReadSample(
                elapsed,
                result.isPresent(),
                result.isPresent() ? "ok" : "unexpected_missing"
            );
        } catch (RuntimeException ex) {
            long elapsed = System.nanoTime() - started;
            return new ReadSample(elapsed, false, "exception");
        }
    }

    // Chỉ minh họa phép tính nearest-rank trên dữ liệu đã thu thập.
    static long percentileMillis(List<Long> nanos, double p) {
        if (nanos.isEmpty() || p <= 0 || p > 1) {
            throw new IllegalArgumentException("invalid samples or percentile");
        }
        List<Long> sorted = new ArrayList<>(nanos);
        sorted.sort(Long::compareTo);
        int index = (int) Math.ceil(p * sorted.size()) - 1;
        return TimeUnit.NANOSECONDS.toMillis(sorted.get(index));
    }
}
```

Mẫu này đo thời gian từ lúc gọi repository đến lúc nhận kết quả hoặc lỗi, với một ID **đã biết là tồn tại** để phân biệt dữ liệu thiếu bất thường. Nó không tính thời gian yêu cầu nằm trong hàng đợi trước lời gọi, không phát tải đồng thời, không tự xử lý coordinated omission và không tự xác định dữ liệu trả về có đúng phiên bản. Muốn kết luận đạt SLO, cần chương trình phát tải có kiểm soát, đồng hồ đơn điệu, histogram đủ chính xác và bộ kiểm tra dữ liệu độc lập.

Nếu API có retry ở tầng driver hoặc ứng dụng, cần đo **tổng thời gian người dùng chờ** ngoài thời gian từng attempt. Không được bỏ mẫu timeout ra khỏi báo cáo để làm `p99` đẹp hơn; hãy nêu rõ cách phân loại chúng.

### 8.1. Chỉ số theo ứng viên

| Công nghệ | Bằng chứng nên thu thập | Điều không thể suy ra chỉ từ số latency |
| --- | --- | --- |
| **MongoDB** | `explain` cho truy vấn quan trọng; index scan/collection scan; write concern, read concern, thời gian giao dịch, replication lag | Có chỉ mục không bảo đảm mọi bộ lọc và sort đều tối ưu; ghi thành công không tự diễn đạt mức bền nếu chưa biết write concern |
| **Redis** | Cache hit/miss, eviction, memory fragmentation, hot key, độ trễ command, persistence/restart, replica lag | Đọc từ RAM nhanh không chứng minh dữ liệu đã bền hoặc nhất quán với nguồn gốc |
| **Cassandra** | Phân bố partition, số partition chạm tới, read/write latency, compaction, tombstone, pending tasks, consistency level | Thông lượng ghi cao không chứng minh truy vấn ngoài partition key hiệu quả |
| **Neo4j** | Kế hoạch `PROFILE`, số dòng trung gian, số lần mở rộng quan hệ, page cache, thời gian duyệt ở nút nhiều cạnh | Truy vấn trên đồ thị nhỏ không cho biết chi phí với nút bậc cao hoặc đường đi dài |

Đừng dùng cùng một truy vấn nhân tạo để ép mọi kho hoạt động giống nhau. Hãy dùng **cùng kết quả nghiệp vụ, cùng yêu cầu đúng đắn và cùng bộ dữ liệu tương đương**, cho phép mỗi ứng viên có schema và chỉ mục hợp lý của riêng nó.

## 9. Chấm kết quả theo luật quyết định đã công bố

Một cách diễn giải có trách nhiệm:

1. **Kiểm tra hard gate trước:** ứng viên nào sai bất biến, không đáp ứng phục hồi, phân quyền hoặc yêu cầu nhất quán thì bị loại hoặc cần thay đổi thiết kế rồi đo lại.
2. **Kiểm tra ngưỡng từng tác vụ:** R1 đạt nhưng R2 trượt nghĩa là chưa đạt hợp đồng tổng thể, trừ khi nghiệp vụ có thể chấp nhận một kiến trúc bổ sung đã được đo thử.
3. **So sánh vận hành và chi phí:** với các ứng viên đủ điều kiện, tính tổng tài nguyên, nhân lực, sao lưu, nâng cấp, giám sát và độ phức tạp đồng bộ.
4. **Báo độ không chắc chắn:** phân biệt số đo thật, ước lượng và điều chưa thử; các giả định quan trọng cần một lần đo tiếp theo.

Ví dụ bảng tổng hợp **giả lập để minh họa cách đọc**, không phải kết quả benchmark của sản phẩm:

| Tiêu chí tại cùng tải, dữ liệu và cam kết nghiệp vụ | Ứng viên A | Ứng viên B | Ngưỡng |
| --- | ---: | ---: | ---: |
| R1 p95 | 58 ms | 71 ms | ≤ 80 ms |
| R2 p95 | 184 ms | 92 ms | ≤ 150 ms |
| W1 xử lý trùng và W2 cạnh tranh | Đạt | Đạt | Bắt buộc đạt |
| Khôi phục theo RPO/RTO | Đạt | Chưa thử | Bắt buộc đạt |
| Tổng chi phí dự kiến/tháng | 1,0 đơn vị | 1,3 đơn vị | ≤ 1,5 đơn vị |

Từ bảng trên, không thể chốt chọn B ngay vì **B chưa được xác minh phục hồi**; A hiện trượt ngưỡng R2. Công việc tiếp theo là thử khôi phục B và điều tra xem A có thể tối ưu R2 mà vẫn giữ yêu cầu đúng đắn và chi phí hay không. Đây là một ví dụ tốt về việc kết quả đo thử điều khiển bước tiếp theo thay vì biến thành bảng quảng cáo.

**Không dùng tổng điểm có trọng số để bù cho lỗi tính đúng đắn.** Một lựa chọn đạt 95/100 điểm nhưng làm mất sự kiện xác nhận vẫn không phù hợp nếu đó là hard gate.

## 10. Những sai lầm phổ biến khi benchmark NoSQL

| Sai lầm | Vì sao kết quả gây hiểu nhầm | Cách sửa |
| --- | --- | --- |
| Đo chỉ một thao tác `getById` | Bỏ qua truy vấn lịch sử, lọc, sắp xếp, ghi và giao dịch | Lấy tỷ lệ thao tác từ các luồng nghiệp vụ |
| Dữ liệu quá nhỏ, phân bố đều | Mọi thứ vừa cache, không có partition/nút nóng | Nạp đủ dung lượng, lịch sử dài, độ lệch thực tế |
| Chỉ đo request thành công | Timeout, retry và dữ liệu sai bị bỏ qua | Báo mọi kết quả, kiểm thử tính đúng đắn độc lập |
| So sánh cấu hình bền với cấu hình tạm | Các hệ đang cung cấp cam kết khác nhau | Công bố cam kết và cấu hình cho từng phương án |
| Máy phát tải bão hòa | Thông lượng đo được là giới hạn máy phát tải | Giám sát và tăng năng lực máy phát tải |
| Đánh giá ở cache luôn nóng | Không phản ánh restart, cache miss hay thay đổi tập truy cập | Thêm cold-start và bài thử vận hành dài |
| Chạy một lần rồi chọn số tốt nhất | Khó phân biệt nhiễu với khác biệt có ý nghĩa | Lặp lại, báo phân tán số liệu và điều kiện chạy |
| Không thử khi có lỗi | Không biết hệ thống phản ứng với mất nút, retry, replica chậm | Có bài test lỗi, phục hồi, đối soát dữ liệu |
| Chỉ xem chi phí máy chủ | Bỏ qua sao lưu, băng thông, vận hành, giấy phép | So sánh tổng chi phí sở hữu với khoảng dự báo |

## 11. Mẫu kế hoạch đo thử có thể dùng ngay

Mỗi phương án nên có một hồ sơ ngắn. Ví dụ cho **R2 — lịch sử sự kiện của kho**:

```text
Tên:
  Đọc 50 sự kiện mới nhất theo kho và khoảng thời gian

Hợp đồng:
  warehouseId + timeRange + cursor
    -> danh sách 50 sự kiện đúng thứ tự và nextCursor
  Quyền truy cập phải được kiểm tra.
  Không bỏ sót hoặc lặp bản ghi khi duyệt trên tập dữ liệu tĩnh.

Dữ liệu:
  90 ngày, giả định 5 triệu sự kiện/ngày.
  Có kho rất bận và kho rất ít sự kiện.
  Có sự kiện đến trễ, bản ghi lớn và các khoảng thời gian rỗng.

Workload:
  Có tỷ lệ R1/R2/W1/W2/G1 đã xác nhận.
  Đo R2 ở mức tải mục tiêu và khi toàn hệ thống có ghi nền.
  Thử trang đầu, trang tiếp theo và kho có nhiều sự kiện nhất.

Ngưỡng:
  p95 R2 <= 150 ms tại tải mục tiêu; tỷ lệ lỗi theo SLO.
  Đúng thứ tự, đúng lọc và phân trang; không truy cập trái quyền.

Ứng viên:
  Mỗi ứng viên khai báo schema, index/partition, driver,
  mức nhất quán, số replica và giới hạn truy vấn.

Kịch bản lỗi:
  Query timeout, replica chậm, restart nút và retry theo chính sách.

Bằng chứng:
  Kế hoạch truy vấn, histogram latency, throughput hoàn thành,
  error rate, số dữ liệu đã đối soát, CPU/RAM/IO,
  dung lượng, chi phí và cấu hình tái hiện.

Quyết định:
  PASS / FAIL / INCONCLUSIVE cho từng tiêu chí.
  Vấn đề còn mở và phép thử cần chạy trước khi chốt.
```

Có thể dùng ba trạng thái **PASS**, **FAIL**, **INCONCLUSIVE**. Trạng thái cuối nghĩa là chưa đủ bằng chứng, ví dụ chưa chạy được lỗi nút hoặc dữ liệu thử quá nhỏ. Nó không được tính là đạt.

## 12. Bài tập áp dụng

Một đội Java đang cân nhắc MongoDB, Cassandra và PostgreSQL cho lịch sử sự kiện; Redis được đề xuất làm cache màn hình hiện trạng, còn Neo4j được đề xuất cho tính năng phân tích mạng lưới kho. Đội có 4 tuần để chứng minh quyết định và không thể đưa cả năm kho vào vận hành chỉ vì mỗi kho có một ưu điểm.

Hãy tạo kế hoạch thí nghiệm trả lời các câu hỏi sau:

1. Chọn ba **hard gate** và ba **ngưỡng đo hiệu năng** có quan hệ trực tiếp với R1, R2, W1, W2 hoặc G1. Giải thích vì sao từng ngưỡng cần thiết.
2. Mô tả dữ liệu thử bao gồm quy mô, độ lệch theo kho, số bản ghi/ngày và các điểm cực trị.
3. Thiết kế hai bài thử ghi cạnh tranh hoặc retry để bắt lỗi mà benchmark tốc độ có thể bỏ sót.
4. Nêu cơ chế xác nhận từng ứng viên dùng đúng index/partition hoặc cách duyệt quan hệ hợp lý.
5. Xây dựng bảng kết quả có cột PASS/FAIL/INCONCLUSIVE và quyết định bước tiếp theo. Cần thêm bằng chứng gì trước khi chọn kiến trúc cuối cùng?

**Gợi ý tự kiểm:** Nếu lời giải có tên sản phẩm và số đo latency nhưng chưa có thao tác nghiệp vụ, ràng buộc đúng đắn, phân bố dữ liệu, điều kiện lỗi và cách tái hiện thì kế hoạch đo vẫn chưa hoàn chỉnh.

## 13. Tiêu chuẩn hoàn tất quyết định

Một đề xuất lựa chọn kho chỉ nên được xem là có đủ cơ sở khi có:

- **Hợp đồng nghiệp vụ:** mô tả rõ những mẫu đọc/ghi quan trọng và các bất biến không được vi phạm.
- **Điều kiện chấp nhận đặt trước:** gồm hard gate và mục tiêu đo tại tải/kích thước dữ liệu xác định.
- **Thí nghiệm có thể tái hiện:** có cấu hình Java/driver, schema/index/partition, dataset, lịch phát tải và kịch bản lỗi.
- **Bằng chứng cả đúng đắn lẫn hiệu năng:** phân vị độ trễ, throughput hoàn thành, lỗi, kết quả đối soát, phục hồi, tài nguyên và chi phí.
- **Kết luận gắn với giới hạn:** nêu rõ điều đã chứng minh, điều chưa chứng minh và điều kiện cần đánh giá lại khi tải hoặc nghiệp vụ thay đổi.

**Quyết định công nghệ là kết quả của phép kiểm chứng có tiêu chí, không phải kết quả của một con số benchmark đơn lẻ.** Điều quan trọng nhất là giải pháp lưu trữ giúp ứng dụng Java thực hiện đúng cam kết với người dùng trong điều kiện vận hành có thể dự báo và kiểm soát.
