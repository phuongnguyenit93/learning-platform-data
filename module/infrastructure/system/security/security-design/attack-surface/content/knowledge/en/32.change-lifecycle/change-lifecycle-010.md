# Thu hồi credential trong vòng đời thay đổi

> Chương: Change và lifecycle  
> Đề bài: Revoke credential

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích credential là gì, phân biệt thu hồi, xoay vòng, hết hạn và vô hiệu hóa danh tính.
- Nhận diện các sự kiện thay đổi cần kích hoạt thu hồi credential.
- Xác định đầy đủ credential, principal, phiên đăng nhập, token và phụ thuộc liên quan.
- Lập kế hoạch thu hồi an toàn, bao gồm phát hành credential thay thế, chuyển đổi workload và vô hiệu hóa credential cũ.
- Xử lý khẩn cấp khi credential bị lộ hoặc có dấu hiệu bị lạm dụng.
- Kiểm chứng hiệu lực thu hồi trên hệ thống phát hành, cache, session, replica và workload đang chạy.
- Lưu bằng chứng, cập nhật inventory và đóng thay đổi theo quy trình quản lý vòng đời.

## 1. Credential và thu hồi credential

Credential là thông tin hoặc vật chứng được dùng để xác thực một principal, hoặc để chứng minh quyền truy cập trong một hệ thống. Credential có thể là mật khẩu, API key, access token, refresh token, SSH key, private key, client certificate, database password, cloud access key, signing key hoặc bí mật dùng giữa các workload.

Thu hồi credential (credential revocation) là hành động làm cho credential không còn được chấp nhận để xác thực hoặc cấp quyền. Khi thu hồi thành công, các request mới sử dụng credential đó phải bị từ chối theo cơ chế của hệ thống. Với credential đã tạo ra session hoặc token khác, cần xem xét thu hồi cả các vật chứng dẫn xuất và phiên đang hoạt động.

Thu hồi là một phần của vòng đời thay đổi vì credential có thể trở nên không còn phù hợp khi:

- Nhân sự rời tổ chức hoặc thay đổi vai trò.
- Nhà cung cấp, đối tác hoặc tài khoản dịch vụ chấm dứt quan hệ.
- Ứng dụng, service, máy chủ hoặc môi trường được ngừng hoạt động.
- Credential bị lộ, bị sao chép hoặc có dấu hiệu bị sử dụng trái phép.
- Quyền truy cập, phạm vi hoặc ranh giới tin cậy thay đổi.
- Một credential được thay thế trong đợt xoay vòng định kỳ.
- Hợp đồng, chứng thư, khóa ký hoặc quyền truy cập tạm thời hết hiệu lực.

Credential tồn tại lâu hơn nhu cầu sử dụng sẽ tạo ra một đường truy cập không cần thiết. Thu hồi đúng lúc giúp giảm bề mặt tấn công, hạn chế khả năng mạo danh và ngăn quyền cũ tiếp tục được sử dụng sau thay đổi.

## 2. Phân biệt thu hồi, xoay vòng, hết hạn và vô hiệu hóa

Các thao tác này liên quan nhưng có ý nghĩa khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Revoke (thu hồi) | Làm credential hiện tại không còn được chấp nhận | Thu hồi API key bị lộ |
| Rotate (xoay vòng) | Thay credential bằng một credential mới, sau đó loại bỏ credential cũ | Cấp secret mới cho database service |
| Expire (hết hạn) | Credential tự mất hiệu lực sau thời điểm hoặc thời lượng xác định | Access token sống 15 phút |
| Disable identity (vô hiệu hóa danh tính) | Ngăn principal đăng nhập hoặc sử dụng quyền theo chính sách hệ thống | Disable tài khoản nhân viên |
| Terminate session (kết thúc phiên) | Hủy phiên đã xác thực đang tồn tại | Revoke session cookie |
| Remove authorization (gỡ quyền) | Loại bỏ quyền được cấp cho principal | Gỡ role binding khỏi service account |

Vô hiệu hóa tài khoản không phải lúc nào cũng thu hồi được API token đã phát hành trước đó. Xóa một API key khỏi secret manager cũng không làm key mất hiệu lực nếu hệ thống đích vẫn chấp nhận nó. Thay mật khẩu cũng không đảm bảo các phiên đăng nhập hiện tại đã bị kết thúc.

Vì vậy, kế hoạch thu hồi phải xác định đúng cơ chế ở từng hệ thống: credential issuer, identity provider, resource server, session store, gateway, cache và workload sử dụng credential.

## 3. Các loại credential và cơ chế thu hồi

| Loại credential | Cơ chế thu hồi thường dùng | Điểm cần kiểm tra |
|---|---|---|
| Mật khẩu người dùng | Đặt lại mật khẩu, khóa tài khoản hoặc vô hiệu hóa đăng nhập | Session, token và phương thức đăng nhập dự phòng |
| API key | Disable/delete key tại hệ thống phát hành | Replica, cache, ứng dụng và log sử dụng key |
| OAuth access token | Token introspection, denylist hoặc thời hạn ngắn | Resource server có kiểm tra trạng thái hay không |
| OAuth refresh token | Revoke token/family và chấm dứt grant | Access token đã phát hành từ refresh token |
| Session cookie | Xóa session phía server, rotate session ID hoặc revoke session family | Nhiều thiết bị, session store và cache |
| SSH public key | Gỡ key khỏi authorized_keys hoặc hệ thống quản lý tập trung | Bastion, automation, authorized_keys phân tán |
| TLS/client certificate | Thu hồi certificate qua CA, CRL hoặc OCSP; loại bỏ trust | Cache OCSP, trust store và thời gian cập nhật |
| Cloud access key | Disable/delete access key tại IAM | Session tạm thời đã assume role và workload cache |
| Database credential | Đổi password, revoke login hoặc role | Connection pool và kết nối đang mở |
| Signing/encryption key | Ngừng tin cậy, rotate key, cập nhật verifier hoặc key policy | Artifact đã ký, dữ liệu cũ và quy trình chuyển đổi |
| Service account token | Revoke/rotate token hoặc thay identity binding | Pod, job, workload và token đã phát hành |
| Personal access token | Revoke token tại hệ thống quản lý | Automation, Git remote, CI/CD và integration |

Không phải mọi nền tảng đều hỗ trợ thu hồi tức thời. Một số access token là JWT tự chứa và được resource server xác minh ngoại tuyến; chúng có thể tiếp tục hợp lệ đến khi hết hạn nếu không có introspection hoặc denylist. Một số cloud session tạm thời vẫn tồn tại đến thời điểm hết hạn dù access key gốc đã bị disable. Cần hiểu giới hạn của từng cơ chế trước khi tuyên bố thu hồi hoàn tất.

## 4. Sự kiện thay đổi kích hoạt thu hồi

Thu hồi credential cần được gắn vào quy trình quản lý thay đổi, nhân sự, tài sản và ứng phó sự cố.

### Thay đổi nhân sự và đối tác

- Nhân viên nghỉ việc, chuyển nhóm hoặc thay đổi phạm vi nhiệm vụ.
- Tài khoản nhà thầu hoặc đối tác kết thúc hợp đồng.
- Quyền truy cập tạm thời hết thời hạn.
- Tài khoản dùng chung được thay bằng danh tính cá nhân hoặc workload identity.
- Có dấu hiệu credential bị chia sẻ ngoài phạm vi được phép.

Khi nhân sự rời tổ chức, xác định cả tài khoản chính, tài khoản quản trị, SSH key, token cá nhân, session, thiết bị tin cậy và credential được lưu trong công cụ phát triển.

### Thay đổi hệ thống và dịch vụ

- Service hoặc ứng dụng được retire.
- Workload chuyển sang identity provider hoặc secret manager mới.
- Database, API hoặc endpoint thay đổi cơ chế xác thực.
- Môi trường dev/test được tách khỏi production.
- Quyền truy cập hoặc ranh giới tin cậy bị thu hẹp.
- Pipeline, runner, host hoặc thiết bị được thay thế.
- Nhà cung cấp thay đổi hoặc chấm dứt tích hợp.

### Sự kiện bảo mật

- Secret xuất hiện trong repository, image, log, ticket hoặc build artifact.
- Có đăng nhập bất thường, truy cập từ vị trí hoặc thiết bị không mong đợi.
- Endpoint hoặc máy chủ lưu credential bị xâm nhập.
- Credential bị gửi nhầm cho người nhận không được phép.
- Phát hiện malware hoặc hành vi trích xuất secret.
- Có chỉ báo khai thác liên quan đến hệ thống phát hành token.

Trong tình huống nghi bị lộ, không chờ đến lịch xoay vòng thông thường. Thực hiện quy trình ứng phó sự cố và thu hồi theo mức độ khẩn cấp.

## 5. Inventory credential và quan hệ phụ thuộc

Không thể thu hồi an toàn nếu không biết credential nào đang tồn tại, ai sở hữu và thành phần nào sử dụng nó. Tổ chức nên duy trì inventory metadata của credential mà không lưu giá trị secret dạng rõ.

Thông tin tối thiểu:

| Trường | Nội dung |
|---|---|
| Credential ID | Định danh nội bộ hoặc ID do issuer cấp |
| Credential type | API key, certificate, token, SSH key, password... |
| Principal | User, service account, workload identity hoặc client |
| Issuer | Hệ thống tạo và quản lý credential |
| Consumer | Ứng dụng, job, host, pipeline hoặc integration sử dụng |
| Scope/permissions | Quyền và tài nguyên credential có thể truy cập |
| Environment | Dev, test, staging, production |
| Owner | Nhóm chịu trách nhiệm |
| Created/last used | Thời điểm tạo và lần sử dụng gần nhất |
| Expiration | Thời điểm hết hạn hoặc thời lượng hiệu lực |
| Dependencies | Secret store, cache, connection pool, replica, session |
| Revocation method | API hoặc quy trình dùng để thu hồi |
| Rotation/review date | Lịch xoay vòng và rà soát |
| Status | Active, staged, revoked, expired, exception |

Inventory cần giữ metadata như fingerprint certificate hoặc key ID, không lưu private key, password hay token thực tế. Log và ticket chỉ nên chứa ID hoặc phần nhận diện đã che, không ghi giá trị credential.

Đối với credential dùng chung, xác định từng consumer trước khi thay đổi. Nếu một key được dùng bởi nhiều service, việc thu hồi đột ngột có thể gây gián đoạn diện rộng. Đây cũng là dấu hiệu cần tách credential theo workload trong lần thay đổi tiếp theo.

## 6. Quy trình thu hồi có kiểm soát

Với thay đổi thông thường, áp dụng quy trình có kế hoạch để giảm nguy cơ ngắt dịch vụ.

### Bước 1: Xác định lý do và phạm vi

Ghi rõ sự kiện kích hoạt, credential cần thu hồi, principal, consumer, môi trường, quyền, tài nguyên và owner. Xác định đây là thay đổi định kỳ, thay đổi kiến trúc, offboarding hay sự cố bảo mật.

### Bước 2: Xác minh quyền sở hữu và dependency

Đối chiếu inventory, secret manager, cấu hình ứng dụng, pipeline, audit log và xác nhận từ owner. Tìm mọi nơi credential được sử dụng, kể cả job định kỳ, failover, backup và môi trường DR.

Không tìm kiếm bằng cách in toàn bộ secret ra terminal hoặc log. Dùng secret ID, key ID, fingerprint, tên biến cấu hình và metadata.

### Bước 3: Đánh giá tác động

Xác định request, job, tích hợp hoặc người dùng có thể bị ảnh hưởng. Đánh giá khả năng phát hành credential mới, thời gian propagation, thời gian tồn tại session và khả năng rollback.

### Bước 4: Chuẩn bị credential thay thế nếu cần

Tạo credential mới với quyền tối thiểu, thời hạn phù hợp và owner rõ ràng. Lưu vào secret manager hoặc cơ chế cấp phát được phê duyệt. Không gửi secret qua chat, email không mã hóa hoặc ticket.

### Bước 5: Chuyển consumer sang credential mới

Cập nhật ứng dụng, workload, pipeline, connection pool và integration. Với hệ thống có nhiều replica, triển khai theo từng nhóm hoặc rolling update. Xác minh consumer mới xác thực thành công bằng credential mới.

### Bước 6: Thu hồi credential cũ

Disable hoặc revoke tại issuer; xóa khỏi nơi cấp phát và cấu hình sử dụng; revoke session hoặc token dẫn xuất khi cần. Nếu có cơ chế denylist hoặc token introspection, cập nhật theo quy trình.

### Bước 7: Kiểm chứng

Thử xác thực bằng credential cũ trong môi trường và cách thức kiểm tra được phê duyệt. Kết quả cần cho thấy credential cũ bị từ chối. Xác minh credential mới hoạt động và workload không còn sử dụng credential cũ.

### Bước 8: Theo dõi và đóng thay đổi

Theo dõi lỗi xác thực, retry, job thất bại, cảnh báo và audit log. Cập nhật inventory, ticket, sơ đồ phụ thuộc và trạng thái credential. Đóng thay đổi khi bằng chứng đầy đủ.

## 7. Thu hồi khẩn cấp khi credential bị lộ

Khi có bằng chứng credential bị lộ hoặc đang bị lạm dụng, ưu tiên ngăn truy cập trái phép. Không trì hoãn thu hồi chỉ để giữ quy trình chuyển đổi thông thường.

Quy trình phản ứng:

1. Ghi nhận sự kiện, credential ID, principal, issuer và hệ thống liên quan.
2. Đánh giá quyền và tài nguyên credential có thể truy cập.
3. Thu hồi hoặc disable credential tại issuer bằng quyền ứng phó đã chuẩn bị.
4. Revoke session, refresh token, certificate hoặc token dẫn xuất theo khả năng nền tảng.
5. Chặn hoặc giới hạn đường truy cập bổ sung nếu cần, ví dụ disable principal hoặc cô lập workload.
6. Xoay vòng các secret khác có thể đã bị lộ cùng nguồn.
7. Kiểm tra audit log để xác định lần sử dụng bất thường và phạm vi ảnh hưởng.
8. Cấp credential mới sau khi đã xác minh consumer và môi trường sạch.
9. Theo dõi việc sử dụng credential cũ và xác nhận các request bị từ chối.
10. Lưu bằng chứng, nguyên nhân gốc và hành động phòng ngừa tái diễn.

Nếu một credential có quyền rất rộng, xem xét tạm thời disable principal hoặc thu hẹp quyền trước khi hoàn tất điều tra. Quyết định cần dựa trên tác động của việc ngắt truy cập và mức độ nguy hiểm của việc credential tiếp tục hoạt động.

Không xóa log hoặc dấu vết của credential bị lộ. Bảo toàn bằng chứng theo quy trình incident response. Không ghi lại secret thực tế vào báo cáo sự cố.

## 8. Thu hồi token, session và credential dẫn xuất

Một credential gốc có thể cấp ra nhiều vật chứng khác. Thu hồi credential gốc chưa chắc đã làm tất cả vật chứng đó mất hiệu lực.

### OAuth access token và refresh token

- Revoke refresh token hoặc token family để ngăn cấp access token mới.
- Kiểm tra resource server có introspection hoặc denylist không.
- Với JWT tự xác thực, xem xét thời gian hết hạn, key rotation và cơ chế thu hồi bổ sung.
- Nếu token có scope rộng hoặc nghi bị lạm dụng, có thể cần revoke grant hoặc session liên quan.
- Xác minh ứng dụng không tiếp tục dùng token đã cache.

Access token ngắn hạn giảm khoảng thời gian token bị lộ có thể được sử dụng. Tuy nhiên, refresh token có thể duy trì quyền truy cập lâu hơn nếu không được bảo vệ và thu hồi đúng cách.

### Session cookie

Xóa session phía server, revoke toàn bộ session của principal hoặc tăng session version để buộc phiên cũ không còn hợp lệ. Xóa cookie ở trình duyệt không đủ nếu server vẫn chấp nhận session ID cũ.

### Cloud temporary credentials

Disable access key dài hạn không nhất thiết hủy các session tạm thời đã được cấp. Kiểm tra thời hạn session, trust policy, session revocation hoặc deny policy theo khả năng của nền tảng. Với vai trò có quyền cao, ưu tiên cơ chế ngăn session cũ tiếp tục truy cập và kiểm tra audit log.

### SSH key và certificate

Gỡ public key khỏi tất cả điểm xác thực, bao gồm bastion, authorized_keys, automation và hệ thống quản lý tập trung. Với certificate, cập nhật trạng thái thu hồi tại CA và kiểm tra verifier có sử dụng CRL/OCSP hoặc cơ chế trust cập nhật kịp thời không.

## 9. Thu hồi API key và secret của workload

API key thường được lưu trong secret manager và phân phối tới nhiều consumer. Thu hồi cần phối hợp giữa issuer và các consumer.

Quy trình gợi ý:

- Xác định key ID, principal, scope và endpoint chấp nhận key.
- Liệt kê consumer theo inventory, cấu hình và log.
- Tạo key mới với scope tối thiểu nếu dịch vụ cần tiếp tục hoạt động.
- Cập nhật secret version trong secret manager.
- Triển khai consumer để đọc secret mới; xác nhận mọi replica đã cập nhật.
- Disable key cũ tại API provider.
- Xác minh request dùng key cũ bị từ chối.
- Xóa bản sao cũ khỏi cấu hình, pipeline variable, file và cache có thể kiểm soát.
- Theo dõi request lỗi và log xác thực sau thay đổi.

Với hệ thống hỗ trợ hai key đồng thời, có thể dùng giai đoạn overlap ngắn để chuyển đổi. Thời gian overlap phải có giới hạn và được ghi lại. Khi hoàn tất, disable key cũ ngay; không giữ hai key hoạt động vô thời hạn vì điều đó làm tăng số credential có thể bị lạm dụng.

## 10. Thu hồi database credential và kết nối đang mở

Thay password database không luôn kết thúc các kết nối đã xác thực. Connection pool có thể giữ session đang mở và tiếp tục thực hiện truy vấn bằng quyền đã cấp.

Khi thu hồi:

1. Xác định database role, principal, client và connection pool sử dụng credential.
2. Tạo credential hoặc role mới nếu cần duy trì hoạt động.
3. Cập nhật secret manager và triển khai consumer.
4. Revoke login hoặc đổi credential cũ.
5. Kết thúc session hiện hữu theo chính sách và quyền quản trị phù hợp.
6. Xác minh connection pool tái kết nối bằng credential mới.
7. Kiểm tra log để bảo đảm credential cũ không còn được chấp nhận.

Nếu database role dùng chung cho nhiều service, cân nhắc tách role theo workload. Không kết thúc toàn bộ kết nối production khi chưa hiểu tác động; dùng quy trình rolling hoặc maintenance window khi mức độ sự cố cho phép. Với credential bị lộ đang bị lạm dụng, thực hiện containment khẩn cấp theo incident response.

## 11. Thu hồi certificate và khóa mật mã

Certificate và key có thể bảo vệ TLS, xác thực client, ký artifact hoặc mã hóa dữ liệu. Thu hồi cần phân biệt certificate, private key, CA trust và dữ liệu đã được tạo trước đó.

Đối với certificate:

- Xác định serial number, issuer, subject, SAN, thời hạn và consumer.
- Phát hành certificate thay thế nếu dịch vụ cần tiếp tục.
- Thu hồi certificate tại CA bằng lý do phù hợp.
- Cập nhật CRL hoặc OCSP và kiểm tra verifier thực sự kiểm tra trạng thái.
- Loại bỏ certificate khỏi trust store, gateway, load balancer và workload không còn cần.
- Theo dõi lỗi handshake và kết nối còn sử dụng certificate cũ.

Đối với signing key, cần xác định verifier tin cậy key nào, artifact nào đã được ký và cách chuyển sang key mới. Đối với encryption key, không xóa key đang cần để giải mã dữ liệu đã mã hóa. Cần phân biệt ngừng dùng để mã hóa mới, thu hồi quyền sử dụng, disable key và hủy key theo quy trình quản lý khóa.

Hủy khóa mã hóa không thể đảo ngược có thể khiến dữ liệu mất khả năng giải mã. Đây là thay đổi có tác động cao, cần xác nhận backup, retention, yêu cầu pháp lý và kế hoạch khôi phục trước khi thực hiện.

## 12. Tự động hóa thu hồi trong vòng đời thay đổi

Tự động hóa giúp giảm credential mồ côi và rút ngắn thời gian phản ứng. Tuy nhiên, workflow phải có nguồn sự kiện tin cậy, quyền thực thi tối thiểu, audit log và cơ chế xử lý lỗi.

Các trigger thường dùng:

- HR/offboarding phát sự kiện tài khoản kết thúc.
- Service catalog đánh dấu service retired.
- Hệ thống IAM phát hiện quyền tạm thời hết hạn.
- Secret manager phát hiện credential quá hạn hoặc đến lịch rotation.
- Incident response xác nhận secret bị lộ.
- CMDB hoặc cloud event cho biết tài sản bị thay thế.
- Chủ sở hữu phê duyệt thay đổi principal hoặc phạm vi quyền.

Một workflow tự động có thể:

```mermaid
flowchart TD
    A["Sự kiện thay đổi"] --> B["Xác định principal và credential"]
    B --> C["Đối chiếu owner, consumer, scope"]
    C --> D{"Khẩn cấp?"}
    D -- "Có" --> E["Disable / revoke ngay"]
    D -- "Không" --> F["Cấp credential thay thế"]
    F --> G["Chuyển consumer và kiểm tra"]
    G --> H["Revoke credential cũ"]
    E --> I["Revoke session/token dẫn xuất"]
    H --> I
    I --> J["Kiểm thử từ chối và kiểm tra log"]
    J --> K["Cập nhật inventory, đóng change"]
```

Không để một event thiếu định danh tự động xóa credential hàng loạt. Nếu mapping không chắc chắn, chuyển sang trạng thái cần xác minh hoặc quy trình phê duyệt. Các hành động khẩn cấp cần có quyền break-glass được kiểm soát và lưu dấu.

## 13. Kiểm chứng thu hồi

Một thao tác revoke API trả về thành công chỉ chứng minh issuer đã nhận yêu cầu. Cần xác minh resource server và consumer thực sự từ chối credential cũ.

Ma trận kiểm tra:

| Kiểm tra | Cách thực hiện | Kết quả mong đợi |
|---|---|---|
| Issuer status | Tra cứu credential ID tại issuer | Revoked/disabled |
| Authentication | Thử request kiểm soát bằng credential cũ | Bị từ chối |
| Replacement | Dùng credential mới từ consumer đại diện | Thành công theo scope mới |
| Session | Kiểm tra session cũ | Bị hủy hoặc hết hiệu lực theo policy |
| Refresh token | Thử refresh bằng token cũ | Bị từ chối |
| Cache | Kiểm tra gateway, secret cache và replica | Không còn sử dụng credential cũ |
| Runtime | Kiểm tra process, Pod, job và connection pool | Đã chuyển sang credential mới |
| Audit | Tìm lần dùng credential sau thời điểm revoke | Không có sử dụng hợp lệ; request cũ bị ghi nhận từ chối |
| Dependency | Kiểm tra backup, DR và integration | Không còn consumer phụ thuộc credential cũ |

Thử credential cũ chỉ trong môi trường và phạm vi được phép. Không đưa token thật vào command history, ticket hoặc log. Có thể dùng client kiểm thử có khả năng che giá trị credential và chỉ lưu HTTP status, request ID cùng thời điểm.

Đối với token JWT tự chứa, thử request đến resource server là cần thiết để xác minh hành vi thực tế. Kiểm tra token signature hoặc trạng thái trong issuer riêng lẻ không chứng minh mọi resource server đã ngừng chấp nhận token đó.

## 14. Thời gian propagation và giới hạn thu hồi

Thu hồi có thể không tức thời do cache, replication, session store, gateway hoặc verifier hoạt động độc lập.

Các yếu tố cần đo:

- Thời gian issuer cập nhật trạng thái.
- Thời gian replica nhận thay đổi.
- TTL của cache hoặc session.
- Thời gian token còn hiệu lực.
- Chu kỳ đồng bộ CRL/OCSP.
- Thời gian rolling restart hoặc cập nhật workload.
- Kết nối dài hạn và connection pool.
- Verifier ngoại tuyến hoặc không kiểm tra trạng thái thu hồi.

Đặt mục tiêu propagation theo loại credential và mức độ rủi ro. Credential có quyền cao hoặc đang bị lộ cần cơ chế thu hồi nhanh hơn. Với token có thời hạn dài, cân nhắc giảm lifetime, introspection hoặc denylist theo kiến trúc.

Nếu nền tảng không hỗ trợ thu hồi ngay, dùng biện pháp giảm thiểu bổ sung như disable principal, thu hẹp policy, chặn đường truy cập, rotate signing key theo kế hoạch hoặc cô lập workload. Ghi rõ thời gian còn rủi ro và người chịu trách nhiệm.

## 15. Rollback, continuity và tránh lockout

Thu hồi credential có thể làm gián đoạn dịch vụ nếu dependency bị bỏ sót. Kế hoạch thay đổi cần cân bằng continuity với yêu cầu ngăn credential cũ tiếp tục hoạt động.

Với thay đổi có kế hoạch:

- Tạo credential thay thế trước khi vô hiệu hóa credential cũ.
- Kiểm tra quyền mới không rộng hơn yêu cầu.
- Cập nhật từng consumer hoặc replica.
- Xác nhận health check, job và tích hợp.
- Revoke credential cũ sau khi chuyển đổi.
- Theo dõi và giữ khả năng khôi phục bằng credential mới hoặc quy trình cấp phát lại.

Không rollback bằng cách bật lại credential đã bị lộ hoặc bị thu hồi vì lý do bảo mật. Nếu credential mới gây lỗi, cấp một credential thay thế khác, sửa cấu hình hoặc khôi phục workload theo phương án an toàn. Với credential cũ bị nghi xâm phạm, ưu tiên containment hơn continuity và phối hợp incident commander/owner để quyết định.

Đối với offboarding, bảo đảm có tài khoản quản trị dự phòng được kiểm soát để tránh tự khóa tổ chức. Tài khoản khẩn cấp phải có owner, MFA, giám sát và kiểm tra định kỳ.

## 16. Quản lý bằng chứng và audit trail

Bằng chứng thu hồi cần đủ để người khác xác minh được hành động đã diễn ra và tác động thực tế.

Ghi nhận:

- Change/incident ID và lý do thu hồi.
- Credential ID hoặc fingerprint, không ghi secret thực tế.
- Principal, issuer, consumer và owner.
- Thời điểm yêu cầu, thời điểm issuer xác nhận và thời điểm xác minh tại resource server.
- API/action đã thực hiện và kết quả.
- Credential thay thế và phạm vi quyền mới.
- Session/token dẫn xuất đã xử lý.
- Kết quả kiểm thử credential cũ và mới.
- Các consumer, replica hoặc cache đã kiểm tra.
- Ngoại lệ, propagation delay và rủi ro còn lại.
- Người thực hiện, người phê duyệt và người xác minh.

Log phải được bảo vệ khỏi sửa đổi trái phép và chỉ cấp quyền truy cập theo nhu cầu. Không ghi password, access token, refresh token, private key hoặc secret dạng rõ. Nếu cần đối chiếu, dùng credential ID, key ID hoặc fingerprint.

## 17. Chỉ số theo dõi

Các chỉ số giúp đánh giá hiệu quả quản lý vòng đời credential:

- Số credential active không có owner.
- Số credential không có lần sử dụng hợp lệ trong cửa sổ rà soát.
- Tỷ lệ credential có expiration hoặc lịch review rõ ràng.
- Thời gian trung vị từ sự kiện offboarding đến khi thu hồi hoàn tất.
- Thời gian từ phát hiện lộ secret đến khi issuer và resource server từ chối.
- Tỷ lệ consumer chuyển sang credential mới trước khi credential cũ bị revoke trong thay đổi có kế hoạch.
- Số session/token dẫn xuất chưa được xử lý sau thu hồi.
- Số request tiếp tục dùng credential cũ sau thời điểm revoke.
- Số ngoại lệ quá hạn.
- Tỷ lệ thay đổi có bằng chứng kiểm chứng và audit trail đầy đủ.
- Tỷ lệ service dùng credential riêng theo workload thay vì key dùng chung.

Không chỉ đo số credential bị xóa. Thu hồi có thể không hiệu quả nếu secret còn hoạt động ở issuer khác, token dẫn xuất còn hiệu lực hoặc consumer vẫn dùng bản sao cũ.

## 18. Lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Xóa secret khỏi vault nhưng không revoke tại issuer | Credential vẫn được hệ thống đích chấp nhận | Revoke/disable tại nguồn xác thực |
| Disable user nhưng giữ session | Phiên cũ tiếp tục hoạt động | Revoke session và token dẫn xuất |
| Đổi password nhưng không kết thúc kết nối | Connection pool tiếp tục sử dụng phiên đã xác thực | Revoke role/session và kiểm tra pool |
| Chỉ rotate mà không revoke key cũ | Hai credential cùng hoạt động vô thời hạn | Đặt thời gian overlap và xác minh revoke |
| Không tìm đủ consumer | Job hoặc service phụ thuộc bị gián đoạn | Dùng inventory, logs và owner xác nhận |
| Thu hồi certificate nhưng verifier không kiểm tra trạng thái | Certificate cũ vẫn được chấp nhận | Kiểm tra CRL/OCSP, trust store và cache |
| Log giá trị secret trong ticket | Tạo thêm bản sao credential có thể bị lộ | Dùng ID/fingerprint và che dữ liệu |
| Revoke token gốc nhưng quên refresh token | Token mới tiếp tục được cấp | Revoke grant hoặc token family |
| Dùng lại credential bị lộ để rollback | Khôi phục đường truy cập cho kẻ tấn công | Cấp credential mới và khôi phục an toàn |
| Không xác minh propagation | Một số replica vẫn chấp nhận credential cũ | Kiểm tra từng verifier, region và cache |
| Không cập nhật inventory | Credential mồ côi tái xuất hiện | Cập nhật lifecycle và owner sau thay đổi |

## 19. Checklist thực hiện

### Trước khi thu hồi

- [ ] Xác định sự kiện thay đổi và lý do thu hồi.
- [ ] Xác định credential ID, principal, issuer, scope và môi trường.
- [ ] Liệt kê mọi consumer, session, token dẫn xuất, cache và replica.
- [ ] Xác định owner và người phê duyệt.
- [ ] Đánh giá mức độ khẩn cấp và tác động continuity.
- [ ] Chuẩn bị credential thay thế nếu hệ thống cần tiếp tục hoạt động.
- [ ] Xác định cơ chế revoke và thời gian propagation.

### Trong khi thu hồi

- [ ] Cập nhật consumer sang credential mới theo kế hoạch.
- [ ] Xác minh consumer hoạt động bằng credential mới.
- [ ] Revoke/disable credential cũ tại issuer.
- [ ] Revoke session, refresh token hoặc certificate liên quan.
- [ ] Xóa bản sao credential cũ khỏi cấu hình và secret store theo quy trình.
- [ ] Không ghi giá trị secret vào log hoặc ticket.

### Sau khi thu hồi

- [ ] Kiểm thử credential cũ bị từ chối.
- [ ] Xác minh credential mới chỉ có scope cần thiết.
- [ ] Kiểm tra cache, replica, workload và kết nối đang mở.
- [ ] Rà soát audit log sau thời điểm thu hồi.
- [ ] Cập nhật inventory và trạng thái lifecycle.
- [ ] Ghi bằng chứng, ngoại lệ và rủi ro còn lại.
- [ ] Đóng change/incident khi tiêu chí hoàn thành đạt.

## 20. Bài tập thực hành

**Bài tập 1: Lập inventory credential**

Chọn một service trong môi trường thử nghiệm. Liệt kê credential ID, issuer, principal, scope, consumer, owner, expiration và cách revoke. Không đưa giá trị secret vào tài liệu.

**Bài tập 2: Lập kế hoạch rotate và revoke API key**

Giả lập một API key được dùng bởi ba replica. Thiết kế bước cấp key mới, cập nhật từng replica, xác minh hoạt động, revoke key cũ và kiểm tra request từ key cũ bị từ chối.

**Bài tập 3: Thu hồi token và session**

Mô tả luồng OAuth gồm access token, refresh token và session cookie. Xác định thành phần nào phải revoke, giới hạn của JWT tự chứa và cách xác minh resource server không còn chấp nhận token cũ.

**Bài tập 4: Xử lý secret bị lộ**

Giả lập secret test bị đưa vào repository. Viết trình tự containment, revoke, kiểm tra log, xoay vòng secret liên quan, loại bỏ secret khỏi build và xác minh không còn consumer dùng credential cũ.

**Bài tập 5: Đóng change bằng bằng chứng**

Tạo checklist kiểm chứng cho một certificate hoặc database credential. Ghi lại issuer response, kết quả xác thực cũ/mới, propagation time, audit log và trạng thái inventory.

**Tiêu chí hoàn thành**

Người học hoàn thành khi có thể xác định đầy đủ credential và dependency, chọn đúng cơ chế thu hồi, duy trì hoạt động bằng credential thay thế khi phù hợp, xử lý token/session dẫn xuất, chứng minh credential cũ bị từ chối và lưu được audit trail.

## Thuật ngữ

- **Credential:** Vật chứng hoặc thông tin được dùng để xác thực principal.
- **Issuer:** Hệ thống phát hành và quản lý credential.
- **Principal:** Danh tính đang yêu cầu truy cập.
- **Revocation:** Hành động làm credential không còn được chấp nhận.
- **Rotation:** Thay credential hiện tại bằng credential mới và loại bỏ credential cũ.
- **Access token:** Token được dùng để truy cập resource server.
- **Refresh token:** Token dùng để yêu cầu cấp access token mới.
- **Session revocation:** Hủy phiên đã xác thực để phiên cũ không còn được chấp nhận.
- **CRL:** Certificate Revocation List, danh sách certificate đã bị thu hồi.
- **OCSP:** Online Certificate Status Protocol, cơ chế truy vấn trạng thái certificate.
- **Propagation delay:** Khoảng thời gian thay đổi trạng thái cần để lan tới các thành phần xác minh.
- **Break-glass access:** Quyền truy cập khẩn cấp được kiểm soát, giám sát và ghi nhận.

Thu hồi credential chỉ hoàn tất khi hệ thống phát hành đã vô hiệu hóa vật chứng, các phiên hoặc token dẫn xuất được xử lý theo chính sách, consumer không còn sử dụng bản cũ và kiểm thử xác nhận request bằng credential cũ bị từ chối. Gắn các bước này vào vòng đời thay đổi giúp tổ chức loại bỏ quyền truy cập không còn cần thiết và duy trì khả năng truy vết khi có sự cố.

