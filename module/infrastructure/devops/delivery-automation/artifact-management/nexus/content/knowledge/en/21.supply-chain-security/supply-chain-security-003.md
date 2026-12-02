# Kiểm tra tính toàn vẹn bằng checksum và chính sách xác minh

## Mục tiêu bài học

Artifact trong Nexus Repository đi qua nhiều lớp: upstream registry, Nexus proxy cache, hosted repository, group repository, CI runner và máy triển khai. Một file tải về thành công chưa chứng minh nội dung đó giống artifact đã được build và phê duyệt. Lỗi truyền tải, cache sai, upload nhầm, redeploy ngoài ý muốn hoặc hành vi tấn công đều có thể khiến consumer nhận byte khác dự kiến.

**Checksum** cung cấp dấu vân tay mật mã của nội dung. Consumer tính lại digest từ file nhận được và so với digest được tin cậy. Để xây chính sách xác minh đáng tin cậy, cần kết hợp checksum với chữ ký số, provenance, lockfile/metadata của package manager, chính sách chặn khi không xác minh được và bằng chứng được lưu cùng release.

Bài thuộc chương **Chuỗi cung ứng** trong module vận hành Sonatype Nexus Repository để quản lý và phân phối artifact trong build/release. Sau bài học, bạn có thể:

- Phân biệt checksum, chữ ký số, TLS và build provenance.
- Tính và kiểm tra SHA-256/SHA-512 cho ZIP, JAR, binary và manifest.
- Hiểu checksum metadata của package format khác checksum do pipeline tạo thế nào.
- Phân biệt kiểm tra tại Nexus proxy, package manager/client và release/deploy pipeline.
- Cấu hình xác minh của Maven, Gradle, npm, pip và container image theo khả năng công cụ.
- Xây manifest gắn digest với version, commit, build ID và repository URL.
- Ký artifact/checksum, xác minh chữ ký bằng public key hoặc identity được tin cậy.
- Kiểm tra SLSA provenance: subject digest, builder identity, source revision và build parameters.
- Đưa chính sách PASS/FAIL/WARN, exception, key rotation và incident response vào CI/CD.
- Điều tra checksum mismatch, metadata stale, cache không đồng bộ và artifact bị thay đổi.

> **Phạm vi:** Nexus Repository 3.x, Maven/Gradle/npm/Python/Docker và công cụ checksum/chữ ký phổ biến. Tùy chọn checksum policy phụ thuộc repository format, recipe, phiên bản và client. Không mặc định mọi format có một công tắc checksum chung. Hostname, artifact và digest trong ví dụ chỉ minh họa; placeholder không phải giá trị production.

## 1. Toàn vẹn artifact có nghĩa là gì?

Artifact có tính toàn vẹn khi byte consumer nhận được khớp với nội dung mà policy chấp nhận. Ví dụ, CI build ra billing-agent-2.7.1.zip, tạo SHA-256, ghi vào release manifest rồi gửi ZIP lên Nexus. Khi deployment job tải file từ Nexus, nó tính SHA-256 lần nữa. Nếu hai giá trị trùng, file tải về khớp với file được hash tại thời điểm build.

~~~mermaid
flowchart LR
    Source["Source commit"] --> Build["Trusted build job"]
    Build --> Artifact["billing-agent-2.7.1.zip"]
    Artifact --> Digest["SHA-256 digest"]
    Artifact --> Nexus["Nexus hosted/group"]
    Digest --> Evidence["Signed manifest / provenance"]
    Nexus --> Download["Consumer download"]
    Download --> Rehash["Recalculate SHA-256"]
    Evidence --> Compare{"Digest and policy match?"}
    Rehash --> Compare
    Compare -->|PASS| Deploy["Allow install/deploy"]
    Compare -->|FAIL| Block["Block and investigate"]
~~~

Phép so sánh chỉ có ý nghĩa khi digest kỳ vọng đến từ nguồn đáng tin. Nếu attacker có thể thay cả ZIP lẫn file .sha256 đặt cạnh nó, hai file vẫn có thể khớp. Cần bảo vệ nguồn phát hành digest bằng chữ ký, provenance, quyền publish và kênh phân phối độc lập.

### 1.1. Ba câu hỏi khác nhau

| Cơ chế | Trả lời câu hỏi | Không tự chứng minh |
|---|---|---|
| **Checksum / digest** | File nhận được có cùng byte với file dùng để tạo digest không? | Ai tạo file, ai công bố digest, file có an toàn không |
| **Chữ ký số** | Digest/statement có được ký bởi khóa hoặc identity mà policy tin cậy không? | Source code lành tính hoặc builder đã an toàn |
| **Build provenance** | Artifact được tạo từ source, builder và tham số nào? | Nội dung an toàn nếu không xác minh chữ ký/policy |

TLS bảo vệ kết nối client-server và xác thực server theo certificate chain; nó không thay thế việc xác minh artifact sau download. TLS bảo vệ đường truyền nhưng không phát hiện artifact đã bị thay từ trước trong repository hoặc upstream.

### 1.2. Vì sao checksum không phải chữ ký?

Giả sử Nexus lưu hai file: ZIP release và sidecar SHA256SUMS. Nếu chỉ so digest sidecar với ZIP, consumer đang tin cả hai file đến từ cùng endpoint. Nếu endpoint hoặc publisher credential bị chiếm, attacker có thể upload ZIP mới và sidecar mới. Digest sẽ khớp nhưng nguồn gốc release không còn đáng tin.

Quy trình xác minh nguồn phát hành:

1. Tạo digest từ artifact trong môi trường build được kiểm soát.
2. Đưa digest vào manifest/attestation.
3. Ký manifest hoặc artifact bằng khóa/identity được bảo vệ.
4. Consumer xác minh chữ ký bằng trust root hoặc signer identity được xác định trước.
5. Consumer so digest trong statement với artifact vừa tải.
6. Consumer kiểm tra builder/source/version theo policy.

## 2. Chọn thuật toán digest

Checksum hiện đại thường dùng hàm băm mật mã. Với một file đầu vào, thuật toán tạo digest có độ dài cố định. Một thay đổi nhỏ ở nội dung có khả năng làm digest đầu ra thay đổi rất lớn.

| Thuật toán | Độ dài digest | Khuyến nghị |
|---|---:|---|
| MD5 | 128 bit | Không dùng để bảo vệ artifact trước tấn công chủ động |
| SHA-1 | 160 bit | Không dùng làm căn cứ bảo mật mới |
| SHA-256 | 256 bit | Lựa chọn mặc định thực dụng cho phần lớn pipeline |
| SHA-384 | 384 bit | Dùng khi policy yêu cầu |
| SHA-512 | 512 bit | Phù hợp khi hệ sinh thái/policy hỗ trợ |

SHA-256 là lựa chọn tương thích rộng cho manifest và provenance. SHA-512 có thể dùng song song hoặc thay thế nếu công cụ hỗ trợ và policy yêu cầu. Tránh chọn MD5/SHA-1 làm chuẩn xác minh mới chỉ vì repository cũ còn công bố sidecar này.

### 2.1. Digest không phải secret

Digest không cần giữ bí mật. Có thể lưu trong manifest, log release hoặc attestation đã ký. Tuy nhiên, phải bảo vệ **tính xác thực** của digest. SHA-256 được đăng trên cùng endpoint không xác thực signer; digest do build job không đáng tin ghi ra cũng không phải bằng chứng release.

### 2.2. Hash file và hash cây artifact

Có thể tạo digest cho từng file của release. Nếu release có nhiều file, tạo manifest mô tả path và digest cho mỗi file. Manifest cũng cần digest/chữ ký. Cẩn trọng khi chuẩn hóa path, encoding, thứ tự file và symlink để consumer không tính “hash của gói” theo hai cách khác nhau.

Một archive ZIP đã có SHA-256 đại diện cho toàn bộ byte của archive. Nếu chỉ hash từng file bên trong, cần quy tắc đóng gói canonical rõ ràng; digest từng file cộng lại không tương đương digest ZIP.

## 3. Tạo và kiểm tra SHA-256

### 3.1. Linux

Tính digest:

~~~bash
sha256sum billing-agent-2.7.1.zip
~~~

Kiểm tra bằng file checksum:

~~~bash
sha256sum --check SHA256SUMS
~~~

Ví dụ nội dung SHA256SUMS:

~~~text
<EXPECTED_64_HEX_SHA256>  billing-agent-2.7.1.zip
<EXPECTED_64_HEX_SHA256>  sbom.cdx.json
~~~

Thay placeholder bằng digest thật do pipeline tính trước khi publish. Lệnh kiểm tra phải báo OK cho từng file; exit code khác 0 phải làm pipeline thất bại.

### 3.2. macOS

~~~bash
shasum -a 256 billing-agent-2.7.1.zip
shasum -a 256 -c SHA256SUMS
~~~

Kiểm tra định dạng sidecar được công cụ hỗ trợ đúng. Không dùng kết quả hash đã copy thiếu ký tự hoặc xuống dòng sai.

### 3.3. Windows PowerShell

~~~powershell
Get-FileHash .\billing-agent-2.7.1.zip -Algorithm SHA256
~~~

So sánh tự động:

~~~powershell
$expected = "<EXPECTED_64_HEX_SHA256>"
$actual = (Get-FileHash .\billing-agent-2.7.1.zip -Algorithm SHA256).Hash

if ($actual -ne $expected) {
    throw "SHA-256 mismatch: artifact verification failed"
}
~~~

Không đặt digest kỳ vọng lấy từ chính sidecar chưa xác minh nếu mục tiêu là trust verification. Giá trị kỳ vọng nên đến từ manifest đã ký hoặc release metadata được kiểm soát.

### 3.4. SHA-512

~~~bash
sha512sum billing-agent-2.7.1.zip
~~~

Hoặc PowerShell:

~~~powershell
Get-FileHash .\billing-agent-2.7.1.zip -Algorithm SHA512
~~~

Nếu lưu SHA-256 và SHA-512, ghi rõ thuật toán cho từng giá trị; không lưu digest trần thiếu tên thuật toán.

## 4. Quy trình xác minh qua Nexus Repository

Nexus là nơi lưu và phân phối artifact; các lớp kiểm tra có thể nằm ở Nexus proxy, package manager, CI consumer hoặc bước triển khai. Cần xác định **lớp nào tạo digest, lớp nào kiểm tra, và nguồn digest kỳ vọng là gì**.

~~~mermaid
flowchart TD
    Upstream["External repository"] --> Proxy["Nexus proxy"]
    Proxy --> Cache["Nexus proxy cache"]
    CI["Trusted build pipeline"] -->|"Upload + manifest/signature"| Hosted["Nexus hosted"]
    Cache --> Group["Nexus group"]
    Hosted --> Group
    Group --> Client["Maven/npm/pip/Docker consumer"]
    Client --> Check["Checksum / lock / signature policy"]
    Check -->|Pass| BuildOrDeploy["Build or deploy"]
    Check -->|Fail| Stop["Stop, log, quarantine"]
~~~

### 4.1. Khi Nexus proxy tải từ upstream

Với một số repository format, Nexus có cấu hình checksum policy cho proxy, nhưng tên trường, lựa chọn và semantics phụ thuộc format/recipe/version. Không giả định một setting chung cho Maven, npm, PyPI, Docker, Raw, Go hoặc Cargo.

Với Maven proxy, cấu hình repository và format có thể bao gồm checksum policy; ví dụ cấu hình Maven repository của Sonatype dùng trường checksumPolicy và giá trị WARN. Xác minh lựa chọn trong UI/API của instance trước khi đặt policy. (Sonatype source: https://github.com/sonatype/nexus-public/tree/main/public/common/components/formats/nexus-repository-maven)

Ở cấp Maven client, Resolver cũng có checksum policy riêng. Policy tại Nexus và policy tại client là hai lớp độc lập; bật một lớp không tự đảm bảo lớp còn lại được bật.

### 4.2. Khi Nexus hosted nhận upload

Khi publisher deploy artifact lên hosted, Nexus lưu nội dung theo repository format và deployment policy. Một số format/client xử lý metadata/checksum đi kèm theo cơ chế riêng. Không mặc định Nexus tạo sidecar SHA-256 có nguồn gốc phát hành đáng tin cho mọi file.

Pipeline nên tạo release manifest và checksum trước upload. Sau upload, tải lại đúng path qua endpoint consumer và kiểm tra digest. Nếu checksum không khớp, dừng promotion và giữ request ID/log để điều tra.

### 4.3. Group repository không phải trust policy

Group tổng hợp nhiều member và cung cấp endpoint chung nhưng không tự xác minh signer hoặc provenance theo policy tổ chức. Consumer vẫn cần kiểm tra digest/lockfile/signature. Nếu cùng coordinate/path có thể đến từ nhiều nguồn, cần quản lý member order, namespace, repository scope và nguồn artifact.

### 4.4. TLS bảo vệ request, digest kiểm tra nội dung

Dùng HTTPS với certificate chain hợp lệ cho developer/CI kết nối Nexus. Kiểm tra hostname, CA trust và clock của runner. Không tắt TLS verification để bỏ qua lỗi certificate. TLS xác thực endpoint và bảo vệ đường truyền; artifact vẫn cần được kiểm tra theo checksum/lock/signature policy.

## 5. Kiểm tra checksum ở Maven và Gradle

### 5.1. Maven client checksum policy

Maven dùng Resolver để kiểm tra checksum khi tải artifact từ remote repository. Trong settings.xml, có thể cấu hình checksum policy cho repository/profile với giá trị được Maven hỗ trợ, thường gặp là warn hoặc fail.

Ví dụ repository policy trong profile:

~~~xml
<settings>
  <profiles>
    <profile>
      <id>nexus-artifacts</id>
      <repositories>
        <repository>
          <id>nexus-public</id>
          <url>https://nexus.example.org/repository/maven-public/</url>
          <releases>
            <enabled>true</enabled>
            <checksumPolicy>fail</checksumPolicy>
          </releases>
          <snapshots>
            <enabled>false</enabled>
          </snapshots>
        </repository>
      </repositories>
    </profile>
  </profiles>
  <activeProfiles>
    <activeProfile>nexus-artifacts</activeProfile>
  </activeProfiles>
</settings>
~~~

fail khiến Maven dừng khi checksum validation thất bại theo chính sách Resolver; warn ghi cảnh báo và có thể tiếp tục. Dùng hành vi chặt ở build/release nếu upstream cung cấp checksum tương thích, nhưng kiểm thử ảnh hưởng trước khi áp dụng toàn tổ chức. Dependency nội bộ phải publish metadata/checksum đúng theo ecosystem và client.

Maven checksum policy phía client không giống checksum policy cấu hình cho Nexus proxy. Kiểm tra cả hai lớp. (Sonatype: https://help.sonatype.com/en/maven-repositories.html)

### 5.2. Maven verify không thay chữ ký

Checksum policy của Maven thường so nội dung tải với checksum repository cung cấp. Nếu attacker thay cả artifact và checksum trên upstream/endpoint, việc so khớp vẫn có thể qua. Với release nội bộ quan trọng, dùng chữ ký và provenance được xác minh ở bước promotion/deployment.

### 5.3. Gradle dependency verification

Gradle hỗ trợ dependency verification bằng file gradle/verification-metadata.xml, chứa checksum và/hoặc trusted keys cho artifact. Tạo metadata ban đầu:

~~~bash
./gradlew --write-verification-metadata sha256 help
~~~

Review file gradle/verification-metadata.xml được tạo trước khi commit. Không chấp nhận metadata mới tự động nếu build vừa tải dependency từ source chưa được phê duyệt. Khi dependency thay đổi, cập nhật verification metadata qua pull request có review.

Chạy build:

~~~bash
./gradlew --dependency-verification strict build
~~~

Kiểm tra cú pháp theo Gradle version đang dùng; nếu dự án đã cấu hình dependency verification trong metadata, build áp dụng cấu hình đó. (Gradle: https://docs.gradle.org/current/userguide/dependency_verification.html)

## 6. Kiểm tra integrity trong npm, pip và container

### 6.1. npm: package-lock và integrity

npm lockfile có thể ghi trường integrity (thường dùng Subresource Integrity, ví dụ SHA-512) cho tarball. npm ci dùng package-lock và xác minh nội dung tải theo integrity đã khóa.

~~~bash
npm ci --registry=https://nexus.example.org/repository/npm-public/
~~~

Các điều kiện:

- Commit package-lock.json và review thay đổi version/resolved URL/integrity.
- Kiểm tra URL resolved có đi qua Nexus group theo policy không.
- Không xóa lockfile để “sửa” integrity mismatch.
- Không dùng nhiều index tùy tiện làm fallback cho private package.
- Nếu lockfile sinh lại, review registry và checksum trước khi merge.

integrity phát hiện tarball khác dữ liệu khóa; nó không tự chứng minh package được publish bởi team tin cậy. Nếu cần xác thực signer/provenance, triển khai cơ chế ký/attestation riêng. (npm: https://docs.npmjs.com/cli/v11/configuring-npm/package-lock-json)

### 6.2. Python: hash checking mode của pip

pip hỗ trợ hash-checking mode với --require-hashes. Mỗi requirement phải pin version và cung cấp hash được chấp nhận. Ví dụ requirements:

~~~text
requests==2.32.4 \
    --hash=sha256:<EXPECTED_SHA256>
urllib3==2.5.0 \
    --hash=sha256:<EXPECTED_SHA256>
~~~

Cài từ Nexus group:

~~~bash
python -m pip install \
  --index-url https://nexus.example.org/repository/pypi-all/simple \
  --require-hashes \
  -r requirements.txt
~~~

Thay placeholder bằng SHA-256 thực, được review từ nguồn tin cậy. Dependency bắc cầu cũng phải được pin và hash. Khi package/version thay đổi, update requirement/hash trong change đã review. (pip: https://pip.pypa.io/en/stable/topics/secure-installs/)

### 6.3. Docker image: pin digest

Tag container có thể được di chuyển sang image khác. Với deployment cần nội dung bất biến, pin image theo digest:

~~~text
nexus.example.org/docker-release/payments-api@sha256:<IMAGE_MANIFEST_DIGEST>
~~~

Kéo đúng digest:

~~~bash
docker pull nexus.example.org/docker-release/payments-api@sha256:<IMAGE_MANIFEST_DIGEST>
~~~

Digest xác định image manifest/content address theo registry. Nếu policy yêu cầu xác minh signer, dùng cơ chế chữ ký image như Cosign và policy identity; pin digest tự nó chưa xác minh ai tạo image.

### 6.4. Các format khác

Cargo, PyPI, npm, Maven và Docker có cơ chế metadata/checksum riêng. Raw không có package manager buộc kiểm tra digest, nên pipeline phải cung cấp manifest/checksum/signature và consumer phải verify. Đừng áp dụng một sidecar duy nhất cho mọi ecosystem rồi giả định client tự đọc.

## 7. Tạo release manifest có checksum

### 7.1. Sinh SHA256SUMS trong build

Ví dụ Linux:

~~~bash
set -euo pipefail
cd dist
sha256sum billing-agent-2.7.1.zip sbom.cdx.json > SHA256SUMS
sha256sum --check SHA256SUMS
~~~

Ví dụ PowerShell:

~~~powershell
$files = @(".\dist\billing-agent-2.7.1.zip", ".\dist\sbom.cdx.json")
foreach ($file in $files) {
    Get-FileHash $file -Algorithm SHA256
}
~~~

Trong pipeline production, sinh manifest bằng script đã review để có format ổn định, không phụ thuộc locale/current directory. Không đưa file checksum vào chính danh sách file của nó nếu không có quy tắc xử lý đệ quy rõ ràng.

### 7.2. Ví dụ manifest JSON

~~~json
{
  "schemaVersion": 1,
  "artifact": {
    "name": "billing-agent",
    "version": "2.7.1",
    "file": "billing-agent-2.7.1.zip",
    "sha256": "<EXPECTED_SHA256>"
  },
  "source": {
    "repository": "https://git.example.org/platform/billing-agent",
    "commit": "<FULL_GIT_COMMIT>"
  },
  "build": {
    "builder": "release-runner-prod",
    "pipeline": "billing-agent-release",
    "runId": "release-4821"
  },
  "repository": {
    "name": "raw-releases",
    "path": "products/billing-agent/2.7.1/billing-agent-2.7.1.zip"
  }
}
~~~

Manifest nên validate theo schema và sinh từ pipeline; commit/build phải lấy từ CI context đáng tin. Nếu manifest chứa source URL, không nhầm branch mutable với commit bất biến.

### 7.3. Hạn chế tự tham chiếu

Không đưa digest của manifest vào chính field digest của nó rồi kỳ vọng hash trực tiếp. Cách phổ biến:

- Manifest chứa digest của artifact.
- Tạo digest cho manifest sau khi hoàn tất.
- Ký manifest hoặc tạo attestation bao ngoài.
- Phân phối artifact, manifest, signature/bundle và metadata.

## 8. Chữ ký số với Cosign

Checksum trả lời “byte có khớp không?”. Chữ ký số thêm bằng chứng “digest/statement được ký bởi identity/khóa mà policy tin cậy”.

### 8.1. Ký blob

Cosign hỗ trợ ký file/blob và tạo Sigstore bundle chứa thông tin chữ ký, certificate và transparency log evidence:

~~~bash
cosign sign-blob billing-agent-2.7.1.zip \
  --bundle billing-agent-2.7.1.sigstore.json
~~~

Trong keyless signing, Cosign dùng OIDC identity để xin certificate ngắn hạn từ Fulcio và transparency log Rekor ghi lại bằng chứng. Trong mô hình key-based, có thể ký bằng khóa được bảo vệ/KMS. Không lưu private key trong repository hoặc artifact. (Sigstore: https://docs.sigstore.dev/quickstart/quickstart-cosign/)

### 8.2. Xác minh chữ ký và identity

~~~bash
cosign verify-blob billing-agent-2.7.1.zip \
  --bundle billing-agent-2.7.1.sigstore.json \
  --certificate-identity="release-bot@example.org" \
  --certificate-oidc-issuer="https://accounts.example.com"
~~~

Identity/issuer trên là ví dụ. Thay bằng identity và issuer được tổ chức tin cậy. Consumer phải pin expectation cụ thể; không dùng regexp rộng như .* trong policy production nếu chưa có phân tích rủi ro.

Cosign kiểm tra bundle/chữ ký theo trust root, identity, issuer và transparency evidence tương ứng. Chữ ký pass không có nghĩa source code an toàn hoặc build process đáp ứng toàn bộ policy; cần đánh giá provenance tiếp. (Sigstore: https://docs.sigstore.dev/cosign/verifying/verify/)

### 8.3. Public-key verification

Nếu dùng khóa bất đối xứng do tổ chức quản lý:

~~~bash
cosign verify-blob billing-agent-2.7.1.zip \
  --bundle billing-agent-2.7.1.sigstore.json \
  --key release-signing.pub
~~~

Không lấy public key mới tùy ý từ cùng thư mục artifact rồi tin ngay. Xác minh fingerprint hoặc phân phối public key qua trust configuration có kiểm soát. Có runbook rotation/revocation.

## 9. Xác minh SLSA provenance

Provenance mô tả artifact được tạo ra ở đâu, khi nào, bởi builder nào, từ source/material nào và với tham số nào. SLSA provenance dùng in-toto Statement, có subject gắn digest output và predicate mô tả build. Consumer cần xác minh chữ ký/attestation và so digest subject với file thực tế. (SLSA v1.2: https://slsa.dev/spec/v1.2/provenance)

### 9.1. Các thuộc tính cần kiểm tra

| Thuộc tính | Câu hỏi policy |
|---|---|
| subject.digest | Digest có khớp artifact tải về không? |
| builder.id | Builder có thuộc danh sách platform được tin cậy không? |
| buildType | Pipeline/template có đúng loại build được duyệt? |
| externalParameters | Branch/tag, build arguments và input có đúng không? |
| resolvedDependencies | Source revision/dependency có được ghi nhận và pin không? |
| Build invocation ID | Có truy ngược CI run/log không? |

Provenance phải được xác thực trước khi tin claim bên trong. JSON có builder.id nhưng không có chữ ký/bảo đảm nguồn gốc chỉ là dữ liệu do người tạo file tự khai báo.

### 9.2. Ví dụ logic policy

~~~text
ALLOW only if:
  signature is valid
  AND provenance subject digest == downloaded artifact SHA-256
  AND builder.id is in approved builders
  AND source repository is approved
  AND source revision equals release tag commit
  AND build type/pipeline is approved
  AND required materials are present
  AND no policy exception is active
~~~

Nếu provenance thiếu, sai subject digest, builder không được tin cậy hoặc source revision không đúng, policy phải block release/installation theo criticality đã định. Không chấp nhận provenance chỉ vì file được lưu cạnh artifact trên Nexus.

## 10. Chính sách xác minh: PASS, FAIL, WARN và exception

| Kết quả | Điều kiện | Hành động |
|---|---|---|
| **PASS** | Digest khớp; chữ ký/provenance đạt policy bắt buộc | Cho phép promotion/deploy |
| **FAIL** | Digest mismatch, chữ ký invalid, subject sai, signer/builder ngoài allowlist | Chặn; lưu evidence và điều tra |
| **WARN** | Artifact legacy chưa có chữ ký/provenance nhưng checksum khớp và policy cho phép tạm | Không tự promote nếu chưa có exception |
| **EXCEPTION** | Có ticket, owner, scope, lý do, expiration và approver | Chỉ bypass đúng phạm vi/thời hạn |

### 10.1. Fail-closed

Với release production, default nên là fail-closed: nếu checksum kỳ vọng không có, signature invalid hoặc provenance thiếu theo policy bắt buộc, không deploy. Pipeline không nên đổi FAIL sang WARN chỉ để tránh build đỏ.

### 10.2. Exception phải có giới hạn

Exception cần lưu artifact/package/version/path cụ thể, lý do, người yêu cầu/phê duyệt, biện pháp giảm thiểu, expiry, ticket/incident và điều kiện kết thúc.

Không tạo exception wildcard kiểu “bỏ qua mọi checksum lỗi của repository này”. Khi hết hạn, pipeline quay lại policy mặc định.

### 10.3. Legacy migration

1. Xác định source, owner và bản đang được tiêu thụ.
2. Đối chiếu source build/archive gốc và checksum nếu có.
3. Lưu snapshot trong vùng quarantine/staging.
4. Tạo manifest mới, ghi rõ nguồn/timestamp và giới hạn provenance.
5. Ký manifest sau khi owner chấp nhận dữ liệu đã xác minh.
6. Chuyển vào release repository immutable.
7. Không tuyên bố retroactively artifact có SLSA provenance nếu builder không tạo bằng chứng tại build time.

## 11. Đưa xác minh vào CI/CD với Nexus

### 11.1. Producer pipeline

~~~mermaid
flowchart TD
    Commit["Approved source commit/tag"] --> Build["Isolated build"]
    Build --> Artifact["Artifact output"]
    Artifact --> Hash["SHA-256 / SHA-512"]
    Hash --> SBOM["SBOM + provenance"]
    SBOM --> Sign["Sign digest/attestation"]
    Sign --> Upload["Upload artifact + evidence to Nexus hosted"]
    Upload --> ReadBack["GET from Nexus consumer endpoint"]
    ReadBack --> Verify["Digest + signature + provenance policy"]
    Verify -->|PASS| Promote["Promote / release"]
    Verify -->|FAIL| Quarantine["Block / quarantine / incident"]
~~~

Producer build trong runner được quản lý, tách secret signing khỏi build step không tin cậy, tạo digest sau khi artifact hoàn tất và ký đúng nội dung. Upload artifact/evidence vào path có version, không thay đổi sau release gate.

### 11.2. Consumer/deployment pipeline

Consumer lấy đúng artifact từ Nexus theo coordinate/path/version đã duyệt:

1. Resolve repository và version từ release metadata.
2. GET artifact, manifest, signature/bundle và provenance.
3. Tính lại digest.
4. Xác minh chữ ký bằng trust root/identity policy.
5. Xác minh provenance subject digest và builder/source.
6. Kiểm tra version/coordinate/path khớp deployment request.
7. Chỉ sau PASS mới giải nén/cài/deploy.
8. Lưu kết quả xác minh với deployment ID.

### 11.3. Ví dụ script xác minh file

~~~bash
set -euo pipefail

ARTIFACT="billing-agent-2.7.1.zip"
EXPECTED_SHA256="<EXPECTED_SHA256>"

ACTUAL_SHA256="$(sha256sum "$ARTIFACT" | awk '{print $1}')"

if [ "$ACTUAL_SHA256" != "$EXPECTED_SHA256" ]; then
  echo "ERROR: artifact checksum mismatch" >&2
  exit 1
fi

cosign verify-blob "$ARTIFACT" \
  --bundle billing-agent-2.7.1.sigstore.json \
  --certificate-identity="release-bot@example.org" \
  --certificate-oidc-issuer="https://accounts.example.com"

echo "Artifact integrity and signature checks passed"
~~~

Đây là ví dụ. Script production phải lấy EXPECTED_SHA256 từ manifest/attestation đã xác minh, kiểm tra provenance subject/builder và không hardcode giá trị giả. Không in environment có secret ra log.

### 11.4. Evidence cần lưu

Lưu artifact coordinate/path/version và Nexus repository; source commit/tag, CI build ID và builder identity; thuật toán/digest kỳ vọng và digest tính lại; signature bundle/key identity/issuer; provenance subject/builder/source revision; tool versions; timestamp, consumer identity, deployment ID; kết quả PASS/FAIL/WARN/EXCEPTION và ticket/approver.

## 12. Xử lý checksum mismatch và metadata không đồng bộ

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| SHA-256 local khác SHA-256 tải từ Nexus | Upload nhầm, redeploy, transfer/storage issue | Hash source trước upload và read-back; kiểm path/log |
| Client báo checksum missing | Upstream không cung cấp checksum hoặc metadata chưa cache | Xem format/client policy; xác định có được WARN không |
| Checksum sidecar khớp nhưng signature fail | Digest/sidecar bị thay hoặc signer ngoài allowlist | Kiểm signer identity, key trust và bundle |
| Maven cảnh báo checksum | Upstream thiếu checksum, client warn policy hoặc proxy response | Kiểm checksumPolicy tại client và Nexus proxy |
| npm integrity mismatch | Tarball không khớp lockfile hoặc registry content khác | Kiểm package-lock integrity/resolved và Nexus request |
| Gradle verification fail | Artifact đổi hoặc verification metadata stale | Không xóa metadata; xác minh dependency/version |
| pip --require-hashes fail | Wheel/sdist hash không nằm trong requirements | Xác minh package/version và cập nhật qua review |
| Docker digest mismatch | Tag di chuyển hoặc manifest/platform khác | Pin digest và xác minh manifest |
| Provenance subject không khớp | Attestation dành cho artifact khác hoặc file bị thay | Dừng promotion, đối chiếu digest |
| Signature hợp lệ nhưng builder sai | Identity không được policy tin | Kiểm certificate identity/issuer hoặc public key |
| Proxy trả metadata cũ | Cache age/ETag/remote metadata issue | So proxy/upstream và cache invalidation có kiểm soát |
| Một vài file release sai hash | Upload nhiều file không atomic hoặc manifest sinh quá sớm | So manifest/file list, publish snapshot mới |

### 12.1. Không sửa checksum để che lỗi

Khi mismatch, không cập nhật checksum expected cho tới khi xác minh artifact và nguồn gốc. Nếu lấy digest từ file vừa tải lỗi rồi ghi đè manifest, bạn chỉ hợp thức hóa nội dung chưa đáng tin.

### 12.2. Kiểm tra cả cache và upstream

Với proxy repository, có thể tồn tại bản khác nhau ở upstream, Nexus proxy cache và local package-manager cache. So sánh digest từ upstream qua kênh tin cậy, Nexus proxy, group, consumer cache và build/release archive gốc.

Dùng cache invalidation/re-fetch theo quy trình Nexus đã kiểm chứng. Không xóa blob hoặc chỉnh database trực tiếp để “sửa checksum”.

### 12.3. Quarantine khi chưa giải thích được

Nếu artifact production có checksum mismatch hoặc signature invalid, chặn promotion/deploy, giữ log/request ID và snapshot điều tra. Đánh giá cùng artifact/path/version có được consumer khác tải hay không; cân nhắc incident response, revoke key/token và rebuild release mới.

## 13. Quản lý khóa, trust root và rotation

### 13.1. Bảo vệ signing key

- Lưu private key trong KMS/HSM hoặc secret manager có audit.
- Chỉ release signer/service account được dùng khóa.
- Không để build script tùy ý đọc private key.
- Phân tách quyền build, sign và publish nếu threat model yêu cầu.
- Audit key usage, signer identity và release ID.
- Có quy trình revoke/rotate và xử lý key compromise.

### 13.2. Quản lý public key và trust roots

Consumer cần trust root được provision độc lập với artifact download. Pin key fingerprint/identity expectation; quản lý version, expiry, revocation và transition period.

Với Sigstore keyless, policy kiểm tra certificate identity và OIDC issuer. Với key-based signing, policy cần public key cụ thể hoặc KMS reference. Không coi mọi certificate do CA công cộng cấp là signer được tổ chức chấp nhận.

### 13.3. Rotation và incident response

1. Dừng release sử dụng signer nghi vấn.
2. Revoke/disable credential và khóa theo quy trình KMS/IdP.
3. Xác định khoảng thời gian và artifact đã ký trong thời gian rủi ro.
4. Đánh giá signature/transparency log/provenance và audit logs.
5. Phát hành trust policy/key mới và thông báo consumer.
6. Rebuild/re-sign khi có thể chứng minh nguồn và quy trình.
7. Ghi incident timeline, affected coordinates và remediation.

Không xóa chữ ký cũ khỏi lịch sử để làm cảnh báo biến mất; giữ bằng chứng và xác định trust theo thời điểm.

## 14. Bài tập thực hành

### Bài 1 — So digest sau download từ Nexus

Có billing-agent-2.7.1.zip trong Raw hosted:

1. Tạo SHA-256 trước upload.
2. Upload ZIP và manifest.
3. Tải qua group bằng account read-only.
4. Tính SHA-256 lần nữa.
5. Viết script trả exit code khác 0 khi mismatch.

**Kết quả:** digest khớp; report ghi source commit, path, identity và thời gian.

### Bài 2 — Checksum sidecar bị thay

ZIP và .sha256 tải từ Nexus có digest khớp, nhưng signature bundle không xác minh được. Giải thích vì sao checksum qua nhưng release vẫn FAIL; xác định signer identity/issuer, key trust và nguồn public key cần kiểm.

### Bài 3 — Maven WARN và FAIL

Một proxy Maven upstream không có checksum sidecar cho POM. Phân tích khác nhau giữa checksum policy phía Nexus proxy và Maven client checksumPolicy. Đề xuất policy cho dependency public, dependency nội bộ và release production; nêu khi nào có exception.

### Bài 4 — Gradle verification metadata

Tạo gradle/verification-metadata.xml bằng SHA-256, review entries, sau đó thay file dependency cùng version trên môi trường test. Quan sát strict verification fail và giải thích vì sao không tự động regenerate metadata trên CI production.

### Bài 5 — Pip hash checking mode

Pin requirements và thêm SHA-256 cho package trực tiếp/bắc cầu. Cài qua Nexus group với --require-hashes; thay wheel bằng file khác cùng version ở staging và quan sát pip từ chối.

### Bài 6 — SLSA provenance policy

Tạo policy yêu cầu chữ ký attestation hợp lệ, subject digest khớp ZIP, builder ID nằm trong allowlist, source commit trùng release tag và build pipeline được duyệt. Thử sửa subject, builder và source commit để xác nhận policy block.

## 15. Checklist nghiệm thu

- [ ] Artifact có version/path immutable và lấy từ Nexus endpoint được duyệt.
- [ ] Digest dùng SHA-256/SHA-512 theo policy; không dùng MD5/SHA-1 làm trust basis mới.
- [ ] Digest được tạo từ artifact hoàn tất trong build job đáng tin.
- [ ] Manifest ghi tên/version/path, digest, source commit và build ID.
- [ ] Digest kỳ vọng đến từ manifest/attestation đã xác minh, không chỉ sidecar cùng endpoint.
- [ ] Publisher và consumer dùng identity có scope phù hợp.
- [ ] Nexus proxy checksum behavior được xác minh theo format/version thực tế.
- [ ] Maven/Gradle/npm/pip/Docker client verification được cấu hình và kiểm thử.
- [ ] HTTPS/TLS trust hợp lệ; không tắt certificate verification.
- [ ] Chữ ký được xác minh bằng trust root, public key hoặc identity/issuer được pin.
- [ ] Provenance được xác minh trước khi tin claim; subject digest khớp artifact.
- [ ] Builder, source revision, build type và parameters đáp ứng policy.
- [ ] PASS/FAIL/WARN/EXCEPTION có định nghĩa và action rõ.
- [ ] Exception có scope, owner, approver, ticket và expiry.
- [ ] Checksum/signature mismatch block release/deploy và mở điều tra.
- [ ] Cache/upstream/hosted/group/client layers được phân biệt khi debug.
- [ ] Signing key được bảo vệ, audit, rotate và revoke theo runbook.
- [ ] Evidence xác minh được lưu cùng release/deployment ID.
- [ ] Có negative test chứng minh policy chặn artifact sai.

## Tài liệu tham khảo chính thức

1. [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): cấu hình và vận hành Maven proxy/repository.
2. [Sonatype Nexus Maven format source](https://github.com/sonatype/nexus-public/tree/main/public/common/components/formats/nexus-repository-maven): trường checksum policy trong cấu hình Maven repository.
3. [Sonatype Central — Publish Requirements](https://central.sonatype.org/publish/requirements/): checksum file khi publish lên Central; không nhầm yêu cầu Central với mọi Nexus hosted.
4. [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksum và trusted keys trong verification metadata.
5. [npm — package-lock.json](https://docs.npmjs.com/cli/v11/configuring-npm/package-lock-json): trường integrity trong lockfile.
6. [pip — Secure Installs](https://pip.pypa.io/en/stable/topics/secure-installs/): hash-checking mode và --require-hashes.
7. [Sigstore — Cosign Quickstart](https://docs.sigstore.dev/quickstart/quickstart-cosign/): ký và xác minh blob/container.
8. [Sigstore — Verifying Signatures](https://docs.sigstore.dev/cosign/verifying/verify/): identity, issuer, bundle và signature.
9. [Sigstore — Signing Blobs](https://docs.sigstore.dev/cosign/signing/signing_with_blobs/): ký file/blob và bundle.
10. [SLSA — Build Provenance v1.2](https://slsa.dev/spec/v1.2/provenance): provenance subject, builder, build definition và dependencies.
11. [SLSA — Verifying Artifacts](https://slsa.dev/spec/draft/verifying-artifacts): xác minh provenance/signature/digest; trang được đánh dấu draft.
12. [in-toto Attestation Framework](https://github.com/in-toto/attestation): statement và predicate cho attestation.
