# Xác định ranh giới trách nhiệm giữa Nexus, công cụ build và CI

## Mục tiêu bài học

Sonatype Nexus Repository, công cụ build và nền tảng CI cùng tham gia vào quá trình phát hành phần mềm, nhưng có **ba phạm vi trách nhiệm khác nhau**:

- **Nexus Repository** lưu trữ, làm proxy/cache, phân quyền, giữ metadata, quản lý vòng đời và phân phối artifact/dependency qua các repository.
- **Công cụ build/package manager** (Maven, Gradle, npm, Docker/BuildKit...) đọc cấu hình dự án, resolve dependency, biên dịch, kiểm thử, đóng gói và tạo ra nội dung để phát hành.
- **CI (Continuous Integration)** quyết định **khi nào, ở đâu, với điều kiện gì** các thao tác build, test, scan, publish được gọi; cấp cấu hình/secret an toàn, thu thập kết quả và điều phối workflow.

Bài học trong chương **Kiến trúc và dữ liệu** giúp bạn thiết kế đường đi artifact giữa hosted/proxy/group, phân chia quyền sở hữu giữa DevOps, developer và nhóm release, đồng thời xác định đúng nơi xử lý khi pipeline gặp lỗi.

Sau bài này, bạn có thể vẽ luồng dependency và artifact trong Maven/npm/Docker, xây ma trận trách nhiệm, thiết kế ranh giới quyền truy cập/retention/backup và giải thích được vì sao “build thành công” chưa có nghĩa “artifact đã được lưu vào Nexus” hoặc “đã được triển khai”.

## 1. Toàn cảnh kiến trúc

Giả sử một nhóm có ứng dụng Java: mã nguồn và cấu hình build ở Git; GitLab CI hoặc GitHub Actions chạy Maven; Maven đọc dependency từ Nexus; bản JAR đã qua kiểm thử được publish tới Nexus; một job CD lấy bản này để triển khai.

~~~mermaid
flowchart TD
    Git["Git: source, POM, Dockerfile, pipeline config"] -->|Commit/PR/tag| CI["CI: trigger, runner, gate"]
    CI -->|Chạy lệnh và cấp credential| Build["Maven / npm / Docker"]
    Build -->|Resolve| Group["Nexus group: endpoint đọc"]
    Group --> Hosted["Hosted: gói nội bộ"]
    Group --> Proxy["Proxy: cache dependency ngoài"]
    Proxy <-->|Upstream request| Public["Registry công cộng"]
    Build -->|Test/package| Artifact["JAR, npm package, image"]
    Artifact -->|Publish vào hosted| Release["Nexus hosted: bản phát hành"]
    CI -->|Điều kiện deploy đã đạt| CD["CD: chọn release/rollout"]
    CD -->|Lấy bản theo version/digest| Release
    CD --> Runtime["Kubernetes / VM / runtime"]
~~~

**Nguyên tắc:** Build tool *tạo* và *sử dụng* artifact; Nexus *giữ và phân phối* artifact; CI *điều phối việc tạo, kiểm thử và công bố* artifact. Với CD, việc triển khai và rollback là công việc của quy trình triển khai và nền tảng đích, không phải hành vi tự động của Nexus.

### Một gói có thể là artifact và dependency

JAR `com.example:payments-core:1.2.0` được pipeline nhóm A upload vào hosted là **artifact đầu ra** của A. Khi nhóm B thêm tọa độ này vào POM, cùng file đó là **dependency đầu vào** của B. Nexus lưu và cung cấp một gói; thuật ngữ artifact/dependency tùy cách mỗi pipeline sử dụng.

Nexus cũng không thay Git. Mã nguồn, lịch sử commit và review ở SCM; Nexus giữ các gói, image, metadata của repository theo format. CI có thể giữ artifact **tạm thời** giữa các job, nhưng kho artifact phát hành dùng chung có các yêu cầu riêng về truy xuất, phân quyền, retention và khôi phục.

## 2. Bảng phân định trách nhiệm

| Nhiệm vụ | Nexus Repository | Build tool / package manager | CI / CD |
|---|---|---|---|
| Chọn dependency và version | Cung cấp dữ liệu qua repository | **Đọc manifest/lockfile, quyết định gói cần tải** | Checkout đúng commit và truyền cấu hình client |
| Resolve/download package | **Trả dữ liệu từ hosted, proxy/cache, group**; áp quyền truy cập | **Phát sinh yêu cầu tải, kiểm tra phiên bản/metadata** | Cung cấp mạng, runner, URL, secret đọc |
| Compile, lint, test | Không thực hiện build | **Thực thi** lifecycle, script hoặc Docker build | **Khởi chạy, xét pass/fail**, lưu test report |
| Tạo artifact | Không biên dịch mã nguồn | **Đóng gói JAR/WAR, npm tgz, OCI image...** | Chọn toolchain, tham số, thời điểm |
| Publish bản phát hành | **Xác thực và lưu** artifact vào hosted | **Upload** bằng plugin hoặc client phù hợp | **Áp gate:** branch/tag/approval và credential ghi |
| Quản lý hosted/proxy/group | **Cấu hình và vận hành repository** | Sử dụng đúng endpoint | Phân phối config chuẩn tới runner |
| Repository authorization | **Thực thi role/privilege** | Đưa token khi kết nối | **Cấp secret đúng job và scope** |
| Security policy | Có thể kiểm soát nội dung theo tính năng và tích hợp được triển khai | Tạo SBOM, checksum, chữ ký hoặc chạy scan theo công cụ | **Chặn bước tiếp theo khi policy/test không đạt** |
| Retention và cleanup | **Thực thi** chính sách dọn dữ liệu và quản lý blob | Không phải nơi giữ lịch sử release | Có thể gọi tác vụ theo quy trình được phê duyệt |
| Backup/restore Nexus | Dữ liệu metadata, database, blob store cần được bảo vệ | Không sở hữu bản sao authoritative của kho | Có thể điều phối job; **đội vận hành Nexus** chịu trách nhiệm chiến lược và diễn tập |
| Deploy/rollback | Cung cấp artifact phiên bản cụ thể | Có thể sinh manifest/cấu hình | **CD quyết định** môi trường, rollout, rollback và trạng thái triển khai |

Đây là ranh giới giữa **thành phần kỹ thuật**. Trong tổ chức, nhóm Platform/DevOps thường sở hữu Nexus và runner, developer sở hữu build script, nhóm phát hành/SRE sở hữu policy deploy. Tên đội có thể thay đổi; điều quan trọng là một tác vụ có người chịu trách nhiệm và hợp đồng đầu vào/đầu ra rõ ràng.

## 3. Ranh giới hosted, proxy và group

Ba loại repository ảnh hưởng trực tiếp đến cách build tool tương tác với Nexus:

| Loại | Nexus chịu trách nhiệm | Build tool/CI cần làm gì? |
|---|---|---|
| **Hosted** | Lưu artifact được nội bộ publish, cung cấp URL đọc/ghi theo privilege | Build tool đóng gói rồi upload; CI giới hạn job được quyền ghi |
| **Proxy** | Kết nối registry ngoài, quản lý cache, trả metadata và gói theo cấu hình | Resolver yêu cầu dependency qua URL proxy/group; dự án khai báo phiên bản |
| **Group** | Tổng hợp các member theo format, cấp một URL đọc và thứ tự ưu tiên | Client dùng endpoint đọc thống nhất; không mặc định publish vào group |

Ví dụ đường đọc Maven: `https://nexus.example.org/repository/maven-public/` là group gồm `maven-releases`, `maven-snapshots` nếu phù hợp và `maven-central-proxy`. Đường ghi Maven release đi tới `https://nexus.example.org/repository/maven-releases/` là hosted.

Một lỗi thiết kế thường gặp là coi group như “thư mục chứa gói”. Group là **điểm truy cập tổng hợp**; dữ liệu thật nằm ở member hosted/proxy. Thứ tự member và nguồn upstream cần được kiểm soát để hạn chế lấy nhầm package trùng tọa độ hoặc dependency confusion.

Nexus có thể định tuyến Docker/OCI qua registry hostname, cổng và TLS connector riêng; **không tự suy ra endpoint Docker** từ cấu trúc URL Maven/npm. Từng format và khả năng publish qua group có đặc thù triển khai, phải kiểm tra tính năng thực tế thay vì áp một cấu hình cho mọi client.

### Trách nhiệm khi upstream lỗi

Nếu Maven yêu cầu một package nhưng upstream bị gián đoạn, Nexus proxy có thể phục vụ nội dung đang có trong cache theo trạng thái cache/chính sách. Nếu gói chưa có, việc resolve có thể thất bại. Nexus không thể tạo dependency không tồn tại. CI nên có timeout/retry có giới hạn; đội Platform theo dõi upstream, DNS, TLS, cache và năng lực Nexus; nhóm dự án kiểm tra tọa độ gói, version và các lựa chọn dependency.

## 4. Vòng đời artifact: ai sở hữu từng bước?

### Bước 1 — Khai báo và khóa đầu vào

Developer định nghĩa dependency và version trong `pom.xml`, `build.gradle`, `package.json`/`package-lock.json`, Dockerfile hoặc manifest tương ứng. Build tool giải quyết dependency theo các khai báo đó và cấu hình repository. Nexus **không quyết định sửa version để build pass**.

Ví dụ npm dùng `npm ci` để cài theo lockfile; Nexus npm proxy/group cung cấp các package được yêu cầu. Với Maven, `groupId:artifactId:version` và dependency graph do Maven giải. Với Docker, base image có thể được pin bằng tag hoặc digest, còn registry trả đúng manifest/layer phù hợp.

Nếu cần build tái lập, phải kiểm soát **dependency version, lockfile, toolchain, base image, tham số build và môi trường**. Lưu JAR trong Nexus giúp tái sử dụng bản đã build, nhưng không tự biến mọi lần build lại thành kết quả byte-for-byte giống nhau.

### Bước 2 — Chạy build và kiểm thử

CI nhận sự kiện commit/PR/tag, checkout revision, chọn runner/container, truyền Java/Node version và thực hiện lệnh:

~~~bash
# Ví dụ lệnh riêng theo dự án
mvn -B -ntp verify
npm ci
npm test
npm run build
docker build -t registry.example.org/team/payments:1.4.0 .
~~~

Các lệnh này chỉ là **ví dụ cho từng workflow**, không phải một script áp dụng tuần tự cho mọi dự án. Maven/npm/Docker làm công việc build; CI đọc exit code, xuất log và test report, quyết định có cho bước sau chạy hay không.

Nexus không sở hữu unit test, không thay thế máy runner và không tự kích hoạt pipeline theo commit Git. Nếu compile hoặc test fail sau khi tải dependency thành công, nên kiểm tra mã nguồn, lệnh build và môi trường runner trước tiên.

### Bước 3 — Publish bằng danh tính riêng

CI xác định điều kiện publish, chẳng hạn chỉ job chạy trên release tag được bảo vệ mới có quyền ghi vào `maven-releases`. Maven Deploy Plugin, `npm publish` hoặc `docker push` là client gửi nội dung tới Nexus; Nexus kiểm tra quyền và lưu dữ liệu.

Nên dùng hai danh tính riêng: **read-only** cho PR/build và **publish-only vào hosted cụ thể** cho release. Không đặt admin token Nexus trong mọi runner. Token nên được lấy từ secret store, không in vào log, không commit vào Git và được xoay vòng khi cần.

Bản release cần có định danh rõ ràng: version cố định với Maven/npm, image digest với OCI. Nếu cho phép ghi đè cùng tên/phiên bản, một job cũ có thể khiến production tải nội dung mới mà vẫn mang nhãn cũ; nên bật chính sách tránh overwrite khi format và repository hỗ trợ.

### Bước 4 — Kiểm chứng, phân phối và triển khai

CI có thể ghi nhận build ID, commit SHA, test report, checksum, SBOM, chữ ký/attestation khi công cụ của tổ chức hỗ trợ. Nexus lưu và phân phối những artifact/metadata được publish; việc **xác minh chữ ký và provenance** phải được thực hiện ở các bước tiêu thụ theo chính sách. Có package trong repository **không đồng nghĩa đã vượt kiểm tra bảo mật**.

CD nhận định danh artifact đã chấp thuận, truy xuất từ Nexus và triển khai đến Kubernetes/VM. Nguyên tắc **build once, deploy many** khuyến khích triển khai cùng một binary/image đã kiểm thử qua staging và production. CD sở hữu approval, rollout, health check, rollback; Nexus chỉ phục vụ artifact.

## 5. Ví dụ Maven: endpoint đọc khác endpoint ghi

### POM xác định nơi publish

Trong dự án Maven, khai báo `distributionManagement` cho bản release:

~~~xml
<project>
  <!-- groupId, artifactId, version và cấu hình build khác -->
  <distributionManagement>
    <repository>
      <id>nexus-releases</id>
      <url>https://nexus.example.org/repository/maven-releases/</url>
    </repository>
  </distributionManagement>
</project>
~~~

Nếu phát hành snapshot, cấu hình thêm `snapshotRepository` vào hosted snapshot và cấp quyền tương ứng. Không đưa password/token vào POM.

### Runner có settings.xml riêng

~~~xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus-read</id>
      <mirrorOf>external:*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_TOKEN}</password>
    </server>
  </servers>
</settings>
~~~

`NEXUS_USER` và `NEXUS_TOKEN` là biến do CI cấp từ secret; `id` trong `servers` phải khớp `distributionManagement.repository.id` khi publish. Ở job chỉ kiểm thử, có thể dùng settings không chứa credential ghi. Cần xác minh mirror với các plugin/dependency repository đặc biệt của dự án.

**Luồng PR:**

~~~text
CI nhận PR → checkout commit → tạo settings đọc
→ chạy mvn -B -ntp -s settings.xml verify
→ thu test report → kết luận pass/fail
~~~

**Luồng phát hành:**

~~~text
CI nhận tag được bảo vệ → checkout revision đã chấp thuận
→ cấp credential ghi chỉ cho maven-releases
→ chạy mvn -B -ntp -s settings.xml deploy
→ kiểm tra tọa độ bản release và log upload
→ ghi nhận commit/version/checksum, thu hồi credential tạm
~~~

`mvn verify` **không có nhiệm vụ upload release**; `mvn deploy` thực hiện lifecycle cần thiết và gọi plugin publish. Nếu tách `verify` và `deploy` thành các job khác nhau, lưu ý `deploy` có thể chạy lại các pha build: phải quyết định rõ chiến lược giữ đúng artifact đã kiểm thử (chẳng hạn upload/promotion artifact đã tạo) thay vì vô tình biên dịch ra bản khác.

## 6. Ví dụ npm và Docker

### npm — cài qua group, publish vào hosted

~~~bash
npm config set registry https://nexus.example.org/repository/npm-all/
npm ci
npm test
npm run build
~~~

Dự án sở hữu `package.json`, lockfile và `version`. CI chạy build, còn Nexus cung cấp npm group/cache. Khi publish package nội bộ, cấu hình riêng URL của **npm hosted** và token write; không giả định group nhận upload. Xem lại thứ tự cấu hình `.npmrc`, registry scope và quyền truy cập; không đưa token vào `.npmrc` lưu cùng source code.

### Docker — build và push image

Giả sử `registry.example.org` đã được cấu hình làm Docker hosted endpoint của Nexus với TLS hợp lệ:

~~~bash
docker build -t registry.example.org/team/payments:1.4.0 .
printf '%s' "$NEXUS_DOCKER_TOKEN" |
  docker login registry.example.org \
    --username "$NEXUS_DOCKER_USER" --password-stdin
docker push registry.example.org/team/payments:1.4.0
~~~

Docker/BuildKit tạo image và thực hiện push; Nexus nhận manifest/layer; CI giới hạn lệnh push ở release job được bảo vệ; CD triển khai image. Ghi **digest** sau push và dùng digest khi triển khai để tránh thay đổi đích của tag. Với base image bên ngoài, cần thiết kế luồng proxy/cache registry phù hợp và kiểm soát quyền truy cập Internet.

## 7. Ranh giới bảo mật, retention và khôi phục

### Ai bảo vệ cái gì?

| Mục tiêu | Chủ trì | Ví dụ biện pháp |
|---|---|---|
| Quyền đọc/ghi repository | Quản trị Nexus + quản trị danh tính | RBAC, service account, privilege trên hosted/group |
| Job nào được cấp token ghi | CI/Release owner | Protected tag, approval, secret scoped |
| Dependency an toàn và được cấp phép | Security/Platform + developer | Scan, policy gate, Firewall/IQ theo quyền và cấu hình |
| Độ tin cậy của artifact | Developer/Build + Security | Kiểm thử, checksum, ký, attestation, SBOM |
| Lưu giữ/khôi phục repository | Platform/Nexus owner + release owner | Retention, backup DB và blob nhất quán, diễn tập restore |
| Truy xuất release trong production | CD/Release owner | Pin version/digest, audit triển khai, rollback |

**Nexus không mặc định quét và chặn mọi package nguy hiểm.** Chức năng policy intake/quarantine cần tính năng và tích hợp tương ứng (chẳng hạn Repository Firewall/IQ, tùy edition), được cấu hình trên đúng repository. CI có thể chạy scan riêng và dừng workflow nếu kết quả không đạt; developer vẫn phải sửa dependency hoặc xử lý ngoại lệ theo quy trình.

**Cache build khác cache repository.** Runner có thể cache `~/.m2`, npm cache hoặc Docker layers để tăng tốc một job; Nexus proxy/cache gói ở điểm phân phối trung tâm. Cache của runner có thể bị xóa khi runner mới được tạo, trong khi Nexus vẫn giữ metadata/content theo chính sách. Không coi runner cache là backup Nexus.

**HA khác backup.** Nếu Nexus có nhiều node hoặc replication, xóa nhầm, lỗi metadata hay corruption vẫn có thể tác động toàn hệ thống. Backup phải bao gồm metadata/database và blob nhất quán, có tài liệu khôi phục, kiểm thử RPO/RTO và chính sách lưu giữ release phục vụ rollback. CI có thể lên lịch tác vụ, nhưng đội vận hành Nexus chịu trách nhiệm kết quả restore.

**Cleanup cần gắn với vòng đời phát hành.** Đội Nexus quản lý cleanup policy và storage, nhưng nhóm ứng dụng phải định nghĩa bản nào vẫn dùng cho production, rollback hoặc tuân thủ. Một job xóa mọi artifact “cũ hơn 30 ngày” có thể làm CD không còn bản để rollback; cần rà soát yêu cầu retention với release owner trước khi bật tác vụ.

## 8. Tìm đúng nơi xử lý khi pipeline lỗi

Khi pipeline thất bại, hãy tìm **ranh giới đầu tiên không đạt**. Cùng một HTTP status có nhiều nguyên nhân; bảng là định hướng điều tra, không thay log.

| Triệu chứng | Kiểm tra trước | Nhóm/thành phần chủ trì |
|---|---|---|
| Dependency không tồn tại | Tên/version, manifest/lockfile, group member/order, upstream | Developer + Nexus |
| `401 Unauthorized` | CI cấp token chưa, token hết hạn, cấu hình client, URL endpoint | CI/Secret owner + Nexus |
| `403 Forbidden` lúc publish | Role/privilege write trên hosted, loại repo, publish gate | Nexus + Release |
| `404 Not Found` khi tải | Tọa độ gói, path, group member, proxy upstream, quyền | Developer + Nexus |
| `5xx` hoặc timeout | Nexus health, DB/blob, network/DNS/TLS, upstream rate limit | Platform/Nexus + Network |
| Compile/test fail sau khi tải gói thành công | Log compiler/test, toolchain, cấu hình build, runner | Developer / Build |
| CI xanh nhưng không thấy JAR trên Nexus | Đã chạy `deploy` chưa, URL hosted và log publish? | CI + Build + Nexus |
| Image đã push nhưng runtime vẫn chạy bản cũ | CD manifest, version/tag/digest, trạng thái rollout | CD/Runtime owner |
| Hết dung lượng Nexus hoặc dữ liệu cache lớn | Blob stores, cleanup tasks, retention, mức sử dụng proxy | Platform/Nexus |
| Không thể rollback vì thiếu artifact | Bản có còn ở repository, cleanup, backup, release retention | Release + Nexus |

**Tình huống A:** Pipeline Maven báo `401` ở bước resolve dependency, chưa tới `compile`. Hãy kiểm tra `settings.xml`, mirror, quyền đọc và token, sau đó đối chiếu log Nexus. Sửa unit test hoặc tăng CPU runner không giải quyết được bước xác thực.

**Tình huống B:** `mvn verify` thành công nhưng Nexus không có JAR mới. Đây có thể là behavior đúng vì chỉ chạy verify. Cần xác nhận CI có bước publish, `distributionManagement` trỏ đúng hosted, và credential publish đủ quyền.

**Tình huống C:** Docker push thành công, Kubernetes không cập nhật image. Kiểm tra CD rollout, image reference/digest, cấu hình manifest và trạng thái runtime. Nexus lưu image thành công chưa đồng nghĩa hệ thống đã deploy.

### Thu thập bằng chứng theo một quy trình

1. Ghi **commit SHA, job ID, version/digest, timestamp**, tên repository và bước pipeline thất bại.
2. Trích log phù hợp (resolver, build/test, upload, CD), che token/password trước khi chia sẻ.
3. Kiểm tra endpoint và danh tính tương ứng, không dùng admin token để thử thay cho service account.
4. Đối chiếu CI log với Nexus access/server log và tình trạng upstream khi cần.
5. Xác định owner xử lý, lưu nguyên nhân gốc và bổ sung cảnh báo hoặc runbook sau khi khắc phục.

## 9. Hợp đồng tích hợp và checklist triển khai

Một thiết kế có thể vận hành cần ghi rõ **interface contract** giữa các thành phần:

| Ranh giới | Thông tin cần thống nhất |
|---|---|
| Build → Nexus đọc | Group/registry URL, format, mirror/`.npmrc`, TLS, credential, retry/timeout |
| Build → Nexus ghi | Hosted URL, version/digest, điều kiện overwrite, role publish và checksum |
| CI → Build | Runner image/toolchain, câu lệnh, network, cache, secret, test/artifact output |
| CI → Release/CD | Branch/tag được bảo vệ, approval, artifact ID/digest, SBOM/provenance, rollback |
| Platform → Các nhóm sử dụng | Repository owner, SLO, dung lượng, retention, backup/restore và kênh incident |

Checklist trước khi mở pipeline production:

- [ ] Hosted/proxy/group đúng format và nguồn, thứ tự member đã được xem xét.
- [ ] Runner và developer lấy package qua endpoint kiểm soát, không vô tình bypass Nexus.
- [ ] PR job chỉ có quyền đọc; job publish chỉ có quyền ghi đúng hosted đích và chỉ chạy với release đủ điều kiện.
- [ ] Build script, lockfile và toolchain có owner rõ ràng; artifact được định danh bằng version/digest.
- [ ] Build/test/report và scan/policy gate được thực thi, có quy trình xử lý gói bị chặn.
- [ ] CD chỉ triển khai bản đã chấp thuận, có thể lặp lại và rollback.
- [ ] Đã kiểm thử cleanup, backup/restore, giám sát dung lượng và xử lý upstream lỗi.
- [ ] Runbook ghi đúng đội chịu trách nhiệm ở từng điểm giao: Git, CI, build, Nexus và CD.

## 10. Bài tập thực hành

Giả sử **dịch vụ A** được build bằng Maven và publish JAR nội bộ. **Dịch vụ B** dùng JAR của A làm dependency rồi tạo Docker image. Công ty muốn build CI không truy cập registry công cộng trực tiếp.

Hãy làm các bước:

1. Vẽ đường đọc Maven của A/B qua group (hosted + proxy), đường publish JAR A vào Maven hosted và đường push image B vào Docker hosted.
2. Định nghĩa vai trò owner cho POM, Dockerfile, pipeline, repository member, retention, backup và approval release.
3. Viết ma trận quyền cho runner PR, runner tích hợp và runner release: ai được đọc, ai được publish, ai có quyền admin?
4. Chọn thông tin CI phải bàn giao cho CD để triển khai đúng image sau 30 ngày, kể cả khi tag `latest` đã thay đổi.
5. Pipeline B báo không resolve được JAR A dù JAR hiện trong hosted. Nêu thứ tự kiểm tra: tọa độ/version, group member, mirror, quyền đọc, log resolver và log Nexus.

**Đáp án định hướng:** ứng dụng sở hữu dependency và build config; Nexus sở hữu hosted/proxy/group, quyền/retention/backup; CI sở hữu điều kiện chạy và credential; CD phải nhận định danh image theo digest hoặc một cơ chế artifact bất biến đã chấp thuận. Nếu B không resolve JAR A, kiểm tra cả **nơi JAR được publish** và **endpoint mà B dùng để đọc**, vì chúng có thể là hai repository/URL khác nhau.

## Tài liệu tham khảo

- [Sonatype Nexus Repository — tài liệu chính thức](https://help.sonatype.com/en/sonatype-nexus-repository.html): quản trị repository, format, quyền và vận hành.
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): `verify` và `deploy`.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): mirror và server credential.
- [npm CLI — npm ci](https://docs.npmjs.com/cli/commands/npm-ci): sử dụng lockfile trong CI.
- [Docker — Image digests](https://docs.docker.com/dhi/core-concepts/digests/): định danh image theo digest.
- [SLSA — Supply-chain Levels for Software Artifacts](https://slsa.dev/): provenance và bảo đảm nguồn gốc artifact.
