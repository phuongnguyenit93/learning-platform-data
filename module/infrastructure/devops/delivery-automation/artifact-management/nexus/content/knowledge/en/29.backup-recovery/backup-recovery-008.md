# Kiểm chứng đăng nhập, tải artifact và xuất bản sau phục hồi

> **Chương:** Sao lưu và phục hồi  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành; gồm hosted/proxy/group repository, Maven, npm, Docker registry, retention, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:
1. Lập bộ kiểm chứng sau restore theo từng lớp: database, blob store, cấu hình, identity và endpoint consumer.
2. Xác nhận tài khoản quản trị, tài khoản LDAP/SSO và service account vẫn đăng nhập, có đúng quyền.
3. Kiểm tra repository online, tải artifact từ hosted/group/proxy và xuất bản canary vào hosted.
4. So sánh checksum trước/sau phục hồi để xác nhận nội dung không bị thay đổi.
5. Phân biệt lỗi metadata/database với lỗi blob store, TLS, authentication, authorization và routing.
6. Hiểu khác biệt kiểm chứng giữa triển khai H2 và PostgreSQL, cùng tác động của node ID.
7. Xây dựng acceptance matrix, lưu evidence và chỉ mở lại lưu lượng production sau khi các gate quan trọng đạt.

## 1. Mục tiêu của kiểm chứng sau phục hồi

Khởi động được giao diện Nexus chỉ chứng minh ứng dụng đã lên. Nó chưa chứng minh consumer có thể lấy đúng artifact, publisher có thể ghi nội dung mới, hoặc dữ liệu database và blob store đang nhất quán.

Kiểm chứng sau restore cần trả lời năm câu hỏi:

1. **Control plane:** Nexus khởi động, database và cấu hình cần thiết được nạp đúng không?
2. **Identity:** admin, external realm user và service account có thể xác thực không?
3. **Authorization:** mỗi identity chỉ đọc/ghi đúng repository và action được giao không?
4. **Content integrity:** component, asset và bytes có tồn tại, tải được và khớp checksum không?
5. **Operational path:** client thật truy cập qua DNS, TLS, reverse proxy, group/proxy và publish endpoint có hoạt động không?

~~~mermaid
flowchart TD
    A["Restore complete trong recovery environment"] --> B["Startup + DB/blob consistency"]
    B --> C{"Repositories Online?"}
    C -->|Không| X["Hold traffic; investigate storage/database"]
    C -->|Có| D["Admin + LDAP/SSO + service-account login"]
    D --> E["Authorization positive/negative tests"]
    E --> F["Download hosted/group/proxy artifacts"]
    F --> G["Checksum and metadata comparison"]
    G --> H["Publish unique canary to hosted"]
    H --> I["Readback through consumer endpoint"]
    I --> J{"All acceptance gates pass?"}
    J -->|Không| X
    J -->|Có| K["Owner approval and controlled traffic restoration"]
~~~

Thực hiện các bước có ghi dữ liệu trên môi trường phục hồi cô lập hoặc theo change window đã phê duyệt. Không dùng package/version production đang tồn tại làm canary và không ghi đè artifact thật.

## 2. Trước khi kiểm thử: xác nhận recovery point

Phải biết chính xác đã phục hồi từ backup nào trước khi kết luận kết quả.

Thu thập:
- Nexus version, edition và build number trước/sau phục hồi.
- Kiểu database: PostgreSQL hay H2; external database/provider nếu có.
- Blob store names, loại storage (file/object storage) và vị trí mount.
- Thời điểm snapshot/backup database và blob store.
- Data directory, application directory và configuration được phục hồi.
- Node ID từ `$data-dir/keystores/node/`.
- RPO/RTO mục tiêu, recovery point được chọn và khoảng dữ liệu có thể mất.
- Danh sách repository, format, owner và trạng thái mong đợi.
- Digest/sample manifest được ghi trước sự cố nếu có.

Sonatype yêu cầu database và repository data/blob store được backup tại thời điểm gần nhau để giảm sai lệch. Database chứa tham chiếu tới blob; nếu hai nguồn không đồng bộ, component có thể có metadata nhưng không có nội dung, hoặc blob còn tồn tại nhưng thiếu bản ghi database.

### 2.1. Xác nhận node ID

Mỗi Nexus instance có một node ID riêng. Sonatype hướng dẫn bảo toàn các file node ID trong:

~~~text
$data-dir/keystores/node/
~~~

Node ID cần được giữ đúng vị trí trước khi khởi động sau restore/migration để các chức năng như blob storage metrics và Nexus Firewall reports tiếp tục hoạt động theo hướng dẫn sản phẩm.

Kiểm tra:
1. Thư mục node ID được phục hồi từ đúng backup.
2. File tồn tại và quyền đọc phù hợp với user chạy Nexus.
3. Không tự tạo/xóa/thay node ID để xử lý một lỗi repository chưa xác định.
4. Nếu restore sang host/node khác, làm theo runbook Sonatype cho topology và node identity.

Node ID đúng không thay thế kiểm tra DB/blob consistency; đây là một phần trong bộ kiểm chứng.

## 3. Database và blob store phải cùng recovery point

Quy trình backup/restore tùy database:

| Thành phần | PostgreSQL-backed deployment | H2-backed deployment |
| --- | --- | --- |
| Database | Dùng PostgreSQL-native backup/PITR hoặc cơ chế hạ tầng được hỗ trợ | Backup database theo quy trình H2 được Sonatype hướng dẫn |
| Blob store | Backup file/object storage tương ứng với recovery point database | Backup blob stores tương ứng cùng thời điểm database backup |
| Application/data config | Phục hồi cấu hình, data directory và secrets cần thiết | Phục hồi cấu hình, data directory và dữ liệu theo hướng dẫn |
| Node ID | Bảo toàn đúng vị trí | Bảo toàn đúng vị trí |
| Consistency | DB và blob store cần gần cùng mốc thời gian | Không ghép DB files từ các thời điểm khác nhau; restore blob store tương ứng |

### 3.1. PostgreSQL

Với PostgreSQL-backed deployment, sử dụng quy trình backup/restore PostgreSQL-native hoặc backup capability do infrastructure provider hỗ trợ. Xác minh database đã được phục hồi tới đúng recovery point và Nexus kết nối được bằng cấu hình/secret tương ứng.

Không dùng một bản database dump cũ ghép với blob store mới hơn hoặc ngược lại mà không có kế hoạch reconcile được Sonatype hỗ trợ. Nếu có PITR, ghi timestamp target, WAL/archive status và kết quả kiểm tra database sau restore.

### 3.2. H2

Với H2, Sonatype có hướng dẫn offline backup khi Nexus đã dừng: dừng service, sao lưu toàn bộ `$data-dir/db`, cấu hình và blob store tương ứng, lưu cùng một bộ backup.

Task `Admin - Backup H2 Database` có thể tạo bản export; trong lúc task chạy, quyền ghi database tạm thời bị đình chỉ. Lập lịch phù hợp để giảm tác động consumer.

Khi restore H2:
- Dừng Nexus trước khi thay database files theo quy trình tương ứng.
- Dùng toàn bộ database files từ cùng một thời điểm; không ghép từng file rời rạc.
- Khôi phục blob store đúng thời điểm backup.
- Đặt lại node ID files vào `$data-dir/keystores/node/` trước khi start.
- Khởi động và xác minh startup/log cùng consistency.

### 3.3. Nếu database và blob store lệch nhau

Nexus lưu artifact qua nhiều lớp: binary trong storage, metadata file cạnh binary và bản ghi trong database. Restore không đồng bộ có thể tạo chênh lệch giữa các lớp.

Từ Nexus Repository 3.84.0, các task data repair được đổi tên trong UI:

| Tên cũ | Tên mới từ 3.84.0 |
| --- | --- |
| Verify and Repair Data Consistency | Repair - Data Repair Plan |
| Execute Plan Data Repair | Repair - Execute Data Repair Plan |

Các task này dùng để lập và thực thi kế hoạch reconcile theo blob store/repository/time range phù hợp. Chỉ dùng theo hướng dẫn Sonatype và runbook/support của deployment; không chạy repair tùy tiện trên production như một phép thử. Repair không thay thế backup đúng cách và không đảm bảo khôi phục mọi dữ liệu đã mất.

## 4. Xác minh startup và trạng thái repository

Sau khi khởi động:

1. Xác nhận service/process không restart loop.
2. Đăng nhập UI qua hostname dự kiến dùng.
3. Mở Administration → Repository → Repositories.
4. Kiểm tra trạng thái từng repository, mong đợi `Online`.
5. Kiểm tra blob store/repository mapping và storage mount.
6. Kiểm tra các task cần thiết và trạng thái completed/failed.
7. Đọc `$data-dir/log/nexus.log` quanh thời điểm startup.

Log cần rà các thông báo `FATAL`, `ERROR`, `WARN` liên quan database corruption, failed migration, blob store, filesystem, authentication, repository initialization hoặc component không khởi tạo được. Một vài warning không liên quan có thể không chặn service, nhưng phải ghi nhận và đánh giá.

### 4.1. Status endpoint

Có thể dùng endpoint status phù hợp với phiên bản:

~~~bash
curl --fail --silent --show-error --max-time 5 \
  https://nexus.example.com/service/rest/v1/status

curl --fail --silent --show-error --max-time 5 \
  https://nexus.example.com/service/rest/v1/status/writable
~~~

`/status` kiểm tra read readiness; `/status/writable` kiểm tra read/write readiness. Hai kết quả này không thay thế kiểm tra từng repository. Khi môi trường được chủ động giữ read-only trong quá trình phục hồi, ghi trạng thái đó vào change record và không coi write probe fail là lỗi ngoài dự kiến.

## 5. Kiểm chứng đăng nhập quản trị

Đăng nhập admin là gate bắt buộc nhưng chưa đủ.

Kiểm tra:
1. Tài khoản admin chính có thể đăng nhập UI qua hostname chính thức.
2. Credential được lưu trong secret manager/password vault theo policy.
3. Vai trò/privilege admin đúng và không bị reset ngoài ý muốn.
4. Tài khoản break-glass hoặc backup admin nếu tổ chức có quy định vẫn hoạt động.
5. Admin có thể xem repository, status, tasks và logs cần cho vận hành.
6. Đăng xuất và đăng nhập lại để tránh chỉ dựa trên session cũ còn tồn tại.

Không dùng hướng dẫn reset admin password như bước kiểm thử thông thường. Nếu mất quyền admin, thực hiện quy trình recovery credential riêng có backup, phê duyệt và tham chiếu hướng dẫn theo database/version.

## 6. Kiểm chứng LDAP/SSO và user thường

Nếu Nexus tích hợp external security realm, phải xác nhận cấu hình realm và dependency ngoài Nexus còn hoạt động sau restore.

Test tối thiểu:

| Identity | Test | Kết quả mong đợi |
| --- | --- | --- |
| LDAP/SSO developer | Login UI hoặc client được hỗ trợ | Xác thực thành công và map đúng user/group |
| Repository reader | Browse/read repository được giao | Đọc thành công |
| Publisher | Publish vào hosted được giao | Chỉ được ghi trong scope |
| User thiếu quyền | Thử đọc/ghi repository ngoài scope | Bị từ chối |
| Disabled/revoked user | Login hoặc gọi API | Không còn sử dụng được quyền cũ theo policy |

Kiểm tra cả user/group mapping, nested role/direct grant nếu dùng, LDAP connection/bind/search và realm order. User đăng nhập được không chứng minh quyền đọc/ghi đã đúng.

Không dùng admin credential để thay thế user LDAP trong bài test; như vậy sẽ bỏ qua lỗi external realm hoặc role mapping.

## 7. Kiểm chứng service account của CI/CD

Service account thường là đường kết nối giữa Nexus và build pipeline. Sau restore, client có thể lỗi dù UI admin vẫn hoạt động.

Với từng account:
- Xác minh username/token/API key hoặc cơ chế xác thực còn hợp lệ.
- Xác minh realm/token flow phù hợp client (Maven, npm, Docker, NuGet...).
- Xác minh quyền read ở group/proxy cần cho dependency resolution.
- Xác minh quyền publish chỉ ở hosted đích.
- Kiểm tra secret injection, certificate trust và endpoint URL của CI runner.
- Chạy một test build nhỏ bằng cùng client/runtime của pipeline.

Không in credential vào log để chứng minh đăng nhập. Ghi identity đã dùng, repository URL, client version, HTTP/result summary và correlation ID nếu có.

### 7.1. Tách read và publish tests

Read-only identity phải tải dependency nhưng không publish được. Publisher identity cần publish đúng hosted và không được ghi sang repository ngoài scope.

Positive/negative tests:

| Identity | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| CI consumer | Resolve Maven/npm dependency qua group | Thành công |
| CI consumer | Publish vào hosted | Bị từ chối |
| CI publisher | Publish canary vào hosted được giao | Thành công |
| CI publisher | Publish vào hosted khác | Bị từ chối |
| Developer reader | Download release đã cấp quyền | Thành công |
| User không có quyền | Read private repository | Bị từ chối |

## 8. Kiểm chứng download từ hosted, group và proxy

Download cần được test theo cả ba loại repository vì mỗi loại đại diện một đường dữ liệu:

- **Hosted:** xác minh artifact nội bộ được phục hồi từ blob store và database.
- **Group:** xác minh member, routing, metadata và quyền consumer sau restore.
- **Proxy:** xác minh component đã cache được tải; nếu cần cache miss, upstream/TLS/DNS/network vẫn hoạt động.

### 8.1. Chọn artifact kiểm thử

Chọn trước khi restore một bộ artifact đại diện:

| Loại | Ví dụ | Kiểm tra |
| --- | --- | --- |
| Maven release | POM + JAR + sources/classifier nếu có | Coordinate, asset list và SHA-256 |
| npm package | Package tarball và metadata | Version, integrity, download |
| Docker image | Manifest, config và layers | Pull theo tag/digest, inspect digest |
| Raw bundle | Archive đã version hóa | Path, size, checksum/signature |

Ưu tiên artifact đã có checksum/digest lưu trong release manifest hoặc backup validation report trước sự cố. Không chỉ dựa vào hash được tính sau restore nếu không có giá trị tham chiếu độc lập.

### 8.2. Test download qua hosted và group

Ví dụ Maven:

~~~bash
mvn -B -U dependency:get \
  -Dartifact=org.example:payments-api:2.8.1 \
  -DremoteRepositories=nexus-hosted::default::https://nexus.example.com/repository/maven-releases/

mvn -B -U dependency:get \
  -Dartifact=org.example:payments-api:2.8.1 \
  -DremoteRepositories=nexus-group::default::https://nexus.example.com/repository/maven-public/
~~~

Trong test thực tế, cấu hình credential/TLS qua Maven settings được bảo vệ. Chạy trên workspace sạch để tránh kết quả thành công do local repository cache mà không gọi Nexus.

Ví dụ npm:

~~~bash
npm view @example/health-probe version \
  --registry=https://nexus.example.com/repository/npm-all/
~~~

Chọn version probe đã biết và tải tarball để kiểm tra integrity. Test group endpoint thay vì chỉ mở file qua browser.

### 8.3. Test proxy cache

Với một component đã cache, kiểm tra tải từ proxy. Với test cache miss, dùng một tọa độ thử nghiệm hợp lệ chưa được cache và được phép lấy từ upstream; xác minh Nexus có thể kết nối remote.

Không xóa cache production để tạo cache miss trong quá trình acceptance. Dùng repository lab hoặc test fixture riêng. Nếu upstream không sẵn sàng, ghi rõ proxy path chưa được kiểm chứng end-to-end.

## 9. Kiểm chứng xuất bản sau phục hồi

Upload cần được kiểm tra bằng một **canary artifact duy nhất**, không ghi đè version/path đang tồn tại.

Quy trình:

1. Chọn hosted repository test hoặc namespace/package thử nghiệm được phê duyệt.
2. Tạo version/path duy nhất gắn với recovery test ID.
3. Tính SHA-256 của file trước upload.
4. Publish bằng service account có quyền tối thiểu.
5. Xác nhận client báo upload thành công.
6. Tìm component/asset qua UI hoặc Search API.
7. Tải lại qua URL hosted và qua group nếu group là consumer endpoint.
8. Tính SHA-256 sau tải và so với giá trị trước upload.
9. Xác minh consumer read-only tải được; read-only identity không publish được.
10. Ghi nhận canary và xóa theo policy sau khi acceptance hoàn tất, nếu được phép.

Ví dụ Raw hosted để kiểm tra bytes:

~~~bash
printf 'nexus-restore-canary-2026-11-30\n' > restore-canary.txt
sha256sum restore-canary.txt

curl --fail --silent --show-error \
  --user "$NEXUS_PUBLISH_USER:$NEXUS_PUBLISH_PASSWORD" \
  --upload-file restore-canary.txt \
  https://nexus.example.com/repository/raw-restore-test/restore-check-2026-11-30/restore-canary.txt

curl --fail --silent --show-error \
  --user "$NEXUS_READ_USER:$NEXUS_READ_PASSWORD" \
  --output restore-canary.downloaded.txt \
  https://nexus.example.com/repository/raw-restore-test/restore-check-2026-11-30/restore-canary.txt

sha256sum restore-canary.downloaded.txt
~~~

Ví dụ này yêu cầu Raw hosted repository được tạo sẵn và service account có đúng privilege. Trong acceptance thực tế, dùng test ID duy nhất; không overwrite cùng path khi chạy lại.

### 9.1. Không chỉ dựa vào HTTP success

HTTP 200/201 hoặc kết quả client thành công chỉ xác nhận request được chấp nhận ở mức giao thức. Cần kiểm tra lại:

- Component và asset xuất hiện tại đúng repository.
- Số lượng asset phù hợp manifest.
- Kích thước và SHA-256 khớp.
- Download qua endpoint consumer hoạt động.
- Package client có thể parse metadata và cài/resolve.
- Release version và permissions không bị thay đổi ngoài dự kiến.

## 10. Kiểm tra checksum và dữ liệu trước/sau restore

Với critical artifacts, lấy file sau restore, tính checksum và so với pre-restore reference.

~~~bash
sha256sum payments-api-2.8.1.jar
~~~

Trên PowerShell:

~~~powershell
Get-FileHash .\payments-api-2.8.1.jar -Algorithm SHA256
~~~

Tạo manifest so sánh:

| Artifact | Pre-restore SHA-256 | Post-restore SHA-256 | Kết quả |
| --- | --- | --- | --- |
| `payments-api-2.8.1.jar` | `a1...` | `a1...` | PASS |
| `payments-api-2.8.1.pom` | `b2...` | `b2...` | PASS |
| `base-image` manifest digest | `sha256:c3...` | `sha256:c3...` | PASS |

Hash phải được đối chiếu với giá trị được lưu độc lập trước sự cố hoặc release manifest đã ký. Nếu chỉ tính hai lần trên cùng file sau restore, chưa có so sánh độc lập.

Với OCI image, so sánh digest manifest/config/layer theo registry semantics. Hash file tar export không nhất thiết bằng manifest digest của image trong registry.

## 11. Kiểm chứng proxy metadata và upstream

Restore cũng cần kiểm tra proxy repositories:

1. Repository proxy hiển thị `Online`.
2. Cached component đã có tải được.
3. Cache miss tới upstream thực hiện được nếu acceptance yêu cầu.
4. TLS certificate, DNS, outbound proxy và credentials upstream vẫn đúng.
5. Negative cache hoặc metadata cache không làm kết quả test sai lệch.
6. Group chứa proxy member đúng và resolve qua consumer endpoint.

Nếu upstream tạm thời unavailable, có thể xác nhận cached download nhưng không được kết luận toàn bộ proxy path sẵn sàng cho component mới. Ghi rõ hạn chế này trong recovery report.

## 12. Kiểm tra repository, task và metadata

Ngoài login và file download, kiểm tra cấu trúc vận hành:

- Danh sách repository và recipe/format đúng.
- Repository status `Online` và blob store mapping chính xác.
- Group membership, thứ tự member và URL path đúng.
- Routing/reverse proxy/connector/port đúng.
- Cleanup, backup, repair và scheduled tasks có cấu hình/lịch đúng.
- Certificates, truststores, realms, LDAP/SSO integration và token flows đúng.
- Repository permissions và anonymous access không bị nới rộng.
- Search API trả component/asset có thể tải.

Không chạy cleanup, repair hoặc compaction chỉ để chứng minh task có thể chạy. Kiểm tra cấu hình và trạng thái; chỉ thực thi thao tác thay đổi dữ liệu khi nằm trong recovery plan được duyệt.

## 13. Network, TLS và reverse proxy

Consumer có thể login trực tiếp trên máy Nexus nhưng thất bại qua hostname công bố vì proxy hoặc certificate.

Kiểm tra từ đúng network zone:

1. DNS resolve hostname tới endpoint dự kiến.
2. TLS certificate có SAN đúng hostname, còn hạn và chain được tin cậy.
3. Reverse proxy giữ `Authorization`, `WWW-Authenticate`, Host và path cần thiết.
4. Request body size/timeouts đủ cho artifact lớn.
5. Redirect/download URL dẫn tới hostname consumer truy cập được.
6. Docker bearer challenge/token endpoint reachable nếu dùng Docker registry.
7. CI runner có truststore/CA đúng; không chỉ browser trên admin workstation.

Không dùng `curl -k` hoặc tắt hostname verification để đánh dấu TLS pass.

## 14. Acceptance matrix và tiêu chí mở lại dịch vụ

Dùng ma trận tổng hợp để tránh bỏ sót một lớp:

| Nhóm | Bài kiểm tra | Kết quả cần đạt |
| --- | --- | --- |
| Startup | Nexus service, logs, status endpoint | Service ổn định; không có lỗi nghiêm trọng chưa xử lý |
| Database | Kết nối, migration/schema và integrity theo hướng dẫn | Không có lỗi DB/corruption chưa giải quyết |
| Blob store | Mount, mapping, access, consistency | Blob stores online và truy cập được |
| Node ID | File đúng vị trí và node identity hợp lệ | Được bảo toàn theo backup plan |
| Repository | Tất cả repository dự kiến | `Online` |
| Admin | Primary + break-glass nếu có | Login và thao tác quản trị đạt |
| External users | LDAP/SSO user thường | Login và group mapping đạt |
| Service accounts | CI reader/publisher | Auth và permission đúng |
| Download hosted | Artifact nội bộ | Download và checksum pass |
| Download group | Consumer endpoint | Resolve/download bằng client thật |
| Proxy cache | Cached component | Download pass |
| Proxy upstream | Cache miss test nếu yêu cầu | Upstream fetch pass hoặc limitation được ghi nhận |
| Publish | Canary vào hosted | Upload, search, readback, checksum pass |
| Authorization | Negative tests | Thao tác ngoài scope bị từ chối |
| TLS/network | DNS, certificate, reverse proxy | Consumer path pass |
| Logs/tasks | Nexus logs, task status, warning review | Không còn lỗi nghiêm trọng chưa có phương án |

### 14.1. Go/no-go

Chỉ xem xét mở lại production traffic khi:

- DB và blob store có recovery point nhất quán hoặc chênh lệch đã được repair theo hướng dẫn.
- Repository cần cho consumer đã online.
- Admin và các identity quan trọng đăng nhập được.
- Read/write permission đúng scope.
- Download critical artifacts khớp checksum/digest tham chiếu.
- Publish canary và readback thành công trong hosted test.
- Group endpoint hoạt động với client thực tế.
- Logs không còn lỗi nghiêm trọng chưa được giải thích.
- DNS/TLS/reverse proxy và monitoring đã được xác minh.
- Service owner và incident/recovery commander phê duyệt go/no-go.

Nếu chỉ read path đạt còn write path chưa đạt, có thể duy trì read-only mode nếu business continuity plan cho phép; không mở lại publisher traffic chỉ dựa trên `/status` 200.

## 15. Troubleshooting sau restore

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
| --- | --- | --- |
| UI không login được | Admin credential, realm hoặc configuration thiếu | Kiểm tra user state, realm, startup log và backup config |
| Admin login được, LDAP user lỗi | LDAP URL/bind/group mapping hoặc trust khác | Kiểm tra external connectivity, realm config và certificate |
| Service account 401 | Token/password/realm/client config sai | Xác minh credential rotation và auth flow |
| Service account 403 | Role/group mapping hoặc privilege không được phục hồi đúng | So sánh repository/action grants |
| Repository offline | Blob store mount, database mapping hoặc configuration sai | Kiểm tra logs, storage path và DB refs |
| Component hiển thị nhưng download 404/5xx | Blob không tồn tại, quyền hoặc path/proxy lỗi | Kiểm tra asset, blob store và request logs |
| Download được nhưng checksum khác | Blob corruption, sai backup point hoặc artifact khác version | Quarantine artifact, so pre-restore manifest và DB/storage consistency |
| Publish lỗi sau restore | Write readiness, storage/quota, permission hoặc reverse proxy | Test canary, writable status và upload logs |
| Group không thấy hosted artifact | Member config/order hoặc group metadata/cache | Kiểm tra group và thử hosted trực tiếp |
| Proxy cache hit được nhưng cache miss lỗi | Upstream DNS/TLS/credentials/network | Test remote storage từ Nexus server |
| Metrics/Firewall report thiếu sau migration | Node ID không được khôi phục đúng | Kiểm tra `$data-dir/keystores/node/` theo tài liệu |
| Duplicate/partial assets | Upload trước sự cố chỉ hoàn tất một phần | Đối chiếu asset list/manifest; không redeploy mù quáng |
| DB/blob mismatch | Backup được tạo ở thời điểm khác nhau | Dừng thay đổi, tham khảo data repair plan và Sonatype Support |

### 15.1. Khi phát hiện inconsistency

1. Giữ instance ở trạng thái an toàn; cân nhắc read-only/traffic isolation theo incident plan.
2. Ghi repository, component, asset ID/path, log và thời gian.
3. Không xóa blob thủ công hoặc sửa database trực tiếp.
4. So sánh database backup, blob snapshot và metadata file timestamps.
5. Xác định recovery point và phạm vi chênh lệch.
6. Dùng Repair - Data Repair Plan/Execute Data Repair Plan theo phiên bản và hướng dẫn Sonatype, hoặc liên hệ Support với database corruption.
7. Chạy lại download/checksum và client test sau repair.

## 16. Bài thực hành: nghiệm thu Nexus sau phục hồi

**Bối cảnh:** Một Nexus lab đã được phục hồi từ backup. Có Maven hosted/group, Maven proxy, npm hosted/group và Docker registry. Nhóm Platform cần ký biên bản trước khi mở lại pipeline.

### Nhiệm vụ A — xác nhận recovery foundation
1. Ghi Nexus version/edition, database type và backup timestamps.
2. Xác nhận DB/blob store recovery points gần đồng bộ.
3. Kiểm tra node ID directory.
4. Xem startup log và repository status.
5. Ghi mọi task/check chưa hoàn tất.

### Nhiệm vụ B — authentication và authorization
1. Login bằng admin.
2. Login bằng LDAP/SSO developer.
3. Chạy test CI reader và publisher.
4. Xác nhận read-only identity không publish được.
5. Xác nhận publisher không ghi ngoài hosted scope.
6. Kiểm tra anonymous access theo policy.

### Nhiệm vụ C — download và integrity
1. Chọn Maven release có pre-restore SHA-256.
2. Download trực tiếp từ Maven hosted.
3. Download cùng version qua Maven group bằng workspace sạch.
4. Tải package npm qua npm group.
5. Pull Docker image theo digest.
6. So sánh checksum/digest với baseline.

### Nhiệm vụ D — upload/readback
1. Tạo canary package/version hoặc Raw path duy nhất.
2. Publish bằng service account chuyên dụng.
3. Search asset/component sau publish.
4. Download lại bằng reader account.
5. So sánh SHA-256 trước/sau.
6. Ghi kết quả rồi dọn canary theo policy lab.

### Nhiệm vụ E — proxy và consumer path
1. Tải component đã cache.
2. Thử cache miss tới upstream test fixture nếu scope yêu cầu.
3. Kiểm tra DNS/TLS/reverse proxy từ runner.
4. Chạy test Maven/npm/Docker bằng phiên bản client thực tế.
5. Theo dõi nexus.log, request.log và task logs.

### Biên bản nghiệm thu

| Trường | Dữ liệu cần ghi |
| --- | --- |
| Restore ID | Change/incident ID |
| Nexus version/edition | Version và build number |
| Database | Loại DB, backup/PITR timestamp |
| Blob stores | Tên, storage type, snapshot timestamp |
| Node ID | Backup location và verification |
| Repository state | Expected/Online/exception |
| Authentication | Admin, LDAP/SSO, service accounts |
| Authorization | Positive/negative tests |
| Download | Hosted/group/proxy và client versions |
| Integrity | Pre/post SHA-256 hoặc OCI digest |
| Publish | Canary ID, hosted target, result |
| Readback | Search, download và checksum |
| Network/TLS | DNS, SAN, trust chain, reverse proxy |
| Logs | Startup warnings/errors đã review |
| Data repair | Task/plan/result nếu có |
| Go/no-go | Owner, approval, limitation và timestamp |

### Câu hỏi tự đánh giá
1. Vì sao Nexus UI khởi động không chứng minh dữ liệu đã phục hồi đầy đủ?
2. Database và blob store cần được backup ở quan hệ thời gian nào?
3. Node ID được lưu ở đâu và phục vụ chức năng nào?
4. H2 offline backup khác PostgreSQL-native backup ra sao?
5. Vì sao phải test admin, LDAP user và service account riêng?
6. Làm thế nào phân biệt authentication success với authorization success?
7. Vì sao cần download cùng artifact từ hosted và group?
8. Vì sao workspace sạch quan trọng khi kiểm tra Maven download?
9. Một upload canary phải có những bước xác minh nào sau HTTP success?
10. Checksum tham chiếu cần lấy từ đâu để có giá trị độc lập?
11. Data repair task names thay đổi thế nào từ Nexus 3.84.0?
12. Điều kiện go/no-go nào phải đạt trước khi mở lại publisher traffic?

## 17. Ghi nhớ

- **Restore chỉ hoàn tất về mặt kỹ thuật khi identity, repository, content và consumer workflows đã được kiểm chứng.** UI hoặc status endpoint xanh không đủ.
- Database và blob stores cần được backup/phục hồi ở recovery point gần đồng thời; nếu lệch nhau, metadata và binary có thể không nhất quán.
- Bảo toàn node ID trong `$data-dir/keystores/node/` trước khi start theo hướng dẫn Sonatype.
- H2 và PostgreSQL có quy trình backup/restore khác nhau; với H2, dùng toàn bộ database files cùng thời điểm và blob store tương ứng.
- Từ Nexus 3.84.0, data repair tasks có tên mới; dùng Repair - Data Repair Plan và Execute Data Repair Plan theo hướng dẫn phiên bản.
- Test admin, LDAP/SSO và service account riêng; kiểm tra cả positive lẫn negative authorization.
- Test download từ hosted, group và proxy; dùng package client thật và workspace/cache sạch.
- Publish canary với version/path duy nhất vào hosted, search, readback và so SHA-256/digest trước/sau.
- Đọc startup logs, kiểm tra repository Online, DNS/TLS/reverse proxy, storage và upstream trước go/no-go.
- Không sửa DB/blob trực tiếp hoặc chạy repair/cleanup tùy tiện; giữ evidence và tham chiếu Sonatype Support khi có corruption/inconsistency.

## Tài liệu tham khảo

- [Sonatype — Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html)
- [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html)
- [Sonatype — Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html)
- [Sonatype — Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html)
- [Sonatype — Upgrade Nexus Repository: Post-Upgrade Validation](https://help.sonatype.com/en/upgrade-nexus-repository.html)
- [Sonatype — Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html)
- [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html)
