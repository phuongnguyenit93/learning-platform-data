# Đo kết quả tại điểm người dùng quan sát

Một hệ thống có thể báo CPU thấp, mọi tiến trình đều chạy và các health check nội bộ đều xanh, trong khi người dùng vẫn không đăng nhập được, chờ quá lâu hoặc không hoàn tất được giao dịch. Vì vậy, kiểm thử độ tin cậy cần đo kết quả tại điểm người dùng thực sự sử dụng dịch vụ. Các chỉ số hạ tầng và trạng thái thành phần giúp giải thích nguyên nhân; chúng không thay thế bằng chứng rằng người dùng đã hoàn thành công việc cần làm.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào mục tiêu SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Trọng tâm là xác định điểm đo phù hợp, định nghĩa request hoặc hành trình nghiệp vụ thành công, đo latency và availability từ góc nhìn người dùng, kết hợp dữ liệu tổng hợp với quan sát người dùng thực, rồi thu thập bằng chứng có thể đối chiếu trong các tình huống bình thường và lỗi.

## 1. Vì sao phải đo ở điểm người dùng quan sát?

Người dùng đánh giá dịch vụ qua kết quả cuối cùng: trang có hiển thị được không, thao tác có hoàn tất không, dữ liệu có đúng không và họ phải chờ bao lâu. Những gì xảy ra bên trong hệ thống chỉ có ý nghĩa khi liên hệ được với trải nghiệm đó.

Ví dụ, một API có thể trả HTTP 200 trong 50 ms nhưng phần nội dung lại báo giao dịch đang lỗi. Một endpoint health check có thể trả lời bình thường trong khi endpoint tạo đơn bị timeout do database hết connection. Một ứng dụng có thể nhận yêu cầu thành công nhưng message xử lý nền bị kẹt hàng giờ, khiến người dùng không nhận được xác nhận. Nếu chỉ đo trạng thái máy chủ hoặc mã phản hồi HTTP, các vấn đề này có thể bị bỏ sót.

Đo tại điểm người dùng quan sát giúp trả lời các câu hỏi:

- Người dùng có truy cập được chức năng quan trọng không?
- Yêu cầu có hoàn tất đúng kết quả nghiệp vụ không?
- Thời gian từ lúc người dùng bắt đầu thao tác đến khi nhận được kết quả hữu ích là bao lâu?
- Một lỗi ảnh hưởng đến tất cả người dùng, một khu vực, một loại thiết bị hay một tenant?
- Khi hệ thống suy giảm hoặc failover, trải nghiệm bị gián đoạn bao lâu và phục hồi lúc nào?
- Sau khi dịch vụ hoạt động lại, dữ liệu và trạng thái giao dịch có đúng không?

Điểm đo này thường nằm ở client, trình duyệt, ứng dụng di động, API công khai hoặc một probe mô phỏng người dùng. Nên kết hợp các điểm đo đó với metric, log và trace phía máy chủ để đi từ triệu chứng đến nguyên nhân.

## 2. Xác định đơn vị đo: request, thao tác hay hành trình nghiệp vụ

Không phải mọi request đều đại diện cho một kết quả người dùng. Một màn hình có thể gọi nhiều API; một giao dịch có thể đi qua nhiều dịch vụ; một API bất đồng bộ có thể chỉ xác nhận đã nhận việc rồi xử lý sau. Trước khi tạo SLI, hãy xác định đơn vị mà người dùng muốn hoàn thành.

### 2.1. Request đơn lẻ

Với một thao tác đơn giản như tra cứu hồ sơ hoặc đọc danh sách, có thể đo tỷ lệ request hợp lệ hoàn tất thành công và latency từ lúc client bắt đầu gửi đến khi nhận được phản hồi có ích.

Một request được tính là thành công cần đáp ứng tiêu chí đã định, ví dụ:

- Request hợp lệ được xử lý theo hợp đồng API.
- Phản hồi có cấu trúc và nội dung đúng, không chỉ có mã HTTP thành công.
- Thời gian hoàn tất nằm trong ngưỡng được dùng cho SLI latency nếu SLI yêu cầu giới hạn thời gian.
- Không có lỗi chức năng bị che giấu trong payload hoặc trạng thái trả về.

Nếu người dùng gửi dữ liệu không hợp lệ, phản hồi từ chối đúng hợp đồng có thể là kết quả thành công của chức năng xác thực đầu vào. Cần phân loại rõ request không hợp lệ với request hợp lệ bị hệ thống từ chối do quá tải, dependency lỗi hoặc quyền truy cập bị hỏng. Không loại bỏ lỗi hệ thống khỏi mẫu số chỉ để làm tỷ lệ thành công đẹp hơn.

### 2.2. Thao tác nghiệp vụ

Một thao tác có thể gồm nhiều request nhưng người dùng chỉ quan tâm kết quả cuối. Ví dụ, nút “Lưu hồ sơ” có thể gọi API xác thực, tải tệp, cập nhật dữ liệu và làm mới màn hình. Thao tác chỉ nên được tính hoàn tất khi trạng thái đã lưu đúng và người dùng nhận được xác nhận phù hợp.

Đo thời gian từ sự kiện bắt đầu do người dùng kích hoạt đến sự kiện hoàn tất có ý nghĩa. Nếu một bước thất bại và người dùng phải thử lại, cần ghi nhận lần thử, thời gian tổng và kết quả cuối cùng theo quy tắc SLI.

### 2.3. Hành trình nghiệp vụ nhiều bước

Với các luồng như đặt hàng, đăng ký hoặc thanh toán, hãy đo tỷ lệ người dùng hoàn thành toàn bộ hành trình quan trọng. Mỗi bước riêng lẻ có thể có tỷ lệ thành công cao nhưng xác suất hoàn thành cả hành trình thấp hơn do lỗi tích lũy hoặc người dùng bỏ cuộc.

Ví dụ hành trình đặt hàng:

```mermaid
flowchart TD
    A[Người dùng bắt đầu checkout] --> B[Xác nhận địa chỉ]
    B --> C[Chọn phương thức thanh toán]
    C --> D[Gửi yêu cầu đặt hàng]
    D --> E[Nhận xác nhận đơn hợp lệ]
    E --> F[Hành trình hoàn tất]
```

SLI có thể đo tỷ lệ hành trình bắt đầu hợp lệ và kết thúc bằng xác nhận đơn hợp lệ trong thời hạn. Cần ghi rõ cách xử lý người dùng chủ động rời luồng, phiên hết hạn, request bị hủy và lỗi hệ thống. Không nên tự động coi mọi hành trình không hoàn tất là lỗi hệ thống nếu người dùng đổi ý; cũng không được loại bỏ các trường hợp bỏ cuộc do trang treo hoặc phản hồi quá chậm mà không phân tích.

## 3. Định nghĩa SLI từ góc nhìn người dùng

**SLI (Service Level Indicator)** là chỉ số định lượng phản ánh một khía cạnh dịch vụ mà người dùng quan tâm. SLI tốt có định nghĩa rõ ràng, có thể đo lặp lại và liên kết trực tiếp với kết quả sử dụng dịch vụ.

Một số SLI thường dùng:

| Khía cạnh | SLI ở điểm người dùng | Câu hỏi |
|---|---|---|
| Availability | Tỷ lệ request hoặc thao tác hợp lệ hoàn tất thành công | Người dùng có sử dụng được chức năng khi cần không? |
| Latency | Tỷ lệ thao tác hoàn tất dưới ngưỡng; p50/p95/p99 | Người dùng phải chờ bao lâu? |
| Correctness | Tỷ lệ kết quả khớp với kỳ vọng nghiệp vụ | Kết quả trả về có đúng không? |
| Journey completion | Tỷ lệ hành trình quan trọng hoàn tất | Người dùng có hoàn thành công việc đầu cuối không? |
| Freshness | Độ trễ từ khi dữ liệu thay đổi đến khi người dùng nhìn thấy | Người dùng có thấy dữ liệu đủ mới không? |
| Recovery | Thời gian từ lúc người dùng bị ảnh hưởng đến lúc thao tác thành công trở lại | Trải nghiệm được khôi phục trong bao lâu? |

Không cần dùng tất cả SLI cho mọi dịch vụ. Chọn chỉ số phù hợp với chức năng, cam kết và tác động nghiệp vụ. Ví dụ, một API tra cứu có thể quan tâm availability, latency và freshness; một dịch vụ thanh toán cần thêm correctness, tính duy nhất giao dịch và khả năng đối soát.

### 3.1. Availability theo request

Một công thức phổ biến là:

\[
Availability_{request} = \frac{\text{Số request hợp lệ hoàn tất thành công}}{\text{Tổng số request hợp lệ được thử}} \times 100\%
\]

Mẫu số cần bao gồm những request hợp lệ mà người dùng đã thử, kể cả request timeout, lỗi máy chủ hoặc bị từ chối do hệ thống quá tải. Cần định nghĩa riêng các trường hợp bị loại như request sai định dạng do client, bot không thuộc phạm vi hoặc thao tác bị người dùng hủy trước khi gửi.

Ví dụ, trong cửa sổ đo có 100.000 request hợp lệ, 99.920 request hoàn tất đúng theo tiêu chí. Availability theo request là 99,92%. Nếu 80 request còn lại bị timeout hoặc trả lỗi hệ thống, chúng phải được tính là thất bại dù các máy chủ vẫn báo khỏe.

Availability theo request không giống availability theo thời gian. Một dịch vụ có thể xử lý rất nhiều request thành công và có một khoảng gián đoạn ngắn nhưng ảnh hưởng nặng đến người dùng trong thời gian đó. Cần chọn cách đo phù hợp với cam kết và có thể theo dõi cả hai khi cần.

### 3.2. Availability theo thời gian

Với phép đo theo thời gian, cần định nghĩa khoảng thời gian dịch vụ được xem là sẵn sàng tại điểm quan sát. Một cách biểu diễn là:

\[
Availability_{time} = \frac{\text{Thời gian đáp ứng tiêu chí sẵn sàng}}{\text{Tổng thời gian trong cửa sổ đo}} \times 100\%
\]

Ví dụ, probe kiểm tra hành trình đăng nhập mỗi phút. Mỗi khoảng được phân loại theo tiêu chí thành công đã định. Cần ghi rõ độ phân giải phép đo, cách xử lý lần probe bị mất, lỗi của chính probe và thời gian giữa hai lần kiểm tra. Probe mỗi phút không thể xác định chính xác thời điểm gián đoạn bắt đầu hoặc kết thúc trong từng giây; sai số lấy mẫu phải được hiểu khi báo cáo.

Nếu không có lưu lượng người dùng trong một khoảng thời gian, request-based SLI không có mẫu để đánh giá. Synthetic probe có thể cung cấp tín hiệu liên tục, nhưng cần phân biệt kết quả probe với kết quả của người dùng thực.

### 3.3. Latency tại client

Latency mà người dùng cảm nhận có thể bao gồm nhiều thành phần:

- Thời gian DNS lookup và thiết lập kết nối.
- TCP/TLS handshake hoặc thiết lập kết nối bảo mật tương đương.
- Độ trễ mạng giữa client và điểm vào dịch vụ.
- Thời gian chờ tại gateway, load balancer, queue và các pool.
- Thời gian xử lý phía máy chủ và các dependency.
- Thời gian truyền response và tải dữ liệu về client.
- Thời gian parse, render và cập nhật giao diện nếu đo thao tác trên trình duyệt/ứng dụng.
- Thời gian retry hoặc chờ người dùng thực hiện lại thao tác.

Vì vậy, server-side processing time thấp không bảo đảm user-perceived latency thấp. Để đo đúng, hãy chọn mốc bắt đầu và kết thúc ở client. Ví dụ, thao tác tải trang có thể đo từ lúc điều hướng bắt đầu đến khi nội dung quan trọng hiển thị và có thể tương tác, thay vì chỉ đo thời gian API đầu tiên trả về.

### 3.4. Correctness và kết quả hữu ích

HTTP 200, 201 hoặc 202 không tự chứng minh thao tác thành công theo nghĩa nghiệp vụ. Một response có thể chứa trạng thái thất bại, dữ liệu cũ hoặc mã giao dịch không hợp lệ. SLI correctness cần kiểm tra kết quả theo hợp đồng nghiệp vụ.

Ví dụ, với thao tác tạo đơn, kết quả đúng có thể yêu cầu:

- Người dùng nhận được mã đơn hợp lệ.
- Đơn tồn tại ở trạng thái phù hợp.
- Tổng tiền và các dòng hàng đúng.
- Giao dịch không bị tạo trùng khi request được gửi lại.
- Nếu API chỉ trả `202 Accepted`, trạng thái hoàn tất cuối cùng phải đạt trong thời hạn được định nghĩa.

Với dữ liệu bất đồng bộ, nên có ít nhất hai phép đo: tỷ lệ request được tiếp nhận đúng và tỷ lệ công việc cuối cùng hoàn tất đúng trong deadline. Nếu chỉ đo accepted response, message bị kẹt vẫn có thể bị che khuất.

## 4. Đo latency bằng phân vị và phân bố

Giá trị trung bình có thể che khuất một nhóm người dùng phải chờ rất lâu. Vì vậy, nên xem phân bố latency và các phân vị.

- **p50:** một nửa số phép đo có latency không vượt quá giá trị này; đại diện cho trường hợp giữa phân bố.
- **p95:** 95% phép đo không vượt quá giá trị này; giúp quan sát nhóm request chậm hơn phần lớn.
- **p99:** 99% phép đo không vượt quá giá trị này; nhạy hơn với đuôi latency, nhưng cần đủ mẫu để diễn giải.
- **Max:** giá trị lớn nhất quan sát được; hữu ích để tìm trường hợp cực đoan nhưng dễ bị chi phối bởi một mẫu bất thường.

Ví dụ, p50 là 120 ms nhưng p99 là 4 giây. Người dùng thường thấy phản hồi nhanh, nhưng một nhóm nhỏ gặp trải nghiệm rất chậm. Nếu chỉ báo cáo trung bình hoặc p50, vấn đề ở đuôi phân bố có thể bị bỏ qua.

### 4.1. Không gộp percentile sai cách

Không thể lấy trung bình p95 của nhiều máy chủ hoặc nhiều vùng rồi xem đó là p95 toàn hệ thống. Phân vị không có tính cộng tuyến như tổng hoặc trung bình. Hãy tổng hợp histogram phù hợp hoặc tính percentile từ tập mẫu được gộp đúng cách, đồng thời kiểm tra các nhóm có hành vi khác nhau.

Phân rã latency theo:

- Endpoint hoặc hành trình nghiệp vụ.
- Khu vực địa lý và loại mạng nếu có dữ liệu đáng tin cậy.
- Loại thiết bị, phiên bản ứng dụng hoặc trình duyệt.
- Tenant hoặc nhóm người dùng theo phân loại an toàn.
- Kết quả thành công/thất bại và trạng thái cache.

Tránh tạo nhãn có cardinality quá cao như user ID, request ID hoặc email. Các giá trị đó phù hợp hơn với log/trace có kiểm soát, không phải nhãn metric tổng hợp.

### 4.2. Chọn ngưỡng latency có ý nghĩa

Ngưỡng cần gắn với trải nghiệm hoặc hợp đồng chức năng. Ví dụ, nếu yêu cầu là 95% thao tác tìm kiếm hoàn tất dưới 500 ms, SLI có thể đo tỷ lệ thao tác hợp lệ đáp ứng ngưỡng đó. Một p95 dưới 500 ms cũng có thể diễn đạt cùng mục tiêu nếu cửa sổ, phạm vi và cách lấy mẫu rõ ràng.

Đối với hành trình nhiều bước, nên đo cả latency từng bước và thời gian đầu cuối. Một bước chậm có thể làm người dùng bỏ cuộc; nhiều bước hơi chậm cộng lại cũng có thể làm toàn hành trình vượt ngưỡng.

## 5. Chọn điểm đo và phương pháp quan sát

Không có một nguồn đo duy nhất bao phủ mọi khía cạnh. Kết hợp synthetic monitoring, Real User Monitoring (RUM), kiểm tra API và telemetry phía máy chủ.

### 5.1. Synthetic monitoring

Synthetic monitoring dùng probe hoặc kịch bản tự động mô phỏng thao tác người dùng theo lịch. Probe có thể chạy từ một hoặc nhiều vị trí quan sát và thực hiện hành trình như đăng nhập bằng tài khoản kiểm thử, tìm kiếm, đọc dữ liệu hoặc tạo giao dịch thử có thể dọn dẹp.

Ưu điểm:

- Có thể chạy ngay cả khi không có người dùng thật.
- Có lịch, dữ liệu và kết quả nhất quán để so sánh.
- Có thể kiểm tra hành trình quan trọng đầu cuối.
- Hữu ích để phát hiện lỗi trước khi có báo cáo từ người dùng.

Giới hạn:

- Probe không đại diện cho mọi thiết bị, mạng hoặc hành vi người dùng.
- Tài khoản thử, dữ liệu thử và đường mạng của probe có thể khác thực tế.
- Probe có thể tự gặp lỗi; cần giám sát trạng thái và độ trễ của chính hệ thống đo.
- Probe tạo giao dịch thật hoặc tác dụng phụ cần có cơ chế cô lập và dọn dữ liệu an toàn.

Nên chạy probe từ nhiều điểm quan sát phù hợp, có kiểm soát tần suất và phân biệt lỗi ở một điểm với lỗi toàn dịch vụ. Không dùng một probe duy nhất làm bằng chứng chắc chắn cho toàn bộ người dùng.

### 5.2. Real User Monitoring (RUM)

RUM thu thập tín hiệu từ phiên sử dụng thực tế trên trình duyệt hoặc ứng dụng, chẳng hạn thời gian tải trang, lỗi JavaScript, thời gian API, phiên bản client, loại kết nối và kết quả thao tác.

RUM cho thấy sự khác biệt về thiết bị, mạng, khu vực, phiên bản ứng dụng và cách người dùng tương tác. Nó có thể phát hiện vấn đề chỉ xảy ra với một nhóm client hoặc một nhà mạng mà synthetic probe không mô phỏng được.

RUM cũng có giới hạn: chỉ quan sát được người dùng đã đến được điểm có thể gửi telemetry; người dùng không tải được ứng dụng có thể không gửi được sự kiện. Sampling, chặn telemetry, offline mode, quyền riêng tư và phiên bản SDK có thể làm dữ liệu thiếu. Vì vậy, nên kết hợp RUM với synthetic probe và server-side signals.

Thu thập dữ liệu RUM theo nguyên tắc tối thiểu cần thiết. Không đưa nội dung form, token, mật khẩu, thông tin thanh toán hoặc dữ liệu cá nhân nhạy cảm vào metric, log hay trace. Dùng ID phiên ngẫu nhiên hoặc correlation ID có thời hạn khi cần liên kết sự kiện, và tuân thủ chính sách bảo vệ dữ liệu.

### 5.3. Kiểm tra API từ bên ngoài

Black-box API probe gọi endpoint công khai theo hợp đồng người dùng và xác minh status, schema, nội dung, quyền truy cập, latency và tác dụng phụ mong đợi. Cách này phù hợp để kiểm tra API mà không phụ thuộc vào việc đọc trạng thái nội bộ.

Với API ghi, dùng tài khoản và dữ liệu thử riêng, idempotency key, namespace và quy trình cleanup. Nếu chỉ gửi request mà không đối soát dữ liệu sau đó, probe có thể bỏ sót việc tạo trùng hoặc mất dữ liệu.

### 5.4. Telemetry phía máy chủ để giải thích

Metric, log và trace phía máy chủ giúp tìm nguyên nhân khi user-facing SLI suy giảm. Ví dụ, p99 tại client tăng có thể liên quan đến DNS, gateway queue, database pool, dependency chậm hoặc retransmission mạng. Trace phân tách thời gian từng span; log cung cấp chi tiết sự kiện; metric cho thấy xu hướng và phạm vi.

Không lấy một metric nội bộ làm thay thế SLI người dùng. Hãy liên kết telemetry với request hoặc hành trình thông qua trace context/correlation ID, nhưng tránh đưa ID riêng tư vào nhãn metric.

## 6. Thiết kế SLI/SLO và error budget

**SLO (Service Level Objective)** là mục tiêu định lượng cho SLI trong một cửa sổ thời gian. SLO cần ghi rõ phạm vi chức năng, loại request, nhóm người dùng, cách tính và cửa sổ đo.

Ví dụ:

- 99,9% request tra cứu hợp lệ hoàn tất thành công trong cửa sổ 28 ngày.
- 95% thao tác tìm kiếm hoàn tất dưới 500 ms trong cửa sổ 7 ngày.
- 99,5% hành trình tạo đơn được hoàn tất đúng trong 30 giây, không tính các trường hợp người dùng chủ động hủy trước khi gửi yêu cầu cuối.

Các con số trên chỉ là ví dụ. SLO thực tế cần dựa trên yêu cầu nghiệp vụ và dữ liệu sử dụng.

### 6.1. Error budget

Error budget là phần lỗi hoặc thời gian không đáp ứng mà SLO cho phép trong cửa sổ đo. Nếu SLO request success là 99,9%, ngân sách thất bại là 0,1% số request hợp lệ trong cửa sổ đó. Nếu SLO availability theo thời gian là 99,9% trong cửa sổ 30 ngày, ngân sách thời gian không sẵn sàng xấp xỉ 43,2 phút.

Không trộn ngân sách theo request với ngân sách theo thời gian. Một dịch vụ có thể tiêu thụ ít ngân sách request nhưng có một khoảng gián đoạn ảnh hưởng mạnh đến người dùng; hai SLI đo các góc nhìn khác nhau.

### 6.2. Chọn SLO cho chức năng cốt lõi

Không nên tạo một SLO duy nhất cho mọi endpoint nếu mức độ quan trọng và đặc tính trải nghiệm khác nhau. Chức năng thanh toán, xác thực hoặc tạo đơn có thể cần SLO correctness và availability chặt hơn một chức năng báo cáo có thể chạy lại.

Khi một hành trình phụ thuộc nhiều dịch vụ, hãy đo SLI đầu cuối tại điểm người dùng và có SLI thành phần để chẩn đoán. Không cộng hoặc nhân các SLO thành phần một cách máy móc nếu chưa xét sự phụ thuộc, tương quan lỗi, retry, cache và fallback.

## 7. Đo thao tác bất đồng bộ và trạng thái cuối cùng

Nhiều API trả về nhanh bằng `202 Accepted` vì công việc được đưa vào hàng đợi xử lý sau. Từ góc nhìn người dùng, việc được nhận yêu cầu chưa chắc là đã hoàn tất công việc.

Nên đo riêng:

1. **Acceptance SLI:** tỷ lệ yêu cầu hợp lệ được tiếp nhận và trả xác nhận đúng.
2. **Completion SLI:** tỷ lệ công việc hoàn tất đúng trong thời hạn nghiệp vụ.
3. **Freshness/queue SLI:** tuổi message lâu nhất, thời gian chờ hoặc độ trễ từ lúc tiếp nhận đến khi kết quả xuất hiện.

Ví dụ, người dùng gửi yêu cầu xuất báo cáo và nhận `202 Accepted`. Hệ thống có thể đáp ứng acceptance SLI, nhưng nếu báo cáo không được tạo trong 10 phút thì completion SLI không đạt. Cần đo thời gian từ lúc gửi yêu cầu đến khi tệp hợp lệ có thể tải xuống, không chỉ thời gian API trả phản hồi.

Với thông báo, email hoặc webhook, xác định sự kiện hoàn tất phù hợp. “Đã đưa vào queue”, “consumer đã xử lý”, “nhà cung cấp đã chấp nhận” và “người nhận đã nhận được” là các mốc khác nhau. Chỉ dùng mốc có thể quan sát và phù hợp với cam kết dịch vụ; không tuyên bố biết người nhận đã đọc nếu hệ thống không có bằng chứng đó.

## 8. Đo kết quả trong kiểm thử fault injection và failover

Khi gây lỗi có kiểm soát, hãy giữ góc nhìn người dùng làm trục chính. Cần biết lúc nào người dùng bắt đầu bị ảnh hưởng, thao tác nào thất bại, thời điểm nào dịch vụ phục hồi và dữ liệu cuối cùng có đúng không.

Một kịch bản có thể ghi các mốc:

- \(t_0\): thời điểm bắt đầu gây lỗi hoặc sự cố được kích hoạt.
- \(t_i\): thời điểm probe hoặc client đầu tiên quan sát thấy ảnh hưởng.
- \(t_f\): thời điểm failover/chuyển đổi bắt đầu hoặc hoàn tất theo định nghĩa.
- \(t_r\): thời điểm thao tác người dùng đạt lại tiêu chí thành công ổn định.
- \(t_c\): thời điểm backlog và trạng thái dữ liệu hội tụ theo deadline đã định.

Từ đó có thể phân biệt thời gian phát hiện, thời gian chuyển đổi, thời gian phục hồi trải nghiệm và thời gian hoàn tất công việc tồn đọng. Định nghĩa rõ mốc nào được dùng làm RTO theo cam kết của tổ chức. Không mặc định thời điểm process xanh là thời điểm người dùng đã phục hồi.

### 8.1. Probe liên tục và lưu dấu sự kiện

Chạy synthetic probe với tần suất phù hợp trước, trong và sau khi gây lỗi. Lưu request ID, thời điểm bắt đầu/kết thúc, vị trí probe, loại thao tác, kết quả và latency. Nếu probe tạo dữ liệu, dùng marker riêng để tìm và đối soát sau thử nghiệm.

Không chỉ lưu lần probe thất bại đầu tiên. Lưu chuỗi mẫu liên tục để xác định lỗi kéo dài, chập chờn hoặc phục hồi không ổn định. Một probe thành công đơn lẻ sau failover chưa chứng minh hệ thống đã ổn định; cần tiêu chí ổn định trong một khoảng hoặc số mẫu được quy định trước.

### 8.2. Phân biệt tác động theo nhóm người dùng

Trong RUM hoặc synthetic probe đa vùng, phân tách kết quả theo khu vực, thiết bị, phiên bản client và luồng nghiệp vụ. Một sự cố có thể chỉ ảnh hưởng người dùng ở một vùng mạng hoặc phiên bản ứng dụng cũ. Báo cáo trung bình toàn hệ thống có thể che khuất nhóm bị ảnh hưởng.

Chỉ phân đoạn theo dữ liệu cần thiết và an toàn. Tránh dùng định danh cá nhân trực tiếp; nhóm theo vùng rộng, loại thiết bị hoặc phiên bản có thể đủ để tìm mẫu lỗi.

### 8.3. Đối soát kết quả sau failover

Sau khi request thành công trở lại, kiểm tra dữ liệu và tác dụng phụ. So sánh transaction marker, idempotency key, order/payment reference hoặc mã nghiệp vụ giữa client log và dữ liệu được khôi phục. Tìm giao dịch mất, trùng, sai trạng thái hoặc chưa hoàn tất.

Một dịch vụ có thể đạt availability SLI sau failover nhưng vẫn vi phạm correctness nếu giao dịch đã xác nhận bị mất. Do đó, user-facing success cần được kết hợp với kiểm tra tính đúng đắn và RPO.

## 9. Đồng bộ thời gian và liên kết bằng chứng

Để đo thời gian đầu cuối và dựng lại chuỗi sự kiện, các thành phần cần có timestamp có thể so sánh. Sai lệch đồng hồ giữa client, gateway, service và database có thể khiến trace trông như một sự kiện xảy ra trước khi request bắt đầu hoặc làm phép tính RTO/RPO sai.

Thực hành nên áp dụng:

- Đồng bộ đồng hồ máy chủ và môi trường kiểm thử bằng cơ chế thời gian chuẩn của tổ chức.
- Dùng timestamp có múi giờ rõ ràng, lưu độ chính xác và nguồn thời gian.
- Phân biệt thời gian wall-clock với thời lượng đo bằng monotonic clock trong cùng tiến trình.
- Truyền trace context hoặc correlation ID qua gateway và các dịch vụ liên quan.
- Ghi lại mốc bắt đầu/kết thúc của client và các span phía server.
- Nêu sai số đồng hồ hoặc khoảng thiếu telemetry nếu không thể xác minh.

Một trace đầu cuối có thể giúp xác định request đã dành bao lâu ở DNS, gateway, service, database và dependency. Nhưng trace có sampling hoặc bị mất span không nên được xem là bằng chứng đầy đủ cho mọi request. Dùng metric tổng hợp để đo SLI và trace/log để điều tra mẫu đại diện hoặc trường hợp lỗi.

## 10. Ví dụ: đo hành trình đặt hàng từ phía người dùng

Giả sử một nền tảng thương mại điện tử có hành trình: mở checkout, xác nhận địa chỉ, chọn thanh toán, gửi đơn và nhận xác nhận. Chủ sở hữu dịch vụ đặt các mục tiêu minh họa:

| SLI | Mục tiêu minh họa | Cách đo |
|---|---|---|
| Journey completion | 99,5% hành trình checkout hợp lệ hoàn tất đúng | Tỷ lệ phiên bắt đầu hợp lệ nhận được order confirmation hợp lệ |
| Latency | 95% thao tác gửi đơn hoàn tất dưới 2 giây | Đo từ lúc người dùng kích hoạt đến lúc nhận kết quả hữu ích |
| Correctness | Không có đơn trùng theo idempotency key | Đối chiếu marker, order ID và request retry |
| Async completion | 99% sự kiện xác nhận được xử lý trong 30 giây | Đo từ lúc event được chấp nhận đến khi trạng thái cuối xuất hiện |

Các mục tiêu là ví dụ; dự án cần phê duyệt ngưỡng phù hợp.

Probe tổng hợp chạy hành trình bằng tài khoản kiểm thử từ nhiều điểm quan sát. RUM thu thời gian thao tác và lỗi client từ phiên người dùng thực, không thu dữ liệu thanh toán hoặc nội dung nhạy cảm. Server-side trace liên kết request qua gateway, order service, payment service và database.

Trong một bài thử mất kết nối tới database primary, probe ghi nhận thao tác gửi đơn bắt đầu lúc 10:00:00 và chỉ thành công ổn định lúc 10:00:24. Trong khoảng đó có request timeout và một lần retry. Server-side trace cho thấy quá trình promote replica hoàn tất trước khi probe thành công, nhưng transaction marker cho thấy một request đã được xác nhận trước sự cố bị thiếu trong dữ liệu sau chuyển đổi. Kết quả này cho thấy trải nghiệm đã phục hồi sau 24 giây, nhưng correctness và RPO chưa đạt. Không thể báo cáo bài thử là thành công chỉ dựa vào việc trang checkout hoạt động trở lại.

Trong tình huống khác, API tạo đơn trả `202 Accepted` trong 100 ms nhưng confirmation chỉ xuất hiện sau 90 giây, trong khi deadline nghiệp vụ là 30 giây. Acceptance latency tốt, nhưng completion SLI không đạt. Đây là lý do cần đo kết quả cuối tại điểm người dùng quan sát.

## 11. Những sai lầm thường gặp

- **Dùng health check nội bộ làm availability SLI:** health check xanh không chứng minh người dùng hoàn thành được chức năng.
- **Coi HTTP 2xx là thành công nghiệp vụ:** response có thể báo lỗi trong payload, trả dữ liệu sai hoặc chỉ xác nhận tiếp nhận công việc.
- **Chỉ đo thời gian xử lý phía server:** bỏ qua DNS, kết nối, mạng, retry, tải dữ liệu và render phía client.
- **Chỉ báo cáo latency trung bình:** che khuất nhóm request ở đuôi phân bố rất chậm.
- **Gộp percentile của từng máy bằng phép trung bình:** tạo ra percentile toàn hệ thống sai.
- **Chỉ dùng synthetic hoặc chỉ dùng RUM:** mỗi phương pháp có vùng mù riêng; cần kết hợp phù hợp.
- **Không phân biệt acceptance và completion:** message được nhận không đồng nghĩa nghiệp vụ đã hoàn tất.
- **Không đo hành trình đầu cuối:** từng API có thể hoạt động nhưng chuỗi thao tác vẫn thất bại.
- **Không tính request bị từ chối do quá tải:** làm tỷ lệ thành công cao giả tạo.
- **Không đồng bộ thời gian hoặc không liên kết trace:** khó xác định thứ tự sự kiện và thời gian phục hồi.
- **Chỉ kiểm tra availability sau failover:** bỏ sót giao dịch mất, trùng hoặc sai trạng thái.
- **Thu thập quá nhiều dữ liệu client:** tăng chi phí và rủi ro riêng tư mà không cải thiện phép đo cần thiết.

## 12. Quy trình xây dựng phép đo tại điểm người dùng

1. **Chọn hành trình quan trọng:** xác định người dùng cần hoàn thành công việc gì và những bước nào thuộc phạm vi.
2. **Định nghĩa thành công:** mô tả kết quả nghiệp vụ đúng, trạng thái cuối, thời hạn và trường hợp ngoại lệ.
3. **Chọn SLI:** xác định availability, latency, correctness, completion hoặc freshness phù hợp.
4. **Định nghĩa mẫu số và cửa sổ:** nêu request hợp lệ, cách phân loại client cancel, lỗi hệ thống, probe lỗi và dữ liệu thiếu.
5. **Chọn điểm đo:** client/RUM, synthetic probe, API black-box và telemetry server-side.
6. **Thiết lập correlation:** đồng bộ thời gian, trace context, request/transaction marker và nguồn oracle.
7. **Đo baseline:** thu phân bố latency, tỷ lệ hoàn tất, lỗi client, kết quả nghiệp vụ và nhóm người dùng.
8. **Chạy tình huống lỗi:** dependency fault, overload, failover hoặc restore trong khi tiếp tục quan sát trải nghiệm.
9. **Đối soát và kết luận:** so sánh SLI/SLO, kiểm tra dữ liệu, xác định thời điểm phục hồi và ghi rõ giới hạn bằng chứng.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Chọn hành trình người dùng] --> B[Định nghĩa kết quả đúng và deadline]
    B --> C[Thiết kế SLI và mẫu số]
    C --> D[Instrument client, probe và server]
    D --> E[Đo baseline và phân bố trải nghiệm]
    E --> F[Chạy fault injection hoặc failover]
    F --> G[Đo ảnh hưởng và thời điểm phục hồi]
    G --> H[Đối soát dữ liệu và so sánh SLO]
    H --> I[Lưu bằng chứng và giới hạn kết luận]
```

## 13. Tiêu chí hoàn tất và báo cáo

Một phép đo user-facing có thể kiểm tra lại cần ghi:

- Hành trình hoặc thao tác được đo, đối tượng người dùng và phạm vi chức năng.
- Định nghĩa kết quả thành công, request hợp lệ, thất bại và trường hợp ngoại lệ.
- Công thức SLI, mẫu số, cửa sổ đo, ngưỡng latency và phân vị được báo cáo.
- Nguồn đo: synthetic, RUM, API black-box, client instrumentation hoặc server telemetry.
- Vị trí probe, phiên bản client, nhóm thiết bị/khu vực và tỷ lệ sampling nếu có.
- Mốc thời gian, correlation ID/trace context và chất lượng đồng bộ đồng hồ.
- Kết quả baseline, kết quả trong lúc lỗi, thời gian phục hồi và kết quả đối soát nghiệp vụ.
- SLO mục tiêu, error budget đã tiêu thụ và giới hạn chưa được kiểm tra.
- Biện pháp bảo vệ dữ liệu người dùng và thời hạn lưu telemetry.

Trước khi kết luận, xác minh điểm đo thực sự nằm trên đường người dùng sử dụng, phép đo bao gồm các lỗi hệ thống, response được kiểm tra về ý nghĩa nghiệp vụ và kết quả cuối đã được đối soát. Nếu probe không bao phủ một khu vực, RUM bị sampling hoặc một phần hành trình chạy qua sandbox, phải ghi rõ giới hạn đó.

Đo kết quả tại điểm người dùng quan sát giúp nối mục tiêu reliability với trải nghiệm thật. Khi kết hợp SLI rõ ràng, phép đo đầu cuối, synthetic monitoring, RUM, telemetry có liên kết và kiểm tra tính đúng đắn dữ liệu, nhóm có thể chứng minh người dùng đã sử dụng được chức năng, biết họ phải chờ bao lâu và xác định chính xác trải nghiệm được phục hồi sau sự cố khi nào.
