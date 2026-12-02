# Phân biệt làm mới cache với xóa artifact đã lưu trong Nexus Repository

> **Chương:** Proxy và cache  
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`  
> **Ngữ cảnh:** Sonatype Nexus Repository quản lý artifact trong chuỗi build/phát hành bằng hosted, proxy và group repository cho Maven, npm, Docker/OCI cùng các format khác. Việc làm mới cache khác về bản chất với xóa dữ liệu; phân biệt đúng giúp bảo vệ build lặp lại được, release, băng thông upstream, dung lượng và quy trình CI/CD.  
> **Thời điểm tham chiếu:** 30/11/2026. Tên nút giao diện, quyền, policy, task và tính năng khôi phục có thể thay đổi theo Nexus Repository version/edition và triển khai Cloud/self-hosted. Ví dụ chỉ dành cho lab hoặc quy trình đã phê duyệt.

## 1. Mục tiêu bài học

Sau bài học, người học có thể:

1. Giải thích sự khác nhau giữa **Invalidate Cache**, **Delete Asset**, **Delete Component**, **Cleanup Policy** và **Compact Blob Store**.
2. Hiểu một proxy cache lưu gì, tại sao Maven/npm có thể vẫn thấy phiên bản cũ hoặc 404 sau khi upstream đã thay đổi, và vì sao xóa dữ liệu không phải cách mặc định để làm mới metadata.
3. Chọn thao tác **ít gây ảnh hưởng nhất** khi gặp các tình huống: version vừa phát hành không xuất hiện, metadata cũ, package bị upstream xóa, package độc hại, disk sắp đầy hoặc chỉ search không thấy component.
4. Dùng giao diện và API của Nexus để kiểm kê, làm mới cache **có chủ đích** và chỉ xóa artifact khi đã được phê duyệt.
5. Phân biệt cache server Nexus với Maven `~/.m2/repository`, npm cache và image layers trên Docker client.
6. Thiết kế runbook, ghi bằng chứng trước/sau thao tác và giám sát ảnh hưởng đến CI/CD, backup/restore và tính bất biến release.

**Điều cần nhớ:** **Làm mới cache không phải xóa binary**, còn **xóa binary không bảo đảm thông tin mới xuất hiện đúng ngay lập tức**. Cả hai cũng không đồng nghĩa “đã thu hồi dung lượng vật lý”.

## 2. Proxy, hosted, group và vị trí artifact

Nexus Repository hỗ trợ các loại repository:

| Loại | Vai trò | Dữ liệu thuộc ai? | Hệ quả với cache và xóa |
|---|---|---|---|
| **Hosted** | Lưu Maven release/SNAPSHOT, npm private package hoặc Docker image do tổ chức publish | Nexus là nơi lưu có thẩm quyền theo kiến trúc tổ chức | Xóa component/asset có thể làm **mất bản phát hành nội bộ**; không có upstream mặc định để lấy lại |
| **Proxy** | Lấy dependency từ Maven Central, npmjs, Docker Hub hoặc upstream riêng | Upstream mới là nguồn ban đầu; Nexus giữ bản cache | Xóa artifact đã cache có thể buộc Nexus **tải lại** khi client request và upstream còn cung cấp nó |
| **Group** | Một URL đọc hợp nhất nhiều hosted/proxy cùng format | Nhóm member vẫn giữ binaries | Invalidate group có thể tác động nhiều member; “xóa trong group” không thay thế thao tác với repository chứa dữ liệu |

Ví dụ mô hình Maven:

```mermaid
flowchart LR
  M["Maven / Gradle / CI runner"] --> L["Local repo ~/.m2"]
  L -->|"cache miss hoặc cần kiểm tra"| G["maven-public · group"]
  G --> H["maven-releases · hosted"]
  G --> P["maven-central · proxy"]
  P --> N["Proxy cache:\nJAR, POM, metadata, not-found"]
  N -->|"miss / hết hiệu lực cache"| U["Maven Central · upstream"]
```

**Group không tạo bản sao binary thứ hai** cho mỗi member. Khi request qua group, Nexus chọn nguồn theo thứ tự member và logic giao thức. Nếu artifact có cùng tọa độ trong nhiều member, thay đổi thứ tự có thể đổi nội dung client nhận. Vì vậy trước khi xóa hoặc invalidate, phải biết component/asset thực nằm ở **hosted hay proxy nào**.

### 2.1. “Artifact” trong Nexus không phải lúc nào cũng là một file

Các thuật ngữ:

- **Component:** đơn vị package logic (ví dụ Maven `com.acme:billing:1.4.2` hoặc npm `@acme/lib@1.4.2`). Một component có thể gồm nhiều asset.
- **Asset:** file/đối tượng cụ thể như Maven `.jar`, `.pom`, `maven-metadata.xml` hoặc npm package metadata/tarball, tùy format.
- **Blob:** dữ liệu nhị phân/metadata được lưu trong **blob store**; metadata quan hệ nằm trong database Nexus.
- **Cached negative result:** dấu hiệu yêu cầu thất bại 404/không tìm thấy được Nexus ghi nhớ một thời gian để tránh liên tục hỏi upstream.
- **Local client cache:** dữ liệu trên máy developer/runner; **không phải** cache server.

Xóa **một asset** có phạm vi khác xóa **toàn component và các asset liên quan**. Trong Docker, tag, manifest, digest và layers có quan hệ chia sẻ; xóa bừa một đối tượng có thể làm pull theo tag hoặc digest bị lỗi.

## 3. Bảng quyết định quan trọng nhất

| Thao tác | Tác động chính | Xóa artifact/bytes đã có? | Khi nào hợp lý? | Nguy cơ |
|---|---|---|---|---|
| **Invalidate Cache** (proxy/group) | Hết hạn tuổi metadata/component cache, xóa **Not Found Cache**, để request tiếp theo kiểm tra upstream | **Không**; không tự download lại toàn bộ | Version mới chưa hiện, cache 404, metadata cần kiểm tra lại | Tăng request/latency upstream, trên group ảnh hưởng nhiều member |
| **Delete Asset** | Bỏ một asset đã lưu ở repository | **Có** ở mức nội dung được phục vụ; thu hồi bytes vật lý có thể trễ | Asset cụ thể sai/hỏng, cần ép lấy lại dữ liệu đã xác minh ở proxy, trường hợp metadata npm đặc thù | Mất file, phá manifest/POM/metadata, có thể bị refetch ngay |
| **Delete Component** | Xóa package/version logic cùng các asset liên quan | **Có** ở mức component; có thể vẫn soft-delete trước khi compact | Component không còn được phép sử dụng, rollback/quy trình xóa được duyệt | Mất bản phát hành, ảnh hưởng consumer và audit |
| **Cleanup Policy** | Tự động chọn/xóa các component theo age/usage/version và lịch task | **Có**, theo phạm vi rule; có thể soft-delete | Quản lý dung lượng proxy/snapshot, retention được phê duyệt | Xóa nhiều version, khó phát hiện nếu rule sai |
| **Compact Blob Store** | Thu hồi blob đã bị đánh dấu xóa, theo backend/task | **Có**, thường là hard-delete/thu hồi storage | Sau cleanup/xóa khi cần lấy lại dung lượng | Có thể mất khả năng phục hồi dữ liệu soft-deleted, tải I/O |
| **Rebuild Search Index** | Đồng bộ index để search thấy component/asset đã có | **Không**; không chữa stale proxy content | UI Search thiếu kết quả trong khi GET/Browse đúng | Tốn CPU/I/O; nhầm với metadata Maven |
| **Xóa Maven/npm/Docker local cache** | Làm mới dữ liệu trên **một client/runner** | Chỉ ở client, không đụng Nexus | Client duy nhất thấy dữ liệu cũ hoặc metadata lỗi | Tốn tải lại, có thể xóa local package tự build |
| **Delete Repository** | Xóa nguyên cấu hình/dữ liệu repo theo tính năng và phiên bản | **Rất rộng** | Chỉ khi decommission có kế hoạch | Mất URL, member, quyền, content và khả năng build |

Đặc biệt: **Invalidate Cache không phải “Clear cache data”**. Tài liệu [Repository Actions](https://help.sonatype.com/en/repository-actions.html) của Sonatype nói rõ: việc invalidate làm mới thời hạn kiểm tra và not-found cache, **không xóa components hoặc download lại tất cả binaries**. Trên group, hành động có thể tác động đến các member và phần metadata được group giữ.

### 3.1. Phân biệt “người dùng không còn thấy” với “bytes đã được thu hồi”

Một component bị xóa qua UI/API hoặc cleanup có thể **không còn hiện trong Browse/GET**, nhưng blob vẫn ở trạng thái **soft-deleted** và còn chiếm không gian đến khi được compact/được object store xử lý. Vì vậy:

```text
Không còn thấy trên UI  ≠  không còn blob trên disk
Invalidate Cache         ≠  xóa asset/component
Delete Component         ≠  ngay lập tức giải phóng toàn bộ disk
Rebuild Index            ≠  khôi phục binary bị xóa
```

Không can thiệp thủ công vào file trong blob store để “dọn nhanh”: xóa trực tiếp dưới filesystem/S3 có thể làm metadata database và binary mất đồng bộ, gây lỗi không thể tự động khôi phục.

## 4. Nexus proxy quyết định cache còn hợp lệ như thế nào?

Một proxy hoạt động theo logic:

1. Client yêu cầu package hoặc metadata qua proxy (hoặc qua group tới proxy).
2. Nếu cache **chưa có** asset, Nexus hỏi remote, lưu kết quả được phép rồi trả client.
3. Nếu cache **đã có** asset, Nexus xem tuổi cache/policy và có thể phục vụ ngay.
4. Khi dữ liệu cache đã đủ tuổi cần kiểm tra, Nexus gửi request có điều kiện hoặc request khác tới upstream để xác nhận cập nhật; không đồng nghĩa binary luôn bị tải lại.
5. Nếu upstream trả 404, Nexus có thể lưu **negative cache** theo TTL, giảm số request vô ích.

### 4.1. Maximum Component Age

Trong **Settings → Repositories → proxy → Cache** (vị trí field tùy UI):

- **Maximum Component Age**: số phút Nexus có thể giữ component đã cache trước khi cần kiểm tra remote xem nó có thay đổi.
- `1440` phút = 24 giờ; tài liệu Sonatype ghi đây là giá trị mặc định thường gặp cho proxy.
- `-1`: không kiểm tra lại thành phần đã cache; hợp lý khi upstream thực thi **release bất biến**, nếu được duyệt.
- `0`: kiểm tra khả năng cập nhật ở mỗi lượt cần thiết; tăng outbound requests, không đồng nghĩa xóa/tải binary toàn bộ.

Đối với Maven Central, release immutable giúp giảm request; với upstream tự cho phép redeploy hoặc repository phát hành nhiều lần/ngày, cần đặt TTL phù hợp nhưng **nên sửa quy trình release bất biến** thay vì dựa vào refresh liên tục.

### 4.2. Maximum Metadata Age

- Điều khiển khi nào Nexus hỏi lại **metadata**, ví dụ Maven `maven-metadata.xml`, npm packument/version list hoặc registry-specific indexes.
- Có thể cần ngắn hơn ở repository liên tục có version mới.
- Sonatype mô tả với một số **component metadata**, proxy xét **giá trị lớn hơn** giữa Maximum Component Age và Maximum Metadata Age để quyết định lần kiểm tra remote tiếp theo; **không suy ra chỉ metadata=0 chắc chắn có phiên bản mới tức thì**.
- Cần xét thêm upstream `ETag`, `Last-Modified`, cache ở CDN và phiên bản Nexus/format.

**Phân biệt:** Maximum Component/Metadata Age là **cache phía Nexus server**, còn Maven `updatePolicy`, lệnh `-U` hay npm cache là **phía client**. Hai bộ chính sách hoạt động độc lập.

### 4.3. Not Found Cache (Negative Cache)

Khi một package chưa tồn tại ở upstream, Nexus có thể ghi lại kết quả “không có” và không hỏi lại ngay:

```mermaid
sequenceDiagram
  participant C as CI Client
  participant P as Nexus Proxy
  participant U as Upstream Registry
  C->>P: GET gói phiên bản 2.1.0
  P->>U: GET (chưa cache)
  U-->>P: 404 Not Found
  P-->>C: 404, lưu Not Found Cache
  Note over U: Upstream publish 2.1.0
  C->>P: GET 2.1.0 lần nữa
  P-->>C: Có thể trả 404 từ Negative Cache
  Note over P: TTL hết hoặc Invalidate Cache
  C->>P: GET 2.1.0
  P->>U: Kiểm tra lại
  U-->>P: 200 + artifact
  P-->>C: 200, lưu proxy cache
```

**Default TTL thường là 1440 phút (24 giờ)** trên proxy, nhưng phải kiểm tra giá trị thực. Tắt hoàn toàn negative cache có thể tăng request và bị upstream rate-limit; chỉ giảm TTL khi thật sự có nhu cầu cập nhật nhanh và chấp nhận chi phí.

### 4.4. Khi Invalidate Cache không đủ

Invalidate **không ép upstream thay metadata** nếu upstream vẫn trả HTTP `304 Not Modified` dựa trên ETag/Last-Modified cũ. Tài liệu Sonatype về **stale npm metadata sau khi registry public xóa tarball** ghi nhận một tình huống hiếm:

- Upstream xóa tarball bị vi phạm/chứa thành phần độc hại nhưng **không cập nhật** header xác nhận metadata.
- Nexus đã cache npm packument cũ; Invalidate Cache vẫn có thể hỏi lại và nhận kết quả **metadata chưa thay đổi**.
- Với bằng chứng rõ ràng, Sonatype hướng dẫn **xóa chính metadata asset của package cụ thể** trong **npm proxy**, **không xóa thư mục cha**, rồi làm mới local npm cache ở client. Nếu đã có version mới và upstream cập nhật metadata đúng, invalidate/chờ tuổi cache có thể đủ.

Đây là **ngoại lệ xử lý metadata**, không phải lời khuyên “mọi lỗi npm nên delete metadata”. Cần ghi repo, package, response headers, asset ID, kiểm tra security và đánh giá tác động trước khi xóa. Nguồn: [Handling Stale npm Metadata After Registry Package Deletions](https://support.sonatype.com/hc/en-us/articles/44588764417171-Handling-Stale-npm-Metadata-in-Nexus-Repository-After-Registry-Package-Deletions).

## 5. Invalidate Cache: thao tác làm mới an toàn hơn xóa dữ liệu

### 5.1. Khi nào nên invalidate?

Các dấu hiệu phù hợp:

- Upstream mới publish version nhưng Nexus proxy vẫn báo **Not Found**.
- Maven SNAPSHOT metadata chưa cập nhật theo cache age mong muốn.
- Group tổng hợp metadata stale sau khi member/upstream cập nhật và đã kiểm tra quyền/URL.
- Quản trị viên vừa chỉnh cache-age/negative TTL và muốn tác động ngay đối với request kế tiếp trên phạm vi đã chọn.

**Không nên invalidate** chỉ vì:

- Một người dùng có Maven `~/.m2` hoặc npm local cache cũ.
- Hosted release chưa được CI publish.
- Group chưa chứa hosted đúng member.
- Lỗi 401/403 do credentials và role.
- Muốn lấy lại disk space hoặc xóa malware khỏi kho.
- Search index thiếu dữ liệu trong khi download vẫn đúng.

### 5.2. Thao tác qua UI

1. Xác nhận **đúng environment**: dev/staging/prod, Nexus URL, edition/version.
2. Kiểm tra **tên repository và type**. Ví dụ Maven Central là `maven-central` **proxy**, không phải `maven-public` group.
3. Trong **Settings → Repositories** (Classic UI thường **Settings → Repository → Repositories**), chọn đúng proxy.
4. Mở hành động **Invalidate Cache** và xác nhận, nếu tài khoản có quyền.
5. Không kỳ vọng JAR/POM tự biến mất. **Request kế tiếp** mới có thể kích hoạt kiểm tra remote.
6. Test GET metadata/component có kiểm soát, xem HTTP status, response content, Nexus logs và upstream.
7. Ghi nhận thời điểm, scope, người làm, lý do và số request/latency sau thay đổi.

Nếu **invalidate group**, Sonatype mô tả tác động tới member cache và metadata của group; hãy ghi danh sách member và chọn proxy riêng khi đủ để giải quyết vấn đề. Trong môi trường đông CI runner, invalidate rộng có thể làm nhiều request đồng loạt ra upstream.

### 5.3. API làm mới cache

Tài liệu REST API của Nexus có endpoint:

```http
POST /service/rest/v1/repositories/{repositoryName}/invalidate-cache
```

API này áp dụng cho **proxy hoặc group**. Ví dụ chạy trong **lab**, với tài khoản quản trị đã được cấp quyền và secret lưu ở file `.netrc` được bảo vệ:

```bash
# NEXUS_URL=https://nexus.example.internal (không có dấu / cuối)
# NEXUS_NETRC=/đường/dẫn/đã/bảo/vệ/.netrc
# Thao tác thay đổi trạng thái cache, chỉ chạy sau phê duyệt.
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  -X POST \
  "$NEXUS_URL/service/rest/v1/repositories/maven-central/invalidate-cache"
```

**Kết quả HTTP thành công không có nghĩa metadata đã được tải lại**: phải phát sinh request phù hợp rồi so kết quả. Nếu client local vẫn giữ trạng thái lỗi 404, cần xử lý client sau khi server đã được kiểm tra.

Không dùng API `DELETE /service/rest/v1/repositories/{repositoryName}` để “clear cache”: endpoint đó **xóa cả repository**, nguy hiểm hơn rất nhiều và hoàn toàn khác `POST .../invalidate-cache`.

## 6. Delete Asset và Delete Component: xóa dữ liệu thật

### 6.1. Sự khác nhau

| Đối tượng | Ví dụ Maven/npm | Khi xóa sẽ xảy ra |
|---|---|---|
| **Asset** | Một `.jar`, `.pom`, npm metadata document hoặc tarball `.tgz` | Asset cụ thể không còn được Nexus phục vụ như trước; các asset khác của component có thể vẫn tồn tại |
| **Component** | Maven GAV `com.acme:billing:1.4.2` hoặc npm `@acme/lib@1.4.2` | Component/version bị loại cùng các asset liên quan theo format và thao tác |
| **Folder** (Browse/API) | Cả nhánh Maven group/artifact/version hoặc cây npm package | Có thể bao gồm nhiều component/asset; **nguy cơ xóa diện rộng** |
| **Repository** | `maven-central`, `maven-releases` | Xóa toàn bộ container repository và có thể dữ liệu/cấu hình; **không phải dọn cache** |

Dùng **Delete Asset** chỉ khi cần tác động file cụ thể; dùng **Delete Component** khi muốn loại cả package/version. Nhưng với format đặc thù như Docker, liên hệ tag/manifest/layers có thể phức tạp; trước khi xóa phải kiểm tra referential use và downstream.

### 6.2. Proxy: xóa cache rồi request lại có thể tải lại

Giả sử proxy `maven-central` đã lưu:

```text
org/example/lib/1.2.3/lib-1.2.3.jar
```

Nếu admin xóa asset/component đã cache, nhưng **upstream vẫn cung cấp** `lib:1.2.3`, client GET tương ứng có thể khiến Nexus **tải lại** package từ upstream. Xóa cache không phải phương thức **cấm sử dụng** một dependency nguy hiểm nếu upstream vẫn mở nó.

Nếu artifact đã biến mất khỏi upstream, request mới có thể trả 404 và ghi negative cache. Nếu bản mới ở upstream có cùng tọa độ nhưng khác bytes, việc refetch có thể phá reproducibility của các build vốn kỳ vọng release bất biến. Vì vậy việc “xóa cache để ép tải binary mới” cần được xem xét là **thay đổi nguồn cung artifact**, không chỉ thao tác kỹ thuật.

### 6.3. Hosted: xóa có thể làm mất nguồn gốc artifact

Với `maven-releases` hosted nội bộ, không có remote upstream mà Nexus sẽ tự hỏi lại. Xóa `com.acme.billing:billing-client:1.4.2` có thể khiến môi trường production/rollback không còn tải được version đó.

Trước khi xóa hosted:

1. Kiểm kê client đang dùng version; tìm build, release notes, SBOM, môi trường staging/prod và nhu cầu rollback.
2. Đánh giá retention, backup và khả năng restore theo version/edition.
3. Có change request, owner, approver và rollback plan.
4. Ghi **component ID, asset IDs, checksum và URL** trước khi thao tác.
5. Sau xóa, thử xác minh trạng thái trên **direct hosted** lẫn **group**; khi group có member khác cùng tọa độ, client có thể nhận **bản khác** thay vì 404.
6. Theo dõi downstream; không tự động republish cùng version chỉ để “làm hoạt động lại”.

**Đặc biệt:** trên Nexus Repository **3.99.0+ có license và hỗ trợ Trash**, manual delete đối với hosted có thể đưa component/asset/repository vào **Trash**, cho phép restore trong thời gian retention cấu hình. Tuy nhiên **cleanup policies không đưa dữ liệu vào Trash**, và repo/edition cũ có thể không có khả năng này. Đừng coi “có soft-deleted blob” đồng nghĩa chắc chắn có nút Restore. Xem [Recover Deleted Entities From Trash](https://help.sonatype.com/en/trash.html).

### 6.4. Kiểm tra bằng API trước khi xóa

Nexus REST API có các endpoint đọc để định danh:

```http
GET /service/rest/v1/assets?repository=maven-central
GET /service/rest/v1/components?repository=maven-central
GET /service/rest/v1/assets/{id}
GET /service/rest/v1/components/{id}
```

Danh sách có thể **phân trang** qua continuation token, trả về các object ID; không lẫn ID trong URL download với ID của Asset/Component API.

Ví dụ chỉ **đọc** danh sách asset:

```bash
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  "$NEXUS_URL/service/rest/v1/assets?repository=maven-central" |
jq '{items: [.items[] | {id, path, repository, downloadUrl}], continuationToken}'
```

Khi nhiều kết quả, xử lý pagination; không lấy “item đầu tiên” làm mục tiêu xóa. Đối chiếu `repository`, `path`, `format`, component tọa độ và business owner. Trước khi thao tác, xuất biên bản ID/path/checksum sang hệ thống thay đổi đã được phê duyệt.

Các endpoint **xóa** tương ứng là:

```http
DELETE /service/rest/v1/assets/{id}
DELETE /service/rest/v1/components/{id}
```

**Không chạy các DELETE trong bài thực hành chung trên production.** Nếu cần minh họa API write trong lab, dùng account có quyền xóa tối thiểu, chọn **đúng asset ID sau khi xác minh qua GET**, xác nhận môi trường/backup, rồi thực thi theo change ticket. Một lệnh DELETE thành công có thể không hoàn tác được; đừng coi đây là “refresh cache”.

### 6.5. Đừng xóa folder để làm mới một npm metadata asset

Trong trường hợp npm packument cũ do upstream xóa tarball nhưng ETag không đổi, Sonatype hướng dẫn **Delete Asset** của **metadata package cụ thể** và nhấn mạnh **không chọn Delete Folder**. Vì folder có thể chứa nhiều version/tarball/component, xóa nhầm phạm vi rất rộng.

Chỉ dùng cách này sau khi đã xác minh upstream còn nguồn metadata hợp lệ, quyền security cho phép và phương pháp invalidate không hiệu quả. Ghi lại tên package, URL, asset ID, header `ETag`/`Last-Modified`, response trước/sau và khả năng làm mới client `npm cache`. Không xóa cả npm proxy hoặc reset blob store để xử lý một metadata document.

## 7. Cleanup Policy khác thao tác thủ công như thế nào?

**Cleanup Policy** được dùng để tự động chọn component cũ/không còn dùng, sau đó task sẽ xóa theo lịch. Đây là **quản trị vòng đời dữ liệu**, không phải giải quyết một 404 stale.

Các tiêu chí tùy format/edition có thể là:

| Tiêu chí | Ý nghĩa | Rủi ro nếu dùng sai |
|---|---|---|
| **Component Age (Days)** | Tuổi theo ngày tải vào proxy hoặc ngày upload/update hosted | Xóa bản ít được publish nhưng production còn dùng |
| **Component Usage (Days)** | Bao lâu từ lần download gần nhất; nếu chưa tải thì tính theo ngày publish/update | Xóa artifact cho rollback ít dùng nhưng cực kỳ quan trọng |
| **Release Type** | Chỉ chọn releases/prereleases theo format | Nhận diện snapshot/prerelease sai với quy tắc version tổ chức |
| **Retain Select Versions** | Giữ số phiên bản mới nhất theo nhóm/tọa độ (khi tính năng hỗ trợ) | Có thể xóa version cần tái lập/rollback; cần kiểm tra cảnh báo version |
| **Asset Name Matcher** | Chọn asset/component theo pattern trong format được hỗ trợ | Pattern rộng có thể xóa nhiều thành phần ngoài dự kiến |

Theo tài liệu Sonatype hiện hành, phần cấu hình **Cleanup Policies** được mô tả cho các edition có license (Pro/Pro+/Enterprise, Cloud); cần kiểm tra entitlement của instance. Có những tác vụ dọn khác tồn tại theo phiên bản/edition. **Đừng giả định một thao tác có sẵn vì nhìn thấy ảnh chụp của bản Pro**.

Quy trình nên dùng:

1. Xác định **phạm vi**: proxy upstream cache, hosted snapshot, hosted release; không gộp tất cả.
2. Có retention policy thành văn bản, được đội sản phẩm/QA/security phê duyệt.
3. Tạo rule đủ cụ thể; thử **Preview Cleanup Policy Results** trước khi chạy.
4. Lưu danh sách dự kiến bị xóa; so với deploy manifest, SBOM, release/rollback inventory.
5. Chạy cleanup theo lịch và theo dõi tác động đến request/missing dependencies.
6. Chỉ **compact** khi đã đủ thời gian giữ soft-deleted blob và có phương án backup/restore phù hợp.
7. Đánh giá lại sau thay đổi lớn về phiên bản, edition, topology hoặc số lượng components.

**Preview là ảnh chụp tại thời điểm tạo báo cáo**, không phải lời hứa chính xác tuyệt đối khi task chạy: usage/age có thể đổi giữa lúc preview và lúc thực thi. Trên một số bản/format, hỗ trợ **Retain Select Versions** có cảnh báo bug; cần kiểm tra advisory và version trước khi bật/compact.

Nguồn: [Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html) và [Tasks](https://help.sonatype.com/en/tasks.html).

## 8. Soft delete, hard delete và Compact Blob Store

Chuỗi điển hình trên Nexus self-hosted:

```mermaid
flowchart LR
  A["Component đang phục vụ\nGET 200"] --> B["Delete / Cleanup\nkhông còn phục vụ"]
  B --> C["Blob đánh dấu soft-deleted\nvẫn có thể chiếm disk"]
  C --> D["Compact Blob Store\nsau retention nếu áp dụng"]
  D --> E["Blob bị hard-delete\nthu hồi dung lượng"]
```

**Phân biệt ba trạng thái:**

- **Active:** database và blob cho phép GET, Browse/REST thấy component.
- **Deleted/soft-deleted:** component không còn trong các truy vấn hoạt động thông thường; bytes có thể vẫn ở blob store, và việc phục hồi phụ thuộc tính năng/version/backup.
- **Compacted/hard-deleted:** blob bị loại vật lý theo cơ chế lưu trữ; khả năng phục hồi thường chỉ còn qua backup hoặc versioning của object storage (nếu được cấu hình).

Trên self-hosted, task **Admin – Compact blob store** có thể giúp thu hồi dung lượng sau khi cleanup; từ Nexus **3.80.0**, option **Blobs Older Than** cho phép giữ blob đã xóa thêm số ngày trước khi compact. Với **Cloud**, Sonatype quản lý lịch compact, có độ trễ xóa thực tế và chính sách object storage. Với **S3/Azure**, cơ chế lifecycle/garbage collection khác filesystem; không suy ra task xong thì disk/object đã giảm ngay.

### 8.1. Vì sao disk có thể chưa giảm dù xóa rất nhiều?

Ví dụ proxy cache chứa 250 GiB; cleanup chọn 100 GiB component cũ. Sau cleanup:

- Danh sách component và số lượng item có thể giảm.
- Blob store vẫn có nhiều file được soft-delete.
- Dung lượng vật lý chưa giảm tương ứng cho đến khi compact/lifecycle hoàn tất.
- Một phần dung lượng có thể là index, metadata, temporary uploads hoặc blobs không thuộc rule.
- Dữ liệu shared/referenced (đặc biệt Docker layers) không được xóa tùy ý nếu vẫn còn được sử dụng.

Không kết luận “cleanup không chạy” chỉ vì dung lượng filesystem chưa giảm ngay; xem task status, log, metrics blob store và lịch compact.

### 8.2. Tránh compact trước khi đủ điều kiện

Không chạy compact bừa trên blob store đang có vấn đề khôi phục, backup chưa kiểm tra hoặc mới phát hiện cleanup policy xóa nhầm. Với một số object storage, hard-delete là thao tác không thể hoàn tác bằng Nexus. Cần dừng task có rủi ro, giữ bằng chứng, làm rõ khả năng restore theo phiên bản/edition trước khi tiến hành.

## 9. Cache Nexus không phải cache trên Maven, npm hay Docker client

**Invalidate server xong nhưng một máy vẫn tải bản cũ** không chứng minh thao tác thất bại; client có thể đang dùng cache riêng.

| Client | Cache cục bộ | Chẩn đoán an toàn |
|---|---|---|
| **Maven/Gradle** | `~/.m2/repository` hoặc Gradle caches; metadata, file `.lastUpdated` | Thử `mvn -U` với version/SNAPSHOT, local repo test mới; kiểm tra settings mirror |
| **npm** | npm cache `~/.npm`, lockfile có resolved tarball URL | So `npm config get registry`, `package-lock.json`; trong trường hợp thực sự stale, dùng npm cache verify hoặc làm sạch theo hướng dẫn |
| **Docker** | Image/layers đã pull trên daemon/build node | Phân biệt image tag và digest; kiểm tra registry từ client mới/khác, pull lại đúng ref, không xóa toàn bộ images vô cớ |
| **CI runner cache** | Cache tarball/volume của platform, có thể chứa Maven/npm/.docker data | Thử runner clean/isolated; kiểm tra cache key, không cache secrets |

Ví dụ Maven:

```bash
# Chỉ làm mới chính sách cập nhật client; KHÔNG xóa dữ liệu Nexus.
mvn -B -ntp -s ci-settings.xml -U dependency:tree

# Test bằng local repo mới/isolated; chạy trong môi trường dev/lab.
LAB_M2="$(mktemp -d)"
mvn -B -ntp -s ci-settings.xml \
  -Dmaven.repo.local="$LAB_M2" \
  dependency:tree
```

`-U` không buộc Nexus proxy bỏ qua Maximum Metadata/Component Age và Negative Cache; nó chỉ tác động hành vi Maven. `mvn -o` thì không gọi Nexus dù proxy server có cache nóng. `mvn clean` chỉ dọn output project, không xóa toàn bộ `.m2`.

Ví dụ npm:

```bash
npm config get registry
npm cache verify
# Chỉ khi có bằng chứng local npm cache sai và theo runbook:
# npm cache clean --force
```

**Không đặt `npm cache clean --force` là bước mặc định** vì sẽ làm mất cache local và tăng tải mạng. Nếu lockfile `resolved` trỏ thẳng npmjs.org, thay đổi Nexus server cache không thể sửa vấn đề URL phía client.

Với Docker, tag mutable có thể trỏ tới digest khác; muốn bảo đảm CD chạy đúng image đã duyệt thì dùng **digest** trong deployment manifest, không dựa hoàn toàn vào hoạt động invalidate trên registry proxy.

## 10. Các kịch bản thực tế và lựa chọn đúng

### Tình huống A — upstream vừa có version mới, Nexus vẫn trả 404

**Bối cảnh:** Maven Central hoặc Nexus upstream vừa publish `com.vendor:lib:2.4.0`, nhưng `maven-public` trả 404.

1. Xác minh GAV/path và bản thực sự đã có trên upstream.
2. Kiểm tra group có proxy đúng và tài khoản read đủ quyền.
3. Thử GET trực tiếp proxy với account hợp lệ.
4. Kiểm tra **Not Found Cache TTL**, trạng thái proxy/upstream, proxy remote URL và metadata cache.
5. Nếu chứng cứ là negative cache: **Invalidate Cache trên đúng proxy**, hoặc chờ TTL nếu không khẩn cấp.
6. Request lại rồi kiểm chứng file POM/JAR và checksum.

**Không cần xóa asset** vì nguyên nhân ban đầu là đã cache kết quả “không có”, không phải binary cũ.

### Tình huống B — Maven SNAPSHOT mới có nhưng build lấy bản cũ

1. Xác nhận CI đã publish SNAPSHOT mới vào đúng hosted hoặc upstream.
2. Với Maven client, kiểm tra `updatePolicy`, `.lastUpdated` và thử `-U`/local repo mới.
3. Với Nexus group, kiểm tra member order và metadata trả từ group.
4. Nếu qua proxy, xem Maximum Metadata Age và trạng thái upstream.
5. Chỉ invalidate proxy/group khi chỉ ra server metadata stale; không xóa JAR release.
6. Lưu timestamped SNAPSHOT thực đã resolve trong build log.

**Không dùng delete** để “chữa” một client local `.m2` cũ.

### Tình huống C — npm registry xóa gói độc hại nhưng packument vẫn liệt kê version

1. Xác nhận thông báo bảo mật của upstream, package/version/digest nguy hiểm.
2. **Ngăn consumer tiếp tục dùng** bằng policy/quarantine/firewall/ACL/denylists phù hợp; không chỉ xóa local/proxy nếu upstream vẫn có thể phục vụ lại.
3. Kiểm tra package tarball có thực sự bị upstream xóa hay chưa; phân biệt stale metadata với bytes.
4. Invalidate đúng npm proxy, quan sát ETag/Last-Modified và kết quả; nếu vẫn stale như trường hợp Sonatype mô tả, xóa **metadata asset cụ thể** theo hướng dẫn và được phê duyệt.
5. **Không Delete Folder**. Sau đó làm mới cache npm client có kiểm soát và thử `npm view`/`npm install` trên runner test.
6. Rà soát SBOM, lockfile và image/container đã build từ gói nguy hiểm; chỉ sửa cache server không khiến production binary tự an toàn.

**Không giả định metadata liệt kê version nghĩa tarball còn download được**. Metadata và binary ở các trạng thái khác nhau; đọc package metadata không thay thế test tải bytes.

### Tình huống D — cần thu hồi 200 GiB trên proxy cache

- Không dùng Invalidate Cache: nó **không giải phóng disk** và còn có thể tăng lượt tải.
- Kiểm kê proxy cache, blob store, tốc độ dùng lại và thời gian cần giữ dependency khi upstream outage.
- Xây **Cleanup Policy** phù hợp entitlement/version, preview và ghi danh sách component dự kiến xóa.
- Chạy cleanup theo lịch; đợi hoặc quản trị **Compact Blob Store** theo backend/retention.
- Theo dõi disk đã thu hồi, ảnh hưởng cache hit/miss, outbound traffic và chi phí upstream.
- Không áp dụng quy tắc proxy cache lên **hosted release** đang phục vụ production/rollback.

### Tình huống E — UI Search không thấy component nhưng GET URL vẫn 200

Không nhất thiết là cache stale. Nếu component có trong **Browse/GET**, vấn đề có thể ở **search index**. Dùng **Rebuild Index** hoặc task **Repair – Rebuild repository search** theo hướng dẫn, thay vì xóa artifact rồi tải lại.

Với Maven, việc rebuild search index khác hoàn toàn với sửa `maven-metadata.xml`; không trộn hai loại metadata/index. Trên hệ thống lớn, index rebuild có thể tốn CPU và I/O.

### Tình huống F — hosted release bị xóa nhầm

1. **Dừng mọi cleanup/compact** có thể làm mất khả năng phục hồi, đánh giá mức độ ảnh hưởng.
2. Kiểm tra bản Nexus/version/edition có **Trash** với retention còn hiệu lực không; nếu có, theo quy trình restore của Sonatype.
3. Nếu không có Trash hoặc hết thời hạn, phục hồi từ backup nhất quán database/blob store, không copy file lẻ vào blob store.
4. Xác minh POM/JAR/npm tarball/OCI digest và group membership/ACL sau khôi phục.
5. Ghi incident report, thay đổi role, giới hạn delete và kiểm tra lại retention.

**Đừng kết luận có thể restore chỉ vì file còn nằm trong blob store soft-deleted.** Cơ chế khôi phục và metadata phụ thuộc version.

## 11. Quy trình khoanh vùng: chọn invalidate hay delete?

```mermaid
flowchart TD
  A["Package thiếu / cũ / không đúng nội dung"] --> B{"Artifact có ở upstream/hosted?"}
  B -->|Không| C["Kiểm tra publish, GAV, namespace,\nremote status và quyền"]
  B -->|Có| D{"Lỗi chỉ một client?"}
  D -->|Có| E["Kiểm tra local Maven/npm/Docker cache,\nsettings, lockfile, updatePolicy"]
  D -->|Không| F{"Nexus trả 404 hoặc stale metadata?"}
  F -->|Có| G["Kiểm tra proxy/group, TTL,\nNegative Cache, remote headers"]
  G --> H{"TTL/negative stale phù hợp?"}
  H -->|Có| I["Invalidate đúng proxy\nrồi GET lại"]
  H -->|Không| J["Kiểm tra special-case metadata,\nNexus version và logs"]
  F -->|Không| K{"Binary sai/hỏng, phải loại bỏ?"}
  K -->|Có| L["Phê duyệt, backup, xác định asset/component\nrồi mới Delete có chọn lọc"]
  K -->|Không| M["Kiểm tra search index,\nrole, group member, checksum"]
  I --> N["Kiểm tra kết quả,\nclient readback & audit"]
  J --> N
  L --> N
  E --> N
```

Điều chỉnh mục tiêu trước khi hành động:

- **Muốn phiên bản mới xuất hiện:** ưu tiên kiểm tra upstream, client, metadata/negative cache, **invalidate**.
- **Muốn loại bỏ một package bị cấm:** dùng security policy/quarantine/ACL và **delete được phê duyệt**; xem cả local cache và CI/CD image.
- **Muốn lấy lại disk:** **cleanup + compact** theo retention và backend.
- **Muốn sửa UI Search:** **rebuild index**, không xóa binary.
- **Muốn rollback dữ liệu xóa nhầm:** kiểm tra **Trash (nếu có)** hoặc backup/restore, không dùng invalidate.

## 12. Runbook thực thi có kiểm soát

### 12.1. Trước thao tác

Ghi lại:

```text
Nexus base URL / environment: ________________________________
Nexus version / edition / Cloud-self-hosted: ___________________
Repository name / format / type: _______________________________
Proxy remote URL / group member order: _________________________
Package GAV / npm name+version / OCI ref+digest: _______________
Asset path / component ID / asset ID (nếu cần delete): __________
Hiện tượng + HTTP response trước: _____________________________
Client tool/version, lockfile, local cache: ____________________
Cache Component Age / Metadata Age / Negative Cache TTL: _______
Upstream response + ETag/Last-Modified: ________________________
Đường đọc trực tiếp proxy/hosted + group: _____________________
Bằng chứng checksum/source/digest: ____________________________
Mục tiêu: refresh / ban / free disk / repair index: ____________
Quyền thao tác và người phê duyệt: _____________________________
Backup/rollback/retention đối với delete: ____________________
Khung giờ, tác động request và kế hoạch theo dõi: ______________
```

### 12.2. Kiểm tra chỉ đọc trước khi can thiệp

Ví dụ một Maven POM đã biết có trên upstream:

```bash
# Chạy GET với tài khoản read-only trong lab.
# NEXUS_URL và NEXUS_READ_NETRC đã được cấp an toàn.
POM_PATH='org/example/lib/1.2.3/lib-1.2.3.pom'

for repo in maven-public maven-central; do
  curl --silent --show-error \
    --netrc-file "$NEXUS_READ_NETRC" \
    -o /dev/null \
    -w "$repo HTTP=%{http_code} bytes=%{size_download} time=%{time_total}s\n" \
    "$NEXUS_URL/repository/$repo/$POM_PATH"
done
```

Nếu đang so dữ liệu thực, tải vào **thư mục test** rồi tính SHA-256, không chỉ nhìn HTTP status:

```bash
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_READ_NETRC" \
  -o /tmp/nexus-lab-lib.pom \
  "$NEXUS_URL/repository/maven-public/$POM_PATH"

sha256sum /tmp/nexus-lab-lib.pom
```

`curl GET` qua proxy **có thể gây cache miss** và tải artifact từ upstream về blob store. Đây là kiểm thử đường đọc có tác động lên cache; nếu cần ảnh chụp “trước request”, hãy lưu logs/metadata trước khi gọi.

### 12.3. Thao tác theo mục tiêu

| Mục tiêu | Hành động ưu tiên | Bước xác minh |
|---|---|---|
| 404 stale, upstream đã publish | Invalidate đúng proxy khi cần | GET lại và so artifact/metadata |
| Maven client cũ, Nexus GET đúng | `-U`, local repo test/cách ly | Maven resolve đúng version/checksum |
| npm packument stale do ETag chưa đổi | Chẩn đoán theo support guidance, có thể Delete **metadata asset** cụ thể | Header/metadata sau refetch, npm test |
| Malware trong proxy | Block/quarantine/ACL + xóa theo security runbook | Không thể pull artifact nguy hiểm, kiểm tra CI cache |
| Dung lượng proxy vượt ngưỡng | Preview Cleanup Policy, cleanup, compact theo kế hoạch | Disk giảm và proxy refetch được khi cần |
| Hosted release bị xóa nhầm | Khôi phục theo Trash/backup và incident response | Consumer tải đúng checksum, namespace/role còn đúng |
| Search không thấy, GET đúng | Rebuild search index | UI Search thấy component, bytes không đổi |

### 12.4. Sau thao tác

- So HTTP status, body/metadata, checksum và timestamp trước/sau.
- Kiểm tra ít nhất **một client thực** (Maven/npm/Docker) qua **group URL chính thức**, dùng tài khoản read-only.
- Quan sát Nexus outbound requests, proxy remote auto-block, latency, 5xx, rate-limit và blob usage.
- Đảm bảo không ảnh hưởng **hosted release** khác, group member order hoặc quyền chung.
- Cập nhật ticket/runbook: người thực hiện, scope, phê duyệt, lệnh/tác vụ, kết quả và kế hoạch theo dõi.
- Nếu khắc phục bằng cách xóa, xem lại policy ngăn lỗi tái diễn; xóa mà upstream vẫn có package sẽ không cấm tải lại.

## 13. Bài thực hành tự kiểm chứng

### Lab A — Invalidate không xóa JAR

**Thiết lập:** một Nexus lab có Maven proxy tới upstream lab, artifact `com.acme.demo:cache-test:1.0.0` đã được tải vào proxy.

1. Truy vấn GET POM/JAR và ghi size, SHA-256.
2. Xác nhận proxy cache có artifact trong Browse.
3. Thực hiện **Invalidate Cache** tại proxy lab.
4. Kiểm tra artifact **không tự mất khỏi Browse**.
5. Gọi GET lại, so SHA-256, quan sát log request đến upstream/HTTP conditional request.
6. Ghi số lần outbound requests; nhận xét vì sao data không biến mất dù TTL đã reset.

**Kết luận cần đạt:** invalidate tác động **freshness**, không phải xóa content.

### Lab B — Negative cache và version vừa xuất hiện

1. Tạo một phiên bản thử chưa tồn tại trên upstream lab.
2. GET qua proxy tạo 404 và negative cache.
3. Publish version vào upstream lab, không đổi tọa độ GAV.
4. GET lại proxy trong khoảng TTL; ghi response và status.
5. Invalidate proxy (hoặc đợi TTL), GET lần nữa.
6. So kết quả với một Maven local repo mới, tránh nhầm lỗi client.

**Kết luận:** có thể cần refresh proxy metadata/not-found, nhưng không cần delete component.

### Lab C — Delete asset khác invalidate

**Chỉ thực hiện trên repository giả lập, không chứa artifact production:**

1. Đưa một gói nhỏ lên **upstream lab**, rồi tải vào Nexus **proxy lab**.
2. Ghi component ID, asset ID, checksum, URL, group membership.
3. Invalidate cache, kiểm tra asset còn ở Browse.
4. Với phê duyệt trong lab, dùng UI **Delete Asset** đúng file đã chọn; kiểm tra khác biệt với bước 3.
5. Gọi lại GET proxy: nếu upstream còn artifact, Nexus có thể refetch.
6. Thử tình huống upstream đã xóa gói (dữ liệu giả), xem response/negative cache. Không thử xóa group/repository thật.

**Kết luận:** delete là biến đổi nội dung lưu trữ/availability; refetch có thể phục hồi cache nhưng không bảo đảm.

### Lab D — Cleanup/compact không đồng nghĩa cache refresh

1. Tạo một proxy/hosted lab với nhiều phiên bản test có ngày/thời gian hợp lệ cho rule.
2. Tạo Cleanup Policy có phạm vi rất hẹp, dùng Preview.
3. Ghi version nào sẽ xóa; xác minh không có production/rollback.
4. Chạy task được phép và quan sát component bị ẩn/xóa ở mức logic.
5. Đọc blob store usage trước/sau và sau compact (theo phiên bản, backend, retention).
6. Ghi lại thời gian, tải I/O, dung lượng thu hồi thực tế. Không đụng blob store bằng file delete thủ công.

**Kết luận:** cleanup/compact phục vụ retention và capacity, không giải quyết trực tiếp metadata stale.

## 14. Câu hỏi ôn tập

1. Invalidate Cache tác động lên những cache age và kết quả “không thấy” nào? Nó có xóa JAR trong blob store không?
2. Vì sao invalidate **group** có thể gây ảnh hưởng rộng hơn invalidate **một proxy**?
3. Maximum Component Age và Maximum Metadata Age khác nhau ở đâu? `0` và `-1` có ý nghĩa gì?
4. Negative Cache có ích gì, và tại sao 404 có thể còn tồn tại sau khi upstream publish package?
5. Khi một developer duy nhất thấy Maven SNAPSHOT cũ nhưng GET Nexus group đã mới, xử lý ở client hay Nexus?
6. Xóa một asset Maven POM khác xóa cả Maven component GAV thế nào?
7. Nếu xóa một artifact cache trên proxy nhưng upstream vẫn còn, điều gì có thể xảy ra khi client GET tiếp?
8. Vì sao xóa hosted release nguy hiểm hơn xóa bản proxy cache cùng tọa độ?
9. Trong trường hợp upstream npm xóa tarball nhưng metadata ETag không đổi, tại sao Invalidate Cache có thể không đủ?
10. Vì sao Sonatype khuyến cáo **Delete Asset**, không **Delete Folder**, trong tình huống stale npm packument cụ thể?
11. Cleanup Policy và Compact Blob Store khác nhau về thời điểm và tác động storage thế nào?
12. Một component không còn trong UI nhưng disk vẫn chưa giảm: có phải xóa thất bại không?
13. Khi nào sử dụng Rebuild Search Index thay vì invalidate hoặc delete?
14. Vì sao xóa một malware asset khỏi proxy **không** tự bảo đảm người dùng ngừng tải nó?
15. So sánh `-U`, `npm cache verify` và `Invalidate Cache` theo tầng mà chúng tác động.
16. Với Docker, tại sao xóa một tag hoặc manifest phải xét layers và digest có thể đang được consumer khác sử dụng?
17. Tính năng Trash mới có thể hỗ trợ restore trong điều kiện nào? Vì sao không nên coi mọi soft-deleted blob đều có thể restore?
18. Lập checklist bằng chứng trước/sau khi operator định xóa một component release production.

## 15. Tài liệu tham khảo chính thức

Các nguồn Sonatype dưới đây mô tả rõ phạm vi thao tác; luôn kiểm tra phiên bản/edition và cảnh báo mới trước khi thay đổi production:

1. [Repository Actions](https://help.sonatype.com/en/repository-actions.html) — **Invalidate Cache** hết hạn metadata/component ages, xóa negative cache và không xóa binaries; group ảnh hưởng members.
2. [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — Maximum Component Age, Maximum Metadata Age, Negative Cache TTL và member order.
3. [Repository Types](https://help.sonatype.com/en/repository-types.html) — hosted, proxy, group; đường đi artifact và cache upstream.
4. [Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html) — `POST /v1/repositories/{repositoryName}/invalidate-cache`, GET/DELETE asset/component, nguy cơ DELETE repository.
5. [Viewing Component Information](https://help.sonatype.com/en/viewing-component-information.html) — xác định component/asset và metadata trước khi thao tác.
6. [Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html) — retention criteria, preview, cleanup/compact và cảnh báo Docker.
7. [Tasks](https://help.sonatype.com/en/tasks.html) — cleanup, compact, repair search index, những tác vụ không dùng cho hoạt động thường ngày.
8. [Storage Guide](https://help.sonatype.com/en/storage-guide.html) — blob store, soft delete, hard delete và disk usage.
9. [Recover Deleted Entities From Trash](https://help.sonatype.com/en/trash.html) — điều kiện version/edition cho khả năng restore manual delete của hosted.
10. [Sonatype Support — Handling Stale npm Metadata After Registry Package Deletions](https://support.sonatype.com/hc/en-us/articles/44588764417171-Handling-Stale-npm-Metadata-in-Nexus-Repository-After-Registry-Package-Deletions) — trường hợp invalidate không đủ và cách xóa metadata asset có chọn lọc.
11. [Sonatype Support — How Should I Configure Proxy Repository Cache Setting?](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting) — lựa chọn cache age cho workload.
12. [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html) và [Maven Settings Reference](https://maven.apache.org/settings.html) — Maven local repository và remote repository riêng biệt.

> **Tiêu chí hoàn thành:** với một package thiếu/cũ/sai, xác định được vấn đề nằm ở client, hosted, group, proxy metadata/negative cache, upstream hay storage; chọn đúng **refresh**, **delete có phạm vi**, **cleanup/compact**, **rebuild index** hoặc **restore**, ghi bằng chứng đầy đủ và không gây mất release hoặc làm lộ dependency nguy hiểm.
