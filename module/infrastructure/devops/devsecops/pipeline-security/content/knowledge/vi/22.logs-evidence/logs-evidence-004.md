# Giới hạn truy cập báo cáo có mã nguồn, đường dẫn hoặc thông tin nội bộ

Báo cáo từ CI/CD thường chứa nhiều thông tin nhạy cảm hơn một bản tóm tắt trạng thái. Scanner có thể đính kèm source snippet, tên file, đường dẫn tuyệt đối, cấu trúc repository, dependency nội bộ, hostname, URL registry, tên cluster, account ID, cấu hình IAM, log command hoặc metadata của secret. Những dữ liệu này giúp developer và security engineer điều tra, nhưng nếu được chia sẻ rộng qua artifact download, dashboard, email notification hoặc link tạm thời, chúng có thể tiết lộ kiến trúc và tạo thêm đường truy cập vào hệ thống.

Trong `DEVSECOPS_PIPELINE_SECURITY`, quyền đọc báo cáo phải dựa trên danh tính đã xác thực, quan hệ với repository/project/environment và mục đích công việc. Cần phân loại dữ liệu trước khi lưu hoặc hiển thị; tách report đầy đủ khỏi bản tóm tắt; giới hạn quyền đọc, export và chia sẻ; bảo vệ object storage; và ghi audit cho các lần truy cập nhạy cảm. Việc một người có quyền xem trạng thái pipeline không tự động có nghĩa họ được tải source snippet, raw log hoặc report chứa thông tin nội bộ.

Mục tiêu là để đúng người có thể xem đúng phần dữ liệu trong đúng thời gian cần thiết, đồng thời giữ được bằng chứng kiểm toán về ai đã truy cập, dữ liệu nào được xem hoặc export và theo cơ chế phê duyệt nào.

## 1. Nhận diện dữ liệu nhạy cảm trong báo cáo pipeline

Không chỉ secret value mới là dữ liệu nhạy cảm. Một báo cáo có thể không chứa password nhưng vẫn tiết lộ đường dẫn source, tên project nội bộ, cấu trúc mạng hoặc thông tin về lỗ hổng chưa được khắc phục.

Các nhóm dữ liệu thường xuất hiện:

| Nhóm | Ví dụ | Rủi ro khi lộ |
|---|---|---|
| Source content | Code snippet, diff, file fragment, IaC template | Tiết lộ logic, lỗi chưa công bố hoặc cách triển khai |
| Repository metadata | Repo/project name, private module, branch, commit, owner | Tiết lộ cấu trúc tổ chức và tài sản nội bộ |
| File paths | Absolute path, workspace path, home directory, mount path | Tiết lộ hostname, username, layout và vị trí secret/config |
| Infrastructure metadata | Account ID, cluster, namespace, subnet, internal hostname | Hỗ trợ lập bản đồ môi trường và target |
| Dependency details | Private package name, internal registry, version chưa phát hành | Tiết lộ thành phần nội bộ và supply-chain context |
| Security findings | Vulnerability location, exploit path, suppression rationale | Tiết lộ điểm yếu chưa khắc phục và biện pháp phòng vệ |
| Runtime/build logs | Command line, environment, process, API response | Có thể chứa token, parameter hoặc dữ liệu vận hành |
| Identity/permission | User ID, service account, role, policy path | Tiết lộ principal và quyền hiệu lực |
| Secret metadata | Secret name, vault path, version, mount location | Tiết lộ nơi lưu và cách workload truy cập credential |
| Customer/operational data | Request fragment, tenant ID, production record | Vi phạm quyền riêng tư hoặc nghĩa vụ hợp đồng |

Phân loại theo nội dung thực tế và bối cảnh. Một file path trong repository public có thể không nhạy cảm, nhưng đường dẫn như `/srv/runner/prod-payments/secrets/...` có thể tiết lộ host layout và tên workload. Không áp dụng một nhãn chung cho toàn bộ report nếu các phần có mức nhạy cảm khác nhau.

## 2. Phân loại dữ liệu và mức truy cập

Tổ chức nên định nghĩa nhãn dữ liệu nhất quán để producer, collector, storage và UI áp dụng cùng một policy. Ví dụ:

| Nhãn | Nội dung | Quyền mặc định |
|---|---|---|
| `PUBLIC` | Nội dung được phép công bố | Người dùng phù hợp với mục đích công bố |
| `INTERNAL` | Metadata vận hành không chứa source/secret nhạy cảm | Thành viên tổ chức có nhu cầu công việc |
| `CONFIDENTIAL` | Private source, dependency nội bộ, topology, raw findings | Thành viên project/team được cấp quyền |
| `RESTRICTED` | Secret material, credential, exploit detail, dữ liệu khách hàng nhạy cảm | Nhóm được chỉ định, có phê duyệt và audit tăng cường |

Đây là ví dụ nhãn, cần ánh xạ vào data classification policy của tổ chức. Không tự động gán `PUBLIC` chỉ vì report được lưu trong một project public; raw logs hoặc source snippet có thể chứa dữ liệu nội bộ ngoài ý muốn.

Quyền truy cập nên được xác định cho từng hành động: xem summary, xem finding detail, tải raw report, xem source snippet, export evidence, chia sẻ link và quản trị retention. Một user có thể được xem summary nhưng không được tải raw artifact.

## 3. Tách report summary khỏi raw report

Không phải người xem nào cũng cần toàn bộ nội dung scanner. Nên tạo nhiều view có mức chi tiết khác nhau:

- **Summary:** trạng thái scan, số finding theo severity, policy decision và owner khắc phục; không chứa source snippet hoặc path đầy đủ.
- **Finding detail:** rule, finding ID, component, vị trí đã giới hạn và remediation guidance.
- **Restricted evidence:** raw source snippet, full path, command output, internal URL, IaC fragment hoặc report gốc.
- **Forensic export:** tập dữ liệu đầy đủ cần cho incident/audit, chỉ dành cho người được ủy quyền.

Summary nên được tạo từ dữ liệu đã phân loại và redact, không phải chỉ ẩn một số field bằng CSS trong trình duyệt. Nếu raw report được tải xuống client rồi UI chỉ che source snippet, dữ liệu vẫn đã được gửi tới người không có quyền.

Giữ quan hệ giữa summary và raw report bằng report ID, version và digest. Khi raw report thay đổi hoặc được tạo lại, summary phải chỉ ra version/target mà nó tóm tắt.

## 4. Xác định ai được đọc loại báo cáo nào

Quyền đọc có thể khác theo repository, project, environment và loại dữ liệu. Vai trò tham khảo:

| Vai trò | Summary | Finding detail | Raw source/path | Export evidence |
|---|---:|---:|---:|---:|
| Developer thuộc project | Có | Theo project | Theo file/repository permission | Theo policy |
| Repository maintainer | Có | Có trong phạm vi repo | Theo quyền source và data label | Có thể cần approval |
| Security analyst | Có | Có theo assigned scope | Có theo case/need-to-know | Theo incident/audit scope |
| Platform operator | Có | Theo service ownership | Không mặc định | Theo nhiệm vụ và audit |
| Auditor | Có | Theo engagement scope | Có thể read-only có thời hạn | Theo engagement approval |
| External contributor | Chỉ phần được phép | Thường giới hạn | Không mặc định | Không mặc định |
| Organization administrator | Theo trách nhiệm quản trị | Theo policy | Không nên mặc định đọc mọi secret/source | Có audit tăng cường |

Bảng này chỉ là mô hình khởi đầu. Quyền thực tế phải theo policy của tổ chức, phân loại dữ liệu, hợp đồng và phạm vi nhiệm vụ. Quyền quản trị nền tảng không nhất thiết đồng nghĩa với quyền đọc mọi source code hoặc dữ liệu khách hàng.

## 5. Áp dụng least privilege và need-to-know

Chỉ cấp quyền đủ để người dùng hoàn thành công việc cụ thể. Một developer có thể cần xem finding thuộc file họ sở hữu, nhưng không cần tải toàn bộ raw report của mọi repository trong organization.

Thực hành:

- Cấp quyền theo project/repository/team scope, không cấp toàn organization nếu không cần.
- Tách quyền xem summary, xem detail, xem raw evidence và export.
- Dùng nhóm/team được quản lý thay vì chia sẻ link cho từng cá nhân không kiểm soát.
- Không mặc định cấp raw report cho mọi người có quyền đọc pipeline status.
- Thu hồi quyền khi user rời project, team hoặc vai trò.
- Dùng quyền read-only cho auditor và incident reviewer khi phù hợp.
- Không cấp quyền truy cập storage bucket trực tiếp nếu UI/API có thể thực thi policy hẹp hơn.

Quyền cần được đánh giá cả ở lớp ứng dụng lẫn object storage. Nếu UI chặn người dùng nhưng bucket cho phép anonymous read hoặc mọi member có thể tải object bằng URL đoán được, kiểm soát ứng dụng không đủ.

## 6. Dùng RBAC cho vai trò và ABAC cho ngữ cảnh

RBAC giúp quản lý vai trò như developer, maintainer, security analyst và auditor. ABAC bổ sung điều kiện theo thuộc tính: repository ID, data label, environment, incident ID, employment status hoặc thời hạn truy cập.

Ví dụ policy logic:

```text
allow read_raw_report when
  user.authenticated == true
  and user.active == true
  and user.team in report.allowed_teams
  and report.classification <= user.max_data_classification
  and report.repository_id in user.authorized_repositories
  and request.purpose in approved_purposes
```

Đây là pseudocode, không phải cú pháp của một IAM engine. Với report `RESTRICTED`, có thể yêu cầu thêm incident/case reference, approval, MFA gần thời điểm truy cập và thời hạn ngắn. Không đưa toàn bộ quyết định vào frontend; server phải thực thi authorization trước khi trả dữ liệu.

## 7. Kiểm tra quyền ở mọi lớp truy cập

Một report có thể được xem qua dashboard, API, CLI, artifact download, object storage, email attachment hoặc integration. Nếu chỉ bảo vệ một đường truy cập, người dùng có thể lấy dữ liệu qua đường khác.

Lập inventory các đường truy cập:

- Web UI và deep link tới finding.
- REST/GraphQL API hoặc CI provider API.
- CLI, plugin và IDE integration.
- Artifact download endpoint.
- Object storage URL hoặc signed URL.
- Webhook/event notification.
- Email/chat notification và ticket integration.
- Export, backup, archive và data warehouse.
- Support bundle và incident evidence vault.

Mỗi endpoint phải xác minh danh tính, scope và action. API list có thể trả summary nhưng API detail phải kiểm tra quyền raw evidence. Download endpoint cần kiểm tra lại quyền ở thời điểm tải; không chỉ tin rằng user từng mở trang summary.

## 8. Không dựa vào UI để che dữ liệu

Ẩn field bằng CSS, JavaScript hoặc client-side filtering không phải authorization. Nếu response JSON đã chứa source snippet hoặc internal path, người dùng có thể đọc từ network panel hoặc gọi API trực tiếp.

Kiểm soát đúng:

- Server chỉ serialize field mà principal được phép xem.
- Endpoint raw report có authorization riêng.
- Export service kiểm tra data classification và scope.
- Search/index API không trả snippet nhạy cảm cho người không có quyền.
- Cache response được partition theo identity/scope hoặc không cache dữ liệu nhạy cảm.
- Error message không tiết lộ path, query hoặc nội dung report ngoài quyền.

Test bằng user không có quyền và kiểm tra response API trực tiếp. Chỉ xác nhận UI không hiển thị field là chưa đủ.

## 9. Bảo vệ source snippet và diff

Scanner có thể trích đoạn source code xung quanh finding để giải thích vấn đề. Snippet có thể chứa business logic, endpoint nội bộ, key accidentally committed hoặc dữ liệu test nhạy cảm.

Giới hạn hiển thị:

- Chỉ hiển thị snippet cho user có quyền đọc source/repository tương ứng.
- Giới hạn số dòng và độ rộng context theo nhu cầu remediation.
- Redact token, password, private key và dữ liệu nhạy cảm trước khi render.
- Không đưa snippet vào notification mặc định.
- Không cho search engine hoặc public index lập chỉ mục raw snippet.
- Ghi audit khi xem/export snippet thuộc nhãn `RESTRICTED`.
- Tôn trọng quyền file-level nếu tổ chức có phân vùng source theo team.

Nếu source repository đã bị xóa hoặc quyền user bị thu hồi, report cũ không nên tự động giữ quyền đọc snippet chỉ vì người dùng từng có quyền trước đó. Có thể giữ metadata finding theo retention policy nhưng kiểm tra lại quyền trước khi hiển thị source context.

## 10. Xử lý file path và workspace path

Absolute path có thể tiết lộ username, hostname, mount point, directory layout, tên môi trường hoặc vị trí credential. Ví dụ `/home/runner/work/payments-prod/private-config/...` có thể tiết lộ nhiều hơn một path tương đối trong repository.

Quy tắc:

- Ưu tiên repository-relative path khi đủ để định vị finding.
- Chuẩn hóa path separator và loại bỏ phần prefix của runner workspace.
- Redact home directory, username, hostname, mount path và temporary directory khi không cần thiết.
- Không hiển thị path của secret mount hoặc credential cache trong summary.
- Giữ raw path trong restricted evidence nếu cần điều tra.
- Tránh path traversal hoặc symlink khi API cho phép tải file theo path.
- Không dùng path do client gửi để truy cập filesystem trực tiếp.

Redaction cần bảo toàn đủ thông tin để developer tìm file trong repository. Ví dụ có thể chuyển `/home/runner/work/repo/repo/src/auth/token.go` thành `src/auth/token.go`, nhưng giữ raw path trong evidence hạn chế nếu incident cần xác định host layout.

## 11. Bảo vệ thông tin hạ tầng và nội bộ

Report có thể chứa hostname, private IP, cluster name, namespace, cloud account ID, internal registry, service endpoint, bucket path hoặc network topology. Đây là dữ liệu có thể hỗ trợ attacker lập bản đồ hệ thống.

Nên phân loại và hiển thị theo vai trò:

- Summary chỉ hiển thị service/environment label đã chuẩn hóa.
- Finding detail có thể hiển thị resource ID nội bộ cho owner được cấp quyền.
- Raw evidence chứa hostname/IP/path đầy đủ chỉ dành cho người có nhu cầu điều tra.
- Public/external report thay thế tên nội bộ bằng alias hoặc identifier không thể suy ra trực tiếp.
- Không đưa internal URL, private registry hostname hoặc cloud account ID vào notification bên ngoài.

Không redact mọi identifier nếu việc đó làm mất khả năng đối chiếu. Có thể dùng stable pseudonymous ID trong summary và giữ mapping trong hệ thống được bảo vệ.

## 12. Xử lý secret và credential trong report

Secret scanner hoặc log parser có thể phát hiện giá trị credential thực. Một khi report chứa token/private key, report đó cần được xử lý như dữ liệu credential nhạy cảm.

Biện pháp:

- Redact secret value trước khi lưu vào report hiển thị.
- Lưu finding ID, loại secret, vị trí và fingerprint an toàn thay cho plaintext.
- Không đưa secret vào title, comment, email, chat notification hoặc analytics event.
- Hạn chế raw evidence chứa secret vào vault có quyền đọc riêng.
- Nếu credential có thể còn hiệu lực, trigger quy trình revoke/rotate; redaction không thay thế thu hồi.
- Không ghi secret vào URL, query string, log hoặc telemetry.
- Kiểm tra bản export và backup cũng đã được bảo vệ.

Fingerprint nên được thiết kế để tránh biến thành oracle cho việc đoán secret. Không dùng hash không salt của password/low-entropy token làm giá trị công khai. Dùng secret type, keyed fingerprint hoặc reference do secret management system cấp theo policy.

## 13. Redaction trước khi ingest và trước khi render

Một lớp redaction duy nhất thường không đủ. Producer có thể gửi raw output; collector lưu object; UI render report; export service tạo archive. Nên áp dụng kiểm soát ở các giai đoạn phù hợp.

Luồng xử lý gợi ý:

1. Producer tránh đưa secret vào stdout/report ngay từ đầu.
2. Collector kiểm tra payload, phân loại và redact các mẫu đã biết trước khi tạo view thông thường.
3. Raw object, nếu bắt buộc giữ, được lưu vào restricted store với quyền riêng.
4. UI/API áp dụng authorization theo từng field/object trước khi trả response.
5. Export service áp dụng lại classification/redaction và ghi audit.
6. Notification chỉ dùng summary đã được phê duyệt.

Redaction phải được test bằng fixture có token, path, private hostname và source snippet. Theo dõi false negative và false positive; một regex chung không thể nhận diện mọi secret format.

## 14. Lưu raw report trong storage riêng

Raw report nên được lưu trong bucket/container có access policy riêng, tách khỏi public artifact hoặc static site hosting. Không để raw evidence trong cùng namespace với artifact có thể được tải công khai.

Yêu cầu:

- Private-by-default; chặn anonymous/public access.
- IAM theo project/repository/data classification.
- Tách quyền upload, read, overwrite, delete và retention administration.
- Object versioning hoặc immutable retention cho evidence cần bảo toàn.
- Encryption at rest và TLS khi truyền.
- Audit object read, download, export, policy change và delete.
- Không cho runner untrusted đọc report của run khác.
- Không dùng bucket credential rộng trong job chỉ cần upload một object.

Nếu cần public artifact, tạo bản đã phân loại và phê duyệt riêng. Không đổi ACL của raw report để chia sẻ tiện lợi.

## 15. Dùng object reference ổn định và kiểm soát signed URL

Signed URL có thể tiện cho download nhưng thường là bearer capability: người có URL có thể truy cập trong thời hạn và scope mà URL cho phép. Nếu URL bị log hoặc forward, quyền có thể bị chia sẻ ngoài ý muốn.

Thực hành:

- Ưu tiên authenticated download endpoint kiểm tra user ở mỗi request.
- Nếu dùng signed URL, đặt TTL ngắn, method chỉ đọc và object cụ thể.
- Không cho phép prefix/bucket-wide access khi chỉ cần một report.
- Không đưa signed URL vào email/chat log nếu có thể dùng link yêu cầu đăng nhập.
- Không ghi query string chứa signature/token vào access log hiển thị rộng.
- Hạn chế số lần hoặc thời gian sử dụng nếu storage hỗ trợ.
- Ghi audit việc phát hành signed URL và principal yêu cầu.
- Thu hồi hoặc làm mất hiệu lực khi phát hiện link bị lộ nếu nền tảng hỗ trợ.

Không coi signed URL là thay thế authorization lâu dài. Kiểm tra quyền user trước khi cấp URL; URL không được tồn tại lâu hơn nhu cầu truy cập.

## 16. Ngăn IDOR và truy cập report của project khác

Insecure Direct Object Reference xảy ra khi API cho phép thay report ID, artifact ID hoặc run ID trong URL mà không kiểm tra quyền sở hữu/scope. ID khó đoán không thay thế authorization.

Kiểm tra:

- Mỗi request detail/download xác minh principal có quyền trên project/repository chứa object.
- Object lookup giới hạn tenant/org trước khi truy vấn nội dung.
- Không tin `project_id` hoặc `repository_id` do client gửi nếu không đối chiếu với object.
- API export, preview và raw download có cùng hoặc chặt hơn policy detail.
- Error response không tiết lộ object có tồn tại ở tenant khác hay không nếu policy yêu cầu che giấu.
- Background worker xử lý export giữ nguyên user/tenant authorization context.

Test bằng cách thay run/report/artifact ID giữa hai project, hai tenant và hai environment. Kiểm tra cả API, UI, download và search endpoint.

## 17. Phân tách tenant, organization và repository

Một hệ thống CI tập trung có thể chứa nhiều tenant hoặc organization. Report của một repository không được hiển thị cho repository khác chỉ vì chúng cùng dùng scanner hoặc storage bucket.

Thiết kế:

- Tenant/project/repository scope là thuộc tính bắt buộc trong metadata.
- Mọi object reference mang owner scope không thể bị client override.
- Storage prefix hoặc partition không phải biện pháp duy nhất; IAM phải giới hạn tenant.
- Search/index query luôn thêm tenant filter ở server-side.
- Cache key bao gồm tenant, principal/scope và report version.
- Export bundle không trộn dữ liệu giữa tenant trừ khi có approval rõ.
- Support/admin access xuyên tenant cần ticket, purpose và audit.

Kiểm tra cả đường dẫn phụ như autocomplete, search suggestion, count endpoint và dashboard aggregate. Một API có thể không trả raw report nhưng vẫn tiết lộ tên repository hoặc số finding của tenant khác.

## 18. Bảo vệ API tìm kiếm và indexing

Search index thường lưu snippet, path, rule description và metadata để tăng tốc truy vấn. Nếu index được chia sẻ rộng hơn raw storage, nó có thể trở thành đường rò rỉ dữ liệu.

Kiểm soát:

- Index theo tenant/project và áp dụng ACL filter ở query time.
- Không index secret value hoặc raw source snippet nếu không cần.
- Tách field searchable khỏi field display/restricted.
- Không trả autocomplete suggestion từ object user không được phép xem.
- Reindex hoặc cập nhật ACL khi quyền repository thay đổi.
- Xóa/expire index entry theo retention của raw object.
- Ghi audit cho query nhạy cảm và export kết quả hàng loạt.
- Test query injection và filter bypass trong search service.

Không chỉ dựa vào filter trong browser. Search backend phải thực thi scope và kiểm tra quyền trước khi trả kết quả hoặc snippet.

## 19. Cache và nguy cơ rò rỉ giữa người dùng

Cache có thể trả report của user A cho user B nếu cache key không bao gồm scope hoặc response được đánh dấu public. CDN, reverse proxy, browser cache và application cache đều cần xem xét.

Biện pháp:

- Đặt `Cache-Control: private, no-store` cho raw/restricted report khi phù hợp.
- Không cache authenticated response ở shared proxy nếu không partition theo principal/scope.
- Cache object bất biến theo digest chỉ khi authorization vẫn được kiểm tra trước khi truy cập.
- Bao gồm tenant/project/report version trong cache key.
- Invalidate cache khi permission bị thu hồi hoặc report classification thay đổi.
- Không đưa raw report vào public CDN.
- Test đăng nhập bằng hai user khác quyền trên cùng browser/session và qua proxy.

Một object có digest bất biến vẫn có thể nhạy cảm. Content-addressed storage bảo vệ identity của nội dung, không tự bảo vệ quyền đọc.

## 20. Quyền truy cập qua notification và tích hợp bên ngoài

Email, chat, ticketing và webhook thường có phạm vi người nhận rộng hơn CI project. Không gửi raw report hoặc link bearer capability vào kênh này theo mặc định.

Notification nên chứa:

- Repository/project alias phù hợp với người nhận.
- Run/report ID và trạng thái tổng hợp.
- Finding count/severity nếu policy cho phép.
- Link về hệ thống cần đăng nhập và kiểm tra quyền lại.
- Owner/team và remediation reference.

Tránh gửi:

- Source snippet hoặc full file path.
- Raw scanner report, command output hoặc IaC fragment.
- Internal hostname, IP, registry URL hoặc secret path.
- Token, signed URL dài hạn hoặc attachment chứa evidence.
- Dữ liệu tenant khác hoặc thông tin cá nhân không cần thiết.

Trước khi gửi notification, xác định người nhận theo project/team mapping hiện tại. Không dùng danh sách người nhận cũ nếu membership đã thay đổi.

## 21. Kiểm soát export và tải hàng loạt

Export có thể gom nhiều report, source snippet và metadata vào một archive dễ chia sẻ ngoài hệ thống. Quyền export cần được xem là quyền riêng, thường nhạy cảm hơn quyền xem một finding.

Policy export nên quy định:

- Ai được export và với loại data label nào.
- Project/repository/environment scope.
- Mục đích, ticket/case reference và thời hạn cần thiết.
- Field nào được đưa vào archive và field nào phải redact.
- Kích thước/số lượng object tối đa và rate limit.
- Encryption, destination và recipient allowlist.
- Expiry/retention của export object.
- Audit event, approver và download/access event.

Không cho API export nhận danh sách report ID tùy ý rồi bỏ qua authorization từng object. Kiểm tra scope trên mỗi object và tổng hợp policy decision trước khi tạo archive.

## 22. Quy trình truy cập khẩn cấp và break-glass

Incident responder có thể cần raw source/path/report để điều tra. Quyền khẩn cấp nên được cấp có thời hạn, scope cụ thể và audit tăng cường.

Break-glass nên yêu cầu:

- Incident/case ID và lý do truy cập.
- User identity được xác thực mạnh, MFA nếu hệ thống hỗ trợ.
- Scope repository/report/object cụ thể.
- Data classification và mục đích sử dụng.
- Approver độc lập khi điều kiện cho phép.
- Thời hạn tự hết hiệu lực và quyền read-only mặc định.
- Audit mọi view, download, export và share.
- Hậu kiểm và thu hồi quyền sau incident.

Không dùng break-glass để cấp quyền đọc mọi report vô thời hạn. Nếu responder cần thêm scope, tạo yêu cầu mới và ghi rõ lý do.

## 23. Quy trình phê duyệt export dữ liệu hạn chế

Với report có source snippet, internal path hoặc customer data, export ra ngoài hệ thống cần đánh giá trước:

1. Xác định người yêu cầu, recipient và purpose.
2. Xác định report ID/version, data classification và repository owner.
3. Kiểm tra recipient có quyền hợp lệ và thỏa thuận chia sẻ dữ liệu.
4. Chọn field cần thiết, redact phần không liên quan.
5. Yêu cầu owner/security/legal approval theo policy.
6. Tạo archive mã hóa và giới hạn recipient/destination.
7. Ghi digest, expiry, approver và audit reference.
8. Xác nhận recipient nhận qua kênh được phê duyệt.
9. Theo dõi expiry/deletion hoặc legal hold.

Không gửi file thô qua email chỉ vì người nhận có domain công ty. Kiểm tra classification và project scope của người nhận.

## 24. Bảo vệ dữ liệu khi tạo report và log

Kiểm soát truy cập tốt nhất bắt đầu từ việc giảm dữ liệu nhạy cảm được tạo ra. Scanner, build tool và script nên tránh đưa toàn bộ file, environment hoặc command output vào report nếu chỉ cần một vị trí finding.

Thực hành ở producer:

- Cấu hình scanner không thu thập source snippet nếu không cần.
- Giới hạn context lines và loại file nhạy cảm khỏi attachment.
- Redact path prefix, token, query parameter và customer identifier.
- Không bật debug/verbose trên job production trừ khi có nhu cầu và thời hạn.
- Không dump environment, process arguments hoặc secret mount.
- Dùng report schema có field classification và sensitivity metadata.
- Tách raw output khỏi summary/notification output.
- Kiểm thử report bằng fixture chứa dữ liệu giả nhạy cảm.

Nếu producer không hỗ trợ classification, collector cần gán nhãn theo source, scanner type và nội dung phát hiện; trường hợp không chắc chắn nên được xử lý theo mức hạn chế hơn cho tới khi review.

## 25. Phân loại theo từng finding và field

Một report có thể chứa finding công khai và finding nội bộ. Phân loại theo toàn bộ report có thể quá rộng hoặc quá lỏng. Có thể gán sensitivity cho từng finding/field:

- Rule ID và severity: thường có thể xem theo project scope.
- File path: repository-relative hoặc restricted absolute path.
- Source snippet: confidential/restricted theo repository policy.
- Secret finding: restricted, không hiển thị value.
- Internal URL/hostname: confidential hoặc restricted theo exposure.
- Remediation guidance: có thể hiển thị rộng hơn nếu không tiết lộ topology.
- Customer data: restricted và có thể cần redaction mạnh hơn.

Nếu UI hỗ trợ field-level authorization, server phải áp dụng trước khi serialize. Nếu không, tạo các report derivative theo classification và lưu riêng. Không trộn field nhạy cảm vào cùng một JSON response rồi trông chờ client che chúng.

## 26. Xử lý report từ pull request và fork

Pull request từ fork có thể tạo report dựa trên source do bên ngoài kiểm soát. Không để contributor bên ngoài đọc report của repository khác hoặc dùng report endpoint để truy cập raw internal path.

Kiểm soát:

- Report được scope theo repository/project và PR ID.
- Không expose secret hoặc internal runner path trong comment công khai.
- Public check summary chỉ hiển thị thông tin được phê duyệt.
- Raw report chỉ cho maintainer/security team có quyền.
- Không cho fork job ghi vào storage namespace của protected branch.
- Validate link/attachment được tạo từ untrusted source.
- Không render HTML/Markdown từ report mà không sanitize.
- Tách report candidate khỏi report authoritative của protected workflow.

Khi PR được merge hoặc đóng, retention và quyền truy cập report cần theo policy. Không giữ quyền của contributor ngoài sau khi quan hệ hợp tác kết thúc.

## 27. Sanitize nội dung hiển thị và file export

Report có thể chứa Markdown, HTML, ANSI escape sequence, terminal control code hoặc tên file do attacker tạo. Render trực tiếp có thể gây XSS, giả mạo nội dung, che thông tin hoặc tạo link độc hại.

Yêu cầu:

- Escape HTML và sanitize Markdown theo allowlist.
- Không thực thi script, macro hoặc embedded content từ report.
- Chặn `javascript:` và URL scheme không được phép.
- Hiển thị source path và command dưới dạng text đã encode.
- Giới hạn external link và cảnh báo khi rời hệ thống.
- Không tự động mở file attachment hoặc preview active content.
- Giữ nguyên raw evidence ở storage riêng; UI dùng safe derivative.
- Kiểm tra CSV formula injection khi export dữ liệu dạng bảng.

Sanitization không thay thế authorization. Một nội dung đã được sanitize vẫn có thể chứa dữ liệu nội bộ mà user không được phép đọc.

## 28. Ngăn rò rỉ qua error message và debug trace

API lỗi có thể trả absolute path, SQL query, object storage URI, hostname hoặc raw scanner response. Những thông tin này không cần thiết cho người dùng phổ thông.

Thiết kế:

- Trả error code/message tổng quát cho client.
- Ghi stack trace và diagnostic detail vào restricted operational log.
- Không đưa raw filesystem path hoặc query string vào response public.
- Redact token và internal endpoint trong exception.
- Không hiển thị object existence của tenant khác nếu policy yêu cầu che giấu.
- Liên kết error với request ID để responder có quyền tra cứu.

Test các trường hợp file không tồn tại, permission denied, object storage unavailable và parser failure. Error response không được vô tình trả nội dung report hoặc path đầy đủ.

## 29. Audit việc xem, tải và chia sẻ report

Đối với report `CONFIDENTIAL` hoặc `RESTRICTED`, cần biết ai đã truy cập và hành động gì. Audit không nhất thiết ghi mọi lần cuộn trang, nhưng phải ghi các hành động có ý nghĩa bảo mật.

Event nên có:

- Actor ID/type và authenticated session reference.
- Report/object ID, version/digest và data classification.
- Action: view detail, view source snippet, download, export, share, generate signed URL hoặc delete.
- Project/repository/tenant scope.
- Purpose/case/ticket reference nếu bắt buộc.
- Authorization decision, policy version và approver.
- Timestamp, request ID, client/app identity và result.
- Bytes/objects exported nếu phù hợp.

Không ghi source snippet hoặc secret value vào access audit. Audit chỉ cần metadata để truy nguyên. Log truy cập phải được bảo vệ khỏi người dùng có quyền đọc report.

## 30. Theo dõi truy cập bất thường

Một số dấu hiệu có thể cho thấy report bị thu thập trái phép hoặc quyền bị lạm dụng:

- User tải hàng loạt report ngoài project scope thông thường.
- Nhiều lần request report ID của tenant/project khác.
- Download raw report ngay sau khi được cấp quyền tạm thời.
- Signed URL được dùng từ client/context bất thường.
- Export archive có kích thước hoặc số lượng object tăng đột biến.
- User đọc source snippet hoặc internal path mà không có quan hệ project/case.
- Service account đọc report không thuộc job/run của nó.
- Nhiều authorization deny hoặc enumeration request.
- Truy cập tiếp tục sau khi user bị remove khỏi team.

Alert cần chứa actor, object scope, action và request ID, không chứa raw report content. Phân biệt hành vi điều tra hợp lệ bằng case ID/approval và baseline phù hợp.

## 31. Thu hồi quyền và xử lý link đã chia sẻ

Quyền truy cập cần được đánh giá lại khi user rời team, repository chuyển owner, incident kết thúc hoặc report được phân loại lại.

Các bước:

- Thu hồi group/team membership và direct grant.
- Revoke session/token hoặc signed URL nếu nền tảng hỗ trợ.
- Invalidate cache chứa dữ liệu nhạy cảm.
- Kiểm tra export/download history trong thời gian quyền còn hiệu lực.
- Thu hồi external share và xác nhận recipient/destination.
- Chuyển raw report vào restricted storage nếu classification tăng.
- Giữ audit record của quyền cũ và thời điểm thu hồi.

Không xóa audit history khi thu hồi quyền. Nếu đã có export file được tải xuống, việc thu hồi quyền trên hệ thống nguồn không tự xóa bản sao; cần quy trình yêu cầu recipient xóa/return và ghi nhận kết quả.

## 32. Review quyền truy cập định kỳ

Quyền đọc report có thể tích lũy qua project membership, nested group, direct grant, support role và break-glass. Định kỳ review để loại quyền không còn cần.

Review nên kiểm tra:

- Ai có quyền xem summary, finding detail, raw report và export.
- Quyền đến từ group, role, direct grant hay temporary approval.
- User/service account còn active và còn owner không.
- Repository/project/environment scope có đúng trách nhiệm không.
- Raw evidence access có phù hợp data classification không.
- Signed URL, share link và export object còn hiệu lực không.
- Admin/support access xuyên tenant có case/audit không.
- Những lần truy cập bất thường hoặc không dùng trong thời hạn policy.

Ghi reviewer, thời điểm, quyết định retain/revoke và ticket remediation. Không chỉ review danh sách user; cần kiểm tra permission inheritance và quyền của integration/service account.

## 33. Retention và xóa an toàn report nhạy cảm

Raw report có thể cần lưu để audit hoặc incident, nhưng không nên giữ vô thời hạn. Retention phải phù hợp data classification, source retention, quy định và nhu cầu điều tra.

Policy nên xác định:

- Thời hạn cho summary, finding detail, raw report và export derivative.
- Thời hạn dài hơn khi có incident/legal hold.
- Ai được thay đổi retention hoặc xóa object.
- Cách xóa object, version, replica, cache và search index.
- Cách xử lý backup và immutable retention.
- Cách giữ digest/metadata/reference sau khi raw object hết hạn.
- Audit event của việc expire/delete và kết quả xác minh.

Xóa object khỏi UI không đồng nghĩa đã xóa khỏi bucket version, backup, CDN cache hoặc search index. Quy trình xóa cần bao phủ các bản sao theo khả năng và ghi rõ giới hạn kỹ thuật.

## 34. Xử lý sự cố lộ báo cáo

Khi phát hiện report hoặc signed link bị chia sẻ sai phạm vi:

1. Xác định report/object ID, version/digest và data classification.
2. Xác định ai có thể truy cập, ai đã truy cập/download và thời gian phơi lộ.
3. Thu hồi signed URL, share link hoặc permission bị lộ.
4. Chặn public access và kiểm tra object ACL/storage policy.
5. Invalidate cache/CDN/index theo cơ chế hỗ trợ.
6. Xác định nội dung đã lộ: source, path, internal URL, secret, customer data hay permission metadata.
7. Nếu có secret value, revoke/rotate credential và điều tra việc sử dụng.
8. Yêu cầu recipient ngoài hệ thống xóa bản sao theo quy trình và ghi nhận.
9. Lưu access logs, object version và evidence về phạm vi phơi lộ.
10. Sửa policy, endpoint hoặc notification flow gây ra sự cố.

Không chỉ đổi ACL rồi đóng incident. Cần xác định liệu dữ liệu đã được tải xuống, cache hoặc forward, và có credential nào cần thu hồi hay không.

## 35. Kiểm thử quyền truy cập và chống rò rỉ

Kiểm thử phải bao gồm cả quyền hợp lệ và quyền bị từ chối:

- User thuộc project xem được report đúng scope.
- User project khác không thể truy cập report bằng cách thay ID.
- User chỉ có summary không thể lấy raw report qua API/download.
- Contributor fork không đọc được source snippet/internal path.
- Search/autocomplete không trả object ngoài scope.
- Cache không trả response của user/tenant khác.
- Signed URL hết hạn hoặc không đúng object/method bị từ chối.
- Export kiểm tra authorization trên từng object.
- Notification không chứa raw snippet, secret hoặc internal path.
- Revoked membership không còn truy cập qua session/cache cũ theo policy.
- Break-glass hết hạn tự động và tạo audit đầy đủ.
- Secret fixture được redact ở UI, API, export và log.
- Report HTML/Markdown độc hại được sanitize trước khi render.
- Audit ghi đủ view/download/export/share mà không lưu nội dung nhạy cảm.

Chạy test bằng account canary và dữ liệu giả. Không thử nghiệm bằng cách chia sẻ raw production report cho người không có quyền.

## 36. Ví dụ policy truy cập report

Ví dụ YAML minh họa tách quyền summary, detail, raw evidence và export:

```yaml
apiVersion: evidence.example.internal/v1
kind: ReportAccessPolicy
metadata:
  name: pipeline-report-access
spec:
  defaults:
    classification: CONFIDENTIAL
    anonymousAccess: false
    publicCache: false
  actions:
    summary.read:
      roles: [developer, maintainer, security_analyst, auditor]
      scope: repository_membership
    finding_detail.read:
      roles: [developer, maintainer, security_analyst]
      scope: authorized_repository
    source_snippet.read:
      roles: [maintainer, security_analyst]
      requireSourcePermission: true
    raw_report.download:
      roles: [security_analyst, incident_responder]
      requireCaseReference: true
      maxGrantMinutes: 60
    evidence.export:
      roles: [incident_responder, auditor]
      requireApproval: true
      requireDestination: true
```

Schema và role name chỉ minh họa. Cần ánh xạ vào IAM/authorization engine thực tế, xác định inheritance, deny precedence, user deactivation và tenant scope. Không dựa vào policy file trong repository ứng dụng nếu chính contributor có thể sửa policy đang bảo vệ report của họ.

## 37. Ví dụ quyết định field-level

Một report có thể trả các field khác nhau cho từng principal. Ví dụ pseudocode:

```text
summary = load_report_summary(report_id)
response = {
  report_id: summary.id,
  scan_status: summary.scan_status,
  finding_counts: summary.finding_counts,
  policy_decision: summary.decision
}

if authorize(user, "finding_detail.read", summary.repository_id):
    response.findings = load_safe_finding_details(report_id)

if authorize(user, "source_snippet.read", summary.repository_id)
   and authorize_source_permission(user, summary.repository_id):
    response.source_context = load_redacted_source_context(report_id)

if authorize(user, "raw_report.download", report_id):
    response.raw_report_link = issue_short_lived_download_reference(report_id)

return response
```

Đây là pseudocode. Mỗi `authorize` phải kiểm tra trạng thái user, tenant, project, classification và policy version ở server. Link download cần kiểm tra lại quyền khi sử dụng; không để response summary chứa raw report URL cho user không được phép.

## 38. Quản lý dữ liệu nhạy cảm trong dashboard

Dashboard tổng hợp có thể hiển thị số finding, repository, owner và trạng thái release trên nhiều project. Chỉ số aggregate vẫn có thể tiết lộ thông tin nội bộ, ví dụ tên project bí mật hoặc thời điểm phát hiện lỗ hổng nghiêm trọng.

Thiết kế:

- Scope dashboard theo organization/team/project membership.
- Ẩn hoặc alias project/repository nhạy cảm với người xem ngoài owner.
- Giới hạn drill-down tới raw report theo policy riêng.
- Không để export CSV/JSON bỏ qua filter của dashboard.
- Không cache aggregate giữa tenant nếu không partition.
- Ghi audit cho drill-down và export dữ liệu nhạy cảm.
- Tránh hiển thị source path hoặc internal hostname trong tooltip mặc định.

Aggregate không đồng nghĩa public. Xem xét khả năng suy luận từ số lượng nhỏ, bộ lọc kết hợp hoặc chuỗi thời gian trước khi cho phép chia sẻ rộng.

## 39. Kiểm soát quyền của integration và service account

Integration có thể đọc report để tạo ticket, gửi chat alert hoặc cập nhật dashboard. Các service account này cần scope riêng, không dùng credential của developer.

Kiểm tra:

- Owner team và purpose của integration.
- Repository/project scope và data classification tối đa.
- Field được đọc và field bị loại.
- Quyền export/share hoặc chỉ summary read.
- Token/identity TTL, rotation và last-used.
- Destination/recipient allowlist.
- Audit event của API read và outbound transfer.
- Hành vi khi integration bị disable hoặc owner thay đổi.

Không cấp organization-wide report read cho bot chỉ cần tạo ticket từ một repository. Nếu integration cần raw detail, yêu cầu case-specific scope và lưu audit.

## 40. Checklist bảo vệ báo cáo và raw evidence

Trước khi phát hành report hoặc mở quyền truy cập, hãy xác nhận:

- [ ] Report được phân loại theo source snippet, path, infrastructure metadata và secret content.
- [ ] Summary được tách khỏi raw report và không chứa field bị hạn chế.
- [ ] Server-side authorization kiểm tra user, tenant, project, repository và action.
- [ ] Quyền xem, xem detail, xem snippet, download và export được tách riêng.
- [ ] Raw object storage private-by-default, có encryption và audit.
- [ ] API, UI, CLI, search, export và download áp dụng cùng policy.
- [ ] Source snippet chỉ hiển thị cho người có quyền source tương ứng.
- [ ] Absolute path và internal hostname được redact hoặc giới hạn.
- [ ] Secret value không xuất hiện trong report thông thường hoặc notification.
- [ ] Cache/CDN không làm rò dữ liệu giữa user/tenant.
- [ ] Signed URL có TTL ngắn, object/method scope cụ thể và audit.
- [ ] Export có purpose, recipient, approval và retention.
- [ ] Dashboard aggregate không tiết lộ project/finding ngoài scope.
- [ ] Access audit ghi view/download/export/share mà không lưu raw content.
- [ ] Retention, legal hold và deletion bao phủ object/index/cache/backup phù hợp.

## 41. Checklist review và ứng phó lộ dữ liệu

Định kỳ hoặc sau incident, xác nhận:

- [ ] Membership, direct grant, nested group và service account còn đúng owner.
- [ ] Break-glass grant đã hết hạn và được hậu kiểm.
- [ ] External share, signed URL và export object không còn hiệu lực ngoài nhu cầu.
- [ ] Access log cho biết actor, object, action, scope và authorization result.
- [ ] Có cảnh báo cho bulk download, cross-tenant lookup và access bất thường.
- [ ] Redaction fixture được test trên UI, API, export và notification.
- [ ] IDOR, search filter, cache isolation và object storage ACL được kiểm thử.
- [ ] Report bị lộ đã được quarantine/permission-restricted và cache/index được xử lý.
- [ ] Secret lộ trong report đã được revoke/rotate và audit access được xem xét.
- [ ] Recipient ngoài hệ thống đã được yêu cầu xử lý bản sao theo quy trình.
- [ ] Evidence, object version, access logs và incident timeline được giữ.
- [ ] Policy/endpoint/notification gây ra sự cố đã được sửa và test lại.

## 42. Nguyên tắc áp dụng

Phân loại report theo nội dung thực tế, đặc biệt là source snippet, absolute path, internal hostname, dependency riêng tư, permission metadata và secret. Tách summary khỏi raw evidence; thực thi authorization ở server trên mọi đường truy cập; phân quyền riêng cho finding detail, source context, download, export và share. Bảo vệ object storage, search index, cache, dashboard, notification và integration theo cùng tenant/project scope.

Ưu tiên repository-relative path, redact secret và thông tin hạ tầng không cần thiết, giữ raw evidence trong storage hạn chế và audit mọi hành động truy cập nhạy cảm. Signed URL phải ngắn hạn và giới hạn object; export cần purpose, recipient, approval và retention. Review quyền định kỳ, thu hồi session/link khi cần và có quy trình ứng phó khi report bị lộ. Không coi việc ẩn field ở UI hoặc dùng ID khó đoán là authorization. Chỉ đánh dấu report được bảo vệ khi cả API, storage, cache, export và các kênh chia sẻ đều thực thi đúng policy.
