# Kiểm chứng luân chuyển thông tin xác thực không gây gián đoạn ngoài dự kiến

Luân chuyển thông tin xác thực (credential rotation) là hoạt động thay thế mật khẩu, API key, token signing key, chứng thư hoặc thông tin xác thực khác theo chu kỳ hay khi có sự kiện bảo mật. Đây là việc cần thiết để giảm thời gian một credential bị lộ có thể bị lợi dụng, đáp ứng chính sách bảo mật và duy trì khả năng kiểm soát quyền truy cập. Tuy nhiên, một lần rotation được thực hiện thiếu phối hợp có thể làm dịch vụ mất kết nối database, API từ chối request, worker không xử lý được message hoặc các instance xác minh token không thống nhất.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, đánh giá mức sẵn sàng vận hành bao gồm quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố. Kiểm chứng credential rotation là một phần của readiness vì đội ngũ phải chứng minh rằng thông tin xác thực có thể được thay đổi, phân phối tới đúng consumer, kích hoạt, xác minh và thu hồi an toàn mà không gây gián đoạn ngoài dự kiến.

Bài học này hướng dẫn cách lập inventory credential, chọn chiến lược rotation theo loại credential, quản lý giai đoạn hiệu lực chồng lấp, cập nhật consumer, kiểm soát connection pool và cache, thiết kế rollback, kiểm thử, giám sát và chuẩn bị bằng chứng cho Operational Readiness Review (ORR). Các ví dụ chỉ dùng placeholder; không đưa secret thật vào tài liệu, ticket, log hoặc sơ đồ.

## 1. Rotation là một thay đổi vận hành có rủi ro

Credential thường được dùng bởi nhiều thành phần cùng lúc. Một API key có thể được cấu hình trong nhiều replica, worker, job định kỳ và công cụ hỗ trợ. Một chứng thư có thể được dùng bởi load balancer, ingress, service mesh và client. Một khóa ký token có thể được dùng để ký ở một service nhưng được cache hoặc phân phối tới nhiều verifier.

Nếu chỉ đổi giá trị ở secret store mà không cập nhật tất cả consumer, một phần hệ thống có thể tiếp tục dùng credential cũ. Nếu thu hồi credential cũ trước khi consumer mới hoạt động, dịch vụ có thể mất khả năng xác thực. Ngược lại, nếu giữ credential cũ quá lâu, thời gian rủi ro khi credential bị lộ cũng kéo dài.

Các tình huống thường gặp:

- Database password đã đổi nhưng connection pool vẫn tạo kết nối mới bằng mật khẩu cũ.
- Một số pod đã nhận secret mới, một số pod vẫn giữ giá trị cũ do không reload hoặc restart.
- API key mới đã được phát hành nhưng chưa được cấp quyền tương đương credential cũ.
- JWT signer chuyển sang key mới trong khi verifier chưa nhận public key mới.
- Certificate mới đã được cài nhưng client chưa tin CA mới hoặc hostname/SAN không khớp.
- Secret manager không khả dụng trong lúc workload khởi động lại, khiến instance không thể lấy credential.
- Credential cũ bị revoke ngay sau khi cập nhật secret, trong khi các consumer chưa hoàn tất quá trình chuyển đổi.

Một rotation an toàn phải xử lý cả vòng đời credential và hành vi của consumer. Việc “đã đổi secret trong secret manager” chưa chứng minh rằng dịch vụ đã chuyển sang credential mới.

## 2. Phân biệt secret, credential, key và certificate

Các khái niệm này liên quan nhưng có vai trò khác nhau:

- **Secret:** dữ liệu nhạy cảm cần bảo vệ, ví dụ mật khẩu, token, API key, private key hoặc connection string có chứa thông tin xác thực.
- **Credential:** thông tin được dùng để chứng minh danh tính hoặc quyền truy cập, ví dụ username/password, API key, client secret hoặc certificate.
- **Cryptographic key:** khóa dùng cho mã hóa, giải mã, ký hoặc xác minh chữ ký; có thể là symmetric key hoặc cặp public/private key.
- **Certificate:** chứng thư số gắn danh tính với public key, được CA ký và có thời hạn hiệu lực.
- **Access token:** credential thường có thời hạn ngắn, được cấp sau một quá trình xác thực hoặc ủy quyền.
- **Refresh token:** credential cho phép xin access token mới; thường có vòng đời dài và cần bảo vệ chặt chẽ.

Rotation có thể thay một credential bằng credential mới, thay khóa mã hóa, thay cặp khóa ký hoặc gia hạn chứng thư. Các loại này có cơ chế chuyển đổi khác nhau. Không nên dùng một quy trình chung mà bỏ qua khả năng xác minh đồng thời credential cũ và mới.

### Rotation, renewal và revocation

| Hoạt động | Mục tiêu | Ví dụ |
|---|---|---|
| Rotation | Thay credential đang dùng bằng credential mới | Phát hành API key mới và chuyển consumer sang dùng |
| Renewal | Gia hạn hoặc cấp lại chứng thư/credential trước khi hết hạn | Cấp certificate mới cùng danh tính và mục đích |
| Revocation | Vô hiệu hóa credential hoặc chứng thư đã cấp | Thu hồi API key bị lộ hoặc certificate không còn tin cậy |
| Expiration | Credential hết hiệu lực theo thời hạn | Access token hết hạn sau thời gian đã định |

Rotation theo lịch giúp giảm rủi ro tồn tại lâu dài; rotation khẩn cấp thường được kích hoạt khi nghi ngờ lộ lọt. Trong trường hợp khẩn cấp, ưu tiên có thể chuyển sang thu hồi nhanh, nhưng cần đánh giá tác động tới các consumer và chuẩn bị biện pháp giảm thiểu phù hợp.

## 3. Lập inventory và xác định owner

Không thể chứng minh rotation an toàn nếu không biết credential nào tồn tại, ai sử dụng và được lưu ở đâu. Hãy lập inventory theo dịch vụ, môi trường và chức năng.

### Trường thông tin cần ghi

| Trường | Nội dung |
|---|---|
| Credential ID/reference | Tên định danh hoặc secret reference, không ghi giá trị secret |
| Loại | Database password, API key, client secret, certificate, signing key... |
| Mục đích | Chức năng hoặc kết nối được credential bảo vệ |
| Issuer/authority | Hệ thống phát hành hoặc quản lý credential |
| Secret store | Vault/secret manager hoặc cơ chế lưu trữ được phê duyệt |
| Consumer | Service, pod, VM, worker, job, pipeline hoặc người dùng máy |
| Môi trường | Development, staging, production hoặc DR |
| Owner | Nhóm chịu trách nhiệm credential và nhóm sở hữu consumer |
| Quyền | Scope, role, resource và mức quyền được cấp |
| Hiệu lực | Ngày phát hành, ngày hết hạn, rotation interval nếu có |
| Cách cập nhật | Dynamic reload, file mount, environment, API fetch hoặc restart |
| Cache/session | Token TTL, connection pool, session hoặc cache giữ credential |
| Rotation method | Overlap, dual credential, rolling switch hoặc phương pháp khác |
| Rollback/recovery | Điều kiện giữ credential cũ, phương án cấp lại và người phê duyệt |
| Bằng chứng | Rotation test, audit log, alert và ngày xác minh |

### Tìm tất cả consumer

Consumer không chỉ là ứng dụng production. Hãy rà soát:

- Các replica, pod, VM và worker của service.
- Scheduled job, batch process và serverless function.
- CI/CD pipeline, deployment controller và automation.
- Công cụ quản trị, script vận hành và tác vụ hỗ trợ.
- Hệ thống bên thứ ba được cấp API key hoặc client credential.
- Các region, cluster, môi trường DR và tài khoản phụ.
- Client hoặc verifier cache public key/certificate metadata.

Một credential có thể còn được dùng bởi một job ít chạy hoặc một môi trường DR chỉ kích hoạt khi sự cố. Nếu bỏ sót, rotation có thể chỉ lộ lỗi khi job chạy lại hoặc khi cần failover.

### Quyền sở hữu và phân tách trách nhiệm

Mỗi credential cần có owner chịu trách nhiệm về mục đích và vòng đời. Nhóm phát hành credential, nhóm cập nhật consumer và người phê duyệt thu hồi có thể khác nhau.

Nên xác định rõ:

- Ai yêu cầu rotation và lý do.
- Ai có quyền phát hành credential mới.
- Ai cập nhật từng consumer.
- Ai xác minh chức năng sau chuyển đổi.
- Ai phê duyệt thu hồi credential cũ.
- Ai xử lý khi rotation thất bại ngoài giờ.

Không để credential quan trọng chỉ có một người biết cách xoay vòng hoặc một nhóm không có lịch trực.

## 4. Nguyên tắc thiết kế rotation không gián đoạn

Chiến lược phổ biến là tạo credential mới, cho phép credential cũ và mới cùng hợp lệ trong một khoảng chuyển tiếp, cập nhật consumer theo từng đợt, xác minh toàn bộ lưu lượng đã dùng credential mới rồi mới thu hồi credential cũ.

~~~mermaid
flowchart TD
    A[Inventory và xác định consumer] --> B[Phát hành credential mới]
    B --> C[Thiết lập giai đoạn overlap]
    C --> D[Phân phối credential mới]
    D --> E[Chuyển consumer theo đợt]
    E --> F[Kiểm tra xác thực và chức năng]
    F --> G{Tất cả consumer đã chuyển?}
    G -- Chưa --> E
    G -- Có --> H[Theo dõi ổn định và xác nhận owner]
    H --> I[Thu hồi credential cũ]
    I --> J[Kiểm tra hậu rotation và đóng change]
~~~

### Giai đoạn overlap

Overlap là khoảng thời gian credential cũ và mới cùng được chấp nhận. Nó giúp consumer chuyển đổi theo từng đợt mà không cần mọi instance thay đổi cùng một thời điểm.

Khoảng overlap cần đủ dài để bao phủ:

- Thời gian phát hành và phân phối secret.
- Thời gian reload hoặc restart consumer.
- Thời gian rollout qua tất cả replica, region và môi trường cần thiết.
- TTL của token hoặc cache liên quan.
- Thời gian tồn tại của connection/session cũ nếu chúng vẫn phụ thuộc credential.
- Độ trễ đồng bộ giữa các verifier hoặc node.
- Khoảng thời gian xác minh và xử lý retry.

Không chọn overlap tùy ý hoặc giữ credential cũ vô thời hạn. Ghi rõ thời điểm bắt đầu, điều kiện kết thúc, owner và tiêu chí thu hồi. Với credential bị nghi ngờ lộ, thời gian overlap cần được cân nhắc cùng mức độ rủi ro; có thể cần thu hồi sớm hơn và chấp nhận biện pháp giảm thiểu có kiểm soát.

### Chuyển đổi theo đợt

Thay vì cập nhật tất cả consumer cùng lúc, có thể:

1. Cập nhật một consumer canary hoặc một nhóm nhỏ.
2. Xác minh authentication success, error rate, latency và chức năng nghiệp vụ.
3. Mở rộng sang nhóm tiếp theo.
4. Kiểm tra tất cả region, worker, job và DR consumer.
5. Chỉ thu hồi credential cũ sau khi xác nhận không còn consumer hợp lệ sử dụng nó.

Rolling rotation giảm blast radius nhưng đòi hỏi credential cũ vẫn hợp lệ trong thời gian chuyển đổi. Với hệ thống không hỗ trợ hai credential đồng thời, cần chọn một chiến lược khác hoặc thiết kế lại cơ chế xác thực.

## 5. Chọn chiến lược theo loại credential

### Database username/password

Một số database hoặc tài khoản chỉ có một mật khẩu hiện hành. Nếu đổi mật khẩu ngay trên cùng một user, các instance chưa reload sẽ không thể mở kết nối mới. Có thể dùng một trong các phương án:

- Tạo user mới với quyền tương đương tối thiểu, chuyển từng consumer sang user mới, xác minh rồi khóa user cũ.
- Dùng hai tài khoản luân phiên nếu nền tảng và chính sách cho phép.
- Dùng secret provider hoặc IAM/database authentication có token ngắn hạn để giảm phụ thuộc vào mật khẩu tĩnh.

Khi chuyển đổi, cần xử lý connection pool. Kết nối đang mở có thể tiếp tục hoạt động dù password đã đổi, trong khi kết nối mới thất bại. Vì vậy, kiểm tra một query trên connection cũ chưa chứng minh consumer đã dùng credential mới. Cần tạo kết nối mới sau reload và xác minh pool không còn mở connection bằng credential cũ.

Không thu hồi user cũ khi còn transaction, job hoặc instance đang phụ thuộc. Đồng thời không để user mới có quyền rộng hơn cần thiết chỉ để rotation thuận tiện.

### API key và client secret

Nếu provider hỗ trợ nhiều key hoạt động đồng thời:

1. Tạo key mới với scope cần thiết.
2. Lưu key mới vào secret manager.
3. Chuyển một nhóm consumer sang key mới.
4. Xác minh request thành công và audit log ghi nhận đúng key/client identity.
5. Chuyển hết consumer, sau đó revoke key cũ.

Nếu provider chỉ cho phép một key, cần xác minh liệu có cơ chế tạo credential thay thế, client phụ hoặc quy trình cập nhật đồng thời. Nếu không có overlap, phải thiết kế một cửa sổ thay đổi được kiểm soát, chuẩn bị rollback và thông báo các bên liên quan theo quy trình.

### Signing key và verification key

Với chữ ký bất đối xứng, signer dùng private key để ký còn verifier dùng public key để xác minh. Một cách chuyển đổi thường dùng:

- Phát hành cặp khóa mới.
- Công bố public key mới tới verifier trước khi signer bắt đầu dùng private key mới.
- Cho verifier chấp nhận cả key ID cũ và mới trong thời gian chuyển tiếp.
- Chuyển signer sang khóa mới và ghi nhận key ID trong token/header.
- Chờ token cũ hết TTL và hết khoảng clock skew/cache phù hợp.
- Loại bỏ public key cũ khi không còn token hợp lệ cần xác minh.

Với HMAC/shared secret, cả signer và verifier đều cần cùng secret. Cần cơ chế overlap hoặc versioned key identifier nếu hệ thống hỗ trợ. Không được giả định có thể chỉ cập nhật signer trước mà verifier vẫn xác minh được.

### TLS certificate

Gia hạn certificate cần xem cả server và client:

- Certificate mới có hostname/SAN, chain và thời hạn phù hợp không?
- Client có trust CA phát hành mới không?
- Nếu CA thay đổi, trust bundle mới đã được phân phối trước khi leaf certificate mới được cài chưa?
- Load balancer, ingress, service mesh và workload có reload certificate mà không gián đoạn không?
- Connection đang mở có cần tái handshake hoặc drain không?
- Có cảnh báo trước ngày hết hạn và xác minh certificate sau triển khai không?

Nếu thay CA, thường cần giai đoạn tin cậy đồng thời CA cũ và mới trước khi chuyển leaf certificate, sau đó mới bỏ CA cũ khi không còn endpoint dùng chain cũ. Trình tự chính xác phụ thuộc mô hình PKI.

### Cloud credential và workload identity

Ưu tiên workload identity hoặc credential ngắn hạn khi nền tảng hỗ trợ, vì giảm nhu cầu phân phối secret dài hạn. Tuy nhiên, cần kiểm tra:

- Token có được refresh trước khi hết hạn không?
- Clock skew có ảnh hưởng xác thực không?
- Metadata/identity endpoint có sẵn trong môi trường và region DR không?
- Permission policy mới đã được áp dụng cho đúng service identity chưa?
- Consumer xử lý token refresh thất bại và retry ra sao?

Credential ngắn hạn không loại bỏ nhu cầu readiness; nó chuyển trọng tâm từ rotation thủ công sang khả năng cấp, refresh và xác minh danh tính liên tục.

## 6. Cập nhật consumer và xác minh secret được nạp

Secret store có thể đã chứa giá trị mới nhưng process vẫn đang dùng bản cũ. Cách phân phối secret quyết định consumer nhận bản cập nhật như thế nào.

### Các cách phân phối phổ biến

| Cách phân phối | Hành vi thường gặp | Điều cần xác minh |
|---|---|---|
| Environment variable | Giá trị thường được chụp tại thời điểm process start | Cần restart/rollout hay runtime có cơ chế cập nhật riêng? |
| File mount/volume | File có thể được cập nhật hoặc thay symlink theo nền tảng | Ứng dụng có đọc lại file hay chỉ đọc một lần khi start? |
| Secret API fetch | Ứng dụng chủ động lấy secret từ secret manager | Cache TTL, refresh, retry và quyền truy cập |
| Sidecar/agent | Agent lấy secret rồi ghi file hoặc gửi qua IPC | Ứng dụng có reload sau khi agent cập nhật không? |
| Dynamic credential | Credential được cấp theo yêu cầu và có lease/TTL | Renew, revoke, lease expiry và xử lý khi cấp mới thất bại |

Không mặc định rằng cập nhật secret trong nền tảng sẽ tự cập nhật biến môi trường hoặc cấu hình đã nạp vào process.

### Reload và restart

Có ba cách phổ biến:

- **Hot reload:** ứng dụng nhận tín hiệu hoặc theo dõi file/API và nạp credential mới mà không restart.
- **Rolling restart:** tạo instance mới với credential mới, đưa vào ready rồi loại instance cũ.
- **Coordinated restart:** dừng nhận traffic, drain công việc và restart theo thứ tự có kiểm soát.

Hot reload giảm gián đoạn nhưng cần bảo đảm cập nhật nguyên tử. Ứng dụng không nên đọc một phần file cũ và một phần file mới hoặc thay đổi credential giữa một transaction. Rolling restart cần đủ capacity để duy trì SLO trong lúc thay instance. Coordinated restart cần xác định thời gian drain và trạng thái của request/message đang xử lý.

### Connection pool và session

Credential có thể chỉ được kiểm tra khi tạo connection hoặc session mới. Sau khi rotation:

- Connection cũ có thể vẫn hoạt động đến khi đóng.
- Connection mới có thể thất bại nếu pool chưa nhận secret mới.
- Pool có thể tiếp tục tái sử dụng connection cũ, khiến kiểm tra đơn giản không phát hiện lỗi.
- Session hoặc token cache có thể tiếp tục sử dụng credential cũ đến khi hết hạn.

Cần có cách làm mới pool an toàn: tạo pool mới bằng credential mới, kiểm tra kết nối, chuyển traffic, drain pool cũ rồi đóng. Với thư viện không hỗ trợ pool song song, cần lập kế hoạch restart hoặc giảm traffic phù hợp.

## 7. Xây dựng trình tự rotation và điều kiện hoàn tất

Một kế hoạch rotation nên có các bước và điều kiện rõ ràng. Ví dụ cho API key có hỗ trợ overlap:

| Giai đoạn | Hành động | Điều kiện để đi tiếp |
|---|---|---|
| Prepare | Xác nhận owner, consumer, scope, secret store và rollback | Inventory đầy đủ, change được phê duyệt |
| Issue | Phát hành credential mới | Key mới hoạt động và có quyền tối thiểu phù hợp |
| Distribute | Lưu secret mới và cấp cho canary consumer | Secret reference/version được phân phối đúng |
| Switch | Chuyển consumer theo đợt | Mỗi đợt qua kiểm tra auth và chức năng |
| Observe | Theo dõi cả consumer mới và cũ | Không có lỗi bất thường; mọi consumer đã chuyển |
| Revoke | Thu hồi credential cũ | Owner xác nhận không còn consumer hợp lệ dùng key cũ |
| Close | Xác minh audit, inventory và runbook | Hồ sơ cập nhật, ngoại lệ đóng, bằng chứng lưu lại |

### Điều kiện hoàn tất không chỉ là request thành công

Nên xác nhận:

- Tất cả consumer trong inventory đã nhận version mới.
- Một kết nối hoặc request mới đã được tạo bằng credential mới.
- Chức năng đầu cuối vẫn đạt SLI/SLO.
- Không còn lỗi xác thực bất thường, retry storm hoặc tăng latency.
- Consumer DR, scheduled job và automation đã được kiểm tra.
- Credential cũ đã được revoke theo kế hoạch.
- Audit log và secret manager xác nhận trạng thái mới.
- Không có secret thật xuất hiện trong log, ticket hoặc tài liệu.

Nếu hệ thống có thể báo cáo credential ID hoặc version mà không tiết lộ secret, hãy dùng thông tin đó để xác minh consumer đã chuyển. Không log giá trị credential hoặc hash dễ bị dùng để suy đoán secret yếu.

## 8. Tính toán overlap, TTL và thời gian chuyển tiếp

Khoảng overlap cần bao phủ thời gian lâu nhất mà một consumer hợp lệ có thể còn dùng credential cũ. Có thể mô hình hóa:

**Overlap tối thiểu ≥ thời gian phân phối + rollout/reload + thời gian sống credential/session/cache + độ trễ đồng bộ + khoảng xác minh**

Đây là cách suy nghĩ để lập kế hoạch, không phải công thức thay thế việc đo đạc. Một số thành phần có thể diễn ra song song; cần dùng thời gian thực tế và tính đến kịch bản xấu nhất phù hợp.

Với JWT hoặc token có chữ ký, verifier có thể cần public key cũ cho đến khi token cuối cùng ký bằng key cũ hết TTL, cộng clock skew và cache propagation. Với database connection, connection đã mở có thể sống lâu hơn thời gian cập nhật secret; cần xác định pool lifetime hoặc chủ động drain. Với certificate, kết nối TLS hiện hữu có thể không bắt tay lại ngay, nên cần kiểm tra cả connection mới và cũ.

Không kéo dài overlap vô hạn. Đặt một thời điểm hoặc điều kiện kết thúc, cảnh báo nếu consumer chưa chuyển trước hạn và escalation nếu credential cũ vẫn được sử dụng.

## 9. Thiết kế rollback và xử lý khi rotation thất bại

Rollback cần được thiết kế trước khi bắt đầu. Khả năng quay lại phụ thuộc credential cũ còn hợp lệ hay đã bị revoke.

### Trước khi thu hồi credential cũ

Nếu credential cũ vẫn hợp lệ:

- Dừng rollout consumer mới.
- Giữ hoặc chuyển consumer về credential cũ theo quy trình đã thử nghiệm.
- Kiểm tra quyền và trạng thái của credential cũ.
- Xác định nguyên nhân credential mới không hoạt động.
- Không phát tán giá trị secret qua kênh không an toàn để khắc phục.
- Ghi lại consumer nào đã chuyển và consumer nào chưa.

### Sau khi thu hồi credential cũ

Sau revocation, không được giả định có thể rollback bằng cách bật lại credential cũ. Cần có phương án:

- Phát hành credential thay thế mới.
- Khôi phục quyền hoặc cấu hình qua quy trình có phê duyệt.
- Cập nhật consumer theo đợt và xác minh lại.
- Dùng degraded mode hoặc tạm dừng chức năng phụ thuộc nếu không thể xác thực an toàn.
- Kích hoạt quy trình incident nếu ảnh hưởng người dùng hoặc có nghi ngờ lộ lọt.

### Các tình huống thất bại cần diễn tập

| Tình huống | Rủi ro | Cách xử lý cần chuẩn bị |
|---|---|---|
| Secret mới không được phân phối | Consumer tiếp tục dùng credential cũ | Kiểm tra agent, permission, version và retry |
| Một số replica không reload | Lỗi chỉ xảy ra trên một phần traffic | Xác định instance/version, rollout lại có kiểm soát |
| Credential mới thiếu quyền | Request bị 403/permission denied | So sánh scope/role, sửa policy qua approval |
| Pool vẫn dùng connection cũ | Kiểm tra giả thành công nhưng kết nối mới thất bại | Tạo connection mới và drain pool cũ |
| Verifier chưa nhận public key mới | Token ký bằng key mới bị từ chối | Khôi phục key distribution hoặc chuyển signer theo kế hoạch |
| Certificate chain không được tin cậy | TLS handshake failure | Cập nhật trust bundle và xác minh chain |
| Credential cũ bị revoke quá sớm | Consumer chưa chuyển mất quyền truy cập | Phát hành credential thay thế, phục hồi theo incident runbook |
| Secret manager không khả dụng | Instance mới không thể khởi động | Kiểm tra cache/lease hợp lệ và phương án phục hồi đã duyệt |

Không nên giữ một bản secret cũ trong file cục bộ hoặc ticket làm phương án dự phòng. Rollback phải dùng cơ chế secret management được phê duyệt, có audit và kiểm soát truy cập.

## 10. Kiểm thử rotation trước production

Rotation cần được thử nghiệm trong môi trường phù hợp, với cùng cơ chế phân phối và reload như production. Một thử nghiệm chỉ đổi giá trị trong secret store mà không kiểm tra consumer không đủ.

### Kịch bản kiểm thử

- Phát hành credential mới và xác minh credential cũ/mới cùng hoạt động trong overlap.
- Chuyển một consumer canary và xác minh request hoặc connection mới.
- Rollout nhiều replica trong khi duy trì traffic.
- Cập nhật secret khi có worker đang xử lý message.
- Restart instance trong lúc rotation đang diễn ra.
- Mô phỏng secret manager chậm hoặc tạm thời không khả dụng.
- Mô phỏng credential mới sai scope hoặc bị từ chối.
- Xác minh connection pool tạo kết nối mới bằng credential mới.
- Xác minh token cũ và mới được verifier xử lý đúng trong khoảng overlap.
- Kiểm tra certificate mới với client và trust store thực tế.
- Thu hồi credential cũ và xác minh không còn consumer phụ thuộc.
- Kiểm tra consumer ở region DR, job định kỳ và automation.

Không thử revoke credential production hoặc tạo outage thật chỉ để chứng minh quy trình nếu chưa có phê duyệt, phạm vi và kế hoạch phục hồi. Dùng staging, test tenant, credential thử nghiệm hoặc canary được kiểm soát.

### Tiêu chí kiểm thử

Đặt tiêu chí trước khi chạy:

- Authentication success rate không giảm vượt ngưỡng đã duyệt.
- Tỷ lệ lỗi 401/403 hoặc TLS handshake failure không tăng bất thường.
- Latency, throughput và queue lag vẫn trong mục tiêu.
- Không có gián đoạn vượt error budget hoặc SLO cho phép.
- Tất cả consumer dự kiến đã nạp version mới.
- Rollback được thực hiện trong thời gian mục tiêu.
- Credential cũ bị revoke đúng lúc và không còn request hợp lệ sử dụng nó.
- Audit log xác nhận các hành động phát hành, phân phối và thu hồi.

## 11. Quan sát và cảnh báo trong quá trình rotation

Theo dõi cả tín hiệu bảo mật lẫn tín hiệu trải nghiệm người dùng. Một rotation có thể không tạo lỗi xác thực ngay nhưng làm connection pool tăng chờ, worker retry nhiều hơn hoặc queue backlog tăng.

### Metric và log cần theo dõi

- Authentication success/failure theo credential ID/version hoặc client identity.
- HTTP 401/403, TLS handshake failure và certificate validation error.
- Database connection creation, pool pending, acquisition timeout và reconnect rate.
- Token refresh failure, token expiry và verifier unknown-key response.
- Secret fetch latency, refresh error và agent synchronization status.
- Số consumer đã nhận version mới và số consumer còn dùng version cũ.
- Queue lag, retry count, dead-letter count và job failure.
- Request latency, error rate, throughput và SLO/error budget.
- Audit event phát hành, cập nhật, truy cập và revoke credential.

Không ghi secret hoặc dữ liệu có thể tái tạo credential vào telemetry. Dùng ID, version, fingerprint được thiết kế an toàn hoặc trạng thái boolean phù hợp.

### Alert có thể hành động

- Tỷ lệ xác thực thất bại tăng sau khi bắt đầu rotation.
- Consumer chưa cập nhật sau thời gian dự kiến.
- Credential cũ vẫn được dùng gần hoặc sau thời điểm thu hồi.
- Certificate sắp hết hạn hoặc client không trust chain mới.
- Secret manager fetch/renew thất bại.
- Database pool không tạo được connection mới.
- Token refresh hoặc key discovery thất bại.
- SLI/SLO của chức năng quan trọng suy giảm trong quá trình rollout.

Mỗi alert cần owner, mức độ nghiêm trọng, điều kiện đóng và runbook. Tránh cảnh báo theo giá trị secret hoặc nội dung nhạy cảm.

## 12. Runbook rotation tham khảo

Runbook nên mô tả một trình tự có thể thực hiện bởi người trực được phân quyền.

1. Xác nhận credential, mục đích, owner, môi trường và lý do rotation.
2. Kiểm tra inventory consumer, dependency và các consumer DR/automation.
3. Xác nhận phương pháp rotation, overlap, rollback và người phê duyệt.
4. Phát hành credential mới qua secret manager hoặc authority được phê duyệt.
5. Xác minh scope, quyền, thời hạn và khả năng sử dụng của credential mới.
6. Phân phối credential mới và chuyển consumer canary.
7. Kiểm tra kết nối mới, request nghiệp vụ, log, metric và SLI/SLO.
8. Mở rộng rollout theo từng đợt; dừng nếu tiêu chí an toàn bị vi phạm.
9. Xác nhận tất cả consumer, region, job và verifier đã chuyển.
10. Theo dõi trong cửa sổ ổn định đã định nghĩa.
11. Thu hồi credential cũ theo phê duyệt.
12. Xác minh credential cũ không còn được chấp nhận và chức năng vẫn hoạt động.
13. Cập nhật inventory, ngày rotation, secret version, audit reference và runbook.
14. Đóng change record hoặc chuyển thành incident nếu có tác động chưa được xử lý.

Runbook cần nêu rõ điều kiện dừng, người có quyền revoke, cách liên hệ owner và phương án khi secret manager hoặc authority phát hành credential gặp sự cố.

## 13. Ví dụ: rotation database credential cho dịch vụ đặt hàng

Giả sử Order API và Order Worker cùng dùng một database account để ghi đơn hàng và cập nhật trạng thái thanh toán. Credential được lưu trong secret manager, nhưng mỗi process chỉ đọc secret khi khởi động. Connection pool giữ kết nối lâu dài.

Nếu nhóm đổi password ngay trên account hiện tại, các instance chưa restart có thể vẫn dùng connection cũ. Khi một instance cần reconnect, nó dùng password cũ và bị từ chối. Sự cố có thể chỉ xuất hiện ở một phần replica hoặc khi tải tăng.

Một kế hoạch an toàn hơn, nếu database và chính sách hỗ trợ, là:

1. Tạo database user mới với quyền tối thiểu tương đương chức năng cần thiết.
2. Cập nhật secret reference/version cho Order API và Order Worker.
3. Triển khai một replica canary, tạo connection mới bằng user mới và chạy kiểm tra đọc/ghi được phê duyệt.
4. Rolling restart các replica còn lại; mỗi instance chỉ nhận traffic khi readiness và connection test đạt.
5. Chuyển worker theo đợt, xác minh consumer có thể xử lý message và commit trạng thái.
6. Theo dõi connection errors, pool wait, query latency, authentication failure và SLI đơn hàng.
7. Xác nhận scheduled job và DR environment cũng đã chuyển.
8. Khi không còn connection hoặc audit activity hợp lệ từ user cũ, phê duyệt khóa user cũ.
9. Theo dõi hậu rotation và cập nhật inventory.

Nếu user mới có lỗi quyền, nhóm có thể dừng rollout trong khi user cũ vẫn hoạt động. Nếu user cũ đã bị khóa, phương án phục hồi phải phát hành hoặc sửa credential mới theo quy trình có kiểm soát. Không mở quyền database rộng hơn để khắc phục nhanh.

## 14. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác nhận quy trình rotation có thể được thực hiện bởi đội ngũ chịu trách nhiệm, với tác động được kiểm soát và có bằng chứng.

| Bằng chứng | Điều cần xác nhận |
|---|---|
| Credential inventory | Loại credential, owner, consumer, secret reference và môi trường |
| Rotation policy | Chu kỳ, trigger khẩn cấp, overlap, TTL và tiêu chí revoke |
| Secret distribution design | Cách cập nhật, reload/restart, versioning và quyền truy cập |
| Consumer coverage | Replica, worker, job, automation, DR và verifier đã được tính đến |
| Rotation test | Kết quả canary, rolling update, connection/token/certificate refresh |
| Rollback plan | Điều kiện dừng, khả năng quay lại trước/sau revoke và người phê duyệt |
| Monitoring/alert | Auth failure, stale consumer, secret refresh, pool và SLI/SLO |
| Runbook | Trình tự, escalation, điều kiện revoke và cách xác minh hoàn tất |
| Audit evidence | Lịch sử phát hành, phân phối, truy cập và thu hồi |
| Ownership | Người chịu trách nhiệm và lịch trực khi rotation ngoài giờ |

### Câu hỏi ORR

- Có inventory đầy đủ credential và tất cả consumer không?
- Credential có owner và nguồn phát hành/quản lý rõ ràng không?
- Cơ chế phân phối có bảo đảm consumer nhận version mới không?
- Ứng dụng có reload secret hay cần restart; điều này đã được kiểm chứng chưa?
- Overlap có đủ cho rollout, token/session TTL, cache và độ trễ đồng bộ không?
- Connection pool, verifier và client certificate có được cập nhật đúng cách không?
- Có thể xác minh request/connection mới đang dùng credential mới không?
- Có tiêu chí dừng và rollback trước khi revoke credential cũ không?
- Ai phê duyệt revocation và xử lý nếu rotation thất bại ngoài giờ?
- Có metric/alert phát hiện consumer cũ, authentication failure và SLO degradation không?
- Rotation đã được thử nghiệm ở môi trường phù hợp và có audit evidence không?

Nếu chưa xác định được consumer hoặc không thể kiểm tra liệu credential mới đã được nạp, không nên coi rotation là hoàn tất. Đây là khoảng trống cần xử lý trước khi bàn giao trách nhiệm vận hành.

## 15. Checklist trước khi bàn giao

Trước khi xác nhận quy trình credential rotation sẵn sàng:

- [ ] Credential inventory bao phủ production, staging, DR, job và automation.
- [ ] Mỗi credential có owner, purpose, issuer, secret reference và consumer.
- [ ] Secret không xuất hiện trong source code, log, ticket hoặc tài liệu.
- [ ] Chiến lược rotation phù hợp loại credential và khả năng overlap.
- [ ] Consumer refresh/reload/restart được mô tả và thử nghiệm.
- [ ] Connection pool, session, token cache và verifier key cache được xem xét.
- [ ] Overlap và TTL dựa trên thời gian phân phối/rollout thực tế.
- [ ] Có canary, staged rollout và tiêu chí dừng.
- [ ] Có rollback trước revoke và phương án cấp lại sau revoke.
- [ ] Metric/alert theo dõi auth failure, stale consumer, pool và SLI/SLO.
- [ ] Runbook nêu rõ người phê duyệt, điều kiện revoke và escalation.
- [ ] Audit log xác nhận phát hành, phân phối và thu hồi.
- [ ] Bằng chứng rotation test gần với phiên bản và cấu hình production.
- [ ] Inventory và ngày rotation được cập nhật sau khi hoàn tất.

## Kết luận

Credential rotation an toàn cần phối hợp vòng đời credential với hành vi của mọi consumer. Đội ngũ phải biết credential được dùng ở đâu, cách phân phối và reload, các cache/session/connection còn giữ giá trị cũ, khoảng overlap cần thiết và điều kiện để thu hồi.

Khi rotation được triển khai theo đợt, xác minh bằng request hoặc connection mới, theo dõi SLI/SLO và có rollback rõ ràng, đội ngũ có thể giảm rủi ro bảo mật mà không tạo gián đoạn ngoài dự kiến. Quy trình, inventory, runbook và bằng chứng kiểm thử cần được duy trì để rotation định kỳ hoặc khẩn cấp đều có thể thực hiện có kiểm soát trong vận hành production.
