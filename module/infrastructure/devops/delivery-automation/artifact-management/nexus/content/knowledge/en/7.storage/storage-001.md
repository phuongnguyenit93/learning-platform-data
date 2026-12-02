# Lựa chọn cơ sở dữ liệu được hỗ trợ theo phiên bản và edition

## 1. Bối cảnh: chọn database trước khi đưa Nexus vào vận hành

**Sonatype Nexus Repository** phục vụ các artifact trong chuỗi build và phát hành: Maven JAR/POM, npm package, Docker/OCI image cùng các định dạng repository được phiên bản sản phẩm hỗ trợ. Đằng sau giao diện web, REST API và các endpoint hosted/proxy/group repository, Nexus phải lưu **trạng thái và metadata** để xác định một artifact là gì, thuộc repository nào, ai được truy cập và nội dung nhị phân nằm ở đâu.

Chọn cơ sở dữ liệu (database, DB) vì vậy là quyết định kiến trúc quan trọng ngay từ khi cài mới. Đối với hệ thống đã hoạt động, nó còn quyết định đường nâng cấp, cách sao lưu, khả năng mở rộng và rủi ro ngừng dịch vụ. **Không được chọn DB chỉ dựa trên thói quen dùng PostgreSQL, H2 hay OrientDB**: mỗi phiên bản Nexus và edition có những điều kiện hỗ trợ khác nhau.

Sau bài học thuộc chương **Lưu trữ**, người đọc có thể:

1. Phân biệt DB metadata với blob store chứa nội dung artifact.
2. Nhận diện H2, PostgreSQL và OrientDB trong lịch sử Nexus Repository 3.
3. Xác định lựa chọn DB theo **phiên bản Nexus, edition, quy mô tải và cách triển khai**.
4. Lập quyết định cho instance mới, bản Community Edition và bản Pro/Pro+/Enterprise.
5. Xây dựng kế hoạch migration, backup và kiểm thử khi thay đổi DB hoặc nâng cấp Nexus.

**Phạm vi phiên bản:** Những mốc lịch sử và yêu cầu sản phẩm dưới đây dựa trên tài liệu Sonatype được tra cứu tại thời điểm **30/11/2026**. Sonatype có thể thay đổi điều kiện hỗ trợ hoặc giới hạn trong release notes mới; trước khi cài đặt/nâng cấp production phải kiểm tra tài liệu đúng phiên bản đích và edition đang có giấy phép.

## 2. Database và blob store là hai lớp dữ liệu khác nhau

Một triển khai Nexus gồm dịch vụ ứng dụng, database và một hoặc nhiều blob store:

~~~mermaid
flowchart LR
    C["Maven / npm / Docker / CI-CD"] --> A["Nexus Repository Application"]
    A <--> D[("Database: metadata / cấu hình / trạng thái")]
    A <--> B[("Blob store: payload artifact")]
    A <-. "Proxy request" .-> U["Upstream registry"]
~~~

| Thành phần | Chứa nội dung gì? | Mất dữ liệu gây hậu quả gì? |
|---|---|---|
| **Database** | Metadata về component, asset, repository, cấu hình và trạng thái liên quan; thông tin tham chiếu nội dung | Nexus có thể không xác định được artifact, quyền hoặc cấu hình tương ứng |
| **Blob store** | Byte nhị phân của artifact: JAR, tarball npm, layer/manifest container, file Raw... | Có thể vẫn thấy metadata nhưng không tải được payload |
| **Ứng dụng và cấu hình runtime** | Logic API, task, driver, cấu hình kết nối DB, đường dẫn dữ liệu và secret | Dịch vụ có thể không khởi động hoặc không truy cập được đúng dữ liệu |

Ví dụ, Maven client yêu cầu <code>com.example:catalog-api:1.8.0</code>: Nexus dùng metadata để tìm asset JAR/POM, sau đó lấy payload ở blob store. Với Docker, một image có thể liên quan nhiều manifest/layer và không tương ứng với một file vật lý duy nhất.

**Thay DB không có nghĩa chuyển blob store.** Migration có thể di chuyển cấu hình, chỉ mục và tham chiếu metadata mà vẫn sử dụng nội dung blob đang có. Dù vậy, DB và blob store phải thuộc **cùng một trạng thái logic nhất quán** khi backup hoặc khôi phục. Không được chỉ copy riêng tệp DB rồi giả định đã có một bản sao lưu Nexus đầy đủ.

## 3. Ba loại database cần nhận diện

### H2: database nhúng

H2 là hệ quản trị quan hệ chạy nhúng cùng tiến trình Java của Nexus, thường lưu trên filesystem của data directory. Trong các bản Nexus hiện đại, **cài mới mặc định sử dụng H2** trừ khi cấu hình một database khác trước lần khởi động đầu.

Ưu điểm:

- Không cần vận hành thêm PostgreSQL server.
- Dễ dựng môi trường học tập, demo, thử nghiệm và các workload nhỏ.
- Ít thành phần hạ tầng, chi phí vận hành ban đầu thấp.

Giới hạn cần chú ý:

- Theo yêu cầu hệ thống Sonatype, workload H2 được hỗ trợ đến **200.000 request/ngày hoặc 100.000 component**; vượt giới hạn đó không nằm trong phạm vi hỗ trợ.
- Sonatype ghi rõ **triển khai Nexus dạng container không được hỗ trợ với H2** trong yêu cầu hệ thống hiện hành.
- H2 không phù hợp cho high availability (HA) và production có tính trọng yếu hoặc tải đồng thời lớn.
- Khi vận hành file DB nhúng, việc shutdown, storage và quy trình backup phải được thực hiện đúng hướng dẫn để tránh mất tính nhất quán.

Các giới hạn trên nói về **backend H2**; chúng chưa tính giới hạn sử dụng riêng của **edition**. Ví dụ Community Edition hiện có giới hạn sử dụng thấp hơn: **40.000 component và 100.000 request/ngày** theo bảng edition của Sonatype. Khi nhiều giới hạn cùng áp dụng, phải thỏa **tất cả**.

### PostgreSQL: database bên ngoài

PostgreSQL là database quan hệ chạy ngoài tiến trình Nexus, trên máy chủ hoặc dịch vụ quản lý độc lập. Sonatype **khuyến nghị PostgreSQL cho triển khai production**, đặc biệt khi cần workload lớn, mô hình container/Kubernetes được hỗ trợ và quản trị dữ liệu chuyên nghiệp.

Ưu điểm:

- Quản lý backup, point-in-time recovery và replication theo các cơ chế của PostgreSQL/nhà cung cấp dịch vụ.
- Tách tài nguyên DB khỏi JVM của Nexus; thuận lợi cho theo dõi, dung lượng và tuning.
- Phù hợp hơn với kiến trúc đòi hỏi độ bền và tính sẵn sàng cao theo cấu hình Nexus/edition được hỗ trợ.

Yêu cầu điển hình:

- Phiên bản PostgreSQL nằm trong thời hạn được cộng đồng PostgreSQL hỗ trợ và phù hợp yêu cầu của release Nexus.
- Kết nối **độ trễ thấp** giữa Nexus và DB; khi chạy trên cloud nên đặt ở cùng region.
- **Database user của Nexus phải là owner của database**, phục vụ thao tác schema/migration khi nâng cấp.
- Phải có extension PostgreSQL <code>pg_trgm</code> theo tài liệu Sonatype.
- Cần theo dõi connections, dung lượng, transaction, index, autovacuum và backup.

**Không nên suy diễn rằng Nexus hỗ trợ mọi sơ đồ HA PostgreSQL.** Theo yêu cầu hiện hành, Nexus không hỗ trợ PostgreSQL active/active hoặc dùng Pgpool để load balance yêu cầu tới nhiều DB server; phương án primary/standby hoặc dịch vụ cloud multi-AZ phải theo mô hình được Sonatype hỗ trợ. Nexus cũng không dùng DB standby làm nguồn đọc trong vận hành bình thường.

### OrientDB: database nhúng đời cũ

OrientDB từng là database nhúng của Nexus Repository 3. Đây là **phương án legacy**, cần nhận diện khi nâng cấp instance lâu năm, không phải lựa chọn cho triển khai mới:

- **3.70.x** là nhánh Nexus Repository cuối cùng hỗ trợ OrientDB.
- **3.71.0 trở lên không hỗ trợ OrientDB**; phải chuyển DB theo lộ trình được Sonatype hướng dẫn trước hoặc trong quá trình nâng cấp.
- Sonatype thông báo OrientDB đi vào giai đoạn bảo trì mở rộng từ tháng 8/2024 và đã kết thúc vòng đời hỗ trợ chính thức trong năm 2026.

Không coi việc nâng phiên bản file cài Nexus như một cách tự động chuyển OrientDB thành H2 hoặc PostgreSQL. Chuyển đổi schema và dữ liệu metadata cần **migrator tương thích** cùng các bước kiểm chứng riêng.

## 4. Ma trận quyết định theo mốc phiên bản Nexus

Sự hỗ trợ cho H2/PostgreSQL đã từng phụ thuộc vào **edition**. Những hướng dẫn cũ về bản OSS/Community có thể mâu thuẫn với khả năng của các bản hiện tại nếu bỏ qua mốc phiên bản.

| Phiên bản Nexus Repository 3 | OrientDB | H2 | PostgreSQL và điều kiện edition |
|---|---|---|---|
| **Đến 3.70.x** (legacy) | Có thể tồn tại ở instance cũ; không chọn cho cài mới | Có trong các lộ trình được hỗ trợ tương ứng thời kỳ | Việc sử dụng/migration phụ thuộc edition và hướng dẫn của nhánh 3.70; một số thao tác yêu cầu Pro |
| **3.71.0 đến 3.77.1** | **Không được hỗ trợ** | Phương án nhúng, đặc biệt cho Community | Hỗ trợ không giống nhau giữa Community và Pro; Community chưa có PostgreSQL như các bản mới |
| **Từ 3.77.2 trở lên** | **Không được hỗ trợ** | Vẫn có nhưng bị giới hạn workload và mô hình triển khai | **PostgreSQL có sẵn cho Community Edition từ 3.77.2**; Pro và các edition cao hơn cũng có lựa chọn PostgreSQL |
| **Các bản 2026 hiện hành** | Không dùng | Thích hợp cho thử nghiệm/tải nhỏ trong giới hạn | PostgreSQL là lựa chọn Sonatype khuyến nghị cho production; đối chiếu thêm chức năng, licensing và khả năng HA theo edition |

**Đọc bảng đúng cách:**

1. Mốc **3.71** quyết định có thể tiếp tục chạy OrientDB hay không.
2. Mốc **3.77.2** quyết định Community Edition có thể chọn PostgreSQL hay không.
3. Việc PostgreSQL xuất hiện trong bảng **không tự cấp quyền dùng HA, cloud blob store, cluster hoặc các tính năng thương mại**. Những khả năng này có điều kiện edition/license riêng.
4. Đối với nhánh cũ, tài liệu migration của từng phiên bản có thể chỉ rõ các bước trung gian. Không suy từ chữ “có hỗ trợ PostgreSQL hiện nay” thành khả năng đổi trực tiếp trên mọi release lịch sử.

**Ví dụ:** một instance Community mới dùng bản 3.98.x có thể cân nhắc H2 và PostgreSQL về mặt lựa chọn DB. Nhưng nếu cùng bản đó chạy container cho CI/CD nội bộ lâu dài thì **PostgreSQL** phù hợp với yêu cầu hỗ trợ; đồng thời vẫn phải tôn trọng giới hạn Community Edition. Một instance Pro chạy 3.70.x với OrientDB lại là **bài toán migration**, không phải cài PostgreSQL mới rồi đổi JDBC URL.

Các mốc ở trên cần được đối chiếu với [Upgrading to Nexus Repository 3.71.0 and Beyond](https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html), [Database Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html) và release notes của version đích.

## 5. Edition ảnh hưởng đến lựa chọn thế nào?

Nexus Repository có các edition như **Community**, **Pro**, **Pro+** và **Enterprise** trong danh mục sản phẩm năm 2026. Phiên bản nhị phân, license và các quyền sử dụng tính năng phải được xác định riêng.

| Trường hợp | Điều cần đối chiếu | Hệ quả cho DB |
|---|---|---|
| **Community Edition** | Version tối thiểu cho PostgreSQL; giới hạn component/request; nhu cầu container | Từ 3.77.2 có thể chọn PostgreSQL; vẫn phải tuân thủ giới hạn edition |
| **Pro Edition** | Nhu cầu production, HA, backup và loại storage | PostgreSQL thường phù hợp; HA phải được triển khai theo hướng dẫn và license Pro |
| **Pro+ Edition** | Khả năng của Pro cộng các tính năng quản trị chuỗi cung ứng theo entitlement | DB không tự thay đổi vì thêm tính năng governance; vẫn theo requirements của release |
| **Enterprise Edition** | Mô hình vận hành quy mô lớn và quyền dùng tính năng nâng cao | Chọn DB theo topology được hỗ trợ; xem tài liệu edition và thiết kế triển khai |

Tránh nhầm **“PostgreSQL được hỗ trợ”** với **“không giới hạn workload”**. Ví dụ, một Community Edition chạy PostgreSQL vẫn có giới hạn sử dụng mà chính sách edition công bố. Ngược lại, dùng H2 trên một bản có giấy phép Pro **không xóa bỏ giới hạn kỹ thuật của H2**.

Những bảng giới hạn có thể được Sonatype cập nhật. Khi lập sizing hoặc chứng minh tuân thủ license, lấy số liệu từ [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html) và thông tin license đang áp dụng.

## 6. Sơ đồ chọn database cho instance mới

~~~mermaid
flowchart TD
    A["Xác định version + edition + release notes"] --> B{"Cài mới hay nâng cấp dữ liệu cũ?"}
    B -- "Nâng cấp" --> M["Nhận diện DB hiện tại và chọn lộ trình migrator"]
    B -- "Cài mới" --> C{"Production quan trọng, container, HA hoặc tải lớn?"}
    C -- "Có" --> P["Ưu tiên PostgreSQL bên ngoài"]
    C -- "Không" --> H{"H2 đáp ứng cả giới hạn DB lẫn edition?"}
    H -- "Có" --> T["Có thể cân nhắc H2 cho môi trường nhỏ / thử nghiệm"]
    H -- "Không" --> P
    M --> V["Backup + rehearsal + xác minh tương thích"]
    P --> V
    T --> V
    V --> Z["Ghi quyết định / vận hành / RPO-RTO"]
~~~

### Những câu hỏi cần trả lời trước khi chốt

1. **Version/edition:** Đây là Nexus 3.70.x, 3.77.2, 3.98.x hay bản khác? Community, Pro hay edition cao hơn?
2. **Mô hình triển khai:** Máy chủ đơn, VM, container Docker, Kubernetes, managed database hay HA?
3. **Quy mô dự kiến:** Bao nhiêu repository, component, request/ngày, CI job đồng thời và dung lượng metadata tăng mỗi tháng?
4. **Tầm quan trọng nghiệp vụ:** CI/CD có cần chạy liên tục để phát hành/rollback không? RPO/RTO là bao nhiêu?
5. **Nhân lực quản trị DB:** Có đội vận hành PostgreSQL, chính sách backup, monitoring và patching hay không?
6. **Nguồn dữ liệu đang có:** DB cũ là gì, có bao nhiêu blob, sử dụng plugin/community format nào?
7. **Khả năng phục hồi:** Đã từng restore đồng thời database, blob store và cấu hình về một trạng thái nhất quán chưa?

Nếu thiếu bất kỳ thông tin quyết định nào, cần ghi rõ **chưa xác nhận** trong biên bản lựa chọn; không giả định rằng DB được cài mặc định sẽ phù hợp với production.

## 7. Ví dụ lựa chọn cho bốn môi trường thực tế

### Tình huống A — Phòng lab Maven trên một VM

Một nhóm học cách dựng hosted/proxy/group repository, dùng dữ liệu giả và chạy ít request mỗi ngày. Nexus phiên bản hiện đại hỗ trợ H2, không chạy container và workload nhỏ hơn giới hạn được công bố.

**Lựa chọn khả thi:** H2 cho thử nghiệm. Ghi nhận rằng cấu hình này không đại diện cho production HA; vẫn cần data directory bền vững nếu muốn giữ dữ liệu sau khi restart.

### Tình huống B — Registry cho pipeline Docker và npm

Tổ chức dùng Nexus theo mô hình container, có nhiều job build, pull image và yêu cầu khôi phục sau sự cố.

**Lựa chọn nên đánh giá:** PostgreSQL bên ngoài với topology, version và latency được hỗ trợ. H2 không phù hợp với yêu cầu hệ thống hiện hành cho container deployment. Kiểm tra riêng quyền dùng HA hoặc cloud blob store theo edition.

### Tình huống C — Community Edition hiện đại

Một nhóm sử dụng Community Edition 3.98.x, cần database ngoài vì muốn duy trì service trên một nền tảng container đã chuẩn hóa.

**Lựa chọn khả thi:** PostgreSQL đã được hỗ trợ cho Community từ 3.77.2. Tuy nhiên, đội phải theo dõi **giới hạn 40.000 component và 100.000 request/ngày** của edition nếu thông số này vẫn áp dụng tại thời điểm triển khai. DB mạnh hơn không loại bỏ giới hạn edition.

### Tình huống D — Instance OrientDB cũ chứa hàng năm artifact

Hệ thống vẫn ở nhánh 3.70.x, có Maven releases và Docker image dùng cho production. Tổ chức muốn nâng lên release mới.

**Quyết định đúng:** xác nhận edition, loại database, format và plugin; chọn **Database Migrator** hoặc **Instance Migrator** theo cặp phiên bản nguồn/đích; sao lưu toàn bộ và chạy thử trên bản sao. Không nâng thẳng binary lên 3.71+ khi metadata vẫn là OrientDB. Nếu không có đường migrate hợp lệ, phải giữ instance cũ ở trạng thái kiểm soát rủi ro trong thời gian hoàn thiện kế hoạch.

## 8. Kiểm tra Nexus hiện đang dùng database nào

Không xác định loại DB chỉ bằng tên thư mục hay thói quen của người cài cũ.

### Bước 1 — Ghi version và edition

Trong UI quản trị hoặc thông tin triển khai, ghi **phiên bản đầy đủ**, edition/license và số node. Đối chiếu với release notes để biết một DB có còn được hỗ trợ trong phiên bản đó không.

### Bước 2 — Xem Data Store bằng giao diện quản trị

Theo tài liệu cài PostgreSQL của Sonatype, có thể dùng **Data Store view** trong phần Settings để xác định mode của instance đã khởi tạo:

- JDBC URL liên quan H2 gợi ý mode H2.
- JDBC URL PostgreSQL gợi ý đang sử dụng PostgreSQL.
- Nếu là bản legacy OrientDB, cần đối chiếu với cấu hình và hướng dẫn riêng cho 3.70.x.

Tên menu/đường dẫn có thể thay đổi ở giao diện Nexus One của bản mới; dùng tài liệu phiên bản đang chạy để tìm mục tương ứng.

### Bước 3 — Đối chiếu cấu hình runtime, log và hạ tầng

PostgreSQL có thể được khai báo qua **biến môi trường**, **JVM arguments** hoặc **properties file**. Tài liệu Sonatype cho biết thứ tự ưu tiên hiện hành là: biến môi trường → JVM arguments → properties file; không được trộn các phương thức cấu hình theo cách không được hỗ trợ.

Ví dụ các tên biến được tài liệu sản phẩm sử dụng:

~~~text
NEXUS_DATASTORE_NEXUS_JDBCURL
NEXUS_DATASTORE_NEXUS_USERNAME
NEXUS_DATASTORE_NEXUS_PASSWORD
~~~

**Không in giá trị password/token** vào output CI, ticket hoặc bản ghi khảo sát. Đọc cấu hình qua kênh quản trị được phép, che thông tin nhạy cảm, xác minh kết nối trong log và đối chiếu DB server thực tế.

Tệp <code>nexus.mv.db</code> trong data directory có thể là dấu hiệu H2, nhưng không nên dựa riêng vào sự tồn tại của một file cũ. Sau migration, thư mục có thể còn dữ liệu lưu trữ từ backend trước; điều quan trọng là **database đang được tiến trình Nexus sử dụng**.

## 9. Yêu cầu vận hành PostgreSQL đáng kiểm tra

Chọn PostgreSQL nghĩa là Nexus phụ thuộc vào một hệ thống DB bên ngoài. DBA và DevOps phải thiết kế, bảo vệ và giám sát kết nối này.

### Khả năng tương thích và quyền DB

Trước khi chạy service:

- Chọn một **PostgreSQL major version còn được PostgreSQL hỗ trợ** và được chấp nhận theo hướng dẫn Sonatype hiện hành.
- Database user của Nexus là **owner**, không chỉ có vài quyền SELECT/INSERT; thao tác upgrade/schema cần quyền owner.
- Cài extension <code>pg_trgm</code> đúng database/schema và bảo đảm account kết nối có quyền phù hợp.
- Cấu hình secret qua secret store, thiết lập mạng và TLS theo chính sách nội bộ.
- Đặt Nexus và DB đủ gần để tránh độ trễ cao trên mỗi truy vấn; theo khuyến nghị cloud nên cùng region.

SQL dưới đây **chỉ minh họa điều kiện schema cho bản cài mới**, không phải một migration script được phép chạy trên DB đã có dữ liệu:

~~~sql
-- Chạy có kiểm soát với đúng owner và schema của bản cài đặt mới.
-- Ví dụ giả định database đã tồn tại và session ở database đó.
CREATE SCHEMA nexus;
CREATE EXTENSION pg_trgm SCHEMA nexus;
~~~

Không chạy nguyên xi trên hệ thống hiện hữu: schema/extension có thể đã có, owner và search_path có thể khác. Tài liệu của đúng version có các lệnh và quyền cần thiết.

### Availability, backup và theo dõi

| Điều cần giám sát | Câu hỏi |
|---|---|
| **Kết nối/pool** | Có timeout, pool cạn hoặc vượt <code>max_connections</code> khi CI upload đồng thời không? |
| **Độ trễ** | DB ở cùng region? Network có thất thường hoặc TLS handshake lỗi không? |
| **Dung lượng** | Data files, WAL, backup và transaction log tăng đến đâu? |
| **Maintenance** | Autovacuum/index và chính sách bảo trì có ảnh hưởng thời gian chạy CI/CD không? |
| **Phục hồi** | Có backup toàn DB, WAL/PITR, bài diễn tập restore và điểm phục hồi nhất quán với blob store không? |
| **HA PostgreSQL** | Failover primary/standby có nằm trong topology được Nexus/Sonatype hỗ trợ không? |

Không mặc định rằng thêm <code>pgpool</code>, phân phối truy vấn đọc tới replica hoặc tự dựng cluster active/active sẽ được hỗ trợ. Dịch vụ quản lý như RDS/Aurora PostgreSQL, Azure Flexible Server, Google Cloud SQL có thể được dùng khi đáp ứng yêu cầu kết nối và cấu hình tương ứng.

## 10. Chuyển database khác với nâng cấp binary Nexus

Hai thay đổi này thường đi kèm nhưng không đồng nghĩa:

| Công việc | Đầu vào | Rủi ro nếu nhầm quy trình |
|---|---|---|
| **Upgrade Nexus binary** | Bản cài hiện tại, version đích, Java/runtime, release notes | Runtime mới có thể không đọc backend DB cũ |
| **Database migration** | Dữ liệu hiện tại, migrator đúng version, DB đích | Metadata/quan hệ asset bị thiếu, sai đường dẫn hoặc index |
| **Chuyển host/storage** | DB, blob store, cấu hình, network, secret | DB tham chiếu đến blob không còn ở vị trí mong đợi |
| **Đổi edition/license** | Entitlement và giới hạn sử dụng | Tính năng không khả dụng hoặc sử dụng vượt chính sách |

**Không chuyển OrientDB sang PostgreSQL bằng cách chỉ sửa JDBC URL.** Tương tự, backup file H2 không thể phục hồi thành PostgreSQL chỉ nhờ đổi phần mở rộng hoặc chạy SQL tùy ý.

### Các đường migration thường gặp

- **OrientDB → H2 hoặc PostgreSQL:** dùng công cụ được Sonatype hỗ trợ cho phiên bản nguồn; nhánh 3.70.x có các yêu cầu đặc biệt về Java và migrator. Trong một số lộ trình Community cũ, phải qua H2 trước khi có thể dùng PostgreSQL ở bản mới.
- **OrientDB 3.70.5 → self-hosted 3.90.2+ hoặc Sonatype Cloud:** Sonatype có **Instance Migrator** dành cho những lộ trình cụ thể. Đây là quy trình khác với Database Migrator.
- **H2 → PostgreSQL:** dùng **Database Migrator** phù hợp version đang chạy, không chỉ tạo database trống và trỏ Nexus đến đó.
- **PostgreSQL → H2:** có công cụ migration ở những tình huống được hỗ trợ, nhưng cần xét lại giới hạn H2 trước khi chọn đích; giảm khả năng chịu tải không phải phương án mặc định cho production.

**Lưu ý phiên bản 2026 đối với OCI:** tại thời điểm biên soạn, tài liệu migration của Sonatype ghi nhận lỗi đã biết khi dùng **Database Migrator 3.94.0–3.98.0** để chuyển H2 ↔ PostgreSQL trên instance có OCI repositories: một số bảng OCI có thể chuyển không đúng, dẫn đến lỗi pull HTTP 500 hoặc thiếu dữ liệu. Không dùng những bản migrator bị ảnh hưởng cho tình huống đó; hãy xác minh lại tình trạng lỗi, release đã sửa và hướng dẫn Sonatype trước khi thay đổi production.

### Quy trình migration mẫu ở mức vận hành

~~~mermaid
flowchart TD
    S["Inventory version, edition, DB, format, plugin"] --> K["Xác minh đường upgrade/migrator chính thức"]
    K --> B["Backup DB + blob store + config/secret có phối hợp"]
    B --> R["Diễn tập trên bản sao cách ly"]
    R --> T{"Kiểm thử Maven/npm/Docker, quyền, index có đạt?"}
    T -- "Không" --> F["Phân tích và chỉnh kế hoạch trên bản sao"]
    F --> R
    T -- "Có" --> P["Chốt downtime/change window hoặc quy trình cutover được hỗ trợ"]
    P --> X["Thực hiện migration theo đúng runbook/version"]
    X --> V["Kiểm tra hậu migration + post-migration tasks"]
    V --> C["Mở CI/CD theo mức kiểm soát và theo dõi"]
~~~

Trong mỗi thay đổi thật, kế hoạch cần có:

1. **Inventory:** số lượng repository hosted/proxy/group, format, blob store, component, phiên bản DB và các plugin/script custom.
2. **Ràng buộc:** backend/edition hỗ trợ, phiên bản Java, migrator, thời gian dự kiến, dung lượng RAM/disk cần cho migration.
3. **Backup:** DB, blob store, cấu hình cùng secret liên quan; ghi thời điểm và kiểm tra khôi phục được.
4. **Freeze phù hợp:** dừng hoặc kiểm soát ghi theo đúng tài liệu của từng công cụ; không tùy tiện chạy hai instance cùng sửa một DB/blob store.
5. **Migration:** chạy đúng phiên bản và chế độ; đọc log, kiểm tra lỗi bảng/asset/format. Không chỉnh tay schema để vượt lỗi mà không có quy trình được hỗ trợ.
6. **Post-migration:** chờ tác vụ xây dựng lại browse/search index và các task do phiên bản yêu cầu hoàn tất trước khi nâng cấp tiếp.
7. **Acceptance:** tải và đối chiếu checksum JAR/POM, npm tarball và Docker/OCI manifest/layer; thử publish/pull mới bằng CI/CD service accounts; kiểm tra group resolution, cleanup policy và quyền.
8. **Rollback/cutover:** giữ bản sao nguồn và kế hoạch quay lại được kiểm chứng; khi nguồn và đích phát sinh ghi khác nhau, không thể “đảo lại URL” mà coi dữ liệu giống nhau.

**Không xem bản backup DB là toàn bộ dữ liệu Nexus:** payload trong blob store phải hiện diện và nhất quán. Một test restore chỉ khởi động được UI nhưng không tải được artifact production vẫn là thất bại.

## 11. Case study: hai lần chọn DB và tác động tới CI/CD

Một đơn vị đang dùng Nexus Community Edition cho Java/npm. Sau sáu tháng, họ chuyển các pipeline lên Kubernetes và muốn thêm Docker hosted registry. Ban đầu Nexus cài mặc định bằng H2 trên một máy ảo, tất cả artifact quan trọng nằm trong file blob store.

### Phương án 1 — Mang nguyên H2 vào container

Nhóm đóng gói ứng dụng và mount data directory cũ vào pod. Dù pod có thể chạy được trong vài thử nghiệm, **yêu cầu hệ thống Sonatype hiện hành không hỗ trợ container-based deployment với H2**. Mô hình còn thiếu kế hoạch tách DB, xử lý I/O, backup và recovery. Không nên chọn làm kiến trúc production chỉ vì “trong lab chạy bình thường”.

### Phương án 2 — Chuyển sang PostgreSQL có kiểm soát

Nhóm xác nhận bản Nexus và edition hỗ trợ PostgreSQL, định nghĩa DB owner cùng <code>pg_trgm</code>, chọn dịch vụ PostgreSQL ở cùng region và chuẩn bị backup đầy đủ. Họ dựng bản sao cách ly, sử dụng migrator tương thích, kiểm tra Maven/npm và thực hiện Docker push/pull với checksum/digest. Sau khi các post-migration task hoàn tất, họ mới chuyển endpoint CI/CD sang instance mới.

**Kết quả mong muốn:** cùng các Maven coordinates và npm package vẫn tải được; Docker image đã phát hành giữ đúng manifest digest; role CI/CD tiếp tục có đúng quyền; backup mới có thể phục hồi cùng blob store.

Tuy nhiên, nhóm vẫn phải theo dõi **giới hạn Community Edition**: nếu lượng component hoặc request dự kiến tăng vượt mức được phép, việc chuyển DB chưa giải quyết vấn đề edition. Cần đánh giá kiến trúc và nâng edition theo chính sách sử dụng.

## 12. Ma trận chẩn đoán sau khi chọn hoặc đổi database

| Triệu chứng | Khả năng liên quan | Hướng điều tra |
|---|---|---|
| Nexus không khởi động sau đổi JDBC | DB chưa sẵn sàng, sai quyền/schema, lỗi kết nối hoặc migration chưa chạy | Kiểm tra startup log, loại DB thực, user owner, extension <code>pg_trgm</code> và lộ trình chính thức |
| UI mở nhưng tìm kiếm artifact thiếu kết quả | Index hoặc post-migration task chưa hoàn tất | Xem task log, trạng thái rebuild, kiểm tra asset qua endpoint đúng |
| Thấy component nhưng tải JAR/OCI layer lỗi | DB metadata tham chiếu blob thiếu hoặc storage đọc lỗi | Kiểm tra DB ↔ blob store, permissions, nội dung tải và checksum |
| CI tải dependency chậm khi DB chuyển cloud | Latency mạng, connection pool, query/index hoặc resource DB | Kiểm tra cùng region, metrics DB và response time theo endpoint |
| PostgreSQL báo thiếu extension hoặc lỗi schema | Owner/privilege, <code>pg_trgm</code>, search path hoặc DB version | Đối chiếu yêu cầu DB của release; không tự sửa schema ứng dụng |
| Snapshot DB khôi phục nhưng artifact không xuất hiện | Backup DB/blob lệch thời điểm hoặc thiếu file cấu hình | Restore bản sao có phối hợp, xác nhận metadata và payload |
| Database Migrator báo lỗi ở OCI | Known issue của version migrator hoặc format/plugin không tương thích | Kiểm tra release notes/known issues trước khi chạy lại |
| H2 vượt quy mô tải | Giới hạn H2 hoặc giới hạn edition, I/O và concurrency | Đo request/ngày, component; xem xét PostgreSQL và edition phù hợp |

Tránh phản ứng bằng cách xóa thư mục DB, chỉnh sửa tệp SQL nội bộ hoặc di chuyển thủ công payload blob. Những thao tác đó có thể làm mất khả năng rollback và khiến phân tích sự cố khó hơn.

## 13. Bài thực hành: lập biên bản lựa chọn DB

Giả sử bạn được giao thiết kế Nexus cho một đội có Maven, npm và Docker:

- Dự kiến chạy bằng Kubernetes và dùng PostgreSQL managed service.
- Kho đã có một lượng artifact nội bộ cần giữ để rollback.
- Tài khoản CI cần upload hosted, CD cần pull image, developer cần resolve dependency qua group.
- Tổ chức hiện có license Community và muốn xác định có cần nâng edition không.

Hãy tạo bản ghi quyết định kiến trúc (ADR) như ví dụ:

~~~yaml
decision: "Nexus Repository database backend"
date: "YYYY-MM-DD"
nexus:
  version: "VERSION_DA_XAC_NHAN"
  edition: "Community"
workload:
  deployment: "Kubernetes"
  estimated_components: "CAN_DO_DEM"
  estimated_requests_per_day: "CAN_DO_DEM"
database:
  selected: "PostgreSQL"
  postgres_major: "VERSION_DUOC_HO_TRO"
  region: "CUNG_REGION_VOI_NEXUS"
  owner_and_pg_trgm_checked: false
storage:
  blob_store: "KIEM_TRA_BACKEND"
  consistent_backup_tested: false
migration:
  required: true
  source_backend: "CAN_XAC_MINH"
  tool_and_version: "CAN_XAC_MINH"
validation:
  maven_download_checksum: "PENDING"
  npm_install: "PENDING"
  docker_pull_digest: "PENDING"
  ci_publish_permissions: "PENDING"
approval: "PENDING"
~~~

Đây là **bản ghi minh họa**, không phải cấu hình Nexus có thể triển khai. Các giá trị <code>PENDING</code> và <code>CAN_XAC_MINH</code> phải được điền từ quan sát thật. Không đánh dấu phê duyệt khi chưa kiểm tra tương thích, backup và các phép thử.

**Câu hỏi tự kiểm tra:**

1. Vì sao không thể chọn OrientDB cho Nexus 3.71 trở lên?
2. Mốc phiên bản nào mở PostgreSQL cho Community Edition?
3. H2 có thể phù hợp cho môi trường lab nhưng vì sao không nên mặc định dùng cho container production?
4. DB chứa byte JAR và Docker layer hay chỉ giữ thông tin giúp Nexus tìm nội dung?
5. Vì sao Pro dùng H2 vẫn chịu giới hạn kỹ thuật của H2, còn Community dùng PostgreSQL vẫn chịu giới hạn edition?
6. Tại sao không thể migration OrientDB chỉ bằng sửa JDBC URL?
7. Sau migration, vì sao phải kiểm tra checksum/digest và trạng thái tác vụ rebuild index?
8. Nếu PostgreSQL hoạt động nhưng blob store mất, Maven hoặc Docker client sẽ gặp vấn đề gì?

## 14. Checklist quyết định trước khi triển khai

- [ ] Đã xác nhận **version đầy đủ**, edition/license và tài liệu tương ứng.
- [ ] Đã phân biệt **H2/PostgreSQL/legacy OrientDB**, xác nhận backend thực tế.
- [ ] Đã kiểm tra **giới hạn workload H2** và **giới hạn sử dụng theo edition**.
- [ ] Mô hình máy đơn/container/HA phù hợp với backend được hỗ trợ.
- [ ] Nếu dùng PostgreSQL: version, owner, <code>pg_trgm</code>, độ trễ, security, connection pool và topology failover đã được xét.
- [ ] Nếu nâng cấp: migrator và lộ trình cho chính xác cặp phiên bản nguồn/đích đã được kiểm tra; known issue có liên quan được xử lý.
- [ ] Có bản backup **DB + blob store + cấu hình/secret** nhất quán, kèm bài diễn tập restore.
- [ ] Sau chuyển đổi, các thao tác Maven/npm/Docker và CI/CD đạt yêu cầu, checksum/digest khớp.
- [ ] Đã ghi quyết định, người phê duyệt, RPO/RTO và quy trình rollback.

Nguyên tắc cốt lõi: **version quyết định công nghệ nào được Nexus hỗ trợ, edition quyết định quyền sử dụng và giới hạn bổ sung, còn workload quyết định công nghệ nào phù hợp để vận hành.** Database chỉ là một phần của hệ thống lưu trữ; một Nexus đáng tin cậy cần dữ liệu metadata, blob payload và cấu hình được bảo vệ cùng nhau.

## 15. Tài liệu tham chiếu chính thức

Các trang Sonatype dưới đây cần được kiểm tra lại trước mỗi lần triển khai hoặc migration:

1. [Sonatype Nexus Repository System Requirements — Database Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): lựa chọn H2/PostgreSQL, giới hạn H2, yêu cầu DB và OrientDB legacy.
2. [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html): giới hạn Community, khác biệt khả năng của Pro/Pro+/Enterprise.
3. [Install Nexus Repository with a PostgreSQL Database](https://help.sonatype.com/en/install-nexus-repository-with-a-postgresql-database.html): owner, <code>pg_trgm</code>, cấu hình kết nối và cách xác định database mode.
4. [Upgrading to Nexus Repository 3.71.0 and Beyond](https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html): mốc OrientDB 3.70.x, chuyển sang H2/PostgreSQL và phiên bản Community được dùng PostgreSQL.
5. [Migrating to a New Database](https://help.sonatype.com/en/migrating-to-a-new-database.html): đường Database Migrator, điều kiện thực thi, post-migration tasks và known issues.
6. [Nexus Repository Database](https://help.sonatype.com/en/database-options.html): khác biệt backend, khuyến nghị sử dụng và ảnh hưởng tới plugin/backup.

Các đường dẫn là nguồn tham khảo cho việc học và lập kế hoạch, không thay cho release notes và support matrix của chính bản Nexus đang vận hành.
