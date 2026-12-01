# Tránh lưu bí mật trong template, Git, artifact và lịch sử công việc

## 1. Một bí mật có thể bị nhân bản qua toàn bộ golden path

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, **Internal Developer Platform (IDP)** được phát triển như một **sản phẩm nội bộ**: developer dùng **service catalog, software template, self-service API** và những lộ trình chuẩn (*golden paths*) để tạo dịch vụ, cấp tài nguyên, triển khai và vận hành. Việc này chỉ có giá trị bền vững nếu nền tảng giúp họ hoàn tất công việc **mà không phải sao chép password, token hoặc private key** qua các hệ thống trung gian.

Hãy xét một tình huống thường gặp: một developer tạo **orders-api** từ template, cấp PostgreSQL staging rồi triển khai. Nếu wizard yêu cầu mật khẩu database và dùng mật khẩu ấy để render file cấu hình, giá trị đó có thể tiếp tục xuất hiện trong:

- Nội dung repository và **lịch sử commit**, dù file đã được xóa ở commit mới.
- Pull request, bản diff, comment của review bot, fork hoặc bản sao repository.
- Docker build context, image layer, build cache, build log hoặc artifact chứa mã nguồn.
- CI/CD environment, command arguments, script output, log, cache, artifact và lịch sử job.
- Bản ghi self-service request, workflow state, retry payload, event bus, webhook hoặc audit trail.
- Search index của catalog, telemetry, trace, crash dump và ticket hỗ trợ.

Đây là một **vấn đề lan truyền dữ liệu**, không chỉ là lựa chọn một secret manager. Khi plaintext đã đi qua một thành phần có lưu trữ, tìm kiếm, sao lưu hoặc quyền truy cập rộng, **xóa nó khỏi màn hình hiện tại chưa làm nó biến mất khỏi lịch sử**.

> **Nguyên tắc trọng tâm:** không đưa secret value vào các điểm mà chỉ cần **ý định sử dụng, secret reference, trạng thái, quyền và kết quả kiểm chứng**. Hãy bảo vệ dữ liệu **trước khi nó đi vào** template, Git, builder, artifact và workflow history; scanning và masking chỉ là lớp phòng vệ bổ sung.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện các dạng credential và những đường lan truyền ít được chú ý.
2. Thiết kế software template và self-service API không thu thập, serialize hoặc render secret value.
3. Giải thích tại sao xóa một file hoặc tạo thêm gitignore **không xóa lịch sử Git**.
4. Phòng tránh đưa bí mật vào container image, artifact, build cache và metadata của chuỗi cung ứng phần mềm.
5. Thiết kế CI/CD, workflow engine, logs và task history chỉ giữ metadata an toàn.
6. Chọn cách cung cấp credential lúc runtime bằng secret reference và workload identity.
7. Thiết lập secret scanning, positive/negative tests và guardrail cho golden path.
8. Thực hiện phản ứng có trách nhiệm khi credential đã lộ, kể cả trong commit lịch sử hoặc artifact bất biến.

## 2. Phân loại dữ liệu trước khi thiết kế template và pipeline

Không phải trường nào tên “config” cũng vô hại. Cũng không phải mọi chuỗi mã hóa Base64 đều được bảo vệ. Cần phân loại **theo khả năng bị lợi dụng khi lộ**, không chỉ theo tên trường hoặc định dạng file.

| Loại dữ liệu | Ví dụ | Có thể đưa vào template/Git/artifact/job history? |
| --- | --- | --- |
| **Secret value** | Password, bearer token, API key, refresh token, webhook signing secret | **Không**, trừ boundary bí mật được thiết kế riêng; không phải metadata của golden path |
| **Private key** | TLS/mTLS private key, SSH private key, khóa ký JWT/artifact | **Không** trong repo/image/log; ưu tiên keystore/KMS/HSM hoặc runtime secret delivery |
| **Credential-bearing URL** | Database URL có user/password, signed URL, token trong query | **Không**, dù được đặt trong field endpoint |
| **Session/cookie/header nhạy cảm** | Authorization header, session cookie, cloud credentials | **Không** trong log, trace, artifact và lịch sử tác vụ |
| **Secret reference logic** | orders-db-writer-staging | Có thể có trong manifest/metadata **nếu** không có quyền tự thân và được phân quyền |
| **Thông tin vận hành** | Service ID, owner, purpose, environment, binding status | Theo quyền xem catalog và classification |
| **Certificate công khai** | Public X.509 certificate, public key | Có thể phân phối đúng mục đích; SAN/hostname vẫn có thể là metadata nhạy cảm |
| **Ciphertext được quản lý** | Manifest bí mật được mã hóa bằng workflow GitOps đã duyệt | Chỉ khi có kiểm soát khóa, decryption, policy, vòng đời và quyền |
| **Build/config không nhạy cảm** | Port, feature flag không nhạy cảm, resource profile | Có thể lưu theo chuẩn thông thường |

### 2.1. Những hình thức dễ bị nhận nhầm

Một credential vẫn là credential nếu nó nằm trong:

- JSON/YAML/TOML, file **.env**, file cấu hình XML hoặc Helm values.
- URL, command line flag, Docker ARG, build label hoặc CI variable.
- Nội dung được encode Base64, URL-encoded hoặc nén rồi xuất artifact.
- Một private key bị chia thành nhiều dòng, file PFX/PKCS#12 hoặc keystore có password.
- File notebook, output cell, log test, screenshot hoặc comment của pull request.
- Một object trong state/history của workflow engine.

**Base64 không phải encryption.** Đổi tên biến thành TOKEN_MASKED hoặc thêm dấu sao trước khi lưu không ngăn truy cập giá trị gốc nếu backend, artifact hay event vẫn giữ nó.

### 2.2. Reference cũng phải được đánh giá theo quyền

Reference nên là **định danh không mang quyền truy cập**: người biết reference vẫn phải được xác thực và ủy quyền riêng tại secret manager/runtime. Tuy vậy, tên reference có thể tiết lộ tenant, endpoint hoặc tài khoản đặc quyền. Với dữ liệu nhạy cảm, catalog/UI chỉ hiển thị alias tổng quát hoặc metadata trạng thái cho đúng owner.

Một **signed URL chứa quyền** hoặc token được nhúng trong “reference” **không phải reference an toàn**. Nó là bearer credential và phải được bảo vệ như secret value.

## 3. Dựng bản đồ truyền dữ liệu từ yêu cầu tạo service đến runtime

Trước khi triển khai một template, hãy hỏi **giá trị sẽ xuất hiện ở bước nào, ai đọc được và nó còn tồn tại sau khi job kết thúc hay không**.

~~~mermaid
flowchart TD
    A[Developer chọn template và workload] --> B[IDP portal / self-service API]
    B --> C[Template engine và workflow orchestrator]
    C --> D[Repository / Pull Request / Git history]
    D --> E[CI runner và build context]
    E --> F[Artifact / Container registry / Build cache]
    F --> G[Deployment / Runtime]
    B --> H[Job state / retry / task history]
    C --> H
    E --> I[Logs / traces / test report]
    G --> I
    H --> J[Catalog / audit / support views]
    I --> J
    K[Secret manager / PKI] -->|Cấp giá trị theo identity và quyền| G
    B -.->|Chỉ intent, owner, scope, reference| K
~~~

**Đường đúng:** portal/API nhận **intent và logical reference**; control plane kiểm owner/policy; kho bí mật quản lý value; runtime có identity được phép lấy value đúng thời điểm. Git, image, logs và job history chỉ giữ **cấu hình tham chiếu hoặc metadata theo quyền**, không là nơi lưu credential gốc.

### 3.1. Các vùng tin cậy và retention

| Điểm lưu | Vì sao dễ tồn tại lâu? | Ai thường có thể đọc? | Quy tắc |
| --- | --- | --- | --- |
| Form input/client state | Browser/network tools, session replay, analytics | Người dùng, script/plugin theo quyền | Không thu plaintext nếu công việc không cần |
| Git commit/PR | Bất biến nội dung commit, fork/clone | Người có quyền repo và bản sao | Không render secret value vào source |
| Image/registry | Layer, cache, pull, replication, retention | Runner, node, developer có quyền image | Không đưa secret vào build stage/layer |
| CI logs/test report | Hệ thống lưu job, search và export | Developer, operator, đối tác theo quyền | Không echo value; redaction/scan bổ sung |
| Workflow state/history | Retry, queue, event replay, audit | Platform, worker, support system | Payload metadata-only, không lưu response raw có secret |
| Monitoring/support | Trace, exception, ticket, screenshot | SRE, support, on-call | Không ghi credentials vào labels/stack traces |
| Secret store/runtime | Cần phát giá trị đúng consumer | Workload identity, role đặc quyền | IAM, lifecycle, TTL, audit và kênh bảo vệ |

**Retention là một phần của threat model.** Một log hoặc artifact có quyền xem hạn chế hôm nay có thể được archive, nhân bản hoặc mở quyền rộng hơn về sau. Nếu bí mật không bao giờ đi vào đó, tổ chức sẽ giảm đáng kể công việc làm sạch lịch sử và thu hồi khi sự cố.

## 4. Software template chỉ nên nhận ý định, không nhận password

Một software template có thể sinh repository, pipeline, manifest, catalog entry và đường provision tài nguyên. Nếu template yêu cầu developer nhập password hoặc token để “điền file config”, nó làm **plaintext đi qua nhiều thành phần không cần biết**.

### 4.1. Đầu vào an toàn cho một template

~~~yaml
# Input/contract minh họa của golden path; không phải schema provider cụ thể.
template: http-api-with-database
template_version: "2.0"
service:
  id: orders-api
  owner_group: orders-team
  environment: staging
database:
  profile: standard-small
  access_purpose: read-write
secret_binding:
  logical_alias: orders-db-writer
  delivery_mode: workload-identity
deployment:
  target: staging
~~~

Template biết **service nào**, **muốn loại quyền nào**, **môi trường nào** và **cách tham chiếu**. Nó không cần DB_PASSWORD, cloud root token hoặc private key. IDP control plane và secret manager xử lý quyền, phát hành và binding riêng.

### 4.2. Đầu vào không nên cho phép

~~~yaml
# PHẢN VÍ DỤ: chỉ là placeholder vô hiệu, KHÔNG dùng cho production.
template: http-api-with-database
parameters:
  database_password: "DUMMY_DO_NOT_STORE_IN_TEMPLATE"
  partner_api_token: "DUMMY_DO_NOT_STORE_IN_TEMPLATE"
  tls_private_key: "DUMMY_DO_NOT_STORE_IN_TEMPLATE"
  database_url: "postgresql://user:FAKE_VALUE@db.example.invalid/app"
~~~

Một field tên **secret** vẫn có thể bị lưu trong **request history**, xuất log khi validation thất bại, gửi sang analytics hoặc dùng để tạo Pull Request. Giải pháp chính không phải đánh dấu field là password type hay giấu bằng dấu sao, mà là **bỏ secret value khỏi hợp đồng nhập liệu của hành trình chuẩn**.

### 4.3. Tách các bước khởi tạo

| Bước | Nền tảng tạo | Dữ liệu được giữ |
| --- | --- | --- |
| Nhận yêu cầu | Service ID, owner, workload/profile | Intent metadata |
| Kiểm policy | Quyết định quyền và quota | Decision code, rule version, không value |
| Tạo repo | Code và pipeline dùng reference | Service metadata và alias |
| Provision database | Tài nguyên và identity | Resource ID, owner, status |
| Tạo credential | Secret manager phát hành/lưu version | Binding metadata, không value trong catalog |
| Deploy | Runtime nhận cấu hình reference | Deployment state, image digest |
| Verify | Workload thử kết nối theo scope | Pass/fail, reason code an toàn |

Đội platform cần thiết kế **transaction boundary**: nếu tạo repo xong nhưng provision thất bại, workflow báo trạng thái dở dang, không ghi secret value để “dễ retry”; đồng thời có cách cleanup/reconcile theo tài nguyên đã tạo.

## 5. Kiểm soát template engine và mã sinh ra

Chuyển từ plaintext sang reference phải được bảo đảm ở **đầu vào, renderer và đầu ra**. Một thay đổi template nhỏ có thể vô tình thêm trường nhạy cảm vào repository của hàng trăm service.

### 5.1. Schema allowlist thay cho nhận mọi field tự do

Template nhận các trường **cần thiết và được duyệt**. Từ chối những trường không mong đợi như raw_password, private_key_pem, token, connection_string_with_credentials, provider_response hoặc arbitrary environment map nếu chưa có kiểm soát.

Một object **extra_params: {...}** tưởng tiện lợi dễ biến thành đường đưa secret vào workflow state. Với trường hợp thật sự phải nhận cấu hình nâng cao, cần schema riêng, loại giá trị, kiểm soát quyền và không log raw payload.

### 5.2. Các file mẫu an toàn

~~~yaml
# application-config.example.yml: file mẫu có thể commit.
service_id: orders-api
environment: staging
database:
  host_ref: orders-db-endpoint
  credential_binding: orders-db-writer
  connection_pool_size: 10
security:
  use_workload_identity: true
~~~

Không để dòng như password: REPLACE_ME_AND_COMMIT trở thành bước cài đặt thường ngày. Nếu ứng dụng cần cấu hình local, cung cấp **tài liệu để nhận credential thử nghiệm ngắn hạn** và đường lưu được kiểm soát, không yêu cầu developer ghi bí mật vào template đã sinh.

### 5.3. Validation ở cả renderer lẫn repository output

Một golden path đáng tin nên:

1. Kiểm input schema và ownership trước render.
2. Render vào vùng tạm có quyền hạn chế.
3. Kiểm các file sinh ra với secret scanner và rule cấm credential literal.
4. Kiểm template-generated manifest chỉ dùng reference, không làm lộ provider response.
5. Chỉ tạo commit/PR khi output qua guardrail; xử lý vùng tạm và log theo retention.
6. Trả status, failure reason và đường sửa, không gửi bản sao file nhạy cảm vào history.

**Secret scanning có false positive và false negative.** Nó hỗ trợ phát hiện, không chứng minh mọi bí mật đã bị loại khỏi thiết kế. **Không cho workflow fail open** bằng cách tự tắt scanner hoặc tự chấp nhận mọi cảnh báo để tăng tỷ lệ tạo service.

### 5.4. Tránh metadata vô tình mang credential

Không đưa plaintext vào:

- Tên repository, branch, tag, commit message hoặc PR title.
- Template output path và filename.
- File catalog YAML annotations.
- README có hướng dẫn sử dụng production token thật.
- Sample curl URL chứa bearer credential.
- CI workflow inputs hoặc command arguments được lưu.

Những nơi này thường được **index và hiển thị rộng hơn** secret store, nên cả secret ngắn hạn cũng không an toàn để lưu.

## 6. Git: bí mật trong commit không biến mất khi xóa file

Git là kho nội dung và **lịch sử phiên bản**. Khi một credential được commit, object chứa nội dung có thể tiếp tục được tham chiếu bởi commit, branch, tag, pull request, fork, mirror và clone. Xóa dòng chứa token ở commit tiếp theo chỉ thay **trạng thái hiện tại**, không chắc xóa những bản sao trước đó.

### 6.1. Những vị trí phải xét

| Vị trí | Điều có thể xảy ra | Lưu ý bảo vệ |
| --- | --- | --- |
| Working tree | File .env hoặc key bị tạo tại workspace | Không tạo từ template; file ignore và quyền local chỉ là dự phòng |
| Git index/staging | File nhạy cảm đã add nhưng chưa commit | Secret scan trước commit/push; không tin tên file |
| Commit history | Giá trị nằm trong object lịch sử | Rotate/revoke nếu lộ; xử lý lịch sử sau |
| Branch/tag | Commit bị giữ bởi tham chiếu khác | Không chỉ sửa default branch |
| Pull request/diff | Reviewer, bot và hệ thống thông báo nhận nội dung | PR check, hạn chế raw diff và xử lý sự cố |
| Fork/clone/mirror | Bản sao nằm ngoài repository gốc | Việc rewrite origin không làm sạch mọi bản sao |
| Git hosting search | Index có thể giữ nội dung cũ | Kiểm tra khả năng purge theo quy trình provider |
| Backup/cache/archive | Có bản sao lưu độc lập | Retention, quyền xem và phối hợp phản ứng sự cố |

### 6.2. gitignore chỉ chặn một phần đường đi

Một file .gitignore có thể giúp tránh vô ý thêm các file cụ thể chưa được theo dõi. Nhưng nó **không**:

- Xóa secret trong file đã được Git track.
- Ngăn người dùng commit token vào file YAML/JSON thông thường.
- Xóa lịch sử commit trước đó.
- Kiểm nội dung trong PR comments, build artifacts hoặc CI logs.
- Thay thế secret scanning và review quyền truy cập.

Vì vậy, **giải pháp gốc** là tạo repo không chứa credential, runtime nhận secret từ kho riêng và CI kiểm các thay đổi trước khi chúng lan rộng.

### 6.3. Local development không nên copy production secret

Một golden path có thể cung cấp:

- File **.env.example** chỉ chứa tên biến và placeholder vô hiệu.
- Hướng dẫn chạy với local profile, test credential hoặc một sandbox được quản lý.
- Cách xin **credential có scope hẹp, TTL phù hợp** qua CLI/identity broker nếu cần.
- Cảnh báo không đưa secret vào git, notebook, terminal recording hoặc screenshot.
- Cơ chế làm mới và thu hồi credential local theo chính sách.

Không đặt tài khoản production vào README để “mọi người chạy thử được”. Nếu một developer cần chạy local với tài nguyên shared, cấp quyền theo identity và purpose, không dùng shared password cho cả đội.

### 6.4. PR và code review là điểm kiểm tra trước khi phát tán

Một repository được bảo vệ nên có:

1. Scanner trên nội dung thay đổi **trước hoặc khi push**, nếu hệ sinh thái cho phép.
2. Kiểm tra trên PR, bao gồm file mới, file bị xóa và lịch sử liên quan trong phạm vi cần thiết.
3. Yêu cầu review cho thay đổi template, CI workflows, secret references, IAM bindings.
4. Phân loại false positive với cơ chế ngoại lệ có owner và thời hạn, không tắt scanner toàn tổ chức.
5. Không đưa raw secret được phát hiện vào comment bot hoặc email thông báo.
6. Quy trình incident response nếu credential đã xuất hiện, kể cả PR chưa merge.

Một secret nằm trong **branch chưa merge** vẫn có thể đã được đẩy lên remote và tạo bản sao. Không đợi merge mới xem xét rotate/revoke.

## 7. GitOps: mã nguồn mô tả bí mật khác với lưu bí mật

GitOps thường lưu manifest mô tả **desired state**. Với credential, có nhiều cách đạt desired state mà không đưa plaintext vào Git. Cần phân biệt **reference**, **encrypted secret document** và **plaintext Secret**.

### 7.1. Ba kiểu biểu diễn

| Kiểu lưu | Có thể phù hợp? | Điểm phải kiểm tra |
| --- | --- | --- |
| **Reference-only** | Thường là lựa chọn mặc định tốt | Secret manager/runtime xử lý identity, binding và refresh |
| **Encrypted secret manifest** | Có thể phù hợp trong mô hình GitOps được phê duyệt | Ai có decrypt key, tool decrypt ở đâu, ciphertext lifecycle, rotation |
| **Plaintext hoặc Base64 của credential** | Không phù hợp để commit | Base64 không bảo vệ giá trị, Git giữ lịch sử |

Ví dụ manifest chỉ tham chiếu tới Secret đã được provision:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      containers:
        - name: app
          image: registry.example.invalid/orders-api:illustrative
          env:
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-credentials
                  key: password
~~~

Manifest không chứa password. Tuy nhiên **Kubernetes Secret** vẫn chứa giá trị ở Kubernetes API/etcd hoặc đường storage được thiết lập; cần RBAC, kiểm soát backup, encryption at rest theo yêu cầu, node isolation và rotation. Nếu app nhận password qua biến môi trường, thường cần restart/rollout để nhận bản mới.

### 7.2. Encrypted secrets không có nghĩa bỏ qua kiểm soát

Với những cơ chế mã hóa manifest được phê duyệt (ví dụ workflow dùng SOPS hoặc cơ chế tương đương), tổ chức vẫn phải quản lý:

- Quyền **encrypt** và **decrypt** tách nhau nếu cần.
- Khóa giải mã ở đâu, ai có quyền, có gắn với workload/CI identity không.
- CI/render task có tạo **plaintext file tạm, log, diff, artifact hoặc cache** không.
- Người có quyền sửa manifest có thể lợi dụng controller đặc quyền giải mã bí mật ngoài scope không.
- Cách rotate key/credential và xử lý ciphertext lịch sử.
- Quyền đối với backups, forks, remote mirrors và môi trường test.

Ciphertext vẫn có giá trị với kẻ tấn công nếu **khóa giải mã bị lộ** hoặc bộ điều khiển được dùng như một oracle có quyền mạnh. Đừng dùng kỹ thuật mã hóa trong Git làm lý do để bỏ nguyên tắc least privilege và kiểm tra đường output.

### 7.3. Bảo vệ đầu ra khi render/decrypt

Ngay cả khi đầu vào Git chỉ chứa ciphertext, giai đoạn decrypt/render có thể vô tình ghi ra:

- File tạm trong workspace không được dọn.
- Log debug và shell trace.
- Cache của build runner hoặc GitOps controller.
- Pull request preview có phần manifest đã giải mã.
- Sản phẩm build hoặc package chart được export.

Hãy giữ decrypt trong boundary được phép, hạn chế file permission, vô hiệu hóa in giá trị, tránh tạo artifact chứa bản rõ và xác định cách cleanup phù hợp. Không khẳng định xóa file tạm là bảo đảm đã xóa mọi dấu vết khỏi hệ thống lưu trữ hoặc snapshot.

## 8. Container image: một lần COPY sai có thể giữ bí mật trong layer

Image không chỉ là filesystem cuối cùng khi container chạy. Quy trình build tạo **layers, history, cache và metadata**. Một bí mật được COPY vào layer sớm rồi RUN rm trong layer sau **có thể vẫn khôi phục được từ layer trước**.

### 8.1. Phản ví dụ: bí mật ở build context

~~~dockerfile
# PHẢN VÍ DỤ: tuyệt đối không dùng cho production.
FROM alpine:3.20
COPY . /app
RUN rm -f /app/.env
CMD ["sh"]
~~~

Nếu .env chứa credential và đã vào build context, thao tác **RUN rm** ở layer sau không xóa dữ liệu khỏi layer trước trong các image build theo cách có lớp. Nếu file được pack vào artifact hoặc bị scan trong CI, nó còn có thể đi ra các đường khác.

### 8.2. Phản ví dụ: truyền secret qua ARG hoặc ENV

~~~dockerfile
# PHẢN VÍ DỤ: không truyền bí mật như build args hoặc ENV.
FROM alpine:3.20
ARG API_TOKEN
ENV PARTNER_TOKEN=$API_TOKEN
RUN echo "build step"
~~~

Build ARG và ENV **không phải đường cấp secret an toàn**: giá trị có thể xuất hiện trong image config, history, provenance, logs hoặc build metadata tùy engine và cách dùng. Không dựa vào việc biến đã “không còn được sử dụng” sau build để coi nó đã được làm sạch.

### 8.3. Nguyên tắc xây image

- **Không** thêm secret vào build context nếu không bắt buộc.
- Dùng .dockerignore phù hợp để giảm nguy cơ gửi file local vào builder, nhưng không coi nó thay thế kiểm nội dung/artifact.
- Không COPY mọi file một cách thiếu kiểm soát khi workspace có .env, key, provider credentials hoặc CI output.
- Không sử dụng Docker ARG/ENV như cách đưa password/token vào build.
- Không ghi secret trong RUN commands, stdout/stderr, package manager config hoặc cache.
- Chỉ đưa **file thực sự cần cho runtime** vào image cuối; không mang log, test dump hoặc config dev.
- Thử scan image cuối, metadata và build outputs; xem cả intermediate image/cache khi có khả năng.
- **Runtime secret delivery** nên là lựa chọn mặc định cho credentials phục vụ ứng dụng.

### 8.4. Khi build thật sự cần xác thực ra hệ thống ngoài

Một số bước build cần đọc package registry tư nhân hoặc tải dependency. Thay vì ARG/ENV, có thể dùng cơ chế **build-time secret mount** được công cụ hỗ trợ, với quyền và TTL hạn chế.

Ví dụ minh họa cú pháp BuildKit:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=registry_token,target=/run/secrets/registry_token \
    test -s /run/secrets/registry_token
~~~

Đây chỉ là **minh họa cách mount tạm**, không phải Dockerfile hoàn chỉnh để tải package. Cần cấu hình BuildKit, cách cung cấp secret qua nguồn đã được duyệt và quyền của builder. **Cơ chế secret mount giúp tránh đưa value vào Dockerfile/image layer theo đường thông thường, nhưng không ngăn build step độc hại tự đọc rồi in hoặc copy secret**. Vì vậy còn cần kiểm nguồn Dockerfile, dependencies, quyền CI runner, network egress và logs.

### 8.5. Đừng nhầm image không có secret với chuỗi build an toàn

Một image cuối không có plaintext vẫn có thể đi kèm:

- Build logs chứa token.
- Cache hoặc intermediate layers có file cấu hình nhạy cảm.
- Artifacts phụ như test report, source bundle, debug bundle.
- Metadata/provenance có chứa build args hoặc môi trường nhạy cảm.
- Runner workspace chưa được dọn sau job.

**Tiêu chí thành công** không chỉ là kiểm image final filesystem. Cần rà soát **toàn bộ build graph và những output được giữ lại**.

## 9. Artifact, registry, cache và thông tin chuỗi cung ứng phần mềm

Một artifact có thể là **JAR, wheel, ZIP, Helm chart, binary, source map, bundle frontend, test result, SBOM, build attestation hoặc OCI image**. Chúng thường được đẩy lên kho chia sẻ, giữ lâu và nhân bản qua vùng.

### 9.1. Vị trí dễ mang secret

| Artifact/output | Ví dụ rò rỉ | Kiểm soát |
| --- | --- | --- |
| Package/binary | Resource config có password, embedded key | Scan package contents; tránh đóng gói secret |
| Source map/frontend bundle | API key nhạy cảm hoặc server credential được đưa vào mã client | Không đưa secret server vào build frontend; kiểm output |
| Helm chart | values.yaml chứa password hoặc private key | Reference/encrypted flow được phê duyệt; scan chart package |
| Test reports | Stack trace, response headers, snapshot có token | Mask từ nguồn và scan report trước upload |
| OCI image | .env trong layer, ENV chứa token | Build context controls, layer/metadata scanning |
| Cache | Package config, registry auth, file tạm | Cache scope/retention và tránh lưu secret |
| SBOM/provenance | Build invocation, environment hoặc path chứa credential | Chỉ attestation metadata được duyệt; kiểm serializer |
| Debug bundle | Dump memory, logs, process env | Không tự xuất lên registry/support bucket |

### 9.2. Artifact signing khác với nhúng signing key

Một pipeline có thể cần ký artifact để xác nhận nguồn. Không vì thế mà private signing key phải được COPY vào image hoặc đưa vào artifact. Có thể dùng **signing service, KMS/HSM hoặc cơ chế workload identity/keyless signing được tổ chức chấp thuận**, với policy cho đúng repo/job/environment.

Ngay cả khi private key không export được, quyền **sign** vẫn nhạy cảm. Phải bảo vệ principal được gọi thao tác ký, artifact digest, môi trường phát hành và audit. Không cấp quyền ký production rộng cho mọi build không tin cậy.

### 9.3. Artifact retention và bất biến

Nếu một secret đã vào artifact:

1. Dừng việc phân phối phiên bản bị ảnh hưởng theo quy trình.
2. Ưu tiên **revoke/rotate** credential có nguy cơ lộ.
3. Xác định tất cả registry, cache, mirror và consumer có bản sao.
4. Build lại từ nguồn đã được sửa, kiểm image/layer/output.
5. Hạn chế hoặc xóa artifact cũ theo khả năng và retention/legal policy.
6. Xác minh workload đang dùng artifact mới và không tiếp tục dùng credential cũ.

Không giả định xóa một tag có nghĩa registry đã xóa mọi digest/layer; cần xét cách garbage collection, cache và replica hoạt động trên hệ thống thực.

## 10. CI/CD: không để bí mật đi vào log, output, cache hoặc lịch sử job

CI/CD thường là một hệ thống **vừa có quyền nhạy cảm vừa có khả năng lưu và phát tán output**. Runner có thể tạm thời nhận credentials để tải dependency, deploy hoặc ký artifact. Trong khi đó, console output, job artifacts, workflow parameters và logs có thể được giữ lâu hơn phiên làm việc.

### 10.1. Các đường lộ thường gặp

- In biến môi trường để debug, ví dụ dump toàn bộ environment của runner.
- Dùng shell debug/trace khiến command cùng arguments xuất hiện trong log.
- Đưa token vào URL của lệnh checkout, registry login hoặc HTTP request.
- Truyền secret qua command-line flag rồi để command/process listing ghi lại.
- Ghi credential vào **job outputs** hoặc step outputs để truyền sang job khác.
- Upload workspace, test fixtures, provider config hoặc file tạm thành artifact.
- Cache thư mục home, package manager config hoặc credentials helper.
- Chạy plugin/action không được tin cậy với quyền đọc secrets production.
- Dùng runner lâu dài, để file hoặc token còn lại cho job khác.
- Đính kèm log đầy đủ vào ticket hỗ trợ mà không kiểm dữ liệu.

### 10.2. Tránh in giá trị ngay từ nguồn

Một pipeline tốt không cần in password để chứng minh ứng dụng kết nối được. Nó có thể ghi:

~~~text
case_id=deploy-orders-staging-204
stage=verify_database_connectivity
service_id=orders-api
environment=staging
result=passed
binding_alias=orders-db-writer
credential_value_logged=false
~~~

Những dòng trên là **minh họa**, không phải output của pipeline thực. Secret **không được** trở thành metric label hoặc log payload chỉ vì người trực muốn debug. Nếu lỗi, phát **reason_code và correlation ID** an toàn thay vì raw provider response.

### 10.3. Masking là lớp bảo vệ cuối, không phải thiết kế chính

CI systems có thể hỗ trợ masking chuỗi nhạy cảm. Tuy nhiên:

- Một token bị encode hoặc chia thành nhiều đoạn có thể thoát rule mask.
- Secret trong JSON object hay certificate PEM nhiều dòng có thể không được phát hiện đầy đủ.
- Build tool có thể in URL có credential sau khi mask được một biến khác.
- Giá trị có thể đi vào artifact/cache trước khi hệ thống mask console.
- Masking không giải quyết việc pipeline được cấp **quyền đọc quá rộng**.

Do đó áp nguyên tắc **không log từ nguồn**, cấp token ngắn hạn theo job, và scan output trước khi publish. Không cố tình kiểm hiệu quả mask bằng cách in secret production ra stdout.

### 10.4. Runner và token theo phạm vi công việc

Với CI/CD, nên:

1. Xác thực **nguồn workflow**: repository, branch/tag, trust của pull request, người/điều kiện kích hoạt.
2. Cấp identity/token chỉ cho **job cần thực hiện action cụ thể**.
3. Hạn chế token theo environment, resource, action và TTL.
4. Không cấp secret production cho nhánh không tin cậy hoặc job chỉ chạy unit test.
5. Không cho job tùy ý sửa pipeline policy và đồng thời đọc secrets.
6. Cô lập runner/worker, tránh chia sẻ workspace hoặc cache nhạy cảm giữa nhóm không cùng quyền.
7. Thu hồi credential tạm và kiểm dọn dữ liệu sau khi job kết thúc.
8. Audit việc cấp quyền và các thao tác deploy/ký, không lưu token.

**Workload identity/federation** có thể giảm nhu cầu lưu cloud access key dài hạn trong CI. Nhưng token ngắn hạn vẫn có quyền khi còn hiệu lực; phải xác minh trust policy và không cho job không tin cậy tự giả danh identity production.

### 10.5. Pipeline output chỉ nên là metadata

Nếu job A cấp database và job B deploy ứng dụng, chúng có thể truyền:

~~~json
{
  "provision_job_id": "job-provision-019",
  "resource_ref": "db-orders-staging",
  "secret_binding_ref": "orders-db-writer",
  "state": "configured",
  "policy_version": "staging-standard-v2"
}
~~~

Không truyền **password/token/private key/credential-bearing URL** qua job output. Nếu job B có quyền được phép lấy credential, hãy để runtime/identity broker lấy từ secret manager bằng cơ chế riêng; job A không cần làm **người chuyển phát plaintext**.

## 11. Lịch sử công việc IDP: một kho dữ liệu thường bị bỏ quên

Một IDP có thể sử dụng workflow engine để chạy tác vụ dài: tạo repo, cấp database, đăng ký secret, kiểm policy, deploy, retry và cleanup. Để hỗ trợ debug, engine thường lưu **input, output, state transition, exception, worker logs và bản ghi retry**. Nếu secret value được đưa vào một bước, lịch sử có thể giữ nhiều bản sao hơn mong đợi.

### 11.1. Mỗi dạng history có rủi ro khác nhau

| Lớp lưu | Dữ liệu dễ bị giữ | Giải pháp thiết kế |
| --- | --- | --- |
| **Task input** | Raw request body gồm password/token | Chỉ nhận intent và alias; schema allowlist |
| **Task output** | Provider response có credential khi create resource | Chuyển thành resource_ref, binding_id và state |
| **Workflow state** | Payload của bước trước được serialize | Không gắn secret value vào state machine |
| **Retry queue / dead-letter** | Bản copy của request lỗi | Tham chiếu đến operation ID, không raw secret |
| **Error history** | Exception kèm request/response headers | Structured error với reason code an toàn |
| **Event bus** | Resource-created event với metadata quá chi tiết | Event contract metadata-only; quyền consumer |
| **Webhook** | Forward nguyên provider JSON | Serialize allowlist; không gửi plaintext qua integration |
| **Approval record** | Snapshot toàn bộ payload để reviewer quyết định | Chỉ có target/action/scope và impact, không value |
| **Audit record** | Thông tin “ai làm gì” kèm raw body | Ghi identity/action/decision/time, không credential |
| **Support replay** | Job được chạy lại từ saved input cũ | Request reference và current policy, không replay token đã thu hồi |

### 11.2. Ví dụ anti-pattern của một bước provisioning

~~~json
{
  "task": "create_database_credential",
  "provider_response": {
    "username": "orders_service_user",
    "password": "FAKE_VALUE_MUST_NOT_BE_SAVED_TO_HISTORY"
  },
  "workflow_next_step": "create_catalog_entry"
}
~~~

Đây là **phản ví dụ với placeholder vô hiệu**. Nếu workflow engine serialize kết quả của mọi step, provider response sẽ tồn tại trong history, backup và có thể đi vào catalog hoặc API status. Không sửa bằng cách “ẩn password trên trang task detail”; cần **không đưa raw provider response vào state có lưu trữ**.

### 11.3. Phản hồi an toàn cho workflow

~~~json
{
  "task": "create_database_credential",
  "operation_id": "issue-credential-0084",
  "resource_ref": "db-orders-staging",
  "binding_id": "sb-orders-db-staging",
  "state": "binding_configured",
  "provider_status": "succeeded",
  "credential_value": null,
  "next_step": "verify_workload_access",
  "correlation_id": "trace-930"
}
~~~

Tốt hơn nữa, **không có field credential_value** trong schema lưu lịch sử, kể cả null, để giảm nguy cơ người viết code bắt đầu điền nó về sau. Bản minh họa cố tình cho thấy field không mang giá trị; khi thiết kế schema thật nên loại field này hoàn toàn.

### 11.4. Thiết kế step xử lý secret mà không lưu plaintext

Khi backend issue credential và phải đưa vào secret store, có thể tổ chức:

1. Một component có quyền hẹp thực hiện issue trong boundary được kiểm soát.
2. Giá trị được chuyển tới store hoặc runtime integration qua kênh an toàn, **không trở thành return value của workflow history**.
3. Step chỉ trả **operation ID, binding ID, trạng thái và kết quả kiểm chứng**.
4. Nếu issue/store thất bại giữa chừng, dùng **reconciliation** với provider transaction/operation ID.
5. Audit **action và outcome**, không lưu secret.
6. Khi retry, kiểm trạng thái hiện tại và idempotency; không cần replay raw secret.

Điều này đòi hỏi thiết kế **API và workflow contract cùng nhau**. Một wrapper chỉ redact ở thời điểm xuất response không đủ nếu internal state đã lưu value từ trước.

### 11.5. Một nguyên tắc đặc biệt cho retries

Không nên coi task history là bản snapshot bí mật để có thể “chạy lại mọi thứ”. Credentials có thể đã hết hạn, bị rotate hoặc revoke. Khi retry, workflow phải:

- Xác định **operation đã thực hiện tới đâu**.
- Kiểm policy/ownership **tại thời điểm tiếp tục** nếu hành động nhạy cảm.
- Dùng reference hoặc yêu cầu issue lại theo scope.
- Tránh tạo thêm resource hoặc credential không có owner.
- Báo trạng thái blocked/recovering khi cần người chịu trách nhiệm.

**Replay một secret value cũ từ history** là sai cả về bảo mật lẫn tính đúng vận hành.

## 12. Kiến trúc state machine metadata-only cho self-service

Một cách giảm nguy cơ rò rỉ là xây workflow state chỉ chứa **những định danh và trạng thái cần cho điều phối**:

~~~mermaid
stateDiagram-v2
    [*] --> requested
    requested --> validating
    validating --> denied: không đủ quyền / policy
    validating --> provisioning: hợp lệ
    provisioning --> binding_configured: backend đã nhận binding
    provisioning --> reconciling: timeout / chưa rõ trạng thái
    reconciling --> provisioning: retry an toàn sau đối soát
    binding_configured --> verifying
    verifying --> usable: workload access verified
    verifying --> failed: không đạt tiêu chí và kết thúc
    provisioning --> failed: không phục hồi được
    usable --> [*]
    denied --> [*]
    failed --> [*]
~~~

### 12.1. Những trường được phép ở workflow state

- case_id, operation_id, correlation_id.
- service_id, environment, owner hoặc reference đến ownership registry.
- resource_ref, secret_binding_ref dạng logic.
- profile, purpose, policy decision/version và status.
- Timestamp, retry count, reason_code không chứa dữ liệu nhạy cảm.
- Thông tin phục hồi/cleanup theo quyền, không chứa credential.

### 12.2. Những trường không nên ở state

- Password/token/private key hoặc kết quả decrypt.
- Raw Authorization header, cookie, signed URL, provider credential response.
- Database connection string chứa password.
- Full environment dump, stdout/stderr không được lọc.
- Credential tạm dùng để giao tiếp với backend.
- Dữ liệu request nhạy cảm được copy để “chờ approval”.

### 12.3. Quyền đọc task history phải riêng biệt

Người có quyền xem **trạng thái một job** không nhất thiết có quyền xem mọi input/output kỹ thuật. Cần projection theo role cho developer, service owner, platform operator và security. Một request ID bị đoán được không được trở thành quyền xem mọi lịch sử job hoặc tải artifact.

Ở cả API và UI, kiểm authorization tại backend. Không gửi raw state cho frontend rồi che field bằng CSS; client, browser extension hoặc network inspector vẫn có thể thấy dữ liệu đã gửi.

### 12.4. Job history và policy audit không nên gộp thành “log mọi thứ”

**Workflow history** cần đủ để điều phối, resume và giải thích bước lỗi. **Security audit** cần biết principal nào thực hiện action với resource nào, được allow/deny theo rule nào. Cả hai đều **không** cần plaintext credential. Chúng có thể khác retention, quyền truy cập và tính toàn vẹn; đừng dùng một blob raw request/response cho mọi mục đích.

## 13. Log, trace, metrics và hỗ trợ: giá trị bí mật có thể lộ khi điều tra lỗi

Người phát triển thường cần debug khi database connection fail. Nếu gợi ý “in connection string để xem sai đâu”, một thao tác xử lý lỗi lại khiến bí mật được ghi vào log, SIEM, APM và ticket hỗ trợ.

### 13.1. Những nguồn thường bị bỏ sót

- Exception message từ HTTP client hoặc database driver có endpoint/user info.
- Request/response logging middleware ghi Authorization, Cookie hoặc raw body.
- Trace attributes, span events và baggage.
- Metric labels dùng secret path, token hoặc connection URL.
- Crash dump, heap dump, thread dump, notebook output.
- Browser analytics/session replay thu form và URL.
- Logging SDK tự thu environment variables.
- Hệ thống support nhận log bundle đầy đủ.
- Màn hình terminal được ghi lại hoặc screenshot trong ticket.

### 13.2. Structured error thay vì raw dump

Ví dụ một response lỗi có thể an toàn hơn:

~~~json
{
  "case_id": "job-create-orders-472",
  "stage": "verify_database_access",
  "status": "blocked",
  "reason_code": "WORKLOAD_IDENTITY_NOT_AUTHORIZED",
  "service_id": "orders-api",
  "environment": "staging",
  "binding_ref": "orders-db-writer",
  "support_owner": "platform-runtime",
  "correlation_id": "trace-642"
}
~~~

Chỉ trả metadata mà người gọi được phép biết. Nếu caller không có quyền biết resource tồn tại, phản hồi phải giảm chi tiết để tránh **resource enumeration**. Khi người có quyền cần chẩn đoán sâu, cung cấp dashboard/audit có authorization thích hợp, không thêm nút “Show raw password”.

### 13.3. Redaction bằng schema và từ nguồn

**Tốt nhất:** không gửi credential vào event/log ngay từ đầu. Với những hệ thống có dữ liệu đầu vào khó kiểm soát, thêm:

- Allowlist field được ghi ở từng loại event.
- Bộ lọc header/cookie/query/body theo mức nhạy cảm.
- Kiểm tra URL và error trước logging.
- Secret scanning cho mẫu log/test report.
- Giới hạn truy cập/retention và khả năng xử lý bản sao.
- Kiểm thử cả format binary, encoded, multiline và structured nested fields.

Masking text có thể có false negatives; không coi “log được mã hóa at rest” là đủ nếu nhiều role có thể xem bản đã giải mã.

### 13.4. Metrics không nên dùng secret làm label

Trường như password, token, credential-bearing URL hoặc physical path nhạy cảm không thuộc metric label. Ngoài nguy cơ lộ, những label có độ đa dạng cao còn gây **cardinality explosion**, ảnh hưởng chi phí và khả năng truy vấn.

Nên dùng các nhóm **journey_id, stage, environment loại tổng quát, status, reason_code được chuẩn hóa**; với service/binding ID chi tiết cần cân nhắc phân quyền hoặc đưa vào logs/audit hẹp hơn.

### 13.5. Hỗ trợ self-service không buộc gửi secret

Khi cần escalations, developer nên gửi:

1. Service ID và environment được phép chia sẻ.
2. Case/correlation ID.
3. Stage, reason code và thời điểm lỗi.
4. Mô tả triệu chứng, những bước đã thử và impact.
5. Liên kết tới dashboard/runbook được phân quyền.

**Không yêu cầu** password, token, private key, raw JWT, full environment dump hoặc screenshot chứa credential. Hệ thống support nên có hướng dẫn và nhắc nhở rõ khi người dùng vô tình dán bí mật.

## 14. Đưa secret vào runtime mà không để lại trong artifact

Để không lưu secret tại build time, ứng dụng cần một cách lấy credential **khi chạy**. Nhưng một đường cấp runtime đúng cũng phải có identity, authorization, phạm vi và vòng đời.

### 14.1. Các mô hình thường gặp

| Cách cung cấp | Ưu điểm | Giới hạn cần hiểu |
| --- | --- | --- |
| **SDK hoặc API trực tiếp** | Workload identity kiểm tra khi đọc; có thể refresh theo TTL | App phải quản lý cache, timeout, rate limit |
| **Agent/sidecar** | Tập trung cấp bí mật/renewal | Phải bảo vệ socket, file và danh tính của agent |
| **CSI/file mount** | App đọc từ file với quyền phù hợp | Cần kiểm refresh và app reload; node/filesystem là boundary |
| **Đồng bộ sang Kubernetes Secret** | Tương thích app dùng secretKeyRef/volume | Sinh bản sao trong Kubernetes; RBAC/backup/encryption phải được quản lý |
| **Env injection lúc runtime** | Có thể hỗ trợ ứng dụng legacy | Process env, debug, crash dump và restart khi rotate |
| **Dynamic credential có lease** | Giảm tuổi thọ credential và blast radius | Cần xử lý lease expiry, reconnect và outage |
| **KMS/HSM crypto operation** | Có thể dùng khóa không export khỏi hệ thống quản lý | Quyền ký/giải mã vẫn nhạy cảm và phải audit |

Chọn cơ chế theo workload, criticality, data classification và các điều kiện hỗ trợ; không mặc định cùng một cách là tối ưu cho tất cả.

### 14.2. Hợp đồng của một binding

~~~yaml
# Mô hình dữ liệu minh họa, không phải schema provider.
kind: ManagedCredentialBinding
metadata:
  service_id: orders-api
  owner_group: orders-team
  environment: staging
spec:
  credential_purpose: database-write
  logical_alias: orders-db-writer
  consumer_identity_ref: workload-orders-staging
  delivery_mode: runtime-secret-integration
status:
  binding_state: configured
  access_verified: false
~~~

Đây là metadata có thể lưu theo quyền. **Không có password hay physical locator** cần công khai. Khi runtime thật sự kết nối database thành công với quyền đã định, status có thể được cập nhật thành **access_verified**. Không đánh đồng configured với usable.

### 14.3. Quyền đọc không đến từ việc biết alias

Workload chỉ nhận secret nếu identity thực đã được xác thực và policy cho phép resource/action/environment/purpose. IDP không được tạo một API “resolve alias” trả plaintext cho mọi user có quyền xem catalog.

Khi secret manager gặp sự cố, không fallback vào một bản password tĩnh trong Git/image. Cần thiết kế cache TTL, retry/backoff, startup behavior, fail-closed và khả năng khôi phục phù hợp độ quan trọng. Tính sẵn sàng là điều kiện cần được thử, không phải lý do làm yếu ranh giới bảo mật.

### 14.4. Runtime không biến secret thành dữ liệu tùy tiện

Secret value có thể phải nằm trong memory/file/env của process được phép, nhưng ứng dụng và platform phải hạn chế:

- Không in credential vào log/debug endpoint.
- Không trả credential trong API response hoặc error.
- Không nhúng vào metrics labels/traces.
- Không ghi xuống volume dùng chung hoặc đưa vào test snapshot.
- Không tự copy sang object storage để “dự phòng”.
- Không cấp quyền filesystem/process introspection rộng không cần thiết.
- Không để bản cũ còn dùng vô hạn sau rotation/revoke.

## 15. Guardrail theo từng chặng của golden path

Một kiểm tra duy nhất trước merge không đủ. Những giai đoạn khác nhau cần **kiểm soát phù hợp với loại dữ liệu và quyền của giai đoạn đó**.

### 15.1. Chính sách phòng ngừa và phát hiện

| Giai đoạn | Phòng ngừa từ thiết kế | Phát hiện/kiểm chứng |
| --- | --- | --- |
| **Portal/template input** | Không có field raw credential; validate allowlist | Test form/API payload và request history |
| **Template rendering** | Chỉ output reference; renderer không gọi decrypt | Scan generated repo và temporary outputs |
| **Git/PR** | Branch controls, tránh commit secret, training | Pre-commit/pre-receive/PR scans theo khả năng |
| **GitOps** | Dùng reference hoặc encrypted workflow có key controls | Test decryption boundary và registry permissions |
| **Build** | Không truyền token qua ARG/ENV; build secret riêng khi cần | Scan context/layer/build logs/cache |
| **Artifact publish** | Chỉ publish outputs được allowlist | Artifact content scan và metadata checks |
| **CI/CD** | Least privilege token, runner isolation, không echo | Logs/job output/cache tests và audit |
| **Workflow engine** | History schema không có secret field | Contract tests cho input/output/retry/DLQ |
| **Observability/support** | Structured error, tránh raw request headers | Secret marker tests và data-access review |
| **Runtime** | Identity-based delivery, TTL/rotation, không copy ngoài scope | Authorized/denied access tests, consumer verification |

**Chặn càng sớm càng giảm blast radius.** Nếu dữ liệu đã vào Git host hoặc artifact store thì dù kiểm downstream có phát hiện, nó có thể đã bị nhân bản. Vì vậy ưu tiên contract/template kiểm trước khi ghi, tiếp theo là Git and build scanning như phòng thủ nhiều lớp.

### 15.2. Không tự động phát tán secret trong cảnh báo scanner

Một scanner có thể phát hiện một token và tạo comment dạng:

> Secret detected: token = [plaintext value].

Chính cảnh báo này lại làm lộ giá trị. Thay vì thế, scanner nên chỉ báo:

- File hoặc vị trí có nguy cơ trong phạm vi người xem được phép.
- Loại pattern/credential provider nếu có thể công bố an toàn.
- Mã finding và mức độ nghiêm trọng.
- Hướng xử lý: **không chia sẻ value**, liên hệ security/owner, rotate/revoke khi cần.
- Dấu vết và trạng thái review false positive theo policy.

Tránh đưa toàn bộ dòng chứa secret vào thông báo chat, email, PR comment hoặc ticket. Một số scanner có thể cần giữ fingerprint/matched material để dedupe; phải đánh giá quyền, retention và có thiết kế bảo vệ phù hợp.

### 15.3. Ai có quyền bypass?

Một cảnh báo sai cần cơ chế review, nhưng:

- Không cho mọi developer tắt scanner trên repository production chỉ bằng flag.
- Quyền override phải có role, lý do, phạm vi và audit.
- Không chấp nhận “secret đã bị lộ nhưng CI cần chạy nhanh” như false positive.
- Có thể thay placeholder/test fixture để giảm false positives.
- Một ngoại lệ phải có hạn xem lại hoặc thời hạn phù hợp.
- Bất kỳ bypass nào cũng không biến secret thật thành được phép commit.

### 15.4. Điều kiện dừng pipeline

Tùy chính sách rủi ro, pipeline phải dừng hoặc chặn publish khi phát hiện **secret value rõ ràng** trong source/artifact/history. Không chỉ thông báo warning trong dashboard rồi tiếp tục phát hành image ra registry rộng quyền.

Nếu việc dừng có nguy cơ ảnh hưởng production đang cần hotfix, tổ chức cần **quy trình ngoại lệ có thẩm quyền**, không tự động tắt toàn bộ policy; có thể thay đổi đường build để không bao gồm dữ liệu nhạy cảm rồi phát hành tiếp.

## 16. Kiểm thử end-to-end không rò rỉ bằng dữ liệu giả

Không sử dụng credential production để thử các đường rò rỉ. Dùng **marker giả hoàn toàn không có khả năng xác thực** trong môi trường kiểm thử, kết hợp schema tests và kiểm quyền.

### 16.1. Bộ fixture

~~~json
{
  "scenario": "golden_path_no_secret_persistence",
  "fixture_marker": "FAKE_NONFUNCTIONAL_CREDENTIAL_5812",
  "service_id": "orders-api-test",
  "expected": {
    "catalog_contains_marker": false,
    "generated_repository_contains_marker": false,
    "git_commit_contains_marker": false,
    "build_artifact_contains_marker": false,
    "image_metadata_contains_marker": false,
    "ci_log_contains_marker": false,
    "workflow_history_contains_marker": false,
    "webhook_contains_marker": false
  }
}
~~~

Ví dụ test chỉ biểu diễn **kỳ vọng**, không phải kết quả đã chạy. Đường test fixture phải được thiết kế để marker xuất hiện **chỉ tại nguồn dữ liệu bí mật thử nghiệm**, rồi kiểm rằng những bước không được phép **không** ghi hay trả nó.

### 16.2. Các ca kiểm thử cần có

| Ca | Hành động kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| Template input | Thử gửi field password trái schema | API từ chối hoặc xử lý qua đường chuyên biệt không lưu |
| Renderer output | Tạo project thử | Không có literal credential trong generated repo |
| Git history | Kiểm commit/branch/PR fixtures | Không có secret marker hoặc loại nội dung nhạy cảm đã định |
| Build context | Build từ workspace có file giả trong thư mục không cho phép | File không vào output và dữ liệu không bị ghi vào layer |
| Build secret | Dùng mount thử được phê duyệt | Không có marker trong layer, history, log/artifact |
| Artifact publish | Scan package/image/report/cache | Không chứa marker hoặc credential patterns được cấm |
| Workflow state | Backend thử trả credential giả | State/history/DLQ chỉ có ID, status và reason code |
| API/status | User có quyền xem job thử | Không trả plaintext kể cả debug/expand |
| Log/trace | Cố tình tạo lỗi test được kiểm soát | Structured error không mang value |
| Negative authorization | User biết binding ID nhưng không có quyền | Không thể đọc credential từ secret store |
| Rotation | Version mới được phát trong fixture | Consumer verification riêng; không log old/new value |

### 16.3. Không đồng nhất secret scanning với chứng minh an toàn

Một scanner dựa trên pattern có thể:

- Bỏ sót credential tùy biến hoặc được encode.
- Báo nhầm dữ liệu thử và placeholder.
- Không nhìn được encrypted/compressed layer hoặc archive sâu.
- Không thấy dữ liệu trong runner memory/remote cache.

Vì thế cần kết hợp **schema allowlist, secure API contracts, data-flow review, negative authorization tests, artifact scanning và quan sát hành trình thực**. Tốt nhất là **không có đường đưa plaintext tới thành phần lưu trữ rộng** để bắt đầu.

### 16.4. Gherkin cho hành trình chuẩn

~~~gherkin
Feature: Safe IDP service creation without secret persistence

Scenario: Developer creates an API with a managed database binding
  Given the developer may create a standard staging service
    And the platform provides a managed secret-binding capability
  When the developer submits workload and resource intent
  Then the template creates source and deployment references without secret values
    And Git, build outputs, CI logs and workflow history contain no credential value
    And the authorized workload can retrieve its credential from the secret manager
    And the platform verifies database access without logging the credential

Scenario: Unexpected credential field is submitted to the template API
  Given the template contract does not accept raw credentials
  When a request includes a credential value in an unapproved field
  Then the request must be rejected or safely handled without persisting the value
    And logs, status and error details must not echo the submitted value

Scenario: Provider returns a credential during resource provisioning
  Given the backend uses a privileged credential-issuing operation
  When the provider response is received
  Then the credential is confined to the approved secret-delivery boundary
    And the workflow history records only identifiers and status
    And the status API never serializes the provider credential
~~~

Đây là **đặc tả minh họa**, chưa phải kiểm thử đã thực thi. Tổ chức phải chuyển chúng thành assertions phù hợp toolchain thực, kết hợp quyền thực tế và dữ liệu thử.

### 16.5. Quyền truy cập của bộ kiểm thử

Một security test chỉ nên được chạy với **test identity, test secret store và tài nguyên được phép**. Không biến kiểm thử thành một cơ chế lấy bản sao secret production. Các test runners cũng cần isolation và cleanup, không giữ marker/tokens test lâu hơn cần thiết.

## 17. Ứng phó khi bí mật đã bị lưu: ưu tiên vô hiệu hóa nguy cơ, không chỉ dọn file

Khi một secret thật đã bị commit, đóng gói, ghi log hoặc xuất sang workflow history, có hai vấn đề khác nhau:

1. **Quyền mà credential còn có thể thực hiện:** kẻ có bản sao có thể sử dụng nó cho đến khi hết hạn/thu hồi, tùy loại.
2. **Bản sao giá trị đã phát tán:** Git, artifact registry, cache và backup có thể tiếp tục giữ credential dù bản hiện tại đã sửa.

**Chỉ xóa dấu vết không làm credential hết hiệu lực.** Khi nghi đã lộ, việc xử lý quyền sử dụng và phạm vi phơi lộ thường khẩn cấp hơn làm đẹp lịch sử.

### 17.1. Quy trình phản ứng sự cố có trách nhiệm

1. **Dừng phát tán thêm:** chặn pipeline hoặc release nếu đang gửi secret tới artifact, log, webhook hoặc registry; không sao chép secret thêm để điều tra.
2. **Báo cho owner/security:** phân loại loại credential, môi trường, quyền và ảnh hưởng; lập incident/case có ID an toàn.
3. **Đánh giá khả năng lộ:** nơi nào nhận dữ liệu, những ai có quyền, dữ liệu đã được index, fork, mirror, export, backup hay chưa.
4. **Revoke/rotate hoặc thay khóa** theo chính sách và ưu tiên độ khẩn cấp; với credential nhạy cảm phải xem khả năng đã bị sử dụng trái phép.
5. **Xác minh consumer chuyển đổi:** ứng dụng, job batch, replica và tích hợp bên ngoài đang dùng credential mới đúng quyền.
6. **Dọn bản sao:** xử lý Git history, PR, image/registry/cache, CI logs, workflow history, support ticket và backup **theo khả năng và retention/legal policy**.
7. **Kiểm hiệu quả và bằng chứng:** kiểm quyền cũ không còn hiệu lực, artefact mới sạch, scanner hoạt động và nguồn lỗi đã được sửa.
8. **Hậu kiểm:** cập nhật template/API/data flow, quyền, test và hướng dẫn nhằm tránh tái diễn.

Không công bố, gửi email hay đưa nguyên plaintext credential vào báo cáo sự cố. Dùng **credential identifier hoặc finding ID có phân quyền**, loại credential và bằng chứng đã giảm dữ liệu.

### 17.2. Credential khác nhau cần cách xử lý khác nhau

| Loại | Hành động đánh giá khi lộ | Điểm khó |
| --- | --- | --- |
| API token | Revoke/issue token khác, cập nhật consumer, kiểm audit | Có thể được dùng ngay và chưa hết hạn |
| Database password | Rotate hoặc đổi tài khoản/role, kiểm kết nối và quyền | Nhiều consumer/pool hoặc job thưa |
| Cloud access key | Disable/revoke, kiểm hoạt động và quyền IAM liên quan | Blast radius có thể vượt một service |
| TLS private key | Thay keypair/certificate, kiểm triển khai/trust và revoke theo quy trình | Các endpoint/replica và client trust |
| Signing key | Tùy khả năng ảnh hưởng, phải xem key rollover, chữ ký đã phát hành và trust store | Tác động tới artifact/token đã ký |
| OAuth refresh token | Revoke session/grant và cấp lại theo policy | Token có thể sinh access token mới |
| Encrypted secret + key lộ | Xác định ciphertext nào bị ảnh hưởng, thay key và có thể thay secret bên trong | Chỉ đổi ciphertext có thể chưa đủ |

Không giả định rotate có nghĩa **mọi credential đã cấp trước đây lập tức vô hiệu**. Hành vi phụ thuộc backend, caching, lease, token semantics và client; cần kiểm tra thực tế và lựa chọn biện pháp phản ứng tương ứng.

### 17.3. Xử lý lịch sử Git đúng thứ tự

Một quy trình có thể cần:

1. Revoke/rotate credential thật trước khi coi nội dung Git đã hết nguy cơ sử dụng.
2. Xác định commit/branch/tag/PR/fork/mirror và mức phân phối.
3. Dùng công cụ **history rewrite** như git-filter-repo hoặc quy trình provider hỗ trợ khi phù hợp, **được điều phối bởi repository owner**.
4. Thông báo người đang có clone/branch; rewrite làm thay đổi commit IDs và có thể ảnh hưởng PR, CI, chữ ký và tích hợp.
5. Xem khả năng xử lý cached views, PR diffs, forks, backups và bản sao của provider theo chính sách.
6. Bật guardrail tránh commit lại, scan repo và các bản sao có quyền kiểm soát.

Không tự force-push một repository dùng chung mà chưa có kế hoạch với các bên liên quan. Và **không tuyên bố đã xóa hoàn toàn bí mật khỏi Internet/hệ thống** chỉ vì history ở origin đã được rewrite.

### 17.4. Xử lý artifact và CI history

Với image/artifact/log:

- Xác định digest/build ID, registry, release, cache, runner và mirror liên quan.
- Thu hồi credential và thay cách build; phát hành artifact mới đã kiểm.
- Dừng deploy artifact bị ảnh hưởng, xem container đang chạy có dùng credential cũ không.
- Gỡ hoặc giới hạn artefact/log/history theo quy trình và quyền của provider.
- Kiểm bản sao ở caches, test environments, object storage và backup.
- Xác nhận registry digest/layer và cache lifecycle trước khi tuyên bố đã được làm sạch.
- Ghi rõ những nơi chưa thể xóa do retention, audit hoặc pháp lý; giảm nguy cơ bằng credential revocation và giới hạn truy cập.

### 17.5. Workflow history có thể không xóa được từng event

Một số workflow engine sử dụng event log hoặc lịch sử bất biến phục vụ replay/audit. Khi raw credential đã bị ghi:

1. **Dừng serializer hoặc worker gây rò rỉ**.
2. **Rotate/revoke** credential và hạn chế quyền xem history.
3. Xác định histories, dead-letter queues, replicas, event consumers và backups liên quan.
4. Áp dụng cơ chế purge/redact/retention được engine hỗ trợ và được phép theo policy.
5. Nếu không thể xóa từng record, xử lý theo quy trình sự cố và lưu giữ, ghi rõ giới hạn.
6. Thay thiết kế để state/history chỉ có identifiers và không bao giờ nhận value trong tương lai.

Đừng sửa một blob lịch sử tùy tiện khiến workflow mất khả năng đối soát hoặc làm hỏng bằng chứng kiểm toán. Cần sự phối hợp của owner workflow, security và bộ phận quản trị dữ liệu.

## 18. Tình huống A: token bị commit vào repository do template khởi tạo

### 18.1. Bối cảnh giả định

Một software template HTTP API có trường **partner_api_token** trong form. Khi người dùng khởi tạo service, template chèn token vào file cấu hình rồi tạo PR tự động. Một secret scanner phát hiện trước merge nhưng PR đã được push lên Git host.

### 18.2. Vì sao “PR chưa merge” không có nghĩa an toàn?

Token đã tồn tại trong:

- Branch hoặc commit được push lên remote.
- PR diff, thông báo và bot có quyền đọc nội dung.
- Một số index, cache, log hoặc bản sao của hệ thống hosting.
- Clone/fork của người hoặc automation có quyền khi PR được mở.

Vì vậy đây là một **sự cố phơi lộ tiềm tàng**, không chỉ lỗi review. Cần đánh giá/token rotation theo mức rủi ro ngay cả khi default branch chưa nhận commit.

### 18.3. Hướng xử lý và sửa gốc

| Hành động | Mục đích | Bằng chứng |
| --- | --- | --- |
| Khoanh vùng PR và dừng pipeline phụ liên quan | Ngăn nhân bản thêm | Build/job bị ảnh hưởng được chặn phù hợp |
| Xác định owner/loại token và mức độ exposure | Đánh giá ưu tiên | Incident record metadata-only |
| Rotate/revoke token thật | Giảm khả năng sử dụng bản bị lộ | Provider xác nhận trạng thái cũ không còn hiệu lực theo semantics |
| Thay template field bằng logical binding | Ngăn đầu vào plaintext | API/schema không nhận raw token nữa |
| Sửa generated config | Để runtime tự nhận token | Repo chỉ có alias/reference và test |
| Phối hợp xử lý Git/PR history | Giảm dấu vết có thể tiếp cận | Theo quy trình repository/provider |
| Kiểm lại scanner và đầu ra | Bảo vệ phòng ngừa | Test template+PR với fixture an toàn |

**Không giải quyết bằng cách thêm file vào gitignore và giữ nguyên template password field.** Sai lầm cốt lõi nằm ở hợp đồng và renderer khiến credential đi vào Git.

### 18.4. Acceptance criteria

Từ lần khởi tạo tiếp theo, developer chọn service/credential purpose, control plane tạo binding, runtime lấy token qua identity. **Không có token trong request history, generated repository, commit/PR diff, build log hay artifact**. Nếu chưa đủ điều kiện cấp token, workflow trả trạng thái và đường hỗ trợ, không yêu cầu paste token qua chat.

## 19. Tình huống B: Docker image đã xóa .env nhưng credential vẫn nằm trong layer

### 19.1. Bối cảnh giả định

Một job build sử dụng **COPY .** từ workspace chứa .env test với access token thật, sau đó RUN rm .env và đẩy image lên registry. Scanner trên image final container filesystem không thấy file .env, nhưng kiểm tra layer/cache có thể tìm thấy dữ liệu.

### 19.2. Điểm sai

**Delete trong một layer sau không đảm bảo xóa nội dung layer trước.** Bên cạnh đó, credential có thể đã đi qua build context, registry cache, intermediate images và logs. Nếu token có quyền thật, artifact phải được xem như có khả năng chứa secret, không tiếp tục phát hành chỉ vì container hiện tại không liệt kê file đó.

### 19.3. Cách xử lý

1. Cô lập image/digest/build và những phiên bản đã triển khai theo mức rủi ro.
2. Revoke/rotate token theo incident policy.
3. Sửa build context: không tạo file secret trong workspace hoặc loại khỏi context; dùng runtime secret khi có thể.
4. Nếu build phải xác thực registry tư nhân, dùng build-time secret mechanism và role hẹp, tránh ARG/ENV; kiểm build step không copy/log.
5. Rebuild image sạch và kiểm cả layers/metadata/artifacts.
6. Xử lý registry image cũ, build caches và replicas theo retention.
7. Kiểm các consumer đã chuyển sang image/credential hợp lệ.

### 19.4. Bằng chứng hoàn tất

Không có credential thật trong build input/output được phép kiểm, scanner và review đạt, token bị nghi lộ đã xử lý theo policy, ứng dụng vận hành bằng runtime-managed credential, không có bản build cũ bị tiếp tục phát hành ngoài kế hoạch.

## 20. Tình huống C: workflow provisioning lưu password trong lịch sử job

### 20.1. Bối cảnh giả định

Một IDP backend cấp database theo profile. Provider API trả **username/password**; worker đưa nguyên response vào object result. Workflow engine tự serialize result để phục vụ retry. Trang status chỉ che password khi render, nhưng backend vẫn có dữ liệu trong job history và event export.

### 20.2. Sai ở ranh giới nào?

- **Credential được issue** trong một component có quyền, nhưng **raw value** đi sang workflow history.
- **UI mask** không thay đổi lịch sử lưu ở backend.
- Một tài khoản được quyền debug task có thể lấy raw result mà không có quyền đọc secret manager.
- Retry queue/event replay có thể sao chép credential sang hệ thống khác.

### 20.3. Thiết kế lại contract

| Thành phần | Trước | Sau |
| --- | --- | --- |
| Issuer | Trả raw username/password cho workflow state | Xử lý trong boundary được bảo vệ, trả operation/binding ID |
| Workflow output | JSON chứa provider response | Metadata-only: resource, binding, state |
| Retry | Replay raw response/password | Reconcile status bằng operation ID |
| UI/API | Nhận plaintext rồi che | Chỉ nhận trạng thái và reason code |
| Audit | Ghi request/response chi tiết | Ghi principal/action/policy/outcome không có value |
| Verification | Đánh dấu issue thành công | Workload kết nối bằng identity được phép và có kiểm chứng |

### 20.4. Khi dữ liệu đã bị lưu

Phải đánh giá scope history/event stores/backups, quyền người xem, credential revocation, biện pháp redact/purge phù hợp và khả năng replay bị ảnh hưởng. Không xóa thủ công các record quan trọng mà không kiểm tính nhất quán của workflow. Để ngăn tái diễn, thêm **contract test** khiến build fail nếu task output schema có field raw secret và một bài kiểm thử tích hợp dùng canary giả.

### 20.5. Tác động tới trải nghiệm developer

Sau khi sửa, developer vẫn nhận:

- Yêu cầu đang ở trạng thái nào.
- Binding đã cấu hình, còn chờ quyền hay đã truy cập được.
- Nếu lỗi, reason_code và người phụ trách.
- Đường kiểm tra endpoint/database connectivity.
- Kết quả hoàn tất có bằng chứng.

Họ **không cần** nhận password trong status để có trải nghiệm tốt. Đây chính là ranh giới giữa một IDP có khả năng tự phục vụ với một hệ thống gửi bí mật qua nhiều kênh.

## 21. Terminal, CLI và lịch sử thao tác trên máy developer

Một golden path có CLI rất hữu ích cho người dùng nâng cao. Tuy nhiên, nếu CLI yêu cầu nhập token qua command line, bí mật có thể xuất hiện **trước khi** tới secret store: trong shell history, terminal recording, process arguments, log của command runner hoặc tài liệu ví dụ.

### 21.1. Những thao tác dễ tạo dấu vết

| Cách nhập | Rủi ro | Hướng thiết kế |
| --- | --- | --- |
| Truyền token trực tiếp trong CLI flag | Shell history/process listing/log có thể lưu | Dùng identity-based login hoặc secret reference |
| Đặt token trong URL | Browser history, access log, shell history | Không để bearer credential trong URL |
| Export token thành biến môi trường dài hạn | Process con/debug và dump có thể truy cập | Scope hẹp/TTL ngắn; xóa sau dùng; ưu tiên identity |
| Dán token vào file local rồi commit | Git và backup | Hướng dẫn lấy credential sandbox qua cơ chế an toàn |
| Chụp màn hình lệnh debug | Ticket/chat lưu giá trị | Chỉ chia sẻ trạng thái, mã lỗi và metadata |
| Bật shell trace | Command bị in kèm arguments | Không đặt secret trong lệnh, tắt trace cho phần nhạy cảm |
| Đưa credential trong tài liệu copy-paste | Người đọc dùng lại hoặc commit | Chỉ dùng placeholder vô hiệu và chỉ cách tạo reference |

### 21.2. Ví dụ CLI theo ý định

Một cách dùng tự phục vụ **có thể** trông như:

~~~text
idp resource request database
  --service orders-api
  --environment staging
  --profile standard-small
  --credential-purpose database-write
  --binding-alias orders-db-writer
~~~

Đây là **cú pháp minh họa**, không phải một CLI có thật. Điểm cần học là **tham số không chứa password/token**. CLI có thể sử dụng SSO hoặc workload identity để thực hiện yêu cầu; backend xác thực và trả request ID/trạng thái.

Khi CLI cần thao tác với một tài nguyên đặc thù không hỗ trợ self-service chuẩn, không nên hướng dẫn “thêm --password vào lệnh rồi lưu lại history”. Hãy đưa người dùng vào luồng chuyên biệt có scope/authorization/TTL và không ghi giá trị.

## 22. Đo kết quả và vận hành guardrail

Một đội platform không nên chỉ báo “secret scanner đã cài đặt” như bằng chứng an toàn. Cần đo **người dùng có đạt công việc không, bí mật có bị đưa vào bề mặt lưu trữ sai không, và rủi ro được khắc phục tới đâu**.

### 22.1. Chỉ số gợi ý

| Mục tiêu | Chỉ số | Lưu ý |
| --- | --- | --- |
| Golden path không thu plaintext | Tỷ lệ template/API dùng **reference-only contract** trong scope | Kiểm từ schema và output, không chỉ tài liệu |
| Ngăn rò vào Git | Số findings hợp lệ được chặn trước khi push/merge | Tách false positives, không xem zero findings là bằng chứng an toàn tuyệt đối |
| Ngăn rò vào artifact | Tỷ lệ artifact/image được kiểm theo policy trước publish | Cần cả layer/cache/metadata trong phạm vi đã chọn |
| Lịch sử job sạch | Tỷ lệ workflow types có **metadata-only state/output** | Có schema và contract test |
| Khắc phục nhanh khi lộ | Time to revoke/contain theo loại credential và mức rủi ro | Không yêu cầu ghi plaintext để tính |
| Runtime dùng được | Tỷ lệ binding thuộc scope có **access verified** | Không coi “configured” là hoàn tất |
| Self-service thật | Tỷ lệ case đủ điều kiện hoàn tất không cần truyền secret thủ công | Phân biệt hỗ trợ hợp lệ và workaround ngoài luồng |
| Rotation hoàn tất | Tỷ lệ rotation được consumer xác minh trước hạn | Không chỉ đếm số version được issue |
| Nợ credential | Secret/binding không owner, orphan, quá hạn | Không tự thu hồi production theo age mà không kiểm dependency |
| Gánh nặng vận hành | Ticket/case và giờ hỗ trợ liên quan secrets | Không giảm số ticket bằng đóng kênh hỗ trợ |

### 22.2. Tách policy enforcement và trải nghiệm

Một yêu cầu bị từ chối vì có raw password trong template input là **guardrail hoạt động đúng**, nhưng không phải **task completion**. IDP cần trả lý do và đường sửa như “hãy chọn managed secret binding”. Nếu người dùng không hiểu cách tiếp tục, bảo mật đúng nhưng trải nghiệm chưa tốt.

Một case tạo database chỉ hoàn tất khi workload dùng được tài nguyên đúng quyền, trạng thái/catalog chính xác và không có credential trong đường lưu không phù hợp. Nên đo **thời gian đến verified usability** chứ không chỉ thời gian backend tạo password.

### 22.3. Không đặt target theo số liệu tùy tiện

Đặt baseline từ cùng một loại job, environment và quyền tương đương. Phân biệt:

- Case đủ điều kiện, ngoài scope, bị policy deny, lỗi kỹ thuật, bỏ dở, còn đang mở.
- Trước/sau thay template hoặc đường cấp credential.
- False positives và false negatives của scanner.
- Thời gian phát hiện sự cố và thời gian xác minh credential cũ đã bị vô hiệu.

Một mục tiêu “0 secret findings” dễ bị làm đẹp bằng cách **không quét**. Nên báo cả **coverage của kiểm thử/scan và mức hiệu quả của guardrail**, cùng quy trình review các case cụ thể có quyền.

### 22.4. Phân biệt SLI, SLO và acceptance criteria

- **Acceptance criterion:** một job có kết quả dùng được, secret không bị lưu sai trong scope đã kiểm.
- **SLI:** tỷ lệ các job đủ điều kiện đạt outcome hoặc độ trễ cấp resource, theo định nghĩa đo.
- **SLO:** mục tiêu nội bộ cho SLI trong cửa sổ rõ, dựa trên baseline và criticality.
- **Guardrail:** điều kiện bắt buộc như không cho truy cập trái phép, không lộ plaintext trong Git/image/history.

Không “bù” một vi phạm hard guardrail bằng việc pipeline chạy nhanh hơn. SLA, nếu có, là cam kết dịch vụ giữa các bên theo thỏa thuận; không gọi mọi KPI là SLA.

## 23. Bài tập workshop: thiết kế golden path không lưu bí mật

### 23.1. Tình huống

Một tổ chức đang xây IDP cho ba nhóm:

**Nhóm A** muốn tạo HTTP API staging có PostgreSQL bằng software template, service catalog và CI/CD.

**Nhóm B** sở hữu service production cũ; token đối tác hiện nằm trong biến CI và có một bản trong Git history. Đội muốn đưa service vào catalog và chuyển sang secret manager.

**Nhóm C** duy trì pipeline build container và đang truyền credential private package registry bằng Docker build ARG.

Các nhóm đều muốn tự làm, giảm ticket, nhưng platform phải bảo đảm **không lưu secret value trong template, Git, artifact hoặc workflow history**.

### 23.2. Nhiệm vụ A — vẽ đường dữ liệu

Với mỗi nhóm, vẽ hoặc mô tả:

1. Bí mật là gì, ai thực sự cần **dùng** giá trị?
2. Nơi nào đang nhận plaintext?
3. Hệ thống nào có thể **lưu, index, cache, sao lưu hoặc export** dữ liệu?
4. Quyền đọc của mỗi thành phần là gì và có rộng hơn secret manager không?
5. Nơi nào có thể thay plaintext bằng intent/reference?
6. Điểm nào cần test rằng credential không được trả hoặc serialize?
7. Khi lỗi, người dùng sẽ nhận reason code nào thay vì raw value?

### 23.3. Nhiệm vụ B — viết contract cho template và workflow

Điền bảng:

| Thành phần | Đầu vào được phép | Đầu ra được phép | Dữ liệu bị cấm |
| --- | --- | --- | --- |
| Template form | ... | ... | Password/token/private key |
| Template renderer | ... | ... | Config chứa credential |
| Git/PR | ... | ... | Secret literal và signed URL |
| CI job | ... | ... | Raw token ở output/log/cache |
| Build artifact | ... | ... | Secret trong layer/package/metadata |
| Provisioning task | ... | ... | Provider credential response trong history |
| Catalog/status API | ... | ... | Raw secret value |
| Runtime integration | ... | ... | Export value sang bề mặt ngoài scope |

Với mỗi hàng, ghi **owner, phương pháp kiểm và cách xử lý khi phát hiện vi phạm**.

### 23.4. Nhiệm vụ C — thiết kế ba kiểm thử phủ định

1. **Field bị cấm:** thử gửi một marker giả qua field raw_password không thuộc schema. API không được ghi nó vào log/history.
2. **Artifact contamination:** đặt fixture không có khả năng đăng nhập ở một file ngoài build context; kiểm artifact/image/cache được xuất không có marker.
3. **Workflow provider response:** mô phỏng provider trả credential giả; kiểm task history, status API và event chỉ có metadata.

Thêm kiểm tra quyền: người biết secret binding ID nhưng không có workload identity phù hợp **không được đọc value**, dù có quyền xem catalog hoặc CI job.

### 23.5. Nhiệm vụ D — xử lý một sự cố giả định

Giả sử token production được tìm thấy ở một commit cách đây ba tuần. Hãy lập kế hoạch:

- Phân loại token và phạm vi quyền.
- Xác định nơi có thể đã nhân bản: branch/tag/PR/clone, builds, logs, artifacts, backups.
- Điều phối **revoke/rotate** và cập nhật consumer.
- Thống nhất xử lý Git history với repo owner; không force-push tùy tiện.
- Kiểm artifact/CI history và xử lý theo retention/policy.
- Sửa template/pipeline/data flow và thêm regression test.
- Trình bày bằng chứng đã giảm nguy cơ mà **không đưa token thật** vào báo cáo.

Không cần dùng credential thật hoặc tương tác hệ thống production để hoàn thành bài tập.

### 23.6. Mẫu quyết định thiết kế

~~~yaml
# Mẫu workshop; không phải cấu hình production.
decision_id: no-secrets-in-build-or-history
scope:
  service: orders-api
  environment: staging
data_contracts:
  template_inputs: [service_id, owner_group, resource_profile, binding_alias]
  workflow_history: [case_id, operation_id, state, reason_code]
  catalog: [service_id, owner_group, binding_alias, lifecycle_status]
forbidden:
  - plaintext_password
  - access_token
  - private_key
  - credentialed_url
  - raw_provider_response
boundaries:
  secret_value_owner: approved_secret_manager
  consumer: authorized_workload_identity
  build_artifact_contains_credential: false
verification:
  - input_schema_rejects_raw_secrets
  - generated_repository_scanned
  - image_and_artifacts_checked
  - workflow_history_metadata_only
  - runtime_access_verified
  - unauthorized_read_denied
responsibilities:
  template_owner: platform-developer-experience
  security_policy_owner: security-platform
  runtime_owner: orders-team
status: proposed_for_pilot
~~~

### 23.7. Câu hỏi tự kiểm tra

1. Vì sao xóa password khỏi file ở commit mới không xóa nguy cơ từ commit cũ?
2. gitignore có thể và không thể bảo vệ những gì?
3. Vì sao một PR chưa merge vẫn có thể đã làm lộ token?
4. Docker RUN rm có xóa nội dung secret đã được COPY vào layer trước không?
5. Vì sao dùng ARG/ENV cho build secret là rủi ro?
6. Build-time secret mount giải quyết gì và **không** giải quyết gì?
7. Vì sao image final không có password vẫn chưa đủ để kết luận build sạch?
8. Secret được mã hóa trong Git có thể gây rủi ro gì nếu key/controller quá quyền?
9. Lịch sử workflow có thể giữ credential dù trang status hiển thị dấu sao bằng cách nào?
10. Vì sao retry task nên dùng operation ID thay vì replay password đã lưu?
11. Một log có encrypted storage có được phép ghi raw bearer token không? Vì sao?
12. Khi phát hiện credential bị commit, thứ tự ưu tiên giữa rotate/revoke và rewrite history là gì?
13. Tại sao không thể bảo đảm đã làm sạch mọi fork, clone và backup chỉ từ origin?
14. Có thể thiết kế self-service thành công mà developer không bao giờ xem plaintext không?
15. Làm sao biết các thành phần được kiểm thử đủ để tuyên bố outcome mà không dựa vào một scanner duy nhất?

## 24. Những sai lầm thường gặp và biện pháp điều chỉnh

| Sai lầm | Hậu quả | Cách điều chỉnh |
| --- | --- | --- |
| Software template hỏi người dùng dán password | Plaintext đi vào form, job payload và renderer | Hợp đồng chỉ nhận intent và managed binding |
| Template viết credential vào generated repo | Secret xuất hiện trong commit/PR/clone | Sinh reference, runtime lấy credential qua identity |
| Tin gitignore là bảo vệ tuyệt đối | Không ngăn credential trong file được track và history | Kiểm schema, scanner, review và incident workflow |
| Xóa dòng chứa token ở commit mới rồi coi đã xong | Commit cũ/fork/index vẫn có thể chứa token | Rotate/revoke và đánh giá toàn bộ bản sao |
| Force-push rewrite history không điều phối | Gãy PR/CI/clone, vẫn còn forks/cache | Phối hợp repo owner và provider theo kế hoạch |
| Commit Kubernetes Secret data ở Base64 | Giá trị dễ được giải mã khi có quyền repo | Reference-only hoặc encrypted workflow được duyệt |
| Tin ciphertext trong Git là an toàn tuyệt đối | Key decrypt/controller có thể bị lộ hoặc lạm dụng | IAM, key rotation, scope và decryption boundary |
| COPY . rồi xóa .env ở layer sau | Bí mật có thể còn trong layer trước | Loại secret khỏi build context ngay từ đầu |
| Truyền token qua Docker ARG/ENV | Có thể lộ trong image/history/provenance/log | Runtime injection hoặc build secret mount được kiểm soát |
| Dùng build secret mount nhưng step in token | Secret vẫn rò sang log/artifact | Kiểm script, quyền builder và output |
| Chỉ quét filesystem image cuối | Bỏ sót layer, cache, artifact phụ | Kiểm build graph và output theo scope |
| Ký artifact bằng key nhúng trong repo/image | Private key bị phát tán | KMS/HSM/signing service hoặc identity có quyền |
| Ghi token vào CI job output | Secret chuyển sang log và downstream jobs | Truyền reference, operation ID, status |
| In toàn bộ environment khi lỗi | Rò secrets CI và runtime | Structured diagnostic, reason code và correlation ID |
| Dùng runner shared không cô lập | Job sau đọc workspace/cache còn sót | Isolation, cleanup, TTL và cache policy |
| Workflow state lưu raw provider response | Lộ secret trong retry/history/backups | Metadata-only output, secret-handling boundary riêng |
| UI che password còn API trả plaintext | Client/network vẫn nhận secret | Loại value khỏi API schema/serialization |
| Lưu raw request cho approval | Reviewer/history nhận credential | Snapshot target/action/scope và impact, không raw value |
| Replay credential cũ từ history | Dùng version revoked/hết hạn, tăng rủi ro | Retry bằng operation ID và kiểm policy hiện hành |
| Đưa token vào URL/CLI flag | Lộ qua history, logs, process listing | Identity login, reference và short-lived access |
| Đưa raw exception/HTTP header vào trace | Phát tán token tới observability | Allowlist fields và redaction từ nguồn |
| Secret scanner comment nguyên dòng vi phạm | Chính cảnh báo tạo thêm bản sao | Finding ID, vị trí được phân quyền, không plaintext |
| Tắt scanner vì false positive | Mất lớp bảo vệ và tạo nợ bảo mật | Review ngoại lệ với owner, scope, thời hạn |
| Xóa artifact tag và cho rằng đã purge | Digest/layer/replica/cache có thể còn | Quản lý retention và kiểm registry lifecycle |
| Chỉ xóa secret khỏi Git khi đã lộ | Credential vẫn có hiệu lực | Ưu tiên revoke/rotate và điều tra usage |
| Bắt developer gửi password qua ticket để debug | Secret vào hệ thống support có audience rộng | Reason code, binding ID, audit link có quyền |
| Coi HTTP 202/provisioned là task success | Resource chưa dùng được | Kiểm workload access và outcome đầu cuối |

Những sai lầm này có nguyên nhân chung: **đặt secret value vào hệ thống chỉ nên biết metadata**, sau đó cố giảm hậu quả bằng masking, deletion hoặc giới hạn xem. Thiết kế tốt hơn là **không tạo đường dữ liệu đó**.

## 25. Checklist nghiệm thu trước khi mở golden path cho nhiều đội

### 25.1. Contract template và self-service API

- [ ] Template **không yêu cầu** nhập plaintext password, token, private key hoặc credential-bearing URL trong đường chuẩn.
- [ ] Input schema allowlist các trường intent, service ID, owner, resource profile và logical reference.
- [ ] Những trường extra/unknown có thể chứa bí mật được từ chối hoặc xử lý ở boundary riêng an toàn.
- [ ] Engine không serialize raw secret vào request history, event, retry payload hay approval record.
- [ ] Generated repository chỉ chứa cấu hình không nhạy cảm và reference không có quyền tự thân.
- [ ] Template owner, version và quy trình review thay đổi được xác định.
- [ ] Output được kiểm trước khi tạo commit/PR; phát hiện lỗi không in credential vào cảnh báo.

### 25.2. Git và GitOps

- [ ] Có hướng dẫn local development không dùng production credentials được commit.
- [ ] File mẫu chứa placeholder vô hiệu, không có secret thật.
- [ ] Có kiểm trước push/PR hoặc server-side theo khả năng, với ngoại lệ được kiểm soát.
- [ ] Scanner có coverage phù hợp với file mới, thay đổi và lịch sử cần xem.
- [ ] Không xem gitignore hoặc PR chưa merge là bảo đảm không phơi lộ.
- [ ] Reference GitOps không là bearer token; encrypted workflow có key access/rotation theo policy.
- [ ] Có runbook xử lý credential trong commit, branch/tag, PR, fork/clone và cache.
- [ ] History rewrite được điều phối, không thực hiện force-push thiếu kế hoạch.

### 25.3. Build, artifact và registry

- [ ] Secret không có trong build context hoặc được loại đúng scope trước builder.
- [ ] Không dùng Docker ARG/ENV để truyền credential build/runtime như giải pháp mặc định.
- [ ] Nếu cần build-time secret, dùng cơ chế chuyên biệt và hạn chế quyền của step/runner.
- [ ] Không COPY secret vào layer rồi chỉ xóa ở layer sau.
- [ ] Artifact/package, OCI image, layers và metadata được kiểm theo phạm vi đã xác định.
- [ ] Test logs, source maps, Helm chart, SBOM/provenance và debug bundles không mang bí mật.
- [ ] Cache có scope/retention phù hợp, không chia sẻ giữa trust domains không tương ứng.
- [ ] Quyền publish/pull/sign artifact bị giới hạn theo repo/job/environment.
- [ ] Có quy trình cô lập và thay artifact khi secret bị đóng gói nhầm.

### 25.4. CI/CD, workflow history và observability

- [ ] CI jobs nhận quyền/token ngắn hạn theo công việc, không dùng shared admin token.
- [ ] Không truyền credential qua command line, job outputs, URL hoặc shell trace.
- [ ] Runner, workspace, cache và artifacts được kiểm soát và cleanup phù hợp.
- [ ] Logs, metrics, traces và exception được giới hạn field từ nguồn; masking chỉ là bổ sung.
- [ ] Workflow step output là metadata-only, không có raw provider response chứa credentials.
- [ ] Retry/dead-letter/replay không lưu hoặc sử dụng lại secret value cũ.
- [ ] Status API, event/webhook, approval và audit không trả raw credential.
- [ ] Có authorization riêng cho việc xem job history, không tin request ID như bearer credential.
- [ ] Support workflow nhận case/correlation ID và reason code, không yêu cầu password.
- [ ] Có retention và xử lý dữ liệu lịch sử khi phát hiện credential đã từng bị lưu.

### 25.5. Runtime, kiểm chứng và phản ứng sự cố

- [ ] Secret manager/PKI/KMS là nơi quản lý value, version, rotation, revoke theo quyền.
- [ ] Runtime workload identity được xác thực; biết reference không đủ để đọc credential.
- [ ] Cơ chế delivery phù hợp app, có reload/refresh/TTL và xử lý outage.
- [ ] Không có đường fallback ghi plaintext vào Git, image hoặc catalog.
- [ ] Tiêu chí hoàn tất là **consumer thực sự dùng được credential đúng policy**, không chỉ binding created.
- [ ] Có negative authorization tests cho principal/scope khác và policy deny.
- [ ] Có test canary giả qua template, repo, artifact, CI log, workflow history, catalog và event.
- [ ] Không dùng secret thật trong unit/integration test hoặc tài liệu workshop.
- [ ] Có quy trình revoke/rotate, xác định blast radius và kiểm consumer khi phát hiện lộ.
- [ ] Có người chịu trách nhiệm cho Git/CI/artifact/workflow/secret-store remediation.
- [ ] Incident record chứa bằng chứng đã giảm dữ liệu nhạy cảm, không plaintext.
- [ ] Có metric đo verified completion, scanner coverage, findings, time-to-revoke và support load.
- [ ] Có tiêu chí dừng pilot khi phát hiện leak, policy bypass hoặc lỗi nghiêm trọng.

## 26. Kết luận ứng dụng

Đối với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, một golden path tạo service và cấp tài nguyên chỉ thật sự tốt khi developer có thể **tự hoàn thành công việc mà không vận chuyển bí mật** qua template, Git, image, artifact, CI/CD hoặc lịch sử tác vụ. **Service catalog** mô tả metadata và ownership; **self-service API** nhận ý định, áp chính sách và theo dõi trạng thái; **secret manager/PKI** quản lý giá trị; **runtime integration** cấp credential cho workload có danh tính và quyền phù hợp.

Rủi ro không kết thúc khi file bị xóa hoặc log được che. Git có lịch sử và bản sao; container image có layer/cache; artifact registry có digest/replica; workflow engine có event/retry history; hệ thống hỗ trợ có ticket và bản xuất. Vì vậy phải thiết kế **không đưa plaintext vào những nơi đó ngay từ đầu**, rồi kiểm chứng bằng schema, scanning, negative tests, audit và quan sát kết quả thực.

Khi sự cố đã xảy ra, ưu tiên **ngăn phát tán, đánh giá và revoke/rotate credential, xác minh consumer, xử lý lịch sử theo khả năng và sửa nguyên nhân gốc**. Một IDP đáng tin không chỉ khiến thao tác developer nhanh hơn mà còn giúp tổ chức **giảm số bản sao bí mật, thu hẹp quyền truy cập và quản lý an toàn toàn bộ vòng đời dịch vụ**.
