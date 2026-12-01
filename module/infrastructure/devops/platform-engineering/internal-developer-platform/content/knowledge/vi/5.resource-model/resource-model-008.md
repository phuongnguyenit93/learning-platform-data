# Quản lý tài nguyên dùng chung và ranh giới quyền sở hữu

Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, yêu cầu năng lực hạ tầng và triển khai theo những lộ trình được tổ chức hỗ trợ. Đằng sau trải nghiệm tự phục vụ đó là một mô hình tài nguyên xác định ai sở hữu từng tài nguyên, ai được sử dụng, ai chịu chi phí, ai vận hành và điều gì xảy ra khi tài nguyên không còn cần thiết.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, nhiều năng lực có thể được dùng chung: cụm Kubernetes, mạng, registry image, hệ thống quan sát, cơ sở dữ liệu, hàng đợi, runner CI, secrets manager hoặc nền tảng triển khai. Dùng chung giúp tăng hiệu quả sử dụng và giảm công việc lặp lại, nhưng cũng làm tăng yêu cầu về cách ly, quyền truy cập, giới hạn tiêu thụ và trách nhiệm khi có sự cố. Nếu ranh giới quyền sở hữu không rõ, một nhóm có thể vô tình ảnh hưởng đến nhóm khác, tài nguyên không có người chịu trách nhiệm hoặc chi phí không được phân bổ đúng.

Bài học này trình bày cách xây dựng mô hình tài nguyên cho IDP, phân biệt tài nguyên dùng chung với tài nguyên dành riêng, xác định ranh giới sở hữu và thiết kế quy trình cấp phát, vận hành, thu hồi có thể kiểm soát.

## 1. Tài nguyên trong Internal Developer Platform

Tài nguyên (resource) là năng lực hoặc đối tượng kỹ thuật mà một dịch vụ cần để phát triển, triển khai và vận hành. Tài nguyên có thể là hạ tầng vật lý, tài nguyên cloud, dịch vụ được quản lý, cấu hình logic hoặc năng lực nền tảng.

Một số nhóm tài nguyên thường gặp:

| Nhóm | Ví dụ | Nhu cầu quản lý chính |
|---|---|---|
| Tính toán | VM, container, pod, node pool, serverless function | CPU, bộ nhớ, autoscaling, quota và cách ly workload |
| Lưu trữ | Block volume, object storage, file share, backup | Dung lượng, độ bền, mã hóa, lưu giữ và khôi phục |
| Dữ liệu | Database, cache, data warehouse | Quyền truy cập, phân loại dữ liệu, sao lưu, hiệu năng và vòng đời |
| Mạng | VPC, subnet, load balancer, DNS, firewall rule | Phân đoạn mạng, luồng truy cập, địa chỉ và giới hạn kết nối |
| Tích hợp | Queue, topic, event bus, API gateway | Quyền publish/subscribe, quota, schema và xử lý lỗi |
| Chuỗi cung ứng phần mềm | Repository, artifact registry, CI runner, signing service | Quyền ghi/đọc, tính toàn vẹn artifact, quota và audit |
| Quan sát | Log pipeline, metric workspace, tracing backend, alert channel | Phân vùng dữ liệu, retention, chi phí ingest và quyền xem |
| Bảo mật | Secret, certificate, key, identity, policy | Phạm vi truy cập, luân chuyển, thu hồi và bằng chứng kiểm soát |
| Môi trường | Development, test, staging, production | Cách ly, dữ liệu, quyền triển khai và chính sách khác nhau |

Không phải mọi tài nguyên đều được cấp theo cùng cách. Một database có thể là một instance riêng cho từng dịch vụ, một database dùng chung với schema tách biệt, hoặc một dịch vụ database multi-tenant. Một cụm Kubernetes có thể được nhiều nhóm dùng chung nhưng mỗi nhóm chỉ có quyền trong namespace của mình. Mô hình cần mô tả cả tài nguyên vật lý lẫn các đơn vị logic mà người dùng thực sự yêu cầu.

## 2. Các khái niệm cần tách biệt

Khi thiết kế mô hình tài nguyên, cần phân biệt một số vai trò thường bị gộp làm một:

- **Chủ sở hữu (owner):** cá nhân hoặc nhóm chịu trách nhiệm về mục đích sử dụng, quyết định thay đổi và vòng đời tài nguyên.
- **Người sử dụng (consumer):** dịch vụ, nhóm hoặc workload được phép dùng tài nguyên.
- **Người vận hành (operator):** nhóm duy trì nền tảng, cập nhật, giám sát, khôi phục và xử lý sự cố ở lớp hạ tầng hoặc dịch vụ dùng chung.
- **Người cấp phát (provisioner):** hệ thống hoặc vai trò thực hiện tạo, cấu hình và thu hồi tài nguyên theo yêu cầu đã được xác thực.
- **Người chịu chi phí (cost owner):** nhóm hoặc đơn vị mà chi phí sử dụng được ghi nhận hoặc phân bổ.

Một nhóm có thể giữ nhiều vai trò, nhưng không nên giả định chúng luôn trùng nhau. Đội nền tảng có thể sở hữu và vận hành một cụm Kubernetes; nhóm sản phẩm sở hữu workload chạy trên cụm; tài chính phân bổ chi phí theo nhãn của nhóm sản phẩm. Trong mô hình này, nhóm sản phẩm chịu trách nhiệm về mức tiêu thụ của workload, còn đội nền tảng chịu trách nhiệm về sức khỏe của cụm.

### 2.1. Ranh giới quyền sở hữu

Ranh giới quyền sở hữu (ownership boundary) xác định nơi trách nhiệm và quyền kiểm soát của một bên bắt đầu và kết thúc. Ranh giới có thể được xác định theo:

- **Tổ chức hoặc đơn vị:** toàn công ty, khối, phòng ban hoặc nhóm.
- **Sản phẩm hoặc dịch vụ:** một service ID, application hoặc workload.
- **Môi trường:** development, staging, production hoặc vùng triển khai.
- **Tài nguyên logic:** namespace, database schema, bucket prefix, queue hoặc tenant.
- **Lớp nền tảng:** hạ tầng vật lý, control plane, cluster, shared service hoặc workload.

Ranh giới cần đủ rõ để trả lời: ai có quyền tạo, ai được thay đổi cấu hình, ai xem được dữ liệu, ai nhận cảnh báo, ai xử lý sự cố và ai có quyền thu hồi tài nguyên.

### 2.2. Quyền sở hữu không đồng nghĩa quyền truy cập

Chủ sở hữu tài nguyên không nhất thiết cần quyền quản trị mọi lớp hạ tầng. Ngược lại, người vận hành nền tảng có quyền quản trị hạ tầng không đồng nghĩa được phép đọc dữ liệu nghiệp vụ của mọi workload. Cần tách quyền theo nhiệm vụ và lớp tài nguyên.

Ví dụ, nhóm nền tảng có thể nâng cấp node pool và kiểm tra trạng thái cụm nhưng không được truy cập nội dung dữ liệu hóa đơn trong database của một dịch vụ. Nhóm sở hữu dịch vụ có thể quản lý schema, tài khoản ứng dụng và cấu hình kết nối được cấp, nhưng không được thay đổi firewall dùng chung của toàn cụm.

## 3. Phân loại tài nguyên dùng chung và tài nguyên dành riêng

### 3.1. Tài nguyên dùng chung

Tài nguyên dùng chung (shared resource) phục vụ nhiều nhóm hoặc nhiều dịch vụ trên cùng một nền tảng vật lý hay dịch vụ quản lý. Các consumer chia sẻ một phần năng lực, chi phí hoặc miền vận hành.

Ví dụ:

- Một cluster Kubernetes chạy workload của nhiều nhóm trong các namespace khác nhau.
- Một artifact registry lưu image của nhiều dịch vụ với repository và quyền riêng.
- Một nền tảng observability tiếp nhận log, metric và trace từ nhiều workload.
- Một message broker phục vụ nhiều tenant với topic, queue hoặc virtual host riêng.
- Một cụm database cung cấp nhiều database hoặc schema cho các dịch vụ khác nhau.

Lợi ích chính là tận dụng năng lực, giảm số lượng hệ thống cần vận hành, chuẩn hóa cấu hình và giúp nhóm mới tiếp cận dịch vụ nhanh hơn. Đổi lại, nền tảng phải kiểm soát tranh chấp tài nguyên, ảnh hưởng chéo, quyền truy cập, giới hạn tiêu thụ và phạm vi sự cố.

### 3.2. Tài nguyên dành riêng

Tài nguyên dành riêng (dedicated resource) được phân bổ cho một nhóm, dịch vụ hoặc workload cụ thể. Nó có thể là hạ tầng vật lý riêng, instance riêng hoặc một phân vùng logic được bảo đảm không dùng chung theo mức cam kết.

Ví dụ:

- Một database instance riêng cho workload có yêu cầu cách ly cao.
- Một node pool riêng cho workload cần cấu hình phần cứng hoặc lịch bảo trì đặc thù.
- Một account cloud riêng cho môi trường production có yêu cầu quản trị độc lập.
- Một runner chuyên dụng cho tác vụ build cần phần cứng đặc biệt.

Tài nguyên dành riêng giúp kiểm soát hiệu năng, thay đổi và phạm vi ảnh hưởng tốt hơn trong một số trường hợp. Tuy nhiên, nó có thể làm tăng chi phí, công việc vận hành và nguy cơ sử dụng năng lực thấp. Dedicated không tự động đồng nghĩa với an toàn; vẫn cần phân quyền, giám sát, backup, vá lỗi và quy trình thu hồi.

### 3.3. So sánh

| Tiêu chí | Dùng chung | Dành riêng |
|---|---|---|
| Hiệu quả sử dụng | Có thể cao nhờ chia sẻ tải | Có thể thấp nếu tải không đều |
| Chi phí | Chia sẻ chi phí nền tảng, cần phân bổ hợp lý | Thường gắn với một nhóm hoặc dịch vụ cụ thể |
| Cách ly | Cần cơ chế phân vùng và giới hạn mạnh | Có thể có ranh giới hạ tầng rõ hơn, tùy cách triển khai |
| Ảnh hưởng chéo | Có nguy cơ noisy neighbor hoặc lỗi lan truyền | Thường giảm ảnh hưởng từ consumer khác |
| Vận hành | Chuẩn hóa và tập trung | Có thể phát sinh nhiều cấu hình và instance riêng |
| Tùy chỉnh | Giới hạn bởi nhu cầu chung | Linh hoạt hơn trong phạm vi được phép |
| Khả năng mở rộng | Dựa vào capacity chung và quota | Cần kế hoạch năng lực cho từng đơn vị |

Quyết định nên dựa trên yêu cầu cách ly, mức độ quan trọng, đặc điểm tải, độ nhạy dữ liệu, chi phí và khả năng vận hành. Không nên mặc định mọi dịch vụ đều cần tài nguyên riêng hoặc mọi workload đều phù hợp với mô hình dùng chung.

## 4. Mô hình nhiều tầng: nền tảng, nhóm, dịch vụ và môi trường

Một mô hình sở hữu dễ hiểu thường có nhiều tầng. Tầng cao hơn quản lý năng lực và chính sách chung; tầng thấp hơn quản lý mục đích sử dụng và cấu hình của workload.

| Tầng | Ví dụ thực thể | Trách nhiệm điển hình |
|---|---|---|
| Tổ chức | Organization, business unit | Chính sách chung, ngân sách, phân loại dữ liệu và ranh giới quản trị |
| Nền tảng | Cloud account, cluster, network, shared database service | Năng lực dùng chung, bảo mật nền tảng, độ sẵn sàng và capacity |
| Nhóm | Team, namespace group, cost center | Người chịu trách nhiệm, quota nhóm, quyền thành viên và phân bổ chi phí |
| Dịch vụ | Service, application, workload | Mục đích sử dụng, cấu hình ứng dụng, mức tiêu thụ và vòng đời |
| Môi trường | Development, staging, production | Chính sách triển khai, dữ liệu, quyền và mức độ bảo vệ theo môi trường |
| Tài nguyên con | Database, queue, bucket, secret, deployment | Cấu hình, quan hệ phụ thuộc, quyền sử dụng và trạng thái vòng đời |

Không phải tổ chức nào cũng cần đủ các tầng hoặc dùng cùng tên. Điều quan trọng là xác định quan hệ cha-con và kế thừa chính sách. Một dịch vụ có thể thuộc một nhóm, có nhiều môi trường và tiêu thụ nhiều tài nguyên. Một tài nguyên dùng chung có thể phục vụ nhiều dịch vụ, vì vậy quan hệ không phải lúc nào cũng là cây đơn giản.

### 4.1. Quan hệ sở hữu và quan hệ sử dụng

Hãy mô hình hóa riêng:

- **Owns:** một chủ thể chịu trách nhiệm về vòng đời tài nguyên.
- **Uses:** một dịch vụ hoặc workload tiêu thụ tài nguyên.
- **Operates:** một nhóm vận hành lớp hạ tầng hoặc dịch vụ nền tảng.
- **Funds / charged to:** đơn vị chịu chi phí hoặc được phân bổ chi phí.
- **Depends on:** một dịch vụ cần tài nguyên hoặc dịch vụ khác để hoạt động.

Một tài nguyên có thể có một owner chính nhưng nhiều consumer. Một shared service có thể do đội nền tảng vận hành, được nhiều nhóm dùng và chi phí được phân bổ theo mức tiêu thụ. Nếu chỉ lưu một trường `owner`, catalog sẽ khó thể hiện đầy đủ các quan hệ này.

## 5. Thiết kế tài nguyên dùng chung an toàn

Dùng chung không có nghĩa là mọi consumer nhìn thấy hoặc thay đổi cùng một không gian. Nền tảng cần định nghĩa ranh giới logic và các kiểm soát tại nhiều lớp.

### 5.1. Phân vùng (tenancy)

Tenancy mô tả cách nhiều nhóm hoặc workload cùng sử dụng một nền tảng. Có thể phân vùng bằng account, project, namespace, schema, database, bucket, topic, virtual host hoặc một định danh tenant riêng.

Ví dụ, trong Kubernetes, namespace giúp tổ chức tài nguyên và áp dụng một số quyền, quota, network policy. Tuy nhiên, namespace không phải ranh giới cách ly tuyệt đối cho mọi mối đe dọa. Cần xem xét thêm quyền RBAC, network policy, admission policy, giới hạn tài nguyên, cấu hình node và mức độ tin cậy giữa các workload.

Với database dùng chung, có thể phân tách bằng database riêng, schema riêng hoặc row-level security. Mỗi lựa chọn có mức cách ly, độ phức tạp vận hành và nguy cơ cấu hình sai khác nhau. Với dữ liệu nhạy cảm hoặc yêu cầu cách ly cao, một instance riêng hoặc account riêng có thể phù hợp hơn.

### 5.2. Cách ly tài nguyên và noisy neighbor

Noisy neighbor xảy ra khi một consumer sử dụng quá nhiều năng lực dùng chung và làm giảm chất lượng dịch vụ của consumer khác. Các biện pháp giảm thiểu gồm:

- CPU và memory requests/limits hoặc quota tương đương.
- Giới hạn số kết nối, throughput, queue depth, storage và tốc độ API.
- Priority và scheduling policy có quy tắc rõ.
- Capacity planning, autoscaling và cảnh báo ngưỡng.
- Phân loại workload và tách node pool hoặc instance khi cần.
- Theo dõi mức sử dụng theo tenant, nhóm và dịch vụ.

Giới hạn cần phù hợp với đặc tính tài nguyên. CPU có thể được chia sẻ theo thời gian; bộ nhớ vượt giới hạn có thể làm workload bị dừng; storage cần quota dung lượng và IOPS; message broker cần kiểm soát tốc độ publish và consumer lag. Một con số quota chung cho mọi loại tài nguyên thường không đủ.

### 5.3. Ranh giới mạng

Mạng dùng chung cần xác định luồng nào được phép đi qua, từ đâu tới đâu và vì mục đích gì. Network policy, security group, firewall, subnet, private endpoint và API gateway có thể giúp thực thi các ranh giới đó.

Không nên mặc định các workload cùng một cluster được phép kết nối với nhau. Hãy dùng nguyên tắc từ chối mặc định khi phù hợp, mở đúng luồng cần thiết và ghi nhận chủ sở hữu của rule. Quy trình thu hồi cần loại bỏ các rule không còn được sử dụng để tránh tích lũy quyền truy cập.

### 5.4. Ranh giới dữ liệu và secret

Log, metric, trace, backup và dữ liệu ứng dụng có thể chứa thông tin nhạy cảm. Nền tảng cần xác định quyền đọc, thời hạn lưu giữ, phân vùng tenant và cách xử lý khi dữ liệu được xuất hoặc xóa. Secret cần được cấp theo danh tính workload hoặc service account, có phạm vi hẹp, được luân chuyển và thu hồi khi không còn cần.

Một nhóm có quyền triển khai workload không nên mặc nhiên có quyền đọc secret của mọi workload khác. Tương tự, quyền truy cập dashboard tổng hợp không có nghĩa người dùng được xem mọi log hoặc payload thuộc tenant khác.

## 6. Mô hình quyền sở hữu và trách nhiệm

Ranh giới sở hữu cần được phản ánh trong metadata, quyền và quy trình. Một bảng RACI có thể giúp xác định ai chịu trách nhiệm thực hiện (Responsible), ai chịu trách nhiệm cuối cùng (Accountable), ai cần được tham vấn (Consulted) và ai cần được thông báo (Informed).

Ví dụ cho một cluster Kubernetes dùng chung:

| Hoạt động | Đội nền tảng | Nhóm sản phẩm | Đội bảo mật |
|---|---|---|---|
| Cập nhật control plane và node | A/R | I | C |
| Tạo workload trong namespace | C | A/R | I hoặc C theo chính sách |
| Quản lý cấu hình ứng dụng | I hoặc C | A/R | C khi liên quan kiểm soát |
| Thiết lập ranh giới mạng dùng chung | A/R | C | C hoặc A theo mô hình quản trị |
| Xử lý lỗi ứng dụng | C | A/R | I nếu có sự cố bảo mật |
| Xử lý lỗi của cluster | A/R | C | I hoặc C |
| Phân bổ quota và capacity | A/R | C | C |

Ký hiệu A/R cần được điều chỉnh theo cấu trúc tổ chức; mỗi hoạt động nên có một bên Accountable rõ ràng. Bảng này là ví dụ để thảo luận, không phải quy tắc cố định cho mọi công ty.

### 6.1. Trách nhiệm của đội nền tảng

Đội nền tảng thường chịu trách nhiệm về control plane, độ sẵn sàng của dịch vụ dùng chung, bảo mật hạ tầng, cập nhật, backup của lớp nền tảng, quota cấp cao, quan sát và công cụ tự phục vụ. Đội này cần công bố khả năng, giới hạn, SLO, cửa sổ bảo trì và cách yêu cầu hỗ trợ.

### 6.2. Trách nhiệm của nhóm sở hữu dịch vụ

Nhóm sản phẩm chịu trách nhiệm về workload, cấu hình ứng dụng, mức tiêu thụ tài nguyên, dữ liệu nghiệp vụ, quyền của ứng dụng, mục tiêu vận hành và việc dọn dẹp khi dịch vụ kết thúc. Nhóm cũng cần khai báo owner và liên hệ để nền tảng biết ai xử lý khi phát sinh vấn đề.

### 6.3. Trách nhiệm chung

Một số hoạt động cần phối hợp: capacity planning, phân tích chi phí, đánh giá rủi ro, thay đổi kiến trúc, xử lý sự cố ảnh hưởng nhiều tenant và ngừng dịch vụ có phụ thuộc chung. Cần có quy trình xác định đầu mối, mức độ ưu tiên và cách truyền thông.

## 7. Quy trình tự phục vụ để yêu cầu tài nguyên

Self-service API hoặc portal nên cho phép người dùng yêu cầu tài nguyên thông qua một hợp đồng rõ ràng. Người dùng khai báo mục đích và các thuộc tính cần thiết; nền tảng xác thực quyền, kiểm tra chính sách, cấp phát và đăng ký tài nguyên vào catalog.

Một quy trình điển hình:

```mermaid
flowchart TD
    A[Chọn loại tài nguyên] --> B[Khai báo dịch vụ, môi trường và nhu cầu]
    B --> C[Xác thực danh tính và quyền]
    C --> D[Kiểm tra policy, quota và ngân sách]
    D -->|Không đạt| E[Trả lý do và hướng xử lý]
    D -->|Đạt| F[Provisioning]
    F --> G[Thiết lập quyền và cấu hình]
    G --> H[Đăng ký metadata và quan hệ]
    H --> I[Trả trạng thái và hướng dẫn sử dụng]
```

### 7.1. Hợp đồng yêu cầu tài nguyên

Một yêu cầu nên có tối thiểu:

- `resource_type`: loại tài nguyên, ví dụ database, queue hoặc bucket.
- `service_id`: dịch vụ sử dụng tài nguyên.
- `environment`: môi trường đích.
- `owner_team`: nhóm chịu trách nhiệm.
- `purpose`: mục đích sử dụng hoặc loại workload.
- `size` hoặc `capacity`: nhu cầu năng lực ban đầu.
- `data_classification`: phân loại dữ liệu nếu liên quan.
- `retention` và `backup`: yêu cầu lưu giữ và khôi phục.
- `network_access`: luồng truy cập cần thiết.
- `cost_center` hoặc thông tin phân bổ chi phí nếu áp dụng.

Không nên yêu cầu người dùng nhập thủ công thông tin mà nền tảng có thể xác định an toàn từ danh tính hoặc catalog. Tuy nhiên, không được tự suy đoán các thuộc tính quan trọng như phân loại dữ liệu, chủ sở hữu hay mức độ quan trọng nếu chưa có nguồn đáng tin cậy.

### 7.2. Xác thực và policy checks

Trước khi cấp phát, nền tảng cần xác minh người yêu cầu có quyền thao tác trên dịch vụ và nhóm tương ứng. Sau đó kiểm tra quota, loại tài nguyên được phép, vùng triển khai, phân loại dữ liệu, yêu cầu backup, mạng và giới hạn chi phí.

Kiểm tra phải được thực hiện ở phía dịch vụ, kể cả khi portal đã kiểm tra biểu mẫu. API có thể được gọi trực tiếp từ CLI hoặc pipeline. Nếu yêu cầu không hợp lệ, phản hồi cần chỉ ra điều kiện không đạt và cách khắc phục.

### 7.3. Trạng thái và thao tác lặp an toàn

Provisioning có thể mất thời gian hoặc chỉ hoàn tất một phần. API nên trả mã yêu cầu và các trạng thái có ý nghĩa, chẳng hạn `accepted`, `validating`, `provisioning`, `ready`, `failed`, `deleting` và `deleted`. Người dùng cần biết tài nguyên đã được tạo hay chưa và thao tác nào còn thiếu.

Nếu người dùng gửi lại yêu cầu do timeout, nền tảng cần hỗ trợ idempotency key hoặc cơ chế tương đương để tránh tạo nhiều tài nguyên trùng. Các bước cấp phát nên lưu trạng thái trung gian, có retry có giới hạn và quy trình xử lý khi một thành phần thành công nhưng thành phần khác thất bại.

## 8. Quota, capacity và phân bổ chi phí

Quota và capacity có liên quan nhưng là hai khái niệm khác nhau:

- **Capacity** là năng lực thực tế của nền tảng hoặc một vùng tài nguyên có thể cung cấp.
- **Quota** là giới hạn sử dụng được phân bổ cho một chủ thể, nhóm hoặc dịch vụ.

Một cluster có thể còn capacity nhưng một nhóm đã hết quota. Ngược lại, một nhóm còn quota nhưng cluster không còn capacity để cấp thêm. Giao diện cần giải thích đúng nguyên nhân thay vì chỉ trả lỗi “insufficient resources”.

### 8.1. Thiết kế quota

Quota có thể áp dụng theo tổ chức, nhóm, dịch vụ, môi trường hoặc loại tài nguyên. Ví dụ:

| Tài nguyên | Đơn vị quota có thể dùng | Ví dụ giới hạn |
|---|---|---|
| Compute | CPU core, GiB RAM, số pod hoặc số VM | Tổng request CPU và RAM của một nhóm |
| Storage | GiB, IOPS, số volume hoặc bucket | Dung lượng tối đa theo môi trường |
| Database | Số instance, storage, connection hoặc throughput | Số kết nối đồng thời hoặc dung lượng lưu trữ |
| Queue | Số queue/topic, throughput, retention | Số topic hoặc tốc độ publish tối đa |
| Observability | GB log/ngày, số series, trace ingest | Lượng dữ liệu ingest hoặc thời gian lưu |
| Network | IP, load balancer, endpoint hoặc băng thông | Số endpoint hoặc địa chỉ được cấp |

Quota cần có owner, đơn vị, phạm vi, thời gian hiệu lực và cách xin điều chỉnh. Nên cung cấp mức sử dụng hiện tại, giới hạn và phần còn lại để nhóm có thể lập kế hoạch.

### 8.2. Capacity planning

Đội nền tảng dự báo nhu cầu dựa trên lịch sử tiêu thụ, xu hướng tăng trưởng, kế hoạch sản phẩm, giới hạn của nhà cung cấp và headroom cần giữ cho sự cố hoặc đột biến tải. Với tài nguyên dùng chung, capacity planning cần tính cả mức sử dụng cao điểm và mức ảnh hưởng khi một tenant tăng tải.

Không nên cấp quota vượt xa capacity chỉ để làm đẹp trải nghiệm đăng ký. Quota là quyền tiêu thụ được cho phép; capacity là khả năng thực tế để đáp ứng quyền đó. Hai con số phải được quản lý cùng nhau.

### 8.3. Showback và chargeback

**Showback** cung cấp cho nhóm thông tin về chi phí mà họ đang tạo ra nhưng chưa nhất thiết chuyển khoản chi phí nội bộ. **Chargeback** phân bổ hoặc tính chi phí cho đơn vị sử dụng theo quy tắc tài chính của tổ chức.

Để phân bổ chi phí tài nguyên dùng chung, có thể sử dụng:

- Mức tiêu thụ đo được, chẳng hạn CPU-hours, GB-month, request hoặc dung lượng lưu.
- Định mức sử dụng hoặc tỷ lệ phân bổ đã được thống nhất.
- Phí nền tảng cố định kết hợp với phí theo mức tiêu thụ.
- Nhãn owner, service ID, môi trường và cost center.

Nếu không thể đo trực tiếp phần tiêu thụ của từng tenant, cần công bố phương pháp phân bổ ước tính và giới hạn của nó. Không nên tạo cảm giác chính xác tuyệt đối khi chi phí được phân bổ bằng tỷ lệ hoặc định mức.

## 9. Vòng đời tài nguyên

Tài nguyên cần được quản lý từ lúc yêu cầu đến khi thu hồi. Vòng đời rõ giúp tránh tài nguyên mồ côi, quyền tồn tại lâu hơn nhu cầu và chi phí không có chủ sở hữu.

| Trạng thái | Ý nghĩa | Việc cần thực hiện |
|---|---|---|
| Requested | Người dùng gửi yêu cầu | Ghi owner, service, mục đích và cấu hình mong muốn |
| Validating | Đang xác thực quyền và chính sách | Kiểm tra dữ liệu, quota, ngân sách và điều kiện |
| Provisioning | Đang cấp phát | Theo dõi tiến trình và các bước đã hoàn tất |
| Ready | Có thể sử dụng | Cấp thông tin kết nối qua kênh an toàn, đăng ký catalog |
| Updating | Đang thay đổi cấu hình hoặc dung lượng | Kiểm tra tác động và lưu lịch sử thay đổi |
| Decommissioning | Đang ngừng sử dụng | Kiểm tra phụ thuộc, thông báo, backup và thu hồi quyền |
| Deleted / Archived | Đã thu hồi hoặc lưu trữ | Cập nhật inventory, chi phí và dấu vết kiểm toán |

Không phải mọi tài nguyên đều có cùng vòng đời. Một secret có thể cần luân chuyển định kỳ; một database cần backup và retention; một namespace có thể được tạo và xóa theo môi trường; một cluster dùng chung có vòng đời dài hơn nhiều workload trên đó.

### 9.1. Gắn owner và thời hạn

Mỗi tài nguyên nên có định danh, owner, service liên quan, môi trường, ngày tạo và trạng thái. Với tài nguyên tạm thời hoặc thử nghiệm, có thể thêm `expires_at`, lease hoặc TTL. Trước khi hết hạn, nền tảng gửi thông báo để chủ sở hữu gia hạn hoặc xác nhận thu hồi.

TTL không nên được áp dụng mù quáng cho dữ liệu production hoặc tài nguyên có yêu cầu lưu giữ. Chính sách hết hạn cần phân biệt tài nguyên tạm thời, tài nguyên lâu dài và dữ liệu cần bảo tồn.

### 9.2. Tài nguyên mồ côi

Tài nguyên mồ côi (orphaned resource) là tài nguyên không còn owner hợp lệ, không còn liên kết với dịch vụ đang hoạt động hoặc không có người xác nhận trách nhiệm. Có thể phát hiện qua:

- Owner không tồn tại hoặc nhóm đã bị giải thể.
- Service catalog không còn bản ghi dịch vụ liên quan.
- Không có hoạt động trong thời gian dài theo ngưỡng phù hợp.
- Tài nguyên không còn được tham chiếu trong cấu hình hoặc inventory.
- Chi phí vẫn phát sinh sau khi dịch vụ được đánh dấu ngừng.

Không nên tự động xóa chỉ vì không có hoạt động. Một backup hoặc bucket lưu trữ có thể ít được truy cập nhưng vẫn cần thiết. Hãy tạo quy trình xác minh owner, phụ thuộc, retention và kế hoạch khôi phục trước khi thu hồi.

### 9.3. Ngừng và thu hồi

Quy trình decommission nên kiểm tra consumer, chuyển lưu lượng nếu cần, xử lý dữ liệu theo chính sách, thu hồi credential, gỡ rule mạng, dừng backup theo kế hoạch, xóa hoặc lưu trữ tài nguyên và cập nhật catalog. Với tài nguyên dùng chung, việc ngừng một tenant không được làm gián đoạn tenant khác.

## 10. Service catalog và inventory tài nguyên

Service catalog thường tập trung vào dịch vụ và chủ sở hữu; resource inventory theo dõi các tài nguyên được cấp và quan hệ của chúng. Hai mô hình nên liên kết bằng ID ổn định.

Một bản ghi tài nguyên có thể gồm:

```yaml
resource_id: db-invoice-staging
resource_type: managed-database
service_id: svc-invoice-api
owner_team: team-finance
operator_team: platform-data
environment: staging
sharing_mode: dedicated
region: region-a
created_at: 2026-12-01T09:00:00Z
expires_at: null
cost_center: finance-engineering
status: ready
```

Đây là ví dụ metadata minh họa. Trường `owner_team` xác định nhóm chịu trách nhiệm về việc sử dụng tài nguyên; `operator_team` xác định nhóm vận hành dịch vụ database; `sharing_mode` mô tả tài nguyên được dành riêng hay chia sẻ; `service_id` liên kết tài nguyên với dịch vụ. Với tài nguyên dùng chung, có thể cần thêm danh sách consumer hoặc quan hệ many-to-many thay vì một `service_id` duy nhất.

Catalog nên cung cấp câu trả lời cho các câu hỏi:

- Tài nguyên này là gì và đang ở trạng thái nào?
- Ai sở hữu mục đích sử dụng và ai vận hành lớp nền tảng?
- Dịch vụ hoặc nhóm nào đang sử dụng?
- Tài nguyên dùng chung hay dành riêng, có giới hạn gì?
- Chính sách truy cập, backup, retention và quota nào áp dụng?
- Chi phí được ghi nhận hoặc phân bổ cho ai?
- Khi có sự cố hoặc cần ngừng, liên hệ ai và theo quy trình nào?

Không nên hiển thị secret, credential hoặc thông tin cấu hình nhạy cảm trong catalog. Catalog có thể liên kết tới hệ thống quản lý tương ứng và kiểm tra quyền trước khi cung cấp chi tiết.

## 11. Ví dụ: nhiều dịch vụ dùng chung nền tảng nhưng giữ ranh giới riêng

Giả sử tổ chức có ba nhóm `team-finance`, `team-orders` và `team-notifications`. Các nhóm triển khai dịch vụ trên một nền tảng Kubernetes dùng chung. Họ cũng sử dụng chung artifact registry và observability backend. Mỗi dịch vụ có namespace, service account, quota và metadata riêng.

```mermaid
flowchart TB
    subgraph Platform[Đội nền tảng sở hữu và vận hành]
        K8S[Kubernetes cluster]
        REG[Artifact registry]
        OBS[Observability backend]
    end
    subgraph Finance[team-finance]
        NF[Namespace finance]
        IF[invoice-api]
    end
    subgraph Orders[team-orders]
        NO[Namespace orders]
        OA[orders-api]
    end
    subgraph Notify[team-notifications]
        NN[Namespace notifications]
        NS[notification-worker]
    end
    K8S --> NF
    K8S --> NO
    K8S --> NN
    NF --> IF
    NO --> OA
    NN --> NS
    REG -. images .-> IF
    REG -. images .-> OA
    REG -. images .-> NS
    IF --> OBS
    OA --> OBS
    NS --> OBS
```

Đội nền tảng chịu trách nhiệm cluster, registry và backend quan sát. Mỗi nhóm sở hữu workload, metadata, quota được phân bổ và quyền của ứng dụng. Họ có thể xem dashboard và log thuộc dịch vụ mình theo quyền được cấp. Các nhóm không được đọc secret hoặc thay đổi workload của nhau.

Nếu `team-orders` có một batch job sử dụng CPU quá mức, quota và giới hạn workload giúp giảm nguy cơ ảnh hưởng tới `team-finance`. Nếu sự cố nằm ở control plane hoặc node, đội nền tảng chịu trách nhiệm điều tra và truyền thông tới các nhóm bị ảnh hưởng. Nếu lỗi nằm trong mã `invoice-api`, nhóm tài chính chịu trách nhiệm khắc phục, có thể nhờ đội nền tảng hỗ trợ ở lớp cluster.

Nếu `notification-worker` ngừng hoạt động, nhóm thông báo xác nhận consumer, dừng lịch tác vụ, xử lý dữ liệu và thu hồi workload trong namespace của mình. Đội nền tảng vẫn duy trì cluster và các dịch vụ dùng chung cho hai nhóm còn lại.

Ví dụ này cho thấy dùng chung hạ tầng không làm mất quyền sở hữu của từng nhóm. Điều cần thiết là các ranh giới được thể hiện bằng định danh, quyền, quota, quan hệ catalog và quy trình vận hành.

## 12. Chọn mô hình dùng chung hay dành riêng

Có thể sử dụng một ma trận quyết định để đánh giá từng loại tài nguyên:

| Yếu tố | Nghiêng về dùng chung | Nghiêng về dành riêng |
|---|---|---|
| Độ nhạy dữ liệu | Dữ liệu có thể phân vùng và kiểm soát truy cập hiệu quả | Yêu cầu cách ly dữ liệu hoặc khóa mã hóa riêng biệt cao |
| Đặc điểm tải | Tải ổn định, có thể giới hạn và chia sẻ | Tải biến động mạnh hoặc cần hiệu năng được bảo đảm |
| Ảnh hưởng sự cố | Có thể giới hạn blast radius bằng tenancy và quota | Sự cố của tenant khác không được phép ảnh hưởng workload |
| Tùy chỉnh | Có cấu hình chung đáp ứng phần lớn nhu cầu | Cần cấu hình phần cứng, mạng hoặc vận hành riêng |
| Chi phí | Tối ưu tổng chi phí và có thể phân bổ công bằng | Ngân sách cho phép trả thêm để có cách ly hoặc cam kết riêng |
| Tuân thủ | Cơ chế chia sẻ được phê duyệt | Quy định yêu cầu account, vùng hoặc instance tách biệt |
| Khả năng vận hành | Đội nền tảng có thể quản lý tập trung | Có đội hoặc quy trình đủ năng lực vận hành riêng |

Một số trường hợp có thể dùng mô hình lai: control plane và một số dịch vụ nền tảng được chia sẻ, trong khi dữ liệu hoặc workload nhạy cảm chạy trên node pool, account hoặc instance riêng. Mô hình lai cần ghi rõ ranh giới nào được cách ly và ranh giới nào vẫn dùng chung.

## 13. Quản trị thay đổi và xử lý xung đột

Tài nguyên dùng chung tạo ra thay đổi có thể ảnh hưởng nhiều consumer. Ví dụ nâng cấp cluster, thay đổi phiên bản database, cập nhật CA certificate, thay đổi network policy hoặc giới hạn quota. Đội vận hành cần xác định phạm vi ảnh hưởng, thứ tự triển khai, cách kiểm thử và kế hoạch quay lui.

Quy trình thay đổi nên gồm:

1. Ghi rõ tài nguyên, owner, operator và các consumer bị ảnh hưởng.
2. Đánh giá tác động, rủi ro và yêu cầu tương thích.
3. Thông báo trước theo mức độ ảnh hưởng và thời gian cần thiết.
4. Thử nghiệm trên môi trường hoặc tenant đại diện.
5. Triển khai theo từng giai đoạn, theo dõi chỉ số và trạng thái.
6. Có phương án rollback hoặc khôi phục nếu kết quả không đạt.
7. Cập nhật catalog, tài liệu và lịch sử thay đổi.

Khi hai nhóm tranh chấp tài nguyên hoặc một nhóm vượt quota, cần có cơ chế ưu tiên và phân xử được công bố. Không nên để quyết định phụ thuộc vào việc nhóm nào gửi yêu cầu trước trong chat. Chính sách có thể dựa trên mức độ quan trọng dịch vụ, SLA, quota đã thống nhất và mức ưu tiên nghiệp vụ.

## 14. Đo lường hiệu quả mô hình tài nguyên

Đội nền tảng cần theo dõi hiệu quả sử dụng, độ tin cậy, chi phí và mức độ tự phục vụ. Các chỉ số có thể gồm:

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Utilization | Mức sử dụng CPU, RAM, storage, IOPS hoặc throughput | Tìm tài nguyên thiếu hoặc dư và cải thiện capacity |
| Quota consumption | Mức sử dụng so với quota được cấp | Phát hiện nhóm sắp chạm giới hạn hoặc quota không phù hợp |
| Noisy-neighbor incidents | Số sự cố ảnh hưởng chéo giữa các tenant | Đánh giá hiệu quả cách ly và giới hạn |
| Provisioning lead time | Thời gian từ yêu cầu hợp lệ đến tài nguyên sẵn sàng | Đo trải nghiệm tự phục vụ và điểm nghẽn cấp phát |
| Orphaned resource count | Số tài nguyên thiếu owner hoặc không còn liên kết | Giảm lãng phí và rủi ro quản trị |
| Unit cost | Chi phí trên đơn vị dịch vụ hoặc mức tiêu thụ | Hỗ trợ showback, chargeback và tối ưu |
| Policy violation rate | Tỷ lệ yêu cầu hoặc tài nguyên vi phạm chính sách | Tìm lỗi hợp đồng, cấu hình hoặc hướng dẫn |
| Resource deletion lead time | Thời gian từ khi yêu cầu ngừng hợp lệ đến khi thu hồi xong | Đánh giá vòng đời và giảm chi phí tồn dư |
| Shared-service availability | Độ sẵn sàng của năng lực dùng chung | Theo dõi chất lượng dịch vụ nền tảng |

Các chỉ số cần có định nghĩa, phạm vi và cách tính nhất quán. Ví dụ, utilization trung bình có thể che khuất những đợt quá tải ngắn; số tài nguyên mồ côi cần phân biệt tài nguyên không hoạt động với tài nguyên lưu trữ có chủ đích. Khi phân bổ chi phí, cần nêu rõ dữ liệu đo trực tiếp hay ước tính.

Không tối ưu utilization bằng cách loại bỏ toàn bộ headroom. Năng lực dự phòng giúp hấp thụ đột biến và duy trì dịch vụ khi có lỗi. Cần cân bằng hiệu quả chi phí với SLO, khả năng phục hồi và yêu cầu tăng trưởng.

## 15. Những sai lầm thường gặp

**Không có owner cho tài nguyên.** Khi tài nguyên được tạo tự động nhưng không gắn với dịch vụ và nhóm, không ai chịu trách nhiệm về mức tiêu thụ, cập nhật hoặc thu hồi. Hãy yêu cầu owner hợp lệ và lưu quan hệ trong inventory.

**Nhầm owner với operator.** Nhóm sử dụng tài nguyên không nhất thiết vận hành lớp hạ tầng; đội vận hành hạ tầng cũng không sở hữu dữ liệu nghiệp vụ. Hãy mô hình hóa hai vai trò riêng.

**Dùng chung nhưng không cách ly.** Một namespace hoặc tên tenant riêng không đủ nếu quyền, network, secret và quota vẫn mở rộng quá mức. Cần kiểm tra ranh giới ở từng lớp.

**Dùng dedicated cho mọi nhu cầu.** Tài nguyên riêng có thể làm tăng chi phí và gánh nặng vận hành mà không cải thiện đáng kể rủi ro. Hãy lựa chọn theo yêu cầu thực tế.

**Không có quota hoặc giới hạn tiêu thụ.** Một consumer có thể chiếm năng lực chung và làm giảm chất lượng dịch vụ. Hãy kết hợp quota, capacity planning, alert và cơ chế điều chỉnh.

**Phân bổ chi phí không minh bạch.** Nhóm không hiểu vì sao bị tính phí hoặc chi phí chung được chia thế nào. Hãy công bố đơn vị đo và phương pháp phân bổ.

**Tài nguyên tạm thời không có TTL.** Môi trường thử nghiệm và tài nguyên dùng cho một lần kiểm tra có thể tồn tại lâu hơn nhu cầu. Hãy gắn ngày hết hạn và thông báo trước khi thu hồi.

**Tự động xóa tài nguyên không hoạt động.** Tài nguyên ít được truy cập có thể vẫn giữ backup hoặc dữ liệu cần thiết. Hãy xác minh owner, phụ thuộc và retention trước khi xóa.

**Không liên kết resource inventory với service catalog.** Đội nền tảng không biết dịch vụ nào sử dụng tài nguyên, còn chủ sở hữu dịch vụ không nhìn thấy mức tiêu thụ. Hãy liên kết bằng ID ổn định và đồng bộ trạng thái.

## 16. Danh sách kiểm tra thiết kế

- [ ] Mỗi loại tài nguyên có owner, operator và consumer được xác định.
- [ ] Ranh giới tổ chức, nhóm, dịch vụ, môi trường và tài nguyên con được mô tả.
- [ ] Quan hệ sở hữu, sử dụng, vận hành, phụ thuộc và phân bổ chi phí được phân biệt.
- [ ] Đã quyết định tài nguyên nào dùng chung, dành riêng hoặc theo mô hình lai.
- [ ] Tài nguyên dùng chung có tenancy, cách ly, quota và kiểm soát noisy neighbor.
- [ ] Quyền truy cập được giới hạn theo vai trò và nhiệm vụ.
- [ ] Hợp đồng self-service xác định service, owner, môi trường, mục đích và nhu cầu năng lực.
- [ ] Policy, quota và ngân sách được kiểm tra ở phía dịch vụ trước khi cấp phát.
- [ ] Provisioning có trạng thái, retry và xử lý lặp an toàn.
- [ ] Catalog hoặc inventory lưu định danh, quan hệ, trạng thái và metadata cần thiết.
- [ ] Tài nguyên có vòng đời, thời hạn, retention và quy trình thu hồi.
- [ ] Có cơ chế phát hiện và xác minh tài nguyên mồ côi.
- [ ] Chi phí dùng chung có phương pháp showback hoặc chargeback minh bạch.
- [ ] Có quy trình thay đổi và xử lý sự cố ảnh hưởng nhiều consumer.
- [ ] Có chỉ số về utilization, provisioning, chi phí, cách ly và thu hồi.

## 17. Bài tập áp dụng

Chọn một tài nguyên mà nhiều nhóm trong tổ chức đang sử dụng, chẳng hạn Kubernetes cluster, database platform hoặc observability backend. Xác định owner, operator, consumer, cost owner và các ranh giới tenant. Liệt kê các quyền được phép ở từng vai trò, quota cần có và cách phân bổ chi phí.

Sau đó mô tả hai luồng: một nhóm mới yêu cầu sử dụng tài nguyên và một nhóm ngừng dịch vụ. Với luồng đầu, chỉ ra cách xác thực, provisioning, cấp quyền và đăng ký catalog. Với luồng sau, xác định cách kiểm tra phụ thuộc, xử lý dữ liệu, thu hồi quyền và giải phóng capacity. Cuối cùng, chọn một chỉ số hiệu quả và một chỉ số bảo vệ để đánh giá mô hình.

## Kết luận

Quản lý tài nguyên dùng chung đòi hỏi IDP xác định rõ ai sở hữu mục đích sử dụng, ai vận hành nền tảng, ai được phép tiêu thụ và ai chịu chi phí. Ranh giới cần được thể hiện trong định danh, tenancy, quyền truy cập, quota, inventory và quy trình vòng đời. Khi lựa chọn dùng chung hay dành riêng dựa trên rủi ro, hiệu năng, chi phí và khả năng vận hành, nền tảng có thể tăng hiệu quả sử dụng mà vẫn giữ được trách nhiệm và khả năng cách ly giữa các nhóm dịch vụ.
