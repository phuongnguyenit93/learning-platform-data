# Liên kết SBOM cùng kết quả kiểm tra với image được ký

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Bảo mật container xuyên suốt chuỗi build, phân phối và chạy workload: thiết kế image, quét lỗ hổng, SBOM, registry, giới hạn đặc quyền Linux, secrets, Pod/Kubernetes policies, giám sát runtime và ứng phó sự cố.  
> **Chương:** Xác thực image.  
> **Trọng tâm:** Liên kết **SBOM**, **kết quả kiểm tra**, **attestation** và **chữ ký image** với **cùng một artifact bất biến**, kiểm tra danh tính bên tạo bằng chứng, phạm vi áp dụng, thời hạn và trạng thái thực được triển khai.  
> **Ghi chú thực hành:** Domain `example.invalid`, digest viết `<...>` và tài khoản trong ví dụ chỉ là placeholder. Các cấu hình policy mô phỏng phải được chuyển thành rule của hệ thống thật và kiểm thử trước khi áp dụng production.

## 1. Câu chuyện: image có chữ ký nhưng SBOM lại thuộc bản trước

Một API chạy trên Kubernetes dùng image `registry.example.invalid/payments/api:stable`. Quy trình phát hành có ba job:

1. Job A xây dựng image và gắn tag `stable`.
2. Job B tạo SBOM, quét CVE rồi upload báo cáo.
3. Job C ký image và triển khai.

Tất cả job đều báo `SUCCESS`. Sau một lần retry, tag `stable` được cập nhật từ digest **D1** sang **D2** giữa job B và C. Kết quả là:

- SBOM và scan report mô tả **D1**.
- Chữ ký xác thực **D2**.
- Kubernetes kéo **D2**.
- Dashboard vẫn ghép cả ba dữ liệu theo **tag stable** và kết luận “image đã quét và đã ký”.

Đó là lỗ hổng thiết kế **liên kết bằng chứng (evidence binding)**. Không nhất thiết có lỗi trong thuật toán chữ ký hay scanner; pipeline đã ghép các bằng chứng **không cùng đối tượng**.

Một tình huống khác còn nguy hiểm hơn: SBOM đúng D2 nhưng được một PR job không tin cậy tự khai “0 CVE”, ký bằng key được policy chấp nhận quá rộng. Khi đó bytes có thể được gắn đúng digest nhưng **người phát hành kết luận không đáng tin**.

**Thông điệp mở đầu:** Một image được ký, một SBOM tồn tại và một scan pass **không đủ**. Hệ thống phải kiểm chứng **cùng image digest, đúng platform, đúng loại bằng chứng, đúng người/công cụ được tin, đúng thời điểm và đúng chính sách**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt image signature, SBOM document, scan result, attestation, provenance và VEX.
2. Giải thích vì sao tag mutable không đủ làm khóa nối bằng chứng; sử dụng OCI manifest/index digest.
3. Xây dựng mô hình evidence graph từ source/build → image digest → SBOM/scan → chữ ký/attestation → release → runtime.
4. Phân biệt **ký image** với **ký tuyên bố về image** và kiểm chứng issuer/signer riêng cho từng bằng chứng.
5. Hiểu cấu trúc in-toto Statement, predicate, DSSE envelope ở mức khái niệm và cơ chế OCI referrers/attachments.
6. Chọn cách kiểm tra subject/digest, trust root, signer identity, predicate type, schema, freshness và policy.
7. Xử lý image đa nền tảng với OCI index và child manifests.
8. Tách kết quả scanner ở thời điểm quét khỏi rủi ro runtime hiện tại khi CVE database thay đổi.
9. Thiết kế release gate, admission policy và runtime reconciliation có xử lý missing/stale/untrusted evidence.
10. Thực hành các bài lab mô phỏng, nhận diện các tình huống chữ ký hợp lệ nhưng bằng chứng sai hoặc thiếu.

## 2. Từ “tài liệu đính kèm” sang “chuỗi chứng cứ có thể kiểm toán”

Trong quy trình đơn giản, SBOM và scan report thường được lưu thành các file JSON hoặc CSV trong CI. Nhưng nếu chỉ dựa vào tên file, tag hoặc build number, các bằng chứng có thể bị gán nhầm cho artifact khác.

Ví dụ:

```text
Image tag: payments-api:stable
SBOM filename: sbom-stable.json
Scan report: scan-stable.json
Signature: image-signature
```

Tên gọi không cho biết các file có cùng mô tả **một image chính xác** hay không.

Mô hình mạnh hơn:

```text
Source commit S
   |
   +--> Trusted build run R
             |
             +--> Image digest D (OCI manifest/index)
                       |
                       +--> SBOM document: subject = D
                       |
                       +--> Vulnerability report: subject = D
                       |
                       +--> Image signature: signed subject = D
                       |
                       +--> Build provenance: subject = D
                       |
                       +--> Release approval: digest = D
                       |
                       +--> Pod/CRI actual image = D or approved child
```

**Evidence graph** có các nút là artifact và bản ghi, các cạnh là tuyên bố “document X nói về digest D” hoặc “identity I ký tuyên bố T”. Mỗi cạnh cần kiểm được, không chỉ tin tên đường dẫn hoặc tag.

### 2.1. Ba lớp kiểm tra độc lập

| Lớp | Câu hỏi | Ví dụ lỗi |
|---|---|---|
| **Identity / integrity** | Có đúng bytes của subject đã được ký/hash không? | Scan D1, deploy D2 |
| **Authenticity / trust** | Người/công cụ ký bằng chứng có được phép phát biểu điều đó không? | Untrusted PR tự ký kết quả “pass” |
| **Semantic / policy** | Bằng chứng có nói điều ta cần biết và còn hiệu lực không? | SBOM chỉ có OS packages, bỏ qua JAR embedded |

Ký một JSON chỉ bảo đảm **nội dung JSON không bị thay đổi sau khi ký** trong điều kiện khóa và thuật toán còn tin cậy; không bảo đảm các câu trong JSON là sự thật.

## 3. Từ điển khái niệm cần tách rõ

| Khái niệm | Nội dung | Không tự chứng minh |
|---|---|---|
| **OCI image** | Content gồm manifest/index, config và layers | Không chứa mã độc |
| **Image digest** | Hash định danh bytes manifest/index/blob | Ai đã build hoặc được phép phát hành |
| **Tag** | Tên tham chiếu đến image manifest/index | Bất biến theo thời gian |
| **Image signature** | Chữ ký xác thực một subject image theo scheme | Image sạch CVE |
| **SBOM** | Danh mục thành phần phần mềm và mối quan hệ | Scanner đã kiểm tất cả CVE |
| **Scan result** | Kết luận theo tool, ruleset, database và thời điểm | Không có lỗ hổng chưa biết |
| **Attestation** | Tuyên bố có cấu trúc về subject, được ký theo cơ chế tin cậy | Mọi predicate bên trong đều đúng |
| **Provenance** | Bằng chứng về source, builder, workflow/materials | Runtime configuration luôn an toàn |
| **VEX** | Tuyên bố trạng thái ảnh hưởng của vulnerability đối với sản phẩm | Quyền chấp nhận rủi ro kinh doanh |
| **Trust policy** | Quy tắc chấp nhận signer, subject, predicate và conditions | Có hiệu lực nếu không được enforce |
| **Evidence freshness** | Bằng chứng còn phù hợp với policy và dữ liệu hiện tại | CVE chưa từng xuất hiện |

### 3.1. Chữ ký image và attestation có cùng một tác dụng không?

Không.

- **Image signature:** một identity ký để xác nhận artifact có digest D theo chính sách ký.
- **SBOM attestation:** một identity/công cụ khẳng định “SBOM S mô tả image D” bằng statement có chủ thể được xác định.
- **Scan attestation:** identity/công cụ khẳng định “đã quét image D bằng tool/database/policy X tại T, kết quả Y”.
- **Build provenance attestation:** workflow/builder khẳng định “D được tạo từ nguồn/materials/config trong quy trình R”.

Có thể dùng cùng cryptographic infrastructure để ký, nhưng **trust và vai trò** khác nhau. Một release signer không nhất thiết có quyền tự tạo CVE finding hoặc VEX `not_affected`.

### 3.2. “Đã ký” không đồng nghĩa “được phê duyệt”

Nếu bất kỳ developer key nào cũng được policy chấp nhận, attacker chiếm key dev có thể ký image xấu và vượt gate. Phải kiểm **allowed identity**, source/workflow và scope theo repository/environment, không chỉ `signature_valid: true`.

## 4. OCI manifest, image index, digest: khóa định danh subject

Một OCI image single-platform thường gồm manifest JSON trỏ tới config và layers qua descriptors và digests. Với đa nền tảng, một OCI image index trỏ tới những manifests cho từng platform.

```text
registry.example.invalid/team/api:release
                |
                v
         index@sha256:<INDEX>
             /            \
   amd64 manifest       arm64 manifest
   sha256:<AMD64>        sha256:<ARM64>
        |                     |
   config + layers      config + layers
```

### 4.1. Vì sao digest tốt hơn tag?

Tag `release` có thể thay đổi nếu registry cho phép. Digest tham chiếu tới bytes theo content-addressable model; nếu bytes manifest/index đổi, digest của đối tượng đó phải đổi theo hash.

Tuy nhiên:

- Digest **không tự chứng thực publisher**. Một malicious image cũng có digest hợp lệ.
- Digest của **index** và digest của **child manifest** không giống nhau.
- Khi mirror/import/repack transform manifests, digest có thể thay đổi; phải kiểm subject mới.
- Digest của layer blob không thay thế digest của image manifest/index.
- OCI image ID/config digest và remote manifest digest là các định danh khác nhau.

### 4.2. Ví dụ: một tag là một tên, không phải subject ổn định

```text
T1: api:stable → sha256:<D1>
T2: api:stable → sha256:<D2>

scan report tagged "stable" at T1
signature for "stable" resolved at T2
```

Kết luận hợp lệ phải là:

```text
scan.subject == signature.subject == deployed.expectedDigest
```

Với multiarch, điều kiện cần điều chỉnh để cho phép index digest và child manifests thuộc **cùng index được kiểm chứng**.

### 4.3. Digest pinning có thay vulnerability remediation không?

Không. Pin một digest giúp chống tag drift, nhưng digest cũ vẫn giữ code vulnerable nếu có. Khi CVE được sửa, pipeline phải build artifact mới, scan/sign digest mới và rollout.

## 5. Vấn đề riêng của image đa kiến trúc

Giả sử một release có:

```text
Index I:
  linux/amd64 -> manifest A -> package libsample 1.4
  linux/arm64 -> manifest B -> package libsample 1.3
```

Nếu chỉ quét `A` và ký `I`, không thể tự kết luận `B` không có vulnerability. Một chữ ký hợp lệ cho index I chứng minh subject được ký, nhưng **không cung cấp coverage SBOM/scan cho tất cả children** nếu không có bằng chứng đó.

### 5.1. Hai mô hình evidence coverage

| Mô hình | Cách dùng | Điều phải xác minh |
|---|---|---|
| Mỗi child một SBOM/scan | A và B có report riêng | Children A/B thuộc đúng signed index I; đủ required platforms |
| SBOM/scan aggregate cho index | Một statement mô tả nhiều platforms | Schema rõ per-platform components, coverage và mapping I→A/B |

Không mặc định công cụ `syft`, `grype` hoặc `trivy` tự kiểm mọi platform chỉ vì tham chiếu tag multiarch. Cần kiểm flag/platform, tool version và output evidence.

### 5.2. Admission xét gì?

Một policy có thể yêu cầu index I được ký và mọi child thuộc tập platforms được phép có SBOM/scan hợp lệ; khi node chọn B phải đảm bảo B đã được kiểm. Cách triển khai khác nhau theo registry/admission tool; không dùng policy kiểu “có một SBOM bất kỳ trên index” nếu cần coverage tất cả platforms.

### 5.3. Runtime imageID

Kubernetes container status `imageID` có thể chứa runtime-specific representation hoặc selected child digest. Khi đối chiếu phải hiểu sự khác nhau giữa index digest, child manifest digest và config digest; đừng báo drift chỉ vì chúng không cùng chuỗi.

## 6. SBOM mô tả cái gì và bị giới hạn ở đâu?

**Software Bill of Materials (SBOM)** là inventory có cấu trúc về components, versions, identifiers, dependencies, licenses và relationships theo khả năng producer.

Các format thường gặp:

- **SPDX:** ecosystem đặc tả và truyền thông metadata về phần mềm/components.
- **CycloneDX:** BOM-oriented format hỗ trợ software components và nhiều loại metadata.
- **Syft JSON** hoặc tool-native representation: thuận tiện nội bộ, có thể cần chuyển sang chuẩn trao đổi tùy policy.

### 6.1. SBOM tối thiểu cần truy vết

| Trường | Vì sao quan trọng |
|---|---|
| Subject digest/platform | Chứng minh SBOM nói về image nào |
| Tool/version/producer | Xác định ai và bằng phương pháp nào tạo inventory |
| Creation timestamp | Đối chiếu với build/scan/release |
| Package name/ecosystem | Tránh nhầm package OS và language |
| Full version/release | Matching với vendor advisories và backports |
| purl/CPE khi phù hợp | Chuẩn hóa identifier |
| Package relationships | Phân biệt direct/transitive/static imports |
| File hashes/locations (nếu có) | Tăng khả năng truy dấu binary và embedded deps |
| Coverage notes | Biết những thành phần không được quan sát |

### 6.2. Không phải SBOM nào cũng “đầy đủ”

Một tool có thể:

- Tìm `dpkg`/`rpm`/`apk` nhưng bỏ binary copy thủ công.
- Đọc `package-lock.json` dù runtime image không chứa package được nhắc.
- Không nhận ra thư viện static-linked trong Go/Rust/native binary.
- Không phát hiện custom JAR, shaded dependency hoặc plugin runtime.
- Bỏ qua builder stage hoặc multi-platform child.
- Dùng purl không đủ qualifiers để mapping đúng distro/arch.

**Một SBOM có chữ ký không chứng minh inventory đầy đủ**. Chữ ký bảo vệ danh tính và toàn vẹn của tuyên bố; tính đầy đủ đòi coverage assessment và producer trust.

### 6.3. Sinh SBOM cho cái gì?

Đối với release gate runtime, ưu tiên tạo SBOM từ **final image digest được định triển khai**. Có thể bổ sung source SBOM, build-stage SBOM hoặc SBOM cho host/runtime, nhưng phải ghi rõ mỗi document có subject khác nhau.

## 7. Kết quả kiểm tra là gì và có thể nhầm ở đâu?

“Kiểm tra” có thể bao gồm nhiều loại:

- Vulnerability scan (OS packages, language dependencies, binaries).
- Malware/signature/secret scanning trong image layers.
- License/compliance checks.
- Misconfiguration checks đối với image config/Dockerfile.
- Security tests hoặc policy evaluation.
- Provenance/build integrity checks.
- Runtime posture/admission checks (không thể gộp tự động với image scan).

### 7.1. Một scan report đáng tin phải có

```text
scan.subjectDigest = D
scan.subjectPlatform = P (nếu cần)
scan.tool = name + version + config
scan.database = source + revision/timestamp
scan.startedAt / finishedAt
scan.findings = IDs + package evidence + affected/fixed status
scan.policy = rule set/version (nếu kết luận pass/fail)
scan.producerIdentity = trusted scanner workflow
scan.resultStatus = success / partial / failed / unknown
```

Đây là **mô hình metadata gợi ý**, không phải một schema chuẩn tương thích mọi scanner.

### 7.2. Vulnerability scan không tương đương “SBOM có CVE”

SBOM liệt kê package; scanner so inventory và các tín hiệu khác với advisory database. Một package trong SBOM không tự là vulnerable; một package không được SBOM phát hiện cũng không đồng nghĩa không có CVE.

### 7.3. Scan `success` khác scan `pass`

- **Execution success:** scanner chạy thành công, tạo report và trả kết quả.
- **Security policy pass:** report đáp ứng ngưỡng cho release.
- **No findings:** scanner không phát hiện findings trong phạm vi/DB hiện tại.

Ba trạng thái có thể khác nhau. Tool exit code 0 vì chỉ chạy thành công không nhất thiết báo vulnerability policy pass. Một report bị lỗi tải database không được diễn giải là “zero vulnerabilities”.

### 7.4. Không dùng kết quả scan cho tag cũ để thẩm định tag mới

Nếu scan target là `repo:latest`, cần lưu digest đã resolve khi scanner chạy và so nó với digest được ký. Lưu mỗi file `scan-latest.json` không đủ.

## 8. Chữ ký image: kiểm tra mật mã và kiểm tra chính sách

### 8.1. Chữ ký xác thực điều gì?

Với scheme tương thích, chữ ký chứng minh signer sở hữu/được cấp một khóa/identity đã ký một thông điệp liên kết tới image digest hoặc statement. Verifier kiểm cryptographic signature và trust root/certificate/key.

Nhưng một kết quả `signature cryptographically valid` chưa trả lời:

- Signer này có được **phép ký release production** không?
- Chữ ký thuộc image digest đang triển khai hay image khác?
- Certificate/OIDC subject có đúng repo/branch/workflow không?
- Chữ ký có bị tạo sau khi key/identity compromise?
- Bản ký có được policy chấp nhận theo thời hạn/thu hồi hay không?
- SBOM/scan có được tạo bởi identities khác với quyền phù hợp?

### 8.2. Key-based và keyless

**Key-based signing:** dùng private key được bảo vệ, triển khai trust public key/certificate. Cần custody, rotation, separation of duties và response khi key bị lộ.

**Keyless/OIDC-based signing:** có thể dùng certificate ngắn hạn gắn identity OIDC, trust roots và transparency evidence theo scheme. Policy cần khóa vào issuer/subject/workflow/branch, không cho rằng mọi identity của cùng OIDC provider đều được phép phát hành.

### 8.3. Ký image không thay ký SBOM/scan

Nếu một image digest được release signer ký nhưng SBOM report nằm trong file không có cơ chế integrity/authenticity, attacker có thể thay file trước policy gate. Cần bảo vệ SBOM/scan qua ký attestation, hệ lưu trữ bất biến có ACL, provenance của scanner và xác minh subject; ký attestation thường là lựa chọn rõ ràng để trao đổi giữa hệ thống.

## 9. Attestation: lời tuyên bố có chủ thể và bằng chứng

Attestation là tuyên bố có thể kiểm chứng về một subject: “image D được build bởi workflow X”, “SBOM S cho D”, “scan bằng tool Y trên D tại thời điểm T”. Trong hệ in-toto/Sigstore, có thể có **Statement** gồm subject, predicateType và predicate, được ký qua DSSE hoặc cơ chế liên quan.

```mermaid
flowchart LR
    IMG["OCI image digest D"]
    SBOM["SBOM predicate"]
    SCAN["Scan predicate"]
    PROV["Provenance predicate"]
    SBOMATT["Signed SBOM attestation"]
    SCANATT["Signed scan attestation"]
    PROVATT["Signed build attestation"]
    IMG -. "subject" .-> SBOMATT
    IMG -. "subject" .-> SCANATT
    IMG -. "subject" .-> PROVATT
    SBOM --> SBOMATT
    SCAN --> SCANATT
    PROV --> PROVATT
    RELEASE["Release/admission policy"] --> SBOMATT
    RELEASE --> SCANATT
    RELEASE --> PROVATT
```

### 9.1. “Statement subject” là gì?

Trong mô hình in-toto Statement, `subject` chứa identifier và digest của artifact được tuyên bố. Một statement có thể nói về nhiều subjects; policy cần kiểm **subject bắt buộc đúng digest và phạm vi**. Tên artifact trong subject là thông tin hữu ích, nhưng digest mới là khóa integrity cần đối chiếu.

### 9.2. “Predicate” là gì?

Phần `predicate` chứa nội dung của claim, và `predicateType` xác định schema/semantics. Một SBOM predicate không tự biến thành vulnerability scan result; mỗi loại cần parser/validator và policy riêng.

### 9.3. “Envelope” là gì?

DSSE (Dead Simple Signing Envelope) đóng gói payload và chữ ký theo định dạng có quy tắc chống nhầm lẫn payload type trong verification. Nó không có nghĩa mọi consumer có thể bỏ qua việc xác minh schema, identity và subject.

### 9.4. Có cần ký cả file SBOM nguyên bản không?

Một hệ có thể ký SBOM document độc lập, tạo signed attestation chứa SBOM, hoặc lưu attestation có reference tới SBOM content hash/URI. Quan trọng là **chuỗi hash/subject và authorization không bị đứt**:

- Nếu attestation chứa nguyên SBOM, xác minh signature trên statement và subject.
- Nếu chỉ tham chiếu SBOM bên ngoài, verify content digest của SBOM được tải.
- Nếu attach vào OCI registry, verify subject digest và identity của người tạo.
- Khi convert format, hash của file có thể đổi; cần provenance/transform và subject đúng.

## 10. Ví dụ in-toto Statement tối giản để đọc, không dùng làm bản ghi chuẩn

Ví dụ sau mô phỏng một cấu trúc Statement nhằm giải thích cách liên kết với image. **Nó không phải một attestation đủ để phát hành**, không bao gồm SBOM SPDX đầy đủ hoặc DSSE signature:

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.invalid/team/api",
      "digest": {
        "sha256": "<64-hex-image-manifest-digest>"
      }
    }
  ],
  "predicateType": "https://spdx.dev/Document",
  "predicate": {
    "note": "LAB_PLACEHOLDER_NOT_AN_SPDX_DOCUMENT"
  }
}
```

### 10.1. Ba điều phải kiểm

1. `subject.digest.sha256` bằng image manifest/index digest được release/policy phê duyệt.
2. `predicateType` là kiểu mà verifier được cấu hình để hiểu, không chấp nhận arbitrary predicate như bằng chứng SBOM hợp lệ.
3. `predicate` phải thỏa schema của kiểu đã khai báo; ví dụ `note` ở trên **không phải SPDX document hợp lệ**.

### 10.2. Vì sao ví dụ cố ý không hoàn chỉnh?

Khi dạy, một JSON hợp lệ về cú pháp không đủ chứng minh là attestation hợp lệ. Trong thực tế cần producer tin cậy, đúng schema, signature envelope, identity policy, subject binding và timestamp/freshness.

### 10.3. Digest subject và digest của tài liệu

Đừng nhầm hash **image** với hash **SBOM JSON**. Hai đối tượng có bytes và hashes khác nhau. Muốn kiểm tệp SBOM tải từ storage ngoài registry, cần kiểm hash riêng của tệp và mối liên hệ được ký đến image subject.

## 11. OCI referrers: gắn bằng chứng với image trong registry

Một OCI registry có thể lưu thêm artifacts tham chiếu tới một image digest qua cơ chế **subject/referrers**. Những artifacts như signatures, SBOMs và attestations có thể được công cụ lưu dưới dạng OCI manifest có `subject` trỏ vào image tương ứng hoặc theo các mô hình/fallback tương thích.

```mermaid
flowchart TB
    Image["Image D (OCI manifest/index)"]
    Sig["Signature artifact"]
    Sbom["SBOM attestation artifact"]
    Vex["VEX artifact"]
    Scan["Scan result attestation artifact"]
    Image --> Sig
    Image --> Sbom
    Image --> Vex
    Image --> Scan
    Note["Referrer discovery phải được kiểm identity + subject + policy"]
    Sig --> Note
    Sbom --> Note
    Vex --> Note
    Scan --> Note
```

### 11.1. Referrer tồn tại ≠ referrer đáng tin

Một actor có quyền upload artifact có thể đẩy thêm attestation nói “scan pass” nhưng không được issuer tin cậy ký. Registry chỉ giúp **discover** những gì có liên quan tới subject; admission/release gate phải kiểm identity, signature, type và nội dung.

### 11.2. Đừng tin tên tag của attestation

Một số công cụ dùng tag naming/fallback để lưu chữ ký hoặc chứng cứ liên quan khi registry không hỗ trợ đầy đủ referrers API. Các tags đó cũng có thể chịu retention/mutability policy riêng. Không chỉ dò theo tag rồi coi mọi bytes là đáng tin; hãy verify đúng subject/signature.

### 11.3. Artifact bị mất vì replication/GC

Một registry có thể copy image bytes nhưng bỏ sót referrers/signatures/SBOM hoặc retention/GC có thể dọn attestation khác lifecycle. Sau replication/promotion cần kiểm **evidence vẫn được discover và verify ở registry đích**, không chỉ xác nhận image pull được.

### 11.4. Không mặc định mọi registry hỗ trợ cùng API

OCI Distribution/Referrers API, media types, artifact manifests, index và fallback khác nhau theo công cụ/vendor/version. Trước khi thiết kế policy, thực hiện compatibility test với registry đích; lưu subject identity và verification result để không phụ thuộc hoàn toàn vào một lệnh attach.

## 12. Ký SBOM và ký kết quả quét: hai loại assertion khác nhau

| Đối tượng | Được producer khẳng định | Ai nên có quyền phát hành? |
|---|---|---|
| Image signature | Image digest thuộc release được ký | Protected release signer |
| SBOM attestation | Document mô tả components của digest D | Trusted SBOM generator/CI job |
| Vulnerability scan attestation | D được scan theo rules/DB/tool; findings và status | Trusted scanner job/service |
| Provenance | D được build bởi workflow/source/materials đã khai | Trusted build system |
| VEX | Product D có status affected/not_affected/fixed theo lý do | Vendor/product security authority |
| Approval record | D được phép vào môi trường E theo chính sách P | Release approver/policy engine |

### 12.1. Separation of duties

Không dùng một identity không giới hạn để vừa build source chưa review, vừa ký scan pass, vừa cấp VEX not_affected, vừa approve production. Khi cùng một pipeline làm nhiều việc, phải có **phân biệt job identity, permission, branch protection và approval authority**.

### 12.2. Signed false statement

Một attacker có thể ký một bản scan giả nếu có quyền signer; verification sẽ trả chữ ký hợp lệ nhưng policy vẫn phải bác bỏ signer không nằm trong allowlist scanner hoặc report không chứa thông tin cần thiết.

### 12.3. SBOM có thể được tạo ở nhiều thời điểm

- Source SBOM được tạo trước build.
- Build SBOM liệt kê materials/build dependencies.
- Runtime/final-image SBOM mô tả artifact đã phát hành.
- Post-deployment inventory xác định actual digest và runtime packages theo khả năng.

Nếu policy yêu cầu final image SBOM, một source-only SBOM không phải bằng chứng tương đương. Giữ đúng subject và provenance của từng bản.

## 13. Trust roots, identities và phân quyền xác minh

Mô hình có thể gồm:

```text
Protected builder identity  ---> signed provenance
SBOM job identity            ---> signed SBOM attestation
Scanner identity             ---> signed scan attestation
Release signer identity      ---> image signature
Security approver            ---> time-bound exception
Admission verifier           ---> evaluates all against image D
```

### 13.1. Một signature được chấp nhận khi nào?

Điều kiện ví dụ:

- Signature cryptographically valid với trusted key/certificate chain.
- Subject digest đúng.
- Certificate/OIDC issuer đúng.
- Signer identity đúng repo, workflow, branch/tag và environment.
- Timestamp/transparency evidence đủ theo signing scheme và policy.
- Key không bị thu hồi/compromised theo policy tại thời điểm đánh giá.
- Không dùng algorithms/media types ngoài allowlist.

### 13.2. Một scan attestation được chấp nhận khi nào?

Ngoài kiểm chữ ký:

- Producer là scanner service được phê duyệt, không phải arbitrary developer.
- Scan report subject đúng D/platform.
- Tool version/config và database freshness đáp ứng policy.
- Không có lỗi partial scan/bỏ qua OS/app ecosystem không được duyệt.
- Result schema hợp lệ và có source của severity/CVE.
- Rule set/version được phê duyệt cho môi trường.
- Exception nếu có hợp lệ về scope, approver và expiry.

### 13.3. Sự thật không thể quyết định chỉ từ một bit

Một biến `is_signed=true` không đủ. Thay bằng một **policy decision** có audit: signer identity, signature reference, subject digest, predicate verification, source timestamp, policy version và reason.

## 14. Evidence graph và hệ thống phát hành theo digest

```mermaid
flowchart LR
    SRC["Source S"]
    CI["Protected build R"]
    D["Image digest D"]
    B["SBOM subject=D"]
    V["Scan subject=D"]
    P["Provenance subject=D"]
    S["Signature subject=D"]
    G["Policy gate"]
    REL["Release D"]
    RUN["Runtime D / child manifest"]
    SRC --> CI --> D
    D --> B --> G
    D --> V --> G
    CI --> P --> G
    D --> S --> G
    G -->|"PASS"| REL --> RUN
    G -->|"FAIL"| REJECT["Reject / investigate"]
```

### 14.1. Các invariants cần enforce

- Image subject từ registry **bằng** subject của image signature.
- SBOM, scan và provenance có subject trỏ đến **cùng D** hoặc coverage được xác định minh bạch cho index/children.
- Chữ ký/attestation được tạo bởi **identity đúng vai trò**.
- Scan report không cũ vượt ngưỡng của policy.
- D đã được kiểm và phê duyệt trước khi release.
- Kubernetes deploy đúng release digest, không chỉ tag.
- Các node dùng manifest child thuộc index đã được đánh giá.
- Nếu một bằng chứng bị thiếu/invalid, quyết định fail mode rõ và có audit.

### 14.2. Tính nhất quán chéo quan trọng hơn vị trí lưu file

SBOM có thể được lưu trong registry, transparency log, CI artifact store hoặc external evidence repository. Điều quan trọng là **có thể truy xuất, xác thực và ràng buộc bằng hash/signature/subject** khi đánh giá.

### 14.3. Quản lý đồng thời version tài liệu và version policy

Một SBOM được tạo ở thời điểm T1, scan T2, approval T3. Nếu ruleset đổi ở T4, quyết định T3 không tự hợp lệ mãi. Release gate cần hiểu policy snapshot và cách reevaluate khi CVE/registry trust biến đổi.

## 15. Pipeline chuẩn: Build → Digest → SBOM → Scan → Attest → Sign → Promote

Một quy trình gợi ý:

1. **Chọn source tin cậy:** protected commit/tag, review status, builder identity và materials.
2. **Build candidate:** không nhúng secrets, pin dependencies/base image theo policy.
3. **Chốt image digest D:** dùng immutable registry reference; ghi index/child identities.
4. **Sinh SBOM từ D:** inventory OS/app packages, platform, producer, coverage.
5. **Scan D hoặc SBOM D:** kiểm scanner database cập nhật, source CVE, report schema.
6. **Đánh giá findings:** CVSS/EPSS/KEV/context, VEX và exceptions theo scope/expiry.
7. **Phát hành attestations:** trusted jobs ký statements liên kết tới đúng D.
8. **Ký image:** protected signer ký đúng D khi release conditions đạt.
9. **Promote:** đưa approved artifact/evidence vào release registry; verify target digest.
10. **Admission/deploy:** xác nhận signer, subject, SBOM/scan/policy và cấu hình Pod.
11. **Runtime verify:** xác nhận nodes thực chạy D hoặc approved child; continuous reassessment.

### 15.1. Thứ tự không phải quy tắc mật mã tuyệt đối

Một hệ có thể ký image trước khi scan rồi ký approval sau đó. Điểm bất biến là **không cho release khi bằng chứng còn thiếu** và mọi statements đều ràng buộc cùng subject. Đừng tin việc “job sign chạy cuối” nếu không có gate thực enforce điều kiện.

### 15.2. Không tái sử dụng scan khi rebuild đổi bytes

Nếu Dockerfile/repository revision không đổi nhưng base image `latest` đã di chuyển, build mới có thể tạo D2. Scan của D1 **không** tự áp dụng cho D2, kể cả code nguồn giống nhau. Tái sử dụng kết quả chỉ được phép theo quy tắc xác nhận equivalent subject/coverage đã được chứng minh.

### 15.3. Bằng chứng thiếu phải là trạng thái riêng

Kết quả nên phân biệt:

- `PASS`: có đủ evidence đáng tin đáp ứng policy.
- `FAIL`: evidence hợp lệ nhưng vi phạm policy.
- `UNKNOWN/MISSING`: không có hoặc không thể kiểm chứng.
- `STALE`: có bằng chứng nhưng quá hạn hoặc database không còn đạt freshness.
- `ERROR`: verifier/tool/network không thể đánh giá.

Không biến `UNKNOWN` thành “0 finding” hoặc `PASS`.

## 16. Ví dụ dùng công cụ ở mức tham khảo

Các câu lệnh minh họa tương tác với **registry và công cụ được tổ chức phê duyệt**; cú pháp có thể khác theo version. Tham chiếu `example.invalid` và digest placeholders không chạy nguyên xi.

### 16.1. Lấy thông tin digest

```bash
docker buildx imagetools inspect \
  registry.example.invalid/team/api:release
```

Đọc manifest/index, platforms và digest đã resolve. Có thể dùng OCI tooling khác như ORAS/Skopeo tùy môi trường.

### 16.2. Sinh SBOM từ digest

```bash
syft registry.example.invalid/team/api@sha256:<verified-digest> \
  -o spdx-json
```

Output cần được bảo vệ và gắn metadata producer/subject. Không coi dòng lệnh này tự tạo **signed attestation** hoặc đầy đủ inventory nếu tooling không hỗ trợ binary/platform.

### 16.3. Quét lỗ hổng trên cùng digest

```bash
grype registry.example.invalid/team/api@sha256:<verified-digest>
# Hoặc theo công cụ được duyệt:
trivy image --scanners vuln \
  registry.example.invalid/team/api@sha256:<verified-digest>
```

Scanner có thể dùng database/config khác nhau; lưu tool version, DB revision và kết quả đầy đủ. Một report `zero critical` chưa chứng minh an toàn hoặc pass nếu policy cần xét CVE/KEV/coverage khác.

### 16.4. Kiểm chữ ký image

```bash
# Ví dụ key-based verification; public.pem là public key
# được cấp qua trust policy có kiểm soát, không tự tải từ artifact.
cosign verify --key ./public.pem \
  registry.example.invalid/team/api@sha256:<verified-digest>
```

Đây là ví dụ một nhánh verification bằng key. Trong production, phải áp policy cho đúng **trusted public key/signer identity**, certificate/OIDC issuer, digest và evidence phù hợp. Với keyless verification, flags/workflow khác và phải kiểm identity; không dùng `--insecure-ignore-tlog` hoặc bỏ identity checks chỉ để vượt lỗi.

### 16.5. Kiểm attestation

Công cụ như Cosign có lệnh verify-attestation nhưng flags về type, identity, trust material và policy phụ thuộc version/scheme. Vì vậy trong bài này nên biểu diễn **hợp đồng xác minh** ổn định hơn là giả một CLI luôn đúng:

```text
verify_attestation(
  subject_digest = D,
  predicate_type = expected_type,
  trusted_signer = "approved-sbom-producer",
  expected_platforms = [...],
  schema_valid = true,
  freshness_policy = approved_policy
)
```

Đoạn trên là pseudocode, **không** phải lệnh có thể chạy. Khi triển khai hãy sử dụng tài liệu version đã pin của công cụ và test negative (sai digest, sai issuer, stale DB, thiếu predicate).

## 17. Điểm yếu khi tạo SBOM trong builder so với quét final image

Một số build systems tạo SBOM trong quá trình build; có công cụ quét filesystem của final image sau build. Cả hai hữu ích nhưng có thể khác phạm vi.

| Thời điểm | Ưu điểm | Rủi ro nếu dùng nhầm |
|---|---|---|
| Source dependency analysis | Biết manifests/lockfile, transitive deps | Không chắc package nào vào runtime artifact |
| Build-time SBOM | Biết materials/toolchain và provenance | Có thể gồm builder-only packages |
| Final image SBOM | Gắn gần bytes runtime đang deploy | Có thể bỏ static embedded binaries khi scanner thiếu coverage |
| Runtime package inspection | Đối chiếu thành phần thực với image | Có thể không đọc được distroless/read-only rootfs; runtime drift |

### 17.1. Khi nào phải có nhiều SBOM?

- Multi-stage Dockerfile: builder dependencies có build-time risks, runtime dependencies khác.
- Multi-platform release: mỗi child có package versions khác nhau.
- Statically linked binary: cần source/build provenance hoặc binary analysis để thấy embedded libs.
- Plugin system: dynamic dependencies chỉ tải sau runtime, cần inventory/supply-chain controls khác.

### 17.2. Điều kiện tối thiểu để tin SBOM producer

Producer có nguồn identity, tool version, config, trust boundary và đầu vào đã xác minh. Một người bất kỳ đưa lên file SPDX hợp lệ cú pháp không trở thành trusted SBOM issuer.

## 18. Kết quả quét trong ngữ cảnh CVE, CVSS, EPSS và KEV

Một scan attestation có thể nói về findings tại T nhưng không thay quyết định ưu tiên vận hành.

### 18.1. Dữ liệu cần phân biệt

- **CVE ID:** vulnerability identity.
- **CVSS score/vector:** đặc tính khai thác/tác động kỹ thuật theo framework/version.
- **EPSS:** dự báo xác suất khai thác trên khoảng thời gian của mô hình, thay đổi theo ngày.
- **KEV status:** bằng chứng có trong catalog known exploited khi được ghi nhận, không bao phủ tất cả khai thác.
- **Fixed package status:** theo vendor/advisory/distro backport.
- **Reachability/exposure:** có attack path tới vulnerable component trong deployment?
- **Risk acceptance:** quyết định tổ chức có owner, phạm vi và thời hạn.

### 18.2. Một scan “pass” có thể bị cũ

Ngày T1 scanner không thấy CVE X; ngày T2 vendor công bố CVE X ảnh hưởng package trong D. D vẫn là cùng digest và chữ ký image vẫn hợp lệ, nhưng **security assessment phải được cập nhật**.

### 18.3. Đừng ký kết luận “permanently safe”

Signed scan report chỉ xác nhận một kết luận theo dữ liệu/tiêu chí thời điểm; vulnerability knowledge không bất biến theo image digest. Xác minh freshness, cảnh báo CVE mới và rescan theo chính sách.

## 19. VEX và bản vá backport: gắn phạm vi đến từng image

VEX (Vulnerability Exploitability eXchange) cung cấp tuyên bố về trạng thái affected/not_affected/fixed/under_investigation theo model hỗ trợ.

### 19.1. Tại sao cần VEX?

Image D có thư viện được scanner gán CVE; vendor xác nhận bản build đã backport patch hoặc function vulnerable không nằm trong binary theo evidence đủ mạnh. Một statement `not_affected` hoặc `fixed` có thể giải thích finding, **nhưng phải đúng CVE, artifact D, package và platform**.

### 19.2. VEX không thay risk acceptance

| Trạng thái | Ý nghĩa |
|---|---|
| `not_affected` | Artifact được chứng minh không bị ảnh hưởng theo điều kiện nêu rõ |
| `fixed` | Artifact đã chứa bản sửa được xác minh |
| `affected` | Lỗ hổng ảnh hưởng artifact |
| `under_investigation` | Chưa đủ bằng chứng |
| **Mitigated** | Attack path/risk được giảm, code có thể vẫn vulnerable |
| **Risk accepted** | Owner phê duyệt rủi ro còn lại có hạn; không làm code hết vulnerable |

Một signed VEX `not_affected` từ untrusted developer không tự đủ để bypass policy; cần đúng **authority và justification**, có thể yêu cầu reviewer độc lập.

### 19.3. Không tạo ngoại lệ wildcard

Một exception cho CVE X ở image D/amd64 vì upstream fix chưa tương thích **không** tự áp cho D/arm64 hoặc D2. Bind theo subject, environment, owner, expiry và ràng buộc mitigation.

## 20. Bằng chứng scan có cần ký lại sau khi database cập nhật?

Không nhất thiết phải ký **lại đúng báo cáo cũ**; điều cần là **đánh giá mới** theo dữ liệu cập nhật và ký một assertion mới cho D nếu policy yêu cầu.

### 20.1. Ba loại thời hạn

1. **Artifact validity:** D không đổi bytes.
2. **Signature validity/trust:** chữ ký/key/identity còn thỏa policy.
3. **Evidence freshness:** SBOM/scan/KEV/VEX có còn phù hợp thời điểm hiện tại không?

Một image có signature vẫn có thể bị block khi scan quá hạn, signer bị thu hồi hoặc CVE mới xuất hiện.

### 20.2. Ví dụ timeline

```text
T0: build D + sign image
T1: create SBOM for D; vulnerability scan S1 for D
T2: release D with verified S1
T3: new advisory added to vulnerability database
T4: rescan D -> S2; S2 reports new Critical affected CVE
T5: policy re-evaluates D; create fix/mitigation plan
```

Trong ví dụ, chữ ký image D có thể còn valid cryptographically nhưng D không còn đáp ứng vulnerability policy. Đó không phải mâu thuẫn; hai chứng cứ trả lời câu hỏi khác nhau.

### 20.3. Expiry của exception

Một exception `approved` chỉ có hiệu lực trong thời hạn và subject/workload scope. Khi hết hạn, new releases có thể bị chặn và running workloads cần runtime reconciliation; admission không tự xóa Pod đang chạy theo thay đổi evidence.

## 21. Evidence provenance: người tạo scan có đúng công cụ không?

Một kịch bản gian lận: attacker kiểm soát CI job thường và có thể upload file `scan.json`. File có metadata:

```json
{
  "imageDigest": "sha256:<D>",
  "scanner": "trusted-scanner",
  "result": "PASS",
  "criticalFindings": 0
}
```

Nếu policy chỉ đọc JSON theo tên file, attacker không cần xâm nhập scanner thật. Cần ràng buộc **kết quả quét với danh tính scanner producer** và cách job nhận D.

### 21.1. Trusted scanner service

- Job/workflow chỉ chạy trong trust boundary được phê duyệt.
- Đọc digest D trực tiếp từ registry/approved content store, không tin alias tag.
- Tool/container image scanner được pin và có provenance riêng.
- Database cập nhật và integrity được bảo vệ.
- Không để untrusted PR thay config bỏ qua CVEs hoặc giới hạn ecosystem coverage.
- Attestation được tạo bởi scanner identity có quyền riêng; protected job không dùng developer key.
- Log scan provenance, tool/db revision, errors và completeness.

### 21.2. Chống “scanner chạy thành công nhưng dữ liệu thiếu”

Một scanner có thể mất mạng, không tải được vulnerability database hoặc không quét một platform mà vẫn có output. Gate cần kiểm scan completeness và execution status, không chỉ `criticalCount=0`.

### 21.3. Evidence review trên phiên bản policy

Policy nên ghi ruleset version, mức độ severity threshold, exception details và điều kiện chạy. Cùng scan report có thể `PASS` ở dev nhưng `FAIL` ở prod; approval phải gắn environment và policy, không tự ghi một nhãn global.

## 22. Release policy: từ các bằng chứng thành một quyết định có điều kiện

Một release gate không chỉ hỏi “có file SBOM không” hay “đã ký image chưa”. Nó phải xác minh những ràng buộc liên kết và chính sách đối với image D.

### 22.1. Mẫu yêu cầu cho production

| Kiểm soát | Điều kiện PASS | Ví dụ FAIL |
|---|---|---|
| Image subject | Digest D tồn tại, nằm trong approved repo | Chỉ có tag mutable |
| Signature | Valid signature trên D, signer đúng protected release identity | Valid signature bằng key của PR |
| Provenance | Subject D, builder/source/branch được phép | Build từ fork/branch không được bảo vệ |
| SBOM | Valid signed attestation, subject D, đúng platform/coverage | SBOM của digest C |
| Vulnerability scan | Trusted scanner identity, tool/database/config đủ điều kiện | Scan từ 90 ngày trước hoặc thiếu DB |
| Risk evaluation | Findings đáp ứng policy hoặc exception hợp lệ | KEV affected và chưa xử lý |
| VEX | Tuyên bố đúng product/CVE/subject, issuer đủ quyền | VEX không có justification |
| Release approval | Authorization độc lập và timeboxed theo môi trường | Developer tự approve mọi build |
| Deployment | Pod tham chiếu D/approved child, registry được duyệt | Pod dùng `:latest` sau khi tag đổi |
| Audit | Lưu subject, signers, policy version, decision/reason | Chỉ ghi boolean “pass” |

### 22.2. Pseudocode policy rõ điều kiện

```yaml
# MẪU TƯ DUY, KHÔNG PHẢI YAML CHẠY TRỰC TIẾP CHO OPA/KYVERNO.
trusted_image_evidence_policy:
  environment: production
  image:
    require_registry_allowlist: true
    require_immutable_digest: true
    verify_index_and_required_platforms: true
  signatures:
    require_image_signature: true
    require_allowed_release_signer: true
    check_trust_root_and_identity: true
  provenance:
    require_protected_source_and_builder: true
    subject_must_match_image_digest: true
  sbom:
    required: true
    subject_must_match_image_digest: true
    require_trusted_producer: true
    require_schema_validation: true
    require_os_and_application_coverage: true
    require_platform_coverage: true
  scanning:
    required: true
    subject_must_match_image_digest: true
    require_trusted_scanner: true
    require_database_freshness: true
    require_completed_scan: true
    policy_ruleset: prod-vuln-policy
  exception:
    independent_approval: true
    exact_subject_environment_scope: true
    reject_expired_or_revoked: true
  release:
    deny_on_missing_or_unverifiable_evidence: true
    record_policy_version_and_decision: true
  runtime:
    check_actual_image_ids: true
    reassess_when_new_vulnerabilities_or_trust_events: true
```

Phải hiện thực hóa chính sách này bằng schema/rules mà công cụ thực sự hỗ trợ, có unit tests và bảo đảm identity của policy engine. File YAML minh họa **không** tự enforcement.

### 22.3. Không đặt tất cả quyền trên một key

Nếu developer có quyền sửa cả SBOM, attestation, approval file và trust policy, attacker chiếm developer account có thể đồng thời tạo artifact độc hại và tự chứng minh “PASS”. Cần separation of duties trong protected workflows/approvers/trust roots.

## 23. Sơ đồ quyết định: kiểm chữ ký, bằng chứng và policy theo đúng thứ tự

```mermaid
flowchart TD
    D["Requested image digest D"]
    REG{"Registry/repo approved?"}
    SIG{"Image signature valid AND allowed signer?"}
    PROV{"Trusted provenance subject D?"}
    SBOM{"Signed SBOM subject/coverage OK?"}
    SCAN{"Trusted scan subject D and fresh?"}
    RISK{"Policy findings/exception valid?"}
    DEP{"Deployment/runtime identity matches D or child?"}
    OK["ALLOW / record decision"]
    NO["DENY / investigate"]
    D --> REG
    REG -->|"No"| NO
    REG -->|"Yes"| SIG
    SIG -->|"No / missing"| NO
    SIG -->|"Yes"| PROV
    PROV -->|"No / missing"| NO
    PROV -->|"Yes"| SBOM
    SBOM -->|"No / incomplete"| NO
    SBOM -->|"Yes"| SCAN
    SCAN -->|"No / stale / failed"| NO
    SCAN -->|"Yes"| RISK
    RISK -->|"No"| NO
    RISK -->|"Yes"| DEP
    DEP -->|"No / unknown"| NO
    DEP -->|"Yes"| OK
```

**Lưu ý:** Từng bước trong sơ đồ là kiểm soát logic, không nhất thiết tương ứng một API duy nhất. Có thể kiểm nhiều bằng chứng song song rồi ra quyết định; điều quan trọng là không bỏ qua bước chỉ vì bước trước PASS.

### 23.1. Phân loại lỗi để phản ứng đúng

- **Cryptographic verification fail:** chữ ký sai, trust root không phù hợp, identity ngoài allowlist.
- **Subject mismatch:** bằng chứng hợp lệ nhưng dành cho digest khác.
- **Schema/predicate invalid:** JSON đọc được nhưng không đáp ứng kiểu đã khai.
- **Insufficient coverage:** quét thiếu platform/package ecosystem cần thiết.
- **Stale/expired:** report cũ, exception hết hạn hoặc trust bị thu hồi.
- **Infrastructure unavailable:** registry/referrers, signer verification service hoặc evidence store không thể truy cập.

Không dùng kết quả `ERROR` của network để kết luận `PASS` hoặc `FAIL vulnerability`. Audit giữ nguyên loại lỗi.

## 24. Admission trong Kubernetes và điều gì chưa được giải quyết

Kubernetes admission có thể kiểm policy khi tạo/cập nhật resources. Tuy nhiên:

- Kubernetes cốt lõi **không mặc định** verify mọi OCI signatures, SBOM attestations hoặc scan reports.
- Một validating/mutating webhook hoặc policy engine phải được cấu hình đủ quyền/trust sources.
- Admission có thể đánh giá image reference ở **thời điểm nhận request**, còn kubelet pull image sau đó.
- Existing Pods không được tự động reevaluate chỉ vì registry có scan report mới.
- Có thể có workload đi qua nhiều resource controllers; cần xác định điểm enforce đối với Pod templates, initContainers, sidecars và ephemeral containers.
- Nodes có thể pull index/child images và dùng cache; phải xác định runtime identity của image thực.

### 24.1. Chính sách tại thời điểm tạo Pod

Các điều kiện hữu ích:

1. Chỉ nhận registry/repository allowlist.
2. Resolve/pin image digest hoặc yêu cầu PodSpec đã là digest được bảo vệ.
3. Kiểm release signer và subject D.
4. Kiểm provenance protected builder/source.
5. Kiểm signed SBOM/scan subject, freshness và coverage D/platform.
6. Xác minh exception chưa hết hạn và đúng workload/environment.
7. Ghi audit decision, policy version và digest.
8. Kiểm Pod Security controls và least privilege độc lập với image trust.

### 24.2. Admission là điểm quyết định, không phải scanner

Nếu thiếu evidence ở admission, webhook không nên tự đọc một file SBOM tùy ý từ repo Git rồi coi nó trusted. Phải có trust channel, signature/hash verification và subject binding như trong release gate.

### 24.3. Runtime reconciliation

Một job/controller giám sát cần so **Pod running imageIDs** với approved digests, scanner freshness và trust events:

- Có Pod dùng digest cũ đã bị thu hồi?
- New CVE affected xuất hiện sau release?
- Signing identity bị lộ và toàn bộ artifacts cần review?
- Exception hết hạn hoặc VEX justification không còn đúng?
- Registry replication làm mất attestation references?
- Node/region nào chưa deploy fixed digest?

Admission không tự terminate một Pod đang chạy khi dữ liệu CVE thay đổi. Quyết định patch/restart/cô lập cần playbook và người chịu trách nhiệm, tránh xóa toàn bộ production Pods theo một lỗi tạm thời của database.

## 25. TOCTOU: scan một digest, ký hoặc kéo digest khác

```mermaid
sequenceDiagram
    participant CI as CI
    participant Reg as Registry
    participant Scan as Scanner
    participant Sign as Signer
    participant K8s as Kubernetes
    CI->>Reg: Push tag candidate => D1
    Scan->>Reg: Resolve candidate => D1
    Scan-->>CI: Report subject D1
    CI->>Reg: Push tag candidate => D2
    Sign->>Reg: Resolve candidate => D2
    Sign-->>CI: Signature subject D2
    K8s->>Reg: Pull candidate => D2
    Note over CI,K8s: Scan D1 != Sign D2; pipeline tag-only có lỗi trust binding
```

### 25.1. Biện pháp chống TOCTOU

- Build/push trả về digest hoặc truy xuất digest rồi **đóng băng** nó.
- Mọi job nhận immutable D làm input; không resolve lại tag để quyết định subject.
- Nếu có rebuild, tạo D mới và làm lại các bước cần thiết.
- Attest/sign đúng D, không giả “tag chắc chưa đổi”.
- Promotion nhận D đã đủ evidence; publisher không tự thay subject.
- Deploy theo D và kiểm runtime imageID/platform.
- Bật protected tags/immutable release repositories nếu hỗ trợ, nhưng **digest binding vẫn là lớp cơ bản**.

### 25.2. Một source commit có thể sinh nhiều digests

Build không pin base/dependencies, timestamp, compiler flags hoặc platform có thể tạo digests khác nhau dù commit không đổi. Không lấy Git SHA một mình thay image digest làm khóa evidence. Provenance giúp giải thích **D được tạo như thế nào**.

## 26. Mirrors, copy và OCI referrers: giữ mối liên kết khi phân phối

Image và bằng chứng có thể đi qua nhiều registries hoặc regions:

```text
build registry -> staging registry -> production registry -> DR mirror
      D_build         D_stage            D_prod            D_dr
```

### 26.1. Trường hợp digests giữ nguyên

Nếu OCI manifest/index bytes được copy nguyên vẹn, digest có thể giữ nguyên. Vẫn phải kiểm:

- Referrers/signature/attestation artifacts có được copy không?
- Hệ thống đích có discover được chúng theo subject?
- AuthZ/trust policies có cho phép đọc đúng evidence?
- Scanner freshness và signer identity có còn đáp ứng policy?
- Storage/GC có xóa artifact evidence không?

### 26.2. Trường hợp digests thay đổi

Một copy tool có thể thay đổi media type, manifest serialization hoặc chuyển đổi format. Khi đó digest có thể đổi, nên bằng chứng subject D nguồn **không mặc nhiên áp cho D đích**. Cần verify source↔destination mapping, re-attest/re-sign khi yêu cầu, và có provenance của phép chuyển đổi.

### 26.3. Referrer loss

Khi production registry thiếu SBOM attestation nhưng image vẫn pull được, policy nên đánh dấu `MISSING_EVIDENCE`, không cho rằng SBOM đã bị “xóa có chủ ý nên không cần nữa”. Investigate replication/referrer support, fallback tags và lifecycle retention.

### 26.4. Không sao chép giả chữ ký

Ký lại D đích bằng một job có quyền rộng mà không kiểm content/source là lỗi governance. Nếu re-sign, job phải xác minh D nguồn và D đích, provenance và approval mới theo policy.

## 27. Freshness, thời hạn kiểm và tính thay đổi của dữ liệu vulnerability

### 27.1. Phân biệt ba lớp thời gian

| Đồng hồ | Cập nhật khi nào? | Rủi ro nếu bỏ qua |
|---|---|---|
| Image digest | Chỉ thay khi bytes manifest/index đổi | Ghép nhầm artifact |
| Chữ ký/trust state | Khi ký, rotate/revoke key, đổi policy | Tin signer bị compromise |
| Scanner/advisory database | Hàng ngày hoặc theo feed/version của nhà cung cấp | Bỏ CVE mới dù image không đổi |
| Exception expiry | Khi review/renew/revoke | Bypass policy vô hạn |
| Deployment state | Khi rollout/rollback/scale/new nodes | Image cũ còn chạy sau vá |

### 27.2. Chính sách kiểm freshness

Có thể yêu cầu report được tạo không quá một khoảng thời gian đã chọn theo risk class, từ nguồn DB cập nhật đúng SLA và không có failure. Không có số ngày “chuẩn” áp cho mọi môi trường; chính sách phải dựa risk, regulation, threat/KEV và khả năng scanning.

### 27.3. Rescan D không nhất thiết build lại D

Nếu có advisory mới, có thể quét lại image D, tạo signed scan attestation S2 cho D và đánh giá lại. Nếu finding affected và cần patch, khi đó build D2, tạo SBOM/scan/sign/provenance cho D2. Không tạo hình thức “scan cũ thành mới” bằng cách sửa timestamp của S1.

### 27.4. Multiple attestations cùng subject

D có thể có nhiều scan reports từ T1, T2 hoặc scanners khác nhau. Policy cần chọn report đáng tin theo producer, type, timestamp và ruleset. Không chọn báo cáo có ít findings nhất để làm pass; cũng không chấp nhận một report mới từ untrusted issuer chỉ vì mới hơn.

## 28. Fail closed, fail open và khả năng khôi phục

Một production gate thường **không nên** chuyển mặc định sang `ALLOW` khi thiếu signature/SBOM/scan hoặc verification error. Tuy nhiên, thiết kế availability cần đủ tốt để không gây sự cố dây chuyền.

### 28.1. Các chế độ xử lý

- **Block new release:** khi evidence không hợp lệ, thiếu hoặc expired.
- **Quarantine pending review:** khi issuer/tool/database chưa rõ.
- **Emergency override có kiểm soát:** phê duyệt độc lập, scope digest/workload cụ thể, timeboxed, audit và monitoring.
- **Existing workload response:** risk-based reconciliation, không tự xóa mọi Pod khi evidence store outage.
- **Cache verified decisions:** chỉ nếu có TTL, subject/policy version và invalidation rules phù hợp.

### 28.2. Tránh “file tồn tại tức bypass”

```text
BAD:
if exists("sbom.json") and exists("scan.json"):
    allow_release()

BETTER (conceptual):
if verify_subject(D)
   and verify_trusted_image_signature(D)
   and verify_trusted_sbom_attestation(D)
   and verify_trusted_scan_attestation(D)
   and evaluate_current_risk_policy(D)
   and verify_approvals(D):
    allow_release()
```

Đây là pseudocode ý tưởng, không chạy trực tiếp. Cần xử lý timeout/error/missing/partial một cách có chủ đích.

### 28.3. Khả năng phục hồi của hệ evidence

- Nhiều availability zones/replicas theo policy.
- Signed cached attestations, subject digest và verified decisions có TTL.
- Đường phát hành DR registry đã được kiểm.
- Thử mất token service/OCI referrers/evidence store.
- Giữ known-good release digests và rollback plan.
- Bảo toàn audit log và quyền đọc theo least privilege.

## 29. Kết hợp least privilege, secret hygiene và bảo vệ scanner/signer

Attestation security không tách khỏi bảo mật CI/CD.

### 29.1. Signer keys

Nếu dùng key-based signing, private key không nên nằm trong Dockerfile, Git, runner disk dùng chung hoặc CI logs. Dùng KMS/HSM hoặc secret manager/credential service theo kiến trúc, giới hạn key usage, protected workflows và rotation.

### 29.2. Scanner quyền đọc nhưng không phải publisher

Scanner cần quyền pull artifact và có thể upload **scan attestation**, nhưng không nên có quyền push production image/tag trừ khi kiến trúc yêu cầu và đã kiểm. Nếu scanner account bị chiếm, attacker có thể tạo false attestations; identity scoping và independent approvals giúp hạn tác động.

### 29.3. Untrusted pull requests

Không cấp release signing credentials, production registry push hoặc attestation publisher identity cho PR từ fork/untrusted code. Một build script có thể chạy commands từ dependency không tin cậy, làm lộ môi trường CI nếu secret được cấp trước khi trust boundary được bảo vệ.

### 29.4. Registry ACL và referrer rights

Quyền upload referrer artifacts có thể khác quyền ghi tag/repo tùy registry implementation. Tổ chức phải kiểm liệu một actor có pull-only token có thể **publish attestation vào nơi policy đọc** không; nếu có thì phải dựa trên chữ ký/issuer policy chứ không tin vị trí lưu trữ.

### 29.5. Đừng log payload nhạy cảm không cần thiết

SBOM có thể tiết lộ tên package nội bộ; scan report có thể lộ path và CVE inventory; OIDC token/signing materials và presigned URLs có thể là secrets. Audit nên lưu hashes/IDs, không in tokens/private keys.

## 30. Thu hồi signer, thay trust root và xử lý evidence đã ký

Một chữ ký đúng digest có thể không còn được tin nếu signer/key bị compromise.

### 30.1. Các câu hỏi khi signer bị lộ

- Key/identity nào bị ảnh hưởng?
- Những image digests nào được ký bởi identity đó?
- Signed attestations của SBOM/scan/provenance có dùng chung key không?
- Attacker có thể push artifact/tag hoặc sửa trust policy không?
- Có evidence transparency log/audit từ lúc trước compromise?
- Những workloads đang chạy artifact chịu ảnh hưởng ở đâu?

### 30.2. Planned key rotation

Có thể thực hiện trust transition: đưa trust root/key mới vào verifiers, dùng signer mới, kiểm verify, rồi retire key cũ theo deadline. Nhưng **không cho phép mọi key cũ tồn tại vô hạn**, và không tự coi chữ ký ký trước đó là độc hại nếu không có evidence; áp policy về thời gian và trust.

### 30.3. Incident compromise

Nếu private signer key bị lộ, không tiếp tục tin các attestations ký bằng key đó chỉ vì signature math pass. Cần threat analysis, revoke/disable key, cập nhật verifier trust, khoanh vùng artifacts và re-attest/re-sign từ trusted process khi thích hợp.

### 30.4. Attestation producer khác signer của image

Nếu scanner identity bị chiếm nhưng release signer vẫn an toàn, có thể cần **quét lại và ký lại scan assertions** mà không nhất thiết rebuild mọi image. Nếu image publisher bị lộ hoặc bytes không còn đáng tin, có thể phải rebuild và rotate keys. Không dùng một phương án cho mọi loại incident.

## 31. Audit evidence: lưu gì để có thể chứng minh chuỗi tin cậy?

| Record | Trường quan trọng | Điều không được lưu |
|---|---|---|
| Build | Source commit, workflow, builder identity, run ID | Raw CI secrets |
| Image | Repo, index/child digest, media type, platform | Password nhúng trong layers |
| SBOM | Subject digest, format/tool/version, hash, signer, creation time | Token private registry |
| Scan | Subject, scanner identity, DB revision/time, findings, ruleset, status | Unredacted credentials |
| Provenance | Builder/source/materials, subject, issuer, signature | Sensitive env dumps |
| Image signature | Subject, signer identity, certificate/key refs, verification result | Private signing key |
| Approval | Approver, policy version, conditions, time, expiry | Unnecessary PII/secrets |
| Release | Old/new digest, destination registry, promotion mapping | Storage presigned URLs |
| Deployment | Namespace, workload, Pod UID, runtime imageID, platform | Mounted secret values |
| Incident | Timeline, affected digests/keys, revocation and containment | Unrestricted forensic raw data |

### 31.1. Chuỗi audit cần đối chiếu được

```text
Commit S
  -> trusted build R
  -> image D
  -> SBOM hash B / attestation issuer I_sbom
  -> scan result V / issuer I_scan / database T
  -> image signature issuer I_release
  -> promotion P / target digest D_target
  -> Pod U / imageID D_runtime
```

Nếu D_target khác D do chuyển đổi manifest, cần link được phép biến đổi. Nếu Pod runtime imageID chỉ biểu diễn config hash, phải dùng registry metadata/CRI để map đúng, không dùng so chuỗi vô căn cứ.

### 31.2. Không làm audit records có quyền sửa lén

Publisher không nên có khả năng tự sửa scan results/approval hoặc xóa lịch sử. Thiết kế immutable/append-only logs, ACL, retention và independent audit review theo nhu cầu.

## 32. Troubleshooting: vì sao image ký hợp lệ nhưng policy vẫn chặn?

| Triệu chứng | Giả thuyết | Kiểm tra |
|---|---|---|
| Image signature valid, SBOM missing | Referrer chưa publish/replication mất | Registry referrer discovery, subject, artifact presence |
| SBOM signed nhưng subject mismatch | Scan tag khác digest release | So immutable digest trong statement |
| SBOM có nhưng parse fail | Sai predicateType/schema, payload placeholder | Validate schema/format/version |
| Scan “0 CVE” nhưng gate fail | DB quá hạn, scan partial, coverage thiếu | Tool/db status và policy requirements |
| Keyless cert hợp lệ nhưng signer không được phép | OIDC issuer/subject/branch sai | Identity allowlist/workflow policy |
| Index signed, ARM64 fail | Chưa có SBOM/scan child ARM64 | Index→child mapping, platform coverage |
| Manifest digest đổi khi mirror | Convert media type/serialization | Verify source/target digests, reattest |
| Referrer artifacts bị mất | Registry không hỗ trợ hoặc GC/retention | Compatibility/fallback tags and retention |
| Scan report mới nhưng policy chọn bản cũ | Evidence selection sai | Producer/version/freshness precedence |
| VEX not_affected bị từ chối | Issuer/justification/subject không phù hợp | VEX trust + applicability |
| Exception đã hết hạn | Gate không cho bypass | Owner, expiry, new approval hoặc fix |
| Signature verify fail sau key rotate | Trust root chưa được rollout | Key set/cert trust and timestamps |
| Kubelet pull D nhưng imageID nhìn khác | Index/child/config digest khác | Normalize platform/runtime identity |
| Build success nhưng admission fail | Protected signer chưa attest/approve | Workflow completion, referrers, ruleset |
| Registry 5xx khi tải attestation | Outage storage/auth/network | Evidence store health, no blanket bypass |
| Running Pods vẫn có vulnerable D | Gate chỉ kiểm new workloads | Runtime reconciliation and rollout |

### 32.1. Phân loại lỗi theo tầng

1. **Reference:** tên registry/repo/tag/digest có đúng?
2. **Distribution:** manifest/referrers/blobs có thể được tìm/tải với ACL đúng?
3. **Cryptography:** signatures/envelopes/trust roots có hợp lệ?
4. **Identity:** signer/producer có quyền theo policy?
5. **Subject:** SBOM/scan/provenance cùng nói về D?
6. **Semantics:** predicate schema, completeness, ruleset, DB freshness đúng?
7. **Deployment:** Pod/node đang chạy D/approved child?
8. **Lifecycle:** trust key, exception, CVE database mới có thay decision?

Không “giải lỗi” bằng cách tắt toàn bộ verification hoặc thay secret read-only bằng registry admin.

## 33. Case study 1 — SBOM của D1 nhưng image ký là D2

**Bối cảnh:** Job scan dùng tag `api:stable` lúc T1 và sinh SBOM+report cho D1. Job ký chạy sau khi tag được chuyển sang D2.

### Phân tích

- SBOM producer có thể hoàn toàn đáng tin.
- Scan report có thể đầy đủ với D1.
- Chữ ký image D2 có thể hợp lệ.
- Ghép ba dữ liệu theo tag làm sai **subject equality**.

### Hành động

1. Ghi exact digest D1/D2 của từng phase.
2. Chặn promotion D2 nếu thiếu signed SBOM/scan của D2.
3. Recreate evidence cho D2 hoặc chuyển lại release D1 sau policy đúng.
4. Chuyển pipeline sang input digest immutable và có lock/manifest metadata.
5. Verify Kubernetes runtime digest sau rollout.

**Điểm học:** Valid component proofs không đảm bảo **liên kết proofs** hợp lệ.

## 34. Case study 2 — Attestation được ký bởi job không tin cậy

**Bối cảnh:** Một untrusted PR có quyền upload signed attestation tự khai `scan=PASS` nhưng không được phép gọi scanner protected.

### Phân tích

Chữ ký attestation có thể pass với public key của PR signer, nhưng issuer đó không được policy cho quyền đưa ra security assessment production.

### Khắc phục

- Tách scanner attestation producer và protected signing role.
- Kiểm OIDC subject/branch/workflow/issuer.
- Source pull của scanner từ exact registry digest, không tin file do PR job tạo.
- Kiểm schema/coverage/database freshness.
- Đặt policy yêu cầu **approved scanner identity** và independent release approval.

**Điểm học:** Cryptographic validity không bằng organizational authority.

## 35. Case study 3 — Image index ký đúng nhưng scan thiếu ARM64

**Bối cảnh:** Image đa nền tảng có index I, child A (amd64) và B (arm64). Pipeline chỉ quét A rồi gắn một SBOM vào I.

### Đánh giá

- Có thể ký I một cách hợp lệ.
- Có SBOM cho A.
- Không thể kết luận B có cùng dependencies/CVE status.
- Pod trên arm64 node sẽ dùng B, có thể có package vulnerable.

### Khắc phục

1. Enumerate index children và platforms.
2. Sinh inventory/scan cho B, hoặc một aggregate report chứng minh bao phủ B.
3. Gắn evidence subject per-platform và verified relation to I.
4. Cập nhật policy để yêu cầu all supported platforms.
5. Kiểm imageIDs thực trên clusters đa kiến trúc.

## 36. Case study 4 — Scan pass đã lỗi thời do advisory mới

**Bối cảnh:** D và image signature không đổi. Một CVE mới được công bố sau lần scan, ảnh hưởng lib nằm trong D.

### Phản ứng

- Re-run scanner hoặc evaluate SBOM D với database mới theo policy.
- Ghi scan mới S2, đúng subject D, scanner identity và timestamp.
- Nếu finding affected và ưu tiên cao, áp mitigation/patch; build D2.
- Không chỉ cập nhật timestamp trên S1.
- Runtime reconciliation tìm Pod còn dùng D.
- Chữ ký D vẫn có thể cryptographically valid trong khi release policy quyết định không còn được tiếp tục dùng D.

## 37. Case study 5 — Mirror có image nhưng làm mất referrers

**Bối cảnh:** Production registry mirror giữ manifest D nhưng không chuyển SBOM/scan attestations hoặc referrers discovery theo tooling mong đợi.

### Triệu chứng

Nodes pull image thành công; admission kiểm SBOM từ registry đích lại báo `MISSING_EVIDENCE`.

### Hành động

- Kiểm registry version/referrers API, fallback tag compatibility.
- Kiểm replication policy có bao gồm OCI artifacts/evidence hay không.
- Xác minh identity và subject cho copied attestations, không trust chỉ vì chúng ở registry đích.
- Nếu manifest bị biến đổi và digest khác, thực hiện provenance/re-attestation cho destination subject.
- Test negative cases: copied image nhưng thiếu referrers phải fail gate theo policy.
- Không bật bypass vĩnh viễn để che một thiếu sót replication.

## 38. Case study 6 — Signing identity bị lộ nhưng scan producer còn tin cậy

**Bối cảnh:** Release signing key bị nghi compromise, scanner key/workflow độc lập không bị ảnh hưởng.

### Quyết định cần tách

- Chặn/truy vết khả năng attacker ký image release.
- Rà soát digests đã ký bởi signer bị ảnh hưởng.
- Kiểm provenance và source, đối chiếu scan/SBOM issuer độc lập.
- Re-sign các artifacts đã xác minh bằng identity mới **nếu bytes được chứng minh đáng tin**.
- Rebuild artifacts có nghi vấn source/builder compromise.
- Rollout verifier trust updates và runtime inventory, audit.
- Không mặc định “cứ có SBOM pass là có thể bỏ qua signer compromise”.

### Tổng kết tình huống

Một incident có thể ảnh hưởng **một nhánh trong evidence graph** mà không tự phá mọi nhánh khác. Phương án ứng phó cần phân biệt loại bằng chứng và phạm vi khóa/identity bị lộ.

## 39. Lab A — Ghép đúng SBOM, scan và chữ ký theo digest

> **Loại lab:** Phân tích offline với dữ liệu giả; không cần registry hoặc khóa ký thật.

### 39.1. Dữ liệu cho trước

```text
Repository: registry.example.invalid/team/orders

09:00 tag release-candidate -> index D1
09:03 SBOM generated: subject D1, producer trusted-sbom-v2
09:04 Scanner report: subject D1, producer trusted-scanner-v4
09:06 tag release-candidate -> index D2
09:07 Image signature: subject D2, signer protected-release
09:08 Deployment: orders@sha256:<D2>
```

### 39.2. Yêu cầu

1. Xác định artifact đang được ký và đang chạy.
2. Liệt kê bằng chứng thực sự mô tả D2.
3. Chọn status `PASS`, `FAIL` hay `MISSING/UNKNOWN` cho policy yêu cầu signed SBOM + signed scan cho D2.
4. Chỉ ra điểm TOCTOU.
5. Sửa thứ tự pipeline và xác định khóa tham chiếu.
6. Nếu D1 và D2 được build từ cùng commit, có được reuse SBOM/scan D1 không?
7. Nêu cách audit D1/D2 để điều tra nguyên nhân tag thay đổi.

### 39.3. Đáp án

- D2 đã được ký và deploy; SBOM/scan chỉ nói về D1.
- Không thể cho D2 PASS; evidence về D2 **thiếu hoặc không khớp**, cần tái tạo/verify.
- TOCTOU tại lần resolve `release-candidate` giữa scan và sign.
- Truyền D nhận từ build output làm immutable input; tag chỉ dùng display.
- Cùng commit không đồng nghĩa cùng manifest bytes/dependencies.
- Log tag update actor, old/new digests, CI run IDs, approvals.

**Điều kiện đạt:** Người học không dùng “tất cả job success” làm căn cứ chấp nhận.

## 40. Lab B — Đọc in-toto Statement và xác định bằng chứng hợp lệ

### 40.1. Tình huống

Một file JSON được gửi tới release gate:

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.invalid/team/orders",
      "digest": {"sha256": "<D1>"}
    }
  ],
  "predicateType": "https://spdx.dev/Document",
  "predicate": {
    "note": "THIS_IS_NOT_A_VALID_SPDX_DOCUMENT"
  }
}
```

Đây là dữ liệu demo không đủ điều kiện production.

### 40.2. Yêu cầu

- Giải thích từng trường `_type`, `subject`, `predicateType` và `predicate`.
- Chỉ rõ image digest nào được nhắc tới.
- Nếu deployment đang dùng D2, status là gì?
- JSON parse được có đồng nghĩa SPDX schema valid không?
- Một Statement không có DSSE signature có thể được coi signed attestation không?
- Nếu có signature nhưng signer là untrusted PR, có PASS không?
- Nếu dùng SBOM URL bên ngoài, cần kiểm integrity file bằng cách nào?

### 40.3. Đáp án

- Subject D1 khác D2 → mismatch.
- Predicate chỉ có `note` không phải SPDX document hợp lệ → schema fail.
- Statement trần chưa chứng minh được authenticity.
- Signature hợp lệ từ issuer không được ủy quyền vẫn không đủ.
- External reference phải được gắn content hash/verified relation tới D và producer trust.
- Không được đổi metadata subject D1 thành D2 để “sửa” attestation; phải tạo evidence đúng từ artifact D2.

## 41. Lab C — Chữ ký hợp lệ nhưng identity không được phép

**Mô hình trust policy giả:**

```text
Expected image signer:
  issuer: trusted-ci-oidc
  subject: release-workflow/team-orders/main
Expected SBOM producer:
  subject: sbom-workflow/team-orders
Expected scanner producer:
  subject: secscan-service/prod
Expected build provenance:
  source repo: approved/orders
  protected branch: main
```

### 41.1. Các ca thử

| Case | Image signature | SBOM producer | Scan producer | Expected |
|---|---|---|---|---|
| A | Đúng signer | Đúng | Đúng | Tiếp tục đánh giá subject/policy |
| B | Valid signature từ dev-fork | Đúng | Đúng | Deny signer |
| C | Đúng signer | Developer tự khai SBOM | Đúng | Deny SBOM producer |
| D | Đúng signer | Đúng | Untrusted PR scanner | Deny scan producer |
| E | Đúng signer | Đúng | Đúng nhưng subject D_old | Deny subject mismatch |
| F | Đúng signer | Đúng | Đúng nhưng database stale | Deny/hold theo policy |
| G | Đúng signer | Đúng | Đúng nhưng missing arm64 | Deny/hold multiarch coverage |

### 41.2. Câu hỏi

- Vì sao không thể thay policy bằng `signature_valid=true`?
- Trust root nào phải được bảo vệ?
- Signing key rotation làm thay đổi điều kiện verify ra sao?
- Có nên cho scanner ký image release?
- Có thể cho release signer tự cấp VEX `not_affected` không?

### 41.3. Đáp án

Cryptographic validity chỉ xác nhận chữ ký khớp identity/key, không cấp authority. Key/cert trust roots, OIDC issuer/subject, workflows và policy store cần được bảo vệ. Tách vai trò, kiểm source, schema, subject và các thông tin thời gian.

## 42. Lab D — Kiểm coverage multi-platform

### 42.1. Bộ dữ liệu

```text
OCI index: I
  linux/amd64: child A
  linux/arm64: child B
  linux/ppc64le: child C

Image signature: subject I, approved signer
SBOM #1: subject A, OS+application packages
Scan #1: subject A, DB fresh
SBOM #2: subject B, OS packages only
Scan #2: subject B, DB fresh
No SBOM/scan for C
Deployment: linux/amd64 and linux/arm64 nodes
Release policy: all supported platforms must have complete coverage
```

### 42.2. Nhiệm vụ

1. Xác định coverage thiếu ở B và C.
2. Đánh giá A có pass kiểm scan/platform chưa.
3. Nếu C chưa được deploy nhưng còn trong index I, có phải đánh giá không?
4. Có thể chỉ ký index I để thay cho mọi SBOM không?
5. Làm sao kiểm child B thuộc I?
6. Nếu runtime imageID báo B, cần chuẩn hóa mapping ra sao?

### 42.3. Đáp án

- A có evidence theo phạm vi đề bài, nhưng vẫn cần signer/schema/policy checks đầy đủ.
- B thiếu app package coverage.
- C thiếu cả hai; nếu policy yêu cầu **all supported platforms trong release**, phải xử lý C hoặc loại nó khỏi release index/định nghĩa policy coverage minh bạch.
- Image signature I không thay coverage per child.
- Đọc OCI index descriptors để liên kết I→B và so digest.
- Runtime tool có thể báo child manifest/config digest; cần mapping được chứng minh, không so chỉ text.

## 43. Lab E — Đánh giá scan freshness và thay đổi CVE database

### 43.1. Dữ liệu giả

```text
Image D built at T0, image signed at T1.
SBOM D generated at T1.
Scan S1 D:
  scanner: trusted-scanner
  database_version: db-001
  time: T1
  result: PASS

At T2 = T1 + 21 days:
  advisory database db-002 announces CVE-X
  CVE-X affects library in SBOM D.
Production policy:
  scan freshness <= 7 days
```

### 43.2. Yêu cầu

- Chữ ký image D có bị thay đổi vì database CVE mới không?
- S1 có còn đáp ứng policy ở T2 không?
- Cần rebuild D ngay để có scan report S2 hay có thể rescan D?
- Nếu S2 phát hiện affected CVE không thể vá ngay, cần gì?
- Nếu VEX nói `not_affected` nhưng không có issuer đáng tin, có vượt gate được không?
- Có nên xóa S1 khỏi audit history?

### 43.3. Đáp án

Image bytes/digest và signature không tự đổi. S1 stale theo chính sách. Có thể quét **lại D** với database mới và tạo signed scan attestation S2; nếu finding affected cần remediation/mitigation/exception theo policy, xây D2 khi patch. VEX phải có subject/issuer/justification. Giữ lịch sử S1 và S2 để chứng minh quá trình tái đánh giá.

## 44. Lab F — Xây policy test matrix cho release gate

### 44.1. Điều kiện policy giả

- Image digest D được approve.
- Signer `release-workflow` phải hợp lệ.
- SBOM được ký bởi `sbom-workflow`, schema đúng.
- Scan được ký bởi `security-scanner`, complete và fresh.
- Các platforms được yêu cầu đều có coverage.
- Vulnerability policy không bị vi phạm; exception phải được phê duyệt độc lập, đúng scope và chưa expiry.
- Provenance gắn source protected branch.
- Subject của mọi evidence phải khớp D hoặc child mapping minh bạch.

### 44.2. Mười trường hợp kiểm thử

| Case | Điều kiện gây lỗi | Expected policy action |
|---|---|---|
| 1 | All checks valid | ALLOW |
| 2 | Signature wrong identity | DENY |
| 3 | SBOM subject D_old | DENY |
| 4 | SBOM schema invalid | DENY |
| 5 | Scan DB stale | DENY/HOLD |
| 6 | Scanner execution failed, no findings returned | DENY/HOLD |
| 7 | Scan good but exploit evidence changes policy | Re-evaluate/deny theo hiện trạng |
| 8 | VEX from untrusted issuer | Reject VEX; treat finding unresolved |
| 9 | Exception approved but expired | DENY |
| 10 | Registry referrers API outage | ERROR/HOLD, no blanket allow |

### 44.3. Đáp án

Một test suite tốt còn kiểm:

- D đúng nhưng platform không được scan.
- Tag đổi trong lúc verify.
- Một report mới từ untrusted producer che report cũ.
- Trust root key bị revoke.
- Attestation thiếu predicateType.
- Role không được phép push production nhưng có thể upload referrer.
- Runtime đang chạy old digest sau policy thay đổi.

Phải có log `policy_version`, `subject_digest`, `decision_reason` thay vì chỉ ghi `approved=true`.

## 45. Lab G — Kiểm tra Kubernetes workload và image identity (read-only)

> **Điều kiện:** Chỉ chạy trên namespace/cluster mà người học có quyền đọc. Không hiển thị Kubernetes secrets, OIDC tokens hoặc registry passwords.

### 45.1. Quan sát PodSpec

```bash
kubectl -n training get deployments -o wide

kubectl -n training get pods -l app=orders -o wide

kubectl -n training get pods -l app=orders \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.containers[*].image}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

Các lệnh giả sử cluster và label đã được chuẩn bị; không chạy nguyên xi trên production nếu chưa có quyền. Không hiển thị secret values.

### 45.2. Bài làm

1. Liệt kê image references trong PodSpec.
2. Tách tag và digest pinning.
3. Ghi imageIDs thực, node/architecture.
4. Liệt kê initContainers, sidecars và ephemeral containers nếu có; ví dụ lệnh trên **chưa** bao phủ tất cả.
5. So với approved release digest/index child mapping.
6. Chỉ ra evidence/attestation của mỗi image liên quan.
7. Kiểm policy/admission logs có lưu correct subject và signer không.
8. Nếu imageID khác top-level index digest, giải thích phương pháp đối chiếu.

### 45.3. Đáp án

Một PodSpec dùng `repo@sha256:<I>` và runtime imageID child B không nhất thiết drift, vì I có thể là index trỏ B. Để kết luận cần inspect index descriptors, platform và CRI representation. Không coi lệnh `kubectl get pods` là bằng chứng scan/signature nếu không có policy verification logs.

## 46. Lab H — Mirror/replication làm mất attestations

**Bối cảnh giả:** Registry A có image digest D, signed SBOM/scan và signature. Registry B mirror image D nhưng không replicate artifacts hỗ trợ verification. Kubernetes production chỉ được pull Registry B.

### 46.1. Nhiệm vụ

- Kiểm image D có pull được từ B không.
- Kiểm registry B có discover SBOM/scan referrers cho D không.
- Xác minh subject/signatures/producer của artifacts được copy.
- Đánh giá nếu có fallback tags cho signature/tooling.
- Nếu digest đổi, lập sơ đồ source D → target D2 và yêu cầu new binding.
- Viết phương án khắc phục mà không tắt verification lâu dài.
- Ghi test negative: missing attestation làm admission từ chối.

### 46.2. Đáp án

Image pull success không đủ. Cần replication của evidence, compatibility với OCI referrers hoặc cơ chế fallback được phê duyệt, và verification ở **nơi admission thực truy cập**. Nếu D2 khác D, policy không được tự reuse proof của D nếu không có phép biến đổi được tin cậy.

## 47. Lab I — Tabletop signer bị compromise trong đợt phát hành

### 47.1. Tình huống

Release signer private key bị nghi lộ từ một protected CI runner. Scanner job có identity độc lập, SBOM issuer độc lập; nhiều image trong production được ký bằng key cũ.

### 47.2. Kịch bản nhóm thảo luận

1. Dừng hoạt động ký release bằng key bị nghi lộ.
2. Inventory những digests có chữ ký từ signer đó.
3. Kiểm tag/repo mutations, provenance và CI run logs.
4. Xác định digests đang chạy ở namespaces/clusters.
5. Khoanh vùng artifact có nguồn không rõ, không tái phát hành chỉ vì đã “scan pass”.
6. Re-evaluate trust root và rollout verifier policy.
7. Nếu bytes của artifact được xác minh tin cậy, có thể re-sign theo protected workflow mới.
8. Nếu source/builder compromise, rebuild digest mới, rescan/SBOM và attest.
9. Thực hiện secret rotation, forensic preservation, notifications và postmortem.
10. Kiểm các chứng cứ audit không bị thay đổi bởi người có quyền ký cũ.

### 47.3. Đáp án

Không phải mọi image phải rebuild một cách máy móc; quyết định phụ thuộc **phạm vi compromise và bằng chứng độc lập**. Nhưng tuyệt đối không xem chữ ký cũ từ key đã bị lộ là bằng chứng đủ để tiếp tục phát hành nếu policy không còn tin key đó.

## 48. Những ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
|---|---|
| “Image đã ký thì SBOM/scan chắc chắn cùng image.” | Có thể lệch digest hoặc platform. |
| “Tag stable là khóa đáng tin.” | Tag có thể mutable; cần digest pinning. |
| “Một SBOM signed nghĩa không còn CVE.” | SBOM liệt kê components, scan dùng DB để tìm findings. |
| “Scan 0 Critical tức image an toàn.” | Cần coverage, DB, status, reachability và policy. |
| “Signature valid là release approved.” | Còn allowed signer identity, source, workflow, policy. |
| “Attestation ở OCI registry tức chính xác.” | Referrer presence không chứng minh issuer/schema đúng. |
| “JSON parse được tức SPDX SBOM hợp lệ.” | Cần validate đúng format/schema. |
| “Producer ghi trusted-scanner trong JSON tức đáng tin.” | Phải xác minh cryptographic identity và authorization. |
| “Cùng Git commit đồng nghĩa cùng digest.” | Base/toolchain/deps/platform có thể thay bytes. |
| “Index I được ký nghĩa mọi child đã scan.” | Cần per-platform evidence hoặc aggregate coverage rõ. |
| “Xóa tag thì scan report cũ không còn liên quan.” | Digests và audit vẫn có thể tồn tại. |
| “VEX not_affected từ bất cứ ai cũng đủ.” | Cần issuer authority, justification và exact subject. |
| “Đã duyệt D hôm qua thì hôm nay luôn hợp lệ.” | CVE DB, KEV, expiry và signer trust thay đổi. |
| “Mirror giữ image thì giữ mọi signatures.” | Có thể mất referrers/fallback tags. |
| “Re-sign D2 bằng key trusted giải quyết SBOM D1.” | Không; phải có evidence cho subject D2. |
| “Admission tự kiểm mọi chữ ký mặc định.” | Phải tích hợp policy engine và trust sources. |
| “Admission pass tức mọi Pod cũ đã an toàn.” | Existing Pods cần runtime reconciliation. |
| “imageID khác index digest tức bị thay image.” | Có thể là child manifest/config hash; cần mapping. |
| “Scanner key có thể là production release key cho tiện.” | Giảm separation of duties và blast-radius control. |
| “Một lỗi tải vulnerability DB là scan PASS.” | Phải phân biệt error/partial/unknown. |
| “Ký scan report bảo đảm report là thật.” | Chỉ xác nhận người ký, còn cần tin producer/process. |
| “Có thể tắt verify khi registry referrers outage.” | Cần có fail policy và DR, không blanket bypass. |
| “Risk accepted và not affected là một.” | Một bên là quyết định chấp nhận rủi ro, một bên là kết luận kỹ thuật. |

## 49. Checklist nghiệm thu liên kết image–SBOM–scan–signature

### Build và nhận diện artifact

- [ ] Build từ protected source, review và builder identity tin cậy.
- [ ] Source commit/CI run/materials gắn với build provenance.
- [ ] Final image digest được ghi ngay khi push, không chỉ lưu tag.
- [ ] OCI index và các child manifests được inventory đủ platforms.
- [ ] Cache và base dependencies được kiểm trust riêng.
- [ ] Không có secrets bị nhúng vào layers/config.

### SBOM và scan

- [ ] SBOM mô tả **final image digest**, có producer, format, thời điểm.
- [ ] Package inventory đủ OS/app/native/static theo policy và ghi coverage gaps.
- [ ] Mỗi required platform có SBOM phù hợp.
- [ ] Scan report có subject D/platform, scanner identity, tool version, DB timestamp.
- [ ] Scanner execution complete, không bỏ qua lỗi/unknown thành zero findings.
- [ ] Findings được đánh giá với vendor advisory, CVSS/EPSS/KEV và workload exposure.
- [ ] VEX/exception có authority, scope, justification, expiry nếu áp dụng.
- [ ] Scan freshness được kiểm theo risk tier.

### Ký và attestation

- [ ] Image signature trên đúng digest D, signer identity đúng release policy.
- [ ] Signed SBOM statement subject trùng D, predicate schema hợp lệ.
- [ ] Signed scan statement subject trùng D, producer được phép.
- [ ] Signed provenance subject D, protected build workflow/source.
- [ ] Trust key/cert/OIDC issuer được quản lý độc lập với builder.
- [ ] Có test negative: sai digest, sai signer, không có signature, stale DB.
- [ ] Attestations được bảo vệ khi lưu trên registry/external evidence store.
- [ ] OCI referrers/attachments được kiểm khi copy/replicate/GC.

### Release và runtime

- [ ] Promotion chỉ đưa digest D đã qua policy vào release channel.
- [ ] Registry/repository, signer, source và platform đúng allowlist.
- [ ] Kubernetes deploy theo immutable digest được phê duyệt.
- [ ] Admission có trust policy, không chỉ kiểm file exists/tag.
- [ ] Actual Pod/CRI imageID được map đúng index/child manifest.
- [ ] Sidecars/init/ephemeral images cũng được xét theo policy.
- [ ] New CVEs, exception expiry và signer revocation kích hoạt reevaluation.
- [ ] Có audit/ticket owner và không ghi secret values.

## 50. Biểu mẫu kiểm chứng dùng trong release review

```text
RELEASE-DECISION-ID:
Service / environment / owner:
Source repository / commit:
Builder identity / workflow / run:
Image registry / repository:
Image index-or-manifest digest D:
Child manifests and platforms:
SBOM reference + document hash:
SBOM producer identity + format/schema:
SBOM attestation subject:
SBOM validation / coverage:
Scan report reference + digest:
Scanner identity / tool / DB revision + time:
Scan attestation subject + verification result:
Policy/ruleset version:
Vulnerability status / VEX / exceptions:
Image signature identity + trusted key/certificate:
Provenance subject + builder/source check:
OCI referrer discovery status:
Promotion source->target digest mapping:
Admission decision / timestamp:
Deployment namespace/workload:
Runtime imageIDs / node platforms:
Freshness/revocation recheck schedule:
Risk approval / exception expiry:
Decision: ALLOW / DENY / HOLD / INVESTIGATE
Decision reason / evidence owner:
```

Không paste private keys, raw registry tokens, CI credentials hoặc sensitive environment variables vào biểu mẫu. Nếu một trường quan trọng là `unknown`, không tự động điền `PASS`.

## 51. Câu hỏi tự đánh giá có đáp án

**Câu 1.** Có chữ ký image digest D2 và SBOM digest D1, có cho D2 chạy không?  
**Đáp án:** Không được coi như đủ evidence; phải có trusted SBOM/scan áp dụng D2 hoặc mapping/coverage được chứng minh phù hợp.

**Câu 2.** Một signature hợp lệ từ dev key có bằng release approval không?  
**Đáp án:** Không; policy phải kiểm approved signer/identity/source/workflow.

**Câu 3.** SBOM và scan có trả lời cùng một câu hỏi?  
**Đáp án:** Không; SBOM inventory components, scan đánh giá theo advisory/database/ruleset tại một thời điểm.

**Câu 4.** Có thể dùng tag `stable` làm subject khi artifact bytes đổi không?  
**Đáp án:** Không nên; dùng manifest/index digest bất biến và so đúng subject.

**Câu 5.** Attestation là gì?  
**Đáp án:** Tuyên bố về subject với predicate có cấu trúc và bằng chứng ký/trust phù hợp; có thể chứa SBOM, scan hoặc provenance.

**Câu 6.** Vì sao `predicateType` và schema cần kiểm?  
**Đáp án:** Để biết nội dung statement thuộc kiểu gì, tránh chấp nhận JSON tùy ý như SPDX hoặc scan report hợp lệ.

**Câu 7.** OCI referrer tồn tại có đủ để tin evidence không?  
**Đáp án:** Không; phải kiểm signature/identity, subject, schema, time và policy.

**Câu 8.** Image index I được ký nhưng chỉ quét child A, release có đầy đủ coverage?  
**Đáp án:** Không nếu B/C thuộc required platforms chưa được scan hoặc aggregate coverage được chứng minh.

**Câu 9.** CVE mới được công bố có làm digest image D tự đổi không?  
**Đáp án:** Không; cần re-evaluate/rescan D hoặc patch để tạo D2.

**Câu 10.** Có thể chấp nhận scanner báo không có findings khi database download lỗi?  
**Đáp án:** Không; đánh dấu scan error/partial/unknown theo policy.

**Câu 11.** Một signed VEX `not_affected` từ untrusted actor có thể tự bypass gate?  
**Đáp án:** Không; cần đúng issuer authority, justification và subject.

**Câu 12.** Registry mirror có thể làm mất attestation không?  
**Đáp án:** Có thể, tùy replication/referrer support; cần test sau promotion.

**Câu 13.** Signature image có thể vẫn valid trong khi policy chặn image?  
**Đáp án:** Có; CVE mới, stale scan, trust/root/exception thay đổi hoặc runtime conditions khác.

**Câu 14.** Vì sao không để builder untrusted và signer production dùng chung identity?  
**Đáp án:** Để hạn ảnh hưởng khi source/CI bị compromise và tách quyền tạo artifact với quyền phê duyệt.

**Câu 15.** Admission một lần có bảo đảm các Pods đang chạy luôn hợp lệ theo CVE/policy mới?  
**Đáp án:** Không; cần runtime reconciliation, rescanning và review.

**Câu 16.** Điều gì là bằng chứng hoàn tất mạnh nhất cho release production?  
**Đáp án:** Chuỗi verified subject D, signatures/attestations, current policy PASS và actual runtime image identity của đúng workload/platform.

## 52. Thuật ngữ trọng tâm

- **SBOM:** Software Bill of Materials, danh mục thành phần phần mềm.
- **OCI:** Open Container Initiative, hệ các chuẩn image/distribution/runtime.
- **Image manifest:** tài liệu descriptors tới config/layers của image.
- **Image index:** danh sách manifests theo platform/variant.
- **Digest:** content hash định danh blob/manifest/index.
- **Tag:** tên tham chiếu có thể mutable.
- **Subject:** artifact mà một statement/attestation nói về.
- **Predicate:** nội dung tuyên bố thuộc schema xác định.
- **Predicate type:** URI/identifier nhận diện kiểu tuyên bố.
- **in-toto Statement:** cấu trúc thông tin về subject và predicate theo specification.
- **DSSE:** Dead Simple Signing Envelope cho payload và signatures.
- **Attestation:** bằng chứng có cấu trúc gắn claim với subject và producer.
- **Image signature:** chữ ký liên quan tới artifact digest.
- **Signer identity:** chủ thể/key/issuer được dùng để ký.
- **Trust root:** key/certificate/issuer nền tảng cho verification policy.
- **Keyless signing:** ký dùng danh tính/cert ngắn hạn theo mô hình phù hợp.
- **Provenance:** metadata về quá trình build, source, builder, materials.
- **OCI referrers:** cơ chế discover artifacts tham chiếu tới subject digest.
- **VEX:** tuyên bố trạng thái ảnh hưởng lỗ hổng tới sản phẩm.
- **CVE/CVSS/EPSS/KEV:** lần lượt là định danh, đánh giá kỹ thuật, mô hình xác suất khai thác và catalog known exploited.
- **Evidence binding:** liên kết kiểm chứng được giữa artifact digest và các báo cáo/chữ ký.
- **Evidence graph:** mạng các thành phần và quan hệ tuyên bố về artifact.
- **TOCTOU:** Time of Check to Time of Use; tham chiếu đổi sau kiểm trước khi dùng.
- **Producer:** công cụ/job/authority phát hành SBOM/scan/provenance.
- **Coverage:** phạm vi components/platforms/path được kiểm.
- **Freshness:** độ cập nhật của chứng cứ theo policy/threat data.
- **Release gate:** hệ quyết định cho artifact được phát hành theo evidence.
- **Admission:** kiểm soát cho phép Kubernetes resources tại thời điểm nhận/sửa.
- **Runtime reconciliation:** so trạng thái thực tế với release/policy/evidence hiện tại.
- **Risk exception:** quyết định chấp nhận tạm có phạm vi, owner và expiry.

## 53. Tài liệu tham khảo kỹ thuật chính thức

Những liên kết này cung cấp specifications và hướng dẫn triển khai; cần đối chiếu phiên bản **đúng công cụ/registry đang sử dụng**:

- **OCI Image Specification:** https://github.com/opencontainers/image-spec
- **OCI Distribution Specification:** https://github.com/opencontainers/distribution-spec
- **in-toto Attestation Specification:** https://github.com/in-toto/attestation
- **DSSE Specification:** https://github.com/secure-systems-lab/dsse
- **Sigstore Documentation:** https://docs.sigstore.dev/
- **Cosign documentation và CLI:** https://docs.sigstore.dev/cosign/
- **SPDX Project:** https://spdx.dev/
- **CycloneDX Specification:** https://cyclonedx.org/
- **SLSA provenance framework:** https://slsa.dev/
- **Syft (SBOM generator):** https://github.com/anchore/syft
- **Grype (vulnerability scanner):** https://github.com/anchore/grype
- **Trivy documentation:** https://trivy.dev/
- **OpenVEX:** https://openvex.dev/
- **Kubernetes Images:** https://kubernetes.io/docs/concepts/containers/images/
- **Kubernetes Admission Controllers:** https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- **Kubernetes Secrets:** https://kubernetes.io/docs/concepts/configuration/secret/
- **FIRST CVSS:** https://www.first.org/cvss/
- **FIRST EPSS:** https://www.first.org/epss/
- **CISA KEV:** https://www.cisa.gov/known-exploited-vulnerabilities-catalog

Vì các CLI/registry versions có thể thay đổi cách attach và verify attestations, **đừng sao chép commands/policy minh họa vào production mà chưa kiểm đúng version, trust roots, scopes, negative tests và error semantics**.

## 54. Tổng kết: ký đúng image, chứng minh đúng kết quả kiểm tra

Một hệ thống DevSecOps trưởng thành không coi việc có **image signature**, **SBOM file** và **scan report** là ba checkbox độc lập. Các yếu tố đó phải tạo thành **một chuỗi chứng cứ có thể kiểm chứng**.

Tám nguyên tắc quan trọng:

1. **Digest là khóa liên kết:** SBOM, scan, provenance, signature, release và runtime phải quy về cùng artifact D hoặc mapping index/children rõ ràng.
2. **Tag không phải identity bất biến:** tránh TOCTOU bằng digest pinning và cố định subject trước các bước evidence.
3. **Chữ ký và tuyên bố khác nhau:** image signer xác thực artifact; SBOM/scan producers khẳng định kết quả riêng theo quyền đã cấp.
4. **Kiểm identity và schema:** valid signature chưa đủ; cần allowed signer, issuer, predicate type, integrity và semantic validation.
5. **Kiểm coverage:** final runtime image, OS/app/native dependencies, required platforms và các hạn chế scanner/SBOM phải được ghi rõ.
6. **Kiểm freshness và lifecycle:** CVE/KEV, signer trust, vulnerability policy và exception expiry có thể thay đổi dù D không đổi.
7. **Giữ evidence qua distribution:** OCI referrers, mirrors, registries, replication và GC không được làm đứt subject binding.
8. **Xác minh tới runtime:** Kubernetes admission chỉ là một điểm, phải đối chiếu Pod/CRI imageIDs với release digest và tiếp tục reevaluate khi risk thay đổi.

**Thông điệp cốt lõi:** Muốn tin một image container, không chỉ hỏi **“image này đã được ký chưa?”** mà còn phải hỏi **“SBOM và kết quả kiểm tra nào thuộc đúng digest này, ai đã tạo và ký chúng, chúng có đủ phạm vi và còn hiệu lực không, và chính artifact đó có đang được chạy hay không?”**.



