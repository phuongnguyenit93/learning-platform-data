# Phân tích độ trễ theo phân vị và theo nhóm người dùng

Dashboard checkout cho thấy **p95 toàn hệ thống chỉ 180 ms**, thấp hơn ngưỡng cảnh báo 400 ms. Tuy nhiên, khách hàng thanh toán bằng thẻ tại một vùng vẫn phải chờ **2,5 giây** cho mỗi thao tác. Khi tổng hợp tất cả request, nhóm này chỉ chiếm vài phần trăm lưu lượng nên biến mất khỏi bức tranh p95. Nếu Incident Commander (IC) tuyên bố dịch vụ đã khỏe chỉ vì biểu đồ tổng màu xanh, tổ chức có thể bỏ sót một sự cố ảnh hưởng nghiêm trọng đến một nhóm người dùng cụ thể.

Để tránh sai lầm đó, cần **đọc phân bố độ trễ** thay vì một giá trị trung bình, đồng thời **phân tách theo những nhóm người dùng và hành trình nghiệp vụ có ý nghĩa**. Phân tích này phải được kết hợp với số lượng mẫu, tỷ lệ thất bại, timeout và kết quả giao dịch thực tế.

Bài học thuộc chương **Sự cố hiệu năng** trong module **DEVOPS_INCIDENT_MANAGEMENT**. Kiến thức sẽ được đặt trong toàn bộ quy trình quản lý sự cố: phát hiện, xác minh mức ảnh hưởng, phân cấp severity, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông tình huống khẩn cấp, viết postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

**Sau bài học, bạn có thể:**

1. Giải thích chính xác ý nghĩa của **p50, p90, p95, p99**, điểm đo và tập mẫu dùng để tính.
2. Tính phân vị đơn giản, nhận diện **tail latency** và những trường hợp p95 tổng che giấu nhóm người dùng nhỏ.
3. Chọn nhóm phân tích theo vùng, tenant, thiết bị, phiên bản, loại giao dịch hoặc phương thức thanh toán mà không tạo nhãn có số lượng giá trị quá lớn.
4. Phân biệt thay đổi hiệu năng thật với **thay đổi cơ cấu lưu lượng**, mẫu quá ít, thiếu telemetry và request timeout không được ghi vào histogram.
5. Viết truy vấn/thiết kế dashboard tham khảo, triage sự cố theo phân đoạn và chỉ xác nhận phục hồi sau khi kiểm tra **toàn bộ nhóm từng bị ảnh hưởng**.

## 1. Độ trễ và phân vị trả lời điều gì?

**Latency** là khoảng thời gian từ một điểm bắt đầu đến một điểm kết thúc được định nghĩa cho một request hoặc thao tác. Chẳng hạn, với checkout, có thể đo từ lúc client gửi yêu cầu cho đến khi nhận được kết quả, hoặc từ lúc gateway nhận HTTP request cho đến khi trả response. Hai khoảng này **không luôn giống nhau**.

Khi đo nhiều request, một con số trung bình không diễn đạt được phân bố. Ví dụ 99 giao dịch mất 100 ms nhưng một giao dịch mất 10 giây: phần lớn khách hàng rất nhanh, còn người gặp request chậm có thể coi dịch vụ không sử dụng được.

**Phân vị (percentile/quantile)** mô tả một ngưỡng trong phân bố dữ liệu quan sát:

| Phân vị | Cách đọc thông thường | Dùng để nhìn |
|---|---|---|
| **p50 / median** | Khoảng 50% mẫu có latency không vượt quá ngưỡng p50. | Trải nghiệm điển hình của phần giữa phân bố. |
| **p90** | Khoảng 90% mẫu không vượt quá ngưỡng p90. | Nhóm request chậm hơn mức phổ biến. |
| **p95** | Khoảng 95% mẫu không vượt quá ngưỡng p95. | Đuôi chậm, thường hữu ích khi theo dõi dịch vụ tương tác. |
| **p99** | Khoảng 99% mẫu không vượt quá ngưỡng p99. | Nhóm rất chậm, có thể nhạy với stall, timeout và sample nhỏ. |
| **Maximum** | Thời gian lớn nhất quan sát được. | Ngoại lệ cực đoan; dễ dao động và phụ thuộc kích thước mẫu. |

Nếu **p95 = 800 ms**, cách hiểu đúng là *ngưỡng phân vị thứ 95 trong tập mẫu được đo khoảng 800 ms*. Không có nghĩa **mọi** request chậm nhất mất 800 ms; nhóm còn lại có thể chậm hơn nhiều. Nó cũng không trực tiếp nói “95% người dùng hài lòng”, vì một người có thể tạo nhiều request và kết quả có thể là lỗi.

### Phân vị không phải tỷ lệ thành công

Phân vị là thống kê về **thời gian**, còn tỷ lệ thành công là thống kê về **kết quả**. Một dịch vụ trả 503 trong 15 ms có thể có p95 rất thấp nhưng tỷ lệ lỗi cao. Một dịch vụ có p95 chậm nhưng trả thành công đầy đủ vẫn có thể gây ảnh hưởng nếu người dùng bỏ thao tác hoặc vượt deadline.

Vì vậy, trong incident phải đo ít nhất:

- **Thời gian** của request/giao dịch, ghi rõ client hay server, success hay mọi kết quả.
- **Kết quả** thành công, thất bại, timeout, cancellation hoặc đang chờ.
- **Số lượng mẫu** và số người dùng/giao dịch hợp lệ trong từng nhóm.
- **Thời hạn nghiệp vụ**: một giao dịch trả thành công sau 30 giây có thể không còn hữu ích nếu mục tiêu là phản hồi trước 3 giây.

## 2. Cách tính phân vị từ dữ liệu thô

Với một tập số liệu độ trễ, trước tiên sắp xếp các quan sát từ nhỏ đến lớn. Một cách tính đơn giản là **nearest rank**:

\[
r=\lceil p\times n\rceil
\]

Trong đó \(p\) nằm từ 0 đến 1, \(n\) là số mẫu, \(r\) là vị trí 1-based trong dãy đã sắp xếp. Giá trị tại vị trí \(r\) được lấy làm phân vị. Đây là **một quy ước**; các thư viện thống kê có thể nội suy khác, vì thế kết quả ở tập nhỏ có thể không giống hoàn toàn.

### Ví dụ tự tính với 20 request

Giả sử 20 request đã hoàn tất có latency:

| Vị trí sau sắp xếp | Số mẫu | Latency |
|---|---:|---:|
| 1–10 | 10 | 100 ms |
| 11–15 | 5 | 120 ms |
| 16–18 | 3 | 300 ms |
| 19 | 1 | 1.500 ms |
| 20 | 1 | 3.000 ms |

Tính theo nearest rank:

~~~text
p50: ceil(0,50 × 20) = 10  → 100 ms
p90: ceil(0,90 × 20) = 18  → 300 ms
p95: ceil(0,95 × 20) = 19  → 1.500 ms
p99: ceil(0,99 × 20) = 20  → 3.000 ms
~~~

**p50 chỉ 100 ms trong khi p95 là 1,5 giây và p99 là 3 giây.** Nếu chỉ xem median, người trực rất dễ bỏ qua nhóm thao tác bị chậm nghiêm trọng.

Tuy nhiên, **20 mẫu là ít** để đánh giá ổn định một đuôi phân bố: p99 ở đây chính là mẫu lớn nhất. Khi thêm vài request, p99 có thể đổi mạnh. Vì vậy bên cạnh phân vị phải hiển thị **số mẫu, độ dài cửa sổ và tần suất sử dụng thật**.

### Phân vị không cộng và không lấy trung bình trực tiếp

- p95 của pod A và p95 của pod B **không thể cộng rồi chia hai** để có p95 toàn hệ thống.
- p95 của 09:00–09:05 và 09:05–09:10 **không thể lấy trung bình** để coi là p95 của cả 10 phút.
- p95 của hai nhóm người dùng có số request khác nhau **không thể lấy trung bình giản đơn** để đại diện cho mọi request hoặc mọi người dùng.

Muốn tính p95 tổng, cần **phân bố hoặc cấu trúc tổng hợp có thể gộp**: các quan sát gốc, histogram có bucket tương thích hoặc kỹ thuật phác thảo phân bố hỗ trợ hợp nhất với sai số được hiểu rõ.

## 3. p95 toàn hệ thống có thể che giấu một nhóm người dùng

Xét một cửa sổ có **10.000 request thành công** ở cùng endpoint checkout:

| Nhóm | Số request | Phân bố độ trễ giả định | Tình trạng người dùng |
|---|---:|---|---|
| **A — thanh toán thông thường** | 9.500 (95%) | Tất cả không quá **200 ms**. | Phản hồi tốt. |
| **B — thẻ tại vùng A** | 500 (5%) | Tất cả khoảng **2.500 ms**. | Mọi thao tác trong nhóm chậm rõ rệt. |

Theo cách tính nearest rank, quan sát thứ **9.500** trong cả 10.000 request vẫn thuộc nhóm A. Do đó **p95 toàn hệ thống không vượt 200 ms**, dù **100% request của nhóm B mất khoảng 2,5 giây**. p99 tổng có thể phản ánh nhóm B vì đuôi chậm chiếm 5% số request, nhưng nếu nhóm chịu ảnh hưởng chỉ chiếm 0,1% thì **cả p99 tổng cũng có thể không phát hiện được**.

Vì vậy một dashboard tổng màu xanh **không chứng minh mọi phân đoạn dịch vụ đều khỏe**.

~~~mermaid
flowchart LR
    R["10.000 request checkout"] --> A["Nhóm A: 9.500 request<br/>≤ 200 ms"]
    R --> B["Nhóm B: 500 request<br/>≈ 2.500 ms"]
    A --> G["p95 toàn bộ ≤ 200 ms"]
    B --> G
    B --> H["p95 riêng nhóm B ≈ 2.500 ms"]
    G --> I["Cảnh báo tổng có thể không kích hoạt"]
    H --> J["Cần alert/SLI theo cohort"]
~~~

### Vì sao đây là vấn đề quản lý incident?

Nhóm B có thể là một khu vực, phương thức thanh toán hoặc tenant quan trọng. Trong khi IC nhìn p95 chung và đánh **RESOLVED**, toàn bộ người dùng thuộc nhóm B vẫn bị ảnh hưởng. Ngoài độ trễ, nhóm này có thể có **tỷ lệ bỏ checkout** tăng, giao dịch timeout ở client hoặc nhiều lần retry.

**Quy tắc thực hành:** Xem p95 tổng để hiểu xu hướng chung, nhưng **luôn xem các nhóm từng bị ảnh hưởng và những hành trình nghiệp vụ cốt lõi** trước khi quyết định mức độ nghiêm trọng hoặc phục hồi.

## 4. Thay đổi cơ cấu lưu lượng có thể làm phân vị tổng “tốt lên” giả

Một bẫy khó thấy hơn: **p95 tổng giảm dù mọi nhóm đều chậm hơn**. Đây là hiệu ứng tổng hợp do cơ cấu mẫu thay đổi, tương tự nghịch lý Simpson trong phân tích dữ liệu.

Giả sử có hai nhóm với latency đồng nhất trong mỗi nhóm:

| Giai đoạn | Nhóm nhanh A | Nhóm chậm B | p95 tổng (nearest rank) |
|---|---|---|---:|
| **Trước** | 900 request ở **100 ms** | 100 request ở **1.000 ms** | **1.000 ms** |
| **Sau** | 980 request ở **120 ms** | 20 request ở **1.100 ms** | **120 ms** |

Trong cả hai nhóm, độ trễ **đều xấu đi**: A từ 100 → 120 ms; B từ 1.000 → 1.100 ms. Nhưng vì tỷ trọng nhóm B giảm từ 10% xuống 2%, quan sát thứ 950 trên 1.000 request ở giai đoạn sau thuộc nhóm A. p95 tổng vì vậy rơi từ 1.000 xuống 120 ms.

Đây **không phải** bằng chứng mọi nhóm đã cải thiện. Có thể nhóm B ít request hơn vì người dùng đã bỏ thao tác, upstream chặn yêu cầu, hoặc cơ cấu khách hàng tự thay đổi.

### Cách phân tích đúng

1. Giữ **cùng định nghĩa nhóm, endpoint, điểm đo và cách lọc success/error** giữa hai khoảng thời gian.
2. So sánh **p50/p95/p99 của từng nhóm**, cùng số request và số người dùng/giao dịch thực sự.
3. Xem **tỷ trọng lưu lượng** của các nhóm có đổi không; điều tra vì sao nhóm chậm giảm mẫu.
4. Nếu cần hiểu tình trạng tổng trên một cơ cấu cố định, sử dụng **phân tích chuẩn hóa theo trọng số/cohort** với giả định minh bạch; đừng coi nó là phân vị thực tế của traffic mới.
5. Kiểm tra các request **không hoàn tất** và tỷ lệ lỗi, vì một nhóm biến mất khỏi histogram có thể là dấu hiệu xấu hơn, không phải khỏe hơn.

**Đầu ra tốt của điều tra** không chỉ là câu “p95 giảm 88%”, mà là câu “p95 tổng giảm vì nhóm giao dịch chậm giảm tỷ trọng; p95 từng nhóm đều tăng, và nhóm B còn mất nhiều giao dịch hợp lệ”.

## 5. Chọn nhóm người dùng (cohort/segment) theo câu hỏi về tác động

Phân nhóm có giá trị khi giúp trả lời **ai bị ảnh hưởng, vì sao có sự khác nhau và cần kiểm chứng phục hồi ở đâu**. Không nên tạo vô hạn nhãn chỉ để có nhiều biểu đồ.

| Chiều phân nhóm | Câu hỏi phục vụ incident | Rủi ro diễn giải |
|---|---|---|
| **Vùng địa lý / region / zone** | Có một khu vực mạng hoặc dependency đang chậm? | Khu vực do client khai báo có thể khác region backend thực nhận. |
| **Tenant / phân khúc hợp đồng** | Một tenant quan trọng hoặc nhóm khách hàng có bị chậm toàn bộ? | ID tenant có thể có số lượng giá trị quá lớn và nhạy cảm. |
| **Thiết bị / OS / trình duyệt** | Chỉ Android cũ hoặc Safari bị chậm do phía client? | Device mix, phiên bản và mạng có thể đồng biến. |
| **Phiên bản ứng dụng / release / feature flag** | Một bản rollout hoặc nhóm canary bị ảnh hưởng? | Request của người dùng có thể chuyển qua nhiều phiên bản. |
| **Loại mạng** | Người dùng mobile 3G/4G có chậm hơn broadband? | Phân loại mạng có thể không chính xác hoặc thay đổi theo phiên. |
| **User journey / endpoint** | Checkout, login hay tìm kiếm bị chậm? | Một hành trình gồm nhiều request, không thể thay bằng một endpoint. |
| **Phương thức thanh toán / loại nghiệp vụ** | Card, ví điện tử hay chuyển khoản bị chậm ở dependency nào? | Các phương thức có tần suất và deadline khác nhau. |
| **Quy mô payload / loại yêu cầu** | Đơn lớn hoặc export dữ liệu bị chậm bất thường? | Nhóm yêu cầu lớn vốn có latency cao; cần baseline tương ứng. |
| **Tài khoản mới/cũ hoặc cohort rollout** | Người dùng mới có gặp vấn đề trong bước kích hoạt? | Phải định nghĩa cohort ổn định, không gắn định danh cá nhân lên metric công khai. |

### 5.1. Ưu tiên cách phân nhóm có ý nghĩa nghiệp vụ

Một nguyên tắc chọn nhóm là bắt đầu từ **đường đi người dùng** (checkout, đăng nhập, tạo đơn, gửi biên nhận), sau đó thêm những chiều giải thích được khác biệt (vùng, payment method, client version). Ví dụ:

> “Checkout bằng thẻ của người dùng Android ở vùng A bị p95 cao” hữu ích để điều tra hơn “request trên pod-7 cao”, vì mô tả trực tiếp một trải nghiệm và mở ra so sánh giữa app version, mạng và payment provider.

Không cần theo dõi mọi tổ hợp **region × tenant × device × route × version × payment method** như một series liên tục. Số tổ hợp có thể bùng nổ, tạo chi phí quan sát lớn và phân đoạn quá nhỏ, gây nhiễu. Duy trì các chiều ít giá trị trước; điều tra chuyên sâu theo request/log hoặc tracing có phân quyền khi cần.

### 5.2. Phân nhóm theo request hay theo người dùng?

Hai cách đo này khác nhau:

- **Request-weighted p95:** 95% **request** trong tập mẫu nhanh hơn hoặc bằng ngưỡng; người dùng có nhiều request đóng góp nhiều hơn.
- **Per-user experience:** mỗi người dùng hoặc phiên có kết quả riêng, ví dụ thời gian hoàn tất checkout của phiên hoặc số người dùng bị vượt deadline.

Giả sử 10 người dùng rất tích cực tạo 9.000 request nhanh, 100 người dùng khác mỗi người chỉ làm 10 request rất chậm. Phân bố theo request có thể trông tốt hơn phân bố theo **số người bị ảnh hưởng**.

Khi đánh severity, cần biết **số người dùng/giao dịch hợp lệ bị ảnh hưởng** nếu có khả năng đo, không chỉ request count. Dùng các định danh đã băm/ẩn danh và truy vấn trong hệ thống có quyền; **không đưa raw user_id, email, số điện thoại hoặc payment token vào nhãn metric**.

### 5.3. Giữ cohort ổn định trong so sánh

Để so trước/sau mitigation, định nghĩa nhóm phải nhất quán. Một người dùng đổi vùng xử lý vì failover sẽ tạo thay đổi dữ liệu ở hai nhóm. Nếu không ghi nhận routing/assignment tại thời điểm request, người trực có thể tưởng vùng A phục hồi chỉ vì request chuyển hết sang vùng B.

Với rollout theo phần trăm, ghi rõ cohort được xác định từ **feature flag tại thời điểm thao tác**, không gán tất cả lịch sử vào phiên bản hiện tại của người dùng.

## 6. Độ trễ phải được đo đúng đoạn hành trình

Một request có nhiều mốc:

~~~text
Client bắt đầu thanh toán
    → DNS/TLS/network
    → API gateway nhận request
    → chờ admission/queue
    → checkout app xử lý
    → gọi payment provider
    → app trả HTTP response
    → client nhận response
    → kết quả nghiệp vụ được ghi nhận/đối soát
~~~

### Các loại latency thường gặp

| Phép đo | Bắt đầu → kết thúc | Phát hiện tốt điều gì? |
|---|---|---|
| **Client-perceived** | Người dùng bắt đầu → thấy kết quả hoặc timeout. | Mạng, thiết bị, gateway và trải nghiệm tổng. |
| **Server HTTP request** | Gateway/app nhận → trả response. | Chậm tại biên hoặc trong backend, tùy điểm instrument. |
| **Dependency span** | App gọi DB/vendor → nhận kết quả/lỗi. | Thành phần downstream hoặc pool wait. |
| **Queue waiting time** | Message vào queue → worker bắt đầu xử lý. | Backlog, giới hạn concurrency và nghẽn admission. |
| **Worker processing duration** | Worker bắt đầu → hoàn tất job. | Công việc bản thân chậm hay chỉ đợi lâu. |
| **Business completion time** | Người dùng yêu cầu → đơn/giao dịch hoàn tất đúng. | HTTP 200/202 nhưng nghiệp vụ xử lý bất đồng bộ còn chậm. |

**Không nên so p95 client với p95 server rồi lấy hiệu để kết luận p95 network.** Phân vị của hiệu số **không bằng** hiệu hai phân vị; hai tập request có thể không trùng nhau. Muốn phân rã latency, dùng tracing được liên kết trên cùng request hoặc thu thập thời gian từng pha với điểm đo tương thích.

### Khi p95 app khỏe nhưng người dùng chậm

Một số nguyên nhân có thể là:

- Request bị chờ ở CDN/gateway hoặc kết nối mạng trước khi tới app.
- Client retry hoặc phải thực hiện nhiều API call cho một checkout.
- Ứng dụng trả 202 Accepted nhanh nhưng queue hoàn tất giao dịch chậm.
- Nhóm app version cũ diễn giải response sai, làm UI chờ lâu.
- Requests chậm nhất bị timeout/cancel và **không xuất hiện trong histogram success-only**.

Vì thế nhóm người dùng cần được xác định ở **điểm đo mà sự cố thật sự biểu hiện**. Nếu chỉ có server metrics, ghi rõ giới hạn đó.

## 7. Timeout, lỗi và “mẫu bị mất” làm sai phân vị như thế nào?

Nhiều histogram ghi thời gian khi request **kết thúc**. Nếu 100 request bắt đầu, 70 request trả nhanh và 30 request còn đang đợi hoặc bị client timeout mà server không quan sát được, p95 của 70 response có thể vẫn rất thấp.

Đây là nguy cơ **thiên lệch mẫu**: request chậm nhất không có mặt trong dữ liệu mà người trực đang dùng.

### 7.1. Những trường hợp cần kiểm tra

1. **Chỉ lọc outcome=success:** request trả 5xx và timeout không thuộc histogram, khiến p95 success trông đẹp khi availability sụp.
2. **Request còn in-flight:** chưa có kết quả nên chưa được đếm vào completion latency của cửa sổ.
3. **Client hủy trước khi server trả:** app có thể ghi cancellation khác hoặc không ghi; cần RUM/edge/trace.
4. **Telemetry sampling:** tracing lấy mẫu thấp có thể bỏ sót các giao dịch hiếm; phải xem tỷ lệ lấy mẫu và phương pháp thu.
5. **Coordinated omission trong load test:** bộ phát tải dừng gửi request mới trong lúc chờ kết quả có thể bỏ qua thời gian chờ mà hệ thống thực sẽ gặp; cần cách phát tải và đo phù hợp với nhu cầu.
6. **Không còn lưu lượng:** p95 không tồn tại hoặc không đủ mẫu, **không thể diễn giải là 0 ms/đã khỏe**.

### 7.2. Kết hợp latency với deadline success

Với một luồng nghiệp vụ, có thể định nghĩa một **good event**:

> “Một logical checkout hợp lệ được xác nhận thành công, dữ liệu đúng và hoàn tất trong vòng 3 giây tính từ thao tác người dùng.”

Khi đó:

\[
\text{Good-event ratio}
=\frac{\text{số logical checkout đạt điều kiện}}{\text{số logical checkout hợp lệ}}
\]

Phép đo này bao gồm **thời gian và kết quả**, tránh tình trạng p95 success-only đẹp khi rất nhiều giao dịch không bao giờ hoàn tất. Ngưỡng 3 giây là **ví dụ**, phải dựa trên SLO và kỳ vọng nghiệp vụ thực.

Nếu một thao tác được retry năm lần, cần quy định rõ đó là **một logical operation** hay năm HTTP attempts để không đếm sai mẫu số. Ngoài ratio, theo dõi **timeout, error, cancellation, in-flight và backlog** theo từng cohort.

## 8. Mẫu nhỏ, độ tin cậy và nhóm ít lưu lượng

Theo dõi p99 cho cohort chỉ có 7 request/giờ dễ dẫn đến cảnh báo dao động. Nếu một request chậm bất thường, percentile gần đuôi có thể nhảy mạnh; nếu không có request, percentile có thể không xuất hiện.

| Tình trạng dữ liệu | Có thể kết luận | Không nên kết luận |
|---|---|---|
| **Nhiều mẫu đại diện, telemetry đủ** | Phân vị có thể dùng để xem xu hướng trong đúng cohort. | Phân vị chứng minh root cause hoặc mọi người dùng đều khỏe. |
| **Ít mẫu** | Một vài request có độ trễ cao/thấp; cần thêm tín hiệu. | p99 đang “tăng chắc chắn” hoặc “đã về bình thường”. |
| **Không có mẫu** | Chưa có dữ liệu latency cho cửa sổ hiện tại. | Dịch vụ khỏe vì p95 rỗng/0. |
| **Chỉ ghi success, timeout tăng** | Nhóm request thành công còn được phục vụ với latency nào đó. | Cả nhóm người dùng đã phục hồi. |
| **Sampling/đường thu thập lỗi** | Khả năng quan sát bị hạn chế. | Không có sự cố vì dashboard không đỏ. |

### Cách xử lý nhóm nhỏ

- Hiển thị **sample count** bên cạnh p95/p99 và **thời gian quan sát**.
- Kết hợp **synthetic transactions** theo vùng, route hoặc payment method trọng yếu.
- Theo dõi **số lỗi tuyệt đối**, deadline misses, phản ánh khách hàng và dữ liệu nghiệp vụ.
- Dùng cửa sổ dài hơn hoặc kiểm tra một **chu kỳ nghiệp vụ có ý nghĩa**, nhưng không để điều này trì hoãn phản ứng trước một rủi ro dữ liệu nghiêm trọng.
- Khi báo cáo “không đủ mẫu”, chỉ định owner kiểm tra hoặc thực hiện phép đo chủ động.
- Đánh severity theo **tác động/rủi ro thực tế**, không dùng một ngưỡng min-samples để loại bỏ hoàn toàn một nhóm khách hàng quan trọng.

**Một request sai số dư** có thể cần ứng phó khẩn cấp dù không đủ 100 mẫu để tính p95 ổn định. Tiêu chí percentile và tiêu chí an toàn dữ liệu không được hoán đổi cho nhau.

## 9. Thiết kế dữ liệu observability theo nhóm

Để phân tích được, mỗi metric hoặc sự kiện cần thông tin về **đường đo, outcome, thời gian, nhóm và phiên bản**.

### 9.1. Ví dụ sự kiện cho phân tích ngoại tuyến

~~~yaml
event_id: req-9fc2
event_at: '2026-12-01T09:07:23+07:00'
service: checkout
route: /checkout
environment: production
region: region-a
payment_method: card
app_version_cohort: v2
device_class: mobile
duration_ms: 2560
latency_measurement: client_to_result
outcome: success
within_business_deadline: false
trace_reference: 'Trace đã được phân quyền'
~~~

Đây chỉ là **mẫu schema học tập**; trong hệ thống thật, event ID và trace reference phải bảo đảm quyền truy cập, không nhúng thông tin giao dịch có thể nhận diện cá nhân vào telemetry không được bảo vệ.

Trường **duration_ms** chỉ có ý nghĩa khi **latency_measurement** nêu rõ điểm đầu/cuối. Nếu đường đo đổi từ server-side sang client-side trong một đợt deploy, đường biểu đồ tăng không chắc là regression thực.

### 9.2. Metric labels nên có số giá trị hữu hạn

Ví dụ các nhãn phù hợp cho histogram liên tục:

~~~text
service=checkout
route=/checkout
region=region-a
payment_method=card
app_version_cohort=v2
outcome=success
~~~

Không đưa **raw user_id, order_id, email, session_id, token hay trace_id** vào labels của metric time-series có cardinality lớn. Nhu cầu điều tra riêng một tenant có thể được đáp ứng bằng phân nhóm tenant theo mức đủ khái quát, truy vấn log/traces có phân quyền hoặc một tập dữ liệu phân tích chuyên biệt, tùy hệ thống.

**Phân đoạn quá nhiều chiều** có thể khiến mỗi cohort chỉ có vài request, làm percentile nhiễu và tăng tải hệ thống monitoring. Nên chọn dashboard mặc định theo **journey + region**, và bật drill-down theo payment method/version khi có dấu hiệu.

## 10. Tính p95 theo nhóm trong Prometheus: ví dụ tham khảo

Ví dụ giả định hệ thống có metric **histogram cổ điển** với đơn vị giây:

- **http_request_duration_seconds_bucket** với nhãn **le**, service, route, region, payment_method, outcome.
- **http_request_duration_seconds_count** với cùng nhãn ngoại trừ **le**.

Những tên này chỉ là **giả định để minh họa PromQL**. Cần kiểm tra instrumentation, bucket, nhãn và semantics của metric thật; các truy vấn không thể dùng nguyên xi nếu schema khác.

### 10.1. p95 của request thành công theo vùng và phương thức

~~~promql
histogram_quantile(
  0.95,
  sum by (le, region, payment_method) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout", route="/checkout", outcome="success"
      }[5m]
    )
  )
)
~~~

Với histogram cổ điển, phải **giữ nhãn le** trong phép gộp bucket. Hàm trả latency **đơn vị giây** vì histogram được instrument bằng giây. Nhãn **region** và **payment_method** giữ lại để hiển thị p95 riêng cho từng cohort.

### 10.2. p95 chung cho cùng endpoint

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout", route="/checkout", outcome="success"
      }[5m]
    )
  )
)
~~~

Hai truy vấn **không tương đương** về ý nghĩa. Truy vấn thứ hai trộn các cohort, có thể làm mờ một nhóm chậm ít lưu lượng. Không dùng truy vấn tổng thay cho quyết định phục hồi của nhóm đã biết bị ảnh hưởng.

### 10.3. Đếm mẫu thành công theo cùng cohort

~~~promql
sum by (region, payment_method) (
  increase(
    http_request_duration_seconds_count{
      service="checkout", route="/checkout", outcome="success"
    }[5m]
  )
)
~~~

Hiển thị **count** bên cạnh p95. Nếu nhóm không có traffic, không coi “không có p95” là đã phục hồi. Đếm ở đây chỉ áp dụng cho **request thành công đã được ghi nhận**. Cần dashboard riêng cho failure, timeout, cancelled, offered/accepted và logical checkout outcome.

### 10.4. Tỷ lệ đạt deadline cho logical operations

Nếu có counter **checkout_logical_attempts_total** được cập nhật đúng **một lần cho mỗi logical checkout đã có kết quả cuối cùng**, cùng nhãn region/payment_method và **within_deadline**:

~~~promql
sum by (region, payment_method) (
  rate(checkout_logical_attempts_total{
    final_outcome="success", within_deadline="true"
  }[5m])
)
/
sum by (region, payment_method) (
  rate(checkout_logical_attempts_total[5m])
)
~~~

Truy vấn này có giá trị **chỉ khi** counter thật được thiết kế theo định nghĩa trên: mọi kết quả cuối cùng hợp lệ đều có mặt, không ghi mỗi HTTP retry thành một logical operation và thời gian đo theo cùng điểm đầu/cuối. Denominator bằng 0 hoặc thiếu dữ liệu phải hiển thị **unknown/insufficient data**, không tô xanh.

### 10.5. Bẫy histogram

1. **Bucket resolution:** histogram_quantile ước lượng giữa các rìa bucket; nếu bucket quá thưa quanh SLO, p95 có thể có sai số đáng kể.
2. **Đơn vị:** metric duration_seconds cho kết quả giây; khi muốn hiển thị ms phải chuyển đổi nhất quán.
3. **Bucket compatibility:** chỉ gộp histogram có rìa bucket, đơn vị và ngữ nghĩa cùng loại.
4. **Không lấy average p95 per pod:** gộp bucket trước rồi mới tính phân vị.
5. **Không tự so success-only p95 với mọi request:** bộ lọc khác nhau tạo tập mẫu khác nhau.
6. **Native histogram/sketch:** có thể hỗ trợ ước lượng và cách gộp khác; cần hiểu sai số và cú pháp của hệ thống đang dùng, không áp dụng mù công thức histogram cổ điển.
7. **Scrape gap/reset:** mất dữ liệu hoặc counter reset có thể làm số mẫu bất thường; kiểm tra telemetry health.

## 11. Phân tích ngoại tuyến bằng SQL khi cần kiểm tra cohort

Khi có sự cố mà dashboard mặc định không chia đủ chiều, bảng request events hoặc RUM events có phân quyền có thể giúp điều tra. Ví dụ **SQL kiểu PostgreSQL**, giả định dữ liệu request hoàn tất đã có trong bảng **request_events**:

~~~sql
SELECT
    region,
    payment_method,
    COUNT(*) AS sample_count,
    PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY duration_ms) AS p50_ms,
    PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY duration_ms) AS p95_ms,
    PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY duration_ms) AS p99_ms
FROM request_events
WHERE service = 'checkout'
  AND route = '/checkout'
  AND outcome = 'success'
  AND completed_at >= TIMESTAMPTZ '2026-12-01 09:00:00+07'
  AND completed_at < TIMESTAMPTZ '2026-12-01 09:05:00+07'
GROUP BY region, payment_method
ORDER BY sample_count DESC;
~~~

**PERCENTILE_CONT** có thể **nội suy giữa các quan sát**, nên không nhất thiết cho cùng kết quả nearest rank ở mục 2. Cần nhất quán thuật toán giữa các kỳ và công cụ khi so.

**Giới hạn của truy vấn:** nó chỉ xem request **thành công đã hoàn tất trong cửa sổ theo completed_at**; không đo đầy đủ timeout, in-flight hoặc những giao dịch không bao giờ hoàn tất. Phần điều tra tiếp nên đối chiếu với **ingress events, client outcomes, cancellation và business operation IDs**. Nếu duration phía client và server khác định nghĩa, không trộn chung trong một phân bố.

### Đếm số người dùng bị tác động khác với số request

Khi được phép xử lý dữ liệu định danh đã bảo vệ, có thể tính **số phiên/người dùng bị vượt deadline** hoặc **tỷ lệ logical checkouts thất bại theo cohort**. Việc này cần phương pháp khử trùng và quản lý quyền riêng tư riêng, không thể suy ra từ **COUNT(*)** của bảng HTTP request.

## 12. Thiết kế dashboard phát hiện sự cố theo nhóm

Một trang theo dõi phục vụ Incident Command nên có **bức tranh tổng, danh sách cohort quan trọng và khả năng đi sâu**:

| Khối dashboard | Hiển thị | Mục đích |
|---|---|---|
| **Toàn cảnh user journey** | Good-event ratio, latency p50/p95/p99, error/timeout, offered/completed/goodput. | Biết trải nghiệm tổng đang ra sao. |
| **Cohort heatmap** | Region × payment method hoặc route × version, có p95 cùng số mẫu. | Phát hiện nhóm cụ thể chậm dù tổng khỏe. |
| **Traffic mix** | Tỷ trọng request, số logical transactions và số người dùng theo cohort qua thời gian. | Nhận ra aggregate thay đổi do cơ cấu lưu lượng. |
| **Outcome breakdown** | Success, server error, client timeout, 429, cancel, chưa hoàn tất. | Tránh survivor bias của success-only histogram. |
| **Tail diagnostics** | p99, histogram, số request vượt deadline, trace exemplars. | Xác định đuôi chậm và nguồn kỹ thuật. |
| **Dependency/queue** | Payment timeout, DB pool wait, oldest message age, retry, backlog. | Khoanh vùng nguồn chậm và hậu quả. |
| **Change markers** | Deploy, flag, routing, phiên bản, thay đổi traffic. | Đối chiếu thời điểm nhưng không tự kết luận nhân quả. |
| **Monitoring coverage** | Số cohort có dữ liệu, nhóm không có mẫu, trạng thái synthetic. | Không coi thiếu dữ liệu là khỏe. |

### Đặt ngưỡng theo SLO của hành trình, không theo một con số áp đặt

Một SLO minh họa có thể là: **99% logical checkout của mỗi nhóm trọng yếu hoàn tất đúng trong 3 giây trong kỳ đánh giá đã thống nhất**. Khi đó cần đo **good-event ratio** và có alert phù hợp theo mức cháy error budget hoặc thời hạn nghiệp vụ, chứ không đơn thuần ngưỡng p95 chung.

**Đây là ví dụ thiết kế**, không phải chuẩn phổ quát. Hệ thống batch, tìm kiếm và giao dịch tài chính có yêu cầu thời gian, khối lượng và rủi ro khác nhau.

### Cách cảnh báo cohort mà không gây alert storm

- Ưu tiên **nhóm nghiệp vụ trọng yếu và phân đoạn có lưu lượng đủ đại diện**.
- Dùng **hai cửa sổ** để tách suy giảm đột ngột và kéo dài, nhưng có ngoại lệ rủi ro dữ liệu cần phản ứng ngay.
- Gắn **sample count và traffic volume** vào điều kiện/hiển thị, không chỉ p99.
- Duy trì alert **mất telemetry/không có dữ liệu đáng lẽ phải có**.
- Gắn các alert latency cùng một đợt tác động vào **một incident** khi có bằng chứng, thay vì tạo một incident cho mỗi nhóm.
- Giữ quyền **escalate khi một cohort mới hoặc rủi ro nghiêm trọng** xuất hiện, ngay cả khi notification trùng được giảm.

## 13. Quy trình triage một cảnh báo p95 theo cohort

Khi alert “checkout-card-region-a p95 cao” phát, người trực nên làm theo thứ tự:

1. **Xác định cohort:** vùng nào, user journey nào, phương thức nào, phiên bản nào; có phải production không?
2. **Kiểm tra sample:** số request, số logical checkouts, mẫu thành công/thất bại, thời gian quan sát, telemetry loss.
3. **Xem toàn cảnh:** p50/p95/p99 tổng và từng nhóm, error/timeout, số vượt deadline, goodput, tỷ trọng traffic.
4. **Xác nhận tác động người dùng:** synthetic checkout, phản ánh khách hàng, số phiên bị chậm và số giao dịch không hoàn tất.
5. **So theo cùng cohort trước/sau:** có thay đổi cơ cấu lưu lượng hoặc routing khiến aggregate thay đổi giả?
6. **Khoanh vùng điểm chậm:** client, gateway, application, payment dependency, hàng đợi hoặc kết quả nghiệp vụ.
7. **Kiểm tra thay đổi gần đây:** feature flag, deploy, routing, cấu hình timeout/retry; ghi giả thuyết với mức chắc chắn.
8. **Đánh severity và declare khi đủ ngưỡng:** tác động tới nhóm nhỏ vẫn có thể nghiêm trọng theo rủi ro hoặc giá trị nghiệp vụ.
9. **Tổ chức Incident Command, giảm thiểu có kiểm soát:** nêu owner, phạm vi, cách đảo ngược, tín hiệu thành công và mốc cập nhật.
10. **Xác minh riêng cohort từng lỗi trước khi Resolved**, không chỉ nhìn biểu đồ tổng.

### Bảng hỏi nhanh theo mẫu dữ liệu

| Quan sát | Giả thuyết cần kiểm tra | Bằng chứng bổ sung |
|---|---|---|
| p95 chung bình thường, một cohort p95 tăng mạnh. | Dependency/route/phiên bản riêng có vấn đề. | Traffic mix, cohort count, trace phân đoạn và synthetic. |
| p95 theo tất cả cohort tăng sau deploy. | Thay đổi chung hoặc bottleneck toàn hệ thống. | Traces, pool/queue, change audit và offered load. |
| p95 success giảm nhưng timeout tăng. | Fail fast hoặc request chậm bị loại khỏi mẫu. | Client/edge outcomes, in-flight, deadline misses. |
| p99 tăng nhưng n=8. | Một vài outlier hoặc sample quá ít. | Raw distribution, thời gian dài hơn, synthetic và tỷ lệ lỗi. |
| p95 chung giảm còn cohort A/B đều tăng. | Tỷ trọng traffic giữa nhóm đổi. | So sample counts, routing và cohort assignment. |
| App p95 thấp, client p95 cao. | Network, gateway, client hoặc nhiều retry trước kết quả. | Trace theo request, RUM, edge latency, attempts per operation. |
| Một nhóm hoàn toàn không có request sau rollout. | Có thể luồng bị chặn hoặc telemetry mất. | Ingress client, routing, synthetic, request rejection. |

### Nhật ký trực tiếp (live log) nên ghi gì?

~~~text
09:06 DETECTION — checkout/card/region-a p95 tăng
Nguồn: dashboard theo cohort; 520 success samples/5 phút
p95 cohort ≈ 2,5 s, tổng p95 ≈ 180 ms
Chưa biết: latency ở client hay payment provider

09:09 IMPACT — synthetic card region-a chậm, tỷ lệ bỏ checkout tăng
Nhóm còn lại đa số bình thường; cần xác minh vùng B

09:12 DECLARED — IC nhận chỉ huy; severity tạm theo impact policy
TL checkout kiểm tra routing/trace, payment SME kiểm tra dependency
Comms cập nhật lúc 09:17, lần sau lúc 09:30
~~~

Các timestamp trong ví dụ rút gọn. Trong hệ thống thật dùng **ngày, giờ, múi giờ, actor, nguồn, mức chắc chắn và next action**. Không ghi “root cause đã xác định” chỉ vì trace và deploy có cùng thời gian.

## 14. Case study: p95 tổng xanh, thanh toán thẻ vùng A vẫn chậm

**Bối cảnh giả định:** checkout có hai tuyến payment; một feature flag chuyển người dùng thanh toán thẻ tại vùng A sang payment routing v2. Hệ thống có RUM/client latency, histogram app, log gateway và kiểm tra transaction end-to-end. Các số liệu và thời gian dưới đây chỉ dùng để giảng dạy.

### 14.1. Dữ liệu tại thời điểm phát hiện

Trong một cửa sổ có 10.000 checkout requests thành công:

- **9.500 request** của các nhóm khác hoàn tất trong **không quá 200 ms**.
- **500 request** của **card/region-a/routing-v2** mất khoảng **2.500 ms**.
- p95 request thành công **toàn bộ ≤ 200 ms**.
- p95 của **card/region-a/routing-v2 ≈ 2.500 ms**.
- Một số người dùng bắt đầu hủy thao tác khi chờ quá lâu; vì thế cần xem thêm **client timeout, good-event ratio và số giao dịch logic**. Các tỷ lệ này không suy ra trực tiếp từ 10.000 request thành công.

**Vấn đề:** Chỉ cảnh báo p95 tổng là không đủ, và một biểu đồ request **thành công** không mô tả đầy đủ người dùng không hoàn tất.

### 14.2. Timeline điều phối

| Mốc (UTC+07:00) | Quan sát/quyết định | Bằng chứng và trách nhiệm |
|---|---|---|
| **09:00** | Bật routing v2 theo rollout giới hạn ở card/region-a. | Change marker, **chưa tự chứng minh nguyên nhân**. |
| **09:02** | Client-perceived latency của nhóm này bắt đầu tăng rõ. | Mốc impact start **ước lượng** từ RUM và trace. |
| **09:06** | Alert p95 cohort và synthetic checkout phát; p95 tổng vẫn xanh. | On-call phát hiện, kiểm tra sample count và outcome. |
| **09:09** | Đội xác nhận phần lớn request của cohort B chậm, có người bỏ thao tác. | Impact theo nhóm, không bị đánh giá thấp vì chỉ 5% tổng traffic. |
| **09:12** | IC declare SEV2 tạm thời theo policy giả định, mở bridge và phân vai. | IC, Technical Lead, payment SME, Comms và Scribe. |
| **09:16** | Trace cho thấy nhiều span chờ tới payment route v2; v1 ở cohort đối chứng không chậm tương tự. | Giả thuyết có bằng chứng **rằng routing liên quan**, chưa kết luận cơ chế cuối. |
| **09:20** | IC duyệt rollback flag cho card/region-a; kiểm tra an toàn giao dịch đang chạy. | Mitigation owner và điều kiện đánh giá rõ. |
| **09:24** | p95 cohort giảm từ khoảng 2.500 xuống khoảng 250 ms; timeout/abandonment giảm, queue bắt đầu ổn định. | Action có hiệu quả; vẫn cần E2E và dữ liệu. |
| **09:30** | Các nhóm từng lỗi có E2E thành công, traffic/telemetry đủ phủ; IC chuyển Monitoring. | Cửa sổ ổn định minh họa 20 phút, người theo dõi được chỉ định. |
| **09:40** | Dashboard cohort, client timeout và đối soát tiếp tục trong ngưỡng. | Monitoring, chưa tuyên bố Resolved. |
| **09:50** | Đạt đủ cửa sổ ổn định, xác minh nhóm card vùng A và các phương thức khác không phát sinh lỗi thứ cấp. | IC ghi recovered, nguồn và scope. |
| **09:55** | Gửi thông báo phục hồi. | Thời điểm truyền thông khác với recovered_at. |
| **10:05** | Đóng điều phối, giao postmortem và thử nghiệm route v2. | Closed, action items còn được theo dõi. |

### 14.3. Các quyết định quan trọng

**Tại 09:09:** Không được bỏ qua incident vì p95 tổng khỏe. Đối với nhóm bị ảnh hưởng, p95 khoảng 2,5 giây và tác động đến hành trình thanh toán là thực; severity phải dựa trên **ảnh hưởng và rủi ro của nhóm**, không dựa trên tỷ trọng traffic riêng.

**Tại 09:16:** Cùng thời điểm thay đổi routing và latency tăng là một bằng chứng tương quan mạnh hơn khi kết hợp trace/canary, nhưng root cause sâu hơn (pool connection, retry policy hay dependency timeout) vẫn cần kiểm chứng.

**Tại 09:24:** p95 giảm sau rollback là dấu hiệu tốt; tuy vậy chưa chứng minh client timeout, tác vụ tồn đọng và dữ liệu đã được xử lý đầy đủ. Cần kiểm tra end-to-end trước khi Monitoring/Resolved.

**Tại 09:50:** Bằng chứng hồi phục phải bao gồm **chính cohort từng lỗi**. Nếu sau rollback traffic card không còn đi qua vùng A, dashboard ở vùng đó thiếu mẫu không được hiểu là đã phục hồi; cần kiểm tra tuyến mới và business outcome của những khách hàng tương ứng.

### 14.4. Mốc thời gian và cách ghi

Theo giả định:

- Ảnh hưởng bắt đầu 09:02; phát hiện 09:06 → **detection delay 4 phút**.
- Declare 09:12 → **6 phút từ phát hiện đến công bố**.
- Bắt đầu rollback 09:20; quan sát cải thiện 09:24 → khác nhau giữa **action time** và **mitigation effect**.
- Monitoring 09:30–09:50 → **20 phút** cửa sổ theo dõi giả định.
- Impact start đến recovered 09:02–09:50 → **48 phút** theo quy ước xác nhận trong tình huống.

Đây là số liệu của **một incident**, không tự được gọi là chỉ số trung bình MTTD/MTTR. Nếu sau điều tra thấy tác động thực sự bắt đầu sớm hơn từ client traces, ghi một sự kiện **correction có audit**, không xóa quyết định cũ trong live log.

## 15. Phân quyền và giảm thiểu theo nhóm bị ảnh hưởng

Một incident có thể liên quan nhiều đội: client/RUM, checkout, payment, observability, data. **IC** điều phối mục tiêu khôi phục, nhưng Technical Lead và SME chịu trách nhiệm chuyên môn cho giả thuyết và phép đo.

| Vai trò | Đầu ra cần có |
|---|---|
| **Incident Commander** | Scope theo cohort, severity dựa trên impact, nhịp cập nhật, quyết định mitigation/Monitoring/Resolved. |
| **Technical Lead checkout** | Trace/metric trước-sau, kế hoạch rollback và kiểm tra user journey, evidence phục hồi kỹ thuật. |
| **Payment/Dependency SME** | Giải thích thời gian chờ và điều kiện lỗi của routing v2, nguy cơ timeout/retry/đối soát. |
| **Client/RUM hoặc observability owner** | Sample coverage, client timeout, cohort dashboard, tính đúng của histogram và nhãn. |
| **Data/business owner** | Xác nhận logical checkout, giao dịch trùng, đối soát và kết quả thật. |
| **Communications Lead** | Thông điệp cho đúng nhóm bị ảnh hưởng, thông báo khi phạm vi đổi và giờ cập nhật tiếp. |
| **Scribe** | Live log: thời điểm, actor, evidence, giả thuyết, quyết định, kết quả và handoff. |

### Chọn biện pháp theo phạm vi

| Biện pháp | Khi có thể hữu ích | Rủi ro phải kiểm chứng |
|---|---|---|
| **Rollback flag chỉ cho cohort bị ảnh hưởng** | Thay đổi mới tác động chủ yếu card/region-a. | Routing fallback có đủ capacity, xử lý giao dịch dở dang và idempotency. |
| **Chuyển traffic tới dependency khỏe** | Chậm do một payment provider/region. | Cơ sở dữ liệu/phiên/đối soát giữa tuyến không đồng nhất. |
| **Giới hạn retry/backoff** | Retry của cohort làm dependency bão hòa. | Giảm attempts có thể tăng lỗi nếu deadline/khả năng retry không phù hợp. |
| **Thay đổi timeout theo ngân sách tổng** | Có cơ sở về mức chờ hợp lý và graceful failure. | Kéo timeout dài hơn có thể làm nhiều request chờ và bão hòa hơn. |
| **Điều chỉnh capacity/concurrency** | Bottleneck xác định ở tier có thể mở rộng. | Downstream có thể thành nút cổ chai hoặc bị quá tải nặng hơn. |
| **Tạm hạn chế tính năng không thiết yếu** | Bảo vệ luồng checkout ưu tiên. | Một nhóm người dùng mất chức năng; cần mô tả tác động. |

Không tối ưu một phân vị bằng cách **chuyển gánh nặng sang nhóm khác** rồi tuyên bố đã phục hồi. Sau một can thiệp theo cohort, phải kiểm tra **cả cohort đích và những cohort nhận traffic chuyển sang**.

## 16. Tiêu chí chuyển Monitoring và xác nhận Resolved

### Điều kiện đề xuất vào Monitoring

- p95/p99 hoặc tỷ lệ giao dịch vượt deadline của **cohort bị ảnh hưởng** giảm về vùng chấp nhận theo SLO.
- Client timeout, HTTP failures, cancellation và logical checkout outcome đã được kiểm tra, không chỉ success-only latency.
- Traffic và sample coverage đủ tin cậy **hoặc đã có phép xác minh chủ động hợp lệ** cho nhóm ít lưu lượng.
- Backlog, retry, circuit breaker và rủi ro giao dịch treo/ghi trùng đang được kiểm soát.
- Có **monitoring owner, cửa sổ ổn định, chỉ số, mốc cập nhật và kịch bản tái phát**.

### Recovery guard theo nhóm

| Kiểm tra | Điều cần có trước khi Resolved |
|---|---|
| **Cohort coverage** | Mọi nhóm từng bị ảnh hưởng được đo hoặc xác minh chủ động; nhóm thiếu dữ liệu có giải thích và cách xử lý. |
| **Latency tail** | p95/đuôi latency của luồng quan trọng trong ngưỡng, đúng cùng điểm đo và đủ điều kiện dữ liệu. |
| **Business outcome** | Logical checkout thành công đúng hạn, không chỉ HTTP 200. |
| **Errors/timeouts** | Tỷ lệ và số lượng lỗi/timeout/cancel được phân loại; không che các request chưa hoàn tất. |
| **Queue và dữ liệu** | Backlog/dead-letter/đối soát đạt điều kiện phù hợp, không có tác động nghiêm trọng tiếp diễn. |
| **Traffic shift** | Nhóm cũ không biến mất khỏi dữ liệu chỉ vì routing đổi; nhóm mới không bị quá tải. |
| **Độ ổn định** | Đạt cửa sổ liên tục hoặc chu kỳ nghiệp vụ có ý nghĩa theo runbook. |
| **Phê duyệt** | Technical Lead, người chịu trách nhiệm nghiệp vụ/dữ liệu khi cần và IC xác nhận kèm evidence. |

Nếu lỗi tái phát trong Monitoring, quay lại ứng phó và **bắt đầu lại cửa sổ khi policy đòi liên tục ổn định**. Không cộng những phút ổn định ở hai phía của một đợt tái phát để “đủ 20 phút”.

Nếu cohort chỉ có vài giao dịch/giờ, một cửa sổ 20 phút không có request **không đủ để xác nhận hồi phục**; cần synthetic hoặc thử giao dịch kiểm soát hợp lệ, hoặc quan sát qua một chu kỳ đủ đại diện tùy rủi ro.

## 17. Truyền thông khi chỉ một nhóm người dùng bị chậm

Truyền thông nên phản ánh **nhóm nào bị ảnh hưởng, tác vụ nào chậm, đang làm gì và khi nào sẽ cập nhật**, thay vì công bố “toàn bộ nền tảng gặp sự cố” hoặc “mọi dịch vụ bình thường” khi chỉ nhìn tổng hợp.

### Mẫu thông báo ban đầu

> **09:14 — Đang điều tra.** Chúng tôi ghi nhận giao dịch thanh toán bằng thẻ tại vùng A đang phản hồi chậm hơn bình thường, có thể khiến một số người dùng không hoàn tất checkout đúng thời gian mong đợi. Các phương thức khác hiện chưa ghi nhận cùng mức suy giảm. Đội kỹ thuật đang xác minh nguyên nhân và phạm vi; cập nhật tiếp lúc 09:30.

### Mẫu thông báo giảm thiểu

> **09:25 — Đang giảm tác động.** Chúng tôi đã điều chỉnh tuyến thanh toán cho nhóm người dùng bị ảnh hưởng. Thời gian phản hồi của nhóm này đã cải thiện trong các phép đo ban đầu; đội vẫn đang kiểm tra giao dịch đang chờ xử lý, timeout và dữ liệu liên quan. Cập nhật lúc 09:40.

### Mẫu thông báo theo dõi

> **09:32 — Đang theo dõi.** Các giao dịch thanh toán bằng thẻ tại vùng A đang hoàn tất nhanh và ổn định hơn. Chúng tôi tiếp tục xác minh các phương thức, phiên bản ứng dụng, tác vụ tồn và độ ổn định trước khi xác nhận phục hồi đầy đủ.

### Mẫu thông báo phục hồi

> **09:55 — Đã xác nhận phục hồi.** Chúng tôi đã xác minh luồng thanh toán bằng thẻ tại vùng A hoạt động ổn định trở lại lúc 09:50, bao gồm kiểm tra giao dịch đầu-cuối và kết quả xử lý liên quan. Nhóm kỹ thuật tiếp tục phân tích cơ chế suy giảm và bổ sung biện pháp phòng ngừa.

**Không cần phơi bày mã tenant, ID khách hàng hoặc giả thuyết dependency nhạy cảm** trên status page. Nếu tác động thay đổi hoặc lan rộng, Communications Lead phải sửa thông báo theo dữ liệu mới, không giữ thông điệp cũ chỉ vì p95 tổng chưa vượt ngưỡng.

## 18. Postmortem không đổ lỗi cho sự cố p95 theo cohort

Postmortem cần giải thích **vì sao cảnh báo tổng không phát hiện đúng trải nghiệm của nhóm B**, vì sao nhóm B chịu ảnh hưởng và tổ chức có thể thay đổi gì để nhận biết/phục hồi nhanh hơn.

### Những câu hỏi cần trả lời

1. **Phạm vi thực:** bao nhiêu logical checkout, người dùng hoặc phiên bị ảnh hưởng? Có nhóm bị che trong aggregate không?
2. **Đường đo:** p95 trên client, gateway hay app? Histogram có đo success-only, timeout và unfinished requests không?
3. **Cơ cấu lưu lượng:** tỷ trọng nhóm B trước/sau có đổi vì routing, nhu cầu hoặc abandonment không?
4. **Độ bao phủ quan sát:** vì sao alert theo cohort phát lúc 09:06 nhưng alert tổng không phát? Có nhóm trọng yếu nào thiếu synthetic không?
5. **Cơ chế kỹ thuật:** routing, retry, dependency timeout, mạng hoặc client phiên bản nào góp phần làm chậm?
6. **Quyết định giảm thiểu:** vào thời điểm rollback đội biết gì, có rủi ro chuyển traffic hoặc dữ liệu nào?
7. **Tác động thứ cấp:** có giao dịch treo, retry, ghi trùng, backlog hay nhóm khác chậm vì chuyển tuyến không?
8. **Điều kiện phục hồi:** tại sao đã cho phép Monitoring/Resolved; sample count và cửa sổ theo cohort có đủ không?
9. **Truyền thông:** đã thông báo đúng phạm vi hay dùng chữ “hệ thống đã khỏe” quá rộng?
10. **Cải tiến:** dashboard, SLI, runbook, kiểm thử rollout và cảnh báo nào cần bổ sung có người chịu trách nhiệm?

Phân tích phải dựa trên bằng chứng **có ở thời điểm ứng phó**, tránh câu “on-call đáng lẽ phải biết ngay một nhóm 5% bị chậm”. Cần xem thiết kế dashboard, quyền truy cập, cách phân nhóm và điều kiện alert đã khiến vấn đề khó thấy như thế nào.

### Action items có tiêu chí nghiệm thu

| Phát hiện | Hành động cụ thể | Owner minh họa | Cách kiểm chứng |
|---|---|---|---|
| p95 tổng che nhóm 5% chậm. | Thêm dashboard/alert theo journey + region + payment method trọng yếu. | Observability owner | Diễn tập chỉ card/region-a chậm, cảnh báo cohort phải phát dù p95 tổng xanh. |
| Không biết số mẫu của p99. | Hiển thị sample count, no-data state và coverage trên mỗi biểu đồ phân vị. | Monitoring owner | Tạo cohort không có traffic; dashboard hiện insufficient data, không xanh giả. |
| Timeout không xuất hiện trong success-only histogram. | Bổ sung client/edge timeouts và good-event ratio theo logical checkout. | Client + checkout owner | Test server không trả response, vẫn đo được failure/deadline miss. |
| Routing đổi làm cơ cấu traffic biến động. | Lưu cohort assignment tại request time và đánh dấu traffic shift/deploy. | Platform owner | So trước/sau flag thấy thay đổi tỷ trọng từng cohort rõ ràng. |
| Histogram bucket quá thưa quanh SLO. | Chỉnh bucket hoặc cơ chế phân bố phù hợp cho ngưỡng latency quan trọng. | Observability owner | Đối chiếu p95 ước lượng với dữ liệu test trong dải cần đo. |
| Thiếu xác minh nhóm ít request trước Resolved. | Thêm synthetic checkout vùng/phương thức quan trọng vào recovery checklist. | Service owner | Game day cohort ít lưu lượng vẫn cần E2E pass mới Resolved. |
| Failover làm nhóm khác chậm. | Thêm capacity guard và kiểm tra latency cohort đích sau traffic shift. | Payment/platform owner | Diễn tập chuyển tải, các nhóm nhận traffic không vi phạm guard. |

Action item cần có **owner thực, mức ưu tiên, deadline, ticket và bằng chứng nghiệm thu** khi áp dụng. “Đã tạo dashboard” chưa đủ nếu nó vẫn không phát hiện được nhóm bị ảnh hưởng trong một game day tương tự.

## 19. Những lỗi thường gặp

| Sai lầm | Vì sao sai | Cách tránh |
|---|---|---|
| **p95 tổng xanh = mọi người dùng khỏe**. | Cohort nhỏ có thể hoàn toàn chậm nhưng không đổi phân vị tổng. | Theo dõi cohort trọng yếu và good-event ratio. |
| **Lấy trung bình p95 của các pod**. | Phân vị không gộp bằng trung bình các phân vị. | Gộp dữ liệu/histogram tương thích rồi tính phân vị. |
| **Chỉ xem p99 ở nhóm có 5 request**. | Đuôi phân vị ở mẫu nhỏ không ổn định. | Hiển thị n, kiểm tra raw samples và synthetic/outcome. |
| **p95 giảm nghĩa là mỗi nhóm tốt hơn**. | Traffic mix đổi có thể làm aggregate giảm dù các cohort xấu đi. | So cohort cố định, count và tỷ trọng lưu lượng. |
| **Không có latency sample nghĩa là khỏe**. | Có thể không có request, telemetry mất hoặc tất cả timeout. | No-data alert, client/edge outcomes và phép đo chủ động. |
| **Chỉ đo success-only request**. | Chậm nhất có thể bị timeout/cancel và biến khỏi histogram. | Theo dõi deadline misses, timeout, in-flight và logical outcomes. |
| **So p95 app với p95 client như cùng điểm đo**. | Hai tập và điểm bắt đầu/kết thúc khác nhau. | Định nghĩa phép đo, dùng trace theo cùng request. |
| **Tạo metric label theo từng user ID**. | Cardinality, chi phí và rủi ro dữ liệu cá nhân. | Labels giới hạn; drill-down có phân quyền. |
| **Chỉ nhìn vùng/tenant có traffic sau rollback**. | Nhóm cũ có thể bị chuyển tuyến nên biến mất khỏi metric. | Kiểm tra routing assignment và hành trình ở tuyến mới. |
| **Tự đánh Resolved khi một alert ngừng firing**. | Một nhóm/luồng khác còn chậm hoặc dữ liệu chưa đối soát. | Recovery guard cho toàn bộ nhóm từng ảnh hưởng. |
| **Dùng con số p95 làm root cause**. | Percentile mô tả triệu chứng, không xác định cơ chế. | Trace, dependency và giả thuyết có kiểm chứng. |
| **Thông báo “mọi thứ đã phục hồi” khi chỉ cohort A khỏe**. | Đánh giá sai phạm vi, mất tin cậy. | Truyền thông theo nhóm và bằng chứng. |

## 20. Runbook ngắn cho người trực

~~~text
1. CHỈ RÕ ĐƯỜNG ĐO
   Latency tính từ đâu đến đâu? Đơn vị ms hay s? Mẫu success-only?

2. ĐỌC PHÂN BỐ VÀ SỐ MẪU
   p50, p95, p99, histogram, n và thời gian cửa sổ.

3. PHÂN NHÓM THEO TÁC ĐỘNG
   Journey, region, payment method, version và cohort trọng yếu.

4. KIỂM TRA TRAFFIC MIX
   Tổng request, tỷ trọng nhóm, logical operations, users/sessions.

5. KIỂM TRA MẪU BỊ MẤT
   Client timeout, 5xx, 429, cancellation, in-flight, no-data.

6. XÁC MINH NGHIỆP VỤ
   Synthetic E2E, giao dịch đúng hạn, queue và dữ liệu.

7. ĐÁNH SEVERITY VÀ ĐIỀU PHỐI
   Declare khi đủ tác động/rủi ro; phân IC, Tech Lead, Comms, Scribe.

8. KHOANH VÙNG CƠ CHẾ
   Trace theo cohort, dependency, routing, deploy, retry, pool.

9. GIẢM THIỂU CÓ KIỂM SOÁT
   Scope, owner, approver, rollback, chỉ số kỳ vọng, next check.

10. KIỂM CHỨNG TỪNG COHORT
    Latency tail + logical outcomes + timeout + traffic shift + data.

11. MONITORING / RESOLVED
    Cửa sổ ổn định, owner, evidence, IC phê duyệt, thông báo đúng mốc.

12. HỌC HỎI
    Postmortem không đổ lỗi, action owner, test và game day.
~~~

### Checklist trước khi tuyên bố phục hồi

- [ ] Đã kiểm tra **đúng nhóm từng bị ảnh hưởng**, không chỉ dashboard tổng?
- [ ] Đã so p50/p95/p99 **trên cùng định nghĩa latency và outcome**?
- [ ] Mọi cohort trọng yếu có **sample count hoặc synthetic xác minh**; thiếu dữ liệu được nêu rõ?
- [ ] Có theo dõi **timeout, 429, 5xx, cancel, in-flight và deadline misses**?
- [ ] Có đánh giá **traffic mix, routing shift** và nhóm nhận tải chuyển sang?
- [ ] Good-event ratio, logical checkout và kết quả đối soát đã đạt tiêu chí?
- [ ] Queue/dead-letter/backlog không còn gây tác động ngoài kiểm soát?
- [ ] Đã đủ cửa sổ ổn định/chặng nghiệp vụ theo policy, có owner quan sát?
- [ ] Technical Lead và các bên cần thiết xác nhận evidence; **IC quyết định Resolved**?
- [ ] Communications Lead ghi đúng **phạm vi và thời điểm phục hồi**, khác giờ gửi thông báo?
- [ ] Rủi ro còn lại và action item có owner, không bị che dưới nhãn Closed?

## 21. Bài tập tự kiểm tra và đáp án

### Bài 1 — Tính p95, p99 bằng nearest rank

20 request đã hoàn tất gồm 10 request 100 ms, 5 request 120 ms, 3 request 300 ms, một request 1.500 ms và một request 3.000 ms. Theo nearest rank, p95 và p99 bằng bao nhiêu?

**Đáp án:** p95 là quan sát thứ \(\lceil 0{,}95 \times 20\rceil=19\) → **1.500 ms**. p99 là quan sát thứ \(\lceil 0{,}99 \times 20\rceil=20\) → **3.000 ms**. Với n=20, p99 phụ thuộc một quan sát cực đại, cần cảnh giác độ ổn định.

### Bài 2 — p95 tổng có che 5% request chậm không?

Có 9.500 request ≤ 200 ms và 500 request khoảng 2.500 ms, tất cả thành công. p95 toàn bộ có thể ≤ 200 ms không? Nhóm 500 request đã khỏe chưa?

**Đáp án:** **Có**, theo nearest rank trên 10.000 request, vị trí 9.500 vẫn nằm trong nhóm nhanh. **Không**, nhóm 500 request vẫn chậm rõ rệt, p95 của riêng nhóm gần 2.500 ms. Phải xem cohort và tác động nghiệp vụ.

### Bài 3 — Cơ cấu traffic tạo cải thiện giả

Trước: 900 request 100 ms và 100 request 1.000 ms. Sau: 980 request 120 ms và 20 request 1.100 ms. Vì sao p95 tổng giảm dù hai nhóm đều chậm hơn?

**Đáp án:** Tỷ trọng nhóm chậm giảm từ 10% xuống 2%, làm quan sát thứ 950 nằm trong nhóm nhanh ở kỳ sau. p95 tổng chuyển từ **1.000 xuống 120 ms** theo nearest rank. Cần so p95 từng cohort, count và nguồn thay đổi traffic.

### Bài 4 — Tính trung bình hai p95

Pod A có p95=100 ms với 100 request; pod B có p95=2.000 ms với 10.000 request. Một kỹ sư muốn lấy \((100 + 2000)/2\) để ra p95 tổng. Đúng không?

**Đáp án:** **Sai.** Trung bình hai phân vị không tạo phân vị của tập hợp, ngay cả khi biết số request. Phải gộp phân bố/histogram tương thích hoặc tính từ mẫu gốc.

### Bài 5 — 0 mẫu trong cohort

Sau khi rollback routing, dashboard card/region-a không có request trong 20 phút, p95 hiển thị trống. Có được ghi cohort đã phục hồi không?

**Đáp án:** **Chưa.** Không có request không phải bằng chứng latency bình thường. Cần kiểm tra routing, ingress, synthetic giao dịch hợp lệ, outcome và tuyến đã chuyển traffic; nếu không đủ dữ liệu phải ghi rõ hạn chế và owner xác minh.

### Bài 6 — p95 thành công rất tốt nhưng timeout tăng

Tại cohort B, p95 của request thành công = 120 ms, nhưng 30% người dùng timeout tại client. Hệ thống đã khỏe?

**Đáp án:** **Không.** Histogram success-only loại nhiều thao tác thất bại/chậm. Theo dõi client timeout, deadline good-event ratio, completed/ingress và tác động nghiệp vụ; đánh incident theo tác động thật.

### Bài 7 — Hai phép đo khác điểm đầu/cuối

p95 app = 180 ms, p95 client = 1.500 ms. Có thể kết luận chính xác p95 network = 1.320 ms không?

**Đáp án:** **Không.** Hiệu giữa các phân vị không bằng phân vị của hiệu từng request, và tập mẫu/điểm đo có thể khác. Phải đối chiếu cùng request/trace, queue/gateway/network/client và các retry.

### Bài 8 — Segment quá nhỏ nhưng nguy cơ cao

Một tenant có 4 giao dịch/giờ, trong đó một giao dịch bị ghi tiền hai lần. Vì chưa đủ 100 request để tính p95, có được bỏ qua không?

**Đáp án:** **Không.** Rủi ro dữ liệu/tiền là tiêu chí ứng phó riêng, không phụ thuộc vào việc phân vị đủ mẫu. Cần triage khẩn cấp theo policy, xác minh giao dịch và kiểm soát dữ liệu, đồng thời ghi rõ p95 không đủ tin cậy.

### Bài 9 — Metric nhiều nhãn

Đội muốn thêm raw **user_id**, **order_id** và **trace_id** làm nhãn histogram để đo p95 theo từng khách hàng. Điều gì không ổn?

**Đáp án:** Những nhãn này tạo cardinality rất lớn và có thể làm lộ thông tin nhạy cảm. Nên dùng nhãn cohort hữu hạn cho time-series và dùng log/traces/query có phân quyền để điều tra giao dịch riêng lẻ.

### Bài 10 — Cửa sổ và thời gian tác động

Một nhóm bắt đầu chậm lúc 09:02, alert lúc 09:06, IC declare 09:12, rollback lúc 09:20, Monitoring lúc 09:30, Resolved lúc 09:50 và thông báo lúc 09:55. Detection delay và khoảng từ impact start đến recovered bao nhiêu?

**Đáp án:** Detection delay **4 phút**; khoảng từ 09:02 đến 09:50 là **48 phút** theo quy ước tình huống. Giờ rollback, Monitoring và thông báo là các mốc khác, không thay được impact start/recovery.

### Bài 11 — Cần xác minh cohort nào khi đóng?

Ban đầu checkout thẻ vùng A chậm; sau khi chuyển tuyến, card vùng A có p95 tốt, nhưng ví điện tử vùng B bắt đầu bị chậm do route dự phòng quá tải. Có thể Resolved incident tổng không?

**Đáp án:** **Chưa.** Biện pháp có thể đã chuyển tác động sang cohort khác. IC cần đánh giá scope/severity mới, bổ sung SME hoặc workstream, giảm thiểu tiếp và xác minh cả nhóm mới lẫn nhóm ban đầu trước khi tuyên bố phục hồi toàn phạm vi.

### Bài 12 — Chọn thước đo tốt hơn cho checkout

Một dashboard chỉ hiển thị p95 thời gian trả HTTP 202 Accepted, luôn dưới 100 ms; nhiều đơn vẫn mất 15 phút để được xác nhận. Cần bổ sung phép đo nào?

**Đáp án:** Cần đo **end-to-end business completion time**, số logical checkout hoàn tất đúng deadline, queue age, backlog, retry và dữ liệu đối soát. HTTP 202 chỉ xác nhận tiếp nhận yêu cầu, không bảo đảm nghiệp vụ đã hoàn tất.

## 22. Kết luận

**Phân vị cho biết hình dạng phân bố độ trễ trong một tập mẫu; phân nhóm cho biết tập mẫu đó đại diện cho những người dùng và hành trình nào.** p50 mô tả mức điển hình, p95/p99 làm lộ đuôi chậm, nhưng **một p95 tổng tốt không đủ chứng minh mọi nhóm đều ổn định**.

Trong sự cố hiệu năng, cần luôn kiểm tra **điểm đo, sample count, outcome, timeout, cơ cấu traffic, phân đoạn trọng yếu và kết quả nghiệp vụ**. Đừng lấy trung bình phân vị hoặc coi thiếu dữ liệu là hồi phục; đừng biến tương quan giữa deploy và độ trễ thành kết luận nhân quả khi chưa có bằng chứng. Incident Commander chỉ xác nhận phục hồi khi các nhóm từng bị ảnh hưởng và các luồng phụ thuộc đã được kiểm chứng theo runbook. Sau đó, hãy dùng postmortem không đổ lỗi để cải thiện cảnh báo, SLI, khả năng drill-down, kiểm thử rollout và game day, nhằm phát hiện sớm hơn những nhóm người dùng trước đây bị che khuất.
