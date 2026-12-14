# Tag bất biến và kiểm soát thay thế image

> **Chương:** Bảo vệ registry  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Bối cảnh:** Container security không dừng ở việc thiết kế Dockerfile, quét lỗ hổng, tạo SBOM hoặc ký image. Sau khi một artifact đạt cổng bảo mật, registry phải ngăn việc **thay nội dung của bản phát hành bằng một image khác** mà người triển khai không nhận biết. Bài này xây dựng cơ chế quản lý tag, digest, quyền push, quy trình promote và xác minh image khi chạy trên Kubernetes.

## Mục tiêu học tập

Sau khi học xong, người học có thể:

1. Phân biệt **tag (tên tham chiếu có thể thay đổi)**, **manifest digest** và **OCI image index digest**; mô tả chính xác điều gì xảy ra khi một tag được gán cho image khác.
2. Giải thích **tag immutability** ngăn kiểu thay thế nào, không ngăn kiểu nào; phân biệt chính sách chống overwrite với chống xóa, retention, chữ ký và quyền truy cập registry.
3. Thiết kế quy trình publish/promote image không tái sử dụng tag release, dùng digest để quét SBOM/CVE, ký, duyệt và triển khai; loại bỏ lỗi *time-of-check/time-of-use* (TOCTOU).
4. Thực hành tại **registry cục bộ tạm thời** để quan sát tag mutable, manifest digest trước/sau push và tác dụng của pull theo digest, không cần credential thật.
5. Kiểm tra cơ chế tag bất biến trên Harbor/Amazon ECR, kiểm chứng bằng chứng thay thế thất bại, theo dõi audit và xử lý tình huống registry bị ghi đè hoặc tag release bị xóa.
6. Đối chiếu digest được phê duyệt với Deployment/Pod thực chạy, đặc biệt khi image đa kiến trúc và Kubernetes có cache/pull policy.

**Phạm vi và an toàn:** Các ví dụ dùng repository giả `registry.example.invalid` hoặc `localhost:5000`. Không thực hiện ghi đè lên tag, repository hoặc dịch vụ production. Những thao tác tạo chính sách ở cloud/Harbor chỉ áp dụng trong môi trường sandbox được phê duyệt; bài lab tự chạy `registry:2` không có xác thực nên chỉ bind vào loopback, không đưa ra mạng.

## 1. Vấn đề: cùng một tag, hai nội dung khác nhau

Hãy tưởng tượng pipeline build image có tag `orders-api:1.7.0`:

1. 09:00: CI build image **A**, scan CVE/SBOM, kiểm tra chữ ký và ghi `orders-api:1.7.0` lên registry.
2. 09:15: Bộ phận bảo mật duyệt image A.
3. 09:30: Một job bị lỗi hoặc tài khoản có quyền push ghi image **B** lên đúng tag `orders-api:1.7.0`.
4. 10:00: Kubernetes tạo Pod mới từ `orders-api:1.7.0`; một node tải image B, node khác có thể vẫn dùng bản đã cache là A.

Trong toàn bộ quá trình, file triển khai có thể vẫn ghi **cùng một tag**. Nếu hệ thống kiểm soát chỉ so sánh `:1.7.0`, nó không nhận ra code chạy đã thay đổi.

~~~mermaid
sequenceDiagram
    participant CI as Pipeline CI
    participant R as Registry mutable
    participant S as Security gate
    participant K as Kubernetes
    CI->>R: Push image A với tag v1.7.0
    R-->>CI: v1.7.0 -> digest A
    S->>R: Kiểm tra A, PASS
    CI->>R: Push image B với cùng tag v1.7.0
    R-->>CI: v1.7.0 -> digest B
    K->>R: Pull v1.7.0
    R-->>K: Trả về B (khác artifact đã duyệt)
~~~

Đây không chỉ là lỗi triển khai nhầm phiên bản. Khi kẻ tấn công có quyền push vào registry hoặc token CI bị lộ, tag mutable có thể cho phép thay artifact đã được quét/ký bằng artifact không đạt chính sách mà vẫn giữ tên release cũ.

**Mục tiêu bảo vệ:** Artifact đã phê duyệt phải có **danh tính bất biến**, trạng thái tag release không thể bị thay thế trái phép, và nền tảng triển khai phải sử dụng đúng danh tính đó.

## 2. Tag, digest và image index — ba khái niệm không được đánh đồng

### 2.1. Tag là tên tham chiếu

Ví dụ:

~~~text
registry.example.invalid/team/orders-api:1.7.0
    repository: registry.example.invalid/team/orders-api
    tag:        1.7.0
~~~

Tag là tên dễ nhớ. Trong nhiều registry, tag **có thể** được tạo lại, cập nhật hoặc chuyển từ artifact A sang artifact B theo quyền người dùng và policy của repository. Tag `:latest` cũng chỉ là một tên thông thường, không phải cơ chế bảo đảm artifact là “mới nhất, an toàn nhất”.

**Không có quy tắc phổ quát rằng mọi registry tự động cấm overwrite tag có dạng semver.** Phải bật hoặc xác nhận chính sách immutability của sản phẩm.

### 2.2. Digest là định danh theo nội dung

Một tham chiếu theo digest:

~~~text
registry.example.invalid/team/orders-api@sha256:<64_KY_TU_HEX>
~~~

`sha256:...` xác định nội dung manifest hoặc image index tương ứng với digest đó. Nếu bytes đối tượng thay đổi thì digest thay đổi. Kẻ tấn công không thể âm thầm tạo nội dung khác với **cùng digest hợp lệ** mà vượt qua kiểm tra toàn vẹn mật mã; tuy vậy digest **không tự khẳng định** ai xây image, có CVE không hoặc image có thể vẫn được tải mãi mãi không.

**Lưu ý:** Digest của manifest/index **khác** image config digest (nhiều công cụ hiển thị bằng trường `.Id`), khác hash của layer và khác hash của SBOM file. Khi so sánh phải biết đang so cùng một loại đối tượng.

### 2.3. Với image đa kiến trúc, tag có thể trỏ tới index

~~~mermaid
flowchart TB
    T["team/orders-api:1.7.0<br/>tag"] --> I["Index digest I<br/>linux/amd64 + linux/arm64"]
    I --> M1["Manifest digest A<br/>linux/amd64"]
    I --> M2["Manifest digest B<br/>linux/arm64"]
    M1 --> L1["Config và layers amd64"]
    M2 --> L2["Config và layers arm64"]
    I -. "có thể có" .-> AT["Descriptor attestation<br/>unknown/unknown"]
~~~

Tag release cho image đa nền tảng thường nên được khóa đến **root index digest**. Runtime trên AMD64 và ARM64 chọn manifest phù hợp từ index đó. Nếu chỉ quét, ký hoặc pin leaf manifest AMD64 nhưng tuyên bố “đã bảo vệ cả release”, ARM64 vẫn có thể chưa được kiểm tra. Descriptor dữ liệu attestation `unknown/unknown` không được nhầm với kiến trúc thực thi.

Một số tag trỏ thẳng tới **manifest đơn**, không có index. Do đó kiểm tra media type hoặc nội dung thực tế từ registry trước khi dùng script mặc định `.manifests[]`.

### 2.4. Hai cơ chế bổ trợ nhau

| Cơ chế | Bảo đảm chính | **Không** bảo đảm |
| --- | --- | --- |
| **Tag bất biến trên registry** | Registry từ chối gán lại một tag được bảo vệ cho artifact khác theo policy | Image không có CVE, người có quyền quản trị không thể đổi policy, artifact không bị xóa theo mọi hệ thống |
| **Pin image bằng digest** | Kubelet/engine yêu cầu đúng artifact mà digest chỉ định, không theo tag trôi | Đối tượng luôn còn trong registry, nguồn gốc image đáng tin hoặc tag không bị đổi |
| **Chữ ký/attestation với digest subject** | Xác minh tuyên bố đã ký gắn với digest cụ thể và danh tính signer được chấp nhận | Scanner đầy đủ/không false negative, registry không bị mất dữ liệu |
| **Quyền tối thiểu cho push/delete/policy** | Giảm khả năng tài khoản bị lạm dụng để thay đổi repository | Không loại bỏ lỗi code, sai cấu hình hoặc tài khoản quản trị bị chiếm |
| **Audit, retention, backup** | Phát hiện và điều tra thay đổi; hỗ trợ giữ hoặc khôi phục artifact | Không thay thế kiểm soát chủ động trước push/deploy |

**Mô hình tốt:** Dùng **cả** tag bất biến cho release, digest để định danh/phê duyệt/deploy, xác thực chữ ký/attestation, IAM chặt chẽ, audit và retention. Không chọn một biện pháp rồi coi các biện pháp còn lại không cần thiết.

## 3. Tag bất biến thực sự ngăn điều gì?

Tag immutability (*bất biến tag*) là chính sách phía registry cấm một tag đã được ghi và thuộc phạm vi bảo vệ bị gắn lại/overwrite bởi một push hay một thao tác tương đương.

### Trạng thái tag được quản trị

~~~mermaid
stateDiagram-v2
    [*] --> Unused: Tag chưa tồn tại
    Unused --> BoundA: Push artifact A -> release-1.7.0
    BoundA --> BoundB: Registry MUTABLE: push B vào tag cũ
    BoundA --> Rejected: Registry IMMUTABLE: push B vào tag cũ
    Rejected --> BoundA: Artifact A vẫn giữ tag cũ
    BoundA --> Removed: Xóa nếu quyền/policy cho phép
    Removed --> Reused: Tái sử dụng tên nếu policy và registry cho phép
~~~

Khi bật immutability, thao tác **thay thế** phải thất bại. Nhưng hành vi **xóa tag**, **xóa manifest**, **đổi rule**, **tắt policy**, **replication**, **garbage collection** và việc **tái sử dụng tên sau khi xóa** phụ thuộc từng registry và quyền. Không suy diễn từ “immutable” rằng artifact được lưu vô hạn.

Ví dụ:

- **Harbor:** Có *project-level tag immutability rules* theo repository/tag. Theo tài liệu Harbor, artifact mang tag được bảo vệ không được bị overwrite hoặc xóa bằng các thao tác mà policy chặn; các tag khác trên cùng artifact có thể có hành vi khác.
- **Amazon ECR:** Chế độ `IMMUTABLE` chặn push một tag đã có trong repository, ví dụ có thể trả lỗi `ImageTagAlreadyExistsException`. ECR cũng cung cấp cấu hình ngoại lệ theo wildcard trên các phiên bản/giao diện được hỗ trợ; danh sách tag áp dụng và quyền xóa image cần kiểm tra riêng.
- **Distribution registry** đơn giản (ví dụ image `registry:2` chạy local): mặc định **không** bảo vệ tag khỏi overwrite; nó rất thích hợp để tái hiện vấn đề nhưng không là ví dụ triển khai an toàn cho production.

### Ba sự thật về vòng đời

1. **Tag immutable không đồng nghĩa artifact immutable vĩnh viễn:** digest vẫn ràng buộc với bytes; nhưng manifest có thể không còn truy xuất được sau các quy trình xóa/GC hoặc do quyền truy cập.
2. **Tag immutable không tự chứng minh artifact đúng:** lần push **đầu tiên** có thể đã là image sai/độc hại; cần cổng xác minh trước khi tag release được tạo.
3. **Tag immutable có phạm vi:** một số repository/tag pattern được bảo vệ, số khác không; quy tắc ngoại lệ và tài khoản có quyền sửa policy là bề mặt tấn công.

## 4. Mô hình đe dọa khi tag có thể bị thay thế

| Tình huống | Điều gì xảy ra? | Hậu quả có thể có | Kiểm soát chính |
| --- | --- | --- | --- |
| Job CI tái dùng `v1.7.0` khi rerun | Tag cũ trỏ tới digest mới | Bản đã duyệt không còn là bản triển khai | Immutable release tags, tag mới cho mỗi artifact, pin digest |
| Token của release bot bị lộ | Kẻ xấu push image khác vào tag tin cậy | Supply-chain compromise | Short-lived credentials, scope push theo repository, MFA cho người, identity CI, immutability |
| Quét image qua tag, deploy qua tag sau đó | Tag đổi giữa scan và deploy (*TOCTOU*) | Code chạy khác code đã quét | Resolve digest sau push, scan/sign/deploy theo cùng digest |
| Tag immutable nhưng vẫn có quyền đổi policy | Người có quyền sửa rule tắt immutability rồi ghi đè | Bypass policy | Phân tách quyền quản trị, approval, policy-as-code, audit/alert |
| Xóa tag hoặc manifest đã duyệt | Deploy mới không pull được image đã pin | Availability/rollback thất bại | Retention, bảo vệ deletion, bản sao DR và kiểm thử restore |
| Promote qua registry khác làm đổi manifest bytes | Digest ở đích khác digest ở nguồn | Chữ ký/scan gắn sai digest | Kiểm tra target digest sau promote, ký/attest lại nếu subject đổi |
| Ký đúng một leaf, phát hành index mới | ARM64/AMD64 khác biệt không được bao phủ | Rủi ro platform bị bỏ sót | Pin root index, map per-platform manifests, verify SBOM từng platform |
| Node dùng cache từ tag cũ | Replica cùng Deployment có image không đồng nhất | Lỗi tính nhất quán, điều tra khó | Deploy digest, kiểm tra Pod imageID và imagePullPolicy |
| Registry bị sửa log hoặc mất audit | Không biết ai thay tag/policy | Điều tra và truy trách nhiệm khó | Audit xuất về nơi độc lập, SIEM, retention/alert |

**Ưu tiên phòng ngừa trước khi push** thay vì hy vọng phát hiện sau khi tag đã bị thay thế; nhưng vẫn cần audit vì người có đặc quyền quản trị hoặc hệ thống replication có thể là nguồn rủi ro.

## 5. Quy trình phát hành và promote an toàn

Không sử dụng một tag như `stable` hoặc `v1.7.0` để đi qua các trạng thái “chưa scan” → “đã scan” → “production” bằng cách liên tục gán tag cho image khác. Thay vào đó:

~~~mermaid
flowchart LR
    C["Commit đã review"] --> B["Build image<br/>candidate digest C"]
    B --> Q["Registry quarantine<br/>quyền đọc giới hạn"]
    Q --> S["Scan CVE/secrets<br/>SBOM & provenance"]
    S --> P{"Gate đạt?<br/>Signer, policy, platform"}
    P -->|Không| STOP["Giữ ở quarantine<br/>không tạo release tag"]
    P -->|Có| PRO["Promote artifact<br/>đến release registry"]
    PRO --> D["Lấy digest đích R<br/>và verify"]
    D --> I["Tạo tag release<br/>IMMUTABLE"]
    I --> SIG["Ký/attest subject R<br/>nếu chưa có"]
    SIG --> K["Deploy repo@sha256:R<br/>đối chiếu runtime"]
~~~

### 5.1. Những quy tắc không được bỏ qua

1. **Build candidate chỉ một lần cho một artifact:** mỗi build có identifier riêng (commit, build number). Rerun tạo artifact/digest mới; không ghi đè tag release đã phát hành.
2. **Ghi digest trước khi scan:** giải quyết tag thành `repository@sha256:...` sau khi push tới quarantine. Dùng cùng digest cho quét lỗ hổng, SBOM, secret scan, policy check và bản ghi phê duyệt.
3. **Không tin vào việc “scan theo tag” rồi “deploy theo tag”:** giữa hai bước tag có thể đổi. Kiểm tra target digest ngay trước việc tạo release, và phát hành/triển khai theo digest.
4. **Promote, không rebuild ngầm:** xây lại “cùng commit” không có nghĩa cho ra cùng bytes. Promote bản đã kiểm tra đến registry release. Nếu copy làm thay đổi manifest/index digest thì phải xem artifact tại đích là đối tượng mới và đối chiếu/đánh giá lại attestation.
5. **Tạo tag release một lần:** policy immutable phải được bật **trước** khi cho release bot ghi tag. Nếu tag đã tồn tại nhưng trỏ digest khác, **FAIL**; không tự delete và push lại.
6. **Ký và xác minh ở đúng subject:** chữ ký/attestation phải gắn với root/leaf digest phù hợp chính sách và danh tính CI đáng tin. Tổ chức phải xác minh lại chữ ký sau promote khi digest đích thay đổi.
7. **Deploy theo digest:** ví dụ `image: registry.example.invalid/team/api@sha256:<digest>`. Tag phiên bản vẫn có ích cho con người, nhưng không được làm nguồn xác định bytes của workload.
8. **Giữ đường rollback:** retention/backup có thể bảo vệ image digest cũ trong phạm vi thời gian cần thiết, bất kể tag release còn hay không.

### 5.2. Mối quan hệ giữa tag, version và promotion

| Tên/định danh | Cách dùng nên có | Tránh |
| --- | --- | --- |
| `build-8721-a1b2c3d` | Candidate độc nhất, chỉ trong repo build/quarantine | Re-push cùng tag cho build mới |
| `v1.7.0` | Release tag immutable gắn một digest đã duyệt | Ghi đè vì lỗi nhỏ; hãy dùng `v1.7.1` |
| `stable` | Có thể là alias mutable trong namespace riêng nếu cần; chỉ dành cho discovery/metadata | Sử dụng làm định danh deploy; ngộ nhận alias luôn trỏ bản đã duyệt |
| `repo@sha256:DIGEST` | Định danh audit, scan, signing, deploy và rollback | Nhầm digest index với config ID/leaf digest |

Nếu tổ chức cần alias mutable `stable` hoặc `prod`, hãy quản lý dưới policy riêng, **không coi đó là release tag bất biến**. Quyền thay alias cần kiểm soát, thay đổi phải được audit và triển khai vẫn pin tới digest đã phê duyệt.

## 6. Lab A — quan sát tag mutable trên registry cục bộ

**Mục tiêu:** Tự chứng minh một tag có thể đổi digest dù tên không đổi, trong khi một digest cũ vẫn trỏ tới nội dung đã được tạo trước đó **nếu artifact còn được lưu**.

**Điều kiện:** Docker Engine/Desktop, Bash (Linux/macOS/WSL/Git Bash), `curl`, `awk`, `tr` và khả năng tải image công khai. Không cần tài khoản cloud. Không chạy lệnh này trên registry chung hoặc production.

> **Cảnh báo lab:** Registry local `registry:2` chạy HTTP **không xác thực**. Chỉ mở trên `127.0.0.1:5000` và **không** dùng image hoặc credential riêng tư. Nếu cổng 5000 đã có dịch vụ hoặc tên container đã tồn tại, không ghi đè/xóa dịch vụ hiện hữu; chọn một lab host/cổng riêng theo quyền của bạn.

### Bước 1. Chạy registry thử nghiệm chỉ trên loopback

~~~bash
set -euo pipefail

# Đảm bảo không có dịch vụ khác ở cổng 5000 trước khi chạy.
# Không mount volume: dữ liệu lab biến mất khi container bị xóa.
docker run -d --rm \
  --name immut-tag-lab-registry \
  -p 127.0.0.1:5000:5000 \
  registry:2

# Lặp lại sau khi container khởi động nếu request đầu còn quá sớm.
curl --fail --silent --show-error http://127.0.0.1:5000/v2/

REPO="localhost:5000/immutability-lab/app"
TAG_REF="$REPO:release"
~~~

`/v2/` phản hồi thành công (thường là `{}`) xác nhận endpoint API. Nếu Docker không thể push HTTP vào loopback trong cấu hình của máy, kiểm tra tài liệu Docker daemon; không tắt TLS hoặc mở insecure registry trên mạng tổ chức chỉ để làm lab.

### Bước 2. Tạo hàm đọc digest theo tag từ registry

API Distribution v2 trả về header `Docker-Content-Digest` khi truy vấn manifest. Cần chỉ định `Accept` cho các media type OCI/Docker khác nhau, nếu không có thể nhận representation khác hoặc lỗi.

~~~bash
tag_digest() {
  curl --fail --silent --show-error --head \
    -H 'Accept: application/vnd.oci.image.index.v1+json,application/vnd.oci.image.manifest.v1+json,application/vnd.docker.distribution.manifest.list.v2+json,application/vnd.docker.distribution.manifest.v2+json' \
    'http://127.0.0.1:5000/v2/immutability-lab/app/manifests/release' |
    tr -d '\r' |
    awk 'tolower($1) == "docker-content-digest:" {print $2; exit}'
}
~~~

**Lưu ý:** Đây là API thử nghiệm cho registry **local HTTP**, không phải mẫu gọi trực tiếp registry production có auth/TLS. Hầu hết registry doanh nghiệp cần cơ chế xác thực riêng. Một số registry dùng chính sách về header/media type; nếu đầu ra rỗng, đọc HTTP status và tài liệu sản phẩm, không suy ra digest không tồn tại.

### Bước 3. Push image A vào tag `release`

~~~bash
# Image công khai, dữ liệu thuần bài tập.
docker pull alpine:3.21
docker tag alpine:3.21 "$TAG_REF"
docker push "$TAG_REF"

FIRST_DIGEST="$(tag_digest)"
[[ "$FIRST_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]] ||
  { echo "FAIL: khong lay duoc FIRST_DIGEST" >&2; exit 1; }

printf 'TAG=%s\nFIRST_DIGEST=%s\n' "$TAG_REF" "$FIRST_DIGEST"
~~~

**Kỳ vọng:** Tag `release` ban đầu dẫn đến manifest digest A. Digest lấy từ registry sau push là bằng chứng thực tế; không dùng hash đoán từ Dockerfile, Git commit hoặc file tar.

### Bước 4. Push image B vào **cùng tag**, không đổi tên

~~~bash
docker pull busybox:1.36
docker tag busybox:1.36 "$TAG_REF"
docker push "$TAG_REF"

SECOND_DIGEST="$(tag_digest)"
[[ "$SECOND_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]] ||
  { echo "FAIL: khong lay duoc SECOND_DIGEST" >&2; exit 1; }

test "$FIRST_DIGEST" != "$SECOND_DIGEST" || {
  echo "FAIL: digest khong thay doi, xem lai lab" >&2
  exit 1
}

printf 'SAME_TAG=%s\nOLD=%s\nNEW=%s\n' \
  "$TAG_REF" "$FIRST_DIGEST" "$SECOND_DIGEST"
echo "PASS: mutable registry cho phep thay image duoi cung mot tag"
~~~

**Kết quả mong đợi:** Push thứ hai được chấp nhận, tên `localhost:5000/immutability-lab/app:release` vẫn giống hệt nhưng `SECOND_DIGEST` khác `FIRST_DIGEST`. Đây là bằng chứng tag mutable cho phép **thay đổi mapping tag→digest**.

Nếu push thứ hai bị từ chối, xác minh đó là lỗi **immutability** thật hay đơn giản do auth, mạng, cấu hình Docker hoặc registry đã bị khóa bởi policy; không coi lỗi ngẫu nhiên là PASS về tag immutability.

### Bước 5. Quan sát tham chiếu theo digest

~~~bash
# Hai tham chiếu khác nhau, độc lập với việc tag release đang trỏ đâu.
docker pull "$REPO@$FIRST_DIGEST"
docker pull "$REPO@$SECOND_DIGEST"

# Alpine có /etc/alpine-release; BusyBox chính thức thường không có file đó.
docker run --rm --entrypoint /bin/sh "$REPO@$FIRST_DIGEST" \
  -c 'test -f /etc/alpine-release && echo OLD_IS_ALPINE'
docker run --rm --entrypoint /bin/sh "$REPO@$SECOND_DIGEST" \
  -c 'test ! -f /etc/alpine-release && echo NEW_IS_BUSYBOX'
~~~

**Kỳ vọng:** `OLD_IS_ALPINE` và `NEW_IS_BUSYBOX`. Trong registry local mới tạo, manifest cũ thường vẫn có thể truy cập theo digest cho đến khi bị xóa/GC. **Không được coi khả năng pull digest cũ là bảo đảm lưu trữ vĩnh viễn:** registry có lifecycle/GC có thể xóa artifact; phải quản lý retention để rollback đáng tin cậy.

**Vì sao quan trọng:** Scanner có thể đã kiểm tra digest A, nhưng deploy theo tag `release` ở bước sau sẽ tải B; deploy theo `$REPO@$FIRST_DIGEST` mới thực sự yêu cầu đúng artifact A (nếu vẫn còn).

### Bước 6. Dọn dữ liệu lab

~~~bash
# Chỉ dừng container lab do chính bạn vừa tạo.
# Container chạy --rm nên registry tạm không còn sau khi dừng.
docker stop immut-tag-lab-registry
~~~

Không chạy `docker system prune`, xóa image/volume không rõ chủ sở hữu hoặc xóa repository thật để “dọn lab”. Các image đã pull vào local Docker store có thể vẫn ở đó; nếu cần dọn, xác nhận tên/digest cụ thể và quy trình local trước khi xóa.

## 7. Lab B — kiểm tra và áp policy tag bất biến trên registry được quản trị

**Mục tiêu:** Phân biệt hiện tượng overwrite thực tế với chính sách ngăn overwrite. Lab A cho thấy registry default mutable; Lab B yêu cầu **registry sandbox có hỗ trợ immutable tags** và một người có quyền cấu hình/chứng kiến.

### 7.1. Amazon ECR: repository có chế độ IMMUTABLE

**Tùy chọn đọc-only** để kiểm tra chính sách hiện hữu (đổi `REGION` và tên repository đã được cấp):

~~~bash
REGION="ap-southeast-1"
REPOSITORY="sandbox/team-app"

aws ecr describe-repositories \
  --repository-names "$REPOSITORY" \
  --region "$REGION" \
  --query 'repositories[0].{name:repositoryName,tagPolicy:imageTagMutability}' \
  --output json
~~~

**Kỳ vọng:** `tagPolicy` có thể là `MUTABLE`, `IMMUTABLE` hoặc biến thể có exclusion filters. Nếu mode có exclusion, cần xem **toàn bộ cấu hình filter** và kiểm xem tag release có rơi vào ngoại lệ không; một giá trị `IMMUTABLE_WITH_EXCLUSION` không tự chứng minh *mọi* tag đều bất biến.

**Ví dụ cấu hình cho quản trị viên được phép** (thao tác **thay đổi** policy, không chạy trên repository hiện hữu khi chưa phê duyệt):

~~~bash
# Chỉ chạy trên repository sandbox của bạn khi có chấp thuận.
aws ecr put-image-tag-mutability \
  --repository-name "$REPOSITORY" \
  --image-tag-mutability IMMUTABLE \
  --region "$REGION"
~~~

Nếu áp dụng thành công, một push **khác nội dung** vào tag đã tồn tại phải bị từ chối, thường với `ImageTagAlreadyExistsException`. Sau đó verify bằng quyền và credential của **release bot thực tế** trên repository sandbox, không chỉ bằng tài khoản admin; ghi audit event và digest trước/sau. Việc bật immutability không thay thế IAM để bảo vệ các API xóa image hoặc sửa policy.

### 7.2. Harbor: tag immutability theo project và pattern

Trên Harbor sandbox có project quản trị riêng:

1. Vào **Projects → [sandbox project] → Policy → Tag Immutability**, tạo rule cho repository cần bảo vệ và tag dạng release (ví dụ `v*`, kiểm tra cú pháp/semantics wildcard theo phiên bản Harbor).
2. Push artifact A gắn `v1.0.0` bằng user/bot được cho phép.
3. Thử push artifact B **khác digest** vào `v1.0.0`. Kỳ vọng registry trả lỗi policy; artifact A vẫn gắn tag.
4. Push artifact B vào **tag mới** `v1.0.1` nếu được phép để chứng minh vẫn có đường phát hành phiên bản mới.
5. Xác nhận rule phù hợp với repository/tag và **quyền thay/xóa rule** chỉ thuộc nhóm quản trị được chỉ định.

Theo tài liệu Harbor, các rule có thể được cấu hình theo repository và tag pattern; những tag được match là bất biến và có ràng buộc deletion của Harbor. Không suy diễn rằng Amazon ECR hoặc mọi registry khác áp dụng chính sách xóa giống Harbor.

### 7.3. Bộ kiểm chứng PASS/FAIL của Lab B

| Kiểm chứng | PASS khi | FAIL/điều tra khi |
| --- | --- | --- |
| Policy | Rule thực sự áp dụng cho đúng repository + tag release | Chỉ bảo vệ `v*` nhưng release tên `release-2026` không match |
| First publish | Tag chưa tồn tại được push lần đầu bởi actor được phép | Policy chặn mọi push do config sai |
| Duplicate push | Push image B khác digest vào tag đang tồn tại **bị từ chối vì immutability** | Push B thành công hoặc chỉ fail do auth/network |
| Digest after attempt | Tag vẫn trỏ digest A | Tag trỏ B hoặc trả về digest không xác định |
| Authorization | Release bot không thể tắt rule, xóa release hoặc dùng quyền admin | Token bot có quyền thay đổi policy |
| Audit | Có bản ghi actor, action, resource, result và thời điểm | Không truy được sự kiện hoặc log chứa secret |

**Quan trọng:** Một bài kiểm tra “push B thất bại” **chưa đủ**. Phải xác minh registry còn giữ `tag→digest A` và biết lý do lỗi. Nếu policy thay được bởi cùng credential dùng để push, kiểm soát có nguy cơ bị bypass.

## 8. Lab C — kiểm tra digest và tag trong Kubernetes bằng thao tác đọc

**Mục tiêu:** Kiểm chứng workload sử dụng đúng digest đã phê duyệt, không dựa vào tên tag có thể trôi. Cần `kubectl` và quyền đọc phù hợp. Không có lệnh sửa Deployment trong lab này.

### 8.1. So sánh hai cách khai báo

**Khai báo rủi ro khi tag mutable:**

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.invalid/team/orders-api:1.7.0
          imagePullPolicy: Always
~~~

`imagePullPolicy: Always` khiến runtime kiểm tra/resolve tag khi khởi tạo container, **không khóa tag vào một digest cố định**. Nếu tag đổi giữa các lần tạo Pod, các replica có thể nhận image khác nhau.

**Khai báo có pin digest:**

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.invalid/team/orders-api@sha256:<INDEX_DIGEST_64_HEX>
          imagePullPolicy: IfNotPresent
~~~

`<INDEX_DIGEST_64_HEX>` là placeholder; phải thay bằng digest root thực từ registry sau khi release. Pin digest giúp Kubernetes yêu cầu đúng object; `IfNotPresent` quyết định có tải lại nếu local image chưa có. Với môi trường cần kiểm tra registry/quyền pull mỗi lần, cân nhắc `Always` theo chính sách; nó không làm thay đổi danh tính artifact đã pin.

**Mặc định cần chú ý:** Kubernetes thường đặt `imagePullPolicy: IfNotPresent` khi image dùng tag khác `latest` và trường bị bỏ qua lúc tạo đối tượng, còn `latest` mặc định `Always`. Giá trị mặc định được đặt lúc đối tượng được tạo, không tự điều chỉnh theo tag về sau. Vì vậy, `IfNotPresent` có thể làm lộ lỗi **image cache**, nhưng cả `Always` lẫn `IfNotPresent` đều không thay thế được pin digest.

### 8.2. Đối chiếu Deployment và Pod đang chạy

~~~bash
NS="sandbox"
DEPLOYMENT="orders-api"

# Đọc image references của Pod template.
kubectl get deployment -n "$NS" "$DEPLOYMENT" \
  -o jsonpath='{.spec.template.spec.containers[*].image}{"\n"}'

# Quan sát Pod, node, reference và imageID mà runtime báo.
kubectl get pods -n "$NS" -o json |
  jq -r '
    .items[] as $p
    | ($p.status.containerStatuses // [])[]
    | [
        $p.metadata.name,
        ($p.spec.nodeName // "-"),
        .name,
        .image,
        (.imageID // "-")
      ] | @tsv
  '

# Chỉ quan sát tình trạng rollout:
kubectl rollout status -n "$NS" "deployment/$DEPLOYMENT"
~~~

**Kỳ vọng:** Deployment template chứa `repo@sha256:...` đã phê duyệt và rollout hoàn tất. Đọc `.imageID` chỉ là đầu mối: container runtime có thể báo root index digest, leaf manifest digest hoặc định dạng khác. Khi multi-platform, phải so khớp runtime image, registry root index, kiến trúc node và leaf manifest tương ứng; **không** mặc nhiên lấy `imageID` làm index digest.

### 8.3. Những gì cần kiểm tra thêm

- Deployment trong namespace khác, CronJob/Job, DaemonSet, StatefulSet và initContainers/sidecars có còn tham chiếu tag/digest cũ không?
- Có admission policy buộc image theo digest và xác minh chữ ký/signer đáng tin không?
- Registry có giữ digest đã pin để Pod mới/rollback có thể pull không? Credential pull có phạm vi tối thiểu và rotation phù hợp không?
- Nếu image đa kiến trúc, đã quét và ký đúng root index cũng như SBOM của các leaf manifest theo platform chạy thực tế chưa?
- Những Pod còn hoạt động **không tự thay code** chỉ vì tag bị sửa. Một đợt restart/horizontal scaling có thể tạo Pod mới từ tag khác, nên phải đo cả **tình trạng hiện tại và khả năng thay đổi tương lai**.

## 9. Chính sách quyền và vận hành registry

Tag bất biến có hiệu quả nhất khi được đặt trong mô hình quyền và trách nhiệm cụ thể.

### 9.1. Phân tách actor

| Actor | Nên được phép | Không nên được phép |
| --- | --- | --- |
| CI builder | Push candidate vào repository/quarantine được cấp; đọc base image cần thiết | Tắt immutability, xóa release, ghi đè tag release |
| Security scanner | Pull theo digest, ghi báo cáo/attestation trong phạm vi chuyên biệt | Sửa image release hoặc quyền registry |
| Release/promote bot | Promote artifact đã PASS, tạo tag release **mới một lần**; ghi attestation hợp lệ | Xóa/rewrite tag đã có, vô hiệu hóa audit hoặc policy |
| Kubernetes pull identity | Pull image theo digest cho namespace/cluster được phép | Push, delete hoặc sửa immutability rules |
| Registry admin | Quản trị lifecycle/policy theo phê duyệt tách biệt | Dùng tài khoản thường xuyên để build/deploy ứng dụng |
| Incident responder | Đọc audit, khóa tài khoản và cách ly artifact theo playbook | Ghi đè âm thầm tag đã phát hành để “sửa nhanh” |

Sử dụng credential ngắn hạn hoặc workload identity khi có thể; tránh lưu token registry vào image, Dockerfile `ARG/ENV`, log hoặc file SBOM. Bảo vệ `docker login` credential store và quyền truy cập robot account; giới hạn push theo repo/tag/namespace, delete và policy admin theo nguyên tắc least privilege.

### 9.2. Registry policy được áp dụng trước khi tạo release tag

**Cách xây quy tắc:** Kể cả khi tên tag release có quy luật `vMAJOR.MINOR.PATCH`, không nên chỉ tin vào regex ở CI. Registry phải chủ động enforce immutability trên các tag thuộc phạm vi release. Quy tắc ngoại lệ như `latest`, `dev-` hoặc `nightly` cần nằm ngoài namespace release hoặc được liệt kê rõ và quản lý riêng.

Nếu release A đã tồn tại và cần hotfix, phát hành **tag mới** (`v1.7.1`), digest mới và kế hoạch rollout/rollback. Không xóa rồi tạo lại `v1.7.0` vì làm mất khả năng truy vết đã được sử dụng trong incident và báo cáo tuân thủ.

### 9.3. Bảo vệ cả deletion và availability

Nhiều hệ thống hỗ trợ dọn tag/artifact, retention và garbage collection. Khi cấu hình:

- Xác định thời gian lưu release, bản dự phòng, provenance/SBOM và chữ ký liên quan theo nhu cầu rollback, điều tra và yêu cầu pháp lý.
- Hạn chế quyền delete/force-delete, thay retention, sửa policy, chạy GC.
- Theo dõi tính tương thích của **OCI referrers**: image còn nhưng artifact chữ ký/SBOM bị GC sẽ làm đứt chuỗi chứng minh.
- Có bản sao hoặc kế hoạch disaster recovery, thử khôi phục **theo digest**, không chỉ khôi phục bằng tên tag.
- Bật audit cho push, retag, delete, config change, policy exemptions và replica/replication events, đưa log đến hệ thống khó bị sửa bởi actor cùng quyền.

## 10. Kiểm chứng release trong CI/CD: fail closed khi tag đã tồn tại

Một pipeline có thể dùng API của registry để kiểm tra trạng thái tag trước khi phát hành. Nhưng **kiểm tra tag chưa tồn tại rồi mới push không ngăn race condition**: một actor khác có thể push trong khoảng trống. Vì vậy **chỉ policy registry enforce immutability** mới là điểm chặn quyết định; bước preflight ở CI chỉ cải thiện thông báo lỗi.

### 10.1. Cổng phát hành gồm những gì?

~~~mermaid
flowchart TD
    B["Build candidate và push quarantine"] --> D["Pin candidate digest C"]
    D --> SC["Vuln + secrets scan<br/>SBOM/provenance, platform coverage"]
    SC --> P{"PASS mọi gate?"}
    P -->|Không| X["FAIL — không publish"]
    P -->|Có| PR["Promote đến release registry"]
    PR --> TARGET["Nhận digest đích R"]
    TARGET --> VERIFY["Verify R, scan/signature subject"]
    VERIFY --> POL["Registry tag immutability<br/>đang được enforce"]
    POL --> TAG["Tạo tag release mới một lần"]
    TAG --> CHECK["Read-back tag -> R<br/>và audit"]
    CHECK --> DEP["Deploy repo@sha256:R"]
~~~

**Tại điểm kiểm tra:** Nếu tag release tồn tại, dừng release dù người dùng nói “chỉ cập nhật patch nhỏ”. Nếu hệ thống chọn phát hành qua alias mutable, alias không được dùng làm subject kiểm tra và image được triển khai vẫn phải trỏ digest đã ký.

### 10.2. Ví dụ đọc-only của ECR trước khi cho publish

~~~bash
# Chỉ tra cứu, không ghi dữ liệu lên AWS.
REGION="ap-southeast-1"
REPOSITORY="sandbox/team-app"
TAG="v1.7.0"

# Đọc chính sách repository (xem cả exclusion nếu có).
aws ecr describe-repositories \
  --region "$REGION" \
  --repository-names "$REPOSITORY" \
  --output json

# Tìm xem tag đã được dùng hay chưa.
# Nếu trả ImageNotFoundException -> chưa có, nhưng không chứng minh push sẽ thành công.
aws ecr describe-images \
  --region "$REGION" \
  --repository-name "$REPOSITORY" \
  --image-ids imageTag="$TAG" \
  --query 'imageDetails[0].{digest:imageDigest,tags:imageTags}' \
  --output json
~~~

**Cách vận dụng:** Nếu tag đã tồn tại, báo `RELEASE_TAG_EXISTS` và yêu cầu phát hành tag khác. Nếu chưa, tiếp tục qua bước tạo tag mới bằng **quyền release bot** trong repository immutability đã bật. Sau publish, đọc lại tag→digest và đối chiếu với digest của artifact vừa phê duyệt. Nếu tag có thể bị đổi mà không bị từ chối, pipeline phải dừng và báo sai cấu hình registry.

### 10.3. Công cụ cần ghi những bằng chứng gì?

| Bằng chứng | Yêu cầu |
| --- | --- |
| Commit/build ID | Bản nguồn đã review và pipeline xây image |
| Candidate digest | Image index/manifest đã scan trong quarantine |
| Target digest | Digest thật của artifact sau promote ở release registry |
| Tag release | Tên duy nhất, trạng thái immutable và scope rule áp dụng |
| Quét | Kết quả CVE/secrets của đúng digest/platform, SBOM và công cụ/phiên bản |
| Identity | Chủ thể ký, issuer, chính sách xác minh chữ ký/attestation |
| Thao tác publish | Actor, thời điểm, repository, digest trước/sau; outcome chặn overwrite |
| Deployment | Repository@digest trong manifest và image thực tế trên node |
| Rollback/retention | Khả năng pull lại digest được phê duyệt trong thời gian quy định |

Không ghi secret, token registry, PAT hoặc chữ ký private key vào log chứng cứ. Có thể lưu checksum của file chứng cứ nhưng cần quyền hạn/chống sửa để tránh ai đó thay cả báo cáo và checksum.

## 11. Tình huống thực tế cần giải quyết

### Case A — release job chạy lại sau khi đã publish

Job đầu đã tạo `v2.0.0` trỏ digest A. Job thứ hai chạy từ cùng commit nhưng base image đã cập nhật làm digest B khác A. Nếu registry immutable, push B vào `v2.0.0` phải bị từ chối. **Không** sửa rule để “cho job chạy lại thành công”. Quyết định: nếu là lỗi thao tác, không phát hành; nếu B là bản sửa cần thiết, phát hành version/tag mới và bắt buộc scan/approve lại B.

### Case B — emergency patch nhưng CI bị khóa tag

Production đang dùng `v1.7.0` (digest A); phát hiện CVE critical cần vá trong giờ. Cách khẩn cấp đúng vẫn là: rebuild sạch → scan và kiểm tra cần thiết theo incident policy → promote digest B → tag **v1.7.1** immutable → deploy bằng B → theo dõi và rollback về A **chỉ khi A không còn rủi ro cần vá**. Không ghi đè `v1.7.0`, vì có thể che giấu bằng chứng sự cố và gây sai lệch kiểm toán.

### Case C — đã pin digest nhưng registry dọn mất manifest

Pod cũ vẫn chạy image A nhưng node mới không pull được `repo@sha256:A` vì registry đã GC hoặc mất storage. **Pin digest đảm bảo danh tính, không đảm bảo tính sẵn có.** Kiểm tra retention, replica/mirror registry, disaster recovery và chính sách bảo vệ manifest/referrer cần cho rollback.

### Case D — image multi-architecture bị đổi root index

Một pipeline chỉ thay leaf manifest ARM64 rồi push lại tag `v3.0.0`. Root index bytes và digest thay đổi dù amd64 không đổi. Nếu tag immutable, registry phải từ chối thay index dưới tag đã có. Nếu tổ chức ký/scan theo platform, release mới cần SBOM, scan và attestation phù hợp với **root mới và mọi leaf runnable**; không chỉ verify chữ ký AMD64 cũ.

### Case E — registry có immutability nhưng attacker có quyền quản trị

Token admin bị lộ, kẻ xấu có thể chỉnh rule/policy rồi thay tag. **Tag immutable không chặn được quyền quản trị cao hơn nó.** Hành động: revoke token, khoanh vùng sự kiện config change, đối chiếu log registry độc lập, kiểm tag→digest tất cả bản release liên quan, xác minh chữ ký/attestation và so danh sách digest đang chạy trên cluster.

## 12. Ứng phó khi nghi tag release đã bị thay thế

Một incident có thể bắt đầu từ cảnh báo: “`team/api:v1.8.0` chuyển từ digest A sang B”, trong khi không có release hợp lệ nào.

1. **Kích hoạt xử lý sự cố:** tạm dừng promotion/deploy liên quan; bảo toàn logs và bằng chứng; không tự xóa digest B ngay khi điều đó làm mất chứng cứ.
2. **Xác nhận đối tượng:** truy vấn tag hiện tại và audit event, đối chiếu với record release trước đó (repo, digest, timestamp, actor, signer). Kiểm tra digest từ registry đúng media type, không trộn config ID và manifest/index digest.
3. **Đo phạm vi ảnh hưởng:** liệt kê các Pod/Job/cluster/region đang tham chiếu tag mutable hay digest, kiểm imageID/node/platform; xác định image A hay B đã thực sự chạy.
4. **Ngăn nguồn thay thế:** thu hồi credential push bị nghi lộ, khóa bot/actor theo quy trình, bảo vệ policy khỏi bị sửa, ngăn ghi đè tiếp; cân nhắc tính sẵn có hệ thống.
5. **Kiểm tra artifact B như chưa tin cậy:** quét secret/CVE, xác minh SBOM/signatures/provenance; không chạy code nghi ngờ trên builder có quyền cao.
6. **Khôi phục có kiểm soát:** deploy lại digest đã xác minh đáng tin hoặc bản mới được phê duyệt; không chỉ “đặt lại tag” rồi hy vọng node tải đúng. Cần bảo vệ digest/registry retention để rollback.
7. **Kiểm tra sau sự cố:** log truy cập, secrets, thay đổi dữ liệu, lateral movement, persistence và tác động chuỗi cung ứng. Nếu credential có nguy cơ lộ thì rotate/revoke theo playbook.
8. **Rút kinh nghiệm:** bổ sung immutable tag rule, IAM, release approval, pin digest, admission verification, audit/alert và phép thử regression “second push must fail”.

> **Phân biệt:** Một tag thay digest có thể là sự kiện vận hành hợp lệ của alias mutable; điều tra phải biết **tag nào thuộc release immutable** và chính sách nào áp dụng. Tuy nhiên, release tag bất biến bị thay digest trái phép là tín hiệu nghiêm trọng.

## 13. Checklist kiểm toán registry trước khi mở quyền release

| Chủ đề | Câu hỏi kiểm tra | Minh chứng PASS |
| --- | --- | --- |
| Scope | Những repository, tag pattern nào được bảo vệ? Có ngoại lệ? | Export policy, test các tag khớp/không khớp |
| Enforcement | Push image B vào tag release đã có có bị từ chối đúng lý do không? | Error immutability + digest trước/sau giữ nguyên |
| Deletion | Tag/manifest release có thể bị xóa không, bởi ai? | IAM/Harbor rules, retention policy, kiểm chứng role |
| Policy admins | Ai được tắt immutability hoặc tạo exclusion? | RBAC tách biệt và phê duyệt/audit |
| CI identities | Build bot có chỉ push quarantine? Release bot có quyền tối thiểu? | IAM/robot scopes, short-lived auth |
| Artifact identity | Build/scan/promote/deploy có dùng cùng digest? | Root/leaf digests, báo cáo scan và deployment |
| Trust | Có xác minh signer và subject của chữ ký/SBOM/provenance không? | Policy và log verify có kiểm soát |
| Multi-platform | Tất cả platform được phép đã quét và ký theo policy? | OCI index mapping, SBOM theo leaf |
| Kubernetes | Workload production pin repo@digest hay chỉ tag? | Admission/Deployment/Pod image references |
| Lifecycle | Registry giữ artifact/referrers trong thời gian rollback? | Retention, backup và thử restore theo digest |
| Monitoring | Có cảnh báo push trùng tag, config change, delete, đăng nhập lạ? | Audit/SIEM, thời hạn lưu, chủ sở hữu cảnh báo |
| Incident plan | Có quy trình ứng phó với tag drift hoặc token bị lộ? | Playbook, bài diễn tập, rollback evidence |

**Tiêu chí hoàn tất bài thực hành:** (1) mô tả được tag mutable thay digest giữa hai lần push; (2) chứng minh digest-pin dùng đúng artifact cũ nếu còn lưu; (3) giải thích ECR/Harbor chặn overwrite và kiểm tra rule bao phủ đúng tag; (4) phân biệt `imagePullPolicy: Always` với pin digest; (5) đề xuất pipeline fail closed và checklist sau incident.

## 14. Câu hỏi tự đánh giá

**Câu 1.** Vì sao tag `release-1.0` không phải là danh tính bất biến của image nếu registry không có policy tag immutability?

**Câu 2.** Một image đã được scan dưới tag `v1.2.3`, sau đó job khác push digest B vào tag đó. Bên triển khai chỉ so tên tag thì mất bảo đảm gì?

**Câu 3.** `imagePullPolicy: Always` có giúp Deployment dùng tag mutable chạy đúng bytes đã scan không?

**Câu 4.** Nếu registry khóa tag release thì có thể bỏ qua việc pin image theo digest và verify signature không?

**Câu 5.** Registry ECR có policy `IMMUTABLE_WITH_EXCLUSION`. Muốn bảo vệ tag `v1.0.0` cần làm thêm gì trước khi tuyên bố PASS?

**Câu 6.** Tại sao việc `docker push` image mới cùng tag thất bại chưa đủ để chứng minh tag bất biến được enforce?

**Câu 7.** Image đa kiến trúc có hai leaf manifests. Có đủ khi chỉ kiểm digest AMD64 mà không xem root index không?

**Câu 8.** Một image đã pin theo digest nhưng không pull được sau khi registry dọn dẹp. Vấn đề nào còn thiếu trong mô hình bảo vệ?

**Câu 9.** Bot phát hành có quyền chỉnh immutability policy và delete manifest. Những biện pháp nào giúp giảm rủi ro?

**Câu 10.** Nếu cần sửa gấp một bản release immutable, nên thay tag cũ hay phát hành tag/digest mới?

### Đáp án gợi ý

1. Tag là ánh xạ tên→artifact và có thể bị gán sang artifact khác nếu registry cho phép.
2. Mất tính đồng nhất giữa artifact đã quét/duyệt và image được tải ở lúc deploy (TOCTOU).
3. **Không.** `Always` resolve tag khi tạo container, có thể tải digest mới sau khi tag đổi.
4. **Không.** Immutability bảo vệ mapping tag ở registry; digest-pin và signature kiểm danh tính bytes và provenance theo policy.
5. Kiểm tra exclusion filters, tag pattern và test với role thực; `IMMUTABLE_WITH_EXCLUSION` không bảo vệ tất cả tag vô điều kiện.
6. Push có thể fail do auth, mạng, quota hoặc registry lỗi; phải đọc nguyên nhân và chứng minh tag vẫn trỏ digest cũ.
7. **Không.** Root index có thể đổi do ARM64 hoặc cấu trúc manifest khác; phải pin root và xác minh toàn bộ platform cần chạy.
8. Thiếu retention, replication/backup, chính sách deletion và thử khôi phục digest.
9. Tách role admin/release bot, least privilege, approval policy change, audit xuất nơi độc lập và cảnh báo.
10. Tạo **tag và digest mới**, quét và phê duyệt artifact mới; giữ tag cũ để truy vết, trừ trường hợp xử lý sự cố/thu hồi theo playbook.

## 15. Tài liệu tham khảo

- [OCI Image Specification — Image Index](https://github.com/opencontainers/image-spec/blob/main/image-index.md): quan hệ giữa index, manifest và platform.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec/blob/main/spec.md): manifest và truy vấn theo digest/tag.
- [Docker Docs — Push images](https://docs.docker.com/reference/cli/docker/image/push/): push image lên registry và các lưu ý về platform.
- [Docker Docs — Image tag](https://docs.docker.com/reference/cli/docker/image/tag/): tên/tag của image.
- [Docker Docs — Image save](https://docs.docker.com/reference/cli/docker/image/save/): export image khi cần lập bằng chứng offline.
- [Harbor — Tag Immutability Rules](https://goharbor.io/docs/main/working-with-projects/working-with-images/create-tag-immutability-rules/): các quy tắc bảo vệ tag và khác biệt đối với deletion.
- [AWS ECR — Preventing image tags from being overwritten](https://docs.aws.amazon.com/AmazonECR/latest/userguide/image-tag-mutability.html): cấu hình tag immutability và loại trừ.
- [AWS CLI — put-image-tag-mutability](https://docs.aws.amazon.com/cli/latest/reference/ecr/put-image-tag-mutability.html): thiết lập/chẩn đoán chính sách ECR.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): tag, digest, imagePullPolicy, hành vi cache và pull.
- [Sigstore — Cosign](https://docs.sigstore.dev/cosign/): ký image, attestations và verify identity.
- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): SBOM/provenance và mối quan hệ với image artifact.

**Ghi nhớ:** Tag bất biến giúp registry từ chối **thay thế image dưới tên release đã phát hành**; pin digest đảm bảo deployment yêu cầu **đúng manifest/index đã phê duyệt**. Cả hai vẫn cần chữ ký/attestation, IAM, kiểm tra SBOM/CVE, audit, retention và kế hoạch ứng phó. Một quy trình release an toàn luôn chứng minh được: **ai đã tạo artifact nào, digest gì, được quét và ký theo policy nào, tag nào đã được khóa, và workload đang chạy chính xác digest nào**.
