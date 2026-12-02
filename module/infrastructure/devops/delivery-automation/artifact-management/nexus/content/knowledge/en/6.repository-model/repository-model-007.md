# Thiết kế kho theo nhóm phát triển, sản phẩm và mức tin cậy

## Mục tiêu bài học

Trong Sonatype Nexus Repository, tạo được một **hosted**, **proxy** hoặc **group repository** mới chỉ là bước kỹ thuật. Quyết định khó hơn là **nên có bao nhiêu kho, phân theo tiêu chí nào, ai được ghi và một package phải vượt qua điều kiện gì trước khi đội khác tin dùng**.

Bài học thuộc chương **Mô hình repository**, đặt trong bối cảnh vận hành Nexus cho Maven, npm, Docker/OCI và CI/CD. Sau khi học, bạn có thể:

- Phân biệt ba trục thiết kế: **nhóm phát triển**, **sản phẩm/vòng đời phát hành** và **mức tin cậy của artifact**.
- Chọn đúng ranh giới repository khi cần tách quyền truy cập, dữ liệu, chính sách lưu giữ, nguồn upstream và luồng phê duyệt.
- Vẽ sơ đồ hosted/proxy/group cho một tổ chức có nhiều nhóm; hiểu giới hạn của group trong kiểm soát an ninh.
- Thiết kế quy tắc đặt tên, ma trận quyền đọc/ghi/xóa, quy trình publish/promote, và kiểm soát dependency confusion.
- Đánh giá trade-off giữa ít kho dùng chung và nhiều kho tách biệt; xây kế hoạch vận hành, backup, audit và mở rộng mà không tạo gánh nặng quản trị quá mức.

> **Nguyên tắc cốt lõi:** Không có quy tắc “mỗi team một repository” áp dụng cho mọi tổ chức. Chỉ tạo ranh giới repository mới khi nó giải quyết một khác biệt thực sự về **quyền, chính sách, mức tin cậy, vòng đời dữ liệu, trách nhiệm vận hành hoặc định dạng**. Nếu không có khác biệt đó, ưu tiên tái sử dụng một endpoint đọc chung được quản lý rõ ràng.

## 1. Repository, artifact và ranh giới tin cậy

### 1.1. Ba kiểu repository là nền của thiết kế

| Kiểu repository | Nexus làm gì? | Khi nào dùng? |
|---|---|---|
| **Hosted** | Lưu các artifact do tổ chức hoặc bên được ủy quyền đẩy lên | JAR nội bộ, package npm riêng, Docker image đã build |
| **Proxy** | Truy cập một registry bên ngoài và cache nội dung/metadata theo chính sách | Maven Central, npm registry, container registry công cộng hoặc đối tác |
| **Group** | Tạo một endpoint **đọc** tổng hợp từ các repository cùng format được cấu hình làm thành viên | URL Maven chung cho CI; npm group chung; Docker group phục vụ pull |

Repository group **không phải** nơi chứa bản copy riêng của mọi gói member. Dữ liệu được lưu ở hosted/proxy; group cung cấp cơ chế resolve/tổng hợp. Thứ tự member có thể ảnh hưởng việc chọn gói khi nhiều nguồn chứa cùng một tọa độ hoặc tên phiên bản, nên phải xem thứ tự là một phần của chính sách thiết kế.

Đường **ghi artifact nội bộ** thường đi thẳng vào hosted. CI có credential publish cho hosted đích; developer và các pipeline khác chủ yếu lấy dependency qua group. Không mặc định group có thể nhận upload, vì hành vi triển khai qua group phụ thuộc định dạng, phiên bản và tính năng được cấp.

### 1.2. Mức tin cậy là thuộc tính của quy trình

“Có trong Nexus” không đồng nghĩa “đã an toàn”. Một gói có thể đến từ:

1. Registry công cộng chưa qua đánh giá.
2. Nguồn bên ngoài đã có kiểm tra chính sách, nhưng chưa được phê duyệt cho sản phẩm cụ thể.
3. CI nội bộ vừa build nhưng mới qua unit test, chưa được phép phát hành.
4. Artifact đã vượt test, scan, phê duyệt và được đánh dấu là bản release.
5. Artifact được đóng băng để audit/rollback, không cho phép ghi đè.

Do đó **trust level** cần được định nghĩa bằng **bằng chứng và điều kiện**: nguồn gốc, pipeline nào tạo, commit, checksum/digest, SBOM, chữ ký/attestation nếu có, kết quả scan, người phê duyệt và thời gian hiệu lực. Tên repository như `trusted` chỉ phản ánh **ý định phân loại**, không tự đảm bảo mọi nội dung đúng mức tin cậy.

Một hosted repository không tự động đáng tin hơn proxy: nếu mọi developer có quyền upload tùy ý, rủi ro của hosted có thể cao hơn một upstream được kiểm soát chặt.

## 2. Ba chiều phân chia repository

Thiết kế tốt bắt đầu từ **nhu cầu của người tiêu thụ** và **chính sách dữ liệu**, rồi mới đến cấu trúc tên.

### 2.1. Theo nhóm phát triển: xác định người sở hữu và phạm vi quyền

Ví dụ tổ chức có ba đội:

- **Platform**: vận hành Nexus, định nghĩa proxy được phép, group chung, role và backup.
- **Payments**: build các thư viện Java và dịch vụ thanh toán; publish bản nội bộ.
- **Analytics**: build service Node.js và container image; tiêu thụ thư viện dùng chung.

Lợi ích khi tách theo đội là dễ phân quyền publish, xem người chịu trách nhiệm, tính chi phí và cô lập lỗi cấu hình. Nhưng việc tạo **mỗi team một proxy Maven Central** có thể làm nhân bản cache, tăng lưu trữ và phức tạp quản lý credential/upstream; thường dùng **proxy nguồn ngoài do Platform quản lý** rồi thêm hosted phù hợp vào group của từng team.

Một team có thể sở hữu nhiều sản phẩm với lịch phát hành khác nhau. Khi đó nhóm phát triển **không phải** tiêu chí duy nhất để quyết định nơi lưu artifact.

### 2.2. Theo sản phẩm và môi trường: xác định người tiêu thụ và vòng đời

Các sản phẩm có thể khác nhau ở:

| Nhu cầu sản phẩm | Tác động tới thiết kế |
|---|---|
| Thư viện dùng chung cho nhiều nhóm | Hosted releases có quyền publish được giới hạn; nhiều group có thể đọc cùng kho |
| Thư viện thử nghiệm chỉ cho nhóm sở hữu | Hosted snapshot/preview riêng, retention ngắn, phạm vi read hạn chế |
| Sản phẩm yêu cầu kiểm toán cao | Release repository và chính sách bất biến, retention, audit riêng |
| Image production cần rollback lâu dài | Docker hosted release có lưu giữ và quyền xóa chặt |
| Sản phẩm demo tạo bản build liên tục | Repository cho artifact tạm, cleanup tích cực và không trộn release dài hạn |

**Environment không luôn cần một kho riêng.** Nếu staging và production chạy **cùng digest** của một image đã được phê duyệt, tách thêm bản sao theo từng môi trường có thể làm mất tính nhất quán. Chỉ tách repository theo môi trường khi thực sự cần ranh giới quyền, phân phối mạng, yêu cầu tuân thủ hoặc quy trình promotion. Có thể phân biệt môi trường ở **CD và quyền triển khai**, đồng thời giữ artifact nguồn bất biến trong một hosted release.

### 2.3. Theo mức tin cậy: xác định đường đi cho nội dung

Một mô hình điển hình:

| Mức | Ví dụ đầu vào | Điều kiện để sử dụng | Phạm vi truy cập |
|---|---|---|---|
| **L0 — Nguồn ngoài** | Package từ public registry/đối tác | Chưa có phê duyệt nội bộ | Chỉ qua proxy được quản lý; hạn chế bypass |
| **L1 — Dependency được phép tải** | Gói qua proxy có kiểm soát policy | Được phép theo policy intake ở phạm vi bảo vệ | Runner/dev có quyền đọc |
| **L2 — Build nội bộ tạm** | Snapshot, feature build, image thử nghiệm | Test cơ bản, định danh CI/commit | Nhóm sở hữu, QA được cấp quyền |
| **L3 — Release đã phê duyệt** | JAR/npm package/image đạt release gate | Test/scan/approval, version/digest ổn định | Consumer/CI/CD được cấp quyền đọc |
| **L4 — Bản cần lưu giữ đặc biệt** | Release chịu retention theo quy định | Quy trình kiểm soát thay đổi và truy xuất | Giới hạn quyền ghi/xóa, audit và bảo quản |

Đây là **mô hình thiết kế minh họa**, không phải cấp độ có sẵn trong Nexus. Nexus không cung cấp nút “đổi package từ L1 thành L3” cho mọi định dạng. Bước promotion phải được xây bằng **workflow và khả năng sản phẩm cụ thể**, bảo đảm nội dung/bằng chứng và quyền trước/sau khi chuyển trạng thái.

### Cách phân biệt ba chiều

- **Nhóm phát triển** trả lời: *Ai sở hữu package và được publish?*
- **Sản phẩm/vòng đời** trả lời: *Artifact được tiêu thụ ở đâu, giữ bao lâu, có được ghi đè hay xóa?*
- **Mức tin cậy** trả lời: *Gói đến từ đâu và đã vượt kiểm tra nào?*

Ba chiều có thể kết hợp. Ví dụ: **Payments** phát hành **payment-sdk** phiên bản **1.4.0** ở mức **L3** để cả Analytics đọc; trong khi snapshot của chính SDK ở **L2** chỉ cho Payments và CI tích hợp sử dụng.

## 3. Blueprint nhiều nhóm: dùng chung có kiểm soát

Giả sử tổ chức có các sản phẩm `payments`, `analytics` và `shared-libs`, dùng Maven, npm và Docker. Mục tiêu là một nguồn dependency ngoài được quản lý, mỗi sản phẩm có quyền publish riêng, và release được tiêu thụ ổn định.

~~~mermaid
flowchart LR
    subgraph External["Nguồn ngoài"]
        MC["Maven Central"]
        NP["npm public registry"]
        OCI["Container registry ngoài"]
    end
    subgraph Proxy["Nexus proxy — Platform sở hữu"]
        PM["maven-proxy-central"]
        PN["npm-proxy-public"]
        PD["docker-proxy-public"]
    end
    subgraph Hosted["Nexus hosted — team/release sở hữu"]
        RS["maven-shared-releases"]
        PS["maven-payments-snapshots"]
        PR["maven-payments-releases"]
        NR["npm-analytics-releases"]
        DR["docker-payments-releases"]
        DT["docker-payments-dev"]
    end
    subgraph Group["Nexus group — endpoint đọc"]
        GP["maven-payments-read"]
        GA["maven-analytics-read"]
        GN["npm-analytics-read"]
        GD["docker-payments-read"]
    end
    MC --> PM
    NP --> PN
    OCI --> PD
    RS --> GP
    RS --> GA
    PS --> GP
    PR --> GP
    PR --> GA
    PM --> GP
    PM --> GA
    NR --> GN
    PN --> GN
    DR --> GD
    PD --> GD
    CI1["CI Payments"] --> GP
    CI1 -->|"Publish theo quyền"| PS
    CI1 -->|"Publish sau gate"| PR
    CI1 -->|"Push image"| DT
    CI1 -->|"Release image"| DR
    CI2["CI Analytics"] --> GA
    CI2 --> GN
    CI2 -->|"Publish"| NR
    Deploy["CD / Runtime"] --> GD
~~~

*Sơ đồ chức năng, không thể hiện toàn bộ network/security path.* Các group có member cùng định dạng; **không trộn Maven/npm/Docker vào một Nexus group**. Mỗi nguồn proxy được dùng chung cho nhiều group khi phù hợp. Docker group dùng cho **pull**, còn Docker client phải **push** tới hosted endpoint được cấu hình TLS/registry connector đúng cách.

### Bảng repository mẫu

| Repository | Format/loại | Chủ sở hữu | Mục đích | Quyền chủ yếu |
|---|---|---|---|---|
| `maven-proxy-central` | Maven proxy | Platform | Cache upstream đã duyệt | Client đọc qua group; Platform quản trị |
| `maven-shared-releases` | Maven hosted | Shared libs | Thư viện ổn định liên nhóm | CI Shared publish; teams đọc |
| `maven-payments-snapshots` | Maven hosted | Payments | Snapshot phát triển | CI Payments publish; read hạn chế |
| `maven-payments-releases` | Maven hosted | Payments | JAR phát hành của Payments | CI release publish; consumers đọc |
| `maven-payments-read` | Maven group | Platform + Payments | Endpoint đọc của CI Payments | CI Payments read |
| `maven-analytics-read` | Maven group | Platform + Analytics | Endpoint đọc thư viện được phép | CI Analytics read |
| `npm-proxy-public` | npm proxy | Platform | Cache package ngoài | Read qua group |
| `npm-analytics-releases` | npm hosted | Analytics | Package npm nội bộ | CI release Analytics publish |
| `npm-analytics-read` | npm group | Platform + Analytics | Đọc npm public và nội bộ | CI Analytics read |
| `docker-proxy-public` | Docker proxy | Platform | Proxy image ngoài | Docker group read |
| `docker-payments-dev` | Docker hosted | Payments | Image phát triển, giữ ngắn | CI integration push |
| `docker-payments-releases` | Docker hosted | Payments | Image dùng staging/production | CI release push; CD read |
| `docker-payments-read` | Docker group | Platform + Payments | Endpoint pull image đã duyệt | CD/runtime read |

Tên trên chỉ là **ví dụ naming**, không phải Nexus tự tạo. Nếu cần nhiều sản phẩm, xây cấu trúc và tự động hóa quản lý theo tiêu chí nhất quán. Một số format và edition có chức năng hoặc giới hạn riêng; thử nghiệm tính tương thích với version Nexus thực tế trước khi triển khai rộng.

### Không phải team nào cũng cần một group riêng

Một group `maven-company-read` có thể đủ cho mọi nhóm nếu tất cả được phép tải cùng một tập thư viện. Chỉ tạo `maven-payments-read` và `maven-analytics-read` khi tập member, thứ tự tin cậy, chính sách hay quyền đọc thực sự khác. **Tách group nhưng vẫn gắn cùng mọi member và cùng quyền** ít đem lại lợi ích, lại gây khó khăn cho bảo trì.

## 4. Quy trình quyết định tạo kho mới

Trước khi thêm hosted/proxy/group, đi qua sáu câu hỏi:

1. **Khác format?** Maven, npm và Docker không được dùng chung một repository thực; cần repository theo format.
2. **Khác quyền ghi/xóa hoặc người sở hữu?** Nếu hai nhóm có ranh giới permission/approval khác nhau, tách hosted là lựa chọn thường hợp lý.
3. **Khác lifecycle/retention?** Snapshot 7–30 ngày và release nhiều năm thường nên tách để tránh cleanup nhầm.
4. **Khác mức tin cậy/nguồn upstream?** Tách proxy hoặc đường tiêu thụ nếu một nhóm được phép truy cập nguồn mà nhóm khác không được phép; cần xác minh khả năng thi hành policy.
5. **Khác khả năng khôi phục/phân vùng lỗi?** Dữ liệu lớn, SLA, vị trí blob store hay yêu cầu lưu giữ đặc biệt có thể biện minh cho kho riêng.
6. **Khác tên nhưng chính sách giống nhau?** Cân nhắc dùng chung kho hiện hữu, phân biệt tọa độ package/namespace và phân quyền cụ thể nếu khả thi.

~~~mermaid
flowchart TD
    Start["Cần nguồn artifact mới"] --> Format{"Format đã có nguồn phù hợp?"}
    Format -->|Không| Create["Tạo repository theo format"]
    Format -->|Có| Policy{"Khác owner, quyền, retention, trust hoặc upstream?"}
    Policy -->|Có| Boundary["Thiết kế ranh giới repository hoặc policy riêng"]
    Policy -->|Không| Reuse["Tái sử dụng repository hiện có"]
    Create --> Read{"Có cần endpoint đọc kết hợp?"}
    Boundary --> Read
    Reuse --> Read
    Read -->|Có| Group["Cấu hình group cùng format, thứ tự member"]
    Read -->|Không| Direct["Sử dụng endpoint read phù hợp"]
    Group --> Validate["Test auth, resolve, publish, cleanup, failure"]
    Direct --> Validate
~~~

**Đặc biệt:** Tên path/namespace không phải lúc nào cũng thay được ranh giới repository. Nếu một format hoặc phiên bản Nexus chỉ hỗ trợ privilege theo repository, hai team dùng chung hosted có thể cùng thấy/sửa dữ liệu nếu cấp quyền quá rộng. Nếu quyền theo path có sẵn và đáp ứng chính sách, cần kiểm thử kỹ với từng format, API và endpoint; không tự giả định các quyền hoạt động giống nhau cho Maven, npm và Docker.

## 5. Đặt tên và quản lý danh mục repository

### 5.1. Quy ước tên có thể đoán được

Một cách đặt tên tham khảo:

~~~text
<format>-<scope>-<purpose>[-<lifecycle>]

maven-proxy-central
maven-shared-releases
maven-payments-snapshots
maven-payments-releases
maven-payments-read
npm-analytics-releases
npm-analytics-read
docker-payments-dev
docker-payments-releases
docker-payments-read
~~~

Đây là **quy ước nội bộ**, không phải cú pháp bắt buộc của Nexus. Bạn có thể thay đổi thứ tự phần tên nếu tổ chức đã có naming thống nhất, nhưng nên tránh tên khó phân biệt như `repo1`, `new-public`, `prod-final2`.

Mỗi repository nên có bản ghi cấu hình tối thiểu:

| Trường | Ví dụ |
|---|---|
| `repositoryName` | `maven-payments-releases` |
| `format/type` | Maven / hosted |
| `owner / backupOwner` | Payments / Platform |
| `purpose` | Release JAR sản phẩm Payments |
| `trustLevel` | L3 — release có gate |
| `readers / publishers / admins` | Group consumer / release service account / Platform |
| `writePolicy` | Không ghi đè phiên bản đã phát hành |
| `retention` | Giữ theo yêu cầu rollback/kiểm toán |
| `blobStore` | Theo chính sách dung lượng/backup do Platform quản lý |
| `upstream/memberOrder` | Không áp dụng cho hosted; với group/proxy phải ghi rõ |
| `CI/CD references` | Các pipeline/runner đang dùng endpoint |
| `audit/expiry/reviewDate` | Lần rà soát cuối và owner phê duyệt |

Đặc biệt cần lưu **các client đang dùng URL** trước khi đổi tên/xóa kho. Tên repository thường xuất hiện trực tiếp trong Maven settings, `.npmrc`, pipeline env và tài liệu deploy; đổi tên vội có thể làm nhiều build thất bại.

### 5.2. Tổ chức theo cấu hình quản lý

Nếu dùng API, Terraform/provider hoặc script nội bộ để tạo repository, mọi thay đổi phải đi qua review, có kiểm tra idempotency và phân biệt quyền quản trị với quyền CI publish. Không cho pipeline ứng dụng tự ý tạo/xóa proxy/group production.

Nên quản lý phiên bản cấu hình repository, group membership, role, cleanup policy và mapping blob store như **infrastructure configuration**. Giữ bí mật/token bên ngoài kho mã nguồn; gắn owner cho từng thay đổi. Thử trên môi trường staging khi đổi nhóm member hoặc chính sách cleanup vì thay đổi này có thể ảnh hưởng resolution hoặc xóa artifact.

## 6. Ma trận quyền theo vai trò và mức tin cậy

Một mô hình permission mẫu:

| Vai trò | Proxy/group đọc | Dev/snapshot hosted | Release hosted | Cấu hình repo/group | Xóa artifact |
|---|---|---|---|---|---|
| Developer | Đọc nguồn được phép | Đọc trong phạm vi đội | Đọc release được phép | Không | Không |
| CI pull request | Đọc tối thiểu | Thường chỉ đọc | Chỉ đọc | Không | Không |
| CI nhánh tích hợp | Đọc | Publish snapshot của **chính team** | Không | Không | Không |
| CI release từ tag được bảo vệ | Đọc | Theo nhu cầu | Publish **đúng hosted đích** | Không | Không |
| CD / Runtime | Đọc artifact đã phê duyệt | Thường không | Chỉ đọc theo version/digest | Không | Không |
| Security reviewer | Đọc phục vụ review | Đọc theo nhiệm vụ | Đọc/audit | Đề xuất thay đổi | Chỉ theo quy trình |
| Platform admin | Quản trị khi cần | Quản trị khi cần | Quản trị khi cần | Có | Chỉ qua change có kiểm soát |

Bảng là chính sách tham khảo. Trong Nexus, cần cấu hình role và privilege cho **đúng repository và action**; quyền `browse` và `read` không phải lúc nào cũng đồng nghĩa với quyền `add`, `edit`, `delete`. CI phải cấp credential theo ngữ cảnh job: pull request từ fork hoặc mã chưa tin cậy không được nhận token release.

Với Docker, token cần được Docker client gửi đến registry endpoint đúng host/port; TLS, auth realm, connector/reverse proxy và chính sách mạng phải nhất quán. Với npm, giới hạn registry và token scope theo endpoint; với Maven, `server.id` trong `settings.xml` phải khớp định danh publish. Không dùng admin user để “kiểm thử cho tiện” rồi kết luận pipeline có quyền.

### Mẫu phân quyền theo hành động

~~~text
PR job:
  read: group hợp lệ theo dự án
  write: không cấp
  admin: không cấp

Integration job:
  read: group theo dự án
  write: hosted snapshot/dev của chính dự án
  admin: không cấp

Protected release job:
  read: group theo dự án
  write: hosted release được phê duyệt
  delete/edit release cũ: không cấp
  admin: không cấp

Platform maintenance:
  quản trị repository, policy và backup theo quyền riêng
  hoạt động phá hủy cần audit/change approval
~~~

## 7. Sắp xếp group và chống dependency confusion

### 7.1. Trùng tên gói giữa nội bộ và public

Giả sử công ty có gói Maven nội bộ `com.example.billing:client:1.2.0`, hoặc npm package `@company/cli`. Nếu nhóm dùng một group kết hợp hosted và proxy, cần thiết kế rõ **gói cùng tọa độ có thể xuất hiện ở hơn một nguồn**.

- Dùng namespace/groupId/npm scope do tổ chức kiểm soát; hạn chế tên trùng package public.
- Kiểm tra member của group và **thứ tự resolution** theo đúng format và phiên bản Nexus; ưu tiên nguồn được cho phép, đánh giá trường hợp metadata/version conflicts.
- Cân nhắc tách endpoint cho dependency public và gói nội bộ có yêu cầu bảo mật cao; không tùy tiện gộp nguồn đối tác chưa đánh giá vào group production.
- Nếu dùng Repository Firewall/policy intake, đảm bảo proxy nằm trong phạm vi bảo vệ và không có đường direct public bypass; group và firewall **không thay thế nhau**.
- Đặt quy tắc phê duyệt khi thêm upstream hoặc đổi thứ tự member; các thay đổi này có thể làm build resolve ra nội dung khác dù POM/lockfile không đổi.

**Ví dụ rủi ro:** Một npm package tên không có scope trùng với package nội bộ; nhóm thêm proxy public vào group và không kiểm tra thứ tự member. Trên một số trường hợp resolution, client có thể lấy phiên bản ngoài mong muốn. Biện pháp tốt hơn là dùng npm scope nội bộ, xác minh nguồn và khóa phiên bản, đồng thời kiểm thử resolution bằng chính credential và client thực tế.

### 7.2. Nguồn “đã cache” vẫn cần kiểm soát

Cache không phải dấu chứng nhận. Proxy có thể chứa package trước khi xuất hiện cảnh báo bảo mật mới. Quy trình bảo mật nên xác định:

1. Ai phê duyệt registry upstream và tính hợp lệ của TLS.
2. Ai cập nhật policy hoặc nguồn dữ liệu lỗ hổng/malware.
3. Có khả năng **block/quarantine** lúc tải hay không, tùy edition/tích hợp thực tế.
4. Khi package đã cache bị phát hiện rủi ro, làm thế nào xác định consumer, chặn tiếp và xử lý ngoại lệ.
5. Khi update version để khắc phục, làm sao tạo PR/commit và kiểm thử trước khi cấp lại quyền phát hành.

Nếu tổ chức yêu cầu cách ly gói chưa phê duyệt, đừng chỉ tạo hosted có tên `quarantine` rồi coi như đã có enforcement. Cần thiết kế **luồng nhận/gắn nhãn, quyền, policy engine, phê duyệt, thao tác chuyển và kiểm toán** rõ ràng. Khả năng move/copy/promote artifact phụ thuộc định dạng, plugin và phiên bản Nexus; verify cách thực hiện trước khi đưa vào runbook.

## 8. Thiết kế vòng đời release và kiểm soát xóa dữ liệu

### 8.1. Snapshot, candidate và release có mục đích khác nhau

| Giai đoạn | Ví dụ | Người tạo | Chính sách |
|---|---|---|---|
| Snapshot/dev | Maven `1.4.0-SNAPSHOT`, image `dev-build-123` | CI tích hợp | Retention ngắn, có cleanup và cho phép cập nhật theo policy |
| Release candidate | `1.4.0-rc.2`, image có digest riêng | CI release candidate | Giữ đủ thời gian QA/approval; hạn chế sửa |
| Stable release | `1.4.0`, image digest đã phê duyệt | CI release đã đạt gate | Không ghi đè artifact; retention phục vụ rollback |
| Archive/regulated | Phiên bản đã triển khai và cần lưu lâu | Release/Platform | Quy trình đặc biệt trước khi xóa, backup/audit |

Với Maven, **release repository** và **snapshot repository** thường được cấu hình policy/version phù hợp. Với npm, version và dist-tag là hai khái niệm khác nhau: dist-tag như `latest` có thể thay đổi, còn version package nên được quản lý theo chính sách phát hành; người dùng cần kiểm soát cách resolve. Với Docker, tag có thể bị cập nhật để trỏ đến digest khác; deployment production nên pin **digest** để chắc chắn lấy đúng nội dung đã test.

### 8.2. Promotion không có nghĩa build lại

~~~mermaid
flowchart LR
    Commit["Commit đã chọn"] --> Build["CI tạo artifact một lần"]
    Build --> Test["Test + scan + SBOM/provenance"]
    Test --> Gate{"Gate đạt?"}
    Gate -->|Không| Reject["Giữ ở dev/candidate, xử lý lỗi"]
    Gate -->|Có| Release["Publish/Promote tới release hosted"]
    Release --> Stage["Deploy staging bằng version/digest"]
    Stage --> Approve{"Approval production?"}
    Approve -->|Có| Prod["Deploy production cùng artifact"]
    Approve -->|Không| Pause["Tạm dừng release"]
~~~

Đây là **luồng logic**: với từng format, bước publish/promote có thể dùng chức năng Nexus được hỗ trợ hoặc upload từ artifact build đã được lưu, có xác minh checksum/digest. Mục tiêu là **build once, deploy many** khi phù hợp. Nếu CI chạy lại build ở bước “release”, output có thể khác vì dependency, toolchain hoặc timestamp thay đổi.

Promotion từ L2 lên L3 phải có bằng chứng đạt gate; không chỉ đổi tên file hoặc đẩy trực tiếp từ máy người dùng. Trong trường hợp artifact đang được tải bởi runtime, quá trình cleanup/promotion cũng phải bảo đảm URL/phiên bản ổn định cho các consumer.

### 8.3. Retention phải được thiết kế cùng rollback

Đội sản phẩm quyết định cần giữ bao nhiêu phiên bản để rollback, phục vụ khách hàng đang chạy bản cũ hoặc nghĩa vụ kiểm toán. Đội Platform chuyển điều kiện này thành cleanup policy, blob store quota và quy trình compaction/backup phù hợp.

Ví dụ: Payments giữ snapshot 14 ngày; image dev 21 ngày; release production giữ ít nhất 12 tháng hoặc theo quy định nội bộ; mọi release còn được triển khai hoặc dùng để rollback phải được bảo vệ khỏi cleanup. Các con số này là **ví dụ giả định**, cần điều chỉnh theo SLA và pháp lý thực tế.

Với Docker, xóa tag/manifest và thu hồi dung lượng blob có thể không đồng thời; backend có thể cần quy trình cleanup/compact theo khả năng phiên bản. Không đo thành công chỉ bằng việc một tên artifact biến mất khỏi UI.

## 9. Cô lập dữ liệu, lưu trữ và tác động vận hành

### 9.1. Repository riêng chưa chắc đã cô lập vật lý

Hai hosted repository có thể dùng **cùng blob store** hoặc chung database/instance. Khi một repository tăng dữ liệu, bị lỗi storage hoặc vượt quota, các repository còn lại vẫn có thể bị ảnh hưởng. Phân quyền và cleanup ở mức repository **không tự tạo sự tách biệt về fault domain**.

Nếu yêu cầu cô lập dữ liệu nghiêm ngặt, hãy xem cả:

- Blob store, dung lượng, quota, mã hóa và yêu cầu backup/restore.
- Database, cluster, node/instance, storage backend và giới hạn HA của edition.
- Ingress/registry connector, SSO/RBAC, mạng giữa các tenant và hệ thống CI.
- Vùng địa lý, dữ liệu phải ở lại khu vực nào, phân quyền vận hành và khả năng audit.
- Tác động của backup/restore toàn instance tới các sản phẩm khác.

Một repo riêng có thể đủ để tách **quyền publish**. Nhưng nếu hai đơn vị phải độc lập hoàn toàn về dữ liệu, downtime, quản trị và tuân thủ, có thể cần **instance/cluster** riêng; giải pháp đó tăng chi phí và phải được đánh giá kiến trúc.

### 9.2. Sizing và nguồn lưu trữ

Tổng dung lượng không chỉ tính số artifact tự publish:

~~~text
Dung lượng gần đúng =
    hosted artifacts + metadata
  + proxy cache + metadata
  + Docker layers / manifest
  + chi phí lưu trữ, lịch sử/xóa mềm tùy backend
  + khoảng trống tăng trưởng và vận hành
~~~

Đây là mô hình **ước lượng** chứ không thay chỉ số thực tế từ Nexus/blob storage. Docker layers có thể dùng chung hoặc trùng lặp theo cơ chế backend; cache phụ thuộc workload/upstream. Đo từ dung lượng thật, tốc độ tăng mỗi tuần, request/ngày, tần suất cache miss và dung lượng backup.

Nexus Community Edition còn có giới hạn sử dụng sản phẩm theo chính sách Sonatype; một mô hình tạo nhiều repo không giúp vượt các hạn mức ở cấp instance. Nếu số lượng component/request tăng nhanh hoặc cần HA, SSO, policy nâng cao, phải đánh giá edition/kiến trúc và hợp đồng trước khi mở rộng.

## 10. Chuyển đổi từ mô hình phẳng sang mô hình có kiểm soát

Giả sử tổ chức hiện có **một repository Maven hosted** tên `maven-internal`, tất cả CI được quyền publish, snapshot và release lẫn nhau. Khi có thêm sản phẩm và yêu cầu audit, muốn chuyển sang hosted riêng theo sản phẩm/vòng đời.

Một lộ trình an toàn:

1. **Inventory:** liệt kê repository, group/member, upstream, số component, CI job, role/token, những consumer đang trỏ trực tiếp URL, bản release còn dùng cho rollback.
2. **Phân loại:** gắn owner, product, lifecycle và trust policy cho các tập artifact; khoanh vùng các package không có provenance rõ.
3. **Thiết kế đích:** tạo hosted release/snapshot cần thiết, proxy dùng chung và group tương ứng; ghi rõ permission, retention, blob store, nguồn upstream và thứ tự member.
4. **Thử trên môi trường không production:** kiểm tra Maven/npm/Docker resolve và publish bằng tài khoản thực tế; thử trường hợp trùng version, 401/403/404, upstream unavailable và cleanup.
5. **Cấu hình CI/CD mới:** thay endpoint đọc từng dự án có kế hoạch; job publish chuyển sang hosted mới với token tối thiểu. Giữ đường đọc cũ trong giai đoạn chuyển tiếp khi cần, tránh phá vỡ build đang phụ thuộc.
6. **Chuyển artifact đã phê duyệt:** dùng phương thức migration/copy/republish được Sonatype hỗ trợ theo format, xác nhận checksum/digest, metadata và lịch sử cần lưu. Không giả định kéo file blob thủ công sang backend mới là một phép di chuyển hợp lệ.
7. **Quan sát song song:** theo dõi resolver, CI errors, request, cache hit/miss và tỷ lệ người dùng chuyển endpoint; xác minh bản production có thể pull theo digest/version.
8. **Khóa và nghỉ hưu nguồn cũ:** hạn chế quyền ghi ở kho cũ, truyền thông thời điểm ngừng endpoint, kiểm tra không còn consumer, sau đó xóa theo change có backup/rollback và approval.

### Ví dụ minh họa thay endpoint Maven

~~~xml
<!-- Trong ~/.m2/settings.xml của CI Payments: chỉ dùng group được duyệt -->
<settings>
  <mirrors>
    <mirror>
      <id>nexus-payments-read</id>
      <mirrorOf>external:*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-payments-read/</url>
    </mirror>
  </mirrors>
</settings>
~~~

Đường ghi `distributionManagement` trong POM hoặc config của release tool cần trỏ tới **hosted đích** tương ứng, và credential được cấp qua CI secret store. Đừng bật quyền `add/edit/delete` toàn bộ các hosted chỉ để migration nhanh; dùng danh tính migration riêng, có thời hạn và log.

## 11. Kiểm thử thiết kế trước khi áp dụng production

Một bản thiết kế repository đạt yêu cầu khi chứng minh bằng kiểm thử **đường đọc, đường ghi, đường chặn và đường khôi phục**.

| Bài thử | Cách tiến hành | Kết quả cần đạt |
|---|---|---|
| Đọc thư viện dùng chung | CI Analytics resolve JAR shared qua group | Lấy đúng version, không cần token publish |
| Tách quyền ghi giữa team | CI Analytics cố publish vào hosted Payments | Nhận `403` hoặc bị từ chối theo chính sách |
| Publish snapshot | CI Payments tích hợp publish snapshot của mình | Thành công; artifact không xuất hiện ở đường release bị hạn chế |
| Publish release được phép | CI release từ protected tag push JAR/image | Đúng hosted, ghi nhận commit/version/checksum/digest |
| Ngăn ghi đè | Thử publish lại cùng version release theo policy | Bị từ chối hoặc xử lý đúng chính sách bất biến đã thống nhất |
| Resolve khi có tên trùng | Cho package nội bộ và ngoài có cùng tên trong môi trường test | Gói được chọn theo chính sách nguồn, cảnh báo/điều tra khi không như dự kiến |
| Không được bypass upstream | Runner thử truy cập registry ngoài ngoài endpoint được phép | Bị chặn bởi policy mạng/quy trình tương ứng |
| Cleanup an toàn | Chạy thử policy trong kho test, giữ lại bản đang triển khai | Artifact cần rollback còn nguyên, dữ liệu thử nghiệm dọn đúng lịch |
| Restore | Khôi phục dữ liệu thử nghiệm có metadata và blob | Artifact có thể đọc, checksum/digest còn khớp |
| Sự cố proxy | Giả lập upstream mất kết nối | Hiểu rõ hành vi cache-hit/miss, retry và cảnh báo đúng owner |

Test bằng **service account và client thực tế**. Một lần upload bằng admin trong UI không chứng minh runner release có thể upload. Một lần download từ máy developer có cache local không chứng minh group Nexus hoạt động.

### Các chỉ số theo dõi

- Số repository/group và **owner còn hiệu lực**; repository không có owner là rủi ro vận hành.
- Dung lượng hosted/proxy, tốc độ tăng và số artifact có khả năng bị cleanup.
- HTTP `401/403/404/5xx`, latency và cache miss theo format, team hoặc endpoint.
- Số release có checksum/digest, kết quả gate, và tỷ lệ triển khai dùng digest/version ổn định.
- Số lần thay đổi group member/upstream và sự cố sai nguồn dependency.
- Kết quả backup/restore và thời gian khôi phục theo nhu cầu thực tế.

## 12. Sai lầm thiết kế thường gặp

**Sai lầm 1 — Mỗi team có một bản sao của mọi proxy công cộng.** Điều này có thể tạo nhiều cache trùng lặp và nhiều nơi cần cập nhật upstream credential. Chỉ tách proxy khi cần khác chính sách, access boundary hoặc fault isolation đã được chứng minh.

**Sai lầm 2 — Đặt tên `trusted` rồi cho mọi người publish.** Độ tin cậy phải dựa trên nguồn gốc, quyền, policy và bằng chứng; hosted name là nhãn quản trị.

**Sai lầm 3 — Dùng group làm điểm ghi mặc định.** Kiểu sử dụng phổ biến và dễ kiểm soát là group phục vụ read, hosted nhận publish. Kiểm tra tính năng cụ thể nếu dự định deploy qua group.

**Sai lầm 4 — Coi mọi khác biệt môi trường là một kho copy artifact.** Staging và production nên dùng cùng binary/digest đã phê duyệt khi mục tiêu là build once, deploy many; CD và quyền triển khai có thể cung cấp ranh giới cần thiết.

**Sai lầm 5 — Cho CI quyền xóa release vì tiện cleanup.** Chính sách retention và phê duyệt xóa phải thuộc owner phù hợp. Một secret bị lộ trong job build không được phép xóa toàn bộ lịch sử artifact.

**Sai lầm 6 — Chỉ backup file trên disk mà bỏ metadata.** Nexus quản lý liên kết metadata và blob; backup/restore phải nhất quán theo tài liệu chính thức và được diễn tập, không chỉ sao chép tùy tiện khi app đang ghi.

**Sai lầm 7 — Thay group member mà không kiểm tra resolver.** Khi trùng tên hoặc phiên bản, thứ tự và dữ liệu metadata có thể thay đổi artifact được chọn; review và integration test phải bao phủ resolution.

## 13. Bài tập thực hành: thiết kế repository cho ba nhóm

### Đề bài

Công ty có:

- **Platform:** quản trị Nexus, upstream registry và backup.
- **Core Libraries:** xuất bản Maven JAR dùng chung, cần giữ release 18 tháng.
- **Payments:** tiêu thụ JAR chung, build một JAR nội bộ và một Docker image; snapshot giữ 14 ngày, image release giữ ít nhất 12 tháng.
- **Analytics:** sử dụng npm package public, phát hành một package npm riêng; chỉ muốn đọc thư viện Core đã phê duyệt.
- Chính sách: Pull request chỉ được đọc. Chỉ CI protected release mới được publish bản release; mọi dependency ngoài phải đi qua Nexus; không triển khai image từ tag thay đổi ngoài kiểm soát.

**Yêu cầu học viên:**

1. Đề xuất danh sách hosted/proxy/group cho Maven, npm và Docker; với mỗi kho ghi format, type, owner, trust level, retention và nhóm người tiêu thụ.
2. Vẽ đường đọc của Payments và Analytics; tách đường publish của Core, Payments và Analytics.
3. Lập ma trận role: PR runner, integration runner, release runner, CD runtime và Platform admin.
4. Mô tả quy trình từ Maven snapshot đến release; từ Docker image ở dev đến production với cùng digest đã phê duyệt.
5. Giải quyết tình huống package nội bộ trùng tọa độ với gói được proxy từ public; nêu cách xác minh Nexus/client không chọn nhầm nguồn.
6. Nêu cách kiểm thử khi proxy upstream mất kết nối, hosted bị read-only, token publish bị thu hồi và cleanup xóa nhầm bản cần rollback.
7. Đánh giá có cần tách instance/cluster riêng cho Payments không; giải thích dựa trên SLA, data isolation, ngân sách và giới hạn của blob store chung.

### Đáp án định hướng

Một lời giải khả thi dùng **một proxy cho từng upstream/format** do Platform quản lý, hosted releases/snapshots riêng khi policy khác nhau, group theo nhu cầu người tiêu thụ và role chỉ ghi vào hosted phù hợp. Core Libraries publish bằng CI riêng; Payments/Analytics có quyền **đọc** release Core nhưng không có quyền ghi. Dev snapshot và stable release dùng retention/immutability khác nhau. CD lấy Docker image qua digest đã được ghi nhận và test. Group phải được thiết kế member/order có chủ đích, khóa nguồn dependency và hạn chế đường public bypass. Tách instance chỉ khi cần isolation lớn hơn mức repository/blob store/RBAC cung cấp.

## Tài liệu tham khảo

- [Sonatype Nexus Repository — tài liệu chính thức](https://help.sonatype.com/en/sonatype-nexus-repository.html): repository management, hosted/proxy/group, quyền và vận hành.
- [Sonatype — Repository Management](https://help.sonatype.com/en/repository-management.html): khái niệm quản lý repository, format và thành phần cấu hình.
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): local/remote repository, snapshot và releases.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): mirror và server credentials.
- [npm — Configuring npm](https://docs.npmjs.com/cli/v10/using-npm/config): registry và cách client đọc cấu hình.
- [Docker — Image digests](https://docs.docker.com/dhi/core-concepts/digests/): lý do nên pin image theo digest.
- [SLSA — Supply-chain Levels for Software Artifacts](https://slsa.dev/): nguyên tắc provenance và độ tin cậy của artifact.
