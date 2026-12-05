# Thiết kế workload đại diện cho kích thước và phân bố request

Một bài kiểm thử tải chỉ có giá trị khi lượng công việc mà nó tạo ra gần với cách ứng dụng được sử dụng thật. Gửi thật nhiều request giống hệt nhau có thể làm tăng số request mỗi giây nhưng vẫn bỏ sót những đường xử lý tiêu tốn CPU, heap, off-heap, thread, socket hoặc connection pool. Ngược lại, một tỷ lệ nhỏ request lớn có thể chi phối phần lớn bộ nhớ và thời gian xử lý dù chúng chiếm rất ít lưu lượng.

Thiết kế workload đại diện cần mô tả cả **request nào được gửi**, **request lớn đến đâu**, **các loại request xuất hiện với tỷ lệ nào**, và **chúng đến theo nhịp độ nào**. Các chiều này phải phản ánh dữ liệu, hành vi người dùng, quan hệ phụ thuộc và biến động tải của hệ thống. Mục tiêu là tạo ra tải có thể giải thích, lặp lại và dùng để xác minh ngân sách tài nguyên runtime.

## 1. Mục tiêu của workload đại diện

Trong kiểm thử tải, workload là mô hình công việc mà bộ sinh tải gửi tới hệ thống. Một workload tốt trả lời được các câu hỏi:

- Những loại thao tác nào xuất hiện trong hệ thống và tỷ lệ của từng loại?
- Request có kích thước nhỏ, trung bình, lớn và rất lớn với tần suất ra sao?
- Response thường có bao nhiêu byte, bao nhiêu bản ghi hoặc bao nhiêu phần tử?
- Các request được gửi tuần tự, đồng thời hay thành từng đợt?
- Người dùng thực hiện một request độc lập hay một chuỗi thao tác có trạng thái?
- Mỗi request kích hoạt bao nhiêu truy vấn, lời gọi dịch vụ, lần cấp phát đối tượng hoặc thao tác I/O?
- Cache, connection pool, thread pool và các dependency ở trạng thái nào khi tải bắt đầu?

Các câu hỏi này quan trọng với quản lý tài nguyên runtime vì kích thước và phân bố request ảnh hưởng đến nhiều tài nguyên cùng lúc:

| Đặc điểm workload | Tác động runtime thường gặp |
|---|---|
| Body request lớn | Bộ nhớ khi đọc, parse, validate và deserialize; băng thông mạng |
| Response lớn | Heap hoặc bộ đệm ghi, serialization, socket và thời gian giữ kết nối |
| Nhiều phần tử trong một request | Số object, vòng lặp xử lý, truy vấn và transaction |
| Request có truy vấn phức tạp | CPU, thời gian giữ connection và số lượng kết quả trung gian |
| Request fan-out tới nhiều dependency | Socket, thread, connection pool và bộ đệm |
| Request chậm hoặc streaming lâu | Số request đang hoạt động, connection và bộ nhớ giữ theo phiên |
| Request phân bố lệch vào một số khóa | Cache hot spot, lock contention và tải không đều trên database |

Kích thước payload không đại diện đầy đủ cho chi phí xử lý. Một request vài trăm byte có thể kích hoạt truy vấn lớn, join phức tạp hoặc fan-out tới nhiều dịch vụ. Một response vài megabyte có thể làm tăng áp lực bộ nhớ dù số request mỗi giây thấp. Vì vậy, cần mô tả đồng thời kích thước dữ liệu, loại nghiệp vụ và đường xử lý.

## 2. Xác định đơn vị và các chiều của workload

Không nên gộp mọi request vào một nhóm duy nhất. Hãy chia workload thành các lớp có hành vi xử lý tương đối đồng nhất.

Một lớp request có thể được định nghĩa bởi:

- Route hoặc operation: đọc danh sách, tìm kiếm, tạo bản ghi, cập nhật, upload, export.
- Loại nghiệp vụ: đọc, ghi, tính toán, xử lý nền hoặc streaming.
- Kích thước request: byte đầu vào, số trường, số phần tử hoặc số bản ghi.
- Kích thước response: byte đầu ra, số bản ghi và số phần tử.
- Đường dependency: database, cache, broker, dịch vụ bên ngoài hoặc tổ hợp của chúng.
- Trạng thái dữ liệu: cache hit/miss, khóa nóng/lạnh, bản ghi mới/cũ.
- Đặc tính phiên: request độc lập hay một bước trong chuỗi thao tác.

Một workload nên ghi nhận ít nhất các nhóm thông tin sau:

| Nhóm | Trường cần mô tả | Ví dụ |
|---|---|---|
| Request | Method, route, operation | GET /items, POST /orders |
| Kích thước đầu vào | Byte, số trường, số phần tử | 2 KB, 20 dòng |
| Kích thước đầu ra | Byte, số bản ghi, dạng streaming | 80 KB, 50 bản ghi |
| Tỷ lệ xuất hiện | Tỷ trọng request trong tổng lưu lượng | 55% đọc danh sách |
| Tốc độ đến | Request/giây và phân bố theo thời gian | 120 request/giây |
| Đồng thời | Số request hoặc phiên đang hoạt động | 80 request đang xử lý |
| Dependency | Truy vấn, kết nối, lời gọi downstream | 2 query và 1 cache lookup |
| Trạng thái | Cache, dữ liệu, transaction | 90% cache hit |
| Hành vi phiên | Thứ tự thao tác và think time | Mở trang, tìm kiếm, xem chi tiết |

### 2.1. Đo nhiều loại kích thước

Với mỗi lớp request, nên xem xét các đại lượng sau:

- **Request bytes**: số byte body nhận được; nếu phù hợp, ghi riêng header và body.
- **Response bytes**: số byte gửi về client.
- **Record count**: số bản ghi được đọc, tạo, cập nhật hoặc xóa.
- **Collection size**: số phần tử trong mảng hoặc danh sách lồng nhau.
- **Query result size**: số hàng và kích thước dữ liệu database trả về.
- **Fan-out count**: số dependency hoặc tác vụ con được kích hoạt.
- **Processing shape**: parse JSON, giải nén, chuyển đổi ảnh, tính toán hoặc mã hóa.
- **Connection holding time**: thời gian giữ socket, connection database hoặc worker thread.

Một request nhỏ nhưng truy vấn 10.000 bản ghi cần được phân loại khác với request nhỏ chỉ đọc một bản ghi. Tương tự, upload 10 MB được xử lý streaming có thể có đặc tính bộ nhớ khác upload 10 MB được đọc toàn bộ vào heap.

### 2.2. Chọn lớp theo hành vi, không chỉ theo URL

Hai request cùng route có thể có chi phí rất khác nhau do query parameter, kích thước trang, quyền truy cập hoặc dữ liệu mục tiêu. Hãy tách lớp khi khác biệt đó làm thay đổi đáng kể tài nguyên sử dụng.

Ví dụ, GET /reports có thể có ba lớp: báo cáo ngắn theo ngày, báo cáo nhiều tháng và export toàn bộ dữ liệu. Nếu chỉ thống kê route, lớp export hiếm gặp có thể bị chìm trong nhóm đọc thông thường.

Ngược lại, không cần tạo một lớp riêng cho mọi biến thể nhỏ. Chỉ tách khi có khác biệt có ý nghĩa về tần suất, kích thước, đường xử lý hoặc mức tiêu thụ tài nguyên. Giữ số lớp vừa đủ để mô hình dễ hiểu và dễ duy trì.

## 3. Thu thập bằng chứng từ hệ thống thực tế

Workload đại diện nên bắt đầu từ dữ liệu vận hành hoặc yêu cầu nghiệp vụ đã được xác nhận. Tránh chọn tỷ lệ request chỉ dựa trên suy đoán của người viết kịch bản.

### 3.1. Chọn cửa sổ quan sát

Thu thập dữ liệu trong khoảng thời gian có thể bao phủ các mẫu sử dụng quan trọng:

- Giờ làm việc và ngoài giờ nếu hành vi khác nhau.
- Ngày thường và ngày có chu kỳ nghiệp vụ đặc biệt.
- Khoảng cao điểm, giờ chuyển ca hoặc thời điểm chạy batch.
- Sự kiện tạo ra tải lớn như import, tổng hợp hoặc chốt dữ liệu.

Một cửa sổ quá ngắn có thể bỏ sót request hiếm nhưng tốn tài nguyên. Một cửa sổ dài hơn giúp thấy biến động theo thời gian, nhưng cần phân nhóm theo giờ, ngày hoặc sự kiện để không làm mờ các đỉnh tải.

### 3.2. Dùng số liệu đã tổng hợp

Nguồn dữ liệu có thể gồm access log, application metric, tracing, thống kê gateway, database metric và telemetry của JVM/container. Ưu tiên dữ liệu đã tổng hợp theo route hoặc lớp nghiệp vụ.

Nên thu thập:

- Số request theo route, operation và khoảng thời gian.
- Histogram kích thước body và response.
- Phân bố số bản ghi, page size và số phần tử.
- Thời gian xử lý và thời gian chờ dependency.
- Tỷ lệ lỗi, timeout và retry.
- Số request đồng thời và độ dài hàng đợi.
- Cache hit/miss và mức sử dụng connection pool.
- Tỷ lệ request có upload, download hoặc streaming.

Khi dùng log hoặc trace, loại bỏ token, mật khẩu, dữ liệu cá nhân và nội dung nghiệp vụ nhạy cảm. Không cần sao chép payload thật vào môi trường kiểm thử để mô phỏng kích thước. Có thể tạo dữ liệu tổng hợp theo schema và phân bố đã đo.

### 3.3. Dùng percentile và histogram thay cho một giá trị trung bình

Giá trị trung bình che khuất đuôi phân bố. Giả sử phần lớn request có body dưới 2 KB nhưng một nhóm nhỏ có body vài megabyte. Trung bình có thể không cho thấy bộ nhớ đỉnh mà hệ thống phải chịu khi nhiều request lớn trùng nhau.

Với kích thước request và response, nên xem:

- p50: kích thước ở giữa phân bố.
- p90 và p95: vùng request lớn hơn phần lớn lưu lượng.
- p99: đuôi lớn, thường quan trọng với bộ nhớ và thời gian xử lý.
- Maximum: giá trị cực đại đã quan sát, cần xác minh có phải dữ liệu hợp lệ hay bất thường.
- Histogram theo bucket: số lượng và tỷ lệ request trong từng khoảng kích thước.

Percentile nên được tính theo từng lớp request. p99 của toàn hệ thống có thể không thể hiện đúng nhóm upload hoặc export nếu nhóm đó rất hiếm.

Histogram cũng giúp tái tạo tần suất. Nếu p99 là 4 MB, điều đó không có nghĩa 1% mọi request nên được đặt cố định ở 4 MB; cần xem các bucket thực tế để mô phỏng đúng đuôi phân bố.

### 3.4. Giữ mối tương quan giữa các thuộc tính

Các thuộc tính của request thường có quan hệ với nhau. Ví dụ:

- Batch lớn thường có nhiều bản ghi và response xác nhận lớn hơn.
- Trang kết quả lớn thường tạo nhiều hàng database hơn.
- Request tìm kiếm phức tạp có thể kích hoạt nhiều lời gọi downstream.
- Người dùng export thường có phiên dài và ít request hơn.
- Request có cache miss có thể truy vấn database nhiều hơn request cache hit.

Không nên lấy kích thước body, số bản ghi, số lời gọi dependency và response size từ các phân bố độc lập nếu trong thực tế chúng có tương quan. Cách lấy mẫu đó tạo ra những tổ hợp không tồn tại hoặc làm sai tỷ lệ request tốn tài nguyên.

Hãy lấy mẫu theo lớp hoặc theo bản ghi tổng hợp có các thuộc tính liên quan đi cùng nhau. Khi cần tạo dữ liệu ngẫu nhiên, xác định rõ điều kiện và phân bố có điều kiện, chẳng hạn kích thước response theo operation và page size.

## 4. Xây dựng ma trận request mix

Ma trận workload là bản mô tả định lượng cho các lớp request. Tỷ trọng của tất cả lớp trong cùng một nhóm tải phải cộng lại thành 100%.

Ví dụ minh họa cho một API quản lý dữ liệu:

| Lớp request | Tỷ trọng | Request đầu vào | Response đầu ra | Đặc tính xử lý |
|---|---:|---:|---:|---|
| Đọc danh sách nhỏ | 55% | 0,2–1 KB | 2–20 KB | Đọc 20 bản ghi, thường có cache |
| Tìm kiếm/phân trang | 25% | 0,5–4 KB | 20–200 KB | Đọc 50–100 bản ghi, lọc và sắp xếp |
| Tạo/cập nhật đơn | 12% | 1–8 KB | 1–4 KB | Validate và ghi 1–5 bản ghi |
| Ghi theo lô | 5% | 32–256 KB | 4–32 KB | Xử lý 100–1.000 phần tử |
| Export | 3% | 1–8 KB | 0,5–5 MB | Truy vấn lớn, streaming hoặc tạo tệp |

Các tỷ lệ và kích thước trong bảng chỉ là ví dụ để minh họa cách ghi workload. Khi áp dụng, thay bằng số liệu đã quan sát hoặc giả định nghiệp vụ được xác nhận.

Không được suy ra mức tiêu thụ tài nguyên trực tiếp từ tỷ trọng request. Trong ví dụ này, export chỉ chiếm 3% request nhưng có thể chiếm phần lớn băng thông, thời gian CPU hoặc bộ nhớ tạm. Batch chỉ chiếm 5% nhưng có thể tạo nhiều object và transaction hơn nhóm đọc nhỏ.

### 4.1. Phân biệt tỷ trọng request và tỷ trọng tài nguyên

Cần theo dõi ít nhất hai góc nhìn:

- **Request share**: mỗi lớp chiếm bao nhiêu phần trăm tổng số request.
- **Resource contribution**: mỗi lớp đóng góp bao nhiêu CPU time, allocation bytes, response bytes, thời gian giữ connection hoặc số lần gọi dependency.

Ví dụ, một lớp chiếm 10% request nhưng tiêu thụ 40% CPU có thể là ứng viên cần tối ưu hoặc giới hạn tải riêng. Một lớp chiếm ít request nhưng giữ connection lâu có thể làm cạn pool khi tải đồng thời tăng.

Không dùng request share để kết luận ngân sách CPU hoặc bộ nhớ của từng lớp. Hãy đo mức tiêu thụ theo lớp trong kiểm thử có gắn nhãn và kiểm tra trên môi trường gần với triển khai.

### 4.2. Phân bố kích thước bên trong từng lớp

Một lớp request vẫn có thể chứa nhiều kích thước. Ví dụ lớp ghi theo lô có thể có phân bố:

| Kích thước body | Tỷ lệ trong lớp ghi theo lô |
|---|---:|
| 32–64 KB | 60% |
| Trên 64–128 KB | 30% |
| Trên 128–256 KB | 10% |

Tỷ lệ trong bảng là tỷ lệ có điều kiện bên trong lớp ghi theo lô, không phải tỷ lệ trên tổng lưu lượng. Nếu lớp ghi theo lô chiếm 5% tổng request, nhóm body 128–256 KB chiếm 0,5% tổng request.

Cách ghi này giúp mô tả được cả tỷ trọng lớp nghiệp vụ lẫn đuôi kích thước. Có thể áp dụng tương tự cho page size, số bản ghi, response size và thời gian streaming.

## 5. Mô hình hóa nhịp độ request và mức đồng thời

Kích thước request mô tả lượng công việc của một thao tác. Nhịp độ request mô tả lượng công việc đến trong một khoảng thời gian. Cần cả hai để tạo ra áp lực tài nguyên đúng với tình huống thực tế.

### 5.1. Tốc độ đến và số request đang hoạt động

Phân biệt:

- **Arrival rate**: số request bắt đầu trong một đơn vị thời gian, ví dụ request/giây.
- **Concurrency**: số request đang được xử lý hoặc đang giữ tài nguyên tại cùng thời điểm.
- **Throughput**: số request hoàn tất trong một đơn vị thời gian.
- **Latency**: thời gian từ lúc request bắt đầu đến khi hoàn tất.

Trong trạng thái ổn định, định luật Little cho quan hệ trung bình:

\[
L = \lambda W
\]

Trong đó:

- \(L\) là số request trung bình đang ở trong hệ thống.
- \(\lambda\) là tốc độ request đến, tính theo request/giây.
- \(W\) là thời gian lưu lại trung bình, tính theo giây.

Ví dụ, nếu có 100 request/giây và thời gian xử lý trung bình là 0,25 giây, số request đang hoạt động trung bình xấp xỉ 25. Nếu thời gian xử lý tăng lên 2 giây mà tốc độ đến vẫn giữ nguyên, số request đang hoạt động có thể tăng lên khoảng 200. Điều này làm tăng số object đang sống, socket đang dùng và nhu cầu thread hoặc connection.

Đây là quan hệ trung bình trong điều kiện phù hợp, không phải công thức thay thế cho đo đạc ở tải biến động hoặc hệ thống chưa ổn định.

### 5.2. Chọn mô hình open workload hoặc closed workload

| Mô hình | Cách sinh tải | Phù hợp khi |
|---|---|---|
| Open model | Request bắt đầu theo tốc độ đến định trước, ít phụ thuộc thời gian phản hồi | Muốn mô phỏng lưu lượng đến từ gateway, client hoặc hệ thống khác |
| Closed model | Một số user/worker lặp thao tác; mỗi vòng thường chờ phản hồi rồi mới tiếp tục | Muốn mô phỏng số phiên người dùng đồng thời và hành vi có think time |

Với open model, khi server chậm, bộ sinh tải vẫn cố duy trì tốc độ đến đã đặt. Số request đang chờ và concurrency sẽ tăng, thể hiện rõ áp lực lên hàng đợi và tài nguyên.

Với closed model, khi server chậm, mỗi user mất nhiều thời gian chờ phản hồi nên tốc độ tạo request mới thường giảm. Mô hình này phù hợp với phiên người dùng thực nhưng có thể không thể hiện đúng một luồng request đến độc lập từ hệ thống bên ngoài.

Chọn mô hình dựa trên nguồn tải thật. Một hệ thống API nhận event từ broker có thể cần open model. Một ứng dụng web tương tác theo phiên có thể cần closed model hoặc mô hình kết hợp. Không dùng một mô hình duy nhất cho mọi luồng nếu hành vi thực tế khác nhau.

### 5.3. Mô phỏng burst và chu kỳ

Lưu lượng thật hiếm khi hoàn toàn đều. Workload có thể có:

- Tăng tải theo giờ cao điểm.
- Burst khi nhiều client cùng gửi sau một sự kiện.
- Chu kỳ batch theo phút hoặc theo giờ.
- Đợt retry đồng loạt khi dependency phục hồi.
- Một số phiên dài xen kẽ nhiều request ngắn.

Hãy ghi nhận độ dài burst, khoảng cách giữa các burst và thời gian phục hồi về mức nền. Một bài test chỉ dùng tốc độ cố định có thể không bộc lộ hàng đợi, pool exhaustion hoặc GC pressure xuất hiện khi tải tăng nhanh.

### 5.4. Phân biệt ramp-up, steady state và peak

Một kịch bản có thể gồm:

1. Ramp-up để tăng dần tốc độ đến.
2. Warm-up để JVM, JIT và cache đạt trạng thái cần kiểm thử.
3. Steady state để đo hiệu năng ở tải mục tiêu.
4. Peak hoặc burst để kiểm tra đỉnh lưu lượng.
5. Ramp-down để quan sát khả năng giải phóng tài nguyên và độ dài hàng đợi.

Không tính thời gian warm-up vào kết quả steady state nếu mục tiêu là đo trạng thái ổn định. Tuy nhiên, nếu mục tiêu là đo thời gian khởi động hoặc cold cache, phải giữ lại giai đoạn đó như một kịch bản riêng.

## 6. Mô phỏng hành trình người dùng và chuỗi thao tác

Nếu các request liên quan đến nhau, chỉ lấy mẫu từng request độc lập có thể làm sai workload.

Ví dụ một phiên có thể gồm:

1. Mở trang tổng quan.
2. Tìm kiếm theo bộ lọc.
3. Mở chi tiết một bản ghi.
4. Cập nhật một trường.
5. Tải báo cáo.

Mỗi bước có xác suất xuất hiện và think time riêng. Một người dùng có thể tìm kiếm nhiều lần trước khi mở chi tiết; chỉ một phần phiên phát sinh cập nhật hoặc export.

Với workload theo phiên, mô tả:

- Tỷ lệ phiên theo loại người dùng hoặc hành vi.
- Số bước trung bình và phân bố số bước.
- Xác suất chuyển từ bước này sang bước tiếp theo.
- Think time giữa các bước.
- Tỷ lệ phiên kết thúc sớm hoặc bỏ dở.
- Số phiên đồng thời và số request đồng thời trong mỗi phiên.

Không chèn think time tùy ý vào mọi request. Think time thuộc hành vi người dùng; service time thuộc thời gian ứng dụng xử lý. Phân biệt hai loại này để tính đúng arrival rate và concurrency phía server.

Với thao tác bất đồng bộ, mô hình cần bao gồm thời gian chờ kết quả, polling hoặc nhận callback nếu các bước đó tạo tải đáng kể. Nếu request ban đầu chỉ tạo job rồi trả về nhanh, đo riêng tải của worker nền và số job chờ.

## 7. Chuẩn bị dữ liệu kiểm thử đại diện

Kích thước payload giống nhau vẫn có thể tạo ra chi phí khác nhau nếu dữ liệu có độ phân bố hoặc cấu trúc khác nhau.

Bộ dữ liệu kiểm thử nên xem xét:

- Tổng số bản ghi và số lượng bản ghi theo phân vùng.
- Cardinality của khóa và trường lọc.
- Tỷ lệ khóa nóng so với khóa ít được truy cập.
- Tỷ lệ bản ghi mới, cũ, đã xóa mềm hoặc có quan hệ nhiều cấp.
- Kích thước trường văn bản, JSON, blob và dữ liệu nhị phân.
- Phân bố giá trị null, chuỗi dài, danh sách rỗng và danh sách lớn.
- Mức độ trùng lặp và xung đột khi ghi.
- Kích thước dữ liệu lớn hơn cache nếu kịch bản cần mô phỏng cache miss.

Một tập dữ liệu quá nhỏ có thể nằm hoàn toàn trong cache và che giấu chi phí đọc database. Một tập dữ liệu có khóa phân bố đều trong khi production có hot key có thể bỏ sót contention. Ngược lại, tạo dữ liệu ngẫu nhiên không kiểm soát có thể làm mất tính nhất quán nghiệp vụ và khiến truy vấn không giống thực tế.

### 7.1. Kiểm soát trạng thái cache

Xác định rõ bài test cần trạng thái nào:

- **Warm cache**: cache đã được nạp trước hoặc đã trải qua giai đoạn warm-up.
- **Cold cache**: cache rỗng hoặc chưa có các khóa thường dùng.
- **Mixed cache**: tỷ lệ hit/miss gần với vận hành thực tế.
- **Cache churn**: dữ liệu thay đổi liên tục khiến cache phải thay thế entry.

Không trộn kết quả warm cache và cold cache vào một số trung bình duy nhất nếu mục tiêu là xác minh ngân sách tài nguyên. Báo cáo riêng từng trạng thái vì cache miss có thể làm tăng truy vấn, connection và CPU.

### 7.2. Dữ liệu ghi phải phản ánh xung đột và vòng đời

Với request ghi, cần quyết định dữ liệu có được tạo mới mỗi lần hay tái sử dụng. Nếu mọi request cùng cập nhật một khóa, lock contention có thể cao hơn production. Nếu mỗi request dùng khóa mới, bài test có thể bỏ qua xung đột và làm phình dữ liệu nhanh.

Tạo dữ liệu theo quy tắc có thể tái lập, có khả năng reset hoặc phân vùng giữa các lần chạy. Đặt giới hạn dung lượng để test dài không làm cạn đĩa hoặc thay đổi hành vi database ngoài dự kiến.

## 8. Liên hệ workload với ngân sách tài nguyên runtime

Workload được thiết kế để kiểm tra hành vi của hệ thống dưới tải. Vì vậy, ngoài request rate và latency, cần quan sát các tài nguyên liên quan.

| Tài nguyên | Thuộc tính workload cần chú ý | Số liệu cần quan sát |
|---|---|---|
| CPU | Loại operation, kích thước dữ liệu, serialization, compression | CPU usage, CPU time theo request class |
| Heap | Object count, kích thước collection, parse và response buffering | Heap used, allocation rate, GC pause |
| Off-heap/native | Buffer mạng, direct buffer, compression và thư viện native | Direct memory, RSS, native memory |
| Thread | Request blocking, fan-out, tác vụ nền và thời gian chờ | Active thread, queue length, blocked/waiting |
| Socket/file descriptor | Số kết nối, streaming, retry và thời gian giữ kết nối | Open FD, active socket, connection state |
| Connection pool | Query count, transaction time, concurrency và timeout | Active/idle/pending, acquire latency |
| Network | Request/response bytes, burst và streaming | Bytes/s, packet rate, retransmission |
| Buffer/cache | Working set, hit/miss, churn và kích thước entry | Cache size, eviction, hit ratio |

Nếu mục tiêu là xác minh ngân sách CPU, workload phải giữ đúng loại xử lý và tỷ lệ request có chi phí CPU cao. Nếu mục tiêu là heap, phải giữ phân bố kích thước và số object đang tồn tại đồng thời. Nếu mục tiêu là connection pool, cần mô phỏng thời gian giữ connection và concurrency, không chỉ số request gửi vào.

Không nên kết luận hệ thống đạt ngân sách chỉ từ CPU trung bình hoặc heap sau GC. Ghi nhận đỉnh, percentile, allocation rate, GC behavior và số request đang hoạt động để thấy áp lực tài nguyên trong các khoảng burst.

## 9. Ví dụ cấu hình workload bằng k6

Ví dụ dưới đây minh họa một open workload với tốc độ đến cố định và request mix có trọng số. Các endpoint, tỷ lệ và kích thước chỉ là dữ liệu mẫu. Hãy thay bằng route, schema và phân bố đã xác nhận của hệ thống.

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

const baseUrl = __ENV.BASE_URL;

export const options = {
  scenarios: {
    representative: {
      executor: 'constant-arrival-rate',
      rate: 120,
      timeUnit: '1s',
      duration: '10m',
      preAllocatedVUs: 80,
      maxVUs: 400,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    // Thay các ngưỡng minh họa bằng SLO của hệ thống.
    http_req_duration: ['p(95)<500', 'p(99)<1500'],
  },
};

const profiles = [
  {
    weight: 55,
    name: 'read-small',
    method: 'GET',
    path: '/api/items?limit=20',
  },
  {
    weight: 25,
    name: 'search-page',
    method: 'GET',
    path: '/api/items/search?page=1&pageSize=100',
  },
  {
    weight: 12,
    name: 'write-small',
    method: 'POST',
    path: '/api/items',
    payloadBuckets: [
      { bytes: 512, weight: 70 },
      { bytes: 2048, weight: 25 },
      { bytes: 8192, weight: 5 },
    ],
  },
  {
    weight: 5,
    name: 'write-batch',
    method: 'POST',
    path: '/api/items/batch',
    payloadBuckets: [
      { bytes: 32768, weight: 60 },
      { bytes: 131072, weight: 30 },
      { bytes: 262144, weight: 10 },
    ],
  },
  {
    weight: 3,
    name: 'export',
    method: 'GET',
    path: '/api/reports/export',
  },
];

function weightedChoice(items) {
  const totalWeight = items.reduce((sum, item) => sum + item.weight, 0);
  let value = Math.random() * totalWeight;

  for (const item of items) {
    value -= item.weight;
    if (value < 0) {
      return item;
    }
  }

  return items[items.length - 1];
}

// Tạo body ASCII có kích thước gần đúng mục tiêu.
// Cần thay schema này bằng payload hợp lệ của endpoint thật.
function bodyOfSize(targetBytes) {
  const prefix = '{"value":"';
  const suffix = '"}';
  const fillLength = Math.max(
    0,
    targetBytes - prefix.length - suffix.length
  );

  return prefix + 'x'.repeat(fillLength) + suffix;
}

export default function () {
  const profile = weightedChoice(profiles);
  const tags = { workload: profile.name };
  let response;

  if (profile.method === 'GET') {
    response = http.get(baseUrl + profile.path, { tags });
  } else {
    const sizeBucket = weightedChoice(profile.payloadBuckets);
    const body = bodyOfSize(sizeBucket.bytes);

    response = http.post(
      baseUrl + profile.path,
      body,
      {
        headers: { 'Content-Type': 'application/json' },
        tags,
      }
    );
  }

  check(response, {
    'response status is successful': (r) =>
      r.status >= 200 && r.status < 400,
  });
}
~~~

Trong ví dụ:

- Trọng số của năm lớp cộng lại bằng 100%.
- Request ghi có phân bố kích thước riêng bên trong từng lớp.
- Kịch bản constant-arrival-rate cố gắng bắt đầu 120 iteration mỗi giây, mỗi iteration tạo một request.
- Nhãn workload có số lượng giá trị hữu hạn để phân tích kết quả theo lớp.
- Ngưỡng latency chỉ minh họa cách khai báo; phải thay bằng SLO thực tế.

Hàm tạo body dùng ký tự ASCII để kích thước chuỗi dễ ước lượng. Với payload UTF-8, JSON lồng nhau, trường nhị phân hoặc multipart, cần đo số byte thực tế sau khi serialize. Payload trong ví dụ cũng phải được thay bằng schema hợp lệ của endpoint, đặc biệt với API ghi theo lô.

Kịch bản weighted request độc lập mô phỏng request mix thống kê. Nó không bảo đảm thứ tự thao tác trong một phiên. Nếu ứng dụng phụ thuộc vào hành trình người dùng, hãy viết kịch bản theo phiên và mô phỏng xác suất chuyển bước, think time và trạng thái dữ liệu.

Với constant-arrival-rate, theo dõi dropped iterations. Nếu bộ sinh tải không tạo đủ iteration do thiếu VU hoặc chính máy phát tải bị quá tải, tải thực tế thấp hơn cấu hình và kết quả không thể dùng để kết luận hệ thống đích đạt ngân sách.

## 10. Xác minh workload có đại diện hay không

Trước khi dùng kết quả để xác minh ngân sách tài nguyên, hãy kiểm tra mô hình và tải thực tế.

### 10.1. Kiểm tra phân bố

So sánh workload dự kiến với workload đã sinh:

- Tỷ trọng request theo lớp.
- Histogram request bytes và response bytes.
- Phân bố page size, record count và batch size.
- Tỷ lệ cache hit/miss và trạng thái dữ liệu.
- Tỷ lệ request có fan-out hoặc truy vấn lớn.
- Tỷ lệ request thành công, lỗi và retry.

Đừng chỉ kiểm tra tổng số request. Một bài test có đúng 120 request/giây nhưng thiếu toàn bộ batch và export vẫn không đại diện nếu các lớp đó tồn tại trong vận hành.

### 10.2. Kiểm tra tốc độ đến và tải thực tế

Ghi lại:

- Configured arrival rate.
- Achieved request start rate.
- Completed throughput.
- Dropped iterations hoặc request không được phát.
- Concurrency theo thời gian.
- Latency p50/p95/p99.
- Error rate và timeout.

Nếu achieved rate thấp hơn mục tiêu, cần xác định nguyên nhân nằm ở generator, mạng giữa generator và hệ thống, hay chính hệ thống đích. Không tăng ngưỡng tải một cách máy móc khi generator chưa đủ năng lực.

### 10.3. Kiểm tra tải của generator

Máy phát tải cũng có CPU, bộ nhớ, socket và network limit. Khi generator bị bão hòa, nó có thể trở thành nút thắt và làm số đo của server sai lệch.

Theo dõi CPU, memory, network, số VU, dropped iteration và giới hạn file descriptor của generator. Với tải lớn, phân phối generator trên nhiều máy hoặc tăng tài nguyên phát tải. Xác nhận generator còn đủ headroom để duy trì tốc độ đã cấu hình.

### 10.4. Gắn nhãn để phân tích theo lớp

Dùng nhãn có cardinality thấp như operation, workload class hoặc size bucket. Nhờ đó có thể so sánh latency, error rate và resource consumption giữa các lớp.

Không đưa user ID, request ID, email hoặc giá trị tùy ý vào nhãn metric. Những giá trị này làm tăng cardinality và có thể khiến chính hệ thống quan sát chịu áp lực không cần thiết. Dùng trace hoặc log có kiểm soát để điều tra một request cụ thể.

## 11. Bộ kịch bản kiểm thử từ workload cơ sở

Sau khi có workload đại diện, có thể dùng cùng mô hình để xây dựng các kịch bản khác nhau:

| Kịch bản | Cách chạy | Câu hỏi cần trả lời |
|---|---|---|
| Baseline | Tải thấp, phân bố request chuẩn | Hệ thống có trạng thái nền ổn định không? |
| Nominal | Tốc độ và mix điển hình | Ngân sách có đạt trong điều kiện thường gặp không? |
| Peak | Tốc độ cao theo đỉnh quan sát | Pool, thread và heap có đủ headroom không? |
| Burst | Tăng nhanh trong thời gian ngắn | Hàng đợi, timeout và khả năng phục hồi hoạt động ra sao? |
| Stress | Tăng vượt mức mục tiêu có kiểm soát | Điểm bão hòa và kiểu suy giảm là gì? |
| Soak | Giữ tải ổn định trong thời gian dài | Có dấu hiệu leak, cache growth hoặc suy giảm dần không? |
| Recovery | Giảm tải sau peak/burst | Tài nguyên và hàng đợi có trở về mức nền không? |

Giữ request mix và phân bố kích thước cố định khi muốn so sánh riêng tác động của tốc độ đến. Khi muốn kiểm tra một lớp request cụ thể, thay đổi mix có chủ đích và ghi rõ thay đổi đó trong báo cáo.

Không trộn nhiều thay đổi cùng lúc nếu mục tiêu là xác định nguyên nhân. Ví dụ, tăng đồng thời arrival rate, batch size và tỷ lệ export khiến khó biết yếu tố nào làm heap hoặc connection pool vượt ngân sách.

## 12. Các sai lầm thường gặp

- **Chỉ gửi một loại request:** bỏ sót các đường xử lý có kích thước, dependency và chi phí tài nguyên khác nhau.
- **Dùng kích thước trung bình:** không thể hiện đuôi phân bố và các request rất lớn.
- **Dùng payload lớn cho mọi request:** làm sai tỷ trọng thực tế và có thể tạo ra một workload quá nặng nhưng không đại diện.
- **Chỉ mô phỏng request bytes:** bỏ qua response size, số bản ghi, fan-out và thời gian giữ connection.
- **Lấy mẫu thuộc tính độc lập:** tạo ra tổ hợp kích thước và hành vi không giống thực tế.
- **Chỉ dùng closed model cho nguồn tải open:** tốc độ request có thể giảm khi server chậm, che khuất hàng đợi và áp lực thực.
- **Bỏ qua think time hoặc phiên:** tạo ra chuỗi request dày hơn hoặc khác hẳn hành vi người dùng.
- **Dùng dữ liệu quá nhỏ:** cache và database có hành vi dễ hơn production.
- **Dùng một khóa cho mọi thao tác ghi:** tạo contention giả tạo và làm sai kết quả.
- **Không kiểm tra generator:** kết luận sai vì máy phát tải không tạo đủ lưu lượng.
- **Dùng nhãn metric có cardinality cao:** gây áp lực cho hệ thống quan sát và làm khó phân tích.
- **Chỉ nhìn throughput tổng:** bỏ sót lớp request chậm, lỗi hoặc tiêu thụ tài nguyên bất thường.

## 13. Quy trình thiết kế workload có thể lặp lại

Khi tạo hoặc cập nhật workload, thực hiện theo trình tự:

1. Xác định mục tiêu kiểm thử và ngân sách tài nguyên cần xác minh.
2. Liệt kê các operation và hành trình người dùng có ý nghĩa.
3. Chọn cửa sổ dữ liệu đại diện, gồm giờ thường và giờ cao điểm.
4. Tổng hợp request mix, histogram kích thước và percentile theo từng lớp.
5. Ghi nhận response size, record count, fan-out và thời gian giữ tài nguyên.
6. Giữ các tương quan quan trọng giữa kích thước, loại operation và đường dependency.
7. Xây dựng bộ dữ liệu kiểm thử với cardinality, hot key và cache state phù hợp.
8. Chọn open model, closed model hoặc kịch bản phiên theo nguồn tải thực tế.
9. Định nghĩa ramp-up, steady state, peak, burst và thời lượng soak nếu cần.
10. Kiểm tra generator có thể tạo đủ tải và theo dõi achieved rate.
11. So sánh phân bố request đã sinh với mô hình dự kiến.
12. Lưu phiên bản workload, dữ liệu cấu hình, seed ngẫu nhiên, thời gian chạy và môi trường để có thể tái lập.

Một workload tốt không chỉ tạo ra đúng số request mỗi giây. Nó tái hiện được tỷ lệ thao tác, đuôi kích thước, nhịp độ, dữ liệu và trạng thái dependency có ảnh hưởng đến tài nguyên runtime. Khi mô hình này được ghi rõ và kiểm tra sau mỗi lần chạy, kết quả load test có thể được dùng để giải thích vì sao CPU, heap, thread, socket hoặc connection pool tăng, đồng thời giúp xác minh ngân sách trong những điều kiện vận hành có ý nghĩa.

