# Nhân bản lưu lượng thử nghiệm (shadow traffic) và kiểm soát tác dụng phụ

Khi chuẩn bị phát hành một phiên bản mới, kiểm thử bằng dữ liệu tổng hợp có thể chưa phản ánh đầy đủ cách người dùng thực sự gửi request. Shadow traffic cho phép chuyển một bản sao của request thực tế đến phiên bản ứng viên để quan sát cách phiên bản đó xử lý. Response từ phiên bản shadow được thu thập để phân tích, nhưng không được trả về cho người dùng và không thay thế response của phiên bản đang phục vụ.

Cách làm này giúp đánh giá phiên bản mới trên mẫu lưu lượng gần thực tế mà chưa chuyển quyền phục vụ người dùng. Tuy nhiên, nhân bản request cũng có thể nhân bản tác dụng phụ: ghi database, gửi email, tạo thanh toán, phát message, cập nhật cache hoặc gọi API đối tác. Nếu không kiểm soát, một request có thể tạo ra hai giao dịch hoặc làm dữ liệu production bị thay đổi ngoài ý muốn.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, shadow traffic là một kỹ thuật xác minh trước khi mở rộng rollout. Bài học này trình bày cách phân biệt shadow traffic với replay và canary, cách tổ chức luồng mirroring, cách so sánh kết quả và cách cô lập side effects để thử nghiệm không ảnh hưởng đến người dùng hay nghiệp vụ thật.

## 1. Shadow traffic là gì?

Shadow traffic (còn gọi là traffic mirroring hoặc request mirroring) là việc sao chép một phần request đang đi qua hệ thống hiện tại và gửi bản sao đến một backend khác. Backend chính vẫn xử lý request và trả response cho client. Backend shadow xử lý bản sao để tạo dữ liệu quan sát như status, latency, lỗi, log, trace và kết quả nghiệp vụ.

Một luồng cơ bản:

1. Client gửi request đến gateway hoặc service hiện tại.
2. Gateway chuyển request gốc đến phiên bản stable.
3. Gateway tạo bản sao request và gửi bất đồng bộ đến phiên bản shadow.
4. Stable response được trả về client như bình thường.
5. Shadow response chỉ được ghi nhận và so sánh, không được dùng làm response của client.

~~~mermaid
flowchart LR
    C["Client"] --> G["Gateway / traffic mirror"]
    G --> S["Stable version"]
    S --> C
    G -. "Bản sao request" .-> H["Shadow version"]
    H --> O["Log / metric / trace / comparator"]
    O --> R["Phân tích kết quả"]
~~~

Sơ đồ chỉ mô tả luồng logic. Cách nhân bản có thể nằm ở gateway, reverse proxy, service mesh, message broker hoặc lớp ứng dụng. Cần xác minh implementation có gửi bản sao bất đồng bộ, có giới hạn lưu lượng và có bảo đảm không trả shadow response về client.

### 1.1. Shadow không phải là chuyển traffic

Ở canary rollout, một phần request thật được chuyển sang phiên bản mới và response của phiên bản đó được trả về người dùng. Ở shadow traffic, request được sao chép để phiên bản mới xử lý song song, nhưng response của nó không ảnh hưởng đến response chính.

| Kỹ thuật | Request đến phiên bản mới | Response được trả cho client | Mục tiêu chính |
|---|---|---|---|
| Shadow traffic | Bản sao của request | Không | Quan sát hành vi trên lưu lượng thực |
| Canary | Request thật được phân tuyến | Có | Kiểm chứng bản mới với một phần người dùng |
| Blue-green | Traffic được chuyển giữa hai môi trường | Có | Chuyển đổi phiên bản theo nhóm môi trường |
| Recorded traffic replay | Request đã ghi được phát lại sau đó | Không, trừ khi dùng môi trường thử nghiệm riêng | Kiểm thử lặp lại và so sánh qua thời gian |

Shadow traffic không chứng minh toàn bộ nghiệp vụ an toàn. Nó chỉ cung cấp bằng chứng cho những request, dữ liệu, trạng thái và dependency đã được quan sát. Các luồng hiếm, batch, cron, tác vụ nền hoặc trạng thái dài hạn vẫn cần kiểm thử riêng.

## 2. Phân biệt live mirroring và recorded replay

Hai kỹ thuật thường được dùng cùng nhau nhưng có đặc điểm khác nhau.

### 2.1. Live traffic mirroring

Live mirroring sao chép request đang diễn ra và gửi đến phiên bản shadow gần như cùng thời điểm. Nó phản ánh tương đối sát phân bố traffic, header, kích thước payload và hành vi client hiện tại.

Ưu điểm:

- Dùng request thực tế mà không cần tạo toàn bộ kịch bản thủ công.
- Có thể quan sát dữ liệu đầu vào đa dạng và các trường hợp ít gặp.
- Cho phép so sánh stable và candidate trong cùng khoảng thời gian.
- Phát hiện vấn đề về parsing, latency, tương thích API và tải.

Giới hạn:

- Không dễ tái tạo chính xác cùng trạng thái dữ liệu cho cả hai phiên bản.
- Request có thể chứa thông tin nhạy cảm hoặc credential.
- Side effect có thể bị thực hiện hai lần.
- Lưu lượng được mirror có thể làm tăng tải đột ngột.
- Các luồng phụ thuộc thời gian, thứ tự hoặc session có thể khó so sánh.

### 2.2. Recorded traffic replay

Replay ghi nhận request hoặc sự kiện theo một định dạng được kiểm soát, sau đó phát lại vào môi trường thử nghiệm. Replay hữu ích khi cần chạy cùng một tập input nhiều lần, so sánh hai phiên bản hoặc kiểm tra một bản sửa sau khi đã xảy ra sự cố.

Ưu điểm:

- Có thể phát lại cùng input với tốc độ và thứ tự đã định.
- Hỗ trợ regression test và điều tra lỗi.
- Có thể tăng/giảm tốc độ replay để kiểm tra năng lực.
- Dễ chọn một tập request đại diện hoặc tập request gây lỗi.

Giới hạn:

- Dữ liệu ghi lại có thể đã lỗi thời hoặc không còn đại diện cho traffic hiện tại.
- Nếu không loại bỏ thông tin nhạy cảm, kho replay trở thành nơi lưu dữ liệu rủi ro cao.
- Replay có thể không tái tạo được trạng thái session, thứ tự event hoặc phản hồi dependency ban đầu.
- Tăng tốc replay có thể tạo tải khác với phân bố production.

### 2.3. Chọn kỹ thuật phù hợp

Live mirroring phù hợp khi cần quan sát candidate với traffic đang diễn ra. Recorded replay phù hợp khi cần tính lặp lại và kiểm soát input. Một quy trình có thể dùng cả hai: replay trước để kiểm tra các trường hợp đã biết, sau đó shadow traffic ở phạm vi nhỏ để quan sát hành vi với request thực tế.

## 3. Kiến trúc một luồng shadow traffic

Một luồng shadow cần xác định rõ nơi sao chép request, cách chuyển bản sao, nơi chạy candidate, cách cô lập dependency và cách lưu kết quả.

### 3.1. Các thành phần

| Thành phần | Trách nhiệm |
|---|---|
| Traffic source | Nhận request gốc từ client hoặc upstream |
| Mirror point | Tạo bản sao theo sampling/filter policy |
| Mirror transport | Chuyển bản sao đến shadow backend, thường qua đường bất đồng bộ |
| Shadow service | Xử lý request bằng phiên bản ứng viên |
| Side-effect guard | Chặn, mô phỏng hoặc chuyển tác dụng phụ sang sandbox |
| Dependency sandbox/read replica | Cung cấp trạng thái dữ liệu và dịch vụ thử nghiệm |
| Result collector | Thu status, latency, error, trace và response metadata |
| Comparator | So sánh kết quả stable và shadow theo quy tắc |
| Observability | Dashboard, alert, log và metric gắn với release ID |

### 3.2. Tách luồng chính khỏi luồng mirror

Request gốc cần được ưu tiên. Nếu shadow backend chậm hoặc không sẵn sàng, request chính vẫn phải hoàn tất theo hành vi bình thường. Vì vậy:

- Mirror nên chạy bất đồng bộ hoặc theo cơ chế không chặn response chính.
- Có giới hạn buffer/queue và concurrency.
- Khi mirror queue đầy, cần drop hoặc sample theo chính sách thay vì làm nghẽn luồng chính.
- Timeout cho shadow phải độc lập với timeout của request chính.
- Lỗi shadow không được làm thay đổi status code hoặc response của client.
- Cần metric cho mirror accepted, dropped, failed và backlog.

Một số implementation gửi mirror đồng bộ ở tầng transport dù response không được chờ. Cần kiểm tra hành vi thực tế, vì việc sao chép body lớn hoặc chờ upstream có thể vẫn làm tăng latency của request chính.

### 3.3. Liên kết với release metadata

Mỗi bản sao request nên được gắn metadata đủ để xác định:

- Release ID và candidate version.
- Stable version và shadow version.
- Service, environment, region và route.
- Thời điểm nhận request.
- Sampling rule và mirror policy revision.
- Correlation ID hoặc trace ID mới dành cho nhánh shadow.
- Kết quả xử lý và trạng thái side-effect guard.

Không nên dùng lại trace/span ID theo cách khiến hệ thống observability nhầm request gốc và bản sao là cùng một lần thực thi. Có thể giữ correlation ID chung để liên kết, đồng thời tạo span hoặc execution ID riêng cho nhánh shadow.

## 4. Kiểm soát tác dụng phụ (side effects)

Đây là yêu cầu quan trọng nhất của shadow traffic. Request gốc và request shadow có thể giống nhau về payload nhưng không được phép tạo cùng một thay đổi nghiệp vụ hai lần.

Side effect là hành động làm thay đổi trạng thái bên ngoài quá trình tính toán response, ví dụ:

- INSERT/UPDATE/DELETE dữ liệu trong database.
- Tạo đơn hàng, thanh toán, hoàn tiền hoặc đặt chỗ.
- Gửi email, SMS, push notification.
- Publish message hoặc event vào queue/topic.
- Gọi API đối tác có thể tạo giao dịch.
- Ghi cache dùng chung hoặc cập nhật search index.
- Gửi webhook, tạo ticket hoặc kích hoạt workflow.
- Ghi file vào bucket dùng chung hoặc thay đổi trạng thái tài nguyên.

Không nên giả định request GET luôn không có side effect. Một API có thể vi phạm quy ước HTTP và vẫn ghi dữ liệu khi nhận GET. Cần đánh giá hành vi ứng dụng và dependency thay vì chỉ dựa vào HTTP method.

### 4.1. Các lớp bảo vệ side effect

Có thể kết hợp nhiều biện pháp:

1. **Read-only access:** cấp cho shadow service quyền đọc ở database hoặc read replica, không có quyền ghi.
2. **Sandbox dependency:** dùng tài khoản, endpoint và dữ liệu thử nghiệm riêng cho payment, email, SMS và API bên ngoài.
3. **Side-effect adapter:** thay implementation gửi email, publish event hoặc tạo giao dịch bằng adapter ghi nhận ý định nhưng không thực thi.
4. **Network egress policy:** chặn shadow workload kết nối đến endpoint production có khả năng tạo tác động.
5. **Credential separation:** không cấp production credential cho shadow service.
6. **Feature/config guard:** bật chế độ shadow để vô hiệu hóa các handler ghi, scheduler và background job.
7. **Data isolation:** dùng database clone, snapshot đã xử lý hoặc schema riêng cho các kiểm thử cần ghi.
8. **Audit:** ghi lại mọi side effect bị chặn, mô phỏng hoặc cho phép.

Chỉ đặt một biến môi trường SHADOW=true không đủ bảo vệ nếu code không kiểm tra biến đó ở mọi đường thực thi hoặc vẫn có credential production. Cần kết hợp quyền ở hạ tầng, network và dependency để tạo lớp bảo vệ độc lập.

### 4.2. Không ghi vào production database

Một cách an toàn là để shadow version đọc từ read replica hoặc bản sao dữ liệu được tạo cho thử nghiệm. Nếu candidate cần kiểm tra hành vi ghi, hãy gửi thao tác ghi đến database riêng, schema cô lập hoặc môi trường ephemeral có dữ liệu được chuẩn bị trước.

Không nên cho shadow version ghi vào production database rồi dựa vào việc “sẽ xóa dữ liệu sau”. Một số thay đổi không thể đảo ngược đầy đủ, như phát sinh giao dịch, trigger, audit event, sequence, CDC event hoặc thông báo đã gửi ra ngoài.

Nếu phải đánh giá migration hoặc logic ghi, nên dùng snapshot/copy đã được phê duyệt, dữ liệu tổng hợp hoặc masked data, và kiểm tra kết quả trên môi trường tách biệt.

### 4.3. Chặn message, event và background job

Shadow service có thể khởi động consumer hoặc scheduler giống phiên bản thật. Nếu cả stable và shadow cùng consume queue, một message có thể được xử lý hai lần hoặc tạo ra kết quả không mong muốn.

Biện pháp:

- Không khởi chạy consumer production trong shadow mode.
- Dùng queue/topic riêng cho thử nghiệm.
- Chặn publish ra topic production.
- Tắt cron và scheduled job ở shadow instance.
- Nếu cần kiểm tra consumer, dùng bản sao message vào môi trường riêng.
- Dùng idempotency và deduplication trong nghiệp vụ thật, nhưng không xem chúng là lý do để cho phép shadow ghi production.

### 4.4. Side effect có thể gián tiếp

Một request có thể gọi service A; service A lại publish event, service B gửi email và service C cập nhật dữ liệu. Chỉ chặn thao tác ghi trực tiếp của shadow service chưa đủ nếu downstream vẫn nhận request.

Do đó, cần lập dependency map và xác định side effect ở toàn bộ chuỗi gọi. Với những dependency không thể sandbox, áp dụng deny-by-default ở network hoặc thay bằng stub/adapter.

## 5. Xử lý dữ liệu và thông tin xác thực trong request mirror

Request thực tế có thể chứa thông tin cá nhân, token, cookie, địa chỉ, dữ liệu thanh toán hoặc nội dung nghiệp vụ nhạy cảm. Nhân bản request đồng nghĩa mở rộng số nơi dữ liệu được xử lý và lưu giữ.

### 5.1. Tối thiểu hóa dữ liệu

- Chỉ mirror route và trường dữ liệu cần cho mục tiêu kiểm thử.
- Loại bỏ Authorization header, session cookie, API key và token trước khi chuyển bản sao.
- Mask hoặc tokenize dữ liệu cá nhân theo chính sách.
- Không mirror request body có dữ liệu thanh toán hoặc bí mật nếu không có phê duyệt và biện pháp bảo vệ phù hợp.
- Không ghi raw payload vào log nếu chỉ cần metadata hoặc hash.
- Giới hạn quyền truy cập vào shadow environment và result store.
- Đặt retention và quy trình xóa dữ liệu replay.

Nếu candidate cần xác thực để chạy logic, dùng shadow identity có quyền tối thiểu và token riêng. Không sao chép token production từ request gốc sang shadow backend.

### 5.2. Giữ tính hữu ích sau khi masking

Masking không nên phá hỏng đặc tính cần kiểm tra. Ví dụ, nếu candidate xử lý địa chỉ email, có thể thay bằng địa chỉ giả nhưng giữ định dạng và độ dài phù hợp; nếu kiểm tra phân loại giao dịch, cần giữ cấu trúc và phân bố giá trị mà không để lộ thông tin thật.

Cần kiểm tra:

- Schema và kiểu dữ liệu vẫn hợp lệ.
- Ràng buộc quan hệ được giữ nếu cần.
- Giá trị nhạy cảm không thể khôi phục từ dữ liệu đã mask.
- Test vẫn bao phủ trường hợp biên và dữ liệu bất thường.
- Không tạo dữ liệu giả có thể bị nhầm là giao dịch hoặc tài khoản thật.

### 5.3. Lưu trữ recorded traffic

Nếu request được ghi để replay, kho dữ liệu phải có quyền truy cập, mã hóa, retention và audit phù hợp. Ghi lại raw HTTP request có thể bao gồm body lớn, cookie hoặc token; nên ưu tiên schema đã lọc và biến đổi trước khi lưu.

Không lưu secret trong test fixture hoặc file replay. Nếu cần giữ một giá trị định danh để liên kết nhiều request, dùng surrogate ID hoặc tokenization có kiểm soát thay cho dữ liệu thật.

## 6. So sánh stable và shadow response

Response từ hai phiên bản có thể khác nhau dù cả hai đều hoạt động đúng. Thời gian, ID sinh ngẫu nhiên, thứ tự trường, cache state hoặc dữ liệu thay đổi giữa hai lần đọc có thể tạo khác biệt không có ý nghĩa nghiệp vụ.

### 6.1. Những trường nên so sánh

- HTTP status hoặc loại kết quả.
- Schema và kiểu dữ liệu response.
- Trường nghiệp vụ quan trọng.
- Quy tắc tính toán, tổng tiền hoặc trạng thái.
- Error class và validation result.
- Latency và tài nguyên sử dụng.
- Các dependency được gọi và kết quả của chúng.

### 6.2. Chuẩn hóa trước khi so sánh

Có thể loại trừ hoặc chuẩn hóa:

- Timestamp sinh tại runtime.
- Request ID, trace ID và random UUID.
- Header hop-by-hop hoặc header do proxy thêm.
- Thứ tự phần tử trong collection không có thứ tự nghiệp vụ.
- Giá trị cache metadata.
- Trường chỉ dùng cho debug hoặc telemetry.

Không loại bỏ trường nghiệp vụ chỉ để làm tỷ lệ match cao hơn. Mọi normalization rule cần được review, version hóa và lưu cùng báo cáo so sánh.

### 6.3. Phân loại khác biệt

| Kết quả | Diễn giải | Hành động |
|---|---|---|
| Equivalent | Kết quả tương đương theo quy tắc nghiệp vụ | Có thể tiếp tục đánh giá các gate khác |
| Expected difference | Khác biệt đã được thiết kế và phê duyệt | Ghi nhận và kiểm tra phạm vi |
| Functional mismatch | Khác kết quả nghiệp vụ hoặc schema ngoài dự kiến | Điều tra và sửa candidate |
| Shadow error | Candidate lỗi trong khi stable thành công | Phân tích log/trace và dependency |
| Timeout/overload | Candidate không xử lý kịp tải mirror | Kiểm tra capacity, concurrency và code path |
| Inconclusive | Dữ liệu không đủ hoặc hai lần xử lý không thể so sánh | Bổ sung test hoặc replay có kiểm soát |

Không nên dùng một tỷ lệ response giống nhau duy nhất làm điều kiện phát hành. Cần phân loại mismatch theo mức độ nghiêm trọng và ảnh hưởng đến nghiệp vụ.

### 6.4. So sánh dữ liệu thay đổi theo thời gian

Stable và shadow xử lý cùng một request nhưng có thể đọc database ở hai thời điểm khác nhau. Một bản ghi có thể được cập nhật giữa hai lần đọc, dẫn đến response khác nhau dù code giống nhau.

Để giảm nhiễu:

- Dùng snapshot hoặc read replica có độ trễ được đo.
- Gắn thời điểm đọc hoặc version dữ liệu vào kết quả.
- Chỉ so sánh trường có semantics ổn định.
- Dùng recorded replay trên snapshot nhất quán khi cần so sánh chính xác.
- Phân biệt mismatch do dữ liệu thay đổi với mismatch do logic.

## 7. Giới hạn sampling và kiểm soát tải

Mirror 100% traffic có thể nhân đôi lượng xử lý ở tầng ứng dụng và làm tăng tải lên dependency. Trong nhiều trường hợp, nên bắt đầu bằng một tỷ lệ nhỏ và tăng dần khi candidate ổn định.

### 7.1. Sampling theo tỷ lệ

Sampling có thể dựa trên:

- Tỷ lệ phần trăm request.
- Route hoặc endpoint.
- Tenant hoặc nhóm người dùng đã được phép.
- Kích thước request hoặc loại nội dung.
- Region hoặc loại client.
- Mẫu request đại diện cho nghiệp vụ quan trọng.

Không nên chỉ sample ngẫu nhiên nếu một số luồng hiếm nhưng quan trọng cần được kiểm tra. Có thể kết hợp sampling ngẫu nhiên với allowlist route hoặc test case đặc biệt.

### 7.2. Rate limit và concurrency limit

Đặt giới hạn riêng cho:

- Số request mirror mỗi giây.
- Số request shadow đang xử lý đồng thời.
- Kích thước request tối đa.
- Tổng byte mirror mỗi phút/giờ.
- Thời gian xử lý tối đa của shadow.
- Số lần retry khi mirror transport thất bại.

Nếu candidate chậm, không nên để backlog tăng vô hạn. Cần drop hoặc giảm sampling theo chính sách và phát cảnh báo. Luồng mirror không được làm cạn thread, connection pool hoặc buffer của luồng chính.

### 7.3. Bắt đầu nhỏ và tăng theo bằng chứng

Một trình tự triển khai tham khảo:

1. Chạy unit, integration và contract test.
2. Replay tập request đã được lọc trong môi trường riêng.
3. Mirror một tỷ lệ nhỏ traffic đến shadow backend đã cô lập side effect.
4. So sánh functional result, error và latency.
5. Tăng tỷ lệ theo từng bước nếu capacity và kết quả đạt.
6. Dừng mirror khi có lỗi nghiêm trọng, backlog tăng hoặc dependency bị ảnh hưởng.
7. Chỉ sau khi đánh giá đủ bằng chứng mới cân nhắc canary, nơi candidate thực sự phục vụ một phần traffic.

## 8. Quy trình thiết kế và vận hành shadow test

### Bước 1: Xác định câu hỏi cần kiểm chứng

Ví dụ: phiên bản mới có parse request đúng không, response có tương đương không, latency có tăng không, candidate có tương thích với payload thực tế không, hay một thuật toán mới có làm thay đổi kết quả nghiệp vụ?

Không nên mirror chỉ vì công cụ hỗ trợ. Cần xác định metric và tiêu chí thành công trước.

### Bước 2: Chọn route và phạm vi dữ liệu

Chọn endpoint phù hợp, loại bỏ route có side effect không thể sandbox, xác định sampling và quy tắc masking. Đánh giá request body, header, cookie và credential.

### Bước 3: Chuẩn bị shadow environment

Triển khai candidate bằng artifact digest đã xác định. Cấu hình shadow identity riêng, read-only data access hoặc snapshot riêng, sandbox dependency, egress policy và giới hạn tài nguyên. Tắt consumer, cron và tác vụ nền không cần thiết.

### Bước 4: Kiểm tra side-effect guard

Thử các request có thể ghi dữ liệu, gửi thông báo hoặc gọi API bên ngoài. Xác minh các thao tác bị chặn hoặc được chuyển sang sandbox. Kiểm tra cả downstream call, không chỉ code path trực tiếp.

### Bước 5: Bật mirror với tỷ lệ nhỏ

Gắn release ID, mirror policy revision và candidate version. Xác nhận response chính không bị chậm đáng kể và không phụ thuộc kết quả shadow.

### Bước 6: Thu thập và so sánh

Theo dõi mirror success/drop, shadow error, latency, resource usage, response mismatch và side-effect blocked. Lưu mẫu đại diện và liên kết đến trace.

### Bước 7: Đánh giá và quyết định

Phân loại mismatch, xác minh dữ liệu và xem xét rủi ro. Có thể tiếp tục tăng sampling, giữ nguyên để điều tra, dừng mirror hoặc quay lại chỉnh sửa candidate.

### Bước 8: Tắt và dọn thử nghiệm

Tắt mirror rule, dừng shadow workload, thu hồi credential, xóa dữ liệu tạm theo retention policy và xác nhận không còn route hoặc job shadow. Giữ báo cáo cần thiết cho release evidence.

~~~mermaid
flowchart TD
    A["Xác định mục tiêu và route"] --> B["Lọc/mask request"]
    B --> C["Chuẩn bị shadow environment"]
    C --> D["Cô lập database và dependency"]
    D --> E["Kiểm thử side-effect guard"]
    E --> F{"Guard hoạt động đúng?"}
    F -->|Không| G["Không bật mirror; sửa cách cô lập"]
    F -->|Có| H["Bật sampling nhỏ"]
    H --> I["Thu thập response và telemetry"]
    I --> J["So sánh stable với shadow"]
    J --> K{"Kết quả và capacity đạt?"}
    K -->|Có| L["Tăng sampling hoặc kết thúc đánh giá"]
    K -->|Không rõ| M["Giữ tỷ lệ / điều tra"]
    K -->|Lỗi nghiêm trọng| N["Dừng mirror và xử lý candidate"]
    L --> O["Lưu evidence và cleanup"]
    M --> J
    N --> O
~~~

## 9. Ví dụ: shadow traffic cho API tính phí vận chuyển

Giả sử dịch vụ **shipping-api** đang chạy phiên bản **2.3.0**. Nhóm phát triển thay thuật toán tính phí trong phiên bản **2.4.0** và muốn so sánh kết quả trên request thực tế trước khi canary.

Luồng thử nghiệm:

1. Gateway tiếp tục gửi request gốc đến **2.3.0**.
2. 5% request thuộc route tính phí được mirror đến **2.4.0**.
3. Shadow service dùng dataset đã mask và database snapshot chỉ đọc.
4. Các lệnh tạo vận đơn, đặt lịch lấy hàng và gửi thông báo bị chặn bằng adapter.
5. Response stable và shadow được chuẩn hóa, sau đó so sánh các trường như vùng giao hàng, trọng lượng tính phí, phụ phí và tổng tiền.
6. Kết quả mismatch được phân loại theo loại dịch vụ, vùng và trường hợp tính phí.
7. Candidate có latency trong ngưỡng và không có mismatch nghiêm trọng sau khi xử lý các trường hợp biên.
8. Nhóm lưu báo cáo, tắt mirror và chuyển sang giai đoạn canary có kiểm soát.

Nếu shadow service được cấp production credential và gọi trực tiếp API tạo vận đơn, mỗi request mirror có thể tạo thêm một vận đơn thật. Vì vậy, việc response shadow không được trả cho client không đồng nghĩa side effect đã được ngăn chặn. Quyền truy cập và dependency phải được cô lập trước khi bật mirror.

## 10. Các lỗi thường gặp khi triển khai shadow traffic

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Cho shadow ghi vào production database | Dữ liệu bị ghi trùng hoặc sai | Read-only, snapshot hoặc database riêng |
| Dùng chung credential production | Candidate có thể thực hiện giao dịch thật | Shadow identity và secret riêng |
| Không chặn email/SMS/payment | Người dùng hoặc đối tác nhận tác động trùng | Sandbox, adapter và egress deny policy |
| Shadow consumer đọc queue production | Message bị xử lý hai lần | Tắt consumer hoặc dùng queue bản sao |
| Mirror đồng bộ và không giới hạn | Tăng latency hoặc làm nghẽn request chính | Bất đồng bộ, bounded queue và drop policy |
| Mirror 100% ngay từ đầu | Candidate hoặc dependency bị quá tải | Sampling và concurrency limit tăng dần |
| Sao chép token/cookie nguyên vẹn | Mở rộng phạm vi lộ credential | Loại bỏ header nhạy cảm và dùng shadow identity |
| So sánh response thô | Báo mismatch do timestamp/ID ngẫu nhiên | Chuẩn hóa theo quy tắc đã review |
| Bỏ qua dữ liệu thay đổi giữa hai lần đọc | Kết luận sai về logic candidate | Snapshot, version dữ liệu và replay |
| Chỉ nhìn tỷ lệ match tổng | Bỏ sót lỗi ở luồng nghiệp vụ quan trọng | Phân loại mismatch theo mức độ và route |
| Không dọn shadow workload | Tiếp tục tốn tài nguyên và mở rộng bề mặt truy cập | Cleanup, thu hồi credential và audit route |

## 11. Checklist trước khi bật shadow traffic

### Mục tiêu và phạm vi

- [ ] Câu hỏi cần kiểm chứng và tiêu chí thành công đã rõ.
- [ ] Route, loại request và sampling policy đã được xác định.
- [ ] Candidate dùng đúng artifact digest và config revision.
- [ ] Đã phân biệt shadow traffic với canary và recorded replay.

### Side-effect protection

- [ ] Shadow service không có quyền ghi production database.
- [ ] Payment, email, SMS, webhook và API có tác dụng phụ dùng sandbox hoặc adapter.
- [ ] Consumer, cron và background job production đã bị tắt hoặc cô lập.
- [ ] Network egress chỉ cho phép dependency cần thiết.
- [ ] Downstream side effect đã được kiểm tra, không chỉ thao tác trực tiếp.
- [ ] Có audit cho thao tác bị chặn hoặc mô phỏng.

### Dữ liệu và bảo mật

- [ ] Authorization, cookie, token và secret được loại bỏ hoặc thay thế.
- [ ] Payload nhạy cảm được mask/tokenize theo chính sách.
- [ ] Kho replay và result store có quyền, mã hóa, retention và audit.
- [ ] Shadow identity có quyền tối thiểu và credential riêng.

### Capacity và quan sát

- [ ] Mirror bất đồng bộ hoặc không làm chậm request chính.
- [ ] Có rate limit, concurrency limit, timeout và bounded queue.
- [ ] Có drop policy khi shadow quá tải.
- [ ] Dashboard theo dõi mirror volume, errors, latency, mismatch và side effect.
- [ ] Metric gắn với release ID, candidate version và route.

### Kết thúc thử nghiệm

- [ ] Có điều kiện dừng mirror.
- [ ] Có kế hoạch tắt route và shadow workload.
- [ ] Credential tạm được thu hồi.
- [ ] Dữ liệu thử nghiệm được giữ/xóa theo retention policy.
- [ ] Báo cáo so sánh và quyết định được lưu trong release evidence.

## 12. Đo lường hiệu quả shadow test

Một số chỉ số hữu ích:

- **Mirror coverage:** tỷ lệ request thuộc phạm vi được nhân bản thành công.
- **Mirror drop rate:** tỷ lệ bản sao bị loại do sampling, queue đầy hoặc policy.
- **Shadow processing success rate:** tỷ lệ request shadow được xử lý thành công.
- **Response mismatch rate:** tỷ lệ response khác theo quy tắc so sánh.
- **Critical mismatch count:** số khác biệt ảnh hưởng đến logic hoặc dữ liệu nghiệp vụ.
- **Shadow latency:** latency p50/p95/p99 của candidate.
- **Primary latency impact:** mức thay đổi latency của request chính khi bật mirror.
- **Side-effect block count:** số thao tác có tác dụng phụ được chặn hoặc mô phỏng.
- **Dependency saturation:** mức sử dụng database, queue và API ngoài trong lúc mirror.
- **Data sanitization coverage:** tỷ lệ request đã qua bước lọc/masking cần thiết.

Các chỉ số cần được đọc cùng phạm vi và chất lượng mẫu. Mirror coverage thấp có thể khiến kết luận thiếu đại diện; mismatch rate thấp không đủ nếu các route quan trọng không được mirror. Side-effect block count bằng không cũng chưa chứng minh an toàn nếu chưa xác minh guard hoạt động bằng test có chủ đích.

## 13. Kết luận

Shadow traffic cho phép phiên bản ứng viên xử lý bản sao của request thực tế trong khi phiên bản stable tiếp tục phục vụ client. Kỹ thuật này giúp kiểm tra tính tương thích, latency và kết quả nghiệp vụ trên dữ liệu gần thực tế trước khi chuyển traffic thật. Recorded replay bổ sung khả năng tái tạo cùng input, còn canary kiểm tra candidate bằng cách thực sự phục vụ một phần request.

Điều kiện quan trọng là cô lập side effects ở mọi lớp: database, queue, scheduler, payment, notification, webhook và dependency bên ngoài. Kết hợp read-only data access, sandbox, adapter, egress policy, credential riêng, masking, sampling và bounded queue giúp shadow test không làm ảnh hưởng luồng chính. Khi response được so sánh theo quy tắc nghiệp vụ và kết quả được gắn với release ID, đội ngũ có thêm bằng chứng để quyết định có chuyển sang canary hoặc phát hành hay cần tiếp tục sửa candidate.
