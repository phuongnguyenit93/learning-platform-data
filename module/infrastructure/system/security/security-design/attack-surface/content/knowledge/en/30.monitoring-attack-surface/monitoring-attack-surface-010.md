# Credential exposure monitoring

## Mục tiêu

Credential như password, API key, access token, refresh token, private key, certificate và secret của service account cho phép người hoặc workload chứng minh danh tính và truy cập tài nguyên. Khi credential xuất hiện trong source code, log, artifact, ticket, image, thiết bị hoặc kho lưu trữ không được bảo vệ, người không có thẩm quyền có thể sử dụng nó để chiếm quyền truy cập. Một credential bị lộ có thể mở rộng đường tấn công từ một repository hoặc endpoint đến nhiều service và dữ liệu khác.

Credential exposure monitoring là hoạt động phát hiện dấu hiệu credential xuất hiện ngoài vị trí được phép, đánh giá khả năng còn hiệu lực và phạm vi quyền, sau đó phối hợp thu hồi, xoay vòng và điều tra việc sử dụng. Chương trình cần kết hợp secret scanning với telemetry từ identity provider, cloud audit, CI/CD, repository, endpoint và hệ thống lưu trữ.

Sau bài học, người học có thể:

- Nhận diện nơi credential có thể bị lộ trong vòng đời phát triển và vận hành.
- Thiết lập nguồn dữ liệu và quy tắc phát hiện credential exposure.
- Phân loại phát hiện theo loại credential, trạng thái, quyền và mức phơi lộ.
- Xử lý credential bị lộ an toàn, hạn chế lan truyền và điều tra việc sử dụng.
- Đo lường độ bao phủ, thời gian phát hiện và hiệu quả xoay vòng.

## 1. Credential exposure là rủi ro của bề mặt tấn công

Credential tạo liên kết tin cậy giữa người dùng, ứng dụng, service và tài nguyên. Credential bị lộ có thể cho phép kẻ tấn công bỏ qua một số bước kiểm soát ban đầu, giả mạo workload hoặc sử dụng quyền đã được cấp. Mức độ tác động phụ thuộc vào loại credential, thời hạn, scope, audience, quyền, điều kiện mạng và khả năng thu hồi.

Credential có thể bị lộ qua nhiều con đường:

| Vị trí | Ví dụ | Rủi ro |
|---|---|---|
| Source code | API key hoặc private key được commit | Credential có thể tồn tại trong lịch sử Git và fork |
| Repository metadata | Pull request, issue, snippet hoặc CI log | Nội dung có thể được chia sẻ rộng hoặc lưu lâu |
| CI/CD | Variable, build log, artifact và runner workspace | Token có thể bị lộ trong quá trình build/deploy |
| Container/image | File cấu hình, layer hoặc environment | Secret có thể còn trong image đã phân phối |
| Application log | Authorization header, URL query hoặc exception | Secret bị nhân bản vào hệ thống log và bản sao lưu |
| Cloud/configuration | User data, template, state file hoặc snapshot | Credential có thể lộ qua quyền đọc cấu hình |
| Client/device | Mobile app, desktop config, browser storage | Secret được phân phối đến môi trường không tin cậy |
| Ticket/chat/document | Nội dung trao đổi, ảnh chụp hoặc tệp đính kèm | Credential bị sao chép sang nhiều nơi |
| Backup/export | Dump, archive hoặc bản sao cũ | Credential vẫn tồn tại sau khi đã xóa bản chính |
| Third-party integration | Webhook secret, partner key hoặc SaaS token | Phạm vi lộ có thể vượt khỏi hệ thống nội bộ |

Không phải mọi chuỗi trông giống secret đều là credential đang hoạt động. Chương trình cần xác minh ngữ cảnh và trạng thái mà không làm lộ thêm giá trị bí mật.

## 2. Xác định loại credential và mức tác động

Phân loại credential để hiểu cách xác minh và xử lý:

| Loại | Đặc điểm cần ghi nhận |
|---|---|
| User password | Tài khoản, trạng thái, MFA, lần đổi gần nhất và chính sách đăng nhập |
| API key | Provider, project, scope, quota, thời hạn và khả năng revoke |
| Access token | Issuer, audience, scope, subject, expiry và trạng thái phiên |
| Refresh token | Khả năng tạo access token mới và cơ chế rotation/reuse detection |
| Service account credential | Workload, role, tài nguyên và thời hạn credential |
| SSH/private key | Principal, certificate/CA, nơi cài public key và quyền tương ứng |
| TLS/client certificate | Subject, issuer, SAN, thời hạn và mục đích sử dụng |
| Signing/encryption key | Hệ thống phụ thuộc, key version, khả năng thay thế và tác động dữ liệu |
| Webhook/shared secret | Đối tác, endpoint, chữ ký, replay protection và quy trình đổi secret |

Đánh giá rủi ro dựa trên:

- Credential có còn hiệu lực hoặc có thể được đổi mới không.
- Quyền truy cập, scope, role, audience và tài nguyên có thể chạm tới.
- Credential có thuộc tài khoản đặc quyền, production hoặc hệ thống trọng yếu không.
- Vị trí lộ có public, chia sẻ nội bộ rộng hay chỉ trong kho kiểm soát.
- Thời gian credential có thể đã bị truy cập và số bản sao có thể tồn tại.
- Có dấu hiệu sử dụng bất thường trước hoặc sau thời điểm phát hiện không.
- Khả năng thu hồi, xoay vòng và chuyển workload sang credential mới.

Một token có thời hạn ngắn vẫn có thể gây tác động lớn trong thời gian còn hiệu lực. Một private key không thể revoke theo cách của API key có thể đòi hỏi thay certificate, key pair hoặc trust chain. Vì vậy, loại credential quyết định quy trình xử lý.

## 3. Thiết lập phạm vi và nguồn dữ liệu

Lập danh sách nơi credential được tạo, lưu, truyền và sử dụng. Phạm vi có thể gồm repository, organization, package registry, CI/CD, artifact store, container registry, cloud account, secret manager, log platform, endpoint, backup, ticketing và dịch vụ bên thứ ba.

Nguồn dữ liệu nên kết hợp:

| Nguồn | Tín hiệu phát hiện |
|---|---|
| Secret scanning repository | Chuỗi có định dạng key/token, entropy cao và mẫu provider |
| Git history | Credential trong commit cũ, branch, tag hoặc file đã xóa |
| CI/CD audit | Secret variable mới, log chứa token hoặc job truy cập secret bất thường |
| Artifact/container scanning | Secret trong filesystem, image layer, package hoặc build output |
| Log/DLP scanning | Credential trong application log, trace, ticket hoặc file chia sẻ |
| Secret manager audit | Secret được đọc, export, thay đổi policy hoặc tạo phiên truy cập mới |
| Identity/provider audit | Token/key được tạo, dùng, đổi scope, rotate hoặc revoke |
| Cloud audit | Principal sử dụng credential từ IP, region hoặc workload bất thường |
| Endpoint/EDR | File credential, process access hoặc hành vi thu thập secret đáng ngờ |
| External exposure monitoring | Credential của tổ chức xuất hiện trong nguồn public được phép theo dõi |

Xác định chủ sở hữu, tần suất, retention, phạm vi quét và giới hạn quyền cho mỗi nguồn. Không quét dữ liệu của bên thứ ba ngoài phạm vi được phép. Với repository public hoặc dịch vụ ngoài tổ chức, chỉ dùng nguồn và phương pháp mà tổ chức có quyền theo dõi.

## 4. Phát hiện credential exposure

Kết hợp nhiều phương pháp để giảm false positive:

- **Pattern/signature matching:** nhận diện cấu trúc key, token, private key header hoặc credential format của provider.
- **Entropy/context:** tìm chuỗi ngẫu nhiên cao trong trường có tên như `secret`, `token`, `password` hoặc `authorization`.
- **File/content inspection:** kiểm tra source, config, environment dump, archive, image layer và log.
- **Provider validation:** nếu provider hỗ trợ, xác minh metadata hoặc trạng thái credential bằng API an toàn, tránh sử dụng credential để thực hiện hành động nghiệp vụ.
- **Usage correlation:** đối chiếu thời điểm lộ với audit log đăng nhập, token issuance, API call và thay đổi quyền.
- **Historical search:** tìm commit, artifact, cache và bản sao có thể còn giữ credential đã xóa khỏi bản hiện tại.

Không chỉ tìm secret trong file có tên rõ ràng. Credential có thể được nối chuỗi, encode, chia nhỏ hoặc nằm trong URL, header, command line và metadata. Tuy nhiên, không nên giải mã hoặc kiểm tra nội dung theo cách tạo thêm bản sao không cần thiết. Quy tắc phát hiện phải được thử nghiệm trên dữ liệu mẫu và có cơ chế đánh dấu false positive.

Khi phát hiện, chỉ lưu fingerprint, loại credential, nguồn, vị trí, thời điểm và một phần định danh đã che. Không đưa toàn bộ giá trị secret vào alert, ticket, chat hoặc log của scanner. Hạn chế quyền truy cập bằng chứng vì chính báo cáo phát hiện cũng có thể trở thành nơi lộ credential.

## 5. Thiết kế cảnh báo có ngữ cảnh

Một alert credential exposure nên có:

- Mã phát hiện và loại credential.
- Nguồn lộ: repository, commit, file, artifact, log hoặc hệ thống khác.
- Owner của repository, service, account hoặc integration.
- Thời điểm đầu tiên và lần cuối quan sát.
- Trạng thái xác minh: pattern-only, provider-confirmed, expired, revoked hoặc unknown.
- Mức quyền, scope, environment và tài nguyên có thể truy cập.
- Mức phơi lộ của nguồn và số bản sao có thể tồn tại.
- Dấu hiệu sử dụng bất thường và liên kết audit evidence.
- Hướng xử lý, người chịu trách nhiệm và thời hạn mục tiêu.

Không đưa secret value vào alert. Nếu cần người xử lý truy cập bằng chứng gốc, dùng kho bảo mật có audit và quyền hạn chế. Alert cần có correlation ID để liên kết scanner, identity provider, cloud audit và incident case.

Phân loại ưu tiên:

| Mức | Tình huống điển hình | Hành động ban đầu |
|---|---|---|
| Critical | Credential production đặc quyền, signing key hoặc token có dấu hiệu đang bị lạm dụng | Kích hoạt ứng phó khẩn, thu hồi/khóa theo runbook và xác định phạm vi |
| High | Credential còn hiệu lực xuất hiện trong nguồn public hoặc repository chia sẻ rộng | Xác minh nhanh, thu hồi hoặc rotate, kiểm tra audit usage |
| Medium | Credential có scope hạn chế trong vùng nội bộ được kiểm soát | Giao owner xử lý theo SLA, xác minh trạng thái và bản sao |
| Low/Review | Mẫu giả, test value hoặc credential đã hết hạn và có bằng chứng | Xác minh false positive, lưu lý do và theo dõi nếu còn bản sao |

Mức ưu tiên cuối cùng cần dựa trên quyền và bằng chứng. Credential không rõ trạng thái không được mặc định là đã hết hiệu lực.

## 6. Quy trình xử lý khi credential bị lộ

Xử lý credential cần hạn chế thời gian kẻ tấn công có thể sử dụng và ngăn secret lan truyền thêm. Quy trình cơ bản:

1. **Xác nhận:** kiểm tra loại credential, nguồn lộ, owner và khả năng còn hiệu lực. Không sao chép secret sang kênh trao đổi.
2. **Đánh giá phạm vi:** xác định quyền, tài nguyên, workload, môi trường và hệ thống phụ thuộc.
3. **Containment:** thu hồi, khóa, vô hiệu hóa hoặc giới hạn credential theo runbook; ưu tiên hành động khẩn với credential đặc quyền đang bị lạm dụng.
4. **Rotation:** tạo credential mới qua secret manager hoặc quy trình được kiểm soát; cập nhật consumer hợp lệ.
5. **Remove exposure:** xóa secret khỏi nguồn hiện tại và các vị trí sao chép có thể kiểm soát; làm sạch history/artifact theo quy trình phù hợp.
6. **Investigate:** rà soát audit log, API usage, login, token issuance, data access và thay đổi quyền trong khoảng thời gian liên quan.
7. **Verify:** xác nhận credential cũ không còn dùng được, workload hợp lệ hoạt động với credential mới và không còn bản sao chưa xử lý.
8. **Close:** lưu bằng chứng, owner, thời điểm, quyết định và kết quả kiểm tra.

Xóa secret khỏi commit mới nhất không làm credential cũ mất hiệu lực. Git history, fork, cache, artifact, log và backup có thể vẫn giữ giá trị bí mật. Việc xóa lịch sử cần phối hợp với người quản lý repository và consumer; thu hồi/rotate credential vẫn là biện pháp trọng yếu.

## 7. Rotation và quản lý phụ thuộc

Rotation phải tính đến mọi consumer. Trước khi thay credential, xác định service, job, integration, region và môi trường đang dùng nó. Dùng quy trình cập nhật có thể kiểm soát để tránh downtime hoặc tạo credential mới với quyền rộng hơn cần thiết.

Một quy trình rotation an toàn gồm:

- Tạo credential mới với scope tối thiểu và thời hạn phù hợp.
- Lưu vào secret manager được phê duyệt, kiểm soát quyền đọc và audit.
- Cập nhật consumer theo từng nhóm hoặc dùng giai đoạn overlap ngắn nếu provider hỗ trợ.
- Kiểm tra hoạt động hợp lệ bằng health check và telemetry.
- Thu hồi credential cũ sau khi xác nhận consumer đã chuyển đổi.
- Xác minh credential cũ bị từ chối và không còn request sử dụng nó.
- Cập nhật inventory, owner, expiry và lịch rotation.

Với signing key, encryption key hoặc certificate có nhiều phụ thuộc, lập kế hoạch thay thế theo trust chain và dữ liệu đã được bảo vệ. Không thu hồi một khóa mã hóa trước khi đánh giá khả năng giải mã dữ liệu hiện có và kế hoạch re-encryption. Nếu nghi ngờ khóa ký bị lộ, đánh giá artifact/chữ ký đã phát hành trong khoảng thời gian liên quan.

## 8. Tương quan với hành vi sử dụng credential

Phát hiện chuỗi bí mật mới chỉ cho biết có khả năng lộ. Để đánh giá tác động, tương quan với hoạt động identity và resource:

- Đăng nhập từ IP, thiết bị, region hoặc ASN không thường gặp.
- Token được cấp hoặc refresh ngoài lịch vận hành.
- API call mới, scope tăng hoặc truy cập resource ngoài chức năng.
- Tạo principal, key, certificate hoặc role mới.
- Đọc/export dữ liệu lớn, truy cập secret khác hoặc thay đổi policy.
- Sử dụng credential sau thời điểm secret được commit, chia sẻ hoặc phát hiện.
- Nhiều credential cùng owner hoặc cùng repository xuất hiện trong một sự kiện.

Không kết luận xâm nhập chỉ từ một địa chỉ IP lạ. Dùng danh tính, device posture, workload identity, request context, change window và hành vi trước đó để đánh giá. Đồng bộ thời gian giữa nguồn log để tái dựng chính xác trình tự sự kiện.

## 9. Phòng ngừa và giảm phạm vi lộ

Credential exposure monitoring cần đi cùng kiểm soát phòng ngừa:

- Dùng secret manager hoặc workload identity thay cho hardcode.
- Cấp credential ngắn hạn, scope tối thiểu và audience cụ thể khi nền tảng hỗ trợ.
- Bật secret scanning trước commit và ở server-side repository.
- Chặn commit hoặc build khi phát hiện credential có khả năng hoạt động, kèm quy trình false positive.
- Mask secret trong CI/CD log, command output, trace và exception.
- Không đưa secret vào client bundle, mobile binary, public image hoặc URL.
- Giới hạn quyền đọc variable, runner, artifact và secret store.
- Dùng credential riêng cho từng service/environment để giảm blast radius.
- Theo dõi expiry, rotation và owner; xóa credential không còn dùng.
- Đào tạo nhóm phát triển về xử lý secret và quy trình báo cáo lộ lọt.

Nếu một credential phải được phân phối đến client không tin cậy, xem lại mô hình thiết kế: dùng backend mediation, token ngắn hạn hoặc quyền giới hạn theo user/resource thay cho secret dùng chung. Không có scanner nào thay thế được việc giảm số nơi credential xuất hiện.

## 10. Ví dụ: API key bị commit vào repository

Một developer commit file cấu hình có chứa API key của service production vào repository nội bộ. Secret scanner phát hiện mẫu provider và tạo alert với repository, commit ID, file path, owner và fingerprint đã che. Identity audit cho thấy key được dùng từ một địa chỉ IP chưa từng xuất hiện sau thời điểm commit.

Đội ứng phó xác minh key thuộc production và có quyền đọc dữ liệu khách hàng. Owner phối hợp thu hồi key, tạo key mới có scope hẹp hơn trong secret manager và cập nhật service consumer. Đội bảo mật rà soát API call, truy cập dữ liệu và thay đổi quyền từ thời điểm credential có thể bị lộ; đồng thời tìm key trong Git history, fork, CI log và artifact. Repository được cập nhật để bỏ secret, nhưng việc xóa lịch sử không được coi là thay thế cho thu hồi key.

Sau rotation, nhóm kiểm tra key cũ bị từ chối, service hợp lệ hoạt động bằng key mới và không còn consumer nào dùng credential cũ. Pipeline được bổ sung secret scanning ở pull request và server-side, còn alert được liên kết với incident record để theo dõi hành động phòng ngừa.

## 11. Chỉ số vận hành

Theo dõi hiệu quả bằng các chỉ số có phạm vi và mẫu số rõ ràng:

| Chỉ số | Ý nghĩa |
|---|---|
| Secret scanning coverage | Tỷ lệ repository, branch, image và pipeline nằm trong phạm vi quét |
| Credential owner coverage | Tỷ lệ credential được quản lý có owner và mục đích |
| Detection latency | Thời gian từ khi credential xuất hiện đến khi được phát hiện |
| Revocation/rotation time | Thời gian từ xác nhận exposure đến khi credential cũ mất hiệu lực |
| Active exposure count | Số credential còn hiệu lực được xác nhận xuất hiện ngoài vị trí được phép |
| Historical exposure count | Số phát hiện cũ còn bản sao trong history, artifact hoặc backup |
| Usage investigation coverage | Tỷ lệ incident có rà soát audit usage và resource access |
| False positive rate | Tỷ lệ phát hiện được xác nhận là mẫu giả hoặc không phải credential |
| Expired credential count | Số credential hết hạn hoặc không còn dùng nhưng chưa được thu hồi |

Không tối ưu bằng cách chỉ giảm số alert. Theo dõi cả độ bao phủ nguồn, phát hiện bị bỏ sót, thời gian thu hồi và tỷ lệ credential không có owner. Kiểm tra mẫu alert đã đóng để bảo đảm secret value không bị ghi vào ticket hoặc log.

## 12. Những lỗi thường gặp

- **Chỉ quét nhánh hiện tại:** bỏ sót secret trong Git history, fork, tag và artifact. Mở rộng kiểm tra theo phạm vi được phép.
- **Xóa secret nhưng không rotate:** credential vẫn có thể được sử dụng. Thu hồi hoặc vô hiệu hóa và xác minh trạng thái.
- **Đưa giá trị secret vào alert:** tạo thêm nơi lộ. Chỉ lưu fingerprint, metadata và liên kết đến kho bằng chứng hạn chế.
- **Chỉ dựa vào regex:** bỏ sót định dạng mới hoặc tạo false positive. Kết hợp pattern, context, provider metadata và owner review.
- **Không kiểm tra usage:** bỏ sót hành vi truy cập sau khi lộ. Tương quan identity, API và data audit.
- **Rotate mà không tìm consumer:** gây gián đoạn hoặc để lại credential cũ ở workload khác. Lập inventory phụ thuộc trước khi đóng vòng rotation.
- **Chỉ xóa file khỏi repository:** secret có thể còn trong log, image, cache, fork và backup. Xác định và xử lý các bản sao.
- **Dùng một credential cho nhiều môi trường:** làm tăng phạm vi ảnh hưởng. Tách credential theo service, environment và mục đích.
- **Không giám sát scanner:** nguồn quét bị lỗi tạo điểm mù. Theo dõi sức khỏe và độ bao phủ của pipeline.
- **Coi credential hết hạn là không còn rủi ro:** bản sao khác hoặc refresh mechanism có thể còn hiệu lực. Xác minh trạng thái ở provider.

## 13. Checklist credential exposure monitoring

- [ ] Lập inventory loại credential, owner, scope, expiry và consumer.
- [ ] Xác định repository, CI/CD, image, log, cloud, endpoint, backup và third-party source.
- [ ] Bật secret scanning cho code, history, artifact và container trong phạm vi.
- [ ] Thu thập audit từ secret manager, identity provider, cloud và API provider.
- [ ] Phát hiện theo pattern, context và provider metadata; kiểm soát false positive.
- [ ] Không đưa secret value vào alert, log hoặc ticket.
- [ ] Ưu tiên credential production, đặc quyền, public exposure và dấu hiệu bị lạm dụng.
- [ ] Có runbook xác nhận, containment, revoke, rotate, investigate và verify.
- [ ] Tìm bản sao trong history, fork, artifact, log, cache và backup.
- [ ] Xác minh credential cũ không còn hiệu lực và consumer đã chuyển đổi.
- [ ] Cập nhật inventory, owner, expiry và quy trình phòng ngừa.
- [ ] Theo dõi coverage, detection latency, rotation time và usage investigation.

## Kết luận

Credential exposure monitoring giúp phát hiện sớm bí mật xuất hiện ngoài vị trí được phép và giới hạn tác động khi credential có thể bị sử dụng trái phép. Chương trình hiệu quả kết hợp secret scanning với audit identity, cloud, CI/CD và runtime; đánh giá quyền cùng phạm vi phụ thuộc; sau đó thu hồi, xoay vòng, tìm bản sao và điều tra việc sử dụng. Bảo vệ giá trị bí mật trong chính quy trình phát hiện và duy trì inventory có owner giúp giảm nguy cơ một lần lộ credential trở thành đường tấn công kéo dài.
