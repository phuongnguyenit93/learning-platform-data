# Cung cấp thông tin xác thực đúng phạm vi cho máy chạy CI/CD

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, CI/CD runner là máy hoặc môi trường thực thi các job như build, test, đóng gói artifact, quét bảo mật và triển khai ứng dụng. Runner cần danh tính và quyền truy cập để thực hiện công việc, nhưng mỗi job chỉ nên nhận đúng thông tin xác thực cần thiết cho service, môi trường và hành động của nó.

Nếu runner dùng một tài khoản quản trị chung với quyền rộng, một job build bị xâm phạm có thể đọc secret production, sửa hạ tầng hoặc phát hành artifact trái phép. Nếu dùng credential dài hạn được lưu trong biến môi trường hoặc file cấu hình, credential có thể bị lộ qua log, cache, artifact, process dump hoặc một workflow không đáng tin cậy. Vì vậy, cấp credential cho runner là bài toán về danh tính, phạm vi quyền, thời hạn, nguồn cấp và ranh giới tin cậy.

Bài học này trình bày cách dùng workload identity và OIDC để cấp credential ngắn hạn, cách lấy secret từ secret manager, cách tách quyền build/test/deploy, bảo vệ runner trước pull request không đáng tin cậy và thu hồi quyền khi job kết thúc. Mục tiêu là để runner thực hiện đúng công việc được giao mà không trở thành một tài khoản có quyền truy cập toàn hệ thống.

Sau bài học này, người học có thể:

- Phân biệt runner identity, user identity, secret và access token.
- Xác định trust boundary của hosted runner, self-hosted runner và ephemeral runner.
- Dùng OIDC/workload identity federation để đổi token của job lấy credential ngắn hạn.
- Giới hạn quyền theo repository, branch, tag, environment, service và hành động.
- Lấy secret đúng thời điểm từ secret manager và tránh để lộ qua log hoặc artifact.
- Tách identity build, publish và deploy; kiểm soát job từ pull request/fork.
- Thiết kế rotation, revocation, audit và xử lý sự cố credential.

## 1. Runner là một principal cần được quản lý

Runner là môi trường chạy mã do pipeline chỉ định. Mã đó có thể đến từ repository, dependency, build script, action/plugin, container image hoặc lệnh triển khai. Vì runner thực thi mã, bất kỳ mã nào có quyền chạy trong job đều có thể tác động đến những credential mà job đó truy cập được.

Cần phân biệt các khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Runner | Môi trường thực thi job | Hosted runner, self-hosted runner, ephemeral VM |
| Principal/identity | Danh tính mà hệ thống dùng để xác thực yêu cầu | Workload identity của job hoặc service account |
| Credential | Bằng chứng dùng để chứng minh danh tính hoặc quyền | OIDC token, access token, certificate |
| Secret | Giá trị nhạy cảm mà job cần sử dụng | Signing key, API key, database password |
| Permission/policy | Phạm vi hành động identity được phép thực hiện | Chỉ push image vào một repository |
| Trust policy | Điều kiện identity nào được đổi lấy quyền | Chỉ job từ repo và environment được phép |

Runner không nên kế thừa danh tính cá nhân của người tạo workflow. Nên dùng danh tính workload có thể truy vết đến job, repository, revision và environment. Như vậy, quyền của người dùng và quyền của automation được quản lý riêng.

## 2. Xác định trust boundary của runner

Mỗi loại runner có rủi ro khác nhau. Chọn runner cần xét mã nào được chạy, dữ liệu nào có thể truy cập và runner được tái sử dụng ra sao.

| Loại runner | Đặc điểm | Kiểm soát quan trọng |
|---|---|---|
| Hosted runner dùng chung | Nhà cung cấp quản lý hạ tầng và thường tạo môi trường theo job | Kiểm tra isolation, quyền token và cách lưu artifact/cache |
| Self-hosted runner lâu dài | Tổ chức tự quản lý máy chạy, có thể tái sử dụng workspace | Cô lập job, dọn workspace, cập nhật OS và bảo vệ network |
| Ephemeral runner | Tạo cho một job hoặc một lần chạy rồi hủy | Không tái sử dụng disk/credential; xác minh teardown |
| Container runner | Job chạy trong container trên host hoặc cluster | Container không tự tạo ranh giới bảo mật tuyệt đối; kiểm soát host và socket |
| Runner có quyền production | Có thể triển khai hoặc thay đổi môi trường thật | Chỉ nhận job đáng tin cậy, identity riêng, approval và audit |

Một self-hosted runner không nên chạy đồng thời job không đáng tin cậy và job có quyền production. Nếu job trước để lại file, process, Docker socket, credential cache hoặc workspace có thể truy cập, job sau có thể thừa hưởng trạng thái đó.

Ephemeral runner giảm rủi ro tồn dư giữa các job nhưng không thay thế least privilege. Trong thời gian job chạy, mã độc vẫn có thể sử dụng mọi credential được cấp cho job đó. Vì vậy, cần giảm quyền, rút ngắn thời hạn credential và giới hạn network access.

## 3. Thiết kế identity riêng cho từng công việc

Không nên dùng một identity duy nhất cho toàn bộ pipeline nếu các giai đoạn có mục đích và mức độ tin cậy khác nhau.

Một cách phân tách thường dùng:

- **Build identity:** đọc source và dependency, ghi artifact vào vùng staging hoặc build repository.
- **Test identity:** truy cập fixture và dịch vụ kiểm thử, không có quyền production.
- **Publish identity:** đẩy artifact đã được kiểm tra vào registry phát hành hoặc ký provenance.
- **Deploy staging identity:** cập nhật workload staging và đọc secret staging.
- **Deploy production identity:** chỉ triển khai service/environment được phê duyệt.
- **Infrastructure identity:** thay đổi tài nguyên hạ tầng trong phạm vi module hoặc account được chỉ định.

Mỗi identity nên có owner, mục đích, policy và thời hạn. Nếu một job chỉ cần đọc image từ registry thì không cấp quyền xóa image hoặc quản trị registry. Nếu một job chỉ cần cập nhật một Deployment trong namespace cụ thể thì không cấp cluster-admin.

Identity tách biệt cũng giúp thu hồi chính xác. Khi build job bị xâm phạm, tổ chức có thể thu hồi build identity mà không phải thay toàn bộ quyền deploy production.

## 4. Ưu tiên workload identity và OIDC federation

Workload identity cho phép job chứng minh danh tính của chính workload đang chạy. Với OIDC federation, nền tảng CI phát hành một token có claims mô tả job hoặc workflow; cloud provider hoặc dịch vụ đích xác minh token đó theo trust policy rồi cấp credential ngắn hạn.

Luồng khái quát:

~~~mermaid
sequenceDiagram
    participant J as CI/CD Job
    participant I as CI OIDC Issuer
    participant C as Cloud/Secret Provider
    participant R as Resource
    J->>I: Yêu cầu OIDC token
    I-->>J: Token có issuer, audience, subject và claims
    J->>C: Đổi token theo trust policy
    C->>C: Xác minh chữ ký, issuer, audience và subject
    C-->>J: Credential ngắn hạn với role được giới hạn
    J->>R: Gọi API trong phạm vi quyền
    R-->>J: Kết quả theo policy
~~~

OIDC token của CI không tự động là quyền truy cập cloud. Nó là bằng chứng danh tính để dịch vụ đích quyết định có tin job đó hay không. Trust policy cần xác minh các claim quan trọng, chẳng hạn:

- **Issuer:** token được phát hành bởi CI provider được tin cậy.
- **Audience:** token được tạo cho đúng dịch vụ nhận, tránh dùng token cho mục đích khác.
- **Subject:** xác định repository, branch, tag, environment hoặc workflow theo khả năng của provider.
- **Repository/organization:** giới hạn nguồn mã được phép yêu cầu identity.
- **Environment:** production deploy chỉ được đổi token khi job chạy trong environment được bảo vệ.
- **Workflow/ref:** chỉ workflow hoặc revision đã được phê duyệt được nhận quyền.

Tên claim và cú pháp subject khác nhau theo nhà cung cấp. Cần kiểm tra token claims thực tế và tài liệu trust provider trước khi tạo policy. Không nên dùng wildcard rộng cho toàn tổ chức nếu chỉ một repository cần quyền.

## 5. Dùng credential ngắn hạn thay cho khóa dài hạn

Credential ngắn hạn có thời gian sống giới hạn và thường được cấp theo phiên làm việc của job. Khi hết hạn, credential không còn dùng được; job cần lấy phiên mới theo policy nếu vẫn được phép.

Ưu điểm:

- Giảm thời gian credential có thể bị lạm dụng nếu bị lộ.
- Hạn chế nhu cầu lưu access key tĩnh trong CI secret store.
- Có thể gắn session với job, role, environment và thời điểm.
- Hỗ trợ thu hồi hoặc chặn cấp mới ở trust policy.
- Giúp audit biết job nào đã nhận credential.

Credential ngắn hạn vẫn có thể bị đánh cắp và dùng trong thời gian còn hiệu lực. Do đó, cần đặt TTL vừa đủ cho công việc, giới hạn scope và tránh in token ra log. Không cấp token có thời hạn dài hơn nhiều so với job chỉ để tránh việc refresh.

Nếu nền tảng không hỗ trợ federation, có thể cần credential tĩnh như phương án chuyển tiếp. Khi đó nên dùng secret manager, giới hạn quyền, đặt lịch rotation, theo dõi sử dụng và có kế hoạch loại bỏ. Không lưu access key trong repository, Docker image, script hoặc file artifact.

## 6. Giới hạn quyền theo resource, action và environment

Least privilege nghĩa là identity chỉ có quyền tối thiểu cần thiết để hoàn thành công việc. Quyền nên được giới hạn theo ba chiều:

1. **Resource:** service, repository, namespace, cluster, account, bucket hoặc secret cụ thể.
2. **Action:** read, write, deploy, restart, publish, sign, delete hoặc administer.
3. **Environment:** development, test, staging hoặc production.

Ví dụ:

| Job | Resource | Quyền phù hợp |
|---|---|---|
| Build | Source repository và dependency registry | Read source/dependency |
| Publish image | Một image repository cụ thể | Push tag/digest, không xóa repository |
| Deploy staging | Namespace staging của một service | Update workload và đọc secret staging |
| Deploy production | Namespace production của service được chỉ định | Update workload sau approval |
| Cleanup preview | Tài nguyên preview gắn với PR | Xóa resource có label/owner khớp |

Tránh cấp quyền wildcard như quản trị toàn account, toàn cluster hoặc toàn registry nếu không cần thiết. Quyền xóa nên được tách khỏi quyền cập nhật thông thường. Quyền tạo hoặc sửa IAM policy cần thuộc một quy trình đặc biệt, không gắn mặc định vào deploy identity.

Khi nền tảng hỗ trợ điều kiện theo tag, session attribute hoặc namespace, nên dùng để ràng buộc resource với service và environment. Policy cần được kiểm thử bằng cả trường hợp được phép và bị từ chối.

## 7. Tách quyền build, test, publish và deploy

Các giai đoạn CI/CD có mức độ tin cậy khác nhau. Build job thường chạy nhiều script và dependency; deploy job tác động trực tiếp đến môi trường. Nếu tất cả cùng dùng một token, lỗi ở giai đoạn build có thể trở thành quyền thay đổi production.

Một chuỗi quyền có thể thiết kế như sau:

~~~mermaid
flowchart LR
    A["Build identity<br/>Read source"] --> B["Artifact + digest"]
    B --> C["Test/scan identity<br/>Read artifact"]
    C --> D{"Quality gates đạt?"}
    D -->|Không| X["Dừng pipeline"]
    D -->|Có| E["Publish/sign identity"]
    E --> F["Immutable release artifact"]
    F --> G["Approval environment"]
    G --> H["Deploy identity<br/>Target environment only"]
    H --> I["Verify deployment"]
~~~

Các nguyên tắc:

- Build job không cần quyền deploy production.
- Test job không cần secret production.
- Publish identity chỉ ghi vào repository artifact được chỉ định.
- Deploy identity chỉ truy cập môi trường mục tiêu.
- Cùng một artifact digest được promote giữa các môi trường.
- Approval gắn với release ID, digest và environment.
- Quyền ký artifact nên tách khỏi quyền sửa source hoặc deploy nếu mức bảo đảm yêu cầu.

Không build lại artifact trong giai đoạn production nếu mục tiêu là phát hành đúng gói đã qua kiểm tra. Hãy chuyển artifact bất biến cùng digest và provenance để deploy identity chỉ cần quyền đọc artifact đó.

## 8. Cấp secret từ secret manager đúng thời điểm

Secret manager là nơi lưu và kiểm soát truy cập các giá trị nhạy cảm. Runner nên xác thực với secret manager bằng workload identity rồi lấy đúng secret cần dùng ngay trước bước thực thi.

Một quy trình phù hợp:

1. Job xác thực workload identity.
2. Secret manager kiểm tra issuer, subject, audience và policy.
3. Job yêu cầu secret theo tên hoặc path cụ thể.
4. Secret manager xác minh quyền read của identity.
5. Secret được cấp trong thời gian ngắn hoặc thông qua cơ chế mount/injection.
6. Job sử dụng secret mà không in giá trị ra log.
7. Khi job kết thúc, credential và dữ liệu tạm được xóa hoặc hết hạn.

Nên dùng secret path tách theo service và environment, ví dụ:

~~~text
/ci/checkout-api/staging/registry-publish
/ci/checkout-api/staging/deploy
/ci/checkout-api/production/deploy
~~~

Các path trên là ví dụ tổ chức. Mỗi identity chỉ nên đọc đúng path cần thiết. Không cấp một secret bundle chứa mọi credential của tổ chức cho tất cả runner.

Nếu secret được inject thành environment variable, mọi tiến trình con trong phạm vi job có thể có khả năng đọc nó. Với secret nhạy cảm, cân nhắc file mount có permission giới hạn, helper process hoặc API trực tiếp từ secret manager. Dù dùng cách nào, cần bảo đảm secret không bị copy vào artifact, cache, test report hoặc crash dump.

## 9. Bảo vệ secret khỏi log, artifact và cache

Secret có thể bị lộ dù không được commit vào source. Các đường rò rỉ thường gặp:

- Lệnh debug in toàn bộ environment.
- Shell tracing hiển thị giá trị biến.
- Error message chứa URL có token hoặc header Authorization.
- Test failure đính kèm request/response nhạy cảm.
- Artifact hoặc cache lưu file cấu hình đã render secret.
- Process dump hoặc workspace còn sót file.
- Build script không đáng tin cậy đọc environment.
- Secret được truyền qua command-line argument và xuất hiện trong process listing.

Các biện pháp:

- Tắt shell tracing ở bước xử lý secret.
- Không dùng lệnh dump toàn bộ environment.
- Redact header, token và secret trong log.
- Tránh truyền secret qua command-line argument nếu có phương thức an toàn hơn.
- Không đưa secret vào build artifact hoặc Docker layer.
- Không cache thư mục chứa credential hoặc file cấu hình đã render.
- Xóa file tạm bằng cleanup handler và dùng workspace riêng.
- Kiểm tra test report, crash dump và artifact trước khi lưu.
- Dùng secret scanning cho repository và artifact khi phù hợp.

Masking trong CI log là lớp bảo vệ bổ sung, không phải bảo đảm tuyệt đối. Nếu secret được biến đổi, encode, chia nhỏ hoặc xuất hiện trong ngữ cảnh khác, hệ thống có thể không nhận diện được. Cách an toàn nhất là không để job không cần thiết tiếp cận secret.

## 10. Pull request từ fork và mã nguồn không đáng tin cậy

Pull request từ fork hoặc contributor bên ngoài có thể chứa workflow, build script hoặc dependency do người gửi kiểm soát. Nếu job đó nhận secret hoặc chạy trên self-hosted runner có quyền production, mã không đáng tin cậy có thể đánh cắp credential hoặc tác động hạ tầng.

Cần thiết kế trust boundary:

- Job kiểm tra pull request không đáng tin cậy không nhận secret production.
- Không cấp OIDC subject cho branch/ref tùy ý nếu trust policy chỉ nên tin protected branch.
- Tách runner pool cho untrusted code và trusted release workflow.
- Không chạy job untrusted trên self-hosted runner có quyền truy cập network nội bộ nhạy cảm.
- Không chia sẻ workspace, cache có credential hoặc persistent disk giữa untrusted và trusted jobs.
- Yêu cầu merge vào protected branch và approval trước khi chạy deploy job.
- Giới hạn quyền token mặc định của workflow.
- Kiểm tra nguồn gốc và pin phiên bản action/plugin/dependency được dùng.

Một pipeline có thể chạy lint/test cho fork bằng quyền read-only, sau đó chỉ khi code được merge vào branch được bảo vệ mới chạy job publish hoặc deploy với workload identity. Không nên dùng trigger có ngữ cảnh tin cậy cao để thực thi script do PR không tin cậy kiểm soát mà vẫn cấp secret cho job.

## 11. Self-hosted runner và cô lập môi trường thực thi

Self-hosted runner cho phép truy cập network, phần cứng hoặc công cụ nội bộ mà hosted runner không có. Nhưng runner lâu dài có thể giữ lại trạng thái giữa các job.

Các kiểm soát cần có:

- Dùng runner group riêng theo trust level và environment.
- Tạo runner ephemeral cho job có quyền cao nếu nền tảng hỗ trợ.
- Không cho untrusted job chạy trên runner production.
- Chạy job bằng user không đặc quyền; không cấp quyền quản trị host mặc định.
- Không mount Docker socket hoặc host filesystem rộng nếu không cần.
- Cập nhật OS, runner agent và dependency định kỳ.
- Xóa workspace, temp file và credential cache sau mỗi job.
- Hạn chế outbound network theo nhu cầu.
- Theo dõi runner registration token và thu hồi token cũ.
- Hủy runner khi phát hiện compromise thay vì chỉ xóa workspace.

Container không tự bảo đảm isolation nếu container chia sẻ host kernel, privileged mode hoặc socket quản trị. Với job không đáng tin cậy, cần đánh giá ranh giới isolation của hạ tầng thực tế.

## 12. Bảo vệ environment và approval cho production

Production thường cần policy nghiêm ngặt hơn staging. Một workflow có thể yêu cầu approval trước khi job nhận deploy identity hoặc trước khi secret production được cấp.

Một thiết kế tốt:

- Environment production được bảo vệ bằng required reviewers hoặc approval policy.
- Deploy identity chỉ được cấp khi job gắn với environment hợp lệ.
- Trust policy ràng buộc repository, protected ref và environment.
- Change window và release policy được kiểm tra trước khi cấp quyền.
- Approval gắn với artifact digest và execution plan.
- Mọi thay đổi production được ghi actor, timestamp và deployment ID.
- Emergency access có thời hạn, lý do và audit riêng.

Nên cấp credential production càng muộn càng tốt: sau khi build, test, scan và approval đã hoàn tất. Job không cần credential production không nên có khả năng yêu cầu hoặc đọc nó.

Approval không làm cho một workflow độc hại trở nên an toàn nếu approver không thấy phạm vi thay đổi. Thông tin phê duyệt phải bao gồm service, environment, digest, quyền được cấp và hành động dự kiến.

## 13. Rotation, expiry và revocation

Credential cần có vòng đời. Với credential ngắn hạn, expiry thường do provider quản lý; với secret tĩnh, tổ chức phải có kế hoạch rotate và thu hồi.

| Hoạt động | Khi thực hiện | Mục tiêu |
|---|---|---|
| Issue | Khi job cần truy cập resource | Cấp credential đúng scope và TTL |
| Refresh | Khi job hợp lệ cần tiếp tục sau khi token gần hết hạn | Cấp phiên mới theo cùng trust policy |
| Expire | Khi TTL kết thúc | Credential không còn được chấp nhận |
| Rotate | Theo lịch hoặc sau thay đổi nhân sự/hệ thống | Thay secret tĩnh bằng giá trị mới |
| Revoke | Khi nghi ngờ lộ hoặc identity không còn cần | Chặn credential hoặc ngăn cấp mới |
| Review | Theo chu kỳ | Loại quyền dư thừa và identity không sử dụng |

Khi phát hiện credential bị lộ:

1. Xác định identity, resource và thời gian có thể bị ảnh hưởng.
2. Thu hồi token/secret hoặc vô hiệu hóa trust policy liên quan.
3. Kiểm tra audit log để tìm hành động đã thực hiện.
4. Xác định job, runner, artifact, cache hoặc log có thể chứa credential.
5. Cô lập runner nếu nghi ngờ host bị xâm nhập.
6. Rotate secret liên quan và kiểm tra các credential phụ thuộc.
7. Xác minh quyền cũ không còn hoạt động.
8. Ghi incident và cải thiện policy.

Xóa secret khỏi CI settings không nhất thiết thu hồi token đã được cấp hoặc bản sao đã bị lấy. Cần revoke tại hệ thống phát hành credential và kiểm tra quyền thực tế.

## 14. Audit và quan sát việc cấp credential

Mỗi lần cấp hoặc sử dụng credential cần có khả năng truy vết về job và resource. Audit log nên cho biết:

- Identity hoặc role được dùng.
- Repository, workflow, ref và environment.
- Issuer, audience và subject đã được xác minh.
- Resource và action được truy cập.
- Thời điểm cấp, thời hạn và thời điểm hết hạn.
- Kết quả allow/deny và lý do.
- Job ID, runner ID và deployment ID nếu có.
- Thay đổi policy hoặc secret access liên quan.

Không ghi giá trị token hoặc secret vào audit log. Có thể ghi fingerprint hoặc session ID nếu nền tảng hỗ trợ và nếu giá trị đó không cho phép tái sử dụng credential.

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Credential issuance count | Số phiên credential được cấp theo job/environment |
| Denied federation requests | Token không đạt trust policy |
| Long-lived secret usage | Tần suất còn dùng credential tĩnh |
| Expired token failures | Job gặp lỗi do TTL hoặc refresh |
| Privileged role usage | Tần suất identity có quyền cao được dùng |
| Secret access by path | Secret path nào được truy cập và bởi identity nào |
| Unused identity/permission | Quyền hoặc identity không còn sử dụng |

Nếu một job bất ngờ yêu cầu secret production hoặc role quản trị, policy có thể từ chối và tạo cảnh báo. Việc quan sát cần phát hiện cả hành vi được phép nhưng bất thường, không chỉ request bị deny.

## 15. Ví dụ: pipeline deploy Checkout API với OIDC

Một pipeline triển khai Checkout API lên staging và production. Build job chỉ đọc source; publish job ghi image vào registry; deploy job đổi OIDC token lấy quyền cập nhật đúng namespace.

~~~yaml
name: checkout-release

permissions:
  contents: read
  id-token: write

jobs:
  build:
    runs-on: ephemeral-build-runner
    permissions:
      contents: read
    steps:
      - name: Checkout source
        run: checkout-source
      - name: Build and test
        run: build-and-test
      - name: Export artifact digest
        run: write-release-digest

  publish:
    needs: build
    runs-on: ephemeral-publish-runner
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Exchange OIDC identity
        run: exchange-oidc-for-registry-session
      - name: Publish immutable image
        run: publish-image-by-digest

  deploy-staging:
    needs: publish
    environment: staging
    runs-on: ephemeral-deploy-runner
    permissions:
      id-token: write
    steps:
      - name: Exchange OIDC identity
        run: exchange-oidc-for-staging-session
      - name: Deploy approved digest
        run: deploy-checkout-api-to-staging

  deploy-production:
    needs: deploy-staging
    environment: production
    runs-on: ephemeral-deploy-runner
    permissions:
      id-token: write
    steps:
      - name: Exchange OIDC identity
        run: exchange-oidc-for-production-session
      - name: Deploy approved digest
        run: deploy-checkout-api-to-production
~~~

Đây là workflow minh họa, không phải file chạy trực tiếp trên một CI provider. Tên runner và lệnh chỉ biểu diễn vai trò. Trong triển khai thực tế cần dùng cú pháp provider, action đã pin phiên bản và trust policy kiểm tra claim cụ thể.

Trust policy cho production chỉ nên chấp nhận job từ repository, protected ref và environment được chỉ định. Production deploy identity có quyền cập nhật workload Checkout API trong namespace production và đọc các secret path cần thiết. Nó không cần quyền quản trị cloud account, sửa IAM hoặc truy cập database trực tiếp nếu quy trình deploy không yêu cầu.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Dùng một access key quản trị cho mọi job | Một job bị xâm phạm có thể tác động toàn hệ thống | Tách identity theo job và môi trường |
| Lưu credential dài hạn trong repository | Secret có thể bị lộ qua commit hoặc fork | OIDC federation và secret manager |
| Trust OIDC chỉ theo organization wildcard | Repository hoặc branch ngoài dự kiến có thể nhận quyền | Ràng buộc issuer, audience, subject, ref và environment |
| Cấp production secret cho pull request từ fork | Mã không tin cậy có thể lấy secret | Chạy fork job read-only, không cấp secret |
| Tái sử dụng self-hosted runner giữa trust level khác nhau | Job sau có thể đọc trạng thái còn sót | Ephemeral runner và runner group riêng |
| Cấp quyền cluster-admin cho deploy job | Một lỗi pipeline có thể chiếm cluster | Namespace/resource/action scoped RBAC |
| Dùng token TTL quá dài | Tăng thời gian credential bị lạm dụng | TTL vừa đủ và refresh theo policy |
| Chỉ xóa secret khỏi CI settings | Credential đã cấp hoặc bản sao vẫn có thể hoạt động | Revoke ở issuer/provider và kiểm tra audit |
| Đưa secret vào command line hoặc artifact | Lộ qua process listing, log hoặc file lưu trữ | Secret injection có kiểm soát và redaction |
| Dựa vào masking log như lớp bảo vệ duy nhất | Biến đổi secret có thể vượt masking | Ngăn job không cần thiết tiếp cận secret |
| Không audit secret access | Khó điều tra credential bị lạm dụng | Ghi identity, resource, action và job ID |
| Dùng cùng identity build và deploy | Build script có thể lấy quyền production | Tách quyền và promote artifact bất biến |

## 17. Checklist cấp credential cho CI/CD runner

### Identity và trust

- [ ] Mỗi job có identity phù hợp với mục đích.
- [ ] Trust policy kiểm tra issuer, audience và subject.
- [ ] Repository, ref, workflow và environment được giới hạn.
- [ ] OIDC token không được coi là quyền truy cập tự động.
- [ ] Credential có TTL ngắn và được cấp theo nhu cầu.

### Least privilege

- [ ] Quyền giới hạn theo resource, action và environment.
- [ ] Build, test, publish, staging deploy và production deploy tách biệt.
- [ ] Deploy identity không có quyền quản trị rộng không cần thiết.
- [ ] Quyền xóa, IAM và secret administration được tách riêng.
- [ ] Artifact digest được promote giữa môi trường mà không build lại.

### Runner và secret

- [ ] Untrusted PR/fork không nhận secret production.
- [ ] Self-hosted runner được phân vùng theo trust level.
- [ ] Runner có quyền cao dùng môi trường ephemeral khi phù hợp.
- [ ] Secret được lấy từ secret manager đúng thời điểm.
- [ ] Secret không xuất hiện trong log, artifact, cache hoặc process argument.
- [ ] Workspace và credential cache được dọn sau job.

### Production và vận hành

- [ ] Production environment có approval và protected ref.
- [ ] Approval gắn với release ID, digest và execution plan.
- [ ] Có rotation, expiry và revocation procedure.
- [ ] Audit log truy vết được job, identity, resource và action.
- [ ] Có cảnh báo khi job yêu cầu quyền bất thường.
- [ ] Đã diễn tập xử lý credential lộ và cô lập runner.

## 18. Kết luận

CI/CD runner cần danh tính để truy cập source, registry, secret manager và môi trường triển khai. Danh tính đó phải đại diện cho workload cụ thể, có trust policy rõ ràng và chỉ được cấp quyền cần thiết cho job đang chạy. OIDC federation và workload identity giúp giảm phụ thuộc vào khóa dài hạn; credential ngắn hạn, secret manager và identity tách biệt giúp giới hạn tác động khi job hoặc runner bị xâm phạm.

An toàn không chỉ phụ thuộc vào cách lưu secret. Cần kiểm soát mã nào được chạy trên runner, claim nào được tin cậy, resource và action nào được phép, khi nào production credential được cấp, cách thu hồi và cách truy vết. Khi mỗi job chỉ nhận credential đúng phạm vi và đúng thời điểm, pipeline có thể tự động hóa việc triển khai mà vẫn giữ ranh giới bảo mật rõ ràng.
