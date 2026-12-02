# Quản lý Helm chart và phân biệt kho Helm với artifact OCI

> **Chương:** Định dạng mở rộng  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Phạm vi:** Đóng gói, lưu trữ, proxy, chia sẻ và phát hành Helm chart bằng Helm repository truyền thống và OCI registry trong Sonatype Nexus Repository; tích hợp Helm CLI, Kubernetes CI/CD, provenance, digest, quyền, retention và xử lý sự cố. Tên repository, URL và chart trong ví dụ là giả định.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích Helm chart là package triển khai Kubernetes, gồm Chart.yaml, values, templates, dependencies và metadata.
2. Phân biệt **Helm repository truyền thống** (index.yaml + chart archive .tgz) với **OCI registry** (manifest, config và layer descriptors).
3. Chọn đúng Nexus recipe và URL cho từng mô hình.
4. Tạo Helm hosted, proxy, group; nắm giới hạn phiên bản, đặc biệt Helm group có từ Nexus 3.92.
5. Đóng gói, upload, index, tìm và cài chart bằng Helm CLI.
6. Đăng nhập và push/pull chart theo OCI khi Nexus hỗ trợ OCI repository phù hợp.
7. Quản lý version, provenance/signature, digest, dependencies, promotion, rollback và retention.
8. Kiểm tra quyền, cache, nguồn chart và lỗi khi chuyển từ Helm repository sang OCI.

**Thông điệp cốt lõi:** Helm chart là artifact triển khai. Helm repository truyền thống phân phối chart archive qua HTTP và metadata index; OCI registry phân phối chart như một OCI artifact qua Distribution API. Hai mô hình chung mục đích lưu/chia sẻ chart nhưng khác giao thức, cách định danh, URL, metadata và client workflow.

## 2. Helm chart là gì?

Helm là package manager cho Kubernetes. Một chart mô tả ứng dụng bằng template và giá trị cấu hình. Helm render template thành Kubernetes manifest rồi cài/upgrade release trong cluster.

Cấu trúc chart mẫu:

```text
billing-api/
├── Chart.yaml
├── values.yaml
├── values.schema.json
├── charts/
│   └── (dependency archives, nếu vendored)
├── templates/
│   ├── deployment.yaml
│   ├── service.yaml
│   ├── ingress.yaml
│   ├── serviceaccount.yaml
│   ├── _helpers.tpl
│   └── NOTES.txt
├── crds/
└── README.md
```

| Thành phần | Vai trò |
|---|---|
| Chart.yaml | Tên chart, version, appVersion, dependencies và metadata |
| values.yaml | Giá trị cấu hình mặc định |
| values.schema.json | Kiểm tra cấu trúc và kiểu dữ liệu values |
| templates/ | Mẫu sinh Deployment, Service, ConfigMap, Ingress... |
| charts/ | Dependencies được vendored/đóng gói |
| crds/ | CustomResourceDefinition với quy tắc xử lý riêng của Helm |
| README.md | Hướng dẫn người dùng chart |
| Chart archive .tgz | Package được đóng gói để upload/install |
| index.yaml | Catalog của Helm repository truyền thống |
| Provenance .prov | Bằng chứng xác minh chart theo cơ chế Helm provenance |

Chart version và application version khác nhau:
- `version`: version của chính chart, dùng xác định package phát hành.
- `appVersion`: version phần mềm mà chart triển khai; là metadata, không tự quyết định chart package version.

Ví dụ Chart.yaml:

```yaml
apiVersion: v2
name: billing-api
description: Helm chart for Acme Billing API
type: application
version: 1.4.2
appVersion: "2026.11.30"
kubeVersion: ">=1.28.0-0"
maintainers:
  - name: Platform Engineering
dependencies:
  - name: redis
    version: "20.6.1"
    repository: "https://charts.example.internal/repository/helm-group/"
```

Dependency repository cần phù hợp với mô hình đang dùng. Nếu dependency dùng OCI, trường repository có OCI reference theo cú pháp Helm; không đưa URL đầy đủ cả basename/version vào trường repository.

## 3. Hai mô hình phân phối chart

### 3.1. Helm repository truyền thống

Helm repository truyền thống là HTTP(S) endpoint phục vụ chart archives và file `index.yaml`. Index liệt kê chart name, version, URL package và metadata.

Layout logic:

```text
helm-repo/
├── index.yaml
├── billing-api-1.4.2.tgz
├── billing-api-1.4.1.tgz
├── platform-common-2.3.0.tgz
└── platform-common-2.2.0.tgz
```

Client thường:
1. Thêm repository bằng `helm repo add`.
2. Cập nhật index local bằng `helm repo update`.
3. Tìm chart bằng `helm search repo`.
4. Download/install chart theo tên và version.

Nexus Helm format hỗ trợ hosted, proxy và group. Hosted phù hợp chart nội bộ; proxy cache chart upstream; group cung cấp một URL hợp nhất. Helm group repository có từ **Nexus Repository 3.92.0**. Từ Nexus **3.71.0**, component upload vào Helm repository chỉ được thực hiện ở **root repository**; không dựa vào thư mục lồng nhau để publish. [Sonatype: Helm Repositories](https://help.sonatype.com/en/helm-repositories.html)

### 3.2. Chart trong OCI registry

Helm OCI dùng registry triển khai OCI Distribution Specification để lưu chart package. Chart được lưu như OCI artifact; chart name/version được ánh xạ vào repository/tag theo quy tắc Helm.

OCI support trong Helm v3 được bật mặc định từ **Helm 3.8.0**. Với OCI, lệnh dùng prefix `oci://`; Helm suy ra basename từ chart name và tag từ chart version. [Helm: Use OCI-based registries](https://helm.sh/docs/v3/topics/registries/)

Ví dụ:
- Registry host: `nexus.example.internal`
- Namespace: `helm-charts`
- Chart: `billing-api`
- Chart version: `1.4.2`

```text
oci://nexus.example.internal/helm-charts/billing-api
```

Push archive `billing-api-1.4.2.tgz` vào namespace OCI trên; Helm suy chart basename/tag từ Chart.yaml. Không thêm chart name và tag vào đích lệnh `helm push`.

### 3.3. So sánh nhanh

| Khía cạnh | Helm repository truyền thống | Helm chart trong OCI |
|---|---|---|
| Giao thức | HTTP(S) + Helm repository API/index | OCI Distribution API |
| Catalog | index.yaml | Registry manifests/tags và descriptors |
| Package | .tgz chart archive | .tgz được đóng gói thành OCI artifact/layer |
| URL client | https://host/repository/helm-group/ | oci://host/namespace/chart |
| Thêm nguồn | helm repo add | helm registry login, dùng OCI reference |
| Cập nhật catalog | helm repo update | Truy vấn registry; không dùng index.yaml |
| Version | Entry trong index.yaml | Helm version thành OCI tag |
| Provenance | .tgz.prov truyền thống | Có thể upload .prov thành layer của OCI manifest |
| Digest | Thường kiểm archive hash/provenance | Digest OCI manifest/artifact |

Không đổi cú pháp URL tùy tiện. Helm repo dùng https URL thường có path Nexus /repository/<repo>/; OCI reference bắt đầu bằng oci:// và dùng registry host/namespace/chart. Chọn sai endpoint dễ dẫn tới 404, unauthorized hoặc unsupported media type.

## 4. Kiến trúc Helm repositories trong Nexus

### 4.1. Hosted

Helm hosted lưu chart do tổ chức phát hành và là nguồn phân phối nội bộ. Ví dụ:
- `helm-hosted` cho chart do Platform team duy trì.
- `helm-approved` cho chart bên thứ ba đã review và mirror nội bộ (nếu cần governance riêng).

Hosted không có remote upstream. Publisher upload chart package và provenance file (nếu có) vào đúng root endpoint. Nexus hỗ trợ upload Helm provenance file dạng `.tgz.prov` cùng chart theo tài liệu Helm repository.

### 4.2. Proxy

Helm proxy cache chart từ remote Helm repository. Ví dụ remote URL có thể là chart repository do vendor/partner công bố. Nexus fetch chart và metadata khi client truy cập.

Sonatype đưa ví dụ proxy NVIDIA NIM Helm repository:
- Repository name ví dụ `nvidia-helm`.
- Remote Storage URL `https://helm.ngc.nvidia.com/nvidia`.
- HTTP authentication token lấy từ NGC API key; username `$oauthtoken` và password là API token.

Proxy tới upstream cần auth phải lưu credential trong cấu hình Nexus/secret mechanism được hỗ trợ. Không nhúng API key vào Git hay command history.

**Giới hạn cần kiểm tra:** Helm repository proxy truyền thống không đồng nghĩa Nexus có thể proxy mọi OCI Helm source qua `oci://`. Sonatype từng ghi nhận giới hạn Helm OCI proxy trong một bài support tháng 6/2026; native OCI repository được bổ sung từ Nexus 3.94.0. Vì vậy hãy kiểm tra đúng version/recipe và tài liệu OCI hiện hành của instance. Không nhập `oci://...` vào Remote Storage URL của Helm proxy truyền thống rồi giả định sẽ hoạt động. [Sonatype Support: Helm OCI Proxy Repositories](https://support.sonatype.com/hc/en-us/articles/23985867143955-Support-for-Nexus-Repository-3-and-Helm-OCI-Proxy-Repositories)

### 4.3. Group

Helm group ghép hosted, proxy và group member theo thứ tự, rồi cung cấp một URL cho consumer. Tính năng có từ **Nexus 3.92.0**.

Ví dụ:

```text
helm-group
  1. helm-hosted
  2. helm-approved
  3. vendor-helm-proxy
```

Group giúp developer dùng một repository URL, CI/CD không cần biết chart nằm trong hosted hay proxy và quản trị member order/quyền ở một endpoint. Nếu chart name/version trùng giữa member, member order có thể ảnh hưởng kết quả. Không thêm proxy mới vào group production khi chưa review nguồn và nội dung.

### 4.4. Helm format khác OCI format trong Nexus

Cần nhận diện hai lựa chọn:

1. **Helm repository recipe:** format Helm với hosted/proxy và group (group từ 3.92). Dùng Helm repository API, index.yaml và URL kiểu `/repository/helm-group/`.
2. **OCI repository recipe:** format OCI mới, giới thiệu từ **Nexus 3.94.0**, hỗ trợ hosted/proxy/group cho container images và các OCI artifacts như Helm charts, SBOM, signatures và attestations. Dùng OCI-compatible clients theo tính năng phiên bản/edition.

Tài liệu OCI hiện hành nói Nexus có thể host/proxy/group Helm charts qua OCI; bài support về Helm OCI proxy ghi nhận giới hạn ở các triển khai/phiên bản trước đó. Vì thế:
- Xác nhận Nexus có OCI format (3.94.0+).
- Kiểm tra version/edition/license/recipe và OCI proxy capability thực tế.
- Test push, pull và proxy bằng chart test trước khi chuyển workload.
- Không đổi Helm repo đang chạy sang OCI chỉ bằng cách sửa URL client.
- Có thể vận hành hai mô hình song song, nhưng phải ghi rõ endpoint và workflow.

Tham khảo [Sonatype: OCI Repositories](https://help.sonatype.com/en/oci-repositories.html) và [Nexus Repository 3.94 release notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-94-0-release-notes.html).

## 5. Tạo Helm hosted, proxy và group qua giao diện

### 5.1. Tạo Helm hosted

**Nexus One UI:**
1. Đăng nhập bằng tài khoản có quyền quản trị repository.
2. Mở **Settings → Repositories**.
3. Chọn **Create Repository**.
4. Chọn Format **Helm**, Type **Hosted**.
5. Đặt Name, ví dụ `helm-hosted`.
6. Chọn Blob Store phù hợp capacity và backup policy.
7. Bật Online và xem các field bổ sung theo phiên bản.
8. Chọn Create Repository, mở lại detail và xác minh URL/type/status.

**Classic UI:**
1. Mở **Settings → Repository → Repositories**.
2. Chọn Create repository.
3. Chọn recipe `helm (hosted)`.
4. Nhập Repository Name và Blob Store.
5. Cấu hình field phù hợp rồi tạo repository.

Nexus docs hướng dẫn upload chart/provenance vào root Helm hosted repository. [Create a Helm Repository](https://help.sonatype.com/en/create-a-helm-repository.html)

### 5.2. Tạo Helm proxy

1. Chọn Create Repository.
2. Chọn Format Helm, Type Proxy.
3. Đặt tên, ví dụ `vendor-helm-proxy`.
4. Điền Remote Storage URL theo tài liệu upstream.
5. Nếu upstream cần auth, cấu hình credential an toàn ở proxy.
6. Chọn Blob Store, Online và cache policy.
7. Save, mở details và xác minh URL/remote status.

Với NVIDIA NIM, Sonatype hướng dẫn Remote Storage URL `https://helm.ngc.nvidia.com/nvidia` và NGC API key cho HTTP auth. Endpoint vendor khác cần đúng URL của vendor; không mặc định mọi chart source đều anonymous.

### 5.3. Tạo Helm group

Yêu cầu Nexus **3.92.0+** cho Helm group.

1. Mở Create Repository.
2. Chọn Format Helm, Type Group.
3. Đặt tên `helm-group`.
4. Chọn Blob Store nếu form yêu cầu.
5. Thêm member theo thứ tự mong muốn.
6. Save và xác minh member order/URL.

Classic UI chọn recipe `helm (group)`. Group không tạo một bản chart riêng của mọi member; nó cung cấp endpoint đọc hợp nhất.

### 5.4. Tạo OCI repository

Nếu muốn lưu chart theo OCI:
1. Xác nhận Nexus version có OCI repository format (từ 3.94.0).
2. Chọn Create Repository, Format **OCI**, sau đó Hosted/Proxy/Group theo use case.
3. Thiết lập blob store, online, remote endpoint cho proxy và policy.
4. Tạo repository và kiểm tra OCI endpoint/routing.
5. Dùng Helm OCI client để push/pull chart test.

Không chọn Docker recipe chỉ vì OCI liên quan container images. Nexus có OCI repository format riêng từ 3.94.0. Kiểm tra Helm OCI proxy capability trên đúng release/edition trước khi đưa vào production.

## 6. Đóng gói và publish chart vào Helm hosted

### 6.1. Lint và dependency

```bash
helm lint ./billing-api
helm dependency update ./billing-api
helm lint ./billing-api
```

`helm dependency update` tải dependency theo Chart.yaml và cập nhật Chart.lock. Trong release build, có thể dùng workflow lock/pin nghiêm ngặt và `helm dependency build` để dựng dependency đã khóa.

```bash
helm dependency build ./billing-api
```

Không để dependency range quá rộng mà không lưu Chart.lock và nguồn package. Dependency upstream thay đổi có thể làm kết quả render khác.

### 6.2. Package chart

```bash
helm package ./billing-api --destination ./dist
```

Kết quả ví dụ:

```text
dist/billing-api-1.4.2.tgz
```

Lưu SHA-256, source commit và build ID của archive.

### 6.3. Thêm Helm repository vào client

Giả sử Nexus Helm hosted URL:

```text
https://nexus.example.internal/repository/helm-hosted/
```

Thêm repo bằng account có quyền đọc:

```bash
helm repo add acme-hosted \
  https://nexus.example.internal/repository/helm-hosted/ \
  --username "$NEXUS_HELM_USER" \
  --password "$NEXUS_HELM_READ_TOKEN"

helm repo update
helm repo list
```

Trong automation, inject secret từ secret store, hạn chế echo/log. Một số môi trường dùng token/service account hoặc auth flow khác; xác minh Nexus realm/token đang cấu hình.

### 6.4. Upload chart

Helm HTTP repository truyền thống không dùng lệnh `helm push` built-in dành cho OCI. Với Nexus Helm hosted, có thể upload bằng UI hoặc component upload/API được Sonatype hỗ trợ.

Quy trình UI:
1. Mở Browse hoặc Upload Components của `helm-hosted`.
2. Chọn chart archive `billing-api-1.4.2.tgz`.
3. Thêm provenance file `billing-api-1.4.2.tgz.prov` nếu dùng.
4. Upload ở root Helm repository.
5. Kiểm tra chart có trong index và tải được qua client.

Không PUT file trực tiếp vào blob store filesystem. Nếu dùng REST upload, lấy đúng endpoint/field trong API Reference của Nexus version; không giả định Maven component upload tự nhận Helm archive.

### 6.5. Tìm và cài chart

```bash
helm search repo acme-hosted/billing-api --versions

helm install billing-prod \
  acme-hosted/billing-api \
  --version 1.4.2 \
  --namespace billing \
  --create-namespace
```

Tải chart để review:

```bash
helm pull acme-hosted/billing-api --version 1.4.2
helm show values acme-hosted/billing-api --version 1.4.2
```

Helm repo index local cần cập nhật bằng `helm repo update` khi có chart mới. Nếu version mới chưa hiện, kiểm tra Browse, repository URL, index metadata và cache client trước khi xóa package.

## 7. Publish và pull chart qua OCI

### 7.1. Điều kiện

- Nexus cần OCI repository hỗ trợ Helm artifact theo version/edition.
- OCI repository format được giới thiệu trong Nexus **3.94.0**.
- Helm client nên là **3.8.0+** để OCI support bật mặc định.
- Registry host/namespace/repository, auth và permission phải đúng.
- Helm dùng chart version làm registry tag; không dùng tag latest theo cú pháp OCI.
- OCI basename phải khớp chart name trong Chart.yaml. [Helm OCI docs](https://helm.sh/docs/v3/topics/registries/)

### 7.2. Login

```bash
helm registry login nexus.example.internal \
  --username "$NEXUS_HELM_USER" \
  --password "$NEXUS_HELM_TOKEN"
```

Host chỉ gồm registry hostname, có thể kèm port, **không** gồm scheme hoặc path. Không đưa `oci://` vào lệnh login. Trong pipeline, dùng secret store và password stdin nếu CLI hỗ trợ để tránh lộ token.

### 7.3. Package và push

```bash
helm package ./billing-api --destination ./dist

helm push ./dist/billing-api-1.4.2.tgz \
  oci://nexus.example.internal/helm-charts
```

Helm suy chart basename `billing-api` và tag `1.4.2` từ Chart.yaml. Đích `oci://` chỉ tới registry/namespace, không thêm chart name và tag. Một số registry cần namespace được tạo trước; xác nhận cấu hình Nexus.

Nếu provenance file `.prov` nằm cạnh archive `.tgz`, Helm có thể upload nó như layer bổ sung trong OCI chart manifest. [Helm OCI docs](https://helm.sh/docs/v3/topics/registries/)

### 7.4. Pull và install

```bash
helm pull \
  oci://nexus.example.internal/helm-charts/billing-api \
  --version 1.4.2
```

Install:

```bash
helm install billing-prod \
  oci://nexus.example.internal/helm-charts/billing-api \
  --version 1.4.2 \
  --namespace billing \
  --create-namespace
```

Không dùng `helm repo add` cho OCI reference. Dùng `helm registry login` rồi pull/install trực tiếp bằng `oci://` reference.

### 7.5. Digest và toàn vẹn

`helm push` có thể hiển thị digest OCI manifest. Ghi digest trong release record và xác minh bằng registry/tool tương thích. Digest OCI xác định manifest bytes; chart version/tag cung cấp tên dễ đọc. Giữ chart archive hash, manifest digest, provenance/signature và source commit.

Không nhầm:
- SHA-256 của file .tgz.
- Digest OCI manifest.
- Digest OCI config/layer.
- Helm chart version/tag.

Đây là các object/hash khác nhau. Khi audit, ghi loại digest cùng giá trị.

## 8. Provenance, chữ ký và supply chain

Helm truyền thống có provenance file .prov, có thể xác minh bằng Helm với keyring/public key phù hợp. Quy trình:

1. Build chart từ source commit cố định.
2. Tạo provenance/signature theo key management tổ chức.
3. Upload .tgz và .tgz.prov vào hosted.
4. Cấp trusted public key/keyring cho consumer.
5. Cài chart với verification phù hợp.
6. Lưu signer identity, key ID, package checksum và CI build ID.

Với OCI, có thể dùng signature/attestation tool tương thích như Cosign khi Nexus OCI implementation/edition hỗ trợ referrers tương ứng. Không đồng nhất .prov truyền thống với OCI signature; ghi rõ verifier/tool và subject digest.

Nexus 3.94 OCI support mô tả OCI 1.1 Referrers API để lưu supply chain metadata như signature, SBOM và attestation liên quan artifact. Kiểm tra tính năng và entitlement instance trước khi áp dụng. [Sonatype: OCI Repositories](https://help.sonatype.com/en/oci-repositories.html)

## 9. Dependencies, values và secrets

### 9.1. Dependencies

Helm dependency có thể trỏ tới Helm repository truyền thống:

```yaml
dependencies:
  - name: redis
    version: "20.6.1"
    repository: "https://nexus.example.internal/repository/helm-group/"
```

Với OCI chart dependency:

```yaml
dependencies:
  - name: redis
    version: "20.6.1"
    repository: "oci://nexus.example.internal/helm-charts"
```

Chọn kiểu phù hợp với repository đã triển khai. Không trộn URL truyền thống và OCI reference. Commit Chart.lock và kiểm tra dependency resolution từ runner sạch.

### 9.2. Values và secrets

- Không đặt password, token, private key hoặc production secret trong values.yaml.
- Dùng secret manager, Kubernetes Secret theo quy trình bảo mật hoặc integration được tổ chức hỗ trợ.
- Không lưu secret trong chart archive, provenance metadata hay CI artifact.
- Tách values theo môi trường và review diff khi đổi chart.
- Values schema giúp phát hiện sai kiểu hoặc field thiếu.

Kiểm tra render:

```bash
helm template billing-prod \
  ./billing-api \
  --namespace billing \
  --values values-prod.yaml
```

Có thể dùng dry-run phù hợp với cluster/permission. Không render secret vào CI log.

## 10. Versioning, promotion và rollback

### 10.1. Chart version

Dùng SemVer chart version và tăng version khi template/values interface thay đổi. appVersion ghi version ứng dụng, không thay chart version. Không phát hành lại cùng chart name/version với nội dung khác.

Ví dụ:
- Chart billing-api version 1.4.2, appVersion 2026.11.30.
- Thay template: tăng chart version 1.4.3.
- Image app mới nhưng chart interface không đổi: quy trình release quyết định có cần chart version mới hay chỉ values/image tag; release record phải nêu rõ artifact được kiểm thử.

### 10.2. Promotion

Helm hosted/proxy/group không tự tạo release approval workflow hoàn chỉnh. Có thể dùng:
- `helm-candidate` hosted cho chart chưa duyệt.
- `helm-prod` hosted cho chart được duyệt.
- `helm-prod-group` group chỉ expose member production.
- CI gate kiểm tra chart, policy và provenance trước upload/promote.

Với OCI, push chart vào namespace candidate rồi expose/publish sang production theo phương thức đã test. Ưu tiên promote cùng chart bytes/digest; không package lại từ source khác sau QA.

### 10.3. Rollback

Helm release rollback và artifact rollback là hai lớp:
- `helm rollback` quay trạng thái release Kubernetes về revision cũ nếu release history còn.
- Pull/install chart version cũ từ Nexus là lấy deployment package cũ.
- Rollback chart không bảo đảm container image cũ còn tồn tại.
- Giữ chart, provenance, dependencies và image digests trong retention.
- Trước khi xóa version, kiểm tra release đang chạy, rollback window và nhu cầu tái cài.

Xem history:

```bash
helm history billing-prod --namespace billing
```

Rollback revision minh họa:

```bash
helm rollback billing-prod 4 --namespace billing
```

Revision 4 chỉ là ví dụ; chọn revision đã xác nhận. Sau rollback, kiểm tra workload và image digest runtime.

## 11. Phân quyền và vận hành an toàn

| Vai trò | Helm hosted | Helm proxy | Helm group |
|---|---|---|---|
| Chart publisher CI | add/read đúng hosted | Không cần ghi | Readback test |
| Developer/consumer | Read nếu cần direct | Read nếu cần direct | Read/browse |
| Platform admin | Quản trị repo/role | Quản trị remote/cache | Quản trị member/order |
| Release approver | Phê duyệt quy trình | Review upstream | Quyết định expose |

Nguyên tắc:
- Service account riêng cho publisher.
- Reader chỉ có quyền đọc repo/group cần thiết.
- Hạn chế delete/edit/admin.
- Credential trong CI secret store.
- Bảo vệ CA/TLS và kiểm tra token realm.
- Không cấp publish production cho mọi developer.
- Review member order và remote URL như thay đổi supply chain.

## 12. REST API, upload và inventory

Nexus có REST API và API Reference/Swagger trên từng instance; schema thay đổi theo version/format. Trước khi automation:

1. Mở API Reference của instance.
2. Tìm Helm repository create/config endpoints.
3. Kiểm tra repository list/details, component/assets API và upload support.
4. Dùng đúng content type/field dành cho Helm.
5. Phân trang inventory nếu có continuation token.
6. Không suy ra API upload Helm từ Maven/npm endpoint.
7. Không thao tác trực tiếp blob store để thay cho component upload.

Với Helm repository, upload qua UI/API theo hướng dẫn version. Với OCI, dùng Helm OCI client hoặc OCI Distribution-compatible API; không upload archive vào endpoint Helm truyền thống rồi kỳ vọng tự thành OCI artifact.

## 13. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| helm repo add thành công nhưng search rỗng | Sai root path hoặc index chưa có chart | Mở URL index, kiểm tra Browse và repo update |
| Upload chart nhưng client không thấy version | Index/metadata chưa refresh hoặc cache client cũ | helm repo update, kiểm tra index và hosted |
| Upload vào subfolder lỗi | Root repository upload restriction từ Nexus 3.71 | Upload root endpoint |
| Không tạo Helm group | Nexus thấp hơn 3.92 hoặc recipe/edition không phù hợp | Kiểm tra version và create UI |
| OCI login 401 | Token/realm/hostname sai | Host chỉ gồm hostname[:port], kiểm tra auth |
| helm push báo chart name mismatch | OCI basename không khớp Chart.yaml name | Kiểm tra metadata và đích namespace |
| helm push báo tag/version sai | OCI tag dùng chart SemVer version | Kiểm tra Chart.yaml version |
| OCI pull 404 | Sai namespace/chart/version hoặc OCI repo không phù hợp | Inspect reference, repo type/version/routing |
| OCI Helm proxy không hoạt động | Giới hạn version/recipe hoặc proxy OCI chưa hỗ trợ | Kiểm tra capability và Sonatype support |
| Dependency update fail | Chart URL/auth/version mismatch | Kiểm tra dependencies, Chart.lock, credentials |
| Install thành công nhưng Pod lỗi | Values/render/image/Kubernetes issue | helm template, helm status, events |
| Provenance verify fail | Sai key, archive changed hoặc verifier sai | So hash, signer và package |
| Rollback thất bại | Chart/image cũ đã bị dọn | Kiểm tra history, retention và backup |
| Download chậm | Proxy upstream/egress/cache miss | Remote status, cache age, network, logs |

Không phản ứng bằng cách xóa cả repository hoặc disable auth. Xác định lỗi nằm ở index, archive, OCI manifest, auth, dependency, Kubernetes render hay image runtime.

## 14. Runbook release chart

### Trước khi publish

```text
Nexus version / edition: ___________________________________
Helm client version: _______________________________________
Repository model: Helm format / OCI format
Hosted repository / OCI namespace: _________________________
Consumer group / OCI endpoint: _____________________________
Chart name / chart version / appVersion: ___________________
Source commit / CI run ID: _________________________________
Chart dependencies / Chart.lock: ___________________________
Image references + digests in values: ______________________
Lint/template/test result: _________________________________
Chart archive SHA-256 / OCI manifest digest: _______________
Provenance/signature / signer: _____________________________
Publisher identity / upload timestamp: _____________________
Approval identity / timestamp: _____________________________
Consumer readback/install test: ____________________________
Retention / rollback chart version: ________________________
Owner / next review: _______________________________________
```

### Sau publish

1. Kiểm tra component/asset ở đúng hosted hoặc OCI repository.
2. Đọc lại chart bằng consumer account qua endpoint chính thức.
3. Kiểm tra chart version và provenance/digest.
4. Chạy lint/template hoặc install cluster test.
5. Kiểm tra dependencies, image reference và values.
6. Ghi release note, source commit và approval.
7. Giữ chart/image dependencies trong rollback window.
8. Theo dõi lỗi download, auth, group member và blob capacity.

## 15. Lab: Helm hosted/proxy/group và OCI

**Mục tiêu:** publish chart nội bộ và để team consume từ một endpoint.

### Phần A — Helm repository truyền thống

1. Xác nhận Nexus version có Helm format và Helm group nếu cần (group cần 3.92+).
2. Tạo `helm-hosted`.
3. Tạo proxy tới một vendor Helm repository test có thể truy cập.
4. Tạo `helm-group` với hosted trước proxy.
5. Chạy `helm create billing-api`, cập nhật Chart.yaml version `0.1.0`.
6. Chạy `helm lint` và `helm package`.
7. Upload chart .tgz vào root của helm-hosted.
8. helm repo add group URL, helm repo update, helm search repo.
9. helm install vào namespace test hoặc helm template để kiểm chứng.

### Phần B — Provenance và version

1. Tạo provenance bằng key lab theo Helm tooling đã cấu hình.
2. Upload .tgz cùng .tgz.prov.
3. Kiểm tra consumer xác minh được chart với trusted key đã cấp.
4. Thay template, tăng chart version và publish release mới.
5. Xác minh không ghi đè cùng version.

### Phần C — OCI nếu Nexus hỗ trợ

1. Xác nhận Nexus 3.94.0+ và OCI repository recipe/capability hỗ trợ Helm.
2. Tạo OCI hosted.
3. helm registry login bằng registry host.
4. helm push archive .tgz tới namespace OCI.
5. Ghi digest trả về.
6. helm pull/install theo OCI reference/version hoặc digest nếu client/registry hỗ trợ.
7. Nếu cần proxy, test OCI proxy theo feature status; không dùng Helm proxy recipe với oci:// khi capability chưa được hỗ trợ.

### Phần D — So sánh

Lập bảng:
- URL/endpoint.
- Metadata/catalog (index.yaml hoặc OCI manifest/tags).
- Upload command/API.
- Authentication.
- Version/digest.
- Proxy/group feature có trong Nexus version nào.
- Pull/install result.
- Rollback và retention.

## 16. Câu hỏi tự kiểm tra

1. Helm chart khác Kubernetes manifest thuần ở đâu?
2. Chart version và appVersion có ý nghĩa gì?
3. Helm repository truyền thống dùng file index nào?
4. OCI registry lưu chart qua những object nào?
5. Vì sao không dùng helm repo add cho OCI chart?
6. helm registry login nhận hostname thế nào và vì sao không thêm path?
7. Vì sao đích helm push OCI không chứa chart basename/tag?
8. Tại sao Chart.yaml name/version phải khớp OCI reference?
9. Helm group repository có từ Nexus version nào?
10. Từ Nexus 3.71, vì sao upload chart phải ở root repository?
11. Hosted, proxy và group phục vụ ba luồng nào?
12. Vì sao không giả định Helm OCI proxy được hỗ trợ chỉ vì Nexus có Docker proxy?
13. .tgz.prov dùng để làm gì? Khác OCI signature/attestation ra sao?
14. Vì sao Chart.lock cần lưu trong source và dùng khi build release?
15. Chart rollback có bảo đảm image container cũ vẫn tồn tại không?
16. Cần lưu trường nào để tái lập chart release?
17. Phân biệt lỗi index.yaml, OCI manifest và Kubernetes render như thế nào?
18. Khi nào nên dùng Helm format truyền thống, khi nào chọn OCI?

## 17. Tài liệu chính thức

1. [Sonatype — Helm Repositories](https://help.sonatype.com/en/helm-repositories.html) — hosted/proxy/group và Helm group từ 3.92.
2. [Sonatype — Create a Helm Repository](https://help.sonatype.com/en/create-a-helm-repository.html) — tạo Helm hosted, group và proxy NVIDIA NIM.
3. [Sonatype — OCI Repositories](https://help.sonatype.com/en/oci-repositories.html) — OCI format mới từ Nexus 3.94, hosted/proxy/group và supply-chain metadata.
4. [Sonatype — Nexus Repository 3.94.0–3.94.4 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-94-0-release-notes.html) — native OCI repository support.
5. [Sonatype Support — Helm OCI Proxy Repositories](https://support.sonatype.com/hc/en-us/articles/23985867143955-Support-for-Nexus-Repository-3-and-Helm-OCI-Proxy-Repositories) — giới hạn được ghi nhận cho OCI Helm proxy.
6. [Helm — Use OCI-based registries](https://helm.sh/docs/v3/topics/registries/) — login, push, pull, tag/version mapping và provenance layer.
7. [Helm — Chart Repository Guide](https://helm.sh/docs/v3/topics/chart_repository/) — index.yaml và workflow truyền thống.
8. [Helm — Provenance and Integrity](https://helm.sh/docs/topics/provenance/) — ký và xác minh chart archive.
9. [OCI Distribution Specification](https://specs.opencontainers.org/distribution-spec/) — registry API và artifact distribution.
10. [Kubernetes — Install Tools](https://kubernetes.io/docs/tasks/tools/) — công cụ Helm trong hệ sinh thái Kubernetes.

> **Tiêu chí hoàn thành:** người vận hành tạo Helm hosted/proxy/group hoặc OCI repository theo đúng Nexus version; publish chart có version/provenance; consumer đọc qua endpoint tương ứng; hiểu index.yaml khác OCI manifest/digest; và có release record, permission, retention, kiểm thử cùng phương án rollback.
