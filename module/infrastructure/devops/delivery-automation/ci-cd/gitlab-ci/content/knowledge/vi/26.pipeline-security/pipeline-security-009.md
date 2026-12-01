# Ghi nhận hành động nhạy cảm và quy trình xử lý rò rỉ bí mật

Pipeline GitLab CI/CD có thể đọc registry token, cloud key, SSH key, mật khẩu database và nhiều thông tin xác thực khác. Nếu một bí mật bị ghi vào log, commit, artifact, cache hoặc gửi đến dịch vụ bên ngoài, người khác có thể dùng nó để truy cập tài nguyên với quyền của chủ sở hữu. Xóa dòng chứa bí mật khỏi mã nguồn không làm credential cũ mất hiệu lực.

Để xử lý sự cố có căn cứ, nhóm cần ghi nhận được ai đã thay đổi cấu hình, token hoặc quyền truy cập; pipeline và job nào đã chạy; bí mật có thể đã xuất hiện ở đâu; và credential nào cần thu hồi. GitLab cung cấp audit events, CI/CD job logs và Secret Detection. Với hệ thống Self-Managed còn có application logs; các nền tảng cloud và registry cũng có nhật ký sử dụng riêng.

Bài này hướng dẫn xây dựng dấu vết kiểm toán cho hành động nhạy cảm, điều tra một secret leak và thực hiện quy trình phản ứng từ phát hiện đến xác minh sau khắc phục.

## 1. Phân biệt các nguồn bằng chứng

Không có một loại log duy nhất trả lời mọi câu hỏi. Hãy kết hợp các nguồn theo mục đích:

| Nguồn | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Audit events | Ai đã thực hiện hành động được GitLab ghi nhận, tác động lên đối tượng nào, lúc nào và từ địa chỉ IP nào? | Tạo/xóa CI/CD variable, tạo Deploy Token, thay đổi Runner hoặc cài đặt bảo mật. |
| CI/CD job logs | Job đã chạy lệnh gì và kết quả ra sao? | Lệnh login registry, deploy, script test hoặc thông báo lỗi. |
| Pipeline/job metadata | Pipeline nào chạy, commit/ref nào, ai khởi chạy, job nào thành công/thất bại? | Pipeline ID, job ID, commit SHA, Runner, thời điểm bắt đầu/kết thúc. |
| Git history và merge request | Mã nguồn hoặc cấu hình CI thay đổi như thế nào, ai review và merge? | Sửa .gitlab-ci.yml, thêm script gửi biến ra ngoài hoặc thay file include. |
| Application logs | Yêu cầu HTTP, Git operation và công việc nội bộ nào xảy ra trong GitLab? | Request thất bại, endpoint không có audit event, background job. |
| Nhật ký của hệ thống bên ngoài | Credential có được dùng sau khi lộ không? | AWS CloudTrail, Google Cloud Audit Logs, log của database, registry hoặc SaaS. |

Audit events ghi lại hành động bảo mật quan trọng theo cấu trúc; chúng không phải bản ghi đầy đủ mọi request. Application logs có nhiều chi tiết vận hành hơn, trong khi job logs cho biết mã pipeline đã thực thi điều gì. Khi điều tra, kết hợp thời gian, actor, project, pipeline ID, IP và đối tượng để nối các dấu vết.

Một audit event không nhất thiết chứa giá trị bí mật. Không mong đợi audit log cho biết token cụ thể nào đã được đọc hoặc secret value là gì. Hãy dùng metadata của sự kiện để tìm đúng variable, token hoặc hệ thống cần kiểm tra, rồi đối chiếu với credential inventory và log của hệ thống phát hành credential.

## 2. Audit events ghi nhận những hành động nào?

GitLab có audit events ở phạm vi project, group và instance. Một sự kiện thường cho biết người thực hiện, hành động, đối tượng bị tác động, thời điểm và IP nguồn nếu dữ liệu có sẵn. Một số event chỉ được gửi đến external streaming destination và không được lưu trong database để xem qua UI/API.

Các event hữu ích khi điều tra pipeline security gồm:

| Nhóm hành động | Event type tiêu biểu | Ý nghĩa điều tra |
|---|---|---|
| Project CI/CD variables | **ci_variable_created**, **ci_variable_updated**, **ci_variable_deleted** | Ai thêm, sửa hoặc xóa biến của project. |
| Group CI/CD variables | **ci_group_variable_created**, **ci_group_variable_updated**, **ci_group_variable_deleted** | Thay đổi biến có thể ảnh hưởng nhiều project con. |
| Instance CI/CD variables | **ci_instance_variable_created**, **ci_instance_variable_updated**, **ci_instance_variable_deleted** | Thay đổi biến áp dụng ở phạm vi instance. |
| Token cá nhân | **personal_access_token_created**, **personal_access_token_revoked** | Phát hiện token mới hoặc token bị thu hồi. |
| Deploy Token | **deploy_token_created**, **deploy_token_revoked**, **deploy_token_destroyed** | Theo dõi credential dùng cho registry hoặc repository. |
| Runner | **ci_runner_registered**, **ci_runner_token_reset**, **ci_runner_unregistered**, **ci_runner_tags_updated** | Phát hiện Runner mới, token bị reset hoặc phạm vi thực thi thay đổi. |
| Secret push protection | **skip_secret_push_protection**, **spp_push_blocked**, **spp_scan_timeout**, **spp_ruleset_error** | Phát hiện push bị chặn, người dùng bỏ qua kiểm tra hoặc scan không hoàn tất. |
| Security settings | **project_security_setting_updated**, **project_security_exclusion_created**, **project_security_exclusion_updated** | Phát hiện thay đổi cấu hình scanner hoặc thêm ngoại lệ. |
| Deployment | **deployment_approved**, **deployment_rejected**, **deployment_started** | Theo dõi phê duyệt và bắt đầu deployment vào protected environment. |
| Quyền thành viên | **member_created**, **member_updated**, **member_destroyed** | Phát hiện tài khoản mới, thay đổi role hoặc xóa thành viên. |

Tên và phạm vi event thay đổi theo phiên bản GitLab. Một số event mới chỉ có từ các phiên bản gần đây; hãy kiểm tra danh sách event types của đúng phiên bản instance trước khi xây dựng rule SIEM.

### Event nào có thể không xuất hiện trong giao diện?

Trong danh sách event types, cột **Saved to database** cho biết event có được lưu để truy vấn trong UI/API hay không. Ví dụ:

- **variable_viewed_api** ghi nhận truy cập CI/CD variable qua API và là event không lưu trong database.
- **variable_viewed_graphql** ghi nhận truy cập giá trị variable qua GraphQL và là event không lưu trong database.
- **project_cicd_settings_accessed** ghi nhận người dùng mở trang CI/CD Settings và không lưu trong database.
- **job_artifact_downloaded** và **user_authenticated_using_job_token** là các event có thể chỉ có qua streaming.

Nếu tổ chức chỉ xem audit events trong giao diện, một số hoạt động nhạy cảm có thể không xuất hiện ở đó. Khi cần giám sát liên tục, hãy cấu hình streaming tới SIEM hoặc thu thập định kỳ bằng API trong giới hạn mà GitLab hỗ trợ.

## 3. Phạm vi và giới hạn audit events theo gói GitLab

Khả năng thu thập phụ thuộc offering, subscription tier và cấu hình:

| Khả năng | GitLab.com | GitLab Self-Managed |
|---|---|---|
| Xem audit events và truy vấn bằng API | Premium, Ultimate | Premium, Ultimate |
| Stream audit events đến SIEM hoặc đích ngoài | Ultimate | Ultimate |
| Thu thập application logs của GitLab | GitLab vận hành và lưu log; khách hàng không truy cập trực tiếp | Tất cả tier, theo quyền quản trị instance |
| Xem sign-in events của chính người dùng | Tất cả tier | Tất cả tier |

Trên Free, người dùng có thể xem sign-in events của chính mình trong Authentication log. Điều đó không đồng nghĩa có thể xem audit events đầy đủ ở phạm vi project/group.

Với Premium, audit events có thể được xem trong GitLab hoặc truy xuất bằng API. Truy vấn UI/API giới hạn cửa sổ thời gian tối đa 30 ngày và khả năng tìm kiếm chi tiết còn hạn chế. Với Ultimate, có thể stream events đến SIEM để tìm kiếm, tương quan và lưu trữ dài hạn. Một số event chỉ được cung cấp qua streaming.

Với Self-Managed, application logs giúp điều tra request thất bại, endpoint không có audit event và hoạt động nội bộ. Với GitLab.com, GitLab vận hành và giữ application logs; khách hàng cần dùng các nguồn telemetry được cung cấp như audit events, job logs, security reports và log của hệ thống bên ngoài.

Audit events bổ sung cho quy trình logging và monitoring của tổ chức. Chúng không thay thế log tập trung, cloud audit logs, backup hoặc quy trình phản ứng sự cố.

## 4. Xem và truy xuất audit events

### Trong giao diện GitLab

Với project hoặc group trên Premium/Ultimate:

1. Mở project hoặc group cần điều tra.
2. Chọn **Secure > Audit events**.
3. Lọc theo người thực hiện và khoảng thời gian.
4. Mở sự kiện để xem actor, đối tượng, chi tiết thay đổi và thời điểm.

Với GitLab Self-Managed, administrator có thể xem audit events toàn instance trong **Admin > Monitoring > Audit events**. Phạm vi instance audit events không có trên GitLab.com theo cách quản trị instance Self-Managed.

Giao diện phù hợp cho kiểm tra nhanh và điều tra một actor/project trong một khoảng thời gian. Khi cần tìm kiếm sâu, tương quan nhiều project hoặc lưu bằng chứng dài hạn, dùng Audit Events API hoặc event streaming.

### Truy vấn Project Audit Events API

Endpoint lấy audit events của project:

~~~text
GET /api/v4/projects/:id/audit_events
~~~

Ví dụ truy vấn sự kiện trong một khoảng thời gian:

~~~sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $AUDIT_READ_TOKEN" \
  --url "$GITLAB_URL/api/v4/projects/$PROJECT_ID/audit_events?created_after=2026-12-01T00:00:00Z&created_before=2026-12-02T00:00:00Z"
~~~

Thay **AUDIT_READ_TOKEN**, **GITLAB_URL** và **PROJECT_ID** bằng thông tin của hệ thống thu thập. Người có role Maintainer trở lên có thể truy xuất audit events của mọi người trong project; Developer chỉ xem được các sự kiện gắn với hành động của chính họ.

API mặc định trả 20 sự kiện mỗi trang. Hãy đọc header **Link** để lấy trang tiếp theo và dùng keyset pagination khi truy xuất liên tiếp. Mỗi truy vấn created_after/created_before không được vượt quá 30 ngày.

Các endpoint tương ứng:

| Phạm vi | Endpoint |
|---|---|
| Project | **GET /api/v4/projects/:id/audit_events** |
| Group | **GET /api/v4/groups/:id/audit_events** |
| Instance | **GET /api/v4/audit_events** |

Instance audit events yêu cầu administrator trên GitLab Self-Managed/Dedicated. Group/project API yêu cầu quyền phù hợp tại phạm vi tương ứng. Audit Events API thuộc Premium và Ultimate.

Không lưu access token đọc audit events trong repository hoặc log. Tài khoản thu thập nên có quyền đọc tối thiểu, dùng credential riêng và có lịch xoay vòng.

## 5. Tập trung audit events vào SIEM

Nếu cần phát hiện gần thời gian thực, cấu hình audit event streaming đến SIEM hoặc một destination được tổ chức quản lý. Tùy offering, GitLab hỗ trợ destination như HTTP endpoint, Amazon S3 hoặc Google Cloud Logging. Kiểm tra danh sách destination và event types được hỗ trợ ở đúng phiên bản.

Luồng thu thập điển hình:

~~~mermaid
flowchart LR
    A["GitLab project/group/instance"] --> B["Audit event stream"]
    B --> C["SIEM hoặc log platform"]
    C --> D["Chuẩn hóa actor, IP, project, event type"]
    D --> E["Tương quan với job/pipeline logs"]
    E --> F["Alert và incident case"]
    F --> G["Contain, revoke, rotate và verify"]
~~~

Khi cấu hình streaming:

- Chọn event types liên quan đến token, variables, Runner, security settings, secret push protection và deployment.
- Bảo vệ endpoint nhận event bằng TLS và xác thực request.
- Lưu event ở hệ thống độc lập với GitLab để người có quyền project không thể dễ dàng xóa bằng chứng tập trung.
- Giữ nguyên timestamp, actor, IP, entity/project path, event type và event ID.
- Theo dõi lỗi gửi, retry và khoảng thời gian mất event.
- Đặt retention theo yêu cầu điều tra, pháp lý và chính sách nội bộ.
- Kiểm tra định kỳ bằng một thay đổi cấu hình thử nghiệm đã được phê duyệt.

Nếu không có Ultimate, có thể truy vấn Audit Events API theo lịch rồi đưa dữ liệu vào log platform. Cách này không cung cấp các event chỉ streaming và có thể bị giới hạn bởi cửa sổ 30 ngày, phân trang và rate limit. Không dùng polling thưa đến mức có thể bỏ lỡ dữ liệu trước khi truy vấn.

## 6. Ghi nhận hành động nhạy cảm trong quy trình CI/CD

Audit events có giá trị hơn khi tổ chức xác định trước những hành động cần giám sát:

| Hành động | Dấu vết cần theo dõi | Câu hỏi kiểm tra |
|---|---|---|
| Thêm/sửa/xóa CI/CD variable | Event variable ở project/group/instance, người thực hiện, thời điểm. | Thay đổi có ticket, owner và mục đích hợp lệ không? |
| Tạo hoặc thu hồi token | PAT, Deploy Token, access token, runner token và job token events. | Token thuộc ai, scope nào, expiry nào và hệ thống nào dùng? |
| Thay đổi Runner | Đăng ký, token reset, tags, project assignment, unregistration. | Runner mới có được phê duyệt, cô lập và gán đúng project không? |
| Thay đổi pipeline security | Secret detection, push protection, scanner exclusions và policy settings. | Có ai tắt scanner hoặc thêm ngoại lệ bất thường không? |
| Thay đổi quyền project/group | Member create/update/destroy, role và access level. | Có tài khoản hoặc role mới ngoài quy trình cấp quyền không? |
| Download artifact | Job artifact download event nếu được stream; job metadata và quyền truy cập. | Ai tải artifact nhạy cảm, từ project/pipeline nào? |
| Phê duyệt/deploy production | Deployment approved/rejected/started, job log và deployment record. | Ai phê duyệt, ai khởi chạy, commit và artifact nào được triển khai? |
| Bỏ qua secret push protection | skip_secret_push_protection và lý do bypass nếu có. | Có ngoại lệ được duyệt hay người dùng đang tìm cách đẩy secret? |

Nên yêu cầu ticket hoặc change record cho các hành động có rủi ro cao. Lưu mã tham chiếu ticket trong mô tả thay đổi hoặc hệ thống quản lý thay đổi để người điều tra nối được sự kiện với phê duyệt.

Audit event ghi nhận thay đổi đã xảy ra; nó không tự xác nhận thay đổi có được phê duyệt hay không. Hãy so sánh với ticket, merge request, deployment approval và quy trình cấp quyền.

## 7. Secret Detection giúp phát hiện rò rỉ như thế nào?

GitLab có nhiều lớp phát hiện secret:

| Cơ chế | Thời điểm quét | Mục đích |
|---|---|---|
| Secret push protection | Khi push commit lên GitLab | Chặn push có secret được nhận diện trước khi commit được chấp nhận. |
| Pipeline secret detection | Sau khi nội dung đã được push và chạy trong CI/CD | Phát hiện secret đã có trong repository và tạo JSON report. |
| Client-side secret detection | Khi nhập nội dung issue hoặc merge request | Cảnh báo secret trong description/comment trước khi lưu. |

Pipeline secret detection có thể chạy ở mọi GitLab tier và tạo JSON report artifact. Các tính năng hiển thị finding trong merge request/security dashboard, quản lý vulnerability và security policy phụ thuộc Ultimate. Scanner cần Linux Runner với Docker hoặc Kubernetes executor; kiểm tra yêu cầu phiên bản và kiến trúc Runner trước khi bật.

Ví dụ thêm pipeline secret detection:

~~~yaml
include:
  - template: Security/Secret-Detection.gitlab-ci.yml

stages:
  - test
  - build
  - deploy
~~~

Nếu project đã có danh sách stages riêng, bảo đảm stage mà job secret_detection sử dụng có trong cấu hình. Đọc log job và tải JSON report khi cần kiểm tra chi tiết. Mặc định, pipeline secret detection quét commit trên default branch; có thể bật cho merge request pipelines để phát hiện sớm trên branch phát triển.

Secret push protection thuộc GitLab Ultimate. Khi phát hiện secret, GitLab có thể chặn push và hiển thị commit, file, dòng và loại secret. Nếu người dùng bỏ qua hoặc scanner không thể quét do lỗi/timeout/đầu vào lớn, hãy xem audit events như **skip_secret_push_protection**, **spp_scan_timeout**, **spp_too_many_changed_paths** và **spp_too_many_lines**.

Không xem scanner là bảo đảm tuyệt đối. Scanner có thể bỏ sót loại secret không được nhận diện, secret được mã hóa/biến đổi hoặc secret được đưa vào log/artifact sau khi pipeline chạy.

## 8. Vì sao Masked variable không ngăn được rò rỉ?

Masked variable giúp thay thế giá trị khớp trong job log bằng chuỗi che. Nó không ngăn script đọc biến và gửi giá trị đến nơi khác. Secret vẫn có thể bị lộ qua:

- Lệnh gửi HTTP hoặc DNS đến máy chủ ngoài.
- File artifact, cache hoặc report được upload.
- Docker image layer hoặc build metadata.
- Shell tracing, debug trace, verbose tool output.
- File cấu hình hoặc command history trong workspace của Runner.
- Log của cloud, registry hoặc dịch vụ nhận credential.
- Pipeline từ fork hoặc mã nguồn không đáng tin cậy chạy với quyền của project.

Các nguyên tắc giảm rủi ro:

- Lưu secret trong secret manager hoặc external secrets provider khi có thể.
- Dùng OIDC/workload identity hoặc credential ngắn hạn thay cho token dài hạn.
- Nếu dùng CI/CD variable, bật Masked, Hidden và Protected khi phù hợp; giới hạn environment scope.
- Không echo, printenv hoặc bật debug trace trong job có secret.
- Không truyền secret qua pipeline inputs, pipeline variables hoặc manual job form.
- Không lưu file chứa credential vào artifacts hoặc cache.
- Cấp quyền tối thiểu cho token, project, Runner và cloud role.
- Không chạy pipeline từ fork hoặc mã chưa review với secret production.
- Dùng file-type variable hoặc secret manager khi công cụ cần đọc credential từ file.

GitLab khuyến nghị lưu secret ngoài repository. Nếu dùng variable, Masked/Hidden/Protected chỉ là lớp giảm khả năng lộ; code chạy trong job vẫn có thể đọc giá trị mà job được cấp.

## 9. Quy trình xử lý khi phát hiện secret bị lộ

Khi xác nhận một secret có thể đã bị lộ, ưu tiên kiểm soát credential và giới hạn tác động. Quy trình dưới đây cần được điều chỉnh theo incident response policy của tổ chức:

~~~mermaid
flowchart TD
    A["Phát hiện secret trong commit/log/artifact"] --> B["Mở incident và lưu bằng chứng"]
    B --> C["Xác định loại secret, owner, scope và thời gian lộ"]
    C --> D["Contain pipeline, Runner hoặc quyền liên quan"]
    D --> E["Revoke/rotate credential và cập nhật nơi sử dụng"]
    E --> F["Xóa secret khỏi source, logs/artifacts theo chính sách"]
    F --> G["Tìm dấu hiệu sử dụng trái phép trong audit/cloud logs"]
    G --> H["Quét lại, kiểm tra credential mới và xác minh"]
    H --> I["Đóng incident, ghi lessons learned"]
~~~

### Bước 1: Mở incident và bảo toàn bằng chứng

Ghi nhận:

- Thời điểm phát hiện và thời điểm nghi ngờ bắt đầu lộ.
- Repository, branch, commit SHA, file/line hoặc job ID có chứa secret.
- Loại credential: PAT, Project/Group Access Token, Deploy Token, CI_JOB_TOKEN, cloud key, SSH key, database password hoặc webhook secret.
- Owner, scope, expiry, project/group và hệ thống mà credential có thể truy cập.
- Nơi secret xuất hiện: Git history, job log, artifact, cache, image layer, issue/MR, external service.
- Pipeline ID, job ID, Runner ID và actor liên quan.

Lưu bản log/artifact cần thiết vào vị trí điều tra được kiểm soát, quyền đọc hạn chế và retention rõ ràng. Không sao chép secret nguyên văn vào ticket, chat, email hoặc incident title. Trong ghi chú, dùng tên biến, loại token và một fingerprint an toàn nếu quy trình cho phép.

Không xóa log hoặc artifact ngay khi phát hiện. Bằng chứng có thể cần để xác định ai đã truy cập, secret bị lộ trong bao lâu và hành động nào đã xảy ra. Hạn chế quyền truy cập trước, sau đó lưu bằng chứng theo chính sách.

### Bước 2: Xác định phạm vi và mức độ ảnh hưởng

Xác định quyền của credential:

| Câu hỏi | Ví dụ |
|---|---|
| Credential thuộc hệ thống nào? | GitLab, AWS, GCP, Kubernetes, database, package registry. |
| Có quyền gì? | Read, write, deploy, admin, create token, access production data. |
| Áp dụng ở đâu? | Một project, group, namespace, cloud account hoặc toàn tổ chức. |
| Có thời hạn không? | Token theo job, token có expiry, key không thời hạn. |
| Ai có thể đọc nơi lộ? | Thành viên project, public internet, Runner, người tải artifact. |
| Đã có dấu hiệu bị dùng chưa? | API call lạ, IP lạ, pipeline lạ, deployment hoặc data access bất thường. |

Ưu tiên xử lý credential có quyền ghi/deploy/admin, credential truy cập dữ liệu production hoặc secret xuất hiện ở repository công khai. Tuy nhiên, token chỉ đọc cũng cần xử lý nếu có thể truy cập source, package hoặc dữ liệu nội bộ.

### Bước 3: Contain đường rò rỉ

Tùy nơi lộ, thực hiện một hoặc nhiều hành động:

- Dừng hoặc hủy pipeline/job đáng ngờ nếu nó tiếp tục gửi secret ra ngoài.
- Tạm khóa job, Runner hoặc webhook có dấu hiệu bị lạm dụng.
- Hạn chế quyền truy cập project, artifact hoặc log; tạm đổi visibility nếu nội dung bị công khai.
- Tạm dừng deployment hoặc job publish nếu credential có quyền production.
- Cô lập Runner tự quản lý nếu nghi ngờ workspace, Docker socket hoặc host bị xâm nhập.
- Nếu tài khoản người dùng bị chiếm quyền, làm theo quy trình khóa tài khoản và reset credential liên quan.

Containment không thay thế revoke/rotate. Nó chỉ giảm khả năng tiếp tục sử dụng credential hoặc tiếp tục phát tán dữ liệu trong lúc điều tra.

### Bước 4: Revoke hoặc rotate credential

Thu hồi hoặc xoay vòng secret ở hệ thống phát hành credential, không chỉ xóa biến trong GitLab:

- PAT: revoke token cũ và tạo token mới nếu còn cần.
- Project/Group Access Token: revoke token bị lộ; tạo token thay thế với role/scope tối thiểu.
- Deploy Token: revoke hoặc destroy token và cập nhật hệ thống pull/push.
- Cloud access key: disable/delete key cũ, tạo credential mới hoặc chuyển sang workload identity.
- SSH key: xóa public key khỏi các tài khoản/authorized_keys liên quan và tạo cặp mới.
- Database password: đổi mật khẩu, cập nhật secret store và kiểm tra connection pool/job.
- CI_JOB_TOKEN: token hết hạn khi job kết thúc; nếu bị lộ trong lúc job chạy, kiểm tra quyền người kích hoạt, pipeline, Runner và hành động đã thực hiện. Xử lý các credential dài hạn mà job token có thể truy cập.

Với token production, đánh giá ảnh hưởng availability trước khi thu hồi để tránh làm dừng dịch vụ ngoài dự kiến. Việc trì hoãn phải có owner, thời hạn và biện pháp giảm rủi ro rõ ràng. Không tiếp tục dùng credential đã xác nhận bị lộ chỉ vì đã xóa nó khỏi repository.

Ghi lại thời điểm phát hiện, thời điểm disable/revoke, người thực hiện, token ID hoặc fingerprint an toàn và hệ thống đã cập nhật.

### Bước 5: Loại secret khỏi code và nơi lưu trữ

Sau khi credential cũ đã bị vô hiệu hóa:

1. Xóa secret khỏi file, thay bằng biến tham chiếu hoặc secret manager.
2. Kiểm tra commit mới và merge request không còn giá trị nhạy cảm.
3. Xóa artifact/cache chứa secret theo quyền và retention policy sau khi đã bảo toàn bằng chứng cần thiết.
4. Xóa hoặc thay image/package có secret được bake vào.
5. Xem xét rewrite Git history nếu secret đã commit vào repository và chính sách yêu cầu.
6. Thông báo cho người có fork/clone hoặc mirror cần xử lý bản sao của repository.

Rewrite history chỉ giảm khả năng người khác vô tình nhìn thấy secret trong repository hiện tại. Nó không thu hồi credential và không xóa secret khỏi fork, clone, mirror, cache hoặc bản sao đã tải xuống. Vì vậy, revoke/rotate luôn là bước bắt buộc khi secret thực sự bị lộ.

### Bước 6: Điều tra hoạt động sau thời điểm lộ

Tìm kiếm theo khoảng thời gian từ trước lúc phát hiện đến sau khi credential bị thu hồi:

- Audit events về tạo/sửa/xóa CI/CD variables, token, SSH key, member, Runner, webhook và project settings.
- Pipeline/job được tạo bởi actor bất thường; commit hoặc file CI config mới xuất hiện.
- Job log, artifact download, cache và downstream pipeline có thể đã chứa hoặc sử dụng secret.
- IP, user agent, token owner và thời điểm trong log của GitLab.
- AWS CloudTrail, Google Cloud Audit Logs, Kubernetes audit logs, database logs, registry logs hoặc log của SaaS phát hành token.
- Thay đổi IAM role, policy, access key, deployment, data export hoặc resource được tạo ngoài quy trình.

Đối chiếu actor và IP với lịch làm việc, Runner, hệ thống CI và vị trí mạng đã biết. Một địa chỉ IP lạ là tín hiệu cần kiểm tra, không tự nó chứng minh hành vi độc hại. Tương tự, một pipeline do bot chạy có thể hợp lệ nếu được khởi tạo bởi workflow đã phê duyệt.

### Bước 7: Xác minh sau khắc phục

Chỉ kết thúc incident khi đã có bằng chứng rằng:

- Credential cũ không còn được chấp nhận.
- Credential mới được lưu ở nơi phù hợp, scope/role tối thiểu và expiry rõ ràng.
- Pipeline đã dùng credential mới thành công.
- Secret không còn trong source hiện tại, artifact, cache hoặc image phát hành.
- Các pipeline/job/webhook/Runner đáng ngờ đã được xử lý.
- Không phát hiện hoạt động trái phép chưa giải thích được trong GitLab và hệ thống bên ngoài.
- Secret Detection hoặc lịch sử scan đã được chạy lại khi phù hợp.
- Vulnerability/secret finding được chuyển sang trạng thái phù hợp sau khi credential đã revoke/rotate và nội dung đã được xử lý.

Không đánh dấu finding là Resolved chỉ vì xóa dòng secret khỏi source. GitLab giữ finding mở vì credential cũ vẫn có thể sử dụng được. Sau khi revoke/rotate và hoàn thành remediation, cập nhật trạng thái vulnerability theo quy trình của project.

## 10. Tự động thu hồi secret: hữu ích nhưng có giới hạn

GitLab có thể tự động phản hồi một số loại secret được phát hiện. Tùy loại credential và offering, hành động có thể là thu hồi token GitLab hoặc thông báo cho nhà cung cấp credential để họ xử lý.

Ví dụ, GitLab Secret Detection có thể tự động revoke một số GitLab personal access token và gửi email cho owner. Với một số credential AWS, Google Cloud hoặc Postman, GitLab có thể gửi thông báo cho đối tác phát hành. Khả năng này phụ thuộc loại secret, tier, project visibility và cấu hình instance.

Trên GitLab.com, automatic response được bật mặc định cho các trường hợp hỗ trợ. Trên GitLab Self-Managed/Dedicated, administrator cần bật cấu hình tương ứng và tích hợp đối tác nếu cần. Tài liệu GitLab hiện hành mô tả tính năng này ở Ultimate và chỉ xử lý một số secret được nhận diện trong public projects.

Không giả định mọi secret đều được tự động thu hồi. Với token không hỗ trợ, private project hoặc cấu hình chưa bật, owner vẫn phải revoke/rotate thủ công. Luôn xác nhận trạng thái credential ở hệ thống phát hành sau khi nhận thông báo tự động.

## 11. Ghi nhận incident và timeline

Một incident record nên giúp người khác tái dựng được diễn biến mà không cần đọc secret:

| Trường | Nội dung cần ghi |
|---|---|
| Incident ID | Mã sự cố trong hệ thống quản lý incident. |
| First observed | Thời điểm đầu tiên phát hiện secret. |
| Exposure window | Khoảng thời gian secret có thể đã truy cập được. |
| Secret type | PAT, Deploy Token, cloud key, SSH key, password... |
| Owner/system | Người sở hữu credential và dịch vụ sử dụng. |
| Scope/permissions | Project/group/account và quyền của credential. |
| Exposure locations | Commit, file, job log, artifact, cache, image, issue/MR. |
| Related pipeline/job | Pipeline ID, job ID, Runner ID, commit SHA. |
| Audit evidence | Event IDs, actor, IP, timestamp và thay đổi liên quan. |
| Containment | Hành động, người thực hiện và thời điểm. |
| Revocation/rotation | Token ID/fingerprint an toàn, thời điểm disable và credential thay thế. |
| Verification | Kết quả test credential mới và kiểm tra hoạt động bất thường. |
| Closure | Người phê duyệt đóng incident, nguyên nhân gốc và hành động phòng ngừa. |

Timeline nên chuẩn hóa thời gian về UTC khi đối chiếu API, SIEM và cloud logs. Giao diện GitLab có thể hiển thị giờ địa phương, trong khi Audit Events API thường trả timestamp UTC. Ghi rõ timezone để tránh sai lệch khi xác định thứ tự sự kiện.

## 12. Ví dụ điều tra: PAT xuất hiện trong job log

Giả sử job debug vô tình in biến **DEPLOY_API_TOKEN** vào log. Job log có thể được người có quyền project đọc và artifact của pipeline vẫn tồn tại.

~~~text
10:02 UTC  Pipeline 84521 bắt đầu
10:04 UTC  Job debug_config ghi giá trị token vào log
10:07 UTC  Pipeline hoàn tất
10:20 UTC  Maintainer phát hiện log có credential
10:24 UTC  Incident được mở, quyền truy cập log được rà soát
10:31 UTC  PAT cũ được revoke
10:38 UTC  PAT thay thế được tạo với scope tối thiểu
10:45 UTC  CI/CD variable được cập nhật và pipeline test chạy lại
11:05 UTC  Audit và cloud logs không phát hiện truy cập trái phép
11:20 UTC  Job log/artifact được xử lý theo retention policy
~~~

Các bước xử lý:

1. Ghi nhận project, pipeline ID, job ID, commit SHA và thời gian đầu tiên log xuất hiện.
2. Xác định owner, scope, expiry và dịch vụ mà PAT có thể truy cập.
3. Kiểm tra job script, shell tracing, include và commit gần thời điểm phát hiện.
4. Revoke PAT cũ; nếu credential dùng cho dịch vụ production, phối hợp owner để cập nhật mà không làm gián đoạn ngoài kế hoạch.
5. Tạo token thay thế với quyền chỉ đọc/ghi đúng API cần thiết và lưu vào secret store.
6. Sửa job để không in biến; tắt debug trace và xóa artifact/log theo chính sách sau khi bảo toàn bằng chứng.
7. Tìm audit events về token, CI variables, member, Runner và project settings; kiểm tra log của API mà PAT có quyền gọi.
8. Chạy lại pipeline kiểm thử, xác nhận token mới hoạt động và token cũ bị từ chối.
9. Ghi nguyên nhân gốc, ví dụ script debug dùng echo hoặc bật CI_DEBUG_TRACE, rồi thêm kiểm tra để ngăn tái diễn.

Xóa dòng token khỏi log hoặc rewrite commit không đủ để đóng incident. Token cũ phải bị thu hồi hoặc xoay vòng trước.

## 13. Những lỗi thường gặp khi điều tra

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Không thấy hành động truy cập variable trong audit UI | Event truy cập qua API/GraphQL có thể chỉ được stream, không lưu database. | Kiểm tra SIEM destination và danh sách event types; không chỉ dựa vào UI. |
| Không tìm được event cũ | API query vượt cửa sổ 30 ngày hoặc log đã hết retention. | Dùng SIEM/archive; chia truy vấn thành khoảng tối đa 30 ngày. |
| Audit event không cho biết secret value | Audit ghi nhận hành động và metadata, không phải kho lưu secret. | Đối chiếu variable/token inventory và hệ thống phát hành credential. |
| Masked variable vẫn bị lộ | Script gửi secret ra ngoài hoặc ghi vào artifact/cache. | Revoke/rotate, kiểm tra network egress, artifact, cache và external logs. |
| Secret đã xóa khỏi Git nhưng finding còn mở | Credential cũ vẫn có thể được dùng. | Revoke/rotate trước, sau đó cập nhật finding sang Resolved. |
| Rewrite history nhưng fork vẫn còn secret | Fork/clone/mirror đã lưu bản sao cũ. | Revoke credential và thông báo xử lý các bản sao theo quy trình. |
| Job token bị lộ sau khi job kết thúc | Token đã hết hạn nhưng hành động trong thời gian job vẫn cần điều tra. | Kiểm tra actor, quyền token, Runner, pipeline và credential dài hạn mà job truy cập. |
| Không có application logs trên GitLab.com | GitLab vận hành và giữ application logs của GitLab.com. | Dùng audit events, job logs, pipeline metadata và cloud/service logs. |
| Audit event streaming bị thiếu | Destination, network, auth header hoặc bộ lọc event type cấu hình sai. | Kiểm tra trạng thái destination, delivery failures, filter và event type. |
| Thu hồi token làm hệ thống dừng | Token được dùng chung cho nhiều dịch vụ hoặc không có credential thay thế. | Xác định dependency trước khi rotate, thông báo owner và kiểm tra từng consumer. |
| Secret scanner không phát hiện | Secret không thuộc pattern hỗ trợ, nằm trong file không quét hoặc scanner chưa chạy. | Dùng secret inventory, custom detection và kiểm tra lịch sử; không coi scan sạch là bằng chứng chắc chắn. |

## 14. Bài thực hành

Tạo một project thử nghiệm không chứa secret thật. Dùng token giả có định dạng dễ nhận diện và một dịch vụ giả lập:

1. Tạo CI/CD variable thử nghiệm và ghi nhận metadata owner, scope, expiry.
2. Tạo một merge request thay đổi biến hoặc cài đặt CI/CD; xem audit event tương ứng nếu tier hỗ trợ.
3. Bật pipeline secret detection và chạy scan với chuỗi thử nghiệm được công cụ nhận diện.
4. Nếu project có Ultimate, thử secret push protection trong project sandbox; ghi lại event khi push bị chặn và khi người dùng bypass theo quyền được phép.
5. Tạo job thử nghiệm ghi một giá trị giả vào log; xác định ai có quyền đọc log và artifact.
6. Mở incident record giả lập, ghi thời điểm phát hiện, pipeline/job ID, loại secret và nơi lộ.
7. Revoke token giả, tạo token mới với scope nhỏ hơn và cập nhật variable.
8. Xóa giá trị giả khỏi source và artifact thử nghiệm sau khi đã lưu bằng chứng cần thiết.
9. Chạy lại pipeline và xác nhận token cũ không còn hoạt động, token mới hoạt động đúng quyền.
10. Tìm audit events liên quan đến variable/token/Runner; ghi lại các event không có trong UI nhưng cần streaming nếu instance hỗ trợ.
11. Viết timeline và lessons learned, đề xuất một thay đổi để ngăn job in secret hoặc lưu secret vào artifact.

Không dùng credential production, không cố tình gửi secret thật ra Internet và không thay đổi audit/Runner settings của project đang phục vụ người dùng.

## 15. Tự kiểm tra

- [ ] Tôi phân biệt audit events, application logs, job logs và cloud audit logs.
- [ ] Tôi biết audit events ghi nhận actor, hành động, đối tượng, thời điểm và IP khi có dữ liệu.
- [ ] Tôi biết một số audit events chỉ được streaming và không xuất hiện trong UI/API.
- [ ] Tôi biết giới hạn tier: Premium xem/API, Ultimate streaming; Self-Managed có application logs theo cấu hình.
- [ ] Tôi nhận diện được event liên quan đến CI variables, token, Runner, secret push protection và deployment.
- [ ] Tôi biết truy vấn Audit Events API theo project/group/instance và giới hạn 30 ngày.
- [ ] Tôi hiểu Masked không ngăn script gửi secret ra ngoài hoặc ghi vào artifact/cache.
- [ ] Tôi phân biệt secret push protection và pipeline secret detection.
- [ ] Tôi thực hiện được các bước mở incident, xác định scope, contain, revoke/rotate, cleanup và verify.
- [ ] Tôi hiểu xóa secret khỏi Git history không thu hồi credential và không xóa các fork/clone.
- [ ] Tôi biết đối chiếu GitLab audit events với log của cloud, registry và dịch vụ sử dụng token.
- [ ] Tôi ghi lại timeline và bằng chứng mà không sao chép secret nguyên văn vào ticket/log.

## Tài liệu tham khảo

- [GitLab Docs: Security telemetry](https://docs.gitlab.com/security/security_telemetry/)
- [GitLab Docs: Audit event types](https://docs.gitlab.com/user/compliance/audit_event_types/)
- [GitLab Docs: Audit Events API](https://docs.gitlab.com/api/audit_events/)
- [GitLab Docs: Security incident response](https://docs.gitlab.com/security/responding_to_security_incidents/)
- [GitLab Docs: Secret detection](https://docs.gitlab.com/user/application_security/secret_detection/)
- [GitLab Docs: Pipeline secret detection](https://docs.gitlab.com/user/application_security/secret_detection/pipeline/)
- [GitLab Docs: Secret push protection](https://docs.gitlab.com/user/application_security/secret_detection/secret_push_protection/)
- [GitLab Docs: CI/CD variables](https://docs.gitlab.com/ci/variables/)
- [GitLab Docs: Automatic response to leaked secrets](https://docs.gitlab.com/user/application_security/secret_detection/automatic_response/)
