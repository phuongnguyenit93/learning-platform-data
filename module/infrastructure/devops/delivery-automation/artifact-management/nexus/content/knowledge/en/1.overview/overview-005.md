# Vai trò của Nexus trong chuỗi cung ứng phần mềm

> **Học phần:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`
> **Phạm vi:** Vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành; từ repository hosted/proxy/group cho Maven, npm, Docker đến quyền truy cập, chính sách lưu giữ, tích hợp CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao chuỗi cung ứng phần mềm cần một kho artifact tập trung và xác định vị trí của Nexus trong luồng từ mã nguồn đến môi trường chạy.
2. Phân biệt **hosted**, **proxy** và **group repository**; chọn kiểu repository phù hợp với nhu cầu xuất bản hoặc tải dependency.
3. Mô tả cách Maven, npm và Docker sử dụng Nexus trong CI/CD; nhận biết sự khác nhau giữa phiên bản, tag và digest.
4. Xác định những kiểm soát Nexus hỗ trợ về quyền truy cập, tính nhất quán, lưu giữ và truy vết; phân biệt chúng với các kiểm soát phải thực hiện ở công cụ khác.
5. Đề xuất mô hình triển khai và vận hành Nexus có khả năng khôi phục, quan sát và xử lý các lỗi phổ biến.

## 1. Nexus nằm ở đâu trong chuỗi cung ứng phần mềm?

**Chuỗi cung ứng phần mềm (software supply chain)** là toàn bộ các thành phần, hệ thống và hoạt động biến mã nguồn thành phần mềm được triển khai: mã nguồn nội bộ, thư viện bên ngoài, công cụ build, pipeline CI, artifact sinh ra, quy trình kiểm định, cơ chế phân phối và môi trường chạy. Ở mỗi bước đều có câu hỏi về nguồn gốc, phiên bản, quyền thay đổi và khả năng tái tạo.

**Artifact** là sản phẩm hoặc đầu vào có thể lưu trữ và phân phối trong quy trình đó. Ví dụ: tệp `.jar`, `.pom`, gói npm `.tgz`, Docker/OCI image với manifest và layer, tệp `.zip` hay tài nguyên phát hành dạng raw. Một artifact được mô tả bằng tọa độ hoặc định danh theo hệ sinh thái, chẳng hạn `groupId:artifactId:version` của Maven, `@scope/package@version` của npm hoặc `registry/team/app@sha256:...` của container image.

**Sonatype Nexus Repository** là trình quản lý kho artifact (artifact repository manager). Nexus tạo các endpoint chuẩn để công cụ build **lấy dependency**, để pipeline **xuất bản kết quả build** và để hệ thống triển khai **tải đúng artifact đã được chọn**. Nexus còn cung cấp một điểm áp dụng quyền truy cập, cấu hình repository, chính sách lưu giữ và các thao tác vận hành cho nhiều nhóm phát triển.

```mermaid
flowchart LR
    DEV["Lập trình viên / Git"] --> CI["CI: build, test, kiểm tra"]
    UP["Kho upstream: Maven Central, npm, registry"] --> PROXY["Nexus proxy: lấy và cache"]
    PROXY --> GROUP["Nexus group: endpoint đọc"]
    HOST["Nexus hosted: artifact nội bộ"] --> GROUP
    GROUP -->|dependency| CI
    CI -->|publish artifact| HOST
    HOST -->|artifact được phê duyệt| CD["CD / hệ thống triển khai"]
    CD --> RUN["Môi trường chạy"]
```

Sơ đồ mô tả luồng logic, không bắt buộc mọi hệ sinh thái đều phải có cùng một endpoint. Chẳng hạn, Docker thường cần cổng connector hoặc reverse proxy riêng. Những dịch vụ ký số, kiểm tra lỗ hổng, quản lý SBOM hay phê duyệt phát hành có thể nằm bên cạnh Nexus và trao đổi kết quả với CI/CD.

### Vì sao không lấy mọi gói trực tiếp từ Internet hoặc lưu bản build trên máy CI?

Khi mỗi pipeline tải trực tiếp từ kho công cộng, doanh nghiệp khó biết dự án nào sử dụng nguồn nào, bị phụ thuộc vào khả năng truy cập upstream và dễ gặp biến động khi gói bị xóa hoặc kho ngoài gặp sự cố. Nếu kết quả build chỉ tồn tại trên runner CI, artifact có thể biến mất khi runner bị dọn dẹp; việc triển khai lại bản cũ và kiểm tra sự cố trở nên khó khăn.

Nexus tạo một **điểm phân phối chung**: dependency có thể được cache qua proxy, artifact nội bộ được lưu ở hosted, các ứng dụng tải về qua endpoint ổn định và quyền truy cập được cấp theo vai trò. Lợi ích cụ thể gồm giảm số kết nối trực tiếp tới Internet, tái sử dụng nội dung đã cache, chuẩn hóa cách phân phối và thuận tiện hơn khi audit. Tuy nhiên, **cache không đồng nghĩa với an toàn hoặc luôn có sẵn**: gói độc hại vẫn có thể được cache; gói chưa từng tải xuống vẫn cần upstream khi cache miss.

## 2. Ba kiểu repository cốt lõi

| Loại | Chức năng chính | Ai ghi nội dung? | Dùng trong tình huống nào? |
| --- | --- | --- | --- |
| **Hosted** | Lưu artifact do tổ chức quản lý, phục vụ xuất bản và tải về | Pipeline hoặc người dùng được cấp quyền publish | Lưu JAR nội bộ, package npm riêng, Docker image được build trong công ty |
| **Proxy** | Đại diện một kho bên ngoài; tìm, tải và cache nội dung theo cấu hình | Nexus lấy từ upstream khi có yêu cầu và điều kiện cho phép | Truy cập Maven Central, npm registry hay container registry qua điểm trung gian |
| **Group** | Gộp nhiều repository **cùng format** thành một endpoint đọc; xác định thứ tự ưu tiên tìm kiếm | Không phải đích publish artifact thông thường | Cung cấp một URL cho các dependency nội bộ và công cộng |

Ví dụ với Maven:

```text
maven-releases       (hosted) : các phiên bản phát hành nội bộ
maven-snapshots      (hosted) : phiên bản thử nghiệm nội bộ
maven-central        (proxy)  : proxy tới kho Maven công cộng
maven-public         (group)  : releases + snapshots + central
```

Ứng dụng có thể cấu hình `maven-public` để **đọc** dependency, còn CI publish bản release vào `maven-releases` và bản `-SNAPSHOT` vào `maven-snapshots`. Chính sách phiên bản/redeploy và quyền ghi cần cấu hình đúng cho từng hosted repository. Không nên coi group repository là đích publish.

Với npm, có thể tạo `npm-hosted`, `npm-proxy`, `npm-group`; với Docker có thể tạo `docker-hosted`, `docker-proxy`, `docker-group`. **Không gộp Maven, npm và Docker vào cùng một group**, vì mỗi format có quy tắc API và metadata riêng.

**Thứ tự thành viên trong group có ý nghĩa:** nếu nhiều kho có thành phần cùng tọa độ/tên, thứ tự tìm kiếm có thể ảnh hưởng kết quả trả về. Nên có quy ước namespace nội bộ, kiểm soát repository được đưa vào group và đánh giá rủi ro *dependency confusion* (kẻ tấn công phát hành package công cộng trùng tên package nội bộ). Cấu hình group đơn thuần không giải quyết toàn bộ rủi ro này.

## 3. Nexus đóng góp ở từng giai đoạn phát triển và phát hành

| Giai đoạn | Artifact/hoạt động | Vai trò Nexus | Kiểm soát còn cần từ hệ thống khác |
| --- | --- | --- | --- |
| **Lập kế hoạch và viết mã** | Khai báo dependency, chọn phiên bản | Cung cấp các endpoint tải gói thống nhất | Quy tắc chọn thư viện, review mã nguồn và lockfile |
| **Build** | Maven/npm kéo thư viện; Docker lấy base image | Proxy/cache nội dung upstream; phân phối artifact nội bộ | CI runner tin cậy, phiên bản công cụ, kiểm tra checksum/chữ ký khi áp dụng |
| **Kiểm thử và đánh giá** | Build tạo JAR, package, image; chạy test/scan | Lưu hoặc cung cấp artifact được kiểm tra để các bước dùng cùng một bản | Kiểm thử, SCA, secret scan, tạo SBOM, quy tắc phê duyệt |
| **Publish** | Đẩy một bản build đã xác định phiên bản | Hosted repository giữ và phân phối artifact; quyền ghi được kiểm soát | Ký artifact, ghi provenance, kiểm soát pipeline và phiên bản |
| **Release / promotion** | Chọn chính xác phiên bản đủ điều kiện phát hành | Cung cấp đích lưu trữ/đọc theo luồng phát hành đã thiết kế | Quyết định phê duyệt, chuyển trạng thái, đối chiếu checksum/digest |
| **Deploy và rollback** | CD kéo một artifact đã chọn | Cung cấp cùng artifact cho nhiều môi trường; hỗ trợ giữ bản cũ | Cấu hình deploy, chiến lược rollback, xác minh artifact được phép chạy |
| **Vận hành và audit** | Điều tra lỗi, quản lý vòng đời | Metadata, quyền truy cập, cleanup, log và backup theo khả năng bản cài đặt | Audit tập trung, giám sát, quản trị rủi ro và kiểm thử phục hồi |

### Nguyên tắc «build once, deploy many»

Một pipeline tốt chỉ build **một lần** cho một commit và gán định danh cho kết quả. Sau khi artifact vượt qua test/scan, CD sử dụng **chính artifact đó** ở staging rồi production. Việc build lại tại mỗi môi trường có thể tạo ra byte khác nhau do dependency, toolchain hay thời điểm build thay đổi. Với container, **digest** định danh nội dung cụ thể hơn tag; với Maven/npm, cần duy trì chính sách không ghi đè phiên bản phát hành và ghi nhận checksum hoặc chữ ký khi cần.

Ví dụ, build từ commit `8a21f0d` tạo `orders-api:1.7.3` và digest `sha256:...`. Pipeline ghi digest được duyệt. Các môi trường triển khai tham chiếu digest đã ghi, không build lại và không tự động chọn tag `latest`. Nếu phát hiện lỗi, CD chuyển về digest bản trước vẫn còn được lưu và được phép sử dụng.

Việc chuyển từ `candidate` sang `approved` có thể được tổ chức bằng metadata phát hành, quyền tải ở các hosted repository riêng, hoặc quy trình sao chép/cấp quyền do pipeline thực hiện. **Nexus không mặc nhiên tự phê duyệt, ký hay kiểm tra chất lượng artifact** chỉ vì artifact được publish.

## 4. Ba ví dụ tích hợp theo hệ sinh thái

Các URL và tên tài khoản trong ví dụ là minh họa; thay bằng hostname, HTTPS, chính sách repository và secret management của hệ thống thực tế.

### 4.1. Maven: tải dependency qua group, publish vào hosted

Một cấu hình `settings.xml` dành cho CI có thể trỏ toàn bộ yêu cầu Maven tới group repository:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-group</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

Trong `pom.xml`, dự án khai báo vị trí publish tương ứng:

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

Pipeline chạy `mvn -B -s settings.xml deploy` sau khi cấu hình secret. Maven chọn `snapshotRepository` khi version kết thúc bằng `-SNAPSHOT`, và `repository` khi là bản release. Giá trị `<id>` trong `distributionManagement` cần khớp với `<server><id>` để lấy credential tương ứng. Không commit mật khẩu hoặc token thực vào Git; `settings.xml` chứa cấu hình nhạy cảm nên được tạo/cấp qua cơ chế secret của CI.

**Điểm kiểm soát:** quyền deploy chỉ thuộc tài khoản CI thích hợp; bản release không được bị ghi đè; phiên bản `-SNAPSHOT` có chính sách dọn dẹp riêng. Nên kiểm tra log Maven để phân biệt lỗi auth, dependency bị thiếu và yêu cầu bị chặn ở proxy.

### 4.2. npm: cài đặt qua group, publish qua hosted

Ví dụ cấu hình `.npmrc` dùng để **cài package**:

```ini
registry=https://nexus.example.internal/repository/npm-group/
```

Package nội bộ có thể quy định endpoint publish trong `package.json`:

```json
{
  "name": "@acme/orders-client",
  "version": "1.7.3",
  "publishConfig": {
    "registry": "https://nexus.example.internal/repository/npm-hosted/"
  }
}
```

Khi pipeline chạy `npm ci`, lockfile giúp cố định tập phiên bản theo khả năng của npm và registry; Nexus cung cấp package qua endpoint group. Khi chạy `npm publish`, cấu hình publish trỏ vào hosted. Phải cấp thông tin xác thực phù hợp cho cả endpoint cần đọc và endpoint được phép publish; token do CI inject và không lưu trong repository.

Quy ước scope như `@acme/*`, bảo vệ tên package nội bộ và chính sách thành viên group giúp giảm khả năng chọn nhầm package công cộng. Nexus phục vụ nội dung gói; việc kiểm tra dependency độc hại cần thêm quy trình/công cụ an ninh thích hợp.

### 4.3. Docker: phân phối image bằng registry endpoint

Giả sử reverse proxy hoặc Docker connector được cấu hình để hostname `registry.example.internal` trỏ tới Docker hosted repository. Một pipeline có thể dùng:

```bash
docker login registry.example.internal
docker build -t registry.example.internal/team/orders:1.7.3 .
docker push registry.example.internal/team/orders:1.7.3
docker pull registry.example.internal/team/orders:1.7.3
```

Sau khi push, lưu **digest thực tế** của image được publish và dùng dạng tham chiếu `registry.example.internal/team/orders@sha256:<digest>` để triển khai. Tag như `1.7.3` là tên tham chiếu có thể thay đổi nếu chính sách cho phép ghi đè; digest gắn với nội dung và giúp CD chọn đúng bản đã kiểm định. Khi dùng image đa kiến trúc, cần hiểu digest của image index/manifest và nền tảng mục tiêu để truy vết chính xác.

Docker Registry API có cách định tuyến khác Maven/npm: không giả định URL `https://nexus.example.internal/repository/docker-hosted/` có thể dùng trực tiếp trong `docker login`/`docker push`. Phải cấu hình Docker connector, cổng và/hoặc reverse proxy theo triển khai của Nexus, kèm TLS và chính sách xác thực. Nếu dùng cả hosted, proxy và group, cần thiết kế endpoint cho luồng **pull** và **push** riêng cho đúng loại repository.

## 5. Bảo vệ tính toàn vẹn và giảm rủi ro chuỗi cung ứng

Nexus quản lý **nơi lưu, cách truy cập và vòng đời** artifact; điều đó rất quan trọng nhưng chưa đủ để khẳng định artifact an toàn. Phân biệt ba lớp kiểm soát:

1. **Nguồn gốc:** biết dependency đến từ đâu, pipeline nào tạo artifact, commit nào được build. Ghi nhận provenance, build metadata và SBOM trong pipeline hoặc hệ thống quản lý phát hành.
2. **Tính toàn vẹn:** chứng minh nội dung tải về trùng với bản đã duyệt. Sử dụng checksum, digest và chữ ký số/phương thức xác minh phù hợp; với Docker ưu tiên deploy theo digest.
3. **Quyền và chính sách:** ai được xem, publish, sửa cấu hình, xóa artifact; khi nào một phiên bản được phát hành hoặc dọn dẹp. Áp dụng quyền tối thiểu, approval và retention có chủ đích.

| Rủi ro | Kiểm soát áp dụng tại/qua Nexus | Kiểm soát bổ sung cần thiết |
| --- | --- | --- |
| CI bị lộ credential | Tài khoản dịch vụ riêng, chỉ quyền ghi vào hosted đúng format, hạn chế quản trị | Kho secret của CI, luân chuyển token, bảo vệ runner và nhật ký |
| Gói upstream chứa lỗ hổng/mã độc | Chỉ định proxy được phép, kiểm soát nguồn, có thể tích hợp sản phẩm/chính sách kiểm tra theo edition | SCA, quét lỗ hổng, đánh giá dependency, quy trình xử lý CVE |
| Dependency confusion | Namespace/scope rõ ràng, group membership và thứ tự hợp lý, phân tách kho | Pin dependency, lockfile, bảo vệ tên gói và quy trình review |
| Ghi đè artifact release | Chính sách deploy/redeploy và quyền phù hợp, hạn chế quyền xóa | Ký artifact, kiểm tra checksum/digest, xác minh trước deploy |
| Artifact bị xóa quá sớm | Cleanup/retention có ngoại lệ cho bản đang chạy và bản rollback | Danh mục release được sử dụng, phê duyệt retention theo vòng đời |
| Nexus mất dữ liệu hoặc gián đoạn | Backup metadata + blob store, theo dõi dung lượng và tình trạng dịch vụ | Kiểm thử restore, RPO/RTO, kế hoạch dự phòng và giám sát |

**Lưu ý về tính năng:** mức độ kiểm tra, chặn thành phần có rủi ro và báo cáo bảo mật phụ thuộc vào sản phẩm/phiên bản/edition và các dịch vụ Sonatype bổ sung được triển khai (ví dụ các sản phẩm kiểm soát dependency). Không suy ra rằng một Nexus Repository cơ bản đã tự động quét, ký, chứng thực xuất xứ hay chặn mọi thành phần nguy hiểm.

## 6. Thiết kế repository và phân quyền trong tổ chức

Một tổ chức có nhiều đội phát triển nên tách rõ **format**, **mục đích sử dụng**, **mức tin cậy** và **quyền ghi**. Mô hình khởi đầu tham khảo:

| Repository | Kiểu / format | Quyền chính | Gợi ý sử dụng |
| --- | --- | --- | --- |
| `maven-releases` | Hosted / Maven | CI release được publish, ứng dụng được read | Bản phát hành ổn định, hạn chế redeploy |
| `maven-snapshots` | Hosted / Maven | CI build được publish, dev được read | Bản phát triển, retention ngắn hơn |
| `maven-central` | Proxy / Maven | Read qua Nexus | Dependency công cộng đã được phép sử dụng |
| `maven-public` | Group / Maven | Read | Endpoint build chung cho các repository Maven phù hợp |
| `npm-hosted`, `npm-proxy`, `npm-group` | Hosted/proxy/group / npm | Tách quyền publish và read | Package JavaScript nội bộ và công cộng |
| `docker-hosted`, `docker-proxy`, `docker-group` | Hosted/proxy/group / Docker | Push vào hosted; pull từ endpoint phù hợp | Image nội bộ và base image |

Nguyên tắc triển khai:

- **Tài khoản dịch vụ riêng cho mỗi pipeline hoặc nhóm pipeline:** chỉ cấp quyền đọc, publish và repository cần thiết; không dùng tài khoản admin trong CI.
- **Phân tách phát triển và phát hành:** bản thử nghiệm, release đã duyệt và artifact được phép dùng ở production cần có quy ước rõ. Có thể phân vùng bằng hosted repository khác nhau, quyền truy cập và chính sách trong hệ thống release.
- **HTTPS/TLS và secret management:** bảo vệ credential khi push/pull; lưu token ở secret store, kiểm soát log; cấu hình chứng chỉ và reverse proxy phù hợp cho Maven, npm, Docker.
- **Kiểm soát ghi đè và xóa:** ưu tiên phiên bản release ổn định, không cho ghi đè tùy tiện; chỉ ít người/quy trình được xóa. Đừng nhầm việc gắn tag mới với việc đảm bảo nội dung bên dưới không đổi.
- **Quản lý group và upstream có chủ đích:** không tự thêm kho công cộng ngoài danh sách được chấp thuận; ghi nhận nguồn upstream và cách giải quyết khi cùng một tên/phiên bản xuất hiện ở nhiều thành viên.
- **Nhãn và truy vết bên ngoài:** ghi mối quan hệ `commit → pipeline run → artifact/version/digest → môi trường deploy` trong CI/CD hoặc hệ thống release để audit xuyên suốt.

### Chính sách giữ lại artifact và dung lượng lưu trữ

Retention luôn là bài toán giữa **khả năng rollback**, **yêu cầu audit** và **chi phí/dung lượng**. Có thể giữ nhiều bản release quan trọng trong thời hạn dài, dọn bản snapshot hoặc build thử nghiệm sớm hơn và bảo vệ các phiên bản đang được môi trường chạy tham chiếu. Các mốc dưới đây chỉ là **ví dụ cần điều chỉnh**:

- Snapshot không còn được sử dụng sau 30 ngày: đủ điều kiện để xem xét cleanup.
- Release đang được production hoặc kế hoạch rollback sử dụng: loại khỏi cleanup tự động.
- Image không còn được tham chiếu bởi deployment/rollback: xem xét dọn theo chính sách vòng đời.

Trong Nexus, cần phân biệt **chính sách xác định thành phần có thể dọn** với **tác vụ thực thi cleanup**. Việc xóa logic không nhất thiết thu hồi dung lượng vật lý ngay; quá trình thu hồi và compact blob store phụ thuộc backend/phiên bản và tác vụ bảo trì. Luôn thử chính sách trên phạm vi nhỏ, ước lượng tác động và xác minh có thể khôi phục trước khi áp dụng rộng.

## 7. Tình huống đầy đủ: phát hành dịch vụ Orders

Giả sử đội phát triển ứng dụng Orders dùng Maven cho backend, npm cho frontend và Docker để đóng gói ứng dụng. Mục tiêu: production chỉ chạy artifact đã qua kiểm tra và có thể rollback.

| Bước | Hoạt động | Dấu vết cần ghi |
| --- | --- | --- |
| **1. Khóa đầu vào** | Commit mã nguồn, xác định dependency bằng `pom.xml`/lockfile, cấu hình registry về Nexus | Commit SHA, cấu hình build, phiên bản dependency |
| **2. Build** | CI kéo dependency từ group/proxy; tạo JAR và Docker image | Build ID, JAR coordinate, image tag/digest |
| **3. Kiểm định** | Chạy unit/integration test, scan theo chính sách, tạo SBOM/provenance nếu hệ thống hỗ trợ | Kết quả test/scan, SBOM, trạng thái phê duyệt |
| **4. Publish** | CI với credential giới hạn đẩy `orders-api:1.7.3` vào hosted và image vào Docker hosted | Repository URL, phiên bản, checksum/digest, người/pipeline publish |
| **5. Release** | Bộ phận chịu trách nhiệm xác nhận artifact đạt điều kiện; release record tham chiếu artifact cụ thể | Release ID, artifact được duyệt, người và thời điểm phê duyệt |
| **6. Deploy** | CD tải đúng version/digest vào staging rồi production; không build lại | Môi trường, deployment ID, version/digest thực chạy |
| **7. Rollback** | Khi có lỗi, CD chuyển về artifact phát hành trước đã được lưu | Digest/version cũ, lý do rollback, kết quả xác minh |

Để kiểm tra quy trình có đáng tin cậy hay không, hãy thử trả lời: “Ở production hiện chạy digest nào?”, “Digest đó do pipeline và commit nào tạo?”, “Nó có khác digest đã kiểm định ở staging không?”, “Có thể tải lại bản trước nếu upstream ngoài Internet không truy cập được không?”. Nexus là một mắt xích quan trọng để trả lời, nhưng cần dữ liệu CI/CD và release đi kèm.

## 8. Vận hành và xử lý sự cố Nexus

### Những thứ cần theo dõi

Theo dõi khả năng truy cập từng endpoint, tỷ lệ lỗi HTTP, độ trễ tải/push, mức sử dụng disk/blob store và metadata database, tình trạng các scheduled task, log truy cập/ứng dụng và độ ổn định kết nối upstream. Với proxy, phân biệt **cache hit** với **cache miss** khi điều tra lỗi tải gói; có thể thiết lập metric tương ứng nếu môi trường/edition hỗ trợ. Đồng thời kiểm tra chứng chỉ TLS, thời hạn secret, giới hạn kích thước request và đường đi qua reverse proxy.

### Bảng chẩn đoán nhanh

| Dấu hiệu | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Maven/npm báo `401 Unauthorized` | Thiếu/sai credential, token hết hạn, endpoint yêu cầu đăng nhập | Xác nhận user/token, cấu hình client và repository URL; kiểm tra credential được inject đúng |
| Client báo `403 Forbidden` | Tài khoản đã xác thực nhưng thiếu privilege hoặc bị chính sách chặn | Đối chiếu role/privilege, loại repository, quyền read/publish/delete cần thiết |
| Dependency báo `404 Not Found` | Sai group/format/coordinate/version, proxy chưa cache hoặc upstream không có | Kiểm tra URL, thành viên group, thứ tự tìm kiếm, trạng thái upstream và log Nexus |
| Docker login/push/pull thất bại | Sai registry hostname/port, Docker connector/reverse proxy, TLS hoặc quyền | Xác minh Registry API endpoint, chứng chỉ, port mapping và quyền push/pull |
| Push image lớn báo `413`/`502` | Giới hạn request, timeout hoặc cấu hình reverse proxy; backend quá tải | Kiểm tra log proxy và Nexus, giới hạn body/timeout, lưu trữ và tài nguyên |
| Publish release không thành công | Ghi đè phiên bản bị chặn, version policy không khớp hoặc thiếu quyền | Kiểm tra policy hosted, loại release/snapshot và coordinate/version đang tồn tại |
| Download rất chậm | Cache miss liên tục, upstream chậm, nghẽn I/O/network, tài nguyên thiếu | Đo thời gian theo từng chặng; kiểm tra proxy cache, network, storage, task nền |
| Disk tiếp tục đầy sau cleanup | Chưa chạy tác vụ dọn phù hợp; dữ liệu vật lý chưa được thu hồi; bản còn tham chiếu | Kiểm tra chính sách và kết quả task, quy trình compact/thu hồi phù hợp backend, kế hoạch dung lượng |

**Lưu ý khi điều tra:** không sửa blob store hoặc metadata database trực tiếp để “dọn nhanh”. Những thao tác này có thể làm lệch metadata và dữ liệu. Thu thập log, metric và bản backup trước khi thực hiện thao tác khôi phục có rủi ro.

### Sao lưu và khôi phục

Backup Nexus phải bao gồm **metadata/database liên quan** và **blob store chứa nội dung artifact**, cùng cấu hình, secret/chứng chỉ và tài liệu thiết lập cần thiết để phục hồi dịch vụ. Các thành phần phải được chụp ở trạng thái **nhất quán** theo cơ chế backup được hỗ trợ của phiên bản và backend đang dùng; sao chép rời rạc một phần dữ liệu khi hệ thống tiếp tục ghi có thể khiến bản sao không khôi phục được.

Định nghĩa **RPO** (mức mất dữ liệu tối đa chấp nhận được) và **RTO** (thời gian khôi phục tối đa), kiểm tra backup theo lịch, thực hành restore trên môi trường thử nghiệm và xác minh rằng có thể tải đúng artifact quan trọng sau restore. Chuẩn bị phương án khi DNS/TLS/reverse proxy thay đổi hoặc kho upstream tạm thời không truy cập được. Với các artifact cần rollback dài hạn, retention phải phản ánh thời hạn đó.

## 9. Nexus giải quyết gì và không giải quyết gì?

| Công cụ/khâu | Trách nhiệm chính |
| --- | --- |
| **Git/SCM** | Lưu, review và ghi lịch sử thay đổi mã nguồn |
| **CI** | Thực hiện build, test, scan, tạo kết quả và xuất bản artifact |
| **Nexus Repository** | Lưu, phân phối, cache dependency/artifact, tổ chức repository và kiểm soát quyền truy cập tương ứng |
| **SCA, SBOM, signing, policy engine** | Phân tích thành phần, ghi danh mục, xác minh tính toàn vẹn, đánh giá mức chấp nhận theo chính sách |
| **CD, orchestrator** | Quyết định lúc nào, ở đâu và phiên bản nào được triển khai; thực hiện rollout/rollback |
| **Monitoring và backup** | Phát hiện lỗi, bảo vệ dữ liệu, kiểm chứng khả năng khôi phục hệ thống |

Nexus là **điểm kiểm soát và phân phối artifact**, không thay thế hệ thống kiểm thử, kiểm định bảo mật hoặc quyết định release. Một kho chứa có tổ chức giúp chuỗi cung ứng dễ quản trị hơn, nhưng mức tin cậy cuối cùng phụ thuộc vào toàn bộ đường đi từ nguồn đến môi trường chạy.

## 10. Checklist khi đưa Nexus vào chuỗi CI/CD

- [ ] Đã liệt kê artifact/dependency của Maven, npm, Docker và đặt tên hosted/proxy/group theo từng format.
- [ ] Pipeline đọc dependency qua endpoint đã kiểm soát và publish vào **hosted** đúng mục đích.
- [ ] Đã xác định upstream được phép dùng, thứ tự group và quy ước namespace tránh trùng package nội bộ/công cộng.
- [ ] Tài khoản CI/CD có quyền tối thiểu; token được quản lý bằng secret store; endpoint dùng TLS.
- [ ] Bản release có chính sách hạn chế ghi đè; deployment tham chiếu đúng version/checksum/digest đã phê duyệt.
- [ ] CI/CD ghi được chuỗi truy vết `commit → build → artifact → release → deployment` và kết quả kiểm thử/đánh giá cần thiết.
- [ ] Retention bảo vệ bản đang chạy, bản cần rollback và các artifact phải lưu phục vụ audit.
- [ ] Có giám sát dung lượng, log, lỗi endpoint, trạng thái scheduled task và kết nối upstream.
- [ ] Đã thiết kế backup nhất quán cho metadata lẫn blob store và **thử restore thực tế** theo RPO/RTO.

**Ghi nhớ:** Một artifact được đưa vào Nexus chưa tự động trở thành artifact an toàn hay được phép chạy production. Giá trị cốt lõi của Nexus là cung cấp kho và điểm phân phối thống nhất; muốn có chuỗi cung ứng đáng tin cậy, phải kết hợp kho này với quy trình kiểm định, xác minh, phân quyền, vận hành và triển khai có truy vết.
