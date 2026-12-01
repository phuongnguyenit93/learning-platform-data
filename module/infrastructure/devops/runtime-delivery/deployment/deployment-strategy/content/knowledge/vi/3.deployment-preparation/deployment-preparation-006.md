# Chuẩn bị phiên bản quay lui, bản sao lưu và phương án bảo vệ dữ liệu

Một bản phát hành chỉ sẵn sàng khi đội triển khai biết cách phục hồi nếu phiên bản mới gây lỗi. Việc giữ lại image cũ hoặc chạy `kubectl rollout undo` có thể đưa mã ứng dụng về phiên bản trước, nhưng không tự khôi phục dữ liệu đã bị thay đổi, cấu hình đã bị ghi đè hay thông điệp đã được xử lý. Vì vậy, chuẩn bị rollback phải bao gồm cả phiên bản ứng dụng, cấu hình, schema dữ liệu, bản sao lưu và quy trình xác minh sau phục hồi.

Bài học này thuộc chương **Chuẩn bị triển khai** của `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Nội dung tập trung vào cách xác định điều kiện quay lui, giữ lại các thành phần cần thiết của bản phát hành trước, thiết kế backup phù hợp với từng loại dữ liệu và thực hành khôi phục trên Kubernetes hoặc nền tảng cloud. Mục tiêu là để người vận hành có thể lựa chọn giữa rollback ứng dụng, khôi phục dữ liệu hoặc sửa tiến (roll forward) dựa trên bằng chứng.

## 1. Phân biệt rollback, restore và roll forward

Ba thao tác này giải quyết những tình huống khác nhau:

| Thao tác | Ý nghĩa | Ví dụ | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| **Rollback ứng dụng** | Đưa mã, image hoặc cấu hình triển khai về phiên bản đã biết là ổn định | Đưa Deployment từ `checkout-api:v42` về `checkout-api:v41` | Không tự đảo ngược các giao dịch hoặc migration đã chạy |
| **Restore dữ liệu** | Khôi phục dữ liệu từ backup, snapshot hoặc bản ghi giao dịch tại một thời điểm | Phục hồi database về thời điểm trước khi migration làm hỏng dữ liệu | Có thể mất các giao dịch phát sinh sau điểm khôi phục; cần đánh giá tính nhất quán và thời gian dừng ghi |
| **Roll forward** | Phát hành bản sửa mới để xử lý lỗi trong khi giữ dữ liệu hiện tại | Triển khai `v43` sửa lỗi đọc cột mới | Cần kiểm soát thay đổi và xác minh dữ liệu hiện tại vẫn hợp lệ |

Không phải sự cố nào cũng nên restore database. Nếu lỗi chỉ nằm ở mã ứng dụng và schema vẫn tương thích, rollback ứng dụng thường ít ảnh hưởng hơn. Nếu dữ liệu đã bị ghi sai hoặc xóa, chỉ đổi image không khôi phục được dữ liệu. Nếu phiên bản cũ không đọc được schema mới, rollback mã có thể làm lỗi lan rộng; khi đó cần roll forward hoặc một kế hoạch phục hồi dữ liệu đã được kiểm chứng.

Hãy trả lời ba câu hỏi trước khi chọn hành động: thành phần nào bị lỗi, dữ liệu nào đã thay đổi và phiên bản dự kiến quay lại có đọc/ghi an toàn với dữ liệu hiện tại hay không?

## 2. Đặt mục tiêu phục hồi: RTO và RPO

Kế hoạch backup cần bắt đầu từ mức tổn thất mà dịch vụ có thể chấp nhận, thay vì chọn một lịch sao lưu theo thói quen.

- **RTO (Recovery Time Objective)** là khoảng thời gian tối đa mục tiêu để khôi phục dịch vụ sau sự cố. RTO 30 phút nghĩa là quy trình phục hồi cần đưa dịch vụ về trạng thái hoạt động trong khoảng thời gian mục tiêu đó.
- **RPO (Recovery Point Objective)** là lượng dữ liệu tối đa có thể chấp nhận mất, thường được biểu đạt bằng khoảng thời gian. RPO 5 phút nghĩa là điểm dữ liệu phục hồi không được cũ hơn quá 5 phút so với thời điểm sự cố, trong phạm vi giả định của kế hoạch.

Ví dụ, một API tra cứu nội dung có thể chấp nhận RPO vài giờ, trong khi hệ thống ghi đơn hàng thường cần RPO rất thấp và quy trình khôi phục có đối soát giao dịch. Mục tiêu thực tế phải được thống nhất với chủ dịch vụ và yêu cầu nghiệp vụ; không có một giá trị RTO/RPO phù hợp cho mọi hệ thống.

| Câu hỏi lập kế hoạch | Cần xác định | Ảnh hưởng đến thiết kế |
| --- | --- | --- |
| Dịch vụ phải hoạt động lại khi nào? | RTO theo mức độ nghiêm trọng | Chọn backup, replica, standby hoặc phương án phục hồi phù hợp |
| Có thể mất bao nhiêu dữ liệu? | RPO và loại giao dịch được bảo vệ | Chọn tần suất backup, log shipping hoặc point-in-time recovery (PITR) |
| Phải phục hồi những gì? | Database, object, file, volume, queue, cấu hình và secret | Xác định phạm vi backup và thứ tự khôi phục |
| Ai quyết định và thực hiện? | Chủ dịch vụ, người trực, người phê duyệt thao tác dữ liệu | Ghi rõ trách nhiệm, quyền truy cập và kênh liên lạc |
| Làm sao biết đã phục hồi đúng? | Kiểm tra kỹ thuật và nghiệp vụ | Định nghĩa truy vấn đối soát, smoke test và tiêu chí mở lại traffic |

RTO và RPO là mục tiêu cần đo qua diễn tập. Thời gian tạo backup không phải thời gian phục hồi; một snapshot có thể được tạo nhanh nhưng việc dựng hạ tầng, nạp dữ liệu, chạy migration và kiểm tra nghiệp vụ có thể kéo dài hơn nhiều.

## 3. Giữ lại đầy đủ phiên bản có thể triển khai lại

Muốn quay lại một release, đội vận hành cần tái tạo được tổ hợp đã chạy trước đó. Chỉ lưu tên tag như `latest` hoặc `stable` là chưa đủ vì tag có thể bị trỏ sang image khác.

Với mỗi release, nên lưu một bản ghi có thể truy vết gồm:

- Image hoặc artifact bất biến, ưu tiên định danh bằng digest thay vì chỉ dựa vào tag có thể thay đổi.
- Manifest Kubernetes, Helm chart và giá trị cấu hình đã dùng; ghi nhận phiên bản chart và tham số triển khai.
- Tham chiếu tới phiên bản ConfigMap, Secret hoặc secret manager đang áp dụng. Không đưa giá trị secret thô vào log hay hồ sơ release.
- Phiên bản schema, migration đã chạy, feature flag và hợp đồng API có liên quan.
- Phiên bản của thành phần phụ thuộc quan trọng như worker, job định kỳ, gateway hoặc consumer hàng đợi.
- Thời điểm phát hành, commit/build ID, người thực hiện và kết quả kiểm tra sau phát hành.

Ví dụ, một bản ghi release có thể trỏ tới `checkout-api@sha256:...`, Helm chart `checkout-4.8.2`, bộ cấu hình `checkout-config-41` và migration `2026_11_add_delivery_address`. Khi cần rollback, người vận hành biết chính xác image và cấu hình nào cần khôi phục, đồng thời biết schema hiện tại đã đi tới đâu.

Artifact cũ phải còn được lưu trong registry và có quyền truy cập khi xảy ra sự cố. Chính sách dọn image, chart hoặc cấu hình cần tính đến khoảng thời gian rollback được cho phép. Nên thử triển khai lại artifact đã lưu trên môi trường phục hồi để phát hiện sớm image bị xóa, secret hết hạn hoặc manifest không còn phù hợp với cluster hiện tại.

## 4. Thiết kế migration để bản cũ và bản mới cùng tồn tại an toàn

Trong Rolling Update, Blue-Green và Canary, hai phiên bản ứng dụng có thể cùng chạy trong một khoảng thời gian. Chúng thường dùng chung database, cache hoặc message broker. Vì vậy, migration cần duy trì khả năng tương thích trong suốt cửa sổ phát hành và rollback.

Một phương pháp phổ biến là **expand → migrate → contract**:

1. **Expand:** Thêm cấu trúc mới theo cách tương thích ngược. Ví dụ, thêm cột `delivery_address` nhưng vẫn giữ `shipping_address`.
2. **Migrate:** Triển khai ứng dụng có thể đọc dữ liệu cũ và mới, ghi theo quy tắc chuyển tiếp đã thống nhất, sau đó backfill dữ liệu và kiểm tra tính nhất quán.
3. **Contract:** Chỉ xóa cột hoặc API cũ sau khi không còn phiên bản hay consumer nào phụ thuộc vào chúng và cửa sổ rollback đã kết thúc. Thường nên thực hiện bước này trong một release riêng.

```text
Schema A
  |
  v
Schema A + B  <---- ứng dụng cũ vẫn hoạt động
  |
  v
Backfill và xác minh dữ liệu
  |
  v
Ứng dụng mới chỉ còn dùng B
  |
  v
Hết cửa sổ rollback, xác nhận không còn consumer cũ
  |
  v
Schema B (loại bỏ A trong một thay đổi có kiểm soát)
```

Không mặc định rằng migration có lệnh `down` là có thể đảo ngược an toàn. Một lệnh `DROP COLUMN`, chuẩn hóa dữ liệu mất thông tin hoặc thay đổi định dạng không tương thích có thể không phục hồi được chỉ bằng migration ngược. Trước thay đổi phá hủy, cần có backup phù hợp, kiểm tra khả năng restore và xác định ai có quyền quyết định thực hiện.

Ngoài database quan hệ, hãy kiểm tra các hợp đồng dữ liệu khác:

- **Message queue:** Consumer cũ có đọc được message do producer mới phát ra không? Cần quản lý version schema, retry, dead-letter queue và khả năng xử lý lặp.
- **Cache:** Thay đổi cache key hoặc cấu trúc value có làm phiên bản cũ đọc sai không? Có thể dùng namespace theo version hoặc chiến lược làm mới cache có kiểm soát.
- **Object/file:** Thay đổi tên, đường dẫn hoặc định dạng file có giữ khả năng đọc của phiên bản trước không?
- **API và event:** Consumer đang triển khai có tương thích với field mới, field bị bỏ hoặc enum mới không?
- **Session và kết nối:** Phiên bản cũ có xử lý được session hoặc token được phiên bản mới tạo ra không?

## 5. Chọn phương pháp backup theo loại dữ liệu

Không có một lệnh backup duy nhất bảo vệ mọi thành phần của hệ thống. Mỗi loại dữ liệu có đặc điểm nhất quán và cách phục hồi riêng.

| Thành phần | Phương pháp thường dùng | Điểm cần xác minh |
| --- | --- | --- |
| Database quan hệ | Backup native đầy đủ/kết hợp incremental, transaction log và PITR nếu hệ quản trị hỗ trợ | Có khôi phục được tới thời điểm cần thiết, giữ được ràng buộc và transaction không? |
| Database NoSQL | Công cụ backup nhất quán theo cơ chế của hệ quản trị, snapshot hoặc export có kiểm soát | Có giữ được index, metadata, replica/shard và thứ tự ghi cần thiết không? |
| Persistent Volume | Snapshot qua CSI hoặc công cụ backup có hỗ trợ volume | Snapshot có nhất quán với ứng dụng/database đang ghi không? Driver có hỗ trợ restore không? |
| Object storage | Versioning, replication và backup độc lập theo yêu cầu | Có phục hồi được object bị ghi đè/xóa và metadata cần thiết không? |
| File và cấu hình | Lưu phiên bản trong hệ thống quản lý cấu hình hoặc backup mã hóa | Có tái tạo được quyền truy cập và đúng phiên bản không? |
| Queue/event log | Retention đủ dài, replication hoặc lưu trữ event theo yêu cầu | Có thể replay an toàn, tránh mất hoặc xử lý lặp message không? |
| Kubernetes resources | Lưu manifest/chart trong version control; công cụ backup cluster khi cần | Có khôi phục được resource, CRD, quyền, tham chiếu và phụ thuộc không? |

Với database, backup nhất quán cần tuân theo hướng dẫn của hệ quản trị. Sao chép file dữ liệu khi process đang ghi có thể tạo bản sao không hợp lệ nếu không dùng cơ chế snapshot/backup được hỗ trợ. Với hệ thống phân tán, cần xác định điểm nhất quán giữa database, object và queue; khôi phục từng thành phần về các thời điểm khác nhau có thể làm mất liên kết nghiệp vụ.

**Snapshot không mặc nhiên là backup độc lập.** Snapshot trên cùng storage hoặc cùng tài khoản cloud có thể bị ảnh hưởng bởi lỗi, xóa nhầm hoặc sự cố bảo mật của nguồn. Với dữ liệu quan trọng, cân nhắc bản sao độc lập ở tài khoản, vùng hoặc miền lỗi khác theo yêu cầu phục hồi và chi phí.

### Backup volume trên Kubernetes

Kubernetes có thể sử dụng CSI `VolumeSnapshot` để yêu cầu snapshot một PersistentVolumeClaim khi storage driver hỗ trợ. Khả năng này phụ thuộc CSI driver, snapshot controller/CRD, loại volume và cấu hình của nền tảng. Không phải mọi cluster hoặc mọi storage class đều hỗ trợ cùng một hành vi.

Ví dụ manifest dưới đây minh họa một snapshot. `volumeSnapshotClassName` phải được thay bằng class có thật trong cluster; PVC phải tồn tại trong cùng namespace với VolumeSnapshot:

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: checkout-data-before-release
  namespace: checkout
spec:
  volumeSnapshotClassName: csi-snapshot-class
  source:
    persistentVolumeClaimName: checkout-data
```

Kiểm tra trạng thái yêu cầu và snapshot:

```bash
kubectl get volumesnapshot -n checkout
kubectl describe volumesnapshot checkout-data-before-release -n checkout
```

Trạng thái snapshot đã sẵn sàng chỉ cho biết thao tác snapshot được storage provider chấp nhận. Nó chưa chứng minh database có thể mở dữ liệu đó hoặc ứng dụng khôi phục đúng. Với database đang hoạt động, dùng cơ chế backup nhất quán của database hoặc phối hợp quiesce/freeze theo hướng dẫn của nhà cung cấp trước khi snapshot. Luôn kiểm tra quy trình tạo PVC mới từ snapshot và xác minh dữ liệu trong môi trường cô lập.

Các công cụ backup Kubernetes như Velero có thể sao lưu tài nguyên cluster và, tùy cấu hình/plugin/provider, cả persistent volume. Cần kiểm tra chính xác những resource, namespace, CRD, volume và secret nào được đưa vào backup. Backup manifest không thay thế backup native cho database; backup volume cũng không tự bảo đảm khôi phục được toàn bộ dịch vụ.

## 6. Bảo vệ backup khỏi mất mát và truy cập trái phép

Backup thường chứa dữ liệu nhạy cảm và quyền truy cập rộng. Nếu tài khoản vận hành production có thể xóa mọi bản backup, một lỗi cấu hình hoặc tài khoản bị chiếm quyền có thể làm mất cả dữ liệu gốc lẫn bản sao.

Một chính sách bảo vệ nên xét các lớp sau:

- **Mã hóa:** Mã hóa khi truyền và khi lưu trữ; quản lý khóa riêng, giới hạn quyền giải mã và có quy trình xoay vòng khóa.
- **Phân quyền tối thiểu:** Tài khoản ứng dụng không cần quyền xóa backup. Tách quyền tạo, đọc, khôi phục và xóa; ghi audit cho thao tác nhạy cảm.
- **Bản sao bất biến:** Dùng object lock, immutable backup hoặc cơ chế chống xóa/ghi đè trong thời hạn được phê duyệt nếu nền tảng hỗ trợ.
- **Tách miền lỗi:** Cân nhắc tài khoản, project, subscription hoặc region riêng để giảm ảnh hưởng từ sự cố ở môi trường nguồn.
- **Retention:** Xác định thời gian giữ theo yêu cầu nghiệp vụ, pháp lý, chi phí và khả năng phục hồi; tự động dọn bản hết hạn theo chính sách.
- **Bảo vệ thông tin xác thực:** Không ghi password, token hay secret vào log, tên file hoặc tài liệu vận hành. Đảm bảo khóa cần để giải mã backup cũng có phương án truy cập khẩn cấp được kiểm soát.
- **Giám sát:** Cảnh báo backup thất bại, dung lượng bất thường, job quá hạn, thay đổi retention hoặc hành vi xóa hàng loạt.

Chính sách retention phải tính cả thời gian phát hiện lỗi tiềm ẩn. Nếu dữ liệu sai chỉ được phát hiện sau nhiều ngày, một bản backup gần nhất có thể đã chứa dữ liệu lỗi. Nhiều mốc phục hồi (ngắn hạn, dài hạn) và PITR có thể giúp chọn thời điểm trước khi lỗi bắt đầu, tùy khả năng nền tảng.

## 7. Kiểm thử restore: chứng minh backup dùng được

Một job báo `Completed` chỉ chứng minh công cụ hoàn tất thao tác theo định nghĩa của nó. Đội vận hành cần khôi phục thử để xác minh bản backup có thể sử dụng, quyền truy cập còn hiệu lực và dữ liệu đáp ứng yêu cầu ứng dụng.

Quy trình kiểm thử restore có thể gồm:

1. Chọn một backup đại diện và ghi lại thời điểm, nguồn, phạm vi, phiên bản công cụ và mã định danh bản backup.
2. Tạo môi trường cô lập, giới hạn kết nối tới production và cấp quyền theo nguyên tắc tối thiểu.
3. Khôi phục database/volume/object theo đúng thứ tự phụ thuộc đã ghi trong runbook.
4. Kiểm tra tính toàn vẹn: mở database, kiểm tra schema, index, constraint, số bản ghi và các truy vấn đối soát quan trọng.
5. Khởi động phiên bản ứng dụng tương thích với dữ liệu vừa phục hồi; chạy smoke test cho các luồng đọc/ghi quan trọng.
6. Đo thời gian từ lúc bắt đầu phục hồi tới khi dịch vụ sẵn sàng; so sánh điểm dữ liệu phục hồi với RPO.
7. Ghi lại lỗi, thời gian, bước thủ công và cập nhật runbook để lần sau có thể lặp lại.

Không kết nối môi trường restore thử nghiệm với hệ thống gửi email, thanh toán, webhook hoặc queue production nếu chưa có kiểm soát. Dữ liệu thật có thể kích hoạt tác dụng phụ ngoài ý muốn. Dùng endpoint giả lập, sandbox hoặc chặn outbound theo thiết kế thử nghiệm.

Lịch diễn tập phụ thuộc mức độ quan trọng và tốc độ thay đổi hệ thống. Sau khi đổi database engine, storage class, encryption key, công cụ backup hoặc cấu trúc dữ liệu, cần kiểm tra lại đường restore liên quan. Một backup chưa từng được restore chỉ là giả định về khả năng phục hồi.

## 8. Lập runbook rollback và phục hồi dữ liệu

Runbook cần đủ rõ để người trực có thể thực hiện dưới áp lực sự cố. Mỗi thao tác phải chỉ ra điều kiện bắt đầu, người chịu trách nhiệm, lệnh/công cụ, tín hiệu xác minh và điểm dừng nếu kết quả không như mong đợi.

### Trước khi phát hành

- Xác nhận release hiện tại và release trước đó có artifact bất biến, manifest và cấu hình tương ứng.
- Kiểm tra trạng thái backup gần nhất, phạm vi dữ liệu, thời điểm, retention và kết quả restore gần đây.
- Đọc kế hoạch migration; xác định thay đổi nào tương thích ngược, thay đổi nào phá hủy và khi nào được phép contract.
- Kiểm tra quyền truy cập registry, secret manager, backup store và cluster trong tình huống khẩn cấp.
- Ghi ngưỡng dừng phát hành, người ra quyết định, người thực hiện rollback và kênh thông báo nội bộ.
- Chọn phương án phục hồi cho database, queue, object và volume; ước lượng RTO/RPO dự kiến.

### Khi phát hiện lỗi

1. **Giới hạn ảnh hưởng:** Dừng tăng traffic/canary, tạm dừng rollout hoặc tắt feature flag có liên quan nếu việc đó an toàn.
2. **Thu thập bằng chứng:** Ghi release ID, thời điểm, lỗi, metric, log, trace và các thay đổi dữ liệu đã xảy ra.
3. **Đánh giá phạm vi:** Xác định lỗi nằm ở code, cấu hình, hạ tầng, schema hay dữ liệu; kiểm tra tác vụ nền và consumer.
4. **Chọn hành động:** Rollback ứng dụng nếu phiên bản cũ tương thích; roll forward nếu dữ liệu/schema hiện tại không an toàn cho bản cũ; restore dữ liệu khi có hỏng/mất dữ liệu và đã xác định điểm phục hồi.
5. **Kiểm soát ghi dữ liệu:** Nếu cần restore, xác định cách tạm dừng ghi, bảo toàn giao dịch mới và đối soát phần dữ liệu phát sinh sau điểm backup.
6. **Xác minh:** Kiểm tra health, request thực, dữ liệu, queue, kết nối và các luồng nghiệp vụ trước khi mở lại traffic.
7. **Ghi nhận:** Lưu quyết định, người phê duyệt, thời gian phục hồi, dữ liệu có thể mất và các việc cần làm sau sự cố.

Restore database production là thao tác có ảnh hưởng lớn. Runbook phải chỉ rõ điều kiện phê duyệt và cách bảo toàn dữ liệu mới phát sinh. Không chạy lệnh restore chỉ vì một dashboard đỏ nếu chưa hiểu điểm khôi phục và hậu quả đối với giao dịch hợp lệ.

## 9. Thực hành rollback và kiểm tra backup trên Kubernetes

**Bối cảnh:** `checkout-api` đang chạy release `v41`. Nhóm chuẩn bị phát hành `v42`, có thay đổi ứng dụng và thêm một cột database tương thích ngược. Môi trường thực hành có Deployment, Service, database và quy trình backup đã cấu hình.

### Phần A — Ghi nhận release hiện tại

```bash
kubectl rollout history deployment/checkout-api -n checkout
kubectl get deployment checkout-api -n checkout -o yaml
kubectl get pods -n checkout -l app=checkout-api
```

Lưu lại image digest, manifest/chart, cấu hình tham chiếu và migration version của `v41`. Xác nhận artifact `v41` vẫn có thể tải từ registry và secret/configuration cần thiết còn khả dụng.

### Phần B — Tạo và kiểm tra điểm phục hồi

1. Chạy backup database bằng công cụ native của hệ quản trị theo hướng dẫn môi trường.
2. Nếu ứng dụng dùng PersistentVolume, tạo snapshot bằng CSI khi driver hỗ trợ và theo đúng quy trình đảm bảo nhất quán.
3. Kiểm tra job backup, mã định danh, timestamp, phạm vi và vị trí lưu.
4. Restore vào môi trường cô lập; kiểm tra schema, số bản ghi và truy vấn đọc/ghi mẫu.
5. Ghi thời gian restore và điểm dữ liệu phục hồi để so sánh với RTO/RPO.

### Phần C — Phát hành và rollback ứng dụng

Triển khai `v42` theo chiến lược đã chọn. Theo dõi rollout và kiểm tra các luồng đọc/ghi. Nếu bài thực hành phát hiện lỗi ứng dụng và xác nhận `v41` vẫn tương thích với schema hiện tại, có thể quay lại revision trước:

```bash
kubectl rollout undo deployment/checkout-api -n checkout
kubectl rollout status deployment/checkout-api -n checkout
kubectl get pods -n checkout -l app=checkout-api
```

Nếu cần chọn revision cụ thể, kiểm tra `kubectl rollout history` trước rồi mới dùng `--to-revision`. Không giả định revision số giống nhau giữa các môi trường.

Sau rollback, kiểm tra image thực tế, request tới Service, log lỗi, độ trễ và thao tác tạo/đọc đơn. Xác minh database không bị thay đổi theo cách làm `v41` đọc sai.

### Phần D — Diễn tập phục hồi dữ liệu

Trong môi trường thử nghiệm, tạo một bản ghi kiểm tra rồi mô phỏng lỗi dữ liệu có kiểm soát. Thực hiện restore vào một database hoặc namespace cô lập, sau đó so sánh với dữ liệu mong đợi. Đo thời gian phục hồi, xác định các giao dịch sau điểm backup và ghi rõ chúng được giữ, phát lại hay phải đối soát thủ công.

Không thử nghiệm xóa hoặc ghi đè dữ liệu production. Nếu môi trường không có backup database/CSI đã cấu hình, ghi nhận phần đó là chưa được kiểm chứng; không coi việc tạo một YAML VolumeSnapshot là bằng chứng đã có bản backup dùng được.

## 10. Bảng quyết định khi có sự cố

| Tình huống quan sát | Hành động ưu tiên để đánh giá | Kiểm tra bắt buộc trước khi hoàn tất |
| --- | --- | --- |
| Code mới lỗi, schema vẫn tương thích ngược | Dừng rollout và rollback ứng dụng | Bản cũ Ready, request nghiệp vụ thành công, dữ liệu mới vẫn đọc được |
| Cấu hình mới gây lỗi | Khôi phục phiên bản cấu hình đã lưu hoặc roll forward cấu hình sửa | Secret/config đúng version, không lộ thông tin nhạy cảm, ứng dụng nạp lại cấu hình |
| Migration thêm cấu trúc tương thích ngược nhưng code mới lỗi | Có thể rollback code nếu kiểm tra tương thích đạt | Không xóa cấu trúc mới nếu chưa cần; xác minh ghi/đọc của cả hai phiên bản |
| Migration xóa hoặc biến đổi dữ liệu không thể đảo ngược | Đánh giá roll forward hoặc restore có kiểm soát | Điểm phục hồi, giao dịch sau backup, RPO, đối soát và phê duyệt |
| Backup job thất bại hoặc không có bản restore được | Dừng thay đổi phá hủy và xử lý rủi ro backup | Tạo backup hợp lệ, kiểm tra restore trước khi tiếp tục |
| Queue có message không tương thích hoặc bị xử lý lặp | Dừng consumer/producer liên quan theo runbook; xử lý replay có kiểm soát | Schema message, dead-letter queue, idempotency và số lượng message |

Không chọn restore chỉ vì nó có vẻ đưa hệ thống về “trạng thái cũ”. Nếu có giao dịch hợp lệ phát sinh sau thời điểm backup, restore có thể làm mất chúng. Đôi khi cách ít rủi ro hơn là giữ dữ liệu hiện tại và triển khai bản sửa tương thích.

## 11. Mẫu hồ sơ backup và rollback cho một release

| Hạng mục | Giá trị cần ghi |
| --- | --- |
| Dịch vụ / môi trường | Tên dịch vụ, cluster/project, namespace và môi trường |
| Release hiện tại / trước đó | Build ID, image digest, chart/manifest và thời điểm phát hành |
| Migration | Danh sách migration, trạng thái, tính tương thích và thay đổi phá hủy nếu có |
| Backup dữ liệu | Mã backup/snapshot, loại dữ liệu, timestamp, phạm vi và vị trí lưu |
| Mục tiêu phục hồi | RTO, RPO và người phê duyệt |
| Restore gần nhất | Thời điểm diễn tập, thời gian hoàn thành, kiểm tra đã đạt/chưa đạt |
| Điều kiện rollback | Metric/ngưỡng kích hoạt, phiên bản đích và người chịu trách nhiệm |
| Điều kiện restore | Điểm phục hồi, cách dừng ghi, xử lý giao dịch mới và kế hoạch đối soát |
| Kết quả sau phục hồi | Health, request nghiệp vụ, tính toàn vẹn dữ liệu, queue và thời điểm mở lại traffic |

Hồ sơ này nên gắn với release hoặc change record để người trực tìm được ngay trong lúc xử lý sự cố. Không ghi giá trị secret hoặc thông tin xác thực vào hồ sơ.

## 12. Tiêu chí hoàn thành thực hành

Người học hoàn thành bài khi có thể:

1. Phân biệt rollback ứng dụng, restore dữ liệu và roll forward; giải thích được vì sao đổi image không hoàn tác dữ liệu.
2. Nêu RTO/RPO phù hợp với kịch bản đã chọn và chỉ ra cách đo sau diễn tập.
3. Truy xuất đúng artifact, manifest, cấu hình và migration của phiên bản trước.
4. Chọn được phương pháp backup cho database, volume và dữ liệu liên quan; nêu rõ điều kiện hỗ trợ của nền tảng.
5. Khôi phục thử trong môi trường cô lập và xác minh bằng kiểm tra kỹ thuật lẫn nghiệp vụ.
6. Thực hiện rollback ứng dụng khi tương thích dữ liệu cho phép, hoặc giải thích vì sao cần roll forward/restore trong tình huống khác.
7. Ghi lại kết quả, giới hạn đã kiểm chứng, RTO/RPO thực tế và bước runbook cần cải thiện.

Một release có thể quay lui khi đội vận hành còn đủ artifact, cấu hình, quyền truy cập và dữ liệu tương thích để phục hồi. Khả năng đó chỉ được chứng minh sau khi quy trình rollback và restore đã được diễn tập, đo thời gian và xác minh kết quả nghiệp vụ.
