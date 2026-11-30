# Kiểm tra độ đầy đủ bằng số lượng, dữ liệu mẫu và bất biến nghiệp vụ

## 1. Bối cảnh: khôi phục thành công chưa có nghĩa dữ liệu đã đầy đủ

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java làm việc với MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Sao lưu và khôi phục các hệ lưu trữ này có thể liên quan đến snapshot, bản ghi thay đổi, file dữ liệu, log giao dịch, replica và những cơ chế riêng của từng công nghệ.

Một tác vụ restore có thể kết thúc với mã trả về thành công nhưng dữ liệu vẫn không đủ để ứng dụng hoạt động đúng. Ví dụ:

- Một tập backup thiếu dữ liệu từ một shard hoặc một bảng, nhưng nhiều collection khác vẫn đọc được.
- Có đủ số document nhưng một số document có trạng thái hoặc tổng tiền sai.
- Dữ liệu đơn hàng đã được phục hồi, còn các bản ghi giữ tồn kho thuộc cùng giao dịch lại thiếu.
- Redis được dựng lại từ cache cũ, làm lệch kết quả truy vấn dù hệ thống nguồn vẫn đúng.
- Cassandra khôi phục nhiều SSTable nhưng một phần dữ liệu trong phạm vi cam kết nằm trong các thay đổi/log chưa được phục hồi.
- Neo4j có đủ node nhưng mất một nhóm relationship quan trọng, khiến đường đi trên graph không còn đúng.

Chủ đề **Sao lưu và khôi phục** này tập trung vào xác minh **độ đầy đủ của dữ liệu sau restore** qua ba lớp bằng chứng: **số lượng và số liệu tổng hợp**, **mẫu dữ liệu đại diện**, và **bất biến nghiệp vụ**. Các lớp này cần bổ sung bằng kiểm tra mức khôi phục, tính toàn vẹn vật lý, schema và khả năng ứng dụng đọc/ghi. Không lớp nào tự chứng minh mọi dữ liệu đều đúng.

Sau bài học, người học có thể:

1. Xác định chính xác trạng thái dữ liệu được kỳ vọng ở **điểm khôi phục**.
2. Thiết kế manifest/biên bản đối soát và kiểm tra số lượng theo phạm vi để phát hiện thiếu dữ liệu.
3. Lấy mẫu có thể tái hiện, so sánh field và quan hệ quan trọng mà không lộ thông tin cá nhân.
4. Kiểm thử bất biến về tồn kho, đơn hàng, idempotency, referential integrity và event projection.
5. Xây dựng quy trình tự động hóa, phân loại sai lệch và đưa ra quyết định chấp nhận hay từ chối bản khôi phục.

## 2. Định nghĩa đúng về phạm vi và thời điểm khôi phục

Trước khi đếm bản ghi, cần trả lời: **chúng ta kỳ vọng phục hồi dữ liệu đến thời điểm nào, thuộc đối tượng nào và với bảo đảm gì?**

### 2.1. Recovery point, RPO và RTO

- **Recovery point:** mốc logic hoặc mốc thời gian mà trạng thái dữ liệu sau restore phải tương ứng. Với hệ phân tán, có thể là bộ checkpoint/offset/transaction marker cho từng thành phần, thay vì một timestamp chung có thể áp dụng máy móc.
- **RPO (Recovery Point Objective):** mức mất dữ liệu cho phép được diễn đạt theo thời gian hoặc một giới hạn nghiệp vụ tương ứng. RPO 5 phút là mục tiêu, không bảo đảm rằng mọi lần khôi phục đã đạt nó.
- **RTO (Recovery Time Objective):** khoảng thời gian tối đa được phép để khôi phục dịch vụ theo mục tiêu. RTO phải tính cả restore, kiểm tra và chuyển luồng phục vụ, không chỉ thời gian chạy lệnh giải nén hoặc import.

Ví dụ sự cố được phát hiện lúc **12:00 UTC**, bản backup và log phục hồi hợp lệ cho phép khôi phục tới **11:57 UTC**. Dữ liệu phát sinh từ **11:57 đến 12:00** có thể nằm trong cửa sổ mất dữ liệu dự kiến; không nên đối chiếu bản restore với số lượng của nguồn ở 12:00 rồi mặc định kết luận thiếu dữ liệu ngoài kỳ vọng. Tuy vậy, nếu hợp đồng nghiệp vụ yêu cầu không mất những giao dịch đã được xác nhận, phải kiểm tra cam kết đó và không dùng RPO để bỏ qua sai phạm.

### 2.2. So sánh cùng một tập dữ liệu

Một phép so sánh hợp lệ cần cùng các điều kiện:

| Trục so sánh | Giá trị phải được ghi rõ | Nếu bỏ qua |
| --- | --- | --- |
| Recovery point | Timestamp, snapshot ID, transaction/log position hoặc watermark | So sánh dữ liệu của hai thời điểm khác nhau |
| Phạm vi | Database, collection, table, key prefix, label/relationship, tenant | Bỏ sót shard/tenant hoặc đếm cả dữ liệu ngoài phạm vi |
| Quy tắc lọc | Dữ liệu active, soft-deleted, TTL, archive, event state | Chênh lệch do filter khác nhau |
| Mức nhất quán | Cơ chế snapshot/read consistency của nguồn và đích | Manifest có thể chứa nhiều thời điểm không đồng nhất |
| Schema | Version schema, kiểu dữ liệu, migration đã áp dụng | Gán lỗi dữ liệu cho thay đổi biểu diễn |
| Thành phần liên quan | Outbox, event offsets, projection/caches cần dựng lại | Dữ liệu chính đúng nhưng hệ đọc phụ thuộc sai |

**Bẫy thường gặp:** chạy COUNT(*) trên nguồn đang nhận ghi, rồi hàng giờ sau đếm trên bản restore và so sánh hai con số. Kết quả phản ánh khác biệt thời gian lẫn trạng thái nên không phải bằng chứng restore có thiếu hay không.

Để đối soát, nên tạo **bộ số liệu kỳ vọng tại một snapshot/checkpoint nhất quán**, hoặc định nghĩa cách tái dựng số liệu kỳ vọng từ backup cùng các bản ghi thay đổi tới recovery point. Nếu không thể có snapshot toàn cục trên nhiều datastore, xác định rõ **mốc riêng, độ trễ và sự phụ thuộc** của từng kho.

## 3. Quy trình kiểm chứng nhiều lớp

~~~text
        Backup set + checkpoint/log manifests
                         |
                         v
          Restore vào môi trường cách ly
                         |
                +--------+---------+
                |                  |
                v                  v
       Kiểm tra file/schema   Xác định recovery point
                |                  |
                +--------+---------+
                         |
                         v
                Đối chiếu số lượng
                 theo tenant / loại / thời gian
                         |
                         v
                So khớp mẫu dữ liệu
                 giá trị + phiên bản + checksum
                         |
                         v
                Kiểm tra bất biến nghiệp vụ
                 trạng thái / số tiền / quan hệ
                         |
                         v
              Smoke test Java / query / read-write
                         |
                         v
                 Báo cáo PASS / FAIL
                    và quyết định cutover
~~~

Các bước kiểm tra sau phải nhận cùng **restore ID**, thông tin phiên bản, snapshot/checkpoint và tập dữ liệu chuẩn. Nếu một lớp thất bại, giữ bằng chứng và phân tích nguyên nhân; không tự động sửa dữ liệu để làm số liệu khớp rồi đánh dấu PASS.

### Bốn trạng thái báo cáo

- **PASS:** kiểm chứng hoàn thành và kết quả nằm trong tiêu chí đã công bố.
- **FAIL:** có sai khác vượt ngưỡng hoặc vi phạm bất biến bắt buộc.
- **INCONCLUSIVE:** không đủ bằng chứng để kết luận; chẳng hạn nguồn tham chiếu không nhất quán.
- **NOT_RUN:** phép thử chưa được thực hiện, phải hiển thị rõ trong báo cáo.

Đừng đồng nhất không có exception với PASS, hoặc coi số bản ghi trùng nhau là xác nhận dữ liệu đầy đủ.

## 4. Lớp thứ nhất: số lượng và số liệu tổng hợp

### 4.1. Đếm tổng là điểm khởi đầu

Nếu manifest ở recovery point có **1.200.000 đơn hàng** và bản restore có **1.199.982**, chênh lệch tuyệt đối là:

\[
\Delta_{\text{count}} = 1\,199\,982 - 1\,200\,000 = -18
\]

Chênh lệch 18 bản ghi cần được giải thích, nhưng ngay cả khi chênh lệch bằng 0, **18 đơn cũ bị mất và 18 đơn khác bị ghi trùng hoặc xuất hiện sai** vẫn có thể làm tổng đếm không đổi. Vì vậy count là phép kiểm **phát hiện một số lỗi**, không phải bằng chứng tương đương dữ liệu.

### 4.2. Đếm theo phân vùng logic

Thay vì chỉ một con số tổng, nên nhóm theo các chiều liên quan đến kiến trúc và nghiệp vụ:

- **Tenant/namespace**, khi cần kiểm tra tất cả nhóm khách hàng hoặc mọi shard.
- **Trạng thái** đơn hàng, thanh toán, công việc hoặc bản ghi.
- **Khoảng thời gian** tạo hoặc cập nhật theo bucket ngày/giờ đã thống nhất.
- **Partition/shard/bucket** hoặc tập node sở hữu dữ liệu, tùy mô hình lưu trữ.
- **Dữ liệu active, soft-deleted, archive**, phân biệt bản ghi còn hiệu lực và đã hủy.

Ví dụ manifest tham chiếu:

| Phạm vi | Count tại recovery point | Count đã khôi phục | Kết quả |
| --- | ---: | ---: | --- |
| Tenant A / PAID | 420.000 | 420.000 | Khớp |
| Tenant A / NEW | 180.000 | 179.982 | Thiếu 18 |
| Tenant B / PAID | 300.000 | 300.000 | Khớp |
| Tenant B / NEW | 300.000 | 300.000 | Khớp |
| **Tổng** | **1.200.000** | **1.199.982** | **Cần điều tra** |

Với cùng dữ liệu, số lượng có thể đi cùng **sum/min/max**, số ID distinct, số bản ghi theo version và timestamp, tổng giá trị theo currency. Cách này tăng khả năng phát hiện bản ghi sai hoặc bị hoán đổi mà tổng đếm không đổi.

### 4.3. Cách đếm phụ thuộc datastore

| Datastore | Cách kiểm tra khả thi | Hạn chế quan trọng |
| --- | --- | --- |
| MongoDB | countDocuments theo filter, aggregation group, thống kê theo shard | countDocuments/aggregation trên dữ liệu lớn có chi phí; estimatedDocumentCount là ước lượng, không dùng làm bằng chứng chính xác |
| Redis | DBSIZE cho database phù hợp; SCAN với pattern/prefix được kiểm soát | SCAN không phải snapshot nhất quán khi key thay đổi; có thể trả trùng; Cluster phải xét mọi primary; TTL/eviction làm thay đổi tập key |
| Cassandra | Đối soát partition/key đã biết, thống kê và dữ liệu export ở cùng checkpoint | SELECT COUNT(*) trên bảng lớn thường rất đắt và không phải lựa chọn tốt để xác minh toàn bộ production |
| Neo4j | count node/relationship theo label/type, kiểm tra thuộc tính và graph pattern | Count từ thống kê có thể khác truy vấn chính xác; traversal/count trên graph lớn tốn tài nguyên; cần đối chiếu cả quan hệ |

**Không dùng cùng một hàm count trên mọi công nghệ.** Ở Cassandra, mô hình partition cho phép kiểm tra theo tập khóa có kiểm soát hoặc dữ liệu export/manifest; cố quét toàn bộ các partition có thể ảnh hưởng nghiêm trọng tới cluster. Ở Redis, TTL và key đang được tạo/xóa làm phép SCAN có tính thời điểm khác với bản snapshot đã đóng băng.

### 4.4. Đếm chính xác còn cần bảo vệ tính nhất quán của việc đo

Nếu đang ghi dữ liệu, count của từng tenant được lấy ở những thời điểm khác nhau sẽ không nhất thiết tương ứng một trạng thái hợp lệ của toàn hệ thống. Cách khắc phục là giữ dữ liệu/manifest tại recovery point rõ ràng, dùng cơ chế snapshot hoặc phục hồi vào môi trường cách ly trước khi tính count, và ghi nhận timestamp/checkpoint cho mỗi nhóm số liệu.

Đừng dùng sự khớp nhau giữa **ước lượng** của nguồn và **số đếm chính xác** của đích để tuyên bố PASS. Cần cùng định nghĩa và cùng độ chính xác.

## 5. Lớp thứ hai: so khớp dữ liệu mẫu đại diện

### 5.1. Chọn mẫu có thể tái hiện

Lấy 100 bản ghi đầu tiên hoặc 100 bản ghi mới nhất là cách kiểm tra yếu: tất cả có thể thuộc một tenant/shard và bỏ qua những loại dữ liệu dễ lỗi. Cần kết hợp:

1. **Mẫu xác định trước:** các ID dùng trong kiểm thử định kỳ và có expected fields được lưu trước khi xảy ra sự cố.
2. **Mẫu phân tầng (stratified):** theo tenant, status, shard/partition, thời gian, kích thước dữ liệu và loại bản ghi.
3. **Mẫu ở biên:** document lớn, dữ liệu Unicode, giá trị null/missing, decimal/timestamp, TTL gần hết hạn, bản ghi bị cập nhật/xóa trong cửa sổ backup.
4. **Mẫu ngẫu nhiên có seed:** chọn bằng quy trình định trước để cùng recovery point có thể chọn lại, hỗ trợ tái hiện.
5. **Mẫu nghiệp vụ trọng yếu:** đơn đã xác nhận, giao dịch tiền, thay đổi tồn kho, sự kiện outbox chưa xử lý hoặc job cần khôi phục.

Khi so sánh, không chỉ hỏi bản ghi có tồn tại hay không. Kiểm tra **các trường trọng yếu, kiểu dữ liệu, version, timestamp, quan hệ và checksum nội dung theo quy ước canonicalization**.

### 5.2. So sánh theo ID và nội dung đã chuẩn hóa

Ví dụ với một đơn hàng:

| Trường kiểm tra | Kỳ vọng trong snapshot | Bản restore | Điều kiện |
| --- | --- | --- | --- |
| orderId | O-017 | O-017 | Có đúng bản ghi |
| tenantId | T-A | T-A | Không lệch tenant |
| status | PAID | PAID | Đúng trạng thái |
| version | 7 | 7 | Không mất cập nhật |
| totalMinor | 159900 | 159900 | Không sai số tiền ở đơn vị nhỏ nhất |
| currency | VND | VND | Đúng đơn vị |
| itemCount | 3 | 3 | Đủ chi tiết đơn |
| committedAt | Mốc UTC tại backup | Cùng mốc | Không lệch thời gian |

Những field như **totalMinor** nên được so với cùng kiểu và cùng quy ước làm tròn; không dùng double để kiểm tra tiền nếu nghiệp vụ sử dụng số thập phân chính xác hoặc đơn vị tiền nhỏ nhất. Với BSON Decimal128, CQL decimal và kiểu number trong Redis/Neo4j, cần định nghĩa cách chuẩn hóa để không hiểu nhầm khác biểu diễn thành khác giá trị.

Nếu tính fingerprint/checksum logic của bản ghi, trước tiên phải chuẩn hóa:

~~~text
canonicalRecord =
    selectedFieldsInStableOrder
  + explicitTypeInformation
  + normalizedTimestampsToUTC
  + normalizedDecimalRepresentation
  + explicitNullVsMissingPolicy
  + stableListAndMapOrderingRules

fingerprint = SHA-256(canonicalRecord)
~~~

Không tính hash trực tiếp từ JSON/BSON byte stream rồi mong kết quả luôn bằng nhau, vì thứ tự field, biểu diễn số, timezone, encoding và phiên bản serializer có thể khác mà ý nghĩa nghiệp vụ vẫn tương đương. Với map và list, chỉ sắp xếp lại khi tính chất nghiệp vụ cho phép; **không đổi thứ tự danh sách có ý nghĩa thứ tự**.

### 5.3. Bảo vệ dữ liệu mẫu

Manifest/checksum có thể trở thành nguồn rò rỉ nếu lưu email, số tài khoản, token hoặc toàn bộ document. Ưu tiên dữ liệu thử nghiệm hoặc **ID nội bộ và thuộc tính phi nhạy cảm**, giữ manifest ở nơi được phân quyền và mã hóa. Nếu cần so sánh dữ liệu nhạy cảm, thực hiện đối soát bên trong môi trường được phép, chỉ xuất **số lượng sai khác và mã loại sai khác**.

Hash thường của email hoặc số điện thoại không phải ẩn danh chắc chắn; nếu dùng fingerprint cho dữ liệu có miền giá trị hẹp, cân nhắc keyed HMAC theo chính sách bảo mật và quản lý khóa. Không ghi bí mật dùng để tính HMAC vào log hay báo cáo.

### 5.4. Mẫu không thể thay kiểm tra toàn bộ

Không phát hiện sai trong 500 mẫu không chứng minh có 0 lỗi trong hàng triệu bản ghi. Với các hệ thống có yêu cầu rất cao, bổ sung **đối soát toàn bộ theo chunk/partition** và digest ổn định của các trường nghiệp vụ, hoặc tiến hành kiểm tra chuyên biệt trên dữ liệu có thể đối chiếu hoàn toàn. Sampling đặc biệt phù hợp để phát hiện sớm và định vị lỗi, cần nêu rõ **giới hạn xác suất phát hiện**.

## 6. Lớp thứ ba: bất biến nghiệp vụ và tính nhất quán quan hệ

**Bất biến nghiệp vụ** là điều phải đúng trong mọi trạng thái đã cam kết. Một bản restore có thể chứa số hàng và mẫu giống bản nguồn nhưng vẫn vi phạm một quy tắc khi dữ liệu thuộc nhiều collection, partition hoặc database.

### 6.1. Bất biến về số tiền và trạng thái

Một số quy tắc minh họa:

- Tổng tiền đơn phải bằng tổng các dòng hàng, thuế, phí và giảm giá theo **quy tắc làm tròn và currency** đã định.
- Đơn ở trạng thái PAID phải có chứng cứ thanh toán được xác nhận, nếu đây là hợp đồng của hệ thống.
- Trạng thái đơn phải thuộc tập hợp được chấp nhận; version không được âm và các chuyển tiếp quan trọng phải có dấu vết.
- Một requestId đã cam kết không thể tạo hai lần hiệu ứng thanh toán hoặc giữ tồn kho.

Không dùng quy tắc “mọi đơn PAID phải có shipment” nếu nghiệp vụ cho phép thanh toán trước rồi giao hàng sau. Bất biến phải lấy từ **quy tắc thực sự** của ứng dụng.

### 6.2. Bất biến về tồn kho

Với hệ không hỗ trợ bán trước, có thể kiểm tra:

\[
\text{available} \geq 0
\]

Và đối với một SKU trong kỳ đối soát xác định:

\[
\text{initialStock} + \text{received}
 - \text{shipped} - \text{damaged}
 = \text{available} + \text{reserved}
\]

Các thành phần phải cùng đơn vị và cùng khoảng thời gian, kể cả hủy giữ hàng, hoàn hàng và điều chỉnh kiểm kê theo nghiệp vụ. Một con số tồn kho không âm vẫn có thể sai nếu thiếu các reservation tương ứng.

### 6.3. Bất biến về quan hệ và thứ tự sự kiện

Ở Neo4j, nếu nghiệp vụ yêu cầu mỗi Order có đúng một quan hệ **PLACED_BY** đến Customer, test phải kiểm tra số quan hệ trên từng Order; chỉ đếm tổng node/relationship không đủ. Ở Cassandra, nếu lưu projection lịch sử sự kiện theo partition, kiểm tra không thiếu eventId, không lặp hiệu ứng và thứ tự logic theo khóa/version.

Với MongoDB outbox chuyển sự kiện sang Cassandra hoặc Neo4j, **projection có thể trễ hợp lệ**. Kiểm tra ở cùng **offset/watermark đã xử lý**, hoặc đợi consumer bắt kịp rồi mới đối chiếu; không so một event nguồn mới commit với projection chưa tiêu thụ rồi kết luận restore hỏng.

### 6.4. Bất biến theo lớp quan trọng

| Mức | Ví dụ | Lỗi phát hiện |
| --- | --- | --- |
| Một document/key | Version hợp lệ, totalMinor đúng, TTL theo chính sách | Trường sai hoặc kết quả serializer không tương thích |
| Một collection/table | Unique business key, không thiếu trạng thái, count theo tenant | Bản ghi trùng/thiếu |
| Nhiều collection | Order cùng payment/reservation, outbox đã cam kết | Khôi phục không đồng bộ trong cùng database |
| Nhiều datastore | MongoDB nguồn và Cassandra/Neo4j projection tới watermark | Mất event, replay trùng, projection chưa hội tụ |
| Toàn nghiệp vụ | Tổng sổ cái, tồn kho, idempotency, trạng thái đơn hợp lệ | Sai lệch vẫn tồn tại dù count/mẫu khớp |

## 7. Thiết kế backup manifest làm đường chuẩn

Một **backup manifest** hữu ích ghi rõ dữ liệu kỳ vọng và cách tái hiện kiểm chứng. Ví dụ cấu trúc YAML mang tính minh họa:

~~~yaml
restore_validation_manifest:
  manifest_version: 1
  backup_set_id: "backup-2026-11-29-1157"
  restore_point_utc: "2026-11-29T11:57:00Z"
  source:
    datastore: "mongodb"
    logical_database: "orders"
    topology: "replica-set"
    consistency_method: "coordinated-snapshot-and-log-replay"
  scope:
    collections: ["orders", "reservations", "outbox"]
    tenants: ["A", "B"]
  expected:
    orders_total: 1200000
    orders_by_status:
      "A:PAID": 420000
      "A:NEW": 180000
      "B:PAID": 300000
      "B:NEW": 300000
  samples:
    selection_method: "seeded-stratified"
    selection_seed: "validation-seed-v1"
    sample_set_reference: "protected-sample-manifest-id"
  validation:
    count_mode: "exact-on-restored-copy"
    invariants_version: "orders-business-rules-v3"
    allowed_count_mismatch: 0
  checkpoints:
    outbox_high_watermark: "checkpoint-value"
~~~

**Các số và mốc trong ví dụ hoàn toàn giả định.** Phải tạo manifest từ nguồn đáng tin tại recovery point; ghi thêm version driver/server, schema, checksum backup artifact, loại snapshot/log, retention, encryption key reference, phương thức kiểm chứng và danh sách các phần cần khôi phục. Không chép credential, PII hay private key vào manifest.

Một bản manifest được tạo bằng các lệnh đếm đọc trên nguồn liên tục thay đổi có thể tự mâu thuẫn. Cần ghi rõ cơ chế bảo đảm trạng thái nhất quán của manifest; nếu không có thì báo **INCONCLUSIVE** cho kết quả so sánh không xác định được thời điểm.

## 8. MongoDB: kiểm tra document, collection và giao dịch sau restore

### 8.1. Đối soát đúng collection và filter

Sau khi restore vào database cách ly, có thể kiểm tra count theo tenant/status:

~~~javascript
db.orders.aggregate([
  {
    $group: {
      _id: {tenantId: "$tenantId", status: "$status"},
      count: {$sum: 1}
    }
  },
  {$sort: {"_id.tenantId": 1, "_id.status": 1}}
]);
~~~

Ví dụ này quét dữ liệu và có thể tốn tài nguyên với collection lớn; nên chạy trên **bản restore thử nghiệm**, đánh giá chi phí và dùng kế hoạch theo chunk khi cần. Với tổng đếm chính xác có filter, dùng **countDocuments** khi phù hợp. **estimatedDocumentCount** dựa trên metadata/ước lượng theo trường hợp triển khai và không được dùng như phép xác minh đầy đủ chính xác.

### 8.2. Kiểm tra mẫu bằng Java MongoDB Driver

Ví dụ Java 17+ dùng **MongoDB synchronous driver**. Danh sách kỳ vọng đã được tạo, lưu an toàn từ thời điểm snapshot; ứng dụng không đọc lại nguồn đang thay đổi để dựng expected tại thời điểm test.

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import java.util.List;
import org.bson.Document;

public final class RestoredOrderSampleVerifier {
    public record Probe(
        String orderId,
        String expectedStatus,
        long expectedVersion,
        long expectedTotalMinor
    ) {}

    public static void verify(
        MongoCollection<Document> restoredOrders,
        List<Probe> expectedSamples
    ) {
        for (Probe sample : expectedSamples) {
            Document actual = restoredOrders.find(
                Filters.eq("_id", sample.orderId())
            ).first();

            if (actual == null) {
                throw new AssertionError(
                    "Missing expected sample order");
            }

            String status = actual.getString("status");
            Number version = actual.get("version", Number.class);
            Number total = actual.get("totalMinor", Number.class);

            if (!sample.expectedStatus().equals(status)
                    || version == null
                    || version.longValue() != sample.expectedVersion()
                    || total == null
                    || total.longValue() != sample.expectedTotalMinor()) {
                throw new AssertionError(
                    "Restored sample mismatch");
            }
        }
    }
}
~~~

Ví dụ chỉ kiểm tra bốn thuộc tính để minh họa; khi thực hiện thật, xác minh **tenant, item lines, timestamps, liên kết và metadata schema** theo hợp đồng. Dạng tiền **totalMinor** chỉ phù hợp khi dữ liệu lưu ở integer minor unit; nếu hệ thống dùng Decimal128 thì cần kiểm tra kiểu và scale đúng quy tắc. Không xuất nguyên document, orderId hoặc thông tin cá nhân vào exception/log tập trung.

### 8.3. Transaction và outbox

Nếu ứng dụng ghi **orders**, **reservations** và **outbox** trong một transaction MongoDB, bản restore phải phản ánh trạng thái giao dịch phù hợp tại mốc được chọn: hoặc toàn bộ hiệu ứng đã commit, hoặc chưa có hiệu ứng, theo công cụ backup/PITR và bảo đảm consistency đang dùng.

Test gồm: đếm đơn đã xác nhận và reservation, so sánh tổng số tiền theo loại tiền, đọc mẫu các requestId đã commit và kiểm tra outbox tương ứng. Nếu bản backup chụp nhiều collection không có bảo đảm snapshot cùng điểm logic, kiểm thử có thể phát hiện dữ liệu nửa chừng; cần sửa **chiến lược backup**, không chỉ sửa câu truy vấn đối soát.

Ngoài dữ liệu, xác minh **indexes, unique constraints, collection options, TTL indexes, schema validators** và quyền ứng dụng cần thiết. Dữ liệu có đủ nhưng thiếu unique index vẫn có thể tạo duplicate ngay sau khi ứng dụng mở ghi trở lại.

## 9. Redis: phân biệt cache có thể dựng lại với dữ liệu bắt buộc giữ

### 9.1. Khả năng phục hồi phụ thuộc vai trò của Redis

Nếu Redis chỉ lưu cache catalog, phần quan trọng nhất có thể là **dựng lại được cache từ MongoDB hoặc nguồn tin cậy**, thay vì khôi phục chính xác từng key rác đã gần hết TTL. Nếu Redis lưu trạng thái phiên, idempotency token, rate limit hoặc hàng đợi, hậu quả mất key cần được định nghĩa riêng; vài nhóm dữ liệu có thể chấp nhận mất, nhóm khác cần persistence hoặc cơ chế nguồn sự thật bền vững.

Vì vậy, trước khi chạy đối soát, phân nhóm key prefix theo:

| Loại dữ liệu | Tiêu chí phục hồi | Ví dụ |
| --- | --- | --- |
| Cache có thể dựng lại | Không bắt buộc bằng đúng snapshot, nhưng rebuild và invalidation đúng | catalog cache |
| Trạng thái tạm thời | Đúng chính sách TTL, phiên và hết hạn | session; rate limit |
| Dữ liệu nghiệp vụ có bảo đảm | Đúng theo chính sách persistence/replication và RPO đã cam kết | idempotency hoặc workflow state, nếu dùng Redis làm nơi lưu |

### 9.2. Kiểm tra key và TTL

Redis hỗ trợ **DBSIZE** và **SCAN** để duyệt key. Chú ý:

- **SCAN** không cung cấp snapshot nguyên tử khi key đang thay đổi và có thể trả key lặp; trình kiểm tra phải loại trùng nếu cần đếm các key duy nhất.
- Redis Cluster phân phối key trên các primary; cần có kế hoạch thu thập phù hợp **mọi shard** và lưu topology để tránh đếm thiếu hoặc đếm đúp.
- Key có TTL có thể hết hạn giữa lúc backup và restore, hoặc trong quá trình kiểm chứng. **So sánh TTL phải cùng thời điểm quy chiếu**, cho phép sai số clock, thời gian trôi qua và quy tắc expiration hợp lệ.
- Các cơ chế persistence như RDB/AOF có mức bảo vệ khác nhau. **Replication không tự biến mọi ACK thành bản ghi đã được fsync**.
- Không ghi raw Redis key/value vào log nếu chúng có thể chứa ID người dùng, token hoặc dữ liệu nhạy cảm.

Ví dụ lệnh trong môi trường thử nghiệm được phân quyền:

~~~text
DBSIZE
SCAN 0 MATCH cache:catalog:* COUNT 1000
TTL cache:catalog:probe-001
~~~

**COUNT 1000** của SCAN là gợi ý cho lượng công việc, không đảm bảo một lần trả đúng 1000 key. Các ví dụ chỉ phù hợp với môi trường có dữ liệu thử nghiệm, không dùng như script đối soát chính xác toàn cluster.

Nếu khôi phục cache vào môi trường staging, cần thử đọc lại bằng **cùng serializer/codec Java đang triển khai**, bởi tồn tại key không chứng minh value giải mã đúng sau đổi version.

## 10. Cassandra: kiểm tra theo partition và snapshot/log đã phục hồi

Cassandra lưu dữ liệu theo partition và replica. Một backup có thể gồm snapshot SSTable, metadata/schema và, nếu chiến lược hỗ trợ, các file incremental/commit log để đạt mốc khôi phục yêu cầu. **Khả năng point-in-time recovery thực tế phụ thuộc quy trình và công cụ được triển khai**, không mặc định chỉ cần copy SSTable là có thể khôi phục đến bất kỳ giây nào.

### 10.1. Đếm và lấy mẫu theo partition

Không nên bắt đầu bằng **SELECT COUNT(*)** trên toàn bảng rất lớn trong cluster sản xuất. Thay vào đó:

1. Tạo manifest các **partition key hoặc bucket nghiệp vụ quan trọng** ở recovery point.
2. Đọc bản khôi phục bằng prepared/bound CQL với khóa cụ thể và consistency level đã chọn.
3. So sánh số hàng/ID và dữ liệu theo partition; ưu tiên các partition có dữ liệu lớn, TTL, nhiều tombstone hoặc hoạt động ghi gần recovery point.
4. Với coverage cao, dùng quy trình export/digest theo partition đã được kiểm soát và lưu checksum từ nguồn snapshot.

Ví dụ schema minh họa lưu đơn theo khách hàng và bucket tháng:

~~~sql
SELECT order_id, status, total_minor, version
FROM orders_by_customer_month
WHERE customer_id = ? AND month_bucket = ?;
~~~

Tại Java, gắn tham số qua **PreparedStatement/BoundStatement**, không tạo chuỗi CQL nối ID trực tiếp. So sánh tất cả hàng thuộc những partition đã chọn, đảm bảo thứ tự clustering theo schema và xử lý phân trang đúng. Đọc chỉ một trang đầu tiên rồi kết luận đủ bản ghi là lỗi kiểm thử thường gặp.

### 10.2. TTL, tombstone và replica

Với TTL, giá trị đã hết hạn tại thời điểm restore có thể không xuất hiện như dữ liệu live dù vẫn có dấu vết vật lý; không nên coi số SSTable hoặc kích thước file bằng nhau là chứng minh có đủ bản ghi đang hiệu lực.

Trong hệ đa replica, cùng một lần đọc với consistency khác nhau có thể quan sát kết quả khác nhau nếu replication/recovery chưa hội tụ. Thiết lập **replication factor, keyspace, topology và consistency level** phản ánh hợp đồng nghiệp vụ, chạy repair/đồng bộ theo quy trình vận hành được phê duyệt trước khi kết luận một bản khôi phục đã đủ dữ liệu.

Để kiểm tra LWT/idempotency, đọc lại bản ghi đã ứng dụng vào cùng partition key và xác minh tính duy nhất theo mô hình. **Secondary index không tự bảo đảm uniqueness** cho một thuộc tính trải trên nhiều partition; đối soát cần dựa trên invariant thật của ứng dụng.

## 11. Neo4j: cả node, relationship và thuộc tính đều phải đúng

Graph không chỉ là tập node. Hai bản graph có cùng tổng node và relationship vẫn có thể khác **đầu nối quan hệ, type, direction, property và khả năng duyệt đường đi**.

### 11.1. Đếm node và relationship theo loại

Trong database restore đã cách ly, có thể chạy:

~~~cypher
MATCH (o:Order)
RETURN count(o) AS orderNodes;

MATCH ()-[r:PLACED_BY]->()
RETURN count(r) AS placedByRelationships;
~~~

Đối chiếu cả **label, relationship type, phân nhóm tenant, trạng thái và kỳ dữ liệu**. Với graph lớn, scan toàn bộ để đếm có thể nặng; lập kế hoạch thời điểm chạy và cân nhắc các thống kê đã được kiểm chứng. Đếm các quan hệ đúng type vẫn chưa đủ để biết chúng nối đúng node.

### 11.2. Kiểm tra bất biến quan hệ

Ví dụ hệ thống quy định mỗi Order phải có **chính xác một** quan hệ PLACED_BY đến một Customer:

~~~cypher
MATCH (o:Order)
OPTIONAL MATCH (o)-[r:PLACED_BY]->(c:Customer)
WITH o, count(r) AS relationCount
WHERE relationCount <> 1
RETURN count(o) AS invalidOrders;
~~~

Mục tiêu là **invalidOrders = 0**, nếu quy tắc nghiệp vụ áp dụng cho mọi Order trong phạm vi. Cần kiểm tra thêm **đúng Customer mong đợi**, ID thực thể, version và một số đường đi nghiệp vụ trọng yếu bằng mẫu đã lưu trước.

Ngoài dữ liệu, kiểm tra **constraints/indexes**, khả năng chạy các Cypher trọng yếu, cùng công cụ kiểm tra tính nhất quán dữ liệu chuyên dụng của Neo4j khi phiên bản và chế độ vận hành hỗ trợ. Các tiện ích kiểm tra file/store consistency cần được dùng đúng trạng thái database và tài liệu phiên bản; việc Cypher query trả kết quả không thay thế kiểm tra store-level khi cần.

## 12. Xác minh dữ liệu giữa nhiều datastore

Một ứng dụng Java có thể dùng **MongoDB làm nguồn sự thật đơn hàng**, **Redis làm cache**, **Cassandra làm lịch sử sự kiện** và **Neo4j làm quan hệ gợi ý**.

~~~text
MongoDB (orders + outbox)
        |
        v
  Outbox publisher --> event broker
                           |
             +-------------+------------+
             |                          |
             v                          v
  Cassandra event history       Neo4j projection

       Redis cache <--- nguồn dữ liệu cần đọc nhanh
~~~

Khi phục hồi, không nhất thiết bốn hệ có chung một timestamp snapshot. Cần mô tả **dependency graph và watermark**:

1. MongoDB được restore tới commit/checkpoint **M**.
2. Outbox có các sự kiện đã commit tới **M**.
3. Broker/consumer được khôi phục hoặc phát lại những sự kiện cần thiết từ mốc đã định.
4. Cassandra và Neo4j xử lý tới các **event ID/offset** tương ứng, dùng consumer idempotent.
5. Redis cache bị vô hiệu hóa hoặc rebuild từ nguồn có trạng thái đúng theo chính sách.
6. Chỉ khi trạng thái đã hội tụ và các bất biến liên quan đạt tiêu chí mới mở lại những đường đọc/ghi phụ thuộc.

Nếu Cassandra chưa tiêu thụ sự kiện mới nhất, đây có thể là **projection lag** chứ chưa chắc mất dữ liệu. Đối soát nên lấy các sự kiện có **offset ≤ watermark consumer đã xác nhận**; sau replay, kiểm tra không thiếu event, không có tác động trùng và việc sắp xếp theo key/version còn phù hợp.

**Không thể phục hồi tính nguyên tử xuyên các datastore** chỉ bằng cách lấy bốn bản backup chụp cùng thời gian treo trên đồng hồ. Giao dịch trải hệ phải được thiết kế bằng các cơ chế như outbox, replay, idempotency và reconciliation; bảo đảm cuối cùng phải được kiểm thử.

## 13. Tự động hóa kiểm chứng và lưu bằng chứng

Một job xác minh restore nên thực hiện ở môi trường cách ly, quyền chỉ đọc trong giai đoạn validation (trừ những phép smoke test ghi vào namespace test riêng):

~~~text
restore_id = "drill-2026-11-29-01"

load_manifest(restore_id)
assert_artifact_integrity()
assert_schema_and_indexes()
assert_recovery_point_or_checkpoint()

for each logical_partition in manifest:
    expected = manifest.summary(logical_partition)
    actual = restored_store.summary(logical_partition)
    record_count_and_aggregate_differences(expected, actual)

for each deterministic_sample in protected_manifest:
    actual = restored_store.fetch(deterministic_sample.key)
    compare_canonical_fields_and_fingerprint(actual)

run_business_invariants()
run_application_read_smoke_tests()
classify_failures_and_unknowns()
emit_redacted_validation_report()
~~~

Đây là **pseudocode mô tả quy trình**, không phải chương trình có thể chạy trực tiếp. Trong triển khai thực, mỗi datastore sẽ có adapter riêng, cách phân trang, consistency, định dạng dữ liệu và thời hạn timeout. Job phải có giới hạn tải (concurrency, page size, batch size, rate limit) để kiểm thử không làm mất ổn định môi trường khôi phục.

### Mẫu báo cáo kết quả

| Trường báo cáo | Ví dụ |
| --- | --- |
| restore_id | drill-2026-11-29-01 |
| backup_set/checkpoint | backup-2026-11-29-1157 / checkpoint M |
| server/driver/schema versions | Các version thực tế |
| recovery point | 11:57 UTC |
| RPO measured | Mức mất dữ liệu đo được theo định nghĩa kiểm tra |
| counts | Khớp 37/38 nhóm; 1 nhóm lệch 18 |
| samples | 498/500 mẫu khớp; 2 mẫu cần điều tra |
| invariants | 6 PASS, 1 FAIL, 2 NOT_RUN |
| data consistency | Đã đồng bộ outbox tới watermark X |
| validation status | FAIL |
| evidence | Thống kê, mã lỗi, manifest và checksum ở kho được bảo vệ |

Một báo cáo tổng thể **FAIL** nếu bất biến bắt buộc bị vi phạm, dù đa số mẫu khớp. Những phép thử **NOT_RUN** hoặc **INCONCLUSIVE** phải được phản ánh trong quyết định release; không gộp vào PASS để làm đẹp tỷ lệ hoàn thành.

Trong report tập trung, không lưu raw query parameters, tài liệu chứa PII, Redis keys có định danh hay chi tiết thanh toán. Lưu mã lỗi, phạm vi logic, số lượng khác biệt và tham chiếu đến bằng chứng được phân quyền.

## 14. Cách phân tích sai lệch và quyết định hành động

| Triệu chứng | Giả thuyết cần kiểm tra | Hành động thích hợp |
| --- | --- | --- |
| Tổng count giảm so với snapshot hợp lệ | Thiếu shard/partition, chưa replay log, thiếu backup artifact | Kiểm tra danh sách thành phần backup và recovery point, làm lại restore nếu cần |
| Count tổng khớp, nhưng theo tenant lệch | Thiếu/trùng bản ghi giữa các nhóm, filter hoặc thời điểm đo sai | Đối soát theo tenant/status/bucket, kiểm tra ID và digest |
| Count khớp, sample có version cũ | Backup/log replay dừng sớm, đang đọc replica cũ, migration làm lệch dữ liệu | Xác minh mốc log, read consistency, phiên bản schema |
| Sample khớp, tổng tiền sai | Có bản ghi ngoài mẫu sai, logic đối soát tiền khác, currency/rounding | Tính tổng theo currency, kiểm tra dòng hàng và lịch sử điều chỉnh |
| Redis thiếu key có TTL | Key hết hạn hợp lệ, eviction hoặc persistence không đủ | So chính sách TTL, vai trò cache và mốc thời gian |
| Cassandra thiếu hàng trong một partition | Dữ liệu phân tán chưa hội tụ, chưa restore đủ snapshot/log, TTL/tombstone | Đo theo partition và consistency, xem trạng thái repair/restore |
| Neo4j đủ node nhưng thiếu quan hệ | Backup không cùng trạng thái, import thiếu relationship, migration sai | Đối chiếu type/endpoint và chạy graph invariants |
| Projection Cassandra/Neo4j trễ | Consumer chưa replay tới watermark, nguồn outbox thiếu | Kiểm tra offset, eventId, idempotency và tiến độ replay |
| Index/constraint không tồn tại | Schema backup hoặc migration không được phục hồi | Khôi phục/tạo schema theo kế hoạch, xác nhận uniqueness và query plan |

**Không sửa dữ liệu trên bản restore để ép count khớp mà chưa xác minh nguyên nhân.** Nếu mất dữ liệu thật, phải đánh giá lại backup set hoặc recovery plan. Nếu sai lệch là hợp lệ do recovery point hoặc TTL, ghi rõ điều kiện chấp nhận; nếu do dữ liệu nguồn đã có lỗi, phân biệt lỗi đã tồn tại trước backup với lỗi phát sinh do quá trình restore.

## 15. Bài thực hành: kiểm chứng phục hồi dịch vụ đặt hàng

Giả sử ứng dụng Java có:

- MongoDB lưu **orders**, **reservations**, **outbox** làm nguồn quyết định nghiệp vụ.
- Redis cache catalog, một số key có TTL.
- Cassandra lưu lịch sử event theo customer và bucket thời gian.
- Neo4j lưu Customer, Order và quan hệ PLACED_BY.

Hệ thống được kiểm thử trong một bản restore cách ly. Manifest hợp lệ ở checkpoint M ghi **120.000 đơn**, gồm **80.000 PAID**, **30.000 NEW** và **10.000 CANCELLED**; có **50.000 event** cần được phát lại tới projection. Bộ mẫu chứa 300 đơn phân tầng theo tenant, status và thời gian. Đây là dữ liệu **giả định để học**, không đại diện cho production.

### Nhiệm vụ 1 — Xác nhận điểm khôi phục

Ghi rõ backup ID, recovery point M, phiên bản engine/driver, schema và log/offset cần replay. Xác định MongoDB là nguồn sự thật; Cassandra và Neo4j là projection cần hội tụ; Redis catalog cache có thể dựng lại. Nếu không có mốc so sánh đáng tin, trả kết quả INCONCLUSIVE trước khi tính các sai lệch.

### Nhiệm vụ 2 — Đối chiếu số lượng

Đếm lại đơn theo **status × tenant × ngày tạo** trên bản restore. Tổng hợp count, sum(totalMinor) phân theo currency và số requestId distinct. Không chỉ nhìn tổng 120.000; giả lập tình huống mất 12 đơn PAID và xuất hiện 12 đơn NEW thừa để thấy rằng tổng vẫn bằng nhưng các nhóm đã sai.

### Nhiệm vụ 3 — So mẫu xác định trước

Đọc lại 300 mẫu: so orderId, tenant, status, version, tổng tiền, currency, itemCount và thời điểm cập nhật, dùng dữ liệu kỳ vọng lấy từ manifest tại M. Thêm mẫu đơn cập nhật gần checkpoint và đơn có Unicode hoặc số tiền lớn. Nếu 299/300 khớp, không đánh dấu PASS khi mẫu còn lại thuộc giao dịch bắt buộc đúng.

### Nhiệm vụ 4 — Kiểm tra bất biến

Kiểm tra:

1. Không có orderId/requestId trùng trong phạm vi được quy định.
2. Tồn kho sau khôi phục khớp theo quy tắc nhập hàng, giữ hàng, giao hàng và hoàn hàng của miền nghiệp vụ.
3. Tổng tiền các đơn được tính theo currency, thuế, phí và giảm giá.
4. Các đơn PAID có trạng thái thanh toán tương ứng theo hợp đồng.
5. Mỗi Order bắt buộc có đúng Customer/quan hệ trên Neo4j sau khi projection đã bắt kịp.
6. Các event trong phạm vi offset đã xác nhận tồn tại hoặc được replay, không tạo hiệu ứng trùng.

### Nhiệm vụ 5 — Mô phỏng lỗi và kết luận

Thử ba tình huống:

- **Thiếu một artifact backup:** count lệch ở một partition/tenant; phải FAIL và xác minh thiếu thành phần.
- **Redis TTL đã hết:** cache key biến mất nhưng nguồn MongoDB đúng; đánh giá theo chính sách cache, không tự coi là mất đơn hàng.
- **Consumer Cassandra chậm:** sự kiện chưa có ở projection do offset chưa bắt kịp; cho replay tới watermark rồi đối chiếu lại.

Lập báo cáo với evidence, PASS/FAIL/INCONCLUSIVE/NOT_RUN cho từng lớp, RPO/RTO đo được nếu đã thử và quyết định có thể chuyển traffic hay chưa. Không chuyển luồng truy cập chỉ dựa vào kết quả “restore command succeeded”.

### Tiêu chí đánh giá

| Hạng mục | Điều kiện đạt |
| --- | --- |
| Recovery point | Có mốc hợp lệ và thông số sao lưu đủ để tái hiện |
| Count | Count/aggregate theo phạm vi quan trọng khớp hoặc sai lệch được cho phép rõ ràng |
| Sample | Mẫu trọng yếu khớp ID, trạng thái, version và thuộc tính nghiệp vụ |
| Invariant | Không vi phạm bất biến bắt buộc |
| Cross-store | Projection đã hội tụ tới watermark và không bỏ sót/nhân đôi hiệu ứng |
| Schema | Index, constraint và cấu hình thiết yếu được phục hồi |
| Evidence | Kết quả có thể audit, không lộ bí mật/dữ liệu nhạy cảm |
| Quyết định | Bất kỳ FAIL ở yêu cầu bắt buộc đều chặn chấp nhận restore |

## 16. Những sai lầm dễ gặp

**Chỉ nhìn exit code của lệnh restore:** thành công kỹ thuật không bảo đảm ứng dụng có đủ dữ liệu.

**So count của bản restore với nguồn sống:** có thể sai do dữ liệu thay đổi giữa hai thời điểm; phải dùng recovery point và snapshot/manifest nhất quán.

**Count bằng nhau là chứng cứ đầy đủ:** thiếu/trùng các bản ghi khác nhau có thể bù nhau; phải đối chiếu theo phân nhóm, mẫu và bất biến.

**Lấy mẫu 100 bản ghi đầu tiên:** dễ bỏ qua shard, tenant hoặc loại bản ghi biên; dùng stratified sampling có thể tái hiện.

**Dựa vào checksum byte thô cho dữ liệu đã qua serializer khác phiên bản:** khác biểu diễn không phải luôn khác ý nghĩa; phải chuẩn hóa dữ liệu logic trước khi băm.

**Chạy COUNT(*) Cassandra toàn bảng lớn trong sản xuất:** có thể tốn tài nguyên và làm tăng tải; ưu tiên kiểm tra theo partition, manifest hoặc công cụ phù hợp.

**Xem Redis SCAN là snapshot nhất quán:** SCAN duyệt trên tập key thay đổi và có thể trả trùng; còn TTL, eviction và topology.

**Đếm node mà không kiểm relationship Neo4j:** graph vẫn có thể mất quan hệ hoặc nối sai đầu.

**So projection ngay khi consumer chưa replay:** nhầm độ trễ hội tụ với mất dữ liệu; cần đối soát theo watermark.

**Quên schema và khả năng phục vụ:** đủ document nhưng thiếu unique index, validator hoặc quyền truy cập vẫn có thể khiến ứng dụng ghi sai sau cutover.

**Đưa dữ liệu thật vào báo cáo đối soát:** manifest, log và dashboard cần bảo vệ dữ liệu nhạy cảm như các thành phần dữ liệu khác.

**Chấp nhận khôi phục với INCONCLUSIVE ngầm định:** khi thiếu bằng chứng ở hạng mục quan trọng, phải báo rõ tình trạng chưa thể kết luận và xử lý trước khi chấp nhận.

## 17. Câu hỏi tự kiểm tra

1. Vì sao hai collection cùng có 1 triệu bản ghi vẫn có thể khác hoàn toàn về độ đầy đủ sau khôi phục?
2. Recovery point và RPO khác nhau như thế nào? Khi nào có thể coi dữ liệu trong một cửa sổ chưa được khôi phục là chấp nhận được?
3. Vì sao phải nhóm count theo tenant, status và thời gian thay vì chỉ đếm toàn collection?
4. Vì sao SHA-256 của JSON thô có thể khác nhau giữa hai driver dù các field mang cùng ý nghĩa?
5. Nếu 500 mẫu đều khớp, có thể khẳng định không mất một bản ghi nào trong 10 triệu bản ghi không? Muốn mức bảo đảm cao hơn cần làm gì?
6. Vì sao Cassandra SELECT COUNT(*) trên một bảng lớn thường không phải cách kiểm tra đầu tiên tốt nhất?
7. SCAN trong Redis có bảo đảm một snapshot nhất quán không? TTL tạo ra loại sai lệch nào?
8. Vì sao count node/relationship của Neo4j khớp vẫn chưa chứng minh graph đúng?
9. Tại sao phải đối soát Cassandra/Neo4j projection theo offset hoặc watermark sau khi phát lại outbox?
10. Khi đơn PAID có đủ số lượng và status nhưng thiếu payment confirmation, lớp kiểm tra nào phát hiện?
11. Những dữ liệu/bằng chứng nào cần ghi để một người khác có thể tái hiện kết quả kiểm chứng restore?
12. Một bất biến quan trọng bị FAIL trong khi RPO đạt và restore command thành công: quyết định cutover nên là gì?

## 18. Ghi nhớ để vận hành

Kiểm chứng độ đầy đủ sau khôi phục cần bắt đầu từ **mốc dữ liệu kỳ vọng đã được xác định và ghi nhận đáng tin cậy**. Sau đó kết hợp **đếm và tổng hợp theo phân nhóm**, **so khớp mẫu đã chuẩn hóa**, **kiểm tra bất biến nghiệp vụ** cùng schema, bản ghi sự kiện và khả năng ứng dụng đọc/ghi.

Với MongoDB, Redis, Cassandra và Neo4j, mỗi công nghệ có phương thức sao lưu, phục hồi và đối soát khác nhau. Một chiến lược tốt cần tôn trọng TTL, partition, replica, graph relationships, sự hội tụ của projection và giới hạn của từng công cụ đo. Chỉ công nhận một bản restore sẵn sàng phục vụ khi **bằng chứng dữ liệu phù hợp với recovery point, không có vi phạm bất biến bắt buộc và hệ thống đã qua các phép thử vận hành liên quan**.
