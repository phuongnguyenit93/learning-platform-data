# Circuit breaker, bulkhead và giới hạn đồng thời ở mức khái niệm

## 1. Khi một dịch vụ chậm làm cả hệ thống chậm theo

Một nền tảng thương mại điện tử dùng **Orders API** để xem đơn hàng. Trong quá trình xử lý, Orders API gọi thêm:

- **Payment API** để tra cứu trạng thái thanh toán.
- **Shipping API** để lấy dự kiến giao hàng.
- **Notification API** để gửi thông báo về những thay đổi quan trọng.

Giả sử Shipping API đột ngột mất kết nối hoặc phản hồi chậm từ 200 ms lên 15 giây. Mỗi request xem đơn giữ một worker, connection hoặc slot xử lý trong lúc chờ Shipping API. Khi nhiều request đến, số lời gọi đang chờ tăng nhanh, hàng đợi đầy và cuối cùng **Orders API cũng không phục vụ được những chức năng hoàn toàn không cần Shipping API**.

Sự cố ban đầu chỉ xảy ra tại một dependency, nhưng đã **lan truyền** (*cascading failure*) vì những tài nguyên dùng chung của Orders API bị chiếm hết. Ba cơ chế thường được cân nhắc để giảm rủi ro này:

1. **Circuit breaker:** hạn chế tiếp tục gửi lời gọi tới dependency đang có dấu hiệu không hoạt động tốt; thử phục hồi có kiểm soát.
2. **Bulkhead:** chia các nguồn lực hoặc miền tải thành những ngăn độc lập để một nhóm công việc không làm cạn kiệt toàn bộ hệ thống.
3. **Giới hạn đồng thời (concurrency limit):** quy định tối đa bao nhiêu thao tác đang thực thi cùng lúc tại một ranh giới, thường kết hợp từ chối sớm hoặc chờ trong thời hạn ngắn.

Trong chương **Độ tin cậy và hành vi khi có sự cố**, bài học xây dựng **mô hình tư duy** cho ba cơ chế, chỉ rõ chúng khác timeout, retry và rate limit thế nào, đồng thời liên hệ tới **hợp đồng HTTP của API**: phía gọi cần hiểu được phản hồi, thời gian chờ, kết quả chưa rõ và hành vi thử lại. Đây là phần của mô-đun `INTEGRATION_API_FUNDAMENTALS`, với mục tiêu thiết kế API như hợp đồng giao tiếp giữa các hệ thống và cân bằng độ tin cậy, hiệu năng, bảo mật và nhu cầu tích hợp.

> **Điểm cần nhớ:** Circuit breaker chọn **có nên gọi dependency lúc này không**; bulkhead xác định **sự cố được phép chiếm bao nhiêu phần tài nguyên**; concurrency limit giới hạn **số công việc đồng thời**. Chúng có thể dùng cùng nhau nhưng không thay thế cho nhau.

## 2. Ví dụ kiến trúc và ranh giới cần bảo vệ

Giả sử một request tới `GET /v1/orders/ORD-5831` đi qua hệ thống:

```mermaid
flowchart LR
    C["Client / ứng dụng đối tác"] --> G["API Gateway"]
    G --> O["Orders API"]
    O --> D[("Orders DB")]
    O --> P["Payment API"]
    O --> S["Shipping API"]
    O --> N["Notification API"]
```

Orders API có thể vẫn đọc đơn từ database và trạng thái thanh toán bình thường khi Shipping API chậm. Tuy nhiên, nếu mọi lời gọi downstream dùng chung một pool không được giới hạn, thì một nhóm request chờ Shipping API có thể chiếm hết:

- Thread hoặc worker xử lý.
- Connection tới dependency hoặc connection trong HTTP client pool.
- Bộ nhớ dùng giữ payload và trạng thái request.
- Slot trong executor, queue hoặc event-loop task.
- Khả năng xử lý tổng thể trước hạn chót của client.

**Ranh giới cần thiết kế không chỉ là inbound API Gateway.** Orders API vừa là **provider** đối với client, vừa là **consumer** của Payment, Shipping và Notification. Mỗi vai trò có những giới hạn và trách nhiệm riêng.

### 2.1. Hai mục tiêu cần đo tách biệt

| Mục tiêu | Câu hỏi |
| --- | --- |
| **Bảo vệ dependency đang sự cố** | Có cần ngừng gọi Shipping API trong thời gian nó liên tục timeout? |
| **Bảo vệ caller và dịch vụ trung gian** | Có cho phép hàng nghìn request ở Orders API cùng chờ Shipping API không? |

Circuit breaker tập trung vào quyết định gọi dependency. Bulkhead và concurrency limit tập trung vào **cách quản lý tài nguyên của dịch vụ gọi**. Một circuit breaker có thể đã phát hiện lỗi, nhưng trước khi nó chuyển sang trạng thái mở, nhiều request đã bị giữ lại; vì vậy vẫn cần giới hạn đồng thời và timeout.

### 2.2. Một hợp đồng độ tin cậy phải nêu điều gì?

Khi dependency lỗi, Orders API có thể:

- Trả **đơn hàng không có dự kiến giao hàng** nếu phần đó là thông tin tùy chọn và việc thiếu đã được mô tả rõ.
- Trả `503 Service Unavailable` nếu Shipping API là dependency **bắt buộc** để tạo response hợp lệ.
- Chuyển yêu cầu sang cơ chế xử lý bất đồng bộ, nhưng chỉ khi đã tiếp nhận bền vững và API có hợp đồng theo dõi trạng thái.
- Từ chối sớm một số thao tác để giữ khả năng xử lý cho các chức năng khác.

**Không được biến lỗi Shipping API thành `200 OK` với trường `deliveryEstimate = null` nếu client hiểu `null` là “chưa có lịch giao hàng” chứ không phải “không thể tra cứu”.** Khi dùng kết quả suy giảm (*degraded response*), cần biểu diễn rõ tình trạng dữ liệu.

## 3. Circuit breaker: ngắt lời gọi tới dependency đang gặp sự cố

### 3.1. Tại sao cần một circuit breaker?

Giả sử trong một phút, 90% request từ Orders API tới Shipping API bị timeout. Nếu Orders API tiếp tục gửi đầy đủ các request, nó sẽ:

1. Tiêu thụ tài nguyên tại chính nó cho những lời gọi ít có cơ hội thành công.
2. Tăng tải lên Shipping API vốn đang suy yếu.
3. Kéo dài thời gian phản hồi của request cha.
4. Khuếch đại sự cố nếu client tiếp tục retry.

**Circuit breaker** quan sát kết quả của một nhóm lời gọi phù hợp và, khi một chính sách ngưỡng cho thấy dependency không khỏe, **tạm ngừng cho phép những lời gọi thông thường đi qua**. Sau một khoảng thời gian, breaker có thể cho một số lời gọi thử đi qua để kiểm tra phục hồi.

Nó **không sửa** Shipping API, không thay thế timeout và cũng không bảo đảm service sẽ phục hồi sau một khoảng thời gian cố định. Nó là cơ chế **bảo vệ phía gọi và giảm áp lực lên dependency**.

### 3.2. Ba trạng thái khái niệm

| Trạng thái | Ý nghĩa | Xử lý một request mới |
| --- | --- | --- |
| **Closed (đóng)** | Đường gọi đang được cho phép và kết quả được quan sát | Gọi dependency; ghi nhận thành công, lỗi và lời gọi chậm |
| **Open (mở)** | Chính sách đánh giá đường gọi đang không đáng tin | **Fail fast** hoặc dùng fallback đã được cho phép; không gửi lời gọi thông thường |
| **Half-open (nửa mở)** | Cho một số lời gọi thử để kiểm tra phục hồi | Chỉ cho số lượng probe giới hạn; dựa vào kết quả để quyết định đóng/mở lại |

Lưu ý tên trạng thái lấy theo hình ảnh của **cầu dao điện**: breaker “closed” nghĩa là **mạch đang nối**, request được đi qua. “Open” nghĩa là **mạch ngắt**, request bị chặn khỏi dependency. Không được hiểu closed là “đã chặn”.

### 3.3. Sơ đồ chuyển trạng thái

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Ngưỡng lỗi/chậm đạt chính sách
    Open --> HalfOpen: Hết thời gian chờ trước khi probe
    HalfOpen --> Closed: Đủ probe thành công
    HalfOpen --> Open: Probe lỗi hoặc vượt ngưỡng
```

Đây là **mô hình đơn giản**. Một thư viện thực tế có thể thêm trạng thái disabled, forced-open, metrics-only hoặc các chính sách khác. Không phải mọi implementation đều chuyển sau **một** probe hoặc dùng cùng tiêu chí chuyển trạng thái.

### 3.4. Một dòng thời gian minh họa

```text
10:00:00  Closed: Shipping API đang đáp ứng bình thường.
10:01:00  Nhiều request tới Shipping API chậm hoặc lỗi.
10:01:10  Ngưỡng trong cửa sổ quan sát bị vượt; breaker chuyển Open.
10:01:11  Request mới không gọi Shipping API; Orders API fail fast/degrade.
10:01:40  Hết thời gian Open; breaker cho một số probe vào Half-open.
10:01:41  Probe thành công theo tiêu chí của hệ thống.
10:01:42  Breaker chuyển Closed và tăng dần lưu lượng như chính sách.
```

Các mốc thời gian và quyết định trên **chỉ là ví dụ**, không phải một thuật toán tiêu chuẩn. Breaker có thể vẫn Open nếu probe tiếp tục thất bại; nó cũng có thể đóng trở lại quá sớm nếu chỉ dựa vào một phản hồi thành công ngẫu nhiên.

## 4. Chọn tín hiệu mở circuit breaker như thế nào?

### 4.1. Không phải mọi HTTP status đều phản ánh lỗi của dependency

| Kết quả lời gọi downstream | Thường nên cân nhắc cho breaker? | Giải thích |
| --- | --- | --- |
| Timeout tới Shipping API | **Có**, thường là tín hiệu lỗi/chậm | Dependency hoặc đường kết nối đang không đáp ứng đúng hạn |
| Kết nối bị từ chối, reset hoặc lỗi DNS phù hợp | **Có**, tùy hạ tầng và phạm vi | Đường gọi không hoàn thành |
| `500`, `502`, `503`, `504` từ downstream | **Thường có**, theo chính sách | Lỗi dịch vụ hoặc proxy có thể báo dependency suy yếu |
| Phản hồi thành công nhưng rất chậm | **Có thể**, theo ngưỡng slow-call | Độ trễ lớn cũng gây cạn tài nguyên |
| `400` do request gửi sai dữ liệu | **Thường không** | Client có thể đang gửi request không hợp lệ; mở breaker không sửa được |
| `401`/`403` do credential hoặc quyền sai | **Thường không** | Cần sửa auth/config, không coi là dependency quá tải |
| `404` vì một tài nguyên không tồn tại | **Thường không** | Có thể là kết quả nghiệp vụ hợp lệ |
| `409` xung đột nghiệp vụ | **Thường không** | Không nhất thiết cho thấy service không khỏe |
| `429` quá quota | **Cần chính sách riêng** | Có thể cần điều tiết, `Retry-After` và quota control; không đếm mù như server outage |

Không nên đếm mọi response không phải `2xx` là “downstream failure”. Ví dụ client liên tục gửi một `orderId` không tồn tại thì `404` có thể tăng 100%, nhưng **mở breaker sẽ chặn cả những request hợp lệ khác** mà không giải quyết nguyên nhân.

Ngược lại, nếu service trả `200` nhưng mất 30 giây, hệ thống vẫn có thể không đáp ứng mục tiêu độ trễ. Một số circuit breaker đo **slow-call rate** cùng với failure rate.

### 4.2. Một chính sách ngưỡng minh họa

Giả sử breaker cho Shipping API dùng:

- Cửa sổ quan sát **20 lời gọi gần nhất**.
- Chỉ đánh giá tỷ lệ lỗi khi có **ít nhất 10 lời gọi** trong cửa sổ.
- Mở khi tỷ lệ **lỗi đủ điều kiện** từ 50% trở lên.
- Một lời gọi trên **2 giây** có thể được tính là chậm theo chính sách.
- Giữ Open **30 giây** rồi thử tối đa **3 probe** ở Half-open.
- Chỉ đóng trở lại nếu probe đạt điều kiện thành công đã công bố.

Tất cả các con số là **giả định để học cách suy luận**, không phải giá trị khuyến nghị mặc định cho production.

Ví dụ, nếu trong 20 lời gọi có 12 timeout và 8 thành công, tỷ lệ lỗi là 60% và đạt điều kiện mở. Nếu mới có một request rồi timeout, chính sách **minimum 10 calls** ngăn hệ thống vội kết luận một dependency không khỏe từ mẫu quá nhỏ.

### 4.3. Các sai lầm khi tính tỷ lệ lỗi

- Một endpoint hiếm khi được gọi có quá ít mẫu để kết luận ổn định.
- Ngược lại, một endpoint rất bận có thể gây quá nhiều lỗi trước khi breaker ghi nhận ngưỡng.
- Chỉ quan sát tỷ lệ thành công mà không xem độ trễ có thể bỏ sót nguy cơ hết connection/worker.
- Gộp lỗi xác thực hoặc validation do client gây ra vào lỗi dependency làm méo tín hiệu.
- Dùng một breaker duy nhất cho **mọi đối tác và mọi route** khiến lỗi của một dependency chặn các tác vụ không liên quan.
- Để breaker đóng/mở liên tục (*flapping*) vì probe quá ít, thiếu khoảng ổn định hoặc không có chính sách tăng tải.

Điều quan trọng là **định nghĩa đúng “call được bảo vệ” và “lỗi thuộc phạm vi breaker”**, rồi theo dõi trên tải thực tế.

## 5. Half-open không có nghĩa cho toàn bộ traffic quay lại

Khi hết thời gian Open, dependency **chưa chắc đã phục hồi**. Nếu mọi request đang chờ đồng loạt đi qua, một Shipping API vừa khởi động lại có thể lập tức quá tải lần nữa.

Vì vậy, Half-open thường:

1. Cho **một số lượng nhỏ** probe qua breaker.
2. Vẫn giới hạn concurrent calls của các probe.
3. Có timeout và deadline rõ ràng cho từng probe.
4. Quan sát đủ số lần thành công/thất bại phù hợp.
5. Chỉ mở lại traffic bình thường khi tiêu chí phục hồi thỏa.

Một probe thành công không chứng minh mọi endpoint, tenant hoặc vùng của dependency đã khỏe. Nếu dependency có nhiều chức năng, cần cân nhắc **breaker theo nhóm endpoint/hành vi** thay vì dùng một quyết định rộng không có cơ sở.

### 5.1. Probe cũng phải là lời gọi an toàn

Không nên dùng **một request thanh toán mới** hay **tạo giao hàng mới** chỉ để kiểm tra dependency đã hồi phục. Nếu probe có tác dụng phụ, có thể tạo giao dịch không mong muốn. Một lời gọi **đọc/health check phù hợp** có thể được dùng khi nó thật sự phản ánh đường gọi được bảo vệ; nhưng một endpoint health trả `200` không bảo đảm thao tác nghiệp vụ quan trọng cũng thành công.

Nếu thư viện breaker tự dùng **request nghiệp vụ thực** làm probe, cần bảo đảm request đó vẫn được thực hiện với đầy đủ xác thực, phân quyền, idempotency và deadline bình thường.

### 5.2. Có thể có nhiều breaker

Ví dụ:

```text
breaker.shipping.quote       -> Shipping API: dự kiến thời gian/phí
breaker.shipping.createLabel -> Shipping API: tạo nhãn có tác dụng phụ
breaker.payments.lookup      -> Payment API: tra cứu trạng thái
```

Một lỗi ở đường tạo nhãn **không nhất thiết** phải chặn tra cứu thanh toán. Nhưng quá nhiều breaker rất nhỏ cũng làm tăng độ phức tạp, mẫu thống kê ít và khó quản lý cấu hình. Phạm vi nên theo **failure domain** và dependency thực tế.

## 6. Bulkhead: không để một ngăn tài nguyên hỏng làm chìm tất cả

Tên gọi *bulkhead* xuất phát từ **vách ngăn trên tàu**: khi một khoang bị ngập, các khoang khác vẫn có thể hoạt động. Trong phần mềm, bulkhead **cô lập tài nguyên và tải** giữa các nhóm công việc.

Nếu Orders API có tổng 80 worker và mọi downstream call cạnh tranh trong một pool, 80 request chờ Shipping API có thể chiếm hết 80 worker. Khi dùng bulkhead, hệ thống có thể dành một phạm vi xử lý hạn chế cho các lời gọi Shipping API, giữ tài nguyên còn lại cho Payment và truy vấn đơn cơ bản.

### 6.1. Sơ đồ trước và sau cô lập

**Không có bulkhead:**

```mermaid
flowchart TD
    A["Inbound orders requests"] --> B["Pool tài nguyên dùng chung"]
    B --> P["Payment calls"]
    B --> S["Shipping calls chậm"]
    B --> D["Database reads"]
    S -.-> X["Nhiều slot bị giữ, chức năng khác thiếu slot"]
```

**Có bulkhead theo nhóm dependency:**

```mermaid
flowchart TD
    A["Inbound orders requests"] --> R["Phân loại công việc"]
    R --> P["Ngăn Payment: giới hạn riêng"]
    R --> S["Ngăn Shipping: giới hạn riêng"]
    R --> D["Ngăn đọc Orders DB: giới hạn riêng"]
    S --> X["Shipping chậm: ngăn Shipping có thể bão hòa"]
    P --> Y["Payment vẫn còn tài nguyên được bảo vệ"]
    D --> Z["Đọc đơn cơ bản vẫn còn tài nguyên"]
```

Các hộp trên mô tả **ranh giới logic**, không bắt buộc mỗi nhóm phải có hệ điều hành process, thread pool hoặc server riêng. Có thể dùng semaphore, pool độc lập, executor riêng, giới hạn queue, instance tách biệt hoặc phối hợp nhiều lớp theo kiến trúc.

### 6.2. Một số cách chia ngăn

| Cách phân chia | Mục tiêu | Điểm cần chú ý |
| --- | --- | --- |
| **Theo downstream dependency** | Shipping API chậm không chiếm hết tài nguyên Payment API | Cần xác định nhóm nào dùng chung tài nguyên thực sự |
| **Theo loại tác vụ** | Request tương tác nhanh không bị job xuất dữ liệu lớn chặn | Có chính sách ưu tiên và giới hạn backlog riêng |
| **Theo tenant/đối tác** | Một đối tác gửi tải cao không chiếm hết tài nguyên đối tác khác | Cân bằng công bằng, nhu cầu tenant lớn và số tenant |
| **Theo endpoint/route** | Tạo nhãn nặng không chặn GET tra cứu đơn | Tránh tạo quá nhiều pool nhỏ ít được sử dụng |
| **Theo tài nguyên vật lý** | Tách connection pool hoặc worker pool theo mức rủi ro | Cần tính tổng kết tới giới hạn máy/DB thực tế |

Không có một cách chia đúng cho mọi API. Nếu hai tác vụ vẫn chia sẻ một **database connection pool cực nhỏ** ở tầng sâu hơn, tách thread pool phía trên có thể **không thực sự ngăn lây lan sự cố**. Phải tìm được **tài nguyên bị tranh chấp**.

### 6.3. Bulkhead không phải sao chép vô hạn tài nguyên

Ví dụ dành 30 slot Shipping, 30 slot Payment, 20 slot cho database chỉ là cách minh họa. Nếu tổng mọi giới hạn vượt quá năng lực máy và DB, hệ thống vẫn quá tải. Nếu đặt giới hạn quá nhỏ, nhiều request có thể bị từ chối ngay cả khi các ngăn khác đang rảnh.

Cần đánh giá **mức cô lập, sử dụng tài nguyên và hiệu năng tổng thể**. Một số hệ thống có thể cho ngăn dùng chung phần công suất dự phòng theo chính sách, nhưng vẫn phải giữ **giới hạn bảo vệ** khi một nhóm tăng tải đột ngột.

### 6.4. Bulkhead có thể bảo vệ nhiều failure domain

Ví dụ một ứng dụng có:

- Thao tác đọc danh sách đơn (ưu tiên độ trễ thấp).
- Tạo nhãn vận chuyển (phụ thuộc Shipping API).
- Xuất báo cáo CSV (dùng CPU/DB nhiều).
- Gửi thông báo email (có thể xử lý bất đồng bộ).

Tách mỗi nhóm theo tài nguyên phù hợp giúp sự cố xử lý CSV không làm hàng đợi giao dịch thanh toán tăng vô hạn. Khi chuyển nhiệm vụ sang queue, **queue cũng cần giới hạn và điều phối**, nếu không backlog chỉ chuyển từ RAM của server sang broker.

## 7. Giới hạn đồng thời: tối đa bao nhiêu lời gọi đang chạy?

**Concurrency limit** là trần số công việc *in flight* — đã được nhận vào vùng xử lý và chưa kết thúc — tại một thời điểm. Nó khác với **rate limit**, vốn giới hạn số lần bắt đầu request trong một khoảng thời gian.

### 7.1. Một ví dụ cụ thể

Giả sử Orders API chỉ cho **tối đa 20 lời gọi Shipping API cùng lúc** trong một instance.

```text
Tại thời điểm t:
  15 request Shipping đang chờ -> nhận thêm tới 5 request.
  20 request đang chờ -> ngăn đã đầy.
  Request thứ 21 -> có thể chờ ngắn trong hàng đợi có giới hạn,
                    hoặc bị từ chối sớm theo chính sách.
```

Một implementation có thể dùng semaphore/pool để cấp phép:

```text
function callShippingWithLimit(request):
    permit = shippingBulkhead.tryAcquire(within = shortQueueDeadline)
    if permit not acquired:
        return controlledOverloadFailure()

    try:
        return callShipping(
            request,
            timeout = remainingDeadline(request)
        )
    finally:
        release(permit)
```

Đây là **mã giả**, không phải code production. Quan trọng:

- Phải **trả permit** khi thành công, lỗi, timeout và cancellation; nếu không, hệ thống bị “rò slot”.
- Nếu task không bị hủy thật ở downstream sau khi client ngừng chờ, cần xác định **slot được tính tới thời điểm nào**.
- Nếu request có nhiều retry, **mỗi lần gọi downstream thực tế** vẫn tiêu thụ slot và thời gian.
- Một giới hạn 20 **theo instance** không đồng nghĩa toàn cluster chỉ có 20 lời gọi; 10 instance có thể cho phép tới 200 nếu không có giới hạn toàn cục.

### 7.2. Concurrency limit khác rate limit

| Cơ chế | Đo cái gì? | Ví dụ | Bảo vệ chủ yếu |
| --- | --- | --- | --- |
| **Rate limit** | Request bắt đầu trong một khoảng thời gian | 100 request/giây cho một API key | Quota, công bằng, chống burst theo thời gian |
| **Concurrency limit** | Số request **đang xử lý cùng lúc** | Tối đa 20 lời gọi Shipping in flight | Worker, connection, RAM, khả năng downstream |
| **Queue limit** | Số request đang **chờ nhận slot** | Tối đa 30 request chờ | Tránh hàng đợi vô hạn, deadline bị tiêu hao |
| **Timeout/deadline** | Thời gian cho một tác vụ/lời gọi | 1,5 giây cho một lời gọi downstream | Giới hạn thời gian giữ tài nguyên |
| **Circuit breaker** | Có nên mở đường tới dependency không? | Ngắt khi failure rate cao | Giảm lời gọi vô ích khi dependency suy yếu |
| **Bulkhead** | Tải của một nhóm được chiếm phạm vi tài nguyên nào? | Shipping và Payment có ngăn riêng | Cô lập sự cố, giữ công suất cho nhóm khác |

Một client có thể gửi chỉ **20 request/giây**, thấp hơn rate limit 100 request/giây, nhưng nếu mỗi request chờ 5 giây, số lời gọi đồng thời vẫn có thể tăng cao. Vì vậy **rate limit không thay thế concurrency limit**.

### 7.3. Little's Law giúp hiểu mối quan hệ tải và độ trễ

Trong một hệ thống tương đối ổn định, có thể tham khảo định luật Little:

\[
L = \lambda W
\]

Trong đó:

- `L` là số công việc trung bình đang ở trong hệ thống.
- `\lambda` là tốc độ hoàn tất/đến trung bình phù hợp với hệ thống ổn định.
- `W` là thời gian trung bình một công việc ở trong hệ thống.

Giả sử có **80 lời gọi/giây** và thời gian xử lý trung bình **0,25 giây**, số lời gọi đồng thời trung bình ở phạm vi đang xét xấp xỉ:

\[
L = 80 \times 0.25 = 20
\]

Nếu độ trễ tăng lên **2 giây** mà lưu lượng thực sự hoàn thành với cùng tốc độ và hệ thống vẫn đạt trạng thái ổn định, số công việc đồng thời trung bình có thể tới:

\[
L = 80 \times 2 = 160
\]

Đây là **mô hình quan hệ**, không phải dự báo chắc chắn khi hệ thống đã quá tải. Khi đã có timeout, từ chối request, backlog hoặc throughput giảm, các giả định và đại lượng phải được đo lại. Nó giải thích vì sao **dependency chậm có thể làm tăng số request in flight ngay cả khi lượng request đến không tăng**.

### 7.4. Chọn giới hạn thấp quá hay cao quá đều có giá

- **Quá thấp:** nhiều request hợp lệ bị chặn hoặc phải chờ khi hệ thống vẫn còn công suất sử dụng được.
- **Quá cao:** lỗi chậm có thể tiêu thụ quá nhiều connection, thread và bộ nhớ trước khi cơ chế bảo vệ phát huy tác dụng.
- **Queue quá dài:** tỷ lệ bị từ chối có thể thấp nhưng latency cực cao, nhiều client đã timeout trước khi request được xử lý.
- **Trần cố định không xét khác biệt:** một phép đọc cache và một lệnh mua nhãn có chi phí khác nhau; cùng một slot chưa phản ánh tải thực.

Giới hạn phù hợp phải được **đo và điều chỉnh** theo tải, độ trễ, ngân sách tài nguyên và mức phục vụ, không có con số “20” hoặc “100” mặc định đúng cho mọi API.

## 8. Backpressure và bounded queue: từ chối sớm tốt hơn đợi vô hạn

Giả sử ngăn Shipping có 20 slot, thêm 10 request đang chờ và 500 request mới tiếp tục đến. Nếu không có giới hạn queue, các request sẽ xếp hàng dài, tiêu thụ bộ nhớ và đến lượt khi client đã bỏ cuộc.

**Backpressure** là cách buộc phía phát sinh công việc điều chỉnh tốc độ khi phía nhận không còn năng lực xử lý kịp. Các biểu hiện có thể gồm:

- Từ chối sớm request mới kèm lỗi overload rõ ràng.
- Giảm số request được tiếp nhận/đẩy downstream.
- Dừng đọc thêm dữ liệu hoặc giới hạn prefetch trong worker/stream.
- Điều tiết phía client dựa trên quota, retry advice và thời gian chờ.
- Chuyển việc phù hợp sang queue **có giới hạn**, có cách báo trạng thái được cam kết.

### 8.1. Không phải cứ thêm queue là tăng độ tin cậy

Nếu một request có deadline tổng **3 giây**, đã chờ slot **2,8 giây** thì còn **0,2 giây** cho kết nối, xử lý và trả response. Đưa nó vào downstream có thể chỉ làm phí tài nguyên.

Hệ thống nên xét **remaining deadline**, thời gian chờ queue và lợi ích thực tế của việc nhận thêm request. Một hàng đợi ngắn, có giới hạn và có thể từ chối sớm thường giúp giữ **độ trễ dự đoán được** hơn hàng đợi vô hạn.

### 8.2. Admission control và response chính xác

Admission control quyết định **request có được nhận vào vùng xử lý hay không** dựa trên năng lực và chính sách. Nếu không được nhận, response nên mô tả đúng bản chất:

- Caller vượt quota theo chính sách của chính caller: có thể `429 Too Many Requests`.
- Service không có khả năng phục vụ tạm thời do quá tải hệ thống hoặc dependency: có thể `503 Service Unavailable`.
- Đã tiếp nhận bền vững để xử lý bất đồng bộ: `202 Accepted` có thể phù hợp **nếu có cam kết lưu job và cơ chế theo dõi**, không dùng chỉ để che việc service không có năng lực.

**Không trả `202` khi server thực ra chỉ bỏ request đi sau khi nhận**. Khi đã phát hành `202` cho một tác vụ, API cần có nghĩa vụ rõ ràng về trạng thái, thất bại cuối cùng, thời hạn lưu job và cách consumer kiểm tra.

## 9. Timeout, retry và deadline phải phối hợp với ba cơ chế

### 9.1. Timeout giới hạn một lời gọi, deadline giới hạn cả hành trình

Giả sử client cho Orders API tối đa **3 giây** để trả kết quả. Orders API phải chia thời gian cho:

```text
Đọc order từ DB
+ Tra cứu Payment
+ (nếu cần) Tra cứu Shipping
+ Xử lý kết quả/serialize
+ Chuyển response qua mạng
```

Không nên cấp riêng **3 giây cho mỗi dependency rồi thêm 3 giây cho mỗi lần retry**, vì tổng thời gian có thể vượt nhiều lần mục tiêu của request cha.

Một **deadline tổng** giúp các lời gọi con không được tiếp tục dùng tài nguyên khi kết quả không còn hữu ích. Timeout kết nối, timeout đọc và tổng deadline có thể khác nhau; phải hiểu chúng bảo vệ phần nào trong đường gọi.

### 9.2. Retry không phải thuốc chữa mọi sự cố

Khi Shipping API lỗi tạm thời, thử lại có thể giúp nếu lỗi thoáng qua. Nhưng retry vô hạn dễ gây:

- Thêm số request tới dependency đang suy yếu.
- Nhiều request cùng chờ và chiếm hết bulkhead.
- Tăng failure rate và khiến breaker mở lâu hơn.
- Retry storm khi nhiều client cùng dùng một khoảng chờ giống nhau.

Retry nên có:

1. **Giới hạn attempts hoặc retry budget.**
2. **Deadline tổng**; không retry khi không còn đủ thời gian.
3. **Backoff và jitter** để tránh gọi đồng loạt.
4. **Phân loại lỗi**: không retry tự động lỗi validation/quyền như thể lỗi tạm thời.
5. **Kiểm tra tính an toàn của thao tác**: GET khác POST tạo thanh toán hoặc nhãn vận chuyển.
6. **Hạn chế retry ở nhiều tầng**: nếu gateway, SDK và service đều retry 3 lần, số lời gọi có thể bị nhân lên đáng kể.

Ví dụ một request từ client đến Orders API, Orders API gọi Shipping API. Nếu cả client lẫn Orders API đều retry tối đa 3 lần không phối hợp, một ý định có thể dẫn tới **tới 9 lời gọi Shipping**, chưa kể lớp khác. Con số minh họa giả định mỗi tầng thực hiện đúng 3 attempts và không có cơ chế dừng sớm.

### 9.3. Circuit breaker và retry ảnh hưởng nhau thế nào?

Một bố trí logic:

```mermaid
flowchart TD
    A["Orders request, có deadline"] --> B["Chọn chính sách retry"]
    B --> C["Circuit breaker quyết định cho gọi?"]
    C -->|Open| X["Fail fast / fallback theo hợp đồng"]
    C -->|Closed hoặc probe Half-open| D["Lấy slot bulkhead / concurrency"]
    D -->|Không có slot trong thời hạn| Y["Overload có kiểm soát"]
    D -->|Được nhận| E["Gọi Shipping với timeout"]
    E -->|Thành công| F["Trả kết quả"]
    E -->|Lỗi| G{"Còn budget và retry an toàn?"}
    G -->|Có| H["Backoff có jitter"]
    H --> C
    G -->|Không| X
```

Sơ đồ nhấn mạnh **mỗi retry phải chịu lại chính sách bảo vệ**. Thứ tự wrapper cụ thể có thể khác theo thư viện và cách định nghĩa breaker metrics: nếu retry nằm **bên trong** breaker, breaker có thể quan sát **kết quả cuối của cả chuỗi retry**; nếu nằm **ngoài**, nó có thể thấy từng attempt. Cần thiết kế và kiểm thử rõ **đơn vị lời gọi mà breaker đếm**.

### 9.4. Retry của thao tác ghi phải tính đến kết quả chưa rõ

Một request:

```http
POST /v1/shipments HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: create-shipment-ORD-5831-01

{"orderId":"ORD-5831","carrierId":"CAR-17"}
```

có thể đã được Shipping API ghi thành công trước khi đường truyền timeout. Circuit breaker, bulkhead hay concurrency limit **không tự biết thao tác POST đã commit hay chưa**. Nếu Orders API retry sau khi breaker đóng lại, cần **giữ nguyên idempotency key** cho cùng ý định nếu dependency có cam kết chống lặp, hoặc đối soát trạng thái trước khi gửi tiếp.

**Một circuit breaker Open chỉ ngăn lời gọi mới đi qua; nó không hủy hay rollback mọi lời gọi đã được chấp nhận trước đó.**

## 10. Ba cơ chế kết hợp ra sao trong một tình huống thực?

### 10.1. Trước sự cố

Orders API nhận 80 request/giây, trong đó 25 request/giây cần Shipping. Shipping đáp ứng nhanh; concurrency thực tế trong ngăn Shipping thấp hơn trần đã đặt. Circuit breaker ở trạng thái **Closed**.

### 10.2. Trong sự cố

Shipping API chậm đáng kể và nhiều lời gọi timeout. Ban đầu các slot Shipping bị chiếm nhanh. Khi concurrency limit đạt trần:

- Những request khác cần Shipping có thể bị từ chối sớm hoặc đi vào queue ngắn có giới hạn.
- Những phần không phụ thuộc Shipping **vẫn có khả năng hoạt động** nhờ bulkhead, nếu các tài nguyên còn lại được cô lập đúng.
- Circuit breaker thu thập tín hiệu từ các lời gọi đã được phép đi qua, rồi có thể chuyển **Open** khi đạt ngưỡng.

Một phần Orders API có thể tiếp tục xử lý yêu cầu chỉ đọc trạng thái đơn. Với request buộc phải có xác nhận Shipping trước khi hoàn tất, service có thể trả lỗi tạm thời có cấu trúc thay vì dựng kết quả “thành công” sai.

### 10.3. Khi phục hồi

Sau thời gian Open, breaker thử một số **probe Half-open**. Concurrency limit vẫn bảo vệ số probe đang chạy; bulkhead bảo đảm những lời gọi thử chưa được dùng hết tài nguyên nhóm khác.

Khi Shipping hoạt động đủ ổn định, breaker có thể Closed. Nhưng nếu hàng chục nghìn client đang chờ cùng retry ngay lập tức, phụ thuộc có thể quá tải lần nữa. Vì vậy **backoff, jitter, giới hạn đồng thời và chính sách tăng lại lưu lượng** vẫn quan trọng sau khi breaker đóng.

### 10.4. Bảng tổng hợp “ai làm gì?”

| Sự kiện | Circuit breaker | Bulkhead | Concurrency limit |
| --- | --- | --- | --- |
| Shipping API timeout liên tục | Có thể Open để giảm lời gọi mới | Ngăn Shipping không chiếm tài nguyên Payment | Chặn số request Shipping đang chờ tăng vô hạn |
| Một tenant gửi quá nhiều báo cáo | Không phải cơ chế chính nếu báo cáo không lỗi dependency | Cô lập tài nguyên tenant/job | Giới hạn số report đang chạy |
| Dependency phục hồi chậm | Half-open probe có kiểm soát | Các nhóm khác còn tài nguyên | Giới hạn số probe/lời gọi phục hồi |
| Client gửi 1.000 request/giây nhưng service vẫn nhanh | Breaker có thể vẫn Closed | Tách nhóm tải nếu cần | Giới hạn in-flight, nhưng vẫn cần rate limit/quota |
| Request POST đã commit nhưng response timeout | Không biết kết quả nghiệp vụ | Không biết kết quả nghiệp vụ | Không biết kết quả nghiệp vụ |

Hàng cuối rất quan trọng: các cơ chế **khả dụng** không thay thế **tính lũy đẳng, đối soát và tính nhất quán** của dữ liệu.

## 11. Thiết kế fallback và graceful degradation không được che giấu lỗi

Khi Shipping API tạm không khả dụng, không phải lúc nào Orders API cũng phải từ chối toàn bộ request. Nếu khách hàng chỉ muốn xem danh sách sản phẩm đã đặt, dự kiến giao hàng có thể là dữ liệu phụ.

### 11.1. Ví dụ suy giảm được công bố rõ

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "orderId": "ORD-5831",
  "status": "CONFIRMED",
  "totalAmountMinor": 850000,
  "currency": "VND",
  "shippingEstimate": {
    "availability": "UNAVAILABLE",
    "estimatedDeliveryAt": null,
    "reasonCode": "SHIPPING_ESTIMATE_TEMPORARILY_UNAVAILABLE"
  }
}
```

Hợp đồng ví dụ cho phép **trả dữ liệu đơn hàng chính xác** với một vùng thông tin phụ có trạng thái `UNAVAILABLE`. Trong một API khác, thông tin ước tính có thể là bắt buộc và phải thất bại toàn request. Điều quyết định là **ý nghĩa mà consumer đã được hứa**.

Không điền bừa `estimatedDeliveryAt` bằng một mốc mặc định có vẻ hợp lệ: người dùng hoặc hệ thống downstream có thể lập kế hoạch vận chuyển dựa trên dữ liệu sai.

### 11.2. Fallback về dữ liệu cache

Nếu dùng ước tính giao hàng được lưu từ trước, hãy công bố:

- **Nguồn dữ liệu:** cache hay realtime.
- **Thời điểm cập nhật:** ví dụ `asOf` theo RFC 3339.
- **Giới hạn độ cũ:** cache còn dùng được trong điều kiện nào.
- **Phạm vi quyền:** dữ liệu cache phải thuộc đúng đơn/tenant/người dùng hiện tại.
- **Độ tin cậy nghiệp vụ:** có thể hiển thị tham khảo hay dùng để ra quyết định tự động?

Ví dụ:

```json
{
  "shippingEstimate": {
    "availability": "STALE",
    "estimatedDeliveryAt": "2026-11-29T10:00:00+07:00",
    "asOf": "2026-11-27T08:30:00Z"
  }
}
```

**Không dùng dữ liệu cache cũ cho quyết định rủi ro cao** như xác nhận thanh toán, cấp quyền truy cập hay xác thực số dư chỉ vì dependency tạm chậm. Fallback phải phù hợp **ngữ nghĩa nghiệp vụ**, không chỉ làm dashboard “vẫn xanh”.

### 11.3. Fallback không biến một lệnh ghi thành thành công giả

Nếu request `POST /v1/payments` cần thực hiện giao dịch thật, khi Payment API không khả dụng, server không thể trả `201 Payment Created` chỉ dựa trên một payload giả. Có thể từ chối `503` hoặc tiếp nhận xử lý sau bằng `202` **khi hệ thống thực sự có cơ chế hàng đợi bền vững, trạng thái và bảo đảm được công bố**.

Không đánh đồng “trang vẫn hiển thị” với “tác vụ nghiệp vụ hoàn tất”.

## 12. Từ cơ chế nội bộ tới HTTP error contract

Client bên ngoài thường **không cần biết breaker đang Open hay Half-open**, nhưng cần biết request thất bại vì điều kiện nào và nên làm gì tiếp.

### 12.1. Phân biệt 429, 503, 504 và 502

| HTTP status | Tình huống thường phù hợp | Điều client không nên suy ra |
| --- | --- | --- |
| `429 Too Many Requests` | Consumer vượt chính sách tốc độ/quota được công bố | Server chắc chắn hỏng |
| `503 Service Unavailable` | Service tạm không phục vụ vì quá tải, bảo trì hoặc dependency bắt buộc không khả dụng | Lệnh ghi trước đó chắc chắn chưa thực hiện |
| `504 Gateway Timeout` | Thành phần đóng vai trò gateway/proxy không nhận phản hồi upstream kịp | Upstream chắc chắn rollback |
| `502 Bad Gateway` | Gateway/proxy nhận phản hồi không hợp lệ từ upstream theo ngữ nghĩa HTTP | Mọi lỗi business validation đều là 502 |
| `500 Internal Server Error` | Server gặp điều kiện không mong đợi | Mọi 500 đều nên retry không giới hạn |
| `202 Accepted` | Server đã tiếp nhận để xử lý sau theo hợp đồng | Kết quả nghiệp vụ đã thành công |

Một API backend có thể chọn `503` khi breaker mở và dependency bắt buộc không thể truy cập. Nếu chính server là gateway/proxy và upstream timeout, `504` có thể phù hợp. **Đừng bịa ra `429` chỉ vì một circuit breaker đang Open** nếu caller không vi phạm quota của mình.

### 12.2. Response lỗi tạm thời minh họa

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 10
Cache-Control: no-store
X-Request-Id: req-7731

{
  "type": "https://api.example.test/problems/temporary-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "DEPENDENCY_TEMPORARILY_UNAVAILABLE",
  "detail": "Chức năng này tạm thời không thể hoàn tất. Hãy thử lại theo hướng dẫn.",
  "requestId": "req-7731"
}
```

Hợp đồng ví dụ dùng **Problem Details** với trường mở rộng `code` và `requestId`. `Retry-After: 10` là hướng dẫn **chờ một khoảng thời gian**, không phải chứng cứ chắc chắn dependency sẽ phục hồi sau đúng 10 giây hoặc retry một lệnh ghi là an toàn.

Không trả ra:

```json
{
  "internalHost": "shipping-db.internal",
  "breakerState": "OPEN",
  "stackTrace": "..."
}
```

trong một response công khai chỉ để giúp debug. Có thể giữ những chi tiết vận hành ở logs/metrics có phân quyền.

### 12.3. Khi concurrency limit từ chối sớm

Nếu Orders API không còn slot trong ngăn Shipping, có thể trả `503` theo hợp đồng nếu đó là thiếu công suất tạm thời. Nếu tình huống là **quota riêng của client**, `429` có thể đúng. Một response nên có mã lỗi machine-readable để client phân biệt:

```json
{
  "type": "https://api.example.test/problems/temporary-overload",
  "title": "Service temporarily overloaded",
  "status": 503,
  "code": "CAPACITY_TEMPORARILY_EXCEEDED",
  "detail": "Chưa thể phục vụ yêu cầu do giới hạn công suất tạm thời."
}
```

**Không bắt buộc provider công bố con số worker/slot thực tế**, vì đây là chi tiết triển khai có thể thay đổi. Hợp đồng nên nêu **ngữ nghĩa ổn định**: tạm thời không khả dụng, có thể retry theo điều kiện nào, có request ID và cách đối chiếu lệnh ghi.

## 13. An toàn dữ liệu khi fail fast, timeout và thử lại

### 13.1. Circuit breaker không thực hiện rollback

Giả sử Orders API gửi yêu cầu **tạo nhãn vận chuyển**. Shipping API có thể đã mua nhãn xong nhưng response bị mất. Orders API quan sát timeout và sau đó circuit breaker chuyển Open.

Hãy tách hai trạng thái:

| Phía quan sát | Điều biết được |
| --- | --- |
| **Orders API** | Lời gọi tới Shipping chưa trả kết quả đáng tin trong deadline |
| **Shipping API** | Có thể đã commit việc mua nhãn hoặc chưa |

Breaker Open chỉ ảnh hưởng **những lời gọi tiếp theo** đi qua nó. Nó không bảo đảm xóa nhãn đã tạo, không thay thế **idempotency key**, và không làm hồi phục một transaction đã ở hệ thống khác.

### 13.2. Phải giữ cùng ý định khi retry thao tác có tác dụng phụ

Nếu Shipping API công bố `Idempotency-Key` cho thao tác tạo nhãn, Orders API nên lưu một key ổn định cho **ý định mua nhãn cụ thể**, giữ cùng payload và key qua các lần thử lại được phép.

Khi nhận `503` hoặc timeout mà kết quả chưa rõ, client có thể:

1. Tra cứu operation/resource theo định danh nghiệp vụ nếu API hỗ trợ.
2. Retry có kiểm soát với **cùng key** nếu downstream có bảo đảm chống lặp.
3. Dừng và chuyển đối soát nếu không đủ thông tin an toàn.

**Sinh key mới để “thoát breaker” hoặc để thử lại thanh toán mơ hồ có thể tạo thêm giao dịch.** Một giới hạn concurrency và circuit breaker tốt vẫn cần được bổ sung bằng chiến lược nhất quán dữ liệu.

### 13.3. Không dùng fallback cho quyền truy cập

Nếu dependency chịu trách nhiệm phân quyền tenant không khả dụng, Orders API **không thể mặc định cho phép** chỉ vì “circuit breaker đang Open”. Một số dữ liệu public/cache có thể còn được phục vụ theo chính sách đã xác minh; nhưng với quyết định quyền nhạy cảm chưa đủ căn cứ, nguyên tắc an toàn là **không cấp quyền ngoài chính sách**.

Bulkhead, timeout và fallback không thay thế authentication, object-level authorization hay việc bảo vệ dữ liệu cá nhân trong cache.

## 14. Chọn phạm vi bảo vệ: theo route, dependency hay tenant?

### 14.1. Không đặt mọi thao tác trong một breaker duy nhất

Ví dụ không phù hợp:

```text
globalBreaker: mọi lời gọi Orders, Payments, Shipping đều dùng chung.
```

Shipping API lỗi có thể làm breaker Open và **chặn cả Payment API đang khỏe**, dù không cùng failure domain. Thay vào đó, có thể dùng breaker riêng cho những đường gọi thực sự có đặc tính lỗi tương đồng.

### 14.2. Không tạo một pool quá nhỏ cho mọi tenant

Nếu một tenant rất nhỏ có lưu lượng đột biến, giới hạn riêng có thể bảo vệ tenant khác. Nhưng tách một thread pool cố định cho **mỗi tenant trong hàng chục nghìn tenant** có thể tốn tài nguyên và khó quản lý hơn lợi ích mang lại.

Một cách thiết kế là kết hợp:

- **Giới hạn toàn dịch vụ** để không vượt năng lực host/cluster.
- **Giới hạn theo downstream** để tránh một dependency chiếm toàn bộ.
- **Quota/concurrency per-tenant** ở nơi cần bảo đảm công bằng.
- **Queue có giới hạn** và chính sách ưu tiên minh bạch.

Khi đặt nhiều tầng giới hạn, cần biết **tầng nào từ chối** để xử lý lỗi và metrics chính xác.

### 14.3. Tính năng nền và tính năng quan trọng có mức ưu tiên khác

Ví dụ Notifications có thể tạm chậm mà không làm `GET /orders` lỗi; nhưng Payment có thể là bắt buộc trước khi xác nhận đơn đã thanh toán. Không nên dùng một fallback giống nhau cho hai nhóm.

| Loại dependency | Ví dụ | Ứng xử khi tạm lỗi |
| --- | --- | --- |
| **Bắt buộc để đúng nghiệp vụ** | Kiểm tra thanh toán trước khi xác nhận hoàn tất | Từ chối/đợi hợp lệ/đối soát; không báo thành công giả |
| **Tùy chọn, có thể suy giảm** | Dự kiến giao hàng trên trang xem đơn | Có thể trả `UNAVAILABLE` hoặc cache có `asOf` |
| **Có thể bất đồng bộ** | Gửi email sau khi đơn được xác nhận | Ghi outbox/job bền vững; xử lý và retry sau |
| **Chỉ dùng quan sát** | Analytics/telemetry | Không nên chặn request nghiệp vụ nếu phù hợp chính sách |

Xác định phân loại dependency ngay từ thiết kế API giúp người dùng hiểu được điều gì được bảo đảm khi hệ thống gặp sự cố.

## 15. Quan sát và điều chỉnh ba cơ chế

Không nên chỉ ghi “Circuit breaker bật = hệ thống đã an toàn”. Cần biết lượng request nào bị từ chối, thời gian chờ còn lại và tác động lên tỷ lệ thành công nghiệp vụ.

### 15.1. Các metrics có ích

| Nhóm | Tín hiệu nên đo | Ý nghĩa |
| --- | --- | --- |
| Circuit breaker | Closed/Open/Half-open theo dependency | Hiểu trạng thái và tần suất chuyển |
| Circuit breaker | Lỗi được tính, slow calls, số sample | Kiểm tra ngưỡng dựa trên dữ liệu phù hợp |
| Circuit breaker | Request bị fail-fast, probes thành công/thất bại | Đo tác động và khả năng phục hồi |
| Bulkhead | Slot được sử dụng theo nhóm | Xác định ngăn đang bão hòa |
| Bulkhead | Số request bị từ chối và nguyên nhân | Phát hiện phân bổ công suất thiếu hợp lý |
| Concurrency | In-flight, giới hạn và số request chờ | Phát hiện cạn slot/hàng đợi |
| Latency | p50/p95/p99 theo operation/dependency | Đo tail latency thay vì chỉ trung bình |
| Timeout/retry | Retry count, backoff, deadline exceeded | Phát hiện retry amplification |
| Nghiệp vụ | Tỷ lệ đơn xem thành công, nhãn được tạo, giao dịch đối soát | Đảm bảo hệ thống thật sự hữu ích |
| Hạ tầng | CPU, memory, connection pool, thread pool | Kiểm tra giới hạn logic khớp tài nguyên thực |

**Không dùng nguyên ID tài nguyên, idempotency key hoặc URL chứa secret làm label metrics** vì có thể tạo số lượng series rất lớn và rò rỉ dữ liệu. Gắn nhãn theo tên dependency/operation đã chuẩn hóa, environment và nhóm trạng thái có kiểm soát.

### 15.2. Tín hiệu cần cảnh giác

- Breaker luôn Open: dependency thực sự đang lỗi kéo dài hoặc ngưỡng/phân loại lỗi cấu hình sai.
- Breaker luôn Closed dù request timeout nhiều: tín hiệu lỗi không được thu thập đúng hoặc phạm vi breaker quá rộng.
- Breaker chuyển Open/Closed liên tục: probe/tuning thiếu ổn định, dependency phục hồi không bền.
- Bulkhead thường xuyên đầy nhưng CPU còn rảnh: có thể giới hạn quá thấp hoặc đang chờ network/DB; cần phân tích trước khi tăng.
- Queue ngày càng dài: **capacity mismatch**; thêm chỗ chờ có thể chỉ làm tăng timeout.
- Tỷ lệ request 2xx vẫn cao nhưng `shippingEstimate.availability = UNAVAILABLE` liên tục: service đang suy giảm nhưng chỉ nhìn status HTTP sẽ bỏ sót.
- Client retry ồ ạt sau `Retry-After`: thiếu jitter, tất cả cùng dùng một mốc chờ.

### 15.3. Điều chỉnh bằng thử nghiệm có kiểm soát

Tuning nên dựa trên:

1. Tải bình thường và tải đột biến.
2. Phân phối latency của dependency.
3. Công suất DB, connection pool, CPU và giới hạn downstream.
4. Số lượng instance và phạm vi giới hạn (local/global).
5. Mục tiêu độ trễ, error budget và mức ưu tiên nghiệp vụ.
6. Hành vi khi tăng instance, dependency chết nửa chừng hoặc phục hồi.

Đừng lấy các con số trong bài này làm cấu hình mặc định cho production. Cần thử nghiệm trên môi trường có **fault injection và đo hậu điều kiện**.

## 16. Lỗi triển khai điển hình

| Sai lầm | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| Chỉ dùng timeout, không giới hạn in-flight | Nhiều lời gọi chậm vẫn chiếm tài nguyên tới trước timeout | Bounded concurrency/bulkhead |
| Chỉ dùng rate limit | Latency tăng vẫn có thể tích lũy nhiều request in flight | Kết hợp concurrency limit |
| Circuit breaker đếm tất cả 4xx là lỗi hạ tầng | Caller gửi request sai làm breaker Open | Phân loại lỗi theo hợp đồng |
| Một breaker chung mọi dependency | Lỗi Shipping chặn Payment | Phân phạm vi theo failure domain |
| Half-open cho mọi request vào một lúc | Dependency vừa phục hồi bị quá tải lại | Giới hạn probes, tăng tải có kiểm soát |
| Bulkhead chia pool nhưng backend dùng một connection pool chung quá nhỏ | Sự cố vẫn lây lan ở tầng DB | Xác định đúng điểm tranh chấp thật |
| Hàng đợi vô hạn | RAM tăng, latency cao, nhiều request quá deadline | Queue có giới hạn, admission control |
| Quên trả permit sau lỗi/cancellation | Ngăn bị kẹt và từ chối vĩnh viễn | Cleanup/finally và xử lý task lifecycle |
| Mỗi tầng đều retry không phối hợp | Số lời gọi downstream nhân lên | Retry budget, deadline và phân trách nhiệm |
| Dùng `429` cho mọi lần breaker Open | Consumer hiểu sai lỗi quota | Chọn `503` khi phù hợp với overload/dependency |
| Trả `200` với dữ liệu giả/`null` mơ hồ | Client ra quyết định sai | Fallback có nghĩa, đánh dấu `UNAVAILABLE`/`STALE` |
| Trả `202` nhưng không có job bền vững | Client tin request được nhận, nhưng công việc mất | Chỉ `202` khi có hợp đồng operation và lưu bền vững |
| Timeout của POST được xem là chưa commit | Retry tạo trùng | Idempotency/reconciliation |
| Dùng fallback “allow all” khi authorization service lỗi | Rò rỉ/quyền truy cập trái phép | Fail closed theo chính sách nhạy cảm |
| Không giới hạn số breaker/pool theo tenant | Cấu hình quá phức tạp và tốn tài nguyên | Phân ngăn theo nhu cầu thực tế |

## 17. Ma trận kiểm thử Circuit breaker, bulkhead và concurrency limit

Một bài kiểm thử tốt cần quan sát **request nào đi tới dependency, request nào bị từ chối, tài nguyên nào còn sẵn** và **các tác dụng phụ nghiệp vụ**, không chỉ status HTTP.

| Mã | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| CB01 | Dependency khỏe, breaker Closed | Lời gọi đi qua, kết quả đúng |
| CB02 | Lỗi đủ ngưỡng trong cửa sổ | Breaker chuyển Open theo chính sách |
| CB03 | Chỉ có một lỗi, chưa đủ sample tối thiểu | Không mở breaker quá sớm |
| CB04 | 400 do client gửi sai dữ liệu | Không đếm là lỗi hạ tầng nếu chính sách loại trừ |
| CB05 | Dependency trả 200 nhưng rất chậm | Slow-call metric/threshold hoạt động nếu bật |
| CB06 | Breaker Open, có request mới | Không gửi lời gọi thông thường tới dependency |
| CB07 | Hết thời gian Open | Chỉ số probe được phép đi qua trong Half-open |
| CB08 | Probe Half-open thất bại | Breaker trở Open theo chính sách |
| CB09 | Đủ probe thành công | Breaker chuyển Closed, không bùng lưu lượng không kiểm soát |
| CB10 | Breaker riêng Shipping Open | Các lời gọi Payment không bị chặn sai bởi breaker Shipping |
| BH01 | Ngăn Shipping đầy vì timeout | Request chỉ dùng Payment/Orders DB vẫn có tài nguyên theo cam kết |
| BH02 | Hệ thống có shared connection pool nhỏ | Kiểm thử cho thấy ngăn cách logic có bảo vệ được bottleneck thực |
| BH03 | Tenant A tăng tải đột biến | Tenant B vẫn đạt mức tối thiểu nếu có chính sách cô lập |
| CC01 | Đúng giới hạn 20 lời gọi đồng thời | Không vượt trần trong phạm vi được công bố |
| CC02 | Request thứ 21 tới khi không có slot | Chờ ngắn hoặc fail fast theo chính sách |
| CC03 | Lời gọi kết thúc thành công | Slot được trả |
| CC04 | Lời gọi timeout, lỗi hoặc bị hủy | Slot được trả đúng lifecycle, không rò permit |
| CC05 | Queue đạt trần | Không tiếp nhận vô hạn hoặc tiêu thụ RAM không giới hạn |
| CC06 | Nhiều instance backend | Giới hạn local/global đúng phạm vi; không suy nhầm toàn cluster |
| RT01 | Retry với backoff+jitter | Không đồng loạt dồn tải sau khi dependency phục hồi |
| RT02 | Deadline request cha sắp hết | Không tạo downstream call còn vượt deadline |
| RT03 | Gateway, SDK và service cùng có retry | Tổng số attempts có giới hạn và quan sát được |
| RT04 | POST downstream đã commit nhưng response timeout | Không tạo hiệu ứng thứ hai do retry nếu hợp đồng chống lặp |
| FB01 | Shipping estimate là optional và dependency lỗi | Response suy giảm có `availability` rõ, dữ liệu chính vẫn đúng |
| FB02 | Payment là dependency bắt buộc để ghi | Không trả 2xx tạo giao dịch giả |
| FB03 | Dùng dữ liệu cache cũ | Có `asOf`/quy tắc độ cũ và phân quyền |
| FB04 | Service phân quyền tạm không khả dụng | Không mở quyền ngoài chính sách |
| ER01 | Caller vượt quota riêng | 429/metadata theo hợp đồng |
| ER02 | Service quá tải tạm thời | 503 hoặc status phù hợp, không giả kết quả rỗng |
| ER03 | Có `Retry-After` | Client hiểu đúng thời gian, không coi đó là chứng cứ retry POST an toàn |
| ER04 | Response `202` | Đã có operation/job bền vững và truy vấn trạng thái được |

### 17.1. Kịch bản Gherkin: Shipping API chậm nhưng Payment không bị nghẽn

```gherkin
Feature: Giới hạn lan truyền sự cố downstream

  Scenario: Circuit breaker mở khi Shipping gặp lỗi đủ ngưỡng
    Given Shipping API liên tục timeout theo chính sách ngưỡng
    And Orders API dùng circuit breaker riêng cho Shipping
    When số lời gọi lỗi đạt ngưỡng và đủ mẫu quan sát
    Then breaker Shipping chuyển Open
    And lời gọi Shipping mới bị từ chối sớm theo hợp đồng
    And không có lời gọi Shipping thông thường được gửi thêm qua breaker

  Scenario: Ngăn Shipping bão hòa
    Given ngăn Shipping đang dùng hết slot đồng thời
    And ngăn Payment vẫn còn tài nguyên được bảo vệ
    When request tra cứu Payment không cần Shipping đi vào
    Then request Payment vẫn có thể được xử lý theo capacity của ngăn đó
    And request Shipping vượt giới hạn bị chờ ngắn hoặc từ chối theo chính sách

  Scenario: Dependency bắt đầu phục hồi
    Given breaker Shipping đang Open
    When hết thời gian chờ để thử phục hồi
    Then chỉ một số probe giới hạn được đi qua Half-open
    And breaker chỉ đóng khi kết quả probe đạt tiêu chí

  Scenario: Retry thao tác có tác dụng phụ không tạo trùng
    Given một request mua nhãn có thể đã commit ở Shipping API
    And response ban đầu bị timeout
    When Orders API thử lại theo hợp đồng idempotency
    Then ý định mua nhãn dùng cùng idempotency key
    And không có hai nhãn được tạo cho cùng ý định
```

### 17.2. Kiểm thử bằng fault injection

Ngoài test đơn vị, có thể cố ý mô phỏng:

- Shipping API **trả chậm** nhưng không lỗi.
- Shipping API **đóng kết nối**, trả 503 hoặc timeout có kiểm soát.
- Sự cố chỉ xảy ra ở **một vùng/endpoint/tenant**, không phải mọi đường gọi.
- Hàng đợi bị bão hòa hoặc một số task bị cancel khi đang giữ slot.
- Dependency phục hồi từng phần, rồi lại lỗi khi traffic tăng.
- Một lệnh POST **đã commit nhưng response mất**.

Mục đích là **đo được giới hạn lan truyền**, không chỉ kiểm tra “breaker đổi màu”. Cần xác nhận những đường khỏe vẫn hoạt động, dữ liệu không bị giả, side effect không bị tạo trùng và không có queue/slot nào bị kẹt.

## 18. Bài tập tình huống: API tra cứu đơn hàng trong ngày khuyến mãi

Nền tảng nhận nhiều request:

```text
GET  /v1/orders/ORD-5831
GET  /v1/orders/ORD-5831/shipping-estimate
POST /v1/orders/ORD-5831/payments
POST /v1/orders/ORD-5831/notifications
```

Trong ngày khuyến mãi, Shipping API tăng latency từ 200 ms lên 4 giây; Payment API vẫn khỏe; Notification API đôi khi trả 503. Orders API có tổng giới hạn tài nguyên và đã có các endpoint dùng chung worker pool.

**Yêu cầu phân tích:**

1. Nếu Orders API tiếp tục gửi mọi request tới Shipping API, sự cố có thể lan sang Payment bằng những tài nguyên nào?
2. Chọn một vị trí hợp lý để đặt **circuit breaker cho Shipping API**; vì sao không dùng cùng breaker cho Payment?
3. Đề xuất cách chia **bulkhead** cho Shipping, Payment và job Notification; điều gì vẫn có thể là bottleneck dùng chung?
4. Nếu đặt concurrency limit là 20 cho Shipping, khi request thứ 21 tới sẽ làm gì? Khi nào nên chờ ngắn, khi nào fail fast?
5. Sử dụng `L=\lambda W` để ước lượng số lời gọi đang xử lý nếu 50 calls/s và latency 0,2s, rồi nếu latency tăng thành 4s dưới giả định ổn định. Kết quả cho thấy rủi ro gì?
6. Khi breaker Shipping Open, `GET /orders/{id}` có được trả `200` thiếu dự kiến giao hàng không? Cần công bố field nào để không gây hiểu nhầm?
7. Nếu `POST /payments` đã thực hiện nhưng response timeout, circuit breaker và retry có tự bảo đảm không trừ tiền hai lần không?
8. Khi Shipping API bắt đầu phục hồi, Half-open nên cho bao nhiêu probe và dựa vào dữ liệu nào để đóng? Cần kiểm chứng bằng thử nghiệm nào?
9. Nếu Notification không khả dụng nhưng email chỉ là tác vụ phụ, khi nào có thể dùng outbox/queue và trả thành công cho thao tác đơn hàng chính?
10. Nếu một đối tác vượt quota và Orders API hết công suất đồng thời là hai tình huống khác nhau, tại sao response 429 và 503 nên được phân biệt?
11. Những metrics nào cho biết ngăn Shipping đã đầy, queue kéo dài và client đang retry quá nhiều?
12. Với callback và dữ liệu cache, làm thế nào tránh trả dữ liệu của đơn/tenant khác khi dependency tạm lỗi?

### 18.1. Gợi ý lời giải

**Câu 1–4:** Nếu mọi lời gọi dùng pool chung, Shipping chậm giữ worker/connection và chặn Payment. Circuit breaker riêng theo Shipping giảm lời gọi vô ích; bulkhead chia tài nguyên; concurrency cap giới hạn số lời gọi Shipping in flight. Khi đầy, dùng queue có thời hạn hoặc fail fast theo SLA. Phải kiểm tra tài nguyên chung còn lại như DB pool hoặc CPU.

**Câu 5:** Với 50 calls/s và 0,2s, `L≈10`. Nếu vẫn xử lý hoàn tất 50 calls/s ở độ trễ 4s trong trạng thái ổn định, `L≈200`; đây là minh họa vì sao độ trễ tăng có thể làm bão hòa pool. Khi hệ thống quá tải thực, throughput và thời gian chờ sẽ thay đổi nên cần đo, không áp dụng cơ học.

**Câu 6–8:** Response suy giảm chỉ đúng khi hợp đồng cho phép. Một POST thanh toán mơ hồ phải dùng idempotency/reconciliation; breaker không rollback. Probe Half-open phải ít, có timeout, theo tiêu chí lỗi/chậm và công suất quan sát được; không có một con số probe mặc định đúng cho mọi tải.

**Câu 9–12:** Outbox/queue chỉ phù hợp khi đã ghi bền vững và có vận hành consumer đáng tin. `429` diễn đạt quota phía caller; `503` có thể diễn đạt thiếu năng lực service. Đo trạng thái breaker, in-flight, queue wait, fail-fast, retry, latency và kết quả nghiệp vụ. Cache, fallback và authorization phải cùng phạm vi tenant/đối tượng.

## 19. Checklist trước khi đưa cơ chế bảo vệ vào hợp đồng API

1. **Vẽ phụ thuộc và luồng request:** service nào gọi service nào, route nào bắt buộc/tùy chọn, dữ liệu nào có tác dụng phụ.
2. **Xác định failure domain:** breaker theo dependency/operation phù hợp; không gộp mọi lỗi vào một breaker.
3. **Phân loại kết quả:** timeout/5xx/slow-call khác validation, quyền và lỗi nghiệp vụ.
4. **Thiết kế Closed/Open/Half-open:** cửa sổ, sample tối thiểu, ngưỡng, thời gian thử lại và số probe có giới hạn.
5. **Cô lập tài nguyên thật:** chia bulkhead theo dependency/job/tenant với tài nguyên và quyền ưu tiên rõ.
6. **Đặt concurrency limit:** nêu phạm vi instance/cluster, tài nguyên bị giới hạn và hành vi khi đầy.
7. **Giới hạn queue:** không chờ vô hạn; xét deadline còn lại và admission control.
8. **Phối hợp timeout/retry:** deadline xuyên suốt, backoff+jitter, retry budget, tránh nhân attempts giữa các tầng.
9. **Phân biệt phương thức có tác dụng phụ:** timeout không chứng minh rollback; dùng idempotency và reconciliation khi cần.
10. **Công bố fallback hợp lệ:** dữ liệu phụ có thể `UNAVAILABLE`/`STALE`, không giả thành công nghiệp vụ.
11. **Giữ đúng HTTP semantics:** 429 cho quota, 503 cho tạm không phục vụ, 502/504 khi thực sự có vai trò gateway/upstream tương ứng, 202 khi đã chấp nhận xử lý theo hợp đồng.
12. **Đừng coi `Retry-After` là bảo đảm phục hồi:** chỉ là lời khuyên về thời điểm; retry còn phải đúng ngữ nghĩa thao tác.
13. **Không lộ thông tin nội bộ:** log/metrics có phân quyền, response có code ổn định và request ID, không lộ host/stack trace/credential.
14. **Tôn trọng authorization khi suy giảm:** không dùng cache/ETag/fallback vượt quyền trên tenant/tài nguyên.
15. **Kiểm thử tình huống xấu:** dependency chậm, down, hồi phục, probe fail, queue đầy, permit leak, nhiều instance, retry storm và POST response mất.
16. **Đo hậu điều kiện:** không chỉ breaker state, còn latency client, tỷ lệ hoàn thành nghiệp vụ, tài nguyên còn lại và side effect bị trùng hay không.
17. **Có quy trình vận hành:** cảnh báo, dashboard, cấu hình/tuning có owner, rollback và kế hoạch xử lý breaker bị kẹt hoặc quá nhạy.

## 20. Tổng kết

**Circuit breaker**, **bulkhead** và **giới hạn đồng thời** là ba cách bảo vệ sự **sẵn sàng và ổn định** của API khi một dependency chậm, lỗi hoặc tải tăng bất thường. Circuit breaker giảm việc tiếp tục gọi một dependency đang suy yếu, thông qua các trạng thái **Closed–Open–Half-open**. Bulkhead cô lập phạm vi tài nguyên, giúp lỗi của một nhóm công việc không làm nghẽn toàn hệ thống. Concurrency limit chặn số công việc **đang xử lý** tăng không kiểm soát; nó khác với rate limit theo thời gian và cần phối hợp bounded queue, timeout và backpressure.

Ba cơ chế này chỉ thực sự hữu ích khi **được thiết kế cùng ngữ nghĩa API**. Client cần biết khi nào nhận `429` hay `503`, `Retry-After` nói lên điều gì, khi nào response được phép suy giảm và phải làm gì nếu một lệnh ghi timeout nhưng kết quả chưa rõ. Bên cung cấp cần bảo vệ quyền dữ liệu, side effect, giới hạn retry và hành vi phục hồi thay vì chỉ thêm một thư viện resilience vào code.

Khi đã xác định đúng dependency, ranh giới tài nguyên, hành vi lỗi và hợp đồng HTTP, các hệ thống tích hợp có thể **cô lập sự cố, từ chối sớm một cách có kiểm soát và phục hồi không khuếch đại tải**, đồng thời giữ tính đúng đắn của nghiệp vụ và khả năng tương thích giữa các bên.
