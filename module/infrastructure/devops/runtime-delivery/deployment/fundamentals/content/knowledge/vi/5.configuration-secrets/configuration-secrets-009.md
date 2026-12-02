# Truy vết phiên bản cấu hình mà không ghi lộ giá trị nhạy cảm

Khi một ứng dụng gặp lỗi sau triển khai, câu hỏi thường không chỉ là phiên bản mã nguồn nào đang chạy. Đội vận hành còn cần biết ứng dụng đã nhận cấu hình nào, đang tham chiếu đến phiên bản secret nào, những thay đổi đó được áp dụng lúc nào và ai đã thực hiện. Nếu chỉ lưu tên môi trường hoặc ghi toàn bộ biến môi trường vào log, thông tin thường không đủ để tái hiện sự cố; ngược lại, ghi giá trị cấu hình nhạy cảm có thể làm lộ mật khẩu, token và khóa truy cập.

Một quy trình triển khai đáng tin cậy cần **định danh phiên bản cấu hình và secret bằng metadata an toàn**, sau đó liên kết các định danh này với artifact, lần phát hành và workload đang chạy. Có thể truy vết nguồn gốc, revision, thời điểm, danh tính thay đổi và kết quả áp dụng mà không cần ghi lại giá trị bí mật.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, nội dung này kết nối quản lý cấu hình và secret với artifact, môi trường đích, tự động hóa CI/CD, xác minh sau phát hành và khôi phục. Mục tiêu là trả lời chính xác “lần phát hành này đã chạy với phiên bản cấu hình và secret nào?” trong khi vẫn giữ nguyên nguyên tắc bảo mật dữ liệu nhạy cảm.

## 1. Phân biệt cấu hình và secret

**Cấu hình** mô tả cách ứng dụng hoạt động trong một môi trường. Ví dụ:

- Địa chỉ dịch vụ phụ thuộc, tên queue hoặc tên bucket.
- Timeout, giới hạn retry, số worker và ngưỡng xử lý.
- Feature flag, chế độ hoạt động và chính sách định tuyến.
- Mức log, cổng lắng nghe và các tham số kết nối không bí mật.

**Secret** là thông tin cần được bảo vệ vì người có được nó có thể xác thực, giải mã hoặc truy cập tài nguyên. Ví dụ:

- Mật khẩu database và token truy cập API.
- Private key, chứng thư có khóa riêng và khóa ký.
- Credential của tài khoản dịch vụ.
- Khóa mã hóa hoặc thông tin dùng để truy cập hệ thống quản lý dữ liệu.

Ranh giới phụ thuộc vào cách sử dụng. Một URL kết nối có thể chứa username và password; khi đó toàn bộ chuỗi URL phải được xử lý như secret. Tương tự, tên endpoint có thể không nhạy cảm trong một môi trường nhưng lại tiết lộ thông tin nội bộ trong môi trường khác. Chính sách phân loại cần dựa trên tác động nếu thông tin bị lộ.

| Thuộc tính | Cấu hình thông thường | Secret |
| --- | --- | --- |
| Mục đích | Điều khiển hành vi và kết nối của ứng dụng | Cấp quyền, xác thực, giải mã hoặc ký |
| Ví dụ | Timeout, tên queue, feature flag | Mật khẩu, token, private key |
| Nơi quản lý | Git có kiểm soát, config repository hoặc hệ thống quản lý cấu hình | Secret manager, vault hoặc cơ chế secret chuyên dụng |
| Cách định danh | Commit, revision, version hoặc digest của bundle | Định danh secret và version ID do hệ thống quản lý cấp |
| Có ghi giá trị vào log không? | Chỉ khi đã phân loại là an toàn và thực sự cần thiết | Không |
| Cách truy vết | Revision, nguồn, thời điểm và fingerprint của phần không nhạy cảm | Tham chiếu, version ID, sự kiện truy cập và luân chuyển |

Không nên đặt secret trong cùng một file cấu hình thông thường rồi xem toàn bộ file là dữ liệu có thể ghi log. Tách dữ liệu theo mức độ nhạy cảm giúp áp dụng quyền truy cập, lưu trữ và kiểm toán phù hợp.

## 2. Vì sao cần truy vết phiên bản cấu hình?

Một lần phát hành có thể sử dụng cùng image nhưng khác cấu hình. Chẳng hạn, staging kết nối đến database thử nghiệm, còn production kết nối đến cụm database thật. Một thay đổi timeout, endpoint, feature flag hoặc quyền dịch vụ cũng có thể làm hành vi ứng dụng thay đổi mà không cần build lại artifact.

Truy vết cấu hình giúp:

- **Tái hiện sự cố:** biết revision nào đã được áp dụng khi lỗi bắt đầu xuất hiện.
- **So sánh môi trường:** xác định khác biệt có chủ đích giữa staging và production, đồng thời phát hiện khác biệt ngoài dự kiến.
- **Kiểm toán thay đổi:** biết ai thay đổi cấu hình, ai phê duyệt, pipeline nào áp dụng và thời điểm nào.
- **Xác minh phát hành:** đối chiếu cấu hình mong muốn với cấu hình workload thực tế đang sử dụng.
- **Khôi phục:** tìm lại revision cấu hình trước đó và đánh giá khả năng tương thích trước khi áp dụng lại.
- **Quản lý secret rotation:** biết workload đã chuyển sang version secret mới hay vẫn đang sử dụng phiên bản cũ.

Nếu thiếu định danh, người vận hành có thể chỉ biết “production đang dùng cấu hình mới nhất”. Khái niệm “mới nhất” không đủ chính xác khi cấu hình được cập nhật nhiều lần, các instance cập nhật không đồng thời hoặc một phần rollout bị lỗi.

## 3. Định danh phiên bản cấu hình

Một phiên bản cấu hình cần có định danh ổn định, có thể liên kết với nội dung và nguồn tạo ra nó. Có nhiều cách thực hiện tùy hệ thống.

### Revision của Git

Nếu cấu hình thông thường được quản lý trong Git, commit SHA có thể xác định chính xác revision đã được phê duyệt. Release record nên ghi repository, đường dẫn cấu hình, commit và môi trường mục tiêu.

Ví dụ:

~~~text
repository: platform-config
path: environments/production/orders-api
revision: 8f31a2c...
environment: production
~~~

Không nên chỉ ghi tên nhánh như **main** hoặc **release**. Nhánh là tham chiếu có thể tiến lên commit khác. Commit SHA cụ thể giúp xác định nội dung lịch sử đã được áp dụng.

### Version của config bundle

Một số hệ thống đóng gói nhiều file cấu hình thành một bundle. Bundle có thể có version ID do hệ thống cấp, hoặc digest của nội dung đã chuẩn hóa. Cần ghi lại:

- Tên bundle và môi trường.
- Revision hoặc version ID.
- Nguồn tạo bundle và pipeline run.
- Thời điểm tạo, thời điểm áp dụng.
- Phiên bản schema của cấu hình.

Nếu bundle chứa cả cấu hình thông thường và secret, không được tạo fingerprint bằng cách băm toàn bộ nội dung rồi đưa hash đó vào log hoặc metadata công khai. Cách an toàn hơn là tách secret thành tham chiếu riêng và chỉ tạo fingerprint cho phần cấu hình đã được xác định là không nhạy cảm.

### Fingerprint cho cấu hình không nhạy cảm

Fingerprint là mã định danh tính toán từ nội dung cấu hình. Nó hữu ích để so sánh hai bộ cấu hình mà không cần lưu toàn bộ nội dung trong release record. Quy trình tạo fingerprint nên:

1. Phân loại và loại bỏ trường secret, token, password, private key và dữ liệu nhạy cảm khác.
2. Chuẩn hóa cấu trúc để thứ tự key, khoảng trắng hoặc định dạng không làm thay đổi kết quả ngoài ý muốn.
3. Tính digest trên phần dữ liệu không nhạy cảm đã chuẩn hóa.
4. Lưu thuật toán, phạm vi dữ liệu và digest cùng revision.

Fingerprint không thay thế revision hoặc nguồn gốc. Hai bộ cấu hình có cùng fingerprint không chứng minh chúng giống nhau ở những trường đã loại bỏ, cũng không chứng minh ai đã phê duyệt chúng.

**Không băm trực tiếp giá trị secret để tạo fingerprint công khai.** Nếu secret có entropy thấp, người xem hash có thể thử các giá trị phổ biến hoặc dùng từ điển để đoán. Salt công khai không loại bỏ được hoàn toàn rủi ro dò đoán ngoại tuyến. Thông thường nên dùng version ID do secret manager cấp và không cố chứng minh giá trị secret bằng hash trong log.

## 4. Định danh phiên bản secret mà không lưu giá trị

Secret manager thường cung cấp một tên logic ổn định và một hoặc nhiều version ID. Tên logic cho biết ứng dụng cần loại credential nào; version ID xác định bản secret cụ thể do hệ thống quản lý.

Ví dụ metadata có thể lưu:

~~~yaml
secretReferences:
  - name: orders-db-credential
    provider: secret-manager
    reference: production/orders-api/database
    versionId: "42"
    rotationStatus: active
~~~

Đoạn metadata trên không chứa mật khẩu. Nó chỉ ghi lại hệ thống cung cấp secret, tham chiếu logic và version ID. Trong một số hệ thống, version ID là chuỗi opaque; không nên tự diễn giải ý nghĩa của nó nếu nhà cung cấp không quy định.

### Tên logic và alias

Secret manager có thể cung cấp alias như **current**, **latest**, **active** hoặc nhãn tương tự để trỏ đến version hiện hành. Alias thuận tiện khi ứng dụng luôn cần lấy secret đang hoạt động, nhưng nó có thể chuyển sang version khác sau rotation.

Để điều tra một lần phát hành đã xảy ra, cần biết version ID thực tế đã được cấp cho workload tại thời điểm đó. Chỉ ghi alias **current** không đủ để xác định bản secret cụ thể nếu alias đã được di chuyển.

### Version ID và sự kiện rotation

Khi secret được luân chuyển, hệ thống nên tạo version mới và ghi nhận sự kiện thay đổi. Metadata có thể bao gồm:

- Tên logic của secret hoặc tham chiếu đã được kiểm soát.
- Version ID cũ và mới, nếu chính sách cho phép lưu cả hai định danh.
- Thời điểm tạo và kích hoạt version mới.
- Danh tính hoặc quy trình tự động thực hiện rotation.
- Phạm vi ứng dụng hoặc workload được phép sử dụng.
- Kết quả xác minh sau rotation.

Không ghi giá trị cũ hoặc mới, token, mật khẩu, private key hay nội dung phản hồi chứa secret vào sự kiện audit.

## 5. Release record liên kết artifact, cấu hình và secret

Để truy vết một lần phát hành, nên tạo release record bất biến hoặc có lịch sử chỉnh sửa rõ ràng. Record liên kết artifact, revision cấu hình, version secret, môi trường, pipeline và kết quả xác minh.

Ví dụ một record rút gọn:

~~~yaml
release:
  id: orders-api-prod-2026-12-02-015
  service: orders-api
  environment: production
  artifact:
    image: registry.example.com/orders-api
    digest: sha256:4d3f...full-digest
    sourceCommit: a91c72e...commit
  configuration:
    repository: platform-config
    path: environments/production/orders-api
    revision: 8f31a2c...commit
    schemaVersion: "3"
    nonSensitiveFingerprint:
      algorithm: sha256
      value: 2ab7...fingerprint
  secretReferences:
    - name: orders-db-credential
      provider: secret-manager
      reference: production/orders-api/database
      versionId: "42"
    - name: payment-api-token
      provider: secret-manager
      reference: production/orders-api/payment
      versionId: "17"
  deployment:
    pipelineRun: deploy-5821
    workloadRevision: orders-api-86f7d9
    startedAt: "2026-12-02T08:15:00Z"
    verifiedAt: "2026-12-02T08:19:30Z"
    result: verified
~~~

Các chuỗi digest, commit và version ID trong ví dụ chỉ minh họa cấu trúc. Record thực tế cần dùng giá trị đầy đủ do registry, Git và secret manager trả về. Không đưa secret value vào record, kể cả khi record nằm trong kho riêng tư.

Release record nên được lưu ở nơi có quyền truy cập giới hạn, lịch sử thay đổi và thời gian lưu giữ phù hợp. Một record có thể chứa metadata không phải secret nhưng vẫn tiết lộ cấu trúc nội bộ, tên dịch vụ hoặc đường dẫn môi trường; cần phân loại và bảo vệ metadata theo chính sách tổ chức.

## 6. Quy trình truy vết trong CI/CD

Một pipeline có thể quản lý cấu hình và secret theo trình tự sau:

1. **Chọn source revision:** xác định commit ứng dụng và commit cấu hình được phê duyệt cho môi trường.
2. **Build artifact:** tạo image hoặc package, đẩy lên registry và ghi lại digest.
3. **Kiểm tra cấu hình:** xác thực schema, kiểu dữ liệu, trường bắt buộc, giá trị trong giới hạn và quy tắc theo môi trường.
4. **Kiểm tra secret reference:** xác minh workload có quyền lấy secret cần thiết và version được tham chiếu tồn tại hoặc alias được phép phân giải.
5. **Tạo release record:** ghi artifact digest, config revision, fingerprint không nhạy cảm và secret version ID.
6. **Triển khai:** cung cấp cấu hình và tham chiếu secret qua cơ chế runtime được bảo vệ.
7. **Xác minh thực tế:** kiểm tra workload đã nạp revision cấu hình mong muốn và đang sử dụng version secret dự kiến.
8. **Ghi nhận kết quả:** lưu thời điểm, workload revision, danh tính pipeline, trạng thái rollout và kết quả smoke test.

Sơ đồ dưới đây mô tả mối liên hệ giữa các bước:

~~~mermaid
flowchart TD
    A["Source code và config revision"] --> B["Build artifact"]
    B --> C["Artifact digest"]
    A --> D["Validate cấu hình"]
    D --> E["Config revision và fingerprint an toàn"]
    F["Secret manager"] --> G["Secret version ID"]
    C --> H["Release record"]
    E --> H
    G --> H
    H --> I["Deploy workload"]
    I --> J["Runtime verification"]
    J --> K["Audit và release evidence"]
~~~

Pipeline nên truyền định danh và tham chiếu giữa các bước. Không nên dùng cách dump toàn bộ environment, render file chứa secret rồi lưu làm artifact debug. Nếu cần lưu cấu hình đã render, phải loại bỏ secret trước và bảo đảm không còn trường nhạy cảm được mã hóa hoặc lồng trong chuỗi khác.

## 7. Quản lý cấu hình trong Kubernetes

Kubernetes cung cấp **ConfigMap** cho dữ liệu cấu hình không bí mật và **Secret** cho dữ liệu nhạy cảm. Hai loại tài nguyên này có thể được tham chiếu từ Pod hoặc container, nhưng cần hiểu rõ giới hạn và cách cập nhật.

### ConfigMap

ConfigMap lưu dữ liệu cấu hình không bí mật, ví dụ tên queue hoặc timeout. Nó có thể được cung cấp dưới dạng biến môi trường hoặc mount thành file.

Metadata của ConfigMap có các trường như UID và resourceVersion. **resourceVersion** là định danh phiên bản của đối tượng trong API server để phục vụ cơ chế theo dõi thay đổi và đồng bộ. Nó không nên được coi là version ID ngữ nghĩa bền vững cho release qua các cluster hoặc môi trường khác nhau. Nên bổ sung revision do quy trình phát hành quản lý, ví dụ commit cấu hình hoặc release ID.

### Secret

Kubernetes Secret dùng để cung cấp dữ liệu nhạy cảm cho workload. Giá trị trong biểu diễn YAML thường được mã hóa Base64; Base64 chỉ là cách mã hóa biểu diễn, **không phải mã hóa bảo mật**. Cần cấu hình encryption at rest cho dữ liệu Secret trong etcd, RBAC giới hạn quyền đọc, audit phù hợp và cân nhắc tích hợp secret manager bên ngoài.

Không nên dùng tên Secret cố định rồi ghi đè nội dung mà không có dấu vết version. Có thể dùng tên theo release hoặc version, hoặc dùng external secret controller để đồng bộ một version cụ thể từ secret manager. Cách triển khai cần tránh để tên tài nguyên hoặc annotation chứa giá trị bí mật.

### Cập nhật cấu hình có cập nhật tiến trình ngay không?

Hành vi phụ thuộc cách ứng dụng nhận cấu hình:

- Biến môi trường được gắn khi container khởi động thường không tự thay đổi trong tiến trình đang chạy. Cần tạo Pod mới hoặc khởi động lại workload để nạp giá trị mới.
- ConfigMap hoặc Secret mount dưới dạng volume có thể được kubelet cập nhật sau một khoảng thời gian, nhưng ứng dụng phải đọc lại file hoặc hỗ trợ reload.
- Mount bằng subPath không có cùng hành vi cập nhật tự động như mount volume thông thường.
- Ứng dụng có thể cache cấu hình trong bộ nhớ; việc file thay đổi không có nghĩa ứng dụng đã sử dụng giá trị mới.

Vì vậy, sau khi thay đổi ConfigMap hoặc Secret, cần xác minh cả trạng thái tài nguyên và trạng thái ứng dụng. Một rollout có kiểm soát hoặc cơ chế reload rõ ràng giúp bảo đảm mọi replica sử dụng cùng revision dự kiến.

## 8. Truy vết runtime mà không ghi lộ secret

Khi ứng dụng khởi động, nó có thể ghi log metadata an toàn để liên kết log với release record. Ví dụ:

~~~json
{
  "event": "application_started",
  "service": "orders-api",
  "environment": "production",
  "release_id": "orders-api-prod-2026-12-02-015",
  "artifact_digest": "sha256:4d3f...full-digest",
  "config_revision": "8f31a2c...commit",
  "config_schema_version": "3",
  "secret_versions": {
    "orders-db-credential": "42",
    "payment-api-token": "17"
  }
}
~~~

Ví dụ trên chỉ ghi version ID, không ghi giá trị secret. Trong thực tế, chỉ ghi tham chiếu hoặc version ID khi chính sách bảo mật cho phép; nếu tên secret hoặc version có thể tiết lộ thông tin nhạy cảm, hãy dùng định danh nội bộ đã được kiểm soát.

Log khởi động có thể giúp điều tra, nhưng không nên ghi lặp metadata có độ phân giải cao vào metric label vì sẽ làm tăng cardinality. Với metric, thường chỉ nên dùng các nhãn ổn định như service, environment và release channel; thông tin revision chi tiết phù hợp hơn với log, trace hoặc release record.

### Các trường tuyệt đối không ghi vào log

- Giá trị biến môi trường chứa mật khẩu, token hoặc khóa.
- Nội dung file Secret, private key, credential JSON hoặc connection string có mật khẩu.
- Header xác thực, cookie phiên hoặc request body có thông tin bí mật.
- Kết quả debug của SDK hoặc client có thể chứa request/response credential.
- Toàn bộ object cấu hình khi chưa phân loại và loại bỏ trường nhạy cảm.

Nếu cần chẩn đoán lỗi xác thực, ghi loại lỗi, mã lỗi, tên dịch vụ đích và correlation ID. Không ghi token hoặc password để “dễ debug”. Cần có bộ lọc redaction ở ứng dụng, logging agent và hệ thống thu thập log vì secret có thể xuất hiện ở nhiều lớp.

## 9. Kiểm toán thay đổi và quyền truy cập

Một bản ghi truy vết hữu ích cần trả lời được ai, làm gì, khi nào, ở đâu và kết quả ra sao. Audit event cho thay đổi cấu hình hoặc secret có thể chứa:

- Danh tính người dùng, service account hoặc pipeline thực hiện.
- Tên tài nguyên hoặc tham chiếu đã được kiểm soát.
- Hành động: tạo version, cập nhật alias, phê duyệt, đọc hoặc thu hồi.
- Version ID cũ và mới nếu chính sách cho phép.
- Thời điểm, môi trường, request ID và nguồn yêu cầu.
- Kết quả thành công/thất bại và mã lý do không nhạy cảm.

Quyền nên được phân tách theo nhiệm vụ:

- Người sửa cấu hình không mặc nhiên có quyền đọc secret production.
- Pipeline triển khai chỉ được lấy secret cần cho workload và môi trường đích.
- Workload chỉ được đọc secret của chính nó, không được liệt kê toàn bộ kho secret.
- Người vận hành có thể xem metadata và audit theo vai trò mà không cần xem giá trị bí mật.
- Quyền ghi, xóa hoặc đổi alias secret cần được giới hạn và giám sát.

Log audit cần có tính toàn vẹn, đồng bộ thời gian và chính sách lưu giữ phù hợp. Tránh ghi nội dung request chứa secret vào audit trail. Khi có yêu cầu điều tra, chỉ cấp quyền đọc giá trị secret qua quy trình có kiểm soát và có audit riêng.

## 10. Rotation, rollback và khôi phục

Secret rotation thay thế một credential bằng version mới. Đây là thay đổi runtime có thể ảnh hưởng ứng dụng ngay cả khi image và config revision không đổi.

Một quy trình rotation an toàn thường gồm:

1. Tạo version secret mới trong secret manager.
2. Cấu hình hệ thống đích chấp nhận credential mới; với credential có hai đầu xác thực, cần phối hợp cập nhật phía cấp và phía sử dụng.
3. Cập nhật tham chiếu hoặc version ID cho workload.
4. Khởi động lại hoặc reload ứng dụng theo cơ chế đã thiết kế.
5. Xác minh kết nối và giao dịch nghiệp vụ bằng credential mới.
6. Thu hồi version cũ sau khi xác nhận không còn workload hợp lệ sử dụng nó.
7. Ghi nhận release record và audit event cho quá trình rotation.

Không nên thu hồi secret cũ quá sớm nếu một số replica vẫn đang chạy với version cũ. Ngược lại, giữ secret cũ vô thời hạn làm tăng bề mặt rủi ro. Cần theo dõi tỷ lệ workload đã chuyển đổi và đặt thời điểm thu hồi có kiểm soát.

Rollback cấu hình cũng cần đánh giá tương thích. Một revision cũ có thể tham chiếu endpoint đã ngừng hoạt động, bật lại feature flag nguy hiểm hoặc yêu cầu secret đã bị thu hồi. Khi secret đã rotation, quay lại version cũ chỉ an toàn nếu version đó còn hiệu lực và được chính sách cho phép. Nếu không, cần roll-forward bằng cấu hình hoặc code mới.

Release record nên ghi rõ artifact, config revision và secret version cùng một lần phát hành. Nếu chỉ khôi phục image mà không khôi phục hoặc kiểm tra cấu hình và secret, hệ thống có thể vẫn lỗi.

## 11. Ví dụ: điều tra lỗi kết nối database sau phát hành

Một dịch vụ đặt hàng được triển khai lúc 08:15. Sau vài phút, một số replica báo lỗi xác thực database. Image digest không thay đổi so với staging; nhóm vận hành ban đầu nghi ngờ lỗi ứng dụng.

Release record cho thấy:

| Thành phần | Giá trị đã ghi nhận |
| --- | --- |
| Artifact | Digest A |
| Config revision | Commit C |
| Non-sensitive config fingerprint | Fingerprint F |
| Database credential version | Version 42 |
| Payment token version | Version 17 |
| Workload revision | ReplicaSet R |

Audit của secret manager cho thấy database credential vừa chuyển từ version 41 sang 42. Một số replica vẫn dùng version 41 do chưa được thay thế, trong khi hệ thống database đã ngừng chấp nhận credential cũ. Điều này tạo ra lỗi không đồng đều giữa các replica.

Đội vận hành có thể xử lý theo trình tự:

1. Đối chiếu thời điểm lỗi với sự kiện rotation và rollout.
2. Xác minh version secret mà từng replica đã nạp thông qua metadata an toàn hoặc telemetry của bộ điều khiển secret.
3. Kiểm tra database chấp nhận credential mới và quyền của workload.
4. Hoàn tất rollout hoặc reload để tất cả replica dùng version 42.
5. Kiểm tra readiness, kết nối database và giao dịch đặt hàng.
6. Thu hồi version 41 sau khi xác nhận không còn replica sử dụng.
7. Ghi nhận nguyên nhân, thời điểm chuyển đổi và kết quả trong incident record.

Không cần lấy password từ log để giải quyết sự cố. Version ID, audit event, workload revision và kết quả kiểm tra kết nối đã cung cấp đủ manh mối để xác định sự không đồng bộ.

## 12. Những lỗi thường gặp

**Ghi toàn bộ environment để điều tra:** cách này có thể làm lộ token, password hoặc connection string. Chỉ ghi danh sách tên biến đã được phân loại an toàn và metadata revision cần thiết.

**Chỉ lưu tên nhánh hoặc alias latest:** nhánh Git và alias secret có thể di chuyển. Hãy lưu commit SHA hoặc version ID thực tế đã được áp dụng.

**Dùng resourceVersion của Kubernetes làm version phát hành duy nhất:** resourceVersion phục vụ API synchronization, không thay thế release ID hoặc revision có ý nghĩa xuyên môi trường.

**Băm secret rồi ghi hash vào log:** secret entropy thấp có thể bị dò đoán ngoại tuyến. Dùng version ID của secret manager và giữ giá trị bí mật trong hệ thống chuyên dụng.

**Cho rằng Secret trong Kubernetes đã được bảo vệ vì dùng Base64:** Base64 không phải mã hóa. Cần encryption at rest, RBAC, audit và quản lý quyền truy cập.

**Chỉ xác minh file cấu hình đã cập nhật:** ứng dụng có thể vẫn giữ giá trị cũ trong biến môi trường hoặc cache. Cần xác minh trạng thái thực tế của tiến trình và các giao dịch quan trọng.

**Rotation xong là thu hồi secret cũ ngay:** một số replica hoặc job đang chạy có thể chưa chuyển version. Cần theo dõi mức độ hoàn tất trước khi thu hồi.

## 13. Checklist truy vết an toàn

- [ ] Mỗi lần phát hành có release ID duy nhất.
- [ ] Artifact được ghi nhận bằng digest và liên kết với source commit.
- [ ] Cấu hình thông thường có revision hoặc version ID cụ thể.
- [ ] Fingerprint chỉ được tạo từ phần cấu hình đã loại bỏ trường nhạy cảm.
- [ ] Secret được tham chiếu bằng tên logic và version ID, không lưu giá trị.
- [ ] Alias như current hoặc latest được phân giải thành version ID thực tế khi phát hành.
- [ ] Log khởi động ghi release ID, config revision và metadata an toàn.
- [ ] Không có secret value trong log, trace, metric label, manifest công khai hoặc release record.
- [ ] Audit ghi danh tính, hành động, thời điểm và kết quả thay đổi.
- [ ] Quyền đọc secret được giới hạn theo workload và môi trường.
- [ ] Sau cập nhật, đã xác minh ứng dụng thực sự nạp revision và version dự kiến.
- [ ] Rotation và rollback có kiểm tra tương thích, thời gian chuyển đổi và kế hoạch thu hồi.

## Kết luận

Truy vết cấu hình an toàn dựa trên revision, version ID và release record thay vì ghi lại giá trị nhạy cảm. Cấu hình thông thường có thể được định danh bằng commit, bundle version hoặc fingerprint của phần không nhạy cảm; secret nên được tham chiếu bằng định danh và version ID do hệ thống quản lý secret cấp. Khi pipeline liên kết các thông tin này với artifact digest, workload revision, audit event và kết quả xác minh, đội vận hành có thể tái hiện và điều tra lần phát hành chính xác mà không làm lộ credential.
