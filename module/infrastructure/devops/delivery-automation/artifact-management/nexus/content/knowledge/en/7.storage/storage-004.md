# Đánh giá blob store dạng tệp và lưu trữ đối tượng theo khả năng hỗ trợ trong Sonatype Nexus Repository

## Mục tiêu bài học

Trong **Sonatype Nexus Repository**, lựa chọn backend lưu trữ cho artifact ảnh hưởng trực tiếp đến tốc độ tải package, khả năng mở rộng, chi phí, bảo vệ dữ liệu và cách khôi phục sau sự cố. Một môi trường học có thể đặt toàn bộ dữ liệu trên một ổ đĩa; khi Nexus phục vụ hàng chục pipeline Maven, npm và Docker, quyết định này cần được kiểm chứng với yêu cầu và **khả năng hỗ trợ thực tế của phiên bản, edition, cấu hình triển khai**.

Sau bài học thuộc chương **Lưu trữ**, người học có thể:

1. Phân biệt **blob store dạng tệp** (file-based) với **blob store lưu trữ đối tượng** (object storage), và phân biệt cả hai với metadata/datastore của Nexus.
2. Lập bảng đánh giá tính khả dụng và điều kiện hỗ trợ của từng backend trước khi chọn kiến trúc.
3. So sánh độ trễ I/O, throughput, khả năng mở rộng, giới hạn mạng, chi phí, backup/restore và yêu cầu vận hành.
4. Tính dung lượng và chi phí sơ bộ từ Maven, npm, Docker, proxy cache, retention và workload CI/CD.
5. Phát hiện các bẫy: dùng backend chưa được hỗ trợ, trực tiếp sửa blob, bucket lifecycle xóa dữ liệu ngoài Nexus, backup blob và metadata không nhất quán, hoặc nhầm object storage với HA.
6. Thiết kế pilot và lộ trình chuyển đổi backend an toàn, có kiểm tra checksum/digest và khả năng khôi phục.

> **Phạm vi:** Nexus Repository có nhiều phiên bản, edition và thay đổi về backend được hỗ trợ theo thời gian. Bài học đưa ra **khung đánh giá và cách kiểm chứng**, không tuyên bố mọi cài đặt đều có sẵn S3, mọi dịch vụ “S3-compatible” đều được hỗ trợ hoặc mọi phương án chuyển đổi blob store đều thực hiện trực tuyến. Trước khi cấu hình, cần đối chiếu đúng tài liệu của **phiên bản, edition và kiến trúc triển khai đang sử dụng**.

## 1. Đặt blob store đúng chỗ trong kiến trúc Nexus

Artifact repository cần bảo quản hai nhóm dữ liệu có liên quan:

- **Nội dung byte (blob):** JAR, WAR, tarball npm, Docker manifest, config/layer, POM hoặc các asset khác được Nexus quản lý.
- **Metadata và cấu hình:** repository, component, asset, đường dẫn, version, checksum, tham chiếu đến blob, trạng thái, quyền, chính sách và các dữ liệu quản trị cần thiết.

**Blob store** là nơi Nexus đặt nội dung của các asset theo cơ chế lưu trữ được hỗ trợ. **Datastore/metadata** xác định asset nào thuộc repository nào, có tên/đường dẫn gì và trỏ đến nội dung nào. Cấu trúc datastore, các thành phần cần backup và quan hệ lưu trữ phụ thuộc phiên bản Nexus.

```mermaid
flowchart LR
    CI["Maven / npm / Docker client"]
    API["Nexus: endpoint repository, quyền và logic định dạng"]
    META["Metadata / datastore được hỗ trợ"]
    BS["Blob store được cấu hình"]
    FILE["Backend dạng tệp"]
    OBJ["Backend đối tượng, nếu được hỗ trợ"]

    CI <--> API
    API <--> META
    API <--> BS
    BS --> FILE
    BS --> OBJ
```

*Sơ đồ thể hiện hai phương án backend để so sánh, không gợi ý một blob store luôn ghi đồng thời sang cả hai. Mô hình thực tế còn tùy repository, chính sách blob store và phiên bản sản phẩm.*

Ví dụ:

```text
Yêu cầu Maven:
org/example/payment/2.1.0/payment-2.1.0.jar

Thông tin logic cần để trả lời:
repository -> asset path/version -> tham chiếu blob -> byte JAR

Yêu cầu Docker:
registry.example/team/api@sha256:<manifest-digest>

Thông tin logic/giao thức:
image/manifest -> config + layer digests -> các blob cần đọc
```

**Hệ quả quan trọng:** Chỉ có file/blob chưa chắc phục hồi được repository, và chỉ có metadata mà thiếu nội dung thì client vẫn không tải được artifact. Quyết định backend không được tách khỏi thiết kế backup nhất quán cả hai phần.

## 2. Blob store dạng tệp là gì?

Blob store dạng tệp (file-based blob store) sử dụng filesystem mà Nexus nhìn thấy để lưu nội dung và dữ liệu quản lý blob. Tùy cách triển khai, filesystem này có thể nằm trên ổ đĩa của VM, volume gắn vào host hoặc lớp lưu trữ được mount theo cấu hình **được nhà cung cấp hỗ trợ**.

Trong lab, một Docker named volume gắn vào thư mục dữ liệu Nexus là ví dụ dễ hiểu. Trong production, cần xem xét riêng loại volume, tính bền vững, filesystem, quyền sở hữu, dung lượng, độ trễ, IOPS và cơ chế snapshot/backup.

### 2.1. Những lợi thế thường gặp

- **Đơn giản để bắt đầu:** dễ quan sát dung lượng, mount point, quyền file, cảnh báo ổ đĩa và quy trình vận hành quen thuộc.
- **Đường truy cập ngắn:** dữ liệu có thể đọc qua filesystem của host; với storage hiệu năng phù hợp và thiết lập đúng, độ trễ truy cập có thể thấp.
- **Dễ dựng lab:** một máy/VM hoặc container có volume riêng đủ để thực hành Maven hosted, npm hosted, Docker registry và các proxy/group.
- **Có thể đo bằng công cụ hệ điều hành:** ví dụ `df`, theo dõi I/O và tình trạng filesystem, nhưng không được sửa trực tiếp cấu trúc blob do Nexus quản lý.

### 2.2. Những giới hạn cần đánh giá

- **Dung lượng hữu hạn theo volume:** cần kế hoạch mở rộng trước khi đĩa đầy; nhiều package snapshot hoặc Docker layer có thể làm tăng dữ liệu nhanh.
- **Độ tin cậy phụ thuộc hạ tầng:** ổ đĩa, host, vùng lưu trữ và khả năng truy cập volume có thể thành điểm lỗi.
- **Tính di động không tự có:** chuyển máy hoặc chuyển data directory đòi hỏi phương án migration/restore đúng phiên bản; copy file đang thay đổi liên tục có thể không nhất quán.
- **Khả năng truy cập đồng thời:** không được tự kết luận nhiều Nexus node có thể dùng chung một filesystem chỉ vì mount được vào các node. Phải tuân theo kiến trúc HA, datastore và backend được hỗ trợ.
- **Chi phí vận hành:** cần theo dõi dung lượng, IOPS, snapshot, backup, khôi phục, mở rộng và an toàn quyền truy cập.

> **Lưu ý về NFS hoặc shared filesystem:** Việc một thư mục mạng có thể mount thành công không đủ chứng minh nó được Nexus hỗ trợ cho blob store và mô hình triển khai cụ thể. Yêu cầu về filesystem, locking, HA và hiệu năng phải được xác minh trong tài liệu tương ứng. Không chọn backend chỉ dựa trên khả năng mount của hệ điều hành.

## 3. Blob store dạng đối tượng là gì?

**Object storage** quản lý dữ liệu theo đối tượng, thường thông qua API của dịch vụ lưu trữ đối tượng. Một phương án điển hình trong hệ sinh thái cloud là **Amazon S3** khi phiên bản/edition Nexus cụ thể hỗ trợ và thỏa điều kiện cấu hình. Nhà cung cấp còn có thể công bố các backend hoặc cách kết nối khác; phải kiểm chứng thay vì suy từ tên công nghệ.

Khác với filesystem truyền thống, dịch vụ object storage thường có cách tính phí và đặc tính I/O gắn với **dung lượng, số request, truyền dữ liệu, vị trí vùng và mức dịch vụ**.

### 3.1. Giá trị tiềm năng

- **Khả năng mở rộng dung lượng của dịch vụ:** giảm công việc quản trị một volume cố định khi số artifact tăng.
- **Khả năng bền vững theo dịch vụ/kiến trúc:** một số nhà cung cấp có cơ chế sao chép hoặc bảo vệ nội bộ; mức bảo đảm thật sự thuộc loại dịch vụ, region và cấu hình đã chọn.
- **Tích hợp quản trị cloud:** IAM, mã hóa, giám sát request, chính sách truy cập bucket và cơ chế backup có thể phù hợp hạ tầng hiện tại.
- **Tách vòng đời compute và dữ liệu:** dễ lập kế hoạch thay node ứng dụng khi backend hỗ trợ cách vận hành này; điều đó chưa đồng nghĩa có HA.

### 3.2. Đánh đổi và rủi ro

- **Phụ thuộc vào mạng/API:** một lần đọc/ghi có thể chịu thêm network hop, DNS, TLS, giới hạn request, timeout hoặc lỗi dịch vụ.
- **Phí truy cập và truyền dữ liệu:** lưu nhiều blob nhỏ với request dày có thể khiến chi phí tăng dù tổng dung lượng không lớn.
- **Khu vực dữ liệu:** bucket/region xa runner hoặc Nexus có thể tăng latency và chi phí egress/cross-region.
- **Quyền bucket/IAM phức tạp:** chính sách quá rộng gây rủi ro; chính sách quá hẹp gây lỗi ghi/đọc hoặc cleanup.
- **Các chức năng của dịch vụ có thể xung đột với Nexus:** lifecycle rule tự xóa object, archival class hoặc replication bất cẩn có thể làm Nexus tham chiếu đến byte không còn truy cập được.
- **Tính tương thích không mặc định:** “S3-compatible” chỉ mô tả một tập giao thức tương đồng; phiên bản, API behavior và hỗ trợ chính thức đối với Nexus có thể khác.

Object storage **không tự biến Nexus thành dịch vụ HA**. Nếu datastore hoặc ứng dụng Nexus chỉ có một điểm lỗi, việc chuyển blob sang S3 vẫn để lại điểm lỗi đó.

## 4. Khả năng hỗ trợ là cổng quyết định đầu tiên

Trước khi tranh luận backend nào rẻ hoặc nhanh hơn, phải xác định **backend nào được phép dùng trong triển khai hiện tại**. Tài liệu hỗ trợ sản phẩm là điều kiện đầu vào, không phải chi tiết kiểm tra sau cùng.

### 4.1. Ma trận xác minh bắt buộc

| Câu hỏi | File-based | Object storage |
| --- | --- | --- |
| Phiên bản Nexus hiện chạy | Xác nhận yêu cầu filesystem/data directory | Xác nhận backend cụ thể hiện được hỗ trợ |
| Edition, giấy phép | Xác nhận điều kiện cấu hình và hỗ trợ | Xác nhận điều kiện bản quyền/tính năng, nếu áp dụng |
| Hệ điều hành/container/VM/Kubernetes | Kiểm tra mount, quyền, volume và giới hạn được hỗ trợ | Kiểm tra cấu hình credential, network, endpoint và runtime |
| Datastore/metadata | Xác nhận kiến trúc backup/restore phù hợp | Phải bảo vệ cùng metadata; object store không thay datastore |
| Kiểu storage | Xác nhận local/block/shared filesystem có được hỗ trợ | Xác nhận S3 hoặc backend khác **theo tên** và API/version |
| HA hoặc nhiều node | Chỉ dùng topology filesystem đã được hỗ trợ | Chỉ dùng topology ứng dụng + datastore + blob được hỗ trợ |
| Tính năng backup/migration | Cách snapshot/backup và restore phù hợp | Cách backup, object versioning, replication và restore phù hợp |
| Chính sách vận hành | Dung lượng/IOPS/quyền file | IAM/KMS, bucket policy, object lifecycle, phí request/egress |
| Giới hạn và lưu ý phiên bản | Filesystem, capacity, upgrade | Region, API, compatibility, migration và maintenance |

**Ví dụ cách ghi kết quả thẩm định:**

```text
Phiên bản Nexus:            <version chính xác>
Edition / license:          <edition hiện có>
Kiểu repository:            Maven hosted, npm proxy, Docker hosted...
Ứng viên backend A:         File-based trên volume được hỗ trợ
Ứng viên backend B:         <dịch vụ object storage cụ thể>
Nguồn tài liệu xác nhận:    <tài liệu chính thức đúng version>
Điều kiện / hạn chế:        <liệt kê chính xác>
Trạng thái:                 SUPPORTED / NOT SUPPORTED / UNVERIFIED
Người xác nhận:             <platform owner>
Ngày xác nhận:              <ngày đánh giá>
```

Không ghi “SUPPORTED” chỉ vì UI hiển thị tùy chọn hoặc có người đăng một cách cấu hình trên diễn đàn. Nếu một backend chỉ được hỗ trợ ở phiên bản/edition khác, cần đánh giá nâng cấp/giấy phép hoặc chọn phương án khác có hỗ trợ.

### 4.2. Các kết luận không nên suy đoán

- “Nexus hỗ trợ S3” **không suy ra** mọi dịch vụ tự nhận tương thích S3, mọi object storage khác, mọi bucket class hoặc mọi cấu hình endpoint đều được hỗ trợ.
- “Có bucket versioning” **không suy ra** đã có backup nhất quán metadata–blob.
- “Cloud lưu nhiều bản sao” **không suy ra** đáp ứng RPO/RTO đã cam kết hoặc khôi phục được khi xóa nhầm dữ liệu ở mức ứng dụng.
- “Container chạy trên Kubernetes” **không suy ra** đồng thời có multi-node Nexus HA.
- “Nexus đang lưu blob ở ổ đĩa” **không suy ra** có thể copy các file blob vào bucket rồi đổi endpoint ngay mà không cần quy trình migration hỗ trợ.

Với hệ thống phải tuân thủ yêu cầu vị trí dữ liệu hoặc hỗ trợ doanh nghiệp, hãy lưu bằng chứng xác nhận trong hồ sơ kiến trúc trước khi triển khai.

## 5. So sánh file-based và object storage theo tiêu chí vận hành

| Tiêu chí | File-based blob store | Object storage được hỗ trợ |
| --- | --- | --- |
| Cấp phát | Chọn volume/filesystem và mở rộng theo hạ tầng | Chọn bucket/dịch vụ, region, cấu hình truy cập |
| Đường I/O | Qua filesystem/Nexus host hoặc mount được hỗ trợ | Qua network/API và tầng dịch vụ đối tượng |
| Độ trễ | Phụ thuộc ổ đĩa, IOPS, filesystem, vị trí host | Phụ thuộc mạng, kích thước object, request latency, region |
| Dung lượng | Hữu hạn theo quota/volume; mở rộng có thao tác | Dịch vụ thường linh hoạt hơn, vẫn có quota/chính sách |
| Giám sát | Đĩa trống, inode, I/O wait, lỗi filesystem, volume health | Request latency/errors, dung lượng bucket, quota, egress, IAM |
| Backup | Phối hợp backup dữ liệu, metadata, cấu hình nhất quán | Phối hợp snapshot/versioning/backup với metadata nhất quán |
| Xóa và cleanup | Phụ thuộc cleanup/compact của Nexus và filesystem | Phụ thuộc cleanup của Nexus và hành vi dịch vụ/request/lifecycle |
| Phân quyền | OS/volume/host và cơ chế Nexus | IAM/bucket policy/KMS và cơ chế Nexus |
| Khả năng HA | Phụ thuộc kiến trúc đầy đủ, không riêng filesystem | Phụ thuộc kiến trúc đầy đủ, không riêng object store |
| Chi phí | Compute/storage, snapshot, backup, vận hành, IOPS | Dung lượng, request, transfer, replication, backup, nhân lực |
| Rủi ro chính | Đầy đĩa, mất volume, sai quyền mount, giới hạn IOPS | Sai IAM/endpoint, lỗi mạng, phí egress, lifecycle xóa object |
| Tình huống phù hợp | Lab; production nhỏ/vừa có volume ổn định và quy trình vận hành | Quy mô/kiến trúc cần object storage, khi có hỗ trợ chính thức và đội ngũ cloud phù hợp |

Bảng là **định hướng đánh giá**, không phải kết luận rằng loại nào luôn nhanh/rẻ/an toàn hơn. Dung lượng nhỏ nhưng rất nhiều request có thể chọn khác với dung lượng lớn, ít request; cùng backend còn khác nhau đáng kể theo cấu hình hệ thống.

## 6. Hiệu năng: kiểm tra bằng workload Maven, npm và Docker

### 6.1. Từng định dạng tạo mẫu tải khác nhau

| Workload | Mẫu yêu cầu | Điều cần đo |
| --- | --- | --- |
| Maven download | Nhiều POM, JAR và metadata; một số file nhỏ, một số file lớn | p50/p95 latency, số request, thời gian dependency resolve |
| npm install | Package metadata và nhiều tarball, khả năng gọi request đồng thời | Thời gian `npm ci`, cache hit/miss, lỗi HTTP, số request |
| Docker pull/push | Manifest/config và các layer có thể lớn, nhiều kết nối đồng thời | Throughput layer, upload lớn, digest, timeout, lỗi giữa chừng |
| Proxy cache | Download từ cache hoặc lấy từ upstream mới | Phân biệt độ trễ backend, network upstream và chính sách cache |
| Cleanup/retention | Liệt kê, đánh dấu/xóa asset và dọn blob | Thời gian tác vụ, hoạt động I/O và dung lượng thực thu hồi |
| Restore | Đọc lại metadata và các blob cần thiết | RTO, số artifact/digest phục hồi và khả năng dùng từ CI |

Nếu chỉ benchmark bằng cách tải một JAR 200 MB, có thể bỏ qua **độ trễ của hàng nghìn object nhỏ**. Ngược lại, benchmark một npm tarball nhỏ không đo hết hành vi stream Docker layer nhiều GB.

### 6.2. Sơ đồ độ trễ đầu cuối

```text
Tải một artifact
  ≈ Xác thực + phân giải metadata + đọc nội dung backend
    + truyền dữ liệu đến client + các tầng mạng/proxy liên quan
```

Đây là phân rã khái niệm, không phải phương trình cộng chính xác cho mọi luồng chạy song song. Nếu request đi qua **proxy repository** mà cache miss, còn thêm truy cập upstream. Do vậy, không quy mọi độ trễ download cho blob store.

**Bài đo đúng cách:**

1. Chọn runner ở vị trí mạng thực tế, phiên bản client thật và các package có thể tải hợp pháp.
2. Tách **cache lạnh** (chưa có nội dung cần thiết) và **cache ấm** (nội dung đã sẵn có), tránh trộn kết quả.
3. Đo cả một client và nhiều runner đồng thời vào giờ cao điểm dự kiến.
4. Thu thập throughput, p50/p95/p99 thời gian tải, HTTP errors, CPU/RAM Nexus, IOPS hoặc object request latency và egress.
5. Lặp lại trong môi trường thử nghiệm có hạ tầng tương đương, đối chiếu checksum/digest của artifact được tải.
6. Ghi rõ giới hạn bài đo: network runner, upstream, proxy/CDN, cấu hình TLS, version Nexus và storage tier.

Không lấy kết quả tải từ máy quản trị đứng cạnh storage rồi coi là thời gian CI runner ở region khác sẽ thấy.

## 7. Sizing dung lượng và vòng đời blob

Điểm xuất phát là tốc độ xuất bản hoặc cache **dữ liệu mới thực sự**, không chỉ kích thước danh nghĩa của các image.

```text
Dung lượng giữ lại sơ bộ ≈
  Dữ liệu blob mới trung bình/ngày × Số ngày giữ

Dung lượng backend cần dự toán ≈
  Dung lượng giữ lại sơ bộ
  + metadata/phần overhead/temporary data liên quan
  + headroom cho cao điểm và tăng trưởng
```

Các nhóm cần tính riêng:

- **Hosted release** cần giữ đủ dài theo quy trình rollback, tuân thủ và điều tra sự cố.
- **Hosted snapshot** có thể có retention ngắn hơn, tùy chính sách nhóm.
- **Proxy cache** tăng theo lượng dependency chưa được cache trước đó và chính sách dọn dẹp.
- **Docker layer** có thể dùng chung giữa các image, vì vậy tổng kích thước image ≠ dữ liệu vật lý tăng.
- **Maven/npm metadata** và các object nhỏ vẫn tiêu tốn request, inode hoặc overhead backend.
- **Backup/replication/versioning** cần tính riêng với dung lượng chính.

### 7.1. Ví dụ định cỡ

Giả sử hệ thống có các nguồn tăng dữ liệu mỗi ngày:

| Nhóm | Dữ liệu mới/ngày, theo đo lường giả định | Retention |
| --- | ---: | ---: |
| Docker hosted | 12 GB | 45 ngày |
| Maven/npm release và snapshot | 3 GB | 60 ngày |
| Proxy cache sau khi áp dụng cleanup | 2 GB | 30 ngày |

Dự báo ở trạng thái ổn định:

```text
Docker:       12 × 45 = 540 GB
Maven/npm:     3 × 60 = 180 GB
Proxy cache:   2 × 30 =  60 GB
--------------------------------
Blob giữ lại dự kiến      780 GB
Headroom giả định 35%     273 GB
--------------------------------
Mốc dự trù ban đầu      1.053 GB
```

**1.053 GB chỉ là bài tập ước tính**, chưa gồm mọi loại metadata, log, temporary objects, phiên bản object cũ còn giữ, backup và biến động bất thường. Nếu có bản sao liên vùng hoặc object versioning, tổng dữ liệu bị tính phí có thể lớn hơn đáng kể.

Với file-based, kiểm tra cả dung lượng và các giới hạn filesystem/volume. Với object storage, xem quota, phí dung lượng và request. Mỗi tháng phải so lại dự báo với số đo thực và kế hoạch phát hành.

### 7.2. Không nhầm “cleanup xong” với “đĩa/bucket giảm ngay”

Xóa asset ở mức logic không nhất thiết thu hồi dung lượng vật lý tức thì. Tùy phiên bản và backend, Nexus có thể cần tác vụ dọn blob/compact hoặc chờ quá trình xóa nền. Trên object storage, **versioning/retention của bucket** có thể giữ cả các phiên bản đối tượng đã bị xóa về mặt logic và tiếp tục tính phí.

Không dùng lệnh OS hay lifecycle rule của bucket để xóa trực tiếp các object “cũ” nhằm thay thế cleanup của Nexus. Điều đó có thể tạo **metadata tham chiếu tới blob đã mất**, dẫn tới lỗi download hoặc khôi phục.

## 8. TCO: file-based và object storage có cấu trúc chi phí khác nhau

**TCO (Total Cost of Ownership)** cần bao gồm tiền hạ tầng, công vận hành và rủi ro dịch vụ ngừng.

### 8.1. File-based

```text
TCO file-based
  = disk/volume + năng lực IOPS/throughput
  + compute và mạng
  + snapshot/backup ngoài hệ thống chính
  + giám sát, mở rộng, khôi phục
  + nhân lực và chi phí sự cố
```

Một volume dung lượng thấp nhưng phải dùng storage tier hiệu năng cao có thể đắt hơn dự tính. Một VM cũ có đĩa trống nhiều vẫn có thể nghẽn IOPS khi nhiều pipeline tải đồng thời.

### 8.2. Object storage

```text
TCO object storage
  = GB-tháng theo storage class
  + request PUT/GET/LIST và các request liên quan
  + truyền dữ liệu/egress/cross-region
  + replication, versioning và backup
  + network, IAM/KMS/giám sát
  + compute Nexus + datastore/metadata
  + nhân lực và chi phí sự cố
```

**Ví dụ số học minh họa, không phải bảng giá của nhà cung cấp:**

Giả sử lưu **3.000 GB**, một tháng có **5.000.000 GET**, **200.000 PUT** và **300 GB egress**. Giá giả định:

- 0,025 USD/GB-tháng cho dung lượng chính;
- 0,0004 USD/1.000 GET;
- 0,005 USD/1.000 PUT;
- 0,08 USD/GB egress.

Khi đó:

```text
Dung lượng: 3.000 × 0,025                 = 75,00 USD
GET:       5.000.000 / 1.000 × 0,0004     =  2,00 USD
PUT:       200.000 / 1.000 × 0,005        =  1,00 USD
Egress:    300 × 0,08                    = 24,00 USD
-----------------------------------------------------
Tổng giả định cho các mục trên           = 102,00 USD/tháng
```

**102 USD/tháng chưa phải TCO hoàn chỉnh:** chưa có Nexus compute, datastore, backup, replication, KMS, request khác, mạng nội bộ/cross-region, logging hoặc công vận hành. Giá thực tế thay đổi theo dịch vụ, khu vực, storage class và thời điểm; phải dùng dữ liệu báo giá hiện hành khi lập ngân sách.

### 8.3. Sai lầm khi so sánh chi phí

- So phí lưu dữ liệu của object storage với phí **toàn bộ** VM ở phương án file-based.
- Không tính đọc/ghi, list, phí truyền dữ liệu hoặc private network endpoint.
- Bỏ qua dung lượng phiên bản object cũ, replica và retention backup.
- Không tính công mở rộng, quản lý host, nâng cấp, on-call và diễn tập restore.
- Không tính thiệt hại khi không thể phát hành/rollback do backend lỗi hoặc mất quyền truy cập.

Nên so **cùng workload, cùng RPO/RTO và cùng yêu cầu tuân thủ** trong một khoảng thời gian đủ dài, chẳng hạn 12–36 tháng.

## 9. Bảo mật và quản trị quyền truy cập

Dù dùng backend nào, **client Maven/npm/Docker phải đi qua Nexus và cơ chế quyền repository**; không cung cấp đường đọc/ghi trực tiếp blob store cho các pipeline thông thường.

### 9.1. Với file-based

- Dùng account dịch vụ và quyền filesystem phù hợp để Nexus truy cập dữ liệu.
- Bảo vệ volume trước thao tác của người dùng không có thẩm quyền.
- Mã hóa tại nơi lưu nếu yêu cầu; khóa và backup khóa phải có quy trình quản trị.
- Theo dõi thay đổi mount, quyền sở hữu, lỗi I/O và dung lượng.
- Không đưa data directory lên thư mục chia sẻ công khai hoặc đồng bộ file hai chiều thiếu cơ chế chính thức.

### 9.2. Với object storage

- Dùng **identity chuyên dụng và quyền tối thiểu** để Nexus thao tác với bucket và các object cần thiết; không dùng root/admin cloud credential.
- Hạn chế bucket truy cập công khai, giới hạn network/endpoint theo kiến trúc và yêu cầu tổ chức.
- Cấu hình mã hóa khi lưu và khi truyền, quản lý KMS key/rotation theo chính sách.
- Theo dõi lỗi `AccessDenied`, token hết hạn, thay đổi bucket policy, lỗi DNS/TLS và thời hạn credential.
- Tránh lifecycle rule tự chuyển object sang lớp lưu trữ cần khôi phục bất đồng bộ, hoặc tự xóa object theo tuổi, **trừ khi quy trình đó được Nexus và kiến trúc đang dùng hỗ trợ rõ ràng**.
- Bảo vệ quyền xóa, thay đổi bucket policy và thay đổi encryption key bằng cơ chế phê duyệt/audit.

**Rủi ro cụ thể:** khi lifecycle rule ở bucket tự xóa object sau 90 ngày, một release vẫn có metadata trong Nexus và vẫn được deployment trỏ đến, nhưng nội dung đã mất. Hệ thống không thể khôi phục byte chỉ từ metadata.

### 9.3. Quyền truy cập object không thay quyền trong Nexus

Cho CI runner quyền truy cập bucket không làm `mvn deploy` có bảo mật hơn; nó thường mở ra đường truy cập không đi qua chính sách Nexus. CI job nên nhận tài khoản Nexus với quyền publish/read phù hợp; còn credential của blob backend chỉ do dịch vụ Nexus hoặc thành phần vận hành được ủy quyền dùng.

## 10. Tính nhất quán dữ liệu và backup/restore

Metadata và blob có thể ở hai nơi khác nhau. Quy trình backup/restore phải khôi phục được **trạng thái logic nhất quán**, trong đó asset được ghi trong datastore trỏ đến blob đang tồn tại và có nội dung đúng.

```mermaid
flowchart TD
    BACK["Kế hoạch backup theo phiên bản Nexus"]
    DB["Metadata / datastore / cấu hình cần thiết"]
    BLOB["Nội dung blob"]
    HOLD["Phối hợp thời điểm/nhất quán theo quy trình hỗ trợ"]
    TEST["Restore tại môi trường cách ly"]
    VERIFY["Tải artifact, kiểm checksum/digest"]
    BACK --> HOLD
    DB --> HOLD
    BLOB --> HOLD
    HOLD --> TEST
    TEST --> VERIFY
```

**Sao lưu đối tượng không có nghĩa đã sao lưu toàn bộ Nexus.** Tương tự, snapshot volume file-based mà bỏ qua metadata/datastore có thể không khôi phục được endpoint, component và asset.

### 10.1. Các tình huống backup thất bại

| Sai sót | Rủi ro khi restore |
| --- | --- |
| Backup blob nhưng thiếu metadata/datastore | Còn byte nhưng không phân giải được repository, path và phiên bản |
| Backup metadata lúc 14:00, blob lúc 13:45 trong khi vẫn publish | Có metadata trỏ tới blob chưa được sao lưu |
| Chỉ bật object versioning | Không có điểm restore nhất quán toàn hệ thống và quy trình phục hồi metadata |
| Chỉ sao chép thư mục đang được ghi liên tục | Có thể bắt gặp dữ liệu dở dang hoặc trạng thái không nhất quán |
| Tự đổi bucket name/path khi restore | Ánh xạ backend và quyền có thể không phù hợp |
| Sao lưu cùng vùng và cùng tài khoản quản trị duy nhất | Sự cố diện rộng hoặc lỗi quyền có thể ảnh hưởng cả bản chính và backup |
| Không thử tải artifact sau restore | UI khởi động được nhưng nội dung cần rollback có thể không truy cập được |

Quy trình đúng phải lấy từ tài liệu backup/restore của **backend và phiên bản triển khai**, phối hợp dữ liệu đang ghi và các thành phần cần thiết. Không mặc định một lệnh copy hoặc một cơ chế snapshot độc lập đã tạo điểm khôi phục hợp lệ.

### 10.2. RPO, RTO và phép thử chấp nhận

- **RPO (Recovery Point Objective):** mức dữ liệu tối đa có thể mất sau sự cố, ví dụ 4 giờ publish gần nhất.
- **RTO (Recovery Time Objective):** thời gian tối đa để khôi phục dịch vụ theo phạm vi đã xác định, ví dụ có thể đọc release trong 2 giờ.

**Diễn tập restore tối thiểu:**

1. Ghi lại 3 artifact: một Maven release, một npm tarball và một Docker image theo manifest digest.
2. Ghi checksum/digest và thông tin CI run/commit tương ứng.
3. Thực hiện backup theo phương án được hỗ trợ, gồm metadata và blob.
4. Khôi phục trên một môi trường **cách ly**, dùng phiên bản/cấu hình tương thích.
5. Kiểm tra repository, quyền, tình trạng backend và endpoint.
6. Tải các artifact bằng đúng client, đối chiếu checksum/digest với thông tin đã lưu.
7. Đo thời gian và dữ liệu phục hồi, đối chiếu với RTO/RPO; sửa runbook nếu không đạt.

Object replication đa vùng có thể là một phần chiến lược DR, nhưng **replication thường không thay thế backup** vì xóa nhầm hoặc thay đổi ngoài ý muốn có thể được nhân bản tùy cơ chế.

## 11. Tính sẵn sàng cao (HA) và yêu cầu kiến trúc

Quyết định blob store chỉ là **một** phần của HA. Nhiều pipeline CI cùng phụ thuộc vào Nexus cần xem xét:

```text
Đường truy cập của client
   -> DNS / reverse proxy / ingress
   -> Nexus application node(s) theo kiến trúc hỗ trợ
   -> metadata / datastore được hỗ trợ
   -> blob backend và các dịch vụ mạng liên quan
```

Với file-based, phải xác nhận cách node truy cập dữ liệu, locking, filesystem và tính nhất quán metadata theo topology được hỗ trợ. Với object storage, dịch vụ bucket có thể duy trì dữ liệu dù một VM bị lỗi, nhưng Nexus vẫn có thể ngừng phục vụ nếu **ứng dụng, datastore, chứng chỉ, DNS hoặc credential** lỗi.

Không nên lập luận “object storage là cloud nên luôn HA” hoặc “Kubernetes scale replicas là đủ”. Nếu yêu cầu HA, cần hồ sơ kiến trúc chứng minh toàn bộ tầng ứng dụng, datastore, lưu trữ, mạng và failover đã được hỗ trợ và kiểm thử.

Các câu hỏi chấp nhận:

- Khi một host ứng dụng ngừng, client có tiếp tục tải được artifact không?
- Khi một backend hoặc vùng gặp lỗi, dữ liệu còn nguyên và có thể đọc được không?
- Phải làm gì nếu credential object storage hết hạn hoặc khóa KMS không dùng được?
- Failover có tạo request lặp, upload dở dang hoặc đường dẫn asset sai không?
- Mục tiêu RPO/RTO có đạt sau khi khôi phục lại dịch vụ Maven/npm/Docker không?

## 12. Chuyển backend hoặc mở rộng lưu trữ phải có kế hoạch

Giả sử hệ thống ban đầu dùng file-based, sau 18 tháng dung lượng tăng khiến nhóm cân nhắc object storage. Đây là **thay đổi kiến trúc dữ liệu**, không phải thao tác đổi một URL bucket.

### 12.1. Các bước trước khi chuyển đổi

1. **Kiểm tra hỗ trợ:** xác nhận đường di chuyển file-based → object storage, các bước, giới hạn và khả năng rollback trên **đúng phiên bản Nexus**. Không giả định mọi cặp backend đều có công cụ chuyển đổi hỗ trợ.
2. **Kiểm kê:** loại repository, blob stores, dung lượng, tăng trưởng, số asset, metadata, lịch retention và artifact phục vụ production.
3. **Đánh giá đích:** region, quota, network, object IAM, encryption/KMS, hiệu năng, chi phí và chính sách lifecycle.
4. **Định nghĩa cửa sổ:** liệu có cần dừng publish/đóng băng thay đổi hay không; kế hoạch bảo trì và tác động đến CI/CD.
5. **Backup nhất quán:** có bản khôi phục tin cậy trước khi bắt đầu, theo đúng quy trình được hỗ trợ.
6. **Chạy thử trên staging:** dùng dữ liệu đại diện, đo thời gian và kiểm chứng số asset/dung lượng theo cơ chế Nexus cho phép.
7. **Kiểm thử sau chuyển:** download/upload Maven, npm, Docker; so checksum/digest, trạng thái cleanup và quyền truy cập.
8. **Theo dõi cutover:** giữ rollback plan đã được kiểm chứng, quan sát HTTP errors, storage latency và các pipeline quan trọng.

### 12.2. Các thao tác không nên thực hiện

- Không kéo thả trực tiếp các file của blob store sang bucket và sửa metadata bằng tay.
- Không chỉ thay mount point hoặc cấu hình bucket khi Nexus đang ghi mà chưa có quy trình chuyển hỗ trợ.
- Không đưa tool đồng bộ file/object hoạt động hai chiều vào data directory của Nexus.
- Không xóa nguồn cũ ngay khi UI có thể login; phải **chứng minh artifact thực được tải và checksum/digest khớp**.
- Không coi rollback là “đổi ngược cấu hình” nếu trong quá trình migration metadata hoặc nội dung đã được thay đổi.

**Lưu ý:** một số môi trường có thể phù hợp hơn với phương án giữ backend cũ, mở rộng dung lượng hoặc tạo repository/blob store mới theo quy trình được hỗ trợ, thay vì di chuyển toàn bộ dữ liệu. Chọn dựa trên ràng buộc thực tế, không theo xu hướng công nghệ.

## 13. Kế hoạch pilot so sánh hai phương án

Chỉ benchmark object storage khi đã xác minh **SUPPORTED** trong ma trận phần 4. Nếu không có hỗ trợ, pilot nên tập trung tối ưu file-based hoặc nghiên cứu lộ trình nâng cấp/giấy phép.

| Nhóm kiểm thử | Cách tiến hành | Điều kiện chấp nhận minh họa |
| --- | --- | --- |
| Chức năng Maven | Publish JAR/POM, tải qua group, kiểm checksum | Byte và version khớp bản đã xuất bản |
| Chức năng npm | Publish package nội bộ, `npm ci` qua group | Metadata/tarball hợp lệ, lockfile được tôn trọng |
| Chức năng Docker | Push/pull image nhiều layer và pull theo digest | Manifest/layer đầy đủ, digest đúng |
| Tải đồng thời | Chạy workload đại diện từ nhiều runner | p95 và error rate đạt ngưỡng do tổ chức đặt |
| Cache miss/upstream | Tải lần đầu và lặp lại qua proxy | Có bằng chứng phân biệt upstream với backend |
| Quyền | Test tài khoản đọc/publish và lỗi xác thực | Quyền tối thiểu hoạt động đúng |
| Chịu lỗi | Mô phỏng lỗi mạng/backend có kiểm soát trên staging | Cảnh báo và runbook hoạt động, không mất dữ liệu |
| Retention | Xóa artifact thử đủ điều kiện theo policy | Dung lượng và metadata nhất quán sau tác vụ dọn |
| Backup/restore | Restore môi trường cách ly, tải 3 định dạng | RPO/RTO và checksum/digest đạt mục tiêu |
| Chi phí | Tổng hợp storage/request/egress/compute/labor | TCO ước tính được cho 12–36 tháng |

**Ví dụ tiêu chí sản xuất:** “Trong bài load test 30 runner đồng thời của workload đã xác định, p95 thời gian tải JAR không vượt ngưỡng đã thống nhất; tỷ lệ lỗi backend không vượt mục tiêu; restore bản backup của ngày thử nghiệm rồi pull lại được image Docker theo digest đã lưu”. Tránh dùng một ngưỡng chung chung cho mọi cỡ hệ thống; xác định con số từ yêu cầu của tổ chức.

### 13.1. Mẫu ghi kết quả so sánh

```text
Phương án: file-based / object storage
Phiên bản và edition Nexus:
Xác minh support:
Workload và ngày chạy:
Runner/network region:
p50 / p95 download:
Throughput và concurrent clients:
Tỷ lệ lỗi HTTP / backend:
Dung lượng blob tăng/ngày:
Chi phí giả định hoặc thực đo:
Backup / restore / RPO / RTO:
Rủi ro còn lại:
Quyết định: chọn / không chọn / cần thẩm định thêm
```

Khi điền, nêu rõ kết quả nào đo thật, kết quả nào là giả định; không dùng số liệu suy đoán để đưa ra cam kết sản xuất.

## 14. Xử lý sự cố theo loại blob store

### 14.1. Khi dùng file-based

| Triệu chứng | Giả thuyết | Kiểm tra ưu tiên |
| --- | --- | --- |
| Nexus không upload được và disk gần đầy | Hết dung lượng/quota, dung lượng tạm không đủ | Dung lượng volume, cảnh báo, cleanup theo Nexus, backup |
| Có lỗi I/O | Storage/volume/fingerprint filesystem gặp vấn đề | Log hệ thống, sức khỏe volume, quyền và mount |
| Restart container xong “mất dữ liệu” | Data directory không persist hoặc gắn sai volume | Mount thực tế, cấu hình runtime, backup |
| Cleanup đã chạy nhưng disk chưa giảm | Chưa compact/thu hồi vật lý hoặc có dữ liệu vẫn được giữ | Task log, trạng thái blob store và cơ chế theo version |
| Node thứ hai không đọc đúng artifact | Topology chia sẻ storage/datastore chưa đúng | Sơ đồ HA được hỗ trợ, health backend, log |

Các lệnh kiểm tra đọc trên Linux có thể gồm:

```bash
df -h
df -i
```

Đây là **quan sát filesystem**, không đủ để kết luận trạng thái component/asset trong Nexus. Không tự xóa file blob trong thư mục dữ liệu để giải phóng dung lượng.

### 14.2. Khi dùng object storage

| Triệu chứng | Giả thuyết | Kiểm tra ưu tiên |
| --- | --- | --- |
| Lỗi `AccessDenied` khi đọc/ghi blob | IAM/bucket policy/credential/KMS | Quyền runtime của Nexus, log audit, trạng thái key |
| Timeout hoặc độ trễ tăng | Mạng, region, DNS, giới hạn dịch vụ/request | Latency/error metrics, tuyến mạng, endpoint, retry |
| Chi phí tăng bất thường | Request dày, egress, replication, versioning | Billing breakdown theo storage/request/transfer |
| Nexus còn metadata nhưng artifact download lỗi | Object bị xóa/chuyển class/không truy cập được | Log Nexus, lifecycle/retention, backup/restore |
| Bucket còn nhiều dữ liệu sau cleanup | Versioning hoặc xóa trễ; asset khác vẫn dùng blob | Lifecycle đã được hỗ trợ, object versions, task cleanup |
| Lỗi sau khi đổi chính sách mã hóa | KMS key permission hoặc encryption config không phù hợp | Quyền decrypt/encrypt và lịch sử thay đổi |

Không vội sửa quyền bằng cách cho bucket public hoặc tắt mã hóa/TLS. Kiểm tra chính identity của Nexus và phạm vi quyền cần thiết trên môi trường thử nghiệm trước.

### 14.3. Chẩn đoán chung theo 5 câu hỏi

1. **Client có gọi đúng endpoint không?** Maven/npm URL hoặc Docker registry hostname, TLS và quyền.
2. **Metadata có phân giải được asset không?** Path/version/digest, repository hosted/proxy/group và log Nexus.
3. **Blob có tồn tại và đọc được không?** Dùng công cụ/API được hỗ trợ, tránh truy cập thủ công để suy đoán cấu trúc vật lý.
4. **Lỗi thuộc backend hay upstream?** Với proxy cache miss, nguồn public có thể là nguyên nhân; backend vẫn khỏe.
5. **Bản phục hồi nào được kiểm chứng?** Nếu nghi mất dữ liệu, ưu tiên bảo vệ bằng chứng và áp dụng quy trình backup/restore được hỗ trợ.

## 15. Các tình huống lựa chọn

### Tình huống A — Lab Docker trên laptop

**Nhu cầu:** Một người học muốn làm quen với Maven hosted, npm proxy và Docker push/pull trên máy cá nhân.

**Phương án hợp lý:** File-based thông qua volume bền vững của Docker, dung lượng vừa đủ và dữ liệu thử nghiệm có thể tái tạo. Đây không phải bằng chứng production đã sẵn sàng. Không cần chuyển sang object storage chỉ để học cách publish một JAR.

**Bài học:** Ưu tiên cấu hình có thể lặp lại, không mở cổng công khai, ghi lại image tag và kiểm tra quyền người dùng thử.

### Tình huống B — CI nội bộ trên VM có storage ổn định

**Nhu cầu:** 10–20 pipeline/ngày, lưu release Maven và npm nhỏ, có đội ngũ quản lý VM và backup sẵn.

**Điểm cần đánh giá:** File-based có thể đủ nếu storage và backup đạt yêu cầu, có headroom, monitoring, RPO/RTO và restore test. Nếu số pipeline hoặc dung lượng tăng, trước tiên đo tải và khả năng mở rộng thay vì chuyển backend khi chưa có dữ liệu.

**Bài học:** Kiến trúc đơn giản nhưng được vận hành đúng có thể phù hợp hơn kiến trúc phức tạp chưa được kiểm chứng.

### Tình huống C — Docker image lớn, CI chạy trên cloud

**Nhu cầu:** Nhiều runner ở một region thường xuyên push/pull image lớn; blob tăng hàng trăm GB mỗi tuần.

**Ứng viên:** Object storage được hỗ trợ có thể đáng khảo sát vì tăng trưởng dữ liệu và tích hợp hạ tầng cloud. Tuy nhiên, phải đo độ trễ mạng, throughput, request/egress, quyền IAM/KMS và tính nhất quán với datastore/backup.

**Bài học:** Chọn backend từ workload, support matrix và TCO; không chỉ nhìn dung lượng danh nghĩa.

### Tình huống D — Yêu cầu HA cho kho release trọng yếu

**Nhu cầu:** Nếu Nexus ngừng một giờ, tổ chức không thể triển khai bản vá khẩn cấp. Nhóm đề xuất thay file-based bằng S3 để “có HA”.

**Đánh giá:** Blob store là một phần; cần xem kiến trúc Nexus node, datastore, DNS/TLS, network, IAM, backup/DR và topology HA được hỗ trợ. Chỉ thay storage không giải quyết mọi điểm lỗi.

**Bài học:** Viết yêu cầu RPO/RTO và thử failover end-to-end trước khi tuyên bố đáp ứng HA.

### Tình huống E — Bucket lifecycle xóa object trong khi release vẫn cần

**Nhu cầu:** Platform team muốn tự xóa mọi object quá 30 ngày để tiết kiệm phí, nhưng nhóm ứng dụng giữ Docker image production trong 90 ngày.

**Rủi ro:** Nexus còn tham chiếu đến image nhưng blob bị xóa bên ngoài ứng dụng; scale-out hoặc rollback có thể thất bại.

**Phương án:** Thống nhất retention tại Nexus và chiến lược lưu trữ được hỗ trợ, xác định danh sách image đang chạy, giữ khả năng rollback, thiết kế cleanup/backup/test restore an toàn.

## 16. Bài tập áp dụng

### Bài tập 1 — Kiểm tra điều kiện support

Một nhóm muốn dùng một dịch vụ “S3-compatible” với bản Nexus đang chạy vì storage này đã có sẵn trong công ty. Họ chưa kiểm tra edition, API version và tài liệu hỗ trợ.

**Câu hỏi:** Có nên triển khai production ngay không? Cần bằng chứng gì?

**Gợi ý:** Chưa thể xác nhận phương án. Ghi rõ Nexus version/edition, backend theo tên, compatibility và điều kiện triển khai; đối chiếu tài liệu/chính sách hỗ trợ chính thức, thử nghiệm môi trường đại diện và ghi kết quả trước khi quyết định.

### Bài tập 2 — Sizing

Giả sử hệ thống lưu thêm 8 GB blob/ngày, retention 60 ngày, headroom 25%. Bỏ qua metadata và backup trong phép tính cơ sở. Hỏi dung lượng sơ bộ là bao nhiêu?

**Lời giải:** `8 × 60 = 480 GB`; headroom `480 × 25% = 120 GB`; tổng sơ bộ **600 GB**. Phải cộng riêng metadata, dữ liệu tạm, backup, cache hoặc các loại dữ liệu ngoài giả định.

### Bài tập 3 — So sánh TCO

Một bảng chi phí chỉ ghi “file-based 150 USD/tháng; object storage 90 USD/tháng”. Hãy chỉ ra ít nhất năm dòng còn thiếu để so sánh công bằng.

**Gợi ý:** Compute Nexus, datastore, backup, request GET/PUT/LIST, egress, IOPS/storage tier, replication, KMS, monitoring, công vận hành, chi phí sự cố và RPO/RTO. Phải xác nhận hai mức tiền phản ánh cùng workload và cùng yêu cầu khôi phục.

### Bài tập 4 — Backup chỉ có bucket

Platform team cho biết bucket có versioning và replication nên đã đủ bảo vệ Nexus. Sau sự cố, dữ liệu metadata/datastore bị mất. Hãy giải thích vì sao việc khôi phục vẫn khó và đề xuất thử nghiệm.

**Gợi ý:** Các blob còn lưu không tự tái tạo repository, asset path và tham chiếu. Cần backup nhất quán metadata–blob–cấu hình theo tài liệu hỗ trợ, restore thử trên môi trường cách ly, tải Maven/npm/Docker và so checksum/digest.

### Bài tập 5 — Điều tra lỗi Docker pull

Nexus sử dụng object storage được hỗ trợ. UI Nexus hoạt động, `docker pull` một image trả lỗi 500 trong khi `npm ci` vẫn thành công. Hãy nêu chuỗi kiểm tra tránh kết luận vội “S3 đã hỏng”.

**Gợi ý:** Xác nhận Docker registry endpoint/hostname/TLS và quyền; kiểm tra manifest/tag/digest cùng log Nexus; kiểm tra object read error, IAM/KMS, network và blob cụ thể; so thử image khác; đối chiếu trạng thái backup. npm hoạt động chỉ chứng minh một luồng đang tốt, không loại trừ lỗi riêng của Docker hoặc repository.

## 17. Checklist đánh giá trước khi quyết định backend

| Hạng mục | Câu hỏi chấp nhận |
| --- | --- |
| Version/edition | Đã xác nhận backend này được hỗ trợ bởi đúng bản Nexus và giấy phép hiện có chưa? |
| Định dạng | Maven, npm, Docker hosted/proxy/group đã được test trên backend này chưa? |
| Kiến trúc | Blob store, metadata, app nodes, DNS/TLS và network tạo thành topology được hỗ trợ? |
| Dung lượng | Có số đo dữ liệu mới/ngày, retention, headroom và tăng trưởng? |
| Hiệu năng | Có benchmark thực từ runner, cache nóng/lạnh, p95 latency, throughput và lỗi? |
| Lưu trữ | Với file: disk/IOPS/mount; với object: region/IAM/KMS/request/egress? |
| Quyền | CI chỉ truy cập Nexus; backend không bị lộ quyền trực tiếp ngoài mục đích? |
| Lifecycle | Cleanup do Nexus quản lý; không có rule ngoài tự xóa blob đang tham chiếu? |
| Backup | Có backup nhất quán blob–metadata–cấu hình và nơi lưu bản sao độc lập? |
| Restore | Có diễn tập restore, download lại package và checksum/digest khớp? |
| HA/DR | RPO/RTO và các điểm lỗi của cả hệ thống được xem xét? |
| Migration | Nếu chuyển backend, quy trình đúng phiên bản hỗ trợ và kế hoạch rollback rõ ràng? |
| Chi phí | TCO 12–36 tháng gồm storage, request, egress, compute, backup, labor? |
| Owner | Có người vận hành, cảnh báo, runbook, lịch review và kế hoạch nâng cấp? |

## 18. Tổng kết

**File-based blob store** thường thuận tiện cho lab và các môi trường có filesystem/volume được quản trị tốt; **object storage được hỗ trợ** có thể phù hợp khi cần tăng dung lượng linh hoạt hoặc tích hợp hạ tầng cloud. Tuy nhiên, không backend nào tự bảo đảm tính sẵn sàng, toàn vẹn hay chi phí tối ưu nếu thiếu thiết kế metadata, quyền, backup và vận hành.

Trong Sonatype Nexus Repository, thứ tự đánh giá hợp lý là: **xác nhận hỗ trợ chính thức theo phiên bản/edition → đo workload Maven/npm/Docker → dự toán TCO và retention → kiểm chứng quyền, hiệu năng, backup/restore → thẩm định kiến trúc HA và migration nếu cần**. Chỉ lựa chọn sau khi có bằng chứng từ pilot và yêu cầu thực tế; tuyệt đối không quản lý blob bằng cách xóa/sửa trực tiếp ngoài quy trình Nexus hỗ trợ.
