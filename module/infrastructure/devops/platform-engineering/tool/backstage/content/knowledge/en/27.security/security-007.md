# Bảo vệ dữ liệu trong log, task output và tài liệu đã xuất bản

> **Chương: Bảo mật.** Trong **DEVOPS_BACKSTAGE**, dữ liệu có thể rời khỏi nơi tạo ra theo nhiều đường: backend ghi log, Scaffolder lưu task parameters và outputs, CI tạo TechDocs artifacts, rồi storage phân phối tài liệu cho người đọc. Một token không xuất hiện trên giao diện vẫn có thể bị ghi vào log, task history, file sinh ra hoặc tài liệu đã publish. Bài này hướng dẫn phân loại dữ liệu, giữ secret khỏi log và task output, giới hạn quyền xem task, kiểm soát nội dung TechDocs và thiết kế pipeline xuất bản an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân loại dữ liệu công khai, nội bộ, nhạy cảm và bí mật.
2. Vẽ được luồng dữ liệu từ request tới log, task store, repository và TechDocs storage.
3. Thiết kế log có cấu trúc mà không ghi token, cookie, password hoặc raw payload.
4. Hiểu cơ chế redaction của Backstage logger và giới hạn của nó.
5. Đưa secret vào Scaffolder action qua `environment.secrets`.
6. Giữ secret khỏi template parameters, task outputs, step outputs và generated files.
7. Giới hạn người được xem task, step và log bằng Permission Framework.
8. Dùng audit events để truy vết task mà không ghi secret.
9. Kiểm duyệt nội dung docs trước khi build và publish TechDocs.
10. Phân biệt HTML sanitization với data confidentiality và access control.
11. Phân quyền giữa CI publisher, TechDocs backend và người đọc.
12. Xây dựng checklist, test và quy trình xử lý khi dữ liệu nhạy cảm bị lộ.

## 2. Phân loại dữ liệu trước khi xử lý

Không thể bảo vệ dữ liệu nếu chưa xác định mức độ nhạy cảm và ai được phép đọc nó. Hãy phân loại ngay khi thiết kế API, action, log event và tài liệu.

| Mức | Loại dữ liệu | Ví dụ trong DEVOPS_BACKSTAGE | Cách xử lý |
|---|---|---|---|
| Public | Có thể công bố rộng rãi | Hướng dẫn sử dụng portal, API công khai, tên sản phẩm | Có thể ghi log hoặc publish sau review |
| Internal | Chỉ dành cho nhân viên/tổ chức | Component name, team owner, sơ đồ service nội bộ | Chỉ lưu ở hệ thống nội bộ; giới hạn theo mục đích |
| Sensitive | Có thể gây rủi ro nếu bị lộ | Email cá nhân, hostname nội bộ, request payload, deployment topology, task parameters | Hạn chế truy cập, che hoặc rút gọn trước khi log/publish |
| Secret | Có thể cấp quyền hoặc mạo danh | OAuth token, API key, password, private key, session cookie, database URL chứa credential | Secret manager; chỉ truyền cho backend/action cần dùng; tuyệt đối không log hoặc publish |

Một dữ liệu có thể đổi mức theo ngữ cảnh. Tên một service có thể là Internal, nhưng tên service kết hợp với hostname production, version dễ bị khai thác và lịch bảo trì có thể trở thành Sensitive.

### 2.1 Quy tắc xử lý theo mục đích

- **Log** cần cho biết điều gì đã xảy ra, ở đâu, khi nào và kết quả ra sao. Không cần giữ toàn bộ request hoặc response.
- **Task output** cần truyền kết quả cần thiết cho bước tiếp theo hoặc cho người dùng. Không cần trả credential đã dùng để thực hiện action.
- **Tài liệu đã publish** cần giúp người đọc vận hành và phát triển. Không cần chứa secret, dữ liệu cá nhân hoặc chi tiết hạ tầng vượt quá đối tượng độc giả.

### 2.2 Xác định data owner

Mỗi nguồn dữ liệu nên có owner chịu trách nhiệm:

- Service owner: phân loại dữ liệu thuộc service và tài liệu vận hành.
- Platform team: quy định log fields, Scaffolder policy và TechDocs pipeline.
- Security team: quy định secret handling, DLP, retention và incident response.
- Repository owner: review nội dung trước khi merge và publish.
- Backstage operator: bảo vệ cấu hình, plugin, task store, log storage và docs storage.

Không giao trách nhiệm bảo mật dữ liệu chỉ cho người viết template hoặc tài liệu. Pipeline và quyền truy cập phải được thiết kế ở cấp nền tảng.

## 3. Luồng dữ liệu và các điểm dễ rò rỉ

Một luồng self-service điển hình có nhiều nơi lưu trữ khác nhau:

```mermaid
flowchart TD
  USER["Developer / Request"] --> FORM["Scaffolder form"]
  FORM --> TASK["Task parameters and task store"]
  SECRET["Secret manager / runtime environment"] --> ACTION["Backend action"]
  TASK --> ACTION
  ACTION --> PROVIDER["Git / CI / Cloud / Kubernetes"]
  ACTION --> OUTPUT["Task events, step outputs, task result"]
  OUTPUT --> TASKSTORE["Task database and log stream"]
  PROVIDER --> REPO["Generated repository"]
  REPO --> CI["Docs build and security scan"]
  CI --> ARTIFACT["TechDocs artifact storage"]
  ARTIFACT --> TDB["techdocs-backend"]
  TDB --> READER["TechDocs Reader"]
  ACTION --> LOG["Backend logs / SIEM"]
```

Các điểm cần kiểm soát:

| Điểm | Dữ liệu có thể bị lộ | Kiểm soát chính |
|---|---|---|
| HTTP request | Authorization header, cookie, body | Không log raw headers/body; redact trường nhạy cảm |
| Backend logger | Runtime token, upstream error, config | Log field allowlist, sanitize message, root logger redaction |
| Scaffolder form | Parameters do user nhập | Không yêu cầu nhập secret qua form |
| Task store | Parameters, step events, outputs, task metadata | Secret context, output minimization, task permissions |
| Generated workspace | File cấu hình, .env, credential tạm | Không ghi secret vào workspace; cleanup |
| Git repository | Source code, YAML, Markdown, build config | Secret scanning, PR review, branch protection |
| TechDocs artifact | HTML, JSON, hình ảnh, file tĩnh | Content scan, storage ACL, publication approval |
| Log platform | Bản sao log và retention | RBAC, encryption, retention và audit |

Một secret bị log có thể tiếp tục tồn tại trong log aggregation, backup, SIEM, export và bản sao sự cố. Xóa dòng log ở một dashboard không đồng nghĩa đã thu hồi mọi bản sao. Nếu credential bị lộ, cần revoke/rotate trước, sau đó mới xử lý các bản lưu.

## 4. Bảo vệ dữ liệu trong backend logs

Log phải đủ để chẩn đoán nhưng không trở thành bản sao của request, database record hoặc secret store.

### 4.1 Chỉ log những trường cần thiết

Ví dụ log an toàn cho một lần trigger deployment:

```ts
logger.info('Deployment request accepted', {
  operationId,
  entityRef,
  environment,
  actorRef,
  correlationId,
});
```

Những trường này giúp tìm operation và actor mà không cần ghi credential hay payload đầy đủ.

Tránh các cách sau:

```ts
// Không log request đầy đủ
logger.info('Request received', { headers: req.headers, body: req.body });

// Không log token hoặc credential
logger.debug('Using provider token', { token });

// Không nối upstream response vào message
logger.error('Provider request failed', {
  response: sanitizedResponse,
});
```

Upstream errors có thể chứa request headers, URL có query secret, body hoặc thông tin tài khoản. Hãy chuyển chúng thành error code và correlation ID đã kiểm duyệt.

### 4.2 Dùng structured logging

Ưu tiên log message ngắn cùng object metadata có schema ổn định:

```ts
logger.warn('Deployment provider request failed', {
  provider: 'argo-cd',
  operation: 'trigger',
  entityRef,
  statusCode: safeStatusCode,
  errorCode: normalizedErrorCode,
  correlationId,
});
```

Không đưa object tùy ý vào log chỉ vì logger hỗ trợ structured fields. Hãy định nghĩa các field cho phép và loại bỏ những field như `token`, `password`, `authorization`, `cookie`, `clientSecret`, `privateKey`, `requestBody` hoặc `rawResponse`.

Nếu log text có dữ liệu do người dùng kiểm soát, loại bỏ hoặc escape CR/LF và ký tự điều khiển để tránh log injection hoặc giả mạo nhiều dòng log.

### 4.3 Redaction của Backstage root logger

Backstage root logger hỗ trợ redaction cho các giá trị cấu hình nhạy cảm đã được nhận diện. Có thể cấu hình log level, metadata, override theo plugin/message và `redactAllowlist`.

Ví dụ cấu hình:

```yaml
backend:
  logger:
    level: info
    meta:
      environment: production
    overrides:
      - matchers:
          plugin: scaffolder
        level: info
    # Chỉ thêm giá trị đã xác nhận an toàn.
    # Không dùng allowlist để bỏ qua redaction cho credential.
    redactAllowlist: []
```

`redactAllowlist` là danh sách giá trị được cho phép xuất hiện trong log dù bình thường có thể bị redaction. Chỉ thêm giá trị đã xác nhận không nhạy cảm. Không đưa secret vào allowlist để “làm log dễ đọc”.

Redaction của cấu hình không thay thế việc kiểm duyệt dữ liệu runtime. Ví dụ, token lấy từ HTTP request hoặc từ response provider có thể không nằm trong tập secret cấu hình mà logger biết để redaction. Vì vậy, không log giá trị đó ngay từ đầu.

### 4.4 Không log toàn bộ exception một cách mù quáng

Khi bắt lỗi:

1. Chuyển lỗi thành loại lỗi đã chuẩn hóa.
2. Ghi operation ID và correlation ID.
3. Chỉ giữ status code, provider code hoặc error category cần thiết.
4. Không ghi raw request/response, headers hoặc token.
5. Giữ stack trace ở nơi có quyền truy cập hạn chế nếu thực sự cần.

Ví dụ:

```ts
try {
  await deploymentClient.trigger({ entityRef, environment });
} catch (error) {
  const failure = normalizeProviderError(error);

  logger.error('Deployment trigger failed', {
    entityRef,
    environment,
    errorCode: failure.code,
    correlationId,
  });

  throw new DeploymentOperationError(
    'Unable to trigger deployment',
    { cause: error },
  );
}
```

Nếu exception được gửi tới error reporting service, hãy kiểm tra SDK có thu thập request context, breadcrumbs, local variables hoặc response body không. Cấu hình scrubbers ở error reporter cũng là một phần của log/data protection.

## 5. Bảo vệ secrets trong Backstage configuration

Không lưu secret trực tiếp trong `app-config.yaml` được commit vào repository.

Backstage configuration hỗ trợ lấy giá trị từ environment variable hoặc file. Trong production, nên inject secret từ secret manager của nền tảng triển khai vào runtime environment hoặc file được mount với quyền đọc giới hạn.

Ví dụ dùng environment substitution:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Ví dụ dùng file:

```yaml
deployment:
  credentials:
    clientSecret:
      $file: /var/run/secrets/deployment/client-secret
```

Với local development, `app-config.local.yaml` có thể dùng cho override và cần được loại khỏi Git. Trong production, chỉ người/identity cần thiết mới được đọc environment hoặc mounted secret files.

### 5.1 Nguyên tắc quản lý secret

- Dùng secret manager hoặc secret injection của runtime.
- Tách credential theo môi trường và integration.
- Cấp quyền tối thiểu, ưu tiên token ngắn hạn khi provider hỗ trợ.
- Không đặt secret trong frontend-visible config.
- Không đưa secret vào Catalog entity, template metadata hoặc repository.
- Không truyền secret qua query string hoặc URL.
- Có quy trình rotate, revoke và điều tra khi bị lộ.
- Không cho developer đọc secret production chỉ vì họ có thể chạy template.

### 5.2 Kiểm tra cấu hình đã publish

Trước khi commit config, kiểm tra:

- Không có giá trị credential literal.
- Không có file .env, private key hoặc token export.
- Không có URL chứa username/password hoặc query token.
- Không có redactAllowlist mở rộng ngoài nhu cầu.
- Không có config cho phép đọc các host nội bộ không cần thiết.

## 6. Bảo vệ Scaffolder task parameters và secrets

Scaffolder lưu trạng thái task để hiển thị tiến độ, logs, kết quả và hỗ trợ retry. Vì vậy, parameters, step events, outputs và workspace cần được xem là các bề mặt lưu dữ liệu.

### 6.1 Không nhập secret qua form

Không yêu cầu developer nhập API token, password hoặc private key vào template parameter thông thường. Form parameter có thể xuất hiện trong task metadata và bị truy cập qua task API theo permission policy.

Dùng `scaffolder.defaultEnvironment.secrets` để cung cấp secret cho backend actions:

```yaml
scaffolder:
  defaultEnvironment:
    secrets:
      GITHUB_TOKEN: ${GITHUB_TOKEN}
      DEPLOYMENT_TOKEN: ${DEPLOYMENT_TOKEN}
```

Template action tham chiếu secret trong lúc thực thi:

```yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      token: ${{ environment.secrets.GITHUB_TOKEN }}
```

Secret trong `environment.secrets` chỉ có trong backend action execution, không xuất hiện trong frontend form. Backstage tự động mask secret trong task logs. Đây là lớp bảo vệ quan trọng, nhưng action vẫn phải tránh đưa secret vào output, file sinh ra hoặc thông báo lỗi.

### 6.2 Chỉ output dữ liệu cần cho bước tiếp theo

Custom action có thể trả output cho template và người dùng. Chỉ trả metadata cần thiết, chẳng hạn:

```ts
ctx.output('repositoryUrl', safeRepositoryUrl);
ctx.output('repositoryId', repositoryId);
ctx.output('operationId', operationId);
```

Không trả các giá trị sau:

```ts
// Không làm:
ctx.output('token', accessToken);
ctx.output('clientSecret', clientSecret);
ctx.output('authorizationHeader', authorizationHeader);
```

Không dùng secret làm step output để truyền giữa các bước. Nếu bước sau cần cùng credential, hãy lấy credential từ secret context ở backend action hoặc dùng cơ chế credential delegation phù hợp. Task outputs và logs có thể được đọc lại sau khi task kết thúc.

### 6.3 Không ghi secret vào workspace

Một custom action không nên ghi token vào:

- .env hoặc file config được sinh ra.
- README.md, catalog-info.yaml hoặc mkdocs.yml.
- Git remote URL có embedded credentials.
- Build log hoặc generated shell script.
- Artifact được publish lên repository hoặc object storage.

Nếu provider bắt buộc nhận credential qua file, tạo file tạm với quyền filesystem chặt chẽ, không đưa vào Git/artifact, xóa sau khi dùng và bảo đảm workspace cleanup. Tránh serialize workspace có chứa secret.

### 6.4 Kiểm soát task output và logs bằng permissions

Backstage Scaffolder tích hợp Permission Framework cho các quyền riêng:

| Permission | Phạm vi |
|---|---|
| `taskCreatePermission` | Tạo task |
| `taskReadPermission` | Đọc task details và associated events/logs |
| `taskCancelPermission` | Hủy task |
| `templateParameterReadPermission` | Đọc template parameters |
| `templateStepReadPermission` | Đọc step details |
| `actionExecutePermission` | Thực thi action |

Không nên mặc định mọi người dùng đều được xem mọi task. Một policy phổ biến là người tạo task chỉ đọc task của họ; Platform/Security operators có quyền đọc rộng hơn theo trách nhiệm vận hành. Quyền đọc và quyền hủy cần được quyết định riêng.

Các permission API của Scaffolder trong tài liệu hiện hành được import từ package subpath `/alpha`. Kiểm tra trạng thái API và tên export của đúng phiên bản package đang cài trước khi dùng trong policy production.

Ví dụ policy task owner-only:

```ts
import {
  taskReadPermission,
} from '@backstage/plugin-scaffolder-common/alpha';

import {
  createScaffolderTaskConditionalDecision,
  scaffolderTaskConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';

if (isPermission(request.permission, taskReadPermission)) {
  return createScaffolderTaskConditionalDecision(
    request.permission,
    scaffolderTaskConditions.isTaskOwner({
      createdBy: user?.info.userEntityRef
        ? [user.info.userEntityRef]
        : [],
    }),
  );
}
```

Đây là nhánh minh họa trong PermissionPolicy.handle; policy đầy đủ phải xử lý các permission khác và deny-by-default. Có thể cấp thêm quyền đọc mọi task cho một nhóm vận hành được kiểm soát.

### 6.5 Giới hạn quyền đọc parameters và steps nhạy cảm

Template hỗ trợ gắn permission tags cho parameter hoặc step bằng `backstage:permissions`. Policy có thể dùng `templateParameterReadPermission` và `templateStepReadPermission` để ẩn thông tin được đánh dấu, ví dụ tag `secret`.

```yaml
parameters:
  - title: Internal deployment details
    properties:
      changeTicket:
        type: string
    backstage:permissions:
      tags:
        - internal

steps:
  - id: deployProduction
    name: Deploy to production
    action: acme:deployment:trigger
    backstage:permissions:
      tags:
        - production
```

Tag chỉ có tác dụng khi permission policy thực sự kiểm tra nó. Đừng gắn tag rồi cho rằng framework tự động cấm mọi người xem. Quan trọng hơn, không đặt secret vào parameter/step input chỉ để trông chờ policy ẩn nó.

### 6.6 Kiểm soát template và custom actions

Template là executable workflow chạy trên backend host. Hãy:

- Chỉ cho trusted maintainers tạo hoặc sửa Template entities.
- Giới hạn Catalog rules cho phép ingest Template từ nguồn SCM tin cậy.
- Review mọi action có quyền ghi/xóa/tạo tài nguyên.
- Audit custom actions và dependency của chúng.
- Ưu tiên user credentials cho SCM mutation nếu phù hợp.
- Bật `scaffolder.requireScmUserCredentials` khi muốn các built-in SCM mutation actions được hỗ trợ từ chối chạy nếu thiếu token do user cung cấp.
- Tách quyền tạo task, thực thi action và đọc task history.

Không cho template input tự chọn endpoint tùy ý rồi truyền service credential rộng vào đó. Điều này có thể biến Scaffolder thành proxy có quyền cao.

Backstage không sandbox plugin backend như một ranh giới bảo mật độc lập; plugin được cài đặt có quyền truy cập cấu hình và tài nguyên mà tiến trình backend có thể dùng. Scaffolder actions cũng chạy trong môi trường backend. Hãy review nguồn package, dependency, action implementation và quyền filesystem/network giống như code vận hành production.

## 7. Task recovery, retention và audit

### 7.1 Secret tồn tại trong task lifetime

Khi bật task recovery, Scaffolder có thể giữ secrets cho đến khi task đạt trạng thái kết thúc (`completed` hoặc `failed`) để tiếp tục các bước sau restart. Điều này giúp task phục hồi, nhưng đồng nghĩa task storage và quyền truy cập cần được bảo vệ tương ứng.

Không bật workspace serialization nếu chưa đánh giá nội dung workspace. Nếu bật, chọn storage provider phù hợp, hạn chế quyền đọc và bảo đảm workspace không chứa secret lâu hơn cần thiết.

### 7.2 Thiết lập retention

Xác định retention cho:

- Task records và parameters.
- Task events/log streams.
- Workspace snapshots.
- Audit events.
- Backend logs.
- CI build logs và artifacts.

Retention cần đáp ứng yêu cầu vận hành và điều tra, đồng thời không giữ dữ liệu nhạy cảm lâu hơn cần thiết. Xóa task không đồng nghĩa log aggregation, backup hoặc CI artifacts cũng tự xóa.

### 7.3 Audit thay vì log secret

Scaffolder phát audit events cho các hoạt động như tạo task, xem task, hủy, retry, stream task logs, lấy event snapshot, dry-run và execute task thật.

Audit record nên chứa:

- Actor/user entity ref.
- Task ID.
- Template entity ref và version/revision nếu có.
- Action ID hoặc step ID.
- Operation type.
- Timestamp và kết quả.
- Correlation ID.

Không đưa secret, token, raw parameter payload hoặc nội dung file nhạy cảm vào audit metadata. Audit giúp truy vết ai đã làm gì; nó không phải nơi lưu toàn bộ nội dung task.

## 8. Bảo vệ dữ liệu trong tài liệu TechDocs đã xuất bản

TechDocs biến Markdown trong repository thành site tài liệu tĩnh. Tài liệu được publish có thể được nhiều người đọc hơn nhóm có quyền vào source repository, vì vậy phải kiểm tra audience trước khi xuất bản.

### 8.1 Mặc định TechDocs hiển thị cho mọi Backstage user

Theo threat model của Backstage, mọi TechDocs site mặc định hiển thị cho tất cả người dùng Backstage. Có thể hạn chế quyền xem thông qua Catalog view permissions.

Do đó, không được giả định rằng:

- Người không đọc được repository sẽ không đọc được TechDocs.
- Trang chỉ có link trong entity page thì tự động riêng tư.
- Đăng nhập Backstage đồng nghĩa user chỉ xem được docs của team họ.
- HTML sanitization sẽ xóa thông tin nhạy cảm.

Nếu tài liệu có nội dung Restricted, phải cấu hình permission cho entity/site, kiểm tra cả TechDocs Reader và storage path, rồi thử bằng user thuộc và không thuộc nhóm được phép.

### 8.2 Nội dung không được publish

Không đưa các loại dữ liệu sau vào tài liệu:

- API key, password, OAuth token, private key hoặc session cookie.
- Connection string có username/password.
- Secret được copy từ terminal, CI log hoặc cloud console.
- Personal data không cần thiết.
- Hostname, IP, account ID hoặc network topology nhạy cảm.
- Internal endpoint có thể dùng để truy cập hệ thống ngoài phạm vi.
- Incident details, exploit steps hoặc emergency access procedure không dành cho audience đó.
- Screenshot chứa browser token, terminal environment, cloud account hoặc thông tin khách hàng.

Ví dụ một trang hướng dẫn nên dùng placeholder:

```bash
export DEPLOYMENT_TOKEN="<token-from-secret-manager>"
deployctl status --environment staging
```

Không đưa token thật vào ví dụ, kể cả token đã hết hạn nhưng có thể tái sử dụng ở môi trường khác.

### 8.3 Phân lớp tài liệu

| Nhóm docs | Nội dung | Audience | Nơi lưu |
|---|---|---|---|
| Public | Hướng dẫn sử dụng sản phẩm công khai | Người dùng công khai | Public docs site |
| Internal | Onboarding, service overview, runbook thông thường | Nhân viên | Private repository và TechDocs có auth |
| Restricted | Incident response, security architecture, production access procedure | Nhóm được chỉ định | Storage/repository riêng, Catalog view permissions và ACL |

Không dùng một TechDocs site public cho tất cả ba nhóm. Nếu không thể đảm bảo policy theo từng trang, hãy tách thành các entity/site hoặc hệ thống docs riêng theo audience.

### 8.4 Kiểm soát pipeline build và publish

Luồng production được khuyến nghị:

1. Repository chứa docs/, mkdocs.yml và catalog-info.yaml.
2. Pull request chạy lint, link check và secret scanning.
3. Reviewer là service owner hoặc documentation owner duyệt thay đổi.
4. CI build TechDocs bằng phiên bản dependency đã pin.
5. CI publish artifact lên object storage.
6. techdocs-backend đọc artifact để phục vụ TechDocs Reader.

TechDocs khuyến nghị build tài liệu trong CI/CD và dùng cloud storage cho môi trường production. Phân quyền credential như sau:

| Thành phần | Quyền cần có |
|---|---|
| CI publisher | Write vào đúng bucket/prefix docs |
| techdocs-backend | Read artifact |
| Developer | Đọc qua Backstage theo Catalog permissions |
| Storage administrator | Quản trị bucket, policy, retention và audit |

Không cấp Write token cho techdocs-backend nếu nó chỉ cần phục vụ tài liệu. Không để bucket public chỉ để TechDocs Reader tải được file. Hãy cấu hình backend là đường truy cập được kiểm soát và hạn chế quyền storage trực tiếp.

### 8.5 HTML sanitization không thay thế content review

TechDocs Reader loại bỏ JavaScript và áp dụng sanitization cho HTML trước khi hiển thị. Đây là lớp giảm rủi ro nội dung web độc hại.

Sanitization không phải DLP và không biết một chuỗi là secret hay dữ liệu nội bộ. Một API key vẫn có thể hiển thị dưới dạng text sau sanitization. Vì vậy, cần scan source Markdown, file cấu hình MkDocs, ảnh, SVG, file tải xuống và artifact sau build.

## 9. Kiểm duyệt nội dung trước khi publish

Một pipeline có thể thêm các bước sau:

```mermaid
flowchart TD
  PR["Pull request"] --> LINT["Markdown / MkDocs lint"]
  LINT --> SECRET["Secret scanning"]
  SECRET --> DLP["PII / sensitive data checks"]
  DLP --> REVIEW["Owner and security review"]
  REVIEW --> BUILD["Build TechDocs"]
  BUILD --> SCAN["Scan generated artifact"]
  SCAN --> APPROVE["Publish approval"]
  APPROVE --> STORE["Private object storage"]
  STORE --> BACKSTAGE["TechDocs backend"]
```

### 9.1 Kiểm tra source

- Secret scanning cho token, private key, password pattern và connection strings.
- DLP hoặc regex nội bộ cho email, customer identifiers, account IDs.
- Tìm các hostname/IP không được phép công bố.
- Kiểm tra ảnh và screenshot bằng OCR hoặc review thủ công.
- Kiểm tra link ngoài, redirect và tài liệu được embed.
- Kiểm tra mkdocs.yml và plugin extensions có thể đọc file ngoài docs directory.

### 9.2 Kiểm tra artifact sau build

Không chỉ scan Markdown. Build process có thể copy file từ repository, plugin MkDocs có thể tạo nội dung mới và static site có thể chứa file tải xuống.

Hãy kiểm tra:

- HTML và JSON sinh ra.
- Ảnh, SVG, CSS và file tải xuống.
- Search index.
- Metadata và navigation.
- Source maps hoặc file debug nếu có.
- Artifact manifest và đường dẫn file ngoài dự kiến.

Chỉ publish khi source và artifact đều đạt policy.

### 9.3 Duyệt nội dung và nguồn

Docs thay đổi theo PR cần có owner rõ ràng. Với nội dung security hoặc production operations, yêu cầu reviewer thuộc team chịu trách nhiệm. Pin MkDocs plugins và dependencies; không chạy plugin không rõ nguồn trên repository chứa nội dung nhạy cảm.

## 10. Kiểm soát quyền truy cập vào TechDocs storage

### 10.1 Local builder

Nếu techdocs.builder dùng local, TechDocs backend tự build và lưu generated files trên filesystem. Operator phải bảo vệ filesystem permissions, volume và backup. Trên nhiều replica, local filesystem có thể tạo bản sao hoặc mất dữ liệu khi pod restart.

### 10.2 External builder

Nếu techdocs.builder dùng external, CI/CD tạo tài liệu và publish lên storage. TechDocs backend chỉ đọc nội dung đã build.

Đối với object storage:

- Bucket/private container không public.
- CI có quyền Write đúng prefix cần publish.
- Backend chỉ có quyền Read.
- Tách bucket hoặc prefix theo audience/tenant khi cần.
- Bật encryption at rest và TLS in transit.
- Bật audit access logs.
- Có lifecycle/retention policy và quy trình xóa artifact cũ.
- Không chia sẻ storage credentials cho frontend.

### 10.3 Kiểm tra quyền bằng nhiều danh tính

Thử ít nhất ba trường hợp:

- User được cấp Catalog view permission.
- User đăng nhập nhưng không có quyền xem entity.
- Request không có Backstage credentials.

Kiểm tra cả truy cập qua TechDocs Reader và truy cập trực tiếp storage. Nếu user không được phép vẫn có thể lấy artifact từ bucket URL, policy của portal chưa đủ bảo vệ tài liệu.

## 11. Incident response khi dữ liệu bị lộ

Khi phát hiện secret trong log, task output hoặc TechDocs, ưu tiên thu hồi quyền sử dụng secret trước khi dọn bản sao.

Quy trình:

1. Xác định loại dữ liệu, phạm vi và thời điểm bị lộ.
2. Revoke/rotate token, key hoặc credential bị ảnh hưởng.
3. Tạm dừng task/pipeline có thể tiếp tục phát tán dữ liệu.
4. Hạn chế quyền truy cập vào log, task record, repository hoặc docs site liên quan.
5. Xác định các bản sao: log platform, task database, workspace, Git history, CI artifacts, object storage và backup.
6. Xóa hoặc thay thế nội dung theo quy trình retention và incident response.
7. Kiểm tra access logs để xác định ai đã đọc hoặc tải dữ liệu.
8. Tạo secret scanning rule/test để ngăn lỗi lặp lại.
9. Ghi incident report không chứa chính secret đã lộ.

Nếu secret đã commit vào Git, việc tạo commit xóa file không xóa secret khỏi lịch sử. Phải rotate secret và xử lý Git history theo quy trình của tổ chức.

## 12. Checklist kiểm thử

### 12.1 Backend logs

- [ ] Request log không chứa Authorization header, cookie hoặc raw body.
- [ ] Provider errors không chứa token hoặc raw response.
- [ ] Redaction được kiểm tra với secret sentinel trong môi trường test.
- [ ] Runtime secrets không được log dù logger không nhận diện chúng là config secrets.
- [ ] Log fields được giới hạn và không cho phép CR/LF injection.
- [ ] Log access và retention được cấu hình.

### 12.2 Scaffolder tasks

- [ ] Secret chỉ đi vào backend qua environment.secrets.
- [ ] Secret không xuất hiện trong frontend form hoặc task parameters.
- [ ] Action không ghi secret vào step output.
- [ ] Task event/log không in credential.
- [ ] Task read/cancel permissions được kiểm tra riêng.
- [ ] Người dùng chỉ đọc task của họ, trừ nhóm operator được cấp quyền.
- [ ] Template và custom action được review.
- [ ] Workspace recovery/serialization không lưu file secret.
- [ ] Task output chỉ chứa URL/ID đã phân loại là an toàn.

### 12.3 TechDocs

- [ ] Source Markdown, config và assets đã secret-scan.
- [ ] Artifact sau build đã được scan.
- [ ] Có owner review trước publish.
- [ ] TechDocs entity có audience và Catalog view permissions đúng.
- [ ] Bucket/storage không public.
- [ ] CI có Write; TechDocs backend chỉ có Read.
- [ ] Người không có quyền không đọc được qua Reader hoặc storage URL.
- [ ] Retention và xóa docs cũ đã được kiểm thử.

## 13. Bài thực hành: xuất bản TechDocs an toàn từ Scaffolder

### Bối cảnh

Một developer dùng Software Template để tạo service payments-api. Template tạo repository, cấu hình deployment và tài liệu TechDocs. Action cần GITHUB_TOKEN để publish repository và DEPLOYMENT_TOKEN để đăng ký service với hệ thống deployment. Docs sẽ được hiển thị trong DEVOPS_BACKSTAGE cho nhân viên nội bộ.

### Phần A — Phân loại dữ liệu

1. entityRef, operationId và repository URL được phân loại theo policy nội bộ.
2. GITHUB_TOKEN và DEPLOYMENT_TOKEN được xếp loại Secret.
3. Deployment hostnames và production account identifiers được đánh giá là Sensitive hoặc Restricted.
4. Chọn audience của TechDocs trước khi viết nội dung.

### Phần B — Cấu hình secret

1. Đưa secret vào secret manager.
2. Inject chúng vào backend runtime environment.
3. Tham chiếu qua scaffolder.defaultEnvironment.secrets.
4. Không thêm token vào template parameter hoặc frontend form.

Ví dụ:

```yaml
scaffolder:
  defaultEnvironment:
    secrets:
      GITHUB_TOKEN: ${GITHUB_TOKEN}
      DEPLOYMENT_TOKEN: ${DEPLOYMENT_TOKEN}
```

### Phần C — Thiết kế action output

1. Custom action dùng secret chỉ trong backend.
2. Action trả repositoryUrl, entityRef và operationId.
3. Không trả token hoặc raw provider response.
4. Log actor, action ID, correlation ID và kết quả đã chuẩn hóa.
5. Kiểm thử secret sentinel không xuất hiện trong logs, events hoặc outputs.

### Phần D — Giới hạn task access

1. Chỉ nhóm Platform maintainers được tạo hoặc sửa Template.
2. Người tạo task chỉ đọc task của họ.
3. Nhóm vận hành có quyền đọc task rộng hơn theo vai trò.
4. Tách task read và task cancel permission.
5. Chỉ action cần thiết mới được phép thực thi.

### Phần E — Build và publish TechDocs

1. PR chứa docs/, mkdocs.yml và catalog-info.yaml.
2. CI chạy Markdown lint, secret scanning và DLP.
3. Service owner review nội dung.
4. CI build TechDocs và scan artifact.
5. CI publish vào private storage bằng Write credential.
6. techdocs-backend đọc bằng Read-only credential.
7. Catalog view permissions giới hạn người đọc entity docs.

### Phần F — Kiểm thử và diễn tập

1. Dùng user được phép đọc docs.
2. Dùng user không có quyền đọc docs.
3. Thử URL trực tiếp của storage.
4. Thử task details bằng task owner và non-owner.
5. Cố tình tạo test secret giả trong log để xác nhận scanner/redaction.
6. Tạo fixture docs có token giả để xác nhận pipeline chặn publish.
7. Thực hiện diễn tập revoke credential và xóa artifact đã publish.

### Tiêu chí hoàn thành

- Có data classification và owner cho từng loại dữ liệu.
- Backend logs không lưu raw credentials hoặc request payload.
- Hiểu redaction của root logger và giới hạn runtime.
- Scaffolder secrets chỉ được cấp cho backend actions.
- Task outputs không chứa secret.
- Task logs và task details có permission phù hợp.
- Template/action được review và chạy với quyền tối thiểu.
- TechDocs source và artifact được scan.
- TechDocs view permissions và storage ACL hoạt động.
- CI publisher chỉ có Write, TechDocs backend chỉ có Read.
- Có retention, audit và incident response procedure.

### Câu hỏi tự kiểm tra

1. Vì sao secret có thể bị lộ dù không xuất hiện trong frontend?
2. Root logger redaction bảo vệ những loại giá trị nào và giới hạn ra sao?
3. Vì sao không nên log toàn bộ request hoặc upstream error?
4. environment.secrets khác template parameters ở điểm nào?
5. Vì sao không đưa secret vào ctx.output?
6. Task read permission ảnh hưởng tới những dữ liệu nào?
7. Vì sao task owner policy và task cancel permission cần tách biệt?
8. Task recovery có thể giữ secret trong bao lâu?
9. Vì sao TechDocs mặc định không phù hợp để lưu mọi tài liệu Restricted?
10. HTML sanitization có phát hiện API key trong Markdown không?
11. Vì sao CI cần Write nhưng TechDocs backend chỉ cần Read?
12. Khi secret bị publish vào Git hoặc task log, hành động đầu tiên là gì?

## 14. Tài liệu tham khảo

- [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/)
- [Backstage — Root Logger Service](https://backstage.io/docs/backend-system/core-services/root-logger/)
- [Backstage — Writing Backstage Configuration Files](https://backstage.io/docs/conf/writing/)
- [Backstage — Software Template Configuration and Secrets](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
- [Backstage — Scaffolder Audit Events](https://backstage.io/docs/features/software-templates/audit-events/)
- [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage — TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage — Creating and Publishing TechDocs](https://backstage.io/docs/features/techdocs/creating-and-publishing/)

> **Lưu ý phiên bản:** Threat Model, Scaffolder permissions, task recovery và TechDocs architecture có thể thay đổi theo release. Đối chiếu tài liệu và package version đang triển khai. Secret masking, logger redaction và HTML sanitization là các lớp giảm rủi ro; chúng không thay thế việc giảm dữ liệu, phân quyền task/storage và kiểm duyệt nội dung trước publish. Bài này tập trung vào bảo vệ dữ liệu trong log, task output và tài liệu đã xuất bản; chưa thực hiện vòng Content QA chuyên môn.

