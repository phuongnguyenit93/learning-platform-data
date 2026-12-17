# Kiểm tra tải đồng thời, giới hạn tài nguyên và khả năng mở rộng

## 1. Vì sao cần kiểm tra tải đồng thời?

Một báo cáo chạy nhanh khi chỉ có một người dùng chưa chắc vẫn nhanh khi hàng chục hoặc hàng trăm người cùng mở dashboard, đổi bộ lọc, drill down và xuất dữ liệu. Khi nhiều yêu cầu đến cùng lúc, các thành phần của hệ thống BI phải chia sẻ CPU, bộ nhớ, kết nối cơ sở dữ liệu, năng lực xử lý truy vấn và băng thông mạng.

Kiểm tra tải đồng thời (concurrency/load testing) đo cách hệ thống phản hồi khi nhiều phiên người dùng hoặc nhiều truy vấn hoạt động cùng lúc. Mục tiêu là tìm ra mức tải mà hệ thống vẫn đáp ứng SLA, xác định giới hạn tài nguyên, phát hiện hàng đợi và điểm nghẽn, sau đó lập kế hoạch mở rộng.

Một bài kiểm tra tốt cần mô phỏng cách người dùng thật sử dụng báo cáo. Người dùng mở trang, chờ xem dữ liệu, đổi filter, chuyển tab, drill xuống chi tiết hoặc tải file. Mỗi thao tác có thể sinh một hoặc nhiều truy vấn; refresh dữ liệu nền cũng có thể chạy cùng thời điểm và tranh tài nguyên với truy vấn tương tác.

Đây là bài thuộc chương **Hiệu năng** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Phân biệt số người dùng, số phiên hoạt động và số truy vấn đồng thời.
2. Thiết kế kịch bản tải gần với hành vi sử dụng báo cáo thực tế.
3. Đo độ trễ, throughput, hàng đợi, lỗi và mức sử dụng tài nguyên.
4. Xác định bottleneck ở lớp BI, semantic model, database hoặc hạ tầng.
5. Hiểu giới hạn connection pool, query concurrency, CPU, bộ nhớ và capacity.
6. Phân biệt tải tương tác với refresh và tác vụ nền.
7. Chọn biện pháp tối ưu hoặc mở rộng phù hợp với nguyên nhân.
8. Xác lập tiêu chí chấp nhận và kế hoạch kiểm tra lại sau thay đổi.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa |
|---|---|
| Concurrent users | Số người dùng đang có hoạt động trong cùng một khoảng thời gian |
| Active sessions | Số phiên đang mở và có thể gửi thao tác |
| Concurrent requests | Số yêu cầu đang được xử lý cùng lúc |
| Concurrent queries | Số truy vấn đang chạy đồng thời ở BI engine hoặc database |
| Throughput | Số thao tác hoặc truy vấn hoàn tất trong một đơn vị thời gian |
| Queue time | Thời gian yêu cầu chờ được cấp kết nối hoặc tài nguyên xử lý |
| Response time | Thời gian từ lúc người dùng gửi thao tác đến khi nhận kết quả |
| Capacity | Năng lực xử lý có thể cấp cho workload, ví dụ CPU, RAM, slots hoặc compute units |

Một người dùng có thể tạo nhiều truy vấn cùng lúc khi mở dashboard có nhiều biểu đồ. Ngược lại, một phiên mở lâu nhưng không có thao tác mới không đồng nghĩa với một truy vấn đang chạy. Vì vậy, không thể lấy số tài khoản đăng nhập làm số truy vấn đồng thời.

## 3. Thời gian phản hồi gồm những phần nào?

Thời gian người dùng chờ một biểu đồ có thể bao gồm:

```text
Tổng thời gian phản hồi
= thời gian mạng và xác thực
+ thời gian xếp hàng
+ thời gian xử lý truy vấn
+ thời gian truyền kết quả
+ thời gian dựng biểu đồ
```

Một dashboard chậm không nhất thiết do database. Có thể database trả kết quả nhanh nhưng BI server đang hết worker, connection pool đang chờ, dữ liệu trả về quá nhiều hoặc trình duyệt phải dựng quá nhiều mark.

Khi đo hiệu năng, cần ghi riêng các thành phần nếu nền tảng cung cấp telemetry. Nếu chỉ đo tổng thời gian trên trình duyệt, hãy kết hợp log phía BI và database để tìm nguyên nhân.

### 3.1. Percentile thay vì chỉ dùng trung bình

- p50 là thời gian mà 50% yêu cầu hoàn tất trong khoảng đó.
- p95 là thời gian mà 95% yêu cầu hoàn tất trong khoảng đó.
- p99 là thời gian mà 99% yêu cầu hoàn tất trong khoảng đó.

Trung bình có thể che khuất một nhóm yêu cầu rất chậm. Ví dụ, phần lớn dashboard tải trong 2 giây nhưng một số yêu cầu phải chờ 25 giây vì queue hoặc truy vấn nặng. p95 và p99 giúp nhìn thấy trải nghiệm của nhóm người dùng bị ảnh hưởng.

Nên báo cáo ít nhất p50, p95, p99, throughput và tỷ lệ lỗi cho từng kịch bản tải.

## 4. Ước tính số truy vấn đồng thời

Định luật Little mô tả mối quan hệ giữa số yêu cầu trung bình đang ở trong hệ thống, tốc độ yêu cầu đến và thời gian một yêu cầu ở trong hệ thống:

```text
L = λ × W
```

Trong đó:

- L: số yêu cầu trung bình đang ở trong hệ thống, gồm cả yêu cầu đang chờ và đang được xử lý.
- λ: tốc độ yêu cầu đến, tính bằng yêu cầu/giây.
- W: thời gian trung bình một yêu cầu ở trong hệ thống, tính bằng giây.

Ví dụ giả định:

- Có 120 người dùng đang hoạt động.
- Trung bình mỗi người thực hiện một thao tác báo cáo sau mỗi 30 giây.
- Mỗi thao tác tạo trung bình 3 truy vấn backend.
- Mỗi truy vấn mất trung bình 2,5 giây.

Tốc độ thao tác của người dùng:

```text
120 / 30 = 4 thao tác/giây
```

Tốc độ truy vấn:

```text
4 × 3 = 12 truy vấn/giây
```

Số truy vấn trung bình đang ở trong hệ thống; nếu queue không đáng kể thì con số này xấp xỉ số truy vấn đang chạy:

```text
12 × 2,5 = 30 truy vấn đồng thời
```

Đây là ước tính tải trung bình. Thực tế có thể có burst khi nhiều người cùng mở dashboard, refresh cùng lúc hoặc chuyển filter đồng loạt. Cần kiểm thử đỉnh tải và phân bố thời gian thao tác, không chỉ dùng một giá trị trung bình.

## 5. Thiết kế kịch bản kiểm thử

Một bài load test nên mô tả người dùng, thao tác, dữ liệu, thời gian và mức tải. Tránh chỉ tạo hàng trăm request giống hệt nhau nếu người dùng thật tương tác theo nhiều cách.

### 5.1. Chọn hành trình người dùng

Ví dụ một phiên phân tích bán hàng:

1. Đăng nhập và mở dashboard tổng quan.
2. Chờ biểu đồ đầu tiên tải xong.
3. Đổi bộ lọc ngày.
4. Chọn một khu vực.
5. Drill down từ vùng sang cửa hàng.
6. Mở bảng chi tiết đơn hàng.
7. Chuyển sang tab hiệu quả chiến dịch.
8. Xuất dữ liệu nếu nghiệp vụ thường xuyên sử dụng chức năng này.

Ghi lại số truy vấn phát sinh ở mỗi bước, thời gian chờ giữa các thao tác và kích thước kết quả. Khoảng nghỉ khi người dùng đọc biểu đồ hoặc suy nghĩ trước thao tác tiếp theo gọi là **think time**; cần đưa khoảng nghỉ này vào kịch bản để không tạo tải liên tục phi thực tế. Dùng dữ liệu đã ẩn danh hoặc dữ liệu kiểm thử có phân bố tương tự dữ liệu thật.

### 5.2. Các loại bài kiểm thử

| Loại kiểm thử | Mục tiêu | Cách thực hiện |
|---|---|---|
| Smoke test | Xác nhận hệ thống và kịch bản hoạt động | Một vài người dùng, tải nhẹ |
| Load test | Đo hiệu năng ở tải dự kiến | Tăng dần tới mức tải mục tiêu rồi giữ ổn định |
| Peak test | Kiểm tra giờ cao điểm | Chạy workload ở mức đỉnh dự kiến |
| Spike test | Kiểm tra cú tăng tải đột ngột | Tăng nhanh số phiên hoặc truy vấn |
| Stress test | Tìm điểm bão hòa và cách hệ thống suy giảm | Tăng tải vượt mức mục tiêu có kiểm soát |
| Soak test | Phát hiện suy giảm theo thời gian | Duy trì tải ổn định trong thời gian dài |
| Mixed workload test | Kiểm tra tranh chấp giữa các loại tác vụ | Chạy truy vấn tương tác cùng refresh, subscription hoặc export |

Không dùng stress test trên production nếu chưa có cửa sổ kiểm thử, giới hạn tải và phương án dừng được phê duyệt. Ưu tiên môi trường kiểm thử có cấu hình gần production.

### 5.3. Ma trận tải

Một ma trận đơn giản:

| Giai đoạn | Người dùng ảo | Thời lượng | Mục đích |
|---|---:|---:|---|
| Baseline | 1–5 | 10 phút | Đo mức tải thấp |
| Ramp 1 | 10 | 10 phút | Kiểm tra tải nhỏ |
| Ramp 2 | 25 | 15 phút | Quan sát xu hướng |
| Ramp 3 | 50 | 20 phút | Kiểm tra tải dự kiến |
| Peak | 75 | 20 phút | Kiểm tra giờ cao điểm giả định |
| Soak | 50 | 2 giờ | Phát hiện suy giảm kéo dài |

Các mức trong bảng chỉ là ví dụ. Chọn số phiên theo số người dùng thực, tần suất thao tác và SLA của tổ chức. Nếu workload thực tế có 200 người dùng hoạt động, cần điều chỉnh ma trận theo phân bố đó.

## 6. Chuẩn bị trước khi chạy load test

Trước khi tạo tải, cần:

- Xác định mục tiêu kiểm thử và SLA.
- Chọn dashboard và Explore đại diện cho workload.
- Chuẩn bị dữ liệu có quy mô, phân bố và cardinality gần thực tế.
- Tạo tài khoản kiểm thử và quyền tương đương nhóm người dùng.
- Xác định thời gian chạy, số phiên, think time và tỷ lệ thao tác.
- Ghi lại cấu hình BI platform, semantic model và database.
- Bật log, metrics và tracing cần thiết.
- Đồng bộ thời gian giữa công cụ tải, BI server và database.
- Xác định ngưỡng dừng khi lỗi hoặc tài nguyên vượt giới hạn.
- Ghi nhận trạng thái cache lạnh và cache ấm.

Không để dữ liệu thử nghiệm ghi vào bảng nghiệp vụ thật. Nếu kiểm thử chức năng export, email subscription hoặc scheduled delivery, dùng đích nhận thử nghiệm.

### 6.1. Cache lạnh và cache ấm

Hai tình huống cần được đo riêng:

- **Cold cache:** dữ liệu hoặc kết quả truy vấn chưa có trong cache, hệ thống phải thực hiện nhiều công việc hơn.
- **Warm cache:** kết quả hoặc dữ liệu đã có trong cache, một số bước có thể được bỏ qua hoặc rút ngắn.

Không xóa cache giữa mọi request nếu người dùng thật thường được hưởng lợi từ cache. Cũng không chỉ kiểm thử warm cache nếu hệ thống thường xuyên có truy vấn mới hoặc filter mới. Báo cáo rõ cache policy của mỗi lần kiểm thử.

## 7. Các chỉ số cần thu thập

### 7.1. Chỉ số trải nghiệm người dùng

| Chỉ số | Ý nghĩa |
|---|---|
| Dashboard load time | Thời gian tải trang hoặc dashboard |
| Visual render time | Thời gian dựng từng biểu đồ |
| p50 / p95 / p99 | Phân bố thời gian phản hồi |
| Error rate | Tỷ lệ thao tác thất bại |
| Timeout rate | Tỷ lệ thao tác vượt giới hạn thời gian |
| Throughput | Số thao tác hoàn tất mỗi giây hoặc phút |

### 7.2. Chỉ số BI platform

- Số phiên hoạt động và số request đang xử lý.
- Worker, process hoặc thread đang bận.
- Queue length và queue wait time.
- Cache hit ratio và cache miss.
- Số truy vấn đang chạy và bị giới hạn.
- Thời gian render, export và refresh.
- Số tác vụ nền đang chờ hoặc thất bại.
- Số request bị throttle hoặc reject.

### 7.3. Chỉ số database

- Active connections và connection pool utilization.
- Số query đang chạy, đang chờ và bị từ chối.
- Query duration và bytes scanned.
- CPU, memory, disk I/O, network I/O.
- Lock wait, deadlock, spill hoặc temporary storage.
- Slots hoặc warehouse utilization tùy nền tảng.
- Queue time và số lần timeout.

### 7.4. Chỉ số hạ tầng

Với hệ thống tự quản lý:

- CPU utilization theo node và process.
- Memory usage, swap và dấu hiệu memory pressure.
- Disk throughput, IOPS và dung lượng còn trống.
- Network throughput, latency và retransmission.
- Số container/pod, restart và autoscaling events.
- Garbage collection hoặc thread saturation nếu runtime cung cấp.

### 7.5. Chỉ số freshness và tác vụ nền

Một dashboard nhanh nhưng dữ liệu cập nhật trễ vẫn không đạt yêu cầu. Cần theo dõi:

- Thời điểm dữ liệu nguồn sẵn sàng.
- Thời điểm extract/semantic model refresh bắt đầu và kết thúc.
- Thời gian chờ trong queue của refresh.
- Số refresh thành công, thất bại và bị trễ.
- Độ trễ từ dữ liệu nguồn đến dashboard.
- Tác động của refresh lên truy vấn tương tác.

## 8. Xác định bottleneck

| Dấu hiệu | Vùng nghi ngờ | Cách kiểm tra |
|---|---|---|
| CPU BI server cao, database còn rảnh | Rendering, concurrency worker hoặc xử lý phía BI | Kiểm tra process, worker queue và thời gian render |
| Connection pool đầy, query database chưa quá tải | Giới hạn kết nối hoặc kết nối giữ quá lâu | Kiểm tra pool, timeout và số connection theo user |
| Database CPU/slots cao, query duration tăng | Thiếu compute hoặc SQL kém hiệu quả | Xem query plan, bytes scanned, slots và top query |
| Queue wait tăng nhưng CPU thấp | Admission control, connection cap hoặc giới hạn concurrency | Kiểm tra queue và cấu hình giới hạn |
| RAM tăng liên tục qua thời gian | Memory leak, cache tăng không kiểm soát hoặc query lớn | Theo dõi memory theo process và soak test |
| Dashboard chậm nhưng query nhanh | Nhiều visual, payload lớn hoặc browser render | Đo từng visual, số dòng trả về và thời gian dựng |
| Chậm chủ yếu lúc refresh | Tác vụ nền tranh tài nguyên | Đối chiếu refresh window với interactive workload |
| Chỉ một report chậm | Thiết kế report, join hoặc calculated metric | So sánh query của report với report tương tự |
| p95 tăng mạnh nhưng p50 ổn định | Một số truy vấn nặng hoặc queue burst | Phân tích percentile, query fingerprint và thời điểm |
| Lỗi xuất hiện khi spike | Hệ thống chạm giới hạn admission hoặc capacity | Kiểm tra throttle, reject, timeout và queue depth |

Không kết luận cần tăng server chỉ vì dashboard chậm. Nếu query plan có full scan hoặc join làm phình dữ liệu, thêm CPU có thể chỉ trì hoãn vấn đề.

## 9. Giới hạn tài nguyên và admission control

Hệ thống BI có nhiều loại giới hạn:

| Loại giới hạn | Ví dụ | Triệu chứng |
|---|---|---|
| Kết nối | Max connections, connection pool | Request chờ lấy connection |
| Truy vấn đồng thời | Max concurrent queries, worker count | Query bị xếp hàng hoặc reject |
| Compute | CPU, slots, warehouse credits, capacity units | Query chạy lâu hoặc bị throttle |
| Bộ nhớ | Memory per query, model memory, container memory | Query lỗi, process restart hoặc eviction |
| Thời gian | Query timeout, visual timeout, queue timeout | Request bị hủy |
| Dữ liệu trả về | Row limit, result size, payload limit | Export hoặc chart không tải đủ |
| Tác vụ nền | Refresh concurrency, backgrounder limit | Refresh bị trễ hoặc nằm trong queue |
| API và quota | Request quota, rate limit | HTTP 429 hoặc thông báo quota |

Admission control quyết định request nào được vào xử lý ngay, request nào phải chờ và request nào bị từ chối. Một giới hạn phù hợp có thể bảo vệ database khỏi quá tải, nhưng giới hạn quá thấp sẽ tạo queue và làm tăng latency.

Không đặt concurrency tối đa chỉ dựa trên số người dùng. Cần benchmark query cost, compute capacity, connection pool và độ trễ mục tiêu. Nếu mỗi truy vấn tiêu thụ tài nguyên lớn, mức concurrency an toàn có thể thấp hơn một workload gồm truy vấn nhẹ.

### 9.1. Queue không đồng nghĩa với lỗi

Queue giúp hấp thụ burst ngắn khi tài nguyên tạm thời chưa sẵn sàng. Tuy nhiên, nếu tốc độ request đến liên tục cao hơn tốc độ xử lý, queue sẽ tăng và thời gian chờ kéo dài.

Theo dõi:

- Queue depth theo thời gian.
- Thời gian chờ p95/p99.
- Số request mới đến mỗi giây.
- Số request hoàn tất mỗi giây.
- Số request timeout hoặc reject.

Nếu queue tăng liên tục trong khi throughput không tăng, hệ thống đã chạm giới hạn hoặc có truy vấn giữ tài nguyên quá lâu.

## 10. Phân biệt tải tương tác và tải nền

Tải tương tác đến từ người dùng mở dashboard, đổi filter, drill down, tìm kiếm hoặc xuất dữ liệu. Tải nền đến từ refresh dữ liệu, extract, subscription, email delivery, pipeline và các tác vụ định kỳ.

Hai nhóm có đặc điểm khác nhau:

| Tải tương tác | Tải nền |
|---|---|
| Nhạy với latency | Thường nhạy với thời hạn hoàn tất |
| Đến theo hành vi người dùng | Đến theo lịch hoặc trigger |
| Có burst khi họp hoặc đầu giờ | Có burst khi nhiều refresh cùng lịch |
| Thường cần phản hồi trong vài giây | Có thể chạy nhiều phút hoặc lâu hơn |

Các biện pháp thường dùng:

- Tách workload hoặc warehouse nếu nền tảng hỗ trợ.
- Dời refresh nặng khỏi giờ cao điểm.
- Rải lịch refresh để tránh nhiều job bắt đầu cùng lúc.
- Giới hạn concurrency cho tác vụ nền.
- Ưu tiên query tương tác theo SLA.
- Theo dõi xem refresh có làm tăng queue hoặc giảm throughput của dashboard không.

Không nên tắt refresh để cải thiện tốc độ dashboard nếu điều đó làm dữ liệu quá cũ. Hãy đo tác động và chọn lịch phù hợp với yêu cầu freshness.

## 11. Tối ưu trước khi mở rộng hạ tầng

### 11.1. Tối ưu truy vấn

- Chỉ chọn cột cần thiết.
- Đẩy filter xuống nguồn khi có thể.
- Tránh full scan không cần thiết.
- Kiểm tra join keys và cardinality.
- Giảm dữ liệu trung gian và tránh many-to-many ngoài ý muốn.
- Dùng partition pruning, clustering hoặc index phù hợp.
- Tạo aggregate table hoặc materialized view cho workload lặp lại.
- Kiểm tra query plan và truy vấn tốn tài nguyên nhất.

### 11.2. Tối ưu semantic model

- Giảm quan hệ phức tạp không cần thiết.
- Tránh measure gây quét toàn bộ dữ liệu ở mỗi visual.
- Chuẩn hóa định nghĩa metric dùng chung.
- Chọn grain phù hợp cho fact và dimension.
- Dùng incremental refresh hoặc PDT/extract khi phù hợp.
- Kiểm tra cardinality và filter direction trong model.

### 11.3. Tối ưu dashboard

- Giảm số visual trên một trang.
- Tránh nhiều visual cùng truy vấn các metric giống nhau.
- Không hiển thị hàng chục nghìn dòng khi người dùng chỉ cần tổng hợp.
- Dùng filter mặc định để giới hạn thời gian và phạm vi.
- Hạn chế high-cardinality dimension trong bảng và biểu đồ.
- Tránh auto-refresh quá dày nếu nghiệp vụ không yêu cầu.
- Tách dashboard tổng quan và dashboard chi tiết.
- Dùng pagination hoặc drill-through thay vì tải toàn bộ dữ liệu.

### 11.4. Tối ưu cache

Cache có thể giảm truy vấn lặp, nhưng cần xác định:

- Cache key gồm những filter nào?
- Cache có bị vô hiệu khi nguồn refresh không?
- Người dùng có thể chia sẻ kết quả cache theo quyền không?
- Tỷ lệ hit có đủ cao để giảm tải không?
- Dữ liệu có được phép cũ trong bao lâu?

Không dùng cache để che giấu một truy vấn quá nặng hoặc làm sai yêu cầu freshness. Kiểm thử cả cold cache và warm cache.

## 12. Chiến lược mở rộng

### 12.1. Vertical scaling

Tăng năng lực của một tài nguyên:

- Tăng CPU hoặc RAM cho BI server.
- Tăng compute size hoặc warehouse size của database.
- Tăng slots hoặc capacity units.
- Tăng giới hạn memory/query khi kiến trúc và SKU cho phép.

Vertical scaling có thể giúp khi một thành phần cụ thể thiếu compute. Nhưng nếu bottleneck là SQL kém hiệu quả, network hoặc connection pool, tăng cấu hình có thể không giải quyết được gốc rễ.

### 12.2. Horizontal scaling

Thêm node hoặc bản sao để chia tải:

- Thêm BI application nodes hoặc query workers.
- Dùng read replica cho workload đọc nếu database hỗ trợ.
- Phân tách dashboard theo workload hoặc nhóm người dùng.
- Dùng nhiều warehouse/compute pool cho các workload khác nhau.
- Phân phối refresh và query qua nhiều capacity.

Horizontal scaling đòi hỏi kiểm tra session state, cache consistency, load balancer, connection pool và khả năng chia sẻ tài nguyên. Thêm node không có ích nếu tất cả node vẫn truy vấn cùng một database đã quá tải.

### 12.3. Data scaling

Khi dữ liệu tăng:

- Partition theo thời gian hoặc khóa truy vấn phổ biến.
- Cluster hoặc index theo dimension thường lọc.
- Tạo aggregate table cho dashboard tổng quan.
- Dùng materialized view hoặc extract/PDT.
- Nạp incremental thay vì dựng lại toàn bộ khi phù hợp.
- Lưu dữ liệu lịch sử ở tầng lưu trữ tối ưu chi phí.

Mục tiêu là giảm lượng dữ liệu phải đọc và tính toán cho mỗi truy vấn, đồng thời giữ kết quả đúng grain.

### 12.4. Workload isolation

Tách workload tương tác khỏi batch/refresh giúp giảm tranh chấp tài nguyên. Có thể dùng:

- Warehouse riêng cho BI interactive và ETL.
- Capacity hoặc reservation riêng theo nhóm dự án.
- Queue hoặc resource group riêng.
- Lịch refresh không trùng giờ cao điểm.
- Giới hạn concurrency theo nhóm người dùng hoặc loại truy vấn.

Phân tách chỉ hiệu quả khi có đủ tài nguyên cho từng nhóm và có giám sát tổng thể.

## 13. Ví dụ tính toán năng lực cho dashboard bán hàng

**Tình huống giả định riêng:** một tổ chức có 120 người dùng hoạt động trong giờ cao điểm. Mỗi người thực hiện trung bình một thao tác sau mỗi 30 giây; mỗi thao tác tạo ba truy vấn backend. Thời gian chạy trung bình của một truy vấn là 2,5 giây.

### 13.1. Ước tính tải

```text
Tốc độ thao tác = 120 / 30 = 4 thao tác/giây
Tốc độ truy vấn = 4 × 3 = 12 truy vấn/giây
Truy vấn đang chạy trung bình = 12 × 2,5 = 30
```

Hệ thống cần xử lý trung bình khoảng 30 truy vấn đồng thời cho workload này. Đây chưa phải cấu hình capacity cuối cùng; cần kiểm tra thêm burst, truy vấn nặng, refresh nền và headroom.

### 13.2. Kịch bản kiểm thử

| Kịch bản | Phiên hoạt động | Mục tiêu |
|---|---:|---|
| Baseline | 5 | Xác nhận thời gian phản hồi nền |
| Load | 60 | Đo ở nửa tải dự kiến |
| Target | 120 | Kiểm tra tải cao điểm |
| Spike | 180 | Kiểm tra tăng tải ngắn hạn |
| Soak | 120 | Kiểm tra ổn định trong thời gian dài |

Các phiên được phân bổ theo hành trình người dùng, có think time và tỷ lệ thao tác giống thực tế. Một phần workload chạy dashboard tổng quan; phần còn lại dùng bảng chi tiết, filter và drill down.

### 13.3. Tiêu chí chấp nhận minh họa

| Chỉ số | Ngưỡng minh họa |
|---|---:|
| Dashboard load p95 | ≤ 6 giây |
| Query error rate | < 1% |
| Queue wait p95 | ≤ 1 giây |
| Freshness sau ETL | ≤ 30 phút |
| Refresh nền | Hoàn tất trong cửa sổ đã cam kết |
| Tài nguyên | Không có throttling kéo dài hoặc memory exhaustion |

Đây là ngưỡng giả định để minh họa cách viết SLA, không phải tiêu chuẩn chung của ngành. Nhóm BI cần thống nhất ngưỡng thực tế với người dùng, kiến trúc sư dữ liệu và quản trị nền tảng.

### 13.4. Diễn giải kết quả

- Nếu p95 tăng nhưng CPU database thấp và queue connection cao, kiểm tra connection pool hoặc giới hạn concurrency.
- Nếu query duration và CPU/slots database cùng tăng, xem query plan, scan volume và compute capacity.
- Nếu query nhanh nhưng dashboard vẫn chậm, kiểm tra số visual, payload và browser render.
- Nếu tải tương tác chỉ chậm khi refresh bắt đầu, tách hoặc dời workload nền.
- Nếu spike tạo queue ngắn nhưng hệ thống phục hồi nhanh, có thể chấp nhận nếu SLA không bị vi phạm.

## 14. Áp dụng theo nền tảng BI

Giới hạn cụ thể thay đổi theo phiên bản, loại capacity, connector, database và cấu hình triển khai. Luôn kiểm tra tài liệu hiện hành và cấu hình của môi trường thực tế.

### 14.1. Power BI và Microsoft Fabric

Power BI có thể dùng shared capacity, Premium/Fabric capacity hoặc DirectQuery tới nguồn dữ liệu. Khi kiểm thử cần tách:

- Thời gian truy vấn semantic model.
- Thời gian DirectQuery tới database.
- Mức sử dụng CPU và memory của capacity.
- Số kết nối DirectQuery và parallelism theo SKU.
- Tác động của refresh nền lên thao tác tương tác.

Microsoft Fabric Capacity Metrics app giúp phân tích mức tiêu thụ capacity và các sự kiện throttling của interactive/background operations. Không suy luận capacity còn dư chỉ từ một chỉ số CPU; xem lịch sử tiêu thụ và trạng thái throttle theo đúng khoảng thời gian. <https://learn.microsoft.com/fabric/enterprise/metrics-app>

### 14.2. Tableau

Với Tableau Server, theo dõi thời gian tải view, số người dùng đồng thời, tài nguyên CPU/RAM/disk và background tasks như extract refresh, subscription hoặc flow. Tableau có các administrative views; Tableau Resource Monitoring Tool cung cấp thêm góc nhìn về query, load time, concurrent users và tài nguyên máy chủ khi license phù hợp. <https://help.tableau.com/current/server/en-us/perf_monitor.htm>

Backgrounder xử lý các tác vụ nền. Nếu refresh và subscription bị xếp hàng, kiểm tra số Backgrounder process, lịch job và resource limits của site thay vì chỉ tăng tài nguyên cho VizQL. <https://help.tableau.com/current/server/en-us/server-backgrounder-resource-limits.htm>

### 14.3. Looker

Looker quản lý số kết nối tới database và có tùy chọn Max concurrent queries for this connection. Khi request vượt mức cấu hình, Looker có thể xếp hàng nội bộ; connection pool timeout quyết định thời gian request chờ trước khi bị hủy. Đo cả queue trong Looker và trạng thái query ở database. <https://docs.cloud.google.com/looker/docs/connecting-to-your-db>

### 14.4. BigQuery

BigQuery xác định dynamic concurrency dựa trên tài nguyên compute sẵn có; truy vấn bổ sung có thể được đưa vào queue. Với reservation, có thể cấu hình maximum concurrency target, nhưng tăng target không tự động bảo đảm nhiều query chạy nhanh hơn nếu slots không đủ. Theo dõi query queue, slots, pending jobs và reservation utilization. <https://docs.cloud.google.com/bigquery/docs/query-queues>

### 14.5. Excel và Google Sheets

Với báo cáo dùng bảng tính:

- Kiểm tra số người cùng mở và chỉnh sửa workbook.
- Đo thời gian refresh Power Query hoặc kết nối dữ liệu.
- Hạn chế công thức volatile và vùng tính toán quá lớn.
- Tránh nhiều workbook cùng refresh một nguồn vào một thời điểm.
- Dùng mô hình dữ liệu hoặc nguồn tổng hợp thay vì sao chép hàng trăm nghìn dòng qua nhiều sheet.
- Kiểm tra giới hạn connector, gateway và dịch vụ lưu trữ.

Tệp bảng tính có thể trở thành điểm nghẽn ở cả nguồn dữ liệu, tính toán cục bộ và đồng bộ cộng tác.

## 15. Báo cáo kết quả kiểm thử

Một báo cáo load test nên có:

| Nội dung | Thông tin cần ghi |
|---|---|
| Mục tiêu | SLA, số người dùng và workload cần xác minh |
| Môi trường | BI version, database, capacity, cấu hình node |
| Dữ liệu | Kích thước, grain, phân bố và thời điểm cập nhật |
| Kịch bản | Hành trình, think time, concurrency, thời lượng |
| Kết quả người dùng | p50/p95/p99, throughput, lỗi, timeout |
| Kết quả BI | Worker, queue, cache, render, throttling |
| Kết quả database | Query duration, connection, CPU, slots, queue |
| Tác vụ nền | Refresh duration, queue và failure |
| Bottleneck | Thành phần giới hạn và bằng chứng |
| Khuyến nghị | Tối ưu, giới hạn, scale hoặc phân lịch |
| Kết luận | PASS / INVESTIGATE / FAIL theo SLA |

Không chỉ lưu ảnh chụp dashboard metrics. Hãy lưu thời điểm bắt đầu/kết thúc, log request, query fingerprint, cấu hình tải và phiên bản báo cáo để có thể tái lập phép thử.

## 16. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng số tài khoản thay cho active sessions | Ước tính concurrency sai | Đo hành vi và think time |
| Chỉ test một request lặp lại | Không phản ánh dashboard thật | Mô phỏng nhiều hành trình và filter |
| Chỉ đo response time trung bình | Che khuất nhóm request chậm | Theo dõi p95 và p99 |
| Không tách queue time khỏi query time | Chẩn đoán sai database | Thu thập telemetry ở cả BI và DB |
| Chỉ test warm cache | Bỏ sót cold query | Chạy cả cold và warm cache |
| Chỉ test tải tương tác | Không phát hiện refresh tranh tài nguyên | Chạy mixed workload |
| Tăng concurrency cap mà không tăng compute | Nhiều query tranh tài nguyên hơn | Benchmark cap cùng compute và queue |
| Thêm BI node khi database đã nghẽn | Tăng số request đổ vào DB | Tối ưu DB hoặc tách workload |
| Tăng compute trước khi tối ưu SQL | Chi phí tăng nhưng latency vẫn cao | Kiểm tra query plan và scan volume |
| Không kiểm tra soak test | Bỏ sót memory leak hoặc queue tích lũy | Duy trì tải trong thời gian đủ dài |
| Chạy stress test không có ngưỡng dừng | Có thể gây ảnh hưởng dịch vụ | Dùng môi trường kiểm thử và kill criteria |
| Không kiểm tra freshness | Dashboard nhanh nhưng dữ liệu cũ | Đo độ trễ end-to-end của pipeline |

## 17. Bài thực hành độc lập: kiểm tra tải dashboard bán hàng

**Tình huống giả định riêng:** dashboard bán hàng được 120 người dùng hoạt động trong giờ cao điểm. Mỗi người thực hiện một thao tác sau mỗi 30 giây; một thao tác tạo trung bình ba truy vấn backend; thời gian chạy trung bình mỗi truy vấn là 2,5 giây. Mỗi ngày có một đợt refresh dữ liệu lớn chạy trong giờ làm việc.

### 17.1. Nhiệm vụ

1. Tính tốc độ thao tác mỗi giây.
2. Tính tốc độ truy vấn backend mỗi giây.
3. Ước tính số truy vấn đồng thời trung bình theo định luật Little.
4. Thiết kế load test gồm baseline, target, spike và soak.
5. Chọn các chỉ số cần theo dõi ở BI server và database.
6. Nêu cách phân biệt queue do connection pool với queue do database thiếu compute.
7. Đề xuất cách tách refresh nền khỏi workload tương tác.
8. Đưa ra ít nhất ba phương án tối ưu trước khi tăng capacity.
9. Xây dựng SLA minh họa cho p95, lỗi và freshness.
10. Viết kết luận PASS/INVESTIGATE/FAIL dựa trên dữ liệu giả định do nhóm tự bổ sung.

### 17.2. Gợi ý tự đối chiếu

```text
120 / 30 = 4 thao tác/giây
4 × 3 = 12 truy vấn/giây
12 × 2,5 = 30 truy vấn đồng thời trung bình
```

Con số 30 là ước tính tải trung bình. Kịch bản spike cần kiểm tra tải cao hơn; không thể kết luận capacity phù hợp chỉ từ phép tính này. Phải quan sát queue, throughput, p95/p99, tài nguyên và refresh trong bài kiểm thử.

## 18. Checklist trước khi xác nhận khả năng mở rộng

- [ ] Đã xác định số người dùng hoạt động và hành trình thực tế.
- [ ] Đã ước tính số request/query phát sinh trên mỗi thao tác.
- [ ] Đã xác định tải trung bình, peak và spike.
- [ ] Đã chuẩn bị dữ liệu kiểm thử gần thực tế.
- [ ] Đã kiểm tra cold cache và warm cache.
- [ ] Đã đo p50, p95, p99, throughput và error rate.
- [ ] Đã đo queue depth và queue wait.
- [ ] Đã đo connection pool, query concurrency và database compute.
- [ ] Đã theo dõi CPU, RAM, disk, network và capacity utilization.
- [ ] Đã kiểm tra refresh, subscription và tác vụ nền.
- [ ] Đã xác định bottleneck bằng bằng chứng.
- [ ] Đã tối ưu query, semantic model và dashboard trước khi scale.
- [ ] Đã đánh giá vertical, horizontal, data scaling và workload isolation.
- [ ] Đã đặt SLA và ngưỡng dừng test.
- [ ] Đã kiểm tra soak test và khả năng phục hồi sau spike.
- [ ] Đã lưu cấu hình tải, log, query và kết quả để tái lập.

## 19. Tài liệu tham khảo

- Google Cloud BigQuery: [Use query queues](https://docs.cloud.google.com/bigquery/docs/query-queues)
- Google Cloud BigQuery: [Understand slots](https://docs.cloud.google.com/bigquery/docs/slots)
- Google Cloud Looker: [Connecting Looker to your database](https://docs.cloud.google.com/looker/docs/connecting-to-your-db)
- Microsoft Fabric: [What is the Fabric Capacity Metrics app?](https://learn.microsoft.com/fabric/enterprise/metrics-app)
- Microsoft Fabric: [Troubleshoot capacity limit exceeded errors](https://learn.microsoft.com/fabric/enterprise/capacity-planning-troubleshoot-errors)
- Tableau Server: [Performance Monitoring Overview](https://help.tableau.com/current/server/en-us/perf_monitor.htm)
- Tableau Server: [Backgrounder Resource Limits](https://help.tableau.com/current/server/en-us/server-backgrounder-resource-limits.htm)

**Kết luận:** Kiểm tra tải đồng thời phải mô phỏng đúng hành vi người dùng, đo cả thời gian phản hồi và thời gian chờ tài nguyên, đồng thời quan sát BI platform, database và tác vụ nền. Hãy xác định bottleneck trước khi mở rộng; tối ưu truy vấn, mô hình dữ liệu và dashboard trước, sau đó mới tăng compute, thêm node hoặc tách workload. Khả năng mở rộng chỉ được xác nhận khi hệ thống đáp ứng SLA ở tải mục tiêu và phục hồi tốt sau các đợt tăng tải.
