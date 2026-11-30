# Liên kết artifact với nguồn, kết quả build và danh mục thành phần phần mềm

## 1. Vì sao cần liên kết nguồn với artifact đã phát hành?

Một thư viện JVM trên Maven Central được nhận diện bằng tọa độ Maven:

~~~text
com.example:telemetry-core:1.5.0
~~~

GAV cho biết nhóm, tên và version của component. Nhưng khi cần điều tra một lỗ hổng, xác minh nguồn gốc hoặc chứng minh release được tạo từ commit nào, chỉ GAV là chưa đủ. Nhóm cần trả lời được:

- Artifact này được build từ repository và commit nào?
- Tag release có trỏ đúng commit đã được duyệt không?
- Build chạy trên nền tảng nào, bằng workflow và toolchain nào?
- Những dependency trực tiếp và bắc cầu nào đã tham gia build?
- File JAR thực tế trên Maven Central có đúng digest của output build không?
- Ai hoặc hệ thống nào tạo chữ ký và provenance attestation?

Để trả lời, quy trình phát hành cần liên kết bốn nhóm bằng chứng:

1. **Định danh package:** GAV và Package URL (PURL).
2. **Nguồn và kết quả build:** repository, commit, tag, builder, workflow, dependency đầu vào và build invocation.
3. **Danh mục thành phần:** Software Bill of Materials (SBOM), mô tả component và quan hệ dependency.
4. **Tính toàn vẹn và xác thực:** digest của artifact, chữ ký, provenance attestation và bằng chứng kiểm chứng.

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, các bằng chứng này giúp nối quy trình chuẩn bị POM, ký artifact, upload deployment bundle và kiểm tra release với nguồn mã và dependency đã tạo ra nó.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt GAV, PURL, SBOM và build provenance.
2. Liên kết artifact đã phát hành với Git tag, commit và build invocation.
3. Tạo SBOM cho dự án Maven, bao gồm dependency trực tiếp và bắc cầu.
4. Đọc cấu trúc in-toto Statement và SLSA Build Provenance.
5. Đối chiếu SHA-256 của artifact tải từ Maven Central với subject digest trong provenance.
6. Xác minh chữ ký và danh tính builder trước khi tin cậy provenance.
7. Lưu release evidence để hỗ trợ audit, vulnerability response và điều tra supply chain.

## 2. GAV, PURL, SBOM và provenance là những thứ khác nhau

Các thuật ngữ này bổ sung cho nhau nhưng không thay thế nhau:

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| GAV | Component Maven nào được phát hành? | `com.example:telemetry-core:1.5.0` |
| PURL | Định danh package chuẩn hóa để trao đổi giữa công cụ? | `pkg:maven/com.example/telemetry-core@1.5.0` |
| SBOM | Sản phẩm gồm những component nào và quan hệ ra sao? | CycloneDX JSON hoặc SPDX document |
| Build provenance | Artifact được tạo ra từ nguồn, builder và dependency đầu vào nào? | SLSA Provenance v1 |
| Artifact digest | File cụ thể có những byte nào? | SHA-256 của JAR |
| Chữ ký artifact | Khóa nào ký file này? | Chữ ký detached PGP `.asc` |
| Attestation signature | Ai xác thực statement provenance/SBOM này? | Chữ ký trên in-toto/DSSE envelope |

GAV giúp Maven và consumer resolve dependency. PURL giúp công cụ SBOM, vulnerability database và policy engine tham chiếu component theo định dạng chung. Với Maven, namespace của PURL là `groupId`, tên là `artifactId` và version là version Maven.

Ví dụ:

~~~text
GAV:  com.example:telemetry-core:1.5.0
PURL: pkg:maven/com.example/telemetry-core@1.5.0
~~~

Nếu cần phân biệt classifier hoặc loại file, PURL Maven có thể dùng qualifier, ví dụ `?classifier=sources` hoặc `?type=pom`. GAV/PURL nhận diện component; digest nhận diện chính xác nội dung file.

## 3. Mô hình liên kết bằng chứng từ source tới Maven Central

Một release có thể được mô hình hóa như sau:

~~~mermaid
flowchart TD
    A["Git repository"] --> B["Protected tag + commit SHA"]
    B --> C["Trusted CI builder / workflow"]
    D["Build tools + resolved dependencies"] --> C
    C --> E["JAR, POM, sources, Javadoc"]
    C --> F["SBOM: direct + transitive components"]
    C --> G["Build provenance"]
    E --> H["SHA-256 digest"]
    H --> I["GAV + PURL + digest"]
    I --> J["Maven Central deployment"]
    F --> K["SBOM attestation / release evidence"]
    G --> L["Signed provenance attestation"]
    J --> M["Download artifact from Central"]
    M --> N["Recompute digest and verify signatures"]
    N --> O["Compare against provenance subject"]
    K --> P["Policy / audit / vulnerability analysis"]
    L --> P
    O --> P
~~~

Mục tiêu là tạo được một chuỗi đối chiếu:

~~~text
Git commit
   |
   v
Build invocation + trusted builder
   |
   v
Artifact output + SHA-256
   |
   v
GAV / PURL
   |
   v
Maven Central published file
   |
   v
Consumer verification
~~~

SBOM và provenance đóng vai trò khác nhau trong chuỗi này. SBOM mô tả thành phần; provenance mô tả nguồn đầu vào và cách output được tạo. Cả hai cần gắn với digest hoặc định danh không mơ hồ của artifact được phát hành.

## 4. Ghi nhận source revision có thể truy vết

Trước build, pipeline cần cố định nguồn:

- URL repository chính thức.
- Git tag release được bảo vệ.
- Commit SHA đầy đủ mà tag trỏ tới.
- Nhánh hoặc ref được checkout.
- Trạng thái working tree sạch hoặc các thay đổi được khai báo rõ.
- CI run ID và workflow revision.

Ví dụ:

~~~text
Repository: https://github.com/example/telemetry-core
Git tag:    v1.5.0
Commit:     8d9c4f... (SHA đầy đủ được lưu trong release record)
GAV:        com.example:telemetry-core:1.5.0
~~~

Không chỉ ghi tên tag. Tag có thể bị di chuyển nếu repository không bảo vệ; commit SHA mới là revision cụ thể. Release pipeline nên:

1. Chỉ chạy trên tag release đã được bảo vệ.
2. Resolve tag thành commit SHA và lưu SHA đầy đủ.
3. Checkout đúng commit đó.
4. Không build từ workspace có file sửa đổi không được ghi nhận.
5. Đưa repository URI và commit SHA vào provenance.

Nếu build từ source archive hoặc source mirror, ghi rõ URI và digest của archive thay vì giả định đó là checkout trực tiếp từ Git.

## 5. Build provenance: ghi artifact được tạo ra như thế nào

**Build provenance** là metadata có thể kiểm chứng mô tả cách artifact được tạo. SLSA Build Provenance chuẩn hóa các thông tin như:

- Artifact output (subject) và digest.
- Build type/template xác định quy trình build.
- Tham số đầu vào bên ngoài (external parameters).
- Dependency đầu vào đã resolve (resolved dependencies).
- Builder identity.
- Build invocation và thời gian thực thi.

SLSA dùng in-toto Attestation Statement để liên kết predicate provenance với subject artifact. Predicate type hiện hành của SLSA Build Provenance v1 là:

~~~text
https://slsa.dev/provenance/v1
~~~

Statement có subject gồm tên artifact và digest; predicate chứa thông tin build. Cách này cho phép verifier xác định provenance đang nói về đúng file nào, thay vì chỉ dựa vào tên release.

### Builder identity quan trọng thế nào?

Một file JSON tự khai báo “được build từ commit X” không tự trở thành provenance đáng tin. Nếu chính script không tin cậy tạo JSON đó, kẻ tấn công có thể ghi bất kỳ thông tin nào.

Verifier cần xác định:

- Builder có phải hệ thống CI được tổ chức tin cậy không?
- Attestation được ký bởi identity nào?
- Identity đó có quyền tạo provenance cho repository/workflow này không?
- Quy trình build có ranh giới tin cậy và mức bảo đảm phù hợp không?
- Các trường do workflow tự khai báo có được xác minh độc lập không?

SLSA phân biệt builder platform và build process. Mức bảo đảm phụ thuộc khả năng của builder, không chỉ việc file có chứa các trường mang tên SLSA.

## 6. Ví dụ nội dung provenance cho một JAR Maven

Ví dụ minh họa rút gọn theo in-toto Statement v1 và SLSA Provenance v1:

~~~json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "telemetry-core-1.5.0.jar",
      "digest": {
        "sha256": "<sha256-of-published-jar>"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://ci.example.com/buildtypes/maven-release/v1",
      "externalParameters": {
        "repository": "https://github.com/example/telemetry-core",
        "ref": "refs/tags/v1.5.0",
        "groupId": "com.example",
        "artifactId": "telemetry-core",
        "version": "1.5.0",
        "mavenGoals": ["clean", "verify", "deploy"]
      },
      "resolvedDependencies": [
        {
          "uri": "git+https://github.com/example/telemetry-core",
          "digest": {
            "gitCommit": "<full-commit-sha>"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.com/builders/release"
      },
      "metadata": {
        "invocationId": "<ci-run-id>",
        "startedOn": "<utc-start-time>",
        "finishedOn": "<utc-finish-time>"
      }
    }
  }
}
~~~

Các giá trị trong dấu ngoặc nhọn là placeholder. Ví dụ này minh họa cấu trúc và không phải attestation được một builder cụ thể phát hành. Trong provenance thực tế:

- `subject.digest.sha256` phải là digest tính từ file output chính xác.
- `buildType` phải nhận diện build template thực sự được dùng và có tài liệu mô tả.
- `externalParameters` phải ghi các đầu vào có thể do người gọi điều khiển.
- `resolvedDependencies` cần mô tả dependency đầu vào theo khả năng của builder.
- `builder.id` phải xác định builder platform đáng tin cậy.
- `invocationId` cần liên kết được tới log/build record tương ứng.

Không tự gán một `builder.id` nổi tiếng hoặc một SLSA level nếu hệ thống build không đáp ứng các bảo đảm của level đó. Provenance cần phản ánh đúng builder thực tế.

## 7. SBOM mô tả những thành phần nào?

**Software Bill of Materials (SBOM)** là danh mục thành phần phần mềm của một sản phẩm hoặc package. Với một thư viện Maven, SBOM có thể mô tả:

- Component gốc: `com.example:telemetry-core:1.5.0`.
- Dependency trực tiếp.
- Dependency bắc cầu.
- Version, PURL và hash của component khi có.
- Supplier, license và thông tin nguồn gốc khi có dữ liệu.
- Quan hệ dependency giữa các component.
- Metadata tạo SBOM, thời điểm tạo và công cụ tạo.

Hai chuẩn SBOM phổ biến là:

- **CycloneDX:** định dạng BOM tập trung vào component, dependency, vulnerability và use case an toàn chuỗi cung ứng.
- **SPDX:** chuẩn trao đổi thông tin về package, file, license, quan hệ và các chủ đề phần mềm khác.

Chọn một định dạng được hệ thống downstream hỗ trợ, pin phiên bản schema và công cụ tạo. Không cần xuất cả hai định dạng nếu không có nhu cầu tương thích cụ thể.

SBOM không phải danh sách “mọi thứ chắc chắn an toàn”. Nó là inventory được tạo từ dữ liệu build/analysis. Chất lượng phụ thuộc vào việc công cụ quan sát được dependency graph và nguồn dữ liệu. Một SBOM không đầy đủ hoặc được tạo từ sai profile vẫn có thể bỏ sót thành phần.

## 8. Tạo CycloneDX SBOM bằng Maven

CycloneDX Maven Plugin có các goal:

- `makeBom`: tạo SBOM cho từng Maven module.
- `makeAggregateBom`: tạo SBOM tổng hợp ở build root cho multi-module project và có thể tạo thêm SBOM theo module.
- `makePackageBom`: tạo SBOM theo package cho một số packaging như WAR/EAR.

Plugin có thể tạo XML và JSON; mặc định SBOM được attach vào Maven project với classifier `cyclonedx` trong quá trình install/deploy. Tài liệu plugin liệt kê output như `artifactId-version-cyclonedx.xml` và `.json`.

Ví dụ cấu hình plugin trong POM:

~~~xml
<properties>
    <cyclonedx.maven.plugin.version>REPLACE_WITH_APPROVED_RELEASE_VERSION</cyclonedx.maven.plugin.version>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.cyclonedx</groupId>
            <artifactId>cyclonedx-maven-plugin</artifactId>
            <version>${cyclonedx.maven.plugin.version}</version>
            <executions>
                <execution>
                    <phase>package</phase>
                    <goals>
                        <goal>makeAggregateBom</goal>
                    </goals>
                </execution>
            </executions>
            <configuration>
                <projectType>library</projectType>
                <outputFormat>all</outputFormat>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Đây là cấu hình mẫu; thay placeholder bằng phiên bản plugin đã được tổ chức kiểm thử và pin. Với dự án multi-module, chạy từ aggregator root để thu thập các module trong reactor:

~~~bash
mvn -B clean verify
~~~

Kiểm tra output tại thư mục build, thường là:

~~~text
target/bom.xml
target/bom.json
~~~

Tên/thư mục output có thể được cấu hình. Nếu plugin attach SBOM vào Maven deployment, xác nhận artifact SBOM được đưa vào bundle, có GAV/classifier phù hợp và đi qua chính sách checksum/chữ ký của release. Nếu tổ chức lưu SBOM như release evidence riêng, lưu cùng release record và tham chiếu digest của artifact mà nó mô tả.

### SBOM theo module và SBOM tổng hợp

Với bộ thư viện nhiều module:

- SBOM theo module giúp consumer hiểu thành phần của từng artifact GAV.
- Aggregate SBOM giúp nhóm phát triển nhìn toàn bộ dependency graph của lần build.

Hai loại không nhất thiết thay thế nhau. Nếu phát hành nhiều JAR độc lập, cần đảm bảo SBOM gắn với từng artifact có định danh/digest rõ ràng; không để consumer phải suy đoán một SBOM tổng hợp đang mô tả module nào.

## 9. Liên kết SBOM với GAV, PURL và digest

SBOM cần xác định component gốc mà nó mô tả. Với Maven package:

~~~text
GAV:  com.example:telemetry-core:1.5.0
PURL: pkg:maven/com.example/telemetry-core@1.5.0
SHA-256: <digest-of-telemetry-core-1.5.0.jar>
~~~

Trong CycloneDX, metadata component nên mô tả component gốc và các component dependency có quan hệ. Nếu công cụ hỗ trợ, ghi PURL, version, hashes và supplier/license data. Trong SPDX, dùng package identity và relationship để mô tả component cùng các liên kết.

### Tại sao SBOM cũng cần digest?

PURL/GAV xác định package/version nhưng không chứng minh file byte-for-byte nào đang được nói đến. Khi SBOM mô tả artifact đã publish, cần có hash của artifact gốc hoặc một release manifest liên kết:

- PURL/GAV.
- Tên file/classifier.
- SHA-256 của file.
- Digest của SBOM.
- Version schema và công cụ tạo.

Digest của SBOM xác định đúng tài liệu inventory đã được kiểm tra. Digest của artifact xác định đúng file binary mà inventory mô tả. Không nhầm hai digest này.

## 10. SBOM và provenance không thay thế nhau

| Câu hỏi | SBOM | Build provenance |
| --- | --- | --- |
| Artifact chứa dependency nào? | Có | Có thể liệt kê dependency đầu vào, nhưng không thay inventory |
| Dependency version nào đã resolve? | Có, nếu SBOM được tạo đúng | Có thể ghi resolved dependencies |
| Source commit nào tạo artifact? | Có thể có metadata, nhưng không phải trọng tâm | Có |
| Builder/workflow nào chạy? | Có thể ghi tool metadata | Có |
| Artifact output có digest nào? | Có thể mô tả | Bắt buộc liên kết subject với digest |
| Có chứng minh ai tạo không? | Không tự thân | Chỉ khi attestation được xác thực và builder được tin cậy |
| Có đánh giá lỗ hổng không? | Không tự thân | Không |

Một SBOM có thể được ký để chứng minh tài liệu inventory không bị thay đổi, nhưng chữ ký đó không tự chứng minh inventory đầy đủ hoặc được tạo từ đúng build. Một provenance có thể ghi source commit và build inputs nhưng không thay thế SBOM dễ đọc cho phân tích dependency.

Nên phát hành cả hai khi mục tiêu yêu cầu inventory và traceability. Chúng cần tham chiếu cùng artifact subject hoặc cùng digest trong release manifest.

## 11. Tạo digest và nối với artifact đã publish

Sau khi JAR/POM cuối cùng được tạo, tính SHA-256. Ví dụ Linux:

~~~bash
sha256sum target/telemetry-core-1.5.0.jar
~~~

Trên PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "target/telemetry-core-1.5.0.jar"
~~~

Ghi digest cùng tên file và GAV vào release record. Sau khi Portal báo PUBLISHED, tải lại file từ Maven Central:

~~~bash
curl --fail --location --output telemetry-core-1.5.0.jar \
  https://repo.maven.apache.org/maven2/com/example/telemetry-core/1.5.0/telemetry-core-1.5.0.jar

sha256sum telemetry-core-1.5.0.jar
~~~

So sánh digest tải về với:

1. Digest của output build đã lưu.
2. Digest trong provenance subject.
3. Digest trong release manifest hoặc SBOM metadata nếu có.

Ba giá trị cần khớp cho cùng một file. Nếu không khớp, dừng việc chấp nhận release và điều tra xem có nhầm classifier, version, file hoặc deployment hay không. Không chỉ so tên file vì hai file có cùng tên vẫn có thể có nội dung khác.

## 12. Chữ ký artifact và chữ ký attestation

Trong quy trình Maven Central, chữ ký PGP detached .asc thường được tạo cho các artifact như JAR và POM. Nó xác minh file tương ứng với khóa ký. Provenance/SBOM attestation có thể được ký bằng cơ chế attestation riêng, chẳng hạn chữ ký envelope theo hệ sinh thái in-toto/DSSE hoặc cơ chế ký được builder hỗ trợ.

| Bằng chứng | Được ký/xác thực cái gì? | Cách xác minh |
| --- | --- | --- |
| telemetry-core-1.5.0.jar.asc | Nội dung JAR | GPG verify với public key/fingerprint tin cậy |
| telemetry-core-1.5.0.pom.asc | Nội dung POM | GPG verify với public key/fingerprint tin cậy |
| Provenance attestation | Statement liên kết subject digest với build predicate | Verify envelope/signature và builder identity |
| SBOM attestation | Nội dung SBOM và component subject theo predicate | Verify chữ ký, digest và chính sách tạo SBOM |

PGP signature của JAR không tự ký provenance; chữ ký provenance không tự xác nhận JAR có .asc hợp lệ. Nếu có cả hai cơ chế, cần kiểm tra riêng từng bằng chứng.

**Không lưu private key hoặc passphrase trong SBOM, provenance, release record hay CI log.** Chỉ public key/certificate và thông tin định danh signer mới được dùng cho quá trình xác minh.

## 13. Kiểm tra provenance trước khi chấp nhận artifact

Consumer hoặc release verifier nên thực hiện các bước:

1. Tải artifact từ Maven Central và tính SHA-256.
2. Tải provenance attestation và xác minh chữ ký/envelope.
3. Xác định signer identity và builder ID có thuộc policy tin cậy không.
4. Kiểm tra subject có digest bằng file vừa tải không.
5. Kiểm tra source repository và commit có đúng repository/tag đã duyệt không.
6. Kiểm tra build type/workflow và builder phù hợp chính sách.
7. Kiểm tra resolved dependencies hoặc tham chiếu SBOM có digest khớp.
8. Kiểm tra invocation ID có thể đối chiếu với CI run và log.
9. Kiểm tra attestation không bị thay đổi sau khi ký.

Ví dụ policy:

| Trường provenance | Điều kiện policy mẫu |
| --- | --- |
| Subject SHA-256 | Khớp digest JAR tải từ Maven Central |
| Source repository | Nằm trong allowlist repository chính thức |
| Git ref | Là tag release được bảo vệ |
| Commit | Khớp commit đã được duyệt |
| Builder ID | Là builder release của tổ chức |
| Build type | Là workflow release đã review |
| Invocation ID | Tồn tại trong CI và gắn với release record |
| Dependency/SBOM digest | Khớp SBOM đã lưu và được xác minh |

Chỉ kiểm tra nội dung JSON không xác thực được nguồn gốc. Nếu provenance không có chữ ký hoặc không thể xác minh signer/builder, coi nó là metadata tham khảo chưa được xác thực, không phải bằng chứng tin cậy.

## 14. Liên kết dependency và kết quả phân tích rủi ro

SBOM giúp công cụ downstream tìm component và đối chiếu với vulnerability database. Đối với Maven, các component thường được biểu diễn bằng PURL:

~~~text
pkg:maven/org.slf4j/slf4j-api@2.0.16
pkg:maven/com.fasterxml.jackson.core/jackson-databind@2.18.2
pkg:maven/com.example/telemetry-core@1.5.0
~~~

Khi có advisory mới, nhóm có thể tìm GAV/PURL trong SBOM để xác định release nào bị ảnh hưởng và dependency xuất hiện trực tiếp hay bắc cầu.

Tuy nhiên:

- Có SBOM không có nghĩa mọi dependency đã được quét lỗ hổng.
- Kết quả scanner phụ thuộc thời điểm, database, cấu hình và độ đầy đủ của SBOM.
- Một dependency có CVE không tự động chứng minh ứng dụng bị khai thác; cần đánh giá phiên bản, đường gọi và điều kiện sử dụng.
- License metadata có thể thiếu hoặc sai; cần policy kiểm tra riêng.
- Dependency được khai báo trong POM không phải lúc nào cũng giống dependency thực tế của mọi profile/runtime.

Lưu kết quả scan cùng thời điểm và phiên bản database/scanner nếu muốn tái hiện quyết định release. Không nhúng kết luận “không có lỗ hổng” vào SBOM chỉ vì scanner không trả finding tại thời điểm tạo.

## 15. Quy trình CI/CD tạo release evidence

Một pipeline có thể thực hiện theo trình tự:

~~~mermaid
flowchart TD
    A["Protected tag + source commit"] --> B["Preflight repository, tag, GAV"]
    B --> C["Trusted isolated build"]
    C --> D["Tests + Maven package"]
    D --> E["Generate per-module and aggregate SBOM"]
    D --> F["Compute artifact SHA-256"]
    E --> G["Validate SBOM and component identities"]
    F --> H["Create SLSA provenance subject"]
    G --> I["Record SBOM digest"]
    I --> H
    H --> J["Sign provenance / SBOM attestations"]
    F --> K["Sign Maven artifacts"]
    J --> L["Create release evidence manifest"]
    K --> M["Create Maven Central bundle"]
    L --> M
    M --> N["Upload and publish"]
    N --> O["Download published artifacts"]
    O --> P["Recompute digest + verify PGP"]
    P --> Q["Verify provenance and SBOM links"]
    Q --> R["Store verified release record"]
~~~

### Các bước chính

1. **Preflight:** xác nhận tag, commit, GAV, namespace và quyền publish.
2. **Build:** dùng runner cô lập, toolchain và plugin version đã pin.
3. **Test:** chạy các test bắt buộc; lưu log/test report.
4. **SBOM:** tạo BOM theo module và/hoặc aggregate từ dependency graph đã resolve.
5. **Digest:** tính SHA-256 cho từng artifact output.
6. **Provenance:** tạo statement có subject digest, source commit, builder, build type, invocation và resolved dependencies.
7. **Attest:** ký provenance/SBOM theo trust model của builder hoặc tổ chức.
8. **Package:** ký artifact Maven, tạo checksum và deployment bundle.
9. **Publish:** upload, validation, approval/publish theo policy.
10. **Verify:** tải lại artifact đã publish, đối chiếu digest, chữ ký, provenance và SBOM.
11. **Archive:** lưu release manifest và evidence đủ lâu để điều tra.

Không tạo provenance trước khi biết digest output cuối cùng. Nếu artifact thay đổi sau khi provenance được tạo, subject digest không còn khớp. Khi đó phải tạo lại digest và attestation từ output cuối cùng.

## 16. Release evidence manifest

Một manifest nội bộ có thể nối tất cả bằng chứng:

~~~json
{
  "release": {
    "gav": "com.example:telemetry-core:1.5.0",
    "purl": "pkg:maven/com.example/telemetry-core@1.5.0",
    "gitRepository": "https://github.com/example/telemetry-core",
    "gitTag": "v1.5.0",
    "gitCommit": "<full-commit-sha>",
    "ciRun": "<ci-run-id>"
  },
  "artifacts": [
    {
      "file": "telemetry-core-1.5.0.jar",
      "sha256": "<artifact-sha256>",
      "pgpSignature": "telemetry-core-1.5.0.jar.asc"
    },
    {
      "file": "telemetry-core-1.5.0.pom",
      "sha256": "<pom-sha256>",
      "pgpSignature": "telemetry-core-1.5.0.pom.asc"
    }
  ],
  "sbom": {
    "file": "telemetry-core-1.5.0-bom.json",
    "format": "CycloneDX",
    "schemaVersion": "1.7",
    "sha256": "<sbom-sha256>"
  },
  "provenance": {
    "file": "telemetry-core-1.5.0-provenance.json",
    "predicateType": "https://slsa.dev/provenance/v1",
    "subjectSha256": "<artifact-sha256>",
    "builderId": "https://ci.example.com/builders/release",
    "attestationBundle": "telemetry-core-1.5.0-provenance.bundle"
  },
  "portal": {
    "deploymentId": "<deployment-uuid>",
    "state": "PUBLISHED"
  }
}
~~~

Đây là mẫu minh họa, không phải schema bắt buộc của Maven Central. Điều quan trọng là mọi file được tham chiếu phải được lưu và digest phải được tính từ đúng file đó. Với multi-module release, dùng danh sách artifact thay vì chỉ một GAV; mỗi module cần mapping rõ GAV/PURL, file, digest và SBOM tương ứng.

Không ghi Portal token, password, private key, passphrase hoặc secret CI vào manifest. Nếu release evidence được công bố công khai, kiểm tra metadata không chứa URL nội bộ, tên runner nhạy cảm, thông tin người dùng hoặc cấu hình bảo mật không cần tiết lộ.

## 17. Những điểm cần bảo vệ trong build environment

Provenance chỉ hữu ích khi builder và đầu vào build được kiểm soát. Các thực hành cơ bản:

- Bảo vệ branch/tag release và yêu cầu review workflow thay đổi.
- Dùng runner cô lập hoặc ephemeral cho job phát hành.
- Pin Maven Wrapper, JDK image, plugin và action/tool theo version đã duyệt; pin digest khi hệ thống hỗ trợ.
- Hạn chế dependency repository theo allowlist và ghi lại nguồn dependency.
- Không cho pull request không tin cậy truy cập Portal token hoặc signing key.
- Cấp secret ngắn hạn và chỉ cho job cần thiết.
- Giữ log, test report, SBOM, provenance và digest trong kho evidence có quyền truy cập.
- Tránh dùng SNAPSHOT hoặc dependency version động trong release build.
- Kiểm tra thay đổi POM, plugin và script build vì chúng có thể thực thi mã trong CI.

Một build runner bị chiếm quyền có thể tạo artifact độc hại và provenance tự khai báo. Vì vậy, trust policy phải dựa trên builder platform và cách builder phát hành attestation, không chỉ dựa vào việc pipeline có tạo file JSON.

## 18. Những giới hạn và lỗi thường gặp

| Tình huống | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Chỉ lưu GAV, không lưu digest | Không xác định được chính xác file byte nào đã được phát hành | Tính SHA-256 cho từng artifact |
| SBOM chỉ liệt kê direct dependencies | Bỏ sót dependency bắc cầu | Tạo SBOM từ resolved dependency graph và kiểm tra nội dung |
| SBOM không gắn PURL/GAV của component gốc | Không rõ inventory mô tả release nào | Thêm metadata component và hash |
| Provenance chỉ ghi tên branch | Không xác định commit cụ thể | Ghi Git commit SHA đầy đủ |
| Provenance do script không tin cậy tự tạo | Có thể bị giả mạo | Xác minh chữ ký và builder identity |
| Subject digest là digest của SBOM thay vì JAR | Không chứng minh provenance áp dụng cho binary | Đặt artifact JAR/POM đúng trong subject; tham chiếu SBOM riêng |
| Artifact đổi sau khi provenance tạo | Subject digest không khớp | Tạo lại digest và attestation từ file cuối |
| SBOM có nhưng không có signature/attestation | Không xác minh được ai phát hành tài liệu | Ký hoặc bảo vệ SBOM theo policy |
| PGP signature hợp lệ nhưng signer fingerprint không tin cậy | Không xác nhận được danh tính publisher | Đối chiếu fingerprint qua kênh độc lập |
| Maven Central có JAR nhưng không tìm thấy provenance | Consumer không có bằng chứng build | Phân phối provenance qua release evidence/attestation store hoặc artifact classifier đã được công bố |
| Scanner không tìm thấy CVE | Có thể chỉ là không có dữ liệu tại thời điểm scan | Lưu scanner/database version và thời điểm đánh giá |

### Maven Central có tự tạo provenance không?

Không nên giả định việc publish một JAR lên Maven Central tự động tạo SLSA provenance hoặc SBOM. Publisher Portal xử lý deployment bundle và validation theo yêu cầu publishing; provenance/SBOM cần được pipeline hoặc hệ thống phát hành tạo, ký, lưu và công bố theo thiết kế của tổ chức.

Nếu đính kèm SBOM/provenance như Maven classifier, phải xác định rõ tọa độ và cách consumer tải chúng, đồng thời đảm bảo các file được đóng gói, ký và checksum theo policy. Nếu lưu ở một release asset hoặc attestation service riêng, manifest cần liên kết chính xác với GAV và digest của artifact Maven Central.

## 19. Bài tập tự kiểm tra

**Câu 1.** GAV có đủ để chứng minh file JAR tải về chính là file đã được build không?

*Đáp án:* Không. GAV nhận diện component/version; cần digest như SHA-256 để xác định chính xác nội dung file.

**Câu 2.** PURL Maven ánh xạ những thành phần nào từ GAV?

*Đáp án:* Namespace là groupId, name là artifactId và version là version Maven; qualifier có thể mô tả classifier/type.

**Câu 3.** SBOM và build provenance khác nhau thế nào?

*Đáp án:* SBOM mô tả component và dependency; provenance mô tả source, builder, build inputs và output artifact.

**Câu 4.** Vì sao provenance cần subject digest?

*Đáp án:* Để gắn attestation với đúng file artifact, tránh chỉ dựa vào tên file hoặc GAV.

**Câu 5.** Một JSON ghi đúng Git commit nhưng không có chữ ký có đủ tin cậy không?

*Đáp án:* Không. Nội dung có thể bị sửa hoặc tự khai báo; cần xác thực envelope/signature và builder identity.

**Câu 6.** CycloneDX Maven Plugin có goal nào cho BOM tổng hợp multi-module?

*Đáp án:* `makeAggregateBom`; `makeBom` tạo BOM cho từng module.

**Câu 7.** Nếu JAR đã publish có digest khác subject trong provenance thì cần làm gì?

*Đáp án:* Dừng chấp nhận release, kiểm tra GAV/file/classifier/deployment và điều tra nguồn khác biệt; không bỏ qua mismatch.

**Câu 8.** Chữ ký PGP của JAR có thay thế chữ ký của provenance không?

*Đáp án:* Không. PGP signature xác minh JAR; attestation signature xác minh statement provenance/SBOM.

**Câu 9.** SBOM không có CVE finding có chứng minh release an toàn tuyệt đối không?

*Đáp án:* Không. Kết quả phụ thuộc độ đầy đủ SBOM, scanner, vulnerability database và thời điểm quét.

## 20. Tài liệu tham khảo chính thức

- SLSA — Build Provenance v1: https://slsa.dev/spec/v1.2/build-provenance
- SLSA — Provenance Overview: https://slsa.dev/spec/v1.2/provenance
- in-toto — Attestation Framework Specification: https://github.com/in-toto/attestation
- in-toto — Statement v1: https://github.com/in-toto/attestation/blob/main/spec/v1/statement.md
- CycloneDX — Maven Plugin Documentation: https://cyclonedx.github.io/cyclonedx-maven-plugin/
- CycloneDX — Aggregate BOM Goal: https://cyclonedx.github.io/cyclonedx-maven-plugin/makeAggregateBom-mojo.html
- SPDX — Specification 3.0.1: https://spdx.dev/specifications/
- Package URL — Maven Type Definition: https://github.com/package-url/purl-spec/blob/main/docs/types/definitions/maven-definition.md
- Sonatype Central — Publishing Requirements: https://central.sonatype.org/publish/requirements/
- Sonatype Central — Working with PGP Signatures: https://central.sonatype.org/publish/requirements/gpg/

**Điều cần ghi nhớ:** GAV/PURL nhận diện component; SHA-256 nhận diện chính xác file; SBOM mô tả thành phần; SLSA/in-toto provenance nối digest output với source, builder và build inputs. Muốn tin cậy chuỗi bằng chứng, phải xác minh chữ ký/attestation, builder identity và digest của artifact thực tế tải từ Maven Central. SBOM và provenance cần được tạo, lưu và liên kết có chủ đích trong pipeline; không mặc định chúng tự xuất hiện chỉ vì deployment đã publish.
