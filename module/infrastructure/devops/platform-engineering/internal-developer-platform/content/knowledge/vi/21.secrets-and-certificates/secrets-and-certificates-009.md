# Xử lý sự cố lộ bí mật và phục hồi khả năng truy cập có kiểm soát

Internal Developer Platform (IDP) giúp developer yêu cầu và sử dụng secrets, certificates, database credentials, API tokens, signing keys và workload identities qua các lộ trình chuẩn. Những thông tin này cho phép ứng dụng và automation xác thực với hệ thống khác. Nếu một secret bị đưa vào Git, log, build artifact, ticket hoặc máy cá nhân bị xâm nhập, người không được phép có thể dùng nó để truy cập tài nguyên. Certificate hoặc private key bị lộ còn có thể cho phép giả mạo service, giải mã traffic hoặc ký artifact giả tùy loại khóa và cách sử dụng.

Xử lý sự cố lộ bí mật cần làm hai việc song song: ngăn credential bị lộ tiếp tục được sử dụng và duy trì khả năng hoạt động của các service phụ thuộc vào credential đó. Chỉ xóa dòng secret khỏi file hoặc xóa commit khỏi Git không làm credential mất hiệu lực. Người đã sao chép secret vẫn có thể sử dụng nó cho tới khi secret được revoke, rotate hoặc thay thế ở hệ thống đích.

Trong IDP, quy trình cần kết nối secret manager, identity provider, cloud IAM, CI/CD, Kubernetes, database, certificate authority (CA), service catalog và incident management. Mỗi secret phải có owner, consumer, scope, version và cơ chế thu hồi. Khi có sự cố, nền tảng cần biết secret nào bị ảnh hưởng, hệ thống nào đang dùng nó, thứ tự cập nhật consumer và cách xác minh credential cũ không còn được chấp nhận.

## 1. Nhận diện sự cố lộ bí mật

Sự cố lộ bí mật xảy ra khi credential hoặc khóa nhạy cảm có thể đã được truy cập bởi principal không được phép hoặc xuất hiện ở vị trí không được kiểm soát. Không cần chờ xác nhận có hành vi lạm dụng mới bắt đầu containment. Mức phản ứng phụ thuộc loại secret, phạm vi chia sẻ, thời gian tồn tại và khả năng sử dụng.

Nguồn phát hiện phổ biến:

- Secret scanning phát hiện token hoặc private key trong commit, pull request hay repository.
- Developer báo đã gửi nhầm credential vào chat, ticket hoặc email.
- CI/CD log hoặc build artifact chứa biến môi trường nhạy cảm.
- Cloud provider cảnh báo credential được dùng từ IP, region hoặc principal bất thường.
- Secret manager phát hiện truy cập, export hoặc rotation không mong đợi.
- Certificate transparency hoặc inventory phát hiện certificate được cấp bất thường.
- Workload có hành vi truy cập tài nguyên ngoài baseline.
- Security monitoring phát hiện key, token hoặc certificate xuất hiện trong telemetry.

### 1.1. Phân biệt phát hiện, nghi ngờ và xác nhận

Một secret scanner có thể phát hiện chuỗi giống token nhưng là test fixture hoặc giá trị giả. Ngược lại, credential có thể bị lộ mà không khớp pattern scanner.

Phân loại ban đầu:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Suspected | Có dấu hiệu nhưng chưa xác định secret hợp lệ | Giới hạn truy cập nguồn, xác minh an toàn |
| Confirmed exposure | Secret hợp lệ đã xuất hiện ngoài vị trí được phép | Bắt đầu containment và rotation |
| Confirmed misuse | Có bằng chứng credential đã được dùng trái phép | Kích hoạt incident response mức cao, điều tra phạm vi |
| False positive | Chuỗi không phải credential hợp lệ hoặc đã vô hiệu trước khi lộ | Ghi nhận bằng chứng và đóng cảnh báo theo quy trình |

Không đưa raw secret vào incident ticket để chứng minh phát hiện. Ghi secret identifier, loại credential, vị trí phát hiện, fingerprint an toàn hoặc scanner finding ID. Nếu cần đối chiếu giá trị, thực hiện trong công cụ bảo mật có quyền hạn phù hợp.

### 1.2. Severity theo khả năng và phạm vi ảnh hưởng

Mức độ sự cố phụ thuộc vào:

- Credential có còn hiệu lực không.
- Credential có quyền đọc hay ghi, quyền admin hay quyền ký.
- Tài nguyên và tenant nào có thể bị truy cập.
- Secret có được dùng chung cho nhiều service không.
- Vị trí lộ có public hay chỉ trong phạm vi nội bộ hạn chế.
- Thời gian secret có thể đã bị truy cập.
- Có bằng chứng sử dụng bất thường không.
- Có thể revoke ngay hay cần kế hoạch chuyển đổi consumer.

Ví dụ, một token read-only cho môi trường development có blast radius nhỏ hơn private key của CA hoặc cloud credential có quyền quản trị toàn tổ chức. Tuy nhiên, secret development vẫn cần xử lý vì có thể mở đường truy cập hệ thống nội bộ.

## 2. Các loại bí mật và hệ quả khi bị lộ

Không phải mọi secret có cùng cách thu hồi. IDP cần phân loại theo cơ chế xác thực và hệ thống phát hành credential.

| Loại | Ví dụ | Rủi ro khi bị lộ | Cách vô hiệu hóa chính |
|---|---|---|---|
| User password | Tài khoản database hoặc hệ thống nội bộ | Đăng nhập dưới danh tính người dùng | Reset password, revoke sessions |
| API token | Token truy cập dịch vụ | Gọi API theo scope của token | Revoke token, rotate client credential |
| Cloud access key | Access key của cloud IAM | Truy cập tài nguyên cloud | Disable/delete key, issue replacement |
| Database credential | Username/password hoặc connection secret | Đọc/sửa dữ liệu | Revoke/rotate password hoặc role credential |
| SSH private key | Key đăng nhập host | Truy cập máy chủ | Remove authorized key, revoke certificate |
| TLS private key | Key của server/client certificate | Giả mạo endpoint hoặc client | Reissue certificate, revoke certificate/key |
| Signing key | Code/image/package signing key | Ký artifact hoặc bản phát hành giả | Disable key, chuyển trust sang key mới |
| Encryption key | Data encryption key hoặc key-encryption key | Giải mã dữ liệu được bảo vệ | Rewrap/rotate key, đánh giá dữ liệu đã giải mã |
| CA private key | Root/intermediate CA key | Phát hành certificate giả | Incident CA, thay trust anchor và reissue chain |
| Recovery code | MFA recovery code | Bypass một phần quy trình xác minh | Invalidate code set, re-enroll MFA |

### 2.1. Secret dùng chung và secret theo workload

Secret dùng chung cho nhiều service làm tăng blast radius và khiến rotation phức tạp. IDP nên ưu tiên credential riêng cho từng workload, service và environment. Nếu một token của order-api bị lộ, việc revoke nó không nên làm gián đoạn payment-api.

### 2.2. Secret tĩnh và credential ngắn hạn

Credential tĩnh tồn tại lâu và thường được lưu trong secret manager. Credential ngắn hạn được cấp theo workload identity, token exchange hoặc certificate có TTL ngắn.

Credential ngắn hạn giảm thời gian khai thác khi bị lộ, nhưng vẫn cần khả năng revoke hoặc chặn principal phát hành. Nếu issuer hoặc workload identity bị xâm nhập, attacker có thể tiếp tục lấy credential mới cho tới khi trust relationship bị thu hồi.

## 3. Phân biệt secret, key và certificate

Các khái niệm thường bị gọi chung là “secret”, nhưng cách xử lý khác nhau:

- Secret là dữ liệu xác thực hoặc giá trị nhạy cảm như password, token, shared key.
- Private key là phần bí mật của cặp khóa bất đối xứng, dùng để ký hoặc giải mã.
- Public key có thể công khai nhưng phải được gắn với identity đúng.
- Certificate là chứng thư ràng buộc public key với identity và được CA ký.
- Trust store chứa CA hoặc trust anchor mà client dùng để xác minh certificate.

Certificate hết hạn không đồng nghĩa private key bị lộ. Ngược lại, certificate còn hạn nhưng private key đã bị sao chép thì certificate cần được xem là bị compromise và xử lý theo quy trình phù hợp.

### 3.1. TLS server certificate

Nếu private key của TLS server bị lộ, attacker có thể giả mạo endpoint trong những điều kiện phù hợp với trust chain, hostname và khả năng kiểm soát traffic. Cần tạo key pair mới, cấp certificate mới, triển khai cho endpoint, sau đó revoke certificate cũ nếu CA và client hỗ trợ.

### 3.2. Client certificate

Client certificate có thể đại diện cho workload hoặc người dùng khi kết nối mTLS. Khi bị lộ, cần xác định certificate serial, subject/SAN, issuer, scope truy cập và mọi workload đang dùng nó. Xóa file certificate ở một pod không thu hồi certificate đã được sao chép.

### 3.3. Signing key

Signing key bị lộ có thể khiến attacker ký artifact hoặc release giả. Chỉ rotate key trong secret manager là chưa đủ. Cần cập nhật trust policy, signer allow-list, verification service, pipeline identity và quy trình xác định artifact được ký trong khoảng thời gian bị ảnh hưởng.

### 3.4. CA private key

CA private key bị lộ là sự cố nghiêm trọng vì attacker có thể phát hành certificate được client tin cậy. Phản ứng có thể cần ngừng cấp phát từ CA, thay CA/intermediate, cập nhật trust store, revoke certificate đã phát hành và reissue certificate cho nhiều service. Cần dùng incident plan riêng của PKI; không xử lý như rotation một TLS certificate thông thường.

## 4. Vòng đời ứng phó sự cố

Một quy trình chuẩn có thể chia thành các giai đoạn:

1. Detect: nhận cảnh báo và mở incident.
2. Triage: xác định loại credential, độ nhạy cảm và phạm vi.
3. Contain: ngăn tiếp tục truy cập hoặc phát tán.
4. Revoke/rotate: vô hiệu credential cũ và phát hành credential mới.
5. Recover: cập nhật consumer, khôi phục service và access path.
6. Verify: xác nhận credential cũ bị từ chối và credential mới hoạt động đúng.
7. Eradicate: loại bỏ secret khỏi vị trí lưu trữ không phù hợp và sửa nguyên nhân.
8. Review: lưu audit, đánh giá ảnh hưởng và cải thiện kiểm soát.

~~~mermaid
flowchart TD
    A["Secret/certificate exposure detected"] --> B["Open incident and assign owner"]
    B --> C["Triage type, scope, validity and blast radius"]
    C --> D["Contain exposure and preserve safe evidence"]
    D --> E["Revoke or disable compromised credential"]
    E --> F["Issue replacement secret/key/certificate"]
    F --> G["Update consumers in controlled waves"]
    G --> H["Verify new access and reject old credential"]
    H --> I["Remove residual copies and fix source"]
    I --> J["Close incident and review controls"]
~~~

Các bước có thể diễn ra song song khi cần, nhưng cần giữ một incident owner điều phối thứ tự và quyết định ảnh hưởng tới availability. Với credential có quyền cao hoặc bị sử dụng trái phép, containment và revoke có thể được ưu tiên ngay cả khi gây gián đoạn có kiểm soát.

## 5. Tổ chức incident và vai trò

Không để một developer tự xử lý toàn bộ sự cố liên quan đến credential có quyền rộng. Cần xác định vai trò:

| Vai trò | Trách nhiệm |
|---|---|
| Incident commander | Điều phối ưu tiên, phạm vi và quyết định ảnh hưởng dịch vụ |
| Security responder | Phân tích exposure, misuse, threat và containment |
| Secret/certificate owner | Revoke, rotate, reissue và xác nhận nguồn cấp |
| Service owner | Xác định consumer, rollout và kiểm tra ứng dụng |
| Platform operator | Điều phối secret manager, IAM, cluster, gateway và controller |
| PKI operator | Xử lý CA, certificate issuance, revocation và trust chain |
| Communications lead | Cập nhật stakeholder theo kênh được phê duyệt |
| Scribe/audit owner | Ghi timeline, quyết định, bằng chứng và action items |

Với sự cố nhỏ, một người có thể đảm nhiệm nhiều vai trò. Tuy nhiên, các hành động nhạy cảm như phê duyệt quyền khẩn cấp hoặc thay trust anchor nên có kiểm soát độc lập nếu điều kiện cho phép.

### 5.1. Ghi timeline và quyết định

Ghi lại:

- Thời điểm phát hiện và nguồn cảnh báo.
- Credential ID, loại và owner.
- Resource/consumer bị ảnh hưởng.
- Ai đã xem xét hoặc truy cập dữ liệu sự cố.
- Quyết định containment và lý do.
- Thời điểm revoke/rotate.
- Các consumer đã cập nhật.
- Kết quả verify và residual risk.

Không ghi raw secret, private key hay token vào timeline. Nếu cần lưu mẫu phục vụ điều tra, dùng evidence store riêng với quyền và encryption phù hợp.

## 6. Triage: xác định phạm vi và blast radius

Trước khi rotate, cần biết credential nào bị ảnh hưởng và nó đang được dùng ở đâu. Việc này giúp tránh bỏ sót consumer hoặc làm gián đoạn không cần thiết.

Thông tin cần thu thập:

- Secret/certificate identifier và version.
- Loại credential, issuer và expiry.
- Principal hoặc workload identity được đại diện.
- Permission/scope, role và resource boundary.
- Owner team và service catalog references.
- Environment và region.
- Consumer applications, jobs, pipelines và controllers.
- Vị trí phát hiện và mức độ public.
- Thời điểm đầu tiên có thể bị lộ.
- Access logs hoặc audit events liên quan.

### 6.1. Secret inventory và dependency graph

Secret manager nên lưu metadata đủ để biết secret được dùng bởi service nào, environment nào và workload nào. Không cần lưu giá trị secret trong inventory.

Dependency graph có thể biểu diễn:

**Secret → Secret binding → Workload identity/consumer → Service → Environment → Resource**

Ví dụ database credential của order-api staging có thể được tham chiếu bởi Kubernetes ExternalSecret, deployment order-api, migration job và test runner. Tất cả consumer phải được cập nhật khi credential thay đổi.

### 6.2. Khi inventory chưa đầy đủ

Nếu chưa biết hết consumer, đừng giả định credential chỉ được dùng bởi service đầu tiên báo cáo. Có thể:

- Tìm secret reference trong config repository và deployment metadata.
- Kiểm tra audit log của secret manager.
- Kiểm tra IAM usage và database authentication logs.
- Tra cứu service catalog và workload binding.
- Kiểm tra CI variables, scheduled jobs và external integrations.
- Dùng telemetry để phát hiện consumer tiếp tục dùng version cũ.

Nếu không thể xác định đầy đủ consumer, ghi rõ uncertainty và dùng rollout/revocation strategy có kiểm soát theo mức rủi ro.

## 7. Containment: ngăn sự cố lan rộng

Containment nhằm ngăn credential tiếp tục bị truy cập hoặc sử dụng. Tùy tình huống, có thể:

- Tạm khóa token hoặc access key.
- Disable principal hoặc client application.
- Chặn network path hoặc source IP bất thường.
- Thu hồi session và refresh token.
- Tạm dừng pipeline hoặc deployment dùng credential bị lộ.
- Chuyển workload sang credential khác đã được xác minh.
- Hạn chế quyền truy cập repository, log store hoặc ticket chứa secret.
- Tạm ngừng issuance từ CA hoặc signing service nếu khóa gốc bị ảnh hưởng.

### 7.1. Không làm mất bằng chứng cần thiết

Trước khi xóa dữ liệu có thể cần cho điều tra, ghi nhận metadata và bảo toàn evidence trong kho bảo mật. Không sao chép raw secret sang nơi có quyền truy cập rộng hơn. Khi phải giữ một bản mẫu để xác định fingerprint, dùng quy trình evidence handling được kiểm soát.

### 7.2. Containment theo loại credential

| Credential | Containment điển hình |
|---|---|
| API token | Revoke token/session, disable client nếu cần |
| Cloud key | Disable key, kiểm tra principal và audit activity |
| Database password | Disable login hoặc rotate password, giới hạn network |
| SSH key | Gỡ key khỏi authorized keys hoặc revoke SSH certificate |
| TLS certificate | Chặn endpoint/serial theo khả năng, triển khai certificate thay thế |
| Signing key | Disable signer, chặn promotion từ signer đó và xác minh artifact |
| CA key | Dừng issuance và kích hoạt PKI incident procedure |

Containment cần tính tới propagation delay. Một số hệ thống cache token hoặc certificate status; việc revoke tại issuer chưa chắc làm mọi consumer từ chối ngay lập tức.

## 8. Revoke, rotate và reissue

Ba thao tác này có ý nghĩa khác nhau:

- Revoke: làm credential hiện tại mất hiệu lực theo cơ chế của issuer hoặc resource.
- Rotate: thay credential bằng giá trị mới và cập nhật consumer.
- Reissue: phát hành credential hoặc certificate mới, thường với key pair hoặc identity mới.

Không phải hệ thống nào cũng hỗ trợ revoke token ngay lập tức. Nếu token tự xác minh bằng chữ ký và chưa hết hạn, có thể cần disable issuer/client, giảm trust, thu hồi session qua introspection hoặc chặn ở resource server.

### 8.1. Rotation không chỉ là thay giá trị trong secret manager

Rotation thành công cần hoàn thành các bước:

1. Tạo credential mới từ issuer tin cậy.
2. Gán scope và permission tối thiểu.
3. Cập nhật secret manager với version mới.
4. Cập nhật consumer theo thứ tự an toàn.
5. Xác minh consumer sử dụng version mới.
6. Revoke credential cũ.
7. Kiểm tra không còn request thành công bằng credential cũ.
8. Đóng các exception hoặc fallback tạm thời.

Với sự cố nghiêm trọng, credential cũ có thể phải revoke trước khi cập nhật consumer. Khi đó cần có kế hoạch availability như failover, credential dự phòng độc lập hoặc maintenance window.

### 8.2. Dual credential và overlap window

Một số hệ thống hỗ trợ hai credential hoạt động đồng thời. Có thể tạo credential mới, triển khai tới consumer, verify rồi mới revoke credential cũ. Overlap window phải ngắn, có deadline và audit.

Không dùng overlap nếu credential cũ đang bị lạm dụng hoặc attacker có thể tiếp tục truy cập trong thời gian chuyển đổi. Khi đó ưu tiên revoke ngay và chấp nhận gián đoạn được kiểm soát.

### 8.3. Rotation idempotent

Workflow rotation cần operation ID và idempotency. Nếu worker restart sau khi tạo credential mới nhưng trước khi cập nhật consumer, retry phải phát hiện version đã tồn tại và tiếp tục từ checkpoint thay vì tạo vô hạn credential.

Mỗi bước cần trạng thái bền vững:

- New credential requested.
- New credential issued.
- Secret version stored.
- Consumers updated.
- New credential verified.
- Old credential revoked.
- Incident recovery complete.

## 9. Phục hồi khả năng truy cập có kiểm soát

Sau khi credential bị lộ được revoke, service có thể mất kết nối tới database, API hoặc hệ thống khác. Khôi phục access cần đưa service trở lại trạng thái hoạt động bằng identity và credential đã được xác minh, với quyền tối thiểu.

### 9.1. Nguyên tắc phục hồi

- Chỉ cấp credential mới từ issuer hoặc secret manager tin cậy.
- Gắn credential với service/workload cụ thể.
- Giới hạn scope theo resource và environment.
- Không khôi phục bằng cách bật lại credential đã compromise.
- Cập nhật consumer theo dependency order.
- Kiểm tra cả quyền đọc và quyền ghi cần thiết.
- Thu hồi fallback hoặc temporary access sau khi hoàn tất.
- Xác minh audit và runtime state trước khi đóng incident.

### 9.2. Phục hồi theo thứ tự dependency

Ví dụ ứng dụng cần database:

1. Xác minh database principal và role mới.
2. Tạo credential mới trong secret manager.
3. Cập nhật secret binding trong namespace/service.
4. Restart hoặc reload workload theo cơ chế ứng dụng.
5. Chạy health check và truy vấn read-only.
6. Kiểm tra operation nghiệp vụ an toàn nếu cần.
7. Xác nhận mọi replica dùng credential mới.
8. Revoke credential cũ và kiểm tra login cũ thất bại.

Nếu service có migration job, background worker và scheduled job, tất cả phải được đưa vào consumer inventory. Một worker cũ chạy nhiều giờ sau có thể tiếp tục dùng credential đã lộ.

### 9.3. Khôi phục access không đồng nghĩa khôi phục quyền rộng

Trong incident, áp lực khôi phục nhanh dễ dẫn tới cấp role admin hoặc chia sẻ credential chung. Hãy tạo quyền tạm thời theo action và resource cần thiết, có TTL và người phê duyệt. Khi service hoạt động lại, thu hồi quyền khẩn cấp và chuyển về role thường.

## 10. Khôi phục TLS certificate và trust chain

Certificate incident có nhiều bước hơn thay file PEM:

1. Xác định certificate serial, subject/SAN, issuer, key algorithm và expiry.
2. Xác định private key bị lộ hay chỉ certificate public bị phát tán.
3. Tạo private key mới trong nơi bảo vệ phù hợp.
4. Tạo CSR và yêu cầu CA cấp certificate mới.
5. Cập nhật secret/certificate binding và triển khai endpoint.
6. Xác minh chain, hostname, validity và client compatibility.
7. Revoke certificate cũ nếu bị compromise.
8. Kiểm tra CRL/OCSP hoặc cơ chế status propagation theo hệ thống.
9. Xác nhận endpoint không còn phục vụ certificate cũ.

### 10.1. Certificate rotation và client compatibility

Một số client pin certificate hoặc public key. Khi thay key, cần đánh giá pinning và rollout client. Nếu client hỗ trợ trust anchor thay vì pin leaf certificate, có thể triển khai overlap theo kế hoạch.

Không để certificate mới và cũ cùng tồn tại vô thời hạn. Mọi overlap cần có thời hạn, owner và bước thu hồi rõ.

### 10.2. CA compromise

Nếu CA private key bị lộ:

- Dừng issuance từ CA bị ảnh hưởng.
- Cô lập HSM hoặc signing service liên quan.
- Đánh giá certificate đã phát hành trong khoảng thời gian rủi ro.
- Xây dựng CA/intermediate mới theo PKI incident plan.
- Phân phối trust chain mới tới client và workload.
- Reissue certificate cần thiết.
- Revoke certificate từ CA bị ảnh hưởng khi có thể.
- Theo dõi certificate giả hoặc issuance bất thường.

Root CA compromise có thể yêu cầu thay trust anchor trên nhiều hệ thống. Cần phối hợp theo fleet và xác minh rollout; chỉ xóa file private key khỏi một máy không khôi phục được trust.

## 11. Khôi phục signing key và artifact trust

Signing key được dùng để ký container image, package, binary, release manifest hoặc provenance. Khi key bị lộ, attacker có thể tạo artifact giả được verifier tin nếu trust policy chỉ dựa vào key đó.

Quy trình tham khảo:

1. Disable signer hoặc key version bị compromise.
2. Tạm dừng promotion artifact được ký bởi key đó nếu cần.
3. Xác định khoảng thời gian và artifact digest đã được ký.
4. Phân tích build provenance, pipeline identity và registry audit.
5. Tạo key mới hoặc chuyển sang managed signing identity.
6. Cập nhật verifier trust policy và key discovery.
7. Re-sign artifact đáng tin cậy từ source/build process đã xác minh.
8. Rebuild artifact nếu không thể chứng minh tính toàn vẹn.
9. Revoke hoặc loại key cũ khỏi trust set.
10. Kiểm tra production chỉ chạy artifact được xác minh.

Không tự động tin mọi artifact đã ký trước thời điểm phát hiện. Nếu attacker có thể đã dùng key trong thời gian compromise, cần xác định artifact nào có thể bị ảnh hưởng và có cần redeploy hay không.

## 12. Phục hồi cloud IAM và workload credentials

Cloud credential bị lộ cần xử lý ở cả identity provider và resource provider:

- Disable hoặc delete access key cũ.
- Kiểm tra role, policy và trust relationship.
- Thu hồi session nếu provider hỗ trợ.
- Kiểm tra audit trail về API calls.
- Tạo workload identity hoặc key mới có scope hẹp.
- Cập nhật consumer và xác minh.
- Kiểm tra service principal không còn credential tĩnh không cần thiết.

Nếu trust policy của workload federation bị thay đổi, attacker có thể tự cấp token mới. Vì vậy cần kiểm tra issuer, subject, audience, repository/namespace claims và điều kiện trust, không chỉ rotate secret hiện tại.

### 12.1. CI/CD secret exposure

Khi token trong pipeline bị lộ:

1. Dừng hoặc hủy job có khả năng đang sử dụng token.
2. Revoke token hoặc client credential.
3. Kiểm tra log, artifact, cache và job output.
4. Kiểm tra runner identity và permission.
5. Xác định repository, branch và environment bị ảnh hưởng.
6. Cấp lại credential với scope hẹp hoặc chuyển sang OIDC federation.
7. Chạy lại pipeline từ commit đáng tin cậy.
8. Kiểm tra registry và deployment activity trong khoảng thời gian bị ảnh hưởng.

Không chỉ xóa dòng log đã hiển thị. Logs có thể được replicate, export hoặc giữ trong artifact.

## 13. Loại bỏ secret khỏi nơi bị lộ

Sau khi revoke/rotate, cần giảm khả năng secret tiếp tục bị tìm thấy và tái sử dụng:

- Xóa secret khỏi file hiện tại.
- Làm sạch CI variables và job logs theo cơ chế của hệ thống.
- Loại secret khỏi build args, image layers và package.
- Xóa hoặc hạn chế ticket/chat/email chứa raw secret theo quy trình.
- Kiểm tra cache, artifact, mirror và fork.
- Xử lý Git history nếu policy yêu cầu.
- Kiểm tra backup và replica theo retention.

### 13.1. Git history rewrite không thay thế revoke

Xóa secret khỏi commit mới không làm thay đổi commit cũ. Rewriting Git history có thể giảm khả năng người khác vô tình lấy lại secret, nhưng clone, fork, mirror, cache và pull request refs có thể vẫn giữ bản cũ. Luôn revoke hoặc rotate credential trước; history cleanup là bước giảm residual exposure.

History rewrite có thể ảnh hưởng collaborator và automation. Thực hiện theo quy trình repository owner, thông báo nhóm và xác minh các branch được cập nhật. Không chạy rewrite tùy tiện trong lúc incident nếu nó làm mất bằng chứng hoặc gây gián đoạn không cần thiết.

### 13.2. Container image và build artifact

Secret có thể bị lưu trong image layer kể cả khi Dockerfile xóa file ở layer sau. Nếu secret đã vào artifact, cần coi artifact đó là bị lộ; rotate credential, loại artifact khỏi registry theo policy và build image mới từ source sạch. Xác minh runtime không còn dùng digest cũ.

## 14. Khôi phục bằng quyền tạm thời và break-glass

Đôi khi cần cấp quyền khẩn cấp để rotate credential hoặc khôi phục service. Quyền tạm thời phải được quản lý như một phần của incident:

- Principal được cấp quyền.
- Action và resource cụ thể.
- Incident ID và lý do.
- Approver hoặc cơ chế emergency approval.
- Thời gian bắt đầu và expiry.
- Enforcement point.
- Audit event cho mọi hành động.
- Kế hoạch thu hồi sau khi phục hồi.

### 14.1. JIT access cho rotation

Một platform operator có thể cần quyền rotate secret của một service trong 30 phút. IDP cấp quyền secret:rotate trên secret identifier cụ thể, không cấp quyền đọc toàn bộ secret store. Sau khi rotation và verification hoàn tất, grant hết hạn hoặc bị revoke ngay.

### 14.2. Break-glass

Break-glass chỉ dùng khi quy trình thường không đáp ứng tình huống khẩn cấp. Cần step-up authentication, reason, incident reference, alert, audit độc lập và review sau incident. Credential khẩn cấp phải được bảo vệ và rotate sau khi sử dụng nếu có khả năng bị lộ.

Không dùng break-glass để bỏ qua kiểm soát thường xuyên hoặc chia sẻ password admin qua chat.

## 15. Thiết kế secret manager hỗ trợ incident response

IDP cần metadata và API để phản ứng nhanh:

- Secret ID và owner.
- Version và trạng thái active/revoked.
- Secret type và issuer.
- Consumer bindings.
- Environment/tenant scope.
- Creation, rotation và expiry timestamps.
- Rotation operation history.
- Access audit và principal.
- Reference tới incident hoặc change request.

Secret manager nên hỗ trợ versioning, atomic update, access policy, audit, rotation hooks và deletion/disable. Ứng dụng nên tham chiếu secret bằng logical name hoặc binding ổn định; secret value chỉ được cấp tại runtime theo identity.

### 15.1. Stable reference và version pinning

Một consumer có thể dùng logical reference như order-api/database-password. Secret manager ánh xạ reference tới version hiện tại. Một số workload cần pin version để triển khai có kiểm soát; khi đó phải có workflow cập nhật version và verify.

Trong incident, logical alias có thể được chuyển sang version mới, nhưng consumer có cache hoặc mount cũ cần reload/restart. Phải xác minh runtime thực sự dùng version mới.

### 15.2. Rotation orchestration

Rotation controller nên hỗ trợ:

- Trigger theo lịch hoặc incident.
- Idempotent operation.
- Dependency graph.
- Consumer update hooks.
- Health checks.
- Old credential revocation.
- Retry và compensation.
- Audit event.

Không coi việc secret manager ghi version mới là rotation hoàn tất. Rotation chỉ hoàn tất khi consumer dùng credential mới và credential cũ bị vô hiệu.

## 16. Khôi phục theo từng consumer

Một secret có thể có nhiều consumer với khả năng reload khác nhau:

| Consumer | Cách cập nhật thường gặp | Kiểm tra sau cập nhật |
|---|---|---|
| Kubernetes Deployment | External secret sync và rollout/restart | Pod mới dùng version mới |
| StatefulSet | Rolling update theo partition | Replica/cluster health |
| CI pipeline | Update secret reference hoặc federation | Pipeline run mới thành công |
| Scheduled job | Update binding và đợi lần chạy kế tiếp | Job log và downstream operation |
| Database client pool | Reload config hoặc restart pool | Kết nối mới được xác thực |
| VM/systemd service | Secret agent update và restart/reload | Service health và auth test |
| External SaaS integration | Update credential qua admin API | Webhook/API handshake |

Consumer không hỗ trợ reload cần có maintenance hoặc rollout plan. Nếu service có nhiều replica, cập nhật theo wave và quan sát health giữa các wave.

### 16.1. Consumer không còn hoạt động

Nếu secret có consumer không còn owner hoặc không xác định được, không để credential tiếp tục tồn tại vô hạn. Xác định usage từ audit; disable có kiểm soát; theo dõi lỗi và gán owner xử lý. Resource mồ côi cần được đưa vào inventory cleanup.

### 16.2. Dependency order

Một service có thể cần secret để kết nối database, còn migration job dùng cùng secret. Cần cập nhật các consumer phụ thuộc trước khi tắt credential cũ, hoặc dừng chúng trong maintenance window. Dependency graph giúp tránh tình trạng ứng dụng chính hoạt động nhưng background worker vẫn lỗi.

## 17. Xác minh phục hồi và đóng sự cố

Không đóng incident chỉ vì secret manager báo rotation success. Cần xác minh:

- Credential mới được phát hành từ issuer tin cậy.
- Consumer đã nhận version mới.
- Health checks và functional checks đạt.
- Các replica và scheduled jobs đã cập nhật.
- Credential cũ bị từ chối tại resource provider.
- Không còn token/session cũ có thể truy cập.
- Certificate mới có chain và hostname hợp lệ.
- Signing verifier tin key mới và không còn tin key bị compromise.
- Audit không còn truy cập bất thường.
- Temporary access đã bị revoke.
- Secret không còn trong nguồn phát tán theo phạm vi cleanup.

### 17.1. Kiểm tra negative

Thực hiện kiểm tra có kiểm soát để xác nhận credential cũ bị từ chối. Dùng test identity hoặc cơ chế verification an toàn, không thử truy cập trái phép vào dữ liệu thật. Ghi lại timestamp, resource và kết quả.

### 17.2. Xác minh residual risk

Một số bản sao có thể còn trong backup, immutable log hoặc clone. Ghi rõ vị trí, retention, quyền truy cập và ngày hết hạn. Incident chỉ nên đóng khi residual risk được đánh giá và owner chấp nhận theo quy trình.

## 18. Ví dụ runbook: database password của order-api bị lộ

Giả sử secret dùng cho order-api production xuất hiện trong CI log. Database credential có quyền đọc/ghi schema của service.

**Bước 1: Mở incident.** Secret scanner tạo finding, gắn service ID, secret ID, pipeline run ID và thời điểm. Incident commander chỉ định security responder và service owner.

**Bước 2: Xác định phạm vi.** Kiểm tra credential còn hiệu lực, database role, access logs, CI artifact và những consumer đang dùng secret. Không sao chép password vào ticket.

**Bước 3: Containment.** Dừng job liên quan, giới hạn quyền truy cập log và kiểm tra hoạt động database bất thường. Nếu có bằng chứng misuse, ưu tiên revoke ngay.

**Bước 4: Cấp credential mới.** Database administrator tạo principal/password mới với quyền đúng schema. Secret manager lưu version mới và audit người thực hiện.

**Bước 5: Cập nhật consumer.** Cập nhật ExternalSecret binding cho order-api, migration job và scheduled worker. Rollout từng nhóm pod và kiểm tra kết nối.

**Bước 6: Revoke credential cũ.** Khi consumer quan trọng đã dùng version mới, disable credential cũ. Nếu rủi ro cao, revoke ngay trước rollout và dùng maintenance/failover plan.

**Bước 7: Verify.** Kiểm tra mọi replica kết nối thành công bằng credential mới; xác nhận credential cũ bị từ chối; kiểm tra audit database và pipeline.

**Bước 8: Cleanup.** Xử lý CI logs/artifacts theo retention, làm sạch nguồn Git nếu có, kiểm tra cache và cập nhật secret scanning rule.

**Bước 9: Review.** Xác định vì sao pipeline ghi secret ra log, sửa logging mask và chuyển sang workload identity hoặc secret binding nếu có thể.

~~~mermaid
sequenceDiagram
    participant Scan as Secret Scanner
    participant IDP as IDP Incident Workflow
    participant Sec as Security Responder
    participant DB as Database
    participant SM as Secret Manager
    participant App as order-api consumers
    Scan->>IDP: Exposure finding with secret ID
    IDP->>Sec: Open incident and notify owner
    Sec->>IDP: Confirm scope and consumer inventory
    IDP->>DB: Create replacement principal/credential
    DB-->>IDP: New credential issued
    IDP->>SM: Store new secret version
    SM-->>App: Publish updated binding
    App->>DB: Connect using new credential
    DB-->>App: Authentication successful
    IDP->>DB: Revoke old credential
    DB-->>IDP: Old credential rejected
    IDP-->>Sec: Verify recovery and record outcome
~~~

Ví dụ thể hiện rotation là một workflow xuyên nhiều hệ thống. Nếu chỉ đổi password trong database mà không cập nhật consumer, service sẽ tiếp tục lỗi; nếu chỉ cập nhật secret manager mà không revoke credential cũ, rủi ro vẫn tồn tại.

## 19. Ví dụ runbook: TLS private key bị lộ

Giả sử private key của api.example.internal xuất hiện trong một artifact được chia sẻ ngoài phạm vi.

1. Xác định certificate serial, SAN, issuer, secret ID và các endpoint đang dùng key.
2. Xác minh private key có khớp certificate và còn được triển khai không.
3. Tạo key pair mới trong secret manager hoặc HSM.
4. Tạo CSR và xin certificate mới từ CA tin cậy.
5. Cập nhật certificate binding cho ingress/gateway và các replica.
6. Kiểm tra chain, hostname, TLS handshake và client compatibility.
7. Revoke certificate cũ theo CA procedure.
8. Kiểm tra OCSP/CRL hoặc cơ chế status propagation.
9. Xác nhận endpoint không còn phục vụ certificate cũ.
10. Kiểm tra log access và các dấu hiệu giả mạo endpoint.
11. Loại key cũ khỏi artifact/repository theo quy trình.
12. Review cách build artifact và quyền đọc secret.

Nếu key thuộc CA hoặc signing authority, dừng và kích hoạt PKI/signing-key incident plan; không áp dụng runbook leaf certificate một cách máy móc.

## 20. Tự động hóa response trong IDP

IDP có thể chuẩn hóa workflow để giảm thời gian phản ứng:

~~~yaml
apiVersion: security.platform.example/v1
kind: SecretExposureIncident
metadata:
  incidentId: inc-01J9SECRET
  serviceId: svc-order
spec:
  finding:
    secretId: secret/order-api/database
    version: v12
    source: ci-log-scanner
    detectedAt: "2026-12-01T08:30:00Z"
  classification:
    type: database-credential
    severity: high
    confirmed: true
  response:
    ownerTeam: team-commerce
    actions:
      - contain-source
      - inventory-consumers
      - issue-replacement
      - update-consumers
      - revoke-compromised-version
      - verify-old-credential-rejected
  recovery:
    requireApproval: true
    temporaryAccessTtl: 30m
    verificationRequired: true
~~~

Đây là schema minh họa. Incident automation phải kiểm tra quyền và policy trước từng side effect. Không cho phép một scanner tự revoke mọi secret mà không có phân loại, owner hoặc rule đã được phê duyệt.

### 20.1. Tự động hóa có guardrail

Có thể tự động:

- Tạo incident và gán owner.
- Tìm consumer từ inventory.
- Tạm dừng pipeline cụ thể.
- Tạo rotation request.
- Cập nhật binding qua controller.
- Chạy health check và verify credential cũ.

Hành động như revoke cloud admin key, CA key hoặc signing key có blast radius lớn cần workflow đặc biệt, approval và kế hoạch phục hồi. Mức tự động hóa phải phù hợp loại credential và mức độ tin cậy của finding.

### 20.2. Idempotency và recovery state

Mỗi operation cần ID ổn định và trạng thái bền vững. Nếu controller restart giữa lúc cập nhật consumer, workflow cần biết consumer nào đã cập nhật, consumer nào còn pending và credential cũ đã bị revoke hay chưa.

Không retry mù các lệnh tạo credential hoặc revoke. Trước retry, reconcile với secret manager và resource provider để tránh tạo nhiều credential không được quản lý.

## 21. Ngăn tái diễn

Sau incident, xử lý nguyên nhân gốc và các đường phát tán tương tự:

- Dùng secret manager thay vì lưu secret trong repository.
- Dùng workload identity/OIDC federation thay static key khi phù hợp.
- Bật secret scanning ở pre-commit, pull request và repository.
- Mask secret trong CI logs và không in environment dump.
- Dùng build secret mount thay build ARG/ENV cho dữ liệu nhạy cảm.
- Tránh đưa secret vào container layer, package và debug artifact.
- Hạn chế quyền đọc secret theo service/environment.
- Bật audit cho secret read, export, rotation và policy change.
- Đặt expiry và rotation schedule.
- Tách credential giữa development, staging và production.
- Dùng certificate/private key trong HSM hoặc managed key service khi phù hợp.
- Kiểm thử revoke và rotation định kỳ.

### 21.1. Secret scanning không đủ nếu không có response

Scanner chỉ phát hiện. Tổ chức cần owner, severity mapping, SLA phản ứng, revoke workflow và cách xác minh. Một cảnh báo lặp lại không được xử lý sẽ khiến developer bỏ qua cảnh báo thực sự.

### 21.2. Giảm thời gian sống và quyền của credential

Credential ngắn hạn, audience cụ thể, scope nhỏ và identity riêng làm giảm blast radius. Rotation tự động giúp giảm số secret tồn tại lâu. Tuy nhiên, automation phải có audit và test để không tạo credential mới vô hạn hoặc làm gián đoạn consumer.

## 22. Metrics đánh giá khả năng ứng phó

| Chỉ số | Ý nghĩa |
|---|---|
| Mean time to detect (MTTD) | Thời gian từ lúc lộ đến khi phát hiện |
| Mean time to contain | Thời gian ngăn credential tiếp tục bị sử dụng |
| Mean time to revoke | Thời gian vô hiệu credential bị ảnh hưởng |
| Mean time to recover | Thời gian khôi phục service/access |
| Consumer coverage | Tỷ lệ consumer được inventory và cập nhật |
| Old credential rejection rate | Tỷ lệ xác minh credential cũ bị từ chối |
| Rotation completion rate | Tỷ lệ rotation hoàn tất đầy đủ |
| Orphan secret count | Số secret không có owner/consumer hợp lệ |
| Static credential ratio | Tỷ lệ workload còn dùng credential tĩnh |
| Expired certificate incidents | Sự cố liên quan certificate hết hạn hoặc sai chain |
| Emergency grant cleanup | Tỷ lệ quyền khẩn cấp được revoke đúng hạn |
| Repeat exposure rate | Tỷ lệ sự cố lặp lại theo nguyên nhân |

Không chỉ đo thời gian rotate. Nếu credential mới được cấp nhanh nhưng consumer cập nhật chậm hoặc credential cũ vẫn hoạt động, incident chưa được xử lý xong.

## 23. Những sai lầm thường gặp

- **Chỉ xóa secret khỏi file:** credential cũ vẫn còn hiệu lực.
- **Chỉ xóa commit khỏi Git:** clone, fork, cache và artifact vẫn có thể giữ secret.
- **Chỉ cập nhật secret manager:** workload đang chạy có thể vẫn dùng giá trị cũ.
- **Revoke trước khi xác định consumer trong sự cố ít rủi ro:** có thể gây downtime không cần thiết; cần chọn chiến lược theo risk.
- **Trì hoãn revoke trong sự cố đang bị lạm dụng:** tạo thêm thời gian cho attacker.
- **Cấp quyền admin để khôi phục nhanh:** tăng blast radius và tạo residual access.
- **Dùng lại credential cũ từ backup:** đưa secret bị compromise trở lại hệ thống.
- **Quên scheduled job hoặc migration job:** consumer cũ tiếp tục lỗi hoặc dùng credential bị lộ.
- **Không kiểm tra token/session cache:** revoke ở issuer chưa chắc có hiệu lực ngay.
- **Coi certificate hết hạn giống private key compromise:** dẫn tới response không đúng phạm vi.
- **Chỉ rotate leaf certificate khi CA key bị lộ:** trust chain vẫn không an toàn.
- **Không kiểm tra artifact đã ký bằng signing key bị lộ:** có thể tiếp tục tin artifact giả.
- **Không xác minh credential cũ bị từ chối:** không chứng minh containment thành công.
- **Giữ dual credential vô thời hạn:** overlap trở thành hai đường truy cập lâu dài.
- **Đóng incident khi service healthy nhưng quyền tạm thời còn tồn tại:** để lại quyền ngoài kiểm soát.

## 24. Checklist xử lý sự cố

Khi phát hiện secret hoặc certificate có thể bị lộ, hãy kiểm tra:

- [ ] Incident có owner, severity và timeline.
- [ ] Secret ID/type/version được xác định mà không sao chép raw value.
- [ ] Issuer, scope, permission và resource boundary được xác minh.
- [ ] Owner và toàn bộ consumer được inventory.
- [ ] Access logs và dấu hiệu misuse được kiểm tra.
- [ ] Nguồn phát tán và các bản sao được khoanh vùng.
- [ ] Containment phù hợp với risk và availability.
- [ ] Credential mới được phát hành từ issuer tin cậy.
- [ ] Consumer được cập nhật theo dependency order.
- [ ] Credential cũ được revoke/disable.
- [ ] Runtime thực sự dùng credential/key/certificate mới.
- [ ] Credential cũ bị từ chối tại resource provider.
- [ ] Certificate chain, trust store hoặc signing verifier được xác minh nếu liên quan.
- [ ] Git, CI logs, artifacts, cache và backup được xử lý theo policy.
- [ ] JIT/break-glass grants được thu hồi.
- [ ] Audit và residual risk được ghi nhận.
- [ ] Root cause và preventive actions có owner/deadline.

## 25. Lộ trình triển khai năng lực response trong IDP

1. **Xây secret inventory:** chuẩn hóa secret ID, owner, consumer, version, type và environment.
2. **Liên kết service catalog:** hiển thị dependency graph và owner cho từng binding.
3. **Chuẩn hóa detection:** secret scanning, certificate inventory, access anomaly và alert routing.
4. **Thiết lập incident workflow:** severity, owner, timeline, evidence handling và approval.
5. **Tự động hóa rotation:** secret manager, cloud IAM, database, Kubernetes và CI/CD integration.
6. **Chuẩn hóa PKI response:** certificate reissue, revocation, trust-store update và CA compromise plan.
7. **Thiết kế recovery access:** JIT, break-glass, scoped grants, TTL và audit.
8. **Xây consumer rollout:** dependency order, reload/restart, canary và health verification.
9. **Thiết lập verification:** old credential rejection, new credential usage và residual access check.
10. **Đo lường và diễn tập:** MTTD, revoke/recovery time, consumer coverage và tabletop exercises.

Nên bắt đầu với credential database hoặc API token của một service đại diện, xây đầy đủ inventory, rotation và consumer verification. Sau đó mở rộng sang cloud IAM, TLS certificates và signing keys; CA compromise cần playbook riêng và diễn tập ở cấp nền tảng.

## 26. Kết luận

Xử lý sự cố lộ bí mật là một quy trình xuyên suốt từ phát hiện tới containment, revoke/rotate, cập nhật consumer, xác minh và ngăn tái diễn. Thành công không được đo bằng việc secret biến mất khỏi file, mà bằng việc credential bị lộ không còn được chấp nhận, service đã chuyển sang credential mới và mọi quyền tạm thời đã được thu hồi.

IDP cần inventory liên kết secret với owner và consumer, secret manager có version/audit/rotation, workload identity giới hạn quyền, certificate lifecycle rõ ràng và workflow phục hồi theo dependency. Với quyền JIT có TTL, policy approval và runtime verification, đội nền tảng có thể khôi phục khả năng truy cập có kiểm soát mà vẫn giới hạn blast radius và giữ được bằng chứng cho điều tra.
