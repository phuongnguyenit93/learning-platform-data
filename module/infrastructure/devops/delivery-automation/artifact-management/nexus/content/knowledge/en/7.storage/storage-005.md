# Tổ chức dung lượng cho dữ liệu, cơ sở dữ liệu, nhật ký và tệp tạm

> **Chương:** Lưu trữ  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành; từ hosted/proxy/group repository, Maven, npm, Docker registry đến quyền truy cập, chính sách lưu giữ, tích hợp CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt bốn nhóm dữ liệu chiếm dung lượng khi vận hành Nexus Repository: **blob/artifact**, **cơ sở dữ liệu và metadata**, **nhật ký**, **tệp tạm**.
2. Ước lượng dung lượng cần cấp từ lưu lượng build, kích thước artifact, thời gian lưu giữ, cache proxy và khoảng trống dự phòng.
3. Thiết kế phân vùng, volume hoặc storage class hợp lý cho từng nhóm dữ liệu trên Linux, Docker và Kubernetes.
4. Kiểm tra filesystem, inode, quyền ghi, mức sử dụng dung lượng, tốc độ tăng trưởng và nguyên nhân đầy đĩa.
5. Áp dụng nguyên tắc cleanup, log rotation, quản lý tệp tạm, backup/restore và cảnh báo mà không làm hỏng dữ liệu repository.

## 1. Vì sao phải lập kế hoạch dung lượng cho Nexus?

Sonatype Nexus Repository nằm giữa hệ thống **tạo artifact** và các thành phần **tiêu thụ artifact**. Một pipeline có thể publish JAR Maven, package npm hoặc Docker image lên hosted repository. Đồng thời, proxy repository cache dependency từ registry upstream; group repository cung cấp một endpoint đọc hợp nhất.

Điều này khiến dung lượng thay đổi liên tục ngay cả khi số lượng người dùng ổn định:

- **Hosted** tích lũy phiên bản do CI publish; các bản cũ có thể còn cần cho rollback hoặc kiểm toán.
- **Proxy** cache package và metadata được tải từ nguồn ngoài; cache tăng theo mức độ sử dụng và chính sách lưu giữ.
- **Cơ sở dữ liệu/metadata** thay đổi khi package được publish, tải, xóa hoặc cập nhật trạng thái.
- **Nhật ký** phát sinh khi client Maven/npm/Docker truy cập, hệ thống có lỗi hoặc tác vụ quản trị chạy.
- **Tệp tạm** có thể tăng đột biến trong các hoạt động upload, xử lý package, tác vụ bảo trì hoặc nâng cấp.

Khi một vùng chứa dữ liệu thiết yếu hết chỗ, Nexus có thể không nhận được artifact mới, không ghi metadata, trả lỗi tải/publish hoặc gặp sự cố khi khởi động. Việc còn chỗ trên **một** ổ đĩa không chứng minh **mọi** vùng lưu trữ liên quan đều còn chỗ.

**Ví dụ:** Docker hosted lưu nhiều image khiến blob store gần đầy. Trong khi đó, đĩa chứa database vẫn còn trống. Thêm dung lượng cho database không giải quyết lỗi ghi vào blob store; phải xác định filesystem đang chứa dữ liệu gây lỗi.

## 2. Bốn nhóm dung lượng cần tách biệt về mặt vận hành

| Nhóm | Chứa gì? | Đặc điểm tăng trưởng | Nếu đầy có thể xảy ra gì? |
| --- | --- | --- | --- |
| **Artifact / blob store** | Nội dung JAR, POM, tarball npm, Docker image layers, asset | Tăng theo publish, tải qua proxy, chính sách retention và khả năng dùng chung nội dung | Upload thất bại, một số download hoặc tác vụ repository bị lỗi |
| **Database / metadata** | Cấu hình, thành phần, asset, thông tin quản trị và chỉ mục liên quan theo kiến trúc sản phẩm | Tăng theo số phiên bản, thành phần, thao tác và bảo trì | Không ghi được trạng thái, hoạt động repository lỗi hoặc service không khởi động |
| **Nhật ký (logs)** | Log ứng dụng, truy cập, audit và log container/hệ điều hành tùy cấu hình | Tăng theo traffic, mức log, lỗi lặp và thời hạn giữ | Mất khả năng ghi log; nếu chung filesystem có thể làm ảnh hưởng dữ liệu Nexus |
| **Tệp tạm (temporary/scratch)** | Dữ liệu trung gian của upload, JVM, hệ điều hành hoặc tác vụ bảo trì | Có thể tăng đột biến trong thời gian ngắn | Upload, xử lý package, nâng cấp hoặc tác vụ bảo trì thất bại |

**Phân biệt vai trò:** Group repository tổng hợp các nguồn đọc cùng format; không vì có group mà cần thêm một bản sao vật lý vĩnh viễn của tất cả thành viên. Dung lượng thực tế phụ thuộc hosted/proxy, blob store, cách lưu nội dung và phiên bản Nexus.

### 2.1. Artifact và blob store

Trong Nexus Repository, **repository** là cấu hình logic theo format và type (ví dụ `maven2-hosted`, `npm-proxy`, `docker-group`); **blob store** là một phương án lưu dữ liệu nhị phân. Nhiều repository có thể cùng dùng một blob store nếu được cấu hình như vậy.

Vùng blob thường chiếm tỷ trọng lớn nhất, đặc biệt với Docker image và các artifact build lớn. Tuy nhiên, không thể ước lượng chính xác chỉ bằng cách cộng kích thước các tag Docker, vì các image có thể dùng chung layer. Ngược lại, nhiều version hoặc artifact được publish liên tục có thể khiến blob tăng nhanh dù chỉ có ít dự án.

Một số kiến trúc/edition/phiên bản hỗ trợ dạng lưu trữ blob khác nhau, như filesystem cục bộ hay dịch vụ object storage. Cần kiểm tra blob store thật sự được cấu hình; không giả định mọi dữ liệu blob đều nằm trên cùng ổ đĩa.

### 2.2. Cơ sở dữ liệu và metadata

Nexus duy trì thông tin để liên hệ repository, component, asset và dữ liệu nhị phân. Tùy **phiên bản Nexus và phương án cài đặt được hỗ trợ**, database có thể nằm trong vùng dữ liệu cục bộ hoặc trên dịch vụ cơ sở dữ liệu bên ngoài (chẳng hạn PostgreSQL).

Hai hệ quả quan trọng:

1. **Database ngoài** có ổ đĩa, quota, backup và giám sát riêng. Gắn volume cho container Nexus không cấp dung lượng cho PostgreSQL.
2. **Database cục bộ** thường dùng chung vùng dữ liệu Nexus, nhưng vẫn phải quan sát dung lượng thực tế của các thư mục/tệp tương ứng.

Với PostgreSQL bên ngoài, còn có dung lượng cho **WAL (write-ahead log)**, chỉ mục, bảng, thao tác bảo trì và vùng chứa backup/snapshot. Đừng đo riêng kích thước dữ liệu chính rồi kết luận database đủ chỗ; WAL hoặc các hoạt động bảo trì cũng có thể làm đầy storage.

**Không xóa hoặc sửa thủ công file database, chỉ mục hay metadata** để giải phóng dung lượng. Những file này có quan hệ với nhau và với blob store.

### 2.3. Nhật ký

Log hữu ích để điều tra lỗi `401/403`, tải Maven/npm chậm, Docker push thất bại hoặc tác vụ dọn dẹp lỗi. Nhưng log ở mức `DEBUG` lâu ngày và lỗi lặp liên tục có thể tiêu thụ đĩa nhanh.

Nên biết rõ log đang đi đâu:

- File log do ứng dụng ghi trong data/work directory hoặc thư mục cấu hình.
- Log `stdout/stderr` do Docker/Kubernetes/container runtime thu thập.
- Log đã chuyển tới hệ thống tập trung (nếu có).

**Log ứng dụng và log runtime có thể ở các filesystem khác nhau.** Chỉ cấu hình xoay vòng file log không nhất thiết giới hạn dung lượng mà Docker lưu cho `stdout/stderr`; ngược lại, giới hạn container log không tự xoay vòng file log của Nexus.

### 2.4. Tệp tạm

Tệp tạm có thể nằm ở vị trí ứng dụng/JVM sử dụng (ví dụ giá trị của `java.io.tmpdir`, một thư mục `tmp` trong data directory tùy cách chạy) hoặc ở vùng tạm của hệ điều hành/container. Vị trí chính xác **phải xác minh bằng cấu hình và quan sát tiến trình**, vì không có một đường dẫn áp dụng cho mọi bản Nexus.

Tệp tạm là dữ liệu trung gian, nhưng điều đó không cho phép xóa mọi nội dung trong `/tmp` khi ứng dụng đang chạy. Một tệp còn mở có thể đang phục vụ upload hoặc tác vụ quản trị; xóa nó có thể khiến công việc thất bại, còn trên Linux dung lượng của file đã xóa vẫn có thể bị chiếm cho đến khi tiến trình đóng handle.

## 3. Xác định nơi dữ liệu thực sự nằm

Đối với container image `sonatype/nexus3` thông dụng, **`/nexus-data`** là điểm mount dữ liệu bền vững. Với cài đặt Linux/VM trực tiếp, phải xem cấu hình data/work directory của phiên bản đang chạy. Nếu cấu hình database hoặc blob store ở ngoài vùng đó, cần ghi nhận riêng.

Bảng kiểm kê mẫu:

| Hạng mục | Ví dụ vị trí | Cách xác minh |
| --- | --- | --- |
| Nexus data/work directory | `/nexus-data` bên trong container | Kiểm tra image, mount, cấu hình runtime |
| File blob store | Đường dẫn blob store được cấu hình; có thể nằm trong data directory | Giao diện/cấu hình Blob Stores và filesystem được mount |
| Database nhúng/cục bộ | Vùng database được sản phẩm sử dụng trong data directory | Tài liệu của phiên bản, cấu hình runtime, hệ thống tệp |
| PostgreSQL bên ngoài | Persistent volume hoặc storage do PostgreSQL quản lý | Connection config và hệ thống quản trị PostgreSQL |
| Log ứng dụng | Thư mục log thực tế của Nexus | Cấu hình log và danh sách file tại runtime |
| Log container | Storage của Docker/container runtime/node | Cấu hình log driver/rotation trên host hoặc cluster |
| Temporary/scratch | `java.io.tmpdir`, thư mục tạm của app/OS tùy cấu hình | Tham số JVM, runtime và filesystem |
| Backup/snapshot | Kho backup độc lập | Chính sách backup, nơi lưu và kết quả thử restore |

**Không đồng nhất thư mục với filesystem.** `/nexus-data/log` và `/nexus-data/blobs` có thể là hai thư mục trên **cùng một đĩa**; nếu log chiếm hết đĩa thì blob cũng chịu ảnh hưởng. Chỉ khi có mount riêng hoặc backend khác thì chúng mới có dung lượng/quota độc lập.

### Sơ đồ quan hệ logic

~~~mermaid
flowchart TD
    CI["CI publish / client download"] --> NX["Nexus Repository"]
    NX --> BS["Blob store: nội dung artifact"]
    NX --> DB["Database / metadata"]
    NX --> LG["Application logs"]
    NX --> TMP["Temporary / scratch"]
    BS --> BSV["Filesystem / object storage"]
    DB --> DBV["Local volume hoặc DB service ngoài"]
    LG --> LGV["File volume hoặc log platform"]
    TMP --> TV["Scratch filesystem / ephemeral storage"]
~~~

Sơ đồ là mô hình lập kế hoạch, không áp đặt rằng bốn vùng phải nằm trên bốn đĩa vật lý. Mỗi lớp có nhu cầu về dung lượng, hiệu năng, độ bền và khả năng phục hồi khác nhau.

## 4. Nguyên tắc tổ chức storage theo workload

### 4.1. Ưu tiên độ bền và tính nhất quán cho blob cùng database

Blob store và database phải được bảo vệ theo chính sách sao lưu nhất quán. Việc chỉ khôi phục blob mà thiếu metadata, hoặc chỉ khôi phục database mà không còn blob tương ứng, có thể khiến repository không phục vụ được artifact đúng cách.

Đặc tính cần quan tâm:

- **Độ bền:** mất container/Pod không làm mất dữ liệu thiết yếu; dùng volume/PVC hoặc dịch vụ ngoài phù hợp.
- **Hiệu năng I/O:** upload/download tạo tải đọc ghi blob; database nhạy với độ trễ, độ ổn định và khả năng hoàn tất ghi.
- **Khả năng mở rộng:** có thể tăng dung lượng theo tăng trưởng mà không phải sửa/xóa thủ công dữ liệu nội bộ.
- **Sao lưu/khôi phục:** giải pháp phải khớp kiểu database, blob store và phiên bản Nexus.
- **Quyền truy cập:** user chạy Nexus được cấp quyền cần thiết trên data directory; tài khoản quản trị backup có quyền theo chính sách riêng.

Không mặc định có thể đặt data directory trên mọi NFS/shared filesystem: cần đối chiếu khả năng hỗ trợ về khóa file, quyền, độ trễ và phiên bản Nexus. Cũng không chạy nhiều Nexus độc lập cùng ghi một data directory nếu không có kiến trúc HA được hỗ trợ.

### 4.2. Kiểm soát log và scratch để tránh làm đầy vùng dữ liệu chính

Tách log/scratch thành filesystem hoặc quota riêng có thể giới hạn tác động khi chúng tăng đột biến, nhưng chỉ thực hiện khi **đường dẫn và cách mount được sản phẩm hỗ trợ**. Mount vào một thư mục con đã có dữ liệu sẽ che khuất dữ liệu bên dưới nếu chưa di chuyển đúng cách.

Các phương án đáng cân nhắc:

- Giới hạn thời gian/kích thước log bằng cơ chế rotation của ứng dụng hoặc hệ thống logging.
- Chuyển log runtime sang hệ thống tập trung và đặt retention trên nền tảng logging.
- Gắn scratch vào vùng có dung lượng dành riêng nếu cấu hình ứng dụng/JVM cho phép.
- Với Kubernetes, theo dõi `ephemeral-storage` của node và Pod; quota `emptyDir` chỉ phù hợp cho **dữ liệu tạm thật sự**, không áp dụng cho blob/database.
- Nếu giữ mọi dữ liệu trên một volume vì đơn giản vận hành, phải có cảnh báo dung lượng và dự trù không gian đỉnh cho log/scratch.

### 4.3. Phân chia theo loại repository và chính sách lưu giữ

| Workload | Xu hướng phát sinh dung lượng | Quy tắc vận hành |
| --- | --- | --- |
| Maven hosted release | Phiên bản phát hành ổn định | Giữ theo vòng đời hỗ trợ và yêu cầu rollback; hạn chế ghi đè |
| Maven hosted snapshot | Bản phát triển được CI publish thường xuyên | Dùng retention/cleanup riêng cho snapshot |
| npm hosted | Nhiều phiên bản package nội bộ | Theo dõi số phiên bản và dependency đang dùng |
| Docker hosted | Layer, manifest và tag/digest | Đánh giá layer dùng chung, bản deploy hiện tại và digest cần rollback trước khi cleanup |
| Maven/npm/Docker proxy | Nội dung upstream được cache | Theo dõi tỷ lệ cache, tuổi dữ liệu và policy xóa cache phù hợp |
| Group repository | Tổng hợp endpoint đọc | Không cộng thêm nguyên xi dung lượng toàn bộ hosted/proxy thành viên như thể group chứa bản sao mới |

Chính sách dọn snapshot/cache không nên áp dụng đồng loạt lên release đang vận hành ở production. Dữ liệu cần giữ còn phụ thuộc quy trình phát hành và quy định của tổ chức.

## 5. Ước lượng dung lượng trước khi triển khai

Có thể chia nhu cầu thành bốn nhóm rồi cộng phần dự phòng. Một mô hình đơn giản:

~~~text
Blob dự kiến ≈ dung lượng hosted còn giữ + dung lượng proxy cache còn giữ
Database ≈ dữ liệu hiện có + tăng trưởng metadata/chỉ mục/WAL dự kiến
Logs ≈ tốc độ sinh log × số ngày giữ
Temporary ≈ nhu cầu tệp tạm lớn nhất khi các tác vụ chạy đồng thời

Tổng sử dụng dự kiến ≈ Blob + Database + Logs + Temporary + overhead khác

Dung lượng cần cấp cho một filesystem
    ≥ Tổng sử dụng dự kiến trên filesystem đó / Mức sử dụng mục tiêu
~~~

Ví dụ: tổ chức chọn **mức sử dụng mục tiêu 80%**, để còn 20% capacity dự phòng. Đây là **giả định lập kế hoạch**, không phải ngưỡng bắt buộc cho mọi hệ thống; có thể cần dự phòng lớn hơn để hấp thụ tăng trưởng, backup, hoạt động bảo trì hoặc dung lượng được backend cấp phát không đồng nhất.

### 5.1. Ví dụ tính nhanh

Giả sử:

- CI tạo **25 bản build/ngày**, mỗi bản có artifact cần giữ khoảng **200 MiB**.
- Giữ các artifact kiểu này **14 ngày**; chưa tính artifact release giữ lâu.
- Cache proxy tại thời điểm cao điểm khoảng **15 GiB**.
- Database và chỉ mục chiếm khoảng **10 GiB**, logs theo retention khoảng **5 GiB**.
- Cần **8 GiB** scratch trong thời gian thao tác cao điểm.

Ước lượng hosted:

~~~text
25 × 200 MiB × 14 = 70.000 MiB ≈ 68,4 GiB
~~~

Nếu bốn nhóm **cùng dùng một filesystem**, tổng sử dụng có thể đạt:

~~~text
68,4 GiB + 15 GiB + 10 GiB + 5 GiB + 8 GiB ≈ 106,4 GiB
Dung lượng để mức sử dụng không quá 80%:
106,4 GiB / 0,80 ≈ 133 GiB
~~~

Đây chỉ là mô hình minh họa; chưa có phần release dài hạn, backup snapshot tạm, thay đổi kích thước image, overhead filesystem, khác biệt cache thực tế và tăng trưởng tương lai. Với production, nên dùng số liệu quan sát từ workload thật, thêm biên an toàn và đối chiếu yêu cầu hiệu năng.

**Nếu database, blob, log hoặc temp nằm trên các volume riêng**, phải tính và cấp dự phòng **cho từng filesystem**. Không thể lấy tổng 133 GiB rồi phân phối tùy ý mà bỏ qua đỉnh sử dụng riêng của scratch hoặc WAL.

### 5.2. Mô hình tăng trưởng theo chu kỳ

Bảng ghi nhận dung lượng hàng tuần giúp dự báo thời điểm chạm ngưỡng:

| Nhóm | Dung lượng hiện tại | Tăng trưởng/tuần | Thời gian giữ | Dự báo/điểm cần hành động |
| --- | --- | --- | --- | --- |
| Hosted releases | Đo thực tế | Số bản mới × kích thước bình quân | Theo chính sách phát hành | Tăng capacity hoặc điều chỉnh chính sách phát hành |
| Hosted snapshots | Đo thực tế | Dựa vào số build × kích thước | Vòng đời snapshot | Điều chỉnh cleanup sau khi kiểm tra sử dụng |
| Proxy cache | Đo thực tế | Theo nhu cầu dependency mới | Theo chính sách cache | Xem upstream/cache, giới hạn tồn đọng |
| Database | Đo thực tế | Chỉ mục, metadata, WAL | Gắn vòng đời dữ liệu | Theo dõi capacity và maintenance |
| Logs | Đo thực tế | Dung lượng log/ngày | Ví dụ theo retention được phê duyệt | Rotation và chuyển log tập trung |
| Temp | Đo đỉnh | Burst theo tác vụ đồng thời | Chỉ khi công việc cần | Dự trù peak; tránh đầy đột ngột |

Đặt câu hỏi vận hành: “Với tốc độ tăng trưởng quan sát được, filesystem sẽ đạt ngưỡng cảnh báo sau bao lâu?”. Dự báo này thường có ích hơn việc chỉ nhìn phần trăm sử dụng tại một thời điểm.

## 6. Áp dụng trên Linux, Docker và Kubernetes

### 6.1. Linux hoặc VM

Với cài đặt trực tiếp, tìm **data/work directory của phiên bản Nexus đang chạy** trong cấu hình dịch vụ. Xác định đây là filesystem nào và có mount tự động khi boot hay không. Không lẫn thư mục chứa chương trình với data directory.

Ví dụ lệnh kiểm tra theo đường dẫn **minh họa**:

~~~bash
# Đổi /srv/nexus/data thành đường dẫn data directory thật sự.
df -h /srv/nexus/data
df -i /srv/nexus/data
findmnt -T /srv/nexus/data
du -sh /srv/nexus/data
~~~

- `df -h` kiểm tra dung lượng block.
- `df -i` kiểm tra inode: có thể hết inode dù dung lượng tính theo byte còn.
- `findmnt -T` giúp xem filesystem gắn với đường dẫn.
- `du -sh` tính dung lượng file được duyệt; với hàng triệu asset, có thể tốn I/O và thời gian, nên chạy có chọn lọc ngoài giờ cao điểm.

Hệ thống nên bảo đảm mount dữ liệu có trước khi Nexus khởi động, tránh trường hợp mount thất bại khiến dịch vụ ghi nhầm vào thư mục trống trên root filesystem.

### 6.2. Docker

Image Nexus Repository 3 thông dụng dùng `/nexus-data` để lưu dữ liệu bền vững. Ví dụ chạy với Docker named volume:

~~~bash
NEXUS_IMAGE='sonatype/nexus3:<tag-da-kiem-tra>'
docker volume create nexus-data
docker run -d \
  --name nexus \
  --restart unless-stopped \
  --mount type=volume,source=nexus-data,target=/nexus-data \
  -p 8081:8081 \
  "$NEXUS_IMAGE"
~~~

Thay `<tag-da-kiem-tra>` bằng tag thực tế đã được phê duyệt; ví dụ chỉ minh họa mount. Khi đã chạy, kiểm tra:

~~~bash
docker inspect nexus --format '{{json .Mounts}}'
docker exec nexus sh -c 'df -h /nexus-data; df -i /nexus-data'
docker exec nexus sh -c 'id; ls -ldn /nexus-data'
docker logs --tail 100 nexus
~~~

Nếu dùng **bind mount**, vùng host cần có quyền đúng với UID/GID thực sự của image (có thể chịu ảnh hưởng bởi rootless Docker, user namespace và SELinux). Không áp dụng `chmod 777` để giải quyết nhanh lỗi ghi.

**Lưu ý log Docker:** File log do Docker log driver quản lý thường **không** nằm trong `/nexus-data`. Cần đặt giới hạn/rotation phù hợp ở cấu hình log driver của Docker, đồng thời kiểm tra file log do Nexus tạo bên trong data directory.

### 6.3. Kubernetes

Với Kubernetes, các lớp lưu trữ thường tách như sau:

| Thành phần | Phương án cần xem xét |
| --- | --- |
| Nexus `/nexus-data` | PVC/PV bền vững hoặc kiến trúc lưu trữ được sản phẩm hỗ trợ |
| Database ngoài | PVC hoặc managed database, backup/monitor riêng |
| Log stdout/stderr | Hệ thống log trên node và/hoặc log platform tập trung |
| Scratch thật sự | Ephemeral storage có giới hạn thích hợp, **chỉ khi** ứng dụng đã cấu hình đúng đường dẫn |
| Backup | Nơi lưu độc lập với volume dữ liệu đang hoạt động |

Ví dụ các lệnh giám sát cơ bản:

~~~bash
kubectl get pvc
kubectl describe pvc nexus-data
kubectl get pods -l app=nexus
kubectl describe pod <ten-pod-nexus>
kubectl exec <ten-pod-nexus> -- df -h /nexus-data
~~~

Tại đây, `nexus-data` và tên Pod là ví dụ; thay bằng tên thật. Kiểm tra cảnh báo **`DiskPressure`**, việc Pod bị evict do `ephemeral-storage`, và các sự kiện của CSI/PVC khi storage có lỗi.

PVC giữ dữ liệu qua vòng đời Pod theo chính sách storage; `emptyDir` không thể thay thế PVC cho blob hoặc database. Nếu dùng `ReadWriteOnce`, vẫn cần tránh nhiều instance độc lập ghi cùng data directory. Điều kiện triển khai HA phải theo kiến trúc được Sonatype hỗ trợ, không suy ra từ việc storage có thể được mount nhiều nơi.

## 7. Cleanup và retention: giảm dung lượng đúng cách

### 7.1. Dọn theo chính sách repository

Một số điểm phân biệt:

- **Maven snapshot:** thường có vòng đời ngắn và có thể dùng chính sách cleanup phù hợp.
- **Maven release:** thường cần giữ lâu để rollback; không xóa chỉ vì ít được tải gần đây.
- **npm package:** cần kiểm tra các phiên bản đang được ứng dụng phụ thuộc; việc dọn phải tuân thủ chính sách phát hành.
- **Docker image:** tag có thể tham chiếu tới digest; cần giữ bản đang deploy và bản rollback, không lấy số lượng tag làm đại diện chính xác cho bytes có thể thu hồi.
- **Proxy cache:** có thể dọn cache ít dùng theo chính sách để giảm tồn đọng, chấp nhận rằng lần tải sau có thể cần truy cập upstream.

Group repository hợp nhất endpoint đọc; không có lý do cộng thêm “dung lượng group” giống như một kho chứa bản sao thứ tư.

### 7.2. Xóa logic và thu hồi dung lượng vật lý

Ở nhiều cấu hình Nexus, **xóa component/asset hoặc chạy cleanup chưa chắc lập tức làm dung lượng filesystem giảm tương ứng**. Việc thu hồi blob không còn tham chiếu và compact/maintenance có thể phụ thuộc tác vụ riêng, phiên bản và loại blob store.

Quy trình nên là:

1. Xem trước/đánh giá policy theo yêu cầu nghiệp vụ, đặc biệt artifact đang được triển khai.
2. Thực thi cleanup bằng cơ chế quản trị được Nexus hỗ trợ.
3. Theo dõi task log và số component/asset bị ảnh hưởng.
4. Nếu loại blob store/phiên bản yêu cầu, chạy tác vụ bảo trì/compaction tương ứng **theo tài liệu đúng phiên bản**.
5. Đo lại dung lượng thực tế; giữ đủ khoảng trống cho thao tác bảo trì, tránh chạy khi filesystem đã đầy hoàn toàn.

**Không dùng `rm -rf` trực tiếp trong thư mục blobs để giải quyết dung lượng.** Xóa file ở cấp filesystem có thể để lại metadata tham chiếu nội dung không còn tồn tại và phá hỏng repository.

### 7.3. Quản lý nhật ký và tệp tạm

- Giữ log theo thời hạn đủ cho điều tra sự cố/kiểm toán; sử dụng rotation, nén hoặc chuyển đến log platform theo chính sách.
- Tránh bật `DEBUG` dài ngày khi không còn mục tiêu điều tra. Mức log quá chi tiết vừa tốn dung lượng vừa có thể chứa dữ liệu nhạy cảm.
- Trước khi dọn tệp tạm, xác định **đúng đường dẫn, tiến trình sử dụng và vòng đời file**; chỉ dọn theo hướng dẫn vận hành hoặc khi dịch vụ đã dừng an toàn nếu cần.
- Theo dõi khu vực chứa backup/snapshot; bản backup đặt cùng filesystem với Nexus có thể làm đầy đĩa và cùng chịu rủi ro mất dữ liệu.
- Có thể thiết lập quota/giới hạn trên vùng log/scratch khi tương thích với phần mềm và storage backend.

## 8. Giám sát dung lượng: đo điều gì và cảnh báo khi nào?

Không chỉ đặt một cảnh báo `disk used > 90%`. Một bộ giám sát tối thiểu nên có:

| Chỉ số | Vì sao quan trọng | Hành động khi xấu đi |
| --- | --- | --- |
| % dung lượng và **bytes trống** trên từng filesystem | Volume nhỏ có thể hết nhanh dù % tương tự volume lớn | Tăng capacity hoặc dọn đúng dữ liệu theo policy |
| **Inode trống** (nếu filesystem áp dụng) | Không tạo file mới dù còn bytes | Xem mô hình số file nhỏ, giải pháp storage |
| **Tốc độ tăng trưởng** GiB/ngày, ngày dự kiến đầy | Phát hiện vấn đề trước khi xảy ra | Điều chỉnh retention/cấp dung lượng |
| Dung lượng **blob store** theo repository/workload | Thấy nơi tăng do hosted hoặc proxy | Xem chính sách release, snapshot, cache |
| Dung lượng **database/WAL** | Tăng vọt có thể chặn database | Kiểm tra trạng thái DB, retention, maintenance, backup |
| Dung lượng **application/container logs** | Lỗi lặp có thể làm log tăng nhanh | Tìm lỗi gốc và kiểm tra rotation |
| Đỉnh sử dụng **temporary/scratch** | Peak có thể không hiện trong số liệu trung bình | Tăng headroom/giảm concurrent workload |
| Lỗi I/O, filesystem read-only, disk latency | Có thể mất khả năng ghi trước khi đầy | Kiểm tra storage backend và sức khỏe hệ thống |
| Thành công của cleanup, backup và restore drill | Dung lượng và khả năng khôi phục đều quan trọng | Điều tra task lỗi và kiểm chứng bản sao lưu |

**Ví dụ ngưỡng ban đầu để tham khảo**, cần hiệu chỉnh theo tốc độ tăng trưởng và thời gian cấp thêm đĩa:

- Cảnh báo sớm khi filesystem vượt **70–75%**, nhất là volume tăng nhanh.
- Cảnh báo nghiêm trọng ở khoảng **85–90%** hoặc khi dự báo sẽ đầy trước lúc đội vận hành kịp xử lý.
- Có cảnh báo riêng khi bytes trống hoặc inode trống xuống thấp, ngay cả khi phần trăm sử dụng chưa đạt ngưỡng.
- Với scratch, quan sát cả **peak** vì có thể tăng rồi giảm rất nhanh giữa hai lần lấy mẫu.

Giám sát **thời gian đến khi đầy** đáng tin cậy hơn ngưỡng phần trăm đơn lẻ nếu có dữ liệu tăng trưởng ổn định. Khi tốc độ thay đổi đột ngột do một pipeline lỗi, cần cảnh báo theo tốc độ tăng ngay cả khi dung lượng hiện tại còn nhiều.

## 9. Xử lý sự cố khi dung lượng tăng hoặc hết chỗ

### 9.1. Các triệu chứng thường gặp

| Triệu chứng | Giả thuyết đầu tiên | Kiểm tra |
| --- | --- | --- |
| Maven `deploy` hoặc npm `publish` báo lỗi ghi | Blob volume gần đầy, permission hoặc lỗi I/O | Log Nexus, dung lượng/inode, trạng thái blob store |
| Docker `push` thất bại với response từ registry | Upload/metadata cần dung lượng, timeout hoặc lỗi quyền | Registry request log, data volume, các endpoint |
| Nexus có UI nhưng không tạo được repository/component | Database hoặc blob store lỗi ghi | Log, DB health, volume/quota |
| Log tăng rất nhanh | Debug logging hoặc lỗi lặp liên tục | Kiểm tra log level, request lỗi và log rotation |
| `df` báo đầy nhưng `du` thấp | File đã bị xóa nhưng còn mở, snapshot/metadata filesystem, mount khác | Kiểm tra file descriptor và lớp storage một cách thận trọng |
| Dọn package xong `df` gần như không đổi | Delete logic chưa thu hồi blob vật lý | Trạng thái cleanup/compaction đúng phiên bản |
| Pod bị evict dù PVC còn trống | `ephemeral-storage` của node/Pod đầy | Sự kiện Pod, node DiskPressure, container logs/scratch |
| PostgreSQL báo hết chỗ | DB data/WAL và backup nằm trên vùng khác Nexus volume | Đo filesystem của DB và tình trạng WAL/retention |

Không kết luận mọi lỗi HTTP `500`, `507` hay timeout đều do đầy đĩa. Cần đối chiếu log và metrics để xác định nguyên nhân.

### 9.2. Quy trình điều tra an toàn

**Bước 1 — Xác định filesystem đang lỗi.** Ghi timestamp, request và lỗi thực tế. Đo `df -h` và `df -i` trên tất cả data/DB/log/tmp mount có liên quan, không chỉ root filesystem.

**Bước 2 — Xác định nhóm tăng.** Đối chiếu biểu đồ blob, database/WAL, log và temp. Trên Linux có thể dùng `du` theo thư mục đã xác nhận nhưng lưu ý I/O khi cây thư mục rất lớn.

**Bước 3 — Giảm tác động.** Nếu đang gần đầy, hạn chế job publish không thiết yếu, kiểm tra backup và chọn biện pháp có kiểm soát: mở rộng volume, sửa log rotation, cleanup qua Nexus, hoặc chuyển log/backup theo quy trình. Không dừng/xóa ngẫu nhiên các thành phần lưu trữ đang hoạt động.

**Bước 4 — Xác minh và khôi phục.** Sau khi còn dung lượng, kiểm tra logs, tình trạng DB và blob store; thử Maven/npm/Docker publish/download bằng artifact lab; nếu có lỗi toàn vẹn, áp dụng quy trình recovery của sản phẩm.

**Bước 5 — Ngăn tái diễn.** Ghi nguyên nhân, tốc độ tăng, ngưỡng cảnh báo, retention, lịch kiểm tra restore và chủ sở hữu theo dõi.

### 9.3. Một ví dụ thực tế

Nhóm phát triển chạy CI tạo Docker image mỗi commit. Mỗi ngày có thêm nhiều tag image. Sau một tháng, volume blob của Nexus đạt mức gần đầy, còn nhóm nghĩ đã dọn đủ vì UI không còn hiển thị nhiều tag cũ.

Hướng điều tra:

1. Xác định chính xác Docker hosted repository và blob store nó dùng.
2. Kiểm tra số liệu sử dụng blob, số phiên bản/tag còn được tham chiếu và tác vụ cleanup.
3. Xác minh các image đang chạy ở staging/production và các digest cần để rollback.
4. Kiểm tra cơ chế thu hồi nội dung blob thực tế trong phiên bản Nexus đang chạy, không xóa file blob thủ công.
5. Đo `df` sau bảo trì, sửa retention để giải phóng đủ dung lượng trong những chu kỳ tiếp theo.

Đừng mặc định xóa một tag giải phóng toàn bộ kích thước image: các layer có thể được nhiều manifest dùng chung.

## 10. Sao lưu, phục hồi và nâng cấp ảnh hưởng thế nào đến kế hoạch dung lượng?

Dữ liệu Nexus thường có quan hệ giữa **database/metadata** và **blob store**. Bản backup cần nhất quán theo hướng dẫn của đúng phiên bản và kiến trúc lưu trữ.

Trước backup hoặc nâng cấp, cần tính đến:

- Kho lưu backup tách biệt với đĩa sản xuất; thời hạn giữ nhiều bản backup và chi phí truyền dữ liệu.
- Khoảng trống cho snapshot, temporary staging, thao tác migration hoặc rebuild metadata/index theo quy trình được hỗ trợ.
- Vòng đời log khi nâng cấp hoặc lỗi lặp trong lúc migration.
- Độ tăng dung lượng database hoặc WAL trong giai đoạn hoạt động bất thường.
- Độ tin cậy của restore: phải thử khôi phục và tải được artifact, không chỉ giải nén/chép thành công.
- Phương án rollback nếu quá trình nâng cấp làm thay đổi định dạng dữ liệu; không giả định phiên bản Nexus cũ luôn đọc lại được dữ liệu đã được phiên bản mới nâng cấp.

**Đặc biệt:** Việc gắn volume bền vững không thay cho sao lưu. Snapshot chỉ có ích khi bảo đảm tính nhất quán giữa các thành phần theo hướng dẫn sản phẩm; sao chép trực tiếp file của database đang ghi hoặc backup thiếu một blob store có thể tạo bộ dữ liệu không khôi phục được.

## 11. Bài thực hành: lập kế hoạch dung lượng cho artifact server

**Bối cảnh:** Công ty có ba loại workload:

- Jenkins/GitLab CI publish Maven JAR nội bộ liên tục, gồm releases và snapshots.
- npm proxy cache dependency cho các frontend builds.
- Docker hosted giữ image cho staging/production và một số bản rollback.

Đội vận hành muốn tránh dừng pipeline vì đầy ổ đĩa và cần báo cáo dung lượng theo từng nhóm.

### Nhiệm vụ A — kiểm kê

Ghi lại cho mỗi thành phần: đường dẫn thật, filesystem/volume, mức sử dụng, đơn vị đo, chủ sở hữu vận hành và tác vụ dọn.

| Thành phần | Thông tin cần điền |
| --- | --- |
| Nexus data directory | Đường dẫn, filesystem, dung lượng, inode |
| Blob store của Maven/npm/Docker | Tên blob store, repository liên quan, nơi lưu, dung lượng |
| Database | Kiểu DB theo phiên bản, local/external, WAL/chỉ mục nếu áp dụng |
| Application logs và container logs | Nguồn log, nơi lưu, rotation/retention |
| Temporary/scratch | Đường dẫn đã xác minh, peak, loại dữ liệu được phép dọn |
| Backup | Nơi lưu độc lập, lịch backup, số bản giữ, lần restore thử gần nhất |

### Nhiệm vụ B — dự báo

Dựa trên số đo bảy hoặc mười bốn ngày gần nhất, ước lượng:

1. Dung lượng hosted tăng theo build/ngày và retention.
2. Cache proxy tăng bao nhiêu, có ổn định sau cleanup không.
3. Database/logs/tmp có cùng filesystem với blob hay nằm ở volume riêng.
4. Mức sử dụng dự báo của từng filesystem sau 30 ngày.
5. Mốc cần hành động nếu tốc độ tăng làm hệ thống đầy trước khi có thể mở rộng storage.

### Nhiệm vụ C — thực nghiệm trong môi trường lab

1. Kiểm tra `df -h`, `df -i`, `findmnt` hoặc công cụ tương đương trên volume của Nexus.
2. Publish một Maven artifact thử nghiệm, push một Docker image lab nhỏ và đo dung lượng sau mỗi thao tác.
3. Dùng proxy tải một dependency chưa có trong cache; so sánh blob/cache trước và sau.
4. Thực hiện cleanup qua chức năng quản trị được hỗ trợ đối với **dữ liệu thử nghiệm có thể xóa**, ghi nhận chênh lệch giữa component bị xóa và dung lượng vật lý thu hồi.
5. Kiểm tra log rotation, hạn mức scratch và các cảnh báo khi dung lượng tiến gần ngưỡng thử nghiệm.
6. Thử backup/restore theo tài liệu sản phẩm trong môi trường riêng, xác nhận tải lại artifact sau restore.

### Câu hỏi tự đánh giá

1. Nếu `/nexus-data` còn trống nhưng PostgreSQL trả lỗi hết dung lượng, bạn cần kiểm tra đâu?
2. Vì sao tổng kích thước các Docker image tags không nhất thiết bằng bytes blob vật lý?
3. Nếu đã xóa snapshot trên UI, vì sao `df -h` có thể chưa giảm?
4. Tại sao không thể dùng `emptyDir` làm nơi lưu database và blob store lâu dài?
5. Vì sao logs và scratch có thể cần dự trù khác nhau dù đều không phải artifact để phát hành?
6. Nếu log Docker nằm ngoài `/nexus-data`, chính sách xoay vòng file log của Nexus có đảm bảo root filesystem của host không đầy không?
7. Việc sao lưu các file blob mà bỏ metadata/database có thể gây lỗi gì sau khi restore?

## 12. Ghi nhớ

- **Dữ liệu Nexus có nhiều nhóm dung lượng:** blob/artifact, database/metadata, logs và temporary/scratch. Mỗi nhóm có tốc độ tăng, yêu cầu I/O và vòng đời khác nhau.
- **Nắm đường dẫn và filesystem thật trước khi cấp dung lượng.** Hai thư mục khác tên vẫn có thể dùng chung một ổ đĩa. Database hoặc object blob store bên ngoài phải giám sát riêng.
- **Lập kế hoạch theo retention, lưu lượng build, cache, đỉnh scratch và khoảng trống dự phòng** trên từng filesystem; dùng số liệu tăng trưởng để dự báo thời điểm đầy.
- **Cleanup phải qua cơ chế được Nexus hỗ trợ.** Xóa logic chưa chắc thu hồi ngay dung lượng blob vật lý; không xóa trực tiếp file nội bộ của Nexus.
- **Log rotation và giới hạn scratch** giúp bảo vệ ổ đĩa; log container có thể nằm ngoài volume Nexus.
- **Sao lưu nhất quán cả metadata/database và blob** và diễn tập restore trước khi phải xử lý sự cố production.
