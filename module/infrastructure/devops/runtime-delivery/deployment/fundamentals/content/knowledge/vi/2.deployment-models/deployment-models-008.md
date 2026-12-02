# Phạm vi ảnh hưởng của một lần thay đổi

Một thay đổi phần mềm có thể bắt đầu từ một dòng cấu hình hoặc một phiên bản dịch vụ, nhưng hậu quả của nó có thể lan sang nhiều người dùng, dịch vụ phụ thuộc và khu vực vận hành. Ví dụ, cập nhật một API thanh toán có thể làm tăng lỗi ở chính API đó, khiến dịch vụ đặt hàng chờ lâu hơn, giữ kết nối cơ sở dữ liệu lâu hơn và cuối cùng ảnh hưởng đến toàn bộ luồng đặt hàng. Phạm vi mà một thay đổi hoặc sự cố có thể tác động đến được gọi là **phạm vi ảnh hưởng (blast radius)**.

Trong DEVOPS_DEPLOYMENT_FUNDAMENTALS, kiểm soát blast radius là một phần của triển khai an toàn. Mục tiêu là hiểu thay đổi có thể tác động đến đâu, giới hạn số người dùng và thành phần bị ảnh hưởng nếu có lỗi, đồng thời phát hiện sớm để dừng hoặc phục hồi trước khi sự cố lan rộng.

## 1. Blast radius là gì?

Blast radius mô tả phạm vi hệ thống, dữ liệu và người dùng có thể chịu tác động từ một thay đổi hoặc một lỗi. Phạm vi này bao gồm cả ảnh hưởng trực tiếp và ảnh hưởng gián tiếp thông qua các quan hệ phụ thuộc.

Ảnh hưởng trực tiếp xảy ra ở thành phần được thay đổi. Chẳng hạn, phiên bản mới của `payment-api` không khởi động được. Ảnh hưởng gián tiếp có thể xuất hiện ở các thành phần gọi API đó: `orders-api` bị timeout, hàng đợi xử lý đơn tăng lên, nhân viên hỗ trợ không tra cứu được trạng thái thanh toán và người dùng không hoàn tất được đơn hàng.

Blast radius không chỉ là số máy chủ bị lỗi. Nó có thể được nhìn theo nhiều chiều:

- **Người dùng và khách hàng:** số người dùng, nhóm khách hàng hoặc tenant bị ảnh hưởng.
- **Dịch vụ và chức năng:** API, tiến trình nền, luồng nghiệp vụ hoặc tính năng phụ thuộc vào thành phần thay đổi.
- **Hạ tầng:** instance, node, cluster, tài khoản cloud, vùng địa lý hoặc trung tâm dữ liệu.
- **Dữ liệu:** bản ghi, bảng, schema, hàng đợi, bucket hoặc dữ liệu dùng chung có thể bị đọc sai, ghi sai hay mất khả năng truy cập.
- **Thời gian:** thời lượng ảnh hưởng, thời điểm xảy ra và khả năng sự cố tiếp tục sau khi rollback.
- **Quyền và bảo mật:** phạm vi tài nguyên mà cấu hình, tài khoản hoặc thành phần bị thay đổi có thể truy cập.

Một thay đổi có thể có blast radius nhỏ theo chiều hạ tầng nhưng lớn theo chiều người dùng. Ví dụ, chỉ một instance của dịch vụ đăng nhập bị lỗi vẫn có thể ảnh hưởng đến người dùng trên nhiều ứng dụng nếu mọi ứng dụng đều phụ thuộc vào instance đó. Vì vậy, cần xem xét các chiều liên quan thay vì chỉ đếm số tài nguyên được cập nhật.

## 2. Vì sao một thay đổi có thể lan rộng?

Ứng dụng hiện đại thường được tạo thành từ nhiều dịch vụ, thư viện, cơ sở dữ liệu, hàng đợi, cổng mạng và nền tảng dùng chung. Một thành phần có thể là điểm phụ thuộc của nhiều luồng nghiệp vụ. Khi thành phần đó thay đổi hoặc mất khả năng phục vụ, tác động có thể truyền qua các kết nối này.

```mermaid
flowchart TD
    U[User] --> W[Web application]
    W --> O[Orders API]
    O --> P[Payment API]
    O --> Q[Message queue]
    P --> D[(Shared database)]
    Q --> N[Notification worker]
    N --> D
    style P fill:#fce8e6,stroke:#c5221f,color:#202124
```

Trong sơ đồ, nếu thay đổi ở `Payment API` làm API chậm hoặc trả lỗi, `Orders API` có thể phải chờ hoặc thử lại. Nếu cơ chế retry không có giới hạn, số yêu cầu lặp có thể tăng, làm cạn kết nối hoặc tài nguyên của các thành phần khác. Một thay đổi cục bộ vì thế có thể tạo ra chuỗi ảnh hưởng.

Một số nguyên nhân phổ biến làm blast radius lớn hơn dự kiến:

**Phụ thuộc dùng chung:** nhiều dịch vụ cùng sử dụng một cơ sở dữ liệu, identity provider, DNS, registry hoặc message broker. Lỗi tại thành phần dùng chung có thể ảnh hưởng nhiều luồng độc lập.

**Phạm vi triển khai quá rộng:** cập nhật đồng thời tất cả instance, mọi tenant hoặc nhiều vùng địa lý khiến nhiều đối tượng cùng chịu rủi ro trước khi nhóm có cơ hội đánh giá kết quả.

**Quyền truy cập quá lớn:** một service account hoặc pipeline có quyền thay đổi nhiều môi trường và tài nguyên. Lỗi cấu hình hoặc thao tác nhầm có thể vượt khỏi phạm vi ứng dụng dự kiến.

**Thay đổi dữ liệu không tương thích:** phiên bản mới thay đổi schema hoặc cách diễn giải dữ liệu dùng chung. Ngay cả khi ứng dụng được rollback, dữ liệu đã chuyển đổi có thể khiến phiên bản cũ không hoạt động đúng.

**Cơ chế phục hồi khuếch đại sự cố:** retry liên tục, tự động scale không giới hạn hoặc vòng điều chỉnh nhiều lần thực hiện một thao tác không idempotent có thể làm tăng tải và mở rộng tác động.

## 3. Phân biệt phạm vi thay đổi và phạm vi ảnh hưởng

Phạm vi thay đổi (change scope) là những thành phần mà nhóm dự định sửa hoặc triển khai. Blast radius là phạm vi có thể chịu hậu quả khi thay đổi đó gây lỗi. Hai phạm vi có liên quan nhưng không đồng nhất.

Ví dụ, một lần triển khai chỉ cập nhật `payment-api` trong một cluster. Đó là phạm vi thay đổi trực tiếp. Nhưng nếu cluster đó phục vụ mọi khu vực và `payment-api` là phụ thuộc bắt buộc của tất cả đơn hàng, blast radius có thể bao gồm toàn bộ khách hàng sử dụng chức năng thanh toán.

Ngược lại, một bản cập nhật có thể chạm đến nhiều instance nhưng blast radius thực tế được giới hạn nếu các instance nằm trong một nhóm canary nhỏ, được cô lập khỏi phần lớn lưu lượng và có thể dừng rollout trước khi mở rộng. Vì vậy, không nên đánh giá mức độ an toàn chỉ bằng số file, service hoặc instance được sửa.

| Góc nhìn | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Change scope | Nhóm định thay đổi những gì? | Cập nhật image của `payment-api` |
| Direct impact | Thành phần nào trực tiếp nhận thay đổi? | Các instance `payment-api` trong cluster A |
| Dependency impact | Thành phần nào phụ thuộc vào chúng? | `orders-api`, tác vụ đối soát và cổng thanh toán |
| User impact | Ai có thể nhận thấy lỗi? | Khách hàng đặt đơn qua cluster A |
| Recovery scope | Cần phục hồi những gì để dịch vụ hoạt động lại? | Phiên bản API, cấu hình, kết nối và có thể cả dữ liệu |

## 4. Cách ước lượng blast radius trước khi triển khai

Ước lượng blast radius bắt đầu từ việc hiểu thay đổi và lần theo các phụ thuộc của thành phần được sửa. Nhóm triển khai có thể thực hiện theo các bước sau:

1. **Xác định chính xác thay đổi:** phiên bản artifact, cấu hình, quyền, schema hoặc quy tắc định tuyến nào sẽ thay đổi? Có thay đổi nào được thực hiện tự động kèm theo không?
2. **Xác định phạm vi trực tiếp:** liệt kê môi trường, cluster, instance, tenant, vùng và nhóm lưu lượng sẽ nhận thay đổi.
3. **Lần theo phụ thuộc:** xác định dịch vụ gọi vào, dịch vụ được gọi, kho dữ liệu, hàng đợi và nền tảng dùng chung. Chú ý cả phụ thuộc đồng bộ lẫn xử lý nền.
4. **Đánh giá mức độ quan trọng:** nếu thành phần không sẵn sàng, chức năng nào bị gián đoạn? Có đường xử lý thay thế không? Ảnh hưởng có liên quan đến tiền, dữ liệu nhạy cảm hoặc thao tác không thể đảo ngược không?
5. **Xem xét khả năng lan truyền:** timeout, retry, queue backlog, dùng chung tài nguyên hoặc quyền rộng có thể làm tác động tăng lên như thế nào?
6. **Xác định điểm dừng và phục hồi:** chỉ số nào khiến nhóm dừng rollout? Có thể rollback artifact không? Dữ liệu và cấu hình có tương thích với phiên bản trước không?

Một bản đồ phụ thuộc hoặc sơ đồ luồng dữ liệu giúp nhóm nhìn thấy các đường lan truyền. Bản đồ này cần phản ánh cả phụ thuộc kỹ thuật và quan hệ nghiệp vụ. Chỉ nhìn sơ đồ mạng có thể bỏ sót việc một API nhỏ là điều kiện bắt buộc để hoàn tất một giao dịch quan trọng.

Khi so sánh các phương án triển khai, nhóm có thể đánh giá định tính theo hai câu hỏi: khả năng xảy ra lỗi lớn đến đâu và hậu quả nếu lỗi xảy ra lớn đến mức nào. Đây là cách sắp xếp ưu tiên kiểm soát rủi ro, không phải một công thức điểm số chuẩn áp dụng cho mọi hệ thống. Thay đổi dữ liệu khó đảo ngược, thành phần dùng chung hoặc chức năng thiết yếu thường cần phạm vi thử nghiệm nhỏ và điều kiện phê duyệt chặt hơn.

## 5. Các kỹ thuật giới hạn blast radius

### Triển khai theo từng nhóm nhỏ

Thay vì cập nhật tất cả instance cùng lúc, rolling deployment thay thế từng nhóm theo giới hạn số instance được phép unavailable. Canary deployment bắt đầu với một phần nhỏ lưu lượng hoặc một nhóm instance, quan sát kết quả rồi mới mở rộng. Blue-green deployment duy trì hai môi trường phiên bản và chuyển lưu lượng khi môi trường mới đạt điều kiện.

Các chiến lược này giới hạn số đối tượng chịu ảnh hưởng ban đầu. Tuy nhiên, chúng chỉ hiệu quả khi nhóm có thể tách lưu lượng và các phiên bản cùng tồn tại an toàn. Nếu phiên bản mới thay đổi schema dùng chung theo cách không tương thích, canary ở tầng ứng dụng vẫn có thể tác động đến toàn bộ người dùng qua cơ sở dữ liệu.

### Chia vùng và nhóm đối tượng

Có thể giới hạn triển khai theo region, cluster, tenant, nhóm khách hàng hoặc nhóm máy chủ. Ví dụ, triển khai trước ở một vùng ít lưu lượng, sau đó mở rộng sang các vùng khác khi số liệu ổn định. Các nhóm cần có ranh giới đủ độc lập để lỗi ở một nhóm không tự động lan sang nhóm còn lại.

### Cô lập lỗi và tài nguyên

Bulkhead chia hệ thống thành các vùng tài nguyên riêng để sự cố ở một vùng không làm cạn tài nguyên của vùng khác. Timeout, giới hạn concurrency, connection pool riêng, queue riêng và circuit breaker giúp hạn chế việc một dịch vụ chậm kéo theo các dịch vụ phụ thuộc. Các giới hạn cần được thiết kế phù hợp với lưu lượng thực tế để tránh tự tạo ra lỗi do cấu hình quá thấp.

### Giới hạn quyền và phạm vi tự động hóa

Pipeline triển khai nên chỉ có quyền cần thiết đối với môi trường và tài nguyên thuộc nhiệm vụ. Tách credential giữa development, staging và production; giới hạn quyền theo namespace, project hoặc tài khoản; yêu cầu xác nhận bổ sung cho thay đổi có phạm vi lớn. Điều này làm giảm khả năng một lỗi trong pipeline ảnh hưởng đến nhiều môi trường.

### Dùng feature flag và điều khiển lưu lượng

Feature flag có thể cho phép triển khai mã trước nhưng bật tính năng sau theo nhóm người dùng. Bộ định tuyến hoặc service mesh có thể giới hạn tỷ lệ lưu lượng đi đến phiên bản mới. Khi metric xấu đi, nhóm có thể tắt tính năng hoặc chuyển lưu lượng về phiên bản ổn định mà không cần thay đổi toàn bộ artifact ngay lập tức.

Feature flag cần có chủ sở hữu, thời hạn xem xét và quy trình dọn dẹp. Một flag không được kiểm soát có thể tạo ra nhiều nhánh hành vi khó kiểm thử và làm tăng rủi ro về sau.

### Bảo vệ dữ liệu và khả năng tương thích

Thay đổi schema nên được chia thành các bước tương thích khi có thể. Một quy trình thường dùng là mở rộng schema để phiên bản cũ và mới cùng hoạt động, triển khai ứng dụng mới, chuyển đổi dữ liệu có kiểm soát rồi mới loại bỏ cấu trúc cũ sau khi xác minh. Cần sao lưu, kiểm tra khả năng phục hồi và xác định trước cách xử lý nếu migration dừng giữa chừng.

## 6. Ví dụ: triển khai phiên bản mới của Payment API

Giả sử nhóm chuẩn bị triển khai `payment-api:4.2.0`. Phiên bản mới thay đổi cách gọi cổng thanh toán và cải thiện xử lý timeout. Dịch vụ được nhiều luồng đặt hàng sử dụng, đồng thời ghi trạng thái giao dịch vào cơ sở dữ liệu dùng chung.

Nếu nhóm cập nhật tất cả instance cùng lúc, một lỗi trong xử lý timeout có thể khiến nhiều giao dịch bị treo. `orders-api` có thể gửi lại yêu cầu, làm tăng tải và tạo nguy cơ ghi nhận giao dịch trùng nếu API không xử lý idempotency đúng cách. Phạm vi ảnh hưởng khi đó có thể bao gồm cả thanh toán, đơn hàng và đối soát.

Nhóm có thể giảm rủi ro bằng cách triển khai theo trình tự:

1. Kiểm tra tương thích của schema và xác nhận khóa idempotency được xử lý nhất quán giữa phiên bản cũ và mới.
2. Triển khai phiên bản mới lên một nhóm instance canary, chỉ nhận một tỷ lệ nhỏ lưu lượng có thể kiểm soát.
3. Theo dõi tỷ lệ thanh toán thành công, timeout, giao dịch trùng, độ trễ, số lần retry và trạng thái hàng đợi.
4. Dừng mở rộng nếu một ngưỡng cảnh báo bị vượt; chuyển lưu lượng khỏi canary và điều tra log cùng trace.
5. Chỉ tăng dần phạm vi khi số liệu ổn định và xác minh được các giao dịch đã hoàn tất đúng.

Nếu lỗi chỉ nằm ở logic ứng dụng và dữ liệu vẫn tương thích, rollback về `4.1.x` có thể là phương án phù hợp. Nếu phiên bản mới đã ghi dữ liệu theo định dạng mà phiên bản cũ không hiểu, rollback ứng dụng đơn thuần có thể làm sự cố nặng hơn. Khi đó cần kế hoạch roll-forward hoặc chuyển đổi dữ liệu có kiểm soát. Ví dụ này cho thấy giới hạn blast radius phải bao gồm cả dữ liệu và phụ thuộc nghiệp vụ, không chỉ số instance canary.

## 7. Phát hiện khi blast radius đang mở rộng

Giới hạn phạm vi ban đầu chỉ có tác dụng khi nhóm nhận biết được tác động và dừng đúng lúc. Trong quá trình rollout, cần quan sát các tín hiệu phản ánh cả thành phần được cập nhật và các dịch vụ phụ thuộc:

- Tỷ lệ lỗi, timeout và độ trễ theo phiên bản, vùng hoặc nhóm lưu lượng.
- Số instance sẵn sàng, số lần restart và trạng thái health/readiness.
- Số yêu cầu retry, queue backlog, connection pool và mức sử dụng CPU/bộ nhớ.
- Tỷ lệ giao dịch nghiệp vụ thành công, giao dịch trùng hoặc giao dịch ở trạng thái không xác định.
- Phân bố lỗi ở các dịch vụ phụ thuộc và mức độ ảnh hưởng theo tenant hoặc khu vực.

Metric tổng hợp toàn hệ thống có thể che khuất một nhóm nhỏ đang gặp lỗi nghiêm trọng. Vì vậy, nên phân đoạn dữ liệu theo phiên bản, region, tenant hoặc cohort khi phù hợp. Cảnh báo cần gắn với điều kiện dừng rollout và người có trách nhiệm xử lý.

Khi phát hiện tác động lan rộng, nhóm cần dừng việc mở rộng rollout, giới hạn hoặc chuyển lưu lượng, bảo vệ dữ liệu đang xử lý và xác định thành phần gây ra chuỗi lỗi. Sau đó mới chọn rollback, roll-forward hoặc biện pháp giảm tải. Tự động rollback chỉ an toàn khi hệ thống đã xác định rõ điều kiện kích hoạt và phiên bản trước tương thích với trạng thái dữ liệu hiện tại.

## 8. Checklist trước khi mở rộng rollout

Trước khi tăng phạm vi từ nhóm thử nghiệm lên toàn bộ hệ thống, người phụ trách triển khai nên xác nhận:

- Đã xác định thành phần trực tiếp thay đổi và các phụ thuộc quan trọng.
- Đã biết nhóm người dùng, region, tenant và tài nguyên có thể chịu tác động.
- Đã có giới hạn rollout, tỷ lệ lưu lượng và điều kiện dừng rõ ràng.
- Đã kiểm tra quyền của pipeline và phạm vi tài nguyên mà credential có thể thay đổi.
- Đã đánh giá khả năng tương thích dữ liệu giữa phiên bản mới và phiên bản trước.
- Đã có metric, log, trace và cảnh báo đủ chi tiết để phát hiện lỗi ở từng nhóm.
- Đã chuẩn bị phương án rollback hoặc roll-forward cùng người có quyền quyết định.

Blast radius không thể luôn được đưa về bằng không, vì các thành phần vẫn có thể chia sẻ dữ liệu và phụ thuộc. Nhưng khi nhóm hiểu đường lan truyền, chia nhỏ phạm vi triển khai, cô lập tài nguyên, kiểm soát quyền và theo dõi đúng tín hiệu, một lỗi có thể được giữ trong giới hạn có thể xử lý. Đây là cơ sở để triển khai thường xuyên mà vẫn bảo vệ tính liên tục của dịch vụ và dữ liệu.
