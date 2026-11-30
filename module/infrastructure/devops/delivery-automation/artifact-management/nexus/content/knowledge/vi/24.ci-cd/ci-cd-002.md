# Cấp thông tin xác thực bằng kho bí mật của nền tảng CI

## 1. Mục tiêu và nguyên tắc

Pipeline CI/CD thường cần truy cập Sonatype Nexus Repository để tải dependency, publish package, push container image hoặc tải release artifact. Job phải có credential phù hợp với repository và quyền đã được cấp.

Credential có thể là username/password, token, user token hoặc cơ chế do identity provider cung cấp tùy Nexus version và authentication realm. Dù dùng loại nào, pipeline cần lấy secret từ kho bí mật được quản lý, chỉ cung cấp cho job cần dùng và tránh ghi secret vào source code, log, cache hoặc artifact.

Bài này hướng dẫn cấp credential bằng kho bí mật của nền tảng CI cho Maven, npm, NuGet, Docker/OCI và HTTP clients.

**Phạm vi:** Ví dụ dùng Nexus Repository 3 và nền tảng CI phổ biến. Tên secret, giao diện, syntax và credential mechanism phụ thuộc nền tảng CI, Nexus version/edition và authentication realm. Hostname, repository, account là giả định; không dùng credential thật trong ví dụ.

## 2. Secret store và runtime injection

Cần phân biệt:

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| Secret store | Lưu trữ và quản lý vòng đời credential | CI secret manager, vault tổ chức, cloud secret manager |
| Secret value | Dữ liệu xác thực được bảo vệ | Password, access token, client secret |
| Runtime injection | Cấp giá trị cho job đang chạy | Masked environment variable, credential binding, temporary file, credential provider |

Secret store bảo vệ dữ liệu khi lưu và quản lý quyền truy cập. Runtime injection đưa giá trị vào đúng process/job khi cần. Không tạo bản sao lâu dài trong repository, image, cache hoặc workspace sau job.

```mermaid
flowchart TD
    A["Tạo identity riêng trong Nexus"] --> B["Gán quyền repository tối thiểu"]
    B --> C["Lưu credential trong CI secret manager"]
    C --> D["Authorize pipeline/job đọc secret"]
    D --> E["Inject tại runtime"]
    E --> F["Maven / npm / NuGet / Docker / HTTP"]
    F --> G["Nexus Repository"]
    E --> H["Audit log đã redaction"]
    H --> I["Rotate / revoke / review"]
```

Secret manager không tự tạo quyền Nexus. Nexus vẫn cần identity, authentication method và role/privilege đúng. Masking log không thay thế least privilege và kiểm soát đầu ra.

## 3. Xác định credential cần thiết

Không tạo một account admin dùng chung cho mọi pipeline. Xác định workflow và quyền nhỏ nhất cần có.

| Workflow | Repository access | Quyền thường cần |
| --- | --- | --- |
| Build tải Maven/npm/NuGet dependency | Group/proxy endpoint được duyệt | Read/browse cần thiết |
| CI publish Maven release | Hosted Maven repository | Read dependency và deploy đúng repository |
| CI publish npm package | npm hosted repository | Publish package |
| CI push container image | Docker hosted/registry connector | Push đúng namespace; pull base image nếu cần |
| Release tải Raw artifact | Raw repository cụ thể | Read |
| Release upload Raw bundle | Raw hosted repository | Upload/write theo scope |
| Admin automation | Repository/config administration | Chỉ cấp nếu tác vụ thực sự cần |

Tách credential theo môi trường, read/publish, repository format/team, pipeline identity và người dùng tương tác/máy tự động.

Tên account minh họa:

```text
nexus-ci-maven-read
nexus-ci-maven-publish-payments
nexus-ci-npm-publish-ui
nexus-ci-docker-push-payments
nexus-release-raw-read
```

Account thật cần owner, mục đích, ngày tạo, rotation/expiry và quy trình thu hồi.

## 4. Thiết kế quyền trên Nexus

Trước khi đưa credential vào CI:
1. Tạo service account hoặc token identity riêng theo khả năng Nexus/auth realm.
2. Gán role có privilege read hoặc upload trên đúng repository.
3. Không gán delete, manage repository hoặc administer security nếu không cần.
4. Kiểm tra quyền hiệu lực, gồm role trực tiếp, group mapping và anonymous access.
5. Thử thao tác được phép và bị từ chối.
6. Lưu owner và quy trình thu hồi trong inventory.

Ví dụ: build job tải dependency qua `maven-all` cần read; release job publish `payment-api` chỉ cần deploy vào `maven-releases`. Credential có thể xóa mọi repository hoặc thay đổi user/role sẽ tạo blast radius lớn.

Nexus có thể dùng user token, LDAP/SSO hoặc external identity tùy version/realm. Cách tạo và scope phụ thuộc tính năng được công bố; không giả định mọi token có cùng expiration hay quyền.

## 5. Tạo và lưu secret trong CI

1. Tạo credential trong Nexus/identity provider theo policy.
2. Đưa username/token/password vào CI secret store hoặc vault được tích hợp.
3. Đặt tên mô tả mục đích, môi trường và scope; không nhúng secret vào tên.
4. Giới hạn project, repository, environment, branch hoặc deployment context được phép đọc.
5. Yêu cầu approval cho secret production nếu nền tảng hỗ trợ.
6. Kiểm tra masking/redaction bằng giá trị thử nghiệm không nhạy cảm.
7. Ghi nhận owner, expiry/rotation và phương án revoke.

Không lưu secret trong workflow YAML, Dockerfile, Maven POM, file .npmrc/NuGet.Config/settings.xml đã commit, build artifact, test report, cache, image layer, ticket, chat, README, shell history hoặc screenshot.

Secret có thể được inject qua environment variable, temporary file hoặc credential provider. Chọn cơ chế giảm nguy cơ lộ qua process listing, diagnostic dump và workspace.

## 6. Scope quyền truy cập secret

Secret chỉ cấp cho job thực sự cần. Dùng các cơ chế scope project, environment, protected branch/tag, deployment approval hoặc reusable pipeline theo policy của nền tảng.

### 6.1. Branch và pull request không tin cậy

Không cấp credential publish production cho pipeline từ fork hoặc pull request chưa được tin cậy. Contributor có thể sửa workflow/script để exfiltrate secret nếu job được cấp quyền.

Với pipeline PR:
- Chạy build/test không cần Nexus write credential nếu có thể.
- Nếu cần dependency private, cấp read-only credential giới hạn và chỉ cho nguồn PR được duyệt.
- Không chạy script tùy ý từ fork trong job có secret production.
- Tách validation workflow khỏi release/publish workflow.
- Chỉ cấp publish credential sau protected branch/tag, review và approval.
- Kiểm tra reusable workflow và trigger permission.

Masked variable không chống exfiltration: job có quyền đọc secret có thể gửi nó qua network hoặc encode trước khi in.

### 6.2. Environment và self-hosted runner

Credential production nên gắn với environment được bảo vệ và approval. Job chỉ download artifact không cần credential publish.

Runner tự quản lý có thể giữ workspace, cache, process hoặc file sau job. Dùng ephemeral runner hoặc cleanup được xác minh. Không dùng chung máy giữa trust domain khác nhau với credential nhạy cảm nếu chưa cô lập. Hạn chế quyền OS account của agent và kiểm soát network egress.

## 7. Inject environment variable an toàn

Tên biến giả định:

```text
NEXUS_USERNAME
NEXUS_PASSWORD
NEXUS_TOKEN
NEXUS_MAVEN_READ_USER
NEXUS_MAVEN_READ_TOKEN
```

Nền tảng CI map secret vào environment variable của step/job. Không đặt giá trị literal trong YAML, không echo secret, không dump toàn bộ environment và không bật shell tracing (set -x) trong step có credential. Hạn chế scope variable vào đúng step.

Một số tool nhận credential qua environment, số khác yêu cầu file cấu hình. Tránh đặt token trong command argument nếu process list, debug output hoặc CI audit có thể ghi lại. Ưu tiên stdin, credential provider hoặc file tạm có permission chặt.

### 7.1. Temporary credential file

Khi client yêu cầu file như Maven settings.xml hoặc NuGet config:
- Sinh từ template không chứa secret.
- Ghi bằng CI secret variable/credential binding.
- Dùng thư mục tạm riêng, quyền đọc chỉ cho runner account.
- Không upload file thành artifact.
- Không cache workspace có file đó.
- Xóa sau job kể cả khi step lỗi.
- Không in nội dung file vào log.

Trên Linux, dùng umask hạn chế permission trước khi ghi. Trên Windows runner, đặt ACL phù hợp cho service account. Cleanup là lớp bổ sung; ephemeral workspace và access control vẫn quan trọng.

## 8. Maven: credential qua settings.xml

Maven khớp repository/server với <server><id> trong settings.xml. Project POM hoặc mirror config xác định repository/mirror ID; credential tương ứng nằm trong settings runtime.

Template không chứa secret:

```xml
<settings>
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_MAVEN_USER}</username>
      <password>${env.NEXUS_MAVEN_TOKEN}</password>
    </server>
  </servers>
</settings>
```

Placeholder môi trường trong ví dụ cần được thay theo cách interpolation được Maven version hỗ trợ; kiểm tra với Maven settings và auth scheme thực tế. User token của Nexus có thể có username/password riêng; không coi token bất kỳ là password nếu realm không hỗ trợ.

Đặt file runtime ở vị trí riêng và gọi Maven với option settings (thường -s hoặc --settings). Đảm bảo server id khớp repository/mirror ID Maven thực sự dùng. Không commit settings chứa secret.

### 8.1. Kiểm tra Maven credential

- Xác minh effective settings/mirror mà không in secret.
- Kiểm tra server ID khớp chính xác repository/mirror ID.
- Thử resolve dependency từ Nexus bằng read credential.
- Thử deploy vào hosted bằng publish credential ở job riêng.
- Xác nhận read credential không thể deploy.
- Cẩn thận với Maven debug (-X), vì có thể tiết lộ cấu hình/URL nhạy cảm.

## 9. npm: token trong runtime .npmrc

npm registry auth thường được cấu hình trong .npmrc. Ví dụ template:

```text
registry=https://nexus.example.org/repository/npm-all/
//nexus.example.org/repository/npm-all/:_authToken=${NEXUS_NPM_TOKEN}
always-auth=true
```

Đường dẫn auth phải khớp registry host/path mà npm dùng. Tùy npm version và Nexus authentication, có thể cần always-auth, scope-specific registry hoặc auth entry khác. Không commit token vào project .npmrc.

Tạo .npmrc runtime trong workspace/job tạm; bảo đảm file không bị cache/upload. Có thể dùng NPM_CONFIG_USERCONFIG để trỏ npm tới config riêng nếu nền tảng hỗ trợ. Kiểm registry hiệu lực bằng npm config get registry; không dump config có token.

### 9.1. Tách install và publish

- Install: read-only token và registry group/proxy được duyệt.
- Publish: credential có quyền publish vào npm hosted repository.
- Không publish vào group/proxy trừ khi sản phẩm/documentation chỉ định workflow được hỗ trợ.
- Kiểm package scope/namespace để tránh dependency confusion.
- Dùng exact version và lockfile cho release.

Không cache .npmrc, home directory hoặc workspace nếu file có token. Cache package content có thể hữu ích, nhưng tách dữ liệu package khỏi credential config.

## 10. NuGet: credential provider và NuGet.Config

NuGet có thể lấy credential qua credential provider, environment/CI integration hoặc NuGet.Config tùy feed/client. Ưu tiên provider được Nexus/feed và nền tảng CI hỗ trợ.

Ví dụ NuGet.Config chỉ khai báo source:

```xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="nexus" value="https://nexus.example.org/repository/nuget-all/v3/index.json" />
  </packageSources>
</configuration>
```

Cấp credential qua provider/secret mechanism phù hợp. Nếu phải sinh config chứa credentials:
- Dùng file tạm, không commit.
- Xác nhận encryption/credential support của OS và client.
- Không mặc định encrypted config dùng được trên runner khác.
- Hạn chế ACL file.
- Xóa sau job và redaction log.

### 10.1. Restore và push dùng identity riêng

Restore cần read feed. Push cần write hosted repository. Dùng account/secret tách biệt:
- dotnet restore từ group feed với read credential.
- dotnet nuget push chỉ trong publish workflow.
- Read credential bị từ chối khi push.
- Publish credential không có quyền admin/delete ngoài yêu cầu.

Không thêm public source ngoài policy để lách lỗi auth; kiểm source mapping và Nexus group membership.

## 11. Docker/OCI: registry login bằng stdin

Docker client hỗ trợ đưa password qua stdin:

```bash
printf '%s' "$NEXUS_DOCKER_TOKEN" \
  | docker login registry.example.org \
      --username "$NEXUS_DOCKER_USER" \
      --password-stdin
```

--password-stdin tránh đặt password trực tiếp trong command argument của docker login. Token vẫn đi qua environment và pipe; hạn chế quyền job và không bật shell tracing. Không in token ra log.

Docker credential helper có thể lưu credential trong cấu hình người dùng hoặc credential store. Trên ephemeral runner, dùng helper/store được quản lý, giới hạn thời gian sống và xóa logout/config theo policy. Không cache Docker config/credential store cùng build cache nếu chứa auth material.

Sau push/pull, xác minh image reference và digest. Registry login không đồng nghĩa quyền push mọi namespace; Nexus role và connector policy vẫn quyết định quyền.

### 11.1. Registry endpoint và token realm

Docker Registry auth challenge có thể trỏ tới token realm riêng. Kiểm hostname, TLS và allowlist endpoint theo Nexus deployment. Nếu token realm khác host, không tự động gửi secret tới host chưa xác minh.

## 12. HTTP/curl: tránh credential trên command line

Ví dụ download không cần auth:

```bash
curl --fail --show-error --location \
  --output artifact.tar.gz \
  "https://nexus.example.org/repository/raw-releases/tool/1.2.0/artifact.tar.gz"
```

Với endpoint cần authentication, tránh đặt password/token trong URL hoặc command argument. Dùng credential mechanism của CI, netrc tạm với permission hạn chế, stdin hoặc phương thức được tổ chức hỗ trợ. Không lưu .netrc vào artifact/cache.

File .netrc có secret chỉ tạo runtime trong thư mục tạm, permission owner-only trên OS hỗ trợ, không in ra và xóa sau job. Trên Windows, kiểm ACL thay vì dùng chmod kiểu Unix.

Không bật verbose trace (curl -v/trace-ascii) với credential nếu chưa redaction; Authorization header có thể xuất hiện. Nếu cần chẩn đoán, dùng test account và log đã lọc.

## 13. Masking log không đủ bảo vệ credential

Masking che một số giá trị nguyên vẹn nhưng không bảo đảm mọi dạng biểu diễn:
- Secret có thể bị encode, split, biến đổi hoặc thêm newline.
- Tool có thể ghi credential vào error/debug log hoặc HTTP trace.
- Shell tracing in command đã expand.
- Crash dump/environment dump có thể chứa secret.
- Temporary file có thể bị upload qua artifact/cache.
- Script độc hại có thể exfiltrate secret qua network.

Biện pháp cần kết hợp:
1. Least privilege và credential scope nhỏ.
2. Job/branch/environment authorization.
3. Secret masking/redaction.
4. Không log environment/config/Authorization header.
5. Ephemeral runner và cleanup workspace.
6. Network egress policy/allowlist nếu phù hợp.
7. Review workflow/script có quyền đọc secret.
8. Audit secret access và Nexus activity.

Không dùng secret thật để test masking; dùng dummy sentinel không nhạy cảm.

## 14. Rotation, expiration và revoke

Credential cần owner và lịch review. Quy trình rotation:
1. Tạo credential mới với scope tối thiểu như credential cũ.
2. Cập nhật secret store bằng version mới.
3. Chạy pipeline test read/publish trong phạm vi được duyệt.
4. Xác nhận job dùng credential mới.
5. Thu hồi credential cũ tại Nexus/identity provider.
6. Kiểm pipeline, runner hoặc config cũ không còn dùng.
7. Ghi thời gian, owner, secret reference version và kết quả.

Không revoke credential cũ trước khi có phương án chuyển đổi nếu điều đó làm gián đoạn release. Nếu secret bị lộ, ưu tiên revoke theo incident policy và chấp nhận pipeline dừng để xử lý.

Xóa secret khỏi CI không làm credential cũ mất hiệu lực. Khi nghi lộ, revoke tại issuer, kiểm audit log, rà runner/artifact và tạo secret mới.

## 15. Kiểm thử và troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| 401 Unauthorized | Secret sai/hết hạn, realm hoặc token format sai | Secret reference/version, credential type, account status |
| 403 Forbidden | Đăng nhập được nhưng thiếu privilege | Nexus role, repository và action |
| Local chạy, CI thất bại | CI không có user config/credential helper | Runtime injection và client config |
| Maven 401 | Server ID không khớp hoặc settings không được đọc | -s path, effective settings đã redaction, mirror ID |
| npm 401 | .npmrc auth path không khớp registry | Registry URL, scoped auth entry, npm version |
| NuGet NU1301/401 | Feed provider/config sai | Service index, provider, source name |
| Docker login 401 | Registry host/realm/service/scope sai | Auth challenge, connector, token audience |
| Docker push 403 | Identity chỉ có pull hoặc sai namespace | Nexus role và hosted repository |
| Credential lộ trong log | Debug/shell tracing/config dump | Tắt tracing, redaction, rotate nếu lộ |
| Job khác đọc secret | Scope project/branch/environment rộng | CI permission model/protected variables |
| Secret không rotate | Runner/cache/file cũ vẫn dùng | Secret version, workspace, inventory |
| Pipeline fork đọc secret | Trust policy sai | Trigger permission, protected environment |
| Secret file bị upload | Artifact/cache pattern quá rộng | Exclude config, cleanup, output inventory |

Runbook:
1. Ghi job ID, pipeline, branch/ref, runner identity và thời điểm.
2. Xác định client, repository và action.
3. Phân biệt 401 authentication với 403 authorization; redact response.
4. Kiểm secret reference/version/expiry, không in secret.
5. Xác nhận đúng runtime file/variable được client đọc.
6. Kiểm repository URL, mirror/server ID, registry host hoặc token realm.
7. Kiểm Nexus role/privilege và effective identity.
8. Kiểm log CI/Nexus sau redaction; tìm dấu hiệu lộ secret.
9. Nếu nghi lộ, revoke tại issuer và rotate theo incident plan.
10. Re-run bằng test identity/credential mới với quyền nhỏ nhất.

Không khắc phục 403 bằng cách cấp admin hoặc 401 bằng hardcode password.

## 16. Checklist nghiệm thu cấp credential cho CI

- [ ] Mỗi pipeline có identity/service account riêng theo chức năng.
- [ ] Read và publish credential được tách.
- [ ] Nexus role chỉ có privilege cần thiết trên repository đích.
- [ ] Secret lưu trong secret manager, không ở Git/config source.
- [ ] Secret access scope theo project, environment và protected ref.
- [ ] Pipeline fork/PR không tin cậy không nhận publish secret.
- [ ] Runtime injection chỉ cấp cho job/step cần dùng.
- [ ] Maven server ID khớp repository/mirror ID.
- [ ] npm runtime .npmrc dùng đúng registry host/path.
- [ ] NuGet dùng credential provider/config phù hợp runner.
- [ ] Docker login dùng --password-stdin và credential store được kiểm soát.
- [ ] HTTP client không đặt token/password trong URL hoặc log.
- [ ] Không echo/dump secret; shell tracing và verbose auth log được kiểm soát.
- [ ] Temporary secret files không bị cache/artifact upload.
- [ ] Runner/workspace cleanup và egress phù hợp trust model.
- [ ] Có expiry, rotation, revoke, owner và audit.
- [ ] Test read được, write đúng scope và ngoài scope bị từ chối.
- [ ] Runbook xử lý 401/403/expiry/leak và pipeline rollback sẵn sàng.

## 17. Kết luận

Cấp credential cho CI an toàn bắt đầu từ identity riêng và quyền Nexus tối thiểu. Secret được lưu trong kho bí mật của nền tảng CI hoặc vault được quản lý, sau đó chỉ inject vào đúng job ở runtime. Maven, npm, NuGet, Docker và HTTP có cách nhận credential khác nhau; file cấu hình có secret phải được tạo tạm, giới hạn quyền và loại khỏi cache/artifact.

Masking log chỉ là một lớp bảo vệ. Cần protected branch/environment, cô lập runner, không chạy code không tin cậy với secret production, TLS hợp lệ, audit và rotation/revoke tại nơi phát hành credential. Kiểm thử cả thao tác được phép và bị từ chối bằng identity thực tế. Khi quyền, secret scope và vòng đời được quản lý cùng nhau, pipeline có thể truy cập Nexus mà không biến credential thành rủi ro lan rộng trong chuỗi build và phát hành.

