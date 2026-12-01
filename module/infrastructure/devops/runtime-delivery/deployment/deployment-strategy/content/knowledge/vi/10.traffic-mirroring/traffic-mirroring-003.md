# Lựa chọn điểm sao chép và giới hạn tỷ lệ yêu cầu được nhân bản

> **Chương:** Sao chép lưu lượng  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Traffic mirroring (sao chép lưu lượng) gửi một bản sao của request production đến một backend shadow để kiểm tra phiên bản mới bằng dữ liệu và hình dạng request gần với thực tế. Request gốc vẫn đi đến backend đang phục vụ người dùng; response từ shadow không được dùng để trả lời client. Nhờ đó, nhóm có thể quan sát khả năng xử lý của phiên bản mới trước khi chuyển traffic thật.

Hiệu quả của mirroring phụ thuộc hai quyết định. **Điểm sao chép** xác định request nào được nhìn thấy và ở trạng thái nào khi được nhân bản. **Tỷ lệ sao chép** xác định bao nhiêu request được gửi thêm đến shadow. Chọn sai điểm có thể bỏ lỡ luồng cần kiểm thử hoặc sao chép cả request chưa được xác thực; đặt tỷ lệ quá cao có thể làm tăng tải, chi phí và rủi ro dữ liệu.

Sau bài học, người học có thể:

- Chọn vị trí mirror tại gateway, ingress, service mesh hoặc tầng ứng dụng theo mục tiêu kiểm thử.
- Xác định request được sao chép trước hay sau xác thực, routing, biến đổi và giới hạn tốc độ.
- Tính tải request, byte và fan-out tăng thêm theo tỷ lệ mirror.
- Chọn sampling theo tỷ lệ, route, cohort hoặc hash ổn định.
- Đặt giới hạn RPS, byte, payload size, concurrency và thời gian mirror.
- Ngăn shadow tạo side effect thật, rò rỉ dữ liệu hoặc tự mirror đệ quy.
- Quan sát mirror thành công/thất bại và phân biệt mirroring với Canary.

## 1. Mirroring hoạt động như thế nào?

Một request đến hệ thống có thể được xử lý theo luồng sau:

```mermaid
flowchart TD
    A[Client gửi request] --> B[Proxy / điểm mirror]
    B --> C[Backend stable xử lý request gốc]
    C --> D[Response stable trả về client]
    B -. Bản sao theo sampling .-> E[Backend shadow]
    E --> F[Log, metric và kết quả kiểm thử]
```

Proxy hoặc ứng dụng tạo bản sao rồi gửi đến backend shadow. Luồng gốc tiếp tục phục vụ client theo cơ chế bình thường. Trong mô hình mirror phổ biến, response của shadow bị bỏ qua và không thay thế response stable.

Điều này có nghĩa:

- Người dùng vẫn nhận kết quả từ backend stable.
- Shadow có thể xử lý cùng request nhưng không được phép làm thay đổi kết quả của request gốc.
- Mirror có thể tăng tải lên network, proxy, CPU, memory, database và dependency của shadow.
- Lỗi của shadow thường không làm request gốc thất bại, nhưng vẫn có thể ảnh hưởng gián tiếp nếu hai backend dùng chung dependency hoặc tài nguyên.
- Mirroring không chứng minh bản mới có thể phục vụ người dùng an toàn; nó chủ yếu kiểm tra khả năng tiếp nhận và xử lý request trong điều kiện gần thực tế.

### 1.1. Mirroring khác Canary và load balancing

| Cơ chế | Request gốc | Request bản sao | Response client nhận | Mục tiêu chính |
|---|---|---|---|---|
| Load balancing | Được phân phối đến một backend theo chính sách | Không nhất thiết có bản sao | Từ backend được chọn | Chia tải giữa các backend đang phục vụ |
| Canary | Một phần request được chuyển sang candidate | Không cần nhân đôi request | Từ stable hoặc candidate tùy request | Kiểm tra candidate với một phần người dùng thật |
| Traffic mirroring | Vẫn đi đến stable | Một bản sao được gửi đến shadow | Từ stable | Quan sát candidate mà chưa chuyển response production |

Nếu mirror 10% request, stable vẫn nhận 100% request gốc và shadow nhận thêm khoảng 10% bản sao. Đây không phải chia traffic 90/10. Nếu shadow được cấu hình mirror 100%, stable vẫn nhận request gốc và shadow nhận thêm một bản sao cho mỗi request đủ điều kiện.

## 2. Chọn điểm sao chép

Điểm sao chép quyết định phạm vi và trạng thái của request được nhân bản. Cần xác định mục tiêu kiểm thử trước khi chọn vị trí: kiểm tra request bên ngoài, luồng sau xác thực, request nội bộ giữa service hay hành vi của một producer cụ thể.

### 2.1. Tại edge hoặc API gateway

Gateway nhìn thấy request từ client trước khi chuyển đến các service phía sau. Đây là vị trí phù hợp khi muốn kiểm thử API mới với hình dạng request gần với bên ngoài.

**Ưu điểm:**

- Có thể chọn theo hostname, path, method, header, tenant hoặc loại API.
- Dễ đặt tỷ lệ mirror tập trung và giới hạn tải trước khi request vào backend.
- Có thể chuẩn hóa header, correlation ID và chính sách ẩn dữ liệu trước khi gửi shadow.

**Giới hạn cần kiểm tra:**

- Nếu mirror trước xác thực, shadow có thể nhận request chưa được xác thực hoặc token nhạy cảm.
- Nếu mirror sau xác thực, chỉ các request đã qua bước đó mới được sao chép; cần xác định thứ tự filter thực tế của gateway.
- Nếu TLS passthrough, gateway không nhìn thấy nội dung HTTP để lọc theo path/body trừ khi có thành phần giải mã phù hợp.
- Request đã bị từ chối, rate-limit hoặc rewrite ở bước sau có thể vẫn được mirror nếu điểm mirror nằm trước các bước đó.

Chọn gateway khi mục tiêu là kiểm thử API đầu vào và gateway có thể áp dụng sampling, redaction, timeout cùng giới hạn tải.

### 2.2. Tại ingress controller

Ingress là điểm vào cluster cho traffic HTTP/HTTPS. Mirroring ở ingress phù hợp khi muốn kiểm tra một dịch vụ Kubernetes bằng request từ bên ngoài cluster.

**Ưu điểm:** vị trí gần service đích, dễ triển khai theo host/path và có thể tận dụng cơ chế mirror của ingress controller.

**Giới hạn:** tính năng và annotation không đồng nhất giữa các ingress controller. Một cấu hình của NGINX Ingress không nhất thiết áp dụng cho Traefik, HAProxy hoặc gateway API khác. Cần xác nhận controller có hỗ trợ mirror request/body, tỷ lệ sampling và cách xử lý lỗi của upstream shadow.

Không giả định mọi Kubernetes Ingress đều có tính năng mirroring mặc định. Service selector tiêu chuẩn chỉ chọn endpoint phục vụ, không tự nhân bản request.

### 2.3. Tại service mesh hoặc sidecar proxy

Service mesh có thể mirror request giữa các service nội bộ hoặc từ gateway đến workload. Vị trí này phù hợp khi muốn kiểm tra một phiên bản service mới mà không đổi routing chính.

**Ưu điểm:**

- Có thể áp dụng theo service, route, destination hoặc tỷ lệ.
- Có metric và trace ở tầng proxy để quan sát stable/shadow.
- Có thể kiểm thử luồng east-west giữa các service trong cluster.

**Giới hạn:**

- Cần hiểu request nào đi qua sidecar/gateway và request nào bypass mesh.
- Cấu hình mirror có thể áp dụng ở nhiều hop; nếu không kiểm soát, một request có thể bị sao chép nhiều lần.
- Header, identity và metadata được proxy thêm hoặc biến đổi có thể khác request gốc.
- Mirror ở tầng HTTP không tự hỗ trợ mọi giao thức TCP, streaming hoặc message broker.

Chọn mesh khi mục tiêu là kiểm thử service nội bộ và tổ chức đã chuẩn hóa routing/telemetry qua mesh.

### 2.4. Tại tầng ứng dụng hoặc client

Ứng dụng hoặc SDK có thể tạo bản sao sau khi đã giải mã, xác thực và chuẩn hóa request. Cách này phù hợp khi cần chọn chính xác luồng nghiệp vụ hoặc mirror event/message thay vì chỉ HTTP request.

**Ưu điểm:** biết rõ ngữ cảnh nghiệp vụ, có thể lọc theo loại tác vụ và loại bỏ trường nhạy cảm theo schema.

**Giới hạn:** cần sửa code, kiểm thử và duy trì logic mirror; có thể làm tăng latency hoặc coupling nếu gửi bản sao đồng bộ. Nếu gửi bất đồng bộ, cần giới hạn queue/buffer và xử lý backpressure.

Chọn tầng ứng dụng khi proxy không đủ thông tin hoặc cần kiểm thử message, event, job và luồng nghiệp vụ có cấu trúc.

### 2.5. Bảng chọn vị trí theo mục tiêu

| Mục tiêu | Điểm mirror gợi ý | Câu hỏi phải xác minh |
|---|---|---|
| Kiểm tra API public với request sau xác thực | API gateway sau auth/filter cần thiết | Token đã được loại bỏ hoặc thay bằng credential shadow chưa? |
| Kiểm tra route vào Kubernetes service | Ingress/gateway | Controller có mirror đúng path và tỷ lệ mong muốn không? |
| Kiểm tra lời gọi giữa các microservice | Service mesh sidecar/gateway | Request có đi qua mesh và có bị mirror ở hop khác nữa không? |
| Kiểm tra event/queue/job | Producer hoặc consumer adapter | Cách giữ thứ tự, ack, deduplication và tránh side effect là gì? |
| Kiểm tra request sau biến đổi nghiệp vụ | Tầng ứng dụng sau bước chuẩn hóa | Có cần giữ nguyên payload gốc để so sánh hay chỉ cần dạng đã chuẩn hóa? |
| Kiểm thử request chưa xác thực hoặc lỗi policy | Môi trường lab riêng | Có lý do rõ ràng và dữ liệu giả lập để không lộ thông tin không? |

Không có điểm mirror đúng cho mọi hệ thống. Hãy vẽ đường đi request và đánh dấu thứ tự TLS termination, authentication, authorization, rate limiting, routing, transformation, retry và mirror trước khi cấu hình.

## 3. Xác định request nào được phép sao chép

Không nên mirror mọi request theo mặc định. Hãy tạo chính sách lọc rõ ràng theo loại request và mức độ an toàn.

### 3.1. Lọc theo route và method

Có thể chỉ mirror:

- Một số API đọc như `GET /catalog/*` hoặc `GET /search`.
- Một nhóm endpoint có đại diện cho workload cần kiểm thử.
- Một tenant/cohort thử nghiệm đã được phê duyệt.
- Request có header/version cụ thể để kiểm tra tính tương thích.
- Request có payload nằm dưới giới hạn kích thước và thời gian xử lý.

Thận trọng với `POST`, `PUT`, `PATCH`, `DELETE` và các request tạo side effect. Dù response shadow bị bỏ qua, backend shadow vẫn có thể thực hiện ghi dữ liệu, gửi email, phát event hoặc gọi nhà cung cấp thanh toán. Chỉ mirror các request này khi shadow có cơ chế dry-run, read-only hoặc dependency giả lập phù hợp.

### 3.2. Lọc theo trạng thái xử lý

Điểm mirror có thể nằm trước hoặc sau các bước:

| Bước trong request pipeline | Mirror trước bước đó | Mirror sau bước đó |
|---|---|---|
| TLS termination | Thường chỉ sao chép được ở dạng tunnel/transport nếu proxy hỗ trợ | Có thể lọc HTTP method, path và header sau giải mã |
| Authentication | Có thể nhận request chưa xác thực và credential thô | Chỉ nhận request đã qua xác thực; vẫn phải làm sạch token trước khi mirror |
| Authorization | Có thể sao chép cả request bị policy từ chối | Có thể chỉ sao chép request đã được phép nếu filter order đúng |
| Rate limiting | Có thể mirror request sau này bị giới hạn | Có thể mirror sau khi đã quyết định cho phép request |
| Rewrite/transform | Shadow nhận payload/URL ban đầu | Shadow nhận dạng request đã được biến đổi |
| Routing/retry | Có thể mirror trước khi chọn upstream | Có thể mirror theo route hoặc destination cụ thể; cần tránh nhân bản mỗi retry ngoài ý muốn |

Thứ tự filter khác nhau theo gateway/proxy. Không suy luận chỉ từ tên tính năng; hãy xác minh bằng cấu hình, trace và thử nghiệm request đại diện.

### 3.3. Loại trừ request không phù hợp

Thường nên loại trừ hoặc xử lý riêng:

- Health check, readiness/liveness và synthetic monitor không đại diện cho traffic người dùng.
- Request có body quá lớn, upload/download hoặc stream kéo dài.
- WebSocket và gRPC streaming nếu công cụ không hỗ trợ sao chép đúng semantics.
- Endpoint tạo giao dịch, gửi notification hoặc thay đổi trạng thái khi shadow chưa có chế độ an toàn.
- Request chứa password, session cookie, access token, payment data hoặc thông tin cá nhân chưa được xử lý.
- Retry của cùng một request nếu không muốn tăng tải shadow nhiều lần.
- Request từ nguồn nội bộ đã được mirror ở hop trước.

Danh sách loại trừ cần gắn với mục tiêu kiểm thử. Loại trừ quá rộng có thể làm mất các request quan trọng; loại trừ quá hẹp có thể đưa dữ liệu hoặc side effect vào shadow ngoài dự kiến.

## 4. Chọn và tính tỷ lệ sao chép

### 4.1. Tỷ lệ request được nhân bản

Gọi:

- \(N\): số request gốc đủ điều kiện trong một khoảng thời gian.
- \(p\): tỷ lệ mirror, biểu diễn từ 0 đến 1.
- \(N_m\): số request bản sao dự kiến gửi đến shadow.

Ước lượng:

\[
N_m \approx N \times p
\]

Ví dụ, service nhận 20.000 request/giây và mirror 5%:

\[
N_m \approx 20.000 \times 0,05 = 1.000\ request/giây
\]

Stable vẫn xử lý 20.000 request/giây gốc; shadow nhận thêm khoảng 1.000 request/giây. Nếu mirror 100%, shadow nhận thêm khoảng 20.000 request/giây, không phải chỉ nhận 100% thay thế stable.

### 4.2. Tính tải byte

Tỷ lệ request không luôn bằng tỷ lệ byte. Nếu request được mirror có body lớn hơn trung bình, băng thông tăng có thể cao hơn tỷ lệ request.

Gọi \(B\) là tổng byte request đủ điều kiện trong một khoảng thời gian:

\[
B_m \approx B \times p
\]

Đây là ước lượng khi sampling không thiên lệch theo kích thước. Nếu sampling theo route hoặc loại payload, cần tính byte của từng nhóm riêng.

Ví dụ 5% request nhưng phần được chọn gồm phần lớn upload ảnh 10 MB, lượng byte mirror có thể chiếm tỷ lệ lớn hơn nhiều so với 5% tổng request. Vì vậy, cần đặt cả giới hạn RPS lẫn giới hạn byte/giây và kích thước payload.

### 4.3. Tính fan-out và retry

Nếu một request được mirror đến nhiều backend shadow, tải được nhân theo số đích. Nếu proxy retry mirror hoặc ứng dụng gửi lại bản sao khi lỗi, số lần thực tế có thể cao hơn dự kiến.

Ước lượng đơn giản:

\[
N_{shadow} \approx N \times p \times F \times A
\]

Trong đó \(F\) là số đích shadow cho mỗi request được chọn và \(A\) là số lần gửi trung bình tính cả retry. Trong thiết kế cơ bản, nên giữ \(F=1\) và tránh retry mirror trừ khi có lý do và giới hạn rõ ràng.

### 4.4. Chọn tỷ lệ theo năng lực shadow

Không bắt đầu từ tỷ lệ tối đa mà shadow có thể chịu theo lý thuyết. Hãy bắt đầu thấp, đo tải và tăng theo từng bước.

| Giai đoạn | Tỷ lệ tham khảo | Mục tiêu |
|---|---:|---|
| Kiểm tra nội bộ | 0,1–0,5% | Xác minh routing, header, payload và telemetry |
| Bước đầu | 1% | Xác nhận shadow xử lý request thật mà không quá tải |
| Mở rộng nhỏ | 5% | Quan sát đa dạng route và dữ liệu đại diện |
| Mở rộng vừa | 10–25% | Đánh giá hiệu năng, dependency và kết quả so sánh |
| Tải shadow lớn | Tối đa 100% khi đủ capacity | Kiểm thử gần toàn bộ workload mà stable vẫn phục vụ request gốc |

Các mức này chỉ là ví dụ. Với API có traffic lớn, 0,1% vẫn có thể tạo hàng nghìn request/giây. Với dịch vụ ít traffic, 10% có thể chỉ tạo vài request mỗi phút và không đủ mẫu.

## 5. Các chiến lược sampling và giới hạn tải

### 5.1. Sampling ngẫu nhiên theo request

Mỗi request đủ điều kiện có xác suất \(p\) được mirror. Cách này đơn giản và phù hợp để lấy mẫu tổng thể.

Ưu điểm:

- Tỷ lệ kỳ vọng gần với cấu hình khi số request đủ lớn.
- Không cần lưu trạng thái cohort.
- Có thể điều chỉnh nhanh theo tải.

Hạn chế:

- Trong cửa sổ ngắn, tỷ lệ thực tế có thể dao động.
- Có thể bỏ sót route hoặc tenant ít traffic.
- Không bảo đảm các request liên quan trong cùng một giao dịch đều được chọn.

### 5.2. Sampling xác định bằng hash

Có thể lấy hash của request ID, tenant ID hoặc một khóa ổn định rồi chọn nếu kết quả nằm dưới ngưỡng. Ví dụ chọn 5% khi hash được chuẩn hóa về khoảng 0–99 và giá trị nhỏ hơn 5.

Ưu điểm:

- Cùng một khóa thường nhận cùng quyết định sampling giữa các hop hoặc lần xử lý.
- Dễ tạo cohort nhất quán để so sánh.
- Có thể chọn nhóm tenant hoặc request đại diện mà không cần lưu danh sách lớn.

Hạn chế:

- Khóa có phân phối lệch sẽ tạo mẫu không đại diện.
- Nếu dùng tenant ID, toàn bộ traffic của tenant được chọn có thể lớn hơn dự kiến.
- Không nên dùng dữ liệu cá nhân thô làm khóa; dùng mã nội bộ đã được bảo vệ hoặc hash phù hợp.

### 5.3. Sampling theo route hoặc loại request

Có thể chọn tỷ lệ khác nhau theo endpoint:

| Nhóm request | Chính sách ví dụ | Lý do |
|---|---:|---|
| `GET /catalog/*` | 10% | Đọc dữ liệu, ít side effect và đại diện cho workload |
| `GET /search` | 2% | Truy vấn nặng, cần giới hạn tải search backend |
| `POST /checkout` | 0% hoặc chỉ dry-run | Có giao dịch và side effect tài chính |
| `/health`, `/metrics` | 0% | Không đại diện cho request người dùng |
| Upload lớn | 0% hoặc giới hạn payload | Tránh tăng băng thông và buffer memory |

Tỷ lệ theo route giúp kiểm soát rủi ro, nhưng có thể làm mẫu lệch khỏi phân phối traffic thực. Khi phân tích kết quả, ghi rõ route nào được mirror và tỷ lệ của từng nhóm.

### 5.4. Sampling thích ứng và giới hạn cứng

Tỷ lệ cấu hình không đủ để bảo vệ shadow khi traffic tăng đột biến. Kết hợp:

- **RPS cap:** giới hạn số bản sao mỗi giây.
- **Byte cap:** giới hạn băng thông mirror.
- **Concurrency cap:** giới hạn số request đồng thời tới shadow.
- **Payload cap:** bỏ qua hoặc xử lý riêng body vượt kích thước.
- **Timeout:** dừng chờ hoặc bỏ bản sao nếu shadow không phản hồi trong giới hạn.
- **Circuit breaker:** tạm dừng mirror khi shadow lỗi, quá tải hoặc dependency vượt ngưỡng.
- **Queue/buffer bound:** nếu mirror bất đồng bộ qua queue, giới hạn dung lượng và có chính sách drop/backpressure.

Ví dụ, cấu hình 5% nhưng tối đa 500 bản sao/giây. Nếu traffic gốc là 20.000 request/giây, tỷ lệ thực tế bị giới hạn ở 2,5% trong thời điểm đó. Hãy ghi metric cả tỷ lệ yêu cầu được chọn lẫn số bản sao thực sự gửi thành công để phân biệt sampling với drop do cap.

### 5.5. Tránh sampling lặp ở nhiều hop

Nếu gateway đã mirror request, sidecar phía sau không nên tự mirror lại cùng request trừ khi mục tiêu là tạo một bản sao khác ở điểm xử lý khác. Dùng metadata hoặc header nội bộ để đánh dấu request shadow, đồng thời cấu hình route loại trừ shadow khỏi mirror policy.

Không tin cậy một header do client tùy ý gửi để bỏ qua chính sách hoặc đánh dấu shadow. Proxy nên xóa/ghi đè header nội bộ ở ranh giới tin cậy và chỉ chấp nhận giá trị do hệ thống routing tạo.

## 6. Bảo vệ dữ liệu và ngăn side effect trên shadow

Mirroring có thể gửi payload production đến một hệ thống khác. Trước khi bật, cần xem shadow là một nơi nhận dữ liệu production và áp dụng chính sách bảo vệ tương ứng.

### 6.1. Làm sạch dữ liệu

- Loại bỏ `Authorization`, cookie phiên, API key và header credential.
- Mask hoặc thay thế thông tin cá nhân, thông tin thanh toán và dữ liệu nhạy cảm theo schema.
- Không log body đầy đủ nếu không cần; giới hạn thời gian lưu log/trace và quyền truy cập.
- Dùng TLS giữa proxy và shadow, xác thực service identity và giới hạn network access.
- Chỉ mirror các field cần thiết cho mục tiêu kiểm thử.

Nếu cần kiểm tra logic phụ thuộc dữ liệu nhạy cảm, dùng dữ liệu giả lập hoặc môi trường được phê duyệt có kiểm soát truy cập và retention. Không sao chép secret hoặc credential production sang shadow chỉ để làm cho request chạy được.

### 6.2. Cô lập side effect

Backend shadow cần có chế độ an toàn:

- Database read-only hoặc database riêng chứa bản sao/synthetic data.
- Không gửi email, SMS, push notification hoặc webhook ra ngoài.
- Payment/shipping/identity provider được thay bằng stub hoặc sandbox.
- Không publish event vào topic production; dùng namespace/topic shadow riêng.
- Tắt scheduler, consumer và background job không thuộc phạm vi thử nghiệm.
- Dùng idempotency key và cơ chế deduplication nếu có thể phát sinh xử lý lặp.

Chỉ đặt header `X-Shadow: true` không đủ để bảo vệ side effect nếu ứng dụng không kiểm tra và cưỡng chế chế độ shadow ở server. Quyền IAM, network policy và credential phải ngăn shadow gọi các hệ thống ghi production ngoài ý muốn.

### 6.3. Xử lý request không thể replay nguyên trạng

Một số request chứa nonce, timestamp, chữ ký một lần, stream hoặc token có thời hạn ngắn. Sao chép nguyên request có thể khiến shadow từ chối hoặc tiêu thụ token dùng một lần. Cần xác định:

- Có thể tạo credential riêng cho shadow hay không.
- Có cần thay token bằng identity test tương đương không.
- Request có thể phát lại an toàn không.
- Có cần loại bỏ hoặc biến đổi trường timestamp, nonce, signature không.
- Việc biến đổi có làm mất tính đại diện của phép thử hay không.

Không thay đổi request tùy tiện rồi kết luận phiên bản mới xử lý đúng dữ liệu production. Ghi rõ mọi phép biến đổi trong release test plan.

## 7. Cấu hình traffic mirroring trên Kubernetes với Istio

Kubernetes Service không có trường chuẩn để mirror request. Với Istio, có thể khai báo mirror destination và tỷ lệ mirror trong VirtualService. Ví dụ sau giữ toàn bộ traffic gốc ở stable và mirror 5% request đến shadow:

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: catalog-api
  namespace: prod
spec:
  hosts:
    - catalog.example.com
  http:
    - route:
        - destination:
            host: catalog-stable
            port:
              number: 8080
      mirror:
        host: catalog-shadow
        port:
          number: 8080
      mirrorPercentage:
        value: 5.0
```

Ví dụ giả định:

- Cluster đã cài Istio và các CRD tương ứng.
- Hai Service `catalog-stable` và `catalog-shadow` đã tồn tại trong namespace phù hợp.
- Backend shadow có đủ capacity và không tạo side effect production.
- Route là HTTP; protocol và payload được proxy hỗ trợ mirror.

`mirrorPercentage` giới hạn tỷ lệ request được mirror theo cấu hình của Istio. Nó không chia 5% traffic gốc khỏi stable. Stable vẫn nhận request gốc; shadow nhận thêm bản sao được chọn. Cần xác minh hành vi với phiên bản Istio đang chạy và metric thực tế.

### 7.1. Tách route cần mirror

Nếu chỉ muốn mirror một số endpoint, tạo route cụ thể trước route tổng quát và chỉ gắn `mirror` vào route đó. Ví dụ:

```yaml
http:
  - match:
      - uri:
          prefix: /catalog/
    route:
      - destination:
          host: catalog-stable
          port:
            number: 8080
    mirror:
      host: catalog-shadow
      port:
        number: 8080
    mirrorPercentage:
      value: 2.0
  - route:
      - destination:
          host: catalog-stable
          port:
            number: 8080
```

Đây là phần `http` rút gọn để minh họa thứ tự route. Cần ghép vào VirtualService hoàn chỉnh và xác nhận route match không vô tình bao phủ endpoint ngoài ý muốn.

### 7.2. Kiểm tra trước khi áp dụng

```bash
kubectl -n prod get virtualservice catalog-api -o yaml
kubectl -n prod get service catalog-stable catalog-shadow
kubectl -n prod get endpointslice -l kubernetes.io/service-name=catalog-shadow
istioctl analyze -n prod
kubectl -n prod apply --dry-run=server -f virtualservice-mirror.yaml
```

Sau khi áp dụng trong môi trường được phép, theo dõi:

```bash
kubectl -n prod apply -f virtualservice-mirror.yaml
kubectl -n prod get virtualservice catalog-api -o yaml
kubectl -n prod get pods -l app=catalog-shadow -w
```

Lệnh kiểm tra cấu hình không chứng minh payload được sao chép đúng. Cần gửi request thử có correlation ID, xác nhận stable nhận đúng một request gốc, shadow nhận đúng bản sao theo sampling và client nhận response từ stable.

## 8. Quan sát và so sánh kết quả shadow

### 8.1. Metric cho pipeline mirror

Theo dõi ít nhất:

| Metric | Ý nghĩa |
|---|---|
| `mirror_eligible_requests_total` | Số request đủ điều kiện theo filter |
| `mirror_sampled_requests_total` | Số request được chọn theo tỷ lệ |
| `mirror_sent_requests_total` | Số bản sao thực sự gửi đi |
| `mirror_dropped_requests_total` | Số bản sao bị bỏ do cap, timeout, lỗi hoặc circuit breaker |
| `mirror_bytes_total` | Tổng byte được gửi đến shadow |
| `shadow_inflight_requests` | Request đồng thời tại shadow |
| `shadow_request_duration` | Thời gian xử lý ở shadow |
| `shadow_error_rate` | Tỷ lệ lỗi của shadow |
| `shadow_dependency_saturation` | Mức tải DB, cache, queue và upstream do shadow sử dụng |

Tên metric phụ thuộc proxy và ứng dụng. Hãy chuẩn hóa nhãn `service`, `route`, `version`, `release` và `reason` để phân biệt lý do drop. Tránh label có cardinality cao như raw URL, user ID hoặc request ID.

### 8.2. So sánh kết quả stable và shadow

Response shadow thường không được trả cho client. Nếu mục tiêu là so sánh nội dung hoặc kết quả nghiệp vụ, cần thêm cơ chế thu thập an toàn:

1. Gắn correlation ID dùng chung cho request gốc và bản sao.
2. Ghi kết quả chuẩn hóa ở cả stable và shadow trong môi trường thử nghiệm.
3. Loại bỏ token, PII và dữ liệu nhạy cảm trước khi lưu.
4. So sánh status, schema, field quan trọng, quyết định nghiệp vụ và thời gian xử lý.
5. Ghi nhận khác biệt có ý nghĩa, bỏ qua timestamp, ID sinh ngẫu nhiên hoặc field không ổn định theo quy tắc rõ ràng.

Không lưu toàn bộ response production nếu không có nhu cầu và chính sách retention phù hợp. Với dữ liệu nhạy cảm, ưu tiên so sánh hash/summary hoặc kết quả đã mask.

### 8.3. Giới hạn diễn giải kết quả

Mirroring cho thấy shadow có thể xử lý các request được chọn trong điều kiện thử nghiệm. Nó không chứng minh:

- Tất cả user journey đều hoạt động vì sampling có thể bỏ sót route hiếm.
- Candidate có thể chịu toàn bộ tải nếu tỷ lệ mirror thấp.
- Response candidate đúng với người dùng nếu chỉ quan sát log mà không so sánh kết quả.
- Side effect và dữ liệu production an toàn nếu shadow dùng chung dependency.
- Client có thể chuyển sang candidate mà không gặp lỗi TLS, session, DNS hoặc connection.

Sau mirroring, vẫn cần Canary hoặc Blue-Green có kiểm soát để kiểm tra response thật trên một phần traffic khi các release gate đã đạt.

## 9. Quy trình tăng tỷ lệ và dừng mirroring

Một quy trình tham khảo:

1. **0% — preflight:** xác minh shadow, credential, dependency, dữ liệu, metric và kill switch.
2. **0,1–0,5% — kiểm tra đường đi:** xác nhận đúng route, payload, header đã làm sạch và correlation ID.
3. **1% — kiểm tra tải nhỏ:** đo request/byte, error rate, latency và dependency.
4. **5% — tăng độ đa dạng:** kiểm tra thêm route/cohort, so sánh kết quả và quan sát sai khác.
5. **10–25% — kiểm thử tải đại diện:** chỉ tăng nếu shadow còn headroom và không tạo side effect.
6. **Tối đa 100% — replay toàn phần:** chỉ thực hiện khi shadow được định cỡ cho toàn bộ request gốc cộng overhead, có thể drop an toàn và không ghi production.
7. **Dừng:** đưa tỷ lệ về 0, xác nhận bản sao không còn được gửi và xử lý backlog/buffer theo chính sách.

Tại mỗi bước, chỉ tăng khi đạt đồng thời:

- RPS và byte thực tế nằm trong ngân sách.
- Shadow không có lỗi nghiêm trọng hoặc saturation.
- Stable không bị ảnh hưởng về latency, error rate hoặc dependency.
- Payload được làm sạch và side effect được cô lập.
- Tỷ lệ mirror thực đo gần với mục tiêu; mọi drop đều có lý do.

### 9.1. Điều kiện dừng ngay

Dừng mirror hoặc hạ tỷ lệ về 0 khi:

- Shadow gây tải vượt ngưỡng lên database, cache, queue hoặc upstream dùng chung.
- Phát hiện credential, PII hoặc payload không được phép đã được gửi sang shadow.
- Shadow tạo ghi dữ liệu, giao dịch hoặc notification thật ngoài dự kiến.
- Proxy buffer/queue đầy, memory tăng bất thường hoặc request gốc bị ảnh hưởng.
- Mirror loop hoặc fan-out khiến số bản sao tăng ngoài dự kiến.
- Tỷ lệ lỗi hoặc latency của stable tăng do tác động của mirroring.

Kill switch nên đặt ở lớp điều khiển routing hoặc policy để có thể tắt mirror nhanh mà không cần phát hành lại ứng dụng. Sau khi tắt, kiểm tra metric mirror sent/dropped và xác nhận không còn request mới đến shadow.

## 10. Bài thực hành: chọn điểm mirror và kiểm soát tỷ lệ

Thực hành trong staging hoặc cloud sandbox. Dùng dữ liệu giả lập; shadow không được phép ghi production hoặc gọi dịch vụ bên ngoài thật.

1. **Vẽ request pipeline.** Ghi thứ tự TLS termination, auth, authorization, rate limit, rewrite, route, retry và điểm mirror hiện có.
2. **Chọn mục tiêu.** Xác định muốn kiểm thử API public, service nội bộ hay event/worker; nêu lý do chọn gateway, ingress, mesh hoặc tầng ứng dụng.
3. **Chọn phạm vi request.** Lập allowlist route/method và denylist health check, request nhạy cảm, body lớn hoặc side effect chưa cô lập.
4. **Chuẩn bị shadow.** Dùng image candidate, credential riêng, database read-only/synthetic, stub notification/payment và queue namespace riêng.
5. **Tính ngân sách.** Từ RPS, byte/request, payload size và concurrency, tính số request/byte shadow ở các mức 0,5%, 1%, 5%, 10% và 25%.
6. **Bật tỷ lệ nhỏ.** Cấu hình 0,5% hoặc 1%; xác nhận stable nhận request gốc và shadow chỉ nhận bản sao được chọn.
7. **Đo và tăng.** Ghi sampled/sent/dropped, byte, latency, error và dependency; chỉ tăng khi đủ headroom.
8. **Kiểm tra dữ liệu.** Gửi request có token/cookie thử nghiệm và xác minh credential đã bị loại bỏ hoặc thay thế trước khi đến shadow.
9. **Kiểm tra loop và retry.** Gửi request qua nhiều hop; xác nhận một request không bị mirror lặp hoặc fan-out ngoài ý muốn.
10. **Diễn tập kill switch.** Tăng tải shadow có kiểm soát đến ngưỡng, tắt mirror và xác nhận stable không bị gián đoạn.
11. **So sánh kết quả.** Dùng correlation ID để đối chiếu response/log stable và shadow; ghi lại sai khác có ý nghĩa.

Bảng kết quả:

| Chỉ số | Kết quả |
|---|---|
| Điểm mirror và thứ tự filter | … |
| Route/method được phép | … |
| Route/request bị loại trừ | … |
| Tỷ lệ cấu hình / tỷ lệ thực đo | … |
| RPS gốc / RPS mirror | … |
| Byte gốc / byte mirror | … |
| Payload size tối đa | … |
| Concurrency và timeout cap | … |
| Số request sampled / sent / dropped | … |
| Lỗi và latency của shadow | … |
| Tác động tới stable/dependency | … |
| Sai khác response hoặc kết quả nghiệp vụ | … |
| Số side effect bị chặn hoặc phát hiện | … |
| Thời gian từ kill switch đến khi mirror về 0 | … |

**Tiêu chí hoàn thành:** người học giải thích được vì sao chọn điểm mirror; tính được tải tăng thêm theo request, byte và fan-out; chứng minh tỷ lệ mirror có giới hạn cứng; xác nhận shadow không tạo side effect production hoặc nhận dữ liệu ngoài chính sách; và có thể tắt mirror nhanh khi vượt guardrail.

## 11. Checklist trước khi bật traffic mirroring

- [ ] Đã xác định mục tiêu kiểm thử và điểm mirror trong request pipeline.
- [ ] Đã xác minh request được mirror trước/sau auth, authorization, rewrite và rate limit.
- [ ] Route/method được phép và danh sách loại trừ đã được khai báo.
- [ ] Shadow dùng credential riêng và không có quyền ghi production ngoài phạm vi.
- [ ] Token, cookie, PII và dữ liệu nhạy cảm được loại bỏ hoặc xử lý theo chính sách.
- [ ] Side effect như payment, email, webhook, queue và scheduler được cô lập.
- [ ] Đã tính RPS, byte, payload, concurrency, fan-out và retry.
- [ ] Có RPS/byte cap, timeout, circuit breaker và queue/buffer bound.
- [ ] Có cách ngăn mirror đệ quy hoặc mirror trùng ở nhiều hop.
- [ ] Metric phân biệt eligible, sampled, sent, dropped và lỗi shadow.
- [ ] Stable và dependency không bị ảnh hưởng bởi tải bản sao.
- [ ] Có correlation ID và cách so sánh kết quả an toàn.
- [ ] Có kill switch, người trực và điều kiện dừng ngay.
- [ ] Đã xác minh mirroring không bị nhầm với Canary hoặc traffic splitting.

**Nguyên tắc vận hành:** chọn điểm mirror nơi request đã có đúng ngữ cảnh cần kiểm thử và dữ liệu đã được bảo vệ; bắt đầu bằng tỷ lệ nhỏ; giới hạn cả request lẫn byte và concurrency; cô lập side effect; rồi chỉ tăng khi metric chứng minh shadow còn đủ capacity và stable không bị ảnh hưởng.
