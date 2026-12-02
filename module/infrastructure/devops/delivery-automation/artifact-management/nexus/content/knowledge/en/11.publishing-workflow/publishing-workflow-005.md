# Kiểm tra checksum, chữ ký và nội dung theo yêu cầu dự án

> **Chương:** Quy trình xuất bản
> **Học phần:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`
> **Bối cảnh:** Sonatype Nexus Repository quản lý, lưu trữ và phân phối artifact Maven, npm, Docker trong CI/CD. Bài này tập trung vào **cổng kiểm tra chất lượng và tính toàn vẹn trước/sau khi publish**, kết hợp checksum, chữ ký số, phân tích nội dung, quyền truy cập và bằng chứng phát hành.

## 1. Mục tiêu học tập

Kết thúc bài, người học có thể:

1. Phân biệt ba khía cạnh **toàn vẹn bytes (integrity)**, **xác thực nguồn gốc (authenticity)** và **phù hợp chính sách dự án (policy compliance)**.
2. Tính và kiểm tra SHA-256/SHA-512, hiểu tại sao checksum đơn lẻ không chứng minh người phát hành là ai.
3. Ký/xác minh artifact bằng chữ ký số như OpenPGP/GPG; giải thích quản lý khóa, khóa tin cậy và tác hại của việc kiểm tra chữ ký không có trust policy.
4. Đánh giá Maven JAR/POM, npm tarball/metadata và Docker image/tag/digest theo yêu cầu của dự án.
5. Xây dựng quy trình **build → kiểm tra → ký → publish vào Nexus hosted → tải lại → xác minh → phê duyệt release**.
6. Chọn vị trí áp dụng SBOM, SCA, license policy, secret scanning, malware scanning và kiểm soát provenance.
7. Chẩn đoán lỗi checksum mismatch, signature invalid, thiếu SBOM, vi phạm chính sách và sai metadata mà không xóa hoặc sửa trực tiếp dữ liệu Nexus.

> **Phạm vi quan trọng:** Nexus Repository là hệ thống lưu trữ/phân phối artifact. Khả năng **tự động quét, chặn chính sách, ký, quarantine hoặc kiểm chứng chữ ký** phụ thuộc sản phẩm, phiên bản, edition, giấy phép và tích hợp bên ngoài. Không giả định chỉ cần tạo hosted repository là các kiểm tra bảo mật trong bài đã được bật sẵn.

## 2. Ba câu hỏi khác nhau phải được trả lời

Một file `orders-api-1.7.3.jar` có thể có checksum đúng nhưng vẫn chứa mã độc. Một chữ ký có thể hợp lệ về mặt toán học nhưng thuộc khóa của người không được cấp quyền phát hành. Một package sạch lỗ hổng đã biết vẫn có thể thiếu license được chấp nhận hoặc sai tọa độ release.

| Câu hỏi | Cơ chế tiêu biểu | Chứng minh được | Không tự chứng minh được |
| --- | --- | --- | --- |
| **Bytes có đúng như kỳ vọng không?** | SHA-256/SHA-512, registry digest, npm integrity | Nội dung được so sánh trùng với giá trị digest tham chiếu | Ai là tác giả, file có an toàn hay không |
| **Ai phát hành và có bị sửa từ lúc ký không?** | Chữ ký OpenPGP, Sigstore/cosign, PKI phù hợp | Người giữ khóa/định danh ký đã ký nội dung và nội dung khớp chữ ký | Người ký được tổ chức cho phép; mã không có lỗ hổng |
| **Nội dung có đạt yêu cầu phát hành không?** | Policy gate: SBOM, SCA/CVE, license, secret scan, malware scan, kiểm tra cấu trúc/metadata | Điều kiện kiểm tra đã được thực thi theo chính sách và bằng chứng tại thời điểm đó | Không còn rủi ro mới; dependency/transitive luôn an toàn |
| **Có thể triển khai lại chính xác bản đã duyệt không?** | Version bất biến, image digest, checksum baseline, lưu artifact + provenance | CD có căn cứ pin bản phát hành cụ thể | Pipeline sẽ luôn có quyền tải/registry luôn sẵn sàng |

Quy trình xuất bản an toàn cần **kết hợp nhiều lớp**, không chọn một trong ba.

### Hai ví dụ phản chứng

- Kẻ tấn công có thể thay cả file JAR **và file `.sha256`** trên cùng máy chủ. Sau khi tải, hai file vẫn nhất quán nhưng không có bằng chứng nguồn độc lập. Vì vậy checksum phải được đối chiếu với **baseline đáng tin cậy** như digest lưu ở hệ thống CI/attestation được bảo vệ.
- Đội CI ký bằng khóa PGP do họ tự tạo, nhưng người kiểm tra cũng chỉ tải public key từ cùng máy chủ không tin cậy. Chữ ký có thể xác minh thành công trong khi chưa biết khóa có thuộc release team được phép hay không. Cần trust anchor và chính sách định danh/khóa đã phê duyệt từ trước.

## 3. Nexus nằm ở đâu trong chuỗi phát hành?

```mermaid
flowchart LR
    SRC["Git commit + review"] --> BUILD["Build trong CI"]
    BUILD --> TEST["Test + cấu trúc artifact"]
    TEST --> SCAN["SBOM + SCA + license + secret/policy"]
    SCAN --> HASH["Tính SHA-256 + ghi baseline"]
    HASH --> SIGN["Ký artifact / tạo provenance"]
    SIGN --> GATE{"Release gate đạt?"}
    GATE -->|"Không"| REJ["Block, báo lỗi, lưu bằng chứng"]
    GATE -->|"Có"| PUB["Publish lên Nexus hosted"]
    PUB --> GET["Tải bản đã publish qua Nexus"]
    GET --> VERIFY["So sánh digest + chữ ký + tọa độ"]
    VERIFY --> APP{"Đúng bản đã duyệt?"}
    APP -->|"Có"| CD["Deploy bằng version/digest đã khóa"]
    APP -->|"Không"| HOLD["Dừng phát hành, điều tra"]
```

Một số tổ chức cần **publish vào khu vực staging/quarantine trước khi quét**, rồi mới promotion sang release repository. Điều này hợp lệ nếu pipeline rõ ràng, có kiểm soát quyền, không cho CD production đọc bản chưa duyệt và cách promotion được phiên bản/edition Nexus hỗ trợ. Không được suy diễn rằng mọi Nexus đều có nút promotion/copy blob nguyên trạng; quy trình có thể phải thực hiện bằng công cụ release hoặc API tương ứng.

### 3.1. Vai trò của các repository

| Loại Nexus repository | Vai trò trong bài | Hành động thích hợp |
| --- | --- | --- |
| **Maven/npm/Docker hosted** | Nơi nhận và giữ artifact do tổ chức phát hành | CI có quyền publish; runtime/CD có quyền read |
| **Proxy** | Cache dependency hoặc base image của upstream | CI tải dependency qua proxy; không dùng làm đích publish nội bộ |
| **Group** | Endpoint đọc hợp nhất hosted/proxy cùng format | Dev/CI/CD download; thường không phải endpoint upload |
| **Kho staging (nếu được thiết kế)** | Giữ bản chờ phê duyệt ở phạm vi read hạn chế | Không cho production deploy trước khi gate đạt |
| **Kho release** | Giữ version đã duyệt, phục vụ rollback và audit | Hạn chế redeploy/overwrite và cleanup theo retention |

**Không coi tên repository là bằng chứng bảo mật:** một hosted tên `maven-releases` vẫn có thể nhận artifact sai nếu quyền upload, version policy hoặc CI gate cấu hình sai.

## 4. Checksum: xác nhận byte-level integrity

### 4.1. Hash mật mã được dùng như thế nào?

Hàm băm như SHA-256 nhận dữ liệu kích thước bất kỳ và tạo digest cố định. Với cùng bytes, digest phải trùng; chỉ cần một thay đổi rất nhỏ thường làm digest khác đáng kể.

```text
artifact bytes ──SHA-256──> digest 256-bit (64 ký tự hex)
artifact bytes ──SHA-512──> digest 512-bit (128 ký tự hex)
```

**Khuyến nghị:** dùng SHA-256 hoặc SHA-512 cho kiểm tra mới. Maven ecosystem từng sử dụng SHA-1/MD5 sidecar files vì tương thích lịch sử; không coi MD5/SHA-1 là bằng chứng mật mã mạnh chống đối thủ chủ động tạo collision. Việc Nexus có tự tạo/hiển thị checksum nào còn phụ thuộc định dạng repository, phiên bản và API.

### 4.2. Tính checksum trên Linux

Giả sử CI đã build file trong thư mục `target`:

```bash
sha256sum target/orders-api-1.7.3.jar
sha512sum target/orders-api-1.7.3.jar

# Tạo file danh sách digest cho artifact vừa build:
cd target
sha256sum orders-api-1.7.3.jar > orders-api-1.7.3.jar.sha256
sha256sum -c orders-api-1.7.3.jar.sha256
```

Kết quả `sha256sum -c` thành công thường có dòng:

```text
orders-api-1.7.3.jar: OK
```

**Cảnh báo:** file `.sha256` ở trên được tạo bằng artifact **đang nằm trên chính máy kiểm tra**. Nó giúp phát hiện thay đổi so với thời điểm tạo file, nhưng không tạo trust anchor. Sau publish, cần so sánh với digest được **lưu trước khi upload** ở vị trí bằng chứng đáng tin (ví dụ hệ thống CI chỉ đọc, bản ghi release có chữ ký).

### 4.3. Một cách xác minh sau publish

Giả sử CI đã lưu digest SHA-256 đáng tin trong biến `EXPECTED_SHA256` lấy từ bản ghi release được bảo vệ. Tải artifact từ Nexus **hosted** qua TLS:

```bash
set -euo pipefail

curl -fSL \
  --output orders-api-1.7.3.jar \
  "https://nexus.example.internal/repository/maven-releases/com/acme/orders/orders-api/1.7.3/orders-api-1.7.3.jar"

# EXPECTED_SHA256 phải tới từ bản ghi CI đáng tin, không tự sinh từ file vừa tải.
printf '%s  %s\n' "$EXPECTED_SHA256" "orders-api-1.7.3.jar" \
  | sha256sum -c -
```

Đoạn lệnh giả định máy client đã cấu hình quyền read phù hợp (ví dụ token lấy từ credential manager qua file cấu hình curl có quyền hạn chế). **Không đưa username/password vào URL**, và không dùng `curl -k` để bỏ kiểm tra TLS. Path Maven là ví dụ theo tọa độ `com.acme.orders:orders-api:1.7.3`; thay tọa độ thực tế.

Nếu exit code khác 0, **không deploy**. Phân biệt download lỗi với checksum mismatch; không “sửa” giá trị `EXPECTED_SHA256` chỉ để khớp file vừa tải.

### 4.4. Khi checksum có thể thay đổi hợp lệ?

- Bạn build lại cùng source nhưng khác JDK/plugin, timestamp ZIP/JAR, thứ tự entry hoặc môi trường.
- Pipeline sửa bytes sau khi tính checksum (repack, normalize, inject config, ký trực tiếp vào file hoặc nén lại).
- Tên/tag/version bị overwrite ở repository cho phép redeploy.
- Image Docker được xây lại và tạo manifest/layer khác dù Dockerfile không đổi.

Vì vậy **tính checksum trên bytes cuối cùng sẽ phát hành**, sau tất cả thao tác làm thay đổi file, rồi ghi lại digest và publish **chính file đó**. Không dùng build lại sau khi phê duyệt để tạo bản production rồi kỳ vọng checksum vẫn giống hệt nếu build chưa được thiết kế reproducible.

## 5. Chữ ký số: xác thực người hoặc hệ thống phát hành

### 5.1. Chữ ký số khác checksum như thế nào?

Checksum là phép tính công khai trên dữ liệu, ai cũng làm được. Chữ ký dùng **private key** hoặc danh tính ký được cấp phép để chứng minh một thực thể cụ thể đã ký một nội dung; người kiểm tra dùng public key hoặc cơ chế xác minh danh tính tương ứng.

```mermaid
sequenceDiagram
    participant CI as Release pipeline
    participant K as HSM / ký bằng private key
    participant NX as Nexus hosted
    participant CD as Consumer / deployment
    CI->>CI: Tính hash artifact cuối
    CI->>K: Yêu cầu ký artifact/provenance
    K-->>CI: Detached signature
    CI->>NX: Publish artifact + signature/bằng chứng tương ứng
    CD->>NX: Download artifact + signature
    CD->>CD: Xác minh bytes khớp signature
    CD->>CD: Kiểm tra public key/identity được tin cậy
    CD-->>CD: Chỉ chấp nhận khi cả hai đạt
```

**Không thể chỉ nhìn thấy file `.asc` hay trạng thái `Good signature` là đủ:** chương trình phải xác minh khóa ký được trust policy cho phép, key còn hiệu lực/không bị thu hồi theo quy trình, artifact và tọa độ đúng với release dự định.

### 5.2. Detached OpenPGP signature bằng GPG

Ví dụ ký JAR hoàn chỉnh trong môi trường release kiểm soát khóa:

```bash
# CI phải đã có khả năng ký an toàn; không tạo/commit private key vào source.
gpg --batch --armor --detach-sign \
  --output orders-api-1.7.3.jar.asc \
  orders-api-1.7.3.jar

# Xác minh file chữ ký với đúng file được ký.
gpg --verify orders-api-1.7.3.jar.asc orders-api-1.7.3.jar
```

Chữ ký detached không thay đổi bytes của JAR. Public key cần được lấy từ **nguồn định danh độc lập đã duyệt**. Với CI production, ưu tiên signing service/HSM hoặc cơ chế giữ khóa riêng được hỗ trợ thay vì để private key bản rõ trong workspace.

Maven artifact có thể bao gồm **POM và JAR**, nên chính sách có thể yêu cầu ký cả file POM đã publish, JAR và các artifact bổ sung như sources/javadoc. **Chữ ký của JAR không chứng minh POM chưa bị thay đổi** nếu POM không được kiểm tra riêng.

### 5.3. Tích hợp Maven GPG Plugin

Dự án Maven có thể sử dụng `maven-gpg-plugin` để tạo chữ ký cho các artifact được gắn vào project tại giai đoạn `verify`:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-gpg-plugin</artifactId>
      <version>3.2.4</version>
      <executions>
        <execution>
          <id>sign-artifacts</id>
          <phase>verify</phase>
          <goals>
            <goal>sign</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

Trên runner release, `mvn -B clean deploy` (hoặc chạy các lifecycle phase phù hợp) sẽ thực hiện test/package/verify rồi deploy; khi `maven-gpg-plugin` được cấu hình đúng, các signature được gắn vào quá trình deploy. Cần kiểm tra phiên bản plugin/JDK và cơ chế ký non-interactive được tổ chức hỗ trợ. Không hardcode passphrase/private key trong `pom.xml` hoặc `settings.xml` có commit.

**Quan trọng:** việc Maven deploy file `.asc` không tự có nghĩa Nexus đã **bắt buộc xác minh chữ ký khi nhận upload**. Nếu yêu cầu “chỉ được publish bản có chữ ký hợp lệ”, cần gate ở CI và/hoặc sản phẩm/tích hợp thực sự cung cấp cơ chế kiểm định và chặn.

### 5.4. Xử lý khóa ký và luồng xác thực

| Hạng mục | Chính sách tối thiểu |
| --- | --- |
| Tạo/cấp khóa | Có owner, mục đích sử dụng, định danh và phê duyệt |
| Private key | Không commit Git, không đưa vào container image, không log; ưu tiên HSM/KMS/signing service khi phù hợp |
| Public key | Phát hành qua kênh độc lập; kiểm chứng fingerprint với nguồn đã duyệt |
| Định danh người/bot ký | Ánh xạ key hoặc identity sang vai trò release được phép |
| Rotate/revoke | Có quy trình đổi khóa, thông báo, đánh giá ảnh hưởng bản cũ và kiểm tra revocation |
| Audit | Lưu kết quả verify, thời điểm, digest, key fingerprint, commit/build ID |
| Phát hành ngoài tổ chức | Thống nhất public key trust model và yêu cầu của hệ sinh thái đích |

**Lưu ý:** khóa đã hết hạn hiện tại không nhất thiết có nghĩa mọi chữ ký lịch sử đều vô hiệu; cách xác minh phụ thuộc thời điểm ký và chính sách tin cậy. Mỗi tổ chức phải xác định cách chấp nhận chữ ký lịch sử, timestamp và revocation theo hệ thống xác thực mình sử dụng.

## 6. Chữ ký và digest đối với Docker/OCI image

### 6.1. Tag không phải bằng chứng toàn vẹn

`orders-api:1.7.3` là tên/tag có thể trỏ đến một manifest khác sau khi push mới. Một **OCI digest** dạng `sha256:...` tham chiếu nội dung manifest hoặc index cụ thể do registry cung cấp.

```text
nexus.example.internal:5001/orders-api:1.7.3
                       └────────── tag có thể bị thay đổi
nexus.example.internal:5001/orders-api@sha256:<digest>
                       └────────── tham chiếu bằng digest
```

Registry digest giúp kiểm tra **nội dung được định danh**, nhưng không tự xác nhận ai được phép xây dựng hoặc ký image. Với multi-architecture image, cần phân biệt digest của **image index** và digest của **manifest** từng nền tảng.

### 6.2. Build một lần, ghi lại digest sau push

Ví dụ khi đã cấu hình Docker hosted connector đúng và có quyền push:

```bash
docker build -t nexus.example.internal:5001/orders-api:1.7.3 .
docker push nexus.example.internal:5001/orders-api:1.7.3

# Đọc manifest/index từ registry, xác minh digest được publish.
docker buildx imagetools inspect \
  nexus.example.internal:5001/orders-api:1.7.3
```

Lệnh `imagetools inspect` phụ thuộc Docker Buildx đã cài, khả năng kết nối/auth và registry support. Khi pipeline sử dụng `docker buildx build --push`, digest cũng có thể được thu qua metadata file của Buildx. **Lưu digest do registry xác nhận**; đừng giả định local image ID, config digest và pushed manifest digest luôn trùng.

### 6.3. Ký và xác minh image bằng cosign (minh họa)

Khi registry, phiên bản Nexus và công cụ ký hỗ trợ lưu/truy xuất chữ ký OCI theo mô hình đã kiểm chứng:

```bash
# Registry digest đã được pipeline lấy từ kết quả push và xác minh.
IMAGE="nexus.example.internal:5001/orders-api@sha256:<digest-thuc-te>"

# Ví dụ khóa cosign dùng riêng trong môi trường ký được bảo vệ.
cosign sign --key /secure/signing/cosign.key "$IMAGE"

# Consumer xác minh bằng public key do tổ chức phân phối đáng tin cậy.
cosign verify --key /secure/trust/cosign.pub "$IMAGE"
```

`<digest-thuc-te>` là placeholder; các lệnh không thể chạy nguyên trạng. Ở production có thể dùng **keyless OIDC signing** với chính sách xác minh identity/issuer, hoặc signing service khác; cú pháp và yêu cầu identity thay đổi theo phiên bản cosign. **Nexus Repository không mặc nhiên ký hoặc xác minh image cho bạn.**

**Tính tương thích quan trọng:** cách cosign lưu signature/attestation (OCI referrers, tag-based fallback hoặc mô hình cũ) cần tương thích với registry/Nexus edition/version đang dùng. Trước khi áp dụng, kiểm chứng thực tế **push → sign → pull/verify** trên registry staging, bao gồm các thao tác backup, cleanup và promotion; đừng cho phép cleanup xóa signature/attestation đang gắn với digest production.

### 6.4. Bằng chứng bổ sung

- **Provenance/attestation:** build từ commit nào, pipeline nào, builder/runner nào và vật liệu đầu vào nào.
- **SBOM:** danh sách các package/component bên trong image; không chứng minh file an toàn chỉ vì SBOM tồn tại.
- **Vulnerability scan:** tìm lỗ hổng được biết tại thời điểm scan và kết hợp ngưỡng chấp nhận.
- **Signature verification:** xác định bản manifest/digest đã được thực thể đáng tin cậy ký.

CD nên tham chiếu digest đã duyệt, xác minh chữ ký/attestation theo chính sách và ghi lại kết quả; không tự động pull `latest` chỉ vì một image tên đúng dự án.

## 7. Maven: checksum, POM và cấu trúc phát hành

### 7.1. Kiểm tra tọa độ trước publish

Một artifact Maven được xác định bởi:

```text
groupId:artifactId:version[:classifier][:type]
Ví dụ: com.acme.orders:orders-api:1.7.3
Đường dẫn Maven:
com/acme/orders/orders-api/1.7.3/orders-api-1.7.3.jar
```

Trước deploy, kiểm tra POM và output cuối:

- `groupId`, `artifactId`, `version` đúng theo release plan.
- `packaging` phù hợp: `jar`, `pom`, `war` hoặc dạng dự án sử dụng.
- Tọa độ và dependency graph không chứa version không mong muốn.
- `-SNAPSHOT` chỉ vào hosted snapshot; release không dùng chính sách có thể ghi đè tự do.
- File JAR/ZIP mở được và chứa những nội dung cần thiết; không có secret, test fixtures, binary nội bộ không được phép phân phối.

Lệnh kiểm tra ví dụ:

```bash
mvn -B -s settings-ci.xml clean verify

# Kiểm tra archive có thể giải nén và entry không bị lỗi.
unzip -t target/orders-api-1.7.3.jar

# Xem danh sách entry nếu cần rà soát nội dung.
jar tf target/orders-api-1.7.3.jar
```

`unzip` và `jar` là công cụ sẵn có tùy môi trường; `unzip -t` chỉ kiểm tra tính toàn vẹn cấu trúc ZIP/CRC, **không chứng minh JAR được phép phát hành**. Nếu pipeline có multi-module hoặc classifier/sources, cần kiểm tra đúng artifact file thực sự được deploy.

### 7.2. Nexus có thể xuất checksum cho Maven

Trong một số format/version, Nexus cung cấp checksum dưới dạng thuộc tính asset/API hoặc các sidecar `.sha1`/`.md5`/`.sha256`/... theo khả năng của hệ thống. **Không dựa vào sự tồn tại của một extension cụ thể** để kết luận rằng mọi repository đều tự phát hành SHA-256 sidecar.

Quy trình đáng tin:

1. CI tính SHA-256 trên file cuối, ghi digest vào release manifest độc lập.
2. CI ký file (và POM nếu policy yêu cầu), publish bản đầy đủ vào Maven hosted.
3. Client riêng tải lại chính file từ hosted bằng quyền read.
4. So SHA-256 byte-by-byte với manifest CI; xác minh detached signature từ public key được duyệt.
5. Kiểm tra tọa độ, version và metadata thực tế phù hợp release record.
6. Nếu lệch, giữ bản ở trạng thái không được deploy và điều tra.

### 7.3. Parent POM, BOM và dependency nội bộ

Một JAR đúng checksum nhưng POM sai phiên bản dependency có thể làm downstream build sai. Đối với Java, cần kiểm tra:

- `mvn help:effective-pom` hoặc `dependency:tree` cho đúng commit và active profiles.
- Dependency không thuộc nhóm bị cấm (bản chứa lỗ hổng vượt ngưỡng, license không được dùng, snapshot trong release).
- Parent POM/BOM đã khóa version, tải từ nguồn cho phép qua Nexus proxy/group.
- Plugins Maven của build được pin version và tải qua policy endpoint.

**Tính toàn vẹn bản thân JAR không thay thế tính nhất quán của metadata và dependency graph.**

## 8. npm: gói phát hành khác repository cache

### 8.1. Những dữ liệu phải kiểm tra

Với npm hosted, artifact thường là tarball `.tgz` và metadata package/version. Đối với `@acme/ui-kit@2.3.0`, gate nên kiểm tra:

- `package.json` có `name`, `version`, `files`, `main`/`exports`/`types` đúng hợp đồng.
- Tarball chứa đúng file build, README, license, declaration và assets cần xuất bản; **không chứa `.env`, khóa, test secrets hoặc private source không được phép**.
- Dependencies và peerDependencies đáp ứng chính sách; không khai báo version `*` hoặc dist-tag không kiểm soát cho release quan trọng nếu team cấm.
- Tarball có thể cài vào project sạch qua Nexus npm group.
- `integrity` trong lockfile/metadata phù hợp artifact tải về và cấu hình registry của client.

### 8.2. Kiểm tra trước publish

```bash
npm ci
npm test
npm run build

# Xem nội dung sẽ đóng gói; kiểm tra scripts có thể chạy khi pack/publish.
npm pack --dry-run --json
```

**Không giả định `npm pack --dry-run` là thao tác vô hại tuyệt đối:** lifecycle scripts có thể chạy tùy npm/package; CI cần môi trường cô lập, secret scope tối thiểu và review scripts khi xử lý package không tin cậy.

Có thể tạo tarball thử để phân tích checksum:

```bash
# Chạy trong workspace test/lab có quyền ghi.
mkdir -p ./release-candidates
npm pack --pack-destination ./release-candidates
sha256sum ./release-candidates/*.tgz
```

Chỉ dùng wildcard khi thư mục có đúng package đang kiểm tra. Nếu đóng gói lại sau khi ký/xét duyệt, tarball mới có thể thay đổi bytes; **dùng chính candidate đã duyệt** hoặc có bằng chứng tương đương để publish.

### 8.3. npm integrity là gì?

`package-lock.json` có thể chứa trường `integrity` dạng Subresource Integrity, thường thấy `sha512-...` (digest mã hóa base64). Khi `npm ci`/`npm install` lấy tarball, npm có thể so dữ liệu với checksum được ghi nhận và báo lỗi như `EINTEGRITY` nếu khác.

Ví dụ định dạng rút gọn:

```json
{
  "packages": {
    "node_modules/@acme/ui-kit": {
      "version": "2.3.0",
      "resolved": "https://nexus.example.internal/repository/npm-group/@acme/ui-kit/-/ui-kit-2.3.0.tgz",
      "integrity": "sha512-<digest-base64>"
    }
  }
}
```

Đây là **mẫu minh họa**, không phải lockfile có checksum hợp lệ. `integrity` giúp phát hiện thay đổi bytes so với lockfile, nhưng lockfile hoặc đường tham chiếu bị sửa bởi đối thủ cũng có thể phá trust. Cần review/protect lockfile và xác định registry nguồn; package metadata/tarball có thể có yêu cầu rewrite URL qua Nexus.

**npm provenance/signature** phụ thuộc registry, CLI và dịch vụ publishing. Không mặc định npm hosted của mọi phiên bản Nexus chấp nhận hoặc xác minh provenance theo cơ chế của npmjs.com. Nếu dự án yêu cầu attestation, hãy kiểm thử khả năng lưu/khôi phục của registry được chọn và áp gate ngoài phù hợp.

### 8.4. Publish và xác minh lại

Trong CI, cấu hình `publishConfig.registry` hoặc lệnh `npm publish --registry` để **publish đến npm hosted**, với token scope chỉ có quyền publish. Sau publish:

1. Kiểm tra đúng `name@version` hiện trên npm hosted.
2. Tải từ Nexus npm group/hosted ở consumer độc lập, cài bằng lockfile được duyệt.
3. Xác minh package nội dung cần thiết, integration test, digest/integrity và metadata.
4. Giữ version đã phát hành bất biến theo policy; không sửa cùng `version` để che lỗi đã xuất bản.

## 9. Kiểm tra nội dung theo yêu cầu dự án

### 9.1. Yêu cầu dự án là gì?

“Một artifact đã được build” không đồng nghĩa “đủ điều kiện phát hành”. Nên có **release acceptance criteria** được ghi thành policy có version, owner và cách kiểm chứng.

| Nhóm | Câu hỏi cần trả lời | Bằng chứng tối thiểu | Độ nghiêm trọng ví dụ |
| --- | --- | --- | --- |
| **Metadata** | Tọa độ/version/namespace/format đúng? | POM, package.json, image config, release manifest | Chặn |
| **Tính toàn vẹn** | Bytes cuối khớp baseline? | SHA-256 hoặc digest từ CI, download từ Nexus và so khớp | Chặn |
| **Chữ ký/nguồn gốc** | Người/bot ký được ủy quyền? | Verify result, key fingerprint hoặc OIDC identity | Chặn |
| **Kiểm thử** | Unit/integration/contract tests đạt? | CI test reports gắn commit/build | Chặn |
| **SBOM** | Thành phần và phụ thuộc được liệt kê? | CycloneDX hoặc SPDX được sinh từ build/image thực | Chặn hoặc cảnh báo theo policy |
| **Lỗ hổng** | Có CVE vượt mức chấp nhận không? | SCA scan, severity, exploitability, exception có hạn | Chặn theo policy |
| **Giấy phép** | Các dependency có license bị cấm/hạn chế không? | License report, danh sách allow/deny, review | Chặn theo policy |
| **Bí mật** | Có token/key/password bị đóng gói nhầm không? | Secret scan, quy tắc chặn và kiểm tra file contents | Chặn |
| **Nội dung** | Có file bắt buộc/bị cấm? | JAR entries, npm tarball list, image paths/layers | Chặn hoặc cảnh báo |
| **Provenance** | Có căn cứ code/commit, builder và pipeline? | Attestation, artifact digest, workflow identity | Chặn cho môi trường nghiêm ngặt |
| **Khả năng rollback** | Có thể tải lại bản release? | Immutable version/digest, retention, restore/test pull | Chặn release nếu thiếu |

Một số tổ chức còn yêu cầu tiêu chuẩn nội bộ: API compatibility, schema migration, size budget, performance baseline, FIPS/compliance, dữ liệu được phép nhúng, container chạy non-root, runtime EOL và danh sách base image được duyệt.

### 9.2. Ví dụ chính sách phát hành có thể kiểm toán

```yaml
# Ví dụ khái niệm: release-policy.yml, không phải config Nexus mặc định.
policyVersion: 1
owner: team-platform-security
scope:
  formats: [maven, npm, docker]
  environment: production
checks:
  checksum:
    algorithm: sha256
    baselineSource: protected-ci-release-record
    required: true
  signature:
    required: true
    trustedIdentities:
      - release-bot@example.internal
  sbom:
    required: true
    acceptedFormats: [CycloneDX, SPDX]
  vulnerability:
    threshold: high
    exceptionRequiresOwner: true
    exceptionRequiresExpiry: true
  license:
    deny: [UNAPPROVED_LICENSE]
  secretScan:
    required: true
  tests:
    required: [unit, integration]
release:
  immutableVersion: true
  postPublishReadback: true
  retainForRollback: true
```

Đây là **định dạng minh họa cho acceptance criteria**, không phải file mà Nexus đọc trực tiếp. Muốn thực thi phải có CI job, policy engine hoặc dịch vụ phù hợp thực hiện kiểm tra rồi trả **pass/fail với bằng chứng**. Tránh biến YAML thành “tài liệu tượng trưng” không được pipeline chạy.

### 9.3. Kiểm tra cấu trúc không thay thế kiểm tra bảo mật

- `unzip -t` cho JAR hoặc kiểm tra mở được `.tgz` chỉ phát hiện lỗi cấu trúc/CRC, không xác nhận source code an toàn.
- Secret scanning có thể bỏ sót secret encode hoặc mới phát sinh; bổ sung code review và quản lý secret.
- SCA phụ thuộc dữ liệu CVE, SBOM và phiên bản database tại thời điểm scan; cần cơ chế re-scan sau phát hành khi có CVE mới.
- Chữ ký xác minh chủ thể ký, không khẳng định tất cả nội dung do chủ thể đó tạo ra đã được review.
- Kiểm tra license cần chính sách phân loại phù hợp mục đích thương mại/distribution, không dựa hoàn toàn vào metadata tự khai báo của package.

## 10. SBOM và provenance trong quy trình xuất bản

### 10.1. SBOM là gì?

**Software Bill of Materials** mô tả các thành phần phần mềm và dependency có trong sản phẩm, thường theo CycloneDX hoặc SPDX. Có thể sinh SBOM từ Maven/Gradle/npm dependency graph và/hoặc từ container image cuối.

Với dịch vụ Java được đóng gói trong Docker image:

1. Sinh SBOM cho ứng dụng từ dependency graph.
2. Sinh hoặc kiểm tra SBOM cho **image cuối**, bao gồm cả OS packages/runtime bên trong base image.
3. Liên kết SBOM tới **artifact digest/commit/release version**.
4. Lưu hoặc công bố SBOM theo chính sách (artifact riêng, attestation hoặc hệ thống governance).
5. Đảm bảo consumer/CD lấy đúng SBOM của digest được deploy.

SBOM chỉ hữu ích khi đúng artifact. Một `sbom.json` không có liên kết tới digest có thể bị nhầm với build khác.

### 10.2. Provenance khác SBOM thế nào?

| Bằng chứng | Trả lời | Ví dụ |
| --- | --- | --- |
| SHA-256/digest | Bytes nào? | Digest file JAR hoặc OCI manifest |
| Chữ ký | Chủ thể ký nào? | Key fingerprint/cosign identity |
| SBOM | Bao gồm những component nào? | Danh sách package + versions |
| Provenance | Được tạo như thế nào, từ đâu? | Git commit, builder ID, workflow, materials |
| Kết quả kiểm thử/scan | Đã qua những kiểm tra gì? | CI run ID, SCA report, timestamp |
| Approval record | Ai phê duyệt release và phạm vi nào? | Release ticket/owner, thời gian, ngoại lệ |

Provenance theo các tiêu chuẩn như SLSA hoặc in-toto có thể giúp xây dựng chuỗi bằng chứng ký từ source đến artifact. Nhưng **provenance do pipeline tự khai báo mà không có cơ chế xác thực nguồn phát sinh** không đủ chống một pipeline hoặc runner bị chiếm quyền. Trust model và bảo vệ builder/CI là một phần của thiết kế.

### 10.3. Gắn bằng chứng với artifact

Một release manifest mẫu:

```json
{
  "service": "orders-api",
  "version": "1.7.3",
  "gitCommit": "<full-commit-sha>",
  "ciRunId": "<build-run-id>",
  "artifacts": [
    {
      "type": "maven-jar",
      "coordinates": "com.acme.orders:orders-api:1.7.3",
      "sha256": "<64-hex-characters>"
    },
    {
      "type": "oci-image",
      "ref": "nexus.example.internal:5001/orders-api@sha256:<digest>"
    }
  ],
  "sbomRef": "<uri-or-artifact-reference>",
  "signatureVerification": "passed",
  "policyVersion": 1
}
```

Placeholder trong mẫu không phải checksum/digest/commit thật. Bản release manifest cần được bảo vệ khỏi sửa trái phép; có thể ký manifest hoặc gắn vào attestation tùy kiến trúc. **Không nên phát hành chỉ vì file manifest tự khai là `passed`**; gate phải đối chiếu bằng chứng kiểm tra thực tế.

## 11. Nơi thực thi các gate trong CI/CD

### 11.1. Cổng trước khi publish

Được dùng để tránh ghi artifact không được phép vào hosted release:

1. Checkout commit đã được review và xác thực nguồn.
2. Build trong môi trường có version JDK/Node/Docker/Gradle được pin.
3. Chạy test và tạo artifact ứng viên duy nhất.
4. Kiểm tra cấu trúc, metadata, secret và nội dung.
5. Sinh SBOM và chạy SCA/license/malware scan theo chính sách.
6. Tính SHA-256/digest của **bytes cuối** và lưu baseline vào hệ thống release record được bảo vệ.
7. Ký artifact/manifest bằng identity được cấp quyền; xác minh chữ ký ngay trên ứng viên.
8. Nếu bất kỳ điều kiện bắt buộc nào thất bại, **không publish vào release hosted**.

**Tránh lỗi thứ tự:** nếu tạo JAR, tính checksum, sau đó chạy một bước thêm file vào JAR, checksum cũ không còn là baseline của file được publish. Nếu dùng detached signature, ký và verify trên file cuối, không tạo lại artifact từ đầu sau khi ký.

### 11.2. Cổng sau publish

Dù gate trước publish thành công, cần kiểm tra **bytes thực sự mà consumer tải được từ Nexus**:

1. CI publish tới hosted (hoặc staging có quyền read hạn chế).
2. Tải lại bằng **đường dẫn/read identity của consumer**, không chỉ kiểm tra lệnh upload exit code 0.
3. So SHA-256 với baseline CI đã lưu; xác minh signature và trust policy nếu policy yêu cầu.
4. Kiểm tra tọa độ package/version, metadata và hình thức artifact (POM/JAR, npm tarball, OCI manifest).
5. Nếu đạt, phát hành bản ghi approval và CD chỉ dùng tọa độ/digest đã duyệt.
6. Nếu lệch, **dừng rollout**, đặt release vào trạng thái điều tra; không overwrite âm thầm cùng version.

Khi download từ **group** thay vì hosted, lưu ý nhóm repository có thể gồm nhiều member. Nếu cùng tọa độ xuất hiện ở hai member, content trả về có thể không phải artifact bạn vừa publish. Cần xác minh **đúng hosted/nguồn** trong kiểm tra post-publish hoặc thiết kế group không mơ hồ.

### 11.3. Cổng ở phía consumer/CD

Mức kiểm soát cao hơn yêu cầu CD xác minh lại digest/signature thay vì chỉ tin trạng thái `approved` từ CI. Với Docker, deploy theo OCI digest; với Maven/npm, khóa version và integrity/hash. Tổ chức có thể dùng admission policy, signature verification ở deploy job hoặc software supply-chain controller tùy nền tảng.

**Điểm phân trách nhiệm:** CI “được phép publish” khác CD “được phép deploy production”. Nên tách identity, quyền Nexus và bằng chứng phê duyệt giữa hai hành động.

## 12. Ví dụ pipeline Maven kiểm tra trước/sau publish

Đây là **pseudo pipeline ở mức shell** để diễn giải trình tự; các lệnh quét/ký có thể thay bằng công cụ chính thức của tổ chức. Các biến bí mật được CI truyền vào process từ secret manager.

### 12.1. Các bước tiền đề

```bash
# Ví dụ chạy trong source checkout của release 1.7.3.
mvn -B -s settings-ci.xml clean verify

# Kiểm tra chính file được build.
unzip -t target/orders-api-1.7.3.jar

# Ghi checksum ứng viên; lưu record này bên ngoài workspace.
sha256sum target/orders-api-1.7.3.jar
```

Một gate thực tế còn cần scan và SBOM, ví dụ qua công cụ của tổ chức:

```text
[quality-gate] test-report: PASS
[quality-gate] artifact-structure: PASS
[quality-gate] secret-scan: PASS
[quality-gate] SBOM generation + schema validation: PASS
[quality-gate] SCA/license policy: PASS
[quality-gate] signature verification: PASS
[quality-gate] release policy: APPROVED
```

Đây là **ví dụ output mong đợi**, không phải output của Nexus hay một công cụ cụ thể. Mỗi PASS phải được tạo từ công cụ/kiểm tra thực tế, lưu report và liên kết tới build run/digest.

### 12.2. Publish

Trong `pom.xml`:

```xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.internal/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.internal/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Trong `settings-ci.xml` của CI, account `nexus-releases` phải có quyền deploy; credential lấy từ secrets. Bật `maven-gpg-plugin` như mục 5.3 nếu chính sách yêu cầu ký Maven artifacts.

```bash
mvn -B -s settings-ci.xml deploy
```

Nếu Maven project và plugin config đã ràng buộc đầy đủ vào lifecycle, lệnh `deploy` có thể chạy các phase cần thiết theo thứ tự. **Tránh build lại hai lần không kiểm soát**: với pipeline dùng các job tách biệt, truyền cùng một immutable build output và bằng chứng từ job build sang job publish, hoặc thiết kế reproducible build/attestation có kiểm tra digest. Đừng ngầm cho rằng file JAR được tạo ở lần `verify` trước chắc chắn giống artifact sinh lại trong lần `deploy` sau.

### 12.3. Đọc lại và verify

```bash
# Job kiểm định sau publish nên dùng read-only credential riêng.
curl -fSL --output released.jar \
  "https://nexus.example.internal/repository/maven-releases/com/acme/orders/orders-api/1.7.3/orders-api-1.7.3.jar"

# Biến này phải được CI cung cấp từ artifact record đáng tin.
printf '%s  %s\n' "$EXPECTED_SHA256" "released.jar" | sha256sum -c -
```

Nếu cần GPG verification, tải file chữ ký `.asc` tương ứng từ hosted với URL chính xác rồi thực hiện `gpg --verify <signature> released.jar`. Public key của signer phải được kiểm chứng qua nguồn độc lập. Sau đó mới đánh dấu `release approved` cho CD.

### 12.4. Tại sao không chỉ dựa vào HTTP 201?

Upload trả `201`/`204` hay build báo `BUILD SUCCESS` chủ yếu cho biết giao dịch đã thành công theo giao thức; nó không chứng minh:

- Content có đúng bản đã test;
- Metadata/POM chính xác;
- Signature/key được tổ chức tin cậy;
- Có thể tải lại artifact qua endpoint production;
- Dependencies, license, SBOM và vulnerability gate đã đạt.

Cổng hậu kiểm là một cách giảm rủi ro lỗi đường publish, nhầm repository, ghi lại nội dung hoặc lỗi cache/quyền và hỗ trợ audit.

## 13. Bảo mật thông tin và quyền trong quy trình

Một quy trình có checksum/chữ ký tốt vẫn có thể bị tấn công nếu CI dùng quyền quá rộng hoặc khóa ký bị lộ.

| Vai trò | Quyền nên có | Không nên có nếu không cần |
| --- | --- | --- |
| **Builder CI** | Đọc dependency qua Nexus group/proxy, ghi output vào workspace/bucket build | Quyền sửa hosted release hoặc quản trị Nexus |
| **Scanner/policy job** | Đọc artifact/SBOM, ghi scan report, đề xuất pass/fail | Quyền ghi đè artifact release |
| **Signing job** | Đọc đúng digest ứng viên, gọi signing service | Export private key hoặc dùng account admin Nexus |
| **Publisher CI** | Deploy vào một hosted cụ thể sau approval | Upload vào mọi hosted, sửa role/blob/cleanup |
| **Verifier job** | Read-only từ hosted/group cần kiểm tra, truy cập public key/trust policy | Xóa/redeploy artifact |
| **CD consumer** | Chỉ đọc artifact/digest đã duyệt | Publish/redeploy hoặc approve tự động |
| **Admin Nexus** | Quản lý repository/roles/retention theo change process | Trực tiếp sửa bytes/blob hoặc bypass audit |

**Secret không được đưa vào URL query, code sample thật, log debug hoặc release manifest công khai.** Không tạo private key trong image build dùng chung với jobs không tin cậy. Khi dùng cloud signing/KMS hoặc OIDC, cần kiểm tra audience/issuer/subject policy, lifetime và quyền của identity.

### Nếu có ngoại lệ bảo mật

Trường hợp một dependency có CVE nhưng được phê duyệt tạm thời:

1. Lưu rõ CVE/component/version và lý do business/technical.
2. Chỉ định owner phê duyệt và ngày hết hạn.
3. Áp dụng phạm vi ngoại lệ nhỏ nhất; không tắt toàn bộ scanner.
4. Tạo ticket remediation và re-scan khi dữ liệu CVE/giải pháp thay đổi.
5. Gắn ngoại lệ vào đúng release manifest và policy version.

**Exception không làm artifact “sạch”**; nó chỉ phản ánh quyết định chấp nhận rủi ro có kiểm soát.

## 14. Lỗi thường gặp và hướng điều tra

| Triệu chứng | Lớp có thể sai | Kiểm tra đầu tiên | Hành động phù hợp |
| --- | --- | --- | --- |
| SHA-256 tải từ Nexus khác baseline CI | Nội dung thay đổi, nhầm repo/version, build lại, lỗi truyền tải | Tọa độ, URL, digest trước upload, file tải lại | Dừng deploy; không cập nhật baseline theo file sai |
| `sha256sum -c` báo `FAILED` nhưng HTTP 200 | Bytes không khớp | So file size, expected baseline, URL, caching/group | Kiểm tra host & group, artifact gốc; không overwrite |
| `gpg: BAD signature` | File/signature không khớp | Có ký đúng file cuối không, POM vs JAR, encoding | Quay lại ứng viên đã ký, điều tra mutation |
| `gpg: Good signature` nhưng key không được tin | Trust anchor thiếu | Fingerprint, cấp quyền ký, revocation/expiry policy | Không approve tới khi xác minh identity |
| GPG không tìm public key | Keyring/trust distribution | Key ID/fingerprint, nơi lấy khóa đáng tin | Import từ kênh đã duyệt, xác minh fingerprint |
| Maven có JAR nhưng thiếu `.asc` | Chưa chạy GPG plugin đúng lifecycle hoặc signature chưa deploy | POM execution/config, job ký, hosted browse | Bổ sung ký và publish đúng artifact set |
| npm báo `EINTEGRITY` | Tarball khác lockfile integrity | Lockfile/resolved, registry metadata, artifact bị repack | Dừng phát hành, kiểm tra nguồn, lockfile protection |
| Docker tag đổi digest sau publish | Tag bị overwrite, manifest/index thay đổi | Registry digest, permission policy, multi-arch | Pin digest và điều tra quyền/redeployment |
| `cosign verify` báo không thấy signature | Registry không lưu/referrer không tương thích, sign nhầm digest | Digest chính xác, cosign version, Nexus support | Kiểm thử sign/pull/verify ở staging |
| SBOM thiếu gói OS trong image | Scan chỉ source/Java dependency graph | Scan thực tế final image, OS layer, runtime | Sinh SBOM cho phạm vi phù hợp |
| Scanner báo CVE mới sau release | Vulnerability DB cập nhật | Ngày scan, policy, artifact digest | Re-scan, tạo incident/remediation |
| `403 Forbidden` khi upload hosted | Credential/quyền publish, redeploy policy, policy gate | CI principal, repository format/version, logs | Cấp quyền tối thiểu đúng đích; không disable bảo mật |
| `401 Unauthorized` khi tải lại | Verifier thiếu read privilege | URL, token scope, auth realm | Dùng read identity đúng, không cho verifier quyền admin |
| Upload thành công nhưng không tải qua group | Group thiếu hosted member, thứ tự trùng tọa độ, cache | Browse hosted/group, member order | Sửa kiến trúc group, verify đúng hosted |
| Build package chứa `.env` | Packaging allowlist, secret scan thiếu | `npm pack --dry-run`, JAR contents, image layers | Dừng publish, rotate secret đã lộ và làm bản mới |
| Artifact không còn khi rollback | Cleanup quá ngắn, snapshot retention, hosted bị xóa | Release manifest, Nexus task log, backup | Điều chỉnh retention và restore theo quy trình |
| CI `PASS` nhưng report không khớp release | Scan nhầm candidate/build run | CI artifact ID, digest trong report | Gắn tất cả report với digest và build identity |

### Khi điều tra, tránh các thao tác sau

- **Không xóa/sửa trực tiếp thư mục `blobs`, database hoặc checksum metadata** trong Nexus để làm file khớp.
- **Không dùng `curl -k` hoặc tắt GPG verify** vì báo lỗi; đây là cơ chế bảo vệ chủ động.
- **Không ghi đè cùng version release** chỉ vì cần sửa một file; phát hành version mới hoặc sử dụng quy trình sửa sai có audit.
- **Không import khóa public bất kỳ rồi tự động coi là tin cậy**.
- **Không xóa cache của mọi CI runner** khi chỉ một artifact bị lỗi; kiểm tra theo tọa độ và digest.
- **Không công bố SBOM/scan report nhạy cảm ra ngoài** nếu chứa thông tin nội bộ không được phép; giới hạn quyền đọc đúng nhóm.

## 15. Bài thực hành: kiểm tra phát hành Maven vào Nexus

### Điều kiện lab

- Có Nexus Repository 3 với Maven hosted `maven-releases` và Maven group `maven-public`; có một tài khoản publish và một tài khoản read riêng.
- Có một project Maven thử nghiệm tạo JAR `com.acme.lab:checksum-demo:1.0.0`, không dùng dữ liệu sản xuất.
- Có JDK, Maven, `sha256sum`, `gpg`, `curl` trong môi trường lab.
- Có public key đã đối chiếu fingerprint của nhóm release, và private key chỉ trong signing environment được phép.
- Các URL `nexus.example.internal` là placeholder; phải thay bằng hostname thật có TLS hợp lệ.

### Phần A — Build và xác minh cấu trúc

1. Chạy `mvn -B clean verify` với settings và repository nội bộ.
2. Kiểm tra JAR/ZIP bằng `unzip -t` hoặc `jar tf`.
3. Kiểm tra POM đã được build: groupId, artifactId, version, dependencies, không nhầm `-SNAPSHOT`.
4. Ghi CI run ID, Git commit và toolchain; kiểm tra không còn secret trong package.
5. Tạo SHA-256 trên JAR cuối cùng, lưu vào release record ngoài workspace kiểm tra.

### Phần B — Ký và kiểm tra trust

1. Dùng signing identity lab để tạo detached `.asc` trên JAR.
2. Xác minh `gpg --verify` với đúng JAR trước upload.
3. Kiểm tra fingerprint public key với danh sách signer được phê duyệt.
4. Cố ý thay một byte của **bản sao JAR trong thư mục test** rồi thử verify lại; quan sát BAD signature/checksum mismatch. Không chỉnh bản chuẩn đã được duyệt.
5. Trả lời: Vì sao người kiểm tra phải kiểm chứng fingerprint trước khi chấp nhận kết quả `Good signature`?

### Phần C — Gate nội dung

Thiết kế bản ghi kiểm tra:

| Gate | Bằng chứng phải có | Kết quả |
| --- | --- | --- |
| Tên và version đúng | POM, build metadata | Điền khi thực hành |
| JAR hợp lệ | `unzip -t` và kiểm tra entry | Điền |
| SHA-256 baseline | Digest từ build cuối | Điền |
| Chữ ký | Verify + trusted signer fingerprint | Điền |
| Unit/integration tests | Test report gắn commit/run ID | Điền |
| SBOM | File CycloneDX/SPDX cho artifact | Điền |
| Policy CVE/license/secret | Scanner report hoặc phương thức được lab chọn | Điền |
| Artifact không bị viết lại | So checksum trước/sau publish | Điền |

Nếu chưa có scanner/SBOM tooling trong lab, ghi **NOT CONFIGURED** và giải thích gate production cần công cụ nào; không tự đánh dấu `PASS` khi chưa chạy.

### Phần D — Publish và readback

1. Publish qua Maven `distributionManagement` vào `maven-releases` với account deploy lab.
2. Tải lại JAR bằng account read qua hosted URL.
3. Tải lại chữ ký nếu publish qua Maven GPG plugin đã gắn vào release.
4. So digest của file tải về với release record **trước upload**.
5. Xác minh GPG signature và fingerprint; kiểm tra tọa độ/version và thử resolve từ `maven-public`.
6. Nếu mọi điều kiện đạt, tạo bản ghi `approved`; nếu không, dừng và điều tra theo bảng lỗi.

### Phần E — Mô phỏng sai lệch an toàn

Tạo bản sao local khác bytes hoặc bản ký bằng key lab không nằm trong trust policy; thực hiện verify trên **bản sao**, không upload đè hosted release. Quan sát sự khác biệt giữa:

- **Checksum mismatch**: bytes đổi.
- **Signature mismatch**: chữ ký không khớp bytes.
- **Signature đúng nhưng untrusted**: signer không được chính sách cho phép.
- **Checksum/signature đạt nhưng policy fail**: nội dung có file cấm hoặc thiếu SBOM.

Mô tả cách CI phải dừng ở mỗi gate và nơi lưu bằng chứng.

## 16. Tình huống áp dụng

### Tình huống 1: Maven deploy thành công nhưng bản sản xuất khác bản đã kiểm thử

Pipeline chạy test trên JAR của build A, sau đó job publish xây lại JAR build B cùng version. Do timestamp và build environment khác, SHA-256 của A và B khác nhau.

**Cách xử lý:** gate phải gắn kết quả kiểm thử với **artifact digest cụ thể**. Truyền immutable output từ job A sang job publish thay vì rebuild, hoặc áp reproducible builds + verify digest có căn cứ. Nếu digest post-publish không khớp baseline đã duyệt, dừng phát hành dù cả hai JAR có cùng tọa độ Maven.

### Tình huống 2: Chữ ký GPG đúng nhưng signer không được cấp quyền

Một nhà thầu ký `payments-sdk.jar` bằng khóa riêng và gửi kèm public key. CI chạy `gpg --verify` báo signature hợp lệ nhưng key fingerprint chưa nằm trong danh sách release signers.

**Cách xử lý:** không approve. Yêu cầu bằng chứng danh tính và quyền ký được xác minh qua kênh độc lập. Ký hợp lệ về toán học không tự chứng minh tổ chức đã phê duyệt chủ thể.

### Tình huống 3: npm lockfile báo EINTEGRITY sau khi publish

Team UI phát hành `@acme/ui-kit@2.3.0`, sau đó đóng gói lại cùng version, vô tình bổ sung file build timestamp và publish/rewrite ở môi trường cho phép. Consumer cài bằng lockfile cũ báo `EINTEGRITY`.

**Cách xử lý:** kiểm tra tarball bytes với integrity của release đã duyệt, xác định registry nào đang trả dữ liệu, không làm lại lockfile để che mismatch. Phát hành version mới và bảo vệ immutable release; cần làm rõ release nào được quyền sử dụng.

### Tình huống 4: Docker image đã ký nhưng CD deploy theo tag `latest`

CI ký digest A của `orders-api:1.7.3`. Sau đó tag `latest` chuyển sang digest B chưa được duyệt. CD chỉ pull `latest` và tin rằng “project có signature” là đủ.

**Cách xử lý:** CD phải pin và xác minh digest **đúng bản sẽ triển khai**, kiểm tra chữ ký cho digest đó với policy signer/identity phù hợp. Sự tồn tại của chữ ký cho A không chấp thuận B.

### Tình huống 5: SBOM hợp lệ nhưng không bao gồm base image

Release Java dịch vụ kèm SBOM từ Maven dependency tree. Image cuối xây trên base image có gói hệ điều hành chứa CVE critical, nhưng SBOM không liệt kê.

**Cách xử lý:** định nghĩa phạm vi scan rõ: application artifact và **final container image**, sinh SBOM/scan phù hợp từng phạm vi, gắn cả hai với digest release. SBOM đầy đủ cấu trúc không đồng nghĩa đầy đủ thành phần của sản phẩm triển khai.

### Tình huống 6: Blob cleanup xóa bản release cần rollback

Team định retention cho hosted release chỉ 14 ngày vì muốn tiết kiệm disk. Một bản production 30 ngày tuổi bị xóa khỏi Nexus; CD không tải lại được sau khi phát hiện lỗi mới.

**Cách xử lý:** retention release phải căn cứ thời gian rollback, compliance và hoạt động thực tế, không theo tối ưu disk đơn lẻ. Backup/restore và phân loại release được bảo vệ phải là một phần chính sách, cùng kiểm tra khả năng tải lại bằng digest/version.

## 17. Checklist để phát hành artifact an toàn

- [ ] Đã xác định artifact cuối chính xác: Maven coordinates, npm name/version hoặc OCI digest.
- [ ] Đã chạy unit/integration/contract tests và gắn kết quả với commit, toolchain và build run.
- [ ] Artifact/JAR/npm tarball/image kiểm tra cấu trúc và file nội dung; không chứa secret hoặc asset bị cấm.
- [ ] SHA-256/SHA-512 được tính từ **bytes cuối** và lưu trong release record độc lập được bảo vệ.
- [ ] Có chữ ký/attestation theo chính sách; verification gồm **bytes đúng** và **signer/key/identity đáng tin**.
- [ ] Với Maven, các artifact cần ký (JAR/POM và artifact bổ sung) có đủ signature; không giả định Nexus tự enforce.
- [ ] Với npm, xem pack contents, package metadata, lockfile/integrity; kiểm chứng registry support nếu cần provenance.
- [ ] Với Docker, ghi digest registry, kiểm tra cosign/OCI signature compatibility và pin bản được deploy.
- [ ] SBOM và SCA/license/secret/malware scan đã chạy theo phạm vi và version policy được duyệt.
- [ ] Nếu có waiver/exception, ghi owner, phạm vi, lý do và expiry.
- [ ] Tài khoản build, scanner, signer, publisher, verifier, CD có quyền tối thiểu tách biệt.
- [ ] Artifact publish vào **hosted đúng format**, không nhầm proxy hoặc group.
- [ ] Đã tải lại từ Nexus với read-only identity và **so digest/chữ ký** với baseline trước upload.
- [ ] Có bằng chứng release, commit/build, policy version, scan, signer fingerprint và approval có thể audit.
- [ ] Release version/digest được bảo vệ khỏi overwrite/redeploy trái chính sách.
- [ ] Có retention và backup/restore cho bản cần rollback; CD chỉ dùng artifact được phê duyệt.
- [ ] Khi gate fail, pipeline **dừng** và giữ bằng chứng; không tự sửa checksum hay vô hiệu hóa TLS/signature.
- [ ] Các tác vụ kiểm tra có lịch re-scan sau khi CVE/giấy phép/policy thay đổi.

## 18. Tài liệu tham khảo

Nên đối chiếu với phiên bản Nexus, Maven, npm, Docker/OCI và công cụ signing đang dùng:

1. [Sonatype Nexus Repository — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): hosted/proxy/group Maven và publishing.
2. [Sonatype Nexus Repository — Repository Management](https://help.sonatype.com/en/repository-management.html): repository, quyền, trạng thái và quản lý artifact.
3. [Sonatype Nexus Repository — Security](https://help.sonatype.com/en/security.html): quyền truy cập, cấu hình an ninh và các cơ chế quản trị.
4. [Apache Maven GPG Plugin](https://maven.apache.org/plugins/maven-gpg-plugin/): tạo detached signature cho Maven publications.
5. [GNU Privacy Guard Manual](https://www.gnupg.org/documentation/manuals/gnupg/): tạo, xác minh và quản lý khóa OpenPGP.
6. [npm CLI — npm pack](https://docs.npmjs.com/cli/v10/commands/npm-pack) và [npm ci](https://docs.npmjs.com/cli/v10/commands/npm-ci): nội dung tarball, lockfile và integrity.
7. [OCI Image Specification](https://github.com/opencontainers/image-spec): image manifest, digest và nội dung image.
8. [Sigstore cosign](https://docs.sigstore.dev/cosign/): ký và xác minh OCI artifact/image theo key/keyless workflows.
9. [CycloneDX Specification](https://cyclonedx.org/specification/), [SPDX](https://spdx.dev/): định dạng SBOM.
10. [SLSA](https://slsa.dev/), [in-toto](https://in-toto.io/): provenance và supply-chain attestations.

## 19. Kết luận

Kiểm tra một artifact trước phát hành không dừng ở việc có file `.sha256` hoặc `.asc`. **Checksum** xác nhận bytes so với một baseline; **chữ ký** gắn dữ liệu với signer/identity đáng tin; **kiểm tra nội dung và chính sách** xác định bản đó có được phép đi tiếp hay không. Những điều kiện này cần cùng áp dụng trên **đúng artifact digest**, kèm kết quả kiểm thử, SBOM, scanning và bằng chứng phê duyệt.

Trong chuỗi build và release sử dụng Nexus Repository, quy tắc vận hành là: **build once, verify, sign, publish to hosted, download again, verify again, then deploy the approved version/digest**. Nhờ vậy đội DevOps có thể phát hiện sai lệch bytes, lỗi publish, artifact không đáp ứng yêu cầu dự án và các rủi ro cung ứng phần mềm trước khi chúng đi vào production.
