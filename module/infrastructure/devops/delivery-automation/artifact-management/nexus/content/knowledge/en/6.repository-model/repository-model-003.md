# Group: cung cấp điểm truy cập chung cho nhiều repository trong Sonatype Nexus

## Mục tiêu bài học

Trong chuỗi build và phát hành, một dự án có thể cần đồng thời thư viện tự phát triển, bản release ổn định và package công khai. Nếu mỗi dự án tự cấu hình nhiều địa chỉ repository, việc kiểm soát nguồn phụ thuộc và chuyển đổi hạ tầng sẽ nhanh chóng trở nên phức tạp.

**Group repository** của **Sonatype Nexus Repository** cung cấp một điểm truy cập thống nhất để **đọc và phân giải artifact** từ nhiều repository thành viên cùng định dạng. Bài thuộc chương **Mô hình repository** này giúp người học:

1. Phân biệt vai trò và quan hệ giữa `hosted`, `proxy` và `group`.
2. Giải thích cách một yêu cầu Maven, npm hoặc Docker được phân giải qua group và các repository thành viên.
3. Thiết kế group phù hợp cho development, CI và production, có cân nhắc thứ tự thành viên, xung đột tên package và phạm vi tin cậy.
4. Cấu hình client sử dụng URL group để tải package, nhưng đưa artifact do CI build đến nơi publish được cấp quyền.
5. Chẩn đoán các lỗi thường gặp: package không tìm thấy, lấy nhầm bản, metadata/cache chưa cập nhật, lỗi TLS, quyền truy cập hoặc Docker registry endpoint.
6. Xác định ảnh hưởng của group đối với hiệu năng, lưu trữ, retention, backup và khả năng sẵn sàng của hệ thống.

> **Giới hạn phiên bản:** Bài trình bày mô hình sử dụng phổ biến của Nexus Repository 3. Tên chức năng, giao diện cấu hình, định dạng được hỗ trợ, quy tắc phân giải và khả năng ghi qua group có thể khác theo phiên bản/edition. Khi triển khai thực tế, cần xác nhận trên phiên bản đang dùng; không áp dụng giả định của Maven nguyên xi cho npm hoặc Docker.

## 1. Tại sao phải có group repository?

Giả sử một ứng dụng Java cần ba nguồn dependency:

- Thư viện nội bộ đã phát hành của doanh nghiệp.
- Bản snapshot đang được nhóm phát triển thử nghiệm.
- Thư viện nguồn mở từ Maven Central qua proxy.

Nếu không có group, mỗi dự án hoặc pipeline phải biết nhiều endpoint và quy tắc chọn nguồn. Cấu hình rời rạc có thể gây tình trạng dự án A tải từ proxy của công ty, dự án B tải thẳng Internet, còn dự án C dùng một địa chỉ hosted cũ.

Với group, client có thể gửi yêu cầu đọc tới **một URL logic**; Nexus xử lý yêu cầu đối với các repository thành viên theo cơ chế định dạng và cấu hình.

```mermaid
flowchart LR
    CI["Developer / CI / build tool"]
    GR["Maven group: maven-dev"]
    R["Hosted: maven-releases"]
    S["Hosted: maven-snapshots"]
    P["Proxy: maven-central"]
    UP["Maven Central"]

    CI -->|"Đọc dependency"| GR
    GR --> R
    GR --> S
    GR --> P
    P -->|"Cache miss / metadata refresh khi cần"| UP
```

**Group tạo một điểm truy cập**, không đồng nghĩa tạo thêm một bản sao đầy đủ của mọi artifact. Byte được lưu và quản lý ở repository thành viên hoặc cache của proxy, còn group cung cấp lớp tổng hợp để client đọc.

### 1.1. So sánh ba loại repository

| Loại | Câu hỏi giải quyết | Nguồn nội dung | Tác vụ điển hình |
| --- | --- | --- | --- |
| **Hosted** | Chúng ta sẽ lưu artifact do tổ chức xuất bản ở đâu? | Artifact được upload/publish vào Nexus | `mvn deploy`, `npm publish`, `docker push` vào endpoint phù hợp |
| **Proxy** | Làm sao kiểm soát và cache gói từ repository bên ngoài? | Upstream và nội dung đã cache | Dependency download qua proxy; Nexus lấy từ upstream khi cần |
| **Group** | Làm sao cho client đọc qua một địa chỉ chung? | Các hosted/proxy repository thành viên tương thích | Maven resolve dependency, npm install, Docker pull tùy cấu hình |

Group đặc biệt hữu ích khi nhiều client **đọc** từ nhiều nguồn. Trong mô hình vận hành phổ biến, **job publish ghi trực tiếp vào hosted repository**, còn job build/triển khai đọc qua group. Một số khả năng ghi thông qua group có thể được hỗ trợ theo định dạng/phiên bản và cấu hình thành viên ghi đích; không mặc định rằng mọi group đều hỗ trợ publish.

### 1.2. Group không thực hiện những việc nào?

Group tự thân:

- Không biến mọi package bên ngoài thành package đã được kiểm duyệt an toàn.
- Không tải trước toàn bộ package từ upstream vào blob store.
- Không tạo vùng lưu trữ độc lập chứa bản sao của mọi thành viên.
- Không làm các version hoặc tag trở nên bất biến nếu repository thành viên cho phép ghi đè.
- Không bảo đảm client luôn nhận được nội dung mong muốn khi có xung đột package giữa các thành viên.
- Không thay thế quyền truy cập, chính sách retention, backup hoặc kiểm tra tính toàn vẹn.

Cách hiểu quan trọng là **group là lớp định tuyến/phân giải và hợp nhất kết quả đọc theo cơ chế được hỗ trợ**, chứ không phải công cụ đồng bộ nhị phân hay giải pháp sao lưu.

## 2. Mô hình logic và phạm vi thành viên

Một group gắn với **định dạng repository** cụ thể. Maven group phục vụ Maven client; npm group phục vụ npm client; Docker group phục vụ Docker Registry client. Không xây một group duy nhất pha trộn repository Maven, npm và Docker.

Ví dụ một Nexus có thể chứa:

```text
Nexus Repository
├── maven-releases      (Maven hosted)
├── maven-snapshots     (Maven hosted)
├── maven-central       (Maven proxy)
├── maven-prod          (Maven group: releases + central)
├── maven-dev           (Maven group: snapshots + releases + central)
├── npm-internal        (npm hosted)
├── npmjs-proxy         (npm proxy)
├── npm-read            (npm group: internal + proxy)
├── docker-internal     (Docker hosted)
├── docker-upstream     (Docker proxy, nếu cần)
└── docker-read         (Docker group: internal + upstream)
```

Đây là mô hình đề xuất để thảo luận, **không phải cấu trúc mặc định** khi cài Nexus. Từng định dạng có endpoint, cơ chế authentication và cấu hình khác nhau.

### 2.1. Nhóm thành viên nên được chọn dựa trên mục tiêu

Thay vì tạo một group chứa mọi repository, hãy xác định ai sẽ sử dụng:

| Nhóm client | Group được cân nhắc | Nội dung có thể thấy |
| --- | --- | --- |
| Developer đang phát triển | `maven-dev` | Snapshot thử nghiệm, release nội bộ và dependency công khai đã cho phép |
| Pipeline release chính thức | `maven-prod` | Release nội bộ và dependency công khai; thường loại snapshot không ổn định |
| Dự án Node.js nội bộ | `npm-read` | Package do tổ chức publish và package nguồn ngoài phù hợp |
| Hệ thống pull Docker image | `docker-read` | Image từ hosted/proxy theo chính sách; cần kiểm tra cấu hình registry |

Nếu production không được phép dùng Maven snapshot, **không thêm `maven-snapshots` vào group production**. Chỉ đặt tên group là “prod” mà vẫn đưa snapshot vào thành viên sẽ không thực thi được chính sách này.

### 2.2. Địa chỉ logic và dữ liệu vật lý

Một Maven client có thể gửi yêu cầu:

```text
GET https://nexus.example.internal/repository/maven-prod/
    org/example/billing-api/1.4.2/billing-api-1.4.2.jar
```

Nexus phân giải đường dẫn logic trong các thành viên; dữ liệu nhị phân được trả về từ hosted hoặc proxy cache tương ứng. Nếu proxy chưa cache và chính sách cho phép, Nexus có thể truy cập upstream.

Group không yêu cầu blob store riêng chứa mọi asset được trả qua group. Xóa hoặc ngắt một repository thành viên có thể làm các artifact từ thành viên đó không còn xuất hiện qua group dù artifact ở thành viên khác vẫn nguyên vẹn.

## 3. Một yêu cầu đi qua group như thế nào?

Hãy theo dõi một build yêu cầu `org.example:billing-api:1.4.2`.

```mermaid
sequenceDiagram
    participant C as Maven client
    participant G as Nexus Maven group
    participant H as Hosted releases
    participant P as Proxy Central
    participant U as Upstream

    C->>G: GET đường dẫn asset / metadata
    G->>H: Tìm tài nguyên theo quy tắc group
    alt Có tài nguyên nội bộ phù hợp
        H-->>G: Metadata / asset
        G-->>C: Phản hồi phù hợp
    else Không tìm thấy ở hosted
        G->>P: Phân giải trong proxy
        alt Có cache hợp lệ
            P-->>G: Asset đã cache
        else Cần truy vấn nguồn ngoài
            P->>U: Yêu cầu upstream
            U-->>P: Kết quả theo khả năng truy cập
            P-->>G: Asset / metadata phù hợp
        end
        G-->>C: Phản hồi hoặc lỗi nếu không khả dụng
    end
```

*Sơ đồ chỉ minh họa đường đi logic. Thứ tự kiểm tra thành viên, quy tắc “hợp lệ”, cách kết hợp metadata, negative cache và phản hồi lỗi tùy định dạng/cấu hình. Một request thực tế có thể không đi lần lượt qua tất cả thành viên.*

Các bước thiết kế cần hiểu:

1. **Client gọi endpoint group.** URL hoặc registry address phải phù hợp định dạng mà client đang sử dụng.
2. **Nexus xác thực/kiểm quyền** theo tài khoản, ngữ cảnh repository và privilege được cấu hình.
3. **Group phân giải tài nguyên** theo cấu hình thành viên và quy tắc riêng cho format.
4. **Proxy thành viên** nếu được dùng có thể phục vụ cache hoặc giao tiếp với upstream.
5. **Nexus trả nội dung/metadata hoặc lỗi**, có thể chịu tác động bởi trùng đường dẫn, version, TTL, trạng thái upstream và quyền.

**Không suy diễn:** một `200 OK` từ URL group chỉ cho biết đã có phản hồi thành công với tài nguyên được yêu cầu. Nó không tự chứng minh byte đến từ hosted hay proxy nào, có được phê duyệt hay không, và có giống artifact ở lần build trước hay không. Muốn truy xuất cần kiểm tra đường nguồn, checksum/digest và bản ghi CI tương ứng.

## 4. Thứ tự thành viên và xung đột artifact

Trong nhiều workflow, Nexus cho phép quản trị viên chọn/thay đổi **thứ tự thành viên** của group. Điều này quan trọng khi có nhiều repository có cùng tên/path hoặc cùng package/version.

Giả sử:

```text
Hosted releases:
  org/acme/shared/1.0.0/shared-1.0.0.jar  -> nội dung A

Proxy public:
  org/acme/shared/1.0.0/shared-1.0.0.jar  -> nội dung B
```

Client chỉ yêu cầu `org.acme:shared:1.0.0` từ group. Nếu cả hai nguồn đều chứa tài nguyên phù hợp nhưng byte khác nhau, kết quả có thể phụ thuộc thứ tự, quy tắc phân giải và cache của định dạng. Vì vậy, **không dựa vào group để phân biệt nguồn có cùng tọa độ nhưng khác nội dung**.

Biện pháp thiết kế:

- Quy hoạch **namespace/groupId/package scope** cho artifact nội bộ, tránh trùng với gói công khai.
- Cấu hình thành viên group theo nguồn được ưu tiên và phạm vi sử dụng; sau thay đổi phải thử lại từ client thực.
- Định nghĩa release bất biến và kiểm tra checksum/digest đối với package quan trọng.
- Ghi rõ group dành cho build production và group dành cho development; tránh đưa nguồn thử nghiệm vào đường phát hành.
- Với package trùng hoặc nghi ngờ bị giả mạo, điều tra bản thân từng repository thành viên thay vì chỉ xem kết quả group.

### 4.1. Thứ tự không phải chính sách bảo mật đầy đủ

Đặt hosted lên trước proxy có thể là một phần trong cấu hình, nhưng chưa đủ để phòng mọi trường hợp **dependency confusion**. Một nhà phát triển có thể dùng sai tên, thiếu scope hoặc build tool chọn một version từ nguồn công khai tùy quy tắc định dạng.

Ví dụ npm:

- Package nội bộ dự định dùng `@acme/internal-utils`.
- Một dự án lại khai báo dependency không có scope, ví dụ `internal-utils`.
- Nếu group có proxy đến public registry, một package public trùng tên có thể được xem xét trong quá trình phân giải.

Để giảm rủi ro: dùng scope/namespace có chủ sở hữu, khóa version bằng lockfile hoặc build policy, hạn chế nguồn upstream, kiểm soát phiên bản cho phép và theo dõi package mới. Group **không tự xác thực uy tín nhà xuất bản**; các yêu cầu quét lỗ hổng hoặc duyệt thành phần cần quy trình và công cụ tương ứng.

### 4.2. Metadata được tổng hợp theo định dạng

Không phải yêu cầu nào cũng tải trực tiếp một file nhị phân. Build tool có thể yêu cầu metadata:

- **Maven:** `maven-metadata.xml`, POM, thông tin phiên bản và snapshots.
- **npm:** document/packument của package, danh sách version, dist-tag và URL tarball.
- **Docker/OCI:** manifest theo tag/digest, metadata và các blob được tham chiếu.

Những endpoint metadata có cách phân giải, làm mới hoặc tổng hợp khác nhau tùy định dạng và bản Nexus. **Không giả định phép hợp nhất metadata là “ghép toàn bộ danh sách version của mọi thành viên theo thứ tự”**. Khi thấy khác nhau giữa kết quả tìm kiếm UI, metadata và `install` thực tế, kiểm tra chính request và cache trước khi kết luận lỗi group.

## 5. Thiết kế Maven group cho phát triển và phát hành

Với Maven, mô hình thường gặp là:

```mermaid
flowchart TB
    DEV["Maven dev build"]
    PROD["Maven production / release build"]
    GDEV["Group: maven-dev"]
    GPROD["Group: maven-prod"]
    SH["Hosted: maven-snapshots"]
    RH["Hosted: maven-releases"]
    PC["Proxy: maven-central"]
    PUB["Maven Central"]

    DEV --> GDEV
    PROD --> GPROD
    GDEV --> SH
    GDEV --> RH
    GDEV --> PC
    GPROD --> RH
    GPROD --> PC
    PC --> PUB
```

- `maven-releases` nhận các phiên bản release được publish từ pipeline kiểm soát.
- `maven-snapshots` nhận bản thử nghiệm, có retention và quyền khác.
- `maven-central` truy cập/cache thư viện public từ upstream đã được phê duyệt.
- `maven-dev` cho phép đọc cả snapshot (khi cần).
- `maven-prod` phục vụ build production và không expose snapshot qua group này.

### 5.1. Tạo group qua giao diện quản trị

Các bước mang tính khái niệm trong Nexus Repository 3:

1. Tạo các repository **Maven hosted** và **Maven proxy** cần thiết; kiểm tra chúng chạy và URL upstream được phép.
2. Vào khu vực quản lý repository, chọn tạo loại **Maven (group)**, đặt tên ví dụ `maven-prod`.
3. Chọn các **member repositories** đúng định dạng và mục tiêu (`maven-releases`, `maven-central`); xem xét thứ tự.
4. Lưu cấu hình, kiểm tra quyền truy cập và endpoint group hiển thị trong giao diện.
5. Từ máy CI, tải một JAR nội bộ và một dependency công khai qua group, so checksum với nguồn mong đợi.
6. Với `maven-dev`, thêm `maven-snapshots` khi cần; thử khả năng tải snapshot và bảo đảm group production không expose bản thử nghiệm.

Tên trường giao diện có thể thay đổi. Không nên tự động hóa bằng các API tùy đoán; nếu dùng API quản trị, lấy schema và endpoint từ tài liệu đúng phiên bản.

### 5.2. Cấu hình Maven client dùng group để đọc

Trong `~/.m2/settings.xml`, có thể cấu hình `mirror` cho các repository bên ngoài:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-group</id>
      <mirrorOf>external:*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-prod/</url>
    </mirror>
  </mirrors>
</settings>
```

Giải thích:

- `mirrorOf=external:*` yêu cầu Maven chuyển các repository bên ngoài được khớp về mirror; đây là ví dụ cơ bản, cần kiểm tra plugin repositories và các repository đặc biệt của dự án.
- URL trỏ vào **group endpoint để đọc dependency**.
- Nếu group yêu cầu đăng nhập, cấu hình `<server>` tương ứng với `id` mirror; đưa credential qua secret manager hoặc Maven settings được CI tạo an toàn, không commit mật khẩu vào Git.
- Các dự án có chính sách riêng về snapshots, plugin, multiple repositories hoặc mirrors cần điều chỉnh phù hợp. Đừng đặt mọi pipeline production vào `maven-dev` chỉ để một build thiếu snapshot được chạy qua.

Để **publish** một release, cấu hình `distributionManagement` hoặc lệnh deployment trỏ đến **hosted repository phát hành**, không tự động trỏ vào group:

```xml
<distributionManagement>
  <repository>
    <id>nexus-maven-releases</id>
    <url>https://nexus.example.internal/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-maven-snapshots</id>
    <url>https://nexus.example.internal/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Đây là **đoạn trong `pom.xml`**, không phải toàn bộ POM. Credential để Maven deploy được cấu hình theo `server id` trong settings của CI, với quyền publish tối thiểu.

**Kiểm tra định tuyến:** `mvn dependency:tree` giúp quan sát dependency được phân giải; để xác nhận request thực sự qua group, xem log Maven (`-X` khi cần và kiểm soát thông tin nhạy cảm) cùng log/metrics của Nexus. Dùng `mvn -U` có thể giúp yêu cầu cập nhật metadata theo hành vi Maven, nhưng không nên coi nó là cách sửa mọi lỗi cache hoặc quyền.

## 6. Thiết kế npm group và phân biệt đường cài đặt với đường publish

Đối với npm:

```text
npm-internal  = npm hosted  (package của tổ chức)
npmjs-proxy   = npm proxy   (registry công khai được phép)
npm-read      = npm group   (internal + proxy)
```

Client có thể đọc từ group bằng `.npmrc`:

```ini
registry=https://nexus.example.internal/repository/npm-read/
always-auth=true
```

`always-auth` là ví dụ tùy chọn cần kiểm tra với phiên bản npm và yêu cầu xác thực; tùy phiên bản client, tùy chọn này có thể không còn được hỗ trợ hoặc cần thiết. Có thể dùng cấu hình registry thuần:

```ini
registry=https://nexus.example.internal/repository/npm-read/
```

Nếu cần scope riêng, cấu hình registry theo scope, ví dụ:

```ini
@acme:registry=https://nexus.example.internal/repository/npm-read/
```

Các cấu hình npm trên là minh họa **đọc/cài đặt**. Credential nên được inject bởi CI hoặc secret manager theo host/path registry chính xác, tránh đưa token vào file được commit.

Ví dụ kiểm tra:

```bash
npm view lodash version --registry=https://nexus.example.internal/repository/npm-read/
npm install --registry=https://nexus.example.internal/repository/npm-read/
```

Nếu thư viện nội bộ được publish vào `npm-internal`, có thể chỉ định đường publish trực tiếp đến hosted repository:

```bash
npm publish --registry=https://nexus.example.internal/repository/npm-internal/
```

`npm publish` dùng package hiện tại và các yêu cầu xác thực phù hợp; chỉ thực hiện với package thử nghiệm trong repository được cấp quyền. Tùy loại package/scoped package và phiên bản client, `publishConfig.registry` trong `package.json` cũng có thể được dùng để chỉ rõ endpoint publish.

**Lưu ý:** Khi một package tồn tại cả ở hosted và proxy, việc npm nhìn thấy các version, dist-tag và tarball chịu tác động của quy tắc metadata của registry/group. Không tự khẳng định “internal luôn thắng” cho mọi yêu cầu. Kiểm tra `npm view <package>@<version>` và nguồn tarball thực tế; với build quan trọng, dùng `package-lock.json` được kiểm soát và đối chiếu checksum integrity.

## 7. Thiết kế Docker group: endpoint registry, manifest và layer

Docker khác Maven/npm vì client giao tiếp bằng **Docker Registry HTTP API** (thường qua đường `/v2/` của hostname registry). Trong Nexus, một Docker group có thể tổng hợp các Docker hosted/proxy repository được cấu hình hợp lệ.

```mermaid
flowchart LR
    D["Docker client / Kubernetes"]
    DG["Docker group endpoint"]
    DH["Docker hosted: nội bộ"]
    DP["Docker proxy: upstream"]
    DU["Upstream registry được phép"]
    D -->|"pull image theo tag/digest"| DG
    DG --> DH
    DG --> DP
    DP --> DU
```

Một môi trường có thể cấu hình hostname/port riêng cho endpoint đọc group, ví dụ:

```text
registry-read.example.internal
```

Và endpoint khác cho hosted dùng để push:

```text
registry-push.example.internal
```

Khi được định tuyến HTTPS đúng cách, client có thể chạy:

```bash
docker pull registry-read.example.internal/team/api:1.4.0
docker tag local-api:1.4.0 registry-push.example.internal/team/api:1.4.0
docker push registry-push.example.internal/team/api:1.4.0
```

Lưu ý các tên host và image là giả định. Image `local-api:1.4.0` phải tồn tại trước khi `docker tag`; tài khoản Docker cần được xác thực và có quyền tương ứng với endpoint. Một số triển khai dùng port registry riêng (ví dụ `:5001`) hoặc reverse proxy theo hostname; chọn cách **được phiên bản Nexus và Docker client hỗ trợ**, không mặc định endpoint `/repository/docker-read/` có thể dùng làm `docker pull` theo cú pháp Maven.

**Tại sao phải thử riêng Docker?** Docker pull liên quan manifest, config và nhiều layer theo digest; tag có thể thay đổi tham chiếu. Nếu hai nguồn có cùng tên image/tag nhưng nội dung khác nhau, group có thể trả image không trùng với kỳ vọng. Truyền tham chiếu `image@sha256:...` giúp cố định nội dung theo digest, nhưng vẫn cần bảo đảm manifest/blob đó tồn tại và được phép truy cập qua endpoint đang sử dụng. Với image đa nền tảng, phân biệt digest của image index/manifest list và manifest cho từng kiến trúc.

**Đường push:** mặc định thiết kế publish trực tiếp vào Docker hosted để dễ kiểm soát. Trước khi cho phép push qua group hoặc thành viên ghi đích, phải xác nhận chức năng đó được **đúng phiên bản/edition/cấu hình** hỗ trợ, tránh coi mọi group là endpoint ghi.

## 8. Quyền truy cập và ranh giới tin cậy

Một URL group đơn giản hóa cấu hình, nhưng làm tăng tầm quan trọng của **quyền đọc đúng phạm vi**. Nếu group đưa một repository nhạy cảm vào tập thành viên, cần kiểm tra quyền của người gọi có thực sự ngăn truy cập ngoài phạm vi cho phép không.

Thiết kế quyền theo vai trò:

| Chủ thể | Điểm truy cập | Mục đích và quyền cần thiết |
| --- | --- | --- |
| Developer thông thường | Group dành cho development | Đọc artifact công khai/nội bộ được cho phép |
| CI build | Group cho CI | Đọc dependency cần build, không có quyền xóa hoặc sửa cấu hình |
| Job publish release | Hosted release | Upload phiên bản sau kiểm thử, không có quyền quản trị hệ thống |
| Job publish snapshot | Hosted snapshot | Upload bản thử nghiệm, có phạm vi riêng |
| Job triển khai | Group/hosted release theo chính sách | Đọc artifact theo version/digest đã phê duyệt |
| Nexus administrator | Giao diện và API quản trị | Thay đổi thành viên, quyền, retention theo quy trình được duyệt |

Các nguyên tắc thực hành:

1. **Tách tài khoản dịch vụ** dùng để đọc và để ghi; giới hạn quyền tối thiểu.
2. **Không dùng admin credential trong CI** để Maven/npm/Docker cài package.
3. **Bảo vệ secret** bằng cơ chế của hệ thống CI; tránh xuất token ra log và không lưu trong repository mã nguồn.
4. **Dùng HTTPS** và chứng chỉ được client tin cậy; không sao chép cấu hình bỏ kiểm tra TLS từ lab sang production.
5. **Rà soát thành viên group** trước khi thêm kho chứa dữ liệu nội bộ hạn chế, kho thử nghiệm hoặc proxy tới upstream mới.
6. **Kiểm thử quyền âm tính**: tài khoản chỉ đọc phải bị từ chối khi publish, xóa hoặc truy cập repository vượt quyền.

### 8.1. Group không có nghĩa là được đọc mọi thứ trong thành viên

Quyền thực tế phụ thuộc mô hình privilege, version/edition và endpoint được yêu cầu. Không suy diễn rằng “đã được đọc group” đồng nghĩa “được phép đọc trực tiếp mọi hosted repository thành viên”, hoặc ngược lại. Khi kiểm thử, thử **cả URL group và URL từng repository đích** với đúng tài khoản để xác định phạm vi có đúng chính sách hay không.

Tương tự, nếu một group chứa nhiều repository, việc client thấy gói nào còn phụ thuộc quyền và chính sách phân giải. Không dùng group để vượt qua những giới hạn đã được thiết lập ở các repository.

## 9. Hiệu năng, cache và tác động đến độ tin cậy

Group giảm số endpoint mà client cần cấu hình. Tuy nhiên, lợi ích về tốc độ thường đến từ **proxy cache**, vị trí mạng và cách Nexus phục vụ blob, chứ không phải vì group tự tạo thêm bản sao local.

Các tình huống:

| Trường hợp | Điều thường xảy ra | Điều cần xác minh |
| --- | --- | --- |
| Package đã ở hosted | Có thể phục vụ từ Nexus nội bộ | Disk I/O, mạng, quyền và mức tải |
| Package public đã được proxy cache | Có thể tránh tải lại byte từ upstream | Chính sách cache, metadata và trạng thái cache |
| Package lần đầu yêu cầu | Proxy có thể cần upstream | DNS, TLS, egress, timeout, upstream availability |
| Proxy upstream bị lỗi | Nội dung chưa cache có thể không truy cập được | Hành vi cache miss/TTL, kỳ vọng offline |
| Nhiều CI runner cùng tải | Một endpoint chung giúp chuẩn hóa nhưng tạo tải tập trung | Thông lượng đồng thời, p95 latency, 4xx/5xx, disk/network |
| Group có nhiều thành viên | Có thể tăng độ phức tạp phân giải | Trùng tên/path, metadata, thứ tự và thời gian phản hồi |

**Điểm lỗi tập trung:** nếu mọi CI chỉ cấu hình URL Nexus group, sự cố Nexus hoặc DNS/reverse proxy có thể ảnh hưởng nhiều pipeline. Cần giám sát, dự phòng lưu trữ và khôi phục; với yêu cầu HA, sử dụng kiến trúc được phiên bản/edition hỗ trợ. Chỉ tạo nhiều replica container không bảo đảm HA an toàn cho datastore và blob.

### 9.1. Thay đổi group cần quản lý như thay đổi hạ tầng

Thêm, bỏ hoặc đổi thứ tự thành viên có thể thay đổi kết quả resolution của các build mà không sửa `pom.xml` hay `package.json`. Trước khi sửa:

1. Ghi lại **cấu hình thành viên hiện tại** và lý do thay đổi.
2. Chọn dependency/image đại diện, gồm trường hợp có khả năng trùng tên.
3. Thử cấu hình mới trên môi trường không ảnh hưởng production.
4. So sánh version và checksum/digest trước/sau; kiểm tra lockfile và logs.
5. Triển khai thay đổi theo lịch phù hợp, theo dõi lỗi download và có cách phục hồi cấu hình.

Khi rút một proxy khỏi group, đừng coi dữ liệu cache cũ ở blob store là đảm bảo rằng client sẽ tiếp tục phân giải được package đó. Group chỉ cung cấp các nguồn còn được cấu hình và cho phép.

## 10. Retention, cleanup và backup: group không giữ bản sao riêng

Một câu hỏi thực tế: “Đã tải artifact qua `maven-prod` rồi, nếu xóa release trong `maven-releases` thì group vẫn còn bản sao chứ?” Thông thường **không**. Group tổng hợp quyền truy cập các thành viên; nó không tự sao chép toàn bộ byte vào vùng lưu trữ độc lập của group.

Hệ quả:

- **Cleanup policy** cần đánh giá ở repository/blob store thực sự lưu hoặc cache artifact; không mặc định cleanup trên group sẽ tạo vòng đời độc lập.
- **Retention** của hosted release phải đủ dài cho rollback và điều tra sự cố. Với proxy, thời hạn cache và hành vi làm mới metadata có thể khác chính sách giữ artifact nội bộ.
- **Backup** phải bao gồm nội dung blob và metadata/cấu hình cần thiết theo kiến trúc Nexus và quy trình được hỗ trợ. Sao lưu một danh sách tên group **không** đủ phục hồi các artifact thuộc hosted/proxy.
- **Restore test** phải xác nhận client tải lại được artifact qua group và checksum/digest trùng bản đã lưu.

```text
Backup/restore Nexus hiệu quả
    = repository config + metadata cần thiết + nội dung blob
    + phương án nhất quán và kiểm chứng phục hồi
```

Không sửa trực tiếp file trong blob store để “chuyển artifact sang group” hoặc giải quyết lỗi không tìm thấy. Dữ liệu và tham chiếu phải được quản lý qua cơ chế/API được hỗ trợ của Nexus.

## 11. Hướng dẫn kiểm thử group từ phía client

Sau khi cấu hình, cần test ít nhất ba nhóm: **đọc được đúng artifact**, **không đọc/ghi vượt quyền**, **ổn định khi cache/upstream có vấn đề**.

### 11.1. Maven — kiểm tra tài nguyên nội bộ và công khai

Ví dụ chỉ kiểm tra status qua URL group (đổi tên miền, path và artifact thành dữ liệu của hệ thống bạn):

```bash
curl --fail --location --head \
  "https://nexus.example.internal/repository/maven-prod/org/example/billing-api/1.4.2/billing-api-1.4.2.jar"
```

Lưu ý: `HEAD` có thể được backend/proxy/format xử lý khác `GET`. Nếu muốn xác thực đầy đủ byte, tải bằng `GET`, đối chiếu checksum và chạy `mvn dependency:resolve` bằng client thật.

Ví dụ tải để so checksum:

```bash
curl --fail --location \
  --output billing-api-1.4.2.jar \
  "https://nexus.example.internal/repository/maven-prod/org/example/billing-api/1.4.2/billing-api-1.4.2.jar"
sha256sum billing-api-1.4.2.jar
```

Nếu group yêu cầu đăng nhập, sử dụng credential được quản lý và truyền an toàn qua cơ chế phù hợp; không gõ mật khẩu trong lệnh mà shell history hoặc CI log sẽ ghi lại.

### 11.2. npm — kiểm tra metadata và tarball

```bash
npm view @acme/internal-utils versions --json \
  --registry=https://nexus.example.internal/repository/npm-read/

npm install --ignore-scripts \
  --registry=https://nexus.example.internal/repository/npm-read/
```

`--ignore-scripts` chỉ phù hợp cho một số bài kiểm tra ban đầu và có thể làm ứng dụng thực không hoạt động nếu package cần lifecycle scripts. Với test end-to-end thực tế, dùng môi trường cách ly và quy trình install đúng của dự án. Khi lỗi, kiểm tra npm client đang dùng registry nào (kể cả cấu hình theo scope) và URL tarball trong metadata.

### 11.3. Docker — kiểm tra registry endpoint và image digest

```bash
docker login registry-read.example.internal
docker pull registry-read.example.internal/team/api:1.4.0
docker image inspect registry-read.example.internal/team/api:1.4.0
```

Không chạy lệnh đăng nhập nếu registry đã cho phép pull ẩn danh và chính sách không yêu cầu; tránh dùng mật khẩu inline. Với yêu cầu cố định artifact, lấy và ghi nhận manifest digest từ pipeline đáng tin cậy, sau đó test pull bằng tham chiếu `@sha256:` chính xác.

### 11.4. Ma trận kiểm thử trước khi go-live

| Bài test | Kỳ vọng | Nếu không đạt |
| --- | --- | --- |
| Maven release nội bộ qua group production | Đúng phiên bản, checksum | Kiểm tra hosted thành viên, URL, quyền, trùng path |
| Maven dependency công khai qua proxy thành viên | Tải được theo chính sách cache/upstream | Kiểm tra proxy, egress, DNS/TLS, cache |
| Maven snapshot qua group production | Không truy cập nếu chính sách cấm snapshot | Kiểm tra membership và nguồn khác có trùng artifact |
| npm package nội bộ qua group | Metadata version và tarball phù hợp | Kiểm tra scope, publish path, metadata và auth |
| Docker image qua group | Pull manifest/layer thành công, digest phù hợp | Kiểm tra hostname/port, connector, TLS và storage |
| User chỉ đọc cố publish | Bị từ chối theo chính sách | Kiểm tra privilege/role và endpoint publish |
| Thay đổi thứ tự thành viên ở staging | Không đổi byte ngoài dự kiến | So checksum/digest, trùng tên và cache |
| Upstream tạm không truy cập | Hành vi đúng với giới hạn cache đã thống nhất | Kiểm tra cache miss, TTL, timeout và retry |
| Khôi phục từ backup | Group vẫn phân giải đúng artifact đã lưu | Kiểm tra metadata, blob, cấu hình thành viên |

## 12. Xử lý sự cố khi dùng group

| Triệu chứng | Nguyên nhân cần phân biệt | Hướng kiểm tra |
| --- | --- | --- |
| `404 Not Found` qua group | Sai tọa độ/path, thiếu member, policy hoặc asset bị xóa | So URL group và hosted/proxy thành viên, kiểm tra version và quyền |
| `401 Unauthorized` / `403 Forbidden` | Chưa đăng nhập, credential hết hạn, privilege không đủ | Kiểm auth đúng format, role, token và log liên quan |
| Maven thấy bản snapshot khi release | Group production chứa kho snapshot hoặc trùng version | Kiểm membership, version policy, metadata và cấu hình Maven |
| npm nhận version/tag ngoài mong đợi | Metadata cache, `dist-tags`, package trùng hoặc registry theo scope | Kiểm `npm view`, URL registry, lockfile và thành viên |
| Docker pull lỗi dù UI Nexus vẫn chạy | Registry host/port, reverse proxy, TLS hoặc thiếu layer/manifest | Test registry `/v2/`, client error, connector và blob/log |
| Một dependency public tải được trên mạng A nhưng không trên mạng B | DNS, firewall, TLS trust hoặc đường truy cập khác nhau | So runner/network, CA, proxy, NAT và log |
| Build chậm lần đầu rồi nhanh về sau | Proxy cache miss và tải upstream lần đầu | Đo latency/cache với package đại diện |
| Search UI có artifact nhưng group tải lỗi | Chỉ mục, phân giải path, quyền hoặc blob | Kiểm GET thực, thành viên, checksum và log |
| Sau khi sửa group, build lấy bản khác | Đổi membership/order hoặc metadata/cache | So cấu hình trước/sau và kiểm checksum/digest |

### 12.1. Quy trình chẩn đoán từng bước

Khi một pipeline thông báo không tìm thấy dependency:

1. **Thu thập yêu cầu cụ thể:** loại package, group URL, name/version, classifier hoặc image tag/digest, mã lỗi, thời điểm và runner.
2. **Xác nhận cấu hình client:** Maven settings/mirror, npm registry theo scope, Docker host/port/TLS. Client có thực sự gọi đúng group không?
3. **Kiểm tra quyền:** dùng tài khoản dịch vụ thật với quyền cần thiết; tránh thay ngay bằng admin để “chạy cho được”.
4. **Xác nhận thành viên:** repository được kỳ vọng có nằm trong group, đúng định dạng, trạng thái hoạt động và policy không?
5. **Kiểm tra nguồn:** hosted có asset đúng không; proxy đã cache hay cần upstream; upstream có đang lỗi hoặc trả metadata khác không?
6. **So nội dung:** nếu lấy được artifact nhưng nghi sai nguồn, đối chiếu checksum/digest với bản CI đã kiểm thử.
7. **Xem log và tác vụ nền:** kiểm tra lỗi lưu trữ, timeout, metadata/index, reverse proxy. Chỉ dùng API/công cụ được hỗ trợ.
8. **Khắc phục có kiểm soát:** thay cấu hình hoặc chính sách cần thiết, test trên staging, rồi kiểm tra lại pipeline.

Đừng xóa ngẫu nhiên blob, chỉnh trực tiếp database hoặc đổi cấu hình group production nhiều lần khi chưa xác định nguyên nhân. Những thao tác đó có thể làm mất thông tin cần điều tra hoặc tăng rủi ro gián đoạn.

## 13. Tình huống thực tế: chọn cấu trúc group cho doanh nghiệp

### Tình huống A — Một endpoint Maven cho tất cả nhóm

**Bối cảnh:** Doanh nghiệp có 15 dịch vụ Java, 4 thư viện nội bộ và dependency từ Maven Central. Một số dự án dùng snapshots, còn pipeline release phải ổn định.

**Thiết kế:** Tạo `maven-dev` (snapshot + release + proxy) cho phát triển và `maven-prod` (release + proxy) cho phát hành. Mỗi pipeline có mirror đúng môi trường; lệnh publish gửi đến hosted phù hợp.

**Kiểm chứng:** Build CI release không resolve được snapshot chỉ tồn tại ở `maven-snapshots`; build dev tải đúng snapshot; dependency công khai qua proxy hoạt động. Kiểm tra trường hợp tọa độ Maven trùng giữa nội bộ và public trước khi go-live.

### Tình huống B — Một package npm bị trùng tên

**Bối cảnh:** `internal-utils` tồn tại trong npm hosted, nhưng public registry cũng có một package cùng tên. Một dự án tự động nâng version theo range và install qua npm group.

**Rủi ro:** Kết quả phân giải version/metadata có thể không như ý hoặc tải nhầm package; tùy format, thứ tự, cache và lockfile, behavior khác nhau.

**Thiết kế:** Chuyển package nội bộ sang scope do công ty kiểm soát như `@acme/internal-utils`, xác định namespace và policy rõ ràng, dùng lockfile, pin version và kiểm tra provenance. Đánh giá package hiện có trước khi thay đổi tên để tránh phá build.

### Tình huống C — Docker group đọc chung, hosted dùng publish

**Bối cảnh:** Có Docker image nội bộ và image upstream; nhóm muốn người triển khai chỉ nhớ một hostname để pull. CI vẫn build/push image nội bộ.

**Thiết kế:** Dùng Docker group làm endpoint đọc đã được kiểm tra trên version/edition triển khai; CI publish vào Docker hosted qua endpoint riêng. Thiết lập TLS, reverse proxy/connector, tài khoản và quyền theo mục đích.

**Kiểm chứng:** Pull image nội bộ và upstream qua group, ghi digest; thử quyền user chỉ đọc không thể push. Kiểm tra xung đột tên image/tag và hành vi khi upstream không khả dụng.

### Tình huống D — Thay đổi nhóm repository làm build thất bại

**Bối cảnh:** Quản trị viên bỏ một proxy khỏi `maven-prod` để kiểm soát egress. Ngày hôm sau, một pipeline báo thiếu dependency.

**Phân tích:** Group không giữ bản sao riêng thay thế proxy. Dependency chỉ có qua proxy đó sẽ không còn được phân giải thông qua group, dù blob cache có thể vẫn nằm trong backend.

**Hướng xử lý:** Đối chiếu dependency thực tế, xác định nguồn hợp lệ mới hoặc repository đã được mirror/nhập artifact theo quy trình; kiểm tra trên staging rồi thay đổi thành viên có chủ đích. Không giải quyết bằng việc thêm lại upstream không được phê duyệt mà không đánh giá chính sách.

## 14. Bài tập thực hành

### Bài tập 1 — Thiết kế group theo môi trường

Một công ty có:

- `maven-releases` (hosted).
- `maven-snapshots` (hosted).
- `maven-central` (proxy).
- `npm-internal` (hosted).
- `npmjs` (proxy).
- `docker-hosted` (hosted).

Yêu cầu: production không dùng Maven snapshot; developer được dùng snapshot; npm client đọc được package nội bộ và công khai; CI phải publish artifact lên đúng đích.

**Câu hỏi:** Tạo những group nào? Group nào có thành viên gì? Job publish dùng endpoint nào?

**Gợi ý đáp án:** `maven-prod` chứa `maven-releases` + `maven-central`; `maven-dev` thêm `maven-snapshots`; `npm-read` chứa `npm-internal` + `npmjs`. CI Maven publish trực tiếp vào hosted releases/snapshots; npm publish vào `npm-internal`. Với Docker, trước tiên hosted đủ cho push/pull; chỉ tạo Docker group nếu có nhu cầu nhiều nguồn Docker tương thích và cấu hình client/registry phù hợp.

### Bài tập 2 — Phát hiện xung đột version

Group Maven gồm hosted nội bộ và proxy public, cả hai có đường dẫn tương ứng `org/acme/util/1.0.0/util-1.0.0.jar`, nhưng checksum khác nhau.

**Câu hỏi:** Có thể kết luận artifact trả về luôn là bản của hosted không? Cần làm gì trước khi dùng ở production?

**Gợi ý đáp án:** Không được kết luận chỉ từ kiểu repository. Kiểm tra thứ tự thành viên, behavior phiên bản/định dạng, metadata/cache và request thực. Quy hoạch namespace tránh trùng, pin phiên bản, dùng checksum/digest, xây chính sách phát hành bất biến và thử bằng Maven client thực.

### Bài tập 3 — Group có phải backup?

Mỗi tuần công ty backup file YAML ghi tên group và thành viên, nhưng không backup blob store hoặc metadata của các hosted repository. Sau lỗi ổ đĩa, họ muốn khôi phục các bản release cũ.

**Câu hỏi:** Vì sao cách này không đủ? Cần bổ sung những gì?

**Gợi ý đáp án:** Cấu hình group chỉ mô tả đường đọc; không chứa artifact thực. Cần backup nhất quán nội dung blob, metadata/datastore, cấu hình và thành phần liên quan theo quy trình hỗ trợ; định kỳ restore thử và tải artifact bằng version/digest để kiểm chứng.

### Bài tập 4 — Tái lập kết quả npm

Một pipeline dùng `npm install` qua group, `package.json` khai báo `"some-package": "^2.0.0"` nhưng không commit lockfile. Sau khi upstream phát hành version mới, build cho kết quả khác.

**Câu hỏi:** Có phải group bị lỗi? Làm sao tăng độ tái lập?

**Gợi ý đáp án:** Không đủ bằng chứng kết luận group lỗi: quy tắc semver cho phép version mới trong range, metadata cache có thể thay đổi. Sử dụng lockfile được kiểm soát và `npm ci` khi phù hợp, kiểm tra package integrity, nguồn registry, chính sách version và provenance. Group cung cấp đường đọc chung nhưng không khóa dependency thay client.

### Bài tập 5 — Đo hiệu quả group/proxy

Một nhóm nhận định “sau khi tạo group, mọi build sẽ nhanh gấp đôi”.

**Câu hỏi:** Thiết kế phép đo bác bỏ hoặc xác nhận nhận định này.

**Gợi ý đáp án:** Chọn workload đại diện, đo p50/p95 thời gian tải, tỷ lệ lỗi, số byte mạng, cache hit/miss, CPU/đĩa Nexus; chạy cả trường hợp cache lạnh và cache ấm từ runner tương đương. Group có thể đơn giản hóa cấu hình; tăng tốc thường đến từ proxy cache, mạng và năng lực máy chủ, nên không có hệ số tăng tốc cố định.

## 15. Checklist thiết kế group trước khi triển khai

| Hạng mục | Câu hỏi xác minh |
| --- | --- |
| Định dạng | Group và các thành viên có cùng format được hỗ trợ không? |
| Mục đích | Group này dành cho dev, CI hay production? Có nguồn thử nghiệm không phù hợp không? |
| Membership | Đã có danh sách member và thứ tự được phê duyệt? |
| Xung đột | Có package trùng tọa độ/tên/tag giữa hosted và proxy không? |
| Upstream | Proxy có nguồn tin cậy, TLS, egress và chính sách cache phù hợp? |
| Client | Maven/npm/Docker dùng đúng endpoint/hostname và phiên bản client hỗ trợ? |
| Publish | Job publish đi đúng hosted; nếu dùng group writable có bằng chứng hỗ trợ? |
| Phân quyền | Tài khoản đọc, publish và admin tách biệt, đã kiểm thử quyền âm tính? |
| Tính toàn vẹn | Có lockfile/checksum/digest và khả năng truy xuất bản phát hành? |
| Hiệu năng | Đã đo tải đồng thời, metadata, cache miss và lỗi upstream? |
| Vòng đời | Retention/cleanup áp dụng tại thành viên phù hợp; không xóa release còn cần rollback? |
| Phục hồi | Backup/restore cả blob, metadata, cấu hình và thử pull artifact qua group? |
| Thay đổi | Có kế hoạch rollback cấu hình group, xác minh trước/sau bằng build tiêu biểu? |

## 16. Tổng kết

**Group repository là một điểm truy cập thống nhất để client đọc artifact từ nhiều repository thành viên cùng định dạng.** Nó đơn giản hóa cấu hình Maven, npm, Docker trong CI/CD và tạo nơi quản lý các nguồn phụ thuộc, nhưng không tự sao chép mọi artifact hoặc đảm bảo an toàn cho package.

Kiến trúc hiệu quả thường **publish vào hosted**, **proxy nguồn ngoài có kiểm soát** và **cho client đọc qua group** phù hợp từng môi trường. Hiểu thứ tự thành viên, xung đột tọa độ, cơ chế metadata/cache, phân quyền, retention và backend giúp tránh tình trạng build lấy nhầm artifact hoặc không tìm được phiên bản cần rollback.

Khi đưa group vào production, cần kiểm thử thực tế với từng định dạng và tài khoản CI, so sánh checksum/digest của các phiên bản quan trọng, đo hiệu năng từ runner thật và thử khôi phục end-to-end.
