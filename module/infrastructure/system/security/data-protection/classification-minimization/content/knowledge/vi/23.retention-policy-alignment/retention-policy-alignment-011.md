# Đồng bộ retention label

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **retention label (nhãn lưu giữ dữ liệu)** và vì sao phải đồng bộ nó với **mục đích xử lý, mức phân loại, loại dữ liệu, nơi lưu, bản sao và trạng thái nghiệp vụ**, thay vì chỉ đặt một thời hạn cố định cho toàn bộ database.
- Phân biệt **retention label**, **sensitivity/classification label**, **access label**, **legal hold**, **retention schedule**, **TTL**, **deletion state** và **policy version**; hiểu những khái niệm này liên quan nhưng không thay thế nhau.
- Xác định **đối tượng gán nhãn** ở cấp dataset, document, record, field, event, file export hoặc bản sao; quy tắc kế thừa/ghi đè; nguồn chính sách có thẩm quyền; và cơ chế phát hiện nhãn thiếu, sai hoặc xung đột.
- Thiết kế quy trình đồng bộ từ **policy registry → source of record → API/event/CDC → kho dữ liệu đích → retention job → deletion/restore**, kèm phiên bản và bằng chứng thực thi.
- Mô tả chính xác **mốc bắt đầu tính thời hạn**, điều kiện kết thúc mục đích, ngoại lệ lưu giữ có cơ sở, các trạng thái chờ xử lý, thứ tự sự kiện và quy tắc khi đồng bộ thất bại.
- Kiểm soát nhãn và hạn lưu cho **database, cache, log, trace, queue, DLQ, data lake, object storage, export, đối tác, backup, staging/test và dữ liệu dẫn xuất**.
- Xây dựng **ma trận mapping, metadata YAML, mã Java/Spring Boot giả lập, SQL kiểm tra, sơ đồ Mermaid, test matrix, case study và checklist** để triển khai an toàn.
- Phân biệt **đã gán nhãn**, **đã áp chính sách**, **đã hết hạn**, **đã xóa ở từng nơi** và **đã xác minh kết quả**; không khẳng định hoàn thành chỉ vì bảng nguồn được cập nhật.

## 1. Đồng bộ retention label là gì?

**Retention label** là nhãn hoặc tham chiếu chính sách dùng để xác định **quy tắc lưu giữ và xử lý dữ liệu khi hết thời hạn/mục đích**, chẳng hạn mốc bắt đầu tính hạn, khoảng giữ, cách xét ngoại lệ, hành động khi hết hạn, owner và phiên bản chính sách. Nhãn không nhất thiết phải chứa trực tiếp số ngày; trong hệ thống phức tạp, nó thường **trỏ tới một policy có quản trị**.

**Đồng bộ retention label** là việc bảo đảm những tài sản và bản sao cần tuân theo cùng quyết định lưu giữ **nhận đúng nhãn, đúng policy version và trạng thái lifecycle**, đồng thời mỗi nơi thực thi đúng hành động thuộc phạm vi của mình và báo lại kết quả.

Ví dụ, một đơn hàng có thể đi qua:

```text
Order DB
  → Event bus
  → Shipping Worker
  → Carrier Export
  → Data Warehouse
  → Application Log / Trace
  → Backup / Snapshot
```

Nếu Order DB ghi `retention_label=ORDER_ACTIVE` nhưng export bên thứ ba hoặc log raw payload vẫn được giữ vô hạn, việc gắn nhãn **chưa đồng bộ về mặt hiệu lực**. Nếu warehouse chỉ cần số liệu tổng hợp nhưng lại nhận nguyên hồ sơ và kế thừa thời hạn của bản gốc, hệ thống cũng chưa đạt mục tiêu **tối thiểu hóa lưu trữ**.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, đây là cầu nối giữa **phân loại dữ liệu** và **minimization theo vòng đời**: biết dữ liệu là gì, ai cần dùng, vì sao giữ, tới khi nào, ở đâu có bản sao, và có thể chứng minh điều gì đã xảy ra khi dữ liệu không còn cần thiết.

> **Nguyên tắc:** **Nhãn là tín hiệu chính sách, không phải hành động xóa.** Đồng bộ thành công phải chứng minh cả việc xác định đúng phạm vi lẫn việc áp dụng, xử lý ngoại lệ và kiểm tra kết quả ở các nơi giữ dữ liệu.

### 1.1. Đồng bộ cái gì?

Một hệ thống thường phải đồng bộ **bốn lớp**:

1. **Quyết định:** mục đích, policy, nhãn, ngoại lệ và căn cứ lưu giữ được phê duyệt.
2. **Metadata:** asset/record identifier, label, policy version, mốc tính hạn, trạng thái và nguồn quyết định.
3. **Enforcement:** TTL, partition expiry, object lifecycle, job xóa, hạn truy cập, điều kiện hold và xử lý downstream.
4. **Evidence:** bản ghi job, kết quả theo asset, retry, exception, acknowledgement và kết quả kiểm chứng.

Chỉ đồng bộ chuỗi `RET-30D` mà không đồng bộ mốc bắt đầu hoặc consumer không có enforcement thì vẫn có thể dẫn đến xóa sớm, xóa muộn hoặc không xóa.

### 1.2. Đồng bộ không đồng nghĩa mọi nơi có cùng thời hạn

Một số liệu tổng hợp không nhận diện được cá nhân có thể có mục đích và quy tắc lưu riêng; log kỹ thuật phục vụ điều tra lỗi có thể cần khoảng khác với bản ghi đơn hàng; backup phục vụ khôi phục có lifecycle khác database online.

Điều cần đồng bộ là **quyết định nhất quán với mục đích và nghĩa vụ cho từng asset**, cùng đường lineage về nguồn, **không phải ép mọi copy có cùng một timestamp xóa**. Khi có khác biệt, phải có **lý do, policy owner, quyền và khả năng kiểm chứng**.

## 2. Phân biệt retention label và các nhãn liên quan

| Khái niệm | Câu hỏi nó trả lời | Ví dụ minh họa | Không thay thế được |
|---|---|---|---|
| **Classification/sensitivity label** | Dữ liệu nhạy cảm tới mức nào, cần bảo vệ ra sao? | `CONFIDENTIAL`, `RESTRICTED` | Thời hạn giữ theo mục đích |
| **Retention label** | Quy tắc lưu/loại áp cho asset nào? | `ORDER_LIFECYCLE_V2` | Xác nhận một dữ liệu cụ thể đã xóa |
| **Purpose label/reference** | Dữ liệu được dùng cho mục đích nào? | `P-DELIVERY`, `P-SETTLEMENT` | Điều kiện pháp lý hoặc quyền truy cập |
| **Access label/policy** | Ai được đọc, sửa, export hoặc giải mã? | `shipping-worker.read_assigned` | Điều kiện hết hạn hoặc legal hold |
| **Retention schedule** | Khi nào tính hạn, giữ trong điều kiện nào và kết thúc ra sao? | Tính từ lúc đóng case, theo chính sách duyệt | Khả năng thực thi của hệ lưu trữ |
| **TTL (time-to-live)** | Thời gian còn sống của một key/object/copy cụ thể? | Cache hết hạn từ lúc tạo key | Toàn bộ vòng đời và các bản sao |
| **Legal/regulatory hold** | Có yêu cầu có cơ sở để tạm dừng xóa trong phạm vi nào? | Hold theo hồ sơ/vụ việc | Quyền thu thập/chia sẻ mới |
| **Deletion state** | Xử lý xóa đang ở đâu? | `PENDING`, `IN_PROGRESS`, `VERIFIED` | Retention policy đã được phê duyệt |
| **Policy version** | Bộ quy tắc nào áp dụng khi đánh giá? | `retention-order-v3` | Thời điểm thực thi và evidence |
| **Archive tier** | Bản dữ liệu đang nằm ở lớp lưu nào? | Hot, cold, archive | Lý do hợp lệ để giữ dữ liệu |
| **Data owner** | Ai chịu trách nhiệm quyết định về asset? | Order Business Owner | Người vận hành storage đã thực hiện xóa |

### 2.1. Classification không quyết định được một thời hạn duy nhất

Dữ liệu `RESTRICTED` có thể cần lưu lâu trong một hoàn cảnh và rất ngắn trong hoàn cảnh khác. Dữ liệu `INTERNAL` có thể vẫn phải được xóa khi hết mục đích. Mức nhạy cảm ảnh hưởng **mã hóa, quyền, masking, audit và ưu tiên kiểm soát**, nhưng không đủ để suy ra một số ngày.

Không đặt quy tắc “mọi dữ liệu RESTRICTED xóa sau 30 ngày” nếu không có đánh giá mục đích, nghĩa vụ và loại tài sản cụ thể. Các con số trong bài là **minh họa kỹ thuật**, không phải thời hạn pháp lý áp dụng chung.

### 2.2. Nhãn “được giữ” khác “được sử dụng”

Một record có thể cần được giữ vì nghĩa vụ hoặc một ngoại lệ đã được duyệt, nhưng **không được dùng tiếp cho marketing, profiling hoặc chia sẻ sang đối tác mới**. Vì thế phải tách **retention permission** với **processing/access/sharing permission**.

Ví dụ, dữ liệu nằm trong hold có thể cần bị khóa truy cập thông thường, chỉ cho workflow điều tra có quyền. Hold không phải lời cho phép tái sử dụng dữ liệu vào mọi mục đích.

### 2.3. Một nhãn không nên đồng thời có quá nhiều nghĩa

Nếu chuỗi `VIP_SENSITIVE_KEEP_LONG` được dùng vừa để phân loại, vừa cấp quyền VIP, vừa quyết định giữ lâu, thay đổi chính sách ở một chiều dễ gây tác dụng phụ ở chiều khác.

Nên dùng các thuộc tính riêng, có quan hệ do policy registry điều phối:

```yaml
data_category: order_contact_data
classification_label: CONFIDENTIAL
purpose_ref: P-DELIVERY
retention_label: SHIPMENT_FULFILLMENT_LIFECYCLE
access_policy_ref: SHIPPING_ASSIGNED_ONLY
policy_version: 3
```

Ví dụ YAML chỉ mô tả **metadata**, không tự tạo quyền hoặc xóa dữ liệu.

## 3. Vì sao retention label thường bị lệch?

Một hệ thống có nhiều nơi lưu và nhiều đội triển khai, nên “cùng một dữ liệu” dễ có **nhiều bản mô tả lifecycle khác nhau**.

| Nguyên nhân | Ví dụ | Hậu quả |
|---|---|---|
| **Không có policy owner** | Mỗi team tự chọn retention | Bản giữ lâu hơn mục đích hoặc xóa thiếu |
| **Label chỉ được gắn tại nguồn** | Order DB có nhãn, CSV export không có | Không xác định được bản sao hết hạn |
| **Schema drift** | Field mới xuất hiện trong event serializer | Consumer nhận dữ liệu chưa có policy |
| **Copy không giữ metadata** | ETL `SELECT *` rồi tạo bảng mới | Data lineage và retention context bị mất |
| **Cùng nhãn nhưng mốc tính khác** | Một bên tính từ tạo đơn, bên kia từ đóng đơn | Xóa quá sớm/quá muộn |
| **Sai phân biệt bản dẫn xuất** | BI aggregate bị coi là raw personal data, hoặc ngược lại | Retention không đúng dữ liệu thực |
| **Default vô thời hạn** | Log index, DLQ, object store không có TTL | Phát sinh bản sao ngoài mục đích |
| **Thay đổi policy không version** | Sửa số ngày trong config | Dữ liệu cũ/mới bị xử lý không kiểm chứng |
| **Replay/CDC đến sai thứ tự** | Label cũ ghi đè label mới | Xóa/giữ sai |
| **External recipient** | Carrier giữ data sau khi ngừng hợp đồng | Offboarding không quản lý dữ liệu đã nhận |
| **Backup/restore** | Snapshot cũ hồi sinh bản ghi đã xóa | Không nhất quán với deletion state |
| **Hold không scope** | Tạm ngừng xóa cả dataset vì một vụ việc | Giữ thừa diện rộng |
| **Policy fallback fail-open** | Không tra được registry nên gắn `NO_EXPIRY` | Dữ liệu bị giữ không xác định |
| **Xóa không có acknowledgement** | Source phát delete event rồi đóng task | Không biết consumer nào đã xử lý |

### 3.1. Nguy cơ xóa quá sớm

Tối thiểu hóa không có nghĩa “càng xóa nhanh càng đúng”. Xóa bản ghi phục vụ đối soát hợp lệ hoặc vô hiệu hóa khóa giải mã dùng chung quá sớm có thể gây mất khả năng thực hiện nghiệp vụ, không thể phục hồi hoặc không đáp ứng nghĩa vụ cần thiết.

Khi điều chỉnh thời hạn, phải đánh giá **mốc phát sinh, nguồn chính sách, ngoại lệ, khả năng phục hồi và dữ liệu vẫn được phép giữ**.

### 3.2. Nguy cơ giữ quá lâu

Một luồng raw events đã được aggregate nhưng vẫn giữ raw data, hoặc log chứa thông tin người dùng được archive không hạn, có thể làm tăng khả năng lộ, liên kết và chi phí xử lý yêu cầu dữ liệu.

**Retention alignment** phải tìm cả hai chiều **under-retention** và **over-retention**, không chỉ phát hiện dữ liệu quá hạn.

## 4. Chọn đúng đối tượng gán nhãn

Không có một granularity duy nhất thích hợp cho mọi kho dữ liệu.

| Đối tượng | Ưu điểm | Rủi ro/giới hạn |
|---|---|---|
| **Dataset/table** | Dễ quản trị nhiều bản ghi chung mục đích | Có thể chứa record khác ngày/mục đích/ngoại lệ |
| **Partition** | Dễ áp retention theo kỳ và xóa theo lô | Cần đảm bảo partition key đúng mốc tính hạn |
| **Row/record** | Cho phép hết hạn theo từng đối tượng | Job và index phức tạp; metadata có thể mang PII |
| **Field** | Phù hợp khi một record có field cần giữ khác thời hạn | Khó xóa chọn lọc nếu schema/backup không hỗ trợ |
| **Document/object** | Dùng lifecycle trên object storage | File có thể trộn nhiều người/purpose, xóa cả file khó |
| **Event/message** | Có thể gắn policy theo event type | Retry/DLQ/snapshot có vòng đời riêng |
| **File export** | Giới hạn link, object và bản nhận | Người tải có thể tạo thêm copy ngoài hệ thống |
| **Cache key** | TTL trực tiếp cho dữ liệu tạm | TTL không thay quy tắc dữ liệu gốc hoặc backup |
| **Log stream** | Policy theo mục đích quan sát | Một stream có thể lẫn dữ liệu nhiều độ nhạy |
| **Backup/snapshot** | Policy theo khả năng phục hồi | Không luôn hỗ trợ xóa từng record tức thời |
| **Derived aggregate** | Có thể giữ chỉ số không cần định danh | Cần đánh giá nhóm nhỏ và khả năng suy ngược |

### 4.1. Chọn độ hạt dựa trên sự khác nhau thực tế

Nếu mọi bản ghi trong một partition có cùng mốc và cùng nghĩa vụ, partition-level expiry có thể đơn giản và kiểm chứng tốt. Nếu một customer profile chứa các trường phục vụ giao hàng, marketing và điều tra sự cố với các mục đích khác nhau, một nhãn duy nhất ở cấp entity có thể không đủ.

Không nên tạo bản copy hồ sơ cho mỗi nhãn chỉ để đơn giản hóa logic. Có thể dùng **field projection, purpose-specific dataset hoặc state machine** để giảm số bản.

### 4.2. Mixed-purpose object

Một file CSV chứa 10.000 khách với nhiều mục đích không nên có nhãn “giữ lâu nhất có thể” chỉ vì một số dòng cần lưu. Hãy xem liệu có thể **tách theo purpose/scope, chuyển thành aggregate, giảm field hoặc không xuất file**.

Nếu không tách được, policy phải xử lý rủi ro của toàn asset, hạn quyền và đặt kế hoạch remediation, không mặc định tạo ngoại lệ vĩnh viễn.

## 5. Căn cứ xác định thời hạn: purpose, nghĩa vụ và loại dữ liệu

Khi lập retention policy, cần phân biệt **lý do giữ** và **thời hạn kỹ thuật**.

### 5.1. Các nguồn quyết định cần thu thập

1. **Purpose statement:** chức năng hoặc nghĩa vụ cụ thể nào cần dữ liệu?
2. **Sự kiện nghiệp vụ:** khi nào mục đích bắt đầu/kết thúc?
3. **Quy định hoặc nghĩa vụ áp dụng:** có yêu cầu lưu giữ, giới hạn hay ngoại lệ cụ thể không?
4. **Hợp đồng và quy trình với bên nhận:** ai chịu trách nhiệm giữ/xóa?
5. **An ninh, vận hành, điều tra, khôi phục:** dữ liệu hoặc audit metadata nào thực sự cần?
6. **Nhóm dữ liệu và phân loại:** rủi ro tăng theo độ chi tiết và khả năng nhận diện thế nào?
7. **Khả năng kỹ thuật:** storage có TTL, lifecycle, partition expiry, per-record delete hay không?
8. **Khả năng kiểm chứng:** bằng chứng nào cho thấy đã ngừng sử dụng, hết hạn và xử lý bản sao?

Không có một mốc giữ chung áp dụng cho mọi bản ghi cá nhân, log và backup. **Quyết định pháp lý phải được thẩm định theo hoàn cảnh áp dụng**, không tự suy từ nhãn hay ví dụ trong bài.

### 5.2. Có thể có nhiều purpose song song

Một record giao dịch có thể tham gia:

- Thực hiện đơn.
- Hỗ trợ khiếu nại/hậu mãi trong phạm vi được xác định.
- Đối soát hoặc nghĩa vụ lưu giữ.
- Phân tích vận hành đã được giảm dữ liệu.

Khi purpose A kết thúc nhưng B còn có cơ sở giữ, không nên **xóa toàn bộ record một cách mù quáng**, cũng không vì B mà **tiếp tục cho marketing hoặc analytics đọc nguyên record**. Cần tách **purpose permissions, mức truy cập và retention conditions**.

Một thiết kế có thể dùng **bản dẫn xuất ít dữ liệu hơn** cho purpose còn lại, hoặc chuyển sang archive hạn quyền nếu thật sự cần. Mọi lựa chọn phải có owner và chính sách.

### 5.3. Bắt đầu từ “dữ liệu nào không cần giữ?”

Ngay từ thiết kế, hỏi:

- Có thể **không thu** trường này không?
- Có thể **chỉ giữ trạng thái/aggregate** thay vì raw?
- Có thể tránh tạo bản sao ở export/log/DLQ không?
- Có thể **hỏi lại khi thực sự cần** thay vì giữ hồ sơ vĩnh viễn?
- Khi hết mục đích, cần giữ cả dữ liệu cá nhân hay chỉ một audit record tối thiểu?

Đồng bộ nhãn có ích, nhưng **giảm dữ liệu ở nguồn** vẫn là biện pháp mạnh hơn quản lý nhiều bản sao không cần.

## 6. Retention trigger: đồng bộ mốc tính hạn trước số ngày

Một nhãn với duration nhưng thiếu **điểm bắt đầu** là chưa đủ để thực thi.

| Trigger | Dùng khi nào có thể phù hợp? | Bẫy cần tránh |
|---|---|---|
| `created_at` | Dữ liệu tạm có vòng đời từ khi tạo | Không phù hợp nếu giữ tới sau khi hoàn tất nghiệp vụ |
| `last_access_at` | Một số cache/cơ chế session có TTL trượt | Việc truy vấn log/backup không nên vô tình gia hạn |
| `order_closed_at` | Dữ liệu cần trong vòng đời đơn | “Closed” có nhiều định nghĩa/đơn mở lại |
| `shipment_delivered_at` | Thông tin tác nghiệp giao hàng | Delivery retry hoặc hoàn trả có thể đổi trạng thái |
| `case_resolved_at` | Dữ liệu phục vụ một case hỗ trợ | Ticket reopen hoặc liên kết case cần xem xét |
| `account_closed_at` | Dữ liệu theo vòng đời tài khoản | Một số record có nghĩa vụ riêng sau đóng |
| `contract_ended_at` | Bản chia sẻ theo quan hệ với đối tác | Không tự xóa dữ liệu còn nghĩa vụ theo hợp đồng |
| `event_time` | Event có thời hạn từ thời điểm phát sinh | Clock skew, event đến chậm/out-of-order |
| `ingested_at` | Bản ghi tạm theo lúc nhận | Có thể giữ sai nếu yêu cầu tính từ sự kiện gốc |
| `policy_effective_at` | Quy tắc mới được áp từ mốc quyết định | Không tự xử lý hồi tố nếu chưa có kế hoạch migration |

### 6.1. Ví dụ cần phân biệt

Một event giao hàng phát sinh lúc 09:00, broker nhận lúc 09:01, consumer xử lý lúc 09:30. Nếu TTL “một giờ từ event” thì mốc có thể khác “một giờ từ ingestion”. Khi broker có backlog dài, hai cách tính dẫn tới dữ liệu hết hạn ở những thời điểm khác nhau.

**Contract phải ghi rõ mốc**, nguồn timestamp đáng tin, múi giờ, version và cách xử lý khi mốc chưa có hoặc bị sửa hợp lệ.

### 6.2. Không dùng `updated_at` làm mốc chung

Một job cập nhật nhãn, một lần retry, hoặc thao tác sửa định dạng có thể làm `updated_at` thay đổi dù mục đích lưu không thay. Nếu retention tính bằng `updated_at`, dữ liệu có thể bị “gia hạn vô tận” qua các thao tác kỹ thuật.

Nên phân biệt **business trigger** với **metadata/system update time**.

### 6.3. Khi trigger chưa xảy ra

Ví dụ giữ record cho đến khi case kết thúc, nhưng case vẫn mở hoặc bị treo. Không được suy “chưa có `case_resolved_at` thì giữ vô hạn không cần review”.

Cần quản trị **ageing/overdue states**, cơ chế phát hiện case bị treo, owner kiểm tra và điều kiện ngoại lệ. Nếu không thể xác định mốc, đặt `NEEDS_REVIEW` và giới hạn sử dụng theo policy, không gán một ngày xóa giả.

## 7. Registry chính sách và nguồn có thẩm quyền

Một **retention policy registry** giúp tách **ý nghĩa của nhãn** khỏi logic hardcode trong từng service.

### 7.1. Một retention policy cần mô tả

- `policy_id` và `policy_version`.
- `label_id` và mô tả rõ phạm vi.
- `data_category`, `asset_type`, `purpose_ref`, điều kiện áp dụng.
- `retention_trigger` và định nghĩa sự kiện.
- `retention_rule`: khoảng, điều kiện hoặc workflow xác định hạn.
- `processing_restrictions` khi mục đích kết thúc.
- `expiry_action`: xóa, giảm dữ liệu, chuyển archive, review hoặc workflow khác.
- `hold_policy_ref` và cách đánh giá ngoại lệ hợp lệ.
- `downstream_scope`/recipient và quy tắc propagation.
- `owner`, reviewer, hiệu lực, trạng thái phê duyệt.
- `validation`, audit/evidence, migration strategy.

### 7.2. Policy metadata YAML minh họa

```yaml
policy_id: RET-SHIPMENT-CONTACT
policy_version: 3
status: example_only

scope:
  asset_types:
    - shipment_contact_record
    - shipping_contact_export
  data_categories:
    - personal_contact
    - delivery_address
  purpose_ref: P-DELIVERY
  classification_reference: organization-data-classification

label:
  id: SHIPMENT_CONTACT_LIFECYCLE
  meaning: shipment_contact_for_active_fulfillment
  applied_by: trusted_shipping_lifecycle_service

retention:
  start_event: shipment_workflow_closed
  start_event_source: approved_shipping_workflow
  period_ref: approved_shipping_contact_schedule
  period_unit: policy_defined
  expiry_action: delete_or_restrict_as_approved
  missing_trigger_action: needs_review
  evaluation_timezone: UTC

exceptions:
  hold_registry_ref: approved_hold_registry
  hold_scoped_to: identified_case_or_record
  hold_state_must_be_verified: true
  bulk_hold_without_review: prohibited_by_default

propagation:
  targets:
    - shipping_db
    - carrier_export_register
    - shipping_cache
    - shipping_event_store
  log_policy_ref: shipping_operational_logs
  backup_policy_ref: shipping_backup_lifecycle
  vendor_acknowledgement: required_when_applicable

governance:
  business_owner: logistics
  technical_owner: data-platform
  privacy_security_review: required_by_risk
  change_requires_version: true
  legacy_migration_decision: required
  verification_state: not_yet_verified
```

YAML này là **mẫu học thuật**, không tự thực thi lịch xóa. Tên `approved_*` chỉ là tham chiếu giả định; không có nghĩa đã được thẩm định. Không điền số ngày tùy tiện khi chưa có quyết định retention thực tế.

### 7.3. Nguồn policy phải đáng tin

Một header `X-Retention-Label: DELETE_NEVER` do client gửi không thể tự điều khiển policy. API phải xác định nhãn từ **danh tính actor/workload, dữ liệu nguồn, mục đích và registry được phê duyệt**.

Tương tự, consumer không nên nhận `legal_hold=true` do producer bất kỳ tự khai rồi coi đó là lý do giữ mọi dữ liệu.

### 7.4. Registry không sẵn sàng

Nếu registry lỗi, đừng mặc định chuyển `RESTRICTED` thành `PUBLIC` hoặc `UNKNOWN` thành “không bao giờ xóa”. Phương án an toàn phụ thuộc hành động:

- **Thu/chia sẻ mới:** có thể cần chặn hoặc giới hạn nếu thiếu policy cần thiết.
- **Đã có dữ liệu:** không xóa không thể phục hồi dựa trên policy chưa xác định.
- **Retention job:** có thể hoãn đánh giá cho record không xác định, tạo finding và cảnh báo.
- **Tác vụ thiết yếu:** dùng cache policy đã ký/xác minh còn hiệu lực trong điều kiện được duyệt nếu phù hợp.

Không dùng một quy tắc `fail closed` máy móc làm mất sẵn sàng của toàn hệ thống, nhưng tuyệt đối không biến lỗi lookup thành quyền giữ/chia sẻ vô hạn.

## 8. Ma trận mapping classification – purpose – retention

Một nhãn phân loại có thể **ảnh hưởng mức kiểm soát**, còn retention nên được quyết định bằng ma trận theo mục đích và tài sản.

| Asset/nhóm dữ liệu | Classification tham khảo | Purpose | Retention label cần review | Cách kết thúc |
|---|---|---|---|---|
| Shipping contact đang xử lý | Confidential / Personal | Giao vận đơn | `SHIPMENT_CONTACT_LIFECYCLE` | Trigger workflow kết thúc, xử lý bản còn cần/ngoại lệ |
| Thanh toán/đối soát | Restricted theo ngữ cảnh | Thực hiện/đối soát giao dịch | `TRANSACTION_RECORD_LIFECYCLE` | Theo schedule/nghĩa vụ đã duyệt |
| Marketing preference | Personal data | Quản lý lựa chọn | `PREFERENCE_STATE_LIFECYCLE` | Theo trạng thái và điều kiện xử lý phù hợp |
| Web clickstream raw | Behavioral / linkable | Đo funnel | `RAW_ANALYTICS_EVENT` | Chuyển aggregate và xử lý raw khi hết nhu cầu |
| Metrics tổng hợp | Depends on re-identification risk | Báo cáo vận hành | `AGGREGATE_METRICS_LIFECYCLE` | Xem riêng khả năng suy ngược/mục đích |
| Operational logs | Internal hoặc Confidential | Debug/SRE | `OPS_LOG_LIFECYCLE` | Hạn event/index/archive theo chính sách |
| Security audit | Sensitive internal | Điều tra/audit | `SECURITY_AUDIT_LIFECYCLE` | Giữ theo nhu cầu an ninh/nghĩa vụ, bảo toàn integrity |
| Cache giao hàng | Cùng rủi ro dữ liệu bên trong | Tăng tốc truy cập | `TEMPORARY_CACHE_LIFECYCLE` | TTL/correction invalidation phù hợp |
| Vendor export | Theo nội dung và bên nhận | Giao hàng/tích hợp cụ thể | `PARTNER_EXPORT_LIFECYCLE` | Hết quyền/mục đích và xử lý bản đã nhận |
| Test fixture synthetic | Đánh giá provenance | Kiểm thử | `TEST_FIXTURE_LIFECYCLE` | Cleanup môi trường, không copy raw production |
| Backup/snapshot | Theo dữ liệu thực có trong snapshot | Khôi phục | `RECOVERY_COPY_LIFECYCLE` | Retention backup và restore reconciliation |

Các nhãn/nhóm phân loại trong bảng là **tên mẫu**. Không suy ra một luật “Confidential → 90 ngày” hoặc “Restricted → lưu lâu” từ ví dụ.

### 8.1. Một record có nhiều nhãn thuộc nhiều chiều

Một record có thể đồng thời:

```text
classification       = CONFIDENTIAL
purpose              = P-DELIVERY
retention_label      = SHIPMENT_CONTACT_LIFECYCLE
access_policy        = ASSIGNED_SHIPPING_ONLY
deletion_state       = NOT_DUE
hold_state           = NO_ACTIVE_HOLD
policy_version       = 3
```

Những thuộc tính này bổ trợ nhau. Khi purpose hết hiệu lực, access policy có thể được **thu hẹp trước khi job xóa vật lý hoàn tất**.

### 8.2. Không tự “chọn thời hạn dài nhất” cho mọi mục đích

Nếu một asset phục vụ hai purpose, giữ bản rõ tới ngày dài nhất có thể làm dữ liệu bị dùng sai mục đích sau khi purpose ngắn kết thúc.

Cần phân biệt:

- **Điều kiện giữ**: dữ liệu có còn lý do hợp lệ để tồn tại không?
- **Điều kiện sử dụng**: ai được dùng trường nào cho purpose nào?
- **Hình thức giữ**: bản rõ nóng, archive hạn quyền, aggregate hay dữ liệu đã giảm?
- **Thời hạn/xóa**: khi nào từng thành phần hết purpose?

Nếu có nhiều rule xung đột, phải có **policy resolution rõ và review**, không chỉ dùng `MAX(expiry_date)`.

## 9. Nhãn kế thừa khi tạo bản sao và dữ liệu dẫn xuất

### 9.1. Nguyên tắc kế thừa bảo thủ, có điều kiện

Khi sao chép record chứa dữ liệu cá nhân, **không làm mất classification/retention metadata** ở đường tới nơi nhận. Nhưng việc kế thừa không nhất thiết là copy nguyên một nhãn nếu **dữ liệu được biến đổi thực sự** hoặc nơi đích có purpose khác.

Có thể dùng nguyên tắc:

1. **Raw copy cùng mục đích:** kế thừa liên kết policy/source, hạn nguồn hoặc giới hạn chặt hơn nếu phù hợp.
2. **Subset/field projection:** gắn policy theo các trường còn giữ và purpose của recipient; không tự bỏ metadata cần quản lý.
3. **Aggregate:** đánh giá khả năng nhận diện còn lại và purpose riêng trước khi gán nhãn.
4. **Pseudonymized data:** không tự nâng thành anonymous; mapping/khóa có lifecycle riêng.
5. **Anonymized data nếu được xác minh:** kết quả có thể có policy khác, nhưng phải có đánh giá tái nhận diện và bằng chứng.
6. **Bản export ngoài tổ chức:** cần cả policy đích, permitted use, onward sharing và lifecycle của bản nhận.

### 9.2. Không tự gia hạn khi copy

Nếu nguồn hết hạn theo một mốc đã duyệt, việc export vào ngày cuối không nên tự cho bên nhận giữ thêm một vòng retention đầy đủ **chỉ vì file vừa được tạo**. Quy tắc ở đích phải được xác định theo purpose/cơ sở riêng và thỏa thuận.

Tương tự, một bản cache mới được tái tạo không nên làm mất trạng thái **record đã hết purpose hoặc đang chờ xóa**.

### 9.3. Record gồm nhiều field khác retention

Ví dụ trong một đơn có:

- Địa chỉ liên lạc cho giao nhận.
- Mã giao dịch đối soát.
- Ghi chú tự do của khách.
- Trạng thái giao thành công.
- Thông tin kiểm soát an ninh.

Có thể cần **tách field/dataset hoặc masking và xóa chọn lọc**, không mặc định giữ cả object vì một trường còn nghĩa vụ. Cần cân nhắc tính toàn vẹn dữ liệu, referential constraints và khả năng truy vết cần thiết.

## 10. Đồng bộ nhãn qua API, event bus và CDC

### 10.1. Data flow có policy context

```mermaid
flowchart TD
    P[(Retention Policy Registry)] --> S[Policy Resolution Service]
    A[Business API] --> S
    A --> D[(Source DB)]
    S -->|Label + policy version + trigger| D
    D --> E[Outbox / CDC / Event Projection]
    E --> Q[(Message Broker)]
    Q --> C[Authorized Consumer]
    C --> T[(Target Data Store)]
    S --> G[Lifecycle Orchestrator]
    G --> D
    G --> T
    G --> X[Export/Vendor Registry]
    G --> L[(Retention Audit Metadata)]
    D --> B[(Backup / Snapshot)]
    T --> B
```

DFD là mô hình khái niệm. Trong triển khai thực tế, hệ thống có thể dùng lifecycle rules ở storage thay vì orchestrator tập trung; điểm cốt lõi là **mọi nơi có bản sao được kiểm kê và có phương án enforce/verify**.

### 10.2. Metadata event tối thiểu

Một event thay đổi label có thể truyền:

```json
{
  "event_name": "retention_label_assigned",
  "schema_version": 2,
  "asset_ref": "shipping.shipment_contact",
  "record_ref": "SHIP-TEST-007",
  "purpose_ref": "P-DELIVERY",
  "retention_label": "SHIPMENT_CONTACT_LIFECYCLE",
  "policy_version": 3,
  "source_version": 12,
  "trigger_ref": "SHIPMENT-WORKFLOW-CLOSE",
  "effective_at": "2026-11-30T08:00:00Z"
}
```

Dữ liệu hoàn toàn **giả lập**. Event không chứa tên, số điện thoại hoặc địa chỉ; tuy nhiên `record_ref` có thể liên kết cá nhân và vẫn cần phân loại/quyền/retention tương ứng. Không coi một event do producer tùy ý phát là **quyết định policy hợp lệ** nếu chưa xác thực nguồn và scope.

### 10.3. Source of authority

- **Policy Registry:** quyết định quy tắc nhãn/phạm vi/phiên bản.
- **Business Source:** cung cấp event có thẩm quyền về trạng thái và mốc nghiệp vụ.
- **Lifecycle Service:** tính/điều phối hạn theo policy đã xác thực.
- **Recipient/Storage Adapter:** thực thi trong hệ đích và trả acknowledgement.
- **Audit/Verification:** kiểm tra đúng đối tượng và trạng thái.

Không để Analytics Worker tự đổi retention label của Order DB để đáp ứng nhu cầu BI.

### 10.4. Out-of-order và duplicate events

Các message có thể retry hoặc đến sai thứ tự:

```text
Source version 12: shipment_closed
Source version 13: shipment_reopened
Source version 12: retry của shipment_closed
```

Consumer chỉ dựa vào `ingested_at` có thể làm bản cũ ghi đè trạng thái mới. Cần xác minh **source version, event identity, purpose, authority và state transition**, xử lý idempotent và không rollback policy mù quáng.

### 10.5. Outbox, CDC và backfill

Khi cập nhật record và phát event, có thể dùng **transactional outbox** hoặc cơ chế tương đương để giảm trường hợp database đã đổi nhưng event chưa tới. CDC giúp đẩy thay đổi, nhưng không tự bảo đảm thứ tự toàn hệ thống hoặc xóa ở mọi bản sao.

Khi onboard consumer mới hoặc backfill lịch sử, cần áp policy hiện hành **có kiểm soát**, không mặc định phát lại raw hồ sơ cá nhân ngoài mục đích.

## 11. Policy resolution khi có nhãn xung đột

Một asset có thể nhận các claim:

- `retention_label=A` từ Order Service.
- `retention_label=B` từ BI pipeline.
- `legal_hold=true` từ một hệ thống không được xác thực.
- `expiry_date` khác nhau từ hai job.

Không nên tự chọn **label dài nhất**, **label mới nhất** hoặc **giá trị có vẻ an toàn nhất**. Cần tìm nguyên nhân và nguồn có thẩm quyền.

### 11.1. Các bước so khớp

1. Xác định asset, record, tenant, subject/purpose và nhánh dữ liệu.
2. Xác minh nguồn claim, quyền phát và policy version.
3. Chuẩn hóa ngữ nghĩa, trigger, time zone, đơn vị và trạng thái.
4. Xác định liệu hai rule áp **cùng asset/purpose/time** hay hai bản khác nhau.
5. Kiểm tra hold/exception có cơ sở và phạm vi.
6. Áp quyết định policy từ registry/owner, không từ tên nhãn.
7. Ghi resolution state, reason code, owner và bằng chứng tối thiểu.
8. Đồng bộ thay đổi có version và kiểm tra consumer.

### 11.2. Trạng thái conflict nên mô tả chính xác

| Trạng thái | Ý nghĩa | Hành vi nên đánh giá |
|---|---|---|
| `CONSISTENT` | Nhãn/policy đồng nhất theo scope | Thực thi bình thường |
| `MISSING_LABEL` | Asset chưa có nhãn hợp lệ | Không mở quyền lưu/chia sẻ tùy tiện; gán owner |
| `STALE_VERSION` | Nơi đích còn policy/version cũ | Tạo migration/re-evaluation |
| `CONFLICTING_CLAIMS` | Hai quyết định không tương thích | Tạm dừng hành động không thể phục hồi nếu chưa rõ |
| `PENDING_TRIGGER` | Chưa xảy ra sự kiện bắt đầu hạn | Theo dõi aging và trigger |
| `HOLD_PENDING_REVIEW` | Có yêu cầu hold chưa được xác minh | Workflow có thẩm quyền, không tự giữ vĩnh viễn |
| `READY_FOR_EXPIRY` | Đủ điều kiện chuyển sang workflow hết hạn | Kiểm tra dependency/hold và scope |
| `EXCEPTION_APPROVED` | Ngoại lệ có giới hạn được duyệt | Giới hạn quyền/expiry và review |
| `RECONCILED` | Đã thống nhất policy/version | Phát thay đổi và kiểm chứng đích |

### 11.3. Cần phân biệt xóa sớm và giữ lâu

Khi dữ liệu đã quá hạn ở một policy nhưng nguồn khác tuyên bố còn nghĩa vụ giữ, **không tự xóa vật lý ngay** nếu có nghi vấn hợp lệ chưa xử lý; đồng thời **không tự tiếp tục khai thác dữ liệu** trong thời gian chờ review. Có thể khóa quyền truy cập thông thường và chuyển sang quy trình xác minh khẩn theo mức tác động.

“Không xóa để an toàn” nếu kéo dài vô hạn cũng là lỗi retention. Mọi trạng thái chờ phải có **owner, SLA hoặc thời điểm xem lại, cảnh báo và quyết định cuối**.

## 12. Vòng đời từ gán nhãn đến xóa có kiểm chứng

Một workflow nên tách rõ **đánh giá**, **ngừng dùng**, **thực thi xóa** và **xác nhận**.

### 12.1. State machine mẫu

```mermaid
stateDiagram-v2
    [*] --> UNCLASSIFIED
    UNCLASSIFIED --> ACTIVE: Resolve label + purpose
    ACTIVE --> PENDING_TRIGGER: Waiting business event
    PENDING_TRIGGER --> ELIGIBLE: Trigger + retention rule met
    ACTIVE --> ELIGIBLE: Time-based policy met
    ELIGIBLE --> HOLD_REVIEW: Candidate hold / exception
    HOLD_REVIEW --> ON_HOLD: Approved scoped hold
    HOLD_REVIEW --> DELETE_PENDING: No valid hold
    ELIGIBLE --> DELETE_PENDING: No valid hold
    ON_HOLD --> ELIGIBLE: Hold released and reevaluated
    DELETE_PENDING --> DELETING: Authorized workflow
    DELETING --> PARTIAL: Some downstream pending
    PARTIAL --> DELETING: Retry / reconcile
    DELETING --> VERIFIED: Required targets confirmed
    VERIFIED --> [*]
```

Tên state là minh họa; ở hệ thống thực, `UNCLASSIFIED` không nên là trạng thái được phép tồn tại vô hạn mà không có hành động quản trị.

### 12.2. Những bất biến hữu ích

- **Không xóa** khi chưa xác minh đối tượng, phiên bản policy, trigger, ngoại lệ và quyền thực thi.
- **Không gia hạn** retention chỉ vì bản sao được tạo hoặc pipeline retry.
- **Không cho truy cập/processing ngoài purpose** chỉ vì record đang còn trong hold.
- **Không coi expired là deleted**; việc hết hạn chỉ tạo điều kiện xử lý.
- **Không coi delete event emitted là deletion verified**.
- **Không làm sống lại dữ liệu đã xử lý** khi restore snapshot, replay event hoặc rebuild index.
- **Không dùng một global deletion flag không gắn scope** nếu yêu cầu và nghĩa vụ chỉ tác động một loại dữ liệu/record.
- **Không giữ lại raw payload trong audit** để chứng minh xóa.

### 12.3. Khác biệt giữa soft delete và physical delete

Soft delete có thể ngăn UI hoặc business workflow đọc dữ liệu, nhưng record, index, backup, log và admin tool vẫn có thể chứa bản rõ. Đây là **một trạng thái**, không tự chứng minh đã xóa vật lý.

Physical deletion cũng cần xét storage engine, replica, backup và vendor; không mặc định đã được loại khỏi mọi nơi chỉ vì `DELETE FROM` trả thành công.

### 12.4. De-identification và aggregation

Trong một số purpose, có thể xử lý dữ liệu raw thành aggregate hoặc giảm mức nhận diện thay vì giữ bản rõ. Tuy nhiên pseudonymization **không tự biến dữ liệu thành anonymous**; nếu có khả năng liên kết lại hoặc nhóm nhỏ, dataset vẫn cần retention và bảo vệ.

## 13. Hold và ngoại lệ: giữ có cơ sở, không giữ tùy tiện

### 13.1. Hold phải scope được

Một yêu cầu hold thích hợp nên gồm:

- `hold_id` và loại/căn cứ do người có thẩm quyền xác minh.
- Asset/record, tenant, người liên quan hoặc case scope chính xác.
- Purpose của việc giữ và những hoạt động bị hạn chế.
- Người phê duyệt, thời điểm bắt đầu, review trigger, trạng thái.
- Điều kiện giải phóng và cách re-evaluate retention sau khi hold kết thúc.
- Bằng chứng tối thiểu và phân quyền đọc/giải mã.

Không dùng một cờ `hold_all=true` cho cả lake vì chỉ một record liên quan một vụ việc, trừ khi có quyết định có cơ sở và được quản trị đúng.

### 13.2. Hold khác gia hạn policy chung

**Hold** thường là ngoại lệ có phạm vi được xử lý theo quy trình riêng. Việc thêm hold không có nghĩa sửa retention policy cho **tất cả record cùng loại**.

Khi hold kết thúc, dữ liệu không mặc định có thêm một vòng giữ mới. Phải **đánh giá lại** theo policy áp dụng, các trigger thực tế và nghĩa vụ còn hiệu lực.

### 13.3. Xác thực nguồn hold

Không cho một caller tùy ý gửi `legal_hold=true` trong event rồi vô hiệu hóa xóa. Yêu cầu hold phải xuất phát từ **workflow và authority được phê duyệt**, có chữ ký/cơ chế xác thực thích hợp, version và audit. Những kết luận pháp lý cụ thể cần thẩm định theo quy định áp dụng.

### 13.4. Nguy cơ “hold kéo dài vô thời hạn”

Ngay cả khi hold có cơ sở, phải xác định **owner và cơ chế xem lại**, đối chiếu danh sách record đang bị ảnh hưởng, quyền truy cập và tình trạng tồn tại của mục đích. Không tự khẳng định một mốc hết hạn bắt buộc chung cho mọi hold.

## 14. Thiết kế kỹ thuật: Java/Spring Boot và policy service

Các đoạn mã sau **minh họa kiến trúc**, không phải implementation production hoàn chỉnh. Hệ thống cần bổ sung xác thực, phân quyền, transaction, retry, monitoring và kiểm toán theo stack thực tế.

### 14.1. DTO retention decision

```java
public enum RetentionDecisionState {
    ACTIVE,
    PENDING_TRIGGER,
    ELIGIBLE_FOR_EXPIRY,
    PENDING_REVIEW,
    ON_HOLD,
    DELETE_PENDING
}

public record RetentionDecision(
    String assetRef,
    String recordRef,
    String purposeRef,
    String retentionLabel,
    int policyVersion,
    java.time.Instant effectiveAt,
    java.time.Instant expiryAt,
    RetentionDecisionState state
) {}
```

`expiryAt` có thể chưa xác định khi trigger chưa xảy ra hoặc policy thuộc loại có điều kiện; thiết kế thực phải có **kiểu dữ liệu biểu diễn absence/unknown rõ ràng** thay vì tạo timestamp giả.

### 14.2. Tách policy decision khỏi enforcement

```java
public interface RetentionPolicyService {
    RetentionDecision resolve(
        AuthenticatedWorkload caller,
        String assetRef,
        String recordRef,
        String purposeRef
    );
}

public interface RetentionEnforcementService {
    void requestExpiry(
        AuthenticatedWorkload caller,
        RetentionDecision decision
    );
}
```

`AuthenticatedWorkload` và hai interface là ví dụ. Policy resolver phải kiểm tra **nguồn dữ liệu đáng tin, authority, label, version, trigger, hold và quyền của caller**. Enforcement không được chấp nhận một `decision` tự chế do client bên ngoài gửi.

### 14.3. Pseudocode xử lý xóa theo lô

```java
public void evaluateRetentionCandidate(
        AuthenticatedWorkload lifecycleJob,
        String assetRef,
        String recordRef) {

    authorization.requireLifecycleRole(lifecycleJob, assetRef);

    RetentionDecision decision = policyService.resolve(
        lifecycleJob, assetRef, recordRef, "APPROVED_ASSET_PURPOSE"
    );

    if (decision.state() == RetentionDecisionState.PENDING_REVIEW
            || decision.state() == RetentionDecisionState.ON_HOLD
            || decision.state() == RetentionDecisionState.PENDING_TRIGGER) {
        auditMetadata.writeReviewRequired(
            assetRef, recordRef, decision.policyVersion());
        return;
    }

    if (decision.state() != RetentionDecisionState.ELIGIBLE_FOR_EXPIRY) {
        return;
    }

    // Thực tế cần kiểm tra compare-and-set/version
    // và reevaluate các hold, event, quyền trước khi xóa.
    lifecycleOrchestrator.requestScopedDeletion(
        assetRef, recordRef, decision.policyVersion());
}
```

Đây là mã mô tả nguyên tắc, các dependency/helper không phải API tự có của Spring. Cần giải quyết **TOCTOU** (hold xuất hiện sau lúc resolve), idempotency, transaction boundaries, request retries, tiêu chí được phép xóa và đối tượng dữ liệu được tham chiếu.

### 14.4. Không để exception làm lộ record

Không ghi:

```java
// Tránh: object hoặc raw exception có thể mang PII/secret.
log.error("Retention failed for {}", fullCustomerRecord);
```

Ưu tiên:

```java
log.warn(
    "event=retention_job_failed asset_ref={} job_ref={} error_code={}",
    safeAssetRef,
    safeJobRef,
    controlledErrorCode
);
```

Mã tham chiếu vẫn có thể liên kết đến cá nhân, nên cần quyền/retention riêng. Kiểm tra log từ HTTP filter, gateway, SQL logging, retry/DLQ, APM và collector, không chỉ câu `log.warn` trong service.

## 15. SQL và kho quan hệ: policy version, optimistic locking, batch

### 15.1. Schema gợi ý

```sql
-- Schema minh họa; không phải migration có thể chạy ở mọi DBMS.
CREATE TABLE retention_assignment (
    asset_ref        VARCHAR(128) NOT NULL,
    record_ref       VARCHAR(128) NOT NULL,
    purpose_ref      VARCHAR(128) NOT NULL,
    retention_label  VARCHAR(128) NOT NULL,
    policy_version   INTEGER NOT NULL,
    source_version   BIGINT NOT NULL,
    trigger_at       TIMESTAMP NULL,
    expires_at       TIMESTAMP NULL,
    lifecycle_state  VARCHAR(40) NOT NULL,
    PRIMARY KEY (asset_ref, record_ref, purpose_ref)
);
```

Một bảng như thế cần **ACL, encryption phù hợp, retention và deletion của chính metadata**. `record_ref` có thể là định danh gián tiếp. Không nhét raw email/điện thoại hoặc secret vào key để thuận tiện tra cứu.

### 15.2. Không thực thi chỉ từ `expires_at`

Một query dạng:

```sql
SELECT asset_ref, record_ref, purpose_ref
FROM retention_assignment
WHERE expires_at <= :now_utc
  AND lifecycle_state = 'ACTIVE';
```

chỉ xác định **candidate**, chưa đủ để xóa. Cần xem **version, hold, trigger, object existence, purpose dependencies, trạng thái sửa/xóa mới, quyền của job và policy được duyệt**. Nên sử dụng batch giới hạn, phân trang/partition và tính idempotent.

### 15.3. Optimistic locking cho thay đổi nhãn

```sql
-- Chỉ cập nhật khi version nguồn khớp; kiểm tra số row bị tác động.
UPDATE retention_assignment
SET retention_label = :next_label,
    policy_version = :next_policy_version,
    source_version = :next_source_version,
    lifecycle_state = :next_state
WHERE asset_ref = :asset_ref
  AND record_ref = :record_ref
  AND purpose_ref = :purpose_ref
  AND source_version = :expected_source_version;
```

Nếu zero row được cập nhật, có thể có **đổi version, record bị xóa, sai scope hoặc race condition**. Không coi đó là thành công; đọc lại trạng thái và reconcile trong luồng có quyền.

### 15.4. Partition drop và foreign keys

Partition-level expiry có thể hiệu quả nhưng chỉ an toàn khi **mọi row trong partition cùng đủ điều kiện** và không bị hold/retention ngoại lệ. Không drop cả partition nếu chỉ một phần dữ liệu đã đến hạn.

Foreign keys, materialized views, replica, search index hoặc object attachments có thể khiến xóa không đồng bộ. Cần runbook, khả năng rollback hợp lệ và kiểm chứng những nơi còn dữ liệu.

## 16. Đồng bộ đến log, cache, queue và DLQ

### 16.1. Application logs

Log phục vụ debug có purpose/retention riêng, không tự kế thừa toàn bộ nhãn đơn hàng. Nhưng nếu log chứa **raw địa chỉ hoặc token**, đó là một bản sao dữ liệu cần được kiểm kê và xử lý, không thể viện lý do “log technical” để miễn retention.

Ưu tiên **giảm payload tại nguồn**: event name, error code, duration, request reference có kiểm soát; không ghi raw request/response. Sau đó áp TTL/retention cho collector, index, archive và bản xuất log.

### 16.2. Cache

TTL cache nên giới hạn sự tồn tại của bản tạm, nhưng cache có thể cần invalidation ngay khi record bị sửa hoặc có trạng thái ngừng sử dụng/xóa hợp lệ. Một cache tự refresh có thể làm sống lại dữ liệu không còn được phép sử dụng nếu không xét lifecycle state.

Nếu cache chứa trường khác nhau theo permission, tránh dùng chung key làm lộ dữ liệu giữa tenant/role.

### 16.3. Queue và retry

Một message có thể đi qua broker, retries và worker local disk. Producer phải gửi **field tối thiểu**, vì message có thể tồn tại trong nhiều bản copy trước khi xử lý.

Retention của broker không phải retention của dữ liệu nghiệp vụ; khi record đã hết purpose/xóa, consumer phải có cách **tránh replay stale personal data** từ message cũ theo workflow.

### 16.4. Dead-letter queue

DLQ thường bị bỏ quên vì chỉ xem khi có lỗi. Một payload có trường cá nhân có thể nằm ở đây rất lâu; cần owner, TTL/review, IAM, monitoring, cleanup và chính sách xử lý event không còn đủ quyền.

**Không dùng raw DLQ như kho archive vĩnh viễn** hoặc mở rộng quyền để debug.

### 16.5. Search index và materialized views

Một record được xóa ở database chưa chắc bị xóa khỏi search index, result cache hay materialized view. Cần deletion/correction propagation và kiểm chứng index sau job.

## 17. Data lake, warehouse và dữ liệu dẫn xuất

### 17.1. Raw ingestion khác curated/aggregate

Một pipeline thường có:

```text
Raw zone → Clean/Curated zone → Analytics mart → Dashboard/Export
```

Các tầng có thể giữ **khả năng nhận diện khác nhau**. Raw zone có dữ liệu cá nhân chi tiết; mart có thể chỉ giữ aggregate. Không dùng một retention label duy nhất nếu mục đích/đặc tính dữ liệu thực sự khác.

### 17.2. Quy tắc chuyển nhãn khi biến đổi

- Record raw sang **projection có ít field**: ghi provenance và policy mới theo field/purpose thực tế.
- Raw sang **pseudonymized dataset**: vẫn có khả năng liên kết; cần retention và mapping lifecycle.
- Raw sang **aggregate**: xem khả năng suy ngược qua nhóm nhỏ/filter/drill-down.
- Raw sang **đầu ra ML/feature**: xem model/features có giữ hoặc suy ra thông tin cá nhân không; không mặc định model không liên quan dữ liệu nguồn.
- Raw sang **file export**: tạo asset mới có recipient, purpose, TTL và onward-use rules.

Nếu không xác định được biến đổi có làm mất tính nhận diện hay không, giữ trạng thái `NEEDS_REVIEW` và áp bảo vệ phù hợp, không tự hạ nhãn.

### 17.3. Không đồng bộ vô điều kiện toàn bộ bản gốc

Một dashboard cần số lượng đơn mỗi tuần không nhất thiết cần giữ từng email, địa chỉ và lịch sử hành vi của người dùng. **Minimization ở thiết kế data product** có thể loại bỏ phần lớn công việc điều phối retention label ở nhiều bản sao.

### 17.4. Data lineage hỗ trợ xóa

Cần biết raw record hoặc subject có đóng góp vào những datasets/exports nào, nhưng không nhất thiết lưu **toàn bộ định danh cá nhân trong mọi lineage table**. Dùng tham chiếu kiểm soát, quyền và metadata vừa đủ; không tự tạo super-identifier cho phép join mọi purpose.

## 18. Export và bên thứ ba: đồng bộ chính sách không chỉ ở phía sender

Một file hoặc API response đã đến bên nhận có **bản sao và khả năng sử dụng riêng**. Sender có thể gửi retention metadata, nhưng việc gửi header không tự chứng minh bên nhận đã thực thi.

### 18.1. Những yếu tố cần xác minh trước chia sẻ

- **Purpose và permitted use** của bên nhận.
- Nhóm field/record cần chuyển, mức độ định danh và classification.
- Thời điểm bắt đầu, mốc kết thúc và retention/exception cụ thể ở bên nhận.
- Đơn vị phụ hoặc **onward recipients** được phép.
- Khả năng xử lý correction/deletion/expiry và cung cấp acknowledgement thích hợp.
- Quyền truy cập, export/download, backup, test và môi trường của đối tác.
- Điều kiện hợp đồng/pháp lý theo vai trò và quy định áp dụng.
- Quy trình offboarding khi purpose/hợp đồng kết thúc.

### 18.2. Contract minh họa

```json
{
  "transfer_ref": "TRANSFER-TEST-008",
  "recipient_ref": "APPROVED-CARRIER-A",
  "purpose_ref": "P-DELIVERY",
  "field_contract_version": 2,
  "record_scope": "ASSIGNED_ACTIVE_SHIPMENT",
  "retention_policy_ref": "PARTNER_SHIPMENT_LIFECYCLE",
  "retention_policy_version": 3,
  "lifecycle_reference": "SHIP-TEST-007"
}
```

Chỉ là metadata giả lập, không phải một giao thức tiêu chuẩn hoặc bằng chứng đối tác đã đồng ý. Những thành phần nhạy cảm vẫn cần kênh có bảo vệ và auth. Bên nhận cần map policy theo **hợp đồng và hệ thống thực**, không chấp nhận mọi giá trị retention do client tự đề xuất.

### 18.3. Offboarding khác ngừng API

Thu hồi API key có thể chặn chia sẻ mới nhưng không xóa CSV, cache, DB, archive, backup và các bản tiếp tục chia sẻ đã phát sinh trước đó.

Offboarding phải có **recipient inventory, request xử lý bản cũ, exception hợp lệ, trạng thái thực hiện và bằng chứng phù hợp**. Không khẳng định xóa toàn bộ ngay tức thì nếu không có khả năng kiểm chứng hoặc có giới hạn/ngoại lệ hợp lệ.

### 18.4. Tách quyền xem và quyền export

Người xem dashboard không mặc định có quyền tải raw dataset, và việc tải file nên được đánh giá như một **đường chia sẻ tạo bản sao mới** với recipient, purpose, TTL và audit metadata.

## 19. Backup và restore: trường hợp khó của retention alignment

Backup phục vụ **khôi phục tính sẵn sàng và toàn vẹn**, không phải kho hoạt động cho mọi purpose. Backup có thể có retention riêng được phê duyệt, nhưng phải quản trị khả năng dữ liệu cũ xuất hiện lại sau khi restore.

### 19.1. Câu hỏi bắt buộc

- Snapshot nào chứa data category/label nào?
- Ai có quyền đọc, tạo, restore và giải mã backup?
- Retention tính từ snapshot creation hay sự kiện khác đã được duyệt?
- Có replica ở vùng/đối tác khác không?
- Có hỗ trợ xóa từng record, hay chỉ hết hạn toàn snapshot?
- Khi record bị sửa/xóa ở primary, workflow xử lý bản trong backup thế nào?
- Khi restore, có cách **tái áp dụng trạng thái đã hết hạn/sửa/xóa** trước khi đưa dữ liệu vào dùng không?
- Key lifecycle có khiến dữ liệu còn được phép giữ trở nên không thể phục hồi không?

### 19.2. Không đánh đồng key destruction với xóa record

Hủy khóa mã hóa dùng chung có thể làm nhiều dữ liệu không thể giải mã, kể cả những record còn nghĩa vụ/nhu cầu hợp lệ. Phương án cryptographic erasure nếu được dùng phải đánh giá **phạm vi khóa, các bản khóa, khả năng phục hồi, mức bảo đảm kỹ thuật và tác động tới dữ liệu khác**.

Không viết “đã xóa mọi bản backup” nếu chỉ ngừng một API hoặc xóa reference trong database nguồn.

### 19.3. Restore reconciliation mẫu

```mermaid
flowchart TD
    A[Restore snapshot vào vùng cách ly] --> B[Kiểm tra version và quyền]
    B --> C[Đọc lifecycle journal / deletion ledger có quyền]
    C --> D[Reapply corrections, expiry, deletion/hard restrictions]
    D --> E[Kiểm tra policy/hold hiện hành theo scope]
    E --> F[Đánh giá index/cache/event replay]
    F --> G[Test integrity và privacy]
    G --> H{Đạt?}
    H -->|Không| I[Giữ cách ly + khắc phục]
    H -->|Có| J[Cho phục vụ theo quyền]
```

Một **deletion ledger** không nên giữ dữ liệu cá nhân raw vượt mục đích. Chỉ lưu tham chiếu/metadata cần để ngăn dữ liệu bị phục hồi trái chính sách, với bảo vệ/retention riêng.

## 20. Staging, test và debug copies

### 20.1. “Test” không tự làm dữ liệu hết nhạy cảm

Một production dump đã đổi email vẫn có thể chứa địa chỉ, lịch sử giao dịch, vị trí, văn bản tự do hoặc thuộc tính hiếm dẫn tới nhận diện lại. Staging thường có nhóm người và công cụ rộng hơn production.

**Ưu tiên synthetic data** có quan hệ và trạng thái lifecycle được mô phỏng rõ, không dựa vào data thật để kiểm thử retention.

### 20.2. Test fixture phải bao phủ những tình huống khó

Nên có fixtures cho:

- Dữ liệu mới tạo, chưa có trigger.
- Dữ liệu đã hết hạn ở một purpose nhưng còn purpose khác.
- Nhãn cũ và nhãn mới khác nhau.
- Hold hợp lệ và hold giả mạo.
- Record đã xóa nhưng snapshot cũ còn.
- Event out-of-order và duplicate.
- Dataset có field-level retention khác nhau.
- File export đã hết quyền tải.
- Cache/queue/DLQ chứa record cần hạn sử dụng.
- Vendor acknowledgement đến chậm.

### 20.3. Nếu cần dùng dữ liệu biến đổi từ production

Đây là ngoại lệ cần đánh giá purpose, giảm field, khả năng tái nhận diện, quyền, thời hạn, nơi copy và cách xử lý khi xong. Không dùng bộ test ở môi trường này làm lý do tự gia hạn raw source data.

## 21. Migration khi thay đổi chính sách hoặc nhãn

### 21.1. Vì sao đổi policy khó hơn sửa config?

Giả sử `ORDER_LIFECYCLE_V1` dùng trigger “ngày tạo”, còn V2 dùng trigger “ngày đóng đơn”. Nếu sửa trực tiếp một giá trị trong config, các record cũ có thể được tính lại sai, hoặc **bị xóa bất ngờ**.

Một migration an toàn cần:

1. Định nghĩa ý nghĩa và phạm vi V1/V2.
2. Liệt kê asset/record bị ảnh hưởng bằng metadata, không xuất raw không cần.
3. Xác minh điều kiện áp dụng thay đổi cho dữ liệu lịch sử và thời điểm hiệu lực.
4. Phân tích dữ liệu **có thể xóa sớm/muộn** sau migration.
5. Kiểm tra hold, purpose song song và dependency.
6. Test bằng synthetic/representative fixtures và dry run.
7. Triển khai theo batch/phase, theo dõi conflict và rollback **trước hành động không thể phục hồi**.
8. Đối chiếu source, consumer, export, backup lifecycle và audit.
9. Phê duyệt residual risk, ghi phiên bản và kết quả.

### 21.2. Không “rollback xóa” như rollback code

Sau khi dữ liệu đã bị xóa vật lý, không thể bảo đảm phục hồi chỉ bằng quay lại config V1. Do đó migration cần **dry-run, approval gates và điều kiện dừng**, nhất là trước đợt xóa hàng loạt.

Nếu đã có xóa nhầm, quy trình xử lý sự cố/khôi phục phải xem **nghĩa vụ, bản sao được phép, tính toàn vẹn và nguy cơ phục hồi dữ liệu không còn được phép giữ**.

### 21.3. Policy version và effective date

Một thay đổi có thể áp dụng **từ ngày cụ thể trở đi**, hoặc cần xét cả record cũ theo đánh giá được duyệt. Không suy mặc định mọi policy mới có hiệu lực hồi tố, cũng không mặc định policy cũ được giữ vĩnh viễn cho legacy data.

### 21.4. Tương thích với consumer cũ

Một consumer cũ không hiểu label V2 có thể bỏ qua expiry, hoặc dùng default `NO_EXPIRY`. Nên có **schema compatibility checks**, rollout order và cảnh báo khi consumer không hỗ trợ policy mới; không âm thầm “chấp nhận tốt nhất có thể”.

## 22. Kiểm chứng end-to-end: label đúng chưa đủ

### 22.1. Bốn mức bằng chứng khác nhau

| Mức | Trạng thái được chứng minh | Ví dụ |
|---|---|---|
| **ASSIGNED** | Nhãn đã được gắn | Record có `retention_label` |
| **RESOLVED** | Policy và trigger đã được hiểu đúng | Job tính candidate expiry bằng V3 |
| **ENFORCED** | Một điểm lưu thực thi action | Source DB xóa/hạn quyền theo lệnh |
| **VERIFIED** | Những điểm lưu thuộc phạm vi có bằng chứng | Source, index, vendor, export, backup workflow được đối chiếu |

Không báo “xóa thành công ở mọi nơi” khi mới có event gửi đi, một job chạy, hoặc một row trong nguồn biến mất.

### 22.2. Test matrix

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| **Policy lookup** | Asset/purpose hợp lệ | Lấy đúng label/version/trigger từ registry |
| **Missing label** | Producer không gắn label | Không tự giữ vô hạn; tạo finding/áp rule phù hợp |
| **Wrong actor** | Client gắn `NO_DELETE` | Không vượt authority |
| **Classification vs retention** | Hai record cùng `CONFIDENTIAL`, khác purpose | Retention được quyết định riêng |
| **Multi-purpose** | Purpose A hết, B còn hợp lệ | Không xóa bừa; không tiếp tục dùng cho A |
| **Trigger semantics** | Event time khác ingest time | Hạn theo trigger đã duyệt |
| **Missing trigger** | Case chưa đóng | `PENDING_TRIGGER/REVIEW`, không tạo ngày giả |
| **Backdated event** | Trigger được ghi muộn | Tính và xử lý theo version/quyền, không mù quáng |
| **Out-of-order** | V13 đến rồi retry V12 | Không rollback lifecycle state |
| **Duplicate event** | Cùng event gửi lại | Xử lý idempotent |
| **Policy migration** | V1 → V2 | Dry-run, phân loại record và quyết định legacy |
| **Field-level retention** | Chỉ một trường hết purpose | Giảm/xóa field đúng, giữ phần còn nghĩa vụ |
| **Hold approved** | Hold đúng scope | Chặn action được quy định, hạn quyền |
| **Hold spoofed** | Service không có quyền gửi hold | Từ chối và audit |
| **Hold released** | Hold kết thúc | Re-evaluate, không auto gia hạn vòng mới |
| **Deletion request** | Yêu cầu hợp lệ theo scope | Workflow xác minh và xử lý các target liên quan |
| **Search/cache** | Source record đã xử lý | Index/cache không tiếp tục cung cấp dữ liệu cũ |
| **Queue/DLQ** | Event cũ replay | Không làm sống lại data hết hạn/xóa |
| **Log/trace** | Error payload chứa marker giả | Không tạo raw PII vào observability |
| **Export** | File quá hạn/link cũ | Download bị từ chối theo policy |
| **Partner recipient** | Vendor xử lý yêu cầu lifecycle | Acknowledgement/exception được ghi theo contract |
| **Backup restore** | Snapshot chứa record đã xóa | Restore reconciliation trước khi sử dụng |
| **Staging/test** | Chạy retention job QA | Synthetic data, không cần production key |
| **Bulk job failure** | Một target timeout | Có retry, partial status, không báo verified sai |
| **Unauthorized export** | Viewer truy cập API tải raw | Field/row/purpose authorization giữ nguyên |
| **Audit integrity** | Người dùng định sửa kết quả xóa | Quyền/tính toàn vẹn audit ngăn hoặc phát hiện |
| **Metrics privacy** | Report job lỗi | Metric không chứa email/phone/customer ID làm label |

### 22.3. Bằng chứng cần ghi

Một execution record nên ghi:

- `job_ref`, `asset_ref`, `policy_id`, `policy_version`.
- `trigger_ref`, phạm vi time/partition và số record theo cách đo phù hợp.
- `action`, `target_asset_ref`, `outcome`, `error_code`.
- `attempt`, `started_at`, `completed_at`.
- `hold/review reference` khi có, owner và quyền.
- `verification_state` và các target còn chờ.
- `schema_version`, runbook và môi trường.

Không lưu nguyên danh sách người dùng, địa chỉ hoặc payload vào nhật ký thực thi để làm “bằng chứng” nếu có thể dùng metadata/fixture an toàn.

## 23. Chỉ số vận hành và cảnh báo

| Chỉ số | Câu hỏi được trả lời | Lưu ý |
|---|---|---|
| `label_coverage` | Tỷ lệ asset bắt buộc có nhãn hợp lệ? | Có nhãn không nghĩa enforce đúng |
| `policy_version_skew` | Consumer nào dùng version cũ? | Cần theo schema/asset scope |
| `missing_trigger_age` | Bao nhiêu record thiếu mốc quá lâu? | Không dùng raw PII làm metric label |
| `expiry_backlog` | Bao nhiêu candidate chưa được xử lý? | Phân biệt hold, review, technical failure |
| `deletion_completion_rate` | Các target bắt buộc đã xác nhận? | Không đếm event emitted là hoàn tất |
| `partial_deletion_age` | Bản sao nào còn chờ? | Có owner, retry và escalation |
| `vendor_ack_latency` | Đối tác phản hồi lifecycle nhanh thế nào? | ACK không tự chứng minh xóa nếu thiếu kiểm chứng |
| `stale_copy_findings` | Có bản sao ngoài inventory/retention? | Quan tâm tác động, không chỉ số lượng |
| `hold_scope_size` | Ngoại lệ ảnh hưởng bao nhiêu asset? | Tránh hold toàn bộ ngoài nhu cầu |
| `restore_reappearance_findings` | Sau restore có record đã hết hạn trở lại? | Test thường kỳ ở vùng cách ly |
| `retention_change_risk` | Policy migration có nguy cơ xóa sớm/muộn? | Cần dry-run và approval |
| `log_raw_payload_findings` | Có payload nhạy cảm lẫn trong log? | Không đưa raw dữ liệu vào báo cáo |

### 23.1. Đừng tối ưu chỉ số để che vấn đề

Một tổ chức có 100% `label_coverage` nhưng DLQ và archive không có retention là **chưa đồng bộ thực chất**. Một báo cáo “99% deletion completed” vẫn cần kiểm tra **1% còn lại chứa loại dữ liệu nào, ở đâu, vì sao và tác động tới ai**.

### 23.2. Ưu tiên finding theo tác động

Rủi ro của bản sao chứa nhiều địa chỉ/vị trí cá nhân, mapping token hoặc secret có thể khác rủi ro của vài metadata tổng hợp. Ưu tiên theo **classification, khả năng nhận diện, bên nhận, số bản, thời gian, truy cập và khả năng khắc phục**.

## 24. Case study: vòng đời dữ liệu giao hàng và báo cáo

### 24.1. Hệ thống giả định

Một nền tảng thương mại điện tử có:

- **Order DB:** mã đơn, khách, trạng thái, liên hệ giao hàng.
- **Shipping Worker:** tạo vận đơn, đẩy event sang Carrier A.
- **Carrier A:** giữ dữ liệu cần thực hiện giao hàng.
- **Analytics Warehouse:** tính tỷ lệ giao thành công.
- **Support System:** xử lý case hậu giao.
- **Logs/APM:** giám sát lỗi.
- **Cache, Queue, DLQ:** hỗ trợ vận hành.
- **Object Storage:** chứa CSV export và backup.
- **Staging:** kiểm thử tích hợp.

Các số liệu và thời hạn minh họa dưới đây chỉ là **quy tắc giả định trong bài học**, không thay chính sách hoặc pháp luật thực tế.

### 24.2. Ba mục đích, ba vòng đời

| Purpose | Trường/tập dữ liệu cần | Label mẫu | Trigger và cách xử lý |
|---|---|---|---|
| **Fulfillment** | Tên/địa chỉ/liên hệ cho đơn đang giao | `SHIPMENT_CONTACT_LIFECYCLE` | Theo workflow giao nhận và schedule đã phê duyệt |
| **Operations metrics** | Mã carrier, kỳ, số lượng, trạng thái | `DELIVERY_AGGREGATE_LIFECYCLE` | Dựa trên nhu cầu báo cáo, giảm khả năng nhận diện |
| **Support case** | Dữ liệu case cụ thể và bản ghi cần xác minh | `SUPPORT_CASE_LIFECYCLE` | Theo trạng thái/điều kiện xử lý case |
| **Debug/observability** | Error code, duration, request ref tối thiểu | `OPS_LOG_LIFECYCLE` | Trigger log event và thời hạn theo nhu cầu quan sát |
| **Backup/recovery** | Snapshot dữ liệu cần phục hồi | `RECOVERY_COPY_LIFECYCLE` | Theo plan khôi phục và restore reconciliation |

Không có một rule rằng tất cả các nhãn trên phải cùng thời hạn; nhưng cần biết **dữ liệu nào còn được phép giữ ở đâu và vì sao**.

### 24.3. Sự cố giả định

Một đơn đã hoàn tất giao và dữ liệu liên hệ tác nghiệp được đánh giá là đến hạn xử lý theo policy hiện hành. Hệ thống chính gắn `READY_FOR_EXPIRY`, nhưng:

1. Shipping Cache vẫn giữ bản cũ.
2. Retry queue còn message chứa raw phone/address.
3. Log collector đã index raw request từ phiên bản ứng dụng trước.
4. Carrier A đã export CSV và giữ bản tải xuống.
5. Warehouse hiện chỉ dùng số liệu aggregate nhưng raw zone vẫn giữ hồ sơ.
6. Backup giữ snapshot phục vụ khôi phục.
7. Staging có một production dump tạo trước khi chính sách được cập nhật.

Nếu chỉ xóa record ở Shipping DB rồi đặt `VERIFIED`, báo cáo **không phản ánh đúng các bản sao**.

### 24.4. Thiết kế lại theo nguyên tắc minimization

- **Source:** tính retention theo event có thẩm quyền và policy version, không tự dựa vào `updated_at`.
- **Cache/queue:** TTL riêng cho bản tạm, invalidation/replay guard khi record hết hiệu lực.
- **Logs:** giảm payload tại nguồn để không tạo thêm bản contact ở collector.
- **Warehouse:** dùng projection/aggregate; raw zone có purpose, owner và hạn riêng.
- **Carrier:** hợp đồng/endpoint lifecycle và metadata acknowledgement; giới hạn onward use.
- **Export:** cấp link hạn, giới hạn field/row, quản trị object và bản đã tải.
- **Backup:** policy phục hồi và quy trình áp trạng thái correction/deletion khi restore.
- **Staging:** chuyển sang synthetic data; đánh giá và xử lý bản copy cũ có kiểm soát.
- **Audit:** lưu số target và outcome, không ghi lại danh sách địa chỉ/điện thoại.

### 24.5. Bản đồ các điểm xử lý

```mermaid
flowchart TD
    O[(Order DB)] --> S[Shipping Projection]
    S --> C[Carrier API]
    S --> Q[(Queue / DLQ)]
    O --> W[Analytics Aggregator]
    W --> A[(Warehouse Metrics)]
    O --> P[(Support Case Store)]
    O --> B[(Backup Snapshot)]
    O --> T[Synthetic Test Generation]
    S --> L[(Operational Logs)]
    R[(Retention Policy Registry)] --> J[Lifecycle Orchestrator]
    J --> O
    J --> Q
    J --> C
    J --> A
    J --> P
    J --> B
    J --> L
    J --> X[(Export Register)]
```

Sơ đồ không có nghĩa orchestrator có quyền **xóa mọi thứ** tự động. Mỗi adapter phải kiểm tra đúng scope, quyền, hold, action và contract; một số nơi chỉ hỗ trợ **đề xuất/xác nhận hoặc reconciliation** chứ không xóa trực tiếp.

### 24.6. Trạng thái vận hành minh họa

| Target | Trạng thái ban đầu | Hành động | Bằng chứng cần |
|---|---|---|---|
| Shipping DB | `READY_FOR_EXPIRY` | Policy check và xử lý bản cần xóa | Version, job result và sample verification có quyền |
| Cache | `STALE_COPY` | Invalidate key trong scope | Key absence/expiry check |
| Queue/DLQ | `PENDING_REPLAY` | TTL, purge hoặc replay guard | Broker/consumer verification |
| Raw event warehouse | `OVER_RETENTION_REVIEW` | Đánh giá raw necessity và lifecycle | Dataset policy/version, storage check |
| Carrier export | `REQUEST_SENT` | Xử lý theo contract/ngoại lệ | Ack + bước xác minh phù hợp |
| Operational logs | `RAW_FINDING` | Sửa logger, xử lý bản cũ | Collector/index/archive check |
| Backup | `SNAPSHOT_CONTAINS_OLD_DATA` | Theo schedule và restore reconciliation | Backup policy và restore test |
| Staging | `UNAPPROVED_COPY` | Cách ly/xử lý theo policy | Environment/asset verification |

### 24.7. Kết quả cần đạt

Không chỉ “source record deleted”, mà là một **bức tranh lifecycle theo từng target**:

```json
{
  "lifecycle_job_ref": "JOB-TEST-021",
  "policy_ref": "RET-SHIPMENT-CONTACT",
  "policy_version": 3,
  "asset_ref": "shipping.shipment_contact",
  "record_scope": "AUTHORIZED_TEST_SCOPE",
  "completed_targets": 4,
  "pending_targets": 2,
  "exception_targets": 1,
  "overall_state": "PARTIAL_VERIFICATION"
}
```

Số liệu **giả lập**. Khi còn target pending/exception, không nên công bố đã hoàn thành mọi nơi.

## 25. Bài thực hành: đồng bộ retention label giữa bốn hệ thống

**Tình huống:** Một ứng dụng Spring Boot thu thông tin liên hệ để giao hàng, ghi event trong Kafka, tạo dữ liệu tổng hợp cho BI và gửi bản tối thiểu cho Carrier B. Log collector đôi khi ghi raw request khi lỗi. Dữ liệu test được sao chép định kỳ từ production. Policy Registry mới quy định nhãn cho dữ liệu liên hệ và metrics nhưng một số service còn dùng nhãn cũ; backup có snapshot lịch sử.

### 25.1. Yêu cầu

1. Viết **purpose statement** riêng cho giao hàng, phân tích BI, vận hành log và backup/restore.
2. Lập **inventory** theo bảng/field/event/consumer/log/index/export/backup/test, xác định nơi có định danh trực tiếp/gián tiếp.
3. Phân biệt **classification label** với **retention label**, lý do không gán duration duy nhất chỉ từ `RESTRICTED`.
4. Đề xuất **policy registry schema** có ID, version, data category, scope, trigger, rule, expiry action, hold, owner, verification.
5. Chọn độ hạt nhãn phù hợp: table/partition/row/field/event/object. Giải thích đánh đổi.
6. Định nghĩa trigger chính xác cho dữ liệu giao hàng, raw analytics và log; nêu cách xử lý khi trigger chưa có.
7. Vẽ **DFD**, đánh dấu đường lan nhãn qua API, CDC/event, queue/DLQ, BI, export, vendor, backup và staging.
8. Thiết kế cách **giải quyết khi V1/V2 mâu thuẫn**, không dùng “latest write wins” hoặc kéo dài hạn tự động.
9. Mô tả **legal hold giả định** cho một vận đơn cụ thể: scope, quyền, cách tạm dừng xóa và release.
10. Thiết kế **state machine** từ active tới verified, có partial/pending/exception.
11. Đề xuất pseudocode cho job xác định candidate, kiểm tra hold và yêu cầu xóa scope hẹp; không xóa ngay từ `expires_at`.
12. Đề xuất **phương án xử lý bản cũ** trong log, raw warehouse, export, vendor và staging.
13. Viết ít nhất **mười hai test case**, gồm missing trigger, spoofed label, multi-purpose, CDC out-of-order, legal hold, retry, restore và schema migration.
14. Đề xuất chỉ số vận hành để phát hiện copy chưa đồng bộ mà không tạo metric labels chứa PII.
15. Viết báo cáo mẫu nêu target nào đã xác minh, target nào còn chờ, ai chịu trách nhiệm và residual risks.

### 25.2. Gợi ý lời giải

**Purpose:** Giao nhận cần trường liên hệ đúng đơn được phân công; BI có thể chỉ cần số lượng/thống kê, không cần raw contact; log chỉ cần mã lỗi và request reference; backup phục vụ khôi phục theo policy riêng.

**Ma trận rút gọn:**

| Asset | Nhãn/mốc đề xuất cần thẩm định | Action |
|---|---|---|
| Shipping contact | Nhãn theo workflow giao nhận và trigger đã duyệt | Ngừng dùng/xóa phần không còn cần theo policy |
| Kafka message | Hạn bản tạm và replay guard | Không replay raw data đã hết quyền xử lý |
| BI raw zone | Purpose analytics và dữ liệu có thể nhận diện | Giảm raw/aggregate và áp expiry |
| BI aggregate | Policy riêng nếu đủ điều kiện | Kiểm tra re-identification, quyền và lifecycle |
| App log | Operational log policy | Không raw payload; xử lý index/archive lịch sử |
| Export cho Carrier | Recipient-specific lifecycle | Điều kiện onward use, ack và offboarding |
| Backup | Recovery policy | Retention/restore reconciliation |
| Staging | Synthetic fixture policy | Không cần production copy, xử lý ngoại lệ cũ |

**Không có một “số ngày đúng” để điền** nếu chưa có mục đích và nghĩa vụ được duyệt. Trọng tâm bài tập là **đúng ngữ nghĩa và thực thi được policy ở từng asset**.

### 25.3. Test tình huống trọng yếu

```text
Given:
  Một vận đơn giả lập SHIP-TEST-007.
  Contact data đã được gán policy V3.
  Shipping workflow phát trigger kết thúc ở source version 12.
  Một consumer cũ vẫn hiểu policy V2.
  Carrier giữ export và backup có snapshot từ trước.
  Hold request được gửi từ một service không có quyền.

When:
  V12 được xử lý, V11 retry đến sau;
  lifecycle job đánh giá hạn và trạng thái các target.

Then:
  V11 không làm rollback policy/trigger;
  hold giả mạo bị từ chối;
  consumer V2 được đánh dấu STALE_VERSION/NEEDS_REVIEW;
  không xóa vật lý dựa vào metadata chưa được xác minh;
  không kéo dài retention tự động vì export được tạo mới;
  log và metrics không chứa raw contact;
  job chỉ ghi VERIFIED cho các target thật sự đã kiểm chứng;
  backup restore không đưa dữ liệu đã hết hạn vào xử lý bình thường.
```

### 25.4. Tiêu chí tự đánh giá

Bài làm đạt khi:

- Phân biệt được **label, policy, trigger, state, hold và thực thi xóa**.
- Có **authority, versioning và conflict resolution** để tránh drift/overwrite.
- Mỗi bản copy có **owner, purpose, retention/deletion path và verification**.
- Có quyết định không thu/không lưu/aggregate thay vì chỉ tạo thêm nhãn.
- Có kiểm thử ở cả **source, consumer, error/retry, logs, vendor, backup và staging**.
- Không đưa quy định pháp lý hoặc số ngày retention không có nguồn/đánh giá vào thiết kế.

## 26. Sai lầm thường gặp

| Sai lầm | Vì sao rủi ro? | Hướng xử lý |
|---|---|---|
| “Label RESTRICTED nghĩa là giữ 30 ngày.” | Nhầm classification với retention | Mapping theo purpose/asset và schedule có thẩm quyền |
| “Có label là đã xóa đúng.” | Metadata không tự enforce | Theo dõi trạng thái thực thi/verification |
| “Tất cả copy phải giữ cùng số ngày.” | Purpose và loại asset khác nhau | Đồng bộ quyết định/lifecycle, không ép duration |
| “Copy mới được giữ thêm một vòng đầy đủ.” | Tự gia hạn dữ liệu không cần | Preserve policy context, chỉ khác khi có purpose riêng |
| “Mới nhất luôn thắng.” | Event retry hoặc producer sai quyền | Source/version/purpose authority |
| “Client gửi hold=true nên phải giữ.” | Bypass workflow, giữ vô hạn | Hold registry có thẩm quyền, scope và review |
| “Chưa có trigger thì coi là giữ vĩnh viễn.” | Quên record treo | Pending trigger aging và owner |
| “Giữ dài nhất cho an toàn.” | Over-retention và purpose creep | Tách quyền, purpose, review conflict |
| “Xóa ngay theo expires_at.” | Có thể còn hold, nghĩa vụ hoặc stale policy | Eligibility check và approval/enforcement |
| “Soft delete là xóa vật lý.” | Data còn ở DB/index/backup | Trạng thái và verification rõ |
| “Đã phát delete event là mọi consumer đã xóa.” | Retry, DLQ, vendor/backup còn | Ack + kiểm chứng theo target |
| “Backup mã hóa có thể giữ vô hạn.” | Tăng bản sao và khả năng restore dữ liệu cũ | Recovery policy và retention |
| “Xóa bằng cách hủy khóa dùng chung.” | Có thể mất dữ liệu hợp lệ khác | Key scope và đánh giá cryptographic erasure |
| “Pseudonymized là anonymous.” | Có thể re-identify qua mapping và event | Phân loại và retention theo thực tế |
| “Aggregate luôn public.” | Nhóm nhỏ và join có thể suy ngược | Privacy review trước hạ nhãn |
| “Một raw lake giúp mọi mục đích.” | Thu/giữ/chia sẻ quá rộng | Projection, purpose-specific datasets |
| “Vendor đã nhận header nên sẽ tự xóa.” | Không có bằng chứng downstream | Contract, owner và lifecycle acknowledgement |
| “Ngừng API key nghĩa là vendor đã xử lý copy.” | File/cache/backup vẫn tồn tại | Offboarding, kiểm tra bản cũ |
| “Log chứa dữ liệu contact không sao vì DEBUG.” | Tạo copy nhạy cảm trong collector | Structured logging, field allowlist |
| “Thay policy không ảnh hưởng dữ liệu cũ.” | Trigger/version có thể đổi và xóa sai | Migration dry-run và legacy decision |
| “Test staging bằng production dump đã che email.” | Vẫn có dữ liệu liên kết khác | Synthetic data và ngoại lệ có đánh giá |
| “Restore backup không ảnh hưởng deletion.” | Hồi sinh dữ liệu đã hết hạn | Restore reconciliation |
| “Retention càng ngắn luôn càng tốt.” | Có thể xóa trước nghĩa vụ/nhu cầu hợp lệ | Thẩm định purpose và obligations |
| “100% label coverage là compliance hoàn tất.” | Không chứng minh enforce/verify ở bản sao | Theo dõi lifecycle outcomes |
| “Không thể xóa backup từng record nên được bỏ qua.” | Thiếu plan phục hồi/an toàn | Ngoại lệ/retention/restore controls có quản trị |
| “Có rule chung nên không cần owner.” | Không ai quyết định case xung đột | Business/technical/security governance rõ |

## 27. Checklist đồng bộ retention label

- [ ] Đã ghi rõ purpose, data categories, classification và lý do lưu giữ cho từng asset.
- [ ] Đã phân biệt retention label, sensitivity label, access policy, hold và deletion state.
- [ ] Có policy registry với policy ID/version, owner, hiệu lực, trigger và expiry action.
- [ ] Không gán thời hạn chỉ dựa vào classification hoặc tên nguồn.
- [ ] Đã chọn độ hạt label phù hợp cho table/partition/row/field/event/object.
- [ ] Có định nghĩa mốc trigger, timezone, thời điểm hiệu lực và trạng thái khi thiếu trigger.
- [ ] Đã phân tích bản ghi multi-purpose để không xóa sai hoặc tiếp tục xử lý ngoài purpose.
- [ ] Có quy tắc kế thừa/biến đổi nhãn khi projection, aggregate, pseudonymization và export.
- [ ] Không gia hạn retention chỉ vì ETL, retry, refresh cache hoặc tạo bản copy mới.
- [ ] Policy/hold/expiry claims được xác thực nguồn và quyền, không tin client tự khai.
- [ ] Có versioning, source order, idempotency và conflict resolution giữa V1/V2/consumer.
- [ ] Có cơ chế an toàn khi policy registry lỗi hoặc trạng thái thiếu/không xác định.
- [ ] Hold có scope rõ, người có thẩm quyền, review và release/re-evaluation workflow.
- [ ] Có state machine phân biệt eligible, hold, deletion requested, partial và verified.
- [ ] Đã kiểm tra concurrency/TOCTOU trước hành động xóa không thể phục hồi.
- [ ] SQL/batch/partition expiry không xóa vượt phạm vi, có giới hạn khối lượng và kiểm tra kết quả.
- [ ] API/event/CDC truyền metadata tối thiểu, không raw PII/secret ngoài mục đích.
- [ ] Log, trace, collector, SDK, queue/DLQ, cache và search index có lifecycle/owner riêng.
- [ ] Raw zone/warehouse, aggregate và pseudonymized dataset được đánh giá riêng.
- [ ] Export/vendor có purpose, recipient, permitted use, retention, onward sharing và offboarding.
- [ ] Backup có quyền, schedule, key management và restore reconciliation.
- [ ] Staging/test ưu tiên synthetic data, không copy production mặc định.
- [ ] Dữ liệu lịch sử và policy migration có dry-run, approval, quyết định legacy và test.
- [ ] Có quy trình xử lý correction/deletion theo yêu cầu hợp lệ, kết hợp điều kiện/ngoại lệ áp dụng.
- [ ] Có acknowledgement và verification cho các target bắt buộc; không coi job emitted là done.
- [ ] Evidence/audit là metadata cần thiết, không tạo bản sao raw customer data để chứng minh.
- [ ] Monitoring có label coverage, policy skew, pending triggers, backlog, partial, vendor ack, restore findings.
- [ ] Test cả happy path, wrong authority, missing metadata, hold spoof, out-of-order, retry và restore.
- [ ] Có risk owner/control owner/reviewer, trạng thái finding và trigger đánh giá lại khi có thay đổi.
- [ ] Không tự khẳng định đã QA học thuật, đáp ứng mọi luật hoặc xóa hết mọi backup nếu chưa được xác minh.

**Ghi nhớ:** **Đồng bộ retention label là đồng bộ quyết định lưu giữ và trạng thái vòng đời tới những nơi dữ liệu thực sự tồn tại, không phải chỉ sao chép một chuỗi nhãn giữa các hệ thống.** Nhãn phải liên kết **purpose, data category/classification, policy version, mốc trigger, quyền, ngoại lệ và hành động kết thúc**. Thiết kế tốt **không tạo bản sao không cần**, không giữ quá lâu hoặc xóa quá sớm, đồng thời có **kiểm chứng theo từng nơi lưu** từ database, cache, event, log, export và vendor đến backup/restore và staging/test.
