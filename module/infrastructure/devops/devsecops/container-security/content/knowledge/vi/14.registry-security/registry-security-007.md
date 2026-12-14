# Quy trình cách ly rồi quảng bá image đã được duyệt

Một image container vừa được build xong **chưa nên được sử dụng ngay trong môi trường vận hành**. Quá trình build có thể đưa vào image thư viện tồn tại lỗ hổng, cấu hình nguy hiểm, dữ liệu nhạy cảm, mã nguồn không được phê duyệt hoặc artifact bị thay thế. Registry không chỉ là nơi lưu file image: nó còn là **điểm kiểm soát việc image nào được phép chuyển từ kết quả build thành phần mềm triển khai**.

Trong mô-đun **DEVSECOPS_CONTAINER_SECURITY**, người học xây dựng tư duy bảo mật container xuyên suốt chuỗi **build → phân phối → chạy workload**: thiết kế image, quét lỗ hổng, tạo SBOM, bảo vệ registry, kiểm soát Linux privileges, quản lý secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Bài thuộc chương **Bảo vệ registry**, tập trung vào quy trình **cách ly image mới (quarantine), đánh giá và phê duyệt, rồi quảng bá (promotion) đúng image đã duyệt**.

Thông điệp trung tâm: **image được duyệt phải được nhận diện bằng digest bất biến, bằng chứng đánh giá có thể kiểm tra, và quyền quảng bá được kiểm soát**. Gắn nhãn `approved` cho một tag có thể thay đổi không đủ để bảo vệ chuỗi cung ứng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt khu vực cách ly (quarantine), registry phát hành và môi trường chạy.
2. Giải thích vì sao cần xét duyệt theo **OCI digest**, không chỉ theo tag như `latest`, `1.0.0` hay `approved`.
3. Thiết kế trạng thái, cổng kiểm soát và phân quyền cho quy trình build → quarantine → scan/SBOM/provenance → approve → promote.
4. Sao chép image đã được duyệt giữa hai repository/registry, kiểm tra digest sau sao chép và quản lý chữ ký, attestation.
5. Thiết lập yêu cầu chỉ được triển khai image từ nguồn phát hành đáng tin cậy vào Kubernetes.
6. Thực hành mô phỏng quarantine và promotion trên hai registry cục bộ; xử lý các tình huống vi phạm và thu hồi.

## 1. Quarantine và promotion giải quyết vấn đề gì?

**Quarantine** là khu vực lưu trữ image **chưa đủ điều kiện phát hành**. Image được đưa vào đây để công cụ tự động và người có thẩm quyền kiểm tra. Quarantine thường là một registry riêng hoặc một repository/namespace có chính sách quyền khác biệt. Tách registry vật lý có thể tăng khả năng cô lập; tách namespace trong cùng registry chỉ có ý nghĩa khi ACL, policy, token và luồng truy cập được thực thi đúng.

**Promotion** là hành động có kiểm soát đưa **đúng nội dung image đã được duyệt** sang repository/registry mà môi trường triển khai được phép pull. Promotion có thể do pipeline thực hiện bằng cách copy OCI manifest và blobs; mục tiêu là không build lại bằng cách mới sau khi duyệt.

| Khía cạnh | Vùng quarantine | Vùng phát hành |
| --- | --- | --- |
| Mục đích | Tiếp nhận và phân tích image ứng viên | Chứa image đủ điều kiện triển khai |
| Trạng thái tin cậy | Chưa được tin cậy; mặc định không cho deploy | Chỉ nhận digest có quyết định duyệt hợp lệ |
| Quyền ghi | Builder/pipeline nhập image với phạm vi hạn chế | Chỉ tài khoản promotion đã qua cổng kiểm soát |
| Quyền đọc | Scanner, reviewer, dịch vụ promotion | Runtime/deployer và người có nhiệm vụ |
| Chính sách | Quét, tạo SBOM, kiểm tra nguồn gốc, ghi nhận lỗi | Immutable tag theo khả năng registry, kiểm chứng digest, chữ ký và audit |
| Vòng đời | Retention ngắn và dọn theo chính sách | Retention theo phát hành, rollback và quy trình thu hồi |

Một image có thể **an toàn cho việc lưu trữ và quét tĩnh** nhưng vẫn **không đủ tin cậy để chạy**. Quarantine không có nghĩa là “chạy image trong môi trường test một cách mặc định”: nếu phải thực thi image không tin cậy, cần sandbox/cluster kiểm thử được cô lập bằng network policy, quyền tối thiểu, giới hạn tài nguyên và không có credential sản xuất.

### Các sai lầm mà quy trình phải ngăn

- Pipeline đẩy image mới trực tiếp vào registry dùng cho production khi chưa quét.
- Scanner quét `repo:1.0` nhưng job promotion lại copy `repo:1.0` sau khi tag đã bị thay đổi.
- Cùng một tag được build lại ở môi trường staging hoặc production, tạo nội dung khác với bản đã được duyệt.
- Người có quyền push có thể tự gắn tag `approved` để vượt qua quá trình phê duyệt.
- Chữ ký hoặc báo cáo SBOM của **digest A** bị dùng để chứng minh cho **digest B**.
- Image đã bị phát hiện có lỗ hổng nghiêm trọng nhưng vẫn có thể được triển khai mới do registry hoặc cluster không có cơ chế thu hồi.

## 2. Định danh image bằng OCI digest

Một tham chiếu image có dạng:

```text
registry.example.com/quarantine/payments:build-8241
registry.example.com/quarantine/payments@sha256:<64-hex-characters>
```

Ở dạng đầu, `build-8241` là **tag**: nó là tên tham chiếu và có thể được cập nhật nếu registry không áp dụng bất biến. Ở dạng sau, `sha256:...` là **content digest** của manifest (hoặc OCI image index), được tính từ byte nội dung. Tham chiếu theo digest cố định artifact mà client yêu cầu.

**Phân biệt các loại digest:**

| Giá trị | Nó định danh điều gì? | Lưu ý khi duyệt |
| --- | --- | --- |
| Git commit SHA | Phiên bản source code | Chưa chứng minh kết quả build an toàn hoặc có thể tái lập |
| SHA-256 của file binary | Byte của một file | Không thay thế digest của OCI manifest |
| OCI manifest digest | Manifest image một nền tảng, cấu hình và layers được manifest tham chiếu | Dùng để pin image một nền tảng |
| OCI image index / manifest list digest | Danh sách manifest cho nhiều kiến trúc | Pin đúng index nếu phát hành image multi-platform |
| Tag như `1.4.2`, `stable` | Tên trỏ đến manifest/index | Phải resolve sang digest rồi xác minh; tag có thể bị sửa |

Ngay cả khi cùng mã nguồn và Dockerfile, build lại có thể tạo image khác vì timestamp, dependency thay đổi, kiến trúc khác hoặc build environment khác. **Không rebuild khi promote** nếu yêu cầu là phát hành đúng image đã duyệt: hãy copy theo digest và kiểm tra ở đích.

> **Định luật thực hành:** Quyết định phê duyệt phải gắn với **digest cụ thể + tập bằng chứng + policy version + thời điểm/hiệu lực**, chứ không gắn với tag trống ngữ cảnh.

## 3. Thiết kế ranh giới và trạng thái tin cậy

```mermaid
flowchart TD
    A["CI build image ứng viên"] --> B["Push vào quarantine"]
    B --> C["Resolve và khóa digest"]
    C --> D["Scan vulnerability / config / secret"]
    D --> E["SBOM + provenance + kiểm tra chữ ký"]
    E --> F{"Policy gate đạt?"}
    F -- "Không" --> X["REJECTED: giữ cách ly, tạo ticket"]
    F -- "Có" --> G["Reviewer / quy trình duyệt"]
    G --> H{"Phê duyệt còn hiệu lực?"}
    H -- "Không" --> X
    H -- "Có" --> I["Copy ĐÚNG digest sang release"]
    I --> J{"Digest đích và bằng chứng hợp lệ?"}
    J -- "Không" --> X
    J -- "Có" --> K["Ghi audit + ký/attest đích nếu cần"]
    K --> L["Admission policy cho phép deploy"]
```

Một trạng thái rõ ràng giúp phân biệt **image tồn tại trong registry** với **image đủ điều kiện chạy**:

| Trạng thái | Ý nghĩa | Được deploy vào production? |
| --- | --- | --- |
| `QUARANTINED` | Image đã được lưu và chờ kiểm tra | Không |
| `SCANNING` | Đang quét/analyze; chưa có quyết định | Không |
| `REJECTED` | Không đạt policy hoặc dữ liệu/bằng chứng không đầy đủ | Không |
| `PENDING_APPROVAL` | Đạt gate tự động, cần thẩm quyền duyệt | Không |
| `APPROVED` | Digest có record phê duyệt còn hiệu lực | Chỉ sau khi đã quảng bá và đáp ứng admission policy |
| `PROMOTED` | Digest đã đến registry phát hành và kiểm tra thành công | Có điều kiện: xác thực chữ ký/attestation, quyền và policy cluster |
| `REVOKED` | Đã bị thu hồi vì sự cố, CVE mới hoặc quyết định vận hành | Chặn triển khai mới; xử lý workload đang chạy riêng |

**Fail closed:** Nếu mất kết nối scanner, không tải được SBOM, thiếu chữ ký, không xác minh được digest, policy engine lỗi hoặc approval hết hạn thì mặc định **không promote**. Thiếu dữ liệu không được chuyển thành “PASS”.

### Mô hình rủi ro cần xét

- **Thay đổi tag trong lúc quét** (*time-of-check/time-of-use*): scan tag trỏ tới A nhưng promote tag trỏ tới B. Giải pháp: resolve tag một lần, scan/copy **theo digest A**, so sánh sau copy.
- **Thay đổi bằng chứng hoặc giả mạo approval:** kẻ có quyền sửa file JSON “approved” trong workspace có thể thay trạng thái. Giải pháp: duy trì decision record tại hệ thống có ACL, audit, chữ ký hoặc kiểm tra nguồn gốc độc lập; tài khoản build không được tự duyệt.
- **Copy chưa đủ dữ liệu:** image multi-platform hoặc OCI referrers (SBOM, chữ ký, attestation) không được copy đầy đủ. Giải pháp: copy image index và tất cả platform cần hỗ trợ; xác minh artifact tham chiếu bằng chính công cụ và backend thực tế.
- **Bỏ qua registry qua đường khác:** workload vẫn pull từ public registry hoặc namespace quarantine. Giải pháp: admission policy, quyền pull, chính sách egress và allowlist registry.
- **Lỗi sau khi phát hành:** image hợp lệ ngày hôm qua có thể chứa CVE mới được công bố hôm nay. Giải pháp: giám sát lại, thu hồi approval và kiểm soát rollout.

## 4. Cổng đánh giá trước khi phê duyệt

Không có một ngưỡng CVE duy nhất phù hợp mọi hệ thống. Đội bảo mật và chủ dịch vụ phải định nghĩa policy có version; dưới đây là **một ví dụ minh họa**, không phải tiêu chuẩn bắt buộc cho mọi tổ chức:

| Cổng | Tiêu chí ví dụ | Bằng chứng cần lưu |
| --- | --- | --- |
| Danh tính nguồn | Build từ repository/branch/workflow được phép, commit rõ ràng | Build provenance/attestation gắn digest |
| Thành phần | Có SBOM tạo từ image theo đúng digest được quét | SBOM CycloneDX hoặc SPDX; subject digest |
| Vulnerability | Không có CRITICAL/HIGH chưa được xử lý, trừ exception được phê duyệt và còn hiệu lực | Kết quả scanner, thời gian DB, phiên bản policy |
| Secret scan | Không phát hiện token, private key, credential hoặc file nội bộ chưa xử lý | Kết quả quét tóm tắt; không lưu lại secret nguyên văn |
| Cấu hình container | Không mang đặc quyền không cần thiết, entrypoint, user và file permission phù hợp | Policy report về image |
| Base image và license | Base image từ nguồn được phép, license và rủi ro pháp lý đã xem xét | Báo cáo dependency/license khi áp dụng |
| Toàn vẹn | Có chữ ký/provenance đúng digest và danh tính builder đáng tin | Kết quả xác minh chữ ký, issuer/identity, trust root |
| Độ mới kết quả | Kết quả scan còn hạn và scanner DB chưa quá cũ | Thời điểm scan và phiên bản database |

Ngoại lệ bảo mật cần có **ID, chủ sở hữu, lý do, phạm vi digest/CVE, thời hạn và người duyệt**. Không xử lý ngoại lệ bằng cách bỏ cả rule `CRITICAL` cho mọi image hoặc xóa lỗi khỏi log.

### Điều cổng đánh giá không tự bảo đảm

- SBOM **liệt kê thành phần**, không chứng minh image không có mã độc.
- Scanner chỉ phát hiện các vấn đề theo phạm vi/dữ liệu nhận diện của nó; **không có phát hiện** không đồng nghĩa **không có rủi ro**.
- Chữ ký chứng minh một chủ thể đã ký **digest**; cần kiểm tra **ai ký, bằng chứng nguồn build nào được tin và chính sách nào cho phép**.
- CVE severity không thay thế phân tích khả năng khai thác, mức tiếp xúc và ngoại lệ có lý do.

## 5. Phân quyền registry và hệ thống approval

Quyền được cấp theo **tài khoản kỹ thuật, repository và thao tác**, không cấp tất cả cho một token CI duy nhất.

| Vai trò | Quarantine | Release registry | Quyền phê duyệt |
| --- | --- | --- | --- |
| Builder CI | Push ứng viên vào namespace của dịch vụ, đọc cần thiết | Không có quyền push | Không |
| Scanner | Pull image đã cách ly, ghi kết quả vào kho bằng chứng | Không push | Không |
| Reviewer / security owner | Đọc bằng chứng, duyệt hoặc từ chối | Không push trực tiếp | Có, theo quy trình |
| Promotion service | Pull **digest được duyệt**, kiểm tra policy | Push/copy đúng đích, phạm vi tối thiểu | Chỉ xác minh quyết định; không tự tạo quyết định |
| Deployer / Kubernetes | Không cần pull quarantine | Pull digest phát hành đã được phép | Không |
| Registry admin | Quản trị ACL/retention | Quản trị policy | Không nên là đường vòng duyệt hàng ngày |

Các ràng buộc thiết kế:

1. **Deny-by-default:** tài khoản môi trường chạy chỉ có credential pull ở registry phát hành; quarantine không nằm trong allowlist deploy.
2. **Không có đường ghi tắt:** cấm người dùng thông thường push trực tiếp vào namespace release. Nếu có break-glass, phải có audit và quy trình xử lý riêng.
3. **Credential ngắn hạn:** ưu tiên token/OIDC có scope phù hợp, lưu trong CI secret store; không đưa credential vào Dockerfile/ARG/ENV, log hay source repository.
4. **Tag immutability và policy chống ghi đè:** bật ở registry phát hành nếu có; vẫn deploy bằng digest vì tag bất biến chỉ ngăn một nhóm lỗi.
5. **Audit:** ghi ai duyệt, digest được duyệt, policy version, lý do ngoại lệ, từ/đến repository, digest sau copy, thời điểm và kết quả.
6. **Tách nhiệm vụ:** người tạo image không thể tự chấp thuận image đó nếu quy trình yêu cầu phê duyệt độc lập.

Nếu chỉ khác namespace nhưng cả builder và runtime đều có quyền đọc/ghi mọi repository trong một registry thì cách ly chỉ là tên gọi; không tạo ra ranh giới an toàn.

## 6. Quy trình triển khai thực tế theo từng bước

Giả sử tổ chức có hai vùng:

```text
quarantine.registry.example.com/team/payments
registry.example.com/release/payments
```

Các tên miền và đường dẫn dưới đây là **minh họa**; hệ thống thực tế cần HTTPS, xác thực, phân quyền và chứng thư tin cậy.

### Bước 1 — Build và chỉ push vào quarantine

CI build image một lần, từ commit đã được xác định:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --provenance=true \
  --sbom=true \
  --tag quarantine.registry.example.com/team/payments:build-8241 \
  --push .
```

Hai tham số `--provenance` và `--sbom` là chức năng có trong Buildx phiên bản hỗ trợ; độ chi tiết và cách lưu attestation phụ thuộc builder, exporter và registry. Không được giả định cứ bật flag là policy về provenance/SBOM đã đạt: cần kiểm chứng **attestation thực sự tồn tại và trỏ đúng digest**.

Sau khi push, resolve digest từ **registry**. Ví dụ với `crane` (của `go-containerregistry`, đã được cấp credential và tin cậy TLS):

```bash
crane digest quarantine.registry.example.com/team/payments:build-8241
```

Giả sử trả về `sha256:<64 hex>`. Pipeline lưu digest trong hệ thống trạng thái/đầu ra đáng tin cậy, và từ đây các lệnh quét, xác minh, quảng bá chỉ dùng tham chiếu:

```text
quarantine.registry.example.com/team/payments@sha256:<64 hex>
```

**Không scan theo tag rồi copy theo tag**: cả hai phải áp dụng cùng digest đã khóa.

### Bước 2 — Quét và tạo bằng chứng

Ví dụ lệnh công cụ thường dùng, chạy trên runner tin cậy có quyền đọc quarantine:

```bash
# IMAGE_REF phải là tham chiếu name@sha256:... đã resolve và được kiểm tra.
# Lưu trong khu vực bảo vệ, không tùy tiện upload báo cáo chứa thông tin nội bộ.
syft "$IMAGE_REF" -o cyclonedx-json=sbom.cdx.json

trivy image \
  --format json --output trivy-report.json \
  --severity CRITICAL,HIGH --exit-code 1 \
  "$IMAGE_REF"
```

Giá trị `IMAGE_REF` ở đây được pipeline nạp từ kết quả khóa digest. Nếu `trivy` trả exit code 1 khi phát hiện vấn đề theo rule, gate phải dừng và không tiếp tục phê duyệt. Nếu scanner gặp **lỗi kết nối hoặc lỗi phân tích**, cũng phải dừng, không coi lỗi đó là PASS. Nên bổ sung quét image misconfiguration, secret, kiểm tra quyền/người dùng và chính sách riêng theo công cụ được tổ chức chọn.

Quy trình cần lưu thời điểm quét, version scanner/database, subject digest, policy version, kết quả và exception. Report và SBOM phải được xử lý như artifact có quyền truy cập, thời hạn lưu giữ và kiểm soát tính toàn vẹn.

### Bước 3 — Xác minh nguồn gốc và người ký

Ví dụ khi tổ chức sử dụng Cosign keyless với danh tính workflow GitHub Actions được cấu hình rõ:

```bash
cosign verify \
  --certificate-identity "https://github.com/example-org/payments/.github/workflows/build.yml@refs/heads/main" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  "$IMAGE_REF"
```

Đây là **một ví dụ định dạng kiểm tra identity**, cần khớp chính xác danh tính mà hệ thống ký thực sự cấp và chính sách trust của tổ chức. Không chỉ kiểm tra lệnh trả exit code 0: người xác minh còn phải kiểm tra **digest được ký, trust root, identity, issuer và attestation/provenance**. Chữ ký image và attestation là bằng chứng riêng; có chữ ký image không tự chứng minh SBOM hoặc scan report hợp lệ.

Nếu dùng khóa ký do tổ chức quản lý, phương thức xác minh/trust root khác với keyless; không được chấp nhận “bất kỳ chữ ký hợp lệ nào” mà không kiểm tra người ký.

### Bước 4 — Phê duyệt digest cùng policy

Một bản ghi phê duyệt **minh họa**:

```json
{
  "subject": "quarantine.registry.example.com/team/payments@sha256:<digest>",
  "decision": "APPROVED",
  "policyVersion": "registry-promotion-v3",
  "buildCommit": "<git-commit>",
  "scanEvidenceId": "<evidence-id>",
  "sbomEvidenceId": "<sbom-id>",
  "provenanceEvidenceId": "<attestation-id>",
  "reviewer": "<approved-reviewer-identity>",
  "approvedAt": "<RFC3339-timestamp>",
  "expiresAt": "<RFC3339-timestamp>",
  "exceptions": []
}
```

Bản ghi này chỉ biểu diễn cấu trúc dữ liệu, **không phải** một cơ chế bảo mật khi được ghi vào file có thể sửa tùy ý. Hệ thống thực tế phải xác thực người duyệt, chống sửa đổi/giả mạo record, lưu audit và kiểm tra trạng thái/hiệu lực ngay tại thời điểm promotion. Nếu đội quy định bắt buộc approval độc lập, builder không được tự ký bản ghi duyệt.

### Bước 5 — Copy theo digest và xác minh ở đích

Quy tắc quan trọng là **copy artifact đã duyệt; không rebuild**. Với hai registry hỗ trợ OCI, có thể dùng `skopeo`:

```bash
# SRC_DIGEST phải là chuỗi sha256:<64-hex> đã được duyệt.
# Không chọn digest bằng cách resolve lại tag sau thời điểm phê duyệt.
SRC_IMAGE="quarantine.registry.example.com/team/payments@$SRC_DIGEST"
DST_IMAGE="registry.example.com/release/payments:release-1.4.2"

skopeo copy \
  --all --preserve-digests \
  "docker://$SRC_IMAGE" \
  "docker://$DST_IMAGE"
```

`--all` nhằm bảo toàn các nền tảng trong image index khi công cụ/registry hỗ trợ; `--preserve-digests` yêu cầu không thay đổi digest trong quá trình copy và có thể khiến lệnh thất bại nếu đích không bảo toàn được nội dung. Nếu công cụ hoặc registry **không** giữ được digest, hãy dừng để điều tra; không tự động gán approval cũ cho digest mới.

Xác minh image ở đích:

```bash
crane digest "$DST_IMAGE"
# Giá trị trả về phải khớp SRC_DIGEST (đúng manifest/index đã phê duyệt).
```

Việc copy image **không bảo đảm** chữ ký Cosign, SBOM, attestation hoặc OCI referrers liên quan cũng đã được copy. Tùy công cụ, dạng lưu chữ ký và registry, phải có bước **copy/xuất bản và xác minh riêng các bằng chứng**. Sau khi đồng bộ đầy đủ, xác minh chữ ký và attestation **trên tham chiếu đích** với chính sách tin cậy tương ứng.

Không phải mọi registry đều chấp nhận đổi namespace mà giữ nguyên mọi thứ: nếu có sự thay đổi manifest/index, cần quy trình xét duyệt lại hoặc quy tắc chuyển đổi được kiểm soát, và tất cả bằng chứng phải khớp digest cuối.

### Bước 6 — Khóa đường deploy bằng admission policy

Kubernetes nên chỉ nhận image từ namespace phát hành và có bằng chứng đáng tin. Thí dụ một Deployment dùng **digest**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payments
  template:
    metadata:
      labels:
        app: payments
    spec:
      containers:
        - name: payments
          image: registry.example.com/release/payments@sha256:<approved-digest>
          ports:
            - containerPort: 8080
```

`<approved-digest>` phải được thay bằng digest thật, chính xác 64 ký tự hex. Bản YAML trên chỉ **pin image**, không phải chính sách admission. Dùng Kyverno, Gatekeeper với cơ chế xác minh chữ ký phù hợp, hoặc admission controller khác để thực thi yêu cầu:

- Registry/repository nằm trong allowlist; cấm tham chiếu quarantine và image từ nguồn tùy ý.
- Image được tham chiếu bằng digest; không dựa vào `latest` hay tag mutable.
- Chữ ký, nguồn build và attestation đáp ứng policy của tổ chức; approval record còn hiệu lực.
- Khi thiếu bằng chứng, controller không hoạt động hoặc việc xác minh lỗi, áp dụng hành vi fail closed đã được thiết kế, nhưng cần xem xét phương án vận hành để tránh chặn toàn bộ workload vì sự cố phụ trợ.

Admission chỉ bảo vệ **lúc tạo/cập nhật workload** theo cấu hình cụ thể; việc thay đổi CVE hoặc thu hồi approval về sau không tự khiến các Pod đang chạy biến mất. Cần workflow tái đánh giá, cảnh báo, rollout và ứng phó sự cố.

## 7. Lab: hai registry cục bộ và promotion theo digest

Lab sử dụng **hai container registry chạy trên localhost**, một nơi cách ly và một nơi phát hành. Đây là mô hình tập luyện, **không chứa credential thật và không đủ thay thế cơ chế approval, RBAC, TLS, scanning hoặc signing của production**.

### 7.1 Chuẩn bị môi trường

Cần Docker daemon/CLI, shell Bash (Linux/macOS hoặc WSL), và `skopeo` có trong `PATH`. Máy cần quyền tải image `registry:2` và `alpine` qua mạng ở lần đầu. Chạy trong thư mục lab riêng và bảo đảm port 5001, 5002 chưa bị sử dụng.

```bash
mkdir -p registry-promotion-lab
cd registry-promotion-lab

# Hai registry HTTP chỉ bind trên loopback host cho lab.
docker run -d --name lab-reg-quarantine \
  -p 127.0.0.1:5001:5000 registry:2

docker run -d --name lab-reg-release \
  -p 127.0.0.1:5002:5000 registry:2
```

Docker daemon thường cho phép registry HTTP chạy trên loopback; nếu môi trường của bạn không cho phép, hãy cấu hình môi trường lab theo tài liệu Docker hoặc dùng registry HTTPS cục bộ có chứng thư đã tin cậy. **Không** tắt xác minh TLS cho registry sản xuất và **không** mở port registry lab ra mạng công cộng.

### 7.2 Tạo và đẩy ứng viên vào quarantine

Trong thư mục lab, tạo Dockerfile chỉ chứa chuỗi minh họa:

```bash
cat > Dockerfile <<'EOF'
FROM alpine:3.23
RUN printf '%s\n' 'promotion-lab-ok' > /result.txt
CMD ["cat", "/result.txt"]
EOF

docker build \
  -t localhost:5001/demo/promotion:candidate-001 \
  .

docker push localhost:5001/demo/promotion:candidate-001
```

Tại bước này **chưa pull/run image vào môi trường release**; image chỉ nằm trong quarantine. Trong hệ thống thật phải chạy quét và kiểm tra nguồn gốc trước approval.

### 7.3 Lấy digest và tạo quyết định duyệt mô phỏng

`skopeo inspect --raw` trả về nội dung manifest/index đúng từ registry. Hash SHA-256 của nội dung raw đó biểu diễn digest tham chiếu (khi registry trả manifest đúng media type và không có lớp biến đổi):

```bash
set -euo pipefail

SRC_TAG="localhost:5001/demo/promotion:candidate-001"
SRC_DIGEST_HASH="$(
  skopeo inspect --tls-verify=false --raw "docker://$SRC_TAG" |
    sha256sum | awk '{print $1}'
)"

printf '%s\n' "Quarantine manifest digest: sha256:$SRC_DIGEST_HASH"
[[ "$SRC_DIGEST_HASH" =~ ^[0-9a-f]{64}$ ]]
```

**Chú ý:** `--tls-verify=false` chỉ dùng với hai registry **HTTP loopback trong lab**. Trong production phải bật xác minh TLS và sử dụng credential an toàn.

Giả lập bước đã xem xét bằng cách ghi lại **digest** được phép chuyển:

```bash
printf 'sha256:%s\n' "$SRC_DIGEST_HASH" > approved-digest.txt
cat approved-digest.txt
```

`approved-digest.txt` chỉ là **minh họa cho giá trị ra quyết định**, không phải approval an toàn: người có quyền sửa file này có thể thay kết quả. Trong pipeline thật, cần record có thẩm quyền, liên kết policy, bằng chứng scan/SBOM/provenance và kiểm tra trước promotion.

### 7.4 Copy đúng digest đã duyệt

Sử dụng digest vừa ghi để dựng tham chiếu nguồn, không copy tag ứng viên:

```bash
set -euo pipefail
APPROVED_DIGEST="$(cat approved-digest.txt)"
if [[ ! "$APPROVED_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]; then
  printf '%s\n' 'Invalid digest format' >&2
  exit 1
fi

SRC="docker://localhost:5001/demo/promotion@$APPROVED_DIGEST"
DST="docker://localhost:5002/demo/promotion:release-001"

skopeo copy --all --preserve-digests \
  --src-tls-verify=false \
  --dest-tls-verify=false \
  "$SRC" "$DST"
```

**Kỳ vọng:** skopeo copy thành công. Nếu thất bại do digest không thể bảo toàn, đó là dấu hiệu cần kiểm tra; không tắt `--preserve-digests` rồi tuyên bố bản đích đã được duyệt.

### 7.5 Xác nhận digest đích trùng bản được duyệt

```bash
set -euo pipefail

DST_DIGEST_HASH="$(
  skopeo inspect --tls-verify=false --raw \
    docker://localhost:5002/demo/promotion:release-001 |
    sha256sum | awk '{print $1}'
)"

test "sha256:$DST_DIGEST_HASH" = "$(cat approved-digest.txt)"
printf '%s\n' 'PASS: promoted manifest digest matches approved digest'
```

Từ đây mới thử pull/run bản phát hành trong lab:

```bash
docker pull localhost:5002/demo/promotion:release-001
docker run --rm localhost:5002/demo/promotion:release-001
```

**Kết quả mong đợi:** container in `promotion-lab-ok`. Điều quan trọng là **manifest đích khớp digest được duyệt**, còn việc chạy được chỉ chứng minh hành vi của ví dụ này, không thay thế quét lỗ hổng hoặc kiểm tra an toàn.

### 7.6 Bài kiểm tra âm tính: tag đổi thì không được duyệt theo tag

Giả sử một phiên build khác ghi đè tag `candidate-001` với nội dung khác sau khi approval đã được ghi. Khi đó:

```bash
CURRENT_TAG_HASH="$(
  skopeo inspect --tls-verify=false --raw \
    docker://localhost:5001/demo/promotion:candidate-001 |
    sha256sum | awk '{print $1}'
)"

if [ "sha256:$CURRENT_TAG_HASH" != "$(cat approved-digest.txt)" ]; then
  printf '%s\n' 'BLOCK: candidate tag changed since approval'
else
  printf '%s\n' 'Tag still points to approved digest'
fi
```

Lab không cần chủ động ghi đè tag để minh họa ý tưởng. Trong thực tế, bất kỳ sai khác nào giữa **tag hiện tại** và **digest đã duyệt** phải được xử lý bằng cách dùng digest đã duyệt hoặc dừng, không tự cập nhật approval cho tag mới. Việc so sánh tag này chỉ để phát hiện drift; lệnh `skopeo copy` ở bước 7.4 **luôn dùng digest đã lưu**.

### 7.7 Dọn tài nguyên lab

Sau khi hoàn thành, dọn đúng hai container registry **được tạo trong lab** (nếu đang chạy và không dùng cho mục đích khác):

```bash
docker rm -f lab-reg-quarantine lab-reg-release
```

Xóa các file `Dockerfile` và `approved-digest.txt` trong thư mục lab khi không còn cần; quản lý image và Docker cache theo chính sách máy đang dùng. **Không** áp dụng thao tác xóa toàn bộ registry/cache cho môi trường dùng chung hoặc production.

## 8. Ví dụ CI với bước kiểm soát approval

Một pipeline tốt phải tách quyền **build/quarantine**, **đánh giá**, và **promote**. Ví dụ sơ đồ cấu hình GitHub Actions dưới đây diễn đạt ý tưởng kiểm soát; các script `ci/...` là **hook tổ chức cần tự triển khai**, không phải lệnh có sẵn của Docker:

```yaml
name: Review and promote container
on:
  workflow_dispatch:
    inputs:
      candidate_digest:
        description: "Digest candidate (sha256:...)"
        required: true
        type: string

permissions:
  contents: read

jobs:
  review:
    runs-on: ubuntu-latest
    outputs:
      approved_digest: ${{ steps.gate.outputs.approved_digest }}
    steps:
      - uses: actions/checkout@v4
      - name: Check scans, provenance and approval record
        id: gate
        env:
          CANDIDATE_DIGEST: ${{ inputs.candidate_digest }}
        run: |
          set -euo pipefail
          # Script phải xác minh digest, evidence, identity, policy và expiration.
          ./ci/verify-and-record-approval.sh "$CANDIDATE_DIGEST"

  promote:
    needs: review
    runs-on: ubuntu-latest
    environment: release-approval
    steps:
      - uses: actions/checkout@v4
      - name: Reverify decision and promote by digest
        env:
          APPROVED_DIGEST: ${{ needs.review.outputs.approved_digest }}
        run: |
          set -euo pipefail
          # Script phải xác minh lại approval ngay trước promotion,
          # dùng registry credential riêng, copy theo digest,
          # kiểm tra digest đích, chữ ký/attestation và lưu audit.
          ./ci/promote-verified-digest.sh "$APPROVED_DIGEST"
```

Điều kiện để ví dụ trở thành một kiểm soát bảo mật thực sự:

- **Required reviewers** phải được cấu hình trong GitHub Actions Environment `release-approval` nếu cần phê duyệt thủ công. Chỉ ghi `environment: ...` trong YAML không tự tạo cơ chế phê duyệt.
- Sau khi xác minh thành công, `verify-and-record-approval.sh` cần ghi đúng dòng `approved_digest=sha256:...` vào file do biến môi trường `GITHUB_OUTPUT` chỉ định. Nếu không làm bước này, output `steps.gate.outputs.approved_digest` sẽ rỗng và job promote phải thất bại.
- Bước review không có quyền push release; token/quyền push release chỉ được cấp có điều kiện cho job promote. Những script phải **kiểm tra và thất bại khi không hợp lệ**, không được in credential.
- Dữ liệu đầu vào `candidate_digest` do người dùng nhập phải được **xác thực định dạng, repository cho phép và quyền truy cập**. Không được để đầu vào điều khiển tùy ý tên registry, câu lệnh shell hay đích phát hành.
- Reviewer/record phê duyệt phải nằm ngoài tầm sửa của job build không đáng tin; trong CI cần đánh giá quyền của PR, fork, workflow và action bên thứ ba.
- Có thể pin các GitHub Actions bằng SHA commit đã thẩm định và sử dụng OIDC/token ngắn hạn theo chính sách tổ chức.
- Quy trình promotion phải kiểm tra lại digest/approval để tránh khoảng trống thời gian giữa review và phát hành.

Ở môi trường production cần thay các hook minh họa bằng script/service đã kiểm thử và áp dụng policy engine, registry ACL, audit thật. Không chép ví dụ rồi cho rằng pipeline đã có cổng bảo mật hoạt động.

## 9. Image đã được quảng bá nhưng bị phát hiện có rủi ro

Promotion không tạo quyền deploy vĩnh viễn. Khi có CVE nghiêm trọng mới, thông tin secret leak hoặc kết quả điều tra cho thấy image không đáng tin:

1. **Định danh chính xác digest** bị ảnh hưởng, các tag trỏ tới nó, image index/platform liên quan và nơi đã được sao chép/replicate.
2. **Đổi trạng thái approval thành REVOKED** hoặc trạng thái thu hồi tương đương tại hệ thống quyết định tin cậy; cập nhật danh sách từ chối/chính sách admission để chặn deploy mới.
3. **Xác định workload đang chạy:** truy vấn Kubernetes deployment/Pod theo image digest; admission policy không tự sửa những Pod đã chạy.
4. **Đánh giá phạm vi sự cố:** tra audit pull, rollout, quyền registry, artifact logs, chứng cứ scan; nếu có credential lộ phải thu hồi và xoay.
5. **Chuẩn bị image thay thế:** rebuild từ nguồn và dependency đã sửa, quay lại quarantine, quét/duyệt/quảng bá đúng quy trình.
6. **Rollout hoặc rollback có kiểm soát:** triển khai digest đã được xác minh là an toàn theo mức độ khẩn cấp; xác nhận workload và cảnh báo runtime.
7. **Xử lý lưu trữ:** hạn chế quyền truy cập image bị thu hồi, cân nhắc retention phục vụ pháp chứng, và thực hiện xóa/garbage collection theo chính sách. Xóa tag chưa chắc xóa blob hoặc bản mirror.
8. **Ghi nhận hậu kiểm:** nguyên nhân, timeline, quyết định exception, cải tiến policy và cơ chế cảnh báo.

**Không dùng việc xóa image trong registry làm biện pháp ứng phó duy nhất**: Pod có thể vẫn chạy với image cache sẵn; cluster có thể kéo từ mirror, và các bản sao/backup còn tồn tại.

## 10. Những lỗi triển khai thường gặp

| Hiện tượng | Nguyên nhân hay gặp | Cách khắc phục |
| --- | --- | --- |
| Scanner PASS nhưng production chạy image khác | Scan theo tag, tag bị đổi trước lúc copy | Lưu và dùng digest xuyên suốt scan → approve → copy → deploy |
| Có approval nhưng vẫn không được promote | Record hết hạn, không xác minh được identity, thiếu bằng chứng | Xác minh policy/version và subject digest; tạo lại bằng chứng nếu cần |
| Copy đa kiến trúc thiếu nền tảng | Chỉ copy manifest một nền tảng, bỏ index | Dùng công cụ hỗ trợ `--all`/index và kiểm tra đủ platform |
| Image copy thành công nhưng Cosign verify thất bại | Chữ ký/attestation không được chuyển sang đích, identity/trust root sai | Đồng bộ/xuất bản bằng chứng tương ứng, kiểm tra chữ ký tại đích |
| Digest đích khác digest nguồn | Registry/công cụ chuyển đổi manifest hoặc nén lại | Dừng promotion; điều tra transformation; không tự chuyển approval |
| Pipeline vẫn push trực tiếp vào release | ACL quá rộng hoặc token CI dùng chung | Tách tài khoản, thu hồi quyền push của builder, bật audit |
| Pod vẫn pull image quarantine | Không có allowlist/admission policy hoặc credential quá rộng | Chặn nguồn tại cluster và thu hẹp quyền pull |
| CVE mới nhưng bản release vẫn được chọn | Không có cơ chế tái đánh giá hoặc thu hồi | Rescan theo lịch/sự kiện; revoke digest và cập nhật rollout policy |
| Xóa tag nhưng dung lượng không giảm | Manifest/blob còn được tham chiếu, retention/GC khác nhau | Theo dõi references và chạy registry GC theo quy trình được hỗ trợ |

## 11. Checklist đưa vào dự án

- [ ] Có ranh giới quarantine/release với ACL thực thi được; runtime không thể pull trực tiếp từ quarantine.
- [ ] Builder chỉ có quyền push ứng viên vào namespace được chỉ định, không có quyền push release.
- [ ] Quá trình scan luôn nhận tham chiếu `name@sha256:...` đã resolve; kết quả và policy gắn với **đúng digest**.
- [ ] Có SBOM, kết quả vulnerability/secret/config scan, provenance và các bằng chứng được yêu cầu.
- [ ] Scan lỗi hoặc thiếu bằng chứng thì chặn; exception có reviewer, lý do, thời hạn và phạm vi rõ.
- [ ] Approval record được bảo vệ khỏi giả mạo, có version chính sách, danh tính người duyệt và audit.
- [ ] Promotion **copy theo digest**, không rebuild; image multi-platform được copy đủ nền tảng.
- [ ] Digest tại release khớp digest được duyệt; khi không bảo toàn được digest thì dừng/đánh giá lại.
- [ ] Đã xác minh chữ ký, attestation và SBOM tương ứng ở đích; không mặc định chúng tự đi theo image.
- [ ] Tag release có chính sách immutable nếu registry hỗ trợ; deployment vẫn pin digest.
- [ ] Kubernetes có admission policy/allowlist kiểm tra registry, digest, provenance, chữ ký và approval.
- [ ] Có quy trình revoke/rescan, xử lý Pod đang chạy, rollback và xóa theo retention/GC.
- [ ] Credential registry ít quyền, ngắn hạn; không xuất hiện trong Dockerfile, log hoặc artifact công khai.
- [ ] Có kiểm tra tự động cho tình huống tag bị đổi, scanner lỗi, approval hết hạn và digest copy khác nhau.

## 12. Câu hỏi kiểm tra

1. Vì sao cùng một tag `payments:1.4.2` không chứng minh image được deploy là bản đã quét?
2. Quarantine có thể nằm trong cùng registry với release không? Những ranh giới nào phải được thực thi?
3. Nếu image có SBOM và chữ ký hợp lệ nhưng người ký không thuộc trust policy, có thể phê duyệt không?
4. Tại sao copy image theo digest chưa bảo đảm chữ ký/SBOM/attestation đã đi theo?
5. Khi dùng image multi-platform, cần duyệt và kiểm tra digest ở cấp nào?
6. Nếu registry copy biến đổi manifest và digest đổi, quy trình phải xử lý ra sao?
7. Vì sao đánh dấu image `REVOKED` không tự làm các Pod đang chạy ngừng sử dụng nó?
8. Trong lab, bước nào đại diện cho approval thực sự và bước nào chỉ là mô phỏng? Cần bổ sung gì để dùng cho production?

**Ghi nhớ:** Để quảng bá image một cách an toàn, hãy **cách ly ứng viên, xác minh bằng chứng, duyệt theo digest, copy nguyên vẹn nội dung đã duyệt, kiểm tra ở registry đích và chỉ cho phép triển khai từ nguồn phát hành đáng tin**. Chính sách registry, chữ ký/SBOM/provenance, admission policy của Kubernetes và cơ chế thu hồi cần phối hợp thành một chuỗi kiểm soát liên tục; bất kỳ mắt xích thiếu kiểm chứng nào cũng có thể khiến image chưa được duyệt lọt vào môi trường vận hành.
