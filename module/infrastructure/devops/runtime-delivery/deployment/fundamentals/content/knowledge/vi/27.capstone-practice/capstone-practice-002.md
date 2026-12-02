# Đóng gói hai phiên bản và đối chiếu danh tính qua các môi trường

Một quy trình phát hành đáng tin cậy phải trả lời được hai câu hỏi: **đang chạy chính xác artifact nào** và **artifact đó có phải đúng bản đã được kiểm thử ở môi trường trước hay không**. Tên phiên bản hoặc image tag giúp con người nhận biết release, nhưng tag có thể được di chuyển. Nếu pipeline build lại image khi chuyển từ staging sang production, hai môi trường có thể chạy những nội dung khác nhau dù cùng hiển thị tag `1.1.0`.

Bài thực hành này xây dựng hai phiên bản của cùng một ứng dụng, đóng gói thành hai artifact riêng, ghi nhận digest và bằng chứng nguồn gốc, triển khai vào staging, rồi đối chiếu danh tính trước khi promotion. Người học sẽ triển khai cùng một artifact đã kiểm thử sang production trong khi cấu hình theo môi trường vẫn được quản lý riêng. Cuối bài, người học lập release record để chứng minh phiên bản, digest, source commit, cấu hình và trạng thái runtime ở từng môi trường.

Bài lab dùng container image và Kubernetes làm ví dụ. Có thể thay bằng package, VM image hoặc nền tảng triển khai khác nếu vẫn giữ được nguyên tắc về định danh bất biến và truy vết release.

## 1. Mục tiêu thực hành

Sau khi hoàn thành, người học có thể:

- Tạo hai phiên bản ứng dụng có source revision khác nhau.
- Build và publish hai image riêng vào registry.
- Phân biệt version tag với digest bất biến.
- Gắn source revision và metadata build vào artifact.
- Thu thập SBOM, chữ ký và provenance theo khả năng của toolchain.
- Triển khai artifact vào staging và xác minh đúng digest đang chạy.
- Promotion chính artifact đã kiểm thử sang production mà không build lại.
- Giữ cấu hình môi trường tách khỏi artifact.
- Đối chiếu release identity giữa source, registry, pipeline và runtime.
- Ghi nhận bằng chứng và xử lý khi tag, digest hoặc runtime identity không khớp.

## 2. Tình huống và yêu cầu

Một nhóm phát triển duy trì dịch vụ `catalog-api`. Nhóm cần phát hành hai phiên bản:

- **1.0.0:** phiên bản nền, cung cấp endpoint health và thông tin phiên bản.
- **1.1.0:** bổ sung trường `releaseNote` trong endpoint thông tin, đồng thời cập nhật logic phản hồi.

Hai phiên bản phải được đóng gói riêng. Cả hai được kiểm thử ở staging. Sau khi chọn phiên bản 1.1.0 để phát hành, cùng một digest đã xác minh ở staging phải được triển khai ở production.

Yêu cầu:

1. Không dùng tag làm bằng chứng duy nhất về danh tính artifact.
2. Không build lại image khi promotion từ staging sang production.
3. Cấu hình staging và production có thể khác nhau nhưng không làm thay đổi artifact.
4. Release record phải nối được source commit, pipeline run, artifact digest và môi trường.
5. Chỉ promotion khi kiểm thử và guardrail đạt.
6. Nếu identity không khớp, dừng promotion và điều tra.

Trong bài lab, tên registry, cluster, namespace và credential là giá trị thay thế. Dùng registry và môi trường thử nghiệm được cấp quyền; không dùng production thật nếu chưa có phê duyệt và quy trình vận hành tương ứng.

## 3. Sơ đồ luồng thực hành

~~~mermaid
flowchart TD
    A["Source v1.0.0 / commit A"] --> B["Build image v1.0.0"]
    C["Source v1.1.0 / commit B"] --> D["Build image v1.1.0"]
    B --> E["Registry: digest D1"]
    D --> F["Registry: digest D2"]
    E --> G["Verify metadata, SBOM and signature"]
    F --> G
    G --> H["Deploy candidates to staging"]
    H --> I["Smoke tests and observation"]
    I --> J{"Select release"}
    J -- "1.1.0 passes" --> K["Freeze digest D2"]
    K --> L["Deploy same digest D2 to production"]
    L --> M["Verify runtime image identity"]
    M --> N["Release record and evidence"]
~~~

Mỗi version có một digest riêng. Khi promotion, digest được chọn phải giữ nguyên. ConfigMap, secret reference, replica count, ingress và policy có thể khác giữa staging và production, nhưng các khác biệt này phải được ghi nhận riêng.

## 4. Chuẩn bị workspace và định danh

Chọn các giá trị nhất quán cho bài lab. Ví dụ:

~~~bash
export APP_NAME=catalog-api
export REGISTRY=registry.example.com/team
export IMAGE_REPO=$REGISTRY/$APP_NAME
export NAMESPACE=release-lab
~~~

Các giá trị trên chỉ minh họa. Thay `registry.example.com/team` bằng registry được cấp và xác minh quyền push/pull trước khi build.

Tạo một bảng release identity để ghi lại thông tin trong suốt bài lab:

| Trường | Version 1.0.0 | Version 1.1.0 |
|---|---|---|
| Source commit | commit A | commit B |
| Pipeline run | run A | run B |
| Image tag | 1.0.0 | 1.1.0 |
| Image digest | D1 | D2 |
| SBOM reference | SBOM A | SBOM B |
| Provenance | attestation A | attestation B |
| Staging result | pending | pending |
| Production result | chưa promotion | chưa promotion |

Không tự điền digest giả vào release record cuối cùng. Ghi giá trị thực do registry/build system trả về. Nếu công cụ chưa cung cấp provenance hoặc signature, ghi rõ trạng thái chưa có thay vì đánh dấu pass.

## 5. Tạo source cho phiên bản 1.0.0

Tạo một ứng dụng nhỏ có endpoint health và endpoint metadata. Ví dụ Node.js:

~~~javascript
const http = require("node:http");

const version = process.env.APP_VERSION || "unknown";
const port = Number(process.env.PORT || 8080);

const server = http.createServer((req, res) => {
  if (req.url === "/health") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ status: "ok" }));
    return;
  }

  if (req.url === "/version") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({
      service: "catalog-api",
      version
    }));
    return;
  }

  res.writeHead(404);
  res.end();
});

server.listen(port, "0.0.0.0");
~~~

Tạo package manifest tối thiểu với lệnh start phù hợp runtime Node.js đã chọn. Commit source thành revision A và gắn tag source `v1.0.0` theo quy trình repository.

Ghi nhận commit SHA đầy đủ. Git tag là nhãn thuận tiện, còn commit SHA mới là định danh source revision cụ thể. Nếu tag được di chuyển, SHA vẫn cho biết nội dung commit đã build.

## 6. Tạo source cho phiên bản 1.1.0

Tạo revision tiếp theo, bổ sung trường `releaseNote` cho endpoint `/version`:

~~~javascript
if (req.url === "/version") {
  res.writeHead(200, { "content-type": "application/json" });
  res.end(JSON.stringify({
    service: "catalog-api",
    version,
    releaseNote: "Adds release metadata"
  }));
  return;
}
~~~

Trong ứng dụng thực tế, phần code này nằm trong handler tương ứng thay cho handler phiên bản trước. Commit thay đổi thành revision B và gắn tag source `v1.1.0`.

Xác minh hai revision khác nhau:

~~~bash
git rev-parse v1.0.0^{commit}
git rev-parse v1.1.0^{commit}
git log --oneline -2
~~~

Hai commit phải được lưu trong release record. Không build cả hai version từ cùng một working tree chưa commit hoặc từ branch có thể tiếp tục thay đổi trong lúc pipeline chạy.

## 7. Đóng gói artifact bằng Dockerfile

Một Dockerfile đơn giản có thể dùng chung cho hai source revision:

~~~dockerfile
FROM node:22-alpine

WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev

COPY . .
ARG APP_VERSION
ENV APP_VERSION=$APP_VERSION
ENV PORT=8080

LABEL org.opencontainers.image.title="catalog-api"
LABEL org.opencontainers.image.version=$APP_VERSION

EXPOSE 8080
USER node

CMD ["node", "server.js"]
~~~

Đảm bảo `package-lock.json` được commit để dependency được cài theo lockfile. Trong hệ thống thực tế, nên pin base image theo digest và áp dụng policy cập nhật base image có kiểm soát. Phiên bản Node.js trong ví dụ cần được thay bằng runtime được tổ chức hỗ trợ.

Build argument `APP_VERSION` chỉ dùng để ghi metadata phiên bản trong artifact. Không đưa endpoint production, secret, token hoặc cấu hình riêng môi trường vào image.

## 8. Build và publish hai version

Build/push phiên bản 1.0.0 từ source revision A:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --build-arg APP_VERSION=1.0.0 \
  --label org.opencontainers.image.revision=<COMMIT_A> \
  -t $IMAGE_REPO:1.0.0 \
  --push .
~~~

Build/push phiên bản 1.1.0 từ source revision B:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --build-arg APP_VERSION=1.1.0 \
  --label org.opencontainers.image.revision=<COMMIT_B> \
  -t $IMAGE_REPO:1.1.0 \
  --push .
~~~

Thay `<COMMIT_A>` và `<COMMIT_B>` bằng commit SHA thực. Thực hiện mỗi build từ checkout sạch đúng revision. Nếu pipeline dùng build context khác, ghi lại context và toolchain.

Không giả định hai tag có thể tái sử dụng hoặc tự động bất biến. Registry có thể cho phép tag bị ghi đè. Sau khi push, lấy digest từ registry và lưu vào release record.

Ví dụ dùng công cụ `crane`:

~~~bash
crane digest $IMAGE_REPO:1.0.0
crane digest $IMAGE_REPO:1.1.0
~~~

Hoặc dùng lệnh inspect tương ứng của registry client. Kết quả thường có dạng `sha256:...`. Digest nhận được là định danh nội dung được registry phân phối. Với multi-architecture image index, cần phân biệt digest của manifest index và digest của manifest platform cụ thể; dùng cùng loại digest khi đối chiếu.

## 9. Kiểm tra artifact và bằng chứng nguồn gốc

Với mỗi image, thu thập những bằng chứng được pipeline hỗ trợ:

- Digest từ registry.
- OCI labels gồm tên, version và source revision.
- SBOM gắn với digest.
- Kết quả vulnerability scan và policy evaluation.
- Provenance/attestation mô tả source, builder và tham số build.
- Chữ ký artifact và identity đã ký.
- Pipeline run ID, thời điểm build và builder identity.

SBOM cần tương ứng đúng digest của artifact. Không gắn SBOM của tag cũ vào image mới chỉ vì tag giống nhau. Provenance cần liên kết đến source commit đúng và builder được tin cậy. Chữ ký hợp lệ phải được kiểm tra theo trust policy của tổ chức.

Nếu dùng công cụ ký như Cosign, câu lệnh verify phụ thuộc cách tổ chức cấu hình keyless identity hoặc key-based signing. Dùng policy chính thức của registry và CI; không tự bỏ qua lỗi verify để hoàn tất bài lab. Khi không có signing workflow, ghi rõ bằng chứng còn thiếu và không tuyên bố artifact đã được ký.

## 10. Tạo release manifest dùng digest

Sau khi xác minh, tạo release descriptor cho từng version. Ví dụ:

~~~yaml
service: catalog-api
release: 1.1.0
source:
  commit: "<COMMIT_B>"
  repository: "https://example.invalid/team/catalog-api"
artifact:
  image: "registry.example.com/team/catalog-api"
  tag: "1.1.0"
  digest: "sha256:<DIGEST_B>"
build:
  pipeline_run: "<PIPELINE_RUN_B>"
  sbom: "<SBOM_REFERENCE_B>"
  provenance: "<PROVENANCE_REFERENCE_B>"
~~~

Đây là cấu trúc minh họa. Dùng digest thực và đường dẫn artifact thật trong release record. Deployment manifest nên tham chiếu:

~~~yaml
image: registry.example.com/team/catalog-api@sha256:<DIGEST_B>
~~~

Tag có thể vẫn được ghi trong metadata để dễ đọc, nhưng trường image được triển khai nên pin theo digest. Nếu digest trong release descriptor khác digest lấy từ registry, dừng quy trình và điều tra trước khi deploy.

## 11. Tách cấu hình khỏi artifact

Staging và production thường cần cấu hình khác nhau. Ví dụ, endpoint dependency, replica count, resource request và feature flag có thể khác. Những giá trị này nên được quản lý ở cấu hình môi trường hoặc secret manager.

Ví dụ ConfigMap staging:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-api-config
  namespace: release-lab
data:
  APP_ENV: staging
  CATALOG_BACKEND_URL: http://catalog-backend.staging.svc
~~~

Cấu hình production cần resource và namespace riêng, cùng endpoint backend production. Secret được tham chiếu từ secret manager hoặc Kubernetes Secret được quản lý an toàn; không ghi giá trị bí mật vào manifest mẫu hoặc Git không mã hóa.

Không đưa endpoint hoặc secret vào build argument để tạo image riêng cho từng môi trường. Nếu làm vậy, artifact staging và production sẽ khác nhau và không còn chứng minh được promotion cùng một binary. Cấu hình runtime cần được version hóa riêng để có thể đối chiếu độc lập.

## 12. Triển khai phiên bản 1.0.0 lên staging

Tạo namespace thử nghiệm và apply ConfigMap, Deployment, Service phù hợp. Ví dụ phần Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: release-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: app
          image: registry.example.com/team/catalog-api@sha256:<DIGEST_A>
          ports:
            - containerPort: 8080
          envFrom:
            - configMapRef:
                name: catalog-api-config
          readinessProbe:
            httpGet:
              path: /health
              port: 8080
            initialDelaySeconds: 2
            periodSeconds: 5
~~~

Thay `<DIGEST_A>` bằng digest thực của version 1.0.0. Kiểm tra namespace và context trước khi apply:

~~~bash
kubectl config current-context
kubectl get namespace release-lab
kubectl apply -f staging-config.yaml
kubectl apply -f deployment-v1.yaml
kubectl rollout status deployment/catalog-api -n release-lab --timeout=5m
~~~

Sau rollout, gọi `/health` và `/version` qua đường truy cập staging. Kết quả cần thể hiện version 1.0.0. Lưu thời gian, deployment revision, Pod image và smoke test result.

## 13. Xác minh danh tính version 1.0.0 trên runtime

Kiểm tra image được khai báo trên Deployment:

~~~bash
kubectl get deployment catalog-api -n release-lab \
  -o jsonpath='{.spec.template.spec.containers[?(@.name=="app")].image}'
~~~

Kiểm tra imageID do runtime báo cáo cho các Pod:

~~~bash
kubectl get pods -n release-lab -l app=catalog-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.containerStatuses[0].imageID}{"\n"}{end}'
~~~

Đối chiếu digest của image với release descriptor. Một số runtime hiển thị imageID với prefix hoặc digest platform-specific; cần chuẩn hóa và hiểu loại digest đang so sánh. Không chỉ kiểm tra tag hoặc response version từ ứng dụng, vì metadata ứng dụng có thể sai trong khi image thực tế khác.

Ghi lại:
- Release ID và source commit.
- Registry image digest.
- Deployment image reference.
- Pod imageID.
- Runtime version response.
- Staging config revision.
- Smoke test và rollout result.

## 14. Triển khai và xác minh version 1.1.0 ở staging

Cập nhật manifest staging sang digest D2 đã ghi nhận cho 1.1.0. Giữ cấu hình staging và namespace như trước để phép so sánh version không bị lẫn với thay đổi môi trường.

~~~bash
kubectl apply -f deployment-v2.yaml
kubectl rollout status deployment/catalog-api -n release-lab --timeout=5m
kubectl get deployment catalog-api -n release-lab -o wide
~~~

Chạy các kiểm tra:
- `/health` trả trạng thái khỏe.
- `/version` trả version 1.1.0 và trường `releaseNote`.
- Pod đang chạy đúng digest D2.
- Replica Ready đạt yêu cầu.
- Error rate, latency và restart không vượt guardrail.
- Không có lỗi bất thường trong log hoặc event.

So sánh v1 và v2 ở cùng điều kiện test. Nếu v2 thất bại, giữ lại release record và bằng chứng, không promotion. Nếu cần sửa, tạo source commit và artifact mới; không ghi đè digest đã được kiểm thử.

## 15. Chọn version để promotion

Sau khi cả hai version đã được đóng gói và đánh giá, change owner chọn candidate. Quyết định cần ghi:

- Version được chọn.
- Source commit tương ứng.
- Pipeline run.
- Digest đã kiểm thử ở staging.
- Kết quả test và observation.
- Config revision được dùng.
- Người xác nhận và thời điểm.

Trong ví dụ, chọn version 1.1.0 với digest D2. Từ thời điểm này, release descriptor được đóng băng cho promotion. Nếu source, build, image hoặc tham số build thay đổi, đó là artifact khác và phải được kiểm tra lại.

Không promotion chỉ dựa trên tag `1.1.0`. Hãy lấy digest từ release record đã được xác minh và kiểm tra nó vẫn có trong registry.

## 16. Promotion cùng digest sang production

Triển khai production bằng đúng digest D2 đã chạy ở staging. Không chạy lại lệnh build cho production. Ví dụ manifest production:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: app
          image: registry.example.com/team/catalog-api@sha256:<DIGEST_B>
          ports:
            - containerPort: 8080
          envFrom:
            - configMapRef:
                name: catalog-api-config
~~~

Cấu hình production được quản lý riêng trong namespace và nguồn cấu hình tương ứng. Trước khi apply, kiểm tra target context, namespace, digest và approval theo quy trình tổ chức.

~~~bash
kubectl config current-context
kubectl apply -f production-config.yaml
kubectl apply -f deployment-production.yaml
kubectl rollout status deployment/catalog-api -n production --timeout=10m
~~~

Sau rollout, kiểm tra Deployment image reference và Pod imageID. Digest runtime phải tương ứng với D2. Nếu khác, dừng promotion tiếp theo và điều tra tag resolution, registry mirror, multi-architecture manifest hoặc thay đổi ngoài kế hoạch.

## 17. Đối chiếu danh tính giữa các môi trường

Bảng đối chiếu phải tách danh tính artifact khỏi cấu hình và trạng thái runtime:

| Thuộc tính | Staging | Production | Kỳ vọng |
|---|---|---|---|
| Release | 1.1.0 | 1.1.0 | Giống nhau |
| Source commit | commit B | commit B | Giống nhau |
| Pipeline build run | run B | run B | Cùng nguồn build |
| Artifact digest | D2 | D2 | Giống nhau |
| Config revision | staging config | production config | Có thể khác |
| Namespace/cluster | staging | production | Khác theo môi trường |
| Replica count | 2 | 4 | Theo capacity/policy |
| Runtime imageID | D2 | D2 | Cùng nội dung artifact |
| Verification | staging tests | production smoke/health | Đạt theo gate |

Điều quan trọng là **artifact identity giống nhau trong khi environment configuration có thể khác nhau**. Nếu digest khác, cần xác định vì sao trước khi chấp nhận. Nếu config khác, kiểm tra khác biệt có nằm trong phạm vi được phê duyệt không.

Với registry mirror hoặc copy giữa registry, digest có thể thay đổi nếu nội dung manifest được chuyển đổi hoặc đóng gói lại. Nếu điều đó xảy ra, cần kiểm tra nội dung layer, platform manifest và provenance theo quy trình; không tự coi hai digest khác nhau là cùng artifact.

## 18. Xử lý khi tag và digest không khớp

Giả sử tag `1.1.0` trong registry bị ghi đè sau khi staging đã kiểm thử. Nếu production pull theo tag, production có thể nhận image mới dù tag không đổi.

Quy trình xử lý:
1. Dừng promotion.
2. Ghi nhận digest staging đã chạy.
3. Lấy digest hiện tại của tag từ registry.
4. So sánh với release descriptor và registry audit.
5. Kiểm tra ai hoặc pipeline nào đã push/di chuyển tag.
6. Quarantine artifact không rõ nguồn gốc nếu cần.
7. Khôi phục tag chỉ theo policy; không dùng tag làm định danh triển khai.
8. Triển khai bằng digest đã xác minh, nếu artifact vẫn còn tin cậy.
9. Ghi incident/change record và sửa policy registry để hạn chế overwrite.

Nếu digest staging và digest production khác nhau, không đánh dấu release đồng nhất chỉ vì endpoint `/version` trả cùng chuỗi. Ứng dụng có thể báo version từ biến môi trường hoặc metadata được đóng gói sai. Digest là bằng chứng về nội dung artifact; runtime response là một kiểm tra bổ sung.

## 19. So sánh cấu hình giữa staging và production

Cùng một image có thể hoạt động khác nhau do cấu hình. Do đó, khi so sánh môi trường, cần ghi nhận những khác biệt có chủ đích:

- Environment name và endpoint dependency.
- Resource requests/limits và replica count.
- Feature flags và rollout cohort.
- Timeout, retry và connection pool.
- Ingress, DNS, TLS và network policy.
- Secret reference/version, không ghi secret value.
- Autoscaling, disruption budget và scheduling policy.

Dùng config diff hoặc rendered manifest để kiểm tra khác biệt. Phân biệt:
- Khác biệt dự kiến theo môi trường.
- Khác biệt do drift hoặc thao tác thủ công.
- Khác biệt có thể làm thay đổi hành vi nghiệp vụ.
- Khác biệt bị cấm theo policy.

Không yêu cầu staging và production có cấu hình giống hệt nhau. Cần đảm bảo khác biệt được biết, review và không làm sai lệch kết quả kiểm thử. Ví dụ, staging dùng mock payment provider thì smoke test không chứng minh được production payment integration hoạt động; cần có kiểm tra phù hợp ở môi trường production với giao dịch an toàn.

## 20. Kiểm tra runtime và hành vi sau promotion

Sau khi production rollout hoàn tất, xác minh nhiều lớp:

1. Deployment đã quan sát đúng generation/revision.
2. Tất cả replica theo policy đang Ready/Available.
3. Image reference và Pod imageID tương ứng với digest D2.
4. Endpoint `/version` phản ánh version 1.1.0.
5. Health check và smoke test qua đường truy cập thực tế đạt.
6. Error rate, latency và saturation nằm trong guardrail.
7. Dependency và background worker hoạt động.
8. Không có restart, queue lag hoặc lỗi nghiệp vụ bất thường.
9. Release record lưu config revision và thời điểm thực tế.
10. On-call biết release đang được quan sát và cách dừng/mở rộng.

Không xem rollout completed là bằng chứng đầy đủ cho business success. Với thay đổi ảnh hưởng dữ liệu hoặc giao dịch, bổ sung kiểm tra nghiệp vụ và đối soát theo chu kỳ phù hợp.

## 21. Rollback trong bài lab

Nếu version 1.1.0 gặp lỗi ở staging, có thể triển khai lại digest D1 của version 1.0.0 để kiểm tra cơ chế rollback. Tuy nhiên, trước khi rollback cần xác minh version 1.0.0 tương thích với schema, dữ liệu, message và cấu hình hiện tại.

Trong bài lab đơn giản không có migration phá vỡ, rollback có thể là thay image reference về D1:

~~~yaml
image: registry.example.com/team/catalog-api@sha256:<DIGEST_A>
~~~

Sau đó theo dõi rollout và xác minh runtime imageID tương ứng D1. Không dùng `kubectl rollout undo` như bằng chứng duy nhất về danh tính; kiểm tra image thực tế sau khi rollback.

Nếu release có migration, side effect hoặc thay đổi contract, phải đánh giá khả năng tương thích trước. Khi rollback không an toàn, dùng forward-fix hoặc tắt feature theo kế hoạch. Không đưa một phiên bản cũ vào production chỉ vì nó có tag thấp hơn.

## 22. Tạo release record cuối cùng

Ghi một bản record có thể truy vết từ source đến runtime. Ví dụ:

~~~yaml
release_id: catalog-api-1.1.0
service: catalog-api
source:
  repository: team/catalog-api
  commit: "<COMMIT_B>"
build:
  pipeline_run: "<PIPELINE_RUN_B>"
  builder_identity: "<BUILDER_IDENTITY>"
artifact:
  image: registry.example.com/team/catalog-api
  tag: "1.1.0"
  digest: "sha256:<DIGEST_B>"
  sbom: "<SBOM_REFERENCE_B>"
  provenance: "<PROVENANCE_REFERENCE_B>"
environments:
  staging:
    config_revision: "<STAGING_CONFIG_REV>"
    deployed_digest: "sha256:<DIGEST_B>"
    verification: passed
  production:
    config_revision: "<PRODUCTION_CONFIG_REV>"
    deployed_digest: "sha256:<DIGEST_B>"
    verification: passed
decision:
  promoted_by: "<APPROVER>"
  promoted_at: "<TIMESTAMP>"
~~~

Các placeholder phải được thay bằng giá trị thực. Không đưa secret, token hoặc private key vào record. Nếu một môi trường chưa được promotion, dùng trạng thái pending/blocked thay vì ghi passed.

## 23. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Staging và production cùng tag nhưng khác digest | Tag bị ghi đè hoặc build lại | Pin digest và kiểm tra pipeline history |
| Version endpoint đúng nhưng imageID sai | Metadata ứng dụng không phản ánh artifact thật | Đối chiếu registry digest và runtime imageID |
| Production pull nhầm image | Manifest dùng tag mutable | Chuyển sang digest đã xác minh |
| Digest khác sau registry copy | Manifest/platform conversion hoặc copy không giữ nguyên descriptor | Kiểm tra OCI index, platform manifest và policy |
| SBOM không khớp image | SBOM gắn với tag thay vì digest | Tạo/đính kèm SBOM cho đúng artifact digest |
| Signature verify thất bại | Identity/key hoặc artifact digest không đúng | Dừng promotion và kiểm tra trust policy |
| Staging pass nhưng production fail | Config/dependency/capacity khác nhau | So sánh config revision và runtime conditions |
| Pipeline build lại khi promotion | CI/CD gắn build với từng environment | Tách build stage khỏi deploy/promotion stage |
| Hai version ghi đè tag | Registry cho phép mutable tag | Dùng tag unique, immutability policy và digest |
| Không xác định được ai deploy | Thiếu release ID/actor metadata | Lưu pipeline run, commit, operation và audit |

## 24. Bài tập mở rộng

Sau khi hoàn thành luồng chính, thực hiện các bài tập trong môi trường lab:

**Bài A — Thử nghiệm tag bị di chuyển**

- Ghi digest của tag 1.1.0.
- Trong registry lab, publish một artifact khác dưới tag thử nghiệm có thể ghi đè.
- Quan sát digest thay đổi.
- Chứng minh deployment dùng digest cũ vẫn nhận diện được nội dung đã chọn.
- Ghi lại registry audit và cách ngăn overwrite trong policy.

**Bài B — Cấu hình khác nhau, artifact giống nhau**

- Dùng cùng digest D2 ở hai namespace.
- Thay đổi một giá trị cấu hình không nhạy cảm theo môi trường.
- Xác minh response hoặc log thể hiện môi trường khác nhau nhưng digest không đổi.
- Ghi config revision và diff được phê duyệt.

**Bài C — Mismatch có chủ đích**

- Thay digest trong manifest staging bằng digest khác trong môi trường lab.
- Chạy identity check.
- Xác nhận gate từ chối promotion.
- Khôi phục manifest đúng và lưu bằng chứng.

Không thực hiện bài tập tag overwrite hoặc mismatch trên registry/cluster dùng chung hay production. Chỉ dùng tài nguyên lab được phép và dọn dẹp theo hướng dẫn của môi trường.

## 25. Deliverables cần nộp

Một bài thực hành hoàn chỉnh cần có:

1. Source commit của version 1.0.0 và 1.1.0.
2. Hai image tag và digest thực tế.
3. Pipeline run/build metadata của từng version.
4. SBOM, signature và provenance nếu toolchain hỗ trợ; ghi rõ mục nào chưa có.
5. Manifest staging cho cả hai version.
6. Kết quả rollout và smoke test của từng version.
7. Release descriptor cho candidate được chọn.
8. Manifest production tham chiếu cùng digest đã kiểm thử.
9. Bảng đối chiếu artifact identity giữa staging và production.
10. Config revision và diff theo môi trường.
11. Bằng chứng runtime imageID và version response.
12. Release record cuối cùng và quyết định promotion.
13. Nếu có lỗi: incident/recovery record, hành động và bằng chứng sau phục hồi.

Bằng chứng có thể là pipeline link, registry inspect output, manifest revision, test report, dashboard snapshot và release record. Không nộp secret hoặc log chứa credential.

## 26. Rubric tự đánh giá

| Tiêu chí | Đạt khi |
|---|---|
| Hai source version | Có hai commit khác nhau, truy xuất được |
| Artifact packaging | Hai image được build từ đúng source revision |
| Immutable identity | Digest được lấy từ registry và lưu chính xác |
| Supply-chain evidence | SBOM/provenance/signature được kiểm tra hoặc giới hạn được ghi rõ |
| Staging verification | Cả hai version được triển khai và kiểm thử có bằng chứng |
| Promotion | Production dùng đúng digest đã chọn từ staging, không build lại |
| Environment config | Config khác nhau có chủ đích và được ghi revision |
| Runtime identity | Deployment image reference và Pod imageID được đối chiếu |
| Recovery | Có phương án rollback/forward-fix phù hợp trạng thái dữ liệu |
| Release record | Nối source, build, artifact, config, môi trường và verifier |

Một bài lab chỉ đạt đầy đủ khi có thể chứng minh đường đi của artifact từ commit đến runtime. Ảnh chụp màn hình endpoint version đơn lẻ không đủ nếu thiếu digest và source revision.

## 27. Checklist hoàn tất bài thực hành

- [ ] Hai source revision 1.0.0 và 1.1.0 đã được commit và định danh.
- [ ] Mỗi revision được build từ checkout sạch.
- [ ] Hai artifact được publish với tag riêng.
- [ ] Digest được lấy từ registry và ghi vào release record.
- [ ] Metadata source revision khớp với commit đã chọn.
- [ ] SBOM/provenance/signature được xác minh hoặc giới hạn được ghi rõ.
- [ ] Deployment staging tham chiếu digest, không chỉ tag.
- [ ] Rollout, readiness và smoke test của hai version có bằng chứng.
- [ ] Candidate được chọn và digest được đóng băng trước promotion.
- [ ] Production dùng cùng digest với candidate đã kiểm thử.
- [ ] Production không build lại artifact.
- [ ] Config staging/production được quản lý riêng và có revision.
- [ ] Runtime imageID được đối chiếu với registry digest.
- [ ] Version response, health và metric sau rollout đạt.
- [ ] Có quy trình xử lý khi digest hoặc tag không khớp.
- [ ] Release record nối source, build, artifact, config và runtime.
- [ ] Bằng chứng được lưu mà không chứa secret.

Bài thực hành hoàn tất khi nhóm có thể chỉ ra một digest cụ thể, chứng minh nó được tạo từ commit nào, đã qua kiểm thử nào và đang chạy ở môi trường nào. Hai môi trường có thể dùng cấu hình khác nhau, nhưng nếu mục tiêu là promotion cùng artifact thì digest phải được giữ nguyên. Việc tách build khỏi promotion, pin image theo digest và lưu release record giúp tránh tình trạng staging kiểm thử một nội dung còn production lại chạy nội dung khác dưới cùng một tag.

