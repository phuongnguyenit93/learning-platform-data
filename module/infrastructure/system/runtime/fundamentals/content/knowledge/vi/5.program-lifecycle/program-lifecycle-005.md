# Giai đoạn làm nóng và chuyển sang trạng thái hoạt động ổn định

Một chương trình vừa khởi chạy có thể xử lý công việc khác với chính chương trình ấy sau khi chạy một thời gian. Lần đầu gọi một chức năng có thể phải nạp thư viện, tạo kết nối, đọc dữ liệu, giải mã tài nguyên hoặc xây dựng bộ đệm. Những lần sau có thể nhanh hơn vì một phần công việc đã được hoàn thành và các tài nguyên có thể được tái sử dụng. Một số runtime còn quan sát hành vi đang chạy để tối ưu mã thực thi.

Khoảng thời gian hệ thống tích lũy trạng thái và thực hiện những chuẩn bị như vậy thường được gọi là **giai đoạn làm nóng (warm-up)**. Khi chi phí khởi đầu không còn chi phối rõ rệt, các thành phần đã đạt mức hoạt động thường lệ, và các chỉ số biến động trong một phạm vi có thể dự đoán dưới điều kiện quan sát đã xác định, ta có thể nói hệ thống bước vào **trạng thái hoạt động ổn định (steady state)**.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Ở đây, runtime là runtime của **chương trình và phần mềm nói chung**, không thuộc một language cụ thể. Warm-up có thể xuất hiện ở ứng dụng native, máy ảo thực thi bytecode, trình duyệt, dịch vụ mạng, công cụ dòng lệnh, ứng dụng desktop, game và nhiều môi trường khác. Một chương trình không có JIT vẫn có thể cần warm-up; một chương trình có JIT cũng chưa chắc có giai đoạn warm-up nhìn thấy được.

## 1. Đặt warm-up vào vòng đời chương trình

Một mô hình khái quát cho chương trình có thời gian sống đủ dài:

~~~mermaid
flowchart LR
    A["Chưa chạy<br/>artifact và cấu hình"] --> B["Khởi tạo<br/>tạo tiến trình, nạp mã, runtime"]
    B --> C["Sẵn sàng nhận công việc<br/>readiness theo điều kiện của hệ thống"]
    C --> D["Làm nóng<br/>nạp lười, cache, kết nối, tối ưu"]
    D --> E["Vận hành tương đối ổn định<br/>dưới tải và môi trường xác định"]
    E --> F["Có thay đổi tải/cấu hình/tài nguyên"]
    F --> D
    E --> G["Dừng / thay thế<br/>drain và giải phóng"]
    D --> G
~~~

Đây là **sơ đồ tư duy**, không phải một chuỗi trạng thái bắt buộc của mọi hệ thống. Có chương trình thực hiện warm-up trước khi nhận yêu cầu; có chương trình vừa phục vụ vừa làm nóng; có chương trình rất ngắn kết thúc trước khi đạt trạng thái ổn định; có hệ thống thay đổi tải liên tục nên không hình thành một đoạn ổn định đủ dài.

Cần tách bốn mốc:

| Mốc | Ý nghĩa | Điều chưa thể kết luận |
| --- | --- | --- |
| **Process started** | Tiến trình hoặc môi trường chạy đã xuất hiện. | Ứng dụng đã khởi tạo xong hoặc có thể phục vụ. |
| **Initialized** | Các thành phần khởi tạo bắt buộc đã hoàn thành theo thiết kế. | Tất cả cache, kết nối, mã được tối ưu đều đã “nóng”. |
| **Ready** | Kiểm tra sẵn sàng cho thấy instance hiện có thể nhận công việc theo hợp đồng dịch vụ. | Độ trễ đã đạt mức ổn định tối ưu; mọi đường xử lý đều đã được dùng. |
| **Warm / steady under a workload** | Các hiệu ứng khởi đầu đã giảm và số đo trên workload xác định không còn xu hướng chuyển tiếp đáng kể. | Hệ thống sẽ ổn định trước mọi tải, không có lỗi, hoặc luôn đạt mục tiêu hiệu năng. |

**Readiness là một điều kiện chức năng hoặc vận hành; steady state là nhận định theo thời gian dựa trên quan sát.** Chúng có thể xảy ra gần nhau nhưng không đồng nghĩa. Một instance có thể sẵn sàng và vẫn còn chậm ở các request đầu; một instance có thể đạt các chỉ số đều đặn nhưng đều đặn ở mức *quá chậm* hoặc có tỷ lệ lỗi cao.

## 2. Warm-up là quá trình gì?

Giai đoạn làm nóng gồm các hoạt động **xảy ra lần đầu, xảy ra sau khi trạng thái bị mất, hoặc thay đổi theo lịch sử thực thi**, khiến hành vi tại thời điểm ban đầu khác hành vi sau đó.

Một số nguồn warm-up thường gặp:

1. **Nạp và liên kết theo nhu cầu (lazy loading):** thư viện, lớp, module, plugin, tài nguyên giao diện hoặc bộ mã hóa chỉ được tải khi lần đầu cần đến.
2. **Khởi tạo một lần:** tạo bảng tra cứu, phân tích cấu hình, tạo bộ giải mã, khởi tạo bộ nhớ hoặc các đối tượng dùng chung.
3. **Bộ nhớ đệm (cache):** dữ liệu, trang bộ nhớ, kết quả tính toán, metadata hoặc nội dung file được đưa vào cache; những lần sau có thể tránh công việc lặp.
4. **Kết nối và tài nguyên tái sử dụng:** phân giải tên miền, thiết lập kết nối, bắt tay bảo mật, tạo session, xây connection pool.
5. **Tối ưu thực thi động nếu runtime có hỗ trợ:** đếm tần suất, profile đường thực thi, tạo mã JIT hoặc chuyển sang tầng mã được tối ưu hơn.
6. **Hệ điều hành và phần cứng:** nạp trang bộ nhớ vào RAM, điền cache CPU, thích ứng cơ chế dự đoán nhánh hoặc thay đổi trạng thái năng lượng/tần số.
7. **Môi trường bên ngoài:** những dịch vụ phụ thuộc cũng có cache, giới hạn tài nguyên, cơ chế autoscaling và quá trình khởi tạo của riêng chúng.

Không phải mọi thay đổi theo thời gian đều là warm-up. Tài nguyên bị rò rỉ, hàng đợi tích tụ, sự cố mạng, throttle do nhiệt, bộ nhớ đầy hoặc suy giảm hiệu năng có thể xảy ra sau khi khởi động; đó là những hiện tượng cần chẩn đoán riêng.

### 2.1. Một request có thể đi qua nhiều giai đoạn làm nóng

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Ứng dụng
    participant R as Runtime / thư viện
    participant O as OS / hạ tầng
    participant D as Dịch vụ dữ liệu
    C->>A: Yêu cầu đầu tiên
    A->>R: Sử dụng tính năng lần đầu
    R->>R: Nạp module / tạo cache nếu cần
    R->>O: Thiết lập kết nối nếu cần
    O->>D: Kết nối và yêu cầu dữ liệu
    D-->>A: Kết quả
    A-->>C: Phản hồi thứ nhất
    C->>A: Yêu cầu tương tự tiếp theo
    A->>R: Dùng lại thành phần đã khởi tạo
    R->>O: Tái sử dụng kết nối khi còn hợp lệ
    O->>D: Yêu cầu dữ liệu
    D-->>A: Kết quả
    A-->>C: Phản hồi tiếp theo
~~~

Sơ đồ là một tình huống có thể xảy ra, **không bảo đảm request thứ hai nhanh hơn**. Dữ liệu có thể không còn nằm trong cache, kết nối có thể hết hạn, phía phụ thuộc có thể chậm, hoặc request mới đi qua một nhánh chức năng chưa được làm nóng.

## 3. Ba loại “nóng” cần phân biệt

### 3.1. Runtime/engine đã làm nóng

Một runtime có thể nạp mã khi cần, tạo metadata, chuẩn bị bộ cấp phát, hoặc dùng JIT để tối ưu một phần mã có tần suất gọi cao. Khi cùng workload tiếp tục, các chi phí khởi đầu này có thể giảm.

Ví dụ, một VM có interpreter và JIT có thể:

~~~mermaid
flowchart TD
    A["Hàm được gọi lần đầu"] --> B["Chạy bằng interpreter / mã mức đầu"]
    B --> C{"Có đủ thông tin để tối ưu?"}
    C -- "Chưa" --> B
    C -- "Có" --> D["Biên dịch JIT một phiên bản phù hợp"]
    D --> E["Chạy bằng mã được tạo"]
    E --> F{"Giả định tối ưu còn đúng?"}
    F -- "Có" --> E
    F -- "Không" --> G["Fallback / deopt nếu engine hỗ trợ"]
    G --> B
~~~

Sơ đồ trên mô tả **một kiểu engine khả dĩ**, không phải quy tắc của mọi runtime. Một số runtime chỉ có interpreter; một số dùng AOT; một số JIT ngay khi gọi mà không cần đếm; một số có nhiều tầng tối ưu. Warm-up do engine phải được xác minh bằng log/profile thực tế, không suy luận từ tên ngôn ngữ lập trình.

### 3.2. Dữ liệu và tài nguyên đã làm nóng

Ứng dụng có thể cần đọc dữ liệu thường dùng, mở tệp, nạp tài nguyên, thiết lập kết nối hoặc chuẩn bị các cấu trúc nội bộ. Những thứ này không phụ thuộc việc chương trình được biên dịch hay thông dịch.

Ví dụ: ứng dụng được biên dịch thành mã máy trước khi chạy vẫn có thể chậm ở lần đầu tạo báo cáo, do phải đọc mẫu báo cáo, khởi tạo trình tạo PDF và kết nối tới kho dữ liệu. Mã máy không đổi, nhưng **trạng thái tài nguyên** đã thay đổi.

### 3.3. Hệ thống phân tán đã làm nóng

Trong dịch vụ có nhiều instance, mức làm nóng có thể khác nhau giữa các thành phần:

- Instance A đã xử lý nhiều request và có cache nóng; instance B mới được autoscale nên chưa có cache.
- Kết nối từ service tới database đã sẵn sàng, nhưng database vừa khởi động lại và đang tái lập bộ đệm.
- Edge cache đã nóng đối với một tập dữ liệu, trong khi cache bên trong ứng dụng còn trống.
- Một request đi qua nhiều service, và chỉ một service phụ thuộc đang trong giai đoạn warm-up.

Do đó, câu “hệ thống đã nóng” cần chỉ rõ **instance nào, đường xử lý nào, tập dữ liệu nào và khoảng thời gian nào**.

## 4. Warm-up khác khởi tạo và readiness như thế nào?

**Khởi tạo (initialization)** là công việc chuẩn bị nền tảng mà ứng dụng cần để bắt đầu vận hành: đọc cấu hình bắt buộc, đăng ký handler, chuẩn bị trạng thái hoặc xác lập kết nối tối thiểu.

**Readiness** thường trả lời: “Instance này có được phép nhận công việc thật ngay bây giờ không?” Tiêu chí có thể là cấu hình hợp lệ, tài nguyên thiết yếu có mặt và khả năng thực hiện một hành động tối thiểu.

**Warm-up** hỏi: “Những tác động đặc thù của giai đoạn đầu đã giảm đến mức nào đối với đường xử lý quan tâm?” Nó có thể là tùy chọn, có thể diễn ra ngầm trong lúc phục vụ và không phải lúc nào cũng có mốc kết thúc xác định.

| Tình huống | Initialized? | Ready? | Warm? |
| --- | --- | --- | --- |
| Tiến trình tồn tại nhưng đang đọc cấu hình bắt buộc. | Chưa hoàn tất. | Thường chưa. | Chưa đánh giá. |
| Đã khởi tạo và có thể trả lời request cơ bản; bộ đệm nghiệp vụ còn trống. | Có. | Có thể có. | Một số đường xử lý chưa nóng. |
| Instance đã làm nóng cache nhưng mất kết nối đến tài nguyên thiết yếu. | Có thể có. | Có thể không. | Cache nóng nhưng không đủ điều kiện phục vụ. |
| Instance mới chạy workload đại diện, độ trễ và tài nguyên đã ổn định. | Có. | Có thể có nếu phụ thuộc khỏe. | Có bằng chứng đạt steady state dưới điều kiện đo. |

Không nên gắn readiness một cách máy móc vào “đã warm-up mọi thứ”. Làm vậy có thể kéo dài quá trình đưa instance mới vào phục vụ, làm giảm khả năng mở rộng hoặc khiến hệ thống thiếu năng lực phục vụ khi tải tăng. Ngược lại, với một đường xử lý có độ trễ khởi đầu rất nghiêm ngặt, một **phần warm-up bắt buộc có giới hạn** có thể là điều kiện readiness phù hợp.

## 5. “Steady state” là một nhận định đo được, không phải đồng hồ đếm ngược

**Trạng thái ổn định** trong vận hành thường là giai đoạn mà các đại lượng quan tâm không còn có xu hướng trôi do quá trình khởi động, dưới **workload và môi trường tương đối ổn định**. Vẫn có dao động tự nhiên do lập lịch CPU, I/O, mạng, thu gom bộ nhớ, cache eviction và công việc nền.

Không có số giây cố định áp dụng cho mọi chương trình. Một công cụ nhỏ có thể hoàn thành trong vài mili giây mà không cần warm-up; một service có thể có giai đoạn làm nóng kéo dài nhiều phút; ứng dụng phân tích dữ liệu có thể không quay lại cùng một đường xử lý để “nóng” lên.

Để nói “ổn định”, nên nêu rõ các điều kiện:

1. **Workload tương đối không đổi:** tốc độ request, độ đồng thời, kích thước/kiểu dữ liệu và tỷ lệ các loại thao tác được kiểm soát.
2. **Các chỉ số đo được:** throughput, phân phối latency, error rate, CPU, RAM, queue length, connection pool, cache hit/miss, thời gian JIT/GC nếu có.
3. **Cửa sổ quan sát đủ dài:** nhiều khoảng đo liên tiếp để thấy xu hướng, không chỉ vài mẫu.
4. **Không có biến động lớn chưa giải thích:** triển khai mới, tăng số instance, lỗi downstream, thay đổi tần số CPU, thay đổi dữ liệu hoặc giới hạn tài nguyên.
5. **Chấp nhận biến thiên tự nhiên:** steady state không yêu cầu biểu đồ hoàn toàn phẳng hoặc mọi request có cùng thời gian.

**Một hệ thống có thể ổn định nhưng không khỏe.** Ví dụ, hàng đợi đạt mức cao do giới hạn tốc độ, request liên tục bị từ chối, độ trễ p95 vẫn vượt mục tiêu: các chỉ số có thể không đổi nhưng trạng thái này vẫn không đạt yêu cầu vận hành.

### 5.1. Biểu đồ minh họa theo thời gian

~~~mermaid
flowchart LR
    A["Cold start"] --> B["Initialization"]
    B --> C["Warm-up: các chi phí lần đầu"]
    C --> D["Steady: các chỉ số dao động quanh mức thường lệ"]
    D --> E["Thay đổi tải / cache miss / scale"]
    E --> F["Transitional state mới"]
    F --> D
~~~

Hãy hình dung độ trễ request ban đầu cao rồi giảm dần về một dải thấp hơn. Đó có thể là một dấu hiệu warm-up. Tuy nhiên, muốn kết luận phải kiểm soát **cơ cấu request**: nếu những request đầu rất nặng còn các request sau nhẹ hơn, biểu đồ cũng giảm mà không liên quan đến runtime được làm nóng.

## 6. Ví dụ số liệu: từ độ trễ cao về dải thường lệ

Giả sử một dịch vụ đo các request có cùng loại nghiệp vụ và dữ liệu tương đương. Mỗi hàng là tổng hợp từ một cửa sổ một phút ở tốc độ tải được giữ gần như không đổi:

| Khoảng sau khi mở phục vụ | p50 latency | p95 latency | Cache hit | Hoạt động nền đáng chú ý |
| --- | ---: | ---: | ---: | --- |
| Phút 0–1 | 180 ms | 640 ms | 20% | Nạp tài nguyên, thiết lập kết nối. |
| Phút 1–2 | 120 ms | 390 ms | 53% | Cache đang tăng, vài nhánh được gọi lần đầu. |
| Phút 2–3 | 88 ms | 210 ms | 78% | Ít tác vụ khởi đầu hơn. |
| Phút 3–4 | 82 ms | 165 ms | 86% | Chỉ số ít thay đổi. |
| Phút 4–5 | 81 ms | 160 ms | 87% | Duy trì gần mức phút trước. |
| Phút 5–6 | 83 ms | 166 ms | 86% | Dao động nhỏ, không có xu hướng rõ. |

<small>Đây là số liệu **giả định** để minh họa cách đọc kết quả, không phải số đo từ một runtime hoặc sản phẩm cụ thể.</small>

Với dữ liệu này, có thể đưa ra giả thuyết rằng **dưới điều kiện thử nghiệm**, hệ thống bắt đầu có dải độ trễ tương đối ổn định từ khoảng phút 3–4. Nhưng đây **chưa phải kết luận chung**: cần kiểm tra đủ mẫu, error rate, CPU, RAM, thành phần request, độ dài cửa sổ đo và việc các phút sau có tiếp tục duy trì hay không.

Nếu số instance được tăng gấp đôi trong phút 3, những hàng phía sau cũng có thể phản ánh **thay đổi năng lực phục vụ**, chứ không chỉ warm-up. Nếu service phụ thuộc có cache được làm nóng đồng thời, cần phân biệt nguyên nhân tại ứng dụng với nguyên nhân bên ngoài.

## 7. Các chỉ số nên theo dõi

Chỉ nhìn độ trễ trung bình không đủ để xác định giai đoạn chuyển trạng thái. Nên đo nhiều chiều phù hợp với chức năng thực tế.

| Chỉ số | Giá trị chẩn đoán | Bẫy thường gặp |
| --- | --- | --- |
| **Startup / readiness time** | Chi phí từ lúc khởi chạy tới khi đáp ứng tiêu chí sẵn sàng. | Ready không đồng nghĩa warm. |
| **Throughput** | Số đơn vị công việc hoàn thành trên đơn vị thời gian. | Ổn định ở mức bị giới hạn hoặc lỗi vẫn là dấu hiệu vấn đề. |
| **Latency p50, p95, p99** | Phân phối thời gian phản hồi, đặc biệt các request chậm. | Percentile của ít mẫu thường không đáng tin. |
| **Error rate** | Tỷ lệ request lỗi, timeout hoặc bị từ chối. | Chỉ đo request thành công có thể che giấu lỗi khi tải cao. |
| **CPU utilization / CPU time** | Mức sử dụng xử lý và phần thời gian tính toán. | CPU cao có thể do JIT, GC, tải thật hoặc vòng lặp lỗi. |
| **Bộ nhớ sống, cấp phát, page fault** | Thay đổi heap, cache, vùng nhớ và thao tác nạp trang. | RAM tăng ban đầu có thể là cache bình thường, hoặc rò rỉ. |
| **GC / JIT / compilation nếu có** | Chi phí tối ưu mã, cấp phát và thu gom. | Không phải runtime nào có các bộ đo này. |
| **Cache hit/miss và kích thước cache** | Dữ liệu nào đã được lưu, mức tái sử dụng. | Cache hit cao không chứng minh dữ liệu đúng hoặc hiệu năng tốt. |
| **Connection pool / DNS / TLS** | Chi phí mở kết nối và hành vi tái sử dụng. | Pool đầy có thể là tải cao, không phải “đã làm nóng tốt”. |
| **Queue length, in-flight work** | Tốc độ phục vụ có theo kịp tốc độ nhận việc không. | Hàng đợi tăng đều nghĩa là chưa đạt cân bằng công việc. |
| **Tình trạng downstream** | Ảnh hưởng từ DB, network, storage hoặc dịch vụ khác. | Dễ quy nhầm hiệu ứng warm-up cho runtime ứng dụng. |

Đối với công cụ CLI, phép đo thích hợp có thể là **thời gian từ lúc gọi tới lúc hoàn tất**, số lần mở tệp và footprint bộ nhớ. Đối với ứng dụng tương tác, có thể đo **thời gian hiện giao diện đầu tiên**, **thời gian có thể tương tác** và độ trễ ở các thao tác đầu. Đối với dịch vụ mạng, cần đo cả **thời gian sẵn sàng instance** lẫn **độ trễ request trong giai đoạn đầu**.

### 7.1. Công thức cơ bản

Với cửa sổ đo có độ dài `T`, số yêu cầu hoàn tất là `N_done`, số lỗi là `N_failed` và số yêu cầu nhận vào là `N_total`:

~~~text
throughput = N_done / T
error_rate = N_failed / N_total
~~~

Với độ trễ, nên giữ **phân phối mẫu hoặc histogram phù hợp** để tính p50/p95/p99. **Không tính percentile chung bằng trung bình các percentile** của từng máy hoặc từng phút; hãy tổng hợp dữ liệu gốc hoặc histogram có thể hợp nhất, theo khả năng công cụ đo.

Đối với hệ thống có queue, quan sát thêm sự thay đổi số công việc đang chờ. Nếu số việc chờ tăng liên tục qua nhiều cửa sổ, service chưa theo kịp tốc độ vào, dù một vài chỉ số latency của các request đã hoàn thành có vẻ ổn định.

## 8. Cách xác định khoảng warm-up trong một phép đo

Không có thuật toán duy nhất đúng cho mọi workload. Một quy trình thực dụng gồm các bước:

1. **Chọn đường xử lý đại diện:** các request hoặc tác vụ cần đánh giá, cùng tỷ lệ, kích thước dữ liệu và điều kiện phụ thuộc tương đối ổn định.
2. **Ghi mốc thời gian:** process start, initialization complete, readiness, request đầu, các lần nạp lazy, JIT nếu có, thay đổi replica.
3. **Đo theo cửa sổ thời gian:** ví dụ từng 30 giây hoặc từng phút, đủ mẫu để so sánh và không che mất biến động quan trọng.
4. **Theo dõi cả mức và xu hướng:** p95, throughput, error rate, CPU, bộ nhớ, cache hit và queue length; không chỉ một đại lượng.
5. **Xác lập tiêu chí trước khi kết luận:** chẳng hạn các cửa sổ liên tiếp có độ lệch nhỏ dưới tải tương đương và không có tích lũy hàng đợi bất thường.
6. **Quan sát sau thời điểm được cho là ổn định:** xác nhận trạng thái được duy trì đủ lâu so với chu kỳ công việc nền và hoạt động phụ thuộc.
7. **Báo phạm vi và bất định:** “Ổn định dưới workload W ở cấu hình C từ cửa sổ K”, thay vì “runtime warm-up đúng K phút trong mọi trường hợp”.

### 8.1. Giả mã nhận diện điểm ổn định

Ví dụ sau dùng **ngưỡng minh họa**, không phải quy tắc phổ quát:

~~~text
input:
  windows = các cửa sổ theo thời gian, mỗi cửa sổ có đủ mẫu
  required_consecutive_windows = 4
  latency_relative_tolerance = 0.05    # 5% để minh họa
  throughput_relative_tolerance = 0.05 # 5% để minh họa

for mỗi cụm 4 cửa sổ liên tiếp:
    if workload_mix không tương đương:
        bỏ qua cụm
    if error_rate hoặc queue_length có dấu hiệu xấu:
        bỏ qua cụm
    if p95 và throughput không có xu hướng trôi đáng kể
       và biến thiên giữa các cửa sổ nằm trong ngưỡng định nghĩa:
        đánh dấu cụm là "ứng viên steady state"
        tiếp tục quan sát các cửa sổ sau để xác nhận

nếu không tìm được:
    báo "chưa chứng minh được steady state trong lần đo này"
~~~

Các ngưỡng 5%, bốn cửa sổ và cách kiểm tra xu hướng chỉ là **ví dụ cho phương pháp**. Nếu biến thiên tự nhiên của workload đã lớn hơn 5%, ngưỡng đó sẽ gây báo sai. Nếu latency rất biến thiên hoặc mỗi cửa sổ có ít mẫu, cần khoảng đo dài hơn, thử nghiệm lặp lại và công cụ thống kê phù hợp. **Không ép dữ liệu vào kết luận ổn định** khi điều kiện đo không được kiểm soát.

## 9. Thiết kế warm-up chủ động và warm-up thụ động

### 9.1. Warm-up thụ động

Trong **warm-up thụ động**, ứng dụng phục vụ yêu cầu bình thường và dần tạo cache, kết nối, bộ nhớ hoặc mã tối ưu khi những đường xử lý liên quan được dùng.

Ưu điểm: tránh thực hiện nhiều công việc dự đoán không cần thiết, phản ánh dữ liệu thực tế. Đánh đổi: một số request đầu có thể nhận chi phí khởi tạo, các nhánh ít gặp vẫn lạnh, trải nghiệm khác nhau theo thứ tự yêu cầu.

### 9.2. Warm-up chủ động

Trong **warm-up chủ động**, hệ thống thực hiện trước một số bước được chọn: nạp tài nguyên, tạo connection pool, chuẩn bị cache, biên dịch trước mẫu báo cáo hoặc gửi yêu cầu tổng hợp vào đường xử lý an toàn.

Ưu điểm: giảm khả năng người dùng thật gặp chi phí đầu tiên. Đánh đổi: tốn CPU, RAM, I/O và thời gian trước khi phục vụ; có thể làm tăng tải đột ngột lên hệ thống phụ thuộc.

**Không thể làm nóng mọi khả năng của chương trình.** Cần ưu tiên các đường xử lý quan trọng, tần suất cao hoặc có mục tiêu độ trễ chặt; phần còn lại vẫn có thể khởi tạo theo nhu cầu.

| Cách thực hiện | Phù hợp khi | Rủi ro cần kiểm soát |
| --- | --- | --- |
| **Preload tài nguyên cần thiết** | Dữ liệu/tệp nhỏ, thường dùng, ổn định. | Tăng thời gian khởi động, cache tốn bộ nhớ. |
| **Thiết lập kết nối trước** | Chi phí bắt tay cao và có thể tái sử dụng kết nối. | Pool quá lớn gây tải lên downstream; kết nối có thể hết hạn. |
| **Làm nóng một số truy vấn/đường xử lý** | Có tập tác vụ đại diện và thao tác an toàn. | Gây ghi dữ liệu thật, phát sinh thanh toán/thông báo hoặc đếm nghiệp vụ ngoài ý muốn. |
| **Chuẩn bị cache từ dữ liệu nền** | Có quy trình nạp dữ liệu và chính sách làm mới rõ ràng. | Dữ liệu lỗi thời, cache stampede, giới hạn RAM. |
| **Warm-up trong giai đoạn rollout** | Cần giảm độ trễ instance mới trước khi chuyển tải. | Triển khai chậm, lãng phí tài nguyên khi scale nhanh. |

Một thao tác warm-up tốt nên **có thể gọi lặp mà không tạo hiệu ứng nghiệp vụ ngoài ý muốn (idempotent khi thích hợp)**, có timeout, giới hạn số lần thử, theo dõi lỗi và giới hạn tải. Nếu thử đường xử lý ghi dữ liệu, phải dùng cơ chế thử nghiệm được thiết kế riêng, dữ liệu tách biệt hoặc chế độ không tạo tác động; **không gửi giao dịch thật chỉ để “làm nóng”**.

## 10. Gắn warm-up với readiness và cách đưa instance vào phục vụ

Một thiết kế phục vụ lưu lượng có thể có các mốc:

~~~mermaid
sequenceDiagram
    participant O as Bộ điều phối / launcher
    participant I as Instance mới
    participant D as Dịch vụ phụ thuộc
    participant T as Luồng yêu cầu thật
    O->>I: Khởi chạy
    I->>I: Khởi tạo tối thiểu
    I->>D: Kiểm tra kết nối thiết yếu
    D-->>I: Phản hồi
    I->>I: Warm-up hữu hạn các tác vụ ưu tiên (nếu cần)
    I-->>O: Báo ready
    O->>T: Cho phép chuyển lưu lượng tới instance
    T->>I: Request thật
    I->>I: Tiếp tục lazy warm-up ở những đường chưa dùng
~~~

Đây chỉ là **một lựa chọn triển khai**. Một instance khác có thể ready ngay khi đủ điều kiện chức năng và thực hiện warm-up hoàn toàn khi có lưu lượng. Một hệ thống có thể điều phối tải ban đầu theo mức thấp rồi tăng dần để hạn chế ảnh hưởng tới latency. Sự lựa chọn tùy yêu cầu SLO, kiến trúc và chi phí vận hành.

Cần phân biệt ba loại kiểm tra:

- **Liveness:** tiến trình vẫn đang hoạt động ở mức mà cơ chế giám sát định nghĩa; thất bại có thể dẫn tới restart.
- **Readiness:** hiện có thể nhận loại công việc mà hệ thống dự định gửi tới.
- **Warmness / mức ổn định hiệu năng:** thông tin bổ sung về cache, JIT, kết nối hoặc độ trễ; không nhất thiết phải là một probe riêng và không nên tự động gộp vào liveness.

Nếu liveness được thiết kế quá nghiêm ngặt, instance có thể bị restart trong lúc warm-up hợp lệ, khiến nó **liên tục bắt đầu lại từ trạng thái lạnh**. Nếu readiness yêu cầu mọi cache phải hoàn hảo, instance có thể không bao giờ được đưa vào phục vụ khi một tác vụ warm-up không thiết yếu thất bại.

## 11. Warm-up trong benchmark và phép đo hiệu năng

Khi đo benchmark, **cold behavior** và **warm behavior** là hai mục tiêu hợp lệ nhưng khác nhau:

| Mục tiêu phép đo | Cách tổ chức phù hợp | Điều cần báo cáo |
| --- | --- | --- |
| **Cold start** | Khởi chạy từ trạng thái xác định, ghi cả chi phí khởi tạo và request/việc đầu tiên. | Điểm bắt đầu, cách làm lạnh, thời gian tới ready và lần xử lý đầu. |
| **Warm steady state** | Cho workload đại diện chạy trước; đo sau khi đã có bằng chứng ổn định. | Cách warm-up, thời gian/cửa sổ bỏ qua, tiêu chí ổn định và số đo sau đó. |
| **Hành vi hỗn hợp thực tế** | Đo chu kỳ vận hành có cả instance mới, cache miss, tải thay đổi. | Phân phối latency tổng thể và ảnh hưởng từ rollout/autoscale. |
| **Warm-up cost** | Theo dõi riêng thời gian, CPU, RAM và I/O dùng để chuyển từ lạnh sang mức thường lệ. | Chi phí làm nóng và tác động tới hệ thống khác. |

**Không luôn loại bỏ warm-up khỏi phép đo.** Nếu sản phẩm là công cụ chạy một lần, thời gian khởi động và khởi tạo có thể chiếm gần hết trải nghiệm người dùng; loại bỏ sẽ làm benchmark không phản ánh thực tế. Nếu mục tiêu là throughput của service sống lâu, số đo steady state lại hữu ích.

### 11.1. Tránh nhầm do cách đo

- **Tải khác nhau:** request đầu và sau có kích thước dữ liệu không giống nhau.
- **Nhiều người dùng giả lập khởi động cùng lúc:** chi phí của load generator hoặc connection setup có thể được tính nhầm cho server.
- **Cache từ lần thử trước:** phép đo được gọi “cold” nhưng OS page cache hoặc dịch vụ downstream vẫn nóng.
- **Ít mẫu:** p99 đo từ số lượng request quá nhỏ dễ dao động mạnh.
- **Không đủ thời gian:** dừng phép đo đúng lúc các số đo bắt đầu giảm, rồi kết luận quá sớm.
- **Bỏ qua lỗi/timeout:** throughput trông ổn định vì request bị từ chối hoặc bị loại khỏi mẫu.
- **Hiệu ứng GC, autoscale, job định kỳ:** cửa sổ quan sát quá ngắn bỏ sót chu kỳ làm biến động.
- **Chênh lệch máy và tần số CPU:** cấu hình nguồn, throttle, nền tảng ảo hóa và tiến trình khác làm số đo lệch.

Thực nghiệm tốt ghi nhận **số lần lặp, điều kiện reset, nguồn dữ liệu, tham số tải, phiên bản runtime và khoảng đo**. Nên có cả biểu đồ theo thời gian thay vì chỉ một con số trung bình cuối cùng.

## 12. Khi nào warm-up quay lại?

Trạng thái “đã nóng” không vĩnh viễn. Một số biến cố khiến một phần hoặc toàn bộ hệ thống quay lại trạng thái chuyển tiếp:

| Biến cố | Phần trạng thái có thể mất hoặc thay đổi |
| --- | --- |
| **Restart hoặc crash** | Bộ nhớ tiến trình, cache nội bộ, connection pool, trạng thái JIT chưa được lưu bền. |
| **Triển khai phiên bản mới** | Mã, bộ nhớ, cache và cấu hình của instance mới; có thể thay đổi tập lệnh thực thi. |
| **Autoscaling tạo instance mới** | Instance mới lạnh dù những instance cũ vẫn nóng. |
| **Cache eviction / dữ liệu hết hạn** | Những đường truy cập dữ liệu tưởng đã nóng trở lại tốn I/O hoặc tính toán. |
| **Thay đổi tập dữ liệu / workload** | Các nhánh xử lý chưa từng dùng, mẫu truy cập mới, cache miss hoặc tối ưu trước đó không còn phù hợp. |
| **Kết nối hết hạn / lỗi mạng** | Thiết lập kết nối, xác thực và retry có thể trở lại. |
| **Thay đổi tài nguyên / chính sách** | RAM giảm, CPU bị giới hạn, page cache bị đẩy ra, bộ lập lịch thay đổi. |
| **Runtime thích ứng** | JIT có thể tối ưu lại, deopt, thu hồi code cache hoặc thay đổi chiến lược nếu được hỗ trợ. |

Trong hệ thống phân tán, có thể **đồng thời tồn tại instance lạnh, ấm và đã ổn định**. Khi nhìn số liệu toàn hệ thống, việc thay mới nhiều instance cùng lúc có thể tạo biến động giống warm-up dù instance cũ vẫn vận hành bình thường.

Một số nền tảng có cơ chế dùng lại tiến trình hoặc snapshot giúp giảm cold start, nhưng hiệu quả phụ thuộc thứ gì được giữ lại và thứ gì phải tái tạo. Không nên coi “không khởi chạy process mới” là bằng chứng mọi tài nguyên vẫn còn nóng.

## 13. Chẩn đoán khi sau khởi động ứng dụng bị chậm

Giả sử người dùng báo: **“Mỗi lần triển khai xong, vài yêu cầu đầu mất 800 ms; sau đó còn 120 ms.”** Cách tiếp cận hợp lý:

### Bước 1. Xác nhận phép đo

Ghi lại thời điểm deploy, instance start, ready, request đầu; so sánh cùng loại request và mức tải. Tách thời gian chờ ở client, network, queue, ứng dụng và downstream nếu có trace. Không bắt đầu bằng giả định “JIT chậm”.

### Bước 2. Liệt kê các chi phí lần đầu

Kiểm tra các mốc nạp module, lazy initialization, lấy secret/cấu hình, tạo connection pool, DNS/TLS, truy vấn lần đầu, cache miss, page faults, hoặc JIT/GC nếu có. Một request có thể chịu **nhiều chi phí nhỏ cộng dồn**.

### Bước 3. Tìm nguyên nhân bằng tương quan và thử nghiệm

Nếu request đầu chậm vì khởi tạo kết nối, có thể thấy thời gian bắt tay hoặc pool creation cao. Nếu cache miss là nguyên nhân, dữ liệu cache hit/miss sẽ biến đổi cùng latency. Nếu JIT gây ảnh hưởng, cần bằng chứng từ log/profiler engine. Nếu phía database chậm, trace downstream giúp tránh quy trách nhiệm nhầm cho runtime ứng dụng.

### Bước 4. Chọn giải pháp tương ứng

- Với tài nguyên thiết yếu và nhỏ: cân nhắc khởi tạo hoặc preload trước khi ready.
- Với connection pool: cấu hình kết nối tối thiểu, tái sử dụng và timeout hợp lý; kiểm tra sức chịu tải downstream.
- Với cache: cân nhắc prewarm có giới hạn, xử lý cache miss an toàn và tránh tạo tải dồn.
- Với engine hỗ trợ nhiều chế độ chạy: đánh giá cấu hình compile/JIT/AOT theo mục tiêu thực tế, đo cả warm-up và steady.
- Với request đầu bị chậm nhưng chấp nhận được: có thể giữ lazy init để tránh tăng startup cost và RAM.

Không có một “cờ warm-up” chung xử lý mọi nguyên nhân. Cần đánh đổi **chi phí khởi động, độ trễ request đầu, mức RAM/CPU, khả năng scale và độ phức tạp vận hành**.

## 14. Trạng thái ổn định giả và các dấu hiệu nguy hiểm

**Ổn định về số đo** khác **ổn định về sức khỏe hệ thống**. Những tình huống có thể đánh lừa:

### 14.1. Hàng đợi tăng dù throughput không đổi

Nếu hệ thống nhận trung bình 1.000 yêu cầu/giây nhưng chỉ hoàn tất 800 yêu cầu/giây, throughput có thể đứng đều ở 800; phần việc còn lại tích tụ, timeout hoặc bị từ chối. Không nên xem đó là steady state khỏe mạnh. Cần theo dõi **tốc độ vào, tốc độ ra, backlog và lỗi**.

### 14.2. RAM tăng đều nhưng độ trễ chưa xấu

Một số runtime tăng heap hoặc cache trong giai đoạn đầu là bình thường. Nhưng nếu phần bộ nhớ được giữ lại **tiếp tục tăng qua nhiều chu kỳ tải tương đương** mà không có trần hoặc cơ chế giải phóng, có thể có cache không giới hạn hoặc leak. Nhãn “warm-up” không giải thích được mọi dạng RAM tăng dài hạn.

### 14.3. Latency giảm vì request bị bỏ qua

Nếu các request nặng bị timeout hoặc bị từ chối, latency chỉ tính trên request hoàn tất có thể thấp hơn. Cần tính cả **số request nhận vào, lỗi, timeout và độ trễ đầu-cuối** trước khi kết luận hệ thống nhanh hơn.

### 14.4. Chỉ số ổn định nhờ throttle

CPU hoặc I/O bị giới hạn có thể tạo throughput đều đặn ở mức thấp. Mức ổn định đó phản ánh **ngưỡng tài nguyên**, không có nghĩa warm-up đã giúp hệ thống đạt hiệu năng mong muốn.

### 14.5. Thay đổi điều kiện đo

Một hệ thống có cache nóng ở tập dữ liệu A có thể lạnh với tập B. Kết luận “đã steady” từ A không áp dụng tự động cho B, nhất là khi phân phối kích thước/kiểu request khác nhau.

## 15. Ví dụ theo loại ứng dụng

### 15.1. Dịch vụ API chạy lâu

Dịch vụ vừa khởi chạy có thể cần khởi tạo router, phân tích cấu hình, tạo pool kết nối, nạp chứng chỉ hoặc chuẩn bị cache. Sau đó request đầu tới một endpoint ít dùng có thể còn chịu lazy initialization.

Cách quan sát: startup time, readiness, latency theo route, cache hit rate, kết nối đang mở, CPU và các trace lần đầu. Nếu sau rollout số instance tăng và p95 nhảy lên, cần xem **tỷ lệ lưu lượng tới instance mới**.

### 15.2. Công cụ dòng lệnh chạy một lần

Một CLI đọc vài tệp rồi kết thúc. “Warm-up của tiến trình” có thể không có ý nghĩa vì lần đầu cũng là lần cuối. Tuy vậy, các lần gọi liên tiếp vẫn có thể khác nhau do OS page cache, filesystem cache, dữ liệu đã được tải xuống hoặc các dịch vụ ngoài còn giữ kết nối.

Cách quan sát: **wall-clock end-to-end**, phân biệt chạy từ trạng thái lạnh và gọi lặp, đo I/O, số tệp mở và dữ liệu đã có trong cache. Đừng loại startup cost nếu người dùng luôn chịu nó.

### 15.3. Ứng dụng desktop hoặc giao diện người dùng

Ứng dụng có thể khởi động shell giao diện trước, rồi nạp hình ảnh, font, plugin, chỉ mục tìm kiếm và dữ liệu nền. “Cửa sổ đã xuất hiện” không đồng nghĩa “mọi tính năng đã sẵn sàng hoặc phản hồi ổn định”.

Cách quan sát: thời gian hiển thị đầu tiên, thời gian tương tác được, độ trễ mở tính năng lần đầu, bộ nhớ, độ mượt khung hình, tác vụ nền. Có thể ưu tiên nạp theo nhu cầu để giữ thời gian mở ứng dụng ngắn.

### 15.4. Trình duyệt hoặc engine chạy mã trung gian

Engine có thể parse/compile mã, tạo bytecode nội bộ, thông dịch và JIT một số đoạn. Đồng thời ảnh, script, font và kết nối cũng ảnh hưởng latency. Việc nhìn thấy hiệu năng tăng sau vài lần thao tác **chưa đủ chứng minh JIT là nguyên nhân**.

Cách quan sát: runtime profiler, dấu mốc tải tài nguyên, cache, main thread, network và đường xử lý cụ thể.

### 15.5. Batch job và pipeline dữ liệu

Công việc xử lý dữ liệu có thể có giai đoạn mở file, nạp metadata, khởi động worker, chuẩn bị partition, rồi tiến vào throughput đều hơn. Nhưng khi chuyển sang partition khác, lượng dữ liệu thay đổi hoặc xảy ra skew, trạng thái có thể đổi đột ngột.

Cách quan sát: throughput theo partition và giai đoạn, thời gian xử lý từng loại dữ liệu, hàng đợi, I/O, bộ nhớ. Với job ngắn, báo cáo cả startup cost và tổng thời gian hoàn tất.

## 16. Thiết kế một bài thực nghiệm nhỏ

Mục đích: **phân biệt chi phí khởi đầu với hiệu năng thường lệ** mà không dựa vào tên ngôn ngữ hoặc engine.

**Giả định hệ thống:** một ứng dụng có hai thao tác đọc dữ liệu (A và B), endpoint A được gọi thường xuyên, B hiếm gặp; ứng dụng dùng một cache nội bộ và kết nối tới một dịch vụ dữ liệu.

Quy trình minh họa:

1. **Định nghĩa điều kiện:** một instance mới, dữ liệu đầu vào cố định, tốc độ request rõ ràng, không rollout trong lúc đo.
2. **Khởi chạy:** ghi mốc start, ready, request đầu và thông tin runtime phiên bản/cấu hình.
3. **Đo riêng endpoint A:** gửi tải kiểm soát, thu histogram latency, throughput, cache hit, CPU, RAM và lỗi theo mỗi cửa sổ.
4. **Dừng tải rồi thử B:** quan sát xem B có chi phí lần đầu dù A đã ổn định không.
5. **Lặp lại thí nghiệm:** reset state theo cách xác định, kiểm tra sự khác nhau giữa cold cache và warm cache, so sánh nhiều lần chạy.
6. **Phân tích:** đánh dấu các cửa sổ chuyển tiếp, nêu điều kiện đạt steady của A, và xem B có giai đoạn warm-up riêng không.
7. **Thử can thiệp an toàn:** preload tài nguyên hoặc tạo kết nối trước khi ready trong môi trường thử nghiệm, đo lại startup cost và latency request đầu.

Kết quả có thể cho thấy **A đã ổn định trong khi B vẫn lạnh**. Đây là đặc điểm quan trọng: warm-up thường **gắn với đường thực thi và dữ liệu**, không phải một công tắc bật/tắt toàn tiến trình.

### 16.1. Mẫu bảng ghi thí nghiệm

| Trường | Nội dung cần điền |
| --- | --- |
| Phiên bản và cấu hình | Artifact, runtime, OS, CPU, giới hạn tài nguyên. |
| Điều kiện bắt đầu | Process mới? Cache cũ có bị xóa? Dịch vụ phụ thuộc có reset? |
| Workload | Loại request, kích thước dữ liệu, concurrency, request rate. |
| Mốc thời gian | Start, initialized, ready, first work, các mốc load/deploy. |
| Số đo | Throughput, p50/p95/p99, lỗi, CPU, RAM, queue, cache hit. |
| Tiêu chí ổn định | Số cửa sổ, khoảng biến thiên, điều kiện tải và tỷ lệ lỗi. |
| Kết quả | Khi nào đạt steady theo tiêu chí; đường xử lý nào chưa nóng. |
| Giới hạn | Những biến chưa kiểm soát, sai số, mức tin cậy của kết luận. |

## 17. Câu hỏi thường gặp

**Chương trình nào cũng có warm-up?** Không. Có chương trình khởi tạo và chạy gần như giống nhau ở mọi lần gọi; có chương trình quá ngắn để nhận diện steady state. Hiện tượng warm-up chỉ nên nói khi có cơ chế hoặc số đo hỗ trợ.

**Warm-up có đồng nghĩa JIT?** Không. JIT chỉ là một cơ chế có thể tạo chi phí và tối ưu theo thời gian. Cache, tài nguyên, nạp lười và kết nối có thể gây warm-up ngay cả với chương trình native/AOT.

**Đã qua health check thì có đạt steady state?** Không nhất thiết. Health/readiness có thể chứng minh chức năng đang khả dụng; steady state đòi hỏi bằng chứng từ các chỉ số trong một khoảng đo.

**Có cần chạy request giả trước mỗi lần triển khai?** Chỉ khi lợi ích được đo chứng minh và thao tác warm-up an toàn. Với chức năng có tác động ngoài (thanh toán, gửi email, ghi dữ liệu), cần cơ chế giả lập/tách môi trường hoặc thiết kế thao tác không có hiệu ứng ngoài ý muốn.

**Nếu độ trễ không giảm theo thời gian thì có nghĩa không có warm-up?** Không. Chi phí khởi đầu có thể quá nhỏ so với I/O, bị ẩn bởi đo tổng hợp hoặc bù trừ bằng tải tăng. Quan sát trace theo thành phần để xác nhận.

**Steady state có nghĩa RAM và CPU không đổi?** Không. Chúng có thể dao động do tải, cache, GC, OS scheduler và công việc nền. Điều quan trọng là **không có xu hướng chuyển tiếp đáng kể chưa giải thích** trong điều kiện đã định nghĩa.

**Tại sao sau scale-out latency lại xấu đi dù service đã chạy cả ngày?** Những instance mới có thể bắt đầu lạnh; lưu lượng chuyển sang chúng gây lại chi phí nạp, kết nối, cache và tối ưu. Cần quan sát ở **cấp instance**, không chỉ biểu đồ trung bình của toàn hệ thống.

**Có thể xác định warm-up bằng một số giây mặc định?** Không đáng tin. Có thể dùng timeout giới hạn warm-up chủ động, nhưng thời điểm steady cần dựa trên workload và số đo. Những điều kiện khác nhau sẽ tạo kết quả khác nhau.

## 18. Checklist khi vận hành và đánh giá

- [ ] Đã xác định rõ chương trình, instance, đường xử lý và workload đang đánh giá.
- [ ] Đã tách các mốc start, initialized, ready, first work và đoạn quan sát steady state.
- [ ] Đã nhận diện các yếu tố warm-up có thể có: nạp lười, cache, kết nối, runtime optimization, OS và downstream.
- [ ] Có số đo theo thời gian về latency/throughput/lỗi cùng CPU, RAM hoặc các tài nguyên liên quan.
- [ ] Tải, tập dữ liệu và phiên bản/cấu hình tương đối đồng nhất trong cửa sổ so sánh.
- [ ] Tiêu chí đánh dấu steady state dựa trên nhiều cửa sổ và không che giấu lỗi, backlog hoặc suy giảm dài hạn.
- [ ] Đã cân nhắc cold start và warm behavior như hai mục tiêu đo riêng khi phù hợp.
- [ ] Nếu warm-up chủ động, thao tác có giới hạn và không tạo tác dụng nghiệp vụ ngoài ý muốn.
- [ ] Đã kiểm tra ảnh hưởng của restart, deploy, autoscale, cache eviction và thay đổi workload.
- [ ] Kết luận ghi rõ phạm vi, bằng chứng và điều kiện áp dụng.

## 19. Ghi nhớ

**Warm-up** là giai đoạn chương trình hoặc hệ thống tích lũy những trạng thái và tài nguyên cần thiết để hoạt động theo cách thường lệ: nạp/khởi tạo theo nhu cầu, tạo cache, kết nối, chuẩn bị dữ liệu và đôi khi tối ưu mã thực thi. Những cơ chế này xuất hiện ở nhiều loại phần mềm, **độc lập với ngôn ngữ lập trình và không phụ thuộc việc có JIT hay không**.

**Steady state** không phải mốc thời gian cố định hoặc trạng thái “mọi thứ đều nhanh và không lỗi”. Đó là **nhận định có điều kiện dựa trên đo đạc**: dưới workload, cấu hình và môi trường xác định, các đại lượng quan tâm không còn chuyển tiếp rõ rệt, dù vẫn dao động.

Khi cần nhận diện hoặc tối ưu giai đoạn này, hãy đi theo chuỗi: **xác định đường xử lý → đo từ lúc khởi chạy → tìm chi phí lần đầu → kiểm tra các cửa sổ ổn định → đánh giá sức khỏe thực sự → chọn giải pháp phù hợp**. Đây là cách hiểu vòng đời của chương trình ở cấp runtime và hệ thống, thay vì suy luận từ tên một ngôn ngữ hoặc một công nghệ cụ thể.
