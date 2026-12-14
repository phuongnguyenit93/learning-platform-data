# Môi trường air-gapped và chuyển image cùng bằng chứng kiểm chứng

## 1. Tình huống mở đầu: image đến được vùng cách ly nhưng có đáng tin không?

Một tổ chức triển khai ứng dụng trên cụm Kubernetes nằm trong mạng nội bộ không có đường Internet trực tiếp. Nhóm phát triển build image trong vùng CI có kết nối, tạo file `service.tar` rồi chuyển qua thiết bị lưu trữ đã được phép. Nhóm vận hành chạy `docker load`, đặt lại tag và đẩy image vào registry nội bộ. Pod khởi động thành công nhưng bộ phận kiểm toán hỏi:

1. File nhận vào có **đúng bytes** đã được phê duyệt ở đầu nguồn?
2. Image được import có còn **cùng OCI manifest digest**, platform và layers, hay đã bị chuyển đổi định dạng/én lại?
3. Ai build image, từ commit nào, dưới chính sách và danh tính nào?
4. SBOM, báo cáo CVE, chữ ký, provenance và kết quả kiểm tra có **gắn với đúng digest** đang chạy?
5. Trình xác minh chữ ký trong vùng cách ly lấy **trust root**, chứng chỉ, thông tin transparency log và thời gian đáng tin từ đâu?
6. Nếu phát hiện image lỗi hoặc khóa ký bị lộ, có thể thu hồi, cách ly, rollback và tạo bằng chứng điều tra không?

Nếu chỉ kiểm file tar có cùng SHA-256 với lúc xuất, ta mới biết **tính toàn vẹn trên hành trình truyền** so với một checksum đã được tin cậy; chưa chứng minh image do bên được phép xây dựng, chưa chứng minh lỗ hổng được xử lý, và cũng chưa chắc digest của image trong registry đích không đổi. Đây là bản chất của bảo mật **air-gapped artifact transfer**.

Bài thuộc chương **Môi trường đặc thù** của module **DEVSECOPS_CONTAINER_SECURITY**: phát triển tư duy bảo mật container xuyên suốt build, phân phối và chạy workload, bao gồm thiết kế image, quét CVE, SBOM, registry, Linux privileges, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Trọng tâm duy nhất của bài này là **vận chuyển container image qua ranh giới air gap cùng các bằng chứng kiểm chứng có thể sử dụng offline**.

> **Nguyên tắc thực hành:** “Offline” mô tả trạng thái kết nối mạng; “verified” là kết luận từ chính sách và bằng chứng đã kiểm. Một hệ thống không có Internet vẫn có thể nhập image độc hại, registry sai cấu hình, SBOM giả hoặc chữ ký hợp lệ nhưng do sai người ký.

### 1.1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt mạng air-gapped thực sự, mạng có đường trao đổi một chiều và mạng hạn chế outbound; chỉ ra trust boundary của từng mô hình.
2. Mô tả luồng image từ build/scan/sign đến export, niêm phong, chuyển, quarantine, verify, import, deploy và audit.
3. Phân biệt SHA-256 của **file vận chuyển**, digest của **OCI manifest**, digest của **OCI index/manifest list**, digest layer/config và mutable tag.
4. Nhận biết Docker archive, OCI archive/layout, registry mirror và các giới hạn chuyển image đa kiến trúc.
5. Tạo manifest chuyển giao có danh sách artifact, digest/size, platform, subject links, producer, policy version và custody records.
6. Phân biệt SBOM SPDX/CycloneDX, vulnerability findings, VEX, SLSA/in-toto provenance, chữ ký, Sigstore bundle và trust roots.
7. Hiểu verification offline với public key được cấp phép trước; nhận biết khó khăn của keyless OIDC/Fulcio/Rekor, log proof và thời gian.
8. Xây dựng quy trình intake từ vùng cách ly, kiểm tra bằng chứng trước import/promote, quản lý registry nội bộ, Kubernetes pull và admission.
9. Lập kế hoạch cập nhật trust roots, CVE database, base images và công cụ theo kênh có kiểm soát, không phá ranh giới air gap.
10. Thực hiện lab an toàn bằng Python standard library và dữ liệu giả; phân loại PASS/FAIL/NOT_EXECUTED, xử lý sự cố và rollback.

## 2. Air gap là gì, và cái gì không phải air gap?

### 2.1. Ba mô hình thường bị trộn lẫn

| Mô hình | Đặc điểm | Điều cần ghi rõ |
|---|---|---|
| **Air gap vật lý / nghiêm ngặt** | Không có đường mạng trực tiếp giữa vùng biệt lập và vùng bên ngoài; chuyển dữ liệu qua kênh được quản trị | Media custody, điểm nhập duy nhất, kiểm soát nhân sự, physical security |
| **Trao đổi một chiều / data diode** | Có kênh được thiết kế để chỉ truyền theo một chiều | Kiểm capability thật, metadata/ACK ngoài băng, thiết kế protocol; không tự coi diode = an toàn dữ liệu |
| **Disconnected/restricted egress** | Không có Internet thường xuyên hoặc chỉ kết nối qua proxy/allowlist | Firewall, DNS/proxy, exceptions và monitoring; không gọi là air gap tuyệt đối |

Nhiều dự án dùng từ “air-gapped” cho một cluster không có Internet nhưng vẫn có mạng nội bộ, bastion, USB update station hoặc một mirror service. **Hãy mô tả chính xác những đường dữ liệu tồn tại**, kể cả kênh hỗ trợ/sao lưu/thời gian/PKI.

### 2.2. Bốn vùng trách nhiệm

~~~mermaid
flowchart LR
  DEV["Vùng phát triển/CI có kết nối"] --> GATE["Cổng xuất: build/scan/sign + approval"]
  GATE --> MEDIA["Kênh chuyển được kiểm soát: media/diode"]
  MEDIA --> QUAR["Vùng intake quarantine và offline verification"]
  QUAR --> REG["Internal registry: promote immutable digest"]
  REG --> K8S["Air-gapped Kubernetes nodes / admission"]
  EVID["Evidence + trust roots + approved policy"] --> QUAR
  AUDIT["Chain-of-custody / security audit"] --> GATE
  AUDIT --> QUAR
~~~

Sơ đồ thể hiện luồng logic; không ngụ ý vùng riêng đã có đầy đủ firewall, malware scanning hoặc policy enforcement. Mỗi điểm nối là một **trust boundary** cần chủ sở hữu và phép kiểm.

### 2.3. Tài sản cần bảo vệ

- Độ tin cậy của OCI image bytes, indexes, configs, layers và artifacts tham chiếu.
- Khóa ký, chứng chỉ, trust roots, chính sách xác minh và identities của builder.
- Registry nội bộ, credentials của registry, quyền push/promote/pull và TLS.
- SBOM, provenance, vulnerability database snapshot và kết quả scan.
- Phương tiện chuyển giao, hàng chờ intake, file hệ thống của staging/verification stations.
- Kubernetes workload identities, admission policies, node caches và runtime state.
- Bằng chứng kiểm toán/chain-of-custody, lịch sử rollback và thông báo thu hồi.

### 2.4. Đối thủ và lỗi vận hành

| Đường tấn công/lỗi | Hệ quả | Kiểm soát liên quan |
|---|---|---|
| CI/builder bị xâm nhập | Image độc hại nhưng có thể được build/ký bởi pipeline bị chiếm | Provenance, builder isolation, review, trust revocation |
| Một bên thay file trong quá trình chuyển | Payload/checksum/report sai | Signed manifests, trusted digests, custody |
| Điểm nhập bị malware | Lây nhiễm vùng cách ly qua media/tools | Quarantine, media scanning, immutable evidence |
| Registry đích thay tag | Workload chạy bytes không được phê duyệt | Pin digest, registry authorization, admission |
| Scan dùng DB lỗi thời | Bỏ sót CVE mới | DB age/SLA/limitations, signed refresh |
| SBOM từ image khác | Quyết định sai về dependencies | Bind SBOM subject digest và kiểm provenance |
| Keyless verification online-only | Không xác minh được trong vùng cách ly | Bundle, roots/identity policy, offline support test |
| Multiarch bị rơi một platform | Pod node ARM/AMD không pull/run được | Index + per-platform manifests, `--all` khi phù hợp |
| Copy chuyển đổi làm đổi digest | Signature/provenance subject không khớp | Pre/post import digest mapping, re-evaluation |
| Operator cấp quyền push quá rộng | Image từ nguồn không duyệt được promote | RBAC registry, two-person approval |

## 3. Mô hình tin cậy: bản sao, tác giả và quyền triển khai

### 3.1. Ba khẳng định khác nhau

1. **Integrity:** bytes hiện tại khớp digest/reference đã xác định; SHA-256 chỉ có giá trị khi **expected hash** được nhận từ nguồn đáng tin.
2. **Authenticity/provenance:** artifact hoặc statements được ký bởi principal/builder đáng tin theo chính sách, có bằng chứng ràng buộc với source và workflow cần thiết.
3. **Authorization/compliance:** tổ chức **cho phép** artifact này triển khai trong namespace/environment này theo digest, signer/identity, SBOM/CVE/VEX, thời hạn, policy và approvals.

Một chữ ký **hợp lệ về mặt toán học** với public key bất kỳ không chứng minh khóa đó có quyền ký image production. Một artifact có SBOM không chứng minh mọi dependency an toàn. Một checksum dán ngay cạnh file bị attacker sửa không tự tạo tính tin cậy.

### 3.2. Chuỗi tin cậy đề xuất

~~~text
Approved source commit / protected build workflow
   -> reproducible or controlled build, immutable image reference
   -> signed provenance + SBOM + scan/VEX evidence
   -> trusted subject digest and release policy decision
   -> signed transfer inventory + artifact checksums
   -> controlled physical/logical custody and quarantine
   -> offline verification with pre-distributed trust roots
   -> internal registry digest and cross-reference to source digest
   -> Kubernetes admission and runtime verification
~~~

Kết quả cần có một **decision record có thể kiểm toán** tại mỗi ranh giới, không chỉ file `PASS.txt` tự viết.

### 3.3. Không đưa private signing key qua air gap theo thói quen

Nếu chỉ cần xác minh, vùng đích thường dùng **public trust material**; private signing key giữ trong HSM/KMS/CI signing service được quản trị theo threat model. Nếu vùng cách ly phải tự ký release nội bộ, dùng một **khóa riêng và quyền riêng** cho quyết định promotion, không tái sử dụng khóa builder bên ngoài một cách tùy tiện.

## 4. OCI image không đồng nghĩa một file tar duy nhất

### 4.1. Các thành phần

Một OCI image thường được nhận diện bởi:

- **OCI image manifest**: tham chiếu config blob và layer blobs, kèm digest/size/media type.
- **OCI image config**: entrypoint, environment, history, rootfs diffIDs và metadata.
- **Layer blobs**: nội dung filesystem nén hoặc định dạng theo media type.
- **OCI image index**: danh sách manifests (thường dùng cho nhiều architectures/platforms).
- **OCI artifacts/referrers**: SBOM, signatures, attestations hoặc artifact manifests theo khả năng registry/tool.

Một image có tag `service:v2` có thể trỏ tới **index** (amd64+arm64) thay vì một manifest đơn. Tag có thể thay đổi; content digests tính trên bytes của từng descriptor, không trên tên tag.

### 4.2. Bốn loại hash thường gặp

| Giá trị | Hash của gì? | Dùng để kiểm gì? |
|---|---|---|
| `SHA256(bundle.tar)` | Toàn bộ file vận chuyển gồm tar headers, thứ tự files, metadata, blobs | Integrity của **đúng file** trong quá trình bàn giao |
| `sha256:<manifest-digest>` | Bytes manifest JSON (raw) được registry/OCI phân phối | Đúng manifest bytes được tham chiếu |
| `sha256:<index-digest>` | Bytes OCI index/manifest list | Đúng tập manifests/platform descriptors |
| `sha256:<config/layer-digest>` | Bytes config/layer blob | Integrity của các blobs cụ thể |

**Không dùng hash tar để thay OCI digest**. Chỉ cần đổi thứ tự files hoặc metadata của tar cũng đổi tar hash trong khi OCI graph có thể giữ nguyên. Ngược lại, copy/convert blob media type hay re-compress có thể đổi OCI digest dù ứng dụng có filesystem tương đương.

### 4.3. Tag là nhãn tiện dụng, không phải subject bất biến

~~~text
registry.source.example/team/api:2.4.1
registry.source.example/team/api@sha256:<INDEX_DIGEST>
registry.internal.example/team/api@sha256:<DESTINATION_DIGEST>
~~~

Cả ba dòng là **placeholder minh họa**, không phải image reference deploy được. Digest source và destination **phải đo và so sau import**, không khẳng định luôn bằng nhau. Cùng tag `2.4.1` ở hai registries không tự nói image là một.

### 4.4. Multi-platform phải đi cùng nhau

Nếu source tag trỏ tới OCI index, cần chuyển **cả index và manifests/layers liên quan** phù hợp node pool (ví dụ `linux/amd64` và `linux/arm64`). Một tool copy mặc định chỉ chọn platform của máy export có thể làm mất platform còn lại. Xác nhận `--all` hoặc chế độ tương đương **theo phiên bản tool**, rồi kiểm digest/platform descriptors trong OCI index tại đích.

## 5. Định dạng chuyển: Docker archive, OCI layout và registry mirror

| Định dạng/đường chuyển | Ưu điểm | Giới hạn quan trọng |
|---|---|---|
| `docker save`/`docker load` archive | Quen thuộc khi dùng Docker daemon | Semantics đa nền tảng, digests, OCI referrers và metadata phụ thuộc tool/version |
| OCI layout trên thư mục | Theo OCI Image Layout, gồm `oci-layout`, `index.json`, `blobs/` | Phải đóng gói và xác minh descriptors/refs đúng; tar metadata khác digest |
| `oci-archive` transport | Có thể đóng gói OCI layout vào tar để chuyển media | Tool/version phải hỗ trợ đúng; không giả định mọi signature artifacts đi cùng |
| Registry-to-registry mirroring | Phù hợp nếu có kết nối nội bộ được cho phép | Không áp cho physical gap thuần nếu không có approved channel; auth/TLS |
| Artifact repository/bundle kèm evidence | Hỗ trợ image + SBOM/signatures/provenance/policy snapshot | Cần định nghĩa subject binding, transfer manifests, trust và import |

### 5.1. Công cụ thường gặp

- `skopeo`: copy/inspect image giữa các transports/registries, có option đa nền tảng.
- `oras`: thao tác OCI artifacts, referrers và artifact manifests theo phiên bản.
- `crane`: thao tác registry/image manifest theo go-containerregistry ecosystem.
- `docker`/`podman`: save/load, tag/push theo runtime/format.
- `cosign`: ký/xác minh images, blobs và attestations theo Sigstore formats/version.
- `syft`: tạo SBOM; `grype` hoặc scanners khác: kiểm CVE với DB snapshot.

**Không mặc định** mọi tool hỗ trợ referrers, keyless bundle, cùng archive format hoặc digest preservation như nhau. Cố định versions, ghi options và thực hiện transfer rehearsal với đúng registry và node platform.

### 5.2. Chuyển container image chưa bao gồm evidence

`docker save` hoặc `skopeo copy` cho image reference có thể không mang theo signatures, SBOM, provenance, vulnerability report, transparency-log bundles, approval và những OCI referrers độc lập. **Inventory và đóng gói các bằng chứng đó thành từng artifact**; test kỹ phương thức referrer discovery/copy của registry nguồn và đích.

### 5.3. OCI 1.1 referrers và registry support

OCI Distribution Spec hỗ trợ discovery/referrers ở những phiên bản phù hợp. Một số signing tools/registries còn dùng **legacy tag conventions** hoặc fallback riêng. Vì thế không cho rằng “copy image xong OCI signatures tự xuất hiện”; xác minh danh sách signatures/attestations trước và sau bằng cùng công cụ/format được chấp thuận.

## 6. Kiến trúc chuyển một lô có kiểm chứng

### 6.1. Các giai đoạn

~~~mermaid
flowchart TD
  SRC["Source/build area"] --> PIN["Resolve immutable OCI subject digests"]
  PIN --> GEN["Generate SBOM, provenance, scans, approvals"]
  GEN --> SIGN["Sign image/evidence and produce verification bundles"]
  SIGN --> PACK["Export OCI image graph + separate evidence"]
  PACK --> MAN["Create/sign transfer inventory, hashes and custody form"]
  MAN --> TRANS["Controlled transport / handover"]
  TRANS --> QUAR["Quarantine: anti-malware and size/format checks"]
  QUAR --> HASH["Compare tar hashes and file inventory"]
  HASH --> TRUST["Offline crypto/trust/policy verification"]
  TRUST --> IMP["Import to staging internal registry"]
  IMP --> RECHECK["Reinspect destination digests/platforms/referrers"]
  RECHECK --> PROM["Approved immutable promotion"]
  PROM --> ADM["Kubernetes admission + runtime evidence"]
  QUAR -->|"Mismatch"| REJECT["Reject, quarantine, preserve evidence"]
  HASH -->|"Mismatch"| REJECT
  TRUST -->|"Fail"| REJECT
  RECHECK -->|"Unexpected drift"| REJECT
~~~

### 6.2. Hành trình không được bỏ qua “đích”

Export bên nguồn PASS không chứng minh registry nội bộ sau import giữ nguyên index/artifact graph. Phải xác minh **destination reference** thực tế, mapping digest (nếu chuyển đổi), các policy decisions và image reference cuối dùng trong Kubernetes.

### 6.3. Hai approvals khác nhau

1. **Source release approval:** artifact xuất phát từ pipeline/builder và nguồn mã đã được duyệt.
2. **Import/promotion approval:** vùng air gap đã xác minh vật phẩm bàn giao, trust policy, freshness, compatibility và rủi ro môi trường đích.

Nếu dùng một chữ ký mới của registry nội bộ để “chứng minh” image gốc đáng tin mà không giữ evidence của quyết định nguồn/nhập, chuỗi tin cậy bị đứt.

## 7. Chọn phạm vi và đơn vị của “transfer kit”

### 7.1. Một bộ chuyển cần chứa gì?

| Nhóm | Tệp/đối tượng | Vì sao cần |
|---|---|---|
| Container image | OCI image archive/layout + all required blobs/platforms | Workload chạy được |
| OCI references | Manifest/index descriptors, digests và platform list | Kiểm nội dung image đúng |
| SBOM | SPDX JSON/CycloneDX JSON và subject relation | Inventory dependencies |
| Provenance | in-toto/SLSA statement hoặc equivalent | Builder, source, workflow, materials |
| Signatures | Image/attestation/transfer inventory signatures và cert/bundle nếu có | Xác thực nguồn và kiểm integrity |
| Vulnerability | Scan report, scanner version, DB snapshot ID/age, exception/VEX | Đánh giá policy theo thời điểm |
| Trust/policy | Offline-verifier public keys/cert chains, policy version, trusted issuers/identities | Xác minh không phụ thuộc Internet |
| Import instructions | Tool versions, transports, registry mapping, referrer handling, node platform | Import có thể lặp lại |
| Custody | Media ID, seal, người giao/nhận, timestamps, hashes, incident evidence | Truy trách nhiệm từng chặng |
| Approval | Release/change IDs, approver, expiry, namespace/environment allowlist | Quyết định triển khai có quyền |

### 7.2. Không đưa private secrets vào kit

Không đóng gói registry credentials, KMS private keys, kubeconfig có token, production API tokens, SSH keys hoặc Kubernetes Secret contents vào kit. Nếu cần key material cho offline verification, chỉ chuyển **public keys/trust anchors** qua kênh có kiểm soát. Secrets triển khai nên được cấp tại đích qua cơ chế phù hợp với trust domain.

### 7.3. Integrity inventory và chữ ký

Inventory nên được ký bởi một principal đã được tin trước. Hash của một danh sách file được chứa **chung media** không tạo tính xác thực nếu attacker có thể sửa cả danh sách. Trước khi chấp nhận inventory, điểm nhập phải xác minh **chữ ký và quyền** của người ký theo policy.

## 8. Manifest chuyển giao: ràng buộc tên, bytes và đối tượng ký

### 8.1. Hợp đồng dữ liệu tối thiểu

Một **transfer manifest** cần mang identity của lô chuyển, danh sách files, size, SHA-256, kiểu artifact, source image reference, OCI subject digest, platform list, trust policy version, approved destination và người chịu trách nhiệm. Đây là metadata **ngoài** OCI image graph, giúp kiểm một lô physical transfer. Nó không thay image manifest hoặc SBOM.

Ví dụ JSON **chỉ là fixture**, các digest viết bằng chuỗi minh họa và **không phải giá trị hash thực**:

~~~json
{
  "schema": "example.airgap-transfer/v1",
  "transferId": "TR-TRAINING-0007",
  "approvedEnvironment": "restricted-k8s-lab",
  "producer": "protected-ci-pipeline",
  "sourceImage": "registry.source.example/team/reader:2.4.1",
  "sourceSubject": {
    "mediaType": "application/vnd.oci.image.index.v1+json",
    "digest": "sha256:PLACEHOLDER_SOURCE_INDEX_DIGEST",
    "platforms": ["linux/amd64", "linux/arm64"]
  },
  "files": [
    {
      "name": "reader.oci.tar",
      "type": "oci-image-archive",
      "sizeBytes": 12345,
      "sha256": "PLACEHOLDER_ARCHIVE_SHA256"
    },
    {
      "name": "reader.spdx.json",
      "type": "spdx-sbom",
      "sizeBytes": 6789,
      "sha256": "PLACEHOLDER_SBOM_SHA256"
    },
    {
      "name": "reader.provenance.json",
      "type": "provenance-statement",
      "sizeBytes": 3456,
      "sha256": "PLACEHOLDER_PROVENANCE_SHA256"
    }
  ],
  "policyVersion": "airgap-import-policy-3",
  "scannerDbSnapshot": "cve-db-training-snapshot",
  "approvalTicket": "CHANGE-TRAINING-1234"
}
~~~

**Không dùng JSON này để import:** size/hashes giả, và không liệt kê chữ ký, bundles, VEX/scan, file inventory đầy đủ. Trong hệ thật phải có cơ chế canonicalization/byte-exact signing đã được chuẩn hóa; ký raw bytes của file manifest với tool/algorithm được chính sách chấp thuận và không tự tái-serialize JSON rồi giả định chữ ký còn đúng.

### 8.2. Ràng buộc artifact/subject

SBOM/provenance/signature thường có trường hoặc envelope liên kết với **subject digest**. Bằng chứng cho `sha256:A` không tự động hợp lệ với image `sha256:B`, ngay cả khi tag/source repository giống nhau. Intake phải kiểm đồng thời:

1. Hash của từng file đã chuyển.
2. Chữ ký và quyền của signer trên inventory.
3. Subject digest được khai trong từng evidence statement.
4. Digest OCI source/index/platform images đọc lại từ archive.
5. Digest thực của image trong registry đích và mapping sau chuyển đổi.

### 8.3. Không nhầm manifest ID và file name

`reader.oci.tar` có thể bị ghi đè hoặc rename. Dùng `transferId` và **content digest** làm định danh, cộng với protected storage, immutable audit ID và policy decisions. Tránh đặt tên file là “approved.tar” rồi dùng chữ “approved” làm tín hiệu tin cậy.

### 8.4. Không có chữ ký đúng → dừng

Nếu manifest hoặc evidence không có signature hợp lệ/không có trust root được phép, kết quả là `UNVERIFIED`/`REJECT`, **không** tự gán `PASS` vì file hash và tên signer khớp. Với môi trường quy định air-gap nghiêm ngặt, quyết định exception phải explicit theo policy và thông thường không đưa artifact vào production.

## 9. Tại vùng build: khóa source digest trước khi xuất

### 9.1. Trình tự release ở đầu nguồn

1. Xác định commit/tag source, repo, builder identity và workflow được bảo vệ.
2. Build image theo pipeline có kiểm soát; ghi builder/tool version và input materials.
3. Resolve tag thành **immutable OCI index/manifest digest**, không tin tag đơn lẻ.
4. Kiểm platforms được build đúng node architecture đích.
5. Quét image và base layers theo policy; tạo SBOM, provenance, các statements có subject digest đúng.
6. Ký image/evidence bằng trusted signing workflow và tạo offline verification material khi cần.
7. Duyệt release bằng Security/release owner, không đồng nhất chữ ký CI với quyết định approval cuối.
8. Export image graph + signatures/referrers + metadata thành transfer kit.
9. Hash/niêm phong inventory và chuẩn bị kênh chuyển độc lập.

### 9.2. Ví dụ lệnh xem image trước xuất — không thực thi trong bài

~~~bash
# REFERENCE COMMANDS ONLY. Requires authorized source access.
# Replace placeholders and pin the actual tool versions.
skopeo --version
skopeo inspect --raw docker://registry.source.example/team/reader:2.4.1 > source-manifest.json
sha256sum source-manifest.json

# Do not assume a SHA over a reserialized JSON matches registry descriptor.
# Compare the raw digest/manifest/index reference accepted by the registry/tool.
~~~

**Lưu ý:** raw manifest bytes từ registry là chủ đề cần hash khi kiểm digest; nếu tool hiển thị/định dạng lại JSON, digest có thể đổi. Điều quan trọng là **digest được resolve theo registry/OCI descriptor** và platform manifest digests, không tự tin ở tên file `source-manifest.json`.

### 9.3. Khi build đa kiến trúc

Kiểm index có đúng platform tuples (`os`, `architecture`, `variant` khi cần). Có thể có nhiều descriptors khác như attestations hoặc platform-specific metadata. Trước export, ghi nhận exact index digest, child digests, layer blob counts/sizes và runtime compatibility. Không chỉ kiểm binary chạy trên laptop xuất image.

### 9.4. Tránh “build lại trong air gap” khi bài toán là vận chuyển artifact

Rebuild từ source trong vùng đích có thể hợp với một mô hình supply chain khác nhưng **tạo artifact mới** và có thể thay digest vì timestamps, builder, base images hoặc dependencies. Nếu quyết định build lại, phải có provenance/trust policy của vùng đích; không gọi digest mới “giữ nguyên” mà không có kiểm soát byte-level reproducibility.

## 10. Export OCI image đúng platform và metadata

### 10.1. Lệnh tham khảo với `skopeo`

~~~bash
# PSEUDO-WORKFLOW for authorized export environment.
# Check the exact skopeo version, oci-archive transport and manifest preservation
# before using. SOURCE_DIGEST must be a REAL digest from a trusted resolution.
skopeo copy --all \
  docker://registry.source.example/team/reader@sha256:SOURCE_DIGEST \
  oci-archive:reader.oci.tar:reader-export

# Local transfer file integrity after export:
sha256sum reader.oci.tar
~~~

Đây là **cú pháp tham khảo**, `SOURCE_DIGEST` là placeholder không hợp lệ. Cần kiểm hành vi tool thực tế: hỗ trợ đa manifest, giữ media types, cách đặt reference, có chuyển đổi/re-compress hay không. `--all` giúp copy multi-arch khi tool hỗ trợ, **không bảo đảm** signatures/SBOM/referrers được mang theo.

### 10.2. Docker archive không tự là OCI archive

~~~bash
# Docker-native workflow for a DOCKER archive, not an OCI layout archive:
docker save -o reader-docker.tar registry.source.example/team/reader:2.4.1

# In a separate approved environment with Docker:
docker load -i reader-docker.tar
~~~

Lệnh chỉ để nhận biết định dạng và cần nguồn image có thật. `docker load` không phải cách chung để import mọi `oci-archive`. Sau `docker load` cần inspect lại image/config/platform/digest ở registry đích; không dùng Docker image ID như bằng chứng thay cho OCI manifest/index digest.

### 10.3. Không dùng `tar xf` không kiểm soát

Không giải nén archive không tin cậy lên filesystem nhạy cảm. Tar có thể chứa paths tương đối, traversal `../`, symlinks/hardlinks hoặc file modes không mong muốn. Nếu phải kiểm offline, dùng isolated staging directory và **validator có giới hạn số file, size, path types** trước khi extraction, hoặc dùng OCI-aware tooling đã được duyệt.

### 10.4. Không chấp nhận media không rõ loại

Một file kết thúc bằng `.tar` không chứng minh nó là Docker archive hay OCI archive. Intake phải inspect định dạng theo parser được quản trị, kiểm media type và OCI descriptor graph, không chạy shell scripts/README từ media hoặc dùng file extension làm quyết định trust.

## 11. SBOM: inventory đúng subject, đúng thời điểm

### 11.1. SBOM là gì?

**Software Bill of Materials** mô tả những thành phần phần mềm quan sát/khai báo trong một artifact. Các định dạng phổ biến gồm **SPDX** và **CycloneDX**. SBOM có thể chứa packages, versions, paths, licenses, hashes, relationships và document metadata tùy scanner/format.

SBOM giúp xác định blast radius khi CVE mới được công bố, nhưng **không** khẳng định image không có malware, không có dependency ẩn hoặc không chứa lỗ hổng. Coverage phụ thuộc scanner, artifact type, container layers, build pipeline và thời điểm scan.

### 11.2. Liên kết SBOM với OCI digest

Một SBOM JSON tự thân có hash file, nhưng để tin rằng nó mô tả đúng image phải có **subject-binding statement** hoặc metadata/attestation đã ký. Nếu image đổi manifest digest sau import, phải kiểm xem SBOM có còn mô tả đúng nội dung/bytes và policy cho phép ánh xạ hay không; không gán SBOM theo tag cũ không kiểm.

### 11.3. Bằng chứng SBOM nên ghi

~~~text
SBOM file digest + format/version:
Subject OCI index or per-platform image digest:
Generator name/version/configuration:
Generation time and scanning mode:
Component coverage and known blind spots:
Signature/attestation identity and verification result:
Relationship to build provenance and source commit:
Approval policy/checkpoint:
~~~

### 11.4. Khi import image được đổi digest

Nếu content/mime/recompression thay đổi, OCI manifest digest có thể khác. Không tự ghi lại trường `subject.digest` trong SBOM/attestation đã ký: thao tác đó sẽ phá chữ ký hoặc tạo tuyên bố mới không có nguồn. Phải:

1. Cố giữ nguyên OCI graph nếu quy trình cho phép.
2. Ghi rõ source→destination digest mapping và bằng chứng vì sao đổi.
3. Kiểm lại nội dung image và chỉ chấp nhận theo **policy cụ thể**.
4. Khi cần, tạo **attestation/promotion statement mới của tổ chức đích** với subject digest mới, liên kết evidence gốc, signer và authority rõ ràng.

### 11.5. Không nhầm VEX với tuyên bố “không có CVE”

**Vulnerability Exploitability eXchange (VEX)** có thể giải thích vì sao một CVE đối với thành phần xác định không ảnh hưởng artifact cụ thể theo điều kiện nhất định. Đây là statement cần producer/trust/policy/justification phù hợp; không tự chấp nhận mọi VEX nói `not_affected` hoặc bỏ scan vì có VEX.

## 12. Vulnerability scan trong air gap: DB là bằng chứng theo thời điểm

### 12.1. Vấn đề không có Internet

Scanner offline không tự cập nhật advisory/CVE DB. Việc scan PASS chỉ có ý nghĩa trong **phạm vi database snapshot, scanner version, policy và thời điểm** đã dùng. DB snapshot quá cũ có thể bỏ sót CVE công bố sau lần cập nhật.

### 12.2. Hai chiến lược scan bổ sung

| Vùng | Trọng tâm | Hạn chế |
|---|---|---|
| **Nguồn có kết nối** | Scan release artifact với DB mới và attestation tại thời điểm export | Không bảo đảm các CVE mới sau ngày export |
| **Vùng đích air gap** | Re-scan bằng DB snapshot được nhập qua kênh kiểm soát, verify đúng digest và policy | Freshness giới hạn bởi chu kỳ nhập DB |

Thực hành phù hợp là duy trì cả hai khi rủi ro/yêu cầu cho phép. **Không** coi kết quả scan nguồn là trạng thái bảo mật vô thời hạn.

### 12.3. Quản lý DB snapshot

Lưu `dbProvider`, `dbVersion`/snapshot ID, thời gian tạo, thời gian nhận, digest/chữ ký package, scanner version, policy ID và **maximum acceptable age** theo mức rủi ro. Không dùng riêng tên `latest-db.zip`.

### 12.4. CVE critical mới trong thời gian vận chuyển

Khi một CVE critical xuất hiện giữa lúc ký release và nhập vùng đích, scan evidence cũ vẫn có thể hợp lệ về lịch sử nhưng **không đủ cho quyết định triển khai hiện tại**. Intake cần policy freshness/hold/re-scan, đánh giá exploitability và có quyền từ chối khi DB vượt tuổi.

### 12.5. “No findings” không đồng nghĩa “no risk”

Scan có thể bỏ qua binary tự biên dịch, packages từ source, dependencies động hoặc component không được nhận diện. Gắn scanner coverage và SBOM context; kết hợp hardening, provenance, review và runtime monitoring.

## 13. Provenance và SLSA/in-toto: nguồn gốc builder

### 13.1. Provenance trả lời điều gì?

Build provenance có thể ghi **subject digest, builder identity, source repository/commit, workflow/run ID, build parameters, materials và build environment context** theo chuẩn cụ thể. SLSA/in-toto là các hệ sinh thái dùng statements với **subject** và **predicate**, thường được đóng trong signed envelope/attestation.

Provenance không tự làm build an toàn: một pipeline bị chiếm quyền vẫn có thể tạo statement ký bằng authorized credential. Cần trust vào **builder isolation, identity, workflow permissions, protected branches/tags và release approvals**.

### 13.2. Điều verify phải đối chiếu

| Trường/khái niệm | Câu hỏi |
|---|---|
| `subject.digest` | Có khớp image OCI digest được phê duyệt không? |
| Builder identity | Có thuộc danh sách builders được phép không? |
| Source repo/commit | Có phải repo và commit/tag đã được review không? |
| Workflow/run | Có protected build workflow, build ID/trace và inputs tin cậy không? |
| Materials | Base images/dependencies có pin và từ nguồn được phép không? |
| Timestamp/evidence | Có trong khoảng release/change và được xác minh theo trust model không? |
| Signer/attestation | Chữ ký được xác minh offline bằng chain/identity và policy hợp lệ không? |

### 13.3. Hậu kiểm khi đổi registry

Provenance subject digest của source vẫn là tuyên bố lịch sử. Nếu destination digest khác, không sửa provenance ký sẵn; giữ provenance gốc và tạo **import/promotion attestation** riêng nêu mapping, import tool/config/version, người duyệt và verification results.

## 14. Chữ ký image: kiểm thuật toán thôi chưa đủ

### 14.1. Chữ ký phục vụ ba việc

- Kiểm bytes/descriptor/statement chưa bị thay sau khi ký.
- Chứng minh signer có quyền dùng private key/identity tương ứng **vào thời điểm và ngữ cảnh** theo trust policy.
- Cho phép CI/intake/admission đưa ra quyết định chấp nhận/từ chối dựa trên identity, repository, builder và provenance.

**Không bảo đảm** image không chứa logic độc hại hoặc signer không bị compromise.

### 14.2. Trusted public key vs keyless

**Key-pair signing**: bên đích đã có public key được phê duyệt/được pin fingerprint và policy xác định khóa đó được phép ký artifact nào. Đây thường là lựa chọn **dễ xây offline** hơn, dù vẫn cần quản lý revocation/rotation/timestamp.

**Keyless Sigstore**: thường dùng chứng chỉ ngắn hạn được cấp dựa trên OIDC identity (Fulcio) và transparency log (Rekor) hoặc bằng chứng tương đương tùy giải pháp/phiên bản. Offline verification cần **bundle chứa đúng chứng cứ** và **trusted roots/certificates/log keys/identity policy** đã có sẵn. Không mặc định `cosign verify` sẽ không truy cập Internet ở mọi version.

### 14.3. Đừng copy private key vào USB cùng image

Nếu image + chữ ký + private signing key cùng nằm trên media, người chiếm media có thể ký lại artifact thay thế. Khóa tạo chữ ký phải được kiểm soát độc lập, và bên nhận chỉ tin **public trust roots** đã được quản trị.

### 14.4. Quyết định signer quyền hạn

Một signer đúng thuật toán nhưng không nằm trong allowlist production phải bị từ chối. Policy cần ràng buộc **repo/workflow/issuer/subject hoặc public-key identity** với tenant/environment. Chữ ký được tạo bằng khóa thử nghiệm không được chấp nhận chỉ vì `VALID_SIGNATURE=true`.

## 15. Xác minh Sigstore/cosign trong vùng không có Internet

### 15.1. Điều kiện tiên quyết

Một verifier **thực sự offline** không được lén gọi Fulcio/Rekor/CT log, registry công cộng, OIDC, metadata endpoints hoặc NTP Internet khi đang quyết định trust. Trước ngày chuyển, cần chuẩn bị:

- Chính xác phiên bản `cosign`/verifier, `oras` hoặc tool được dùng.
- Public key/root certificates/issuer policies và trusted identity constraints đã nhập theo quy trình độc lập.
- Signature payload/envelopes, certificate chain, **bundle** chứa các bằng chứng cần thiết nếu workflow keyless.
- Có thể có transparency log signed entry/inclusion proof và integrated timestamp, hoặc trusted timestamp RFC 3161 theo policy.
- Subject OCI digest và registry/repository policy.
- Policy xác định khi nào cần log proof, khi nào cho phép key-pair signing không có transparency evidence.
- Clock/timestamp validation strategy và certificate validity/revocation policy.

**Không giả định** mọi dạng bundle ở mọi phiên bản `cosign` đều đủ để verify hoàn toàn offline. Chạy rehearsal theo release/version của verifier và chuẩn trust của tổ chức.

### 15.2. Thứ tự verify

~~~text
File integrity (bundle + signature + statement hash)
  -> Parse signed envelope / detached signature
  -> Cryptographic signature verified
  -> Trusted public key or issuer root verified
  -> Identity: expected repo/workflow/subject/issuer
  -> Timestamp/cert validity/transparency evidence (if required)
  -> OCI image digest/attestation subject matches exact artifact
  -> Policy: acceptable builder/source/commit/approval/expiry
  -> Record decision, verifier version, trust-root version
~~~

Đạt bước ký số không có nghĩa đạt bước authorization. Nếu source identity bị lệch hoặc subject không khớp, phải **FAIL CLOSED**.

### 15.3. Ví dụ lệnh dạng phiên bản-phụ-thuộc

~~~bash
# REFERENCE ONLY: signing tool flags/bundle formats differ across cosign releases.
# Check the exact cosign release's documentation before running.
cosign version

# For a locally stored BLOB + its offline verification bundle, one workflow
# may use 'verify-blob' with a pre-approved public key:
cosign verify-blob \
  --key /trusted/keys/release.pub \
  --bundle /quarantine/evidence/transfer-bundle.json \
  /quarantine/transfer-manifest.json
~~~

Ví dụ này **không phải lệnh chạy sẵn**: paths chỉ minh họa, chưa có signed bundle, và cách khai báo bundle/`--offline`, keyless identity/issuer flags có thể khác giữa `cosign` versions. Phải test rằng quá trình **không phát sinh network request** và đầu ra bao gồm đúng signer, subject, policy/trust checks trước khi đưa vào môi trường air-gapped.

### 15.4. Image signature khác blob signature

`cosign verify-blob` trên transfer manifest **không phải** phép xác minh OCI image signature. Image signatures có thể được phân phối như OCI artifacts/referrers hoặc layout khác; verifier phải hiểu **subject OCI digest** và nơi lấy signature/attestation từ mirror/local evidence. Nếu artifact đã re-tag/copy/convert, cần bind đúng destination image digest hoặc duy trì signed source-to-destination mapping.

### 15.5. Policy không cho phép online fallback

Một verifier offline bị lỗi vì thiếu root/bundle **không** được “khắc phục” bằng cách tạm bật Internet hoặc cài `insecure-skip-verify`. Giữ artifact ở quarantine, bổ sung trust evidence qua quy trình đã phê duyệt hoặc từ chối import.

## 16. Log transparency, timestamp và tính mới của trust

### 16.1. Vì sao keyless khó hơn offline?

Một keyless signature có thể dựa vào:

- OIDC identity và issuer đã được xác thực.
- Chứng chỉ ngắn hạn do CA tin cậy cấp.
- Chứng cứ timestamp/log để chứng minh lúc ký nằm trong khoảng hiệu lực.
- Trust roots/log public keys và chính sách xác minh identity.

Vùng air gap không thể giả định sẽ tra Rekor/Fulcio trực tiếp. **Bundle** có thể cung cấp những proof cần thiết, nhưng yêu cầu cụ thể tùy format/tool/policy. Không chấp nhận `certificate expired now` hay `certificate valid at signing time` theo suy đoán; phải kiểm signed timestamp/integrated time và policy tương ứng.

### 16.2. Inclusion proof không phải mọi thứ

Một mục log với signed entry timestamp và proof có thể chứng minh thông tin về việc ghi log, nhưng log inclusion không tự bảo đảm builder đáng tin hay source commit đã được review. Cần kết hợp issuer identity, certificate chain, subject digest, provenance và business policy.

### 16.3. Đồng hồ air gap

Clock drift có thể ảnh hưởng certificate validity, timestamps, scanner DB age, approval expiry và audit event correlation. Không tự tin vào đồng hồ file mtime trên USB như trusted time. Thiết kế nguồn thời gian nội bộ được quản lý, kênh cập nhật trust và chính sách cho timestamp evidence; ghi nhận độ lệch/uncertainty khi cần.

### 16.4. Key rotation/revocation

Nếu khóa ký bị lộ, những artifacts ký bằng khóa đó có thể cần:

1. Xác định thời gian/phạm vi ảnh hưởng.
2. Cập nhật signed trust policy/denylist theo nguồn độc lập.
3. Thu hồi quyền ký và giám sát artifact ingress.
4. Kiểm lại những image đã promote/running, không chỉ chặn lô mới.
5. Chuyển public trust material mới qua air gap với chain-of-custody.
6. Ghi quyết định có tiếp tục tin chữ ký lịch sử hay không theo incident policy và trusted timestamps.

Trong môi trường offline, revocation không lan truyền tức thời: phải có **kênh update tin cậy có lịch và cơ chế emergency**.

## 17. Registry signatures, OCI referrers và bằng chứng đi kèm

### 17.1. Vì sao copy image một lần chưa đủ?

Image manifest có digest `sha256:A`; SBOM signature hoặc provenance có thể là artifact **riêng** tham chiếu đến `A` bằng subject descriptor. Một lệnh copy image có thể chỉ mang **image graph**, không mang referrers. Trong một số workflows, Cosign legacy signatures dùng tag theo digest thay vì OCI referrers. Vì vậy phải inventory đủ mọi evidence và biết registry đích có hỗ trợ.

### 17.2. Ma trận khám phá bằng chứng

| Bằng chứng | Có thể được lưu ở đâu? | Phải xác minh gì? |
|---|---|---|
| OCI image signature | Registry referrer/legacy signature tag hoặc bundle | Signature subject, signer, trust policy |
| SBOM | OCI artifact/referrer hoặc standalone JSON file | SBOM digest + signed subject binding |
| SLSA provenance | In-toto statement/attestation artifact | Builder/source/commit/subject |
| Vulnerability scan | CI report/OCI attestation | Scanner/DB snapshot/age, đúng digest |
| Release approval | Signed transfer decision/attestation | Approver scope/time/policy |
| Import decision | Internal attestation/audit ledger | Destination digest, verifier findings và owner |

Không dựa vào một discovery endpoint khi source hoặc đích chưa hỗ trợ cùng chuẩn. Tool versions và registry implementation phải được ghi trong transfer plan.

### 17.3. Nghĩa của “copy all”

`skopeo copy --all` là tùy chọn liên quan tới **multi-image/multi-architecture manifests** trong image copy workflow. Nó **không nên được hiểu** là “mọi chứng cứ chữ ký/SBOM/provenance của registry đều đi kèm”. Cần thao tác riêng cho OCI artifacts và đúng transport của chúng.

### 17.4. Tên repository và quyền

Nếu signature được lưu trong registry repository gắn với source name, đổi tên repository khi import có thể làm cơ chế discovery kiểu legacy không tìm thấy evidence. Chọn import layout, referrer support và verification semantics **trước khi** chuyển media. Mọi tool được phép đọc/ghi registry đích phải chịu RBAC và credentials riêng.

### 17.5. Sau import phải tái khám phá

Trong đích, enumerate lại artifact signatures/attestations cho **digest thực**, verify từng signature/subject và so số lượng/type mong đợi. Thiếu một SBOM hoặc một platform image phải là cảnh báo hoặc blocker theo policy, không lặng lẽ deploy.

## 18. Chain of custody khi chuyển bằng media hoặc kênh một chiều

### 18.1. Quy trình media

1. Export package vào thiết bị/cổng kiểm soát được chỉ định.
2. Hash và ký transfer inventory; khóa artifact set/đặt read-only nếu công nghệ hỗ trợ.
3. Gán transfer ID, media serial, phiên bản, người giao, thời gian và seal ID.
4. Ghi ai có quyền mang media và tuyến đường đã được duyệt.
5. Tại đầu nhận, kiểm seal/media ID, so inventory và kiểm security intake.
6. **Quarantine** trước; không gắn thẳng media vào node Kubernetes production.
7. Verify hashes và chữ ký, subject/OCI graph, malware scan khi công cụ/chính sách cho phép.
8. Lưu evidence và quyết định reject/accept; chỉ sau PASS mới import vào staging.

### 18.2. Hai-person review

Với môi trường nhạy cảm, hai-person control giúp giảm rủi ro một người tự xuất, tự mang, tự duyệt rồi tự promote image. Nhưng đó không thay cryptographic verification; approvals phải có principal, thời gian và scope có thể kiểm toán.

### 18.3. Không chạy code từ media

Không tự động thực thi `install.sh`, autorun hoặc binary có sẵn trên USB chỉ vì nằm trong bộ chuyển. Công cụ xác minh ở đầu nhận phải được cài theo supply-chain tin cậy **của vùng đích**; không dùng executable mới từ chính media chưa được duyệt để “kiểm media”.

### 18.4. Data diode không xác thực dữ liệu

Một channel chỉ truyền một chiều giúp hạn chế mạng tương tác nhưng vẫn có thể truyền **dữ liệu độc hại** nếu producer compromise. Cần serialization validation, content trust, format validation, signed inventory và audit như media transfer.

### 18.5. Ghi nhận lỗi

Nếu seal bị rách, media ID không khớp, mất file hoặc checksum fail, giữ trong quarantine, báo incident và xin lô mới. Không sửa `manifest.json` cho khớp file rồi ký lại bằng khóa đầu nhận nếu không có provenance/mapping được duyệt.

## 19. Quarantine: an toàn parser, archive và filesystem

### 19.1. Không import trực tiếp vào registry production

Quarantine là vùng có quyền tối thiểu, không giữ production credentials và không cho file untrusted chạm runtime sockets. Kiểm archive bomb, số lượng files, size và tên file trước khi parse/giải nén. Giới hạn CPU/memory/time của scanners theo sandbox policy để tránh DoS.

### 19.2. Rủi ro archive traversal

Một tar không tin cậy có thể chứa `../outside`, absolute paths, symlinks, hardlinks, special files hoặc cực nhiều files. Parser/extractor sai có thể ghi ra ngoài thư mục quarantine. Dùng các tool được kiểm thử và **không giải nén media vào `/` hay `/var/lib/containerd`**.

### 19.3. Integrity vs malware scanning

Checksum PASS chỉ cho thấy bytes khớp với expected hash tin cậy; malware scan là kiểm tra bổ sung với signature/heuristic DB có tuổi. Malware scanner có thể không hiểu layer filesystem, encrypted payload hoặc malicious logic hợp lệ về signature. Chạy cả hai theo threat model nhưng không nhầm công dụng.

### 19.4. Failed artifact evidence

Giữ immutable digest, transfer ID, lý do reject, timestamps, scanner/verifier version và custody records; không đưa payload chưa phê duyệt vào registries dành cho workload. Xử lý retention của media bị lỗi theo policy pháp lý và incident response.

## 20. Intake offline: quy tắc PASS/FAIL rõ ràng

### 20.1. Decision gates

| Gate | PASS khi | FAIL/HOLD khi |
|---|---|---|
| Media identity | Serial/seal/transfer ID được đối chiếu | Mất seal hoặc custody không giải thích được |
| Archive integrity | File bytes/size đúng **signed manifest** | Hash/size mismatch |
| Signature trust | Signature và identity/issuer/root phù hợp policy | Chữ ký sai hoặc signer không có quyền |
| OCI graph | Descriptors/blobs/platforms đủ và digests đúng | Layer thiếu, platform sai, media type bất ngờ |
| SBOM | Đúng format, đúng signed subject, coverage đạt | SBOM của digest khác hoặc không có nếu bắt buộc |
| Provenance | Subject, builder, commit, workflow được phép | Builder không được duyệt hoặc không bind digest |
| CVE/freshness | Report và DB snapshot trong SLA, exceptions hợp lệ | Critical finding chưa xử lý, DB quá cũ |
| Release approval | Ticket, signer, scope, expiry hợp lệ | Chưa duyệt hoặc ngoài environment |
| Destination import | Digest/platform/referrers verified, mapping rõ | Silent conversion hoặc thiếu evidence |
| Promotion | Policy decision được ghi vào audit và registry controls | Bất kỳ mandatory gate không đạt |

### 20.2. Không “pass một phần” bằng cảm tính

Nếu thiếu SBOM bắt buộc, trust roots chưa sẵn sàng hoặc CVE DB hết hạn, kết luận là `HOLD` hoặc `REJECT` theo policy. Một operator không nên sửa `policy.json` để bỏ qua gate cho kịp deadline; chỉ áp exception có governance và thường không với mandatory signature trust.

### 20.3. Lưu quyết định có thể tái kiểm

~~~text
Transfer ID and received media:
Verifier name/version and offline mode:
Trust root fingerprint/policy version:
Signing identity/issuer and result:
Source OCI index/manifest and platform digests:
File inventory checksum results:
SBOM + provenance + scan/VEX subject digests:
Vulnerability DB snapshot ID and age:
Destination index/manifest digest after import:
Promotion approval, time, operator:
Exception IDs / expiry:
Overall PASS / HOLD / REJECT:
~~~

## 21. Nhập image vào registry nội bộ

### 21.1. Phân tách staging và production

Thiết lập **intake staging registry/repository** chỉ có quyền push/import cho pipeline được phép. Production registry/repository chỉ chấp nhận promotion đã qua verification gates và quyền duyệt. Không cấp Kubernetes nodes quyền push vào repository production.

### 21.2. Lệnh tham khảo cho OCI archive

~~~bash
# REFERENCE ONLY, for an approved staging host with skopeo and registry creds.
# Archive has already passed quarantine verification.
# Check tool version/transport/supported manifest conversions first.
skopeo copy --all \
  oci-archive:/quarantine/reader.oci.tar:reader-export \
  docker://registry.internal.example/staging/reader:intake-TR-0007

# Re-inspect destination manifests/index and platform list, then compare
# with the transfer manifest and signed subject before any promotion.
skopeo inspect --raw docker://registry.internal.example/staging/reader:intake-TR-0007
~~~

Đây là ví dụ có placeholders, không chạy nguyên mẫu. Phải cấu hình **TLS trust và credentials an toàn**; tránh `--tls-verify=false`, không in password trong command/history. Việc import có thể thay bytes/OCI digest nếu tool làm format conversion/recompression; kiểm **source và destination** cụ thể.

### 21.3. Digest preservation và mapping

Nếu source OCI digest bằng destination digest, vẫn phải kiểm image artifact graph, signature/subject và policy. Nếu digest khác:

- HOLD vì signed evidence có thể đang bind vào source subject.
- Phân tích vì sao: media type, compression, manifest serialization, tool/registry compatibility.
- Không sửa file chữ ký/SBOM/provenance đã ký.
- Tạo mapping có bằng chứng **semantic equivalence chỉ khi policy và kỹ thuật cho phép**; tốt nhất chuyển không đổi bytes khi khả thi.
- Nếu cần, quét/xác minh lại destination artifact và tạo signed promotion attestation mới cho destination digest.

### 21.4. Không dùng tag để “đúng digest” bằng lời nói

`docker tag reader:2.4.1 registry.internal.example/reader:approved` chỉ thay name/reference trong local daemon. Tag `approved` vẫn mutable nếu registry policy không khóa; Kubernetes manifest nên dùng **internal repository@sha256:verified_digest** và release lock file.

### 21.5. Private registry credentials

Chỉ pipeline importer có quyền push vào staging. Promoter có quyền promote theo approval, application nodes/ServiceAccounts chỉ pull cần thiết. Dùng TLS nội bộ với CA/certificate lifecycle rõ, Kubernetes `imagePullSecrets` hoặc node credential provider phù hợp; không đưa private registry password vào image hoặc transfer media.

## 22. Kubernetes trong vùng cách ly: từ registry đến Pod

### 22.1. PodSpec dùng internal digest

~~~yaml
# TEMPLATE ONLY. Replace digest with a real 64-hex SHA-256 and verify Runtime.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: secure-reader
  namespace: training
spec:
  replicas: 2
  selector:
    matchLabels:
      app: secure-reader
  template:
    metadata:
      labels:
        app: secure-reader
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.internal.example/approved/reader@sha256:VERIFIED_DESTINATION_DIGEST
          imagePullPolicy: IfNotPresent
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 32Mi
~~~

`imagePullPolicy: IfNotPresent` là một **lựa chọn vận hành có điều kiện**, không phải yêu cầu chung của air gap. Nó có thể dùng cache sẵn trên node; nếu policy cần luôn xác thực/pull registry nội bộ, dùng `Always` theo registry connectivity và admission support. **Digest pinning và verified registry** vẫn là cơ sở, không nhầm caching với content trust. Không phụ thuộc defaults của tag `latest`.

### 22.2. Các phụ thuộc ngoài image

Ngay cả khi image đã có trong registry nội bộ, workload vẫn có thể cần:

- ImagePullSecrets hoặc node credential provider và trust CA nội bộ.
- DNS/Kubernetes API trong cluster, CRI/containerd/CRI-O registry config.
- CNI, CSI, container runtime images, pause sandbox image đúng đường nội bộ.
- Base/sidecar/init images, admission webhook images, Helm/Kustomize chart dependencies.
- ServiceAccount tokens, certificates, external KMS/secret providers nội bộ.
- Metrics/logging/security scanners và vulnerability DB snapshots nội bộ.

Một Pod chỉ có app image được mirror nhưng init/sidecar/CSI image vẫn trỏ registry công cộng sẽ fail trong môi trường không có egress.

### 22.3. Đừng nhầm digest với network isolation

Pod pin internal digest vẫn có thể bị SSRF, lộ credentials hoặc truy cập endpoint không được phép nếu không có CNI NetworkPolicy/app authorization. Chặn outbound Internet là đặc tính ranh giới mạng, không tự chặn lateral movement bên trong cluster.

## 23. Admission và kiểm chứng tại thời điểm triển khai

### 23.1. Không chỉ verify lúc copy

Một artifact có thể được xác minh đúng tại cửa nhập, nhưng tag/repository/permission bị thay sau đó. Khi deployment, admission nên kiểm **internal image digest** cùng policy approval, trusted signer/attestation subject hoặc signed promotion decision được lưu/tra tại vùng air gap.

### 23.2. Các lớp policy

| Lớp | Quy tắc gợi ý | Chủ sở hữu |
|---|---|---|
| Source CI | Build từ protected workflow, scan/SBOM/provenance và ký | DevSecOps release |
| Transfer | Signed inventory, hashes, custody và malware quarantine | Transfer/intake team |
| Import gate | Offline verification, freshness và digest mapping | Security + Registry |
| Registry | Immutable digest promotion, push/pull RBAC, TLS | Platform |
| Kubernetes admission | Chỉ cho approved repo@digest và verified promotion record | Cluster security |
| Runtime | Non-root, PSA, seccomp/LSM, NetworkPolicy, no hostPath | Application/SRE |

### 23.3. Kyverno/OPA/Gatekeeper/ValidatingAdmissionPolicy

Các công nghệ này có thể dùng để kiểm Pod image references, allowlists, policy decisions và các điều kiện khác. **Không khẳng định** tất cả tự tích hợp cosign keyless offline: version, plugin/webhook, registry credential, trust roots, cache và referrer backend đều quan trọng.

Ví dụ **quy tắc khái niệm**, không phải YAML API hợp lệ:

~~~yaml
# POLICY DESIGN SKETCH, NOT A Kubernetes AdmissionPolicy resource.
airgap_deployment_policy:
  only_registry_hosts:
    - registry.internal.example
  require_immutable_digest: true
  require_verified_transfer_decision: true
  require_allowed_builder_and_signer: true
  require_fresh_scan_at_import: true
  require_destination_digest_subject_binding: true
  default_on_missing_evidence: DENY
  reject_untrusted_signature_roots: true
  reject_external_runtime_fetches: true
~~~

Khi triển khai thật, phải chuyển thành schemas và policy engines phù hợp, thử workload mutations, init/ephemeral containers, admission timeouts và exception governance. **Không** dùng label do client tự đặt như `verified=true` làm bằng chứng mật mã.

### 23.4. Admission không gọi Internet

Nếu verification webhook cần Rekor/Fulcio/công khai online mỗi lần tạo Pod, nó sẽ fail trong air gap hoặc gây timeout. Thiết kế verifier offline, đồng bộ trust/cert/bundle/promotion data đã duyệt hoặc cache đáng tin nội bộ. Test bằng **egress-denied environment** và quan sát network attempts, không chỉ chạy ở laptop có mạng.

### 23.5. Fail-open và fail-closed

Một admission failure vì offline verifier không sẵn sàng có thể được cấu hình fail-open nếu webhook `failurePolicy: Ignore` hoặc logic tương đương. Điều đó có thể làm giảm bảo vệ. Các namespace nhạy cảm thường cần **fail-closed**, nhưng phải thiết kế HA, readiness, timeout, emergency approval và SLO để không vô tình gây outage diện rộng.

### 23.6. Các image phụ

Kiểm mọi image references: app, init/sidecar, ephemeral containers, Jobs/CronJobs, system agents, admission controller và CSI/CNI. Nếu chỉ kiểm Deployment app image, một init container có thể kéo artifact chưa được xác minh từ nơi khác.

## 24. Thiết kế registry nội bộ và các mirror

### 24.1. Không giả định có một registry là đủ

Air-gapped cluster thường cần các repositories chứa:

- Application images ở các môi trường staging/approved.
- Runtime/sandbox/pause images.
- CNI/CSI/Ingress/service mesh/monitoring images.
- Helm charts/OCI artifacts nếu tổ chức dùng registry làm chart store.
- Admission/webhook/scanner images và virus/CVE DB artifacts.
- Base images đã được phép cho builder nội bộ (nếu build offline).
- Signed attestations/SBOM/referrer manifests và records liên quan.

### 24.2. Kiến trúc quyền

~~~text
offline-importer: push vào staging repository, không tự promote production
security-verifier: read staging and evidence, write signed decision records
release-promoter: promote exact approved digests theo change approval
k8s-node-pull: chỉ pull approved repositories/digests
app-pod: không có registry admin/push credentials
auditor: chỉ đọc immutable evidence và approval history
~~~

Không đặt registry admin password trong namespace app, ConfigMap hoặc container ENV. Dùng identities riêng, ít quyền nhất, token TTL/rotation và TLS trust của registry nội bộ.

### 24.3. Content-addressability và tag immutability

Khi registry lưu manifest qua digest, client có thể tham chiếu immutable digest. Tags là nhãn mutable trừ khi registry có tag immutability policy. Dù bật tag immutability, Pod nên pin verified digest và admission kiểm approved subject khi môi trường yêu cầu.

### 24.4. Registry mirroring không đồng nghĩa backup

Mirror có thể đồng bộ blobs/manifests nhưng thiếu referrers, scan reports, trust metadata hoặc custody ledger. Backup phải xét **registry databases, blob storage, retention/garbage collection, access control và cryptographic evidence records**; test restore và re-verification trong vùng cách ly.

### 24.5. Không dùng `insecure registry` để sửa TLS

Nếu Kubernetes node không pull được image vì lỗi x509, sửa CA/certificate SAN, private registry trust và credential provider; không bật insecure HTTP hay vô hiệu TLS verification trên toàn node. Trong air gap vẫn tồn tại MITM/lateral risk bên trong mạng nội bộ.

## 25. Dependency closure: image ứng dụng không phải toàn bộ bản phát hành

### 25.1. Tại sao Pod thất bại dù app image đã nhập?

Ví dụ:

- `initContainers` kéo một image từ Docker Hub.
- CSI node plugin kéo sidecar image từ registry công cộng.
- Admission webhook Deployment tồn tại nhưng chưa có image.
- Kubelet cần sandbox/pause image không có trong mirror.
- Helm chart/CRDs có remote dependencies.
- App runtime tải model weights, plugins, JavaScript/CDN assets, geo-IP DB hoặc CA update trực tiếp từ Internet.
- Healthcheck/telemetry SDK phụ thuộc public API không thể truy cập.

Air gap cần **đóng toàn bộ dependency graph**, không chỉ image repository của container chính.

### 25.2. Release inventory mở rộng

~~~text
Application manifest images (app/init/sidecar/ephemeral):
System images (CNI/CSI/ingress/admission/monitoring):
Sandbox/pause images and CRI images:
Helm charts / OCI artifacts / CRDs:
Application startup network destinations:
Runtime-loaded models/plugins/assets:
Certificate/CA/secret dependencies:
DNS/NTP/PKI/KMS/internal service dependencies:
Guest kernel/rootfs/VMM artifacts if Kata is used:
DB schema migrations / Kubernetes policies:
~~~

### 25.3. Build reproducibility trong vùng nguồn

Tốt nhất pin base image và build dependencies để source build ổn định. Nếu CI dùng `FROM ubuntu:latest`, npm/pip packages động hoặc fetch scripts từ URL mutable, SBOM/provenance và binary output có thể khác mà source commit không đổi. Đây là lỗ hổng chuỗi cung ứng trước khi air-gap transport bắt đầu.

### 25.4. Khi vùng air gap còn xây image nội bộ

Nếu có builder offline, phải mirror **base images, package repositories, toolchains, compiler dependencies, SBOM/scanner DB** và trust roots. Đóng băng package metadata không đồng nghĩa security patches sẽ tự cập nhật; cần kế hoạch vòng đời.

## 26. Tái kiểm định định kỳ khi môi trường không kết nối

### 26.1. Trust material là thành phần được cập nhật

Một public signing key/cert root có thể hết hạn, bị thay đổi quyền hoặc bị thu hồi; bản Sigstore trust root có thể cập nhật theo release/chính sách; scanner DB thường cần cập nhật nhanh hơn guest/tool binary. Thiết kế **các luồng cập nhật riêng**, mỗi luồng được ký và đi qua custody/quarantine.

### 26.2. Lịch theo risk appetite

| Loại cập nhật | Vì sao cần | Điều phải ghi |
|---|---|---|
| CVE/advisory DB | Phát hiện lỗ hổng mới | Snapshot ID, age, provider, digest/signature |
| Public trust roots/denylist | Phát hiện signer revoked hoặc policy đổi | Fingerprint, approval, effective date |
| Scanner/verifier binaries | Fix parsing/security/verification bugs | Tool provenance, version, release security |
| OCI runtime/K8s platform images | CVE/config fixes | Digest, node/Pod rollout |
| Application images | Patch/hotfix/features | Subject digest, SBOM/provenance/approval |
| CA/TLS internal certs | Kết nối registry, services, workload identity | Expiry, rotation, chain/test evidence |
| Admission policy | Ràng buộc signer/repo/TTL/version | Signed policy config và test records |

Không có cadence chung cho mọi tổ chức; chọn threshold theo threat model, criticality, tiêu chuẩn pháp lý và thời gian vận chuyển thực tế.

### 26.3. Khi nguồn thông báo CVE không vào được vùng air gap

Có thể chuyển một **vulnerability bulletin/data feed được ký** theo kênh cho phép để thông báo rủi ro khẩn, độc lập với lần cập nhật DB đầy đủ. Nếu DB chưa kịp cập nhật, operator phải ghi quyết định hold/defer/compensating controls; không sửa ngày snapshot để trông mới.

### 26.4. Thời hạn của approval

Một release đã PASS import tháng trước chưa chắc còn được phép deploy sau khi signer bị revoke, CVE critical mới xuất hiện hoặc change ticket hết hiệu lực. Promotion/admission cần **hiệu lực theo thời gian** và policy cập nhật; với hệ thống disconnected, thiết kế cơ chế phân phối thông tin thu hồi đáng tin.

## 27. Immutable promotion và rollback an toàn

### 27.1. Bản ghi promotion

~~~text
Source transfer ID:
Verified source OCI digest:
Destination registry and OCI digest:
All required platforms/referrers present:
SBOM/provenance/scan subject checks:
Signature and trust-root verification result:
Scanner DB age and risk exceptions:
Approved deployment namespace/environment:
Promoter identity/approval:
Time, expiry, rollback image digest:
Decision record signature/hash:
~~~

### 27.2. Rollback image vẫn phải được xác minh

Nếu deployment mới lỗi, không quay về `reader:previous` theo tag không kiểm. Giữ các **known-good digests** cùng evidence và policy status, kiểm rollback artifact không bị revoke/vulnerability-critical theo chính sách hiện tại rồi mới chuyển traffic.

### 27.3. Không để garbage collection phá rollback

Registry garbage collection/retention có thể xóa blobs, signatures/referrers hoặc artifacts chỉ được tham chiếu gián tiếp. Chọn retention cho approved production và rollback digests, evidence records, multi-platform manifests; thường xuyên thử restore từ backup offline.

### 27.4. Rollback phải cập nhật audit

Ghi ai ra lệnh, vì sao, subject digest cũ/mới, approval và verification context. Rollback không tự là sự kiện “an toàn” khi image cũ chứa CVE đã bị phát hiện hoặc khóa ký của nó bị thu hồi.

## 28. Kế hoạch xử lý khi phát hiện dữ liệu chuyển bị sửa

### 28.1. Mẫu incident

~~~text
Transfer TR-TRAINING-0007
Archive size matches inventory
Archive SHA256 differs from signed transfer manifest
Custody log shows one undocumented handover
Importer asked to "fix manifest hash" to proceed
~~~

**Hành động đúng:** dừng nhập, cách ly media, bảo toàn logs/serial/seal/digests, điều tra sự thay đổi và yêu cầu lô mới nếu policy yêu cầu. Không sửa manifest hash hoặc đổi trust root để ép PASS. Một file tar có đúng size vẫn có thể bị thay bytes.

### 28.2. Khi OCI digest khác sau import

Đây không nhất thiết là malicious tampering—có thể do tool/registry chuyển đổi manifest—nhưng **không được bỏ qua**. Ngừng promotion, tìm chính xác thay đổi, xác minh contents và subject mapping; không tái sử dụng signature cũ cho digest mới như thể nó xác nhận trực tiếp bytes mới.

### 28.3. Khi signer bị nghi compromise

Đóng băng lô mới, cập nhật trust/denylist theo governance, inventory tất cả images đã promote và đang chạy được ký bởi identity/key liên quan, rotate secrets và kiểm source build logs. Air gap không tự phân phối revocation—có thể phải dùng emergency approved channel.

### 28.4. Khi CVE DB đã quá tuổi

Không lấy scan “0 critical” từ DB cũ làm bằng chứng đầy đủ. Đánh dấu `HOLD` và ưu tiên nhập signed DB update; có exception có hạn nếu policy cho phép và được Security duyệt. Ghi rõ unknown risks.

## 29. Triage theo triệu chứng: không đổ mọi lỗi cho air gap

| Triệu chứng | Nguyên nhân có thể | Evidence cần xem |
|---|---|---|
| Archive SHA mismatch | Media changed, manifest hash sai, file reorder | Trusted signed inventory, bytes thực, custody |
| OCI digest mismatch | Conversion/recompression, wrong source, tamper | Raw manifests/index/transport versions |
| Multiarch pull fail | Chỉ chuyển amd64 hoặc index thiếu child manifest | Platform descriptors, node architecture |
| Signature verify fail | Wrong key, subject mismatch, missing bundle, cert time | Trust roots/identity/log proof/time |
| Keyless verify gọi Internet | Tool không ở offline mode, bundle/roots thiếu | Process egress/logs/tool version |
| SBOM reject | Subject digest sai, thiếu format/coverage | SBOM attestation subject, image digest |
| Scan PASS nhưng CVE critical mới | DB snapshot cũ, coverage thiếu | DB ID/age, advisory release time |
| Registry 401/403 | Credential/RBAC/token scope | Internal registry audit, pull identity |
| Registry x509 lỗi | Internal CA/SAN/expiry | TLS chain and trust config |
| `ImagePullBackOff` | Registry DNS/TLS/auth/tag/digest/architecture | Pod events, node runtime status |
| App starts nhưng CDN timeout | External startup dependency | Egress dependency inventory |
| Admission timeout | Offline verifier/network fallback/HA failure | Admission webhook logs and egress |
| Image manifest found but no signature | Referrers not transferred, legacy tags lost | Before/after referrer inventory |
| Registry mirror size quá lớn | Multiarch/layers/referrers/cache retention | OCI graph and storage capacity |
| Import succeeds but Pod not Ready | App config, volume, runtime, probe, policy | Pod conditions, logs, CSI/CNI |
| Rollback fails | Digest/attestation deleted, key revoked | Registry retention, approval and trust |

### 29.1. Lỗi `ImagePullBackOff` không mặc định do “thiếu Internet”

Trong vùng cách ly có registry nội bộ, cần kiểm image reference đúng, DNS nội bộ, TLS, credential, repository permission, digest tồn tại và platform. Bật outbound Internet để Pod tự kéo từ registry công cộng sẽ phá security architecture và thường không giải quyết gốc rễ.

### 29.2. Không chạy debugger từ media chưa duyệt

Nếu file import parse lỗi, chỉ dùng tool đã được phê duyệt từ vùng đích; một file `verify-helper.exe` nằm cạnh artifact không tự là phần mềm tin cậy. Giới hạn phân quyền, resource và egress của parser để chống archive bombs/malware.

## 30. Quy tắc an toàn và cách chấm các lab

Các lab A–J dùng **Python standard library và dữ liệu giả** hoặc diễn tập trên giấy; không tạo registry/Kubernetes resources thật, không kết nối Internet, không tải image, không yêu cầu signing keys. Lab K là kiểm tra read-only Kubernetes **tùy chọn** trong namespace được cấp quyền; Lab L là tabletop vận chuyển/incident.

**Không làm trong lab:**

- Cắm media không rõ nguồn vào host/cluster thật.
- Chạy `docker load`, `skopeo copy` hay import vào registry production với fixture.
- Chạy binary/script từ một gói chưa xác minh.
- Bật `--tls-verify=false`, `insecure-skip-verify` hoặc tạo imagePullSecret từ credentials thật.
- Tắt admission, ký lại bằng private production key hoặc xin cluster-admin.
- Chạy malware, exploit, VM escapes hoặc cố thử data diode/physical security ngoài phạm vi được cấp.
- Sửa namespace policy, delete deployments/registries hoặc vượt quyền đích.

Mỗi bài thực hành ghi `PASS`, `FAIL` hoặc `NOT_EXECUTED`, bằng chứng/điều kiện đã kiểm và **giới hạn của mock**. Một Python assertion PASS không có nghĩa đã verify chữ ký Sigstore thật hoặc một registry production.

## 31. Lab A — Hash integrity của file giả trước và sau khi chuyển

### 31.1. Mục tiêu

Hiểu SHA-256 so sánh được **bytes**, và thấy một thay đổi nhỏ cũng phát hiện được nếu expected digest đã được tin cậy. Lab dùng biến bytes trong bộ nhớ, **không tải file, không tạo image, không dùng media thật**.

### 31.2. Python fixture

~~~python
from hashlib import sha256

source = b"airgap-training-archive-v1-not-a-real-image"
expected = sha256(source).hexdigest()

def integrity_result(expected_hash, received_bytes):
    received_hash = sha256(received_bytes).hexdigest()
    return {
        "expected": expected_hash,
        "observed": received_hash,
        "same_bytes": expected_hash == received_hash,
    }

received_unchanged = bytes(source)
received_tampered = source + b"!"

good = integrity_result(expected, received_unchanged)
bad = integrity_result(expected, received_tampered)

assert good["same_bytes"] is True
assert bad["same_bytes"] is False
assert good["observed"] != bad["observed"]
print("LAB_A_PASS_SHA256_COMPARISON")
~~~

### 31.3. Diễn giải

Đây là **integrity check**, không xác minh chữ ký/identity. Expected hash được tạo trong cùng Python process chỉ để minh họa. Trong môi trường thật, một attacker có thể thay file **và** file checksum nếu cả hai cùng nằm trên media không có chữ ký/trust root độc lập.

### 31.4. Bài tập

Tại sao cùng OCI image nhưng được đóng tar với timestamps/thứ tự khác có thể đổi hash tar? Tại sao điều đó chưa chứng minh OCI manifest digest đổi? Nêu rõ ranh giới giữa hash file vận chuyển và OCI content-addressed graph.

## 32. Lab B — Kiểm tra file inventory và phát hiện thiếu/thừa artifact

### 32.1. Mục tiêu

Giả lập một manifest đã được **một kênh độc lập xác thực trước** và so danh sách files, byte sizes, hashes với transfer kit. Không mở filesystem thật hoặc thực thi nội dung.

### 32.2. Python fixture

~~~python
import hashlib

# Synthetic artifacts, not a container image or real SBOM.
artifacts = {
    "app.oci.tar": b"fake-image-archive",
    "sbom.json": b'{"format":"training-only"}',
    "provenance.json": b'{"builder":"training"}',
}

inventory = {
    name: {
        "size": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
    }
    for name, payload in artifacts.items()
}

def check_inventory(trusted_manifest, incoming):
    errors = []
    missing = sorted(set(trusted_manifest) - set(incoming))
    extra = sorted(set(incoming) - set(trusted_manifest))
    errors += ["MISSING:" + name for name in missing]
    errors += ["UNEXPECTED:" + name for name in extra]
    for name in sorted(set(trusted_manifest) & set(incoming)):
        data = incoming[name]
        expected = trusted_manifest[name]
        if len(data) != expected["size"]:
            errors.append("SIZE:" + name)
        if hashlib.sha256(data).hexdigest() != expected["sha256"]:
            errors.append("HASH:" + name)
    return errors

assert check_inventory(inventory, artifacts) == []

changed = dict(artifacts)
changed["sbom.json"] += b"!"
assert "HASH:sbom.json" in check_inventory(inventory, changed)

incomplete = {"app.oci.tar": artifacts["app.oci.tar"]}
assert "MISSING:sbom.json" in check_inventory(inventory, incomplete)
assert "MISSING:provenance.json" in check_inventory(inventory, incomplete)
print("LAB_B_PASS_INVENTORY_FIXTURE")
~~~

### 32.3. Giới hạn cần ghi

Script không kiểm signature của `inventory`; sự tin cậy của manifest được **giả định** để bài tập minh họa. Nó cũng không giải nén tar, không xem OCI descriptors và không kiểm semantic integrity của SBOM/provenance.

### 32.4. Câu hỏi

Nếu artifact `provenance.json` có cùng size và tên nhưng hash khác, có được nhận khi SBOM và image archive vẫn đúng không? **Không** nếu policy yêu cầu provenance. Tìm hiểu vì sao một evidence mismatch phải được xử lý như một đối tượng độc lập.

## 33. Lab C — Mô phỏng OCI graph và digest closure

### 33.1. Mục tiêu

Hình dung các OCI descriptors có digest/size liên kết blobs và index tới per-platform manifests. Lab dùng JSON/bytes **giả, trong RAM**, không tạo OCI archive hoặc registry thật.

### 33.2. Python standard-library fixture

~~~python
import hashlib
import json

blobs = {}

def put_blob(raw, media_type):
    digest = "sha256:" + hashlib.sha256(raw).hexdigest()
    blobs[digest] = raw
    return {
        "mediaType": media_type,
        "digest": digest,
        "size": len(raw),
    }

def as_json_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()

config_type = "application/vnd.oci.image.config.v1+json"
layer_type = "application/vnd.oci.image.layer.v1.tar"
manifest_type = "application/vnd.oci.image.manifest.v1+json"
index_type = "application/vnd.oci.image.index.v1+json"

platform_descriptors = []
for arch in ("amd64", "arm64"):
    config = put_blob(as_json_bytes({"architecture": arch, "os": "linux"}),
                      config_type)
    layer = put_blob(("dummy-layer-for-" + arch).encode(), layer_type)
    manifest = {
        "schemaVersion": 2,
        "mediaType": manifest_type,
        "config": config,
        "layers": [layer],
    }
    manifest_desc = put_blob(as_json_bytes(manifest), manifest_type)
    manifest_desc["platform"] = {"os": "linux", "architecture": arch}
    platform_descriptors.append(manifest_desc)

index = {"schemaVersion": 2, "mediaType": index_type,
         "manifests": platform_descriptors}
index_desc = put_blob(as_json_bytes(index), index_type)

def verify_descriptor(descriptor):
    raw = blobs.get(descriptor["digest"])
    return (raw is not None
            and len(raw) == descriptor["size"]
            and "sha256:" + hashlib.sha256(raw).hexdigest()
                == descriptor["digest"])

assert verify_descriptor(index_desc)
assert all(verify_descriptor(d) for d in platform_descriptors)

for desc in platform_descriptors:
    manifest_obj = json.loads(blobs[desc["digest"]])
    assert verify_descriptor(manifest_obj["config"])
    assert all(verify_descriptor(layer) for layer in manifest_obj["layers"])

assert {d["platform"]["architecture"] for d in platform_descriptors} == {
    "amd64", "arm64"
}

# Simulate one missing blob: expected OCI descriptor cannot be resolved.
missing_digest = platform_descriptors[0]["digest"]
saved = blobs.pop(missing_digest)
assert not verify_descriptor(platform_descriptors[0])
blobs[missing_digest] = saved
print("LAB_C_PASS_SYNTHETIC_OCI_GRAPH", index_desc["digest"])
~~~

### 33.3. Giới hạn

Đây không phải image thực (layer không phải tar hợp lệ), cũng không phải validator OCI hoàn chỉnh: nó bỏ qua các rules về media types, platform variants, manifests chuẩn hóa, registry behavior và signature/referrer relationships. Lab chỉ giúp hiểu **descriptor closure**: một index có thể đúng digest nhưng một referenced child blob bị thiếu, khiến graph không dùng được.

### 33.4. Thực hành mở rộng

Đổi `amd64` thành `arm64` trong index JSON nhưng giữ index descriptor digest cũ: phép kiểm bytes cần phát hiện mismatch khi tính lại descriptor. Nếu tính hash mới nhưng không ký lại approval subject, hash khớp với dữ liệu mới vẫn **không** chứng minh được phép deploy.

## 34. Lab D — Quyết định policy sau khi đã có kết quả ký số từ verifier tin cậy

### 34.1. Mục tiêu

Phân biệt **crypto verification** với **authorization policy**. Script chỉ nhận **kết quả giả do trusted verifier cung cấp**, không tính chữ ký và không được kết nối trực tiếp tới dữ liệu do người gửi kit tự khai.

### 34.2. Fixture

~~~python
# MOCK: 'verification' must originate from a trusted verifier,
# not from a JSON value inside untrusted transfer media.
release_policy = {
    "allowedSignerFingerprints": {"FINGERPRINT-APPROVED-TRAINING"},
    "allowedBuilder": "protected-ci-builder",
    "allowedRepository": "team/reader",
    "subjectDigest": "sha256:SOURCE_INDEX_DIGEST_FIXTURE",
    "expectedEnvironment": "restricted-k8s-lab",
}

trusted_verifier_result = {
    "cryptographicSignatureValid": True,  # MOCK, not computed here
    "signerFingerprint": "FINGERPRINT-APPROVED-TRAINING",
    "builder": "protected-ci-builder",
    "repository": "team/reader",
    "subjectDigest": "sha256:SOURCE_INDEX_DIGEST_FIXTURE",
    "environment": "restricted-k8s-lab",
}

def policy_gate(p, result):
    reasons = []
    if result["cryptographicSignatureValid"] is not True:
        reasons.append("CRYPTO_NOT_VERIFIED")
    if result["signerFingerprint"] not in p["allowedSignerFingerprints"]:
        reasons.append("UNAUTHORIZED_SIGNER")
    if result["builder"] != p["allowedBuilder"]:
        reasons.append("UNAUTHORIZED_BUILDER")
    if result["repository"] != p["allowedRepository"]:
        reasons.append("WRONG_REPOSITORY")
    if result["subjectDigest"] != p["subjectDigest"]:
        reasons.append("SUBJECT_MISMATCH")
    if result["environment"] != p["expectedEnvironment"]:
        reasons.append("WRONG_ENVIRONMENT")
    return reasons

assert policy_gate(release_policy, trusted_verifier_result) == []
wrong_signer = dict(trusted_verifier_result, signerFingerprint="UNKNOWN")
assert "UNAUTHORIZED_SIGNER" in policy_gate(release_policy, wrong_signer)
wrong_subject = dict(trusted_verifier_result, subjectDigest="sha256:OTHER")
assert "SUBJECT_MISMATCH" in policy_gate(release_policy, wrong_subject)
unsigned = dict(trusted_verifier_result, cryptographicSignatureValid=False)
assert "CRYPTO_NOT_VERIFIED" in policy_gate(release_policy, unsigned)
print("LAB_D_PASS_POLICY_LOGIC_NOT_CRYPTO")
~~~

### 34.3. Rủi ro quan trọng

Nếu kẻ tấn công có thể tự gửi JSON với trường `cryptographicSignatureValid: true` và policy engine tin trường đó, mọi chữ ký đều bị bypass. Trong hệ thật, application chỉ tiêu thụ verdict từ **verifier trusted process** qua API/channel được xác thực, hoặc tự thực hiện verification bằng thư viện được duyệt. `FINGERPRINT-APPROVED-TRAINING` là chuỗi giả, không là public key fingerprint.

### 34.4. Câu hỏi

1. Signature RSA/ECDSA hợp lệ dưới khóa bất kỳ có đủ để deploy vào production?
2. Signer được phép ký `team/api` có tự được phép ký `team/billing`?
3. Nếu key bị revoke sau khi ký, timestamp và incident policy cần quyết định gì?
4. Vì sao offline verification cần trust roots được pre-distribute chứ không đọc public key từ media rồi tin ngay?

## 35. Lab E — Liên kết SBOM và provenance với OCI subject

### 35.1. Mục tiêu

Thấy SBOM/provenance phải gắn với đúng digest thay vì chỉ cùng tag. Lab không tạo SBOM/SPDX thật và không verify chữ ký, chỉ kiểm metadata giả từ bước đã parse.

### 35.2. Python fixture

~~~python
source_subject = "sha256:SOURCE_INDEX_FIXTURE"
destination_subject = "sha256:DESTINATION_INDEX_FIXTURE"

sbom = {
    "format": "SPDX",
    "subjectDigest": source_subject,
    "components": [{"name": "training-lib", "version": "1.0"}],
}
provenance = {
    "predicateType": "https://slsa.dev/provenance/v1",
    "subjectDigest": source_subject,
    "builderId": "approved-ci-builder",
    "sourceCommit": "TRAINING-COMMIT",
}
approved_builder = "approved-ci-builder"

def validate_subject_evidence(image_digest, sbom_doc, provenance_doc):
    failures = []
    if sbom_doc["subjectDigest"] != image_digest:
        failures.append("SBOM_WRONG_SUBJECT")
    if provenance_doc["subjectDigest"] != image_digest:
        failures.append("PROVENANCE_WRONG_SUBJECT")
    if provenance_doc["builderId"] != approved_builder:
        failures.append("BUILDER_NOT_ALLOWED")
    return failures

assert validate_subject_evidence(source_subject, sbom, provenance) == []
assert "SBOM_WRONG_SUBJECT" in validate_subject_evidence(
    destination_subject, sbom, provenance)
assert "PROVENANCE_WRONG_SUBJECT" in validate_subject_evidence(
    destination_subject, sbom, provenance)

promotion = {
    "sourceDigest": source_subject,
    "destinationDigest": destination_subject,
    "decision": "HOLD_PENDING_VERIFIED_MAPPING",
}
assert promotion["sourceDigest"] != promotion["destinationDigest"]
print("LAB_E_PASS_SUBJECT_CHECK", promotion["decision"])
~~~

### 35.3. Giới hạn

Đây chỉ là **subject metadata consistency**. SPDX/CycloneDX/SLSA thực có schema/envelope riêng; không giả định luôn có root-level field `subjectDigest`. Bản thật cần parser đúng định dạng, signed envelope/attestation verification và OCI graph check. Đổi digest qua import không cho phép sửa một signed attestation rồi gọi nó là bằng chứng gốc.

### 35.4. Câu hỏi

Nếu destination manifest digest khác source, vì sao phải HOLD hoặc tạo promotion attestation mới? Một signed SBOM bind vào source digest có giúp chứng minh destination bytes tương đương không? Chỉ với mapping và validation được policy chấp thuận, không phải bằng việc re-tag.

## 36. Lab F — CVE DB snapshot freshness và quyết định HOLD

### 36.1. Mục tiêu

Đánh giá tuổi DB theo một thời điểm giả cố định và phát hiện image scan evidence không còn đủ mới. Code **không có Internet**, không gọi vulnerability APIs hoặc CVE scanner.

### 36.2. Python fixture

~~~python
from datetime import datetime, timedelta, timezone

now = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
max_db_age = timedelta(days=7)  # policy training example

db_recent = {
    "id": "db-snapshot-recent",
    "createdAt": now - timedelta(days=2),
    "signatureVerified": True,  # MOCK external verifier verdict
}
db_stale = {
    "id": "db-snapshot-stale",
    "createdAt": now - timedelta(days=30),
    "signatureVerified": True,
}

def freshness_decision(db):
    if db["signatureVerified"] is not True:
        return "HOLD_UNTRUSTED_DATABASE"
    age = now - db["createdAt"]
    if age < timedelta(0):
        return "HOLD_FUTURE_TIMESTAMP_REVIEW"
    if age > max_db_age:
        return "HOLD_DATABASE_TOO_OLD"
    return "PASS_SNAPSHOT_AGE_ONLY"

assert freshness_decision(db_recent) == "PASS_SNAPSHOT_AGE_ONLY"
assert freshness_decision(db_stale) == "HOLD_DATABASE_TOO_OLD"
assert freshness_decision(dict(db_recent, signatureVerified=False)) == (
    "HOLD_UNTRUSTED_DATABASE"
)
assert freshness_decision(dict(db_recent, createdAt=now + timedelta(days=1))) == (
    "HOLD_FUTURE_TIMESTAMP_REVIEW"
)
print("LAB_F_PASS_FRESHNESS_POLICY")
~~~

### 36.3. Giới hạn

`max_db_age=7 days` chỉ là **policy mẫu**, không phải tiêu chuẩn chung hoặc ngưỡng mặc định của scanner. `signatureVerified` là verdict **giả**, không được tin nếu lấy từ media. Một DB mới vẫn có coverage gaps; scan báo 0 CVE không có nghĩa không còn vulnerability. Trong production phải ghi scanner version, DB ID, actual signed snapshot, findings và xử lý VEX/exception.

### 36.4. Khi thời gian đích không đáng tin

Nếu đồng hồ air gap sai, tuổi DB sẽ bị tính sai. Học viên cần chỉ ra nguồn thời gian tin cậy và chính sách xử lý khi clock skew vượt ngưỡng; không “set lại ngày” để được PASS.

## 37. Lab G — Kiểm tra thiếu platform và image index chưa đầy đủ

### 37.1. Mục tiêu

Hiểu rằng transfer kit cần đáp ứng kiến trúc của nodes đích; việc một image chạy trên `amd64` không đủ chứng minh sẽ chạy trên `arm64`. Lab chỉ dùng một danh sách descriptors giả.

### 37.2. Python fixture

~~~python
expected_platforms = {"linux/amd64", "linux/arm64"}
source_index = [
    {"os": "linux", "architecture": "amd64",
     "digest": "sha256:AMD64_SOURCE_FIXTURE"},
    {"os": "linux", "architecture": "arm64",
     "digest": "sha256:ARM64_SOURCE_FIXTURE"},
]
received_index = [
    {"os": "linux", "architecture": "amd64",
     "digest": "sha256:AMD64_SOURCE_FIXTURE"},
]

def platform_set(descriptors):
    return {d["os"] + "/" + d["architecture"] for d in descriptors}

def compare_platforms(expected, descriptors):
    observed = platform_set(descriptors)
    return {
        "missing": sorted(expected - observed),
        "unexpected": sorted(observed - expected),
        "complete": observed == expected,
    }

assert compare_platforms(expected_platforms, source_index)["complete"]
result = compare_platforms(expected_platforms, received_index)
assert result["complete"] is False
assert result["missing"] == ["linux/arm64"]
print("LAB_G_PASS_PLATFORM_MISSING_DETECTED", result)
~~~

### 37.3. Giới hạn

Platform có thể có `variant`, `os.version`, ABI và các descriptors khác; code giản lược chỉ `os/architecture`. Kiểm danh sách mà không kiểm **actual blob digest/size/closure** chưa đủ, nên phải kết hợp Lab C. `amd64` manifest đúng tên nhưng được trỏ vào wrong bytes vẫn là lỗi.

### 37.4. Câu hỏi

Nếu source image là index nhưng `skopeo copy` chỉ lấy platform của laptop export, làm sao nhận biết? So source index và destination index/per-platform manifest digests, không chỉ thử Pod trên node cùng architecture laptop.

## 38. Lab H — Mô phỏng chain-of-custody với nhiều điểm bàn giao

### 38.1. Mục tiêu

Phát hiện một cuộc bàn giao không liên tục hoặc seal ID thay đổi. Lab **không** tạo chữ ký số; đây chỉ là kiểm tra consistency của các sự kiện giả.

### 38.2. Python fixture

~~~python
events = [
    {"from": "CI_EXPORT", "to": "SECURITY_GATE",
     "seal": "SEAL-77", "inventoryHash": "HASH-77", "minute": 10},
    {"from": "SECURITY_GATE", "to": "AUTHORIZED_COURIER",
     "seal": "SEAL-77", "inventoryHash": "HASH-77", "minute": 20},
    {"from": "AUTHORIZED_COURIER", "to": "AIRGAP_INTAKE",
     "seal": "SEAL-77", "inventoryHash": "HASH-77", "minute": 40},
]

def custody_consistency(items, initial_holder="CI_EXPORT"):
    failures = []
    holder = initial_holder
    first_seal = items[0]["seal"] if items else None
    first_hash = items[0]["inventoryHash"] if items else None
    last_minute = -1
    for index, event in enumerate(items):
        if event["from"] != holder:
            failures.append("BROKEN_HANDOVER:" + str(index))
        if event["minute"] < last_minute:
            failures.append("TIME_ORDER:" + str(index))
        if event["seal"] != first_seal:
            failures.append("SEAL_CHANGED:" + str(index))
        if event["inventoryHash"] != first_hash:
            failures.append("INVENTORY_HASH_CHANGED:" + str(index))
        holder = event["to"]
        last_minute = event["minute"]
    if holder != "AIRGAP_INTAKE":
        failures.append("WRONG_FINAL_DESTINATION")
    return failures

assert custody_consistency(events) == []
unknown_handover = [dict(event) for event in events]
unknown_handover[1]["from"] = "UNKNOWN_PERSON"
assert "BROKEN_HANDOVER:1" in custody_consistency(unknown_handover)
broken_seal = [dict(event) for event in events]
broken_seal[2]["seal"] = "SEAL-NEW"
assert "SEAL_CHANGED:2" in custody_consistency(broken_seal)
print("LAB_H_PASS_CUSTODY_CONSISTENCY_ONLY")
~~~

### 38.3. Giới hạn

Một chuỗi sự kiện tự khai có thể bị giả mạo toàn bộ. Quy trình thật cần sign/approval identities, media serials, two-person review, actual seal inspection, thời gian tin cậy và audit trail bất biến. `HASH-77` là chuỗi giả không phải SHA-256.

### 38.4. Bài tập

Thêm một sự kiện chuyển qua người không được ủy quyền nhưng `from/to` vẫn liên tục. Lab hiện không nhận diện policy authorization; phải có **allowlist các bên được giao media** và chứng cứ xác thực người ký. Đó là khác biệt giữa sequence consistency và chain-of-custody trust.

## 39. Lab I — Kiểm tra tên file và loại entry trong tar không tin cậy

### 39.1. Mục tiêu

Học cách phát hiện các tên đường dẫn có nguy cơ traversal hoặc entry không phải file thông thường **mà không giải nén**. Lab chỉ tạo một tar **giả trong RAM**, không ghi ra đĩa và không tác động host filesystem.

### 39.2. Python fixture

~~~python
import io
import tarfile
from pathlib import PurePosixPath

safe_name = "blobs/sha256/abcdef"
unsafe_names = [
    "../outside",
    "/absolute/path",
    "blobs/../../escape",
    "C:\\windows\\system32",
]

def safe_relative_path(name):
    parts = PurePosixPath(name).parts
    return (
        bool(name)
        and not name.startswith("/")
        and "\\" not in name
        and ":" not in name
        and ".." not in parts
        and "." not in parts
        and "//" not in name
    )

assert safe_relative_path(safe_name)
assert all(not safe_relative_path(name) for name in unsafe_names)

payload = b"not-an-oci-blob"
buffer = io.BytesIO()
with tarfile.open(fileobj=buffer, mode="w") as archive:
    good = tarfile.TarInfo(name=safe_name)
    good.size = len(payload)
    archive.addfile(good, io.BytesIO(payload))

    bad = tarfile.TarInfo(name="../outside")
    bad.size = len(payload)
    archive.addfile(bad, io.BytesIO(payload))

buffer.seek(0)
with tarfile.open(fileobj=buffer, mode="r:") as archive:
    members = archive.getmembers()
    rejected = [m.name for m in members
                if not m.isfile() or not safe_relative_path(m.name)]

assert rejected == ["../outside"]
print("LAB_I_PASS_NO_EXTRACTION", rejected)
~~~

### 39.3. Giới hạn và khuyến cáo

Đây không phải tar/OCI archive security validator đầy đủ. Nó không xét file count, decompression bombs, PAX headers, link targets, duplicate paths, Unicode normalization hoặc giới hạn resource. Một parser production phải có policy đầy đủ và sandbox. **Không dùng `tarfile.extractall` trên archive chưa tin cậy** chỉ vì đoạn code trên kiểm một vài tên file.

### 39.4. Câu hỏi

Một file tar chứa symlink `blobs/x → /etc` có an toàn để extract chỉ vì tên `blobs/x` là relative không? **Không.** File type và link target cũng phải được đánh giá. Ngoài ra, hash tar đúng với signed manifest không tự khẳng định archive parser không có lỗ hổng.

## 40. Lab J — Quyết định promote khi OCI digest nguồn và đích khác nhau

### 40.1. Mục tiêu

Không chấp nhận image theo tag khi việc import đã làm thay manifest digest. Fixture kiểm tra decision logic với **verifier verdict giả từ một nguồn được tin cậy**; không cần registry thật.

### 40.2. Python fixture

~~~python
# Mock values: not real sha256 digests and not an actual registry query.
intake = {
    "sourceDigest": "sha256:SOURCE_FIXTURE",
    "destinationDigest": "sha256:DESTINATION_FIXTURE",
    "sourceSignatureVerified": True,  # from an assumed trusted verifier
    "fileInventoryVerified": True,
    "platformsComplete": True,
    "destinationContentVerified": False,
    "newSignedPromotionMappingVerified": False,
}

def promotion_gate(item):
    if item["sourceSignatureVerified"] is not True:
        return "REJECT_SOURCE_SIGNATURE"
    if item["fileInventoryVerified"] is not True:
        return "REJECT_TRANSFER_INTEGRITY"
    if item["platformsComplete"] is not True:
        return "HOLD_MISSING_PLATFORM"
    if item["sourceDigest"] != item["destinationDigest"]:
        if item["destinationContentVerified"] is not True:
            return "HOLD_REVERIFY_DESTINATION_BYTES"
        if item["newSignedPromotionMappingVerified"] is not True:
            return "HOLD_SIGNED_MAPPING_REQUIRED"
    return "PASS_DIGEST_MAPPING_GATE_ONLY"

assert promotion_gate(intake) == "HOLD_REVERIFY_DESTINATION_BYTES"
content_checked = dict(intake, destinationContentVerified=True)
assert promotion_gate(content_checked) == "HOLD_SIGNED_MAPPING_REQUIRED"
mapping_checked = dict(content_checked, newSignedPromotionMappingVerified=True)
assert promotion_gate(mapping_checked) == "PASS_DIGEST_MAPPING_GATE_ONLY"
bad_source = dict(intake, sourceSignatureVerified=False)
assert promotion_gate(bad_source) == "REJECT_SOURCE_SIGNATURE"
print("LAB_J_PASS_MAPPING_POLICY_LOGIC")
~~~

### 40.3. Giới hạn

`PASS_DIGEST_MAPPING_GATE_ONLY` **không** có nghĩa được deploy: còn SBOM/provenance validation cho đích, CVE DB freshness, approval expiry, registry TLS/RBAC, admission và policy môi trường. Các Boolean trong fixture không phải bằng chứng mật mã; production phải nhận những giá trị này từ **verified, authenticated evidence pipeline**.

### 40.4. Khi source/destination digest trùng

Trùng OCI digest là điều kiện mạnh về same manifest bytes (với thuật toán hash đúng), nhưng vẫn phải kiểm presence/closure của blobs, platforms và associated evidence. Không coi “digest same” là chữ ký hợp lệ hay được phép chạy.

## 41. Lab K — Kubernetes/registry metadata chỉ đọc trong vùng được cấp phép

### 41.1. Điều kiện

Lab **tùy chọn**. Chỉ thực hiện khi tổ chức có cụm test/namespace được giao và quyền `get/list` tương ứng; **không yêu cầu kết nối Internet, không nhập image, không chạy Pod mới**. Không có môi trường lab thì ghi `NOT_EXECUTED`.

### 41.2. Kiểm đúng context trước

~~~bash
# Read-only commands; use a designated test namespace only.
kubectl config current-context
kubectl version --client
kubectl -n training get deployments
kubectl -n training get pods -o wide
~~~

Không copy kubeconfig hoặc raw registry credentials vào báo cáo. Nếu context sai, dừng.

### 41.3. Kiểm references được khai trong Deployment

~~~bash
# Replace DEPLOYMENT_NAME with an owned test workload.
# Display container image references only; does not read Secrets.
kubectl -n training get deployment DEPLOYMENT_NAME \
  -o jsonpath='{range .spec.template.spec.initContainers[*]}{"init\t"}{.name}{"\t"}{.image}{"\n"}{end}{range .spec.template.spec.containers[*]}{"app\t"}{.name}{"\t"}{.image}{"\n"}{end}'

kubectl -n training get deployment DEPLOYMENT_NAME \
  -o jsonpath='{.spec.template.spec.imagePullSecrets}{"\n"}'
~~~

Kết quả cho biết images **được yêu cầu** và tên imagePullSecrets chứ không in secret data. Không đọc `kubectl get secret -o yaml` hay in nội dung credentials.

### 41.4. Kiểm runtime digest nếu có Pod đang chạy

~~~bash
# Read-only; output imageID may include runtime-specific reference formats.
kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" image="}{.image}{" imageID="}{.imageID}{"\n"}{end}'

kubectl -n training get events --sort-by=.lastTimestamp
~~~

`status.containerStatuses[*].imageID` là một signal nhưng format phụ thuộc CRI/runtime. Không tự coi imageID là signed OCI index digest; cần kiểm registry descriptor graph và decision record từ Platform. Events có thể chứa metadata nội bộ, hãy redacted trước khi chia sẻ.

### 41.5. Không có lệnh “xác thực được chữ ký” mặc định

`kubectl get pod` hay `kubectl describe` không xác minh image signature/SBOM/CVE status. Tùy giải pháp, cần evidence từ admission verifier, internal registry và audit record. Học viên chỉ ghi nhận các references và **nêu chính xác phần chưa được chứng minh**.

### 41.6. Bảng kết quả

| Kiểm tra | Có bằng chứng | Chưa chứng minh |
|---|---|---|
| Image dùng internal registry hostname | PodSpec/Deployment | Signature valid và producer được phép |
| Image reference có `@sha256:...` | PodSpec | Digest thực tồn tại/đã được approve |
| `containerStatuses.imageID` | Runtime báo image đã dùng | OCI index signature, SBOM subject và policy |
| Pod Ready | Ứng dụng qua readiness theo thiết kế | Không còn CVE hay supply-chain risk |
| No unexpected external images in template | Inventory manifest | Runtime download/model/CDN dependencies |

## 42. Lab L — Tabletop: nhận media có hash đúng nhưng signer sai

### 42.1. Kịch bản

~~~text
TRANSFER-CASE-TRAINING-042
09:00 CI export image + SBOM + provenance.
09:15 Sha256 của reader.oci.tar được ghi vào inventory.
09:20 Inventory được ký bằng một test key chưa nằm trong production allowlist.
10:30 Media đến air-gapped intake, seal và serial đều đúng.
10:40 File hashes khớp inventory.
10:45 Offline verifier xác nhận signature đúng về mặt toán học.
10:46 Policy engine báo signer KHÔNG được duyệt cho production.
11:00 Release manager đề nghị override và đưa image vào registry đích.
~~~

Đây là dữ liệu **giả**, không chạy một thao tác transfer/registry nào.

### 42.2. Câu hỏi nhóm

1. Điểm nào đã được xác minh: file integrity, cryptographic signature, hay signer authorization?
2. Tại sao signer ngoài allowlist phải bị từ chối dù chữ ký toán học hợp lệ?
3. Có được thêm public key mới lấy từ chính media vào trust store ngay không?
4. Nếu có emergency exception, ai có quyền phê duyệt, scope và evidence cần gì?
5. Chuyện gì xảy ra nếu image đã được import staging nhưng chưa promote?
6. Nếu CVE critical mới công bố trong lúc chuyển, còn cần gate gì trước promotion?
7. Làm sao làm rõ SBOM/provenance đều gắn với đúng OCI source/destination digest?
8. Nếu source và destination digests khác nhau, cần thêm evidence nào?

### 42.3. Kết luận đúng

File hash PASS và signature cryptographic PASS **không** thắng được policy `UNAUTHORIZED_SIGNER`. Hành động là **HOLD/REJECT** theo policy, giữ media ở quarantine, tìm trust/approval proof từ kênh độc lập và ghi decision. Không tự “chữa” bằng thay policy allowlist hay sign lại bằng internal key để xóa dấu vết.

### 42.4. Đầu ra nộp

~~~text
Decision: HOLD / REJECT
Transfer ID, seal, media owner:
File inventory hash: PASS (synthetic evidence)
Cryptographic signature verification: PASS (synthetic evidence)
Signer identity authorization: FAIL
Missing independent trust source:
SBOM/provenance/CVE freshness:
Destination import state: NOT_PROMOTED
Incident/change owner:
Re-attempt criteria and next action:
~~~

## 43. Checklist vận hành air-gapped image transfer từ đầu đến cuối

### A. Xác định mô hình mạng và trust boundary

- [ ] Phân loại vùng đích: physical air gap, diode hay restricted egress; không dùng tên chung mà bỏ mô tả kênh thực.
- [ ] Có sơ đồ approved ingress/egress, update path, DNS/NTP/PKI và trách nhiệm từng vùng.
- [ ] Có owner cho source release, media custody, intake quarantine, registry và admission.
- [ ] Những ứng dụng/host nào được phép dùng media và ai phê duyệt import đã rõ.
- [ ] Không có đường tắt ngoài kiểm soát như USB riêng, mobile hotspot, proxy tạm hoặc registry pull công cộng.
- [ ] Trust roots và policy xác minh được nhập từ nguồn độc lập và có fingerprint/phiên bản được duyệt.
- [ ] Phần mềm verifier/parser/antivirus dùng tại điểm nhập được cung cấp từ kênh đáng tin của vùng đích.
- [ ] Có quy trình thu hồi khóa, cảnh báo CVE và cập nhật trust qua air gap khẩn cấp.

### B. Source build và release

- [ ] Commit/repository/branch/tag đã được bảo vệ và reviewer được xác định.
- [ ] Build pipeline/builder identity được phép theo policy, không dùng workstation cá nhân không kiểm soát.
- [ ] Base images/build dependencies được pin; không `latest`/remote scripts ngoài approval.
- [ ] Image index/manifest digest đã resolve từ registry; không chỉ lưu tag.
- [ ] Tất cả node platforms/architectures đích đã được xác định và có đủ OCI graph.
- [ ] SBOM SPDX/CycloneDX được tạo, đánh giá coverage và bind vào đúng subject digest.
- [ ] Vulnerability scan có scanner version, DB snapshot ID/age và policy/exception rõ.
- [ ] Provenance có builder/source/commit/workflow/materials và subject digest.
- [ ] Chữ ký image/attestations được tạo với authority được duyệt.
- [ ] Keyless workflow có offline verification bundle/trust evidence tương thích verifier đích.
- [ ] Release approval/ticket/environment scope/expiry đã được ký/lưu.

### C. Export và packaging

- [ ] Đã chọn Docker archive/OCI layout/OCI archive/registry transport có support matrix.
- [ ] Export tool/version/arguments được ghi, không mặc định digest preservation.
- [ ] Multi-platform index/child manifests được chuyển đầy đủ, dùng option tương ứng khi cần.
- [ ] Signatures/SBOM/provenance/VEX/referrers được inventory và đóng gói riêng nếu image copy không bao gồm.
- [ ] Transfer manifest liệt kê artifact names/types/sizes/SHA-256, subject digests, platform list và policy version.
- [ ] Transfer manifest được **ký và xác minh authority**, không tin hash cùng media tự thân.
- [ ] Private keys/registry passwords/cloud tokens/production kubeconfig không nằm trong kit.
- [ ] Lô chuyển không chứa installer/script không cần hoặc executable tự chạy.
- [ ] Archive metadata được kiểm: path, size, type, link target và resource limits.
- [ ] Có rehearsal export/import với đúng tool versions và registry hỗ trợ.

### D. Giao nhận, quarantine, integrity

- [ ] Media serial, seal, transfer ID, người giao/nhận, thời gian và custody route khớp policy.
- [ ] Nếu data diode, có bằng chứng kênh một chiều và intake validation, không chỉ dựa vào topology.
- [ ] Media chỉ kết nối vào intake station, không nối thẳng production node/registry.
- [ ] Quarantine không có production credentials/quyền truy cập runtime sockets.
- [ ] Parser và malware scan giới hạn resource, phân quyền và không tự chạy archive contents.
- [ ] Hash và size của **mọi file** khớp **signed inventory** trước import.
- [ ] Không có file ngoài danh sách được phép; không có archive traversal/symlink nguy hiểm.
- [ ] Mọi mismatch có REJECT/HOLD record và được báo Security.
- [ ] Evidence/log không chứa raw secrets và được lưu bất biến theo retention policy.

### E. Offline signature/trust verification

- [ ] Offline verifier version/format đã được kiểm trên môi trường không có egress.
- [ ] Public key/CA/cert chain/log keys/identity policy được quản lý độc lập với media.
- [ ] Cryptographic signature valid và signer **được cấp quyền** cho repository/environment.
- [ ] Nếu dùng keyless: chứng chỉ, issuer, identity, timestamp/log evidence được verify theo policy.
- [ ] Không có network fallback tới Fulcio/Rekor/OIDC/registry công cộng.
- [ ] Không bỏ qua cert expiry/time-skew/log proof theo suy đoán.
- [ ] Chứng nhận sự kiện key rotation/revocation và trust policy version được ghi.
- [ ] Subject digest của image signature/SBOM/provenance khớp image được phê duyệt.
- [ ] Được xác minh riêng approval/ticket và policy freshness.
- [ ] Any missing mandatory evidence => HOLD/REJECT, không tự bật `skipVerify`.

### F. SBOM, provenance và CVE

- [ ] SBOM format/schema/parsing phù hợp; có coverage report/known blind spots.
- [ ] Builder/source/commit/workflow/materials trong provenance được đối chiếu allowlist.
- [ ] Không chỉ tin string `builder=trusted` bên trong JSON chưa ký.
- [ ] Scanner DB snapshot được ký/kiểm và tuổi DB dưới SLA.
- [ ] CVE critical/high xử lý theo risk policy; các VEX assertions có trust và justification.
- [ ] DB refresh/tampering/rollback có audit.
- [ ] Có cơ chế nhận thông báo CVE/key compromise mới qua kênh cho phép.
- [ ] Evidence không bị rebind tùy ý khi destination digest thay đổi.

### G. Import và registry

- [ ] Import vào staging, **không** promote production từ media chưa verify.
- [ ] Internal registry TLS CA/SAN và credentials được cấu hình chuẩn; không dùng insecure-registries theo phản xạ.
- [ ] Push/pull/promote roles tách biệt, node/app không có push/admin quyền.
- [ ] Reinspect destination OCI index/manifest/platform digests sau import.
- [ ] Referrer/signature/SBOM/provenance discovery tại đích còn đầy đủ.
- [ ] Nếu source/dest digest khác: có investigation và signed mapping/promotion attestation nếu policy cho phép.
- [ ] Approved image references là internal `repo@sha256:digest`, không phụ thuộc mutable tag.
- [ ] Registry retention/GC/backup giữ đủ blobs, referrers, rollback digests và audit.
- [ ] Promotion decision có identity, timestamp, policy version và expiry rõ.
- [ ] Restore/rollback từ registry/backup offline được rehearsal.

### H. Kubernetes, runtime và ứng dụng

- [ ] Pod images (app/init/sidecar/ephemeral) đều tham chiếu registry nội bộ theo policy.
- [ ] System images: CNI/CSI/ingress/admission/monitoring/pause/CRI và operator images đã mirror.
- [ ] Admission chặn unapproved image hosts, mutable refs và unverified digests theo governance.
- [ ] Admission verifier hoạt động offline, HA và fail-closed theo risk tolerance.
- [ ] Kubernetes ServiceAccounts/imagePullSecrets/node credentials chỉ có quyền cần thiết.
- [ ] Pod Security Admission Baseline/Restricted, non-root, seccomp, capabilities và read-only mounts được áp.
- [ ] NetworkPolicy/DNS/egress, mTLS, application authorization và secrets rotation vẫn hoạt động.
- [ ] Runtime dependencies ngoài image (plugins/CDN/model/DB) đã được inventory/mirror hoặc thay thế.
- [ ] Pod Pull/Ready/health, node platforms và CSI/network integration có integration evidence.
- [ ] Runtime `imageID`/resolved digest được đối chiếu với decision record theo CRI semantics.
- [ ] Không báo “production verified” chỉ từ `kubectl get pods`.

### I. Vận hành và điều tra

- [ ] Có dashboard tuổi scanner DB, expiry approvals/trust roots, signature verification failures.
- [ ] Có alert missing referrers/OCI platform drift/destination digest mismatch.
- [ ] Có thể xác định chính xác release đã deploy từ transfer ID/source+destination digests.
- [ ] Rollback images còn được phép theo policy hiện tại, không chỉ tồn tại trong registry.
- [ ] Có incident runbook khi media tamper, key compromise, CVE mới, registry outage.
- [ ] Có two-person review/chữ ký phê duyệt khi mức nhạy cảm yêu cầu.
- [ ] Có rehearsal restore, node replacement, offline registry pull và full deployment từ transfer kit.
- [ ] Mọi exception có owner, phạm vi, phê duyệt, expiry và compensating controls.
- [ ] Không cắt giảm kiểm chữ ký hay quét lỗ hổng để khắc phục áp lực release.

## 44. Ba mươi tình huống phân tích và hướng xử lý

### Tình huống 1 — Hai file cùng tên nhưng bytes khác

`reader.oci.tar` ở đầu nhận có SHA-256 khác signed inventory. **Xử lý:** HOLD/REJECT, quarantine và điều tra custody. Không cập nhật expected hash để “đúng” với bytes đang có.

### Tình huống 2 — File SHA-256 đúng nhưng inventory không ký

Hash khớp một danh sách được lưu cùng USB. **Xử lý:** mới có integrity đối chiếu với nguồn chưa được xác thực; không có authenticity/authorization. Yêu cầu signed manifest và trusted root qua kênh độc lập.

### Tình huống 3 — Chữ ký hợp lệ nhưng test signer

Cosign/crypto check PASS với key ngoài production allowlist. **Xử lý:** REJECT theo signer policy. Chữ ký hợp lệ không làm người ký có quyền release.

### Tình huống 4 — Keyless bundle thiếu chứng chỉ hoặc log proof

Verifier offline không thể kiểm required claims. **Xử lý:** HOLD, bổ sung chứng cứ có provenance phù hợp qua channel được phép; không bật Internet hoặc bỏ qua transparency policy.

### Tình huống 5 — Offline verifier cố gọi Rekor qua mạng

Trong test egress-denied, tool chờ timeout. **Xử lý:** xem version/flags/bundle/trust-root support; điều chỉnh thiết kế để thật sự offline rồi rehearsal. Không mở proxy tạm vào vùng cách ly.

### Tình huống 6 — Cert hiện đã hết hạn

Một chứng chỉ signing ngắn hạn hợp lệ lúc ký nhưng hết hạn lúc import. **Xử lý:** áp policy xác minh thời điểm ký bằng trusted timestamp/log evidence và chain; không suy kết luận từ hệ thống clock hoặc tự bỏ cert-validity checks.

### Tình huống 7 — Đồng hồ vùng cách ly chạy sai ngày

Scanner DB “mới” theo file mtime nhưng timestamp thực đã quá tuổi. **Xử lý:** kiểm trusted time/config, signed DB creation evidence và clock-skew; không đổi ngày thủ công để PASS.

### Tình huống 8 — Docker archive được mở bằng OCI tool không phù hợp

`docker load` thành công nhưng tool referrer không thấy SBOM. **Xử lý:** xác định đúng transport, image graph vs evidence artifacts; import và verify signatures/SBOM riêng.

### Tình huống 9 — Tag `:stable` đã bị thay

Lúc export stable trỏ digest A; lúc import stable ở nguồn đã trỏ B. **Xử lý:** pin A từ release decision; không resolve lại tag động khi verify lô cũ.

### Tình huống 10 — OCI index chỉ còn amd64

Đích có nodes arm64 nhưng transfer tool chỉ chọn local platform. **Xử lý:** export/copy all required platforms, compare OCI descriptors và thử image pull trên node pool tương ứng trong staging.

### Tình huống 11 — Child manifest đủ nhưng layer bị thiếu

Index digest được khai, một blob referenced không tồn tại trong archive. **Xử lý:** reject graph incompleteness, re-export và kiểm descriptor closure; không sửa size/digest để hợp thức hóa.

### Tình huống 12 — Import thay manifest media type và digest

Đích image chạy được nhưng OCI digest khác nguồn. **Xử lý:** HOLD, kiểm conversion/recompression, không gán signatures cũ cho digest mới; ký promotion attestation riêng sau validation theo policy.

### Tình huống 13 — Signature artifact không xuất hiện ở đích

Image được `skopeo copy --all` nhưng registry referrers thiếu. **Xử lý:** nhớ `--all` là multiarch, không tự copy mọi OCI referrers; inventory và chuyển signatures/attestations theo format/registry support.

### Tình huống 14 — SBOM bind vào digest A, production chạy B

SBOM mô tả source image A, destination mapping chưa được kiểm. **Xử lý:** không coi SBOM cover B; tạo verified mapping/re-scan hoặc giữ OCI bytes đúng để giữ digest.

### Tình huống 15 — “SBOM exists” nhưng là JSON tùy ý

File `sbom.json` không đúng SPDX/CycloneDX schema và không có subject binding. **Xử lý:** reject bắt buộc, yêu cầu scanner/evidence chuẩn và signature binding.

### Tình huống 16 — Scan báo 0 critical, DB cũ 90 ngày

**Xử lý:** kiểm freshness SLA và CVE nguồn mới; thường HOLD/RE-SCAN. Không nói image đã “không có CVE” dựa trên kết quả lỗi thời.

### Tình huống 17 — VEX `not_affected` do người không được phép ký

**Xử lý:** không chấp nhận exception. VEX cần trusted producer, affected component/product identifier, justification và policy đối chiếu với SBOM/scan.

### Tình huống 18 — Provenance signer đúng nhưng builder chưa được duyệt

Statement chứng minh build xuất phát từ workflow khác ngoài protected workflow. **Xử lý:** từ chối theo builder/source policy, không chỉ kiểm signature.

### Tình huống 19 — Source commit không khớp change ticket

Chữ ký image đúng, nhưng provenance ghi commit khác bản release đã review. **Xử lý:** HOLD, kiểm CI provenance và approvals, không chỉnh ticket sau cho khớp nếu không có change review.

### Tình huống 20 — USB có file `verify-helper.exe`

Người gửi đề nghị chạy helper ngay trên intake host để kiểm bộ chuyển. **Xử lý:** không thực thi tool chưa được trust; dùng verified tool do vùng đích quản trị.

### Tình huống 21 — Archive có `../secrets`

Tar parser có entry path traversal. **Xử lý:** quarantine/reject, không extract vào host, rà parser/sandbox; archive hash đúng không làm entry an toàn.

### Tình huống 22 — Media seal thay đổi nhưng hashes khớp

**Xử lý:** custody policy có thể yêu cầu HOLD dù bytes không đổi, vì có dấu hiệu truy cập trái phép hoặc lệch quy trình. Integrity và physical accountability là hai cổng riêng.

### Tình huống 23 — Image registry x509 fail

Operator đề xuất `--tls-verify=false`. **Xử lý:** sửa CA/cert SAN/clock/internal DNS và trust chain; không phá TLS cho mọi image pulls.

### Tình huống 24 — Registry 403 vì quyền pull

App Pod không thể pull image approved. **Xử lý:** kiểm Kubernetes imagePullSecret hoặc node credential provider scope và repository RBAC; không cấp registry admin.

### Tình huống 25 — Deployment app image nội bộ, init image bên ngoài

Pod bị `ImagePullBackOff` khi init container chạy. **Xử lý:** inventory/mirror mọi init, sidecar, admission/system images và external runtime dependencies, không chỉ app image.

### Tình huống 26 — Admission webhook keyless kiểm online mỗi Pod create

Trong vùng cách ly webhook timeout, release ngừng. **Xử lý:** triển khai offline verifier/trust bundle/internal decision store có HA; không chuyển `failurePolicy=Ignore` mà thiếu risk approval.

### Tình huống 27 — Registry nội bộ dùng mutable tag `approved`

Một người có push quyền sửa tag, Pod không pin digest. **Xử lý:** tách push/promote roles, audit, tag immutability, image `@sha256` và admission approved digest.

### Tình huống 28 — Khóa ký bị lộ ở vùng CI

Image đã nằm trong air gap nhiều tháng. **Xử lý:** truyền thông tin revocation/denylist theo kênh được duyệt, rà image đã promote/running và timestamp policy; không chỉ chặn lô mới.

### Tình huống 29 — Rollback tag không còn blobs

Registry GC xóa layers/attestations của bản known-good. **Xử lý:** retention/backup đầy đủ OCI graph + evidence và restore rehearsal; không tự kéo bản cũ từ Internet.

### Tình huống 30 — Pod Ready nhưng ảnh hưởng bảo mật chưa giải quyết

Image đã được import và Pod chạy; backend cho phép đọc dữ liệu tenant khác. **Xử lý:** air-gap supply-chain controls không thay application authorization, RBAC, secrets, network segmentation, runtime hardening và incident response.

### Bài kiểm tra kiến thức nhanh

1. SHA-256 của tar có tự chứng minh builder đáng tin? **Không.**
2. OCI index digest có giống digest Docker tar không? **Không nhất thiết; chúng hash các bytes khác nhau.**
3. Tag có immutable mặc định? **Không.**
4. `skopeo copy --all` tự mang mọi chữ ký/SBOM? **Không được giả định.**
5. Cần giữ per-platform manifests/layers khi export multiarch? **Có.**
6. SBOM chỉ là file có tên `sbom.json` đã đủ chưa? **Chưa.**
7. Provenance có bind subject digest không? **Phải xác minh điều đó theo format.**
8. Offline verifier có thể dùng keyless mà không cần bundle/trust roots? **Không được giả định.**
9. Chữ ký hợp lệ với khóa lạ có được deploy không? **Không theo allowlist signer.**
10. Đồng hồ sai có ảnh hưởng certificate/DB age không? **Có.**
11. DB CVE cũ có làm scan “no findings” sai lệch không? **Có thể.**
12. VEX của bên không đáng tin có override CVE không? **Không.**
13. Signed source digest A có trực tiếp xác minh destination digest B không? **Không.**
14. Hash tar đúng có làm archive extractor không còn lỗi bảo mật không? **Không.**
15. Data diode có tự kiểm malware không? **Không.**
16. Có thể thực thi helper từ USB chưa được duyệt để verify USB không? **Không.**
17. Registry nội bộ có cần TLS không? **Có, theo threat model/chính sách.**
18. `imagePullPolicy: IfNotPresent` có đồng nghĩa image đã được ký không? **Không.**
19. Pod Ready có chứng minh SBOM đúng digest không? **Không.**
20. Revocation có tự lan vào vùng air gap tức thời không? **Không, phải có update channel.**

## 45. Rubric học tập và mẫu báo cáo bằng chứng

### 45.1. Thang đánh giá

| Tiêu chí | Hoàn thành khi | Không đạt khi |
|---|---|---|
| Air-gap model | Phân loại đúng physical/diode/restricted egress, mô tả các kênh dữ liệu | Gọi mạng không Internet là bất khả xâm phạm |
| Threat model | Nêu attacker, malicious media, CI compromise, registry drift | Chỉ nêu “chặn Internet” |
| Hash integrity | Phân biệt file hash và OCI manifest/index/layer digests | Dùng checksum tar làm image signature |
| Tag và digest | Resolve/pin immutable digest, phân biệt mutable tag | Tin `:approved` luôn là cùng bytes |
| Multiarch | Kiểm OCI index và per-platform manifests/layers | Chỉ export local amd64 rồi báo image đầy đủ |
| Transfer format | Phân biệt Docker archive, OCI layout, oci-archive, registry referrers | Cho `docker load` giải được mọi loại archive |
| Signed manifest | File inventory có hash/size và signed authority | Tin text checksum file trên cùng USB |
| Signer authorization | Verify key/issuer/identity theo policy | Dùng bất kỳ public key nào do media cung cấp |
| Offline keyless | Hiểu bundle, Fulcio/Rekor trust/log proof/timestamp theo version | Tự bật online verification/skip verify |
| SBOM | SPDX/CycloneDX, coverage và signed subject binding | Tin tên `sbom.json` đủ để được chấp nhận |
| Provenance | Builder/source/commit/workflow/materials và subject identity | Tin builder string trong JSON chưa ký |
| Vulnerability freshness | DB snapshot/age/scanner version/VEX/exception policy | Báo “0 CVE” từ DB rất cũ |
| Chain of custody | Media serial/seal/authorized parties/time và immutable logs | Chỉ so kích thước file |
| Quarantine | Parser limits, malware checks, no auto-exec, no traversal | Extract tar trực tiếp vào host filesystem |
| Registry import | Staging, digest remapping, TLS/RBAC, referrer verification | Đẩy trực tiếp production và dùng tag |
| Kubernetes | Internal digest refs cho app/init/system, admission và runtime evidence | Chỉ mirror app image rồi báo full air gap |
| Offline admission | Verifier không egress, fail-closed theo policy và HA | `Ignore` mọi verification error |
| Revocation | Có kênh update trust/policy/CVE và rà running images | Tin approval/signer mãi không đổi |
| Rollback | Lưu digest/evidence, kiểm trust/DB hiện tại | Rollback về mutable `:previous` vô kiểm |
| Lab A/B | Hash và inventory integrity mô phỏng đúng | Báo đã ký số vì Python tính SHA-256 |
| Lab C/G | OCI graph closure và platform coverage | Bỏ per-platform layers/descriptors |
| Lab D/E | Signer policy và evidence subject consistency | Tin mock Boolean là chữ ký hợp lệ |
| Lab F | Scan DB freshness logic và giới hạn clock | Dùng tuổi DB mẫu như policy mặc định |
| Lab H/I | Custody continuity và tar path risk, không extract | Giải nén payload chưa tin để “xem nhanh” |
| Lab J | HOLD khi destination digest mismatch | Tự sửa signed provenance |
| Lab K | Đọc metadata trong namespace được phép, không lộ Secret | Xin cluster-admin, in kubeconfig và passwords |
| Lab L | Kết luận REJECT khi signer unauthorized | Override allowlist để qua gate |
| Report quality | Ghi PASS/FAIL/NOT_EXECUTED, verified evidence, unknowns/owner | Bịa production signature verification |

### 45.2. Mẫu báo cáo học viên

~~~text
Module: DEVSECOPS_CONTAINER_SECURITY
Lesson: specialized-environments-006
Topic: Môi trường air-gapped và chuyển image cùng bằng chứng kiểm chứng
Mode: synthetic fixtures / authorized disconnected training environment
No production media, registry or Kubernetes modifications: YES / NO

Air-gap topology:
  isolation model (physical/diode/restricted egress):
  approved ingress/egress and trust boundaries:
  transfer ID and intended environment:
  trusted time and offline update channel:

Source release:
  source repository + commit:
  protected builder identity and workflow:
  image source OCI index/manifest digest:
  required platforms and child manifests:
  approved release ticket and signer:
  image/scan/SBOM/provenance artifact versions:

Transfer kit:
  archive format and export tool/version:
  signed inventory and verified signer:
  artifact names/count/size/SHA-256:
  SBOM/provenance/scan/VEX file digests:
  keyless bundle/cert/log evidence if applicable:
  transfer media serial/seal/custody:

Offline intake:
  quarantine, scanner/parser versions:
  trust root fingerprint/policy version:
  crypto signature verification result:
  signer identity authorization result:
  OCI blob/manifest/index verification:
  SBOM/provenance subject match:
  CVE DB provider/snapshot age and risk findings:
  approvals and expiry:

Destination:
  internal registry URL/repository (no credentials):
  verified OCI destination digest:
  source-destination mapping attestation:
  required platforms/referrers present:
  image pull/admission/integration outcomes:
  approved rollback digest and retention:

Lab results:
  A file SHA-256: PASS / FAIL / NOT_EXECUTED
  B file-inventory hash matching fixture: PASS / FAIL / NOT_EXECUTED
  C synthetic OCI graph: PASS / FAIL / NOT_EXECUTED
  D authorized-signer policy fixture: PASS / FAIL / NOT_EXECUTED
  E SBOM/provenance subject fixture: PASS / FAIL / NOT_EXECUTED
  F vulnerability DB freshness: PASS / FAIL / NOT_EXECUTED
  G multiarch platform completeness: PASS / FAIL / NOT_EXECUTED
  H custody ledger consistency: PASS / FAIL / NOT_EXECUTED
  I tar path and entry checks: PASS / FAIL / NOT_EXECUTED
  J source/destination digest mapping: PASS / FAIL / NOT_EXECUTED
  K Kubernetes read-only inspection: PASS / FAIL / NOT_EXECUTED
  L signer-authorization tabletop: PASS / FAIL / NOT_EXECUTED

Decision and handoff:
  overall PASS / HOLD / REJECT / NOT_VERIFIED:
  reasons and residual risks:
  owner/reviewer/approver:
  exceptions with expiry:
  evidence retention location (access-controlled):
  next required action:
  what was NOT tested:
~~~

### 45.3. Dữ liệu bí mật không được đưa vào bài nộp

Không đính kèm container registry passwords, kubeconfig có token, signed private keys, raw production Secrets, customer records, SSH keys hoặc media chứa dữ liệu thật. Hashes, image references, builder identities và logs có thể vẫn là dữ liệu nội bộ nhạy cảm; redaction theo chính sách của tổ chức.

### 45.4. Kết quả lab không thay content QA

Lab fixture PASS chỉ chứng minh logic code minh họa với dữ liệu đã dựng. **Content QA chuyên môn, signature verification thật và production readiness thuộc các hoạt động khác**. Không đưa verdict `PRODUCTION_VERIFIED` vào báo cáo nếu chưa có evidence từ hệ thống có quyền và approved toolchain.

### 45.5. Dọn môi trường

Labs A–J chỉ dùng dữ liệu Python trong bộ nhớ. Lab K chỉ đọc Kubernetes metadata, Lab L chỉ diễn tập. Không xóa registry repositories/cluster resources để dọn. Nếu tổ chức tổ chức thêm lab thật ở sandbox riêng, chỉ xóa resources có owner/approval và giữ evidence audit theo policy.

## 46. Tài liệu tham khảo và tiêu chuẩn để kiểm chứng

Các công cụ OCI/Sigstore/Kubernetes thay đổi theo phiên bản. Trước khi áp vào production, hãy kiểm **release documentation của đúng tool version**, container runtime/registry implementation và quy định kiểm chứng offline của tổ chức; tài liệu tổng quát không chứng minh một feature đã được hỗ trợ trong môi trường đang dùng.

### 46.1. OCI image/distribution

1. [Open Container Initiative — Image Specification](https://github.com/opencontainers/image-spec) — OCI image manifests, indexes, configs, layers và OCI image layout.
2. [OCI Image Layout Specification](https://github.com/opencontainers/image-spec/blob/main/image-layout.md) — cấu trúc layout `oci-layout`, `index.json`, `blobs/`.
3. [OCI Image Manifest](https://github.com/opencontainers/image-spec/blob/main/manifest.md) — descriptors, config và layers.
4. [OCI Image Index](https://github.com/opencontainers/image-spec/blob/main/image-index.md) — multi-platform manifest/index descriptors.
5. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — registry API, manifest retrieval và referrers compatibility theo version.
6. [OCI Artifacts Guidance](https://github.com/opencontainers/image-spec/blob/main/artifacts-guidance.md) — artifacts, subject/referrers trong OCI ecosystem.
7. [Skopeo](https://github.com/containers/skopeo) — image copy/inspect và các transports, `--all`.
8. [containers/image transports](https://github.com/containers/image/blob/main/docs/containers-transports.5.md) — `docker://`, `docker-archive:`, `oci:`, `oci-archive:`.
9. [ORAS](https://oras.land/) — thao tác OCI artifacts, registry referrers theo tooling/release.
10. [go-containerregistry / crane](https://github.com/google/go-containerregistry) — inspect/copy/registry operations.
11. [Docker image save](https://docs.docker.com/reference/cli/docker/image/save/) và [Docker image load](https://docs.docker.com/reference/cli/docker/image/load/) — Docker archive semantics.

### 46.2. Chữ ký, trust và provenance

12. [Sigstore Documentation](https://docs.sigstore.dev/) — các mô hình ký/xác minh, keyless identity và transparency.
13. [Cosign](https://github.com/sigstore/cosign) — image/blob signing, verification CLI, bundles và version-specific flags.
14. [Sigstore protobuf specifications](https://github.com/sigstore/protobuf-specs) — cấu trúc bundles/signature materials, phụ thuộc phiên bản.
15. [Fulcio](https://github.com/sigstore/fulcio) — CA cho short-lived code signing certificates.
16. [Rekor](https://github.com/sigstore/rekor) — transparency log và bằng chứng ghi log.
17. [The Update Framework (TUF)](https://theupdateframework.io/) — nguyên tắc phân phối trust metadata và key rotation, có thể dùng cho threat modeling updates.
18. [SLSA Supply Chain Security Framework](https://slsa.dev/) — build integrity levels/requirements.
19. [SLSA Provenance v1](https://slsa.dev/spec/v1.0/provenance) — builder/source/materials/subject attestation fields.
20. [in-toto](https://in-toto.io/) — software supply-chain attestations và provenance models.
21. [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/pubs/sp/800/218/final) — quản trị release artifacts, provenance và software supply chain.

### 46.3. SBOM, vulnerability, VEX

22. [SPDX](https://spdx.dev/) — một chuẩn SBOM/metadata phần mềm.
23. [CycloneDX](https://cyclonedx.org/) — định dạng SBOM, dependencies và security evidence.
24. [Syft](https://github.com/anchore/syft) — tạo SBOM từ images/filesystem.
25. [Grype](https://github.com/anchore/grype) — vulnerability scanning và database management theo phiên bản.
26. [Trivy](https://github.com/aquasecurity/trivy) — image scanning, SBOM và DB update workflows.
27. [CISA SBOM Resources](https://www.cisa.gov/sbom) — hướng dẫn SBOM/VEX ecosystem và hành trình duy trì thông tin lỗ hổng.

### 46.4. Kubernetes và vùng không kết nối

28. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image names, tags, digests và image pull behavior.
29. [Kubernetes — Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/) — `imagePullSecrets`/credential handling.
30. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — kiểm cấu hình Pod tại admission.
31. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted.
32. [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — webhooks, validation, failure policy và side effects.
33. [Kubernetes — ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — policy-as-code không yêu cầu một webhook tùy biến trong một số use cases.
34. [Kubernetes — ServiceAccounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identity và projected credentials.
35. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — network segmentation không tự đến từ air gap.
36. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit policy/backend và evidence retention.
37. [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — kiểm soát bảo mật bổ sung.

### 46.5. Cách tra đúng thay vì sao chép lệnh mù quáng

Đối với một transfer production, ghi rõ:

~~~text
OCI image/index spec and registry distribution features:
Source/export/import tool name + exact version:
Archive transport syntax verified in rehearsal:
OCI referrer/signature storage mode:
Cosign verifier release and offline bundle format:
Trust roots/fingerprints/issuer/identity policy:
SBOM and provenance schema versions:
Scanner DB format/version/freshness policy:
Kubernetes/CRI/internal registry versions:
Platform list and destination digest mapping:
Security approval, rollback, incident response and owners:
~~~

Khi link hướng dẫn chính thức đổi hoặc một option không còn tồn tại, **không** tự cập nhật production script theo trí nhớ; kiểm source/release docs của phiên bản được duyệt và thử trên staging trước.

## 47. Tổng kết: chuyển được image chưa phải chuyển được niềm tin

Một môi trường air-gapped làm giảm những đường giao tiếp mạng, nhưng **không** tự chứng minh bytes, identity hoặc chính sách của artifact được nhận. Để đưa container image vào vùng biệt lập an toàn, phải quản lý **cả nội dung OCI lẫn bằng chứng đã ký và chuỗi trách nhiệm giữa các vùng**.

Mười điểm quan trọng:

1. **Vẽ đúng ranh giới air gap:** physical isolation, data diode và restricted egress có cơ chế nhập/risks khác nhau. Mô tả mọi kênh update và trust.
2. **Phân biệt các digest:** hash của file tar, OCI manifest/index digest và hashes của blobs là các đối tượng khác nhau; tag không thay content identity.
3. **Chuyển đủ OCI graph:** multiarch index, per-platform manifests và blobs phải đầy đủ; signatures/SBOM/provenance/referrers có thể cần đóng gói/nhập riêng.
4. **Tạo inventory có quyền xác thực:** file name/size/hash chỉ bảo vệ integrity khi manifest được ký bởi nguồn được phép và trust root đã phân phối độc lập.
5. **Xác minh chữ ký và authorization offline:** public key/cert chain/issuer/identity/timestamps/transparency evidence phải phù hợp policy; không dùng online fallback hay tin Boolean `signatureValid` do media cung cấp.
6. **Bind evidence vào subject:** SBOM, SLSA/in-toto provenance, scan/VEX và approval phải trỏ đúng OCI digest. Khi import đổi digest, cần review và signed promotion mapping/new attestations theo policy.
7. **Duy trì tính mới và revocation:** CVE DB, trust roots, signing keys và approvals có tuổi/expiry; không có Internet không có nghĩa những rủi ro mới sẽ tự biến mất.
8. **Có quarantine và custody:** media/diode transfer cần kiểm serial/seal, independent hashes, anti-malware/format validation và hạn chế parser; không chạy tool không tin cậy từ media.
9. **Triển khai bằng digest nội bộ:** registry TLS/RBAC, staging→promotion, admission offline, node pull và mirror tất cả runtime/system dependencies; Pod Ready không chứng minh supply-chain verification PASS.
10. **Đóng quyết định bằng evidence:** export/import logs, OCI graph checks, crypto/identity/policy results, custody ledger, scanner DB age, promotion/rollback records và báo cáo PASS/HOLD/REJECT theo đúng ranh giới đã kiểm.

Trong **DEVSECOPS_CONTAINER_SECURITY**, câu hỏi cuối không phải **“File image đã vào được Kubernetes chưa?”**, mà là **“Đúng OCI subject và mọi platform đã được chuyển chưa, ai có quyền ký và duyệt, SBOM/provenance/scan nào xác minh điều gì ở thời điểm nào, đích đã giữ hay đổi digest ra sao, và chúng ta có đủ bằng chứng offline để chặn, thu hồi, kiểm toán hoặc rollback an toàn hay chưa?”**











