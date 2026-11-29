# Tạo và bảo vệ snapshot etcd theo mô hình cụm tự quản

Trong một cụm Kubernetes **tự quản**, đội vận hành phải chịu trách nhiệm sao lưu và phục hồi dữ liệu của **etcd**, kho lưu trữ trạng thái có tính nhất quán cao mà Kubernetes API server sử dụng. Một sự cố mất dữ liệu etcd có thể làm control plane không còn biết Deployment, Service, ConfigMap, Secret, RBAC, PVC và nhiều tài nguyên API khác đang tồn tại ở trạng thái nào. Những Pod còn chạy trên worker node có thể tiếp tục xử lý một phần lưu lượng trong thời gian ngắn, nhưng không thể coi cụm vẫn vận hành bình thường khi API server không truy cập được etcd.

Bài thuộc chương **Sao lưu và phục hồi** của học phần **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Bài tập trung vào snapshot nhất quán của etcd, bảo vệ bản sao lưu và kiểm chứng khả năng khôi phục control plane theo nguyên tắc **trạng thái mong muốn**. Nội dung liên hệ tới các workload Pod/Deployment/Service, mạng, lưu trữ, scheduling, RBAC và autoscaling: muốn những controller đó tiếp tục reconcile sau thảm họa, cần phục hồi đúng dữ liệu API và những thành phần hệ thống phụ thuộc. Các bước ghi/khôi phục thực tế cần được thử ở môi trường cách ly trước khi đưa vào runbook production.

Sau bài học, người học có thể:

- Phân biệt cụm etcd dạng **stacked** và **external**, xác định member/endpoint, kiểm tra sức khỏe và quorum.
- Tạo snapshot nhất quán qua `etcdctl snapshot save`, đọc metadata snapshot bằng `etcdutl` và tạo checksum để phát hiện hỏng dữ liệu trong vận chuyển/lưu trữ.
- Xây dựng chính sách lưu trữ dựa trên RPO/RTO, mã hóa, phân quyền, lưu bản sao ngoài cụm và kiểm tra phục hồi định kỳ.
- Hiểu cách `etcdutl snapshot restore` tạo cụm logic mới, ý nghĩa của member name/peer URL, revision bump và watch compaction trong Kubernetes.
- Phân biệt phục hồi toàn bộ etcd sau thảm họa với xử lý một member hỏng khi cluster vẫn còn quorum.
- Xác nhận API server, controller, workload và các phụ thuộc lưu trữ hoạt động sau phục hồi; chỉ ra phần dữ liệu không nằm trong snapshot etcd.

## 1. etcd giữ dữ liệu gì và không giữ dữ liệu gì?

etcd lưu phần lớn trạng thái của Kubernetes API dưới dạng key/value: khai báo workload, thông tin Service/EndpointSlice, Secret, ConfigMap, RBAC, namespace, PV/PVC và trạng thái các controller cập nhật vào API. Khi API server được cấu hình mã hóa Secret ở tầng lưu trữ, dữ liệu tương ứng được mã hóa **trước khi ghi vào etcd**, và khóa/cấu hình giải mã liên quan có thể nằm **ngoài etcd** trên host control plane.

| Thành phần | Snapshot etcd có chứa? | Hệ quả cần tính vào kế hoạch khôi phục |
| --- | --- | --- |
| Deployment, StatefulSet, DaemonSet, Job, Service, Ingress/Gateway, HPA, RBAC | Có trạng thái API được lưu trong etcd | Controller có thể khôi phục reconciliation khi các thành phần liên quan hoạt động trở lại |
| Secret/ConfigMap | Có giá trị lưu trong API; cách mã hóa phụ thuộc cấu hình cluster | Bản snapshot rất nhạy cảm; cần bảo vệ cùng mức với dữ liệu bí mật production |
| PV/PVC object | Có metadata khai báo và trạng thái API | **Không** đồng nghĩa có dữ liệu thực bên trong volume |
| Nội dung PersistentVolume, ổ đĩa của database, object storage | Không | Cần snapshot/backup dữ liệu ứng dụng riêng, đồng bộ về thời điểm và cách phục hồi |
| Chứng chỉ PKI, private key của control plane trên host, kubeconfig, manifest static Pod | Thường không | Cần sao lưu bộ cấu hình/khóa bên ngoài etcd theo chính sách riêng |
| EncryptionConfiguration và khóa mã hóa Secret tại API server | Không nếu lưu ở file ngoài etcd | Thiếu khóa phù hợp có thể khiến API server không đọc được Secret sau phục hồi |
| Dữ liệu local `emptyDir`/container filesystem, log chỉ nằm trên node | Không | Không thể lấy lại chỉ từ etcd snapshot |
| Hạ tầng LB, DNS ngoài cluster, network/cloud policy | Không đầy đủ, hoặc hoàn toàn không | Phục hồi control plane cần kiểm tra đường vào và phụ thuộc bên ngoài |

**Snapshot etcd không thay thế backup ứng dụng.** Ví dụ restore trạng thái PVC về ngày hôm qua nhưng volume database vẫn là dữ liệu hôm nay có thể tạo sai lệch metadata, finalizer, binding hoặc dữ liệu. Cần xác định điểm khôi phục và thứ tự phục hồi giữa etcd, CSI/PV, database và hệ thống bên ngoài. Với dữ liệu nghiệp vụ, giải pháp tốt thường gồm backup ứng dụng nhất quán, log phục hồi điểm thời gian (PITR) nếu được hỗ trợ, cùng kiểm thử restore riêng.

## 2. Kiến trúc etcd trong cụm tự quản

### 2.1. Stacked và external topology

```text
Stacked (etcd chạy trên các control-plane node)

 control-plane-1          control-plane-2          control-plane-3
 +----------------+      +----------------+      +----------------+
 | kube-apiserver |      | kube-apiserver |      | kube-apiserver |
 | etcd member 1  |<---->| etcd member 2  |<---->| etcd member 3  |
 +----------------+      +----------------+      +----------------+

External (etcd chạy trên host/pool riêng)

 control-plane nodes: kube-apiserver ---> etcd member 1
                                  \-----> etcd member 2
                                  \-----> etcd member 3
```

- **Stacked etcd:** thường gặp với `kubeadm`; mỗi control-plane node có static Pod `etcd` và dữ liệu ở hostPath như `/var/lib/etcd`. Tệp manifest hay nằm tại `/etc/kubernetes/manifests/etcd.yaml`; đường dẫn thực phải được xác minh trên cluster.
- **External etcd:** API server kết nối cụm etcd được quản lý riêng. Quản trị viên phải nhận diện service unit/Pod, endpoint, TLS, data directory, vị trí chứng chỉ và cách khởi động ở các host etcd; không giả định manifest kubeadm stacked áp dụng cho external topology.
- **Dịch vụ Kubernetes được quản lý bởi cloud:** nhiều nhà cung cấp chịu trách nhiệm etcd; quy trình `etcdctl snapshot save` tại host control plane thường không có quyền hoặc không áp dụng. Bài này dành cho **cụm tự quản có quyền kiểm soát etcd**.

### 2.2. Quorum và phạm vi của một snapshot

etcd sử dụng cơ chế đồng thuận Raft. Khi cần ghi dữ liệu, cụm phải có **đa số voting members** có thể giao tiếp. Với 3 voting members cần 2 để giữ quorum; với 5 members cần 3. Nếu mất quorum, API server thường không thể cập nhật trạng thái như bình thường.

| Voting members | Quorum | Số member có thể mất mà vẫn giữ quorum |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

Snapshot logic tạo qua `etcdctl snapshot save` từ **một member khỏe** chứa bản sao của dữ liệu nhất quán được member đó biết tới. Không cần nối các snapshot lấy ở cả ba member để tạo đủ bộ dữ liệu; các member đồng thuận trên cùng logical keyspace. Dù vậy, lịch sao lưu nên theo dõi leader, replication health và tiến độ snapshot để tránh backup từ một thành viên lỗi hoặc quá chậm.

Phân biệt hai dạng sự cố:

1. **Một member mất nhưng cụm còn quorum:** thường nên sửa host hoặc thay member bằng quy trình `member remove`/`member add` và đồng bộ lại từ member khỏe, theo hướng dẫn etcd và kế hoạch của nền tảng. Không lấy snapshot cũ để restore riêng một member vào cụm đang chạy.
2. **Mất toàn bộ dữ liệu hoặc không còn khả năng phục hồi quorum đáng tin cậy:** có thể cần **disaster recovery** bằng snapshot để dựng **một cụm etcd logic mới**, đồng bộ việc chuyển tất cả member, kết nối API server và dữ liệu liên quan. Đây là quy trình nhiều bước, có thể mất những thay đổi từ sau thời điểm snapshot.

Không dùng restore snapshot như một biện pháp sửa mọi lỗi etcd. Các sự cố disk full, mạng giữa member, certificate hết hạn, quota backend, latency I/O hoặc mất một host có thể có cách khắc phục ít rủi ro và ít mất dữ liệu hơn.

## 3. Xác định RPO, RTO và thiết kế chính sách snapshot

**RPO (Recovery Point Objective)** là lượng dữ liệu/tình trạng API tối đa có thể chấp nhận mất do khôi phục từ điểm cũ; **RTO (Recovery Time Objective)** là thời gian mục tiêu để dịch vụ được phục hồi ở mức chấp nhận được. RPO ảnh hưởng đến chu kỳ snapshot; RTO phụ thuộc phát hiện sự cố, lấy snapshot/khóa, khởi tạo etcd, API server, controller, network và xác minh ứng dụng.

Ví dụ: nếu yêu cầu RPO khoảng 1 giờ, chỉ chụp snapshot mỗi đêm là không đáp ứng. Có thể đặt lịch mỗi 30 phút hoặc mỗi giờ tùy thời gian thực thi, rủi ro mất lịch và chính sách, kết hợp kiểm tra bản sao đã **thực sự tải thành công ra kho lưu trữ ngoài cluster**. Lịch backup chỉ là một phần của RPO: snapshot cuối chưa được upload hoặc không giải mã được vẫn không thể dùng.

| Câu hỏi thiết kế | Quyết định thực tế cần ghi vào runbook |
| --- | --- |
| Cần khôi phục về thời điểm gần nhất bao lâu? | RPO, lịch snapshot, ngưỡng cảnh báo tuổi snapshot cuối |
| Cần phục hồi ứng dụng trong bao lâu? | RTO, diễn tập với dữ liệu và topology tương đương production |
| Nếu mất toàn bộ vùng/cluster? | Lưu bản sao ngoài failure domain và kiểm soát quyền truy cập độc lập |
| Nếu snapshot bị lỗi hoặc bị mã độc sửa/xóa? | Nhiều thế hệ lưu trữ, immutable/versioning nếu nền tảng hỗ trợ, checksum và restore drill |
| Ai có thể đọc hoặc khôi phục? | Least privilege cho backup/restore, phân tách vai trò, audit truy cập |
| Snapshot chứa dữ liệu bí mật gì? | Mã hóa lúc lưu/truyền, khóa KMS/vault, chính sách vòng đời và hạn chế log |
| Có đủ để phục hồi cả ứng dụng? | Backup PKI/EncryptionConfiguration và dữ liệu PV/database riêng, mapping phiên bản |

Ví dụ một chính sách minh họa: snapshot **mỗi 1 giờ**, lưu các bản theo giờ trong **48 giờ**, bản theo ngày trong **14 ngày** và bản theo tuần trong **8 tuần**, sao chép đến vùng hoặc tài khoản lưu trữ được tách quyền, kiểm tra checksum mỗi lần tải và diễn tập restore theo quý. Đây **không phải chuẩn mặc định**; phải điều chỉnh theo RPO/RTO, yêu cầu lưu trữ, chi phí và thời gian kiểm thử thực tế. Không để toàn bộ bản backup chỉ trên chính node/cụm sắp mất.

## 4. Preflight trước khi snapshot: đúng cluster, endpoint và phiên bản

### 4.1. Tìm endpoint và TLS của etcd

Với cluster kubeadm stacked phổ biến, etcd member nhận kết nối client qua HTTPS cổng 2379, peer replication qua cổng 2380. Cổng, địa chỉ và đường dẫn chứng chỉ có thể khác trên cluster khác. Trên **control-plane host đã được cấp quyền** (không phải máy bất kỳ có `kubectl`), xác minh manifest/static Pod hoặc cấu hình service thực tế:

```bash
# Ví dụ trên host control-plane của kubeadm stacked etcd:
sudo grep -E -- '--(listen-client-urls|advertise-client-urls|data-dir|cert-file|trusted-ca-file)' \
  /etc/kubernetes/manifests/etcd.yaml

kubectl -n kube-system get pods -o wide
```

Lệnh `grep` chỉ nhằm đọc **tham số đường dẫn/cổng**, không in nội dung private key. Nếu dùng external etcd, hãy xem cấu hình của dịch vụ etcd trên host/pool tương ứng và các endpoint `--etcd-servers` của API server. Không mở cổng client etcd ra Internet để chạy backup; ưu tiên thực hiện trên host đáng tin cậy hoặc qua kênh quản trị được kiểm soát.

Trong kubeadm, một bộ chứng chỉ thường có tại:

- CA: `/etc/kubernetes/pki/etcd/ca.crt`;
- chứng chỉ client health check: `/etc/kubernetes/pki/etcd/healthcheck-client.crt`;
- khóa client tương ứng: `/etc/kubernetes/pki/etcd/healthcheck-client.key`.

Đây là **đường dẫn ví dụ theo kubeadm**, phải đối chiếu file thực tế và quyền/Extended Key Usage phù hợp. Không copy khóa vào repository, biến môi trường chứa giá trị PEM, output CI hoặc ticket. File đường dẫn trong lệnh không làm lộ giá trị khóa nếu thực thi đúng; log `set -x` hoặc công cụ giám sát process có thể làm lộ tham số khác nên vẫn cần chính sách bí mật.

### 4.2. Kiểm tra tình trạng member trước khi sao lưu

Ví dụ trên một control-plane host có sẵn `etcdctl` tương thích:

```bash
export ETCDCTL_API=3
export ETCD_ENDPOINT='https://127.0.0.1:2379'
export ETCD_CACERT='/etc/kubernetes/pki/etcd/ca.crt'
export ETCD_CERT='/etc/kubernetes/pki/etcd/healthcheck-client.crt'
export ETCD_KEY='/etc/kubernetes/pki/etcd/healthcheck-client.key'

etcdctl --endpoints="$ETCD_ENDPOINT" \
  --cacert="$ETCD_CACERT" --cert="$ETCD_CERT" --key="$ETCD_KEY" \
  endpoint health

etcdctl --endpoints="$ETCD_ENDPOINT" \
  --cacert="$ETCD_CACERT" --cert="$ETCD_CERT" --key="$ETCD_KEY" \
  endpoint status --write-out=table

etcdctl --endpoints="$ETCD_ENDPOINT" \
  --cacert="$ETCD_CACERT" --cert="$ETCD_CERT" --key="$ETCD_KEY" \
  member list --write-out=table
```

Các biến trên chỉ chứa **đường dẫn file** và endpoint, không chứa private-key PEM. Nếu gọi từ container/host khác, phải điều chỉnh mount/đường dẫn chứng chỉ; `127.0.0.1` chỉ đúng nếu CLI chạy trên máy hoặc không gian network đang lắng nghe cổng đó. `member list` yêu cầu quyền vận hành thích hợp. Kiểm tra `etcdctl version` và `etcdutl version`; bộ công cụ nên tương thích với phiên bản etcd trong cụm.

`endpoint health` và `endpoint status` thành công là tín hiệu tốt, **không bảo đảm** snapshot sắp được tạo sẽ upload/restore được. Nếu cluster đang mất quorum, trả lỗi TLS hoặc có member lệch/không ổn định, phải đánh giá tình trạng và đường phục hồi trước khi tiếp tục; đừng thao tác member membership ngẫu hứng chỉ để làm cho snapshot thành công.

## 5. Tạo snapshot nhất quán bằng `etcdctl snapshot save`

`etcdctl snapshot save` dùng endpoint client của etcd để tạo **snapshot nhất quán** mà không yêu cầu tắt cluster. Lấy snapshot từ một member khỏe; tên file nên chứa thời điểm UTC, cluster identifier và metadata cần truy vết, nhưng không chứa dữ liệu bí mật.

```bash
# Chạy trong cùng shell đặc quyền đã được phê duyệt, có quyền đọc cert và ghi backup.
umask 077
install -d -m 0700 /var/backups/etcd

SNAPSHOT_FILE="/var/backups/etcd/etcd-$(date -u +%Y%m%dT%H%M%SZ).db"

etcdctl --endpoints="$ETCD_ENDPOINT" \
  --cacert="$ETCD_CACERT" --cert="$ETCD_CERT" --key="$ETCD_KEY" \
  snapshot save "$SNAPSHOT_FILE"
```

Các biến `ETCD_ENDPOINT`, `ETCD_CACERT`, `ETCD_CERT`, `ETCD_KEY` được đặt như mục 4 **trong cùng phiên shell đặc quyền**. Nếu chạy bằng tài khoản backup riêng, phải cấp đúng quyền đọc cert/ghi thư mục theo chính sách và điều chỉnh đường dẫn; không chạy lẫn hai user khiến biến môi trường bị mất hoặc file snapshot không ghi được. Không dùng `chmod 777` để vượt lỗi quyền.

`snapshot save` tạo file trên **máy chạy lệnh**, không tự sao chép sang vùng dự phòng. Không thay bằng việc copy trực tiếp `/var/lib/etcd/member/snap/db` khi etcd đang hoạt động: raw copy có thể thiếu dữ liệu WAL mới nhất, và tính toàn vẹn/metadata khôi phục khác với snapshot qua API. Sao chép nguyên thư mục dữ liệu đang chạy cũng dễ tạo một bản sao không nhất quán nếu thiếu cơ chế filesystem snapshot đúng cách.

### 5.1. Xác minh snapshot vừa tạo

```bash
etcdutl snapshot status "$SNAPSHOT_FILE" --write-out=table
sha256sum "$SNAPSHOT_FILE" > "$SNAPSHOT_FILE.sha256"
sha256sum --check "$SNAPSHOT_FILE.sha256"
ls -lh "$SNAPSHOT_FILE" "$SNAPSHOT_FILE.sha256"
```

`etcdutl snapshot status` hiển thị metadata như hash/revision, số key và tổng kích thước khi công cụ hỗ trợ; không nên dùng `revision` làm thời gian chính xác của snapshot. `sha256sum` tạo checksum **để phát hiện file bị thay đổi** khi truyền/lưu. Checksum không tự chứng minh snapshot chứa dữ liệu đúng ý nghĩa nghiệp vụ, và một checksum nằm cùng nơi với file có thể bị kẻ tấn công thay đồng thời; cần bảo vệ metadata/checksum trong hệ thống tin cậy và **thử restore**.

Tùy phiên bản, `etcdutl snapshot status` được ưu tiên thay cho lệnh `etcdctl snapshot status` cũ. Sau khi lệnh thành công, ghi metadata không nhạy cảm (thời điểm UTC, cluster, etcd version, kích thước, checksum, đường dẫn bản sao, kết quả kiểm tra). Không in `etcdctl get / --prefix` để “xem nội dung backup”: etcd có thể chứa Secret, token và các dữ liệu nhạy cảm.

### 5.2. Chuyển snapshot ra kho dự phòng

Sau khi snapshot và checksum đạt yêu cầu, tải **cả file backup và metadata/checksum** đến kho backup tách khỏi failure domain của cluster. Dùng TLS khi truyền và mã hóa lúc lưu bằng cơ chế được tổ chức quản lý (KMS/envelope encryption hoặc kho lưu trữ mã hóa). Quy định ai có quyền tải lên, đọc, xóa và phục hồi. Tách quyền xóa khỏi quyền tạo bản sao nếu nền tảng hỗ trợ; có thể dùng immutability/object lock và versioning phù hợp retention.

Luồng xử lý gợi ý cho job có lịch:

```text
Trigger theo lịch UTC
    |
    v
Kiểm tra TLS/endpoint/quorum -> snapshot save
    |
    v
Kiểm tra lệnh, kích thước, status, checksum
    |
    v
Upload mã hóa + metadata sang kho ngoài cụm
    |
    v
Xác minh bản tải lên (checksum/readback)
    |
    v
Đánh dấu backup thành công + gửi metric/cảnh báo
    |
    v
Áp dụng retention bằng cơ chế được phê duyệt
```

Không đánh dấu thành công chỉ vì `snapshot save` trả exit code 0 nếu upload thất bại. Theo dõi **tuổi bản backup cuối có thể phục hồi**, thời gian tạo/upload, lỗi quyền, dung lượng kho đích và số lần restore drill đạt. Nếu snapshot không xuất hiện quá ngưỡng RPO, cần cảnh báo vận hành.

## 6. Bảo vệ snapshot như một tài sản nhạy cảm

Một snapshot etcd có thể cho phép truy xuất Secret, credentials hoặc thông tin hạ tầng từ thời điểm chụp, kể cả khi sau đó các giá trị đã được thay trên cluster. Quản lý theo nguyên tắc:

1. **Least privilege:** tài khoản sao lưu chỉ có quyền cần thiết tới etcd endpoint, thư mục làm việc và kho backup. Chỉ nhóm được ủy quyền phục hồi mới có quyền tải/giải mã snapshot nhạy cảm. Tránh phát tán client cert admin.
2. **Mã hóa:** bảo vệ cả khi truyền và lưu; kho và khóa giải mã nên có ranh giới quyền rõ ràng. Mã hóa Secret ở API server không thay thế mã hóa **toàn bộ snapshot**, vì snapshot chứa nhiều loại đối tượng và metadata.
3. **Phân tách failure domain:** giữ ít nhất một bản ngoài host, ngoài cluster và ngoài vùng chịu sự cố chung theo yêu cầu khôi phục; tránh chỉ dựa vào PVC trong chính cluster cần cứu.
4. **Toàn vẹn:** lưu checksum và xác minh sau tải; chống ghi đè/đổi trái phép; test restore trên môi trường đã cô lập.
5. **Vòng đời:** áp dụng retention, quyền xóa và quy trình hủy dữ liệu phù hợp. Không tự động xóa bản tốt cuối cùng trước khi bản mới được xác minh.
6. **Audit:** ghi lại thời điểm, actor, mục đích và kết quả đọc/restore; không lưu nội dung snapshot hoặc private key trong log. Cân nhắc rotate credentials nếu nghi ngờ bị truy cập trái phép.
7. **Phụ thuộc khóa:** backup riêng cert/kubeconfig cần thiết, thông tin `EncryptionConfiguration` và các khóa còn dùng để giải mã dữ liệu API; quy trình lưu khóa phải độc lập với kho dữ liệu được bảo vệ.

Với môi trường demo, có thể thử lệnh trên dữ liệu giả. **Không đưa snapshot production vào laptop cá nhân hoặc cluster lab không được phê duyệt**, vì hành động đó có thể làm lộ dữ liệu thật dù chưa có ý định truy cập Secret.

## 7. Khôi phục: chọn đúng tình huống trước khi thực hiện

Snapshot restore là **thao tác thay đổi trạng thái toàn cụm**. Trước khi bắt đầu, dừng các thay đổi cấu hình không cần thiết, thông báo phạm vi sự cố, xác nhận dữ liệu nào sẽ mất do quay về thời điểm snapshot, lấy bản gốc an toàn và lập kế hoạch các hệ thống không nằm trong etcd. Nếu mất một member nhưng quorum còn hoạt động, xem lại hướng sửa member/rejoin ở mục 2, không restore toàn cluster theo phản xạ.

### 7.1. Vì sao restore tạo một cụm logic mới?

`etcdutl snapshot restore` tạo lại data directory và metadata membership để khởi tạo **cụm etcd logic mới** từ snapshot. Với cụm nhiều member, phải restore **cùng một snapshot** cho từng member đích với tên và peer URL riêng, đồng thời dùng **cùng bản khai báo initial cluster và token** để các member nhận diện nhau. Không được để các member cũ còn hoạt động tham gia lẫn với cụm mới; membership/cluster ID sẽ không tương thích và nguy cơ ghi nhầm dữ liệu rất lớn.

Nếu snapshot cũ hơn trạng thái trước sự cố, revision của Kubernetes API được quay lùi. Các informer/controller có thể đang giữ cache và resourceVersion cao hơn snapshot. Cơ chế restore được etcd hỗ trợ như `--bump-revision` kết hợp `--mark-compacted` được khuyến nghị trong bối cảnh Kubernetes để đẩy revision lên và buộc watcher làm mới cache thay vì tiếp tục tin vào trạng thái cũ. **Giá trị bump cần dựa trên tốc độ cập nhật và thời gian mất dữ liệu tối đa**, đồng thời kiểm chứng flags với đúng phiên bản `etcdutl` đang sử dụng. Đây không phải cách khôi phục những object đã thay đổi sau snapshot; các thay đổi đó có thể bị mất.

### 7.2. Mẫu phục hồi ba member trong môi trường diễn tập cách ly

Giả sử snapshot được kiểm tra ở `/secure/restore/etcd-good.db` và một cụm diễn tập có ba member:

| Member | Peer URL ví dụ | Data directory sau restore trên host |
| --- | --- | --- |
| `cp-1` | `https://10.0.0.11:2380` | `/var/lib/etcd-restored` trên host 1 |
| `cp-2` | `https://10.0.0.12:2380` | `/var/lib/etcd-restored` trên host 2 |
| `cp-3` | `https://10.0.0.13:2380` | `/var/lib/etcd-restored` trên host 3 |

Các địa chỉ IP và tên trong ví dụ **chỉ minh họa**, không được dùng nguyên trên production. Trên từng host, cần cài `etcdutl` tương thích, đặt bản snapshot được xác minh vào nơi an toàn và bảo đảm **không có etcd process đang sử dụng data directory đích**.

Ví dụ khôi phục **trên host `cp-1`** sau khi đã cô lập cụm cũ và dừng etcd của môi trường diễn tập:

```bash
etcdutl snapshot restore /secure/restore/etcd-good.db \
  --name=cp-1 \
  --initial-cluster='cp-1=https://10.0.0.11:2380,cp-2=https://10.0.0.12:2380,cp-3=https://10.0.0.13:2380' \
  --initial-advertise-peer-urls='https://10.0.0.11:2380' \
  --initial-cluster-token='restore-drill-001' \
  --data-dir='/var/lib/etcd-restored' \
  --bump-revision=1000000000 \
  --mark-compacted
```

Trên host `cp-2` và `cp-3`, lặp lại với **cùng snapshot, cùng `--initial-cluster`, cùng `--initial-cluster-token` và giá trị bump**; thay `--name` và `--initial-advertise-peer-urls` cho đúng member. `--data-dir` là đường dẫn của **host đang chạy lệnh**, vì vậy chuỗi giống nhau trên các host không đồng nghĩa ghi vào chung ổ đĩa. Không ghép dữ liệu được restore từ các snapshot khác thời điểm.

**Lưu ý về giá trị `--bump-revision`:** `1000000000` là ví dụ thường dùng để diễn đạt cách tránh watch revision quay lùi, **không phải hằng số chuẩn**. Cần xác định phiên bản etcdutl hỗ trợ và chọn ngưỡng phù hợp tần suất ghi API, tuổi snapshot và thời gian gián đoạn. `--mark-compacted` buộc các watcher cần relist; điều này giúp giảm rủi ro controller giữ cache không còn đúng. Khi restore một cluster không phải Kubernetes, việc bump/compaction có thể cần quyết định khác.

### 7.3. Điều chỉnh cách khởi động etcd và API server

Restore tạo các data directory, **không tự chạy lại static Pod hay service**. Với kubeadm stacked, kubelet giám sát `/etc/kubernetes/manifests/etcd.yaml`; muốn dừng etcd an toàn trong lúc restore phải **tạm đưa manifest ra khỏi thư mục được kubelet theo dõi**, theo runbook của nền tảng, và xác nhận tiến trình cũ đã dừng. Chỉ đổi tên file **ngay trong thư mục manifests** có thể vẫn bị kubelet nhận như một static Pod, vì kubelet quét file theo nội dung chứ không chỉ theo phần mở rộng. Cần giữ bản manifest/host data dir cũ để phân tích hoặc rollback theo quy trình, không xóa trực tiếp khi chưa chắc bản snapshot dùng được.

Trong static Pod kubeadm, lệnh chạy etcd thường có `--data-dir=/var/lib/etcd` **bên trong container** và hostPath mount từ đường dẫn trên host. Nếu phục hồi ra `/var/lib/etcd-restored` của host, phải điều chỉnh **hostPath của volume etcd-data** trỏ tới thư mục đã restore, trong khi đường dẫn dữ liệu bên trong container có thể tiếp tục là `/var/lib/etcd`. Cùng lúc phải so khớp `--name`, peer URLs, `--initial-cluster`, `--initial-cluster-token`, certificate SAN và mọi cấu hình listener/advertise liên quan với cluster được dựng lại. Không chỉnh chỉ một flag rồi giả định cấu hình đã đồng bộ.

Với external etcd, cập nhật cấu hình process/systemd/static pod trên từng host và xác nhận API server đang kết nối đúng endpoint mới qua `--etcd-servers`, TLS CA và client certificates. Trình tự khởi động cần bảo đảm **cả cụm etcd mới đạt quorum trước khi kỳ vọng API server hoạt động ổn định**. Với control plane high availability, phải phối hợp LB, thông tin chứng chỉ và địa chỉ endpoint thực tế.

Hướng dẫn trên là **mẫu diễn tập để hiểu cơ chế**; runbook production phải nêu chính xác cách dừng/kích hoạt từng process, đường dẫn dữ liệu, nguồn snapshot, ánh xạ peer URLs, quyền trên file và tiêu chí dừng cho kiến trúc cụ thể. Thao tác sai với etcd đang chạy hoặc data directory có dữ liệu thật có thể làm mất trạng thái cluster.

## 8. Kiểm tra sau restore: không chỉ xem etcd có leader

Sau khi khởi động cụm restore, dùng chứng chỉ client tương ứng để kiểm tra **tất cả member**, trạng thái leader và dữ liệu API. Ví dụ khi bộ công cụ cho phép nối tới nhiều endpoint:

```bash
etcdctl \
  --endpoints='https://10.0.0.11:2379,https://10.0.0.12:2379,https://10.0.0.13:2379' \
  --cacert="$ETCD_CACERT" --cert="$ETCD_CERT" --key="$ETCD_KEY" \
  endpoint health

etcdctl \
  --endpoints='https://10.0.0.11:2379,https://10.0.0.12:2379,https://10.0.0.13:2379' \
  --cacert="$ETCD_CACERT" --cert="$ETCD_CERT" --key="$ETCD_KEY" \
  endpoint status --write-out=table

etcdctl \
  --endpoints='https://10.0.0.11:2379' \
  --cacert="$ETCD_CACERT" --cert="$ETCD_CERT" --key="$ETCD_KEY" \
  member list --write-out=table
```

Các IP, biến TLS và CA ở đây phải tương ứng **cụm diễn tập đã phục hồi**, không tự dùng lại credentials trong môi trường không được phép. `endpoint health` không chứng minh trạng thái Kubernetes đã nhất quán với hệ thống ngoài; cần xác nhận thêm:

```bash
kubectl get --raw='/readyz?verbose'
kubectl get nodes -o wide
kubectl get namespaces
kubectl get deployments -A
kubectl get pods -A -o wide
kubectl get pvc -A
kubectl get events -A --sort-by=.lastTimestamp
```

Nếu API server chưa sẵn sàng, kiểm tra log TLS/etcd connection, cấu hình encryption provider, certificates và trạng thái static Pod trước khi đoán lỗi workload. Khi API đã sẵn sàng, kiểm tra controller-manager, scheduler, DNS, CNI/CSI, ingress, Service/EndpointSlice, HPA, RBAC và tất cả workload quan trọng. Xem tình trạng Deployment `availableReplicas` và kiểm thử request từ phía ứng dụng, không chỉ số Pod `Running`.

Các vấn đề đặc biệt sau khi quay về snapshot cũ:

- **Tài nguyên API có thể quay lại hoặc biến mất:** một Secret bị xóa/rotate, một RoleBinding bị thu hồi hoặc một Deployment được tạo sau snapshot có thể có trạng thái khác hiện tại. Đánh giá hệ quả bảo mật và đồng bộ từ GitOps/source of truth có kiểm soát.
- **Storage bên ngoài không quay về cùng thời điểm:** PV/PVC, volume thực, cloud disk và database có thể khác metadata đã restore. Cần kiểm kê chênh lệch, kiểm tra owner/finalizer và phục hồi dữ liệu bằng công cụ dành riêng cho storage/ứng dụng.
- **Client cache/watch:** informer cần relist; theo dõi lỗi `resourceVersion`, watch compaction, controller reconcile và operator trước khi mở lại mọi luồng thay đổi.
- **Credentials và certificate:** phải xác minh EncryptionConfiguration còn giải mã được các Secret trong snapshot; cân nhắc rotate credentials/ServiceAccount tokens theo chính sách nếu snapshot cũ làm sống lại giá trị đã bị vô hiệu hóa.
- **Quorum mới và topology:** `member list` phải cho thấy đúng membership; không để member của cluster cũ tự tham gia lại khi node hồi phục hoặc process được khởi động ngoài kế hoạch.

Sau khi hệ thống ổn định và đã được xác nhận, tạo **snapshot mới từ cụm đã phục hồi**, kiểm tra việc ghi ra kho dự phòng và cập nhật tài liệu sự cố. Không vội xóa các bản snapshot cũ hoặc trạng thái để điều tra khi chưa kết thúc postmortem.

## 9. Runbook tối thiểu có thể diễn tập

| Giai đoạn | Việc thực hiện | Điều kiện được chuyển bước |
| --- | --- | --- |
| Chuẩn bị | Lập sơ đồ stacked/external, member IDs, peer URLs, host data paths, CA/client cert, encryption keys, RPO/RTO | Có chủ sở hữu và bộ cấu hình/khóa dự phòng ở nơi tin cậy |
| Kiểm tra cluster | `endpoint health`, `endpoint status`, `member list`; xác nhận quorum và disk | Snapshot từ member khỏe và có khả năng ghi file |
| Chụp snapshot | `etcdctl snapshot save` trên một endpoint được chọn | Exit code thành công, file khác rỗng |
| Xác minh & bảo vệ | `etcdutl snapshot status`, checksum, upload mã hóa, readback | Có bản ngoài cụm đã xác minh, đủ metadata truy vết |
| Diễn tập restore | Cách ly môi trường; dừng etcd cũ, restore theo membership mới, khởi động và đạt quorum | Tất cả member mới khỏe, không va chạm cụm production |
| Kiểm tra Kubernetes | API server readiness, controller, resource, Secret, storage mapping, networking, workload SLO | Ứng dụng thực sự phục vụ và mục tiêu RTO được đo |
| Hoàn tất | Ghi kết quả, sửa runbook, thử cảnh báo backup, snapshot lại cluster mới nếu DR thật | Có báo cáo RPO/RTO thực tế và danh sách vấn đề còn tồn tại |

Runbook sản xuất cần có tiêu chí **dừng** rõ ràng: phát hiện đang nhìn nhầm cluster/context; snapshot thiếu checksum hoặc không giải mã được; quorum thực tế còn lành và chưa đánh giá hướng sửa một member; vị trí data directory có process đang dùng; peer URL/PKI không khớp; storage nghiệp vụ chưa có phương án; hoặc không thể xác định thời điểm dữ liệu sẽ mất. Khi gặp điều kiện đó, dừng bước phá hủy, giữ bằng chứng và đánh giá lại kế hoạch thay vì ép restore.

## 10. Tình huống thực tế và cách suy luận

### 10.1. Snapshot có file nhưng kho ngoài cụm rỗng

Job chạy `snapshot save` thành công trên control-plane node, nhưng upload object storage thất bại do credential hết hạn. Nếu node bị mất cùng với local disk thì không có bản phục hồi. **Kết luận:** đo backup thành công ở bước **xác minh readback từ kho dự phòng**; cảnh báo độ tuổi bản cuối cùng dùng được, không chỉ exit code của `etcdctl`.

### 10.2. Mất một member trong cụm ba member

Ba member từng khỏe, một host hỏng nhưng hai member còn lại vẫn phục vụ. Quorum vẫn đủ (2/3). Nên chẩn đoán host/network/storage, kiểm tra `member list` và dùng quy trình remove/re-add member theo tài liệu của phiên bản etcd và công cụ bootstrap; tránh restore snapshot cũ khiến cả cluster quay về quá khứ. Restore toàn cụm chỉ cân nhắc khi không thể khôi phục trạng thái mong muốn đáng tin cậy bằng cách giữ quorum.

### 10.3. etcd phục hồi thành công nhưng một số Secret không đọc được

Snapshot được chụp khi API server dùng encryption key `K1`; môi trường khôi phục chỉ có cấu hình/key `K2` mới. etcd vẫn khỏe vì không cần giải mã Secret ở tầng ứng dụng, nhưng API server có thể lỗi khi giải mã các đối tượng được mã hóa bằng K1. **Kết luận:** sao lưu và thử phục hồi **cả cấu hình/key mã hóa** ngoài etcd, quản lý vòng đời các key cho tới khi dữ liệu dùng key cũ được chuyển an toàn.

### 10.4. Restore xong controller bất thường hoặc workload thay đổi ngược

Snapshot có revision thấp hơn trước sự cố, trong khi client/operator từng cache trạng thái mới; các object được tạo hoặc xóa sau snapshot cũng có thể khác. Kiểm tra đã restore bằng công cụ/flags phù hợp để bump revision và mark compacted chưa, controller có relist lại không, rồi đối chiếu GitOps/source of truth và hiệu ứng dữ liệu ngoài cluster. Không tự động `apply` mọi manifest cũ hoặc bỏ qua resource conflicts khi chưa đánh giá chênh lệch.

### 10.5. Snapshot restore tốt nhưng database không khôi phục

Etcd chứa StatefulSet và PVC metadata, nhưng nội dung database nằm trên PV riêng. Pod có thể `Pending` vì volume không attach được hoặc chạy với dữ liệu lệch thời điểm. Cần backup/PITR của database và restore dữ liệu ứng dụng phù hợp; snapshot etcd chỉ giúp phục hồi **trạng thái quản lý Kubernetes**.

## 11. Câu hỏi thực hành và tiêu chí hoàn thành

1. Cluster ba etcd member bị mất một host, nhưng `endpoint health` của hai member còn lại thành công. Bạn chọn phục hồi snapshot toàn cluster hay sửa membership? Giải thích tác động đến quorum và RPO.
2. Một tổ chức yêu cầu RPO tối đa 30 phút nhưng chụp snapshot mỗi giờ và upload sang site khác sau 20 phút. Cần thay lịch/cơ chế theo dõi thế nào để đáp ứng RPO trong tình huống xấu?
3. Vì sao checksum `sha256sum` đạt không đủ kết luận snapshot sẽ phục hồi được Kubernetes? Hãy nêu ít nhất bốn điều cần kiểm chứng trong một restore drill.
4. Với etcd kubeadm stacked, phân biệt hostPath `/var/lib/etcd-restored` và `--data-dir=/var/lib/etcd` bên trong container. Điều gì xảy ra nếu chỉ restore vào thư mục mới nhưng static Pod vẫn mount thư mục cũ?
5. Sau restore etcd, PV/PVC object tồn tại nhưng Pod StatefulSet không mount được volume. Những tầng nào ngoài etcd cần khôi phục hoặc đối chiếu?
6. Vì sao việc giữ EncryptionConfiguration và khóa cũ có thể cần thiết ngay cả khi restore snapshot đã thành công và etcd đã có leader?
7. Nếu một client/controller đã quan sát resourceVersion lớn hơn snapshot, `--bump-revision` và `--mark-compacted` giúp xử lý vấn đề gì? Chúng có tái tạo được dữ liệu sau snapshot không?

### Tài liệu tham chiếu

- [Kubernetes: Operating etcd clusters](https://kubernetes.io/docs/tasks/administer-cluster/configure-upgrade-etcd/) — bối cảnh quản trị etcd cùng Kubernetes.
- [etcd: Disaster recovery](https://etcd.io/docs/v3.5/op-guide/recovery/) — snapshot restore, cấu hình member và revision bump.
- [etcd: Maintenance](https://etcd.io/docs/v3.5/op-guide/maintenance/) — kiểm tra, bảo trì và lưu ý về dữ liệu etcd.
- [Kubernetes: Encrypting Secret Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/) — vai trò cấu hình/khóa mã hóa ngoài etcd.

**Tiêu chí hoàn thành:** đội vận hành có bản snapshot etcd được tạo nhất quán, có checksum và lưu mã hóa ngoài cluster, biết RPO/RTO thực tế qua diễn tập, sở hữu khóa/cấu hình thiết yếu để phục hồi, và kiểm chứng control plane lẫn ứng dụng sau restore. Một bản `.db` xuất hiện trên ổ đĩa chỉ là **đầu ra của lệnh backup**; năng lực khôi phục được chứng minh bằng **bản sao an toàn và restore drill thành công**.
