# Đánh giá điều kiện quay lại phiên bản trước và giới hạn phục hồi dữ liệu

Khi một lần phát hành gây lỗi, đội vận hành thường muốn đưa ứng dụng trở lại phiên bản đã chạy ổn định. Với workload Kubernetes, thao tác rollback Deployment có thể khôi phục Pod template về revision trước đó. Tuy nhiên, trạng thái của database, file đã ghi, message đã phát, cache và dịch vụ bên ngoài không tự quay ngược theo image của ứng dụng.

Vì vậy, cần đánh giá riêng hai câu hỏi: **có thể quay lại mã ứng dụng hay không** và **dữ liệu đã thay đổi có thể được khôi phục đến trạng thái nào**. Rollback ứng dụng thường nhanh và ít rủi ro nếu phiên bản cũ vẫn tương thích với schema và dữ liệu hiện tại. Phục hồi dữ liệu có thể mất thời gian, làm mất các giao dịch phát sinh sau điểm khôi phục hoặc cần đối soát nghiệp vụ. Một kế hoạch phát hành an toàn phải xác định trước điều kiện quay lui, điểm phục hồi dữ liệu, RPO/RTO và cách xử lý các thay đổi không thể đảo ngược.

## Rollback ứng dụng không đồng nghĩa rollback dữ liệu

Rollback ứng dụng là đưa workload về một artifact và cấu hình ứng dụng trước đó, ví dụ image digest cũ hoặc revision Deployment đã lưu. Mục tiêu là khôi phục hành vi xử lý request.

Phục hồi dữ liệu là đưa database, volume hoặc hệ thống lưu trữ về một trạng thái dữ liệu đã xác định. Việc này có thể dùng backup, snapshot, transaction log hoặc cơ chế phục hồi của database. Phục hồi dữ liệu có thể ảnh hưởng các giao dịch hợp lệ đã được ghi sau thời điểm khôi phục.

| Hành động | Thành phần thay đổi | Điều không tự được khôi phục |
|---|---|---|
| `kubectl rollout undo` cho Deployment | Pod template của Deployment về revision trước. | Database schema, row đã ghi, message đã publish, file trên PVC, thay đổi ở dịch vụ ngoài. |
| Triển khai image digest cũ | Mã ứng dụng và runtime artifact. | Dữ liệu đã được phiên bản mới ghi hoặc migration đã thực hiện. |
| Tắt feature flag | Đường xử lý được bật/tắt trong ứng dụng. | Side effect đã xảy ra khi feature bật, ví dụ giao dịch, email hoặc message đã gửi. |
| Restore database backup | Database về trạng thái tại thời điểm backup hoặc theo quy trình restore. | Giao dịch sau điểm backup nếu không có log để replay; dữ liệu ở hệ thống khác. |
| Point-in-time recovery (PITR) | Database về thời điểm mục tiêu dựa trên backup và transaction log. | Side effect ngoài database, message đã giao, thanh toán hoặc email đã gửi. |

Một bản phát hành có thể rollback ứng dụng thành công nhưng phiên bản cũ vẫn lỗi vì schema đã được thay đổi theo cách không tương thích. Ngược lại, database có thể vẫn nguyên vẹn nhưng ứng dụng mới bị lỗi logic và chỉ cần quay image về bản cũ. Phải xác định đúng lớp bị ảnh hưởng trước khi chọn hành động.

```mermaid
flowchart TD
    A[Phát hiện lỗi sau release] --> B[Khoanh vùng lỗi và tác động]
    B --> C{Chỉ lỗi code/config?}
    C -->|Có| D{Phiên bản cũ tương thích dữ liệu hiện tại?}
    D -->|Có| E[Rollback ứng dụng]
    D -->|Không| F[Feature flag off hoặc forward fix]
    C -->|Không, dữ liệu bị hỏng/mất| G[Đánh giá backup, snapshot và transaction log]
    G --> H{Có điểm phục hồi phù hợp?}
    H -->|Có| I[Restore vào môi trường cách ly và xác minh]
    H -->|Không| J[Đối soát và phục hồi theo nguồn dữ liệu còn lại]
    I --> K[Quyết định chuyển dữ liệu hoặc cutover]
    E --> L[Kiểm tra ứng dụng, dữ liệu và SLO]
    F --> L
    K --> L
    J --> L
```

## Điều kiện cần xác minh trước khi rollback

Rollback an toàn khi artifact cũ còn truy cập được, cấu hình tương thích và dữ liệu hiện tại vẫn nằm trong phạm vi mà phiên bản cũ hiểu được. Cần đánh giá các điều kiện sau trước khi thực hiện:

1. **Artifact cũ sẵn có:** image digest, chart/package và cấu hình cần thiết vẫn tồn tại, có thể pull và đã được kiểm tra.
2. **Tương thích schema:** phiên bản cũ đọc và ghi được schema hiện tại; các cột, index, constraint và kiểu dữ liệu mới không làm câu truy vấn cũ thất bại.
3. **Tương thích dữ liệu:** phiên bản mới chưa ghi định dạng hoặc giá trị mà phiên bản cũ không hiểu, hoặc có bộ chuyển đổi tương thích.
4. **Tương thích giao thức:** message, event, cache entry và API giữa các dịch vụ vẫn tương thích khi một thành phần quay về phiên bản cũ.
5. **Side effect có thể kiểm soát:** giao dịch, thông báo, file và tác vụ nền đã phát sinh không bị thực hiện lặp hoặc diễn giải sai sau rollback.
6. **Cấu hình và credential:** Secret, ConfigMap, feature flag, quyền truy cập và endpoint cần cho phiên bản cũ vẫn còn hợp lệ.
7. **Trạng thái workload:** replica cũ có thể khởi động, mount PVC và đạt readiness trong thời gian mục tiêu.
8. **Kế hoạch dữ liệu:** nếu dữ liệu bị ảnh hưởng, đã xác định backup/PITR, điểm phục hồi, phạm vi mất dữ liệu và cách đối soát.

Không nên bắt đầu rollback chỉ vì rollout báo lỗi. Trước tiên cần phân biệt lỗi do image, cấu hình, dependency, migration, dữ liệu hay hạ tầng. Nếu nguyên nhân là dependency đang gián đoạn, quay ứng dụng về phiên bản cũ có thể không giải quyết được vấn đề.

## Xác định thay đổi nào có thể đảo ngược

Không phải thay đổi nào cũng có thao tác undo tương đương. Một số thay đổi có thể đảo ngược bằng cách triển khai lại artifact; một số cần migration ngược; một số khác chỉ có thể sửa theo hướng tiến về phía trước.

| Loại thay đổi | Khả năng đảo ngược | Rủi ro chính |
|---|---|---|
| Thay image của Deployment | Thường có thể quay về digest cũ nếu artifact còn và dữ liệu tương thích. | Phiên bản cũ không tương thích schema hoặc protocol mới. |
| Thay cấu hình hoặc feature flag | Thường có thể đặt lại giá trị trước. | Side effect đã xảy ra khi cấu hình/flag mới được bật. |
| Thêm cột nullable hoặc bảng mới | Thường giữ được khi quay ứng dụng cũ. | Ứng dụng cũ có thể không biết cột mới; migration vẫn còn trong schema. |
| Đổi tên hoặc xóa cột đang được dùng | Khó quay lại nếu code cũ cần cột đó. | Mất dữ liệu hoặc truy vấn cũ lỗi. |
| Chuyển đổi dữ liệu tại chỗ | Phụ thuộc khả năng chuyển đổi ngược và dữ liệu phát sinh sau migration. | Chuyển đổi mất thông tin hoặc không có phép biến đổi ngược chính xác. |
| Gửi message/event ra ngoài | Thường không thể thu hồi message đã được consumer xử lý. | Consumer cũ không hiểu schema mới hoặc side effect đã xảy ra. |
| Gửi email, thanh toán hoặc gọi API bên thứ ba | Không thể xóa sự kiện bên ngoài bằng rollback image. | Cần giao dịch bù, đối soát hoặc liên hệ hệ thống đích. |
| Xóa hoặc ghi đè file trên PVC/object storage | Chỉ phục hồi được nếu còn bản sao phù hợp. | Mất phiên bản trước hoặc phát sinh dữ liệu sau backup. |

Một migration có câu lệnh SQL ngược không có nghĩa là dữ liệu có thể khôi phục hoàn toàn. Ví dụ, đổi một trường từ `DECIMAL` sang số nguyên rồi làm tròn sẽ làm mất phần thập phân; đổi tên cột có thể đảo ngược về mặt cấu trúc, nhưng các giá trị mới ghi vào cột có thể không có trong cột cũ nếu ứng dụng không dual-write.

## Dùng chiến lược expand-and-contract để giữ tương thích

Một cách giảm rủi ro là thay đổi schema theo nhiều giai đoạn, để phiên bản cũ và mới có thể cùng hoạt động trong một khoảng thời gian. Mô hình thường gọi là **expand-and-contract**.

### Giai đoạn 1: Expand

Thêm cấu trúc mới mà không xóa hoặc đổi cấu trúc cũ đang được ứng dụng hiện tại sử dụng. Ví dụ thêm cột `display_name` nullable trong khi vẫn giữ `full_name`.

```sql
ALTER TABLE customers
ADD COLUMN display_name VARCHAR(200);
```

Migration thêm cột thường ít ảnh hưởng đến code cũ nếu database hỗ trợ thao tác online phù hợp. Dù vậy, cần xem xét lock, thời gian chạy, kích thước bảng, index và cơ chế DDL của database cụ thể.

### Giai đoạn 2: Deploy code tương thích cả hai cấu trúc

Phiên bản mới có thể đọc giá trị mới và fallback về cột cũ; khi ghi, có thể cập nhật cả hai cột trong giai đoạn chuyển tiếp. Phiên bản cũ vẫn hoạt động vì cột cũ chưa bị xóa.

Ví dụ logic khái niệm:

```text
read:
  value = display_name nếu đã có
          ngược lại full_name

write:
  cập nhật full_name
  cập nhật display_name
```

Dual-write cần xử lý lỗi một trong hai thao tác, transaction boundary và khả năng retry. Nếu không thể bảo đảm hai giá trị đồng nhất, hãy dùng một nguồn dữ liệu có thẩm quyền và quy trình đồng bộ có kiểm soát.

### Giai đoạn 3: Backfill và xác minh

Chuyển dữ liệu cũ sang cấu trúc mới theo batch, có checkpoint, giới hạn tải và khả năng chạy lại an toàn. Sau backfill, đối chiếu số lượng bản ghi, giá trị null, checksum hoặc các quy tắc nghiệp vụ. Không xóa cột cũ chỉ vì job backfill đã kết thúc; cần xác minh mọi consumer đã chuyển sang cấu trúc mới.

### Giai đoạn 4: Contract

Sau khi tất cả phiên bản và consumer không còn phụ thuộc cấu trúc cũ, mới lên kế hoạch ngừng ghi và xóa cột cũ trong một release riêng. Đây là bước có thể làm rollback khó hơn. Cần giữ backup, xác nhận thời gian tương thích đã kết thúc và có kế hoạch forward recovery nếu contract migration thất bại.

Expand-and-contract giúp duy trì cửa sổ tương thích; nó không làm mọi migration trở nên reversible. Bước contract nên được tách khỏi lần phát hành code đầu tiên để có thời gian quan sát và quyết định.

## Tương thích message, event và cache

Rollback code cũng có thể thất bại ở ranh giới giữa các dịch vụ. Một producer mới có thể gửi event với field bắt buộc hoặc enum mới mà consumer cũ không hiểu. Một consumer mới có thể ghi cache theo định dạng mà phiên bản cũ không đọc được.

Trước khi rollback, cần kiểm tra:

- Event/message mới có giữ field cũ và quy tắc schema compatibility không?
- Consumer cũ có bỏ qua field không biết hay sẽ từ chối message?
- Có message đang nằm trong queue được tạo bởi phiên bản mới không?
- Message đã được xử lý có tạo side effect không thể lặp an toàn không?
- Cache key/version có thay đổi không; phiên bản cũ có thể đọc cache mới không?
- Có thể vô hiệu hóa cache hoặc dùng namespace/version riêng mà không gây cache stampede không?

Một cách triển khai an toàn là thêm field tùy chọn trước, triển khai consumer hiểu cả schema cũ và mới, sau đó mới để producer gửi field mới. Khi cần rollback consumer, producer vẫn phải giữ tương thích với consumer cũ trong cửa sổ rollback.

Với message queue, nên dùng schema registry hoặc quy ước version hóa event, idempotent consumer và dead-letter queue. Không xóa message chỉ để rollback ứng dụng; cần đánh giá khả năng xử lý lại và đối soát.

## Phân biệt rollback, roll forward và feature flag

Rollback không phải lúc nào cũng là cách phục hồi tốt nhất. Có ba lựa chọn phổ biến:

| Lựa chọn | Khi phù hợp | Điều kiện |
|---|---|---|
| Rollback | Lỗi nằm trong code/config mới và phiên bản cũ tương thích trạng thái hiện tại. | Artifact cũ sẵn có; schema, dữ liệu và protocol tương thích. |
| Roll forward | Migration hoặc dữ liệu đã chuyển sang trạng thái mà code cũ không hỗ trợ; có thể sửa lỗi bằng bản vá mới. | Có cách khắc phục an toàn và triển khai được trong thời gian chấp nhận. |
| Tắt feature flag | Lỗi tập trung ở một chức năng mới được bật bằng flag. | Flag có thể tắt an toàn và không có side effect cần xử lý thêm. |

Feature flag giúp tắt nhanh một nhánh xử lý mà không cần thay image. Tuy nhiên, tắt flag không đảo ngược dữ liệu đã ghi hoặc các hành động đã gửi đến hệ thống ngoài. Flag cũng cần có chủ sở hữu, thời hạn dọn dẹp và kiểm thử ở cả trạng thái bật/tắt.

Nếu code mới đã ghi schema không tương thích, roll forward bằng bản vá có thể an toàn hơn cố khôi phục database. Việc lựa chọn cần dựa trên trạng thái thực tế của dữ liệu và thời gian khôi phục, không chỉ dựa trên mong muốn đưa version number về trước.

## Kubernetes rollback khôi phục những gì?

Deployment lưu revision của Pod template. Khi triển khai một Pod template mới, Deployment controller tạo ReplicaSet mới; lịch sử revision cho phép xem và quay lại template trước đó trong phạm vi lịch sử còn được giữ.

Các lệnh thường dùng:

```bash
# Xem trạng thái rollout
kubectl rollout status deployment/catalog-api -n production

# Xem lịch sử revision
kubectl rollout history deployment/catalog-api -n production

# Xem thay đổi của một revision
kubectl rollout history deployment/catalog-api \
  -n production --revision=4

# Quay về revision trước
kubectl rollout undo deployment/catalog-api -n production

# Quay về revision cụ thể
kubectl rollout undo deployment/catalog-api \
  -n production --to-revision=4
```

Rollback Deployment cập nhật Pod template để controller tạo lại Pod theo revision được chọn. Nó không khôi phục database, PVC, message queue hoặc tài nguyên bên ngoài. Nếu cấu hình được tham chiếu qua ConfigMap/Secret mutable, cần xem revision có lưu tên tham chiếu nào và nội dung object hiện tại có còn tương thích hay không; rollout undo không tự phục hồi phiên bản nội dung của ConfigMap/Secret.

`revisionHistoryLimit` quyết định số ReplicaSet cũ được giữ để rollback. Nếu lịch sử đã bị dọn, revision mong muốn có thể không còn. Artifact image cũng phải còn trong registry và có thể tải xuống. Vì vậy, hãy giữ image theo digest và quản lý retention của registry đủ lâu cho cửa sổ rollback.

## Image digest và cấu hình phải có thể tái lập

Tag như `latest` hoặc tag có thể bị ghi đè làm cho revision cũ không chắc chắn trỏ đến cùng nội dung image. Với phát hành cần rollback, nên dùng tag bất biến theo release và/hoặc image digest.

Ví dụ:

```yaml
containers:
  - name: api
    image: registry.example.com/team/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
```

Digest trong ví dụ chỉ là placeholder. Pipeline cần ghi nhận digest thật của artifact đã được kiểm thử. Ngoài image, cần lưu manifest/chart, giá trị cấu hình, feature flag và dependency version tương ứng để có thể tái lập trạng thái phát hành trước.

Không nên xóa image cũ ngay sau khi phát hành thành công. Registry retention cần bao phủ thời gian phát hiện lỗi, thời gian phê duyệt và thời gian phục hồi. Cần kiểm tra quyền pull của node và credential registry còn hiệu lực.

## Phục hồi dữ liệu: backup, snapshot và PITR

Khi dữ liệu bị hỏng hoặc cần quay về thời điểm trước, có thể dùng nhiều phương thức. Chúng khác nhau về tính nhất quán, độ chi tiết và thời gian phục hồi.

| Phương thức | Điểm khôi phục | Ưu điểm | Giới hạn |
|---|---|---|---|
| Logical backup | Thời điểm export hoặc phạm vi object được xuất. | Có thể phục hồi database/schema/table tùy công cụ. | Restore có thể chậm với dữ liệu lớn; phụ thuộc schema và phiên bản. |
| Physical/base backup | Trạng thái file dữ liệu của database tại thời điểm backup. | Phù hợp tập dữ liệu lớn và phục hồi theo công cụ database. | Cần tương thích phiên bản, cấu hình và transaction log đi kèm. |
| Volume snapshot | Trạng thái volume tại thời điểm snapshot. | Tạo bản sao volume nhanh tùy backend. | Có thể chỉ crash-consistent; snapshot nhiều volume cần đồng bộ thời điểm. |
| Point-in-time recovery | Thời điểm mục tiêu trong phạm vi backup và log liên tục. | Có thể replay transaction log đến trước khi lỗi xảy ra. | Cần đầy đủ backup chain và WAL/binlog; thao tác restore phức tạp hơn. |

Snapshot volume không mặc nhiên là backup nhất quán ở mức ứng dụng. Database có thể đang ghi đồng thời vào data file, WAL và metadata. Cần dùng cơ chế backup/snapshot tích hợp của database hoặc quy trình quiesce/freeze phù hợp. Với nhiều volume, phải bảo đảm chúng được chụp nhất quán theo một nhóm hoặc theo quy trình database hỗ trợ.

Replication không thay thế backup. Xóa nhầm bảng, ghi dữ liệu sai hoặc ransomware có thể được replicate sang các replica khác. Backup cần độc lập với cụm chính, có retention, kiểm soát quyền và kiểm thử restore.

## RPO và RTO đặt giới hạn cho phục hồi

Hai mục tiêu cần xác định trước khi chọn điểm khôi phục:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường được biểu diễn bằng khoảng thời gian dữ liệu.
- **RTO (Recovery Time Objective):** thời gian tối đa chấp nhận để đưa dịch vụ về mức hoạt động đã thống nhất.

Ví dụ RPO 5 phút nghĩa là tổ chức chấp nhận mất tối đa khoảng 5 phút dữ liệu theo cách đo đã thống nhất. RTO 30 phút nghĩa là dịch vụ cần được khôi phục trong vòng 30 phút. Đây là mục tiêu thiết kế và kiểm thử, không phải bảo đảm tự động của Kubernetes hay storage provider.

Nếu chỉ có snapshot mỗi giờ, RPO thực tế có thể gần một giờ hoặc hơn tùy thời điểm snapshot và lỗi. Nếu có backup base cùng transaction log liên tục, PITR có thể giảm khoảng mất dữ liệu, miễn là log đầy đủ và có thể replay. RTO phụ thuộc kích thước dữ liệu, thông lượng restore, thời gian recovery database, xác minh và cutover.

Trước khi chọn phương thức, cần xác định:

1. Điểm thời gian cuối cùng chắc chắn dữ liệu còn đúng.
2. Có transaction log liên tục từ backup đến điểm mục tiêu hay không.
3. Phạm vi cần phục hồi: toàn database, một bảng, một tenant, một PVC hay một dịch vụ.
4. Có thể phục hồi vào môi trường cách ly để xác minh trước khi thay production không.
5. Dữ liệu phát sinh sau điểm khôi phục có cần giữ hoặc đối soát không.
6. Có đáp ứng RPO/RTO đã cam kết không.

## Restore có thể làm mất dữ liệu hợp lệ sau điểm khôi phục

Giả sử database được restore về 10:00 vì một migration lúc 10:15 làm hỏng dữ liệu. Các giao dịch hợp lệ từ 10:00 đến 10:15 có thể biến mất khỏi bản restore. Nếu dịch vụ tiếp tục ghi sau 10:15, những giao dịch đó cũng có thể bị mất khi cutover sang bản restore.

Trước khi restore production, cần:

- Ngăn hoặc giới hạn ghi để tránh dữ liệu tiếp tục thay đổi trong quá trình phục hồi.
- Chọn điểm khôi phục dựa trên thời điểm lỗi bắt đầu, không chỉ thời điểm phát hiện.
- Giữ lại bản dữ liệu hiện tại để điều tra và trích xuất giao dịch hợp lệ nếu cần.
- Restore vào volume/database riêng, chạy consistency check và xác minh nghiệp vụ.
- Xác định cách xử lý giao dịch sau điểm khôi phục: replay, đối soát, nhập lại hoặc chấp nhận mất theo RPO.
- Chỉ cutover khi có quyết định rõ ràng về dữ liệu và thời điểm ngừng ghi.

Không restore trực tiếp đè lên volume production chỉ để thử. Dùng bản sao riêng giúp kiểm tra khả năng phục hồi và giữ lại nguồn điều tra nếu kết quả không đúng.

## Giao dịch ngoài database cần cơ chế bù

Database rollback không thể tự thu hồi email đã gửi, thanh toán đã thực hiện, webhook đã giao hoặc message consumer đã xử lý. Những hành động này là side effect ở hệ thống khác.

Một số hệ thống dùng **saga** hoặc giao dịch bù (*compensating transaction*) để xử lý. Ví dụ, nếu một quy trình đặt hàng đã giữ tồn kho và trừ tiền nhưng bước cuối thất bại, hệ thống có thể phát lệnh hoàn tiền và giải phóng tồn kho. Đây là một hành động nghiệp vụ mới, không phải xóa dấu vết giao dịch cũ.

Để phục hồi an toàn:

- Ghi nhận operation ID hoặc idempotency key cho từng thao tác.
- Dùng transactional outbox/inbox hoặc cơ chế tương đương để tránh mất liên kết giữa ghi database và publish event.
- Thiết kế consumer idempotent để phát lại message không tạo side effect trùng.
- Có báo cáo đối soát giữa database nội bộ và hệ thống thanh toán/đối tác.
- Xác định quy trình bù, quyền phê duyệt và cách ghi audit.

Không nên giả định replay backup hoặc message queue sẽ tự tái tạo đúng trạng thái của mọi dịch vụ ngoài. Phải xác định hệ thống nào là nguồn dữ liệu có thẩm quyền cho từng giao dịch.

## Phục hồi volume trong Kubernetes

Với storage hỗ trợ CSI snapshot, có thể tạo `VolumeSnapshot` rồi dùng snapshot làm nguồn cho PVC mới. Việc này khôi phục block/file volume theo snapshot; database vẫn cần quy trình recovery phù hợp trước khi nhận traffic.

Ví dụ PVC mới từ snapshot:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: database-restore
  namespace: recovery
spec:
  storageClassName: fast-block
  dataSource:
    name: database-before-release
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 100Gi
```

Ví dụ yêu cầu `VolumeSnapshot` đã tồn tại trong namespace `recovery`, CSI snapshot controller/driver đã được cài và StorageClass hỗ trợ restore. Tên StorageClass, dung lượng và access mode phải phù hợp với backend. Không phải mọi CSI driver hỗ trợ mọi kiểu snapshot hoặc clone.

Khi restore cho StatefulSet, cần kiểm tra cách gắn PVC mới với ordinal, member identity và quy trình bootstrap database. Không gắn cùng một volume dữ liệu vào hai writer độc lập. Nếu cần tạo môi trường phục hồi để kiểm tra, dùng namespace, PVC và Service riêng để tránh nhầm endpoint với production.

## Quy trình quyết định rollback hay phục hồi dữ liệu

Một quyết định có thể đi theo thứ tự sau:

1. **Xác định phạm vi lỗi:** code, cấu hình, dependency, schema, dữ liệu hay side effect ngoài hệ thống.
2. **Dừng khuếch đại:** tắt feature flag, ngừng rollout, hạn chế ghi hoặc giảm traffic nếu cần.
3. **Đánh giá tương thích:** kiểm tra phiên bản cũ với schema, event, cache và dữ liệu hiện tại.
4. **Chọn hướng xử lý:** rollback code, roll forward, tắt feature flag, rebuild replica hay restore dữ liệu.
5. **Xác định điểm phục hồi:** chọn backup/snapshot/PITR và tính mất dữ liệu dự kiến theo RPO.
6. **Thử phục hồi cách ly:** restore vào môi trường riêng, kiểm tra consistency và nghiệp vụ.
7. **Lập kế hoạch cutover:** xác định cửa sổ ngừng ghi, xử lý giao dịch phát sinh và đổi endpoint.
8. **Xác minh sau phục hồi:** kiểm tra dữ liệu, schema, replication, request và metric SLO.
9. **Theo dõi và đối soát:** kiểm tra giao dịch trùng/mất, message backlog và side effect ngoài database.
10. **Ghi nhận:** lưu revision, digest, điểm khôi phục, thời gian thực tế, quyết định và bằng chứng kiểm tra.

### Ma trận quyết định tham khảo

| Tình huống | Hướng ưu tiên | Không nên làm ngay |
|---|---|---|
| Code mới lỗi, schema không đổi, phiên bản cũ tương thích | Rollback ứng dụng. | Restore database không cần thiết. |
| Feature mới gây lỗi và có flag độc lập | Tắt flag, sau đó đánh giá rollback. | Giả định flag đảo ngược side effect đã xảy ra. |
| Schema đã thêm cấu trúc tương thích ngược | Rollback code có thể an toàn sau khi kiểm tra consumer. | Xóa cột/bảng mới chỉ để đưa schema về giống trước. |
| Schema đã xóa/đổi cấu trúc mà code cũ cần | Roll forward hoặc phục hồi schema/dữ liệu theo kế hoạch đã kiểm thử. | Triển khai code cũ ngay mà không kiểm tra truy vấn. |
| Dữ liệu bị ghi sai nhưng backup/PITR còn tốt | Cách ly, restore và đối soát trước cutover. | Restore đè production mà chưa tính giao dịch sau điểm phục hồi. |
| Message/event mới đã được xử lý ở dịch vụ ngoài | Roll forward hoặc dùng quy trình bù/đối soát. | Mong đợi rollback image thu hồi được side effect. |
| Dependency/hạ tầng đang lỗi độc lập với release | Khắc phục dependency và giảm tải; rollback chỉ khi release cũng có lỗi. | Rollback liên tục nhiều workload khi nguyên nhân chung chưa được xử lý. |

## Runbook rollback ứng dụng trên Kubernetes

Trước khi rollback, ghi nhận trạng thái hiện tại và xác nhận revision mục tiêu:

```bash
# Xem rollout hiện tại
kubectl rollout status deployment/catalog-api -n production

# Xem lịch sử
kubectl rollout history deployment/catalog-api -n production

# Xem Pod, image và trạng thái Ready
kubectl get pods -n production -l app=catalog-api -o wide

# Kiểm tra event gần đây
kubectl get events -n production --sort-by=.metadata.creationTimestamp
```

Nếu quyết định rollback và phiên bản cũ đã được xác nhận tương thích:

```bash
# Quay về revision trước
kubectl rollout undo deployment/catalog-api -n production

# Theo dõi rollout
kubectl rollout status deployment/catalog-api -n production

# Xác minh image và replica
kubectl get deployment catalog-api -n production -o wide
kubectl get pods -n production -l app=catalog-api -o wide
```

Nếu cần chọn revision cụ thể, dùng `--to-revision`. Không chạy rollback mù khi chưa kiểm tra history, vì revision trước gần nhất có thể không phải bản ổn định mong muốn. Sau rollback, kiểm tra Service endpoints, readiness, error rate, latency, log và các luồng nghiệp vụ quan trọng.

Lệnh `rollout undo` là thao tác thay đổi trạng thái cluster. Trong production, cần thực hiện theo quyền và quy trình incident/release của tổ chức. Bài học này mô tả cách vận hành, không yêu cầu chạy lệnh trên cluster thật.

## Runbook phục hồi dữ liệu

Một quy trình restore production thường gồm các giai đoạn:

1. Xác định database/volume và điểm thời gian dữ liệu bắt đầu sai.
2. Tạm dừng job ghi, consumer hoặc luồng đồng bộ có thể làm thay đổi dữ liệu.
3. Tạo bản sao bảo toàn trạng thái hiện tại để điều tra và trích xuất giao dịch cần giữ.
4. Chọn backup base, snapshot và transaction log phù hợp với mục tiêu RPO.
5. Restore vào môi trường cách ly hoặc PVC mới.
6. Chạy công cụ recovery/check của database và xác minh schema, row count, constraint, checksum hoặc quy tắc nghiệp vụ.
7. Xác định dữ liệu phát sinh sau điểm khôi phục cần replay hoặc đối soát.
8. Kiểm tra ứng dụng tương thích với dữ liệu đã phục hồi.
9. Thực hiện cutover có kiểm soát, bảo đảm chỉ có writer được phép hoạt động.
10. Theo dõi lỗi, replication, queue và giao dịch; hoàn thành đối soát trước khi đóng sự cố.

Thời gian thực tế cần được đo qua diễn tập. Một backup có thể tồn tại nhưng restore thất bại vì thiếu encryption key, credential, transaction log, image tương thích hoặc dung lượng storage. Chỉ số “backup job thành công” chưa chứng minh có thể đáp ứng RTO.

## Kiểm thử khả năng rollback trước khi phát hành

Rollback nên được thử ở staging hoặc môi trường đại diện, gồm cả code và dữ liệu:

- Triển khai phiên bản mới trên dữ liệu có cấu trúc và kích thước gần production.
- Chạy migration và các luồng ghi quan trọng.
- Triển khai lại phiên bản cũ và kiểm tra đọc/ghi dữ liệu mới.
- Kiểm tra consumer cũ với message do producer mới tạo.
- Kiểm tra feature flag tắt/bật và hành vi side effect.
- Thử khôi phục backup/snapshot vào môi trường riêng.
- Đo thời gian restore, recovery, xác minh và cutover so với RTO.
- Kiểm tra RPO thực tế bằng cách xác định giao dịch cuối cùng có thể phục hồi.
- Diễn tập đối soát giao dịch ngoài database và xử lý message trùng.

Kết quả kiểm thử cần lưu artifact version, schema version, migration version, backup identifier, điểm PITR, thời gian hoàn tất và các giới hạn đã phát hiện. Nếu rollback chỉ thành công khi chưa có dữ liệu mới, điều kiện đó phải được ghi rõ trong kế hoạch release.

## Các sai lầm thường gặp

- Cho rằng `kubectl rollout undo` đưa database và PVC về trạng thái trước release.
- Dùng tag image có thể ghi đè khiến không xác định được artifact cũ.
- Xóa cấu trúc schema cũ ngay trong cùng release thêm cấu trúc mới.
- Chạy migration phá hủy dữ liệu trước khi phiên bản mới được xác minh.
- Restore backup mà không tính các giao dịch hợp lệ phát sinh sau điểm backup.
- Dùng volume snapshot không nhất quán trong khi database đang ghi nhiều file liên quan.
- Cho rằng replication thay thế backup độc lập.
- Retry hoặc replay message mà không có idempotency, gây side effect trùng.
- Rollback consumer trong khi producer vẫn phát event không tương thích.
- Chỉ kiểm tra Pod Ready mà không xác minh dữ liệu và nghiệp vụ.
- Không diễn tập restore và chỉ phát hiện thiếu log/credential khi có sự cố thật.

## Ghi nhớ

Rollback Deployment chỉ khôi phục Pod template; nó không đảo ngược schema, dữ liệu, message hoặc side effect ngoài hệ thống. Trước khi quay lại phiên bản cũ, phải xác minh artifact, cấu hình, schema, dữ liệu và protocol còn tương thích. Expand-and-contract tạo cửa sổ để phiên bản cũ và mới cùng hoạt động; migration phá hủy hoặc chuyển đổi mất thông tin có thể khiến rollback không còn an toàn.

Khi dữ liệu bị ảnh hưởng, hãy chọn backup, snapshot hoặc PITR theo RPO/RTO, restore cách ly, xác minh rồi mới cutover. Tính trước giao dịch hợp lệ sau điểm khôi phục và các side effect cần đối soát hoặc bù. Kiểm thử rollback cả code lẫn dữ liệu trước khi phát hành và ghi rõ điều kiện chuyển từ rollback sang roll forward hoặc phục hồi dữ liệu.
