# Kiểm tra lỗ hổng và thông tin thành phần mà không coi đó là bảo đảm tuyệt đối

## 1. Kiểm tra chuỗi cung ứng phần mềm giải quyết vấn đề gì?

Một thư viện JVM phát hành lên Maven Central không chỉ gồm JAR do nhóm tự viết. Nó còn phụ thuộc vào thư viện bên thứ ba, dependency bắc cầu, plugin build, công cụ đóng gói, repository tải dependency và môi trường CI. Một thành phần có thể chứa lỗ hổng đã công bố; một thành phần khác có thể bị nhận diện sai vì tên hoặc phiên bản tương tự; một dependency không xuất hiện trong báo cáo cũng chưa chắc an toàn.

Kiểm tra chuỗi cung ứng phần mềm giúp nhóm trả lời:

- Release chứa những thành phần nào, gồm dependency trực tiếp và bắc cầu?
- Thành phần được nhận diện bằng tọa độ Maven, Package URL (PURL), CPE hay hash nào?
- Có advisory/CVE nào áp dụng cho đúng thành phần và phiên bản đang phát hành?
- Lỗ hổng có thể bị khai thác trong cách ứng dụng sử dụng dependency hay không?
- Có phiên bản đã sửa, biện pháp giảm thiểu hoặc bằng chứng cho thấy thành phần không bị ảnh hưởng không?
- Artifact được build từ source, commit, dependency và môi trường nào?
- Báo cáo/SBOM có mô tả đúng bộ artifact cuối cùng mà consumer tải xuống không?

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài học này tập trung vào việc kiểm tra lỗ hổng và thông tin thành phần trước khi phát hành thư viện JVM. Mục tiêu là tạo bằng chứng có thể rà soát và hỗ trợ quyết định release, đồng thời hiểu rõ giới hạn của dữ liệu, công cụ và kết quả quét.

Sau bài học, bạn có thể:

- Phân biệt inventory dependency, SBOM, Software Composition Analysis (SCA) và build provenance.
- Kiểm tra dependency trực tiếp, bắc cầu, plugin build và thành phần được đóng gói bên trong JAR.
- Hiểu cách GAV, PURL, CPE và hash hỗ trợ định danh component.
- Tạo và kiểm tra SBOM ở định dạng CycloneDX hoặc SPDX.
- Đọc kết quả CVE/advisory, severity, phiên bản bị ảnh hưởng và phiên bản đã sửa.
- Đánh giá reachability, bối cảnh triển khai và khả năng khai thác trước khi quyết định chặn release.
- Quản lý false positive, false negative và ngoại lệ có thời hạn.
- Kết hợp scan với dependency locking, checksum, chữ ký và provenance trong CI/CD.

## 2. Phân biệt inventory, SBOM, SCA và provenance

Các khái niệm này liên quan nhưng không thay thế nhau:

| Khái niệm | Câu hỏi được trả lời | Đầu ra thường gặp |
| --- | --- | --- |
| **Dependency inventory** | Build đang phân giải những module nào? | Dependency tree, resolved configuration |
| **SBOM** | Sản phẩm gồm những component nào và chúng liên hệ ra sao? | Tệp CycloneDX hoặc SPDX |
| **SCA** | Component nào khớp với advisory/lỗ hổng đã biết? | Báo cáo CVE/advisory và kết quả policy |
| **Provenance** | Artifact được tạo từ đâu, khi nào và bằng quy trình nào? | Attestation mô tả source, builder, dependency và output |
| **Signature** | Byte của artifact có khớp với chữ ký của khóa publisher không? | Chữ ký OpenPGP .asc và fingerprint khóa |
| **Checksum** | Byte hiện tại có khớp với digest được công bố/ghi nhận không? | SHA-256/SHA-512 hoặc checksum sidecar |

Dependency tree là ảnh chụp cấu hình dependency mà build tool phân giải. SBOM chuẩn hóa inventory để các hệ thống khác có thể trao đổi. SCA đối chiếu inventory với nguồn dữ liệu lỗ hổng. Provenance ghi lại cách tạo artifact. Chữ ký và checksum giúp kiểm tra tính toàn vẹn/nguồn ký. Không một đầu ra nào tự chứng minh mọi khía cạnh của chuỗi cung ứng đều an toàn.

### 2.1. SCA không phải kiểm thử khai thác

SCA chủ yếu tìm thành phần có khả năng khớp với lỗ hổng đã được công bố. Nó không tự chứng minh rằng:

- Mã dễ tổn thương được gọi trong ứng dụng.
- Luồng dữ liệu không tin cậy có thể đi tới đoạn mã đó.
- Cấu hình runtime cho phép khai thác.
- Không có lỗ hổng chưa được công bố hoặc chưa có trong nguồn dữ liệu.
- Mọi thành phần trong artifact đã được nhận diện chính xác.

Ngược lại, không có finding cũng không chứng minh ứng dụng không có lỗ hổng. Công cụ có thể bỏ sót component, không nhận diện được tên/version, không phân tích được file nhúng hoặc chưa cập nhật advisory mới.

## 3. Xác định đầy đủ thành phần của một thư viện JVM

### 3.1. Dependency trực tiếp và bắc cầu

Ví dụ, thư viện report-core khai báo json-adapter, còn json-adapter phụ thuộc parser-engine:

```text
report-core
└── json-adapter
    └── parser-engine
```

json-adapter là dependency trực tiếp; parser-engine là dependency bắc cầu. Nếu chỉ đọc phần dependencies trong POM của report-core, nhóm có thể không nhìn thấy toàn bộ đồ thị được phân giải. Cần kiểm tra dependency tree của từng configuration liên quan.

### 3.2. Những thành phần thường bị bỏ sót

| Nhóm | Ví dụ | Vì sao cần kiểm tra |
| --- | --- | --- |
| Dependency compile/runtime | JAR trực tiếp và bắc cầu | Có thể được đóng gói hoặc tải cùng ứng dụng |
| Dependency provided/test | Servlet API, JUnit, test framework | Có thể ảnh hưởng môi trường build/test hoặc được nền tảng cung cấp |
| Build plugin | Maven plugin, Gradle plugin | Chạy trong quá trình tạo artifact và có quyền trong CI |
| Annotation processor/code generator | Processor tạo mã lúc compile | Có thể chạy code trong build |
| Shaded/relocated dependency | Thư viện được gộp vào một JAR khác | Không còn hiện như dependency riêng trong POM consumer |
| Embedded resource | JAR lồng trong resource hoặc native library | Có thể không xuất hiện trong dependency tree |
| Runtime platform | JDK, container base image, OS package | Không được mô tả đầy đủ bởi POM thư viện |
| Toolchain | Maven/Gradle, compiler, signing tool | Có thể ảnh hưởng nội dung hoặc tính toàn vẹn artifact |

Với thư viện phát hành, cần phân biệt ít nhất ba góc nhìn:

1. **Build graph:** dependency và plugin mà CI sử dụng để tạo artifact.
2. **Published component:** POM, JAR, classifier, resource và nội dung thực tế được phát hành.
3. **Consumer/runtime graph:** dependency mà ứng dụng tải và chạy trong môi trường thực tế.

Ba góc nhìn có phần giao nhau nhưng không đồng nhất. Một dependency test có thể không được consumer tải; một dependency đã shade có thể nằm trong JAR dù không còn trong POM; JDK và thư viện hệ điều hành có thể ảnh hưởng runtime nhưng không thuộc Maven dependency graph.

### 3.3. Lấy dependency tree bằng Maven

Với Maven, xem cây dependency của project:

```bash
mvn --batch-mode dependency:tree
```

Để xem chi tiết hơn, có thể dùng:

```bash
mvn --batch-mode dependency:tree -Dverbose
```

dependency:tree giúp nhìn quan hệ trực tiếp/bắc cầu, scope và version được chọn. Nó không tự liệt kê toàn bộ plugin build, nội dung JAR đã shade hoặc component của runtime platform. Hãy bổ sung kiểm tra plugin, packaging và artifact cuối.

### 3.4. Lấy dependency graph bằng Gradle

Gradle có nhiều configuration như compileClasspath, runtimeClasspath, testRuntimeClasspath và configuration của plugin. Xem dependency của một configuration:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration testRuntimeClasspath
```

Để biết vì sao một version được chọn:

```bash
./gradlew dependencyInsight \
  --dependency parser-engine \
  --configuration runtimeClasspath
```

Không chỉ scan một configuration rồi coi đó là inventory hoàn chỉnh. Chọn configuration phù hợp với mục tiêu: runtime của thư viện, test, plugin/build logic hoặc ứng dụng consumer.

## 4. Định danh component: GAV, PURL, CPE và hash

Một scanner cần biết component đang được nói tới chính xác là gì. Các định danh có mục đích khác nhau:

| Định danh | Ví dụ | Vai trò |
| --- | --- | --- |
| Maven GAV | com.example:parser-engine:2.3.1 | Tọa độ group, artifact, version trong Maven |
| PURL | pkg:maven/com.example/parser-engine@2.3.1 | Định danh package theo hệ sinh thái và tên/version |
| CPE | cpe:2.3:a:vendor:product:version:*:*:*:*:*:*:* | Định danh sản phẩm trong cơ sở dữ liệu lỗ hổng như NVD |
| SHA-256 | Digest của file JAR | Định danh nội dung byte cụ thể |

### 4.1. GAV không phải lúc nào cũng đủ

GAV hữu ích để phân giải artifact trong Maven repository. Tuy nhiên, các nguồn advisory có thể gọi component bằng tên sản phẩm, vendor, CPE, PURL hoặc tên package khác. Một scanner có thể cần suy luận từ tên artifact, manifest, metadata hoặc nội dung JAR để nối GAV với advisory.

Hai artifact có tên gần giống nhau không nhất thiết là cùng component. Ngược lại, cùng một component có thể được phân phối dưới tọa độ khác sau khi fork, relocate hoặc đổi groupId. Khi điều tra finding, xác minh:

- GroupId, artifactId và version đã resolve.
- PURL/package ecosystem nếu có.
- Vendor/product và CPE mà scanner đã suy luận.
- Hash của JAR đang được kiểm tra.
- Nguồn advisory và dải version bị ảnh hưởng.

### 4.2. CPE matching có thể tạo false positive

OWASP Dependency-Check sử dụng evidence từ tên, metadata và nội dung dependency để xác định CPE rồi liên hệ tới CVE. Nếu evidence không đủ rõ, scanner có thể gán nhầm CPE của một sản phẩm khác có tên tương tự. Vì vậy, một finding cần được đối chiếu với component thực tế, version, vendor và advisory trước khi kết luận.

PURL giúp định danh package theo hệ sinh thái; CPE thường được dùng để định danh sản phẩm trong cơ sở dữ liệu lỗ hổng. Không nên coi hai chuỗi này có thể thay thế trực tiếp cho nhau.

### 4.3. Hash nhận diện đúng file, nhưng không nói file an toàn

SHA-256 có thể xác định hai lần tải có cùng nội dung hay không:

```bash
sha256sum report-core-1.4.0.jar
```

Nếu digest khác với digest đã ghi nhận trong manifest hoặc release record, cần điều tra thay đổi. Hash không cho biết component có lỗ hổng hay không; nó chỉ giúp xác nhận nội dung byte. Chữ ký OpenPGP thêm bằng chứng rằng byte đó được ký bởi khóa tương ứng, nhưng vẫn cần xác minh fingerprint của khóa.

## 5. SBOM: bản kê thành phần phần mềm

SBOM (Software Bill of Materials) là bản kê có cấu trúc về component trong một phần mềm và các quan hệ giữa chúng. Với thư viện JVM, SBOM nên mô tả sản phẩm phát hành, dependency trực tiếp/bắc cầu, phiên bản, nhà cung cấp nếu biết, định danh package và quan hệ dependency.

### 5.1. Chọn định dạng

Hai chuẩn phổ biến:

| Chuẩn | Đặc điểm |
| --- | --- |
| **CycloneDX** | Chuẩn OWASP, được chuẩn hóa ECMA-424; hỗ trợ component, dependency graph, vulnerability, VEX và nhiều loại BOM |
| **SPDX** | Chuẩn trao đổi thông tin component, package, file, license, copyright và relationship |

Chọn định dạng theo hệ sinh thái consumer, công cụ quản lý và yêu cầu của tổ chức. Một tổ chức có thể tạo cả hai định dạng nếu cần, nhưng phải giữ nhất quán định danh, version và thời điểm tạo.

### 5.2. Trường thông tin nên có

Một SBOM có ích thường ghi:

- Metadata của sản phẩm được mô tả: tên, version, publisher/supplier nếu biết.
- Thời điểm tạo và công cụ tạo SBOM.
- Danh sách component và version.
- PURL hoặc định danh tương ứng khi có.
- Hash của component nếu công cụ thu thập được.
- Quan hệ dependency trực tiếp/bắc cầu.
- License/copyright metadata nếu nguồn dữ liệu có.
- Mức độ đầy đủ của inventory và những phần chưa được phân tích.

Không điền giá trị đoán được vào SBOM. Nếu supplier, hash hoặc dependency relationship không xác định, hãy để trạng thái unknown/không có thông tin theo schema thay vì tạo bằng chứng giả.

### 5.3. SBOM không tự chứng minh tính đầy đủ

Một SBOM có thể hợp lệ về cú pháp nhưng thiếu component vì:

- Công cụ chỉ đọc POM mà không phân tích nội dung JAR.
- Dependency bị shade hoặc relocate.
- Plugin/build extension không nằm trong phạm vi generator.
- Dependency được nạp động hoặc lấy từ bên ngoài lúc runtime.
- Native library, JDK hoặc OS package nằm ngoài project graph.
- Build dùng profile/configuration khác với lần tạo SBOM.

Hãy đọc thông tin completeness, scope và giới hạn của generator. So sánh SBOM với dependency tree và file list của artifact để phát hiện chênh lệch.

### 5.4. Tạo SBOM cho Maven và Gradle

Với Maven, CycloneDX Maven Plugin có thể tạo SBOM từ dependency graph. Nếu plugin đã được pin version trong parent POM và profile sbom bind goal makeAggregateBom vào phase verify, chạy:

```bash
mvn --batch-mode -Psbom verify
```

Với Gradle, CycloneDX Gradle Plugin cung cấp task cyclonedxBom sau khi plugin đã được cấu hình:

```bash
./gradlew cyclonedxBom
```

Tên task, output path và phạm vi configuration phụ thuộc phiên bản/plugin configuration. Pin phiên bản generator, kiểm tra SBOM được tạo từ đúng release candidate và lưu nó cùng release record.

## 6. Kiểm tra lỗ hổng đã biết

### 6.1. Nguồn dữ liệu và công cụ

SCA scanner thường kết hợp inventory với một hoặc nhiều nguồn advisory. Một số ví dụ:

| Công cụ/nguồn | Vai trò |
| --- | --- |
| OWASP Dependency-Check | Phân tích dependency, suy luận CPE và đối chiếu CVE/advisory |
| OSV-Scanner | Quét lockfile, source tree hoặc SBOM để tìm advisory trong OSV ecosystem |
| NVD | Cơ sở dữ liệu CVE và thông tin CPE/CVSS được NIST duy trì |
| OSV database | Advisory có cấu trúc, hỗ trợ ánh xạ package ecosystem và version range |
| CISA KEV Catalog | Danh sách lỗ hổng có bằng chứng bị khai thác trong thực tế; là tín hiệu ưu tiên xử lý |

Mỗi công cụ có cách định danh, nguồn dữ liệu, tần suất cập nhật và phạm vi phân tích riêng. Một scanner có thể nhận diện tốt package Maven nhưng yếu hơn với JAR đã shade; công cụ khác có thể đọc SBOM tốt nhưng phụ thuộc độ đầy đủ của SBOM đầu vào.

### 6.2. Quét dependency bằng OWASP Dependency-Check

Dependency-Check có plugin cho Maven và Gradle. Với Maven project đã cấu hình plugin và nguồn dữ liệu, chạy:

```bash
mvn --batch-mode verify
```

Goal check được bind vào lifecycle theo cấu hình của dự án. Có thể gọi trực tiếp goal nếu plugin đã được khai báo/pin phiên bản trong build.

Với Gradle project đã áp dụng plugin:

```bash
./gradlew dependencyCheckAnalyze
```

Báo cáo thường chứa dependency được nhận diện, CPE evidence, CVE và severity. Đọc cả chi tiết component và evidence; không chỉ nhìn số lượng finding hoặc màu đỏ/xanh trong dashboard.

### 6.3. Quét lockfile hoặc SBOM bằng OSV-Scanner

OSV-Scanner có thể kiểm tra SBOM và lockfile. Ví dụ quét một SBOM:

```bash
osv-scanner --sbom bom.cdx.json
```

Hoặc quét các lockfile được hỗ trợ:

```bash
osv-scanner --lockfile=gradle.lockfile
```

Kiểm tra phiên bản CLI và loại lockfile được hỗ trợ trong tài liệu công cụ trước khi đưa vào CI. Không giả định một lockfile Gradle hoặc Maven được hỗ trợ giống nhau giữa mọi phiên bản OSV-Scanner.

## 7. Đọc finding: từ CVE tới rủi ro thực tế

Một finding không chỉ là tên CVE. Trước khi ra quyết định, thu thập các dữ liệu:

| Dữ liệu | Câu hỏi |
| --- | --- |
| Component identity | Finding đang nói đúng GAV/PURL/hash nào? |
| Advisory/CVE | Nguồn dữ liệu gốc là gì và cập nhật khi nào? |
| Affected range | Version hiện tại có nằm trong dải bị ảnh hưởng không? |
| Fixed version | Đã có version khắc phục hoặc bản vá chưa? |
| CVSS/severity | Mức độ nghiêm trọng kỹ thuật theo vector là gì? |
| EPSS/exploitation signal | Có tín hiệu khai thác hoặc xác suất khai thác ước lượng không? |
| Reachability | Ứng dụng có gọi được code dễ tổn thương không? |
| Exposure/context | Component chạy ở server công khai, client, test hay chỉ build-time? |
| Mitigation | Có cấu hình hoặc biện pháp giảm thiểu đã được kiểm chứng không? |

### 7.1. CVSS không phải thứ tự xử lý tuyệt đối

CVSS mô tả mức độ nghiêm trọng theo vector và điều kiện khai thác giả định. Nó không tự biết ứng dụng có sử dụng chức năng bị ảnh hưởng, component có exposed ra Internet hay dữ liệu nào đi qua code đó. Hai finding cùng điểm CVSS có thể có rủi ro vận hành khác nhau.

EPSS, nếu có, là tín hiệu ước lượng xác suất một CVE bị khai thác trong thực tế trong khoảng thời gian nhất định. Nó không chứng minh lỗ hổng đang bị khai thác trong hệ thống của bạn và cũng không thay thế đánh giá impact.

### 7.2. Reachability và phạm vi sử dụng

Hãy hỏi:

- Dependency là direct hay transitive?
- Có nằm trên runtime classpath của sản phẩm không?
- Code dễ tổn thương có nằm trong JAR được đóng gói không?
- Ứng dụng có gọi method/class dễ tổn thương không?
- Dữ liệu đầu vào không tin cậy có thể tới code đó không?
- Chức năng bị ảnh hưởng có được bật trong cấu hình triển khai không?
- Dependency chỉ dùng ở test/build hay được consumer sử dụng khi chạy?

Không thấy call path trong một lần scan tĩnh chưa đủ để kết luận không thể khai thác. Reflection, service loader, plugin, dependency injection hoặc đường gọi động có thể khiến phân tích reachability thiếu bằng chứng.

### 7.3. Quyết định ưu tiên

Một cách phân loại thực tế:

| Ưu tiên | Ví dụ điều kiện | Hành động |
| --- | --- | --- |
| P0/Critical | Có khai thác thực tế, component exposed và impact nghiêm trọng | Dừng release; vá/loại bỏ hoặc có biện pháp khẩn cấp được phê duyệt |
| P1/High | Affected runtime component, exploitability đáng kể hoặc đường gọi khả thi | Ưu tiên nâng cấp/mitigate trước release |
| P2/Medium | Có ảnh hưởng nhưng exposure/reachability hạn chế hoặc có mitigation | Ghi nhận, xử lý theo SLA và kiểm tra bằng chứng |
| P3/Low/Informational | Rủi ro thấp, component không thuộc runtime hoặc advisory chưa áp dụng | Theo dõi, ghi lý do và xem xét lại khi có dữ liệu mới |

Đây là ví dụ policy nội bộ, không phải thang phân loại bắt buộc. Tổ chức cần xác định ngưỡng, SLA và ngoại lệ theo mức độ exposure, dữ liệu xử lý, loại sản phẩm và nghĩa vụ tuân thủ.

## 8. False positive, false negative và cách xử lý ngoại lệ

### 8.1. False positive

False positive xảy ra khi scanner báo một lỗ hổng không áp dụng cho component thực tế. Một số nguyên nhân:

- CPE được suy luận từ tên artifact quá chung hoặc nhầm vendor.
- Advisory mô tả sản phẩm khác có tên gần giống.
- Version được nhận diện sai từ manifest hoặc tên file.
- Một fork/relocation có cùng tên nhưng không chứa code bị ảnh hưởng.
- Scanner chưa hiểu metadata hoặc cấu trúc package cụ thể.

Quy trình xác minh:

1. Ghi lại finding ID, CVE/advisory, scanner và thời điểm scan.
2. Xác định GAV, PURL, CPE và SHA-256 của file thực tế.
3. Đọc advisory gốc, vendor advisory và affected version range.
4. So sánh code/metadata của component với sản phẩm bị ảnh hưởng.
5. Ghi bằng chứng, người review và kết luận.

Không thêm suppression chỉ vì finding làm pipeline đỏ. Nếu cần suppression, hãy giới hạn đúng CVE và component, nêu lý do, người phê duyệt và ngày hết hạn. Chạy lại scan sau khi nâng cấp scanner hoặc khi advisory được cập nhật.

### 8.2. False negative

False negative xảy ra khi component hoặc lỗ hổng có thật nhưng công cụ không báo. Các nguyên nhân thường gặp:

- Component không được inventory hoặc bị ẩn trong shaded/embedded JAR.
- Package identity không khớp nguồn advisory.
- Database chưa cập nhật CVE/advisory mới.
- Scanner không phân tích được loại file hoặc ecosystem.
- Build dùng profile/configuration khác với cấu hình đã scan.
- Advisory chưa được công bố hoặc lỗ hổng chưa được biết.
- Lỗ hổng nằm trong code nội bộ, plugin hoặc runtime platform ngoài phạm vi scan.

Giảm nguy cơ false negative bằng cách kết hợp nhiều nguồn bằng chứng: dependency tree, SBOM, file inventory, kiểm tra JAR, scanner khác, vendor advisory, lockfile và provenance. Không nên chạy nhiều scanner cùng loại rồi coi số lượng scanner là bằng chứng đầy đủ; hãy chọn công cụ có phạm vi bổ sung cho nhau.

### 8.3. Suppression và VEX

Suppression là quy tắc yêu cầu một scanner bỏ qua finding cụ thể. VEX (Vulnerability Exploitability eXchange) là cách trao đổi trạng thái ảnh hưởng của một lỗ hổng đối với một sản phẩm/version cụ thể. VEX có thể ghi nhận trạng thái như:

| Trạng thái VEX | Ý nghĩa khái quát |
| --- | --- |
| Not affected | Sản phẩm không bị ảnh hưởng; cần nêu lý do và bằng chứng |
| Affected | Sản phẩm bị ảnh hưởng |
| Fixed | Sản phẩm đã được sửa trong phiên bản được chỉ định |
| Under investigation | Chưa đủ bằng chứng để kết luận |

Không dùng trạng thái Not affected chỉ vì nhóm chưa tìm thấy call path. Cần mô tả component, product version, vulnerability, justification và evidence. Khi sản phẩm thay đổi, VEX cũ có thể không còn đúng; cần xem lại phạm vi và thời hạn.

## 9. Dependency locking và xác minh tính toàn vẹn

SCA chỉ có ý nghĩa nếu scan đúng dependency đã được build. Nếu dependency version thay đổi giữa hai lần chạy, kết quả scan và artifact phát hành có thể không còn tương ứng.

### 9.1. Maven: quản lý version và plugin rõ ràng

Maven không cung cấp cơ chế dependency lockfile chuẩn tương đương Gradle Dependency Locking trong core. Để giảm độ biến động:

- Khai báo version rõ ràng hoặc import BOM đã được quản lý.
- Tránh version range và SNAPSHOT trong release build.
- Khai báo version cụ thể cho Maven plugin và build extension.
- Dùng Maven Wrapper và cố định phiên bản Maven/JDK.
- Dùng repository mirror đáng tin cậy và HTTPS.
- Lưu dependency tree, SBOM và checksum của release candidate.
- Dùng Enforcer/kiểm tra dependency convergence nếu dự án cần phát hiện version conflict.

Ví dụ quản lý version bằng BOM trong POM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>platform-bom</artifactId>
            <version>1.4.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

BOM giúp quản lý version nhất quán, nhưng không tự chứng minh dependency đã an toàn hoặc build đã tái lập. Vẫn cần lưu dependency tree và kiểm tra các version thực tế đã resolve.

### 9.2. Gradle: dependency locking

Gradle Dependency Locking ghi lại version đã được resolve cho các configuration được khóa. Ví dụ:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

Sau khi cấu hình, resolve các configuration cần quản lý và ghi lock state:

```bash
./gradlew dependencies --write-locks
```

Commit lockfile cùng source để các lần build tiếp theo sử dụng version đã được ghi nhận. Lệnh trên resolve configuration của project hiện tại; với multi-project build, cần chạy cho từng subproject/configuration liên quan hoặc tạo task riêng để resolve đúng các configuration cần khóa.

Locking không khóa mọi thành phần của build một cách tự động. Cần xem configuration nào đã được resolve và có lock state; plugin/buildscript dependency và công cụ ngoài vẫn cần quản lý riêng. Không dùng dependency locking để cố định SNAPSHOT/changing dependency: version có thể giữ nguyên trong khi nội dung thay đổi.

### 9.3. Gradle: dependency verification

Gradle có thể ghi metadata xác minh checksum và chữ ký của dependency:

```bash
./gradlew --write-verification-metadata sha256,pgp help
```

Lệnh này resolve dependency và tạo hoặc cập nhật file verification metadata. Review từng checksum/key trước khi tin cậy rồi commit file đó. Nếu chỉ lấy checksum từ chính lần tải chưa xác minh, quy trình có thể trở thành trust-on-first-use: nó giúp phát hiện thay đổi ở những lần sau nhưng không chứng minh nguồn tải ban đầu là đáng tin cậy. Khi có chữ ký PGP, xác minh fingerprint qua nguồn độc lập trước khi thêm key vào danh sách trusted keys.

Lấy fingerprint hoặc checksum mong đợi từ nguồn độc lập đáng tin cậy, ví dụ publisher đã xác minh, release record hoặc repository nội bộ được kiểm soát. Dependency verification giúp phát hiện artifact thay đổi ngoài dự kiến; nó không phải vulnerability scan.

### 9.4. Kết hợp checksum, chữ ký và scanner

| Kiểm tra | Phát hiện điều gì? | Không chứng minh điều gì? |
| --- | --- | --- |
| Checksum | Nội dung byte khác digest đã ghi nhận | Publisher là ai hoặc component không có CVE |
| Chữ ký OpenPGP | Byte khớp với chữ ký của khóa công khai | Khóa thuộc đúng publisher nếu chưa xác minh fingerprint |
| SCA scan | Component khớp advisory/lỗ hổng đã biết | Không có lỗ hổng chưa biết hoặc chưa phát hiện |
| SBOM | Inventory component và quan hệ được công cụ ghi nhận | Inventory đầy đủ tuyệt đối |
| Provenance | Nguồn và quy trình tạo artifact theo attestation | Build process không có lỗi hoặc dependency không có lỗ hổng |

Các lớp kiểm tra bổ sung cho nhau. Một release đáng tin cậy cần bằng chứng về identity, nội dung, nguồn gốc và rủi ro component; không nên dùng một kết quả thay cho tất cả.

## 10. Provenance: artifact được tạo ra như thế nào?

SBOM mô tả thành phần; provenance mô tả quá trình tạo artifact. Theo SLSA Build Provenance, attestation có thể liên kết:

- Builder/platform đã thực hiện build.
- Source repository và commit được dùng.
- Build definition và tham số.
- Dependency đã resolve nếu được ghi nhận.
- Output artifact và digest của nó.

Một provenance hữu ích cho release Maven Central nên gắn digest SHA-256 của POM/JAR/SBOM với commit/tag, workflow run, builder identity, toolchain và danh sách dependency đã resolve. Consumer hoặc release reviewer có thể đối chiếu digest này với artifact tải từ repository.

Provenance có giá trị khi được tạo bởi build platform đáng tin cậy và chữ ký/attestation được xác minh. Một JSON do chính script không tin cậy tự ghi ra không tự trở thành bằng chứng provenance đáng tin cậy.

### 10.1. Phân biệt provenance với chữ ký artifact

Chữ ký .asc thường xác nhận một file cụ thể được ký bởi khóa tương ứng. Provenance liên kết artifact với source và quy trình build. Một artifact có chữ ký hợp lệ vẫn có thể được tạo từ commit độc hại; một provenance mô tả build tốt vẫn cần xác minh digest để bảo đảm file đang kiểm tra đúng là output được attestation nói tới.

## 11. Đưa kiểm tra chuỗi cung ứng vào CI/CD

Một pipeline release có thể tổ chức các bước:

```mermaid
flowchart TD
    A["Checkout commit/tag đã bảo vệ"] --> B["Resolve dependencies"]
    B --> C["Build và test"]
    C --> D["Tạo dependency inventory và SBOM"]
    D --> E["SCA scan + kiểm tra policy"]
    E --> F{"Finding có cần chặn?"}
    F -->|"Có"| G["Dừng; vá hoặc exception có phê duyệt"]
    G --> B
    F -->|"Không"| H["Đóng gói candidate và tính digest"]
    H --> I["Tạo provenance"]
    I --> J["Ký artifact và SBOM/attestation theo policy"]
    J --> K["Kiểm tra bundle cuối"]
    K --> L["Upload Central Portal"]
    L --> M["Validation và release approval"]
    M --> N["Publish và xác minh digest công khai"]
```

### 11.1. Thời điểm scan

Không nên chỉ scan một lần trên nhánh main:

- **Pull request:** scan dependency thay đổi và cảnh báo sớm trước khi merge.
- **Nightly/scheduled:** scan lại lockfile/SBOM hiện tại vì advisory mới có thể xuất hiện dù source không đổi.
- **Release candidate:** scan đúng dependency và artifact chuẩn bị phát hành.
- **Sau publish:** giữ SBOM/provenance/release record để có thể tra cứu khi xuất hiện CVE mới.

Một release có thể không có finding tại thời điểm phát hành nhưng bị ảnh hưởng bởi advisory công bố sau đó. Vì vậy, lưu inventory và digest cho phép xác định release nào chứa component bị ảnh hưởng mà không phải đoán lại dependency graph cũ.

### 11.2. Scan đúng artifact cuối

Nếu pipeline build JAR, sau đó shade, relocate, repackage hoặc thêm resource, SBOM tạo quá sớm có thể không mô tả chính xác file cuối. Tạo SBOM sau bước tạo component cuối hoặc đối chiếu SBOM với artifact cuối. Với multi-module build, tạo BOM phù hợp cho từng module và/hoặc BOM tổng hợp; ghi rõ scope và completeness.

Đối với thư viện Maven Central, kiểm tra ít nhất:

- GAV, POM và dependency bắc cầu.
- JAR chính và các classifier phát hành.
- Shaded/embedded libraries nếu có.
- Plugin và toolchain được dùng để tạo artifact.
- SBOM và provenance gắn với đúng digest release candidate.
- Kết quả scan và nguồn dữ liệu tại thời điểm scan.

## 12. Chính sách release, ngoại lệ và bằng chứng

Không nên đặt chính sách đơn giản kiểu “có bất kỳ CVE nào thì fail” hoặc “scanner không báo thì pass”. Một policy có thể xét:

1. Mức severity và nguồn advisory.
2. Có exploit đã biết hay không.
3. Affected version range có khớp chính xác không.
4. Component có nằm trong runtime artifact không.
5. Reachability và exposure có bằng chứng gì.
6. Có fixed version hoặc mitigation không.
7. Finding là false positive hay còn đang điều tra.

Nếu chấp nhận ngoại lệ, ghi lại:

| Trường | Nội dung cần lưu |
| --- | --- |
| Finding | CVE/advisory, scanner, component GAV/PURL/hash |
| Quyết định | Accept risk, not affected, mitigate hoặc defer |
| Bằng chứng | Affected range, code path, cấu hình, vendor advisory, test |
| Chủ sở hữu | Người chịu trách nhiệm và người phê duyệt |
| Hạn xử lý | Ngày hết hạn hoặc ngày đánh giá lại |
| Biện pháp | Upgrade, patch, disable feature, network control hoặc monitoring |
| Phạm vi | Product version/release cụ thể được áp dụng |

Ngoại lệ phải có thời hạn và gắn với đúng component/version. Không tạo suppression chung cho một CVE ở mọi dự án hoặc mọi phiên bản nếu bằng chứng chỉ áp dụng cho một release.

## 13. Tình huống thực hành

### Tình huống 1: Scanner báo CVE cho dependency bắc cầu

Một thư viện phát hành report-core:1.4.0 có dependency bắc cầu parser-engine:2.3.1. Scanner báo CVE High với dải ảnh hưởng 2.0.0 đến 2.3.2; bản sửa là 2.3.3.

Hãy xác minh:

- Version thực tế có đúng là 2.3.1 không?
- Advisory có áp dụng đúng package Maven/PURL không?
- Component có nằm trong runtime graph và JAR cuối không?
- Public API của report-core có gọi đường code bị ảnh hưởng không?
- Có thể nâng cấp parser-engine lên 2.3.3 mà không phá tương thích không?

Nếu version bị ảnh hưởng và có bản sửa tương thích, ưu tiên nâng cấp dependency, chạy test tương thích và scan lại. Không dùng lý do “đây là dependency bắc cầu” để bỏ qua finding.

### Tình huống 2: CPE matching có vẻ sai

Scanner gán CPE của một sản phẩm khác cho artifact com.example:parser-engine:2.3.1. Tên gần giống nhưng vendor và mô tả advisory không khớp.

Hãy xác minh POM, supplier, PURL, manifest, hash và nội dung JAR. Nếu bằng chứng cho thấy component không phải sản phẩm trong advisory, tạo suppression giới hạn cho finding đó hoặc phát hành VEX phù hợp, kèm reviewer và ngày đánh giá lại. Không tắt toàn bộ CPE analyzer.

### Tình huống 3: Không có finding nhưng SBOM thiếu component

SBOM chỉ chứa dependency trong POM, trong khi JAR phát hành có một thư viện được shade.

Kết quả scan không đủ để kết luận artifact sạch. Cần inventory nội dung JAR, nhận diện shaded library, cập nhật quy trình tạo SBOM và quét lại. Lưu ý rằng shaded code có thể mang version khác hoặc đã được chỉnh sửa; cần thu thập bằng chứng nguồn gốc thay vì suy đoán version từ tên package.

### Tình huống 4: Advisory mới xuất hiện sau khi publish

Một CVE mới ảnh hưởng đến parser-engine:2.3.1, trong khi release report-core:1.4.0 đã ở Maven Central.

Tra cứu SBOM/provenance của release, xác định consumer/release nào có component bị ảnh hưởng, đánh giá reachability và exposure, rồi phát hành version sửa lỗi nếu cần. Không thể thay byte của release đã publish; cần version mới và thông báo phù hợp.

## 14. Bài tập tự kiểm tra

1. SBOM, SCA report và build provenance khác nhau ở điểm nào?
2. Vì sao dependency tree không luôn liệt kê đầy đủ component nằm trong JAR cuối?
3. GAV, PURL, CPE và SHA-256 giúp nhận diện component theo cách nào?
4. Vì sao CPE matching có thể tạo false positive?
5. Vì sao scanner không có finding không chứng minh sản phẩm không có lỗ hổng?
6. CVSS và EPSS cung cấp hai loại thông tin gì? Vì sao không nên dùng riêng một chỉ số để quyết định release?
7. Khi nào một finding có thể được xem là false positive và cần lưu bằng chứng nào?
8. VEX khác suppression của scanner như thế nào?
9. Dependency locking và dependency verification giải quyết vấn đề gì? Chúng có thay SCA không?
10. Vì sao SBOM cần được đối chiếu với artifact cuối sau shading/repackaging?
11. Provenance và chữ ký OpenPGP bổ sung cho nhau ra sao?
12. Nếu CVE được công bố sau khi release đã publish, nhóm nên xác định phạm vi ảnh hưởng bằng dữ liệu nào?

**Gợi ý trả lời:** (1) SBOM là inventory chuẩn hóa; SCA report là kết quả đối chiếu inventory với advisory; provenance mô tả nguồn và quy trình build. (2) Vì dependency có thể được shade, embed, load động hoặc thuộc toolchain/runtime ngoài graph. (3) GAV/PURL mô tả tọa độ package; CPE mô tả sản phẩm trong dữ liệu lỗ hổng; SHA-256 nhận diện byte cụ thể. (4) Vì scanner suy luận product identity từ evidence có thể mơ hồ. (5) Vì có thể thiếu inventory, mapping, advisory mới hoặc lỗ hổng chưa công bố. (6) CVSS mô tả severity theo vector; EPSS ước lượng tín hiệu/xác suất khai thác; cần thêm reachability và context. (7) Khi identity/version không khớp advisory và có bằng chứng độc lập; lưu finding, component identity, hash, advisory, lý do, reviewer và thời hạn. (8) Suppression điều khiển scanner bỏ qua finding; VEX trao đổi trạng thái ảnh hưởng có cấu trúc cho product/version. (9) Locking giữ version đã resolve; verification kiểm tra checksum/chữ ký; chúng không phát hiện CVE. (10) Vì SBOM tạo trước packaging có thể bỏ sót shaded component. (11) Chữ ký xác minh byte và khóa ký; provenance liên kết byte với source/builder/dependency. (12) Dùng SBOM, provenance, digest, version và release record để xác định sản phẩm/release bị ảnh hưởng.

## 15. Tài liệu tham khảo chính thức

- [OWASP Dependency-Check](https://owasp.org/projects/dependency-check): SCA, nhận diện dependency, CPE và CVE.
- [OWASP Dependency-Check — Suppressing False Positives](https://dependency-check.github.io/DependencyCheck/general/suppression.html): tạo suppression có phạm vi cho finding bị nhận diện sai.
- [CycloneDX Specification](https://cyclonedx.org/specification/overview/): chuẩn ECMA-424, component, dependency graph, vulnerability, VEX và completeness.
- [CycloneDX — SBOM Capability](https://cyclonedx.org/capabilities/sbom/): inventory component và quan hệ dependency.
- [OSV-Scanner Usage](https://google.github.io/osv-scanner-v1/usage/): quét lockfile và SBOM.
- [CISA — Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog): danh sách CVE có bằng chứng khai thác đã biết.
- [NIST — National Vulnerability Database](https://nvd.nist.gov/): CVE, CPE và dữ liệu đánh giá lỗ hổng.
- [SLSA — Build Provenance](https://slsa.dev/spec/v1.2/provenance): attestation về builder, source, dependency và artifact output.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): khóa version dependency đã resolve.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): xác minh checksum và chữ ký dependency.
- [Apache Maven — Dependency Plugin](https://maven.apache.org/plugins/maven-dependency-plugin/): xem dependency tree và thông tin dependency.

Kiểm tra chuỗi cung ứng có giá trị khi inventory, SBOM, scan, provenance và bằng chứng toàn vẹn cùng mô tả đúng release candidate. Hãy dùng kết quả scanner để đặt câu hỏi và ưu tiên điều tra; xác minh component identity, affected range, reachability và bối cảnh trước khi quyết định. Một báo cáo sạch chỉ phản ánh những gì công cụ nhận diện được tại thời điểm scan, không phải chứng nhận tuyệt đối rằng artifact không có rủi ro.
