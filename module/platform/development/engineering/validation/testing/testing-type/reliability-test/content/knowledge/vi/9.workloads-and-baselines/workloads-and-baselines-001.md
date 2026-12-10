# Chọn tỷ lệ thao tác và dữ liệu theo nhu cầu sử dụng

Một bài kiểm thử độ tin cậy chỉ có giá trị khi tải và dữ liệu đại diện cho cách hệ thống được sử dụng. Nếu bài test chỉ gửi một loại request lặp lại trên vài bản ghi giống nhau, kết quả có thể rất khác thực tế: cache hit cao bất thường, truy vấn không gặp phân bố dữ liệu khó, queue không có nhiều loại sự kiện và các luồng ghi không tranh chấp tài nguyên. Ngược lại, tạo tải ngẫu nhiên mà không có mô hình sử dụng cũng khó giải thích khi kết quả thay đổi.

Chọn tỷ lệ thao tác và dữ liệu nghĩa là xây dựng một mô hình workload mô tả người dùng hoặc hệ thống gọi làm gì, với tần suất nào, trên loại dữ liệu nào và theo nhịp tải ra sao. Mô hình này cần phản ánh các luồng nghiệp vụ quan trọng, phân bố đọc/ghi, kích thước và độ đa dạng dữ liệu, mức độ tập trung vào một số khóa, cũng như biến động theo thời gian.

Trong kiểm thử độ tin cậy, workload đại diện là cơ sở để đo baseline, chạy tải dài hạn, tạo quá tải, fault injection, failover và phục hồi. Cùng một fault có thể gây tác động rất khác khi hệ thống đang đọc nhiều, ghi nhiều, xử lý batch hoặc phục vụ một nhóm tenant có dữ liệu lớn. Bài học này hướng dẫn cách chọn operation mix và data mix có căn cứ, biến chúng thành profile kiểm thử có thể tái lập, rồi xác minh rằng kết quả đo phản ánh đúng nhu cầu sử dụng.

## 1. Workload là gì và vì sao phải mô hình hóa?

Workload là tập hợp hoạt động mà hệ thống phải xử lý trong một khoảng thời gian. Một workload hữu ích mô tả ít nhất bốn khía cạnh:

- **Loại thao tác:** đọc, tìm kiếm, tạo, cập nhật, xóa, thanh toán, xuất báo cáo, phát hoặc tiêu thụ sự kiện.
- **Tỷ lệ và tần suất:** mỗi thao tác chiếm bao nhiêu phần trăm lưu lượng, có bao nhiêu thao tác mỗi giây hoặc mỗi phút.
- **Hình dạng tải:** đều, tăng dần, đột biến, theo mùa vụ, theo lịch hoặc có khoảng nghỉ.
- **Dữ liệu:** kích thước, phân bố, cardinality, mức độ nóng của khóa, quan hệ giữa bản ghi và tỷ lệ dữ liệu đang hoạt động.

Một workload không chỉ là con số request/giây. Hai hệ thống cùng nhận 500 request/giây có thể có đặc tính rất khác nếu một hệ thống chủ yếu đọc cache còn hệ thống kia thường xuyên ghi database, phát message và thực hiện giao dịch có side effect.

Mô hình workload giúp trả lời:

1. Những thao tác nào quyết định trải nghiệm và SLI đầu cuối?
2. Tỷ trọng từng thao tác trong lưu lượng bình thường là bao nhiêu?
3. Những loại dữ liệu nào được truy cập thường xuyên hoặc gây tranh chấp?
4. Lưu lượng thay đổi theo thời gian và theo nhóm người dùng như thế nào?
5. Khi có lỗi, thao tác nào được retry, trì hoãn, bỏ qua hoặc chuyển sang chế độ suy giảm?
6. Sau phục hồi, hệ thống phải xử lý bao nhiêu công việc tồn đọng và dữ liệu cần đối soát?

## 2. Bắt đầu từ hành trình người dùng và nghiệp vụ

Không nên chọn operation mix chỉ từ danh sách endpoint. Hãy bắt đầu từ hành trình người dùng hoặc luồng nghiệp vụ rồi xác định các thao tác kỹ thuật tạo nên hành trình đó.

Ví dụ, hành trình mua hàng có thể gồm:

~~~mermaid
flowchart LR
    A[Xem danh mục] --> B[Tìm kiếm sản phẩm]
    B --> C[Xem chi tiết]
    C --> D[Thêm vào giỏ]
    D --> E[Kiểm tra tồn kho]
    E --> F[Thanh toán]
    F --> G[Tạo đơn hàng]
    G --> H[Theo dõi đơn]
    G --> I[Phát sự kiện hậu xử lý]
~~~

Một người dùng có thể thực hiện nhiều lần xem danh mục và tìm kiếm trước một lần thanh toán. Vì vậy, tỷ lệ request ở gateway không nhất thiết bằng tỷ lệ hành trình nghiệp vụ. Cần phân biệt:

- **User journey:** chuỗi hành động mà người dùng thực hiện để đạt mục tiêu.
- **Business transaction:** đơn vị nghiệp vụ cần hoàn tất đúng, ví dụ một lần checkout.
- **Request/attempt:** lời gọi kỹ thuật; một transaction có thể tạo nhiều request và retry.
- **Background event:** công việc phát sinh sau thao tác chính, như gửi thông báo hoặc cập nhật projection.

Với mỗi journey, ghi lại bước bắt đầu, kết quả cuối, dependency bắt buộc, side effect và SLI liên quan. Sau đó mới xác định thao tác nào sẽ được đưa vào workload generator.

### 2.1. Ưu tiên luồng theo tác động

Không nhất thiết mọi endpoint đều có cùng mức quan trọng. Có thể phân loại:

| Nhóm luồng | Ví dụ | Lý do cần đại diện |
|---|---|---|
| Cốt lõi | Đăng nhập, tạo đơn, thanh toán, ghi dữ liệu | Ảnh hưởng trực tiếp đến mục tiêu nghiệp vụ |
| Tần suất cao | Đọc danh sách, tìm kiếm, xem chi tiết | Chiếm phần lớn tải và ảnh hưởng capacity |
| Tác vụ nền | Đồng bộ, gửi thông báo, xử lý sự kiện | Tạo queue, lag và nhu cầu phục hồi |
| Tác vụ nặng | Báo cáo, export, truy vấn tổng hợp | Có thể chiếm CPU, memory, I/O và connection |
| Quản trị | Cập nhật cấu hình, quản lý tài khoản | Ít lưu lượng nhưng có thể ảnh hưởng rộng |

Luồng ít xảy ra vẫn có thể cần kiểm thử nếu sai sót gây hậu quả lớn. Tỷ trọng trong workload không đồng nghĩa với mức độ quan trọng của rủi ro.

## 3. Chọn operation mix

Operation mix là tỷ lệ tương đối giữa các loại thao tác trong workload. Với một profile request-based, tổng tỷ lệ các nhóm thao tác thường bằng 100%.

Ví dụ minh họa cho một API thương mại:

| Loại thao tác | Tỷ lệ request | Vai trò |
|---|---:|---|
| Xem danh sách và chi tiết | 45% | Đọc dữ liệu thường xuyên |
| Tìm kiếm và lọc | 20% | Truy vấn có điều kiện |
| Đọc giỏ hàng và trạng thái đơn | 15% | Đọc dữ liệu theo người dùng |
| Cập nhật giỏ hoặc hồ sơ | 10% | Ghi dữ liệu |
| Tạo checkout | 5% | Giao dịch nghiệp vụ quan trọng |
| Báo cáo hoặc tác vụ tổng hợp | 5% | Tải đọc nặng hoặc xử lý nền |
| **Tổng** | **100%** | |

Các tỷ lệ này chỉ là ví dụ để minh họa cách lập bảng. Workload thực tế cần dựa trên log, analytics, trace, số liệu sản phẩm hoặc dự báo nhu cầu đã được thống nhất.

### 3.1. Tính tỷ lệ từ dữ liệu sử dụng

Nếu có số lượt thao tác theo loại trong một khoảng thời gian, tỷ lệ của thao tác i được tính:

\[
\text{Mix}_i =
\frac{\text{số thao tác loại }i}
{\text{tổng số thao tác đủ điều kiện}}
\times 100\%
\]

Ví dụ, trong một giờ có 36.000 request đọc, 12.000 request tìm kiếm và 12.000 request ghi. Tổng là 60.000 request; operation mix tương ứng là 60%, 20% và 20%.

Khi tính mix, cần xác định rõ dữ liệu có bao gồm retry, health check, bot, synthetic probe và traffic nội bộ hay không. Nếu mục tiêu là mô phỏng tải người dùng, các request hạ tầng có thể được tách riêng. Nếu mục tiêu là kiểm tra tải thật lên dependency, retry và background call cần được tính trong profile thành phần.

### 3.2. Phân biệt tỷ lệ request và tỷ lệ giao dịch

Một checkout có thể gọi inventory, payment, order và outbox. Nếu tính từng lời gọi như một thao tác ngang hàng, operation mix sẽ phóng đại số lần xuất hiện của giao dịch nghiệp vụ. Nên duy trì hai bảng:

- **Journey/transaction mix:** tỷ lệ hành trình hoặc giao dịch nghiệp vụ.
- **Request/operation mix:** tỷ lệ lời gọi kỹ thuật phát sinh từ các hành trình.

Ví dụ, 5% journey là checkout nhưng mỗi checkout tạo trung bình 4 request nội bộ. Tải ở các dependency checkout có thể chiếm tỷ lệ lớn hơn 5% tổng request.

### 3.3. Không gộp các thao tác có đặc tính khác nhau

Hai endpoint cùng là GET có thể có chi phí rất khác. Đọc một bản ghi theo khóa chính thường khác với tìm kiếm toàn văn, lọc nhiều điều kiện hoặc tạo báo cáo. Tách nhóm theo đặc tính xử lý khi điều đó ảnh hưởng đến CPU, I/O, cache, lock hoặc latency.

Ngược lại, không cần tạo một nhóm riêng cho mọi URL nếu chúng có cùng hành vi và cùng chi phí. Mục tiêu là operation mix đủ chi tiết để giải thích tải, nhưng không phức tạp đến mức không thể quản lý.

## 4. Chọn tốc độ và hình dạng tải

Operation mix mô tả thành phần lưu lượng; workload shape mô tả lưu lượng thay đổi theo thời gian.

Các dạng thường dùng:

| Dạng tải | Mô tả | Mục đích |
|---|---|---|
| Steady | Lưu lượng ổn định trong một khoảng | Đo baseline và năng lực duy trì |
| Ramp-up | Tăng dần theo các bậc hoặc đường dốc | Tìm điểm bắt đầu suy giảm |
| Spike | Tăng đột ngột trong thời gian ngắn | Kiểm tra khả năng hấp thụ burst |
| Burst-and-recover | Tăng tải rồi giảm về mức nền | Đo backlog và thời gian phục hồi |
| Soak | Giữ tải đại diện trong thời gian dài | Phát hiện rò rỉ và suy giảm tích lũy |
| Seasonal/periodic | Tải thay đổi theo giờ, ngày hoặc chu kỳ | Mô phỏng nhịp sử dụng thực tế |
| Stress | Tăng vượt mức dự kiến có kiểm soát | Tìm giới hạn và hành vi khi quá tải |

Một hệ thống có thể đạt SLO ở steady load nhưng không phục hồi tốt sau spike. Một hệ thống có thể xử lý spike nhưng memory tăng dần trong soak test. Vì vậy, cần profile riêng cho từng câu hỏi.

### 4.1. Arrival rate và concurrency

Arrival rate là tốc độ công việc mới bắt đầu, ví dụ 200 giao dịch/giây. Concurrency là số công việc đang diễn ra cùng lúc. Hai đại lượng liên quan nhưng không giống nhau.

Trong hệ thống ổn định, định luật Little có thể dùng để ước tính số công việc đang xử lý:

\[
L = \lambda W
\]

Trong đó:

- \(L\) là số công việc trung bình trong hệ thống.
- \(\lambda\) là tốc độ đến trung bình.
- \(W\) là thời gian trung bình một công việc ở trong hệ thống.

Ví dụ, nếu có 100 request/giây và thời gian xử lý trung bình là 0,2 giây, số request trung bình đang trong hệ thống xấp xỉ 20. Khi latency tăng lên 2 giây mà arrival rate giữ nguyên, số request đang chờ hoặc xử lý có thể tăng lên khoảng 200. Đây là lý do dependency chậm có thể làm pool và bộ nhớ tăng nhanh.

### 4.2. Closed model và open model

- **Closed workload:** số người dùng ảo hoặc worker cố định gửi request tiếp theo sau khi request trước hoàn tất và có thể có think time. Khi hệ thống chậm, tốc độ phát request tự giảm.
- **Open workload:** request được phát theo lịch arrival rate đã định, ít phụ thuộc thời gian phản hồi trước đó. Khi hệ thống chậm, tải đến vẫn tiếp tục theo profile.

Closed model phù hợp khi mô phỏng một nhóm người dùng có số lượng phiên tương đối cố định. Open model phù hợp khi cần kiểm tra hệ thống trước một tốc độ đến bên ngoài ổn định, chẳng hạn webhook hoặc sự kiện từ hệ thống khác.

Nếu dùng closed model cho tình huống mà arrival rate thực tế không giảm khi server chậm, bài test có thể đánh giá thấp mức quá tải. Nếu dùng open model nhưng generator không đủ năng lực phát tải, arrival rate thực tế sẽ thấp hơn mục tiêu. Cần đo cả offered load và achieved load.

### 4.3. Think time và pacing

Think time mô phỏng khoảng nghỉ giữa các hành động của người dùng. Pacing điều chỉnh thời điểm bắt đầu các vòng thao tác. Nếu bỏ think time, workload có thể biến một hành trình người dùng thành vòng lặp API liên tục, tạo tải không thực tế.

Không đặt think time cố định cho mọi thao tác nếu người dùng thực tế có phân bố khác nhau. Có thể dùng phân phối hoặc profile theo loại hành trình, nhưng phải lưu seed hoặc cách sinh ngẫu nhiên để tái lập.

## 5. Chọn data mix theo phân bố thực tế

Data mix mô tả loại, kích thước và phân bố dữ liệu mà workload truy cập. Một tập dữ liệu chỉ có vài bản ghi hoặc các bản ghi giống hệt nhau thường không đại diện cho production.

Các chiều cần xem xét:

- **Kích thước dữ liệu:** số bản ghi, dung lượng bảng, kích thước object hoặc payload.
- **Cardinality:** số lượng giá trị khác nhau của một thuộc tính hoặc khóa.
- **Phân bố:** dữ liệu đồng đều, lệch, theo nhóm hoặc theo tenant.
- **Working set:** phần dữ liệu được truy cập thường xuyên trong khoảng thời gian quan sát.
- **Hot keys:** một số khóa hoặc thực thể nhận tỷ lệ truy cập lớn.
- **Quan hệ:** khóa ngoại, số bản ghi con trên mỗi bản ghi cha và tính liên kết.
- **Tuổi dữ liệu:** dữ liệu mới, cũ, hết hạn hoặc thay đổi thường xuyên.
- **Kích thước payload:** nhỏ, trung bình, lớn và các trường hợp biên.

Ví dụ, một ứng dụng có 1 triệu tài khoản nhưng 10% tài khoản tạo ra 80% lưu lượng. Nếu test chọn tài khoản đồng đều, nó có thể bỏ lỡ hot key và contention. Nếu chỉ dùng một tài khoản, kết quả lại phóng đại mức tập trung. Cần mô hình hóa độ lệch theo số liệu thực tế hoặc một giả thuyết được nêu rõ.

### 5.1. Working set và cache

Working set là phần dữ liệu có khả năng được truy cập trong một khoảng thời gian. Nếu working set nhỏ hơn nhiều so với cache, hit ratio có thể rất cao. Nếu working set lớn hơn cache hoặc thay đổi liên tục, cache miss tăng và tải database tăng.

Một workload có thể cần nhiều profile:

- Working set nhỏ, truy cập lặp lại để kiểm tra cache hit.
- Working set lớn hơn cache để kiểm tra miss và eviction.
- Dữ liệu nóng thay đổi liên tục để kiểm tra invalidation.
- Phân bố lệch để kiểm tra hot key và cache stampede.

Hit ratio cần được đọc cùng freshness. Cache hit cao nhưng trả dữ liệu cũ vượt giới hạn không phải kết quả tốt.

### 5.2. Cardinality và chỉ mục

Truy vấn trên trường có ít giá trị khác nhau có thể có hành vi khác truy vấn trên trường có hàng triệu giá trị duy nhất. Cardinality ảnh hưởng đến index, phân vùng, selectivity và kế hoạch truy vấn.

Khi chọn data mix, hãy tạo dữ liệu đủ đa dạng để kiểm tra:

- Khóa duy nhất và khóa trùng hợp lệ.
- Phân bố giá trị phổ biến và hiếm.
- Bản ghi có nhiều quan hệ con.
- Trường nullable hoặc tùy chọn theo hợp đồng.
- Payload có kích thước khác nhau.
- Truy vấn trả ít kết quả và nhiều kết quả.

### 5.3. Hot key và tenant skew

Hot key xảy ra khi một số khóa nhận phần lớn truy cập hoặc cập nhật. Nó có thể gây lock contention, partition skew, cache hotspot hoặc một consumer xử lý quá nhiều message.

Tenant skew xảy ra khi các tenant có kích thước hoặc lưu lượng khác nhau. Nếu chỉ test một tenant trung bình, hệ thống có thể không bộc lộ vấn đề do tenant lớn hoặc tenant có burst riêng.

Có thể phân tầng tenant thành nhóm nhỏ, trung bình và lớn; sau đó chọn tỷ trọng phù hợp. Không đưa ID tenant thật hoặc dữ liệu nhận diện vào fixture nếu không cần thiết.

## 6. Kết hợp operation mix và data mix

Operation mix và data mix cần được thiết kế cùng nhau. Một thao tác đọc có thể truy cập dữ liệu nóng hoặc lạnh; một thao tác ghi có thể cập nhật bản ghi đơn lẻ hoặc thực thể có nhiều quan hệ.

Ví dụ profile minh họa:

| Operation | Tỷ lệ thao tác | Data mix liên quan | Điều cần quan sát |
|---|---:|---|---|
| Đọc danh sách | 35% | Nhiều người dùng, phân trang, dữ liệu cũ và mới | Cache, index, latency |
| Tìm kiếm | 20% | Cardinality cao, từ khóa phổ biến và hiếm | Query plan, CPU, p95/p99 |
| Xem chi tiết | 20% | Hot entity và entity ít truy cập | Cache hotspot, read replica |
| Cập nhật hồ sơ/giỏ | 10% | Cập nhật cùng khóa và khóa phân tán | Lock, write latency, conflict |
| Tạo đơn | 10% | Nhiều mặt hàng, tồn kho khác nhau, idempotency key | Transaction, dependency, side effect |
| Báo cáo | 5% | Tập dữ liệu lớn, khoảng thời gian khác nhau | I/O, memory, query duration |
| **Tổng** | **100%** | | |

Tỷ lệ ở bảng là ví dụ, không phải chuẩn cho mọi ứng dụng. Cần điều chỉnh theo dữ liệu sử dụng. Một bài test reliability có thể dùng operation mix giống bình thường để đo impact, rồi tạo profile khác có nhiều thao tác ghi hoặc nhiều tenant lớn để kiểm tra rủi ro cụ thể.

## 7. Xây dựng workload profile có thể tái lập

Một workload profile cần được mô tả đủ rõ để một người khác có thể chạy lại và hiểu kết quả. Các trường nên có:

| Trường | Nội dung |
|---|---|
| Profile ID | Tên hoặc mã phiên bản workload |
| Mục tiêu | Baseline, capacity, soak, overload, fault injection hay recovery |
| User journeys | Các hành trình và tỷ trọng |
| Operation mix | Tỷ lệ từng thao tác và đơn vị đếm |
| Arrival pattern | Steady, ramp, spike, periodic hoặc burst |
| Target rate | Request/giây hoặc transaction/giây |
| Concurrency | Số user/worker đồng thời nếu dùng closed model |
| Think time | Khoảng nghỉ hoặc phân phối |
| Data volume | Số bản ghi, dung lượng và kích thước payload |
| Data distribution | Hot key, tenant skew, cardinality và working set |
| State behavior | Tỷ lệ đọc/ghi, cập nhật, retry và side effect |
| Duration | Thời gian warm-up, đo và hậu kiểm |
| Random seed | Seed hoặc quy tắc sinh dữ liệu ngẫu nhiên |
| Environment | Phiên bản ứng dụng, dependency, topology và cấu hình |
| Success criteria | SLI/SLO, latency, queue, resource và data checks |

Ví dụ YAML minh họa:

~~~yaml
profile:
  id: checkout-mixed-workload-v1
  purpose: reliability-baseline
  arrival:
    model: open
    target_transactions_per_second: 120
    shape: steady
  operations:
    - name: browse
      ratio: 0.40
    - name: search
      ratio: 0.20
    - name: view_order
      ratio: 0.15
    - name: update_cart
      ratio: 0.10
    - name: checkout
      ratio: 0.10
    - name: report
      ratio: 0.05
  data:
    entity_count: 500000
    working_set_ratio: 0.20
    hot_key_ratio: 0.05
    tenant_sizes: [small, medium, large]
    payload_classes: [small, medium, large]
  duration:
    warmup: 5m
    measurement: 30m
    post_check: 10m
~~~

Đây là cấu trúc minh họa, không phải schema bắt buộc của một công cụ. Các con số phải được thay bằng dữ liệu có căn cứ và được điều chỉnh để phù hợp với năng lực môi trường thử.

### 7.1. Kiểm tra tính nhất quán của profile

Trước khi chạy:

- Tổng operation ratio phải bằng 1 hoặc 100% theo quy ước.
- Đơn vị target rate phải rõ là request hay transaction.
- Data fixture phải có đủ loại bản ghi mà thao tác cần.
- Các thao tác ghi phải có quy tắc reset hoặc dữ liệu mới để tránh cạn fixture.
- Profile không được tạo tải vượt năng lực của chính load generator.
- Random seed và version dữ liệu phải được lưu.

## 8. Chọn dữ liệu cho thao tác đọc

Workload đọc cần phản ánh tỷ lệ cache hit/miss, mức độ tập trung dữ liệu và độ phức tạp truy vấn.

Một profile đọc có thể phân chia:

- Đọc dữ liệu nóng thường xuyên.
- Đọc dữ liệu lạnh hoặc ít truy cập.
- Đọc danh sách với phân trang đầu và sâu.
- Tìm kiếm từ khóa phổ biến và hiếm.
- Truy vấn lọc có selectivity cao và thấp.
- Đọc dữ liệu có nhiều quan hệ hoặc payload lớn.

Không nên luôn đọc cùng một ID vì cache có thể giữ dữ liệu đó trong bộ nhớ và che chi phí truy vấn thực. Cũng không nên chọn ID hoàn toàn ngẫu nhiên nếu production có phân bố hot key rõ. Hãy tạo một phân phối hỗn hợp, chẳng hạn phần lớn truy cập tập trung vào một nhóm nhỏ khóa và phần còn lại phân tán, dựa trên số liệu sử dụng.

Với pagination, cần kiểm tra cả trang đầu và trang sâu. Truy vấn trang sâu có thể phải bỏ qua nhiều bản ghi hoặc dùng kế hoạch khác, làm tăng latency và I/O.

## 9. Chọn dữ liệu cho thao tác ghi

Thao tác ghi có thể gây lock, index update, log growth, replication traffic và message phát sinh. Data mix cần thể hiện:

- Ghi vào các khóa khác nhau để đo throughput tổng thể.
- Nhiều worker cập nhật cùng thực thể để kiểm tra contention.
- Ghi vào tenant lớn và nhỏ.
- Payload có kích thước khác nhau.
- Giao dịch có nhiều bản ghi liên quan.
- Retry cùng idempotency key và retry với key mới.
- Giao dịch bị hủy hoặc lỗi ở các điểm khác nhau.

Nếu mọi request ghi đều tạo dữ liệu mới, database có thể tăng dung lượng trong suốt bài test. Cần quy định số lượng fixture, tốc độ tạo dữ liệu, cleanup và giới hạn dung lượng. Với soak test, phải dự kiến dữ liệu tăng trong thời gian chạy để không nhầm disk full do thiết kế test với lỗi ngoài dự kiến.

### 9.1. Idempotency và dữ liệu trùng

Khi test retry, dùng ID và idempotency key để xác định một thao tác logic. Cần có trường hợp:

- Cùng key, cùng payload: kết quả phải nhất quán theo hợp đồng.
- Cùng key, payload khác: phải xử lý theo quy tắc xung đột đã định nghĩa.
- Key mới: tạo giao dịch logic mới.
- Timeout sau commit: client tra cứu hoặc retry mà không tạo side effect trùng.

Không xóa các bản ghi trùng trước khi kiểm tra; chúng có thể là bằng chứng của lỗi. Ghi lại ID, timestamp và quan hệ giữa request/attempt để đối soát.

## 10. Kích thước dữ liệu và vòng đời dữ liệu

Dataset cần đủ lớn để tạo hành vi gần với hệ thống mục tiêu. Tuy nhiên, số lượng bản ghi lớn không tự động làm workload thực tế hơn. Cần xét:

- Kích thước tổng thể của bảng hoặc object store.
- Kích thước working set.
- Số lượng partition hoặc shard.
- Kích thước index và mức độ phân mảnh.
- Tỷ lệ dữ liệu mới, cũ và hết hạn.
- Tỷ lệ bản ghi có quan hệ con.
- Tốc độ dữ liệu tăng trong bài test.

Một database có 10 triệu bản ghi nhưng bài test chỉ truy cập 100 bản ghi có thể chủ yếu đo cache của working set nhỏ. Nếu production có working set lớn hơn memory, cần tạo dataset và phân phối truy cập phù hợp.

Với dữ liệu theo thời gian, nên tạo nhiều khoảng tuổi: mới tạo, gần hết hạn, cũ và dữ liệu lịch sử. Điều này giúp kiểm tra partition theo thời gian, retention, TTL và truy vấn theo range.

### 10.1. Data lifecycle

Định nghĩa rõ dữ liệu được tạo, đọc, cập nhật, hết hạn và xóa khi nào. Ví dụ, event có retention 7 ngày; session có TTL 30 phút; đơn hàng được giữ lâu dài. Một workload dài hạn cần tạo dữ liệu theo lifecycle để kiểm tra cleanup và tăng trưởng, thay vì chỉ ghi mãi mà không xóa.

Nếu test xóa dữ liệu, dùng fixture có thể tái tạo và xác minh phạm vi xóa. Không dùng dữ liệu thật hoặc tài nguyên dùng chung nếu cleanup có thể ảnh hưởng người khác.

## 11. Tạo dữ liệu thử an toàn và có thể đối soát

Dữ liệu thử phải đủ thực tế về cấu trúc và phân bố, nhưng không cần chứa thông tin cá nhân thật. Có thể dùng dữ liệu tổng hợp hoặc dữ liệu đã được khử nhận diện theo quy trình được phép.

Nguyên tắc:

- Tạo ID duy nhất cho experiment, tenant, transaction và event.
- Duy trì quan hệ khóa ngoại và bất biến nghiệp vụ.
- Ghi seed và version fixture.
- Không đưa secret, token hoặc dữ liệu nhạy cảm vào payload/log.
- Tách dữ liệu giữa các worker chạy song song.
- Có manifest để biết tập dữ liệu nào đã được tạo.
- Có quy trình cleanup sau khi lưu bằng chứng.

Với dữ liệu tổng hợp, tránh tạo phân bố quá đều nếu production có skew. Có thể sinh phân bố theo nhóm, nhưng cần lưu tham số và seed để tái lập. Không dùng một vài bản ghi giống hệt nhau cho tất cả request nếu mục tiêu là đo index, cache hoặc contention.

## 12. Workload theo mục tiêu kiểm thử độ tin cậy

Một operation mix có thể thay đổi theo giả thuyết cần kiểm tra. Không nhất thiết dùng một profile duy nhất cho mọi bài test.

| Mục tiêu | Workload nên nhấn mạnh | Data mix cần chú ý |
|---|---|---|
| Baseline | Tỷ lệ thao tác gần với sử dụng bình thường | Dataset, working set và tenant đại diện |
| Capacity | Tăng dần arrival rate và concurrency | Hot key, truy vấn nặng, payload lớn |
| Soak | Tải ổn định trong thời gian dài | Dữ liệu tăng theo lifecycle, TTL và retention |
| Overload | Burst hoặc arrival rate vượt năng lực | Ghi đồng thời, queue, hot key và payload lớn |
| Dependency fault | Giữ mix nghiệp vụ trong khi một dependency chậm/lỗi | Các entity cần dependency đó và giao dịch có side effect |
| Failover | Tải đọc/ghi đang diễn ra trong lúc chuyển đổi | Dữ liệu đã commit, giao dịch chưa rõ kết quả, sequence |
| Recovery | Traffic mới cộng backlog hoặc replay | Event cũ/mới, duplicate, dữ liệu cần đối soát |

### 12.1. Baseline

Baseline cần có operation mix và data mix đại diện, tải đủ ổn định để đo error rate, latency, queue và resource. Lưu profile, dataset version và môi trường cùng kết quả. Baseline chỉ có ý nghĩa so sánh nếu các lần chạy giữ được điều kiện tương đương hoặc ghi rõ khác biệt.

### 12.2. Soak test

Soak test cần giữ workload đủ lâu để quan sát xu hướng. Theo dõi data growth, memory, connection, file descriptor, queue age, retry và disk. Nếu profile chỉ đọc một tập dữ liệu nhỏ không thay đổi, nó có thể bỏ qua vấn đề phát sinh khi dữ liệu tăng hoặc cache churn.

### 12.3. Overload

Overload nên tăng tải theo các bậc có kiểm soát. Có thể tăng tỷ lệ ghi, tìm kiếm nặng hoặc request trên hot key để xác định nguồn bão hòa. Ghi lại offered rate, achieved rate, rejected rate, latency và queue. Sau khi giảm tải, tiếp tục chạy profile recovery để đo khả năng xả backlog.

### 12.4. Fault injection và failover

Giữ workload có giao dịch đủ quan trọng để quan sát side effect và dữ liệu. Khi dependency lỗi, ghi request/transaction ID và trạng thái trước, trong, sau fault. Với database failover, workload cần có cả đọc và ghi; chỉ gửi health check không chứng minh giao dịch thực sự tiếp tục được.

### 12.5. Recovery

Recovery profile cần mô phỏng traffic mới cùng công việc tồn đọng. Nếu chỉ dừng producer khi consumer phục hồi, bài test có thể đánh giá quá cao năng lực xả queue. Cần xác định arrival rate mới, backlog ban đầu, tốc độ xử lý và thời hạn hoàn tất.

## 13. Tránh sai lệch do load generator

Load generator cũng là một thành phần của phép đo. Nếu CPU hoặc network của generator chạm giới hạn, achieved load sẽ thấp hơn target và hệ thống được kiểm tra có thể trông khỏe hơn thực tế.

Theo dõi:

- CPU, memory, network và số worker của generator.
- Offered request rate so với achieved request rate.
- Số request chưa phát hoặc bị bỏ lỡ.
- Connection reuse và giới hạn socket.
- Thời gian tạo payload và xử lý response.
- Coordinated omission trong cách đo latency.

Coordinated omission xảy ra khi generator chỉ gửi request tiếp theo sau khi request trước hoàn tất, khiến thời gian hệ thống bị chậm làm giảm số mẫu được gửi đúng lúc. Kết quả latency có thể đánh giá thấp mức độ ảnh hưởng của một hệ thống đang chậm. Chọn open/closed model theo mục tiêu, kiểm tra khả năng phát tải và dùng công cụ đo latency phù hợp.

Không coi target rate trong cấu hình là tải thực tế. Báo cáo phải ghi offered load và achieved load. Nếu hai giá trị khác đáng kể, cần điều tra generator hoặc giới hạn kết nối trước khi kết luận về service.

## 14. Xác minh operation mix và data mix trước khi chạy

Trước bài test chính, chạy một vòng nhỏ để xác minh:

1. Mỗi loại thao tác được phát đúng tỷ lệ dự kiến.
2. Tổng tỷ lệ operation mix bằng 100% theo đơn vị đã chọn.
3. Các journey tạo đúng số request nội bộ như dự kiến.
4. Dataset có đủ bản ghi và phân bố đã khai báo.
5. Hot key, tenant skew, payload size và working set thực tế gần profile.
6. Các thao tác ghi không làm cạn fixture ngoài dự kiến.
7. ID và correlation cho phép nối request, transaction, event và dữ liệu.
8. Load generator đạt offered rate và không bị bão hòa.
9. Metrics ghi nhận đúng operation name, kết quả và latency.
10. Cleanup hoặc reset có thể đưa môi trường về trạng thái xác định.

Nên xuất một báo cáo phân phối thực tế sau warm-up. Ví dụ, nếu profile đặt 10% checkout nhưng chỉ đạt 2%, có thể do dữ liệu fixture thiếu tồn kho, generator bị giới hạn hoặc hành trình trước đó không hoàn tất. Không nên bắt đầu đo reliability cho đến khi biết nguyên nhân.

## 15. Phân tích kết quả theo từng loại thao tác và dữ liệu

Chỉ số tổng thể có thể che một nhóm thao tác bị ảnh hưởng. Báo cáo nên phân đoạn theo:

- Operation hoặc journey.
- Read/write và loại truy vấn.
- Tenant size hoặc nhóm người dùng.
- Hot key và cold key.
- Payload class.
- Region, instance hoặc dependency.
- Version ứng dụng.
- Giai đoạn baseline, impact, mitigation và recovery.

Ví dụ, p95 tổng thể có thể vẫn đạt vì 80% request là đọc cache nhanh, trong khi 10% thao tác ghi đang timeout. Hoặc error rate tổng thể thấp nhưng mọi checkout của tenant lớn đều thất bại. Phân đoạn giúp nhận diện rủi ro mà số liệu tổng không thể hiện.

Không phân đoạn metric bằng ID cá nhân tùy ý nếu tạo cardinality cao. Dùng nhóm hữu hạn như operation, tenant tier, payload class hoặc region. Các ID cụ thể phù hợp hơn với log và trace có kiểm soát.

## 16. Ví dụ hoàn chỉnh: workload cho checkout và tra cứu đơn hàng

Giả sử một ứng dụng có các hành trình chính: xem sản phẩm, tìm kiếm, tạo checkout và tra cứu đơn. Nhóm cần tạo baseline rồi thử payment provider chậm và consumer bị dừng.

### 16.1. Operation mix minh họa

| Hành trình | Tỷ lệ journey | Thao tác chính |
|---|---:|---|
| Xem sản phẩm | 45% | Đọc danh mục và chi tiết |
| Tìm kiếm | 25% | Tìm kiếm, lọc và phân trang |
| Tra cứu đơn | 20% | Đọc trạng thái và lịch sử |
| Checkout | 10% | Kiểm tra tồn kho, thanh toán và tạo đơn |
| **Tổng** | **100%** | |

Các journey có thể phát sinh nhiều request. Profile phải mô tả số lời gọi dự kiến và phân bố latency, retry của từng dependency. Không lấy tỷ lệ journey làm tỷ lệ request nếu chưa quy đổi.

### 16.2. Data mix minh họa

- 500.000 sản phẩm, trong đó một nhóm nhỏ được truy cập thường xuyên.
- 100.000 tài khoản thử, chia theo nhóm tenant nhỏ, trung bình và lớn.
- Giỏ hàng có 1–10 mặt hàng, với một số trường hợp payload lớn hơn.
- Đơn hàng có nhiều trạng thái và lịch sử sự kiện.
- Tồn kho gồm sản phẩm còn nhiều, gần hết và hết hàng.
- Một phần giao dịch sử dụng cùng hot key để kiểm tra contention.

Các số lượng trên là ví dụ. Khi áp dụng, cần điều chỉnh theo quy mô và phân bố thực tế của hệ thống.

### 16.3. Các profile kiểm thử

| Profile | Thay đổi so với baseline | Mục tiêu |
|---|---|---|
| Baseline | Mix đại diện, arrival rate ổn định | Ghi SLI, latency, queue và tài nguyên |
| Write-heavy | Tăng tỷ lệ checkout/cập nhật | Kiểm tra lock, database và side effect |
| Hot-key | Tập trung một phần cập nhật vào nhóm khóa nóng | Kiểm tra contention và partition skew |
| Payment fault | Giữ mix, làm payment chậm | Đo impact, timeout, pending và retry |
| Consumer recovery | Dừng consumer, tiếp tục phát event có giới hạn, sau đó khởi động lại | Đo backlog và thời gian hội tụ |

### 16.4. Bằng chứng cần lưu

- Profile ID, seed, dataset version và tỷ lệ thao tác thực tế.
- Offered rate, achieved rate, concurrency và think time.
- Error rate, p50/p95/p99 theo journey.
- Queue depth, oldest age, ingress/completion và dead-letter.
- CPU, memory, pool wait, database latency và dependency latency.
- Transaction ID, idempotency key, event ID và trạng thái cuối.
- Timeline fault, impact, mitigation, service restored và recovery complete.
- Kết quả đối soát sau phục hồi.

## 17. Mẫu workload profile và checklist

Trước khi chạy, hãy hoàn thiện bản mô tả ngắn:

| Hạng mục | Câu hỏi cần trả lời |
|---|---|
| Mục tiêu | Đo baseline, capacity, soak, overload, fault hay recovery? |
| Journey mix | Tỷ lệ từng hành trình nghiệp vụ là bao nhiêu? |
| Operation mix | Tỷ lệ request logic hoặc attempt được tính thế nào? |
| Arrival | Open hay closed model, target rate và shape ra sao? |
| Concurrency | Số phiên hoặc worker đồng thời? |
| Think time | Khoảng nghỉ giữa thao tác? |
| Data volume | Có bao nhiêu bản ghi và tổng dung lượng? |
| Distribution | Working set, hot key, cardinality, tenant skew và payload? |
| State | Tỷ lệ đọc/ghi, retry, side effect và dữ liệu tăng? |
| Duration | Warm-up, measurement và post-check? |
| Reproducibility | Seed, version, cấu hình và environment ID? |
| Acceptance | SLI/SLO, queue, resource và data integrity criteria? |

Checklist:

- [ ] Operation mix được suy ra từ journey hoặc dữ liệu sử dụng có căn cứ.
- [ ] Tách tỷ lệ journey, transaction, request và attempt.
- [ ] Tổng tỷ lệ các nhóm thao tác đúng theo đơn vị đo.
- [ ] Các thao tác có chi phí khác nhau được phân nhóm hợp lý.
- [ ] Arrival rate, concurrency, think time và workload shape được định nghĩa.
- [ ] Chọn open/closed model phù hợp với hành vi cần mô phỏng.
- [ ] Data mix có kích thước, cardinality, working set và skew phù hợp.
- [ ] Có hot key, tenant lớn và payload lớn nếu chúng thuộc rủi ro cần kiểm tra.
- [ ] Dữ liệu có ID, seed, version và quan hệ nghiệp vụ nhất quán.
- [ ] Tỷ lệ ghi, retry, side effect và data growth được dự kiến.
- [ ] Load generator đủ năng lực và ghi offered/achieved rate.
- [ ] Kết quả có thể phân đoạn theo operation và nhóm dữ liệu.
- [ ] Có profile riêng cho baseline, soak, overload, fault và recovery khi cần.
- [ ] Tiêu chí đạt, đối soát và cleanup được xác định trước.

Chọn đúng tỷ lệ thao tác và dữ liệu giúp workload phản ánh cách hệ thống được sử dụng, đồng thời làm lộ những rủi ro mà một bài test chỉ lặp request đơn giản có thể bỏ qua. Operation mix cho biết hệ thống làm gì; data mix cho biết thao tác diễn ra trên dữ liệu nào; arrival pattern cho biết chúng đến theo nhịp ra sao. Khi ba phần được định nghĩa và tái lập, baseline và các thử nghiệm lỗi có thể so sánh được, còn kết luận về độ tin cậy có cơ sở rõ ràng hơn.
