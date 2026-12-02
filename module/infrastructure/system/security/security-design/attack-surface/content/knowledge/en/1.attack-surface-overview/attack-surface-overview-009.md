# Attack surface của môi trường

Attack surface (bề mặt tấn công) của một môi trường là toàn bộ tài sản, giao diện, danh tính, luồng dữ liệu và quan hệ tin cậy mà một tác nhân có thể tiếp cận hoặc tác động để làm ảnh hưởng đến tính bảo mật của hệ thống. Khi xem xét cả môi trường, phạm vi này rộng hơn các cổng mạng đang mở: nó bao gồm ứng dụng và API, tài nguyên cloud, tài khoản người dùng và workload, mạng nội bộ, kho dữ liệu, công cụ quản trị, pipeline CI/CD, mã nguồn, gói phần mềm và các dịch vụ bên thứ ba.

Mục tiêu của việc quản lý attack surface là biết **đang có gì, có thể đi vào từ đâu, dữ liệu đi qua những đâu, ranh giới tin cậy nằm ở đâu và một điểm yếu có thể dẫn đến hậu quả nào**. Từ đó, nhóm bảo mật có thể ưu tiên loại bỏ phơi lộ không cần thiết, giới hạn quyền, gia cố cấu hình, kiểm thử trong phạm vi được phép và phát hiện kịp thời những thay đổi làm tăng rủi ro.

## 1. Nhìn attack surface như một thuộc tính của toàn môi trường

Một môi trường thường có nhiều lớp liên kết với nhau:

| Lớp | Thành phần cần xem xét | Ví dụ về bề mặt tấn công |
|---|---|---|
| Ứng dụng và API | Web, mobile backend, API gateway, webhook, dịch vụ nội bộ | Trang đăng nhập, endpoint quản trị, API thiếu kiểm soát quyền, webhook nhận dữ liệu bên ngoài |
| Cloud và nền tảng | Account/subscription/project, máy ảo, container, Kubernetes, serverless, storage, cơ sở dữ liệu | Bucket công khai, cổng quản trị, metadata service, control plane, workload có quyền quá rộng |
| Danh tính và quyền | Người dùng, nhóm, tài khoản đặc quyền, service account, workload identity, khóa và token | Tài khoản không dùng MFA, quyền liên tài khoản, token sống lâu, vai trò có thể giả lập |
| Mạng | DNS, IP, subnet, firewall, load balancer, VPN, peering, kết nối đối tác | Dịch vụ công khai ngoài dự kiến, đường quản trị từ xa, định tuyến nối các vùng tin cậy |
| Dữ liệu | Cơ sở dữ liệu, object storage, bản sao lưu, hàng đợi, data lake, log | Dữ liệu nhạy cảm truy cập sai đối tượng, bản sao lưu không được bảo vệ, log chứa bí mật |
| Phát triển và chuỗi cung ứng | Repository, package registry, dependency, build runner, artifact, deployment pipeline | Runner có quyền production, dependency bị thay thế, secret trong repo, quy trình phát hành thiếu kiểm soát |
| Vận hành và bên thứ ba | Công cụ hỗ trợ, SaaS, cổng nhà cung cấp, hệ thống giám sát, tích hợp | Tài khoản hỗ trợ có quyền rộng, webhook của đối tác, kết nối SaaS không còn người sở hữu |

Các lớp này không độc lập. Một API công khai có thể sử dụng workload identity để đọc storage; pipeline có thể triển khai image vào cụm production; tài khoản SaaS có thể liên kết với hệ thống đăng nhập tập trung. Vì vậy, một kiểm kê chỉ liệt kê máy chủ hoặc cổng mạng sẽ bỏ sót nhiều đường tiếp cận quan trọng.

Không nên đồng nhất số lượng endpoint với mức độ rủi ro. Một endpoint được công khai, xác thực tốt và chỉ có quyền đọc dữ liệu công khai có thể ít rủi ro hơn một giao diện quản trị nội bộ có quyền tạo credential hoặc thay đổi cấu hình production. Cần đánh giá khả năng tiếp cận, quyền mà điểm đó mang lại, dữ liệu liên quan và hậu quả nếu bị lạm dụng.

## 2. Kiểm kê tài sản trước khi đánh giá

Kiểm kê tài sản là nền tảng để xác định phạm vi attack surface. Danh sách tài sản nên bao gồm cả tài sản đã biết, tài sản được tạo tự động và tài sản do nhóm khác hoặc nhà cung cấp quản lý. Những tài sản thường bị bỏ quên gồm môi trường thử nghiệm, tên miền phụ cũ, địa chỉ IP tĩnh, snapshot, image, bucket, tài khoản dịch vụ, runner CI/CD, API phiên bản cũ và tích hợp SaaS.

Có thể đối chiếu nhiều nguồn để phát hiện sai lệch:

- Nền tảng cloud và công cụ quản lý hạ tầng: account, project, region, resource, security group, IAM policy, storage và dịch vụ đang chạy.
- DNS, chứng thư TLS, registrar và hệ thống quản lý tên miền: hostname, subdomain, chứng thư sắp hết hạn và tên miền không còn được sử dụng.
- API gateway, ingress, load balancer, WAF và cấu hình mạng: endpoint, listener, route, cổng và nguồn truy cập được phép.
- Nhà cung cấp danh tính: người dùng, nhóm, vai trò, ứng dụng SSO, service principal, khóa, token và quyền liên kết.
- Repository, CI/CD, package registry và SBOM: mã nguồn, dependency, build runner, artifact, quyền phát hành và secret được cấu hình.
- CMDB, hệ thống giám sát, EDR, ticket vận hành và danh sách nhà cung cấp: chủ sở hữu, mục đích, trạng thái và quan hệ phụ thuộc.

Không có một nguồn đơn lẻ nào luôn phản ánh đầy đủ môi trường. Hãy đối chiếu các nguồn, ghi nhận nguồn phát hiện và thời điểm quan sát để phân biệt tài sản đang hoạt động với bản ghi cũ. Khi không xác định được chủ sở hữu hoặc mục đích, hãy đánh dấu là chưa rõ và giao việc xác minh; không tự xem tài sản đó là vô hại.

Một bản ghi tài sản hữu ích nên có tối thiểu các trường sau:

| Trường | Ý nghĩa |
|---|---|
| Định danh và loại tài sản | Tên, ID duy nhất, loại dịch vụ hoặc tài nguyên |
| Chủ sở hữu và nhóm vận hành | Người chịu trách nhiệm xử lý thay đổi và cảnh báo |
| Môi trường và vị trí | Production, staging, development; account, project, region hoặc mạng |
| Mức phơi lộ | Public, private, chỉ qua VPN, chỉ từ workload hoặc chưa xác định |
| Giao diện và giao thức | Domain, IP, port, API route, giao thức quản trị hoặc trigger pipeline |
| Danh tính và quyền | Cơ chế xác thực, vai trò, quyền đọc/ghi/quản trị và quyền liên kết |
| Dữ liệu và mức phân loại | Loại dữ liệu được xử lý, lưu trữ hoặc truyền qua |
| Phụ thuộc | Dịch vụ, danh tính, hệ thống hoặc nhà cung cấp liên quan |
| Trạng thái và độ mới | Đang hoạt động, ngừng sử dụng, thời điểm quan sát gần nhất và nguồn dữ liệu |

Ví dụ một bản ghi có thể được biểu diễn như sau:

```yaml
asset_id: api-orders-prod
type: public_api
owner: commerce-platform
environment: production
exposure: internet
interfaces:
  - host: api.example.com
    route: /v1/orders
    protocol: HTTPS
authentication: OAuth2 access token
authorization: per-customer resource check
data_classification: confidential
dependencies:
  - orders-service
  - orders-db
  - workload-identity-orders
last_observed: 2026-11-28
inventory_source: api-gateway
```

Thông tin trong ví dụ chỉ minh họa cấu trúc. Khi triển khai thực tế, cần dùng định danh, chủ sở hữu và phân loại dữ liệu do tổ chức xác nhận.

## 3. Xác định các điểm đi vào môi trường

Điểm đi vào (entry point) là nơi dữ liệu, lệnh, phiên làm việc hoặc yêu cầu có thể đi vào một thành phần. Điểm đi vào có thể công khai trên Internet, chỉ truy cập từ mạng nội bộ, hoặc được kích hoạt qua một hệ thống quản trị hay quy trình tự động.

**Điểm vào ở lớp ứng dụng và mạng** gồm website, API, endpoint đăng nhập, cổng quản trị, webhook, DNS, VPN, SSH/RDP, cổng cơ sở dữ liệu, giao diện Kubernetes và dịch vụ lắng nghe trên IP nội bộ. Cần xác minh điểm nào thực sự được công khai, điểm nào chỉ được phép truy cập từ một mạng hoặc workload cụ thể, và quy tắc đó có còn đúng với cấu hình đang chạy hay không.

**Điểm vào ở lớp danh tính** gồm quy trình đăng nhập, khôi phục tài khoản, cấp lại MFA, liên kết SSO, OAuth consent, luồng cấp token, tài khoản đặc quyền, service account và workload identity. Một môi trường không có cổng quản trị công khai vẫn có thể bị xâm nhập nếu tài khoản quản trị bị chiếm hoặc token có quyền rộng bị lộ.

**Điểm vào ở lớp phát triển và vận hành** gồm pull request, trigger build, runner, package registry, quy trình phát hành, công cụ hỗ trợ, cổng nhà cung cấp và tích hợp SaaS. Ví dụ, một workflow cho phép chạy mã tùy ý trên runner có quyền truy cập secret production tạo ra một điểm vào có khả năng tác động đến môi trường thật.

Với mỗi điểm vào, hãy ghi nhận:

1. Thành phần nào tiếp nhận yêu cầu hoặc sự kiện?
2. Ai hoặc hệ thống nào có thể tiếp cận điểm đó, từ mạng nào và bằng danh tính nào?
3. Cơ chế xác thực và phân quyền được áp dụng ở đâu?
4. Dữ liệu nào có thể đi vào, đi ra hoặc được truy cập sau khi điểm vào được sử dụng?
5. Điểm vào có giới hạn tốc độ, kiểm tra đầu vào, ghi log, cảnh báo và cơ chế thu hồi quyền không?
6. Ai sở hữu điểm vào và thay đổi cấu hình được quản lý qua quy trình nào?

Không nên chỉ dựa vào nhãn `private` hoặc `internal`. Một dịch vụ nội bộ vẫn có thể bị tiếp cận thông qua VPN, peering, workload bị xâm nhập, tài khoản nhân viên hoặc một dịch vụ trung gian có quyền chuyển tiếp yêu cầu.

## 4. Lập bản đồ luồng dữ liệu và ranh giới tin cậy

Danh sách tài sản cho biết môi trường có những gì; bản đồ luồng dữ liệu cho biết các thành phần tương tác với nhau như thế nào. Hãy lần theo một yêu cầu hoặc một loại dữ liệu từ điểm khởi đầu đến nơi xử lý, lưu trữ và chia sẻ. Ghi rõ thành phần gửi, thành phần nhận, giao thức, danh tính sử dụng, loại dữ liệu và quyền cần thiết.

Ví dụ luồng xử lý đơn hàng:

```mermaid
flowchart LR
    U[Người dùng Internet] -->|HTTPS, access token| E[API Gateway]
    E -->|Yêu cầu đã xác thực| A[Orders API]
    A -->|Workload identity| D[(Orders Database)]
    A -->|Sự kiện đã lọc| Q[Message Queue]
    Q --> W[Worker]
    W -->|Quyền ghi giới hạn| S[(Object Storage)]
    A -->|Thông tin tối thiểu| T[Dịch vụ bên thứ ba]
```

Trong sơ đồ, mỗi mũi tên cần được kiểm tra về danh tính, quyền, dữ liệu và kiểm soát. Ví dụ, API Gateway có xác thực người gọi không có nghĩa Orders API đã kiểm tra người dùng có quyền xem đúng đơn hàng hay chưa. Worker có quyền ghi object không nhất thiết cần quyền đọc toàn bộ bucket. Dịch vụ bên thứ ba chỉ nên nhận những trường dữ liệu cần thiết cho mục đích tích hợp.

**Ranh giới tin cậy (trust boundary)** là nơi thay đổi về mức độ tin cậy, quyền kiểm soát hoặc giả định bảo mật. Ranh giới có thể nằm giữa Internet và edge, giữa edge và ứng dụng, giữa ứng dụng và dữ liệu, giữa hai tenant, giữa production và non-production, giữa người dùng và workload, giữa tổ chức và nhà cung cấp, hoặc giữa control plane và data plane của cloud.

Ranh giới tin cậy không nhất thiết trùng với ranh giới mạng. Hai workload ở cùng subnet vẫn có thể thuộc hai miền quyền khác nhau; ngược lại, hai dịch vụ ở hai mạng riêng có thể cùng dựa vào một danh tính workload. Vì vậy, khi vẽ ranh giới, hãy xét cả vị trí mạng, danh tính, quyền, quyền sở hữu và loại dữ liệu.

Tại mỗi ranh giới, cần trả lời:

- Danh tính của bên gửi được xác minh như thế nào? Có xác minh lại ở thành phần nhận không?
- Quyền được kiểm tra theo hành động và đối tượng cụ thể hay chỉ dựa vào việc đã đăng nhập?
- Dữ liệu đầu vào có được xác thực, chuẩn hóa và giới hạn kích thước không?
- Dữ liệu có được mã hóa khi truyền và khi lưu trữ không? Khóa do ai quản lý?
- Có kiểm soát chống giả mạo, phát lại, truy cập chéo tenant và chuyển tiếp quyền không?
- Sự kiện quan trọng có được ghi log đủ ngữ cảnh mà không làm lộ bí mật không?

## 5. Dựng đường tấn công từ các mối liên hệ

Đường tấn công (attack path) là chuỗi bước mà một tác nhân có thể kết hợp để đi từ điểm tiếp cận ban đầu đến tài sản hoặc hành động có giá trị. Một điểm yếu riêng lẻ có thể có tác động hạn chế, nhưng khi kết hợp với quyền hoặc cấu hình khác, nó có thể mở ra đường dẫn nghiêm trọng.

Khi mô hình hóa, coi tài sản, danh tính và quyền là các nút; coi quan hệ truy cập, gọi dịch vụ, đọc/ghi dữ liệu, phát hành mã hoặc giả lập danh tính là các cạnh. Với mỗi cạnh, ghi rõ điều kiện cần để sử dụng được. Ví dụ:

```mermaid
flowchart TD
    A[Endpoint công khai] --> B[API xử lý đầu vào]
    B --> C[Quyền truy cập metadata của workload]
    C --> D[Workload identity]
    D --> E[Storage chứa dữ liệu khách hàng]
    E --> F[Nguy cơ đọc dữ liệu ngoài phạm vi]
```

Đây là một chuỗi giả định để phân tích, không khẳng định rằng mọi API đều có thể truy cập metadata hoặc mọi workload đều có quyền đọc storage. Khi đánh giá môi trường thật, phải xác minh từng bước bằng cấu hình, log, quyền hiệu lực và kiểm thử được cho phép.

Một số ví dụ đường tấn công thường gặp:

- Endpoint công khai có lỗi kiểm soát quyền đối tượng, cho phép người dùng đã đăng nhập đọc dữ liệu của tenant khác.
- Tài khoản nhân viên bị chiếm, sau đó được dùng để cấp OAuth consent hoặc truy cập công cụ quản trị có quyền rộng.
- Secret của pipeline bị lộ, cho phép sửa artifact hoặc sử dụng runner để triển khai mã vào production.
- Dịch vụ web bị xâm nhập, sau đó dùng quyền của workload để đọc storage hoặc gọi API quản trị.
- Một tài khoản hỗ trợ của nhà cung cấp có quyền truy cập từ xa và được liên kết với môi trường production nhưng không có thời hạn hoặc giám sát phù hợp.

Phân biệt **đường tấn công** với **lỗ hổng**: lỗ hổng là điểm yếu của một thành phần hoặc quy trình; đường tấn công mô tả cách điểm yếu đó kết hợp với khả năng tiếp cận và quyền để tạo ra tác động. Khi lập phát hiện, hãy ghi cả bước đã xác minh, bước còn giả định, điều kiện tiên quyết và bằng chứng hỗ trợ.

## 6. Ưu tiên rủi ro theo khả năng khai thác và tác động

Không phải mọi tài sản phơi lộ đều có cùng mức rủi ro. Có thể dùng các yếu tố sau để xếp thứ tự xử lý:

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Khả năng tiếp cận | Điểm vào có công khai không? Có cần VPN, tài khoản hoặc vị trí mạng đặc biệt không? |
| Xác thực và phân quyền | Có thể truy cập ẩn danh không? Quyền có vượt quá nhu cầu không? Có kiểm tra quyền ở cấp đối tượng không? |
| Khả năng khai thác | Có lỗi đã biết, cấu hình yếu, secret lộ hoặc đường khai thác khả thi không? Điều kiện tiên quyết khó đến mức nào? |
| Giá trị tài sản và dữ liệu | Thành phần có xử lý dữ liệu nhạy cảm, bí mật, giao dịch hoặc chức năng trọng yếu không? |
| Quyền và phạm vi ảnh hưởng | Nếu bị chiếm, tác nhân có thể đọc, sửa, xóa, phát hành hoặc giả lập danh tính nào? |
| Khả năng lan rộng | Có đường đi sang tenant, account, mạng hoặc hệ thống khác không? |
| Kiểm soát hiện có | MFA, segmentation, policy, logging, alerting và backup có giảm xác suất hoặc tác động không? |
| Khả năng phát hiện và khôi phục | Hành vi bất thường có được phát hiện? Có thể thu hồi quyền, xoay khóa và phục hồi nhanh không? |

Một cách thực hành là chấm mức thấp, trung bình hoặc cao cho **khả năng khai thác** và **tác động**, sau đó điều chỉnh theo phạm vi ảnh hưởng và kiểm soát hiện có. Không nên coi điểm số là kết luận tự động. Điểm CVSS của một lỗ hổng, nếu có, là một tín hiệu kỹ thuật; nó không thay thế đánh giá mức phơi lộ, quyền hiệu lực, dữ liệu và đường tấn công trong môi trường cụ thể.

Ví dụ, một dịch vụ quản trị công khai có lỗi xác thực và có quyền thay đổi IAM hoặc triển khai workload thường cần được xử lý khẩn cấp vì có thể dẫn đến chiếm quyền control plane. Một máy thử nghiệm không chứa dữ liệu nhạy cảm, không có kết nối sang production và đã được cô lập có thể được xếp thấp hơn, dù vẫn cần khắc phục theo chính sách.

Khi phát hiện một đường tấn công, hãy ưu tiên xử lý điểm có thể cắt đứt nhiều đường dẫn hoặc giảm đáng kể quyền và phạm vi ảnh hưởng. Ví dụ, thu hồi một credential dùng chung có thể loại bỏ nhiều đường truy cập; giới hạn quyền của workload có thể giảm tác động của nhiều loại xâm nhập ứng dụng.

## 7. Giảm attack surface bằng các kiểm soát cụ thể

Việc giảm bề mặt tấn công thường bắt đầu từ loại bỏ những gì không cần thiết, sau đó giảm khả năng tiếp cận và giới hạn tác động nếu một thành phần bị xâm nhập.

**Loại bỏ tài sản và giao diện dư thừa.** Ngừng dịch vụ, API phiên bản cũ, tài khoản, khóa, tên miền, rule firewall và tích hợp không còn mục đích. Trước khi xóa, xác minh chủ sở hữu, phụ thuộc và yêu cầu lưu trữ; sau khi ngừng, kiểm tra DNS, route, quyền và credential liên quan đã được thu hồi.

**Giảm phơi lộ.** Chỉ công khai endpoint cần thiết; đặt giao diện quản trị sau VPN hoặc cơ chế truy cập đặc quyền; giới hạn nguồn truy cập; đóng cổng và route không sử dụng; tránh để database, metadata endpoint và control plane tiếp xúc trực tiếp với Internet.

**Giới hạn quyền danh tính.** Áp dụng MFA cho tài khoản phù hợp, đặc biệt là tài khoản đặc quyền; dùng danh tính workload thay cho khóa tĩnh khi nền tảng hỗ trợ; cấp quyền tối thiểu theo tài nguyên và hành động; rút ngắn thời hạn credential; rà soát quyền liên tài khoản, quyền giả lập và quyền quản trị định kỳ.

**Bảo vệ ứng dụng và API.** Xác thực ở đúng điểm, kiểm tra quyền cho từng đối tượng và hành động, xác thực dữ liệu đầu vào, giới hạn tốc độ, quản lý phiên và token, bảo vệ webhook, kiểm soát CORS phù hợp và loại bỏ endpoint debug hoặc tài liệu nội bộ khỏi môi trường production.

**Phân đoạn và kiểm soát luồng.** Chỉ cho phép các kết nối cần thiết giữa workload; tách production khỏi môi trường phát triển; hạn chế egress; kiểm soát truy cập dữ liệu theo danh tính và ngữ cảnh thay vì chỉ dựa vào vị trí mạng.

**Bảo vệ chuỗi cung ứng.** Bảo vệ nhánh và quy trình review, giới hạn quyền runner, tách quyền build và deploy, quản lý secret an toàn, xác minh nguồn gốc artifact, theo dõi dependency và SBOM, ký hoặc xác minh artifact theo khả năng của nền tảng.

**Tăng khả năng phát hiện.** Ghi log truy cập và thay đổi cấu hình quan trọng; theo dõi đăng nhập bất thường, thay đổi IAM, tạo endpoint công khai, thay đổi firewall, phát hành artifact và truy cập dữ liệu nhạy cảm. Bảo đảm log có thể truy vấn và được bảo vệ khỏi sửa đổi trái phép.

## 8. Kiểm thử attack surface có phạm vi

Kiểm thử cần trả lời một câu hỏi rõ ràng, chẳng hạn: “Những endpoint Internet nào đang trỏ đến production?”, “Vai trò của workload này có thể đọc những bucket nào?” hoặc “Có đường nào từ runner CI đến quyền triển khai production?”. Phạm vi được xác định trước giúp kết quả có thể kiểm chứng và tránh tác động ngoài dự kiến.

Một kế hoạch kiểm thử nên ghi rõ:

- Mục tiêu, giả thuyết và loại kiểm tra: khám phá thụ động, rà soát cấu hình, kiểm thử xác thực/phân quyền, quét lỗ hổng hay kiểm tra luồng mạng.
- Tài sản, hostname, IP, account, project, tenant, API và môi trường nằm trong phạm vi.
- Tài sản bị loại trừ, hệ thống của bên thứ ba và các giới hạn về dữ liệu hoặc hành động.
- Tài khoản thử nghiệm, quyền được cấp, nguồn phát sinh lưu lượng, thời gian và giới hạn tốc độ.
- Người liên hệ, cách thông báo, điều kiện dừng và quy trình xử lý nếu phát hiện tác động ngoài dự kiến.
- Bằng chứng cần thu thập, cách bảo vệ dữ liệu thử nghiệm và cách báo cáo phát hiện.

Có thể phối hợp nhiều phương pháp:

1. **Khám phá thụ động:** đối chiếu DNS, chứng thư, tài liệu API, cloud inventory, log và cấu hình IaC để tìm tài sản hoặc thay đổi chưa được ghi nhận.
2. **Rà soát cấu hình:** kiểm tra exposure, firewall, storage policy, IAM, secret, cấu hình TLS, phân đoạn mạng và quyền pipeline.
3. **Kiểm thử có xác thực:** dùng tài khoản và vai trò được phê duyệt để xác minh kiểm soát truy cập, phân quyền đối tượng, quyền tenant và giới hạn chức năng.
4. **Quét có kiểm soát:** chỉ quét tài sản thuộc phạm vi, chọn cường độ phù hợp, theo dõi tải và tuân thủ cửa sổ kiểm thử.
5. **Xác minh đường tấn công:** kiểm tra từng quan hệ và quyền trong chuỗi bằng bằng chứng cấu hình hoặc kiểm thử an toàn; không suy diễn toàn bộ chuỗi từ một cảnh báo đơn lẻ.
6. **Đánh giá lại:** sau khi khắc phục, xác minh điểm vào đã được đóng hoặc giới hạn, quyền đã giảm và đường tấn công không còn khả thi.

Kết quả kiểm thử nên nêu tài sản, điểm vào, điều kiện khai thác, tác động, bằng chứng, mức độ tin cậy, chủ sở hữu và hành động khắc phục. Tránh ghi credential, token hoặc dữ liệu cá nhân nguyên vẹn trong báo cáo; chỉ lưu phần bằng chứng tối thiểu cần thiết theo quy trình bảo vệ dữ liệu.

## 9. Theo dõi thay đổi để giữ inventory luôn đúng

Attack surface thay đổi liên tục khi nhóm triển khai dịch vụ, thêm domain, mở cổng, cấp quyền, kết nối nhà cung cấp, tạo môi trường thử nghiệm hoặc thay đổi pipeline. Một lần kiểm kê chỉ phản ánh trạng thái tại thời điểm quan sát. Cần kết hợp kiểm tra định kỳ với giám sát sự kiện thay đổi.

Các thay đổi nên được theo dõi gồm:

- Tài sản mới được tạo, xóa, chuyển vùng hoặc chuyển chủ sở hữu.
- Endpoint, DNS, chứng thư, listener, firewall rule hoặc route được thêm hay thay đổi.
- Storage chuyển sang public, database đổi cấu hình mạng hoặc dịch vụ được mở ra Internet.
- IAM policy, role binding, nhóm đặc quyền, service account, khóa và trust relationship thay đổi.
- Repository, dependency, runner, package, artifact hoặc quyền triển khai thay đổi.
- Tích hợp SaaS, webhook, tài khoản nhà cung cấp hoặc kết nối liên tổ chức được thêm, gia hạn hay ngừng.
- Ngoại lệ bảo mật hết hạn, tài sản mất liên lạc với hệ thống inventory hoặc không còn chủ sở hữu.

Nếu dùng Infrastructure as Code, hãy kiểm tra thay đổi trong pull request và so sánh cấu hình mong muốn với trạng thái thực tế để phát hiện drift. Với tài nguyên tạo thủ công, cần lấy sự kiện từ cloud audit log hoặc nguồn quản lý cấu hình. Mỗi cảnh báo nên gắn với tài sản, chủ sở hữu, mức độ ảnh hưởng và hành động đề xuất; cảnh báo không có người nhận thường khó dẫn đến khắc phục.

Một số chỉ số hữu ích để theo dõi xu hướng:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ tài sản có chủ sở hữu | Cho biết mức độ đầy đủ của trách nhiệm vận hành |
| Tỷ lệ tài sản có nguồn và thời điểm quan sát mới | Cho biết inventory có còn phản ánh môi trường hiện tại |
| Số endpoint công khai chưa được phê duyệt | Phát hiện phơi lộ ngoài dự kiến |
| Số tài khoản/credential đặc quyền không còn cần thiết | Đo tiến độ giảm quyền và thu hồi truy cập |
| Số phát hiện nghiêm trọng theo tuổi tồn tại | Theo dõi thời gian xử lý rủi ro cao |
| Số đường tấn công đã được xác minh và loại bỏ | Đo hiệu quả giảm khả năng lan rộng |
| Số ngoại lệ quá hạn | Phát hiện rủi ro bị chấp nhận nhưng không được xem xét lại |

Chỉ số cần có định nghĩa, phạm vi và chu kỳ đo thống nhất. Ví dụ, “endpoint công khai” phải xác định có tính cả API gateway, IPv6, hostname phụ và tài nguyên do bên thứ ba vận hành hay không.

## 10. Quy trình thực hành từ kiểm kê đến giảm rủi ro

Một quy trình lặp lại có thể triển khai theo các bước sau:

1. **Chốt phạm vi môi trường:** xác định tổ chức, account, project, tenant, region, môi trường và nhà cung cấp liên quan.
2. **Thu thập tài sản:** kết hợp nguồn cloud, DNS, mạng, danh tính, ứng dụng, dữ liệu và CI/CD; ghi chủ sở hữu và độ mới của dữ liệu.
3. **Liệt kê điểm vào:** xác định giao diện công khai, nội bộ, quản trị, danh tính và trigger tự động; ghi cách tiếp cận và cơ chế bảo vệ.
4. **Vẽ luồng dữ liệu và ranh giới tin cậy:** lần theo dữ liệu quan trọng, quyền sử dụng và các lần chuyển giao giữa thành phần hoặc tổ chức.
5. **Phân tích đường tấn công:** nối điểm vào với danh tính, quyền, tài sản đích và hậu quả; xác minh điều kiện của từng bước.
6. **Xếp ưu tiên và khắc phục:** ưu tiên đường dẫn có khả năng khai thác cao, ảnh hưởng lớn hoặc quyền lan rộng; chọn biện pháp cắt đường dẫn hiệu quả.
7. **Kiểm thử và giám sát:** kiểm tra lại trong phạm vi được duyệt, cập nhật inventory, theo dõi thay đổi và giao chủ sở hữu xử lý ngoại lệ.

### Ví dụ: phát hiện đường truy cập quá rộng trong một dịch vụ cloud

Một nhóm vận hành thấy API đơn hàng chỉ được công khai qua HTTPS và kết luận rằng bề mặt tấn công đã được kiểm soát. Khi mở rộng kiểm kê, nhóm phát hiện API chạy bằng workload identity có quyền đọc toàn bộ bucket của tổ chức. Worker xử lý sự kiện cũng dùng cùng danh tính đó. Bản đồ luồng dữ liệu cho thấy dữ liệu đơn hàng được ghi vào một bucket riêng, nhưng quyền hiệu lực của workload cho phép đọc thêm các vùng dữ liệu khác.

Nhóm phân tích các điểm sau:

| Quan sát | Ý nghĩa đối với attack surface | Hành động ưu tiên |
|---|---|---|
| API có endpoint Internet | Đây là điểm vào bên ngoài cần được bảo vệ ở lớp ứng dụng và gateway | Xác minh xác thực, phân quyền theo đơn hàng, giới hạn tốc độ và logging |
| Workload identity có quyền đọc nhiều bucket | Nếu ứng dụng hoặc worker bị xâm nhập, tác động có thể vượt khỏi dữ liệu đơn hàng | Tách danh tính theo workload và giới hạn quyền theo bucket/hành động |
| Worker dùng chung danh tính với API | Một thành phần yếu có thể kế thừa quyền của thành phần còn lại | Cấp danh tính riêng, kiểm tra quyền cần thiết cho từng luồng |
| Inventory không ghi chủ sở hữu bucket phụ | Khó xác minh mục đích và xử lý quyền dư thừa | Bổ sung owner, phân loại dữ liệu và rà soát tài nguyên chưa rõ |

Nhóm sau đó kiểm thử bằng tài khoản và dữ liệu thử nghiệm trong phạm vi được duyệt, xác minh quyền trước và sau khi thay đổi, rồi bổ sung cảnh báo khi workload được cấp quyền đọc bucket mới. Việc chỉ đóng endpoint Internet sẽ không giải quyết được quyền quá rộng ở phía workload; cần xử lý cả điểm vào và quan hệ quyền phía sau nó.

## 11. Những sai lầm thường gặp

- **Chỉ kiểm tra tài sản công khai:** bỏ sót danh tính, workload, công cụ nội bộ, pipeline và kết nối đối tác có thể trở thành bước tiếp theo của đường tấn công.
- **Coi inventory là danh sách tĩnh:** tài sản mới và quyền mới có thể xuất hiện sau mỗi lần triển khai; cần ghi thời điểm quan sát và phát hiện drift.
- **Dựa vào nhãn mạng để kết luận tin cậy:** `private` không tự chứng minh rằng mọi caller đều đáng tin hoặc được phép truy cập dữ liệu.
- **Đánh giá từng lỗ hổng riêng lẻ:** không thấy được tác động khi nhiều quyền và cấu hình kết hợp thành một đường tấn công.
- **Chỉ dùng điểm số kỹ thuật:** bỏ qua giá trị tài sản, khả năng tiếp cận, quyền hiệu lực và phạm vi ảnh hưởng trong môi trường cụ thể.
- **Không gắn chủ sở hữu và thời hạn:** phát hiện không có người xử lý hoặc ngoại lệ không có ngày xem xét lại sẽ tồn tại lâu dài.
- **Kiểm thử không có phạm vi rõ:** có thể tạo lưu lượng hoặc thay đổi ảnh hưởng hệ thống ngoài mục tiêu; kế hoạch cần chỉ rõ tài sản, giới hạn và điều kiện dừng.

## 12. Checklist rà soát attack surface

- [ ] Phạm vi tổ chức, cloud account, project, tenant, region và môi trường đã được xác định.
- [ ] Tài sản ứng dụng, API, cloud, mạng, danh tính, dữ liệu, CI/CD và bên thứ ba đã được kiểm kê.
- [ ] Mỗi tài sản quan trọng có chủ sở hữu, nguồn dữ liệu và thời điểm quan sát.
- [ ] Điểm vào công khai, nội bộ, quản trị và tự động đã được liệt kê.
- [ ] Luồng dữ liệu quan trọng và ranh giới tin cậy đã được mô tả.
- [ ] Quyền hiệu lực của người dùng, service account và workload identity đã được xem xét.
- [ ] Các đường tấn công đáng chú ý có điều kiện, tác động và bằng chứng xác minh.
- [ ] Ưu tiên khắc phục xét đến khả năng khai thác, giá trị tài sản và phạm vi ảnh hưởng.
- [ ] Kế hoạch kiểm thử nêu rõ phạm vi, giới hạn, tài khoản, thời gian và điều kiện dừng.
- [ ] Thay đổi về tài sản, exposure, IAM, pipeline và tích hợp được theo dõi.
- [ ] Ngoại lệ có chủ sở hữu, lý do, biện pháp bù trừ và thời hạn xem xét.

Quản lý attack surface là một vòng lặp liên tục: kiểm kê để biết môi trường, lập bản đồ để hiểu quan hệ, phân tích đường tấn công để thấy hậu quả, ưu tiên để giảm rủi ro và giám sát để phát hiện thay đổi. Khi những hoạt động này gắn với chủ sở hữu và quy trình thay đổi, tổ chức có thể kiểm soát tốt hơn các điểm tiếp cận và giới hạn tác động nếu một thành phần bị xâm nhập.
