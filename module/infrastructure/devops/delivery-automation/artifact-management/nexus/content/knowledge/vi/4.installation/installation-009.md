# Phân biệt môi trường thực hành với yêu cầu triển khai thực tế Sonatype Nexus Repository

## Mục tiêu bài học

Trong quá trình học **Sonatype Nexus Repository**, bạn có thể khởi chạy một container, mở giao diện web và tạo repository đầu tiên chỉ trong một buổi thực hành. Tuy nhiên, việc **cài đặt thành công** mới chứng minh phần mềm có thể chạy; nó chưa chứng minh hệ thống sẵn sàng làm kho artifact chung cho chuỗi build và phát hành của doanh nghiệp.

Bài học thuộc chương **Cài đặt** này giúp bạn:

1. Phân biệt mục tiêu, giả định và rủi ro giữa **lab/PoC (proof of concept)** với **production**.
2. Thiết kế môi trường thực hành đủ an toàn để học hosted, proxy, group repository, Maven, npm và Docker mà không nhầm cấu hình lab với cấu hình vận hành.
3. Chuyển yêu cầu nghiệp vụ thành các tiêu chí production về năng lực tải, dữ liệu bền vững, TLS, quyền truy cập, mạng, sao lưu và giám sát.
4. Biết vì sao công thức “chạy được trên localhost” chưa đủ để phục vụ CI/CD, triển khai release hoặc khôi phục sau sự cố.
5. Xây dựng kế hoạch thẩm định và chuyển giao môi trường Nexus từ thử nghiệm sang sử dụng thực tế.

> **Phạm vi kỹ thuật:** Ví dụ tập trung vào Nexus Repository 3 và mang tính kiến trúc. Tên tùy chọn UI, hệ lưu trữ, cơ sở dữ liệu, connector, API, khả năng HA và một số tính năng bảo mật phụ thuộc vào phiên bản, edition và giấy phép. Luôn đối chiếu tài liệu hỗ trợ của **phiên bản cụ thể** trước khi triển khai sản xuất.

## 1. Hai môi trường có câu hỏi thành công khác nhau

**Môi trường thực hành (lab)** đặt câu hỏi: *“Tôi có thể hiểu chức năng và thử thao tác trong phạm vi nhỏ không?”*

**Môi trường triển khai thực tế (production)** đặt câu hỏi: *“Dịch vụ có thể cung cấp artifact đúng, đủ, an toàn và phục hồi được cho các đội phát triển trong thời gian dài không?”*

Hai câu hỏi dẫn đến cách thiết kế khác nhau:

| Tiêu chí | Lab / máy cá nhân / PoC nhỏ | Production |
| --- | --- | --- |
| Mục tiêu | Học cài đặt và kiểm chứng chức năng | Cung cấp dịch vụ artifact có cam kết và chủ sở hữu |
| Người dùng | Một người hoặc nhóm thử nghiệm | Nhiều pipeline, developer, công cụ triển khai |
| Khả năng ngừng dịch vụ | Có thể dừng/xóa và làm lại | Có yêu cầu thời gian hoạt động, lịch bảo trì, xử lý sự cố |
| Dữ liệu | Package mẫu, có thể tạo lại | Binary release, thư viện nội bộ, image cần rollback |
| Máy chủ | Laptop, VM thử nghiệm hoặc container đơn | Host/container có tài nguyên, monitoring và vòng đời được quản lý |
| Lưu trữ | Docker volume hoặc thư mục thử nghiệm | Storage bền vững, định cỡ, cảnh báo và backup nhất quán |
| Endpoint | `http://127.0.0.1:8081` khi chỉ dùng cục bộ | Tên DNS, TLS, reverse proxy/ingress và endpoint registry đúng chuẩn |
| Tài khoản | Admin lab phục vụ khám phá, chỉ trên mạng riêng | Tài khoản cá nhân và dịch vụ, RBAC tối thiểu, secret được bảo vệ |
| Mạng | Ít thành phần, truy cập trực tiếp | Chính sách egress/ingress, proxy doanh nghiệp, DNS và firewall |
| Repository | Một vài kho mẫu | Quy ước rõ ràng theo định dạng, mục đích và lifecycle |
| CI/CD | Chạy một lệnh publish/pull thử | Pipeline tự động, quản lý credential, tính bất biến và provenance |
| Vận hành | Xem console log khi lỗi | Metrics, log tập trung, cảnh báo, runbook, nhân sự phụ trách |
| Backup | Có thể không cần nếu dữ liệu bỏ được | Có RPO/RTO, bản sao độc lập và bài kiểm tra restore |
| Nâng cấp | Thay image thử và tạo lại nếu cần | Kiểm thử tương thích, kế hoạch backup, bảo trì và khôi phục |
| Tiêu chí chấp nhận | Login được, tạo kho, tải package thử | Vượt bài kiểm tra chức năng, tải, bảo mật, sự cố và restore |

**Sai lầm phổ biến:** “Docker container chạy ổn hai ngày” không đồng nghĩa “dịch vụ đã sẵn sàng production”. Container chỉ là phương thức đóng gói/chạy ứng dụng; **tính bền vững của artifact phụ thuộc vào cả lớp lưu trữ, metadata/cơ sở dữ liệu, quy trình vận hành và khả năng khôi phục**.

## 2. Kiến trúc tối giản cho lab

Trong lab, mục đích là nhìn được luồng artifact đi qua Nexus:

```mermaid
flowchart LR
    U["Developer / terminal thử nghiệm"] -->|"localhost:8081"| NX["Nexus Repository lab"]
    CI["CI test hoặc công cụ Maven/npm"] --> NX
    NX --> VOL["Docker volume: dữ liệu Nexus"]
    NX -->|"proxy khi cần"| PUB["Nguồn package công khai"]
```

Bạn có thể dùng một máy và một container để:

- Tạo **Maven hosted** cho JAR/POM mẫu, **Maven proxy** đến repository công khai và **Maven group** gom các kho tương thích.
- Tạo **npm hosted/proxy/group** theo cách định dạng và phiên bản Nexus hỗ trợ; kiểm tra publish một package giả lập.
- Khảo sát **Docker hosted registry**, manifest, layer và tag với cấu hình endpoint phù hợp; Docker cần thiết lập registry endpoint/TLS khác Maven hoặc npm.
- Thử tài khoản được quyền đọc hoặc ghi, thấy tác dụng của privilege và repository role.
- Mô phỏng retention và quan sát kết quả theo phiên bản hỗ trợ, sử dụng dữ liệu không quan trọng.

Một môi trường học có thể bỏ qua một số thành phần của production như load balancer, cảnh báo 24/7 hoặc backup đa vùng **nếu dữ liệu thực hành có thể xóa và tạo lại**. Nhưng vẫn nên tạo thói quen tốt: không đặt mật khẩu thật trong file bài tập, không public port ra Internet và không lấy artifact thử làm bản phát hành chính thức.

### 2.1. Ví dụ chạy thử bằng Docker

Ví dụ sau dành cho **Docker Engine hoặc Docker Desktop đã hoạt động**. Chọn một tag image Nexus 3 **có thật và phù hợp** trong tài liệu/phân phối bạn sử dụng, rồi thay `TAG_DA_CHON` trước khi chạy:

```bash
docker volume create nexus-lab-data

docker run -d --name nexus-lab \
  --restart no \
  -p 127.0.0.1:8081:8081 \
  -v nexus-lab-data:/nexus-data \
  sonatype/nexus3:TAG_DA_CHON
```

Lệnh trình bày theo cú pháp shell Bash nhiều dòng. Với PowerShell trên Windows, gộp lệnh `docker run` thành **một dòng** hoặc dùng cú pháp xuống dòng của PowerShell; dấu gạch chéo ngược (backslash) cuối dòng ở trên không phải ký tự nối dòng PowerShell.

**Ý nghĩa từng lựa chọn:**

- `-p 127.0.0.1:8081:8081`: chỉ publish cổng giao diện HTTP qua loopback của máy chạy Docker cho lab. Không mở rộng port ra mạng doanh nghiệp/public nếu chưa bảo vệ kết nối.
- `-v nexus-lab-data:/nexus-data`: dùng Docker named volume để dữ liệu không tự mất ngay khi container bị xóa và tạo lại; **volume không phải backup**.
- `--restart no`: môi trường học không tự khởi động lại sau khi máy reboot; tùy nhu cầu lab có thể chọn khác.
- Tag image được chỉ rõ giúp ghi lại phiên bản bài thực hành. Tránh thói quen tùy tiện dùng `latest` khi muốn lặp lại kết quả.

Có thể kiểm tra tiến trình bằng:

```bash
docker ps --filter name=nexus-lab
docker logs --tail 100 nexus-lab
```

Sau khi Nexus sẵn sàng, truy cập `http://127.0.0.1:8081/` trên máy cục bộ. Thời gian khởi động phụ thuộc máy và cấu hình; việc container ở trạng thái `running` chưa chắc UI đã sẵn sàng. Nếu cần mật khẩu quản trị ban đầu cho Nexus 3, phiên bản tương ứng thường đặt tại `/nexus-data/admin.password`; có thể đọc **cục bộ** bằng:

```bash
docker exec nexus-lab cat /nexus-data/admin.password
```

Ngay sau đăng nhập đầu tiên, làm theo luồng thiết lập mật khẩu quản trị mới. **Không đưa mật khẩu ra ticket, log CI, bản ghi màn hình hoặc repository Git.** Tên file và wizard ban đầu có thể thay đổi theo phiên bản; nếu khác, xem hướng dẫn sản phẩm đúng phiên bản.

Khi không cần lab:

```bash
docker stop nexus-lab
docker rm nexus-lab
```

Hai lệnh này chỉ dừng và xóa container; named volume vẫn tồn tại. Việc xóa volume sẽ làm mất dữ liệu lab và phải được thực hiện có chủ đích nếu muốn dọn toàn bộ môi trường.

### 2.2. Lab cần có ranh giới

Không dùng dữ liệu phát hành thật hoặc token có quyền production để thử cấu hình. Nên:

- Dùng package/image mẫu, có thể tái tạo hoặc xóa.
- Giữ endpoint chỉ trên localhost, mạng lab hoặc VPN đã kiểm soát.
- Tạo tài khoản thử riêng với quyền vừa đủ; thử đăng nhập bằng cả tài khoản có quyền và không có quyền.
- Thử chức năng cache bằng dependency công khai theo chính sách của tổ chức; lab vẫn cần tuân thủ giới hạn truy cập upstream.
- Ghi lại lệnh, tag image, cấu hình repository, giả định mạng và kết quả bài thực hành để có thể tái tạo lab.

Nếu lab cần thử Docker Registry qua HTTP nội bộ, hiểu rằng client có thể yêu cầu cấu hình `insecure registries` riêng. **Đây chỉ là biện pháp thử trong mạng cô lập**; production nên dùng TLS và chain chứng chỉ đáng tin cậy. Không lan truyền cấu hình bỏ xác minh TLS vào workstation hoặc CI runner thật.

## 3. Kiến trúc production: thêm những thành phần nào?

Một kiến trúc production tham khảo:

```mermaid
flowchart TD
    DEV["Lập trình viên / CI / CD"]
    DNS["DNS: artifact.example.internal"]
    EDGE["Ingress / reverse proxy / TLS"]
    NEX["Nexus Repository"]
    META["Metadata / datastore theo phiên bản được hỗ trợ"]
    BLOB["Blob store bền vững"]
    UP["Nguồn upstream được phép truy cập"]
    OBS["Metrics, log, cảnh báo"]
    BAK["Backup nhất quán + restore test"]

    DEV --> DNS --> EDGE --> NEX
    NEX <--> META
    NEX <--> BLOB
    NEX -->|"Proxy theo chính sách"| UP
    NEX --> OBS
    META -. "phạm vi backup" .-> BAK
    BLOB -. "phạm vi backup" .-> BAK
```

Sơ đồ biểu diễn **vai trò logic**, không phải quy định một Nexus production luôn có datastore rời hoặc HA. Phương thức lưu metadata, backend blob store được hỗ trợ, số node và khả năng HA phụ thuộc phiên bản/edition. Không triển khai nhiều replica dùng chung storage rồi tự kết luận đã có HA; cần kiến trúc và điều kiện hỗ trợ chính thức.

### 3.1. DNS, TLS và reverse proxy

Trong lab, `localhost:8081` có thể đủ. Production cần tên miền dịch vụ ổn định, ví dụ `artifacts.internal.example`, chứng chỉ TLS hợp lệ và chính sách chuyển tiếp phù hợp.

Các câu hỏi phải trả lời:

1. Pipeline chạy từ đâu, qua những mạng nào, có cần truy cập từ nhiều khu vực/VPN không?
2. Ai quản lý DNS và gia hạn chứng chỉ? Nếu CA nội bộ, client/runners đã tin cậy CA đó chưa?
3. Reverse proxy truyền đúng host, scheme, path và các header cần thiết chưa? Có giới hạn upload hoặc timeout ảnh hưởng Docker image/layer lớn không?
4. Với Docker registry, endpoint, connector hoặc hostname được thiết lập như thế nào cho phiên bản Nexus đang dùng?
5. Có cho phép đăng nhập ẩn danh không? Nếu có, được giới hạn tới repository và tài nguyên nào?

**Ví dụ thực tế:** giao diện web Nexus mở được qua HTTPS, nhưng `docker push` thất bại vì endpoint registry không được reverse proxy chuyển đúng hoặc hạn mức kích thước request thấp. Thử UI thành công **không** chứng minh Maven, npm và Docker đều publish/pull được. Mỗi giao thức cần bài kiểm tra end-to-end riêng.

### 3.2. Tài nguyên tính toán và hiệu năng

Bản thực hành có thể hoạt động với vài pipeline giả lập, nhưng production cần dự báo tải đồng thời:

- Số developer/runner truy cập tại giờ cao điểm.
- Kích thước artifact và số lượt download/upload mỗi ngày.
- Số lượng kết nối song song khi nhiều Docker layer được tải cùng lúc.
- Đặc điểm blob store: băng thông, độ trễ, IOPS, quyền, giới hạn file/object.
- Bộ nhớ cho ứng dụng và runtime; CPU cho xử lý metadata, checksum, network.
- Vùng đệm cho tăng trưởng, tác vụ dọn dẹp, backup, bảo trì và đột biến tải.

Không có một con số CPU/RAM/disk áp dụng cho mọi phiên bản và mọi lưu lượng. Cần lấy **yêu cầu tối thiểu/khuyến nghị chính thức của phiên bản** làm điểm xuất phát, rồi đo với workload thực. Không sao chép thẳng tài nguyên trên laptop thành cấu hình production.

Một phương pháp đo: chọn 3 workload đại diện (Maven dependency nhiều gói, npm install có lockfile, Docker image nhiều layer), chạy ở mức tải thường và tải cao điểm, ghi lại `p95` thời gian tải, tỷ lệ lỗi, CPU, RAM, dung lượng và mức sử dụng I/O.

### 3.3. Lưu trữ bền vững và metadata

Artifact có giá trị khi cả **byte nội dung** lẫn **metadata/tham chiếu repository** được bảo toàn. Dữ liệu cần thiết để khôi phục phải được xác định theo kiến trúc và backend của phiên bản Nexus.

Trong lab, Docker named volume đủ cho việc đóng/mở container. Trong production, cần quyết định:

- Volume/disk/object storage được **phiên bản, edition và môi trường triển khai hỗ trợ**.
- Dung lượng hiện tại, tốc độ tăng trưởng, ngưỡng cảnh báo, headroom và kế hoạch mở rộng.
- Chính sách mã hóa dữ liệu tại nơi lưu và truyền tải, quyền truy cập storage.
- Cách sao lưu metadata/datastore và blob nhất quán; kiểm thử phục hồi chứ không chỉ copy tệp.
- Tương thích khi nâng cấp, migrate blob store hoặc datastore.

**Không** giả định mọi backend lưu trữ cloud/object storage hoặc cơ chế database đều được hỗ trợ bởi mọi edition. Không sửa file blob hay bản ghi datastore trực tiếp để “sửa nhanh”; dùng API, tác vụ quản trị và quy trình được hỗ trợ.

## 4. Sizing: từ bài thử một package đến dữ liệu nhiều tháng

Trong lab, bạn có thể publish một JAR 5 MB và một image 300 MB. Production phải tính cả **số artifact mới**, **dữ liệu tăng thực**, **thời gian lưu** và **dữ liệu cần giữ để rollback**.

Công thức dự báo ban đầu:

```text
Dung lượng artifact giữ lại ≈
  Số artifact mới/ngày
  × Dung lượng tăng thực trung bình/artifact
  × Số ngày giữ

Dung lượng chính cần dự trù ≈
  Dung lượng artifact giữ lại
  + metadata, dữ liệu tạm, log và phần tăng trưởng khác
  + headroom vận hành

Dung lượng backup = dự toán riêng theo lịch và thời gian lưu bản sao
```

**Ví dụ giả định để thực hành tính toán:**

Một hệ thống có 30 Docker image mới/ngày, mỗi image thêm trung bình 300 MB **dữ liệu vật lý mới** sau khi tính đến layer được chia sẻ. Giữ 30 ngày:

- Dữ liệu tăng/ngày: `30 × 300 MB = 9.000 MB` ≈ **9 GB**.
- Dữ liệu giữ lại: `9 GB × 30 = 270 GB`.
- Nếu dành 40% headroom cho dự đoán ban đầu: `270 GB × 1,4 = 378 GB` dung lượng dự trù **trước khi cộng các khoản ngoài giả định**, như metadata lớn, Docker image phụ trợ, cache proxy, Maven/npm và dữ liệu tạm.
- Backup và dung lượng bản sao phục hồi **chưa nằm trong 378 GB**.

Số trên chỉ là mô hình, không phải cấu hình do Sonatype khuyến nghị. Tổng kích thước các Docker image khác với dung lượng blob vật lý vì chia sẻ layer, deduplication và cách cleanup/compaction hoạt động. Ngược lại, xóa component ở tầng logic có thể chưa giải phóng đĩa ngay. Sau pilot, dùng số liệu **thực đo của blob store** để hiệu chỉnh.

### 4.1. Kịch bản tăng trưởng cần chuẩn bị

| Tình huống | Lab thường không lộ rõ | Production phải có |
| --- | --- | --- |
| 50 build đồng thời tải dependency | Một máy test luôn nhanh | Đo concurrent throughput và giới hạn kết nối |
| Image Docker nhiều GB | Image mẫu nhỏ | Giới hạn upload/download, timeout, băng thông và dung lượng |
| Giữ snapshot nhiều tháng | Chỉ vài phiên bản | Cleanup policy có điều kiện, tránh xóa release đang dùng |
| Proxy cache tăng liên tục | Vài dependency | Đo cache, retention và kích thước thực |
| Đĩa gần đầy | Xóa volume và làm lại | Cảnh báo trước ngưỡng, mở rộng và runbook khôi phục |

## 5. Bảo mật: mặc định lab và đường chuẩn production

### 5.1. Tài khoản, role và privilege

Trong lab, bạn có thể dùng admin để quan sát mọi menu và tạo repository. Trong production, **admin chỉ dành cho quản trị được kiểm soát**, không dùng làm credential cho Jenkins, GitLab CI, GitHub Actions hoặc runner bất kỳ.

Thiết kế quyền theo trách nhiệm:

| Vai trò | Ví dụ quyền cần thiết | Quyền nên loại bỏ |
| --- | --- | --- |
| Developer cài dependency | Đọc repository/group được phép | Publish, xóa, cấu hình hệ thống |
| CI publisher | Đọc dependency và ghi vào hosted đích | Admin, thay đổi quyền, xóa toàn bộ repository |
| Deployment agent | Chỉ đọc release/image được phê duyệt | Publish hoặc thay đổi bản phát hành |
| Nhân sự vận hành | Quản trị theo nhiệm vụ có phê duyệt | Dùng chung tài khoản cá nhân hoặc secret không kiểm soát |
| Automation dọn dẹp | Quyền giới hạn và tác vụ được kiểm soát | Truy cập kho và thành phần không liên quan |

Dùng tài khoản dịch vụ riêng cho mỗi luồng quan trọng, lưu secret trong secret manager hoặc cơ chế bí mật của CI, xoay vòng/thu hồi khi thay đổi nhân sự hoặc sự cố. Tích hợp SSO, cơ chế token, audit hoặc chính sách cấp quyền nâng cao cần xác minh theo tính năng phiên bản/edition.

### 5.2. Mã hóa, giới hạn truy cập và nguồn phụ thuộc

Production cần **TLS** cho truy cập của client và kết nối quan trọng; chứng chỉ phải được kiểm tra, gia hạn và tin cậy đúng cách. Không đưa cấu hình bỏ kiểm tra TLS từ lab sang production.

Với proxy repository, xác định upstream nào được phép dùng theo quy định tổ chức. Nexus proxy/cache không tự biến mọi dependency thành an toàn. Nếu có yêu cầu phân tích lỗ hổng, SBOM, ký artifact/image hoặc phê duyệt nguồn package, hãy thiết kế tích hợp với công cụ/phần sản phẩm phù hợp; **không tự giả định Nexus Repository cài mặc định đã cung cấp tất cả chức năng bảo mật chuỗi cung ứng**.

### 5.3. Phân tách môi trường

Tránh cho pipeline thử nghiệm có quyền ghi trực tiếp vào kho release chính thức. Một cách phân chia thường gặp:

- Repository cho **snapshot/thử nghiệm**, có retention ngắn và quyền publish dành cho job kiểm thử.
- Repository **release**, có quy định version bất biến và chỉ job release được publish.
- Endpoint **group đọc**, giúp Maven/npm client tải dependency từ nguồn được chấp thuận.
- Docker registry/repository tách theo mục đích nếu chính sách tổ chức và cơ chế định dạng cần như vậy.

Có thể phân tách bằng repository, quyền, môi trường hoặc instance độc lập tùy mức độ rủi ro. Một production instance không nhất thiết phải đồng thời chứa mọi môi trường kiểm thử; yêu cầu cách ly phải được quyết định có chủ đích.

## 6. Gắn Nexus với quy trình CI/CD thật

Một lần `mvn deploy` hoặc `npm publish` trong lab chỉ xác nhận kết nối cơ bản. Production phải trả lời: *ai* publish, *gói nào*, *từ commit và pipeline nào*, *có được kiểm thử không*, *làm sao phát hành và rollback cùng byte đó*?

Luồng tham khảo:

```mermaid
flowchart LR
    SRC["Commit được kiểm soát"] --> BUILD["CI build + test"]
    BUILD --> PKG["Đóng gói artifact"]
    PKG --> HOST["Nexus hosted: publish"]
    HOST --> VERIFY["Xác minh version/checksum/digest"]
    VERIFY --> STG["Triển khai staging"]
    STG --> APPROVE["Phê duyệt phát hành"]
    APPROVE --> PRD["Production pull cùng artifact"]
```

Yêu cầu thực tế:

1. **Publish đúng đích:** Job phát hành ghi vào hosted repository; client đọc dependency qua endpoint phù hợp, thường là group tương thích định dạng. Không cấu hình group như điểm upload mặc định khi cơ chế repository không hỗ trợ.
2. **Secret an toàn:** Credential được CI cung cấp tại runtime, mask log, giới hạn quyền, không nằm trong source hoặc Docker image.
3. **Version và provenance:** Ghi lại artifact name, version, checksum/digest, CI job, commit, người/luồng phê duyệt. Đối với Docker, ưu tiên triển khai theo digest khi cần cố định byte, vì tag có thể thay đổi.
4. **Release bất biến:** Chính sách ghi đè phải đáp ứng nhu cầu kiểm toán/rollback; phân biệt release với snapshot và tag thử nghiệm.
5. **Xử lý lỗi:** Khi Nexus timeout hoặc upload dở dang, job phải phát hiện lỗi, kiểm tra tình trạng artifact và retry an toàn. Không mặc định mọi request thất bại có nghĩa là chưa ghi dữ liệu.
6. **Quản lý phụ thuộc:** Lockfile npm, Maven version và base image digest cần được kiểm soát để build có thể lặp lại; một mình Nexus không đảm bảo tính tái lập.

### 6.1. Bộ bài kiểm tra end-to-end bắt buộc

| Thử nghiệm | Lab tối thiểu | Production chấp nhận |
| --- | --- | --- |
| Maven | Publish JAR/POM mẫu rồi pull lại | Build đa module của dự án thật từ runner thật, qua repo đúng quyền |
| npm | Publish/cài một package mẫu | Install theo lockfile, proxy metadata và tarball, auth/scoped package |
| Docker | Push/pull một image nhỏ | Push/pull image thật qua hostname/TLS, kiểm digest và layer lớn |
| Tài khoản đọc | Tải được artifact | Có thể đọc đúng scope; bị chặn publish/xóa |
| Tài khoản publish | Upload được artifact | Không thể đổi cấu hình, tạo role hoặc xóa ngoài phạm vi |
| Lỗi upstream | Quan sát proxy/cache | Test cache hit/miss và kỳ vọng khi nguồn công khai lỗi |
| Khôi phục | Có thể bỏ qua nếu dữ liệu lab vô giá trị | Restore một bản backup rồi xác minh tải artifact thật |

Không nhất thiết phải kiểm thử bằng mọi gói có trong hệ thống, nhưng phải dùng workload đại diện cho **mỗi định dạng** mà production sẽ hỗ trợ.

## 7. Backup, restore và điều kiện chấp nhận dữ liệu

Trong lab, named volume giữ dữ liệu qua vòng đời container nhưng **không bảo vệ được khi ổ đĩa hỏng, máy bị xóa, volume bị mất hoặc metadata không nhất quán**. Production cần bản sao phục hồi được.

Hai khái niệm để thiết kế:

- **RPO (Recovery Point Objective):** tối đa bao nhiêu dữ liệu có thể chấp nhận mất sau sự cố. Ví dụ RPO 4 giờ cho phép mất tối đa khoảng 4 giờ cập nhật theo mục tiêu đã thống nhất.
- **RTO (Recovery Time Objective):** tối đa bao lâu để khôi phục khả năng phục vụ sau sự cố. Ví dụ RTO 2 giờ là mục tiêu có thể download/publish theo phạm vi đã định trong vòng 2 giờ, không chỉ khởi động lại một process.

Ví dụ production chứa bản phát hành đã được duyệt phải có backup **bao gồm cả blob và metadata/datastore/cấu hình liên quan** theo phương án được hỗ trợ. Copy blob ở thời điểm A rồi copy metadata ở thời điểm B trong lúc pipeline vẫn publish có thể tạo trạng thái khôi phục không nhất quán.

Quy trình thực hành restore nên bao gồm:

1. Tạo artifact Maven, npm và Docker mẫu, lưu lại tọa độ phiên bản cùng checksum/digest.
2. Thực hiện backup theo quy trình hỗ trợ của phiên bản, backend và cơ sở dữ liệu.
3. Khôi phục ở môi trường **cách ly**, không ghi đè production đang chạy.
4. Kiểm tra repository, phân quyền, endpoint và download của cả ba định dạng.
5. Đối chiếu checksum/digest với danh sách đã lưu trước khi backup.
6. Đo thời gian khôi phục, lượng dữ liệu mất và đối chiếu RPO/RTO.
7. Ghi lại runbook, người phụ trách và cách ứng phó khi một thành phần backup lỗi.

**Chỉ có file backup** chưa đủ để tuyên bố an toàn. Cần restore thử để chắc chắn metadata vẫn liên kết đúng đến byte artifact, và quyền/cấu hình cũng được khôi phục như dự kiến.

### 7.1. Rủi ro tập trung

Khi tất cả runner dùng chung một endpoint Nexus, việc chuẩn hóa rất có giá trị, nhưng lỗi Nexus có thể ảnh hưởng đồng thời đến nhiều pipeline. Trong production phải xác định:

- Mức độ sẵn sàng và thời gian ngừng chấp nhận được.
- Cơ chế tự khởi động/giám sát và cảnh báo.
- Phương án backup/khôi phục hoặc kiến trúc HA chính thức nếu phiên bản/edition và nhu cầu hỗ trợ.
- Kế hoạch sửa sự cố khi registry không sẵn sàng: tạm hoãn deploy, chuyển lịch phát hành, quy trình rollback an toàn, tránh âm thầm đổi sang nguồn artifact thiếu kiểm soát.

Không coi một deployment có `replicas: 2` trong Kubernetes là giải pháp HA được hỗ trợ nếu datastore, blob store và cơ chế phối hợp node chưa được thiết kế đúng.

## 8. Giám sát, vận hành và nâng cấp

Môi trường lab thường chỉ xem `docker logs` khi trang web không mở. Production cần có observability và một nhóm chịu trách nhiệm xử lý sự cố.

| Đối tượng | Tín hiệu cần theo dõi | Hành động khi bất thường |
| --- | --- | --- |
| Endpoint và API | Tình trạng truy cập, lỗi 4xx/5xx, thời gian phản hồi | Phân biệt auth/network/repository/ứng dụng |
| Blob store | Dung lượng sử dụng, tăng trưởng, I/O lỗi hoặc độ trễ | Kiểm tra retention, mở rộng trước khi hết đĩa |
| Datastore/metadata | Sức khỏe backend và log lỗi | Phân tích ảnh hưởng đến phân giải/download |
| Proxy | Timeout upstream, cache miss, lỗi refresh metadata | Kiểm tra DNS, TLS, chính sách egress và upstream |
| CI/CD | Tỷ lệ job lỗi vì không pull/publish được | Khoanh vùng dịch vụ, điều chỉnh retry/backoff |
| Backup | Thành công/thất bại, tuổi bản backup, restore test | Cảnh báo khi mất khả năng phục hồi theo RPO/RTO |
| TLS và identity | Thời hạn chứng chỉ, xác thực bất thường | Gia hạn, xoay secret, kiểm tra quyền |

Định nghĩa người nhận cảnh báo, mức ưu tiên và runbook. Ví dụ: khi đĩa vượt ngưỡng cảnh báo đã xác định, người vận hành cần biết repository nào tăng nhanh, cleanup nào được phép chạy, backup gần nhất, dung lượng khả dụng và cách mở rộng storage; không tự xóa các file bên trong blob store.

### 8.1. Nâng cấp có kiểm soát

Các bước production cần có:

1. Theo dõi hỗ trợ hệ điều hành, Java/container image, datastore, blob store và tính năng đang sử dụng của **phiên bản Nexus mục tiêu**.
2. Thử nâng cấp trên staging dùng cấu hình và workload đại diện; kiểm tra plugin/integration nếu có.
3. Thực hiện backup và kiểm tra khả năng rollback theo quy trình chính thức trước cửa sổ bảo trì.
4. Công bố tác động đến CI/CD, lên lịch ngừng dịch vụ nếu cần và giám sát sau nâng cấp.
5. Xác minh chức năng Maven, npm, Docker, quyền, cleanup, backup và endpoint sau thay đổi.

Tránh tùy tiện “pull latest rồi restart” trong production; việc nâng cấp có thể liên quan migration metadata/datastore, thay đổi định dạng lưu trữ hoặc tương thích client. Không có bảo đảm rằng mọi bản nâng cấp đều có thể rollback chỉ bằng đổi tag image về phiên bản cũ.

## 9. Dự trù chi phí và quyết định mô hình triển khai

Chi phí production không chỉ là số tiền chạy một VM hoặc container:

```text
TCO ≈ Compute + Storage chính + Backup + Network
    + License/hỗ trợ nếu áp dụng
    + Nhân công thiết lập/bảo trì/on-call
    + Monitoring, nâng cấp, kiểm thử restore
    + Chi phí rủi ro ngừng dịch vụ
```

Khi xác định mô hình triển khai, cần xem xét:

- **Tự vận hành trên VM:** có thể phù hợp khi đội ngũ quản lý server/storage tốt và cần kiểm soát mạng; vẫn phải xử lý patch, backup và restore.
- **Tự vận hành bằng Docker/container:** tiện triển khai lặp lại, nhưng storage bền vững, DNS/TLS, lifecycle và datastore vẫn cần vận hành.
- **Triển khai trên Kubernetes:** hợp với tổ chức đã có vận hành K8s ổn định; phải thiết kế volume, ingress, monitoring và quá trình nâng cấp phù hợp. K8s không tự biến Nexus thành dịch vụ không cần quản trị.
- **Dịch vụ artifact registry managed thay thế:** cân nhắc khi phạm vi package và kiểm soát mạng phù hợp, chi phí/on-call tự vận hành Nexus cao hơn lợi ích.

Giấy phép, khả năng HA, hỗ trợ object storage và các tính năng doanh nghiệp có thể thay đổi theo edition/version. Vì thế, bản đề xuất production cần ghi rõ **phiên bản, edition, tính năng thực sự được cấp quyền sử dụng và điều kiện hỗ trợ**.

## 10. Ba tình huống chuyển từ lab sang thực tế

### Tình huống A — Nexus trên laptop của một developer

**Bối cảnh:** Một developer chạy Nexus trong Docker, tạo Maven hosted, upload một JAR và gửi URL `localhost:8081` cho đồng nghiệp.

**Đánh giá:** Bài học publish đã thành công, nhưng hostname `localhost` trên máy đồng nghiệp trỏ về chính máy đồng nghiệp. Máy chủ có thể tắt khi laptop sleep, port chỉ bind loopback, dữ liệu nằm trong Docker volume của một cá nhân, không có cam kết backup hoặc quyền quản trị.

**Hướng xử lý:** Giữ môi trường này là lab. Nếu muốn làm dịch vụ chung, chuyển sang host được quản trị, DNS/TLS phù hợp, thiết lập tài khoản và backup, rồi chạy kiểm thử từ runner thật. Không mở nhanh `0.0.0.0:8081` ra Internet để “chữa lỗi truy cập”.

### Tình huống B — Công ty cần registry Maven/npm/Docker cho 40 pipeline

**Bối cảnh:** Một PoC có thể publish package và push image Docker với lưu lượng thấp. Nhóm đề xuất đưa nguyên cấu hình PoC vào production.

**Đánh giá:** Chưa có bằng chứng về concurrent throughput, giới hạn image lớn, hiệu lực quyền theo từng nhóm, cấu hình reverse proxy/TLS hoặc ảnh hưởng khi upstream mất kết nối.

**Hướng xử lý:** Tạo staging đại diện với endpoint, identity và storage tương tự production; xây bộ tải đồng thời, đo chỉ số, thử push/pull Docker theo digest, npm lockfile và Maven releases. Chỉ chuyển khi đáp ứng SLO, backup/restore và tiêu chí bảo mật.

### Tình huống C — CI/CD phụ thuộc bản release để rollback

**Bối cảnh:** Công ty giữ image và JAR trong một Nexus duy nhất, release được tự dọn sau 14 ngày. Khi production gặp lỗi ở ngày 20, nhóm không kéo được bản đã kiểm thử.

**Đánh giá:** Hệ thống có thể vẫn “up” nhưng không đáp ứng yêu cầu kinh doanh về rollback. Vấn đề nằm ở lifecycle và retention.

**Hướng xử lý:** Lập danh mục artifact đang triển khai theo version/digest, đặt retention tối thiểu theo cửa sổ rollback, tách snapshot và release, làm backup phù hợp và diễn tập khôi phục. Test khả năng tải lại bản release cũ trước khi chấp nhận chính sách cleanup.

## 11. Kế hoạch thẩm định production theo từng cổng chất lượng

Chuyển từ lab sang production nên đi qua các bước có kết quả kiểm chứng:

### Cổng 1 — Xác nhận phạm vi và chủ sở hữu

Tài liệu phải ghi ai quản trị Nexus, nhóm nào cần Maven/npm/Docker, artifact nào là critical, yêu cầu lưu giữ, phân quyền, vị trí dữ liệu và người phê duyệt thay đổi. Không có owner rõ ràng thì không thể vận hành dịch vụ chung lâu dài.

### Cổng 2 — Chốt kiến trúc và cấu hình có thể tái tạo

Chọn phiên bản/edition, kiến trúc host, storage, datastore, TLS/DNS, chính sách network, IAM, quy ước repository và cách quản lý cấu hình. Lưu quy trình dựng hệ thống dưới dạng tài liệu hoặc công cụ hạ tầng phù hợp. Tách secret khỏi nội dung công khai.

### Cổng 3 — Chạy thử chức năng và quyền

Publish/pull ít nhất một artifact điển hình cho mỗi định dạng thực dùng. Xác minh job chỉ đọc không có quyền ghi/xóa; job publish không thể đổi cấu hình. Kiểm tra endpoint từ runner CI/CD ở đúng subnet/VPN.

### Cổng 4 — Thử tải và sự cố

Chạy lưu lượng ở mức bình thường và cao điểm dự kiến. Đo độ trễ, tỷ lệ lỗi, CPU, RAM, I/O và tốc độ tăng dung lượng. Thử tình huống upstream timeout, DNS/TLS có vấn đề, token hết hạn và dung lượng sắp đầy **trên staging**, bảo đảm hệ thống cảnh báo và có runbook phù hợp.

### Cổng 5 — Backup và phục hồi

Thực hiện restore trong môi trường cách ly bằng bản backup thật, đo RPO/RTO và đối chiếu artifact theo checksum/digest. Kiểm tra cả hosted release, metadata repository và cấu hình quyền cần thiết.

### Cổng 6 — Chuyển traffic và theo dõi

Nếu đang thay thế registry cũ, khảo sát artifact cần di chuyển, tương thích URL/format và cơ chế đồng bộ. Dùng kế hoạch cutover có mốc, người phụ trách, tiêu chí dừng, kế hoạch rollback. Sau chuyển, theo dõi mức lỗi CI/CD, download/upload, hoạt động proxy và tăng trưởng storage.

**Không tự coi pilot thành production chỉ vì đã đổi DNS hoặc mở cổng.** Việc chuyển trạng thái phải dựa trên kết quả của các cổng chất lượng phù hợp với mức độ quan trọng của dịch vụ.

## 12. Checklist trước khi đưa Nexus vào sử dụng chung

Dùng bảng sau làm checklist thẩm định. Các trạng thái “Đã đạt/Chưa đạt/Không áp dụng” cần có bằng chứng, ví dụ link biên bản test, dashboard hoặc runbook, thay vì đánh dấu theo cảm tính.

| Nhóm | Câu hỏi kiểm tra | Bằng chứng chấp nhận |
| --- | --- | --- |
| Phiên bản | Phiên bản/edition và khả năng hỗ trợ đã chốt? | Bản thiết kế ghi rõ version, tính năng và ràng buộc |
| Ownership | Có người trực, quy trình thay đổi và liên hệ sự cố? | Owner và runbook |
| Kết nối | DNS, TLS, CA trust, firewall/egress và reverse proxy đã kiểm tra? | Kiểm thử từ runner thực |
| Storage | Blob store và datastore được hỗ trợ, dung lượng có headroom? | Biểu đồ usage và kế hoạch mở rộng |
| Backup | Backup nhất quán có điểm khôi phục phù hợp? | Báo cáo backup và restore test |
| Recovery | Đạt RPO/RTO, tải lại release đã lưu? | Nhật ký diễn tập và checksum/digest |
| IAM | Quyền đọc/ghi/admin đúng nguyên tắc tối thiểu? | Kiểm thử quyền tích cực và tiêu cực |
| CI/CD | Maven/npm/Docker chạy end-to-end? | Job mẫu thành công ở đường mạng thật |
| Artifact | Có chính sách version, retention và rollback? | Policy và thử lấy lại bản cũ |
| Observability | Cảnh báo lỗi endpoint, lưu trữ, backup, TLS hoạt động? | Dashboard, alert và người nhận |
| Performance | Đạt ngưỡng latency/throughput của workload đại diện? | Kết quả load test |
| Vận hành | Có kế hoạch nâng cấp, backup trước thay đổi, xử lý sự cố? | Runbook và lịch bảo trì |

Một ví dụ tiêu chí chấp nhận được viết rõ là: **“Trong staging, restore backup gần nhất vào hệ thống cách ly rồi download được JAR phiên bản 1.4.0 và Docker image theo digest đã lưu; checksum/digest khớp và thời gian khôi phục trong ngưỡng RTO đã đặt.”** Tiêu chí này kiểm chứng kết quả thực tế tốt hơn câu “đã bật backup”.

## 13. Bài tập thực hành và câu hỏi tư duy

### Bài tập 1 — Phân loại môi trường

Một nhóm chạy Nexus trên VM, có DNS/TLS, tạo Maven hosted và chia quyền đọc/ghi. Chưa có backup, monitoring hoặc người chịu trách nhiệm sự cố. Đây đã là production chưa? Giải thích.

**Gợi ý đáp án:** Có một số thành phần gần production, nhưng chưa đáp ứng yêu cầu dữ liệu bền vững và vận hành. Chưa thể chấp nhận là dịch vụ artifact quan trọng nếu chưa có RPO/RTO, backup/restore, giám sát, quy trình xử lý sự cố và chủ sở hữu. Việc xác định đủ điều kiện còn phụ thuộc mức quan trọng của artifact và rủi ro được tổ chức chấp nhận.

### Bài tập 2 — Thiết kế test cho ba định dạng

Một tổ chức dùng Maven, npm và Docker trong CI/CD. Hãy lập mỗi định dạng ít nhất hai kiểm thử để chứng minh Nexus phục vụ được production.

**Gợi ý đáp án:**

- Maven: publish JAR/POM bằng tài khoản publisher; build từ runner chỉ có quyền đọc và resolve được đúng version.
- npm: publish package nội bộ; cài từ lockfile qua đúng registry endpoint, xác thực package scoped.
- Docker: push image có nhiều layer qua TLS; pull từ runner khác theo digest và xác minh digest/size.
- Cho cả ba: kiểm thử `401/403` hoặc lỗi quyền tương ứng khi tài khoản thiếu quyền, cùng khả năng phục hồi artifact đã backup.

### Bài tập 3 — Ước tính dung lượng

Từ công thức phần 4, giả sử có thêm 15 package Maven/ngày, mỗi gói tăng thật 20 MB, giữ 90 ngày. Tính lượng dữ liệu tăng của riêng nhóm Maven và chỉ ra ít nhất ba yếu tố chưa được tính trong kết quả.

**Đáp án tham khảo:** `15 × 20 MB × 90 = 27.000 MB` ≈ **27 GB** trước khi xét headroom. Chưa tính npm, Docker, proxy cache, metadata, log, dữ liệu tạm, bản sao backup và ảnh hưởng cleanup. Nếu cần quy hoạch lâu dài, đo dữ liệu thực theo ngày và dự báo tăng trưởng.

### Bài tập 4 — Xử lý yêu cầu “mở HTTP tạm”

Nhóm CI gặp lỗi push Docker qua Nexus và đề nghị tắt TLS, mở `8081` ra Internet để kịp phát hành. Bạn sẽ điều tra và xử lý thế nào?

**Gợi ý đáp án:** Ghi lại URL registry, Docker client error, chứng chỉ/CA trust, cấu hình reverse proxy hoặc connector, giới hạn request và mạng giữa runner với server. Kiểm tra với môi trường staging và endpoint HTTPS đúng thiết kế. Chỉ chỉnh phần cấu hình gây lỗi sau khi xác minh, giữ nguyên kiểm soát truy cập và TLS production. Nếu ảnh hưởng lịch phát hành, kích hoạt quy trình xử lý sự cố/điều chỉnh lịch đã thống nhất.

### Bài tập 5 — Chốt điều kiện go-live

Giả sử pilot đã pass publish/pull và load test, nhưng restore backup chưa thành công. Nhóm muốn go-live với release quan trọng. Nêu quyết định đề xuất và dữ liệu cần để đánh giá.

**Gợi ý đáp án:** Chưa có bằng chứng khôi phục artifact và metadata nên không đủ căn cứ để cam kết RPO/RTO cho release quan trọng. Cần xử lý nguyên nhân restore lỗi, diễn tập lại, xác minh checksum/digest và ghi nhận kết quả trước khi phê duyệt chuyển chính thức.

## 14. Tổng kết

**Lab giúp học chức năng; production phải duy trì một dịch vụ artifact tin cậy trong suốt vòng đời build và phát hành.** Điều khác biệt không chỉ nằm ở số CPU, RAM hoặc việc chạy bằng Docker hay Kubernetes. Nó nằm ở cách bảo vệ nội dung và metadata, xác thực người dùng, truy xuất phiên bản, kiểm soát mạng, xử lý tải thực, lưu giữ release và khôi phục sau sự cố.

Khi đánh giá Sonatype Nexus Repository cho hệ thống DevOps, hãy bắt đầu bằng workload và rủi ro thực tế, thử từng định dạng Maven/npm/Docker qua CI/CD, kiểm tra policy và quyền, rồi xác minh backup/restore bằng artifact có checksum hoặc digest đã biết. **Hệ thống sẵn sàng triển khai khi có bằng chứng đáp ứng các yêu cầu đã thống nhất, không chỉ khi trang quản trị mở được và một lệnh upload thử thành công.**
