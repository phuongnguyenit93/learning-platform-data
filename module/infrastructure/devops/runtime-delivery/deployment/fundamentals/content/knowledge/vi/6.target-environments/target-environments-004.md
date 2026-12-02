# Khác biệt về quy mô, dữ liệu và dịch vụ phụ thuộc

Một ứng dụng thường đi qua nhiều môi trường trước khi phục vụ người dùng thật: development, test, staging, pre-production và production. Các môi trường này có cùng mục tiêu chạy một bản phát hành, nhưng không nhất thiết có cùng quy mô, dữ liệu hoặc hệ thống phụ thuộc. Development có thể chỉ cần một instance và dữ liệu giả lập; staging cần mô phỏng gần hơn cách production kết nối dịch vụ; production phải đáp ứng tải thật, bảo vệ dữ liệu thật và tuân thủ yêu cầu sẵn sàng.

Những khác biệt đó là cần thiết, nhưng nếu không được quản lý có chủ đích, chúng tạo ra lỗi chỉ xuất hiện sau khi phát hành. Một tính năng có thể hoạt động trong test với vài chục bản ghi nhưng chậm khi production có hàng triệu bản ghi. Một luồng thanh toán có thể chạy với mock server nhưng thất bại khi kết nối nhà cung cấp thật. Một ứng dụng có thể hoạt động ở staging với một replica nhưng gặp race condition khi production chạy nhiều replica.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, người học theo dõi vòng đời triển khai từ artifact, cấu hình và môi trường đích đến health check, điều phối lưu lượng và xác minh sau phát hành. Bài học này tập trung vào cách nhận diện, mô tả và kiểm soát khác biệt giữa các môi trường về quy mô, dữ liệu và dịch vụ phụ thuộc để kiểm thử có giá trị và triển khai an toàn.

## 1. Môi trường đích là gì?

Môi trường đích (target environment) là nơi một phiên bản ứng dụng được triển khai và vận hành. Môi trường có thể là một cụm Kubernetes, nhóm máy ảo, tài khoản cloud, namespace, tài khoản SaaS, hệ thống on-premises hoặc kết hợp nhiều nền tảng.

Mỗi môi trường cần có định danh rõ ràng và một bộ thông tin cấu hình riêng:

- Mục đích sử dụng: phát triển, kiểm thử, nghiệm thu, diễn tập hoặc phục vụ người dùng.
- Hạ tầng: region, cluster, node, network, storage và tài nguyên tính toán.
- Cấu hình ứng dụng: endpoint, timeout, feature flag và giới hạn tài nguyên.
- Dữ liệu: nguồn, loại dữ liệu, kích thước, độ mới, quyền truy cập và chính sách lưu trữ.
- Dịch vụ phụ thuộc: database, message broker, payment gateway, identity provider, email/SMS hoặc API bên ngoài.
- Bảo mật: danh tính workload, secret, quyền truy cập, phân đoạn mạng và audit.
- Quy mô vận hành: số replica, lưu lượng, concurrency, throughput và mức sẵn sàng.

Môi trường không chỉ là một tên như staging hoặc production. Hai môi trường cùng tên vẫn có thể khác nhau về cấu hình, dữ liệu, phiên bản dịch vụ và topology. Cần lưu các thuộc tính này thành metadata hoặc cấu hình có thể review để người vận hành biết chính xác bản phát hành đang được thử ở đâu.

### 1.1. Các môi trường thường gặp

| Môi trường | Mục tiêu chính | Đặc điểm thường thấy |
|---|---|---|
| Development | Phát triển và phản hồi nhanh | Nhỏ, dễ tạo lại, dữ liệu tổng hợp, dependency giả lập hoặc sandbox |
| Test/QA | Kiểm tra chức năng và hồi quy | Có bộ dữ liệu kiểm thử, tích hợp các dependency cần xác minh |
| Integration | Kiểm tra giao tiếp giữa nhiều thành phần | Nhiều service cùng chạy, kiểm tra contract, event và luồng dữ liệu |
| Staging | Diễn tập bản phát hành trước production | Cấu hình và quy trình gần production, dữ liệu được kiểm soát |
| Pre-production | Kiểm tra cuối về vận hành, tải hoặc phê duyệt | Có thể mô phỏng topology và quy trình production ở phạm vi giới hạn |
| Production | Phục vụ người dùng và nghiệp vụ thật | Tải thật, dữ liệu thật, yêu cầu bảo mật và sẵn sàng cao |

Không phải tổ chức nào cũng cần đủ tất cả môi trường. Một nhóm nhỏ có thể kết hợp test và integration; hệ thống quan trọng có thể có pre-production riêng hoặc môi trường diễn tập khôi phục. Điều quan trọng là xác định mục tiêu và giới hạn của từng môi trường, tránh tạo thêm môi trường mà không có tiêu chí sử dụng.

### 1.2. Parity và khác biệt có chủ đích

Environment parity là mức độ tương đồng giữa các môi trường ở những thuộc tính có thể ảnh hưởng đến kết quả chạy. Parity không có nghĩa mọi môi trường phải giống hệt production. Nó có nghĩa những khác biệt quan trọng được nhận diện, đo lường và kiểm thử phù hợp.

Ví dụ:

- Có thể dùng database nhỏ hơn ở staging, nhưng cần kiểm tra thêm hiệu năng với dữ liệu có kích thước gần production.
- Có thể dùng sandbox của payment provider, nhưng cần có kiểm thử contract và một quy trình xác minh kết nối production được kiểm soát.
- Có thể giảm số replica ở test, nhưng cần một bài test riêng để xác minh concurrency và hành vi nhiều replica.
- Có thể dùng dữ liệu tổng hợp thay dữ liệu cá nhân thật, nhưng cần giữ phân bố, độ dài, quan hệ và đặc tính dữ liệu đủ gần với trường hợp sử dụng.

Hãy ghi rõ khác biệt nào được chấp nhận, vì sao, rủi ro nào phát sinh và kiểm tra nào bù đắp cho khác biệt đó. Nếu một thuộc tính có thể làm thay đổi hành vi ứng dụng, không nên để nó khác nhau mà không có người chịu trách nhiệm.

## 2. Khác biệt về quy mô và năng lực hạ tầng

Quy mô môi trường ảnh hưởng trực tiếp đến hành vi của ứng dụng. Số lượng instance, CPU, memory, storage, network bandwidth và lưu lượng có thể làm thay đổi latency, throughput, mức tranh chấp tài nguyên và cách hệ thống xử lý lỗi.

### 2.1. Các chiều quy mô cần xem xét

Không nên chỉ so sánh số máy chủ. Một môi trường có thể có ít node nhưng node lớn; môi trường khác có nhiều node nhỏ. Cần xem xét nhiều chiều:

| Chiều quy mô | Câu hỏi cần trả lời | Ví dụ đo lường |
|---|---|---|
| Compute | Có bao nhiêu năng lực xử lý? | CPU core, memory, số node, loại instance |
| Replica | Mỗi service chạy bao nhiêu bản? | Min/max replica, số Pod hoặc process |
| Storage | Dung lượng và hiệu năng lưu trữ ra sao? | Capacity, IOPS, throughput, latency |
| Network | Khả năng truyền tải và giới hạn kết nối? | Bandwidth, connection limit, DNS latency |
| Traffic | Tải thực tế và tải đỉnh là bao nhiêu? | Requests/second, concurrent users, peak factor |
| Data volume | Kích thước và tốc độ tăng dữ liệu? | Rows, objects, message backlog, retention |
| Dependency capacity | Hệ thống phụ thuộc chịu được bao nhiêu? | API quota, DB connections, queue throughput |
| Availability | Mức dự phòng và chịu lỗi? | Replica theo zone, failover, maintenance window |

Những chiều này cần được gắn với yêu cầu nghiệp vụ. Ví dụ, một API có thể đạt throughput cao khi chỉ đọc cache nhưng thất bại khi database connection pool bị giới hạn. Vì vậy, bài kiểm thử tải cần quan sát cả ứng dụng và dependency.

### 2.2. Môi trường nhỏ có thể che giấu lỗi

Một test environment nhỏ thường giúp tiết kiệm chi phí và tăng tốc phản hồi. Tuy nhiên, nó có thể không bộc lộ:

- Race condition chỉ xảy ra khi nhiều request cập nhật cùng dữ liệu.
- Deadlock hoặc lock contention khi có nhiều transaction đồng thời.
- Memory leak tích lũy theo thời gian.
- Connection pool cạn khi số replica hoặc số request tăng.
- Queue backlog tăng nhanh hơn tốc độ consumer xử lý.
- Hot partition hoặc truy vấn chậm khi dữ liệu lớn.
- Lỗi phụ thuộc vào topology, chẳng hạn request đi qua nhiều zone hoặc region.

Do đó, test chức năng trên môi trường nhỏ cần được bổ sung bằng kiểm thử tải, concurrency, soak test hoặc chaos/failure test trong môi trường phù hợp. Không nên suy ra production sẽ ổn định chỉ vì vài request đơn lẻ thành công ở development.

### 2.3. Mô hình hóa tải production

Khi thiết kế staging hoặc performance environment, hãy mô tả tải mục tiêu thay vì chỉ nói “giống production”. Một mô hình có thể gồm:

- Lưu lượng trung bình và lưu lượng đỉnh.
- Tỷ lệ đọc/ghi và phân bố endpoint.
- Số người dùng đồng thời.
- Kích thước request/response.
- Tốc độ tạo message và tốc độ tiêu thụ.
- Tỷ lệ lỗi hoặc retry từ dependency.
- Mức tăng trưởng theo ngày, tuần hoặc chiến dịch.

Ví dụ, một dịch vụ có 200 request/giây trung bình và 1.000 request/giây trong đợt cao điểm cần được kiểm tra ở cả hai mức. Bài test chỉ chạy ở mức trung bình có thể bỏ sót giới hạn connection, queue và autoscaling.

### 2.4. Requests, limits và autoscaling

Ở nền tảng container, resource requests giúp scheduler chọn node và là cơ sở cho một số cơ chế autoscaling; limits giới hạn tài nguyên mà container có thể sử dụng theo cách triển khai của runtime. Các giá trị này cần được xác định từ quan sát và kiểm thử.

Ví dụ cấu hình ở hai môi trường có thể khác nhau:

~~~yaml
# Staging: cấu hình kiểm thử ở tải vừa
resources:
  requests:
    cpu: 250m
    memory: 256Mi
  limits:
    cpu: "1"
    memory: 512Mi

# Production: cấu hình dựa trên đo tải và SLO
resources:
  requests:
    cpu: "1"
    memory: 1Gi
  limits:
    cpu: "2"
    memory: 2Gi
~~~

Các con số chỉ là ví dụ minh họa, không phải khuyến nghị áp dụng trực tiếp. Giá trị thực tế cần dựa trên mức sử dụng, giới hạn node, latency mục tiêu, chi phí và hành vi khi bị throttling hoặc OOM.

Autoscaling cũng cần được kiểm tra trong môi trường đại diện. Nếu staging chỉ có một node, không thể xác minh đầy đủ khả năng scale qua nhiều zone. Nếu production có autoscaler nhưng staging không có, cần một bài kiểm thử riêng để xác nhận metric, quota, thời gian scale và giới hạn hạ tầng.

### 2.5. Topology và khả năng chịu lỗi

Topology mô tả cách tài nguyên được phân bố: node, rack, zone, region, subnet và vị trí lưu trữ. Cùng một số replica nhưng cách phân bố khác nhau có thể tạo mức sẵn sàng rất khác.

Ví dụ, ba replica trên cùng một node vẫn có thể cùng ngừng hoạt động khi node đó lỗi. Ba replica phân bố trên ba node hoặc zone độc lập giảm nguy cơ một lỗi đơn lẻ làm mất toàn bộ service, nếu các dependency cũng có dự phòng phù hợp.

Staging nên mô phỏng các đặc tính topology có ảnh hưởng lớn đến hệ thống: nhiều zone, load balancer, DNS, network policy, storage class và failover. Khi không thể sao chép toàn bộ topology production, cần ghi rõ phần nào chưa được kiểm thử và thực hiện diễn tập hoặc kiểm tra riêng.

## 3. Khác biệt về dữ liệu giữa các môi trường

Dữ liệu thường là khác biệt quan trọng nhất và cũng là nguồn rủi ro lớn. Production chứa dữ liệu nghiệp vụ thật, có thể gồm thông tin cá nhân, giao dịch, hồ sơ khách hàng hoặc dữ liệu nhạy cảm. Development và test cần dữ liệu đủ thực tế để kiểm tra nhưng không nên tùy tiện sao chép dữ liệu production.

### 3.1. Các loại dữ liệu kiểm thử

| Loại dữ liệu | Đặc điểm | Khi phù hợp |
|---|---|---|
| Synthetic data | Tạo mới theo schema và quy tắc nghiệp vụ | Kiểm thử chức năng, tải và dữ liệu biên |
| Seed/reference data | Bộ dữ liệu chuẩn như mã quốc gia, loại trạng thái, danh mục | Khởi tạo môi trường nhất quán |
| Masked data | Dữ liệu nguồn được biến đổi để giảm khả năng nhận diện | Kiểm thử cần giữ cấu trúc và phân bố gần thực tế |
| Anonymized data | Đã xử lý để không thể nhận diện cá nhân theo tiêu chí phù hợp | Phân tích hoặc kiểm thử với yêu cầu bảo vệ dữ liệu |
| Sampled data | Lấy mẫu từ tập dữ liệu lớn theo quy tắc | Kiểm thử logic trên tập dữ liệu nhỏ hơn |
| Production data | Dữ liệu thật đang phục vụ nghiệp vụ | Chỉ sử dụng trong production hoặc trường hợp được cho phép và kiểm soát nghiêm ngặt |

Masking và anonymization không đồng nghĩa. Masking thường thay đổi hoặc che một số trường; dữ liệu vẫn có thể được liên kết lại nếu giữ nguyên khóa hoặc kết hợp với nguồn khác. Anonymization đòi hỏi đánh giá khả năng tái nhận diện trong ngữ cảnh sử dụng. Cần tuân thủ chính sách dữ liệu và yêu cầu pháp lý áp dụng cho tổ chức.

### 3.2. Dữ liệu tổng hợp cần giữ đặc tính nghiệp vụ

Synthetic data không nên chỉ là các chuỗi ngẫu nhiên. Một bộ dữ liệu hữu ích cần giữ các đặc tính có ảnh hưởng đến logic:

- Phân bố giá trị và tỷ lệ trường hợp phổ biến/hiếm.
- Quan hệ khóa chính/khóa ngoại.
- Trạng thái vòng đời, ví dụ đơn hàng mới, đã thanh toán, hoàn tiền hoặc hủy.
- Giá trị biên như chuỗi rỗng, số âm, ngày nhuận, timezone và số lượng rất lớn.
- Dữ liệu không hợp lệ hoặc thiếu trường để kiểm tra validation.
- Mối quan hệ giữa nhiều thực thể và thứ tự sự kiện.
- Đặc điểm về độ dài, kích thước payload và encoding.

Ví dụ, test tính phí giao hàng cần có địa chỉ ở nhiều vùng, kích thước kiện hàng, mức phí tối thiểu, đơn hàng miễn phí và trường hợp không có dịch vụ giao. Nếu mọi bản ghi đều có cùng một địa chỉ và giá trị mặc định, test có thể bỏ sót nhiều nhánh logic.

### 3.3. Masking dữ liệu và bảo vệ quyền riêng tư

Khi cần dùng dữ liệu gần production để kiểm tra truy vấn hoặc luồng tích hợp, có thể áp dụng masking trước khi đưa dữ liệu sang môi trường thấp hơn. Quy trình masking cần:

1. Xác định trường dữ liệu nhạy cảm và phân loại dữ liệu.
2. Chọn cách biến đổi phù hợp: thay thế, tokenization, tổng hợp, xáo trộn hoặc loại bỏ.
3. Giữ các ràng buộc cần thiết như uniqueness, format và quan hệ tham chiếu.
4. Xóa hoặc thay thế định danh trực tiếp và đánh giá khả năng tái nhận diện.
5. Giới hạn quyền truy cập vào cả dữ liệu nguồn lẫn dữ liệu đã biến đổi.
6. Ghi lại phiên bản quy trình, thời điểm, nguồn dữ liệu và kết quả kiểm tra.
7. Kiểm tra dữ liệu sau masking để phát hiện trường bị bỏ sót hoặc quan hệ bị phá vỡ.

Không nên coi việc thay tên và email là đủ để ẩn danh. Các trường như ngày sinh, địa chỉ, vị trí, lịch sử giao dịch và tổ hợp thuộc tính có thể nhận diện một người khi kết hợp với nguồn khác.

### 3.4. Kích thước và độ mới của dữ liệu

Staging có thể dùng ít bản ghi hơn production, nhưng kích thước quá nhỏ làm thay đổi kế hoạch truy vấn, index, cache, partition và thời gian xử lý batch. Dữ liệu cũng có thể quá cũ, thiếu trạng thái mới hoặc không phản ánh các tình huống nghiệp vụ gần đây.

Khi giảm kích thước tập dữ liệu, cần giữ những đặc tính có ảnh hưởng:

- Phân bố dữ liệu theo thời gian và trạng thái.
- Tỷ lệ bản ghi có quan hệ một-nhiều.
- Tỷ lệ bản ghi hiếm hoặc ngoại lệ.
- Độ phân tán khóa và khả năng tạo hot key.
- Kích thước payload và số lượng file/object.
- Độ sâu lịch sử cần thiết cho báo cáo và truy vấn.

Nếu bài kiểm thử nhằm đo hiệu năng production, hãy sử dụng tập dữ liệu và tốc độ phát sinh gần với tải dự kiến, hoặc ghi rõ hệ số quy đổi và giới hạn của phép đo.

### 3.5. Quản lý vòng đời dữ liệu trong môi trường

Dữ liệu kiểm thử cần có vòng đời rõ ràng. Cần xác định ai tạo, ai được đọc, thời gian lưu, cách reset và cách xóa an toàn. Môi trường dùng chung có thể bị test trước làm thay đổi trạng thái khiến test sau thất bại hoặc cho kết quả không lặp lại.

Các thực hành thường dùng:

- Tạo dataset riêng cho mỗi test run hoặc test suite quan trọng.
- Dùng fixture/seed có version để khởi tạo dữ liệu chuẩn.
- Dọn dữ liệu sau test theo quy tắc xác định.
- Tránh dùng chung tài khoản hoặc bản ghi mutable giữa các test chạy song song.
- Dùng snapshot hoặc bản sao có kiểm soát khi cần khởi tạo nhanh.
- Ghi phiên bản schema và migration đã áp dụng cho dataset.
- Không để test job có quyền truy cập production data ngoài phạm vi được phê duyệt.

## 4. Khác biệt về dịch vụ phụ thuộc

Ứng dụng hiếm khi hoạt động độc lập. Nó có thể gọi database, cache, message broker, identity provider, payment gateway, email/SMS, object storage, search engine hoặc API của đối tác. Cách các dependency được cung cấp ở mỗi môi trường có thể làm thay đổi kết quả kiểm thử.

### 4.1. Các cách kết nối dependency

| Cách kết nối | Ưu điểm | Giới hạn và rủi ro |
|---|---|---|
| Mock | Nhanh, kiểm soát response và lỗi dễ dàng | Không xác minh giao thức hoặc hành vi thật của hệ thống |
| Stub/fake service | Có thể mô phỏng contract và trạng thái phổ biến | Mô hình có thể lệch với phiên bản dependency thực |
| Sandbox của nhà cung cấp | Kiểm tra giao tiếp thật theo môi trường thử | Dữ liệu, quota và tính năng có thể khác production |
| Dependency dùng chung trong test | Kiểm tra tích hợp thực tế hơn | Có thể xung đột dữ liệu, cấu hình hoặc test chạy song song |
| Dependency riêng cho mỗi môi trường | Cô lập tốt và dễ kiểm soát | Tăng chi phí vận hành và yêu cầu quản trị |
| Dependency production | Phản ánh hành vi thật | Chỉ dùng theo phạm vi được cho phép; nguy cơ tác động nghiệp vụ thật |

Mock phù hợp để kiểm tra cách ứng dụng xử lý response thành công, timeout, lỗi xác thực hoặc dữ liệu không hợp lệ. Tuy nhiên, mock không chứng minh ứng dụng tương thích với API thật. Cần bổ sung contract test hoặc integration test với sandbox/phiên bản dependency được kiểm soát.

### 4.2. Version và contract của dependency

Một môi trường có thể dùng database, message broker hoặc API version khác với production. Sự khác biệt này có thể làm thay đổi kiểu dữ liệu, thứ tự event, transaction behavior, timeout hoặc mã lỗi.

Nên ghi rõ:

- Tên dịch vụ và nhà cung cấp.
- Endpoint hoặc service discovery name theo môi trường.
- Phiên bản API/protocol.
- Schema hoặc contract revision.
- Quota, rate limit và connection limit.
- Authentication method và danh tính được dùng.
- Timeout, retry policy và circuit breaker.
- Sandbox/test account và giới hạn dữ liệu nếu có.

Khi dependency được nâng cấp, cần xác định môi trường nào nhận phiên bản mới trước, kiểm thử tương thích và ghi lại kết quả. Không nên giả định chỉ vì endpoint giống nhau thì hành vi hoặc phiên bản backend cũng giống nhau.

### 4.3. Giả lập lỗi của dependency

Ứng dụng cần được kiểm tra khi dependency chậm, không sẵn sàng hoặc trả dữ liệu không hợp lệ. Các tình huống thường gặp:

- Connection timeout và read timeout.
- HTTP 429 hoặc quota exceeded.
- HTTP 5xx hoặc lỗi tạm thời.
- Credential hết hạn hoặc bị thu hồi.
- DNS không phân giải được.
- Message bị gửi trùng hoặc đến sai thứ tự.
- Database failover hoặc connection pool cạn.
- Queue backlog tăng và consumer xử lý chậm.
- Storage trả lỗi hoặc độ trễ tăng.

Kiểm thử nên xác minh retry có giới hạn, backoff, idempotency, circuit breaker, dead-letter queue và hành vi degrade/fail closed phù hợp. Không phải lỗi nào cũng nên retry; ví dụ lỗi validation hoặc quyền truy cập thường cần xử lý khác lỗi mạng tạm thời.

### 4.4. Không để test gây tác động ra bên ngoài

Một test tích hợp có thể gửi email, SMS, tạo giao dịch thanh toán hoặc gọi API của đối tác. Cần dùng sandbox, tài khoản thử và địa chỉ nhận được kiểm soát. Với production, những kiểm tra cần thiết phải có phạm vi hẹp, dữ liệu được phê duyệt và cơ chế tránh tạo tác động nghiệp vụ thật.

Các biện pháp hữu ích:

- Dùng endpoint và credential tách biệt theo môi trường.
- Đặt giới hạn quota và chi phí cho test account.
- Chặn gửi đến địa chỉ hoặc số điện thoại thật trong môi trường thấp hơn.
- Dùng idempotency key cho thao tác có thể tạo giao dịch.
- Đặt allowlist network và domain theo môi trường.
- Ghi audit các lời gọi đến hệ thống ngoài.
- Có cleanup hoặc quy trình hoàn tác dữ liệu test.

## 5. Quản lý cấu hình riêng cho từng môi trường

Cùng một artifact cần chạy được ở nhiều môi trường với cấu hình phù hợp. Cấu hình thường khác ở endpoint, tài nguyên, feature flag, logging level, timeout, quota và secret reference.

Ví dụ manifest cấu hình theo môi trường:

~~~yaml
service: order-api
artifact:
  image: registry.example/order-api@sha256:7b2f...a91c
environments:
  staging:
    replicas: 2
    database_ref: secret://staging/order-db
    payment_endpoint: https://sandbox.payment.example
    request_timeout_ms: 3000
  production:
    replicas: 6
    database_ref: secret://production/order-db
    payment_endpoint: https://api.payment.example
    request_timeout_ms: 1500
~~~

Đây là ví dụ minh họa cách tách cấu hình. Không lưu secret value trong file; chỉ lưu tham chiếu. Trong thực tế, schema và cơ chế cấu hình phụ thuộc công cụ triển khai.

### 5.1. Phân loại cấu hình

- **Cấu hình không nhạy cảm:** tên môi trường, timeout, log level, feature flag, giới hạn tài nguyên.
- **Secret:** mật khẩu, token, private key, credential database và API key.
- **Cấu hình hạ tầng:** replica, CPU/memory, storage, network policy, autoscaling.
- **Cấu hình tích hợp:** endpoint, protocol, API version, quota và retry policy.
- **Cấu hình nghiệp vụ:** giới hạn giao dịch, tỷ lệ phí, quy tắc xử lý hoặc feature rollout.

Mỗi loại có thể có chủ sở hữu và quy trình phê duyệt khác nhau. Thay đổi cấu hình nghiệp vụ có thể ảnh hưởng trực tiếp đến kết quả tính toán; thay đổi timeout có thể ảnh hưởng độ trễ và retry; thay đổi secret có thể làm kết nối thất bại nếu ứng dụng chưa nhận giá trị mới.

### 5.2. Kiểm soát configuration drift

Configuration drift xảy ra khi cấu hình thực tế khác cấu hình được quản lý. Nguyên nhân có thể là chỉnh sửa thủ công, pipeline cũ, secret rotation, thay đổi trên console hoặc controller khác ghi đè.

Để kiểm soát drift:

1. Xác định nguồn sự thật cho từng loại cấu hình.
2. Quản lý thay đổi qua version control hoặc hệ thống có audit.
3. Hạn chế sửa trực tiếp trên production.
4. So sánh desired state với actual state định kỳ.
5. Cảnh báo khi có thay đổi ngoài quy trình.
6. Lưu revision cấu hình cùng release record.
7. Có quy trình xử lý drift: chấp nhận, revert hoặc cập nhật nguồn khai báo sau review.

Không nên tự động ghi đè mọi khác biệt mà không hiểu nguồn gốc. Một thay đổi khẩn cấp có thể đã được thực hiện để giảm sự cố; cần ghi nhận và reconcile lại theo quy trình sau khi dịch vụ ổn định.

### 5.3. Bảo vệ secret theo môi trường

Mỗi môi trường nên dùng danh tính và secret riêng. Credential staging không nên có quyền truy cập database hoặc tài khoản thanh toán production. Secret cần được cấp theo nguyên tắc quyền tối thiểu, có thời hạn hoặc khả năng xoay vòng và có audit.

Khi xoay vòng secret, cần xem xét:

- Ứng dụng có đọc lại secret mà không cần restart hay không.
- Có khoảng thời gian cần chấp nhận cả credential cũ và mới hay không.
- Các replica có được cập nhật đồng bộ hay không.
- Kết nối hiện hữu có cần được tạo lại hay không.
- Cách rollback nếu credential mới không hoạt động.

## 6. Tạo ma trận khác biệt giữa các môi trường

Ma trận môi trường giúp đội ngũ nhìn thấy những khác biệt có chủ đích và những khoảng trống cần kiểm thử. Ví dụ:

| Thuộc tính | Development | Test/Integration | Staging | Production |
|---|---|---|---|---|
| Quy mô compute | Nhỏ, linh hoạt | Vừa đủ chạy test song song | Gần production ở thành phần quan trọng | Theo tải thật và SLO |
| Số replica | 1 hoặc ít | Theo test scenario | Mô phỏng topology cần thiết | Autoscaling hoặc số replica được thiết kế |
| Dữ liệu | Synthetic/seed | Synthetic, fixture hoặc masked | Masked/synthetic có phân bố gần thực tế | Dữ liệu nghiệp vụ thật |
| Database | Local/container hoặc shared dev | Bản riêng hoặc schema riêng | Cấu hình gần production | Managed/HA theo yêu cầu |
| Payment/email | Mock hoặc sandbox | Sandbox và contract test | Sandbox hoặc test account có kiểm soát | Endpoint và account production |
| Identity | Tài khoản dev | Test identity | Identity test gần production | Identity thật và MFA/chính sách phù hợp |
| Network | Đơn giản, cô lập | Kết nối dependency cần test | Gần production về routing/policy | Phân đoạn và kiểm soát nghiêm ngặt |
| Observability | Log chi tiết | Report và trace phục vụ test | Dashboard/alert gần production | Giám sát, cảnh báo và audit đầy đủ |
| Mục tiêu | Tốc độ phát triển | Tính đúng và tích hợp | Diễn tập phát hành | Sẵn sàng và bảo vệ nghiệp vụ |

Ma trận phải phản ánh thực tế của tổ chức. Các ô như “gần production” cần được cụ thể hóa bằng giá trị hoặc tiêu chí đo lường: số zone, tỷ lệ tải, phiên bản dependency, kích thước dataset, quota và chính sách mạng.

### 6.1. Đánh giá mức độ tương đồng theo rủi ro

Không phải mọi khác biệt đều quan trọng như nhau. Có thể đánh giá từng khác biệt theo ba yếu tố:

- **Khả năng ảnh hưởng:** khác biệt có thể làm thay đổi logic, hiệu năng, bảo mật hay độ sẵn sàng đến mức nào?
- **Khả năng phát hiện:** test hiện tại có thể nhận ra lỗi do khác biệt đó không?
- **Mức độ tác động:** nếu lỗi lọt vào production, ảnh hưởng đến người dùng và dữ liệu ra sao?

Ví dụ:

| Khác biệt | Rủi ro tiềm ẩn | Kiểm tra bù đắp |
|---|---|---|
| Staging chỉ có 1 replica | Bỏ sót race condition và lỗi session dùng chung | Test concurrency và multi-replica riêng |
| Dataset nhỏ hơn nhiều | Không phát hiện truy vấn chậm hoặc hot partition | Performance test với dataset đại diện |
| Payment dùng mock | Không phát hiện sai contract hoặc credential | Contract test và sandbox integration |
| Chỉ có một zone | Không xác minh failover liên zone | Diễn tập failover hoặc test trên môi trường nhiều zone |
| Dependency version thấp hơn | Bỏ sót lỗi tương thích phiên bản mới | Compatibility test với version production |

## 7. Quy trình xác minh môi trường trước khi triển khai

Trước khi gửi artifact đến target environment, pipeline cần xác minh môi trường thực tế đáp ứng điều kiện của release. Một quy trình có thể gồm:

### Bước 1: Xác nhận đúng target

Kiểm tra environment ID, account/project, cluster, region, namespace và workload. Tránh dựa vào tên hiển thị nếu nhiều tài khoản có tên gần giống nhau. Các thông tin định danh cần được lấy từ cấu hình phát hành đã review.

### Bước 2: Kiểm tra tài nguyên và năng lực

Xác minh node, CPU, memory, storage, quota, replica limit và connection limit. Với môi trường có autoscaling, kiểm tra giới hạn scale và quyền tạo tài nguyên. Không bắt đầu rollout nếu môi trường thiếu năng lực đến mức không thể đạt trạng thái mong muốn.

### Bước 3: Kiểm tra cấu hình và secret

Xác nhận config revision, endpoint, feature flag và secret reference. Kiểm tra secret tồn tại và workload có quyền truy cập, nhưng không in giá trị secret vào log. So sánh cấu hình với baseline được phê duyệt.

### Bước 4: Kiểm tra dữ liệu

Xác nhận schema version, migration state, dữ liệu seed, dataset revision và chính sách masking. Với production, kiểm tra backup, retention và điều kiện migration trước khi thực hiện thay đổi dữ liệu.

### Bước 5: Kiểm tra dịch vụ phụ thuộc

Xác minh DNS, network route, TLS, authentication, API version, quota và health của dependency. Dùng health endpoint hoặc kiểm tra kết nối có giới hạn; tránh tạo giao dịch thật chỉ để xác nhận kết nối.

### Bước 6: Kiểm tra quan sát và phục hồi

Xác nhận log, metric, trace, alert và deployment event có thể thu thập. Kiểm tra rollout strategy, health gate, phương án dừng và phương án phục hồi tương thích với trạng thái dữ liệu.

### Bước 7: Ghi lại kết quả preflight

Lưu environment ID, config revision, dependency version, dataset revision, thời điểm kiểm tra và các điều kiện đạt/không đạt vào release record. Nếu có ngoại lệ, ghi rõ lý do, người phê duyệt và phạm vi.

~~~mermaid
flowchart TD
    A["Chọn target environment"] --> B["Xác minh account, cluster, namespace"]
    B --> C["Kiểm tra capacity và topology"]
    C --> D["Kiểm tra config và secret reference"]
    D --> E["Kiểm tra dữ liệu và schema"]
    E --> F["Kiểm tra dependency và network"]
    F --> G["Kiểm tra observability và recovery"]
    G --> H{"Preflight đạt?"}
    H -->|Có| I["Ghi release evidence và cho phép deploy"]
    H -->|Không| J["Chặn deploy hoặc xử lý ngoại lệ có phê duyệt"]
~~~

## 8. Ví dụ: cùng một bản phát hành qua staging và production

Giả sử dịch vụ **order-api** được build thành container image có digest cố định. Pipeline triển khai cùng digest đó lên staging rồi production. Hai môi trường khác nhau về quy mô, dữ liệu và payment dependency:

| Thuộc tính | Staging | Production |
|---|---|---|
| Artifact | Cùng image digest | Cùng image digest |
| Replica | 2 | 6, có autoscaling |
| Database | Dataset masked 2% và seed | Database nghiệp vụ thật |
| Payment | Sandbox account | Merchant account production |
| Message broker | Cluster test, quota thấp | Cluster HA, throughput cao |
| Traffic | Replay traffic đã loại dữ liệu nhạy cảm | Traffic người dùng thật |
| Secret | Credential staging | Credential production riêng |

Pipeline chạy unit, integration, contract và smoke test ở staging. Một bài performance test dùng dataset tổng hợp có phân bố gần thực tế để kiểm tra truy vấn và connection pool. Sau khi phê duyệt, pipeline promote đúng digest lên production, xác minh config revision và preflight dependency, sau đó rollout theo từng bước.

Ngay cả khi staging đạt, production vẫn có rủi ro do dữ liệu lớn hơn và tải thực tế khác mô hình. Vì vậy, rollout production cần metric gate như error rate, latency p95/p99, saturation, database connection và queue lag. Nếu vượt ngưỡng, dừng mở rộng traffic và đánh giá rollback hoặc roll-forward dựa trên tương thích dữ liệu.

Ví dụ này cho thấy cùng artifact giúp giảm một nguồn khác biệt, nhưng cấu hình, dữ liệu, quy mô và dependency vẫn phải được kiểm soát riêng theo từng môi trường.

## 9. Những lỗi thường gặp khi quản lý môi trường

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Cho rằng staging giống production dù không có bằng chứng | Lỗi về tải, topology hoặc dependency chỉ xuất hiện sau phát hành | Dùng ma trận môi trường và ghi rõ khác biệt |
| Chỉ test với dataset rất nhỏ | Bỏ sót vấn đề truy vấn, index và dung lượng | Tạo dữ liệu tổng hợp/masked có phân bố đại diện |
| Sao chép dữ liệu production không kiểm soát | Rò rỉ thông tin và vi phạm chính sách | Mask/anonymize, giới hạn quyền và audit |
| Dùng mock cho toàn bộ dependency | Không phát hiện lỗi contract hoặc tích hợp thật | Bổ sung contract test và sandbox integration |
| Dùng chung credential giữa môi trường | Lỗi hoặc test có thể tác động production | Tách identity và secret theo môi trường |
| Cấu hình endpoint bằng tay | Trỏ nhầm sang service hoặc tài khoản khác | Quản lý cấu hình có version và xác minh target |
| Chỉ chạy một replica trong mọi test | Bỏ sót race condition, session và locking | Kiểm thử multi-replica và concurrency |
| Không mô phỏng quota và rate limit | Production bị throttling hoặc từ chối request | Kiểm thử quota, backoff và retry |
| Không kiểm tra dependency version | Lỗi tương thích sau khi phát hành | Pin version và chạy compatibility test |
| Môi trường test dùng chung dữ liệu mutable | Test không ổn định, kết quả khó tái lập | Dataset riêng, fixture versioned và cleanup |
| Thay đổi production không được reconcile | Drift tích lũy, lần triển khai sau ghi đè thay đổi khẩn cấp | Audit, review và cập nhật nguồn sự thật |

## 10. Checklist quản lý khác biệt môi trường

### Quy mô và hạ tầng

- [ ] Đã xác định compute, replica, storage, network và traffic mục tiêu.
- [ ] Đã đánh giá khác biệt topology giữa staging và production.
- [ ] Đã kiểm tra resource request/limit, quota và connection limit.
- [ ] Đã có bài kiểm tra tải, concurrency hoặc soak test phù hợp với rủi ro.
- [ ] Đã kiểm tra autoscaling và hành vi khi thiếu tài nguyên.

### Dữ liệu

- [ ] Đã phân loại dữ liệu theo độ nhạy và mục đích sử dụng.
- [ ] Development/test dùng synthetic, seed, masked hoặc dữ liệu được phê duyệt.
- [ ] Quy trình masking/anonymization đã được kiểm tra khả năng tái nhận diện.
- [ ] Dataset có revision, schema version, seed và quy tắc reset.
- [ ] Đã kiểm tra kích thước, phân bố và độ mới của dữ liệu.
- [ ] Quyền truy cập, retention và xóa dữ liệu được xác định.
- [ ] Migration và backup được đánh giá trước thay đổi production.

### Dịch vụ phụ thuộc

- [ ] Endpoint, version và contract của từng dependency đã được ghi.
- [ ] Mock, fake, sandbox và dependency thật được dùng đúng mục đích.
- [ ] Đã kiểm tra timeout, retry, quota, authentication và rate limit.
- [ ] Có test cho lỗi mạng, dependency chậm và dependency không sẵn sàng.
- [ ] Test không tạo giao dịch hoặc gửi thông điệp ra ngoài ngoài phạm vi cho phép.
- [ ] Credential và service identity được tách biệt theo môi trường.

### Cấu hình và phát hành

- [ ] Artifact digest được giữ nguyên qua các môi trường.
- [ ] Config revision và secret reference được lưu trong release record.
- [ ] Environment ID, account, cluster, region và namespace được xác minh.
- [ ] Configuration drift được phát hiện và xử lý có audit.
- [ ] Preflight có kết quả và người chịu trách nhiệm.
- [ ] Health gate, metric gate và kế hoạch phục hồi phù hợp với môi trường đích.

## 11. Đo lường mức độ tương đồng và chất lượng môi trường

Có thể đánh giá môi trường bằng các chỉ số:

- **Configuration drift count:** số khác biệt ngoài dự kiến giữa cấu hình khai báo và cấu hình thực tế.
- **Dependency version parity:** tỷ lệ dependency quan trọng có cùng version hoặc contract tương thích.
- **Test data coverage:** mức bao phủ các trạng thái, phân bố và trường hợp biên cần kiểm tra.
- **Environment readiness pass rate:** tỷ lệ preflight đạt trước khi triển khai.
- **Performance representativeness:** mức tải và kích thước dữ liệu của bài test so với mục tiêu production.
- **Integration coverage:** tỷ lệ dependency quan trọng được kiểm tra bằng contract hoặc sandbox integration.
- **Production escape rate:** tỷ lệ lỗi chỉ được phát hiện sau khi phát hành.

Các chỉ số cần được đọc cùng bối cảnh. Dependency version khác nhau chưa chắc là lỗi nếu contract tương thích và khác biệt được kiểm soát. Dataset nhỏ hơn production có thể chấp nhận với unit test, nhưng không phù hợp để kết luận hiệu năng. Mục tiêu là hiểu rõ mức tin cậy của từng môi trường đối với từng loại kiểm thử.

## 12. Kết luận

Môi trường đích có thể khác nhau về compute, topology, lưu lượng, dữ liệu và dịch vụ phụ thuộc. Những khác biệt này cần được ghi nhận và đánh giá theo rủi ro. Parity quan trọng nhất nằm ở các thuộc tính có thể làm thay đổi hành vi ứng dụng hoặc kết quả phát hành; những khác biệt còn lại cần có kiểm thử bù đắp và giới hạn rõ ràng.

Một quy trình triển khai tốt xác minh đúng target, capacity, cấu hình, dữ liệu, dependency và khả năng quan sát trước khi phát hành. Cùng artifact digest được promote qua các môi trường giúp kiểm soát nội dung phần mềm, còn ma trận môi trường, dữ liệu kiểm thử đại diện, contract test và preflight giúp kiểm soát phần còn lại. Nhờ đó, kết quả ở staging có cơ sở đáng tin cậy hơn khi dự đoán hành vi production, và đội ngũ có thể phát hiện sớm những khác biệt có nguy cơ gây sự cố.
