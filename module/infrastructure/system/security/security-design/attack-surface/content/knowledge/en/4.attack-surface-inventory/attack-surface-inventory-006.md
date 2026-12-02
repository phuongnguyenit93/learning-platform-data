# Certificate inventory

## Mục tiêu bài học

Sau bài này, bạn có thể giải thích vì sao chứng thư số là một phần của bề mặt tấn công, khám phá chứng thư đang được sử dụng trong ứng dụng và hạ tầng, xây dựng hồ sơ kiểm kê có chủ sở hữu và vị trí triển khai, đồng thời quản lý vòng đời từ cấp phát đến gia hạn, thu hồi và ngừng sử dụng. Bạn cũng sẽ biết cách bảo vệ khóa riêng, theo dõi chuỗi tin cậy, phát hiện chứng thư sắp hết hạn hoặc cấu hình sai và xử lý khi khóa hoặc chứng thư bị nghi ngờ xâm phạm.

## 1. Certificate inventory là gì?

**Certificate inventory** là danh mục có kiểm soát về các chứng thư số mà tổ chức sở hữu, cấp phát, tin cậy hoặc sử dụng trong hệ thống. Danh mục cần cho biết chứng thư nào tồn tại, phục vụ mục đích gì, được cấp bởi ai, gắn với tài sản và chủ sở hữu nào, đang được triển khai ở đâu, có hiệu lực đến khi nào và trạng thái vòng đời hiện tại ra sao.

Chứng thư số thường dựa trên chuẩn X.509 và được dùng để liên kết một danh tính hoặc tên với khóa công khai. Trong TLS, chứng thư máy chủ giúp client xác minh danh tính máy chủ và thiết lập kết nối được bảo vệ. Trong mutual TLS (mTLS), cả client và server có thể dùng chứng thư để xác thực lẫn nhau. Chứng thư cũng có thể dùng cho danh tính workload, thiết bị, ký mã hoặc các mục đích khác tùy chính sách PKI.

Chứng thư xuất hiện ở nhiều nơi trong bề mặt tấn công:

- Website và API công khai dùng chứng thư TLS.
- Load balancer, reverse proxy, API gateway, ingress controller và service mesh dùng chứng thư để bảo vệ kết nối.
- Microservice và workload dùng chứng thư client để xác thực với dịch vụ khác.
- Thiết bị, máy chủ và người dùng có thể dùng chứng thư do CA nội bộ cấp.
- Pipeline, hệ thống ký mã và quy trình phát hành có thể dùng chứng thư ký code hoặc artifact.
- Hệ thống email có thể dùng chứng thư cho S/MIME hoặc các cơ chế xác thực và bảo vệ thư.
- Ứng dụng desktop, mobile, VPN và hệ thống quản trị có thể dựa vào chứng thư hoặc kho tin cậy riêng.

Một chứng thư có thể được triển khai trên nhiều điểm kết thúc, chẳng hạn cùng một chứng thư TLS được cài trên nhiều load balancer. Ngược lại, một dịch vụ có thể cần nhiều chứng thư cho các tên miền, môi trường, mục đích hoặc danh tính khác nhau. Vì vậy, kiểm kê cần liên kết chứng thư với tài sản và vị trí sử dụng thực tế, không chỉ lưu một danh sách file `.crt` hoặc `.pem`.

## 2. Vì sao chứng thư là một phần của attack surface?

Chứng thư giúp xác lập danh tính và tạo niềm tin giữa các thành phần. Nếu chứng thư sai, hết hạn, bị thay thế hoặc được cấp quá rộng, hệ thống có thể mất khả năng xác thực đúng đối tác hoặc chấp nhận một danh tính không mong muốn.

Các rủi ro thường gặp gồm:

- **Hết hạn:** website, API, VPN hoặc kết nối dịch vụ bị gián đoạn khi chứng thư hết hiệu lực.
- **Tên không khớp:** Subject Alternative Name (SAN) không bao phủ hostname thực tế, khiến client không xác minh được máy chủ.
- **Sai chuỗi tin cậy:** thiếu intermediate certificate, dùng CA không được tin cậy hoặc cấu hình trust store quá rộng.
- **Chứng thư bị lộ khóa riêng:** kẻ tấn công có thể mạo danh danh tính gắn với chứng thư trong phạm vi khóa còn được chấp nhận.
- **Cấp sai mục đích:** chứng thư có Extended Key Usage (EKU) hoặc quyền sử dụng không phù hợp với vai trò dự kiến.
- **Cấp quá rộng:** wildcard hoặc chứng thư dùng chung cho nhiều hệ thống làm tăng phạm vi ảnh hưởng khi một khóa bị lộ.
- **Thu hồi không hiệu quả:** chứng thư bị xâm phạm vẫn được chấp nhận vì hệ thống không kiểm tra trạng thái thu hồi hoặc không cập nhật trust store.
- **Không rõ chủ sở hữu:** không có nhóm chịu trách nhiệm gia hạn, thay thế, xử lý cảnh báo hoặc xác nhận nhu cầu sử dụng.
- **Chứng thư mồ côi:** chứng thư còn hiệu lực sau khi ứng dụng, hostname hoặc nhà cung cấp đã ngừng sử dụng, tạo thêm điểm tin cậy không cần thiết.

Một chứng thư công khai thường không phải bí mật; nó có thể được gửi cho client trong quá trình TLS. **Khóa riêng tương ứng mới là thông tin cần bảo vệ nghiêm ngặt.** Tuy nhiên, chứng thư công khai vẫn cần được kiểm soát vì nó cho biết danh tính, hostname, CA và phạm vi sử dụng, đồng thời có thể bị lạm dụng trong cấu hình hoặc trust relationship sai.

## 3. Các loại chứng thư cần đưa vào danh mục

Phạm vi kiểm kê cần dựa trên cách tổ chức sử dụng PKI và chứng thư. Các nhóm phổ biến gồm:

| Loại chứng thư | Mục đích | Vị trí thường gặp |
|---|---|---|
| TLS server certificate | Xác thực máy chủ và bảo vệ kết nối TLS | Website, API, load balancer, ingress, reverse proxy |
| TLS client certificate | Xác thực client trong mTLS | Microservice, API client, thiết bị, workload |
| Internal service/workload certificate | Xác thực dịch vụ hoặc workload trong miền nội bộ | Service mesh, Kubernetes, máy chủ nội bộ |
| Device certificate | Gắn danh tính với thiết bị | Laptop quản trị, thiết bị IoT, thiết bị mạng |
| User certificate | Xác thực người dùng hoặc hỗ trợ đăng nhập | VPN, smart card, hệ thống quản trị |
| Code-signing certificate | Xác minh nhà phát hành và tính toàn vẹn của mã hoặc package | Quy trình phát hành phần mềm, ứng dụng desktop |
| Document/email certificate | Ký hoặc bảo vệ tài liệu và email | S/MIME, hệ thống ký tài liệu |
| CA certificate | Thiết lập vai trò CA hoặc điểm tin cậy trong chuỗi PKI | Root CA, intermediate CA, trust store |

Không phải tổ chức nào cũng dùng tất cả các loại trên. Điều quan trọng là xác định loại nào thực sự tồn tại trong phạm vi quản lý và loại nào do nhà cung cấp hoặc hệ thống bên ngoài vận hành. Chứng thư của bên thứ ba vẫn có thể ảnh hưởng đến kết nối và quyết định tin cậy của ứng dụng, nên cần ghi nhận quan hệ và trách nhiệm liên quan.

## 4. Hiểu cấu trúc chứng thư và chuỗi tin cậy

Để kiểm kê đúng, cần đọc được các thuộc tính cơ bản của chứng thư X.509. Những trường thường cần quan tâm gồm:

- **Subject:** danh tính hoặc tên được gắn với chứng thư; cách sử dụng cụ thể phụ thuộc profile và hệ thống.
- **Subject Alternative Name (SAN):** DNS name, địa chỉ IP, URI hoặc định danh khác mà chứng thư đại diện. Với TLS hiện đại, việc xác minh tên máy chủ chủ yếu dựa trên SAN.
- **Issuer:** CA đã ký chứng thư.
- **Serial number:** số sê-ri do CA cấp, dùng để nhận diện chứng thư trong phạm vi CA đó.
- **Validity:** thời điểm bắt đầu `Not Before` và kết thúc `Not After`.
- **Public key và thuật toán:** loại khóa và tham số công khai.
- **Signature algorithm:** thuật toán CA sử dụng để ký chứng thư.
- **Key Usage và Extended Key Usage (EKU):** giới hạn mục đích sử dụng khóa, ví dụ server authentication, client authentication hoặc code signing.
- **Basic Constraints:** cho biết chứng thư có thể đại diện CA hay không và các giới hạn liên quan.
- **Authority Information Access (AIA) và CRL Distribution Points:** có thể chỉ đến thông tin CA hoặc nơi công bố danh sách thu hồi.
- **Fingerprint:** giá trị băm của chứng thư, hữu ích để so sánh và nhận diện chính xác nội dung.

### 4.1. Chuỗi chứng thư

Một chuỗi PKI phổ biến gồm root CA, một hoặc nhiều intermediate CA và chứng thư cuối (*leaf certificate*) được cài trên dịch vụ hoặc thiết bị.

```mermaid
flowchart TD
    R[Root CA trong trust store] --> I[Intermediate CA]
    I --> L[Leaf certificate]
    L --> S[Website / API / workload]
    C[Client] -->|Xác minh chữ ký, thời hạn, tên và mục đích| L
    C -->|Xây dựng chuỗi đến CA được tin cậy| R
```

Client thường xây dựng và xác minh đường dẫn từ leaf certificate đến một trust anchor được chấp nhận. Việc leaf certificate được một CA ký không đủ nếu client không tin CA đó, intermediate bị thiếu hoặc chứng thư vi phạm chính sách xác minh.

Root CA thường được bảo vệ và phân phối tin cậy theo một quy trình riêng. Intermediate CA giúp tách quyền cấp phát khỏi root. Nếu intermediate bị xâm phạm, phạm vi ảnh hưởng phụ thuộc vào quyền cấp chứng thư và cách các client tin chuỗi đó. Vì vậy, cần kiểm kê cả CA nội bộ và trust anchor được triển khai trong các hệ thống quan trọng, không chỉ chứng thư leaf.

### 4.2. Tên và mục đích sử dụng

Khi đánh giá chứng thư TLS, kiểm tra SAN có bao phủ đúng hostname hoặc tên dịch vụ mà client thực sự dùng không. Wildcard certificate có thể bao phủ nhiều hostname trong cùng một phạm vi tên, nhưng cũng làm tăng số dịch vụ chịu ảnh hưởng nếu khóa riêng bị lộ. Cần ghi rõ các tên được bao phủ và lý do sử dụng wildcard.

Key Usage và EKU giúp giới hạn mục đích. Ví dụ, chứng thư dành cho TLS server không nên được dùng tùy tiện để ký mã. Hãy kiểm tra profile cấp phát và chính sách xác minh của client để bảo đảm mục đích trong chứng thư phù hợp với cách triển khai.

## 5. Hồ sơ certificate inventory cần có gì?

Một bản ghi nên giúp nhóm vận hành xác định chứng thư, chủ sở hữu, nơi sử dụng, mức độ quan trọng, thời hạn và cách thay thế. Tối thiểu nên có các trường sau:

| Trường | Ý nghĩa |
|---|---|
| Certificate ID | Định danh nội bộ ổn định cho bản ghi kiểm kê |
| Fingerprint và serial number | Nhận diện chính xác chứng thư và tra cứu với CA |
| Subject và SAN | Danh tính, hostname hoặc định danh được chứng thư đại diện |
| Issuer và chain | CA phát hành và các intermediate liên quan |
| Certificate type / EKU | Mục đích sử dụng và loại chứng thư |
| Valid from / valid until | Thời điểm bắt đầu và kết thúc hiệu lực |
| Key algorithm / size | Thuật toán và tham số khóa công khai |
| Signature algorithm | Thuật toán ký chứng thư |
| Deployment location | Host, load balancer, gateway, cluster, secret reference hoặc thiết bị sử dụng |
| Asset / service ID | Tài sản hoặc dịch vụ mà chứng thư bảo vệ |
| Environment | Development, staging, production hoặc môi trường khác |
| Owner / operator | Nhóm chịu trách nhiệm nghiệp vụ, kỹ thuật và vận hành |
| CA / issuance method | CA, profile và phương thức cấp phát |
| Private-key reference | Tham chiếu đến nơi quản lý khóa riêng, không chứa khóa riêng |
| Renewal / revocation method | Cách gia hạn, thay thế và thu hồi |
| Status / last verified | Trạng thái và thời điểm xác minh gần nhất |

Ví dụ bản ghi minh họa:

```yaml
certificate_id: CERT-PROD-API-021
fingerprint_sha256: "<certificate-fingerprint>"
serial_number: "<serial-number>"
subject: "CN=api.example.internal"
san:
  - "api.example.internal"
issuer: "Example Intermediate CA 02"
certificate_type: tls_server
extended_key_usage:
  - server_authentication
valid_from: "2026-10-01T00:00:00Z"
valid_until: "2027-01-01T00:00:00Z"
key_algorithm: ECDSA
key_parameters: "<approved-parameters>"
deployment:
  - "production-api-gateway"
asset_id: "APP-PROD-API-014"
owner: "API Platform Team"
private_key_reference: "secret-manager://prod/api-gateway/tls-key"
renewal_method: automated
status: active
last_verified: "2026-11-15T00:00:00Z"
```

Các giá trị trên chỉ minh họa cấu trúc. Không ghi PEM private key, password của keystore, token hay nội dung secret vào inventory, ticket hoặc log. Chỉ lưu tham chiếu có kiểm soát đến secret manager, HSM hoặc hệ thống quản lý khóa.

### 5.1. Một chứng thư có thể có nhiều bản triển khai

Không nên giả định một bản ghi chứng thư tương ứng với một máy chủ. Cùng fingerprint có thể xuất hiện trên nhiều load balancer hoặc node. Danh mục cần thể hiện đầy đủ các vị trí triển khai để nhóm biết nơi nào phải cập nhật khi gia hạn hoặc thu hồi.

Nếu mỗi nơi có một khóa riêng và một chứng thư khác nhau, hãy tạo bản ghi riêng hoặc mô hình quan hệ rõ ràng. Tránh gom các chứng thư chỉ vì chúng có cùng Subject hoặc SAN; fingerprint và serial giúp phân biệt từng chứng thư cụ thể.

## 6. Khám phá chứng thư từ nhiều nguồn

Không có một nguồn duy nhất phản ánh toàn bộ chứng thư đang được sử dụng. Một số chứng thư được quản lý tập trung qua cloud certificate manager, trong khi số khác nằm trong keystore, secret, ingress hoặc thiết bị cũ. Cần kết hợp nguồn khai báo, nguồn vận hành và quan sát mạng trong phạm vi được phép.

| Nguồn khám phá | Có thể tìm thấy | Điểm cần đối chiếu |
|---|---|---|
| Cloud certificate manager | Chứng thư được cấp hoặc nhập vào dịch vụ cloud | Trạng thái, domain, tài nguyên đang gắn và lịch gia hạn |
| Load balancer / API gateway | Chứng thư đang gắn với listener hoặc hostname | Listener, SNI, backend và môi trường |
| DNS và certificate transparency logs | Hostname và một số chứng thư công khai đã được ghi nhận | CT không bao phủ chứng thư nội bộ và không chứng minh chứng thư còn đang được triển khai |
| Web server / reverse proxy | Chứng thư được cấu hình cho virtual host hoặc listener | File path, cấu hình thực tế và tiến trình đang nạp chứng thư |
| Kubernetes / ingress / service mesh | Chứng thư của ingress, workload và control plane | Secret reference, issuer, namespace, rotation và vị trí mount |
| Secret manager / HSM / keystore | Tham chiếu chứng thư và nơi quản lý khóa riêng | Quyền truy cập, chủ sở hữu, phiên bản và quan hệ với dịch vụ |
| CA nội bộ / PKI portal | Chứng thư đã cấp, thu hồi hoặc chờ cấp | Serial, profile, owner, expiry và trạng thái CA |
| Endpoint scan trong phạm vi cho phép | Chứng thư mà dịch vụ đang trình bày khi kết nối | Hostname, cổng, SNI, chain và thời điểm quan sát |
| Repository và cấu hình IaC | Tên chứng thư, tham chiếu secret, cấu hình listener và automation | Có thể là cấu hình cũ hoặc chưa được triển khai |
| Thiết bị và hệ thống người dùng | Chứng thư VPN, thiết bị, smart card hoặc ứng dụng | Phân phối, thu hồi, người dùng và trạng thái thiết bị |

Certificate Transparency (CT) logs hữu ích để phát hiện chứng thư công khai được cấp cho tên miền của tổ chức, kể cả chứng thư được cấp bởi CA mà nhóm chưa biết. Tuy nhiên, CT không liệt kê đầy đủ chứng thư private/internal, không xác định chắc chắn chứng thư nào đang được cài và không thay thế inventory vận hành.

Quét endpoint có thể phát hiện chứng thư mà dịch vụ thực sự trình bày tại một thời điểm. Kết quả cần được đối chiếu với hostname, SNI, cổng, môi trường và tài sản. Chỉ thực hiện quét trên địa chỉ và hệ thống thuộc phạm vi được phép; tránh suy diễn rằng một endpoint không trả chứng thư nghĩa là không có chứng thư được cấu hình ở một vị trí khác.

## 7. Quy trình xây dựng inventory

### Bước 1: Xác định phạm vi

Xác định ứng dụng, domain, subdomain, API, môi trường cloud, mạng nội bộ, cluster, thiết bị và nhà cung cấp cần kiểm kê. Làm rõ có bao gồm chứng thư TLS, mTLS, user/device, CA, code signing và các chứng thư đặc thù khác hay không.

Ghi rõ tổ chức sở hữu CA nào, tin cậy CA bên ngoài nào và dịch vụ nào được nhà cung cấp quản lý. Với phần do nhà cung cấp vận hành, xác định thông tin nào có thể truy cập, ai chịu trách nhiệm gia hạn và cơ chế thông báo sự cố.

### Bước 2: Thu thập từ nguồn có thẩm quyền

Lấy dữ liệu từ CA, cloud certificate manager, gateway, ingress, secret manager, cấu hình máy chủ và service catalog. Ghi nguồn, thời điểm lấy và phạm vi dữ liệu. Không xuất private key để phục vụ kiểm kê; metadata công khai và tham chiếu khóa thường đã đủ cho mục đích inventory.

### Bước 3: Chuẩn hóa và loại trùng

Chuẩn hóa fingerprint, serial, issuer, Subject, SAN, thời gian UTC, tên môi trường và định danh tài sản. Dùng fingerprint để nhận diện cùng một nội dung chứng thư khi dữ liệu đến từ nhiều nguồn. Giữ lại quan hệ giữa một chứng thư và nhiều vị trí triển khai thay vì xóa các bản ghi vị trí như bản trùng.

### Bước 4: Gắn tài sản và chủ sở hữu

Liên kết chứng thư với hostname, service ID, load balancer, API, workload, thiết bị hoặc pipeline. Gán owner có khả năng gia hạn, thay thế, xử lý cảnh báo và xác nhận nhu cầu. Nếu không xác định được owner, ghi trạng thái cần điều tra và chuyển vào quy trình xử lý tài sản mồ côi.

### Bước 5: Đánh giá cấu hình và mức độ quan trọng

Kiểm tra SAN, EKU, Key Usage, issuer, chain, thuật toán, thời hạn, vị trí triển khai và mức phơi lộ của dịch vụ. Xác định chứng thư nào bảo vệ dịch vụ trọng yếu, danh tính đặc quyền hoặc nhiều hệ thống cùng lúc.

### Bước 6: Ghi nhận trạng thái và hành động

Đánh dấu chứng thư đang hoạt động, sắp hết hạn, không hợp lệ, đã thu hồi, đã thay thế, không còn sử dụng hoặc chưa xác minh. Gắn người xử lý và hạn hoàn thành cho phát hiện cần khắc phục.

### Bước 7: Đối chiếu và duy trì

So sánh inventory với các nguồn định kỳ và sau thay đổi kiến trúc. Tìm chứng thư mới chưa đăng ký, chứng thư trong inventory không còn được quan sát, hostname mới, vị trí triển khai chưa biết hoặc thay đổi owner. Ghi lại chênh lệch và quyết định xử lý.

## 8. Quản lý khóa riêng

Chứng thư chứa khóa công khai; khóa riêng tương ứng được dùng để chứng minh quyền kiểm soát danh tính hoặc ký dữ liệu. Ai có khóa riêng có thể thực hiện các thao tác mà hệ thống chấp nhận từ danh tính đó, tùy mục đích chứng thư và chính sách xác minh.

Các nguyên tắc bảo vệ khóa:

- Tạo khóa trong môi trường được kiểm soát và ưu tiên tạo tại nơi sử dụng hoặc trong HSM/KMS khi kiến trúc hỗ trợ.
- Không commit private key vào repository, image, artifact, ticket, tài liệu hoặc log.
- Hạn chế quyền đọc và sử dụng khóa theo danh tính workload hoặc nhóm vận hành được chỉ định.
- Tách quyền quản trị khóa khỏi quyền sử dụng khóa khi phù hợp.
- Dùng mã hóa và cơ chế bảo vệ phù hợp cho keystore; quản lý mật khẩu keystore như secret.
- Theo dõi hoạt động truy cập, xuất, ký và thay đổi chính sách khóa.
- Có quy trình backup, khôi phục, xoay vòng và thu hồi theo yêu cầu của loại khóa.
- Không tái sử dụng một khóa riêng cho nhiều mục đích hoặc nhiều dịch vụ nếu điều đó làm tăng phạm vi ảnh hưởng.

Nếu một chứng thư được triển khai trên nhiều máy chủ bằng cùng một private key, cần biết chính xác các bản sao khóa nằm ở đâu và ai có thể truy cập. Khi một máy chủ bị xâm nhập, nhóm phải đánh giá mọi vị trí dùng chung khóa đó. Với hệ thống có thể hỗ trợ, cấp chứng thư và khóa riêng riêng cho từng workload sẽ giúp giới hạn phạm vi khi một khóa bị lộ.

## 9. Vòng đời chứng thư

Chứng thư có thời hạn hiệu lực. Vòng đời cần bao gồm yêu cầu cấp, phê duyệt, tạo khóa, cấp phát, triển khai, giám sát, gia hạn, thu hồi và đóng hồ sơ.

```mermaid
flowchart TD
    A[Yêu cầu chứng thư] --> B[Xác minh chủ sở hữu và tên]
    B --> C[Tạo khóa và CSR]
    C --> D[CA cấp chứng thư]
    D --> E[Kiểm tra SAN, EKU, chain và thời hạn]
    E --> F[Triển khai và xác minh dịch vụ]
    F --> G[Giám sát và lập lịch gia hạn]
    G -->|Đến kỳ gia hạn| H[Cấp chứng thư mới]
    H --> I[Triển khai, kiểm thử và xác nhận]
    I --> J[Thu hồi hoặc ngừng chứng thư cũ khi phù hợp]
    G -->|Không còn nhu cầu / bị xâm phạm| J
    J --> K[Cập nhật inventory và bằng chứng]
```

### 9.1. Cấp phát

Yêu cầu cấp cần xác định mục đích, tên hoặc danh tính, môi trường, chủ sở hữu, CA/profile phù hợp, thời hạn, vị trí triển khai và cơ chế gia hạn. CA hoặc hệ thống tự động cần xác minh quyền kiểm soát tên hoặc danh tính theo chính sách trước khi cấp.

Không nên cấp chứng thư chỉ vì người yêu cầu có thể tạo CSR. Cần xác minh họ có quyền yêu cầu chứng thư cho hostname, dịch vụ hoặc vai trò đó. Profile cấp phát nên giới hạn SAN, EKU, Key Usage, thời hạn và loại khóa theo mục đích.

### 9.2. Triển khai và xác minh

Sau khi cài chứng thư, kiểm tra dịch vụ thực sự trình bày đúng fingerprint, SAN, chain và thời hạn dự kiến. Kiểm tra trên từng điểm kết thúc, bao gồm listener phụ, endpoint IPv4/IPv6, hostname alias và đường truy cập qua CDN hoặc load balancer nếu có.

Đối với mTLS, kiểm tra cả chứng thư client và server, trust store của hai phía, quy tắc ánh xạ danh tính và quyền sau xác thực. Kết nối TLS thành công không tự chứng minh rằng client đã được cấp quyền nghiệp vụ phù hợp.

### 9.3. Gia hạn và thay thế

Gia hạn nên bắt đầu đủ sớm để có thời gian xử lý lỗi CA, DNS validation, thay đổi cấu hình, phân phối đến nhiều node và kiểm thử. Với chứng thư tự động, cần giám sát cả quá trình cấp mới lẫn việc triển khai thành công; việc CA đã cấp chứng thư mới không có nghĩa dịch vụ đã nạp chứng thư đó.

Khi thay chứng thư, xác minh chuỗi tin cậy và khả năng tương thích của client. Nếu thay CA hoặc intermediate, có thể cần cập nhật trust store trước khi triển khai leaf certificate mới. Theo dõi thời gian chuyển tiếp để tránh gián đoạn do một số node vẫn trình bày chứng thư cũ.

### 9.4. Thu hồi

Thu hồi cần được cân nhắc khi khóa riêng bị lộ, chứng thư cấp sai, danh tính không còn hợp lệ hoặc tài sản ngừng sử dụng theo chính sách. Cơ chế có thể gồm CRL, OCSP hoặc cơ chế thu hồi riêng của nền tảng. Hiệu lực phụ thuộc vào việc client có kiểm tra và xử lý trạng thái thu hồi như thế nào; một số client có thể cache hoặc có hành vi soft-fail khi dịch vụ kiểm tra không sẵn sàng.

Do đó, khi thu hồi chứng thư, không chỉ gửi yêu cầu đến CA. Cần xác định các dịch vụ và client chấp nhận chứng thư đó, triển khai chứng thư thay thế hoặc cấu hình trust mới, cập nhật trust store nếu cần, kiểm tra trạng thái thu hồi ở các điểm liên quan và xác nhận chứng thư cũ không còn được trình bày.

## 10. Theo dõi thời hạn và cấu hình

Theo dõi ngày hết hạn là yêu cầu tối thiểu, nhưng inventory tốt cần theo dõi cả thay đổi và cấu hình.

Các cảnh báo nên bao gồm:

- Chứng thư sẽ hết hạn trong các ngưỡng thời gian do tổ chức quy định.
- Chứng thư đã hết hạn nhưng vẫn được trình bày hoặc được tham chiếu trong cấu hình.
- Chứng thư mới được phát hiện nhưng chưa có owner hoặc chưa có bản ghi.
- Fingerprint trên endpoint thay đổi ngoài lịch triển khai.
- SAN không khớp hostname được sử dụng hoặc có tên ngoài phạm vi dự kiến.
- Issuer hoặc chain thay đổi ngoài kế hoạch.
- Thuật toán, tham số khóa, Key Usage hoặc EKU không đáp ứng baseline.
- Chứng thư wildcard hoặc chứng thư dùng chung xuất hiện ở nhiều vị trí hơn dự kiến.
- Chứng thư đã thu hồi vẫn được sử dụng hoặc còn được chấp nhận ở một số client.
- Khóa riêng hoặc keystore bị truy cập, xuất hoặc thay đổi bất thường.

Ngưỡng cảnh báo cần tính đến thời gian cấp, triển khai và kiểm thử. Ví dụ, một chứng thư dùng cho nhiều node hoặc thiết bị có thể cần thời gian gia hạn dài hơn một chứng thư tự động được quản lý tập trung. Mỗi cảnh báo cần có owner, hướng xử lý và đường escalations nếu gần hết hạn mà chưa được thay thế.

## 11. Đánh giá mức độ ưu tiên của chứng thư

Không phải mọi chứng thư đều có cùng mức độ quan trọng. Có thể ưu tiên theo các yếu tố:

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Phơi lộ | Chứng thư bảo vệ dịch vụ Internet-facing, mạng nội bộ hay thiết bị giới hạn? |
| Giá trị dịch vụ | Nếu chứng thư lỗi hoặc hết hạn, chức năng kinh doanh nào bị gián đoạn? |
| Phạm vi sử dụng | Một chứng thư/khóa được dùng ở một node hay nhiều dịch vụ, tenant và môi trường? |
| Quyền danh tính | Chứng thư đại diện danh tính server, client, workload, thiết bị hay CA? |
| Dữ liệu và quyền phía sau | Kết nối được bảo vệ cho phép truy cập dữ liệu hoặc thao tác nào? |
| Khả năng thay thế | Có thể cấp và triển khai chứng thư mới nhanh chóng không? |
| Phát hiện | Có theo dõi expiry, fingerprint, issuer, thu hồi và truy cập khóa không? |

Chứng thư của root/intermediate CA, code signing, identity provider, API gateway công khai hoặc workload có quyền cao thường cần mức kiểm soát chặt vì phạm vi ảnh hưởng lớn. Chứng thư của một endpoint thử nghiệm có thể ít quan trọng hơn, nhưng vẫn cần quản lý để tránh bị dùng làm điểm tin cậy ngoài dự kiến.

## 12. Ví dụ: kiểm kê chứng thư cho API công khai và microservices

Giả sử một nền tảng có `api.example.com` đi qua public load balancer, các microservice giao tiếp bằng mTLS và một số workload chạy trong Kubernetes.

Nhóm kiểm kê phát hiện:

| Chứng thư | Vị trí | Mục đích | Chủ sở hữu | Hành động |
|---|---|---|---|---|
| Public TLS leaf | Public load balancer | Xác thực `api.example.com` | API platform | Theo dõi expiry, SAN và gia hạn tự động |
| Internal CA intermediate | PKI service | Cấp chứng thư workload | Security/PKI team | Bảo vệ khóa CA và rà soát profile cấp phát |
| Workload certificate | Kubernetes service mesh | mTLS giữa Orders và Payments | Platform team | Theo dõi rotation và danh tính workload |
| Client certificate | Batch integration | Xác thực kết nối đến đối tác | Integration team | Rà soát quyền, owner và lịch thay thế với đối tác |

Trong quá trình đối chiếu, nhóm thấy public load balancer đã được gia hạn nhưng một ingress phụ vẫn trình bày fingerprint cũ. Inventory cho phép xác định ingress đó thuộc cluster nào và nhóm nào chịu trách nhiệm. Nhóm kiểm tra cấu hình, cập nhật chứng thư, xác minh chain và hostname trên endpoint, sau đó đánh dấu vị trí triển khai đã đồng bộ.

Ở luồng mTLS, một workload certificate sắp hết hạn. Nhóm xác minh cơ chế cấp tự động, quyền của service identity và trust bundle trên cả hai dịch vụ. Sau khi rotation, nhóm kiểm tra cả hai phía đã chấp nhận chứng thư mới và chứng thư cũ không còn được dùng. Nhờ gắn chứng thư với service ID và namespace, việc tìm phạm vi thay đổi rõ ràng hơn so với chỉ tìm file trong cluster.

## 13. Ứng phó khi chứng thư hoặc khóa bị xâm phạm

Dấu hiệu cần điều tra có thể gồm khóa riêng xuất hiện trong repository hoặc log, fingerprint thay đổi không rõ lý do, chứng thư mới được cấp cho hostname lạ, CA cấp chứng thư ngoài profile, hoặc hoạt động ký bất thường.

Quy trình phản ứng nên bao gồm:

1. Xác định fingerprint, serial, issuer, SAN, mục đích và các vị trí triển khai của chứng thư liên quan.
2. Xác định khóa riêng có khả năng bị lộ hay chỉ chứng thư công khai bị sao chép; đánh giá nơi khóa được lưu và các danh tính có quyền sử dụng.
3. Xác định dịch vụ, client, workload, thiết bị và đối tác đang tin cậy chứng thư hoặc CA liên quan.
4. Phối hợp với CA/PKI owner để thu hồi chứng thư hoặc vô hiệu hóa danh tính/khóa theo quy trình.
5. Tạo khóa và chứng thư thay thế theo nguồn đã được xác minh; tránh tái sử dụng khóa nghi bị lộ.
6. Cập nhật cấu hình, trust store và triển khai thay thế trên tất cả vị trí liên quan.
7. Kiểm tra endpoint, chain, trạng thái thu hồi và hành vi client sau khi thay thế.
8. Bảo toàn log, hồ sơ cấp phát, truy cập secret và bằng chứng để điều tra nguyên nhân.
9. Cập nhật inventory, ghi nhận tác động và xử lý các bản sao hoặc chứng thư còn sót.

Nếu CA hoặc khóa intermediate bị xâm phạm, phạm vi ảnh hưởng có thể rộng hơn một chứng thư leaf. Cần phối hợp với người quản lý PKI để đánh giá chứng thư đã cấp từ CA đó, quyết định thay intermediate hoặc trust anchor và triển khai kế hoạch cập nhật trust store. Đây là thay đổi có thể ảnh hưởng nhiều dịch vụ nên cần quản lý theo quy trình sự cố và thay đổi khẩn cấp của tổ chức.

## 14. Tự động hóa và chỉ số vận hành

Tự động hóa giúp inventory theo kịp chứng thư ngắn hạn, workload động và thay đổi thường xuyên. Có thể kết nối dữ liệu từ CA, cloud certificate manager, ingress, load balancer, secret manager và endpoint scanner vào một danh mục chung.

Các hoạt động có thể tự động hóa:

- Khám phá chứng thư mới và phát hiện fingerprint chưa có trong inventory.
- Chuẩn hóa metadata, tính ngày còn hiệu lực và tạo cảnh báo.
- Đối chiếu SAN với hostname và tài sản đã đăng ký.
- Kiểm tra cấu hình chain, EKU, thuật toán và thời hạn theo baseline.
- Tạo yêu cầu gia hạn hoặc kích hoạt quy trình cấp mới.
- Theo dõi chứng thư đã cấp nhưng chưa được triển khai hoặc chứng thư cũ còn được trình bày.
- Ghi nhận trạng thái thu hồi và các vị trí đã thay thế.
- Phát hiện owner không hợp lệ hoặc bản ghi chưa được xác minh trong chu kỳ.

Một số chỉ số có thể theo dõi:

- Tỷ lệ chứng thư đang hoạt động có owner và service ID hợp lệ.
- Số chứng thư sắp hết hạn theo các ngưỡng thời gian.
- Số chứng thư hết hạn vẫn đang được trình bày trên endpoint.
- Số fingerprint mới chưa được giải thích hoặc chưa có trong inventory.
- Tỷ lệ chứng thư quan trọng được gia hạn và xác minh triển khai tự động.
- Số chứng thư không rõ owner, không rõ vị trí hoặc không còn mục đích sử dụng.
- Thời gian trung bình để thay thế chứng thư sau khi phát hiện sự cố.
- Số trường hợp private key được lưu ngoài hệ thống quản lý khóa được phê duyệt.

Chỉ số cần phân biệt giữa chứng thư đã cấp, chứng thư đang hoạt động và chứng thư thực sự được endpoint trình bày. Nếu chỉ đếm số chứng thư trong CA, nhóm có thể bỏ sót chứng thư được nhập thủ công hoặc vẫn đang chạy ở một thiết bị chưa được quản lý.

## 15. Những sai lầm thường gặp

- **Chỉ kiểm kê chứng thư công khai:** bỏ qua mTLS, chứng thư nội bộ, thiết bị, CA và chứng thư ký mã.
- **Chỉ theo dõi ngày hết hạn:** bỏ qua SAN, chain, EKU, thuật toán, fingerprint, vị trí triển khai và trạng thái thu hồi.
- **Coi chứng thư và khóa riêng là một:** chứng thư thường có thể chia sẻ để xác minh; khóa riêng phải được bảo vệ và kiểm soát truy cập.
- **Gom mọi chứng thư cùng hostname thành một bản ghi:** có thể che khuất nhiều fingerprint, khóa, CA hoặc vị trí triển khai khác nhau.
- **Tin CT logs là danh mục đầy đủ:** CT hỗ trợ khám phá chứng thư công khai nhưng không bao phủ PKI nội bộ hoặc mọi điểm triển khai.
- **Cho rằng CA đã gia hạn là dịch vụ đã cập nhật:** chứng thư mới có thể chưa được phân phối hoặc nạp vào tất cả node.
- **Thu hồi nhưng không thay thế và xác minh:** một số client có thể chưa nhận trạng thái thu hồi hoặc vẫn trình bày chứng thư cũ.
- **Dùng một wildcard hoặc khóa chung quá rộng:** một sự cố có thể ảnh hưởng nhiều hostname và dịch vụ.
- **Không quản lý CA nội bộ:** khóa root/intermediate và profile cấp phát có thể tạo phạm vi ảnh hưởng rất lớn.
- **Không gỡ chứng thư khi tài sản ngừng hoạt động:** chứng thư, trust relationship và quyền liên quan vẫn có thể tồn tại.

## 16. Checklist certificate inventory

- [ ] Đã xác định phạm vi chứng thư công khai, nội bộ, client, workload, thiết bị, CA và ký mã chưa?
- [ ] Mỗi chứng thư có fingerprint, serial, Subject, SAN, issuer, chain và thời hạn chưa?
- [ ] Đã ghi Key Usage, EKU, thuật toán và profile cấp phát chưa?
- [ ] Đã liên kết chứng thư với Asset ID, hostname, service ID, môi trường và vị trí triển khai chưa?
- [ ] Đã có owner và nhóm vận hành chịu trách nhiệm gia hạn, thay thế và thu hồi chưa?
- [ ] Khóa riêng có được quản lý qua secret manager, HSM/KMS hoặc cơ chế được phê duyệt không?
- [ ] Đã phát hiện chứng thư qua CA, cloud manager, gateway, ingress, secret store và nguồn quan sát phù hợp chưa?
- [ ] Đã theo dõi expiry, SAN, chain, fingerprint, issuer và trạng thái thu hồi chưa?
- [ ] Quy trình gia hạn có xác minh dịch vụ thực sự nạp chứng thư mới trên mọi vị trí không?
- [ ] Có quy trình thu hồi, thay khóa, cập nhật trust store và xử lý chứng thư bị xâm phạm không?
- [ ] Đã rà soát chứng thư mồ côi, wildcard và khóa dùng chung chưa?
- [ ] Inventory có nguồn dữ liệu, thời điểm xác minh và lịch rà soát rõ ràng không?

## Kết luận

Certificate inventory giúp tổ chức biết những chứng thư nào đang tạo niềm tin giữa ứng dụng, API, workload, thiết bị và dịch vụ bên ngoài. Khi ghi nhận đầy đủ metadata, liên kết chứng thư với tài sản và chủ sở hữu, bảo vệ khóa riêng, theo dõi chuỗi tin cậy và tự động hóa vòng đời, đội ngũ có thể giảm nguy cơ gián đoạn do hết hạn, phát hiện cấu hình hoặc cấp phát bất thường và giới hạn tác động khi chứng thư hay khóa bị xâm phạm.
