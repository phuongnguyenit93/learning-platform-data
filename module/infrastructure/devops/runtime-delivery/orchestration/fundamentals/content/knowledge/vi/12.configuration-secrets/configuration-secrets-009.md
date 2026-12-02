# Tránh rò rỉ bí mật qua image, log, biến hiển thị và báo cáo chẩn đoán

Ứng dụng chạy trên cluster thường cần mật khẩu database, API token, private key, chứng thư hoặc credential để truy cập registry và dịch vụ bên ngoài. Những dữ liệu này được gọi chung là **bí mật** (*secret*). Chúng có thể được lưu trong hệ thống quản lý bí mật, truyền vào Pod khi khởi chạy và được ứng dụng sử dụng trong suốt vòng đời tiến trình.

Rò rỉ bí mật không chỉ xảy ra khi ai đó đọc trực tiếp một Kubernetes Secret. Credential có thể bị đóng vào container image, xuất hiện trong log build, biến môi trường, command line, exception, trace, shell history, báo cáo `kubectl` hoặc gói chẩn đoán gửi cho bên hỗ trợ. Khi bí mật đã xuất hiện trong một image layer, log tập trung hoặc artifact được sao chép, xóa nguồn ban đầu không làm các bản sao đó biến mất.

Để bảo vệ bí mật, cần kiểm soát toàn bộ vòng đời: tạo và lưu trữ, build image, phân phối vào workload, sử dụng lúc chạy, quan sát và chẩn đoán, luân chuyển và thu hồi. Mỗi bước phải giới hạn người có thể đọc, tránh đưa giá trị bí mật vào đầu ra không cần thiết và có quy trình ứng phó khi nghi ngờ lộ lọt.

## Nhận diện bí mật và các đường rò rỉ

Bí mật là dữ liệu mà người không được phép biết có thể dùng để truy cập hệ thống, giả mạo danh tính hoặc giải mã dữ liệu. Ví dụ:

- Mật khẩu và connection string chứa username/password.
- API key, access token, refresh token và credential của service account.
- Private key TLS, SSH key và client certificate dùng cho mTLS.
- Credential truy cập database, message broker, object storage hoặc container registry.
- Signing key, encryption key và khóa dùng để giải mã backup.
- File cấu hình chứa thông tin xác thực hoặc URL có nhúng token.

Một bí mật có thể đi qua nhiều thành phần trước khi đến ứng dụng:

```mermaid
flowchart TD
    A[Secret manager hoặc nguồn cấp credential] --> B[CI/CD và quá trình build/deploy]
    B --> C[Container image hoặc manifest]
    C --> D[Kubernetes Secret / workload identity]
    D --> E[Pod và tiến trình ứng dụng]
    E --> F[Log, trace, metric và báo cáo chẩn đoán]
    C --> G[Registry, cache và artifact]
    F --> H[Hệ thống quan sát, ticket và gói hỗ trợ]
```

Các điểm cần kiểm soát không chỉ là nguồn bí mật và Kubernetes Secret. Registry, cache build, hệ thống CI, node, runtime, log collector, APM, nơi lưu artifact và hệ thống ticket đều có thể trở thành nơi lưu bản sao ngoài dự kiến.

## Không đóng bí mật vào container image

Container image là artifact có thể được lưu trong registry, cache của node, cache build, máy phát triển và hệ thống phân tích lỗ hổng. Mọi dữ liệu được ghi vào layer có thể được trích xuất bởi người có quyền đọc image. Vì vậy, không đưa password, token, private key hoặc file `.env` chứa credential vào image.

### Tránh dùng ARG và ENV để truyền credential lúc build

Các lệnh `ARG` và `ENV` trong Dockerfile không phải kho bí mật. Giá trị có thể xuất hiện trong metadata, lịch sử build, cấu hình image hoặc log của pipeline tùy cách build và công cụ sử dụng.

Ví dụ không an toàn:

```dockerfile
FROM node:22
ARG NPM_TOKEN
ENV API_PASSWORD=${NPM_TOKEN}
RUN npm config set //registry.example.com/:_authToken="$NPM_TOKEN" \
    && npm install
```

Token được truyền qua build argument và ghi vào cấu hình trong filesystem của image. Ngay cả khi xóa file ở một layer sau, nội dung layer trước vẫn có thể được khôi phục từ image history hoặc layer cache. Lệnh `ENV` còn giữ giá trị trong cấu hình image và truyền vào container lúc chạy.

Không dùng các cách sau để đưa bí mật vào image:

- `ARG PASSWORD=...` hoặc `ENV API_TOKEN=...` trong Dockerfile.
- `COPY .env /app/.env` hoặc copy thư mục chứa credential vào build context.
- Chạy `echo "$TOKEN"` hoặc ghi token vào file trong một layer rồi xóa ở layer tiếp theo.
- Đặt private key trong image để nhiều Pod dùng chung.
- Đưa credential vào URL, query string hoặc tham số dòng lệnh của lệnh build.

### Dùng secret mount trong BuildKit

Khi bước build cần credential tạm thời, BuildKit hỗ trợ mount secret trong thời gian một lệnh `RUN` thực thi. Secret mount không được ghi tự động vào layer kết quả như một file thông thường, nếu Dockerfile không tự sao chép hoặc in nội dung đó ra.

Ví dụ Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22 AS build
WORKDIR /app
COPY package*.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci
COPY . .
RUN npm run build

FROM node:22-slim AS runtime
WORKDIR /app
COPY --from=build /app/dist ./dist
COPY --from=build /app/package*.json ./
CMD ["node", "dist/server.js"]
```

Build command minh họa:

```bash
docker buildx build \
  --secret id=npmrc,src=/secure/path/npmrc \
  -t registry.example.com/team/api:1.0.0 .
```

File `/secure/path/npmrc` phải được tạo và bảo vệ bởi quy trình quản lý credential. Không in nội dung file trong pipeline. Secret mount chỉ tồn tại trong bước `RUN` tương ứng; không copy nó vào thư mục ứng dụng hoặc artifact. BuildKit secret không tự bảo vệ nếu script build chủ động ghi secret ra log, cache hoặc file đầu ra.

### Giới hạn build context bằng .dockerignore

Docker build gửi build context cho builder. Nếu context chứa `.env`, thư mục credential, file backup hoặc private key, chúng có thể được chuyển đến builder dù Dockerfile không cố ý copy chúng. Dùng `.dockerignore` để loại dữ liệu không cần thiết:

```dockerignore
.git
.env
.env.*
*.pem
*.key
secrets/
credentials/
*.p12
*.pfx
```

Quy tắc ignore phải phù hợp với dự án. Nếu ứng dụng cần một file cấu hình không nhạy cảm trong quá trình build, hãy đưa file đó vào context theo cách rõ ràng; không nới ignore toàn bộ rồi dựa vào sự cẩn thận của người build.

### Multi-stage build không tự làm sạch bí mật

Multi-stage build giúp chỉ sao chép artifact cần thiết từ stage build sang stage runtime. Tuy nhiên, stage trung gian vẫn có thể tồn tại trong cache của builder hoặc registry nếu pipeline xuất cache. Không đưa secret vào layer ngay từ đầu; sau đó chỉ xuất artifact cần thiết, kiểm soát quyền truy cập cache và dọn cache theo chính sách lưu giữ.

## Không để bí mật xuất hiện trong log và output của CI/CD

Pipeline thường chạy các lệnh cài dependency, đăng nhập registry, triển khai và kiểm thử. Những lệnh này có thể in biến môi trường, command line hoặc nội dung cấu hình ra console log.

Ví dụ nguy hiểm:

```bash
set -x
echo "Deploy token: $DEPLOY_TOKEN"
curl -H "Authorization: Bearer $DEPLOY_TOKEN" https://deploy.example.com
```

`set -x` bật shell tracing và có thể ghi lệnh sau khi biến đã được mở rộng. `echo` in trực tiếp token. Một số hệ thống CI có tính năng mask secret, nhưng masking không phải hàng rào bảo vệ tuyệt đối: biến đổi định dạng, cắt chuỗi, mã hóa, chia dòng hoặc ghi vào artifact có thể làm giá trị không được nhận diện.

Các nguyên tắc cho pipeline:

- Không bật debug tracing quanh lệnh xử lý bí mật; nếu cần, tắt tracing trước khi dùng credential.
- Không in biến môi trường, file cấu hình hoặc response có thể chứa token.
- Không truyền password qua tham số dòng lệnh nếu công cụ có cách đọc từ file descriptor, stdin hoặc secret store.
- Không đặt bí mật trong URL vì URL có thể được ghi vào proxy log, shell history và telemetry.
- Dùng credential ngắn hạn, giới hạn phạm vi repository/environment và quyền tối thiểu.
- Hạn chế người có quyền xem log, tải artifact, truy cập cache và sửa pipeline.
- Kiểm tra cả log thành công lẫn log thất bại; exception của tool có thể chứa request header hoặc response body.
- Không lưu file secret trong artifact, workspace được cache hoặc thư mục chia sẻ giữa job nếu không cần.

Nếu pipeline cần đăng nhập registry, ưu tiên tích hợp credential store hoặc workload identity của CI provider. Nếu bắt buộc dùng token, cấp token chỉ có quyền pull/push cần thiết và thời hạn ngắn; tránh dùng tài khoản cá nhân có quyền quản trị.

## Biến môi trường có thể bị quan sát

Truyền bí mật qua environment variable thuận tiện, nhưng biến môi trường không phải một kênh bí mật tuyệt đối. Giá trị có thể bị lộ qua:

- Lệnh `env`, `printenv`, shell debug hoặc diagnostic endpoint.
- `kubectl exec` vào container và công cụ quản trị có quyền đọc tiến trình.
- Process inspection như `/proc/<pid>/environ` trên hệ điều hành, tùy quyền và cấu hình.
- Crash dump, support bundle, profiler hoặc telemetry thu thập môi trường tiến trình.
- Log ứng dụng khi in toàn bộ cấu hình lúc khởi động.
- Child process kế thừa environment từ tiến trình cha.

Kubernetes có thể đưa giá trị từ Secret vào environment qua `secretKeyRef` hoặc `envFrom`. Ví dụ:

```yaml
env:
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: database-credentials
        key: password
```

Manifest chỉ tham chiếu tên Secret và key, nhưng giá trị được đưa vào môi trường của container khi container khởi chạy. Người có quyền thực thi lệnh trong container hoặc đọc dữ liệu runtime có thể lấy được giá trị. Khi Secret được cập nhật, environment của container đang chạy không tự thay đổi; thường cần khởi động lại Pod để tiến trình nhận giá trị mới.

Nếu ứng dụng hỗ trợ, có thể mount Secret thành file thay vì environment variable:

```yaml
volumes:
  - name: db-credentials
    secret:
      secretName: database-credentials
      defaultMode: 0400
containers:
  - name: api
    image: registry.example.com/team/api:1.0.0
    volumeMounts:
      - name: db-credentials
        mountPath: /var/run/secrets/database
        readOnly: true
```

Ứng dụng đọc password từ `/var/run/secrets/database/password`. Cách mount file giúp tránh một số đường rò rỉ qua environment và cho phép cập nhật nội dung volume theo cơ chế Secret projection của Kubernetes. Tuy nhiên, file vẫn có thể bị đọc bởi tiến trình chạy với quyền phù hợp, bị đưa vào crash dump hoặc bị in ra log. `defaultMode` và quyền user/group phải được kiểm tra trong thực tế; không coi mount file là thay thế cho RBAC, bảo vệ node và kiểm soát truy cập tiến trình.

Chỉ cấp Secret cho Pod cần dùng. Tránh đưa toàn bộ Secret của namespace vào mọi container bằng `envFrom` hoặc mount một thư mục bí mật rộng nếu ứng dụng chỉ cần một credential.

## Kubernetes Secret không tự động được mã hóa an toàn ở mọi nơi

Kubernetes Secret là API object để phân phối dữ liệu nhạy cảm đến Pod. Trường dữ liệu trong YAML/JSON thường được biểu diễn bằng Base64; Base64 chỉ là mã hóa biểu diễn, không phải mã hóa bảo mật. Người có quyền đọc Secret có thể giải mã giá trị.

Các biện pháp bảo vệ cần được cấu hình ở nhiều lớp:

- Bật encryption at rest cho Secret trong datastore của cluster và quản lý encryption key an toàn.
- Dùng RBAC theo nguyên tắc tối thiểu; hạn chế `get`, `list`, `watch` Secret.
- Kiểm soát quyền tạo Pod/Deployment vì người có thể tạo Pod trong namespace đôi khi có thể mount Secret mà Pod được phép tham chiếu.
- Bảo vệ etcd, backup etcd, snapshot và quyền truy cập control plane.
- Dùng audit policy phù hợp; tránh ghi request/response body chứa dữ liệu Secret vào audit log.
- Phân tách namespace và credential theo môi trường, ứng dụng và mức độ nhạy cảm.
- Luân chuyển Secret và thu hồi credential cũ khi không còn cần.

Không nên dùng `kubectl get secret -o yaml` trong terminal được ghi lại hoặc ticket vì lệnh có thể in dữ liệu Base64. Không gửi output có `.data` hoặc `.stringData` vào chat, log hoặc báo cáo hỗ trợ.

Để kiểm tra metadata mà không hiển thị giá trị, có thể dùng:

```bash
# Xem tên, namespace và loại Secret
kubectl get secret database-credentials -n production

# Xem mô tả; không xuất giá trị dữ liệu Secret
kubectl describe secret database-credentials -n production
```

`kubectl describe secret` hiển thị tên các key và kích thước dữ liệu, không phải nội dung secret. Dù vậy, hãy xem xét output trước khi chia sẻ vì metadata cũng có thể tiết lộ tên hệ thống hoặc mục đích của credential.

## Không log cấu hình, header và payload nhạy cảm

Ứng dụng thường ghi log ở các thời điểm khởi động, lỗi xác thực, gọi API hoặc xử lý request. Log có thể chứa bí mật nếu ứng dụng ghi toàn bộ object cấu hình, HTTP header, connection string, request body hoặc exception từ thư viện.

Ví dụ không an toàn:

```javascript
logger.info({ config: process.env }, "application configuration");
logger.error({ headers: request.headers }, "request failed");
logger.debug({ connectionString }, "database connection");
```

Các object trên có thể chứa `DB_PASSWORD`, `Authorization`, cookie, API key hoặc query parameter nhạy cảm. Thay vì ghi toàn bộ, hãy ghi danh sách field cho phép và loại bỏ trường nhạy cảm trước khi log.

Ví dụ theo hướng an toàn hơn:

```javascript
logger.info({
  service: "catalog-api",
  environment: process.env.NODE_ENV,
  databaseHost: databaseHost,
  databaseConnected: true
}, "application started");

logger.warn({
  requestId,
  route: "/v1/orders",
  statusCode: 401,
  authResult: "rejected"
}, "request authentication failed");
```

Không log password, token, private key, cookie, session ID hoặc header `Authorization`. Với dữ liệu cá nhân hoặc thông tin thanh toán, cần chính sách che/mã hóa riêng và giới hạn retention. Nếu cần liên kết các sự kiện, dùng request ID hoặc correlation ID ngẫu nhiên thay cho token xác thực.

### Redaction phải được áp dụng trước khi dữ liệu rời ứng dụng

Hãy loại bỏ hoặc thay thế bí mật trước khi ghi vào stdout/stderr, gửi đến log collector hoặc tạo trace. Chỉ redaction ở dashboard không đủ nếu dữ liệu thô vẫn được lưu trong hệ thống tập trung, archive hoặc bản export.

Các trường nên mặc định che hoặc loại bỏ gồm:

- `password`, `passwd`, `secret`, `token`, `api_key`, `access_key`.
- `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`.
- Private key, client certificate bundle và connection string có credential.
- Request body chứa thông tin đăng nhập, reset password hoặc dữ liệu cá nhân nhạy cảm.
- Query parameter có token hoặc chữ ký truy cập tạm thời.

Redaction dựa trên tên field có thể bỏ sót dữ liệu được đặt tên tùy ý hoặc nhúng trong chuỗi. Cần thiết kế schema log cho phép liệt kê field an toàn, hạn chế log payload và kiểm thử các đường lỗi. Không nên ghi toàn bộ request/response chỉ để tiện debug.

## Trace, metric và báo cáo chẩn đoán cũng có thể chứa bí mật

APM và distributed tracing thường thu thập URL, header, span attribute, exception và thông tin runtime. Metric label có thể vô tình chứa token hoặc dữ liệu cá nhân, đồng thời tạo cardinality rất lớn. Báo cáo chẩn đoán có thể gói log, cấu hình, environment, process list và file hệ thống.

Trước khi bật instrumentation hoặc xuất support bundle:

- Tắt thu thập request/response body trừ khi có nhu cầu đã được đánh giá và cơ chế che dữ liệu rõ ràng.
- Loại bỏ `Authorization`, cookie và các header nhạy cảm khỏi span.
- Không dùng token, email, session ID hoặc nội dung người dùng làm metric label.
- Xem lại exception message từ HTTP client/database driver vì có thể chứa URL hoặc connection string đầy đủ.
- Kiểm tra file cấu hình và environment trước khi đưa vào diagnostic archive.
- Giới hạn người nhận, thời gian lưu và quyền tải xuống của trace/export/support bundle.
- Dùng kênh chia sẻ được phê duyệt; không gửi secret qua ticket công khai hoặc chat nhóm rộng.

Khi cần cung cấp bằng chứng sự cố, ưu tiên timestamp, request ID, mã lỗi, phiên bản image, trạng thái Pod, tên resource và phần log đã redaction. Không cần đính kèm giá trị credential để chứng minh một lần xác thực thất bại.

## Các lệnh chẩn đoán Kubernetes có thể làm lộ dữ liệu

Những lệnh dưới đây có thể tạo output nhạy cảm nếu manifest hoặc Pod spec chứa giá trị trực tiếp:

```bash
# Có thể lộ literal env value hoặc cấu hình nhạy cảm trong Pod spec
kubectl get pod <pod-name> -n production -o yaml

# Có thể in log ứng dụng chứa token hoặc request header
kubectl logs <pod-name> -n production

# Có thể in environment runtime, bao gồm secret được inject
kubectl exec <pod-name> -n production -- printenv

# Có thể in toàn bộ dữ liệu Secret dưới dạng Base64
kubectl get secret database-credentials -n production -o yaml
```

Các lệnh này có thể cần thiết trong chẩn đoán, nhưng chỉ chạy khi có lý do, quyền phù hợp và nơi lưu output được kiểm soát. Không dán output thô vào ticket hoặc chat. Trước khi chia sẻ, loại bỏ token, password, private key, cookie, connection string và dữ liệu cá nhân.

Ưu tiên truy vấn trạng thái không chứa giá trị bí mật:

```bash
# Trạng thái Pod và node
kubectl get pods -n production -o wide

# Sự kiện trong namespace
kubectl get events -n production --sort-by=.metadata.creationTimestamp

# Metadata Secret, không in nội dung key
kubectl describe secret database-credentials -n production

# Xem tên Secret được Pod tham chiếu trong spec; vẫn kiểm tra output trước khi chia sẻ
kubectl get pod <pod-name> -n production \
  -o jsonpath='{range .spec.containers[*].env[*]}{.name}{"\n"}{end}'
```

Lệnh JSONPath cuối chỉ in tên biến môi trường, không lấy giá trị. Nếu Pod dùng `envFrom`, cần kiểm tra tham chiếu ConfigMap/Secret theo cách không xuất dữ liệu. Đừng chạy `kubectl exec ... env` như bước mặc định khi cần xác minh một Secret đã được mount.

Khi dùng `kubectl debug` hoặc ephemeral container, hãy nhớ người có quyền tạo ephemeral container có thể quan sát một phần môi trường tiến trình hoặc filesystem tùy cấu hình và quyền trên node. Dùng công cụ debug được phê duyệt, giới hạn thời gian tồn tại và xóa tài nguyên chẩn đoán khi hoàn tất theo quy trình.

## Kiểm soát quyền truy cập và danh tính workload

Không nên dùng một credential dùng chung cho mọi ứng dụng. Mỗi workload nên có danh tính riêng, chỉ có quyền truy cập tài nguyên cần thiết. Khi nền tảng hỗ trợ, ưu tiên workload identity hoặc credential ngắn hạn do nhà cung cấp cấp thay vì lưu access key dài hạn trong Secret.

Với Kubernetes:

- Tạo ServiceAccount riêng cho workload cần danh tính riêng.
- Chỉ gắn Role/RoleBinding với quyền tối thiểu trong namespace phù hợp.
- Không mount Kubernetes API token vào container nếu ứng dụng không cần gọi API; xem xét `automountServiceAccountToken: false`.
- Tách Secret theo ứng dụng và môi trường; tránh một Secret chứa nhiều credential không liên quan.
- Giới hạn ai có thể tạo Pod, sửa Pod template, đọc Secret hoặc chạy `exec` vào container.
- Dùng network policy và quyền ở dịch vụ đích để giới hạn tác động nếu credential bị lộ.

Ví dụ tắt tự động mount API token khi workload không cần truy cập Kubernetes API:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-api
  namespace: production
automountServiceAccountToken: false
```

Sau đó tham chiếu ServiceAccount trong Pod template. Nếu ứng dụng cần gọi Kubernetes API, hãy cấp quyền tối thiểu và dùng cơ chế token projection có thời hạn theo cấu hình cluster. Tắt API token không ngăn ứng dụng sử dụng Secret được khai báo rõ trong Pod spec; hai loại quyền này cần được quản lý riêng.

## Quản lý Secret bằng hệ thống bên ngoài

Với hệ thống có nhiều workload hoặc yêu cầu luân chuyển thường xuyên, có thể dùng secret manager bên ngoài cluster và tích hợp qua CSI driver hoặc External Secrets Operator. Các công cụ này giúp lấy credential từ nguồn quản lý tập trung, áp dụng policy, audit và rotation.

Một số mô hình thường gặp:

- **External Secrets Operator:** đồng bộ giá trị từ secret manager vào Kubernetes Secret theo cấu hình khai báo.
- **Secrets Store CSI Driver:** mount bí mật từ provider bên ngoài vào Pod dưới dạng volume; tùy cấu hình có thể đồng bộ thành Kubernetes Secret.
- **Workload identity:** workload dùng danh tính được liên kết với service account để xin credential ngắn hạn mà không lưu access key dài hạn.

Tích hợp bên ngoài không tự loại bỏ mọi rủi ro. Cần bảo vệ quyền truy cập secret manager, cấu hình provider, node plugin, cache và đường truyền. Nếu bật đồng bộ thành Kubernetes Secret, dữ liệu vẫn chịu các rủi ro và yêu cầu bảo vệ của Kubernetes Secret. Cần kiểm tra cách rotation được phản ánh vào file mount hoặc environment và cách ứng dụng nạp credential mới.

## Luân chuyển và ứng phó khi nghi ngờ bí mật bị lộ

Khi bí mật đã xuất hiện trong image, log, trace hoặc support bundle, cần coi đó là một sự cố credential. Xóa dòng log hoặc xóa image tag không đủ vì dữ liệu có thể còn trong layer, cache, bản sao log, archive, backup hoặc hệ thống bên thứ ba.

Quy trình ứng phó tổng quát:

1. **Khoanh vùng:** xác định loại credential, hệ thống đích, thời điểm và nơi có thể đã lộ.
2. **Thu hồi hoặc vô hiệu hóa:** revoke token/key cũ hoặc giảm quyền ngay khi có thể mà không gây mất kiểm soát hệ thống.
3. **Cấp credential mới:** tạo credential riêng, phạm vi tối thiểu và thời hạn phù hợp.
4. **Cập nhật workload:** đưa giá trị mới vào secret manager/Kubernetes Secret, rollout hoặc reload ứng dụng theo cách được hỗ trợ.
5. **Xác minh:** kiểm tra ứng dụng dùng credential mới và credential cũ không còn hiệu lực.
6. **Giới hạn bản sao:** xóa hoặc hạn chế truy cập log/artifact/image/cache có chứa bí mật theo chính sách lưu giữ và quy trình pháp lý.
7. **Điều tra:** kiểm tra audit log và hoạt động truy cập credential trong khoảng thời gian có nguy cơ.
8. **Ngăn tái diễn:** sửa Dockerfile, pipeline, logging, quyền RBAC hoặc quy trình chẩn đoán đã gây rò rỉ.

Không chỉnh sửa lịch sử Git hoặc xóa log trước khi lưu giữ bằng chứng cần thiết theo quy trình ứng phó của tổ chức. Việc làm sạch bản sao cần phối hợp với người quản lý registry, CI, log platform và hệ thống ticket để tránh bỏ sót bản sao lưu.

## Quy trình kiểm tra trước khi phát hành

Trước khi build hoặc triển khai workload, có thể dùng checklist sau:

- Không có `.env`, private key, credential file hoặc token trong build context.
- Dockerfile không đưa bí mật vào `ARG`, `ENV`, layer hoặc image metadata.
- Các bước build cần credential dùng BuildKit secret mount hoặc cơ chế secret tương đương.
- CI/CD không bật shell tracing quanh thao tác bí mật và không in command đã mở rộng.
- Artifact, build cache và log được giới hạn quyền đọc và thời gian lưu.
- Image được quét và kiểm tra bằng công cụ phát hiện secret trước khi push.
- Workload chỉ tham chiếu đúng Secret cần dùng; không inject toàn bộ secret namespace.
- Ứng dụng không log environment, header, cookie, token, connection string hoặc payload nhạy cảm.
- Trace, metric, crash dump và support bundle có quy tắc redaction.
- RBAC giới hạn quyền đọc Secret, tạo Pod và exec vào container.
- Credential có thời hạn, quy trình rotation và người chịu trách nhiệm rõ ràng.
- Có runbook revoke/rotate và xác minh credential cũ không còn sử dụng.

Các công cụ secret scanning trong repository và image là lớp phát hiện hữu ích, nhưng không thay thế thiết kế an toàn. Công cụ có thể bỏ sót token bị mã hóa, chia nhỏ, sinh ra lúc chạy hoặc được lưu trong hệ thống bên ngoài repository.

## Ghi nhớ

Bí mật có thể rò rỉ ở mọi chặng từ build đến runtime và chẩn đoán. Không đóng credential vào image hoặc build context; dùng secret mount cho bước build cần xác thực; tránh in biến môi trường, header và cấu hình vào log; bảo vệ Kubernetes Secret bằng encryption at rest, RBAC và kiểm soát node. Environment variable tiện lợi nhưng dễ bị quan sát; mount file hoặc workload identity có thể giảm một số đường lộ nhưng vẫn cần quyền tối thiểu và kiểm soát tiến trình.

Khi chẩn đoán, ưu tiên trạng thái, mã lỗi, request ID và metadata không nhạy cảm. Kiểm tra output trước khi chia sẻ, redaction tại nguồn và giới hạn quyền truy cập log/trace/support bundle. Nếu nghi ngờ credential bị lộ, hãy thu hồi, cấp mới, xác minh credential cũ mất hiệu lực và xử lý các bản sao đã phát tán theo quy trình ứng phó sự cố.
