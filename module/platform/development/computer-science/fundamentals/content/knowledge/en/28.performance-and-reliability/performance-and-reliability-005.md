# Đo chuẩn với tải đại diện, thời gian làm nóng và điều kiện tái lập

## 1. Benchmark trả lời câu hỏi gì?

Trong chương **Hiệu năng và tin cậy**, **đo chuẩn (benchmarking)** là quá trình đo hành vi của một chương trình hoặc hệ thống dưới **khối lượng công việc và điều kiện đã xác định**, sau đó dùng kết quả để đánh giá hoặc so sánh. Benchmark có giá trị khi trả lời được câu hỏi cụ thể, chẳng hạn:

- Một thuật toán tìm kiếm mới có giảm thời gian xử lý với dữ liệu thực tế không?
- API sản phẩm có đáp ứng được 150 yêu cầu mỗi giây vào giờ cao điểm không?
- Sau khi thêm bộ nhớ đệm, độ trễ của 95% yêu cầu có cải thiện mà không làm tăng lỗi không?
- Hệ thống có giữ được hiệu năng ổn định trong một khoảng tải kéo dài hay không?

Những câu hỏi đó khác nhau về **phạm vi**, **tải cần tạo** và **chỉ số phải quan sát**. Kết quả chạy một hàm trên máy cá nhân không tự chứng minh API triển khai trên mạng sẽ nhanh hơn. Ngược lại, một phép thử trên toàn hệ thống thường không chỉ ra ngay dòng mã nào gây chậm. Cần chọn mức đo phù hợp với quyết định cần đưa ra.

Một kết quả benchmark hữu ích phải gắn với ít nhất bốn thông tin:

1. **Đã đo cái gì?** Phiên bản mã, thao tác và ranh giới đo.
2. **Đo với tải nào?** Dữ liệu, tần suất, mức đồng thời và phân bố yêu cầu.
3. **Đo trong điều kiện nào?** Máy, cấu hình, môi trường, trạng thái cache và giai đoạn warm-up.
4. **Kết quả được tổng hợp ra sao?** Thời lượng đo, các mẫu thu thập, lỗi, độ biến thiên và cách so sánh.

Không có một con số “thời gian chạy” hoặc “yêu cầu/giây” đúng cho mọi hoàn cảnh. Mục tiêu là tạo ra **bằng chứng đo lường gắn với bối cảnh sử dụng**.

### 1.1. Phân biệt các hoạt động gần nhau

| Hoạt động | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Microbenchmark** | Một thao tác nhỏ tốn bao lâu/tài nguyên gì? | So sánh hai cách tra cứu trong một cấu trúc dữ liệu. |
| **Application/system benchmark** | Ứng dụng hoàn chỉnh hoạt động ra sao với khối lượng cụ thể? | Đo API đọc sản phẩm kèm database và cache. |
| **Load test** | Hệ thống đáp ứng tải dự kiến như thế nào? | Tạo mức 150 yêu cầu/giây trong 15 phút. |
| **Stress test** | Hệ thống bắt đầu suy giảm hoặc lỗi ở giới hạn nào? | Tăng dần tốc độ yêu cầu đến khi không còn đáp ứng tiêu chí. |
| **Soak/endurance test** | Hiệu năng có suy giảm qua thời gian dài không? | Theo dõi bộ nhớ, kết nối và lỗi trong nhiều giờ. |
| **Profiling** | Thời gian CPU, bộ nhớ hoặc I/O được sử dụng ở đâu? | Tìm hàm tiêu tốn nhiều CPU hoặc truy vấn SQL chậm. |

Các hoạt động có thể kết hợp: benchmark đo sự khác biệt, còn profiler cung cấp bằng chứng để tìm nguyên nhân. Chủ đề của bài này tập trung vào ba yếu tố quyết định chất lượng kết quả benchmark: **tải đại diện**, **làm nóng (warm-up)** và **điều kiện tái lập**.

## 2. Thiết kế tải đại diện cho người dùng và dữ liệu thực tế

Một benchmark chỉ có ý nghĩa trong phạm vi của **workload** mà nó mô phỏng. Nếu sản phẩm thực có nhiều thao tác đọc, tìm kiếm và ghi dữ liệu nhưng phép thử chỉ gọi một URL trả về kết quả từ cache, con số rất đẹp có thể không phản ánh trải nghiệm khách hàng.

### 2.1. Workload gồm nhiều chiều, không chỉ số request

| Chiều tải | Câu hỏi cần trả lời | Ví dụ cần mô tả |
| --- | --- | --- |
| **Loại thao tác** | Người dùng thực hiện những việc gì? | Xem sản phẩm, tìm kiếm, thêm giỏ, đặt hàng. |
| **Tỷ lệ thao tác** | Mỗi thao tác xuất hiện bao nhiêu? | 70% xem, 20% tìm kiếm, 10% đặt hàng. |
| **Dữ liệu đầu vào** | Kích thước và độ đa dạng ra sao? | 1 triệu sản phẩm; truy vấn ngắn/dài; mã hợp lệ/không hợp lệ. |
| **Tập dữ liệu được truy cập** | Truy cập phân bố đều hay tập trung vào một số bản ghi? | 20% sản phẩm chiếm 80% lượt xem, nếu số liệu thực tế chứng minh điều đó. |
| **Tốc độ đến** | Bao nhiêu yêu cầu đến theo thời gian? | 150 yêu cầu/giây trung bình, có đợt tăng 300 yêu cầu/giây. |
| **Mức đồng thời** | Có bao nhiêu yêu cầu hoặc phiên hoạt động cùng lúc? | Hàng chục yêu cầu đang xử lý; nhiều phiên chờ thao tác. |
| **Nhịp người dùng** | Giữa các thao tác có thời gian suy nghĩ không? | Xem sản phẩm rồi chờ vài giây trước khi tìm kiếm. |
| **Tỷ lệ đọc/ghi** | Thao tác có thay đổi dữ liệu không? | Đọc catalog, tạo đơn, cập nhật tồn kho. |
| **Phụ thuộc** | Có database, mạng, cache, dịch vụ khác? | Tìm kiếm gọi search service; đặt hàng gọi database và cổng thanh toán thử. |
| **Trạng thái dữ liệu** | Cache nóng/lạnh; số bản ghi; phân trang? | Trang đầu khác trang sâu; cache hit khác cache miss. |

Các tỷ lệ minh họa trong bảng **không phải cấu hình mặc định**. Chúng cần được xây dựng từ log ứng dụng, dữ liệu quan sát có thẩm quyền, hành trình nghiệp vụ hoặc mô hình dự báo có ghi rõ giả định. Khi dùng dữ liệu lấy từ hệ thống thực, hãy loại bỏ hoặc ẩn thông tin nhạy cảm trước khi đưa vào môi trường thử.

### 2.2. Ví dụ: benchmark ứng dụng bán hàng

Giả sử nhóm cần đánh giá hệ thống bán hàng với tải mục tiêu **100 yêu cầu/giây** ở môi trường thử nghiệm. Kịch bản minh họa:

| Hành vi | Tỷ lệ dự kiến | Lượng yêu cầu ở mức 100 req/s | Dữ liệu đầu vào cần thay đổi |
| --- | ---: | ---: | --- |
| Xem chi tiết sản phẩm | 70% | 70 req/s | Mã sản phẩm phổ biến/ít phổ biến, sản phẩm có/không có cache. |
| Tìm kiếm | 20% | 20 req/s | Từ khóa phổ biến/hiếm, số lượng kết quả, trang kết quả. |
| Đặt hàng | 10% | 10 req/s | Số lượng mặt hàng, tình trạng tồn kho, phương thức thanh toán thử. |
| **Tổng** | **100%** | **100 req/s** | Dùng tập dữ liệu và kịch bản đã chuẩn bị. |

Ở mức 100 yêu cầu/giây, nếu duy trì chính xác trong **10 phút đo ổn định**, bộ tạo tải dự kiến phát ra **60.000 yêu cầu**. Đây là số lượng *được lên lịch gửi*, không bảo đảm hệ thống sẽ xử lý thành công đủ 60.000 yêu cầu. Phải ghi riêng số yêu cầu đã gửi, đã hoàn tất, thất bại, bị từ chối hoặc không thể tạo vì bộ sinh tải quá tải.

Để tải có tính đại diện, nên mô phỏng thêm những đặc điểm thực tế:

- **Độ lệch truy cập:** sản phẩm nổi bật thường được xem nhiều hơn sản phẩm hiếm; nếu toàn bộ request trỏ vào một sản phẩm, cache hit có thể cao bất thường.
- **Kích thước dữ liệu:** database với 1.000 bản ghi có thể hành xử khác với database hàng triệu bản ghi, nhất là khi chỉ mục không phù hợp hoặc toàn bộ dữ liệu vừa bộ nhớ.
- **Luồng nghiệp vụ:** đặt hàng phải tạo trạng thái đúng; việc lặp vô hạn một đơn hàng trùng khóa có thể chủ yếu đo lỗi xác thực thay vì đo luồng thành công.
- **Dữ liệu thử độc lập:** mỗi đơn có mã riêng; kế hoạch reset/cleanup phải được xác định để dữ liệu không tăng vô hạn qua các lượt đo.
- **Đường lỗi:** thêm một tỷ lệ có chủ đích các thao tác bị từ chối, timeout hoặc hết hàng nếu những tình huống đó thuộc phạm vi cần đánh giá; báo cáo tách biệt khỏi luồng thành công.

Các thao tác tạo đơn hoặc thanh toán chỉ được thực hiện trên **môi trường thử nghiệm với tài khoản và dịch vụ sandbox**, tránh tác động dữ liệu giao dịch thực tế.

### 2.3. Arrival rate khác số người dùng ảo

Hai cách tạo tải phổ biến:

- **Closed-loop:** mỗi người dùng ảo gửi một yêu cầu, chờ phản hồi rồi mới gửi tiếp (có thể thêm thời gian suy nghĩ). Khi hệ thống chậm, tốc độ tạo yêu cầu tự giảm.
- **Open-loop:** bộ sinh tải cố gắng gửi yêu cầu theo lịch độc lập với thời gian phản hồi, chẳng hạn 100 yêu cầu mới mỗi giây.

Closed-loop hữu ích khi mô phỏng hành vi người dùng và số phiên hoạt động. Open-loop hữu ích khi muốn xác định phản ứng của dịch vụ trước **tốc độ yêu cầu đến từ bên ngoài**. Chọn mô hình phù hợp với câu hỏi đo và bảo đảm bộ sinh tải có đủ tài nguyên.

Ví dụ, nếu dịch vụ khựng 2 giây, một người dùng ảo closed-loop sẽ chờ rồi mới gửi yêu cầu tiếp, khiến tổng số yêu cầu đến giảm. Nếu công cụ chỉ đo yêu cầu đã bắt đầu và bỏ qua những thời điểm đáng lẽ phải gửi, báo cáo có thể **đánh giá thấp độ trễ khi quá tải**; hiện tượng này thường được gọi là **coordinated omission**. Với tải open-loop, cũng phải ghi nhận lượt gửi bị trễ hoặc bị rơi khi bộ tạo tải không theo kịp lịch.

Trong điều kiện hệ thống **ổn định**, định luật Little liên hệ lượng công việc trung bình trong hệ thống với thông lượng thực và thời gian lưu lại trung bình:

\[
L = \lambda W
\]

Trong đó `L` là số yêu cầu trung bình đang ở trong hệ thống; `λ` là số yêu cầu hoàn tất trung bình mỗi giây khi dòng vào và ra cân bằng; `W` là thời gian trung bình một yêu cầu ở trong hệ thống. Ví dụ, với thông lượng thực **100 req/s** và thời gian trong hệ thống trung bình **0,3 giây**, ta ước lượng khoảng **30 yêu cầu** đang hiện diện trung bình. Quan hệ này **không biến 100 req/s thành 100 người dùng** và không nên áp dụng máy móc trong giai đoạn hàng đợi đang tăng liên tục.

## 3. Chọn chỉ số: nhanh, ổn định và đúng

Benchmark đáng tin cần đo cả **hiệu năng** lẫn **tính đúng và khả năng phục vụ**. Một hệ thống trả về lỗi ngay lập tức có thể có độ trễ thấp, nhưng không thể gọi là đáp ứng tốt.

### 3.1. Các chỉ số cơ bản

| Chỉ số | Ý nghĩa | Cạm bẫy cần tránh |
| --- | --- | --- |
| **Latency** | Thời gian của một yêu cầu/đơn vị công việc | Phải xác định đo từ đâu đến đâu; phân biệt thời gian client thấy và thời gian service xử lý. |
| **Throughput** | Lượng công việc hoàn tất mỗi đơn vị thời gian | Tách *offered load* (yêu cầu gửi đến) và *achieved throughput* (thực tế hoàn tất). |
| **Error rate** | Tỷ lệ yêu cầu thất bại hoặc không đạt tiêu chí | Ghi lỗi HTTP, timeout, sai kết quả, lỗi nghiệp vụ theo định nghĩa rõ ràng. |
| **Concurrency/in-flight** | Lượng công việc đang xử lý đồng thời | Không đồng nhất với số người dùng đăng nhập. |
| **CPU, memory, GC** | Mức dùng tài nguyên xử lý và thu gom rác | CPU cao không tự khẳng định tối ưu; phải xem cả throughput, latency và giới hạn tài nguyên. |
| **Disk/network/database** | I/O, kết nối, truy vấn, hàng đợi và chờ khóa | Thiếu các chỉ số này dễ nhầm nghẽn database thành lỗi CPU ứng dụng. |

Trong ứng dụng web, cần đặt tên cụ thể: `latency_client` là từ lúc bộ sinh tải gửi tới khi nhận phản hồi; `latency_server` có thể không bao gồm độ trễ mạng; `queue_wait` đo thời gian chờ trước xử lý. Các giá trị đó **không hoán đổi cho nhau**.

### 3.2. Percentile và độ trễ đuôi

Một trung bình tốt có thể che khuất những yêu cầu rất chậm. Các **percentile** giúp quan sát phân bố:

- **p50:** khoảng 50% mẫu có độ trễ không lớn hơn ngưỡng đó, theo quy ước percentile của công cụ.
- **p95:** khoảng 95% mẫu không lớn hơn ngưỡng đó; hữu ích để theo dõi phần đuôi chậm hơn đa số yêu cầu.
- **p99:** khoảng 99% mẫu không lớn hơn ngưỡng đó; chỉ rõ một phần nhỏ yêu cầu rất chậm.
- **Max:** giá trị lớn nhất quan sát được; nhạy với nhiễu và kích thước mẫu nhưng có ích khi điều tra ngoại lệ.

Ví dụ một phép đo có `p50 = 90 ms`, `p95 = 280 ms`, `p99 = 800 ms` nghĩa là nhiều yêu cầu phản hồi nhanh nhưng phần đuôi có thể chậm đáng kể. Không nên diễn giải `p99 = 800 ms` thành “mọi yêu cầu đều không quá 800 ms” vì khoảng 1% mẫu có thể chậm hơn. Cũng cần nhớ cách nội suy percentile của các công cụ có thể khác nhau, nên so sánh theo **cùng một cách tính**.

Percentile chỉ có ý nghĩa khi số mẫu đủ phù hợp và được thu thập trong khoảng đo rõ ràng. Với 100 yêu cầu, phần đuôi p99 chịu ảnh hưởng lớn bởi một vài quan sát. Với hàng chục nghìn yêu cầu, số liệu ổn định hơn nhưng **không phải mọi mẫu đều độc lập**: nhiều request chịu chung một lần GC hoặc cùng một đợt nghẽn mạng. Thực hành tốt là xem histogram, các đợt tăng đột biến theo thời gian và biến động giữa nhiều lượt chạy.

**Không chỉ tính latency trên các response thành công rồi bỏ qua timeout.** Khi quá tải, cách lọc đó có thể khiến các yêu cầu hoàn tất nhanh trông đẹp hơn trong khi nhiều yêu cầu không nhận được kết quả. Hãy công bố tỷ lệ và số lượng thất bại, cách ghi nhận timeout và mọi điều kiện loại mẫu.

### 3.3. Đặt tiêu chí trước khi chạy

Một bộ tiêu chí minh họa cho luồng đọc sản phẩm có thể là:

| Điều kiện | Ngưỡng ví dụ |
| --- | --- |
| Tốc độ yêu cầu được gửi theo lịch | 100 req/s trong khoảng đo ổn định |
| Tỷ lệ lỗi kỹ thuật | Dưới 0,5% |
| p95 độ trễ nhìn từ client | Dưới 300 ms |
| p99 độ trễ nhìn từ client | Dưới 800 ms |
| Bộ tạo tải | Không bị CPU bão hòa, không rơi lượt gửi theo lịch |
| Tài nguyên hệ thống | Không có xu hướng tăng bộ nhớ không kiểm soát trong khoảng đo |

Đây **chỉ là ví dụ**, không phải tiêu chuẩn chung. Ngưỡng thực tế phải dựa trên nhu cầu người dùng, SLO/SLA nếu có và điều kiện của dịch vụ. Khi so sánh hai phiên bản, phải giữ nguyên tiêu chí và cách đo.

## 4. Warm-up: vì sao lần chạy đầu tiên thường khác?

**Warm-up (làm nóng)** là quá trình đưa hệ thống đến một trạng thái xác định trước khi thu các mẫu dùng để đánh giá một kịch bản. Khái niệm quan trọng vì chương trình có thể xử lý chậm hơn hoặc nhanh hơn tùy **trạng thái trước đó**.

Các nguyên nhân thường gặp:

| Thành phần | Điều có thể xảy ra ở đầu lượt chạy | Tác động lên phép đo |
| --- | --- | --- |
| **Runtime/JIT** | Một số runtime biên dịch hoặc tối ưu mã sau những lần thực thi đầu | Các lần đầu không đại diện cho trạng thái chạy ổn định. |
| **Cache ứng dụng** | Cache trống rồi dần tích lũy dữ liệu | Cache miss/hit thay đổi tỷ lệ và latency. |
| **Database và hệ điều hành** | Trang dữ liệu/chỉ mục được nạp vào bộ đệm | Lần truy cập đầu có thể cần đọc đĩa. |
| **Kết nối** | Tạo pool kết nối, thiết lập TLS, xác thực | Phát sinh chi phí trước khi tái sử dụng kết nối. |
| **Container/ứng dụng** | Nạp mô-đun, khởi tạo đối tượng, khởi động service | Lần gọi đầu có thể chậm hơn đáng kể. |
| **CPU và phần cứng** | Xung nhịp, nhiệt độ và giới hạn công suất thay đổi theo tải | Kết quả bị ảnh hưởng bởi chế độ năng lượng, nhiệt hoặc throttling. |
| **GC và cấp phát bộ nhớ** | Các chu kỳ dọn rác chưa xuất hiện trong đo ngắn | Độ trễ đuôi của đo dài có thể khác đo ngắn. |

Không phải mọi runtime đều có JIT; ví dụ CPython thông dụng không có cơ chế tối ưu JIT giống JVM. Warm-up cũng không phải phương thuốc xử lý toàn bộ nhiễu: mạng, dữ liệu và tải nền vẫn có thể dao động sau khi làm nóng.

### 4.1. Phân biệt đo khởi động lạnh và đo trạng thái ổn định

**Cold-start benchmark** đo tình huống khởi động mới hoặc dữ liệu/cache chưa sẵn sàng: ví dụ thời gian container nhận request đầu tiên hay truy cập sản phẩm chưa có trong cache. **Steady-state benchmark** đo khi hệ thống đã đi qua giai đoạn khởi tạo theo điều kiện đã định.

Cả hai đều hợp lệ **nếu đúng câu hỏi**. Một hệ thống serverless cần thời gian phản hồi của request đầu tiên tốt thì không được bỏ toàn bộ cold start. Với dịch vụ chạy lâu, steady state có thể quan trọng hơn để đánh giá tải hàng ngày. Nên tách hai kịch bản, thay vì làm nóng rồi tuyên bố đã đo được cold start.

### 4.2. Quy trình warm-up có kiểm soát

```mermaid
flowchart LR
    A["Chuẩn bị môi trường và dữ liệu"] --> B["Khởi động dịch vụ"]
    B --> C["Tăng tải dần (ramp-up)"]
    C --> D["Warm-up bằng tải mục tiêu"]
    D --> E{"Đã đạt điều kiện ổn định?"}
    E -->|Chưa| D
    E -->|Có| F["Đo trong khoảng cố định"]
    F --> G["Ghi kết quả, tài nguyên và lỗi"]
```

Một lịch minh họa khi đo API ở mức **100 req/s**:

1. **Chuẩn bị:** triển khai đúng build, nạp dữ liệu và reset trạng thái theo kịch bản.
2. **Ramp-up:** trong 1 phút tăng dần từ tải thấp tới 100 req/s để tránh một đột biến khởi đầu ngoài mục tiêu.
3. **Warm-up:** chạy workload cùng tỷ lệ thao tác và dữ liệu đã định trong ít nhất một khoảng quan sát ban đầu, ví dụ 3 phút; **không đưa mẫu này vào kết quả steady-state**.
4. **Kiểm tra ổn định:** so sánh các cửa sổ liên tiếp về throughput, latency, tỷ lệ cache hit, CPU và GC; tìm xu hướng thay đổi rõ ràng, backlog tăng hoặc lỗi bất thường.
5. **Đo:** khi điều kiện đã đạt, thu dữ liệu trong 10 phút theo kế hoạch; đánh dấu ranh giới thời gian rõ ràng.
6. **Lưu dấu vết:** ghi lại thời điểm bắt đầu/kết thúc mỗi pha, các chỉ số và trạng thái môi trường.

Không có thời gian warm-up cố định áp dụng cho mọi phần mềm. “3 phút” ở đây chỉ minh họa; workload có thể cần vài giây hoặc lâu hơn. Quan trọng là **tiêu chí chuyển pha được xác định trước**. Ví dụ: tỷ lệ cache hit và độ trễ giữa các cửa sổ gần đây không còn biến đổi có hệ thống, CPU không tiếp tục tăng vì khởi tạo và các pool đã sẵn sàng. Nếu không ổn định trong giới hạn thời gian đã định, báo cáo hiện tượng đó thay vì âm thầm kéo dài đến khi có kết quả đẹp.

### 4.3. Warm-up không được làm thay đổi bài toán

Một số sai lệch thường gặp:

- Warm-up chỉ dùng một sản phẩm, đo cũng chỉ sản phẩm đó: kết quả phản ánh cache cực nóng, không phải phân bố truy cập thực.
- Warm-up chạy 100% đọc, nhưng pha đo có nhiều thao tác ghi: cơ sở dữ liệu, index và cache không được chuẩn bị đúng điều kiện mục tiêu.
- Lượt thử phiên bản A dùng cache lạnh, phiên bản B dùng cache nóng: kết quả so sánh không công bằng.
- Warm-up được loại khỏi báo cáo dù **yêu cầu thực** đòi phản hồi nhanh ngay sau khi triển khai: đã loại mất một phần quan trọng của trải nghiệm người dùng.
- Thời gian warm-up dài gây CPU throttling hoặc tăng dữ liệu thử quá mức: kết quả đo chịu ảnh hưởng không mong muốn.

Cần xác định rõ **chính sách cache**: xóa cache trước mỗi lượt nếu đo lạnh, hoặc nạp cache theo một phân bố và điều kiện cụ thể nếu đo nóng; đồng thời thu cache hit rate để kiểm chứng. Không nên xóa cache giữa pha đo steady state trừ khi chính việc xóa là một phần workload mục tiêu.

## 5. Điều kiện tái lập: biến phép đo thành thí nghiệm có thể kiểm tra

Một kết quả benchmark đáng tin cần đủ thông tin để người khác **lặp lại cùng quy trình và hiểu mức sai khác hợp lý**. Tái lập không có nghĩa mọi lần chạy phải cho số đo giống hệt: scheduler, phần cứng, mạng và các tiến trình nền tạo biến thiên ngay cả khi cấu hình giữ nguyên.

### 5.1. Những điều phải cố định hoặc ghi lại

| Nhóm điều kiện | Thông tin cần lưu |
| --- | --- |
| **Mã và build** | Commit/tag, phiên bản dependency, cờ tối ưu, artifact/container image cụ thể. |
| **Runtime** | Ngôn ngữ và phiên bản, JVM/Node/Python runtime, cấu hình GC, cờ chạy. |
| **Máy và hệ điều hành** | CPU, số nhân, RAM, kiến trúc, phiên bản OS/kernel, ổ đĩa, giới hạn container. |
| **Tài nguyên được cấp** | CPU quota, memory limit, số replica, thread pool, connection pool. |
| **Cấu hình ứng dụng** | Feature flag, timeout, retry, batch size, cache policy, mức log. |
| **Hạ tầng phụ thuộc** | Phiên bản/config database, search, queue, cache, dịch vụ giả lập hoặc sandbox. |
| **Dữ liệu** | Quy mô, sơ đồ và chỉ mục database, phân bố khóa, seed tạo dữ liệu, trạng thái trước thử. |
| **Tải** | Phiên bản công cụ, script, RPS/concurrency, phân bố thao tác, thời gian suy nghĩ, ramp-up/warm-up/measurement. |
| **Mạng** | Địa điểm đặt bộ sinh tải so với server, độ trễ mạng, giới hạn băng thông nếu áp dụng. |
| **Bối cảnh đo** | Thời gian đo, tiến trình nền, tải dùng chung, chính sách năng lượng và nhiệt độ nếu ảnh hưởng lớn. |

Trên máy cá nhân, ít nhất cần cố gắng tắt hoặc tránh tiến trình nền nặng và duy trì cùng cấu hình nguồn điện. Trên đám mây, cùng loại máy ảo không đảm bảo phần cứng và tải lân cận giống nhau tuyệt đối; hãy chạy lặp nhiều lượt và ghi dấu môi trường. **Không so sánh máy phát triển và máy chủ khác cấu hình như thể chỉ có thay đổi mã nguồn.**

### 5.2. Mẫu biên bản chạy benchmark

Ví dụ cấu hình được mô tả trong báo cáo, các giá trị là **giả định**:

```yaml
benchmark_id: catalog-100rps-2026-11-29
application:
  build: <commit-hoac-digest-cu-the>
  replicas: 2
  cpu_limit_per_replica: "2 vCPU"
  memory_limit_per_replica: "2 GiB"
dependencies:
  database: "PostgreSQL - ghi ro phien ban va cau hinh"
  cache: "Redis - ghi ro phien ban va cau hinh"
dataset:
  products: 1000000
  seed: 2026
  cache_policy: "warm theo workload"
workload:
  arrival_rate: "100 req/s"
  operation_mix: "read 70%, search 20%, checkout 10%"
  ramp_up: "1 min"
  warm_up: "3 min; kiem tra do on dinh truoc khi do"
  measurement: "10 min"
environment:
  generator: "may rieng; ghi ro thong so va phien ban tool"
  network: "ghi ro vi tri generator va server"
results:
  offered_requests: "ghi so da len lich va da gui"
  completed_requests: "ghi so da hoan tat"
  errors: "ghi so luong va loai loi"
```

Các trường trong khối YAML trên chỉ là **mẫu tài liệu hóa phép đo**, không phải cấu hình chung cho mọi công cụ. Khi chạy thật cần thay bằng giá trị chính xác và lưu kèm raw result, cấu hình hiện hành, script và cách xử lý mẫu. Đối với yếu tố cố ý thay đổi giữa A và B, phải ghi riêng từng phiên bản.

### 5.3. Tách biến độc lập và biến gây nhiễu

Giả sử muốn biết **thay đổi chỉ mục database** có làm truy vấn sản phẩm nhanh hơn không. Biến chủ động thay đổi là bộ chỉ mục; các yếu tố như lượng dữ liệu, phân bố khóa, cấu hình database, mức tải và trạng thái cache phải được giữ tương đương hoặc kiểm soát. Nếu vừa thêm chỉ mục, vừa tăng RAM, vừa đổi 100 req/s thành 50 req/s thì không thể quy kết phần cải thiện do chỉ mục.

Trong thực tế, những biến khó kiểm soát như nhiệt độ, tải cloud hoặc GC vẫn dao động. Cách xử lý là **chạy nhiều lượt độc lập**, lưu số liệu gốc, so sánh phân bố thay vì chỉ một số trung bình và thừa nhận độ bất định.

## 6. Thực hành: một microbenchmark Python đơn giản

Ví dụ sau đo thời gian xử lý các danh sách số nguyên bằng thư viện chuẩn Python. Mục tiêu là minh họa cách **chuẩn bị input có seed cố định, làm nóng, đo nhiều lượt và tính toán kết quả**. Đây là microbenchmark trong một tiến trình, **không mô phỏng tải API, mạng, database hay nhiều người dùng**.

```python
import random
import statistics
import time


def sap_xep_va_lay_min(ds):
    # Tạo danh sách đã sắp xếp rồi đọc phần tử đầu tiên.
    return sorted(ds)[0]


def tao_du_lieu(seed=42):
    rng = random.Random(seed)
    return [rng.sample(range(100_000), 500) for _ in range(100)]


def chay_mot_dot(du_lieu):
    # Mỗi đợt thực hiện đủ 100 thao tác để giảm ảnh hưởng
    # tương đối của chi phí đọc đồng hồ đơn lẻ.
    tong_kiem_tra = 0
    for ds in du_lieu:
        tong_kiem_tra += sap_xep_va_lay_min(ds)
    return tong_kiem_tra


du_lieu = tao_du_lieu()
ket_qua_mau = chay_mot_dot(du_lieu)

# Pha warm-up: thực hiện cùng loại dữ liệu, không đưa vào kết quả.
for _ in range(5):
    assert chay_mot_dot(du_lieu) == ket_qua_mau

do_ms = []
for _ in range(20):
    bat_dau = time.perf_counter_ns()
    ket_qua = chay_mot_dot(du_lieu)
    ket_thuc = time.perf_counter_ns()
    assert ket_qua == ket_qua_mau
    do_ms.append((ket_thuc - bat_dau) / 1_000_000)

print(f"Median moi dot (100 thao tac): {statistics.median(do_ms):.3f} ms")
print(f"Khoang do: {min(do_ms):.3f} - {max(do_ms):.3f} ms")
print(f"So dot duoc do: {len(do_ms)}")
```

Ở đây `perf_counter_ns()` là đồng hồ phù hợp để đo khoảng thời gian; chỉ **hiệu** giữa hai lần đọc đồng hồ có ý nghĩa. Mỗi phần tử `do_ms` là **thời gian của 100 thao tác**, không phải latency của một request độc lập. `median(do_ms)` giúp nhìn giá trị điển hình của những đợt đã đo; khoảng nhỏ nhất–lớn nhất chỉ cho biết độ dao động quan sát được, chưa phải khoảng tin cậy thống kê.

**Giới hạn của ví dụ:**

- Warm-up 5 lượt chỉ minh họa thao tác, chưa bảo đảm runtime đã ổn định; cần xem kết quả theo thời gian để chọn điều kiện phù hợp.
- Việc dùng cùng input được giữ cố định giúp so sánh thuật toán, nhưng có thể làm cache và dự đoán nhánh khác kịch bản dữ liệu thay đổi thực tế.
- `sorted(ds)[0]` có chi phí cấp phát và sắp xếp; nếu mục tiêu chỉ là tìm phần tử nhỏ nhất thì đây không phải thuật toán tối ưu. Muốn so sánh với `min(ds)`, cần dùng cùng input, xác nhận kết quả tương đương và đo nhiều lượt.
- Với đoạn mã rất ngắn, chi phí vòng lặp, interpreter và đồng hồ có thể trở thành tỷ trọng lớn; hãy tăng kích thước đợt đo hoặc dùng công cụ đo chuyên dụng phù hợp.
- Mỗi lượt chạy trong cùng tiến trình không hoàn toàn độc lập; cần lặp lại cả quá trình trong các tiến trình mới nếu muốn đánh giá biến thiên giữa lần khởi chạy.

Một cách bổ sung là dùng `timeit` để so sánh những biểu thức nhỏ vì thư viện này giúp giảm sai sót khi định thời. Tuy nhiên, `timeit` cũng không thay thế được dữ liệu đại diện, các pha warm-up, việc kiểm tra tính đúng hoặc benchmark trên toàn hệ thống.

## 7. Thực hành: xây dựng quy trình đo tải hệ thống

Đối với một API bán hàng, nên thiết kế **kịch bản chạy có thể lặp lại** thay vì bấm thử một vài lần. Công cụ như k6, JMeter hoặc công cụ tạo tải nội bộ có thể thực thi kế hoạch; tên công cụ ít quan trọng hơn việc chúng đo đúng câu hỏi.

### 7.1. Tạo hồ sơ tải theo pha

```text
Mục tiêu: đo trạng thái ổn định ở mức 100 req/s

Pha 0 - Preflight
  - Kiểm tra health, phiên bản ứng dụng, dữ liệu thử.
  - Kiểm tra bộ sinh tải gửi đủ request, còn tài nguyên.

Pha 1 - Ramp-up (1 phút, không lấy mẫu kết luận)
  - Tăng dần tốc độ lên mức 100 req/s.

Pha 2 - Warm-up (ví dụ 3 phút, hoặc tới ngưỡng ổn định đã định)
  - Tỷ lệ thao tác: xem 70%, tìm kiếm 20%, đặt hàng 10%.
  - Quan sát cache hit, CPU, lỗi, độ trễ, pool kết nối.

Pha 3 - Measure (10 phút, lấy mẫu chính)
  - Giữ lịch gửi yêu cầu và phân bố thao tác như pha 2.
  - Thu latency, throughput, timeout, lỗi nghiệp vụ, tài nguyên.
  - Ghi các lượt gửi không theo kịp lịch hoặc bị rơi.

Pha 4 - Sau khi chạy
  - Chốt dữ liệu đo theo khung thời gian của pha 3.
  - Lưu manifest, raw data, log, dashboard, trạng thái dữ liệu.
```

Để không vô tình chỉ đo bộ sinh tải, hãy giám sát **máy tạo tải** và **máy chủ** cùng lúc. Nếu bộ sinh tải hết CPU, không tạo đủ lịch request, hoặc mạng của bộ sinh tải đã bão hòa, phép đo không chứng minh giới hạn của server. Nếu tải liên tục đổ vào khiến hàng đợi tăng nhanh, phải ghi trạng thái đó thay vì gọi hệ thống đã “ổn định”.

### 7.2. Kiểm tra tính đúng cùng lúc với latency

Một kịch bản không nên chỉ kiểm tra mã HTTP `200`. Cần đánh giá các điều kiện phù hợp với luồng nghiệp vụ:

- API trả đúng cấu trúc dữ liệu, trường bắt buộc và mã sản phẩm tương ứng.
- Truy vấn tìm kiếm không trả kết quả từ tập dữ liệu sai hoặc cache cũ ngoài chính sách.
- Luồng tạo đơn trả mã đơn hợp lệ, tổng tiền đúng và không tạo đơn trùng do retry.
- Request timeout, lỗi mạng và phản hồi sai đều được thống kê theo quy tắc rõ ràng.

Một phép thử tối ưu nhưng bỏ qua các kết quả sai là phép thử thiếu mục tiêu. Kết quả “nhanh hơn” chỉ có ý nghĩa khi **chức năng tương đương** và độ tin cậy vẫn đạt yêu cầu.

## 8. So sánh baseline và phiên bản mới một cách công bằng

**Baseline** là kết quả đối chứng ở cấu hình/phiên bản được chọn. Để kết luận thay đổi mã mang lại cải thiện, cần thử cả hai phiên bản bằng **cùng quy trình, cùng workload và điều kiện gần tương đương**.

Ví dụ kết quả giả định tại mức tải mục tiêu **100 req/s**, sau warm-up:

| Chỉ số | Phiên bản A (baseline) | Phiên bản B (thay đổi) |
| --- | ---: | ---: |
| Offered load | 100 req/s | 100 req/s |
| Throughput hoàn tất | 99,8 req/s | 99,9 req/s |
| p50 latency | 85 ms | 70 ms |
| p95 latency | 270 ms | 170 ms |
| p99 latency | 560 ms | 330 ms |
| Tỷ lệ lỗi | 0,2% | 0,1% |
| CPU trung bình | 68% | 61% |

Trong ví dụ này, p95 giảm từ 270 ms xuống 170 ms, tương đương:

\[
\text{Tỷ lệ giảm p95} = \frac{270 - 170}{270} \times 100\% \approx 37,0\%.
\]

Đây mới là **một bảng số liệu giả định**; nếu chỉ đo một lượt thì chưa đủ kết luận thay đổi sẽ luôn tạo ra mức cải thiện đó. Cũng không thể kết luận từ CPU thấp hơn rằng phiên bản B luôn tiết kiệm chi phí hơn khi chưa xét cấu hình, tài nguyên được cấp và khối lượng xử lý.

### 8.1. Lặp nhiều lượt và kiểm soát thứ tự

Một kế hoạch so sánh có thể là:

1. Chạy benchmark A sau khi reset/chuẩn bị môi trường, warm-up và đo.
2. Chạy B bằng cùng quy trình và điều kiện.
3. Lặp lại nhiều lần, có thể luân phiên **A–B–B–A** để giảm tác động của xu hướng thay đổi theo thời gian.
4. Tổng hợp **theo từng lượt đo**: trung vị và độ phân tán của p95, p99, throughput, tỷ lệ lỗi; đồng thời giữ raw measurements để điều tra khi cần.
5. Nếu biến động giữa các lượt lớn, tăng số lượt, điều tra nguyên nhân hoặc dùng phương pháp thống kê thích hợp trước khi kết luận.

Không nên lấy mẫu nhanh nhất của B so với mẫu chậm nhất của A. Cũng không nên báo “B nhanh hơn 37%” mà bỏ qua lỗi tăng, throughput giảm hoặc việc chỉ đo đúng một loại truy vấn. Nếu tải không đạt yêu cầu trong một lượt, ghi nhận là **benchmark không đáp ứng điều kiện**, không âm thầm bỏ lượt đó mà không có tiêu chí loại mẫu trước.

### 8.2. Những cách diễn giải cần thận trọng

**Latency giảm nhưng throughput không đổi:** có thể là cải thiện trải nghiệm tại tải cố định, nhưng chưa chứng minh mức tải tối đa tăng. Cần thêm thí nghiệm tìm giới hạn nếu đó là câu hỏi đặt ra.

**Throughput tăng nhưng p99 xấu đi:** có thể hệ thống xử lý được nhiều việc hơn nhưng trải nghiệm của nhóm yêu cầu chậm nhất tệ đi; cần cân nhắc SLO và mức độ quan trọng của các request đó.

**Chỉ số p95 toàn hệ thống đẹp hơn:** có thể do tỷ lệ request dễ tăng. Hãy báo cáo theo từng loại thao tác/endpoint và theo toàn hệ thống với trọng số workload đã định.

**Không thấy lỗi trong 10 phút:** không chứng minh hệ thống sẽ ổn định hàng ngày. Nếu quan tâm rò rỉ bộ nhớ, tích tụ backlog, kết nối hoặc dữ liệu, cần thêm soak test đủ dài.

## 9. Các lỗi thiết kế benchmark thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng dữ liệu quá nhỏ hoặc quá đơn điệu | Cache hit cao, không lộ chi phí chỉ mục hoặc truy vấn khó | Dựng dữ liệu có quy mô và phân bố đại diện. |
| Chỉ đo một request hoặc một lượt | Kết quả chịu ảnh hưởng lớn từ nhiễu và trạng thái ban đầu | Có nhiều mẫu, nhiều lượt và quan sát biến thiên. |
| Không tách warm-up khỏi pha đo | Kết quả pha khởi tạo lẫn vào steady-state | Ghi thời gian pha và loại mẫu đúng theo mục tiêu. |
| Luôn bỏ cold start | Không thể đánh giá request đầu sau triển khai | Đo cold start thành kịch bản riêng khi sản phẩm cần. |
| Thay đổi CPU/RAM hoặc cấu hình giữa A và B | Không phân biệt tác động của mã với môi trường | Cố định hoặc ghi nhận từng biến thay đổi. |
| Không kiểm soát mức tải thực gửi | Có thể báo hiệu năng tốt vì generator không gửi đủ | Ghi offered load, actual send rate và dropped iterations. |
| Chỉ nhìn latency thành công | Timeout và lỗi bị che khuất | Báo cả lỗi, timeout và kết quả sai. |
| Chỉ dùng average | Độ trễ đuôi bị che | Xem p50/p95/p99, histogram và diễn biến theo thời gian. |
| Lưu ảnh dashboard nhưng không lưu cấu hình | Không thể lặp lại và xác minh kết quả | Lưu script, commit, input, manifest, raw samples. |
| Trộn kết quả của nhiều loại request | Đường nhanh áp đảo đường chậm | Phân tích theo endpoint, loại tác vụ và mix tổng. |

Đặc biệt, **benchmark và tối ưu hóa phải giữ tính đúng**. Nếu thay đổi mã khiến sản phẩm đọc sai giá hoặc bỏ qua bước xác thực, một con số latency thấp hơn không đại diện cho một phiên bản tốt hơn.

## 10. Checklist trước khi công bố kết quả

Trước khi so sánh hoặc chia sẻ báo cáo, trả lời được những câu sau:

1. **Mục tiêu:** benchmark đang đo thuật toán, một API hay toàn hệ thống? Quyết định nào sẽ dựa trên kết quả?
2. **Workload:** dữ liệu, phân bố thao tác, tải đến và mức đồng thời có được mô tả rõ không? Vì sao được xem là đại diện?
3. **Đường đi:** có đo đúng phụ thuộc cần kiểm tra như database, cache và mạng không?
4. **Warm-up:** có phân biệt cold start và steady state? Thời gian và điều kiện kết thúc warm-up là gì?
5. **Môi trường:** mã nguồn, runtime, hạ tầng, dữ liệu, cấu hình và công cụ đã được ghi lại chưa?
6. **Độ tin cậy của phép đo:** generator có gửi đủ tải và không quá tải? Hệ thống có backlog tăng không?
7. **Chỉ số:** có latency đuôi, throughput thực, timeout, error rate và tài nguyên không?
8. **Tái lập:** có raw result, đủ thông tin chạy lại và nhiều lượt so sánh không?
9. **Diễn giải:** những giới hạn, yếu tố nhiễu và sự khác nhau giữa các lần chạy có được công bố không?
10. **Tính đúng:** cả phiên bản đối chứng và phiên bản mới đều đáp ứng chức năng cần thiết chứ?

## 11. Câu hỏi ôn tập và bài thực hành

### Câu 1 — Tải không đại diện

Nhóm kiểm thử 500 req/s bằng cách gọi lặp lại một URL trả dữ liệu tĩnh đã có trong cache. Từ kết quả đó, có thể kết luận dịch vụ đặt hàng chịu được 500 đơn/giây không?

**Gợi ý:** Không. Đây là hai workload khác nhau về đường xử lý, ghi dữ liệu, phụ thuộc, tỷ lệ lỗi và trạng thái cache. Cần thử luồng đặt hàng tương ứng với mức tải mục tiêu và kiểm tra kết quả nghiệp vụ.

### Câu 2 — Đọc số liệu p99

Trong phép đo có `p99 = 900 ms` và `p50 = 80 ms`, điều này cho biết gì về trải nghiệm người dùng? Có thể tuyên bố không có request nào trên 900 ms không?

**Gợi ý:** Đa số request nhanh nhưng một phần đuôi chậm; không thể bảo đảm mọi request đều dưới p99.

### Câu 3 — So sánh hai phiên bản

Phiên bản A được đo với cache lạnh; phiên bản B được đo sau 30 phút truy cập cùng sản phẩm. B cho p95 thấp hơn 40%. Hãy nêu hai lý do không thể quy kết toàn bộ mức giảm đó cho thay đổi mã và đề xuất phép đo tốt hơn.

**Gợi ý:** Cache và trạng thái warm-up không tương đương; cần reset hoặc chuẩn hóa cache trước từng lượt, đồng thời đo cold/warm riêng và chạy lặp có đối chứng.

### Câu 4 — Tốc độ gửi và yêu cầu đồng thời

Một dịch vụ ở trạng thái ổn định hoàn tất trung bình 80 req/s với thời gian mỗi yêu cầu nằm trong hệ thống trung bình 0,25 giây. Hãy dùng định luật Little ước lượng số request đang nằm trong hệ thống.

**Gợi ý:** `L = 80 × 0,25 = 20` yêu cầu trung bình. Đây không phải số người dùng đang đăng nhập.

### Câu 5 — Thiết kế một benchmark lặp lại được

Hãy lập biên bản benchmark cho API tìm kiếm gồm commit, kích thước database, phân bố từ khóa, tải đến, thời gian warm-up và đo, kết quả p50/p95/p99, lỗi và phiên bản công cụ. Nếu có thể, đề xuất ít nhất ba lần đo độc lập và cách đánh giá biến thiên giữa chúng.

**Gợi ý:** Ghi rõ yếu tố nào được giữ cố định và yếu tố nào chủ động thay đổi; lưu script và kết quả từng lượt thay vì chỉ một giá trị cuối.

## 12. Tổng kết

**Tải đại diện** giúp trả lời câu hỏi về tình huống sử dụng thật, thay vì chỉ tốc độ của một trường hợp dễ. **Warm-up** giúp xác định trạng thái đang đo và tách chi phí khởi tạo khỏi trạng thái ổn định khi mục tiêu yêu cầu. **Điều kiện tái lập** cho phép so sánh công bằng, điều tra sai khác và xác minh kết luận. Kết hợp ba yếu tố với kiểm tra tính đúng, thống kê độ trễ đuôi, throughput thực, tỷ lệ lỗi và nhiều lượt đo sẽ tạo ra kết quả benchmark có giá trị để ra quyết định tối ưu hiệu năng và độ tin cậy.
