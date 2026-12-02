# Mối liên hệ giữa mã nguồn, quá trình build, artifact và bản phát hành

## 1. Bốn mắt xích của một chuỗi phân phối phần mềm

Khi phát triển một tính năng, lập trình viên thường nhìn thấy **mã nguồn** trong Git. Tuy nhiên, máy chủ chạy ứng dụng ở môi trường production không nhất thiết lấy mã nguồn đó về rồi biên dịch lại. Trong quy trình DevOps có kiểm soát, hệ thống CI tạo ra một **artifact** từ một phiên bản mã nguồn cụ thể; artifact được lưu trong **repository** như Sonatype Nexus Repository; sau đó quy trình phát hành chọn đúng artifact đã được kiểm chứng để triển khai.

Có thể hình dung:

> **Mã nguồn** mô tả *cần xây dựng cái gì* → **build** thực hiện *quá trình tạo ra nó* → **artifact** là *kết quả có thể lưu trữ và phân phối* → **bản phát hành (release)** xác định *phiên bản đã được chấp thuận cung cấp hoặc đưa vào sử dụng*.

Ví dụ, nhóm phát triển một dịch vụ Java tên **catalog-api**:

- Git commit <code>abc1234</code> chứa mã nguồn và cấu hình build của tính năng.
- Pipeline CI lấy commit đó, nạp dependency qua Nexus, chạy Maven để biên dịch và kiểm thử.
- Build tạo <code>catalog-api-1.8.0.jar</code>; nhóm có thể đóng gói JAR này thành một Docker image.
- Maven artifact và Docker image được đưa vào các **hosted repository** phù hợp trên Nexus.
- Bản phát hành <code>1.8.0</code> tham chiếu chính xác những artifact đã đạt yêu cầu kiểm thử, kiểm tra bảo mật và phê duyệt.
- Hệ thống triển khai lấy image đã chọn từ registry để chạy ở staging hoặc production.

Trong chuỗi này, **Nexus là nơi lưu trữ, tổ chức, phân phối và kiểm soát artifact**. Git quản lý lịch sử mã nguồn; công cụ CI/build tạo và kiểm chứng artifact; cơ chế release/deployment quyết định phiên bản nào được phân phối và vận hành. Những công cụ này bổ trợ cho nhau nhưng giải quyết các trách nhiệm khác nhau.

## 2. Sơ đồ dòng chảy từ commit đến production

~~~mermaid
flowchart LR
    A["Git: commit/tag nguồn"] --> C["CI: resolve dependency, build"]
    B["Nexus proxy/group: dependency"] --> C
    C --> D["Artifact đầu ra"]
    D --> E["Test, scan, kiểm tra provenance"]
    E --> F["Nexus hosted: Maven/npm/Docker"]
    F --> G["Chọn artifact, ghi release manifest, phê duyệt"]
    G --> H["CD: lấy đúng artifact và triển khai"]
    H --> I["Staging / Production"]
~~~

Hai hướng truyền dữ liệu liên quan đến Nexus rất dễ bị nhầm:

1. **Đầu vào của build:** CI tải dependency (thư viện Java, gói npm, base image...) từ repository nhóm hoặc proxy. Nexus có thể sử dụng bản cache của nguồn bên ngoài theo chính sách proxy.
2. **Đầu ra của build:** CI xuất bản artifact của chính nhóm phát triển lên một repository **hosted** có quyền ghi phù hợp. Hệ thống CD hoặc người dùng khác tải artifact này về.

Nexus không tự biến mã nguồn thành chương trình thực thi. Build vẫn do Maven, npm, Docker, Gradle hoặc công cụ tương ứng thực hiện. Nexus đứng ở cả phía **cung cấp dependency** lẫn phía **tiếp nhận và phân phối kết quả build**.

## 3. Phân biệt các khái niệm dễ bị dùng lẫn nhau

| Khái niệm | Bản chất | Ví dụ | Câu hỏi truy vết |
|---|---|---|---|
| **Mã nguồn (source code)** | Tệp lệnh, cấu hình, kiểm thử và mô tả cách build, được quản lý theo phiên bản | Git commit <code>abc1234</code> | Phiên bản mã nguồn nào đã tạo ra kết quả này? |
| **Build** | Một lần thực thi quy trình lấy input, phân giải dependency, biên dịch/đóng gói và kiểm tra | CI run <code>#482</code>, Maven <code>package</code> | Công cụ, cấu hình và dependency nào đã tham gia? |
| **Artifact** | Kết quả của build có thể lưu trữ, kiểm tra và dùng lại | JAR, npm package tarball, Docker/OCI image | Đúng nội dung nhị phân nào được xuất bản? |
| **Artifact repository/registry** | Hệ thống lưu trữ, truy xuất, phân quyền, lưu giữ artifact | Nexus Maven hosted, npm hosted, Docker hosted | Artifact ở đâu và ai được đọc/ghi? |
| **Release** | Tập hợp phiên bản artifact cùng metadata, kiểm chứng và quyết định phát hành | Catalog API release <code>1.8.0</code> | Artifact nào được chấp thuận làm bản phát hành? |
| **Deployment** | Hành động đưa artifact hoặc cấu hình của một release vào môi trường chạy | Triển khai image lên Kubernetes | Môi trường nào đang chạy digest nào? |

**Build thành công không đồng nghĩa đã phát hành.** Một pipeline có thể tạo JAR vượt qua unit test nhưng chưa đạt kiểm thử tích hợp, quét lỗ hổng hoặc phê duyệt. Tương tự, **đẩy artifact lên Nexus cũng chưa tự động có nghĩa là đã release**: đó mới là hành động xuất bản một gói vào kho. Chính sách của tổ chức xác định khi nào artifact được coi là một bản phát hành.

**Release và deployment cũng khác nhau.** Một release có thể được tạo ra trước khi triển khai lên production; một release cũng có thể được triển khai nhiều lần lên nhiều môi trường. Trong mô hình có feature flag hoặc triển khai thử nghiệm, việc phần mềm đã được triển khai chưa chắc đồng nghĩa tính năng đã được mở cho tất cả người dùng.

## 4. Mã nguồn là đầu vào quan trọng, nhưng không phải đầu vào duy nhất

Một commit Git là điểm xuất phát để tái dựng build, nhưng **cùng commit chưa chắc tạo ra cùng artifact** nếu các đầu vào khác thay đổi. Đầu ra còn phụ thuộc vào:

- **Cấu hình build:** <code>pom.xml</code>, <code>package.json</code>, <code>Dockerfile</code>, profile, biến điều khiển tác vụ.
- **Dependency và phiên bản của chúng:** thư viện trực tiếp, thư viện bắc cầu, lockfile, base image, plugin build.
- **Toolchain:** phiên bản JDK, Maven, Node.js, compiler, hệ điều hành, kiến trúc CPU.
- **Tham số và môi trường build:** build arguments, thời điểm sinh metadata, locale, nguồn package, quyền truy cập.
- **Nguồn gốc và trạng thái dependency:** registry upstream, proxy cache, policy chặn gói và quy trình kiểm tra bảo mật.

Vì vậy, một quy trình có thể kiểm chứng được nên ghi tối thiểu **commit đầy đủ**, **CI run**, **phiên bản công cụ**, **định danh dependency**, **phiên bản artifact** và **checksum/digest đầu ra**. Khi yêu cầu cao hơn, nhóm sử dụng manifest dependency, SBOM (Software Bill of Materials), chữ ký và thông tin provenance/attestation để ghi nhận nguồn gốc quá trình build.

**Reproducible build** là mục tiêu làm cho các lần build từ cùng những đầu vào được cố định tạo ra kết quả tương đương, lý tưởng là giống hệt ở mức byte. Để tiến gần mục tiêu này cần khóa dependency, cố định toolchain và kiểm soát các dữ liệu thay đổi theo thời gian. Việc chỉ gắn Git tag không đảm bảo build có tính tái lập.

Một trường hợp thường gặp: mã nguồn không đổi, nhưng <code>Dockerfile</code> dùng base image gắn thẻ <code>latest</code>. Nếu image upstream đổi nội dung, hai lần build từ cùng commit có thể có kết quả khác nhau. Ghim dependency theo phiên bản cụ thể hoặc **digest** giúp giảm rủi ro này.

## 5. Nexus nằm ở đâu trong chuỗi build?

Sonatype Nexus Repository cung cấp nhiều định dạng kho. Ba kiểu repository cốt lõi thể hiện ba vai trò khác nhau:

| Kiểu repository | Vai trò trong chuỗi | Tình huống điển hình |
|---|---|---|
| **Hosted** | Lưu artifact do tổ chức sở hữu hoặc xuất bản trực tiếp | CI đẩy bản JAR <code>1.8.0</code> vào Maven hosted; đẩy image vào Docker hosted |
| **Proxy** | Truy cập và cache các gói từ nguồn upstream | Maven Central, npm public registry hoặc một Docker registry bên ngoài |
| **Group** | Tạo một điểm truy cập đọc từ nhiều repository thành viên theo cấu hình | Build dùng một Maven group để lấy thư viện nội bộ lẫn dependency công khai |

Quy tắc triển khai dễ nhớ là **build đọc dependency qua group/proxy và ghi artifact mới vào hosted tương ứng**. Không cấu hình một group repository thông thường như đích upload đầu ra của CI.

Ví dụ đối với Maven:

~~~text
CI / Maven
  ├─ tải dependency ──> Nexus maven-public (group)
  │                        ├─ maven-internal (hosted)
  │                        └─ maven-central (proxy)
  └─ xuất bản artifact ─> Nexus maven-releases (hosted)

CD / dịch vụ khác
  └─ tải catalog-api:1.8.0 từ endpoint được cấp quyền đọc
~~~

Các tên repository nêu trên **chỉ là ví dụ**; tên thực tế do người quản trị cấu hình. Cách truy cập registry, cổng hoặc reverse proxy của Docker cũng tùy cấu hình Nexus cụ thể. Không mặc định rằng địa chỉ tải Maven, npm và Docker có thể dùng thay cho nhau.

Repository **không phải Git repository**. Git chủ yếu lưu phiên bản mã nguồn và lịch sử thay đổi; artifact repository lưu gói có thể cài đặt hoặc chạy và hỗ trợ protocol riêng của từng hệ sinh thái. Đưa JAR hoặc image lớn vào lịch sử Git không thay thế được quản trị artifact theo phiên bản, quyền truy cập và chính sách lưu giữ.

## 6. Định danh phiên bản và định danh nội dung

Người vận hành cần biết cách tìm *đúng* artifact, không chỉ tìm theo tên dễ nhớ.

| Hệ sinh thái | Định danh thường dùng | Định danh kiểm tra nội dung |
|---|---|---|
| **Maven** | <code>groupId:artifactId:version</code>, có thể thêm classifier/packaging | Checksum SHA-256 (hoặc checksum do kho/công cụ cung cấp) của JAR/POM |
| **npm** | <code>@scope/package@version</code> hoặc <code>package@version</code> | Giá trị integrity/checksum của gói tarball |
| **Docker/OCI** | <code>registry/repository:tag</code> | <code>registry/repository@sha256:...</code> (manifest digest) |

Ví dụ Maven coordinate <code>com.example:catalog-api:1.8.0</code> biểu thị **tên và phiên bản logic**. Checksum của JAR là cách kiểm tra **byte nội dung** cụ thể. Với Docker, thẻ <code>1.8.0</code> là một tên tham chiếu dễ đọc, nhưng một số registry/policy cho phép thẻ bị cập nhật để trỏ đến image khác. Digest xác định chính xác manifest image đã được đẩy lên registry.

Do đó, ở môi trường nhạy cảm như production, bản ghi release nên lưu **cả tên phiên bản dễ hiểu lẫn checksum/digest thực tế**. Khi triển khai image, tham chiếu bằng digest giúp tránh kéo nhầm nội dung do tag thay đổi. Checksum phát hiện khác biệt dữ liệu; việc xác thực ai đã tạo hoặc phê duyệt artifact còn cần chữ ký, provenance và cơ chế kiểm soát tin cậy tương ứng.

Lưu ý: checksum của một tệp JAR không đồng nhất với digest của Docker image đóng gói JAR đó. Đây là **hai artifact khác nhau** với nội dung và định danh riêng, dù liên quan cùng một bản phát hành.

## 7. Ví dụ xuyên suốt: phát hành dịch vụ Java bằng Maven và Docker

Giả sử nhóm có repository Git chứa dự án Maven <code>catalog-api</code>, phiên bản <code>1.8.0</code> và một <code>Dockerfile</code> đóng gói JAR do Maven tạo. Một pipeline điển hình có thể được thiết kế theo trình tự sau.

### Bước 1 — Chốt nguồn và chuẩn bị môi trường build

Pipeline được kích hoạt tại commit đã xác định, ví dụ <code>abc1234</code>. CI lưu SHA đầy đủ của commit, mã job và phiên bản Maven/JDK. Build được cấu hình để lấy dependency từ Nexus Maven group, đồng thời khai báo hosted repository đích để upload qua Maven <code>distributionManagement</code> hoặc cơ chế tương đương.

Những thông tin xác thực cần thiết được cấp qua secret store và quyền của service account; không ghi tài khoản hoặc mật khẩu Nexus vào Git hay log CI.

### Bước 2 — Build, test và xuất bản artifact Java

Trong ví dụ này, dự án đã cấu hình Maven Deploy Plugin và quyền xuất bản đến Maven hosted. Lệnh minh họa:

~~~bash
# Lệnh chạy trong workspace đã checkout đúng commit
mvn -B -ntp clean deploy
~~~

Lifecycle Maven thực hiện các pha liên quan như biên dịch, kiểm thử, đóng gói và <code>deploy</code> artifact vào repository được cấu hình. Nếu kiểm thử hoặc bước bắt buộc thất bại, pipeline cần dừng và không phê duyệt artifact đó làm release. Một lần thực thi thành công có thể xuất bản:

~~~text
com.example:catalog-api:1.8.0
  ├── catalog-api-1.8.0.jar
  └── catalog-api-1.8.0.pom
~~~

Trong một pipeline thực tế, test tích hợp, kiểm tra giấy phép và quét lỗ hổng có thể là các stage trước hoặc sau build tùy thiết kế. **Cổng chấp thuận phát hành** phải tính đến kết quả của toàn bộ kiểm tra bắt buộc, chứ không chỉ exit code của lệnh Maven.

### Bước 3 — Đóng gói và đưa Docker image vào registry

Sau khi có JAR đạt yêu cầu, pipeline dùng JAR **từ chính lần build này** làm đầu vào đóng gói Docker image:

~~~bash
# Dockerfile của ví dụ sao chép target/catalog-api-1.8.0.jar
docker build -t nexus.example.internal:5000/team/catalog-api:1.8.0 .
docker push nexus.example.internal:5000/team/catalog-api:1.8.0
~~~

Trong ví dụ, <code>nexus.example.internal:5000</code> là endpoint Docker hosted giả định. Docker build có thể tạo một artifact mới từ JAR, hệ điều hành nền và cấu hình Dockerfile. CI ghi lại **digest image sau khi push** để release tham chiếu nội dung chính xác. Tổ chức có thể chỉ phân phối JAR, chỉ phân phối image, hoặc cả hai; lựa chọn tùy kiến trúc triển khai.

### Bước 4 — Ghi bản kê release và phê duyệt

Một release record/manifest tối thiểu có thể có dạng minh họa sau:

~~~yaml
release: catalog-api/1.8.0
source:
  repository: team/catalog-api
  commit: "FULL_GIT_COMMIT_SHA"
build:
  ci_run: "482"
artifacts:
  maven:
    coordinate: "com.example:catalog-api:1.8.0"
    jar_sha256: "SHA256_OF_PUBLISHED_JAR"
  container:
    image: "nexus.example.internal:5000/team/catalog-api"
    digest: "sha256:IMAGE_MANIFEST_DIGEST"
checks:
  tests: passed
  security_scan: passed
approval: approved
~~~

Đây là **định dạng minh họa**, không phải tệp cấu hình bắt buộc của Nexus hay một cú pháp chuẩn duy nhất của hệ thống phát hành. Giá trị SHA, digest, kết quả quét và phê duyệt phải lấy từ dữ liệu thật của pipeline. Nếu kiểm tra chưa diễn ra, không được điền <code>passed</code> theo suy đoán.

Release record liên kết **commit → lần build → artifact Maven → Docker image → quyết định phát hành**. Khi có sự cố, nhóm có thể truy về đúng mã nguồn và dependency thay vì chỉ dựa trên tên phiên bản.

### Bước 5 — Triển khai cùng artifact qua các môi trường

Quy trình CD có thể lấy image bằng digest đã lưu rồi triển khai tuần tự lên dev, staging và production. Mỗi môi trường có thể dùng cấu hình runtime riêng, chẳng hạn URL cơ sở dữ liệu, số lượng replica hoặc feature flag, nhưng **nội dung image được chọn giữ nguyên**.

~~~text
Nexus Docker hosted
  └─ catalog-api@sha256:IMAGE_MANIFEST_DIGEST
       ├─ deploy dev
       ├─ deploy staging -> kiểm thử nghiệm thu
       └─ deploy production -> giám sát / rollback khi cần
~~~

Nếu stage staging chạy tốt nhưng production gặp lỗi, có thể so sánh digest giữa hai môi trường trước khi điều tra cấu hình hoặc hạ tầng. Nếu ứng dụng thất bại sau phát hành, rollback về digest của bản đã được xác nhận trước đó thường an toàn và truy vết tốt hơn việc build lại từ commit cũ ngay lúc sự cố.

## 8. Vì sao nguyên tắc “build once, deploy many” quan trọng?

**Build once, deploy many** nghĩa là cùng **một artifact đã được kiểm tra** được sử dụng xuyên suốt quá trình đẩy qua các môi trường. Khi chuyển từ staging lên production, pipeline chủ yếu thay đổi **đích triển khai** và cấu hình runtime; nó không âm thầm biên dịch lại source code thành một image khác.

Nếu build lại cho production, nhiều biến số có thể thay đổi: phiên bản dependency không bị khóa, base image upstream, plugin build, thời điểm phát hành, hoặc cấu hình build khác với staging. Khi đó kết quả kiểm thử staging chưa chắc áp dụng cho artifact ở production.

Phân biệt hai cách tổ chức quy trình:

| Cách làm | Hệ quả |
|---|---|
| Build lại riêng cho dev, staging, production | Có nguy cơ các môi trường chạy byte khác nhau dù cùng version hiển thị |
| Build một lần, lưu trên Nexus, tham chiếu checksum/digest để triển khai | Kiểm tra và phê duyệt gắn với cùng artifact; dễ truy vết và rollback |
| Cho phép ghi đè artifact cùng version hoặc Docker tag mà không kiểm soát | Khó chắc chắn version đang chạy tương ứng nội dung đã kiểm tra |
| Áp dụng chính sách version bất biến và lưu release manifest | Tăng khả năng kiểm toán và tránh thay đổi ngoài quy trình |

Trong hệ sinh thái Maven, có thể dùng version dạng <code>1.8.1-SNAPSHOT</code> cho các bản đang phát triển và <code>1.8.1</code> cho bản release ổn định. Snapshot có thể được cập nhật qua các lần build theo semantics/cấu hình repository; artifact release nên có chính sách không cho redeploy/ghi đè khi đã công bố. Với Docker, tag chỉ là tham chiếu; digest mới là định danh nội dung nên được ghi lại.

Nexus hỗ trợ các lựa chọn cấu hình về quyền ghi và quy tắc redeploy ở từng định dạng repository. Cần kiểm tra chính sách thực tế của hosted repository; không giả định mọi artifact mặc định bất biến.

## 9. “Promotion” liên hệ thế nào với release?

**Promotion** là việc chuyển một artifact đã được kiểm chứng qua các mức tin cậy hoặc trạng thái của quy trình phát hành, ví dụ từ candidate sang approved/release. Điều cốt lõi là **giữ nguyên nội dung artifact** được chọn.

Tùy quy trình và tính năng Nexus đang sử dụng, tổ chức có thể:

- Dùng cùng một hosted repository và thay đổi trạng thái chấp thuận trong hệ thống CI/CD hoặc release management.
- Tổ chức repository/đường phân phối khác nhau cho candidate và release, thực hiện copy/promotion có kiểm tra checksum.
- Dùng chính sách phân quyền và khoá ghi để ngăn artifact chưa được duyệt đi vào kênh phát hành.

Không nên giả định mọi phiên bản/edition của Nexus đều có sẵn một cơ chế staging/promotion tự động như nhau. Cần xác nhận khả năng cụ thể của phiên bản Nexus và công cụ CI/CD hiện hành.

**Promotion không phải rebuild**. Khi promotion làm thay đổi nội dung gói, đó là artifact mới và phải có định danh, kiểm tra cùng lịch sử tương ứng. Với Docker image, các thao tác retag hoặc sao chép qua registry cần xác minh digest thực tế sau thao tác thay vì chỉ so sánh tên tag.

## 10. Những kiểm soát giúp chuỗi phát hành đáng tin cậy

### Truy vết từ nguồn đến artifact

Mỗi artifact cần có liên kết đến commit, pipeline run và version. CI lưu kết quả test, scan, SBOM nếu áp dụng, checksum/digest và thời điểm publish. Release record xác định artifact nào đã được phê duyệt; công cụ triển khai báo lại artifact/digest đang chạy.

### Bảo vệ khả năng toàn vẹn

Nên tránh ghi đè release artifact, hạn chế push trực tiếp từ máy cá nhân và chỉ cho phép các job được ủy quyền xuất bản lên hosted. Các bước kiểm tra checksum giúp phát hiện nội dung thay đổi ngoài dự kiến; signing/provenance hỗ trợ xác thực nguồn gốc khi mô hình tin cậy yêu cầu.

### Phân quyền tối thiểu

CI build thường cần quyền đọc dependency từ group/proxy và quyền ghi lên hosted đích. CD thường chỉ cần quyền đọc artifact đã được phát hành. Tài khoản quản trị Nexus không nên được dùng làm credential chung của mọi pipeline. Sử dụng secret store, HTTPS/TLS và cơ chế xoay vòng token theo quy định nội bộ.

### Quản lý dependency và rủi ro chuỗi cung ứng

Proxy cache giúp ổn định tốc độ truy cập và tạo điểm kiểm soát dependency, nhưng **cache không đồng nghĩa dependency an toàn**. Pipeline vẫn cần đánh giá nguồn gốc gói, lỗ hổng, giấy phép, dependency confusion và chính sách tiếp nhận bản cập nhật. Khóa phiên bản dependency và kiểm soát đường phân giải từ các hosted/proxy trong group giúp giảm biến động của build.

### Retention, sao lưu và khôi phục

Artifact tạm, bản snapshot và các gói không còn được tham chiếu có thể chịu chính sách dọn dẹp. Ngược lại, artifact liên quan release đang vận hành hoặc cần rollback phải được giữ đủ lâu theo chính sách. Khi thiết kế cleanup và backup Nexus, cần bảo toàn khả năng truy xuất artifact, cấu hình, metadata liên quan và tài liệu release. Không xoá artifact đang được môi trường hoặc quy trình khôi phục phụ thuộc vào.

## 11. Chẩn đoán vấn đề theo từng mắt xích

| Triệu chứng | Mắt xích cần kiểm tra trước | Hướng xác minh |
|---|---|---|
| Git có commit mới nhưng application vẫn là bản cũ | Trigger CI, release approval, CD | Commit có tạo build không? Release record chọn đúng artifact chưa? Môi trường chạy digest nào? |
| Build thất bại khi tải dependency | Build → Nexus group/proxy | Dependency coordinate, cấu hình mirror/registry, quyền đọc, upstream, trạng thái cache |
| Build thành công nhưng CD không tìm thấy gói | Publish → Nexus hosted → CD | Job có upload chưa, đúng hosted/format/path/version chưa, CD có quyền đọc không? |
| Cùng version nhưng checksum JAR khác hoặc image digest khác | Tính bất biến artifact | Có redeploy, build lại, retag hoặc thay đổi dependency không? |
| Staging ổn nhưng production không ổn | CD, runtime configuration, artifact | So sánh digest thực chạy; nếu giống nhau, điều tra môi trường, secret và cấu hình runtime |
| Rollback thất bại vì phiên bản cũ không còn | Retention và recovery | Artifact trước đó còn trên Nexus/backup không? Cleanup có xóa gói vẫn cần cho rollback? |

Khi phân tích sự cố, nên điều tra theo chuỗi **commit → CI run → artifact checksum/digest → Nexus repository → release record → trạng thái deployment**. Cách này xác định nhanh sự cố nằm ở nguồn, quá trình build, phân phối artifact hay runtime, tránh quy kết nhầm rằng lỗi nào cũng do mã nguồn.

## 12. Checklist cho một bản phát hành có thể truy vết

Trước khi đưa phần mềm vào môi trường quan trọng, người vận hành có thể kiểm tra:

1. **Nguồn:** Có commit SHA đầy đủ và phiên bản/nhánh/tag nguồn tương ứng không?
2. **Build:** Có CI run, cấu hình build, toolchain và dependency được ghi nhận không?
3. **Chất lượng:** Các kiểm thử, scan, policy bắt buộc đã đạt và có bằng chứng chưa?
4. **Artifact:** Đã lưu đúng định dạng hosted repository trên Nexus; đã ghi checksum JAR/npm tarball hoặc Docker digest chưa?
5. **Release:** Bản phát hành ghi rõ artifact cụ thể và trạng thái phê duyệt chưa?
6. **Deployment:** Dev/staging/production có kéo đúng artifact được duyệt, tránh build lại ngoài quy trình không?
7. **Vận hành:** Artifact còn được giữ để kiểm toán và rollback; quyền đọc/ghi được cấp tối thiểu chưa?

Điểm nối quan trọng nhất giữa **mã nguồn, build, artifact và bản phát hành** là **danh tính và tính toàn vẹn của kết quả build**. Khi mỗi release chỉ đến một artifact có thể xác minh trên Nexus, nhóm có thể trả lời ba câu hỏi thiết yếu: *phần mềm này được tạo từ đâu, đã được kiểm tra như thế nào và chính xác cái gì đang chạy ở production?*
